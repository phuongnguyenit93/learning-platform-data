# Kiểm thử quy tắc bằng thuộc tính và bất biến dữ liệu

> **Chương:** Kiểm thử chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt kiểm thử bằng ví dụ với *property-based testing*, bất biến dữ liệu và kiểm thử biến hình (*metamorphic testing*); xây nguồn dữ liệu sinh có kiểm soát, xác định oracle/tiền điều kiện, phát hiện phản ví dụ và thu nhỏ lỗi; kiểm tra quy tắc theo sáu chiều chất lượng, kiểm soát kết quả PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE; triển khai SQL PostgreSQL, Java 17, kiểm thử pipeline có trạng thái, CI và đo độ bao phủ không đánh tráo mẫu số.

## 1. Một bộ kiểm thử “xanh” chưa chắc chứng minh quy tắc đúng

Giả sử team xây pipeline kiểm đơn hàng. Một quy tắc bắt buộc `customer_id` khi `order_type=SALE`; quy tắc khác xác minh `amount_vnd >= 0` trên các giao dịch thanh toán thông thường. Test có sẵn:

```text
SALE, customer_id="C100", amount_vnd=100000 -> PASS
SALE, customer_id=null, amount_vnd=100000   -> FAIL
```

Hai test mẫu này chưa phát hiện những lỗi như:

- `customer_id="  "` bị coi đủ vì không phải `null`.
- `order_type="RETURN"` có số âm hợp lệ nhưng bị rule SALE áp nhầm.
- Một đơn có hai events hợp lệ bị coi duplicate chỉ vì cùng `order_id`.
- Pipeline bỏ hẳn các records parse lỗi, khiến tỷ lệ PASS trên phần còn lại là 100%.
- Retry cùng batch cộng đôi tổng doanh thu mà các trường ở từng record vẫn có vẻ hợp lệ.
- Reference khách hàng chưa chốt nhưng missing lookup bị kết luận `FAIL`.

Kiểm thử bằng **thuộc tính** (*property-based testing*, PBT) không chỉ cho hai inputs cố định; nó phát sinh **nhiều trường hợp có cấu trúc**, chạy thuộc tính dự kiến cho từng trường hợp và khi thất bại trả về **phản ví dụ có thể tái hiện**. Kiểm thử **bất biến** kiểm quan hệ phải đúng giữa các dữ liệu, các bước pipeline hoặc các trạng thái theo thời gian. Tuy nhiên nếu thuộc tính tự đặt **sai** (ví dụ “mọi amount âm đều sai”), nhiều nghìn lần chạy xanh vẫn không bảo đảm chất lượng đúng.

### 1.1. Tình huống xuyên suốt

Một nhà bán hàng có các bản ghi:

| `event_id` | `order_id` | `event_type` | `customer_id` | `amount_vnd` | Ý nghĩa |
| --- | --- | --- | --- | ---: | --- |
| E1 | O10 | SALE | C1 | 100.000 | Bán hàng hợp lệ. |
| E2 | O10 | REFUND | C1 | -20.000 | Hoàn tiền một phần, hợp lệ theo contract. |
| E3 | O11 | SALE | `"   "` | 50.000 | Thiếu giá trị customer có thể dùng. |
| E4 | O12 | SALE | C2 | -50.000 | Vi phạm rule nonnegative cho SALE, nếu nguồn được chốt. |
| E5 | O13 | SALE | C3 | 75.000 | Chờ registry C3 cập nhật, chưa thể kết luận referential existence. |
| E5 (gửi lại) | O13 | SALE | C3 | 75.000 | Có thể là delivery duplicate, không phải một giao dịch mới. |

**Câu hỏi của PBT:** quy tắc có hoạt động đúng với **mọi lớp trường hợp thuộc domain được mô hình**, chứ không chỉ với E1/E3? **Câu hỏi của bất biến:** sau parse, chuẩn hóa, kiểm tra, loại trùng và nạp vào curated, quan hệ nào phải được bảo toàn và dưới những điều kiện nào?

### 1.2. Bốn lớp kiểm cần tách

| Lớp | Ví dụ | Bản chất |
| --- | --- | --- |
| **Kiểm thử thực thi** | Worker không crash khi nhận Unicode hoặc array rỗng. | Phần mềm chạy đúng cơ chế. |
| **Kiểm thử phép đo** | Rule `SALE_CUSTOMER_REQUIRED` phân biệt null/blank/usable. | Quy tắc đánh giá đúng theo contract. |
| **Kiểm bất biến dữ liệu** | Mọi accepted event có stable source key; không có hai current rows cùng key. | Mối quan hệ giữa dữ liệu/trạng thái. |
| **Kiểm tính đúng thực tế** | Amount sau chuẩn hóa khớp chứng từ gốc và quy tắc FX. | Cần oracle/ground truth độc lập. |

Không dùng việc Java unit tests PASS để kết luận **dữ liệu sản xuất** không có lỗi. Test kiểm *quy tắc/phần mềm*; data quality run kiểm *những dữ liệu cụ thể*. Cả hai cần bằng chứng, version và phạm vi.

## 2. Khái niệm cốt lõi: ví dụ, thuộc tính, bất biến và oracle

### 2.1. Ví dụ cụ thể (example-based test)

Một kiểm thử cho `normalizeCustomerId(" C001 ")` kỳ vọng `"C001"`. Dễ đọc và tốt cho regression bug đã biết, nhưng chỉ bao phủ đúng ví dụ. Các kiểu Unicode whitespace, `null`, chữ hoa/thường, các namespace khác không được kiểm trừ khi viết thêm.

### 2.2. Thuộc tính (property)

Thuộc tính là một phát biểu tổng quát về hàm hoặc dữ liệu **trong một miền và dưới tiền điều kiện cụ thể**. Ví dụ, với hàm normalize có hợp đồng rõ:

\[
\forall x \in D_{\text{supported}},\quad
N(N(x)) = N(x)
\]

Đây là **idempotence**: chuẩn hóa hai lần không tiếp tục thay đổi. Nó **không** chứng minh `N` bảo toàn định danh nếu cách normalize làm `"A-1"` và `"A1"` nhập thành một ID dù chúng là hai thực thể hợp lệ.

### 2.3. Bất biến (invariant)

Một bất biến là điều **phải luôn đúng** trong một scope/trạng thái đã xác định. Ví dụ:

```text
For each (tenant_id, source_system, event_id)
within one authoritative current-state projection:
  current_row_count <= 1
```

Bất biến này không có nghĩa trong **append-only event history**, nơi nhiều phiên bản/attempt của cùng event là hợp lệ. **Grain và thời điểm quan sát là một phần của bất biến.**

### 2.4. Oracle là gì?

**Oracle** là cơ chế quyết định output mong đợi, không phải một cách diễn đạt khác của code đang test. Có thể là:

- Source-of-truth hoặc một contract đã được data owner duyệt.
- Một mô hình tham chiếu đơn giản (*reference model*) độc lập với production implementation.
- Một công thức/toán học có tiền điều kiện rõ.
- Một phép quan hệ biến hình khi không biết output tuyệt đối.
- Review nhãn đúng/sai trên mẫu được lấy có chủ đích.

**Oracle problem:** nếu oracle được tính bằng chính hàm cần test, phép kiểm dễ luôn PASS. Ví dụ lấy `normalizeCustomerId` làm hàm tính expected cho tất cả generated cases rồi so với `normalizeCustomerId` là kiểm thử vòng tròn, không cung cấp bằng chứng nào.

### 2.5. Biến hình (metamorphic relation)

Khi không biết output đúng cho mỗi input, kiểm tra **quan hệ giữa nhiều lần chạy**. Ví dụ:

```text
Input S       -> score(S)
Permute S     -> score(permute(S))
Nếu score được định nghĩa theo tập bản ghi, không theo thứ tự:
  score(permute(S)) == score(S)
```

Chỉ đúng khi scorer thật sự *order-insensitive* và cả hai lần có **cùng snapshot, rule version, tập IDs, rounding policy**. Nếu rule kiểm monotonic event sequence, hoán vị event có thể làm khác kết quả hợp lệ.

### 2.6. Điều kiện cần của một phát biểu kiểm thử tốt

Một thuộc tính nên trả lời:

1. **Miền input** nào: tenant/source/type, event hay current state, full hay partial payload?
2. **Tiền điều kiện** gì: source đã chốt, reference ready, giá trị numeric hữu hạn, phiên bản tương thích?
3. **Quan hệ/đầu ra** nào: bằng nhau, không vượt ngưỡng, không mất key, thỏa P/F/U/N/A?
4. **Độ chính xác** nào: exact decimal, tolerance đã duyệt, timezone/calendar, unit?
5. **Oracle độc lập** từ đâu?
6. **Phản ví dụ** được ghi và tái chạy thế nào?
7. **Owner và severity**: test fail có chặn deploy/publish không?

## 3. Phân loại thuộc tính theo sáu chiều chất lượng

### 3.1. Ma trận gợi ý

| Chiều DQ | Thuộc tính có thể kiểm | Tiền điều kiện quan trọng |
| --- | --- | --- |
| **Completeness** | Mọi expected source key có đúng một accepted/rejected/quarantine disposition; số raw expected được accounting. | Expected manifest đầy đủ, grain và quarantine policy rõ. |
| **Validity** | Mọi accepted SALE có customer ID usable và amount đúng miền; mọi enum nằm trong tập mã theo version. | Đã xác định subtype, schema/rule version, semantics của 0/âm. |
| **Accuracy** | Giá trị chuẩn hóa/đổi tiền khớp independent truth/control total trong tolerance đã duyệt. | Truth source đáng tin, đúng as-of/FX và rounding. |
| **Consistency** | Tính cùng semantic measure từ raw và curated cho cùng scope cho kết quả khớp hoặc reconciliation giải thích được. | Cùng cohort, filter, grain, units, thời điểm và policy. |
| **Uniqueness** | Current view có tối đa một hàng cho mỗi logical key; replay cùng delivery không tạo thêm effect. | Phân biệt event log, CDC revisions, entity lifecycle. |
| **Timeliness** | Event/snapshot publish trước deadline cho đúng expected source/partition; lag được tính theo business calendar. | Manifest, watermark và SLA version được xác nhận. |

**Không viết thuộc tính rộng hơn hợp đồng.** “Mọi order amount phải dương” sai nếu refund/cancellation khác biệt; “mọi ngày phải có dữ liệu” sai nếu ngày nghỉ được duyệt; “mọi order_id là duy nhất toàn lịch sử” sai khi một đơn có nhiều sự kiện hợp lệ.

### 3.2. Ký hiệu kết quả và trạng thái thực thi

Phép đánh giá một rule instance có thể trả:

```text
PASS                đủ chứng cứ, rule đạt
FAIL                đủ chứng cứ, rule vi phạm
INSUFFICIENT_DATA   thiếu input/reference/snapshot để kết luận
NOT_APPLICABLE      chứng minh rule không áp dụng cho scope
```

**MISSING_RESULT** thuộc tầng thu thập khi một rule dự kiến chạy nhưng **không có kết quả đáng tin**, thường do timeout/bug/lỗi ghi output. Đây không phải một giá trị thay thế P/F/U/N/A. Một test suite phải kiểm cả **kết quả của evaluator** và **khả năng accounting expected rule instances**; nếu không, một worker crash có thể khiến dashboard “0 FAIL” giả.

### 3.3. Bất biến không bị nhầm với ngưỡng cảnh báo

`COUNT(DISTINCT event_id) <= COUNT(*)` là một bất đẳng thức đúng về SQL nhưng quá yếu để bảo đảm dữ liệu không bị trùng. Một ngưỡng “tỷ lệ NULL < 1%” là **quality threshold** có thể chấp nhận một tỷ lệ lỗi; nó **không** là bất biến “mỗi record đủ trường”. Tách:

- **Logical invariant:** điều kiện bắt buộc không được sai trong data/model (ví dụ accepted record phải có stable key).
- **Business threshold:** cho phép phần trăm lỗi theo risk policy (ví dụ completeness tối thiểu 99,9%).
- **Detector expectation:** giả thuyết về phân phối (ví dụ tỉ lệ refund không tăng đột biến).

Thuộc tính về detector chỉ chứng minh detector có hành vi mong đợi trên dữ liệu sinh; không chứng minh mọi anomalous event là dữ liệu sai thực tế.

## 4. Từ yêu cầu nghiệp vụ sang property specification

### 4.1. Ví dụ `SALE_CUSTOMER_REQUIRED`

Contract:

```text
Rule ID: SALE_CUSTOMER_REQUIRED
Rule version: v2
Applies when:
  event_type == SALE
  and schema_version is supported
Expected customer_id:
  string, non-null, nonblank after approved whitespace handling
Condition unknown:
  INSUFFICIENT_DATA for conditional rule
Known non-SALE event:
  NOT_APPLICABLE
```

Các thuộc tính:

1. Mọi SALE có ID usable → rule PASS.
2. Mọi SALE ID `null`, `""` hoặc blank theo policy → FAIL.
3. Mọi REFUND có type đã xác minh → N/A cho **rule SALE**, không mặc nhiên N/A cho mọi rule khác.
4. Nếu event_type không xác định → U (và rule type-required/validity riêng có thể FAIL).
5. Thay đổi `amount` nhưng giữ `event_type/customer_id` không làm đổi kết quả **của rule required customer**.
6. Cùng event payload + rule version + reference policy → quyết định deterministic.

### 4.2. Không dùng tổng quát hóa sai từ tập ví dụ

Nếu test chỉ sinh SALE và REFUND, một producer mới gửi `CHARGEBACK` có thể không được kiểm. Khi contract chưa cho phép CHARGEBACK, evaluator phải **phân loại enum unsupported** hoặc U cho rule conditional tùy policy, không auto-N/A. Property không được tuyên bố “mọi type khác SALE đều N/A” nếu chỉ **một số type đã được công nhận**.

### 4.3. Bất biến tương quan

Cho mỗi snapshot đã chốt, nếu ingestion policy bảo toàn mọi source logical event bằng một disposition:

\[
E = A + Q + R + M
\]

Trong đó:

- `E`: số expected **logical event IDs** từ manifest.
- `A`: accepted, `Q`: quarantined, `R`: rejected theo disposition policy.
- `M`: still-missing expected IDs có bằng chứng.

Phương trình chỉ đúng khi **bốn tập là rời nhau và phủ toàn bộ expected keys**, không có unexpected accepted key, và mọi số đếm dùng cùng grain. Kiểm chỉ đẳng thức số lượng là **chưa đủ**: có thể thiếu một key và thừa một key khác mà count vẫn bằng nhau. Phải kiểm set difference và uniqueness.

### 4.4. Đặt tiền điều kiện rõ ràng

Ví dụ “raw→curated total amount được bảo toàn” có thể sai nếu:

- Curated đã loại events không hợp lệ theo policy.
- Dữ liệu đổi tiền có rounding.
- Batch có duplicate deliveries đã dedup.
- Source là event delta còn curated là current state.
- Trường amount có nghĩa khác sau chuẩn hóa.

Một bất biến đúng hơn:

> Với cùng tập **accepted logical events**, cùng source snapshot/rule/FX version và phép đổi xác định, tổng giá trị sau chuẩn hóa phải bằng tổng của những giá trị đã được quy đổi và làm tròn theo đúng **cấp độ** quy định, trong tolerance/precision đã duyệt.

Nếu không có phiên bản policy hoặc source snapshot để đảm bảo điều này, kết quả **chưa thể kết luận**, không lấy giá trị sai khác làm một DQ FAIL có độ tin cậy cao.

## 5. Thiết kế dữ liệu sinh (generator) theo domain

### 5.1. Sinh cả input hợp lệ và input lỗi có kiểm soát

Một generator tốt không chỉ tạo chuỗi ngẫu nhiên. Nó phải mô hình:

```text
tenant_id       : T1/T2, including same customer ID across tenants
source_system   : SALES_A/SALES_B
event_id        : stable unique logical ID, with optional duplicate delivery
event_type      : SALE/REFUND/UNKNOWN/null
schema_version  : supported/unsupported/null
customer_id     : valid/blank/null/wrong format
amount_vnd      : positive/zero/negative/very large/precision boundary
event_at        : before/at/after watermark, timezone/DST edge
reference_state : ready/not ready/absent/ambiguous
delivery_mode   : once/duplicate/out-of-order
```

Sinh theo **nhóm có nhãn kỳ vọng** giúp đo property đúng thay vì lấy số ngẫu nhiên rồi suy PASS khi vô tình dữ liệu “có vẻ hợp lệ”.

### 5.2. Sinh từ miền hợp lệ rồi gây đột biến (mutation)

Chiến lược:

1. Tạo một `ValidSale` bằng builder đảm bảo tenant, stable event ID, customer ID usable, amount VND ≥ 0, version đúng.
2. Đột biến **đúng một chiều**: bỏ customer ID, thay bằng blank, đổi type sang REFUND, lặp delivery ID, chèn whitespace, đổi currency, làm reference chưa sẵn.
3. Kiểm output thay đổi **chỉ ở những rule có lý do bị ảnh hưởng**, hoặc chứng minh không đổi khi thuộc tính không liên quan.
4. Sinh đồng thời nhiều lỗi có kiểm soát để kiểm **tính ưu tiên/khả năng ghi nhiều violations**, không chỉ một lỗi mỗi record.

Ví dụ mutation `customer_id="C1"→"  "` làm required customer FAIL nhưng không tự làm rule amount FAIL. Đổi `event_type` SALE→REFUND thay đổi applicability; phải kiểm rule amount theo loại mới chứ không reuse quyết định cũ.

### 5.3. Phân phối dữ liệu sinh không phải phân phối sản xuất

Để phát hiện lỗi, nên cố ý **oversample ca biên** như null/blank, timestamp boundary, duplicate, long strings, identity collisions. Nhưng không được dùng tỷ lệ FAIL trên generated cases như **ước lượng tỷ lệ lỗi ngoài đời**: generator thường cân bằng các trường hợp, trong khi phân phối thực tế có thể rất khác. Đo data quality production từ expected cohort và sampling có thiết kế riêng.

### 5.4. Các lớp input phải có

| Lớp | Mẫu | Lỗi thường tìm được |
| --- | --- | --- |
| Nullability | `null`, absent, explicit JSON null | Sai logic COALESCE/default. |
| Whitespace | `""`, space, tab, Unicode spaces | Nonblank check bỏ sót. |
| Numeric | 0, negative, max/min, decimal scaling | Overflow, rounding, sai sign policy. |
| Timestamp | sát SLA, sát ngày business, late/early | Sai inclusive/exclusive interval, timezone. |
| Identity | same ID across tenants/sources | Thiếu namespace, false duplicate. |
| Hierarchy | mảng rỗng, phần tử null, nested missing | Bỏ sót item-level violations. |
| Reference | gap, overlap, late CDC, snapshot missing | FAIL thay vì U, as-of sai. |
| Delivery | replay/duplicate/reordered/out-of-order | Double count, stale overwrite. |
| Scope | empty source partition, unexpected key | PASS giả vì mẫu số 0. |
| Version | schema/rule/reference version thay đổi | Dùng kết quả cũ cho hợp đồng mới. |

### 5.5. Không sinh input vô hiệu rồi bỏ qua hết

Framework PBT thường có cơ chế `assume/precondition` bỏ qua input không thỏa. Nếu generator 99% tạo dữ liệu không hợp lệ rồi test `assume(valid)`, hầu như không có ca nào thực sự chạy thuộc tính. **Theo dõi số generated, discarded, executed, class coverage**. Tốt hơn **xây generator valid by construction**, sau đó dùng mutations có chủ đích cho invalid inputs.

## 6. Metamorphic testing: kiểm quan hệ khi không có đáp án tuyệt đối

### 6.1. Hoán vị thứ tự bản ghi

Nếu phép đo tính trên **tập các logical events** với stable key và không phụ thuộc thứ tự:

\[
Q(S) = Q(\operatorname{permute}(S))
\]

Ví dụ, `COUNT DISTINCT accepted event_id` và tỷ lệ missing customer trên một snapshot phải giữ nguyên khi đảo thứ tự input. Nếu `ORDER BY`/stream arrival time là một phần ngữ nghĩa (latest-by-sequence, running balance, session windows), **không áp thuộc tính này** vô điều kiện.

### 6.2. Chia partition rồi hợp lại

Với các tập `S_1` và `S_2` **rời nhau theo logical keys**:

\[
|S_1 \cup S_2| = |S_1| + |S_2|
\]

Nhưng tính `AVG` chung không thể bằng `AVG(AVG(S_1),AVG(S_2))` nếu hai nhóm có số record khác nhau. Bất biến đúng là:

\[
\operatorname{avg}(S_1 \cup S_2)
=\frac{n_1\cdot \operatorname{avg}(S_1)+n_2\cdot \operatorname{avg}(S_2)}
{n_1+n_2}, \qquad n_1+n_2>0
\]

Với numeric `NULL`, dùng **số giá trị non-null** thay vì `COUNT(*)`, và quyết định cách xử lý cả hai nhóm không có dữ liệu. Với `COUNT(DISTINCT key)`, tổng theo partition chỉ bảo toàn nếu các tập key không giao nhau.

### 6.3. Lặp delivery nhưng không lặp business event

Nếu pipeline cam kết **exactly-once effect** trên một source event ID:

```text
process([E1, E2])                 -> current state S
process([E1, E2, duplicate(E1)]) -> same logical current state S
```

Thuộc tính chỉ đúng khi duplicate có **cùng namespace, key, payload/version**; nếu cùng ID nhưng payload khác, cần conflict/verification, không được âm thầm bỏ qua. Với append-only **delivery audit**, số delivery tăng là đúng; bất biến chỉ áp ở **current/curated projection**, không phải audit log.

### 6.4. Thêm dữ liệu không liên quan

Nếu rule kiểm `customer_id` của SALE không dựa `amount`, thay amount 100.000 thành 250.000 (trong miền hợp lệ) phải **không đổi kết quả của rule customer**, dù rule amount hoặc control total có thể thay đổi.

```text
customerRequired(SALE, C1, 100000) = PASS
customerRequired(SALE, C1, 250000) = PASS
```

Đây là **non-interference**: phép đo không được phụ thuộc trường ngoài contract của nó. Nếu rule sử dụng amount gián tiếp để xác định `order_type`, phải mô tả dependency thay vì tưởng amount không liên quan.

### 6.5. Idempotency của normalization

`trim(trim(x)) = trim(x)` thường đúng; `normalize(normalize(x)) = normalize(x)` cũng nên đúng nếu `normalize` thiết kế idempotent. Nhưng **uniqueness** của normalized IDs phải được kiểm riêng: normalization không nên gộp hai business keys khác nhau mà hợp đồng không coi tương đương.

### 6.6. Round-trip serialization

Nếu `encode/decode` được thiết kế bảo toàn semantic fields:

\[
\operatorname{decode}(\operatorname{encode}(x))
\equiv_{\text{semantic}} x
\]

Các metadata như thứ tự object JSON keys, byte whitespace và timestamp string formatting có thể đổi mà **giá trị nghiệp vụ vẫn tương đương**. Ngược lại, làm rơi phân biệt JSON absent/null, decimal scale cần giữ hoặc event timezone làm thay đổi ý nghĩa là lỗi. Định nghĩa `semantic equivalence` trước khi viết assertion.

### 6.7. Metamorphic testing cho rule thời gian

Nếu một rule kiểm timeliness `latency = published_at - event_at <= SLA` và **giữ nguyên event/timezone/SLA**, tăng `published_at` thêm 1 phút **không thể làm một event FAIL trở thành PASS**. Đây là **monotonicity theo độ trễ** dưới tiền điều kiện.

Nhưng nếu source được phép `backfill exception` hoặc deadline tính theo holiday calendar, kết quả có thể N/A/được waiver theo policy mới. Không áp monotonicity trên những trường hợp policy thay đổi.

### 6.8. Metamorphic relations có thể sai khi reference thay đổi

Chạy lại cùng event sau khi **reference snapshot đã đổi** có thể hợp pháp đổi PASS→FAIL, nên “replay luôn giữ outcome” **chỉ đúng khi pin cùng event payload, rule version, reference snapshot, business as-of và readiness evidence**.

Một test property sai về thời gian có thể bắt hệ luôn “cố định kết quả” rồi làm bỏ sót corrections hồi tố.

## 7. Shrinking: biến phản ví dụ lớn thành lỗi nhỏ nhất hiểu được

### 7.1. Vì sao chỉ lưu seed chưa đủ?

Một generator tạo 5.000 events và tìm thấy tổng tiền tăng gấp đôi khi retry. Để sửa nhanh, cần **thu nhỏ (shrink)** phản ví dụ thành:

```text
tenant=T1
event_id=E1
amount=1
delivery=[E1,E1]
expected current aggregate=1
actual aggregate=2
```

Một lỗi vừa có thể là **business rule defect** vừa là **pipeline idempotency defect**; shrink phải giữ thuộc tính thất bại và tiền điều kiện, không thu về dữ liệu không hợp lệ rồi báo một lỗi khác.

### 7.2. Thứ tự shrink theo domain

1. Bỏ những records không liên quan.
2. Thu nhỏ số groups/partitions/tenants nhưng vẫn giữ namespace gây lỗi.
3. Thu nhỏ số bước stateful (events, retries, corrections).
4. Đơn giản hóa strings/timezones/JSON hierarchy.
5. Giảm numeric values về 0/1/−1 hoặc boundary.
6. Thử bỏ fields tùy chọn, **giữ những fields làm tiền điều kiện đúng**.
7. Kiểm phản ví dụ nhỏ nhất vẫn tái hiện với cùng version/seed.

Nếu lỗi chỉ xuất hiện ở DST/timezone business calendar, đổi timestamp về “ngày bình thường” sẽ **xóa lỗi**; shrinker cần giữ ngày biên. Nếu lỗi do duplicate event cross-tenant, bỏ tenant ID sẽ đổi nguyên nhân.

### 7.3. Lưu thông tin tái hiện

Một failure artifact tối thiểu:

```yaml
test_id: "CURRENT_VIEW_IDEMPOTENT_REPLAY"
test_version: "v2"
generator_version: "gen-orders-v4"
seed: 20261210
iteration: 1834
shrunk_case_ref: "restricted-regression-case-1834"
input_snapshot_id: "fixture-order-events-v2"
schema_version: "orders-v3"
rule_set_version: "dq-rules-v5"
reference_snapshot_id: "customers-ref-v8"
expected: "one current logical event"
observed: "two current logical events"
reason: "same event replay created duplicate"
```

Không log đầy đủ PII vào CI build logs. Khi bị giới hạn retention, lưu hash/evidence ref có quyền; fixture rút gọn phải tái chạy được trong môi trường an toàn. Seed **không đủ** nếu generator/code/schema thay phiên bản hoặc dữ liệu bên ngoài thay đổi.

### 7.4. PBT khác fuzzing thuần cú pháp

*Fuzzing* có thể giúp phát hiện crash, path traversal, malformed JSON hoặc unicode parser exceptions. PBT thiên về **semantic properties** trong domain: đúng loại đơn, đúng policy, đúng dữ liệu tham chiếu và pipeline. Hai phương pháp bổ trợ nhau. Một hệ thống có 1 triệu input random không crash vẫn có thể tính doanh thu sai.

## 8. Java 17: mô hình quy tắc tách kết luận và khả năng đánh giá

Ví dụ sau dùng **chỉ Java 17 chuẩn**, không yêu cầu thư viện PBT bên ngoài. Hàm `evaluateCustomerRequired` và `evaluateAmountDomain` là **system under test** minh họa. Ở mục sau, test generator sẽ chạy nhiều inputs trên các hàm này với **oracle/model độc lập**.

### 8.1. Định nghĩa data model và kết quả

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class SalesQualityRules {

    public enum QualityOutcome {
        PASS,
        FAIL,
        INSUFFICIENT_DATA,
        NOT_APPLICABLE
    }

    public record Event(
        String tenantId,
        String sourceSystem,
        String eventId,
        String eventType,
        String schemaVersion,
        String customerId,
        BigDecimal amountVnd
    ) {}

    public record Result(
        QualityOutcome outcome,
        String reasonCode
    ) {}

    private static boolean supportedType(String type) {
        return Objects.equals(type, "SALE")
            || Objects.equals(type, "REFUND");
    }

    private static boolean supportedSchema(String version) {
        return Objects.equals(version, "v1");
    }

    private static boolean usableString(String value) {
        return value != null && !value.strip().isEmpty();
    }

    public static Result evaluateCustomerRequired(Event e) {
        if (e == null) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "EVENT_NOT_AVAILABLE"
            );
        }

        if (!supportedSchema(e.schemaVersion())
                || !supportedType(e.eventType())) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "CONTRACT_OR_TYPE_NOT_RESOLVED"
            );
        }

        if ("REFUND".equals(e.eventType())) {
            return new Result(
                QualityOutcome.NOT_APPLICABLE,
                "RULE_APPLIES_ONLY_TO_SALE"
            );
        }

        if (!usableString(e.customerId())) {
            return new Result(
                QualityOutcome.FAIL,
                "REQUIRED_CUSTOMER_ID_MISSING_OR_BLANK"
            );
        }

        return new Result(
            QualityOutcome.PASS,
            "REQUIRED_CUSTOMER_ID_PRESENT"
        );
    }

    public static Result evaluateAmountDomain(Event e) {
        if (e == null
                || !supportedSchema(e.schemaVersion())
                || !supportedType(e.eventType())) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "CONTRACT_OR_TYPE_NOT_RESOLVED"
            );
        }

        if (e.amountVnd() == null) {
            return new Result(
                QualityOutcome.FAIL,
                "REQUIRED_AMOUNT_MISSING"
            );
        }

        // v1 contract: SALE >= 0, REFUND <= 0.
        // Zero is allowed on BOTH subtypes in this example.
        int sign = e.amountVnd().signum();
        boolean allowed = "SALE".equals(e.eventType())
            ? sign >= 0
            : sign <= 0;
        return allowed
            ? new Result(
                QualityOutcome.PASS,
                "AMOUNT_SIGN_ALLOWED_FOR_EVENT_TYPE"
              )
            : new Result(
                QualityOutcome.FAIL,
                "AMOUNT_SIGN_NOT_ALLOWED_FOR_EVENT_TYPE"
              );
    }
}
```

### 8.2. Giới hạn chủ ý của code minh họa

- `schema_version=v1` là hợp đồng mẫu; production chọn type/version/effective policy từ registry, không hardcode tùy tiện.
- `customerId="C1"` chỉ PASS **required-value**; chưa chứng minh customer tồn tại/đúng người. Reference lookup cần rule riêng với snapshot/readiness.
- `BigDecimal` biểu diễn giá trị tiền chính xác; code **chưa** kiểm scale, currency, FX, rounding hay amount tolerance.
- `String.strip()` xử lý nhiều loại Unicode whitespace nhưng không bao gồm mọi ký tự vô hình; chuẩn hóa cần policy, không được ngầm đổi business ID.
- `tenantId/sourceSystem/eventId` có thể thiếu nhưng các hàm trên chỉ kiểm **customer/amount rules**, không tự coi toàn record đã hợp lệ. Một publish gate phải chạy **các rule mandatory khác**.
- N/A cho REFUND ở customer-required rule **không** có nghĩa refund khỏi cần customer ID cho các mục đích khác: đây chỉ là applicability của **một rule**.
- `null/unknown event_type` trả U cho hai rule điều kiện; rule `EVENT_TYPE_REQUIRED/VALID` riêng có thể FAIL nếu contract bắt buộc.

### 8.3. Vì sao phải giữ reason code?

Nếu test chỉ assert enum PASS/FAIL, một sửa code có thể chuyển lý do từ `NO_CUSTOMER_REFERENCE` sang `BLANK_CUSTOMER_ID` mà outcome vẫn FAIL, nhưng triage/owner/quarantine route sẽ khác. Với hard gates, kiểm cả **outcome và reason class/provenance** khi contract yêu cầu.

### 8.4. Không dùng PBT để xác nhận một policy chưa được phê duyệt

Ở ví dụ, REFUND có thể là số âm hoặc 0. Một hệ khác biểu diễn refund là số **dương** với `event_type=REFUND` rồi áp dấu âm ở downstream. Cả hai mô hình có thể hợp lệ. PBT phải nhận **contract thực tế** trước, không biến giả định của test thành “chuẩn chất lượng dữ liệu” bắt buộc.

## 9. Java 17: bộ kiểm thử thuộc tính với seed tái hiện được

### 9.1. Tại sao không chỉ gọi hàm với 10.000 chuỗi random?

Một bộ kiểm thử có giá trị phải **biết trước** expected outcome của từng nhóm và sinh các biến thể đủ đa dạng. Ví dụ này dùng `SplittableRandom` của JDK và các builders tạo đúng *valid SALE*, *invalid customer*, *valid/invalid refund* rồi so với quy tắc ở mục 8.

Lưu lớp sau là `SalesQualityPropertyChecks.java` trong môi trường thực hành **nếu chạy riêng**; nó giả định lớp `SalesQualityRules` ở mục 8 đã được lưu vào `SalesQualityRules.java` cùng package. Trong bài Markdown này không tạo thêm file hoặc chạy script; code phục vụ tự học và áp dụng vào test suite của dự án.

### 9.2. Mã PBT Java chỉ dùng thư viện chuẩn

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.SplittableRandom;

public final class SalesQualityPropertyChecks {

    private static final long SEED = 20261210L;
    private static final int ITERATIONS = 10_000;
    private static final SalesQualityRules.QualityOutcome PASS =
        SalesQualityRules.QualityOutcome.PASS;
    private static final SalesQualityRules.QualityOutcome FAIL =
        SalesQualityRules.QualityOutcome.FAIL;
    private static final SalesQualityRules.QualityOutcome NOT_APPLICABLE =
        SalesQualityRules.QualityOutcome.NOT_APPLICABLE;
    private static final SalesQualityRules.QualityOutcome INSUFFICIENT_DATA =
        SalesQualityRules.QualityOutcome.INSUFFICIENT_DATA;

    public static void main(String[] args) {
        SplittableRandom random = new SplittableRandom(SEED);
        int checked = 0;

        for (int i = 0; i < ITERATIONS; i++) {
            String id = "C" + random.nextLong(1, 100_000);
            BigDecimal nonnegative = BigDecimal.valueOf(
                random.nextLong(0, 1_000_000_000L)
            );
            BigDecimal negative = BigDecimal.valueOf(
                -random.nextLong(1, 1_000_000_000L)
            );

            SalesQualityRules.Event validSale = event(
                i, "SALE", "v1", " " + id + " ", nonnegative
            );

            // Property A: generated valid SALE has customer.
            require(
                SalesQualityRules.evaluateCustomerRequired(validSale)
                    .outcome() == PASS,
                "valid-sale-customer", i, validSale
            );

            // Property B: changing only the amount cannot
            // change customer-required rule's result.
            SalesQualityRules.Event changedAmount = event(
                i, "SALE", "v1", " " + id + " ", negative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(validSale)
                    .equals(
                        SalesQualityRules.evaluateCustomerRequired(
                            changedAmount
                        )
                    ),
                "customer-noninterference-with-amount",
                i, changedAmount
            );

            // Property C: valid amount signs under the
            // versioned illustrative business contract.
            require(
                SalesQualityRules.evaluateAmountDomain(validSale)
                    .outcome() == PASS,
                "nonnegative-sale", i, validSale
            );
            SalesQualityRules.Event validRefund = event(
                i, "REFUND", "v1", id, negative
            );
            require(
                SalesQualityRules.evaluateAmountDomain(validRefund)
                    .outcome() == PASS,
                "negative-refund", i, validRefund
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(validRefund)
                    .outcome() == NOT_APPLICABLE,
                "refund-customer-rule-not-applicable",
                i, validRefund
            );

            // Property D: invalid SALE customer variants.
            for (String blank : List.of("", " ", "  ", "\t")) {
                SalesQualityRules.Event invalid = event(
                    i, "SALE", "v1", blank, nonnegative
                );
                require(
                    SalesQualityRules.evaluateCustomerRequired(invalid)
                        .outcome() == FAIL,
                    "blank-customer-must-fail", i, invalid
                );
                checked++;
            }

            SalesQualityRules.Event nullCustomer = event(
                i, "SALE", "v1", null, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(nullCustomer)
                    .outcome() == FAIL,
                "null-customer-must-fail", i, nullCustomer
            );

            // Property E: unknown type/version is not N/A.
            SalesQualityRules.Event unknown = event(
                i, "CHARGEBACK", "v1", id, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(unknown)
                    .outcome() == INSUFFICIENT_DATA,
                "unknown-type-not-n-a", i, unknown
            );

            SalesQualityRules.Event unknownVersion = event(
                i, "SALE", "v9", id, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(unknownVersion)
                    .outcome() == INSUFFICIENT_DATA,
                "unknown-schema-not-passed", i, unknownVersion
            );

            // Property F: deterministic evaluation for same input.
            require(
                SalesQualityRules.evaluateAmountDomain(validSale)
                    .equals(
                        SalesQualityRules.evaluateAmountDomain(validSale)
                    ),
                "deterministic-same-input", i, validSale
            );
            checked += 9;
        }

        System.out.println(
            "PASS seed=" + SEED
                + " iterations=" + ITERATIONS
                + " assertions_checked=" + checked
        );
    }

    private static SalesQualityRules.Event event(
        int i,
        String type,
        String version,
        String customer,
        BigDecimal amount
    ) {
        return new SalesQualityRules.Event(
            "T1",
            "SALES_A",
            "E" + i,
            type,
            version,
            customer,
            amount
        );
    }

    private static void require(
        boolean condition,
        String propertyName,
        int iteration,
        Object input
    ) {
        if (!condition) {
            throw new AssertionError(
                "property=" + propertyName
                    + " seed=" + SEED
                    + " iteration=" + iteration
                    + " counterexample=" + input
            );
        }
    }
}
```

### 9.3. Test harness này đã kiểm được gì và chưa kiểm được gì?

- **Đã kiểm:** nhiều ví dụ SALE/REFUND sinh theo hợp đồng, tính deterministic, non-interference của amount với customer rule, null/blank, unknown type/version và sign policy.
- **Chưa kiểm:** sinh multi-tenant, duplicate delivery, reference readiness, XML/JSON parser, event-time, exception của schema registry, SQL/join và các side effects của pipeline.
- **Chưa có tự động shrinker:** khi fail nó in phản ví dụ, seed và iteration; developer có thể thu nhỏ thủ công hoặc chuyển sang framework PBT có shrinking.
- **Không chứng minh xác suất “gần như đúng”** nếu generator bỏ sót một lớp input; số iterations lớn không bù được test oracle/policy sai.

**Giới hạn an toàn của log:** code demo in `input.toString()` để dễ học. Production không nên log số định danh/tax ID/PII/raw payload vào CI công khai; lưu một fixture ref và các field không nhạy cảm đủ tái hiện.

### 9.4. Khi dùng một framework PBT chuyên dụng

Các framework như *jqwik*, *QuickTheories* hoặc công cụ tương đương giúp định nghĩa generators/combinators, shrinking, seed replay và class coverage. Khi dự án dùng thư viện cụ thể, phải **pin phiên bản và đọc API của phiên bản đó**. Ví dụ dưới đây là **pseudocode**, không phải lời hứa đoạn code biên dịch với mọi phiên bản:

```text
property("valid SALE customer is present")
  .forAll(validSaleGenerator())
  .check(sale ->
      evaluateCustomerRequired(sale) == PASS)
  .shrinkPreservingPrecondition()
  .reportSeedAndMinimalCounterexample()
```

Trong CI, luôn chạy lại regression fixtures từ bug trước đó, không chỉ chạy seed mới mỗi lần. Với concurrency/stream, thêm state-machine testing hoặc failure injection vì một hàm thuần PBT không tạo race condition.

### 9.5. Một test phản ví dụ thật nên được lưu

Nếu một build bắt sai `customer_id="\t"`, lưu:

```text
property = SALE_CUSTOMER_NONBLANK
seed = 20261210
minimal input = {
  schema_version:v1,
  event_type:SALE,
  customer_id:"\t"
}
expected = FAIL
actual = PASS
rule_version = v2
```

Sau khi sửa, biến input đó thành **fixed regression example**, đồng thời giữ property sinh hàng nghìn biến thể. Một lỗi chỉ có “seed” nhưng không có generator version/contract snapshot có thể không tái hiện sau nâng cấp.

## 10. PostgreSQL: xây dữ liệu kiểm thử độc lập và có manifest

Các ví dụ SQL sau dùng PostgreSQL. Lược đồ `dq_property` biểu diễn **expected logical events**, **raw deliveries** và **current curated events** khác nhau. Mục tiêu là cho người học thấy những bất biến có thể phá vỡ khi count tình cờ bằng nhau. Những data rows sai cố ý **không phải dữ liệu sản xuất**.

### 10.1. Danh mục dữ liệu nguồn kỳ vọng

```sql
CREATE SCHEMA IF NOT EXISTS dq_property;

CREATE TABLE dq_property.expected_events (
    test_run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text NOT NULL,
    expected_customer_id text,
    expected_amount_vnd numeric(20,2) NOT NULL,
    expected_by timestamptz NOT NULL,
    source_complete boolean NOT NULL,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system, event_id
    )
);
```

Trong production, manifest có thể chỉ có counts/checksums/offset ranges thay vì từng ID, nhưng **phải có nguồn độc lập** để phát hiện expected partitions/events hoàn toàn không đến. `source_complete` phải đến từ source manifest/checkpoint được xác minh, không tự suy từ việc đã có 4 rows.

### 10.2. Log nhận message giữ delivery identity

```sql
CREATE TABLE dq_property.raw_deliveries (
    test_run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text,
    customer_id text,
    amount_vnd numeric(20,2),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (test_run_id, delivery_id)
);
```

Một event có thể được nhận nhiều lần theo transport; `delivery_id` khác nhau không có nghĩa `event_id` khác nhau. Hai deliveries cùng `event_id` mà `payload_hash` khác cần policy xử lý **source revision/conflict**; không tự dedup mất một thay đổi hợp lệ.

### 10.3. Bảng current curated

```sql
CREATE TABLE dq_property.curated_events (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text NOT NULL,
    customer_id text,
    amount_vnd numeric(20,2) NOT NULL,
    materialization_version text NOT NULL,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system, event_id
    )
);
```

Primary key bảo vệ *current projection*, **không** phải event history; nếu cùng event có versioned corrections, current row được cập nhật có CAS/idempotency thay vì append current rows. Mô hình này không tự chứng minh accuracy khi cả source và curated cùng sai.

### 10.4. Dữ liệu test cố ý có thiếu và thừa key

```sql
INSERT INTO dq_property.expected_events (
    test_run_id, source_snapshot_id, tenant_id,
    source_system, event_id, event_type,
    expected_customer_id, expected_amount_vnd,
    expected_by, source_complete
) VALUES
('RUN1','S1','T1','SALES_A','E1','SALE','C1',100000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E2','REFUND','C1',-20000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E3','SALE','C2',50000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E4','SALE','C3',75000,
 '2026-12-10 12:00:00+07',true);

INSERT INTO dq_property.raw_deliveries (
    test_run_id, delivery_id, tenant_id,
    source_system, event_id, event_type,
    customer_id, amount_vnd,
    event_at, ingested_at, payload_hash
) VALUES
('RUN1','D1','T1','SALES_A','E1','SALE','C1',100000,
 '2026-12-10 10:00:00+07',
 '2026-12-10 10:01:00+07','hash-e1'),
('RUN1','D2','T1','SALES_A','E2','REFUND','C1',-20000,
 '2026-12-10 10:01:00+07',
 '2026-12-10 10:02:00+07','hash-e2'),
('RUN1','D3','T1','SALES_A','E3','SALE','  ',50000,
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:03:00+07','hash-e3'),
('RUN1','D4','T1','SALES_A','E3','SALE','  ',50000,
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:05:00+07','hash-e3');

INSERT INTO dq_property.curated_events (
    test_run_id, tenant_id, source_system,
    event_id, event_type, customer_id,
    amount_vnd, materialization_version
) VALUES
('RUN1','T1','SALES_A','E1','SALE','C1',100000,'M1'),
('RUN1','T1','SALES_A','E2','REFUND','C1',-20000,'M1'),
('RUN1','T1','SALES_A','E3','SALE','  ',50000,'M1'),
('RUN1','T1','SALES_A','EXTRA','SALE','C9',99999,'M1');
```

Ở test này: manifest kỳ vọng E1–E4, raw chỉ nhận E1–E3 với E3 delivery hai lần, curated có E1/E2/E3 và một **EXTRA**, thiếu E4. **Count expected = count curated = 4**, nhưng set of keys khác nhau; E3 còn thiếu customer ID usable. Bài thực hành dùng trạng thái lỗi này làm **negative fixture**, không gán chúng là dữ liệu đúng.

### 10.5. Tách grain khi đọc bảng

| Bảng | Khóa / grain | Dùng để đo |
| --- | --- | --- |
| `expected_events` | Logical event IDs theo manifest/run | Source completeness, expected denominator. |
| `raw_deliveries` | Transport delivery ID | Ingest latency, duplicate/replay attempts, raw evidence. |
| `curated_events` | Authoritative current logical event key | Uniqueness/current-state reconciliation. |

`COUNT(*)` của `raw_deliveries` là 4 nhưng `COUNT(DISTINCT event_id)` là 3. `COUNT(*)` curated cũng là 4 nhưng gồm key thừa. Cần **set-level invariants**, không chỉ so raw/curated row counts.

## 11. PostgreSQL: bất biến đầy đủ, duy nhất và đối soát giá trị

### 11.1. Kiểm thiếu logical key

```sql
SELECT
    e.test_run_id,
    e.tenant_id,
    e.source_system,
    e.event_id
FROM dq_property.expected_events AS e
WHERE e.test_run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_property.curated_events AS c
      WHERE c.test_run_id = e.test_run_id
        AND c.tenant_id = e.tenant_id
        AND c.source_system = e.source_system
        AND c.event_id = e.event_id
  );
```

**Kết quả dự kiến:** E4 thiếu. Việc nguồn/curated chưa có E4 phải được giải thích theo source readiness. Trong fixture, `source_complete=true` cho RUN1 nên đây là **confirmed completeness failure** cho expected key E4 theo contract minh họa. Nếu manifest chưa chốt, không kết luận `FAIL` từ absence tạm thời; giữ U và đánh delivery timeliness theo deadline riêng.

### 11.2. Kiểm unexpected key

```sql
SELECT
    c.test_run_id,
    c.tenant_id,
    c.source_system,
    c.event_id
FROM dq_property.curated_events AS c
WHERE c.test_run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_property.expected_events AS e
      WHERE e.test_run_id = c.test_run_id
        AND e.tenant_id = c.tenant_id
        AND e.source_system = c.source_system
        AND e.event_id = c.event_id
  );
```

**Kết quả:** EXTRA. **Count 4/4 không bảo đảm key-set equality**. Trong hệ thật, một key thừa có thể là source manifest quá cũ hoặc curated đã trộn partitions; phải đối chiếu snapshot/manifest version trước khi kết luận bản ghi “không hợp lệ”.

### 11.3. Kiểm delivery duplicate và payload conflict riêng

```sql
SELECT
    tenant_id,
    source_system,
    event_id,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT payload_hash) AS distinct_payloads,
    CASE
        WHEN COUNT(DISTINCT payload_hash) > 1
            THEN 'CONFLICT_OR_SOURCE_REVISION'
        WHEN COUNT(*) > 1
            THEN 'DUPLICATE_DELIVERY_CANDIDATE'
        ELSE 'SINGLE_DELIVERY'
    END AS diagnosis
FROM dq_property.raw_deliveries
WHERE test_run_id = 'RUN1'
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

E3 có hai deliveries cùng payload hash. Có thể bỏ duplicate **delivery effect** theo source key/sequence contract, nhưng phải giữ audit/ingestion metrics. `COUNT(DISTINCT payload_hash)>1` chỉ cảnh báo phải phân biệt payload correction hợp lệ và reuse ID bất thường, không tự kết luận cả hai đều lỗi.

### 11.4. Bất biến về miền amount theo event type

```sql
SELECT
    test_run_id, tenant_id, source_system,
    event_id, event_type, amount_vnd,
    CASE
        WHEN event_type = 'SALE' AND amount_vnd < 0
            THEN 'FAIL_SALE_NEGATIVE'
        WHEN event_type = 'REFUND' AND amount_vnd > 0
            THEN 'FAIL_REFUND_POSITIVE'
        WHEN event_type IN ('SALE','REFUND')
            THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA_OR_UNSUPPORTED_TYPE'
    END AS amount_domain_result
FROM dq_property.curated_events
WHERE test_run_id = 'RUN1'
ORDER BY tenant_id, source_system, event_id;
```

SQL ở đây minh họa **sign rule v1** với cột `amount_vnd NOT NULL`. Nếu source gửi `NULL` trước khi vào curated, kiểm required amount phải chạy ở raw/staging trước đó. Nếu type unknown, **không suy N/A**. Kiểm amount về mặt **accuracy** vẫn cần chứng từ/đối soát độc lập.

### 11.5. Bất biến customer ID usable cho SALE

```sql
SELECT
    c.test_run_id,
    c.tenant_id,
    c.source_system,
    c.event_id,
    c.customer_id,
    CASE
        WHEN c.event_type = 'SALE'
         AND (
             c.customer_id IS NULL
             OR BTRIM(c.customer_id) = ''
         )
            THEN 'FAIL_REQUIRED_CUSTOMER'
        WHEN c.event_type = 'SALE'
            THEN 'PASS_CUSTOMER_VALUE_PRESENT'
        WHEN c.event_type = 'REFUND'
            THEN 'NOT_APPLICABLE_TO_REFUND'
        ELSE 'INSUFFICIENT_DATA'
    END AS customer_required_result
FROM dq_property.curated_events AS c
WHERE c.test_run_id = 'RUN1'
ORDER BY c.event_id;
```

**Kết quả:** E3 FAIL vì `"  "`. Đây là rule required-value, **không** chứng minh E1/E2/C1 đúng người. `BTRIM` có giới hạn với Unicode whitespace; nếu contract chuẩn hóa nhiều loại spaces khác, sử dụng normalization library/policy đồng nhất SQL/Java và kiểm chéo.

### 11.6. Đối soát amount giữa nguồn kỳ vọng và curated

```sql
SELECT
    e.event_id,
    e.expected_amount_vnd AS truth_amount_vnd,
    c.amount_vnd AS curated_amount_vnd,
    CASE
        WHEN c.event_id IS NULL
            THEN 'MISSING_CURATED_RECORD'
        WHEN e.expected_amount_vnd = c.amount_vnd
            THEN 'MATCH'
        ELSE 'VALUE_MISMATCH'
    END AS amount_reconciliation
FROM dq_property.expected_events AS e
LEFT JOIN dq_property.curated_events AS c
  ON c.test_run_id = e.test_run_id
 AND c.tenant_id = e.tenant_id
 AND c.source_system = e.source_system
 AND c.event_id = e.event_id
WHERE e.test_run_id = 'RUN1'
ORDER BY e.event_id;
```

Ở fixture, expected amount là independent synthetic truth của **test oracle**, không phải real-world proof. Production phải chọn nguồn đối chiếu có thẩm quyền; nếu data source và curated cùng bị bug transform, so hai bản sao có thể cho MATCH sai. Với FX, tolerance và rounding phải chốt theo contract, không dùng equality của binary floating-point một cách máy móc.

### 11.7. Kiểm toán tử join không làm nhân dòng

Khi join một sự kiện với nhiều bản ghi reference có hiệu lực chồng lấn, một event có thể thành hai dòng. Một bất biến bảo vệ:

```sql
-- Một bảng candidate/enriched_data ví dụ trong hệ thực có
-- (test_run_id, tenant_id, source_system, event_id).
SELECT
    test_run_id, tenant_id, source_system, event_id,
    COUNT(*) AS enriched_rows
FROM enriched_data
WHERE test_run_id = :run_id
GROUP BY test_run_id, tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

`enriched_data` là **bảng ví dụ bên ngoài schema DDL**, không tạo ở trên. Với một-to-many business relationship hợp lệ, grain phải gồm child ID. Chỉ coi `COUNT>1` là vi phạm nếu enriched contract quy định **một row per logical event**.

### 11.8. Kiểm schema và data version của phép đo

Đối soát source snapshot S1 với curated materialization M2 lấy từ S2 có thể báo sai dù cả hai hợp lệ. Một rule bất biến nên kiểm:

```text
expected.source_snapshot_id == curated.lineage.source_snapshot_id
expected.schema_version == evaluator.schema_version
expected.rule_set_version == evaluated.rule_set_version
expected.business_as_of == evaluated.business_as_of
```

Nếu version không khớp, báo `VERSION_SCOPE_MISMATCH`/U trước khi đưa ra quyết định P/F từ các con số. Một test fixture có sẵn data nhưng thiếu provenance không thể chứng minh pipeline tái lập kết quả đúng.

## 12. PostgreSQL: bất biến của kết quả P/F/U/N/A và mẫu số

### 12.1. Các rule instances bắt buộc phải được tạo từ expected scope

Để kiểm test suite không “xanh” do **không có kết quả**, cần inventory độc lập:

```sql
CREATE TABLE dq_property.expected_checks (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL,
    applicable_expected boolean,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ),
    FOREIGN KEY (
        test_run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_property.expected_events (
        test_run_id, tenant_id, source_system, event_id
    )
);

CREATE TABLE dq_property.rule_results (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMED_OUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ),
    FOREIGN KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ) REFERENCES dq_property.expected_checks (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    )
);
```

`applicable_expected=NULL` có nghĩa applicability **chưa xác định**, không phải FALSE. Nếu rule catalog/expected checks bị thiếu hoàn toàn, join này cũng không thể nhìn thấy lỗi; cần đối soát `expected_events × mandatory_rule_catalog` để phát hiện **configuration gap** trước khi tin mẫu số.

### 12.2. SQL phân biệt kết quả đã kiểm và kết quả bị thiếu

```sql
WITH verified AS (
    SELECT
        e.test_run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        e.rule_id,
        e.rule_version,
        e.mandatory,
        e.applicable_expected,
        r.execution_status,
        r.quality_outcome,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND e.applicable_expected IS FALSE
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND e.applicable_expected IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_property.expected_checks AS e
    LEFT JOIN dq_property.rule_results AS r
      ON r.test_run_id = e.test_run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
     AND r.rule_id = e.rule_id
    WHERE e.test_run_id = :run_id
)
SELECT
    test_run_id,
    tenant_id,
    source_system,
    event_id,
    rule_id,
    mandatory,
    applicable_expected,
    execution_status,
    quality_outcome,
    effective_outcome
FROM verified
ORDER BY event_id, rule_id;
```

**Định nghĩa thử nghiệm thận trọng:** N/A chỉ được nhận khi expected applicability=FALSE và proof tồn tại; P/F phải có expected applicability=TRUE; U cần reason; bất cứ kết quả thiếu/timeout/evidence invalid đều rơi vào `MISSING_RESULT` của **collector/gate**. Nếu evidence của applicability đổi trong quá trình chạy, phải version hóa expected rule instances và tái đánh giá; không sửa silently cùng run ID.

### 12.3. Bất biến tổng số quyết định

Nếu mọi expected check đã được accounting đúng một hàng effective state, với:

\[
N=P+F+U+NA+M
\]

`N` là **số expected rule instances**; `P`, `F`, `U`, `NA` là các effective outcomes và `M` là missing/invalid execution result. Công thức là phân hoạch theo taxonomy mà hệ thống định nghĩa, **không tự chứng minh** rules đúng. Nếu một trạng thái khác/NULL không được phân loại, phép kiểm có thể thất bại hoặc bị đếm nhầm; kiểm danh mục trạng thái và uniqueness.

```sql
WITH classified AS (
    -- Dùng CTE "verified" ở mục 12.2, giữ cột
    -- effective_outcome. Ở đây chỉ là tên CTE minh họa.
    SELECT * FROM verified
)
SELECT
    COUNT(*) AS expected_checks,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'PASS'
    ) AS passes,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'FAIL'
    ) AS fails,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS unknowns,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'MISSING_RESULT'
    ) AS missing_results
FROM classified;
```

Đoạn query này **chỉ chạy sau khi định nghĩa lại CTE `verified`** trong cùng câu lệnh SQL (PostgreSQL CTE không tồn tại qua statement). Đây là ví dụ minh họa phép phân hoạch, không phải script hoàn chỉnh đứng độc lập.

### 12.4. Mẫu số rule pass rate không được xóa unknown

Ví dụ 100 required rule instances:

```text
P = 80
F = 10
U = 5
NA = 3 (verified)
M = 2
N = 100

coverage_of_decidable_applicable = (80+10)/(80+10+5+2)
                                = 90/97 ≈ 92.78%
pass_share_among_decided = 80/(80+10) ≈ 88.89%
pass_share_of_all_expected = 80/100 = 80%
```

Ba tỷ lệ trả lời **các câu hỏi khác nhau**. Không gọi 88,89% là “88,89% toàn bộ dữ liệu đúng”, vì còn U/M và N/A. Đối với partial datasets có source manifest thiếu, denominator `N` cũng cần kiểm bao phủ source/evaluation cohorts; nếu expected checks rỗng do config lỗi, không thay mẫu số 0 bằng 100%.

### 12.5. Kiểm tính nhất quán giữa loại kết quả và evidence

Một tập thuộc tính nên bắt:

- `PASS` cần rule có áp dụng và evidence/metric đạt contract.
- `FAIL` cần rule có áp dụng, evidence khẳng định vi phạm và source snapshot đủ.
- `NOT_APPLICABLE` cần **applicability proof**, không chỉ một status từ evaluator.
- `INSUFFICIENT_DATA` cần reason và lịch recheck/owner nếu rule mandatory.
- `MISSING_RESULT` không thể đi vào tập verified P/F, dù file job log ghi success.
- Rule result phải gắn đúng event, `rule_version`, `input_snapshot_id`, `reference_version` để tái chạy.

Nếu `reference_ready=false` mà evaluator vẫn trả `FAIL: CUSTOMER_NOT_FOUND` cho một join rỗng, test về **result provenance** phải phát hiện sai dù SQL query chạy thành công.

## 13. PostgreSQL: kiểm bất biến biến đổi và đối chiếu nhiều cách tính

### 13.1. So sánh kết quả hai hướng độc lập

Giả sử transformation cho accepted SALE giữ amount VND không đổi. Một cách tính trực tiếp từ raw logical events đã dedup so với curated:

```sql
WITH raw_unique AS (
    SELECT
        tenant_id, source_system, event_id,
        MIN(amount_vnd) AS min_amount,
        MAX(amount_vnd) AS max_amount,
        COUNT(DISTINCT payload_hash) AS payload_variants
    FROM dq_property.raw_deliveries
    WHERE test_run_id = 'RUN1'
      AND event_type = 'SALE'
    GROUP BY tenant_id, source_system, event_id
),
raw_stable AS (
    SELECT
        tenant_id, source_system, event_id, min_amount
    FROM raw_unique
    WHERE payload_variants = 1
      AND min_amount = max_amount
),
curated_sales AS (
    SELECT tenant_id, source_system, event_id, amount_vnd
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
      AND event_type = 'SALE'
)
SELECT
    r.event_id,
    r.min_amount AS raw_amount,
    c.amount_vnd AS curated_amount,
    CASE
        WHEN c.event_id IS NULL THEN 'MISSING_CURATED'
        WHEN r.min_amount = c.amount_vnd THEN 'MATCH'
        ELSE 'AMOUNT_MISMATCH'
    END AS result
FROM raw_stable AS r
LEFT JOIN curated_sales AS c
  ON c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.event_id = r.event_id
ORDER BY r.event_id;
```

**Tiền điều kiện:** raw deliveries có stable payload/key, cùng run/source snapshot và contract `SALE amount unchanged`. Dùng `MIN/MAX` để tránh chọn bừa một phiên bản khi có conflict; nếu source revision cho phép thay amount có chủ đích, cần chọn **authoritative revision** theo source sequence, không lấy MIN/MAX làm giá trị thật. Query này không thấy curated `EXTRA`; dùng thêm query unexpected-key ở mục 11.2.

### 13.2. Test hoán vị không phải `ORDER BY`

SQL `SELECT` không cam kết thứ tự row nếu không có `ORDER BY`. Một property “đảo input vẫn ra cùng kết quả” phải so **tập có định danh và giá trị** theo canonical rules, không so chuỗi output row-order tùy ý. Dùng `EXCEPT` hai chiều hoặc FULL OUTER JOIN theo key:

```sql
WITH expected_set AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_property.expected_events
    WHERE test_run_id = 'RUN1'
),
curated_set AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
)
SELECT 'EXPECTED_NOT_CURATED' AS difference_kind, x.*
FROM (
    SELECT * FROM expected_set
    EXCEPT
    SELECT * FROM curated_set
) AS x
UNION ALL
SELECT 'CURATED_NOT_EXPECTED', y.*
FROM (
    SELECT * FROM curated_set
    EXCEPT
    SELECT * FROM expected_set
) AS y
ORDER BY difference_kind, event_id;
```

Kỳ vọng kết quả fixture: `EXPECTED_NOT_CURATED=E4` và `CURATED_NOT_EXPECTED=EXTRA`. `EXCEPT` xử lý **set semantics**, nên vẫn cần các unique/duplicate checks riêng nếu bảng không có PK hoặc duplicate delivery có thể lọt vào. Với các numeric values cần precision, chọn columns/domain cho comparison theo contract.

### 13.3. Tính aggregate theo group và toàn bộ

Với tập **unique logical events**, `SUM` có tính cộng được theo partitions rời, còn `AVG` cần weight. Một SQL kiểm count/sum:

```sql
WITH by_source AS (
    SELECT
        tenant_id,
        source_system,
        COUNT(*)::bigint AS n,
        SUM(amount_vnd) AS total
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
    GROUP BY tenant_id, source_system
),
combined AS (
    SELECT
        COALESCE(SUM(n), 0) AS from_groups_n,
        COALESCE(SUM(total), 0::numeric) AS from_groups_total
    FROM by_source
),
direct AS (
    SELECT
        COUNT(*)::bigint AS direct_n,
        COALESCE(SUM(amount_vnd), 0::numeric) AS direct_total
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
)
SELECT
    direct_n = from_groups_n AS count_invariant,
    direct_total = from_groups_total AS sum_invariant
FROM direct
CROSS JOIN combined;
```

Kiểm này đúng với bảng curated **dù dữ liệu curated đang sai**: nó chứng minh aggregate SQL nhất quán với chính bảng, không chứng minh completeness/accuracy. Đừng dùng nó làm oracle duy nhất. Nếu tính tổng với floating point, phép cộng có thể khác theo thứ tự do sai số; ưu tiên `NUMERIC` cho tiền và quy định tolerance nếu thực sự cần approximation.

### 13.4. Kiểm phí/thuế/đổi tiền với tolerance đã có lý do

Nếu `gross = net + tax` trong cùng đơn vị, kiểm exact numeric khi policy không cho làm tròn khác. Nếu mỗi line có rounding và total được rounding một lần, sự chênh lệch có thể hợp lệ; cần công thức/cấp rounding:

\[
\text{gross} = \sum_i \operatorname{round}_{\text{line}}(\text{net}_i+\text{tax}_i)
\]

hoặc:

\[
\text{gross} = \operatorname{round}_{\text{document}}\big(\sum_i \text{net}_i+\sum_i\text{tax}_i\big)
\]

Hai công thức **không luôn bằng nhau**. Property không được đòi equality của hai cách làm tròn khi business rule chỉ cho một cách.

### 13.5. Test nhiều cách tính cùng nguồn có thể bị correlated bug

Nếu hai implementation cùng gọi một thư viện đổi FX bị sai, differential test vẫn PASS. Nên có ít nhất một trong các oracle độc lập: bảng tỷ giá có hiệu lực được owner xác minh, chứng từ đã chốt, mẫu được expert review, hoặc tính thủ công với exact decimal. Differential equality là **bằng chứng nhất quán**, không tự là accuracy truth.

## 14. Stateful property testing cho pipeline, retry và event replay

### 14.1. Một hàm đúng chưa đủ nếu chuỗi thao tác sai

Hệ batch/stream thực tế có trạng thái:

```text
Source snapshot S1
  -> attempt A1 -> staging G1
  -> DQ gate -> publish G1
  -> consumer checkpoint C1

Failure: crash or timeout
  -> retry/replay A2
  -> must not duplicate logical effect or regress version
```

Thuộc tính phải được kiểm trên **chuỗi actions**, không chỉ trên input cuối:

```text
create event
ingest event
ingest duplicate
checkpoint
crash worker
restore
ingest duplicate again
publish
consumer applies event twice
```

Model state độc lập dùng để biết expected current keys, amounts, decision versions. Thực thi các actions vào system under test, so output/ledger sau **mỗi bước quan trọng**, không chỉ so count cuối cùng.

### 14.2. Bất biến theo trạng thái

| Bất biến | Áp dụng khi | Phản ví dụ |
| --- | --- | --- |
| **Current unique key** | Current projection, không phải history. | Sau retry có hai current rows cùng (tenant, source, event_id). |
| **Idempotent replay** | Cùng event ID/payload/version, consumer side effect idempotent. | Tổng amount cộng đôi sau duplicate delivery. |
| **Monotonic decision version** | Cùng event/rule, version được duyệt. | Event quyết định version 2 đã áp, version 1 đến sau và overwrite. |
| **Fencing/CAS** | Lease/epoch của writer và active pointer. | Worker token 41 commit sau worker 42. |
| **No partial visibility** | Publish boundary theo partition. | Reader thấy nửa G1 và nửa G2. |
| **Source accounting** | Manifest đã chốt. | Đã publish PASS khi vẫn thiếu expected source partition. |
| **Audit retention** | Decision/attempt ledger append-only. | Retry xóa failed attempt cũ, mất RCA. |
| **Consumer reconciliation** | Required downstream consumers đã nhận đủ. | Outbox gửi thành công nhưng mart ở seq cũ. |

Một test cần mô tả **transaction boundary**. Nếu giả định một snapshot nhất quán cho nhiều partitions nhưng hệ chỉ atomic theo partition, test “all-or-nothing toàn dataset” sẽ fail dù design contract chưa yêu cầu. Phải test đúng isolation/atomicity mà service công bố.

### 14.3. State-machine model thuần

Ví dụ mô hình tham chiếu:

```text
ModelState:
  logical_events : Map<LogicalKey, CanonicalPayload>
  current_decisions : Map<EventRuleKey, DecisionVersion>
  active_generations : Map<Partition, GenerationId>
  consumer_versions : Map<ConsumerEventRuleKey, DecisionVersion>
  accepted_key_set : Set<LogicalKey>
  quarantined_key_set : Set<LogicalKey>

Actions:
  Receive(event)
  ReceiveDuplicate(event)
  CorrectSource(eventKey, sourceRevision, newPayload)
  Validate(ruleVersion, snapshotVersion)
  Publish(generation, expectedActive, fenceToken)
  DeliverOutbox(eventId)
  ReplayConsumer(consumerId)
  CrashAndRestart(workerId)
```

Sau mỗi action, property checks:

1. Logical key không được nằm đồng thời trong accepted và quarantine **nếu disposition model định nghĩa hai tập loại trừ tại một version**.
2. Cùng payload delivery không làm tăng `accepted_key_set`.
3. Một correction source hợp lệ tạo version mới hoặc thay current value có audit, không xóa source history.
4. Publisher stale token không đổi `active_generations`.
5. Consumer applied version không giảm; duplicate decision event không tăng aggregate effect.

Nếu một event có thể thuộc **nhiều disposition theo thời điểm** (quarantined hôm qua, accepted sau sửa), phải khóa/so theo `decision_version`, không áp nguyên tắc “never in both” trên **toàn bộ lịch sử**.

### 14.4. Kiểm failure injection

| Vị trí bị crash | Kỳ vọng |
| --- | --- |
| Trước staging commit | Retry không tạo active incomplete. |
| Sau staging commit, trước checkpoint | Idempotent chunk/retry không cộng đôi. |
| Sau validation, trước publish | Current consumer chưa thấy generation chưa publish. |
| Sau publish COMMIT, trước ACK | Đọc ledger ra `ALREADY_PUBLISHED`, không tăng publish_seq lại. |
| Sau outbox insert, trước dispatch | Relay gửi lại nhưng consumer inbox dedup. |
| Sau consumer effect, trước ACK | Consumer retry không áp effect hai lần. |
| Source schema đổi giữa run | Run version-pinned không trộn schema; plan mới có provenance. |
| Concurrent writers A/B | Fencing token + CAS chặn old worker overwrite. |

**Đừng mô phỏng fail bằng việc chỉ throw exception trước khi commit**. Lỗi nguy hiểm nhất thường ở **commit đã xảy ra nhưng client không biết**, nên phải test uncertain outcome và idempotent reconciliation.

### 14.5. Không khẳng định exactly-once delivery chỉ từ property của current state

At-least-once delivery có thể hợp lệ nếu **exactly-once effect** được bảo đảm bởi inbox/transaction/ledger. Test assert số lần nhận message đúng một có thể sai mục tiêu; thay bằng:

```text
delivery_count >= 1
logical_effect_count == 1
current_authoritative_version == expected_version
```

Với external side effects (gửi email, chuyển tiền), cần idempotency key tại hệ đích hoặc compensation policy; database transaction nội bộ không đảm bảo exactly-once end-to-end.

## 15. Thuộc tính thời gian và tham chiếu thay đổi

### 15.1. As-of lookup không thể dùng giá trị mới nhất một cách mù

Ví dụ:

```text
09:00 reference C1 = ACTIVE
10:00 event E1 occurs
10:05 reference C1 = BLOCKED (valid from 10:05)
10:07 E1 arrives at processor
```

Nếu rule yêu cầu `CUSTOMER_ACTIVE_AT_EVENT_TIME`, event E1 phải đối chiếu C1 theo **10:00** với snapshot chứng minh interval có hiệu lực, không theo latest tại 10:07. Property:

```text
For any event t strictly inside [valid_from, valid_to):
  asOfLookup(referenceHistory, t)
    == referenceVersionCovering(t)
```

Test ranh giới **t=valid_from** (inclusive) và **t=valid_to** (exclusive). Sai một dấu `<=` có thể làm cùng event khớp hai intervals tại boundary.

### 15.2. Snapshot không đủ không được cho FAIL referential existence

Một negative property:

```text
event_at = 10:00
reference_complete_through = 09:55
lookup matched rows = 0

expected: INSUFFICIENT_DATA
for CUSTOMER_REFERENCE_EXISTS
```

Source watermark event đã qua 10:00 không chứng minh **reference CDC** đã đầy đủ tới mốc đó. Muốn FAIL “customer không tồn tại”, cần chứng minh full keyspace/tenant/reference snapshot/valid-time coverage và policy closed-world.

### 15.3. Cùng event, cùng snapshot → deterministic

\[
DQ(e, r, v, s) = DQ(e, r, v, s)
\]

`e`: immutable event payload; `r`: rule ID; `v`: rule version; `s`: reference snapshot. Đây là kỳ vọng deterministic **nếu evaluator không phụ thuộc clock/random/external mutable state**. Nếu rule timeliness dùng `evaluated_at` hoặc deadline động, phải **ghim thời điểm đánh giá** vào test/context; không giả định hai lần chạy sau một giờ vẫn phải có outcome cũ.

### 15.4. Reference correction hồi tố phá vỡ tính “replay always same”

Giả sử ngày hôm sau registry sửa C1 thành BLOCKED có hiệu lực từ 09:30. Với snapshot R10 ban đầu, event E1 10:00 là PASS; với R11 correction, E1 chuyển FAIL. Property đúng:

```text
same event, same rule, same reference snapshot => same result
new approved reference snapshot may revise decision
revision must increment decision_version
old decision must remain auditable
consumer must not apply older revision after newer revision
```

Đừng viết test “kết quả cùng event ID không bao giờ đổi”: nó sẽ ngăn hệ xử lý lỗi thực tế sau khi truth được sửa.

### 15.5. Tính kịp thời có business calendar

SLA 15 phút có thể tính:

```text
deadline = event_at + 15 minutes
on_time if published_at <= deadline
```

Nhưng một service khác có SLA “15 phút làm việc” hoặc loại trừ ngày nghỉ, trì hoãn cutoff, grace period cho late event. Generator phải sinh timestamp sát deadline, timezone/DST/boundary, và test business calendar version. Không lấy phép cộng wall-clock đơn giản làm oracle nếu SLA theo giờ làm việc.

### 15.6. Monotonicity có điều kiện

Với cùng event_at và deadline:

- `published_at` từ đúng hạn thành trễ không thể cải thiện `PASS_timeliness`.
- Tăng lag vượt deadline có thể đổi PASS→FAIL.
- Nhưng **lặp lại kiểm lúc khác** sau khi event đã publish không được tự thay event time/published_at lịch sử.

Một backfill sửa completeness hiện tại cũng **không xóa** sự kiện SLA trễ đã xảy ra. Test phải phân biệt `historical_timeliness_outcome` và `current_dataset_completeness`.

### 15.7. Dữ liệu trống và trường hợp không áp dụng

Một partition có expected 0 events vì ngày nghỉ đã duyệt có thể PASS control total 0. Nhưng một partition chưa có expected manifest và received=0 phải U/configuration gap, không tự N/A hay PASS. Sinh cả hai trường hợp; oracle dùng **source calendar/manifest**, không lấy observed counts làm tiền đề.

## 16. Kiểm thử accuracy và detector: cần ground truth độc lập

### 16.1. Thuộc tính “hai nguồn khớp” chưa chứng minh đúng thực tế

Source `orders` và curated `revenue` có thể cùng lưu một amount sai do lỗi nhân tỷ giá ×10 trước khi tách pipeline. SQL join hai bên thấy amounts bằng nhau nhưng **accuracy thực tế vẫn FAIL**. Các thuộc tính đối chiếu giữa bản sao chủ yếu kiểm **consistency**; muốn kiểm accuracy phải chọn chứng cứ độc lập như hóa đơn đã phát hành, sao kê, hợp đồng, hệ master có thẩm quyền theo đúng thời điểm.

**Đường dẫn chứng cứ** nên ghi:

```text
event_id / stable source key
business_as_of
reference_snapshot_id
truth_document_id / truth_source
truth_grain
unit/currency and rounding
rule_id + version
evidence_ref + evaluated_at
```

### 16.2. Bộ truth sample phải cân bằng những gì?

Một tập 100 case gồm 99 bản ghi bình thường và 1 bất thường không đủ kiểm detector phân biệt các ngoại lệ hợp lệ. Nên lấy:

- Một nhóm random đại diện cho phân phối thực tế nếu muốn ước lượng tỷ lệ lỗi.
- Các **strata có chủ đích**: source/tenant/type/version, giá trị cực đoan, mẫu null, missing reference, refunds, ngày lễ.
- Negative cases (lỗi đã xác minh) và **hard negatives** (bất thường nhưng hợp lệ).
- Cases mà rule dự đoán PASS để tìm false negatives, không chỉ xem các alert.
- Cases U/MISSING để đánh giá đo lường coverage.

Khi oversample lỗi để tăng sức kiểm thử, **không** dùng tỷ lệ lỗi trong sample như prevalence ngoài production nếu không có trọng số/thống kê phù hợp.

### 16.3. Ma trận phát hiện lỗi

Với ground-truth labels chỉ gồm **thật sự sai** và **thật sự đúng** (loại U khỏi ma trận nhị phân và báo U coverage riêng):

| Truth | Detector báo FAIL | Detector báo PASS |
| --- | --- | --- |
| Dữ liệu thật sự sai | True positive (TP) | False negative (FN) |
| Dữ liệu thật sự đúng | False positive (FP) | True negative (TN) |

\[
\mathrm{precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\qquad
\mathrm{FNR}=\frac{FN}{FN+TP}
\]

Với mẫu số 0, kết quả metric **không xác định** hoặc dùng quy ước được khai báo; không tự gán 100% rồi tuyên bố detector hoàn hảo. Cần tách detection performance khỏi dữ liệu chưa đủ ground truth, độ tin cậy annotation và tính đại diện của sample.

### 16.4. Một ca báo sai nguy hiểm

Rule `AMOUNT_NONNEGATIVE` đánh mọi bản ghi số âm là FAIL. Trong source có:

```text
SALE amount=-100 -> confirmed invalid
REFUND amount=-100 -> confirmed valid
```

Detector sẽ có **FP với refund** nếu bỏ subtype. Một PBT test chỉ sinh positive SALE và negative SALE không bắt được false positive này; cần generator chứa **legitimate business exceptions** và oracle độc lập. Cách sửa là **conditional rule theo loại**, không tăng ngưỡng để che lỗi.

### 16.5. Test mutation để đo sức phát hiện của bộ test

*Mutation testing* cố ý thay code/rule, ví dụ:

- `<` thành `<=` tại boundary.
- `AND` thành `OR` trong applicability.
- Bỏ điều kiện `tenant_id` khỏi JOIN.
- Đổi `event_at` sang `ingested_at`.
- Đổi `COUNT(DISTINCT event_id)` thành `COUNT(*)`.
- Bỏ kiểm `NULL/blank`.
- Đổi “missing reference trước ready = U” thành FAIL.
- Thay idempotent upsert thành append.

Một bộ PBT tốt nên **fail với các mutations sai** đó. “Mutation score cao” vẫn không thay oracle nghiệp vụ hay test end-to-end; **mutant survived** có thể là test gap, mutant tương đương, hoặc vùng code không áp dụng. Lưu phân tích thay vì chỉ một con số.

### 16.6. Kiểm test của chính bộ test

Property tests cũng có bug. Một kiểm khẳng định `assert True`, một generator luôn trả cùng record và một oracle gọi lại production function đều có thể “xanh”. Trong code review, kiểm:

1. Ít nhất một **negative fixture** làm property fail với implementation có bug đã biết.
2. Mỗi lớp input quan trọng được tạo/quan sát (coverage labels/histograms).
3. Oracle độc lập hoặc metamorphic relation được chứng minh.
4. Failures lưu seed/counterexample và chạy lại được.
5. Không nuốt `AssertionError` trong handler rồi ghi test PASS.
6. Không skip toàn bộ cases do `assume` quá hẹp.
7. Thời gian test/iteration budget và timeout không khiến build âm thầm bỏ test.

## 17. Đưa PBT và bất biến vào CI/CD, data contract và giám sát

### 17.1. Nhiều tầng kiểm thử có vai trò khác nhau

| Tầng | Dữ liệu và công cụ | Mục tiêu |
| --- | --- | --- |
| **Unit/example** | Fixtures nhỏ, Java/JUnit hoặc tương đương. | Ghi rõ kỳ vọng ở boundary đã biết. |
| **Property/mutation** | Generators domain, Java 17/PBT framework. | Phát hiện lớp phản ví dụ và sai applicability. |
| **SQL invariant** | PostgreSQL test schema, static snapshots. | Set equality, grain, null, joins, references. |
| **Integration** | Parser → rules → DB → outbox. | Đảm bảo các thành phần dùng cùng contract/version. |
| **Stateful/failure injection** | Retry, concurrent writers, replay, CDC gaps. | Idempotency, fencing, atomic publish/retraction. |
| **Shadow/canary** | Dữ liệu thực được kiểm với phiên bản rule mới, không tự chặn. | FP/FN, performance/coverage trước hard gate. |
| **Production DQ monitor** | Expected partitions/events, evidence, KPI. | Phát hiện dữ liệu thực sai, thiếu, trễ, drift. |

PBT chạy trên generated fixtures không thay thế profiling và giám sát dữ liệu sản xuất; prod monitor không thay thế test code khi nâng phiên bản rule.

### 17.2. Một pipeline CI mẫu

```mermaid
flowchart TD
    A["Change to rule / parser / transform"] --> B["Static checks + contract review"]
    B --> C["Example + edge fixtures"]
    C --> D["Seeded property/mutation tests"]
    D --> E["PostgreSQL set invariants + reconciliation"]
    E --> F["Integration/stateful replay tests"]
    F --> G{"All mandatory tests complete and pass?"}
    G -->|No or missing| H["Block release + counterexample/evidence"]
    G -->|Yes| I["Shadow/canary on stratified data"]
    I --> J{"FP/FN, coverage, latency acceptable?"}
    J -->|No/unknown| K["Review or rollback plan"]
    J -->|Yes| L["Approved rollout + production DQ gates"]
    L --> M["Monitor manifest, U/MISSING, drift and SLA"]
```

Điểm quan trọng: **bước kiểm bị thiếu/timeout phải chặn release theo test policy**, không được tính như 0 failures. Hệ thống có thể cho phép waiver/risk acceptance nhưng phải có owner/approval/expiry và lưu outcome gốc, không sửa kết quả TEST_FAIL thành TEST_PASS.

### 17.3. Cấu hình test chạy nhanh và test chạy sâu

Một policy minh họa:

```yaml
suite_id: "DQ_RULE_PROPERTIES"
suite_version: "v2"
quick_ci:
  deterministic_seeds: [20261210, 20261211]
  iterations_per_property: 1000
  timeout_policy: "FAIL_CI_NOT_SKIP"
nightly:
  deterministic_seed_count: 20
  iterations_per_property: 20000
  include_stateful_failures: true
  include_reference_late_corrections: true
release:
  require_all_mandatory_properties: true
  require_sql_invariant_fixtures: true
  require_fixed_regression_counterexamples: true
  require_contract_version_approval: true
```

Số vòng và seeds trên **chỉ minh họa**, không có threshold universal. Chọn theo thời gian/chi phí/risk và đo **classes covered**, mutation sensitivity, timeout/flake rate. Một suite 20.000 iterations nhưng chỉ sinh một nhóm user luôn đúng chưa đáng tin hơn 1.000 cases có cấu trúc tốt.

### 17.4. Các KPI kiểm thử và sức khỏe phép đo

| KPI | Mẫu số/đơn vị | Diễn giải |
| --- | --- | --- |
| `property_execution_coverage` | Properties đã chạy có kết quả / expected mandatory properties. | Bắt test bị skip/missing. |
| `valid_case_rate` | Cases thỏa precondition / generated cases. | Phát hiện generator có quá nhiều discard. |
| `edge_class_coverage` | Classes/boundaries được quan sát / expected classes đã định nghĩa. | Phát hiện thiếu ca khó. |
| `mutation_kill_rate` | Mutants sai bị test bắt / non-equivalent mutants được xét. | Độ nhạy bộ test với lỗi code. |
| `counterexample_reproduction_rate` | Failures tái hiện được / total failures. | Chất lượng seed/fixture/provenance. |
| `flaky_test_rate` | Runs cùng input/version cho kết quả không ổn định / total repeated runs. | Phát hiện clock/race/shared mutable fixture. |
| `rule_decision_coverage` | Rule P/F có evidence / expected applicable instances. | Độ bao phủ đánh giá dữ liệu. |
| `source_arrival_coverage` | Expected source IDs đã nhận / expected IDs. | Dữ liệu đến đủ hay chưa. |
| `verified_false_fail_rate` | FP đã truth-review / predictions FAIL đã truth-review. | Chất lượng detector theo sample. |
| `production_dq_fail_rate` | Records/rule instances FAIL có proof / đúng expected applicable population. | Chất lượng dữ liệu ngoài production. |

**Không gộp** `property_execution_coverage` với `production_dq_fail_rate`. Một cái đo test suite có chạy, cái kia đo dữ liệu thật có lỗi. Mọi tỷ lệ phải ghi ngày, source, tenant, grain, rule version, sampling method và evidence readiness.

### 17.5. Khi một test bị flake

Nguyên nhân thường gặp:

- Dùng `Instant.now()` ở oracle thay vì thời gian cố định.
- Reference API trả snapshot khác giữa hai lần.
- Database test chia sẻ schema/transactions chạy song song.
- Sinh dữ liệu random không seed hoặc seed log thiếu generator version.
- Sort/order không xác định hoặc dùng floating-point aggregation.
- Race condition/consumer outbox chưa được đồng bộ khi assertion chạy.
- Timing test đòi “xong trong 10 ms” trên môi trường CI không kiểm soát tải.

Không xử lý flake bằng `catch(Exception) { }`, tăng retry vô hạn hoặc bỏ assertion khó. Đóng băng clock/snapshot, cô lập fixture theo run ID, dùng eventual assertion với deadline hợp lý khi test async, và điều tra race thật.

### 17.6. Contract change và tránh test chấm sai lịch sử

Một rule `CUSTOMER_REQUIRED` v2 mở rộng từ SALE sang REFUND sẽ làm outcome của refund đổi N/A→PASS/FAIL. Điều đó **không tự là regression**, nếu policy thay đổi đã được duyệt. Test suite cần:

- Test **v1 fixture** theo semantics v1 cho dữ liệu v1 khi còn được hỗ trợ.
- Test **v2 fixture** theo semantics v2.
- So **migration impacts** và expected cohorts, có owner approval.
- Không đổi test expected sau khi thấy build fail nếu không có cơ sở contract.
- Ghi rule/canonicalizer/reference/threshold version trong reports.

### 17.7. Quarantine test result và test evidence

Một property fail có thể sinh một source-like record chứa dữ liệu nhạy cảm. Không đẩy nguyên payload vào kênh thông báo công khai. Lưu:

```text
test ID, seed, iteration, generator version
minimal counterexample ref with ACL
property preconditions
expected/actual result + reason code
rule/schema/reference versions
query/source snapshot IDs
stack trace for software faults, sanitized
owner, issue/incident ID, rerun link
```

Phân biệt `test failure artifact` với `production quarantine case`. Một input synthetic không nên bị lẫn vào bảng dữ liệu thật/scorecard production.

## 18. Sai lầm phổ biến và quy trình xử lý khi property thất bại

### 18.1. Các anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| “Càng nhiều random cases càng chứng minh đúng.” | Generator có thể chỉ sinh happy path, oracle sai. | Class labels, boundary generators, độc lập hóa oracle. |
| Bỏ mọi case không hợp lệ bằng `assume`. | Tỷ lệ discard cao, suite gần như không chạy. | Valid-by-construction + explicit invalid mutations. |
| Để test tính expected bằng chính hàm đang test. | Circular oracle, dễ luôn PASS. | Reference model/ground truth/metamorphic relation độc lập. |
| Assert mọi amount âm là FAIL. | False positive cho refund/adjustment hợp lệ. | Conditional rule theo event type/version. |
| Assert mọi current customer ID duy nhất trong append-only history. | Nhầm nhiều versions hợp lệ thành duplicate. | Scope current projection và logical grain đúng. |
| Assert count source = count curated. | Missing và unexpected keys bù nhau, quarantine/dedup khác grain. | Expected key-set accounting và reconciliation. |
| Dùng `COUNT(*)` trên raw deliveries để đo events. | Retry broker thành business event mới. | Logical event ID + source namespace + version. |
| U hoặc missing result được coi PASS. | Coverage giảm nhưng score tăng giả. | Expected rule inventory, P/F/U/N/A/M tách rõ. |
| Gán N/A khi discriminator/reference chưa biết. | Bỏ sót rule thực sự cần chạy. | Applicability TRUE/FALSE/UNKNOWN có proof. |
| Reference lookup mới nhất cho mọi event lịch sử. | Replay và late event sai as-of. | Snapshot-pinned temporal join đúng business time. |
| Mọi replay phải cho cùng outcome mãi mãi. | Không hỗ trợ retroactive truth correction. | Pin versions; cho decision revision có audit. |
| Dùng `Double` cộng/so tiền exact. | Sai số làm test flake hoặc chấp nhận sai tiền. | `NUMERIC/BigDecimal` + rounding policy. |
| So kết quả SQL theo row order không cố định. | Fails giả ngẫu nhiên. | So set/key hoặc sort có ổn định. |
| Shrink phá vỡ tiền điều kiện. | Phản ví dụ cuối không còn cùng bug. | Domain-aware shrinking, recheck precondition. |
| Chỉ lưu seed không lưu generator version. | Không tái hiện sau refactor. | Seed + shrunk case + snapshots/versions. |
| Unit tests PASS = data production sạch. | Test code không đo dữ liệu đang chảy. | Production DQ checks + profiling/manifest monitoring. |
| Test tất cả rows đã nhận, không thấy source partition vắng. | Dataset missing không có ở mẫu số. | Expected partitions/events độc lập. |
| Run tests từ state dùng chung giữa jobs. | Race/flakiness, dữ liệu fixture nhiễm. | Isolated test run IDs/transaction/snapshot. |
| Catch test exception rồi ghi PASS. | Lỗi nghiêm trọng bị che giấu. | Execution FAIL/MISSING và fail CI theo policy. |
| Test idempotency nhưng không mô phỏng crash sau COMMIT. | Bỏ sót double effects khi client timeout. | Failure injection trước/sau commit và ACK. |
| Chỉ xét alerted cases để đo precision/recall. | Không tìm được false negatives. | Truth sampling cả predicted PASS/FAIL. |
| Dùng cùng function cho hai “độc lập” implementations. | Correlated bug không bị phát hiện. | Independent source/reference, differential + truth review. |
| Đổi expected test khi production fail để “xanh”. | Biến bug thành contract không duyệt. | Review business policy, rule version/approval. |

### 18.2. Runbook xử lý một property FAIL

**Bước A — Xác định đó là test fail có giá trị hay lỗi hạ tầng.**

1. Xác minh test ID, seed, iteration, generator version và số cases thực sự chạy.
2. Đọc minimal counterexample, class labels, schema/rule/reference versions.
3. Phân biệt `AssertionError` do property vi phạm với timeout/DB unavailable/fixture load lỗi.
4. Chạy lại **đúng input/seed/version/snapshot** trong môi trường cô lập nếu được phép.
5. Nếu không tái hiện, xem clock, random state, database isolation, asynchronous consumer và race.

**Bước B — Kiểm tính đúng của property và oracle.**

1. Đọc contract tại thời điểm hiệu lực, có owner phê duyệt.
2. Xác định grain: event delivery, logical event, current entity, partition hay window?
3. Kiểm tiền điều kiện: nguồn đầy đủ, reference ready, type/version biết rõ, đúng business time.
4. Xác minh oracle **không dùng cùng bug** với SUT.
5. Kiểm trường hợp ngoại lệ hợp lệ: refund, zero amount, ngày nghỉ, partial payload, reference correction.
6. Nếu property quá rộng, sửa **specification trước khi sửa SUT**, ghi rationale và regression case để chống lặp.

**Bước C — Thu nhỏ phản ví dụ và sửa.**

1. Shrink giữ tiền điều kiện và cùng failure mechanism.
2. Xác định bug nằm ở parser, conditional rule, join, state persistence, retry hay collector.
3. Viết một fixed regression example từ phản ví dụ nhỏ.
4. Sửa implementation bằng versioned change; không thay đổi lịch sử rule mù.
5. Chạy example, property, SQL invariant, integration và stateful test liên quan.
6. Kiểm những test khác được dự kiến thay đổi outcome, tránh side effects không mong đợi.

**Bước D — Hậu kiểm và đóng vòng phản hồi.**

1. Kiểm data production nào có khả năng bị ảnh hưởng; không coi synthetic test failure là toàn bộ production corrupted.
2. Tìm affected source snapshots/partitions/tenants/rule versions bằng lineage.
3. Nếu dữ liệu đã publish sai, tạo backfill/re-evaluation plan với quarantine/consumer reconciliation theo policy.
4. Đo error/unknown/coverage trước–sau trên cùng cohort, không thay denominator âm thầm.
5. Ghi RCA, owner, corrective/preventive actions và observation window.
6. Đóng issue khi test tái hiện PASS với fix, impacted data/consumers đã được xử lý hoặc residual risk có phê duyệt.

### 18.3. Mẫu failure record

```yaml
property_id: "SALE_CUSTOMER_REQUIRED_NONBLANK"
property_version: "v2"
test_status: "FAILED"
generator:
  version: "gen-sales-v4"
  seed: 20261210
  iteration: 1834
input:
  event_type: "SALE"
  customer_id: "  "
  schema_version: "v1"
expected:
  quality_outcome: "FAIL"
  reason_code: "REQUIRED_CUSTOMER_ID_MISSING_OR_BLANK"
actual:
  quality_outcome: "PASS"
rule_set_version: "orders-dq-v5"
affected_scope: "T1/SALES_A/S1"
evidence_ref: "restricted-counterexample-1834"
owner: "orders-dq-maintainer"
incident_state: "TRIAGE"
```

Nội dung là ví dụ, không phải kết quả thực tế đã chạy từ bài này. Hệ thống production cần thêm classification test/infra, affected manifest, source checkpoint, fix commit/version và chặng recheck. Không log raw PII hoặc secrets.

### 18.4. Ghi nhận false positive và false negative

Nếu một property fail vì **test specification sai**, đánh `INVALID_PROPERTY_SPEC` với rationale; không ghi `PRODUCTION_DATA_FAIL` khi chưa có truth evidence. Nếu phát hiện production rule thiếu phân nhánh refund, cần đánh giá cả FP và FN theo business cohorts sau khi sửa. Ghi owner và phê duyệt; không xóa ticket hoặc sửa nhãn truth để làm số đo đẹp.

### 18.5. Khi property đã PASS nhưng pipeline còn lỗi

Một regression property về customer ID có thể PASS sau fix, nhưng:

- Producer vẫn gửi thiếu 50 expected events.
- Registry reference chưa ready, customer-existence rule còn U.
- Consumer chưa nhận decision revision.
- Timeliness SLA lịch sử đã bị vi phạm.
- Một batch khác đang dùng rule version cũ.

Do đó bước release/incident closure cần **manifest coverage, version rollout, quality gate và consumer reconciliation**, không chỉ thông báo “10.000 property tests passed”.

## 19. Bài thực hành có đáp án

### Bài 1 — Phân biệt ví dụ và thuộc tính

Có test `customerRequired(SALE,"C1")==PASS`. Hãy viết ít nhất ba thuộc tính tổng quát có thể kiểm trên dữ liệu sinh.

**Đáp án:** (1) SALE/v1 với customer ID string usable → PASS; (2) SALE/v1 với ID null/blank theo policy → FAIL; (3) REFUND/v1 → N/A cho **rule SALE customer**; (4) type/version chưa biết → U; (5) thay amount không làm thay outcome của customer-required rule. Phải giữ schema/type applicability xác định; nếu customer ID có format sai nhưng không rỗng, cần validity rule riêng.

### Bài 2 — Tìm tiền điều kiện bị thiếu

Một property viết: “Mọi record có amount âm đều là lỗi”. Fixture `SALE -100` và `REFUND -100` được sinh.

**Đáp án:** property sai vì thiếu `event_type` và sign policy. Với hợp đồng ví dụ, SALE âm → FAIL, REFUND âm → PASS amount-domain. Một loại khác chưa đăng ký → U/unsupported contract, không tự FAIL amount.

### Bài 3 — Idempotence không đủ chứng minh định danh

`normalize("A 1")="A1"` và `normalize("A1")="A1"`; chạy normalize thêm lần nữa không đổi.

**Đáp án:** hàm có thể thỏa `N(N(x))=N(x)` nhưng vẫn **gộp hai business IDs** không được hợp đồng coi tương đương. Cần property về **preservation of semantic identity** trên các cặp keys được truth-labeled khác nhau, cùng tenant/namespace. Không chỉ test idempotency normalization.

### Bài 4 — Shrink phản ví dụ duplicate

Tạo 100 events, sau retry tổng tăng 1.200. Test shrink loại còn hai deliveries có cùng `event_id=E5` và amount=600.

**Đáp án:** phản ví dụ tối thiểu có một logical event được nhận hai lần; expected current aggregate=600, actual=1.200 nếu bug append twice. Giữ tenant/source/event payload hash và idempotency key; nếu bỏ event ID, bạn có thể làm mất bug gốc. Thêm regression test cả trước và sau COMMIT.

### Bài 5 — Hai counts bằng nhau vẫn thiếu dữ liệu

Manifest có IDs E1–E4; curated có E1,E2,E3,EXTRA. Mỗi bên 4 rows.

**Đáp án:** count invariant PASS, nhưng `expected_minus_curated={E4}`, `curated_minus_expected={EXTRA}`. Source completeness/lineage chưa đạt. Dùng hai hướng `EXCEPT` hoặc anti-join; kiểm manifest source snapshot và unexpected-key policy. Không cho publish từ equality count.

### Bài 6 — Raw delivery count khác business event count

Raw log có E1, E2, E3, E3 gửi lại với cùng payload hash.

**Đáp án:** `raw_delivery_count=4`, `distinct_logical_event_count=3`. Lặp delivery có thể hợp lệ theo at-least-once transport nhưng current projection không được nhân đôi. Nếu cùng event ID có payload khác, cần source revision/conflict policy, không tự xóa một bản.

### Bài 7 — Tính coverage và score đúng mẫu số

Có 100 expected rule instances: P=80, F=10, U=5, N/A verified=3, MISSING=2.

**Đáp án:** `P+F+U+NA+M=100`; coverage của rule áp dụng có kết luận P/F = `90/97≈92,78%` nếu chỉ 3 N/A được chứng minh; pass share trên 90 kết luận P/F = `80/90≈88,89%`; pass share trên toàn 100 expected = 80%. Các tỷ lệ khác nhau không được gộp thành “data quality 88,89%”.

### Bài 8 — Điều kiện chưa biết không phải N/A

Rule customer reference áp với SALE; event có `event_type=null`, `customer_id=null`.

**Đáp án:** `EVENT_TYPE_REQUIRED` có thể FAIL theo contract; `SALE_CUSTOMER_REQUIRED` = U vì chưa xác định nhánh. `NOT_APPLICABLE` chỉ khi biết đó là REFUND hay loại khác đã được contract công nhận không thuộc scope.

### Bài 9 — Test reference missing với watermark chưa đủ

Event ở 10:00, reference state chỉ có coverage tới 09:55; lookup không tìm thấy customer.

**Đáp án:** `CUSTOMER_REFERENCE_EXISTS=INSUFFICIENT_DATA`. Test FAIL sẽ là false positive nếu chỉ nhìn kết quả JOIN rỗng; cần source/key-range/time readiness. Khi snapshot chốt tới 10:00 và closed-world rule được chứng minh, không thấy key có thể FAIL.

### Bài 10 — Rule không đổi khi trường không liên quan đổi

Giữ SALE/v1, customer ID C1. Đổi amount từ 100.000 thành 200.000.

**Đáp án:** rule customer-required phải có **cùng outcome và reason class**; rule amount vẫn đánh riêng. Nếu customer-required thay đổi, khả năng implementation phụ thuộc sai vào amount hoặc test fixtures làm đổi thêm thuộc tính khác. Đây là metamorphic non-interference.

### Bài 11 — Property về AVG khi chia partition

Partition A có values `1,3`; partition B có value `10`. Tính average A/B rồi lấy average của hai averages.

**Đáp án:** A average=2, B average=10; average-of-averages=(2+10)/2=6 là **sai** average toàn tập. Average chung=(1+3+10)/3=14/3≈4,67. Weighted formula `(2×2+1×10)/(2+1)=14/3`. Sinh partitions không cùng số phần tử để test bắt bug này.

### Bài 12 — Rounding trong phép đổi tiền

Tổng amount của các lines sau làm tròn riêng khác tổng amount làm tròn một lần. Một test assert hai cách bằng nhau và FAIL.

**Đáp án:** test specification có thể sai. Phải chọn **cấp rounding được business contract duyệt**, exact currency scale, rate type/date/version. So SUT với một oracle độc lập theo cùng công thức; không đổi tolerance tùy ý cho test xanh.

### Bài 13 — Unit test PASS nhưng source không đến

Một pipeline có 10.000 property tests PASS, nhưng manifest kỳ vọng 5 partitions và ingest chỉ có 4.

**Đáp án:** test suite có thể chứng minh hàm đúng với fixtures, còn **source arrival completeness chưa đạt**. Thêm property/invariant đối soát expected partitions, watermark/manifest và gate; nếu source chốt thiếu partition thì completeness FAIL, nếu chưa chốt thì U cho phép đo liên quan. Không tự publish.

### Bài 14 — Kiểm replay sau commit nhưng trước ACK

Publisher đã COMMIT con trỏ `P→G2` và outbox event E2. Client timeout chưa nhận ACK, sau đó retry.

**Đáp án:** kiểm active pointer/outbox ledger và trả `ALREADY_PUBLISHED` cho cùng generation/decision; không tạo publish_seq mới hoặc cộng external side effect lại. Test phải inject fault **sau COMMIT**; chỉ test crash trước commit sẽ bỏ sót bug.

### Bài 15 — Decision revision sau sửa reference hồi tố

Event 10:00 đã PASS theo R10; owner sửa reference với hiệu lực từ 09:30, nên FAIL theo R11. Test cũ assert `same event ID => same result forever`.

**Đáp án:** test cũ sai về precondition: outcome deterministic **theo cùng snapshot**, không phải mọi snapshot. Cần lưu R10 PASS, R11 FAIL như hai decision versions, consumer version guard không cho phiên bản cũ overwrite mới. Nếu source truth không chắc, U/review theo policy.

### Bài 16 — False positive và false negative

Truth review có TP=36, FP=9, FN=4, TN=51; các cases U được thống kê riêng.

**Đáp án:**

```text
precision = 36/(36+9) = 80%
recall = 36/(36+4) = 90%
FPR = 9/(9+51) = 15%
FNR = 4/(4+36) = 10%
```

Không dùng 100 review cases này làm dữ liệu ước lượng error prevalence nếu sample đã cố ý oversample alerts. Muốn đánh giá reliability cần xem độ tin cậy nhãn, sampling bias và coverage của U.

### Bài 17 — Phân biệt test và production score

Team báo `property_execution_coverage=100%` và `production_dq_pass_share=100%` trên các records đã được phép kiểm. Source manifest chưa sẵn, 30% events vẫn thiếu.

**Đáp án:** con số đầu tiên có thể là 100% test chạy, **không nói gì về source completeness**; pass share trên subset không chứng minh dữ liệu toàn bộ đúng. Ghi source arrival U/coverage thấp, expected event count và rule-instance denominator, tiếp tục monitoring. Đừng đổi U thành N/A để tăng score.

### Bài 18 — Kế hoạch kiểm thử một hệ DATA_QUALITY

Bạn cần kiểm pipeline nhận orders, references và batch/stream, có retry và SLA. Hãy đề xuất bộ thuộc tính, cách sinh input, oracle, runtime tests, metrics và release criteria.

**Đáp án kế hoạch:**

1. **Contract:** mô tả grain, subtype, schema/rule versions, business time, source/ref completeness và source ownership.
2. **Generators:** valid-by-construction SALE/REFUND; mutations null/blank/0/negative, wrong types, Unicode, key collisions, late events, reference overlap/gap, duplicate/out-of-order delivery.
3. **Pure rules:** PBT required customer và amount domain với P/F/U/N/A, reason/evidence; test non-interference/determinism/normalization idempotency.
4. **Relational invariants:** set equality expected/curated, duplicate logical key, amount reconciliation, no cross-tenant leakage, source expected partitions.
5. **Temporal tests:** event-time as-of, watermark not-ready→U, boundary inclusive/exclusive, correction snapshot R10→R11 with decision versions.
6. **Stateful tests:** crash before/after commit, retry, dedup inbox, stale fencing token, CAS publish, consumer checkpoint/replay.
7. **Oracle:** independent truth/reference snapshots, test model, reviewed exceptions và metamorphic relations có tiền điều kiện; không dùng SUT để tạo expected output.
8. **Shrinking:** giữ stable IDs, temporal/version conditions, log seed/generator version và minimal counterexample ref; thêm fixed regression.
9. **CI gates:** mandatory property/SQL/integration/failure injection phải thực thi và PASS; missing/timeout không tự thành PASS, waiver cần approval.
10. **Production monitoring:** expected source/measurement/consumer coverage, verified P/F/U/N/A/M, FP/FN, SLA/drift/rollback; versioned incident trail.
11. **Scope of repair:** nếu phát hiện bug, xác định affected partitions/tenants/source versions, rebuild và reconcile, không chỉ sửa test.
12. **Closure:** test tái hiện với fix; dữ liệu bị ảnh hưởng đã được xử lý hoặc risk accepted; consumers/derived outputs đã đối soát theo policy.

**Kết luận thực hành:** property-based testing không thay thế khả năng xác minh dữ liệu bằng bằng chứng thực tế; nó giúp chứng minh **hành vi của quy tắc và pipeline ổn định trên một miền input rộng và có điều kiện rõ ràng**. Khi kết hợp với bất biến dữ liệu, manifest và monitoring, nó ngăn những lỗi “test xanh nhưng dữ liệu sai” thường gặp.

## 20. Checklist triển khai và ghi nhớ

### 20.1. Trước khi viết property

- [ ] Xác định **business contract, grain, source/tenant/type, rule/schema/reference versions** và thời điểm đánh giá.
- [ ] Viết rõ tiền điều kiện và phạm vi: **raw delivery, logical event, current state, partition hay consumer**.
- [ ] Phân biệt invariant đúng tuyệt đối (trong scope) với threshold và anomaly detector hypothesis.
- [ ] Có oracle độc lập, reference model hoặc metamorphic relation với lý do hợp lệ.
- [ ] Bao gồm ngoại lệ nghiệp vụ thật: refund, zero, holiday, historical versions, missing source/reference.
- [ ] Chọn kiểu số chính xác, unit, currency, rounding/tolerance và timezone/calendar.
- [ ] Quy định PASS/FAIL/U/N/A; tách MISSING_RESULT/timeout/parse failure của execution.
- [ ] Generator có **valid-by-construction, invalid mutations, boundary cases và known-type/unknown-type**.
- [ ] Theo dõi class coverage và số cases bị discard, không chỉ tổng iterations.
- [ ] Chuẩn hóa IDs/Unicode có test semantic identity, không chỉ idempotency.

### 20.2. Khi chạy code và SQL

- [ ] Test harness có deterministic seed, generator version, minimal counterexample và fixed regression fixtures.
- [ ] Shrinker giữ tiền điều kiện, stable key và cùng root cause.
- [ ] SQL so **set differences** hai chiều; không tin `COUNT(*)` equality một mình.
- [ ] Kiểm duplicate delivery khác multiple valid events/source revisions.
- [ ] Kiểm expected source/partition manifests độc lập với dữ liệu đã tới.
- [ ] Kiểm uniqueness theo **đúng logical grain**; không áp current-state constraint lên event history.
- [ ] Nếu rule cần reference, pin snapshot/readiness, kiểm valid-time và bitemporal corrections.
- [ ] Khi so tổng/AVG, dùng correct weighting, null semantics và rounding policy.
- [ ] Mọi expected rule instances được accounting, không bỏ qua missing/timeout.
- [ ] Ghi rule reason/evidence, source snapshot, input version, evaluated_at; không chỉ một boolean.
- [ ] Tránh so output theo SQL row order không xác định hoặc clock ngầm.
- [ ] Kiểm anti-join, cross-tenant isolation, conditional applicability và N/A proof.

### 20.3. Tích hợp CI, stateful pipeline và vận hành

- [ ] Có unit examples, PBT, mutation tests, SQL invariants, integration và stateful failure injection.
- [ ] Test crash **trước và sau commit**, chưa ACK, duplicate/out-of-order delivery, stale worker/lease.
- [ ] Replay cùng event không cộng effect hai lần; consumer applied decision version không giảm.
- [ ] Snapshot/partition atomic publish đúng contract; staging chưa đạt gate không được lộ vào active.
- [ ] Rule-version change và reference correction tạo decision revision có lineage, không xóa lịch sử.
- [ ] Test execution MISSING/timeout **không** được báo PASS hoặc tự N/A.
- [ ] Waiver/acceptance cần owner/evidence/expiry, lưu nguyên kết quả rule.
- [ ] Shadow/canary đo FP/FN/coverage trên mẫu có truth và sampling metadata.
- [ ] Production DQ monitor sử dụng expected source/rule/consumer denominator, phân biệt test green với data quality.
- [ ] Nếu phát hiện bug dữ liệu đã publish, có runbook quarantine/backfill/replay và đối soát downstream.
- [ ] Log phản ví dụ không lộ PII/secrets; lưu fixture có quyền, retention và provenance.
- [ ] Incident chỉ đóng khi fix được kiểm, impacted data được xử lý, SLA/consumer reconciliation và RCA có bằng chứng.

### 20.4. Năm điều cần nhớ

1. **Property không mạnh hơn tiền điều kiện và oracle của nó.** Một assertion chạy 1 triệu lần vẫn có thể sai nếu bỏ subtype, grain, source readiness hoặc policy version.
2. **Bất biến cần định nghĩa đơn vị dữ liệu.** Một current entity có thể duy nhất, nhưng event history chứa nhiều events/versions hợp lệ; raw deliveries có thể trùng mà current state vẫn đúng.
3. **Metamorphic tests giúp phát hiện lỗi khi thiếu expected output tuyệt đối**, như permutation, partition decomposition, non-interference, idempotency, replay; phải tôn trọng business/time/version semantics.
4. **PASS/FAIL/U/N/A/MISSING và mẫu số độc lập ngăn “test xanh giả”.** Không tự coi source vắng, rule timeout hoặc reference chưa đến là PASS; cũng không biến unknown thành N/A.
5. **Kiểm thử quy tắc là một phần của DATA_QUALITY, không thay việc đo dữ liệu thật.** Kết hợp Java 17, PostgreSQL, profiling, expected manifests, nguồn truth, monitoring, quarantine và kiểm soát pipeline để đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** với bằng chứng có thể tái lập.
