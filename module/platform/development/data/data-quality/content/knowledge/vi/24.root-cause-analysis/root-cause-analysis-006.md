# Phân biệt lỗi nguồn, lỗi truyền nhận và lỗi biến đổi

## Mục tiêu học tập

Trong chương **Điều tra nguyên nhân** của module **DATA_QUALITY**, cùng một giá trị sai ở bảng cuối pipeline có thể do **nguồn phát sai**, do **đường truyền/thu nhận làm mất, lặp hoặc thay đổi thông điệp**, hoặc do **logic biến đổi tạo dữ liệu sai**. Nếu chỉ nhìn bảng đích rồi kết luận “nguồn nhập sai”, nhóm vận hành có thể yêu cầu bên không gây lỗi sửa dữ liệu, chạy backfill sai phạm vi và tiếp tục phát hành kết quả không đáng tin.

Module DATA_QUALITY kiểm soát **độ đầy đủ, tính hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thông qua profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý record lỗi và giám sát pipeline bằng **SQL/Java**. Bài học dùng một tình huống cố định để **phân định tầng bắt đầu xuất hiện sai lệch**; không đoán root cause từ biểu hiện cuối cùng.

Sau bài học, người học có thể:

1. Phân biệt **source defect**, **transmission/ingestion defect** và **transformation defect**, cùng trường hợp nhiều lỗi đồng thời hoặc chưa đủ chứng cứ.
2. Xác định **grain của từng bước**: source logical events, transport delivery attempts, accepted first arrivals, transformed records và published business effects.
3. Thiết kế **đường ranh kiểm chứng** giữa source → receive/landing → transform → serving; hiểu vai trò của manifest độc lập, source snapshot, checksum và lineage.
4. Dùng bằng chứng **before/after tại mỗi ranh giới** để xác định sai lệch xuất hiện sớm nhất; không mặc định mọi sai lệch ở đầu ra đều do bước cuối.
5. Điều tra **12 sự kiện nguồn** có 2 lỗi nguồn; **12 lượt truyền nhận** có 1 sự kiện mất, 1 lượt lặp và 1 payload bị thay đổi; **11 bản ghi sau biến đổi** có 2 lỗi mapping.
6. Phân biệt **lượt giao lặp** với **business duplicate đã tác động hai lần** và phân biệt **late** với **missing** trước khi source/watermark chốt.
7. Viết PostgreSQL kiểm **expected ID set, multiplicity, null-safe payload equality, amount reconciliation, earliest-bad-stage, P/F/UNKNOWN và batch gate**.
8. Viết Java 17 với **BigDecimal, bản ghi immutable, tập ID, assertions và bảng root-cause bằng chứng**.
9. Thực hành **tái hiện lỗi, phân nhóm theo stage, impact analysis, quarantine, replay có kiểm soát, corrective/preventive action** và giám sát hậu sự cố.
10. Trình bày **nguyên nhân xác nhận, giả thuyết cần kiểm và điều chưa thể kết luận**, không đánh đồng stage-of-divergence với lỗi của một con người/hệ thống cụ thể.

> **Nguyên tắc:** **Cùng một triệu chứng có thể xuất hiện ở nhiều tầng.** Chỉ kết luận dữ liệu sai bắt đầu ở tầng nào khi có **bằng chứng đối soát độc lập tại ranh giới ngay trước và ngay sau tầng đó**.

## 1. Ba tầng lỗi và loại bằng chứng

### 1.1. Định nghĩa có điều kiện

| Tầng điều tra | Ranh giới quan sát | Dấu hiệu điển hình | Bằng chứng bắt buộc |
|---|---|---|---|
| **Lỗi nguồn (SOURCE)** | Trước khi producer phát ra sự kiện hợp lệ | customer_id NULL, amount âm, key sai, đơn chưa chốt | Raw authoritative source snapshot, source contract, business rule, owner |
| **Lỗi truyền nhận (TRANSPORT / INGEST)** | Từ source outbox/export đến immutable landing/inbox | mất E07, lặp E08, payload E09 đổi khi nhận, đến muộn, offset gap | Source manifest/outbox, send/ack, broker offsets, delivery attempts, checksum/bản nhận |
| **Lỗi biến đổi (TRANSFORM)** | Từ accepted landing đến bảng tính toán/output | amount nhân 100, mapping customer sai, parse/cast/timezone sai, mất row khi JOIN | Accepted input snapshot, transform version, row lineage, output, phép so per-field |

**SOURCE** nghĩa **dữ liệu vi phạm contract đã có ở nguồn phát**, không có nghĩa nguyên nhân nghiệp vụ cuối cùng nhất định nằm ở người nhập. Nguyên nhân sâu có thể là ứng dụng front-end, validation ở producer, mapping trước outbox hoặc dữ liệu upstream của nguồn.

**TRANSPORT / INGEST** là phạm vi **sau khi nguồn chốt bản gửi, trước khi dữ liệu sẵn sàng cho transform**. Một payload đổi tại ranh giới này không chứng minh **mạng vật lý sửa bit**: có thể serializer, connector, middleware, broker adapter hoặc bước chuẩn hóa của ingest.

**TRANSFORM** chỉ được kết luận khi **accepted input đúng theo quy tắc đang kiểm, output khác với kết quả hợp đồng mong đợi**, và không có bước trước giải thích sai lệch đó.

### 1.2. Một dòng sai ở đích không đủ để kết luận nguyên nhân

Ví dụ bảng báo cáo có amount=900 USD, nhưng kế toán xác nhận đơn E09 là 90 USD. Ba khả năng:

- Source outbox đã chứa 900 → **lỗi nguồn** theo contract.
- Source outbox 90, immutable landing 900 → sai lệch xuất hiện **trong truyền nhận/ingest**.
- Source outbox 90, landing 90, transformed output 900 → sai lệch xuất hiện **trong biến đổi**.

Nếu chỉ có ledger đúng 90 và bảng cuối 900, ta chỉ biết **sai lệch 810 USD ở end-to-end**, **chưa đủ thông tin để quy tầng**. Phải lấy chứng cứ ở ranh giới trung gian.

### 1.3. Mô hình evidence-first

~~~mermaid
flowchart LR
    A["Authoritative business/source truth"] --> B["Source snapshot / outbox"]
    B --> C["Producer send / manifest"]
    C --> D["Broker + delivery attempts"]
    D --> E["Immutable landing / first accepted"]
    E --> F["Versioned transform"]
    F --> G["Curated candidates"]
    G --> H["Published data product"]
    X["Rule contracts + expected ID manifest"] --> B
    X --> E
    X --> F
    X --> H
~~~

Tại mỗi cạnh cần đối soát: **ID set, count, payload digest hoặc các field quan trọng, event time, schema version, source snapshot và status FINAL/PROVISIONAL**. Không được dùng output của bước sau làm source truth cho chính bước trước khi chưa có phê duyệt.

### 1.4. Ba câu hỏi khi viết RCA

1. **Where first observable?** Sai lệch xuất hiện lần đầu ở ranh giới nào?
2. **Why?** Cơ chế kỹ thuật nào đã tạo sai lệch (ví dụ quy đổi USD→cent sai, connector retry, source validation thiếu)?
3. **Why was it not caught?** Gate/monitor/contract nào không phát hiện hoặc không chặn phát hành?

Ví dụ **E10 first bad at transform** là kết luận kỹ thuật có thể dựa vào dữ liệu before/after. Câu “developer sửa sai hệ số nhân” cần thêm bằng chứng code diff, execution trace, config/version. Nếu thiếu, ghi **suspected transform mapping** chứ không khẳng định thủ phạm.

## 2. Những nhầm lẫn phổ biến khi quy nguồn gốc lỗi

### 2.1. Cùng số lượng hàng không đồng nghĩa không mất dữ liệu

Source có 12 logical events, landing có 12 delivery attempts. Có thể vẫn **mất E07** và **lặp E08**:

~~~text
Source distinct event IDs: 12
Received delivery attempts: 12
Received distinct event IDs: 11

Difference:
  MISSING_ID: E07
  EXTRA_ATTEMPT: E08 (2 lần)
~~~

COUNT(*) bằng nhau nhưng **ID-set và multiplicity** không bằng. Bắt buộc kiểm **expected ID set độc lập** và **số attempts trên từng logical key**.

### 2.2. Redelivery không tự là business data duplicate

Trong cơ chế **at-least-once delivery**, broker có thể gửi cùng E08 hai lần khi consumer crash trước ACK. Nếu **stable event_id, payload trùng và idempotent ledger** khiến chỉ một business effect được áp, đây là **delivery anomaly có thể chấp nhận theo vận hành**, không nhất thiết là lỗi chất lượng ở bảng cuối.

Nếu mỗi lượt giao E08 đều cộng amount=80, mới phát sinh **duplicated business effect**. RCA cần chỉ ra **delivery count=2**, **accepted logical effects expected=1** và số lần effect đã thực thi, thay vì đánh đồng hai đại lượng.

### 2.3. Trễ không đồng nghĩa mất

Nếu producer chưa FINAL, watermark/manifest chưa đủ hoặc đang trong allowed lateness, một event chưa thấy ở landing có thể là **UNKNOWN_AWAITING_DELIVERY**.

Chỉ kết luận **transport missing confirmed** khi nguồn đã ghi/phát, expected ID nằm trong manifest FINAL, quá cutoff theo SLA, và **không có bản nhận tương ứng** ở phạm vi được kiểm. Nếu broker có retention/partition chưa xử lý, phải theo dõi offset/lag trước khi quy lỗi.

### 2.4. Một record có thể chứa lỗi nhiều tầng

Giả sử E03 có customer_id NULL từ nguồn, rồi transform còn làm amount sai. Nếu chỉ có **một primary root stage**, ta sẽ thấy SOURCE và bỏ qua lỗi biến đổi thứ hai.

Giải pháp: giữ **tất cả stage flags**, thời điểm, first divergent boundary, severity và bằng chứng cho từng lỗi; dùng **primary classification** chỉ để ưu tiên xử lý/hiển thị.

### 2.5. Quy tắc business và byte equality khác nhau

- **Byte-level checksum:** phát hiện bytes thay đổi giữa producer và receiver. Re-serialization khác thứ tự JSON keys có thể đổi bytes mà business fields vẫn giống.
- **Canonical payload digest:** dựa trên fields/version đã chuẩn hóa có hợp đồng; hữu ích khi so tương đương ngữ nghĩa.
- **Field-level null-safe comparison:** truy vấn trực tiếp từng trường quan trọng để xác định **field nào đổi**.
- **Business truth:** ledger/reference độc lập có thể xác nhận rằng cùng một field ở cả source và landing vẫn sai nghiệp vụ.

**Checksum khớp không chứng minh amount đúng nghiệp vụ.** Nó chỉ hỗ trợ payload được giữ nguyên qua ranh giới đang đo, dưới chính sách canonicalization cụ thể.

## 3. Hợp đồng dữ liệu và ranh giới kiểm tra

### 3.1. Chốt grain theo giai đoạn

| Giai đoạn | Grain | Primary key ví dụ | Sai lầm hay gặp |
|---|---|---|---|
| Source/outbox | Một logical event đã phát | (source_system, tenant_id, event_id) | Đếm delivery attempts như events |
| Transport log | Một **delivery attempt** | attempt_id hoặc broker partition+offset | Bỏ attempt lặp để làm đẹp uniqueness |
| Accepted landing | Một logical event sau dedup | (source, tenant, event_id) | Tự chọn bản thắng không deterministic |
| Transform output | Một event-derived output theo rule version | (run_id, event_id, output_type) | Quên output từ event source bị mất |
| Published effects | Một business effect idempotent | business effect key | Cộng cùng order nhiều lần vì replay |

Fixture có một nguồn/tenant và dùng **event_id** như logical key để dễ học. Ở hệ thống đa tenant, phải **namespace event_id theo producer/tenant**.

### 3.2. Định nghĩa contract cho amount/customer

- Mỗi event nguồn có **event_id** ổn định, **customer_id không null**, amount là **BigDecimal USD >0**, schema version v1.
- Source emits **12 expected event IDs E01–E12** và manifest được chốt FINAL.
- Transport không được thay đổi **event_id, customer_id, amount, currency và schema version**; có thể nhiều delivery attempts nhưng accepted event chỉ một.
- Transform minh họa là **identity mapping** cho amount/customer, không chuyển USD sang cents và không đổi customer mapping. Một chuyển đổi hợp pháp phải ghi rõ trong contract khác.
- Output yêu cầu đủ logical IDs và **không phát hành** nếu còn lỗi nguồn hoặc sai lệch ở transport/transform.
- Metric **số lần giao** và metric **business effect** là hai population khác nhau.

### 3.3. Timestamp, cutoff và reference maturity

~~~text
fixture_batch_id        RCA-FIXTURE-001
evaluation_run_id       RCA-20261120
source_snapshot         OUTBOX-v1
landing_snapshot        LANDING-v1
transform_snapshot      CURATED-v1
schema_version          event-v1
transform_version       identity-mapping-v1
expected_ids            E01 ... E12
source_final            true
transport_cutoff        2026-11-20T12:05:00Z
evaluation_as_of        2026-11-20T12:10:00Z
currency               USD
~~~

Các mốc này là ví dụ **UTC cố định**, giúp test tái hiện được. Không dùng thời gian hiện tại để kết luận hôm nay mất event so với hôm qua. Source FINAL là bằng chứng từ manifest/outbox, không phải sự suy đoán vì SELECT đã đọc hết bảng.

### 3.4. Quy tắc xếp mức tin cậy cho RCA

| Mức | Điều kiện tối thiểu | Cách báo |
|---|---|---|
| **CONFIRMED_STAGE** | Hai phía ranh giới có snapshot đáng tin, lineage/ID khớp, difference tái hiện | “E10 thay đổi amount tại transform boundary” |
| **SUSPECTED_STAGE** | Có triệu chứng nhưng trace chưa đủ | “Nghi ngờ connector sửa amount, cần source digest” |
| **UNKNOWN_STAGE** | Thiếu source snapshot, schema version hoặc manifest FINAL | “Chưa đủ bằng chứng phân tầng” |
| **MULTIPLE_STAGES** | Một event có flags ở nhiều tầng | Báo tất cả, first bad là phân loại ưu tiên |
| **NOT_A_DATA_DEFECT** | Delivery lặp nhưng business effect idempotent, contract cho phép | Warning vận hành; clean event không thành FAIL |

**Không tự dùng CONFIRMED_STAGE để khẳng định root mechanism hay fault owner.** Stage location là một bước của điều tra, không phải toàn bộ bản RCA.


## 4. Bộ dữ liệu mẫu: 12 events đi qua ba ranh giới

### 4.1. Source outbox: 12 logical events đã được ghi và chốt

Manifest độc lập kỳ vọng đúng **E01..E12**. Mỗi event chỉ xuất hiện một lần trong source outbox. Dữ liệu nguồn thuộc currency USD; amount trong bảng là USD theo kiểu decimal.

| event_id | customer_id tại nguồn | amount nguồn (USD) | Trạng thái nguồn |
|---|---|---:|---|
| E01 | C01 | 10.00 | PASS_SOURCE |
| E02 | C02 | 20.00 | PASS_SOURCE |
| **E03** | **NULL** | 30.00 | **SOURCE_REQUIRED_CUSTOMER_MISSING** |
| **E04** | C04 | **-40.00** | **SOURCE_AMOUNT_NOT_POSITIVE** |
| E05 | C05 | 50.00 | PASS_SOURCE |
| E06 | C06 | 60.00 | PASS_SOURCE |
| E07 | C07 | 70.00 | PASS_SOURCE |
| E08 | C08 | 80.00 | PASS_SOURCE |
| E09 | C09 | 90.00 | PASS_SOURCE |
| E10 | C10 | 100.00 | PASS_SOURCE |
| E11 | C11 | 110.00 | PASS_SOURCE |
| E12 | C12 | 120.00 | PASS_SOURCE |

**Nguồn có đúng 12 logical IDs**, nhưng **2 payload nguồn vi phạm contract**: E03 thiếu customer_id; E04 amount không dương. Dữ liệu này đã có lỗi **trước khi gửi**, nên nếu landing và transform chỉ sao chép, không được đổ lỗi cho consumer khi phát hiện hai giá trị đó.

Để minh họa chênh lệch tổng theo stage, tổng amount số học của nguồn là:

\[
10+20+30-40+50+60+70+80+90+100+110+120=\mathbf{700.00\ USD}
\]

**700.00 không phải doanh thu kinh doanh hợp lệ**, vì nó bao gồm số tiền âm của E04. Đây chỉ là diagnostic aggregate nhằm phát hiện thay đổi stage.

### 4.2. Transport attempts: số hàng bằng nhưng dữ liệu đã lệch

Receiver quan sát **12 lượt giao**:

| attempt_no | logical event_id | customer_id nhận | amount nhận | Nhận xét |
|---:|---|---|---:|---|
| 1 | E01 | C01 | 10.00 | Giữ nguyên |
| 2 | E02 | C02 | 20.00 | Giữ nguyên |
| 3 | E03 | NULL | 30.00 | Giữ nguyên lỗi nguồn |
| 4 | E04 | C04 | -40.00 | Giữ nguyên lỗi nguồn |
| 5 | E05 | C05 | 50.00 | Giữ nguyên |
| 6 | E06 | C06 | 60.00 | Giữ nguyên |
| 7 | E08 | C08 | 80.00 | Lần đầu của E08 |
| **8** | **E08** | C08 | 80.00 | **Lượt giao lặp** |
| **—** | **E07** | — | — | **Không có delivery tới cutoff** |
| **9** | **E09** | C09 | **900.00** | **Nguồn 90, landing 900** |
| 10 | E10 | C10 | 100.00 | Giữ nguyên |
| 11 | E11 | C11 | 110.00 | Giữ nguyên |
| 12 | E12 | C12 | 120.00 | Giữ nguyên |

Vậy có **ba anomaly ở transport/ingest boundary**:

1. **E07 MISSING_AT_LANDING:** có ở outbox/manifest FINAL, không có tại landing sau cutoff.
2. **E08 DUPLICATE_DELIVERY_ATTEMPT:** hai deliveries cùng logical ID và cùng business payload. Với dedupe đúng, không tạo business effect hai lần.
3. **E09 PAYLOAD_CHANGED_AT_INGEST:** amount đã đổi **90.00 → 900.00** tại ranh giới source-to-landing, cần truy tiếp vào serializer/connector/broker/ingest log để tìm mechanism.

**Không gọi E08 là bản ghi nguồn trùng.** Source E08 xuất hiện đúng một lần; lượt giao lặp phát sinh phía sau nguồn và trong hệ thống at-least-once có thể là retry bình thường.

Đối chiếu số lượng:

~~~text
SOURCE expected IDs       12
SOURCE outbox rows        12
TRANSPORT attempt rows    12
TRANSPORT distinct IDs    11
MISSING source ID         E07
DUPLICATE extra attempts  1 (E08)
CHANGED payload IDs       E09
~~~

Tổng tiền **trên attempts**:

\[
700.00-70.00+80.00+(900.00-90.00)=\mathbf{1520.00\ USD}
\]

Nếu dedupe E08 đúng bằng first-appearance-wins, tổng **accepted landing** trên 11 logical IDs là:

\[
1520.00-80.00=\mathbf{1440.00\ USD}
\]

**Cả 1520.00 và 1440.00 là diagnostic sums của dữ liệu đang lỗi**, không được cộng vào báo cáo doanh thu chính thức.

### 4.3. Transform output: thêm hai sai lệch mới

Transform v1 trong hợp đồng chỉ **giữ nguyên customer_id và amount** từ accepted landing. Nó tạo **11 output rows**, không có E07 do input không tới.

| event_id | Amount accepted landing | Amount output | Customer landing → output | Kết luận biến đổi |
|---|---:|---:|---|---|
| E01 | 10.00 | 10.00 | C01 → C01 | PASS |
| E02 | 20.00 | 20.00 | C02 → C02 | PASS |
| E03 | 30.00 | 30.00 | NULL → NULL | Không tạo lỗi mới; lỗi nguồn giữ nguyên |
| E04 | -40.00 | -40.00 | C04 → C04 | Không tạo lỗi mới; lỗi nguồn giữ nguyên |
| E05 | 50.00 | 50.00 | C05 → C05 | PASS |
| E06 | 60.00 | 60.00 | C06 → C06 | PASS |
| E08 | 80.00 | 80.00 | C08 → C08 | PASS sau dedupe |
| E09 | 900.00 | 900.00 | C09 → C09 | Sai lệch được truyền tiếp, không tạo thêm ở transform |
| **E10** | **100.00** | **10000.00** | C10 → C10 | **TRANSFORM_AMOUNT_CHANGED** |
| **E11** | 110.00 | 110.00 | **C11 → C99** | **TRANSFORM_CUSTOMER_CHANGED** |
| E12 | 120.00 | 120.00 | C12 → C12 | PASS |

**E10:** nghi ngờ nhầm USD và cents hoặc hệ số scale trong mapper. Dữ liệu chứng minh sai lệch 100 → 10000 xuất hiện ở **transform boundary**; chỉ có code/config/version diff mới xác nhận cơ chế cụ thể.

**E11:** customer_id đổi C11 → C99 khi input hợp lệ. Có thể lỗi JOIN/map default/lookup, nhưng cần trace của transform để chứng minh.

Tổng diagnostic ở output:

\[
1440.00+(10000.00-100.00)=\mathbf{11340.00\ USD}
\]

E11 không đổi amount nên tổng không phát hiện lỗi E11. **Các tổng tiền bằng nhau không có nghĩa mọi field đúng**; phải kiểm customer_id, domain và lineage ở từng event.

### 4.4. Tại sao so source với output trực tiếp dễ sai?

So **source E09=90** với **output E09=900** cho thấy **đích sai 810**, nhưng không biết nó bị sửa ở đâu. Chỉ khi có intermediate **accepted landing E09=900** mới xác định lỗi xuất hiện trước transform. Ngược lại E10 có **source=100, landing=100, output=10000**, nên điểm sai đầu tiên rõ ở transform.

Để giải thích E03, cần nhìn: **source.customer_id=NULL, landing=NULL, output=NULL**. Đây là **source defect được giữ nguyên**, không phải biến đổi đã xóa customer_id. Việc một field null ở đích không đủ quy lỗi cho phép JOIN cuối.

### 4.5. Hai loại thống kê sự cố không thể gộp

**Số anomalies theo ranh giới** (mỗi hiện tượng là một case):

| Stage | Case IDs | Số anomalies |
|---|---|---:|
| SOURCE | E03 thiếu customer, E04 amount âm | **2** |
| TRANSPORT/INGEST | E07 mất, E08 giao lặp, E09 payload đổi | **3** |
| TRANSFORM | E10 amount đổi, E11 customer đổi | **2** |
| **Tổng** | | **7** |

**Số business event IDs bị chặn khỏi clean output**:

| Event verdict | IDs | Số |
|---|---|---:|
| **PASS_CANDIDATE** | E01,E02,E05,E06,E08,E12 | **6** |
| FAIL_SOURCE | E03,E04 | **2** |
| FAIL_TRANSPORT | E07,E09 | **2** |
| FAIL_TRANSFORM | E10,E11 | **2** |
| **Tổng expected logical IDs** | | **12** |

E08 nằm trong **anomaly giao lặp** nhưng **không bị chặn** vì dedupe đã giữ đúng một bản, payload không conflict và transform không làm đổi dữ liệu. Nếu chứng cứ cho thấy E08 bị cộng effect hai lần, phải thêm **FAIL_DUPLICATE_BUSINESS_EFFECT** và đổi verdict tương ứng.

Như vậy **7 stage anomaly cases không tương đương 7 failed business IDs**. Một event có thể là clean candidate dù có delivery retry được xử lý đúng; ngược lại một event có thể có nhiều anomalies.

### 4.6. Các tỷ lệ cho fixture

\[
\text{Raw source contract failure rate}=\frac2{12}=\mathbf{16,67\%}
\]

\[
\text{Landing ID coverage}=\frac{11}{12}=\mathbf{91,67\%}
\]

\[
\text{Extra delivery attempt rate}=\frac1{12}=\mathbf{8,33\%}
\]

\[
\text{Clean candidate rate}=\frac6{12}=\mathbf{50,00\%}
\]

\[
\text{Failed logical ID rate}=\frac6{12}=\mathbf{50,00\%}
\]

Định nghĩa rõ **extra delivery attempt rate = extra attempts / total observed attempts** trong ví dụ. Nếu muốn đo **duplicate logical key rate = số keys có >1 attempts / distinct observed keys**, đó là **1/11 ≈ 9,09%**, một chỉ số khác.

### 4.7. Clean candidate amount không là doanh thu đã phát hành

Sáu clean candidates có amount:

\[
10.00+20.00+50.00+60.00+80.00+120.00
=\mathbf{340.00\ USD}
\]

Nhưng **batch phải BLOCKED** vì còn E03, E04, E07, E09, E10 và E11 chưa đạt. Không được tự công bố 340.00 là tổng 12 orders trừ khi data product có **partial-release contract** với phạm vi, omitted IDs, lý do và nhãn PROVISIONAL.

## 5. Từ dấu hiệu đến nguyên nhân: phương pháp điều tra có thứ tự

### 5.1. Xác định affected scope và symptom

Trước khi điều tra, ghi rõ:

~~~text
incident_id=RCA-FIXTURE-001
product=orders_curated
source_snapshot=OUTBOX-v1
landing_snapshot=LANDING-v1
transform_version=identity-mapping-v1
expected_source_ids=E01..E12
as_of=2026-11-20T12:10:00Z
symptom=missing ids + duplicate deliveries + invalid amount/customer
publication_state=BLOCKED
~~~

**Đừng mở đầu với kết luận “do nguồn” chỉ vì downstream team báo sai.** Viết symptom có thể kiểm chứng, ví dụ: “E10 output amount=10000; accepted input=100”.

### 5.2. Bước 1: Kiểm source và contract

- Đối chiếu source manifest expected IDs với source outbox thật.
- Kiểm customer_id presence và amount domain ở **source**.
- Duy trì **raw source snapshot không bị sửa** và source_event_version.
- Nếu source chưa FINAL, phân loại missing là **UNKNOWN**.
- Nếu source đã FINAL và contract sai, ghi SOURCE_STAGE_CONFIRMED với bằng chứng.
- Không lấy dữ liệu ở transform làm source truth.

Trong fixture: **E03/E04** đã lỗi tại source. Không phát hiện ra lỗi source bằng cách xem riêng COUNT(*) của landing.

### 5.3. Bước 2: Kiểm transfer/ingestion theo logical ID và attempts

- Lấy **source outbox send evidence**, broker offsets và immutable landing.
- So expected ID set với received distinct IDs.
- Kiểm attempts trên cùng logical ID, so business payload giữa các attempts.
- So field-level payload/digest nguồn và bản nhận sau canonicalization.
- Đối chiếu event_at, send_at, receive_at, ack và checkpoint/offset.
- Xác định cutoff, allowed lateness, nguồn FINAL.
- Nếu missing chưa đủ cutoff/evidence, giữ **UNKNOWN_AWAITING_DELIVERY**.

Fixture: E07 không có delivery; E08 có 2 attempts giống nhau; E09 nhận 900 thay cho 90.

### 5.4. Bước 3: Kiểm accepted input và transform output

- Chỉ so những event có **accepted input** với output của **cùng run/transform version**.
- Kiểm expected one-to-one lineage; output missing cần reason riêng.
- So các field **theo transform contract** (không so raw byte nếu có transform hợp pháp).
- Nếu E09 input đã sai 900 mà output vẫn 900, **không đánh dấu lỗi transform ở E09**.
- Nếu E10 input 100 output 10000, ghi **TRANSFORM_AMOUNT_CHANGED**.
- Nếu E11 input C11 output C99, ghi **TRANSFORM_CUSTOMER_CHANGED**.
- Xác minh thay đổi code/config, JOIN cardinality, timezone/locale và thử replay độc lập trước khi kết luận cơ chế.

### 5.5. Bước 4: Phân tầng tin cậy, severity và owner

Một bảng RCA tối thiểu:

| Event | First divergent stage | Evidence | Confidence | Owner ban đầu |
|---|---|---|---|---|
| E03 | SOURCE | Outbox customer_id NULL | CONFIRMED_STAGE | Source/data owner |
| E04 | SOURCE | Outbox amount -40.00 | CONFIRMED_STAGE | Source/data owner |
| E07 | TRANSPORT | Final outbox ID hiện diện; landing vắng sau cutoff | CONFIRMED_BOUNDARY | Ingest/broker owner |
| E08 | TRANSPORT | 2 attempts, same payload, 1 accepted | OBSERVED_REDELIVERY | Broker/consumer owner kiểm retry |
| E09 | TRANSPORT | 90 source → 900 landing | CONFIRMED_BOUNDARY | Ingest/connector owner |
| E10 | TRANSFORM | 100 landing → 10000 output | CONFIRMED_STAGE | Transform owner |
| E11 | TRANSFORM | C11 landing → C99 output | CONFIRMED_STAGE | Transform owner |

“Owner ban đầu” là **đội điều tra đầu tiên** dựa theo ranh giới sai lệch, không phải kết luận đổ lỗi cá nhân. Khi phát hiện cơ chế sâu hơn, owner có thể đổi.

### 5.6. Bước 5: Chứng minh sửa lỗi bằng counterfactual/replay

Một đề xuất RCA phải có điều kiện bác bỏ:

- Nếu sửa source validator để không cho E04 amount âm, **source contract failure** sẽ giảm trên snapshot mới; nhưng không tự sửa E09 hoặc E10.
- Nếu connector giữ nguyên E09 amount=90, transport payload mismatch sẽ biến mất; E10 vẫn có thể nhân 100 nếu transform chưa được sửa.
- Nếu tắt nhầm hệ số x100 ở transform, E10 output phải trở về 100 nhưng E03 customer NULL vẫn sai.
- Nếu sửa customer mapping E11, output customer phải trở lại C11 trên cùng accepted input.
- Nếu consumer dedupe E08 ổn định, replay thêm attempts không tăng business effect.
- Nếu không thể tái hiện hoặc không có bản before/after đáng tin, giữ **suspected cause** thay vì tuyên bố đã confirmed.

**Thử sửa một tầng mà anomaly tầng khác vẫn còn** là một bằng chứng giúp phân biệt những nguyên nhân độc lập, không thay thế việc đối chiếu snapshot và trace thực.


## 6. PostgreSQL: dựng bốn lớp chứng cứ độc lập

Các đoạn SQL sử dụng **PostgreSQL** với bảng/view TEMP trong **một session**, chạy lần lượt. Đây là fixture, không chạy production job. Mục tiêu là tìm **tầng đầu tiên xảy ra sai lệch**.

### 6.1. Manifest độc lập và source outbox

~~~sql
CREATE TEMP TABLE dq_rca_manifest (
    batch_id text PRIMARY KEY,
    expected_events integer NOT NULL,
    source_final boolean NOT NULL,
    transport_cutoff timestamptz NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_rca_manifest VALUES
('RCA-FIXTURE-001',12,true,
 '2026-11-20 12:05:00+00',
 '2026-11-20 12:10:00+00');

CREATE TEMP TABLE dq_expected_event_ids (
    batch_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY(batch_id,event_id)
);

INSERT INTO dq_expected_event_ids VALUES
('RCA-FIXTURE-001','E01'),
('RCA-FIXTURE-001','E02'),
('RCA-FIXTURE-001','E03'),
('RCA-FIXTURE-001','E04'),
('RCA-FIXTURE-001','E05'),
('RCA-FIXTURE-001','E06'),
('RCA-FIXTURE-001','E07'),
('RCA-FIXTURE-001','E08'),
('RCA-FIXTURE-001','E09'),
('RCA-FIXTURE-001','E10'),
('RCA-FIXTURE-001','E11'),
('RCA-FIXTURE-001','E12');

CREATE TEMP TABLE dq_source_events (
    event_id text PRIMARY KEY,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO dq_source_events VALUES
('E01','C01', 10.00,'USD','event-v1','OUTBOX-v1'),
('E02','C02', 20.00,'USD','event-v1','OUTBOX-v1'),
('E03',NULL,  30.00,'USD','event-v1','OUTBOX-v1'),
('E04','C04',-40.00,'USD','event-v1','OUTBOX-v1'),
('E05','C05', 50.00,'USD','event-v1','OUTBOX-v1'),
('E06','C06', 60.00,'USD','event-v1','OUTBOX-v1'),
('E07','C07', 70.00,'USD','event-v1','OUTBOX-v1'),
('E08','C08', 80.00,'USD','event-v1','OUTBOX-v1'),
('E09','C09', 90.00,'USD','event-v1','OUTBOX-v1'),
('E10','C10',100.00,'USD','event-v1','OUTBOX-v1'),
('E11','C11',110.00,'USD','event-v1','OUTBOX-v1'),
('E12','C12',120.00,'USD','event-v1','OUTBOX-v1');
~~~

**Không sinh expected IDs bằng SELECT từ source events**: nếu nguồn phát thiếu E07 thì E07 sẽ biến mất khỏi cả dữ liệu và tập kỳ vọng. Manifest cần đến từ nguồn plan/ledger thẩm quyền độc lập.

Trong ví dụ, source FINAL và evaluation_as_of sau transport_cutoff, nên event E07 không tới landing được xem là missing sau cutoff. Trong production cần thêm bằng chứng producer đã emit và những partition liên quan đã được kiểm.

### 6.2. Transport delivery attempts, có cả bản lặp

~~~sql
CREATE TEMP TABLE dq_transport_attempts (
    attempt_no integer PRIMARY KEY,
    event_id text NOT NULL,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    landing_snapshot_id text NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_transport_attempts VALUES
( 1,'E01','C01', 10.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 2,'E02','C02', 20.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 3,'E03',NULL,  30.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 4,'E04','C04',-40.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 5,'E05','C05', 50.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 6,'E06','C06', 60.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 7,'E08','C08', 80.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 8,'E08','C08', 80.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:02:00+00'),
( 9,'E09','C09',900.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(10,'E10','C10',100.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(11,'E11','C11',110.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(12,'E12','C12',120.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00');
~~~

**Raw transport table không đặt UNIQUE(event_id)** để giữ bằng chứng E08 được giao hai lần. Bảng idempotent ledger khác cần đảm bảo chỉ một business effect.

### 6.3. Accepted first arrival theo thứ tự ổn định

~~~sql
CREATE TEMP VIEW dq_accepted_landing AS
SELECT
    attempt_no, event_id, customer_id, amount,
    currency_code, schema_version, landing_snapshot_id
FROM (
    SELECT
        a.*,
        row_number() OVER (
            PARTITION BY event_id
            ORDER BY attempt_no
        ) AS occurrence_no
    FROM dq_transport_attempts AS a
) AS ranked
WHERE occurrence_no = 1;
~~~

Ở đây **attempt_no là thứ tự intake đã xác minh**, không phải một cách chọn bản thắng tùy tiện. Trong hệ thống thật cần source sequence/offset/inbox ID; nếu cùng ID có payload khác, quarantine conflict thay vì first-wins không kiểm chứng.

### 6.4. Transformed output theo transform-version

~~~sql
CREATE TEMP TABLE dq_transform_output (
    event_id text PRIMARY KEY,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    transform_version text NOT NULL,
    output_snapshot_id text NOT NULL
);

INSERT INTO dq_transform_output VALUES
('E01','C01',   10.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E02','C02',   20.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E03',NULL,    30.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E04','C04',  -40.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E05','C05',   50.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E06','C06',   60.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E08','C08',   80.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E09','C09',  900.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E10','C10',10000.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E11','C99',  110.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E12','C12',  120.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1');
~~~

Bảng có **11 rows**. Không có E07 vì chưa có landing input; không nên tự phân loại một lỗi transform “bỏ E07” nếu transform chưa bao giờ nhận E07.

### 6.5. Data profiling cấp stage trước khi quy lỗi

~~~sql
SELECT
    (SELECT count(*) FROM dq_expected_event_ids)
        AS expected_ids,
    (SELECT count(*) FROM dq_source_events)
        AS source_rows,
    (SELECT count(*) FROM dq_transport_attempts)
        AS delivery_attempts,
    (SELECT count(DISTINCT event_id)
     FROM dq_transport_attempts)
        AS distinct_received_ids,
    (SELECT count(*) FROM dq_accepted_landing)
        AS accepted_logical_events,
    (SELECT count(*) FROM dq_transform_output)
        AS transformed_rows;
~~~

Kỳ vọng:

~~~text
expected_ids=12
source_rows=12
delivery_attempts=12
distinct_received_ids=11
accepted_logical_events=11
transformed_rows=11
~~~

Chỉ so source_rows=delivery_attempts=12 sẽ bỏ sót **loss+duplicate**. So accepted 11 với transformed 11 sẽ bỏ sót **payload corruption** vì cùng số rows.

### 6.6. Chẩn đoán source contract failures

~~~sql
SELECT
    event_id,
    customer_id,
    amount,
    CASE
        WHEN customer_id IS NULL
          OR btrim(customer_id) = ''
            THEN 'SOURCE_REQUIRED_CUSTOMER_MISSING'
        WHEN amount <= 0
            THEN 'SOURCE_AMOUNT_NOT_POSITIVE'
        ELSE 'PASS_SOURCE_CONTRACT'
    END AS source_verdict
FROM dq_source_events
ORDER BY event_id;
~~~

Kỳ vọng E03 bị SOURCE_REQUIRED_CUSTOMER_MISSING; E04 bị SOURCE_AMOUNT_NOT_POSITIVE.

~~~sql
SELECT
    count(*) FILTER (
        WHERE customer_id IS NULL
           OR btrim(customer_id) = ''
    ) AS missing_customer,
    count(*) FILTER (
        WHERE amount <= 0
    ) AS nonpositive_amount
FROM dq_source_events;
~~~

Kỳ vọng **1/1**. Giữ raw amount âm để điều tra; không ABS(amount) hay clamp về 0 trước profiling.


### 6.7. Kiểm expected ID set so với source và landing

~~~sql
SELECT
    e.event_id,
    CASE
        WHEN s.event_id IS NULL
            THEN 'SOURCE_NOT_OBSERVED'
        WHEN a.event_id IS NULL
            THEN 'MISSING_AT_LANDING'
        ELSE 'DELIVERED'
    END AS presence_status
FROM dq_expected_event_ids AS e
LEFT JOIN dq_source_events AS s
  ON s.event_id = e.event_id
LEFT JOIN dq_accepted_landing AS a
  ON a.event_id = e.event_id
ORDER BY e.event_id;
~~~

Kỳ vọng **E07 MISSING_AT_LANDING**, 11 DELIVERED và không có SOURCE_NOT_OBSERVED. Nếu nguồn chưa FINAL/chưa tới cutoff, trường hợp vắng tại landing phải được giữ **UNKNOWN_AWAITING_DELIVERY**, không mặc định FAIL.

~~~sql
SELECT DISTINCT a.event_id
FROM dq_transport_attempts AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_expected_event_ids AS e
    WHERE e.event_id = a.event_id
);
~~~

Kỳ vọng **0 unexpected IDs**. Việc không có unexpected IDs **không bù** cho missing E07.

### 6.8. Đếm duplicate attempts và kiểm conflict cùng ID

~~~sql
SELECT
    event_id,
    count(*) AS attempts,
    count(*) - 1 AS extra_attempts,
    array_agg(attempt_no ORDER BY attempt_no)
        AS attempt_numbers
FROM dq_transport_attempts
GROUP BY event_id
HAVING count(*) > 1;
~~~

Kỳ vọng **E08 attempts=2, extra_attempts=1, attempt_numbers={7,8}**.

~~~sql
SELECT
    a.event_id,
    count(*) AS attempts,
    bool_or(
        a.customer_id IS DISTINCT FROM f.customer_id
        OR a.amount IS DISTINCT FROM f.amount
        OR a.currency_code IS DISTINCT FROM f.currency_code
        OR a.schema_version IS DISTINCT FROM f.schema_version
    ) AS conflicting_attempt_payload
FROM dq_transport_attempts AS a
JOIN dq_accepted_landing AS f
  ON f.event_id = a.event_id
GROUP BY a.event_id
HAVING count(*) > 1;
~~~

Kỳ vọng **E08 conflicting_attempt_payload=false**. Nếu true, cùng ID có payload bất đồng; cần quarantine và điều tra producer/replay thay vì coi là harmless duplicate.

### 6.9. So source với accepted landing bằng NULL-safe equality

~~~sql
SELECT
    s.event_id,
    s.customer_id AS source_customer,
    a.customer_id AS landing_customer,
    s.amount AS source_amount,
    a.amount AS landing_amount,
    (
        s.customer_id IS DISTINCT FROM a.customer_id
        OR s.amount IS DISTINCT FROM a.amount
        OR s.currency_code IS DISTINCT FROM a.currency_code
        OR s.schema_version IS DISTINCT FROM a.schema_version
    ) AS payload_changed_in_transfer
FROM dq_source_events AS s
JOIN dq_accepted_landing AS a
  ON a.event_id = s.event_id
ORDER BY s.event_id;
~~~

Kỳ vọng **E09 là ID duy nhất có payload_changed_in_transfer=true** trong 11 IDs được nhận. E03 customer NULL ở cả hai phía nên vẫn equal, không phải lỗi truyền nhận.

**IS DISTINCT FROM** xử lý NULL-safe. So sánh không NULL-safe có thể bỏ sót sự thay đổi từ customer_id NULL sang C99 do SQL UNKNOWN.

### 6.10. So accepted landing với transform output

~~~sql
SELECT
    a.event_id,
    a.customer_id AS landing_customer,
    t.customer_id AS output_customer,
    a.amount AS landing_amount,
    t.amount AS output_amount,
    (
        a.customer_id IS DISTINCT FROM t.customer_id
        OR a.amount IS DISTINCT FROM t.amount
        OR a.currency_code IS DISTINCT FROM t.currency_code
        OR a.schema_version IS DISTINCT FROM t.schema_version
    ) AS payload_changed_in_transform
FROM dq_accepted_landing AS a
JOIN dq_transform_output AS t
  ON t.event_id = a.event_id
ORDER BY a.event_id;
~~~

Kỳ vọng **E10 (amount) và E11 (customer_id)** trả true; E09 false vì landing=900 và output=900. Không quy lỗi E09 cho transform chỉ vì E09 sai so source.

**INNER JOIN có thể che mất output missing.** Phần tiếp theo dùng LEFT JOIN từ expected IDs để bao phủ cả event chưa có output.

## 7. PostgreSQL: stage flags, primary verdict và root-cause cases

### 7.1. Gắn bằng chứng từng stage lên cùng expected logical ID

~~~sql
CREATE TEMP VIEW dq_rca_stage_flags AS
WITH attempt_counts AS (
    SELECT event_id, count(*) AS attempt_count
    FROM dq_transport_attempts
    GROUP BY event_id
)
SELECT
    e.event_id,
    s.customer_id AS source_customer,
    s.amount AS source_amount,
    a.customer_id AS landing_customer,
    a.amount AS landing_amount,
    t.customer_id AS output_customer,
    t.amount AS output_amount,
    coalesce(n.attempt_count,0) AS attempt_count,
    greatest(coalesce(n.attempt_count,0)-1,0)
        AS extra_attempts,
    s.event_id IS NULL AS source_missing,
    CASE
        WHEN s.event_id IS NULL THEN false
        ELSE (
            s.customer_id IS NULL
            OR btrim(s.customer_id) = ''
            OR s.amount <= 0
            OR s.currency_code <> 'USD'
        )
    END AS source_contract_invalid,
    (
        s.event_id IS NOT NULL
        AND a.event_id IS NULL
    ) AS transport_missing,
    CASE
        WHEN s.event_id IS NOT NULL
         AND a.event_id IS NOT NULL
        THEN (
            s.customer_id IS DISTINCT FROM a.customer_id
            OR s.amount IS DISTINCT FROM a.amount
            OR s.currency_code IS DISTINCT FROM a.currency_code
            OR s.schema_version IS DISTINCT FROM a.schema_version
        )
        ELSE false
    END AS transport_payload_changed,
    (
        a.event_id IS NOT NULL
        AND t.event_id IS NULL
    ) AS transform_missing,
    CASE
        WHEN a.event_id IS NOT NULL
         AND t.event_id IS NOT NULL
        THEN (
            a.customer_id IS DISTINCT FROM t.customer_id
            OR a.amount IS DISTINCT FROM t.amount
            OR a.currency_code IS DISTINCT FROM t.currency_code
            OR a.schema_version IS DISTINCT FROM t.schema_version
        )
        ELSE false
    END AS transform_payload_changed
FROM dq_expected_event_ids AS e
LEFT JOIN dq_source_events AS s
  ON s.event_id = e.event_id
LEFT JOIN dq_accepted_landing AS a
  ON a.event_id = e.event_id
LEFT JOIN dq_transform_output AS t
  ON t.event_id = e.event_id
LEFT JOIN attempt_counts AS n
  ON n.event_id = e.event_id;
~~~

Đây là **một dòng trên expected event_id**. Không bắt đầu JOIN từ output vì như vậy **E07 bị mất khỏi bộ chẩn đoán**. Không lấy amount nguồn để mặc định vào landing khi landing không tồn tại.

### 7.2. Xem các cờ và thứ tự sai lệch trong fixture

~~~sql
SELECT
    event_id,
    source_missing,
    source_contract_invalid,
    transport_missing,
    extra_attempts,
    transport_payload_changed,
    transform_missing,
    transform_payload_changed
FROM dq_rca_stage_flags
ORDER BY event_id;
~~~

Kỳ vọng:

~~~text
E01 E02 E05 E06 E12: no anomalies
E03: source_contract_invalid=true
E04: source_contract_invalid=true
E07: transport_missing=true
E08: extra_attempts=1; payload_changed=false
E09: transport_payload_changed=true
E10: transform_payload_changed=true
E11: transform_payload_changed=true
~~~

Stage flags **có thể chồng lên nhau trong thực tế**. Nếu một event sai ở source, sau đó bị connector sửa tiếp, phải giữ **cả hai flags**; primary classification chỉ dùng để ưu tiên.

### 7.3. Primary verdict theo tầng đầu tiên có lỗi chặn phát hành

~~~sql
CREATE TEMP VIEW dq_rca_event_verdicts AS
SELECT
    f.*,
    CASE
        WHEN f.source_missing
         AND m.source_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN f.source_missing
            THEN 'FAIL_SOURCE'
        WHEN f.source_contract_invalid
            THEN 'FAIL_SOURCE'
        WHEN f.transport_missing
         AND (
             m.source_final IS NOT TRUE
             OR m.evaluation_as_of < m.transport_cutoff
         )
            THEN 'UNKNOWN_AWAITING_DELIVERY'
        WHEN f.transport_missing
            THEN 'FAIL_TRANSPORT'
        WHEN f.transport_payload_changed
            THEN 'FAIL_TRANSPORT'
        WHEN f.transform_missing
            THEN 'FAIL_TRANSFORM'
        WHEN f.transform_payload_changed
            THEN 'FAIL_TRANSFORM'
        ELSE 'PASS_CANDIDATE'
    END AS event_verdict
FROM dq_rca_stage_flags AS f
CROSS JOIN dq_rca_manifest AS m
WHERE m.batch_id = 'RCA-FIXTURE-001';
~~~

Kỳ vọng:

~~~text
PASS_CANDIDATE: E01 E02 E05 E06 E08 E12
FAIL_SOURCE:    E03 E04
FAIL_TRANSPORT: E07 E09
FAIL_TRANSFORM: E10 E11
UNKNOWN:        0 rows trong baseline FINAL
~~~

**E08** extra_attempts=1 vẫn PASS_CANDIDATE vì lượt giao lặp đồng nhất đã được dedup. Muốn chứng minh không hạch toán hai lần trong production, phải có **business-effect ledger**.

**Giữ all stage flags** ngoài primary verdict. Nếu xuất hiện unexpected source/landing/output IDs hoặc sai transform-version, cần mở rộng inventory/gate trước khi khẳng định dữ liệu sạch.

### 7.4. Root-cause anomaly cases: mỗi hàng một hiện tượng

~~~sql
CREATE TEMP VIEW dq_rca_anomaly_cases AS
SELECT
    event_id,
    'SOURCE'::text AS stage,
    'SOURCE_REQUIRED_CUSTOMER_MISSING'::text AS reason_code
FROM dq_source_events
WHERE customer_id IS NULL
   OR btrim(customer_id) = ''

UNION ALL
SELECT event_id, 'SOURCE', 'SOURCE_AMOUNT_NOT_POSITIVE'
FROM dq_source_events
WHERE amount <= 0

UNION ALL
SELECT event_id, 'TRANSPORT', 'MISSING_AT_LANDING'
FROM dq_rca_stage_flags
WHERE transport_missing

UNION ALL
SELECT event_id, 'TRANSPORT', 'DUPLICATE_DELIVERY_ATTEMPT'
FROM dq_rca_stage_flags
WHERE extra_attempts > 0

UNION ALL
SELECT event_id, 'TRANSPORT', 'PAYLOAD_CHANGED_AT_INGEST'
FROM dq_rca_stage_flags
WHERE transport_payload_changed

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_OUTPUT_MISSING'
FROM dq_rca_stage_flags
WHERE transform_missing

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_AMOUNT_CHANGED'
FROM dq_rca_stage_flags
WHERE landing_amount IS DISTINCT FROM output_amount
  AND NOT transform_missing
  AND NOT transport_missing

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_CUSTOMER_CHANGED'
FROM dq_rca_stage_flags
WHERE landing_customer IS DISTINCT FROM output_customer
  AND NOT transform_missing
  AND NOT transport_missing;
~~~

Fixture có **7 anomaly cases**, trong đó E08 là warning không chặn. Một event trong thực tế có thể tạo nhiều cases ở nhiều stages; **case count không thay cho số distinct failed event IDs**.


### 7.5. Thống kê anomalies theo tầng và theo reason

~~~sql
SELECT
    stage,
    count(*) AS anomaly_cases,
    count(DISTINCT event_id) AS distinct_impacted_ids
FROM dq_rca_anomaly_cases
GROUP BY stage
ORDER BY stage;
~~~

Kỳ vọng:

~~~text
SOURCE     cases=2 IDs=2
TRANSPORT  cases=3 IDs=3
TRANSFORM  cases=2 IDs=2
~~~

~~~sql
SELECT
    count(*) AS total_anomaly_cases,
    count(DISTINCT event_id) AS distinct_affected_ids
FROM dq_rca_anomaly_cases;
~~~

Kỳ vọng **7 cases / 7 event IDs**, trong đó E08 là transport warning, không phải clean-candidate failure. **Không cộng máy móc distinct IDs theo stage** trong hệ thống thực nếu một event có lỗi ở nhiều tầng.

### 7.6. Kết quả quality theo grain event

~~~sql
SELECT
    event_verdict,
    count(*) AS logical_event_ids
FROM dq_rca_event_verdicts
GROUP BY event_verdict
ORDER BY event_verdict;
~~~

~~~text
FAIL_SOURCE     2
FAIL_TRANSFORM  2
FAIL_TRANSPORT  2
PASS_CANDIDATE  6
~~~

Đây là **6 failed logical IDs**, không phải 7, vì E08 redelivery đã được xử lý đúng. Số lượng cases, số lần giao và số failed IDs có mẫu số/đơn vị khác nhau.

### 7.7. Amount reconciliation qua bốn bảng

~~~sql
SELECT
    (SELECT sum(amount) FROM dq_source_events)
        AS source_diagnostic_amount,
    (SELECT sum(amount) FROM dq_transport_attempts)
        AS transport_attempt_amount,
    (SELECT sum(amount) FROM dq_accepted_landing)
        AS accepted_landing_amount,
    (SELECT sum(amount) FROM dq_transform_output)
        AS transform_output_amount,
    (SELECT sum(t.amount)
     FROM dq_rca_event_verdicts AS v
     JOIN dq_transform_output AS t
       ON t.event_id = v.event_id
     WHERE v.event_verdict = 'PASS_CANDIDATE')
        AS clean_candidate_amount;
~~~

Kỳ vọng:

~~~text
source_diagnostic_amount =   700.00
transport_attempt_amount =  1520.00
accepted_landing_amount  =  1440.00
transform_output_amount  = 11340.00
clean_candidate_amount   =   340.00
~~~

**Reconciliation bridge:**

~~~text
Source 700.00
  -70.00  E07 không tới landing
  +80.00  E08 được giao thừa một attempt
 +810.00  E09 amount 90 -> 900 tại ingest
 = 1520.00 delivery attempts

Delivery attempts 1520.00
  -80.00  dedupe extra E08
 = 1440.00 accepted logical events

Accepted logical events 1440.00
 +9900.00 E10 amount 100 -> 10000 tại transform
 = 11340.00 transform output
~~~

**Cảnh báo:** Diagnostic sums gồm amount âm nguồn E04 và sai lệch E09/E10; không phải doanh thu. **E11 đổi customer không làm đổi tổng amount**, nên luôn kiểm field-level equality và referential integrity bên cạnh aggregate.

### 7.8. Product gate không dùng clean candidates làm số liệu toàn tập

~~~sql
CREATE TEMP VIEW dq_rca_release_gate AS
WITH counts AS (
    SELECT
        count(*) AS expected_ids_seen,
        count(*) FILTER (
            WHERE event_verdict = 'PASS_CANDIDATE'
        ) AS passed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_SOURCE'
        ) AS source_failed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_TRANSPORT'
        ) AS transport_failed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_TRANSFORM'
        ) AS transform_failed,
        count(*) FILTER (
            WHERE event_verdict LIKE 'UNKNOWN_%'
        ) AS unknowns
    FROM dq_rca_event_verdicts
)
SELECT
    m.batch_id,
    m.expected_events,
    c.*,
    CASE
        WHEN m.source_final IS NOT TRUE
          OR m.evaluation_as_of < m.transport_cutoff
            THEN 'HOLD_SOURCE_OR_CUTOFF'
        WHEN c.expected_ids_seen <> m.expected_events
            THEN 'FAIL_EXPECTED_ID_INVENTORY'
        WHEN c.unknowns > 0
            THEN 'HOLD_UNKNOWN_EVIDENCE'
        WHEN c.source_failed > 0
         AND c.transport_failed > 0
         AND c.transform_failed > 0
            THEN 'BLOCKED_MULTI_STAGE'
        WHEN c.source_failed > 0
          OR c.transport_failed > 0
          OR c.transform_failed > 0
            THEN 'BLOCKED_DQ'
        ELSE 'PASS_RELEASE'
    END AS product_verdict
FROM dq_rca_manifest AS m
CROSS JOIN counts AS c
WHERE m.batch_id = 'RCA-FIXTURE-001';
~~~

~~~sql
SELECT * FROM dq_rca_release_gate;
~~~

Kỳ vọng **expected=12, passed=6, source_failed=2, transport_failed=2, transform_failed=2, unknowns=0, product_verdict=BLOCKED_MULTI_STAGE**. Không phát hành bản FINAL chứa 6 clean candidates như thể tất cả 12 IDs đều đạt.

Gate minh họa primary verdict. Production cần thêm **unexpected IDs, source snapshot completeness, conflicting duplicate payload, output provenance, reference validity và time-window coverage** trước khi khẳng định PASS_RELEASE.

### 7.9. Regression oracle khai báo literal, không sinh từ actual

~~~sql
CREATE TEMP TABLE dq_expected_rca_results (
    event_id text PRIMARY KEY,
    expected_verdict text NOT NULL
);

INSERT INTO dq_expected_rca_results VALUES
('E01','PASS_CANDIDATE'),
('E02','PASS_CANDIDATE'),
('E03','FAIL_SOURCE'),
('E04','FAIL_SOURCE'),
('E05','PASS_CANDIDATE'),
('E06','PASS_CANDIDATE'),
('E07','FAIL_TRANSPORT'),
('E08','PASS_CANDIDATE'),
('E09','FAIL_TRANSPORT'),
('E10','FAIL_TRANSFORM'),
('E11','FAIL_TRANSFORM'),
('E12','PASS_CANDIDATE');

SELECT
    coalesce(x.event_id, a.event_id) AS event_id,
    x.expected_verdict,
    a.event_verdict AS actual_verdict
FROM dq_expected_rca_results AS x
FULL JOIN dq_rca_event_verdicts AS a
  ON a.event_id = x.event_id
WHERE x.expected_verdict
      IS DISTINCT FROM a.event_verdict;
~~~

Kỳ vọng **0 mismatch rows**. Bảng expected được khai báo từ bảng tình huống đã duyệt ở mục 4, không tạo bằng chính view actual.

### 7.10. Mutation tests chứng minh classifier đủ nhạy

**Mutation A — làm E10 transform output đúng lại:**

~~~sql
BEGIN;

UPDATE dq_transform_output
SET amount = 100.00
WHERE event_id = 'E10';

SELECT event_id, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E10';

ROLLBACK;
~~~

Trong transaction, E10 chuyển từ FAIL_TRANSFORM thành **PASS_CANDIDATE**. Oracle baseline vẫn yêu cầu FAIL_TRANSFORM, nên kiểm thử phải **báo mismatch**. Sau rollback, fixture trở về baseline.

**Mutation B — thay amount E09 tại landing từ 900 về 90:**

~~~sql
BEGIN;

UPDATE dq_transport_attempts
SET amount = 90.00
WHERE event_id = 'E09';

SELECT event_id, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E09';

ROLLBACK;
~~~

Trong transaction, **E09** vẫn có output 900 ở transform, vì vậy **first bad boundary chuyển sang TRANSFORM**, không thành PASS. **Sửa landing mà không tái chạy transform tạo sai lệch mới tại tầng sau**. Muốn E09 thành PASS cần recompute transform nhất quán từ input đã sửa.

**Mutation C — xóa extra E08 delivery attempt:**

~~~sql
BEGIN;

DELETE FROM dq_transport_attempts
WHERE attempt_no = 8;

SELECT
    event_id, extra_attempts, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E08';

ROLLBACK;
~~~

E08 phải có **extra_attempts=0 nhưng vẫn PASS_CANDIDATE**, chứng minh delivery retry count khác với business-quality verdict.

### 7.11. Giới hạn của SQL fixture

- Source/landing/output là **synthetic fixtures** đã khóa, không thực sự khởi chạy broker/connector/transform.
- Production phải kiểm **tính độc lập của snapshots**, source manifest FINAL, timestamp/offset và access controls.
- Source table hiện có PK(event_id). Nếu source raw có duplicate ID, cần giữ raw duplicates trước khi tạo bản source unique.
- Logic stage flags dựa trên contract **identity mapping**. Nếu transform có chuyển đổi hợp lệ, comparator phải tính **expected output theo transform_version**.
- Payload đổi ở source-to-landing xác nhận **ranh giới sai lệch**, không chứng minh mạng vật lý/broker là tác nhân.
- Nếu raw source/landing đã bị normalization/overwrite, hạ mức kết luận xuống **SUSPECTED/UNKNOWN**.
- E08 lặp delivery nhưng fixture chưa có bảng effect ledger. Ngoài thực tế phải kiểm idempotency ở business-effect grain.
- Một event có thể chứa nhiều flags; primary verdict chỉ dùng để ưu tiên/gating, audit cần all violations.


## 8. Java 17: phân tầng sai lệch và assert nguồn độc lập

Java 17 có **record, Map/Set, BigDecimal, Instant** để viết inspector không phụ thuộc thư viện ngoài. Chương trình dưới đây là **fixture harness**, không gọi broker hay production DB; kết luận stage của nó dựa trên ba snapshot được cung cấp. Các expected verdict được khai báo **literal độc lập** với hàm xác định verdict.

### 8.1. Chương trình Java 17

~~~java
import java.math.BigDecimal;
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
import java.util.TreeSet;

public final class RootCauseBoundaryInspector {
    record Event(
        String id,
        String customer,
        BigDecimal amount,
        String currency,
        String schemaVersion
    ) {}

    record Delivery(
        int attemptNo,
        Event payload
    ) {}

    record Anomaly(
        String eventId,
        String stage,
        String reason
    ) {}

    static Event e(
            String id,
            String customer,
            String amount) {
        return new Event(
            id, customer,
            new BigDecimal(amount),
            "USD", "event-v1");
    }

    static Delivery d(int attemptNo, Event payload) {
        return new Delivery(attemptNo, payload);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkMoney(
            BigDecimal actual, String expected, String label) {
        check(
            actual.compareTo(new BigDecimal(expected)) == 0,
            label + ": got " + actual);
    }

    // Decimal compareTo và String Objects.equals hỗ trợ
    // null-safe business equality ở boundary.
    static boolean sameBusinessPayload(
            Event left, Event right) {
        return Objects.equals(
                   left.customer(), right.customer())
            && left.amount().compareTo(right.amount()) == 0
            && Objects.equals(
                   left.currency(), right.currency())
            && Objects.equals(
                   left.schemaVersion(), right.schemaVersion());
    }

    static Map<String, Event> indexUnique(
            List<Event> events, String label) {
        Map<String, Event> map = new LinkedHashMap<>();
        for (Event event : events) {
            check(
                map.putIfAbsent(event.id(), event) == null,
                "Duplicate " + label + " event_id "
                    + event.id());
        }
        return map;
    }

    static BigDecimal sumEvents(
            Iterable<Event> events) {
        BigDecimal total = BigDecimal.ZERO;
        for (Event event : events) {
            total = total.add(event.amount());
        }
        return total;
    }

    static Map<String, String> oracle() {
        // Expected độc lập, KHÔNG gọi classifier.
        return Map.ofEntries(
            Map.entry("E01", "PASS_CANDIDATE"),
            Map.entry("E02", "PASS_CANDIDATE"),
            Map.entry("E03", "FAIL_SOURCE"),
            Map.entry("E04", "FAIL_SOURCE"),
            Map.entry("E05", "PASS_CANDIDATE"),
            Map.entry("E06", "PASS_CANDIDATE"),
            Map.entry("E07", "FAIL_TRANSPORT"),
            Map.entry("E08", "PASS_CANDIDATE"),
            Map.entry("E09", "FAIL_TRANSPORT"),
            Map.entry("E10", "FAIL_TRANSFORM"),
            Map.entry("E11", "FAIL_TRANSFORM"),
            Map.entry("E12", "PASS_CANDIDATE")
        );
    }

    public static void main(String[] args) {
        String runId = "RCA-20261120";
        Instant cutoff = Instant.parse(
            "2026-11-20T12:05:00Z");
        Instant asOf = Instant.parse(
            "2026-11-20T12:10:00Z");
        boolean sourceFinal = true;

        // Manifest độc lập với source/landing/output.
        Set<String> expectedIds = Set.of(
            "E01","E02","E03","E04","E05","E06",
            "E07","E08","E09","E10","E11","E12"
        );

        // SOURCE OUTBOX: có hai lỗi business.
        List<Event> sourceRows = List.of(
            e("E01","C01","10.00"),
            e("E02","C02","20.00"),
            e("E03",null, "30.00"),
            e("E04","C04","-40.00"),
            e("E05","C05","50.00"),
            e("E06","C06","60.00"),
            e("E07","C07","70.00"),
            e("E08","C08","80.00"),
            e("E09","C09","90.00"),
            e("E10","C10","100.00"),
            e("E11","C11","110.00"),
            e("E12","C12","120.00")
        );
        Map<String, Event> source = indexUnique(
            sourceRows,"source");

        // TRANSPORT: thiếu E07, lặp E08, sửa E09.
        List<Delivery> deliveries = List.of(
            d( 1, e("E01","C01","10.00")),
            d( 2, e("E02","C02","20.00")),
            d( 3, e("E03",null, "30.00")),
            d( 4, e("E04","C04","-40.00")),
            d( 5, e("E05","C05","50.00")),
            d( 6, e("E06","C06","60.00")),
            d( 7, e("E08","C08","80.00")),
            d( 8, e("E08","C08","80.00")),
            d( 9, e("E09","C09","900.00")),
            d(10, e("E10","C10","100.00")),
            d(11, e("E11","C11","110.00")),
            d(12, e("E12","C12","120.00"))
        );

        // TRANSFORM identity contract, nhưng E10/E11 sai.
        List<Event> outputRows = List.of(
            e("E01","C01","10.00"),
            e("E02","C02","20.00"),
            e("E03",null, "30.00"),
            e("E04","C04","-40.00"),
            e("E05","C05","50.00"),
            e("E06","C06","60.00"),
            e("E08","C08","80.00"),
            e("E09","C09","900.00"),
            e("E10","C10","10000.00"),
            e("E11","C99","110.00"),
            e("E12","C12","120.00")
        );
        Map<String, Event> output = indexUnique(
            outputRows,"transform");

        // Dedupe theo attemptNo đã được xác nhận;
        // vẫn giữ raw deliveries để audit E08.
        List<Delivery> ordered = new ArrayList<>(deliveries);
        ordered.sort(
            Comparator.comparingInt(Delivery::attemptNo));

        Map<String, Event> accepted = new LinkedHashMap<>();
        Map<String, Integer> attemptCounts = new HashMap<>();
        Map<String, List<Event>> attemptsById = new HashMap<>();

        for (Delivery delivery : ordered) {
            Event payload = delivery.payload();
            attemptCounts.merge(payload.id(), 1, Integer::sum);
            accepted.putIfAbsent(payload.id(), payload);
            attemptsById.computeIfAbsent(
                payload.id(), key -> new ArrayList<>()
            ).add(payload);
        }

        // Check same-ID payload conflict riêng.
        for (Map.Entry<String, List<Event>> item
                : attemptsById.entrySet()) {
            Event first = accepted.get(item.getKey());
            for (Event attempt : item.getValue()) {
                check(
                    sameBusinessPayload(first, attempt),
                    "Same-ID payload conflict: "
                        + item.getKey());
            }
        }

        Map<String, String> actual = new LinkedHashMap<>();
        List<Anomaly> cases = new ArrayList<>();
        Set<String> cleanIds = new HashSet<>();

        int passes = 0;
        int sourceFails = 0;
        int transportFails = 0;
        int transformFails = 0;
        int unknowns = 0;
        int duplicateExtraAttempts = 0;

        for (String id : new TreeSet<>(expectedIds)) {
            Event s = source.get(id);
            Event a = accepted.get(id);
            Event t = output.get(id);
            int attempts = attemptCounts.getOrDefault(id, 0);

            duplicateExtraAttempts += Math.max(
                attempts - 1, 0);
            if (attempts > 1) {
                cases.add(new Anomaly(
                    id, "TRANSPORT",
                    "DUPLICATE_DELIVERY_ATTEMPT"));
            }

            boolean sourceMissing = s == null;
            boolean sourceInvalid =
                s != null && (
                    s.customer() == null
                    || s.customer().isBlank()
                    || s.amount().signum() <= 0
                    || !"USD".equals(s.currency()));
            boolean transportMissing = s != null && a == null;
            boolean transportChanged =
                s != null && a != null
                && !sameBusinessPayload(s, a);
            boolean transformMissing = a != null && t == null;
            boolean transformChanged =
                a != null && t != null
                && !sameBusinessPayload(a, t);

            if (s != null) {
                if (s.customer() == null
                        || s.customer().isBlank()) {
                    cases.add(new Anomaly(
                        id,"SOURCE",
                        "SOURCE_REQUIRED_CUSTOMER_MISSING"));
                }
                if (s.amount().signum() <= 0) {
                    cases.add(new Anomaly(
                        id,"SOURCE",
                        "SOURCE_AMOUNT_NOT_POSITIVE"));
                }
            }
            if (transportMissing) {
                cases.add(new Anomaly(
                    id,"TRANSPORT",
                    "MISSING_AT_LANDING"));
            }
            if (transportChanged) {
                cases.add(new Anomaly(
                    id,"TRANSPORT",
                    "PAYLOAD_CHANGED_AT_INGEST"));
            }
            if (transformMissing) {
                cases.add(new Anomaly(
                    id,"TRANSFORM",
                    "TRANSFORM_OUTPUT_MISSING"));
            }
            if (transformChanged) {
                if (a.amount().compareTo(t.amount()) != 0) {
                    cases.add(new Anomaly(
                        id,"TRANSFORM",
                        "TRANSFORM_AMOUNT_CHANGED"));
                }
                if (!Objects.equals(
                        a.customer(),t.customer())) {
                    cases.add(new Anomaly(
                        id,"TRANSFORM",
                        "TRANSFORM_CUSTOMER_CHANGED"));
                }
            }

            String verdict;
            if (sourceMissing && !sourceFinal) {
                verdict = "UNKNOWN_SOURCE_NOT_FINAL";
            } else if (sourceMissing || sourceInvalid) {
                verdict = "FAIL_SOURCE";
            } else if (transportMissing
                    && (!sourceFinal || asOf.isBefore(cutoff))) {
                verdict = "UNKNOWN_AWAITING_DELIVERY";
            } else if (transportMissing || transportChanged) {
                verdict = "FAIL_TRANSPORT";
            } else if (transformMissing || transformChanged) {
                verdict = "FAIL_TRANSFORM";
            } else {
                verdict = "PASS_CANDIDATE";
            }
            actual.put(id, verdict);

            switch (verdict) {
                case "PASS_CANDIDATE" -> {
                    passes++;
                    cleanIds.add(id);
                }
                case "FAIL_SOURCE" -> sourceFails++;
                case "FAIL_TRANSPORT" -> transportFails++;
                case "FAIL_TRANSFORM" -> transformFails++;
                default -> unknowns++;
            }
            System.out.printf(
                "%s source=%s landing=%s output=%s"
                + " attempts=%d verdict=%s%n",
                id,
                s == null ? "MISSING" : s.amount(),
                a == null ? "MISSING" : a.amount(),
                t == null ? "MISSING" : t.amount(),
                attempts,
                verdict);
        }

        Map<String, String> expected = oracle();
        check(actual.keySet().equals(expected.keySet()),
            "Expected ID set and evaluated ID set");
        for (String id : expectedIds) {
            check(
                Objects.equals(
                    actual.get(id), expected.get(id)),
                "Wrong stage for " + id);
        }

        Map<String, Integer> stageCases = new HashMap<>();
        for (Anomaly c : cases) {
            stageCases.merge(c.stage(),1,Integer::sum);
        }

        BigDecimal deliverySum = BigDecimal.ZERO;
        for (Delivery d : deliveries) {
            deliverySum = deliverySum.add(d.payload().amount());
        }
        BigDecimal cleanSum = BigDecimal.ZERO;
        for (String id : cleanIds) {
            cleanSum = cleanSum.add(output.get(id).amount());
        }

        check(source.size() == 12, "Source 12");
        check(deliveries.size() == 12, "Attempts 12");
        check(accepted.size() == 11, "Received 11 IDs");
        check(output.size() == 11, "Output 11 IDs");
        check(expectedIds.size() == 12, "Manifest 12");

        check(!accepted.containsKey("E07"), "Missing E07");
        check(duplicateExtraAttempts == 1, "Extra E08");
        check(attemptCounts.get("E08") == 2, "E08 count");

        check(stageCases.get("SOURCE") == 2,
            "Source anomalies");
        check(stageCases.get("TRANSPORT") == 3,
            "Transport anomalies");
        check(stageCases.get("TRANSFORM") == 2,
            "Transform anomalies");
        check(cases.size() == 7, "All anomaly cases");

        check(passes == 6, "6 clean candidates");
        check(sourceFails == 2, "2 source fail IDs");
        check(transportFails == 2, "2 transport fail IDs");
        check(transformFails == 2, "2 transform fail IDs");
        check(unknowns == 0, "0 unknown in baseline");

        checkMoney(sumEvents(sourceRows),
            "700.00","Source diagnostic sum");
        checkMoney(deliverySum,
            "1520.00","Transport attempt sum");
        checkMoney(sumEvents(accepted.values()),
            "1440.00","Accepted sum");
        checkMoney(sumEvents(outputRows),
            "11340.00","Transform output sum");
        checkMoney(cleanSum,
            "340.00","Clean candidate sum");

        check(cleanIds.equals(
            Set.of("E01","E02","E05","E06","E08","E12")),
            "Clean candidate ID set");

        String productGate =
            sourceFails + transportFails + transformFails > 0
              ? "BLOCKED_MULTI_STAGE"
              : "PASS_RELEASE";
        check(productGate.equals("BLOCKED_MULTI_STAGE"),
            "Product must stay blocked");

        System.out.println("RUN=" + runId);
        System.out.println("EXPECTED=12 SOURCE=12 ATTEMPTS=12");
        System.out.println("RECEIVED_DISTINCT=11 OUTPUT=11");
        System.out.println("STAGE_CASES=SOURCE:2 TRANSPORT:3 TRANSFORM:2");
        System.out.println("BUSINESS_VERDICTS=PASS:6 S:2 T:2 X:2");
        System.out.println(
            "SOURCE_AMOUNT=700.00 ATTEMPTS_AMOUNT=1520.00");
        System.out.println(
            "ACCEPTED_AMOUNT=1440.00 OUTPUT_AMOUNT=11340.00");
        System.out.println(
            "CLEAN_CANDIDATE_AMOUNT=" + cleanSum);
        System.out.println("PRODUCT_GATE=" + productGate);
    }
}
~~~

### 8.2. Kết quả cuối kỳ vọng

~~~text
EXPECTED=12 SOURCE=12 ATTEMPTS=12
RECEIVED_DISTINCT=11 OUTPUT=11
STAGE_CASES=SOURCE:2 TRANSPORT:3 TRANSFORM:2
BUSINESS_VERDICTS=PASS:6 S:2 T:2 X:2
SOURCE_AMOUNT=700.00 ATTEMPTS_AMOUNT=1520.00
ACCEPTED_AMOUNT=1440.00 OUTPUT_AMOUNT=11340.00
CLEAN_CANDIDATE_AMOUNT=340.00
PRODUCT_GATE=BLOCKED_MULTI_STAGE
~~~

Trong các dòng per-ID, E07 không có landing/output; E08 có attempts=2 nhưng PASS; E09 là FAIL_TRANSPORT; E10/E11 là FAIL_TRANSFORM.

**Chú ý:** Java xác minh same-ID deliveries đồng nhất trong fixture; production gặp payload conflict không nên chỉ ném exception làm mất raw, mà phải **audit, quarantine và kết luận chưa đủ tin cậy**. Tương tự, BLOCKED_MULTI_STAGE là policy riêng của fixture, không phải gate tổng quát cho mọi stage.

### 8.3. Vì sao Java dùng BigDecimal và null-safe comparison?

- **BigDecimal** lấy từ chuỗi decimal để tránh sai số double.
- **compareTo** so giá trị tiền (100.0 và 100.00 như nhau theo numeric equality). Nếu format/scale là điều kiện bắt buộc, cần rule riêng.
- **Objects.equals** phân biệt customer_id NULL với string.
- **TreeSet** cho thứ tự event_id ổn định; không suy thứ tự từ HashMap.
- **Stable attemptNo** tránh chọn bản thắng tùy thứ tự xử lý thread.
- **Manifest Set** khai báo độc lập với source/attempts/output.
- **Source FINAL và asOf/cutoff** bảo vệ kết luận missing so với late.
- **Clean amount** chỉ cộng IDs PASS_CANDIDATE, không tự publish.
- **Transform identity contract** là giả định của fixture; pipeline có phép đổi đơn vị hợp pháp phải dùng comparator khác.

### 8.4. Tác động của phép chọn accepted input

Trong fixture, hai attempts E08 giống hệt nên first-wins không đổi payload. Khi có **same-event ID, different payload**:

~~~text
attempt 7 E08 amount=80.00
attempt 8 E08 amount=800.00
~~~

Không chọn tùy một bản rồi tiếp tục như PASS. Cần reason **CONFLICT_SAME_ID_DIFFERENT_PAYLOAD**, giữ cả raw attempts và kiểm producer version/outbox. Một source correction hợp lệ nên có **event/version identity riêng** hoặc contract xác định rõ cách sửa, không mượn redelivery để thay history.


## 9. Điều tra sâu: từ ranh giới sai lệch tới cơ chế gốc

### 9.1. Vị trí lỗi khác với root mechanism

Một báo cáo RCA không chỉ nói **“lỗi tại transform”**. Nó nên trả lời:

- **Symptom:** đầu ra sai như thế nào và ai bị ảnh hưởng?
- **First bad boundary:** sai lệch đầu tiên đã được chứng minh ở stage nào?
- **Direct mechanism:** phép toán, cấu hình, retry, serializer hoặc JOIN nào tạo khác biệt?
- **Preconditions:** vì sao cấu hình/hành vi đó được phép hoạt động?
- **Detection gap:** vì sao monitor/contract không phát hiện trước khi dữ liệu ra consumer?
- **Correction:** phải sửa payload, thuật toán hay cấu hình ở đâu?
- **Prevention:** constraint, test và alert nào ngăn tái diễn?
- **Recovery proof:** replay đối chứng nào chứng minh số liệu đã được phục hồi?

**Một bước sai ở pipeline có thể là hậu quả của lỗi bước trước.** E09 xuất hiện trong transform output=900, nhưng landing đã là 900, nên không quy cho phép transform.

### 9.2. E03 và E04: điều tra lỗi nguồn

E03 thiếu customer_id và E04 có amount=-40.00 **ngay trong outbox**. Giả thuyết sâu cần kiểm:

| Giả thuyết | Bằng chứng có thể kiểm | Có thể kết luận ngay? |
|---|---|---|
| Producer bỏ qua required customer validation | Producer code, request, validation log | Chưa |
| Source phát event trước khi customer resolved | Domain state machine, status, contract | Chưa |
| Serializer biến missing thành null | Raw producer object vs serialized outbox | Chưa |
| Amount là refund hợp lệ nhưng bị gắn sai event type | Business event type/refund contract | Chưa |
| Unit/scale đã sai trước outbox | Ledger/source trước outbox, producer transform | Chưa |
| Source outbox không đạt contract hiện hành | E03 NULL, E04 -40 và rule v1 | **Đã xác nhận** |

Nếu E04 thực sự là refund và contract cho phép amount âm cho REFUND event, **rule sai scope** có thể là vấn đề. Cần kiểm event type/rule version. Fixture đã quy định tất cả là giao dịch dương, nên lỗi đã được xác nhận theo phạm vi bài.

**Khắc phục:** source owner kiểm valid states, required/domain constraints và correction events; không tự thay NULL bằng customer_id giả hoặc ABS(-40).

### 9.3. E07: truy tìm event mất ở đâu

Bằng chứng đầu:

~~~text
Expected manifest FINAL: E07 expected
Source outbox:          E07 present amount=70.00
Transport attempts:     E07 absent through cutoff
Accepted landing:       E07 absent
Transform output:       E07 absent
~~~

Những điểm cần kiểm:

1. Outbox E07 đã được **mark emitted** hay chỉ được lưu?
2. Producer có **send attempt, broker ACK, partition/offset** không?
3. Broker có log E07 và retention còn đủ không?
4. Consumer group đã commit offset vượt E07 chưa?
5. Có fail/filter/quarantine E07 trước raw landing không?
6. Có DLQ, parking lot hoặc schema reject nào giữ E07 không?
7. Cutoff có đúng event-time/allowed lateness không?
8. Mọi expected partitions đã chốt watermark chưa?

**Đã xác nhận boundary:** nguồn có E07, landing không có sau cutoff. **Chưa xác nhận mechanism:** “broker làm mất” chỉ là giả thuyết cho tới khi kiểm send/ACK/offset/consumer logs.

**Khôi phục:** xác định nguồn còn E07, replay qua inbox idempotent hoặc nạp lại snapshot có kiểm soát. Nếu dedupe retention đã hết, tránh replay thẳng vào projection cũ; cân nhắc rebuild riêng và atomic swap.

### 9.4. E08: giao lại không nhất thiết là lỗi dữ liệu

Trong hệ thống at-least-once, consumer có thể:

~~~text
Receive E08
  -> INSERT business effect trong DB
  -> COMMIT
  -> Crash trước broker ACK
  -> Broker redeliver E08
  -> Inbox unique key nhận diện đã xử lý
  -> Không cộng amount lần hai
  -> ACK
~~~

Cần **đếm riêng**:

- **delivery_attempts(E08)=2**;
- **accepted_logical_event(E08)=1**;
- **business_effect_count(E08)**: phải kiểm ledger effect thật;
- **payload_conflict(E08)=false** trong fixture;
- **replay policy** phù hợp retention/offset.

Không tự ghi “data duplicate bug” khi chỉ thấy attempts=2. Ngược lại, không tuyên bố idempotence chỉ từ accepted table nếu downstream effect đã cộng hai lần.

### 9.5. E09: sai số tiền giữa outbox và landing

~~~text
SOURCE OUTBOX E09 amount:  90.00
LANDING E09 amount:      900.00
TRANSFORM E09 amount:    900.00
Expected mapping:          identity
Difference first observed: source-to-landing +810.00
~~~

Điều tra **producer serializer, source envelope, connector, broker value serializer, deserializer, locale, scale, parsing và raw landing writer**. Nếu outbox lưu 90 nhưng producer emit bytes chứa 900, lỗi có thể ở **source-side serialization**; ranh giới outbox→landing vẫn đúng, nhưng owner có thể là producer.

Nếu có source-signed canonical digest và landing digest, có thể định vị sớm hơn. Nếu chỉ có hai bảng đã bị sửa hoặc không có lineage, phải giữ mức **SUSPECTED**.

### 9.6. E10: nghi ngờ sai đơn vị ở transform

E10 landing amount=100 và output=10000. Hai khả năng:

- Mapping v1 **bắt buộc USD→USD identity**, nhưng code nhân 100 do nhầm đơn vị cent → lỗi transform.
- Contract thực ra muốn **USD→minor units**, output phải đặt tên amount_cents, giữ unit metadata và consumer hiểu 10000 cents = 100 USD → có thể là output đúng theo contract khác.

Fixture chốt output amount vẫn đơn vị USD, nên E10 là lỗi. Production phải kiểm **field semantic, unit, currency, rounding, transform_version và consumer contract**.

Để xác nhận mechanism: tái chạy transform v1 trên input E10 cố định, log bước tính, so code/config/feature flag trước-sau deploy. Sửa lỗi, tạo output revision và đối soát theo cùng scale.

### 9.7. E11: sai customer mapping dù tổng tiền vẫn khớp

E11 input C11, output C99 và amount=110 ở cả hai. Cần:

- Kiểm JOIN cardinality: một input tạo đúng một output?
- Kiểm join key có thiếu source/tenant namespace?
- Kiểm fallback gán C99 khi lookup không thấy C11?
- Kiểm mapping table snapshot và effective-date?
- Kiểm canonicalization source value C11?
- Kiểm rule version có cho phép đổi customer_id không?

**Amount reconciliation không phát hiện E11.** Phải so field-level lineage/customer reference.

### 9.8. Five Whys hữu ích nhưng không thay evidence

~~~text
Why output 10000?   -> mapper đã nhân amount 100
Why mapper nhân 100? -> có rule chuyển USD sang cents
Why áp lên USD output? -> tên field/unit không version rõ
Why test không bắt? -> unit tests chỉ kiểm số dương/format
Why release lọt? -> thiếu before/after reconciliation gate
~~~

Đây là **chuỗi giả thuyết minh họa**, không phải kết luận điều tra. Mỗi “Why” phải gắn **commit/config, test history, rule contract và dấu thời gian** trước khi xem là confirmed mechanism.


## 10. Báo cáo và chỉ số RCA có tử số/mẫu số rõ ràng

### 10.1. Đếm lỗi theo cấp, không trộn đơn vị

| Metric | Tử số/mẫu số | Expected fixture | Ý nghĩa |
|---|---|---|---|
| **SOURCE_CONTRACT_FAILURE_RATE** | Invalid source events / source events | 2/12=16,67% | Source quality |
| **EXPECTED_ID_COVERAGE** | Expected IDs có landing / expected IDs | 11/12=91,67% | Transmission completeness |
| **DELIVERY_EXTRA_ATTEMPT_RATE** | Extra attempts / all attempts | 1/12=8,33% | Retry pressure |
| **DUPLICATED_KEY_RATE** | IDs >1 attempts / distinct received IDs | 1/11=9,09% | Keys giao lặp |
| **INGEST_PAYLOAD_MISMATCH_RATE** | IDs khác payload / IDs có source+landing | 1/11=9,09% | Ingest integrity |
| **TRANSFORM_PAYLOAD_MISMATCH_RATE** | IDs khác output / IDs có landing+output | 2/11=18,18% | Mapping consistency |
| **TRANSFORM_OUTPUT_COVERAGE** | Accepted IDs có output / accepted IDs | 11/11=100% | Không mất thêm output |
| **STRICT_CLEAN_EVENT_RATE** | Clean candidate IDs / expected IDs | 6/12=50% | End-to-end readiness |
| **FAILED_EVENT_RATE** | Failed logical IDs / expected IDs | 6/12=50% | Business impact |
| **STAGE_ANOMALY_CASE_COUNT** | Cases ở mỗi stage | 2+3+2=7 | Incident investigation |
| **CONFIRMED_BOUNDARY_COVERAGE** | Cases có before/after evidence / cases điều tra | 7/7 ở fixture synthetic | Độ phủ ranh giới |
| **UNKNOWN_ATTRIBUTION_RATE** | Cases chưa xác định stage / cases điều tra | 0/7 ở fixture đã FINAL | Nợ xác minh |

**7 anomaly cases / 12 events không phải failed-event rate.** E08 lặp được xử lý đúng, còn một event thực tế có thể có nhiều anomalies. Stage cases, logical IDs và delivery attempts có **đơn vị khác nhau**.

### 10.2. Tách confirmed stage khỏi confirmed mechanism

~~~text
event_id=E10
first_bad_stage=TRANSFORM
first_bad_boundary=LANDING-v1 -> CURATED-v1
stage_confidence=CONFIRMED_STAGE
mechanism_hypothesis="USD to cents scaling"
mechanism_confidence=SUSPECTED
root_code_commit=UNVERIFIED
owner=transform-service
publication=BLOCKED
~~~

Không dùng duy nhất **root_cause=TRANSFORM** thay cả bản điều tra. Metric attribution phải nêu rõ nó đo **stage boundary** hay **cơ chế gốc đã được chứng minh**.

### 10.3. Mẫu báo cáo RCA một lô

~~~text
INCIDENT_ID: RCA-FIXTURE-001
STATE: Investigating / Remediating
PRODUCT: orders_curated, full-coverage release
RUN: RCA-20261120
AS_OF: 2026-11-20T12:10:00Z
SOURCE SNAPSHOT: OUTBOX-v1, manifest FINAL
LANDING SNAPSHOT: LANDING-v1
TRANSFORM VERSION: identity-mapping-v1
OUTPUT SNAPSHOT: CURATED-v1

SYMPTOMS:
  12 expected IDs; 12 attempts; 11 distinct received
  E03 source customer missing, E04 source amount negative
  E07 missing at landing; E08 delivery redelivered
  E09 amount changed 90->900 source-to-landing
  E10 amount changed 100->10000 in transform
  E11 customer C11->C99 in transform

IMPACT:
  6/12 IDs not safe as clean candidates
  6/12 clean candidates, 340.00 USD diagnostic
  Product publication BLOCKED_MULTI_STAGE

BOUNDARY EVIDENCE:
  Cases SOURCE=2, TRANSPORT=3, TRANSFORM=2
  Source manifest, attempts and transform snapshots
  Per-ID field comparisons and lineage pointers

UNKNOWN MECHANISMS:
  exact E07 loss point
  exact E09 modifier
  E10 scale code and E11 mapping root

ACTIONS:
  source correction and validation
  transport replay with idempotency
  transform reprocess with fixed version
  re-evaluate ID sets, fields, amount bridge, gate
  retain source/landing/output audit revisions
~~~

**Một RCA tốt giữ những câu chưa biết.** Không bịa cơ chế cụ thể chỉ để đóng incident.

### 10.4. Báo P/F/UNKNOWN theo stage và theo event

~~~text
SOURCE CONTRACT:
  PASS 10, FAIL 2, UNKNOWN 0        (12 source IDs)
TRANSPORT PRESENCE:
  DELIVERED 11, MISSING 1          (12 expected IDs)
TRANSPORT PAYLOAD INTEGRITY:
  MATCH 10, MISMATCH 1             (11 delivered IDs)
TRANSFORM PAYLOAD INTEGRITY:
  MATCH 9, MISMATCH 2              (11 accepted with output)
END-TO-END EVENT GATE:
  PASS_CANDIDATE 6, FAIL 6, UNKNOWN 0 (12 expected IDs)
~~~

**Không cộng các tỷ lệ từng stage** để ra end-to-end failure rate. Populations khác nhau và có thể chồng nhau. Trên dữ liệu thật, giữ **UNKNOWN** cho stage thiếu chứng cứ.

### 10.5. Giám sát theo phiên bản và dữ liệu đã chốt

Dashboard nên chia theo **producer_version/source_snapshot/schema_version**, **broker topic/partition/offset, connector_version**, **transform_version/code commit/config**, **event/sent/received/processed times**, **tenant/region/product**, **rule_id/expected denominator**, **first bad stage/confidence/owner**.

Nếu E09-like mismatches tăng sau connector v3, đây là một **tín hiệu cần điều tra**, chưa đủ chứng minh v3 gây lỗi. Nếu E10-like x100 tăng sau deploy, đối soát unit contract và transform diff. Cần lưu cả before/after để tránh tương quan giả.

### 10.6. Ảnh hưởng sáu chiều data quality

| Dimension | Triệu chứng | Stage evidence |
|---|---|---|
| **Completeness** | E03 thiếu customer, E07 thiếu event | Source required rule, manifest vs landing |
| **Validity** | E04 amount âm | Contract/domain tại nguồn |
| **Accuracy** | E09 90→900; E10 100→10000 | Source truth, before/after fields |
| **Consistency** | E11 C11→C99 | Transform lineage và customer reference |
| **Uniqueness** | E08 hai deliveries | Event/delivery grain và effect ledger |
| **Timeliness** | E07 quá cutoff, E08 redelivery | Send/receive/ACK, watermark |

Một lỗi có thể ảnh hưởng nhiều dimensions; không cần ép vào một dimension nếu dữ liệu vừa thiếu vừa không hợp lệ.

## 11. Quarantine, replay và phát hành an toàn

### 11.1. Xử lý theo nơi cần sửa

| Bằng chứng | Xử lý an toàn | Sai lầm cần tránh |
|---|---|---|
| E03 customer NULL ở nguồn | Source correction theo business key/version | Bịa customer mặc định |
| E04 amount âm | Kiểm domain/event type, sửa source/contract có duyệt | ABS(amount) rồi PASS |
| E07 không tới landing | Truy send/ACK/broker/consumer, replay idempotent | Tạo E07 giả ở output |
| E08 giao lặp | Dedupe durable, kiểm effect ledger, audit retry | Xóa raw hoặc cộng hai lần |
| E09 payload đổi ở ingest | Quarantine landing lỗi, source digest và replay | Sửa output trước khi xác minh nguồn |
| E10 transform x100 | Sửa mapping/version, recompute input đúng | Chia output/100 không kiểm unit |
| E11 customer mapping | Kiểm lookup snapshot/key và rerun | Thay C99 thủ công không audit |

Quarantine cần **raw pointer, stage, reason, snapshot, owner, opened_at, next_retry_at, disposition**. Một event lỗi nhiều tầng phải lưu **linked violations**, không bị gộp mất bằng chứng.

### 11.2. Không replay sai tầng

Nếu sửa E09 ở landing, cần **chạy lại transform từ landing đã sửa**, không giữ curated output cũ. Nếu sửa source E04, phát correction event theo identity/version hợp lệ và rebuild downstream.

Chỉ sửa output E10 về 100 có thể khắc phục snapshot hiện hành nhưng transform vẫn sai cho batch tiếp theo. **Corrective action** sửa dữ liệu đã sai; **preventive action** sửa cơ chế và kiểm soát.

### 11.3. Replay idempotent và có lineage

1. Đóng băng affected IDs và source snapshot/version.
2. Xác minh authoritative references và transform contract.
3. Tạo **replay_run_id**, giữ original_run_id, owner approval.
4. Kiểm stable logical event key, version ordering và idempotency ledger.
5. Áp correction/rebuild trong staging cô lập.
6. Kiểm lại **ID set, duplicate attempts, payload parity, rules, amount bridge và all violations**.
7. So before/after, tính consumer impact và published snapshot revision.
8. **Atomic publish/swap** chỉ khi gate đạt, giữ audit và thông báo consumer.

Nếu inbox/dedupe hết retention, replay E08 hoặc events cũ có thể áp business effect lần hai. Không replay trực tiếp vào consumer hiện hành khi chưa có biện pháp idempotence; cân nhắc **rebuild projection cô lập**.

### 11.4. Publication gate không mất đi khi đã tìm thấy root cause

Biết “E10 do scale” **không tự làm dữ liệu an toàn**. Gate chỉ PASS khi:

- E03/E04 được sửa đúng contract hoặc phân loại event type hợp lệ có duyệt.
- E07 được khôi phục và expected ID set đầy đủ.
- E08 được xác minh chỉ có một business effect.
- E09 source-to-landing parity đạt.
- E10/E11 transform đúng mapping/version và reference.
- Không còn UNKNOWN trọng yếu; những nguồn tham chiếu liên quan FINAL.
- Output được version hóa, replay không tạo lỗi mới; consumer nhận đúng snapshot.

**Điều tra hoàn thành khác với dữ liệu được phép công bố.**

### 11.5. Audit history và bảo vệ dữ liệu

~~~text
incident_id / hypothesis_id / hypothesis_confidence
source_system / producer_version / tenant_id / event_id
source_snapshot_id / source_manifest_id / source_final
transport_attempt_id / topic / partition / offset
landing_snapshot_id / received_at / checksum
accepted_dedupe_key / dedupe_rule_version
transform_run_id / transform_version / code_commit
curated_snapshot_id / published_snapshot_id
expected_field_values / observed_field_values / field_path
first_divergent_stage / all_stage_flags / primary_verdict
reason_codes / evidence_links / owner / escalation_SLA
impact_ID_set / amount_bridge / consumer_impact
quarantine_pointer / correction_event_id / replay_run_id
investigation_as_of / evaluated_at / supersedes_run_id
approval / final_release_gate / incident_status
~~~

Trong production, customer_id có thể là định danh nhạy cảm. Không in payload có PII vào alerts hay CI logs; dùng IDs/hash/pointers có phân quyền và tuân thủ retention.


## 12. Ma trận kiểm thử hồi quy và fault injection cho RCA

### 12.1. Những tình huống phải phát hiện

| Test | Thay đổi có chủ đích | Expected khi đánh giá |
|---|---|---|
| **T01** | Baseline 12 source, 12 attempts, 11 unique landing | Phát hiện missing E07 + duplicate E08 |
| **T02** | E03 source customer=NULL, landing/output cũng NULL | **FAIL_SOURCE**, không gắn lỗi transform |
| **T03** | E04 source amount=-40.00 | **FAIL_SOURCE** vì contract yêu cầu dương |
| **T04** | E07 vắng và source/manifest FINAL, sau cutoff | **FAIL_TRANSPORT** |
| **T05** | E07 vắng, chưa tới cutoff | **UNKNOWN_AWAITING_DELIVERY**, chưa kết luận mất |
| **T06** | E08 có hai identical attempts, dedup còn một | Transport warning, business **PASS_CANDIDATE** |
| **T07** | E08 bản lặp amount=800 thay vì 80 | **SAME_ID_PAYLOAD_CONFLICT**, quarantine |
| **T08** | E09 source=90, landing=900, output=900 | **FAIL_TRANSPORT** |
| **T09** | E09 landing sửa thành 90 nhưng output vẫn 900 | **FAIL_TRANSFORM**, không thành PASS |
| **T10** | E09 landing và output đều sửa về 90 | **PASS_CANDIDATE** nếu các checks khác đạt |
| **T11** | E10 source/landing=100, output=10000 | **FAIL_TRANSFORM** |
| **T12** | E10 output sửa về 100 | **PASS_CANDIDATE** và oracle baseline mismatch |
| **T13** | E11 customer landing C11/output C99 | **FAIL_TRANSFORM** dù amount sum không đổi |
| **T14** | E11 output customer sửa về C11 | **PASS_CANDIDATE** nếu mapping contract còn identity |
| **T15** | E03 source sửa NULL→C03, landing/output vẫn NULL | First bad chuyển thành **FAIL_TRANSPORT** |
| **T16** | E04 source sửa -40→40, landing/output vẫn -40 | First bad chuyển thành **FAIL_TRANSPORT** |
| **T17** | E08 có thêm 100 identical retries | Extra attempts tăng, logical effects vẫn phải là **1** |
| **T18** | Không có source manifest FINAL | **UNKNOWN_SOURCE_MATURITY** cho phần chưa chứng minh |
| **T19** | Source không có E07 và manifest FINAL kỳ vọng E07 | **FAIL_SOURCE_ID_MISSING**, không quy transport |
| **T20** | Landing nhận event_id ngoài manifest | **UNEXPECTED_LANDING_ID**, block và điều tra |
| **T21** | Transform output mất E12 dù landing có E12 | **FAIL_TRANSFORM_OUTPUT_MISSING** |
| **T22** | Transform output thêm E99 không có landing | **UNEXPECTED_OUTPUT_ID** |
| **T23** | Accepted input E10=100, transform legitimate output amount_cents=10000 | PASS chỉ khi **unit/contract/version** yêu cầu cents |
| **T24** | Output gộp E11 vào customer sai nhưng total amount khớp | Field-level comparison vẫn **FAIL_TRANSFORM** |
| **T25** | Chỉ so source và output, không lưu landing | Không được xác nhận stage của E09/E10: **UNKNOWN_STAGE** |
| **T26** | Replay E08 sau khi dedupe TTL hết | Cần idempotency/rebuild; không tự coi PASS |
| **T27** | Checksum source/landing khác do thứ tự JSON keys | So canonical payload và version trước khi kết luận corruption |
| **T28** | E09 output tình cờ về 90 dù landing 900 | Ghi transport mutation và transform mutation, **không coi pipeline sạch** |
| **T29** | Job transform chạy trên snapshot cũ | **STALE_EVIDENCE**, không so khác version như cùng một run |
| **T30** | Manifest đếm đủ 12 nhưng chỉ 11 distinct IDs | Gate phải bắt **ID-set mismatch**, không chỉ COUNT(*) |

**Một test tốt phải bao phủ cả tình huống không đủ chứng cứ**; nếu mọi lỗi đều được đưa vào SOURCE/TRANSPORT/TRANSFORM dù thiếu snapshots, bộ classifier sẽ có false certainty.

### 12.2. Mutation test phải chứng minh oracle phát hiện thay đổi

Trong SQL mục 7, mutation sửa E10 output thành 100 sẽ làm E10 **từ FAIL_TRANSFORM chuyển PASS_CANDIDATE**, và expected baseline phải **báo mismatch**. Đây không phải lỗi của bộ test; ngược lại, **bộ test đã phát hiện được trạng thái khác oracle**.

Mutation sửa E09 landing từ 900 thành 90 nhưng **không tái xử lý transform** dẫn tới:
- Source E09=90;
- Landing E09=90;
- Output E09=900.

Kết quả đúng là **FAIL_TRANSFORM**, không PASS. Đây là bài tập chứng minh **sửa lỗi tại một boundary đòi recompute những stage sau**, thay vì patch cục bộ một bảng rồi đóng incident.

### 12.3. Kiểm soát trường hợp hai lỗi đồng thời

Một record thực tế có thể:

~~~text
SOURCE E03 customer=NULL, amount=-40
LANDING E03 customer=NULL, amount=-400
OUTPUT E03 customer=C99, amount=-40000
~~~

Một hệ thống kiểm RCA tốt phải ghi:

~~~text
SOURCE_REQUIRED_CUSTOMER_MISSING
SOURCE_AMOUNT_NOT_POSITIVE
TRANSPORT_AMOUNT_CHANGED
TRANSFORM_CUSTOMER_CHANGED
TRANSFORM_AMOUNT_CHANGED

primary_first_bad_stage=SOURCE
all_stage_flags=[SOURCE, TRANSPORT, TRANSFORM]
publication=BLOCKED
~~~

Nếu chỉ lưu primary stage SOURCE rồi xóa các stage khác, một hotfix cho source có thể làm lỗi transport/transform xuất hiện ở batch mới. Cần **multi-label reason results** và linked cases.

### 12.4. Metamorphic tests: thay đổi vô hại không làm verdict đổi

- Đổi thứ tự **các row source** nhưng ID set/values không đổi → expected stage flags không đổi.
- Đổi thứ tự output rows nhưng giữ event_id và payload → field comparison không đổi.
- Gửi thêm identical E08 delivery, dedupe đúng → E08 clean-candidate verdict không đổi (attempt count đổi).
- Đổi trace_id hoặc display label mà không đổi business payload → canonical content equality không đổi.
- Chạy lại cùng input/rule/snapshots với run ID mới → kết quả DQ và stage attribution giống nhau.
- Chuyển timezone hiển thị nhưng giữ cùng UTC Instant → verdict không đổi.

Những thay đổi **phải làm verdict đổi**: đổi accepted amount E09, output E10, customer E11, source-final cutoff, hoặc transform contract về unit.

### 12.5. Bắt lỗi mất bản ghi khi JOIN

Một anti-pattern:

~~~sql
-- Không dùng riêng phép INNER JOIN này để đo coverage:
SELECT count(*)
FROM dq_accepted_landing AS a
JOIN dq_transform_output AS t
  ON t.event_id = a.event_id;
~~~

Nếu transform mất E12, INNER JOIN vẫn trả số lượng các row còn khớp; nó không tự nêu **E12 missing**. Phải bắt đầu từ accepted expected IDs và dùng **LEFT JOIN** hoặc anti-join. Tương tự, nếu transport mất E07, mọi query chỉ bắt đầu từ accepted landing đều bỏ quên E07.

### 12.6. Một ca không thể quy lỗi khi thiếu snapshot

Giả sử chỉ có:

~~~text
ledger expected E09 amount=90
curated output E09 amount=900
source outbox raw missing
landing raw missing
transform version unknown
~~~

Kết luận có thể xác minh: **end-to-end amount mismatch 810 USD**. Không thể xác minh stage. Dashboard phải ghi **UNKNOWN_STAGE / INSUFFICIENT_BOUNDARY_EVIDENCE** kèm owner và yêu cầu thu thập source/landing, không gán tự động TRANSFORM vì bảng cuối cùng sai.

### 12.7. Phát hành revision sau hồi phục

Một test end-to-end nên kiểm:

1. Baseline gate=BLOCKED_MULTI_STAGE.
2. Source E03/E04 được sửa qua correction version được duyệt.
3. E07 có landing sau replay, không nhân E08 effect.
4. E09 chuẩn hóa lại source-to-landing parity với raw có chữ ký/audit.
5. Transform chạy lại cho cùng accepted IDs, E10/E11 đúng.
6. Event completeness=12/12, không unexpected/missing, all required rules PASS.
7. Clean candidate amount **được tính lại từ bộ data đã sửa**, **không dùng mặc định 340.00** vì input E04/E09 và tập event đã đổi.
8. Tạo release snapshot mới với checksum, run ID, owner approval và atomic commit.
9. Retain original FAILED run và link supersedes để consumer truy vết.

**Mục tiêu của replay không phải làm cho số ở báo cáo cũ khớp bằng cách chỉnh tay.** Nó phải tạo được một phiên bản dữ liệu đúng với source-of-truth và contract mới, có thể kiểm lại độc lập.


## 13. Bài tập thực hành

### Bài 1 — Triệu chứng đầu ra và điểm sai đầu tiên

Bảng output cho E09 có amount=900. Ledger xác nhận 90. Có thể lập tức kết luận transform tạo lỗi không? Những snapshots nào giúp xác định stage?

### Bài 2 — Phân biệt lỗi nguồn với lỗi downstream

E03 có customer_id NULL ở source, landing và output. Hãy nêu first bad stage và lý do tại sao không thể quy ngay cho JOIN của transform.

### Bài 3 — Giá trị âm nhưng có thể là refund

E04 amount=-40 tại source. Rule trong fixture yêu cầu amount dương. Nếu production có một event REFUND hợp lệ mang số âm, cần kiểm điều gì trước khi kết luận source defect?

### Bài 4 — 12 attempts nhưng chỉ 11 unique IDs

Nguồn chốt 12 IDs E01–E12. Landing có 12 attempts, E08 xuất hiện hai lần và E07 không tới. Tính số distinct received IDs, missing expected IDs và extra delivery attempts.

### Bài 5 — Hai kiểu tỷ lệ trùng khác nhau

Với một extra attempt trên 12 delivery attempts và một duplicate key trên 11 distinct received IDs, tính extra attempt rate và duplicated-key rate. Vì sao hai tỷ lệ không bằng nhau?

### Bài 6 — Redelivery và business effect

E08 được broker giao hai lần, payload giống nhau. Đã đủ bằng chứng kết luận có hai order hợp lệ hoặc hai lần hạch toán không? Cần thêm bảng/chứng cứ nào?

### Bài 7 — Missing hay late?

E07 có trong source outbox nhưng chưa thấy ở landing. Khi source manifest chưa FINAL và cutoff chưa tới, có được ghi FAIL_TRANSPORT_MISSING không? Verdict nào trung thực hơn?

### Bài 8 — Source FINAL nhưng không có emission evidence

Manifest và source outbox có E07, nhưng thiếu log producer send/ACK; landing không thấy E07 sau cutoff. Có thể xác định ranh giới sai lệch nào? Có được khẳng định broker làm mất message không?

### Bài 9 — E09 so source/landing/output

E09 source=90, landing=900, output=900. Xác định first bad boundary. Tổng output so source khác 810 có đủ chứng minh root mechanism là parser sai scale không?

### Bài 10 — E10 transform x100

E10 source=100, landing=100, output=10000. Stage nào đã tạo sai lệch theo identity contract? Nếu contract thật định nghĩa amount_cents thì kết luận có thể thay đổi thế nào?

### Bài 11 — E11 tổng tiền không đổi

E11 landing customer=C11, output customer=C99, amount cả hai=110. Vì sao tổng amount không phát hiện lỗi? Cần phép kiểm nào?

### Bài 12 — Tổng amount source

Cộng các amount 10,20,30,-40,50,60,70,80,90,100,110,120. Kết quả có được gọi doanh thu hợp lệ không?

### Bài 13 — Tổng amount trên delivery attempts

Từ tổng source=700, mất E07 amount=70, có E08 lặp thêm 80 và E09 nhận 900 thay cho 90. Tính tổng trên tất cả attempts. Chỉ số này thuộc grain nào?

### Bài 14 — Tổng sau dedupe

E08 có hai identical attempts amount=80. Tính accepted landing sum nếu source attempt sum=1520 và chỉ nhận một business event E08.

### Bài 15 — Tổng transform output

Accepted sum=1440. E10 được đổi 100→10000, E11 chỉ thay customer. Tính output sum và mức chênh giữa transform output với accepted input.

### Bài 16 — Amount của clean candidates

Sáu clean events là E01,E02,E05,E06,E08,E12 với amounts 10,20,50,60,80,120. Tính tổng. Có thể phát hành như doanh thu của đủ 12 expected IDs không?

### Bài 17 — Đếm 7 anomalies nhưng chỉ 6 failed events

Source có 2 anomalies, transport có 3, transform có 2. Tại sao event gate chỉ chặn 6 IDs? Event nào là anomaly không làm failed business event?

### Bài 18 — Null-safe comparison

E03 customer NULL ở cả nguồn và landing. Toán tử so NULL-safe phải kết luận thay đổi hay không? Nếu transform đổi NULL thành C99, điều kiện so sánh nào giúp phát hiện?

### Bài 19 — Source được sửa, downstream chưa được rebuild

Bạn sửa E03 source.customer_id từ NULL thành C03 nhưng landing/output vẫn NULL. First bad stage mới là gì? Vì sao việc sửa source một mình chưa đủ để release?

### Bài 20 — Sửa E09 landing nhưng không sửa output

Đổi landing E09 về 90, giữ output E09=900. Phân loại mới và bước phục hồi tiếp theo là gì?

### Bài 21 — Same-ID different payload

E08 attempt 7 amount=80, attempt 8 amount=800. Consumer chọn attempt 7 và bỏ attempt 8. Có thể vẫn báo PASS và xóa raw attempt 8 không? Nêu cách xử lý.

### Bài 22 — Không có snapshot trung gian

Bạn chỉ có ledger 90 và output 900 cho E09; source outbox và landing raw không tồn tại. Có thể kết luận chính xác stage nào không? Cần báo confidence gì?

### Bài 23 — First bad stage vs root mechanism

E10 input transform=100, output=10000, transform contract identity. Có thể xác nhận stage. Những thông tin nào cần thêm để khẳng định nguyên nhân là code nhân 100?

### Bài 24 — Khi nào dùng checksum?

Một payload JSON có cùng business fields nhưng producer và consumer serialize khác thứ tự keys. Byte checksum khác. Có được báo PAYLOAD_CORRUPTED về nghiệp vụ ngay không? Phép kiểm nào nên chạy tiếp?

### Bài 25 — Lỗi đã có ở nguồn và lỗi mới ở transform

Một event có customer NULL và amount -40 tại source; landing amount -400; output amount -40000 và customer=C99. Primary stage và danh sách stage flags phải ra sao?

### Bài 26 — Anti-join và mất ID

Vì sao SQL INNER JOIN accepted_landing với transform_output không đủ để phát hiện E07 bị mất ở transport? Muốn đo completeness end-to-end phải bắt đầu từ nguồn nào?

### Bài 27 — Replay sau dedupe TTL

E08 replay sau một năm khi durable inbox chỉ lưu sáu tháng. Có thể gửi thẳng vào consumer để cộng effect không? Đề xuất cách xử lý an toàn.

### Bài 28 — Metrics có mẫu số khác nhau

Tính source contract failure rate, landing expected ID coverage, transport integrity mismatch rate, transform integrity mismatch rate, strict clean event rate trong fixture. Nêu mẫu số của từng chỉ số.

### Bài 29 — Hai mục tiêu khác nhau sau khắc phục

Sửa code E10 để amount không x100 và backfill đúng 100 cho snapshot hiện tại. Corrective action và preventive action khác nhau như thế nào? Cần test gì để đóng incident?

### Bài 30 — Thiết kế RCA report

Viết dàn ý cho một RCA trên pipeline nhận 100.000 events/ngày, nơi 200 IDs mất, 500 duplicate attempts, 50 payload corrupt và một JOIN tạo sai customer_id cho 300 IDs. Nêu cách phân scope, bằng chứng, metric, owner và publication gate; khi nào được gọi mechanism confirmed?

### Bài 31 — Chỉ có metric PASS trên các rows đã nhận

Landing có 11 IDs đều có payload đúng định dạng, dashboard báo 100% pass. Manifest kỳ vọng 12 và E07 vắng. Dashboard sai ở đâu, cần thêm metric gì?

### Bài 32 — Một lỗi upstream đã được downstream tự chữa

E09 source=90, landing=900, transform output quay lại 90 do một rule clamp/sửa. Output trùng source. Có nên kết luận không có lỗi và không cần RCA không?

### Bài 33 — Bảo toàn nguồn audit

Một kỹ sư muốn xóa các transport duplicate attempts để giảm chi phí lưu trữ, sau đó tính uniqueness rate từ bảng đã dedupe. Những chứng cứ RCA nào có thể mất? Nên thiết kế retention ra sao?

### Bài 34 — Quy tắc timeliness có độ trễ cho phép

Allowed lateness của source là 30 phút. Một sự kiện dự kiến chưa có landing sau 10 phút nhưng source chưa FINAL. Cảnh báo nên ở mức nào? Sau 60 phút và source FINAL cần thêm điều kiện gì trước khi gọi missing confirmed?

### Bài 35 — Kiểm thử nhiều chiều chất lượng

Một tổ chức muốn tuyên bố pipeline DATA_QUALITY hoàn toàn đạt cả sáu chiều. Vì sao việc xác minh source→landing→transform parity, count và checksum vẫn chưa đủ? Hãy đề xuất ít nhất một nhóm rule còn thiếu.


### Đáp án và hướng dẫn

1. **Không.** Output 900 so ledger 90 chỉ chứng minh **end-to-end mismatch**. Cần source outbox, immutable landing và transform input/output cùng ID/version để biết first bad boundary.
2. **SOURCE**, vì customer_id đã NULL trong authoritative source outbox. Landing/output không làm đổi nó, nên không có bằng chứng transform xóa field. Cơ chế sâu trước outbox vẫn cần điều tra.
3. Kiểm **event_type, business state, dấu amount theo contract, rule version**. Nếu REFUND cho phép âm thì rule dương không áp dụng; không tự quy lỗi dữ liệu chỉ từ dấu âm.
4. **11 distinct received IDs**, **1 missing expected ID=E07**, **1 extra delivery attempt=E08 lần thứ hai**. COUNT attempts vẫn 12.
5. Extra-attempt rate **1/12≈8,33%**; duplicated-key rate **1/11≈9,09%**. Một cái chia trên **delivery attempts**, một cái chia trên **distinct logical IDs**.
6. **Không.** Cần **business-effect ledger/idempotency inbox** theo stable key, count effects, transaction/ACK trace và payload equality. Hai deliveries có thể chỉ tạo một effect.
7. **Không kết luận missing confirmed**. Dùng **UNKNOWN_AWAITING_DELIVERY** hoặc PENDING theo cutoff/source maturity, kiểm watermark và partition.
8. Có thể xác nhận **source outbox present vs landing absent after cutoff**, nhưng không đủ biết điểm mất cụ thể. **Không được khẳng định broker làm mất** nếu chưa kiểm producer send/ACK/offset, connector và consumer.
9. First bad ở **SOURCE→LANDING**, thuộc TRANSPORT/INGEST boundary. +810 không tự chứng minh parser sai scale; cần raw sent bytes, serializer/connector config và replay.
10. **TRANSFORM**, theo contract identity USD→USD. Nếu output là amount_cents được phê duyệt, 100→10000 có thể hợp lệ; phải kiểm **unit và contract version**.
11. Tổng tiền không đổi vì customer_id là dimension, không phải measure. Cần **NULL-safe field comparison, referential check, JOIN key/cardinality và lineage**.
12. **700.00 USD**, chỉ là diagnostic sum vì E04 amount=-40 vi phạm contract. Không trình bày như doanh thu đã kiểm toán.
13. **700−70+80+810=1520.00 USD**, tính trên **12 delivery attempts**, gồm một retry E08; không phải logical events hay doanh thu.
14. **1520−80=1440.00 USD** trên 11 accepted logical IDs sau dedupe.
15. **1440+(10000−100)=11340.00 USD**, tăng **9900.00** do E10; E11 mapping không ảnh hưởng tổng.
16. **340.00 USD**. Không công bố như doanh thu 12 IDs vì còn 6 IDs failed, cần full-coverage gate.
17. Có **7 anomaly cases** nhưng **6 failed event IDs**, do E08 extra delivery attempt được dedupe đúng nên **E08 vẫn clean candidate**. Không trộn case count và failed-ID count.
18. **Không changed** khi cả hai đều NULL. Dùng **IS DISTINCT FROM** ở SQL hoặc **Objects.equals** trong Java để phát hiện khi một phía NULL còn phía kia C99.
19. Sau khi source E03 sửa thành C03 còn landing NULL, sai lệch đầu tiên chuyển sang **TRANSPORT/INGEST**, vì output vẫn lấy bản cũ. Cần **replay/correct landing rồi recompute transform** với lineage, không chỉ sửa source.
20. **FAIL_TRANSFORM**: source=90, landing=90, output=900. Phải **reprocess downstream** từ landing đã sửa; mutation này cho thấy fix một tầng chưa đủ.
21. **Không.** Đây là **same-ID conflicting payload**, phải giữ hai raw attempts, quarantine, xác minh producer/event version/correction semantics và kiểm effect ledger; không xóa chứng cứ.
22. **Không đủ bằng chứng quy stage**. Ghi **UNKNOWN_STAGE/INSUFFICIENT_BOUNDARY_EVIDENCE**, nêu end-to-end mismatch và yêu cầu source/landing snapshots.
23. Cần **code diff, config/feature flag, transform version, execution trace, source/landing immutable snapshots, deterministic replay và unit contract**. Confirmed stage không tự là confirmed scale mechanism.
24. **Chưa.** Byte checksum khác có thể chỉ do re-serialization. Kiểm **canonical payload digest/semantic field parity** theo schema version; giữ byte-level evidence riêng.
25. **Primary first bad SOURCE**, nhưng phải lưu **SOURCE_REQUIRED_CUSTOMER_MISSING, SOURCE_AMOUNT_NOT_POSITIVE, TRANSPORT_AMOUNT_CHANGED, TRANSFORM_AMOUNT_CHANGED, TRANSFORM_CUSTOMER_CHANGED** và related evidence. Không che các stage sau.
26. INNER JOIN chỉ nhìn accepted IDs và không bao giờ thấy E07 không tới. Bắt đầu từ **expected ID manifest độc lập**, LEFT JOIN source, landing, output; anti-join kiểm missing ở từng boundary.
27. **Không gửi thẳng** vào projection có nguy cơ double effect. Dùng **durable idempotency record dài hạn** hoặc rebuild projection cô lập từ snapshot/epoch đúng, reconcile rồi atomic swap.
28. Source failure **2/12=16,67%**; landing coverage **11/12=91,67%**; transport mismatch **1/11=9,09%**; transform mismatch **2/11=18,18%**; clean event **6/12=50%**. Các mẫu số lần lượt là source IDs, expected IDs, paired source/landing IDs, paired landing/output IDs và expected IDs.
29. **Corrective:** sửa/backfill dữ liệu E10 đã sai có audit. **Preventive:** sửa mapper/unit contract, test boundary 100→100 và alert before/after mismatches. Đóng incident sau khi **replay có chứng cứ và gate đạt**.
30. Cần **expected manifest 100.000 IDs, source-outbox evidence, attempt/offset logs, accepted dedupe ledger, transform input/output lineage**, tách 200 missing, 500 extra attempts, 50 corruption cases và 300 mapping errors. Định nghĩa rates theo đúng grain; có owner/source cutoff, severity, quarantine, replay và product gate. **Confirmed mechanism** chỉ khi trace/code/config/counterfactual chứng minh, không chỉ từ tỷ lệ tăng.
31. Dashboard chỉ tính trên **11 rows đã nhận**, bỏ **1 ID expected E07**. Cần metric **expected ID coverage=11/12**, missing ID set và manifest/cutoff gate.
32. **Không.** Source-to-landing vẫn có sai lệch 90→900; transform sau đó tự đưa về 90 có thể là **một phép chỉnh không hợp lệ hoặc ngẫu nhiên**. Phải giữ cả stage flags; start=end không chứng minh các bước trung gian sạch.
33. Xóa attempts làm mất bằng chứng **retry timing, same-ID conflict, broker offsets, duplicate rate, crash/replay timeline**. Nên giữ immutable raw/audit theo retention đủ đáp ứng replay và pháp lý, có compression/archival, access control và dedupe riêng cho published data.
34. Trước cutoff và nguồn chưa FINAL → **PENDING/UNKNOWN_AWAITING_DELIVERY**, không kết luận mất. Sau 60 phút với source FINAL, cần xác minh **source emitted, expected manifest, partition/consumer offset, landing snapshot và allowed lateness** rồi mới confirmed missing boundary.
35. Parity/ID count/checksum chứng minh dữ liệu **không thay đổi trên một ranh giới**, không chứng minh truth/business rules. Cần **required fields, schema/domain/range, ledger accuracy, cross-source consistency, business uniqueness/idempotency, event-time freshness/SLA** và kiểm source/manifest/monitor execution coverage.

## 14. Checklist điều tra và khắc phục lỗi dữ liệu theo tầng

- [ ] Đã xác định **symptom, affected scope, consumer impact và severity** mà không quy lỗi cảm tính.
- [ ] Có **logical event grain**, delivery-attempt grain, transform-output grain và business-effect grain.
- [ ] Stable event key có **source_system/tenant namespace** khi cần.
- [ ] Có **expected event ID manifest độc lập** và xác minh nguồn FINAL.
- [ ] Có **event time, send time, receive time, cutoff, watermark và allowed lateness**.
- [ ] Có **raw authoritative source snapshot** trước serializer/ingest normalization.
- [ ] Có **transport attempt log** với broker offset, retry count, ACK và payload trace.
- [ ] Có **immutable landing** và accepted first-arrival snapshot riêng.
- [ ] Có **transform version, code commit, config hash và row-level lineage**.
- [ ] Có **published effect ledger/idempotency key** để kiểm retry có nhân nghiệp vụ không.
- [ ] So **ID set**, không chỉ COUNT(*) giữa hai stages.
- [ ] So **multiplicity** theo logical key để phát hiện extra attempts.
- [ ] Phân biệt **delivery duplicate** với **business duplicate effect**.
- [ ] Kiểm **same-ID payload conflict**, không giả định mọi retry giống nhau.
- [ ] Dùng **NULL-safe field comparison** hoặc canonical digest có version.
- [ ] Không nhầm **byte checksum mismatch** với business payload corruption khi representation thay đổi hợp lệ.
- [ ] Kiểm **source domain/required fields** trước khi đổ lỗi cho downstream.
- [ ] Kiểm source→landing và landing→transform **tách riêng**.
- [ ] Không quy transform làm sai một field đã sai tại accepted input.
- [ ] Không gắn thiếu output ở transform cho event **chưa bao giờ tới landing**.
- [ ] Ghi **first bad boundary và all-stage flags**, không chỉ primary reason.
- [ ] Có mức **CONFIRMED_STAGE, SUSPECTED_STAGE, UNKNOWN_STAGE** theo bằng chứng.
- [ ] Tách **confirmed stage** khỏi **confirmed mechanism/root owner**.
- [ ] Nếu nguồn/reference chưa FINAL, giữ **UNKNOWN**, không bịa một nguyên nhân.
- [ ] Kiểm data quality theo **completeness, validity, accuracy, consistency, uniqueness, timeliness**.
- [ ] Không dùng tổng amount để thay kiểm customer_id/reference và row-level identity.
- [ ] Phân biệt **diagnostic sums** với business revenue được phát hành.
- [ ] Metric nêu rõ **tử số/mẫu số, stage, grain, rule version và source scope**.
- [ ] Không cộng trực tiếp **stage case counts** thành số distinct failed events nếu có chồng lặp.
- [ ] Lưu **source defects, transport anomalies và transform defects** ở bảng incident có bằng chứng riêng.
- [ ] Có **owner, severity, SLA, hypotheses, unknowns và root-cause timeline**.
- [ ] Có **quarantine, raw pointer, retention, access controls và audit immutable**.
- [ ] Không dùng **ABS/COALESCE/default** để che dữ liệu nguồn sai trước khi profiling.
- [ ] Retry/replay có **durable idempotency, ordering, correction version** và test sau TTL.
- [ ] Sửa ở **đúng stage** và recompute những stage phía sau.
- [ ] Có **before/after regression oracle** theo từng ID, không chỉ tổng counts.
- [ ] Có mutation tests để chứng minh **first bad stage có thể chuyển khi một tầng được sửa**.
- [ ] Đã kiểm cả **source manifest completeness, transport payload integrity, transform parity và business accuracy**.
- [ ] Có **reconciliation gate** không publish batch khi còn FAIL/UNKNOWN trọng yếu.
- [ ] Correction/backfill tạo **revision có lineage**, không overwrite lịch sử incident.
- [ ] Có **atomic publish/swap, consumer impact reconciliation và sign-off** trước khi release.
- [ ] Không phát hành **clean candidates** như full final product khi còn expected IDs bị chặn.
- [ ] Xác minh incident chỉ đóng khi **cả mechanism được khắc phục và dữ liệu đã được tái kiểm**.

**Kết luận:** Để **phân biệt lỗi nguồn, lỗi truyền nhận và lỗi biến đổi**, cần xây **chuỗi bằng chứng có thể kiểm toán** từ source manifest/outbox qua từng delivery attempt, accepted landing, transform output đến business effect. Một số lượng hàng bằng nhau không loại trừ mất/lặp; một tổng amount đúng không đảm bảo customer mapping đúng; một event được giao lại không có nghĩa nó đã nhân nghiệp vụ; và output sai không tự chứng minh transform gây lỗi. Khi dùng **ID-set, null-safe field comparison, source/transform contracts, cutoff và P/F/UNKNOWN**, kết hợp SQL/Java, stage-wise monitoring và replay idempotent, nhóm **DATA_QUALITY** có thể phân tầng nguyên nhân có căn cứ, khắc phục đúng nơi, tránh tái phát và chỉ phát hành dữ liệu đã được kiểm chứng.
