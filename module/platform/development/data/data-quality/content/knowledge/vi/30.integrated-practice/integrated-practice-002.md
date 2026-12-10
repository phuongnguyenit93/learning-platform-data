# Xác định khóa nghiệp vụ, dữ liệu trọng yếu và mục tiêu chất lượng

## 1. Bối cảnh bài thực hành tổng hợp

Trong một hệ thống thương mại điện tử, đội dữ liệu thường có ba câu hỏi tưởng chừng đơn giản:

1. **Đơn hàng nào là cùng một đơn hàng?** Một bản ghi được gửi lại, một lần cập nhật số tiền, hai đơn của hai tenant có cùng mã và hai đơn độc lập bị cấp cùng mã phải được đối xử khác nhau.
2. **Trường nào thực sự trọng yếu đối với kết quả kinh doanh?** Có những cột chỉ dùng hiển thị, nhưng cũng có những trường quyết định có ghi nhận doanh thu, giao hàng, hoàn tiền hoặc liên hệ đúng khách hàng hay không.
3. **“Dữ liệu tốt” đo bằng chỉ số nào, trên tập nào, trong thời hạn nào?** Một dashboard ghi “độ đầy đủ 99%” không đủ nếu không biết đang đếm physical receipts, đơn hàng logic, khách hàng hay các ô trong bảng.

Bài học thuộc chương **Thực hành tổng hợp** của **DATA_QUALITY**. Người học kết hợp **data profiling**, xác định *business key*, khoanh vùng **Critical Data Elements (CDE)**, đặt **quy tắc và mục tiêu chất lượng**, phát hiện sai lệch, tổ chức giám sát và thực hành với **SQL/Java**. Các chiều chất lượng sử dụng xuyên suốt gồm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Không có chiều nào được thay thế bằng việc chỉ kiểm định dạng.

### 1.1. Tình huống doanh nghiệp giả lập

Giả sử một nền tảng tên **ShopBridge (giả lập)** nhận dữ liệu từ:

- **Order API / CDC:** order headers của hai tenant `A` và `B`; có source order UID bất biến, số đơn hàng nghiệp vụ, khách hàng, số tiền, trạng thái và timestamp.
- **Payment gateway:** bản ghi capture cho những đơn `PAID`; có payment UID, merchant account, provider payment ID, liên kết về source order UID và số tiền đã thu.
- **Customer master:** danh mục khách hàng có phân vùng theo tenant; dùng để xác minh order trỏ tới khách hàng đang tồn tại trong reference snapshot phù hợp.
- **Producer manifest:** danh sách order UIDs được kỳ vọng trong một cửa sổ, tạo độc lập với những bản tin thực tế đã tới.
- **DATA_QUALITY evaluator:** SQL/Java kiểm nguồn, định danh, khóa nghiệp vụ, các CDE, đối soát thanh toán và freshness; ghi evidence, phân loại và quyết định release.

Tất cả mã, khách hàng, khoản tiền và thời gian trong bài là **dữ liệu tổng hợp**. Các business rules và ngưỡng cũng là **giả định dùng để luyện tập**, không phải quy định chung cho mọi doanh nghiệp.

### 1.2. Đầu ra cần bàn giao của người học

Sau bài, người học phải tạo được một bộ tài liệu và kết quả có thể kiểm chứng:

1. **Business grain & key contract:** định nghĩa từng thực thể, khóa nguồn, khóa nghiệp vụ, phạm vi unique, version và điều kiện được phép thay đổi.
2. **Data lineage & dependency map:** nguồn nào sở hữu từng trường, ai tiêu thụ, snapshot nào cần final để chấm.
3. **CDE register:** trường trọng yếu, business impact, mức rủi ro, owner, bảo mật và độ ưu tiên.
4. **Rule catalog:** từng predicate, dimension, grain, numerator, denominator, phạm vi, `as_of`, threshold, severity, action và evidence.
5. **Golden dataset & oracle:** số liệu tính tay độc lập với implementation, gồm bản ghi lỗi cụ thể.
6. **Kiểm tra SQL và Java 17:** code có thể tái tạo trên dữ liệu giả, kiểm exact identity và đối chiếu kết quả.
7. **Quality gate & runbook:** quy trình HOLD/quarantine/review/backfill, phân công owner, kiểm phục hồi và phát hành.
8. **Bài tập và đáp án:** giải thích tại sao một tỷ lệ hoặc một khóa là đúng, không chỉ trả kết quả từ câu query.

### 1.3. Kiến trúc logic

```mermaid
flowchart LR
    M["Producer manifest<br/>expected order UIDs"]
    O["Orders API / CDC<br/>versioned receipts"]
    C["Customer master<br/>reference snapshot"]
    P["Payment gateway<br/>capture receipts"]
    X["Canonicalization<br/>retry / revision / identities"]
    D["DQ rule engine<br/>SQL + Java 17"]
    G["Evidence + metrics<br/>snapshot / as-of / rule version"]
    R{"Release gate"}
    H["HOLD / quarantine<br/>incident + replay"]
    Y["Consumer orders<br/>finance / CRM / BI"]
    M --> D
    O --> X --> D
    C --> D
    P --> D
    D --> G --> R
    R -->|"Verified PASS"| Y
    R -->|"FAIL / unknown"| H
```

**Quan trọng:** hướng từ manifest tới rule engine là **nguồn kỳ vọng độc lập**. Nếu chỉ nhìn số events nhận được rồi tự đặt `expected=observed`, hệ thống sẽ không phát hiện một bản tin hoàn toàn không đến.

### 1.4. Quy tắc làm bài

- Không được gọi `physical_receipt_id` là khóa nghiệp vụ của đơn hàng.
- Không được dùng `SELECT DISTINCT order_no` để “sửa” trùng lặp trước khi đo.
- Không được xóa `NULL`/invalid rows khỏi mẫu số mà không công bố riêng.
- Không được lấy `MAX(ingested_at)` thay cho độ mới theo event time.
- Không được chọn dữ liệu của tenant A làm reference cho tenant B.
- Không được xem nguồn chưa đủ hoặc evaluator lỗi là một PASS ngầm.
- Không được tự động chọn một trong hai đơn hàng trùng khóa nếu chưa có thẩm quyền quyết định.
- Nếu dữ liệu thật khác hợp đồng giả lập, **điều chỉnh business contract và rule version trước**, không chỉnh ngầm SQL để tìm con số “xanh”.

## 2. Phân tích domain: xác định grain trước khi đặt khóa

### 2.1. Thực thể và ranh giới

| Data product / bảng logic | Grain dự kiến | Nguồn có thẩm quyền | Mục đích chính |
|---|---|---|---|
| `order_header_current` | **Một source order UID** còn hiệu lực tại snapshot. | Order API / CDC. | Trạng thái đơn, khách hàng, số tiền, xử lý fulfillment. |
| `order_header_versions` | Một `(tenant,source_order_uid,source_revision)`. | Order event log/CDC. | Replay, audit, correction. |
| `order_receipts` | Một physical delivery attempt. | Broker/ingest gateway. | At-least-once, retry/duplicate delivery metrics. |
| `order_line` | Một `(tenant,source_order_uid,line_uid)`. | Order details. | SKU, số lượng, line-level amount. |
| `payment_capture_current` | Một capture được xác minh theo provider ID. | Payment gateway. | Đối soát tiền thực thu, không tự suy từ trạng thái đơn. |
| `customer_master` | Một khách hàng trong tenant và reference snapshot. | Customer domain. | Referential integrity, owner/customer enrichment. |
| `expected_order_manifest` | Một expected source order UID theo tenant/window. | Producer control plane. | Chứng minh source completeness. |
| `dq_evaluation_result` | Một rule×scope×input snapshots×rule version×as-of. | DQ control plane. | Bằng chứng chấm chất lượng và publication gate. |

**Order header** không phải **order line**: một đơn có ba dòng hàng thì ba rows ở line table không phải ba duplicate orders. **Payment capture** không phải **order**: một đơn có thể có nhiều captures/refunds ở hệ thống thật; bài giả lập áp một capture duy nhất cho mỗi order `PAID` để minh họa đối soát, rồi nêu cách mở rộng.

### 2.2. Khóa nguồn, khóa nghiệp vụ và khóa thay thế

| Loại khóa | Ví dụ | Nó chứng minh gì? |
|---|---|---|
| Physical receipt | `receipt_id=r-A02-retry` | Một lần nhận bản tin; retry có receipt ID mới. |
| Source order identity | `(tenant=A,source_order_uid=A02)` | Một đối tượng đơn ở nguồn. |
| Source revision | `(A,A05,revision=2)` | Phiên bản mới hơn của cùng đơn nguồn. |
| **Business key** | `(tenant=A,canonical_order_no=ORD-002)` | Định danh số đơn theo hợp đồng nghiệp vụ. |
| Order-line key | `(tenant,source_order_uid,line_uid)` | Một dòng của đơn, không phải order header. |
| Payment business key | `(provider,merchant_account,provider_payment_id)` | Một capture theo không gian định danh provider. |
| Source-independent entity key | `approved_global_order_id`, nếu có | Có thể liên kết cùng một thực thể ở nhiều hệ thống sau reconciliation. |
| Database surrogate | `order_row_id` tự tăng | Chỉ bảo vệ row identity trong DB, không chứng minh business uniqueness. |

Trong bài này, **business-key rule cho order header** là:

\[
K_{\mathrm{order}}
=\left(\mathrm{tenant\_id},
\mathrm{canonical\_order\_no}\right).
\]

Điều kiện: `order_no` chỉ unique **trong mỗi tenant**, có dạng `ORD-[0-9]{3}`, và **không được thay khi amount/status/customer thay đổi**. Source `source_order_uid` cũng bất biến trong tenant; một revision mới giữ cùng UID và cùng business key.

Hai current rows có **hai source order UIDs khác nhau** nhưng cùng `K_order` là **business-key collision**. Chúng cần được điều tra; không được tự suy rằng cả hai là cùng một entity thật và xóa bản ghi bất kỳ.

### 2.3. Không đưa trường biến động vào business key

Giả sử `A05` có amount80 ở revision1 và amount90 ở revision2, nhưng order number giữ `ORD-005`. Nếu dùng `(tenant,order_no,amount)`:

- Revision hợp lệ có thể trông như một thực thể mới.
- Hai independent orders cùng `order_no` nhưng amounts khác nhau sẽ lọt qua rule uniqueness.
- Một correction business value làm thay đổi khóa ở downstream joins.

**Amount, status, customer_name, shipping_address và ingestion time** không phải thành phần identity trong hợp đồng này. Nếu domain khác có immutable composite key phức tạp, hãy có văn bản business authority và version hoá key policy trước khi triển khai.

### 2.4. Phạm vi tenant và cross-source mapping

`A/ORD-001` và `B/ORD-001` là hai khóa **khác nhau** theo hợp đồng. Nếu một phép SQL chỉ `GROUP BY order_no`, nó sẽ báo trùng giả. Nếu công ty sau này tích hợp ERP+CRM, việc thêm hay bỏ `source_system` cũng không được tùy tiện: hai nguồn có thể là mirrors của cùng đơn hoặc hai namespaces riêng.

Nếu cần cross-source uniqueness, tạo mapping:

```text
(source_system,source_entity_id)
      → approved_global_order_id
authority,confidence/evidence,valid_from,version
```

Không ép hai source IDs thành một chỉ vì strings giống nhau. Một fuzzy match cần review threshold/provenance; nó không tự trở thành deterministic business key.

### 2.5. Quy tắc chuẩn hóa order number

Để tránh tranh cãi giữa Java/SQL, bài này dùng **policy giả lập KEY_V1**:

```text
Input       Canonical   Validation
"ORD-002"   ORD-002     VALID
" ord-002 " ORD-002     VALID after strip + uppercase ROOT
"ORD 002"   —           INVALID_FORMAT
""          —           INVALID_BLANK
NULL        —           INVALID_MISSING
```

Yêu cầu `ORD-[0-9]{3}` là **format rule**, không phải định nghĩa business identity tổng quát. NFKC, Unicode whitespace, locale-specific casefold và việc bỏ dấu gạch nối có thể làm gộp hai mã khác nhau; nếu mở rộng beyond ASCII cần một normalization contract và golden Unicode tests chung cho SQL/Java.

### 2.6. Quy tắc cho payment và join về order

Một payment capture được định danh bằng:

\[
K_{\mathrm{payment}}
=\left(\mathrm{provider},
\mathrm{merchant\_account},
\mathrm{provider\_payment\_id}\right).
\]

`provider_payment_id` không nhất thiết unique toàn bộ providers/merchants. Payment tham chiếu order qua:

```text
(tenant_id,source_order_uid)
```

**Không join payment chỉ bằng `order_no` khi source order number đang trùng.** Nếu `A02` và `A04` đều có `ORD-002`, join bằng business key sẽ nhân hoặc phân bổ nhầm captures. Payment cần một stable source-order link đã được bên source xác minh.

Trong dữ liệu thật có partial captures, multi-currency, refunds và chargebacks, đối soát phải theo **net authorized/captured/refunded state** và cutoff. Bài cố ý đơn giản hóa thành **một capture đầy đủ cho mỗi đơn PAID**, cùng currency VND, không refunds; không được áp phép so `paid_order_amount=single_payment_amount` ngoài phạm vi giả định đó.

## 3. Xác định dữ liệu trọng yếu: CDE register

### 3.1. CDE là gì và vì sao không chọn mọi cột?

**Critical Data Element** là trường/nhóm trường có ảnh hưởng đủ lớn tới vận hành, tài chính, tuân thủ, quyền riêng tư hoặc quyết định quan trọng để cần owner, mức kiểm soát và bằng chứng chuyên biệt. Việc một trường **bắt buộc theo schema** không tự làm nó trở thành CDE; ngược lại, một trường không bắt buộc ở mọi luồng vẫn có thể rất trọng yếu trong quy trình thanh toán.

Ví dụ:

- `customer_id` thiếu có thể khiến đơn không liên hệ đúng người hoặc tham chiếu sai khách hàng.
- `order_amount` sai có thể làm sai số tiền phải thu, báo cáo doanh thu, đối soát và xử lý hoàn tiền.
- `source_order_uid` trùng hoặc bị sửa làm phân rã lineage và có thể nhân đơn trong nhiều systems.
- `event_ts` sai khiến freshness và phân kỳ báo cáo không đáng tin.
- `ui_card_color` hoặc một nhãn hiển thị tùy chọn thường **không** cùng mức ảnh hưởng như các trường trên.

### 3.2. Phương pháp chọn CDE theo tác động

Tổ chức một workshop có **product owner, source owner, data steward, BI/finance, operations, security và DQ engineer**. Với từng candidate field:

1. Ghi **business decision hoặc transaction** phụ thuộc vào field.
2. Ghi **hậu quả** nếu NULL, sai, cũ, duplicate hoặc lệch giữa các hệ thống.
3. Xác định **nguồn có thẩm quyền**, downstream consumers và nghĩa business.
4. Ghi **mẫu số kiểm tra** ở grain nào; ví dụ customer ID ở header, payment amount ở capture.
5. Chấm **mức độ tác động, phạm vi tiếp xúc và khả năng xảy ra lỗi** theo thang nội bộ.
6. Xem xét regulatory/privacy/security controls nếu applicable, không suy đoán luật chỉ từ tên cột.
7. Ưu tiên thử nghiệm trước, xác nhận owner và mức chặn release.

Một công thức **ưu tiên minh họa**, không phải chuẩn công nghiệp bắt buộc:

\[
\mathrm{PriorityScore}=I\times E\times L,
\]

trong đó `I` là impact (1–5), `E` là phạm vi consumers bị ảnh hưởng (1–5), `L` là xác suất phát sinh lỗi dự kiến (1–5). Kết quả **chỉ xếp thứ tự nghiên cứu và phân bổ nguồn lực**, không thay DQ quality score hoặc ngưỡng release.

### 3.3. Bảng CDE ứng viên và score minh họa

| Trường / tổ hợp | Business impact khi sai | I | E | L | Score | Ưu tiên |
|---|---|---:|---:|---:|---:|---|
| `(tenant_id,source_order_uid)` | Không liên kết đúng các revisions/payments. | 5 | 5 | 3 | **75** | P0 |
| `(tenant_id,order_no)` | Trùng số đơn, giao nhầm, sai đếm orders. | 5 | 5 | 3 | **75** | P0 |
| `(tenant_id,customer_id)` | Thiếu/sai người mua, sai khách hàng. | 5 | 4 | 3 | **60** | P0 |
| `payment→source_order_uid` | Ghi tiền sang sai đơn, đối soát sai. | 5 | 5 | 3 | **75** | P0 |
| `order_amount,currency` | Sai doanh thu/đối soát/thu tiền. | 5 | 5 | 2 | **50** | P0 |
| `captured_amount,currency` | Số tiền thực thu sai/khác order. | 5 | 5 | 2 | **50** | P0 |
| `order_status` | Giao nhầm, đối soát sai các PAID orders. | 4 | 4 | 3 | **48** | P1 |
| `event_ts` | Sai kỳ báo cáo/freshness. | 4 | 4 | 3 | **48** | P1 |
| `source_revision/source_commit` | Chọn phiên bản cũ, CDC replay sai. | 5 | 4 | 2 | **40** | P1 |
| `optional_display_label` | Hiển thị không tối ưu, ít tác động tài chính. | 1 | 2 | 2 | **4** | P3 |

Các điểm số này là **giả định workshop để luyện phương pháp**; khi doanh nghiệp có số liệu incidents, cost of failure, quy định hiện hành và số lượng consumers thật, phải hiệu chỉnh. Đừng áp mặc định P0/P1 cho tất cả sản phẩm trong mọi tổ chức.

### 3.4. Gắn CDE với quy tắc cụ thể

| CDE | Dimension(s) cần kiểm | Ví dụ quy tắc | Owner quyết định | Evidence |
|---|---|---|---|---|
| Source order UID | Completeness, uniqueness, consistency | Expected IDs đều xuất hiện; UID/version stable. | Order producer | Manifest, source UID, CDC LSN. |
| Business order number | Validity, uniqueness | Regex, canonical key, zero duplicate groups trong tenant. | Order domain owner | Member IDs của collision groups. |
| Customer ID | Completeness, validity, accuracy/reference | NOT NULL và tồn tại trong tenant customer master. | Customer/order steward | A03, B03, reference snapshot. |
| Amount, currency | Validity, accuracy/consistency | Amount >0; currency có domain; đối soát PAID capture. | Finance/payments | A06, B03, amount diff. |
| Status | Validity, consistency | Trạng thái theo transition contract; PAID có capture thích hợp. | Order operations | Order state và payment links. |
| Event time | Timeliness, validity | Không future-skew bất hợp lý; latest valid event age≤SLA. | Source SRE/ingest | Last event time by tenant. |
| Payment ID | Uniqueness, validity | Unique theo provider+merchant scope, exact retry dedupe. | Payments owner | Payment UID/digest. |
| Source manifest | Completeness, timeliness | Final expected IDs/counts đúng cutoff; đầy đủ partitions. | Producer control plane | Manifest ID, signed/final state. |

**Định nghĩa “accuracy” đòi nguồn đối chiếu có thẩm quyền**. Không thể kết luận amount “đúng thực tế” chỉ vì nó lớn hơn0; `amount>0` chỉ là validity rule. Khi payment capture đã được xác minh và hợp đồng thanh toán phù hợp, reconciliation giúp kiểm **consistency và hỗ trợ đánh giá accuracy** nhưng vẫn cần xử lý fees, refunds, thời điểm và authority nếu mở rộng thực tế.

### 3.5. Quyền riêng tư, dữ liệu nhạy cảm và phân quyền

`customer_id`, thông tin thanh toán và identifiers có thể liên kết đến cá nhân. CDE register cần:

- **Classification** do privacy/security owner xác định; không tự cho mọi khóa băm là không nhạy cảm.
- Quyền truy cập theo tenant, service principal và mục đích sử dụng.
- Evidence refs giới hạn quyền thay vì log raw PII và payment payload vào tất cả dashboard.
- Retention, encryption và deletion/erasure workflow phù hợp hệ thống áp dụng.
- Audit ai sửa rule, approve exception hay quyết định merge duplicate.

Một tài liệu học có thể dùng customer IDs giả như `C01/C99` để minh họa, nhưng production nên dùng masked/opaque IDs và đối soát trong vùng bảo mật.

## 4. Golden fixture: dữ liệu tổng hợp để chấm chính xác

### 4.1. Scope, cửa sổ và snapshot

```text
dataset                     = ShopBridge synthetic order headers
tenants                     = A, B
business window             = [2026-12-09T09:00:00Z,10:00:00Z)
evaluation as_of            = 2026-12-09T10:15:00Z
manifest                    = MAN-S1, FINAL
order snapshot              = ORD-S1, FINAL
payment snapshot            = PAY-S1, FINAL
customer reference snapshot = REF-S1, FINAL
expected logical order IDs  = A01..A06 + B01..B06 (12)
canonical observed orders   = A01..A06 + B01..B05 (11)
missing expected ID         = B06
raw order receipts          = 14
source event/version tuples = 12
superseded revision         = A05/v1
verified exact retries      = 2
payment capture logical IDs = 5
payment physical receipts   = 6 (one verified retry)
currency                    = VND, synthetic integer units
```

Manifest `MAN-S1` được **giả định xác minh độc lập** từ producer, xác nhận phải có12 source order UIDs trong scope. Nếu manifest thật chưa sẵn, không được tự tạo12 từ bảng observed rồi tuyên source PASS; dùng `UNKNOWN_EXPECTED/NOT_EVALUATED`.

As-of `10:15Z` chỉ giới hạn những receipts/snapshots được coi đã nhìn thấy. Nó **không** sửa được một row đến sau để khiến kết quả lịch sử “vốn đã có trước đó”. Trong production cần commit visibility/source snapshot ID, không chỉ kiểm payload `ingested_at<=as_of` khi backfill có thể viết timestamp quá khứ.

### 4.2. Các order header hiện hành

| Tenant | Source order UID | Order no | Customer | Amount VND giả | Status | Event time UTC | DQ observation |
|---|---|---|---|---:|---|---|---|
| A | A01 | ORD-001 | C01 | 100 | PAID | 09:05 | Hợp lệ theo các rules đơn lẻ. |
| A | A02 | ORD-002 | C02 | 200 | PAID | 09:10 | Cùng business key với A04. |
| A | A03 | ORD-003 | **NULL** | 300 | NEW | 09:15 | **Required customer missing**. |
| A | A04 | ORD-002 | C04 | 250 | PAID | 09:20 | **Business-key duplicate A/ORD-002**. |
| A | A05/v2 | ORD-005 | C05 | 90 | NEW | 09:25 | v2 thay v1 amount80, cùng key. |
| A | A06 | ORD-006 | C06 | **−10** | NEW | 09:55 | **Amount invalid (≤0)**; latest A. |
| B | B01 | ORD-001 | C01 | 150 | PAID | 09:07 | Khác tenant, không trùng A/ORD-001. |
| B | B02 | ORD-002 | C02 | 220 | NEW | 09:12 | Hợp lệ theo rules đơn lẻ. |
| B | B03 | ORD-003 | **C99** | 330 | PAID | 09:18 | **Customer reference missing**. |
| B | B04 | ORD-004 | C04 | 400 | NEW | 09:30 | Hợp lệ theo rules đơn lẻ. |
| B | B05 | ORD-005 | C05 | 500 | NEW | 09:35 | Latest B, **stale** lúc10:15. |
| B | **B06** | — | — | — | — | — | **Expected nhưng chưa nhận**. |

Lưu ý: bảng này là **current logical view**: A05 được trình bày dưới revision2; raw receipts còn có A05/v1. Đừng coi A05/v1 và v2 là hai đơn. B06 **không có payload** trong source snapshot: không được tự phán rằng customer, amount hay status của nó sai; điều đã biết là **thiếu source order UID được kỳ vọng**.

### 4.3. Chi tiết 14 raw order receipts

| Receipt | Logical order / version | Amount | Loại |
|---|---|---:|---|
| r01 | A01/v1 | 100 | Original. |
| r02 | A02/v1 | 200 | Original. |
| r03 | A03/v1 | 300 | Original. |
| r04 | A04/v1 | 250 | Original, business collision với A02. |
| r05 | A05/v1 | 80 | Historical source revision. |
| r06 | A05/v2 | 90 | New authoritative revision, cùng key. |
| r07 | A06/v1 | −10 | Original, amount invalid. |
| r08 | B01/v1 | 150 | Original. |
| r09 | B02/v1 | 220 | Original. |
| r10 | B03/v1 | 330 | Original. |
| r11 | B04/v1 | 400 | Original. |
| r12 | B05/v1 | 500 | Original. |
| r13 | A02/v1 | 200 | Verified exact retry của r02. |
| r14 | B03/v1 | 330 | Verified exact retry của r10. |

Như vậy **14 physical receipts →12 event/version tuples** sau khi gộp hai exact retries → **11 authoritative current logical orders** sau khi supersede A05/v1. Không lấy `14/12` làm source presence coverage.

Conservation:

\[
14=12+2,\qquad12=11+1,\qquad12=11+1.
\]

Ba phương trình tương ứng **raw vs versions**, **versions vs current**, và **expected source IDs vs observed current+missing**. Cả hai phép có vế phải `11+1` không có nghĩa “revision cũ là source order bị thiếu”: một bên là lịch sử version, bên kia là B06 chưa đến.

### 4.4. Customer reference snapshot

Trong `REF-S1`, với mỗi tenant đều tồn tại **C01,C02,C03,C04,C05,C06**. `C99` **không tồn tại** ở tenant B. Reference được giả định **FINAL** và đúng business-effective time; nếu reference không final, không được gắn `INVALID_CUSTOMER_REFERENCE` cho B03.

```text
Tenant A reference keys: C01 C02 C03 C04 C05 C06
Tenant B reference keys: C01 C02 C03 C04 C05 C06

A03 customer=NULL          → FAIL required customer.
B03 customer=C99           → FAIL referential integrity.
All other non-null customers → MATCH under tenant scope.
```

Tại đây `A03` không thuộc denominator của **reference match rate among non-null customer IDs**; nó thuộc denominator của **required customer completeness**. Nếu muốn metric “có khách hàng hợp lệ và tham chiếu tồn tại” trên mọi current orders, phải định nghĩa một **composite metric mới** có mẫu số11 và union of invalid IDs, không nhập nhằng các rate cũ.

### 4.5. Payment capture snapshot

Giả định ở trạng thái hiện hành có **5 đơn PAID**, mỗi đơn đúng một capture, không partial capture/refund/fees, cùng VND.

| Payment UID | Tenant | Source order UID | Provider payment ID | Captured amount | Order amount | So sánh |
|---|---|---|---|---:|---:|---|
| P-A01 | A | A01 | G-A101 | 100 | 100 | MATCH. |
| P-A02 | A | A02 | G-A102 | 200 | 200 | MATCH. |
| P-A04 | A | A04 | G-A104 | 250 | 250 | MATCH (dù business order no trùng). |
| P-B01 | B | B01 | G-B101 | 150 | 150 | MATCH. |
| P-B03 | B | B03 | G-B103 | **320** | **330** | **MISMATCH +10**. |

Payment raw có **6 physical receipts** vì `P-B03` được giao lại nguyên vẹn một lần. Sau canonicalization vẫn có **5 logical captures**. Không cộng repeat320 vào doanh thu thực thu. Payment join qua **(tenant,source_order_uid)**, không qua order number.

\[
\begin{aligned}
\mathrm{PaidOrderAmount}&=100+200+250+150+330=\boxed{1030},\\
\mathrm{CapturedAmount}&=100+200+250+150+320=\boxed{1020},\\
\mathrm{Difference}&=1030-1020=\boxed{10}.
\end{aligned}
\]

Order amount ở toàn bộ **11 current orders** (bao gồm NEW và negative A06) là:

\[
\begin{aligned}
\mathrm{CurrentA}&=100+200+300+250+90-10=930,\\
\mathrm{CurrentB}&=150+220+330+400+500=1600,\\
\mathrm{CurrentAll}&=\boxed{2530}.
\end{aligned}
\]

Raw order receipts có A05/v1 amount80, thêm A05/v2 amount90, retry A02 amount200 và retry B03 amount330:

\[
\mathrm{RawOrderAmount}
=2530+80+200+330=\boxed{3140}.
\]

**Không lấy `3140−2530=610` làm amount duplication của business orders**: 610 gồm historical revision80 và two transport retries530, không gồm câu chuyện A02/A04 business collision. Mỗi loại cần metric và cách xử lý riêng.

### 4.6. Các kiểm tra tay trước khi viết SQL

| Nội dung | Kết quả xác minh |
|---|---|
| Expected source order UIDs | **12** =6 A +6 B. |
| Current observed order UIDs | **11** =6 A +5 B. |
| Missing expected | **B06** (1). |
| Raw order receipts | **14**; verified retries2, superseded revisions1. |
| Source presence coverage | **11/12≈91,67%**. |
| Customer required | **10/11≈90,91%**, A03 NULL. |
| Positive amount | **10/11≈90,91%**, A06=−10. |
| Customer reference among non-NULL | **9/10=90%**, B03/C99 unmatched. |
| Scoped business key distinct count | **10 distinct** trên11 current orders. |
| Duplicate groups / affected / extra | **1 / 2 / 1** = A/ORD-002 → A02,A04. |
| PAID capture presence | **5/5=100%**, nhưng match amount chỉ **4/5=80%**. |
| Paid order amount vs captured | **1030 vs1020**, delta **10**. |
| Event freshness A | Last09:55, as-of10:15 → **20 phút**, PASS nếu limit30. |
| Event freshness B | Last09:35, as-of10:15 → **40 phút**, FAIL nếu limit30. |

Đây là **golden oracle độc lập** với code bên dưới. Khi implementation trả khác, phải điều tra source/logic, không sửa các số vàng tùy tiện để test “xanh”.

## 5. Đặt mục tiêu chất lượng từ CDE và quyết định nghiệp vụ

### 5.1. Phân biệt mục tiêu, phép đo và ngưỡng phát hành

Mỗi quality requirement nên trả lời bảy câu:

1. **Ai cần dữ liệu và để quyết định gì?** Ví dụ kế toán cần đối soát captured amount của đơn `PAID`.
2. **Đơn vị quan sát (grain) là gì?** Header, current source order, capture hay batch/window?
3. **Phạm vi thời gian và cutoff?** `[09:00,10:00)`, `as_of=10:15Z`, manifest đã final?
4. **Mẫu số/numerator là gì?** Record, expected ID, key group, captured payment hay elapsed minutes?
5. **Nguồn truth có được xác minh không?** Customer reference `REF-S1` và payments `PAY-S1` final?
6. **Mục tiêu và severity là gì?** `>=99.9%`, `0 duplicate groups`, `<=30m`; P0/P1/WARN.
7. **Nếu không đạt hoặc chưa thể đánh giá thì làm gì?** HOLD, quarantine, alert, risk exception, retry hay reference readiness.

Nên tách:

- **SLI/metric:** số đo thực tế (ví dụ `11/12≈91,67%`).
- **Objective/target:** mục tiêu chất lượng đã được doanh nghiệp phê duyệt (ví dụ `>=99,5%`).
- **Release gate:** quy tắc quyết định phát hành nếu P0 không đạt.
- **SLO monitoring period:** tần suất/thời gian đánh giá, thường dài hơn một snapshot.
- **Exception policy:** ai có quyền chấp nhận rủi ro trong một scope, bao lâu và với consumer nào.

Ví dụ `>=99,5%` trên **12 expected orders** đồng nghĩa thực tế phải có **12/12** nếu chỉ chấp nhận các kết quả nguyên; một missing record tạo91,67%. Không hạ ngưỡng vì population nhỏ mà không có quyết định domain owner. Có thể dùng **guardrail tuyệt đối** (zero missing for settlement) bên cạnh tỷ lệ tương đối.

### 5.2. Đề xuất rule catalog cho bài

Các ngưỡng dưới đây là **ngưỡng minh họa được giả định chấp thuận trong case**, không tự đại diện chính sách doanh nghiệp:

| Rule | Dimension / CDE | Population và phép đo | Target | Golden | Kết luận |
|---|---|---|---|---|---|
| **R01 SOURCE_PRESENCE** | Completeness / source UID | Canonical expected IDs observed / expected manifest IDs. | **≥99,5%**, P0 | **11/12=91,67%** | FAIL, B06 missing. |
| **R02 CUSTOMER_REQUIRED** | Completeness / customer ID | Observed current headers có customer ID / observed current headers; công bố coverage của expected riêng. | **≥99,9%**, P0 | **10/11=90,91%** | FAIL, A03 NULL. |
| **R03 AMOUNT_POSITIVE** | Validity / amount | Current observed headers có amount>0 / current observed headers. | **≥99,9%**, P0 | **10/11=90,91%** | FAIL, A06=−10. |
| **R04 CUSTOMER_REFERENCE** | Consistency/reference / customer ID | Non-null IDs match tenant customer master / all non-null IDs; reference final. | **≥99,5%**, P0 | **9/10=90%** | FAIL, B03/C99. |
| **R05 ORDER_KEY_UNIQUE** | Uniqueness / (tenant,order_no) | Duplicate key group count =0; report extra/affected separately. | **0 groups**, P0 | **1 group** | FAIL, A02/A04. |
| **R06 PAID_CAPTURE_PRESENT** | Completeness / paid-order payments | PAID source order UIDs with canonical capture / PAID source order UIDs. | **100%**, P0 | **5/5=100%** | PASS on observed paid scope. |
| **R07 PAID_AMOUNT_MATCH** | Consistency/accuracy support / paid amount | PAID source order UIDs with captured amount=order amount / PAID source order UIDs. | **100%**, P0 | **4/5=80%** | FAIL, B03 delta10. |
| **R08 EVENT_FRESHNESS** | Timeliness / event time | `as_of−MAX(valid event_ts)` by tenant. | **≤30m**, P1 | A**20m** / B**40m** | A PASS, B FAIL. |
| **R09 IDENTITY_INTEGRITY** | Validity/consistency / event UID, revision | Same event/version payload conflict=0; authorized current revision and key invariant valid. | **0 conflicts**, P0 | **0** | PASS on verified input. |
| **R10 PAYMENT_ID_UNIQUE** | Uniqueness / provider payment key | Distinct payment business keys per canonical capture, retries excluded. | **0 duplicate groups**, P0 | **0** | PASS for `PAY-S1`. |

**Hai điểm về R06 và R07:** chúng tính trên **5 observed PAID orders** trong snapshot đã xác minh, nên R06 có thể PASS **ở phạm vi observed PAID**. Nhưng vì source manifest còn thiếu B06, toàn bộ run **không được** quảng bá “tất cả đơn PAID trên nguồn đều đã thu đủ tiền”: trạng thái của B06 chưa biết. Nếu gate yêu cầu **full source completeness** trước khi công bố R06 cho toàn population, ghi `PASS_OBSERVED_SUBSET/NOT_FULLY_PROVEN` và HOLD global release. R07 đã có B03 vi phạm nên FAIL được chứng minh ngay.

### 5.3. Chỉ số gốc và phép tính đúng

\[
\begin{aligned}
\mathrm{SourceCoverage}
&=\frac{\#\mathrm{expected\ source\ IDs\ present}}
{\#\mathrm{expected\ source\ IDs}}
=11/12;\\
\mathrm{CustomerRequiredCoverage}
&=\frac{\#\mathrm{current\ observed\ with\ customer}}
{\#\mathrm{current\ observed}}
=10/11;\\
\mathrm{PositiveAmountRate}
&=\frac{\#\mathrm{current\ observed\ with\ amount>0}}
{\#\mathrm{current\ observed}}
=10/11;\\
\mathrm{ReferenceMatchRate}
&=\frac{\#\mathrm{nonNULL\ customers\ matched}}
{\#\mathrm{nonNULL\ customers}}
=9/10;\\
\mathrm{PaidAmountMatchRate}
&=\frac{\#\mathrm{observed\ PAID\ with\ equal\ capture}}
{\#\mathrm{observed\ PAID}}
=4/5.
\end{aligned}
\]

**Đừng thay `R02=10/11` thành `10/12` mà không đổi tên metric.** `10/12` có thể là số current observed records đã có customer chia cho expected source IDs; nó gộp **source absence** và **field completeness**, phù hợp với một composite coverage metric nhưng **khác** phép đo “customer-required trong những records đã nhận”. Nếu dùng cả hai, ghi rõ purpose.

### 5.4. Một vi phạm có thể thuộc nhiều chiều chất lượng

- `A03.customer_id=NULL`: vi phạm **completeness** của CDE customer; không có đủ thông tin để chấm referential match của A03.
- `B03.customer_id=C99`: field **có giá trị** nên PASS required-field, nhưng FAIL **referential integrity** khi `REF-S1` final; có thể còn vấn đề accuracy cần điều tra nguồn.
- `A06.amount=-10`: vi phạm **validity** (`amount>0`); chưa có bằng chứng nó là số tiền thực phải thu chính xác hay không.
- `A02/A04.order_no=ORD-002`: vi phạm **uniqueness** ở order-header grain; cả hai current source UIDs cần được giữ làm evidence.
- `B03.order amount330, capture320`: vi phạm **consistency/reconciliation**, không nên khẳng định source order hoặc gateway nào đúng nếu chưa kiểm authority.
- `B05.event_ts=09:35` và as-of10:15: **freshness FAIL** theo event-time source liveness SLA30m; không tự suy tất cả đơn trong tenant B đều lỗi.
- `B06 missing`: **source presence incomplete**; không tự gán order amount/customer/status của B06 là sai khi payload chưa đến.

Một data product có thể PASS R10 payment ID uniqueness nhưng FAIL R07 payment amount reconciliation. **Các chiều không thay thế nhau.**

### 5.5. “Accuracy” không chứng minh bằng regex hoặc tỷ lệ tự suy

Trong case, số tiền của B03 ở order là330 còn capture320. Chúng **không nhất quán**. Tuy nhiên câu hỏi **bên nào chính xác** cần:

1. Payment gateway settlement/source commit record có thẩm quyền.
2. Order pricing/discount/refund/business state tại thời điểm capture.
3. Currency, fees, tax, rounding và số lần capture theo contract.
4. Revision và effective time của mỗi bên.

Nếu chỉ biết hai nguồn lệch10, kết luận an toàn là `RECONCILIATION_MISMATCH`, không tự sửa order330→320 hoặc payment320→330. Accuracy rule phải có **authoritative reference** và phương pháp so được phê duyệt.

### 5.6. Priority, severity và mức xử lý

Một policy thực hành:

| Severity | Điều kiện ví dụ | Hành động |
|---|---|---|
| **P0/CRITICAL** | Source expected IDs missing; business key collision; tiền âm; customer required missing; capture mismatch ở hệ thống settlement. | HOLD critical release; quarantine/triage; liên hệ owner; replay sau correction. |
| **P1/HIGH** | Source freshness vượt30m nhưng các downstream windows còn có cơ chế trì hoãn. | Alert on-call, triage producer/ingest, HOLD khi SLA release bắt buộc. |
| **P2/WARN** | Optional display attribute thiếu, không ảnh hưởng quyết định cốt lõi. | Alert hoặc tạo improvement backlog; không tự quarantine toàn sản phẩm. |
| **UNKNOWN/NOT_EVALUATED** | Reference chưa final, evaluator timeout, source manifest unavailable. | HOLD theo dependency policy; không gán DATA_FAIL giả. |

Mục tiêu P0 trên một **observed subset** có thể cho kết luận FAIL khi đã có witness, nhưng **PASS toàn scope cần source manifest đầy đủ** và evaluator hoàn tất. Trong golden, R01–R05 và R07 đã có proven violations; global run do đó **HOLD**, ngay cả khi những rule khác PASS.

### 5.7. Định nghĩa tiêu chí đạt trước khi chạy

Một **acceptance contract** để người học tự đối chiếu:

```yaml
context:
  business_window_start_utc: "2026-12-09T09:00:00Z"
  business_window_end_exclusive_utc: "2026-12-09T10:00:00Z"
  evaluation_as_of_utc: "2026-12-09T10:15:00Z"
  tenant_scope: ["A", "B"]
  order_snapshot: "ORD-S1"
  payment_snapshot: "PAY-S1"
  customer_reference_snapshot: "REF-S1"
  source_manifest: "MAN-S1"
  all_snapshots_final: true
  normalization_rule: "KEY_V1"
rules:
  source_presence_min_ratio: 0.995
  required_customer_min_ratio_on_observed: 0.999
  positive_amount_min_ratio_on_observed: 0.999
  customer_reference_min_ratio_on_nonnull: 0.995
  duplicate_scoped_order_key_groups_max: 0
  paid_capture_presence_min_ratio_on_observed_paid: 1.0
  paid_capture_amount_match_min_ratio_on_observed_paid: 1.0
  visible_event_freshness_max_minutes: 30
  source_event_payload_conflicts_max: 0
  payment_key_duplicate_groups_max: 0
publication:
  required_critical_rules: "all"
  failed_or_unverified_critical_result: "HOLD"
  exception_requires_signed_scope_and_expiry: true
```

Đây là **YAML minh họa nội dung**, không phải tệp cấu hình được tạo trong workspace hay cấu hình production. Cần rule registry/version và permission control riêng để thay đổi thresholds.

### 5.8. Khi sample nhỏ, rate dễ bị hiểu nhầm

`R02=10/11=90,91%` trên 11 orders không nói chất lượng chung cả quý. Một bản ghi sai làm tỷ lệ tụt9,09 điểm phần trăm. Đối với real data có hàng triệu bản ghi, hãy:

- Theo dõi **absolute counts và rates**.
- Tách tenant/source/business criticality, tránh average che tenant nhỏ.
- Theo dõi nhiều windows và confidence của denominator nếu sampling.
- Với P0 uniqueness hoặc payment mismatch có thể đặt **zero-tolerance** dù rate nhỏ.
- Nếu dùng CI/sampling, công bố thiết kế lấy mẫu; không dùng “0 lỗi trong sample” như proof exact.

Trong bài, oracle exact trên **toàn observed fixture**, không có sai số lấy mẫu. Nhưng **expected source còn thiếu B06** khiến verdict PASS toàn nguồn vẫn không đủ căn cứ.

## 6. Gói bàn giao: data contract, owner và chu trình kiểm soát

### 6.1. Business-key contract có thể ký duyệt

| Field | Quy định |
|---|---|
| Entity | Order header. |
| Grain | Một current source order UID trong tenant tại authoritative source snapshot. |
| Source identity | `(tenant_id,source_order_uid)`. |
| Version identity | `(tenant_id,source_order_uid,source_revision)`. |
| Business key | `(tenant_id,canonical_order_no)`. |
| Immutable | `source_order_uid` và canonical order number không đổi qua revisions thông thường. |
| Normalization | `KEY_V1`: strip, uppercase ROOT, pattern `ORD-[0-9]{3}`. |
| Uniqueness scope | Một current order per tenant+canonical order number. |
| Corrections | Amount/status có thể sửa qua source revision; rekey cần authorized alias/history workflow. |
| Tombstone/reuse | Theo business lifecycle policy; không tự release key khi delete nếu contract chưa cho phép. |
| Evidence | Source commit/LSN, raw receipt IDs, payload digest, canonical UID/revision, source snapshot. |
| Owner | Order domain owner và source platform owner cùng phê duyệt. |

**Không cho `Map.put(businessKey,order)` ghi đè A02 khi gặp A04.** DQ detector phải giữ cả hai source identities để báo collision; còn business resolver cần source-of-truth evidence và approval mới có thể quyết định merge/reissue/cancel.

### 6.2. CDE register bản rút gọn

```text
cde_id,entity,field_or_composite_key,business_definition
data_type,nullable,allowed_values_or_format,unit
business_grain,uniqueness_scope,immutability_contract
source_of_truth,consumer_criticality,privacy_class
dimension,rule_id,target,severity,owner
source_snapshot_or_reference_dependency
evaluation_cadence,release_gate,exception_policy
```

Trong thực tế, mỗi CDE cần **mô tả business có thể kiểm thử**. “Đơn hàng hợp lệ” không phải rule đủ cụ thể; `amount>0 on canonical current order headers` có thể kiểm được, nhưng chỉ kiểm validity. “Khách hàng tồn tại” phải định nghĩa **tenant scope và reference as-of**.

### 6.3. RACI đơn giản

| Công việc | Accountable | Responsible | Consulted |
|---|---|---|---|
| Định nghĩa business order identity và reuse/rekey | Order domain owner | Order steward | API/CDC engineer, finance. |
| Reference customer finality | Customer domain owner | Customer master team | Security, order steward. |
| Amount capture reconciliation | Finance/payments owner | Payments engineering | Order owner, data platform. |
| Source manifest completeness | Producer/service owner | Producer+ingestion engineers | DQ engineer. |
| Rule SQL/Java và result evidence | DQ platform owner | DQ engineer | Domain owners, SRE. |
| Incident triage, HOLD/release exception | Data product owner | On-call/data operations | Finance/security/consumer owners. |

**“Ai viết SQL?” không đồng nghĩa “ai có quyền quyết định truth?”** Data engineers có thể triển khai rule, nhưng business owner cần ký định nghĩa khóa, CDE và tolerance. Một exception P0 về tiền phải có authority rõ, không quyết định tùy tiện trong code.

### 6.4. Lịch đánh giá và bằng chứng

Ví dụ mỗi cửa sổ một giờ:

```text
09:00–10:00  producer creates source orders
10:00       business window closes
10:10       expected manifest and reference/payment snapshots due
10:15       DQ evaluation fixed as_of
10:20       preliminary gate decision and incidents
10:30       business consumer publication deadline
afterwards  authorized late/backfill corrections → new evaluations
```

Các mốc 10:10/10:20/10:30 là **giả định thực hành**, không được suy từ fixture rằng hệ thống thật có schedule đó. Nếu manifest/ref chưa final tại10:15, quality rule liên quan phải `NOT_EVALUATED_DEPENDENCY` hoặc HOLD; không biến missing reference thành data-invalid.

### 6.5. Các artefact tối thiểu của một lần chấm

1. `evaluation_run_id` gắn exact source snapshot/manifests và rule version.
2. `expected_source_ids_ref` hoặc signed count+partition manifest.
3. `physical_receipts_n,canonical_version_rows_n,current_order_n` và identity exceptions.
4. `per-CDE rule result` với numerator/denominator, units và witness IDs.
5. `source_presence_coverage` và `rule_evaluation_coverage` tách riêng.
6. `business-key collision members`, không chỉ số group.
7. `payment reconciliation differences` theo source order UID và currency.
8. `freshness ages` theo tenant, source event time và deadline.
9. `publication_decision` cùng reason codes, owner và incident IDs.
10. `replay/correction audit` khi source hoặc rule thay đổi.

Đừng trộn `R01 FAIL` ở source snapshot cũ với `R07 PASS` ở payment snapshot mới rồi báo một run hoàn chỉnh; cross-source alignment và consistent as-of là điều kiện tiên quyết.

## 7. PostgreSQL thực hành: chuẩn hóa đơn và dựng báo cáo CDE

### 7.1. Nguyên tắc triển khai

Một truy vấn kiểm chất lượng nên dùng **đúng thứ tự logic**:

```text
independent manifest → expected source IDs
raw order receipts → verify same-event/version payload
→ collapse exact retries → select latest authoritative revision
→ verify immutable business key across revisions
→ current logical orders
→ validate CDEs and customer references
→ group by scoped business keys
→ compare expected/observed, compute metrics and witnesses
```

Nếu `SELECT COUNT(*) FROM raw_receipts` rồi so với `expected=12`, fixture cho **14 receipts** và có thể đánh lừa người kiểm. Nếu `SELECT DISTINCT tenant,order_no` trước khi tính, A02/A04 có thể bị xóa làm mất collision. SQL chỉ đúng khi **grain** được giữ từ đầu đến cuối.

### 7.2. Query SQL tự chứa cho order, customer và freshness

Truy vấn PostgreSQL sau dùng `VALUES` và CTE, không tạo bảng hay đọc dữ liệu thật. Nó mô phỏng source input dưới cùng `as_of`, customer master `REF-S1` final, một source revision và hai exact retries. Phần `identity_conflicts` và `key_revisions` là cổng kiểm kỹ thuật: **nếu có conflict, không phát hành các metric như đã đáng tin**, dù phép SQL aggregate vẫn trả rows.

```sql
WITH
params AS (
    SELECT
      TIMESTAMPTZ '2026-12-09 10:15:00+00' AS as_of,
      INTERVAL '30 minutes' AS freshness_sla
),
tenants(tenant_id,expected_n) AS (
    VALUES ('A'::text,6),('B'::text,6)
),
expected AS (
    SELECT
      t.tenant_id,
      t.tenant_id||LPAD(n::text,2,'0') AS source_order_uid
    FROM tenants AS t
    CROSS JOIN LATERAL
      generate_series(1,t.expected_n) AS g(n)
),
originals(
    tenant_id,source_order_uid,revision,
    order_no,customer_id,amount,currency,status,event_ts
) AS (
    VALUES
    ('A'::text,'A01'::text,1,'ORD-001'::text,
     'C01'::text,100::numeric,'VND'::text,'PAID'::text,
     TIMESTAMPTZ '2026-12-09 09:05:00+00'),
    ('A','A02',1,'ORD-002','C02',200,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:10:00+00'),
    ('A','A03',1,'ORD-003',NULL::text,300,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('A','A04',1,'ORD-002','C04',250,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('A','A05',1,'ORD-005','C05',80,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:25:00+00'),
    ('A','A06',1,'ORD-006','C06',-10,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:55:00+00'),
    ('B','B01',1,'ORD-001','C01',150,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:07:00+00'),
    ('B','B02',1,'ORD-002','C02',220,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:12:00+00'),
    ('B','B03',1,'ORD-003','C99',330,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:18:00+00'),
    ('B','B04',1,'ORD-004','C04',400,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:30:00+00'),
    ('B','B05',1,'ORD-005','C05',500,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:35:00+00')
),
versioned_source AS (
    SELECT * FROM originals
    UNION ALL
    SELECT
      tenant_id,source_order_uid,
      2 AS revision,order_no,customer_id,
      90::numeric AS amount,
      currency,status,event_ts
    FROM originals
    WHERE tenant_id='A'
      AND source_order_uid='A05'
),
original_receipts AS (
    SELECT
      'orig|'||source_order_uid||'/v'||revision
        AS receipt_id,
      versioned_source.*,
      event_ts+INTERVAL '2 minutes' AS ingested_at
    FROM versioned_source
),
raw_receipts AS (
    SELECT * FROM original_receipts
    UNION ALL
    SELECT
      'retry|'||source_order_uid||'/v'||revision,
      tenant_id,source_order_uid,revision,
      order_no,customer_id,amount,currency,status,event_ts,
      ingested_at+INTERVAL '1 minute'
    FROM original_receipts
    WHERE source_order_uid IN ('A02','B03')
),
visible AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profiles AS (
    SELECT
      tenant_id,source_order_uid,revision,
      COUNT(*) AS receipts_n,
      COUNT(DISTINCT ROW(
        order_no,customer_id,amount,currency,status,event_ts
      )) AS payload_variants
    FROM visible
    GROUP BY tenant_id,source_order_uid,revision
),
verified_version_rows AS (
    SELECT DISTINCT ON (
      r.tenant_id,r.source_order_uid,r.revision
    )
      r.*
    FROM visible AS r
    JOIN identity_profiles AS p
      ON p.tenant_id=r.tenant_id
     AND p.source_order_uid=r.source_order_uid
     AND p.revision=r.revision
    WHERE p.payload_variants=1
    ORDER BY
      r.tenant_id,r.source_order_uid,r.revision,
      r.ingested_at,r.receipt_id
),
key_revisions AS (
    SELECT
      tenant_id,source_order_uid,
      COUNT(DISTINCT UPPER(BTRIM(order_no)))
        AS distinct_keys_across_revisions
    FROM verified_version_rows
    GROUP BY tenant_id,source_order_uid
),
current_ranked AS (
    SELECT
      v.*,
      ROW_NUMBER() OVER (
        PARTITION BY tenant_id,source_order_uid
        ORDER BY revision DESC
      ) AS revision_rank
    FROM verified_version_rows AS v
),
current_orders AS (
    SELECT *
    FROM current_ranked
    WHERE revision_rank=1
),
customer_ref AS (
    SELECT
      t.tenant_id,
      'C'||LPAD(n::text,2,'0') AS customer_id
    FROM tenants AS t
    CROSS JOIN generate_series(1,6) AS g(n)
),
validated AS (
    SELECT
      o.*,
      UPPER(BTRIM(o.order_no)) AS canonical_order_no,
      c.customer_id IS NOT NULL AS customer_ref_matches
    FROM current_orders AS o
    LEFT JOIN customer_ref AS c
      ON c.tenant_id=o.tenant_id
     AND c.customer_id=o.customer_id
),
source_presence AS (
    SELECT
      e.tenant_id,e.source_order_uid,
      o.source_order_uid IS NOT NULL AS observed
    FROM expected AS e
    LEFT JOIN current_orders AS o
      ON o.tenant_id=e.tenant_id
     AND o.source_order_uid=e.source_order_uid
),
business_key_groups AS (
    SELECT
      tenant_id,canonical_order_no,
      COUNT(*)::bigint AS member_n,
      STRING_AGG(
        source_order_uid,','
        ORDER BY source_order_uid
      ) AS member_uids
    FROM validated
    GROUP BY tenant_id,canonical_order_no
),
metrics AS (
    SELECT
      (SELECT COUNT(*) FROM expected) AS expected_n,
      (SELECT COUNT(*) FROM current_orders) AS current_n,
      (SELECT COUNT(*) FROM source_presence
       WHERE NOT observed) AS missing_n,
      (SELECT STRING_AGG(
            source_order_uid,',' ORDER BY source_order_uid)
       FROM source_presence WHERE NOT observed)
        AS missing_ids,
      (SELECT COUNT(*) FROM visible) AS physical_receipts_n,
      (SELECT COUNT(*) FROM verified_version_rows)
        AS version_rows_n,
      (SELECT COUNT(*) FROM identity_profiles
       WHERE payload_variants>1) AS identity_conflicts_n,
      (SELECT COUNT(*) FROM key_revisions
       WHERE distinct_keys_across_revisions>1)
        AS key_mutation_conflicts_n,
      (SELECT COUNT(*) FROM validated
       WHERE customer_id IS NOT NULL)
        AS customer_required_valid_n,
      (SELECT COUNT(*) FROM validated
       WHERE amount>0) AS positive_amount_n,
      (SELECT COUNT(*) FROM validated
       WHERE customer_id IS NOT NULL
         AND customer_ref_matches)
        AS customer_ref_match_n,
      (SELECT COUNT(*) FROM business_key_groups)
        AS distinct_business_key_n,
      (SELECT COUNT(*) FROM business_key_groups
       WHERE member_n>1) AS duplicate_key_groups_n,
      (SELECT COALESCE(SUM(member_n-1),0)
       FROM business_key_groups
       WHERE member_n>1) AS extra_occurrences_n,
      (SELECT COALESCE(SUM(member_n),0)
       FROM business_key_groups
       WHERE member_n>1) AS affected_current_n,
      (SELECT SUM(amount) FROM visible) AS raw_amount_sum,
      (SELECT SUM(amount) FROM current_orders)
        AS current_amount_sum,
      (SELECT COUNT(*) FROM current_orders
       WHERE status='PAID') AS paid_order_n,
      (SELECT SUM(amount) FROM current_orders
       WHERE status='PAID') AS paid_order_amount_sum,
      (SELECT EXTRACT(EPOCH FROM (
         p.as_of-(SELECT MAX(event_ts)
                  FROM current_orders WHERE tenant_id='A')
       ))/60 FROM params AS p) AS freshness_age_a_minutes,
      (SELECT EXTRACT(EPOCH FROM (
         p.as_of-(SELECT MAX(event_ts)
                  FROM current_orders WHERE tenant_id='B')
       ))/60 FROM params AS p) AS freshness_age_b_minutes
)
SELECT *,
    physical_receipts_n-version_rows_n
      AS verified_retry_surplus_if_no_conflicts,
    version_rows_n-current_n AS superseded_revisions_n,
    ROUND(
      current_n::numeric/
      NULLIF(expected_n::numeric,0),4
    ) AS source_presence_ratio,
    ROUND(
      customer_required_valid_n::numeric/
      NULLIF(current_n::numeric,0),4
    ) AS customer_required_ratio,
    ROUND(
      positive_amount_n::numeric/
      NULLIF(current_n::numeric,0),4
    ) AS positive_amount_ratio
FROM metrics;
```

### 7.3. Kết quả mong đợi của SQL order query

| Field | Expected | Ý nghĩa |
|---|---:|---|
| `expected_n` | **12** | A01–A06, B01–B06. |
| `current_n` | **11** | A6+B5. |
| `missing_n` | **1** | `missing_ids=B06`. |
| `physical_receipts_n` | **14** | Bao gồm retries và revision cũ. |
| `version_rows_n` | **12** | 11 originals + A05/v2. |
| `identity_conflicts_n` | **0** | Verified same-version payload. |
| `key_mutation_conflicts_n` | **0** | A05/v1,v2 vẫn `ORD-005`. |
| `customer_required_valid_n` | **10** | A03 NULL. |
| `positive_amount_n` | **10** | A06 −10. |
| `customer_ref_match_n` | **9** | Denominator10 non-null customers. |
| `distinct_business_key_n` | **10** | 11 events có một duplicate-key extra. |
| `duplicate_key_groups_n` | **1** | A/ORD-002. |
| `extra_occurrences_n` | **1** | Một occurrence vượt một key. |
| `affected_current_n` | **2** | A02,A04. |
| `raw_amount_sum` | **3140** | Raw order receipts, không là doanh thu. |
| `current_amount_sum` | **2530** | Gồm cả NEW và amount invalid. |
| `paid_order_n` | **5** | A01,A02,A04,B01,B03. |
| `paid_order_amount_sum` | **1030** | Chưa đối chiếu capture. |
| `freshness_age_a_minutes` | **20** | PASS limit30. |
| `freshness_age_b_minutes` | **40** | FAIL limit30. |
| `verified_retry_surplus_if_no_conflicts` | **2** | r13,r14. |
| `superseded_revisions_n` | **1** | A05/v1. |

Ratios SQL có 4 chữ số thập phân: source `0.9167`; required customer `0.9091`; positive amount `0.9091`. **Không** dùng `ROUND(… ,4)` làm căn cứ vượt ngưỡng nếu giá trị thực gần threshold; giữ numerator/denominator chính xác trong gate.

**Cảnh báo:** Truy vấn học tập chọn current revision bằng revision number sau khi kiểm per-version payload; trong production, source `revision` phải thực sự authoritative. Nếu là CDC tombstones hoặc rekey, logic chọn revision/gỡ contribution cần được bổ sung. Nếu `identity_conflicts_n>0` hay `key_mutation_conflicts_n>0`, các aggregates còn lại **không được coi là đầy đủ/đạt**, dù query vẫn trả được số.

### 7.4. Query SQL độc lập: đối soát five PAID orders và payment capture

Truy vấn này chỉ dùng **five PAID orders current đã xác nhận** và **six physical payment receipts** từ fixture; không dùng raw order numbers để join.

```sql
WITH
paid_orders(
    tenant_id,source_order_uid,order_amount,currency
) AS (
    VALUES
      ('A'::text,'A01'::text,100::numeric,'VND'::text),
      ('A','A02',200,'VND'),
      ('A','A04',250,'VND'),
      ('B','B01',150,'VND'),
      ('B','B03',330,'VND')
),
payment_receipts(
    receipt_id,tenant_id,source_order_uid,
    provider,merchant_account,provider_payment_id,
    payment_amount,currency
) AS (
    VALUES
      ('p-r01'::text,'A'::text,'A01'::text,
       'GATE'::text,'M-A'::text,'G-A101'::text,
       100::numeric,'VND'::text),
      ('p-r02','A','A02','GATE','M-A','G-A102',200,'VND'),
      ('p-r03','A','A04','GATE','M-A','G-A104',250,'VND'),
      ('p-r04','B','B01','GATE','M-B','G-B101',150,'VND'),
      ('p-r05','B','B03','GATE','M-B','G-B103',320,'VND'),
      ('p-r06','B','B03','GATE','M-B','G-B103',320,'VND')
),
payment_profiles AS (
    SELECT
      provider,merchant_account,provider_payment_id,
      COUNT(*) AS physical_n,
      COUNT(DISTINCT ROW(
        tenant_id,source_order_uid,payment_amount,currency
      )) AS payload_variants
    FROM payment_receipts
    GROUP BY provider,merchant_account,provider_payment_id
),
canonical_capture AS (
    SELECT DISTINCT ON (
      r.provider,r.merchant_account,r.provider_payment_id
    ) r.*
    FROM payment_receipts AS r
    JOIN payment_profiles AS p
      ON p.provider=r.provider
     AND p.merchant_account=r.merchant_account
     AND p.provider_payment_id=r.provider_payment_id
    WHERE p.payload_variants=1
    ORDER BY
      r.provider,r.merchant_account,
      r.provider_payment_id,r.receipt_id
),
paid_reconciled AS (
    SELECT
      o.tenant_id,o.source_order_uid,
      o.order_amount,c.payment_amount,
      c.provider_payment_id,
      c.receipt_id IS NOT NULL AS capture_present,
      c.currency=o.currency AS currency_matches,
      c.payment_amount=o.order_amount
        AS amount_matches
    FROM paid_orders AS o
    LEFT JOIN canonical_capture AS c
      ON c.tenant_id=o.tenant_id
     AND c.source_order_uid=o.source_order_uid
)
SELECT
    COUNT(*) AS observed_paid_order_n,
    COUNT(*) FILTER (WHERE capture_present)
      AS matched_capture_presence_n,
    COUNT(*) FILTER (
      WHERE capture_present
        AND currency_matches AND amount_matches
    ) AS paid_amount_match_n,
    STRING_AGG(
      source_order_uid,',' ORDER BY source_order_uid
    ) FILTER (
      WHERE NOT capture_present
         OR NOT COALESCE(currency_matches,false)
         OR NOT COALESCE(amount_matches,false)
    ) AS mismatched_source_uids,
    SUM(order_amount) AS paid_order_amount_sum,
    SUM(payment_amount) AS captured_amount_sum,
    SUM(order_amount)-SUM(payment_amount)
      AS paid_minus_captured
FROM paid_reconciled;
```

**Expected result:**

```text
observed_paid_order_n    = 5
matched_capture_presence_n = 5
paid_amount_match_n      = 4
mismatched_source_uids   = B03
paid_order_amount_sum    = 1030
captured_amount_sum      = 1020
paid_minus_captured      = 10
```

Một bản ghi payment trùng physical receipt **không** làm count captures thành6 vì `canonical_capture` xử lý đúng theo business identity. Nếu payment provider có **nhiều captures hợp lệ cho một order**, phải group/net sum theo source order UID và trạng thái transaction; đừng giữ tùy ý một capture bằng `DISTINCT ON order_uid`. Ở đây mỗi PAID order có đúng một capture theo giả định bài.

### 7.5. SQL liệt kê đúng business-key duplicate members

Để kiểm group độc lập với các CTE dài, dùng một dataset **current** riêng:

```sql
WITH current_headers(tenant_id,uid,raw_order_no) AS (
    VALUES
      ('A'::text,'A01'::text,'ORD-001'::text),
      ('A','A02','ORD-002'),
      ('A','A03','ORD-003'),
      ('A','A04','ORD-002'),
      ('A','A05','ORD-005'),
      ('A','A06','ORD-006'),
      ('B','B01','ORD-001'),
      ('B','B02','ORD-002'),
      ('B','B03','ORD-003'),
      ('B','B04','ORD-004'),
      ('B','B05','ORD-005')
)
SELECT
  tenant_id,UPPER(BTRIM(raw_order_no)) AS order_key,
  COUNT(*) AS member_n,
  STRING_AGG(uid,',' ORDER BY uid) AS member_uids
FROM current_headers
GROUP BY tenant_id,UPPER(BTRIM(raw_order_no))
HAVING COUNT(*)>1
ORDER BY tenant_id,order_key;
```

Expected **chính xác một row**:

```text
tenant_id=A,order_key=ORD-002,member_n=2,member_uids=A02,A04
```

Hai current rows `A/ORD-002` có thể có amount/status khác nhau nhưng vẫn duplicate theo rule. `A/ORD-001` và `B/ORD-001` không cùng group vì khác tenant.

### 7.6. Cần bổ sung gì khi chuyển sang production?

SQL trên là bài tập độc lập. Một pipeline thật cần:

- Source snapshot/transaction commit visibility, CDC source LSN và tombstones.
- Manifest partitions/IDs xác nhận **kỳ vọng**, thời điểm final và signature.
- Domain/key normalization versioned; SQL `BTRIM/UPPER` trên ASCII fixture chưa bảo đảm parity Unicode với Java `strip/ROOT`.
- Payload digest/schema semantic equality cho exact retry, hash collision defense và conflict quarantine.
- Reference effective-time, key uniqueness và access scope; không fan-out `JOIN` qua reference snapshots.
- Payments settlement/partial capture/refund/fees/multi-currency contracts.
- Quality execution failure categories, evaluated/partial/unassessed states, per-rule source coverage.
- Row-level event evidence, owner, alert dedupe và transactional outbox cho publication.

**Một query trả các con số đẹp không phải bằng chứng production đã được phép release** nếu source manifests/snapshots không đáng tin, rule bị tắt hoặc reference unavailable.

## 8. Java 17: hiện thực gói kiểm tra CDE bằng value objects

### 8.1. Mục đích và giả định

Ví dụ Java dưới đây dùng **JDK 17**, `record` và immutable keys. Chương trình:

- Tạo orders/receipts, payments và reference đúng fixture.
- Phân biệt **transport retries**, **source revisions** và **business-key collisions**.
- So **expected source IDs** với current canonical order IDs.
- Chấm completeness, validity, reference integrity, scoped uniqueness và freshness.
- Đối soát capture theo **(tenant,source_order_uid)**.
- Chạy **exact assertions** cho numerators/denominators và witness IDs.
- Từ chối payload conflict dưới cùng source/version và business key mutation across revisions.

Đoạn code là **một class `IntegratedCdePracticeDemo` chia thành ba khối liên tiếp** ở mục 8.2, 8.3 và 8.4 để dễ đọc; khi chạy, ghép ba khối **theo thứ tự trong cùng một tệp `IntegratedCdePracticeDemo.java`**, không thêm dấu đóng class giữa chúng. Không dùng network, database, file ngoài hay library thứ ba; các `source snapshots` được mô phỏng bằng danh sách cố định. Kết quả kỳ vọng sẽ được trình bày riêng; **bài biên soạn không tuyên bố đã chạy compiler**.

### 8.2. Java phần 1: typed domain model, manifests và fixture

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class IntegratedCdePracticeDemo {
    static final String SOURCE="SYN_SHOPBRIDGE";
    static final Instant AS_OF=
        Instant.parse("2026-12-09T10:15:00Z");
    static final Pattern ORDER_PATTERN=
        Pattern.compile("ORD-[0-9]{3}");
    static final Duration FRESHNESS_MAX=
        Duration.ofMinutes(30);

    enum OrderState { NEW, PAID }

    record SourceIdentity(
        String tenant,String sourceOrderUid
    ) {}

    record SourceVersionKey(
        SourceIdentity identity,int revision
    ) {}

    record BusinessKey(
        String tenant,String canonicalOrderNo
    ) {}

    record Order(
        String tenant,String sourceOrderUid,
        int revision,String rawOrderNo,String customerId,
        long amount,String currency,OrderState state,
        Instant eventTs
    ) {
        SourceIdentity identity() {
            return new SourceIdentity(tenant,sourceOrderUid);
        }
        SourceVersionKey versionKey() {
            return new SourceVersionKey(identity(),revision);
        }
    }

    record OrderReceipt(
        String receiptId,Order order,Instant ingestedAt
    ) {}

    record CustomerKey(String tenant,String customerId) {}

    record PaymentKey(
        String provider,String merchantAccount,
        String providerPaymentId
    ) {}

    record Payment(
        String tenant,String paymentUid,
        String sourceOrderUid,PaymentKey key,
        long capturedAmount,String currency
    ) {}

    record PaymentReceipt(
        String receiptId,Payment payment
    ) {}

    record ExpectedManifest(
        String manifestId,boolean finalised,
        Set<SourceIdentity> expectedOrders
    ) {}

    record CanonicalOrders(
        Map<SourceIdentity,Order> current,
        int physicalReceipts,int versionRows,
        int verifiedRetries,int supersededVersions,
        long rawAmountSum
    ) {}

    record CanonicalPayments(
        Map<PaymentKey,Payment> captures,
        int physicalReceipts,int verifiedRetries
    ) {}

    record SourceStats(
        int expectedN,int observedN,
        int physicalN,int versionRowsN,
        int retryN,int supersededN,
        List<String> missingUids
    ) {}

    record QualityStats(
        int customersPresent,int positiveAmounts,
        int customerReferenceMatches,
        int scopedBusinessKeys,
        int duplicateGroups,int extraOccurrences,
        int affectedOrders,
        List<String> missingCustomerUids,
        List<String> invalidAmountUids,
        List<String> unmatchedReferenceUids,
        List<String> duplicateMemberEvidence
    ) {}

    record SettlementStats(
        int paidOrders,int capturesPresent,
        int amountMatches,int paymentPhysicalN,
        int canonicalCapturesN,int paymentRetryN,
        long rawOrderAmount,long currentOrderAmount,
        long paidOrderAmount,long capturedAmount,
        List<String> mismatchedOrderUids
    ) {}

    record FreshnessStats(
        long ageAminutes,long ageBminutes
    ) {}

    record Report(
        SourceStats source,QualityStats quality,
        SettlementStats settlement,FreshnessStats freshness
    ) {}

    private IntegratedCdePracticeDemo() {}

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static String uid(String tenant,int sequence) {
        return tenant+
            String.format(Locale.ROOT,"%02d",sequence);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static Order order(
        String tenant,String id,int revision,
        String orderNo,String customerId,long amount,
        OrderState state,String hhmm
    ) {
        return new Order(
            tenant,id,revision,orderNo,customerId,amount,
            "VND",state,at(hhmm));
    }

    static OrderReceipt receipt(
        String physicalId,Order o,long afterSeconds
    ) {
        return new OrderReceipt(
            physicalId,o,
            o.eventTs().plusSeconds(afterSeconds));
    }

    static ExpectedManifest manifest() {
        Set<SourceIdentity> expected=new HashSet<>();
        for (String tenant : List.of("A","B")) {
            for (int i=1;i<=6;i++) {
                expected.add(new SourceIdentity(
                    tenant,uid(tenant,i)));
            }
        }
        return new ExpectedManifest(
            "MAN-S1",true,Set.copyOf(expected));
    }

    static List<OrderReceipt> orderReceipts() {
        Order a01=order("A","A01",1,
            "ORD-001","C01",100,OrderState.PAID,"09:05");
        Order a02=order("A","A02",1,
            "ORD-002","C02",200,OrderState.PAID,"09:10");
        Order a03=order("A","A03",1,
            "ORD-003",null,300,OrderState.NEW,"09:15");
        Order a04=order("A","A04",1,
            "ORD-002","C04",250,OrderState.PAID,"09:20");
        Order a05v1=order("A","A05",1,
            "ORD-005","C05",80,OrderState.NEW,"09:25");
        Order a05v2=order("A","A05",2,
            "ORD-005","C05",90,OrderState.NEW,"09:25");
        Order a06=order("A","A06",1,
            "ORD-006","C06",-10,OrderState.NEW,"09:55");
        Order b01=order("B","B01",1,
            "ORD-001","C01",150,OrderState.PAID,"09:07");
        Order b02=order("B","B02",1,
            "ORD-002","C02",220,OrderState.NEW,"09:12");
        Order b03=order("B","B03",1,
            "ORD-003","C99",330,OrderState.PAID,"09:18");
        Order b04=order("B","B04",1,
            "ORD-004","C04",400,OrderState.NEW,"09:30");
        Order b05=order("B","B05",1,
            "ORD-005","C05",500,OrderState.NEW,"09:35");

        return List.of(
            receipt("r01",a01,120),
            receipt("r02",a02,120),
            receipt("r03",a03,120),
            receipt("r04",a04,120),
            receipt("r05",a05v1,120),
            receipt("r06",a05v2,120),
            receipt("r07",a06,120),
            receipt("r08",b01,120),
            receipt("r09",b02,120),
            receipt("r10",b03,120),
            receipt("r11",b04,120),
            receipt("r12",b05,120),
            receipt("r13",a02,180), // verified retry
            receipt("r14",b03,180)  // verified retry
        );
    }

    static Set<CustomerKey> customerReference() {
        Set<CustomerKey> keys=new HashSet<>();
        for (String tenant : List.of("A","B")) {
            for (int n=1;n<=6;n++) {
                keys.add(new CustomerKey(
                    tenant,"C"+
                    String.format(Locale.ROOT,"%02d",n)));
            }
        }
        return Set.copyOf(keys);
    }

    static Payment payment(
        String tenant,String orderUid,
        String providerPaymentId,long amount
    ) {
        return new Payment(
            tenant,"P-"+orderUid,orderUid,
            new PaymentKey(
                "GATE","M-"+tenant,providerPaymentId),
            amount,"VND");
    }

    static List<PaymentReceipt> paymentReceipts() {
        Payment a01=payment("A","A01","G-A101",100);
        Payment a02=payment("A","A02","G-A102",200);
        Payment a04=payment("A","A04","G-A104",250);
        Payment b01=payment("B","B01","G-B101",150);
        Payment b03=payment("B","B03","G-B103",320);
        return List.of(
            new PaymentReceipt("p-r01",a01),
            new PaymentReceipt("p-r02",a02),
            new PaymentReceipt("p-r03",a04),
            new PaymentReceipt("p-r04",b01),
            new PaymentReceipt("p-r05",b03),
            new PaymentReceipt("p-r06",b03) // exact retry
        );
    }

    // Nối các hàm còn lại ở phần 8.3 và 8.4.
```

**Điểm thiết kế:** `OrderReceipt` và `PaymentReceipt` là các **lần nhận**. `Order` đại diện **source version**. `SourceIdentity` là **đối tượng nguồn hiện hành**. `BusinessKey` là **khóa nghiệp vụ đã chuẩn hóa**, khác source UID. `PaymentKey` có scope provider+merchant, không lấy order number làm payment identifier.

### 8.3. Java phần 2: canonicalization, kiểm immutable key và đối soát

```java
    static BusinessKey businessKey(Order o) {
        String raw=o.rawOrderNo();
        require(raw!=null,"MISSING_ORDER_NUMBER");
        String canonical=raw.strip()
            .toUpperCase(Locale.ROOT);
        require(ORDER_PATTERN.matcher(canonical).matches(),
            "INVALID_ORDER_NUMBER_FORMAT");
        return new BusinessKey(o.tenant(),canonical);
    }

    static CanonicalOrders canonicalizeOrders(
        List<OrderReceipt> receipts
    ) {
        Map<SourceVersionKey,OrderReceipt> versionRows=
            new HashMap<>();
        Set<String> seenReceipts=new HashSet<>();
        long rawAmount=0;
        int physical=0;

        for (OrderReceipt r : receipts) {
            Objects.requireNonNull(r);
            Objects.requireNonNull(r.order());
            Objects.requireNonNull(r.ingestedAt());
            if (r.ingestedAt().isAfter(AS_OF)) continue;
            require(seenReceipts.add(r.receiptId()),
                "RECEIPT_ID_REUSED");
            Order o=r.order();
            require(o.tenant()!=null
                && o.sourceOrderUid()!=null
                && o.revision()>0
                && o.eventTs()!=null,
                "INVALID_ORDER_ENVELOPE");
            require(!o.eventTs().isAfter(AS_OF),
                "FUTURE_ORDER_EVENT");
            require("VND".equals(o.currency()),
                "UNSUPPORTED_CURRENCY");
            physical++;
            rawAmount+=o.amount();

            OrderReceipt previous=versionRows.putIfAbsent(
                o.versionKey(),r);
            if (previous!=null) {
                // Compare full typed source payload; receipt time
                // is NOT part of source-event payload.
                require(previous.order().equals(o),
                    "SAME_VERSION_PAYLOAD_CONFLICT");
                if (r.ingestedAt().isBefore(
                    previous.ingestedAt())) {
                    versionRows.put(o.versionKey(),r);
                }
            }
        }

        Map<SourceIdentity,Order> current=new HashMap<>();
        Map<SourceIdentity,BusinessKey> immutableKeys=
            new HashMap<>();
        for (OrderReceipt r : versionRows.values()) {
            Order o=r.order();
            BusinessKey key=businessKey(o);
            BusinessKey previous=immutableKeys.putIfAbsent(
                o.identity(),key);
            require(previous==null || previous.equals(key),
                "IMMUTABLE_BUSINESS_KEY_CHANGED");
            Order old=current.get(o.identity());
            if (old==null || o.revision()>old.revision()) {
                current.put(o.identity(),o);
            }
        }
        return new CanonicalOrders(
            Map.copyOf(current),
            physical,versionRows.size(),
            physical-versionRows.size(),
            versionRows.size()-current.size(),
            rawAmount);
    }

    static CanonicalPayments canonicalizePayments(
        List<PaymentReceipt> raw
    ) {
        Map<PaymentKey,Payment> captures=new HashMap<>();
        Set<String> receipts=new HashSet<>();
        for (PaymentReceipt r : raw) {
            require(receipts.add(r.receiptId()),
                "PAYMENT_RECEIPT_ID_REUSED");
            Payment p=Objects.requireNonNull(r.payment());
            Payment previous=captures.putIfAbsent(
                p.key(),p);
            require(previous==null || previous.equals(p),
                "PAYMENT_SAME_KEY_PAYLOAD_CONFLICT");
        }
        return new CanonicalPayments(
            Map.copyOf(captures),raw.size(),
            raw.size()-captures.size());
    }

    static Report evaluate(
        ExpectedManifest manifest,
        List<OrderReceipt> orderRaw,
        Set<CustomerKey> reference,
        List<PaymentReceipt> paymentRaw
    ) {
        require(manifest.finalised(),
            "EXPECTED_MANIFEST_NOT_FINAL");
        require("MAN-S1".equals(manifest.manifestId()),
            "WRONG_MANIFEST_FOR_DEMO");
        CanonicalOrders orders=canonicalizeOrders(orderRaw);
        CanonicalPayments payments=
            canonicalizePayments(paymentRaw);

        // Expected IDs are independent of the observed map.
        Set<SourceIdentity> expected=manifest.expectedOrders();
        List<String> missing=new ArrayList<>();
        for (SourceIdentity e : expected) {
            if (!orders.current().containsKey(e)) {
                missing.add(e.sourceOrderUid());
            }
        }
        missing.sort(Comparator.naturalOrder());
        for (SourceIdentity actual :
                orders.current().keySet()) {
            require(expected.contains(actual),
                "UNEXPECTED_ORDER_ID");
        }

        int customerPresent=0,positive=0,refMatched=0;
        List<String> missingCustomer=new ArrayList<>();
        List<String> invalidAmount=new ArrayList<>();
        List<String> unmatchedReference=new ArrayList<>();
        Map<BusinessKey,List<String>> businessGroups=
            new HashMap<>();
        Map<SourceIdentity,Order> current=orders.current();
        long currentAmount=0,paidAmount=0;
        int paidN=0;
        Instant latestA=null,latestB=null;

        for (Order o : current.values()) {
            currentAmount+=o.amount();
            String uid=o.sourceOrderUid();
            if (o.customerId()==null) {
                missingCustomer.add(uid);
            } else {
                customerPresent++;
                if (reference.contains(
                    new CustomerKey(o.tenant(),o.customerId()))) {
                    refMatched++;
                } else {
                    unmatchedReference.add(uid);
                }
            }
            if (o.amount()>0) {
                positive++;
            } else {
                invalidAmount.add(uid);
            }
            BusinessKey key=businessKey(o);
            businessGroups.computeIfAbsent(
                key,ignored -> new ArrayList<>()).add(uid);
            if (o.state()==OrderState.PAID) {
                paidN++;
                paidAmount+=o.amount();
            }
            if (o.tenant().equals("A")) {
                if (latestA==null
                    || o.eventTs().isAfter(latestA)) {
                    latestA=o.eventTs();
                }
            } else if (o.tenant().equals("B")) {
                if (latestB==null
                    || o.eventTs().isAfter(latestB)) {
                    latestB=o.eventTs();
                }
            } else {
                throw new IllegalStateException(
                    "UNEXPECTED_TENANT");
            }
        }

        int duplicateGroups=0,extra=0,affected=0;
        List<String> duplicateEvidence=new ArrayList<>();
        for (Map.Entry<BusinessKey,List<String>> e
                : businessGroups.entrySet()) {
            List<String> members=e.getValue();
            if (members.size()>1) {
                duplicateGroups++;
                extra+=members.size()-1;
                affected+=members.size();
                members.sort(Comparator.naturalOrder());
                duplicateEvidence.add(
                    e.getKey().tenant()+"/"+
                    e.getKey().canonicalOrderNo()+
                    "["+String.join(",",members)+"]");
            }
        }

        // The fixture contract says exactly ONE capture per
        // observed PAID order. Production may allow multi-capture.
        Map<SourceIdentity,Payment> byOrder=new HashMap<>();
        for (Payment p : payments.captures().values()) {
            SourceIdentity orderId=new SourceIdentity(
                p.tenant(),p.sourceOrderUid());
            require(byOrder.putIfAbsent(orderId,p)==null,
                "MULTIPLE_CAPTURE_UNDER_SINGLE_CAPTURE_CONTRACT");
            require(current.containsKey(orderId),
                "PAYMENT_ORPHAN_ORDER_UID");
            require(current.get(orderId).state()==OrderState.PAID,
                "CAPTURE_FOR_NON_PAID_ORDER");
        }
        int capturesPresent=0,amountMatches=0;
        long capturedAmount=0;
        List<String> mismatches=new ArrayList<>();
        for (Order o : current.values()) {
            if (o.state()!=OrderState.PAID) continue;
            Payment payment=byOrder.get(o.identity());
            if (payment!=null) {
                capturesPresent++;
                capturedAmount+=payment.capturedAmount();
                if (o.amount()==payment.capturedAmount()
                    && o.currency().equals(payment.currency())) {
                    amountMatches++;
                } else {
                    mismatches.add(o.sourceOrderUid());
                }
            } else {
                mismatches.add(o.sourceOrderUid());
            }
        }
        missingCustomer.sort(Comparator.naturalOrder());
        invalidAmount.sort(Comparator.naturalOrder());
        unmatchedReference.sort(Comparator.naturalOrder());
        duplicateEvidence.sort(Comparator.naturalOrder());
        mismatches.sort(Comparator.naturalOrder());
        require(latestA!=null && latestB!=null,
            "MISSING_FRESHNESS_SOURCE");

        SourceStats source=new SourceStats(
            expected.size(),current.size(),
            orders.physicalReceipts(),
            orders.versionRows(),orders.verifiedRetries(),
            orders.supersededVersions(),List.copyOf(missing));
        QualityStats quality=new QualityStats(
            customerPresent,positive,refMatched,
            businessGroups.size(),duplicateGroups,extra,affected,
            List.copyOf(missingCustomer),
            List.copyOf(invalidAmount),
            List.copyOf(unmatchedReference),
            List.copyOf(duplicateEvidence));
        SettlementStats settlement=new SettlementStats(
            paidN,capturesPresent,amountMatches,
            payments.physicalReceipts(),
            payments.captures().size(),
            payments.verifiedRetries(),
            orders.rawAmountSum(),currentAmount,
            paidAmount,capturedAmount,List.copyOf(mismatches));
        FreshnessStats freshness=new FreshnessStats(
            Duration.between(latestA,AS_OF).toMinutes(),
            Duration.between(latestB,AS_OF).toMinutes());

        require(
            source.physicalN()==source.versionRowsN()
                  +source.retryN(),
            "SOURCE_RETRY_CONSERVATION");
        require(
            source.versionRowsN()==source.observedN()
                  +source.supersededN(),
            "SOURCE_REVISION_CONSERVATION");
        require(
            source.expectedN()==source.observedN()
                  +source.missingUids().size(),
            "SOURCE_EXPECTED_CONSERVATION");
        require(
            source.observedN()==quality.scopedBusinessKeys()
                  +quality.extraOccurrences(),
            "BUSINESS_KEY_CONSERVATION");
        require(
            settlement.paymentPhysicalN()
                  ==settlement.canonicalCapturesN()
                     +settlement.paymentRetryN(),
            "PAYMENT_RETRY_CONSERVATION");
        return new Report(source,quality,settlement,freshness);
    }
```

Các record/objects trong fixture **bất biến về field**. Tuy nhiên immutable Java object **không** bảo đảm source business key bất biến ngoài đời: phải kiểm across revisions và giữ source-authoritative identity/LSN. Còn muốn bảo vệ concurrency giữa nhiều JVM, cần shared state/unique constraints và transactional claims, không chỉ `HashMap` trong một process.

### 8.4. Java phần 3: independent oracle, negative tests và main

```java
    static void goldenOracle(Report report) {
        SourceStats s=report.source();
        QualityStats q=report.quality();
        SettlementStats p=report.settlement();
        FreshnessStats f=report.freshness();

        require(s.expectedN()==12,"EXPECTED_12");
        require(s.observedN()==11,"OBSERVED_11");
        require(s.physicalN()==14,"RAW_RECEIPTS_14");
        require(s.versionRowsN()==12,"VERSION_ROWS_12");
        require(s.retryN()==2,"ORDER_RETRIES_2");
        require(s.supersededN()==1,"A05_OLD_REVISION");
        require(s.missingUids().equals(List.of("B06")),
            "MISSING_B06");

        require(q.customersPresent()==10,
            "CUSTOMER_REQUIRED_10");
        require(q.positiveAmounts()==10,
            "AMOUNT_POSITIVE_10");
        require(q.customerReferenceMatches()==9,
            "REFERENCE_MATCHES_9");
        require(q.scopedBusinessKeys()==10,
            "DISTINCT_BUSINESS_KEYS_10");
        require(q.duplicateGroups()==1,
            "ONE_DUPLICATE_GROUP");
        require(q.extraOccurrences()==1,
            "ONE_EXTRA_BUSINESS_OCCURRENCE");
        require(q.affectedOrders()==2,
            "TWO_AFFECTED_ORDERS");
        require(q.missingCustomerUids()
                  .equals(List.of("A03")),
            "CUSTOMER_NULL_A03");
        require(q.invalidAmountUids()
                  .equals(List.of("A06")),
            "NEGATIVE_AMOUNT_A06");
        require(q.unmatchedReferenceUids()
                  .equals(List.of("B03")),
            "ORPHAN_CUSTOMER_B03");
        require(q.duplicateMemberEvidence()
                  .equals(List.of("A/ORD-002[A02,A04]")),
            "EXACT_DUPLICATE_MEMBER_ORACLE");

        require(p.paidOrders()==5,"PAID_ORDERS_5");
        require(p.capturesPresent()==5,
            "PAID_CAPTURE_PRESENT_5");
        require(p.amountMatches()==4,
            "PAID_AMOUNT_MATCH_4");
        require(p.paymentPhysicalN()==6,
            "PAYMENT_RECEIPTS_6");
        require(p.canonicalCapturesN()==5,
            "CANONICAL_PAYMENTS_5");
        require(p.paymentRetryN()==1,
            "PAYMENT_RETRIES_1");
        require(p.rawOrderAmount()==3140L,
            "ORDER_RAW_SUM_3140");
        require(p.currentOrderAmount()==2530L,
            "ORDER_CURRENT_SUM_2530");
        require(p.paidOrderAmount()==1030L,
            "PAID_AMOUNT_1030");
        require(p.capturedAmount()==1020L,
            "CAPTURED_AMOUNT_1020");
        require(p.paidOrderAmount()-p.capturedAmount()==10,
            "MISMATCH_DELTA_10");
        require(p.mismatchedOrderUids()
                  .equals(List.of("B03")),
            "B03_CAPTURE_AMOUNT_DIFFERENCE");

        require(f.ageAminutes()==20,"FRESHNESS_A_20");
        require(f.ageBminutes()==40,"FRESHNESS_B_40");
        require(
            f.ageAminutes()<=FRESHNESS_MAX.toMinutes(),
            "A_FRESHNESS_PASS");
        require(
            f.ageBminutes()>FRESHNESS_MAX.toMinutes(),
            "B_FRESHNESS_FAIL");
    }

    static void rejectPayloadConflict(
        List<OrderReceipt> originals
    ) {
        List<OrderReceipt> corrupted=
            new ArrayList<>(originals);
        Order changed=order(
            "A","A02",1,"ORD-002","C02",
            999L,OrderState.PAID,"09:10");
        corrupted.add(receipt("r-payload-conflict",
            changed,240));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupted);
        } catch (IllegalStateException ex) {
            caught="SAME_VERSION_PAYLOAD_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_SAME_VERSION_CONTENT_CONFLICT");
    }

    static void rejectImmutableKeyChange(
        List<OrderReceipt> originals
    ) {
        List<OrderReceipt> corrupted=
            new ArrayList<>(originals);
        Order badRevision=order(
            "A","A05",3,"ORD-999","C05",
            90L,OrderState.NEW,"09:25");
        corrupted.add(receipt(
            "r-unauthorized-rekey",badRevision,300));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupted);
        } catch (IllegalStateException ex) {
            caught="IMMUTABLE_BUSINESS_KEY_CHANGED"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_UNAUTHORIZED_REKEY");
    }

    static void rejectPaymentPayloadConflict(
        List<PaymentReceipt> paymentOriginals
    ) {
        List<PaymentReceipt> corrupted=
            new ArrayList<>(paymentOriginals);
        Payment changed=payment(
            "B","B03","G-B103",999);
        corrupted.add(new PaymentReceipt(
            "p-payload-conflict",changed));
        boolean caught=false;
        try {
            canonicalizePayments(corrupted);
        } catch (IllegalStateException ex) {
            caught="PAYMENT_SAME_KEY_PAYLOAD_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_PAYMENT_SAME_KEY_CONFLICT");
    }

    static void rejectMissingManifest(
        List<OrderReceipt> orders,
        Set<CustomerKey> reference,
        List<PaymentReceipt> payments
    ) {
        ExpectedManifest invalid=new ExpectedManifest(
            "MAN-S1",false,manifest().expectedOrders());
        boolean caught=false;
        try {
            evaluate(invalid,orders,reference,payments);
        } catch (IllegalStateException ex) {
            caught="EXPECTED_MANIFEST_NOT_FINAL"
                .equals(ex.getMessage());
        }
        require(caught,"NO_MANIFEST_NO_FULL_PASS");
    }

    public static void main(String[] args) {
        List<OrderReceipt> orders=orderReceipts();
        List<PaymentReceipt> payments=paymentReceipts();
        Set<CustomerKey> customers=customerReference();

        Report report=evaluate(
            manifest(),orders,customers,payments);
        goldenOracle(report);
        rejectPayloadConflict(orders);
        rejectImmutableKeyChange(orders);
        rejectPaymentPayloadConflict(payments);
        rejectMissingManifest(orders,customers,payments);

        SourceStats s=report.source();
        QualityStats q=report.quality();
        SettlementStats p=report.settlement();
        FreshnessStats f=report.freshness();
        System.out.println(
            "SOURCE expected=12 current=11 missing=B06"
            +" raw_receipts=14 version_rows=12"
            +" retries=2 superseded=1");
        System.out.println(
            "CDE customer_required=10/11"
            +" amount_positive=10/11"
            +" reference_match=9/10"
            +" scoped_keys=10 duplicate_groups=1"
            +" affected=2 extra=1");
        System.out.println(
            "VIOLATIONS customer=A03 amount=A06"
            +" reference=B03 duplicate="+
            String.join(",",q.duplicateMemberEvidence()));
        System.out.println(
            "PAYMENT captures=5/5 amount_match=4/5"
            +" raw_payment_receipts=6"
            +" amount_order=1030 captured=1020 diff=10");
        System.out.println(
            "TOTAL raw_order=3140 current_order=2530"
            +" freshness_A=20m freshness_B=40m");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: exact fixture, witness members,"
            +" payment/identity/manifest negative tests");
    }
}
```

### 8.5. Cách chạy và kết quả kỳ vọng

Lưu **các khối Java ở `8.2→8.4** vào một tệp `IntegratedCdePracticeDemo.java` rồi chạy với JDK 17:

```text
javac IntegratedCdePracticeDemo.java
java IntegratedCdePracticeDemo
```

Output **dự kiến suy từ mã và golden fixture**; đây **không phải xác nhận đã compile hoặc thực thi** trong lúc soạn bài:

```text
SOURCE expected=12 current=11 missing=B06 raw_receipts=14 version_rows=12 retries=2 superseded=1
CDE customer_required=10/11 amount_positive=10/11 reference_match=9/10 scoped_keys=10 duplicate_groups=1 affected=2 extra=1
VIOLATIONS customer=A03 amount=A06 reference=B03 duplicate=A/ORD-002[A02,A04]
PAYMENT captures=5/5 amount_match=4/5 raw_payment_receipts=6 amount_order=1030 captured=1020 diff=10
TOTAL raw_order=3140 current_order=2530 freshness_A=20m freshness_B=40m
PUBLICATION=HOLD
PASS: exact fixture, witness members, payment/identity/manifest negative tests
```

### 8.6. Tại sao test group membership chứ không chỉ counts?

Một thuật toán lỗi có thể:

- Bỏ tenant khỏi key, báo trùng **A/ORD-001 và B/ORD-001**.
- Đồng thời đưa amount vào key, bỏ trùng thật **A02/A04** vì amounts200/250.
- Vẫn có **một** duplicate group trong output.

Chỉ so `duplicate_groups=1` sẽ **không phát hiện hai lỗi triệt tiêu về số lượng**. Oracle vì vậy phải kiểm **exact key `A/ORD-002` và đúng member IDs `A02,A04`**.

Tương tự, `currentN=11` không đủ để bảo đảm current revision đúng: một implementation có thể chọn A05/v1 amount80, bỏ v2 amount90, vẫn count11. Vì vậy có assertions riêng cho **amount current2530**, versionRows12, superseded1 và key mutation check.

### 8.7. Giới hạn của Java demo so với production

| Giới hạn demo | Điều production cần thêm |
|---|---|
| Các lists cố định, một JVM | Durable source log, checkpoint, snapshot pinning, multi-worker coordination. |
| Revision integer, no deletes | Source commit LSN/offset, authoritative version ordering, tombstones, retractions. |
| Order key `strip/ROOT` trên ASCII | Domain canonicalization contract, Unicode/collation parity tests. |
| Payment một capture/PAID | Partial captures/refunds/fees/currency/timezone net settlement logic. |
| Long integer amount VND | Currency minor-unit conventions, precision/overflow policy, `BigDecimal` khi cần. |
| Customer master set final | Snapshot effective-time, uniqueness, authorization and reference dependency states. |
| Full source manifest hardcoded | Signed/authoritative expected manifest, tenant/source partition inventory, source commit cutoff. |
| HashMap grouping | Shared transactional key claim, uniqueness constraints, partition-by-key, global reconciliation. |
| Throws on identity conflicts | Durable quarantine, incident evidence, idempotent retry and operator recovery. |
| No network or SQL execution | Real exception taxonomy, watchdog, independent attempt ledger and data-quality result commits. |

**Một kết quả PASS ở Java demo chỉ chứng minh dữ liệu giả đáp ứng oracle chương trình trong điều kiện giả định**, không là chứng chỉ rằng hệ thống production đã đạt các mục tiêu.

### 8.8. Java test bổ sung cho các cạnh khó

| Test biến thể độc lập | Expected behavior |
|---|---|
| Thêm retry thứ ba của A02 với same payload. | Raw receipts tăng1, retries tăng1; current/orders/key groups **không đổi**. |
| Thêm một A02/v1 amount999 under same identity. | **SAME_VERSION_PAYLOAD_CONFLICT**, không gộp làm exact retry. |
| Thêm A05/v3 orderNo=ORD-999. | **IMMUTABLE_BUSINESS_KEY_CHANGED**, HOLD/rekey review. |
| Thêm B06 original vào source snapshot mới. | Source coverage có thể12/12, nhưng phải tính lại các CDE dựa **payload B06**, không tự nhận nó hợp lệ. |
| Bỏ tenant khỏi BusinessKey. | False duplicates cross-tenant, oracle exact members FAIL. |
| Dùng `(tenant,orderNo,amount)`. | False negative A02/A04; oracle FAIL. |
| Dùng A05/v1 làm current. | Current amount trở thành2520 thay vì2530; revision oracle FAIL. |
| Đếm payment retry P-B03 như capture mới. | Capture count6 thay vì5, raw captured sums sai; payment oracle FAIL. |
| B03 customer C99 trở thành C03 qua approved correction. | Reference match tăng 9→10 trên snapshot mới; historical R1 giữ FAIL. |
| Thay `as_of` bằng `Instant.now()`. | Oracle freshness mất tính tái lập; test phải FAIL hoặc tái định nghĩa snapshot/time policy. |
| Source manifest chưa final. | **NOT_EVALUATED/REJECT**, không tuyên full source PASS. |
| Customer reference service timeout. | **NOT_EVALUATED_DEPENDENCY/INFRA** phù hợp; không gán mọi customer ID là invalid. |

Các biến thể phải có **fixture version và expected oracle riêng**; không thay golden values trong lúc code đang được kiểm để “khớp” với một lỗi logic.

## 9. Từ CDE metrics tới quyết định chất lượng và phát hành

### 9.1. Phân biệt quality outcome, evidence coverage và publication

Một result không nên chỉ lưu `passed=true/false`. Dùng ba trục:

```text
execution:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

publication:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

Đi kèm:

```text
source_presence_expected_n
source_presence_observed_n
rule_assessed_n
rule_eligible_n
rule_violation_n
rule_violation_unit
rule_evidence_ref
source_snapshot_id / reference_snapshot_id
as_of / rule_version / rule_owner
```

**Fail-closed** nghĩa là không phát hành khi thiếu bằng chứng cần thiết. Nó **không** có nghĩa gán dữ liệu là sai khi Java timeout hoặc reference chưa final. Một check chạy thành công và tìm amount−10 có `execution=SUCCEEDED,quality=DATA_FAIL`; một check không chạy vì dependency có `NOT_EVALUATED_DEPENDENCY` và violation count **unknown**, không tự bằng0.

### 9.2. Kết quả theo từng rule của fixture

| Rule | Result trong snapshot | Evidence coverage | Gate/triage |
|---|---|---|---|
| R01 Source presence | **DATA_FAIL** (11/12) | Verified expected manifest12. | HOLD, tìm B06. |
| R02 Customer required | **DATA_FAIL** (A03 NULL) | 11/11 current observed assessed; 1 expected B06 unknown. | HOLD, sửa A03 và backfill B06. |
| R03 Amount positive | **DATA_FAIL** (A06−10) | 11/11 current observed assessed; B06 unknown. | HOLD, source amount correction. |
| R04 Customer reference | **DATA_FAIL** (B03/C99) | 10/10 non-null observed references tested; B06 unknown. | HOLD, customer mapping investigation. |
| R05 Order business key | **DATA_FAIL** (A02,A04) | 11 current observed source identities; manifest missing B06. | HOLD, preserve both collision members. |
| R06 Paid capture present | **PASS on observed PAID subset** (5/5) | Observed PAID scope complete; full source B06 unknown. | Không cho global release chỉ dựa R06. |
| R07 Paid amount match | **DATA_FAIL** (B03 diff10) | 5/5 observed PAID captured, 4 match. | HOLD, finance reconciliation. |
| R08 Freshness A | **PASS** (20m) | Source event timestamps visible at as-of. | Monitor independent of gaps. |
| R08 Freshness B | **DATA_FAIL** (40m) | B latest visible event B05; manifest còn B06 missing. | HOLD/alert source liveness. |
| R09 Source identity integrity | **PASS** (zero conflicts) | 14 raw receipts/12 versions verified. | Continue, monitor retries. |
| R10 Payment identity integrity | **PASS** (zero conflicts) | 6 payment receipts/5 canonical captures verified. | Continue, monitor retries. |

R08 là một rule **theo tenant** nên có hai outputs; đừng tự chuyển thành “11 rules” mà không ghi grain. Một metric có thể PASS về tính duy nhất của payment key nhưng FAIL về amount reconciliation của chính payment.

### 9.3. Decision tree của publication gate

```mermaid
flowchart TD
    A["Manifest + source / payment / reference snapshots final?"]
    B["NOT_EVALUATED / HOLD"]
    C{"Identity, version and payload trusted?"}
    D["QUARANTINE + HOLD"]
    E{"Any verified P0 DATA_FAIL?"}
    F["HOLD + business incident"]
    G{"Required scope fully evaluated?"}
    H["PARTIAL_UNPROVEN / HOLD"]
    I{"All required rules PASS or approved N/A?"}
    J["RELEASE with evidence manifest"]
    K["HOLD / review exception"]
    A -->|"No"| B
    A -->|"Yes"| C
    C -->|"No"| D
    C -->|"Yes"| E
    E -->|"Yes"| F
    E -->|"No"| G
    G -->|"No"| H
    G -->|"Yes"| I
    I -->|"Yes"| J
    I -->|"No"| K
```

Với fixture, **R01, R02, R03, R04, R05 và R07 đã có vi phạm P0**; ngoài ra R08/B fail. Vì vậy **HOLD** ngay cả khi R06/R09/R10 PASS. Cần giữ **tất cả reason codes** thay vì chỉ chọn “first failure”, bởi mỗi nhóm có owner và phục hồi khác nhau.

### 9.4. Release theo scope nào?

Một business có thể muốn phát hành tenant A trước tenant B. Nhưng trong fixture:

- **A** có đủ nguồn6/6 nhưng có customer missing A03, amount âm A06 và duplicate A02/A04.
- **B** thiếu B06, customer C99 không match, payment diff10 và freshness stale.

Với P0 policy ở `5`, **không tenant nào đủ để phát hành toàn bộ order product**. Nếu business chấp nhận partial publishing theo partition, cần **signed exception** có tenant/order IDs/consumers/expiry, không làm như một PASS toàn bộ.

### 9.5. Khi một lỗi đã xác nhận và nguồn vẫn thiếu

Giả sử sau khi kiểm observed11 orders, R03 thấy A06 amount−10. Đây là **DATA_FAIL chứng minh được** dù B06 chưa tới. Nhưng **tỷ lệ invalid amount của đủ12 expected orders** không biết chính xác:

- Đã thấy ít nhất **1** invalid current order.
- B06 chưa có payload, có thể valid hoặc invalid.
- Nếu mỗi expected UID tương ứng một order cần kiểm, invalid count full population nằm trong **[1,2]**.
- Full invalid-rate nằm trong **[1/12,2/12]≈[8,33%,16,67%]**; đây là **khoảng giá trị do missing data**, không là confidence interval thống kê.
- Observed subset invalid rate là **1/11≈9,09%**.

Với R02, thiếu customer A03 cùng missing B06 cũng cho **full missing-customer count trong [1,2]**. Với R05, một duplicate group đã được chứng minh, nhưng B06 có thể tạo **nhóm duplicate mới** hoặc tham gia nhóm đã có; không được báo rằng toàn nguồn có đúng1 group khi chưa nhận đủ expected events.

### 9.6. Phân biệt exception, suppression và remediation

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Exception** | Business chấp nhận rủi ro có thời hạn, quyền phê duyệt và scope rõ. | Cho phép báo cáo thử nghiệm trên records không ảnh hưởng settlement. |
| **Suppression** | Giảm trùng lặp alert/page khi cùng incident đang mở. | Một gap B06 được báo mỗi5 phút nhưng chỉ một parent incident. |
| **Remediation** | Source sửa dữ liệu và phát authoritative correction; re-evaluate. | B03 corrected customer/capture values, A06 sửa amount. |
| **Quarantine** | Cách ly records/scope bị nghi ngờ trong khi giữ raw evidence. | Hai independent source orders A02/A04 cùng order number. |
| **Replay/backfill** | Phục hồi dữ liệu hoặc re-run controls trên snapshot mới. | B06 được gửi lại đúng UID, sau đó R01/R02/R05 phải tính lại. |

Đừng đổi `DATA_FAIL` của historical snapshot thành `PASS` chỉ vì alert đã ACK hoặc exception đã được phê duyệt. Quality fact và publication decision có lifecycle riêng.

### 9.7. Một JSON result minh họa

```json
{
  "evaluation_run_id": "SYN-CDE-R1",
  "rule_id": "R05_ORDER_KEY_UNIQUE",
  "rule_version": "KEY_V1",
  "entity_grain": "current_order_header",
  "source_snapshot_id": "ORD-S1",
  "expected_manifest_id": "MAN-S1",
  "as_of": "2026-12-09T10:15:00Z",
  "business_key_components": [
    "tenant_id",
    "canonical_order_no"
  ],
  "source_expected_n": 12,
  "source_observed_n": 11,
  "assessed_current_order_n": 11,
  "distinct_business_keys_n": 10,
  "duplicate_groups_n": 1,
  "extra_occurrences_n": 1,
  "affected_current_orders_n": 2,
  "duplicate_members": [
    {
      "tenant": "A",
      "canonical_order_no": "ORD-002",
      "source_order_uids": ["A02", "A04"]
    }
  ],
  "quality_outcome": "DATA_FAIL",
  "source_population_fully_present": false,
  "publication_decision": "HOLD",
  "reason_codes": [
    "DUPLICATE_SCOPED_BUSINESS_KEY",
    "SOURCE_PRESENCE_INCOMPLETE"
  ],
  "evidence_ref": "restricted://synthetic/SYN-CDE-R1/R05"
}
```

Đây chỉ là **contract minh họa**, không phải response thực hay tệp được tạo. `DATA_FAIL` đúng vì collision hiện hữu, còn `source_population_fully_present=false` ngăn kết luận rằng mọi business keys được kiểm đủ toàn nguồn.

## 10. Tích hợp data profiling, phát hiện bất thường và chất lượng theo thời gian

### 10.1. Bắt đầu bằng profiling trước khi áp ngưỡng

Mục tiêu sau khi liệt kê CDE là **hiểu baseline của từng trường và source**, không mặc định mọi tỷ lệ hằng ngày là nhiễu. Một profile tối thiểu:

| Nhóm | Câu hỏi profiling | SQL concept |
|---|---|---|
| Population | Bao nhiêu expected/source current/physical receipts? | `COUNT(*)` đúng grain, manifest anti-join. |
| Null/blank | Bao nhiêu `customer_id` NULL, order no rỗng? | `FILTER`, invalid reason codes. |
| Domain | Các status/currency values có trong approved set? | `NOT IN` có NULL guard, join domain table. |
| Numeric | Amount min/max, zero/negative, percentiles, drift? | `MIN/MAX,percentile_cont`, histogram. |
| Identity | Bao nhiêu source revisions, raw retries, business duplicate groups? | Group by event version và business key riêng. |
| Reference | Có source khách hàng không match ref snapshot? | `LEFT JOIN`/`NOT EXISTS` với tenant/as-of. |
| Time | Latest event time, ingest lag, missing intervals, late updates? | `MAX(valid_event_ts)` + expected timeline. |
| Money | Paid amount vs captured amount, payment ID conflicts? | Source order UID join, currency-aware reconciliation. |
| Coverage | Job và rule nào chưa thực thi, dependencies ready chưa? | Expected evaluations vs result ledger. |

Profile phải **giữ raw invalid evidence** và có thể hiển thị aggregates để không lộ PII. Với dữ liệu thật, bắt đầu từ profiling giúp phát hiện contract drift trước khi dùng CDE thresholds chặn nghiệp vụ.

### 10.2. Thêm baseline và anomaly detection mà không che rule P0

Một anomaly detector có thể giám sát:

```text
daily missing-source-id rate
duplicate-key group rate by tenant
customer reference mismatch rate
amount negative/zero rate
paid-capture reconciliation diff
event freshness p95 / worst-case per source
schema drift and new enum values
```

Nhưng anomaly detection **không thay deterministic rule**. `A06.amount=-10` vi phạm predicate đã được chấp thuận dù hôm qua cũng có nhiều amounts âm; không cần “lệch ≥3 sigma” mới gọi là lỗi. Ngược lại, một tỷ lệ hợp lệ tăng bất thường có thể cần điều tra dù chưa vượt threshold P0.

### 10.3. So sánh nhiều kỳ phải giữ cùng contract

So `R05 uniqueness` giữa các ngày chỉ có ý nghĩa nếu:

- Key scope/normalization `KEY_V1` không đổi, hoặc có bridge/migration.
- Current order/CDC tombstone semantics tương thích.
- Tenant membership/coverage được ghi rõ.
- Source manifest và as-of cutoff tương thích.
- Population counts/denominators có cùng grain.

Nếu thứ Ba đổi khóa từ `(tenant,order_no)` thành `order_no`, số duplicate groups tăng có thể hoàn toàn do **semantic rule change**, không do business source xấu đi.

### 10.4. Giám sát drift và phân bố

Một profile theo `tenant×day` có thể theo:

- Distribution of paid vs new statuses (business mix).
- Distribution of amount ranges (không dùng negative values làm current business truth).
- New customer IDs or customer-reference miss rate.
- New order number prefixes/normalization problems.
- Time between successive valid source events và freshness SLO.
- Number of rule outcomes `NOT_EVALUATED` so với `DATA_FAIL`.

Cần tách **data drift** và **data corruption**: business volume tăng hợp pháp có thể làm phân bố thay đổi; lỗi parser có thể tạo 100% NULL và rõ ràng vi phạm CDE. Drift metrics là tín hiệu để xem xét, không tự quyết định remove records.

### 10.5. Error budget không tự cho phép P0 data corruption

Một sản phẩm có thể có SLO source coverage99,5% trung bình tháng; điều đó không có nghĩa một khoản thanh toán sai hoặc một duplicate source key được phép phát hành vì “còn error budget”. Nên phân biệt:

- **Platform availability/error budget:** evaluator có chạy và trả verified results đúng deadline không?
- **Data latency/error budget:** tỷ lệ windows/records đến đúng hạn.
- **Business integrity guardrails:** zero P0 key collisions trong critical current orders, zero unauthorized payment mismatch cho settlement.

Risk acceptance phải do domain owner quyết định, không được suy từ SLO availability của platform.

### 10.6. KPI dashboard nhiều chiều

```text
SOURCE / COVERAGE
  expected order UIDs: 12
  canonical current orders: 11
  missing source UID: B06
  source presence: 91.67%

IDENTITY / VALIDITY
  order raw: 14; version rows: 12; retries: 2
  current: 11; superseded revisions: 1
  unique scoped keys: 10; duplicate group: A/ORD-002
  customer null: A03; amount invalid: A06

REFERENCE / PAYMENT
  customer ref matches: 9/10 (B03/C99 missing)
  paid capture present: 5/5
  paid amount matches: 4/5 (B03 delta 10)
  paid orders 1030; captured 1020

FRESHNESS / RELEASE
  A: 20 minutes (PASS)
  B: 40 minutes (FAIL)
  overall publication: HOLD
```

Không rút các số này thành **một điểm xanh/đỏ duy nhất** rồi xóa chi tiết. Một KPI tùy ý cộng completeness và uniqueness theo trung bình có thể che một incident thanh toán nghiêm trọng.

## 11. Từ ví dụ nhỏ đến kiến trúc DATA_QUALITY production

### 11.1. Các component và hợp đồng vào/ra

```mermaid
flowchart TD
    E["Expected source manifests<br/>signed scope / cutoff"]
    I["Immutable raw receipts<br/>source offsets / ingest commit"]
    V["Event identity + revisions<br/>canonical current view"]
    K["CDE / key registry<br/>owner and rule versions"]
    X["Reference snapshots<br/>customer + payment"]
    Q["Rules + metrics<br/>SQL/Java exact evidence"]
    A["Attempt ledger + watchdog<br/>no job / timeout / blocked"]
    Z["Quality result history<br/>run/snapshot/as-of"]
    P["Versioned release gate"]
    R["Incident + remediation<br/>backfill/replay"]
    E --> Q
    I --> V --> Q
    K --> Q
    X --> Q
    A --> Q
    Q --> Z --> P
    P -->|"HOLD"| R
    R -->|"new authoritative snapshot"| V
```

**Đừng đặt mọi thứ trong một Java HashMap hay một SQL view duy nhất** nếu source có nhiều workers, retries hoặc distributed partitions. Phải bảo vệ replay, current view, snapshot consistency và kết quả chấm bằng lưu trữ bền vững.

### 11.2. Durable uniqueness ở database

Với bảng **current authoritative order headers** và contract một order per tenant/order number, có thể đặt:

```sql
CREATE TABLE current_order_claim (
    tenant_id text NOT NULL,
    canonical_order_no text NOT NULL,
    source_order_uid text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (tenant_id,canonical_order_no),
    UNIQUE (tenant_id,source_order_uid),
    CHECK (canonical_order_no <> '')
);
```

Đây là **DDL minh họa, không chạy trong bài**. Nếu A02 và A04 cùng `A/ORD-002`, `PRIMARY KEY` ngăn hai claims ở cùng current table, nhưng **không tự giải quyết ai đúng**. Cần staging/quarantine và durable collision-case ledger; `ON CONFLICT DO NOTHING` một mình sẽ im lặng bỏ event và che duplicate nếu không kiểm existing owner.

### 11.3. Transactional claim và concurrency

Hai consumers W1/W2 có thể cùng thấy `A/ORD-002` chưa có trong local maps:

```text
W1 receives A02 → tries claim A/ORD-002
W2 receives A04 → tries claim A/ORD-002
W1 succeeds claim
W2 gets durable conflict
W2 must record A02/A04 collision + quarantine
```

Một unique index trong DB bảo vệ atomic key claim ở boundary của DB, nhưng source data vẫn phải được bảo quản khi write bị reject. Cần:

1. Idempotency key cho physical receipt/source event version.
2. Unique claim đúng business scope.
3. Transaction/revision fence để A05/v1 đến muộn không ghi đè v2.
4. Collision event + outbox trong durable transaction.
5. ACK broker **sau** commit và replay idempotent.
6. Batch full-snapshot reconciliation để phát hiện dữ liệu đã lọt qua các đường ghi khác.

`ConcurrentHashMap` chỉ giúp threads cùng một JVM; không bảo vệ uniqueness giữa service instances hoặc cross-partition ingestion.

### 11.4. CDC revisions, deletes và corrections

Một payment adjustment hoặc order correction có thể đến muộn:

- `A05/v2` giữ key `ORD-005`, amount80→90. Current amount +10 nhưng **không tăng order count**.
- Nếu A05/v3 thay key `ORD-005→ORD-999`, đó là **immutable-key violation** trừ khi source có approved rekey contract.
- Nếu một order bị tombstone, việc giải phóng business key tùy reuse policy; không mặc định xóa current rồi cấp lại ngay.
- Nếu B06 đến sau10:15, current source coverage có thể tăng; historical R1 tại10:15 vẫn ghi thiếu B06.
- Nếu B03 được sửa customer C99→C03, reference match có thể đạt10/10 trong snapshot mới, nhưng payment diff10 còn nguyên nếu chưa có correction khác.
- Nếu source event chuyển business window, phải reconcile old/new windows, retract old contributions và lưu lineage.

Với metrics phát hành, **current view có thể upsert/retract**, nhưng **historical as-of evidence không được xóa mù**.

### 11.5. Lịch, watermark và data finality

Một source có thể phát late data hoặc out-of-order. `as_of` của DQ evaluation khác event-time watermark của streaming runtime. Cần:

- Source manifest finality (đã kỳ vọng những UIDs nào?).
- Source commit offset/LSN và transaction visibility.
- Event-time window và permitted lateness policy.
- Reference/payment snapshots có effective/commit times tương thích.
- Idleness handling nếu source partitions ngừng gửi.
- Deadline của quality evaluator và consumer publication.

**Một nguồn có latest event mới không chứng minh các IDs trước đó đủ.** Và một watermark đã tiến không tự chứng minh mọi source/customer/payment references hợp lệ; expected manifest và DQ controls vẫn cần thiết.

### 11.6. Khi hệ thống không có expected source IDs

Nhiều sources chỉ công bố `expected_count` hoặc control total, không liệt kê event IDs. Khi đó:

- So observed count với signed expected count để phát hiện mismatch, nhưng không thể chỉ ra **chính xác UID B06** nếu producer không cung cấp identities/partitions.
- Cần thêm source offsets, partition counts, reconciliation manifests hoặc heartbeat checkpoints để điều tra gaps.
- Tránh suy ra expected từ observed `COUNT(*)`.
- Với business event volume thật sự bằng0, cần **empty manifest** có authority để không gán sai missing.

Trong bài ta có expected UID set để minh họa anti-join chi tiết; production có thể cần thiết kế control plane mới trước khi chốt completeness target.

### 11.7. Hiệu năng cho dữ liệu lớn

| Rủi ro | Giải pháp | Kiểm đúng đắn |
|---|---|---|
| Millions of receipts và retries | Partition/prune theo source, tenant, window, source snapshot; incremental canonicalization. | Không lọc mất late/backfill records hợp lệ. |
| Cross-shard duplicate keys | Repartition by canonical business key hoặc durable shared key registry. | Exact group member parity, không cộng local distinct sai. |
| Heavy reference joins | Reference keyed/snapshot-indexed join, caching theo version. | No one-to-many fan-out, no stale customer master. |
| Multiple captures/refunds | Payment event ledger + source-authoritative net settlement aggregation. | Currency, status, source order UID join. |
| Frequent DQ evaluations | Versioned materialized rule states, idempotent increments/retractions. | Re-run full golden oracle, source coverage parity. |
| SQL plan regressions | `EXPLAIN (ANALYZE,BUFFERS)` có load budget, index/partition tests. | Nếu nhanh hơn nhưng bỏ B06 thì **FAIL** correctness. |
| Memory pressure Java workers | Bounded batches/state stores, streaming iterator, backpressure. | Identity/member evidence vẫn đủ, không dùng approximate PASS. |

**Không dùng `HashSet/order_no` ở từng worker rồi cộng `COUNT(DISTINCT)` của các workers** nếu cùng business key có thể rơi vào hai partitions. Global uniqueness phải được kiểm ở đúng scope.

### 11.8. Operational result storage

Một record quality evidence nên có:

```text
evaluation_id,run_id,rule_id,rule_version
tenant_id,data_product,entity_grain
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
manifest_id,manifest_finalized_at,as_of,window_start,end
expected_n,observed_n,assessed_n,invalid_n
violation_unit,violation_member_refs
business_key_components,normalization_version
raw_receipt_n,event_version_n,verified_retry_n
current_entity_n,source_missing_uids_ref
quality_outcome,execution_state,root_cause
publication_state,decision_owner,exception_ref
attempt_id,attempt_status,committed_at,evidence_ref
```

Một source/tenant sensitive value có thể được bảo vệ qua restricted refs; đừng phơi payment identifiers hoặc customer PII trong pager dashboards. Lịch sử decisions cần đủ để consumers hiểu tại sao một dataset từng HOLD và khi nào được backfill/release.

## 12. Runbook xử lý tình huống tích hợp: tìm nguyên nhân trước khi sửa

### 12.1. Nguyên tắc triage khi nhiều quy tắc cùng đỏ

Trong fixture có ít nhất sáu nhóm vấn đề:

1. **B06 missing** theo expected manifest.
2. **A03 NULL customer ID**.
3. **A06 amount âm**.
4. **B03 customer C99 không match reference**.
5. **A02/A04 trùng business order number trong tenant A**.
6. **B03 paid capture lệch10**; đồng thời tenant B **stale 40 phút**.

Tất cả có thể gây **HOLD**, nhưng không phải cùng một root cause. Không mở một ticket “quality thấp” rồi yêu cầu một đội tự sửa tất cả. Dùng **run-level parent incident** liên kết từng typed finding; mỗi finding có owner, evidence, consumer impact và quy trình phục hồi.

### 12.2. B06 missing: source completeness

**Evidence:**

```text
manifest MAN-S1,final=true
expected B01..B06
current source snapshot ORD-S1 observed B01..B05
missing=B06,coverage_B=5/6=83.33%
overall source presence=11/12=91.67%
```

**Runbook:**

1. Verify manifest version, producer commit cutoff, source tenants và business window.
2. Tra source event/CDC offset hoặc API request log cho B06. Bản ghi có thể chưa được producer tạo, đang nằm trong broker, bị parser reject hoặc ở quarantine.
3. Phân biệt **producer not emitted** và **ingestion lost** trước khi quy trách nhiệm.
4. Không cộng physical retries của A02/B03 để làm source count đủ.
5. HOLD release; nếu có thể, quarantine tenant B/affected consumer scope.
6. Khi B06 được backfill, giữ actual commit/ingest timestamp và tạo **new snapshot R2**.
7. Re-evaluate required customer, amount, business key, payment status và freshness cho B06; không tự cho PASS sau khi chỉ thấy row xuất hiện.
8. Reconcile data đã phát hành downstream, giữ historical R1 missing evidence.

Nếu manifest không đáng tin, trạng thái đúng là `UNKNOWN_EXPECTED/NOT_EVALUATED` thay vì cố tìm B06 bằng dữ liệu đã nhận.

### 12.3. A03 customer NULL: required CDE missing

`A03.customer_id=NULL` là **proven field completeness failure**:

- Đối chiếu source payload, serializer, schema transformation và CDC change event.
- Kiểm business có cho phép anonymous guest order không. **Trong case này hợp đồng nói không**, nên đây là lỗi.
- Nếu guest checkout hợp lệ ở domain thật, cần business rule mới, không “điền customer mặc định” để qua test.
- Source owner tạo authorized correction/revision, giữ original evidence và expected UID.
- Re-evaluate `R02`; `R04` chỉ đánh giá reference sau khi có non-null customer ID.

Không tự suy `NULL` bằng0 hay một customer record “UNKNOWN” chung rồi coi đã đầy đủ. Một giá trị được điền nhưng không chính xác có thể biến completeness issue thành accuracy issue.

### 12.4. A06 amount âm: validity và xử lý nghiệp vụ

`A06.amount=-10` là **proven rule violation** của contract `amount>0` đối với order header.

1. Kiểm đây là **order amount** hay **refund/credit note** bị phân loại nhầm schema.
2. Kiểm currency, discount, tax, rounding và sign convention.
3. Nếu refund hợp lệ, nó cần thuộc **refund entity/grain**, không làm đổi contract order header tùy tiện.
4. Nếu source order sai, sửa bằng authoritative revision, không overwrite current DQ history.
5. Khi có correction, kiểm amount positive, payment status, current total và consumer reconciliation.

Điểm quan trọng: `amount>0` là **validity**; amount100 thay vì110 vẫn qua validity nhưng có thể sai **accuracy**. Do đó R03 không thay R07/payment reconciliation hoặc một pricing source-of-truth check.

### 12.5. A02/A04 trùng business order number

```text
BusinessKey(A,ORD-002)
  A02 (source UID A02,amount200,PAID)
  A04 (source UID A04,amount250,PAID)
```

Hai orders có **independent source UIDs**; chúng **không** là retry hay revision. 

1. Giữ cả A02/A04 và payment links P-A02/P-A04.
2. Kiểm order domain có cấp trùng số, hai thực thể khác nhau dùng chung mã, hay source migration tạo aliases.
3. Không join payments theo `ORD-002` vì sẽ khiến hai captures có thể bị ghép chéo.
4. Không chọn `MAX(amount)` hoặc `MAX(ingested_at)` để xóa một order.
5. Tìm source-of-truth, approvals và downstream references; nếu cần rekey/merge, version hóa correction.
6. Replay exact affected keys, kiểm current uniqueness và consumer FK/aggregates.

Nếu tạo sửa chữa không có thẩm quyền, bạn có thể làm dashboard xanh nhưng làm sai **tổng tiền và số đơn thật**.

### 12.6. B03 customer reference C99 không tồn tại

`B03.customer_id=C99` là **non-null**, nên không vi phạm R02. Nhưng `C99` không có trong **tenant B/REF-S1**, nên **R04 FAIL**:

1. Xác minh source key, tenant scope, reference snapshot effective/commit time và authority.
2. Kiểm reference có missing CDC row, authorization filter, alias mapping hay bản ghi customer đã bị merge/delete.
3. Nếu reference final theo đúng policy và C99 thật sự không tồn tại, mở source customer-id integrity issue.
4. Nếu reference chưa final/lookup HTTP503, đánh **NOT_EVALUATED_REFERENCE** thay vì invalid customer giả.
5. Khi sửa, ghi approved correction/mapping và re-evaluate với matched reference snapshot.

Không dùng reference của tenant A để “cứu” B03 nếu tenant mapping chưa được doanh nghiệp xác nhận.

### 12.7. B03 payment mismatch

```text
Order B03   amount=330 VND
Capture     amount=320 VND
Difference  =10 VND (synthetic units)
```

1. Kiểm payment capture ID, merchant, source order UID, status và settlement snapshot `PAY-S1`.
2. Xác minh giả định **one full capture per PAID order**, không có refunds/fees/partial captures.
3. Kiểm authorized order revision và payment gateway settlement log.
4. Giữ chính xác mismatch10; không tự cho discrepancy do two currencies khi cả hai VND.
5. Phân biệt **order pricing wrong** với **capture shortfall** bằng source truth.
6. Khi có signed correction, re-evaluate R07 và các aggregate affected.

R06 capture presence `5/5 PASS` **không** làm R07 amount match `4/5 FAIL` trở thành PASS. Presence và reconciliation là hai dimensions khác nhau.

### 12.8. Freshness tenant B và source completeness

Tại10:15, latest visible event của B là B05 at09:35, age40 phút. Threshold30 phút ⇒ FAIL. A latest09:55, age20 ⇒ PASS.

Tuy nhiên:

- B freshness FAIL **không chứng minh** B06 có event_ts bao nhiêu, vì B06 chưa đến.
- A freshness PASS **không chứng minh** A có đầy đủ customer/amount/business-key correctness.
- Một replay of old B05 lúc10:14 có thể làm `MAX(ingested_at)` trông mới nhưng `MAX(event_ts)` vẫn09:35.
- Source source-event clock lệch về tương lai cần `INVALID_FUTURE_EVENT_TS` và clock-skew policy, không biến age âm thành PASS.

Monitor **event age, canonical ingestion age, expected-source coverage và watermark/heartbeat** riêng. Nếu B06 đến muộn, ghi lịch sử deadline breach và re-evaluate.

### 12.9. Khi reference/payment snapshot chưa sẵn

Golden giả định `REF-S1` và `PAY-S1` final. Nếu production không có:

```text
customer ref unavailable
  → R04 NOT_EVALUATED_DEPENDENCY / HOLD

payment service times out
  → R06/R07 NOT_EVALUATED_INFRA or dependency

source manifest missing
  → R01 UNKNOWN_EXPECTED / NOT_EVALUATED
  → R02/R03/R05 cannot claim full-source PASS
```

**Không thay missing reference bằng empty table** rồi báo mọi customer ID invalid. Không `COALESCE(payment_amount,0)` khi target chưa final rồi kết luận tất cả tiền mismatch. Retry có giới hạn cho lỗi tạm thời; chờ readiness signal cho snapshot chưa final.

### 12.10. Khi một fix làm metric cải thiện nhưng các lỗi khác còn

Giả sử:

1. B06 được backfill đúng, source coverage tăng12/12.
2. B03 customer ID được sửa thành C03, reference match cải thiện.
3. Payment B03 vẫn320 vs order330.
4. A02/A04 vẫn trùng key, A03 còn NULL và A06 còn−10.

**Publication vẫn HOLD**. Một rule cải thiện không thay verdict các rule còn lỗi. Cần snapshots/cutoffs tương thích và giữ historical evaluations để biết tiến độ remediation.

### 12.11. Evidence cho postmortem

```text
incident_id,parent_run_id,first_detected_at
source_system,tenant_id,data_product,affected_consumer
manifest_id,expected_ids_ref,source_snapshot_id
reference_snapshot_id,payment_snapshot_id,as_of
rule_id,rule_version,normalization_version
actual numerator,denominator,threshold,metric_unit
source_event_id,source_revision,physical_receipt_ref
business_key,duplicate_member_refs
violation_reason,payload_digest,reference_lookup_ref
payment_capture_uid,amount_diff,currency
owner_team,triage_category,root_cause_evidence
repair_source_commit,replay_run_id,approved_exception_ref
historical_outcome,current_outcome,consumer_ack
```

**Không đóng incident chỉ vì một query cuối cùng trả0 violations**. Phải kiểm source presence, đúng CDE rules, evidence of authoritative correction và consumer reconciliation.

## 13. Các sai lầm đặc trưng khi xác định khóa, CDE và mục tiêu

### 13.1. Lấy database primary key làm business key

Hai rows có `row_id` khác nhau vẫn có thể cùng `(tenant,order_no)`. Surrogate ID bảo vệ lưu trữ chứ không chứng minh dữ liệu nghiệp vụ không trùng. Cần định nghĩa grain và uniqueness theo business contract.

### 13.2. Bỏ tenant khỏi business key

`A/ORD-001` và `B/ORD-001` là hai orders hợp lệ. Group chỉ theo `order_no` tạo false positives. Business key phải có đủ namespace/legal entity/fiscal period nếu domain yêu cầu.

### 13.3. Thêm amount/status vào khóa bất biến

A02/A04 có amounts200/250, nếu dùng `(tenant,order_no,amount)` sẽ lọt qua duplicate. Một revision amount80→90 của A05 cũng có thể tạo một “đối tượng mới” giả. Immutable identity không phải toàn payload.

### 13.4. Gọi receipt retry là thêm một đơn

`r13` và `r14` là exact repeats của A02/B03 source versions. Nếu đếm14 physical rows như14 current orders, mọi numerators/denominators có thể bị sai, nhất là doanh thu và uniqueness.

### 13.5. Coi A05/v1 và v2 là hai current orders

Chỉ A05/v2 amount90 là authoritative current theo source revision contract; v1 amount80 thuộc history. Đếm cả hai tạo false duplicate/key count hoặc tổng amount sai.

### 13.6. Xóa duplicate trước khi đo

`Map.put(businessKey,order)` hoặc `DISTINCT ON (tenant,order_no)` có thể âm thầm bỏ A02/A04, làm group count0. Phải ghi collision evidence trước resolution.

### 13.7. Join payment bằng order number

A02/A04 cùng ORD-002 nhưng là hai source orders khác nhau. Payment join theo order number nhân rows hoặc gắn nhầm capture; dùng stable `(tenant,source_order_uid)` trong fixture.

### 13.8. Không xác nhận snapshot/customer reference final

B03/C99 unmatched chỉ là data finding đáng tin nếu reference `REF-S1` final, đúng tenant/as-of và không có access filter sai. Reference service không chạy được không chứng minh C99 không tồn tại.

### 13.9. Dùng một denominator cho mọi CDE

Customer-required `10/11`, reference `9/10`, paid amount match `4/5`, source presence `11/12` có **population khác nhau**. Gộp tất cả thành `(10+9+4+11)/(11+10+5+12)` không tạo một quality score có ý nghĩa nếu không có composite policy được duyệt.

### 13.10. Dùng `COUNT(*)=0` khi manifest chưa có để báo 100%

Nếu producer không gửi gì và expected manifest cũng chưa final, `0/0` không phải PASS. Ghi `UNKNOWN_EXPECTED/NOT_EVALUATED`, kiểm orchestrator/producer readiness.

### 13.11. Coi format hợp lệ là accuracy đúng

`ORD-002` đúng regex nhưng bị trùng. Amount330 dương nhưng lệch capture320. C99 có định dạng khách hàng nhưng không trong master. Validity kiểm cú pháp/giá trị cho phép, không thay uniqueness/accuracy/consistency.

### 13.12. Coi event mới nhất là proof đủ dữ liệu

A latest event09:55 còn mới tại10:15, nhưng A03 null, A06 invalid và A02/A04 duplicate. `MAX(event_ts)` chỉ trả độ mới một phần source content; không thay expected UID completeness hoặc CDE rules.

### 13.13. Dùng `MAX(ingested_at)` để đo tuổi business event

Một retry cũ có thể được ingest gần hiện tại, làm ingestion age nhỏ dù event age lớn. Phân biệt `last_raw_receipt_at,last_new_canonical_event_at,last_valid_event_ts`.

### 13.14. Coi payment capture presence là amount match

R06 PASS5/5, R07 FAIL4/5. Một capture có thể hiện diện nhưng sai tiền. Cần separate controls cho identity, presence, amount, currency và approved settlement rules.

### 13.15. Lấy current sum làm doanh thu hợp lệ

`current orders total=2530` gồm NEW orders và negative A06. Đây không phải PAID revenue. `paid order amount=1030` chưa tự là settled revenue vì capture sum1020. Chỉ báo financial revenue sau khi business accounting recognition/settlement policy xác định.

### 13.16. Normalization quá mạnh

Bỏ dấu gạch nối hoặc Unicode compatibility folding không được duyệt có thể gộp hai mã hợp lệ khác nhau. Dùng normalization version có tests; SQL `UPPER(BTRIM)` và Java `strip/ROOT` chỉ parity trong ASCII fixture.

### 13.17. Không phân biệt đánh giá subset và toàn nguồn

R06 PASS observed paid5/5 nhưng B06 unknown. Nếu tuyên “tất cả expected PAID orders đều có capture”, có thể false green. Một **verified DATA_FAIL** trong subset đủ chặn zero-tolerance gate, nhưng **PASS toàn population** đòi full source evidence.

### 13.18. Average quality scores che rủi ro P0

Một product có9 rules đạt và1 payment mismatch vẫn có thể cần HOLD. Không được đặt “score90%” rồi cho release theo average nếu settlement mismatch thuộc P0 zero-tolerance.

### 13.19. Đặt targets không dựa business impact

Một CDE có thể cần target100% dù data hiện tại90%; ngược lại optional label có thể chấp nhận missing. Chọn thresholds dựa on consequences, consumer SLAs, source capability và explicit acceptance; không chỉ copy con số phổ biến từ dashboard.

### 13.20. Job không chạy nhưng findings rỗng

Nếu evaluator SQL/Java bị timeout hoặc scheduler không khởi chạy, có thể không có row failures. Điều đó không chứng minh dữ liệu sạch. Expected evaluations/attempt ledger/watchdog phải độc lập, phân loại `NOT_EVALUATED_INFRA` và gate HOLD.

### 13.21. Không lưu evidence lineage khi sửa dữ liệu

Backfill B06 rồi overwrite history sẽ làm mất trạng thái R1 và thời điểm consumer từng thấy thiếu source. Giữ revisioned results, true ingest/commit timestamps, approvals và replay links.

### 13.22. Không xem access/privacy trong CDE design

Khóa khách hàng và payment references có thể nhạy cảm. Nếu dump raw payload vào logs để kiểm evidence, bạn có thể tạo thêm rủi ro. Dùng restricted audit store, masking, tenant isolation và role-based approval.

## 14. Bài thực hành tổng hợp

Các bài 1–9 dùng đúng **snapshot MAN-S1 / ORD-S1 / PAY-S1 / REF-S1** tại `as_of=2026-12-09T10:15:00Z`. Các thay đổi trong một bài là **biến thể độc lập**, không tích lũy sang bài khác. Bài 10 là tình huống thiết kế production. Khi trả lời, người học phải phân biệt *physical receipt, event version, current logical order, business key, payment capture, expected source identity*.

### Bài 1 — Đặt đúng grain và khóa

1. Xác định grain của order headers, order versions, raw receipts, order lines, payments và customer reference.
2. Viết composite source identity của A02 và A05/v2.
3. Viết order-header business key đúng theo case; vì sao phải có tenant?
4. A/ORD-001 và B/ORD-001 có trùng nghiệp vụ không theo hợp đồng hiện tại?
5. Vì sao A02 và A04 được xem là business-key collision?
6. A05/v1 và A05/v2 có tạo duplicate group mới không?
7. Vì sao `(tenant,order_no,amount)` là khóa sai cho order header của case?
8. Một order có3 lines, line-level uniqueness key nên thêm gì?
9. Payment capture cần key nào và phải join về order bằng trường nào?
10. Nếu ERP và API cùng mô tả một order, cần bằng chứng gì trước khi gộp entities?

### Bài 2 — Xếp hạng CDE và xác định owner

1. Theo rubric `I×E×L`, tính score của order business key khi I5,E5,L3.
2. Tính score customer ID khi I5,E4,L3.
3. Tính score amount/currency khi I5,E5,L2.
4. Vì sao score cao không có nghĩa chất lượng trường ấy hiện tại thấp?
5. `optional_display_label` có score4 có thể vẫn có required schema check không?
6. Nếu payment amount đúng định dạng số dương, có thể kết luận business accuracy không?
7. Ai nên ký business-key scope và tái sử dụng số đơn?
8. Ai chịu trách nhiệm xác nhận `REF-S1` final/authority?
9. Ai quyết định sửa order330→320 hay capture320→330?
10. Với customer ID, liệt kê ba loại metadata privacy/audit cần ghi.

### Bài 3 — Phân tầng receipts, revisions, current và source presence

1. Có bao nhiêu expected source IDs mỗi tenant và toàn bộ?
2. Liệt kê exactly một expected UID chưa đến.
3. Đếm raw order receipts, verified retries và versioned source rows.
4. Có bao nhiêu superseded revisions? Tên version nào?
5. Có bao nhiêu current logical orders? A/B mỗi tenant bao nhiêu?
6. Tính source coverage toàn nguồn và tenant B.
7. Vì sao `raw receipts=14` không phải source coverage `14/12`?
8. Tính current order amount tổng A, B và toàn bộ.
9. Tính raw order amount tổng và chênh lệch với current.
10. Vì sao không được coi toàn bộ chênh lệch raw−current là business duplicates?

### Bài 4 — Chỉ số CDE và đúng mẫu số

1. Tính CustomerRequiredCoverage và witness ID.
2. Tính PositiveAmountRate và witness ID.
3. Tính ReferenceMatchRate với đúng denominator; tại sao A03 không nằm trong phép chia đó?
4. Tính distinct scoped business keys, duplicate groups, affected và extra occurrences.
5. Tính ExtraOccurrenceRate trên current eligible orders.
6. R02 có 10/11, R01 có 11/12. Có được gọi cả hai là “completeness” theo cùng mẫu số không?
7. Nếu B06 chưa đến, tính khoảng có thể có của full missing-customer count trên12 expected.
8. Tính khoảng có thể có của full amount-invalid count trên12 expected.
9. Với `customer_id=C99`, field required PASS hay FAIL? Reference rule PASS hay FAIL?
10. Nếu business contract cho guest checkout, cần thay đổi gì trước khi coi A03 hợp lệ?

### Bài 5 — Thực hành SQL và canonicalization

1. Vì sao `expected` CTE phải xuất phát từ manifest, không từ `originals`?
2. Một `INNER JOIN expected→current` sẽ bỏ qua lỗi nào?
3. Phân biệt `SourceVersionKey` và `BusinessKey` theo SQL grouping.
4. Vì sao `COUNT(*)` trên raw dễ nhân amount và event counts?
5. `DISTINCT ON (tenant,order_no)` trước khi đo R05 có nguy cơ gì?
6. Vai trò của `ROW_NUMBER ORDER BY revision DESC` đối với A05?
7. Nếu same UID/revision có payload khác nhau, có được chọn earliest receipt và tiếp tục PASS không?
8. Nếu source revision A05/v3 đổi orderNo sang ORD-999, quality outcome nào phù hợp?
9. Vì sao `COUNT(DISTINCT ROW(...))` trong SQL cần hiểu equality/NULL/canonicalization?
10. Kể ba cải tiến cần có khi áp SQL ví dụ lên CDC production lớn.

### Bài 6 — Payment reconciliation

1. Liệt kê đúng năm observed PAID source order UIDs.
2. Có bao nhiêu physical payment receipts và canonical captures? Vì sao?
3. Tính paid order amount tổng.
4. Tính captured amount tổng.
5. Khoản nào lệch, amount diff là bao nhiêu?
6. Tính PaidCapturePresence và PaidAmountMatchRate.
7. Vì sao R06 có thể PASS nhưng R07 FAIL?
8. Nếu join payment theo `order_no` thay `source_order_uid`, A02/A04 gây lỗi gì?
9. Nếu một đơn có hai partial captures hợp lệ, rule R06/R07 phải thay đổi thế nào?
10. Nếu payment snapshot chưa final, có được thay capture missing bằng0 rồi FAIL reconciliation không?

### Bài 7 — Freshness, source manifest và timing

1. Tính latest event time của tenant A và age ở10:15.
2. Tính latest event time của tenant B và age ở10:15.
3. Với target≤30 phút, source nào đạt và source nào không?
4. Tại sao source A PASS freshness vẫn có các CDE FAIL?
5. B06 missing có thể kết luận event_ts của B06 bằng bao nhiêu không?
6. Một physical retry của B05 lúc10:14 ảnh hưởng `MAX(ingested_at)` và `MAX(event_ts)` thế nào?
7. Nếu source event_ts nằm trong tương lai đáng kể, có nên tính freshness age âm thành PASS?
8. Nếu manifest MAN-S1 chưa final, có thể công bố source coverage 11/12 như một chứng cứ cuối cùng không?
9. Nếu source window chưa đến deadline, missing expected event nên là MISSING_DUE hay PENDING?
10. Khi B06 backfill sau as-of10:15, kết quả lịch sử R1 và current R2 nên khác nhau thế nào?

### Bài 8 — Java 17 và exact oracle

1. Vì sao các `record` SourceIdentity,SourceVersionKey,BusinessKey phải tách nhau?
2. `canonicalizeOrders` gộp r13 và r14 như thế nào?
3. Vì sao current A05 phải là revision2 amount90?
4. `businessKey` trong Java phải dùng `Locale.ROOT` để làm gì?
5. Oracle nào bắt lỗi thuật toán chọn A05/v1 nhưng vẫn count11?
6. Oracle nào bắt lỗi mất tenant scope nhưng duplicate group count vẫn1?
7. Nếu r15 có A02/v1 amount999, expect exception nào?
8. Nếu A05/v3 đổi order number, expect exception nào?
9. Nếu cùng provider payment ID có payload captured amount999 thay vì320, expect gì?
10. Vì sao chương trình cố định `AS_OF` thay vì dùng `Instant.now()`?

### Bài 9 — Quality gates, xử lý sự cố và cải tiến

1. Những rules P0 nào đang FAIL trên golden snapshot?
2. R06 PASS observed PAID5/5 có đủ phát hành toàn nguồn không? Vì sao?
3. Nếu vừa có proven DATA_FAIL vừa thiếu source B06, nên báo mấy loại vấn đề?
4. Ai nên điều tra A02/A04 collision và tại sao không chọn MAX(amount)?
5. B03 reference C99 chưa match và payment diff10: có thể tự cho payment sai chắc chắn không?
6. Nếu customer service timeout, quality status của R04 nên là gì?
7. Nếu DQ evaluator không chạy, bảng findings rỗng có phải quality PASS không?
8. Một fix chỉ khôi phục B06, nhưng A03/A06/B03 chưa sửa: release decision gì?
9. Một exception P0 cần metadata và authority gì?
10. Nêu ít nhất năm regression gates trước khi rollout SQL/Java detector mới.

### Bài 10 — Thiết kế chương trình DATA_QUALITY production

Một doanh nghiệp vận hành order APIs, ERP CDC, customer master và payment gateway. Dữ liệu có multiple tenants, partial refunds, nhiều capture, idempotent retries, order revisions và delayed source manifests. Hãy:

1. Định nghĩa order/payment/customer **grains và identities** với cross-source mapping.
2. Đề xuất schema expected manifest và commit/snapshot cutoff.
3. Lập ít nhất **8 CDEs** với impact, owner, privacy classification và downstream consumers.
4. Viết **10 rule contracts** có numerator/denominator, threshold, scope, frequency và criticality.
5. Phác thảo SQL canonicalization, source coverage anti-join và global business-key grouping.
6. Phác thảo Java value objects và negative tests cho same-version payload/rekey.
7. Thiết kế payment reconciliation cho captures/refunds/fees và multi-currency.
8. Đề xuất quality gate phân biệt DATA_FAIL, PARTIAL, NOT_EVALUATED_INFRA và dependency.
9. Liệt kê ít nhất **20 audit/lineage fields** và các SLI/SLO theo production.
10. Thiết kế runbook, canary, shadow rollout và stop/rollback triggers nếu optimizer làm mất dữ liệu hoặc đổi meaning of metrics.

### 14.11. Gợi ý tiêu chí chấm 100 điểm

| Hạng mục | Trọng số | Đạt tối đa khi |
|---|---:|---|
| Grain và business keys | **20** | Không nhầm source UID, version, receipt, order no, tenant và payment identity; nêu immutability/rekey. |
| CDE selection & ownership | **15** | Business impact rõ, owner/references, privacy và ưu tiên có căn cứ. |
| Quality metrics & thresholds | **20** | Six dimensions có exact numerator/denominator, scope, as-of, severity và gates. |
| Golden calculations/evidence | **20** | Tất cả counts/amounts/IDs đúng, không che B06 hoặc A02/A04. |
| SQL/Java implementation | **15** | Canonicalization, joins, negative tests, source snapshot, correct group membership. |
| Operations, remediation, audit | **10** | HOLD đúng, owner routing, backfill, historical evidence và consumer reconciliation. |
| **Tổng** | **100** | Correctness và business meaning đi trước tốc độ code. |

Người học có thể tự giải trước khi xem lời giải ở mục15. Khi một code path trả đúng tổng count nhưng sai **member IDs, scope hoặc denominator**, không nên chấm đạt phần correctness.

## 15. Đáp án và lời giải có đối chiếu

### 15.1. Bài 1 — Grain và khóa

1. **Order header current:** một order source UID còn hiệu lực mỗi tenant; **order version:** `(tenant,source_order_uid,revision)`; **raw receipt:** một lần delivery; **order line:** `(tenant,source_order_uid,line_uid)`; **payment capture:** một provider capture business key; **customer reference:** một `(tenant,customer_id,reference_snapshot)`.
2. A02 source identity là `(A,A02)`; A05/v2 version identity là `((A,A05),revision=2)`. Source revision không nằm trong logical identity dùng đếm current orders.
3. Business key là `(tenant_id,canonical_order_no)`, ví dụ `(A,ORD-002)`; tenant phân biệt namespaces và ngăn false duplicate giữa A/ORD-001 và B/ORD-001.
4. **Không** theo contract case: A và B có order number namespaces độc lập.
5. A02 và A04 là **hai source order UIDs độc lập** nhưng cùng `(A,ORD-002)`, vì vậy tạo một **business-key collision group** size2.
6. **Không.** A05/v1 và v2 là hai revisions của một source order; current chỉ v2 amount90, same business key.
7. Amount mutable, làm thay đổi identity khi sửa; đồng thời A02/A04 amounts200/250 bị tách key và collision biến mất. Status cũng tương tự.
8. Line-level key có `line_uid` hoặc `line_number` theo domain, ví dụ `(tenant,source_order_uid,line_uid)`. Ba lines của một order không là ba duplicate headers.
9. Payment business key theo `(provider,merchant_account,provider_payment_id)`; join order bằng `(tenant,source_order_uid)`. Payment UID có thể dùng làm source identity theo contract, nhưng không lấy `order_no` làm provider transaction identity.
10. Cần system-of-record/global identity mapping, source LSN/revisions, tenant/legal entity scope, effective time và approved reconciliation evidence; giống chuỗi ID không đủ tự gộp.

### 15.2. Bài 2 — CDE score, trách nhiệm và accuracy

\[
\begin{aligned}
\mathrm{OrderKeyScore}&=5\times5\times3=\boxed{75},\\
\mathrm{CustomerIDScore}&=5\times4\times3=\boxed{60},\\
\mathrm{AmountCurrencyScore}&=5\times5\times2=\boxed{50}.
\end{aligned}
\]

**Score này đo mức ưu tiên rủi ro dự kiến**, không đo mức độ sạch hiện tại. Một field có score75 vẫn có thể đạt100% ở production; một optional field score4 vẫn có thể cần required/schema validity rule nếu hợp đồng UI yêu cầu.

Payment amount dương/đúng kiểu **không** chứng minh amount đã thu chính xác; cần payment settlement/source authority, currency, fees, refunds và order pricing context. Rule `amount>0` là **validity**, không phải accuracy.

- **Order domain owner/data steward** ký identity scope, immutability, number reuse/rekey.
- **Customer domain owner** chịu trách nhiệm reference truth, `REF-S1` final và thời gian hiệu lực.
- **Finance/payments+order owner** quyết định correction amount nào authoritative, có approvals, không để Java worker tự sửa.
- Metadata privacy tối thiểu: **data classification**, **access/tenant scope**, **retention/audit provenance**; thêm masking/encryption và legal processing basis nếu applicable theo chính sách.

### 15.3. Bài 3 — Raw→versions→current và số tiền

| Metric | Expected | Giải thích |
|---|---:|---|
| Expected source IDs | **12** | A01–A06 (6) + B01–B06 (6). |
| Missing source UID | **B06** | Không có receipt đến cutoff10:15. |
| Raw order receipts | **14** | 12 version records +2 retries. |
| Verified retries | **2** | r13 của A02/v1 và r14 của B03/v1. |
| Distinct source/version tuples | **12** | 11 first versions + A05/v2. |
| Superseded revisions | **1** | A05/v1 amount80. |
| Authoritative current orders | **11** | Tenant A6, tenant B5. |
| Source coverage global | **11/12≈91,67%** | Đếm current source identities, không raw. |
| Source coverage B | **5/6≈83,33%** | B06 missing. |

Raw14 có hai retries và một superseded revision, nên không thể dùng `14/12` làm completeness. Việc `raw14>expected12` không chứng minh source đủ.

Tổng tiền theo grain:

\[
\begin{aligned}
\mathrm{CurrentA}&=100+200+300+250+90-10=\boxed{930},\\
\mathrm{CurrentB}&=150+220+330+400+500=\boxed{1600},\\
\mathrm{CurrentAll}&=\boxed{2530},\\
\mathrm{RawAll}&=2530+80+200+330=\boxed{3140},\\
\mathrm{Raw-Current}&=\boxed{610}.
\end{aligned}
\]

Chênh lệch610 gồm **historical A05/v1 amount80** cộng **transport retry A02 amount200** và **retry B03 amount330**. Nó **không** đo business duplicates A02/A04; hai source orders đó đều còn trong current snapshot và có impacts riêng.

### 15.4. Bài 4 — Exact CDE metrics

1. `CustomerRequiredCoverage=10/11≈90,91%`. Chỉ A03 có `customer_id=NULL`; B03 C99 là non-null nên đi qua required-field rule.
2. `PositiveAmountRate=10/11≈90,91%`. A06 amount−10 là record duy nhất không thỏa `amount>0` trong 11 current orders.
3. Trong **10 non-null customer IDs**, 9 match `REF-S1`, nên `ReferenceMatchRate=9/10=90%`. A03 không có ID để lookup; missing ID được báo ở R02, không đếm thành một invalid foreign key trong denominator non-null.
4. Có **10 distinct scoped business keys** trong 11 current orders; đúng **1 duplicate group A/ORD-002**, members A02/A04, **2 affected,1 extra occurrence**.
5. `ExtraOccurrenceRate=1/11≈9,09%` trên current orders có valid business key; `AffectedRecordRate=2/11≈18,18%`; `DuplicateGroupShare=1/10=10%`. Ba rates khác nhau.
6. R02 là **field completeness on observed source orders** `10/11`. R01 là **source presence against producer expected manifest** `11/12`. Có thể gọi cả hai thuộc dimension completeness, nhưng **khác grain và numerator/denominator**, không thay nhau.
7. Full missing-customer count với B06 chưa thấy có thể **1 hoặc2**; tỷ lệ trên12 expected thuộc `[1/12,2/12]≈[8,33%,16,67%]` nếu B06 là một record cần customer.
8. Full invalid-amount count tương tự **[1,2]**, rate `[8,33%,16,67%]`. Observed-subset invalid count1/11 là một metric khác.
9. `C99` non-null ⇒ **PASS required-field presence**. Nhưng tenant B customer reference final không có C99 ⇒ **FAIL referential integrity**.
10. Nếu guest checkout được doanh nghiệp công nhận, phải **đổi data contract**, định nghĩa customer applicability/guest identity, exception semantics, source owner approval và rule version; không âm thầm điền default C01 hoặc xóa A03 khỏi denominator.

### 15.5. Bài 5 — SQL và source-version canonicalization

1. `expected` phải độc lập từ `MAN-S1`. Nếu xây expected từ rows nhận, B06 biến mất khỏi target population và missing source không thể được phát hiện.
2. `INNER JOIN` bỏ mọi expected row không có current observation, đặc biệt **B06**. `LEFT JOIN expected→current` giữ B06 với observed NULL.
3. `SourceVersionKey=(tenant,source_uid,revision)` dùng để gộp **same-version retries**. `BusinessKey=(tenant,normalized_order_no)` dùng để phát hiện **hai independent current source UIDs cùng business identity**.
4. Raw có A05/v1/v2 và A02/B03 retries; `COUNT(*)` =14 thay vì current11, raw amount3140 thay current2530. Cần collapse exact retries rồi chọn authoritative revision trước khi group CDE.
5. `DISTINCT ON(tenant,order_no)` xóa một member trong A02/A04 mà không lưu collision case, khiến uniqueness rule báo xanh giả.
6. `ROW_NUMBER...ORDER BY revision DESC` chọn **A05/v2 amount90** làm current của UID A05, giữ v1 trong history. Không được chọn bản nhận cuối theo ingestion timestamp nếu source revisions có thẩm quyền.
7. **Không.** Same UID/version payload khác là `SAME_VERSION_PAYLOAD_CONFLICT`, phải HOLD/quarantine và điều tra source authority; earliest arrival không tự là bản đúng.
8. A05/v3 đổi `ORD-005→ORD-999` trái immutable-key contract ⇒ `IMMUTABLE_BUSINESS_KEY_CHANGED`, yêu cầu authorized rekey/alias workflow nếu domain cho phép.
9. `COUNT(DISTINCT ROW(...))` so typed composite payloads và xử lý NULL theo SQL semantics; không tự bảo đảm raw JSON/schema/semantic equality, normalization và source lineage. Cần digest/schema contract và test parity.
10. Ba nhóm cải tiến: **(a)** durable source snapshots/manifest/CDC LSN + tombstone processing; **(b)** partition/index/prune với late-lookback và global business-key grouping; **(c)** protected evidence/identity-conflict quarantine và transactional/inbox-outbox result writes.

### 15.6. Bài 6 — Payment reconciliation

1. Năm observed PAID source UIDs: **A01,A02,A04,B01,B03**. Khóa order UID là join key, không phải order number.
2. Payment có **6 physical receipts** nhưng **5 canonical captures**; `p-r06` là exact retry của P-B03, không tạo khoản thu thứ hai.
3. Paid order amount: `100+200+250+150+330=\boxed{1030}` đơn vị VND giả.
4. Captured amount: `100+200+250+150+320=\boxed{1020}`.
5. B03 mismatch: order330, capture320 ⇒ **order−capture=+10**.
6. `PaidCapturePresence=5/5=100%`; `PaidAmountMatchRate=4/5=80%`.
7. Presence và amount equality khác nhau. B03 có capture nên không thiếu payment, nhưng tiền capture lệch nên không match.
8. `A02` và `A04` đều có order no ORD-002. Join payment theo order no có thể cross-match/tạo nhiều rows, làm sums và status sai. Dùng `(tenant,source_order_uid)`.
9. Nếu nhiều partial captures hợp lệ, `capture_presence` có thể là số PAID orders có ít nhất một capture, còn amount match cần `SUM(eligible captured amounts)−refunds` theo authoritative settlement contract, currency, cutoff và trạng thái. Không `DISTINCT ON order_uid` rồi chọn ngẫu nhiên một capture.
10. **Không.** Snapshot không final => `NOT_EVALUATED_DEPENDENCY`/HOLD. Unknown target amount không phải0; `COALESCE(missing_target,0)` có thể tạo reconciliation mismatch giả.

### 15.7. Bài 7 — Event time, timeliness và expected manifest

1. Latest source event A là A06 at09:55; từ09:55 tới10:15 là **20 phút**, đạt `<=30m`. A06 invalid amount **không làm event envelope/time tự biến mất**; nếu policy freshness chỉ tính business-valid records phải định nghĩa metric riêng.
2. Latest B là B05 at09:35; từ09:35 tới10:15 là **40 phút**, vượt30.
3. A **PASS freshness**, B **FAIL freshness** theo visible event-time rule.
4. Freshness chỉ đo tuổi event mới nhất; A vẫn có A03 thiếu customer, A06 tiền âm và A02/A04 trùng business key.
5. **Không.** B06 không có payload; manifest chỉ cho biết expected UID B06. Không suy event timestamp, customer, amount hay status của bản ghi chưa đến.
6. Retry B05 lúc10:14 làm `MAX(raw ingested_at)` có vẻ rất mới, nhưng latest canonical source event time vẫn `09:35`; freshness age vẫn40 phút.
7. Không. Event timestamp tương lai quá clock-skew policy cần `INVALID_FUTURE_EVENT_TIME`/quarantine; không `max(age,0)` rồi gọi PASS tự động.
8. Không. Nếu MAN-S1 chưa final, `11/12` chỉ là một **preliminary/unknown expected** hoặc theo signed provisional manifest; không công bố full-source completeness chắc chắn.
9. Chưa tới due time thì trạng thái `PENDING_NOT_DUE`, không `MISSING_DUE`. Phải có schedule/grace và `as_of` rõ; trong golden MAN-S1 được giả định final tại10:15 nên B06 thực sự missing.
10. R1 tại10:15 vẫn ghi **B06 missing**. R2 sau backfill có thể ghi B06 observed và metrics mới, đồng thời giữ actual commit/ingestion time, source revision và consumer correction history. Không viết đè R1 thành PASS.

### 15.8. Bài 8 — Java oracle và các lỗi âm tính

1. `SourceIdentity` định danh một logical source order, `SourceVersionKey` định danh từng revision để kiểm exact retries, còn `BusinessKey` định danh số đơn theo hợp đồng tenant. Trộn chúng tạo lỗi đếm/thay thế khác nhau.
2. r13 (A02) và r14 (B03) cùng source identity/version/payload với originals; code xác minh equality, tăng `verifiedRetries`, giữ mỗi event version một lần trong map. Raw receipt count vẫn14.
3. Source revision2 của A05 có thẩm quyền hơn v1 và giữ business key; current amount90. Dùng arrival order có thể sai khi events đến out-of-order.
4. `Locale.ROOT` hạn chế sự phụ thuộc vào default locale khi áp case-insensitive normalization đã được duyệt trong fixture. Trên Unicode và SQL collations vẫn cần parity tests.
5. Oracle về `currentOrderAmount()==2530` và revisionRows12/superseded1 bắt việc chọn v1 amount80; nếu chọn v1, total current giảm10 thành2520 dù count current vẫn11.
6. Oracle so **exact duplicate member evidence** `A/ORD-002[A02,A04]` và distinct scoped keys10, không chỉ duplicate group count1; nếu cross-tenant A/ORD-001+B/ORD-001 bị gộp, group member assertions fail.
7. Same A02/v1 nhưng payload amount999 ⇒ **SAME_VERSION_PAYLOAD_CONFLICT**, không phải verified retry.
8. A05/v3 đổi `ORD-005→ORD-999` ⇒ **IMMUTABLE_BUSINESS_KEY_CHANGED**.
9. Same provider/merchant/payment ID G-B103 nhưng amount999 khác ⇒ **PAYMENT_SAME_KEY_PAYLOAD_CONFLICT**; không im lặng chọn một capture.
10. Cố định `AS_OF` giúp tests tái lập expected visibility/freshness20m/40m và snapshot semantics. Dùng `Instant.now()` khiến state thay theo giờ chạy, không còn golden oracle ổn định.

### 15.9. Bài 9 — Quality gate và khôi phục

1. Theo case policy, **R01 Source presence, R02 Customer required, R03 Amount positive, R04 Customer reference, R05 Order key uniqueness, R07 Paid amount match** đều P0 FAIL. R08/B freshness cũng FAIL theo P1. R06 PASS observed PAID, R09/R10 PASS integrity không che những lỗi khác.
2. **Không.** R06 chỉ chứng minh năm **observed** PAID orders có capture. B06 chưa tới, có thể có status PAID và payment obligation chưa được biết; full source coverage chưa đạt. Global gate còn nhiều P0 violations.
3. Báo **cả DATA_FAIL đã chứng minh** và **SOURCE_INCOMPLETE/PARTIAL evidence coverage**, không chỉ một trạng thái. Một rule FAIL vẫn có thể có `fully_assessed_expected_population=false`.
4. Order domain owner/data steward phải điều tra A02/A04 và source-of-truth; `MAX(amount)` không chứng minh đơn nào là hợp lệ, có thể mất source order/payment references.
5. Không tự khẳng định **payment gateway sai**. Chỉ biết order330 khác capture320. Finance/payments+order owner cần nguồn có thẩm quyền, pricing/settlement context. Reference C99 missing là một issue độc lập có thể cùng root cause hoặc không.
6. Reference lookup timeout hoặc reference snapshot chưa final ⇒ `NOT_EVALUATED_INFRA/DEPENDENCY` phù hợp, violation count unknown; không kết luận B03 invalid từ một lookup không đáng tin.
7. Không. Zero findings khi evaluator không chạy là **không có bằng chứng**, không là PASS. Watchdog phải so expected rule invocations với committed results/attempts.
8. **HOLD**. Khôi phục source completeness một phần chỉ sửa R01; A03/A06/B03 và A02/A04 còn issues P0.
9. Exception cần **scope source/tenant/IDs, rule and policy version, reason/risk, approver authority, consumer notification, expiry, fallback, evidence và audit**. Không rewrite historical DATA_FAIL.
10. Regression gates ít nhất: exact source expected/current counts, source identity/retry/revision oracle, exact duplicate members, field/ref witness IDs, payment sums/difference, freshness as-of, full source manifest coverage, no NOT_EVALUATED→PASS, cross-tenant isolation và tenant privacy/permissions.

### 15.10. Bài 10 — Một bản thiết kế production mẫu

**(1) Grains và identities:** current order grain theo authoritative source UID, order-version grain theo source UID+revision, physical receipt grain theo attempt; cross-source canonical order identity qua approved global mapping. Order business key có tenant/legal entity/fiscal scope theo domain. Order-line key bổ sung line UID; payment key có provider+merchant+providerPaymentID, join order bằng stable source/global UID; customer key tenant+customer ID và effective reference snapshot.

**(2) Expected manifest:** 

```text
manifest_id,producer,tenant_id,data_product
window_start,window_end_exclusive,as_of
expected_source_identity_set_ref,expected_count
partition_offsets_or_control_totals
source_commit_cutoff,manifest_version,finalized_at
schedule_version,calendar_timezone,owner
signature_or_integrity_digest
```

Không lấy expected source population từ observed records. Nếu chỉ có count, thiết kế thêm partition/event ID evidence để truy missing IDs chính xác.

**(3) Tối thiểu tám CDE:**

| CDE | Owner | Rủi ro/kiểm soát |
|---|---|---|
| Order stable UID | Order platform | Identity consistency, version replay. |
| Tenant/legal entity | Domain/security | Isolation, business key scope, ACL. |
| Order business number | Order steward | Uniqueness, validity/immutability. |
| Customer ID | Customer/order owner | Completeness, referential match, privacy. |
| Amount | Finance/order owner | Validity and reconciliation. |
| Currency | Finance/payments owner | Domain/money-unit consistency. |
| Order status | Order operations | Transition constraints and paid obligations. |
| Event time | Producer/SRE | Freshness, valid-time handling. |
| Payment provider ID | Payments owner | Provider+merchant uniqueness. |
| Captured amount | Finance/payments owner | Net settlement/accuracy controls. |

Mỗi CDE register còn cần I/E/L prioritization, privacy classification, downstream consumers và authoritative reference/source.

**(4) Ten rule contracts:** R01–R10 ở mục5 là khung. Production cần:

```text
rule_id,dimension,entity_grain,source_scope
numerator,denominator,threshold,absolute_guardrail
business_window,as_of,manifest/reference dependencies
run_frequency,rule_version,severity,owner
evidence_unit,release_behavior,exception_policy
```

Ví dụ R05 mục tiêu **0 duplicate groups** trên global current source snapshot có full source coverage, không tính raw retries. R07 dùng **currency-aware net capture reconciliation** thay simple one-capture equality khi production có partial/refunds.

**(5) SQL outline:** lập expected UID set từ manifest, canonicalize source receipts bằng source identity/version+payload equivalence, chọn authoritative current revision (CDC LSN/tombstones), anti-join expected↔observed, normalize scoped BusinessKey, group exact current members và gửi collision evidence. Chấm customer reference bằng matching tenant/as-of và payment bằng approved stable order UID.

**(6) Java:** immutable value objects cho receipt, eventVersion, current source identity, business key, payment identity, typed DQ result; test negative same-version payload conflict, business-key mutation, payment conflict, missing manifest, future time, cross-tenant collisions và source revisions out-of-order.

**(7) Finance reconciliation:** một order có thể có nhiều captures, refunds, fees và FX; tính **net captured/settled in reporting currency**, dùng provider event statuses, settlement cutoff, currency minor-unit policy, idempotent payment IDs và authorized adjustments. Không cộng raw retries vào actual captured amount.

**(8) Gate:** phân biệt `DATA_FAIL` có witness, `PARTIAL_UNPROVEN` do missing source, `NOT_EVALUATED_INFRA` do SQL/Java timeout, `NOT_EVALUATED_DEPENDENCY` khi reference/payment snapshots chưa final. Critical any FAIL/unverified ⇒ HOLD mặc định; exception signed/limited scope không rewrite outcome.

**(9) Audit fields và SLIs — hơn20 fields:**

```text
evaluation_id,run_id,attempt_id,rule_id,rule_version
tenant_id,data_product,entity_grain,source_system
business_key_schema,normalization_version
source_snapshot_id,payment_snapshot_id,reference_snapshot_id
expected_manifest_id,source_commit_cutoff,as_of
business_window_start,window_end_exclusive
expected_n,observed_n,assessed_n,invalid_n
physical_receipts_n,event_versions_n,verified_retries_n
current_source_entities_n,duplicate_groups_n
duplicate_members_ref,reference_mismatch_ref
payment_diff,currency,source_event_time,ingested_at
execution_state,quality_outcome,publication_state
reason_codes,owner,evidence_ref,incident_id
approved_exception_ref,correction_run_id
```

SLIs nên có source presence, rule execution coverage, source freshness, duplicate affected rate, reference integrity, payment reconciliation, time-to-detect/restore và consumer publication lag; SLO xác định từ business/ops policy.

**(10) Canary/shadow/rollback:** chạy golden dataset và negative cases song song old/new implementations trên **cùng manifest/source/reference/payment snapshots**; so exact member IDs, ratios, money totals, timestamps, error classifications và publication. **STOP/rollback** khi observed source records mất, business-key scope sai, retries nhân counts, reference unavailable được chuyển thành invalid, evaluator timeout bị coi PASS, leak tenant/PII hoặc CDE thresholds bị thay không approval. Triage remediation gắn source/finance/security owners và giữ historical evidence.

## 16. Checklist chốt bài và tổng kết

### 16.1. Checklist trước khi ký business-key contract

1. **Entity grain xác định:** current order header khác order version, receipt, line và capture.
2. **Phạm vi tenant/legal entity:** đủ components của business key theo domain.
3. **Source identity ổn định:** source order UID không tự thay khi amount/status đổi.
4. **Revision contract có authority:** CDC source commit sequence/LSN hoặc version number đáng tin.
5. **Business key bất biến:** thay key phải qua approved rekey/alias workflow.
6. **Normalization có version:** `KEY_V1` đúng format, case/whitespace và parity SQL/Java.
7. **Không đưa trường mutable vào key:** amount/status/customer name không là identity trong case.
8. **Payment key tách order key:** provider+merchant+provider payment ID.
9. **Join target bằng ổn định source order UID:** không join tiền bằng số đơn đang duplicate.
10. **Historical/reuse/tombstone policy:** định nghĩa current vs historical uniqueness.

### 16.2. Checklist trước khi xác nhận CDE

11. **Business impact có căn cứ:** finance, fulfillment, customer communication, privacy.
12. **Data owner ký định nghĩa:** DQ engineers không tự quyết truth semantics.
13. **I×E×L chỉ để ưu tiên:** không nhầm risk score với quality score.
14. **CDE register đủ metadata:** type, nullability, domain, units, owner, references.
15. **Six dimensions phân biệt:** completeness/validity/accuracy/consistency/uniqueness/timeliness.
16. **Key fields và amount/currency là CDE khác nhau:** mỗi field có failure mode riêng.
17. **Customer reference hợp lệ:** tenant/as-of, effective time, finality và quyền truy cập.
18. **Payment settlement authority rõ:** refunds/partial/fees/currencies được xử lý khi cần.
19. **Privacy classification & ACL:** hạn chế raw customer/payment IDs trong logs.
20. **CDE changes được version hóa:** rule scope/targets không tự thay khi source drift.

### 16.3. Checklist đánh giá, mẫu số và targets

21. **Expected manifest độc lập:** `MAN-S1` cho 12 IDs, không lấy raw receipt count.
22. **Canonical identity đúng:** 14 raw →12 version rows→11 current orders.
23. **Verified retries và revision riêng:** 2 retries,1 superseded A05/v1.
24. **Missing source UID được tìm đúng:** B06, coverage11/12.
25. **Customer-required đúng:** 10/11, A03 missing.
26. **Amount validity đúng:** 10/11, A06 negative.
27. **Reference integrity đúng:** 9/10 non-null, B03 C99 missing.
28. **Business key duplicates đúng member:** A/ORD-002 chứa A02,A04.
29. **Payment amount match đúng:** 4/5, mismatch B03 delta10.
30. **Freshness đúng event time:** A20m PASS, B40m FAIL theo30m.

### 16.4. Checklist triển khai an toàn và cải tiến

31. **Numerators/denominators được lưu:** không chỉ một percentage làm tròn.
32. **Small populations không che absolute errors:** P0 có thể zero-tolerance.
33. **Source incomplete khác evaluator failure:** partial/unknown là outcome explicit.
34. **Source snapshot/ref/payment cutoff đồng bộ:** không trộn R1 với R2.
35. **Global uniqueness có durable authority:** không dựa local Map giữa các JVM.
36. **SQL/Java exact oracle parity:** kiểm source UID, business member IDs và cash totals.
37. **Negative tests bắt conflicts:** same-version payload, illegal rekey, payment conflict, no manifest.
38. **Gate fail-closed:** P0 proven FAIL hoặc required unknown ⇒ HOLD có reason/owner.
39. **Incident evidence được bảo vệ:** immutable history, approval, tenant isolation, restricted refs.
40. **Backfill/replay có verification:** nguồn phục hồi, full CDE checks, settlement và consumers đều đối soát trước release.

### 16.5. Bảng chốt golden fixture

| Mục kiểm | Đáp án chính xác |
|---|---|
| Thời điểm chấm | **2026-12-09 10:15 UTC**. |
| Source expected identities | **12** =A6+B6. |
| Canonical current orders | **11** =A6+B5. |
| Missing source UID | **B06**. |
| Physical order receipts | **14**. |
| Distinct source-version tuples | **12**. |
| Verified exact source retries | **2** =A02,B03. |
| Superseded revision | **A05/v1**; current A05/v2 amount90. |
| Source presence coverage | **11/12≈91,67%**, FAIL R01. |
| Customer required coverage | **10/11≈90,91%**, A03 NULL. |
| Amount positive coverage | **10/11≈90,91%**, A06−10. |
| Customer reference match | **9/10=90%**, B03 C99 missing. |
| Scoped distinct order keys | **10** trên11 current orders. |
| Duplicate key groups | **1**, A/ORD-002. |
| Duplicate members | **A02,A04**. |
| Extra/affected occurrences | **1 extra /2 affected**. |
| Observed PAID orders | **5**, A01,A02,A04,B01,B03. |
| Physical payment receipts/captures | **6 receipts/5 canonical**. |
| Paid capture presence | **5/5=100%**, PASS trên observed PAID. |
| Paid amount match | **4/5=80%**, FAIL B03. |
| Paid order amount/capture amount | **1030/1020**, difference**10**. |
| Current all-order amount | **2530** (A930+B1600). |
| Raw all-order receipt amount | **3140** (gồm retry/revision). |
| Source freshness A/B | **20m PASS /40m FAIL**. |
| Global publication | **HOLD**, nhiều P0 fail và source incomplete. |

### 16.6. Năm câu hỏi tự kiểm ngắn

**Câu 1.** Một bảng có primary key `row_id` unique, vậy business order number cũng unique?

**Đáp án:** **Không.** Primary key row ID chỉ unique rows. Hai source orders A02/A04 có IDs khác nhau nhưng cùng `BusinessKey(A,ORD-002)`, vì vậy cần rule riêng.

**Câu 2.** Vì sao `source_order_uid` và `order_no` không cùng một khóa trong bài?

**Đáp án:** Source UID định danh object của producer và các revisions; business order number chịu hợp đồng unique trong tenant. Hai independent source UIDs có thể cùng business number — đó là collision cần phát hiện chứ không phải một revision.

**Câu 3.** R06 PAID capture presence đạt5/5. Có thể nói payments đã đúng chưa?

**Đáp án:** **Chưa.** R07 có B03 order amount330 nhưng capture320, nên chỉ4/5 amounts match. Payment presence khác consistency/accuracy; source B06 còn missing.

**Câu 4.** Nếu B06 chưa tới, có thể nói B06 có amount hợp lệ và customer có tham chiếu đúng không?

**Đáp án:** **Không.** Chỉ biết missing expected source identity. Các CDE của B06 không thể chấm từ payload chưa có; giữ `SOURCE_INCOMPLETE/PARTIAL_UNPROVEN` cho claims toàn nguồn, đồng thời report các data failures đã thấy ở những orders khác.

**Câu 5.** A05/v2 làm amount tăng80→90, có tạo thêm order hay duplicate group không?

**Đáp án:** **Không.** Revision mới giữ source UID và business key. Current view thay amount80 bằng90, historical v1 vẫn có audit; current order count không đổi.

### 16.7. Quy trình 10 bước ghi nhớ

```text
1. Identify business decision and data product consumers.
2. Define entity grain, source identity, revision and BusinessKey.
3. Validate tenant/legal entity scope and key immutability.
4. Inventory and prioritize Critical Data Elements (CDEs).
5. Assign authoritative source, owner, privacy and references.
6. Define six-dimension rules with exact denominators/targets.
7. Lock expected manifests, source/ref/payment snapshots and as_of.
8. Canonicalize receipts, check witnesses, compare SQL/Java oracle.
9. Apply risk-based gate; HOLD on critical FAIL or unknown.
10. Remediate with authority, replay idempotently, retain audit.
```

### 16.8. Kết luận

Bài **“Xác định khóa nghiệp vụ, dữ liệu trọng yếu và mục tiêu chất lượng”** cho thấy một kế hoạch DATA_QUALITY đúng phải bắt đầu từ **ngữ nghĩa nghiệp vụ và độ tin cậy của population**, không bắt đầu từ một `COUNT(DISTINCT)` hay một ngưỡng dashboard tùy ý. Khi xác định được **order header grain**, **source order identity**, **source revision** và **scoped immutable business key**, ta mới có thể tách retries/revisions khỏi business-key duplicates và giải thích số liệu theo đúng bản chất.

Trong fixture, **12 expected source identities** chỉ có **11 current orders**, dù nhận **14 physical order receipts**. Có **A03 thiếu customer**, **A06 amount âm**, **B03 không match customer reference và payment lệch10**, cùng **A02/A04 trùng business key**. **Tenant A freshness đạt** nhưng không có nghĩa các CDE khác đều đúng; **payment capture hiện diện5/5** cũng không có nghĩa số tiền khớp5/5. Từng kết quả phải gắn **grain, numerator, denominator, reference/snapshot, ngưỡng và owner**, còn production release gate phải giữ trạng thái **HOLD** khi required controls thất bại.

**Ghi nhớ:** **Khóa nghiệp vụ xác định “cùng một thực thể” theo hợp đồng; CDE xác định “thứ gì quan trọng”; mục tiêu chất lượng xác định “tốt đến đâu, tính trên ai, tại thời điểm nào và ai chịu trách nhiệm”.** Kết hợp ba bước đó với **data profiling, SQL/Java kiểm chứng, expected source manifest, đối soát payment, event-time monitoring và audit/replay** mới tạo được một hệ thống **DATA_QUALITY** vừa có ý nghĩa kinh doanh vừa vận hành đáng tin ở quy mô lớn.
