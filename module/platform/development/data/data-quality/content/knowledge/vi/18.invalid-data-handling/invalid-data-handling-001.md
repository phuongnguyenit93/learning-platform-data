# Thiết kế chính sách chấp nhận, cảnh báo, từ chối và cách ly

**Chương:** Xử lý dữ liệu lỗi  
**Module:** `DATA_QUALITY`

Một pipeline nhận 100.000 bản ghi đơn hàng mỗi ngày. Trong một lô, 30 dòng thiếu ghi chú giao hàng, 8 dòng có mã vùng chưa được cập nhật vào danh mục, 2 dòng sai mã tiền tệ, và 1 dòng thanh toán có dấu hiệu bị gửi lại khiến giao dịch có thể được ghi nhận lần hai. Nên **nạp tất cả rồi cảnh báo**, **từ chối toàn bộ lô**, hay **giữ lại các dòng đáng ngờ để điều tra**?

Không có một câu trả lời chung cho mọi dữ liệu. Thiếu ghi chú tùy chọn có thể chấp nhận; mã vùng mới có thể cần cảnh báo và đối soát; tiền tệ sai có thể phải từ chối bản ghi; còn giao dịch có nguy cơ thu tiền hai lần có thể phải **chặn side effect và cách ly ngay**, dù chỉ có một trường hợp. Nếu dịch vụ kiểm tra mã vùng đang lỗi, hệ thống cũng **không được kết luận bản ghi đã hợp lệ** chỉ vì không nhận được kết quả kiểm tra.

Trong `DATA_QUALITY`, xử lý dữ liệu lỗi là quá trình chuyển **bằng chứng kiểm tra** thành **quyết định được phép làm gì với dữ liệu**, tại đúng phạm vi và thời điểm. Điều này đòi hỏi cân đối **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, cùng hệ thống quan sát, cơ chế phục hồi, quyền sử dụng và tác động nghiệp vụ.

Bài học trình bày bốn hành động chính: **chấp nhận (ACCEPT)**, **chấp nhận kèm cảnh báo (WARN)**, **từ chối (REJECT)** và **cách ly (QUARANTINE)**; đồng thời tách riêng các **trạng thái chưa thể quyết định** như `PENDING` và `CHECK_ERROR`. Người học sẽ xây dựng ma trận chính sách, quy trình đánh giá, cấu trúc lưu dấu vết, chỉ số kiểm soát, truy vấn PostgreSQL và ví dụ Java 17+.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **vi phạm quy tắc**, **độ nghiêm trọng**, **độ chắc chắn của bằng chứng**, **hành động xử lý** và **trạng thái vòng đời bản ghi**.
2. Thiết kế chính sách **ACCEPT / WARN / REJECT / QUARANTINE** theo loại tài sản dữ liệu, mục đích sử dụng, scope, mức tác động và điều kiện có thể khôi phục.
3. Không đồng nhất dữ liệu **sai chắc chắn**, **đáng ngờ**, **thiếu**, **đến muộn**, **không áp dụng** và **lỗi hệ thống kiểm tra**.
4. Quyết định khi nào cần chặn **một bản ghi, một nhóm, toàn lô hoặc đầu ra downstream**, tránh cả fail-open nguy hiểm lẫn dừng pipeline không cần thiết.
5. Thiết kế kho cách ly **bất biến, có phân quyền, có lý do, thời hạn xử lý và provenance**, bảo vệ dữ liệu cá nhân.
6. Tính các tỷ lệ **accept, warn, reject, quarantine** theo mẫu số phù hợp, giữ riêng `NO_DATA / PENDING / CHECK_ERROR` và nguồn kỳ vọng chưa gửi.
7. Dùng PostgreSQL và Java triển khai chính sách có **version, thứ tự ưu tiên xác định, idempotency và kiểm toán**.
8. Xử lý sửa lỗi/reprocess/replay, bảo đảm không nhân bản side effect, và xác minh chất lượng trước khi phát hành dữ liệu đã phục hồi.

## 1. Bốn hành động khác nhau ở mục đích và hậu quả

### 1.1. Bảng định nghĩa hành động

| Hành động | Bản ghi có đi vào **vùng dữ liệu tiêu thụ** không? | Khi nào phù hợp? | Yêu cầu đi kèm |
| --- | --- | --- | --- |
| **ACCEPT** | Có, theo hợp đồng sử dụng. | Các điều kiện **bắt buộc** đều đạt, nguồn và phép kiểm đủ tin cậy. | Ghi snapshot, phiên bản rule và bằng chứng tối thiểu. |
| **WARN** | **Có thể có**, nếu policy cho phép. | Lỗi nhẹ/thiếu tùy chọn, hoặc tín hiệu mềm đã xác định **không cấm** sử dụng trong ngữ cảnh đó. | Gắn warning codes, owner, deadline, hạn chế dùng nếu cần. |
| **REJECT** | Không ở đầu ra yêu cầu chuẩn; có thể vẫn lưu raw/audit theo quy định. | Vi phạm rõ ràng một quy tắc **không được chấp nhận** và không có nhánh phục hồi tự động phù hợp tại điểm nạp. | Mã từ chối, evidence và phản hồi nguồn; không xóa bằng chứng vô điều kiện. |
| **QUARANTINE** | Không vào đầu ra chính cho đến khi được giải phóng. | Tồn tại nghi ngờ nghiêm trọng, xung đột, cần làm giàu/xác minh hoặc cần giữ để sửa/nạp lại. | Kho cách ly riêng, trạng thái review, SLA, quyền giải phóng và cơ chế reprocess. |

**WARN không đồng nghĩa bản ghi đã được chứng minh hoàn toàn đúng.** Nó chỉ là quyết định **cho phép sử dụng có điều kiện theo một contract cụ thể**. Một bản ghi bị WARN ở báo cáo khám phá có thể phải QUARANTINE khi dùng cho thanh toán.

**REJECT không có nghĩa xóa raw.** Việc lưu raw/audit tuân thủ retention và quyền riêng tư; có trường hợp phải xóa/suppression theo chính sách pháp lý, không giữ vô hạn chỉ để debug.

**QUARANTINE không phải là REJECT vĩnh viễn.** Quarantine là một **trạng thái kiểm soát và quy trình xử lý**, có thể dẫn đến `RELEASED`, `CORRECTED_AND_RELEASED`, `REJECTED_AFTER_REVIEW` hoặc `ERASED_BY_POLICY`; không có mặc định “tự động thả sau 24 giờ”.

### 1.2. Không phải lúc nào cũng được phát hành WARN

Ví dụ:

| Bản ghi | Ngữ cảnh | Xử lý khả thi |
| --- | --- | --- |
| Sản phẩm thiếu mô tả không bắt buộc | Dashboard thử nghiệm | WARN và cho dùng, ghi completeness issue. |
| Email chưa xác minh sở hữu | Gửi newsletter | Không tự WARN để gửi; cần consent và xác minh theo policy. |
| Mã vùng chưa xuất hiện trong bảng tham chiếu | Báo cáo khám phá | Có thể WARN nếu domain cho phép mã tạm và downstream có hỗ trợ. |
| Mã vùng chưa có trong registry | Tạo chứng từ giao vận yêu cầu mã hợp lệ | QUARANTINE hoặc REJECT theo hợp đồng. |
| Số tiền có thể bị nhân 100 do mapping | Sổ cái thanh toán | Chặn phát hành, QUARANTINE/REJECT và kiểm tra nguồn. |

Chính sách phải xác định **mục đích sử dụng** và ai có quyền quyết định một vi phạm được phép chỉ cảnh báo.

### 1.3. Đừng gộp hành động với trạng thái đo

| Phân loại | Giá trị ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Rule result** | `PASS / FAIL / UNKNOWN / NOT_APPLICABLE` | Quy tắc riêng lẻ có bằng chứng gì? |
| **Evidence state** | `CONFIRMED / SUSPECTED / UNVERIFIABLE` | Độ tin cậy của kết quả ra sao? |
| **Severity** | `INFO / LOW / MEDIUM / HIGH / CRITICAL` | Hậu quả có thể lớn đến đâu? |
| **Policy action** | `ACCEPT / WARN / REJECT / QUARANTINE` | Dữ liệu được phép đi đâu? |
| **Processing state** | `PENDING / CHECK_ERROR / PROCESSED` | Pipeline và phép kiểm đã hoàn thành chưa? |
| **Lifecycle** | `OPEN / UNDER_REVIEW / FIXED / RELEASED / CLOSED` | Quarantine/incident đang ở bước nào? |

Một rule `UNKNOWN` vì không truy cập được registry **không phải** `PASS`. Thậm chí chưa chắc là `FAIL` về chất lượng *giá trị*; đó là **lỗi đo** và có thể chặn publish theo nguyên tắc an toàn.

## 2. Xác định grain và phạm vi quyết định

### 2.1. Cấp độ hành động phải rõ

| Cấp | Ví dụ | Cách tránh xử lý quá mức |
| --- | --- | --- |
| **Giá trị thuộc tính** | Phone của một customer không còn xác minh. | Khóa field/usage, không nhất thiết hủy toàn customer. |
| **Bản ghi logic** | Một order có currency sai. | Từ chối/quarantine order đó; những order khác có thể đi tiếp. |
| **Nhóm/batch** | Lô 10.000 đơn, trong đó 500 đơn thiếu parent. | Có thể tách bản ghi, hoặc chặn batch nếu thiếu parent do lỗi snapshot toàn lô. |
| **Partition/nguồn** | Một partition Kafka phát lại mọi event. | Chặn side effects và kiểm tra uniqueness theo partition. |
| **Data product/downstream** | Báo cáo thu tiền phải đủ mọi ngân hàng trước 08:00. | Gate đầu ra báo cáo, dù một số record đã hợp lệ. |

**Không dùng một tỷ lệ lỗi bản ghi để thay quyết định tính hoàn chỉnh của lô.** Trong báo cáo tài chính, 0,01% giao dịch thiếu có thể chặn *toàn bộ báo cáo* nếu chúng ảnh hưởng đối soát. Ngược lại, 3% mô tả sản phẩm thiếu có thể WARN, không cần dừng mọi pipeline.

### 2.2. Khóa nhận dạng và phiên bản phải đúng

Phải phân biệt:

~~~text
physical_receipt_id  = ID một lần nhận; retry có thể phát nhiều lần
logical_event_key    = (tenant_id, source_system, event_id)
business_entity_key  = order_id / customer_id / payment_id theo contract
source_revision      = phiên bản của cùng thực thể/sự kiện nếu nghiệp vụ cho phép
processing_run_id    = một lần chạy kiểm tra
source_snapshot_id   = bộ dữ liệu đã chốt để quyết định
policy_version       = quy tắc xử lý áp dụng
~~~

Nếu ba lần nhận cùng một logical payment do broker retry, không nhất thiết có **ba payment lỗi**. Nhưng nếu một lệnh chi tiền được thực thi hai lần, đó là **side effect critical** cần đối soát, dù dữ liệu raw có thể chứa hai message đúng cú pháp.

**Scope bảo mật:** `event_id=123` trong hai tenant khác nhau có thể là hai event độc lập. Dedupe/quarantine identity phải bao gồm **tenant và source namespace**.

### 2.3. Ranh giới giữa dữ liệu gốc, dữ liệu chuẩn và đầu ra sử dụng

~~~text
SOURCE
  |
  v
RAW / LANDING (bất biến có kiểm soát, provenance, quyền truy cập)
  |
  +--> PROFILE + VALIDATE (rule results, evidence, snapshot)
            |
            v
       POLICY ENGINE
            |
    +-------+---------+----------+
    |                 |          |
  ACCEPT            WARN      REJECT
    |                 |          |
    +----> CURATED <--+       REJECT AUDIT
            |
            v
       DOWNSTREAM GATES

       QUARANTINE / HOLD (kho riêng)
            |
       REVIEW / CORRECT
            |
       REVALIDATE -> RELEASE (version mới, idempotent)
~~~

Đây là sơ đồ khái niệm: **record-level decision** và **batch/product-level gate** có thể chặn ở nhiều điểm. Chỉ `ACCEPT`/`WARN` theo policy mới được đưa vào curated serving, không để consumer tự truy cập vùng quarantine để “điền dữ liệu cho đủ”.

## 3. Ma trận chính sách dựa trên rủi ro và khả năng phục hồi

### 3.1. Hai trục quan trọng

1. **Mức độ nghiêm trọng của hậu quả (impact/severity):** dữ liệu sai có thể gây mất tiền, gửi nhầm dữ liệu riêng tư, phá quan hệ, sai báo cáo, hay chỉ giảm trải nghiệm?
2. **Mức chắc chắn/khả năng giải quyết (evidence/remediability):** vi phạm đã xác nhận hay chỉ nghi ngờ? Có nguồn đối chiếu, có thể sửa có kiểm toán không?

| Severity | Bằng chứng/khả năng xử lý | Hành động minh họa | Lưu ý |
| --- | --- | --- | --- |
| INFO/LOW | PASS, lỗi không quan trọng | ACCEPT hoặc WARN | Có thể vẫn ghi profile metrics. |
| LOW/MEDIUM | FAIL rõ nhưng field tùy chọn | WARN theo policy | Không tự động sửa raw. |
| HIGH | FAIL chắc chắn, không được công bố | REJECT | Ghi lý do, phản hồi producer. |
| HIGH/CRITICAL | Nghi ngờ dữ liệu sai nhưng cần điều tra | QUARANTINE | Giữ để đối soát; không dùng phục vụ nghiệp vụ. |
| CRITICAL | Vi phạm được xác nhận, có side effect/rủi ro nghiêm trọng | REJECT + incident, hoặc QUARANTINE + incident theo quy trình | Cấm downstream side effect. |
| Bất kỳ | `CHECK_ERROR` ở rule bắt buộc | HOLD/QUARANTINE hoặc gate pipeline | Lỗi phép kiểm **không chứng minh record fail**. |
| Bất kỳ | Kỳ `PENDING`, chưa đến hạn chốt | Giữ PENDING; chưa quyết định cuối cùng | Không tự đếm là FAIL. |

Ma trận chỉ là khung thảo luận. Chính sách thực phải dựa trên **data contract, luật, mức phụ thuộc và quyết định của owner**, có version.

### 3.2. Phân loại lỗi ví dụ

| Rule | Loại lỗi | Mức đề xuất | Action theo trường hợp | Điều phải kiểm |
| --- | --- | --- | --- | --- |
| `optional_note_not_null` | Đầy đủ | LOW | WARN | Ghi chú có thật sự bắt buộc? |
| `order_currency_allowed` | Hợp lệ | HIGH | REJECT/QUARANTINE | Có sai đơn vị, source contract đổi? |
| `amount_matches_ledger` | Chính xác | CRITICAL | QUARANTINE, gate báo cáo | Đối soát ledger đúng snapshot/as-of. |
| `order_customer_fk_exists` | Nhất quán/tham chiếu | MEDIUM/HIGH | QUARANTINE tới khi parent được xác nhận | Parent có thể đến muộn? |
| `payment_idempotency` | Duy nhất | CRITICAL nếu side effect lặp | Chặn side effect + incident | Retry vật lý khác double charge. |
| `delivered_before_deadline` | Kịp thời | Tuỳ use case | WARN/GATE_FAILED | Dữ liệu có deadline bắt buộc không? |
| `email_is_authorized_for_marketing` | Quyền sử dụng | CRITICAL/mandatory | Không phát hành cho marketing | Permission/consent không phải format validation. |

**Không dùng bảng này làm policy toàn công ty.** Cùng một mã vùng mới có thể được chấp nhận trong báo cáo phân tích nhưng không được phép phát hành chứng từ giao hàng.

### 3.3. Không bù lỗi critical bằng tỷ lệ đạt chung

Giả sử batch có:

~~~text
received logical records  = 100000
valid under generic checks = 99999
one confirmed double-charge side effect = 1
generic pass rate = 99.999%
~~~

**Tỷ lệ 99,999% không tự làm batch được phép release.** Nếu chính sách quy định `confirmed_double_charge_count > 0` là hard gate, kết quả phải **BLOCKED_BY_CRITICAL_RULE**.

Hãy tách:

\[
\text{score hoặc pass rate}\neq\text{release permission}.
\]

Một rule có trọng số nhỏ nhưng vi phạm nghiêm trọng có thể chặn toàn bộ đầu ra phụ thuộc; không nhất thiết kéo điểm tổng về 0 mới được coi là chặn.

## 4. Xác định chính xác “chấp nhận được” và “phải giữ lại”

### 4.1. ACCEPT: yêu cầu đủ điều kiện

Chỉ ACCEPT khi:

- Tập rule bắt buộc cho **asset/field/usage** đã được xác định và thực thi trên đúng snapshot.
- Những rule bắt buộc **PASS** hoặc có ngoại lệ hợp lệ đã phê duyệt.
- Không có lệnh chặn pháp lý/consent, identity conflict, dữ liệu mất nguồn quan trọng hoặc critical gate.
- Không có `CHECK_ERROR` trong các phép kiểm mà policy yêu cầu thành công.
- Bản ghi có **entity grain, identity key, version** chính xác để downstream không nhân bản.

Trạng thái `ACCEPT` cho bản ghi không thay thế **batch-level completeness**: có thể mọi bản ghi nhận được đều đạt nhưng **cả một file nguồn khác không đến**.

### 4.2. WARN: phát hành có điều kiện, không im lặng

WARN cần chỉ rõ:

~~~text
warning_code     = OPTIONAL_DELIVERY_NOTE_MISSING
impact_scope     = order display; not payment settlement
allow_usage      = analytics, support_search
disallow_usage   = none for this optional field
warning_owner    = data-steward-order
due_date         = (policy-defined, if required)
source_snapshot  = DQ-SNAP-20261205
policy_version   = IH-v1
~~~

Nếu người dùng dữ liệu không đọc được warning metadata, việc WARN có thể trở thành **ACCEPT ngầm**, gây mất khả năng kiểm soát. API/data contract cần công bố trạng thái field/record hoặc giữ warning ledger và chặn usage không được phép.

**Không nâng WARN lên ACCEPT chỉ vì warning đã quá hạn**; có thể cần escalated remediation.

### 4.3. REJECT: rõ ràng, phản hồi được và có căn cứ

REJECT phù hợp khi lỗi xác định, không được sử dụng và **nguồn cần sửa rồi gửi lại**. Ví dụ `currency='??'` trong sự kiện thanh toán đã được phân loại invalid theo contract, hoặc bản ghi không có key bắt buộc khiến không thể xác định sự kiện logic.

Một phản hồi producer nên có **mã lỗi máy đọc được**, ví dụ:

~~~text
producer_receipt_ref = ...
decision             = REJECT
reason_code          = CURRENCY_DOMAIN_INVALID
field_path           = /currency
contract_version     = payment-v4
policy_version       = IH-v1
replay_method        = correct-and-resubmit-with-stable-source-identity
~~~

Tránh trả raw value chứa PII hoặc thông tin bí mật. Nếu giá trị đang có `NULL` và không thể xác định logical ID, lưu **receipt reference** an toàn để giải thích, không dùng `hash(NULL)` như một business key.

### 4.4. QUARANTINE: chưa phát hành, có kế hoạch giải quyết

Quarantine nên được dùng khi có đường hướng xử lý:

- Kiểm tra lại bằng nguồn có thẩm quyền hoặc dữ liệu parent đến muộn.
- Human review trên xung đột không đủ bằng chứng.
- Sửa mapping/schema qua version mới.
- Bổ sung field được phép từ nguồn và gửi lại.
- Đối soát sự kiện replay/duplicate và side effect.

Quarantine vô thời hạn không có owner/SLA là **nợ dữ liệu không được xử lý**, không phải một phương án kiểm soát hoàn chỉnh.

### 4.5. CHECK_ERROR không biến thành “một loại record xấu”

Ví dụ registry country code đang timeout. Hệ thống không thể kết luận `country='VN'` sai hay đúng. Nếu rule thuộc nhóm bắt buộc:

~~~text
rule_outcome    = UNKNOWN
evaluation_state = CHECK_ERROR
decision_state  = HOLD_FOR_RETRY / CHECK_ERROR
publish_allowed = FALSE
~~~

Theo policy an toàn, có thể giữ tạm trong khu cách ly kỹ thuật hoặc queue retry **có giới hạn**. Không cộng những record ấy vào `invalid_count` như lỗi dữ liệu được xác nhận; báo riêng `check_error_count`.

## 5. Chính sách quyết định có thứ tự ưu tiên

### 5.1. Thu thập tất cả bằng chứng trước khi ra action

Mỗi rule tạo kết quả có dạng:

~~~text
rule_id / rule_version
rule_outcome: PASS | FAIL | UNKNOWN | NOT_APPLICABLE
evidence_state: CONFIRMED | SUSPECTED | UNVERIFIABLE
severity: INFO | LOW | MEDIUM | HIGH | CRITICAL
failure_mode / field_path
is_mandatory
is_hard_gate
suggested_action
source_snapshot_id / observed_at
reason_code / evidence_ref
~~~

Không để rule được chạy đầu tiên tự quyết cả batch. Khi có **2 warning, 1 critical violation**, kết quả phải dựa vào **thứ tự ưu tiên đã định nghĩa**, bất kể thứ tự JDBC/Kafka/SQL trả về.

### 5.2. Thứ tự ví dụ có tính xác định

1. **SUPPRESSION / quyền sử dụng dữ liệu / security gate**: lệnh xóa/giới hạn xử lý đã được phê duyệt phải được thi hành trước; không cho các quyết định khác khôi phục dữ liệu bị chặn.
2. **Lỗi phép đo hoặc thiếu đầu vào bắt buộc**: `CHECK_ERROR / PENDING / MISSING_MANIFEST` không thể trở thành ACCEPT; giữ trạng thái rõ ràng và không publish.
3. **Critical được xác nhận**: chặn downstream, incident. Theo chính sách cụ thể chọn `REJECT` nếu không có đường sửa trong pipeline, hoặc `QUARANTINE` nếu cần giữ để đối soát.
4. **High/medium được xác nhận**: `REJECT` hoặc `QUARANTINE` dựa trên recoverability và downstream.
5. **Lỗi không chặn**: `WARN` nếu được phép publish có điều kiện.
6. **Không có vi phạm**: `ACCEPT`, với điều kiện batch/product gate riêng cũng đạt.

**Ưu tiên không đồng nghĩa một dòng chỉ có một lý do**: cần giữ **mọi reason code** và critical findings, kể cả khi action cuối là QUARANTINE. Nếu rule tùy chọn lỗi kiểm tra nhưng không ảnh hưởng tính cho phép, policy có thể cho WARN kèm đánh dấu check error của rule tùy chọn; **bắt buộc ghi rõ quy tắc nào được phép bỏ qua lỗi đo**.

### 5.3. Cổng publish khác action của từng bản ghi

Một lô có thể có 99.900 bản ACCEPT/WARN và 100 bản REJECT. Nếu product contract là “chỉ cần dữ liệu order hợp lệ, bỏ qua đơn lỗi với báo cáo số lượng đầy đủ”, phần hợp lệ có thể publish **kèm số record bị loại và cảnh báo**. Nhưng nếu product là **tổng tiền đối soát** bắt buộc đủ 100% logical payments, cả báo cáo có thể `BATCH_GATE_FAILED`.

Không đưa một **file aggregate thiếu 100 bản ghi** ra downstream mà vẫn ghi “completeness 100%” chỉ vì tất cả các dòng *đã giữ lại* đều hợp lệ.

## 6. Quy tắc và các chiều DATA_QUALITY

| Chiều | Ví dụ rule | Khi lỗi cần làm rõ |
| --- | --- | --- |
| **Đầy đủ** | Khóa order không được rỗng; lô phải nhận đủ manifest. | Thiếu một field khác mất cả nguồn; NULL khác explicit clear. |
| **Hợp lệ** | Enum currency/format/giới hạn số hợp đồng. | Đúng regex chưa chắc đúng thực thể hay mục đích. |
| **Chính xác** | Số tiền đối soát ledger, địa chỉ so nguồn có thẩm quyền. | Lỗi chắc chắn hay thiếu nguồn tham chiếu? |
| **Nhất quán** | Mối quan hệ order/customer hợp lệ tại cùng snapshot. | Parent đến muộn có thể là pending chứ chưa sai vĩnh viễn. |
| **Duy nhất** | Mỗi logical payment được xử lý một lần. | Broker redelivery khác business side-effect trùng. |
| **Kịp thời** | Đến trước deadline, watermark đầy đủ. | Không được dùng `ingested_at` làm event time tùy ý. |

**Thứ tự xử lý cũng phụ thuộc phép đo**: một bản ghi có currency sai làm amount khó đối soát, nhưng không vì vậy mà hệ thống kết luận amount chắc chắn không chính xác. Có thể ghi `ACCURACY_UNVERIFIABLE` sau `VALIDITY_FAIL` nếu accuracy cần canonical currency hợp lệ.

### 6.1. Các loại NULL cần phân biệt

| Trạng thái | Ví dụ | Nguy cơ nếu “điền ngược” |
| --- | --- | --- |
| `MISSING` | Producer không gửi field bắt buộc. | Ẩn lỗi completeness. |
| `NOT_APPLICABLE` | Field không áp cho loại giao dịch. | Đẩy false reject. |
| `EXPLICITLY_CLEARED` | Người dùng chủ động xóa phone. | Phục hồi dữ liệu đã xóa trái ngữ nghĩa. |
| `ERASURE_REQUIRED` | Quyền dữ liệu yêu cầu hủy/giới hạn xử lý. | Vi phạm quyền nếu khôi phục từ snapshot cũ. |
| `CHECK_ERROR` | Lookup nguồn kiểm tra thất bại. | Xem lỗi hệ thống thành dữ liệu thiếu. |
| `PENDING` | Batch chưa complete, parent chưa đến đúng kỳ vọng. | Từ chối quá sớm hoặc cho qua quá sớm. |

Một giá trị `NULL` không đủ để suy các trạng thái. Cần **source contract và event state** riêng.

## 7. Thiết kế threshold: tỷ lệ lỗi không đủ để quyết định

### 7.1. Record rate, batch rate và critical count

Giả sử lô A:

~~~text
eligible logical records    = 10_000
accepted                    = 9_500
warned                      =   300
rejected                    =   150
quarantined                 =    50
confirmed critical records  =     0
~~~

Nếu các action được quyết định **loại trừ nhau** trên đúng một logical record và tổng đã được đánh giá đầy đủ:

\[
10.000=9.500+300+150+50.
\]

Các tỷ lệ trên tập được đánh giá:

\[
\begin{aligned}
\operatorname{AcceptRate}&=9.500/10.000=95\%,\\
\operatorname{WarnRate}&=300/10.000=3\%,\\
\operatorname{RejectRate}&=150/10.000=1{,}5\%,\\
\operatorname{QuarantineRate}&=50/10.000=0{,}5\%.
\end{aligned}
\]

**Không xem tỷ lệ reject 1,5% là tự động cho phép release**. Có thể contract yêu cầu ít hơn 0,1%, hoặc một nguồn ngân hàng thiếu hoàn toàn chưa nằm trong 10.000 record nhận được. Gate riêng:

~~~text
publish_allowed =
    all_required_sources_complete
    AND check_error_count = 0
    AND confirmed_critical_side_effect_count = 0
    AND reject_rate <= approved_limit
    AND quarantine_rate <= approved_limit
    AND rule_specific_constraints_satisfied
~~~

Những giới hạn chỉ có ý nghĩa khi được **phê duyệt, version hóa và có đúng mẫu số**.

### 7.2. Cách đếm đối với rule khác nhau

| Chỉ số | Tử số | Mẫu số | Bẫy |
| --- | --- | --- | --- |
| `invalid_currency_rate` | Record có currency invalid. | Record **phải có currency hợp lệ**. | Loại currency NULL trước khi đo để tăng điểm giả. |
| `duplicate_receipt_rate` | Physical receipts nhận dư. | Tổng receipts. | Không tương đương double-charge rate. |
| `double_side_effect_count` | Payment logic có side effect bị lặp, đã xác minh. | Có thể báo count tuyệt đối và tổng payments logic. | Một lỗi cũng có thể chặn. |
| `customer_fk_mismatch_rate` | Fact không tìm được parent ở snapshot đúng. | Fact bắt buộc tham chiếu, đủ điều kiện kiểm. | Parent có thể đến muộn. |
| `stale_record_rate` | Record vi phạm freshness SLA. | Record **phải sẵn sàng** trước deadline. | Chỉ tính trên record đã ready. |
| `check_error_rate` | Rule executions không hoàn tất do lỗi kiểm tra. | Rule executions kỳ vọng. | Không coi đây là lỗi dữ liệu xác nhận. |

### 7.3. Ít dữ liệu và tỷ lệ biến động mạnh

Một nguồn mới có 1 REJECT trên 2 record: tỷ lệ **50%** nhưng độ bất định cao. Một nguồn lớn có 1.000 REJECT trên 1 triệu record: tỷ lệ **0,1%**, nhưng số lượng và tác động có thể lớn.

Nên báo **count, denominator, support** cùng tỷ lệ, và đánh giá ngưỡng theo severity. Khi số mẫu quá nhỏ:

- Có thể trả `LOW_SUPPORT` đối với suy luận tỷ lệ dài hạn.
- Có thể chuyển human review.
- **Không bỏ qua vi phạm critical đã xác minh** chỉ vì ít mẫu.
- Có thể dùng Wilson interval hoặc mô hình Bayesian phù hợp để ước lượng rate, nhưng không được dùng “làm trơn” để che action đối với record cụ thể.

### 7.4. Quy tắc ngưỡng hard và soft

| Loại | Ví dụ minh họa | Đầu ra |
| --- | --- | --- |
| **Hard field rule** | Payment `idempotency_key` bắt buộc. | Thiếu → REJECT/QUARANTINE theo contract. |
| **Hard batch gate** | Không có side effect thanh toán lặp đã xác minh. | Một trường hợp → BLOCK batch/report phụ thuộc. |
| **Soft record rule** | Thiếu ghi chú tùy chọn. | WARN và tạo remediation backlog. |
| **Soft batch threshold** | Trên 2% WARN về mã phụ trợ. | Cảnh báo owner, vẫn có thể publish. |
| **Completeness gate** | Manifest nguồn bắt buộc phải COMPLETE trước chốt. | PENDING/CHECK_ERROR → không phát hành bản chốt. |
| **Time-based escalation** | Quarantine chưa review sau SLA. | Escalate; không tự động ACCEPT. |

## 8. Thiết kế vùng cách ly (quarantine) bền vững

### 8.1. Quarantine khác thư mục “lỗi để đấy”

Kho cách ly cần giữ **tham chiếu tới bản gốc**, tình trạng, nguyên nhân, người chịu trách nhiệm và phiên bản chính sách. Có thể lưu raw an toàn tại một kho riêng được mã hóa, còn bảng hoạt động chỉ lưu **opaque reference**.

~~~text
quarantine_id
tenant_id / source_system / logical_event_ref
raw_object_ref / raw_content_hash (khi được phép)
source_event_id / source_revision
ingest_run_id / source_snapshot_id / as_of
policy_version / rule_versions
violation_codes / severity / evidence_refs
quarantine_reason / decision_id
first_detected_at / last_checked_at
quarantine_state / retry_count
owner_team / due_at / escalation_at
resolution_type / approved_by / resolved_at
release_event_ref / release_version
~~~

**Không đặt dữ liệu cá nhân, bí mật thanh toán hoặc token đăng nhập trong free-form logs**. Mã hash một giá trị PII có entropy thấp cũng có thể bị dò ngược; cần kiến trúc bảo mật và quyền truy cập thực tế, không coi “đã hash” là vô danh.

### 8.2. Vòng đời quarantine

~~~text
OPEN
  ├─> WAITING_FOR_SOURCE      -- thiếu parent/reference hoặc correction
  ├─> RETRY_PENDING           -- transient lookup/system problem
  ├─> UNDER_REVIEW            -- cần quyết định thủ công
  ├─> CORRECTION_PROPOSED     -- có bản sửa nhưng chưa kiểm lại
  └─> ESCALATED               -- quá SLA/rủi ro cao

CORRECTION_PROPOSED -> REVALIDATING
REVALIDATING -> RELEASED            (khi đủ phép kiểm/gate)
REVALIDATING -> OPEN / UNDER_REVIEW (nếu còn lỗi)
UNDER_REVIEW -> REJECTED_AFTER_REVIEW
OPEN / UNDER_REVIEW -> ERASED_BY_POLICY (khi luật/quyền yêu cầu)
~~~

**Không có transition `OPEN -> RELEASED` không qua kiểm tra lại**. Nếu chỉ bổ sung parent, cần xác minh lại referential integrity và các rule phụ thuộc. Khi policy đổi, recompute theo version được duyệt và lưu decision cũ.

### 8.3. Định nghĩa quarantine SLA

Ví dụ:

| Severity | Mục tiêu xử lý (minh họa) | Hành động quá hạn |
| --- | --- | --- |
| CRITICAL | Ưu tiên ngay theo incident response SLA. | Pager/escalation, chặn side effects. |
| HIGH | Theo SLA nghiệp vụ, ví dụ trong ngày làm việc. | Chuyển owner/risk review. |
| MEDIUM | Theo chu kỳ steward, ví dụ 2 ngày làm việc. | Nhắc owner và tăng priority. |
| LOW | Theo backlog hoạch định. | Xu hướng, số lượng và age. |

Đây **không phải thời hạn bắt buộc của pháp luật**; cần áp SLA riêng và tránh tự động phát hành vì hết hạn.

### 8.4. Quản trị quyền truy cập và retention

- Tách quyền **xem metadata**, **xem payload**, **sửa source**, **phê duyệt release**.
- Reviewer chỉ thấy dữ liệu tối thiểu để quyết định; record nhạy cảm cần masking/redaction.
- Audit mọi lần truy cập/sửa trạng thái; áp nguyên tắc least privilege.
- Giới hạn retention theo loại tài sản và yêu cầu pháp lý; xử lý **erasure/suppression** kể cả dữ liệu raw, quarantine và snapshot khi bắt buộc.
- Không copy payload lỗi sang email/chat/issue tracker không có quyền phù hợp.
- Giới hạn số lần retry, thiết kế dead-letter/quarantine độc lập để không gây vòng lặp vô tận.

## 9. Kiến trúc xử lý: rõ ranh giới record và batch

### 9.1. Quy trình hai giai đoạn

**Giai đoạn 1 — classify record:** với từng logical event, chạy rule bắt buộc và rule mềm, ghi kết quả kèm evidence. Policy engine suy action cuối cùng **có thể tái hiện**, ghi reason codes.

**Giai đoạn 2 — gate batch/product:** kiểm completeness manifest, độ phủ kiểm tra, chỉ số accept/warn/reject/quarantine, severity và SLA. Từ đó quyết định có publish curated dataset hay final report được không.

~~~mermaid
flowchart TD
    A[Nhận event theo tenant/source, lưu raw có kiểm soát] --> B[Khóa logical identity, snapshot và policy version]
    B --> C{Đủ manifest/nguồn kiểm tra?}
    C -->|Không| D[PENDING hoặc CHECK_ERROR, giữ không publish]
    C -->|Có| E[Chạy mandatory + advisory rules]
    E --> F[Thu thập rule outcomes và evidence]
    F --> G{Có quyền xóa/suppression hoặc gate bảo mật?}
    G -->|Có| H[Chặn sử dụng, xử lý policy quyền dữ liệu]
    G -->|Không| I{Rule bắt buộc UNKNOWN/CHECK_ERROR?}
    I -->|Có| J[Technical hold/quarantine, retry có giới hạn]
    I -->|Không| K{Có lỗi critical/high?}
    K -->|Có, cần điều tra/sửa| L[QUARANTINE + incident/review]
    K -->|Có, lỗi xác nhận không cho phép| M[REJECT + producer feedback]
    K -->|Không| N{Có lỗi mềm được cho phép?}
    N -->|Có| O[WARN + restricted usage/reason codes]
    N -->|Không| P[ACCEPT]
    P --> Q[Curated staging]
    O --> Q
    Q --> R{Batch/product gates đủ?}
    R -->|Không| S[BLOCK/PENDING: không công bố bản chốt]
    R -->|Có| T[Publish idempotent theo version]
    J --> U[Recheck / correct / authorized release]
    L --> U
    U --> E
~~~

### 9.2. Không suy ACCEPT từ việc không có dòng lỗi

Một bảng `violations` chỉ lưu FAIL. Nếu query không trả kết quả, có thể là:

- Tất cả rule đã PASS thật.
- Worker kiểm tra chưa chạy.
- Lookup service lỗi.
- Rule registry thiếu mandatory check.
- Source không gửi dữ liệu.

Vì vậy cần **expected rule manifest** và trạng thái `evaluation_state` cho từng rule/run. Chỉ khi mọi rule bắt buộc đã có kết quả hợp lệ mới được suy ACCEPT.

### 9.3. Không lẫn reject dữ liệu với reject transport

HTTP 400/422 từ API có thể là **từ chối đồng bộ** trước khi nhận; nhưng Kafka/topic ingestion đã ACK một message không có nghĩa nội dung được chấp nhận vào curated domain. Nên thiết kế **ack trạng thái tiếp nhận vật lý** và **outcome xử lý nghiệp vụ** riêng.

Một message đã được lưu raw thành công có thể có:

~~~text
transport_ack = ACKED
validation_decision = QUARANTINE
curated_published = FALSE
~~~

Nếu trộn ACK với ACCEPT, producer có thể không biết bản ghi bị cách ly; nếu tự NACK mọi record invalid trong hàng đợi at-least-once, một bản ghi không sửa được có thể bị gửi lại vô hạn.

## 10. Minh họa một batch quyết định

Một batch `ORD-20261205-A` có 1.000 logical orders, cả manifest và lookup snapshot đã COMPLETE. Rule policy minh họa:

| Nhóm | Số record | Đặc điểm nổi bật | Action |
| --- | ---: | --- | --- |
| Không có vi phạm | 960 | Tất cả mandatory checks đạt. | **ACCEPT** |
| Thiếu ghi chú tùy chọn | 20 | `optional_note` rỗng, không ảnh hưởng thanh toán. | **WARN** |
| Currency sai rõ ràng | 10 | `currency='??'`, không có mapping hợp lệ. | **REJECT** |
| FK đến customer chưa đối soát được | 8 | Parent có thể đến muộn, phải chờ xác minh. | **QUARANTINE** |
| Amount mâu thuẫn với ledger | 2 | Có thể ảnh hưởng tiền, cần investigation. | **QUARANTINE** |
| **Tổng** | **1.000** | Mỗi logical order có một action cuối. | |

Kết quả:

\[
\begin{aligned}
\operatorname{AcceptRate}&=960/1000=96\%,\\
\operatorname{WarnRate}&=20/1000=2\%,\\
\operatorname{RejectRate}&=10/1000=1\%,\\
\operatorname{QuarantineRate}&=10/1000=1\%.
\end{aligned}
\]

Nếu batch policy cho phép `WARN <= 3%`, `REJECT <= 1%`, nhưng **không cho release báo cáo thanh toán khi còn amount/ledger conflict**, thì lô **không thể phát hành báo cáo tài chính chốt**, mặc dù phần lớn bản ghi đã ACCEPT và tỷ lệ reject nằm trong giới hạn.

### 10.1. Hai output cần tách

~~~text
record_output:
    960 ACCEPT
     20 WARN
     10 REJECT
     10 QUARANTINE

product_decision:
    is_complete                 = true
    confirmed_critical_count   = 0
    unresolved_ledger_conflict = 2
    report_publish_state       = BLOCKED_BY_UNRESOLVED_CONFLICT
    nonfinancial_curated_path  = allowed only if its own contract permits
~~~

Đừng dùng `confirmed_critical_count=0` để kết luận hai conflict đã an toàn: **chưa xác nhận** không phải **đã bác bỏ**.

### 10.2. Sửa dữ liệu phải đổi bằng chứng, không sửa action tùy tiện

Nếu 8 customer parent xuất hiện ở snapshot sau, một job revalidation có thể đưa 8 record từ QUARANTINE thành ACCEPT sau khi kiểm lại mọi rule cần thiết. Không được chỉ `UPDATE action='ACCEPT'` vì một phép kiểm trước đó chưa đủ căn cứ.

Đối với 2 amount conflicts, cần xác minh nguồn có thẩm quyền, so version/rounding/currency, kiểm tra double side effect và có thể escalated đến bộ phận nghiệp vụ. Chúng có thể trở thành **CORRECTED_AND_RELEASED** hoặc **REJECTED_AFTER_REVIEW**, không nhất thiết thả đồng thời.

## 11. Mô hình dữ liệu phục vụ chính sách có thể tái lập

Để các ví dụ PostgreSQL dễ theo dõi, ta giả định mỗi run nhận một danh sách **logical records** của một tài sản, một snapshot và một `policy_version`. Các câu SQL là mô hình đào tạo; hệ thống sản xuất cần bổ sung transaction boundaries, quyền truy cập, partitioning và metadata run đầy đủ.

### 11.1. Registry chính sách quy tắc

~~~sql
CREATE TABLE dq_handling_rule_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    allow_not_applicable BOOLEAN NOT NULL DEFAULT FALSE,
    severity TEXT NOT NULL CHECK (
        severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
    ),
    fail_action TEXT NOT NULL CHECK (
        fail_action IN ('WARN', 'REJECT', 'QUARANTINE')
    ),
    critical_gate BOOLEAN NOT NULL DEFAULT FALSE,
    policy_owner TEXT NOT NULL,
    PRIMARY KEY (policy_version, asset_id, rule_id),
    CONSTRAINT chk_critical_action CHECK (
        NOT critical_gate OR severity = 'CRITICAL'
    )
);
~~~

**Lưu ý:** `critical_gate` ở đây yêu cầu severity CRITICAL; nó không có nghĩa một rule không critical không thể chặn vì ngưỡng batch. Một rule `mandatory=TRUE` cũng có thể `fail_action='WARN'` nếu nghiệp vụ cho phép giá trị vi phạm nhưng **không được bỏ qua phép kiểm**; mandatory nghĩa là **bắt buộc chạy/biết kết quả**, không đồng nghĩa bắt buộc REJECT.

### 11.2. Registry bản ghi kỳ vọng và kết quả kiểm tra

~~~sql
CREATE TABLE dq_run_records (
    run_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, logical_event_key
    )
);

CREATE TABLE dq_rule_checks (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    check_state TEXT NOT NULL CHECK (
        check_state IN ('COMPLETE', 'PENDING', 'CHECK_ERROR')
    ),
    rule_outcome TEXT NOT NULL CHECK (
        rule_outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'CONFIRMED', 'SUSPECTED', 'UNVERIFIABLE'
        )
    ),
    reason_code TEXT,
    evidence_ref TEXT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, logical_event_key
    )
    REFERENCES dq_run_records (
        run_id, tenant_id, source_system, logical_event_key
    ),
    CONSTRAINT chk_complete_outcome CHECK (
        (
            check_state = 'COMPLETE'
            AND rule_outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            check_state <> 'COMPLETE'
            AND rule_outcome = 'UNKNOWN'
        )
    )
);
~~~

**Các hợp đồng quan trọng:**

1. `logical_event_key` đã được xác nhận khác rỗng theo schema hoặc dùng **opaque safe envelope identity** được tách ra nếu payload thiếu business key. Không dùng cùng chuỗi `UNKNOWN` cho tất cả record thiếu key; chúng vẫn cần receipt identifier riêng trong vùng lỗi.
2. `dq_run_records` phải đến từ **một run manifest đã chốt**; không tự coi “mọi record trong bảng” là toàn bộ nguồn kỳ vọng. Nếu một source biến mất, phải phát hiện ở **run/source manifest** trước.
3. Một run có thể gồm nhiều tenant/source nhưng **không được ghép lẫn** rule outcomes giữa tenant hoặc logical keys.
4. `source_snapshot_id` phải nhất quán với một snapshot được phiên bản hóa theo run; DDL đơn giản chưa áp ràng buộc cross-row. Hệ thống thật cần run metadata và validation riêng.
5. `dq_rule_checks` chỉ lưu **một outcome cuối** cho một record/rule/run. Những lần thử và các failure/retry events nên lưu trong **audit attempt log** riêng, không ghi đè mà mất lịch sử.
6. `evidence_state='SUSPECTED'` không chứng minh bản ghi sai. Khi rule outcome FAIL nhưng evidence chưa xác nhận, policy engine có thể **QUARANTINE để review**, không REJECT như lỗi đã chắc chắn.
7. `reason_code` phải là mã ổn định máy đọc được, không phải chuỗi chứa PII; `evidence_ref` trỏ tới kho có phân quyền.

### 11.3. Điều kiện hoàn tất run ở cấp batch

Ví dụ:

~~~sql
CREATE TABLE dq_run_manifest (
    run_id TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_logical_events BIGINT,
    source_watermark TIMESTAMPTZ,
    published_deadline TIMESTAMPTZ,
    PRIMARY KEY (run_id, tenant_id, source_system),
    CHECK (
        expected_logical_events IS NULL
        OR expected_logical_events >= 0
    )
);
~~~

Một **run manifest** cho những nguồn đã xuất hiện là chưa đủ để phát hiện nguồn bị mất hoàn toàn. Phải so với **registry nguồn bắt buộc** theo tenant/asset/business period. Những kỳ `NOT_EXPECTED` theo lịch được phê duyệt không phải nguồn thiếu; `PENDING` và `CHECK_ERROR` không được tính thành nguồn đã COMPLETE.

## 12. PostgreSQL: kiểm tra policy và coverage của các phép đo

### 12.1. Registry chưa có rule hoặc policy bất hợp lý

~~~sql
SELECT
    p.policy_version, p.asset_id,
    COUNT(*) AS configured_rules,
    COUNT(*) FILTER (WHERE p.mandatory) AS mandatory_rules,
    COUNT(*) FILTER (
        WHERE p.severity = 'CRITICAL'
          AND p.critical_gate
    ) AS critical_gate_rules,
    COUNT(*) FILTER (
        WHERE p.fail_action = 'WARN'
          AND p.severity = 'CRITICAL'
    ) AS critical_warn_configurations
FROM dq_handling_rule_policy AS p
WHERE p.policy_version = 'IH-v1'
GROUP BY p.policy_version, p.asset_id;
~~~

`critical_warn_configurations > 0` là **cảnh báo cần phê duyệt**, không phải lỗi cú pháp bắt buộc: có thể một rule CRITICAL có `critical_gate=TRUE` chặn riêng, còn `fail_action='WARN'` vô tình được cấu hình sai. Trước khi phát hành policy cần kiểm tra **quy tắc xung đột**, số lượng rule bắt buộc tối thiểu và danh mục asset kỳ vọng từ registry nghiệp vụ.

### 12.2. Phát hiện những rule bắt buộc không có kết quả

~~~sql
SELECT
    r.run_id,
    r.tenant_id,
    r.source_system,
    r.logical_event_key,
    p.rule_id,
    COALESCE(c.check_state, 'MISSING_RESULT')
        AS check_state,
    COALESCE(c.rule_outcome, 'UNKNOWN')
        AS rule_outcome,
    p.severity
FROM dq_run_records AS r
JOIN dq_handling_rule_policy AS p
  ON p.asset_id = r.asset_id
 AND p.policy_version = r.policy_version
 AND p.mandatory = TRUE
LEFT JOIN dq_rule_checks AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.logical_event_key = r.logical_event_key
 AND c.rule_id = p.rule_id
WHERE r.run_id = 'RUN-20261205'
  AND (
      c.rule_id IS NULL
      OR c.check_state <> 'COMPLETE'
      OR (
          c.rule_outcome = 'NOT_APPLICABLE'
          AND p.allow_not_applicable = FALSE
      )
  )
ORDER BY r.tenant_id, r.source_system,
         r.logical_event_key, p.rule_id;
~~~

**Ý nghĩa:**

- Bắt đầu từ **tập rule kỳ vọng**. Một rule không chạy sẽ tạo dòng `MISSING_RESULT`; không mất khỏi báo cáo.
- `PENDING` nghĩa là đang trong quá trình kiểm; không dùng như `FAIL`.
- `CHECK_ERROR` nghĩa là lỗi hệ thống đo; **không** tính vào số lỗi dữ liệu đã xác nhận.
- `NOT_APPLICABLE` chỉ hợp lệ nếu policy cho phép theo trường hợp; một rule bắt buộc không tự áp dụng cho mọi payload nếu có nhánh loại entity được định nghĩa trước.
- Truy vấn không thay thế kiểm tra **nguồn/manifest thiếu hoàn toàn**: nếu `dq_run_records` không có record, cần expected source grid cấp batch.

### 12.3. Số lượng theo trạng thái kiểm tra

~~~sql
SELECT
    r.asset_id, r.tenant_id, r.source_system,
    c.rule_id,
    c.check_state,
    c.rule_outcome,
    c.evidence_state,
    COUNT(*) AS checked_rule_record_pairs
FROM dq_run_records AS r
JOIN dq_rule_checks AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.logical_event_key = r.logical_event_key
WHERE r.run_id = 'RUN-20261205'
GROUP BY r.asset_id, r.tenant_id, r.source_system,
         c.rule_id, c.check_state, c.rule_outcome,
         c.evidence_state
ORDER BY r.asset_id, r.source_system,
         c.rule_id, c.check_state;
~~~

Đây là **rule-record pairs**, không phải số logical records lỗi. Một logical record FAIL ba rule sẽ xuất hiện **ba lần** ở tổng theo rule. Muốn đo số record bị ảnh hưởng, cần `COUNT(DISTINCT (tenant,source,logical_key))` hoặc sử dụng **record decisions** sau khi chốt action.

## 13. PostgreSQL: suy quyết định từ tất cả kết quả quy tắc

### 13.1. Quy ước hành động của ví dụ

Trong query này:

- `mandatory CHECK_ERROR/MISSING_RESULT/UNKNOWN` → **CHECK_ERROR** và giữ bản ghi, không tạo ACCEPT.
- `mandatory PENDING` → **PENDING**.
- `mandatory NOT_APPLICABLE` nhưng policy không cho phép → **CHECK_ERROR**.
- `FAIL + evidence=SUSPECTED` hoặc `UNVERIFIABLE` → **QUARANTINE**, không REJECT một cách chắc chắn.
- `FAIL CONFIRMED + critical_gate` → **QUARANTINE_CRITICAL** để incident/review, chặn publish; đây là **quyết định cục bộ của ví dụ**, có thể dùng REJECT nếu policy nghiệp vụ phê duyệt.
- Các `FAIL CONFIRMED` còn lại chọn theo action đã duyệt: ưu tiên **QUARANTINE > REJECT > WARN** khi cùng record có nhiều lỗi.
- Không có FAIL và mọi rule mandatory đã có kết quả → **ACCEPT**.

Nếu **critical đã xác nhận** cùng tồn tại với **bất kỳ mandatory CHECK_ERROR/PENDING**, trả **BLOCKED_WITH_GAPS** để không che sự cố đã rõ và cũng không giả vờ đã đo đủ.

Các rule `mandatory=FALSE` có kết quả PENDING/CHECK_ERROR trong ví dụ **không chặn** nếu policy của chúng cho phép; hệ thống production cần ghi `OPTIONAL_RULE_CHECK_ERROR` và xem xét tính đủ của policy.

### 13.2. Query phân loại có thứ tự ưu tiên

~~~sql
WITH evidence AS (
    SELECT
        r.run_id, r.asset_id, r.tenant_id,
        r.source_system, r.logical_event_key,
        r.policy_version, r.source_snapshot_id,
        p.rule_id, p.mandatory, p.allow_not_applicable,
        p.fail_action, p.severity, p.critical_gate,
        c.check_state, c.rule_outcome,
        c.evidence_state, c.reason_code,
        CASE
            WHEN p.mandatory AND (
                c.rule_id IS NULL
                OR c.check_state = 'CHECK_ERROR'
                OR (
                    c.check_state = 'COMPLETE'
                    AND c.rule_outcome = 'NOT_APPLICABLE'
                    AND NOT p.allow_not_applicable
                )
            ) THEN TRUE ELSE FALSE
        END AS required_check_error,
        CASE WHEN p.mandatory
              AND c.check_state = 'PENDING'
             THEN TRUE ELSE FALSE END AS required_pending,
        CASE WHEN c.check_state = 'COMPLETE'
              AND c.rule_outcome = 'FAIL'
             THEN TRUE ELSE FALSE END AS is_fail,
        CASE WHEN c.check_state = 'COMPLETE'
              AND c.rule_outcome = 'FAIL'
              AND c.evidence_state = 'CONFIRMED'
              AND p.critical_gate
             THEN TRUE ELSE FALSE END AS confirmed_critical
    FROM dq_run_records AS r
    JOIN dq_handling_rule_policy AS p
      ON p.policy_version = r.policy_version
     AND p.asset_id = r.asset_id
    LEFT JOIN dq_rule_checks AS c
      ON c.run_id = r.run_id
     AND c.tenant_id = r.tenant_id
     AND c.source_system = r.source_system
     AND c.logical_event_key = r.logical_event_key
     AND c.rule_id = p.rule_id
    WHERE r.run_id = 'RUN-20261205'
      AND r.policy_version = 'IH-v1'
),
by_record AS (
    SELECT
        run_id, asset_id, tenant_id, source_system,
        logical_event_key, policy_version,
        source_snapshot_id,
        COUNT(*) AS configured_rule_count,
        COUNT(*) FILTER (
            WHERE required_check_error
        ) AS mandatory_error_count,
        COUNT(*) FILTER (
            WHERE required_pending
        ) AS mandatory_pending_count,
        COUNT(*) FILTER (
            WHERE confirmed_critical
        ) AS confirmed_critical_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state IS DISTINCT FROM 'CONFIRMED'
        ) AS suspected_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'QUARANTINE'
        ) AS quarantine_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'REJECT'
        ) AS reject_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'WARN'
        ) AS warn_fail_count,
        ARRAY_REMOVE(
            ARRAY_AGG(DISTINCT CASE
                WHEN required_check_error
                    THEN rule_id || ':CHECK_ERROR'
                WHEN required_pending
                    THEN rule_id || ':PENDING'
                WHEN is_fail
                    THEN COALESCE(reason_code, rule_id || ':FAIL')
                ELSE NULL
            END), NULL
        ) AS reason_codes
    FROM evidence
    GROUP BY
        run_id, asset_id, tenant_id, source_system,
        logical_event_key, policy_version,
        source_snapshot_id
)
SELECT
    run_id, asset_id, tenant_id, source_system,
    logical_event_key, policy_version,
    source_snapshot_id,
    reason_codes,
    mandatory_error_count,
    mandatory_pending_count,
    confirmed_critical_count,
    CASE
        WHEN confirmed_critical_count > 0
         AND (
             mandatory_error_count > 0
             OR mandatory_pending_count > 0
         ) THEN 'BLOCKED_WITH_GAPS'
        WHEN confirmed_critical_count > 0
            THEN 'QUARANTINE_CRITICAL'
        WHEN mandatory_error_count > 0
            THEN 'CHECK_ERROR'
        WHEN mandatory_pending_count > 0
            THEN 'PENDING'
        WHEN suspected_fail_count > 0
          OR quarantine_fail_count > 0
            THEN 'QUARANTINE'
        WHEN reject_fail_count > 0
            THEN 'REJECT'
        WHEN warn_fail_count > 0
            THEN 'WARN'
        ELSE 'ACCEPT'
    END AS decision_state
FROM by_record
ORDER BY tenant_id, source_system, logical_event_key;
~~~

### 13.3. Những bảo đảm và giới hạn của query

1. Bắt đầu từ `dq_run_records JOIN policy` và **LEFT JOIN checks**, nên thiếu một rule bắt buộc tạo `required_check_error=TRUE`. Query dùng `COUNT(*) FILTER` để giữ **tất cả lý do** chứ không chọn lỗi đầu tiên.
2. `confirmed_critical` được xác nhận dựa vào `check_state='COMPLETE'`, `rule_outcome='FAIL'`, `evidence_state='CONFIRMED'` và `critical_gate=TRUE`. Một row `CHECK_ERROR` có `reason_code` nghiêm trọng **không tự là bằng chứng vi phạm critical**.
3. Khi rule outcome `NOT_APPLICABLE` và policy cho phép, rule đó **không làm record FAIL**. Nhưng phải kiểm tra điều kiện applicability được chứng minh bởi thuộc tính nghiệp vụ, không chỉ một tùy chọn do producer tự chọn để né kiểm tra.
4. `QUARANTINE_CRITICAL` và `BLOCKED_WITH_GAPS` **không thuộc bốn action phổ thông**: đó là trạng thái có rủi ro cao; tầng publish phải xử lý như **không được phép phát hành**.
5. Policy trong ví dụ quyết định **QUARANTINE trước REJECT** khi một record có hai lỗi khác nhau. Đây là lựa chọn nhằm giữ record để review; tổ chức có thể ưu tiên REJECT trong trường hợp vi phạm chắc chắn không thể sửa. Phải version hóa thứ tự.
6. Các phép kiểm không có trong registry **không được tự xuất hiện** trong kết quả; do đó **registry bắt buộc phải đầy đủ và đã được owner phê duyệt**. Nếu policy thiếu một critical rule, query không thể tự phát hiện từ bảng kết quả.
7. Trong query này, `source_snapshot_id` được giữ để audit. Nếu run có nhiều snapshot bất hợp lệ hoặc checks do phiên bản data contract khác, phải báo `INVALID_CONTEXT/CHECK_ERROR` trước khi tính action.
8. Mẫu đánh giá không bao gồm **suppression/erasure/consent gate** ở cấp thực thể; kiểm tra quyền phải đứng **trước phát hành** và có thể ghi đè action. Không dùng một `ACCEPT` từ query để vượt lệnh xóa đã duyệt.
9. Không được cung cấp `reason_codes` chứa raw PII ra API phổ thông. Dùng mã ổn định và opaque references; evidence chi tiết đặt ở kho phân quyền.

### 13.4. Tại sao không dùng “MAX(severity)” một mình?

Hai rule CRITICAL có thể khác nhau:

~~~text
R1: CRITICAL, FAIL CONFIRMED, double-charge side effect
R2: CRITICAL, UNKNOWN, checker registry unavailable
~~~

Lấy `MAX(severity)` cho cả hai không phân biệt **sự cố đã xác nhận** với **lỗi đo**. Cần cả outcome, evidence, recoverability, mandatory và hard gate. Severity chỉ mô tả hậu quả có thể có, không tự chứng minh vi phạm.

## 14. PostgreSQL: lưu decision và quarantine idempotent

### 14.1. Decision phải có khóa phiên bản và lý do

~~~sql
CREATE TABLE dq_record_decisions (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'QUARANTINE_CRITICAL', 'BLOCKED_WITH_GAPS',
            'CHECK_ERROR', 'PENDING', 'SUPPRESSED'
        )
    ),
    reason_codes TEXT[] NOT NULL,
    decision_fingerprint TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, policy_version
    )
);

CREATE TABLE dq_quarantine_items (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    quarantine_state TEXT NOT NULL CHECK (
        quarantine_state IN (
            'OPEN', 'UNDER_REVIEW', 'RETRY_PENDING',
            'CORRECTION_PROPOSED', 'REVALIDATING',
            'RELEASED', 'REJECTED_AFTER_REVIEW',
            'ERASED_BY_POLICY'
        )
    ),
    owner_team TEXT NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, policy_version
    )
);
~~~

**Ý nghĩa khóa:** cùng run/policy/record chỉ có **một decision cuối được công bố**. Một bản sửa hợp lệ hoặc thay policy phải được đánh giá ở **run/snapshot/version mới**, không ghi đè decision cũ để mất nguyên nhân. Với event không có business key, tạo envelope ID riêng được chấp thuận làm khóa **raw receipt**, và không coi đó là business dedupe key.

### 14.2. Insert idempotent không được che conflict

~~~sql
BEGIN;

INSERT INTO dq_record_decisions (
    run_id, tenant_id, source_system, logical_event_key,
    policy_version, source_snapshot_id, decision_state,
    reason_codes, decision_fingerprint, decided_at
)
VALUES (
    'RUN-20261205', 'A', 'ORDER_API', 'ord-1001',
    'IH-v1', 'DQ-SNAP-20261205',
    'QUARANTINE',
    ARRAY['CUSTOMER_FK_UNRESOLVED'],
    'sha256:example-policy-input-digest',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version
) DO NOTHING;

-- Sau khi INSERT hoặc gặp conflict, tầng ứng dụng PHẢI
-- SELECT bản đã lưu và so fingerprint/decision state.
-- Nếu cùng khóa nhưng fingerprint khác -> STOP/INCIDENT,
-- không lặng lẽ coi là cùng quyết định.
SELECT
    decision_state, decision_fingerprint,
    source_snapshot_id, reason_codes
FROM dq_record_decisions
WHERE run_id = 'RUN-20261205'
  AND tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND logical_event_key = 'ord-1001'
  AND policy_version = 'IH-v1';

COMMIT;
~~~

**Quan trọng:** đây là **mẫu minh họa transaction**, không phải một chương trình bảo đảm tương tranh đầy đủ. Cần so sánh fingerprint **trong transaction có kiểm soát isolation/lock** trước khi coi kết quả hợp lệ. Tên `sha256:example-policy-input-digest` là placeholder minh họa, **không phải hash được tính**; production phải tính digest chuẩn từ input immutable, version, canonical encoding có quy định và xử lý thay đổi policy.

**Không dùng `ON CONFLICT DO NOTHING` như “đã xử lý thành công”**. Nếu cùng logical key nhưng payload khác nhau, đây có thể là **payload conflict** cần điều tra; không tự bỏ bản thứ hai mà mất dấu vết.

### 14.3. Đưa đúng trạng thái vào quarantine

~~~sql
INSERT INTO dq_quarantine_items (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version,
    raw_object_ref, quarantine_state,
    owner_team, first_detected_at, due_at
)
SELECT
    d.run_id, d.tenant_id, d.source_system,
    d.logical_event_key, d.policy_version,
    r.raw_object_ref, 'OPEN',
    'data-stewards-orders',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP + INTERVAL '1 day'
FROM dq_record_decisions AS d
JOIN dq_run_records AS r
  ON r.run_id = d.run_id
 AND r.tenant_id = d.tenant_id
 AND r.source_system = d.source_system
 AND r.logical_event_key = d.logical_event_key
WHERE d.run_id = 'RUN-20261205'
  AND d.decision_state IN (
      'QUARANTINE', 'QUARANTINE_CRITICAL',
      'BLOCKED_WITH_GAPS', 'CHECK_ERROR'
  )
ON CONFLICT (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version
) DO NOTHING;
~~~

`due_at=1 day` và `owner_team` ở ví dụ là **tham số minh họa**, không áp cho mọi severity. Trong production phải tính SLA từ **severity, business calendar, quyền review và thời điểm sự cố**, theo chính sách được version hóa; nếu có `SUPPRESSED`/erasure, không đặt payload vào quarantine thông thường trái quyền xử lý.

### 14.4. Tại sao cần transactional outbox?

Nếu hệ thống:

1. Ghi `decision_state='ACCEPT'` vào database.
2. Gọi dịch vụ thanh toán hoặc publish Kafka.
3. Crash trước khi ghi “đã publish”.

Khi retry, hệ thống có thể **publish lại** hoặc thực thi side effect lần hai.

Một phương án là ghi **decision và outbox event trong cùng giao dịch database**, rồi một publisher riêng chuyển outbox sang bus. Consumer phải **idempotent theo event/decision version**. Outbox làm giảm khoảng hở giữa hai hành động, **không tự bảo đảm exactly-once đối với một dịch vụ ngoài**.

~~~sql
CREATE TABLE dq_decision_outbox (
    outbox_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);

-- Thực hiện CÙNG TRANSACTION sau khi xác nhận decision
-- đã lưu khớp fingerprint và batch/product gate cho phép.
INSERT INTO dq_decision_outbox (
    outbox_id, run_id, tenant_id, source_system,
    logical_event_key, policy_version,
    event_type, created_at
)
SELECT
    'IH:RUN-20261205:A:ORDER_API:ord-1002:IH-v1',
    d.run_id, d.tenant_id, d.source_system,
    d.logical_event_key, d.policy_version,
    'CURATED_RECORD_READY', CURRENT_TIMESTAMP
FROM dq_record_decisions AS d
WHERE d.run_id = 'RUN-20261205'
  AND d.tenant_id = 'A'
  AND d.source_system = 'ORDER_API'
  AND d.logical_event_key = 'ord-1002'
  AND d.policy_version = 'IH-v1'
  AND d.decision_state IN ('ACCEPT', 'WARN')
ON CONFLICT (outbox_id) DO NOTHING;
~~~

**Không chạy riêng INSERT này để vượt batch gate.** Điều kiện gate/permission phải được kiểm tra **trong cùng transaction hoặc bằng cơ chế version/atomic publish được thiết kế rõ**. Consumer vẫn cần lưu idempotency key đã xử lý để tránh side effects lặp khi broker gửi lại.

### 14.5. Release phải revalidate, không chỉ đổi cờ

Một bản ghi ở quarantine được sửa bằng một **source revision mới**. Quy trình:

1. Tạo **bản correction mới có source identity và lineage**, không sửa raw cũ.
2. Dùng policy/version có hiệu lực, khóa snapshot/as-of mới.
3. Chạy lại **mọi rule bắt buộc** và những rule phụ thuộc dữ liệu đã đổi.
4. Xác nhận kết quả `ACCEPT/WARN` đủ điều kiện cho **đúng usage**; kiểm lại suppression/consent trước publish.
5. Lưu decision mới, tham chiếu quarantine item cũ, reviewer và evidence.
6. Ghi outbox idempotent và cho curated consumer nhận đúng một version nghiệp vụ.
7. Ghi lịch sử giải phóng và tác động downstream; nếu đã phát sai cần restatement/correction.

Không được chỉ gọi `UPDATE dq_quarantine_items SET quarantine_state='RELEASED'` để xem như dữ liệu đã qua kiểm tra.

## 15. PostgreSQL: batch gate, expected source và dashboard

### 15.1. Số quyết định cuối theo nguồn

~~~sql
SELECT
    r.asset_id, d.tenant_id, d.source_system,
    d.decision_state,
    COUNT(*) AS logical_records
FROM dq_record_decisions AS d
JOIN dq_run_records AS r
  ON r.run_id = d.run_id
 AND r.tenant_id = d.tenant_id
 AND r.source_system = d.source_system
 AND r.logical_event_key = d.logical_event_key
WHERE d.run_id = 'RUN-20261205'
GROUP BY r.asset_id, d.tenant_id,
         d.source_system, d.decision_state
ORDER BY r.asset_id, d.source_system, d.decision_state;
~~~

Đây là số **logical records có decision được lưu**, không phải số rule FAIL. Một record `QUARANTINE` dù có năm lỗi cũng đếm **một**. Tỷ lệ action phải dùng mẫu số **số record đủ điều kiện được quyết định**, không lấy tổng rule failures.

### 15.2. Đối soát manifest và decision coverage

~~~sql
WITH recorded AS (
    SELECT run_id, tenant_id, source_system,
           COUNT(*) AS received_logical_records
    FROM dq_run_records
    WHERE run_id = 'RUN-20261205'
    GROUP BY run_id, tenant_id, source_system
),
decided AS (
    SELECT run_id, tenant_id, source_system,
           COUNT(*) AS decided_records,
           COUNT(*) FILTER (
               WHERE decision_state IN (
                   'PENDING', 'CHECK_ERROR', 'BLOCKED_WITH_GAPS'
               )
           ) AS not_final_records,
           COUNT(*) FILTER (
               WHERE decision_state IN (
                   'QUARANTINE', 'QUARANTINE_CRITICAL'
               )
           ) AS quarantine_records,
           COUNT(*) FILTER (
               WHERE decision_state = 'REJECT'
           ) AS reject_records
    FROM dq_record_decisions
    WHERE run_id = 'RUN-20261205'
    GROUP BY run_id, tenant_id, source_system
)
SELECT
    m.run_id, m.tenant_id, m.source_system,
    m.period_state, m.expected_logical_events,
    COALESCE(r.received_logical_records, 0)
        AS received_logical_records,
    COALESCE(d.decided_records, 0) AS decided_records,
    COALESCE(d.not_final_records, 0) AS not_final_records,
    COALESCE(d.quarantine_records, 0) AS quarantine_records,
    COALESCE(d.reject_records, 0) AS reject_records,
    CASE
        WHEN m.period_state <> 'COMPLETE'
            THEN m.period_state
        WHEN m.expected_logical_events IS NULL
            THEN 'MISSING_EXPECTATION'
        WHEN m.expected_logical_events IS DISTINCT FROM
             COALESCE(r.received_logical_records, 0)
            THEN 'RECONCILIATION_FAILED'
        WHEN COALESCE(r.received_logical_records, 0)
           <> COALESCE(d.decided_records, 0)
            THEN 'DECISION_COVERAGE_GAP'
        WHEN COALESCE(d.not_final_records, 0) > 0
            THEN 'DECISIONS_NOT_FINAL'
        ELSE 'MEASURED_AND_RECONCILED'
    END AS gate_precheck_state
FROM dq_run_manifest AS m
LEFT JOIN recorded AS r
  ON r.run_id = m.run_id
 AND r.tenant_id = m.tenant_id
 AND r.source_system = m.source_system
LEFT JOIN decided AS d
  ON d.run_id = m.run_id
 AND d.tenant_id = m.tenant_id
 AND d.source_system = m.source_system
WHERE m.run_id = 'RUN-20261205'
ORDER BY m.tenant_id, m.source_system;
~~~

**Không có manifest nghĩa là không xuất hiện trong truy vấn.** Trước khi sử dụng kết quả gate phải dựng **expected source grid từ registry nguồn bắt buộc**, LEFT JOIN `dq_run_manifest` và báo `MISSING_MANIFEST`. Đừng cho điểm hoàn tất chỉ vì mọi nguồn *đã đến* đều có trạng thái COMPLETE.

### 15.3. Tỷ lệ action từ quyết định đã chốt

~~~sql
WITH final_actions AS (
    SELECT
        tenant_id, source_system, decision_state
    FROM dq_record_decisions
    WHERE run_id = 'RUN-20261205'
      AND decision_state IN (
          'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
          'QUARANTINE_CRITICAL'
      )
)
SELECT
    tenant_id, source_system,
    COUNT(*) AS finalized_record_decisions,
    COUNT(*) FILTER (
        WHERE decision_state = 'ACCEPT'
    ) AS accepted,
    COUNT(*) FILTER (
        WHERE decision_state = 'WARN'
    ) AS warned,
    COUNT(*) FILTER (
        WHERE decision_state = 'REJECT'
    ) AS rejected,
    COUNT(*) FILTER (
        WHERE decision_state LIKE 'QUARANTINE%'
    ) AS quarantined,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE decision_state = 'REJECT'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS reject_rate_pct_on_finalized
FROM final_actions
GROUP BY tenant_id, source_system;
~~~

**Quan trọng về mẫu số:** truy vấn này tính **reject rate trên các record có action cuối**. Nó **không** chứng minh toàn bộ nguồn được đo, vì `PENDING/CHECK_ERROR` bị loại; do đó cần **công bố đồng thời precheck phần 15.2** và số source chưa có manifest. Với dashboard cho quyết định release, ưu tiên mẫu số từ **expected logical records** đã đối soát; nếu mẫu số không có căn cứ, hiển thị `UNKNOWN`, không tự báo 0% reject.

### 15.4. Chặn riêng sản phẩm tài chính

Một gate có thể là:

~~~text
all_required_sources = COMPLETE
all_required_record_checks = COMPLETE
manifest_expected_count = logical_received_count
decided_count = logical_received_count
critical_side_effect_count = 0  (đã xác minh)
unresolved_ledger_conflict_count = 0
reject_rate <= approved_limit
quarantine_rate <= approved_limit
no_active_suppression_or_security_prohibition
=> report_release = ALLOWED
~~~

Hệ thống nên dùng một **transactional gate decision** hoặc manifest phát hành có version. Không để dashboard hiện “96% ACCEPT” tự kích hoạt release nếu quy tắc ledger conflict yêu cầu **0 unresolved cases**.

### 15.5. Phát hiện nguồn vắng mặt bằng expected grid

Trong production, `expected_sources` phải đến từ registry có hiệu lực, không phải chỉ các nguồn đã gửi dữ liệu. SQL ngắn sau minh họa cách phát hiện một nguồn đã mất **cả manifest**:

~~~sql
WITH expected_sources AS (
    SELECT *
    FROM (VALUES
        ('RUN-20261205', 'A', 'ORDER_API'),
        ('RUN-20261205', 'A', 'BANK_SETTLEMENT')
    ) AS e(run_id, tenant_id, source_system)
)
SELECT
    e.run_id, e.tenant_id, e.source_system,
    m.period_state,
    m.expected_logical_events,
    CASE
        WHEN m.run_id IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN m.period_state = 'PENDING' THEN 'PENDING'
        WHEN m.period_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN m.period_state = 'COMPLETE'
            THEN 'COMPLETE'
        ELSE 'CHECK_ERROR'
    END AS source_state
FROM expected_sources AS e
LEFT JOIN dq_run_manifest AS m
  ON m.run_id = e.run_id
 AND m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
ORDER BY e.tenant_id, e.source_system;
~~~

Nếu `BANK_SETTLEMENT` không có dòng manifest, kết quả **MISSING_MANIFEST** — không biến nó thành “0 lỗi” hay “không có giao dịch”. Nếu registry phê duyệt nguồn không cần gửi trong ngày nghỉ, cần trạng thái **NOT_EXPECTED** có căn cứ theo business calendar, không suy ra từ sự vắng mặt.

## 16. Java 17+: policy engine với thứ tự ưu tiên có thể kiểm thử

Ví dụ Java sau minh họa một **decision engine thuần**: nhận policy và kết quả rule trên **một record logic ở một snapshot**, không truy cập database, không tự gọi dịch vụ bên ngoài. Vì là hàm thuần, với cùng đầu vào/phiên bản chính sách, nó trả cùng action và lý do.

Đầu vào đã được tầng tích hợp kiểm tra là cùng **tenant, asset, logical key, snapshot, run và policy version**. Đoạn mã còn có cổng `privacySuppressed` đại diện **một quyết định quyền sử dụng đã được xác minh**; ứng dụng thật phải lấy cổng này từ registry được phê duyệt, không từ cờ tự khai không đáng tin.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

enum Outcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

enum CheckState {
    COMPLETE, PENDING, CHECK_ERROR
}

enum EvidenceState {
    CONFIRMED, SUSPECTED, UNVERIFIABLE
}

enum Severity {
    INFO, LOW, MEDIUM, HIGH, CRITICAL
}

enum FailAction {
    WARN, REJECT, QUARANTINE
}

enum HandlingState {
    ACCEPT,
    WARN,
    REJECT,
    QUARANTINE,
    QUARANTINE_CRITICAL,
    CHECK_ERROR,
    PENDING,
    BLOCKED_WITH_GAPS,
    SUPPRESSED
}

record HandlingRule(
        String ruleId,
        boolean mandatory,
        boolean allowNotApplicable,
        Severity severity,
        FailAction actionOnConfirmedFail,
        boolean criticalGate) {}

record CheckResult(
        String ruleId,
        CheckState checkState,
        Outcome outcome,
        EvidenceState evidenceState,
        String reasonCode) {}

record HandlingDecision(
        HandlingState state,
        boolean eligibleForCuratedStaging,
        boolean requiresHold,
        List<String> reasonCodes) {}

final class RecordHandlingPolicyEngine {
    // Các check outcomes phải đến từ cùng một run/snapshot/policy.
    static HandlingDecision decide(
            List<HandlingRule> policies,
            List<CheckResult> results,
            boolean privacySuppressed) {

        if (policies == null || results == null) {
            throw new IllegalArgumentException(
                    "Policy and results required");
        }

        Map<String, HandlingRule> policyById = new HashMap<>();
        int mandatoryRules = 0;
        for (HandlingRule rule : policies) {
            if (rule == null || rule.ruleId() == null
                    || rule.ruleId().isBlank()
                    || rule.severity() == null
                    || rule.actionOnConfirmedFail() == null
                    || policyById.putIfAbsent(
                        rule.ruleId(), rule) != null) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate rule policy");
            }
            if (rule.criticalGate()
                    && (rule.severity() != Severity.CRITICAL
                        || !rule.mandatory())) {
                throw new IllegalArgumentException(
                        "Critical gate must be mandatory CRITICAL");
            }
            if (rule.mandatory()) {
                mandatoryRules++;
            }
        }
        if (policies.isEmpty() || mandatoryRules == 0) {
            throw new IllegalArgumentException(
                    "Missing mandatory rule registry");
        }

        Map<String, CheckResult> byId = new HashMap<>();
        for (CheckResult result : results) {
            if (result == null || result.ruleId() == null
                    || !policyById.containsKey(result.ruleId())
                    || result.checkState() == null
                    || result.outcome() == null
                    || result.evidenceState() == null
                    || byId.putIfAbsent(
                        result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                        "Unknown/duplicate/invalid rule result");
            }
            if (result.checkState() == CheckState.COMPLETE
                    && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                        "COMPLETE cannot be UNKNOWN");
            }
            if (result.checkState() != CheckState.COMPLETE
                    && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                        "Unfinished check must be UNKNOWN");
            }
        }

        // Chỉ dùng nếu quyền suppression đã được xác minh độc lập.
        if (privacySuppressed) {
            return new HandlingDecision(
                    HandlingState.SUPPRESSED,
                    false, true, List.of("APPROVED_SUPPRESSION"));
        }

        boolean missingOrError = false;
        boolean pending = false;
        boolean confirmedCritical = false;
        boolean suspectedFailure = false;
        boolean quarantineFailure = false;
        boolean rejectFailure = false;
        boolean warnFailure = false;

        Set<String> reasons = new HashSet<>();

        for (HandlingRule rule : policies) {
            CheckResult result = byId.get(rule.ruleId());
            if (result == null) {
                if (rule.mandatory()) {
                    missingOrError = true;
                    reasons.add(rule.ruleId() + ":MISSING_RESULT");
                } else {
                    reasons.add(rule.ruleId() + ":OPTIONAL_NOT_RUN");
                }
                continue;
            }
            if (result.checkState() == CheckState.CHECK_ERROR) {
                if (rule.mandatory()) {
                    missingOrError = true;
                }
                reasons.add(rule.ruleId() + ":CHECK_ERROR");
                continue;
            }
            if (result.checkState() == CheckState.PENDING) {
                if (rule.mandatory()) {
                    pending = true;
                }
                reasons.add(rule.ruleId() + ":PENDING");
                continue;
            }
            if (result.outcome() == Outcome.NOT_APPLICABLE) {
                if (!rule.allowNotApplicable()) {
                    missingOrError = true;
                    reasons.add(rule.ruleId()
                            + ":INVALID_APPLICABILITY");
                }
                continue;
            }
            if (result.outcome() == Outcome.PASS) {
                continue;
            }
            // Outcome.FAIL ở thời điểm này.
            reasons.add(
                    result.reasonCode() != null
                        && !result.reasonCode().isBlank()
                        ? result.reasonCode()
                        : rule.ruleId() + ":FAIL");

            if (result.evidenceState()
                    != EvidenceState.CONFIRMED) {
                suspectedFailure = true;
                continue;
            }
            if (rule.criticalGate()) {
                confirmedCritical = true;
                continue;
            }
            switch (rule.actionOnConfirmedFail()) {
                case QUARANTINE -> quarantineFailure = true;
                case REJECT -> rejectFailure = true;
                case WARN -> warnFailure = true;
            }
        }

        HandlingState state;
        if (confirmedCritical && (missingOrError || pending)) {
            state = HandlingState.BLOCKED_WITH_GAPS;
        } else if (confirmedCritical) {
            state = HandlingState.QUARANTINE_CRITICAL;
        } else if (missingOrError) {
            state = HandlingState.CHECK_ERROR;
        } else if (pending) {
            state = HandlingState.PENDING;
        } else if (suspectedFailure || quarantineFailure) {
            state = HandlingState.QUARANTINE;
        } else if (rejectFailure) {
            state = HandlingState.REJECT;
        } else if (warnFailure) {
            state = HandlingState.WARN;
        } else {
            state = HandlingState.ACCEPT;
        }

        boolean staged = state == HandlingState.ACCEPT
                || state == HandlingState.WARN;
        boolean hold = !staged;
        List<String> orderedReasons = reasons.stream()
                .sorted().toList();

        return new HandlingDecision(
                state, staged, hold, orderedReasons);
    }
}
~~~

### 16.1. Ý nghĩa của hành vi Java

1. **Chưa đủ thông tin**: một rule mandatory thiếu dòng kết quả tạo `CHECK_ERROR`; không cần một dòng `FAIL` giả mới chặn.
2. **Lỗi nghiêm trọng cộng lỗi đo**: `confirmedCritical=TRUE` và `missingOrError=TRUE` tạo `BLOCKED_WITH_GAPS`; giữ cả reason codes.
3. **Bằng chứng còn nghi ngờ**: `FAIL + SUSPECTED` tạo `QUARANTINE` để review; không REJECT như lỗi đã chứng minh.
4. **Rule kiểm tra tùy chọn bị lỗi**: không chặn record trong ví dụ, nhưng vẫn ghi `OPTIONAL_NOT_RUN`/`CHECK_ERROR` để dashboard và owner có thể theo dõi.
5. **SUPPRESSED**: ưu tiên trước mọi quyết định, kể cả ACCEPT; cổng này phải được xác minh theo quyền sử dụng dữ liệu, không do payload bất kỳ tự đặt.
6. **Quyết định deterministic**: reason codes được sort, không phụ thuộc thứ tự HashMap hoặc thứ tự rule trong danh sách.
7. **Không tự kết luận batch được publish**: `eligibleForCuratedStaging=TRUE` chỉ nói record có thể vào staging theo rule record. Manifest, batch gate, quyền downstream và idempotency vẫn phải kiểm riêng.
8. **Không tự sửa dữ liệu**: hàm không overwrite payload, không xóa record, không gọi gateway. Source correction và review cần quy trình tách biệt.
9. **Không mang khóa namespace**: hàm không có `tenantId`, `logicalKey`, `snapshotId` hay `policyVersion` để dễ tập trung vào chính sách; tầng tích hợp bắt buộc bảo đảm scope, tránh ghép kết quả của hai tenant.
10. **Không mã hóa hết policy thực tế**: quy tắc suppression, batch-level threshold, source completeness và exception approval là các gate riêng cần có version.

### 16.2. Ví dụ sử dụng

~~~java
import java.util.List;

List<HandlingRule> policy = List.of(
    new HandlingRule(
        "CURRENCY", true, false,
        Severity.HIGH, FailAction.REJECT, false),
    new HandlingRule(
        "OPTIONAL_NOTE", false, true,
        Severity.LOW, FailAction.WARN, false),
    new HandlingRule(
        "LEDGER_RECONCILIATION", true, false,
        Severity.CRITICAL, FailAction.QUARANTINE, true)
);

List<CheckResult> checks = List.of(
    new CheckResult(
        "CURRENCY", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null),
    new CheckResult(
        "OPTIONAL_NOTE", CheckState.COMPLETE,
        Outcome.FAIL, EvidenceState.CONFIRMED,
        "OPTIONAL_NOTE_MISSING"),
    new CheckResult(
        "LEDGER_RECONCILIATION", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null)
);

HandlingDecision decision =
    RecordHandlingPolicyEngine.decide(policy, checks, false);

// decision.state() = WARN
// decision.eligibleForCuratedStaging() = true
// decision.requiresHold() = false
// decision.reasonCodes() = [OPTIONAL_NOTE_MISSING]

List<CheckResult> uncertain = List.of(
    new CheckResult(
        "CURRENCY", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null),
    new CheckResult(
        "OPTIONAL_NOTE", CheckState.COMPLETE,
        Outcome.FAIL, EvidenceState.CONFIRMED,
        "OPTIONAL_NOTE_MISSING"),
    new CheckResult(
        "LEDGER_RECONCILIATION", CheckState.CHECK_ERROR,
        Outcome.UNKNOWN, EvidenceState.UNVERIFIABLE,
        "LEDGER_SOURCE_UNAVAILABLE")
);

HandlingDecision held =
    RecordHandlingPolicyEngine.decide(policy, uncertain, false);
// held.state() = CHECK_ERROR, không phải WARN hoặc ACCEPT.
~~~

Để chạy thử trong Java, đặt các enum/record và `RecordHandlingPolicyEngine` vào cùng package; phần demo trong `main` hoặc test method và khai báo import ở đầu file. **Đây là ví dụ logic**, không phải một dịch vụ production xử lý transaction bên ngoài.

## 17. Reprocess, human review và quyền giải phóng

### 17.1. Sửa tại nguồn hay sửa tại tầng xử lý?

| Nguyên nhân | Nơi sửa ưu tiên | Điều phải bảo toàn |
| --- | --- | --- |
| Payload thiếu ID | Producer/source gốc nếu có thể. | Raw receipt, source revision, reason_code, idempotency. |
| Mapping currency thiếu enum mới hợp lệ | Version hóa schema/mapping rồi revalidate. | Không tự chấp nhận unknown code trước phê duyệt. |
| Parent đến muộn | Chờ snapshot tham chiếu theo SLA, chạy lại lookup. | Valid time, source watermark, không gọi early orphan là final. |
| Amount không khớp ledger | Đối soát nguồn tài chính có thẩm quyền. | Chứng từ, currency, rounding, side effects, reviewer. |
| Duplicate physical receipt | Ingestion dedupe/idempotency. | Giữ receipt audit, không nhân business event. |
| Duplicate business side effect | Sửa transaction/dedupe, điều tra hậu quả. | Không chỉ xóa một raw row; xử lý hoàn tiền/correction nếu cần. |
| Rule tự sai | Sửa DQ rule/policy version, chạy lại kiểm tra. | Kết quả rule cũ để giải thích false reject. |
| Request erasure/suppression | Luồng privacy/governance. | Phạm vi quyền, không phục hồi từ backup/backfill trái chính sách. |

**Không nên coi việc sửa pipeline và việc sửa dữ liệu là cùng một thao tác.** Sửa regex hay code mapping có thể biến record từ FAIL thành PASS, nhưng vẫn cần chứng minh các record ấy thực sự đúng theo contract.

### 17.2. Reviewer được phép quyết định gì?

Một quyết định review cần:

~~~text
quarantine_ref / logical_key / tenant / field_scope
reviewer_role / reviewer_id / reviewed_at
evidence_refs / source_of_truth
review_outcome / reason_code
approved_policy_version / exception_expiry
proposed_correction_ref
revalidation_run_id / new_source_snapshot_id
downstream_impact / notification_status
~~~

Reviewer có thể **đánh giá một ngoại lệ đã được policy định nghĩa**, đề xuất sửa, yêu cầu producer cung cấp bằng chứng hoặc gửi điều tra sâu hơn. Không nên cho reviewer tự bỏ qua **security/privacy gate** hoặc thay đổi dữ liệu tài chính nếu không có quyền phù hợp.

### 17.3. Hạn chế override thủ công

- **Owner của policy** phê duyệt loại ngoại lệ nào được chấp nhận.
- **Reviewer** cung cấp bằng chứng trường hợp cụ thể.
- **Release approver** kiểm tra quy tắc và phạm vi phát hành khi rủi ro cao.
- Mọi override phải có **version, phạm vi, thời điểm và hạn sử dụng**.
- Hết hạn override → revalidate, không âm thầm cho PASS vô hạn.
- Nếu underlying entity matching bị phát hiện **false merge**, cần split/unmerge rồi đánh giá lại record liên quan, không chỉ đổi action của một field.

### 17.4. Sự khác biệt giữa retry và reprocessing

| Thao tác | Đầu vào | Điều kiện an toàn |
| --- | --- | --- |
| **Retry checker** | Cùng source snapshot/input, lỗi tạm thời. | Có retry cap/backoff, không gọi side effect. |
| **Revalidate correction** | Bản sửa hoặc source revision mới. | Rule/evidence đầy đủ, version mới, chính sách hiện hành. |
| **Replay ingestion** | Gửi lại event logic qua broker. | Business idempotency key, không tạo record/side effect lặp. |
| **Backfill historical** | Sự kiện kỳ quá khứ. | Phân biệt event/valid time và ingest time, giữ restatement. |
| **Release quarantine** | Decision mới đã qua gate. | Authority, audit, quyền sử dụng và atomically publish. |

Một retry technical có thể giữ **cùng run key** nhưng ghi attempts riêng. Một correction hợp lệ cần **run/snapshot/decision version mới**. Không ghi sửa kết quả cũ chỉ vì điểm score sau reprocess đẹp hơn.

### 17.5. Không tự sửa dữ liệu bằng suy đoán

| Cách “sửa” | Vì sao nguy hiểm? | Hành động tốt hơn |
| --- | --- | --- |
| Thay currency lạ thành VND mặc định | Có thể đổi số tiền. | Quarantine/reject, hỏi source. |
| Thêm `customer_id=0` cho tất cả NULL | Gộp dữ liệu nhiều người. | Reject/quarantine tùy scope, sửa nguồn. |
| Chọn DOB mới nhất trong hai giá trị khác nhau | `updated_at` không chứng minh DOB đúng. | Review nguồn có thẩm quyền. |
| Dùng `COALESCE(email_old,email_new)` sau user erasure | Phục hồi PII không được phép. | Tôn trọng suppression và quyền sử dụng. |
| Loại mọi outlier rồi cho PASS | Có thể xóa giao dịch thật. | Xác minh nguồn và giữ evidence. |
| Đánh dấu parent orphan vĩnh viễn khi parent đến muộn | Sai về timeliness/as-of. | PENDING/QUARANTINE với SLA và recheck. |

## 18. Giám sát vận hành và SLO cho việc xử lý dữ liệu lỗi

### 18.1. Chỉ số tối thiểu

| Metric | Đơn vị/mẫu số | Mục đích |
| --- | --- | --- |
| `logical_received_count` | Số event/bản ghi logic theo source/tenant/run. | Phân biệt business records với raw retries. |
| `expected_source_count` | Số source theo registry kỳ vọng. | Không mất nguồn khỏi dashboard. |
| `source_manifest_complete_pct` | Nguồn COMPLETE / nguồn được kỳ vọng cần gửi. | Trạng thái ingest cấp nguồn. |
| `decision_coverage_pct` | Logical records có decision hợp lệ / logical records được kỳ vọng hoặc nhận đã đối soát. | Không để record thiếu decision bị coi ACCEPT. |
| `accept_rate` | ACCEPT / finalized logical records đúng scope. | Phần được sử dụng bình thường. |
| `warn_rate` | WARN / finalized logical records. | Mức chất lượng có điều kiện. |
| `reject_rate` | REJECT / finalized logical records. | Lỗi xác nhận được từ chối. |
| `quarantine_rate` | QUARANTINE / finalized logical records. | Dữ liệu đang chặn để điều tra/sửa. |
| `pending_rule_count` | Số rule executions chưa kết thúc. | Theo dõi pipeline SLA. |
| `check_error_count` | Số rule-check failures do hệ thống đo. | Phân biệt lỗi kiểm tra với lỗi dữ liệu. |
| `critical_gate_count` | Critical violations được xác nhận / batch hoặc record. | Tránh bị che trong aggregate score. |
| `quarantine_backlog_count` | Số item chưa đóng, tách theo severity/source/age. | Nợ dữ liệu cần xử lý. |
| `quarantine_age_p95` | p95 tuổi item chưa giải quyết. | Đo SLA remediation. |
| `reprocess_success_pct` | Correction releases được revalidate thành công / số lần reprocess hợp lệ. | Kiểm soát chất lượng phục hồi. |
| `false_reject_rate` | Reject bị xác minh là sai / reject đã adjudicate. | Chất lượng rule/policy. |
| `unauthorized_release_count` | Số record bị phát hành trái gate, theo incident có chứng cứ. | Rủi ro bảo mật/chất lượng nghiêm trọng. |
| `late_source_correction_count` | Bản sửa tới sau thời điểm chốt. | Theo dõi timeliness và restatement. |

**Mẫu số phải được công bố rõ.** Nếu tất cả record đang PENDING, một query chỉ xét finalized rows sẽ cho `COUNT(*)=0` và không tạo nhóm trong kết quả. Dashboard vẫn phải hiển thị **PENDING, measured coverage và nguồn kỳ vọng**. Đừng để “không có row” đồng nghĩa “không có lỗi”.

### 18.2. Cảnh báo theo nguyên nhân, không chỉ theo tỷ lệ

| Tình huống | Cảnh báo nên ưu tiên | Vì sao |
| --- | --- | --- |
| Một double-charge được xác nhận | Critical incident ngay. | Hậu quả cao dù count nhỏ. |
| Reject rate tăng từ 0,1% lên 5% sau deploy | Theo source, rule_id, schema version. | Có thể lỗi mapping/cấu hình mới. |
| Quarantine tăng nhưng reject không đổi | Age/backlog, parent lag, source conflicts. | Sự cố đang bị giữ lại, chưa được giải. |
| CHECK_ERROR tăng mạnh, tỷ lệ REJECT giảm | Checker availability và missing rule coverage. | Không được hiểu dữ liệu đã tốt lên. |
| Không có bản ghi từ source bắt buộc | Missing manifest/heartbeat. | Dashboard theo dữ liệu đã nhận không tự thấy nguồn mất. |
| WARN lặp lại quá SLA | Alert theo owner/failure mode. | WARN không thay trách nhiệm remediation. |
| Reprocess một item nhiều lần không thành công | Escalation, không retry vô hạn. | Tránh tạo vòng lặp và làm mất dữ liệu. |

### 18.3. Phân vùng chỉ số

Để không che một nhóm nhỏ có rủi ro cao, phân tích theo:

~~~text
tenant_id
source_system / producer_version
asset_id / entity_type
rule_id / rule_version / policy_version
severity / handling_action / evidence_state
business_day / processing_run / snapshot
business_segment / partner / country
quarantine_state / owner_team / age_bucket
criticality / downstream_usage
~~~

Không chia nhỏ đến mức công bố dữ liệu cá nhân qua thống kê của nhóm cực nhỏ; dùng quyền truy cập, threshold hiển thị và ẩn/khử nhận diện theo policy.

## 19. Quản trị chính sách và thay đổi an toàn

### 19.1. Một chính sách đủ để audit cần những gì?

~~~text
policy_id / version / approved_at / effective_from
asset / tenant / data_product / intended_usage
business_owner / data_steward / compliance_contact
required_sources / required_rule_manifest
rule_id / rule_definition_version / eligibility
rule_severity / evidence_threshold / action_on_fail
record_gate / batch_gate / product_gate
thresholds / required_sample_support / exception_policy
quarantine_owner / retry_budget / review_SLA
retention / erasure / access_policy
idempotency_key_contract / replay_policy
monitoring_metrics / rollback_policy
~~~

Thay đổi một trường trong danh sách có thể làm kết quả khác ngay cả khi dữ liệu không đổi. Vì vậy, khi thay policy:

1. Viết **change request** nêu sự cố/hậu quả và lý do.
2. So **policy cũ và mới trên cùng snapshot** có kiểm soát.
3. Đo số record chuyển `ACCEPT↔WARN↔REJECT↔QUARANTINE`.
4. Kiểm tra các critical incidents có bị bỏ sót và false rejects có tăng không.
5. Đánh giá ảnh hưởng upstream/downstream, quyền dữ liệu và vận hành quarantine.
6. Phê duyệt, phát hành `policy_version` mới và có rollback.
7. Không âm thầm thay lịch sử quyết định của policy cũ.

### 19.2. Trường hợp yêu cầu linh hoạt theo mục đích sử dụng

Cùng một record có thể:

~~~text
analytics_usage:
    optional_note_missing -> WARN; can use for aggregate count

delivery_label_usage:
    delivery_postcode_missing -> QUARANTINE; cannot generate label

settlement_usage:
    ledger_reconciliation_unknown -> CHECK_ERROR; cannot close ledger

marketing_usage:
    consent_revoked -> SUPPRESSED; cannot contact
~~~

**Không có một cờ `is_valid=TRUE/FALSE` toàn cục đủ cho mọi ngữ cảnh**. Nếu có data product dùng nhiều mục đích, lưu decision theo usage/policy version hoặc có các gate serving riêng.

### 19.3. Ràng buộc bảo mật có ưu tiên trước dữ liệu “đầy đủ”

Từ chối/cách ly không cho phép giữ thông tin cá nhân trái luật. Khi có yêu cầu erasure hợp lệ, hệ thống cần biết dữ liệu đang nằm ở:

- Raw/landing.
- Quarantine/dead-letter.
- Curated và materialized views.
- Backups/snapshots và audit trails theo quy định.
- Các downstream đã nhận bản ghi.

Phải có kế hoạch **suppression/restrict/erase** tương ứng và ngăn reprocessing kéo lại giá trị cũ. Bài học không đưa ra tiêu chuẩn pháp lý duy nhất; cần áp chính sách và luật thực tế có hiệu lực.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ có ACCEPT/REJECT, không có WARN/QUARANTINE. | Hoặc dừng quá nhiều, hoặc cho qua mọi lỗi mềm. | Ma trận hành động theo severity và khả năng sửa. |
| Coi QUARANTINE là nơi bỏ dữ liệu vĩnh viễn. | Nợ dữ liệu không ai xử lý. | Owner, SLA, state machine, remediation. |
| Coi REJECT là xóa raw ngay. | Mất provenance, khó điều tra. | Raw/audit có quyền và retention phù hợp. |
| Coi CHECK_ERROR là PASS. | Mất nguồn kiểm tra nhưng dữ liệu “đẹp” giả. | UNKNOWN/HOLD, retry có giới hạn. |
| Coi CHECK_ERROR là vi phạm dữ liệu đã xác nhận. | False reject, dashboard DQ sai. | Tách measurement state và rule outcome. |
| Không đọc manifest nguồn kỳ vọng. | Cả source biến mất vẫn báo 100% ACCEPT. | Expected source grid và watermark. |
| Dedupe bằng receipt ID rồi gọi logic event unique. | Retry vẫn có thể sinh side effects. | Business idempotency key và external reconciliation. |
| Tự chọn rule lỗi đầu tiên làm action. | Kết quả phụ thuộc thứ tự xử lý. | Tổng hợp tất cả outcomes, policy precedence deterministic. |
| Lấy max severity mà bỏ evidence. | Đánh đồng suspected với confirmed. | Tách evidence state và check state. |
| Cho WARN trên consent revoked. | Sử dụng dữ liệu trái quyền. | Suppression/security gate ưu tiên. |
| Có một critical violation nhưng aggregate pass 99,999%. | Lỗi nguy hiểm bị pha loãng. | Hard gate độc lập score. |
| Chỉ tính tỷ lệ trên finalized rows. | PENDING/CHECK_ERROR biến mất khỏi mẫu số. | Decision coverage và source completeness riêng. |
| Gộp số lỗi theo rule thành số record lỗi. | Đếm một record nhiều lần. | Record-level final decision và distinct keys. |
| Dùng retry vô hạn cho invalid business payload. | Poison message, nghẽn pipeline. | Reject/quarantine, retry cap và backoff. |
| Ghi đè record quarantined thành ACCEPT mà không kiểm lại. | Dữ liệu còn lỗi lọt qua. | Revalidation + decision version mới. |
| Tự sửa tiền tệ/code sai theo suy đoán. | Thay đổi ý nghĩa giao dịch. | Source correction hoặc mapping được duyệt. |
| Quarantine payload PII trong ticket/chat mở. | Rò dữ liệu nhạy cảm. | Opaque references, least privilege. |
| Đổi policy nhưng không có version. | Không thể tái lập quyết định. | Version, approval, backtest và audit. |
| Dùng `ON CONFLICT DO NOTHING` che payload conflict. | Lặng lẽ mất correction/sự kiện. | So fingerprint/identity dưới transaction. |
| Coi outbox là bảo đảm exactly-once toàn hệ thống. | External side effect vẫn có thể lặp. | Consumer idempotency và reconciliation. |
| Chỉ báo tổng % reject trên mọi nguồn. | Lỗi critical nhóm nhỏ bị chìm. | Segment theo severity/source/usage. |
| Đánh dấu SLA chậm là đúng hạn sau backfill. | Lịch sử vận hành không trung thực. | Restatement và giữ as-of cũ. |
| Dùng AVG từ bảng ACCEPT mà loại QUARANTINE. | KPI chất lượng ảo. | Báo số bị giữ/reject và completeness. |
| Auto-release khi quá thời hạn review. | Dữ liệu nghi ngờ lọt production. | Escalate SLA, không tự bỏ gate. |

## 21. Bộ ca kiểm thử ranh giới

| Ca | Đầu vào/hoàn cảnh | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Mọi mandatory rule PASS, không suppression | ACCEPT theo record; batch gate vẫn riêng. |
| T02 | Thiếu note tùy chọn, confirmed LOW rule | WARN nếu usage cho phép. |
| T03 | Currency `'??'`, confirmed HIGH, action REJECT | REJECT với mã lý do. |
| T04 | FK chưa có parent nhưng có thể đến muộn | QUARANTINE/PENDING có SLA, không tự coi vĩnh viễn sai. |
| T05 | Amount đối soát ledger FAIL suspected | QUARANTINE; không công bố là confirmed fraud. |
| T06 | Double-charge side effect CONFIRMED, critical gate | QUARANTINE_CRITICAL + incident, chặn publish. |
| T07 | Critical confirmed cùng mandatory CHECK_ERROR | BLOCKED_WITH_GAPS, giữ cả hai lý do. |
| T08 | Một mandatory rule không có dòng `dq_rule_checks` | CHECK_ERROR/MISSING_RESULT, không ACCEPT. |
| T09 | Mandatory lookup PENDING | PENDING, không final ACCEPT. |
| T10 | Mandatory lookup CHECK_ERROR | CHECK_ERROR, không cộng vào invalid business records. |
| T11 | Optional rule CHECK_ERROR, policy cho phép bỏ qua | Có thể ACCEPT/WARN theo rule khác; vẫn lưu optional check error. |
| T12 | Rule NOT_APPLICABLE nhưng policy không cho phép | CHECK_ERROR/INVALID_APPLICABILITY. |
| T13 | Tất cả rule đạt nhưng privacy suppression đã duyệt | SUPPRESSED, không publish. |
| T14 | FAIL suspected, fail_action REJECT | QUARANTINE để xác minh, không REJECT chưa có chứng cứ. |
| T15 | Cùng record có FAIL WARN và REJECT | REJECT, giữ cả hai reason codes. |
| T16 | Cùng record có FAIL REJECT và QUARANTINE | QUARANTINE theo precedence ví dụ. |
| T17 | Record có 3 rule FAIL | Đếm 1 record quyết định, 3 rule failures. |
| T18 | Dữ liệu 1 REJECT trên 2 record | 50% quan sát, LOW_SUPPORT; chưa suy tỷ lệ dài hạn. |
| T19 | Source bắt buộc không có manifest | MISSING_MANIFEST qua expected grid. |
| T20 | Một lô COMPLETE có 0 record thật, nguồn không kỳ vọng có giao dịch | Khác MISSING_MANIFEST; không tính tỷ lệ 0/0. |
| T21 | 100.000 record có một confirmed double-charge | Critical gate FAIL, không bị pass rate che. |
| T22 | Physical retry xảy ra, business idempotency không tạo side effect | Không tự gọi là double charge. |
| T23 | Retry cùng run/policy/record, cùng fingerprint | Một decision persisted; outbox idempotent. |
| T24 | Cùng khóa run/policy nhưng payload fingerprint khác | CONFLICT/CHECK_ERROR, không lặng lẽ DO NOTHING. |
| T25 | Correction ở snapshot mới giải quyết FK | Revalidate và lưu new decision version. |
| T26 | Reviewer sửa action mà không revalidate | Không RELEASE. |
| T27 | Rule registry thiếu critical rule | INVALID_POLICY; không suy ACCEPT từ các check còn lại. |
| T28 | Batch 960 ACCEPT, 20 WARN, 10 REJECT, 10 QUARANTINE | Tổng 1.000, accept 96%, warn 2%, reject 1%, quarantine 1%. |
| T29 | Hai ledger conflicts còn chưa giải quyết | Chặn báo cáo chốt theo gate, dù accept 96%. |
| T30 | WARN quá SLA | Escalate; không auto-ACCEPT. |
| T31 | Reprocessing sau yêu cầu erasure hợp lệ | SUPPRESSED/erasure vẫn ưu tiên, không khôi phục PII. |
| T32 | Lệnh correction sau deadline | Snapshot mới cho completeness, không sửa SLA đúng hạn ở bản cũ. |
| T33 | Một client chỉ biết HTTP ACK | Vẫn phải phân biệt transport ACK với business ACCEPT. |
| T34 | Quy tắc của asset A chạy trên record asset B | INVALID_CONTEXT, không áp sai policy. |
| T35 | Tên `event_id` trùng giữa hai tenant | Khóa có tenant/source, không gộp nhầm. |
| T36 | Quarantine backlog p95 tăng khi rate reject giảm | Không kết luận chất lượng tốt hơn; cần xem backlog, checker outages. |

## 22. Bài tập thực hành

### Tình huống A: quyết định từng record và cổng batch

Batch `ORD-20261205-A` có 1.000 logical orders, nguồn đầy đủ theo manifest:

| Nhóm | Số record | Kết quả rule |
| --- | ---: | --- |
| A | 960 | Mandatory checks đạt. |
| B | 20 | Thiếu note tùy chọn, LOW confirmed. |
| C | 10 | Currency code không được phép, HIGH confirmed. |
| D | 8 | Customer FK chưa thấy parent, có thể đến muộn. |
| E | 2 | Amount mâu thuẫn ledger, chưa đủ bằng chứng. |

Chính sách: LOW optional → WARN, HIGH confirmed invalid → REJECT, FK pending và ledger conflict → QUARANTINE. Báo cáo tài chính chốt yêu cầu **không còn unresolved ledger conflict**.

**Câu hỏi:**

1. Gán action cho A–E, tính tổng từng action.
2. Tính tỷ lệ ACCEPT, WARN, REJECT, QUARANTINE với mẫu số 1.000.
3. Có thể phát hành final settlement report không? Vì sao?
4. Nếu 8 FK có parent mới ở snapshot tiếp theo, có thể sửa `action='ACCEPT'` ngay không?
5. Nếu 2 ledger conflict cuối cùng đúng nghiệp vụ, cần lưu thêm evidence và decision gì?
6. Vì sao không được chỉ tính tỷ lệ “records đã đi vào curated” để tuyên bố 100% completeness?

### Tình huống B: lỗi kiểm tra và bản ghi critical

Một payment logic có ba rule:

~~~text
R1: currency valid
    COMPLETE, PASS
R2: amount matches ledger
    CHECK_ERROR, UNKNOWN (lookup service outage)
R3: no duplicated financial side effect
    COMPLETE, FAIL, CONFIRMED, CRITICAL
~~~

**Câu hỏi:**

1. Vì sao `R2` không phải PASS hoặc FAIL về giá trị?
2. Quyết định tổng hợp nên là gì?
3. Có thể cho payment chạy tiếp vì 2/3 rule hoàn tất không?
4. Nếu R3 chỉ là SUSPECTED thay vì CONFIRMED, trạng thái record nên thay đổi thế nào?
5. Nếu reviewer xác nhận R3 do raw message gửi lại nhưng không có side effect thứ hai, cần sửa điều gì: nghiệp vụ, cách tính rule hay action?
6. Nêu trường hợp downstream vẫn phải bị chặn dù record rule result đã ACCEPT.

### Tình huống C: đo lường và source mất hoàn toàn

Một ngày hệ thống cần nhận từ `ORDER_API` và `BANK_SETTLEMENT`. `ORDER_API` có 9.990 records và 9.990 decisions. `BANK_SETTLEMENT` không xuất hiện trong `dq_run_manifest`, nhưng dashboard tính:

~~~text
accept_count = 9990
warn_count = 0
reject_count = 0
quarantine_count = 0
reported_accept_rate = 100%
~~~

**Câu hỏi:**

1. Con số 100% này phản ánh điều gì và bỏ sót gì?
2. Làm sao phát hiện nguồn mất toàn bộ?
3. Có thể đưa `BANK_SETTLEMENT` thành 0 lỗi không?
4. Trạng thái phù hợp của final settlement report?
5. Nếu ngân hàng gửi dữ liệu nạp bù ngày mai, có được sửa trạng thái “đúng hạn” ngày hôm nay không?
6. Nêu bốn metric dashboard cần bổ sung để cảnh báo đúng tình huống.

### Tình huống D: thiết kế chính sách và schema

Một nền tảng xử lý thông tin khách hàng, đơn hàng và thanh toán. Có bốn failure modes: thiếu nickname, email marketing không có consent, currency không hợp lệ, một source lookup tạm thời không truy cập được.

**Yêu cầu:**

1. Đề xuất action cho từng failure mode theo **hai mục đích sử dụng**: dashboard phân tích và thực hiện side effect tài chính/marketing.
2. Nêu ít nhất tám trường metadata của `dq_quarantine_items` và lý do.
3. Viết quy tắc precedence có thể giải thích khi một record vừa có FAIL REJECT, vừa FAIL QUARANTINE, lại có mandatory CHECK_ERROR.
4. Nêu cơ chế chống producer gửi lại poison message vô hạn.
5. Thiết kế một idempotency key cho event và một khóa cho **decision version**; giải thích tại sao chúng khác nhau.
6. Mô tả transaction outbox và nơi còn có nguy cơ side effect lặp.
7. Nêu điều kiện RELEASE một item sau correction và kiểm soát quyền dữ liệu.
8. Đề xuất ít nhất sáu test cases, gồm payload conflict, erasure, source missing và lỗi check.

### Gợi ý đáp án

**Tình huống A**

1. A **ACCEPT 960**; B **WARN 20**; C **REJECT 10**; D/E **QUARANTINE 10**.
2. ACCEPT = **96%**; WARN = **2%**; REJECT = **1%**; QUARANTINE = **1%**.
3. **Không** theo policy settlement, vì còn hai ledger conflicts chưa giải quyết. Record-level ACCEPT không tự cho phép final report.
4. **Không.** Cần source snapshot/revision mới, revalidate mandatory rules và phát hành decision version mới.
5. Cần đối soát authoritative ledger, valid time, currency, reviewer/approval, reason codes và revalidation. Nếu thực sự hợp lệ, phát hành **ACCEPT/WARN mới** kèm audit; nếu sai, correction hoặc REJECT sau review.
6. Vì dữ liệu bị REJECT/QUARANTINE và nguồn/record đáng lẽ tới có thể không có trong curated; phải dùng **expected manifest** và số records trước sau.

**Tình huống B**

1. `R2 CHECK_ERROR` là **mất khả năng xác minh**, không phải kết luận dữ liệu đúng hay sai.
2. **BLOCKED_WITH_GAPS**: có một critical violation đã xác nhận và một mandatory check lỗi, giữ cả hai reason codes.
3. **Không.** Hard gate không được bù bằng tỷ lệ 2/3 rule đạt/chạy.
4. Khi R3 chỉ SUSPECTED, chưa có confirmed critical; mandatory R2 vẫn CHECK_ERROR → record **CHECK_ERROR/HOLD** theo precedence của ví dụ, vẫn lưu `R3 suspected` để review. Khi checker phục hồi, nếu nghi ngờ còn, QUARANTINE.
5. Cần sửa/điều chỉnh **quy tắc đếm double side effect** hoặc evidence, không tự sửa dữ liệu thanh toán. Raw retries có thể hợp lệ khi idempotency được giữ.
6. Ví dụ nguồn BANK_SETTLEMENT bắt buộc chưa COMPLETE; report gate phải chặn dù từng order đã ACCEPT.

**Tình huống C**

1. 100% chỉ phản ánh **9.990 record đã được thấy và đánh giá**, không chứng minh nguồn còn lại đã đến. Mẫu số thiếu cả `BANK_SETTLEMENT`.
2. Dựng expected source grid từ registry rồi LEFT JOIN manifest/heartbeat, báo `MISSING_MANIFEST`.
3. **Không.** Không có phép đo không có nghĩa số lỗi bằng 0.
4. `PENDING/BLOCKED/CHECK_ERROR` theo deadline và chính sách nguồn; **không phát hành bản chốt** khi ngân hàng bắt buộc chưa được đối soát.
5. **Không.** Có thể khôi phục completeness ở snapshot mới nhưng phải giữ kết quả timeliness/as-of của ngày cũ.
6. Ví dụ `expected_source_count`, `manifest_complete_pct`, `missing_manifest_count`, `decision_coverage_pct`, `check_error_count`, `pending_rule_count`, `unresolved_critical_count`.

**Tình huống D**

1. Nickname thiếu → WARN hoặc ACCEPT nếu không áp dụng. Marketing thiếu consent/consent revoked → **không dùng gửi marketing**, suppression/quarantine/reject theo policy, không WARN rồi gửi. Currency sai trong tài chính → REJECT/QUARANTINE. Lookup outage mandatory → `CHECK_ERROR/HOLD`; analytics có thể có nhánh sử dụng riêng với giới hạn nếu rule không bắt buộc.
2. Ví dụ `quarantine_id`, `tenant/source`, `logical_key`, `raw_ref`, `run/snapshot`, `policy_version`, `violation_codes`, `severity`, `state`, `owner/due_at`, `reviewer/evidence_ref`, `release_version`.
3. Ví dụ: suppression trước; confirmed critical cùng gaps → BLOCKED_WITH_GAPS; mandatory CHECK_ERROR → CHECK_ERROR/HOLD (giữ các FAIL khác); khi đủ checks, QUARANTINE > REJECT > WARN > ACCEPT theo policy minh họa. Không chọn theo thứ tự xử lý ngẫu nhiên.
4. Retry có **giới hạn và backoff** cho technical errors; confirmed invalid business payload → REJECT/QUARANTINE và producer feedback; không NACK vô hạn.
5. Event key `(tenant_id, source_system, event_id)` xác định sự kiện logic; decision key thêm `run_id, policy_version, snapshot/version` để tái hiện một lần đánh giá. Gửi lại event không nên tạo side effect mới, nhưng policy v2 có thể tạo **decision mới**.
6. Decision + outbox cùng transaction; publisher/consumer vẫn có thể thấy message được gửi lại. Cần consumer idempotency và đối soát external side effects.
7. Correction có nguồn, rights/suppression check, revalidate bắt buộc trên snapshot mới, audit/reviewer phù hợp, publish idempotent và lưu trạng thái quarantine cũ.
8. Test: thiếu mandatory result; CHECK_ERROR; PENDING; confirmed critical; suspected failure; REJECT+QUARANTINE; erasure; same event retry; payload conflict; missing manifest; late parent; policy change; unauthorized release.

## Ghi nhớ

- **ACCEPT, WARN, REJECT, QUARANTINE là những quyết định xử lý khác nhau**, không đơn giản là bốn mức “đúng/sai”. WARN có điều kiện, REJECT cần phản hồi nguồn, QUARANTINE phải có owner và quy trình phục hồi.
- **Rule result, evidence, severity, policy action và lifecycle phải tách riêng.** `CHECK_ERROR`/`PENDING` là trạng thái chưa đủ đo, không phải PASS hay FAIL dữ liệu đã xác nhận.
- Quyết định cần **một logical record và một policy version**, xét tất cả rule bắt buộc, ưu tiên suppression/critical gates, giữ **mọi reason code**.
- Một record có nhiều rule FAIL vẫn là **một record bị xử lý**; không trộn **rule failures** với **số bản ghi lỗi** hoặc raw retries với business events.
- **Tỷ lệ đạt cao không chặn được rủi ro critical**: double-charge, vi phạm consent, missing settlement manifest hoặc unresolved ledger conflict có thể chặn output độc lập tổng score.
- **Quarantine là vòng đời có quản trị**: bảo toàn evidence an toàn, phân quyền PII, review, correction, revalidation, SLA và release có version; không thả theo thời gian một cách tự động.
- **Chống replay phải có idempotency tại cả quyết định và side effect**. `ON CONFLICT DO NOTHING` không che được payload conflict; outbox không tự tạo exactly-once ngoài hệ thống.
- Trong `DATA_QUALITY`, hệ thống xử lý lỗi tốt phải kết hợp **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, expected source/manifest, SQL/Java, chỉ số minh bạch và kiểm toán để **giữ dữ liệu dùng được mà không bỏ qua dữ liệu nguy hiểm**.
