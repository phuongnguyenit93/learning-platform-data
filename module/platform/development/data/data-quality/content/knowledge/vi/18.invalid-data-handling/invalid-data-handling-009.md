# Nạp bù dữ liệu (backfill) và đối soát sau sửa chữa

## Mục tiêu bài học

Trong module **DATA_QUALITY**, dữ liệu lỗi không kết thúc vòng đời khi được phát hiện, cách ly hoặc sửa tại nguồn. Để người sử dụng có thể tin vào báo cáo và pipeline, hệ thống còn phải **nạp bù dữ liệu bị thiếu hoặc sửa dữ liệu đã nạp sai (backfill)**, kiểm tra tính **idempotent**, và **đối soát sau sửa chữa** với một nguồn bằng chứng độc lập.

Một truy vấn `INSERT` hoặc `UPDATE` trả về thành công chưa chứng minh tập đích đã đúng: có thể vẫn thiếu bản ghi, nhân đôi sự kiện, gán sai tenant, làm lệch tổng tiền, bỏ qua phiên bản mới hoặc ghi đè sửa chữa của người khác. Backfill đúng phải quản lý **phạm vi, nguồn sự thật, phiên bản, thời gian hiệu lực, quyền thao tác, bằng chứng trước/sau và cơ chế phục hồi**.

Bài thuộc chương **Xử lý dữ liệu lỗi**, chủ đề **“Nạp bù dữ liệu (backfill) và đối soát sau sửa chữa”**. Nội dung gắn với data profiling, quy tắc và chỉ số chất lượng, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và thực hành **PostgreSQL/Java 17+**. Backfill phải giữ được các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, chứ không chỉ làm số dòng tăng.

Sau bài học, người học có thể:

1. Phân biệt **backfill, replay, reprocessing, repair, migration, compensating event** và **reconciliation**.
2. Xác định phạm vi sửa chữa theo partition, tenant, business key, source snapshot, source version và thời điểm.
3. Thiết kế quy trình **preflight → dry-run → approval → apply → reconcile → release/rollback** với kiểm soát rủi ro.
4. Nạp bổ sung bản ghi thiếu và sửa trường sai bằng thao tác có điều kiện, tránh ghi đè dữ liệu mới hơn hoặc nhân bản sau retry.
5. Đối soát cả **số lượng, danh sách khóa, field-level values, tổng số tiền theo đơn vị, tham chiếu, quarantine và lineage**.
6. Tính metric từ một bộ dữ liệu PostgreSQL **12 đơn nguồn**, **10 đơn đích trước sửa** và **12 đơn khớp sau sửa**.
7. Dùng Java 17 kiểm tra bằng chứng và ra quality gate độc lập với kết quả thực thi câu lệnh.
8. Quản lý quyền truy cập, audit, SLA, replay, rollback và thông báo tới consumer khi dữ liệu đã được hiệu chỉnh.

---

## 1. Backfill giải quyết vấn đề gì?

**Backfill** là quá trình đưa dữ liệu quá khứ hoặc phần dữ liệu thiếu/sai vào một tập đích theo **một kế hoạch đã xác định**. Dữ liệu có thể cần nạp bù vì:

- Pipeline bỏ sót phân vùng khi job gặp lỗi.
- Sự kiện đến muộn sau khi consumer đã nhận báo cáo.
- Mapping làm mất trường bắt buộc hoặc dùng sai đơn vị tiền tệ.
- Nguồn tham chiếu bị thiếu khiến các bản ghi bị quarantine.
- Bộ quy tắc chất lượng mới phát hiện tập bản ghi trước đây cần sửa.
- Sự cố deploy làm sai giá trị một khoảng thời gian.
- Downstream materialization bị mất hoặc lặp dữ liệu do retry.

**Backfill không đồng nghĩa ghi tất cả dữ liệu cũ trở lại đích.** Chỉ nên tác động lên **phạm vi được phê duyệt**, chọn đúng phiên bản nguồn và giữ tính toàn vẹn của dữ liệu đang được ghi mới.

### 1.1. Các thao tác liên quan nhưng khác nhau

| Thuật ngữ | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| **Backfill** | Nạp phần lịch sử thiếu hoặc sửa tập đích theo một nguồn được chốt. | Phải chốt scope, snapshot, expected và cách đối soát. |
| **Replay** | Phát lại sự kiện/operation từ log có provenance. | Event phải idempotent; có thể chứa update/delete có thứ tự. |
| **Reprocessing** | Chạy lại phép biến đổi trên dữ liệu lưu trữ. | Cùng mã nguồn và reference mới có thể cho kết quả khác. |
| **Repair** | Sửa bản ghi/tập dữ liệu vi phạm điều kiện. | Không thay raw evidence để che lỗi gốc. |
| **Migration** | Chuyển schema/platform/định dạng theo kế hoạch. | Có thể cần backfill nhưng có thêm yêu cầu tương thích và cutover. |
| **Compensating event** | Ghi một sự kiện điều chỉnh để đảo hoặc bù tác động trong hệ thống append-only. | Không đơn giản xóa lịch sử giao dịch tài chính. |
| **Reconciliation** | Đối chiếu độc lập giữa kết quả đích và số liệu/bằng chứng nguồn. | Phải dùng kỳ, grain, khóa, version và đơn vị thống nhất. |

Ví dụ, nếu một đơn bán hàng bị ghi thiếu do queue lag, replay theo event log có thể là cách backfill. Nhưng nếu source đã sửa khách hàng gắn với đơn, cần áp **phiên bản mới** đúng hợp đồng; replay lại event cũ một cách mù quáng có thể khiến đích bị **regression**.

### 1.2. “Đã sửa” và “đã kiểm chứng” là hai trạng thái

Một chu trình nên tách:

1. `DETECTED`: biết tập dữ liệu sai hoặc thiếu.
2. `QUARANTINED`: giữ bản ghi không đạt, có reason code.
3. `REPAIR_PLANNED`: xác định nguồn, phạm vi, tác động và owner.
4. `APPROVED`: kế hoạch sửa được phê duyệt.
5. `APPLIED`: thao tác ghi đã kết thúc về kỹ thuật.
6. `RECONCILING`: đang đối soát nội dung với expected snapshot.
7. `RECONCILED`: các invariant bắt buộc đã đạt trên đúng snapshot.
8. `PUBLISHED`: consumer được phép sử dụng phiên bản mới.
9. `REOPENED` hoặc `ROLLED_BACK`: phát hiện hậu kiểm không đạt và xử lý lại.

**APPLIED không đồng nghĩa RECONCILED; RECONCILED cũng không tự đồng nghĩa PUBLISHED.** Dữ liệu có thể đã khớp số lượng nhưng chưa đạt quality gate về khóa ngoại, chính sách bảo mật hoặc deadline consumer.

## 2. Chốt hợp đồng và bằng chứng trước khi sửa

Một kế hoạch backfill nên có:

| Nhóm thông tin | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| `incident_id / reason` | `INC-DQ-241`, lỗi mapping | Liên kết sửa chữa với sự cố và nguyên nhân. |
| `run_id / idempotency_key` | `BF-20261209-001` | Không áp một lô nhiều lần sau retry. |
| `dataset / owner` | `orders_curated`, đội dữ liệu đơn hàng | Ai được phép ghi và xác nhận? |
| `scope` | Ngày 09/12, tenant A/B, VND | Không sửa cả bảng vì một partition lỗi. |
| `business_grain` | `(tenant_id, order_id)` | Dedupe và reconcile đúng thực thể. |
| `source_snapshot_id` | `src-20261209-v1` | Nguồn sự thật được đóng băng. |
| `source_manifest` | 6 đơn A, 6 đơn B | Bằng chứng số kỳ vọng độc lập. |
| `source_version / offset` | Phiên bản của từng order | Chặn overwrite dữ liệu mới hơn. |
| `source_as_of` | Mốc biết được dữ liệu nguồn | Chống lookahead/replay sai lịch sử. |
| `target_snapshot_before` | Bản ảnh đích trước sửa | Phục vụ so chênh và rollback. |
| `business_time / ingestion_time` | Ngày đặt đơn / lúc nhận | Phân biệt late arrival và chốt nghiệp vụ. |
| `fields_allowed_to_update` | `customer_id`, `amount_vnd` | Hạn chế tác động ngoài phạm vi. |
| `quality_policy_version` | `dq-orders-v3` | Tái lập rule và ngưỡng. |
| `authorization / approval_ref` | Owner và consumer xác nhận | Chặn sửa tùy tiện dữ liệu quan trọng. |
| `reconciliation_contract` | Count + keys + field diff + sums | Định nghĩa “thành công” bằng evidence. |
| `rollback_or_compensation` | Snapshot/undo/compensating record | Khắc phục nếu phát hiện sửa sai. |

**Không lấy chính dữ liệu đích đang hỏng làm nguồn xác định số lượng kỳ vọng.** Nếu target thiếu hai đơn và manifest được xây từ `COUNT(*)` trên target, hệ thống sẽ “xác minh” sai thành đủ 10.

### 2.1. Grain phải được xác minh trước tiên

Một đơn hàng có thể xuất hiện ở nhiều tầng:

- Raw CDC: nhiều sự kiện **INSERT/UPDATE/DELETE** cho cùng `order_id`.
- Staging: nhiều retry cùng `event_id`.
- Curated current-state: một bản hiện hành theo `(tenant_id, order_id)`.
- Fact history: nhiều phiên bản hợp lệ theo effective date.

Bài thực hành dùng **current-state orders**: một hàng cho mỗi `(tenant_id, order_id)`, không lấy `COUNT(*)` trên raw CDC rồi coi là số đơn.

Nếu sản phẩm thật là bảng lịch sử SCD Type 2, backfill phải giữ khoảng hiệu lực **không chồng lấn**, không được upsert theo `order_id` làm mất các phiên bản lịch sử.

### 2.2. Chọn đúng nguồn sự thật

Nguồn dùng để backfill phải có:

1. Provenance: source system, snapshot ID, chủ sở hữu và thời điểm chốt.
2. Quy tắc khóa và phân vùng: mọi record thuộc đúng scope.
3. Version/sequence hợp lệ, không dùng bản cũ đè bản mới.
4. Manifest expected và tổng kiểm tra có thể đối chiếu.
5. Sự tương thích về schema, currency, UOM, timezone và reference.
6. Quyền sử dụng/lưu trữ, điều kiện xử lý PII và dữ liệu nhạy cảm.
7. Hỗ trợ tái lập: lần chạy sau đọc cùng snapshot phải có cùng nội dung.

Nếu bản ghi nguồn tự mâu thuẫn hoặc reference chưa xác minh, **HOLD** để xử lý evidence. Backfill không được biến dữ liệu nguồn đáng ngờ thành sự thật bằng cách đưa vào bảng đích.

## 3. Preflight: xác định phạm vi và vùng rủi ro

Một backfill an toàn có thể bắt đầu bằng **dry-run**:

- Liệt kê số **MISSING_TARGET**: có ở nguồn, chưa có ở target.
- Liệt kê **FIELD_MISMATCH**: cùng khóa nhưng giá trị khác theo contract.
- Liệt kê **ALREADY_MATCHED**: đã đúng, không ghi lại.
- Liệt kê **TARGET_NEWER**: target có source version mới hơn snapshot nguồn, **không được ghi đè**.
- Liệt kê **EXTRA_TARGET**: có ở target nhưng không có trong snapshot nguồn; có thể nằm ngoài scope, là tombstone hoặc bản thừa.
- Liệt kê **UNKNOWN_EVIDENCE**: thiếu source version, currency, reference hoặc không thể xác minh so sánh.

### 3.1. Phân biệt độ lệch dữ liệu và lỗi thao tác

| Tình trạng | Kết luận ban đầu | Quyết định |
| --- | --- | --- |
| Source có khóa K, target chưa có | Thiếu target theo scope nguồn chốt. | Đề xuất INSERT nếu đủ bằng chứng. |
| Source/target cùng K, amount khác | Cần xác định authoritative value và version. | UPDATE có điều kiện khi owner phê duyệt. |
| Target có version **cao hơn** source | Có nguy cơ hồi quy. | HOLD/BLOCK bản cập nhật cũ. |
| Cùng khóa nhưng khác tenant | Không tự coi là cùng đối tượng. | BLOCK cross-tenant overwrite. |
| Target có khóa mà source không có | Không mặc nhiên được DELETE. | Điều tra scope, tombstone và quyền lưu giữ. |
| Count bằng nhưng một ID mất, một ID dư | **Không đạt key reconciliation**. | Phải so danh sách khóa, không chỉ COUNT. |
| Count/keys bằng nhưng amount khác | **Không đạt field/amount reconciliation**. | Đối soát dữ liệu nghiệp vụ. |
| Amount tổng bằng nhưng từng record sai bù trừ | **Không đạt record-level equality**. | So key + field; tổng không đủ. |
| Thiếu manifest hoặc source chưa chốt | Không biết expected. | HOLD, không tự lấy target count. |
| Field NULL ở source có thể là masking | Chưa đủ bằng chứng để overwrite. | Xác minh provenance và semantic NULL. |

Trong DATA_QUALITY, **quarantine** là công cụ kiểm soát rủi ro, không phải thùng rác: lưu bản ghi lỗi, reason codes, thời điểm và source để điều tra. Không tự sửa giá trị chỉ vì nằm ngoài ngưỡng.

### 3.2. Chốt invariant sau backfill

Các điều kiện ví dụ cho một lô:

\[
K_{\mathrm{target}}=K_{\mathrm{source}},
\]

\[
\forall k,\ \operatorname{fields}_{\mathrm{target}}(k)
=\operatorname{fields}_{\mathrm{source}}(k)
\quad\text{trên những trường được phê duyệt},
\]

\[
\operatorname{count}_{\mathrm{target},g}
=\operatorname{count}_{\mathrm{manifest},g},
\]

\[
\operatorname{amount}_{\mathrm{target},g}
=\operatorname{amount}_{\mathrm{manifest},g},
\]

với \(g\) là tenant/currency/partition được xác định. Bên cạnh đó:

- Không thêm `EXTRA_TARGET` ngoài scope được phép.
- Không tạo duplicate business key.
- Không phá khóa ngoại/identity mapping.
- Không có bản ghi lỗi nặng chưa giải quyết trong tập sẽ publish.
- Không có `TARGET_NEWER` bị overwrite.
- Replay cùng `run_id` không làm thay đổi dữ liệu lần hai.
- Mọi chênh lệch còn lại phải có **approved exception**, không bị ẩn khỏi số liệu.

## 4. Quy trình chuẩn: preflight → nạp → đối soát → phát hành

~~~mermaid
flowchart TD
    A["Incident + scope + owner"] --> B["Freeze source snapshot / manifest / version"]
    B --> C["Profile source, target, reference"]
    C --> D{"Preflight gate"}
    D -->|PASS| E["Dry-run: missing, mismatch, newer, extra"]
    D -->|HOLD/BLOCK| Q["Quarantine / bổ sung evidence"]
    E --> F["Phê duyệt kế hoạch và cửa sổ sửa"]
    F --> G["Transactional conditional upsert"]
    G --> H["Write audit / preserve before snapshot"]
    H --> I["Key + row + count + sum + FK reconciliation"]
    I --> J{"Post-repair gate"}
    J -->|PASS| K["Publish corrected snapshot có version"]
    J -->|FAIL| L["Stop publish / rollback hoặc compensate"]
    L --> E
    Q --> C
    K --> M["Monitor late arrivals, downstream impact, SLA"]
~~~

**Điểm thiết kế:** việc sửa phải **giới hạn đúng phạm vi**, có cơ chế thực thi lại và không đặt nhãn “đã ổn” trước khi truy vấn đối soát độc lập đạt.

### 4.1. Vì sao cần transactional và idempotent?

Backfill có thể bị khởi động lại vì lỗi mạng, timeout, quá hạn điều phối hoặc người vận hành gọi lại. Nếu chỉ chạy `INSERT` không kiểm soát, retry tạo duplicate. Nếu chạy `UPDATE` tất cả record, các trường `updated_at` và CDC có thể đổi hàng loạt dù dữ liệu không đổi.

Một chiến lược thường dùng:

1. Khóa hoặc cô lập đúng phần đích trong transaction, tùy kích thước và DB.
2. Tính tập **delta** dựa trên source snapshot đã chốt.
3. Kiểm tra target không có phiên bản mới hơn.
4. Dùng `ON CONFLICT`/merge với khóa duy nhất theo đúng grain.
5. Chỉ UPDATE khi trường thực sự khác và source không cũ hơn.
6. Ghi audit cùng transaction (hoặc transactional outbox).
7. Reconcile sau commit ở một snapshot xác định.
8. Chỉ công bố/publish sau khi gate hậu kiểm PASS.

**Idempotency** có nghĩa retry cùng input/version không gây thêm thay đổi nghiệp vụ, **không có nghĩa mọi lần chạy đều làm ra kết quả đúng**. Lỗi nguồn hoặc rule sai vẫn có thể tái lập lỗi một cách “rất idempotent”.

### 4.2. Đổi dữ liệu lịch sử không được làm mất dòng sự kiện

Trong kho lưu trữ append-only, sửa giá trị của một giao dịch đã công bố thường cần **correction record** hoặc **bút toán bù**, không được tự ý xóa/ghi đè raw. Với bảng current-state được phép sửa, vẫn nên giữ:

- Snapshot trước và sau.
- `source_event_id`, `source_version` và người phê duyệt.
- Danh sách khóa thực sự đổi.
- Hash/checksum của input/output khi có thể.
- `run_id` và hệ thống nào đã tiêu thụ phiên bản cũ.

Ví dụ bài dùng **bảng target current-state** cho phép `UPSERT`, không phải sổ cái kế toán bất biến.

## 5. Ví dụ PostgreSQL: 12 đơn nguồn, 10 đơn đích trước sửa

Mọi số liệu, tenant và đơn hàng sau đây là **giả định học tập**. Chạy các đoạn PostgreSQL **tuần tự trong cùng một session** vì dùng bảng tạm. Không cần dữ liệu mạng hoặc package ngoài.

### 5.1. Kết quả cần chứng minh

Nguồn sự thật chứa **12 đơn** (tenant A: 6, B: 6). Tổng tiền theo đồng Việt Nam: **7.800.000 VND**.

Đích trước sửa có **10 đơn**:

- **O011, O012 thiếu hoàn toàn** ở tenant B.
- **O003** ở tenant A bị ghi `900.000` thay vì `300.000`.
- **O005** ở tenant A thiếu `customer_id`.
- **O008** ở tenant B bị ghi `820.000` thay vì `800.000`.
- **7 đơn còn lại** khớp toàn bộ trường đang đối soát.

Đích ban đầu có tổng **6.120.000 VND**; chênh lệch so nguồn là **−1.680.000 VND**. Sau một lô backfill hợp lệ, mục tiêu là **12 đơn, 12 khóa khớp, 12 hàng khớp, tổng 7.800.000 VND**, không có khóa thừa.

### 5.2. Khởi tạo nguồn snapshot bất biến của fixture

~~~sql
CREATE TEMP TABLE source_orders (
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_date date NOT NULL,
    customer_id text NOT NULL,
    amount_vnd numeric(18,0) NOT NULL
        CHECK (amount_vnd > 0),
    source_version integer NOT NULL
        CHECK (source_version > 0),
    PRIMARY KEY (source_snapshot_id, tenant_id, order_id)
);

INSERT INTO source_orders (
    source_snapshot_id, tenant_id, order_id, order_date,
    customer_id, amount_vnd, source_version
)
SELECT
    'src-20261209-v1',
    CASE WHEN n <= 6 THEN 'A' ELSE 'B' END,
    'O' || LPAD(n::text, 3, '0'),
    DATE '2026-12-09',
    'C' || LPAD(n::text, 3, '0'),
    n * 100000::numeric,
    1
FROM GENERATE_SERIES(1, 12) AS x(n);

SELECT
    tenant_id,
    COUNT(*) AS source_rows,
    SUM(amount_vnd) AS source_amount_vnd
FROM source_orders
WHERE source_snapshot_id = 'src-20261209-v1'
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Kỳ vọng: **A = 6 đơn / 2.100.000 VND**, **B = 6 đơn / 5.700.000 VND**.

**Trong production, bảng source phải đọc từ snapshot đã chốt/có bất biến hoặc transaction isolation phù hợp**, không tự gọi bảng đang được producer cập nhật liên tục là “nguồn sự thật”.

### 5.3. Manifest do nguồn độc lập xác nhận

~~~sql
CREATE TEMP TABLE source_manifests (
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_orders integer NOT NULL
        CHECK (expected_orders >= 0),
    expected_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (source_snapshot_id, tenant_id)
);

INSERT INTO source_manifests VALUES
    ('src-20261209-v1','A',6,2100000,
     TIMESTAMPTZ '2026-12-10 08:00+07'),
    ('src-20261209-v1','B',6,5700000,
     TIMESTAMPTZ '2026-12-10 08:00+07');

-- Kiểm chứng source snapshot trước khi dùng để sửa đích.
WITH src AS (
    SELECT
        source_snapshot_id, tenant_id,
        COUNT(*) AS actual_orders,
        SUM(amount_vnd) AS actual_amount_vnd
    FROM source_orders
    GROUP BY source_snapshot_id, tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(s.actual_orders, 0) AS source_orders,
    m.expected_amount_vnd,
    COALESCE(s.actual_amount_vnd, 0)
        AS source_amount_vnd,
    CASE
        WHEN m.finalized_at
             > TIMESTAMPTZ '2026-12-10 09:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(s.actual_orders, 0) <> m.expected_orders
          OR COALESCE(s.actual_amount_vnd, 0)
                <> m.expected_amount_vnd
            THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_READY_FOR_BACKFILL'
    END AS source_gate
FROM source_manifests m
LEFT JOIN src s
  ON s.source_snapshot_id = m.source_snapshot_id
 AND s.tenant_id = m.tenant_id
WHERE m.source_snapshot_id = 'src-20261209-v1'
ORDER BY m.tenant_id;
~~~

Cả hai tenant phải có `SOURCE_READY_FOR_BACKFILL`. **Không được chạy sửa nếu source snapshot chưa khớp manifest.** Ở hệ thống thật còn cần kiểm tra **tenant có trong nguồn nhưng không có manifest**, currency, schema, ACL, tổng theo loại giao dịch và manifest đã ký/phê duyệt.

### 5.4. Tạo target ban đầu có hai dạng lỗi

~~~sql
CREATE TEMP TABLE target_orders (
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_date date NOT NULL,
    customer_id text,
    amount_vnd numeric(18,0),
    source_version integer NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

INSERT INTO target_orders (
    tenant_id, order_id, order_date, customer_id,
    amount_vnd, source_version, updated_at
)
SELECT
    CASE WHEN n <= 6 THEN 'A' ELSE 'B' END,
    'O' || LPAD(n::text, 3, '0'),
    DATE '2026-12-09',
    CASE WHEN n = 5 THEN NULL
         ELSE 'C' || LPAD(n::text, 3, '0') END,
    CASE
        WHEN n = 3 THEN 900000::numeric
        WHEN n = 8 THEN 820000::numeric
        ELSE n * 100000::numeric
    END,
    1,
    TIMESTAMPTZ '2026-12-10 07:45+07'
FROM GENERATE_SERIES(1, 10) AS x(n);

SELECT
    tenant_id,
    COUNT(*) AS target_rows,
    SUM(amount_vnd) AS target_amount_vnd,
    COUNT(*) FILTER (WHERE customer_id IS NULL)
        AS missing_customer_ids
FROM target_orders
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Trước backfill:

| Tenant | Source count | Target count | Source amount | Target amount | Target − source |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 6 | 6 | 2.100.000 | **2.700.000** | **+600.000** |
| **B** | 6 | 4 | 5.700.000 | **3.420.000** | **−2.280.000** |
| **Tổng** | **12** | **10** | **7.800.000** | **6.120.000** | **−1.680.000** |

Số tiền ở A cao hơn nguồn, trong khi B thấp hơn nguồn. Chỉ nhìn tổng −1.680.000 VND có thể che **hai hướng sai khác**. Vì thế phải đối soát **theo tenant/currency/partition** và ở mức **từng khóa**.

### 5.5. View phân loại sai khác theo business key

~~~sql
CREATE TEMP VIEW reconciliation_checks AS
SELECT
    s.source_snapshot_id,
    s.tenant_id,
    s.order_id,
    s.order_date AS expected_order_date,
    s.customer_id AS expected_customer_id,
    s.amount_vnd AS expected_amount_vnd,
    s.source_version AS expected_source_version,
    t.order_date AS actual_order_date,
    t.customer_id AS actual_customer_id,
    t.amount_vnd AS actual_amount_vnd,
    t.source_version AS actual_source_version,
    CASE
        WHEN t.order_id IS NULL
            THEN 'MISSING_TARGET'
        WHEN t.source_version > s.source_version
            THEN 'TARGET_NEWER'
        WHEN t.order_date IS DISTINCT FROM s.order_date
          OR t.customer_id IS DISTINCT FROM s.customer_id
          OR t.amount_vnd IS DISTINCT FROM s.amount_vnd
          OR t.source_version IS DISTINCT FROM s.source_version
            THEN 'FIELD_MISMATCH'
        ELSE 'MATCHED'
    END AS reconciliation_status
FROM source_orders s
LEFT JOIN target_orders t
  ON t.tenant_id = s.tenant_id
 AND t.order_id = s.order_id
WHERE s.source_snapshot_id = 'src-20261209-v1';
~~~

So sánh dùng `IS DISTINCT FROM` vì nó **phân biệt NULL với giá trị có dữ liệu**. Với `<>` thông thường, biểu thức `NULL <> 'C005'` trả **UNKNOWN**, khiến lỗi O005 có thể không bị phát hiện nếu viết `WHERE t.customer_id <> s.customer_id`.

~~~sql
SELECT
    reconciliation_status,
    COUNT(*) AS source_orders
FROM reconciliation_checks
GROUP BY reconciliation_status
ORDER BY reconciliation_status;

SELECT
    tenant_id, order_id,
    expected_customer_id, actual_customer_id,
    expected_amount_vnd, actual_amount_vnd,
    reconciliation_status
FROM reconciliation_checks
WHERE reconciliation_status <> 'MATCHED'
ORDER BY tenant_id, order_id;
~~~

Trước sửa, kết quả chính xác là:

| Trạng thái | Số đơn | IDs |
| --- | ---: | --- |
| **MATCHED** | **7** | O001, O002, O004, O006, O007, O009, O010 |
| **FIELD_MISMATCH** | **3** | O003, O005, O008 |
| **MISSING_TARGET** | **2** | O011, O012 |
| **TARGET_NEWER** | **0** | Không có |

**Không được dùng `INNER JOIN` để đối soát** nếu mục tiêu là tìm thiếu target. Inner join sẽ chỉ giữ 10 khóa đã có và **làm biến mất O011/O012**, khiến độ đầy đủ có vẻ đạt.

### 5.6. Tìm khóa thừa bằng anti-join độc lập

View trên bắt đầu từ source nên **không bắt được target-only rows**. Kiểm tra riêng:

~~~sql
SELECT
    t.tenant_id, t.order_id,
    t.customer_id, t.amount_vnd, t.source_version
FROM target_orders t
LEFT JOIN source_orders s
  ON s.source_snapshot_id = 'src-20261209-v1'
 AND s.tenant_id = t.tenant_id
 AND s.order_id = t.order_id
WHERE s.order_id IS NULL
  AND t.order_date = DATE '2026-12-09'
  AND t.tenant_id IN ('A','B')
ORDER BY t.tenant_id, t.order_id;
~~~

Fixture trả **0 dòng**. Trong hệ thống thật, **EXTRA_TARGET không mặc nhiên là dữ liệu phải xóa**: có thể là record hợp lệ thuộc snapshot source mới hơn, lô khác, event bị thu hồi hoặc bản riêng của downstream. Cần xác nhận scope và chính sách delete/tombstone, không tự thực hiện `DELETE` vì một anti-join trả hàng.

## 6. Lập kế hoạch sửa, ghi audit và nạp có điều kiện

### 6.1. Chỉ sửa sau khi biết chính xác delta

Một kế hoạch dry-run phải có:

- `INSERT` cho O011, O012.
- `UPDATE` cho O003, O005, O008.
- `NOOP` cho 7 bản ghi đã khớp.
- `HOLD` cho bất kỳ record target mới hơn source hoặc có conflict ngoài scope.

Số thao tác **dự kiến** là **5**: **2 INSERT + 3 UPDATE**. Không nhân bản các record đã đúng chỉ để đạt số lượng 12.

### 6.2. Bảng kế hoạch/audit của lô

~~~sql
CREATE TEMP TABLE backfill_actions (
    run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    action_kind text NOT NULL
        CHECK (action_kind IN ('INSERT','UPDATE')),
    expected_order_date date NOT NULL,
    expected_customer_id text NOT NULL,
    expected_amount_vnd numeric(18,0) NOT NULL,
    expected_source_version integer NOT NULL,
    before_customer_id text,
    before_amount_vnd numeric(18,0),
    planned_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, tenant_id, order_id)
);

-- Giữ bảng before-image có cấu trúc giống view để so sánh.
CREATE TEMP TABLE pre_reconciliation AS
SELECT *
FROM reconciliation_checks
WHERE FALSE;
~~~

**Bảng `backfill_actions` ở đây là action plan có bằng chứng trước/sau, không phải WAL hoặc transaction log của DB.** Với production, cần thêm `executed_status`, số row thực sự thay đổi, approval, checksum, actor, `committed_at` và outbox event để tránh khai “APPLIED” chỉ vì đã có plan.

### 6.3. Transaction có khóa và điều kiện chống ghi đè

Đây là **transaction minh họa chạy trong fixture**. Không sử dụng nguyên mẫu khóa cả bảng cho kho sản xuất nhiều terabyte: production nên dùng partition/row-level locks, optimistic version predicates, kiểm soát CDC và transaction log phù hợp.

~~~sql
BEGIN;

-- Trong fixture nhỏ, khóa target để chặn concurrent writers
-- khi so với before-image và áp delta.
LOCK TABLE target_orders IN SHARE ROW EXCLUSIVE MODE;

-- Lần đầu lưu ảnh đối soát ban đầu; replay không ghi đè before.
INSERT INTO pre_reconciliation
SELECT *
FROM reconciliation_checks
WHERE NOT EXISTS (
    SELECT 1 FROM pre_reconciliation
);

-- Safety gate: không được nạp nếu source chưa khớp manifest
-- hoặc target chứa phiên bản mới hơn snapshot nguồn.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM source_manifests m
        LEFT JOIN (
            SELECT
                source_snapshot_id, tenant_id,
                COUNT(*) AS observed_count,
                SUM(amount_vnd) AS observed_amount
            FROM source_orders
            GROUP BY source_snapshot_id, tenant_id
        ) s
          ON s.source_snapshot_id = m.source_snapshot_id
         AND s.tenant_id = m.tenant_id
        WHERE m.source_snapshot_id = 'src-20261209-v1'
          AND (
              m.finalized_at > TIMESTAMPTZ '2026-12-10 09:00+07'
              OR COALESCE(s.observed_count, 0) <> m.expected_orders
              OR COALESCE(s.observed_amount, 0)
                    <> m.expected_amount_vnd
          )
    ) OR EXISTS (
        SELECT 1
        FROM reconciliation_checks
        WHERE reconciliation_status = 'TARGET_NEWER'
    ) THEN
        RAISE EXCEPTION 'BACKFILL_PREFLIGHT_FAILED';
    END IF;
END $$;

-- Tạo kế hoạch delta từ before-image, ghi ổn định theo run_id.
INSERT INTO backfill_actions (
    run_id, source_snapshot_id, tenant_id, order_id,
    action_kind, expected_order_date,
    expected_customer_id, expected_amount_vnd,
    expected_source_version, before_customer_id,
    before_amount_vnd, planned_at
)
SELECT
    'BF-20261209-001',
    p.source_snapshot_id,
    p.tenant_id,
    p.order_id,
    CASE
        WHEN p.reconciliation_status = 'MISSING_TARGET'
            THEN 'INSERT'
        ELSE 'UPDATE'
    END,
    p.expected_order_date,
    p.expected_customer_id,
    p.expected_amount_vnd,
    p.expected_source_version,
    p.actual_customer_id,
    p.actual_amount_vnd,
    TIMESTAMPTZ '2026-12-10 09:00+07'
FROM pre_reconciliation p
WHERE p.reconciliation_status IN (
    'MISSING_TARGET','FIELD_MISMATCH'
)
ON CONFLICT (run_id, tenant_id, order_id) DO NOTHING;

-- Có điều kiện: chỉ ghi khi nội dung thực sự khác.
INSERT INTO target_orders (
    tenant_id, order_id, order_date, customer_id,
    amount_vnd, source_version, updated_at
)
SELECT
    a.tenant_id,
    a.order_id,
    a.expected_order_date,
    a.expected_customer_id,
    a.expected_amount_vnd,
    a.expected_source_version,
    TIMESTAMPTZ '2026-12-10 09:00+07'
FROM backfill_actions a
WHERE a.run_id = 'BF-20261209-001'
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    order_date = EXCLUDED.order_date,
    customer_id = EXCLUDED.customer_id,
    amount_vnd = EXCLUDED.amount_vnd,
    source_version = EXCLUDED.source_version,
    updated_at = EXCLUDED.updated_at
WHERE target_orders.source_version
        <= EXCLUDED.source_version
  AND (
      target_orders.order_date
          IS DISTINCT FROM EXCLUDED.order_date
      OR target_orders.customer_id
          IS DISTINCT FROM EXCLUDED.customer_id
      OR target_orders.amount_vnd
          IS DISTINCT FROM EXCLUDED.amount_vnd
      OR target_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
  );

COMMIT;
~~~

**Ý nghĩa kỹ thuật quan trọng:**

- `PRIMARY KEY (tenant_id,order_id)` chặn trùng khóa nghiệp vụ trong target current-state.
- `ON CONFLICT ... DO UPDATE` cho phép INSERT thiếu và UPDATE sai bằng một lệnh.
- `WHERE target_orders.source_version <= EXCLUDED.source_version` ngăn nguồn cũ ghi đè target mới hơn.
- Điều kiện `IS DISTINCT FROM` ngăn UPDATE không cần thiết, giúp retry không làm đổi `updated_at` và tránh tạo CDC thừa.
- `pre_reconciliation` giữ ảnh ban đầu; lần replay cùng session không thay bằng ảnh mới.
- `backfill_actions` dùng khóa `(run_id,tenant_id,order_id)` để giữ hành động theo lô.
- `LOCK TABLE` giúp demo có điểm nhất quán khi đọc/ghi target; **không thay thế quyền ghi, transaction isolation và cơ chế chống ghi tranh chấp trong production**.
- `COMMIT` mới chỉ nói transaction đã ghi; cần chạy hậu kiểm trước khi công bố.

**Giới hạn cần biết:** đoạn code dùng cùng source snapshot cho mọi lần chạy. Nếu snapshot nguồn thay đổi, phải tạo **run_id/policy mới** và kiểm tra lại, không dùng một `run_id` cũ với nội dung mới. Trong production, kiểm tra manifest phải bao gồm **đủ tất cả tenant/partition kỳ vọng, checksum, quyền truy cập, schema và source immutability**; phép kiểm tra ngắn trong transaction chỉ minh họa hai tenant đã được định nghĩa.

### 6.4. Kiểm tra số action đã lên kế hoạch

~~~sql
SELECT
    action_kind,
    COUNT(*) AS planned_actions
FROM backfill_actions
WHERE run_id = 'BF-20261209-001'
GROUP BY action_kind
ORDER BY action_kind;
~~~

Kết quả:

| Action | Số khóa |
| --- | ---: |
| **INSERT** | **2** |
| **UPDATE** | **3** |
| **Tổng** | **5** |

Trong fixture cô lập, tất cả năm action được áp đúng. **Ở production, số action lên kế hoạch không được tự diễn giải thành số update đã commit** nếu có concurrency, policy precedence hoặc conflict: cần lưu `RETURNING`/row count/outbox tại transaction và hậu kiểm trạng thái thực tế.

### 6.5. Kiểm thử replay idempotent

Chạy lại **chỉ transaction block ở mục 6.3** trong cùng session, **không tạo lại fixture DDL**:

- Khóa action plan không tạo thêm record.
- `target_orders` đã khớp expected, nên `WHERE ... IS DISTINCT FROM` không cho UPDATE lại.
- Số hàng target vẫn **12**, tổng tiền vẫn **7.800.000 VND**.
- Không tạo thêm `updated_at` chỉ vì retry.
- `backfill_actions` vẫn chỉ có **5** record cùng `run_id`.

Có thể đối chiếu trước/sau retry:

~~~sql
SELECT
    COUNT(*) AS target_orders,
    SUM(amount_vnd) AS target_total_vnd,
    COUNT(*) FILTER (
        WHERE updated_at =
              TIMESTAMPTZ '2026-12-10 09:00+07'
    ) AS rows_touched_by_demo_backfill
FROM target_orders;
~~~

Sau sửa và sau retry, `rows_touched_by_demo_backfill=5` trong fixture: hai hàng được thêm và ba hàng được sửa. **Tuy nhiên, timestamp bằng nhau không phải audit đáng tin trong hệ thống thực.** Phải dùng `run_id`/outbox và lịch sử commit để xác định chính xác thao tác của từng lô.

## 7. Đối soát sau sửa chữa: không chỉ `COUNT(*)`

### 7.1. So before/after theo từng business key

~~~sql
SELECT
    phase,
    reconciliation_status,
    COUNT(*) AS source_keys
FROM (
    SELECT
        'BEFORE'::text AS phase,
        reconciliation_status
    FROM pre_reconciliation

    UNION ALL

    SELECT
        'AFTER'::text AS phase,
        reconciliation_status
    FROM reconciliation_checks
) x
GROUP BY phase, reconciliation_status
ORDER BY phase, reconciliation_status;
~~~

Kết quả:

| Pha | MATCHED | FIELD_MISMATCH | MISSING_TARGET | TARGET_NEWER |
| --- | ---: | ---: | ---: | ---: |
| **BEFORE** | **7** | **3** | **2** | **0** |
| **AFTER** | **12** | **0** | **0** | **0** |

Tại AFTER, phải chắc chắn **12/12 source keys** khớp với target trên cả `order_date`, `customer_id`, `amount_vnd` và `source_version`.

**Cảnh báo:** tỷ lệ `12/12` trong mẫu nguồn không tự chứng minh source snapshot đầy đủ. Vì vậy cần một gate **source vs independent manifest** và kiểm tra target-only keys; nếu nguồn bị mất một phân vùng, đối soát hai bảng cùng thiếu có thể cho kết quả “khớp” giả.

### 7.2. So số lượng và tổng tiền theo tenant

~~~sql
WITH expected AS (
    SELECT
        tenant_id,
        COUNT(*) AS expected_orders,
        SUM(amount_vnd) AS expected_amount_vnd
    FROM source_orders
    WHERE source_snapshot_id = 'src-20261209-v1'
    GROUP BY tenant_id
),
actual AS (
    SELECT
        tenant_id,
        COUNT(*) AS actual_orders,
        SUM(amount_vnd) AS actual_amount_vnd
    FROM target_orders
    WHERE order_date = DATE '2026-12-09'
      AND tenant_id IN ('A','B')
    GROUP BY tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(a.actual_orders, 0) AS actual_orders,
    COALESCE(a.actual_orders, 0) - m.expected_orders
        AS count_delta,
    m.expected_amount_vnd,
    COALESCE(a.actual_amount_vnd, 0) AS actual_amount_vnd,
    COALESCE(a.actual_amount_vnd, 0) - m.expected_amount_vnd
        AS amount_delta_vnd
FROM expected m
LEFT JOIN actual a USING (tenant_id)
ORDER BY m.tenant_id;
~~~

Sau sửa:

| Tenant | Expected | Actual | Count delta | Expected amount | Actual amount | Amount delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 6 | 6 | **0** | 2.100.000 | 2.100.000 | **0** |
| **B** | 6 | 6 | **0** | 5.700.000 | 5.700.000 | **0** |
| **Tổng** | **12** | **12** | **0** | **7.800.000** | **7.800.000** | **0** |

**Không cộng trực tiếp VND với USD** trong báo cáo thật. Nếu có nhiều currency hoặc đơn vị đo, group theo `currency/unit`, chỉ quy đổi khi có policy tỷ giá và thời điểm được phê duyệt.

### 7.3. Check hoàn chỉnh ở ba cấp

Một gate hậu kiểm cần ba loại kiểm tra độc lập:

**Cấp 1 – Manifest/source:** source snapshot đủ theo manifest.

**Cấp 2 – Key/row:** không thiếu key, không target-only key, từng trường quan trọng khớp, source version không bị lùi.

**Cấp 3 – Aggregate/downstream:** count, sum, uniqueness, FK, source-to-target accepted/quarantined và số tiền theo nhóm; không làm tăng fanout tại join downstream.

Một truy vấn gate cuối cho fixture:

~~~sql
WITH source_summary AS (
    SELECT
        COUNT(*) AS expected_keys,
        SUM(amount_vnd) AS expected_amount
    FROM source_orders
    WHERE source_snapshot_id = 'src-20261209-v1'
),
target_summary AS (
    SELECT
        COUNT(*) AS actual_keys,
        SUM(amount_vnd) AS actual_amount
    FROM target_orders
    WHERE order_date = DATE '2026-12-09'
      AND tenant_id IN ('A','B')
),
row_diffs AS (
    SELECT
        COUNT(*) FILTER (
            WHERE reconciliation_status <> 'MATCHED'
        ) AS not_matched
    FROM reconciliation_checks
),
extra_keys AS (
    SELECT COUNT(*) AS unexpected
    FROM target_orders t
    WHERE t.order_date = DATE '2026-12-09'
      AND t.tenant_id IN ('A','B')
      AND NOT EXISTS (
          SELECT 1
          FROM source_orders s
          WHERE s.source_snapshot_id = 'src-20261209-v1'
            AND s.tenant_id = t.tenant_id
            AND s.order_id = t.order_id
      )
)
SELECT
    s.expected_keys, t.actual_keys,
    s.expected_amount, t.actual_amount,
    d.not_matched, x.unexpected,
    CASE
        WHEN s.expected_keys = t.actual_keys
         AND s.expected_amount = t.actual_amount
         AND d.not_matched = 0
         AND x.unexpected = 0
            THEN 'RECONCILED'
        ELSE 'NOT_RECONCILED'
    END AS repair_gate
FROM source_summary s
CROSS JOIN target_summary t
CROSS JOIN row_diffs d
CROSS JOIN extra_keys x;
~~~

Kết quả **RECONCILED** trên fixture. Để đạt production-ready, còn phải chứng minh manifest độc lập, đầy đủ partition, các luật critical khác, version và downstream reconciliation. Không biến một check nhỏ này thành giấy phép publish không điều kiện.

### 7.4. Đối soát field-level quan trọng hơn tổng số

Giả sử một đơn bị ghi dư 100.000 VND và đơn khác ghi thiếu đúng 100.000 VND: **tổng tiền vẫn khớp** nhưng ít nhất hai record sai. Tương tự, target có 12 dòng nhưng thiếu O011 và thừa một O999: **count bằng**, vẫn thiếu đúng một khóa.

Vì vậy nên dùng nhiều lớp invariant:

1. **Key set equality:** source keys = target keys trong scope.
2. **Row values equality:** so từng field quan trọng bằng `IS DISTINCT FROM`.
3. **Aggregate equality:** số dòng và tổng tiền theo currency/tenant/date.
4. **Reference integrity:** customer/order/product references hợp lệ theo namespace, temporal interval.
5. **Grain and uniqueness:** không nhân bản event/order keys.
6. **Timeliness:** phần bù có đến trước hạn consumer không?
7. **Lineage:** mỗi record có thể truy tới source snapshot, run ID và kết quả kiểm tra.

### 7.5. Đếm nhiều findings trên một đơn

Một đơn có thể thiếu customer_id **và** amount mismatch. Nếu đếm số lượt vi phạm, kết quả có thể lớn hơn số khóa sai.

Nên lưu bảng:

`(run_id, tenant_id, order_id, rule_code, observed_value, expected_value, severity, evidence_ref)`

và tính:

- `finding_occurrences = COUNT(*)`.
- `affected_business_keys = COUNT(DISTINCT (tenant_id, order_id))` hoặc một biểu diễn khóa ghép tương đương.
- `failed_partition_count` theo scope/partition.
- `unresolved_count` không bao gồm những issue đã được sửa **và có bằng chứng hậu kiểm**.

Không cộng số lượng lỗi từng rule rồi gọi là số bản ghi lỗi.

## 8. Source version và vấn đề concurrent updates

### 8.1. Vì sao điều kiện source version bắt buộc?

Giả sử O008 tại target đã được hệ thống live cập nhật thành `source_version=2` với giá trị đúng mới hơn, nhưng lô backfill dùng snapshot version 1. Nếu không kiểm tra version, quá trình sửa lỗi cũ có thể **ghi đè sửa chữa mới**, làm chất lượng giảm.

Rule cơ bản:

\[
\operatorname{allow\_update}
\implies v_{\mathrm{source}}\ge v_{\mathrm{target}}
\]

kèm điều kiện **same namespace/tenant**, provenance và kiểm tra giá trị thực sự khác. Tuy nhiên, version cần có **ngữ nghĩa và thứ tự rõ**: hai hệ thống khác nhau có `version=2` không nhất thiết so được. Production thường dùng source sequence, event offset hoặc compare-and-swap trên revision target.

### 8.2. Chỉ target newer là đủ để stop toàn lô?

Tùy yêu cầu:

- Với **lô bắt buộc atomic**, bất kỳ `TARGET_NEWER` nào khiến toàn lô HOLD/BLOCK cho đến khi điều tra.
- Với **partial backfill được phép**, có thể skip những khóa newer nhưng phải log rõ và **reconcile scope còn lại**; không tuyên bố cả partition đã khớp.
- Nếu dữ liệu nguồn vừa được sửa tiếp, hãy tạo **source snapshot version mới** và kế hoạch backfill mới.

Không xóa dòng newer hoặc giảm `source_version` chỉ để lên được số liệu kế hoạch.

### 8.3. Cạnh tranh ghi trong hệ thống production

Khóa bảng toàn bộ như demo không phù hợp với throughput lớn. Các lựa chọn thực tế gồm:

- Transaction theo partition/khoảng khóa với lock có phạm vi nhỏ.
- Optimistic concurrency `WHERE current_revision=read_revision`.
- Batch size giới hạn, circuit breaker và rollback từng chunk.
- Change-data-capture pause/replay/cutover có watermark.
- Conditional insert/update theo unique key và source ordering.
- Run ledger bền vững với trạng thái và checkpoint sau mỗi chunk.
- Transactional outbox/commit log để audit kết quả thực thi.
- Postcheck trên snapshot đồng nhất, tránh so nguồn lúc T1 với target lúc T2 đang thay đổi.

**Không sử dụng dấu thời gian cập nhật tự phát sinh làm phiên bản có thẩm quyền** khi clock có thể lệch hoặc nhiều nguồn ghi đồng thời.

## 9. Xử lý late arrivals, CDC và trạng thái cuối

### 9.1. Late arrival không phải luôn là dữ liệu sai

Một sự kiện phát sinh ngày 09/12 nhưng nhận ngày 11/12 có thể **đúng nghiệp vụ** và chỉ trễ về timeliness. Nếu consumer đã công bố snapshot ngày 10/12, backfill cần:

1. Đưa event đến đúng **business_date/partition**.
2. Chọn đúng reference và business rule **effective at event time**.
3. Ghi `ingested_at` và `backfill_applied_at` để đo độ trễ.
4. Phát **corrected snapshot/version** thay vì âm thầm thay báo cáo quá khứ.
5. Giữ kết luận SLA cũ nếu quá deadline, kể cả đã bổ sung đầy đủ về sau.

**Khôi phục completeness không xóa vi phạm timeliness lịch sử.**

### 9.2. CDC có thể có UPDATE/DELETE và retries

Nếu nguồn phát chuỗi:

~~~text
offset=100  order=O011  operation=INSERT  version=1
offset=101  order=O011  operation=UPDATE  version=2
offset=102  order=O011  operation=DELETE  version=3
~~~

Thì **replay chỉ offset=100** ở ngày hiện tại sẽ tạo lại đơn đã bị xóa nếu không hiểu sự kiện có thứ tự. Một current-state backfill phải xác định **trạng thái nguồn tại snapshot đã chọn**, kể cả tombstone và những sự kiện đã được bù.

Không coi mọi event có cùng `order_id` là retry; bản `UPDATE` là thay đổi hợp lệ. Nếu event ID trùng nhưng payload khác, phải phân loại conflict chứ không dùng `SELECT DISTINCT` tùy tiện.

### 9.3. Nạp bù cho sổ cái append-only

Với dữ liệu tài chính/kiểm toán, cần xem xét **bút toán đảo và bút toán bù** theo thiết kế domain, không UPDATE/DELETE raw đã được ghi nhận. Có thể dựng bảng current balance/snapshot đã hiệu chỉnh từ các sự kiện bù, nhưng phải giữ chuỗi nguyên thủy, source document, người phê duyệt và khả năng giải thích từng sai khác.

## 10. Java 17+: gate đối soát không phụ thuộc SQL đã commit

Đoạn Java dưới đây dùng thư viện chuẩn và `BigDecimal` để kiểm tra:

- **Đúng danh sách khóa** giữa source và target theo tenant.
- Không có duplicate composite keys trong mỗi tập.
- Không ghi đè source version mới hơn.
- Các trường `order_date`, `customer_id`, `amount_vnd` và `source_version` khớp.
- Count/sum theo nguồn và từng tenant.
- **PASS** chỉ khi không thiếu/thừa/sai record và không có bất nhất.
- Trả **BLOCK/HOLD** với reason, không tự sửa dữ liệu.

Input giả định là **source snapshot và target snapshot đã được chốt**; Java không truy cập bảng đang thay đổi hoặc đọc manifest từ target.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class BackfillReconciliationGate {
    enum Status {
        MATCHED, MISSING_TARGET, FIELD_MISMATCH,
        TARGET_NEWER, EXTRA_TARGET
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Key(String tenant, String orderId) {}

    record Order(
        String tenant,
        String orderId,
        LocalDate orderDate,
        String customerId,
        BigDecimal amountVnd,
        long sourceVersion
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Finding(Key key, Status status, String reason) {}

    record Report(
        Gate gate,
        int expectedCount,
        int actualCount,
        BigDecimal expectedAmountVnd,
        BigDecimal actualAmountVnd,
        List<Finding> findings,
        String reason
    ) {}

    static Map<Key, Order> index(List<Order> orders) {
        Map<Key, Order> indexed = new HashMap<>();
        for (Order o : orders) {
            if (o == null || o.tenant() == null
                    || o.tenant().isBlank()
                    || o.orderId() == null || o.orderId().isBlank()
                    || o.orderDate() == null
                    || o.amountVnd() == null
                    || o.sourceVersion() <= 0
                    || indexed.putIfAbsent(o.key(), o) != null) {
                throw new IllegalArgumentException(
                    "INVALID_ORDER_OR_DUPLICATE_BUSINESS_KEY"
                );
            }
        }
        return indexed;
    }

    static BigDecimal sumByTenant(
        Map<Key, Order> orders, String tenant
    ) {
        BigDecimal result = BigDecimal.ZERO;
        for (Order o : orders.values()) {
            if (o.tenant().equals(tenant)) {
                result = result.add(o.amountVnd());
            }
        }
        return result;
    }

    static BigDecimal sumAll(Map<Key, Order> orders) {
        BigDecimal result = BigDecimal.ZERO;
        for (Order o : orders.values()) {
            result = result.add(o.amountVnd());
        }
        return result;
    }

    static Report reconcile(
        List<Order> source, List<Order> target,
        Map<String, Integer> manifestCounts,
        Map<String, BigDecimal> manifestAmounts
    ) {
        if (source == null || target == null
                || manifestCounts == null || manifestAmounts == null
                || manifestCounts.isEmpty()) {
            return new Report(
                Gate.HOLD, 0, 0, null, null,
                List.of(), "MISSING_AUTHORITATIVE_EVIDENCE"
            );
        }

        Map<Key, Order> s;
        Map<Key, Order> t;
        try {
            s = index(source);
            t = index(target);
        } catch (IllegalArgumentException ex) {
            return new Report(
                Gate.BLOCK, source.size(), target.size(),
                null, null, List.of(), ex.getMessage()
            );
        }

        Set<String> tenants = new HashSet<>();
        for (Key k : s.keySet()) tenants.add(k.tenant());
        for (Key k : t.keySet()) tenants.add(k.tenant());

        // Manifest phải liệt kê đúng tập tenant đang có quyền được đo.
        if (!tenants.equals(manifestCounts.keySet())
                || !tenants.equals(manifestAmounts.keySet())) {
            return new Report(
                Gate.HOLD, s.size(), t.size(),
                sumAll(s), sumAll(t),
                List.of(), "MANIFEST_SCOPE_MISMATCH"
            );
        }

        for (String tenant : tenants) {
            int expectedInSource = 0;
            for (Key k : s.keySet()) {
                if (k.tenant().equals(tenant)) expectedInSource++;
            }

            Integer declaredCount = manifestCounts.get(tenant);
            BigDecimal declaredAmount = manifestAmounts.get(tenant);
            if (declaredCount == null || declaredCount < 0
                    || declaredAmount == null
                    || declaredCount != expectedInSource
                    || declaredAmount.compareTo(
                        sumByTenant(s, tenant)
                    ) != 0) {
                return new Report(
                    Gate.HOLD, s.size(), t.size(),
                    sumAll(s), sumAll(t),
                    List.of(), "SOURCE_NOT_RECONCILED_TO_MANIFEST"
                );
            }
        }

        List<Finding> findings = new ArrayList<>();
        boolean newer = false;
        boolean mismatch = false;

        for (Order expected : s.values()) {
            Order actual = t.get(expected.key());
            if (actual == null) {
                mismatch = true;
                findings.add(new Finding(
                    expected.key(), Status.MISSING_TARGET,
                    "ORDER_MISSING_FROM_TARGET"
                ));
            } else if (actual.sourceVersion()
                    > expected.sourceVersion()) {
                newer = true;
                findings.add(new Finding(
                    expected.key(), Status.TARGET_NEWER,
                    "DO_NOT_OVERWRITE_NEWER_TARGET"
                ));
            } else if (!Objects.equals(
                    expected.orderDate(), actual.orderDate())
                    || !Objects.equals(
                        expected.customerId(), actual.customerId())
                    || expected.amountVnd().compareTo(
                        actual.amountVnd()) != 0
                    || expected.sourceVersion()
                        != actual.sourceVersion()) {
                mismatch = true;
                findings.add(new Finding(
                    expected.key(), Status.FIELD_MISMATCH,
                    "KEY_MATCHES_BUT_VALUES_DIFFER"
                ));
            } else {
                findings.add(new Finding(
                    expected.key(), Status.MATCHED, "VALUES_MATCH"
                ));
            }
        }

        for (Key key : t.keySet()) {
            if (!s.containsKey(key)) {
                mismatch = true;
                findings.add(new Finding(
                    key, Status.EXTRA_TARGET,
                    "TARGET_ONLY_KEY_NEEDS_INVESTIGATION"
                ));
            }
        }

        BigDecimal sourceAmount = sumAll(s);
        BigDecimal targetAmount = sumAll(t);
        Gate gate = newer ? Gate.HOLD
            : mismatch
              || s.size() != t.size()
              || sourceAmount.compareTo(targetAmount) != 0
                ? Gate.BLOCK : Gate.PASS;

        return new Report(
            gate, s.size(), t.size(),
            sourceAmount, targetAmount,
            List.copyOf(findings),
            gate == Gate.PASS
                ? "RECONCILED_WITH_SOURCE_AND_MANIFEST"
                : "RECONCILIATION_NOT_PASSED"
        );
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-12-09");
        List<Order> src = new ArrayList<>();
        List<Order> before = new ArrayList<>();

        for (int n = 1; n <= 12; n++) {
            String tenant = n <= 6 ? "A" : "B";
            String id = "O%03d".formatted(n);
            String customer = "C%03d".formatted(n);
            BigDecimal money = BigDecimal.valueOf(n * 100000L);

            src.add(new Order(
                tenant, id, day, customer, money, 1
            ));

            if (n <= 10) {
                before.add(new Order(
                    tenant, id, day,
                    n == 5 ? null : customer,
                    n == 3 ? new BigDecimal("900000")
                      : n == 8 ? new BigDecimal("820000")
                      : money,
                    1
                ));
            }
        }

        Map<String, Integer> counts =
            Map.of("A", 6, "B", 6);
        Map<String, BigDecimal> amounts =
            Map.of(
                "A", new BigDecimal("2100000"),
                "B", new BigDecimal("5700000")
            );

        Report prior = reconcile(src, before, counts, amounts);
        System.out.println(
            "BEFORE: " + prior.gate() + ", "
            + prior.actualCount() + " rows, "
            + prior.actualAmountVnd() + " VND"
        );
        // BEFORE: BLOCK, 10 rows, 6120000 VND

        Report after = reconcile(src, src, counts, amounts);
        System.out.println(
            "AFTER: " + after.gate() + ", "
            + after.actualCount() + " rows, "
            + after.actualAmountVnd() + " VND"
        );
        // AFTER: PASS, 12 rows, 7800000 VND
    }
}
~~~

### 10.1. Java mẫu chưa thay thế điều gì?

- `reconcile(src,src)` minh họa **trạng thái target sau khi đã sửa đúng**, không tự nạp database.
- `manifestCounts/manifestAmounts` phải đến từ nguồn kiểm chứng độc lập, không xây từ `src` trong production.
- Java chỉ xét hai tenant được truyền, chưa kiểm chứng thời điểm `manifest_finalized_at`, source snapshot ID và ACL.
- Chưa có logic currency, discount, refund, timezone, FK đến customer/product registry hoặc tombstone.
- `Map<Key,Order>` có thể dùng nhiều bộ nhớ nếu source rất lớn; production nên reconcile theo partition hoặc streaming.
- Gate **PASS ở Java** là PASS các invariant mẫu, **không** có nghĩa consumer đã nhận corrected snapshot đúng hạn.
- Không tự sửa bản ghi bị `TARGET_NEWER`; phải điều tra phiên bản nguồn/đích.
- Chưa lưu audit per-run trong database; orchestration phải ghi ledger và bảo vệ thao tác thực thi.

## 11. Quarantine, phiên bản sửa và approved exception

Không phải mọi trường hợp sai đều giải quyết bằng UPDATE.

| Loại vấn đề | Trạng thái | Xử lý được phép |
| --- | --- | --- |
| Thiếu đích, nguồn đã chốt | `MISSING_TARGET` | INSERT có điều kiện, rồi reconcile. |
| Sai giá trị do ETL, nguồn có thẩm quyền | `FIELD_MISMATCH` | UPDATE các trường được duyệt theo version. |
| Target có version cao hơn | `TARGET_NEWER` | HOLD, điều tra; không ghi đè. |
| Nguồn không khớp manifest | `SOURCE_NOT_RECONCILED` | HOLD/BLOCK lô; sửa nguồn/reference trước. |
| Mã khách không có trong registry | `INVALID_REFERENCE` | Quarantine, bổ sung bằng chứng/registry, replay. |
| Cùng key nhưng hai payload mâu thuẫn | `CONFLICTING_EVENT` | HOLD, xác định phiên bản/offset đúng. |
| Target-only key | `EXTRA_TARGET` | Điều tra tombstone/ownership, không tự DELETE. |
| Ngoại lệ nghiệp vụ có phê duyệt | `APPROVED_EXCEPTION` | Lưu ID, scope, hạn và owner; vẫn báo count. |
| Backfill đã ghi nhưng hậu kiểm không đạt | `APPLIED_NOT_RECONCILED` | Ngăn publish, rollback/compensate theo kế hoạch. |

**Quarantine không được bỏ khỏi metric một cách vô hình.** Nếu consumer cho phép partial publish, báo đầy đủ **expected, accepted, held, blocked, quarantined và pending replay** theo cùng partition và run version.

Một approved exception không có nghĩa “dữ liệu đúng”. Nó có nghĩa **tổ chức biết và chấp nhận rủi ro trong một phạm vi đã phê duyệt**. Cần recheck khi hết hạn, và không cho exception cũ tự kéo dài.

### 11.1. Quyền riêng tư và truy vết

- Chỉ người có nhiệm vụ mới được xem `customer_id` và các trường nhạy cảm.
- Lưu **record references**, checksum, reason codes và masked values trong metric/dashboard rộng rãi.
- Kho raw/quarantine cần ACL và retention policy.
- Audit phải tách người phê duyệt với service account thực thi khi yêu cầu kiểm soát phân quyền.
- Không ghi full PII vào tên metric labels, log không kiểm soát hoặc thông báo chat.
- Khi backfill ảnh hưởng lịch sử truy cập/identity, cần kiểm tra downstream quyền truy cập và sự gộp nhầm.

## 12. Bảo vệ consumer khi dữ liệu lịch sử được sửa

Một batch đã `RECONCILED` có thể ảnh hưởng:

- Dashboard theo ngày đã công bố.
- Snapshot/feature store dùng cho mô hình.
- Report doanh thu/thuế/đối soát tài chính.
- CDC sink, warehouse marts, search index và cache.
- Downstream dùng canonical IDs hoặc khóa ngoại.
- Kết quả SLA và cảnh báo đã phát trước đó.

### 12.1. Không âm thầm sửa báo cáo đã chốt

Một quy trình publish an toàn:

1. Gắn `corrected_snapshot_version`, ví dụ `orders-20261209-r2`.
2. Công bố `effective_business_date` và `published_at` riêng.
3. Cho biết **những partition/tenants thay đổi** và số lượng/giá trị trước/sau.
4. Phân biệt số liệu được **restated** với số liệu tại thời điểm báo cáo cũ.
5. Yêu cầu downstream xác nhận hoặc tự động invalidate cache theo contract.
6. Nếu có consumer không thể hồi cứu, xác định cách bút toán điều chỉnh riêng.
7. Giữ lịch sử incident và thông báo các phần mềm/hợp đồng phụ thuộc.
8. Không xóa dấu vết về **vi phạm timeliness ban đầu** sau khi đã bổ sung dữ liệu.

### 12.2. Phân biệt rollback và compensating correction

**Rollback transaction** chỉ giúp khi thao tác chưa commit. Khi đã commit/publish và nhiều consumer đã nhận, không thể coi `ROLLBACK` là đủ.

Tùy hệ thống:

- Khôi phục snapshot cũ và rebuild downstream có kiểm soát.
- Gửi correction/tombstone event có version.
- Ghi compensating transactions khi domain yêu cầu bất biến.
- Phát manifest mới và chạy reconciliation lại trên toàn bộ consumer.
- Mở incident nếu dữ liệu sai ảnh hưởng quyền truy cập hoặc quyết định nghiệp vụ.

**Không tự reverse chỉ bằng một UPDATE ngược** nếu có giao dịch hợp lệ mới phát sinh sau lúc sửa; phải kiểm tra source version và dòng sự kiện trước khi bù.

## 13. Giám sát backfill và hậu kiểm

### 13.1. Những metric cần lưu

| Metric | Grain / định nghĩa |
| --- | --- |
| `backfill_run_count` | Run ID và source snapshot. |
| `planned_insert_keys` | Số khóa nguồn chưa có đích. |
| `planned_update_keys` | Số khóa sai field được phép sửa. |
| `committed_insert_count` | Số INSERT **thực sự commit**, không chỉ plan. |
| `committed_update_count` | Số UPDATE **thực sự commit**. |
| `skipped_newer_count` | Số khóa target version mới hơn source. |
| `source_manifest_coverage` | Source received / expected nguồn đã chốt. |
| `source_target_key_match_rate` | Khóa source match / khóa source, theo scope. |
| `field_mismatch_count` | Số khóa có ít nhất một field sai. |
| `extra_target_count` | Target-only keys cần điều tra. |
| `amount_delta_by_currency` | Target total − expected source total. |
| `quarantine_pending_count` | Record bị giữ chưa khắc phục. |
| `reconciliation_gate` | PASS/HOLD/BLOCK và lý do. |
| `replay_idempotency_failures` | Retry gây thêm tác động nghiệp vụ trái phép. |
| `rollback_count` | Lần phải phục hồi hoặc bù dữ liệu. |
| `backfill_lag` | Từ lỗi phát sinh/phát hiện đến sửa và xác nhận. |
| `consumer_restated_partition_count` | Số partition báo cáo bị điều chỉnh. |
| `manifest_policy_version` | Version nguồn, rule và config cho phép replay. |

**Không lấy trung bình tỷ lệ thành công của các tenant với quy mô khác nhau.** Tính tổng tử số/mẫu số nếu các nhóm không chồng lấn và cùng định nghĩa; giữ metric riêng cho tenant có rủi ro cao.

### 13.2. Cảnh báo sau sửa chữa

~~~text
DATA_QUALITY / BACKFILL_RECONCILIATION
dataset=orders_curated
run_id=BF-20261209-001
source_snapshot_id=src-20261209-v1
business_date=2026-12-09
scope_tenants=A,B
before_target_count=10
source_manifest_expected_count=12
planned_inserts=2
planned_updates=3
after_target_count=12
source_target_matched_keys=12
field_mismatch_count=0
missing_target_count=0
extra_target_count=0
expected_amount_vnd=7800000
actual_amount_vnd=7800000
amount_delta_vnd=0
reconciliation_status=RECONCILED
publish_status=PENDING_CONSUMER_GATE
next_action=publish_versioned_corrected_snapshot_if_all_gates_pass
~~~

Bản ghi này là **kết quả fixture giả định**. Trong production, không suy `committed_insert_count=2` và `committed_update_count=3` chỉ từ bảng `backfill_actions`: phải dùng audit thực thi/transaction log. Kết quả hậu kiểm `RECONCILED` chứng minh **trạng thái cuối** khớp invariant đã chọn, không tự cho biết từng dòng được thay đổi bởi thao tác nào.

### 13.3. Giám sát sau khi publish

Backfill không phải sự kiện kết thúc ngay khi SQL trả PASS. Cần:

- So báo cáo/hệ thống downstream với snapshot đích được công bố.
- Theo dõi duplicated facts do join hoặc replay CDC.
- Phát hiện lại cùng lỗi mapping ở các kỳ mới.
- Đo thời gian consumer thật sự nhận corrected snapshot.
- Kiểm tra ID/reference khi dữ liệu đi qua các biến đổi tiếp theo.
- Giữ một khoảng quan sát sau release và cơ chế rollback/incident reopen.
- Ghi run state và checkpoint vào hệ thống có độ bền phù hợp.

## 14. Lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Lấy target count làm expected | Thiếu dữ liệu không bị phát hiện. | Manifest độc lập từ source. |
| Replay mọi event một lần nữa | Duplicate hoặc ghi đè version mới. | Idempotency key và source order/version. |
| Chỉ check số dòng | Khóa thiếu/thừa có thể bù nhau. | So tập khóa và field values. |
| Chỉ check tổng tiền | Sai số hai hàng có thể triệt tiêu. | Reconcile per-key và group totals. |
| Dùng `INNER JOIN` cho diff | Mất hoàn toàn khóa thiếu target. | `LEFT JOIN`/anti-join hai chiều. |
| So field NULL bằng `<>` | Bỏ sót mismatch với NULL. | `IS DISTINCT FROM`. |
| Chạy update trước dry-run | Không biết blast radius/khả năng rollback. | Phê duyệt scope và action plan. |
| Ghi đè target version mới hơn | Hồi quy dữ liệu. | Version predicates/cas. |
| Dedupe mọi row cùng order ID | Mất CDC versions hợp lệ. | Dedupe theo event/version và grain. |
| Đếm action plan là action committed | Audit sai. | Capture `RETURNING`/transactional outbox. |
| Xem commit là PASS dữ liệu | Lỗi chưa được hậu kiểm. | Gate đối soát độc lập. |
| Xóa quarantine để tăng pass rate | Mất bằng chứng và dòng lỗi. | Lưu accepted/held/blocked và replay. |
| Cộng tổng tiền nhiều currency | Tổng vô nghĩa. | Group theo currency/UOM. |
| Sửa trong bảng raw append-only | Vi phạm lineage/kiểm toán. | Correction/compensating event. |
| Xóa trạng thái SLA trễ sau backfill | Sai lịch sử timeliness. | Giữ incident và correction timestamp. |
| Không báo consumer về restatement | Báo cáo trước/sau mâu thuẫn. | Publish snapshot version và impact notice. |

## 15. Bài tập thực hành

Sử dụng `source_orders`, `source_manifests`, `target_orders`, `reconciliation_checks`, `pre_reconciliation` và `backfill_actions` trong ví dụ:

1. **Khái niệm:** phân biệt backfill, replay, reprocessing, compensating event và reconciliation.
2. **Grain:** vì sao khóa `(tenant_id, order_id)` cần cả tenant? Nếu cùng `order_id` xuất hiện ở hai tenant, có được xem là duplicate không?
3. **Source manifest:** tính số dòng/tổng tiền của hai tenant, xác nhận A 6/2,1 triệu, B 6/5,7 triệu.
4. **Before profile:** xác nhận target 10 dòng, tổng 6,12 triệu; tính chênh so source theo từng tenant.
5. **Phân loại delta:** chạy `reconciliation_checks` trước sửa, liệt kê 2 khóa thiếu và 3 khóa lệch.
6. **NULL semantics:** vì sao O005 cần `IS DISTINCT FROM` để phát hiện customer ID thiếu?
7. **Dry-run:** tạo bảng action gồm 2 INSERT, 3 UPDATE và lý do; vì sao không update 7 dòng đã khớp?
8. **Transaction:** giải thích mục đích `LOCK TABLE` trong fixture và vì sao production nên dùng cơ chế hẹp hơn.
9. **Idempotency:** chạy lại transaction block, chứng minh target count, amount và `updated_at` không đổi ở các bản đã khớp.
10. **Newer target:** đặt `source_version=2` cho một target row trước khi chạy lại từ snapshot nguồn v1. Gate phải trả gì, vì sao?
11. **Unknown evidence:** nếu source thiếu currency hoặc version, có được mặc định cùng currency/version để sửa không?
12. **Post-reconciliation:** xác minh 12 MATCHED, 0 FIELD_MISMATCH, 0 MISSING_TARGET và 0 TARGET_NEWER.
13. **Extra target:** thêm O999 đúng ngày và tenant; vì sao count=13 là fail? Có được tự DELETE O999 không?
14. **Sum cancellation:** tạo hai amount mismatches +100.000/−100.000, tổng không đổi. Vì sao amount-only check vẫn sai?
15. **Tenant scope:** nếu O011 bị ghi vào tenant A thay vì B, điều gì xảy ra với key set, sum theo tenant và uniqueness?
16. **Source incompleteness:** xóa tạm một source order nhưng giữ manifest expected=12. Vì sao không được backfill từ source snapshot chưa đối soát?
17. **FK integrity:** nếu customer `C011` không tồn tại trong registry, vì sao hậu kiểm count/amount vẫn chưa đủ để publish?
18. **CDC:** xử lý INSERT v1 → UPDATE v2 → DELETE v3 ra sao, tránh replay v1 tạo lại dữ liệu đã bị xóa?
19. **Partial publish:** nếu consumer chỉ chấp nhận dữ liệu đủ 100%, có được publish 10 đơn rồi giữ hai đơn còn lại không?
20. **Correction history:** mô tả cách công bố corrected snapshot khi dữ liệu lịch sử đã dùng trong báo cáo doanh thu.
21. **Java:** chạy `BackfillReconciliationGate` với before/after và một record có version mới hơn; so Gate BLOCK/HOLD/PASS.
22. **Audit:** phân biệt số action lên kế hoạch, số action commit và số record cuối khớp. Cần log gì để chứng minh mỗi con số?
23. **Performance:** đề xuất partition/chunk size, watermark, retry policy và rollback plan cho bảng lớn.
24. **Monitoring:** xây dashboard gồm missing/extra/mismatch, amount deltas, quarantine, source manifest, replay lag và consumer readiness.
25. **Điều tra:** backfill hoàn tất nhưng downstream báo tăng số giao dịch do join fanout; cần đối soát ở những grain và tầng nào?
26. **Sáu chiều chất lượng:** nêu cách backfill có thể cải thiện completeness nhưng đồng thời gây lỗi consistency/uniqueness hoặc timeliness.

### Đáp án kiểm tra nhanh

- Nguồn đã chốt: **12 đơn / 7.800.000 VND**; A **6 / 2.100.000**, B **6 / 5.700.000**.
- Target trước sửa: **10 đơn / 6.120.000 VND**; A **6 / 2.700.000**, B **4 / 3.420.000**.
- **7 MATCHED, 3 FIELD_MISMATCH (O003, O005, O008), 2 MISSING_TARGET (O011, O012)**.
- Dry-run cần **3 UPDATE + 2 INSERT**, không tác động vào 7 bản ghi đã đúng.
- Sau sửa: **12 MATCHED, 0 unresolved field/key differences**, tổng **7.800.000 VND**, chênh amount theo từng tenant **0**.
- Backfill chạy lại cùng snapshot và `run_id` **không được tạo thêm bản ghi hoặc sửa lại bản đã đúng**.
- Dù tổng nguồn/đích bằng nhau, vẫn cần **key set, field equality, reference integrity, data grain và source-version checks**.
- Source snapshot không đủ manifest hoặc target version mới hơn là **HOLD/BLOCK**, không được tự sửa.
- **RECONCILED khác PUBLISHED**; consumer còn cần quality gate, snapshot version và thông báo restatement.
- Không xóa lịch sử trễ sau khi dữ liệu được nạp bù; timeliness incident phải được ghi nhận.

## Ghi nhớ

**Nạp bù dữ liệu chỉ đáng tin khi có phạm vi, nguồn chốt và bằng chứng đối soát sau sửa.** Đừng dừng ở “UPSERT thành công” hoặc “COUNT đã đủ”. Hãy kiểm tra **manifest độc lập, business keys, giá trị từng trường, version/namespace, tổng theo tenant/currency, extra/missing records, quarantine và downstream reconciliation**. Tổ chức backfill theo **dry-run, approval, conditional/idempotent write, audit, postcheck và publish có version**; bảo vệ raw lineage, không overwrite dữ liệu mới hơn và không xóa dấu vết vi phạm timeliness. Kết hợp PostgreSQL, Java 17, monitoring và quality gate để sửa dữ liệu **mà không tạo một lớp lỗi mới khó phát hiện hơn**.
