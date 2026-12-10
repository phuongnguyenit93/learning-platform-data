# Đối soát đơn hàng, thanh toán và hoàn tiền

## Mục tiêu học tập

Sau bài thực hành tổng hợp này, người học có thể:

1. Xác định đúng **grain** của đơn hàng, capture thanh toán, yêu cầu hoàn tiền, refund đã thành công, settlement của PSP/ngân hàng, sự kiện nguồn và lần giao nhận dữ liệu.
2. Phân biệt **authorized, captured, voided, refunded, settled** và trạng thái đơn hàng; không coi yêu cầu refund hoặc authorization chưa capture là dòng tiền đã thực hiện.
3. Thiết lập **nguồn thẩm quyền, as-of cutoff, source snapshot, manifest kỳ vọng và event identities** để đối soát có thể tái lập, kể cả khi có replay, duplicate deliveries hoặc sự kiện chưa có hiệu lực.
4. Xây công thức số tiền **order gross → captured → succeeded refunds → merchant net → fees → provider payout**, tính bằng **minor units và currency** riêng, không trộn các đồng tiền hay làm tròn tiền tùy tiện.
5. Phát hiện **capture thiếu, over-refund, orphan capture/refund, refund tham chiếu capture sai, duplicate source event mâu thuẫn, currency mismatch, source gap, settlement variance**.
6. Viết PostgreSQL kết hợp **immutable raw deliveries, typed source manifest, set-based anti-joins, event dedup có bằng chứng, aggregate theo đúng grain, full outer reconciliation và DQ findings**.
7. Viết một chương trình **Java 17 độc lập** dùng dữ liệu tổng hợp, đối soát theo khóa `(tenant,order_id,currency)`, kiểm duplicate delivery, ngăn số học tràn và xuất trạng thái chất lượng có thể giải thích.
8. Áp dụng sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** lên một pipeline giao dịch, không chỉ kiểm định dạng.
9. Thiết kế quy tắc **HARD/BUDGET/MONITOR**, quarantine, case handling, reconciliation evidence, phê duyệt trước phát hành, rollback, alert và giám sát chênh lệch.
10. Tự kiểm bài toán qua fixture, mutation tests, bài tập SQL/Java, câu hỏi nghiệp vụ và đáp án có giải thích.

**Bối cảnh:** Bài nằm trong chương **Thực hành tổng hợp** của module **DATA_QUALITY**, nơi người học thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/Java**. Tình huống bán hàng–thanh toán–hoàn tiền kết hợp nhiều loại sai lệch có thể **không lộ ra khi một bảng riêng lẻ có schema hợp lệ**.

> **Nguyên tắc cốt lõi:** Một đơn hàng trị giá 100 USD **không** đồng nghĩa đã thu được 100 USD, càng không đồng nghĩa merchant nhận 100 USD. Phải so **cùng tenant, business identity, đồng tiền, khoảng thời gian, state và version**; đối soát từng nguồn, rồi mới so giá trị đã tổng hợp ở đúng grain. Kết quả SQL có đủ một hàng/đơn hàng vẫn chưa chứng minh đầy đủ source manifest hoặc các khoản thanh toán đã thực sự được PSP/ngân hàng xác nhận.

**Giới hạn của fixture:** Mọi mã sự kiện, dòng tiền, nguồn PSP, snapshot và timestamp trong bài đều **giả lập**, không phải dữ liệu người dùng thật. Số USD/VND chỉ minh họa minor units, không quy đổi FX, không mô phỏng chargeback/dispute, thuế hoặc delayed settlement nhiều ngày theo các hợp đồng PSP cụ thể. Code SQL/Java là học liệu; phê duyệt và phát hành trên môi trường thật cần source authority, payment provider contract, giao dịch idempotent, kiểm soát quyền và thủ tục tài chính riêng.

## 1. Vì sao đối soát ba nguồn khó hơn một phép cộng?

Một đơn hàng có thể có **nhiều lần capture** và **nhiều refund**. Khi nối thẳng ba bảng:

```sql
-- ANTI-PATTERN: many-to-many fan-out for the same order.
SELECT
    o.order_id,
    SUM(c.amount_minor) AS captured,
    SUM(r.amount_minor) AS refunded
FROM orders AS o
LEFT JOIN captures AS c
  ON c.tenant_id=o.tenant_id
 AND c.order_id=o.order_id
LEFT JOIN refunds AS r
  ON r.tenant_id=o.tenant_id
 AND r.order_id=o.order_id
GROUP BY o.order_id;
```

Nếu đơn hàng có **2 captures × 2 refunds**, phép join tạo **4 dòng**. Mỗi capture bị tính hai lần; mỗi refund cũng bị tính hai lần. Với đơn `A/O100` trong fixture:

| Grain | Events | Amount (USD minor units) |
| --- | --- | ---: |
| Order | `A/O100` | Gross **10.000** |
| Captures | `C100-1=6.000`, `C100-2=4.000` | **10.000** |
| Refunds | `R100-1=2.000`, `R100-2=1.000` | **3.000** |
| Merchant net | Captured − succeeded refunds | **7.000** |
| PSP fee | Provider report | **100** |
| Expected payout | Merchant net − fee | **6.900** |

Join trực tiếp 2×2 làm `SUM(capture)=20.000` và `SUM(refund)=6.000`; kết quả net 14.000 sai gấp đôi dù mỗi nguồn hợp lệ. **Luôn tổng hợp riêng theo grain** hoặc dùng các phép đối soát set-based trước khi nối.

### 1.1. Các grain cần ghi vào data contract

| Đối tượng | Khóa nguồn điển hình | Vì sao không trộn |
| --- | --- | --- |
| Order state | `(tenant_id,order_id,source_version)` | Một đơn có nhiều phiên theo thời gian |
| Capture business event | `(tenant_id,capture_event_id)` | Một đơn có thể nhiều capture |
| Capture delivery attempt | `delivery_id` | Một event có thể được gửi lại nhiều lần |
| Refund business event | `(tenant_id,refund_event_id)` | Một capture/đơn có thể nhiều refund |
| Refund delivery attempt | `delivery_id` | Retry có thể gửi lại cùng refund event |
| Provider settlement line | `(provider,settlement_event_id)` | Có thể gồm fee/adjustment/lag riêng |
| Source manifest membership | `(run_id,stream,event_id)` | Xác nhận **những events đáng ra phải có** |
| Reconciliation output | `(run_id,tenant_id,order_id,currency)` | Mỗi currency/order cần một quyết định tách biệt |
| DQ finding | `(run,rule,source event/key,version)` | Không nhân lỗi theo số retry attempts |

### 1.2. Tách nguồn tiền với trạng thái giao dịch

```mermaid
flowchart TD
  A["Order accepted — gross amount"] --> B["Payment authorization"]
  B --> C["One or more successful captures"]
  C --> D["One or more succeeded refunds"]
  C --> E["PSP fees / net payable"]
  D --> E
  E --> F["PSP settlement statement"]
  F --> G["Bank credit / payout confirmation"]
  H["Raw source events + independent manifest"] --> I["Event dedup + state/as-of checks"]
  C --> I
  D --> I
  F --> I
  I --> J["Reconcile by tenant/order/currency"]
  J --> K{"Critical DQ gate"}
  K -->|"Violation or unknown"| L["Hold + incident + evidence"]
  K -->|"Eligible"| M["Approval + versioned publication"]
```

**Authorization** thường là quyền giữ một khoản tiền, **không phải capture thành công**; refund `REQUESTED` không phải refund `SUCCEEDED`; PSP statement không tự bằng bank cash received nếu có settlement delay, chargeback, charge currency, reserve, fee hoặc payout batching. Hợp đồng trong bài **giả định** một provider line theo order và đối chiếu ngay cùng as-of; production cần mô hình provider-specific.

## 2. Đơn vị tiền và dấu phải đúng ngay từ đầu

### 2.1. Minor units, không dùng float

`amount_minor=10000, currency='USD'` biểu diễn **100,00 USD** nếu contract quy định exponent 2. `amount_minor=120000, currency='VND'` biểu diễn **120.000 VND** nếu exponent 0. Cùng giá trị số học nhưng **khác đơn vị và purchasing power**; không thể `SUM` chéo USD/VND.

```text
USD:
  amount_minor=10000; exponent=2 -> 100.00 USD

VND:
  amount_minor=120000; exponent=0 -> 120000 VND

NOT VALID:
  10000 USD minor + 120000 VND minor
  -> "130000 revenue"
```

Trong Java dùng `long` hoặc `BigDecimal` kèm **currency+scale**, kiểm overflow và rounding policy. Trong PostgreSQL dùng `BIGINT/NUMERIC` theo schema, kiểm giới hạn và convert chỉ khi business contract/FX reference yêu cầu. Không dùng `double` để cộng tiền rồi coi gần bằng là chính xác.

### 2.2. Dấu của refund, fee và payout

Trong fixture, `capture.amount_minor` và `refund.amount_minor` đều là **số dương** vì loại giao dịch quyết định hướng tiền:

\[
\begin{aligned}
C_o &= \sum \text{CAPTURED amount}_{o}\\
R_o &= \sum \text{SUCCEEDED refund amount}_{o}\\
N_o &= C_o-R_o\\
P_o^\text{expected} &= N_o - F_o\\
\Delta_o &= P_o^\text{reported}-P_o^\text{expected}
\end{aligned}
\]

Trong đó \(F_o\) là **fee theo cùng currency** được provider báo; \(\Delta_o\) là variance, **không là doanh thu**. Nếu hệ nguồn ghi refund là số âm, cần biến đổi theo **source contract có version**; không áp một lần dấu trừ lên số đã âm dẫn tới double-negative.

### 2.3. Không “sửa” refund vượt capture bằng cách ép về 0

Nếu capture 4.000 và successful refund 4.500, phép tính đúng cho sự kiện đã biết là `net=-500`. Dùng `GREATEST(0,net)` trong **bảng đối soát gốc** sẽ che over-refund 500. Có thể hiển thị payout zero theo provider, nhưng phải giữ **expected raw net=-500, provider payout=0, variance=+500** và xác định nguồn/PSP contract có điều chỉnh khác không.

## 3. Cửa sổ thời gian và nguồn sự thật

### 3.1. Ba loại timestamp cần giữ

| Timestamp | Vai trò |
| --- | --- |
| `effective_at` | Thời điểm nghiệp vụ capture/refund/settlement có hiệu lực |
| `received_at` | Thời điểm ingestion thực sự nhận delivery |
| `evaluation_as_of` | Mốc đánh giá trạng thái, có pinned source snapshot |

Đối với replay, còn cần `source_event_at`, `source_revision` và `source_snapshot_version` nếu provider cung cấp. Một event có thể **đến muộn** (received sau event time) hoặc **có hiệu lực trong tương lai** (effective sau cutoff dù đã nhận); hai trường hợp khác nhau.

### 3.2. Fixture dùng as-of xác định

```text
run_id: RECON-20261210-1200
evaluation_as_of: 2026-12-10T12:00:00Z
source_snapshot_ref: synthetic:psp-order-snapshot-v1
policy_version: recon-demo-v1
currency handling: USD 2 decimals, VND 0 decimals
source manifest expected: 31 unique event identities
physical delivered source rows: 33 (2 identical retries)
```

Refund `R106-1` đã được nhận nhưng `effective_at=2026-12-11T00:00:00Z` **sau cutoff**. Nó phải nằm trong raw inventory và **không** được trừ vào payout của snapshot 10/12. Khi đánh giá lại ngày 11/12, phải mở run/snapshot mới có dữ liệu nguồn cập nhật, không sửa quyết định lịch sử trong place.

### 3.3. Kết quả “đúng” cần nhiều chứng cứ

Trước khi đối soát:

1. Chốt **source manifests** riêng cho orders, captures, refunds và settlement.
2. Đối chiếu **expected↔observed** event identities; không tự tạo expected từ observed.
3. Phân biệt delivery retry **giống nội dung** với event ID **bị tái sử dụng có payload khác**.
4. Chỉ chọn source event có state và thời gian **eligible tại as-of**.
5. Kiểm tenant/order/refund capture reference, currency và amount validity.
6. Tính amount theo **event-grain distinct → order-grain aggregate**.
7. Kiểm provider payout/fee và source ledger, không chỉ tổng amount.
8. Gắn kết quả với expected population, policy/rule version và quyền phê duyệt.

**Kết quả ít dòng hơn đầu vào không chứng minh hoàn thành**, vì capture/refund từ nguồn sai có thể đã bị join loại bỏ. Nếu có lỗi hoặc thiếu evidence, báo BLOCK/UNASSESSED, không tuyên exact PASS.

## 4. Fixture tám đơn hàng thuộc hai tenant

### 4.1. Orders

| Tenant | Order | Currency | Gross minor | Trạng thái tại snapshot | Kỳ vọng |
| --- | --- | --- | ---: | --- | --- |
| A | O100 | USD | 10.000 | PARTIALLY_REFUNDED | Capture đủ, refund 3.000 |
| A | O101 | USD | 6.000 | REFUNDED | Capture 6.000, refund toàn bộ |
| A | O102 | VND | 120.000 | PARTIALLY_REFUNDED | Capture đủ, refund 40.000 |
| A | O103 | USD | 8.000 | PAID | Chỉ capture 5.000 ⇒ thiếu 3.000 |
| A | O104 | USD | 5.000 | CANCELLED | Không capture, không refund |
| A | O105 | USD | 4.000 | PARTIALLY_REFUNDED | Capture 4.000, refund 4.500 ⇒ vượt 500 |
| A | O106 | USD | 3.000 | PAID | Refund 500 có hiệu lực ngày kế tiếp |
| B | O100 | USD | 15.000 | PAID | **Khác tenant**, không nhập với A/O100 |

Mã `O100` trùng giữa tenant A và tenant B là **cố ý**: business key đúng là `(tenant_id,order_id)`, không phải `order_id` toàn hệ thống. Các số tiền là minor units nguyên, không là số đã quy đổi.

### 4.2. Captures: một order có hai lần thu, một retry và một orphan

| Capture event | Tenant/order | Currency | Amount | Số deliveries | Ý nghĩa |
| --- | --- | --- | ---: | ---: | --- |
| C100-1 | A/O100 | USD | 6.000 | **2** | Exact retry; chỉ tính một business event |
| C100-2 | A/O100 | USD | 4.000 | 1 | Capture thứ hai của một order |
| C101-1 | A/O101 | USD | 6.000 | 1 | Thu đủ |
| C102-1 | A/O102 | VND | 120.000 | 1 | Thu đủ |
| C103-1 | A/O103 | USD | 5.000 | 1 | Thiếu 3.000 so gross |
| C105-1 | A/O105 | USD | 4.000 | 1 | Có refund vượt capture |
| C106-1 | A/O106 | USD | 3.000 | 1 | Chưa trừ refund tương lai |
| CB100-1 | B/O100 | USD | 15.000 | 1 | Cùng raw order ID với A/O100 |
| CX999-1 | **A/O999 không tồn tại** | USD | 900 | 1 | **Orphan capture** |

Tổng: **9 capture event IDs, 10 deliveries**, trong đó **8 captures** gắn với các order hợp lệ và **1 orphan**. Tổng captured USD từ các đơn hợp lệ là **43.000 minor units**; nếu tính cả orphan sẽ thành **43.900** — không được silently đưa 900 vào revenue.

### 4.3. Refunds: partial, full, repeated và future-effective

| Refund event | Tenant/order | Capture reference | Currency | Amount | Deliveries | Mốc hiệu lực |
| --- | --- | --- | --- | ---: | ---: | --- |
| R100-1 | A/O100 | C100-1 | USD | 2.000 | 1 | ≤ as-of |
| R100-2 | A/O100 | C100-2 | USD | 1.000 | 1 | ≤ as-of |
| R101-1 | A/O101 | C101-1 | USD | 6.000 | 1 | ≤ as-of |
| R102-1 | A/O102 | C102-1 | VND | 20.000 | **2** | ≤ as-of |
| R102-2 | A/O102 | C102-1 | VND | 20.000 | 1 | ≤ as-of |
| R105-1 | A/O105 | C105-1 | USD | 4.500 | 1 | ≤ as-of, **over-refund** |
| R106-1 | A/O106 | C106-1 | USD | 500 | 1 | **2026-12-11 00:00 UTC** |

Tổng: **7 unique refund IDs, 8 deliveries**. Tại cutoff, chỉ **6 unique succeeded refunds** đủ điều kiện tính tiền, gồm USD **13.500** và VND **40.000** minor units. Một lần giao lại của `R102-1` không tạo refund mới; `R106-1` chưa được trừ ở snapshot này.

### 4.4. Provider statements

Fixture giả định một dòng settlement cho mỗi order cần đối soát, tất cả tiền theo **cùng currency** của order. `Fee` là số dương sẽ trừ vào payout:

| Tenant/order | Currency | PSP fee | PSP payout | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| A/O100 | USD | 100 | 6.900 | 10.000 − 3.000 − 100 |
| A/O101 | USD | 0 | 0 | Hoàn toàn bộ |
| A/O102 | VND | 800 | 79.200 | 120.000 − 40.000 − 800 |
| A/O103 | USD | 50 | 4.950 | Khớp capture 5.000, **nhưng thiếu thu so gross** |
| A/O105 | USD | 0 | **0** | Expected −500, variance +500 |
| A/O106 | USD | 30 | 2.970 | Refund chưa hiệu lực |
| B/O100 | USD | 150 | 14.850 | Tenant độc lập |

`A/O104` CANCELLED không có dòng settlement; **điều này hợp lệ trong fixture** vì không có dòng tiền phát sinh và expected payout =0. Trong hệ thật, merchant payout có thể theo nhiều batches/fees, không luôn là một dòng/order; cần adapter với grain riêng và cross-batch reconciliation.

### 4.5. Kết quả tính toán mục tiêu

| Tenant/order | Gross | Captured | Succeeded refunds | Net | Fee | Expected payout | PSP reported | Variance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A/O100 USD | 10.000 | 10.000 | 3.000 | 7.000 | 100 | 6.900 | 6.900 | 0 |
| A/O101 USD | 6.000 | 6.000 | 6.000 | 0 | 0 | 0 | 0 | 0 |
| A/O102 VND | 120.000 | 120.000 | 40.000 | 80.000 | 800 | 79.200 | 79.200 | 0 |
| A/O103 USD | 8.000 | **5.000** | 0 | 5.000 | 50 | 4.950 | 4.950 | 0 |
| A/O104 USD | 5.000 | 0 | 0 | 0 | 0 | 0 | 0 (no line) | 0 |
| A/O105 USD | 4.000 | 4.000 | **4.500** | **−500** | 0 | **−500** | **0** | **+500** |
| A/O106 USD | 3.000 | 3.000 | 0 | 3.000 | 30 | 2.970 | 2.970 | 0 |
| B/O100 USD | 15.000 | 15.000 | 0 | 15.000 | 150 | 14.850 | 14.850 | 0 |

**Ba lỗi độc lập cần báo**: (1) `A/O103` thiếu capture 3.000, (2) `A/O105` over-refund 500 đồng thời settlement variance +500, (3) `A/O999` có orphan capture 900. **Tổng net theo currency** chỉ được tính sau khi đối soát grain, và các lỗi trên vẫn cần HARD gate dù dòng tiền tổng cộng tình cờ bù trừ.

## 5. Phân loại nguồn thẩm quyền và sự kiện

| Câu hỏi | Nguồn thẩm quyền giả định | Không được suy từ |
| --- | --- | --- |
| Order gross/status/version? | Order service snapshot/ledger | PSP payout |
| Capture đã thành công chưa? | PSP capture event/settlement reference | Authorization hoặc row scheduler |
| Refund đã thực hiện chưa? | PSP refund SUCCEEDED event | Refund REQUESTED, customer ticket |
| Refund thuộc capture nào? | Refund event authoritative capture reference | Chỉ cùng order ID |
| Phí và payout? | PSP settlement statement | Tổng đơn đặt hoặc order UI |
| Tiền thực đã vào bank? | Bank credit statement/ledger | PSP statement đơn thuần |
| Input nào phải có? | Source producer manifest/IDs | Chính input đã nhận |
| Đã được phép publish? | DQ gate + approval phiên bản đúng | Query trả ra 8 rows |

Một bản ghi `refund_state='SUCCEEDED'` có thể đến qua nhiều deliveries; **business event identity** không đổi khi retry. Một PSP adjustment/chargeback phải có loại event riêng, không trộn `REFUND` hay tự trừ vào payout theo công thức rút gọn của bài.

## 6. Thiết kế lớp dữ liệu SQL cho bài thực hành

Các câu lệnh sau dành cho **PostgreSQL**, dùng bảng `dq_ip_*` riêng. Chạy theo đúng thứ tự trong **sandbox thử nghiệm**, không chạy trên database có dữ liệu tài chính thật. Schema chỉ mô phỏng một run chốt sẵn; dữ liệu thật cần versioned ledgers, authentication/signature, permissions và source contract chi tiết.

### 6.1. Run và manifest độc lập

```sql
CREATE TABLE dq_ip_runs (
    run_id               TEXT PRIMARY KEY,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    source_snapshot_ref  TEXT NOT NULL,
    policy_version       TEXT NOT NULL,
    manifest_verified    BOOLEAN NOT NULL,
    source_finalized     BOOLEAN NOT NULL
);

INSERT INTO dq_ip_runs VALUES (
    'RECON-20261210-1200',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'synthetic:psp-order-snapshot-v1',
    'recon-demo-v1',
    TRUE,TRUE
);

CREATE TABLE dq_ip_expected_events (
    run_id          TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    stream_name     TEXT NOT NULL
        CHECK (stream_name IN (
            'ORDER','CAPTURE','REFUND','SETTLEMENT'
        )),
    tenant_id       TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    manifest_ref    TEXT NOT NULL,
    PRIMARY KEY (
        run_id,stream_name,tenant_id,event_id
    )
);
```

**Quan trọng:** `manifest_verified=TRUE` là **giả định synthetic** trong bài, không phải kết quả tự xác thực chữ ký. Để production gate có ý nghĩa, expected events phải có **nguồn thẩm quyền độc lập** với events đã quan sát; nếu source manifest thiếu, trạng thái là `UNASSESSED` chứ không tự tạo `expected=observed`.

### 6.2. Bảng trạng thái order tại một snapshot đã chốt

```sql
CREATE TABLE dq_ip_orders (
    run_id          TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    source_event_id TEXT NOT NULL,
    tenant_id       TEXT NOT NULL,
    order_id        TEXT NOT NULL,
    currency        TEXT NOT NULL
        CHECK (currency IN ('USD','VND')),
    gross_minor     BIGINT NOT NULL
        CHECK (gross_minor>0),
    order_state     TEXT NOT NULL
        CHECK (order_state IN (
            'PAID','PARTIALLY_REFUNDED',
            'REFUNDED','CANCELLED'
        )),
    state_as_of     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,tenant_id,order_id),
    UNIQUE (run_id,tenant_id,source_event_id)
);
```

Khóa `(run_id,tenant_id,order_id)` thể hiện **một state đã chọn trong fixture**. Production phải giữ immutable event history, xử lý các order state revisions và tombstones, không overwrite raw order history chỉ để có one-row snapshot.

### 6.3. Capture deliveries giữ cả lần giao lại

```sql
CREATE TABLE dq_ip_capture_deliveries (
    run_id           TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    delivery_id      TEXT NOT NULL,
    capture_event_id TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    currency         TEXT NOT NULL,
    amount_minor     BIGINT NOT NULL,
    capture_state    TEXT NOT NULL,
    effective_at     TIMESTAMPTZ NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL,
    payload_sig      TEXT NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);
```

`capture_event_id` **không** là unique key ở bảng deliveries: provider có thể gửi **cùng một event hai lần**. Tính uniqueness của business event và tính toàn vẹn payload được xác minh trong **dedup audit view** trước khi cộng tiền.

### 6.4. Refund deliveries liên kết tới capture event

```sql
CREATE TABLE dq_ip_refund_deliveries (
    run_id           TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    delivery_id      TEXT NOT NULL,
    refund_event_id  TEXT NOT NULL,
    capture_event_id TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    currency         TEXT NOT NULL,
    amount_minor     BIGINT NOT NULL,
    refund_state     TEXT NOT NULL,
    effective_at     TIMESTAMPTZ NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL,
    payload_sig      TEXT NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);
```

Source ID của refund và capture **có namespace khác nhau**; dùng `(run,tenant,stream,event_id)` để phân biệt. Nếu reference `capture_event_id` sai, đó là lỗi **referential integrity**, không tự sửa bằng cách gán sang một capture khác của cùng order.

### 6.5. Provider settlement lines

```sql
CREATE TABLE dq_ip_settlements (
    run_id              TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    settlement_event_id TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    order_id            TEXT NOT NULL,
    currency            TEXT NOT NULL,
    fee_minor           BIGINT NOT NULL
        CHECK (fee_minor>=0),
    payout_minor        BIGINT NOT NULL,
    settlement_state    TEXT NOT NULL,
    effective_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,tenant_id,settlement_event_id)
);
```

`payout_minor` trong fixture cho phép giá trị 0 hoặc âm vì **adjustment có thể tồn tại** ở các nhà cung cấp khác, nhưng bài không giả định âm đã là hợp lệ nghiệp vụ. Phải kiểm provider contract và bank ledger. `fee_minor` là số dương để trừ khỏi merchant net, không được tính lặp hai lần.

## 7. Nạp tám orders và các capture deliveries

### 7.1. Orders

```sql
INSERT INTO dq_ip_orders (
    run_id,source_event_id,
    tenant_id,order_id,currency,gross_minor,
    order_state,state_as_of
) VALUES
('RECON-20261210-1200','O-A100',
 'A','O100','USD',10000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A101',
 'A','O101','USD',6000,'REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A102',
 'A','O102','VND',120000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A103',
 'A','O103','USD',8000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A104',
 'A','O104','USD',5000,'CANCELLED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A105',
 'A','O105','USD',4000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A106',
 'A','O106','USD',3000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-B100',
 'B','O100','USD',15000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00');
```

### 7.2. Captures và retry của `C100-1`

```sql
INSERT INTO dq_ip_capture_deliveries (
    run_id,delivery_id,capture_event_id,
    tenant_id,order_id,currency,amount_minor,
    capture_state,effective_at,received_at,payload_sig
) VALUES
('RECON-20261210-1200','CD-01','C100-1',
 'A','O100','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1001'),
('RECON-20261210-1200','CD-02','C100-1',
 'A','O100','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-10 08:30:00+00','pc1001'),
('RECON-20261210-1200','CD-03','C100-2',
 'A','O100','USD',4000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:05:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1002'),
('RECON-20261210-1200','CD-04','C101-1',
 'A','O101','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1011'),
('RECON-20261210-1200','CD-05','C102-1',
 'A','O102','VND',120000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1021'),
('RECON-20261210-1200','CD-06','C103-1',
 'A','O103','USD',5000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1031'),
('RECON-20261210-1200','CD-07','C105-1',
 'A','O105','USD',4000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1051'),
('RECON-20261210-1200','CD-08','C106-1',
 'A','O106','USD',3000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1061'),
('RECON-20261210-1200','CD-09','CB100-1',
 'B','O100','USD',15000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pcb1001'),
('RECON-20261210-1200','CD-10','CX999-1',
 'A','O999','USD',900,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pcx9991');
```

`CD-01` và `CD-02` có cùng **capture_event_id, tenant, currency, amount, state, effective time và payload signature**; chỉ khác delivery identity/receive time. Vì vậy chúng là **hai lần giao cùng một business event**, không phải hai lần thu tiền. Ngược lại, nếu chữ ký hoặc amount khác thì phải báo **event ID content conflict**, không được chọn tùy tiện `ROW_NUMBER=1` rồi công bố.

## 8. Nạp refunds, settlement và expected source manifest

### 8.1. Refunds với một delivery retry và một future-effective event

```sql
INSERT INTO dq_ip_refund_deliveries (
    run_id,delivery_id,refund_event_id,
    capture_event_id,tenant_id,order_id,
    currency,amount_minor,refund_state,
    effective_at,received_at,payload_sig
) VALUES
('RECON-20261210-1200','RD-01','R100-1',
 'C100-1','A','O100','USD',2000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1001'),
('RECON-20261210-1200','RD-02','R100-2',
 'C100-2','A','O100','USD',1000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1002'),
('RECON-20261210-1200','RD-03','R101-1',
 'C101-1','A','O101','USD',6000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1011'),
('RECON-20261210-1200','RD-04','R102-1',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1021'),
('RECON-20261210-1200','RD-05','R102-1',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:20:00+00','pr1021'),
('RECON-20261210-1200','RD-06','R102-2',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:10:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1022'),
('RECON-20261210-1200','RD-07','R105-1',
 'C105-1','A','O105','USD',4500,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:10:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1051'),
('RECON-20261210-1200','RD-08','R106-1',
 'C106-1','A','O106','USD',500,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-11 00:00:00+00',
 TIMESTAMPTZ '2026-12-10 11:00:00+00','pr1061');
```

Refund `R106-1` **đã được nhận trước cutoff nhưng có hiệu lực sau cutoff**. Nó thuộc manifest, phải bảo toàn raw evidence, nhưng không thuộc financial rollup tại `2026-12-10T12:00Z`. Không gọi nó “late arriving”: đây là **future-effective**, khác với late ingestion của một event đã có hiệu lực.

### 8.2. Settlement provider lines

```sql
INSERT INTO dq_ip_settlements (
    run_id,settlement_event_id,tenant_id,order_id,
    currency,fee_minor,payout_minor,
    settlement_state,effective_at
) VALUES
('RECON-20261210-1200','S100','A','O100',
 'USD',100,6900,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S101','A','O101',
 'USD',0,0,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S102','A','O102',
 'VND',800,79200,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S103','A','O103',
 'USD',50,4950,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S105','A','O105',
 'USD',0,0,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S106','A','O106',
 'USD',30,2970,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','SB100','B','O100',
 'USD',150,14850,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00');
```

### 8.3. Manifest độc lập 31 business source events

Trong thực hành, **khai báo expected events bằng dữ liệu được cấp sẵn**, **không** dùng `INSERT ... SELECT FROM observed` để xây expected:

```sql
INSERT INTO dq_ip_expected_events (
    run_id,stream_name,tenant_id,event_id,manifest_ref
)
SELECT
    'RECON-20261210-1200',v.stream_name,
    v.tenant_id,v.event_id,'synthetic:manifest-v1'
FROM (VALUES
    ('ORDER','A','O-A100'),
    ('ORDER','A','O-A101'),
    ('ORDER','A','O-A102'),
    ('ORDER','A','O-A103'),
    ('ORDER','A','O-A104'),
    ('ORDER','A','O-A105'),
    ('ORDER','A','O-A106'),
    ('ORDER','B','O-B100'),
    ('CAPTURE','A','C100-1'),
    ('CAPTURE','A','C100-2'),
    ('CAPTURE','A','C101-1'),
    ('CAPTURE','A','C102-1'),
    ('CAPTURE','A','C103-1'),
    ('CAPTURE','A','C105-1'),
    ('CAPTURE','A','C106-1'),
    ('CAPTURE','B','CB100-1'),
    ('CAPTURE','A','CX999-1'),
    ('REFUND','A','R100-1'),
    ('REFUND','A','R100-2'),
    ('REFUND','A','R101-1'),
    ('REFUND','A','R102-1'),
    ('REFUND','A','R102-2'),
    ('REFUND','A','R105-1'),
    ('REFUND','A','R106-1'),
    ('SETTLEMENT','A','S100'),
    ('SETTLEMENT','A','S101'),
    ('SETTLEMENT','A','S102'),
    ('SETTLEMENT','A','S103'),
    ('SETTLEMENT','A','S105'),
    ('SETTLEMENT','A','S106'),
    ('SETTLEMENT','B','SB100')
) AS v(stream_name,tenant_id,event_id);
```

### 8.4. Ba phép kiểm đếm ban đầu

```sql
SELECT 'ORDER' AS source,COUNT(*) AS physical_rows
FROM dq_ip_orders
UNION ALL
SELECT 'CAPTURE',COUNT(*) FROM dq_ip_capture_deliveries
UNION ALL
SELECT 'REFUND',COUNT(*) FROM dq_ip_refund_deliveries
UNION ALL
SELECT 'SETTLEMENT',COUNT(*) FROM dq_ip_settlements;
```

Kỳ vọng: `ORDER=8, CAPTURE=10, REFUND=8, SETTLEMENT=7`, tổng **33 source rows/deliveries**. Trong manifest **8+9+7+7=31 unique source event identities**. Hai dòng vật lý dư là **exact retries** đã được kiểm tra về nội dung, **không phải hai khoản tiền mới**.

## 9. Đối soát manifest hai chiều trước khi tính tiền

### 9.1. Hợp nhất identity của các source đã quan sát

```sql
CREATE VIEW dq_ip_observed_events AS
SELECT
    run_id,'ORDER'::TEXT AS stream_name,
    tenant_id,source_event_id AS event_id
FROM dq_ip_orders
UNION ALL
SELECT run_id,'CAPTURE'::TEXT,
       tenant_id,capture_event_id
FROM dq_ip_capture_deliveries
UNION ALL
SELECT run_id,'REFUND'::TEXT,
       tenant_id,refund_event_id
FROM dq_ip_refund_deliveries
UNION ALL
SELECT run_id,'SETTLEMENT'::TEXT,
       tenant_id,settlement_event_id
FROM dq_ip_settlements;
```

Đây là **physical observation inventory**, không tự khử các lần giao lại. Để so **manifest membership**, dùng `SELECT DISTINCT` theo `(run,stream,tenant,event)`; để kiểm duplicate payload, dùng event-audit ở bước kế tiếp. Hai việc **khác nhau** và đều cần.

### 9.2. Expected → observed và observed → expected

```sql
-- Missing expected source identities:
WITH observed_keys AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    e.stream_name,e.tenant_id,e.event_id
FROM dq_ip_expected_events AS e
LEFT JOIN observed_keys AS o
  ON o.run_id=e.run_id
 AND o.stream_name=e.stream_name
 AND o.tenant_id=e.tenant_id
 AND o.event_id=e.event_id
WHERE e.run_id='RECON-20261210-1200'
  AND o.event_id IS NULL;
```

```sql
-- Unexpected observed source identities:
WITH observed_keys AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    o.stream_name,o.tenant_id,o.event_id
FROM observed_keys AS o
LEFT JOIN dq_ip_expected_events AS e
  ON e.run_id=o.run_id
 AND e.stream_name=o.stream_name
 AND e.tenant_id=o.tenant_id
 AND e.event_id=o.event_id
WHERE o.run_id='RECON-20261210-1200'
  AND e.event_id IS NULL;
```

**Kỳ vọng:** cả hai truy vấn trả **0 rows**. Điều này nói **source event identity sets khớp manifest synthetic**; **không** nói quan hệ order–capture đúng. `CX999-1` có mặt trong manifest (PSP thật sự đã gửi nó), nhưng **không có order O999**, nên vẫn là **orphan capture**. Source completeness và referential integrity là **hai chiều DQ khác nhau**.

### 9.3. Một báo cáo coverage có một hàng cho mỗi run

```sql
CREATE VIEW dq_ip_source_coverage AS
WITH expected AS (
    SELECT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_expected_events
),
observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
),
frame AS (
    SELECT
        r.run_id,
        (SELECT COUNT(*) FROM expected e
         WHERE e.run_id=r.run_id) AS expected_event_n,
        (SELECT COUNT(*) FROM observed o
         WHERE o.run_id=r.run_id) AS observed_event_n,
        (SELECT COUNT(*) FROM expected e
         LEFT JOIN observed o
           ON o.run_id=e.run_id
          AND o.stream_name=e.stream_name
          AND o.tenant_id=e.tenant_id
          AND o.event_id=e.event_id
         WHERE e.run_id=r.run_id
           AND o.event_id IS NULL) AS missing_event_n,
        (SELECT COUNT(*) FROM observed o
         LEFT JOIN expected e
           ON e.run_id=o.run_id
          AND e.stream_name=o.stream_name
          AND e.tenant_id=o.tenant_id
          AND e.event_id=o.event_id
         WHERE o.run_id=r.run_id
           AND e.event_id IS NULL) AS unexpected_event_n
    FROM dq_ip_runs r
)
SELECT
    r.run_id,r.manifest_verified,r.source_finalized,
    f.expected_event_n,f.observed_event_n,
    f.missing_event_n,f.unexpected_event_n,
    CASE
        WHEN NOT r.manifest_verified
          OR NOT r.source_finalized
          OR f.expected_event_n=0
            THEN 'UNASSESSED_SOURCE_FRAME'
        WHEN f.missing_event_n>0
          OR f.unexpected_event_n>0
            THEN 'SOURCE_IDENTITY_MISMATCH'
        ELSE 'SOURCE_IDENTITY_SETS_MATCHED'
    END AS source_coverage_state
FROM dq_ip_runs AS r
JOIN frame AS f ON f.run_id=r.run_id;
```

**Kỳ vọng:** `expected_event_n=31`, `observed_event_n=31`, `missing_event_n=0`, `unexpected_event_n=0`. View **bắt đầu từ run** nên nếu observed trống vẫn báo thiếu thay vì trả “không có lỗi”. Với empty-batch hợp lệ, cần manifest `declared_zero` có thẩm quyền và một nhánh chính sách riêng; **không** tự PASS khi `expected_event_n=0`.

## 10. Phân biệt retry giống nhau và event ID bị tái sử dụng sai

### 10.1. Capture event audit: so đủ nội dung, không chỉ đếm delivery

```sql
CREATE VIEW dq_ip_capture_event_audit AS
WITH within_run AS (
    SELECT d.*
    FROM dq_ip_capture_deliveries AS d
    JOIN dq_ip_runs AS r ON r.run_id=d.run_id
    WHERE d.received_at<=r.evaluation_as_of
),
grouped AS (
    SELECT
        run_id,tenant_id,capture_event_id,
        COUNT(*) AS delivery_n,
        COUNT(DISTINCT ROW(
            order_id,currency,amount_minor,capture_state,
            effective_at,payload_sig
        )) AS content_variant_n
    FROM within_run
    GROUP BY run_id,tenant_id,capture_event_id
),
ranked AS (
    SELECT d.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                run_id,tenant_id,capture_event_id
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM within_run AS d
)
SELECT
    d.run_id,d.tenant_id,d.capture_event_id,
    d.delivery_id AS representative_delivery_id,
    d.order_id,d.currency,d.amount_minor,
    d.capture_state,d.effective_at,d.received_at,
    d.payload_sig,
    g.delivery_n,g.content_variant_n
FROM ranked AS d
JOIN grouped AS g
  ON g.run_id=d.run_id
 AND g.tenant_id=d.tenant_id
 AND g.capture_event_id=d.capture_event_id
WHERE d.rn=1;
```

`ROW_NUMBER()=1` chỉ định một **delivery minh họa** để dùng sau khi biết `content_variant_n=1`. Nếu một event ID có **hai variants**, phải gắn `EVENT_ID_CONTENT_CONFLICT` và **không** dùng dòng đầu làm “source truth” cho ledger. Cách này giúp ngăn tình huống retry từ upstream dùng lại ID nhưng gửi amount khác.

### 10.2. Refund event audit: capture reference cũng là một phần nội dung

```sql
CREATE VIEW dq_ip_refund_event_audit AS
WITH within_run AS (
    SELECT d.*
    FROM dq_ip_refund_deliveries AS d
    JOIN dq_ip_runs AS r ON r.run_id=d.run_id
    WHERE d.received_at<=r.evaluation_as_of
),
grouped AS (
    SELECT
        run_id,tenant_id,refund_event_id,
        COUNT(*) AS delivery_n,
        COUNT(DISTINCT ROW(
            order_id,capture_event_id,currency,
            amount_minor,refund_state,effective_at,payload_sig
        )) AS content_variant_n
    FROM within_run
    GROUP BY run_id,tenant_id,refund_event_id
),
ranked AS (
    SELECT d.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                run_id,tenant_id,refund_event_id
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM within_run AS d
)
SELECT
    d.run_id,d.tenant_id,d.refund_event_id,
    d.delivery_id AS representative_delivery_id,
    d.capture_event_id,d.order_id,d.currency,
    d.amount_minor,d.refund_state,
    d.effective_at,d.received_at,d.payload_sig,
    g.delivery_n,g.content_variant_n
FROM ranked AS d
JOIN grouped AS g
  ON g.run_id=d.run_id
 AND g.tenant_id=d.tenant_id
 AND g.refund_event_id=d.refund_event_id
WHERE d.rn=1;
```

### 10.3. Kiểm retry của hai stream

```sql
SELECT
    'CAPTURE' AS stream,
    tenant_id,capture_event_id AS event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE delivery_n>1 OR content_variant_n>1
UNION ALL
SELECT
    'REFUND',
    tenant_id,refund_event_id,
    delivery_n,content_variant_n
FROM dq_ip_refund_event_audit
WHERE delivery_n>1 OR content_variant_n>1
ORDER BY stream,event_id;
```

Kỳ vọng:

| Stream | Event | Delivery count | Content variants | Phán quyết |
| --- | --- | ---: | ---: | --- |
| CAPTURE | C100-1 | 2 | 1 | Exact retry |
| REFUND | R102-1 | 2 | 1 | Exact retry |

**Đếm retry không phải đếm trùng tiền.** Trường hợp `content_variant_n>1` phải là HARD finding, dù về mặt kỹ thuật vẫn chọn được một dòng `rn=1`. Ví dụ thay amount của `CD-02` thành 6.100 mà giữ event ID `C100-1`: không có căn cứ chọn 6.000 hay 6.100; ngân sách sai lệch 1% cũng không giải quyết được integrity conflict.

### 10.4. Tránh dedup trên khóa thiếu namespace

Không viết `PARTITION BY capture_event_id` nếu provider chỉ bảo đảm unique ID **trong một tenant/merchant account**. Thiếu `tenant_id` khiến cùng ID của hai merchants bị nhập thành một; thiếu `run/source version` có thể nhập events từ hai snapshots khác. Các ví dụ sử dụng `(run_id,tenant_id,event_id)`, nhưng production còn có thể cần PSP account, gateway, capture kind và provider namespace.

## 11. Chỉ chọn business events đủ điều kiện tại as-of

### 11.1. Captures: phải thành công, đủ hiệu lực, content không mâu thuẫn

```sql
CREATE VIEW dq_ip_capture_eligible AS
SELECT c.*
FROM dq_ip_capture_event_audit AS c
JOIN dq_ip_runs AS r ON r.run_id=c.run_id
WHERE c.content_variant_n=1
  AND c.capture_state='CAPTURED'
  AND c.amount_minor>0
  AND c.effective_at<=r.evaluation_as_of;
```

**Không** dùng `capture_state='AUTHORIZED'`, `'PENDING'` hoặc `'FAILED'` để cộng captured amount. Nhưng các events bị loại vẫn phải được **ghi nhận và phân loại** trong audit, không được drop khỏi denominator nguồn.

### 11.2. Refunds: chỉ trừ thành công ở snapshot hiện tại

```sql
CREATE VIEW dq_ip_refund_eligible AS
SELECT f.*
FROM dq_ip_refund_event_audit AS f
JOIN dq_ip_runs AS r ON r.run_id=f.run_id
WHERE f.content_variant_n=1
  AND f.refund_state='SUCCEEDED'
  AND f.amount_minor>0
  AND f.effective_at<=r.evaluation_as_of;
```

`R106-1` vẫn có trong `dq_ip_refund_event_audit` nhưng **không nằm** trong `dq_ip_refund_eligible` vì thời điểm hiệu lực sau as-of. Trường hợp `refund_state='REQUESTED'` hoặc `'REJECTED'` cũng không được trừ tiền; source contract phải định nghĩa statuses thực.

### 11.3. Xác minh số eligible events

```sql
SELECT 'capture_event' AS category,
       COUNT(*) AS eligible_n
FROM dq_ip_capture_eligible
UNION ALL
SELECT 'refund_event',COUNT(*)
FROM dq_ip_refund_eligible
UNION ALL
SELECT 'future_refund',COUNT(*)
FROM dq_ip_refund_event_audit AS f
JOIN dq_ip_runs AS r ON r.run_id=f.run_id
WHERE f.effective_at>r.evaluation_as_of;
```

Kỳ vọng `capture_event=9` (gồm orphan), `refund_event=6`, `future_refund=1`. Không suy `9 captures=9 orders`; trong số đó **một đơn có hai captures, một order CANCELLED không có capture, một capture orphan**.

### 11.4. Đồng bộ với manifest theo as-of

Manifest 31 business event identities trong fixture là **snapshot inventory**, gồm cả event refund có hiệu lực sau as-of. Kết quả **event membership=31/31** và **eligible refund=6/7** không mâu thuẫn. Trong production cần contract phân biệt **source delivered by cutoff**, **effective as-of** và **expected eventual events**. View nguồn trong mục 9 giả định các bảng đã được pin từ **cùng immutable source snapshot**; nếu bảng còn nhận deliveries sau cutoff, phải áp source-receive watermark và manifest cut-off đồng nhất khi đối soát, không so bản chụp cũ với bảng nguồn đã đổi.

## 12. Kiểm toàn vẹn refund ↔ capture trước khi trừ tiền

### 12.1. Join bằng capture event ID, tenant, order và currency

```sql
CREATE VIEW dq_ip_refund_link_audit AS
SELECT
    r.run_id,r.tenant_id,r.order_id,r.currency,
    r.refund_event_id,r.capture_event_id,
    r.amount_minor AS refund_minor,
    c.amount_minor AS linked_capture_minor,
    CASE
        WHEN c.capture_event_id IS NULL
            THEN 'MISSING_CAPTURE_REFERENCE'
        WHEN c.content_variant_n<>1
            THEN 'CAPTURE_EVENT_CONTENT_CONFLICT'
        WHEN c.order_id<>r.order_id
            THEN 'REFUND_WRONG_ORDER'
        WHEN c.currency<>r.currency
            THEN 'REFUND_CURRENCY_MISMATCH'
        WHEN c.capture_state<>'CAPTURED'
            THEN 'LINKED_CAPTURE_NOT_CAPTURED'
        ELSE 'LINK_OK'
    END AS link_state
FROM dq_ip_refund_eligible AS r
LEFT JOIN dq_ip_capture_event_audit AS c
  ON c.run_id=r.run_id
 AND c.tenant_id=r.tenant_id
 AND c.capture_event_id=r.capture_event_id;
```

**Thứ tự kiểm:** provider ID tồn tại chưa đủ; phải đúng tenant, đúng order, đúng currency và capture đã thành công. Nếu refund tham chiếu capture của một order khác, không “sửa” bằng cách đối chiếu duy nhất order ID của refund.

### 12.2. Những refunds có link hợp lệ

```sql
SELECT
    refund_event_id,tenant_id,order_id,
    capture_event_id,refund_minor,link_state
FROM dq_ip_refund_link_audit
ORDER BY tenant_id,order_id,refund_event_id;
```

Trong fixture, **6/6 eligible refunds có `LINK_OK`**, nhưng điều đó **không đủ để khẳng định refund amounts hợp lệ**: `R105-1` tham chiếu đúng `C105-1` mà số refund **4.500 > capture 4.000**. Kiểm liên kết và kiểm bound tiền phải là **hai quy tắc riêng**.

### 12.3. Kiểm over-refund ở cấp capture

```sql
SELECT
    c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,
    c.amount_minor AS captured_minor,
    COALESCE(SUM(r.refund_minor),0) AS refunded_minor,
    COALESCE(SUM(r.refund_minor),0)
        - c.amount_minor AS over_refund_minor
FROM dq_ip_capture_eligible AS c
LEFT JOIN dq_ip_refund_link_audit AS r
  ON r.run_id=c.run_id
 AND r.tenant_id=c.tenant_id
 AND r.capture_event_id=c.capture_event_id
 AND r.link_state='LINK_OK'
GROUP BY
    c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,c.amount_minor
HAVING COALESCE(SUM(r.refund_minor),0)
       >c.amount_minor
ORDER BY c.tenant_id,c.order_id;
```

**Kỳ vọng:** một capture `A/O105/C105-1`, captured 4.000, refunded 4.500, over 500. Nếu một order có nhiều captures, refund allocations cần kiểm **mỗi capture** lẫn **tổng order**. Không tự chia refund sang capture khác để làm hết lỗi mà thiếu authorization và source correction.

## 13. Phát hiện orphan capture và currency mismatch

### 13.1. Capture có mặt ở PSP nhưng không có order

```sql
CREATE VIEW dq_ip_capture_identity_audit AS
SELECT
    c.run_id,c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,c.amount_minor,
    CASE
        WHEN o.order_id IS NULL
            THEN 'ORPHAN_CAPTURE'
        WHEN o.currency<>c.currency
            THEN 'CAPTURE_CURRENCY_MISMATCH'
        WHEN o.order_state='CANCELLED'
            THEN 'CANCELLED_ORDER_CAPTURED'
        ELSE 'CAPTURE_LINK_OK'
    END AS capture_link_state
FROM dq_ip_capture_eligible AS c
LEFT JOIN dq_ip_orders AS o
  ON o.run_id=c.run_id
 AND o.tenant_id=c.tenant_id
 AND o.order_id=c.order_id;
```

```sql
SELECT
    tenant_id,order_id,capture_event_id,
    amount_minor,capture_link_state
FROM dq_ip_capture_identity_audit
WHERE capture_link_state<>'CAPTURE_LINK_OK';
```

**Kỳ vọng:** đúng một `A/O999/CX999-1`, amount 900 USD, trạng thái `ORPHAN_CAPTURE`. Đây là **một nguồn tài chính thực có thể cần điều tra**, không được drop vì INNER JOIN với `orders` không tìm thấy. Nó cũng không được tự gán vào A/O100 hoặc B/O100 chỉ vì amount gần đúng.

### 13.2. Cờ tiền tệ phải xuất hiện trước financial aggregation

Một capture cùng `tenant+order` nhưng `currency='VND'` trong khi order là USD phải được **quarantine/review**, không cộng thành USD. Tương tự settlement/refund khác currency cần chỉ rõ nguồn đổi currency và tỷ giá nếu PSP thực có chuyển đổi. Fixture không có FX, do đó **currency mismatch là HARD**, không dùng `SUM` xuyên currency.

### 13.3. Ba vấn đề khác nhau trong cùng một lô

```text
SOURCE MANIFEST:
  31/31 event identities present.

DELIVERY UNIQUENESS:
  33 physical rows, 31 business IDs.
  Exact retries: C100-1, R102-1.
  Content conflicts: 0.

BUSINESS REFERENTIAL INTEGRITY:
  Orphan capture: CX999-1 -> A/O999 absent.
  Over-refund linked to a real capture: R105-1.
  Capture shortfall on A/O103.
```

Vì ba nhóm có **mẫu số và ngữ nghĩa khác nhau**, không báo “98% quality” chỉ bằng cách lấy 31/33 hoặc 8/9. **Đủ event IDs theo manifest** hoàn toàn có thể đi cùng **giao dịch sai về quan hệ, amount hoặc lifecycle**.

## 14. Tổng hợp độc lập trước khi ghép order

### 14.1. Financial rollup: một hàng theo `tenant/order/currency`

```sql
CREATE VIEW dq_ip_order_financials AS
WITH captures_by_order AS (
    SELECT
        c.run_id,c.tenant_id,c.order_id,c.currency,
        COUNT(*) AS capture_event_n,
        SUM(c.amount_minor::NUMERIC) AS captured_minor
    FROM dq_ip_capture_eligible AS c
    JOIN dq_ip_capture_identity_audit AS a
      ON a.run_id=c.run_id
     AND a.tenant_id=c.tenant_id
     AND a.capture_event_id=c.capture_event_id
    WHERE a.capture_link_state='CAPTURE_LINK_OK'
    GROUP BY c.run_id,c.tenant_id,c.order_id,c.currency
),
refunds_by_order AS (
    SELECT
        r.run_id,r.tenant_id,r.order_id,r.currency,
        COUNT(*) AS refund_event_n,
        SUM(r.refund_minor::NUMERIC) AS refunded_minor
    FROM dq_ip_refund_link_audit AS r
    JOIN dq_ip_orders AS o
      ON o.run_id=r.run_id
     AND o.tenant_id=r.tenant_id
     AND o.order_id=r.order_id
     AND o.currency=r.currency
    WHERE r.link_state='LINK_OK'
    GROUP BY r.run_id,r.tenant_id,r.order_id,r.currency
),
settlements_by_order AS (
    SELECT
        s.run_id,s.tenant_id,s.order_id,s.currency,
        COUNT(*) AS settlement_line_n,
        SUM(s.fee_minor::NUMERIC) AS fee_minor,
        SUM(s.payout_minor::NUMERIC) AS psp_payout_minor
    FROM dq_ip_settlements AS s
    JOIN dq_ip_runs AS x ON x.run_id=s.run_id
    WHERE s.settlement_state='SETTLED'
      AND s.effective_at<=x.evaluation_as_of
    GROUP BY s.run_id,s.tenant_id,s.order_id,s.currency
),
joined AS (
    SELECT
        o.run_id,o.tenant_id,o.order_id,o.currency,
        o.order_state,o.gross_minor::NUMERIC AS gross_minor,
        COALESCE(c.capture_event_n,0)
            AS capture_event_n,
        COALESCE(c.captured_minor,0::NUMERIC)
            AS captured_minor,
        COALESCE(r.refund_event_n,0)
            AS refund_event_n,
        COALESCE(r.refunded_minor,0::NUMERIC)
            AS refunded_minor,
        COALESCE(s.settlement_line_n,0)
            AS settlement_line_n,
        COALESCE(s.fee_minor,0::NUMERIC)
            AS fee_minor,
        COALESCE(s.psp_payout_minor,0::NUMERIC)
            AS psp_payout_minor
    FROM dq_ip_orders AS o
    LEFT JOIN captures_by_order AS c
      ON c.run_id=o.run_id
     AND c.tenant_id=o.tenant_id
     AND c.order_id=o.order_id
     AND c.currency=o.currency
    LEFT JOIN refunds_by_order AS r
      ON r.run_id=o.run_id
     AND r.tenant_id=o.tenant_id
     AND r.order_id=o.order_id
     AND r.currency=o.currency
    LEFT JOIN settlements_by_order AS s
      ON s.run_id=o.run_id
     AND s.tenant_id=o.tenant_id
     AND s.order_id=o.order_id
     AND s.currency=o.currency
)
SELECT
    j.*,
    j.captured_minor-j.refunded_minor AS net_minor,
    j.captured_minor-j.refunded_minor-j.fee_minor
        AS expected_payout_minor,
    j.psp_payout_minor-
        (j.captured_minor-j.refunded_minor-j.fee_minor)
        AS payout_variance_minor
FROM joined AS j;
```

Điểm mấu chốt: **captures, refunds và settlements được gom độc lập** rồi mới nối vào orders; hai captures của A/O100 không nhân với hai refunds. `NUMERIC` tránh tràn khi `SUM(BIGINT)` trên dataset lớn hơn; Java cũng phải kiểm overflow. Phép `COALESCE=0` chỉ giúp **hiển thị số học**; nếu thiếu required settlement của một order đáng ra có payout khác 0, phải báo finding riêng — không được tự xem missing source là zero-valued event.

### 14.2. Đọc từng order cùng variance

```sql
SELECT
    tenant_id,order_id,currency,order_state,
    gross_minor,captured_minor,refunded_minor,
    net_minor,fee_minor,
    expected_payout_minor,psp_payout_minor,
    payout_variance_minor
FROM dq_ip_order_financials
WHERE run_id='RECON-20261210-1200'
ORDER BY tenant_id,order_id,currency;
```

**Kỳ vọng:** đúng **8 rows**, một hàng/order theo tenant. Các giá trị tương ứng bảng ở mục 4.5; `A/O103` capture thiếu 3.000 nhưng PSP payout từ số capture đã thấy vẫn khớp 4.950; `A/O105` net −500 và variance +500. **PSP variance bằng 0 không chứng minh order gross đã được thu đủ**.

### 14.3. Sum đúng currency và đúng scope

```sql
SELECT
    currency,
    SUM(captured_minor) AS captured_minor,
    SUM(refunded_minor) AS refunded_minor,
    SUM(net_minor) AS merchant_net_minor,
    SUM(fee_minor) AS fee_minor,
    SUM(expected_payout_minor) AS expected_payout_minor,
    SUM(psp_payout_minor) AS psp_payout_minor,
    SUM(payout_variance_minor) AS payout_variance_minor
FROM dq_ip_order_financials
GROUP BY currency
ORDER BY currency;
```

Kết quả mục tiêu:

| Currency | Capture | Refund | Net | Fee | Expected payout | PSP payout | Variance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USD (minor) | **43.000** | **13.500** | **29.500** | **330** | **29.170** | **29.670** | **+500** |
| VND (minor) | **120.000** | **40.000** | **80.000** | **800** | **79.200** | **79.200** | 0 |

`CX999-1` không được cộng vào tài chính của các orders hợp lệ, **nhưng vẫn nằm trong danh sách finding bắt buộc**. Nếu đếm tổng capture source USD là 43.900 mà financials chỉ cho 43.000, đó là tín hiệu orphan900 cần giải thích, không được tự chấp nhận “mất” 900. Không cộng hai hàng currency thành một số tiền duy nhất.

## 15. Kiểm settlement có nguồn và đồng tiền chính xác

### 15.1. Không để settlement của order khác bị nối sai

```sql
CREATE VIEW dq_ip_settlement_identity_audit AS
SELECT
    s.run_id,s.tenant_id,s.order_id,s.currency,
    s.settlement_event_id,s.fee_minor,s.payout_minor,
    CASE
        WHEN o.order_id IS NULL
            THEN 'ORPHAN_SETTLEMENT'
        WHEN o.currency<>s.currency
            THEN 'SETTLEMENT_CURRENCY_MISMATCH'
        WHEN s.settlement_state<>'SETTLED'
            THEN 'SETTLEMENT_NOT_FINAL'
        ELSE 'SETTLEMENT_LINK_OK'
    END AS settlement_link_state
FROM dq_ip_settlements AS s
LEFT JOIN dq_ip_orders AS o
  ON o.run_id=s.run_id
 AND o.tenant_id=s.tenant_id
 AND o.order_id=s.order_id;
```

```sql
SELECT *
FROM dq_ip_settlement_identity_audit
WHERE settlement_link_state<>'SETTLEMENT_LINK_OK';
```

**Kỳ vọng:** 0 rows. Nếu PSP statement cho một order không tồn tại, hoặc currency khác, không được cộng ngầm vào bucket chung. Trường hợp PSP có FX settlement được giải quyết bằng **separate FX contract/ledger**, không bỏ điều kiện currency.

### 15.2. Không coi `settlement_line_n=0` luôn sai

Với A/O104 CANCELLED, không capture/refund/fee và expected payout 0 ⇒ thiếu settlement line **được phép** theo fixture. Với một order còn expected payout 4.950 nhưng không có settlement line, cần phân biệt **PSP settlement chưa chốt**, **provider reporting lag** và **missing source** bằng published manifest/settlement cutoff; không tự gán 0 rồi kết luận PSP không trả tiền.

```sql
SELECT
    tenant_id,order_id,currency,
    expected_payout_minor,settlement_line_n
FROM dq_ip_order_financials
WHERE settlement_line_n=0
  AND expected_payout_minor<>0;
```

Kỳ vọng **0 rows** trong fixture. Trong production, rule này cần thêm `settlement_due_at` và settlement completeness manifest; nếu chưa đến kỳ chi trả thì trạng thái là `PENDING_SETTLEMENT`, không tự HARD FAIL chỉ vì thiếu dòng tạm thời.

### 15.3. Định nghĩa variance và tolerances

`payout_variance_minor = PSP payout − (captured − succeeded refund − fee)`, theo đúng order/currency/snapshot. Với tài chính critical, một variance **1 minor unit** có thể vẫn cần điều tra, tùy hợp đồng rounding/fees và currency exponent. Không áp `ABS(variance)<=100` chung cho USD và VND: 100 minor USD là 1 USD, nhưng 100 minor VND là 100 VND. Mọi tolerance (nếu được phép) phải **theo currency, merchant, provider, fee type, rounding method và approved policy**.

## 16. Tạo phát hiện DQ có đủ nguyên nhân và mức chênh lệch

### 16.1. Findings là kết quả kiểm tra, không phải bản ghi đã “sửa”

```sql
CREATE VIEW dq_ip_findings AS
SELECT
    run_id,
    'CAPTURE_SHORTFALL'::TEXT AS rule_id,
    tenant_id,order_id,currency,
    gross_minor-captured_minor AS delta_minor,
    'synthetic:orders-vs-captures'::TEXT
        AS evidence_ref
FROM dq_ip_order_financials
WHERE order_state<>'CANCELLED'
  AND captured_minor<gross_minor

UNION ALL
SELECT
    run_id,'OVER_REFUND',tenant_id,order_id,currency,
    refunded_minor-captured_minor,
    'synthetic:refunds-vs-captures'
FROM dq_ip_order_financials
WHERE refunded_minor>captured_minor

UNION ALL
SELECT
    run_id,'PSP_PAYOUT_VARIANCE',tenant_id,order_id,
    currency,payout_variance_minor,
    'synthetic:psp-vs-expected-payout'
FROM dq_ip_order_financials
WHERE payout_variance_minor<>0

UNION ALL
SELECT
    run_id,'ORPHAN_CAPTURE',
    tenant_id,order_id,currency,
    amount_minor::NUMERIC,
    'synthetic:missing-order-reference'
FROM dq_ip_capture_identity_audit
WHERE capture_link_state='ORPHAN_CAPTURE';
```

**Kỳ vọng 4 rule findings**, không phải 4 independent root causes. Hai findings trên A/O105 (OVER_REFUND và PSP_PAYOUT_VARIANCE) có thể xuất phát từ cùng refund sai hoặc một PSP adjustment chưa ghi vào fixture. Điều tra phải **correlate** findings và nguồn thẩm quyền, không tự gộp 500+500 thành “1.000 tiền mất”.

### 16.2. Xem những lỗi đã xác nhận

```sql
SELECT
    rule_id,tenant_id,order_id,currency,
    delta_minor,evidence_ref
FROM dq_ip_findings
ORDER BY tenant_id,order_id,rule_id;
```

| Rule | Tenant/order | Currency | Delta minor | Giải thích |
| --- | --- | --- | ---: | --- |
| `CAPTURE_SHORTFALL` | A/O103 | USD | **+3.000** | Gross8.000 nhưng captured5.000 |
| `OVER_REFUND` | A/O105 | USD | **+500** | Succeeded refunds vượt captured |
| `PSP_PAYOUT_VARIANCE` | A/O105 | USD | **+500** | PSP0 trừ expected−500 |
| `ORPHAN_CAPTURE` | A/O999 | USD | **+900** | Capture không tìm được order |

**Không tự tính “tổng lỗi 4.900”** bằng cách cộng bốn dòng: chúng đo **chênh lệch khác bản chất**, có thể chồng lên nhau và thuộc các vị trí lifecycle khác nhau. DQ metrics cần đếm rule findings và impacted logical keys theo **grain xác định**, không gộp mọi `delta_minor` thành một đại lượng tài chính.

### 16.3. Những rule vẫn cần kiểm ngoài bốn findings của fixture

Ví dụ chi tiết:

```sql
-- Duplicate event IDs whose content differs:
SELECT tenant_id,capture_event_id,content_variant_n
FROM dq_ip_capture_event_audit
WHERE content_variant_n>1;

SELECT tenant_id,refund_event_id,content_variant_n
FROM dq_ip_refund_event_audit
WHERE content_variant_n>1;

-- Invalid refund-to-capture link:
SELECT tenant_id,refund_event_id,link_state
FROM dq_ip_refund_link_audit
WHERE link_state<>'LINK_OK';

-- Settlement-to-order conflicts:
SELECT tenant_id,settlement_event_id,settlement_link_state
FROM dq_ip_settlement_identity_audit
WHERE settlement_link_state<>'SETTLEMENT_LINK_OK';
```

Trong fixture tất cả các query này trả **0 rows**. Production gate phải lưu **rule execution state/coverage** của chúng thay vì hiểu `0 rows` là PASS nếu view chưa chạy, nguồn trống hoặc chưa có complete manifest. Những dòng invalid captures/refunds **bị loại khỏi financial rollup** cũng cần findings; không được dựa riêng vào bốn union branches minh họa.

### 16.4. Lỗi trạng thái đơn hàng và lý do không suy từ payout

Trong fixture, `A/O103` có `order_state='PAID'` nhưng captured thiếu 3.000; theo hợp đồng demo, đó là **CAPTURE_SHORTFALL**. Trong hệ cho phép **partial capture hợp lệ** hoặc order có nhiều shipments, chỉ so gross nếu rule contract đòi capture đủ tại cutoff. Tương tự, `REFUNDED` phải có refund hoàn tất phù hợp (A/O101), nhưng status label từ order service có thể stale so với PSP; cần nguồn/event ordering, không tự ghi `order_state='REFUNDED'` chỉ vì tính toán net=0.

## 17. Sáu chiều DATA_QUALITY trong cùng một bài

| Chiều | Rule minh họa | Bằng chứng và mẫu số |
| --- | --- | --- |
| **Đầy đủ** | Expected↔observed source IDs; settlement lẽ ra đã đến chưa? | Manifest 31 identities; missing/unexpected count; due-by cutoff |
| **Hợp lệ** | Amount dương, currency thuộc contract, state hợp lệ, capture/refund type | Per-event validation; invalid vẫn có finding |
| **Chính xác** | Captured so order gross, refund so captured balance, fee/payout so PSP | Confirmed authoritative source refs; delta minor/currency |
| **Nhất quán** | Tenant/order/currency/reference và state lifecycle phải khớp | Exact per-key joins, cross-source agreement |
| **Duy nhất** | Một business event ID không được đếm hai lần; retry cùng payload cho phép | Physical deliveries 33 nhưng business IDs 31; variant checks |
| **Kịp thời** | Chỉ events đủ hiệu lực tại as-of; phát hiện late/missing settlement | `effective_at`, `received_at`, cutoff, source watermark |

### 17.1. Những chiều có thể cùng FAIL trên một order

`A/O105` có **refund vượt captured 500**, một lỗi accuracy/integrity; đồng thời provider payout có variance +500, một lỗi consistency/reconciliation. Không nên đếm thành “hai lần mất 500” mà cần **gom evidence theo một incident/root cause**; vẫn giữ **hai rule findings** vì kiểm ở hai ranh giới khác nhau.

### 17.2. Một source hoàn chỉnh chưa chắc là source đúng nghiệp vụ

Manifest 31/31 chứng minh set identity đã nhận đúng **theo synthetic manifest**; `CX999-1` vẫn **orphan**. Một refund `SUCCEEDED` có signature hợp lệ vẫn có thể over-refund. Không gọi **COMPLETE=ACCURATE** hoặc **UNIQUE=VALID**.

### 17.3. Timeliness cần tách “chưa có hiệu lực” và “đến muộn”

`R106-1` received **trước** as-of nhưng effective sau as-of, nên excluded từ financial state tại cutoff. Một refund **effective trước nhưng received sau** cutoff là *late arriving*, có thể yêu cầu restatement hoặc phiên bản mới. Watermark không tự xác nhận source manifest; một event đến muộn có thể làm đổi captured/refunded totals và settlement variance lịch sử.

## 18. Rule catalog và rủi ro phát hành

### 18.1. Phân loại theo hậu quả nghiệp vụ

| Rule ID | Loại | Đơn vị kiểm | Kỳ vọng fixture | Hành động |
| --- | --- | --- | --- | --- |
| `SOURCE_MANIFEST_COMPLETE` | HARD | Source event identities | 31/31, 0 missing/unexpected | Missing → UNASSESSED/HOLD |
| `CAPTURE_EVENT_CONTENT_UNIQUE` | HARD | Capture ID | 9 event IDs, 1 exact retry | Conflicting payload → BLOCK |
| `REFUND_EVENT_CONTENT_UNIQUE` | HARD | Refund ID | 7 event IDs, 1 exact retry | Conflicting payload → BLOCK |
| `ORDER_CAPTURE_BALANCE` | HARD theo demo | Order/currency | A/O103 thiếu 3.000 | BLOCK khi due/full capture contract yêu cầu |
| `REFUND_NOT_OVER_CAPTURE` | HARD | Capture/order/currency | A/O105 vượt 500 | BLOCK |
| `REFUND_REFERENCES_CAPTURE` | HARD | Refund event | 6/6 eligible links OK | Invalid/unknown → BLOCK/UNASSESSED |
| `NO_ORPHAN_CAPTURE` | HARD | Capture event | A/O999 amount900 orphan | BLOCK |
| `CURRENCY_MATCH` | HARD | Cross-source key | Không mismatch | Mismatch → BLOCK |
| `SETTLEMENT_VARIANCE_ZERO` | HARD theo demo | Order/currency | A/O105 variance +500 | BLOCK; điều tra provider fee/adjustment |
| `ORDER_STATUS_STATEFUL` | HARD hoặc BUDGET theo product | Order state | O104 cancelled=0; O101 refunded=0 net | Lỗi theo policy |
| `FUTURE_EFFECTIVE_MONITOR` | MONITOR | Refund event | R106-1 future1 | Ghi monitoring, không trừ sớm |
| `DUPLICATE_DELIVERY_MONITOR` | MONITOR | Delivery attempt | 2 exact retries | Monitor ingestion health |

**HARD không đồng nghĩa “bắt mọi chênh lệch bất kỳ không cần xác minh”.** Trong hệ thực, một order có payment plan/authorized partial capture, các settlement do PSP payout theo batch, FX conversion, reserve hoặc chargeback. Chính sách phải có **contract và cutoff** rõ. Bài **giả định thu đủ gross** cho PAID/PARTIALLY_REFUNDED/REFUNDED tại cutoff và payout có một line/order, vì vậy A/O103/A/O105 bị chặn.

### 18.2. Phân biệt confirmed FAIL và unknown

```text
HARD_FAIL_CONFIRMED:
  a source-authoritative rule detects a violation
  -> BLOCK, even if other rules still unknown.

UNASSESSED_SOURCE:
  expected manifest / partition / event identity missing
  -> HOLD; cannot infer no errors.

UNASSESSED_RULE:
  rule ERROR/PENDING/NOT_RUN, incorrect scope/version
  -> HOLD unless known confirmed blocker already exists.

REVIEW_REQUIRED:
  all required checks finished and in policy
  -> business owner approval still separate.

PUBLISHED:
  authorization and versioned publication completed;
  not produced by this SQL/Java fixture.
```

Một lô có confirmed over-refund **cần chặn** ngay cả khi PSP statement còn đang chờ; nhưng cũng phải giữ tình trạng **unassessed** để sau correction không tự nhảy sang PASS.

### 18.3. Nhiều findings không chứng minh nhiều incidents độc lập

`CAPTURE_SHORTFALL` của O103, `OVER_REFUND` và `PSP_VARIANCE` của O105, `ORPHAN_CAPTURE` của O999 là **4 rule findings, 3 order keys bị ảnh hưởng**. Điều tra root cause có thể cho thấy 4 hoặc ít hơn sự cố nguồn khác nhau. Đừng tự cộng mọi delta thành một “financial loss” duy nhất.

## 19. SQL: một decision envelope cho run

### 19.1. Đếm các kiểm tra hard ngoài four findings

```sql
CREATE VIEW dq_ip_integrity_counters AS
WITH run_frame AS (
    SELECT run_id FROM dq_ip_runs
)
SELECT
    r.run_id,
    (SELECT COUNT(*) FROM dq_ip_findings f
     WHERE f.run_id=r.run_id) AS financial_finding_n,
    (SELECT COUNT(*)
     FROM dq_ip_capture_event_audit c
     WHERE c.run_id=r.run_id
       AND c.content_variant_n>1)
       AS capture_content_conflict_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_event_audit f
     WHERE f.run_id=r.run_id
       AND f.content_variant_n>1)
       AS refund_content_conflict_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_link_audit f
     WHERE f.run_id=r.run_id AND f.link_state<>'LINK_OK')
       AS invalid_refund_link_n,
    (SELECT COUNT(*)
     FROM dq_ip_capture_identity_audit c
     WHERE c.run_id=r.run_id
       AND c.capture_link_state IN (
           'CAPTURE_CURRENCY_MISMATCH',
           'CANCELLED_ORDER_CAPTURED'
       )) AS capture_other_invalid_n,
    (SELECT COUNT(*)
     FROM dq_ip_settlement_identity_audit s
     WHERE s.run_id=r.run_id
       AND s.settlement_link_state
           <>'SETTLEMENT_LINK_OK')
       AS settlement_identity_invalid_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_event_audit f
     JOIN dq_ip_runs x ON x.run_id=f.run_id
     WHERE f.run_id=r.run_id
       AND f.effective_at>x.evaluation_as_of)
       AS future_refund_n
FROM run_frame AS r;
```

**Kỳ vọng:** `financial_finding_n=4`, tất cả các counters conflict/invalid link/currency/settlement identity bằng **0**, `future_refund_n=1`. Các counters cố ý tách những lỗi finance và source integrity khác loại; production nên có **rule result state, evaluated_count, expected_count, evidence ref**, không chỉ counts.

### 19.2. Tính gate recommendation với cờ riêng

```sql
CREATE VIEW dq_ip_gate_preview AS
SELECT
    x.run_id,x.policy_version,x.source_snapshot_ref,
    s.expected_event_n,s.observed_event_n,
    s.missing_event_n,s.unexpected_event_n,
    s.source_coverage_state,
    i.financial_finding_n,
    i.capture_content_conflict_n,
    i.refund_content_conflict_n,
    i.invalid_refund_link_n,
    i.capture_other_invalid_n,
    i.settlement_identity_invalid_n,
    i.future_refund_n,
    (
        i.financial_finding_n
       +i.capture_content_conflict_n
       +i.refund_content_conflict_n
       +i.invalid_refund_link_n
       +i.capture_other_invalid_n
       +i.settlement_identity_invalid_n
    ) AS confirmed_rule_finding_n,
    CASE
        WHEN (
            i.financial_finding_n
           +i.capture_content_conflict_n
           +i.refund_content_conflict_n
           +i.invalid_refund_link_n
           +i.capture_other_invalid_n
           +i.settlement_identity_invalid_n
        )>0
            THEN 'BLOCK_CONFIRMED'
        WHEN s.source_coverage_state
             <>'SOURCE_IDENTITY_SETS_MATCHED'
            THEN 'UNASSESSED_SOURCE_SCOPE'
        ELSE 'REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS'
    END AS gate_recommendation
FROM dq_ip_runs AS x
JOIN dq_ip_source_coverage AS s
  ON s.run_id=x.run_id
JOIN dq_ip_integrity_counters AS i
  ON i.run_id=x.run_id;
```

### 19.3. Đọc kết quả preview

```sql
SELECT
    run_id,expected_event_n,observed_event_n,
    missing_event_n,unexpected_event_n,
    financial_finding_n,future_refund_n,
    confirmed_rule_finding_n,gate_recommendation
FROM dq_ip_gate_preview;
```

Kỳ vọng:

```text
run_id: RECON-20261210-1200
expected_event_n: 31
observed_event_n: 31
missing_event_n: 0
unexpected_event_n: 0
financial_finding_n: 4
future_refund_n: 1 (monitor-only)
confirmed_rule_finding_n: 4
gate_recommendation: BLOCK_CONFIRMED
approved: NO
published: NO
```

**Giới hạn rõ:** `dq_ip_gate_preview` là phép minh họa **một số HARD checks**, không tự biết tất cả obligations của payment provider/data product. Nhánh `REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS` chỉ có nghĩa **chưa phát hiện lỗi trong các kiểm đã chạy**, **không** đồng nghĩa all-production-rules PASS. Cửa phát hành thật phải dựa trên **independent expected rule manifest, evidence coverage, as-of authoritative snapshots, approval và transaction guard**. Không dùng view này làm service tự publish.

## 20. Phân tích các tình huống khiến tổng tiền che lỗi

### 20.1. Orphan 900 và capture shortfall không phải phần bù

Order `A/O103` thiếu capture3.000; `A/O999` thừa orphan900. Nếu chỉ so tổng capture với tổng gross, có thể thấy một chênh lệch 2.100 thay vì hai nguyên nhân riêng. Một payment đáng lẽ thuộc order khác không thể tùy tiện phân bổ để làm aggregate khớp.

### 20.2. Settlement khớp nhưng order vẫn sai

`A/O103` nhận đúng PSP payout **4.950** cho capture5.000 và fee50; settlement variance=0. Nhưng gross8.000, capture shortfall=3.000. Vì vậy phải có **hai cửa độc lập**: order↔capture, và capture/refund/fee↔PSP payout.

### 20.3. Duplicate delivery làm revenue/refund sai dù IDs đủ

Nếu cộng capture deliveries thay vì distinct capture events, `A/O100` captured sẽ **16.000** thay vì 10.000. Nếu cộng refund deliveries, `A/O102` refunded sẽ **60.000 VND** thay vì 40.000, net còn **60.000** thay vì 80.000. Manifest set vẫn 31/31 vì duplicate source event ID không làm thay đổi **distinct** membership.

### 20.4. Hoàn tiền sau cutoff ảnh hưởng phiên lịch sử

`R106-1` nếu bị trừ sớm, order A/O106 net sẽ thành **2.500** thay vì **3.000 USD minor** và expected payout thành 2.470 thay vì 2.970. PSP statement hiện tại 2.970 làm variance **+500 giả**. Đúng là ghi `future_effective_refund=1`, không trừ trước effective time.

### 20.5. Group theo order ID thiếu tenant gây “trùng” giả

`A/O100` net7.000, `B/O100` net15.000; nếu group theo `order_id='O100'` toàn hệ thống, query có thể gộp thành22.000 USD minor và báo một order sai lệch kỳ quặc. Group/sort/uniqueness cần **tenant và source namespace**.

### 20.6. Không cộng tiền khác currency

Nếu một dashboard tổng hợp `USD captured43.000 + VND captured120.000` thành `163.000` mà không có FX rate/time/version, giá trị không có nghĩa. Khi cần báo cáo quy đổi, lưu **nguồn FX authority, rate timestamp, rounding, per-transaction conversion grain và original currency amounts**, không thay dữ liệu gốc bằng số đã quy đổi.

## 21. Java 17: viết một bộ đối soát độc lập với SQL

Chương trình `OrderPaymentRefundReconciliationDemo` dưới đây **không dùng database**, chỉ dữ liệu synthetic. Nó được thiết kế theo cùng **bốn nguồn, 31 expected event IDs, hai retry, một future refund và ba khóa có vấn đề** để người học có thể so **kết quả độc lập** với PostgreSQL thay vì tin một query duy nhất.

### 21.1. Những bất biến Java phải bảo vệ

1. Một lần giao nhận (`delivery_id`) khác một business event (`capture_event_id/refund_event_id`).
2. Hai deliveries cùng event ID phải **giống payload**; nếu khác, **không chọn “bản mới nhất” để cộng**.
3. Event ID thuộc namespace có **stream và tenant**.
4. Refund phải tham chiếu **capture event đúng** và chưa có hiệu lực sau `as_of`.
5. Order có key `tenant+order+currency`; không gộp O100 của A và B.
6. Mọi cộng/trừ tiền dùng `Math.addExact/Math.subtractExact`; xử lý overflow thành DQ error, không wrap quanh số âm.
7. Orphan capture không mất dấu khi join order.
8. Các currency sums được giữ **riêng**; không tự chuyển USD ↔ VND.
9. “Bộ kiểm tìm được 4 findings” **không** nghĩa 4 giao dịch đã được hoàn tiền sai; mỗi rule có grain khác nhau.
10. Gate chỉ phát **khuyến nghị**, không thực hiện settlement/refund/publish.

### 21.2. Mã Java 17 hoàn chỉnh — phần loại dữ liệu và fixture

Các phần mã trong mục 21.2–21.5 **ghép nối liên tiếp trong một tệp** `OrderPaymentRefundReconciliationDemo.java`; toàn bộ chỉ dùng JDK 17. Không cần thư viện PSP hoặc mạng. Đây là **mô phỏng**, không triển khai lên hệ thanh toán thực.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class OrderPaymentRefundReconciliationDemo {
    static final Instant AS_OF =
        Instant.parse("2026-12-10T12:00:00Z");
    static final Instant CAPTURE_AT =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Instant REFUND_AT =
        Instant.parse("2026-12-09T10:00:00Z");
    static final Instant RECEIVED_AT =
        Instant.parse("2026-12-10T09:00:00Z");
    static final Instant FUTURE_REFUND_AT =
        Instant.parse("2026-12-11T00:00:00Z");

    record OrderRef(String tenant,String order) {}
    record MoneyKey(
        String tenant,String order,String currency
    ) {}
    record EventKey(
        String stream,String tenant,String eventId
    ) {}
    record Order(
        String sourceEventId,
        String tenant,String order,String currency,
        long grossMinor,String orderState
    ) {}
    record CaptureDelivery(
        String deliveryId,String eventId,
        String tenant,String order,String currency,
        long amountMinor,String state,
        Instant effectiveAt,Instant receivedAt,
        String payloadSignature
    ) {}
    record RefundDelivery(
        String deliveryId,String eventId,
        String captureEventId,
        String tenant,String order,String currency,
        long amountMinor,String state,
        Instant effectiveAt,Instant receivedAt,
        String payloadSignature
    ) {}
    record Settlement(
        String eventId,String tenant,
        String order,String currency,
        long feeMinor,long payoutMinor,
        String state,Instant effectiveAt
    ) {}
    record Finding(
        String rule,String tenant,String order,
        String currency,long deltaMinor
    ) {}
    record ReconciledOrder(
        MoneyKey key,String orderState,long gross,
        long captured,long refunded,long net,
        long fee,long expectedPayout,long providerPayout,
        long variance
    ) {}
    record Summary(
        int expectedSourceEvents,int observedSourceEvents,
        int missingSourceEvents,int unexpectedSourceEvents,
        int physicalSourceRows,int captureBusinessEvents,
        int refundBusinessEvents,int eligibleRefunds,
        int futureRefunds,
        List<ReconciledOrder> orders,
        List<Finding> findings,String recommendation
    ) {}

    record CapturePayload(
        String order,String currency,long amount,
        String state,Instant effectiveAt,
        String payloadSignature
    ) {}
    record RefundPayload(
        String order,String captureEventId,
        String currency,long amount,String state,
        Instant effectiveAt,String payloadSignature
    ) {}

    static final class Ledger {
        long captured;
        long refunded;
        long fee;
        long providerPayout;
        int settlementLines;

        void addCapture(long amount) {
            captured=Math.addExact(captured,amount);
        }
        void addRefund(long amount) {
            refunded=Math.addExact(refunded,amount);
        }
        void addSettlement(long chargedFee,long payout) {
            fee=Math.addExact(fee,chargedFee);
            providerPayout=Math.addExact(
                providerPayout,payout
            );
            settlementLines++;
        }
    }

    static List<Order> fixtureOrders() {
        return List.of(
            new Order("O-A100","A","O100","USD",
                10000,"PARTIALLY_REFUNDED"),
            new Order("O-A101","A","O101","USD",
                6000,"REFUNDED"),
            new Order("O-A102","A","O102","VND",
                120000,"PARTIALLY_REFUNDED"),
            new Order("O-A103","A","O103","USD",
                8000,"PAID"),
            new Order("O-A104","A","O104","USD",
                5000,"CANCELLED"),
            new Order("O-A105","A","O105","USD",
                4000,"PARTIALLY_REFUNDED"),
            new Order("O-A106","A","O106","USD",
                3000,"PAID"),
            new Order("O-B100","B","O100","USD",
                15000,"PAID")
        );
    }

    static CaptureDelivery capture(
        String delivery,String event,String tenant,
        String order,String currency,long amount,
        String signature,Instant received
    ) {
        return new CaptureDelivery(
            delivery,event,tenant,order,currency,amount,
            "CAPTURED",CAPTURE_AT,received,signature
        );
    }

    static List<CaptureDelivery> fixtureCaptures() {
        return List.of(
            capture("CD-01","C100-1","A","O100","USD",
                6000,"pc1001",RECEIVED_AT),
            capture("CD-02","C100-1","A","O100","USD",
                6000,"pc1001",Instant.parse(
                    "2026-12-10T09:20:00Z"
                )),
            capture("CD-03","C100-2","A","O100","USD",
                4000,"pc1002",RECEIVED_AT),
            capture("CD-04","C101-1","A","O101","USD",
                6000,"pc1011",RECEIVED_AT),
            capture("CD-05","C102-1","A","O102","VND",
                120000,"pc1021",RECEIVED_AT),
            capture("CD-06","C103-1","A","O103","USD",
                5000,"pc1031",RECEIVED_AT),
            capture("CD-07","C105-1","A","O105","USD",
                4000,"pc1051",RECEIVED_AT),
            capture("CD-08","C106-1","A","O106","USD",
                3000,"pc1061",RECEIVED_AT),
            capture("CD-09","CB100-1","B","O100","USD",
                15000,"pcb1001",RECEIVED_AT),
            capture("CD-10","CX999-1","A","O999","USD",
                900,"pcx9991",RECEIVED_AT)
        );
    }

    static RefundDelivery refund(
        String delivery,String event,String linkedCapture,
        String tenant,String order,String currency,
        long amount,String signature,
        Instant effective
    ) {
        return new RefundDelivery(
            delivery,event,linkedCapture,
            tenant,order,currency,amount,"SUCCEEDED",
            effective,RECEIVED_AT,signature
        );
    }

    static List<RefundDelivery> fixtureRefunds() {
        return List.of(
            refund("RD-01","R100-1","C100-1",
                "A","O100","USD",2000,"pr1001",REFUND_AT),
            refund("RD-02","R100-2","C100-2",
                "A","O100","USD",1000,"pr1002",REFUND_AT),
            refund("RD-03","R101-1","C101-1",
                "A","O101","USD",6000,"pr1011",REFUND_AT),
            refund("RD-04","R102-1","C102-1",
                "A","O102","VND",20000,"pr1021",REFUND_AT),
            refund("RD-05","R102-1","C102-1",
                "A","O102","VND",20000,"pr1021",REFUND_AT),
            refund("RD-06","R102-2","C102-1",
                "A","O102","VND",20000,"pr1022",REFUND_AT),
            refund("RD-07","R105-1","C105-1",
                "A","O105","USD",4500,"pr1051",REFUND_AT),
            refund("RD-08","R106-1","C106-1",
                "A","O106","USD",500,"pr1061",
                FUTURE_REFUND_AT)
        );
    }

    static List<Settlement> fixtureSettlements() {
        Instant settlementAt=
            Instant.parse("2026-12-10T09:00:00Z");
        return List.of(
            new Settlement("S100","A","O100","USD",
                100,6900,"SETTLED",settlementAt),
            new Settlement("S101","A","O101","USD",
                0,0,"SETTLED",settlementAt),
            new Settlement("S102","A","O102","VND",
                800,79200,"SETTLED",settlementAt),
            new Settlement("S103","A","O103","USD",
                50,4950,"SETTLED",settlementAt),
            new Settlement("S105","A","O105","USD",
                0,0,"SETTLED",settlementAt),
            new Settlement("S106","A","O106","USD",
                30,2970,"SETTLED",settlementAt),
            new Settlement("SB100","B","O100","USD",
                150,14850,"SETTLED",settlementAt)
        );
    }

    // The expected list is authored separately from
    // observed collections; DO NOT derive it from them.
    static Set<EventKey> expectedManifest() {
        return Set.of(
            new EventKey("ORDER","A","O-A100"),
            new EventKey("ORDER","A","O-A101"),
            new EventKey("ORDER","A","O-A102"),
            new EventKey("ORDER","A","O-A103"),
            new EventKey("ORDER","A","O-A104"),
            new EventKey("ORDER","A","O-A105"),
            new EventKey("ORDER","A","O-A106"),
            new EventKey("ORDER","B","O-B100"),
            new EventKey("CAPTURE","A","C100-1"),
            new EventKey("CAPTURE","A","C100-2"),
            new EventKey("CAPTURE","A","C101-1"),
            new EventKey("CAPTURE","A","C102-1"),
            new EventKey("CAPTURE","A","C103-1"),
            new EventKey("CAPTURE","A","C105-1"),
            new EventKey("CAPTURE","A","C106-1"),
            new EventKey("CAPTURE","B","CB100-1"),
            new EventKey("CAPTURE","A","CX999-1"),
            new EventKey("REFUND","A","R100-1"),
            new EventKey("REFUND","A","R100-2"),
            new EventKey("REFUND","A","R101-1"),
            new EventKey("REFUND","A","R102-1"),
            new EventKey("REFUND","A","R102-2"),
            new EventKey("REFUND","A","R105-1"),
            new EventKey("REFUND","A","R106-1"),
            new EventKey("SETTLEMENT","A","S100"),
            new EventKey("SETTLEMENT","A","S101"),
            new EventKey("SETTLEMENT","A","S102"),
            new EventKey("SETTLEMENT","A","S103"),
            new EventKey("SETTLEMENT","A","S105"),
            new EventKey("SETTLEMENT","A","S106"),
            new EventKey("SETTLEMENT","B","SB100")
        );
    }

    static Set<EventKey> observedIdentities(
        List<Order> orders,
        List<CaptureDelivery> captures,
        List<RefundDelivery> refunds,
        List<Settlement> settlements
    ) {
        Set<EventKey> observed=new HashSet<>();
        for (Order o:orders) {
            observed.add(new EventKey(
                "ORDER",o.tenant(),o.sourceEventId()
            ));
        }
        for (CaptureDelivery c:captures) {
            observed.add(new EventKey(
                "CAPTURE",c.tenant(),c.eventId()
            ));
        }
        for (RefundDelivery r:refunds) {
            observed.add(new EventKey(
                "REFUND",r.tenant(),r.eventId()
            ));
        }
        for (Settlement s:settlements) {
            observed.add(new EventKey(
                "SETTLEMENT",s.tenant(),s.eventId()
            ));
        }
        return observed;
    }

    static void addFinding(
        List<Finding> findings,String rule,
        String tenant,String order,String currency,
        long delta
    ) {
        findings.add(new Finding(
            rule,tenant,order,currency,delta
        ));
    }

    static Map<EventKey,CaptureDelivery>
    uniqueCaptureEvents(
        List<CaptureDelivery> deliveries,
        Instant cutoff,List<Finding> findings
    ) {
        Map<EventKey,List<CaptureDelivery>> groups=
            new HashMap<>();
        for (CaptureDelivery c:deliveries) {
            if (c.receivedAt().isAfter(cutoff)) continue;
            EventKey id=new EventKey(
                "CAPTURE",c.tenant(),c.eventId()
            );
            groups.computeIfAbsent(
                id,k->new ArrayList<>()
            ).add(c);
        }

        Map<EventKey,CaptureDelivery> valid=new HashMap<>();
        for (var entry:groups.entrySet()) {
            List<CaptureDelivery> d=entry.getValue();
            Set<CapturePayload> variants=new HashSet<>();
            for (CaptureDelivery c:d) {
                variants.add(new CapturePayload(
                    c.order(),c.currency(),c.amountMinor(),
                    c.state(),c.effectiveAt(),
                    c.payloadSignature()
                ));
            }
            if (variants.size()>1) {
                CaptureDelivery first=d.get(0);
                addFinding(
                    findings,"CAPTURE_EVENT_CONTENT_CONFLICT",
                    first.tenant(),first.order(),
                    first.currency(),variants.size()
                );
                continue; // Withhold ambiguous event.
            }
            d.sort(
                Comparator.comparing(
                    CaptureDelivery::receivedAt
                ).thenComparing(
                    CaptureDelivery::deliveryId
                )
            );
            valid.put(entry.getKey(),d.get(0));
        }
        return valid;
    }

    static Map<EventKey,RefundDelivery>
    uniqueRefundEvents(
        List<RefundDelivery> deliveries,
        Instant cutoff,List<Finding> findings
    ) {
        Map<EventKey,List<RefundDelivery>> groups=
            new HashMap<>();
        for (RefundDelivery r:deliveries) {
            if (r.receivedAt().isAfter(cutoff)) continue;
            EventKey id=new EventKey(
                "REFUND",r.tenant(),r.eventId()
            );
            groups.computeIfAbsent(
                id,k->new ArrayList<>()
            ).add(r);
        }
        Map<EventKey,RefundDelivery> valid=new HashMap<>();
        for (var entry:groups.entrySet()) {
            List<RefundDelivery> d=entry.getValue();
            Set<RefundPayload> variants=new HashSet<>();
            for (RefundDelivery r:d) {
                variants.add(new RefundPayload(
                    r.order(),r.captureEventId(),r.currency(),
                    r.amountMinor(),r.state(),r.effectiveAt(),
                    r.payloadSignature()
                ));
            }
            if (variants.size()>1) {
                RefundDelivery first=d.get(0);
                addFinding(
                    findings,"REFUND_EVENT_CONTENT_CONFLICT",
                    first.tenant(),first.order(),
                    first.currency(),variants.size()
                );
                continue;
            }
            d.sort(
                Comparator.comparing(
                    RefundDelivery::receivedAt
                ).thenComparing(
                    RefundDelivery::deliveryId
                )
            );
            valid.put(entry.getKey(),d.get(0));
        }
        return valid;
    }

    static Summary reconcile(
        List<Order> orders,
        List<CaptureDelivery> captureDeliveries,
        List<RefundDelivery> refundDeliveries,
        List<Settlement> settlements,
        Set<EventKey> expected,Instant cutoff
    ) {
        List<Finding> findings=new ArrayList<>();
        Set<EventKey> observed=observedIdentities(
            orders,captureDeliveries,
            refundDeliveries,settlements
        );

        Set<EventKey> missing=new HashSet<>(expected);
        missing.removeAll(observed);
        Set<EventKey> unexpected=new HashSet<>(observed);
        unexpected.removeAll(expected);

        Map<OrderRef,Order> byOrder=new HashMap<>();
        Map<MoneyKey,Ledger> money=new LinkedHashMap<>();
        for (Order o:orders) {
            if (o.grossMinor()<=0) {
                addFinding(
                    findings,"INVALID_ORDER_AMOUNT",
                    o.tenant(),o.order(),o.currency(),
                    o.grossMinor()
                );
            }
            OrderRef ref=new OrderRef(
                o.tenant(),o.order()
            );
            if (byOrder.putIfAbsent(ref,o)!=null) {
                throw new IllegalStateException(
                    "Ambiguous order state: "+ref
                );
            }
            MoneyKey key=new MoneyKey(
                o.tenant(),o.order(),o.currency()
            );
            money.put(key,new Ledger());
        }

        Map<EventKey,CaptureDelivery> captures=
            uniqueCaptureEvents(
                captureDeliveries,cutoff,findings
            );
        Map<EventKey,RefundDelivery> refunds=
            uniqueRefundEvents(
                refundDeliveries,cutoff,findings
            );
        Map<EventKey,CaptureDelivery> eligibleCaptures=
            new HashMap<>();

        for (var entry:captures.entrySet()) {
            CaptureDelivery c=entry.getValue();
            if (!"CAPTURED".equals(c.state())
                || c.effectiveAt().isAfter(cutoff)) {
                continue; // Preserved as raw evidence.
            }
            if (c.amountMinor()<=0) {
                addFinding(
                    findings,"INVALID_CAPTURE_AMOUNT",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            Order o=byOrder.get(
                new OrderRef(c.tenant(),c.order())
            );
            if (o==null) {
                addFinding(
                    findings,"ORPHAN_CAPTURE",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            if (!o.currency().equals(c.currency())) {
                addFinding(
                    findings,"CAPTURE_CURRENCY_MISMATCH",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            if ("CANCELLED".equals(o.orderState())) {
                addFinding(
                    findings,"CANCELLED_ORDER_CAPTURED",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                c.tenant(),c.order(),c.currency()
            )).addCapture(c.amountMinor());
            eligibleCaptures.put(entry.getKey(),c);
        }

        Map<EventKey,Long> refundsPerCapture=new HashMap<>();
        int eligibleRefundN=0;
        int futureRefundN=0;
        for (RefundDelivery r:refunds.values()) {
            if (!"SUCCEEDED".equals(r.state())) {
                continue; // E.g. REQUESTED is not cash refund.
            }
            if (r.effectiveAt().isAfter(cutoff)) {
                futureRefundN++;
                continue;
            }
            if (r.amountMinor()<=0) {
                addFinding(
                    findings,"INVALID_REFUND_AMOUNT",
                    r.tenant(),r.order(),r.currency(),
                    r.amountMinor()
                );
                continue;
            }
            eligibleRefundN++;
            EventKey captureId=new EventKey(
                "CAPTURE",r.tenant(),r.captureEventId()
            );
            CaptureDelivery c=eligibleCaptures.get(captureId);
            if (c==null
                || !c.order().equals(r.order())
                || !c.currency().equals(r.currency())) {
                addFinding(
                    findings,"INVALID_REFUND_CAPTURE_LINK",
                    r.tenant(),r.order(),r.currency(),
                    r.amountMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                r.tenant(),r.order(),r.currency()
            )).addRefund(r.amountMinor());
            refundsPerCapture.merge(
                captureId,r.amountMinor(),Math::addExact
            );
        }

        for (var entry:eligibleCaptures.entrySet()) {
            CaptureDelivery c=entry.getValue();
            long refunded=refundsPerCapture.getOrDefault(
                entry.getKey(),0L
            );
            if (refunded>c.amountMinor()) {
                addFinding(
                    findings,"OVER_REFUND",
                    c.tenant(),c.order(),c.currency(),
                    Math.subtractExact(
                        refunded,c.amountMinor()
                    )
                );
            }
        }

        Set<EventKey> settlementIds=new HashSet<>();
        for (Settlement s:settlements) {
            EventKey id=new EventKey(
                "SETTLEMENT",s.tenant(),s.eventId()
            );
            if (!settlementIds.add(id)) {
                addFinding(
                    findings,"DUPLICATE_SETTLEMENT_EVENT",
                    s.tenant(),s.order(),s.currency(),0
                );
                continue;
            }
            if (!"SETTLED".equals(s.state())
                || s.effectiveAt().isAfter(cutoff)) {
                continue;
            }
            if (s.feeMinor()<0) {
                addFinding(
                    findings,"INVALID_SETTLEMENT_FEE",
                    s.tenant(),s.order(),s.currency(),
                    s.feeMinor()
                );
                continue;
            }
            Order o=byOrder.get(new OrderRef(
                s.tenant(),s.order()
            ));
            if (o==null) {
                addFinding(
                    findings,"ORPHAN_SETTLEMENT",
                    s.tenant(),s.order(),s.currency(),
                    s.payoutMinor()
                );
                continue;
            }
            if (!o.currency().equals(s.currency())) {
                addFinding(
                    findings,"SETTLEMENT_CURRENCY_MISMATCH",
                    s.tenant(),s.order(),s.currency(),
                    s.payoutMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                s.tenant(),s.order(),s.currency()
            )).addSettlement(
                s.feeMinor(),s.payoutMinor()
            );
        }

        List<ReconciledOrder> output=new ArrayList<>();
        for (Order o:orders) {
            MoneyKey key=new MoneyKey(
                o.tenant(),o.order(),o.currency()
            );
            Ledger l=money.get(key);
            long net=Math.subtractExact(
                l.captured,l.refunded
            );
            long expectedPayout=Math.subtractExact(
                net,l.fee
            );
            long variance=Math.subtractExact(
                l.providerPayout,expectedPayout
            );

            if ("CANCELLED".equals(o.orderState())) {
                if (l.captured!=0 || l.refunded!=0) {
                    addFinding(
                        findings,"CANCELLED_ORDER_HAS_MONEY",
                        o.tenant(),o.order(),o.currency(),
                        l.captured
                    );
                }
            } else if (l.captured<o.grossMinor()) {
                addFinding(
                    findings,"CAPTURE_SHORTFALL",
                    o.tenant(),o.order(),o.currency(),
                    Math.subtractExact(
                        o.grossMinor(),l.captured
                    )
                );
            } else if (l.captured>o.grossMinor()) {
                addFinding(
                    findings,"CAPTURE_OVERRUN",
                    o.tenant(),o.order(),o.currency(),
                    Math.subtractExact(
                        l.captured,o.grossMinor()
                    )
                );
            }

            if (l.settlementLines==0
                && expectedPayout!=0) {
                addFinding(
                    findings,"MISSING_SETTLEMENT",
                    o.tenant(),o.order(),o.currency(),
                    expectedPayout
                );
            } else if (variance!=0) {
                addFinding(
                    findings,"PSP_PAYOUT_VARIANCE",
                    o.tenant(),o.order(),o.currency(),
                    variance
                );
            }
            output.add(new ReconciledOrder(
                key,o.orderState(),o.grossMinor(),
                l.captured,l.refunded,net,l.fee,
                expectedPayout,l.providerPayout,variance
            ));
        }

        output.sort(
            Comparator
                .comparing(
                    (ReconciledOrder x)->x.key().tenant()
                )
                .thenComparing(x->x.key().order())
                .thenComparing(x->x.key().currency())
        );
        findings.sort(
            Comparator.comparing(Finding::tenant)
                .thenComparing(Finding::order)
                .thenComparing(Finding::rule)
        );

        String gate=!findings.isEmpty()
            ? "BLOCK_CONFIRMED"
            : expected.isEmpty()
                || !missing.isEmpty()
                || !unexpected.isEmpty()
            ? "UNASSESSED_SOURCE_SCOPE"
            : "REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS";

        int physical=orders.size()
            +captureDeliveries.size()
            +refundDeliveries.size()
            +settlements.size();
        return new Summary(
            expected.size(),observed.size(),
            missing.size(),unexpected.size(),physical,
            captures.size(),refunds.size(),
            eligibleRefundN,futureRefundN,
            List.copyOf(output),List.copyOf(findings),gate
        );
    }

    static ReconciledOrder row(
        Summary s,String tenant,String order,String currency
    ) {
        MoneyKey key=new MoneyKey(
            tenant,order,currency
        );
        return s.orders().stream()
            .filter(x->x.key().equals(key))
            .findFirst()
            .orElseThrow(
                ()->new AssertionError("Missing "+key)
            );
    }

    static long total(
        Summary s,String currency,String metric
    ) {
        long result=0;
        for (ReconciledOrder r:s.orders()) {
            if (!r.key().currency().equals(currency)) {
                continue;
            }
            long value=switch (metric) {
                case "capture" -> r.captured();
                case "refund" -> r.refunded();
                case "net" -> r.net();
                case "fee" -> r.fee();
                case "expectedPayout" -> r.expectedPayout();
                case "providerPayout" -> r.providerPayout();
                case "variance" -> r.variance();
                default -> throw new IllegalArgumentException(
                    "Unknown metric "+metric
                );
            };
            result=Math.addExact(result,value);
        }
        return result;
    }

    static void expect(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label+": expected="+expected
                    +" actual="+actual
            );
        }
    }

    static void requireFinding(
        Summary s,String rule,String tenant,String order,
        long deltaMinor
    ) {
        boolean exists=s.findings().stream().anyMatch(
            f->f.rule().equals(rule)
                && f.tenant().equals(tenant)
                && f.order().equals(order)
                && f.deltaMinor()==deltaMinor
        );
        if (!exists) {
            throw new AssertionError(
                "Missing finding: "+rule+" "+
                    tenant+"/"+order+"="+deltaMinor
            );
        }
    }

    public static void main(String[] args) {
        List<Order> orders=fixtureOrders();
        List<CaptureDelivery> captures=fixtureCaptures();
        List<RefundDelivery> refunds=fixtureRefunds();
        List<Settlement> settlements=fixtureSettlements();
        Set<EventKey> manifest=expectedManifest();

        Summary result=reconcile(
            orders,captures,refunds,settlements,
            manifest,AS_OF
        );

        expect("manifest source events",
            result.expectedSourceEvents(),31);
        expect("observed event identities",
            result.observedSourceEvents(),31);
        expect("missing source events",
            result.missingSourceEvents(),0);
        expect("unexpected source events",
            result.unexpectedSourceEvents(),0);
        expect("physical source rows",result.physicalSourceRows(),33);
        expect("distinct capture business events",
            result.captureBusinessEvents(),9);
        expect("distinct refund business events",
            result.refundBusinessEvents(),7);
        expect("eligible refunds at cutoff",
            result.eligibleRefunds(),6);
        expect("future-effective refunds",
            result.futureRefunds(),1);
        expect("one financial row per order",
            result.orders().size(),8);
        expect("critical DQ findings",
            result.findings().size(),4);
        expect("gate",
            result.recommendation(),"BLOCK_CONFIRMED");

        // One order has two captures and two refunds.
        ReconciledOrder a100=row(
            result,"A","O100","USD"
        );
        expect("A/O100 captured",a100.captured(),10000L);
        expect("A/O100 refund",a100.refunded(),3000L);
        expect("A/O100 payout",a100.expectedPayout(),6900L);

        // Fully refunded order retains a zero net.
        ReconciledOrder a101=row(
            result,"A","O101","USD"
        );
        expect("A/O101 net",a101.net(),0L);

        // Exact retry must not increase VND refunds.
        ReconciledOrder a102=row(
            result,"A","O102","VND"
        );
        expect("A/O102 refund",a102.refunded(),40000L);
        expect("A/O102 net",a102.net(),80000L);

        // Gross mismatch and over-refund are independent.
        requireFinding(
            result,"CAPTURE_SHORTFALL","A","O103",3000
        );
        requireFinding(
            result,"OVER_REFUND","A","O105",500
        );
        requireFinding(
            result,"PSP_PAYOUT_VARIANCE","A","O105",500
        );
        requireFinding(
            result,"ORPHAN_CAPTURE","A","O999",900
        );

        ReconciledOrder a105=row(
            result,"A","O105","USD"
        );
        expect("A/O105 net",a105.net(),-500L);
        expect("A/O105 payout variance",
            a105.variance(),500L);
        ReconciledOrder a106=row(
            result,"A","O106","USD"
        );
        expect("Future refund not applied",
            a106.refunded(),0L);
        expect("A/O106 payout",a106.expectedPayout(),2970L);

        // Cross-tenant O100 is still a distinct order.
        ReconciledOrder b100=row(
            result,"B","O100","USD"
        );
        expect("B/O100 net",b100.net(),15000L);
        expect("B/O100 payout",b100.providerPayout(),14850L);

        expect("USD captured total",
            total(result,"USD","capture"),43000L);
        expect("USD refunds total",
            total(result,"USD","refund"),13500L);
        expect("USD merchant net total",
            total(result,"USD","net"),29500L);
        expect("USD fee total",
            total(result,"USD","fee"),330L);
        expect("USD expected payout total",
            total(result,"USD","expectedPayout"),29170L);
        expect("USD PSP payout total",
            total(result,"USD","providerPayout"),29670L);
        expect("USD variance",
            total(result,"USD","variance"),500L);
        expect("VND captured total",
            total(result,"VND","capture"),120000L);
        expect("VND refunded total",
            total(result,"VND","refund"),40000L);
        expect("VND expected payout total",
            total(result,"VND","expectedPayout"),79200L);
        expect("VND PSP payout total",
            total(result,"VND","providerPayout"),79200L);

        // Mutation A: an identical extra delivery does
        // NOT create an extra capture business event.
        List<CaptureDelivery> exactRetry=
            new ArrayList<>(captures);
        CaptureDelivery original=captures.get(0);
        exactRetry.add(new CaptureDelivery(
            "CD-11",original.eventId(),
            original.tenant(),original.order(),
            original.currency(),original.amountMinor(),
            original.state(),original.effectiveAt(),
            RECEIVED_AT,original.payloadSignature()
        ));
        Summary sameEvent=reconcile(
            orders,exactRetry,refunds,settlements,
            manifest,AS_OF
        );
        expect("extra exact retry does not change amount",
            total(sameEvent,"USD","capture"),43000L);
        expect("same four business findings",
            sameEvent.findings().size(),4);
        expect("physical delivery increased",
            sameEvent.physicalSourceRows(),34);

        // Mutation B: same event ID, DIFFERENT AMOUNT.
        // Must be quarantined; no arbitrary winner.
        List<CaptureDelivery> conflicting=
            new ArrayList<>(captures);
        conflicting.removeIf(
            c->c.deliveryId().equals("CD-02")
        );
        conflicting.add(new CaptureDelivery(
            "CD-02","C100-1","A","O100","USD",
            6100,"CAPTURED",CAPTURE_AT,
            RECEIVED_AT,"pc1001"
        ));
        Summary conflict=reconcile(
            orders,conflicting,refunds,settlements,
            manifest,AS_OF
        );
        boolean conflictFound=conflict.findings().stream()
            .anyMatch(
                f->f.rule().equals(
                    "CAPTURE_EVENT_CONTENT_CONFLICT"
                )
            );
        expect("conflicting retry detected",
            conflictFound,true);
        expect("conflicting event withheld",
            row(conflict,"A","O100","USD").captured(),4000L);

        // Mutation C: remove one expected REFUND event
        // from observations but NOT from source manifest.
        List<RefundDelivery> missingRefund=
            new ArrayList<>(refunds);
        missingRefund.removeIf(
            r->r.eventId().equals("R101-1")
        );
        Summary sourceGap=reconcile(
            orders,captures,missingRefund,settlements,
            manifest,AS_OF
        );
        expect("missing source event detected",
            sourceGap.missingSourceEvents(),1);

        // Mutation D: if cutoff changes, refund R106-1
        // becomes eligible, requiring a NEW snapshot and
        // PSP statement before a production conclusion.
        Summary nextCutoffPreview=reconcile(
            orders,captures,refunds,settlements,
            manifest,Instant.parse(
                "2026-12-11T12:00:00Z"
            )
        );
        expect("future event now eligible in preview",
            nextCutoffPreview.eligibleRefunds(),7);
        expect("new preview has zero future refunds",
            nextCutoffPreview.futureRefunds(),0);

        System.out.printf(
            "manifest=%d observed=%d physical=%d "
                +"captures=%d refunds=%d eligibleRefunds=%d%n",
            result.expectedSourceEvents(),
            result.observedSourceEvents(),
            result.physicalSourceRows(),
            result.captureBusinessEvents(),
            result.refundBusinessEvents(),
            result.eligibleRefunds()
        );
        for (ReconciledOrder r:result.orders()) {
            System.out.printf(
                "%s/%s %s capture=%d refund=%d "
                    +"net=%d expectedPayout=%d "
                    +"PSP=%d variance=%d%n",
                r.key().tenant(),r.key().order(),
                r.key().currency(),r.captured(),r.refunded(),
                r.net(),r.expectedPayout(),
                r.providerPayout(),r.variance()
            );
        }
        for (Finding f:result.findings()) {
            System.out.printf(
                "FINDING %s %s/%s %s delta=%d%n",
                f.rule(),f.tenant(),f.order(),
                f.currency(),f.deltaMinor()
            );
        }
        System.out.println(
            "GATE="+result.recommendation()
            +" — no payment or publication performed."
        );
    }
}
```

### 21.3. Kết quả Java dự kiến và cách đọc đúng

Kết quả của chương trình (trình bày rút gọn để dễ đọc):

```text
manifest=31 observed=31 physical=33
captures=9 refunds=7 eligibleRefunds=6

A/O100 USD capture=10000 refund=3000
  net=7000 expectedPayout=6900 PSP=6900 variance=0
A/O101 USD capture=6000 refund=6000
  net=0 expectedPayout=0 PSP=0 variance=0
A/O102 VND capture=120000 refund=40000
  net=80000 expectedPayout=79200 PSP=79200 variance=0
A/O103 USD capture=5000 refund=0
  net=5000 expectedPayout=4950 PSP=4950 variance=0
A/O104 USD capture=0 refund=0
  net=0 expectedPayout=0 PSP=0 variance=0
A/O105 USD capture=4000 refund=4500
  net=-500 expectedPayout=-500 PSP=0 variance=500
A/O106 USD capture=3000 refund=0
  net=3000 expectedPayout=2970 PSP=2970 variance=0
B/O100 USD capture=15000 refund=0
  net=15000 expectedPayout=14850 PSP=14850 variance=0

FINDING CAPTURE_SHORTFALL A/O103 USD delta=3000
FINDING OVER_REFUND A/O105 USD delta=500
FINDING PSP_PAYOUT_VARIANCE A/O105 USD delta=500
FINDING ORPHAN_CAPTURE A/O999 USD delta=900
GATE=BLOCK_CONFIRMED — no payment or publication performed.
```

**Lưu ý:** Trong mã thực tế, mọi finding được in theo thứ tự `tenant→order→rule`, nên phần bảng trên chỉ là **tóm tắt cùng số liệu**, không cam kết trùng hoàn toàn thứ tự dòng log. Chương trình Java dùng **manifest tách riêng** nhưng vẫn là dữ liệu synthetic do bài học khai báo; không có bảo đảm nguồn thật ở production.

### 21.4. Bốn mutation tests giải thích kết quả

| Mutation | Điều mong đợi | Rủi ro được ngăn |
| --- | --- | --- |
| Thêm `CD-11` y hệt `C100-1` | Physical rows 34, captured USD vẫn 43.000 | Double capture do retry |
| Đổi `CD-02` C100-1 từ 6.000→6.100 | `CAPTURE_EVENT_CONTENT_CONFLICT`, không cộng bản có nguồn không rõ | “Chọn row mới nhất” làm sai tiền |
| Bỏ `R101-1` khỏi observed nhưng giữ expected manifest | `missingSourceEvents=1`; không exact PASS | Source data loss bị ẩn |
| Thay as-of sang 11/12 mà giữ statement cũ | R106 trở thành eligible 7/7; phải lấy snapshot/PSP mới | Sử dụng trạng thái tài chính tương lai với dữ liệu provider cũ |

**Không dùng kết quả mutation “next cutoff” làm settlement truth**. Nó chỉ minh họa vì sao một thay đổi cutoff làm dữ liệu cần đối soát lại; production phải có một **run/version mới** và expected source/PSP evidence tương ứng.

### 21.5. Giới hạn của chương trình Java

- Thực hiện đối soát trên **one selected order state per key**, không chạy CDC/stateful latest-version selection thực.
- Gộp kết quả theo `(tenant,order,currency)` và giữ bằng chứng per-event, nhưng chưa mô phỏng provider-specific payout batches, partial settlements/chargebacks, tax, coupons hoặc FX conversions.
- `Settlement` trong fixture là một source row/order; production có thể nhiều lines với clearing dates khác nhau.
- Nhận diện source events theo `(stream,tenant,eventId)`; provider thực có thể còn namespace merchant account, environment, event type/version.
- Dùng `Math.addExact/subtractExact` cho tiền; cần quyết định riêng về overflow trong totals từ nguồn, numeric precision và mức currency exponent.
- Không kiểm live signatures/webhooks; các `payloadSignature` trong fixture chỉ là **nhãn giả lập**, không phải chữ ký bảo mật hoặc hàm hash thật.
- Không có durable checkpoint, idempotent publisher, authorization, secrets, PII handling hoặc bank statement confirmation.
- Bộ demo không có **independent expected rule manifest/owner approvals** nên nhánh REVIEW trong Java cũng chỉ là **preview**, không tự chứng minh full release eligibility.
- Không thực hiện runtime testing/academic QA trong giai đoạn soạn Knowledge của bài; các assertions diễn đạt **kỳ vọng lý thuyết của fixture**.

## 22. Lifecycle thanh toán: những trường hợp thực tế cần mở rộng

### 22.1. Authorization ≠ capture ≠ settlement

Một giao dịch có thể trải qua:

```text
Order created
  -> payment AUTHORIZED
  -> CAPTURED (partial or full)
  -> REFUND_REQUESTED
  -> REFUND_SUCCEEDED / REFUND_FAILED
  -> SETTLEMENT_PENDING
  -> SETTLED by provider
  -> BANK_PAYOUT_CONFIRMED
```

Những tên state này chỉ là **minh họa**; PSP có thể dùng state machine khác, một phần capture nhiều lần, authorize expiry, partial void, captures theo shipment, chargeback/dispute và reverse refunds. Đối soát phải pin **source semantics**, không coi strings trong API là cùng một ý nghĩa giữa providers.

### 22.2. Partial capture hợp lệ khác capture shortfall

Order `A/O103` gross8.000, captured5.000; fixture **giả định order phải thu đủ trước snapshot** nên gắn `CAPTURE_SHORTFALL=3.000`. Nhưng nếu shipment mới chỉ giao 5.000 trên một order đã được chia:

```text
order gross: 8000
authorized capture budget: 8000
shipments fulfilled by as-of: 5000
legitimately captured: 5000
remaining authorized for unfulfilled shipment: 3000
```

thì 3.000 có thể là **expected outstanding**, không phải lỗi. Cần thêm `capture_due_minor`, `fulfilled_minor`, `capture_deadline`, **business reason code** và nguồn shipment có thẩm quyền. Không lấy rule của một đơn đã giao hết để áp cho đơn giao một phần.

### 22.3. Refund requested nhưng chưa succeeded

Đơn hàng có refund ticket 2.000 không đồng nghĩa PSP đã hoàn 2.000. Nếu refund vẫn `REQUESTED/PROCESSING`, báo **refund pending liability/workflow** và không trừ vào cash captured trong giao dịch tại as-of. Khi provider xác nhận `SUCCEEDED`, cập nhật run mới theo effective time và cân đối với PSP/bank ledger.

### 22.4. Chargeback và dispute là một loại biến động khác

Một chargeback có thể xảy ra sau settlement, có fee và timeline riêng. Nếu quy tắc chỉ cộng refunds mà không có chargeback, expected payout khác PSP. Không “sửa” bằng cách chọn một tolerance lớn; cần nguồn **dispute/chargeback ledger** và một movement type riêng, sau đó quy đổi về statement reconciliation theo PSP contract.

### 22.5. Fee, reserve và provider adjustments

PSP payout thường là tổng nhiều merchants/orders, trừ fees, withheld reserves, reversals, payout processing charges hoặc FX. Với dữ liệu thật:

```text
gross successful captures
- successful refunds
- chargebacks / dispute debits (if contract)
- provider fees
- reserves / adjustments
= provider net payable for settlement batch
-> bank payout reconciliation by payout ID/date
```

Mỗi loại điều chỉnh cần **grain và source event ID riêng**. Không áp công thức rút gọn `captured-refund-fee` cho PSP có các loại movement mà fixture chưa mô phỏng; trước hết **mở rộng schema/contract và expected manifest**.

### 22.6. Rounding, FX và currency precision

USD thường được biểu diễn bằng cents; VND không có phần thập phân trong số tiền thông thường. Một giao dịch có FX có thể có:

- Order currency và order gross ở currency gốc.
- Capture currency và amount đã settle theo PSP.
- Refund currency, exchange rate và amount tại thời điểm refund.
- Fee currency, rounding method và markup.
- Payout currency, bank exchange rate và số thực nhận.

Không phải mọi chênh lệch là fraud/error; có thể do FX/timing hợp lệ theo contract. Nhưng **FX_UNKNOWN/ROUNDING_POLICY_UNKNOWN** phải được gắn **UNASSESSED** thay vì ép totals khác currency cộng được.

## 23. Nguồn ledger, ngày kế toán và thời điểm chốt sổ

### 23.1. Bốn “ngày” khác nhau dễ bị nhầm

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `order_created_at` | Order được tạo | Mốc bán hàng/đơn hàng |
| `capture_effective_at` | PSP thu tiền thành công | Dòng tiền được capture |
| `refund_effective_at` | PSP hoàn thành refund | Dòng tiền hoàn đã có hiệu lực |
| `settlement_date` | PSP/bank chốt và chuyển khoản | Ledger/payout period |

Trong một ngày, order gross hôm nay có thể thu tiền ngày mai; refund cho order cũ có thể xảy ra tháng sau. Nếu cộng **orders created today** và so với **PSP settled today** mà không có mapping settlement period, chênh lệch lớn có thể là **timing difference**, không phải amount error. Cần xác định **cutoff/attribution policy** trước khi xây SQL.

### 23.2. Đối soát theo payout batch có thể cần bảng cầu

Một statement PSP có thể gộp:

```text
payout_batch_id = BATCH-P1
  captures of orders X/Y/Z
  refunds of older orders A/B
  fees + chargebacks + reserves
  bank transfer with payout_reference T123
```

Lúc đó khóa reconciliation không còn `order_id` đơn giản. Có thể cần:

```text
source capture/refund movement
  -> provider settlement movement ID
  -> payout batch ID / merchant account / currency
  -> bank statement line / transfer reference
```

Kiểm source move IDs trước, rồi reconciliation theo **movement→payout batch→bank**; không join mọi orders và refunds vào statement theo ngày rồi làm phát sinh fan-out.

### 23.3. Provider finality và bank confirmation

Một PSP statement ghi `SETTLED` không tự chứng minh bank account đã nhận đúng số tiền đúng thời gian. Cần **bank statement hoặc treasury ledger có thẩm quyền**, đối soát với PSP payout ID, clearing currency, bank fees và thời hạn. Bài hiện chỉ kiểm **provider-reported payout**, nên không gọi kết quả này là **bank reconciliation completed**.

### 23.4. Restatement và kế toán không được sửa lịch sử lặng lẽ

Refund `R106-1` có hiệu lực 11/12; nếu chạy snapshot ngày 10/12 và 11/12, số net/payout có thể khác theo contract. Giải pháp đúng là **versioned evaluation/report**, ghi as-of và source snapshot, consumer notice cho restatement khi cần. Không đổi lại `expected_payout_minor` của bản lịch sử rồi làm như người dùng luôn nhìn thấy bản mới.

## 24. Cửa kiểm soát và phê duyệt trước publish

### 24.1. Một gate production cần hơn bốn findings đã biết

Lớp đối soát có ít nhất ba loại kết quả:

```text
Known monetary/ref-integrity failures:
  CAPTURE_SHORTFALL, OVER_REFUND,
  PSP_PAYOUT_VARIANCE, ORPHAN_CAPTURE.

Coverage/verification:
  source manifests, rule obligations, evaluated counts,
  PSP/bank evidence, source signature/authority, late data.

Decisions:
  BLOCK_CONFIRMED / UNASSESSED / REVIEW_REQUIRED
  -> separate APPROVAL -> versioned PUBLISH.
```

Nếu có **confirmed HARD failure**, gate BLOCK ngay. Nếu chưa có confirmed failure nhưng nguồn chưa đủ hoặc rule critical chưa chạy, gate **UNASSESSED**, không coi 0 findings là PASS. Nếu mọi required checks đủ và đạt policy, mới **REVIEW_REQUIRED** cho người có quyền chấp thuận.

### 24.2. Không dùng một số lỗi để quyết định tất cả

Ngưỡng được duyệt cho sai nhãn sản phẩm trong báo cáo có thể là BUDGET; nhưng **over-refund, double capture, missing order reference hoặc currency mismatch** trong ledger thanh toán có thể phải **HARD** theo risk contract. Không giảm severity của một payment anomaly chỉ vì lỗi tài chính hiện “nhỏ hơn 1% doanh thu”.

### 24.3. Quyết định minh họa với 4 findings

```text
evaluation_run: RECON-20261210-1200
source_identity_coverage: synthetic 31/31
capture_business_events: 9 (1 orphan)
refund_business_events: 7 (1 future effective)
eligible_refund_events: 6
critical findings: 4
impacted order keys: 3 (A/O103, A/O105, A/O999)
gate_recommendation: BLOCK_CONFIRMED
approval_state: NOT_REQUESTED
publication_state: NOT_PUBLISHED
next: resolve source/amount discrepancies with owners,
      correct by source event/version and rerun on
      a pinned new snapshot; seek approval if eligible.
```

**Không được công bố** một số liệu `USD expected payout=29.170` như doanh thu thanh toán đã được xác nhận: trong tập đó có **-500 net do over-refund**, và có một orphan capture900 ngoài orders. Nó là **giá trị tính toán để điều tra**, không phải ledger cuối.

### 24.4. Quarantine bản ghi hay chặn cả batch?

Với financial consumers, một lỗi thanh toán có thể đòi chặn entire batch nếu aggregates, cross-order dependencies hoặc statement periods không thể tách an toàn. Nếu cho phép **partial publication**, phải:

- Xác định partition/key scope có thể tách độc lập về reconciliations/uniqueness.
- Có manifest phần được công bố và phần bị loại, kèm consumer restrictions.
- Nêu rõ **incomplete** và không dùng partial payout làm số thanh toán tổng.
- Có owner approval, expiry, rollback và downstream acknowledgement.
- Không bỏ `A/O999` khỏi raw source rồi nói dataset không có orphan.

Trong fixture này, **chọn BLOCK whole preview** để người học không vô tình phát hành một số tiền chưa đáng tin.

### 24.5. Correction không phải đổi thủ công totals

Nếu `A/O105` xuất hiện over-refund, phải xác minh PSP liệu 4.500 thực sự succeeded, hay source đã ghi nhầm amount, hay có adjustment/balance từ kỳ trước. Các hành động đúng có thể là **provider correction event, refund reconciliation, chargeback ledger, business recovery workflow** theo chính sách. Không sửa `refund_minor=4000` trực tiếp trong bảng curated chỉ để variance về 0.

## 25. Tổ chức findings, incident và ownership

### 25.1. Evidence envelope cho mỗi finding

```text
incident_case_id / finding_id
evaluation_run_id and policy_version
tenant / merchant PSP account / order currency
rule_id / rule_version / severity
source event IDs + source object/version refs
raw delivery IDs (when duplicate/conflict)
expected source manifest refs + coverage
observed capture/refund/fee/payout values
expected amount/variance with sign and currency
capture/refund effective timestamps / as-of cutoff
data product, affected consumer scopes
DQ owner and business/source steward
status, remediation action, approval and close evidence
```

Không đưa số tài khoản ngân hàng, email, địa chỉ hoặc payment tokens vào metrics label hay ticket công khai. Full raw payloads và ledger details cần **restricted evidence storage** theo chính sách bảo mật.

### 25.2. Nhóm triage cho từng finding của fixture

| Finding | Điều tra đầu tiên | Ai cần tham gia? |
| --- | --- | --- |
| `CAPTURE_SHORTFALL A/O103` | Order fulfillment/capture schedule, PSP capture history | Order owner + payments ops |
| `OVER_REFUND A/O105` | Refund state, linked capture, authorized refund balance | Refund service + PSP reconciliation |
| `PSP_VARIANCE A/O105` | PSP statement, fee/adjustment/chargeback ngoài fixture | Treasury/finance + PSP ops |
| `ORPHAN_CAPTURE A/O999` | Source order registry, tenant mapping, stale/split events | Ingestion/platform + order service |

Hai findings của O105 cần được **liên kết cùng case** nếu cùng root cause, nhưng vẫn giữ từng rule evidence để thấy hai nơi ledger bất nhất. Nếu một lỗi source làm ảnh hưởng nhiều PSP batches, phải mở rộng blast-radius analysis tới reports đã publish.

### 25.3. Quy trình khắc phục có thể kiểm chứng

```mermaid
flowchart TD
    A["DQ finding created"] --> B["Pin source snapshot + secure evidence"]
    B --> C["Assign owner and impact tier"]
    C --> D["Verify source and provider ledger"]
    D --> E{"Data bug, rule bug, or timing?"}
    E -->|"Source data"| F["Provider/source correction version"]
    E -->|"Rule code"| G["New rule/evaluator version"]
    E -->|"Timing difference"| H["Due date / watermark / pending evidence"]
    F --> I["Replay / re-evaluate full expected scope"]
    G --> I
    H --> I
    I --> J{"All critical checks resolved?"}
    J -->|"No"| C
    J -->|"Yes"| K["Risk approval + new publication version"]
    K --> L["Downstream consumer verification"]
```

**Closing an incident** cần kiểm cả source correction, gate reevaluation, publication version và consumers; không đóng chỉ vì dashboard tạm không còn hiển thị lỗi.

## 26. Giám sát vận hành và chỉ số chất lượng

### 26.1. Tách telemetry ingestion khỏi DQ metrics

| Metric | Grain/mẫu số | Ý nghĩa |
| --- | --- | --- |
| `recon_expected_event_id_n` | Run/stream/tenant | Số IDs trong authoritative manifest |
| `recon_observed_unique_event_n` | Run/stream/tenant | Số business source IDs nhận |
| `recon_raw_delivery_n` | Stream/delivery | Số lần giao nhận (kể cả retries) |
| `recon_exact_retry_n` | Source business event | Retry payload y hệt |
| `recon_event_content_conflict_n` | Source event ID | Một ID nhiều payload variants |
| `recon_source_missing_event_n` | Manifest expected IDs | Sự kiện kỳ vọng chưa đến |
| `recon_unexpected_source_event_n` | Observed IDs | Sự kiện không có trong manifest |
| `recon_capture_orphan_n` | Capture event | Capture không có order |
| `recon_refund_bad_capture_ref_n` | Refund event | Refund tham chiếu capture sai/thiếu |
| `recon_refund_over_capture_n` | Capture/order | Refund vượt captured |
| `recon_capture_shortfall_minor` | Order/currency | Gross due vượt captured |
| `recon_psp_variance_minor` | Order/currency | PSP payout − expected payout |
| `recon_future_effective_refund_n` | Refund event | Đã thấy nhưng chưa có hiệu lực |
| `recon_rule_evaluation_error_n` | Rule/run | Lỗi validator, không phải nguồn hợp lệ |
| `recon_gate_blocked_n` | Data product/run | Số gate bị chặn |
| `recon_gate_unassessed_n` | Data product/run | Thiếu source/rule evidence |
| `recon_last_approved_age_seconds` | Published artifact | Bản đã duyệt gần nhất cũ đến đâu |
| `recon_payout_lag_seconds` | PSP payout batch | Chênh lệch clearing/bank timing |
| `recon_collector_heartbeat_age` | Monitoring collector | Phát hiện hệ giám sát chết |
| `recon_remediation_age_seconds` | Incident/finding | Thời gian lỗi chưa được sửa |

**Không đặt raw order IDs, customer accounts hoặc PSP tokens vào labels của metrics công khai.** DQ rule metrics theo tenant/currency/product có thể có cardinality lớn, nên cần bounded dimensions và restricted row-level evidence. Tỷ lệ trùng delivery khác tỷ lệ duplicate payment; cách đặt tên là một phần quan trọng để tránh báo cáo sai.

### 26.2. Báo cáo source delivery, event distinct và retry

```sql
WITH all_source AS (
    SELECT 'ORDER'::TEXT AS stream,COUNT(*) physical_rows,
           COUNT(DISTINCT (tenant_id,source_event_id))
               AS unique_event_n
    FROM dq_ip_orders
    UNION ALL
    SELECT 'CAPTURE',COUNT(*),
           COUNT(DISTINCT (tenant_id,capture_event_id))
    FROM dq_ip_capture_deliveries
    UNION ALL
    SELECT 'REFUND',COUNT(*),
           COUNT(DISTINCT (tenant_id,refund_event_id))
    FROM dq_ip_refund_deliveries
    UNION ALL
    SELECT 'SETTLEMENT',COUNT(*),
           COUNT(DISTINCT (tenant_id,settlement_event_id))
    FROM dq_ip_settlements
)
SELECT
    stream,physical_rows,unique_event_n,
    physical_rows-unique_event_n AS extra_deliveries
FROM all_source
ORDER BY stream;
```

Kỳ vọng:

| Stream | Physical rows | Unique IDs | Extra deliveries |
| --- | ---: | ---: | ---: |
| CAPTURE | 10 | 9 | 1 |
| ORDER | 8 | 8 | 0 |
| REFUND | 8 | 7 | 1 |
| SETTLEMENT | 7 | 7 | 0 |

**Extra deliveries ≠ dữ liệu tiền trùng.** Chỉ khi đã đối chiếu payload signature, content variants và source status mới phân loại exact retry hay integrity conflict.

### 26.3. Chỉ số nhiều chiều đòi hỏi denominator đúng

```text
source event coverage:      31 observed / 31 expected
capture orphan share:       1 / 9 unique capture events
refund link-ok share:       6 / 6 eligible refund events
future-effective share:     1 / 7 unique refund events
reconciliation findings:    4 rule findings
impacted order identities:  3 keys incl orphan A/O999
financial source rows:      33 physical deliveries
order financial rows:        8 tenant/order/currency keys
```

**Không chia 4 findings/8 orders rồi gọi “50% đơn hàng sai”**: O105 có hai findings và O999 không có order. Nếu muốn đo *affected expected orders*, riêng hai order A/O103/A/O105 thuộc **2/8 orders**, còn orphan A/O999 là **một external exception key**. Nếu đo *business keys touched by findings*, có **3 keys**; các mẫu số khác nhau phải được định nghĩa trước.

### 26.4. Phát hiện stale monitor

Nếu `recon_event_content_conflict_n=0` nhưng collector ngừng chạy và chưa đọc batch mới, zero không chứng minh tính duy nhất. Đo **expected check schedule, collector heartbeat, source watermark, last evaluated as-of và number of required obligations**; khi thiếu, dashboard hiển thị `STALE/UNASSESSED`, không green.

### 26.5. SLO/SLA phải gắn rủi ro

Một data product tài chính có thể yêu cầu **phát hiện chênh lệch trong một khoảng thời gian ngắn sau khi provider statement chốt**, recovery có kiểm, audit evidence còn truy được và không sử dụng artifact chưa duyệt. Các chỉ số nên có **mốc bắt đầu/kết thúc rõ**, phân biệt source delay với validator delay và approval delay. Không tự đặt một SLO “15 phút cho tất cả” nếu merchant/bank settlement thực chốt theo ngày và các nghĩa vụ khác nhau.

## 27. Hiệu năng SQL/Java và tính đúng khi mở rộng

### 27.1. Index gợi ý cho bài học PostgreSQL

```sql
-- Example indexes: choose after EXPLAIN/benchmark
-- on representative data and partition layout.
CREATE INDEX dq_ip_capture_event_lookup
ON dq_ip_capture_deliveries (
    run_id,tenant_id,capture_event_id,
    received_at,delivery_id
);

CREATE INDEX dq_ip_refund_event_lookup
ON dq_ip_refund_deliveries (
    run_id,tenant_id,refund_event_id,
    received_at,delivery_id
);

CREATE INDEX dq_ip_refund_capture_lookup
ON dq_ip_refund_deliveries (
    run_id,tenant_id,capture_event_id
);

CREATE INDEX dq_ip_settlement_order_lookup
ON dq_ip_settlements (
    run_id,tenant_id,order_id,currency
);
```

Không suy những index trên sẽ tối ưu mọi workload. Chúng có **chi phí ghi, dung lượng và planner tradeoffs**; phân vùng thời gian/source và key skew có thể khiến Sort/HashAggregate/WindowAgg spill. Cần benchmark cùng snapshot, rule semantics và output evidence sets.

### 27.2. SQL plan phải bảo toàn logic dedup

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    tenant_id,order_id,currency,
    captured_minor,refunded_minor,payout_variance_minor
FROM dq_ip_order_financials
WHERE run_id='RECON-20261210-1200';
```

**Đây là câu lệnh để người học chạy trong sandbox**, không phải benchmark đã thực hiện. Với 33 rows, thời gian thực thi không dự đoán hiệu năng ở 100 triệu event deliveries. Cần ghi engine/version, input distribution, concurrent workloads, actual rows, partitions scanned, sort spill, temp I/O, CPU, memory, P95/P99 và compare exact findings trước/sau tối ưu.

### 27.3. Java fixture dùng in-memory lists có giới hạn

Chương trình Java tạo Set/Map và giữ toàn bộ deliveries trong RAM để dễ hiểu; production có thể cần:

```text
stream source partitions with immutable offsets
  -> strict parse and amount/currency validity
  -> idempotent event-ID/content checks
  -> key-sharded capture/refund state
  -> expected-manifest and per-key reconciliation
  -> bounded secure evidence records
  -> checkpoint and versioned DQ gate
```

Không dùng `O(N²)` pairwise join trên mọi capture/refund hoặc giữ một `List` unbounded cho hot order. Đối với event streams lớn, phải chọn **state retention/windowing, repartition/fencing và exact business key** trước khi tối ưu theo CPU.

### 27.4. Distributed “local pass” không bằng global pass

Nếu `A/O100` capture C100-1 ở partition1, C100-2 ở partition2 và refunds ở partition3, mỗi worker local có thể tính một phần không đầy đủ. Phải có **global reconcile by tenant/order/currency** và source completeness manifest trước khi phát hành final. Một `local SUM` được cộng lại mà không giữ event identities/cross-partition uniqueness có thể double-count retries hoặc bỏ missing IDs.

### 27.5. Overflow và underflow là lỗi chất lượng kỹ thuật

Java `Math.addExact/subtractExact` ném `ArithmeticException` khi vượt miền `long`; PostgreSQL `SUM(BIGINT)` trả numeric theo PostgreSQL, và các phép nhân budget/FX cần kiểm precision. Hệ thật nên xử lý overflow thành **EVALUATION_ERROR/UNASSESSED** có evidence, không wrap âm rồi coi refund ròng không hợp lệ do business. Dùng `BigDecimal` với currency exponent/rounding policy cho conversion khi cần.

## 28. Replay, CDC và sửa sai có kiểm toán

### 28.1. Retry exact và replay phải idempotent

Một web hook PSP có thể được giao lại khi consumer chưa ACK. Key idempotent cho financial effects nên có **provider account, tenant, event type, source event ID và source version** phù hợp. Nếu cùng ID nhưng payload khác, cần **content conflict**, không `ON CONFLICT DO NOTHING` để che phiên bất thường. Ingestion attempts vẫn được đếm riêng với business captures.

### 28.2. Refund có thể chuyển từ REQUESTED sang SUCCEEDED

Trong source thực, một refund ID có thể có **state transition** từ REQUESTED sang SUCCEEDED qua hai phiên có version khác nhau. Không nhất thiết xem đó là payload conflict nếu provider **định nghĩa revision semantics và thứ tự authority rõ ràng**. Cần mô hình:

```text
refund_event_id = R1
source_revision = 1, state=REQUESTED
source_revision = 2, state=SUCCEEDED
effective time and provider signature/version
```

Bài fixture xem các deliveries có **cùng event identity và cùng snapshot** là các attempts của **cùng immutable observation**. Nếu chuyển sang CDC revisions, phải đưa `source_revision` vào source identity hoặc state-selection rule đã phê duyệt; **không chọn theo ingested_at mới nhất** rồi coi đó là source truth.

### 28.3. Late events và backfills

Giả sử `R100-2` đã hiệu lực ngày 09/12 nhưng đến ingestion sau cutoff 10/12 12:00. Cần:

- Phân biệt **known-at** và **effective-at** report.
- Ghi event source version, received/processed timestamps và backfill reason.
- Re-evaluate affected orders và provider statement periods.
- Dùng **versioned restatement** và thông báo consumers đã dùng report cũ.
- Giữ old decision evidence và source snapshots để điều tra.

Không xóa decision cũ; cũng không tự bỏ late event khỏi báo cáo mãi chỉ vì đến muộn.

### 28.4. Correction phải có cả source và consumer trace

Khi `A/O105` được sửa:

```text
source correction event/version or PSP statement adjustment
  -> immutable raw evidence
  -> new reconciliation evaluation run
  -> exact source manifest / rule coverage
  -> DQ decision and approval
  -> versioned ledger/report publication
  -> downstream cache/report/consumer reconciliation
```

Không sửa `dq_ip_findings` trực tiếp thành “PASS” hoặc sửa provider payout mà không có provider authority. Nếu dashboard vẫn dùng report cũ sau khi new version publish, **incident chưa kết thúc**.

### 28.5. Bảo mật trong replay/debug

Tài liệu raw refund/capture có thể chứa PII, account references hoặc giao dịch nhạy cảm; raw byte/object references phải ở vùng quyền hạn hạn chế. Không đưa full payload vào metrics labels, chat logs hoặc sample test không có quyền. Synthetic fixture trong bài chỉ dùng mã giả và không thực hiện PSP/bank API.

## 29. Runbook và các anti-pattern cần tránh

### 29.1. Runbook tối thiểu khi gate BLOCK

1. **Chốt phạm vi**: run, source snapshot, manifest, as-of, tenant, currency và affected PSP accounts.
2. **Bảo vệ evidence**: raw delivery IDs, event IDs, source object/version, rule implementation version, secure references.
3. **Ngăn phát hành sai**: chặn artifact mới, xác định previous approved version/freshness; không tự phát hành preview.
4. **Phân loại nguyên nhân**: thiếu order state/source, PSP event integrity, capture thiếu due, refund sai, statement FX/fees, late data, rule bug.
5. **Đối chiếu nguồn authoritative**: order ledger, PSP capture/refund, source manifest, PSP settlement, bank payout (nếu cần).
6. **Sửa ở đúng lớp**: source correction/version, bổ sung event missing, rule fix/version hoặc cập nhật period/fee contract được phê duyệt.
7. **Replay idempotent**: không double capture/refund, giữ history và retry attempts; validate new manifest.
8. **Đánh giá lại đủ nghĩa vụ**: manifests, event content variants, references, currency, amount, cutoff và settlement.
9. **Xin approval phát hành một version mới**: scope, risk, owner, expiry, consumer restrictions và rollback.
10. **Xác minh downstream**: dashboard, payouts, caches, exports, reports, consumer acknowledgement và incident closure evidence.

### 29.2. Bảng anti-pattern

| Anti-pattern | Tại sao sai | Biện pháp |
| --- | --- | --- |
| `SUM(capture)` sau join cả refunds | 2×2 fan-out làm nhân số tiền | Aggregate theo event/order grain độc lập |
| Đếm deliveries thay unique business events | Retry được cộng tiền nhiều lần | Event ID + payload compare |
| Dedup `ROW_NUMBER=1` khi payload khác | Che source conflict | WITHHOLD và quarantine |
| Dedup chỉ theo `event_id` không tenant | Nhập hai merchants | Scope bởi tenant/provider account |
| Dùng `order_id` làm PK toàn platform | Trộn A/O100 với B/O100 | Composite business key |
| Cộng USD+VND | Không có đơn vị tiền hợp lệ | Currency-segmented totals |
| Dùng `double` cho amount | Lỗi làm tròn/representation | Minor units, NUMERIC/BigDecimal |
| Bỏ capture orphan vì INNER JOIN | Mất nguồn tài chính cần giải thích | Anti-join/identity audit |
| Lấy expected IDs từ observed | Coverage luôn “100%” giả | Independent producer manifest |
| `0 rows từ query lỗi ⇒ PASS` | Chưa kiểm nhưng báo không vi phạm | Explicit rule execution/UNKNOWN |
| Refund REQUESTED được trừ tiền | Chưa có refund thực | Succeeded/final event state |
| Refund future được trừ trước cutoff | Sai net lịch sử | Effective-as-of filtering |
| Received sau cutoff được lẫn vào snapshot cũ | Look-ahead/reproducibility bug | Pin known-at source snapshot |
| So amount refund chỉ ở cấp order | Có thể vượt một capture | Per-capture allocation check |
| Refund link sai được “sửa” bằng order match | Sai nguồn tiền | Exact capture reference |
| `GREATEST(net,0)` trước kiểm | Che over-refund | Giữ negative net và finding |
| PSP payout variance0 ⇒ cash collected đầy đủ | Gross capture gap vẫn có | Order↔capture + PSP reconcile riêng |
| PSP SETTLED ⇒ bank credited | Hai nguồn/period khác | Bank ledger confirmation riêng |
| Coi missing settlement là payout0 | Che due/lag/missing source | Settlement schedule + manifest |
| Gộp fee vào refund | Mất loại movement | Movement types/grains riêng |
| Dùng cùng tolerance cho USD/VND | Mức tiền khác | Per-currency rounding policy |
| Chargeback được ghi thành refund | Sai lifecycle/liability | Separate provider movement |
| Cộng mọi findings delta thành loss | Nhiều rules trên cùng root cause | DQ findings vs incidents |
| 31/31 manifest ⇒ mọi giao dịch hợp lệ | Orphan vẫn có thể tồn tại | Referential/amount/settlement gates |
| Versioned source correction ghi đè raw | Mất khả năng tái lập | Immutable history+restate |
| Late event làm sửa lặng lẽ report cũ | Consumers không biết thay đổi | Versioned publication |
| Preview `REVIEW_REQUIRED` thành PUBLISHED | Bỏ authorization | Separate approval/publisher |
| Critical rule ERROR được tính fail0⇒PASS | Không đủ evidence | UNASSESSED/HOLD |
| Tối ưu query chỉ so số dòng output | Có thể đổi ID/amount và mất errors | Exact evidence/decision diff |
| Metrics chứa raw account/order IDs | Lộ PII/cardinality explosion | Aggregates và secure refs |
| Run mới dùng manifest cũ không kiểm version | Source scope lệch | Pin run, snapshot, cutoff, authority |
| Replay không idempotent | Nhân capture/refund/settlement | Provider event identity + fencing |

### 29.3. Mẫu báo cáo điều tra một batch

```text
Case: synthetic/RECON-20261210-1200
Manifest: 31/31 source events; 33 delivery rows.
Duplicate deliveries: 2 exact retries, 0 content conflicts.
As-of: 2026-12-10T12:00Z; future refunds: 1.
Order universe: 8 orders, two tenants and two currencies.
USD expected payout: 29170 minor; provider payout: 29670.
VND expected payout: 79200 minor; provider payout: 79200.
Findings: 4, affected business keys: 3.
Evidence refs: restricted; source/PSP authority synthetic.
Gate: BLOCK_CONFIRMED.
Approvals: NOT REQUESTED; new publication: NONE.
Resolution: verify O103, O105, O999 source records
  and PSP contract/settlement adjustments; correct
  through new source versions and reassess full scope.
```

**Đây chỉ là synthetic evidence**, không phải một báo cáo ngân hàng hoàn tất; `PSP payout` chưa thay thế bank reconciliation.

## 30. Ma trận 90 tình huống kiểm thử tích hợp

Trong mỗi test, cần cố định **run/source snapshot/manifest, tenant, order/capture/refund identities, currency, effective/received times, provider state, expected rule verdict và evidence**. Các tình huống giả định có thay đổi nguồn phải được xem như **new snapshot/test run**, không sửa lặng lẽ expected history.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Fixture có 8 orders | `orders=8` tại một run |
| T02 | Hai tenant A và B đều có O100 | Hai business keys riêng |
| T03 | `A/O100` gross 10000 USD minor | Amount đúng theo order snapshot |
| T04 | `B/O100` gross 15000 USD minor | Không gộp với A/O100 |
| T05 | `A/O102` currency VND | Không cộng chung với USD |
| T06 | `A/O104` status CANCELLED | Captured0/refunded0 |
| T07 | Order refund full A/O101 | Captured6000, refunds6000, net0 |
| T08 | Capture deliveries physical | 10 |
| T09 | Unique capture business IDs | 9 |
| T10 | Capture C100-1 được gửi hai lần | One event, content_variant1 |
| T11 | C100-1 CD-02 đổi amount thành6100 | `CAPTURE_EVENT_CONTENT_CONFLICT` |
| T12 | Capture event không có state CAPTURED | Không tự cộng vào captured |
| T13 | Invalid negative capture amount | Validation finding, không silently sum |
| T14 | A/O100 hai capture 6000+4000 | Captured10000, không nhân |
| T15 | B/O100 một capture15000 | Không trộn tenant A |
| T16 | Capture CX999-1 amount900 USD | `ORPHAN_CAPTURE` |
| T17 | Orphan source event xuất hiện trong expected manifest | Source coverage vẫn matched |
| T18 | Capture currency khác order currency | `CAPTURE_CURRENCY_MISMATCH` |
| T19 | Capture gửi cho cancelled order | `CANCELLED_ORDER_CAPTURED` |
| T20 | Captured lớn hơn gross không có contract | `CAPTURE_OVERRUN` |
| T21 | Refund deliveries physical | 8 |
| T22 | Refund business IDs | 7 |
| T23 | Refund R102-1 gửi hai lần cùng payload | Refund20000 một lần |
| T24 | R102-1 retry khác capture reference | Event content conflict; withhold |
| T25 | Refund R100-1 2000 linked C100-1 | `LINK_OK` |
| T26 | Refund R100-2 1000 linked C100-2 | `LINK_OK` |
| T27 | Refund reference không tồn tại | `MISSING_CAPTURE_REFERENCE` |
| T28 | Refund link sang capture của order khác | `REFUND_WRONG_ORDER` |
| T29 | Refund currency khác linked capture | `REFUND_CURRENCY_MISMATCH` |
| T30 | Refund link sang capture chưa CAPTURED | Không được trừ như valid refund |
| T31 | Refund state REQUESTED | Không trừ trong merchant net |
| T32 | Refund state FAILED/REJECTED | Không trừ, giữ audit |
| T33 | R106-1 có future effective timestamp | Excluded tại 10/12 cutoff |
| T34 | R106-1 received trước cutoff | Không có nghĩa đã effective |
| T35 | Refund eligible unique events | 6 |
| T36 | Sáu eligible refunds có link valid | 6/6 `LINK_OK` |
| T37 | R105-1 4500 > C105-1 4000 | `OVER_REFUND` delta500 |
| T38 | Aggregate refund A/O102 | 40000 VND, không phải60000 |
| T39 | Refund A/O100 | USD3000 |
| T40 | Refund A/O101 | USD6000 |
| T41 | Total eligible refunds USD | 13500 minor |
| T42 | Total eligible refunds VND | 40000 minor |
| T43 | A/O100 expected payout | USD6900 minor |
| T44 | A/O102 expected payout | VND79200 minor |
| T45 | A/O103 capture shortfall | USD3000 minor |
| T46 | A/O103 PSP payout variance | Zero despite gross/capture mismatch |
| T47 | A/O105 net | −500 USD minor, không clamp |
| T48 | A/O105 PSP payout=0 | Expected−500 ⇒ variance+500 |
| T49 | A/O106 refund effective after cutoff | Refund0, expected payout2970 at 10/12 |
| T50 | A/O104 no PSP settlement line | Zero expected allowed per fixture |
| T51 | Required nonzero payout missing statement | PENDING/MISSING finding theo due policy |
| T52 | Settlement thuộc order không tồn tại | `ORPHAN_SETTLEMENT` |
| T53 | Settlement currency khác order | Không gộp/tính FX ngầm |
| T54 | PSP fee duplicate line | Detect double fee/settlement identity |
| T55 | Total captured from valid orders USD | 43000 |
| T56 | Total raw capture source USD incl orphan | 43900 |
| T57 | Merchant net USD | 29500 |
| T58 | PSP fees USD | 330 |
| T59 | Expected payout USD | 29170 |
| T60 | Reported PSP payout USD | 29670 |
| T61 | USD payout variance | +500 |
| T62 | VND capture/refund/net | 120000/40000/80000 |
| T63 | VND payout/fee | 79200/800 |
| T64 | Sum USD/VND minor units không FX | Reject meaningless aggregate |
| T65 | Naive join A/O100 2 captures ×2 refunds | 4 rows, double-count detected |
| T66 | Group chỉ theo order_id O100 | Cross-tenant false merge detected |
| T67 | Expected source identities count | 31 |
| T68 | Physical source rows across streams | 33 |
| T69 | Expected→observed anti-join fixture | 0 missing |
| T70 | Observed→expected anti-join fixture | 0 unexpected |
| T71 | Source ID missing nhưng physical count bù retry | Anti-join finds missing |
| T72 | Unknown source event xuất hiện ngoài manifest | Unexpected source event finding |
| T73 | Expected manifest bị tạo từ actual | Coverage oracle invalid; test FAIL |
| T74 | Manifest không xác nhận hoặc empty ngoài contract | UNASSESSED, không PASS |
| T75 | Source event có payload variants | Không chọn arbitrary rn=1 |
| T76 | Rule không chạy nhưng trả zero failed | UNASSESSED_REQUIRED_RULE |
| T77 | Raw source đầy đủ nhưng orphan tồn tại | BLOCK mặc dù manifest matched |
| T78 | Tập finance findings fixture | Exactly 4 rule findings |
| T79 | Distinct impacted business keys | 3: A/O103, A/O105, A/O999 |
| T80 | Cộng four delta thành financial loss | Wrong grain; không được làm |
| T81 | Gate fixture | `BLOCK_CONFIRMED` |
| T82 | Gate preview không có approval | `NOT_PUBLISHED` |
| T83 | Change R106 cutoff sang 11/12 | New run/source evidence required |
| T84 | Late refund effective trước nhưng nhận sau cutoff | Versioned restatement/consumer notification |
| T85 | Chargeback/fee adjustments chưa mô hình hóa | Extend ledger; cannot declare bank reconciled |
| T86 | Multiple PSP payout lines per order | Aggregate settlement grain without multiplying |
| T87 | Distributed local pass thiếu global key merge | Global audit required |
| T88 | Java `long` sum overflow | `Math.addExact` throws; EVALUATION_ERROR |
| T89 | Metrics với raw payment account labels | Privacy/security violation |
| T90 | Report đã sửa nhưng downstream cache dùng old version | Remediation pending; incident not closed |

### 30.1. Bốn mutation tests ưu tiên

**Mutation A — trùng payment thật hay chỉ retry?** Thêm một delivery cho C100-1 cùng event ID/payload: `raw deliveries` tăng nhưng `captured_minor` **không đổi**. Đổi amount trong retry thành 6.100: **content conflict**, không tự chọn một trong hai.

**Mutation B — bù số lượng nhưng thiếu identity:** Xóa một source refund ID trong observed và thêm một duplicate delivery của refund khác. `COUNT(*)` có thể giữ nguyên, nhưng expected→observed anti-join phải phát hiện **missing event**; không PASS.

**Mutation C — đổi scope thời gian:** Cho R106 effective ngày 11/12 được áp vào snapshot 10/12. Java/SQL phải phát hiện thay đổi eligibility, và không coi PSP statement cũ là nguồn chấp thuận cho payout mới.

**Mutation D — hạ critical rule:** Đổi rule `REFUND_NOT_OVER_CAPTURE` từ HARD thành MONITOR mà không có approval. Bảng tổng có thể “ít blockers” hơn, nhưng **policy governance test phải FAIL**; thay severity không phải sửa dữ liệu.

### 30.2. Positive tests chống engine luôn BLOCK

Một engine trả `BLOCK` cho mọi đầu vào có thể vượt qua các negative tests nhưng **không hoạt động đúng cho lô sạch**. Cần có positive fixture: order/capture/refund/payout đủ nguồn và hợp đồng, không orphan, không conflict/overrefund/variance, quyền approval hợp lệ; kỳ vọng **REVIEW_REQUIRED** ở bước DQ, rồi chỉ **PUBLISHED** sau approval/publisher transaction. Không làm positive test bằng cách tự bỏ mọi required rule.

## 31. Bài tập thực hành

### 31.1. Phần A — hiểu nguồn, grain và tình huống nghiệp vụ

1. Phân biệt **order gross, authorized amount, captured amount, successful refund, merchant net, PSP fee, PSP payout và bank credit**. Những giá trị nào không có trong fixture?
2. Vì sao không được group theo `order_id` đơn lẻ khi có hai tenants A/B cùng O100? Khóa đối soát đúng là gì?
3. Một order có hai captures và hai refunds. Nêu số dòng của join trực tiếp và hai cách tránh đếm trùng.
4. Dùng dữ liệu A/O100, tính captured/refunded từ join 2×2 sai và từ aggregate đúng; chênh lệch net là bao nhiêu?
5. Vì sao **9 capture event IDs và 10 delivery rows** không tương đương “10 lần thu tiền”? Một exact retry được nhận diện bằng dữ kiện gì?
6. Giải thích vì sao PSP manifest có `CX999-1` vẫn cho 31/31 source coverage nhưng không đủ điều kiện release.
7. Tại cutoff 10/12 12:00 UTC, `R106-1` đã received nhưng effective ngày 11/12. Đó là future-effective hay late event? Có được trừ chưa?
8. Vì sao một PSP statement `SETTLED` và variance0 không tự chứng minh merchant đã nhận tiền ngân hàng hoặc order gross đã được capture đủ?

### 31.2. Phần B — PostgreSQL và kiểm event integrity

9. Đếm `physical rows` và `distinct business event IDs` cho bốn stream trong fixture; giải thích chênh lệch 33/31.
10. Viết SQL tìm capture event IDs có nhiều hơn một delivery, kèm số payload variants.
11. Viết SQL finding nếu một capture ID có hai deliveries **khác amount** dù delivery IDs khác.
12. Viết SQL expected→observed source anti-join cho `REFUND`, nêu kết quả fixture.
13. Viết SQL observed→expected source anti-join cho `CAPTURE`; vì sao zero rows không giải quyết orphan O999?
14. Viết SQL lấy captures đã `CAPTURED`, content coherent và effective≤as-of, chỉ đếm một event ID.
15. Viết SQL phát hiện refund tham chiếu capture thiếu/sai order/sai currency.
16. Viết SQL tính order financials **không nhân dòng** và nêu cách giữ orphan trong findings.

### 31.3. Phần C — các phép tính chi tiết và gate

17. Tính A/O100 captured, succeeded refund, merchant net, fee, expected payout; chỉ ra lỗi của naive join.
18. Tính A/O101 fully refunded; phân biệt net0 với “order chưa được thanh toán”.
19. Tính A/O102 VND với hai refund events20.000 và một retry; net/payout đúng là bao nhiêu?
20. Tại sao A/O103 settlement variance0 nhưng vẫn phải báo lỗi? Tính shortfall.
21. Tính A/O105 net, expected payout, PSP variance và lý do không được clamp âm về0.
22. Tính A/O106 tại 10/12 as-of; nếu dùng refund ngày 11/12 sớm thì thay đổi điều gì?
23. Tính tổng USD captures, refunds, net, fee, expected payout, PSP payout, variance; nêu vì sao orphan900 không được nhập vào tổng order hợp lệ.
24. Tính tổng VND captures, refunds, net, fee, payout; vì sao không cộng với USD để báo “global net”?

### 31.4. Phần D — Java, mutations và phát hành

25. Giải thích Java phân biệt `CaptureDelivery` và `EventKey`. Vì sao `Set<EventKey>` không thay payload integrity check?
26. Một retry C100-1 y hệt làm physical source rows tăng34. Tại sao captured USD không đổi? Mô tả assert.
27. Một retry C100-1 đổi amount6.000 thành6.100. Java nên chọn dòng nào? Chỉ ra trạng thái và hành động.
28. Viết pseudo-code kiểm refund `R105-1` không vượt tổng refund cấp capture; tại sao không chỉ kiểm refund≤order gross?
29. Vì sao dùng `Math.addExact/subtractExact` cho minor units và phải làm gì khi ném `ArithmeticException`?
30. Nếu xóa `R101-1` khỏi observations nhưng giữ expected manifest, source coverage và gate thay đổi thế nào?
31. Giải thích vì sao một run mới với as-of 11/12 cần snapshot/provider statement mới, không chỉ đổi `Instant cutoff` trong Java.
32. Nếu cùng source event ID có status REQUESTED v1 rồi SUCCEEDED v2, làm thế nào phân biệt phiên bản nguồn với duplicate delivery mâu thuẫn?

### 31.5. Phần E — thiết kế hệ thật, giám sát và xử lý sự cố

33. Một PSP có settlement theo payout batch thay vì theo order. Hãy mô tả bridge keys cần thêm để đối soát tới bank statement.
34. Một báo cáo ghi lỗi tài chính tổng “4.900” bằng cách cộng bốn deltas của fixture. Vì sao sai và nên trình bày ra sao?
35. Source input có 31 expected events và 31 observed distinct IDs, nhưng cùng event ID có hai payload amounts khác. Full release có được PASS không?
36. Nêu điều kiện cho phép **partial capture** hợp lệ của A/O103 trong một contract khác; cần nguồn thẩm quyền nào?
37. Một refund effective trước cutoff nhưng received sau cutoff. Mô tả known-at vs effective-at restatement.
38. Đề xuất ít nhất sáu DQ metrics, trong đó có metric xác định **monitor collector bị stale** và metric phân biệt delivery retry với trùng thanh toán.
39. Viết incident runbook ngắn cho A/O105, bao gồm over-refund, PSP variance, evidence, source correction và consumer verification.
40. Lập một **báo cáo đối soát cuối phiên** cho fixture với source coverage, exact retries, future refunds, findings, tiền USD/VND, gate, approval/publish và giới hạn kiểm ngân hàng.

## 32. Đáp án và giải thích

### 32.1. Phần A — câu 1–8

1. **Order gross** là nghĩa vụ giá trị đơn theo order service; **authorized** là hạn mức provider giữ/chấp thuận (chưa capture); **captured** là tiền đã capture thành công; **succeeded refund** là khoản provider đã hoàn; **merchant net** = captured−refund; **fee** là phí provider; **PSP payout** là số provider báo trả = merchant net−fees theo fixture; **bank credit** cần đối chiếu sao kê ngân hàng riêng. Fixture **không có authorization ledger thật hoặc bank credit**, chỉ có orders, captured/refund events và PSP statements.
2. A/O100 gross10.000 USD, B/O100 gross15.000 USD thuộc **hai thực thể đơn hàng khác nhau**. Khóa đúng cho financial row là `(run_id,tenant_id,order_id,currency)`; event identity còn cần `stream/provider account/event ID`. Group chỉ order_id có thể tạo amount25.000 hoặc join sai tenant.
3. Join trực tiếp 2 captures×2 refunds tạo **4 rows** cho cùng order, dù chỉ có hai event mỗi loại. Tránh bằng **(i) aggregate captures và refunds độc lập rồi join ở order grain**, hoặc **(ii) dùng pre-validated event-grain materialized views rồi đối soát bằng sets/correlated aggregates**; cả hai phải kiểm retry/content integrity trước.
4. A/O100 captures6.000+4.000=10.000; refunds2.000+1.000=3.000; net đúng7.000. Naive 2×2 join cho captures20.000, refunds6.000 và net14.000. **Net bị thổi thêm7.000 USD minor**, dù mỗi dòng nguồn hoàn toàn có thể đúng.
5. `delivery_id` định danh một **lần nhận message**, `capture_event_id` định danh **lần thu tiền nghiệp vụ**. Hai deliveries C100-1 có cùng tenant/order/currency/amount/state/effective_at/payload signature; đó là **exact retry**, chỉ thu một lần theo source event identity. Nếu nội dung khác, là **integrity conflict** chứ không được chọn một bản và bỏ bản kia.
6. Manifest của PSP liệt kê `CX999-1` là một capture event đã gửi; ingestion nhận đủ nên coverage31/31. Nhưng order registry không có `A/O999`, nên **referential integrity FAIL**. Source completeness đo **đủ đầu vào**, không xác định **đúng liên kết nghiệp vụ**. Hard finding `ORPHAN_CAPTURE` vẫn BLOCK.
7. `R106-1` **future-effective**: received trước cutoff, effective sau cutoff. Không trừ khỏi financial totals ngày 10/12; giữ trong raw manifest/event audit và monitor. *Late arriving* sẽ là effective trước cutoff nhưng received sau cutoff, cần versioned reconciliation/known-at policy khác.
8. PSP statement `SETTLED` chỉ chứng minh provider báo payout theo contract/snapshot, **không** là sao kê bank credit. `A/O103` PSP payout4.950 đúng với capture5.000 và fee50 nhưng order gross8.000, tức capture thiếu3.000. Cần kiểm order↔capture **và** capture/refund/fees↔PSP, rồi cuối cùng PSP↔bank.

### 32.2. Phần B — câu 9–16

9. Physical rows: `ORDER=8, CAPTURE=10, REFUND=8, SETTLEMENT=7` ⇒ tổng **33**. Unique IDs: 8, 9, 7, 7 ⇒ tổng **31**. Hai extra rows là **C100-1** và **R102-1** được giao lại y hệt; phải so content before dedup, không xóa raw evidence.
10. Truy vấn:

```sql
SELECT
    tenant_id,capture_event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE delivery_n>1
ORDER BY tenant_id,capture_event_id;
```

Kỳ vọng một hàng `A/C100-1, delivery_n=2, content_variant_n=1`. Nếu content_variant_n>1, nó không là retry “giống nhau” an toàn, cần HOLD/BLOCK.
11. Truy vấn sau mutation CD-02 amount6.100:

```sql
SELECT
    run_id,tenant_id,capture_event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE content_variant_n>1;
```

Kỳ vọng `C100-1` có hai variants, vì `COUNT(DISTINCT ROW(order_id,currency,amount_minor,capture_state,effective_at,payload_sig))` phát hiện amount khác. **Không chọn `ROW_NUMBER=1` như source truth**; điều tra event ID reuse/provider correction/version.
12. Expected→observed với refund stream:

```sql
WITH observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    e.tenant_id,e.event_id
FROM dq_ip_expected_events AS e
LEFT JOIN observed AS o
  ON o.run_id=e.run_id
 AND o.stream_name=e.stream_name
 AND o.tenant_id=e.tenant_id
 AND o.event_id=e.event_id
WHERE e.run_id='RECON-20261210-1200'
  AND e.stream_name='REFUND'
  AND o.event_id IS NULL;
```

Kỳ vọng **0 missing refunds** trong source inventory. `R106-1` vẫn expected/observed dù **chưa eligible về effective time**; coverage và as-of eligibility là hai phép kiểm khác nhau.
13. Observed→expected với capture stream:

```sql
WITH observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
    WHERE stream_name='CAPTURE'
)
SELECT o.tenant_id,o.event_id
FROM observed AS o
LEFT JOIN dq_ip_expected_events AS e
  ON e.run_id=o.run_id
 AND e.stream_name=o.stream_name
 AND e.tenant_id=o.tenant_id
 AND e.event_id=o.event_id
WHERE o.run_id='RECON-20261210-1200'
  AND e.event_id IS NULL;
```

Kỳ vọng **0 unexpected capture events so với manifest**. `CX999-1` không bất ngờ đối với **PSP source manifest** nhưng **orphan đối với order source**; cần `dq_ip_capture_identity_audit` để phát hiện quan hệ sai.
14. SQL:

```sql
SELECT
    tenant_id,order_id,currency,
    capture_event_id,amount_minor
FROM dq_ip_capture_eligible
WHERE run_id='RECON-20261210-1200'
ORDER BY tenant_id,order_id,capture_event_id;
```

View đã yêu cầu `content_variant_n=1, capture_state='CAPTURED', amount_minor>0, effective_at<=as_of` và event-grain dedup. Kết quả **9 events**, trong đó 1 orphan sẽ bị tách bằng audit; đừng dùng source eligible count làm “9 order payments đã hợp lệ”.
15. SQL:

```sql
SELECT
    tenant_id,order_id,currency,refund_event_id,
    capture_event_id,link_state
FROM dq_ip_refund_link_audit
WHERE link_state<>'LINK_OK'
ORDER BY tenant_id,order_id,refund_event_id;
```

Fixture trả **0 rows**; mutation thiếu capture ID → `MISSING_CAPTURE_REFERENCE`, sai order → `REFUND_WRONG_ORDER`, sai currency → `REFUND_CURRENCY_MISMATCH`. Kiểm `refunded>captured` riêng, vì liên kết đúng không có nghĩa amount đúng (R105-1).
16. SQL sử dụng các tập đã **dedup và kiểm**:

```sql
SELECT
    tenant_id,order_id,currency,
    captured_minor,refunded_minor,
    net_minor,fee_minor,
    expected_payout_minor,psp_payout_minor,
    payout_variance_minor
FROM dq_ip_order_financials
ORDER BY tenant_id,order_id,currency;

-- Must remain a separate source integrity check:
SELECT
    tenant_id,order_id,capture_event_id,amount_minor
FROM dq_ip_capture_identity_audit
WHERE capture_link_state='ORPHAN_CAPTURE';
```

Truy vấn thứ nhất cho 8 order rows **không nhân dòng**; truy vấn thứ hai bắt A/O999 orphan900. **Không được xóa truy vấn thứ hai** chỉ vì order-level view có đúng 8 rows.

### 32.3. Phần C — câu 17–24

17. A/O100: captures6.000+4.000=**10.000**, refunds2.000+1.000=**3.000**, net=**7.000**, fee=100, expected payout=**6.900 USD minor**. Join 2×2 sai cho captured20.000, refund6.000, net14.000; nó nhân đôi cả hai loại giao dịch.
18. A/O101: gross6.000, captured6.000, refunded6.000, net0, fee0, PSP payout0. Khác order **chưa thanh toán** (capture0): ở đây vẫn có đầy đủ **capture and refund business events** và source evidence. Không suy net0 = không hề có dòng tiền.
19. A/O102: captured120.000 VND, refunds **20.000+20.000 =40.000** theo hai IDs R102-1/R102-2, **không** trừ delivery retry lần thứ hai của R102-1. Net=80.000; fee800; expected/PSP payout=**79.200 VND**. Naive cộng refund deliveries thành60.000 sẽ báo net60.000 sai.
20. A/O103: order gross8.000, captured5.000 ⇒ `CAPTURE_SHORTFALL=3.000 USD minor` theo contract fixture. Fee50, expected payout4.950, PSP4.950 ⇒ **variance0**. Settlement check và order collection check độc lập, nên vẫn phải BLOCK cho capture shortfall.
21. A/O105: capture4.000, refund succeeded4.500 ⇒ net=**−500**, fee0 ⇒ expected payout=**−500**, PSP báo0 ⇒ variance **0−(−500)=+500**. Clamp net về0 làm mất **OVER_REFUND** và giấu divergence; phải giữ nguyên negative/variance để điều tra PSP ledger, refund source hoặc adjustment.
22. Tại 10/12 12:00, A/O106 captured3.000, eligible refund0, fee30 ⇒ expected payout **2.970**. Nếu trừ R106-1 amount500 sớm, net thành2.500 và expected payout2.470, làm hiện variance **+500 giả** so PSP2.970. Đúng là ghi future-effective và đánh giá trong snapshot mới khi đến kỳ.
23. Theo các **8 order keys hợp lệ**: USD captured **43.000**, succeeded refunds **13.500**, merchant net **29.500**, fees **330**, expected payout **29.170**, PSP payout **29.670**, variance **+500**. Capture orphan `CX999-1` amount900 thuộc A/O999 **không có order**; nó được giữ làm finding, nên raw capture USD của PSP sẽ là **43.900**, không được ngầm nhập900 vào một order hợp lệ.
24. VND: captured120.000, refunds40.000, net80.000, fee800, expected payout79.200 và PSP79.200, variance0 — đều là **VND minor units**. USD minor units đại diện cents, VND minor units đại diện đồng; cộng thẳng số nguyên là **sai đơn vị**. Nếu cần quy đổi, phải có approved FX source/rate time/rounding.

### 32.4. Phần D — câu 25–32

25. `CaptureDelivery` là **một lần provider event được nhận**, có `deliveryId, receivedAt, eventId, payloadSignature` và các trường nghiệp vụ. `EventKey(stream,tenant,eventId)` định danh **business event** để xây source inventory/dedup. `Set<EventKey>` chỉ cho biết những IDs tồn tại, không so amount/state/reference: cùng event ID có hai payload khác vẫn một ID trong set, nên cần **Set<CapturePayload>/Set<RefundPayload>** cho integrity.
26. Thêm `CD-11` giống C100-1 vào deliveries sẽ tăng **physical rows 33→34**, nhưng nhóm business event `(CAPTURE,A,C100-1)` vẫn có một payload variant và một event được cộng. Assert `total(sameEvent,"USD","capture")==43000L` và `sameEvent.physicalSourceRows()==34`; findings gốc vẫn4 nếu không thay gì khác.
27. **Không được chọn bản nào làm source truth.** C100-1 có hai variants với amount6.000 và6.100; Java phát `CAPTURE_EVENT_CONTENT_CONFLICT` và **withhold business event** (không cộng 6.000 hoặc6.100). Cần provider/source correction version, PSP ledger và replay với authority trước khi có thể release; `ROW_NUMBER=1` chỉ tạo technical exemplar.
28. Pseudo-code:

```java
// Starting from authorized, successfully captured events
// and validated succeeded refund-to-capture links.
Map<EventKey,Long> perCaptureRefunded = new HashMap<>();
for (RefundDelivery r : validSucceededRefunds) {
    EventKey id = new EventKey(
        "CAPTURE", r.tenant(), r.captureEventId()
    );
    perCaptureRefunded.merge(
        id, r.amountMinor(), Math::addExact
    );
}
for (var entry : eligibleCaptures.entrySet()) {
    long sum = perCaptureRefunded.getOrDefault(
        entry.getKey(), 0L
    );
    if (sum > entry.getValue().amountMinor()) {
        // Emit OVER_REFUND, preserve exact source event IDs.
    }
}
```

Đây là **snippet logic**, các collections đến từ chương trình đầy đủ. Refund có thể vượt một capture dù **tổng refund của order chưa vượt tổng captures khác**; nguồn PSP có thể yêu cầu refund allocation gắn đúng capture. Chỉ so refund≤order gross có thể bỏ lỡ lỗi phân bổ.
29. `Math.addExact/subtractExact` dừng khi kết quả vượt miền `long`; nếu dùng phép cộng thường và overflow, số tiền có thể biến âm, trông giống refund overrun hoặc làm payout bằng 0 giả. Bắt lỗi thành **EVALUATION_ERROR/UNASSESSED** có evidence, kiểm input bounds, currency exponent và chuyển sang precision phù hợp nếu contract yêu cầu; **không** dùng số overflow để ra quyết định tài chính.
30. Khi xóa refund `R101-1` khỏi observations nhưng giữ expected manifest, **observed unique event IDs 31→30**, `missingSourceEvents=1`. Trên fixture, các HARD findings khác vẫn tồn tại, nên **overall gate vẫn BLOCK_CONFIRMED**, đồng thời ghi **source missing**. Nếu không có confirmed blocker và chỉ thiếu source, gate sẽ **UNASSESSED_SOURCE_SCOPE**, không PASS; thứ tự ưu tiên không xóa các cờ phụ.
31. Khi `as_of` chuyển sang 11/12, `R106-1` có thể trở thành eligible (refund count7), nhưng PSP statement cũ có thể không phản ánh refund mới. Cần **run mới, immutable source snapshot, expected manifest theo kỳ, PSP settlement evidence, provider watermark, policy version và approval**; không chỉ sửa `Instant` rồi gọi report mới là đúng.
32. Nếu PSP định nghĩa `refund_event_id=R1` cùng source revisions v1 REQUESTED/v2 SUCCEEDED, đây có thể là **state transition hợp lệ** có thứ tự authoritative. Đưa `revision/version, effective_at, provider signature` vào schema/selection policy; dedup delivery **trong từng immutable source event/version**, không coi hai revisions mâu thuẫn đơn thuần hoặc chọn `ingested_at` mới nhất vô điều kiện.

### 32.5. Phần E — câu 33–40

33. Cần bảng cầu từ **capture/refund/fee/adjustment movement ID** đến **PSP settlement movement/statement line ID**, đến **payout_batch_id+merchant_account+currency**, cuối cùng đến **bank transfer reference/statement line**. Kiểm expected/actual movement sets, amounts, fees, reserves, reversals, FX và settlement dates theo từng grain; không join theo order date tùy ý.
34. “4.900” = shortfall3.000 + overrefund500 + PSP variance500 + orphan900 là **tổng sai đơn vị nghiệp vụ**, vì các deltas thuộc **nhiều phép đối soát khác nhau**, PSP variance có thể phản ánh lại overrefund cùng một order, còn orphan là money ngoài order. Báo **4 rule findings, 3 impacted keys**, kèm từng amount/currency, không gọi tổng đó “financial loss” hay “money missing”.
35. **Không PASS.** Manifest set coverage31/31 không chứng minh source event content integrity. Nếu C100-1 có hai payload amounts với cùng ID, cần **EVENT_ID_CONTENT_CONFLICT**, withhold ambiguous amount, HOLD/BLOCK theo critical rule và yêu cầu nguồn thẩm quyền làm rõ. `ROW_NUMBER=1` không tạo business truth.
36. Nếu order cho phép partial capture theo **shipments fulfilled**, `capture_due_minor` tại as-of có thể5.000 dù gross8.000. Cần shipment/fulfillment ledger, authorization/capture contract, due dates, source event versions và owner approval. Khi đó rule đúng là **capture≥due amount** chứ không nhất thiết captured=gross; không đổi policy chỉ để che source bug.
37. Nếu refund đã effective trước cutoff nhưng received sau cutoff, *known-at report* cũ không thể có event chưa nhận; *effective-at accounting report* có thể cần **restatement** khi event đến. Ghi raw arrival time, source version và correction, chạy reevaluation theo new snapshot, publish versioned report và thông báo consumers/ledger owners bị ảnh hưởng; không sửa lịch sử lặng lẽ.
38. Có thể chọn `recon_expected_event_id_n`, `recon_observed_unique_event_n`, `recon_raw_delivery_n`, `recon_exact_retry_n` (**khác duplicate payment**), `recon_event_content_conflict_n`, `recon_capture_orphan_n`, `recon_refund_over_capture_n`, `recon_psp_variance_minor` theo currency, `recon_future_effective_refund_n` và `recon_collector_heartbeat_age` để nhận biết **monitor stale**. Không dùng raw account/order IDs làm public metric labels.
39. Incident:

```text
INCIDENT: synthetic/OVER-REFUND-A-O105
Run: RECON-20261210-1200
Tenant/order/currency: A/O105/USD
Capture event: C105-1, amount 4000 minor
Refund event: R105-1, SUCCEEDED, amount 4500 minor
Source link: R105-1 -> C105-1 valid
Over-refund: +500 minor
Expected merchant net: -500 minor
PSP fee: 0; payout reported: 0
PSP variance: +500 minor
Gate: BLOCK_CONFIRMED; publication: NOT_PUBLISHED
Owner: refund service + PSP payments/treasury + DQ owner
Evidence: restricted event/provider source refs
Action:
  verify provider refund and settlement/adjustments;
  determine source bug, legitimate correction or dispute;
  produce new authoritative event/version if corrected;
  replay/reconcile with manifest and rule coverage;
  seek approval for a new publication version;
  verify consumer caches/reports after remediation.
```

Không mặc định “refund amount sai, sửa 4500→4000” nếu PSP đã thực hoàn 4500; đó có thể là lỗi tài chính thật cần recovery workflow.
40. Báo cáo mẫu:

```text
DATA_QUALITY / Integrated Order-Payment-Refund Reconciliation
Evaluation run: RECON-20261210-1200
As-of: 2026-12-10T12:00:00Z
Snapshot: synthetic:psp-order-snapshot-v1
Policy: recon-demo-v1

SOURCE COVERAGE (synthetic independent manifest):
  order source events:       8
  capture business events:   9
  refund business events:    7
  PSP settlement events:     7
  expected IDs: 31; observed distinct IDs: 31
  physical source rows: 33
  missing IDs: 0; unexpected IDs: 0
  exact delivery retries: 2 (C100-1, R102-1)
  conflicting same-ID contents: 0

ELIGIBILITY:
  captured business events: 9 incl 1 orphan
  eligible succeeded refund events: 6
  future-effective refund event: R106-1 (1)
  valid order-level financial rows: 8
  two tenant namespaces; USD and VND kept separate

USD MINOR UNITS — valid orders only:
  captured: 43000
  refunded: 13500
  merchant net: 29500
  PSP fees: 330
  expected payout: 29170
  PSP reported payout: 29670
  payout variance: +500
  orphan capture outside valid orders: +900

VND MINOR UNITS:
  captured: 120000
  refunded: 40000
  merchant net: 80000
  PSP fees: 800
  expected payout: 79200
  PSP reported payout: 79200
  variance: 0

CRITICAL FINDINGS: 4 rule findings / 3 impacted keys
  A/O103: CAPTURE_SHORTFALL +3000 USD minor
  A/O105: OVER_REFUND +500 USD minor
  A/O105: PSP_PAYOUT_VARIANCE +500 USD minor
  A/O999: ORPHAN_CAPTURE +900 USD minor
  (do NOT sum findings as a single financial loss)

DQ GATE RECOMMENDATION: BLOCK_CONFIRMED
APPROVAL: NOT REQUESTED
PUBLICATION: NONE
BANK CREDIT CONFIRMATION: NOT INCLUDED
PRODUCTION SOURCE AUTHORITY: NOT VERIFIED
RUNTIME SQL/Java BENCHMARK: NOT MEASURED

NEXT:
  assign data/PSP/treasury source owners;
  verify gross/capture/refund/statement source records;
  preserve evidence and exact manifest membership;
  correct with versioned source events;
  rerun full reconciliation on pinned new snapshot;
  obtain authorized approval and publish new version;
  verify downstream consumers/bank reconciliation.
```

Đây là **báo cáo synthetic practice**, không được dùng làm PSP/bank settlement certificate. Các phần `NOT VERIFIED/NOT MEASURED` chỉ ra những việc chưa được thực hiện, **không phải thiếu sót được phép tự suy PASS**.

## 33. Checklist triển khai đối soát order–capture–refund–settlement

### 33.1. Data contract, đối tượng và danh tính

- [ ] Xác định merchant/tenant/provider account và scope, không group riêng `order_id` toàn hệ thống.
- [ ] Mô tả đúng **order vs capture vs refund vs delivery attempt vs provider settlement vs bank transfer**.
- [ ] Xác định business event ID, source revision, source event type, provider namespace và retry semantics.
- [ ] Source orders/captures/refunds/statements có **authority**, provenance, object versions và as-of snapshots.
- [ ] Data product/consumer xác nhận **order status, gross due, partial capture, cancellation và refund liability**.
- [ ] Currency code và minor-unit exponent được lưu/kiểm theo contract, không suy từ symbol hiển thị.
- [ ] Có source manifest **độc lập** và đúng scope cho từng stream/partition/event identity.
- [ ] Nếu source manifest không tồn tại/không xác thực, đánh `UNASSESSED` thay vì tự dựng expected từ captured.
- [ ] Chính sách expected source IDs và cutoff phân biệt **delivered**, **effective** và **eventually expected**.
- [ ] Các loại transaction `AUTHORIZATION/CAPTURE/VOID/REFUND/CHARGEBACK/SETTLEMENT/ADJUSTMENT` không bị trộn.
- [ ] Nơi nào có CDC revisions, source ordering và state transitions có rule phiên bản rõ, không dùng received time để đoán nguồn đúng.

### 33.2. Ingestion, completeness và event uniqueness

- [ ] Raw deliveries được lưu có quyền, immutable theo retention, gồm delivery ID và source event ID.
- [ ] Duplicate deliveries được đếm riêng với duplicate business effects.
- [ ] Cùng event identity có payload khác → **content conflict**, không arbitrary row selection.
- [ ] Exact retry được dedup **trước** sum, không xóa raw replay evidence.
- [ ] Manifest expected→observed và observed→expected anti-joins đều có kết quả/coverage state.
- [ ] Expected event identity không bị biến mất vì parser error hoặc INNER JOIN.
- [ ] Capture orphan được bắt dù có mặt trong source manifest.
- [ ] Refund tham chiếu capture sai/missing được ghi finding, không tự gán capture khác.
- [ ] Event payload chữ ký/hashes được xác minh theo provider/source contract, không chỉ so chuỗi nhãn.
- [ ] Replay có idempotency/fencing/checkpoint; crash sau sink commit không nhân tiền.
- [ ] Quá hạn ingestion/source partition missing có trạng thái UNKNOWN/UNASSESSED rõ.
- [ ] Không cho `COUNT(raw)==COUNT(expected)` thay thế exact identity checks.

### 33.3. Amount, time và financial grain

- [ ] Amounts tính bằng `BIGINT/NUMERIC/BigDecimal` có currency/scale/rounding policy và overflow guard.
- [ ] Không dùng `float/double` làm ledger source of truth.
- [ ] Captures/refunds được aggregate **độc lập**, không join 1:n:n rồi sum.
- [ ] Mọi group có đúng `tenant/order/currency/source snapshot` (và PSP account nếu cần).
- [ ] Không cộng raw amount USD và VND, không quy đổi FX thiếu source/time/rate/rounding.
- [ ] Refund chỉ được trừ khi `SUCCEEDED` và effective ≤ as-of theo policy.
- [ ] Authorization và refund requested/failed không bị tính như tiền đã thực hiện.
- [ ] Capture full/partial due được đánh theo **business fulfillment contract**, không dùng một quy tắc cho mọi order.
- [ ] Refund≤capture được kiểm **per capture allocation** và per order theo nhu cầu PSP.
- [ ] Negative net/over-refund không bị clamp về 0 trước khi phát hiện lỗi.
- [ ] Fee, reserve, chargeback, adjustment có movement types và sources riêng khi applicable.
- [ ] Settlement due time được phân biệt với reported payout; missing line không tự là zero.
- [ ] PSP settlement và bank credit là hai ranh giới đối soát riêng khi sản phẩm yêu cầu.
- [ ] Order status/state machine được kiểm với source revisions và kỳ snapshot.
- [ ] Late events có known-at/effective-at/restatement policy; future events không bị trừ sớm.

### 33.4. DQ evidence và release gate

- [ ] Mỗi rule có `rule_id,version,scope,grain,expected_count,evaluated_count,failed_count,status,evidence_ref`.
- [ ] Bộ HARD obligations được khai báo độc lập với bộ rules vừa chạy.
- [ ] Confirmed financial HARD failure chặn release, ngay cả khi tỷ lệ tiền lỗi nhỏ.
- [ ] Missing source/required rule/evaluation error không tự được xem là PASS.
- [ ] Orphan capture/refund, content conflict, currency mismatch và PSP variance là những finding types riêng.
- [ ] DQ findings có đúng **đồng tiền và dấu chênh lệch**.
- [ ] Không cộng `delta_minor` của các quy tắc khác nghĩa để thành “financial loss” giả.
- [ ] Dashboard phân biệt **4 findings, 3 impacted keys và 8 expected orders**.
- [ ] Source 31/31 không được dùng để suy referential/amount/settlement accuracy đã PASS.
- [ ] Gate preview chỉ là recommendation; approval do owner có thẩm quyền, theo scope/version/expiry.
- [ ] Publisher transactional guard kiểm **source snapshot/policy/approval** không đổi.
- [ ] Không publish batch blocked/unassessed, trừ một exception governance riêng với phạm vi rất rõ.
- [ ] Partial preview nếu có được cô lập và báo `PARTIAL/NOT_VERIFIED`, không làm sai consumer totals.
- [ ] Publication version, rollback/retraction và consumer acknowledgement được ghi bằng evidence.

### 33.5. Giám sát, hiệu năng, bảo mật và cải tiến

- [ ] Monitor source event coverage, retry counts, content conflicts, orphan/reference errors và refund overrun.
- [ ] Monitor payout variance **theo currency**, không trộn nhiều đồng tiền vào một counter.
- [ ] Có collector heartbeat và expected-evaluation schedule, để 0 findings không bị hiểu sai khi hệ giám sát chết.
- [ ] Có alert routing theo data product risk và on-call source/PSP/finance owner.
- [ ] Có runbook cho over-refund, capture shortfall, orphan event, missing settlement và rule bug.
- [ ] Có temporal replay/backfill/idempotency test khi PSP webhook bị duplicate hoặc đến muộn.
- [ ] Có phân quyền raw payment details/PII, restricted evidence refs và retention/erasure policy.
- [ ] Logs/metrics không đưa account numbers, payment tokens hoặc customer IDs vào labels.
- [ ] SQL/Java golden corpus độc lập có positive/negative cases và so exact order outputs/findings.
- [ ] Mutation test bắt payload changed under same event ID, different tenant O100, currency mismatch và future-effective refund.
- [ ] Có tests **one order two captures two refunds**, không bị 2×2 multiplication.
- [ ] Có tests source event missing nhưng physical counts bù bằng duplicate delivery.
- [ ] Benchmark theo source snapshot/policy/throughput/heap/temp I/O/P95 và xác minh output **đồng nhất** trước khi tối ưu.
- [ ] Mọi source correction tạo new version và làm lại review, không chỉnh thẳng số tiền trong curated.
- [ ] Sự cố chỉ đóng khi source, DQ gate, publication và downstream consumers đều được xác minh.

## 34. Ghi nhớ

Đối soát đơn hàng, thanh toán và hoàn tiền là một **bài toán chất lượng dữ liệu theo nhiều grain, nhiều thời điểm và nhiều nguồn thẩm quyền**. Thứ tự đúng là: **chốt nguồn/manifest/as-of → kiểm event identity và retry payload → chọn các trạng thái capture/refund đủ điều kiện → kiểm tham chiếu tenant/order/currency/capture → tổng hợp riêng captures/refunds/fees/settlements → tính net và payout theo currency → phát hiện thiếu/nhân bản/chênh lệch → DQ gate/approval → versioned publication và downstream verification**.

Trong fixture **DATA_QUALITY** này có **8 orders**, **10 capture deliveries chứa 9 capture events**, **8 refund deliveries chứa 7 refund events**, **7 settlement lines** — tổng cộng **33 physical source rows nhưng 31 source event identities**. Manifest synthetic khớp **31/31**, song có **một orphan capture 900**, **một capture shortfall 3.000**, **một over-refund 500** và **một PSP payout variance +500**; một refund 500 khác chỉ có hiệu lực sau as-of, không được tính sớm. Như vậy có **4 rule findings trên 3 affected business keys**, và toàn bộ preview phải **BLOCK_CONFIRMED**, chưa có approval hay publication.

Tổng tiền đã đối soát theo valid orders là **USD minor** captured **43.000**, refunded **13.500**, merchant net **29.500**, fees **330**, expected payout **29.170**, PSP reported payout **29.670**, variance **+500**; riêng **VND minor** captured **120.000**, refunded **40.000**, net **80.000**, fee **800**, expected và PSP payout cùng **79.200**. Không cộng hai currency; cũng không cộng deltas của nhiều quy tắc như một khoản lỗ duy nhất. **PSP-reported payout chưa chứng minh bank credit**, và settlement variance bằng 0 chưa chứng minh order đã được capture đủ gross.

Một hệ thống đối soát đáng tin không chỉ trả ra các con số khớp. Nó phải **chứng minh đã thấy đủ nguồn, không nhân business events, không bỏ các bản ghi lỗi khi join, áp đúng trạng thái và cutoff, giải thích chênh lệch có source evidence, cho phép giữ UNKNOWN khi chưa biết và chỉ phát hành dữ liệu sau phê duyệt được kiểm soát**.















