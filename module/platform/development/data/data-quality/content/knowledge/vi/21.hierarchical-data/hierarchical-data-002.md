# Phân biệt thuộc tính vắng mặt, giá trị null và mảng rỗng

## Mục tiêu học tập

Trong chương **Dữ liệu phân cấp** của module **DATA_QUALITY**, một tài liệu JSON có thể **không chứa thuộc tính**, **chứa thuộc tính với giá trị null**, hoặc **chứa thuộc tính với mảng rỗng []**. Ba trạng thái này không tự đồng nghĩa. Ép tất cả thành danh sách rỗng có thể khiến một lệnh PATCH không đề cập tới danh sách bị hiểu nhầm là yêu cầu xóa danh sách; một nguồn chưa gửi dữ liệu bị báo thành “đã xác nhận không có phần tử”.

Bài học đặt sự khác biệt trong việc đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Người học thực hành **data profiling, quy tắc/chỉ số P/F/UNKNOWN, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, SQL/PostgreSQL và Java 17**.

Sau bài, người học có thể:

1. Phân biệt **missing property, explicit JSON null, empty array, non-empty array, wrong type** và **SQL NULL**.
2. Giải thích tại sao ý nghĩa phụ thuộc **hợp đồng, đường dẫn lồng nhau, loại thông điệp và thời điểm nguồn chốt**.
3. Thiết kế rule cho **full snapshot** và **partial PATCH** mà không tự biến missing/null thành [].
4. Kiểm tra mảng rỗng, mảng chứa null, phần tử sai kiểu và đường dẫn có parent null/missing.
5. Sử dụng **JSON Schema** đúng vai trò: required, nullable, type, minItems và item validation.
6. Viết truy vấn **PostgreSQL JSONB** kiểm presence, type, size, nested path, P/F/UNKNOWN và batch gate.
7. Viết **Java 17 + Jackson** kiểm get/has/isNull/isArray và áp PATCH không làm mất dữ liệu.
8. Đánh giá **12 thông điệp** thành **6 PASS, 4 FAIL, 2 UNKNOWN** với mẫu số rõ ràng.
9. Xây **quarantine, source finalization, replay idempotent, contract versioning và monitoring**.

> **Nguyên tắc:** Chỉ coi thuộc tính thiếu hoặc JSON null là mảng rỗng khi **data contract có quy tắc và bằng chứng nguồn** cho phép suy luận đó.

## 1. Năm trạng thái trong JSON phân cấp

### 1.1. Phân biệt từ cú pháp tới ý nghĩa

Giả sử một đơn hàng có trường **labels** là danh sách nhãn.

| Trạng thái | JSON | Thông tin quan sát được |
|---|---|---|
| **MISSING** | {"order_id":"O1"} | Không có key labels trong object |
| **EXPLICIT_NULL** | {"labels":null} | Có key labels, giá trị là JSON null |
| **EMPTY_ARRAY** | {"labels":[]} | Key hiện diện, array có 0 phần tử |
| **NONEMPTY_ARRAY** | {"labels":["vip"]} | Key hiện diện, array có phần tử |
| **WRONG_TYPE** | {"labels":"vip"} | Key hiện diện, sai kiểu array |

**Missing** chỉ cho biết tài liệu **không nói gì** về trường tại thời điểm quan sát. **JSON null** là một giá trị được gửi rõ ràng, nhưng nó có thể có nghĩa **chưa biết, không áp dụng, xóa có chủ ý** hoặc bị cấm — tất cả phụ thuộc contract. **[]** thường diễn đạt danh sách rỗng đã được gửi, nhưng chỉ đủ tin cậy khi nguồn đã xác minh.

Không có quy tắc nghiệp vụ chung rằng null đồng nghĩa với []. Nếu producer thay [] bằng null sau khi đổi serializer, đây có thể là **schema drift** chứ không phải dữ liệu sạch.

### 1.2. Mảng chứa null không phải mảng rỗng

~~~json
{"labels":[]}
{"labels":[null]}
{"labels":["vip",null]}
{"labels":["vip"]}
~~~

- **[]:** 0 phần tử.
- **[null]:** 1 phần tử, giá trị đó là JSON null.
- **["vip",null]:** 2 phần tử, một phần tử có thể không hợp lệ.
- **["vip"]:** 1 phần tử string.

Mảng không rỗng chưa chắc đạt rule: cần kiểm **item type, miền giá trị, uniqueness, thứ tự, quan hệ tham chiếu** nếu nghiệp vụ yêu cầu.

### 1.3. Empty object và string trông giống JSON không phải array

~~~json
{"labels":{}}
{"labels":"[]"}
{"labels":"null"}
{"labels":[]}
{"labels":null}
~~~

Object **{}** là tập thuộc tính rỗng, không phải array. Chuỗi **"[]"** và **"null"** chỉ là string; không thể lấy hình thức chữ viết thay cho JSON type. Một parser JSON đáng tin phân biệt đúng những tình huống đó.

### 1.4. Lỗi parse toàn tài liệu là một loại khác

~~~text
{"labels":[
~~~

Đây là JSON bị hỏng; không thể kết luận labels missing/null/empty vì parse chưa thành công. Phải ghi **FAIL_INVALID_JSON** tại envelope/parse gate, giữ payload gốc để xử lý; nếu mất ranh giới record của file, có thể phải dừng file/batch.

### 1.5. JSON null khác SQL NULL

- **JSON null** là một giá trị hợp lệ bên trong tài liệu JSON.
- **SQL NULL** là giá trị rỗng ở mô hình SQL, ví dụ khi phép truy cập vào đường dẫn JSON không có kết quả.
- **Cột JSONB SQL NULL** có nghĩa toàn bộ ô trong bảng không có tài liệu, khác với document **{"labels":null}**.
- Phép trích xuất text trong SQL có thể trả SQL NULL cho **cả thiếu key và JSON null**, nên không được dùng riêng phép trích xuất đó để kết luận trạng thái.

Phần PostgreSQL phía dưới sẽ thực hành **kiểm key tồn tại trước, rồi kiểm kiểu dữ liệu**.

## 2. SNAPSHOT và PATCH có ngữ nghĩa khác nhau

### 2.1. Data contract minh họa cho labels

Trong bài, có hai loại thông điệp:

- **SNAPSHOT:** trạng thái đầy đủ của đơn hàng; labels **bắt buộc là array**, có thể có 0 phần tử.
- **PATCH:** chỉ gửi thuộc tính muốn thay đổi; labels missing nghĩa **giữ nguyên giá trị cũ**.

| Trạng thái labels | SNAPSHOT | PATCH |
|---|---|---|
| MISSING | **UNKNOWN_WAITING_LABELS** nếu nguồn chưa FINAL; **FAIL_MISSING_LABELS** sau FINAL | **PASS_NO_CHANGE_LABELS** |
| JSON null | **FAIL_NULL_LABELS** | **UNKNOWN_NULL_PATCH_INTENT** do chưa có hành động nghiệp vụ được duyệt |
| [] | **PASS_SNAPSHOT_EMPTY_LABELS** | **PASS_CLEAR_LABELS** |
| ["vip"] | **PASS_SNAPSHOT_NONEMPTY_LABELS** nếu items hợp lệ | **PASS_REPLACE_LABELS** |
| string/number/object | **FAIL_TYPE_LABELS** | **FAIL_TYPE_LABELS** |

Đây là **hợp đồng riêng của ví dụ**, không phải quy ước bắt buộc của mọi API. Một số giao thức PATCH xác định null có nghĩa xóa property; nếu dùng giao thức đó, phải ghi rule **có version**, không sao chép UNKNOWN_NULL_PATCH_INTENT máy móc.

### 2.2. Vì sao SNAPSHOT thiếu labels có thể là UNKNOWN?

Một snapshot tổng hợp từ nhiều nguồn có thể được gửi **tạm thời** trước khi đủ partition/lookup. Nếu manifest cho biết source chưa FINAL, labels missing không chứng minh producer đã bỏ sót trường vĩnh viễn.

~~~text
SNAPSHOT + labels MISSING + source PROVISIONAL
  => UNKNOWN_WAITING_LABELS
SNAPSHOT + labels MISSING + source FINAL
  => FAIL_MISSING_LABELS
SNAPSHOT + labels JSON null
  => FAIL_NULL_LABELS
SNAPSHOT + labels []
  => PASS_EMPTY_LABELS
~~~

**Nguồn FINAL** phải được xác nhận từ metadata/watermark/manifest độc lập, không tự suy bằng việc đã nhận xong những dòng hiện có. Khi chưa có thông tin này, không tự chuyển UNKNOWN thành PASS.

### 2.3. Không xóa danh sách cũ vì PATCH thiếu labels

Trạng thái ban đầu:

~~~json
{"order_id":"O7","labels":["vip","fragile"]}
~~~

Các PATCH:

~~~text
{}                           => giữ ["vip","fragile"]
{"labels":[]}                => thay thành []
{"labels":["priority"]}      => thay thành ["priority"]
{"labels":null}              => HOLD/REVIEW, chưa tự đổi trong policy bài
~~~

Nếu dùng một helper quy tất cả missing/null thành empty list, hệ thống sẽ xóa ngoài ý muốn. Lệnh update phải **kiểm presence trước, rồi type, rồi business intent**.

### 2.4. Khi nào [] không hợp lệ?

Mỗi array path có thể có quy tắc **minItems** khác nhau:

- **labels:** minItems=0, [] hợp lệ vì có đơn không có nhãn.
- **items:** minItems=1 trong full snapshot của đơn đã xác nhận; [] là **FAIL_EMPTY_ITEMS**.
- **customer.addresses:** có thể cho [], nhưng sản phẩm giao vận cần **địa chỉ giao hàng riêng**; không thể suy hoàn toàn từ array này.
- **payments:** có thể cho [] trước khi thanh toán nhưng không hợp lệ cho trạng thái PAID đã FINAL theo contract.

Vì vậy câu hỏi đúng không phải “array rỗng có lỗi không?”, mà là **“array nào, ở trạng thái nghiệp vụ nào, trong contract phiên bản nào?”**.

## 3. Đường dẫn lồng nhau và parent missing/null

### 3.1. Ví dụ customer.contact.email

~~~json
{"customer":{"contact":{"email":"a@example.test"}}}
{"customer":{"contact":{"email":null}}}
{"customer":{"contact":{}}}
{"customer":{}}
{"customer":{"contact":null}}
{}
~~~

| Dữ liệu | Tình trạng đường dẫn |
|---|---|
| email là string | Có leaf, cần kiểm domain |
| email JSON null | Leaf tồn tại nhưng null |
| contact = {} | Parent object có nhưng leaf thiếu |
| customer = {} | contact missing |
| contact = null | Parent explicit null, không thể suy email rỗng |
| root {} | customer missing |

Một truy vấn chỉ trích **email_value** thường cho SQL NULL ở nhiều trường hợp trong bảng. Muốn data profiling có khả năng phân biệt, cần kiểm **presence và type ở từng cấp**: customer, contact, email.

### 3.2. Data absent khác known absent

- **Absent in document:** không có dữ liệu quan sát ở tài liệu.
- **Known absent:** nguồn có thẩm quyền xác nhận thực sự không có giá trị.
- **Unknown:** còn thiếu nguồn, chưa qua cutoff hoặc chưa xác minh.
- **Not applicable:** trường không áp dụng cho tình huống nghiệp vụ.
- **Explicit JSON null:** producer đã gửi null; cần contract để biết lý do.

Nếu null có nhiều lý do, nên cân nhắc trường **status/reason_code** riêng thay vì buộc consumer đoán.

### 3.3. Parent object rỗng không tương đương child array rỗng

~~~json
{"customer":{"contact":{}}}
{"customer":{"contact":null}}
{"customer":{"addresses":[]}}
{"customer":{}}
~~~

**contact={}** là object không có field; **contact=null** là explicit null; **addresses=[]** là array rỗng được gửi; **customer={}** không cung cấp thông tin các trường con. Rule phải áp **đúng JSON path**, không kết luận từ một phép kiểm toàn object.

## 4. Hợp đồng dữ liệu có version

### 4.1. Một JSON Schema cho SNAPSHOT

Hợp đồng minh họa yêu cầu root JSON object, labels array (có thể rỗng), items array có ít nhất một phần tử, mỗi item có sku và qty hợp lệ. Trường **notes** có thể thiếu hoặc là JSON null.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["labels", "items"],
  "properties": {
    "labels": {
      "type": "array",
      "items": {"type": "string", "minLength": 1},
      "uniqueItems": true
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "qty"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "qty": {"type": "integer", "minimum": 1}
        }
      }
    },
    "notes": {"type": ["string", "null"]}
  }
}
~~~

**JSON Schema kiểm shape tại thời điểm kiểm tra.** Nếu một SNAPSHOT chưa FINAL thiếu labels, schema validator vẫn có thể báo required violation; tầng vận hành bài này tạm đưa message vào **UNKNOWN_WAITING_LABELS**, chờ cutoff để kết luận FAIL_MISSING_LABELS. Hai kết quả phục vụ **hai mục tiêu khác nhau**, không nên trộn.

### 4.2. PATCH cần schema riêng

PATCH labels là thuộc tính tùy chọn. Ở mức shape, bài cho phép null đi vào để phân loại **UNKNOWN_NULL_PATCH_INTENT** (chưa có policy clear); điều đó không đồng nghĩa được phép thay labels bằng null.

~~~json
{
  "type": "object",
  "properties": {
    "labels": {
      "type": ["array", "null"],
      "items": {"type": "string"}
    }
  }
}
~~~

Nếu nghiệp vụ quyết định null nghĩa **REMOVE** hoặc **SET_NULL**, cần cập nhật contract và kiểm tra các consumer cũ; không đổi nghĩa âm thầm.

### 4.3. Những metadata tối thiểu

| Metadata | Ví dụ | Tác dụng |
|---|---|---|
| **message_kind** | SNAPSHOT/PATCH | Xác định nghĩa của missing |
| **schema_version** | order-json-v1 | Version của shape/required |
| **field_path** | labels, items, customer.contact.email | Áp đúng đường dẫn |
| **presence_policy** | SNAPSHOT required, PATCH optional | Phân biệt không gửi với vi phạm |
| **null_policy** | SNAPSHOT FAIL, PATCH UNKNOWN | Không coi null là [] |
| **array_policy** | labels minItems=0, items minItems=1 | [] có thể PASS/FAIL |
| **item_policy** | labels string, items sku/qty | Kiểm phần tử, không chỉ length |
| **source_final/cutoff** | PROVISIONAL/FINAL | Quản lý UNKNOWN |
| **publication_rule** | HOLD nếu FAIL/UNKNOWN trọng yếu | Ngăn báo cáo sai |
| **owner, snapshot, rule_version** | Metadata audit | Khả năng hậu kiểm |

Không dùng một hàm mặc định “null/missing thành []” cho tất cả JSON paths, vì mỗi trường có **ngữ nghĩa riêng**.


## 5. Ví dụ xuyên suốt: 12 thông điệp JSON

### 5.1. Hợp đồng của dữ liệu mẫu

Batch **B-JSON-01** có đúng **12 messages** theo manifest độc lập:

- **S01–S06:** SNAPSHOT; labels bắt buộc là array (cho phép []), items bắt buộc có ít nhất một item.
- **P07–P12:** PATCH; nếu không có labels thì **không thay đổi** danh sách hiện hữu.
- PATCH labels=null được đưa vào **UNKNOWN_NULL_PATCH_INTENT**, vì nguồn chưa phê duyệt clear hay set-null.
- Trường **notes** không bắt buộc; notes=null được chấp nhận trong ví dụ và không thay đổi labels.
- **S04 source_final=false**; các message khác được xác nhận đã chốt.
- Data product đã kiểm toán yêu cầu **không còn FAIL hoặc UNKNOWN trọng yếu** trước khi publish.

### 5.2. Dữ liệu từng message

| ID | Kind | source_final | Nội dung chính | Kết luận |
|---|---|---|---|---|
| **S01** | SNAPSHOT | true | labels=["new","online"], items=[{sku:"A",qty:1}] | PASS |
| **S02** | SNAPSHOT | true | labels=[], items=[{sku:"B",qty:2}] | PASS |
| **S03** | SNAPSHOT | true | labels=null, items=[{sku:"C",qty:1}] | **FAIL_NULL_LABELS** |
| **S04** | SNAPSHOT | **false** | labels thiếu, items=[{sku:"D",qty:1}] | **UNKNOWN_WAITING_LABELS** |
| **S05** | SNAPSHOT | true | labels=["vip"], **items=[]** | **FAIL_EMPTY_ITEMS** |
| **S06** | SNAPSHOT | true | **labels="vip"**, items=[{sku:"E",qty:1}] | **FAIL_TYPE_LABELS** |
| **P07** | PATCH | true | labels=[] | PASS_CLEAR_LABELS |
| **P08** | PATCH | true | **labels=null** | **UNKNOWN_NULL_PATCH_INTENT** |
| **P09** | PATCH | true | {} | PASS_NO_CHANGE_LABELS |
| **P10** | PATCH | true | labels=["priority"] | PASS_REPLACE_LABELS |
| **P11** | PATCH | true | **labels=42** | **FAIL_TYPE_LABELS** |
| **P12** | PATCH | true | notes=null, labels thiếu | PASS_NO_CHANGE_LABELS |

Danh sách JSON theo thứ tự S01 đến P12:

~~~json
{"labels":["new","online"],"items":[{"sku":"A","qty":1}]}
{"labels":[],"items":[{"sku":"B","qty":2}]}
{"labels":null,"items":[{"sku":"C","qty":1}]}
{"items":[{"sku":"D","qty":1}]}
{"labels":["vip"],"items":[]}
{"labels":"vip","items":[{"sku":"E","qty":1}]}
{"labels":[]}
{"labels":null}
{}
{"labels":["priority"]}
{"labels":42}
{"notes":null}
~~~

Trong vận hành cần lưu thêm **message_id, kind, received_at, event_at, source, schema_version, source_final và batch_id** ngoài nội dung JSON. Không tạo source_final dựa trên cảm giác “đã đọc xong”.

### 5.3. Profiling labels trước khi đánh giá nghiệp vụ

| Trạng thái labels | IDs | Số message |
|---|---|---:|
| **MISSING** | S04, P09, P12 | **3** |
| **JSON_NULL** | S03, P08 | **2** |
| **EMPTY_ARRAY** | S02, P07 | **2** |
| **NONEMPTY_ARRAY** | S01, S05, P10 | **3** |
| **WRONG_TYPE_STRING** | S06 | **1** |
| **WRONG_TYPE_NUMBER** | P11 | **1** |
| **Tổng** | | **12** |

Theo kiểu JSON thuần: **3 missing, 2 null, 5 array, 1 string, 1 number**. Trong 5 array có **2 mảng rỗng** và **3 mảng có phần tử**.

### 5.4. Kết quả P/F/UNKNOWN

~~~text
PASS (6):
  S01 SNAPSHOT labels nonempty, items hợp lệ
  S02 SNAPSHOT labels [], items hợp lệ
  P07 PATCH labels [] (clear)
  P09 PATCH {} (no change)
  P10 PATCH labels ["priority"] (replace)
  P12 PATCH notes:null, labels absent (no change)

FAIL (4):
  S03 snapshot explicit null labels
  S05 snapshot items rỗng, minItems=1
  S06 snapshot labels là string
  P11 patch labels là number

UNKNOWN (2):
  S04 snapshot thiếu labels, nguồn chưa FINAL
  P08 patch null chưa có business intent
~~~

\[
D=PASS+FAIL+UNKNOWN=6+4+2=\mathbf{12}
\]

\[
\text{Strict pass}=\frac6{12}=\mathbf{50,00\%}
\]

\[
\text{Confirmed fail}=\frac4{12}=\mathbf{33,33\%}
\]

\[
\text{Unknown}=\frac2{12}=\mathbf{16,67\%}
\]

Trên riêng 10 messages đã được kết luận PASS/FAIL, verified-only pass là **6/10=60%**. Nhưng việc loại hai UNKNOWN khỏi báo cáo chung sẽ che phần chưa được kiểm tra đầy đủ.

### 5.5. Manifest đủ nhưng batch không được publish

~~~text
Expected raw messages       = 12
Observed raw messages       = 12
Physical row coverage       = 100%
PASS                        = 6
FAIL                        = 4
UNKNOWN                     = 2
Held                        = 6
Held rate                   = 50%
Primary batch verdict       = FAIL_RECORD_VALIDATION
Publication                 = BLOCKED
~~~

Data product cần báo cáo hoàn chỉnh, nên **sáu PASS chỉ là clean candidates**, không tự được công bố như 12 messages đã xác minh. Kể cả nguồn nhận đủ hàng vật lý, ngữ nghĩa JSON có thể vẫn thiếu hoặc mâu thuẫn.

### 5.6. Tình huống xóa nhầm labels khi normalize

Trạng thái đơn O7 ban đầu có labels=["vip","fragile"].

~~~text
PATCH P09 {}                         => giữ nguyên hai nhãn
PATCH P07 {"labels":[]}              => thay bằng []
PATCH P08 {"labels":null}            => HOLD, chưa rõ ý định
PATCH P10 {"labels":["priority"]}    => thay bằng ["priority"]
~~~

Nếu code coi cả P07/P08/P09 là “empty array”, nó sẽ **xóa nhãn ngay cả khi không có lệnh cập nhật**. Nếu một hệ thống khác quy định null=clear, phải ghi rõ **contract version** và kiểm tra consumer trước khi áp dụng.


## 6. PostgreSQL JSONB: kiểm tra presence, type và array length

Các câu lệnh dùng **PostgreSQL** với bảng/view tạm; chạy tuần tự trong cùng phiên. Dữ liệu JSON hỏng cú pháp phải được giữ ở raw staging trước khi cast JSONB. Không chuẩn hóa thuộc tính missing/null thành [] trước profiling.

### 6.1. Nạp 12 JSON documents

~~~sql
CREATE TEMP TABLE dq_nested_messages (
    message_id text PRIMARY KEY,
    batch_id text NOT NULL,
    message_kind text NOT NULL CHECK (
        message_kind IN ('SNAPSHOT', 'PATCH')
    ),
    source_final boolean NOT NULL,
    doc jsonb NOT NULL CHECK (
        jsonb_typeof(doc) = 'object'
    )
);

INSERT INTO dq_nested_messages (
    message_id, batch_id, message_kind, source_final, doc
)
VALUES
('S01','B-JSON-01','SNAPSHOT',true,
 '{"labels":["new","online"],"items":[{"sku":"A","qty":1}]}'::jsonb),
('S02','B-JSON-01','SNAPSHOT',true,
 '{"labels":[],"items":[{"sku":"B","qty":2}]}'::jsonb),
('S03','B-JSON-01','SNAPSHOT',true,
 '{"labels":null,"items":[{"sku":"C","qty":1}]}'::jsonb),
('S04','B-JSON-01','SNAPSHOT',false,
 '{"items":[{"sku":"D","qty":1}]}'::jsonb),
('S05','B-JSON-01','SNAPSHOT',true,
 '{"labels":["vip"],"items":[]}'::jsonb),
('S06','B-JSON-01','SNAPSHOT',true,
 '{"labels":"vip","items":[{"sku":"E","qty":1}]}'::jsonb),
('P07','B-JSON-01','PATCH',true,
 '{"labels":[]}'::jsonb),
('P08','B-JSON-01','PATCH',true,
 '{"labels":null}'::jsonb),
('P09','B-JSON-01','PATCH',true,
 '{}'::jsonb),
('P10','B-JSON-01','PATCH',true,
 '{"labels":["priority"]}'::jsonb),
('P11','B-JSON-01','PATCH',true,
 '{"labels":42}'::jsonb),
('P12','B-JSON-01','PATCH',true,
 '{"notes":null}'::jsonb);
~~~

**source_final** và manifest phải đến từ nguồn độc lập. Production cần raw payload pointer, source snapshot ID, schema version, received_at, event_at và phân vùng dữ liệu.

### 6.2. Tồn tại key khác với giá trị JSON null

~~~sql
SELECT
    message_id,
    doc ? 'labels' AS labels_key_exists,
    jsonb_typeof(doc -> 'labels') AS labels_json_type,
    (doc -> 'labels') IS NULL AS arrow_is_sql_null,
    ((doc -> 'labels') = 'null'::jsonb) IS TRUE
        AS is_explicit_json_null,
    ((doc -> 'labels') = '[]'::jsonb) IS TRUE
        AS is_empty_json_array,
    doc ->> 'labels' AS labels_as_text
FROM dq_nested_messages
ORDER BY message_id;
~~~

Kết quả cần hiểu:

- **S04/P09/P12:** labels_key_exists=false và toán tử lấy property trả **SQL NULL**.
- **S03/P08:** labels_key_exists=true và jsonb_typeof trả chuỗi tên kiểu **null** (JSON null).
- **S02/P07:** labels_key_exists=true, JSON type=array, giá trị [].
- **S06:** string; **P11:** number.
- Trích xuất dạng text bằng **->>** có thể khiến cả missing và JSON null thành SQL NULL.

Toán tử **?** kiểm key ở object hiện hành, không tự duyệt mọi cấp nested path.

### 6.3. Không gọi array_length trên giá trị sai kiểu

~~~sql
SELECT
    message_id,
    CASE
        WHEN jsonb_typeof(doc -> 'labels') = 'array'
            THEN jsonb_array_length(doc -> 'labels')
        ELSE NULL
    END AS label_count_when_array
FROM dq_nested_messages
ORDER BY message_id;
~~~

Chỉ **S02/P07** có label_count=0. S01=2; S05/P10=1. Những dòng khác trả SQL NULL vì **không phải array**, không có nghĩa “array không có phần tử”. Nếu gọi jsonb_array_length trực tiếp trên null/string/number có thể phát sinh lỗi.

### 6.4. View kiểm P/F/UNKNOWN theo loại thông điệp

~~~sql
CREATE TEMP VIEW dq_nested_audit AS
WITH field_signals AS (
    SELECT
        message_id,
        batch_id,
        message_kind,
        source_final,
        doc,
        doc ? 'labels' AS has_labels,
        CASE
            WHEN doc ? 'labels'
                THEN jsonb_typeof(doc -> 'labels')
            ELSE 'missing'
        END AS labels_type,
        CASE
            WHEN jsonb_typeof(doc -> 'labels') = 'array'
                THEN jsonb_array_length(doc -> 'labels')
            ELSE NULL
        END AS labels_count,
        CASE
            WHEN doc ? 'items'
                THEN jsonb_typeof(doc -> 'items')
            ELSE 'missing'
        END AS items_type,
        CASE
            WHEN jsonb_typeof(doc -> 'items') = 'array'
                THEN jsonb_array_length(doc -> 'items')
            ELSE NULL
        END AS items_count
    FROM dq_nested_messages
),
classified AS (
    SELECT
        *,
        CASE
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'missing'
             AND source_final IS NOT TRUE
                THEN 'UNKNOWN_WAITING_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'missing'
                THEN 'FAIL_MISSING_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'null'
                THEN 'FAIL_NULL_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type <> 'array'
                THEN 'FAIL_TYPE_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND items_type <> 'array'
                THEN 'FAIL_ITEMS_TYPE'
            WHEN message_kind = 'SNAPSHOT'
             AND items_count = 0
                THEN 'FAIL_EMPTY_ITEMS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_count = 0
                THEN 'PASS_SNAPSHOT_EMPTY_LABELS'
            WHEN message_kind = 'SNAPSHOT'
                THEN 'PASS_SNAPSHOT_NONEMPTY_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_type = 'missing'
                THEN 'PASS_NO_CHANGE_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_type = 'null'
                THEN 'UNKNOWN_NULL_PATCH_INTENT'
            WHEN message_kind = 'PATCH'
             AND labels_type <> 'array'
                THEN 'FAIL_TYPE_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_count = 0
                THEN 'PASS_CLEAR_LABELS'
            ELSE 'PASS_REPLACE_LABELS'
        END AS reason_code
    FROM field_signals
)
SELECT
    message_id, batch_id, message_kind, source_final,
    has_labels, labels_type, labels_count,
    items_type, items_count, reason_code,
    CASE
        WHEN left(reason_code, 5) = 'PASS_' THEN 'PASS'
        WHEN left(reason_code, 5) = 'FAIL_' THEN 'FAIL'
        ELSE 'UNKNOWN'
    END AS row_verdict
FROM classified;
~~~

**Thứ tự CASE là policy:** S04 chưa FINAL được giữ UNKNOWN; S03 explicit null SNAPSHOT là FAIL; P09 missing PATCH là NO_CHANGE; P08 explicit null PATCH chưa rõ intent nên UNKNOWN.

Code kiểm shape/length chứ chưa duyệt từng item sku/qty hoặc nhãn trùng, vì vậy production còn cần JSON Schema, element validation và nhiều reason codes song song.

### 6.5. Xem từng row với lý do

~~~sql
SELECT
    message_id, message_kind, source_final,
    has_labels, labels_type, labels_count,
    items_type, items_count,
    row_verdict, reason_code
FROM dq_nested_audit
ORDER BY message_id;
~~~

~~~text
S01: array, count=2, PASS_SNAPSHOT_NONEMPTY_LABELS
S02: array, count=0, PASS_SNAPSHOT_EMPTY_LABELS
S03: null, FAIL_NULL_LABELS
S04: missing, source_final=false, UNKNOWN_WAITING_LABELS
S05: items_count=0, FAIL_EMPTY_ITEMS
S06: string, FAIL_TYPE_LABELS
P07: array, count=0, PASS_CLEAR_LABELS
P08: null, UNKNOWN_NULL_PATCH_INTENT
P09: missing, PASS_NO_CHANGE_LABELS
P10: array, count=1, PASS_REPLACE_LABELS
P11: number, FAIL_TYPE_LABELS
P12: missing, notes=null, PASS_NO_CHANGE_LABELS
~~~

**P12 notes=null không khiến labels trở thành null.** Phải kiểm đúng field path, không suy trạng thái của object từ một thuộc tính con khác.


### 6.6. Data profiling theo JSON type và array length

~~~sql
SELECT
    labels_type,
    count(*) AS messages,
    count(*) FILTER (
        WHERE labels_type = 'array' AND labels_count = 0
    ) AS empty_arrays,
    count(*) FILTER (
        WHERE labels_type = 'array' AND labels_count > 0
    ) AS nonempty_arrays
FROM dq_nested_audit
GROUP BY labels_type
ORDER BY labels_type;
~~~

Kỳ vọng:

~~~text
array    messages=5, empty_arrays=2, nonempty_arrays=3
missing  messages=3
null     messages=2
number   messages=1
string   messages=1
~~~

Nếu muốn đo array thật sự không có phần tử, phải **kiểm type=array và count=0**. Nếu muốn đo tỷ lệ thuộc tính được producer gửi, phải dùng chỉ số **has_labels** trên tập population kỳ vọng.

### 6.7. Tổng hợp P/F/UNKNOWN theo message_kind

~~~sql
SELECT
    message_kind,
    count(*) AS total_messages,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS passed,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS failed,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown
FROM dq_nested_audit
GROUP BY message_kind
ORDER BY message_kind;
~~~

~~~text
PATCH     total=6 PASS=4 FAIL=1 UNKNOWN=1
SNAPSHOT  total=6 PASS=2 FAIL=3 UNKNOWN=1
TOTAL     total=12 PASS=6 FAIL=4 UNKNOWN=2
~~~

~~~sql
SELECT
    count(*) AS observed_messages,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_messages,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS fail_messages,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_messages,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict <> 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS held_pct
FROM dq_nested_audit;
~~~

Kỳ vọng **12/6/4/2**, **strict_pass_pct=50.00**, **held_pct=50.00**. Tất cả raw documents phải được gán một verdict; nếu tổng PASS+FAIL+UNKNOWN không bằng số nguồn, có thể đã bị mất dòng trong JOIN, unnest hoặc filter.

### 6.8. Kiểm manifest và chặn phát hành cả batch

~~~sql
CREATE TEMP TABLE dq_nested_manifest (
    batch_id text PRIMARY KEY,
    expected_messages integer NOT NULL
        CHECK (expected_messages >= 0),
    schema_version text NOT NULL
);

INSERT INTO dq_nested_manifest
VALUES ('B-JSON-01', 12, 'order-json-v1');

CREATE TEMP VIEW dq_nested_batch_gate AS
WITH counts AS (
    SELECT
        batch_id,
        count(*) AS observed_messages,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS pass_messages,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS fail_messages,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown_messages
    FROM dq_nested_audit
    GROUP BY batch_id
)
SELECT
    m.batch_id,
    m.expected_messages,
    coalesce(c.observed_messages, 0) AS observed_messages,
    coalesce(c.pass_messages, 0) AS pass_messages,
    coalesce(c.fail_messages, 0) AS fail_messages,
    coalesce(c.unknown_messages, 0) AS unknown_messages,
    CASE
        WHEN coalesce(c.observed_messages, 0)
             <> m.expected_messages
            THEN 'FAIL_MANIFEST_COUNT'
        WHEN coalesce(c.fail_messages, 0) > 0
            THEN 'FAIL_RECORD_VALIDATION'
        WHEN coalesce(c.unknown_messages, 0) > 0
            THEN 'HOLD_UNRESOLVED_UNKNOWN'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_nested_manifest AS m
LEFT JOIN counts AS c
  ON c.batch_id = m.batch_id;
~~~

~~~sql
SELECT * FROM dq_nested_batch_gate;
~~~

~~~text
batch_id=B-JSON-01
expected_messages=12
observed_messages=12
pass_messages=6
fail_messages=4
unknown_messages=2
batch_verdict=FAIL_RECORD_VALIDATION
~~~

Gate không có quyền tự “chữa” 4 FAIL và 2 UNKNOWN. Một primary batch verdict có thể là FAIL_RECORD_VALIDATION nhưng dashboard vẫn phải hiện **đồng thời 2 UNKNOWN** và danh sách affected IDs. Manifest phải đến từ nguồn độc lập; nếu chỉ suy expected=observed sẽ không phát hiện messages mất trước khi staging.

**Giới hạn:** Trong sản xuất, nếu mọi message IDs là bắt buộc, còn cần đối chiếu **tập expected IDs** thay vì chỉ COUNT; một message thiếu và một message nhân lên có thể làm COUNT không đổi.

### 6.9. Kiểm từng item nhưng không để mảng rỗng biến mất

~~~sql
SELECT
    m.message_id,
    item.ordinality AS item_position,
    item.value AS item_payload,
    jsonb_typeof(item.value) AS item_json_type,
    item.value ->> 'sku' AS sku_text,
    item.value ->> 'qty' AS qty_text
FROM dq_nested_messages AS m
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(m.doc -> 'items') = 'array'
            THEN m.doc -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS item(value, ordinality)
WHERE m.message_kind = 'SNAPSHOT'
ORDER BY m.message_id, item.ordinality;
~~~

Với **S05 items=[]**, phép unnest trả **0 dòng**. Nếu chỉ kiểm các phần tử sau unnest, S05 sẽ **mất khỏi tập được đánh giá**, dẫn đến PASS giả về completeness. Cần kiểm **parent array tồn tại, đúng type và length** trước hoặc song song với kiểm từng item.

Truy vấn item trên chỉ trích sku/qty dạng text để profiling. Production cần kiểm mỗi item là object, sku string hợp lệ, qty integer >0, danh tính line duy nhất và safe parsing trước khi cast.

### 6.10. Truy cập nested path nhưng vẫn phân biệt parent null/missing

~~~sql
WITH examples(case_id, doc) AS (
    VALUES
    ('E1','{"customer":{"contact":{"email":"a@example.test"}}}'::jsonb),
    ('E2','{"customer":{"contact":{"email":null}}}'::jsonb),
    ('E3','{"customer":{"contact":{}}}'::jsonb),
    ('E4','{"customer":{}}'::jsonb),
    ('E5','{"customer":{"contact":null}}'::jsonb),
    ('E6','{}'::jsonb)
)
SELECT
    case_id,
    doc ? 'customer' AS customer_present,
    jsonb_typeof(doc -> 'customer') AS customer_type,
    CASE
        WHEN jsonb_typeof(doc -> 'customer') = 'object'
            THEN (doc -> 'customer') ? 'contact'
        ELSE false
    END AS contact_present,
    jsonb_typeof(
        doc #> '{customer,contact}'
    ) AS contact_type,
    CASE
        WHEN jsonb_typeof(
            doc #> '{customer,contact}'
        ) = 'object'
            THEN (doc #> '{customer,contact}') ? 'email'
        ELSE false
    END AS email_present,
    jsonb_typeof(
        doc #> '{customer,contact,email}'
    ) AS email_type,
    doc #>> '{customer,contact,email}' AS email_text
FROM examples
ORDER BY case_id;
~~~

Chỉ **E2** có leaf email explicit JSON null. **E3** thiếu email trong contact object; E4 thiếu contact; E5 contact explicit null; E6 thiếu customer. Nếu chỉ nhìn **email_text** dạng SQL NULL, các lỗi có thể bị gộp nhầm. Trong production, một parent sai kiểu cần reason riêng: **FAIL_PARENT_TYPE**, không chỉ UNKNOWN_MISSING_EMAIL.

### 6.11. COALESCE và xóa JSON null có thể phá ngữ nghĩa

~~~sql
SELECT
    message_id,
    doc -> 'labels' AS raw_labels,
    coalesce(
        doc -> 'labels',
        '[]'::jsonb
    ) AS default_missing_to_empty
FROM dq_nested_messages
WHERE message_id IN ('S02','S03','S04');
~~~

- **S04 missing**: phép lấy key tạo SQL NULL; COALESCE biến thành [].
- **S03 JSON null**: giá trị JSONB null **không phải SQL NULL**, nên COALESCE không tự biến thành [].
- **S02 []**: đã là [].

Dùng text extraction **->>** rồi COALESCE có thể lại gộp **missing và JSON null**, vì cả hai cho SQL NULL. Cũng cần thận trọng với **jsonb_strip_nulls**: nó có thể xóa các object properties explicit null, khiến trạng thái **JSON_NULL** biến thành **MISSING** trước khi profiling.

**Hãy lưu raw trước, kiểm presence/type/intent, và chỉ thực hiện normalization có version sau khi data owner phê duyệt.**


## 7. Phép cập nhật dữ liệu phân cấp không được làm mất thông tin

### 7.1. Phân biệt patch intent với giá trị cuối

Khi một PATCH hợp lệ đi vào stream, phép kiểm tra **không chỉ quyết định row có đúng kiểu không** mà còn cần cho biết **hành động**:

| Dữ liệu PATCH labels | Tín hiệu quan sát | Hành động của ví dụ |
|---|---|---|
| Không có labels | MISSING | **NO_CHANGE** |
| labels=[] | EMPTY_ARRAY | **CLEAR** |
| labels=["priority"] | NONEMPTY_ARRAY | **REPLACE** |
| labels=null | JSON_NULL | **HOLD_UNKNOWN_INTENT**, không đụng state |
| labels=42 | WRONG_TYPE | **REJECT_TYPE**, không đụng state |

Điều này cần được thực hiện **sau khi xác thực quyền, source identity, entity version và thứ tự sự kiện**. Một PATCH labels=[] hợp lệ về shape nhưng đã quá cũ có thể không được phép ghi đè danh sách mới hơn.

### 7.2. Mã SQL minh họa áp PATCH vào một document hiện tại

Với trạng thái:

~~~json
{"order_id":"O7","labels":["vip","fragile"]}
~~~

Một thao tác cập nhật danh sách an toàn phải kiểm **key tồn tại và type=array**. Ví dụ kiểm tra logic, không chạy side effect trên production:

~~~sql
WITH input AS (
    SELECT
        '{"order_id":"O7","labels":["vip","fragile"]}'::jsonb
            AS previous_doc,
        '{"labels":[]}'::jsonb AS patch_doc
)
SELECT
    CASE
        WHEN NOT (patch_doc ? 'labels')
            THEN previous_doc
        WHEN jsonb_typeof(patch_doc -> 'labels') = 'array'
            THEN jsonb_set(
                previous_doc,
                '{labels}',
                patch_doc -> 'labels',
                true
            )
        ELSE previous_doc
    END AS candidate_after_patch,
    CASE
        WHEN NOT (patch_doc ? 'labels')
            THEN 'NO_CHANGE'
        WHEN jsonb_typeof(patch_doc -> 'labels') = 'null'
            THEN 'HOLD_UNKNOWN_NULL_INTENT'
        WHEN jsonb_typeof(patch_doc -> 'labels') <> 'array'
            THEN 'REJECT_WRONG_TYPE'
        WHEN jsonb_array_length(patch_doc -> 'labels') = 0
            THEN 'CLEAR'
        ELSE 'REPLACE'
    END AS patch_action
FROM input;
~~~

Ví dụ đầu vào labels=[] cho **candidate labels=[]**, action=CLEAR. Nếu patch_doc là **{}**, nhánh NO_CHANGE giữ danh sách cũ. Nếu patch_doc là **{"labels":null}**, nhánh HOLD giữ state cũ, **không có quyền publish** khi business intent chưa được xác minh.

**Lưu ý:** Expression trên là **diagnostic calculation**, không phải cơ chế cập nhật đồng thời an toàn. Khi áp vào bảng thật cần **version check, idempotency, transaction và khóa phù hợp**, không read-modify-write thiếu kiểm soát race condition.

### 7.3. PATCH không có labels nhưng có trường khác

~~~json
{"notes":null}
~~~

Đây là trường hợp **P12**. Nó có thể cập nhật **notes** theo quy tắc riêng nhưng **không thay labels**. Nếu ứng dụng dùng một object DTO có labels mặc định là danh sách rỗng, rồi ghi toàn bộ DTO xuống database, nó có thể vô tình xóa labels dù JSON gốc không hề chứa key.

Vì vậy DTO cho PATCH nên có mô hình **presence-aware**, hoặc giữ cây JSON/tập field được gửi đến khi xử lý. Một property Java là **null** sau binding thông thường không chắc phân biệt được “không gửi” và “gửi JSON null”.

### 7.4. Giao thức PATCH nào đang áp dụng?

Cần phân biệt:

- **Custom partial update** trong bài: labels missing=NO_CHANGE; null=UNKNOWN; array=[] là CLEAR.
- **JSON Merge Patch** nếu chọn tiêu chuẩn đó: JSON null thường là tín hiệu **loại bỏ thuộc tính**; khác hẳn policy minh họa.
- **JSON Patch** dùng một danh sách thao tác như add/replace/remove, không phải object chỉ chứa field cập nhật.
- **Full replace/PUT** thường thay toàn bộ representation theo contract, nên omitted field có thể bị xóa hoặc báo thiếu.

Trước khi xử lý cần ghi rõ **message kind + protocol + version**. Không dùng cùng một parser và cùng một phép default cho tất cả bốn loại thao tác.

## 8. Java 17 + Jackson: bảo toàn missing, null và []

### 8.1. Vì sao dùng thư viện JSON?

Java 17 tiêu chuẩn **không cung cấp JSON tree parser phổ dụng trong thư viện chuẩn**. Ví dụ chọn **Jackson Databind**, một thư viện thường dùng trong Java services, để kiểm tra JSON thực tế qua **JsonNode** và **ObjectNode**.

Phụ thuộc Maven minh họa:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.2</version>
</dependency>
~~~

Version chỉ là phiên bản cụ thể để tái hiện đoạn mã; ở dự án thật phải dùng phiên bản phù hợp với dependency/BOM và chính sách bảo mật hiện hành. Ví dụ là **Java 17 với thư viện Jackson**, không phải chương trình chạy chỉ bằng JDK.

### 8.2. Chương trình Java chấm 12 messages

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

public final class NestedJsonPresenceInspector {
    enum Kind { SNAPSHOT, PATCH }

    enum FieldState {
        MISSING,
        JSON_NULL,
        ARRAY_EMPTY,
        ARRAY_NONEMPTY,
        WRONG_TYPE
    }

    enum Verdict { PASS, FAIL, UNKNOWN }

    enum PatchAction {
        NO_CHANGE, CLEAR, REPLACE, HOLD_UNKNOWN_INTENT, REJECT_TYPE
    }

    record Message(
        String id,
        Kind kind,
        boolean sourceFinal,
        String json
    ) {}

    record Audit(
        String id,
        Kind kind,
        FieldState labels,
        FieldState items,
        Verdict verdict,
        String reason
    ) {}

    static FieldState fieldState(JsonNode object, String name) {
        JsonNode value = object.get(name);

        // JsonNode.get trả Java null nếu key KHÔNG có.
        // Đây không phải Jackson NullNode của JSON null.
        if (value == null) {
            return FieldState.MISSING;
        }
        if (value.isNull()) {
            return FieldState.JSON_NULL;
        }
        if (!value.isArray()) {
            return FieldState.WRONG_TYPE;
        }
        return value.size() == 0
            ? FieldState.ARRAY_EMPTY
            : FieldState.ARRAY_NONEMPTY;
    }

    static Audit result(
            Message m, FieldState labels,
            FieldState items, Verdict verdict,
            String reason) {
        return new Audit(
            m.id(), m.kind(), labels, items, verdict, reason);
    }

    static Audit assess(Message m, ObjectMapper mapper)
            throws Exception {
        JsonNode doc = mapper.readTree(m.json());
        if (doc == null || !doc.isObject()) {
            throw new IllegalArgumentException(
                "Not a JSON object: " + m.id());
        }

        FieldState labels = fieldState(doc, "labels");
        FieldState items = fieldState(doc, "items");

        if (m.kind() == Kind.SNAPSHOT) {
            if (labels == FieldState.MISSING) {
                return result(
                    m, labels, items,
                    m.sourceFinal()
                        ? Verdict.FAIL : Verdict.UNKNOWN,
                    m.sourceFinal()
                        ? "FAIL_MISSING_LABELS"
                        : "UNKNOWN_WAITING_LABELS"
                );
            }
            if (labels == FieldState.JSON_NULL) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_NULL_LABELS");
            }
            if (labels == FieldState.WRONG_TYPE) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_TYPE_LABELS");
            }
            if (items != FieldState.ARRAY_EMPTY
                    && items != FieldState.ARRAY_NONEMPTY) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_ITEMS_TYPE");
            }
            if (items == FieldState.ARRAY_EMPTY) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_EMPTY_ITEMS");
            }

            return result(m, labels, items, Verdict.PASS,
                labels == FieldState.ARRAY_EMPTY
                    ? "PASS_SNAPSHOT_EMPTY_LABELS"
                    : "PASS_SNAPSHOT_NONEMPTY_LABELS");
        }

        // Kind PATCH: missing là NO_CHANGE.
        if (labels == FieldState.MISSING) {
            return result(m, labels, items, Verdict.PASS,
                "PASS_NO_CHANGE_LABELS");
        }
        if (labels == FieldState.JSON_NULL) {
            return result(m, labels, items, Verdict.UNKNOWN,
                "UNKNOWN_NULL_PATCH_INTENT");
        }
        if (labels == FieldState.WRONG_TYPE) {
            return result(m, labels, items, Verdict.FAIL,
                "FAIL_TYPE_LABELS");
        }
        if (labels == FieldState.ARRAY_EMPTY) {
            return result(m, labels, items, Verdict.PASS,
                "PASS_CLEAR_LABELS");
        }
        return result(m, labels, items, Verdict.PASS,
            "PASS_REPLACE_LABELS");
    }

    static PatchAction applyLabelPatch(
            ObjectNode current, JsonNode patch) {
        if (patch == null || !patch.isObject()) {
            throw new IllegalArgumentException(
                "Patch must be JSON object");
        }
        JsonNode next = patch.get("labels");

        // Không có key, nên không được xóa labels cũ.
        if (next == null) {
            return PatchAction.NO_CHANGE;
        }
        if (next.isNull()) {
            return PatchAction.HOLD_UNKNOWN_INTENT;
        }
        if (!next.isArray()) {
            return PatchAction.REJECT_TYPE;
        }

        // Dùng bản sao của cây JSON đã được validate.
        current.set("labels", next.deepCopy());
        return next.size() == 0
            ? PatchAction.CLEAR
            : PatchAction.REPLACE;
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        List<Message> messages = List.of(
            new Message("S01", Kind.SNAPSHOT, true,
                "{\"labels\":[\"new\",\"online\"],"
              + "\"items\":[{\"sku\":\"A\",\"qty\":1}]}"),
            new Message("S02", Kind.SNAPSHOT, true,
                "{\"labels\":[],"
              + "\"items\":[{\"sku\":\"B\",\"qty\":2}]}"),
            new Message("S03", Kind.SNAPSHOT, true,
                "{\"labels\":null,"
              + "\"items\":[{\"sku\":\"C\",\"qty\":1}]}"),
            new Message("S04", Kind.SNAPSHOT, false,
                "{\"items\":[{\"sku\":\"D\",\"qty\":1}]}"),
            new Message("S05", Kind.SNAPSHOT, true,
                "{\"labels\":[\"vip\"],\"items\":[]}"),
            new Message("S06", Kind.SNAPSHOT, true,
                "{\"labels\":\"vip\","
              + "\"items\":[{\"sku\":\"E\",\"qty\":1}]}"),
            new Message("P07", Kind.PATCH, true,
                "{\"labels\":[]}"),
            new Message("P08", Kind.PATCH, true,
                "{\"labels\":null}"),
            new Message("P09", Kind.PATCH, true, "{}"),
            new Message("P10", Kind.PATCH, true,
                "{\"labels\":[\"priority\"]}"),
            new Message("P11", Kind.PATCH, true,
                "{\"labels\":42}"),
            new Message("P12", Kind.PATCH, true,
                "{\"notes\":null}")
        );

        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) {
            counts.put(v, 0);
        }

        int missing = 0, jsonNull = 0;
        int emptyArray = 0, nonemptyArray = 0;
        int wrongType = 0;

        for (Message m : messages) {
            Audit a = assess(m, mapper);
            counts.merge(a.verdict(), 1, Integer::sum);

            switch (a.labels()) {
                case MISSING -> missing++;
                case JSON_NULL -> jsonNull++;
                case ARRAY_EMPTY -> emptyArray++;
                case ARRAY_NONEMPTY -> nonemptyArray++;
                case WRONG_TYPE -> wrongType++;
            }

            System.out.printf(
                "%s %s labels=%s items=%s verdict=%s reason=%s%n",
                a.id(), a.kind(), a.labels(), a.items(),
                a.verdict(), a.reason());
        }

        check(counts.get(Verdict.PASS) == 6, "PASS");
        check(counts.get(Verdict.FAIL) == 4, "FAIL");
        check(counts.get(Verdict.UNKNOWN) == 2, "UNKNOWN");

        check(missing == 3, "MISSING");
        check(jsonNull == 2, "JSON_NULL");
        check(emptyArray == 2, "ARRAY_EMPTY");
        check(nonemptyArray == 3, "ARRAY_NONEMPTY");
        check(wrongType == 2, "WRONG_TYPE");

        // Tái hiện PATCH lên một trạng thái đang tồn tại.
        ObjectNode current = (ObjectNode) mapper.readTree(
            "{\"order_id\":\"O7\","
          + "\"labels\":[\"vip\",\"fragile\"]}");

        PatchAction action = applyLabelPatch(
            current, mapper.readTree("{}"));
        check(action == PatchAction.NO_CHANGE, "P09 action");
        check(current.path("labels").size() == 2,
            "Missing must not clear labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"labels\":null}"));
        check(action == PatchAction.HOLD_UNKNOWN_INTENT,
            "P08 action");
        check(current.path("labels").size() == 2,
            "JSON null must not silently clear labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"labels\":[]}"));
        check(action == PatchAction.CLEAR, "P07 action");
        check(current.path("labels").isArray()
                && current.path("labels").size() == 0,
            "Empty array must clear labels");

        action = applyLabelPatch(
            current,
            mapper.readTree("{\"labels\":[\"priority\"]}"));
        check(action == PatchAction.REPLACE, "P10 action");
        check(current.path("labels").size() == 1
                && current.path("labels").get(0)
                    .asText().equals("priority"),
            "Nonempty array must replace labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"notes\":null}"));
        check(action == PatchAction.NO_CHANGE, "P12 action");
        check(current.path("labels").size() == 1,
            "Unrelated notes must not update labels");

        System.out.printf(
            "PASS=%d FAIL=%d UNKNOWN=%d%n",
            counts.get(Verdict.PASS),
            counts.get(Verdict.FAIL),
            counts.get(Verdict.UNKNOWN));
        System.out.printf(
            "MISSING=%d NULL=%d EMPTY=%d NONEMPTY=%d WRONG=%d%n",
            missing, jsonNull, emptyArray, nonemptyArray, wrongType);
        System.out.println("BATCH_VERDICT=FAIL_RECORD_VALIDATION");
        System.out.println("PUBLISH_BLOCKED");
    }
}
~~~

### 8.3. Kết quả cuối kỳ vọng

~~~text
S01 SNAPSHOT labels=ARRAY_NONEMPTY items=ARRAY_NONEMPTY verdict=PASS
S02 SNAPSHOT labels=ARRAY_EMPTY items=ARRAY_NONEMPTY verdict=PASS
S03 SNAPSHOT labels=JSON_NULL items=ARRAY_NONEMPTY verdict=FAIL
S04 SNAPSHOT labels=MISSING items=ARRAY_NONEMPTY verdict=UNKNOWN
S05 SNAPSHOT labels=ARRAY_NONEMPTY items=ARRAY_EMPTY verdict=FAIL
S06 SNAPSHOT labels=WRONG_TYPE items=ARRAY_NONEMPTY verdict=FAIL
P07 PATCH labels=ARRAY_EMPTY items=MISSING verdict=PASS
P08 PATCH labels=JSON_NULL items=MISSING verdict=UNKNOWN
P09 PATCH labels=MISSING items=MISSING verdict=PASS
P10 PATCH labels=ARRAY_NONEMPTY items=MISSING verdict=PASS
P11 PATCH labels=WRONG_TYPE items=MISSING verdict=FAIL
P12 PATCH labels=MISSING items=MISSING verdict=PASS

PASS=6 FAIL=4 UNKNOWN=2
MISSING=3 NULL=2 EMPTY=2 NONEMPTY=3 WRONG=2
BATCH_VERDICT=FAIL_RECORD_VALIDATION
PUBLISH_BLOCKED
~~~

Mỗi dòng thực tế còn in reason code. Phần code minh họa intentionally **không publish** và không cập nhật source database.

### 8.4. Các cạm bẫy khi binding JSON sang Java DTO

- **Java null** của một field thông thường có thể do **key không tồn tại** hoặc do **JSON null**; cần model presence-aware.
- Dùng **get(field)** trên JsonNode trả Java null nếu thiếu property; Jackson **NullNode** đại diện cho JSON null.
- **path(field)** trả MissingNode nếu vắng; nhưng gọi **asText(default)**, **asInt(0)** hoặc convertValue quá sớm có thể làm mất phân biệt.
- **has(field)** báo có property ngay cả khi JSON null; **hasNonNull(field)** loại trường hợp null nhưng cũng không phân biệt null với missing nếu chỉ nhìn một boolean.
- **isArray() và size()** phân biệt [] với null/missing; không dùng size()=0 như điều kiện duy nhất vì node không phải array cũng có thể trả size=0.
- **List.of() và Map.of() của Java không cho phần tử null**; không biến JSON null thành một danh sách có null theo cách tùy tiện.
- **ObjectMapper.readTree() có thể nhận JSON hợp lệ không phải object**; luôn kiểm root type trước khi chấm thuộc tính.
- **Duplicate keys trong cùng một object JSON** cần policy tại raw parser: ví dụ một document chứa labels hai lần có thể bị parser giữ giá trị cuối và mất bằng chứng. Nên cấu hình strict duplicate-key detection tại ingest nếu contract cấm.
- **Schema evolution:** khi đổi tên field hoặc chuyển object thành array, cần schema/rule version và migration có kiểm chứng, không coi toàn bộ row mới là PASS nhờ default [].
- **Cùng schema shape không đồng nghĩa cùng ngữ nghĩa:** việc PATCH null là UNKNOWN hay CLEAR phải được data owner định nghĩa, không do Jackson quyết định.

Đoạn Java kiểm **presence/type/array length** nhất quán với SQL; việc duyệt từng label/item và chặn các payload sai cần validator bổ sung theo JSON Schema và business rules trước khi áp PATCH thật.


## 9. Kiểm soát chất lượng dữ liệu phân cấp trong pipeline

### 9.1. Đường đi an toàn từ raw tới bản đã xuất bản

~~~mermaid
flowchart TD
    A["Nhận raw JSON + envelope/manifest"] --> B{"JSON parse và root type hợp lệ?"}
    B -->|Không| X["FAIL_INVALID_JSON / quarantine raw"]
    B -->|Có| C["Lưu raw, schema version, source maturity"]
    C --> D["Kiểm presence và type theo từng JSON path"]
    D --> E["Kiểm minItems, element rules, domain"]
    E --> F{"PASS / FAIL / UNKNOWN?"}
    F -->|PASS| G["Clean candidate / patch intent"]
    F -->|FAIL| H["Quarantine + reason codes"]
    F -->|UNKNOWN| I["Pending source/policy review"]
    G --> J["Batch gate: manifest, quality, reconciliation"]
    H --> J
    I --> J
    J --> K{"Tất cả điều kiện xuất bản đạt?"}
    K -->|Có| L["Atomic publish"]
    K -->|Không| M["BLOCKED + correction + replay"]
    M --> C
~~~

**Raw, clean candidate và published output** là ba trạng thái khác nhau. Đối với batch B-JSON-01, sáu row PASS được lưu staging nhưng **không phải sáu row đã phát hành** khi hợp đồng yêu cầu full batch.

### 9.2. Lưu reason code theo từng field path

Một record có thể đồng thời có nhiều vấn đề:

~~~json
{
  "labels": [null, "vip", "vip"],
  "items": [
    {"sku": "", "qty": 0}
  ],
  "customer": {
    "contact": null
  }
}
~~~

Các rule cần tách:

| JSON path | Rule | Kết quả khả dĩ |
|---|---|---|
| labels | type=array | PASS_TYPE |
| labels[0] | item phải string nonempty | FAIL_NULL_ARRAY_ITEM |
| labels[*] | uniqueness nếu contract yêu cầu | FAIL_DUPLICATE_LABEL |
| items | minItems=1 | PASS_MIN_ITEMS |
| items[0].sku | nonempty string | FAIL_SKU_EMPTY |
| items[0].qty | integer ≥1 | FAIL_QTY_RANGE |
| customer.contact | parent object nếu required | FAIL_CONTACT_PARENT_NULL |

Nếu chỉ lưu một reason “invalid JSON”, không thể biết cần sửa **định dạng, dữ liệu thiếu, null, phần tử mảng hay giá trị nghiệp vụ**. Hệ thống nên giữ **danh sách reason codes**, severity, field path và bằng chứng nguồn cho mỗi dòng, đồng thời có một primary verdict để làm báo cáo.

### 9.3. Phân loại cấp lỗi theo phạm vi ảnh hưởng

- **One-field FAIL:** một items.qty âm hoặc labels sai type, thường cách ly row nếu grain/snapshot vẫn xác định được.
- **UNKNOWN field:** nguồn chưa chốt hoặc ý định PATCH null chưa rõ; giữ row chờ xác minh.
- **Parent object wrong type:** có thể làm hàng loạt child paths không đọc được; cần tách root cause khỏi triệu chứng downstream.
- **Schema drift:** producer đổi labels array thành object cho toàn stream, cần circuit breaker/rollback contract.
- **Batch completeness failure:** manifest thiếu phân vùng hoặc các required child arrays mất ở nhiều bản ghi, có thể phải HOLD cả batch.
- **Parser/framing failure:** không nhận diện được document boundary, phải dừng file hoặc partition.
- **Business reconciliation failure:** array items đúng type nhưng tổng quantity/amount không khớp nguồn, vẫn không được publish.

**Một field hợp lệ về type không chứng minh toàn bộ object hợp lệ.** Ngược lại, một field optional missing có thể hoàn toàn đúng với PATCH, không nên tự biến thành lỗi cấp lô.

## 10. Các chỉ số và mẫu số cần giám sát

### 10.1. Những metric khác nhau trả lời câu hỏi khác nhau

| Metric | Tử số/mẫu số | Ý nghĩa |
|---|---|---|
| **FIELD_PRESENCE_RATE** | Docs có property / docs đủ điều kiện kiểm | Producer đã gửi field hay chưa |
| **JSON_NULL_RATE** | Docs có property=JSON null / docs đủ điều kiện | Tần suất explicit null |
| **EMPTY_ARRAY_RATE** | Docs có array length=0 / docs đủ điều kiện | Tần suất danh sách rỗng đã gửi |
| **NONEMPTY_ARRAY_RATE** | Docs có array length>0 / docs đủ điều kiện | Có phần tử theo đúng kiểu |
| **WRONG_TYPE_RATE** | Docs có property sai kiểu / docs đủ điều kiện | Vi phạm schema shape |
| **ARRAY_ITEM_INVALID_RATE** | Items sai domain/type / items đã quan sát | Chất lượng từng phần tử |
| **REQUIRED_FIELD_MISSING_RATE** | Required missing trong snapshot / snapshots kỳ vọng | Completeness theo contract |
| **UNKNOWN_SOURCE_RATE** | Docs chờ nguồn/rule / docs kỳ vọng | Mức chưa thể kết luận |
| **STRICT_RECORD_PASS_RATE** | PASS / toàn bộ messages thuộc scope | Chất lượng tổng hợp cấp record |
| **CONFIRMED_FAIL_RATE** | FAIL / messages thuộc scope | Lỗi đã xác minh |
| **MANIFEST_COVERAGE** | Raw messages nhận / expected messages | Tính đầy đủ vật lý |
| **BATCH_RELEASE_RATE** | Batches qua gate / expected batches | Khả năng xuất bản |
| **QUARANTINE_BACKLOG** | Rows FAIL/UNKNOWN chưa giải quyết | Nợ vận hành |
| **QUARANTINE_AGE_P95** | P95 tuổi unresolved records | SLA |
| **SCHEMA_VERSION_DRIFT_RATE** | Docs sai contract version / docs quan sát | Phát hiện producer đổi schema |

Đừng tính **JSON_NULL_RATE** trên các row đã lọc chỉ còn field present rồi so với FIELD_PRESENCE_RATE có mẫu số toàn raw, trừ khi báo **denominator** của từng tỷ lệ. Nên lưu cả **conditional null among present** nếu cần:

\[
P(\mathrm{JSON\ null}\mid\mathrm{present})
=\frac{\mathrm{null\ count}}{\mathrm{present\ count}}
\]

Với bộ mẫu: null count=2, present count=9, nên **2/9 ≈ 22,22%**. Null rate trên toàn 12 messages là **2/12 ≈ 16,67%**. Hai con số khác nhau vì mẫu số khác nhau, không phải do tính sai.

### 10.2. Không coi UNKNOWN là PASS hoặc tự xóa khỏi coverage

Trong fixture:

~~~text
Expected/observed messages = 12/12
PASS                       = 6
FAIL                       = 4
UNKNOWN                    = 2

Strict pass                = 6/12 = 50.00%
Confirmed fail             = 4/12 = 33.33%
Unknown                    = 2/12 = 16.67%
Held (FAIL + UNKNOWN)      = 6/12 = 50.00%
Verified-only pass         = 6/10 = 60.00%

labels missing             = 3
labels JSON null           = 2
labels []                  = 2
labels nonempty []         = 3
labels wrong type          = 2

Publication                = BLOCKED
~~~

Hai trạng thái missing của PATCH **P09/P12** được chấp nhận, còn missing của SNAPSHOT **S04** chưa đủ điều kiện. Vì vậy **MISSING_RATE không tự là FAIL_RATE**.

Nếu manifest kỳ vọng 12 nhưng chỉ nhận 11, dù cả 11 có labels array hợp lệ, phải báo **manifest coverage=11/12**, không tự đổi expected=11 để làm đẹp PASS.

### 10.3. Nhóm theo đường dẫn, loại thông điệp và phiên bản

Tỷ lệ null 10% ở **PATCH labels** và 10% ở **SNAPSHOT items** có tác động khác nhau. Dashboard nên chia theo:

- **source_system/tenant/producer_version**;
- **message_kind** (SNAPSHOT/PATCH/MERGE);
- **schema_version, rule_version, JSON path**;
- **source maturity FINAL/PROVISIONAL**;
- **ngày event time và received time**;
- **business status** (PAID, DRAFT, CANCELLED);
- **partition/region/category**;
- **reason code và downstream consumer**.

Một serializer mới đột ngột chuyển **[] → null** có thể làm JSON_NULL_RATE tăng và EMPTY_ARRAY_RATE giảm sau deploy. Đây là **tín hiệu contract drift**, không phải bằng chứng rằng khách hàng đã thay đổi hành vi.

### 10.4. Lịch sử đánh giá cần lưu được nguyên nhân

~~~text
evaluation_run_id
batch_id / source_snapshot_id / source_manifest_id
message_id / entity_id / event_id / message_kind
schema_version / rule_version / contract_version
json_path / has_property / json_type / array_count
item_invalid_count / reason_codes / severity
source_final / source_watermark / evaluated_at / as_of
row_verdict / primary_reason / unknown_reason
expected_messages / observed_messages
pass_count / fail_count / unknown_count
batch_gate / publication_state
quarantine_reference / owner / next_retry_at
correction_version / replay_run_id / supersedes_run_id
~~~

Một run sau khi nguồn hoàn tất có thể chuyển S04 từ **UNKNOWN_WAITING_LABELS** sang **FAIL_MISSING_LABELS** hoặc PASS nếu nguồn gửi bổ sung labels. **Không âm thầm sửa lịch sử run cũ**; tạo run mới với snapshot, as_of và revision rõ ràng.

## 11. Sự cố thường gặp và runbook xử lý

### 11.1. Những lỗi “chuẩn hóa cho tiện” nguy hiểm

| Cách làm | Dữ liệu bị thay đổi | Hệ quả |
|---|---|---|
| Default missing thành [] | PATCH {} bị hiểu là clear | **Mất dữ liệu hiện hữu** |
| Default null thành [] | PATCH null chưa rõ ý định bị clear | **Biến UNKNOWN thành hành động** |
| jsonb_strip_nulls trước audit | Explicit null biến thành missing | **Mất nguồn chứng cứ** |
| Dùng text extraction rồi COALESCE | Missing/null cùng thành default | Không thể phân biệt lỗi |
| Trực tiếp unnest array rồi chỉ kiểm child rows | Parent [] tạo 0 rows | **Che lỗi empty required array** |
| Dùng size=0 trên mọi JsonNode | Object/missing/nonarray có thể nhận 0 | **PASS_EMPTY giả** |
| Đọc JSON bằng DTO có default List.empty | Không biết field có được gửi không | **Xóa nhầm khi PATCH** |
| Chỉ kiểm required, không kiểm minItems | items=[] được coi hợp lệ | Sai quy tắc nghiệp vụ |
| Chỉ kiểm length, không kiểm phần tử | [null] được xem như có 1 item hợp lệ | Sai validity/accuracy |
| Ghi đè schema version mới | Không tái hiện logic cũ | Sai kiểm toán/backfill |

### 11.2. Runbook cho S04 thiếu labels khi source chưa FINAL

1. Ghi **message_id, source, schema version, payload gốc** và verdict UNKNOWN_WAITING_LABELS.
2. Kiểm **watermark/manifest, expected source partitions, event time và SLA**.
3. Không tự thay labels bằng [].
4. Khi đủ source, đánh giá lại snapshot: nếu labels được cung cấp đúng array, chuyển PASS trong run mới.
5. Nếu nguồn đã FINAL mà vẫn thiếu, chuyển **FAIL_MISSING_LABELS** và giao source owner.
6. Đánh giá lại batch gate và các consumer chịu ảnh hưởng.
7. Lưu **revision, lý do, người xác minh và thời điểm**.

### 11.3. Runbook cho P08 explicit null khi PATCH chưa được duyệt

1. Xác nhận payload thực sự chứa **key labels với JSON null**, không phải field missing sau serialization.
2. Kiểm protocol: custom PATCH hay JSON Merge Patch, contract version và source owner.
3. Nếu contract mới xác định null=remove, cập nhật rule có version và triển khai consumer phù hợp.
4. Nếu null biểu thị unknown, giữ pending; không đưa vào công cụ clear tự động.
5. Nếu null vi phạm contract đã chốt, phân loại FAIL_NULL_PATCH_LABELS và yêu cầu source correction.
6. **Không thay đổi state cũ** khi chưa có một action được phê duyệt.
7. Replay idempotent theo message ID/version; kiểm cả tác động ở database và downstream.

### 11.4. Runbook cho thay đổi kiểu dữ liệu hàng loạt

Nếu sau một deployment 80% SNAPSHOT chuyển labels từ [] thành null hoặc string:

- Nhóm incident theo **producer_version/schema_version**, không mở ticket riêng từng bản ghi.
- So sánh raw trước/sau deploy, serializer config và schema registry.
- Ngăn việc fallback tự động thành [] nếu không có policy.
- Nếu data product yêu cầu strict labels array, **block publication** phần bị ảnh hưởng.
- Rollback mapping/serializer hoặc phối hợp migration contract được duyệt.
- Revalidate từ raw snapshot, kiểm manifest và tất cả affected paths.
- Phát revision/backfill nếu consumer từng nhận dữ liệu sai.

### 11.5. Replay và nguồn dữ liệu bất biến

Một PATCH có thể được giao lại hoặc replay sau correction. Không được áp cùng lệnh **clear** hoặc **replace** vào trạng thái sai phiên bản nếu thứ tự đã thay đổi. Cần:

- Stable **event/message ID** và idempotency key.
- **Entity version/sequence** để chống out-of-order updates.
- Giữ raw original và correction event, không ghi đè source gốc.
- Áp transformation trong transaction/atomic publication.
- Khi replay nguyên kỳ, có thể **rebuild projection cô lập và atomic swap** thay vì cộng dồn.
- Kết quả P/F/UNKNOWN được gắn **rule_version và source_snapshot**.

Ngay cả CLEAR là thao tác lặp lại có thể không đổi giá trị cuối, việc phát lặp notification/audit hoặc ghi revision mới có thể gây side effect; vẫn cần idempotency.

### 11.6. Privacy và hạn mức lưu trữ

JSON phân cấp có thể chứa email, địa chỉ, số điện thoại hoặc chi tiết giao dịch. Nên giữ raw trong vùng có quyền truy cập phù hợp, ẩn PII khi ghi log, dùng **raw pointer/hash/version** cho cảnh báo và tuân theo retention/erasure policy. Không hiển thị toàn bộ nested customer object trên dashboard chỉ để mô tả một lỗi labels.


## 12. Bài tập thực hành

### Bài 1 — Nhận diện năm trạng thái

Phân loại labels trong năm documents sau: **{}**, **{"labels":null}**, **{"labels":[]}**, **{"labels":["vip"]}** và **{"labels":"vip"}**. Cho biết trường hợp nào chắc chắn có key và trường hợp nào thực sự chứa array 0 phần tử.

### Bài 2 — Mảng chứa null

So sánh **labels=[]** với **labels=[null]**. Nếu contract yêu cầu labels là mảng các string nonempty, trường hợp nào có thể PASS? Vì sao chỉ kiểm length >0 không đủ?

### Bài 3 — SNAPSHOT missing trước và sau FINAL

Một snapshot yêu cầu labels=array nhưng không có key labels. Khi manifest chưa FINAL, verdict nào phù hợp? Sau khi nguồn đã FINAL mà labels vẫn thiếu, cần đổi thành gì? Có được sửa lịch sử run cũ không?

### Bài 4 — PATCH thiếu thuộc tính

Trạng thái hiện tại là labels=["vip","fragile"]. Consumer nhận PATCH {}. Nếu nó sử dụng một DTO có mặc định labels=[] rồi ghi toàn bộ DTO vào database, điều gì có thể sai? Cách kiểm đúng là gì?

### Bài 5 — PATCH null và []

Từ trạng thái labels=["vip"], hãy nêu hành động minh họa của PATCH **{"labels":null}** và **{"labels":[]}**. Chúng có được xem là cùng một lệnh clear không?

### Bài 6 — Hai mảng rỗng nhưng hai verdict khác nhau

Tại sao S02 có labels=[] và items không rỗng nên PASS, trong khi S05 có items=[] và labels hợp lệ lại FAIL? Khác biệt nằm ở JSON type hay ở data contract?

### Bài 7 — Đếm P/F/UNKNOWN

Tính từ bộ 12 messages: số PASS, FAIL, UNKNOWN; strict pass rate; confirmed fail rate; unknown rate; held rate; verified-only pass rate. Vì sao không được lấy 10 message đã có kết luận làm mẫu số của toàn batch?

### Bài 8 — Presence rate và null rate

Trong 12 messages, labels missing=3, explicit null=2, empty array=2, nonempty array=3 và wrong type=2. Tính **presence rate**, **null rate trên toàn tập**, **conditional null among present** và **empty-array rate trên toàn tập**.

### Bài 9 — SQL NULL và JSON null

Giải thích kết quả của **doc -> 'labels' IS NULL**, **doc ? 'labels'** và **jsonb_typeof(doc -> 'labels')** với tài liệu **{}** và **{"labels":null}**. Vì sao dùng riêng trích xuất text sẽ gây nhầm?

### Bài 10 — COALESCE làm biến đổi ngữ nghĩa

Cho biết kết quả của **coalesce(doc -> 'labels', '[]'::jsonb)** với ba documents: **{}**, **{"labels":null}**, **{"labels":[]}**. Nếu dùng trích xuất text rồi COALESCE, sự khác biệt nào có thể bị mất?

### Bài 11 — JSON Schema required và nullable

Một schema yêu cầu field labels có kiểu array nhưng cho minItems=0. SNAPSHOT **{"labels":null}** có đạt không? **{"labels":[]}** có đạt không? **{}** có đạt không? Nếu JSON Schema có type=["array","null"] thì điều gì thay đổi, và điều gì vẫn cần business rule?

### Bài 12 — Khi unnest làm mất parent row

S05 có items=[]. Tại sao truy vấn CROSS JOIN jsonb_array_elements(items) có thể trả không có dòng nào cho S05? Nếu chỉ kiểm dữ liệu sau UNNEST, loại lỗi nào sẽ bị bỏ sót?

### Bài 13 — JSON lồng nhau

Với các tình huống **contact missing**, **contact null**, **contact={}** và **contact={"email":null}**, hãy xác định parent/leaf có tồn tại không và vì sao email_text SQL NULL không đủ mô tả nguồn.

### Bài 14 — String không phải array

Producer gửi **{"labels":"[]"}** thay vì **{"labels":[]}**. Có được tự parse string bên trong để cứu dữ liệu và gán PASS không? Cần những điều kiện nào nếu doanh nghiệp muốn hỗ trợ format cũ?

### Bài 15 — Trùng key trong JSON object

Một raw document chứa hai thuộc tính cùng tên labels, một giá trị [] và một giá trị null. Nếu parser hoặc JSONB chỉ giữ một phiên bản, rủi ro DQ là gì? Nên xử lý tại bước nào?

### Bài 16 — Null được phép ở trường khác

P12 có **notes=null** nhưng không có labels. Có nên tính P12 vào labels_json_null_count không? Với PATCH policy trong bài, labels phải thay đổi thế nào?

### Bài 17 — So sánh bản ghi sau sửa nguồn

Sau khi S04 bổ sung labels=[] và được xác minh FINAL, S04 chuyển từ UNKNOWN sang PASS. Batch còn bốn FAIL và một UNKNOWN. Có được publish chưa? Cần lưu những metadata nào để kiểm toán quá trình thay đổi?

### Bài 18 — Bản ghi vượt ngưỡng

Hợp đồng cho phép tối đa 5% bản ghi bị giữ, nhưng batch 12 messages có 4 FAIL và 2 UNKNOWN. Hãy tính held rate và giải thích vì sao việc chuyển hai UNKNOWN thành [] không có bằng chứng là sai.

### Bài 19 — Java DTO mất thông tin

Một service deserialize JSON vào record Java có field List<String> labels và luôn default null thành List.of(). Khi nhận PATCH {} và PATCH {"labels":null}, hai trường hợp cùng thành danh sách rỗng. Hãy đề xuất mô hình khác để giữ presence/type.

### Bài 20 — Source lag và timeliness

Producer đã gửi items hợp lệ nhưng snapshot labels chưa đến do nguồn tham chiếu chậm. Bạn cần theo dõi những timestamp, cutoff và trạng thái nào để phân biệt data quality FAIL với UNKNOWN tạm thời?

### Bài 21 — Kiểm soát JSON Schema evolution

Version v1 dùng labels array. Version v2 đổi labels thành object có field values array. Nên cập nhật pipeline thế nào để không tự coi toàn bộ v2 thành labels missing hoặc [] theo v1?

### Bài 22 — Viết test contract

Đề xuất ít nhất tám test cases cho cả SQL và Java để kiểm missing, null, [], [null], wrong type, SNAPSHOT/PATCH khác nhau, nguồn chưa FINAL và nested path.

### Bài 23 — Kiểm item-level

Một SNAPSHOT có labels=["vip",null,"vip"] và items=[{"sku":"","qty":0}]. Tại sao cả hai arrays đều không rỗng nhưng dữ liệu không đạt? Các reason codes nào cần được lưu?

### Bài 24 — Thiết kế metric và publication contract

Hãy thiết kế metric **NESTED_LABELS_PRESENCE_DQ**: grain, key, path, snapshot/patch scope, expected population, presence/type/null/empty counts, P/F/UNKNOWN, thresholds, owner, source maturity, schema/rule versions và gate công bố.

### Đáp án và hướng dẫn

1. Lần lượt: **MISSING, JSON_NULL, EMPTY_ARRAY, NONEMPTY_ARRAY, WRONG_TYPE**. Bốn trường hợp cuối đều có key; chỉ **[]** có array length=0.
2. [] có 0 items; [null] có **1 item JSON null** nên vi phạm rule string nonempty. Nếu labels cho phép [] thì [] PASS; length>0 không kiểm item type.
3. Chưa FINAL → **UNKNOWN_WAITING_LABELS**. FINAL mà vẫn thiếu → **FAIL_MISSING_LABELS**. Tạo **evaluation run mới** và liên kết lịch sử; không sửa âm thầm run cũ.
4. Default [] sẽ **xóa labels cũ ngoài ý muốn**. Kiểm **key presence** trước khi biến payload thành DTO/trước khi apply; PATCH thiếu labels nghĩa NO_CHANGE.
5. Với hợp đồng ví dụ, null → **HOLD_UNKNOWN_INTENT**, không cập nhật; [] → **CLEAR**. Chỉ coi cùng hành động khi contract khác đã được duyệt rõ.
6. Cả hai đều đúng kiểu array. **labels minItems=0**, còn **items minItems=1** trong SNAPSHOT; khác biệt là business/schema constraint.
7. PASS=**6**, FAIL=**4**, UNKNOWN=**2**; strict=**50%**, fail=**33,33%**, unknown=**16,67%**, held=**50%**; verified-only pass=**6/10=60%**. Tập kỳ vọng vẫn gồm 12, không được che UNKNOWN.
8. Presence=**9/12=75%**; null toàn tập=**2/12≈16,67%**; null trong present=**2/9≈22,22%**; empty array toàn tập=**2/12≈16,67%**.
9. Với **{}**, doc->labels là SQL NULL, presence=false, jsonb_typeof là SQL NULL. Với **{"labels":null}**, presence=true, giá trị doc->labels là JSON null và jsonb_typeof trả tên kiểu **null**. Trích xuất text có thể trả SQL NULL cho cả hai.
10. Với **{}**, COALESCE cho []; với explicit JSON null, vẫn là JSON null; với [] vẫn là []. Nếu dùng **->>** trước, missing/null có thể cùng SQL NULL và cùng bị default.
11. labels=null **FAIL** kiểu array; labels=[] **PASS** nếu minItems=0; {} **FAIL required**. Thêm type null cho phép explicit null ở mức shape nhưng cần **business rule** để diễn giải ý nghĩa.
12. UNNEST [] tạo **0 child rows**, làm S05 không xuất hiện ở bảng con. Nếu chỉ kiểm bảng con sẽ bỏ sót **FAIL_EMPTY_ITEMS** và có thể báo giả đủ dữ liệu.
13. contact missing khác contact null; contact={} có object nhưng email missing; contact.email=null có leaf explicit null. Phải kiểm **presence/type tại từng parent và leaf**; email_text một mình không đủ.
14. **Không tự cho PASS** chỉ vì string trông như JSON. Nếu hỗ trợ format cũ, cần source version, parser chuyển đổi có kiểm soát, validation và audit raw/normalized.
15. Duplicate field name có thể khiến parser chọn một giá trị và **mất chứng cứ mâu thuẫn**. Nên áp **strict duplicate-key detection ở raw ingress** và versioned schema rule; không dựa chỉ vào JSONB đã parse.
16. **Không.** P12 notes=null không phải labels=null. Labels missing trong PATCH nên **NO_CHANGE**; P12 được PASS theo policy mẫu.
17. **Chưa publish.** Sau sửa S04 vẫn còn **4 FAIL + 1 UNKNOWN**. Lưu original/new snapshot, schema/rule version, source_final, run ID, as_of, reason, revision và owner.
18. Held=**6/12=50%**, vượt 5%. Tự thay UNKNOWN thành [] là **sửa dữ liệu không chứng cứ**, có thể xóa labels và làm metric sai.
19. Dùng **JsonNode tree/presence-aware FieldState**, hoặc kiểu wrapper ba trạng thái **Absent/ExplicitNull/Value**, kèm type và version; không mặc định hai trường hợp thành cùng List.of().
20. Theo dõi **event_at, source_received_at, processing_at, source watermark, cutoff, source_final, expected partitions và evaluation as_of**. Chưa chốt → UNKNOWN; chốt mà thiếu theo contract → FAIL.
21. Gắn **schema_version v2**, xây parser/migration riêng và compatibility tests, giữ v1/v2 outputs có audit; không dùng default [] để âm thầm biến shape v2 thành v1.
22. Tối thiểu: labels missing SNAPSHOT FINAL/PROVISIONAL, labels null SNAPSHOT, [] SNAPSHOT, labels string, PATCH missing, PATCH null, PATCH [], PATCH array nonempty, array chứa null, items=[], nested parent null/missing.
23. labels có **null item và nhãn trùng**; items có **sku rỗng và qty không đạt**. Lưu FAIL_NULL_ARRAY_ITEM, FAIL_DUPLICATE_LABEL, FAIL_SKU_EMPTY, FAIL_QTY_RANGE cùng field paths; không chỉ kiểm array length.
24. Lưu **metric_id/version, grain=message_id+field_path, message_kind, source snapshot, JSON type/presence, null/empty/nonempty/wrong counts, expected denominator, source_final, reason codes, P/F/UNKNOWN, owner, SLA, publish gate và replay/audit lineage**.

## 13. Checklist trước khi đưa kiểm tra JSON phân cấp vào production

- [ ] Đã biết **message_kind, schema_version, consumer và grain** của mỗi message.
- [ ] Có **raw payload bất biến** trước parse và normalization.
- [ ] JSON parse/root type được kiểm trước khi đánh giá thuộc tính.
- [ ] Phân biệt **MISSING, JSON_NULL, EMPTY_ARRAY, NONEMPTY_ARRAY, WRONG_TYPE**.
- [ ] Không dùng một giá trị Java null/SQL NULL duy nhất để đại diện cho mọi trạng thái.
- [ ] Có rule cho **required, nullable, minItems và array item validation**.
- [ ] SNAPSHOT và PATCH có **ngữ nghĩa presence** được ghi rõ.
- [ ] PATCH missing được xử lý **NO_CHANGE** khi contract quy định như vậy.
- [ ] PATCH null chỉ được CLEAR/REMOVE khi **business/protocol contract đã duyệt**.
- [ ] Không gán missing/null thành [] trước khi đo DQ.
- [ ] Kiểm presence/type theo **từng cấp nested path**, kể cả parent object.
- [ ] Kiểm **array empty tại parent** trước khi unnest; không để mất source row.
- [ ] Kiểm **array items, NULL items, uniqueness, domain và referential integrity**.
- [ ] Không gọi array-length trên nonarray hoặc cast string JSON không bảo vệ.
- [ ] Cẩn trọng với **COALESCE, jsonb_strip_nulls, DTO default List.empty**.
- [ ] Có chính sách cho **duplicate property names, schema drift và version migration**.
- [ ] Có **source manifest/cutoff/watermark**, không suy nguồn đã FINAL từ dữ liệu nhận.
- [ ] Có **P/F/UNKNOWN và expected/observed denominator**, không loại UNKNOWN âm thầm.
- [ ] Có batch gate và không công bố clean candidates khi tập tổng chưa đạt.
- [ ] Có **quarantine theo field path, reason codes, owner, SLA và raw pointer**.
- [ ] Có **idempotent replay, entity version, revision và audit lịch sử**.
- [ ] Có dashboard theo **message_kind, schema_version, path, type và source maturity**.
- [ ] Đã kiểm thử **SQL PostgreSQL và Java/Jackson cùng fixture**.
- [ ] Đánh giá đầy đủ **completeness, validity, accuracy, consistency, uniqueness và timeliness**; đúng kiểu JSON không đồng nghĩa đúng nghiệp vụ.

**Kết luận:** Trong dữ liệu phân cấp, **thuộc tính vắng mặt, JSON null và mảng rỗng là ba quan sát khác nhau**. Chúng chỉ có thể được chuyển đổi cho nhau khi có **ngữ nghĩa nghiệp vụ được phê duyệt**, nhất là khi kết hợp SNAPSHOT, PATCH và nguồn dữ liệu đến muộn. Việc lưu raw, kiểm presence/type trước khi lấy giá trị, xác thực item-level, phân tách P/F/UNKNOWN, kiểm batch và replay theo phiên bản giúp **DATA_QUALITY** không biến dữ liệu chưa biết thành “không có dữ liệu” hoặc vô tình xóa dữ liệu đúng.
