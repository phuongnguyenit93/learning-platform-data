# Kiểm thử phép biến đổi qua quan hệ đầu vào và đầu ra

**Chương:** Kiểm thử chất lượng  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một pipeline nhận 8 bản ghi vật lý từ nguồn thanh toán, loại một bản ghi gửi lại, chọn revision mới nhất, chuyển hai bản ghi lỗi sang khu vực cách ly và ghi bốn sự kiện hợp lệ vào bảng phục vụ. Tất cả lệnh SQL chạy thành công, bảng đầu ra có dữ liệu và không còn giá trị `NULL` trong trường bắt buộc. **Nhưng như vậy chưa chứng minh phép biến đổi đúng.** Một phép `JOIN` có thể nhân đôi khoản thanh toán; một `DISTINCT` có thể xóa mất sự kiện hợp lệ; một bộ chuẩn hóa có thể thay đổi số tiền; hoặc record lỗi có thể biến mất mà không có quarantine evidence.

Muốn kiểm thử chất lượng phép biến đổi, ta phải xác định **quan hệ đúng giữa đầu vào, các bước biến đổi và đầu ra**. Có những quan hệ xác định kết quả chính xác; cũng có những quan hệ chỉ phát biểu những tính chất bắt buộc luôn đúng, dù không biết trước toàn bộ kết quả.

Ví dụ: nếu đảo thứ tự các dòng đầu vào nhưng giữ nguyên event IDs, revisions, source snapshots và policy, tập sự kiện nghiệp vụ ở đầu ra **phải không đổi** đối với phép xử lý có ngữ nghĩa không phụ thuộc thứ tự. Nếu thêm một bản sao chính xác của một receipt, kết quả nghiệp vụ **không được tăng thêm một payment**. Nếu chia input thành hai partitions và xử lý riêng rồi hợp nhất bằng cùng quy tắc xác định, kết quả phải tương đương với xử lý toàn bộ tập — **chỉ khi** phép biến đổi thực sự hỗ trợ tính chất phân hoạch ấy.

Bài học trình bày cách thiết kế, thực thi và đọc kết quả kiểm thử cho các phép biến đổi **lọc, ánh xạ, chuẩn hóa, join, aggregate, deduplicate, chọn bản ghi mới nhất và phân loại dữ liệu lỗi**. Nội dung kết nối sáu chiều của `DATA_QUALITY`: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, đồng thời đưa ra ví dụ **PostgreSQL và Java 17+**, bằng chứng đối soát, xử lý vi phạm và giám sát pipeline.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu quan hệ đầu vào–đầu ra ở đúng **grain, business key, snapshot, tenant/source và thời điểm**.
2. Phân biệt **test oracle chính xác**, **property/invariant test**, **metamorphic test**, **reconciliation** và **differential test**.
3. Thiết kế các bất biến về **tập khóa, đa tập/bag, đếm dòng, tổng tiền, đơn vị tiền tệ, tỷ lệ lỗi, trạng thái quyết định và tính lũy đẳng**.
4. Không nhầm **số receipt**, **số event version**, **số business event**, **số operation** và **số hàng trong bảng đã join**.
5. Định nghĩa các phép biến hình đầu vào như **đảo thứ tự, thêm bản sao gửi lại, tách lô, thay đổi biểu diễn tương đương** và dự đoán quan hệ cần có ở output.
6. Viết SQL kiểm tra **missing/extra keys, duplicate outputs, per-key mismatches, aggregate control totals và quarantine coverage**.
7. Viết Java 17+ kiểm thử các quan hệ với fixtures, đặc biệt khi transformation là một hàm thuần hoặc chạy trên snapshot bất biến.
8. Xác định các trường hợp **không được** giả định bất biến (top-N, first-write-wins, time windows, approximate aggregations, nondeterministic UDF, external side effects).
9. Thiết kế xử lý `PASS/FAIL/UNKNOWN/CHECK_ERROR`, evidence và release gate khi input snapshot hoặc expected set không đầy đủ.
10. Đưa kiểm thử vào CI, batch reconciliation, stream monitoring và quy trình rollback/backfill có khả năng kiểm toán.

## 1. Quan hệ đầu vào–đầu ra là gì?

### 1.1. Không chỉ hỏi “output có đúng schema không?”

Gọi:

- \(I\): **input snapshot** gồm các bản ghi nguồn ở một scope đã chốt.
- \(T\): phép biến đổi hoặc pipeline có **phiên bản**, cùng cấu hình, rules và reference data xác định.
- \(O=T(I)\): tập kết quả quan sát được sau phép biến đổi.
- \(Q\): tập bản ghi bị loại/cách ly có lý do và bằng chứng.
- \(C\): ngữ cảnh quan hệ: tenant, source, business period, grain, watermark, valid time, policy, permissions.

Một bài test có thể phát biểu:

\[
R(I,O,Q,C)=\mathrm{TRUE}.
\]

Quan hệ \(R\) không nhất thiết là “có đúng 1.000 dòng đầu ra”. Nó có thể là:

> Với mọi logical payment ID đủ điều kiện của input snapshot, output có **đúng một** dòng với cùng định danh, đúng revision được chọn, đúng amount/currency; những IDs không đủ điều kiện xuất hiện trong quarantine với reason code chính xác; không còn IDs ngoài phạm vi.

Trong cách phát biểu này, **output chính và quarantine đều là đầu ra của phép biến đổi**. Chỉ so `COUNT(*)` ở bảng chính bỏ sót việc record lỗi bị **xóa mất** hoặc bị đưa nhầm vào output.

### 1.2. Một quan hệ có thể là một bất biến hoặc một phép biến hình

**Bất biến đầu vào–đầu ra (*transformation invariant*):**

\[
\forall e\in E_{\mathrm{eligible}}:
\quad \operatorname{count}_{O}(\operatorname{key}(e))=1.
\]

**Quan hệ biến hình (*metamorphic relation*):** tạo đầu vào mới \(M_I(I)\), và so kết quả với đầu ra cũ theo quan hệ \(M_O\):

\[
T(M_I(I)) \sim M_O(T(I)).
\]

Ví dụ thêm một receipt duplicate chính xác:

\[
T(I\uplus\{\text{exact retry of }e\})_{\mathrm{business}}
\equiv T(I)_{\mathrm{business}},
\]

trong đó \(\uplus\) là **hợp đa tập**, không phải phép hợp set; thêm receipt tăng số lần xuất hiện vật lý, nhưng projection nghiệp vụ không đổi.

**Quan trọng:** các quan hệ này chỉ đúng khi preconditions thỏa mãn. Nếu yêu cầu `first-arrival-wins` và business contract thật sự coi thứ tự arrival có ý nghĩa, đảo thứ tự input **không** phải một biến hình phải giữ nguyên output. Nếu thêm event correction revision mới, đó **không phải exact retry**, kết quả hợp lệ có thể thay đổi.

### 1.3. Phân biệt quan hệ mạnh và yếu

| Quan hệ | Mức chứng minh | Ví dụ |
| --- | --- | --- |
| **Exact output equality** | So từng field/row theo grain đã định nghĩa. | Source và curated có cùng amount/currency trên từng payment ID. |
| **Keyset equality** | Chứng minh cùng tập logical IDs, chưa đảm bảo values. | Không có missing/extra event IDs. |
| **Multiset equality** | Giữ cả **số lần xuất hiện** cho mỗi item. | Không vô tình làm mất duplicate có ý nghĩa. |
| **Count conservation** | So tổng số dòng/khóa, yếu hơn keyset. | Expected=observed=1.000. |
| **Aggregate conservation** | So tổng theo currency/tenant/day. | Tổng VND sau transform bằng tổng source VND. |
| **Order/partition invariance** | Một input được trình bày khác nhưng semantics giữ nguyên. | Shuffle receipts không đổi golden output. |
| **Idempotence** | Áp một phép chuẩn hóa hoặc replay nhiều lần cho cùng kết quả. | `normalize(normalize(x))=normalize(x)`. |
| **Monotonicity** | Một số đầu ra chỉ tăng khi input tăng theo contract. | Append-only distinct-key set, không áp với CDC retract. |
| **Bounded/differential tolerance** | Output sai khác trong ngưỡng được chấp thuận. | Tính gần đúng, floating-point/approximate algorithms. |

Một test `COUNT(input)=COUNT(output)` **không áp phổ quát**. `FILTER` có thể giảm số dòng đúng; `UNNEST` có thể tăng đúng; `GROUP BY` có thể giảm đúng; `JOIN` có thể nhân dòng đúng theo loại quan hệ. Cần phát biểu một **đẳng thức/quan hệ kỳ vọng cho chính phép biến đổi đó**.

## 2. Xác định phạm vi so sánh trước khi viết assertions

### 2.1. Grain và định danh nghiệp vụ

| Tầng | Ví dụ | Có thể bị hiểu sai thành |
| --- | --- | --- |
| **Physical receipt** | Broker `topic/partition/offset` hoặc file row ID. | Một business event; retries tạo thêm receipts. |
| **Source event version** | `(tenant,source,event_id,revision)`. | Một event current; có nhiều revisions. |
| **Current logical event** | `(tenant,source,event_id)` với revision được chọn. | Một operation tài chính; nhiều events có thể chung operation. |
| **Business operation** | `(tenant,operation_type,operation_id)`. | Một receipt hoặc một source event ID. |
| **Curated row** | Một dòng theo destination contract. | Số bản ghi source cần bằng tuyệt đối. |
| **Quarantine case** | Event version/scope/policy có evidence. | Số lần retry/checker failure. |

Trong phép dedup receipts, `8 receipts → 6 current logical events` có thể đúng. Trong một `JOIN` order–items, `1 order → 5 line rows` có thể đúng. Điều cần kiểm không phải “8=6” hoặc “1=5”, mà là **đúng business mapping**.

### 2.2. Chốt các version ảnh hưởng kết quả

Một lần test nên ghi:

~~~text
test_case_id
tenant_id / source_system / business_date
input_snapshot_id / source_manifest_id
transformation_code_version / config_version
rule_policy_version / schema_version
reference_snapshot_id / canonicalization_version
event_time_window / processing_as_of / watermark
expected_grain / observed_grain / identity_namespace
test_oracle_version / expected_mapping_version
dataset_fingerprint / test_run_id / evidence_ref
~~~

Nếu input snapshot thay đổi trong lúc test hoặc reference table đã được cập nhật giữa hai query, một mismatch có thể chỉ do so **hai thời điểm khác nhau**, không phải bug transformation.

### 2.3. Set, bag và thứ tự

SQL mặc định hoạt động trên **đa tập (*bag*)**, không phải set:

~~~text
Input:  A, A, B
Output: A, B
~~~

Ba phương pháp so khác nhau:

- **COUNT equality:** 3 ≠ 2 → phát hiện giảm dòng, nhưng không biết lý do.
- **Set equality:** {A,B} = {A,B} → PASS, **không nhận ra** multiplicity A giảm.
- **Bag equality:** A có số lần 2 vs 1 → FAIL.

Với dedupe receipts, bag giảm có thể **đúng**. Với event history cần giữ hai hành động độc lập có payload giống, việc gộp A thành một là **sai**. Test phải viết rõ có **cho phép co multiplicity** hay không.

Thứ tự hàng SQL **không có bảo đảm** nếu không có `ORDER BY`. Đừng snapshot-test cả thứ tự rows của `SELECT` không sort và gọi đó là transformation violation. Ngược lại, hệ thống thực sự yêu cầu event order theo source sequence phải có **ordering contract** và test riêng.

## 3. Dữ liệu ví dụ xuyên suốt: payment events và replay

Xét một kỳ thanh toán có 8 receipts từ source `PAYMENT_GATEWAY_A`, tenant `A`. Có một exact retry, một event correction revision mới và hai event không đủ điều kiện để dùng.

| Receipt | Event ID | Revision | Operation | Amount (minor units) | Currency | Ý nghĩa |
| --- | --- | ---: | --- | ---: | --- | --- |
| r1 | E100 | 1 | CAPTURE / OP100 | 10.000 | VND | Hợp lệ. |
| r2 | E100 | 1 | CAPTURE / OP100 | 10.000 | VND | **Exact retry** của r1. |
| r3 | E101 | 1 | REFUND / OP101 | −2.000 | VND | Hợp lệ; amount là số **đã ký**. |
| r4 | E102 | 1 | CAPTURE / OP102 | 5.000 | VND | Hợp lệ. |
| r5 | E103 | 1 | CAPTURE / OP103 | 0 | VND | **Không hợp lệ** theo contract capture > 0. |
| r6 | E104 | 1 | CAPTURE / OP104 | 7.000 | USD | Revision cũ. |
| r7 | E104 | 2 | CAPTURE / OP104 | 7.200 | USD | **Correction revision 2** được nguồn xác nhận. |
| r8 | E105 | 1 | CAPTURE / OP105 | 3.000 | NULL | Currency thiếu, cần cách ly. |

**Giả định contract minh họa:**

- Input và output đều gắn `tenant= A`, `source=PAYMENT_GATEWAY_A`, cùng business date và source snapshot đã chốt.
- Một logical event hiện hành có key `(tenant,source,event_id)`; source revision là **số thứ tự có thẩm quyền và tăng đơn điệu**. Không mặc định `MAX(ingested_at)` là revision đúng.
- Exact retry có **cùng key, revision và canonical payload fingerprint**; phải không nhân business effect.
- Source revision 2 của E104 **thay thế current representation** của revision 1 nhưng cả hai vẫn ở history.
- CAPTURE phải có amount > 0; REFUND dùng signed negative amount; currency phải thuộc tập đã phê duyệt.
- Mọi event current hoặc được **accepted** hoặc có quyết định `QUARANTINE/REJECT` với evidence; không tự drop.
- Đầu ra phục vụ là **current accepted events**, không phải tất cả source receipts.

### 3.1. Kết quả chính xác kỳ vọng

| Logical event | Status | Current revision | Amount minor | Currency |
| --- | --- | ---: | ---: | --- |
| E100 | ACCEPT | 1 | 10.000 | VND |
| E101 | ACCEPT | 1 | −2.000 | VND |
| E102 | ACCEPT | 1 | 5.000 | VND |
| E103 | QUARANTINE | 1 | 0 | VND |
| E104 | ACCEPT | 2 | 7.200 | USD |
| E105 | QUARANTINE | 1 | 3.000 | NULL |

Như vậy:

<escape>-</escape> `physical_receipts = 8`; `distinct_current_events = 6`; `accepted_events = 4`; `quarantined_events = 2`.

<escape>-</escape> Tổng của **accepted VND** là `10.000 − 2.000 + 5.000 = 13.000 minor units`.

<escape>-</escape> Tổng của **accepted USD** là `7.200 minor units`.

<escape>-</escape> Không cộng VND và USD thành một tổng tiền duy nhất; nếu xuất báo cáo đa tiền tệ phải đổi qua FX rates và snapshot/version được duyệt.

<escape>-</escape> E104 revision 1 không được tính cùng revision 2 trong current totals; r2 không tăng số payment.

**Chỉ so tổng tiền vẫn yếu:** có thể làm sai một payment +100 và payment khác −100 mà total không đổi. Phải so **per-key amount/currency**, keyset và uniqueness.

### 3.2. Kết quả sau khi replay

Nếu gửi lại r1 và r3 **không đổi payload/revision**, tăng thêm hai physical receipts nhưng current accepted output **vẫn bốn records**, tổng VND vẫn 13.000, USD vẫn 7.200. Có thể tăng retry counters; không được tăng accepted logical event count hoặc financial side effects.

Nếu nguồn gửi E104 revision 3 với amount 7.500 USD, đây là **correction**, **không phải exact retry**; current output kỳ vọng đổi thành 7.500 USD sau khi kiểm policy và source authority. Metamorphic relation “append duplicate không đổi output” **không áp dụng** cho một revision mới.

## 4. Từ input–output mapping đến bộ kiểm thử có oracle

### 4.1. Exact oracle và independent evidence

Với fixture nhỏ ở trên, ta biết trước kết quả chính xác của từng event và có thể so từng field. Đây là **example-based test**:

~~~text
Input snapshot S1
  -> transformation code T/v1
  -> output accepted table O1
  -> quarantine table Q1

Fixture expected O*:
  E100, E101, E102, E104 (rev2)

Fixture expected Q*:
  E103 INVALID_CAPTURE_AMOUNT
  E105 MISSING_CURRENCY
~~~

Oracle phải được xây dựng **độc lập** với implementation đang kiểm. Nếu chạy **cùng một hàm bị lỗi** để tạo cả expected và actual, mọi test có thể PASS dù logic sai. Các nguồn expected có thể gồm business rule specification được duyệt, authoritative ledger, manually curated golden fixture, hoặc một implementation tham chiếu độc lập có được đối soát.

### 4.2. Property tests khi không thể liệt kê mọi đầu ra

Một pipeline xử lý hàng triệu bản ghi khó có golden output từng dòng. Ta có thể vẫn kiểm:

- Không có output key ngoài input eligible set.
- Mỗi eligible current event ID xuất hiện đúng một lần.
- Một source revision thấp không overwrite revision cao nếu contract revision đơn điệu.
- Với tiền tệ không bị chuyển đổi, amount minor **bảo toàn trên từng accepted key**.
- Các event invalid có evidence với đúng reason class.
- Kết quả không thay đổi khi input được **shuffle** nếu contract không phụ thuộc arrival order.
- Kết quả không thay đổi khi thêm exact retry.
- Data product chỉ publish nếu mandatory checks hoàn tất.

**Các property này không phải phép thử hoàn chỉnh cho mọi lỗi.** Một phép biến đổi bỏ tất cả events rồi tạo lại đúng số IDs nhưng giá trị sai có thể vượt count/keyset tests nếu không có per-key checks.

### 4.3. Quan hệ biến hình khi oracle khó xây dựng

Metamorphic testing tạo một input mới từ input đã có, biết trước **quan hệ** giữa hai kết quả mà không cần biết toàn bộ đáp án:

~~~text
I0 -> T -> O0
 |
 +--> M(I0) -> T -> O1
                  |
                  +--> so R(O0,O1)
~~~

Ví dụ thêm **exact retry r1** vào input I0:

- Expected output business projection: **bằng O0**, sau chuẩn hóa thứ tự.
- Expected transport/receipt ledger: **tăng 1 physical receipt** nếu retry tạo một receipt ID mới.
- Expected audit: có thể thêm retry attempt; không tăng logical invalid/accepted events.

Đây là quan hệ **theo từng output view**, không phải `mọi bảng đều bitwise giống nhau`.

## 5. Các quan hệ cơ bản cho biến đổi dữ liệu

### 5.1. Đủ khóa (keyset coverage) và không sinh khóa ngoài ý muốn

Với input eligible current keys \(E\) và output keys \(O\):

\[
\operatorname{Missing}=E\setminus O,
\qquad
\operatorname{Extra}=O\setminus E.
\]

Đối với phép 1:1 kỳ vọng:

\[
E=O
\iff |E\setminus O|=0 \land |O\setminus E|=0,
\]

**kèm điều kiện output unique theo key**. Phép so set không phát hiện duplicate rows; phải kiểm `COUNT(*)` và `COUNT(DISTINCT business_key)` hoặc unique constraint riêng.

Nếu output có `E100, E101, E102, X999` và expected là `E100, E101, E102, E104`, cả hai có **4 keys** nhưng:

~~~text
missing = {E104}
extra   = {X999}
matched = {E100,E101,E102}
keyset_coverage = 3/4 = 75%
~~~

Count equality **không chứng minh keyset equality**.

### 5.2. Quan hệ multiplicity khi 1:N hoặc N:1

Phép expand một order thành lines:

\[
\sum_{o\in I}\operatorname{lineCount}(o)
= \#\operatorname{validOutputLineRows}
\]

**nếu** mọi line hợp lệ đều xuất một row, không có dedupe/quarantine line và không có row ngoài tập. Nếu có invalid lines bị cách ly:

\[
\sum_{o\in I}\operatorname{lineCount}(o)
=\#\mathrm{acceptedLines}+\#\mathrm{quarantinedLines}
\]

trong cùng grain và khi các tập accepted/quarantined **không chồng lấn**, full source snapshot đủ và không bỏ sót; với lines duplicate/truncated cần thêm kiểm IDs.

Phép aggregate events theo ngày:

\[
\operatorname{SUM}_{o\in O}\mathrm{dailyAmount}(o)
=\operatorname{SUM}_{e\in I_{\mathrm{eligible}}}\mathrm{amount}(e).
\]

Quan hệ trên phải **chia theo tenant, currency và business period**, đồng thời nêu rõ decimals, rounding, refunds, source revisions và conversion. Nếu output aggregate có nhiều ngày/currency, cần expected groups đầy đủ, không chỉ so một tổng toàn bảng.

### 5.3. Per-key value conservation

Đối với phép biến đổi chỉ chuẩn hóa field name, không tính lại amount:

\[
\forall k\in E:
\quad \mathrm{out.amountMinor}(k)
=\mathrm{currentSource.amountMinor}(k).
\]

Kèm:

\[
\mathrm{out.currency}(k)
=\mathrm{source.currency}(k).
\]

Tổng tiền đúng **không thay thế** hai quan hệ này. Ví dụ:

~~~text
source: E100=10000 VND, E102=5000 VND
output: E100= 9900 VND, E102=5100 VND
sum source=15000, sum output=15000
per-key accuracy FAIL ở cả hai IDs
~~~

### 5.4. Quy tắc lọc: output chính phải bằng tập hợp dự đoán

Một filter hợp lệ theo `status='PAID'` phải có:

\[
O = \{x\in I\mid \operatorname{paid}(x)\},
\]

trong **bag semantics** nếu mỗi input item là một occurrence có ý nghĩa. Khi có duplicates cần xét đúng grain.

**Cần test cả hai hướng:**

- **Completeness:** không thiếu bản ghi phải được giữ.
- **Validity:** không có bản ghi phải loại bị giữ lại.

Test chỉ assert `∀o∈O: status=PAID` có thể PASS khi output rỗng. Test chỉ assert `COUNT(O)≤COUNT(I)` cũng không ngăn filter bỏ tất cả.

### 5.5. Quan hệ với phép join

Ví dụ join `orders` với bảng `customers` theo `(tenant,customer_id)` kỳ vọng **many-to-one**.

Nếu mọi order có customer bắt buộc hiện hữu đúng snapshot, nên có:

\[
\#\mathrm{joinedOrders}=\#\mathrm{orders}
\]

và mỗi order key không xuất hiện hơn một lần, **khi customer dimension thực sự unique** trên join key/as-of. Nếu customer có hai versions và join thiếu điều kiện valid time, một order có thể thành hai rows. Nếu join là inner join mà parent thiếu, order bị mất.

Với optional customer, `LEFT JOIN` có thể giữ order khi parent không có, nhưng **không chứng minh relationship hợp lệ**; thêm `orphan_count` hoặc `unmatched_customer_count` và policy.

### 5.6. Mất dữ liệu hợp lệ và dữ liệu lỗi phải được phân loại riêng

Khi phép biến đổi có accepted/quarantine/reject:

\[
E_{\mathrm{current}}
= A \,\dot\cup\, Q \,\dot\cup\, J,
\]

trong đó \(\dot\cup\) là **hợp rời nhau**, nếu policy quy định đúng một quyết định terminal cho từng logical event và snapshot đã đóng. Nếu có `PENDING/CHECK_ERROR`, phải thêm \(H\) (hold) và **không gọi tất cả đã terminal**:

\[
E_{\mathrm{observed}}
= A\dot\cup Q\dot\cup J\dot\cup H
\]

với ràng buộc `decision coverage`; nếu một event có nhiều findings nhưng **một quyết định cuối**, không được tính cùng event vào nhiều tập chỉ vì có nhiều rule FAIL.

## 6. Bảng quan hệ biến hình (metamorphic relations) cho data pipeline

| Biến hình đầu vào \(M_I\) | Quan hệ đầu ra cần kiểm | Điều kiện để hợp lệ |
| --- | --- | --- |
| **Permutation**: đảo thứ tự receipts. | Business projection bằng nhau **theo set/keys**, không theo row order. | Transformation không dựa arrival order, sort/tie-break xác định. |
| **Exact retry insertion**: thêm bản sao cùng event ID/revision/fingerprint. | Curated logical events, amounts, side effects không đổi. | Broker retry không có ý nghĩa nghiệp vụ mới. |
| **Partition split**: chia I thành I1, I2. | Kết quả merge bằng T(I). | Phép xử lý partition-safe, giữ state/key/revision global hoặc merge đúng. |
| **Partition recombination**: đổi batch chunk boundaries. | Output snapshot logic tương đương. | Không có rule “per chunk” ảnh hưởng business; window ổn định. |
| **Normalization idempotence**: áp normalize hai lần. | `N(N(x))=N(x)`. | Canonicalizer deterministic, không thay đổi data mỗi lần. |
| **Equivalent representation**: whitespace/field order khác trong JSON. | Canonical business content không đổi. | Parser/schema semantics chấp nhận; duplicate keys không có. |
| **Null substitution**: thay missing bằng null. | **Không** mặc định bất biến. | Chỉ khi policy nói rõ hai trạng thái tương đương. |
| **Append unrelated valid event** ở source khác. | Projection tenant/source không liên quan giữ nguyên. | Không có global capacity/top-N/rate-limit gây ảnh hưởng. |
| **Append valid event trong cùng group**. | Aggregate count tăng 1 và sum tăng đúng amount. | Append-only, không window revision/retraction. |
| **Append correction revision**. | Current row được thay theo revision policy; history tăng. | Source revision authority xác thực, không conflict. |
| **Exact same batch rerun**. | Không thêm logical rows/side effects. | Idempotent sinks và stable business keys. |
| **Reference table reordering**. | Join results không đổi. | Reference identity/as-of unchanged; no `LIMIT 1` không ORDER. |
| **Change of currency denomination** với conversion hợp lệ. | Giá trị quy đổi tương đương trong tolerance. | FX rate snapshot/rounding/currency đã quy định. |
| **Add invalid record**. | Accepted output cũ giữ nguyên; quarantine tăng đúng một logical case. | Không vượt resource caps, no global quarantine gate side effects. |
| **Remove invalid record**. | Quarantine giảm tương ứng; accepted không đổi. | Quarantine policy độc lập và no aggregate threshold side effect. |
| **Shuffle streaming events**. | **Không luôn bất biến**. | Event-time/watermark, tie/revision semantics phải kiểm. |
| **Change row timestamps**. | **Không luôn bất biến**. | Timestamp thường quyết định window, SLA hoặc revision. |
| **Scale all numeric values**. | **Không luôn tuyến tính**. | Caps, currency rounding, thresholds và integer overflow có thể phá. |
| **Duplicate only one dimension row**. | **Không kỳ vọng output giữ nguyên** nếu join không unique. | Đây là *negative test* phải bắt fanout, không hợp pháp hóa duplicate. |

**Thiết kế test tốt luôn có precondition**: điều gì **cố tình thay đổi** và điều gì **bắt buộc giữ nguyên**. Không áp `shuffle invariance` lên pipeline có nghiệp vụ “event đến trước thắng” mà không xét lại contract.

### 6.1. Một phép biến hình chỉ tác động một chiều

Ví dụ input canonical:

~~~json
{"event_id":"E100","currency":"VND","amount_minor":10000}
~~~

Input được trình bày lại:

~~~json
{ "amount_minor" : 10000, "currency" : "VND", "event_id" : "E100" }
~~~

Raw SHA-256 và wire byte count có thể khác, nhưng nếu parser chấp nhận cùng semantics:

~~~text
business_id          = same
canonical_amount     = same
canonical_currency   = same
raw_sha256           = may differ
wire_bytes           = may differ
canonical_fingerprint= same (under same version)
~~~

**Không yêu cầu raw metadata giống nhau**. Metamorphic relation chỉ áp lên **business projection** khi precondition source contract chấp nhận JSON property order/whitespace differences.

### 6.2. Tách kết quả dòng chính và side effects

Một rerun có thể trả đúng data rows nhưng gửi email hai lần. Vì vậy, quan hệ lũy đẳng cần hai phần:

\[
\mathrm{BusinessOutput}(T(T_{\mathrm{replay}}(I)))
\equiv\mathrm{BusinessOutput}(T(I)),
\]

và:

\[
\Delta\#\mathrm{externalBusinessEffects}=0
\]

cho exact replay đã được xử lý. Nếu provider timeout sau khi đã thực hiện payment, chỉ biết response timeout không đủ kết luận `0 effects`; phải đối soát provider/operation ledger theo stable business operation key.

## 7. Điều kiện bất biến thường bị phá vỡ

### 7.1. Nondeterministic winner selection

~~~sql
-- Phản ví dụ: chọn một row bất kỳ theo timestamp
-- và thiếu tie-breaker khi hai records có same timestamp.
SELECT DISTINCT ON (tenant_id, source_system, event_id)
    *
FROM source_events
ORDER BY
    tenant_id, source_system, event_id,
    ingested_at DESC;
~~~

Nếu hai payload khác nhau nhưng `ingested_at` bằng nhau, kết quả có thể thay đổi do physical order/parallel plan. Thêm `ORDER BY` một trường ngẫu nhiên cũng không giải quyết **business conflict**. Phải kiểm source revision/authority, tie/conflict, precedence policy và lưu evidence; không im lặng dùng `MAX(ingested_at)`.

### 7.2. Top-N, LIMIT, ranking và sampling

Một phép `ORDER BY score DESC LIMIT 100` không **monotonic**: thêm item xếp hạng cao có thể đẩy item khác ra top 100. Do đó `append event ⇒ all old outputs remain` là **sai** cho top-N.

Sampling ngẫu nhiên, Approximate Distinct, Bloom filters hoặc ML inference có thể không tạo output bitwise giống giữa hai lần nếu seed, parallelism hay model version khác. Test cần **seed/version**, statistical tolerance và confidence phù hợp, không yêu cầu exact equality vô điều kiện.

### 7.3. CDC, deletions và corrections

Với Change Data Capture, thêm tombstone/delete event có thể giảm current output. Metamorphic “thêm input không giảm output” chỉ đúng cho **append-only monotone projection**, không đúng với **current state**.

Ví dụ:

~~~text
E104 revision1 amount 7000 USD
E104 revision2 amount 7200 USD
current output: 7200 USD only
historical event versions: both preserved
~~~

Thêm correction revision2 làm **current total đổi**, nhưng vẫn không nhân current event IDs. Hai tính chất khác nhau phải kiểm riêng.

### 7.4. Watermarks, late events và event-time windows

Các phép biến hình đổi thứ tự arrival, partition scheduling hoặc event time có thể thay đổi **thời điểm đóng window** và late-event routing. Chỉ yêu cầu eventual-equivalent results khi:

- Window semantics và allowed lateness được chốt.
- Input/source completeness có căn cứ.
- Snapshot **as-of** sau khi toàn bộ event hợp lệ đến đã được đóng băng.
- Late corrections/retractions có đường restatement.

Đừng dùng kết quả snapshot mới để chứng minh **SLA ở deadline cũ** đã đạt. Backfill có thể sửa completeness hiện tại nhưng không hồi tố timeliness.

### 7.5. External reference và permissions

Một join với bảng khách hàng `customer_current` sẽ thay kết quả nếu reference snapshot giữa hai lần test khác nhau. Việc bỏ điều kiện tenant join có thể tạo false match cross-tenant. Một request erasure/suppression có hiệu lực giữa hai runs có thể khiến output **cần thay đổi theo quyền**, không phải test lỗi dữ liệu.

Vì vậy, mỗi test phải pin **reference version, consent/suppression as-of, source snapshot**, hoặc giải thích rõ output thay đổi do governance.

## 8. Các kiểu oracle nên phối hợp

| Loại oracle | Đầu vào | Kỳ vọng | Giá trị | Rủi ro |
| --- | --- | --- | --- | --- |
| **Golden fixture** | Bộ dữ liệu nhỏ do nghiệp vụ xác minh. | Từng row/field chính xác. | Phát hiện sai logic rõ ràng. | Không đại diện hết production scale. |
| **Reference implementation** | Cùng input, hai cách triển khai độc lập. | Business projections tương đương. | Bắt regression khi rewrite. | Hai implementations có thể cùng sai spec. |
| **Invariant/property** | Arbitrary valid input. | Công thức luôn đúng. | Bao phủ nhiều datasets. | Property quá yếu tạo false confidence. |
| **Metamorphic relation** | Input và transformed input. | Quan hệ giữa hai outputs. | Không cần full expected dataset. | Phải có preconditions phù hợp. |
| **Source reconciliation** | Output so với authoritative source/ledger. | Keyset, values, control totals. | Có ý nghĩa production. | Source không độc lập hoặc snapshot lệch. |
| **Statistical monitoring** | Phân bố theo window/cohort. | Không lệch vượt expected baseline. | Bắt drift/anomaly. | Cảnh báo không tự chứng minh bug. |
| **Contract/schema test** | Types, nullability, constraints. | Satisfy schema. | Ngăn dữ liệu format sai. | Không chứng minh đúng business values. |

Một pipeline quan trọng nên dùng **nhiều lớp**. Golden fixture hỗ trợ sửa bug, properties/metamorphic tests hỗ trợ khám phá corner cases, reconciliation đối chiếu production snapshots và monitoring bắt sự cố phát sinh ngoài fixtures.

### 8.1. Sơ đồ kết hợp oracle và release gate

~~~mermaid
flowchart TD
    A[Expected source registry / manifest] --> B[Khóa input snapshot và business scope]
    B --> C[Chạy phép biến đổi T với version cố định]
    C --> D[Curated output + quarantine / hold]
    B --> E[Golden fixture hoặc independent source oracle]
    E --> F[Keyset, per-key, total và decision comparisons]
    D --> F
    B --> G[Biến hình input: shuffle, exact retry, partition split]
    G --> H[Chạy lại T trên input biến hình]
    H --> I[So quan hệ business output theo preconditions]
    D --> I
    F --> J{Mandatory tests hoàn tất và đạt?}
    I --> J
    J -->|Không| K[Evidence + quarantine / fix / rerun]
    J -->|CHECK_ERROR hoặc UNKNOWN| L[Hold và khôi phục phép đo]
    J -->|Có| M[Kiểm privacy / critical effects / source readiness]
    M --> N{Product release gate đạt?}
    N -->|Không| K
    N -->|Có| O[Publish snapshot atomically và audit]
    K --> B
    L --> B
~~~

Sơ đồ chỉ mô tả **quan hệ logic**. Việc nhập `D`/`E`/`H` vào phép so đòi cùng identity grain, snapshots/versions phù hợp, và không tạo side effects thật trong quá trình mutation; một PASS của metamorphic test không đủ tự cho phép phát hành.

## 9. PostgreSQL: dựng fixture đầu vào và expected oracle

Các ví dụ SQL dưới đây dùng **PostgreSQL 14+**, cùng một database session vì có `TEMP TABLE`. Chạy trong môi trường test, **không dùng bảng nguồn thanh toán thật**. Tên/IDs/số tiền đều minh họa và dùng đơn vị **minor units theo currency**; không phải số dư khách hàng.

### 9.1. Input receipts và output đang kiểm

~~~sql
CREATE TEMP TABLE dq_fixture_raw (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK (
        source_revision >= 1
    ),
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    canonical_fingerprint TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_fixture_raw VALUES
 ('r1','A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND','F100',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r2','A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND','F100',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r3','A','PAYMENT_GATEWAY_A','E101',1,
  'REFUND','OP101',-2000,'VND','F101',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r4','A','PAYMENT_GATEWAY_A','E102',1,
  'CAPTURE','OP102',5000,'VND','F102',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r5','A','PAYMENT_GATEWAY_A','E103',1,
  'CAPTURE','OP103',0,'VND','F103',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r6','A','PAYMENT_GATEWAY_A','E104',1,
  'CAPTURE','OP104',7000,'USD','F104-R1',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r7','A','PAYMENT_GATEWAY_A','E104',2,
  'CAPTURE','OP104',7200,'USD','F104-R2',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r8','A','PAYMENT_GATEWAY_A','E105',1,
  'CAPTURE','OP105',3000,NULL,'F105',
  DATE '2026-12-09','PAY-SNAP-09');

-- Đây là kết quả giả lập của implementation under test.
CREATE TEMP TABLE dq_fixture_curated (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

INSERT INTO dq_fixture_curated VALUES
 ('A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E101',1,
  'REFUND','OP101',-2000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E102',1,
  'CAPTURE','OP102',5000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E104',2,
  'CAPTURE','OP104',7200,'USD',
  DATE '2026-12-09','PAY-SNAP-09');

CREATE TEMP TABLE dq_fixture_quarantine (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    reason_code TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

INSERT INTO dq_fixture_quarantine VALUES
 ('A','PAYMENT_GATEWAY_A','E103',1,
  'NON_POSITIVE_CAPTURE',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E105',1,
  'MISSING_CURRENCY',
  DATE '2026-12-09','PAY-SNAP-09');
~~~

**Có primary keys** trên hai output tables để minh họa contract `1 current event → tối đa 1 curated/quarantine row`. Production nên đồng thời test **unique constraint/index đã được triển khai**; một test dedupe không thể thay constraint dưới concurrency. Không cho cùng event current xuất hiện ở cả accepted và quarantine; việc hai bảng có PK riêng **chưa tự bảo đảm rời nhau**.

### 9.2. Golden oracle độc lập

~~~sql
CREATE TEMP TABLE dq_fixture_expected (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_revision INTEGER NOT NULL,
    expected_action TEXT NOT NULL CHECK (
        expected_action IN ('ACCEPT', 'QUARANTINE')
    ),
    expected_reason TEXT,
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- Expected từ specification/fixture đã được kiểm
-- độc lập, KHÔNG sao chép output under test.
INSERT INTO dq_fixture_expected VALUES
 ('A','PAYMENT_GATEWAY_A','E100',1,'ACCEPT',
  NULL,'CAPTURE','OP100',10000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E101',1,'ACCEPT',
  NULL,'REFUND','OP101',-2000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E102',1,'ACCEPT',
  NULL,'CAPTURE','OP102',5000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E103',1,'QUARANTINE',
  'NON_POSITIVE_CAPTURE','CAPTURE','OP103',0,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E104',2,'ACCEPT',
  NULL,'CAPTURE','OP104',7200,'USD',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E105',1,'QUARANTINE',
  'MISSING_CURRENCY','CAPTURE','OP105',3000,NULL,
  DATE '2026-12-09','PAY-SNAP-09');
~~~

**Không lấy `dq_fixture_expected` từ `dq_fixture_curated` bằng một câu `CREATE TABLE AS SELECT`**: đó là oracle vòng tròn. Với production, expected manifests/keysets phải đến từ source có thẩm quyền hoặc một phép tính độc lập được phê duyệt. Nếu expected baseline chưa có hoặc chưa complete, test phải báo `UNKNOWN/INCOMPLETE_EXPECTATION`, không kết luận PASS.

## 10. PostgreSQL: kiểm expected keyset và duplicate

### 10.1. Đếm theo đúng đơn vị

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id,
        source_revision
    )) AS distinct_source_event_versions,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_current_event_ids
FROM dq_fixture_raw;
~~~

Kỳ vọng `8 receipts`, `7 distinct event versions` (E104 có 2 revisions) và `6 current event IDs`. Cú pháp `COUNT(DISTINCT (col1,...))` trên composite row của PostgreSQL có semantics kiểu composite; trong dataset này các key đều NOT NULL. Với môi trường cần kiểm NULL identity, phải phát hiện NULL riêng; đừng gộp một số missing IDs thành cùng giá trị sentinel.

### 10.2. Truy vấn kiểm source same-key/same-revision conflict

~~~sql
SELECT
    tenant_id, source_system, event_id,
    source_revision,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT canonical_fingerprint)
        AS canonical_variants
FROM dq_fixture_raw
GROUP BY
    tenant_id, source_system,
    event_id, source_revision
HAVING COUNT(DISTINCT canonical_fingerprint) > 1
ORDER BY tenant_id, source_system,
         event_id, source_revision;
~~~

Kỳ vọng **0 rows**. R1/r2 là exact retries cùng fingerprint nên không tạo conflict. Nếu r2 có cùng E100/rev1 nhưng fingerprint khác, đây là `KEY_PAYLOAD_CONFLICT`, không được tự chọn “receipt đến sau” hoặc dùng `DISTINCT` để che mâu thuẫn.

Fingerprint trong fixture chỉ là ký hiệu minh họa. Production phải có **canonicalization version**, raw SHA-256, schema/ref snapshot và nguồn tin cậy; hai fingerprints tính theo khác version **không thể so trực tiếp** như cùng định nghĩa.

### 10.3. Detect missing và extra accepted keys

~~~sql
WITH expected_accepted AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_fixture_expected
    WHERE expected_action = 'ACCEPT'
),
observed_accepted AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_fixture_curated
),
missing AS (
    SELECT * FROM expected_accepted
    EXCEPT
    SELECT * FROM observed_accepted
),
extra AS (
    SELECT * FROM observed_accepted
    EXCEPT
    SELECT * FROM expected_accepted
)
SELECT 'MISSING_ACCEPTED' AS discrepancy, *
FROM missing
UNION ALL
SELECT 'EXTRA_ACCEPTED' AS discrepancy, *
FROM extra
ORDER BY discrepancy, tenant_id,
         source_system, event_id;
~~~

Kỳ vọng **0 rows**. Vì `EXCEPT` dùng **set semantics**, truy vấn này **không bắt được duplicate output occurrences**; PK của bảng fixture ngăn duplicate, nhưng với staging output chưa có constraint cần test bag multiplicity riêng.

### 10.4. Kiểm duplicate output rows trước/ngoài constraint

~~~sql
SELECT
    tenant_id, source_system, event_id,
    COUNT(*) AS current_rows
FROM dq_fixture_curated
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) <> 1;
~~~

Kỳ vọng **0 rows**. Một bảng output đã có PK sẽ không có duplicate, nhưng câu query vẫn minh họa assertion dùng cho staging/data lake nơi uniqueness constraint không chắc được thực thi. Thêm kiểm **quarantine unique** và **business operation ID** theo đúng operation grain.

### 10.5. Kiểm trùng giữa accepted và quarantine

~~~sql
SELECT
    a.tenant_id, a.source_system, a.event_id
FROM dq_fixture_curated AS a
JOIN dq_fixture_quarantine AS q
  ON q.tenant_id = a.tenant_id
 AND q.source_system = a.source_system
 AND q.event_id = a.event_id;
~~~

Kỳ vọng **0 rows**. Một event current không được đồng thời release và quarantine trong cùng snapshot/policy. Nếu có nhiều rule findings, giữ findings trong bảng riêng; **không nhân decision rows**.

## 11. PostgreSQL: per-key correctness và control totals

### 11.1. So các fields có ngữ nghĩa bằng `IS DISTINCT FROM`

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_revision, a.selected_revision,
    e.operation_type AS expected_operation_type,
    a.operation_type AS observed_operation_type,
    e.operation_id AS expected_operation_id,
    a.operation_id AS observed_operation_id,
    e.amount_minor AS expected_amount_minor,
    a.amount_minor AS observed_amount_minor,
    e.currency AS expected_currency,
    a.currency AS observed_currency
FROM dq_fixture_expected AS e
JOIN dq_fixture_curated AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND (
      e.expected_revision
          IS DISTINCT FROM a.selected_revision
      OR e.operation_type
          IS DISTINCT FROM a.operation_type
      OR e.operation_id
          IS DISTINCT FROM a.operation_id
      OR e.amount_minor
          IS DISTINCT FROM a.amount_minor
      OR e.currency
          IS DISTINCT FROM a.currency
      OR e.business_date
          IS DISTINCT FROM a.business_date
      OR e.source_snapshot_id
          IS DISTINCT FROM a.source_snapshot_id
  );
~~~

Kỳ vọng **0 rows**. `IS DISTINCT FROM` coi NULL như **giá trị có thể so**: `NULL IS DISTINCT FROM NULL` là FALSE, còn `NULL IS DISTINCT FROM 'VND'` là TRUE. Điều này giúp tránh việc SQL `NULL <> 'VND'` trả UNKNOWN làm một sai lệch biến mất khỏi điều kiện WHERE.

**JOIN chỉ nhìn keys có ở cả hai bảng**, nên phải chạy **cùng 10.3** để bắt missing/extra. Một test per-key equality với INNER JOIN có thể PASS khi output mất toàn bộ rows.

### 11.2. Tổng hợp tiền theo currency và nguồn

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system,
        business_date, currency,
        COUNT(*) AS expected_events,
        COUNT(amount_minor) AS amount_values_known,
        SUM(amount_minor::NUMERIC) AS amount_minor_total
    FROM dq_fixture_expected
    WHERE expected_action = 'ACCEPT'
    GROUP BY
        tenant_id, source_system,
        business_date, currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system,
        business_date, currency,
        COUNT(*) AS observed_events,
        COUNT(amount_minor) AS amount_values_known,
        SUM(amount_minor::NUMERIC) AS amount_minor_total
    FROM dq_fixture_curated
    GROUP BY
        tenant_id, source_system,
        business_date, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system)
        AS source_system,
    COALESCE(e.business_date, o.business_date)
        AS business_date,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_events, o.observed_events,
    e.amount_minor_total AS expected_minor_total,
    o.amount_minor_total AS observed_minor_total,
    CASE
        WHEN e.tenant_id IS NULL
            THEN 'UNEXPECTED_GROUP'
        WHEN o.tenant_id IS NULL
            THEN 'MISSING_GROUP'
        WHEN e.amount_values_known <> e.expected_events
          OR o.amount_values_known <> o.observed_events
            THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_events <> o.observed_events
            THEN 'COUNT_MISMATCH'
        WHEN e.amount_minor_total
             IS DISTINCT FROM o.amount_minor_total
            THEN 'CONTROL_TOTAL_MISMATCH'
        ELSE 'TOTALS_RECONCILED'
    END AS reconciliation_state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.currency IS NOT DISTINCT FROM e.currency
ORDER BY tenant_id, source_system,
         business_date, currency;
~~~

Kỳ vọng:

| Currency | Expected count | Observed count | Expected total | Observed total |
| --- | ---: | ---: | ---: | ---: |
| VND | 3 | 3 | 13.000 | 13.000 |
| USD | 1 | 1 | 7.200 | 7.200 |

**Ba cảnh báo:**

1. Nếu expected và observed **cùng rỗng** trong một kỳ, câu query không trả row; **không có nghĩa source đã COMPLETE_ZERO**. Cần source registry/manifest.
2. Nếu expected totals được tính từ **chính output** qua cùng bug, phép so có thể “hoàn hảo” mà sai; cần **nguồn đối soát độc lập**.
3. Tổng theo currency có thể **triệt tiêu sai lệch per-key**, nên còn cần test 11.1 và keyset tests. Không cộng VND với USD.

### 11.3. Kiểm quãng sai lệch khi cho phép tolerance

Với dữ liệu decimal conversion, business có thể cho phép tolerance \(\epsilon\), nhưng **không áp ngưỡng ±1 tùy tiện** cho payment minor units cần chính xác tuyệt đối.

~~~sql
-- Ví dụ kiểm dữ liệu NUMERIC theo một tolerance
-- do contract phê duyệt, KHÔNG áp trực tiếp cho tiền nguyên.
WITH comparison(
    key_id, expected_value, observed_value, tolerance
) AS (
    VALUES
        ('K1', 1.2000::NUMERIC,
         1.2001::NUMERIC, 0.0002::NUMERIC),
        ('K2', 5.0000::NUMERIC,
         5.1000::NUMERIC, 0.0002::NUMERIC)
)
SELECT
    key_id, expected_value, observed_value, tolerance,
    CASE
        WHEN expected_value IS NULL OR observed_value IS NULL
            THEN 'UNKNOWN'
        WHEN ABS(observed_value - expected_value)
                 <= tolerance
            THEN 'WITHIN_TOLERANCE'
        ELSE 'OUTSIDE_TOLERANCE'
    END AS comparison_state
FROM comparison;
~~~

K1 PASS trong tolerance; K2 FAIL. Ghi **đơn vị, rounding, absolute/relative tolerance**, kiểu số và chính sách NULL. Với floating-point, cần cân nhắc overflow, NaN/Infinity và numeric stability; không coi tolerance như quyền che lỗi hàng loạt.

## 12. PostgreSQL: kiểm expected–actual decision partition

### 12.1. Một current event không bị mất, nhân hoặc chuyển sai đường

~~~sql
WITH observed_decisions AS (
    SELECT
        tenant_id, source_system, event_id,
        'ACCEPT'::TEXT AS observed_action,
        selected_revision, NULL::TEXT AS observed_reason
    FROM dq_fixture_curated
    UNION ALL
    SELECT
        tenant_id, source_system, event_id,
        'QUARANTINE'::TEXT AS observed_action,
        selected_revision, reason_code
    FROM dq_fixture_quarantine
),
decision_counts AS (
    SELECT tenant_id, source_system, event_id,
           COUNT(*) AS observed_decisions
    FROM observed_decisions
    GROUP BY tenant_id, source_system, event_id
),
comparison AS (
    SELECT
        COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
        COALESCE(e.source_system, o.source_system)
            AS source_system,
        COALESCE(e.event_id, o.event_id) AS event_id,
        e.expected_action, o.observed_action,
        e.expected_revision, o.selected_revision,
        e.expected_reason, o.observed_reason,
        COALESCE(c.observed_decisions, 0)
            AS observed_decision_count,
        CASE
            WHEN e.event_id IS NULL
                THEN 'UNEXPECTED_EVENT_DECISION'
            WHEN o.event_id IS NULL
                THEN 'MISSING_EVENT_DECISION'
            WHEN c.observed_decisions <> 1
                THEN 'DUPLICATE_DECISION'
            WHEN e.expected_action
                  IS DISTINCT FROM o.observed_action
              OR e.expected_revision
                  IS DISTINCT FROM o.selected_revision
              OR e.expected_reason
                  IS DISTINCT FROM o.observed_reason
                THEN 'WRONG_DECISION_OR_REVISION'
            ELSE 'MATCHED_DECISION'
        END AS state
    FROM dq_fixture_expected AS e
    FULL OUTER JOIN observed_decisions AS o
      ON o.tenant_id = e.tenant_id
     AND o.source_system = e.source_system
     AND o.event_id = e.event_id
    LEFT JOIN decision_counts AS c
      ON c.tenant_id = o.tenant_id
     AND c.source_system = o.source_system
     AND c.event_id = o.event_id
)
SELECT *
FROM comparison
WHERE state <> 'MATCHED_DECISION'
ORDER BY tenant_id, source_system, event_id;
~~~

Kỳ vọng **0 rows** trong fixture. Khi một event có hai observed decision rows, `FULL JOIN` có thể đưa ra hai rows, nhưng `decision_counts` cho thấy `DUPLICATE_DECISION`. Nếu cả accepted và quarantine cùng thiếu, trạng thái `MISSING_EVENT_DECISION`; nếu output có event X999 không thuộc expected source, trạng thái `UNEXPECTED_EVENT_DECISION`.

**Điều kiện:** ở đây golden fixture có hai terminal actions `ACCEPT` và `QUARANTINE`. Production phải bổ sung `REJECT`, `PENDING`, `CHECK_ERROR`, `SUPPRESSED` và quy tắc vòng đời nếu policy/usage cần. Không gọi `PENDING` là lỗi dữ liệu đã xác nhận, nhưng cũng không đếm nó là terminal accepted.

### 12.2. Phát hiện current revision bị lùi

~~~sql
WITH latest_source_revision AS (
    SELECT
        tenant_id, source_system, event_id,
        MAX(source_revision) AS latest_revision
    FROM dq_fixture_raw
    GROUP BY tenant_id, source_system, event_id
)
SELECT
    a.tenant_id, a.source_system, a.event_id,
    a.selected_revision,
    s.latest_revision
FROM dq_fixture_curated AS a
JOIN latest_source_revision AS s
  ON s.tenant_id = a.tenant_id
 AND s.source_system = a.source_system
 AND s.event_id = a.event_id
WHERE a.selected_revision <> s.latest_revision;
~~~

Kỳ vọng **0 rows**. **Chỉ dùng `MAX(revision)` nếu source contract bảo đảm revision có thẩm quyền, tăng đơn điệu và snapshot đã đủ**. Nếu correction có valid-time, event-sourcing revision hoặc business-effective date phức tạp, winner selection phải theo chính sách bitemporal/authority riêng; có thể **không** chọn max.

Truy vấn này chỉ nhìn curated; event có expected `QUARANTINE` phải được kiểm revision qua query 12.1 hoặc query riêng. Nếu E104 rev2 xuất hiện sau E104 rev3 mà pipeline overwrite rev3, đây là **stale overwrite** dù row count không đổi.

### 12.3. Không bỏ qua quarantine reason codes

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_reason, q.reason_code AS observed_reason,
    e.expected_revision, q.selected_revision
FROM dq_fixture_expected AS e
LEFT JOIN dq_fixture_quarantine AS q
  ON q.tenant_id = e.tenant_id
 AND q.source_system = e.source_system
 AND q.event_id = e.event_id
WHERE e.expected_action = 'QUARANTINE'
  AND (
      q.event_id IS NULL
      OR e.expected_reason
          IS DISTINCT FROM q.reason_code
      OR e.expected_revision
          IS DISTINCT FROM q.selected_revision
  );
~~~

Kỳ vọng **0 rows**. Cần thêm **evidence references, rule policy version, owner/SLA, raw provenance** trong production. Một row reason đúng nhưng không còn raw/evidence có thể vẫn là **verification incomplete**.

## 13. PostgreSQL: một phép metamorphic test exact retry

### 13.1. Quan hệ muốn chứng minh

Gọi `I0` là raw snapshot; `I1 = I0 ⊎ {r9}` trong đó r9 là một **physical receipt mới** nhưng chứa exact source event retry của E100/rev1. Test yêu cầu:

~~~text
COUNT(raw I1) = COUNT(raw I0) + 1
current logical event keyset(I1) = keyset(I0)
current revision and payload(I1) = current(I0)
accepted business rows(I1) = accepted rows(I0)
business operation effects(I1) = effects(I0)
~~~

Đây là kiểm thử **độc lập với row order**; vì vậy chuẩn hóa output theo logical keys trước khi so. Không yêu cầu `raw receipt ledger` giống nhau, vì nó phải ghi thêm receipt.

### 13.2. Dựng hai nguồn và current projection có điều kiện an toàn

~~~sql
WITH base_input AS (
    SELECT
        tenant_id, source_system, event_id,
        source_revision, operation_type,
        operation_id, amount_minor, currency,
        canonical_fingerprint, business_date,
        source_snapshot_id
    FROM dq_fixture_raw
),
mutated_input AS (
    SELECT * FROM base_input
    UNION ALL
    SELECT
        tenant_id, source_system, event_id,
        source_revision, operation_type,
        operation_id, amount_minor, currency,
        canonical_fingerprint, business_date,
        source_snapshot_id
    FROM dq_fixture_raw
    WHERE receipt_id = 'r1'
),
base_versions AS (
    -- Exact retry collapse ở event/revision/payload grain.
    SELECT DISTINCT * FROM base_input
),
mutated_versions AS (
    SELECT DISTINCT * FROM mutated_input
),
base_ranked AS (
    SELECT v.*,
           ROW_NUMBER() OVER (
             PARTITION BY
                 tenant_id, source_system, event_id
             ORDER BY source_revision DESC
           ) AS winner_rank
    FROM base_versions AS v
),
mutated_ranked AS (
    SELECT v.*,
           ROW_NUMBER() OVER (
             PARTITION BY
                 tenant_id, source_system, event_id
             ORDER BY source_revision DESC
           ) AS winner_rank
    FROM mutated_versions AS v
),
base_current AS (
    SELECT tenant_id, source_system, event_id,
           source_revision, operation_type,
           operation_id, amount_minor, currency,
           business_date, source_snapshot_id
    FROM base_ranked WHERE winner_rank = 1
),
mutated_current AS (
    SELECT tenant_id, source_system, event_id,
           source_revision, operation_type,
           operation_id, amount_minor, currency,
           business_date, source_snapshot_id
    FROM mutated_ranked WHERE winner_rank = 1
),
delta AS (
    (SELECT * FROM base_current
     EXCEPT SELECT * FROM mutated_current)
    UNION ALL
    (SELECT * FROM mutated_current
     EXCEPT SELECT * FROM base_current)
)
SELECT * FROM delta;
~~~

Kỳ vọng **0 rows**. Query chỉ minh họa quan hệ **current projection** trong fixture đã biết **không có same-revision different-payload conflict**. Nếu có conflict, `ROW_NUMBER` chọn winner không có tie-breaker theo nghiệp vụ, làm test không đáng tin; phải fail **key-payload conflict check 10.2 trước**. SQL `DISTINCT` ở đây chỉ collapse **identical event-version/payload rows**, không được dùng thay conflict detection hoặc business identity.

**Không coi câu query này là test end-to-end side effect.** Muốn chứng minh không double-charge còn phải kiểm **business operation ledger/provider idempotency**, cùng transaction/outbox và reconciliation.

### 13.3. Thử mutation tạo lỗi để chứng minh test bắt được

Một test hữu ích phải **fail khi ta cố tình đưa một bug** vào output:

~~~sql
-- Mutation thử sai amount (không sửa fixture thật).
WITH mutated_output AS (
    SELECT
        tenant_id, source_system, event_id,
        CASE WHEN event_id = 'E100'
             THEN amount_minor - 100
             ELSE amount_minor END AS amount_minor,
        currency
    FROM dq_fixture_curated
)
SELECT
    e.event_id,
    e.amount_minor AS expected_amount,
    m.amount_minor AS mutated_amount
FROM dq_fixture_expected AS e
JOIN mutated_output AS m
  ON m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
 AND m.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND e.amount_minor
      IS DISTINCT FROM m.amount_minor;
~~~

Kỳ vọng **1 row** với E100 (10.000 vs 9.900). Nếu test vẫn PASS sau mutation này, oracle hoặc phạm vi so đã sai. Có thể làm thêm mutation **replace E104 by X999** để kiểm keyset, hoặc mutation **duplicate output row** để kiểm multiplicity.

## 14. PostgreSQL: kiểm join fanout và referential integrity

### 14.1. Fixture về quan hệ order–customer

~~~sql
WITH orders(
    tenant_id, order_id, customer_id,
    business_date
) AS (
    VALUES
        ('A','O1','C1',DATE '2026-12-09'),
        ('A','O2','C2',DATE '2026-12-09'),
        ('B','O3','C1',DATE '2026-12-09')
),
customer_dim(
    tenant_id, customer_id, effective_from,
    effective_to, customer_version
) AS (
    VALUES
        ('A','C1',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('A','C2',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('B','C1',DATE '2026-01-01',
         DATE '2027-01-01',1)
),
joined AS (
    SELECT
        o.tenant_id, o.order_id,
        c.customer_version
    FROM orders AS o
    LEFT JOIN customer_dim AS c
      ON c.tenant_id = o.tenant_id
     AND c.customer_id = o.customer_id
     AND o.business_date >= c.effective_from
     AND o.business_date < c.effective_to
)
SELECT
    tenant_id, order_id,
    COUNT(*) AS joined_rows,
    COUNT(customer_version) AS matched_customer_rows
FROM joined
GROUP BY tenant_id, order_id
HAVING COUNT(*) <> 1
    OR COUNT(customer_version) <> 1;
~~~

Kỳ vọng **0 rows**. Nếu join **bỏ tenant_id**, order B/O3 có thể match customer A/C1 và B/C1 (fanout). Nếu dimension có **hai versions hiệu lực chồng nhau** trong cùng tenant/customer, `matched_customer_rows=2` cho order bị ảnh hưởng. Nếu missing parent, `LEFT JOIN` vẫn giữ một order row nhưng `COUNT(customer_version)=0`.

### 14.2. Join phải kiểm cả uniqueness và existence

Phép join many-to-one đúng cần:

~~~text
1. Each order key belongs to exactly one tenant/source scope.
2. Customer reference has at most one row valid at order time.
3. Required customer reference has at least one row.
4. Output order key appears exactly once.
5. Source order count = output order count,
   after applying explicit filter/quarantine rules.
6. No source order disappears silently.
~~~

Một test `COUNT(joined) >= COUNT(orders)` có thể PASS khi join nhân gấp đôi tất cả; một test `COUNT(joined) <= COUNT(orders)` có thể PASS khi inner join xóa orders thiếu parent. Cần **keyset + per-key multiplicity + relationship match cardinality**.

### 14.3. Anti-join và SQL NULL

Khi so các keys compound có NULL, `NOT IN` có thể trả UNKNOWN và làm missing rows biến mất. Ưu tiên `NOT EXISTS`/`LEFT JOIN ... IS NULL` với join conditions đã chốt, hoặc `IS NOT DISTINCT FROM` khi NULL là một identity value được contract cho phép. Nhưng **business identity NULL thường là lỗi validity**, nên nên **chặn/ghi reason riêng**, không hợp nhất mọi missing IDs vào một sentinel.

## 15. Bảo toàn số tiền theo biến đổi có tính toán

### 15.1. Trường hợp chuyển từ line totals sang invoice total

Một invoice có \(n\) dòng hàng; business contract ghi amount_minor ở từng dòng đã tính thuế/discount và chỉ cho phép tính tổng bằng **số nguyên minor units**:

\[
\mathrm{invoiceTotalMinor}
=\sum_{i=1}^{n}\mathrm{lineTotalMinor}_i.
\]

Nếu có shipping, fees, refund, surcharge, cần mở rộng công thức **theo business contract**, không cộng thiếu hoặc cộng trùng. Ví dụ:

\[
\mathrm{payableMinor}
=\mathrm{itemSubtotalMinor}
+\mathrm{shippingMinor}
+\mathrm{taxMinor}
-\mathrm{discountMinor}.
\]

Một rule aggregate có thể kiểm:

~~~sql
WITH line_items(
    invoice_id, line_id, amount_minor, currency
) AS (
    VALUES
        ('INV1','L1',10000::BIGINT,'VND'),
        ('INV1','L2', 5000::BIGINT,'VND'),
        ('INV2','L1', 2000::BIGINT,'USD')
),
invoice_headers(
    invoice_id, expected_total_minor, currency
) AS (
    VALUES
        ('INV1',15000::BIGINT,'VND'),
        ('INV2', 2000::BIGINT,'USD')
),
line_totals AS (
    SELECT
        invoice_id, currency,
        COUNT(*) AS line_count,
        SUM(amount_minor::NUMERIC) AS line_total_minor
    FROM line_items
    GROUP BY invoice_id, currency
)
SELECT
    h.invoice_id,
    h.expected_total_minor,
    l.line_total_minor,
    h.currency AS header_currency,
    l.currency AS line_currency
FROM invoice_headers AS h
LEFT JOIN line_totals AS l
  ON l.invoice_id = h.invoice_id
 AND l.currency = h.currency
WHERE l.invoice_id IS NULL
   OR h.expected_total_minor
        IS DISTINCT FROM l.line_total_minor;
~~~

Kỳ vọng **0 rows**. Nếu invoice có **nhiều currency lines trái contract**, join theo matching header currency có thể không nhìn các extra currency groups; phải có **query extra groups và line-level type/uniqueness** bổ sung. Nếu header và line items đều bị tính từ cùng hàm sai, test vẫn có thể PASS: dùng **independent ledger/contract evidence**.

### 15.2. Rounding và biến đổi không tuyến tính

Một phép `round(x,2)` **không** nói chung phân phối qua tổng:

\[
\operatorname{round}(a,2)
+\operatorname{round}(b,2)
\ne\operatorname{round}(a+b,2)
\]

trong một số trường hợp. Nếu invoice rule “round từng line” nhưng implementation “sum rồi round”, quan hệ tổng phải theo **cách làm đã duyệt**, không ép output bằng một công thức tùy chọn.

**Ví dụ:** với phương pháp half-up trên số dương \(a=b=0{,}005\): round riêng từng giá trị đến hai chữ số thập phân cho \(0{,}01+0{,}01=0{,}02\); cộng trước \(0{,}010\) rồi round thành \(0{,}01\). Cả hai đều có thể hợp lý trong các business contracts khác nhau, nhưng không được thay qua lại trong pipeline mà không version hóa policy.

### 15.3. Biến đổi currency và FX

Nếu source amount VND còn output USD, `amountMinor(source)=amountMinor(output)` là **quan hệ sai đơn vị**. Test phải kiểm:

~~~text
source_currency
source_minor_unit
target_currency
target_minor_unit
fx_rate_snapshot_id
fx_rate_value / direction
rounding_mode
conversion_effective_time
allowed_tolerance
~~~

Chỉ so total theo currency sau conversion có thể chưa đủ; đối soát theo **transaction key** và test khi FX rate thay đổi giữa hai snapshots. Nếu không có FX source có thẩm quyền, trả `UNKNOWN_REFERENCE` thay vì tạo expected từ output.

## 16. Java 17+: phép biến đổi tham chiếu xác định

Để kiểm thử bằng Java, trước tiên ta cần một implementation **thuần** có input rõ ràng, không phụ thuộc broker arrival order, không tự gọi external API và không thay đổi dữ liệu người dùng. Ví dụ sau minh họa đúng **hợp đồng fixture** ở phần 3: chọn source revision có thẩm quyền, loại exact retries cùng semantic payload, phát hiện conflict, phân loại accepted/quarantine.

**Không dùng mã này như hệ thống payment production**. Nó không tạo/charge/refund khoản tiền thật, không thực hiện consent checks, không có durable source manifest, không tích hợp DB hoặc Kafka. Purpose là xây **reference model** để kiểm quan hệ đầu vào–đầu ra.

### 16.1. Code bộ biến đổi thuần

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class PaymentFixtureTransformer {
    private PaymentFixtureTransformer() {}

    public record EventKey(
            String tenant,
            String source,
            String eventId) {}

    public record EventVersion(
            EventKey key, int revision) {}

    public record Raw(
            String receiptId,
            String tenant,
            String source,
            String eventId,
            int revision,
            String operationType,
            String operationId,
            Long amountMinor,
            String currency,
            String canonicalFingerprint,
            LocalDate businessDate,
            String sourceSnapshotId) {
        public EventKey key() {
            return new EventKey(
                    tenant, source, eventId);
        }
    }

    public record Accepted(
            EventKey key,
            int revision,
            String operationType,
            String operationId,
            long amountMinor,
            String currency,
            LocalDate businessDate,
            String sourceSnapshotId) {}

    public record Quarantined(
            EventKey key,
            int revision,
            String reasonCode) {}

    public record Output(
            Map<EventKey, Accepted> accepted,
            Map<EventKey, Quarantined> quarantined,
            int physicalReceipts,
            int distinctEventVersions,
            int exactRetryReceipts,
            int currentEventKeys) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    // Không coi digest string giống nhau là proof một
    // payload an toàn: so cả semantic fields.
    private static boolean sameVersionContent(
            Raw a, Raw b) {
        return Objects.equals(
                    a.canonicalFingerprint(),
                    b.canonicalFingerprint())
            && Objects.equals(
                    a.operationType(), b.operationType())
            && Objects.equals(
                    a.operationId(), b.operationId())
            && Objects.equals(
                    a.amountMinor(), b.amountMinor())
            && Objects.equals(
                    a.currency(), b.currency())
            && Objects.equals(
                    a.businessDate(), b.businessDate())
            && Objects.equals(
                    a.sourceSnapshotId(),
                    b.sourceSnapshotId());
    }

    public static Output transform(List<Raw> receipts) {
        Objects.requireNonNull(receipts);
        Map<EventVersion, Raw> versions = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int exactRetries = 0;

        for (Raw row : receipts) {
            if (row == null
                    || !filled(row.receiptId())
                    || !receiptIds.add(row.receiptId())
                    || !filled(row.tenant())
                    || !filled(row.source())
                    || !filled(row.eventId())
                    || !filled(row.operationType())
                    || !filled(row.operationId())
                    || !filled(row.canonicalFingerprint())
                    || row.revision() < 1
                    || row.businessDate() == null
                    || !filled(row.sourceSnapshotId())) {
                throw new IllegalArgumentException(
                    "Invalid physical identity/input scope");
            }

            EventVersion version = new EventVersion(
                    row.key(), row.revision());
            Raw old = versions.putIfAbsent(
                    version, row);
            if (old != null) {
                if (!sameVersionContent(old, row)) {
                    throw new IllegalStateException(
                        "KEY_PAYLOAD_CONFLICT:" + row.eventId());
                }
                exactRetries++;
            }
        }

        Map<EventKey, Raw> current = new HashMap<>();
        for (Raw version : versions.values()) {
            Raw old = current.get(version.key());
            if (old == null
                    || version.revision() > old.revision()) {
                current.put(version.key(), version);
            }
        }

        Map<EventKey, Accepted> accepted = new HashMap<>();
        Map<EventKey, Quarantined> quarantined =
                new HashMap<>();

        for (Raw row : current.values()) {
            String reason = null;
            if (row.currency() == null) {
                reason = "MISSING_CURRENCY";
            } else if (!Set.of("VND", "USD")
                    .contains(row.currency())) {
                reason = "UNSUPPORTED_CURRENCY";
            } else if (row.amountMinor() == null) {
                reason = "MISSING_AMOUNT";
            } else if ("CAPTURE".equals(row.operationType())
                    && row.amountMinor() <= 0) {
                reason = "NON_POSITIVE_CAPTURE";
            } else if ("REFUND".equals(row.operationType())
                    && row.amountMinor() >= 0) {
                reason = "NON_NEGATIVE_REFUND";
            } else if (!"CAPTURE".equals(
                            row.operationType())
                    && !"REFUND".equals(
                            row.operationType())) {
                reason = "UNKNOWN_OPERATION_TYPE";
            }

            if (reason != null) {
                quarantined.put(
                    row.key(), new Quarantined(
                        row.key(), row.revision(),
                        reason));
            } else {
                accepted.put(
                    row.key(), new Accepted(
                        row.key(), row.revision(),
                        row.operationType(),
                        row.operationId(),
                        row.amountMinor(),
                        row.currency(),
                        row.businessDate(),
                        row.sourceSnapshotId()));
            }
        }

        return new Output(
                Map.copyOf(accepted),
                Map.copyOf(quarantined),
                receipts.size(),
                versions.size(),
                exactRetries,
                current.size());
    }

    public static List<Raw> fixture() {
        LocalDate day = LocalDate.parse("2026-12-09");
        String snapshot = "PAY-SNAP-09";
        List<Raw> out = new ArrayList<>();
        out.add(new Raw(
            "r1","A","PAYMENT_GATEWAY_A",
            "E100",1,"CAPTURE","OP100",
            10000L,"VND","F100",day,snapshot));
        out.add(new Raw(
            "r2","A","PAYMENT_GATEWAY_A",
            "E100",1,"CAPTURE","OP100",
            10000L,"VND","F100",day,snapshot));
        out.add(new Raw(
            "r3","A","PAYMENT_GATEWAY_A",
            "E101",1,"REFUND","OP101",
            -2000L,"VND","F101",day,snapshot));
        out.add(new Raw(
            "r4","A","PAYMENT_GATEWAY_A",
            "E102",1,"CAPTURE","OP102",
            5000L,"VND","F102",day,snapshot));
        out.add(new Raw(
            "r5","A","PAYMENT_GATEWAY_A",
            "E103",1,"CAPTURE","OP103",
            0L,"VND","F103",day,snapshot));
        out.add(new Raw(
            "r6","A","PAYMENT_GATEWAY_A",
            "E104",1,"CAPTURE","OP104",
            7000L,"USD","F104-R1",day,snapshot));
        out.add(new Raw(
            "r7","A","PAYMENT_GATEWAY_A",
            "E104",2,"CAPTURE","OP104",
            7200L,"USD","F104-R2",day,snapshot));
        out.add(new Raw(
            "r8","A","PAYMENT_GATEWAY_A",
            "E105",1,"CAPTURE","OP105",
            3000L,null,"F105",day,snapshot));
        return List.copyOf(out);
    }
}
~~~

### 16.2. Kiểm các ràng buộc của reference model

Với `fixture()`:

~~~text
Output.physicalReceipts()     = 8
Output.distinctEventVersions()= 7
Output.exactRetryReceipts()   = 1
Output.currentEventKeys()     = 6
Output.accepted().size()      = 4
Output.quarantined().size()   = 2
E104 accepted revision        = 2
E103 quarantine reason       = NON_POSITIVE_CAPTURE
E105 quarantine reason       = MISSING_CURRENCY
accepted sum VND             = 13,000 minor units
accepted sum USD             =  7,200 minor units
~~~

Các property cần kiểm bổ sung:

1. `accepted.keySet()∩quarantined.keySet()=∅`.
2. `accepted.size()+quarantined.size()=currentEventKeys` cho fixture không có PENDING/CHECK_ERROR.
3. Mỗi `EventKey` trong kết quả là nguồn thuộc scope đầu vào.
4. `selected_revision` bằng max source revision đã xác thực.
5. Không dùng receipt ID hoặc processing run ID làm logical event key.
6. Không phát side effect tài chính từ test fixture.

**Giới hạn của code:** Nó không kiểm business operation uniqueness giữa **hai event IDs khác nhau**, không kiểm đầy đủ source manifest, không bảo đảm mọi event đến trước watermark, và không đủ cho tất cả payment contracts. Bởi vậy **reference model PASS không tự cho phép publish production**.

### 16.3. Không để lỗi input context biến thành PASS

`transform(List.of())` trong code trả output trống. Điều đó **không chứng minh** “batch complete zero”. Nếu source bắt buộc nhưng mất manifest hoặc không gửi dữ liệu, cần **expected-source registry**, `COMPLETE_ZERO` có căn cứ, watermark và source reconciliation ở tầng bao ngoài. Hàm thuần chỉ kiểm **những receipts được đưa vào**; nó không thể biết nguồn còn missing.

Tương tự, nếu cùng revision có content conflict, code ném `KEY_PAYLOAD_CONFLICT`. Trong hệ thống data-quality thật, tầng điều phối phải bắt conflict, tạo durable evidence, cách ly hoặc báo incident và **không dùng một current winner tùy ý**.

## 17. Java 17+: metamorphic tests có thể lặp lại

### 17.1. Test exact retry, shuffle, revision và idempotency

Code sau có thể đặt thành file `PaymentMetamorphicChecks.java` cùng package với `PaymentFixtureTransformer` để chạy `main`; dùng Java 17 và standard library. Tất cả assertions dùng `check` chủ động, **không phụ thuộc cờ `-ea` của Java `assert`**.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;

public final class PaymentMetamorphicChecks {
    private PaymentMetamorphicChecks() {}

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void sameBusinessProjection(
            PaymentFixtureTransformer.Output first,
            PaymentFixtureTransformer.Output second,
            String testName) {
        check(first.accepted().equals(second.accepted()),
                testName + " changed accepted records");
        check(first.quarantined().equals(
                second.quarantined()),
                testName + " changed quarantine");
    }

    public static void main(String[] args) {
        List<PaymentFixtureTransformer.Raw> raw =
                PaymentFixtureTransformer.fixture();
        var base = PaymentFixtureTransformer.transform(raw);

        check(base.physicalReceipts() == 8,
                "Wrong physical receipt count");
        check(base.distinctEventVersions() == 7,
                "Wrong event version count");
        check(base.currentEventKeys() == 6,
                "Wrong current event count");
        check(base.accepted().size() == 4,
                "Wrong accepted count");
        check(base.quarantined().size() == 2,
                "Wrong quarantine count");
        check(base.exactRetryReceipts() == 1,
                "Wrong retry count");

        check(Collections.disjoint(
                    base.accepted().keySet(),
                    base.quarantined().keySet()),
                "Same event in two terminal routes");
        check(base.accepted().size()
                + base.quarantined().size()
                == base.currentEventKeys(),
                "Current events lost or multiplied");

        long vnd = base.accepted().values().stream()
                .filter(x -> "VND".equals(x.currency()))
                .mapToLong(
                    PaymentFixtureTransformer.Accepted::amountMinor)
                .sum();
        long usd = base.accepted().values().stream()
                .filter(x -> "USD".equals(x.currency()))
                .mapToLong(
                    PaymentFixtureTransformer.Accepted::amountMinor)
                .sum();
        check(vnd == 13000L && usd == 7200L,
                "Currency-specific amount mismatch");

        // MR1: permutation invariance under approved
        // revision/dedup semantics.
        List<PaymentFixtureTransformer.Raw> shuffled =
                new ArrayList<>(raw);
        Collections.shuffle(shuffled, new Random(37));
        var reorder = PaymentFixtureTransformer.transform(
                shuffled);
        sameBusinessProjection(base, reorder,
                "MR1_PERMUTATION");

        // MR2: an exact retry changes transport count,
        // not business current rows.
        PaymentFixtureTransformer.Raw old = raw.get(0);
        var retry = new PaymentFixtureTransformer.Raw(
                "r9", old.tenant(), old.source(),
                old.eventId(), old.revision(),
                old.operationType(), old.operationId(),
                old.amountMinor(), old.currency(),
                old.canonicalFingerprint(),
                old.businessDate(), old.sourceSnapshotId());
        List<PaymentFixtureTransformer.Raw> replay =
                new ArrayList<>(raw);
        replay.add(retry);
        var rerun = PaymentFixtureTransformer.transform(
                replay);
        sameBusinessProjection(base, rerun,
                "MR2_EXACT_RETRY");
        check(rerun.physicalReceipts() == 9,
                "Retry did not add a receipt");
        check(rerun.exactRetryReceipts() == 2,
                "Retry count must increase");

        // MR3: correction is NOT an exact retry:
        // authorized source revision 3 changes E104.
        var corrected = new PaymentFixtureTransformer.Raw(
                "r10","A","PAYMENT_GATEWAY_A",
                "E104",3,"CAPTURE","OP104",
                7500L,"USD","F104-R3",
                old.businessDate(),
                old.sourceSnapshotId());
        List<PaymentFixtureTransformer.Raw> newRevision =
                new ArrayList<>(raw);
        newRevision.add(corrected);
        var next = PaymentFixtureTransformer.transform(
                newRevision);
        var key = new PaymentFixtureTransformer.EventKey(
                "A","PAYMENT_GATEWAY_A","E104");
        check(next.accepted().get(key).revision() == 3,
                "Correction revision was ignored");
        check(next.accepted().get(key).amountMinor() == 7500L,
                "Correction amount was ignored");
        check(!base.accepted().equals(next.accepted()),
                "Correction should change current output");

        // MR4: same event/revision but different payload
        // must NOT silently choose a winner.
        List<PaymentFixtureTransformer.Raw> conflicting =
                new ArrayList<>(raw);
        conflicting.add(
            new PaymentFixtureTransformer.Raw(
                "r11","A","PAYMENT_GATEWAY_A",
                "E100",1,"CAPTURE","OP100",
                12000L,"VND","F100-CONFLICT",
                old.businessDate(),old.sourceSnapshotId()));
        boolean foundConflict = false;
        try {
            PaymentFixtureTransformer.transform(conflicting);
        } catch (IllegalStateException e) {
            foundConflict = e.getMessage().startsWith(
                    "KEY_PAYLOAD_CONFLICT:");
        }
        check(foundConflict,
                "Same revision payload conflict was hidden");
        System.out.println(
                "Fixture + four metamorphic checks passed");
    }
}
~~~

**Lưu ý:**

- `Collections.shuffle(...,new Random(37))` tạo phép hoán vị có seed cố định; không làm test phụ thuộc vào thứ tự `HashMap` vì so `Map.equals` theo khóa/giá trị.
- `sameBusinessProjection` cố tình bỏ qua physical count: exact retry **phải** làm số receipts tăng.
- Correction E104 rev3 **phải làm output thay đổi**, không được dùng quan hệ “output bất biến” của exact retry.
- Conflict same key/revision phải được **báo lỗi/hộp cách ly**, không bị `MAX(updated_at)` chọn tùy ý.
- `main` không chạm Kafka/database; đây là **property check trên pure reference model**, không bảo đảm external side-effect idempotency.

### 17.2. Phép chuẩn hóa có tính lũy đẳng

Một canonicalizer của mã tiền tệ có thể định nghĩa:

~~~java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

public final class CurrencyNormalizer {
    private CurrencyNormalizer() {}

    public static String normalize(String raw) {
        Objects.requireNonNull(raw);
        String nfc = Normalizer.normalize(
                raw, Normalizer.Form.NFC);
        return nfc.strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        String first = normalize(" vnd ");
        String second = normalize(first);
        if (!first.equals("VND")
                || !first.equals(second)) {
            throw new AssertionError(
                    "Normalization idempotence failed");
        }
        // Chỉ canonicalize hình thức; kiểm currency domain
        // trong rule riêng (VND/USD/... theo contract).
    }
}
~~~

**Giới hạn:** phép chuẩn hóa chữ hoa/trim chỉ an toàn nếu **source contract** quy định mã currency không phân biệt hoa thường/whitespace. Với tên người, tên pháp lý hoặc mã ID case-sensitive, thao tác như vậy có thể làm sai dữ liệu. `normalize(normalize(x))=normalize(x)` là điều kiện cần nhưng **không đủ** để chứng minh canonicalizer đúng: hàm luôn trả chuỗi rỗng cũng lũy đẳng nhưng phá hủy thông tin.

### 17.3. Property-based testing: sinh nhiều case, không chỉ một fixture

Thay vì chỉ dùng ba case cố định, có thể sinh nhiều inputs **trong một miền được định nghĩa**:

~~~text
Generator preconditions:
  tenant/source/event_id nonempty
  source revision >= 1
  unique logical key per generated new event
  exact retry giữ nguyên semantic fields
  currency thuộc allowed set cho valid cases
  operation amount theo type
  source snapshot cố định

For each generated fixture:
  base = T(input)
  permuted = T(shuffle(input))
  duplicated = T(input + exact_retry(one event))

Assertions:
  base.accepted == permuted.accepted
  base.quarantine == permuted.quarantine
  base.accepted == duplicated.accepted
  base.quarantine == duplicated.quarantine
  duplicated.physicalReceipts = base.physicalReceipts+1
  distinct event keys unaffected
~~~

**Bắt buộc lưu random seed và shrinking/minimal counterexample** để tái lập khi test fail. Một generator chỉ sinh các case “đẹp” có thể bỏ sót NULL/missing/cross-tenant/revision-conflict; cần generators riêng cho **invalid/edge cases** thay vì vô tình vi phạm precondition của quan hệ đang test.

### 17.4. Java công thức kiểm bag equality

Nếu output cần bảo toàn multiplicity, không dùng `Set.equals`. Có thể tính histogram:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class BagAssertions {
    private BagAssertions() {}

    public static <T> Map<T, Long> frequencies(
            List<T> values) {
        Map<T, Long> counts = new HashMap<>();
        for (T value : values) {
            if (value == null) {
                throw new IllegalArgumentException(
                        "BAG_NULL_KEY");
            }
            counts.merge(value, 1L, Math::addExact);
        }
        return Map.copyOf(counts);
    }

    public static <T> void requireSameBag(
            List<T> expected, List<T> observed) {
        if (!frequencies(expected).equals(
                frequencies(observed))) {
            throw new AssertionError(
                    "BAG_MULTIPLICITY_MISMATCH");
        }
    }
}
~~~

Đoạn helper này có thể dùng cho **một phép biến đổi yêu cầu bag equality**, không dùng để kiểm dedup/aggregate mà multiplicity đầu ra dự kiến khác đầu vào. Vì `Map.copyOf` không hỗ trợ null keys, code **từ chối explicit NULL** bằng `BAG_NULL_KEY`; với dữ liệu thật cần phân biệt **identity missing/invalid** và một phép so bag cho phép NULL theo contract, không tự ép NULL thành chuỗi giả.

## 18. Thiết kế test theo sáu chiều chất lượng dữ liệu

Một biến đổi có thể đạt mọi kiểm thử schema/format nhưng vẫn thất bại về correctness, completeness hoặc timeliness. Khi thiết kế bộ quan hệ đầu vào–đầu ra, hãy gắn mỗi quan hệ với **chiều chất lượng, mức ảnh hưởng và nguồn bằng chứng**.

| Chiều | Quan hệ cần kiểm | Ví dụ |
| --- | --- | --- |
| **Đầy đủ** | Mọi eligible key của source snapshot có đủ đường đi đến accepted hoặc authorized quarantine/reject. | `E105` thiếu currency được cách ly, không biến mất. |
| **Hợp lệ** | Output có đúng data types, enum/domains và structure constraints. | CAPTURE amount > 0, currency supported. |
| **Chính xác** | Per-key canonical values/sums đối chiếu nguồn có thẩm quyền. | E104 rev2 = 7.200 USD; VND sum = 13.000. |
| **Nhất quán** | Foreign keys, temporal validity, header–line totals và cross-asset snapshots. | Order–customer join không nhân hoặc rớt keys. |
| **Duy nhất** | Output identity unique, exact retries không tạo business rows/effects mới. | r1/r2 → một E100 current. |
| **Kịp thời** | Event time, ready time và window deadline tuân theo policy, không bị backfill sửa giả. | Late parent hoặc settlement correction có restatement. |

### 18.1. Phân tách kiểm record và kiểm tập dữ liệu

**Record-level assertions:** amount positive, currency not null, revision selected, customer valid at as-of, same-key fields preserved.

**Dataset-level assertions:** expected source coverage, missing/extra keys, uniqueness, total amount by currency, aggregate fanout, lateness distribution, quarantine backlog.

**Pipeline-level assertions:** input snapshot commit, mandatory checks complete, idempotent publish, no duplicate side effects, privacy suppression và khả năng rollback.

Một record-level test PASS trên toàn bộ **records đã nhận** không phát hiện nguồn BANK_SETTLEMENT **mất hoàn toàn**; cần required-source registry/manifest độc lập và scope calendar.

### 18.2. Mẫu số phải được định nghĩa theo nguồn kỳ vọng

Giả sử source manifest kỳ vọng 10.000 payment IDs; pipeline thấy 9.900 IDs. Có 100 exact retry receipts và 50 quarantined current events.

~~~text
expected logical IDs       = 10,000
observed distinct IDs      =  9,900
physical receipts          = 10,000
quarantined current IDs    =     50
accepted current IDs       =  9,850
missing logical IDs        =    100
keyset coverage            =  99.00%
usable coverage            =  98.50%
~~~

**Đừng dùng physical_receipts/expected_ids = 100%** rồi kết luận đã đủ. Exact retries không thể thay expected IDs thiếu. Nếu source expected manifest chưa có hoặc pending, mẫu số **không đáng tin** → `INCOMPLETE_EXPECTATION/UNKNOWN` thay vì đặt denominator=observed để rate đạt 100%.

### 18.3. Độ chính xác của quan hệ không được che bằng điểm tổng

Một product có 99,99% records accepted nhưng **một confirmed duplicate payment capture** vẫn có thể bị hard gate chặn. Chỉ số score/weighted average không thay thế:

- Critical per-operation uniqueness.
- Source snapshot completeness.
- Mandatory checker result coverage.
- Approved privacy/consent restrictions.
- Publish/side-effect idempotency.

## 19. Hệ thống kết quả kiểm thử có ba trạng thái đo và quyết định cuối

### 19.1. Không gọi tất cả ngoại lệ là data FAIL

| Trường hợp | Measurement state | Outcome | Release |
| --- | --- | --- | --- |
| So keyset xong, không có missing/extra. | COMPLETE | PASS | Có điều kiện, phụ thuộc các gates khác. |
| Keyset sai, evidence source authoritative đầy đủ. | COMPLETE | FAIL | Không khi rule bắt buộc. |
| Expected manifest chưa final. | PENDING | UNKNOWN | Không chốt. |
| Database checker timeout. | CHECK_ERROR | UNKNOWN | Không đối với mandatory rule. |
| Oracle/reference snapshot thiếu. | CHECK_ERROR hoặc UNVERIFIABLE | UNKNOWN | Không suy PASS. |
| Test bị dừng sau phát hiện missing key chắc chắn. | PARTIAL_WITH_CONFIRMED_VIOLATION | FAIL cho vi phạm đã thấy. | Không; full profile chưa hoàn tất. |
| Rule không áp dụng theo business condition đã chứng minh. | COMPLETE | NOT_APPLICABLE | Theo policy; không dùng bừa để né rule. |
| Input bị suppression theo governance. | COMPLETE for privacy decision | SUPPRESSED | Không sử dụng, dù data checks khác PASS. |

**Measurement state khác data quality decision.** Một limit violation có thể được xác nhận sớm dù profile bị cắt; một checker outage không chứng minh dữ liệu sai. Để so kết quả giữa hai runs, cần cùng policy/source snapshot hoặc ghi rõ thay đổi trong baseline.

### 19.2. Bằng chứng cho một phép test thất bại

~~~json
{
  "testCaseId": "DQ-TRANSFORM-PERKEY-001",
  "testRunId": "test-run-20261210-01",
  "assetId": "payment_settlement_daily",
  "tenantId": "A",
  "sourceSystem": "PAYMENT_GATEWAY_A",
  "businessDate": "2026-12-09",
  "inputSnapshotId": "PAY-SNAP-09",
  "outputSnapshotId": "CURATED-SNAP-09-v2",
  "transformationVersion": "payment-etl/2.4",
  "rulePolicyVersion": "DQ-PAY-v3",
  "oracleVersion": "oracle-pay/1",
  "expectedGrain": "(tenant,source,event_id)",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "PER_KEY_AMOUNT_MISMATCH",
  "eventRef": "secure-ref:events/E100",
  "expectedAmountMinor": 10000,
  "observedAmountMinor": 9900,
  "currency": "VND",
  "evidenceRef": "secure-ref:evidence/run01/E100",
  "evaluatedAt": "2026-12-10T04:30:00Z"
}
~~~

**Chỉ là dữ liệu mẫu**. Tránh đưa PII/payment secrets/raw payload trong audit event hoặc metrics. `eventRef` phải là opaque identifier có phân quyền; source và output snapshots phải bất biến/as-of có thể truy nguyên.

### 19.3. Kết quả thử nghiệm phải phân biệt defects và check executions

Một event bị 3 rule FAIL có thể tạo:

~~~text
logical failed events = 1
rule failures         = 3
test executions       = 3
~~~

Đừng báo “3 sự kiện sai” nếu chỉ có 1 event. Khi rerun một test 10 lần, attempts tăng nhưng business invalid logical keys không được nhân 10. Dashboard nên có:

~~~text
expected_rule_executions
completed_rule_executions
failed_rule_executions
check_error_rule_executions
distinct_affected_business_keys
distinct_quarantine_cases
retry_attempts
source_manifest_coverage
~~~

### 19.4. Gate theo mandatory checks và source readiness

Để publish một data product, ít nhất cần xác nhận:

1. Expected source registry/manifest của các nguồn bắt buộc có đủ bằng chứng.
2. Input/output snapshots và transformation versions đã chốt.
3. Expected mandatory rules có đủ **results**, không bị thiếu do checker không chạy.
4. Không có confirmed hard-gate violations chưa xử lý.
5. Số lượng và giá trị được đối soát theo đúng grain, currency, thời gian và usage.
6. Invalid records có đường xử lý với evidence; không bị drop silent.
7. Privacy/consent/suppression không chặn.
8. Publication và external business effects có idempotency/transaction protocol được kiểm.

Nếu một mandatory oracle không thể chạy, verdict phải là `RELEASE_BLOCKED_CHECK_ERROR` hoặc `INCOMPLETE_VERIFICATION`; không dùng tổng số PASS của các rules còn lại để cho xuất bản.

## 20. Tích hợp kiểm thử trong CI, batch và streaming

### 20.1. Pyramid kiểm thử theo chi phí

| Tầng | Thời điểm | Thực hành | Mục tiêu |
| --- | --- | --- | --- |
| Unit/golden fixture | Mỗi commit | Java pure function, vài chục–trăm cases. | Sửa bug logic và contract. |
| Property/metamorphic | CI thường xuyên | Random seeds, shuffle/retry/partition transformations. | Bắt edge cases không liệt kê hết. |
| Integration SQL | Build/staging | PostgreSQL schema, joins, dedupe, queries. | Bắt lỗi dialect/constraints/snapshot. |
| Pipeline smoke | Sau deploy | Bounded test source event và output/hold. | Bắt config/topic/schema mismatch. |
| Batch reconciliation | Mỗi batch | Required manifest, source keyset và control totals. | Chốt completeness/accuracy trước publish. |
| Stream verification | Window/epoch checkpoint | Dedup, watermark, late events, offset/source coverage. | Đảm bảo trạng thái luồng đáng tin. |
| Production monitoring | Liên tục | DQ rule coverage, drift, incidents, side effects. | Nhận biết sự cố sau release. |

**CI PASS không chứng minh production data đầy đủ.** Test code đúng trên fixtures nhưng nguồn thật bị mất hoàn toàn vẫn cần source manifests/heartbeats để nhận biết.

### 20.2. Phân biệt test determinism với chạy thực tế

Khi chạy metamorphic tests:

- Pin transformation build, rule policy, reference snapshot, timezone, locale, seed.
- Không dùng `now()`, `random()` không seed, network current state hoặc implicit ORDER BY trong pure reference test.
- Nếu business logic phụ thuộc thời gian, **inject clock** và chạy test với hai thời điểm có ý nghĩa.
- Với CDC/event-time windows, test riêng **đúng hạn**, **late within grace**, **late beyond deadline**.
- Với concurrent streaming sinks, chạy integration test redelivery/race/idempotency, không chỉ function equality.
- Ghi input fingerprint và minimal counterexample để tái lập.

### 20.3. Bộ mutation tests đo chất lượng test suite

Một test đáng tin phải **FAIL khi cố tình tạo bug phù hợp**:

| Mutation giả lập | Test nào phải bắt? |
| --- | --- |
| Bỏ E104, thêm X999 để count giữ nguyên. | Keyset missing/extra. |
| E100 amount −100 và E102 amount +100. | Per-key amount correctness. |
| Emit E100 hai lần sau source retry. | Output uniqueness, business operation dedupe. |
| Chọn E104 revision1 thay revision2. | Source revision selection. |
| Bỏ tenant khỏi customer join. | Join fanout/cross-tenant isolation. |
| Chuyển E105 thiếu currency sang ACCEPT. | Domain validity và decision partition. |
| Drop E103 không quarantine. | Decision coverage. |
| Set all check errors to PASS. | Mandatory evaluation/measurement coverage. |
| Gán output current timestamp làm event time. | Event-time/timeliness assertions. |
| Tắt suppression rule trong replay. | Privacy/permission gate. |
| Cho source snapshot mới update giữa hai queries. | Snapshot/version consistency. |
| Gọi external capture bằng token mới mỗi retry. | Business operation ledger/integration test. |

Mutation tests giúp đánh giá liệu test suite có **nhạy với lỗi cần ngăn** hay không. Một test chỉ kiểm `COUNT(output)>0` sẽ không bắt phần lớn các mutations trên.

### 20.4. Không dùng “nhiều test” để che oracle yếu

10.000 random cases cùng kiểm `output_count≥0` ít giá trị hơn một test golden per-key đầy đủ. Khi xây test suite:

1. Viết **hợp đồng data transformation** trước.
2. Chọn **identity grain** và expected source.
3. Chọn quan hệ mạnh nhất hợp lệ: per-key > keyset > count, khi có căn cứ.
4. Thêm metamorphic relations có preconditions.
5. Thêm negative tests và error-state tests.
6. Kiểm observability/side effects và full source completeness.
7. Tìm mutation nào **không bị bắt** để cải thiện suite.

## 21. Quản lý snapshots, time và chính sách trong kiểm thử lại

### 21.1. Source snapshot thay đổi hợp lệ

Nếu nguồn sửa E104 từ 7.200 USD ở revision2 thành 7.500 USD ở revision3, so raw output v2 với expected v3 sẽ báo mismatch dù implementation v2 **đúng tại thời điểm v2**. Cần:

~~~text
verification_v2:
  input_snapshot = PAY-SNAP-09
  expected_current E104 revision 2, USD 7200
  output_snapshot = CURATED-v2

verification_v3:
  input_snapshot = PAY-SNAP-10
  expected_current E104 revision 3, USD 7500
  output_snapshot = CURATED-v3
~~~

Không sửa expected fixture lịch sử trong im lặng; lưu **new version** và liên kết correction provenance.

### 21.2. Rule threshold thay đổi

Một policy mới có thể cho phép currency token chuẩn hóa `" vnd "` thành VND, trong khi policy cũ từ chối. Nếu số rejected giảm sau deploy, chưa chắc dữ liệu nguồn **đã tốt hơn**; có thể chỉ vì **policy drift**.

So sánh theo một trong hai cách:

- **Re-score cùng input snapshot bằng hai policy versions** rồi ghi rõ policy effect.
- **Giữ một policy version cố định** để so hai source snapshots và ghi rõ data effect.

Không trừ hai tỷ lệ có denominator, rules và source scope khác nhau rồi khẳng định improvement.

### 21.3. Late backfill và historical SLA

Một payment chưa sẵn sàng trước deadline ngày 09/12 nhưng được backfill ngày 11/12:

~~~text
event_time              = 2026-12-09 23:59 +07:00
business_deadline        = 2026-12-10 08:00 +07:00
historical_as_of         = 2026-12-10 08:00 +07:00
old_ready               = false
backfill_ready_at        = 2026-12-11 09:00 +07:00
new_current_usable       = true
historical_SLA_on_time   = false (unchanged)
~~~

**Đầy đủ hiện tại** có thể được khôi phục mà **tính kịp thời lịch sử** vẫn FAIL. Không lấy `source_event_time` làm `ready_at` và không tính một correction hôm sau là đã ready hôm trước.

### 21.4. Replay cần test both data state và effect ledger

Nếu transformation chỉ ghi curated table, row output equality sau replay có thể đúng. Nhưng nếu pipeline cũng gửi email, tạo payment hoặc thông báo downstream, cần:

~~~text
logical_event_id/revision stable
business_operation_id stable
transactional inbox/outbox or equivalent reliable handoff
provider idempotency token and reconciliation
effect_history_count per business operation
no silent retry of UNKNOWN_EFFECT
~~~

Kafka transaction cho output Kafka và consumer offsets **không tự bảo đảm** PostgreSQL và external payment API atomic trong cùng transaction. Business operation uniqueness phải được kiểm ở hệ thống side effect thích hợp.

## 22. PostgreSQL: kiểm mọi mandatory test đã chạy

### 22.1. Bắt đầu từ expected rule registry, không bắt đầu từ các dòng PASS

~~~sql
WITH expected_rules(
    asset_id, policy_version, rule_id, mandatory
) AS (
    VALUES
        ('payments','DQ-PAY-v3','SOURCE_MANIFEST',TRUE),
        ('payments','DQ-PAY-v3','KEYSET',TRUE),
        ('payments','DQ-PAY-v3','PER_KEY_AMOUNT',TRUE),
        ('payments','DQ-PAY-v3','CURRENCY_TOTAL',TRUE),
        ('payments','DQ-PAY-v3','OPTIONAL_NOTE',FALSE)
),
observed_results(
    asset_id, policy_version, rule_id,
    measurement_state, outcome
) AS (
    VALUES
        ('payments','DQ-PAY-v3','SOURCE_MANIFEST',
         'COMPLETE','PASS'),
        ('payments','DQ-PAY-v3','KEYSET',
         'COMPLETE','PASS'),
        ('payments','DQ-PAY-v3','PER_KEY_AMOUNT',
         'CHECK_ERROR','UNKNOWN'),
        ('payments','DQ-PAY-v3','OPTIONAL_NOTE',
         'COMPLETE','PASS')
)
SELECT
    e.asset_id, e.policy_version, e.rule_id,
    COALESCE(o.measurement_state, 'MISSING_RESULT')
        AS measurement_state,
    COALESCE(o.outcome, 'UNKNOWN') AS outcome,
    CASE
        WHEN o.rule_id IS NULL THEN 'MISSING_RESULT'
        WHEN o.measurement_state <> 'COMPLETE'
            THEN 'INCOMPLETE_CHECK'
        WHEN o.outcome <> 'PASS'
            THEN 'NON_PASS_OUTCOME'
        ELSE 'VERIFIED_PASS'
    END AS verification_state
FROM expected_rules AS e
LEFT JOIN observed_results AS o
  ON o.asset_id = e.asset_id
 AND o.policy_version = e.policy_version
 AND o.rule_id = e.rule_id
WHERE e.mandatory = TRUE
ORDER BY e.rule_id;
~~~

Kết quả:

~~~text
SOURCE_MANIFEST  COMPLETE     PASS       VERIFIED_PASS
KEYSET           COMPLETE     PASS       VERIFIED_PASS
PER_KEY_AMOUNT   CHECK_ERROR  UNKNOWN    INCOMPLETE_CHECK
CURRENCY_TOTAL   MISSING_RESULT UNKNOWN  MISSING_RESULT
~~~

**Không được release** dù hai rules khác đã PASS. `CHECK_ERROR` không phải confirmed data FAIL, nhưng một mandatory checker chưa hoàn tất không cho phép kết luận `all_tests_passed`.

### 22.2. Phải giữ cả nguồn và intended usage

Rule `OPTIONAL_NOTE` có thể optional ở exploratory analytics nhưng mandatory ở một contract khác; `PER_KEY_AMOUNT` có thể critical ở settlement. Production registry nên có:

~~~text
tenant / source / asset / intended_usage
policy_version / effective_from / rule_id
mandatory / severity / hard_gate
applicability_condition / allowed_NA
reference_snapshot_dependency
expected_result_count / timeout_policy
owner / approval / evidence requirements
~~~

Không lấy policy theo thời điểm **job chạy lại** rồi giả định đó là policy đã áp khi dữ liệu được phát hành hôm trước. Giữ **policy version và as-of** để tái lập.

### 22.3. Một test trả FAIL sớm vẫn phải ghi profile partial

Nếu SQL scan 1 triệu current IDs và tìm thấy conflict key ở dòng 100, test có thể **dừng sớm để chặn release**. Kết luận `KEY_PAYLOAD_CONFLICT=FAIL` có căn cứ, nhưng:

~~~text
measurement_state = PARTIAL_WITH_CONFIRMED_FAIL
first_failure_key = secure-ref:key/E100
processed_rows = 100
source_total_rows = UNKNOWN/manifest-based
all_conflicts_enumerated = false
~~~

Không ghi `conflict_count=1` như tổng confirmed conflicts của cả 1 triệu IDs nếu chỉ quan sát một conflict. Báo `observed_at_least_1` và tạo full scan/incident triage khi có tài nguyên và quyền.

## 23. SQL: phát hiện nguồn im lặng mà test trên records không thấy

Giả sử report cần dữ liệu từ `PAYMENT_GATEWAY_A` và `BANK_SETTLEMENT`, nhưng raw fixture chỉ có gateway:

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09'),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09')
),
receipt_sources AS (
    SELECT
        tenant_id, source_system, business_date,
        COUNT(*) AS physical_receipts
    FROM dq_fixture_raw
    GROUP BY tenant_id, source_system, business_date
)
SELECT
    e.tenant_id, e.source_system,
    e.business_date,
    COALESCE(o.physical_receipts, 0)
        AS observed_physical_receipts,
    CASE
        WHEN o.tenant_id IS NULL
            THEN 'NO_RECEIPTS_NEEDS_MANIFEST'
        ELSE 'RECEIPTS_SEEN_NEEDS_COMPLETENESS_CHECK'
    END AS preliminary_state
FROM required_sources AS e
LEFT JOIN receipt_sources AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date;
~~~

Kết quả `BANK_SETTLEMENT` là `NO_RECEIPTS_NEEDS_MANIFEST`, **không tự là “nguồn sai”**. Nếu nguồn có manifest `COMPLETE`, expected count=0 và output rỗng, đó có thể là `COMPLETE_ZERO` hợp lệ. Nếu không có manifest hoặc chưa đủ watermark, trạng thái là **MISSING_MANIFEST/PENDING/UNKNOWN** theo contract, không là 100% completeness.

Một external source có thể gửi events thuộc business date 09/12 vào ngày 10/12; đừng chỉ GROUP BY `ingested_at::date` để xác định completeness business period. Cần **business event time** và expected scope từ source.

## 24. Metrics và dashboard dành riêng cho transformation testing

| Metric | Tử số/mẫu số/đơn vị | Bẫy |
| --- | --- | --- |
| `expected_source_count` | Required source scopes trong registry. | Source vắng mặt không có row raw. |
| `source_manifest_verified_count` | Required sources có manifest COMPLETE được đối soát. | Có receipts không chứng minh COMPLETE. |
| `physical_receipts` | Số transport receipts. | Retries ≠ business events. |
| `distinct_source_event_versions` | Distinct (tenant,source,event,revision). | Current event có thể ít hơn vì corrections. |
| `current_logical_event_count` | Distinct current keys. | Không thay business operation count. |
| `accepted_event_count` | Current event keys ở curated. | Có thể tăng vì source correction, không chỉ load. |
| `quarantine_event_count` | Distinct cases/events theo policy. | Một event có nhiều findings. |
| `missing_current_key_count` | \(|E\setminus O|\) theo expected contract. | Không có expected baseline thì UNKNOWN. |
| `extra_current_key_count` | \(|O\setminus E|\). | Có thể do scope/tenant sai. |
| `duplicate_current_key_count` | Keys có multiplicity>1. | Không dùng total row count che duplicates. |
| `per_key_mismatch_count` | Matched keys có field mismatch. | Aggregate sums có thể khớp dù per-key sai. |
| `total_delta_by_currency` | Observed−expected minor units theo currency/scope. | Không cộng USD+VND. |
| `mandatory_check_coverage` | Completed mandatory executions / expected executions. | Checker outage làm tỷ lệ FAIL giả giảm. |
| `metamorphic_relation_pass_rate` | Relations hoàn tất PASS / relations hoàn tất và có preconditions. | Exclude UNKNOWN nhưng vẫn phải báo số UNKNOWN. |
| `mutation_kill_rate` | Mutants phù hợp bị test bắt / mutants phù hợp đã chạy. | Mutant tương đương không phải bug bị bỏ. |
| `replay_duplicate_effects` | Confirmed business operations có side effects lặp. | Cần provider/ledger evidence. |
| `current_snapshot_skew_count` | So sánh input/reference/output lệch as-of. | Có thể tạo false mismatch. |
| `release_blocked_count` | Outputs bị chặn bởi mandatory/critical gates. | PASS score không thay hard gate. |
| `historical_sla_breaches` | Events chưa ready trước deadline lịch sử. | Backfill muộn không được sửa giả. |

### 24.1. Nêu đơn vị khi phát biểu “tỷ lệ lỗi”

Giả sử 10.000 business events được kỳ vọng, chỉ 9.800 được quan sát; 50 event được quarantine và 20 checker errors:

~~~text
keyset_coverage = 9,800 / 10,000 = 98%
observed_quarantine_rate = 50 / 9,800 ~ 0.510%
checker_error_events = 20
source completeness = depends on manifest/source registry
~~~

Không cộng 20 checker errors vào **confirmed invalid**; cũng không gọi 50/9.800 là tỷ lệ trên toàn bộ **expected** nếu mục tiêu quan sát eligible events. Các tỷ lệ phải có **as-of, policy, denominator grain, coverage state**.

### 24.2. Dashboard tốt phải cho xem nguyên nhân mismatch

Một `DATA_QUALITY` dashboard nên phân đoạn:

~~~text
asset_id / intended_usage / tenant / source
business_date / input_snapshot_id / output_snapshot_id
transformation_version / policy_version / oracle_version
reference_snapshot_id / canonicalization_version
comparison_type / failure_reason_code / severity
measurement_state / outcome / profile_complete
expected_count / observed_count / missing / extra
currency / amount_type / control_total_delta
error_owner / incident_id / remediation_state
~~~

Không hiển thị raw customer PII hoặc payment secrets trong metric labels. Có thể liên kết tới **opaque evidence refs** được bảo vệ và ghi lịch sử người truy cập.

## 25. Lỗi thiết kế kiểm thử thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm schema valid. | Không bắt mất key/amount sai. | Keyset, values, aggregate và business gates. |
| Chỉ kiểm source row count = output row count. | Dedupe/filter/join có thể đổi số dòng đúng. | Quan hệ theo operation/grain. |
| Count expected=observed nên PASS. | Missing và extra có thể triệt tiêu. | So set hai chiều và duplicates. |
| Chỉ so aggregate sum. | Sai lệch +100 và −100 triệt tiêu. | So per-key và group/snapshot. |
| Dùng `DISTINCT` trước mọi kiểm. | Che multiplicity và source conflict. | Đếm raw/versions/canonical duplicates trước. |
| Dùng `EXCEPT` rồi coi đã kiểm bag. | `EXCEPT` bỏ multiplicity. | Group multiplicity/`EXCEPT ALL` khi thích hợp. |
| Chọn winner bằng last-arrival. | Ingest order không nhất thiết là source authority. | Revision/valid-time/precedence có kiểm. |
| Shuffle test trên logic có arrival-order contract. | Precondition không đúng. | Test ordering semantics, không ép invariance. |
| Split partitions rồi dedupe từng partition và chỉ concat. | Global same-key duplicates/revisions bị nhân. | Merge state theo global business key. |
| Dùng source_current làm oracle trong khi output build từ source_current cùng bug. | Oracle circular, false PASS. | Reference independent hoặc fixture được duyệt. |
| So hai runs có policy/source snapshot khác mà không ghi version. | False regression/improvement. | Pin baseline hoặc re-score. |
| INNER JOIN expected–actual rồi so fields. | Missing keys biến mất khỏi join. | FULL OUTER/anti-join + field compare. |
| SQL `NOT IN` với nullable key. | NULL làm UNKNOWN, che missing. | NOT EXISTS và invalid identity rule. |
| NULL amount bị `COALESCE(...,0)`. | Unknown biến thành zero chính xác giả. | Nullable outcome và UNKNOWN. |
| Gộp các currencies. | Tổng không có ý nghĩa. | Partition by currency và FX policy. |
| Dùng floating-point equality cho amount có rounding. | Có thể false fail hoặc false pass. | NUMERIC/minor units, rounding/tolerance approved. |
| Skip checked rules khi đã có một FAIL, rồi báo 100% rule coverage. | Che CHECK_ERROR/missing result. | Expected rule registry và partial state. |
| Checker timeout được coi như data FAIL. | Mất phân biệt giá trị sai và không đo được. | CHECK_ERROR/HOLD riêng. |
| Không quan sát source hoàn toàn vắng mặt. | Không có row để test. | Required-source manifests/heartbeats. |
| Metamorphic test chỉ so số rows. | Duplicate/amount mismatch có thể vẫn cùng count. | So canonical business projection. |
| Random generator không lưu seed. | Không tái lập khi fail. | Seed và minimal counterexample. |
| Dựa vào SQL implicit row order. | Query không ORDER BY không ổn định. | So set/map, sort khi contract cần. |
| Coi rerun result equality là no double-charge proof. | Side effects bên ngoài có thể lặp. | Operation ledger/provider reconciliation. |
| Test chạy production mutation làm thay đổi real payment. | Nguy cơ gây thiệt hại thật. | Staging/isolated test fixtures và mocks. |
| Đổi policy để làm test PASS mà không review. | Che lỗi nguồn. | Version/approval, so data effect và policy effect. |
| Delete quarantine case sau correction. | Mất audit và reason tại thời điểm cũ. | New evaluation/decision version; retention có kiểm. |
| Source erasure bị bỏ qua khi replay. | Dữ liệu cấm tái xuất hiện. | Privacy/suppression gate trước reprocess/publish. |
| CI tests được coi là production DQ clearance. | Nguồn thật/manifest có thể thiếu. | Run-time reconciliation + release gates. |

## 26. Một quy trình thiết kế quan hệ từng bước

### Bước 1: Viết business contract bằng câu có thể kiểm

Ví dụ:

> “Mỗi logical payment current hợp lệ phải xuất hiện đúng một lần ở settlement output; đúng revision được nguồn chấp nhận; amount/currency bằng dữ liệu authoritative; mỗi record không hợp lệ có một case cách ly và bằng chứng.”

### Bước 2: Định nghĩa định danh và phạm vi

~~~text
identity = tenant + source + event_id
revision = source-authorized source_revision
period = business_date per source contract
snapshot = source manifest and immutable input ID
usage = settlement_daily
~~~

Không viết test khi chưa xác định liệu source event ID có duy nhất giữa tenants và revisions hay không.

### Bước 3: Tách transform mapping và allowed loss/expansion

| Operation | Allowed change | Không được xảy ra |
| --- | --- | --- |
| Normalize | Case/spacing theo contract, canonical value. | Hợp nhất hai IDs khác nghĩa. |
| Filter | Loại theo predicate rõ; audit nếu cần. | Drop eligible key. |
| Dedup | Collapse exact retries. | Collapse independent events. |
| Latest revision | Giữ current winner; history riêng. | Overwrite revision mới bằng cũ. |
| Join many-to-one | Enrich mỗi row một customer. | Fanout hoặc mất rows không được policy. |
| Aggregate | Grouped counts/sums đúng grain. | Double-count, cross-currency sum. |
| Quarantine | Tách invalid có reason/evidence. | Event biến mất hoặc xuất ở cả hai routes. |

### Bước 4: Chọn oracle mạnh nhất có thể

Nếu có independent expected values, dùng **per-key equality**. Nếu chỉ có source manifest và mapping semantics, dùng keyset, multiplicity, control totals. Nếu không biết expected output chính xác, bổ sung metamorphic relation; **không nói đó là proof tuyệt đối**.

### Bước 5: Viết preconditions và mutation

Ví dụ “thêm exact retry không đổi output”:

~~~text
Preconditions:
  event key/revision/fingerprint giống hệt
  same source snapshot/policy
  no new business operation introduced
  sink supports dedup/idempotent business identity

Input mutation:
  add new receipt with same logical event version

Expected:
  physical count +1
  current business projection unchanged
  quarantine cases unchanged
  no new external business effects
~~~

### Bước 6: Chạy theo nhiều tầng

Unit → property → SQL integration → pipeline integration → production snapshot reconciliation. Khi test fail, lưu **first mismatch key**, count of missing/extra, source/output snapshot, rule/version và owner.

### Bước 7: Chỉ publish khi mandatory verification đủ

Nếu checker error hoặc source manifest missing, verdict phải là **INCOMPLETE/RELEASE_BLOCKED**, không sửa thành PASS hoặc loại tests khỏi mẫu số. Với critical side effects, cần additional source/operation evidence trước release.

## 27. Bộ ca kiểm thử ranh giới

Các ca dưới đây nên được thực hiện ở các tầng thích hợp: **unit/pure function**, **SQL integration**, **pipeline retry/replay**, và **reconciliation với expected source snapshot**. Không chỉ assert một job chạy xong với exit code 0. Mỗi ca cần ghi **expected/actual grain, snapshot, rule version, precondition và reason code khi FAIL**.

| Ca | Tình huống / input mutation | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | Fixture payment có 8 receipts, một retry, E104 rev2. | 7 source event versions, 6 current IDs, 4 accepted, 2 quarantine. |
| **T02** | Thêm exact retry E100/r1 ở receipt ID mới. | Physical count +1, logical accepted/quarantine không đổi. |
| **T03** | Thêm 100 exact retries của một event. | Dedupe theo event/revision; không 100 business effects. |
| **T04** | E100/r1 trùng key nhưng amount/fingerprint khác. | KEY_PAYLOAD_CONFLICT; không chọn winner tùy ý. |
| **T05** | E104 revision3 amount 7.500 USD có thẩm quyền. | Current E104 chọn rev3 và amount 7.500; history giữ rev1/2. |
| **T06** | Backfill revision1 sau khi current đã là rev3. | Current không bị overwrite lùi. |
| **T07** | Source event ID NULL hoặc rỗng. | INVALID_IDENTITY/hold/quarantine, không gộp mọi NULL thành một event. |
| **T08** | Tenant A và B có cùng event ID. | Namespace tách; không false dedupe hoặc cross-tenant join. |
| **T09** | Expected source snapshot S1, observed output từ S2. | INVALID_CONTEXT; không so dữ liệu như cùng baseline. |
| **T10** | Business date của output sai dù event ID đúng. | Per-key/scope mismatch. |
| **T11** | E103 CAPTURE amount0 được đưa vào accepted. | Non-positive capture validity FAIL. |
| **T12** | E105 missing currency bị drop không quarantine. | Missing decision/eligible input coverage FAIL. |
| **T13** | E105 thiếu currency nhưng source số tiền 3.000. | Không tự coi missing currency là VND; cần quarantine. |
| **T14** | Expected {A,B,C,D}, output {A,B,C,X}. | Counts cùng 4 nhưng missing D/extra X, keyset 75%. |
| **T15** | Accepted output có hai rows cùng logical key. | Duplicate current event violation, kể cả total count trùng ngẫu nhiên. |
| **T16** | Expected event IDs bằng observed IDs nhưng receipt multiplicity khác. | Keyset PASS; bag equality chỉ áp nếu contract yêu cầu. |
| **T17** | Input expected amount NULL vì source chưa cung cấp. | UNKNOWN/INCOMPLETE_EXPECTATION, không `COALESCE 0`. |
| **T18** | E100 amount giảm 100 trong output. | Per-key mismatch, dù các fields khác khớp. |
| **T19** | E100 currency đổi VND→USD nhưng amount giữ nguyên. | Currency/per-key correctness FAIL. |
| **T20** | E100 −100, E102 +100, tổng VND không đổi. | Per-key test FAIL; aggregate-only false PASS. |
| **T21** | Rounding từng line vs round sau sum. | Test theo business rounding contract; không tự coi hai cách tương đương. |
| **T22** | FX rate snapshot thay giữa hai runs. | Không so as-if cùng reference; gắn conversion version. |
| **T23** | Refund amount được ghi dương khi contract yêu cầu signed âm. | Per-key operation/amount semantics FAIL. |
| **T24** | Order có 3 lines, 2 discounts/line; flatten join ra 6 rows. | Đếm line count=3, không gọi 6 order lines. |
| **T25** | Customer join bỏ tenant_id. | Phát hiện cross-tenant fanout hoặc false match. |
| **T26** | SCD customer versions overlap validity. | Một order join hai parents → fanout FAIL. |
| **T27** | Required customer reference mất hoàn toàn. | Referential integrity FAIL/hold, không drop order âm thầm. |
| **T28** | LEFT JOIN giữ parent với NULL child. | Row count có thể 1, matched-child count=0. |
| **T29** | INNER JOIN chỉ kiểm output, parent thiếu. | Missing expected order key bị phát hiện bằng anti-join. |
| **T30** | Input bag {A,A,B}, output bag {A,B}. | Set equal nhưng bag mismatch; chỉ PASS nếu transformation cho dedupe A. |
| **T31** | SELECT không ORDER BY trả rows thứ tự khác. | Không coi là business data mismatch nếu output là set. |
| **T32** | Shuffle input receipts với seed cố định. | Business projection không đổi khi transform order-independent. |
| **T33** | Pipeline yêu cầu first-arrival-wins theo hợp đồng. | Không áp shuffle invariance sai precondition. |
| **T34** | Event E104 rev1 và rev2 nằm hai partitions; dedupe riêng rồi concat. | Global merge revision policy, không giữ hai current rows. |
| **T35** | Append item score cao vào top-100. | Item cũ có thể bị đẩy ra; monotonicity không áp. |
| **T36** | Normalize currency hai lần. | `N(N(x))=N(x)`. |
| **T37** | Canonicalizer trả `""` cho mọi ID. | Idempotent nhưng invalid; golden/domain property phải bắt. |
| **T38** | JSON whitespace/property order thay nhưng semantics như cũ. | Canonical business projection bằng nhau; raw hashes có thể khác. |
| **T39** | Raw JSON chứa duplicate object keys trước parse. | Parser-level duplicate detection theo contract, JSONB có thể mất chứng cứ. |
| **T40** | Missing field đổi thành explicit null. | Không mặc định equivalent nếu null/presence policy khác. |
| **T41** | Normalize biến hai case-sensitive IDs thành một. | False merge/uniqueness violation. |
| **T42** | Filter status=PAID vô tình bỏ tất cả rows. | Output validity một chiều có thể PASS; missing key test FAIL. |
| **T43** | Append mới một valid event vào append-only aggregate. | Count+1, sum+amount nếu preconditions đủ. |
| **T44** | CDC tombstone xóa một entity current. | Current set có thể giảm; không áp monotonic append property. |
| **T45** | Reference snapshot cập nhật khi join đang chạy. | Snapshot skew; verification INCOMPLETE/FAIL_CONTEXT. |
| **T46** | Amount checker timeout. | CHECK_ERROR/UNKNOWN, không confirmed invalid hoặc PASS. |
| **T47** | Mandatory CURRENCY_TOTAL rule không có result. | MISSING_RESULT, không release. |
| **T48** | Required BANK_SETTLEMENT không có receipt/manifest. | MISSING_MANIFEST/UNKNOWN, không công bố source complete. |
| **T49** | Source COMPLETE expected_count=0, output empty. | COMPLETE_ZERO theo source evidence, tỷ lệ record N/A. |
| **T50** | Parent source PENDING trước watermark/deadline. | Không xác nhận orphan nếu chưa đủ source evidence. |
| **T51** | Late event backfill hôm sau làm current complete. | Historical timeliness tại deadline cũ không tự PASS. |
| **T52** | Payment provider timeout sau capture, retry bằng token mới. | UNKNOWN_EFFECT/reconciliation; double-charge gate FAIL. |
| **T53** | Outbox gửi thành công rồi crash trước mark delivered. | Redelivery không nhân business effect, inbox stable keys. |
| **T54** | Suppression/erasure đã có hiệu lực ở snapshot mới. | Không release trái quyền, dù data schema PASS. |
| **T55** | Replay raw cũ có PII bị yêu cầu xóa. | Privacy gate ngăn phục hồi; audit theo retention. |
| **T56** | Policy nới threshold, invalid count giảm. | Policy drift được giải thích; không tự gọi data improved. |
| **T57** | Mutation cố ý E100 amount sai 100. | Per-key test phải FAIL; suite không chỉ kiểm counts. |
| **T58** | Expected oracle được tạo bằng cùng hàm implementation bị bug. | Test design rejected: circular oracle. |
| **T59** | Property generator fail nhưng không lưu seed. | Không chấp nhận test không tái lập; lưu seed/minimal counterexample. |
| **T60** | Một confirmed critical duplicate operation giữa 1 triệu events PASS. | Hard gate chặn độc lập tổng score/rate. |

### 27.1. Thử nghiệm partition split và global key merge

~~~text
Input:
  partition P0: E100 rev1; E104 rev1
  partition P1: E101 rev1; E104 rev2

Naive:
  current(P0) + current(P1)
  => có E104 rev1 VÀ E104 rev2 (sai current grain).

Expected correct:
  union event versions
  verify same-revision payload conflicts
  global group by (tenant,source,eventId)
  select authoritative revision
  E104 current rev2 only.
~~~

**Metamorphic relation partition-invariance đòi một merge operator đúng**, không phải “cứ xử lý từng phần rồi nối output”. Với stream state và late events, còn phải kiểm watermark/ordering/fencing.

### 27.2. Crash/retry test

~~~text
Source event E100 read from broker offset 501.
DB transaction records result + routing outbox: COMMIT.
Worker crashes before source offset COMMIT.
Broker redelivers offset501.

Expected:
  physical broker record identity unchanged
  processing attempt count may increase
  case/outbox business event IDs unchanged
  accepted current E100 count remains one
  payment capture effect count remains one
~~~

Nếu provider có thể đã thực hiện effect nhưng ACK bị mất, trạng thái là `UNKNOWN_EFFECT` và cần reconciliation. Không được tuyên bố có exactly-once external API chỉ vì database unique hoặc Kafka transaction.

### 27.3. Quan hệ mutation với test oracle

~~~text
Original:
  expected: E100=10000 VND, E102=5000 VND
  observed: E100=10000 VND, E102=5000 VND

Mutated output:
  E100= 9900 VND
  E102= 5100 VND

Aggregate:
  expected VND=15000
  observed VND=15000
  => aggregate relation PASS

Per-key:
  E100 mismatch: -100
  E102 mismatch: +100
  => per-key relation FAIL
~~~

Đây là minh họa vì sao tập tests **không được chỉ chứa các quan hệ yếu**.

## 28. Bài tập thực hành

### Bài tập A — Đối soát đầu vào và hai đầu ra

Cho fixture payment có 8 receipts:

~~~text
r1 E100 rev1 CAPTURE +10000 VND
r2 E100 rev1 CAPTURE +10000 VND  (exact retry)
r3 E101 rev1 REFUND   -2000 VND
r4 E102 rev1 CAPTURE  +5000 VND
r5 E103 rev1 CAPTURE      0 VND  (invalid)
r6 E104 rev1 CAPTURE  +7000 USD
r7 E104 rev2 CAPTURE  +7200 USD  (correction)
r8 E105 rev1 CAPTURE  +3000 NULL (currency missing)
~~~

**Yêu cầu:**

1. Đếm physical receipts, distinct source event versions, current logical event keys.
2. Nêu accepted IDs và quarantined IDs (đúng reason codes).
3. Tính accepted totals theo VND và USD, giải thích tại sao không cộng thành một số.
4. Source input có **bao nhiêu bản ghi current** và output quyết định phải có bao nhiêu rows terminal?
5. Nếu output thiếu E104 nhưng có X999, nên dùng những quan hệ kiểm nào? Vì sao `COUNT(*)` không đủ?
6. Nếu E100 output amount 9.900 và E102 output amount 5.100, vì sao tổng VND không đổi mà test vẫn FAIL?
7. Nếu E105 biến mất khỏi cả accepted/quarantine, điều kiện nào bị phá?
8. Một test chỉ so `COUNT(DISTINCT event_id)` có chứng minh chọn đúng revision không?

### Bài tập B — Metamorphic testing và preconditions

Bạn có phép biến đổi \(T\) chọn current event theo source revision và lọc record hợp lệ. Xét các mutation:

~~~text
M1: shuffle physical receipts.
M2: add an exact retry of E100 rev1 with new receipt ID.
M3: add E104 rev3 amount 7500 USD (authorized correction).
M4: change E100 rev1 amount to 12000 VND but keep revision1.
M5: replace currency "VND" by " vnd " at input.
M6: split source receipts into two partitions, then
    transform each independently and concat results.
~~~

**Yêu cầu:**

1. Mutation nào **bắt buộc không đổi business projection**? Nêu preconditions.
2. Mutation nào **được phép làm đổi current output**? Đổi như thế nào?
3. Mutation nào bắt buộc tạo **KEY_PAYLOAD_CONFLICT** nếu same key/revision xuất hiện với hai payloads?
4. M5 có luôn giữ nguyên output không? Khi nào phép chuẩn hóa đó được phép?
5. M6 có luôn tương đương `T(full_input)` không? Nếu không, cần bước merge nào?
6. Xác định output views không được kỳ vọng bitwise identical khi thêm retry.
7. Viết thêm một mutation để kiểm transaction side effects trong tình huống broker redelivery.
8. Nêu lý do cần lưu random seed, input snapshot và policy version.

### Bài tập C — Phép join, bag equality và phép đếm

Một hệ thống có 1.000 orders, mỗi order có đúng 2 lines; mỗi line có 3 discounts và 4 tax allocations. Bảng customer dimension có một customer với hai versions **cùng hiệu lực tại thời điểm order**. Một query join:

~~~text
orders
 -> customer_dim
 -> order_lines
 -> discounts
 -> taxes
 -> COUNT(*)
~~~

**Yêu cầu:**

1. Nếu customer dimension unique và mọi child tồn tại, query theo đủ các nhánh có bao nhiêu rows?
2. Một customer có 2 overlapping effective rows gây fanout như thế nào?
3. Vì sao `COUNT(*)` sau explode không là số orders hoặc order lines?
4. Nêu 4 quan hệ test giúp chứng minh join không làm mất/nhân orders.
5. Giải thích khác nhau giữa `Set.equals` và **bag equality** trên {A,A,B} vs {A,B}.
6. Trong SQL, `EXCEPT` và `EXCEPT ALL` khác nhau thế nào?
7. Nếu một order có `discounts=[]`, so `CROSS JOIN LATERAL` và `LEFT JOIN LATERAL` có gì khác?
8. Nêu cơ chế lưu source line keys để không nhầm line occurrence và SKU uniqueness.

### Bài tập D — Source missing, tester outage và chặn release

Asset `settlement_daily` cần source `PAYMENT_GATEWAY_A` và `BANK_SETTLEMENT`. Ngày 09/12:

~~~text
PAYMENT_GATEWAY_A:
  manifest COMPLETE, expected 10,000 keys
  observed 9,900 unique keys, 100 exact retry receipts

BANK_SETTLEMENT:
  no receipts, no manifest

mandatory tests:
  KEYSET_PAYMENT: COMPLETE, FAIL (missing 100)
  PER_KEY_AMOUNT: CHECK_ERROR (ledger timeout)
  BANK_SOURCE_COMPLETE: no result
  OPTIONAL_NOTE: COMPLETE, PASS
~~~

**Yêu cầu:**

1. Tính keyset coverage của payment gateway; giải thích vì sao 10.000 physical receipts không chứng minh đủ.
2. Phân loại trạng thái BANK_SETTLEMENT: có thể gọi `COMPLETE_ZERO` không?
3. Phân biệt `KEYSET_PAYMENT FAIL`, `PER_KEY_AMOUNT CHECK_ERROR` và mandatory `BANK_SOURCE_COMPLETE MISSING_RESULT`.
4. Nếu optional rule PASS, có được release không? Vì sao?
5. Khi ledger checker khôi phục và trả PASS, điều gì vẫn cần kiểm trước release?
6. Nếu ngân hàng gửi manifest COMPLETE expected_count=0 có chữ ký/authority đáng tin và output rỗng, kết luận ra sao?
7. Đề xuất một cấu trúc evidence đủ để báo cáo sự cố mà không để lộ payment PII.
8. Tại sao không nên tự sửa expected manifest count từ 10.000 xuống 9.900?

### Bài tập E — Thiết kế bộ thử nghiệm cho pipeline mới

Một nhóm triển khai pipeline từ JSON orders sang các bảng `orders`, `order_lines`, `line_discounts` và `order_totals`, có filters, normalization, joins và summaries. Nguồn có corrections, multi-tenancy, PII, mỗi ngày hàng triệu records.

**Yêu cầu:**

1. Xác định **grain/PK** của input receipt, order current, order line, discount và output aggregate.
2. Chọn các quan hệ đầu vào–đầu ra **mạnh** cho mỗi bước filter/dedupe/flatten/join/aggregate.
3. Nêu ít nhất 5 metamorphic relations hợp lệ và preconditions.
4. Nêu ít nhất 3 quan hệ **không được áp sai** (top-N, CDC, nondeterministic processing, timing).
5. Thiết kế expected source registry/manifest và input/reference/output snapshot IDs.
6. Định nghĩa policy xử lý PENDING/CHECK_ERROR/INVALID cùng evidence.
7. Viết SQL skeleton cho missing/extra order lines và per-line amount checks.
8. Đề xuất một kế hoạch mutation testing và giải thích chất lượng suite được đo như thế nào.
9. Nêu cách kiểm con số output lines không bị nhân khi join discounts và taxes.
10. Xây dựng monitoring/dashboard tối thiểu 12 metrics với mẫu số/đơn vị.

### Bài tập F — Backfill, timeliness và side effects

Sự kiện E100 phát sinh ngày 09/12, chưa sẵn sàng trước deadline 10/12 08:00 +07. Ngày 11/12, pipeline khôi phục dữ liệu, row output đúng key/amount và downstream publisher gửi message. Publisher crash sau khi gửi xong nhưng trước khi ghi `published_at`. Một người đề xuất retry message bằng một **business operation ID mới** để tránh “message trùng”.

**Yêu cầu:**

1. Completeness hiện tại và historical timeliness có thể có hai kết luận nào khác nhau?
2. Những timestamp/as-of nào phải lưu để tái lập lịch sử?
3. Tại sao `published_at=NULL` không chứng minh output chưa gửi?
4. Retry với operation ID mới có thể gây hậu quả gì?
5. Chỉ dùng `event_id` hoặc `quarantine_event_id` có đủ ngăn double-charge không?
6. Mô tả một kiểm thử integration với Kafka/outbox/provider stub đảm bảo replay không phát thêm side effect.
7. Nếu cùng source revision nhưng canonical fingerprint khác, nên tạo state gì?
8. Nếu yêu cầu privacy erasure có hiệu lực giữa lần đầu và replay, expected transformation output có nên giữ nguyên không?

### Bài tập G — Tự viết kiểm soát metamorphic và SQL chống duplicate

Giả sử pipeline chỉ cần normalize mã currency và dedupe exact retry, sau đó aggregate theo currency. Hãy tự viết:

1. Một hàm Java hoặc giả mã `N(s)` với property `N(N(s))=N(s)` và một golden fixture chứng minh không collapse `USD` và `VND`.
2. Một đoạn SQL dùng `GROUP BY source event identity/revision` để phát hiện **same key/revision, multiple canonical fingerprints**.
3. Một phép metamorphic test thêm 10 exact receipts có keys ổn định, dự đoán kết quả metric nào tăng và metric nào không.
4. Một negative test chuyển refund amount sign trái contract.
5. Một test kiểm `EXCEPT ALL` bắt bag mismatch mà `EXCEPT` không phát hiện.
6. Một test khác cho thấy **sum preservation chưa đủ** khi hai per-key values cùng thay đổi bù trừ.

**Gợi ý SQL ngắn cho ý 5:** với `expected=[A,A,B]` và `observed=[A,B]`:

~~~sql
WITH expected(item) AS (
    VALUES ('A'),('A'),('B')
),
observed(item) AS (
    VALUES ('A'),('B')
)
SELECT item FROM expected
EXCEPT ALL
SELECT item FROM observed;
~~~

Kỳ vọng **một row `A`**. Nếu dùng `EXCEPT` không có `ALL`, kết quả rỗng vì **set values giống nhau**.

## 29. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Payment fixture

1. **8 physical receipts**, **7 distinct event versions** và **6 current logical event IDs**. Các versions là E100/r1, E101/r1, E102/r1, E103/r1, E104/r1, E104/r2, E105/r1.
2. **Accepted:** E100/r1, E101/r1, E102/r1 và E104/r2. **Quarantine:** E103/r1 `NON_POSITIVE_CAPTURE` và E105/r1 `MISSING_CURRENCY`.
3. **VND = 10.000−2.000+5.000 = 13.000 minor units**; **USD = 7.200 minor units**. Không thể cộng thành “20.200 tiền” vì khác currency/minor-unit context, phải có FX conversion policy nếu cần báo chung.
4. **6 current source events**; terminal decisions `4 ACCEPT+2 QUARANTINE=6`, mỗi key đúng một action. Nếu policy thêm `PENDING/CHECK_ERROR`, cần mở rộng partition và không gọi mọi event terminal.
5. `expectedCount=observedCount=4` nhưng **missing E104 và extra X999**. Dùng `EXCEPT` hai chiều/FULL OUTER JOIN keyset và per-key checks, thêm multiplicity. Count equality yếu hơn keyset.
6. **Per-key accuracy FAIL** ở E100 (−100) và E102 (+100). Aggregate VND vẫn 13.000 nên sum-only test bỏ sót. Bảo toàn tổng là điều kiện cần ở phép biến đổi này nhưng không đủ.
7. Vi phạm **decision coverage/no silent drop**: mỗi current event đủ scope phải được phân loại accepted/quarantine/reject/hold với evidence theo policy.
8. **Không.** E104 rev1 và rev2 có cùng event ID; output giữ đúng IDs nhưng chọn revision1 là sai. Test revision và per-key content riêng.

### Đáp án B — Xác định metamorphic relations hợp lệ

1. **M1 shuffle** và **M2 exact retry** phải giữ nguyên **business projection** khi source snapshot/policy giống, idempotent dedupe và transformation không phụ thuộc arrival order. M2 physical receipt count tăng 1; retry attempts có thể tăng.
2. **M3 revision3 correction** phải cập nhật current E104 thành rev3 amount 7.500 USD, sau khi xác minh source authority. History vẫn giữ revisions cũ. Không ép output identical với base.
3. **M4**: nếu source vẫn đồng thời có E100/r1 bản 10.000 và bản 12.000, cùng event identity/revision mà payload khác → `KEY_PAYLOAD_CONFLICT`. Nếu mutation thật sự **thay thế** toàn bộ bản rev1 trong một snapshot/version mới, đó là tình huống source correction contract khác; cần metadata/phê duyệt, không coi exact retry.
4. **M5 không tự bất biến**: chỉ giữ output khi source contract định nghĩa currency case/whitespace-insensitive và canonicalizer `strip/uppercase` được phê duyệt. Với source strict enum yêu cầu exact token `"VND"`, `" vnd "` có thể là confirmed validity FAIL.
5. **M6 không luôn đúng**. E104 revisions có thể nằm hai partitions; mỗi partition tự chọn winner rồi concat dẫn đến hai current rows. Cần global merge theo `(tenant,source,event_id)` và authoritative revision/state, conflict detection và event-time boundaries.
6. Raw receipt list, transport retry counters, ingestion timestamps, processing attempt history và outbox audit **có thể thay đổi**. Các **business current rows và side effects** mới cần giữ nguyên với exact retry.
7. Ví dụ cho broker redeliver E100, tắt ACK sau outbox commit rồi restart, assert **một business operation effect**, stable operation key, source offset/retry state có thể đổi; provider timeout phải hòa giải `UNKNOWN_EFFECT`.
8. Seed cho tái lập random input, input snapshot cho consistent dataset, policy version/reference snapshot cho consistent expected semantics. Không có các thông tin này dễ tạo false regression/improvement.

### Đáp án C — Join fanout và bag

1. Nếu mỗi order có 2 lines, mỗi line 3 discounts và 4 taxes, query join đồng thời tạo:

   \[
   1.000\times2\times3\times4=\mathbf{24.000\ joined\ rows}.
   \]

   **Số orders thật = 1.000**, lines = 2.000, discount entries = 6.000, tax allocations = 8.000.
2. Mỗi order của customer có **2 reference rows hiệu lực** bị nhân đôi: thay vì 24 joined rows/order thành **48**. Nếu có \(k\) orders của customer ấy và không có lỗi khác, tổng rows = \(24.000+24k\). Không biết \(k\) thì không bịa một con số cụ thể.
3. `COUNT(*)` là số joined tuples sau khi nhân các nhánh, không bằng số orders/lines. Nếu một nhánh rỗng với inner/cross join, một order có thể **biến mất**, gây false completeness.
4. Dùng expected-vs-observed **order keyset equality**, output **one-row-per-order uniqueness**, **matched customer dimension cardinality=1**, **foreign key existence/valid-time consistency**, và đối soát order counts theo scope.
5. Set {A,B} ở hai đầu bằng nhau; bag {A×2,B×1} khác {A×1,B×1}. Nếu multiplicity có ý nghĩa, set equality không đủ.
6. `EXCEPT` loại duplicate occurrences; `EXCEPT ALL` giữ độ lệch multiplicity trong hiệu đa tập. `expected EXCEPT ALL observed` trả một A trong ví dụ.
7. `CROSS JOIN LATERAL` với array rỗng làm parent row mất; `LEFT JOIN LATERAL` giữ một row parent với child SQL NULL. `COUNT(*)=1` có thể khác `COUNT(child)=0`.
8. Ưu tiên source `line_id` ổn định theo order/tenant. Nếu không có thì lưu position semantics theo source revision và kiểm reorder. `sku` không luôn là identity line; một SKU có thể xuất hiện nhiều lots.

### Đáp án D — Source và measurement state

1. `9.900/10.000=99%` **keyset coverage**. Có 100 exact retries nên physical receipts có thể là 10.000 nhưng vẫn **thiếu 100 expected logical IDs**.
2. **Không gọi COMPLETE_ZERO** khi không có source manifest và không có receipts. State ban đầu là `MISSING_MANIFEST/UNKNOWN`, có thể PENDING nếu nguồn chưa qua deadline theo contract.
3. `KEYSET_PAYMENT=COMPLETE/FAIL` là vi phạm đã đo với expected keyset; `PER_KEY_AMOUNT=CHECK_ERROR/UNKNOWN` là checker không thực hiện xong; `BANK_SOURCE_COMPLETE=MISSING_RESULT` là **không có kết quả test bắt buộc**. Không gộp ba thành một “invalid data” count.
4. **Không.** Optional rule PASS không bù missing source, keyset FAIL hoặc checker mandatory outage; release gate còn bị chặn.
5. Sau ledger PASS vẫn phải khôi phục 100 missing keys hoặc xử lý expected eligibility có phê duyệt; xác minh BANK source, mọi mandatory tests, control totals, critical/privacy gates và snapshot/as-of.
6. Nếu nguồn ngân hàng **thực sự có authority**, manifest `COMPLETE` xác nhận expected 0 trong scope và output empty, báo **COMPLETE_ZERO** cho nguồn đó; không coi 0/0 là tỷ lệ 100% mà thể hiện N/A + evidence.
7. Evidence cần tenant/source/date, input/output snapshot, manifest ref, rule/policy versions, expected/observed counts, missing-key evidence refs, checker error code và dependency, owner/SLA và timestamp. Không chứa raw payment identifiers/PII không được phép.
8. Tự giảm expected count khiến missing keys **biến mất khỏi denominator** và tạo false 100%. Mọi thay đổi expected source phải theo correction/approval/manifest version có kiểm toán.

### Đáp án E — Pipeline order/line

1. Ví dụ: receipt theo broker/file coordinates; order current theo `(tenant,source,order_id)`; line theo `(tenant,source,order_id,line_id)`; discounts theo `(tenant,source,order_id,line_id,discount_id_or_index)`; aggregates theo `(tenant,source,business_date,currency,metric_scope)`. Version/revision được lưu trong history riêng.
2. Filter: expected predicate set + no extra. Dedup: exact retries collapse, conflicts giữ lại. Flatten: sum line counts và per-parent line keys. Join: one-to-one/many-to-one fanout=1. Aggregate: per-currency/period sums + per-key totals. Quarantine: decision partition/exact reasons.
3. Có thể chọn shuffle invariance, add exact retry, normalize twice, partition-recombine sau global merge, JSON equivalent formatting, append unrelated tenant event, rerun same input. Tất cả cần preconditions/source scopes/versions.
4. Không áp monotonic append cho CDC delete, không áp permutation invariant cho arrival-order contract, không ép exact equality cho top-N/approximate non-determinism nếu preconditions không đúng; không đòi output bitwise same khi transformation ghi receipt audit.
5. Required source registry theo tenant/source/business period, manifest expected keyset/expected count, source snapshot ID và watermark; pin reference snapshot, transformation build, policy version, output snapshot ID. Mọi expected phải có nguồn độc lập/được phê duyệt.
6. `PENDING` khi page/source chưa đủ; `CHECK_ERROR` khi checker outage; `FAIL` khi vi phạm đã xác nhận; `QUARANTINE/REJECT` theo policy, với raw/evidence refs, reason code, owner/SLA. Không auto-release khi measurement incomplete.
7. SQL skeleton:

   ~~~sql
   -- expected_lines và observed_lines phải được
   -- chốt từ snapshots/independent oracle.
   WITH missing AS (
     SELECT tenant_id, order_id, line_id
     FROM expected_lines
     EXCEPT
     SELECT tenant_id, order_id, line_id
     FROM observed_lines
   ),
   extra AS (
     SELECT tenant_id, order_id, line_id
     FROM observed_lines
     EXCEPT
     SELECT tenant_id, order_id, line_id
     FROM expected_lines
   )
   SELECT 'MISSING' AS state, * FROM missing
   UNION ALL
   SELECT 'EXTRA' AS state, * FROM extra;
   ~~~

   Với per-line amount, `JOIN` theo cùng tenant/order/line + snapshot/as-of và `WHERE expected.amount_minor IS DISTINCT FROM observed.amount_minor`; thêm keyset query trước vì INNER JOIN không thấy missing.
8. Mutations: drop một line, duplicate một line, sai amount bù trừ, đổi tenant join, chọn stale revision, bỏ mandatory checker result, đảo status. Mỗi mutation phải làm ít nhất một test phù hợp FAIL; đo mutation kill rate trên mutants **không tương đương** và báo những mutations chưa bị bắt.
9. Đếm original order/line keys trước explode; tách bảng nhánh discounts/taxes thay vì cross join đồng thời; đối soát expected unique lines và child counts; alert fanout ratio hoặc one-to-many join không mong đợi.
10. Metrics gồm required sources, verified manifest, physical receipts, expected/observed keys, missing, extra, duplicates, valid lines, per-line mismatches, per-currency deltas, mandatory test coverage, check errors, quarantine cases, output snapshot skew, critical effects và historical SLA. Phải lưu **numerator, denominator, grain, version**.

### Đáp án F — Late backfill và external effects

1. Current snapshot **có thể hoàn chỉnh/usable** sau backfill, trong khi **historical timeliness tại deadline vẫn FAIL** nếu E100 chưa ready trước 10/12 08:00 +07.
2. Event time, source committed time, ingest time, first seen, validated/ready time, deadline, verification-as-of, input/output snapshots, publication time và policy versions.
3. Publisher có thể đã gửi Kafka message thành công rồi crash **trước khi cập nhật `published_at`**, nên NULL là trạng thái **chưa có ACK bền vững**, không chứng minh Kafka/downstream chưa thấy message.
4. Business operation ID mới có thể tạo **double capture/refund/email** vì provider sẽ coi đó là operation khác. Dùng token/operation key ổn định và reconciliation.
5. Không luôn đủ. Hai events khác event IDs có thể cùng đại diện một business operation. Cần `(tenant,operation_type,operation_id)` và ledger/proxy provider idempotency.
6. Tạo provider stub ghi effect theo stable operation key. Simulate outbox published nhưng ACK mất; redeliver, verify provider stub chỉ ghi **một effect**; test cả race giữa hai workers và timeout/unknown state.
7. `KEY_PAYLOAD_CONFLICT`/quarantine hoặc incident với raw/canonical evidence, không tự chọn last arrival.
8. **Không bắt buộc giữ nguyên output**, vì privacy/consent policy có thể yêu cầu suppress/erase. Đây là **chủ động thay đổi hợp lệ theo governance**, không gọi thất bại permutation invariance; phải pin as-of/permissions.

### Đáp án G — Tự thiết kế test

1. Với currency token, `N(s)=uppercaseROOT(trimNFC(s))` có thể lũy đẳng khi contract cho phép. Golden test `" vnd "→"VND"`, `"usd"→"USD"` và `"VND"≠"USD"`. Chỉ idempotence mà không kiểm preservation/domain là quá yếu.
2. `GROUP BY tenant,source,event_id,revision,canonicalization_version HAVING COUNT(DISTINCT canonical_fingerprint)>1`; phải báo NULL fingerprints riêng và không so khác canonical versions.
3. Physical receipt count tăng 10, processing attempts có thể tăng; current event IDs, accepted/quarantine case count, per-key values và business effects **không tăng** cho exact retries.
4. REFUND amount sign dương là `NON_NEGATIVE_REFUND` trong fixture contract; test validity phải FAIL, có evidence và không release.
5. `EXCEPT ALL` trả một A; `EXCEPT` không trả row vì set content giống.
6. Đổi E100 −100, E102 +100, source sum giữ nguyên nhưng per-key rule FAIL ở cả hai. Cần keyset và per-key comparisons chứ không chỉ aggregate.

## 30. Checklist trước khi cho phép một phép biến đổi đi vào production

### Contract, identity và expected source

- [ ] Có business specification của phép transform, bao gồm intended usage, owner và policy version.
- [ ] Xác định **physical receipts, event versions, current logical IDs, business operations và output row grain**.
- [ ] Có identity namespace theo tenant/source/period, không dùng receipt ID hoặc run ID làm business key.
- [ ] Có source manifests/expected-source registry và input snapshot/as-of tin cậy.
- [ ] Pin reference snapshot, schema/canonicalization version và timestamp semantics.
- [ ] Quy định rõ source corrections/revisions, tombstone và suppression/erasure.
- [ ] Mọi expected oracle/golden fixtures có nguồn độc lập hoặc được owner xác minh.

### Quan hệ đầu vào–đầu ra

- [ ] Có **missing/extra keyset tests** hai chiều ở đúng grain.
- [ ] Có uniqueness/bag multiplicity checks; `EXCEPT` không bị lầm là bag check.
- [ ] Có per-key field equality với chính sách NULL rõ ràng.
- [ ] Có totals/counts theo currency/source/tenant/business period, không cross-unit aggregate.
- [ ] Mọi filter có expected predicate; không silent drop.
- [ ] Mọi join có cardinality/valid-time/foreign-key controls, không fanout ngoài ý muốn.
- [ ] Dedupe chỉ collapse exact retries; same-key conflicting payload được chặn.
- [ ] Source revision winner selection deterministic theo authority, không theo arrival time mặc định.
- [ ] Accepted/quarantine/reject/hold có decision coverage và không chồng lấn sai policy.
- [ ] Structural/schema validity không được dùng thay completeness/accuracy/business checks.

### Metamorphic/property/negative tests

- [ ] Mỗi metamorphic relation có **preconditions** và output scope cụ thể.
- [ ] Có shuffle/exact retry/idempotence/partition tests khi phù hợp contract.
- [ ] Có correction revision test xác nhận **output được phép đổi**.
- [ ] Có test cross-tenant, missing/null/wrong type, bad key, duplicate source revisions.
- [ ] Có test top-N/CDC/late events để không giả định invariance không hợp lệ.
- [ ] Có random seed và tối thiểu một counterexample khi property fail.
- [ ] Mutation tests phát hiện mất key, nhân row, sai amount, stale revision, sai join tenant, missing checker.
- [ ] Không chạy negative mutations có thể tạo payment/email thật trên production.

### Reliability, evidence và release

- [ ] Expected mandatory rules có đủ results, `CHECK_ERROR/PENDING` không là PASS.
- [ ] Source manifest missing/COMPLETE_ZERO/PENDING được phân biệt.
- [ ] Có evidence rule/decision/version, mismatch key refs, counts và owner.
- [ ] Retry/replay không nhân logical cases hoặc business side effects.
- [ ] External provider UNKNOWN_EFFECT được reconciliation trước retry.
- [ ] Privacy/consent/suppression được kiểm trước reprocess và publish.
- [ ] Có pipeline release gate, snapshot publish nguyên tử và rollback/restatement.
- [ ] Historical SLA đúng deadline được giữ ngay cả khi backfill phục hồi completeness.
- [ ] CI/property PASS không được dùng thay production source reconciliation.
- [ ] Dashboard có coverage, denominator, error-state metrics, critical gates và raw evidence access control.

## Ghi nhớ

- **Kiểm thử biến đổi không dừng ở schema hoặc row count**. Phải chứng minh **quan hệ đúng giữa input, accepted output, quarantine/hold và các side effects**.
- **Grain là điều kiện tiên quyết**: 8 physical receipts có thể tương ứng 7 event versions, 6 current IDs và 4 accepted records; không có một đẳng thức count chung cho mọi bước.
- **Keyset equality mạnh hơn count equality nhưng vẫn chưa đủ** nếu output có duplicates hoặc values sai. Cần multiplicity, per-key checks và control totals theo currency/scope.
- **Metamorphic testing cần preconditions**: shuffle và exact retry có thể giữ business projection, nhưng revision correction, CDC delete, top-N và time-window changes có thể làm output đổi hợp lệ.
- **Đừng tạo oracle bằng chính hàm cần kiểm**. Kết hợp golden fixture độc lập, invariants, metamorphic relations, mutation tests và production source reconciliation.
- **CHECK_ERROR, PENDING và MISSING_RESULT không được coi PASS hoặc confirmed invalid**. Release gate phải dựa trên mandatory test coverage và expected-source readiness.
- **Rerun đúng dòng dữ liệu vẫn có thể tạo side effect lặp** nếu broker/outbox/provider không dùng stable business operation keys và reconciliation.
- **Snapshot, policy, reference version và timeliness as-of phải được lưu**, tránh false regression và không sửa lịch sử SLA bằng backfill muộn.
- Trong `DATA_QUALITY`, các quan hệ đầu vào–đầu ra tạo nền tảng kiểm soát **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng SQL/Java, với bằng chứng, trách nhiệm và quyết định phát hành có thể kiểm toán.
