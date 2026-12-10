# Kiểm tra số lượng phần tử, mức lồng và giới hạn kích thước

**Chương:** Dữ liệu phân cấp  
**Module:** `DATA_QUALITY`

Một dịch vụ tiếp nhận đơn hàng nhận được JSON có 12.000 dòng hàng thay vì tối đa 500, mỗi dòng có danh sách chương trình khuyến mại lồng sâu, trong khi một luồng dữ liệu khác gửi một cây danh mục chỉ sâu 6 mức nhưng rộng hàng triệu phần tử. Cả hai payload có thể **đúng cú pháp JSON**. Tuy nhiên, chúng có thể phá giả định nghiệp vụ, tiêu tốn tài nguyên phân tích, khiến phép join phình hàng triệu dòng hoặc làm pipeline thất bại trước khi thực hiện bất kỳ quy tắc chất lượng nào.

Một sự kiện thứ ba có `items=[]`. Nó có thể **hợp lệ** với giỏ hàng nháp, nhưng **không đầy đủ** đối với đơn hàng ở trạng thái đã thanh toán. Một tài liệu khác không có trường `items`: đây lại là một tình huống khác với mảng rỗng. Nếu chỉ đo `COUNT(*)` hoặc kiểm JSON parse thành công, cả hai vấn đề này dễ bị bỏ sót.

Bài học tập trung vào ba lớp kiểm soát dành cho cấu trúc phân cấp (JSON, XML, cây sự kiện, document/array):

1. **Số lượng phần tử (*cardinality*):** phần tử trực tiếp của mảng, thuộc tính của đối tượng, số nút toàn cây và số thực thể nghiệp vụ sau chuẩn hóa.
2. **Mức lồng (*nesting depth*):** độ sâu lớn nhất, chiều dài đường dẫn từ gốc đến nút và độ phức tạp của cây/đồ thị.
3. **Giới hạn kích thước (*size limits*):** byte truyền tải, byte sau giải nén, kích thước chuỗi, số chữ số, số phần tử và mức sử dụng tài nguyên khi parse/xử lý.

Trong `DATA_QUALITY`, mục tiêu không chỉ là “JSON hợp lệ” mà là đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Người học sẽ thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi, giám sát pipeline và kiểm soát bằng **PostgreSQL/SQL và Java 17+**. Các ngưỡng trong ví dụ là **giả định đào tạo**, cần được chủ sở hữu dữ liệu phê duyệt theo từng asset/usage trước khi áp dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mảng rỗng, thuộc tính vắng mặt, `null`, kiểu sai và tập phần tử hợp lệ bằng 0**.
2. Định nghĩa rõ **root depth**, **container depth**, **maximum node depth**, array length, object property count, total nodes và total descendants.
3. Xây dựng quy tắc cardinality theo **đường dẫn, loại thực thể, trạng thái nghiệp vụ và phiên bản schema** thay vì áp một số cho mọi mảng.
4. Đo độ sâu/cỡ cây theo cách không lẫn **độ sâu của node** với **độ dài JSONPath** hoặc số tầng mà hệ thống ORM ánh xạ.
5. Phân biệt **raw wire bytes**, **uncompressed bytes**, **UTF-8 string bytes**, **document serialization size**, **storage size** và **tài nguyên heap**.
6. Nhận biết rủi ro từ **nén nổ, nesting quá sâu, arrays quá rộng, số trường quá lớn, join fanout và duplicate object keys**.
7. Thiết kế trình tự kiểm tra từ **gateway/stream admission → parser limits → structural DQ rules → business DQ gates**.
8. Viết truy vấn PostgreSQL để profiling cây JSONB và phát hiện vi phạm cardinality/depth, nêu đúng giới hạn của cách đo trong database.
9. Viết Java để kiểm cấu trúc phân cấp theo cách lặp (**iterative traversal**), không phụ thuộc đệ quy vô hạn.
10. Xây dựng evidence, quyết định `PASS/FAIL/PENDING/CHECK_ERROR`, quarantine/reprocess an toàn và các ca kiểm thử phục hồi.

## 1. Ba đại lượng khác nhau phải có định nghĩa chính xác

### 1.1. Cardinality: đếm “phần tử” theo grain nào?

Ví dụ một đối tượng:

~~~json
{
  "order_id": "O-1001",
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 1}
  ]
}
~~~

Có nhiều số đếm hợp lệ nhưng trả lời câu hỏi khác nhau:

| Phép đo | Giá trị | Đơn vị |
| --- | ---: | --- |
| Thuộc tính trực tiếp của root object | 2 | Object properties: `order_id`, `items`. |
| Phần tử trực tiếp của mảng `items` | 2 | JSON array elements. |
| Tổng số món hàng theo `quantity` | 3 | Business quantity, không bằng số JSON items. |
| Số SKU khác nhau | 2 | Unique business keys trong scope đơn hàng. |
| Số bản ghi order | 1 | Business entities ở root grain. |

**`jsonb_array_length(items)` = 2 không chứng minh số lượng hàng thực tế bằng 2 hoặc 3.** Một dòng có `quantity=100` vẫn chỉ là **một** phần tử trong mảng. Ngược lại, hai items có cùng `sku` có thể là lỗi duy nhất nếu hợp đồng yêu cầu một dòng cho mỗi SKU — nhưng cũng có thể là hai dòng hợp lệ nếu một order cho phép tách theo kho/batch.

### 1.2. Độ sâu: gốc có depth 0 hay 1?

Trong bài này quy ước:

- **Root node có depth = 0**.
- Mỗi quan hệ từ parent đến child làm depth tăng **1**.
- **Max node depth** là depth lớn nhất của **mọi nút**, kể cả scalar leaf.
- **Max container depth** là depth lớn nhất của **object hoặc array**.
- `depth_limit=5` nghĩa là **node ở depth 5 còn được phép**, node ở depth 6 vi phạm.

Một engine/parser khác có thể định nghĩa **nesting depth bằng số container đang mở** (root object có container depth 1). Do đó, không được so trực tiếp `max_depth=5` trong bài với `maxNestingDepth(5)` của thư viện mà không có kiểm thử/định nghĩa tương ứng.

### 1.3. Kích thước: byte nào đang được giới hạn?

| Chỉ số | Cách hiểu | Dễ nhầm với |
| --- | --- | --- |
| `transport_wire_bytes` | Byte payload thực truyền qua transport theo hợp đồng (có thể nén). | JSON chưa nén. |
| `decompressed_bytes` | Byte sau giải nén, trước parse. | Byte trên mạng. |
| `raw_json_utf8_bytes` | Byte UTF-8 của văn bản JSON đầu vào thực. | Số ký tự Java hoặc `jsonb::text`. |
| `max_string_utf8_bytes` | Byte UTF-8 của một giá trị string cụ thể. | `String.length()` trong Java. |
| `max_number_digits` | Giới hạn chữ số/độ dài numeric lexical form của token. | Giá trị số lớn/nhỏ theo miền nghiệp vụ. |
| `serialized_canonical_bytes` | Độ dài sau serialization/canonicalization. | Byte payload nguồn gốc. |
| `database_storage_bytes` | Kích thước lưu trữ PostgreSQL sau định dạng nội bộ/TOAST/compression. | Mạng/heap/JSON format. |
| `heap_memory_bytes` | Bộ nhớ process dùng khi parse và biến đổi. | Byte raw; object tree có overhead. |

Ví dụ chuỗi `"Đà Nẵng"` có số đơn vị UTF-8 và số `char` Java khác nhau; escape sequence `"\\u0110"` trong JSON raw còn có độ dài raw khác ký tự đã giải mã. **Giới hạn byte** và **giới hạn ký tự** cần được đặt tên riêng.

## 2. Ví dụ JSON phân cấp và tính tay các chỉ số

Xét dữ liệu:

~~~json
{
  "id": "R-1",
  "groups": [
    {
      "name": "A",
      "members": [
        {"id": "U1"},
        {"id": "U2"}
      ]
    },
    {
      "name": "B",
      "members": []
    }
  ],
  "metadata": {
    "tags": ["x", "y"]
  }
}
~~~

### 2.1. Minh họa cây và quy ước depth

~~~text
root {}                                  depth 0
├── id = "R-1"                           depth 1
├── groups []                            depth 1
│   ├── group A {}                       depth 2
│   │   ├── name = "A"                   depth 3
│   │   └── members []                   depth 3
│   │       ├── member U1 {}             depth 4
│   │       │   └── id = "U1"            depth 5
│   │       └── member U2 {}             depth 4
│   │           └── id = "U2"            depth 5
│   └── group B {}                       depth 2
│       ├── name = "B"                   depth 3
│       └── members []                   depth 3
└── metadata {}                          depth 1
    └── tags []                          depth 2
        ├── "x"                          depth 3
        └── "y"                          depth 3
~~~

### 2.2. Kết quả đếm theo cấu trúc

| Đại lượng | Kết quả | Giải thích |
| --- | ---: | --- |
| Root object properties | 3 | `id`, `groups`, `metadata`. |
| `groups` length | 2 | Hai group objects A và B. |
| `groups[0].members` length | 2 | U1 và U2. |
| `groups[1].members` length | 0 | Mảng rỗng, không phải thuộc tính vắng mặt. |
| `metadata.tags` length | 2 | Hai phần tử strings. |
| Tổng phần tử **trực tiếp qua tất cả arrays** | 6 | `2+2+0+2`. |
| Số **object nodes** | 6 | Root 1, group 2, member 2, metadata 1. |
| Số **array nodes** | 4 | groups 1, members 2, tags 1. |
| Số **scalar nodes** | 7 | R-1, A, B, U1, U2, x, y. |
| **Tổng nodes** | 17 | `6 + 4 + 7`. |
| Max node depth | **5** | Hai scalar `U1`, `U2`. |
| Max container depth | **4** | Member objects chứa `id`. |
| Max array length | 2 | groups, A.members, tags. |
| Max object property count | 3 | Root có ba keys. |

**Tổng array elements = 6 không bằng tổng nodes = 17.** Các phần tử trong array có thể là object chứa nhiều descendants. Đếm từng loại giúp so sánh đúng và kiểm soát khả năng phình dữ liệu khi `UNNEST`.

### 2.3. Một mảng rỗng chưa chắc invalid

Nếu business rule quy định:

~~~text
groups[*].members:
  minItems = 1
  maxItems = 200
~~~

thì group B vi phạm **minItems** (mảng có 0 phần tử). Nếu đây là nhóm **được phép chưa có thành viên**, `minItems=0` và group B hợp lệ. Ngưỡng phụ thuộc **intended usage, loại node và trạng thái nghiệp vụ**.

Không áp `minItems=1` bừa cho mọi array; `discounts=[]` hoặc `attachments=[]` thường có thể là trạng thái hợp lệ. Ngược lại với đơn đã `PAID`, `items=[]` có thể gây lỗi completeness/accuracy nghiêm trọng.

## 3. Các trường hợp khác nhau về sự hiện diện và kiểu dữ liệu

### 3.1. Missing, null, empty, wrong type và unknown

Giả sử contract yêu cầu `items` là array:

| Giá trị đầu vào | Ý nghĩa cấu trúc | Cách đánh giá ví dụ |
| --- | --- | --- |
| **Không có `items`** | `MISSING_PROPERTY`. | FAIL completeness nếu required. |
| `"items": null` | Có field, explicit null. | FAIL nếu nullable=false, khác missing. |
| `"items": []` | Array hợp lệ có **0 elements**. | PASS nếu `minItems=0`; FAIL nếu `minItems≥1`. |
| `"items": {}` | Object thay vì array. | FAIL type validity. |
| `"items": "[]"` | String chứa hai dấu ngoặc. | FAIL type, không tự parse lần hai nếu contract không cho. |
| `"items": [null]` | Array length=1 nhưng phần tử null. | Phải kiểm `items[*]` type/required fields. |
| `"items": [{"sku":null}]` | Array length=1, business SKU chưa hợp lệ. | Cardinality PASS vẫn có thể FAIL validity. |
| Không đọc được payload vì decompressor timeout | `CHECK_ERROR`, chưa biết items. | Không gán length=0. |
| Array được phát theo nhiều trang chưa có final page | `PENDING` completeness. | Không tính page đầu là toàn bộ array. |

Một trường **không xuất hiện** không bằng một trường có `null`; một array gồm một `null` **không phải** một phần tử nghiệp vụ hợp lệ. Với quyền dữ liệu, `SUPPRESSED` cũng không đồng nghĩa missing do pipeline lỗi.

### 3.2. Đếm theo phần tử hợp lệ hay tất cả phần tử?

Ví dụ:

~~~json
{
  "items": [
    {"sku": "A", "quantity": 2},
    null,
    {"sku": "", "quantity": 1},
    {"sku": "B", "quantity": 0}
  ]
}
~~~

Trong trường hợp này:

- **Structural array length = 4**.
- Số entry là JSON object = **3**.
- Số entry có SKU không rỗng = **2** (A và B).
- Số entry thỏa *mọi rule kinh doanh* (giả sử quantity > 0 và SKU nonblank) = **1**.

Đừng gọi `len(items)=4` là “4 sản phẩm hợp lệ”. Có thể báo song song `array_item_count=4`, `typed_item_count=3`, `valid_business_line_count=1` và trạng thái từng rule.

### 3.3. Duplicate object keys và vấn đề parser

Đầu vào:

~~~json
{"status":"PAID","status":"CANCELLED"}
~~~

Nhiều parser sẽ giữ **giá trị sau cùng** hoặc xử lý khác nhau khi gặp object key lặp. Một khi chuyển sang `jsonb`, thông tin về hai lần xuất hiện của cùng key thường **không còn** trong representation đã chuẩn hóa. Vì vậy:

- Cần **parser-level duplicate-key detection** nếu contract cấm duplicate keys.
- Lưu raw bytes/hash/provenance để điều tra; không chỉ lưu JSONB đã biến đổi.
- Không suy “object có 1 property” là không có duplicate keys trong nguồn.
- Không dùng `Object.size()` của tree đã parse làm bằng chứng số lần thuộc tính xuất hiện trong raw source.

Đây là một trường hợp **validity và consistency** phải được kiểm tại **thời điểm ingest**, không thể khôi phục từ bảng JSONB đã mất thông tin.

## 4. Phân biệt giới hạn nghiệp vụ và giới hạn bảo vệ tài nguyên

### 4.1. Hai lớp chính sách khác nhau

| Loại giới hạn | Mục tiêu | Ví dụ | Khi vượt |
| --- | --- | --- | --- |
| **Resource admission limits** | Bảo vệ hệ thống khỏi document cực lớn/sâu/rộng, decompression bombs. | Max wire bytes, max uncompressed bytes, max parser nesting, max token length. | Reject/technical quarantine trước khi cấp phát không an toàn. |
| **Structural/business DQ rules** | Bảo đảm hợp đồng nghiệp vụ và ý nghĩa dữ liệu. | `order.items minItems=1` khi PAID; `maxItems=500`; `address.lines maxItems=4`. | FAIL hoặc QUARANTINE theo policy, giữ evidence. |

Một document có 501 items nhưng chưa vượt resource cap 20.000 items có thể là **data contract violation** chứ không phải tấn công. Một document có 3 triệu nodes có thể phải bị **chặn ở gateway/parser** trước khi chạy business validator để tránh cạn bộ nhớ.

### 4.2. Ví dụ bảng ngưỡng đã version hóa

| Đối tượng/đường dẫn | Điều kiện minh họa | Ngưỡng minh họa | Trạng thái khi vi phạm |
| --- | --- | --- | --- |
| Entire JSON request | Raw decoded UTF-8 payload | `≤ 4 MiB`. | `SIZE_LIMIT_EXCEEDED`; không parse tiếp. |
| Compressed request | Raw transport wire bytes | `≤ 1 MiB`. | Admission reject/hold theo source contract. |
| Decompression | Uncompressed bytes và ratio | `≤ 4 MiB`, max expansion ratio kiểm soát. | `DECOMPRESSION_LIMIT`. |
| Whole JSON document | Total nodes | `≤ 50.000`. | `NODE_BUDGET_EXCEEDED`. |
| Whole JSON document | Max node depth (root=0) | `≤ 20`. | `NODE_DEPTH_LIMIT`. |
| Every array | Max direct elements | `≤ 10.000`. | Resource cap; path-specific business max có thể nhỏ hơn. |
| Every object | Max direct property count | `≤ 500`. | `OBJECT_WIDTH_LIMIT`. |
| Every string | UTF-8 bytes | `≤ 16 KiB`. | `STRING_SIZE_LIMIT`. |
| Each numeric token | Lexical digits/length | `≤ 64 digits` (theo parser policy). | `NUMBER_LENGTH_LIMIT`. |
| `$.items` khi `status=PAID` | Business line count | `1–500`. | Business DQ FAIL/QUARANTINE. |
| `$.items[*].discounts` | Per-line discounts | `0–10`. | Business DQ FAIL. |
| `$.addresses` | Addresses theo profile | `0–5`. | Business DQ WARN/FAIL tùy asset. |

**Tất cả ngưỡng trên chỉ để minh họa**. Chúng không phải tiêu chuẩn toàn ngành. Một dữ liệu telemetry 20.000 samples có thể hợp lệ, trong khi 500 dòng hàng thanh toán có thể là rủi ro với nghiệp vụ khác. Phải dựa vào profiling, dữ liệu lịch sử, source contracts, SLA, capacity test, security risk, business owner và impact.

### 4.3. Quy tắc đặt tên để không nhầm đơn vị

~~~text
raw_wire_bytes_limit
uncompressed_bytes_limit
max_document_node_count
max_node_depth_root_zero
max_container_depth_root_zero
max_direct_array_elements
max_object_property_count
max_string_utf8_bytes
max_numeric_token_chars
max_business_line_count
max_nested_line_discount_count
max_decompression_ratio
~~~

Đừng viết chung `maxSize=1000` mà không chỉ rõ đơn vị. Một policy đặt `maxDepth=10` nhưng parser hiểu 10 **containers đang mở** còn DQ engine hiểu 10 **edges từ root đến scalar leaf** có thể cho kết quả khác nhau. Cần kiểm các mốc `limit−1`, `limit`, `limit+1`.

## 5. Bộ quy tắc theo đường dẫn và ngữ cảnh

### 5.1. Một quy tắc phải xác định chính xác “đếm cái gì”

Một rule thiết kế tốt nên có:

~~~text
rule_id / rule_version
asset_id / intended_usage / source_contract_version
path_expression (JSON Pointer/JSONPath có semantics đã chốt)
expected_node_type = ARRAY | OBJECT | STRING | NUMBER
presence_policy = REQUIRED | OPTIONAL
null_policy = ALLOW | FORBID
cardinality_metric = DIRECT_ARRAY_LENGTH | OBJECT_PROPERTY_COUNT
min_inclusive / max_inclusive
applicability_condition (ví dụ status == PAID)
missing/unknown handling
severity / action / owner
evidence_fields / policy_version / effective_from
~~~

Nếu đường dẫn `$.groups[*].members` trả nhiều mảng, phải định nghĩa **kiểm từng group** hay **tổng thành viên của tất cả group**. Hai cách trả lời khác nhau:

- `∀g: 1 ≤ len(g.members) ≤ 200`.
- `1 ≤ Σg len(g.members) ≤ 5.000`.

Không dùng `jsonb_array_length` của một node rồi suy ra toàn bộ cây.

### 5.2. Đường dẫn có wildcard: mỗi kết quả là một instance

Ví dụ:

~~~json
{
  "groups": [
    {"id":"G1","members":["U1","U2"]},
    {"id":"G2","members":[]}
  ]
}
~~~

Với rule `groups[*].members minItems=1`:

| Instance path | Độ dài | Kết quả |
| --- | ---: | --- |
| `/groups/0/members` | 2 | PASS. |
| `/groups/1/members` | 0 | FAIL. |

Nếu chỉ lấy tổng là 2 thì pipeline sẽ **bỏ qua nhóm G2 rỗng**. Evidence phải chứa **path đầy đủ hoặc opaque instance reference**, không chỉ `rule_id`.

### 5.3. Số lượng business object sau flatten khác số lượng JSON nodes

Một đơn hàng có `items` gồm 10 dòng; mỗi dòng có 5 discounts. Nếu SQL `JOIN` mọi discounts rồi tính `COUNT(*)`, có thể ra 50 rows. **50 không phải 50 order items**. Phải:

1. Xác định **grain đầu ra** (order, line, discount, event).
2. Ghi count gốc `len(items)=10` và per-line discounts.
3. Sau explode, đối soát `COUNT(DISTINCT order_line_key)` với expected 10.
4. Không dùng `COUNT(DISTINCT sku)` nếu SKU có thể lặp hợp lệ ở nhiều lines.
5. Khi arrays rỗng, chọn `LEFT JOIN LATERAL` nếu cần giữ parent, còn `CROSS JOIN` có thể làm parent biến mất.

Đếm đúng grain là yếu tố **đầy đủ và duy nhất**, không chỉ tối ưu SQL.

## 6. Kích thước và nén: chặn trước khi cây được cấp phát

### 6.1. Vì sao giới hạn kích thước **sau parse** là quá muộn?

Nếu consumer nhận compressed payload 300 KiB nhưng sau giải nén là 300 MiB, parser tree có thể cần nhiều lần số byte ấy trên heap. Nếu chỉ kiểm `payloadJson.toString().length()` **sau khi tạo object tree**, hệ thống đã trả giá CPU/RAM trước khi biết vượt ngưỡng.

Luồng an toàn cần nhiều cửa:

~~~text
Transport/gateway:
  check authenticated source + declared length (không tin tuyệt đối)
  cap actual compressed/wire bytes by bounded reader
         |
         v
Decompressor:
  stream decode with cap actual decompressed bytes
  cap expansion ratio / time / CPU resource
         |
         v
JSON/XML parser:
  limits on nesting, string/number token length, tokens/nodes
  reject duplicate keys where contract requires
         |
         v
Structural DQ:
  per-path min/maxItems, widths, depth, total node budgets
         |
         v
Business DQ:
  type, unique key, referential integrity, accuracy, timeliness
         |
         v
Decision/curated or durable quarantine with evidence
~~~

### 6.2. Không tin `Content-Length`, compression ratio header hoặc client count

Client có thể khai `Content-Length=1024` nhưng stream thực lớn hơn, hoặc chuyển dữ liệu bằng chunked transfer. Vì vậy:

- Đo **số byte thực đọc**, chặn ngay khi vượt cap.
- Đo byte **sau giải nén** độc lập với cap wire bytes.
- Kiểm timeout/backpressure và giới hạn CPU khi giải nén; chỉ ratio không đủ vì một payload nhỏ vẫn có thể rất tốn chi phí.
- Đừng cấp phát buffer bằng số byte do client tự khai mà không ràng buộc.
- Nếu dùng archive/object store, kiểm **kích thước từng object** và tổng kích thước khi assemble nhiều fragments.

Một compressed payload nhỏ **không chứng minh** đầu vào an toàn. Đặt caps theo **source, môi trường và nghiệp vụ**.

### 6.3. JSONB và nguồn raw không có cùng byte representation

Trong PostgreSQL, `jsonb` có thể chuẩn hóa thứ tự keys, cách lưu numeric, whitespace và duplicate keys. Vì vậy:

~~~sql
-- Chỉ là số byte UTF-8 của dạng text tái serialization
-- từ JSONB, KHÔNG phải số byte raw JSON nhận qua mạng.
SELECT octet_length(
    convert_to(
        '{"b":2,"a":1}'::jsonb::text,
        'UTF8'
    )
) AS jsonb_reserialized_utf8_bytes;
~~~

Không dùng giá trị này để tuyên bố đã tuân thủ `raw_wire_bytes_limit`. Raw byte count, content encoding, original charset và archive checksum cần ghi ở tầng intake **trước** khi đổi sang JSONB.

### 6.4. XML và nguồn có tham chiếu/đồ thị

Với XML, cần thêm kiểm **entity expansion/XXE**, external DTD, attribute count, nested elements và DOM memory; tắt cơ chế external entities không cần thiết, kiểm parser limits trước DOM. Với event format có tham chiếu `$ref`, JSON graph hoặc trees suy ra từ bảng parent-child, phải phân biệt **cấu trúc cây và đồ thị có cycle**:

- JSON tree thuần không có identity-sharing/cycle nội tại sau parse chuẩn.
- Đồ thị tham chiếu có thể có **vòng lặp** hoặc cùng node được tham chiếu nhiều lần.
- Một traversal không chống cycle có thể chạy vô hạn; dùng visited set, max traversal steps/nodes và chính sách cho reference sharing.
- Không coi số node **độc nhất theo entity ID** giống số lần node được **tham chiếu trong cây**.

Đây là lý do giới hạn **depth, fanout, node count và expansion budget** phải được định nghĩa riêng.

## 7. Mô hình bằng chứng và kết quả kiểm tra cấu trúc

### 7.1. Tách receipt, document snapshot, measurement và decision

Một hệ thống nên có bốn đối tượng độc lập:

| Đối tượng | Grain và vai trò | Ví dụ |
| --- | --- | --- |
| **Raw intake receipt** | Mỗi lần nhận vật lý theo transport ID; ghi byte counts, content encoding, raw hash, archive ref. | `receipt-501`. |
| **Document snapshot** | Một phiên bản có thể đọc/parse của document theo logical ID + source revision; không chứa retry như event mới. | `O-1001/rev3/snapshot-9`. |
| **Measurement** | Kết quả đo theo `(snapshot, measurement-rule-version, evaluation-id)`. | `total_nodes=17, max_depth=5`. |
| **Decision** | PASS/FAIL/CHECK_ERROR/PENDING theo policy/usage; có owner, evidence và điều kiện release. | `STRUCTURE_FAIL: group B empty`. |

Không dùng `processing_run_id` làm business document ID: backfill cùng nguồn với run ID mới không phải tài liệu nghiệp vụ mới. Ngược lại, source revision mới cần được revalidate và giữ lịch sử.

### 7.2. Evidence cho một rule cardinality

~~~json
{
  "documentId": "R-1",
  "documentSnapshotId": "snapshot-R1-v1",
  "sourceContractVersion": "group-v2",
  "policyVersion": "HIER-DQ-v3",
  "measurementRuleId": "GROUP_MIN_MEMBERS",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "ARRAY_BELOW_MIN_ITEMS",
  "path": "/groups/1/members",
  "observedType": "array",
  "observedCount": 0,
  "minInclusive": 1,
  "maxInclusive": 200,
  "rootDepthConvention": 0,
  "rawObjectRef": "secure-ref:raw/receipt-501",
  "referenceSnapshotId": "group-source-snapshot-v7"
}
~~~

**Chỉ là dữ liệu minh họa**. Các thông số đường dẫn và kết quả không chứa PII. Trong production nên gắn actor/evaluation time, tenant/source identity, rule version, status business (nếu ngưỡng phụ thuộc trạng thái), classification/access scope và checksum của raw.

### 7.3. Ba trạng thái đo không thể dùng thay nhau

| `measurement_state` | Khi nào? | Có số đo cuối cùng đáng tin? |
| --- | --- | --- |
| `COMPLETE` | Parser và validator chạy hết phạm vi đã được cho phép. | Có, có thể PASS/FAIL. |
| `PENDING` | Còn trang/chunk chưa tới hoặc nguồn chưa xác nhận hoàn tất; đo toàn bộ document chưa chốt. | Chưa, không gọi 0 hay PASS. |
| `CHECK_ERROR` | Dịch vụ giải nén/parser/reference store lỗi hoặc đo không hoàn tất vì sự cố kỹ thuật. | Chưa; có thể biết **một giới hạn đã bị vượt** ở phần đã quan sát, nhưng **không có profile đầy đủ**. |

**Vi phạm giới hạn được phát hiện sớm** có thể ghi `outcome=FAIL` có căn cứ dù traversal dừng trước khi tạo profile đầy đủ. Cần hai chiều riêng: `decision_outcome=FAIL` và `profile_complete=false`. Không ép một số `max_depth=limit+1` thành “max depth thực tế toàn document” nếu parser đã dừng tại đó.

### 7.4. Một rule bị thiếu không được suy PASS

Giả sử policy có ba mandatory checks:

~~~text
R1 DOCUMENT_BYTE_LIMIT     PASS
R2 MAX_NODE_DEPTH          PASS
R3 MAX_NODE_COUNT          <no result>
~~~

Đây là **MISSING_RESULT**, không phải “3/3 PASS”. Một registry rule cần cố định version và **danh sách kiểm tra được kỳ vọng**, không chỉ lưu các FAIL. Nếu parser bị chặn bởi byte limit trước khi chạy depth rules, báo **R1 FAIL** và **R2/R3 NOT_EVALUATED_DUE_TO_EARLY_BLOCK**, không bịa giá trị cho chúng.

## 8. Từ source contract đến chính sách kiểm soát

### 8.1. Xác định usage và status trước khi chọn ngưỡng

Ví dụ đơn hàng:

| Đường dẫn | `DRAFT` | `PAID` | Ý nghĩa |
| --- | --- | --- | --- |
| `/items` | min 0; max 500. | min 1; max 500. | Giỏ nháp có thể rỗng; đơn đã thanh toán phải có hàng. |
| `/items/*/discounts` | 0–10 mỗi dòng. | 0–10 mỗi dòng. | Không cho một dòng có hàng nghìn discounts. |
| `/addresses` | 0–5. | 1–5 **nếu** giao hàng vật lý cần địa chỉ. | Phụ thuộc fulfilment type và contract. |
| `/metadata/tags` | 0–30. | 0–30. | Optional tagging, không áp min 1. |

Nếu một đơn hàng `PAID` giao sản phẩm số, địa chỉ giao hàng vật lý có thể **không bắt buộc**. Rule phải chứa điều kiện `fulfilment_type='PHYSICAL'`; không kết luận thiếu address chỉ từ trạng thái PAID.

### 8.2. Quy tắc riêng cho node count/depth không thay thế per-path rules

Một document có `max_depth=3` và `total_nodes=20` có thể vẫn sai vì `items=[]`, dù mọi **resource limit** đều PASS. Tương tự:

~~~text
document.total_nodes     = 1,000 <= 50,000 -> PASS
document.max_node_depth  = 6 <= 20        -> PASS
order.items.length       = 0, min=1       -> FAIL
~~~

**Resource limits** đánh giá liệu hệ thống nên tiếp tục xử lý; **business cardinality rules** đánh giá document có đạt contract cho intended usage không.

### 8.3. Severity và hành động khi vượt ngưỡng

| Vi phạm | Bằng chứng | Hành động minh họa |
| --- | --- | --- |
| Wire bytes vượt hard cap ở gateway | Đã đếm byte thực nhận. | Từ chối intake/technical quarantine có raw provenance theo policy. |
| Uncompressed bytes vượt cap | Decompressor ghi số byte thực đã vượt. | Dừng giải nén, chặn parse, security/ops alert nếu có abuse. |
| Parser depth vượt cap | Parser báo limit vượt sau một phần token. | `LIMIT_FAIL`, lưu partial evidence; không profile full tree. |
| `items=[]` của đơn PAID | Parse thành công và biết business state. | Business `FAIL/QUARANTINE` hoặc REJECT theo contract. |
| `groups[*].members` một instance rỗng | Có instance path và observed count=0. | Rule FAIL trên đúng group, không gộp tổng. |
| Optional tags count vượt advisory max | Có số đo và scope. | WARN/QUARANTINE theo usage. |
| Parser service timeout trước khi biết depth | Không có kết luận depth. | `CHECK_ERROR`/hold, không gắn confirmed deep nesting. |

**Một hard cap về an toàn xử lý** thường không được nới bằng cách cộng điểm chất lượng trung bình: một payload có 100.000.000 nodes vẫn cần chặn dù những trường đã parse đều hợp lệ.

## 9. PostgreSQL: các bảng mẫu cho profiling và rule evidence

PostgreSQL thích hợp để **phân tích document đã được admission-check và parse an toàn**. Nó **không thay thế** gateway/parser limits cho đầu vào chưa tin cậy. Các SQL bên dưới giả định raw đã được lưu an toàn và chỉ JSONB đủ điều kiện mới đi vào bảng `dq_hierarchy_documents`.

### 9.1. Sổ đo kích thước ở tầng nhận

~~~sql
CREATE TABLE dq_hierarchy_receipts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT,
    source_revision BIGINT CHECK (
        source_revision IS NULL OR source_revision >= 1
    ),
    content_encoding TEXT NOT NULL,
    wire_bytes BIGINT NOT NULL CHECK (wire_bytes >= 0),
    decompressed_bytes BIGINT CHECK (
        decompressed_bytes IS NULL
        OR decompressed_bytes >= 0
    ),
    raw_sha256 TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    ingestion_state TEXT NOT NULL CHECK (
        ingestion_state IN (
            'RECEIVED', 'LIMIT_BLOCKED',
            'PARSE_FAILED', 'PARSED', 'CHECK_ERROR'
        )
    ),
    received_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE dq_hierarchy_documents (
    document_snapshot_id TEXT PRIMARY KEY,
    receipt_id TEXT NOT NULL UNIQUE
        REFERENCES dq_hierarchy_receipts(receipt_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_object_id TEXT NOT NULL,
    business_object_revision BIGINT NOT NULL CHECK (
        business_object_revision >= 1
    ),
    source_contract_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    payload JSONB NOT NULL,
    parsed_at TIMESTAMPTZ NOT NULL,
    CHECK (jsonb_typeof(payload) = 'object')
);
~~~

**Lưu ý về schema mẫu:**

- `receipt_id UNIQUE` trong bảng documents có nghĩa mỗi bản chụp này gắn với **một receipt được chọn**. Nếu replay cùng business document qua receipt mới, phải có **logical identity/version index hoặc reconciliation** ở tầng trên; không coi receipt mới là document nghiệp vụ mới.
- `payload` bắt đầu là root object theo contract ví dụ; nếu ứng dụng nhận **top-level array** hợp lệ, phải đổi rule/schema thay vì hack thêm object bọc và làm sai depth.
- `decompressed_bytes=NULL` nghĩa là chưa đo được hoặc không đến giai đoạn giải nén; không tự coi là 0. Có thể thêm `byte_measurement_state` riêng để phân biệt rõ `NOT_APPLICABLE` và `CHECK_ERROR`.
- Ràng buộc DB không đủ ngăn ingest một JSONB khổng lồ trước khi CHECK; giới hạn phải ở **streaming intake/parser**.
- Trong production cần versioned business key, cross-table tenant consistency, retention/ACL, expected-source registry và immutable snapshots.

### 9.2. Registry giới hạn cấu trúc theo asset/usage

~~~sql
CREATE TABLE dq_hierarchy_rule_limits (
    rule_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    intended_usage TEXT NOT NULL,
    source_contract_version TEXT NOT NULL,
    path_expression TEXT NOT NULL,
    metric_name TEXT NOT NULL CHECK (
        metric_name IN (
            'DIRECT_ARRAY_LENGTH',
            'OBJECT_PROPERTY_COUNT',
            'TOTAL_NODE_COUNT',
            'MAX_NODE_DEPTH',
            'STRING_UTF8_BYTES'
        )
    ),
    min_inclusive BIGINT CHECK (
        min_inclusive IS NULL OR min_inclusive >= 0
    ),
    max_inclusive BIGINT CHECK (
        max_inclusive IS NULL OR max_inclusive >= 0
    ),
    applicability_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    on_fail TEXT NOT NULL CHECK (
        on_fail IN ('WARN', 'REJECT', 'QUARANTINE')
    ),
    mandatory BOOLEAN NOT NULL,
    PRIMARY KEY (rule_id, policy_version),
    CHECK (
        min_inclusive IS NULL
        OR max_inclusive IS NULL
        OR min_inclusive <= max_inclusive
    )
);
~~~

`path_expression` cần **ngữ nghĩa và version** được chuẩn hóa: `$.groups[*].members` chỉ là mô tả pattern, không tự nói liệu SQL phải kiểm từng array hay tổng. Production nên thêm `evaluation_scope='PER_INSTANCE'|'AGGREGATE'`, null/presence policy, declared node type và owner/approval.

### 9.3. Measurement và quyết định là hai bảng khác nhau

~~~sql
CREATE TABLE dq_hierarchy_measurements (
    evaluation_id TEXT NOT NULL,
    document_snapshot_id TEXT NOT NULL
        REFERENCES dq_hierarchy_documents(document_snapshot_id),
    policy_version TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    node_path TEXT NOT NULL,
    measurement_state TEXT NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR',
            'NOT_EVALUATED'
        )
    ),
    observed_type TEXT,
    observed_value BIGINT,
    min_inclusive BIGINT,
    max_inclusive BIGINT,
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    reason_code TEXT,
    evidence_ref TEXT,
    measured_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        evaluation_id, rule_id, node_path
    ),
    CHECK (
        (
            measurement_state = 'COMPLETE'
            AND outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            measurement_state <> 'COMPLETE'
            AND outcome = 'UNKNOWN'
        )
    )
);
~~~

`node_path` có thể là JSON Pointer đã escape hoặc opaque instance reference; không dùng dấu `.` nối tùy tiện nếu field names có dấu chấm/slash. Một rule với wildcard có thể tạo **nhiều result rows**, mỗi row cho một node instance. Khi violation được phát hiện sớm ở parser, có thể ghi **separate admission-limit finding** với `profile_complete=false` thay vì ép nó thành measurement COMPLETE cho toàn document.

## 10. PostgreSQL: kiểm cardinality tầng đầu tiên an toàn

### 10.1. Không gọi `jsonb_array_length` lên kiểu không phải array

~~~sql
SELECT
    d.document_snapshot_id,
    d.business_object_id,
    CASE
        WHEN NOT (d.payload ? 'groups')
            THEN 'MISSING_PROPERTY'
        WHEN jsonb_typeof(d.payload -> 'groups') = 'null'
            THEN 'EXPLICIT_NULL'
        WHEN jsonb_typeof(d.payload -> 'groups') <> 'array'
            THEN 'WRONG_TYPE'
        WHEN jsonb_array_length(d.payload -> 'groups') = 0
            THEN 'EMPTY_ARRAY'
        ELSE 'NONEMPTY_ARRAY'
    END AS groups_state,
    CASE
        WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
            THEN jsonb_array_length(d.payload -> 'groups')
        ELSE NULL
    END AS groups_direct_count
FROM dq_hierarchy_documents AS d;
~~~

**Không dùng `COALESCE(jsonb_array_length(...),0)`** cho wrong type/missing: nó vừa có thể phát lỗi SQL vừa gộp sai “chưa biết” thành “mảng rỗng”. Truy vấn dùng `jsonb_typeof` để guard, và tách `MISSING_PROPERTY` khỏi `EXPLICIT_NULL`.

### 10.2. Kiểm từng `groups[*].members`

~~~sql
WITH group_instances AS (
    SELECT
        d.document_snapshot_id,
        d.business_object_id,
        (g.group_index - 1)::BIGINT AS group_index_zero,
        g.group_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, group_index)
)
SELECT
    document_snapshot_id,
    business_object_id,
    '/groups/' || group_index_zero || '/members' AS node_path,
    CASE
        WHEN jsonb_typeof(group_node) <> 'object'
            THEN 'GROUP_NOT_OBJECT'
        WHEN NOT (group_node ? 'members')
            THEN 'MEMBERS_MISSING'
        WHEN jsonb_typeof(group_node -> 'members') <> 'array'
            THEN 'MEMBERS_WRONG_TYPE'
        WHEN jsonb_array_length(group_node -> 'members') = 0
            THEN 'MEMBERS_EMPTY'
        WHEN jsonb_array_length(group_node -> 'members') > 200
            THEN 'MEMBERS_TOO_MANY'
        ELSE 'PASS'
    END AS members_cardinality_state,
    CASE
        WHEN jsonb_typeof(group_node -> 'members') = 'array'
            THEN jsonb_array_length(group_node -> 'members')
        ELSE NULL
    END AS members_direct_count
FROM group_instances
ORDER BY document_snapshot_id, group_index_zero;
~~~

Trong ví dụ `R-1`, group A có `members=2` → PASS; group B có `members=0` → `MEMBERS_EMPTY` nếu min=1. **Điều kiện khác phải kiểm riêng**: nếu root `groups` sai kiểu, `CROSS JOIN LATERAL` trả 0 group instances, nên **không được suy root đã PASS**; phải kết hợp truy vấn 10.1 hoặc rule parser/validator root.

### 10.3. Sự khác nhau giữa `LEFT JOIN LATERAL` và `CROSS JOIN LATERAL`

~~~sql
WITH group_instances AS (
    SELECT
        d.document_snapshot_id,
        (g.idx - 1)::BIGINT AS group_index,
        g.group_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, idx)
)
SELECT
    g.document_snapshot_id, g.group_index,
    COUNT(m.member_node) AS actual_array_elements,
    COUNT(*) AS joined_rows_including_empty_parent
FROM group_instances AS g
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(g.group_node -> 'members') = 'array'
            THEN g.group_node -> 'members'
        ELSE '[]'::jsonb
    END
) AS m(member_node) ON TRUE
GROUP BY g.document_snapshot_id, g.group_index
ORDER BY g.document_snapshot_id, g.group_index;
~~~

Với nhóm B rỗng, `COUNT(m.member_node)=0` nhưng `COUNT(*)=1` vì `LEFT JOIN` vẫn giữ một row parent. **Báo business item count bằng `COUNT(*)` ở đây sẽ sai**.

Nếu group có `members:[null]` thì `m.member_node` là giá trị JSONB `null` (khác SQL NULL), nên `COUNT(m.member_node)=1`. Đây là **đúng về số phần tử cấu trúc**, nhưng không chứng minh một **member object hợp lệ**. Muốn số members hợp lệ phải thêm `jsonb_typeof(m.member_node)='object'` và rule field ID.

### 10.4. Kiểm uniqueness của member IDs không thay cardinality

~~~sql
WITH members AS (
    SELECT
        d.document_snapshot_id,
        g.pos - 1 AS group_index,
        m.member_node ->> 'id' AS member_id
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, pos)
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(g.group_node -> 'members') = 'array'
                THEN g.group_node -> 'members'
            ELSE '[]'::jsonb
        END
    ) AS m(member_node)
)
SELECT
    document_snapshot_id, group_index, member_id,
    COUNT(*) AS repeated_member_occurrences
FROM members
WHERE member_id IS NOT NULL
GROUP BY document_snapshot_id, group_index, member_id
HAVING COUNT(*) > 1;
~~~

Tập member IDs có duplicate là một phép đo **uniqueness theo nhóm**. Những phần tử thiếu `id` hoặc sai kiểu bị lọc ở truy vấn này, nên **phải có rule completeness/type riêng**; không trả 0 duplicate rồi cho rằng mọi member đều hợp lệ.

## 11. PostgreSQL: đi toàn cây JSONB theo cách lặp ở SQL

### 11.1. Recursive CTE để nhìn nodes, depth và đường dẫn

Truy vấn sau chỉ nên chạy trên **documents đã qua giới hạn ingest**. Nó tạo một row cho mỗi node mà traversal đi tới, với `depth=0` tại root và `path_parts` là một mảng text của các bước:

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        ARRAY[]::TEXT[] AS path_parts,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'

    UNION ALL

    SELECT
        w.document_snapshot_id,
        w.path_parts || child.path_piece,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT
            entry.key AS path_piece,
            entry.value AS child_node
        FROM jsonb_each(
            CASE
                WHEN jsonb_typeof(w.node) = 'object'
                    THEN w.node
                ELSE '{}'::jsonb
            END
        ) AS entry(key, value)

        UNION ALL

        SELECT
            (arr.ordinality - 1)::TEXT AS path_piece,
            arr.value AS child_node
        FROM jsonb_array_elements(
            CASE
                WHEN jsonb_typeof(w.node) = 'array'
                    THEN w.node
                ELSE '[]'::jsonb
            END
        ) WITH ORDINALITY AS arr(value, ordinality)
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    document_snapshot_id,
    path_parts,
    node_depth,
    jsonb_typeof(node) AS node_type,
    CASE
        WHEN jsonb_typeof(node) = 'array'
            THEN jsonb_array_length(node)
        ELSE NULL
    END AS array_direct_length
FROM walk
ORDER BY node_depth, path_parts;
~~~

**Quy tắc đọc kết quả:** `path_parts=ARRAY[]::text[]` là root; `{groups,0,members,1,id}` chỉ vào scalar `U2` có depth 5. Mảng `path_parts` chưa phải RFC 6901 JSON Pointer. Nếu field chứa `/` hoặc `~`, cần escape `~ → ~0` và `/ → ~1` khi hiển thị pointer; không nối chuỗi đường dẫn bằng dấu chấm rồi coi là định danh tuyệt đối.

**Không coi depth cap 30 là kết quả max depth toàn document.** `WHERE w.node_depth<30` chỉ cắt traversal; nếu một node ở depth30 còn con, profile bị **truncated**. Với dữ liệu rất rộng, recursive CTE vẫn tạo nhiều rows trước khi kịp kiểm limit; nó **không** là tuyến chống denial-of-service. Bắt buộc dùng parser-side caps và các giới hạn SQL runtime phù hợp.

### 11.2. Tổng hợp node count và độ sâu, có cờ incomplete

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'
    UNION ALL
    SELECT
        w.document_snapshot_id,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT value AS child_node
        FROM jsonb_each(
            CASE WHEN jsonb_typeof(w.node) = 'object'
                THEN w.node ELSE '{}'::jsonb END
        )
        UNION ALL
        SELECT value AS child_node
        FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(w.node) = 'array'
                THEN w.node ELSE '[]'::jsonb END
        )
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    document_snapshot_id,
    COUNT(*) AS visited_node_count,
    MAX(node_depth) AS visited_max_node_depth,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) = 'object'
    ) AS visited_object_nodes,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) = 'array'
    ) AS visited_array_nodes,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) NOT IN ('object', 'array')
    ) AS visited_scalar_nodes,
    MAX(
        CASE WHEN jsonb_typeof(node) = 'array'
            THEN jsonb_array_length(node) END
    ) AS visited_max_array_length,
    BOOL_OR(
        node_depth = 30
        AND (
            (jsonb_typeof(node) = 'array'
             AND node <> '[]'::jsonb)
            OR
            (jsonb_typeof(node) = 'object'
             AND node <> '{}'::jsonb)
        )
    ) AS traversal_cutoff_has_children
FROM walk
GROUP BY document_snapshot_id;
~~~

Nếu `traversal_cutoff_has_children=TRUE` thì **visited_node_count không phải total nodes** và `visited_max_node_depth` không phải độ sâu lớn nhất thực. Nếu là FALSE, traversal trong ví dụ không bị cắt vì depth cap, nhưng vẫn phải bảo đảm source snapshot ổn định và query hoàn tất không lỗi. Với document rỗng/không có row, aggregate có thể không có kết quả; không gán số 0 mặc định cho một source chưa được quan sát.

### 11.3. Đo số thuộc tính trực tiếp trên mỗi object node

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        ARRAY[]::TEXT[] AS path_parts,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'
    UNION ALL
    SELECT
        w.document_snapshot_id,
        w.path_parts || child.path_piece,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT key AS path_piece, value AS child_node
        FROM jsonb_each(
            CASE WHEN jsonb_typeof(w.node) = 'object'
                THEN w.node ELSE '{}'::jsonb END
        )
        UNION ALL
        SELECT (ordinality - 1)::TEXT, value
        FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(w.node) = 'array'
                THEN w.node ELSE '[]'::jsonb END
        ) WITH ORDINALITY AS a(value, ordinality)
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    w.document_snapshot_id,
    w.path_parts,
    w.node_depth,
    COUNT(k.key) AS object_direct_properties
FROM walk AS w
LEFT JOIN LATERAL jsonb_each(
    CASE WHEN jsonb_typeof(w.node) = 'object'
        THEN w.node ELSE '{}'::jsonb END
) AS k(key, value) ON TRUE
WHERE jsonb_typeof(w.node) = 'object'
GROUP BY
    w.document_snapshot_id, w.path_parts, w.node_depth
ORDER BY object_direct_properties DESC, path_parts;
~~~

Với JSONB, `COUNT(k.key)` là **số keys duy nhất đã giữ sau parse**, không phải số lần xuất hiện key trong raw JSON. Duplicate-key detection phải làm ở parser. Nếu muốn tính trung bình branch factor, dùng cùng grain **object instance** hoặc **array instance**; không lấy tổng nodes chia sai đơn vị.

### 11.4. Giới hạn chi phí SQL profiling

- Chỉ xử lý **mẫu documents đã admission-check**, không chạy recursive CTE trên toàn bộ raw untrusted payloads.
- Dùng `statement_timeout`, size/window caps, phân lô và giám sát `work_mem`, CPU, rows produced; cấu hình phải do vận hành phê duyệt.
- Nếu query bị timeout, ghi `CHECK_ERROR`; không coi partial rows là kết quả cuối.
- Nếu đã **biết chắc** một vi phạm tại depth cap nhưng profile chưa đủ, lưu violation evidence cùng `profile_complete=false`.
- Một query `LIMIT 100` đặt sau recursive CTE **không bảo đảm** đã giảm chi phí tất cả bước trước nó; dùng parser/tree walker có budget trước và phân lô.

## 12. PostgreSQL: kích thước raw, JSONB và phân bố

### 12.1. So số byte đầu vào mà không bịa khi số đo vắng mặt

~~~sql
SELECT
    receipt_id,
    tenant_id, source_system,
    content_encoding,
    wire_bytes,
    decompressed_bytes,
    CASE
        WHEN wire_bytes > 1048576
            THEN 'WIRE_LIMIT_EXCEEDED'
        WHEN decompressed_bytes IS NULL
            THEN 'DECOMPRESSED_SIZE_UNKNOWN'
        WHEN decompressed_bytes > 4194304
            THEN 'UNCOMPRESSED_LIMIT_EXCEEDED'
        ELSE 'BYTE_LIMIT_PASS'
    END AS byte_limit_state,
    CASE
        WHEN decompressed_bytes IS NOT NULL
         AND wire_bytes > 0
            THEN ROUND(
                decompressed_bytes::NUMERIC
                / wire_bytes::NUMERIC, 2
            )
        ELSE NULL
    END AS observed_expansion_ratio
FROM dq_hierarchy_receipts;
~~~

`wire_bytes=0` hoặc `decompressed_bytes=NULL` cần lý giải theo content encoding/intake state. Không tự coi division by zero là ratio 0. Một tỷ lệ giải nén cao có thể là dấu hiệu cần giám sát, **không tự xác nhận tấn công**; một payload có ratio nhỏ vẫn có thể vượt absolute size cap.

### 12.2. So số byte JSONB tái serialization nhưng không trộn với wire size

~~~sql
SELECT
    d.document_snapshot_id,
    r.wire_bytes,
    r.decompressed_bytes,
    octet_length(
        convert_to(d.payload::TEXT, 'UTF8')
    ) AS jsonb_reserialized_utf8_bytes,
    pg_column_size(d.payload) AS jsonb_datum_storage_bytes
FROM dq_hierarchy_documents AS d
JOIN dq_hierarchy_receipts AS r
  ON r.receipt_id = d.receipt_id;
~~~

**Không có cột nào ở đây là “RAM để parse”**. `jsonb_reserialized_utf8_bytes` là độ dài dạng JSONB chuyển lại thành text; `pg_column_size` phản ánh kích thước lưu trữ của datum trong bối cảnh PostgreSQL, không phải số byte raw input. Một input có duplicate keys hoặc whitespace nhiều có thể có raw bytes lớn hơn JSONB reserialization.

### 12.3. Data profiling theo nguồn và kỳ

~~~sql
SELECT
    tenant_id, source_system,
    (received_at AT TIME ZONE
        'Asia/Ho_Chi_Minh')::DATE AS receipt_date,
    COUNT(*) AS physical_receipts,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'PARSED'
    ) AS parsed_receipts,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'LIMIT_BLOCKED'
    ) AS blocked_by_admission_limits,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'CHECK_ERROR'
    ) AS technical_check_errors,
    MAX(wire_bytes) AS max_wire_bytes,
    ROUND(AVG(wire_bytes)::NUMERIC, 0)
        AS avg_wire_bytes,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY wire_bytes
    ) AS p95_wire_bytes,
    MAX(decompressed_bytes)
        AS max_decompressed_bytes
FROM dq_hierarchy_receipts
GROUP BY tenant_id, source_system, receipt_date
ORDER BY tenant_id, source_system, receipt_date;
~~~

Đây là **physical receipt profiling theo ngày nhận**, không phải số business documents hoàn tất trong ngày nghiệp vụ. Một retry có thể có receipt mới, còn source missing hoàn toàn sẽ không xuất hiện trong truy vấn này. Để kết luận completeness theo nguồn phải **LEFT JOIN registry/expected source manifest**, không chỉ `GROUP BY` trên dữ liệu đã thấy.

### 12.4. Ngưỡng học thuật không được triển khai thành hard-code cố định

Các số `1048576` và `4194304` chỉ là `1 MiB` và `4 MiB` trong ví dụ. Production nên đọc **policy version/asset/tenant/source/context** có phê duyệt, ghi rule ID và giá trị ngưỡng trong evidence. Khi nâng giới hạn, cần benchmark capacity và theo dõi lỗi/hậu quả; không dùng thay đổi policy để che dữ liệu nguồn bất thường.

## 13. Java 17+: đếm byte và phân tích JSON theo luồng trước khi tạo cây

**Java SE 17 không cung cấp một JSON parser tổng quát trong thư viện chuẩn**. Ví dụ sử dụng **Jackson Core 2.15+** cho token streaming (đảm bảo dùng một phiên bản thư viện thực tế đã được kiểm thử và cập nhật bảo mật) và Java standard library cho giới hạn byte. Đây là mã minh họa kiến trúc; tổ chức build/dependencies, logging, metrics và error handlers phải bổ sung trong ứng dụng thực tế.

### 13.1. InputStream có hard limit theo số byte thực đọc

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class HardByteLimitInputStream
        extends FilterInputStream {
    private final long maxBytes;
    private long bytesRead;

    public HardByteLimitInputStream(
            InputStream source, long maxBytes) {
        super(Objects.requireNonNull(source));
        if (maxBytes <= 0 || maxBytes == Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "A positive finite byte cap is required");
        }
        this.maxBytes = maxBytes;
    }

    public long bytesRead() {
        return bytesRead;
    }

    @Override
    public int read() throws IOException {
        int next = in.read();
        if (next == -1) return -1;
        if (bytesRead >= maxBytes) {
            throw new IOException(
                    "BYTE_LIMIT_EXCEEDED:" + maxBytes);
        }
        bytesRead++;
        return next;
    }

    @Override
    public int read(byte[] b, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (len == 0) return 0;

        // Cho phép đọc 1 byte vượt giới hạn để phát hiện
        // payload có nhiều hơn maxBytes, rồi báo lỗi ngay.
        long remainingPlusOne =
                (maxBytes - bytesRead) + 1;
        int requested = (int) Math.min(
                (long) len, remainingPlusOne);
        int n = in.read(b, off, requested);
        if (n <= 0) return n;
        if (bytesRead + n > maxBytes) {
            throw new IOException(
                    "BYTE_LIMIT_EXCEEDED:" + maxBytes);
        }
        bytesRead += n;
        return n;
    }

    // Không cho skip bypass phép đếm.
    @Override
    public long skip(long n) throws IOException {
        if (n <= 0) return 0;
        long skipped = 0;
        byte[] buffer = new byte[4096];
        while (skipped < n) {
            int count = (int) Math.min(
                    (long) buffer.length, n - skipped);
            int received = read(buffer, 0, count);
            if (received < 0) break;
            if (received == 0) break;
            skipped += received;
        }
        return skipped;
    }

    // Reset có thể quay lại byte cũ và phá bộ đếm.
    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public void mark(int readlimit) {
        // Không cho mark/reset trên reader có limit.
    }

    @Override
    public void reset() throws IOException {
        throw new IOException(
                "mark/reset disabled on limited stream");
    }
}
~~~

**Cách hoạt động:** nếu cap là 100 byte và stream có đúng 100 byte, việc đọc tới EOF trả `-1` và **PASS**. Nếu có byte thứ 101, wrapper báo `BYTE_LIMIT_EXCEEDED`. Không dùng `InputStream.available()` làm kích thước toàn payload; nó không mang ý nghĩa đó.

**Ranh giới bảo đảm:** wrapper kiểm **byte thực đọc qua chính wrapper**. Nếu một thành phần khác đọc nguồn trực tiếp, hoặc dữ liệu đã được giải nén/cấp phát trước khi đi qua wrapper, nó **không còn bảo vệ giai đoạn ấy**. Đặt wrapper ở **đúng lớp** trước/ sau decompressor; gateway có thể còn giới hạn request framing, connection time và memory khác.

### 13.2. Parser streaming có giới hạn token/container

Ví dụ này dùng `HardByteLimitInputStream` ở hai phía `GZIPInputStream`, đồng thời đếm **nodes** và **số phần tử trực tiếp** trong object/array mà không tạo object tree. Đường dẫn chi tiết của từng finding có thể gắn từ parsing context trong implementation thực tế.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadConstraints;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.zip.GZIPInputStream;

public final class StreamingJsonAdmission {
    private StreamingJsonAdmission() {}

    private static final long MAX_WIRE_BYTES =
            1L * 1024 * 1024;
    private static final long MAX_DECODED_BYTES =
            4L * 1024 * 1024;
    private static final long MAX_NODE_COUNT = 50_000;
    private static final int MAX_NODE_DEPTH = 20;
    private static final int MAX_ARRAY_ENTRIES = 10_000;
    private static final int MAX_OBJECT_FIELDS = 500;

    private static final class Frame {
        final boolean array;
        int directCount;

        Frame(boolean array) {
            this.array = array;
        }
    }

    public record Result(
            long wireBytes,
            long decodedBytes,
            long totalNodes,
            int maxNodeDepth,
            int maxArrayLength,
            int maxObjectProperties) {}

    private static IOException limitFailure(String reason) {
        return new IOException("JSON_LIMIT_FAIL:" + reason);
    }

    public static Result scan(
            InputStream source, boolean gzipped)
            throws IOException {

        JsonFactory factory = JsonFactory.builder()
                .streamReadConstraints(
                    StreamReadConstraints.builder()
                        // Parser nesting tính số containers mở,
                        // KHÔNG phải node depth (root=0).
                        .maxNestingDepth(MAX_NODE_DEPTH + 1)
                        .maxStringLength(16_384)
                        .maxNumberLength(64)
                        .build())
                .build();

        try (
            HardByteLimitInputStream wire =
                new HardByteLimitInputStream(
                    source, MAX_WIRE_BYTES);
            InputStream expanded = gzipped
                    ? new GZIPInputStream(wire)
                    : wire;
            HardByteLimitInputStream decoded =
                new HardByteLimitInputStream(
                    expanded, MAX_DECODED_BYTES);
            JsonParser parser = factory.createParser(decoded)
        ) {
            parser.enable(
                JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

            Deque<Frame> active = new ArrayDeque<>();
            long nodes = 0;
            int maxDepth = 0;
            int maxArray = 0;
            int maxObjectFields = 0;
            int roots = 0;

            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.FIELD_NAME) {
                    Frame frame = active.peek();
                    if (frame == null || frame.array) {
                        throw new IOException(
                                "FIELD_OUTSIDE_OBJECT");
                    }
                    if (++frame.directCount
                            > MAX_OBJECT_FIELDS) {
                        throw limitFailure("OBJECT_WIDTH");
                    }
                    maxObjectFields = Math.max(
                            maxObjectFields,
                            frame.directCount);
                    continue;
                }

                if (token == JsonToken.END_OBJECT
                        || token == JsonToken.END_ARRAY) {
                    if (active.isEmpty()) {
                        throw new IOException(
                                "UNBALANCED_JSON_STRUCTURE");
                    }
                    Frame closed = active.pop();
                    if ((token == JsonToken.END_ARRAY)
                            != closed.array) {
                        throw new IOException(
                                "UNBALANCED_CONTAINER_KIND");
                    }
                    continue;
                }

                boolean startsObject =
                        token == JsonToken.START_OBJECT;
                boolean startsArray =
                        token == JsonToken.START_ARRAY;
                boolean isNode = startsObject
                        || startsArray
                        || token.isScalarValue();
                if (!isNode) {
                    throw new IOException(
                            "UNEXPECTED_JSON_TOKEN");
                }

                int depth = active.size();
                if (depth > MAX_NODE_DEPTH) {
                    throw limitFailure("NODE_DEPTH");
                }
                maxDepth = Math.max(maxDepth, depth);

                if (active.isEmpty()) {
                    if (++roots > 1) {
                        throw new IOException(
                                "MULTIPLE_TOP_LEVEL_VALUES");
                    }
                    if (!startsObject) {
                        throw new IOException(
                                "EXPECTED_ROOT_OBJECT");
                    }
                } else if (active.peek().array) {
                    Frame array = active.peek();
                    if (++array.directCount
                            > MAX_ARRAY_ENTRIES) {
                        throw limitFailure("ARRAY_WIDTH");
                    }
                    maxArray = Math.max(
                            maxArray, array.directCount);
                }

                nodes = Math.addExact(nodes, 1L);
                if (nodes > MAX_NODE_COUNT) {
                    throw limitFailure("NODE_COUNT");
                }

                if (startsObject || startsArray) {
                    active.push(new Frame(startsArray));
                }
            }

            if (roots != 1 || !active.isEmpty()) {
                throw new IOException("INCOMPLETE_JSON");
            }

            return new Result(
                    wire.bytesRead(),
                    decoded.bytesRead(),
                    nodes, maxDepth,
                    maxArray, maxObjectFields);
        }
    }
}
~~~

### 13.3. Những giới hạn trong ví dụ streaming

1. **Root contract** của code là JSON object; nếu asset chấp nhận top-level array, cần thay check root theo source contract và cập nhật độ sâu/metrics tương ứng.
2. Jackson `maxNestingDepth` là giới hạn parser theo **container nesting**; phần đếm `depth=active.size()` là **node depth root 0**. Chúng không có cùng đơn vị; test chính xác các mốc biên.
3. `maxStringLength` trong Jackson có semantics **độ dài chuỗi theo API/phiên bản thư viện**, không tự là “UTF-8 bytes của string”. Muốn chặn `max_string_utf8_bytes` phải thêm phép đo có giới hạn phù hợp (chú ý tránh materialize string lớn trước limit); có thể kết hợp parser token cap và postparse bounded check.
4. `nodes` tính **object, array và scalar nodes**, **không tính token FIELD_NAME thành một node**. Object width đếm FIELD_NAME; array width đếm mỗi value/container element.
5. Phát hiện duplicate keys được bật bằng `STRICT_DUPLICATE_DETECTION`. Hành vi chi tiết và cấu hình thư viện phải được kiểm ở phiên bản triển khai.
6. Nếu parser phát lỗi giữa chừng, **không có Result profile hoàn chỉnh**. Tầng gọi phải lưu `FAIL/ERROR` với reason, byte counters đã đọc (nếu đo được), raw provenance và `profile_complete=false`. Không lưu default zero counts làm PASS.
7. Một payload **chưa parse xong** vì timeout/dependency khác có thể là `CHECK_ERROR`; một limit vượt đã quan sát được là **confirmed limit breach**. Phân loại nguyên nhân trước khi tạo rule outcome.
8. Ví dụ `scan` chỉ quan sát input mà caller cung cấp; không tự lưu raw archive, không kiểm identity/ACL, không gửi Kafka hoặc DB, không bảo đảm transaction với offset. Các bước đó thuộc pipeline intake.
9. Nếu hai streams `wire` và `expanded` trùng nhau khi `gzipped=false`, đóng nhiều lần đối tượng stream qua try-with-resources là chấp nhận được với `InputStream` chuẩn, nhưng implementation thật cần kiểm lifecycle của nguồn.
10. Thứ tự các caps, `MAX_*` và ngưỡng là **minh họa**. Mã cần test performance/fuzzing, cập nhật version thư viện và chuẩn hóa error mapping trước production.

### 13.4. Kiểm giai đoạn “chưa biết” và “đã vượt”

Ví dụ:

~~~text
Payload A:
  actual decompressed bytes = 4 MiB + 1
  parser scanner dừng đúng khi thấy byte vượt giới hạn
  observed_violation = DECOMPRESSED_BYTE_LIMIT
  full_profile_complete = false
  action = BLOCK / QUARANTINE (theo policy)

Payload B:
  decompressor bị timeout sau 2 MiB
  chưa có dấu hiệu vượt 4 MiB
  observed_violation = NONE_CONFIRMED
  measurement_state = CHECK_ERROR
  full_profile_complete = false
  action = HOLD / TECHNICAL_RETRY
~~~

Không biến cả hai thành `byte_limit_fail=true`; ngược lại **không thả A** chỉ vì scanner chưa đọc hết document.

## 14. Java 17+: duyệt cấu trúc cây theo cách lặp, không dùng đệ quy

Sau khi **parser/gateway đã admission-check**, hệ thống có thể có một tree biểu diễn bằng `Map<String,Object>`, `List<?>` và các scalar hợp lệ. Bài này minh họa bộ đo **không dùng recursion**, cho phép giới hạn node count, depth, width và string UTF-8 bytes khi traversing.

**Không hiểu lầm:** cây đã parse nghĩa là memory để chứa cây **đã được cấp phát**. Tree walker là lớp **structural DQ/profiling thứ hai**, không thay thế streaming parser limits ở phần 13.

### 14.1. Bộ kiểm JSON-like tree với explicit stack

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class HierarchyTreeInspector {
    private HierarchyTreeInspector() {}

    public record Limits(
            int maxNodeDepthRootZero,
            long maxNodes,
            int maxArrayElements,
            int maxObjectProperties,
            int maxStringUtf8Bytes) {
        public Limits {
            if (maxNodeDepthRootZero < 0
                    || maxNodes < 1
                    || maxArrayElements < 0
                    || maxObjectProperties < 0
                    || maxStringUtf8Bytes < 0) {
                throw new IllegalArgumentException(
                        "Invalid structural limits");
            }
        }
    }

    public record Finding(
            String reasonCode,
            String jsonPointer,
            long observed,
            long limit) {}

    public record Inspection(
            boolean fullProfileComplete,
            long visitedNodeCount,
            int maxVisitedNodeDepth,
            long directArrayElementsVisited,
            int maxArrayWidthSeen,
            int maxObjectWidthSeen,
            List<Finding> findings) {
        public boolean structurallyWithinLimits() {
            return fullProfileComplete
                    && findings.isEmpty();
        }
    }

    private record Frame(
            Object node,
            int depth,
            String pointer) {}

    private static String escapePointer(String key) {
        return key.replace("~", "~0").replace("/", "~1");
    }

    private static Inspection violation(
            long nodes, int depth, long arrayElements,
            int maxArray, int maxObject, String reason,
            String pointer, long observed, long limit) {
        return new Inspection(
                false, nodes, depth, arrayElements,
                maxArray, maxObject,
                List.of(new Finding(
                        reason, pointer, observed, limit)));
    }

    public static Inspection inspect(
            Object root, Limits limits) {
        Objects.requireNonNull(limits);

        Deque<Frame> work = new ArrayDeque<>();
        work.push(new Frame(root, 0, ""));

        long nodes = 0;
        long arrayElements = 0;
        int maxDepth = 0;
        int maxArrayWidth = 0;
        int maxObjectWidth = 0;

        while (!work.isEmpty()) {
            Frame frame = work.pop();
            nodes = Math.addExact(nodes, 1);
            maxDepth = Math.max(maxDepth, frame.depth());

            if (nodes > limits.maxNodes()) {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "MAX_NODE_COUNT", frame.pointer(),
                        nodes, limits.maxNodes());
            }
            if (frame.depth()
                    > limits.maxNodeDepthRootZero()) {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "MAX_NODE_DEPTH", frame.pointer(),
                        frame.depth(),
                        limits.maxNodeDepthRootZero());
            }

            Object value = frame.node();
            if (value instanceof Map<?, ?> object) {
                int width = object.size();
                maxObjectWidth = Math.max(
                        maxObjectWidth, width);
                if (width > limits.maxObjectProperties()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_OBJECT_PROPERTIES",
                            frame.pointer(), width,
                            limits.maxObjectProperties());
                }

                // Width đã nằm trong cap; sort để first
                // finding path ổn định hơn giữa các runs.
                List<Map.Entry<?, ?>> entries =
                        new ArrayList<>(object.entrySet());
                for (Map.Entry<?, ?> entry : entries) {
                    if (!(entry.getKey() instanceof String)) {
                        return violation(
                                nodes, maxDepth, arrayElements,
                                maxArrayWidth, maxObjectWidth,
                                "NON_JSON_OBJECT_KEY",
                                frame.pointer(), 1, 0);
                    }
                }
                entries.sort(
                        Comparator.comparing(
                                e -> (String) e.getKey()));
                for (int i = entries.size() - 1; i >= 0; i--) {
                    Map.Entry<?, ?> entry = entries.get(i);
                    String escaped = escapePointer(
                            (String) entry.getKey());
                    work.push(new Frame(
                            entry.getValue(), frame.depth() + 1,
                            frame.pointer() + "/" + escaped));
                }
            } else if (value instanceof List<?> array) {
                int width = array.size();
                maxArrayWidth = Math.max(maxArrayWidth, width);
                if (width > limits.maxArrayElements()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_ARRAY_ELEMENTS",
                            frame.pointer(), width,
                            limits.maxArrayElements());
                }
                arrayElements = Math.addExact(
                        arrayElements, width);
                for (int i = width - 1; i >= 0; i--) {
                    work.push(new Frame(
                            array.get(i), frame.depth() + 1,
                            frame.pointer() + "/" + i));
                }
            } else if (value instanceof String str) {
                int utf8Bytes = str.getBytes(
                        StandardCharsets.UTF_8).length;
                if (utf8Bytes > limits.maxStringUtf8Bytes()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_STRING_UTF8_BYTES",
                            frame.pointer(), utf8Bytes,
                            limits.maxStringUtf8Bytes());
                }
            } else if (
                    value == null
                    || value instanceof Number
                    || value instanceof Boolean) {
                // JSON scalar.
            } else {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "UNSUPPORTED_PARSED_NODE_TYPE",
                        frame.pointer(), 1, 0);
            }
        }

        return new Inspection(
                true, nodes, maxDepth,
                arrayElements, maxArrayWidth,
                maxObjectWidth, List.of());
    }
}
~~~

### 14.2. Đọc kết quả và không gọi profile bị cắt là profile đầy đủ

- Nếu không vi phạm, `fullProfileComplete=true`, tổng nodes, max depth và direct array elements phản ánh **toàn bộ tree được đưa vào**.
- Nếu vi phạm, code **fail fast** và `fullProfileComplete=false`. `visitedNodeCount` là số nodes đã thăm **trước khi dừng**, không được ghi thành `total_node_count` cuối cùng.
- `MAX_ARRAY_ELEMENTS` trả chiều rộng mảng vượt limit **trước khi duyệt descendants**, hữu ích để chặn CPU/memory phía sau.
- `MAX_NODE_DEPTH` của code đo **mọi node từ root depth0**, kể cả scalar; khác parser container nesting limit.
- `maxStringUtf8Bytes` đo byte trên **giá trị string đã parse**, không phải độ dài raw JSON escaped string. Chuỗi quá lớn phải bị parser chặn trước khi cấp phát; `getBytes` có thể tạo bản sao khi đo.
- Root có thể là bất kỳ Java object trong method này; áp type root object/array theo source contract **trước hoặc trong một rule riêng**.
- Một tree do JSON parser tạo ra không có cycle; nếu gọi method bằng Java object graph tự dựng có **cycle/reused container references**, loop có thể lặp cho tới limit (chặn bằng ngân sách). Nếu cần hỗ trợ graphs có tham chiếu, dùng visited-set và quy ước đếm node occurrences vs distinct entities.
- `NON_JSON_OBJECT_KEY` là **lỗi representation/input context** khi caller đưa vào `Map` không chuẩn JSON; không tự gọi nguồn JSON invalid nếu lỗi nằm ở adapter.
- Numeric lexical length, duplicate JSON keys, byte wire và decompression **không thể khôi phục** từ Map/List đã parse; xử lý ở parser/admission.

### 14.3. Kiểm thử trên cây ví dụ R-1

~~~java
// Đặt bên trong method hoặc test cùng package.
import java.util.List;
import java.util.Map;

Object tree = Map.of(
    "id", "R-1",
    "groups", List.of(
        Map.of(
            "name", "A",
            "members", List.of(
                Map.of("id", "U1"),
                Map.of("id", "U2"))),
        Map.of(
            "name", "B",
            "members", List.of())),
    "metadata", Map.of(
        "tags", List.of("x", "y"))
);

HierarchyTreeInspector.Limits limits =
    new HierarchyTreeInspector.Limits(
        5, 17, 2, 3, 100);

HierarchyTreeInspector.Inspection report =
    HierarchyTreeInspector.inspect(tree, limits);

// Kết quả kỳ vọng:
// fullProfileComplete     = true
// visitedNodeCount        = 17
// maxVisitedNodeDepth     = 5
// directArrayElements     = 6
// maxArrayWidthSeen       = 2
// maxObjectWidthSeen      = 3
// structurallyWithinLimits = true

// Nếu business rule groups[*].members min=1,
// R-1 VẪN fail vì group B rỗng. Tree limits PASS
// không thay thế per-path business cardinality.
~~~

Trong file Java thực tế, đặt `import` ở đầu file, và phần gọi code trong `main` hoặc test method; không đặt `import` giữa một method. Đoạn minh họa chỉ trình bày **cách gọi và kết quả mong đợi**, không khẳng định đã chạy biên dịch trong môi trường của người học.

### 14.4. Test lề các ngưỡng

| Test | Policy | Input | Kết quả |
| --- | --- | --- | --- |
| `depth=5` | max depth 5. | Leaf ở depth5. | PASS. |
| `depth=6` | max depth 5. | Leaf ở depth6. | MAX_NODE_DEPTH. |
| `nodes=17` | max nodes 17. | Cây R-1. | PASS. |
| `nodes=18` | max nodes 17. | Thêm `note` scalar vào group B (width vẫn trong cap). | MAX_NODE_COUNT. |
| `array_len=2` | max 2. | `members=["U1","U2"]`. | PASS. |
| `array_len=3` | max 2. | Thêm `"U3"`. | MAX_ARRAY_ELEMENTS. |
| `object_props=3` | max 3. | Root R-1. | PASS. |
| `object_props=4` | max 3. | Thêm root field `notes`. | MAX_OBJECT_PROPERTIES. |
| `string_bytes=3` | max 3 bytes. | `"abc"`. | PASS. |
| `string_bytes=4` | max 3 bytes. | `"Đab"` (2+1+1 bytes). | MAX_STRING_UTF8_BYTES. |

**Ghi chú quan trọng:** trong UTF-8, `"Đa"` gồm `Đ` (2 bytes) và `a` (1 byte) → **3 bytes**, nên PASS với limit 3; thêm `b` tạo `"Đab"` → **4 bytes**, nên FAIL khi max=3. Luôn kiểm byte thật, không suy theo số ký tự hoặc `String.length()`.

## 15. Quy trình kiểm soát và định tuyến trong pipeline

### 15.1. Sơ đồ từ raw bytes đến quyết định

~~~mermaid
flowchart TD
    A[Nhận payload với tenant/source identity] --> B[Đo byte thực, chặn wire limit]
    B --> C{Wire size hợp lệ?}
    C -->|Vượt| D[LIMIT_FAIL + raw/provenance evidence]
    C -->|Đạt| E[Giải nén có byte/rate caps và timeout]
    E --> F{Giải nén được và trong cap?}
    F -->|Vượt size| D
    F -->|Timeout/error| G[CHECK_ERROR: technical hold]
    F -->|Đạt| H[Streaming parser: limits, duplicate keys, token count]
    H --> I{Parser / structural admission?}
    I -->|Malformed/confirmed limit| J[REJECT hoặc QUARANTINE có evidence]
    I -->|Checker outage| G
    I -->|Đạt| K[Snapshot JSON/tree và per-path cardinality rules]
    K --> L{Mandatory structural rules hoàn tất?}
    L -->|PENDING/CHECK_ERROR| G
    L -->|FAIL| J
    L -->|PASS| M[Business validity/accuracy/consistency/uniqueness/timeliness]
    M --> N{Product/record gates đạt?}
    N -->|Không| J
    N -->|Có| O[Curated staging + audit]
    O --> P[Source/Batch/Stream release gate]
    P --> Q{Nguồn, policy, quyền và snapshot đủ?}
    Q -->|Có| R[Publish một version có kiểm soát]
    Q -->|Không| S[HOLD, không mặc định PASS]
    D --> T[Quarantine/case store, không để mất raw nếu policy yêu cầu]
    J --> T
    G --> U[Retry giới hạn hoặc incident]
    U --> V[Re-evaluate version mới]
    T --> V
    V --> K
~~~

Sơ đồ là **mẫu quyết định**: có thể dùng Kafka transaction hoặc DB intake/outbox, nhưng **không commit source offset** trước khi đã có trạng thái bền vững theo reliability contract. Nếu raw archive đang lỗi, không được đánh dấu “đã cách ly an toàn” rồi xóa đường replay.

### 15.2. Bằng chứng khi parser dừng sớm

Ví dụ payload vượt giới hạn 50.000 nodes khi scanner thấy node thứ 50.001:

~~~text
tenant/source              = A / ORDER_API
receipt_id                 = r-501
source_event_id/revision   = E-501 / 1 (nếu parse xác thực được)
raw_object_ref             = secure-ref:raw/r-501
raw_sha256_full            = UNKNOWN unless full raw archive verified
wire_bytes                 = 250000
decompressed_bytes         = 370000
max_nodes_policy           = 50000
visited_nodes_at_failure   = 50001
observed_breach            = MAX_NODE_COUNT
full_profile_complete      = false
max_node_depth_full        = UNKNOWN
decision                   = LIMIT_FAIL / QUARANTINE
policy_version             = HIER-DQ-v3
~~~

Không thêm `max_node_depth_full=0` vì traversal dừng trước khi biết. Có thể lưu `max_depth_observed_so_far` với chú thích **lower bound**, không được coi là đo cuối cùng.

### 15.3. Khi lỗi tầng parser chưa đủ kết luận nguyên nhân

| Quan sát | Có thể xác nhận? | Hành động |
| --- | --- | --- |
| Số byte thực nhận vượt hard cap. | Có, SIZE_LIMIT_EXCEEDED. | Chặn, lưu evidence tối thiểu và lý do. |
| Gzip stream bị hỏng CRC/truncated data. | Đã biết không giải nén hợp lệ; cần phân loại nguồn/transport. | Parse/transport error với raw ref, không bịa content cardinality. |
| JSON cú pháp sai sau khi giải nén đủ. | Có thể xác nhận syntax invalid theo parser/schema. | REJECT/technical quarantine theo contract. |
| Parser library crash do bug/outage. | Không chắc nguồn sai. | CHECK_ERROR/incident, không tính confirmed invalid tùy tiện. |
| SQL recursive CTE timeout. | Không có full profile từ SQL. | CHECK_ERROR, không ghi `nodes=0` hoặc depth PASS. |
| Parent reference chưa tới. | Structural limits có thể PASS, consistency PENDING. | Không release nếu mandatory reference chưa hoàn tất. |

### 15.4. Một document có thể PASS cấu trúc nhưng FAIL nghiệp vụ

~~~text
resource_admission = PASS
total_nodes = 100
max_depth = 5
items.length = 3
items[*].discounts.length <= 10

business_accuracy = FAIL (total_amount != sum(line_totals))
business_uniqueness = FAIL (duplicate payment_operation_id)

final_decision = QUARANTINE / REJECT per policy
~~~

**Structural PASS không tương đương DATA_QUALITY PASS**. Một document có kích thước nhỏ, depth thấp vẫn có thể không đủ, không chính xác, sai quan hệ hoặc trễ hạn.

## 16. Quy tắc theo trạng thái nghiệp vụ: đơn hàng nháp và đã thanh toán

### 16.1. Không áp cùng một minItems cho mọi đơn

Xét:

~~~json
{
  "order_id": "O-901",
  "status": "PAID",
  "fulfilment_type": "PHYSICAL",
  "items": [],
  "addresses": []
}
~~~

Với một policy minh họa:

- `items` phải là array và có **1–500 dòng** nếu `status=PAID`.
- `addresses` phải có **1–5 địa chỉ** khi `status=PAID` và `fulfilment_type=PHYSICAL`.
- Nếu `status=DRAFT`, cả hai mảng có thể rỗng.
- Nếu `status` không hợp lệ hoặc thiếu, **không được mặc định DRAFT** để tránh minItems.

### 16.2. Truy vấn SQL minh họa

~~~sql
WITH examined AS (
    SELECT
        document_snapshot_id,
        business_object_id,
        payload,
        payload ->> 'status' AS order_status,
        payload ->> 'fulfilment_type'
            AS fulfilment_type,
        jsonb_typeof(payload -> 'items')
            AS items_type,
        jsonb_typeof(payload -> 'addresses')
            AS addresses_type,
        CASE
            WHEN jsonb_typeof(payload -> 'items') = 'array'
                THEN jsonb_array_length(payload -> 'items')
            ELSE NULL
        END AS item_count,
        CASE
            WHEN jsonb_typeof(payload -> 'addresses') = 'array'
                THEN jsonb_array_length(
                    payload -> 'addresses'
                )
            ELSE NULL
        END AS address_count
    FROM dq_hierarchy_documents
)
SELECT
    document_snapshot_id, business_object_id,
    order_status, fulfilment_type,
    items_type, item_count,
    addresses_type, address_count,
    CASE
        WHEN order_status IS NULL
            THEN 'STATUS_MISSING_OR_NULL'
        WHEN order_status NOT IN ('DRAFT', 'PAID')
            THEN 'INVALID_ORDER_STATUS'
        WHEN items_type IS DISTINCT FROM 'array'
            THEN 'ITEMS_MISSING_NULL_OR_WRONG_TYPE'
        WHEN item_count > 500
            THEN 'ITEMS_ABOVE_MAX'
        WHEN order_status = 'PAID'
             AND item_count < 1
            THEN 'PAID_ORDER_NO_ITEMS'
        ELSE 'PASS'
    END AS items_rule_state,
    CASE
        WHEN fulfilment_type IS NULL
            THEN 'FULFILMENT_TYPE_MISSING'
        WHEN fulfilment_type NOT IN (
            'PHYSICAL', 'DIGITAL'
        ) THEN 'INVALID_FULFILMENT_TYPE'
        WHEN addresses_type IS DISTINCT FROM 'array'
            THEN 'ADDRESSES_MISSING_NULL_OR_WRONG_TYPE'
        WHEN address_count > 5
            THEN 'ADDRESSES_ABOVE_MAX'
        WHEN order_status = 'PAID'
         AND fulfilment_type = 'PHYSICAL'
         AND address_count < 1
            THEN 'PHYSICAL_PAID_NO_ADDRESS'
        ELSE 'PASS'
    END AS addresses_rule_state
FROM examined;
~~~

**Đọc thận trọng:** truy vấn trả **trạng thái sơ bộ cho từng nhóm**. Nếu `order_status` sai, `addresses_rule_state` có thể vẫn là PASS vì điều kiện cần địa chỉ chưa áp dụng; đó **không phải PASS toàn record**. Tầng decision phải kết hợp **tất cả mandatory rules** và không giải thích một PASS cục bộ là business document hợp lệ.

Thêm nữa, `items_type IS DISTINCT FROM 'array'` gom missing/null/wrong type thành một category để chặn nhanh. Nếu cần bằng chứng chi tiết, lưu result riêng theo `MISSING_PROPERTY`, `EXPLICIT_NULL` và `WRONG_TYPE` như phần 10.1.

### 16.3. Kiểm từng phần tử sau cardinality

Mảng có 10 items nhưng một item có `sku=null` hoặc `quantity=0` vẫn có thể làm order **không hợp lệ**, dù `minItems/maxItems` đạt. Để kiểm:

~~~sql
SELECT
    d.document_snapshot_id,
    i.ordinality - 1 AS item_index,
    jsonb_typeof(i.item_node) AS item_type,
    i.item_node ->> 'sku' AS sku,
    i.item_node ->> 'quantity' AS quantity_text,
    CASE
        WHEN jsonb_typeof(i.item_node) <> 'object'
            THEN 'ITEM_NOT_OBJECT'
        WHEN NOT (i.item_node ? 'sku')
            THEN 'SKU_MISSING'
        WHEN NULLIF(BTRIM(i.item_node ->> 'sku'), '') IS NULL
            THEN 'SKU_BLANK_OR_NULL'
        WHEN jsonb_typeof(i.item_node -> 'quantity') <> 'number'
            THEN 'QUANTITY_NOT_NUMBER'
        ELSE 'STRUCTURAL_FIELDS_PRESENT'
    END AS preliminary_item_state
FROM dq_hierarchy_documents AS d
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(d.payload -> 'items') = 'array'
            THEN d.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS i(item_node, ordinality);
~~~

`STRUCTURAL_FIELDS_PRESENT` **chưa chứng minh quantity là số nguyên dương**. Cần thêm rule dạng numeric không fractional, range/domain và tính nhất quán amount. Không chuyển dữ liệu do client cung cấp trực tiếp sang `::integer` trước khi guard type/range vì SQL cast có thể lỗi; dùng validator phù hợp và evidence chi tiết.

## 17. Phát hiện join fanout khi chuyển nested JSON sang bảng

### 17.1. Tại sao tổng số hàng sau explode có thể tăng đúng hoặc sai?

Giả sử một order có:

~~~text
items = 100 line objects
each item.discounts = 10 discounts
each item.taxes = 5 tax allocations
~~~

Nếu một query join **discounts và taxes đồng thời trên cùng item**:

\[
100 \times 10 \times 5 = 5.000\ \text{joined rows}.
\]

Nhưng số **order lines hợp lệ** vẫn là **100**, không phải 5.000. Một report `COUNT(*)` sau join có thể phóng đại dòng hàng, số tiền hoặc tỷ lệ vi phạm.

### 17.2. Một truy vấn cross-product có chủ ý để minh họa

~~~sql
WITH items AS (
    SELECT
        d.document_snapshot_id,
        i.ordinality - 1 AS item_index,
        i.item_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN d.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS i(item_node, ordinality)
)
SELECT
    i.document_snapshot_id,
    i.item_index,
    COUNT(*) AS joined_rows
FROM items AS i
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'discounts'
        ) = 'array'
            THEN i.item_node -> 'discounts'
        ELSE '[]'::jsonb
    END
) AS disc(discount_node)
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'taxes'
        ) = 'array'
            THEN i.item_node -> 'taxes'
        ELSE '[]'::jsonb
    END
) AS tax(tax_node)
GROUP BY i.document_snapshot_id, i.item_index;
~~~

Một item có **mảng discounts hoặc taxes rỗng** biến mất hoàn toàn do `CROSS JOIN`, gây **false incompleteness**. Một item có cả hai mảng nhiều phần tử bị nhân rows. Đây chỉ là query minh họa lỗi grain; **không dùng output này để đếm order lines**.

### 17.3. Đếm mỗi nhánh trước khi join

~~~sql
WITH items AS (
    SELECT
        d.document_snapshot_id,
        i.ordinality - 1 AS item_index,
        i.item_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN d.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS i(item_node, ordinality)
)
SELECT
    document_snapshot_id, item_index,
    CASE
        WHEN jsonb_typeof(item_node -> 'discounts') = 'array'
            THEN jsonb_array_length(
                item_node -> 'discounts')
        ELSE NULL
    END AS discount_count,
    CASE
        WHEN jsonb_typeof(item_node -> 'taxes') = 'array'
            THEN jsonb_array_length(
                item_node -> 'taxes')
        ELSE NULL
    END AS tax_count,
    CASE
        WHEN jsonb_typeof(item_node -> 'discounts') = 'array'
         AND jsonb_typeof(item_node -> 'taxes') = 'array'
            THEN
                jsonb_array_length(
                    item_node -> 'discounts')::BIGINT
                * jsonb_array_length(
                    item_node -> 'taxes')::BIGINT
        ELSE NULL
    END AS estimated_cross_join_rows
FROM items;
~~~

Đây là một **ước lượng số rows khi hai arrays đều nonempty và cross join đầy đủ**, không phải số business entities hay số row thực tế nếu query còn filters. Tính bằng `BIGINT` để tránh overflow với `integer`; với nhiều nhánh và kích thước cực lớn, dùng `NUMERIC`/checked multiplication hoặc **budgeted product** để không bị tràn số trước khi chặn.

### 17.4. Cách thiết kế bảng con đúng grain

Thay vì join tất cả nhánh một lần:

~~~text
orders:
  (tenant_id, order_id, source_revision)

order_lines:
  (tenant_id, order_id, line_id)

order_line_discounts:
  (tenant_id, order_id, line_id, discount_index)

order_line_taxes:
  (tenant_id, order_id, line_id, tax_index)
~~~

Mỗi bảng con nên có PK phù hợp, FK/relationship checks và kiểm count:

\[
\#\text{order lines expected}
=\sum_{\text{orders}}\operatorname{len}(\text{items}).
\]

Nếu chỉ có `line_index`, việc chèn/sắp xếp lại items sau correction có thể đổi identity; ưu tiên **source line ID ổn định** khi có. Nếu source không có line IDs, cần định nghĩa versioned position semantics và kiểm duplicate/merge rõ ràng.

## 18. Mảng phân trang, dữ liệu chunked và tính đầy đủ toàn cấu trúc

### 18.1. Một trang có đủ phần tử chưa chứng minh đã nhận đủ tài liệu

Ví dụ một API trả 2.500 members theo các trang:

~~~text
page 1: 1.000 members, next_token=token-2
page 2: 1.000 members, next_token=token-3
page 3:   500 members, next_token=null
manifest: total_unique_members=2.500 (có source snapshot)
~~~

Nếu job dừng sau page 2, kiểm `page_items.length ≤ 1000` vẫn PASS ở cả hai trang nhưng **document còn thiếu 500 members**. Cần hai lớp:

- **Per-page safety:** giới hạn bytes, elements, depth của mỗi response; tránh DoS.
- **Cross-page completeness:** source snapshot ID ổn định, next tokens/final marker, page sequence, expected total/unique keys, duplicate page keys và checksum/manifest.

### 18.2. Bốn tình huống không được gộp

| Tình huống | Trạng thái hợp lý | Lý do |
| --- | --- | --- |
| Page 3 chưa về và token-3 còn hiệu lực. | `PENDING`. | Chưa chốt toàn document. |
| Source xác nhận complete nhưng page 3 vắng. | `MISSING_PAGE/INCOMPLETE`. | Có evidence nguồn kỳ vọng bị thiếu. |
| API timeout trước khi lấy final marker. | `CHECK_ERROR`. | Không biết tập trang đã đủ chưa. |
| Source manifest `COMPLETE_ZERO` và không có page dữ liệu. | `COMPLETE_ZERO`. | Tập rỗng có chứng cứ, không phải không nhận được nguồn. |

Không biến `next_token=null` thành “tập đã đầy đủ” nếu API có bug, pagination snapshot không nhất quán hoặc source manifest chưa xác nhận. Với dữ liệu quan trọng, đối soát expected distinct IDs và snapshot watermark.

### 18.3. Hai trang chứa cùng phần tử không giúp tăng completeness

~~~text
page1: IDs A, B, C
page2: IDs C, D, E
physical page item count = 6
distinct member IDs     = 5
~~~

Nếu expected unique IDs là 6, completeness = `5/6`, **không phải 6/6**. Nhưng cũng không được xoá một occurrence của C nếu source contract quy định **hai occurrences có ý nghĩa** (ví dụ timeseries measurements): phải chọn **identity grain** trước khi dùng DISTINCT.

### 18.4. Quá nhiều chunks cũng là rủi ro kích thước

100.000 pages, mỗi page chỉ 100 KiB, có thể vượt tổng budget dù mọi page đều dưới per-page limit. Đặt:

~~~text
max_page_wire_bytes
max_page_decompressed_bytes
max_pages_per_snapshot
max_distinct_business_keys
max_aggregate_uncompressed_bytes
max_total_nodes_after_assembly
max_total_processing_time
~~~

Đối với file manifests/batch streams, cần giới hạn tương tự cho **số shards, số files, tổng bytes, total nodes và TTL**. Không chỉ đặt limit theo từng message.

## 19. Hồ sơ phân bố: tìm bất thường mà không nhầm ngưỡng

### 19.1. Nên phân tích những đại lượng gì?

Theo từng tenant/source/asset/schema version:

- Phân bố `array_length` trên từng đường dẫn có ý nghĩa (p50/p95/p99/max).
- Phân bố **max node depth**, total nodes, max direct branch width.
- Phân bố `wire_bytes`, `decompressed_bytes` và expansion ratio.
- Tỷ lệ **missing**, explicit null, empty, wrong type theo field.
- Số documents vượt `minItems/maxItems` hoặc parser admission caps.
- Tỷ lệ `CHECK_ERROR/PENDING` và **measurement coverage**.
- Ratio **flattened rows / original logical entities** và duplicate keys.
- Số documents có path “chưa từng thấy” sau schema/source deploy.

### 19.2. SQL histogram đơn giản cho array top-level

~~~sql
WITH profiled AS (
    SELECT
        d.tenant_id,
        d.source_system,
        d.source_contract_version,
        d.document_snapshot_id,
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN jsonb_array_length(d.payload -> 'items')
            ELSE NULL
        END AS items_length
    FROM dq_hierarchy_documents AS d
)
SELECT
    tenant_id, source_system, source_contract_version,
    COUNT(*) AS parsed_document_snapshots,
    COUNT(items_length) AS measurable_item_arrays,
    COUNT(*) FILTER (
        WHERE items_length IS NULL
    ) AS item_array_missing_or_wrong_type,
    MIN(items_length) AS min_items,
    MAX(items_length) AS max_items,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY items_length
    ) AS p50_items,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY items_length
    ) AS p95_items,
    COUNT(*) FILTER (
        WHERE items_length > 500
    ) AS item_arrays_above_business_max
FROM profiled
GROUP BY tenant_id, source_system,
         source_contract_version
ORDER BY tenant_id, source_system,
         source_contract_version;
~~~

**Đừng xem `measurable_item_arrays / parsed_document_snapshots` là overall source completeness**: bảng chỉ có documents **đã parse**. Các receipts bị chặn bởi byte/depth caps **không xuất hiện ở đây**. Kết hợp với intake receipts, required-source registry và denominator theo business period. `PERCENTILE_CONT` bỏ qua NULL, nên nó mô tả **nhóm đo được**, không tự phản ánh những document không parse được.

### 19.3. Một percentile cao có luôn là lỗi?

Không. Ví dụ p99 độ sâu tăng từ 7 lên 12 có thể do:

- Tính năng mới bổ sung metadata hợp lệ.
- Source schema version khác.
- Producer vô tình gửi lặp các wrapper layers.
- Abuse hoặc payload bị mã hóa/lồng nhiều lần.
- Tập khách hàng/nguồn khác trong cohort mới.

Một cảnh báo drift chỉ là **tín hiệu điều tra**. Phải kiểm policy, source deploy, schema version, sample size, expected workload và nguồn có thẩm quyền trước khi gắn confirmed FAIL. Ngược lại, **hard resource cap** vẫn phải chặn nếu vượt, kể cả nguồn đưa ra lý do nghiệp vụ.

### 19.4. Tỷ lệ không có dữ liệu cũng là một metric

Nếu 30% documents không đo được `items_length` vì `items` sai type hoặc không có field, p95 trên 70% còn lại có thể trông rất đẹp. Một dashboard tốt hiển thị song song:

~~~text
expected_docs / observed_docs
admission_pass / limit_blocked / parse_failed / check_error
items_present / explicit_null / empty / wrong_type
items_array_length_p50 / p95 / p99
max_node_depth_p95 / max
total_node_count_p95 / max
measurement_coverage
rule_fail_count / rule_fail_rate with stated denominator
~~~

Đừng làm số liệu đẹp hơn bằng cách bỏ tất cả `CHECK_ERROR` khỏi bảng mà vẫn ghi rate=100% PASS.

## 20. Rủi ro đối với sáu chiều chất lượng

| Chiều | Vấn đề phân cấp | Kiểm soát thực chất |
| --- | --- | --- |
| **Đầy đủ** | Thiếu `items` hoặc trang cuối; mảng rỗng khi business cần ≥1. | Presence/null/minItems, pagination manifest, expected keyset. |
| **Hợp lệ** | Field array thành string, vượt độ sâu/numeric limits, duplicate JSON keys. | Parser rules + type/path constraints, schema version. |
| **Chính xác** | Quantity của mỗi item hoặc tổng tiền sai dù element count đúng. | Per-line arithmetic và nguồn đối soát có thẩm quyền. |
| **Nhất quán** | Child reference không thuộc parent; sibling tổng không khớp header. | FK/parent-child checks, source snapshot, aggregate consistency. |
| **Duy nhất** | Dòng hàng trùng key hoặc fanout thành nhiều business records. | Business key uniqueness và projection count controls. |
| **Kịp thời** | Backfill trang cuối sau deadline, parser overload làm lag. | Event/ready time, watermark, SLA, capacity/latency metrics. |

**Số lượng phần tử, mức lồng và kích thước** là những chỉ số **cấu trúc và vận hành**; chúng không thay phép kiểm chất lượng nghiệp vụ. Một document nhỏ và nông vẫn có thể sai accuracy; một document lớn và sâu có thể hợp lệ đối với asset được thiết kế cho cấu trúc đó.

## 21. Decision contract: kết quả nào đủ điều kiện đi tiếp?

### 21.1. Cấu trúc trạng thái có thể giải thích

Một finding nên giữ ít nhất:

~~~text
document_snapshot_id / source_event_id / source_revision
tenant_id / source_system / source_contract_version
raw_receipt_id / raw_reference / content_encoding
policy_version / rule_id / rule_version
node_path / path_semantics_version / expected_node_type
metric_name / unit / depth_convention
min_inclusive / max_inclusive
measurement_state / outcome / reason_code
observed_value (nếu đo được)
profile_complete / partial_lower_bound (nếu dừng sớm)
evidence_ref / evaluator_build / evaluation_as_of
owner_team / severity / handling_action
~~~

Một `measurement_state=COMPLETE` có thể đi với `outcome=FAIL`. Nếu đã thấy **node 50.001** và limit=50.000, đó là **confirmed limit violation**, dù chưa đo hết tài liệu. Khi ấy lưu `limit_breach_confirmed=true` và `profile_complete=false`, không gọi `total_nodes=50.001` là chính xác toàn document.

### 21.2. Đừng gộp trạng thái chưa đo với số 0

| Trạng thái | Giá trị muốn hiển thị | Hệ quả |
| --- | --- | --- |
| Array thực sự rỗng | `observed_count=0`, `measurement=COMPLETE`. | Có thể PASS hoặc FAIL tùy minItems. |
| Array không có trong document | `observed_count=NULL`, `MISSING_PROPERTY`. | Presence rule quyết định. |
| Array là JSON null | `observed_count=NULL`, `EXPLICIT_NULL`. | Null policy quyết định. |
| Array sai type | `observed_count=NULL`, `WRONG_TYPE`. | Type validity FAIL. |
| Chưa nhận đủ pages | `observed_count=NULL` cho toàn tập, `PENDING`. | Chưa release bản chốt. |
| Decompressor timeout | `observed_count=NULL`, `CHECK_ERROR`. | Technical retry/hold. |
| Đã thấy width vượt cap | `observed_count_at_least=cap+1`, `LIMIT_FAIL`. | Chặn có căn cứ, không cần scan tiếp. |

### 21.3. Ma trận quyết định cuối

| Tín hiệu | Record-level verdict | Release |
| --- | --- | --- |
| Admission caps PASS, all mandatory structural/business rules PASS. | `ACCEPT`. | Còn phải qua source/product/security gates. |
| Optional rule FAIL mức nhẹ và usage cho phép. | `WARN`. | Có điều kiện, giữ warning/evidence. |
| Required minItems/maxItems FAIL đã xác nhận. | `REJECT/QUARANTINE` theo policy. | Không. |
| Parser cap vượt có căn cứ. | `LIMIT_FAIL`/technical quarantine. | Không. |
| Parser/checker outage, không đủ dữ liệu đo. | `CHECK_ERROR`. | Không đối với rule bắt buộc. |
| Pagination chưa final, watermark chưa hoàn tất. | `PENDING`. | Không chốt toàn tập. |
| Source/manifest hoàn toàn không có. | `MISSING_SOURCE/UNKNOWN`. | Không công bố completeness 100%. |
| Dữ liệu bị suppression/erasure có căn cứ. | `SUPPRESSED`. | Không được tái phát hành, dù mọi rule PASS. |
| Confirmed duplicate payment side effect. | `CRITICAL_GATE_FAIL`. | Chặn và incident. |

### 21.4. Sai lệch giữa parser và SQL phải được báo

Nếu streaming parser ghi:

~~~text
full_profile_complete = true
node_count = 17
max_depth_root_zero = 5
source_snapshot = S1
canonicalization_version = C1
~~~

nhưng PostgreSQL trên **cùng tài liệu S1, contract C1** đo `visited_node_count=16`, có thể có:

- Một trường bị bỏ trong transform.
- Parser duplicate key semantics khác JSONB.
- Null/missing treatment khác.
- Query recursive bị cắt bởi cap hoặc lỗi.
- Source snapshot/normalized payload không thực sự giống.

Không chọn số “nhỏ hơn nên an toàn” hoặc “số từ database đáng tin hơn” theo mặc định. Giữ cả hai evidence, so raw/canonical snapshots và điều tra vì sao định nghĩa hoặc dữ liệu không khớp.

## 22. Xử lý an toàn khi vượt giới hạn hoặc kiểm tra thất bại

### 22.1. Các nhóm xử lý cần tách biệt

| Loại | Ví dụ | Đường xử lý |
| --- | --- | --- |
| **Hard-size limit** | Uncompressed payload > max. | Dừng stream đọc/parse theo budget, reject/quarantine metadata có nguồn. |
| **Hard-depth/node limit** | Parser thấy depth vượt limit hoặc node cap+1. | Limit violation confirmed, không tạo cây lớn để “đo cho chắc”. |
| **Business cardinality fail** | `PAID items=[]`. | Quarantine/reject có path+rule evidence, producer correction. |
| **Wrong type/missing field** | `items="[]"` hoặc không có `items`. | Type/presence rule FAIL riêng. |
| **Technical parser/checker error** | Parser library lỗi bất thường hoặc SQL timeout. | CHECK_ERROR, technical hold/retry bounded, không data FAIL bừa. |
| **Incomplete assembly** | Page 3 chưa tới, expected manifest chưa chốt. | PENDING, không tính observed partial thành toàn tập. |
| **Source drift** | Dòng hàng tăng 10× sau schema deploy. | Profiling/alert, xác minh trước khi đổi giới hạn. |
| **Security/suppression** | Raw chứa bí mật hoặc dữ liệu bị hạn chế sử dụng. | Privacy/security workflow ưu tiên; không public payload. |

### 22.2. Bằng chứng khi chưa đọc đủ raw bytes

Nếu stream bị chặn ngay khi wire bytes vượt cap, hệ thống có thể chỉ giữ được **prefix** và các metadata nguồn. Không được tuyên bố `raw_sha256` là hash của **toàn bộ payload** nếu chưa đọc toàn bộ. Thiết kế:

~~~text
bytes_observed_before_stop = 1048577
wire_size_limit = 1048576
observed_breach = WIRE_SIZE_LIMIT
full_raw_document_available = false
raw_sha256_full = UNKNOWN
prefix_sha256 = hash của prefix (nếu policy cho phép)
broker/source reference = stable locator
decision = LIMIT_FAIL
profile_complete = false
~~~

Nếu có **raw archive ghi toàn bộ bằng kênh độc lập an toàn**, mới được ghi `raw_sha256_full` từ archive sau khi xác minh integrity. Lưu cả payload cực lớn trong quarantine chỉ để làm forensic có thể phá chính hard cap đang bảo vệ hệ thống; policy phải quy định **bounded secure capture** và retention.

### 22.3. Quarantine case không được nhân vì retry

~~~text
physical_receipt_id       = receipt-501
logical_event_key         = A/ORDER_API/E-501/rev1
document_snapshot_id      = snapshot-E501-r1
policy_version            = HIER-DQ-v3
case_key                  = A/ORDER_API/E-501/r1/HIER-DQ-v3
reason                    = MAX_NODE_COUNT
observed_lower_bound      = 50001
limit                     = 50000
~~~

Một broker redelivery cùng logical event/revision và fingerprint không được tạo **business invalid case mới** chỉ vì receipt ID/offset khác. Nếu **cùng key/revision nhưng fingerprint khác**, ghi **KEY_PAYLOAD_CONFLICT** và giữ evidence, không lặng lẽ ghi đè case cũ.

### 22.4. Retry chỉ dành cho nguyên nhân có khả năng phục hồi

- **Timeout/dependency outage:** retry có backoff, cap và owner.
- **Business minItems FAIL chắc chắn:** retry cùng bytes thường không sửa được; yêu cầu producer correction có source revision hoặc contract change được duyệt.
- **Gzip bomb/oversize confirmed:** không cố deserialize đầy đủ ở một worker lớn hơn tùy tiện; xử lý bằng contract review/capacity change chính thức nếu payload hợp lệ.
- **Missing pages:** chờ/re-fetch đúng page/snapshot, chống duplicate page keys và late-arrival.
- **Parser library bug:** ghi `CHECK_ERROR` và sửa tool, không đóng case bằng “data invalid”.

Khi đạt retry cap, **escalate/quarantine có owner**, không drop raw evidence hoặc auto-release.

### 22.5. Release sau correction

Một record bị `PAID_ORDER_NO_ITEMS` muốn phát hành phải:

1. Có **correction event/source snapshot có thẩm quyền**, source revision hoặc protocol sửa hợp lệ.
2. Đo lại **byte admission/depth/node/width** trên payload mới, không chỉ sửa field `items` trong database rồi bypass parser.
3. Kiểm `items[*]` type, quantity, price, unique line keys và amount totals.
4. Chạy lại mandatory rules cho **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** theo usage.
5. Xác minh privacy/consent và source manifest, batch/product gates nếu có.
6. Ghi decision mới, evidence/owner/approval, giữ historical failure.
7. Publish một snapshot/side effect idempotent, không phát lại lệnh thanh toán đã thực hiện.

**Không xóa history** khi record đã sửa; old/new decisions dùng để giải thích sự thay đổi chất lượng theo thời điểm và tránh làm đẹp giả SLA.

## 23. Phục hồi, replay và chính sách phiên bản

### 23.1. Replay giống input nhưng khác run ID không phải document mới

~~~text
event_identity    = A/ORDER_API/E-501/rev1
input_fingerprint = F1
first_run         = stream-run-20261210-A
replay_run        = backfill-run-20261212-B
~~~

Với cùng logical key/revision và payload canonical giống, không tạo thêm business document, case hay financial effect. Tuy nhiên **evaluation mới** có thể cần được ghi nếu:

- Parser/library build đã sửa bug.
- Rule policy/version đã đổi.
- Reference snapshot mới được phép dùng.
- Source correction/eligibility thay đổi.

Khi so trước–sau, phải ghi rõ **cùng baseline hay khác policy**. Một dataset không đổi có thể cho số violations khác nếu ngưỡng maxItems thay đổi từ 500 lên 700.

### 23.2. Backfill với parser version khác

Ví dụ raw JSON có duplicate key `"items"`. Parser cũ giữ key cuối, parser mới bật strict duplicate detection:

~~~text
same raw_sha256
old parser: accepted normalized JSONB
new parser: DUPLICATE_PROPERTY_FAIL
~~~

Đây có thể là **cải thiện phát hiện lỗi**, không mặc định là nguồn bỗng sai hôm nay. Cần historical evidence, source contract, parser version, issue impact và restatement nếu dữ liệu cũ đã được công bố.

### 23.3. Nếu thay depth convention

Không nên thay “root depth 0” thành “root depth 1” trong cùng metric key mà vẫn ghi `max_node_depth=5`. Version hóa:

~~~text
metric_name = max_node_depth_root_zero
metric_definition_version = 2
observed_value = 5
unit = edges
~~~

Parser library có thể giữ metric riêng:

~~~text
metric_name = max_open_container_nesting
observed_value = 5
unit = simultaneously_open_containers
~~~

Hai metric này không được so như cùng một đơn vị; cần mapping test để xác minh trên các loại root và scalar leaves.

### 23.4. Không tự nới giới hạn chỉ để nạp lại thành công

Một backfill payload sâu 200 mức trong khi limit 20:

- Có thể source schema thay đổi hợp lệ và cần **đánh giá capacity, parser limits, security, downstream schema**.
- Có thể do producer bug tạo wrapper lặp vô hạn.
- Có thể do abuse/cấu trúc không được contract cho phép.

**Không sửa limit trực tiếp trong production để job qua**, không bỏ logs/evidence cho sự cố cũ. Quy trình nên có change request, owner approval, test với data representative, áp dụng version mới và kiểm downstream.

### 23.5. Giữ trạng thái kịp thời lịch sử

Nếu trang cuối đến ngày 12/12 thay vì deadline ngày 10/12, completeness của snapshot mới có thể tăng, nhưng `on_time_coverage_at_deadline` của ngày 10/12 **không tự tăng**. Lưu:

~~~text
event_time
source_commit_time
ingest_time
document_assembled_at
measurement_completed_at
ready_at
business_deadline
verification_as_of
publication_time
~~~

Không gán lại `ready_at` bằng thời điểm nguồn phát event để che trễ do parsing/oversize/reprocess.

## 24. Bảo mật và chống lạm dụng tài nguyên

### 24.1. Parser limits là một phần của ranh giới tin cậy

Một source đã xác thực **không chắc** luôn gửi dữ liệu an toàn: có thể bug ứng dụng, consumer nạp lại raw lỗi hoặc attacker lợi dụng input source. Bảo vệ ở nhiều lớp:

- Gateway/transport byte limits và authenticated tenancy.
- Giải nén có **decoded byte cap, CPU/time budget và ratio alerts**.
- JSON/XML parser depth/token limits và duplicate-key semantics.
- Không dùng deserialization thành object graph không giới hạn.
- Tree walker có node/width budget.
- Downstream flatten/join có **fanout/row budget**.
- Quarantine/outbox có bounded queue, rate limit, retry cap và backpressure.
- Metrics không chứa high-cardinality PII và không thể bị tạo vô hạn nhãn từ client fields.

### 24.2. Không phát tán payload lỗi qua logging

Ví dụ event chứa `email`, `phone`, số tài khoản hoặc token. Không log toàn document vào `error_message` khi size violation; log:

~~~text
receipt_id
source/tenant trusted identity
reason_code
observed_bytes_at_stop
configured_limit
policy_version
safe evidence ref (nếu có)
trace_id (opaque, không chứa PII)
timestamp
~~~

Raw content chỉ nên ở **kho phân quyền và retention đúng**, không trong shared error topic. Hash email/phone có thể dễ bị dò, nên cũng cần quyền bảo vệ.

### 24.3. Phân biệt security block với data-quality failure

Một payload 500 MiB vượt cap có thể là malformed source hoặc DoS; ghi `SIZE_LIMIT_EXCEEDED` không đủ để tự kết luận có tấn công. Ngược lại, nếu system phát hiện credential bị lộ trong payload, cần **security workflow** bên cạnh DQ, không chỉ tạo một row `WARN`.

Nếu dữ liệu nằm trong diện **erasure/suppression**, reprocess/backfill không được khôi phục nó chỉ vì đã đạt parser limits. Quản lý tombstone và quyền dữ liệu phải áp dụng ở raw, staging, curated, quarantine, backup và serving theo chính sách.

### 24.4. Dữ liệu quá lớn có thể bị chia nhỏ hợp lệ

Khi business thật sự cần chứa 1 triệu samples, giải pháp không nhất thiết “tăng max JSON array lên 1 triệu”. Có thể:

- Chia pages/chunks có snapshot/manifest và stable IDs.
- Chuyển phần data lớn sang object storage được phân quyền, event mang reference.
- Streaming parser/iterators thay vì materialize toàn tree.
- Tách metadata và large binary attachments.
- Đưa total count/expected IDs qua signed control manifest.

**Thay hình thức vận chuyển vẫn phải giữ completeness/uniqueness/ordering**: nếu chia mảng lớn thành 100 chunks mà quên chunk 99, không được coi toàn bộ document đầy đủ vì 99 chunks kia đều nhỏ và đúng.

## 25. Bộ kiểm thử ranh giới

Các kiểm thử cần tách:

- **Unit:** kiểm quy ước depth/width/nodes và kết quả policy.
- **Parser/integration:** xác minh byte limits, JSON duplicate keys, nén, memory budgets, DB JSONB measurement.
- **Pipeline/E2E:** kiểm source completeness, retry/backfill, quarantine, idempotency và release gate.

Mỗi test phải ghi **expected state, measured value (nếu có), rule version, source snapshot, evidence completeness**, không chỉ HTTP status.

| Ca | Đầu vào/tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| **T01** | `items` không có trong payload, field required. | `MISSING_PROPERTY`, không length=0. |
| **T02** | `"items":null`. | `EXPLICIT_NULL`, không coi là mảng rỗng. |
| **T03** | `"items":[]`, DRAFT cho phép min=0. | Cardinality PASS. |
| **T04** | `"items":[]`, PAID yêu cầu min=1. | `PAID_ORDER_NO_ITEMS` confirmed FAIL. |
| **T05** | `"items":{}`. | WRONG_TYPE, không gọi `jsonb_array_length` trực tiếp. |
| **T06** | `"items":"[]"`. | WRONG_TYPE, không tự parse chuỗi thành array. |
| **T07** | `"items":[null]`. | Structural length=1; element type FAIL. |
| **T08** | `items` có một object SKU rỗng. | Structural cardinality có thể PASS, SKU validity FAIL. |
| **T09** | `items` có hai objects cùng SKU nhưng source cho nhiều lots. | Unique rule theo **line identity**; không dedupe mù. |
| **T10** | `items` có 500 elements, max=500. | PASS tại biên max inclusive. |
| **T11** | `items` có 501 elements, max=500. | Business cardinality FAIL dù parser vẫn an toàn. |
| **T12** | `discounts=[]`, min=0. | PASS, không loại parent khỏi report. |
| **T13** | Group A có 2 members, B có 0, min per-group=1. | A PASS, B FAIL với path cụ thể. |
| **T14** | Tổng members=2, group B rỗng. | Aggregate ≥1 không thay `∀group minItems`. |
| **T15** | `groups` có wrong type, `jsonb_array_elements` guarded trả 0 instances. | Root type FAIL, không suy mọi group PASS. |
| **T16** | Root object có 3 properties, max=3. | PASS. |
| **T17** | Root object có 4 properties, max=3. | Object width FAIL. |
| **T18** | Raw JSON có hai `status` keys. | Parser strict duplicate detection; JSONB sau parse không chứng minh absence. |
| **T19** | Root depth0, leaf depth5, max depth5. | PASS. |
| **T20** | Leaf depth6, max depth5. | Node depth FAIL. |
| **T21** | Parser nesting limit đo số containers, DQ depth root0. | Test mapping convention; không so raw integer mù. |
| **T22** | Tree R-1 đúng 17 nodes, maxNodes17. | PASS và fullProfileComplete. |
| **T23** | Cây R-1 thêm một scalar thành 18 nodes, maxNodes17. | NODE_COUNT_FAIL; profile partial. |
| **T24** | Tree walker trả visitedNodes=18 sau failfast. | Không ghi total_nodes=18 cuối cùng nếu tree còn descendants. |
| **T25** | Array 10.000 entries, cap 10.000. | PASS admission width (các gates khác độc lập). |
| **T26** | Array 10.001 entries, cap10.000. | ARRAY_WIDTH_LIMIT. |
| **T27** | Một object có 501 properties, parser object cap500. | Chặn trước khi materialize lớn. |
| **T28** | Chuỗi `"Đa"` với UTF-8 byte limit3. | PASS (2+1 bytes). |
| **T29** | Chuỗi `"Đab"` với byte limit3. | FAIL (4 bytes). |
| **T30** | JSON escaped `"\\u0110"` vs literal `"Đ"`. | Raw byte sizes khác; decoded semantic string có thể bằng. |
| **T31** | Emoji non-BMP, Java `String.length()`. | UTF-16 code units khác codepoints/UTF-8 bytes. |
| **T32** | Raw input 1 MiB đúng cap, EOF ngay sau. | PASS. |
| **T33** | Raw input 1 MiB + 1 byte. | Fail khi đọc byte vượt cap, không cấp phát vô hạn. |
| **T34** | `Content-Length` nói 1 KiB, stream 3 MiB. | Đếm byte thực và block, không tin header. |
| **T35** | Compressed wire 300 KiB, decoded 300 MiB. | Decompressed cap chặn trước parse. |
| **T36** | Expansion ratio nhỏ nhưng decoded bytes vượt absolute cap. | Vẫn block; ratio không thay absolute cap. |
| **T37** | Gzip CRC/truncation error. | Parse/decompression error với raw provenance, không gán items.length=0. |
| **T38** | Decompressor timeout trước khi vượt hard cap. | CHECK_ERROR, không kết luận SIZE_LIMIT_FAIL. |
| **T39** | Parser đã thấy node thứ 50.001 với cap50.000. | Confirmed node cap violation, full profile false. |
| **T40** | Raw archive chưa có full bytes khi parser dừng. | Không bịa full raw SHA-256. |
| **T41** | JSONB reserialization bytes nhỏ hơn raw bytes. | So metrics khác đơn vị, không dùng thay wire size. |
| **T42** | `pg_column_size(payload)` nhỏ vì compression. | Không suy heap/wire limits PASS. |
| **T43** | Recursive CTE dừng ở depth cap và node còn con. | traversal_cutoff_has_children true; counts partial. |
| **T44** | Recursive SQL timeout. | CHECK_ERROR, không trả full node/depth profile PASS. |
| **T45** | Một order có 100 items, mỗi item 10 discounts ×5 taxes. | Cross join 5.000 rows, business lines vẫn 100. |
| **T46** | `LEFT JOIN LATERAL` với mảng rỗng. | `COUNT(*)=1` cho parent, `COUNT(child)=0`. |
| **T47** | `items:[null]` qua LATERAL. | JSON null là một array element; business valid count có thể 0. |
| **T48** | Two source revisions của cùng order. | Current grain không nhân order; history giữ revisions. |
| **T49** | Backfill cùng event/revision nhưng run ID mới. | Dedupe logical identity; không nhân curated case/side effect. |
| **T50** | Same event/revision khác canonical fingerprint. | KEY_PAYLOAD_CONFLICT, giữ cả hai evidence. |
| **T51** | Nguồn bắt buộc không có bất kỳ receipt nào. | Expected registry/manifest phát hiện, không 0% defects giả. |
| **T52** | Manifest COMPLETE_ZERO và output rỗng. | Complete empty có căn cứ, record rate N/A. |
| **T53** | API 2.500 members, nhận 2 pages ×1.000 và còn next token. | PENDING/incomplete, không “đã đủ”. |
| **T54** | Page 3 đến có 500 IDs, snapshot ổn định. | Keyset/cross-page controls trước khi chốt 2.500. |
| **T55** | Hai pages có duplicate member ID. | Physical element count khác distinct key count. |
| **T56** | 100.000 pages mỗi page nhỏ hơn cap. | Aggregate pages/bytes/node budget chặn khi vượt. |
| **T57** | Một page trả lại khác hash cùng page key/snapshot. | Page payload conflict; không overwrite im lặng. |
| **T58** | `WARN` ở dữ liệu phân tích nhưng usage settlement bắt buộc exact items. | Decision theo intended usage, không dùng một flag chung. |
| **T59** | Document source đúng hạn nhưng parser overload làm ready trễ. | Timeliness breach, giữ event/ready time riêng. |
| **T60** | Privacy erasure có hiệu lực, backfill từ raw cũ. | Suppression vẫn áp, không tái phát hành dữ liệu cấm. |

### 25.1. Integration test: JSON và byte limit

~~~text
Given:
  hard wire cap = 1,048,576 bytes
  decoded cap   = 4,194,304 bytes
  max node count = 50,000

Case A:
  exactly 1,048,576 wire bytes and valid JSON
  EXPECT: byte boundary PASS; structural result tùy content.

Case B:
  1,048,577 wire bytes
  EXPECT: WIRE_LIMIT_FAIL, no unbounded parse.

Case C:
  gzip wire 300 KiB, decoded 5 MiB
  EXPECT: DECOMPRESSED_LIMIT_FAIL, no tree materialization.

Case D:
  syntactically valid JSON with >50,000 nodes
  EXPECT: NODE_COUNT_LIMIT, profile_complete=false.
~~~

Đừng kiểm `Case A` chỉ bằng “HTTP 200” khi document có thể sai business rules; **byte PASS** không tương đương **record ACCEPT**.

### 25.2. Integration test: raw vs JSONB

~~~text
Raw1: {"a":1,"b":2}
Raw2: { "b" : 2, "a" : 1 }

EXPECTED:
  raw_sha256 may differ
  canonical JSONB text may be equal
  JSONB node count/depth equal
  byte wire count may differ
  no false payload conflict solely because raw bytes differ
  if source contract compares raw signatures: respect contract
~~~

### 25.3. Integration test: fanout không làm sai completeness

~~~text
Root order id O-1001
items = 100
each item discounts = 10
each item taxes = 5

EXPECTED:
  order logical count = 1
  item logical count = 100
  discounts = 1,000
  taxes = 500
  naive discounts x taxes joined rows = 5,000
  report business item_count stays 100
~~~

### 25.4. Integration test: cuối kỳ chưa đủ trang

~~~text
Manifest expected member IDs = 2,500
page 1 = 1,000 IDs, next=token-2
page 2 = 1,000 IDs, next=token-3
page 3 = NOT_RECEIVED

EXPECTED:
  structurally safe each page
  observed IDs at most 2,000 distinct
  overall member completeness <= 80%
  assembly state = PENDING before completion deadline
  no final release
~~~

Nếu manifest chưa có hoặc không đáng tin, **không gọi con số 2.500 là expected thật** chỉ vì client gửi header. Cần xác minh nguồn và snapshot.

### 25.5. Property-based tests

Với một tree thuần được parse đầy đủ:

\[
\text{totalNodes}
=\text{objectNodes}
+\text{arrayNodes}
+\text{scalarNodes}.
\]

Với quy ước root depth0:

\[
0\le \max\text{Depth}
\le \text{totalNodes}-1\quad\text{nếu totalNodes}\ge1.
\]

Với mỗi array:

\[
0\le\operatorname{len}(\text{array})
\le\operatorname{maxArrayLengthSeen}.
\]

Các điều kiện này chỉ áp khi **profile hoàn chỉnh**. Khi parser/traversal dừng sớm, chỉ một số **lower bounds** còn có ý nghĩa. Test phải bảo đảm code không dùng partial metrics để công bố full coverage.

## 26. Bài tập thực hành

### Tình huống A — Đếm đúng nodes, depth và array elements

Sử dụng JSON `R-1` ở phần 2:

~~~json
{
  "id": "R-1",
  "groups": [
    {
      "name": "A",
      "members": [
        {"id": "U1"},
        {"id": "U2"}
      ]
    },
    {
      "name": "B",
      "members": []
    }
  ],
  "metadata": {"tags": ["x", "y"]}
}
~~~

**Yêu cầu:**

1. Tính số object nodes, array nodes, scalar nodes và total nodes.
2. Tính root object property count, max array length, total direct array elements.
3. Tính max node depth và max container depth theo quy ước root=0.
4. Với rule `groups[*].members minItems=1, maxItems=200`, những instance nào FAIL?
5. Nếu thêm một member `{"id":"U3"}` vào nhóm B, total nodes, direct array elements và max depth thay đổi như thế nào?
6. Nếu thêm scalar field `"note":"ok"` vào object group B thay vì thêm member, chỉ số nào thay đổi?
7. Nếu policy chỉ kiểm maxDepth≤5 và totalNodes≤20, có thể kết luận mọi business rule đều PASS không?

### Tình huống B — Missing/null/empty và status-dependent cardinality

Một dịch vụ order nhận bốn payload:

~~~json
{"order_id":"O1","status":"DRAFT","items":[]}
~~~

~~~json
{"order_id":"O2","status":"PAID","items":[]}
~~~

~~~json
{"order_id":"O3","status":"PAID","items":null}
~~~

~~~json
{"order_id":"O4","status":"PAID","items":[null]}
~~~

Policy: `DRAFT` cho phép 0–500 dòng; `PAID` phải 1–500 dòng **và mỗi dòng phải là object có SKU nonblank, quantity nguyên dương**.

**Yêu cầu:**

1. Xác định structural array length (hoặc lý do không đo được) cho O1–O4.
2. Nêu kết quả của min/maxItems cho từng order.
3. Vì sao O4 có length=1 nhưng vẫn FAIL?
4. Nếu payload không có `items`, có được thay bằng `[]` và đánh PASS theo chính sách DRAFT không?
5. Nêu các reason codes nên ghi, mỗi reason đi kèm node path nào?
6. Nếu parser timeout trước khi biết `items` là array hay không, nên ghi state nào?
7. Nếu `items` có 501 phần tử hợp lệ, phân biệt **business FAIL** và **resource cap**.

### Tình huống C — Wire bytes, decoded bytes và parser depth

Gateway có các giới hạn ví dụ: wire≤1 MiB, decoded≤4 MiB, max node depth root0≤20, total nodes≤50.000, per-array width≤10.000.

Xét:

~~~text
Payload P1:
  wire = 700 KiB, decoded = 5 MiB, depth = unknown

Payload P2:
  wire = 1 MiB + 1 byte, decoded = unknown

Payload P3:
  wire = 200 KiB, decoded = 350 KiB
  parser thấy node thứ 50,001, chưa đi hết payload

Payload P4:
  wire = 300 KiB, decoded = 400 KiB
  parser service timeout khi mới đọc một phần
  không có observed limit breach
~~~

**Yêu cầu:**

1. Phân loại từng payload là confirmed limit breach hay technical CHECK_ERROR, nói rõ giới hạn nào.
2. Có thể ghi `max_depth=0` cho P1–P4 khi parser chưa hoàn tất không?
3. Khi P3 dừng ở node 50.001, giá trị nào là **lower bound**, giá trị nào không thể khẳng định?
4. Vì sao chỉ kiểm wire bytes không bảo vệ khỏi nén nổ?
5. Nếu raw source bị chặn giữa chừng, có được ghi full `raw_sha256` không?
6. Giải thích khác biệt giữa `String.length()`, UTF-8 byte length và raw JSON literal bytes khi có Unicode escapes.
7. Thiết kế cách retry/hold cho P4 mà không biến checker outage thành confirmed data FAIL.

### Tình huống D — Số dòng sau flatten và rủi ro phép nhân

Một order có 120 items. Mỗi item có 2 discounts và 3 tax allocations. Nghiệp vụ chỉ cho tối đa **100 order lines** và tối đa **5 discounts mỗi line**. Một query đang:

~~~text
orders
 -> CROSS JOIN items
 -> CROSS JOIN discounts
 -> CROSS JOIN taxes
 -> COUNT(*)
~~~

**Yêu cầu:**

1. Tính số order lines thật và số rows sau cross join.
2. Tính tổng discount entries và tax allocation entries.
3. Rule maxItems=100 có PASS không? Rule maxDiscountsPerLine=5 có PASS không?
4. Nếu một item có `discounts=[]`, điều gì xảy ra với item đó trong `CROSS JOIN`?
5. Nêu cách giữ parent bằng `LEFT JOIN LATERAL` và sự khác nhau giữa `COUNT(*)` và `COUNT(child)`.
6. Đề xuất các PK/unique keys cho `orders`, `order_lines`, `line_discounts` và `line_taxes`.
7. Vì sao `COUNT(DISTINCT sku)` không nhất thiết bằng order line count?
8. Ngoài card/depth, cần kiểm thêm những chiều DQ nào trước khi thanh toán?

### Tình huống E — Dữ liệu phân trang và source missing

API trả thành viên trong một snapshot được manifest xác nhận có **2.500 unique member IDs**. Ngày đầu:

~~~text
page1: 1000 entries, all unique
page2: 1000 entries, trong đó 100 IDs đã có ở page1
next_token=page3
page3: chưa nhận
~~~

Ngày hôm sau page3 trả 500 **new unique IDs** và có final marker.

**Yêu cầu:**

1. Có bao nhiêu physical array entries đã nhận ngày đầu và bao nhiêu distinct IDs?
2. Tính keyset coverage ngày đầu khi expected 2.500 IDs.
3. Sau page3, số physical entries và số distinct IDs là bao nhiêu? Keyset coverage?
4. Final marker có tự chứng minh keyset đủ 2.500 không?
5. Nếu page2 gửi lại với cùng page key nhưng nội dung khác, phải xử lý thế nào?
6. Nếu không có expected manifest/source snapshot đáng tin, có được công bố 100% completeness chỉ vì `next_token=null`?
7. Mỗi page đều dưới size cap có bảo đảm toàn document không vượt tổng size/node/time budget không?
8. Nếu đủ 2.500 IDs ngày mai, timeliness deadline hôm qua có tự PASS không?

### Tình huống F — Thiết kế kiểm soát cho production

Một hệ thống có 40 tenants và nhiều nguồn gửi JSON phân cấp. Một số có mảng tới 10.000 phần tử; một số nguồn là XML, dữ liệu cần bảo vệ PII, có correction và nightly backfill. Pipeline chạy Java 17+ và PostgreSQL. Phải tuân SLA sản phẩm và không gián đoạn do payload bất thường.

**Yêu cầu:**

1. Đề xuất **tầng kiểm soát** từ ingress byte limit đến product release.
2. Xác định các metric và **đơn vị**: wire bytes, decoded bytes, max node depth, total nodes, array width, object width, valid business lines.
3. Nêu cách lưu rule registry theo asset/source/schema version/usage và đường dẫn wildcard.
4. Thiết kế evidence khi parser dừng sớm hoặc SQL timeout; phân biệt `LIMIT_FAIL` và `CHECK_ERROR`.
5. Nêu cách xử lý JSON duplicate keys, XML entity expansion và graph cycles.
6. Đề xuất một mô hình receipt/document snapshot/measurement/decision/quarantine với identity và provenance rõ.
7. Cần kiểm ngưỡng nào trên **từng page** và ngưỡng nào trên **toàn bộ assembled snapshot**?
8. Nêu ít nhất 10 ca kiểm thử bao gồm byte cap, depth, cardinality, missing/null/empty, replay, fanout, unknown measurement, privacy.
9. Nêu cách bảo vệ khỏi double business side effect khi backfill.
10. Giải thích vì sao một báo cáo `100% schema valid` chưa phải `DATA_QUALITY PASS`.

## 27. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Tính tay trên R-1

1. **6 object nodes, 4 array nodes, 7 scalar nodes, tổng 17 nodes**. Các object gồm root, hai groups, hai member objects và metadata.
2. Root có **3 properties**. Max array length **2**. Tổng phần tử trực tiếp qua bốn arrays: `2+2+0+2=6`.
3. **Max node depth = 5**, **max container depth = 4** theo root=0.
4. `/groups/0/members` length2 PASS; `/groups/1/members` length0 FAIL khi minItems=1.
5. Thêm member U3 vào B tạo **một object và một scalar mới**, nên nodes tăng từ **17 lên 19**; total direct array elements từ **6 lên 7**; max node depth vẫn **5**.
6. Thêm `note:"ok"` vào group B tạo **một scalar node**, nodes từ **17 lên 18**; group B direct object property count từ 2 lên 3; max object property count toàn cây vẫn **3** (root đã có 3); array elements vẫn 6; max depth vẫn 5.
7. **Không.** Resource caps PASS nhưng `groups[1].members minItems=1` vẫn FAIL. Cần kiểm per-path cardinality, type, member IDs và những chiều DQ khác.

### Đáp án B — Tách type, presence và business status

1. O1 = array length0; O2 = array length0; O3 = explicit null, **không có array length**; O4 = array length1.
2. O1 min0/max500 **PASS**; O2 min1 **FAIL**; O3 **type/null FAIL**, không thể đánh giá length hợp lệ; O4 min1/max500 về **số phần tử cấu trúc PASS**.
3. O4 chứa **JSON null**, không phải item object có SKU và quantity. `ITEM_NOT_OBJECT` tại `/items/0`; cardinality PASS không đủ.
4. Không. `MISSING_PROPERTY` khác `EMPTY_ARRAY`. Chỉ default array rỗng nếu source contract cho phép, và không được dùng default để che một trường required ở PAID.
5. O2: `PAID_ORDER_NO_ITEMS` tại `/items`; O3: `ITEMS_EXPLICIT_NULL` tại `/items`; O4: `ITEM_NOT_OBJECT` tại `/items/0`. O1 không vi phạm rule minItems trong ví dụ.
6. `measurement_state=CHECK_ERROR`, `observed_length=UNKNOWN`; không ghi 0/FAIL nếu chưa có bằng chứng.
7. `501` vi phạm **business maxItems=500**. Nếu resource max array width là 10.000 thì payload có thể **an toàn để parse nhưng sai contract**. Nếu resource cap cũng là 500, phải chặn từ parser/admission để bảo vệ tài nguyên. Hai reason codes và giai đoạn xử lý cần tách.

### Đáp án C — Thứ tự admission và trạng thái đo

1. P1 **DECOMPRESSED_LIMIT_FAIL** vì 5 MiB > 4 MiB; P2 **WIRE_LIMIT_FAIL** vì 1 MiB + 1 > 1 MiB; P3 **NODE_COUNT_LIMIT_FAIL** vì đã thấy node 50.001 > 50.000; P4 **CHECK_ERROR** do parser timeout, chưa thấy cap violation.
2. **Không.** Nếu chưa đo depth, báo `max_depth_full=NULL/UNKNOWN`; `0` là một giá trị đo có nghĩa cho root-only, không thể dùng thay missing.
3. Biết chắc **đã thăm ít nhất 50.001 nodes**, nên `total_nodes≥50.001`. Không biết total cuối, max depth thực tế toàn cây hoặc các instance phía sau. Đặt `profile_complete=false`.
4. Compressed bytes nhỏ có thể mở rộng thành dữ liệu lớn; phải đo **uncompressed bytes thực**, giới hạn CPU/time và parser resources riêng.
5. Không, trừ khi có **raw archive đầy đủ đã được xác minh** qua kênh riêng. Nếu chỉ giữ prefix, ghi rõ `prefix_hash`, `full_raw_hash=UNKNOWN`.
6. `String.length()` là số **UTF-16 code units**, Unicode codepoints là một khái niệm khác, UTF-8 bytes lại khác. Raw JSON literal có thể chứa escape sequences, whitespace/quotes/encoding khác sau decode.
7. Retry có giới hạn/backoff, giữ raw/provenance và checker build, `CHECK_ERROR`/technical hold, không phát hành rule bắt buộc chưa chạy; sau recovery tạo evaluation mới với kết quả đáng tin.

### Đáp án D — Fanout và grain đúng

1. **120 order lines** nhưng `120×2×3=720` rows sau cross join.
2. **240 discount entries** và **360 tax allocation entries**.
3. `maxItems=100` **FAIL** vì 120 > 100; `maxDiscountsPerLine=5` **PASS** vì mỗi line chỉ có 2 discounts, giả sử đều đúng kiểu.
4. Item có `discounts=[]` sẽ **mất khỏi kết quả** của `CROSS JOIN discounts`, gây false incompleteness ở grain order line.
5. `LEFT JOIN LATERAL ... ON TRUE` giữ parent; khi child rỗng, `COUNT(*)` có thể là 1 nhưng `COUNT(child)` là 0. Với JSON null là giá trị JSONB, cần phân biệt **SQL NULL** và **JSON null**.
6. Ví dụ PK: `orders(tenant,order_id)`; `order_lines(tenant,order_id,line_id)`; `line_discounts(tenant,order_id,line_id,discount_id_or_index)`; `line_taxes(tenant,order_id,line_id,tax_id_or_index)`. Nếu sử dụng index làm key, version hóa/reorder semantics và kiểm stable identity.
7. Một SKU có thể xuất hiện ở nhiều order lines hợp lệ (theo kho, lot, giá, fulfillment), nên `COUNT(DISTINCT sku)` có thể nhỏ hơn số dòng hàng.
8. Ít nhất: SKU/quantity validity, amount accuracy, child-parent referential consistency, duplicate operation/line uniqueness, expected sources/completeness và timeliness.

### Đáp án E — Phân trang chưa đủ và duplicate keys

1. Ngày đầu nhận **2.000 physical array entries**; page2 có 100 IDs trùng page1 nên **1.900 distinct IDs**.
2. Keyset coverage `1.900/2.500 = 76%`.
3. Page3 có 500 new IDs nên tổng physical entries **2.500**, distinct IDs **2.400**, keyset coverage `2.400/2.500 = 96%`. Vẫn **thiếu 100 unique expected IDs**, dù tổng physical item count bằng 2.500.
4. **Không.** Final marker là bằng chứng một tuyến pagination hoàn tất; vẫn phải đối soát expected distinct keys/manifest và sự nhất quán snapshot.
5. **PAGE_PAYLOAD_CONFLICT** theo `(tenant,source,snapshot,page_key)`, giữ cả evidence và xác minh source; không `ON CONFLICT DO NOTHING`/overwrite im lặng.
6. Không. `next_token=null` có thể là final response hợp lệ, nhưng không chứng minh mọi expected business IDs đã có khi thiếu control manifest đáng tin.
7. Không. Cần **max_pages, total_bytes, total_nodes, total_distinct_keys, total_time** trên toàn assembled document.
8. Không. Backfill làm completeness ở snapshot mới tốt hơn nhưng không được thay **ready_at/deadline-as-of** của kỳ đã qua.

### Đáp án F — Kế hoạch triển khai

1. **Ingress** xác thực source/byte limits → **decompression caps/timeouts** → **stream parser limits/duplicate detection** → **path cardinality/tree profile** → **business DQ/lineage** → **source/product/security gates** → **atomic publish**.
2. Ghi rõ đơn vị: byte truyền; byte giải nén; max node depth (edges root0); total nodes; direct array elements; direct object properties; per-path valid business lines. Giữ full/partial status và policy version.
3. Registry theo asset/source/contract/usage/path/metric/min/max/null policy/applicability; wildcard phải có semantics **PER_INSTANCE** hoặc **AGGREGATE**.
4. Khi thấy vượt cap, ghi **confirmed limit breach** và lower bound với `profile_complete=false`. Khi parser/SQL outage trước khi kết luận, ghi `CHECK_ERROR`, không đặt zero values hoặc data FAIL bừa.
5. Bật duplicate-key detection **trước JSONB**, XML parser chặn external entity expansion/XXE và dùng resource caps; nếu thực sự làm việc trên graph references, đặt cycle detection/visited/budget theo identity.
6. Receipt theo transport identity + raw ref/hash; document theo source business identity/revision/snapshot; measurement theo evaluation/rule/path; decision theo policy/usage; quarantine theo logical identity/evidence với ACL/owner/SLA. Không dùng run ID thay business ID.
7. Per page: bytes, decoded size, depth, width, parse validity. Toàn snapshot: total pages/bytes/nodes, keyset completeness, duplicate pages/IDs, total business counts, source manifest và deadline.
8. Ví dụ: size limit−1/limit/limit+1, gzip bomb, nested depth cap, array empty vs missing/null, duplicate JSON key, malformed XML, SQL timeout, 100.000 pages, fanout, same-key retry, source missing, privacy suppression.
9. Idempotent event/operation identities, unique constraints, transactional outbox/inbox, provider tokens và reconciliation `UNKNOWN_EFFECT`; release không tự thực hiện payment/email hai lần.
10. Vì schema valid chỉ chứng minh một nhóm quy tắc cấu trúc; dữ liệu vẫn có thể thiếu source/key, sai giá trị, sai quan hệ, trùng operation, đến muộn hoặc bị quyền sử dụng hạn chế.

## 28. Checklist trước khi đưa giới hạn phân cấp vào production

### Định nghĩa và policy

- [ ] Đã xác định asset, source, tenant, intended usage, contract/schema version và owner.
- [ ] Đã ghi **root depth convention**, node types được tính, đơn vị bytes và meaning của array count.
- [ ] `minItems/maxItems` theo đường dẫn, trạng thái nghiệp vụ và điều kiện applicability; không áp một max cho mọi mảng.
- [ ] Có policies riêng cho missing property, null, empty array, wrong type và `NOT_APPLICABLE`.
- [ ] Có **resource caps** và **business DQ thresholds** tách riêng, đều có policy version/effective date.
- [ ] Có ngưỡng node count, depth, direct width, string/numeric token, wire/decoded bytes, page count và total assembly budget.
- [ ] Ngưỡng đã được profiling, load test và chủ sở hữu dữ liệu/security phê duyệt; không tự nới vì job lỗi.

### Ingress và parser

- [ ] Đo **actual wire bytes**, không chỉ đọc Content-Length.
- [ ] Giới hạn **actual decompressed bytes** và thời gian/CPU giải nén.
- [ ] Parser có nesting/token/string/number caps và xử lý duplicate object keys theo contract.
- [ ] Không materialize toàn tree trước khi kiểm resource admission.
- [ ] Dừng sớm khi thấy hard limit bị vượt; lưu lower bound, `profile_complete=false`.
- [ ] Parser timeout/OOM/SQL checker outage được phân biệt với data violation confirmed.
- [ ] Raw archive/provenance được quản lý an toàn; không bịa full hash cho raw chưa đọc hết.
- [ ] Có backpressure/quotas/retry caps cho oversized và poison messages.

### Đo cấu trúc và nghiệp vụ

- [ ] Đếm total nodes, max node depth, array width, object properties theo cùng định nghĩa.
- [ ] Từng path instance có evidence; wildcard rules không bị đánh giá bằng tổng thay per-instance.
- [ ] SQL gọi JSONB functions có guard type, không coi missing/null thành empty.
- [ ] SQL recursive profiling chỉ trên documents đã bounded; truncation/timeouts không thành full PASS.
- [ ] Tree walker Java có bounded traversal, không đệ quy không giới hạn.
- [ ] Đã kiểm per-element validity, unique business keys và parent-child consistency.
- [ ] Đã chống fanout khi flatten; order/line/discount/tax có grain/key riêng.
- [ ] Nếu nguồn phân trang/chunked, đã xác minh full snapshot/manifest và duplicate page IDs.

### Quyết định và giám sát

- [ ] Có registry **expected mandatory rules**, kết quả missing rule không suy PASS.
- [ ] Measurement state và decision outcome được lưu độc lập khi cần.
- [ ] Các violation có rule/version, instance path, observed value/lower bound, limit, reason code, evidence ref.
- [ ] Quarantine/reject/technical hold có owner/SLA, revalidation và audit.
- [ ] Replay/backfill không nhân logical document, case hay business side effects.
- [ ] Dashboard phân biệt physical receipts, parsed documents, source expected, full/partial profiles.
- [ ] Metrics có p50/p95/p99/max, measurement coverage, limit failures, CHECK_ERROR và pending counts.
- [ ] History as-of/deadline được giữ; late backfill không tự đổi SLA cũ.
- [ ] Quyền suppression/erasure và sensitive payload retention được kiểm trước publish/replay.
- [ ] Đã thử các ca giới hạn ±1, gzip bomb, deep/wide trees, missing/null/empty, pagination, race và critical errors.

## Ghi nhớ

- **Cardinality, nesting depth và byte size là ba đại lượng khác nhau**: mảng 2 phần tử không có nghĩa 2 business records; cây 17 nodes có thể sâu 5 mức; raw bytes không bằng JSONB storage bytes.
- **Root depth convention là một phần của contract**. Phải nói rõ root=0, tính cả scalar leaves hay chỉ containers, và kiểm mapping với parser library.
- **Thiếu trường, null, mảng rỗng và sai kiểu không được ép thành cùng một số 0**. `items=[]` có thể PASS ở DRAFT và FAIL ở PAID.
- **Đo trước khi cấp phát quá lớn**: chặn actual wire bytes, actual decoded bytes và parser nesting/token budgets, rồi mới kiểm business cardinality.
- **JSONB không giữ nguyên mọi đặc tính của raw JSON**, đặc biệt whitespace, order và duplicate object keys. Giữ raw reference/hash đúng nghĩa và kiểm duplicate ở parser khi contract yêu cầu.
- **Per-path rules và full-tree budgets bổ sung cho nhau**. Resource caps PASS không chứng minh group/member/items đúng nghiệp vụ.
- **Flatten và pagination cần kiểm grain/cross-page completeness**: phép join có thể nhân hàng, còn nhiều pages nhỏ vẫn có thể thiếu members hoặc vượt tổng budget.
- **Profile bị dừng sớm không phải profile đầy đủ**. Một violation đã thấy là bằng chứng FAIL; các giá trị chưa đo xong phải giữ UNKNOWN/partial, không điền 0 hay PASS.
- **Rerun, replay và backfill phải giữ identity/version, evidence, quyền và lịch sử timeliness**; không nhân side effects hay xóa dấu vết lỗi.
- Trong `DATA_QUALITY`, cấu trúc phân cấp chỉ đáng tin khi các kiểm soát số lượng, độ sâu và kích thước kết hợp với **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, cùng source/product gates có thể kiểm toán.
