# Xử lý giá trị thiếu mà không làm mất nguyên nhân

## Mục tiêu học tập

Trong chương **Triển khai với Java** của module **DATA_QUALITY**, một giá trị rỗng không phải lúc nào cũng có cùng ý nghĩa. Trường có thể **không được gửi**, được gửi rõ ràng là **JSON null**, là **chuỗi trắng**, **không áp dụng** theo loại nghiệp vụ, **đang chờ bổ sung**, **bị che vì quyền riêng tư**, hoặc **không thể tra cứu vì một dịch vụ bị lỗi**. Nếu tất cả được ép thành một chuỗi rỗng, một giá trị mặc định hoặc cùng một Java null, pipeline có thể tạo **PASS giả, FAIL giả, mất khả năng sửa lỗi và mất dấu vết nguyên nhân**.

Bài học thuộc dịch vụ **DATA_QUALITY**: đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp profiling, rule/metric, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và thực hành **Java/SQL**. Ở đây ta xây một **mô hình kết quả có kiểu rõ ràng, reason code, nguồn gốc và quyết định theo chính sách**, thay vì dùng một cờ isMissing cho mọi trường hợp.

Sau bài học, người học có thể:

1. Phân biệt **thiếu thuộc tính**, **null tường minh**, **blank**, **giá trị không hợp lệ**, **unknown/unverifiable** và **not applicable**.
2. Giải thích tại sao **Java null, Optional.empty, giá trị mặc định và một sentinel** không đủ biểu đạt nguyên nhân dữ liệu thiếu.
3. Phân biệt thiếu **giá trị**, thiếu **bản ghi**, thiếu **phạm vi/partition**; chỉ ra giới hạn của một phép kiểm field-level.
4. Thiết kế mô hình Java 17 với **enum, record, sealed interface khi cần**, trạng thái kiểm tra và **reason code versioned**.
5. Phân biệt **giá trị nguồn được ghi nhận** với **kết luận về giá trị**, không coi dữ liệu **redacted** là dữ liệu gốc chắc chắn rỗng.
6. Dùng **Map.containsKey** trước khi đọc giá trị để phân biệt thuộc tính JSON không có và thuộc tính có giá trị null.
7. Bảo toàn **source snapshot, event ID, raw evidence reference, rule version, evaluated_at và eligibility** khi chuẩn hóa giá trị.
8. Thực hành fixture gồm **12 đơn hàng**: **10 HOME_DELIVERY cần địa chỉ** và **2 STORE_PICKUP không cần địa chỉ**, với các kết quả **3 PASS, 3 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 NOT_APPLICABLE**.
9. Tính **strict pass, confirmed missing, invalid, unknown và decisive coverage** theo mẫu số đúng; không làm mẫu số biến mất khi nhận lý do UNKNOWN.
10. Xây chương trình **Java 17 tự chứa** có assertions/golden oracle, xử lý lỗi, replay và correction snapshot; kiểm SQL hỗ trợ profiling/audit.
11. Thiết kế **quarantine, retry, security/PII, monitoring, expiry và release gate** mà không ghi đè lịch sử.

> **Nguyên tắc:** **Không biết giá trị là gì** không đồng nghĩa **đã chứng minh nguồn thiếu giá trị**. Nguyên nhân, trạng thái chứng cứ và applicability phải được biểu diễn độc lập đủ để chọn đúng hành động và đo đúng chỉ số chất lượng.

## 1. Bảy trạng thái dễ bị gộp sai vào một ô rỗng

### 1.1. Thuộc tính vắng hoàn toàn — ABSENT_FIELD

Ví dụ payload:

~~~json
{"orderId":"D004","fulfillment":"HOME_DELIVERY"}
~~~

**Không có key deliveryAddress**. Nếu source contract yêu cầu địa chỉ khi giao tận nhà và source đã FINAL, đây có thể là **thiếu thông tin được xác nhận**. Nhưng cần phân biệt với ingestion chưa hoàn tất và bản ghi chưa tới: một payload thiếu field không chứng minh **toàn tập đơn hàng** đã đầy đủ.

### 1.2. Có key nhưng JSON null — EXPLICIT_NULL

~~~json
{"orderId":"D005","fulfillment":"HOME_DELIVERY","deliveryAddress":null}
~~~

JSON null là **một giá trị token tường minh**, khác với việc không có key. Một hệ thống có thể quy định null là “người dùng chưa nhập”, “xóa giá trị” trong PATCH, hoặc “không biết”; phải căn cứ vào **source/API contract**, không tự suy luận null luôn giống absent.

### 1.3. Có chuỗi nhưng trắng — BLANK_AFTER_TRIM

~~~json
{"orderId":"D006","fulfillment":"HOME_DELIVERY","deliveryAddress":"   "}
~~~

Chuỗi trắng là **giá trị có biểu diễn**, không phải Java null. Với rule required nonblank, nó **không đạt completeness**; đồng thời có thể là vi phạm **validity** của field. Nên lưu reason **BLANK_AFTER_TRIM** thay vì chuyển hết sang null trước khi ghi evidence.

### 1.4. Không áp dụng — NOT_APPLICABLE

~~~json
{"orderId":"P011","fulfillment":"STORE_PICKUP"}
~~~

Một đơn nhận tại cửa hàng **không yêu cầu deliveryAddress** theo business contract. Kết quả đúng là **NOT_APPLICABLE**, không phải “missing” hay “PASS vì có địa chỉ”. Hai đơn pickup không nằm trong mẫu số của **độ đầy đủ địa chỉ giao tận nhà**; chúng vẫn có mặt trong mẫu số của các rule khác như uniqueness hoặc order_status.

### 1.5. Chưa tới thời điểm có giá trị — ENRICHMENT_PENDING

Một đơn HOME_DELIVERY cần bổ sung địa chỉ từ workflow tiếp theo, còn trạng thái **đang chờ** và chưa hết SLA. Không có giá trị trong *bản đọc hiện tại* là có thật, nhưng chưa đủ kết luận nguồn cuối cùng đã thiếu.

Ví dụ metadata:

~~~json
{
  "orderId":"D007",
  "fulfillment":"HOME_DELIVERY",
  "deliveryAddressState":"ENRICHMENT_PENDING",
  "enrichmentJobId":"job-42"
}
~~~

Trạng thái này thường cần **UNKNOWN/PENDING** cho kết quả kiểm chứng ở as-of hiện tại, kèm **deadline, job ID và retry policy**. Khi quá hạn, có thể sinh một kết quả **TIMELINESS_FAIL / ENRICHMENT_TIMEOUT** theo policy mới; không chỉnh kết quả lịch sử thành “đã thiếu từ đầu”.

### 1.6. Bị che bởi quyền riêng tư — REDACTED_BY_POLICY

Một consumer chỉ được xem **metadata che địa chỉ**, không được xem raw address; giao diện có thể trả null hoặc mask. Điều đó **không chứng minh địa chỉ gốc không tồn tại**. Nếu pipeline DQ không có quyền lấy bằng chứng thích hợp, kết quả xác minh phải là **UNKNOWN_PRIVACY_REDACTED** chứ không tự gán FAIL_MISSING.

Ngay cả khi có cờ “redacted”, đừng suy ra địa chỉ nguồn chắc chắn có giá trị hợp lệ. Một bằng chứng xác thực về **source-present** hoặc một secure validator đã ký kết luận là chuyện khác. Phải tách **tình trạng truy cập** khỏi **giá trị gốc**.

### 1.7. Tra cứu lỗi hoặc kiểu dữ liệu sai

**LOOKUP_UNAVAILABLE:** Reference service timeout; không thể kết luận giá trị lấy từ reference có/không có. Đây là **lỗi phụ thuộc/hệ thống**, không phải lỗi giá trị nguồn chắc chắn rỗng.

**WRONG_JSON_TYPE:** Field xuất hiện nhưng là số trong khi contract yêu cầu chuỗi, ví dụ:

~~~json
{"orderId":"D010","fulfillment":"HOME_DELIVERY","deliveryAddress":1234}
~~~

Đây là **FAIL_INVALID**, không phải CONFIRMED_MISSING. Chuỗi rỗng và number không nên trộn trong cùng reason bucket; nguyên nhân, trách nhiệm và hành động khắc phục khác nhau.

### 1.8. Bảng quyết định quan trọng

| Tình huống | Có key trong payload? | Có thể kiểm nội dung? | Verdict của rule required-address | Reason |
|---|---|---|---|---|
| D001 text hợp lệ về cấu trúc | Có | Có | **PASS** | VALUE_VERIFIED |
| D004 key bị bỏ | Không | Có đủ chứng cứ omission | **FAIL_MISSING** | KEY_ABSENT |
| D005 JSON null | Có | Có | **FAIL_MISSING** | EXPLICIT_JSON_NULL |
| D006 blank | Có | Có | **FAIL_MISSING** | BLANK_AFTER_TRIM |
| D007 enrichment pending | Không trong bản đọc hiện tại | Chưa | **UNKNOWN** | ENRICHMENT_PENDING |
| D008 privacy redacted | Không trong bản đọc của checker | Không đủ quyền/bằng chứng | **UNKNOWN** | POLICY_REDACTED |
| D009 reference lookup unavailable | Không trong bản đọc hiện tại | Chưa | **UNKNOWN** | LOOKUP_UNAVAILABLE |
| D010 field kiểu number | Có | Có | **FAIL_INVALID** | WRONG_JSON_TYPE |
| P011 pickup, không yêu cầu địa chỉ | Không | Không cần | **NOT_APPLICABLE** | PICKUP_NO_ADDRESS_REQUIRED |

**Trường “có key” chỉ nói về payload cụ thể mà checker nhận**, không khẳng định tất cả upstream systems đã biết điều gì. Khi chuyển định dạng, phải giữ riêng thông tin **key hiện diện/giá trị null/status ngoài băng**.

## 2. Các kiểu “thiếu” thuộc những grain khác nhau

| Cấp độ thiếu | Ví dụ | Cách phát hiện |
|---|---|---|
| **Thiếu field value** | D005 thiếu địa chỉ | Per-field presence/null/validity rule |
| **Thiếu logical record** | D005 không xuất hiện trong source snapshot | Expected ID manifest, anti-join |
| **Thiếu partition/window** | Không nhận ngày 21 hoặc tenant B | Expected partition inventory, source watermark |
| **Thiếu reference/evidence** | Chưa có customer lookup FINAL | Reference maturity, UNKNOWN |
| **Thiếu check execution** | Java validator crash trước khi ghi result | Required-rule inventory, ERROR/NOT_RUN |
| **Không áp dụng** | P011 pickup | Conditional eligibility, exclude khỏi field-rule denominator |

Nếu chỉ chạy một vòng for trên các rows **đã nhận được**, bạn không thể phát hiện **một order hoàn toàn biến mất**. Nếu chỉ GROUP BY những partitions đã tới, bạn không thể phát hiện một partition trống hoặc bị mất; cần manifest **độc lập**.

## 3. Model kết quả: outcome, reason, evidence và scope

### 3.1. Không biến mọi trường hợp thành boolean

Một API như:

~~~java
boolean isMissing(Object value) {
    return value == null
        || value.toString().isBlank();
}
~~~

không biết **key có được gửi không**, sẽ coi một string numeric hoặc value bị che gần giống thiếu, và có thể làm lộ payload qua toString. Hơn nữa nó **ném NullPointerException nếu code bất cẩn**, trộn một phần kiểm invalid type với kiểm missing và không thể biểu diễn NOT_APPLICABLE.

Thay thế bằng các trường độc lập:

~~~text
event_id              identity của logical record
source_snapshot_id    phiên bản quan sát nguồn
rule_id / version     định nghĩa kiểm
applicable            HOME_DELIVERY mới cần address
outcome               PASS / FAIL_MISSING / FAIL_INVALID / UNKNOWN / NOT_APPLICABLE
reason_code           KEY_ABSENT / EXPLICIT_JSON_NULL / ...
payload_key_present   cờ tồn tại key trong payload checker nhận
raw_token_type        ABSENT / NULL / STRING / NUMBER / ...
capture_state         CAPTURED / PENDING / REDACTED / LOOKUP_UNAVAILABLE
evidence_ref          con trỏ tới bằng chứng có kiểm soát quyền
evaluated_at          thời điểm/checkpoint đánh giá
cutoff / source_final thời điểm và độ chín của nguồn
~~~

Không lưu địa chỉ đầy đủ vào logs/dashboard chỉ vì muốn debug reason. Địa chỉ có thể là PII; ưu tiên **masked token type, reason, event ID giả danh, secure evidence reference và quyền truy cập phân tầng**.

### 3.2. Kết quả và nguyên nhân có vai trò riêng

- **Outcome** trả lời: theo rule và bằng chứng ở thời điểm này, có thể kết luận PASS/FAIL/UNKNOWN/N/A không?
- **Reason** trả lời: trạng thái đó do hiện tượng nào?
- **Raw/provenance** trả lời: đã quan sát token/source version nào và ở đâu?
- **Governance decision** trả lời: khi có FAIL/UNKNOWN, sản phẩm được HOLD, BLOCK hoặc xét exception theo policy nào?
- **Remediation** trả lời: nguồn/đơn vị nào cần sửa, bổ sung dữ liệu hoặc khôi phục dịch vụ?

Không sửa outcome thành PASS chỉ vì có waiver. Waiver nếu được phép thuộc **tầng quyết định**, không thay đổi sự thật rằng nguồn còn thiếu/invalid hay checker chưa thể xác minh.

### 3.3. Bảng hành động theo reason

| Reason | Nhóm | Xử lý ưu tiên | Điều kiện đóng |
|---|---|---|---|
| KEY_ABSENT | Thiếu nguồn đã biết | Báo producer, kiểm schema/contract | Source correction mới và revalidate |
| EXPLICIT_JSON_NULL | Null tường minh | Kiểm source semantics, sửa nghiệp vụ | Value hợp lệ ở snapshot mới hoặc N/A hợp đồng |
| BLANK_AFTER_TRIM | Thiếu biểu diễn | Sửa form/producer normalization | Giá trị nonblank theo rule |
| WRONG_JSON_TYPE | Không hợp lệ | Quarantine/producer schema fix | Giá trị đúng type + kiểm domain |
| ENRICHMENT_PENDING | Chưa đủ bằng chứng | Retry/recheck theo watermark | Enrichment event final/cutoff |
| POLICY_REDACTED | Không đủ quyền/bằng chứng | Secure attestation, không mở raw đại trà | Proof có thẩm quyền hoặc policy UNKNOWN |
| LOOKUP_UNAVAILABLE | Lỗi phụ thuộc | Retry/backoff, circuit breaker | Reference version FINAL và recheck |
| PICKUP_NO_ADDRESS_REQUIRED | Không áp dụng | Không làm gì với address rule | Giữ N/A, vẫn chạy rules khác |
| VALUE_VERIFIED | Có giá trị đạt rule tối thiểu | Giữ lineage | Không biến thành accuracy PASS tự động |

**VALUE_VERIFIED ở bài này chỉ xác nhận field là chuỗi nonblank theo hợp đồng ví dụ.** Nó **không chứng minh địa chỉ có thật, hợp pháp, đủ để giao hàng, hay đã được geocode chính xác**; các kiểm accuracy/validity sâu hơn phải là rule khác, có reference/provenance riêng.

### 3.4. Từ raw tới result là một phép biến đổi có version

~~~mermaid
flowchart TD
    A["Source snapshot + expected ID manifest"] --> B{"Record có đủ metadata và source maturity?"}
    B -->|Chưa| C["PENDING/UNKNOWN + reason"]
    B -->|Có| D{"Rule áp dụng?"}
    D -->|Không| E["NOT_APPLICABLE + policy reason"]
    D -->|Có| F{"State metadata: pending/redacted/lookup error?"}
    F -->|Có| G["UNKNOWN + source signal"]
    F -->|Không| H{"Key tồn tại?"}
    H -->|Không| I["FAIL_MISSING KEY_ABSENT"]
    H -->|Có| J{"Token?"}
    J -->|null| K["FAIL_MISSING EXPLICIT_NULL"]
    J -->|blank string| L["FAIL_MISSING BLANK"]
    J -->|wrong type| M["FAIL_INVALID WRONG_TYPE"]
    J -->|nonblank string| N["PASS rule field"]
    C --> O["Reason-coded evidence + audit"]
    E --> O
    G --> O
    I --> O
    K --> O
    L --> O
    M --> O
    N --> O
    O --> P["DQ metrics / gate / remedy"]
~~~

Trong production, **state metadata không được ghi đè một field hợp lệ đang có**. Nếu metadata nói “pending” nhưng payload đã có address, nên báo **SIGNAL_FIELD_CONFLICT / INVALID_EVIDENCE**, điều tra schema/replay ordering, thay vì tự chọn một phía và làm mất nguyên nhân.

## 4. Fixture: 12 đơn và nhiều lý do thiếu khác nhau

### 4.1. Hợp đồng dữ liệu và phạm vi

~~~text
service                DATA_QUALITY
product                shipping_order_quality
source_snapshot         SHIP-S1
source_final            true
expected_logical_ids    D001...D010, P011, P012
total_orders            12
required_address_scope  HOME_DELIVERY (10 orders)
excluded_address_scope  STORE_PICKUP (2 orders)
field                   deliveryAddress
required_rule           DELIVERY_ADDRESS_NONBLANK_V1
minimum_validation      JSON string, nonblank after strip
evaluation_as_of        2026-11-20T12:30:00Z
cutoff_policy           check source-final + metadata maturity
currency                not relevant for address rule
~~~

Home delivery cần một address string nonblank theo contract demo; store pickup **không yêu cầu địa chỉ giao**. Không gán giá trị giả như “N/A”, “UNKNOWN” vào trường địa chỉ để qua kiểm.

### 4.2. Các record và lý do đã biết

| ID | Loại giao | Raw/state quan sát | Kết quả | Reason |
|---|---|---|---|---|
| D001 | HOME | text “12 Example Street” | PASS | VALUE_VERIFIED |
| D002 | HOME | text “5 Demo Avenue” | PASS | VALUE_VERIFIED |
| D003 | HOME | text “8 Sample Lane” | PASS | VALUE_VERIFIED |
| D004 | HOME | key bị bỏ, CAPTURED | FAIL_MISSING | KEY_ABSENT |
| D005 | HOME | key có JSON null, CAPTURED | FAIL_MISSING | EXPLICIT_JSON_NULL |
| D006 | HOME | chuỗi ba dấu cách, CAPTURED | FAIL_MISSING | BLANK_AFTER_TRIM |
| D007 | HOME | ENRICHMENT_PENDING | UNKNOWN | ENRICHMENT_PENDING |
| D008 | HOME | REDACTED_BY_POLICY | UNKNOWN | POLICY_REDACTED |
| D009 | HOME | LOOKUP_UNAVAILABLE | UNKNOWN | LOOKUP_UNAVAILABLE |
| D010 | HOME | token số 1234, CAPTURED | FAIL_INVALID | WRONG_JSON_TYPE |
| P011 | PICKUP | Không yêu cầu address | NOT_APPLICABLE | PICKUP_NO_ADDRESS_REQUIRED |
| P012 | PICKUP | Không yêu cầu address | NOT_APPLICABLE | PICKUP_NO_ADDRESS_REQUIRED |

Nguồn chứa **12 unique logical IDs**. Việc một record không có address **không làm mất record đó khỏi population**. D004, D005 và D006 có cùng outcome FAIL_MISSING nhưng **không cùng root phenomenon**. D007, D008 và D009 đều UNKNOWN nhưng không được đưa chung vào một hàng “NULL_UNKNOWN” mà mất thông tin khôi phục.

### 4.3. Bảng tổng hợp expected độc lập

| Metric | Tử số/mẫu số hoặc count | Diễn giải |
|---|---:|---|
| Source logical ID coverage | **12/12** | Tất cả records trong manifest có mặt |
| Required-address eligible records | **10** | Chỉ HOME_DELIVERY |
| Rule PASS | **3/10** | 3 address strings nonblank |
| Confirmed missing | **3/10** | Absent, null, blank |
| Invalid type | **1/10** | D010 có field nhưng không phải string |
| UNKNOWN / unverifiable | **3/10** | Pending, redacted, lookup unavailable |
| NOT_APPLICABLE | **2** | P011, P012 không tính vào mẫu số 10 |
| Decisive evidence coverage | **7/10** | PASS+confirmed FAIL = 3+3+1 |
| Verified-only pass ratio | **3/7** | Chỉ tập đã phân định PASS/FAIL |
| Strict rule pass coverage | **3/10 = 30%** | Không loại UNKNOWN khỏi mẫu số |
| Confirmed missing rate | **3/10 = 30%** | Không bao gồm invalid/unknown/N/A |
| Invalid-rate | **1/10 = 10%** | Có token sai type |
| Unverified-rate | **3/10 = 30%** | Chưa đủ bằng chứng |

Tổng **3+3+1+3=10** trên eligible population; cộng thêm 2 NOT_APPLICABLE thành 12 source records. **3/7 ≈ 42,86%** là *verified-only pass rate*, không được dán nhãn “độ đầy đủ địa chỉ 42,86%” nếu hợp đồng chuẩn là 3/10.

### 4.4. Bài toán nguyên nhân và mẫu số

Giả sử code chỉ thực hiện **filter(address != null)**: nó có thể loại D004/D005, giữ D006 blank, lỗi ở D010 vì kiểu số, và không có cách phân biệt D007–D009 với D004 nếu các trạng thái ngoài băng bị đánh rơi.

Nếu sau đó tính số PASS trên các rows còn lại, mẫu số bị co lại không liên quan business eligibility, gây đánh giá chất lượng **không so sánh được theo thời gian**. Phải xác định **eligibility độc lập với giá trị được kiểm**, rồi giữ từng outcome cùng reason.

### 4.5. Snapshot correction không được sửa quá khứ

Sau khi producer bổ sung địa chỉ cho **D004**, tạo **SHIP-S2**, không cập nhật ngầm SHIP-S1. Với cùng 12 business IDs và cùng rule version:

| Snapshot | PASS | FAIL_MISSING | FAIL_INVALID | UNKNOWN | NOT_APPLICABLE |
|---|---:|---:|---:|---:|---:|
| **SHIP-S1** | 3 | 3 | 1 | 3 | 2 |
| **SHIP-S2** | 4 | 2 | 1 | 3 | 2 |

SHIP-S1 vẫn ghi **D004 KEY_ABSENT** theo những gì đã biết lúc đánh giá. SHIP-S2 có **D004 VALUE_VERIFIED**, kèm correction provenance/supersedes. Hai snapshots cùng còn UNKNOWN D007–D009 nên không tự được công bố **PASS** toàn data product.


## 5. Java 17: mô hình có kiểu, không làm mất nguyên nhân

Dưới đây là chương trình **Java 17 tự chứa**, không cần thư viện ngoài. Chương trình giữ **raw payload dưới dạng Map**, nhưng **không dùng Map.get đơn độc** vì giá trị null và key vắng đều cho cùng kết quả null. Verdict được biểu diễn bằng **sealed interface**; mỗi subtype chỉ cho phép reason phù hợp, thay vì cặp string status/reason không liên quan.

**Hướng dẫn thực hành:** Ghép ba phần mã Java ở các mục **5.1, 5.2 và 5.3**, đúng thứ tự, vào **một file MissingReasonPreservingInspector.java**. Phần 5.1 mở class, phần 5.2 bổ sung methods, phần 5.3 chứa main rồi đóng class. Không ghép ba dấu đóng class.

### 5.1. Raw model và result kiểu sealed

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class MissingReasonPreservingInspector {

    enum Fulfillment {
        HOME_DELIVERY, STORE_PICKUP
    }

    enum CaptureState {
        CAPTURED,
        ENRICHMENT_PENDING,
        REDACTED_BY_POLICY,
        LOOKUP_UNAVAILABLE
    }

    enum Outcome {
        PASS,
        FAIL_MISSING,
        FAIL_INVALID,
        UNKNOWN,
        NOT_APPLICABLE
    }

    enum MissingReason {
        KEY_ABSENT,
        EXPLICIT_JSON_NULL,
        BLANK_AFTER_TRIM
    }

    enum InvalidReason {
        WRONG_JSON_TYPE,
        SIGNAL_FIELD_CONFLICT
    }

    enum UnknownReason {
        ENRICHMENT_PENDING,
        POLICY_REDACTED,
        LOOKUP_UNAVAILABLE
    }

    // Java 17 sealed hierarchy buộc caller xử lý
    // các loại outcome khác nhau một cách tường minh.
    sealed interface FieldResult permits
            Verified, ConfirmedMissing, InvalidValue,
            Unverifiable, NotApplicable {}

    record Verified()
            implements FieldResult {}

    record ConfirmedMissing(MissingReason reason)
            implements FieldResult {}

    record InvalidValue(InvalidReason reason)
            implements FieldResult {}

    record Unverifiable(UnknownReason reason)
            implements FieldResult {}

    record NotApplicable()
            implements FieldResult {}

    record RawOrder(
        String orderId,
        Fulfillment fulfillment,
        CaptureState captureState,
        Map<String,Object> payload,
        String evidenceRef
    ) {
        RawOrder {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(fulfillment);
            Objects.requireNonNull(captureState);
            Objects.requireNonNull(payload);
            Objects.requireNonNull(evidenceRef);
            // Map.copyOf KHÔNG chấp nhận JSON null.
            // UnmodifiableMap của LinkedHashMap giữ null
            // nhưng ngăn sửa map từ caller sau khi tạo.
            payload = Collections.unmodifiableMap(
                new LinkedHashMap<>(payload));
        }
    }

    record Snapshot(
        String snapshotId,
        boolean sourceFinal,
        Instant evaluatedAt,
        List<RawOrder> orders
    ) {
        Snapshot {
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(evaluatedAt);
            orders = List.copyOf(orders);
        }
    }

    record Finding(
        String orderId,
        Fulfillment fulfillment,
        FieldResult result,
        boolean payloadKeyPresent,
        String rawTokenType,
        String sourceSnapshotId,
        String ruleVersion,
        Instant evaluatedAt,
        String evidenceRef
    ) {
        Outcome outcome() {
            return outcomeOf(result);
        }

        String reasonCode() {
            return reasonOf(result);
        }
    }

    record Metrics(
        int sourceRows,
        int eligibleRequired,
        int passed,
        int confirmedMissing,
        int invalid,
        int unknown,
        int notApplicable,
        Map<String,Long> reasonCounts
    ) {
        int decisive() {
            return passed + confirmedMissing + invalid;
        }

        int failures() {
            return confirmedMissing + invalid;
        }
    }

    record Expected(
        Outcome outcome,
        String reasonCode
    ) {}

    static final String ADDRESS_RULE_VERSION =
        "DELIVERY_ADDRESS_NONBLANK_V1";

    static final Instant S1_EVALUATED_AT =
        Instant.parse("2026-11-20T12:30:00Z");

    static final Instant S2_EVALUATED_AT =
        Instant.parse("2026-11-20T13:00:00Z");

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Outcome outcomeOf(FieldResult result) {
        if (result instanceof Verified) {
            return Outcome.PASS;
        }
        if (result instanceof ConfirmedMissing) {
            return Outcome.FAIL_MISSING;
        }
        if (result instanceof InvalidValue) {
            return Outcome.FAIL_INVALID;
        }
        if (result instanceof Unverifiable) {
            return Outcome.UNKNOWN;
        }
        if (result instanceof NotApplicable) {
            return Outcome.NOT_APPLICABLE;
        }
        throw new IllegalStateException(
            "Unsupported FieldResult subtype");
    }

    static String reasonOf(FieldResult result) {
        if (result instanceof Verified) {
            return "VALUE_VERIFIED";
        }
        if (result instanceof ConfirmedMissing x) {
            return x.reason().name();
        }
        if (result instanceof InvalidValue x) {
            return x.reason().name();
        }
        if (result instanceof Unverifiable x) {
            return x.reason().name();
        }
        if (result instanceof NotApplicable) {
            return "PICKUP_NO_ADDRESS_REQUIRED";
        }
        throw new IllegalStateException(
            "Unsupported FieldResult subtype");
    }

    static String tokenType(
            boolean keyPresent,
            Object raw) {
        if (!keyPresent) {
            return "ABSENT";
        }
        if (raw == null) {
            return "NULL";
        }
        if (raw instanceof String) {
            return "STRING";
        }
        if (raw instanceof Number) {
            return "NUMBER";
        }
        if (raw instanceof Boolean) {
            return "BOOLEAN";
        }
        return "OTHER";
    }

    static RawOrder raw(
            String snapshotId,
            String orderId,
            Fulfillment fulfillment,
            CaptureState state,
            boolean addressKeyPresent,
            Object addressValue) {
        Map<String,Object> fields =
            new LinkedHashMap<>();
        if (addressKeyPresent) {
            fields.put("deliveryAddress",addressValue);
        }
        return new RawOrder(
            orderId,fulfillment,state,fields,
            "evidence://fixture/" + snapshotId + "/"
                + orderId);
    }

    static FieldResult classifyField(RawOrder row) {
        boolean hasKey =
            row.payload().containsKey("deliveryAddress");

        // Applicability được tính từ fulfillment,
        // KHÔNG tính từ việc có/không có address.
        if (row.fulfillment() == Fulfillment.STORE_PICKUP) {
            return new NotApplicable();
        }

        // State ngoài băng có ý nghĩa khác với raw null.
        if (row.captureState() != CaptureState.CAPTURED) {
            // Không tự tin một bên nếu status và payload
            // mâu thuẫn; đây là invalid evidence.
            if (hasKey) {
                return new InvalidValue(
                    InvalidReason.SIGNAL_FIELD_CONFLICT);
            }

            return switch (row.captureState()) {
                case ENRICHMENT_PENDING ->
                    new Unverifiable(
                        UnknownReason.ENRICHMENT_PENDING);
                case REDACTED_BY_POLICY ->
                    new Unverifiable(
                        UnknownReason.POLICY_REDACTED);
                case LOOKUP_UNAVAILABLE ->
                    new Unverifiable(
                        UnknownReason.LOOKUP_UNAVAILABLE);
                case CAPTURED ->
                    throw new IllegalStateException(
                        "Unexpected CAPTURED state");
            };
        }

        if (!hasKey) {
            return new ConfirmedMissing(
                MissingReason.KEY_ABSENT);
        }

        // Map.get chỉ gọi sau khi containsKey.
        Object value = row.payload().get(
            "deliveryAddress");

        if (value == null) {
            return new ConfirmedMissing(
                MissingReason.EXPLICIT_JSON_NULL);
        }

        if (!(value instanceof String stringValue)) {
            return new InvalidValue(
                InvalidReason.WRONG_JSON_TYPE);
        }

        if (stringValue.strip().isEmpty()) {
            return new ConfirmedMissing(
                MissingReason.BLANK_AFTER_TRIM);
        }

        // Chỉ xác minh nonblank string theo rule v1.
        // Không xác nhận địa chỉ có thật / giao được.
        return new Verified();
    }

    static Finding evaluate(
            Snapshot snapshot,
            RawOrder row) {
        boolean hasKey =
            row.payload().containsKey("deliveryAddress");
        Object rawValue = hasKey
            ? row.payload().get("deliveryAddress")
            : null;

        return new Finding(
            row.orderId(),
            row.fulfillment(),
            classifyField(row),
            hasKey,
            tokenType(hasKey,rawValue),
            snapshot.snapshotId(),
            ADDRESS_RULE_VERSION,
            snapshot.evaluatedAt(),
            row.evidenceRef());
    }

    static List<Finding> evaluateSnapshot(
            Snapshot snapshot) {
        List<Finding> result = new ArrayList<>();
        for (RawOrder row : snapshot.orders()) {
            result.add(evaluate(snapshot,row));
        }
        return List.copyOf(result);
    }
~~~

**Chú ý:** UnmodifiableMap của LinkedHashMap cho phép giữ một key có value null; Map.copyOf và Map.of lại **không nhận null**. Việc giữ null ở boundary là có chủ đích để phân biệt **EXPLICIT_JSON_NULL** với **KEY_ABSENT**. Trong production, nested mutable values cần deep-copy hoặc immutable JSON representation; ví dụ chỉ dùng primitives/strings.

Không log trực tiếp toàn bộ RawOrder/payload vì có thể chứa địa chỉ thật. Method evaluate ghi **token type và evidence reference**, không ghi nguyên văn địa chỉ vào Finding.

### 5.2. Metrics, manifest, gate và golden oracle

~~~java
    static Metrics summarize(List<Finding> findings) {
        int passed=0, missing=0, invalid=0;
        int unknown=0, notApplicable=0, required=0;
        Map<String,Long> reasons = new TreeMap<>();

        for (Finding finding : findings) {
            reasons.merge(
                finding.reasonCode(),1L,Long::sum);

            if (finding.fulfillment()
                    == Fulfillment.HOME_DELIVERY) {
                required++;
                check(
                    finding.outcome()
                        != Outcome.NOT_APPLICABLE,
                    "Home delivery cannot be N/A");
            } else {
                check(
                    finding.outcome()
                        == Outcome.NOT_APPLICABLE,
                    "Pickup should be N/A for this rule");
            }

            switch (finding.outcome()) {
                case PASS -> passed++;
                case FAIL_MISSING -> missing++;
                case FAIL_INVALID -> invalid++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        check(
            required == passed + missing + invalid
                + unknown,
            "Eligible denominator conservation");
        check(
            findings.size() == required + notApplicable,
            "All findings accounted for");

        return new Metrics(
            findings.size(),required,passed,
            missing,invalid,unknown,notApplicable,
            Map.copyOf(reasons));
    }

    static Set<String> expectedOrderIds() {
        // Manifest là fixture khai báo độc lập với raw.
        return Set.of(
            "D001","D002","D003","D004","D005",
            "D006","D007","D008","D009","D010",
            "P011","P012");
    }

    static boolean manifestMatches(
            Snapshot snapshot,
            Set<String> expected) {
        Set<String> found = new HashSet<>();
        for (RawOrder row : snapshot.orders()) {
            if (!found.add(row.orderId())) {
                return false; // Duplicate logical ID.
            }
        }
        return found.equals(expected)
            && snapshot.orders().size() == expected.size();
    }

    static String releaseGate(
            Snapshot snapshot,
            List<Finding> findings,
            Set<String> expected) {

        if (!snapshot.sourceFinal()) {
            return "HOLD_SOURCE_NOT_FINAL";
        }

        if (!manifestMatches(snapshot,expected)
                || findings.size() != snapshot.orders().size()) {
            return "BLOCKED_POPULATION";
        }

        for (Finding f : findings) {
            if (!f.sourceSnapshotId().equals(
                    snapshot.snapshotId())
                    || !f.ruleVersion().equals(
                        ADDRESS_RULE_VERSION)
                    || !f.evaluatedAt().equals(
                        snapshot.evaluatedAt())) {
                return "BLOCKED_EVIDENCE_LINEAGE";
            }
        }

        Metrics m = summarize(findings);

        if (m.failures() > 0 && m.unknown() > 0) {
            return "BLOCKED_DQ_AND_UNVERIFIED";
        }
        if (m.failures() > 0) {
            return "BLOCKED_DQ";
        }
        if (m.unknown() > 0) {
            return "HOLD_UNVERIFIED";
        }
        return "PASS_ADDRESS_RULE";
    }

    static Map<String,Expected> goldenS1() {
        // Không gọi evaluator để tạo expected.
        return Map.ofEntries(
            Map.entry("D001",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D002",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D003",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D004",new Expected(
                Outcome.FAIL_MISSING,"KEY_ABSENT")),
            Map.entry("D005",new Expected(
                Outcome.FAIL_MISSING,"EXPLICIT_JSON_NULL")),
            Map.entry("D006",new Expected(
                Outcome.FAIL_MISSING,"BLANK_AFTER_TRIM")),
            Map.entry("D007",new Expected(
                Outcome.UNKNOWN,"ENRICHMENT_PENDING")),
            Map.entry("D008",new Expected(
                Outcome.UNKNOWN,"POLICY_REDACTED")),
            Map.entry("D009",new Expected(
                Outcome.UNKNOWN,"LOOKUP_UNAVAILABLE")),
            Map.entry("D010",new Expected(
                Outcome.FAIL_INVALID,"WRONG_JSON_TYPE")),
            Map.entry("P011",new Expected(
                Outcome.NOT_APPLICABLE,
                "PICKUP_NO_ADDRESS_REQUIRED")),
            Map.entry("P012",new Expected(
                Outcome.NOT_APPLICABLE,
                "PICKUP_NO_ADDRESS_REQUIRED"))
        );
    }

    static Map<String,Finding> byId(
            List<Finding> findings) {
        Map<String,Finding> result = new HashMap<>();
        for (Finding f : findings) {
            check(
                result.put(f.orderId(),f)==null,
                "Duplicate finding " + f.orderId());
        }
        return Map.copyOf(result);
    }

    static void verifyGolden(
            List<Finding> findings,
            Map<String,Expected> oracle) {
        Map<String,Finding> actual = byId(findings);
        check(
            actual.keySet().equals(oracle.keySet()),
            "Golden ID set mismatch");
        for (Map.Entry<String,Expected> entry
                : oracle.entrySet()) {
            Finding f = actual.get(entry.getKey());
            Expected e = entry.getValue();

            check(
                f.outcome()==e.outcome()
                && f.reasonCode().equals(e.reasonCode()),
                "Golden mismatch for " + entry.getKey());
        }
    }
~~~

**Chính sách release minh họa là fail-closed:** dù chỉ kiểm một rule địa chỉ, nguồn phải FINAL, manifest đúng, evidence đúng version; FAIL và UNKNOWN đều ngăn PASS. Trong production, quyết định phát hành toàn data product còn phải kiểm **các rule DATA_QUALITY khác** và quy trình governance riêng.

Metrics giữ **reasonCounts đầy đủ**, nhưng không nên công bố các tỷ lệ có mẫu số 0 như 0/0=0%. Nếu required=0 (toàn STORE_PICKUP), rule là **NOT_APPLICABLE trên toàn population**, không phải “100% địa chỉ đầy đủ”; dashboard phải hiển thị N/A hoặc không xác định theo contract.


### 5.3. Fixture, kiểm chứng và snapshot correction

~~~java
    static Snapshot originalS1() {
        List<RawOrder> rows = List.of(
            raw("SHIP-S1","D001",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"12 Example Street"),

            raw("SHIP-S1","D002",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"5 Demo Avenue"),

            raw("SHIP-S1","D003",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"8 Sample Lane"),

            raw("SHIP-S1","D004",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                false,null),

            raw("SHIP-S1","D005",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,null),

            raw("SHIP-S1","D006",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"   "),

            raw("SHIP-S1","D007",
                Fulfillment.HOME_DELIVERY,
                CaptureState.ENRICHMENT_PENDING,
                false,null),

            raw("SHIP-S1","D008",
                Fulfillment.HOME_DELIVERY,
                CaptureState.REDACTED_BY_POLICY,
                false,null),

            raw("SHIP-S1","D009",
                Fulfillment.HOME_DELIVERY,
                CaptureState.LOOKUP_UNAVAILABLE,
                false,null),

            raw("SHIP-S1","D010",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,Integer.valueOf(1234)),

            raw("SHIP-S1","P011",
                Fulfillment.STORE_PICKUP,
                CaptureState.CAPTURED,
                false,null),

            raw("SHIP-S1","P012",
                Fulfillment.STORE_PICKUP,
                CaptureState.CAPTURED,
                false,null)
        );
        return new Snapshot(
            "SHIP-S1",true,S1_EVALUATED_AT,rows);
    }

    static Snapshot correctedS2(Snapshot original) {
        List<RawOrder> corrected = new ArrayList<>();
        for (RawOrder row : original.orders()) {
            boolean present = row.payload().containsKey(
                "deliveryAddress");
            Object rawValue = present
                ? row.payload().get("deliveryAddress")
                : null;
            CaptureState state = row.captureState();

            if (row.orderId().equals("D004")) {
                // Correction là version mới.
                present = true;
                rawValue = "9 Corrected Street";
                state = CaptureState.CAPTURED;
            }

            corrected.add(raw(
                "SHIP-S2",
                row.orderId(),row.fulfillment(),
                state,present,rawValue));
        }
        return new Snapshot(
            "SHIP-S2",true,S2_EVALUATED_AT,corrected);
    }

    static void checkMetrics(
            Metrics actual,
            int pass,
            int missing,
            int invalid,
            int unknown,
            int skipped) {
        check(actual.sourceRows()==12,
            "Source rows must remain 12");
        check(actual.eligibleRequired()==10,
            "Required delivery orders must remain 10");
        check(actual.passed()==pass,
            "PASS count");
        check(actual.confirmedMissing()==missing,
            "Confirmed missing count");
        check(actual.invalid()==invalid,
            "Invalid count");
        check(actual.unknown()==unknown,
            "Unknown count");
        check(actual.notApplicable()==skipped,
            "N/A count");
        check(actual.decisive()
                == pass+missing+invalid,
            "Decisive coverage invariant");
    }

    public static void main(String[] args) {
        Set<String> manifest = expectedOrderIds();

        Snapshot s1 = originalS1();
        check(manifestMatches(s1,manifest),
            "Source S1 matches 12 expected IDs");

        List<Finding> first = evaluateSnapshot(s1);
        verifyGolden(first,goldenS1());

        Metrics m1 = summarize(first);
        checkMetrics(m1,3,3,1,3,2);
        check(m1.decisive()==7,
            "7/10 decisive evidence");
        check(m1.failures()==4,
            "Four confirmed failures among required");

        Map<String,Finding> f1 = byId(first);

        // Phân biệt key vắng và key có giá trị null:
        check(
            !f1.get("D004").payloadKeyPresent()
              && f1.get("D004").rawTokenType()
                  .equals("ABSENT"),
            "D004 raw key absent");

        check(
            f1.get("D005").payloadKeyPresent()
              && f1.get("D005").rawTokenType()
                  .equals("NULL"),
            "D005 explicit JSON null");

        check(
            f1.get("D006").payloadKeyPresent()
              && f1.get("D006").rawTokenType()
                  .equals("STRING"),
            "D006 blank string retained as token");

        check(
            f1.get("D010").payloadKeyPresent()
              && f1.get("D010").rawTokenType()
                  .equals("NUMBER")
              && f1.get("D010").outcome()
                  == Outcome.FAIL_INVALID,
            "D010 wrong type, not missing");

        // UNKNOWN không bị đổi thành FAIL_MISSING:
        for (String id : List.of("D007","D008","D009")) {
            check(
                f1.get(id).outcome()==Outcome.UNKNOWN,
                "Unknown reason preserved for " + id);
        }

        check(
            m1.reasonCounts().get("KEY_ABSENT")==1L
              && m1.reasonCounts().get(
                  "EXPLICIT_JSON_NULL")==1L
              && m1.reasonCounts().get(
                  "BLANK_AFTER_TRIM")==1L
              && m1.reasonCounts().get(
                  "ENRICHMENT_PENDING")==1L
              && m1.reasonCounts().get(
                  "POLICY_REDACTED")==1L
              && m1.reasonCounts().get(
                  "LOOKUP_UNAVAILABLE")==1L
              && m1.reasonCounts().get(
                  "WRONG_JSON_TYPE")==1L,
            "All distinct reason buckets retained");

        String gate1=releaseGate(s1,first,manifest);
        check(
            gate1.equals("BLOCKED_DQ_AND_UNVERIFIED"),
            "S1 has confirmed failures and unknowns");

        // Mutation: redaction không phải JSON null nguồn.
        check(
            !f1.get("D008").reasonCode()
                .equals(f1.get("D005").reasonCode()),
            "Privacy masking is not explicit null");

        // Mutation: state PENDING mâu thuẫn field có value.
        RawOrder conflicting = raw(
            "SHIP-S1","TEST-CONFLICT",
            Fulfillment.HOME_DELIVERY,
            CaptureState.ENRICHMENT_PENDING,
            true,"12 Example Street");
        Finding conflict = evaluate(s1,conflicting);
        check(
            conflict.outcome()==Outcome.FAIL_INVALID
              && conflict.reasonCode().equals(
                  "SIGNAL_FIELD_CONFLICT"),
            "Contradictory metadata must be detected");

        // Mutation: mất một record khỏi source.
        List<RawOrder> missingEvent =
            new ArrayList<>(s1.orders());
        missingEvent.removeIf(
            row -> row.orderId().equals("D006"));
        Snapshot incomplete = new Snapshot(
            "SHIP-S1",true,
            S1_EVALUATED_AT,missingEvent);

        check(
            !manifestMatches(incomplete,manifest),
            "Manifest must reject dropped D006");
        check(
            releaseGate(incomplete,
                evaluateSnapshot(incomplete),manifest)
                .equals("BLOCKED_POPULATION"),
            "Population loss must block release");

        // Mutation: duplicate accepted logical event.
        List<RawOrder> duplicated =
            new ArrayList<>(s1.orders());
        duplicated.add(s1.orders().get(0));
        Snapshot doubleReceived = new Snapshot(
            "SHIP-S1",true,
            S1_EVALUATED_AT,duplicated);
        check(
            !manifestMatches(doubleReceived,manifest),
            "Duplicate D001 must fail logical ID manifest");

        // Source chưa FINAL không cho PASS.
        Snapshot notFinal = new Snapshot(
            "SHIP-S1",false,
            S1_EVALUATED_AT,s1.orders());
        check(
            releaseGate(
                notFinal,evaluateSnapshot(notFinal),manifest)
                .equals("HOLD_SOURCE_NOT_FINAL"),
            "Unfinalized source must not become PASS");

        // Tạo correction snapshot, không sửa SHIP-S1.
        Snapshot s2=correctedS2(s1);
        check(manifestMatches(s2,manifest),
            "Correction preserves business ID set");

        List<Finding> second=evaluateSnapshot(s2);
        Metrics m2=summarize(second);
        checkMetrics(m2,4,2,1,3,2);

        Map<String,Expected> goldenS2 =
            new HashMap<>(goldenS1());
        goldenS2.put("D004",
            new Expected(Outcome.PASS,"VALUE_VERIFIED"));
        verifyGolden(second,Map.copyOf(goldenS2));

        check(
            byId(first).get("D004").reasonCode()
                .equals("KEY_ABSENT"),
            "Historical S1 reason immutable");
        check(
            byId(second).get("D004").reasonCode()
                .equals("VALUE_VERIFIED"),
            "New S2 correction visible");

        String gate2=releaseGate(s2,second,manifest);
        check(
            gate2.equals("BLOCKED_DQ_AND_UNVERIFIED"),
            "Correction is not full quality PASS");

        // Chỉ in metadata/metrics, không in địa chỉ.
        System.out.println(
            "SOURCE=SHIP-S1 12_LOGICAL_ORDERS");
        System.out.println(
            "REQUIRED=10 NOT_APPLICABLE=2");
        System.out.println(
            "S1=3_PASS_3_FAIL_MISSING_1_FAIL_INVALID"
                + "_3_UNKNOWN_2_NOT_APPLICABLE");
        System.out.println(
            "S1_STRICT_PASS=3/10"
                + " DECISIVE=7/10"
                + " VERIFIED_ONLY=3/7");
        System.out.println("S1_GATE=" + gate1);
        System.out.println(
            "S2=4_PASS_2_FAIL_MISSING_1_FAIL_INVALID"
                + "_3_UNKNOWN_2_NOT_APPLICABLE");
        System.out.println("S2_GATE=" + gate2);
        System.out.println(
            "D004_HISTORY=S1_KEY_ABSENT_TO_S2_VERIFIED");
        System.out.println(
            "MUTATIONS=CONFLICT_MISSING_DUPLICATE"
                + "_NOT_FINAL_DETECTED");
        System.out.println(
            "GOLDEN_ORACLE=12_IDS_MATCHED");
    }
}
~~~

### 5.4. Kết quả mong đợi trên fixture

~~~text
SOURCE=SHIP-S1 12_LOGICAL_ORDERS
REQUIRED=10 NOT_APPLICABLE=2
S1=3_PASS_3_FAIL_MISSING_1_FAIL_INVALID_3_UNKNOWN_2_NOT_APPLICABLE
S1_STRICT_PASS=3/10 DECISIVE=7/10 VERIFIED_ONLY=3/7
S1_GATE=BLOCKED_DQ_AND_UNVERIFIED
S2=4_PASS_2_FAIL_MISSING_1_FAIL_INVALID_3_UNKNOWN_2_NOT_APPLICABLE
S2_GATE=BLOCKED_DQ_AND_UNVERIFIED
D004_HISTORY=S1_KEY_ABSENT_TO_S2_VERIFIED
MUTATIONS=CONFLICT_MISSING_DUPLICATE_NOT_FINAL_DETECTED
GOLDEN_ORACLE=12_IDS_MATCHED
~~~

Đây là **expected output của chương trình tham khảo, chưa phải kết quả chạy thực tế**. Mọi payload trong ví dụ là synthetic; production cần parser/connector thật, secure evidence storage, identity/authentication và persistence.

### 5.5. Vì sao sealed interface giúp giảm nhầm lẫn?

- **ConfirmedMissing** chỉ mang MissingReason: KEY_ABSENT, EXPLICIT_JSON_NULL, BLANK_AFTER_TRIM.
- **InvalidValue** chỉ mang InvalidReason: WRONG_JSON_TYPE, SIGNAL_FIELD_CONFLICT.
- **Unverifiable** chỉ mang UnknownReason: ENRICHMENT_PENDING, POLICY_REDACTED, LOOKUP_UNAVAILABLE.
- **Verified** và **NotApplicable** không thể mang lý do của sai nhóm.
- Khi bổ sung reason mới, phải quyết định policy, retry và metric bucket tương ứng.

Java 17 hỗ trợ record, sealed interface và pattern matching qua instanceof ở mức ổn định, không cần bật preview features. Trong hệ thống lớn nên dùng typed DTO/value object thay vì Map<String,Object> ở mọi tầng; nhưng **boundary parser vẫn phải giữ field omitted khác explicit null**.


## 6. Những lỗi Java/API làm mất nguyên nhân

### 6.1. Map.get không phân biệt omitted với JSON null

~~~java
Map<String,Object> omitted = Map.of();

Map<String,Object> explicitNull =
    new java.util.HashMap<>();
explicitNull.put("deliveryAddress",null);

System.out.println(
    omitted.get("deliveryAddress")==null);          // true
System.out.println(
    explicitNull.get("deliveryAddress")==null);      // true

System.out.println(
    omitted.containsKey("deliveryAddress"));        // false
System.out.println(
    explicitNull.containsKey("deliveryAddress"));    // true
~~~

**Hai kết quả Map.get giống nhau, nhưng source semantics khác.** Cần presence bit hoặc token kind. Java Map.of/Map.copyOf **không chấp nhận null**, nên đừng dùng chúng để sao chép raw JSON có explicit null rồi tự xóa key cho hết lỗi; hành động đó đổi dữ liệu bằng chứng.

### 6.2. Optional.empty không phải lý do nguồn thiếu

~~~java
java.util.Optional<String> a =
    java.util.Optional.empty();

java.util.Optional<String> b =
    java.util.Optional.ofNullable(null);
~~~

Cả hai đều empty. **Optional** hữu ích khi API chỉ cần diễn đạt “có/không có giá trị” ở tầng đã được quyết định về provenance, nhưng **không thể thay reason-coded observation**. Nếu cần phân biệt absent/null/N/A/pending, dùng result type hoặc metadata độc lập.

### 6.3. Đặt mặc định để làm đẹp tỷ lệ

~~~java
// SAI nếu biến placeholder thành business address thật:
String address =
    java.util.Objects.requireNonNullElse(
        payload.get("deliveryAddress"),
        "UNKNOWN_ADDRESS");
~~~

Placeholder là chuỗi nonblank, có thể làm rule required-address PASS dù thực tế không có địa chỉ giao hàng. Nếu UI cần hiển thị “chưa có địa chỉ”, hãy sử dụng **display-only placeholder** và giữ nguyên **source reason**; không ghi lại vào canonical field hoặc dùng nó cho routing.

### 6.4. Serializer và PATCH: absent có thể khác clear

Một PATCH payload **vắng field** có thể nghĩa là giữ nguyên, còn **field hiện diện với JSON null** có thể nghĩa là yêu cầu xóa theo contract. Trộn hai trường hợp thành một Java null làm API vô tình xóa địa chỉ hoặc bỏ qua yêu cầu xóa.

~~~text
PATCH field omitted   -> NO_CHANGE
PATCH explicit null   -> CLEAR_VALUE (nếu contract cho phép)
PATCH nonblank text   -> SET_VALUE
PATCH blank text      -> VALIDATION_ERROR hoặc rule-defined clear
~~~

Đây là **một contract ví dụ**, không phải luật chung cho mọi API. Giá trị null phải được diễn giải theo **endpoint, source, schema version, operation type và thời điểm**.

### 6.5. JSON library, DTO và token kind

Khi dùng Jackson hoặc thư viện tương đương, mapping JSON thẳng vào POJO/record có thể đưa cả **field omitted** và **explicit JSON null** thành cùng một Java null nếu không theo dõi presence. Với cây JSON, phải kiểm riêng field có hay không và giá trị là null node; với streaming parser, lưu token kind; với typed DTO, dùng wrapper/presence bit hoặc custom deserializer.

Không đánh đồng:
- Missing property trong JSON schema.
- JSON null node.
- Java null hay Optional.empty.
- SQL NULL sau ETL.
- UNKNOWN do quyền truy cập/reference.
- NOT_APPLICABLE do logic nghiệp vụ.

Ngay cả khi các lớp UI đều hiển thị ô trống, nguyên nhân và hành động sửa lỗi có thể hoàn toàn khác.

### 6.6. Catch Exception rồi trả null

~~~java
// SAI: lỗi phụ thuộc bị trá hình thành thiếu dữ liệu.
static String unsafeLookup() {
    try {
        throw new IllegalStateException(
            "reference service timeout");
    } catch (Exception ignored) {
        return null;
    }
}
~~~

Với timeout đã được phân loại, trả **UNKNOWN / LOOKUP_UNAVAILABLE**, ghi retryable error metadata, dùng bounded retry/backoff và circuit breaker. Với bug lập trình, serialization corruption hoặc lỗi hệ thống không được phân loại, ghi **ERROR** / incident; không tự gọi đó là “không có địa chỉ”.

### 6.7. NOT_APPLICABLE không suy từ raw null

P011 STORE_PICKUP không yêu cầu deliveryAddress; D005 HOME_DELIVERY với JSON null là confirmed missing. Cùng raw token/null-like nhưng **eligibility khác nhau**. Khi đổi business rule về pickup, tạo **rule version mới** và đánh giá lại, không viết lại lịch sử.

### 6.8. Chuỗi sentinel “N/A”, “NULL”, “-” và số 0

Các hệ thống legacy thường gửi literal “NULL”, “N/A”, “-”, “UNKNOWN” hoặc 0. **Không tự quy tất cả thành missing** nếu chưa có schema/field contract: số 0 có thể là giá trị hợp lệ của amount/count, và ký tự “-” có thể là mã. Với deliveryAddress, policy có thể quy định các sentinel không hợp lệ hoặc missing-coded, nhưng phải lưu **raw token, normalized outcome, reason SENTINEL_VALUE và rule version**, không ghi đè token trước khi audit.

### 6.9. Trường whitespace và Unicode

String.strip() xử lý Unicode whitespace tốt hơn trim() trong nhiều trường hợp, nhưng không phải mọi ký tự hiển thị như khoảng trắng đều được coi là whitespace theo cùng quy tắc. Nếu muốn bắt NBSP, zero-width space, normalization NFKC hoặc locale-specific punctuation, cần **định nghĩa normalization policy có version và test riêng**, tránh vô tình xóa dữ liệu hợp lệ. Đối với địa chỉ tiếng Việt, tự dùng regex ASCII có thể báo invalid giả.

### 6.10. Dùng String.valueOf(null) cũng có thể tạo giá trị giả

~~~java
String bad =
    String.valueOf((Object) null);
// bad == "null" là chuỗi có bốn ký tự.
// Required-nonblank rule có thể nhầm là PASS.
~~~

Không ép dữ liệu thiếu thành literal “null” để dùng trong output business. Mọi bước normalize phải giữ **presence/source token kind** trước, kết quả presentation sau.

### 6.11. Ưu tiên kiểm áp dụng trước khi kết luận thiếu

Một rule địa chỉ chỉ áp dụng cho HOME_DELIVERY. Nếu pipeline loại những records address==null **trước khi biết fulfillment**, mất khả năng phân biệt pickup N/A với home missing. **Eligibility không được phụ thuộc vào giá trị đang được kiểm**, trừ khi business contract định nghĩa rõ điều kiện đó.

### 6.12. Outcome ERROR, UNKNOWN và FAIL không giống nhau

| Trạng thái | Ý nghĩa | Ví dụ | Hành động |
|---|---|---|---|
| FAIL_MISSING | Có bằng chứng vi phạm requirement thiếu field | D004/D005/D006 | Producer correction |
| FAIL_INVALID | Có token/metadata mâu thuẫn rule | D010 | Quarantine/schema fix |
| UNKNOWN | Chưa xác minh được theo evidence hiện có | D007/D008/D009 | Retry/secure proof/reference |
| ERROR | Validator/infra bản thân không đánh giá thành công | Java process chết giữa chừng | Incident + re-run, không giả lập result |
| NOT_RUN | Required check chưa thực thi | Rule inventory có slot nhưng thiếu result | Hold theo deadline |
| NOT_APPLICABLE | Rule không yêu cầu với record | P011/P012 | Loại khỏi denominator field rule |
| PASS | Có bằng chứng đạt rule định nghĩa | D001/D002/D003 | Giữ lineage, không suy ra accuracy |

Chương trình minh họa dùng **sealed FieldResult cho các outcomes đã tính xong**. **ERROR và NOT_RUN là trạng thái của execution/check inventory**, nên phải được lưu ở tầng điều phối, không tạo giả một Finding=PASS khi evaluator chưa chạy.


## 7. PostgreSQL hỗ trợ: lưu kết quả kèm nguyên nhân

SQL dưới đây **không thay Java evaluator**; nó biểu diễn cách lưu **outcome/reason/lineage** để audit, profiling và đối soát hai snapshots. Chạy các đoạn theo thứ tự trong cùng **PostgreSQL session**; dùng **bảng TEMP**, không đụng production.

### 7.1. Snapshot metadata và manifest độc lập

~~~sql
CREATE TEMP TABLE dq_missing_snapshots (
    snapshot_id text PRIMARY KEY,
    evaluation_id text NOT NULL UNIQUE,
    source_final boolean NOT NULL,
    evaluated_at timestamptz NOT NULL,
    rule_version text NOT NULL
);

INSERT INTO dq_missing_snapshots VALUES
(
 'SHIP-S1','RUN-S1',true,
 '2026-11-20 12:30:00+00',
 'DELIVERY_ADDRESS_NONBLANK_V1'
),
(
 'SHIP-S2','RUN-S2',true,
 '2026-11-20 13:00:00+00',
 'DELIVERY_ADDRESS_NONBLANK_V1'
);

CREATE TEMP TABLE dq_missing_expected_ids (
    snapshot_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY(snapshot_id,order_id)
);

-- Inventory fixture được khai báo độc lập với output.
INSERT INTO dq_missing_expected_ids
SELECT s.snapshot_id, 'D' || lpad(n::text,3,'0')
FROM dq_missing_snapshots AS s
CROSS JOIN generate_series(1,10) AS n;

INSERT INTO dq_missing_expected_ids
SELECT s.snapshot_id, 'P' || lpad(n::text,3,'0')
FROM dq_missing_snapshots AS s
CROSS JOIN generate_series(11,12) AS n;
~~~

Nếu một logical order không được ghi vào evidence, bảng kết quả không được “co mẫu số” bằng cách chỉ đếm existing rows; expected inventory đã có đủ D001…D010 và P011/P012.

### 7.2. Schema lưu findings và provenance

~~~sql
CREATE TEMP TABLE dq_missing_findings (
    evaluation_id text NOT NULL,
    snapshot_id text NOT NULL,
    order_id text NOT NULL,
    fulfillment text NOT NULL CHECK (
        fulfillment IN ('HOME_DELIVERY','STORE_PICKUP')
    ),
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS',
            'FAIL_MISSING',
            'FAIL_INVALID',
            'UNKNOWN',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    payload_key_present boolean NOT NULL,
    raw_token_type text NOT NULL,
    evidence_ref text NOT NULL,
    rule_version text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY(evaluation_id,order_id)
);
~~~

Trong hệ thống production, nên dùng **reason code registry có version** và constraints/foreign keys tới evaluation/snapshot metadata. Trong fixture, ta giữ reason_code là text có kiểm bằng oracle, để mô phỏng sai lệch và kiểm engine có phát hiện không. Không lưu raw address hoặc token đầy đủ vào bảng log công khai.

### 7.3. Ghi 12 expected outcomes của SHIP-S1

~~~sql
INSERT INTO dq_missing_findings
(
 evaluation_id,snapshot_id,order_id,fulfillment,
 outcome,reason_code,payload_key_present,
 raw_token_type,evidence_ref,
 rule_version,evaluated_at
)
SELECT
 'RUN-S1',
 'SHIP-S1',
 v.order_id,
 v.fulfillment,
 v.outcome,
 v.reason_code,
 v.payload_key_present,
 v.raw_token_type,
 'evidence://fixture/SHIP-S1/' || v.order_id,
 'DELIVERY_ADDRESS_NONBLANK_V1',
 '2026-11-20 12:30:00+00'::timestamptz
FROM (
    VALUES
    ('D001','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D002','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D003','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D004','HOME_DELIVERY','FAIL_MISSING',
     'KEY_ABSENT',false,'ABSENT'),
    ('D005','HOME_DELIVERY','FAIL_MISSING',
     'EXPLICIT_JSON_NULL',true,'NULL'),
    ('D006','HOME_DELIVERY','FAIL_MISSING',
     'BLANK_AFTER_TRIM',true,'STRING'),
    ('D007','HOME_DELIVERY','UNKNOWN',
     'ENRICHMENT_PENDING',false,'ABSENT'),
    ('D008','HOME_DELIVERY','UNKNOWN',
     'POLICY_REDACTED',false,'ABSENT'),
    ('D009','HOME_DELIVERY','UNKNOWN',
     'LOOKUP_UNAVAILABLE',false,'ABSENT'),
    ('D010','HOME_DELIVERY','FAIL_INVALID',
     'WRONG_JSON_TYPE',true,'NUMBER'),
    ('P011','STORE_PICKUP','NOT_APPLICABLE',
     'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT'),
    ('P012','STORE_PICKUP','NOT_APPLICABLE',
     'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT')
) AS v(
    order_id,fulfillment,outcome,reason_code,
    payload_key_present,raw_token_type
);
~~~

Kỳ vọng các giá trị lý do **không bị chuẩn hóa về một mã NULL chung**. Reason CODE phụ thuộc contract; một phiên bản rule khác có thể coi blank là INVALID thay vì FAIL_MISSING, nhưng phải ghi rule version mới và giữ nguyên kết quả lịch sử.

### 7.4. Tạo SHIP-S2 có correction D004, không sửa S1

~~~sql
INSERT INTO dq_missing_findings
(
 evaluation_id,snapshot_id,order_id,fulfillment,
 outcome,reason_code,payload_key_present,
 raw_token_type,evidence_ref,
 rule_version,evaluated_at
)
SELECT
 'RUN-S2',
 'SHIP-S2',
 order_id,
 fulfillment,
 CASE WHEN order_id='D004'
      THEN 'PASS' ELSE outcome END,
 CASE WHEN order_id='D004'
      THEN 'VALUE_VERIFIED' ELSE reason_code END,
 CASE WHEN order_id='D004'
      THEN true ELSE payload_key_present END,
 CASE WHEN order_id='D004'
      THEN 'STRING' ELSE raw_token_type END,
 'evidence://fixture/SHIP-S2/' || order_id,
 'DELIVERY_ADDRESS_NONBLANK_V1',
 '2026-11-20 13:00:00+00'::timestamptz
FROM dq_missing_findings
WHERE evaluation_id='RUN-S1';
~~~

Truy vết riêng D004:

~~~sql
SELECT
    evaluation_id,snapshot_id,order_id,
    outcome,reason_code,payload_key_present,
    raw_token_type,evaluated_at
FROM dq_missing_findings
WHERE order_id='D004'
ORDER BY evaluated_at;
~~~

Kỳ vọng:

~~~text
RUN-S1 SHIP-S1 D004 FAIL_MISSING KEY_ABSENT    false ABSENT 12:30 UTC
RUN-S2 SHIP-S2 D004 PASS         VALUE_VERIFIED true  STRING 13:00 UTC
~~~

Một current-state projection có thể chọn S2, nhưng auditor vẫn phải truy được S1 tại thời điểm 12:30.

### 7.5. Metrics với mẫu số đúng

~~~sql
CREATE TEMP VIEW dq_missing_metrics AS
SELECT
    evaluation_id,
    snapshot_id,
    count(*)::integer AS observed_orders,
    count(*) FILTER (
        WHERE fulfillment='HOME_DELIVERY'
    )::integer AS required_orders,
    count(*) FILTER (
        WHERE outcome='PASS'
    )::integer AS passed,
    count(*) FILTER (
        WHERE outcome='FAIL_MISSING'
    )::integer AS confirmed_missing,
    count(*) FILTER (
        WHERE outcome='FAIL_INVALID'
    )::integer AS invalid,
    count(*) FILTER (
        WHERE outcome='UNKNOWN'
    )::integer AS unknowns,
    count(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    )::integer AS skipped
FROM dq_missing_findings
GROUP BY evaluation_id,snapshot_id;
~~~

~~~sql
SELECT
    evaluation_id,
    observed_orders,
    required_orders,
    passed,confirmed_missing,invalid,unknowns,skipped,
    round(passed::numeric
        / nullif(required_orders,0),4)
        AS strict_pass_rate,
    round((passed+confirmed_missing+invalid)::numeric
        / nullif(required_orders,0),4)
        AS decisive_coverage,
    round(passed::numeric
        / nullif(passed+confirmed_missing+invalid,0),4)
        AS verified_only_pass_rate
FROM dq_missing_metrics
ORDER BY evaluation_id;
~~~

Kỳ vọng:

~~~text
RUN-S1 12 10 3 3 1 3 2   strict=0.3000 decisive=0.7000 verified_only=0.4286
RUN-S2 12 10 4 2 1 3 2   strict=0.4000 decisive=0.7000 verified_only=0.5714
~~~

**NULLIF** giữ undefined rate khi mẫu số 0 thay vì gán 0 hoặc 100% giả tạo. Strict numerator không thay đổi chỉ vì các results UNKNOWN chưa phân định được.

### 7.6. Reason-code profiling

~~~sql
SELECT
    evaluation_id,
    outcome,
    reason_code,
    count(*) AS records
FROM dq_missing_findings
GROUP BY evaluation_id,outcome,reason_code
ORDER BY evaluation_id,outcome,reason_code;
~~~

Kỳ vọng RUN-S1:

~~~text
PASS            VALUE_VERIFIED              3
FAIL_MISSING    KEY_ABSENT                  1
FAIL_MISSING    EXPLICIT_JSON_NULL          1
FAIL_MISSING    BLANK_AFTER_TRIM            1
FAIL_INVALID    WRONG_JSON_TYPE             1
UNKNOWN         ENRICHMENT_PENDING          1
UNKNOWN         POLICY_REDACTED             1
UNKNOWN         LOOKUP_UNAVAILABLE          1
NOT_APPLICABLE  PICKUP_NO_ADDRESS_REQUIRED  2
~~~

Nếu chỉ GROUP BY outcome, ba confirmed missing reasons và ba unknown reasons sẽ bị trộn mất ý nghĩa hành động. Lưu reason dimension trong metric pipeline và audit, nhưng **không cần xuất raw địa chỉ**.

### 7.7. Expected-ID và reason-consistency guard

~~~sql
CREATE TEMP VIEW dq_missing_evidence_guard AS
SELECT
    s.evaluation_id,
    s.snapshot_id,
    s.source_final,
    (SELECT count(*)
     FROM dq_missing_expected_ids AS x
     WHERE x.snapshot_id=s.snapshot_id)
        AS expected_ids,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id)
        AS findings_count,
    (SELECT count(*)
     FROM dq_missing_expected_ids AS x
     WHERE x.snapshot_id=s.snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_missing_findings AS f
           WHERE f.evaluation_id=s.evaluation_id
             AND f.snapshot_id=s.snapshot_id
             AND f.order_id=x.order_id
       )) AS missing_findings,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_missing_expected_ids AS x
           WHERE x.snapshot_id=s.snapshot_id
             AND x.order_id=f.order_id
       )) AS unexpected_findings,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id
       AND (
           f.snapshot_id<>s.snapshot_id
           OR f.rule_version<>s.rule_version
           OR f.evaluated_at<>s.evaluated_at
           OR (f.fulfillment='STORE_PICKUP'
               AND f.outcome<>'NOT_APPLICABLE')
           OR (f.fulfillment='HOME_DELIVERY'
               AND f.outcome='NOT_APPLICABLE')
           OR (f.outcome='PASS'
               AND f.reason_code<>'VALUE_VERIFIED')
           OR (f.outcome='FAIL_MISSING'
               AND f.reason_code NOT IN (
                   'KEY_ABSENT',
                   'EXPLICIT_JSON_NULL',
                   'BLANK_AFTER_TRIM'
               ))
           OR (f.outcome='FAIL_INVALID'
               AND f.reason_code NOT IN (
                   'WRONG_JSON_TYPE',
                   'SIGNAL_FIELD_CONFLICT'
               ))
           OR (f.outcome='UNKNOWN'
               AND f.reason_code NOT IN (
                   'ENRICHMENT_PENDING',
                   'POLICY_REDACTED',
                   'LOOKUP_UNAVAILABLE'
               ))
           OR (f.outcome='NOT_APPLICABLE'
               AND f.reason_code
                   <>'PICKUP_NO_ADDRESS_REQUIRED')
           -- Nguyên nhân phải khớp cả presence/token kind.
           OR (f.reason_code='KEY_ABSENT'
               AND (f.payload_key_present
                    OR f.raw_token_type<>'ABSENT'))
           OR (f.reason_code='EXPLICIT_JSON_NULL'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'NULL'))
           OR (f.reason_code='BLANK_AFTER_TRIM'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'STRING'))
           OR (f.reason_code='WRONG_JSON_TYPE'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type NOT IN (
                        'NUMBER','BOOLEAN','OTHER'
                    )))
           OR (f.outcome='PASS'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'STRING'))
           OR (f.outcome='UNKNOWN'
               AND f.payload_key_present)
       )) AS inconsistent_evidence
FROM dq_missing_snapshots AS s;
~~~

~~~sql
SELECT * FROM dq_missing_evidence_guard
ORDER BY evaluation_id;
~~~

Kỳ vọng mỗi run có **expected_ids=12, findings_count=12, missing=0, unexpected=0, inconsistent=0**. Query này kiểm **inventory và các quan hệ outcome/reason cơ bản**, chưa thay proof về raw payload hoặc chữ ký.

### 7.8. Gate phân biệt thiếu dữ liệu, chưa xác minh và lỗi rõ ràng

~~~sql
CREATE TEMP VIEW dq_missing_release_gate AS
SELECT
    s.evaluation_id,
    s.snapshot_id,
    m.required_orders,
    m.passed,m.confirmed_missing,m.invalid,
    m.unknowns,m.skipped,
    g.expected_ids,g.findings_count,
    g.missing_findings,g.unexpected_findings,
    g.inconsistent_evidence,
    CASE
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN g.expected_ids<>12
          OR g.findings_count<>g.expected_ids
          OR g.missing_findings>0
          OR g.unexpected_findings>0
            THEN 'BLOCKED_POPULATION'
        WHEN g.inconsistent_evidence>0
          OR m.required_orders<>10
          OR m.skipped<>2
          OR m.passed+m.confirmed_missing
              +m.invalid+m.unknowns<>m.required_orders
            THEN 'BLOCKED_EVIDENCE'
        WHEN m.confirmed_missing+m.invalid>0
         AND m.unknowns>0
            THEN 'BLOCKED_DQ_AND_UNVERIFIED'
        WHEN m.confirmed_missing+m.invalid>0
            THEN 'BLOCKED_DQ'
        WHEN m.unknowns>0
            THEN 'HOLD_UNVERIFIED'
        ELSE 'PASS_ADDRESS_RULE'
    END AS gate_status
FROM dq_missing_snapshots AS s
LEFT JOIN dq_missing_metrics AS m
  ON m.evaluation_id=s.evaluation_id
JOIN dq_missing_evidence_guard AS g
  ON g.evaluation_id=s.evaluation_id;
~~~

~~~sql
SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
ORDER BY evaluation_id;
~~~

Kỳ vọng cả **RUN-S1 và RUN-S2 = BLOCKED_DQ_AND_UNVERIFIED**. Hai snapshots FINAL của nguồn không đồng nghĩa **enrichment, privacy verification và reference dependency** đều đã giải quyết.

**Trong production, expected count 12 và required count 10 phải lấy từ manifest/policy được version hóa**, không hardcode trong view chung. Các hằng chỉ có ý nghĩa để minh họa fixture này.


## 8. Golden oracle và mutation tests: phát hiện mất reason

### 8.1. Expected outcome từ fixture, không lấy từ evaluator output

Một bộ regression yếu có thể chỉ kiểm **số bản ghi PASS/FAIL**. Nếu D004 và D005 bị đổi reason cho nhau, tổng confirmed missing vẫn 3 nhưng audit và remediation sai. Do đó oracle cần so **per-order outcome, reason, token kind, key presence**.

~~~sql
CREATE TEMP TABLE dq_missing_golden_s1 (
    order_id text PRIMARY KEY,
    expected_outcome text NOT NULL,
    expected_reason text NOT NULL,
    expected_key_present boolean NOT NULL,
    expected_token text NOT NULL
);

INSERT INTO dq_missing_golden_s1 VALUES
('D001','PASS','VALUE_VERIFIED',true,'STRING'),
('D002','PASS','VALUE_VERIFIED',true,'STRING'),
('D003','PASS','VALUE_VERIFIED',true,'STRING'),
('D004','FAIL_MISSING','KEY_ABSENT',false,'ABSENT'),
('D005','FAIL_MISSING','EXPLICIT_JSON_NULL',true,'NULL'),
('D006','FAIL_MISSING','BLANK_AFTER_TRIM',true,'STRING'),
('D007','UNKNOWN','ENRICHMENT_PENDING',false,'ABSENT'),
('D008','UNKNOWN','POLICY_REDACTED',false,'ABSENT'),
('D009','UNKNOWN','LOOKUP_UNAVAILABLE',false,'ABSENT'),
('D010','FAIL_INVALID','WRONG_JSON_TYPE',true,'NUMBER'),
('P011','NOT_APPLICABLE',
 'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT'),
('P012','NOT_APPLICABLE',
 'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT');
~~~

### 8.2. FULL OUTER JOIN oracle trên logical order ID

~~~sql
CREATE TEMP VIEW dq_missing_oracle_mismatches AS
SELECT
    coalesce(e.order_id,a.order_id) AS order_id,
    e.expected_outcome,
    a.outcome AS actual_outcome,
    e.expected_reason,
    a.reason_code AS actual_reason,
    e.expected_key_present,
    a.payload_key_present AS actual_key_present,
    e.expected_token,
    a.raw_token_type AS actual_token
FROM dq_missing_golden_s1 AS e
FULL JOIN (
    SELECT *
    FROM dq_missing_findings
    WHERE evaluation_id='RUN-S1'
) AS a
  ON a.order_id=e.order_id
WHERE e.expected_outcome IS DISTINCT FROM a.outcome
   OR e.expected_reason IS DISTINCT FROM a.reason_code
   OR e.expected_key_present
        IS DISTINCT FROM a.payload_key_present
   OR e.expected_token IS DISTINCT FROM a.raw_token_type;
~~~

~~~sql
SELECT *
FROM dq_missing_oracle_mismatches
ORDER BY order_id;
~~~

Kỳ vọng **0 rows**. FULL JOIN phát hiện **expected-only** và **actual-only** records, không chỉ sai giá trị trên rows có mặt. Oracle độc lập được viết literal từ fixture, không sao chép từ bảng evidence actual.

### 8.3. Oracle hai snapshot và lịch sử D004

~~~sql
SELECT
    f.evaluation_id,
    f.outcome,
    f.reason_code,
    f.evidence_ref
FROM dq_missing_findings AS f
WHERE f.order_id='D004'
ORDER BY f.evaluated_at;
~~~

Kỳ vọng RUN-S1 là **FAIL_MISSING/KEY_ABSENT**, RUN-S2 là **PASS/VALUE_VERIFIED**. Cả hai đều tồn tại, có evidence_ref theo snapshot; không có UPDATE nào lên RUN-S1 để giả vờ dữ liệu đã đầy đủ từ trước.

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_missing_golden_s1)=12
         AND (SELECT count(*)
              FROM dq_missing_oracle_mismatches)=0
         AND (SELECT count(*)
              FROM dq_missing_evidence_guard
              WHERE missing_findings=0
                AND unexpected_findings=0
                AND inconsistent_evidence=0
                AND expected_ids=12
                AND findings_count=12)=2
         AND (SELECT count(*)
              FROM dq_missing_release_gate
              WHERE gate_status=
                    'BLOCKED_DQ_AND_UNVERIFIED')=2
        THEN 'PASS_MISSING_REASON_FIXTURE'
        ELSE 'FAIL_MISSING_REASON_FIXTURE'
    END AS fixture_regression_result;
~~~

**PASS_MISSING_REASON_FIXTURE** nghĩa là các expected assertions của bài đúng, **không phải** source data product đã PASS required-address rule. Cả RUN-S1 và RUN-S2 vẫn có confirmed failures và UNKNOWN.

### 8.4. Mutation A — đổi explicit null thành absent

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET reason_code='KEY_ABSENT',
    payload_key_present=false,
    raw_token_type='ABSENT'
WHERE evaluation_id='RUN-S1'
  AND order_id='D005';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D005';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

**Oracle phải phát hiện D005** dù outcome vẫn FAIL_MISSING, tổng số FAIL_MISSING vẫn 3 và generic evidence guard **có thể vẫn trả 0**, vì ba trường đã bị đổi nhất quán cùng nhau. Bài học: **logic consistency guard không chứng minh bằng chứng bất biến**. Production cần trusted raw snapshot, checksum/signature/version và quyền ghi riêng, hoặc độc lập xác minh source token.

### 8.5. Mutation B — redacted bị ghi thành explicit null

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='FAIL_MISSING',
    reason_code='EXPLICIT_JSON_NULL',
    payload_key_present=true,
    raw_token_type='NULL'
WHERE evaluation_id='RUN-S1'
  AND order_id='D008';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D008';

SELECT evaluation_id,confirmed_missing,unknowns
FROM dq_missing_metrics
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Oracle bắt được D008; histogram bị chuyển từ UNKNOWN/POLICY_REDACTED sang FAIL_MISSING/EXPLICIT_JSON_NULL. **Không thể suy dữ liệu nguồn thiếu thật chỉ từ việc consumer không được xem nó**.

### 8.6. Mutation C — mất một check evidence

~~~sql
BEGIN;

DELETE FROM dq_missing_findings
WHERE evaluation_id='RUN-S1'
  AND order_id='D009';

SELECT
    expected_ids,
    findings_count,
    missing_findings
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Kỳ vọng **expected=12, findings=11, missing=1 và gate=BLOCKED_POPULATION**. Không được biến một UNKNOWN bị mất thành “đã giải quyết xong” chỉ vì dashboard đếm unknown giảm.

### 8.7. Mutation D — pickup N/A bị gán thiếu

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='FAIL_MISSING',
    reason_code='KEY_ABSENT'
WHERE evaluation_id='RUN-S1'
  AND order_id='P011';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Kỳ vọng **inconsistent_evidence=1**, gate **BLOCKED_EVIDENCE**. Không nên tính P011 vào required-address denominator vì pickup không cần địa chỉ.

### 8.8. Mutation E — reason và raw token mâu thuẫn

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET reason_code='EXPLICIT_JSON_NULL'
WHERE evaluation_id='RUN-S1'
  AND order_id='D004';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Kỳ vọng **inconsistent_evidence=1** vì D004 có payload_key_present=false và raw_token_type=ABSENT nhưng reason đòi JSON null hiện diện. Đây là lỗi **mâu thuẫn nội tại**; nếu kẻ gian đổi đồng thời cả token và reason, cần oracle/trusted source như Mutation A.

### 8.9. Mutation F — tự cho PASS vì che UNKNOWN

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='PASS',
    reason_code='VALUE_VERIFIED',
    payload_key_present=true,
    raw_token_type='STRING'
WHERE evaluation_id='RUN-S1'
  AND order_id='D007';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D007';

ROLLBACK;
~~~

Oracle báo sai. **Không có địa chỉ thật hoặc secure verified attestation nào xuất hiện**, nên thay đổi status nội bộ không hợp lệ. Production phải kiểm evidence authorization/provenance, không chỉ enum/field values.

### 8.10. Định nghĩa fault tests tối thiểu cho Java

| Fault | Cách tạo | Expected |
|---|---|---|
| Missing vs explicit null | D004/D005 | Reason và payloadKeyPresent khác |
| Blank string | D006 | FAIL_MISSING BLANK_AFTER_TRIM |
| Wrong JSON type | D010 number | FAIL_INVALID WRONG_JSON_TYPE |
| Pending enrichment | D007 | UNKNOWN, retry theo state |
| Privacy redaction | D008 | UNKNOWN, không trả raw PII |
| Lookup service down | D009 | UNKNOWN, không tự FAIL_MISSING |
| Pickup N/A | P011/P012 | Loại khỏi required denominator |
| Source ID mất | Bỏ D006 | BLOCKED_POPULATION |
| Duplicate source ID | Giao lặp D001 | BLOCKED_POPULATION |
| Contradictory metadata | PENDING + address present | FAIL_INVALID SIGNAL_FIELD_CONFLICT |
| Source not final | SHIP-S1 sourceFinal=false | HOLD_SOURCE_NOT_FINAL |
| Correction | D004 xuất hiện ở SHIP-S2 | S1 reason vẫn KEY_ABSENT |
| Cả hai statuses bị giả | Sửa D005 reason+token nhất quán | Oracle/trusted snapshot bắt |
| All pickup | required=0 | N/A, rate undefined chứ không 100% |
| Checker không chạy | Expected slot thiếu | NOT_RUN/ERROR, không PASS |
| Retry cùng event qua snapshots | Same logical ID, version khác | Không hạch toán business effect trùng |

**Đừng chỉ assert rằng có lỗi được ném.** Kiểm **đúng reason, đúng affected ID, đúng denominator, đúng state transition và đúng severity/action** để tránh một bug khác làm test “PASS” ngẫu nhiên.


## 9. Vận hành theo từng nguyên nhân

### 9.1. Không đặt chính sách retry chung cho mọi reason

| Reason | Retry tự động? | Ai chịu trách nhiệm? | Nguy cơ nếu xử lý sai |
|---|---|---|---|
| KEY_ABSENT | Thường không; cần correction nguồn | Producer/source owner | Retry vô ích, che bug schema |
| EXPLICIT_JSON_NULL | Tùy source semantics | Producer/product owner | Tự điền placeholder |
| BLANK_AFTER_TRIM | Không nếu nguồn chưa sửa | Form/producer owner | Coi whitespace là address |
| WRONG_JSON_TYPE | Không cùng payload; cần schema fix | Producer/API owner | Cast số thành chuỗi rồi PASS giả |
| ENRICHMENT_PENDING | Có, theo job ID/cutoff | Enrichment service | Retry storm, sai watermark |
| POLICY_REDACTED | Không mở quyền bằng retry vô hạn | Privacy/policy owner | Lộ PII hoặc false missing |
| LOOKUP_UNAVAILABLE | Có, backoff/circuit breaker | Reference platform | Đánh đồng outage với dữ liệu thiếu |
| PICKUP_NO_ADDRESS_REQUIRED | Không | Rule owner | Tăng denominator giả |
| SIGNAL_FIELD_CONFLICT | Chặn và điều tra metadata | Integration owner | Tin một trong hai nguồn mâu thuẫn |

**Retry một lỗi deterministic** như wrong JSON type không cải thiện dữ liệu nếu producer chưa sửa. Reference timeout có thể khôi phục; nhưng recheck cần **evaluation attempt/run/version** để truy nguyên các lần đánh giá khác nhau.

### 9.2. State transition phải giữ lịch sử

~~~text
RUN-S1 at 12:30:
  D004 FAIL_MISSING / KEY_ABSENT
  D007 UNKNOWN / ENRICHMENT_PENDING
  D008 UNKNOWN / POLICY_REDACTED
  D009 UNKNOWN / LOOKUP_UNAVAILABLE

Source correction SHIP-S2 at 13:00:
  D004 PASS / VALUE_VERIFIED
  D007 UNKNOWN / ENRICHMENT_PENDING
  D008 UNKNOWN / POLICY_REDACTED
  D009 UNKNOWN / LOOKUP_UNAVAILABLE
~~~

Các UNKNOWN có đường giải quyết khác nhau:

- **D007:** enrichment hoàn tất với address, tạo source/enrichment snapshot và evaluation mới. Nếu quá deadline, một rule **TIMELINESS** có thể FAIL; lý do pending trong kết quả trước đó không bị xóa.
- **D008:** secure validator có quyền xem nguồn và phát attestation thích hợp hoặc tiếp tục UNKNOWN. Không cấp quyền cho mọi consumer hoặc suy raw null mask là thiếu.
- **D009:** reference service khôi phục, chạy lại lookup trên version/cutoff đủ tin cậy. Nếu reference thật sự không có record, một rule về reference completeness có thể ghi confirmed missing; outage không mang nghĩa đó.

Correction event nên có **business_effective_at, recorded_at, source_snapshot, reason_before/after, actor, correction_reason, supersedes_evaluation**. Không cập nhật outcome cũ sang PASS theo dữ liệu mới.

### 9.3. Cutoff và execution ERROR khác UNKNOWN của dữ liệu

~~~text
source_expected_manifest / source_final
capture_cutoff / enrichment_deadline / allowed_lateness
reference_snapshot_id / reference_final
validator_run_id / run_completed / checker_version
required_rule_inventory / completed_check_slots
per-field outcome / reason / evidence reference
release_policy_version / decision_time
~~~

Nếu chưa tới cutoff, D007 có thể giữ **UNKNOWN_PENDING**. Nếu quá cutoff, một timeliness rule có thể FAIL hoặc release vẫn HOLD theo policy. **Không đổi reason ENRICHMENT_PENDING lịch sử thành KEY_ABSENT** vì hết hạn: deadline breach và source field omission là hai nguyên nhân khác nhau.

Khi Java validator crash, phải ghi **ERROR/NOT_RUN ở execution level** và xử lý retry/incident. Không tạo giả một Finding PASS hoặc UNKNOWN không có evidence cho check chưa chạy.

### 9.4. Quarantine không giảm eligible denominator

D010 WRONG_JSON_TYPE có thể vào quarantine, nhưng vẫn thuộc **10 HOME_DELIVERY** bắt buộc; invalid count 1/10 phải giữ. Không tính completeness chỉ trên các rows đã qua bước filter lỗi.

Quarantine schema tham khảo:

~~~text
quarantine_id / event_id / source_snapshot_id
rule_id / rule_version / outcome / reason_code
raw_token_type / field_path / raw_evidence_ref
ingested_at / evaluated_at / cutoff_at
retryable / owner / remediation_due_at / status
replay_count / correction_event_id / resolved_evaluation_id
tenant / access_classification / retention_policy
~~~

Quarantine lưu evidence pointer đã được mã hóa/phân quyền theo chính sách, **không sao chép raw address vào dashboard**. Reason và source token kind có thể đủ cho nhiều tình huống điều tra.

### 9.5. Retry, dedup và concurrent corrections

Khi một correction D004 được gửi lặp:
- Dedupe theo **event_id + correction/version identity**, không chỉ address string.
- Không nhân business effects; delivery attempts có thể được lưu riêng.
- Không để retry SHIP-S1 ghi đè correction SHIP-S2.
- Dựa vào source version/logical sequence/business time theo contract; đừng dùng “last arrival wins” không kiểm chứng.
- Ghi reason changes ở mỗi evaluation, giữ cả original evidence pointer.
- Khi pending resolution cạnh tranh với privacy redaction, phải kiểm access policy và snapshot version trước khi xác nhận PASS.

### 9.6. Một release decision không sửa findings

Data product chỉ được publish khi required rules, manifest và dependencies đạt policy. Ngoại lệ (nếu được phép) phải có owner, scope, rule, source snapshot, affected IDs, approvals và expiry, **không đổi UNKNOWN thành PASS**. Với SHIP-S2, việc D004 được sửa không giải quyết D005/D006/D010 và các UNKNOWN D007–D009; release gate vẫn BLOCKED_DQ_AND_UNVERIFIED.


## 10. Monitoring: đo dữ liệu và khả năng xác minh riêng nhau

### 10.1. Bốn trục health

Một hệ thống có nhiều UNKNOWN do reference outage **không đồng nghĩa tất cả nguồn đều thiếu**. Nhưng sản phẩm cũng **chưa có đủ bằng chứng để phát hành full coverage**. Cần giám sát riêng:

- **Data-quality findings:** confirmed missing, invalid, valid, N/A theo rule và eligible grain.
- **Verification health:** pending, redacted without attestation, lookup outage, checker ERROR/NOT_RUN.
- **Pipeline timeliness:** pending age, reference finalization, checkpoint/cutoff.
- **Governance:** exception approval, release hold, destination acknowledgments.

Chỉ hiển thị missing_count=3 và bỏ unknown_count=3 sẽ khiến consumer nghĩ kiểm tra đã đầy đủ. Ngược lại, coi unknown=missing sẽ đổ lỗi nhầm cho producer.

### 10.2. Metric contract với tử số và mẫu số

| Metric | Numerator/denominator | SHIP-S1 | SHIP-S2 |
|---|---|---:|---:|
| **SOURCE_ID_COVERAGE** | IDs quan sát được / manifest IDs | 12/12 | 12/12 |
| **ADDRESS_RULE_ELIGIBLE** | HOME_DELIVERY orders | 10 | 10 |
| **STRICT_ADDRESS_PASS** | PASS / required | 3/10 | 4/10 |
| **CONFIRMED_MISSING_RATE** | FAIL_MISSING / required | 3/10 | 2/10 |
| **INVALID_VALUE_RATE** | FAIL_INVALID / required | 1/10 | 1/10 |
| **UNVERIFIABLE_RATE** | UNKNOWN / required | 3/10 | 3/10 |
| **DECISIVE_COVERAGE** | (PASS+missing+invalid) / required | 7/10 | 7/10 |
| **VERIFIED_ONLY_PASS** | PASS / (PASS+missing+invalid) | 3/7 | 4/7 |
| **NOT_APPLICABLE_COUNT** | STORE_PICKUP orders | 2 | 2 |
| **REASON_KEY_ABSENT** | Count per reason | 1 | 0 |
| **REASON_EXPLICIT_NULL** | Count per reason | 1 | 1 |
| **REASON_BLANK** | Count per reason | 1 | 1 |
| **REASON_POLICY_REDACTED** | Count per reason | 1 | 1 |

**Verified-only pass rate 3/7 ≈ 42,86% không thay strict PASS 3/10=30%.** Mẫu số nhỏ hơn chỉ vì 3 UNKNOWN chưa phân định, không có nhiều địa chỉ được xác minh hơn.

### 10.3. N/A làm tỷ lệ trông đẹp giả nếu dùng sai mẫu số

Nếu tuần sau 90% đơn là pickup, tỷ lệ missing trên **tất cả orders** có thể giảm mạnh dù độ đầy đủ địa chỉ HOME không đổi:
- Ngày A: 10 HOME + 2 PICKUP, 3 HOME missing → missing/all = 3/12 = 25%.
- Ngày B: 10 HOME + 90 PICKUP, 3 HOME missing → missing/all = 3/100 = 3%.
- Nhưng **required-address missing rate vẫn 3/10=30%** ở cả hai ngày.

Không đổi mẫu số từ **HOME required** sang **all orders** mà không đổi tên chỉ số và giải thích khác biệt.

### 10.4. Dashboard reason-coded, không hiển thị payload nhạy cảm

~~~text
DATA_PRODUCT shipping_order_quality
SOURCE SHIP-S1 FINAL
RULE DELIVERY_ADDRESS_NONBLANK_V1
EVALUATED_AT 2026-11-20T12:30Z

TOTAL_EXPECTED_IDS       12
TOTAL_OBSERVED_IDS       12
ADDRESS_RULE_REQUIRED    10

PASS                     3
FAIL_MISSING             3
  KEY_ABSENT             1
  EXPLICIT_JSON_NULL     1
  BLANK_AFTER_TRIM       1
FAIL_INVALID             1
  WRONG_JSON_TYPE        1
UNKNOWN                  3
  ENRICHMENT_PENDING     1
  POLICY_REDACTED        1
  LOOKUP_UNAVAILABLE     1
NOT_APPLICABLE           2

RELEASE_GATE             BLOCKED_DQ_AND_UNVERIFIED
~~~

Cho phép truy **evidence pointer** khi user có quyền. Không đưa raw address, email, số điện thoại hoặc secrets vào telemetry phổ thông. Dùng pseudonymous IDs, reason aggregates và access logs có retention phù hợp.

### 10.5. Alert có ích

- KEY_ABSENT tăng sau producer deploy hoặc schema change.
- EXPLICIT_JSON_NULL tăng sau serialization change.
- BLANK_AFTER_TRIM tăng sau UI/form update.
- WRONG_JSON_TYPE tăng sau API migration.
- Pending enrichment kéo dài hơn SLA, retry backlog tăng.
- LOOKUP_UNAVAILABLE tăng cùng reference error rate.
- POLICY_REDACTED UNKNOWN kéo dài vì không có secure attestation.
- Expected source/check IDs bị thiếu sau cutoff.
- NOT_APPLICABLE tăng do mapping fulfillment sai.
- Outcome/reason/token mismatch hoặc evidence digest mismatch.
- Correction snapshot cũ ghi đè snapshot mới; replay tạo duplicate business effects.

Không tạo alert yêu cầu người vận hành gửi địa chỉ khách hàng qua chat/email. Dùng **ticket và evidence_ref có phân quyền**.

### 10.6. Sáu chiều DATA_QUALITY trong shipping_order_quality

| Dimension | Câu hỏi chất lượng cần trả lời |
|---|---|
| **Completeness** | Có đủ expected orders? HOME có address required chưa? |
| **Validity** | Address là string nonblank? Fulfillment enum hợp lệ? |
| **Accuracy** | Address có thật/được xác nhận bởi nguồn đáng tin? |
| **Consistency** | Address, customer profile, fulfillment và warehouse mapping có mâu thuẫn? |
| **Uniqueness** | Một logical order có bị xử lý/hạch toán nhiều lần khi retry? |
| **Timeliness** | Enrichment đúng hạn? Source/reference đã FINAL tại cutoff? |

Chương trình mẫu chỉ kiểm **required-field với reason preservation**. PASS ở rule này **không đồng nghĩa** dữ liệu có thể giao được, accuracy đã được chứng minh hoặc mọi dimensions đã đạt.

### 10.7. Bảo vệ dữ liệu và evidence lineage

Áp dụng least privilege cho raw payload, masking ở UI, encryption at rest/in transit, retention, access audit và secure deletion/redaction theo chính sách áp dụng. **Evidence_ref chỉ là một con trỏ**, không tự chứng minh dữ liệu có thật hoặc bất biến. Khi cần bằng chứng mạnh hơn, lưu object version/digest, trusted timestamp, evaluator build và signed attestation trong store độc lập với người sửa nguồn.

Một security incident cũng có thể khiến checker trả UNKNOWN_PRIVACY_REDACTED nhiều hơn; không được giảm cảnh báo bằng cách cấp quyền truy cập rộng vô điều kiện.


## 11. Thiết kế Java/SQL cho pipeline thật

### 11.1. Tách ingestion, normalization, evaluation, persistence và decision

~~~mermaid
flowchart LR
    A["Raw bytes + source envelope"] --> B["Parse: presence/token kind"]
    B --> C["Classify + source signal"]
    C --> D["Rule evaluator + typed result"]
    D --> E["Append evidence per run"]
    E --> F["Metrics + reason monitoring"]
    E --> G["Release gate/decision"]
    G --> H["Publish approved snapshot"]
    D --> I["Quarantine / retry by reason"]
    I --> J["New source/evaluation version"]
    J --> B
~~~

**Không hợp nhất các tầng quá sớm.** Nếu parser xóa key null/blank trước khi lưu evidence, evaluator downstream không thể khôi phục nguyên nhân từ một cột SQL NULL. Nếu bảng kết quả chỉ có boolean isValid, operator không biết nên báo producer, retry enrichment, xin secure verification hay loại N/A.

### 11.2. Contract lưu trữ đánh giá

~~~text
tenant_id / product_id / event_id / source_snapshot_id
source_event_version / raw_object_version / source_offset
evaluation_run_id / attempt_no / evaluation_as_of
rule_id / rule_version / applicability_version
field_path / payload_field_present / raw_token_kind
source_capture_state / source_capture_state_version
outcome / reason_code / reason_code_version
reference_snapshot_id / reference_final / watermark
evidence_ref / evidence_digest / checker_build
execution_status / evaluated_at / source_final
remediation_owner / retryable / deadline / incident_id
supersedes_evaluation_id / correction_event_id
retention_class / access_scope
~~~

Khóa idempotency cho kết quả đánh giá có thể là **(tenant,event_id,source_snapshot_id,rule_id,rule_version,evaluation_run_id)**. Retry cùng run không nên sinh hai terminal outcomes; correction snapshot mới phải tạo run mới, không ghi đè run lịch sử.

### 11.3. Domain reason registry có version

| Reason | Outcome mặc định | Retry? | Điều kiện đặc thù |
|---|---|---|---|
| KEY_ABSENT | FAIL_MISSING | Không cùng snapshot | Source required field |
| EXPLICIT_JSON_NULL | FAIL_MISSING | Sau source correction | Null semantics |
| BLANK_AFTER_TRIM | FAIL_MISSING | Sau producer fix | Normalization policy |
| WRONG_JSON_TYPE | FAIL_INVALID | Sau schema fix | Field type |
| ENRICHMENT_PENDING | UNKNOWN | Có giới hạn | Job/cutoff |
| POLICY_REDACTED | UNKNOWN | Secure validation | Access policy |
| LOOKUP_UNAVAILABLE | UNKNOWN | Backoff/circuit breaker | Reference readiness |
| PICKUP_NO_ADDRESS_REQUIRED | N/A | Không | Fulfillment applicability |

Không thay nghĩa của một reason code khi nâng cấp rule. Nếu đổi blank từ FAIL_MISSING sang FAIL_INVALID, phải tạo **rule/version mới** và có migration mapping để so trend.

### 11.4. API consumer cần typed quality contract

Một output không có raw địa chỉ vẫn có thể mang đủ evidence metadata:

~~~json
{
  "eventId": "D008",
  "sourceSnapshotId": "SHIP-S1",
  "ruleId": "DELIVERY_ADDRESS_NONBLANK",
  "ruleVersion": "V1",
  "outcome": "UNKNOWN",
  "reasonCode": "POLICY_REDACTED",
  "payloadKeyPresentToEvaluator": false,
  "rawTokenKind": "ABSENT",
  "evidenceRef": "evidence://restricted/D008"
}
~~~

**payloadKeyPresentToEvaluator=false** không có nghĩa hệ thống nguồn thiếu địa chỉ; đây là payload checker nhận sau masking. Nếu có secure attestation đáng tin, tạo evaluation mới với reason thích hợp (ví dụ VERIFIED_BY_TRUSTED_ATTESTATION) theo policy, không tự suy redacted thành PASS.

### 11.5. Tách các rule theo dimension

D010 có key, token NUMBER, nên **presence có** nhưng **string validity không đạt**. Một data product có thể cần rule riêng:

- **FIELD_PRESENT:** kiểm key/value theo contract.
- **FIELD_TYPE_VALID:** kiểm type.
- **FIELD_NONBLANK:** kiểm nội dung chuỗi.
- **ADDRESS_ACCURACY:** kiểm trusted external reference.

Fixture dùng một **composite required-address rule** với nhiều outcomes; khi mở rộng, giữ rule IDs, applicability và denominator riêng. Đừng gọi status PASS của required-field là proof địa chỉ có thật.

### 11.6. Tối ưu hiệu năng nhưng không mất reason

- Dùng bounded parser, batching, partitioned workers và schema registry.
- Không giữ toàn bộ raw address trong in-memory metrics; giữ **reason, pseudonymous event ID và evidence pointer**.
- Counters outcome/reason cộng được sau global event dedup, không cộng local distinct counts khi có ID overlap.
- Một source partition chưa FINAL phải giữ PENDING/UNKNOWN nếu còn records chưa đến.
- State TTL đủ cho replay/correction, tránh double business effects sau expiry.
- Dùng outbox/inbox hoặc transaction boundaries để evidence/audit/publication nhất quán.
- Không log địa chỉ trong exception, retry trace hoặc broad dashboard.

### 11.7. Rollout thay đổi rule và taxonomy

1. Định nghĩa rule/normalization/reason taxonomy version mới.
2. Có fixtures cho absent/null/blank/N/A/pending/redacted/lookup/wrong type.
3. Dual-run old/new evaluator trên cùng immutable source snapshot.
4. So per-event outcomes/reasons, eligible denominator và affected IDs.
5. Kiểm API consumer compatibility, security/access controls và monitoring.
6. Thực hiện canary, đo CPU/latency, checkpoint/backpressure, chuẩn bị rollback.
7. Tạo evaluation run mới; giữ immutable old results.
8. Qua approval mới cập nhật release policy/dashboard labels.
9. Theo dõi correction rates, unresolved age và unexpected reason spikes.

Nếu tầng đầu đã xóa ranh giới omitted-vs-null và raw archive không còn, không thể khôi phục chắc chắn nguyên nhân từ SQL NULL. Nên ghi **HISTORICAL_REASON_UNKNOWN** với giới hạn bằng chứng thay vì tự sáng tác reason cho lịch sử.


## 12. Bài tập thực hành

### Bài 1 — Absent và explicit null

Hai JSON payload cùng không cung cấp địa chỉ dùng được: D004 không có key deliveryAddress, D005 có key với JSON null. Vì sao không thể dùng một phép Map.get duy nhất để giữ lý do?

### Bài 2 — Blank khác JSON null

D006 có chuỗi ba dấu cách. Xác định payload_key_present, raw_token_type, outcome và reason code theo rule v1.

### Bài 3 — Wrong type không phải confirmed missing

D010 chứa deliveryAddress dạng number 1234. Có thể đếm D010 vào confirmed missing 3/10 không? Outcome đúng và hành động sửa là gì?

### Bài 4 — Không áp dụng theo nghiệp vụ

P011 là STORE_PICKUP và không có địa chỉ. Tại sao không gọi FAIL_MISSING? P011 có được tính trong denominator rule địa chỉ không?

### Bài 5 — Pending enrichment

D007 chưa được enrichment hoàn tất và chưa quá deadline. Outcome cần là gì, và cần giữ metadata nào để retry đúng?

### Bài 6 — Redaction và quyền xem raw

D008 trả payload không có address vì evaluator thiếu quyền. Có thể kết luận source address bị thiếu không? Làm sao xác minh an toàn?

### Bài 7 — Reference outage

D009 lookup lỗi do reference service timeout. Nếu Java catch Exception rồi return null, điều gì xảy ra với reason và phân bổ trách nhiệm?

### Bài 8 — Tính số bản ghi và scope

Fixture có 12 orders, trong đó 10 HOME_DELIVERY và 2 STORE_PICKUP. Required-address denominator là bao nhiêu và vì sao?

### Bài 9 — Đếm outcomes SHIP-S1

Tính PASS, FAIL_MISSING, FAIL_INVALID, UNKNOWN và NOT_APPLICABLE của SHIP-S1.

### Bài 10 — Strict pass rate

Tính strict PASS trên required-address eligible population ở SHIP-S1. Có nên loại UNKNOWN khỏi mẫu số rồi vẫn gọi đó là strict pass?

### Bài 11 — Verified-only pass rate

Tính tỷ lệ PASS trên các findings đã phân định được PASS/FAIL ở SHIP-S1. Vì sao khác strict PASS?

### Bài 12 — Decisive evidence coverage

Tính coverage của các kết quả PASS/confirmed FAIL trên 10 HOME orders. Số UNKNOWN có được coi là đã có kết luận đủ tin cậy chưa?

### Bài 13 — Confirmed missing và invalid riêng biệt

D004,D005,D006 missing, D010 invalid. Tính confirmed missing rate, invalid rate và số confirmed failures.

### Bài 14 — N/A tác động lên tỷ lệ

Nếu có thêm 90 pickup orders không cần địa chỉ nhưng vẫn 10 HOME và 3 HOME missing, missing/all và missing/required khác thế nào?

### Bài 15 — Source manifest

Nếu D006 biến mất khỏi nguồn nhưng Java chỉ duyệt các rows có mặt, có thể phát hiện record missing bằng field validator không? Cần nguồn expected nào?

### Bài 16 — Duplicate order ID

Nếu D001 xuất hiện hai lần sau replay, count rows=13 nhưng distinct logical IDs vẫn 12. Gate nào phải chặn?

### Bài 17 — Map.copyOf và JSON null

Nếu Java raw parser đưa JSON null vào một Map rồi dùng Map.copyOf, điều gì có thể xảy ra? Cách làm an toàn hơn là gì?

### Bài 18 — Optional.empty

Optional.empty có phân biệt KEY_ABSENT với EXPLICIT_JSON_NULL không? Nó còn hữu ích ở tầng nào?

### Bài 19 — Literal “null”

Một lập trình viên gọi String.valueOf trên Java null trước khi kiểm required nonblank. Giá trị ra là gì và rủi ro DQ?

### Bài 20 — Sentinel “N/A” và “-”

Có được tự động chuyển mọi chuỗi “N/A”, “-”, “UNKNOWN” thành null cho tất cả fields không? Cần những ràng buộc gì?

### Bài 21 — Unicode whitespace

Sự khác nhau có thể có giữa trim, strip, NBSP và zero-width characters là gì? Cần kiểm soát policy normalization như thế nào?

### Bài 22 — Sealed interface trong Java 17

Giải thích vì sao ConfirmedMissing(MissingReason) và Unverifiable(UnknownReason) an toàn hơn một record chỉ chứa status và reason string tùy ý.

### Bài 23 — Contradictory metadata

CaptureState=ENRICHMENT_PENDING nhưng payload đã có key deliveryAddress với text. Có nên tự chọn PASS hoặc UNKNOWN? Kết quả kỳ vọng của chương trình là gì?

### Bài 24 — Checker exception

Một validator crash trước khi lưu finding của D010. Dashboard không có FAIL_INVALID ở D010. Có được báo PASS không? Phải lưu trạng thái nào?

### Bài 25 — Correction D004

SHIP-S2 bổ sung địa chỉ D004. Có được UPDATE outcome của RUN-S1 thành PASS không? Sau correction các counts SHIP-S2 là gì?

### Bài 26 — Reference outage phục hồi

D009 lookup service hoạt động lại với reference FINAL. Phải phát kết quả mới như thế nào để không sửa lịch sử UNKNOWN?

### Bài 27 — Pending vượt deadline

D007 pending quá SLA. Tại sao không tự đổi historical reason thành KEY_ABSENT? Nên thêm rule/incident nào?

### Bài 28 — Reason histogram

Nếu tất cả FAIL_MISSING bị ghi thành NULL_REASON, dashboard mất khả năng phân biệt những đường khắc phục nào?

### Bài 29 — Oracle reason theo ID

D005 bị đổi reason thành KEY_ABSENT, đồng thời đổi presence=false và tokenType=ABSENT. Outcome và tổng missing count không đổi. Kiểm nào phát hiện?

### Bài 30 — Oracle và consistency guard

Vì sao guard kiểm outcome/reason/presence có thể không phát hiện một người sửa cả ba trường đồng bộ, nhưng trusted raw snapshot/oracle có thể phát hiện?

### Bài 31 — N/A bị ghi là missing

Nếu P011 bị gán FAIL_MISSING, metric required có thể sai theo cách nào? Gate cần kiểm invariant nào?

### Bài 32 — All-pickup batch

Một batch chỉ có STORE_PICKUP, không có HOME_DELIVERY. Required-address rate phải là 0%, 100% hay N/A? Vì sao?

### Bài 33 — Source FINAL không đồng nghĩa mọi reference FINAL

SHIP-S1 FINAL nhưng D007 enrichment pending và D009 reference unavailable. Có thể công bố address rule PASS toàn batch không?

### Bài 34 — API PATCH

Trong một endpoint PATCH, absent và explicit null có thể mang nghĩa gì? Tại sao cần versioned endpoint contract thay vì suy đoán?

### Bài 35 — Privacy-preserving evidence

Một operator muốn log toàn bộ address để debug. Những trường tối thiểu nào có thể dùng thay raw address, và khi nào cần quyền đặc biệt?

### Bài 36 — Quarantine và denominator

D010 invalid type bị quarantine. Có được loại nó khỏi mẫu số rồi tính required-address pass rate trên 9 orders không?

### Bài 37 — Source event time và record time

Giải thích khác nhau giữa business_effective_at, evaluated_at và recorded_at khi một correction đến muộn.

### Bài 38 — Tích hợp SQL-Java

Những keys, versions, token metadata và metrics nào bắt buộc truyền từ Java Finding sang SQL store để có thể tái kiểm từng nguyên nhân?

### Bài 39 — Kết quả rule và chất lượng sáu chiều

Nếu D001 address nonblank được PASS, có thể khẳng định địa chỉ đúng, không trùng, nhất quán với customer profile và kịp thời không? Cần rule bổ sung gì?

### Bài 40 — Thiết kế một pipeline tổng quát

Thiết kế một pipeline Java 17 xử lý 10 triệu đơn/ngày, nhiều nguồn, các field conditional required, privacy masking, pending enrichment, reference outage, retries và corrections. Mô tả typed result, manifest, schema evolution, metrics, security, audit, release gate, SLA và rollback.


### Đáp án và hướng dẫn

1. **Map.get trả Java null cho cả key vắng và key có JSON null.** Phải kiểm **containsKey** trước, giữ payload token kind và source version, rồi chọn KEY_ABSENT hoặc EXPLICIT_JSON_NULL.
2. **payload_key_present=true, raw_token_type=STRING, FAIL_MISSING, BLANK_AFTER_TRIM**. Rule v1 yêu cầu nonblank sau strip, nhưng không được xóa chuỗi gốc trước khi lưu evidence.
3. **Không**. D010 là **FAIL_INVALID / WRONG_JSON_TYPE**, cần schema/producer correction; confirmed missing là D004/D005/D006, vẫn 3/10.
4. Fulfillment STORE_PICKUP làm rule **NOT_APPLICABLE**; P011 không thuộc required-address denominator10 nhưng vẫn thuộc manifest/source denominator12 và các rule khác.
5. **UNKNOWN / ENRICHMENT_PENDING**. Lưu job_id, source/evaluation snapshot, watermark, deadline, retry attempts, evidence_ref và nguồn xác thực.
6. **Không**, vì checker chỉ thấy dữ liệu bị redacted, không có chứng cứ raw source missing. Cần secure validator/attestation theo quyền, không phát tán PII; giữ **UNKNOWN / POLICY_REDACTED** đến khi đủ proof.
7. Exception bị biến thành null và có thể ghi **FAIL_MISSING** sai. Cần **UNKNOWN / LOOKUP_UNAVAILABLE** (với timeout đã phân loại), retry/backoff, reference owner; bug chưa phân loại thì execution ERROR.
8. **10 HOME_DELIVERY**. Rule address chỉ áp dụng cho HOME; hai PICKUP N/A không nằm trong eligible denominator của rule này.
9. SHIP-S1: **3 PASS, 3 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 NOT_APPLICABLE**, tổng 12 source rows, required10.
10. **3/10=30%**. Không loại UNKNOWN rồi vẫn gọi strict PASS; 3/7 có tên và ngữ nghĩa khác.
11. **3/(3+3+1)=3/7≈42,86%**. Mẫu số chỉ gồm 7 findings đã có PASS/FAIL đủ chứng cứ, bỏ 3 UNKNOWN nên tỷ lệ cao hơn strict.
12. **(3+3+1)/10=7/10=70%**; UNKNOWN=3 là chưa phân định PASS/FAIL, không phải evidence đầy đủ.
13. Confirmed missing **3/10=30%**, invalid **1/10=10%**, confirmed failures **4/10=40%**. Hai nhóm có owners/actions khác nhau.
14. Với 10 HOME +90 PICKUP, missing/all **3/100=3%**; missing/required vẫn **3/10=30%**. Bảo toàn denominator theo conditional applicability.
15. **Field validator không phát hiện record không tồn tại.** Cần **expected logical event/order ID manifest** và anti-join/set equality (thêm source FINAL/cutoff) để phát hiện thiếu D006.
16. Count rows13 nhưng unique IDs12, phải chặn **BLOCKED_POPULATION/duplicate logical ID**. Retry không nhân số business effects, vẫn lưu attempts audit.
17. **Map.copyOf có thể ném NullPointerException vì value null không được hỗ trợ.** Giữ explicit-null token bằng immutable field model/JSON AST hoặc unmodifiable LinkedHashMap có null trong fixture.
18. **Không.** Optional.empty chỉ biểu diễn thiếu value ở một tầng, không cho biết nguyên nhân; dùng khi caller đã xử lý/không cần reason, không dùng thay raw evidence.
19. **Chuỗi literal “null”**, có bốn ký tự và nonblank. Có thể PASS giả. Không String.valueOf trên null như normalization của required address.
20. **Không.** Sentinel phải theo **field/schema/source contract**; preserve raw token, normalized outcome/reason version và không đổi 0 hợp lệ thành missing tùy tiện.
21. Unicode whitespace/NBSP/zero-width có quy tắc nhận diện khác; trim/strip không bao phủ mọi trường hợp. Cần **normalization version và fixtures theo ngôn ngữ**, không dùng ASCII regex tùy tiện.
22. Typed hierarchy **ngăn gắn UnknownReason vào ConfirmedMissing** ở compile time; một string reason tự do dễ ghi sai/trôi taxonomy. Outcome và reason mapping có thể review/test.
23. **FAIL_INVALID / SIGNAL_FIELD_CONFLICT** trong fixture; metadata và field mâu thuẫn không thể tự tin PASS hoặc UNKNOWN. Phải điều tra serialization/event ordering.
24. **Không PASS**. Execution slot phải **ERROR/NOT_RUN** và product HOLD/BLOCK theo policy; thiếu result không phải zero violation.
25. **Không UPDATE RUN-S1**. SHIP-S2 có **4 PASS, 2 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 N/A**, giữ 12 IDs và D004 PASS theo snapshot mới.
26. Ghi reference snapshot/version FINAL, **new evaluation run** cho D009 theo evidence mới; RUN-S1 UNKNOWN/LOOKUP_UNAVAILABLE vẫn trong lịch sử.
27. Pending quá SLA là **timeliness/deadline breach**; không chứng minh source omitted ở thời điểm đánh giá. Phát timeliness rule FAIL/incident ở evaluation mới, giữ original pending.
28. Mất phân biệt **producer omitted/null/blank** với các remediation: sửa schema mapping, sửa form input, sửa null semantics; không biết owner cần hành động gì.
29. **Per-ID golden oracle/trusted source evidence** phát hiện D005 bị đổi dù total FAIL_MISSING không đổi.
30. Consistency guard chỉ kiểm sự phù hợp của **các trường đã lưu với nhau**, không tự xác minh chúng đúng nguồn. Independent oracle, immutable raw snapshot và signed artifacts giúp kiểm provenance; một oracle chỉ xuất phát từ actual cũng yếu.
31. N/A bị gán missing làm tổng outcomes không khớp required grain: HOME expected10 nhưng PASS+missing+invalid+unknown thành11, N/A còn1. Gate phải kiểm **fulfillment applicability và denominator conservation**.
32. **N/A/undefined**, không phải 0 hay 100%. Required=0 nên không có tỷ lệ địa chỉ giao hàng có ý nghĩa; vẫn kiểm rules khác cho pickup.
33. **Không.** Source FINAL chỉ có nghĩa nguồn này đã chốt; các dependencies vẫn UNKNOWN. Gate **BLOCKED_DQ_AND_UNVERIFIED** do cả confirmed failures và unknowns.
34. PATCH absent có thể là NO_CHANGE, explicit null có thể là CLEAR_VALUE nếu contract cho phép; ý nghĩa phụ thuộc endpoint và version, không được suy từ Java null chung.
35. Dùng **pseudonymous event ID, outcome, reason, raw token type, presence bit, snapshot/rule version, trace ID, evidence_ref**. Raw address chỉ qua authenticated, authorized, audited secure evidence path theo nguyên tắc tối thiểu.
36. **Không.** D010 vẫn thuộc 10 HOME eligible, nên invalid count1/10. Quarantine là action xử lý, không làm thay source population.
37. **business_effective_at**: khi correction có hiệu lực nghiệp vụ; **evaluated_at**: khi rule được thực thi; **recorded_at**: khi hệ thống ghi nhận event/evidence. Chúng có thể khác nhau khi replay/backfill hoặc correction muộn.
38. Cần **event ID, tenant/source snapshot, evaluation ID, rule/version, applicability, outcome, reason/version, payload key presence, token kind, capture state, evaluated_at, evidence ref/digest, source/reference final**, expected population và execution status.
39. **Không.** Nonblank chỉ chứng minh một rule. Cần accuracy với địa chỉ thực, validity sâu, consistency với customer profile, uniqueness của logical orders, timeliness của enrichment và completeness manifest.
40. Thiết kế parser giữ raw tokens và presence, typed sealed outcome+reason taxonomy, expected manifests, conditional eligibility, source/reference versions, dedup/replay, secure evidence storage, bounded retry, quarantine, monitoring numerator/denominator và unknown age; CI golden/mutation/chaos; authorization và PII controls; publish theo **source_final+full evidence+rule gate**; correction versioned và rollback/idempotent backfill. Không dùng một null chung từ ingest tới consumer.

## 13. Checklist trước khi triển khai

- [ ] Xác định **data product, mục đích, consumer và mức rủi ro**.
- [ ] Có **source schema/version** và contract ý nghĩa field.
- [ ] Có **manifest logical event IDs** độc lập với observed rows.
- [ ] Có **inventory partitions/windows** và source cutoff/FINAL.
- [ ] Tách **thiếu record** khỏi **thiếu giá trị trong record**.
- [ ] Không dùng Map.get đơn độc để phân biệt absent và explicit JSON null.
- [ ] Parser giữ **payload_key_present, raw_token_type và source capture state**.
- [ ] Không biến EXPLICIT_NULL thành KEY_ABSENT trong quá trình serialize.
- [ ] Không gán N/A chỉ vì raw null; dựa vào applicability rule.
- [ ] Có outcome rõ **PASS/FAIL_MISSING/FAIL_INVALID/UNKNOWN/N/A**.
- [ ] Có execution status **ERROR/NOT_RUN** ngoài outcome cấp record.
- [ ] Reason code được version hóa và tương thích với outcome.
- [ ] Ghi riêng KEY_ABSENT, EXPLICIT_JSON_NULL và BLANK_AFTER_TRIM.
- [ ] Ghi WRONG_JSON_TYPE là invalid, không phải confirmed missing.
- [ ] Giữ pending enrichment và lookup timeout ở UNKNOWN khi chưa đủ proof.
- [ ] Không suy redacted privacy đồng nghĩa raw source missing.
- [ ] Kiểm **state metadata mâu thuẫn payload**, không chọn bừa phía tin.
- [ ] Không ép null thành sentinel string để đánh lừa nonblank rule.
- [ ] Xác định Unicode/string normalization theo version và locale.
- [ ] Không dùng regex kiểu địa chỉ quá đơn giản để suy accuracy.
- [ ] Không đổi source evidence khi tạo display placeholders.
- [ ] Có **sealed/typed result model** hoặc equivalent validation ở boundary.
- [ ] Mọi Finding có event ID, source snapshot, rule version, as-of, evidence reference.
- [ ] Không ghi địa chỉ/PII rõ chữ vào logs, metrics hoặc ticket không kiểm soát.
- [ ] Raw evidence có encryption, IAM, retention và access audit phù hợp.
- [ ] N/A bị loại khỏi **đúng denominator field rule**, không khỏi rules khác.
- [ ] Metric strict PASS dùng **PASS/required**, giữ UNKNOWN trong denominator.
- [ ] Báo riêng confirmed missing, invalid, unknown và verified-only PASS.
- [ ] Khi required=0, rate N/A/undefined, không tự biến thành 100%.
- [ ] Count per reason, không chỉ count một Outcome chung.
- [ ] Có golden expected **per event ID và reason**, không lấy từ actual output.
- [ ] Mutation tests absent↔null, blank, wrong type, privacy, pending, timeout.
- [ ] Có tests source ID missing, duplicate/replay và expected inventory.
- [ ] Có tests state conflict, not-final, checker ERROR/NOT_RUN.
- [ ] Có tests NULL/0/N/A sentinel và PATCH semantics nếu API hỗ trợ.
- [ ] Có tests cho rule/appplicability version change.
- [ ] Quarantine giữ event ID/reason và không thu nhỏ mẫu số.
- [ ] Retry/backoff/circuit breaker được áp **theo reason**, không retry vô hạn.
- [ ] Correction sinh **new source snapshot, new evaluation**, không UPDATE quá khứ.
- [ ] Lưu before/after reason, correction event, recorded/effective time và actor.
- [ ] Không dùng last-arrival-wins khi event ordering không đáng tin.
- [ ] Có policy về UNKNOWN aging, enrichment deadline và reference maturity.
- [ ] Có rule inventory để phân biệt 0 failures với checker chưa chạy.
- [ ] Release gate kiểm source FINAL, manifest, lineage, failures và unknowns.
- [ ] Waiver nếu có nằm ở decision layer, không sửa outcome thành PASS.
- [ ] Giám sát all six DATA_QUALITY dimensions ngoài required-address rule.
- [ ] Có owner cho từng nhóm reason và incident/remediation SLA.
- [ ] Có policy retention, privacy redaction và secure attestation.
- [ ] Có alert khi reason distribution thay đổi bất thường sau deploy.
- [ ] Có replay/idempotency safeguards và rollback plan.
- [ ] Không báo hoàn tất chỉ vì số missing giảm nếu số UNKNOWN tăng.

**Kết luận:** **Xử lý giá trị thiếu mà không làm mất nguyên nhân** đòi hỏi giữ **source token, key presence, applicability, outcome, typed reason, snapshot/version và evidence** như những dữ kiện riêng biệt. Trong fixture, **D004 absent, D005 explicit null và D006 blank** đều cần sửa dữ liệu nhưng không có cùng nguyên nhân; **D007 pending, D008 redacted và D009 lookup unavailable** chưa thể kết luận là thiếu nguồn; **D010 wrong type** là invalid; còn **P011/P012 pickup** không cần địa chỉ. Java 17 có thể biểu diễn chúng bằng **sealed results, records và reason enums**; PostgreSQL lưu lại per-event evidence và kiểm mẫu số. Khi tạo SHIP-S2 để sửa D004, SHIP-S1 vẫn phải bảo toàn kết quả cũ. Nhờ cách làm này, hệ thống vừa **đánh giá đúng độ đầy đủ, hợp lệ và tính kịp thời**, vừa phân công remediation chính xác, chống báo cáo PASS giả và duy trì khả năng kiểm toán.
