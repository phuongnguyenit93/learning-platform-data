# Kiểm tra kiểu phần tử và cấu trúc không đồng nhất trong mảng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểu của mảng**, **kiểu của từng phần tử**, **hình dạng đối tượng**, **kiểu của các trường lồng nhau** và **ngữ nghĩa nghiệp vụ** trong dữ liệu JSON phân cấp.
2. Giải thích vì sao một mảng chứa hai kiểu cấu trúc khác nhau **không tự động sai**, nếu hợp đồng có quy tắc phân biệt rõ như `kind=product|fee`; và vì sao mảng “có vẻ đều là object” vẫn có thể không hợp lệ.
3. Kiểm tra **mảng vắng mặt, JSON null, SQL NULL, mảng rỗng, phần tử null, scalar và mảng lồng** theo các chính sách riêng, không tự ép về `[]`.
4. Thiết kế **discriminated union (tagged union)**, field bắt buộc/tùy chọn, danh sách field cho phép, miền kiểu, độ dài, regex, số nguyên chính xác và quy tắc khác nhau theo biến thể.
5. Phân biệt phần tử **không đồng nhất có chủ đích** với **schema drift, mixed-type corruption, sai ngữ nghĩa và bản ghi bị thiếu**.
6. Ghi lý do lỗi ở **đúng đường dẫn phần tử** (ví dụ `$.items[2].qty`), giữ raw, rule version, source identity và all-rule-results để phục vụ quarantine và sửa nguồn.
7. Hiểu hạn chế của `jsonb_typeof`, `jsonb_array_elements`, so sánh JSON/JSONB, cách giữ **số nguyên/decimal**, phân biệt field missing với explicit JSON null và bảo vệ truy vấn khỏi “cannot extract elements from a scalar”.
8. Thực hành **PostgreSQL** với bộ 20 đơn giả lập: 5 đơn đạt điều kiện, 15 đơn cần HOLD; các đơn đạt có **6 phần tử hợp lệ**, tổng **965 VND**.
9. Xây dựng validator tương đương bằng **Java 17 + Jackson**, kiểm tra sâu các nhánh product/fee, array tags, SKU trùng, trường lạ, đối soát tổng và không dùng floating point cho tiền.
10. Thiết kế profiling, metric/SLO, kiểm soát quarantine/replay, versioning, audit, bài tập, golden tests và checklist theo sáu chiều **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời.

## 1. Bối cảnh: mảng JSON không chỉ là một danh sách giá trị

Trong chương **Dữ liệu phân cấp** của module **DATA_QUALITY**, thông tin đơn hàng thường được gửi dưới dạng JSON:

~~~json
{
  "order_id": "O002",
  "declared_total_vnd": 350,
  "items": [
    {
      "kind": "product",
      "sku": "SKU-002",
      "qty": 1,
      "unit_price_vnd": 300
    },
    {
      "kind": "fee",
      "fee_code": "SHIPPING",
      "amount_vnd": 50
    }
  ]
}
~~~

Mảng `items` chứa hai object có **hình dạng khác nhau**. Đây không nhất thiết là dữ liệu lỗi: nghiệp vụ có thể cho phép cả **hàng hóa** và **phí** trong một danh sách, miễn là từng loại có một cấu trúc và cách tính tiền rõ.

Nhưng những mảng sau cần được phân loại khác nhau:

~~~json
["SKU-001", {"kind": "product", "sku": "SKU-002", "qty": 1, "unit_price_vnd": 50}]
~~~

~~~json
[null, {"kind": "fee", "fee_code": "SHIPPING", "amount_vnd": 50}]
~~~

~~~json
[[{"kind": "product", "sku": "SKU-001", "qty": 1, "unit_price_vnd": 50}]]
~~~

Đầu vào thứ nhất có phần tử scalar `string`, thứ hai có phần tử `null`, thứ ba có **mảng lồng không được khai báo**. Cả ba đều có thể parse JSON thành công, nhưng **không đáp ứng hợp đồng mảng phần tử object** trong bài.

**Thông điệp trọng tâm:** tính hợp lệ của JSON chỉ chứng minh cú pháp; đánh giá DATA_QUALITY còn phải kiểm tra **cấu trúc, kiểu lồng nhau, ngữ nghĩa, tính duy nhất, độ đầy đủ và độ chính xác**.

### 1.1. Sáu chiều chất lượng liên quan đến mảng

| Chiều | Ví dụ lỗi | Kiểm soát |
|---|---|---|
| **Completeness** | Trường `items` không có; thiếu một phần tử so với source manifest | Presence/expected length/coverage bằng chứng độc lập |
| **Validity** | `items` là string; `qty` là string; item null; tags có number | Kiểu chính xác, schema theo biến thể, grammar và miền |
| **Accuracy** | Tổng khai báo 200 nhưng tính từ items chỉ 160 | Đối soát arithmetic và nguồn độc lập |
| **Consistency** | Product thiếu `kind`, fee dùng trường của product, schema drift nguồn A/B | Contract version, discriminator, chuẩn tên trường |
| **Uniqueness** | Cùng SKU bị xuất hiện hai lần khi hợp đồng yêu cầu một dòng/SKU | Duplicate keys theo đúng grain |
| **Timeliness** | Bản lỗi bị HOLD quá lâu; correction về muộn làm báo cáo cũ sai | Quarantine SLA, correction/versioned restatement |

Một record có tất cả phần tử đúng kiểu **vẫn có thể chưa đủ dữ liệu** nếu nguồn đã bỏ sót một phần tử hợp lệ. Vì vậy không suy “mảng đã validate ⇒ completeness toàn nghiệp vụ 100%”.

## 2. Từ vựng: kiểu phần tử khác hình dạng phần tử

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **JSON type** | Loại cơ bản: object, array, string, number, boolean, null | `jsonb_typeof('[]'::jsonb) = 'array'` |
| **Array container type** | Kiểu của giá trị ở field dự kiến chứa danh sách | `"items":[]` là array |
| **Element type** | Kiểu JSON của từng phần tử trong array | Object, string, null, array |
| **Object shape** | Tên field + required/optional + kiểu từng field | Product có `sku/qty/unit_price_vnd` |
| **Tagged union** | Nhiều shape hợp lệ được chọn bằng discriminator | `kind="product"` hoặc `kind="fee"` |
| **Homogeneous array** | Các phần tử cùng một schema theo contract | `tags:["sale","new"]` |
| **Heterogeneous array** | Phần tử có các schema hoặc JSON types khác nhau | Product và fee objects |
| **Ragged array** | Mảng lồng có độ dài các mảng con khác nhau | `[[1,2],[3]]` |
| **Structural drift** | Nguồn thay schema/shape so với contract đã chốt | `qty` đổi từ number thành string |
| **Sparse/optional field** | Field có thể không hiện diện theo contract | Product có thể không có `tags` |
| **Explicit JSON null** | Key tồn tại với giá trị JSON null | `"tags":null` |
| **Missing field** | Object không có key | Product không có `qty` |
| **SQL NULL** | Không có giá trị ở tầng quan hệ SQL | `payload IS NULL`, khác JSON null |
| **Path-qualified error** | Rule failure kèm vị trí chính xác | `$.items[1].amount_vnd` |

### 2.1. Không đồng nhất không nhất thiết là lỗi

Giả sử mảng khai báo hợp đồng:

~~~text
items: Array<Product | Fee>

Product:
  kind="product"
  sku: string
  qty: integer
  unit_price_vnd: integer
  tags?: Array<string>

Fee:
  kind="fee"
  fee_code: enum
  amount_vnd: integer
  description?: string
~~~

Thì các phần tử product và fee **khác shape** nhưng có thể cùng hợp lệ. Điều quan trọng không phải “mọi object có cùng field hay không”, mà là **mỗi object có khớp ít nhất một nhánh được phép và có discriminator rõ ràng không**.

Ngược lại, một object có `kind="product"` nhưng thiếu `qty`, hoặc dùng `amount_vnd` thay `unit_price_vnd`, là lỗi dù nó vẫn là JSON object.

### 2.2. Cùng JSON type nhưng không cùng miền nghiệp vụ

Các giá trị sau đều thuộc JSON type `number`:

~~~json
[2, 2.5, -1, 0, 1000000000000]
~~~

Nếu `qty` phải là số nguyên từ 1 đến 1.000, chỉ `2` hợp lệ. Check `jsonb_typeof(qty) = 'number'` **không đủ**. Cần miền, độ chính xác và chính sách overflow.

Tương tự, `"SKU-001"` và `""` đều là string; chỉ chuỗi đúng pattern được chấp nhận.

## 3. Hợp đồng mẫu: mảng đơn hàng có hai biến thể

Ta dùng một **hợp đồng v1** do ví dụ đặt ra, không suy từ thư mục/source metadata ngoài bài.

### 3.1. Root order

~~~yaml
root_type: object
required:
  order_id: string matching "^O[0-9]{3}$"
  declared_total_vnd: positive integral JSON number, up to 1000000000000
  items: non-empty array
unknown_root_fields: reject
null_policy: explicit JSON null is NOT missing/optional
amount_currency: VND
~~~

`declared_total_vnd` là **tổng do producer khai báo**; ta kiểm tra nó bằng tổng các phần tử hợp lệ. Trong production, để kết luận chính xác với nghiệp vụ còn cần **reference độc lập**, không chỉ hai giá trị do cùng producer gửi.

### 3.2. Nhánh `product`

~~~json
{
  "kind": "product",
  "sku": "SKU-001",
  "qty": 2,
  "unit_price_vnd": 100,
  "tags": ["sale", "new"]
}
~~~

| Field | Bắt buộc? | Kiểu | Miền / luật |
|---|---|---|---|
| `kind` | Có | string | Chính xác `"product"` |
| `sku` | Có | string | `^SKU-[0-9]{3}$` |
| `qty` | Có | number nguyên về giá trị | 1–1.000 |
| `unit_price_vnd` | Có | number nguyên về giá trị | 1–1.000.000.000 |
| `tags` | Không | array | Nếu có phải là array (không null) |
| `tags[i]` | Nếu tags có phần tử | string | Chữ thường: `^[a-z][a-z0-9_-]{0,19}$`; không trùng trong một item |

Nhánh product **không** cho field lạ theo contract v1. `tags` vắng mặt là hợp lệ, `tags:[]` cũng hợp lệ (không có tag), còn `tags:null` hoặc `tags:["sale",42]` **không** hợp lệ.

Tổng đóng góp của product:

\[
amount_{\mathrm{product}}=qty\times unit\_price\_vnd.
\]

### 3.3. Nhánh `fee`

~~~json
{
  "kind": "fee",
  "fee_code": "SHIPPING",
  "amount_vnd": 50,
  "description": "Standard delivery"
}
~~~

| Field | Bắt buộc? | Kiểu | Miền / luật |
|---|---|---|---|
| `kind` | Có | string | Chính xác `"fee"` |
| `fee_code` | Có | string | `SHIPPING` hoặc `HANDLING` |
| `amount_vnd` | Có | number nguyên về giá trị | 1–1.000.000.000 |
| `description` | Không | string | Nếu hiện diện phải không rỗng/không chỉ whitespace |

`amount_vnd` là đóng góp trực tiếp của fee. Nhánh fee không được có `qty/sku/unit_price_vnd` trừ khi hợp đồng được nâng version rõ ràng. Tương tự, product không được tự dùng `fee_code`.

### 3.4. Quy tắc ở cấp mảng và root

1. `items` là **bắt buộc**, kiểu array, và phải có ít nhất một phần tử.
2. Mọi phần tử phải là **JSON object**; không nhận string, number, boolean, JSON null hoặc nested array.
3. Mọi object phải có `kind` string và thuộc tập `product|fee`.
4. Một `sku` product chỉ được xuất hiện **một lần trong một order** theo *giả định riêng của bài*.
5. Các tag trong **cùng một product** không được lặp.
6. Các field lạ bị đánh dấu `UNEXPECTED_FIELD` trong **strict mode** của hợp đồng v1.
7. Toàn bộ số tiền và số lượng dùng số **nguyên chính xác**, không ép từ string và không làm tròn số thập phân.
8. Tổng tính từ items phải bằng `declared_total_vnd`; nếu có **bất kỳ lỗi cấu trúc nào**, không công bố tổng như một kết quả đã được xác minh.
9. Quá trình validation **không sửa raw JSON**; chỉ tạo candidate, rule results, disposition và evidence.
10. Cần source manifest/record expected count và reference độc lập trước khi tuyên bố completeness/accuracy toàn nguồn.

**Giới hạn:** nhiều hệ thống hợp pháp cho phép cùng SKU xuất hiện trên nhiều dòng (khuyến mại, fulfillment riêng, tách lô). Khi đó **quy tắc unique SKU của bài phải thay đổi** thành khóa dòng thực sự, không áp dụng mù quáng.

## 4. Mảng vắng mặt, null, rỗng và sai kiểu: bốn tình huống khác nhau

### 4.1. Trường không tồn tại

~~~json
{"order_id":"O021","declared_total_vnd":10}
~~~

Không có key `items`. Đây là `MISSING_ITEMS` — vi phạm completeness của field bắt buộc.

### 4.2. Trường có JSON null

~~~json
{"order_id":"O007","declared_total_vnd":10,"items":null}
~~~

Key tồn tại nhưng giá trị **JSON null**. Theo hợp đồng của bài, lỗi `ITEMS_NULL`. Nó **không** được biến thành mảng rỗng chỉ để tránh lỗi parser.

### 4.3. Mảng rỗng

~~~json
{"order_id":"O006","declared_total_vnd":10,"items":[]}
~~~

Kiểu container đúng là array, nhưng **độ dài bằng 0** và hợp đồng yêu cầu có ít nhất một dòng: `ITEMS_EMPTY`.

Nếu một nguồn hợp pháp có đơn hàng không có sản phẩm/phí (ví dụ draft), phải thiết kế **policy theo trạng thái đơn hàng**, không kết luận mọi mảng rỗng trên toàn thế giới là lỗi.

### 4.4. Trường tồn tại nhưng không phải array

~~~json
{"order_id":"O008","declared_total_vnd":10,"items":"SKU-008"}
~~~

Đây là `ITEMS_NOT_ARRAY`. Không nên tự bọc thành `["SKU-008"]`, vì vẫn sai element contract và che nguồn sai schema.

### 4.5. Khi dữ liệu nằm ở PostgreSQL JSONB

| Biểu thức | Ý nghĩa |
|---|---|
| `payload ? 'items'` | Object có key `items` không? |
| `jsonb_typeof(payload->'items')` | Kiểu JSON của giá trị tại key |
| `payload->'items' IS NULL` | SQL NULL, thường khi key vắng mặt |
| `jsonb_typeof(payload->'items') = 'null'` | Key có giá trị JSON null |
| `jsonb_array_length(payload->'items')` | Chỉ an toàn nếu giá trị thực là JSON array |
| `jsonb_array_elements(payload->'items')` | Chỉ an toàn nếu đã guard array type |

**Không** làm `COALESCE(payload->'items','[]'::jsonb)` rồi tuyên bố mọi trường thiếu/null đều trở thành array hợp lệ; nó có thể làm mất khác biệt quan trọng trong kết quả kiểm tra.

## 5. Kiểm tra kiểu phần tử với đường dẫn chính xác

### 5.1. Vì sao kiểm tra mỗi container là chưa đủ?

Mảng dưới đây có container là array:

~~~json
[
  {"kind":"product","sku":"SKU-009","qty":1,"unit_price_vnd":10},
  "SKU-010",
  null,
  [{"kind":"fee","fee_code":"SHIPPING","amount_vnd":10}]
]
~~~

Nhưng từng vị trí có cấu trúc khác nhau. Với index bắt đầu từ **0**, ta cần những lỗi:

~~~text
$.items[1] -> ELEMENT_NOT_OBJECT
$.items[2] -> NULL_ITEM
$.items[3] -> NESTED_ARRAY_ITEM
~~~

Phần tử 0 đạt nhánh product; **cả root vẫn phải HOLD** vì các phần tử còn lại không đạt. Tránh “lọc bỏ phần tử xấu rồi tính tổng phần tốt” nếu consumer không biết rằng đơn hàng đang bị thiếu tiền/dòng.

### 5.2. Kiểm tra đúng thứ tự

Một pipeline an toàn:

1. Xác thực root object và các field bắt buộc.
2. Xác thực `items` có tồn tại và là array.
3. Kiểm tra array length theo miền.
4. Expand theo ordinality và ghi **index 0-based**.
5. Xác thực từng element JSON type.
6. Xác thực discriminator `kind` và chọn nhánh schema.
7. Xác thực required/optional fields, unknown keys và typed domain.
8. Xác thực arrays lồng như `tags`, kiểu từng tag và uniqueness.
9. Kiểm tra uniqueness ở cấp order (SKU/line identity theo contract).
10. Chỉ khi các ràng buộc cần thiết đều PASS mới đối soát tổng và quyết định publication.

### 5.3. Thu thập mọi lỗi hoặc fail-fast?

**Fail-fast** có ích khi kiểu container sai khiến không thể đi sâu. Nhưng trong một array object hợp lệ, nên thu thập **nhiều lỗi theo path** nếu an toàn và chi phí hợp lý. Ví dụ:

~~~json
{
  "kind":"product",
  "sku":"bad",
  "qty":"2",
  "unit_price_vnd":-10,
  "tags":["promo",null]
}
~~~

Có thể tạo nhiều failures:

~~~text
$.items[0].sku -> SKU_INVALID
$.items[0].qty -> QTY_INVALID
$.items[0].unit_price_vnd -> PRICE_INVALID
$.items[0].tags[1] -> TAG_ELEMENT_INVALID
~~~

Không nên chỉ giữ nhãn chung `INVALID_ITEM`; thiếu path và mã lý do khiến owner không biết cần sửa trường nào.

Tuy vậy, khi phần tử là string/null/nested array, validator cần dừng kiểm tra field bên trong **phần tử ấy**, không cố truy cập `item.sku` và sinh hàng loạt lỗi vô nghĩa.

### 5.4. Path phải đi cùng source identity

Path `$.items[2].qty` chỉ có nghĩa khi gắn với **source/delivery ID, order ID, payload version và raw pointer**. Khi nguồn sắp xếp lại phần tử, index có thể đổi; ở production nên lưu cả **line ID ổn định** nếu hợp đồng có trường đó.

Đừng dùng JSONPath hoặc raw payload làm label metric có cardinality cực lớn; dùng reason/schema/source nhóm ở dashboard, giữ path chi tiết trong exception ledger có phân quyền.

## 6. Cấu trúc không đồng nhất có chủ đích và schema drift

### 6.1. Tagged union hợp lệ

~~~json
[
  {"kind":"product","sku":"SKU-001","qty":2,"unit_price_vnd":100},
  {"kind":"fee","fee_code":"SHIPPING","amount_vnd":50}
]
~~~

Đây là một mảng **không đồng nhất về shape** nhưng **đúng hợp đồng**, vì `kind` chọn luật áp cho từng phần tử.

Không có quy tắc toàn cục “mảng phải chứa object giống hệt nhau”. Chính **schema công bố cho từng đường dẫn** mới quyết định.

### 6.2. Trộn scalar và object thường là lỗi khi hợp đồng là object-union

~~~json
[
  {"kind":"product","sku":"SKU-001","qty":1,"unit_price_vnd":10},
  "SKU-002"
]
~~~

Nếu producer định cho phép shorthand string (ví dụ chỉ mang SKU), phải ban hành schema v2 với **quy tắc chuyển đổi không mất nghĩa**, default qty và reference đã được phê duyệt. Không tự coi string là product hợp lệ chỉ vì có thể parse bằng regex.

### 6.3. Thay schema nhưng không đổi version

Giả sử một nguồn đột ngột gửi:

~~~json
{"kind":"product","sku":"SKU-001","quantity":"2","unitPrice":100}
~~~

Trong v1, `qty` và `unit_price_vnd` bị thiếu, `quantity`/`unitPrice` là field lạ. Đây là **structural drift**. Không tự đổi tên kiểu “best effort” nếu chưa có source mapping/effective date/accuracy evidence.

Nên theo dõi:
- Tỷ lệ lỗi theo `source × contract_version × field_path × reason`.
- New key frequency, missing key rate, element type distribution.
- Tỷ lệ mỗi union branch (product/fee).
- Sự thay đổi đột ngột về array length, nested depth và null rate.
- Số producer version hiện diện đồng thời và thời điểm chuyển.

### 6.4. Union không có discriminator rõ ràng

Nếu muốn đoán nhánh từ việc có `sku` hay `fee_code`, một object chứa cả hai sẽ **mơ hồ**. Ưu tiên trường `kind` bắt buộc. Với schema kiểu `oneOf`, cần xác định đúng một nhánh, không âm thầm nhận một object khớp nhiều schema theo phiên bản.

## 7. Phần tử tùy chọn không đồng nghĩa các kiểu tùy tiện

### 7.1. Optional field: vắng mặt được, null chưa chắc được

Product có thể không có `tags`:

~~~json
{"kind":"product","sku":"SKU-003","qty":3,"unit_price_vnd":100}
~~~

Hoặc có tags rỗng:

~~~json
{"kind":"product","sku":"SKU-005","qty":1,"unit_price_vnd":40,"tags":[]}
~~~

Cả hai hợp lệ. Nhưng `"tags":null` là **TAGS_NOT_ARRAY** theo v1, không xem là absent.

### 7.2. Array tags cũng cần kiểm tra phần tử

Ví dụ:

~~~json
{"kind":"product","sku":"SKU-018","qty":1,"unit_price_vnd":10,"tags":["promo",42]}
~~~

`tags` là array nhưng `tags[1]` là number, không phải string: `TAG_ELEMENT_INVALID`.

Ví dụ khác:

~~~json
{"kind":"product","sku":"SKU-019","qty":1,"unit_price_vnd":30,"tags":["promo","promo"]}
~~~

Từng tag đúng kiểu nhưng mảng có **duplicate**: `TAG_DUPLICATE`. Quy tắc uniqueness này độc lập với việc `sku` có trùng trong items hay không.

### 7.3. Nested arrays không mặc nhiên sai với mọi hợp đồng

Nếu schema có trường `matrix: Array<Array<number>>` thì mảng lồng là hợp lệ ở **đúng path**. Nhưng `items` của bài là `Array<Product|Fee>`, nên mảng lồng xuất hiện trực tiếp ở `items[i]` phải bị từ chối.

Với matrix/ragged array, có thể cần riêng:
- Quy tắc số hàng/cột hoặc cho phép ragged.
- Kiểu các phần tử cấp hai.
- Kích thước/depth tối đa.
- Số chiều, đơn vị, hình dạng tương thích.
- Ràng buộc chỉ mục và mức thiếu.

Không áp một quy tắc “không được nested array” trên mọi cột JSON.

## 8. Số nguyên, số thập phân và sai lệch giữa parser

### 8.1. JSON number không tự là số nguyên hợp lệ

Các ví dụ:

~~~json
{"qty": 2}
~~~

~~~json
{"qty": 2.0}
~~~

~~~json
{"qty": 2.5}
~~~

Theo **hợp đồng mẫu**, giá trị được kiểm tra là **số nguyên về mặt toán học**: 2 và 2.0 đều biểu diễn số nguyên 2; 2.5 không. Nếu nguồn cần **token nguyên theo đúng biểu diễn chữ** (không nhận 2.0, 2e0), phải đặt **lexical-number contract**, giữ raw token và dùng parser hỗ trợ kiểm tra token.

PostgreSQL `jsonb` có thể chuẩn hóa một phần cách biểu diễn JSON number. Jackson có thể phân biệt node integer/floating dựa trên token/option. Hai hệ thống cần cùng một **chính sách ngữ nghĩa**, không một bên kiểm tra `isIntegralNumber` còn bên kia kiểm tra `numeric=trunc(numeric)` rồi tuyên bố quyết định giống nhau cho mọi payload.

### 8.2. Không ép từ string

Giá trị `"2"` là JSON **string**, không phải number, dù convert thành số được. Nếu v1 yêu cầu number, nó là `QTY_INVALID`. Chỉ cho phép chuyển đổi khi contract/version phê duyệt và lưu candidate riêng.

### 8.3. Tránh kiểu double cho tiền

Dùng PostgreSQL `NUMERIC` và Java `BigDecimal` cho phép toán chính xác. Không dùng `double` để nhân số lượng với tiền rồi so bình đẳng tuyệt đối. Bài dùng VND nguyên, nên số lớn cần miền rõ và tránh integer overflow.

Một số tiền `declared_total_vnd` đúng về cấu trúc vẫn phải được kiểm tra:

\[
\mathrm{calculatedTotal} =
\sum_{\mathrm{product}} qty\times unit\_price\_vnd
+\sum_{\mathrm{fee}} amount\_vnd.
\]

Nếu cấu trúc có lỗi, **không tự tính và công bố từ phần còn hợp lệ như tổng đầy đủ**.

### 8.4. Tránh làm nổ bộ nhớ/CPU bởi arrays bất thường

Trước khi mở rộng mảng, cần có:
- Giới hạn kích thước payload (bytes), phần tử tối đa và nesting depth.
- Giới hạn số errors phát ra trong một payload.
- Streaming parser nếu tài liệu lớn; không buộc phải materialize toàn bộ.
- Chặn recursive depth vượt ngưỡng, tránh DoS từ dữ liệu lỗi.
- Quarantine một phần tử lỗi không được làm mất sự kiện nguồn nguyên vẹn.

Một nguyên tắc an toàn là **validate container/length trước, rồi mới expand**, với resource budget và circuit breaker rõ.

## 9. Kiểm soát source, snapshot và tính tái lập

Một đánh giá nghiêm túc cần metadata:

~~~yaml
data_product: order-lines
contract_version: v1
root_path: "$"
items_path: "$.items"
element_union: ["product","fee"]
discriminator: "kind"
strict_unknown_fields: true
null_policy: explicit_null_invalid_for_required_and_optional_fields
snapshot_id: demo-orders-v1
reference_snapshot_id: authoritative-ledger-v1
rule_set_version: dq-hier-v1
evaluation_cutoff_utc: "2026-12-09T12:00:00Z"
identity_grain: one_source_order_event
currency: VND
~~~

Trong ví dụ, ta chứng minh **cú pháp/structure/field domains/declared total** trên bộ giả lập. Muốn tuyên bố doanh thu thật chính xác, reference phải độc lập và phù hợp `as_of`, không lấy chính declared_total và elements từ cùng producer làm “đối soát độc lập”.

### 9.1. Raw bất biến, candidate và publication tách nhau

~~~mermaid
flowchart TD
    A["Nguồn JSON gốc + manifest"] --> B["Raw immutable + source identity"]
    B --> C{"Root/items container hợp lệ?"}
    C -->|Không| H["HOLD + path + reason + owner"]
    C -->|Có| D["Expand items WITH ORDINALITY"]
    D --> E["Validate JSON type và tagged union fields"]
    E --> F{"Các phần tử và duplicate rules PASS?"}
    F -->|Không| H
    F -->|Có| G["Compute total NUMERIC/BigDecimal"]
    G --> I{"Declared total / reference gates PASS?"}
    I -->|Không| H
    I -->|Có| J["ACCEPT candidate + lineage"]
    H --> K["Quarantine, remediation, versioned replay"]
    J --> L["Idempotent publish + SLI/SLO"]
    K --> M["Correction -> revalidate -> restate"]
~~~

### 9.2. Row accounting không chỉ là số element được expand

Một root có `items=null` **không tạo item rows khi expand có guard**. Điều đó không có nghĩa root biến mất khỏi population. Cần **LEFT JOIN/exception ledger** để tất cả root deliveries được phân loại.

Nếu chỉ dùng:

~~~sql
FROM raw
CROSS JOIN LATERAL jsonb_array_elements(raw.payload->'items')
~~~

với dữ liệu bất thường, query có thể lỗi khi gặp non-array, hoặc loại hết root với `items=[]` khỏi kết quả, làm KPI đẹp giả. Bài sẽ sử dụng guard array và tách root-level issues.

## 10. Bộ dữ liệu thực hành: 20 đơn, một hợp đồng và nhiều dạng lỗi

### 10.1. Phạm vi và giả định

- Có **20 physical order deliveries** tên D01–D20; mỗi delivery là một đơn O001–O020 khác nhau.
- Dữ liệu JSON hợp cú pháp; một phần có **cấu trúc không hợp đồng**. Ví dụ này chưa có JSON text parse lỗi ở tầng container; trường hợp parse lỗi có bài tập riêng.
- Hai nhánh hợp lệ: `product` và `fee`. Một array được phép trộn chúng theo `kind`.
- Tổng tính từ phần tử chỉ được phát hành khi **toàn bộ required structural/semantic checks PASS**.
- Phép đối chiếu `declared_total_vnd` và computed sum là **internal reconciliation**; muốn xác minh với hệ thống kế toán còn cần nguồn chuẩn độc lập.
- Với product, `qty`/`unit_price_vnd` và fee `amount_vnd` là number nguyên dương, không nhận string/boolean/null.
- Ngữ nghĩa arrays của bài là **strict contract v1**. Policy khác có thể chấp nhận mảng rỗng, optional null hoặc nhiều SKU trùng, nhưng phải khai báo/version lại.

### 10.2. Hai ví dụ được chấp nhận

Đơn có hai product/fee variants hợp lệ:

~~~json
{
  "order_id":"O002",
  "declared_total_vnd":350,
  "items":[
    {"kind":"product","sku":"SKU-002","qty":1,"unit_price_vnd":300},
    {"kind":"fee","fee_code":"SHIPPING","amount_vnd":50}
  ]
}
~~~

Đơn chỉ có fee hợp lệ:

~~~json
{
  "order_id":"O004",
  "declared_total_vnd":75,
  "items":[
    {"kind":"fee","fee_code":"HANDLING","amount_vnd":75,"description":"Packing"}
  ]
}
~~~

Cả hai **ACCEPT** dù không phải mọi đơn đều có cùng thành phần; sự khác nhau nằm **trong phạm vi union contract**, không phải schema drift.

### 10.3. Golden matrix của 20 deliveries

| Delivery | Order | Đặc điểm | Kết quả chính |
|---|---|---|---|
| D01 | O001 | Product qty2 × unit100, total200 | ACCEPT |
| D02 | O002 | Product300 + fee SHIPPING50 | ACCEPT |
| D03 | O003 | Product qty3 × 100, tags sale/new | ACCEPT |
| D04 | O004 | Chỉ có fee HANDLING75 | ACCEPT |
| D05 | O005 | Product qty1 × 40, `tags:[]` | ACCEPT |
| D06 | O006 | `items:[]` | ITEMS_EMPTY |
| D07 | O007 | `items:null` | ITEMS_NULL |
| D08 | O008 | `items:"not an array"` | ITEMS_NOT_ARRAY |
| D09 | O009 | `items:["SKU-009"]` | ELEMENT_NOT_OBJECT |
| D10 | O010 | `items:[null]` | NULL_ITEM |
| D11 | O011 | `items:[[{"kind":"product",...}]]` | NESTED_ARRAY_ITEM |
| D12 | O012 | Product thiếu `qty` | MISSING_QTY |
| D13 | O013 | Product `qty:"2"` | QTY_INVALID |
| D14 | O014 | Product `qty:1.5` | QTY_INVALID |
| D15 | O015 | `kind:"coupon"` chưa được khai báo | UNKNOWN_KIND |
| D16 | O016 | Fee thiếu `amount_vnd` | MISSING_AMOUNT |
| D17 | O017 | Hai product trùng SKU | DUPLICATE_SKU |
| D18 | O018 | `tags:["promo",42]` | TAG_ELEMENT_INVALID |
| D19 | O019 | `tags:["promo","promo"]` | TAG_DUPLICATE |
| D20 | O020 | Product 2×80=160 nhưng declared200 | TOTAL_MISMATCH |

Kết quả mong đợi:

\[
N_{\mathrm{raw}}=20=5\ \mathrm{ACCEPT}+15\ \mathrm{HOLD}.
\]

Năm accepted orders có lần lượt **1, 2, 1, 1, 1 line items**, cộng **6 line items hợp lệ và công bố được**. Tổng:

\[
200+350+300+75+40=\mathbf{965\ VND}.
\]

Nếu đếm **mọi element** ở các mảng nguồn thực sự là array (kể cả các element sai kiểu), số phần tử là **19**. Số này **không** đồng nghĩa có 19 dòng hợp lệ, vì nhiều đơn chứa lỗi và không được công bố.

### 10.4. Ranh giới của ví dụ

- Không gọi ACCEPT là chứng chỉ accuracy nghiệp vụ tuyệt đối: chưa có independent settlement ledger.
- Không cho 15 đơn HOLD biến mất khỏi denominator của các metric về chất lượng nguồn.
- Không auto-fix `"2"` thành number2, `qty:1.5` thành1/2 hoặc tự gộp duplicate SKU.
- Không thay `items:null` bằng `[]` hoặc suy một object đơn lẻ là một phần tử mảng.
- Không coi `D17 DUPLICATE_SKU` là lỗi trong mọi ứng dụng; đây là yêu cầu **theo hợp đồng một dòng/SKU của bài**.

## 11. PostgreSQL: tạo raw JSONB, kiểm tra container và array elements

Phần thực hành dùng PostgreSQL với `JSONB` và các hàm lõi phổ biến. **Chạy các khối trong cùng một session**, vì ví dụ dùng bảng tạm `TEMP TABLE` và hàm trong schema tạm `pg_temp`. Không chỉnh sửa bảng khác.

### 11.1. Bảng 20 tài liệu raw

~~~sql
CREATE TEMP TABLE dq_hier_raw (
    delivery_id TEXT PRIMARY KEY,
    payload JSONB NOT NULL
);

INSERT INTO dq_hier_raw (delivery_id,payload) VALUES
('D01',
 '{"order_id":"O001","declared_total_vnd":200,
   "items":[{"kind":"product","sku":"SKU-001",
             "qty":2,"unit_price_vnd":100}]}'::jsonb),
('D02',
 '{"order_id":"O002","declared_total_vnd":350,
   "items":[{"kind":"product","sku":"SKU-002",
             "qty":1,"unit_price_vnd":300},
            {"kind":"fee","fee_code":"SHIPPING",
             "amount_vnd":50}]}'::jsonb),
('D03',
 '{"order_id":"O003","declared_total_vnd":300,
   "items":[{"kind":"product","sku":"SKU-003",
             "qty":3,"unit_price_vnd":100,
             "tags":["sale","new"]}]}'::jsonb),
('D04',
 '{"order_id":"O004","declared_total_vnd":75,
   "items":[{"kind":"fee","fee_code":"HANDLING",
             "amount_vnd":75,"description":"Packing"}]}'::jsonb),
('D05',
 '{"order_id":"O005","declared_total_vnd":40,
   "items":[{"kind":"product","sku":"SKU-005",
             "qty":1,"unit_price_vnd":40,"tags":[]}]}'::jsonb),
('D06',
 '{"order_id":"O006","declared_total_vnd":10,
   "items":[]}'::jsonb),
('D07',
 '{"order_id":"O007","declared_total_vnd":10,
   "items":null}'::jsonb),
('D08',
 '{"order_id":"O008","declared_total_vnd":10,
   "items":"not an array"}'::jsonb),
('D09',
 '{"order_id":"O009","declared_total_vnd":10,
   "items":["SKU-009"]}'::jsonb),
('D10',
 '{"order_id":"O010","declared_total_vnd":10,
   "items":[null]}'::jsonb),
('D11',
 '{"order_id":"O011","declared_total_vnd":10,
   "items":[[{"kind":"product","sku":"SKU-011",
              "qty":1,"unit_price_vnd":10}]]}'::jsonb),
('D12',
 '{"order_id":"O012","declared_total_vnd":10,
   "items":[{"kind":"product","sku":"SKU-012",
             "unit_price_vnd":10}]}'::jsonb),
('D13',
 '{"order_id":"O013","declared_total_vnd":20,
   "items":[{"kind":"product","sku":"SKU-013",
             "qty":"2","unit_price_vnd":10}]}'::jsonb),
('D14',
 '{"order_id":"O014","declared_total_vnd":15,
   "items":[{"kind":"product","sku":"SKU-014",
             "qty":1.5,"unit_price_vnd":10}]}'::jsonb),
('D15',
 '{"order_id":"O015","declared_total_vnd":10,
   "items":[{"kind":"coupon","amount_vnd":10}]}'::jsonb),
('D16',
 '{"order_id":"O016","declared_total_vnd":10,
   "items":[{"kind":"fee","fee_code":"SHIPPING"}]}'::jsonb),
('D17',
 '{"order_id":"O017","declared_total_vnd":30,
   "items":[{"kind":"product","sku":"SKU-017",
             "qty":1,"unit_price_vnd":10},
            {"kind":"product","sku":"SKU-017",
             "qty":1,"unit_price_vnd":20}]}'::jsonb),
('D18',
 '{"order_id":"O018","declared_total_vnd":10,
   "items":[{"kind":"product","sku":"SKU-018",
             "qty":1,"unit_price_vnd":10,
             "tags":["promo",42]}]}'::jsonb),
('D19',
 '{"order_id":"O019","declared_total_vnd":30,
   "items":[{"kind":"product","sku":"SKU-019",
             "qty":1,"unit_price_vnd":30,
             "tags":["promo","promo"]}]}'::jsonb),
('D20',
 '{"order_id":"O020","declared_total_vnd":200,
   "items":[{"kind":"product","sku":"SKU-020",
             "qty":2,"unit_price_vnd":80}]}'::jsonb);
~~~

Không có lệnh làm thay đổi các payload sau khi insert. Mỗi lần source correction nên là một **delivery/version riêng có lineage**, không sửa raw để làm các chỉ số đẹp hơn.

### 11.2. Profiling container, missing/null/empty

~~~sql
SELECT
    r.delivery_id,
    r.payload ? 'items' AS key_exists,
    jsonb_typeof(r.payload->'items') AS items_type,
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN jsonb_array_length(r.payload->'items')
    END AS array_length
FROM dq_hier_raw AS r
ORDER BY r.delivery_id;
~~~

Các hàng đáng chú ý:

~~~text
D05 key_exists=true,  items_type=array,  array_length=1
D06 key_exists=true,  items_type=array,  array_length=0
D07 key_exists=true,  items_type=null,   array_length=NULL
D08 key_exists=true,  items_type=string, array_length=NULL
~~~

Ở dòng D07, `items_type=null` là **chuỗi mô tả kiểu JSON null do `jsonb_typeof` trả về**, không phải SQL NULL. Nếu một root thiếu key `items`, `items_type` là SQL NULL.

### 11.3. Expand mảng an toàn và giữ root có vấn đề

~~~sql
SELECT
    r.delivery_id,
    t.ordinality - 1 AS element_index_zero_based,
    jsonb_typeof(t.elem) AS element_type,
    t.elem
FROM dq_hier_raw AS r
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS t(elem,ordinality) ON TRUE
ORDER BY r.delivery_id,t.ordinality;
~~~

D06, D07 và D08 **vẫn có dòng đại diện root** do `LEFT JOIN LATERAL`, với `elem` và `ordinality` là SQL NULL. **Không** kết luận phần tử `NULL_ELEMENT` từ dòng placeholder này; đó chỉ là hàng không có element để join.

Riêng D10, mảng thực chứa JSON null: `jsonb_typeof(t.elem)='null'`, ordinal=1, khác hoàn toàn placeholder do left join.

**Guard bằng `CASE` ở đây chỉ bảo vệ thao tác expand khỏi lỗi runtime, không biến trường sai kiểu thành hợp lệ.** Cần root-level issue riêng cho D06/D07/D08.

### 11.4. Phân bố kiểu của các elements thực

~~~sql
WITH expanded AS (
    SELECT
      r.delivery_id,
      t.elem, t.ordinality
    FROM dq_hier_raw AS r
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
          WHEN jsonb_typeof(r.payload->'items')='array'
            THEN r.payload->'items'
          ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS t(elem,ordinality)
)
SELECT
    jsonb_typeof(elem) AS element_type,
    COUNT(*) AS element_count
FROM expanded
GROUP BY jsonb_typeof(elem)
ORDER BY element_type;
~~~

Đếm trên các element thật, không trên các placeholder của `LEFT JOIN`. Kỳ vọng tổng **19** phần tử, gồm cả object, string, JSON null và nested array.

Một biểu đồ “99% object” dù có thể đúng về tần suất **không tự xác minh** rằng các object đó có fields đúng và tổng tiền đúng.

### 11.5. Phát hiện field `kind` và nhánh thiếu

~~~sql
SELECT
    r.delivery_id,
    t.ordinality - 1 AS item_index,
    jsonb_typeof(t.elem) AS element_type,
    CASE
      WHEN jsonb_typeof(t.elem)='object'
        THEN t.elem->>'kind'
    END AS kind_text
FROM dq_hier_raw AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS t(elem,ordinality)
ORDER BY r.delivery_id,t.ordinality;
~~~

`kind_text` có thể là SQL NULL nếu object thiếu `kind`, hoặc nếu element không phải object. Để phân biệt, cần kết hợp **element_type** với **key existence** ở đúng scope.

## 12. PostgreSQL: helper kiểm tra number nguyên chính xác

### 12.1. Guard kiểu trước khi cast

Hàm dưới nhận JSON number có giá trị **nguyên về mặt toán học** trong một khoảng giới hạn. Không ép JSON string thành numeric.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_integral_range(
    v JSONB,
    lower_bound NUMERIC,
    upper_bound NUMERIC
)
RETURNS BOOLEAN
LANGUAGE SQL
IMMUTABLE
AS $dq_numeric$
    SELECT CASE
      WHEN jsonb_typeof(v)='number' THEN
        (v #>> '{}')::numeric
          BETWEEN lower_bound AND upper_bound
        AND
        (v #>> '{}')::numeric =
          trunc((v #>> '{}')::numeric)
      ELSE FALSE
    END;
$dq_numeric$;
~~~

Cách dùng:

~~~sql
SELECT
    pg_temp.dq_integral_range('2'::jsonb,1,1000)
        AS two_ok,
    pg_temp.dq_integral_range('2.0'::jsonb,1,1000)
        AS two_point_zero_ok,
    pg_temp.dq_integral_range('2.5'::jsonb,1,1000)
        AS fractional_fail,
    pg_temp.dq_integral_range('"2"'::jsonb,1,1000)
        AS string_fail,
    pg_temp.dq_integral_range('true'::jsonb,1,1000)
        AS boolean_fail,
    pg_temp.dq_integral_range('null'::jsonb,1,1000)
        AS json_null_fail;
~~~

Kỳ vọng lần lượt **true, true, false, false, false, false**.

**Lưu ý:** PostgreSQL JSONB lưu number bằng biểu diễn numeric, không phải luôn giữ nguyên lexeme đã nhập. Với hợp đồng yêu cầu phân biệt `2` với `2.0` hoặc `2e0`, hãy kiểm tra ngay ở **raw parser/token level**, trước khi chuyển thành JSONB. Hàm này xác định tính nguyên theo giá trị.

### 12.2. Tại sao không dùng `(v #>> '{}')::int` trực tiếp?

Nếu v là string `"oops"` hay một số vượt miền integer, cast có thể raise exception; một vài dữ liệu lỗi có thể làm hỏng cả batch. Helper chỉ cast khi JSON type là `number`; nó dùng `NUMERIC` để giữ số chính xác và kiểm tra giới hạn trước các phép toán về sau.

Với payload extremely large hoặc malicious, ngoài helper còn cần **giới hạn bytes, nesting, thời gian đánh giá và số errors**. PostgreSQL JSONB tự giới hạn numeric có thể parse, nhưng điều đó không thay resource budget của pipeline.

## 13. PostgreSQL: validator root và từng phần tử theo tagged union

### 13.1. Hàm phát **nhiều** lỗi kèm JSONPath

Hàm `pg_temp.dq_validate_order` trả về **0 hàng khi đạt tất cả điều kiện**, hoặc mỗi rule failure là một hàng `(reason_code,json_path)`. Nó chỉ đọc input, không sửa payload. Trong production nên có thêm `rule_id`, `severity`, `schema_version` và `evaluation_status`.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_validate_order(
    p JSONB
)
RETURNS TABLE (
    reason_code TEXT,
    json_path TEXT
)
LANGUAGE plpgsql
AS $dq_validate$
DECLARE
    r RECORD;
    tag_rec RECORD;
    key_name TEXT;
    v_items JSONB;
    v_item JSONB;
    v_index INTEGER;
    v_kind TEXT;
    v_sku TEXT;
    v_qty NUMERIC;
    v_price NUMERIC;
    v_fee NUMERIC;
    v_declared NUMERIC;
    v_calculated NUMERIC := 0;
    v_issue_count INTEGER := 0;
    v_seen_skus TEXT[] := ARRAY[]::TEXT[];
    v_seen_tags TEXT[];
    v_tag TEXT;
BEGIN
    -- Root must be a JSON object.
    IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN
        reason_code := 'ROOT_NOT_OBJECT';
        json_path := '$';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Root key and declared amount validations.
    IF NOT (p ? 'order_id') THEN
        reason_code := 'MISSING_ORDER_ID';
        json_path := '$.order_id';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSIF jsonb_typeof(p->'order_id') <> 'string'
       OR (p->>'order_id') !~ '^O[0-9]{3}$' THEN
        reason_code := 'ORDER_ID_INVALID';
        json_path := '$.order_id';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    END IF;

    IF NOT (p ? 'declared_total_vnd') THEN
        reason_code := 'MISSING_DECLARED_TOTAL';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSIF NOT pg_temp.dq_integral_range(
        p->'declared_total_vnd', 1, 1000000000000
    ) THEN
        reason_code := 'DECLARED_TOTAL_INVALID';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
        v_issue_count := v_issue_count+1;
    ELSE
        v_declared :=
            (p->>'declared_total_vnd')::NUMERIC;
    END IF;

    -- Strict root schema: extra root keys are invalid.
    FOR key_name IN SELECT jsonb_object_keys(p)
    LOOP
        IF key_name NOT IN (
            'order_id','declared_total_vnd','items'
        ) THEN
            reason_code := 'UNEXPECTED_ROOT_FIELD';
            json_path := '$.' || key_name;
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
        END IF;
    END LOOP;

    -- Container check: distinguish missing, JSON null, wrong type.
    IF NOT (p ? 'items') THEN
        reason_code := 'MISSING_ITEMS';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    ELSIF jsonb_typeof(p->'items')='null' THEN
        reason_code := 'ITEMS_NULL';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    ELSIF jsonb_typeof(p->'items') <> 'array' THEN
        reason_code := 'ITEMS_NOT_ARRAY';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    END IF;

    v_items := p->'items';

    IF jsonb_array_length(v_items)=0 THEN
        reason_code := 'ITEMS_EMPTY';
        json_path := '$.items';
        RETURN NEXT;
        RETURN;
    END IF;

    -- With array type established, it is safe to expand.
    FOR r IN
        SELECT
            x.elem,
            x.ord - 1 AS idx
        FROM jsonb_array_elements(v_items)
             WITH ORDINALITY AS x(elem,ord)
        ORDER BY x.ord
    LOOP
        v_item := r.elem;
        v_index := r.idx;
        v_qty := NULL;
        v_price := NULL;
        v_fee := NULL;

        IF jsonb_typeof(v_item)='null' THEN
            reason_code := 'NULL_ITEM';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item)='array' THEN
            reason_code := 'NESTED_ARRAY_ITEM';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item) <> 'object' THEN
            reason_code := 'ELEMENT_NOT_OBJECT';
            json_path := format(
                '$.items[%s]',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        IF NOT (v_item ? 'kind') THEN
            reason_code := 'MISSING_KIND';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        ELSIF jsonb_typeof(v_item->'kind') <> 'string' THEN
            reason_code := 'KIND_INVALID';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        v_kind := v_item->>'kind';
        IF v_kind NOT IN ('product','fee') THEN
            reason_code := 'UNKNOWN_KIND';
            json_path := format(
                '$.items[%s].kind',v_index);
            RETURN NEXT;
            v_issue_count := v_issue_count+1;
            CONTINUE;
        END IF;

        IF v_kind='product' THEN
            -- No uncontracted keys in product v1.
            FOR key_name IN
                SELECT jsonb_object_keys(v_item)
            LOOP
                IF key_name NOT IN (
                    'kind','sku','qty',
                    'unit_price_vnd','tags'
                ) THEN
                    reason_code := 'UNEXPECTED_FIELD';
                    json_path := format(
                        '$.items[%s].%s',
                        v_index,key_name);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END LOOP;

            IF NOT (v_item ? 'sku') THEN
                reason_code := 'MISSING_SKU';
                json_path := format(
                    '$.items[%s].sku',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF jsonb_typeof(v_item->'sku') <> 'string'
               OR (v_item->>'sku') !~ '^SKU-[0-9]{3}$' THEN
                reason_code := 'SKU_INVALID';
                json_path := format(
                    '$.items[%s].sku',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_sku := v_item->>'sku';

                IF v_sku = ANY(v_seen_skus) THEN
                    reason_code := 'DUPLICATE_SKU';
                    json_path := format(
                        '$.items[%s].sku',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                ELSE
                    v_seen_skus :=
                        array_append(v_seen_skus,v_sku);
                END IF;
            END IF;

            IF NOT (v_item ? 'qty') THEN
                reason_code := 'MISSING_QTY';
                json_path := format(
                    '$.items[%s].qty',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'qty',1,1000
            ) THEN
                reason_code := 'QTY_INVALID';
                json_path := format(
                    '$.items[%s].qty',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_qty := (v_item->>'qty')::NUMERIC;
            END IF;

            IF NOT (v_item ? 'unit_price_vnd') THEN
                reason_code := 'MISSING_PRICE';
                json_path := format(
                    '$.items[%s].unit_price_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'unit_price_vnd',1,1000000000
            ) THEN
                reason_code := 'PRICE_INVALID';
                json_path := format(
                    '$.items[%s].unit_price_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_price :=
                    (v_item->>'unit_price_vnd')::NUMERIC;
            END IF;

            IF v_item ? 'tags' THEN
                IF jsonb_typeof(v_item->'tags') <> 'array' THEN
                    reason_code := 'TAGS_NOT_ARRAY';
                    json_path := format(
                        '$.items[%s].tags',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                ELSE
                    v_seen_tags := ARRAY[]::TEXT[];
                    FOR tag_rec IN
                        SELECT
                            t.tag_value,
                            t.ord - 1 AS idx
                        FROM jsonb_array_elements(
                            v_item->'tags'
                        ) WITH ORDINALITY
                          AS t(tag_value,ord)
                        ORDER BY t.ord
                    LOOP
                        IF jsonb_typeof(
                            tag_rec.tag_value
                        ) <> 'string' THEN
                            reason_code := 'TAG_ELEMENT_INVALID';
                            json_path := format(
                                '$.items[%s].tags[%s]',
                                v_index,tag_rec.idx);
                            RETURN NEXT;
                            v_issue_count := v_issue_count+1;
                        ELSIF (tag_rec.tag_value #>> '{}')
                            !~ '^[a-z][a-z0-9_-]{0,19}$' THEN
                            reason_code := 'TAG_ELEMENT_INVALID';
                            json_path := format(
                                '$.items[%s].tags[%s]',
                                v_index,tag_rec.idx);
                            RETURN NEXT;
                            v_issue_count := v_issue_count+1;
                        ELSE
                            v_tag := (
                                tag_rec.tag_value #>> '{}'
                            );
                            IF v_tag = ANY(v_seen_tags) THEN
                                reason_code := 'TAG_DUPLICATE';
                                json_path := format(
                                    '$.items[%s].tags[%s]',
                                    v_index,tag_rec.idx);
                                RETURN NEXT;
                                v_issue_count := v_issue_count+1;
                            ELSE
                                v_seen_tags :=
                                    array_append(v_seen_tags,v_tag);
                            END IF;
                        END IF;
                    END LOOP;
                END IF;
            END IF;

            IF v_qty IS NOT NULL AND v_price IS NOT NULL
            THEN
                v_calculated :=
                    v_calculated + v_qty*v_price;
            END IF;

        ELSIF v_kind='fee' THEN
            FOR key_name IN
                SELECT jsonb_object_keys(v_item)
            LOOP
                IF key_name NOT IN (
                    'kind','fee_code',
                    'amount_vnd','description'
                ) THEN
                    reason_code := 'UNEXPECTED_FIELD';
                    json_path := format(
                        '$.items[%s].%s',
                        v_index,key_name);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END LOOP;

            IF NOT (v_item ? 'fee_code') THEN
                reason_code := 'MISSING_FEE_CODE';
                json_path := format(
                    '$.items[%s].fee_code',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF jsonb_typeof(
                v_item->'fee_code'
            ) <> 'string'
               OR v_item->>'fee_code' NOT IN (
                   'SHIPPING','HANDLING'
               ) THEN
                reason_code := 'FEE_CODE_INVALID';
                json_path := format(
                    '$.items[%s].fee_code',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            END IF;

            IF NOT (v_item ? 'amount_vnd') THEN
                reason_code := 'MISSING_AMOUNT';
                json_path := format(
                    '$.items[%s].amount_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSIF NOT pg_temp.dq_integral_range(
                v_item->'amount_vnd',1,1000000000
            ) THEN
                reason_code := 'AMOUNT_INVALID';
                json_path := format(
                    '$.items[%s].amount_vnd',v_index);
                RETURN NEXT;
                v_issue_count := v_issue_count+1;
            ELSE
                v_fee :=
                    (v_item->>'amount_vnd')::NUMERIC;
            END IF;

            IF v_item ? 'description' THEN
                IF jsonb_typeof(
                    v_item->'description'
                ) <> 'string'
                   OR btrim(
                       v_item->>'description'
                   ) = '' THEN
                    reason_code := 'DESCRIPTION_INVALID';
                    json_path := format(
                        '$.items[%s].description',v_index);
                    RETURN NEXT;
                    v_issue_count := v_issue_count+1;
                END IF;
            END IF;

            IF v_fee IS NOT NULL THEN
                v_calculated := v_calculated + v_fee;
            END IF;
        END IF;
    END LOOP;

    -- Compare totals only when structure and all domains passed.
    IF v_issue_count=0
       AND v_declared IS NOT NULL
       AND v_calculated <> v_declared THEN
        reason_code := 'TOTAL_MISMATCH';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
    END IF;
END;
$dq_validate$;
~~~

### 13.2. Những quyết định về validation cần hiểu rõ

- **Missing vs null:** dùng `?` để xác minh key tồn tại, rồi `jsonb_typeof` để xác minh kiểu.
- **Fail-safe container:** nếu `items` không là array, hàm không chạy `jsonb_array_elements` nên không phát sinh runtime error do scalar.
- **Path 0-based:** `WITH ORDINALITY` của PostgreSQL bắt đầu từ 1, trừ 1 trước khi ghi `$.items[i]`.
- **Tagged union:** `kind` chọn nhánh product hoặc fee; unknown kind bị HOLD.
- **Optional tags:** absent hợp lệ; present JSON null không hợp lệ. Bản tags chứa number hoặc duplicate vẫn tạo lỗi theo index.
- **Trùng SKU:** `v_seen_skus` chỉ trong một root; không đánh giá SKU giống nhau giữa hai đơn khác nhau là duplicate toàn nguồn.
- **All failures:** một object sai nhiều fields có thể phát nhiều dòng lỗi; một phần tử không phải object thì không cố truy cập field con của nó.
- **Số chính xác:** `NUMERIC` tính `qty × price` và cộng fee, kiểm tra total chỉ sau khi các rule cần thiết PASS.
- **Không sửa raw:** validator chỉ trả lỗi. Không biến qty string thành number hoặc lọc phần tử sai ra khỏi đơn để công bố phần còn lại.
- **Strict unknown fields:** root/product/fee field lạ bị HOLD trong v1. Một môi trường muốn forward-compatible cần policy extension/field namespace và contract version khác.

Hàm minh họa không giới hạn độ dài mảng hoặc số lỗi. Production phải áp **max payload bytes, max array length, max nested depth, error cap, execution timeout** ở tầng ingress/validator, đặc biệt với payload do bên ngoài kiểm soát.

### 13.3. Kiểm thử thêm trên function mà không thay dữ liệu raw

~~~sql
-- D11: nested array element; expected NESTED_ARRAY_ITEM.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O011","declared_total_vnd":10,
    "items":[[{"kind":"product","sku":"SKU-011",
               "qty":1,"unit_price_vnd":10}]]}'::jsonb
);

-- Missing vs JSON null are distinct:
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":null}'::jsonb
);

-- Optional tags JSON null is NOT optional absence.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"product","sku":"SKU-021",
              "qty":1,"unit_price_vnd":10,
              "tags":null}]}'::jsonb
);

-- Missing discriminator, unknown field, boolean amount.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"sku":"SKU-021",
              "qty":1,"unit_price_vnd":10}]}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"product","sku":"SKU-021",
              "qty":1,"unit_price_vnd":10,
              "debug":true}]}'::jsonb
);

SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O021","declared_total_vnd":10,
    "items":[{"kind":"fee","fee_code":"SHIPPING",
              "amount_vnd":true}]}'::jsonb
);
~~~

Kỳ vọng lần lượt `NESTED_ARRAY_ITEM`, `MISSING_ITEMS`, `ITEMS_NULL`, `TAGS_NOT_ARRAY`, `MISSING_KIND`, `UNEXPECTED_FIELD`, `AMOUNT_INVALID`. Các ví dụ trong mục này là **query kiểm thử riêng**, không làm tăng số delivery 20 của dataset chính.

## 14. PostgreSQL: kết quả từng rule và quyết định ở grain đơn hàng

### 14.1. View lỗi và đường dẫn

~~~sql
CREATE TEMP VIEW dq_hier_issues AS
SELECT
    r.delivery_id,
    e.reason_code,
    e.json_path
FROM dq_hier_raw AS r
CROSS JOIN LATERAL pg_temp.dq_validate_order(
    r.payload
) AS e;
~~~

Hàm validator **trả 0 dòng với đơn hợp lệ**, nhiều dòng nếu một đơn vi phạm nhiều rule. Bảng raw là nguồn làm mẫu số; không dùng danh sách lỗi làm danh sách duy nhất các đơn đã nhận.

~~~sql
CREATE TEMP VIEW dq_hier_decisions AS
SELECT
    r.delivery_id,
    r.payload->>'order_id' AS order_id,
    (
        SELECT COUNT(*)
        FROM dq_hier_issues AS i
        WHERE i.delivery_id=r.delivery_id
    ) AS issue_count,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dq_hier_issues AS i
        WHERE i.delivery_id=r.delivery_id
    ) THEN 'HOLD' ELSE 'ACCEPT' END
        AS disposition
FROM dq_hier_raw AS r;
~~~

Truy vấn từ `dq_hier_raw` giữ đủ **mọi root D01–D20**, kể cả `items:[]` hoặc `items:null`; một `CROSS JOIN jsonb_array_elements` trực tiếp có thể loại mất các root này.

### 14.2. Golden issues theo đường dẫn

~~~sql
SELECT
    delivery_id,
    reason_code,
    json_path
FROM dq_hier_issues
ORDER BY delivery_id,json_path,reason_code;
~~~

| Delivery | Reason code | JSONPath |
|---|---|---|
| D06 | ITEMS_EMPTY | `$.items` |
| D07 | ITEMS_NULL | `$.items` |
| D08 | ITEMS_NOT_ARRAY | `$.items` |
| D09 | ELEMENT_NOT_OBJECT | `$.items[0]` |
| D10 | NULL_ITEM | `$.items[0]` |
| D11 | NESTED_ARRAY_ITEM | `$.items[0]` |
| D12 | MISSING_QTY | `$.items[0].qty` |
| D13 | QTY_INVALID | `$.items[0].qty` |
| D14 | QTY_INVALID | `$.items[0].qty` |
| D15 | UNKNOWN_KIND | `$.items[0].kind` |
| D16 | MISSING_AMOUNT | `$.items[0].amount_vnd` |
| D17 | DUPLICATE_SKU | `$.items[1].sku` |
| D18 | TAG_ELEMENT_INVALID | `$.items[0].tags[1]` |
| D19 | TAG_DUPLICATE | `$.items[0].tags[1]` |
| D20 | TOTAL_MISMATCH | `$.declared_total_vnd` |

D01–D05 **không** có lỗi. Nếu một phần tử có 4 lỗi, `dq_hier_issues` ghi 4 rows nhưng đó vẫn chỉ là **một order HOLD**. Dùng `COUNT(DISTINCT delivery_id)` nếu muốn số root bị ảnh hưởng.

### 14.3. Row accounting và profiling

~~~sql
SELECT
    COUNT(*) AS raw_orders,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPT'
    ) AS accepted_orders,
    COUNT(*) FILTER (
      WHERE disposition='HOLD'
    ) AS held_orders,
    SUM(issue_count) AS issue_rows
FROM dq_hier_decisions;

SELECT
    reason_code,
    COUNT(*) AS issues,
    COUNT(DISTINCT delivery_id) AS affected_orders
FROM dq_hier_issues
GROUP BY reason_code
ORDER BY issues DESC,reason_code;
~~~

Kỳ vọng:

~~~text
raw_orders=20
accepted_orders=5
held_orders=15
issue_rows=15
QTY_INVALID=2 issues; all other reason codes=1
~~~

Công thức tổng quát:

\[
N_{\mathrm{raw}}=N_{\mathrm{ACCEPT}}+N_{\mathrm{HOLD}}.
\]

Không luôn luôn có `issue_rows=held_orders`, vì một đơn thực có thể sai nhiều vị trí.

### 14.4. Không “fix” bằng cách xóa lỗi

Nếu một order có 3 items và một item lỗi, lọc bỏ item lỗi rồi tính tổng hai item còn lại **không chứng minh đơn hàng đầy đủ**. Với ví dụ tài chính, toàn bộ order là **HOLD** cho tới khi sửa nguồn hoặc có correction được phê duyệt.

Một sản phẩm analytics ít rủi ro có thể công bố partial data nhưng phải ghi `PARTIAL/PROVISIONAL`, số phần tử bị loại, sample size và danh sách ảnh hưởng, không im lặng coi như đầy đủ.

## 15. PostgreSQL: chỉ tính tiền các dòng thuộc đơn hợp lệ

### 15.1. Materialize accepted subset rồi expand

~~~sql
CREATE TEMP VIEW dq_hier_accepted_lines AS
WITH accepted AS MATERIALIZED (
    SELECT
        r.delivery_id,
        r.payload
    FROM dq_hier_raw AS r
    JOIN dq_hier_decisions AS d
      ON d.delivery_id=r.delivery_id
    WHERE d.disposition='ACCEPT'
)
SELECT
    a.delivery_id,
    a.payload->>'order_id' AS order_id,
    x.ord - 1 AS element_index,
    x.item->>'kind' AS kind,
    CASE
      WHEN x.item->>'kind'='product' THEN
        (x.item->>'qty')::NUMERIC
        * (x.item->>'unit_price_vnd')::NUMERIC
      WHEN x.item->>'kind'='fee' THEN
        (x.item->>'amount_vnd')::NUMERIC
    END AS contribution_vnd
FROM accepted AS a
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(a.payload->'items')='array'
        THEN a.payload->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS x(item,ord);
~~~

Cách lọc trước rồi expand có ý nghĩa: **CAST numeric chỉ áp trên order đã qua validator**. `MATERIALIZED` bảo đảm accepted CTE có ranh giới rõ trong PostgreSQL phiên bản hỗ trợ, còn `CASE` bảo vệ call `jsonb_array_elements` khỏi future refactor nhầm container.

Nếu cần hiệu suất/sự bền vững production, ghi candidate và rule results trong một **durable evaluation table** với `source_event_id,rule_version,reference_version`; view ví dụ không phải một transaction vận hành thực tế.

### 15.2. Tổng theo nhánh và trên tất cả đơn accepted

~~~sql
SELECT
    kind,
    COUNT(*) AS line_count,
    SUM(contribution_vnd) AS amount_vnd
FROM dq_hier_accepted_lines
GROUP BY kind
ORDER BY kind;

SELECT
    COUNT(*) AS accepted_line_count,
    COUNT(DISTINCT delivery_id) AS accepted_orders,
    SUM(contribution_vnd) AS accepted_amount_vnd
FROM dq_hier_accepted_lines;
~~~

Kết quả:

~~~text
fee:     2 lines, 125 VND
product: 4 lines, 840 VND

accepted_line_count=6
accepted_orders=5
accepted_amount_vnd=965
~~~

### 15.3. Đối soát nội bộ từng đơn

~~~sql
SELECT
    r.delivery_id,
    r.payload->>'order_id' AS order_id,
    (r.payload->>'declared_total_vnd')::NUMERIC
        AS declared_vnd,
    SUM(l.contribution_vnd) AS calculated_vnd,
    (r.payload->>'declared_total_vnd')::NUMERIC
        = SUM(l.contribution_vnd) AS reconciled
FROM dq_hier_raw AS r
JOIN dq_hier_accepted_lines AS l
  ON l.delivery_id=r.delivery_id
GROUP BY r.delivery_id,r.payload
ORDER BY r.delivery_id;
~~~

Kết quả:

~~~text
D01: declared200, calculated200, true
D02: declared350, calculated350, true
D03: declared300, calculated300, true
D04: declared75,  calculated75,  true
D05: declared40,  calculated40,  true
~~~

D20 có declared200 trong khi product 2×80=160, nên **TOTAL_MISMATCH**, không được xuất hiện trong accepted lines.

### 15.4. Phân biệt expanded elements và accepted lines

~~~sql
WITH elements AS (
  SELECT r.delivery_id, x.item
  FROM dq_hier_raw AS r
  CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
  ) AS x(item)
)
SELECT
  COUNT(*) AS all_array_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='object'
  ) AS object_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='array'
  ) AS nested_array_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='string'
  ) AS string_elements,
  COUNT(*) FILTER (
    WHERE jsonb_typeof(item)='null'
  ) AS json_null_elements
FROM elements;
~~~

Kỳ vọng:

~~~text
all_array_elements=19
object_elements=16
nested_array_elements=1
string_elements=1
json_null_elements=1
~~~

**19 phần tử thực được expand** khác **6 dòng hợp lệ của năm đơn được chấp nhận**. Trộn hai đại lượng sẽ tạo metric sai grain; vì vậy dashboard nên nêu rõ `physical roots / physical array elements / accepted roots / accepted lines`.

## 16. Reference độc lập và cửa kiểm soát công bố

### 16.1. Reference mock cho accepted subset

Giả định một ledger **độc lập** đã xác nhận totals của năm order có cấu trúc hợp lệ:

~~~sql
CREATE TEMP TABLE dq_hier_reference (
  order_id TEXT PRIMARY KEY,
  ledger_total_vnd NUMERIC(20,0) NOT NULL
    CHECK (ledger_total_vnd > 0)
);

INSERT INTO dq_hier_reference VALUES
  ('O001',200),('O002',350),('O003',300),
  ('O004',75),('O005',40);
~~~

**Giả định quan trọng:** Bảng demo này là đại diện một nguồn chứng cứ bên ngoài; production phải kiểm tra `snapshot_id, completeness, as_of, owner, currency`. Không lấy `declared_total_vnd` từ raw làm ledger rồi gọi phép so sánh là accuracy độc lập.

### 16.2. Đối soát tham chiếu

~~~sql
WITH accepted_totals AS (
  SELECT
    order_id,
    SUM(contribution_vnd) AS calculated_vnd
  FROM dq_hier_accepted_lines
  GROUP BY order_id
)
SELECT
  a.order_id,
  a.calculated_vnd,
  l.ledger_total_vnd,
  CASE
    WHEN l.order_id IS NULL
      THEN 'HOLD_REFERENCE_MISSING'
    WHEN a.calculated_vnd=l.ledger_total_vnd
      THEN 'READY_FOR_OTHER_GATES'
    ELSE 'HOLD_ACCURACY_MISMATCH'
  END AS reference_check
FROM accepted_totals AS a
LEFT JOIN dq_hier_reference AS l
  ON l.order_id=a.order_id
ORDER BY a.order_id;
~~~

Năm đơn trả `READY_FOR_OTHER_GATES`. **Đây chưa đồng nghĩa PUBLISHED**: còn phải kiểm tra source completeness, uniqueness liên nguồn, timeliness, authorization và các CDE hard gates.

### 16.3. Tránh gộp lỗi hệ thống với lỗi dữ liệu

- Reference trả thành công nhưng không có key trong snapshot final: `REFERENCE_NOT_FOUND`.
- Reference API timeout, auth failure hoặc HTTP 503: `ERROR_EVALUATING/REFERENCE_UNAVAILABLE`.
- Reference snapshot chưa đạt cut-off: `UNKNOWN_PENDING_REFERENCE`.
- Reference đầy đủ nhưng tiền khác: `ACCURACY_MISMATCH`.
- Business correction được duyệt: tạo version mới và revalidate, không sửa raw lịch sử.

**Hệ thống đánh giá bị lỗi** không được tự biến thành trạng thái PASS, cũng không được quy lỗi cho producer khi chưa có bằng chứng.

## 17. Java 17 + Jackson: validator mảng có tagged union

### 17.1. Chuẩn bị

Java SE 17 không có JSON parser chuẩn tích hợp, nên phần này dùng **Jackson Databind 2.x**. Nếu sử dụng Maven, ví dụ dependency:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

Version trên chỉ minh họa bản tương thích Java 17; production phải dùng phiên bản thư viện/BOM đã được tổ chức phê duyệt và cập nhật bảo mật. Lưu lớp bên dưới dưới tên `EventTypeArrayValidator.java` trong project đã có dependency.

**Ý nghĩa kiểm tra số:** Jackson `JsonNode.isNumber()` đảm bảo JSON type là number; `decimalValue()` và `stripTrailingZeros()` kiểm tra tính nguyên **về giá trị**, giống helper PostgreSQL. Hai trường hợp `qty:2` và `qty:2.0` được chấp nhận nếu nằm trong miền; `qty:"2"` hoặc `qty:2.5` bị từ chối. Cấu hình parser dùng BigDecimal/BigInteger để không phụ thuộc `double` trong tiền và count.

### 17.2. Chương trình Java 17 hoàn chỉnh

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class EventTypeArrayValidator {

    private static final Set<String> ROOT_FIELDS =
        Set.of("order_id","declared_total_vnd","items");

    private static final Set<String> PRODUCT_FIELDS =
        Set.of(
            "kind","sku","qty","unit_price_vnd","tags"
        );

    private static final Set<String> FEE_FIELDS =
        Set.of(
            "kind","fee_code","amount_vnd","description"
        );

    private static final Set<String> FEE_CODES =
        Set.of("SHIPPING","HANDLING");

    private static final BigDecimal ZERO =
        BigDecimal.ZERO;
    private static final BigDecimal MAX_DECLARED =
        new BigDecimal("1000000000000");
    private static final BigDecimal MAX_QTY =
        new BigDecimal("1000");
    private static final BigDecimal MAX_PRICE =
        new BigDecimal("1000000000");

    record Case(String deliveryId, String json) {}
    record Issue(String reasonCode, String jsonPath) {}

    record Validation(
        List<Issue> issues,
        BigDecimal acceptedTotalVnd
    ) {
        boolean accepted() {
            return issues.isEmpty();
        }
    }

    static void fail(
        List<Issue> issues, String reason, String path
    ) {
        issues.add(new Issue(reason,path));
    }

    static boolean integralInRange(
        JsonNode node,
        BigDecimal min,
        BigDecimal max
    ) {
        if (node == null || !node.isNumber()) {
            return false;
        }

        BigDecimal n = node.decimalValue();
        return n.compareTo(min) >= 0
            && n.compareTo(max) <= 0
            && n.stripTrailingZeros().scale() <= 0;
    }

    static boolean correctText(
        JsonNode node, String regex
    ) {
        return node != null
            && node.isTextual()
            && node.asText().matches(regex);
    }

    static void unknownFields(
        JsonNode objectNode,
        Set<String> allowed,
        String basePath,
        String errorCode,
        List<Issue> issues
    ) {
        Iterator<String> names = objectNode.fieldNames();
        while (names.hasNext()) {
            String name = names.next();
            if (!allowed.contains(name)) {
                fail(issues,errorCode,
                    basePath+"."+name);
            }
        }
    }

    static Validation validate(JsonNode root) {
        List<Issue> issues = new ArrayList<>();
        BigDecimal total = ZERO;

        if (root == null || !root.isObject()) {
            fail(issues,"ROOT_NOT_OBJECT","$");
            return new Validation(List.copyOf(issues),null);
        }

        // Validate all root metadata before entering items.
        JsonNode order = root.get("order_id");
        if (order == null) {
            fail(issues,"MISSING_ORDER_ID",
                "$.order_id");
        } else if (!correctText(
            order,"O[0-9]{3}"
        )) {
            fail(issues,"ORDER_ID_INVALID",
                "$.order_id");
        }

        JsonNode declared =
            root.get("declared_total_vnd");
        if (declared == null) {
            fail(issues,"MISSING_DECLARED_TOTAL",
                "$.declared_total_vnd");
        } else if (!integralInRange(
            declared,BigDecimal.ONE,MAX_DECLARED
        )) {
            fail(issues,"DECLARED_TOTAL_INVALID",
                "$.declared_total_vnd");
        }

        unknownFields(
            root,ROOT_FIELDS,"$",
            "UNEXPECTED_ROOT_FIELD",issues
        );

        JsonNode items = root.get("items");
        if (items == null) {
            fail(issues,"MISSING_ITEMS","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (items.isNull()) {
            fail(issues,"ITEMS_NULL","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (!items.isArray()) {
            fail(issues,"ITEMS_NOT_ARRAY","$.items");
            return new Validation(List.copyOf(issues),null);
        }
        if (items.isEmpty()) {
            fail(issues,"ITEMS_EMPTY","$.items");
            return new Validation(List.copyOf(issues),null);
        }

        Set<String> seenSkus = new HashSet<>();
        for (int i=0; i<items.size(); i++) {
            JsonNode item = items.get(i);
            String path = "$.items["+i+"]";

            if (item.isNull()) {
                fail(issues,"NULL_ITEM",path);
                continue;
            }
            if (item.isArray()) {
                fail(issues,"NESTED_ARRAY_ITEM",path);
                continue;
            }
            if (!item.isObject()) {
                fail(issues,"ELEMENT_NOT_OBJECT",path);
                continue;
            }

            JsonNode kindNode = item.get("kind");
            if (kindNode == null) {
                fail(issues,"MISSING_KIND",path+".kind");
                continue;
            }
            if (!kindNode.isTextual()) {
                fail(issues,"KIND_INVALID",path+".kind");
                continue;
            }

            String kind = kindNode.asText();
            if (!kind.equals("product")
                && !kind.equals("fee")) {
                fail(issues,"UNKNOWN_KIND",path+".kind");
                continue;
            }

            if (kind.equals("product")) {
                unknownFields(
                    item,PRODUCT_FIELDS,path,
                    "UNEXPECTED_FIELD",issues
                );

                JsonNode sku = item.get("sku");
                if (sku == null) {
                    fail(issues,"MISSING_SKU",
                        path+".sku");
                } else if (!correctText(
                    sku,"SKU-[0-9]{3}"
                )) {
                    fail(issues,"SKU_INVALID",
                        path+".sku");
                } else {
                    if (!seenSkus.add(sku.asText())) {
                        fail(issues,"DUPLICATE_SKU",
                            path+".sku");
                    }
                }

                BigDecimal qty = null;
                JsonNode qtyNode = item.get("qty");
                if (qtyNode == null) {
                    fail(issues,"MISSING_QTY",
                        path+".qty");
                } else if (!integralInRange(
                    qtyNode,BigDecimal.ONE,MAX_QTY
                )) {
                    fail(issues,"QTY_INVALID",
                        path+".qty");
                } else {
                    qty = qtyNode.decimalValue();
                }

                BigDecimal price = null;
                JsonNode priceNode =
                    item.get("unit_price_vnd");
                if (priceNode == null) {
                    fail(issues,"MISSING_PRICE",
                        path+".unit_price_vnd");
                } else if (!integralInRange(
                    priceNode,BigDecimal.ONE,MAX_PRICE
                )) {
                    fail(issues,"PRICE_INVALID",
                        path+".unit_price_vnd");
                } else {
                    price = priceNode.decimalValue();
                }

                JsonNode tags = item.get("tags");
                if (tags != null) {
                    if (!tags.isArray()) {
                        fail(issues,"TAGS_NOT_ARRAY",
                            path+".tags");
                    } else {
                        Set<String> seenTags =
                            new HashSet<>();
                        for (int t=0; t<tags.size(); t++) {
                            JsonNode tag = tags.get(t);
                            String tagPath =
                                path+".tags["+t+"]";
                            if (!correctText(
                                tag,
                                "[a-z][a-z0-9_-]{0,19}"
                            )) {
                                fail(issues,
                                    "TAG_ELEMENT_INVALID",
                                    tagPath);
                            } else if (!seenTags.add(
                                tag.asText()
                            )) {
                                fail(issues,
                                    "TAG_DUPLICATE",
                                    tagPath);
                            }
                        }
                    }
                }

                if (qty != null && price != null) {
                    total = total.add(
                        qty.multiply(price));
                }

            } else {
                unknownFields(
                    item,FEE_FIELDS,path,
                    "UNEXPECTED_FIELD",issues
                );

                JsonNode feeCode =
                    item.get("fee_code");
                if (feeCode == null) {
                    fail(issues,"MISSING_FEE_CODE",
                        path+".fee_code");
                } else if (!feeCode.isTextual()
                    || !FEE_CODES.contains(
                        feeCode.asText())) {
                    fail(issues,"FEE_CODE_INVALID",
                        path+".fee_code");
                }

                JsonNode amount =
                    item.get("amount_vnd");
                if (amount == null) {
                    fail(issues,"MISSING_AMOUNT",
                        path+".amount_vnd");
                } else if (!integralInRange(
                    amount,BigDecimal.ONE,MAX_PRICE
                )) {
                    fail(issues,"AMOUNT_INVALID",
                        path+".amount_vnd");
                } else {
                    total = total.add(
                        amount.decimalValue());
                }

                JsonNode description =
                    item.get("description");
                if (description != null) {
                    if (!description.isTextual()
                        || description.asText()
                            .isBlank()) {
                        fail(issues,"DESCRIPTION_INVALID",
                            path+".description");
                    }
                }
            }
        }

        if (issues.isEmpty()
            && declared != null
            && total.compareTo(
                declared.decimalValue()) != 0) {
            fail(issues,"TOTAL_MISMATCH",
                "$.declared_total_vnd");
        }

        // Do not expose partial amounts for an invalid order.
        return new Validation(
            List.copyOf(issues),
            issues.isEmpty() ? total : null
        );
    }

    static List<Case> sample() {
        return List.of(
            new Case("D01", """
                {"order_id":"O001","declared_total_vnd":200,
                 "items":[{"kind":"product","sku":"SKU-001",
                           "qty":2,"unit_price_vnd":100}]}
                """),
            new Case("D02", """
                {"order_id":"O002","declared_total_vnd":350,
                 "items":[{"kind":"product","sku":"SKU-002",
                           "qty":1,"unit_price_vnd":300},
                          {"kind":"fee","fee_code":"SHIPPING",
                           "amount_vnd":50}]}
                """),
            new Case("D03", """
                {"order_id":"O003","declared_total_vnd":300,
                 "items":[{"kind":"product","sku":"SKU-003",
                           "qty":3,"unit_price_vnd":100,
                           "tags":["sale","new"]}]}
                """),
            new Case("D04", """
                {"order_id":"O004","declared_total_vnd":75,
                 "items":[{"kind":"fee","fee_code":"HANDLING",
                           "amount_vnd":75,
                           "description":"Packing"}]}
                """),
            new Case("D05", """
                {"order_id":"O005","declared_total_vnd":40,
                 "items":[{"kind":"product","sku":"SKU-005",
                           "qty":1,"unit_price_vnd":40,
                           "tags":[]}]}
                """),
            new Case("D06", """
                {"order_id":"O006","declared_total_vnd":10,
                 "items":[]}
                """),
            new Case("D07", """
                {"order_id":"O007","declared_total_vnd":10,
                 "items":null}
                """),
            new Case("D08", """
                {"order_id":"O008","declared_total_vnd":10,
                 "items":"not an array"}
                """),
            new Case("D09", """
                {"order_id":"O009","declared_total_vnd":10,
                 "items":["SKU-009"]}
                """),
            new Case("D10", """
                {"order_id":"O010","declared_total_vnd":10,
                 "items":[null]}
                """),
            new Case("D11", """
                {"order_id":"O011","declared_total_vnd":10,
                 "items":[[{"kind":"product","sku":"SKU-011",
                            "qty":1,"unit_price_vnd":10}]]}
                """),
            new Case("D12", """
                {"order_id":"O012","declared_total_vnd":10,
                 "items":[{"kind":"product","sku":"SKU-012",
                           "unit_price_vnd":10}]}
                """),
            new Case("D13", """
                {"order_id":"O013","declared_total_vnd":20,
                 "items":[{"kind":"product","sku":"SKU-013",
                           "qty":"2","unit_price_vnd":10}]}
                """),
            new Case("D14", """
                {"order_id":"O014","declared_total_vnd":15,
                 "items":[{"kind":"product","sku":"SKU-014",
                           "qty":1.5,"unit_price_vnd":10}]}
                """),
            new Case("D15", """
                {"order_id":"O015","declared_total_vnd":10,
                 "items":[{"kind":"coupon","amount_vnd":10}]}
                """),
            new Case("D16", """
                {"order_id":"O016","declared_total_vnd":10,
                 "items":[{"kind":"fee","fee_code":"SHIPPING"}]}
                """),
            new Case("D17", """
                {"order_id":"O017","declared_total_vnd":30,
                 "items":[{"kind":"product","sku":"SKU-017",
                           "qty":1,"unit_price_vnd":10},
                          {"kind":"product","sku":"SKU-017",
                           "qty":1,"unit_price_vnd":20}]}
                """),
            new Case("D18", """
                {"order_id":"O018","declared_total_vnd":10,
                 "items":[{"kind":"product","sku":"SKU-018",
                           "qty":1,"unit_price_vnd":10,
                           "tags":["promo",42]}]}
                """),
            new Case("D19", """
                {"order_id":"O019","declared_total_vnd":30,
                 "items":[{"kind":"product","sku":"SKU-019",
                           "qty":1,"unit_price_vnd":30,
                           "tags":["promo","promo"]}]}
                """),
            new Case("D20", """
                {"order_id":"O020","declared_total_vnd":200,
                 "items":[{"kind":"product","sku":"SKU-020",
                           "qty":2,"unit_price_vnd":80}]}
                """)
        );
    }

    static Map<String,String> expectedErrors() {
        return Map.ofEntries(
            Map.entry("D06","ITEMS_EMPTY"),
            Map.entry("D07","ITEMS_NULL"),
            Map.entry("D08","ITEMS_NOT_ARRAY"),
            Map.entry("D09","ELEMENT_NOT_OBJECT"),
            Map.entry("D10","NULL_ITEM"),
            Map.entry("D11","NESTED_ARRAY_ITEM"),
            Map.entry("D12","MISSING_QTY"),
            Map.entry("D13","QTY_INVALID"),
            Map.entry("D14","QTY_INVALID"),
            Map.entry("D15","UNKNOWN_KIND"),
            Map.entry("D16","MISSING_AMOUNT"),
            Map.entry("D17","DUPLICATE_SKU"),
            Map.entry("D18","TAG_ELEMENT_INVALID"),
            Map.entry("D19","TAG_DUPLICATE"),
            Map.entry("D20","TOTAL_MISMATCH")
        );
    }

    public static void main(String[] args)
        throws Exception {

        ObjectMapper mapper = new ObjectMapper();
        mapper.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
        mapper.enable(
            DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);

        int acceptedOrders = 0;
        int heldOrders = 0;
        int acceptedLines = 0;
        BigDecimal acceptedAmount = ZERO;
        Map<String,String> expected = expectedErrors();
        Map<String,Integer> reasonCounts = new HashMap<>();

        for (Case c : sample()) {
            JsonNode root = mapper.readTree(c.json());
            Validation v = validate(root);

            if (v.accepted()) {
                acceptedOrders++;
                acceptedLines += root.get("items").size();
                acceptedAmount = acceptedAmount.add(
                    v.acceptedTotalVnd());
                if (expected.containsKey(c.deliveryId())) {
                    throw new IllegalStateException(
                        "Unexpected ACCEPT: " + c.deliveryId());
                }
                System.out.printf(
                    Locale.ROOT,"%s ACCEPT total=%s%n",
                    c.deliveryId(),v.acceptedTotalVnd());
            } else {
                heldOrders++;
                if (!expected.containsKey(c.deliveryId())
                    || v.issues().size()!=1
                    || !v.issues().get(0).reasonCode()
                        .equals(expected.get(c.deliveryId()))) {
                    throw new IllegalStateException(
                        "Golden reason mismatch for "
                        + c.deliveryId() + ": " + v.issues());
                }
                for (Issue issue : v.issues()) {
                    reasonCounts.merge(
                        issue.reasonCode(),1,Integer::sum);
                    System.out.printf(
                        Locale.ROOT,
                        "%s HOLD %s %s%n",
                        c.deliveryId(),
                        issue.reasonCode(),
                        issue.jsonPath());
                }
            }
        }

        if (acceptedOrders!=5
            || heldOrders!=15
            || acceptedLines!=6
            || acceptedAmount.compareTo(
                new BigDecimal("965"))!=0
            || reasonCounts.values().stream()
                .mapToInt(Integer::intValue).sum()!=15
            || reasonCounts.getOrDefault(
                "QTY_INVALID",0)!=2) {
            throw new IllegalStateException(
                "Golden totals failed");
        }

        System.out.printf(
            Locale.ROOT,
            "FINAL raw=20 accepted=%d hold=%d"
              + " accepted_lines=%d accepted_vnd=%s%n",
            acceptedOrders,heldOrders,
            acceptedLines,acceptedAmount);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 17.3. Kết quả Java mong đợi

~~~text
D01 ACCEPT total=200
D02 ACCEPT total=350
D03 ACCEPT total=300
D04 ACCEPT total=75
D05 ACCEPT total=40
D06 HOLD ITEMS_EMPTY $.items
D07 HOLD ITEMS_NULL $.items
D08 HOLD ITEMS_NOT_ARRAY $.items
D09 HOLD ELEMENT_NOT_OBJECT $.items[0]
D10 HOLD NULL_ITEM $.items[0]
D11 HOLD NESTED_ARRAY_ITEM $.items[0]
D12 HOLD MISSING_QTY $.items[0].qty
D13 HOLD QTY_INVALID $.items[0].qty
D14 HOLD QTY_INVALID $.items[0].qty
D15 HOLD UNKNOWN_KIND $.items[0].kind
D16 HOLD MISSING_AMOUNT $.items[0].amount_vnd
D17 HOLD DUPLICATE_SKU $.items[1].sku
D18 HOLD TAG_ELEMENT_INVALID $.items[0].tags[1]
D19 HOLD TAG_DUPLICATE $.items[0].tags[1]
D20 HOLD TOTAL_MISMATCH $.declared_total_vnd
FINAL raw=20 accepted=5 hold=15 accepted_lines=6 accepted_vnd=965
Golden tests PASS
~~~

### 17.4. Java và PostgreSQL dùng cùng ý nghĩa hợp đồng

- Root là JSON object, có `order_id`, `declared_total_vnd` và `items`, không có field lạ.
- `items` bắt buộc, non-null, non-empty array; không có null/scalar/nested-array elements.
- `kind` là tagged union product/fee; product/fee có required/optional fields khác nhau.
- `tags` nếu có phải array; kiểm tra từng element string hợp lệ và không trùng.
- SKU unique **trong một order** theo giả định business riêng của bài.
- Number được kiểm tra **nguyên về giá trị** bằng `BigDecimal` hoặc `NUMERIC`, không ép từ string.
- Chỉ so declared và computed total khi toàn bộ required rule đã PASS.
- Khi có bất kỳ vấn đề nào, total ứng viên trong Java trả `null` để tránh consumer nhầm thành số được xác minh; SQL chỉ tính trên accepted subset.
- Lỗi có reason/path, raw không bị thay đổi; source correction tạo version mới.

### 17.5. Các khác biệt hệ thống cần xử lý khi mở rộng

Jackson parser có thể giữ hoặc chuẩn hóa chi tiết numeric token tùy cấu hình; PostgreSQL JSONB cũng có canonicalization. Nếu contract đòi **nguyên token** (không nhận 2.0), cần kiểm tra raw tokenizer theo source policy, **không** dùng riêng `decimalValue().stripTrailingZeros()`.

Jackson `readTree` phải được bảo vệ bằng max payload bytes, depth constraints và parser errors; `JsonNode` materializes toàn bộ cây. Với stream lớn, cân nhắc streaming parser và giới hạn số elements/error records. Nếu `readTree` throw vì JSON sai cú pháp, phải ghi `INVALID_JSON_SYNTAX` vào raw/quarantine thay vì khiến batch mất toàn bộ source event.

## 18. Những trường hợp dữ liệu phân cấp phức tạp hơn

### 18.1. Mảng object có field tùy chọn khác nhau

~~~json
[
  {"kind":"product","sku":"SKU-031",
   "qty":1,"unit_price_vnd":50},
  {"kind":"product","sku":"SKU-032",
   "qty":1,"unit_price_vnd":60,
   "tags":["sale"]}
]
~~~

Hai object có **key set khác nhau** nhưng cùng nhánh product hợp lệ. Không nên bắt mọi element có chính xác số lượng keys bằng nhau vì `tags` là field tùy chọn.

Nếu cần đo thiếu key bắt buộc, kiểm tra **theo variant và path**, không dùng một danh sách field chung cho toàn union.

### 18.2. Loại phần tử mới có cần cập nhật không?

Nếu nguồn sắp gửi:

~~~json
{"kind":"discount","discount_code":"WELCOME","amount_vnd":20}
~~~

Nó chưa thuộc hợp đồng v1. Không mặc định `amount_vnd` sẽ được trừ vì có thể có:
- Discount số âm/biểu diễn cách khác.
- Quy tắc không được âm tổng.
- Discount áp lên từng product chứ không phải toàn đơn.
- Điều kiện thời hạn, loại thuế hoặc ưu đãi liên quan.
- Khác biệt refund/coupon/accounting category.

Cần source/consumer cùng phê duyệt **contract v2** với schema, toán tử cộng/trừ, reason code, version và regression tests. Trước khi đủ bằng chứng, giữ `UNKNOWN_KIND` và HOLD để không tính tiền sai.

### 18.3. Array-of-arrays và ragged data

Ví dụ dữ liệu sensor:

~~~json
{"measurements":[[1.0,2.0],[3.0]]}
~~~

Nếu schema là `Array<Array<number>>` với ragged allowed, đây là hợp lệ. Nếu schema yêu cầu matrix chữ nhật 2×2, hàng thứ hai thiếu một phần tử.

Mọi rule đều **path-specific**; `NESTED_ARRAY_ITEM` của bài chỉ áp cho `$.items[i]` thuộc danh sách đơn hàng, không áp cho mọi array trong hệ thống.

### 18.4. Bản ghi item không có khóa định danh ổn định

Giả sử producer sắp xếp lại phần tử giữa các lần gửi. Path `$.items[1]` có thể trỏ đến sản phẩm khác ở revision mới; vì thế path là **vị trí lỗi trong payload cụ thể**, không phải identity bền vững.

Nếu cần mutation/correction ở cấp item, thêm `line_id` do nguồn quản lý (không tự dùng ordinal làm khóa nghiệp vụ), có source event/version và uniqueness policy. Sau đó item correction có thể truy vết đúng dòng khi thứ tự array thay đổi.

### 18.5. JSON duplicate object keys trước parse

Văn bản gốc:

~~~json
{"kind":"product","qty":2,"qty":"2"}
~~~

Một số parser chấp nhận và giữ giá trị cuối, một số có cấu hình từ chối duplicate keys. **JSONB không giữ cả hai lần xuất hiện của cùng key** sau khi parse; JSON tree cũng có thể làm mất dấu.

Nếu contract yêu cầu chống duplicate object keys, kiểm tra trên **raw JSON parser với strict duplicate detection** trước khi đưa vào JSONB/tree, lưu `DUPLICATE_JSON_KEY` và raw bytes. Không khẳng định validator chạy **sau** khi cấu trúc đã canonicalized có thể khôi phục mọi lỗi token ban đầu.

### 18.6. Cách kiểm tra schema evolution

Một migration an toàn nên:

1. Ban hành schema v2 và effective time/source cohort rõ.
2. So test cases hiện tại theo v1/v2, thống kê số bản đổi ACCEPT/HOLD.
3. Xác định field mới là optional, required, deprecated hay replacement.
4. Bảo đảm không dùng default gây mất nghĩa nghiệp vụ.
5. Chạy ở shadow mode trên payload thật và đo false acceptance/CDE risk.
6. Có đường rollback, backfill/re-evaluate theo version.
7. Giữ raw và as-evaluated decisions cũ để audit.
8. Không ghi đè output lịch sử mà không có revision/restatement.

**Quy tắc thường dùng:** chấp nhận thêm một optional field có thể là backward-compatible với một số consumer, nhưng strict unknown-field policy của bài **vẫn HOLD** cho tới khi policy được cập nhật. “Tương thích” là thuộc tính của **hợp đồng và consumer**, không phải mặc định của JSON.

## 19. Quarantine, remediation, replay và publication

### 19.1. Một error record nên chứa gì?

~~~json
{
  "source_event_id": "source-order-event-012",
  "delivery_id": "D12",
  "order_id": "O012",
  "status": "HOLD",
  "reason_code": "MISSING_QTY",
  "json_path": "$.items[0].qty",
  "raw_pointer": "immutable-source-reference",
  "contract_version": "v1",
  "rule_version": "dq-hier-v1",
  "reference_snapshot_id": "authoritative-ledger-v1",
  "first_seen_at": "2026-12-09T12:00:00Z",
  "owner": "order-source-owner",
  "correction_status": "OPEN"
}
~~~

Các giá trị trên là **minh họa**, không trích từ hệ thống vận hành. Raw pointer cần phân quyền, retention và checksum/lineage; dữ liệu thật có thể chứa thông tin nhạy cảm.

**Path alone không đủ:** phải gắn source identity, delivery version và payload snapshot. Một chỉ số lỗi `$.items[0].qty` chỉ hữu ích nếu biết nó thuộc đơn nào và bản nguồn nào.

### 19.2. Bốn loại hành động khác nhau

| Phân loại | Khi nào | Hành động |
|---|---|---|
| **AUTO_SAFE_CANDIDATE** | Biến đổi biểu diễn được hợp đồng phê duyệt, không mất nghĩa | Tạo candidate + revalidate, không sửa raw |
| **HOLD_BUSINESS_REVIEW** | Missing qty, unknown kind, duplicate SKU theo hợp đồng, mismatch tổng | Source/business owner xác minh |
| **ERROR_EVALUATING / RETRY_TECHNICAL** | Reference outage, parser service/storage failure | Retry cùng version/snapshot, không đổ lỗi producer |
| **REPLAY_IDENTICAL / SOURCE_CONFLICT** | Cùng source event ID gửi lại hoặc payload khác | Idempotent skip nếu identical; HOLD nếu conflict |

Trong bộ 20 đơn, tất cả 15 đơn sai cấu trúc/ngữ nghĩa đều là **HOLD**; không tự sửa qty string, null item hay discount unknown để chạy qua gate.

### 19.3. Phải xử lý duplicate delivery ở grain nào?

Có ít nhất ba loại “trùng” khác nhau:

- **Duplicate source event:** một event ID được gửi lại; cần hash/payload equality và event ledger để không áp lại.
- **Duplicate business entity:** cùng order ID trong cùng snapshot có thể là record trùng hoặc là các revisions hợp lệ; cần hợp đồng về version/lifecycle.
- **Duplicate array line:** hai products cùng SKU trong một order; **bị cấm chỉ theo contract của bài**, nhiều nghiệp vụ khác có thể cho phép.

Không dùng một câu `SELECT DISTINCT` để xử lý tất cả ba loại; việc đó có thể xóa thông tin hợp pháp và che conflict.

### 19.4. Khi một HOLD được sửa

Ví dụ D12 thiếu qty; nguồn phát correction có `qty=1` và source event ID/version mới. Quy trình:

1. Giữ D12 raw bất biến.
2. Nhận correction hợp lệ từ source owner, liên kết với D12.
3. Xác nhận revision/ordering/effective time.
4. Chạy lại cả contract v1 trên payload correction.
5. Đối soát `declared_total_vnd`, reference và các hard gates.
6. Nếu PASS, publish idempotent candidate mới theo version.
7. Cập nhật exception lifecycle D12 thành RESOLVED, không xóa lịch sử.
8. Nếu báo cáo cũ đã công bố, phát restatement kèm affected consumers.

Không tạo correction bằng cách tự điền `qty=1` chỉ vì tổng tiền có vẻ “khớp”.

### 19.5. Trạng thái quyết định phải rõ

~~~text
RECEIVED
  -> PARSED / INVALID_JSON
  -> VALIDATED / HOLD_STRUCTURE / HOLD_EVIDENCE / ERROR
  -> ACCEPTED_CANDIDATE / QUARANTINED
  -> APPROVED_FOR_PUBLICATION / BLOCKED
  -> PUBLISHED
  -> CORRECTED / RESTATED (versioned)
~~~

Một bản đã ghi quarantine bền vững có thể cho ingestion checkpoint tiến theo hợp đồng xử lý lỗi, nhưng **không** vì vậy được công bố dữ liệu tài chính thiếu dòng.

## 20. Profile và theo dõi cấu trúc mảng ở quy mô lớn

### 20.1. Các histogram thiết yếu

Theo `source,contract_version,batch/window,field_path`:

- Tỷ lệ root missing/JSON null/wrong container/empty.
- Phân bố `array_length`: min, p50, p95, max, outliers.
- Tỷ lệ JSON element types: object/array/string/number/boolean/null.
- Tỷ lệ product/fee và unknown-kind; thay đổi mix qua thời gian.
- Missing required key và explicit null per field.
- Unknown key frequency theo source version.
- Numeric domain/type violations, overflow và precision risk.
- Nested depth và payload bytes distribution.
- Duplicate SKU rate và duplicate tags rate.
- Internal total mismatch và independent reference mismatch.
- HOLD age, correction count, retry/failed evaluator rate.

**Không sử dụng raw order IDs hoặc JSONPath động chứa giá trị định danh làm nhãn metric** ở hệ thống time-series cardinality cao. Chỉ giữ reason/category/path pattern trong metric, chi tiết lưu exception store có quyền.

### 20.2. Phân biệt hai cấp denominator

Ví dụ:

\[
\mathrm{rootHoldRate}
= \frac{\#\mathrm{HOLD\ roots}}{\#\mathrm{physical\ roots}}.
\]

Với bộ mẫu:

\[
15/20=\mathbf{75\%}.
\]

Đây là **tỷ lệ lỗi của bộ dữ liệu huấn luyện cố ý cài nhiều lỗi**, không đại diện tỷ lệ lỗi production.

Tương tự:

\[
\mathrm{acceptedLineFraction}
= \frac{6}{19}\approx31{,}58\%.
\]

Nhưng **6/19 không tự là element validity rate**! Sáu dòng được công bố sau **root-level gate**; trong các đơn HOLD vẫn có nhiều element có thể đúng kiểu riêng lẻ, nhưng không được publish vì đơn chứa lỗi khác. Nếu cần element validity rate, phải định nghĩa numerator/denominator cho **rule-level element assessment**, không lấy số accepted lines thay.

### 20.3. Những kiểu drift cần phát hiện

| Tín hiệu | Giả thuyết | Việc kiểm tra |
|---|---|---|
| MISSING_QTY tăng sau deploy | Producer đổi field hoặc bỏ required field | Schema/version change |
| QTY_INVALID tăng với JSON string | Producer serializes number thành string | Contract mapping, source logs |
| UNKNOWN_KIND tăng | Xuất hiện business variant mới | Tagged union v2 proposal |
| ITEMS_NOT_ARRAY tăng | Producer gửi object/string thay array | Serializer/contract regression |
| TAG_ELEMENT_INVALID tăng | Tags lấy từ nguồn mixed-type | Nested validation |
| Nested depth tăng mạnh | Producer thay shape hoặc payload độc hại | Depth/resource policy |
| TOTAL_MISMATCH tăng | Money logic, refund/coupon sai | Business calculation/reconciliation |
| HOLD tuổi cao | Workflow correction không có owner | SLA/escalation |

Drift không đồng nghĩa tất cả data mới đều sai; nó là tín hiệu **cần so contract, source version và ý nghĩa nghiệp vụ** trước khi thay đổi rule.

## 21. SLI/SLO và các ngưỡng quyết định

### 21.1. Gợi ý chỉ số

| SLI | Grain và công thức | Diễn giải |
|---|---|---|
| `root_contract_pass_rate` | Accepted roots / raw roots | Validity cấu trúc tại root |
| `item_type_violation_rate` | Invalid-type items / all real expanded items | Validity ở cấp element |
| `required_field_missing_rate` | Objects thiếu required keys / applicable variant objects | Completeness field |
| `explicit_null_rate` | JSON null values / inspected applicable values | Null profile |
| `unknown_kind_rate` | Unknown kind object items / typed object items | Union contract drift |
| `unexpected_field_rate` | Extra field violations / applicable items | Strict schema changes |
| `duplicate_sku_order_rate` | Orders trùng SKU / orders có product lines | Uniqueness theo contract |
| `tag_duplicate_rate` | Product items trùng tags / product items có tags | Nested array uniqueness |
| `internal_total_mismatch_rate` | Orders computed ≠ declared / valid-structure orders | Arithmetic consistency |
| `independent_reference_match_rate` | Verified match / eligible reference-checked orders | Accuracy với nguồn ngoài |
| `quarantine_resolution_p95` | Tuổi HOLD đến quyết định cuối | Timeliness remediation |
| `schema_drift_alert_count` | Changes vượt policy theo source/version | Giám sát thay đổi |
| `error_evaluator_rate` | ERROR evaluations / attempts | Độ tin cậy evaluator |
| `accepted_to_publish_lag_p95` | Publication time − received time | Tính kịp thời |
| `source_manifest_coverage` | Source events có disposition / expected events | Completeness nguồn |

Khi denominator bằng 0 (không có variant product trong window), **không tự báo 0% hay 100%** mà ghi N/A/INSUFFICIENT_SAMPLE theo policy. Các chỉ số cần numerator/denominator, snapshot cutoff và rule version để so sánh giữa các kỳ.

### 21.2. SLO ví dụ, không phải chuẩn bắt buộc

Có thể đặt:

- **100% accepted roots** có `items` là array không rỗng và mọi item phù hợp một union branch.
- **0 bản có QTY_INVALID** được công bố như valid financial line.
- **100% root HOLD** có reason, JSONPath, owner và raw pointer truy xuất được.
- **0 lần auto-fix** giá trị tiền/currency/qty khi thiếu source approval.
- **100% critical mismatch** chặn publication trước khi đã xác minh.
- **99% quarantine** được xử lý trong thời hạn hợp đồng với chủ nguồn.
- **100% schema policy changes** có version, regression tests và audit.

Ngưỡng phải được điều chỉnh theo severity và product SLA. Tăng tỷ lệ ACCEPT bằng cách nới rule không có bằng chứng có thể giảm lỗi được đo nhưng **tăng false acceptance**, đặc biệt với CDE.

### 21.3. Cần kiểm soát cả performance và resource budget

Mảng có hàng trăm nghìn phần tử và hàng triệu errors có thể quá tải evaluator. Theo dõi:
- Payload size p95/p99 và max.
- Array length/depth per source.
- Validator CPU time/memory, error limit hits.
- Quarantine write success/latency.
- Source offset checkpoint delay.
- Number of rejected oversize/deep payloads.
- Error distribution sampling và full raw retention.

Không cho validator crash làm bản ghi biến mất khỏi source accounting. Nếu vượt giới hạn hệ thống, dùng `EVALUATION_RESOURCE_LIMIT` hoặc tình trạng tương đương với raw retained và retry/remediation policy, không giả payload đã PASS.

## 22. Runbook: khi pipeline nhận mảng có kiểu phần tử không đồng nhất

### 22.1. Phân tích sự cố theo chứng cứ

1. **Xác định source/contract:** source system, producer version, schema version, data product, business grain và người sở hữu.
2. **Lấy raw bất biến:** delivery/event ID, source offset, payload checksum, received time và snapshot; không sửa raw khi điều tra.
3. **Kiểm tra JSON parser stage:** JSON syntax, duplicate keys, encoding, payload bytes, depth/size limits, parser exceptions.
4. **Kiểm tra root type:** object hay scalar/array/null? Các required fields có tồn tại?
5. **Phân biệt missing, JSON null, SQL NULL:** không COALESCE về array rỗng trước khi ghi rule status.
6. **Kiểm tra container path:** `items` có thực sự là array và có đủ elements theo contract không?
7. **Expand có guard:** ghi element index 0-based và JSON type từng phần tử; không làm root sai cấu trúc biến mất.
8. **Xác định union discriminator:** `kind` có tồn tại, là string, thuộc schema branch nào?
9. **Kiểm tra required/optional/unknown fields theo branch:** không dùng một schema object chung cho product/fee.
10. **Kiểm tra nested arrays:** tags có type đúng, mọi tags[i] là string, không trùng? Có nested array lạc path?
11. **Kiểm tra domain:** qty/price/fee amount nguyên về giá trị, dương, trong miền; SKU/fee code đúng grammar.
12. **Kiểm tra uniqueness theo grain:** duplicate SKU trong một order khác duplicate source event hoặc lifecycle event.
13. **Đối soát toán học:** chỉ so declared và computed sau structural PASS; sau đó kiểm tra independent reference.
14. **Phân loại lỗi evaluator:** API outage khác absence reference; memory/time budget khác payload invalid.
15. **Kiểm tra publication gate:** một bản HOLD có bị lọt vào target/dashboard/settlement không?
16. **Đánh giá schema drift:** có producer rollout, field rename, optional field mới hoặc mixed versions?
17. **Quyết định hành động:** retry technical, source correction, business review, contract v2 hay restatement.
18. **Revalidate không chỉnh raw:** correction nhận new source/version, rule version, owner và evidence.
19. **Đối soát sau sửa:** raw=accepted+held+other dispositions, target counts/amount, downstream totals.
20. **Đóng incident:** nguyên nhân gốc, owners, scope, timeline, rollback, golden tests và thông báo consumers.

### 22.2. Incident A — lỗi SQL khi gặp mảng là string

Một job chạy thẳng:

~~~sql
SELECT jsonb_array_elements(payload->'items')
FROM dq_hier_raw;
~~~

D08 có `items:"not an array"`, khiến hàm set-returning gặp scalar và phát lỗi. Cách sửa **không phải** xóa D08 khỏi raw:

~~~sql
SELECT
    r.delivery_id,
    x.elem
FROM dq_hier_raw AS r
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(r.payload->'items')='array'
        THEN r.payload->'items'
      ELSE '[]'::jsonb
    END
) AS x(elem) ON TRUE;
~~~

Sau đó ghi `ITEMS_NOT_ARRAY` riêng cho D08. Kỹ thuật guard **chỉ giúp query chạy an toàn**, không cho phép D08 đạt hợp đồng.

### 22.3. Incident B — product và fee bị đánh lỗi vì shape khác nhau

Một validator yêu cầu tất cả object đều có `sku,qty,unit_price_vnd`. Nó báo D02 sai vì fee thiếu các field này.

Nguồn v1 đã khai báo `items:Array<Product|Fee>`, nên validator phải **dispatch theo kind**. D02 hợp lệ khi product và fee đều đúng các trường riêng. Một rule “mọi object giống nhau” quá chặt có thể tạo **false rejection**, làm giảm completeness/timeliness mà không tăng accuracy.

### 22.4. Incident C — qty được ép về int làm mất nghĩa

Producer đổi `qty` thành string `"2"` ở D13; một parser tự động dùng `Integer.parseInt` để chấp nhận. D14 `qty:1.5` lại bị làm tròn/truncate thành1.

Đây là **ngầm đổi ngữ nghĩa**, dễ tạo false acceptance và tiền sai. Sửa bằng source-specific contract, kiểm tra JSON number type và integrality trước mọi chuyển đổi; nếu cần migration, version hóa rõ, revalidate các golden vectors và giám sát nguồn.

### 22.5. Incident D — kết quả report thiếu tiền dù validator “PASS”

Một hệ thống lọc item sai rồi tổng hợp phần còn lại trong cùng order. Ví dụ D17 có hai dòng cùng SKU, rule một dòng/SKU yêu cầu HOLD, nhưng SQL SUM cả hai vẫn ra30 VND và tuyên bố hợp lệ.

**Tổng đúng không chứng minh cấu trúc đúng.** Cần kiểm tra all required gates trước publication. Nếu policy cho partial output, nhãn phải là INCOMPLETE/PROVISIONAL và consumer cần biết phần nào bị loại/đang HOLD.

### 22.6. Incident E — JSONB làm mất bằng chứng duplicate key

Raw chứa hai khóa `"qty"` trong cùng object; ứng dụng parse JSONB rồi chỉ còn khóa cuối, kết quả không phát hiện duplication.

Cần kiểm tra **raw JSON text ở parser layer** với strict duplicate-key detection, ghi raw pointer và reason. Một validator hoạt động trên cây JSON đã canonicalized không thể tái tạo chắc chắn mọi token bị loại.

## 23. Sai lầm phổ biến và lựa chọn đúng

| Sai lầm | Tác hại | Cách làm đúng |
|---|---|---|
| Chỉ kiểm tra `items` là array | Không phát hiện string/null/nested item | Kiểm tra kiểu từng element |
| Bắt mọi object có cùng key set | Từ chối tagged union hợp lệ | Discriminator + schema theo branch |
| Nhận mọi object nếu có `sku` hoặc `fee_code` | Ambiguous branch | Required `kind` / đúng một schema |
| Tự đổi `items:null` thành `[]` | Che missing/null | Lưu reason và policy |
| Tự bọc object đơn lẻ thành array | Thay cardinality không có phép | Source contract/correction |
| Dùng `CROSS JOIN jsonb_array_elements` không guard | Runtime exception hoặc mất root rỗng | Guard + root-level issues |
| Đếm placeholder left join là null element | Báo lỗi giả | Phân biệt SQL NULL placeholder với JSON null |
| Chỉ dùng `jsonb_typeof(qty)='number'` | Fractional/negative/overflow vẫn lọt | Integrality/range/domain |
| Ép string `"2"` sang number2 | Che schema drift | Strict type hoặc migration có version |
| Dùng double để tính tiền | Sai precision/reconciliation | NUMERIC/BigDecimal |
| Không phân biệt missing và JSON null | Sai completeness/validity | Key existence + node type |
| Bỏ qua unknown fields trong strict contract | Schema drift âm thầm | Rule/version và owner |
| Coi mọi nested array đều sai | False rejection ở path hợp lệ khác | Path-specific schema |
| Coi mọi ragged arrays đều hợp lệ | Bỏ lỗi matrix shape | Hợp đồng theo use case |
| Dedup array theo index | Sắp xếp lại làm sai identity | Source-provided stable line ID |
| Gộp các dòng trùng SKU không xin phép | Mất nghĩa khuyến mại/lô | Business key policy |
| Dùng COUNT(issues) là COUNT(orders lỗi) | Một order nhiều lỗi bị đếm lặp | COUNT DISTINCT root ID |
| Chỉ dùng accepted subset làm denominator | Dashboard chất lượng đẹp giả | Raw/expected/accepted báo riêng |
| Lọc item lỗi rồi báo order tổng đủ | False accuracy/completeness | Hold root hoặc partial label |
| Tự thêm kind mới khi producer đổi | Hạch toán sai amount/sign | Tagged union v2 và evidence |
| Tính reference từ chính raw | Đối soát vòng tròn | Independent source of truth |
| Coi reference timeout là missing | Sai nguyên nhân và SLA | ERROR_EVALUATING/RETRY_TECHNICAL |
| Không lưu path/lineage | Không xác minh được vị trí lỗi | JSONPath + source ID/version |
| Dùng raw IDs làm metric labels | Cardinality explosion | Group by reason/source/version |
| Không giới hạn array length/depth | Quá tải evaluator | Resource budget + quarantine |
| Không giữ raw JSON trước JSONB | Mất duplicate keys/token evidence | Strict parse/raw immutable |
| Không version hóa schema/rule | Không tái lập kết quả | Contract, rule, reference snapshots |
| Chỉ đo tỷ lệ auto-fix | Khuyến khích false acceptance | Precision, critical error gate |
| Retry correction không idempotent | Trùng rows/tổng tiền | Event ledger và revision-aware publish |
| Chỉ xem data validity, bỏ timeliness | HOLD quá hạn nhưng không alert | Owner/SLA và hold-age SLO |

## 24. Bài tập có lời giải

### Bài tập A — Container đúng nhưng element sai

Input:

~~~json
{"order_id":"O031","declared_total_vnd":10,"items":["SKU-031"]}
~~~

**Yêu cầu:** `items` có phải array không? Dữ liệu đạt hợp đồng không?

**Lời giải:** Container là array, nhưng `items[0]` là JSON string, không phải object. HOLD với `ELEMENT_NOT_OBJECT` ở `$.items[0]`. Chỉ kiểm tra type container không đủ.

### Bài tập B — Một array có hai shape khác nhau

Mảng gồm product hợp lệ amount300 và fee SHIPPING amount50, declared350.

**Lời giải:** **ACCEPT** theo union v1, vì mỗi phần tử chọn đúng branch bằng `kind`. Không được từ chối chỉ vì field sets khác nhau. Tổng350 VND.

### Bài tập C — Missing/null/empty

So sánh `items` không có key, `items:null` và `items:[]`.

**Lời giải:** Lần lượt `MISSING_ITEMS`, `ITEMS_NULL`, `ITEMS_EMPTY`. Ba tình huống khác nhau: không có field, có JSON null và có mảng không phần tử. Cả ba HOLD theo hợp đồng non-empty v1.

### Bài tập D — JSON null element

Mảng `[null]`.

**Lời giải:** `NULL_ITEM` tại `$.items[0]`. Đây là phần tử thật có type JSON null, khác SQL NULL placeholder từ LEFT JOIN với array rỗng.

### Bài tập E — Mảng lồng sai path

Input `items:[[{...product...}]]`, outer array hợp lệ.

**Lời giải:** Phần tử `items[0]` là array chứ không phải product/fee object, nên `NESTED_ARRAY_ITEM`. Nếu path được khai báo Array<Array<...>> trong schema khác thì nested có thể hợp lệ; không áp quy tắc toàn cục.

### Bài tập F — Kiểu number và string

So sánh `qty:2`, `qty:"2"`, `qty:2.0`, `qty:1.5`.

**Lời giải:** Theo hợp đồng **nguyên về giá trị** của bài, 2 và 2.0 hợp lệ trong miền; string "2" không thuộc JSON number, 1.5 không nguyên. Nếu nguồn yêu cầu integer token lexical, 2.0 cần bị từ chối bằng parser policy riêng.

### Bài tập G — Product thiếu trường bắt buộc

D12 có `sku` và `unit_price_vnd`, nhưng thiếu `qty`.

**Lời giải:** `MISSING_QTY` ở `$.items[0].qty`. Không suy qty=1 để declared total “khớp”.

### Bài tập H — Tags chứa phần tử number

D18 có `tags:["promo",42]`.

**Lời giải:** `TAG_ELEMENT_INVALID` tại `$.items[0].tags[1]`. Mảng tags tồn tại và là array vẫn chưa đủ; type từng phần tử phải đúng.

### Bài tập I — Tags trùng

D19 có `tags:["promo","promo"]`.

**Lời giải:** `TAG_DUPLICATE` tại vị trí xuất hiện lần hai `$.items[0].tags[1]`. Cả hai cùng string hợp lệ nhưng vi phạm uniqueness của nested list.

### Bài tập J — Duplicate SKU

D17 có hai product cùng `SKU-017`, declared30 bằng tổng10+20.

**Lời giải:** `DUPLICATE_SKU` tại `$.items[1].sku`. Tổng arithmetic khớp không hủy rule uniqueness. Nếu nghiệp vụ cho nhiều dòng/SKU phải đổi contract/line identity, không tự nới trên dữ liệu này.

### Bài tập K — Unknown tagged union branch

D15 có `kind:"coupon"`.

**Lời giải:** `UNKNOWN_KIND`, không tự diễn giải amount10 là cộng hay trừ. Cần thêm variant có tính tiền rõ trong schema v2 và phê duyệt nghiệp vụ.

### Bài tập L — Fee thiếu amount

D16 có `{"kind":"fee","fee_code":"SHIPPING"}`.

**Lời giải:** `MISSING_AMOUNT` ở `$.items[0].amount_vnd`. Không tự tính shipping fee bằng median hoặc 0.

### Bài tập M — Optional tags vắng, rỗng, null

Ba product có: không có `tags`; `tags:[]`; `tags:null`.

**Lời giải:** Hai trường hợp đầu hợp lệ; trường hợp thứ ba là `TAGS_NOT_ARRAY`. “Optional” trong v1 nghĩa là **key có thể vắng**, không cho giá trị bất kỳ khi key hiện diện.

### Bài tập N — Unknown field

Product đủ các trường hợp lệ nhưng có thêm `debug:true`.

**Lời giải:** `UNEXPECTED_FIELD` ở `$.items[i].debug` theo strict v1. Nếu cần cho field mở rộng, ban hành extension policy/schema version, không âm thầm chấp nhận.

### Bài tập O — Tính tổng của năm accepted orders

D01 amount200, D02 amount350, D03 amount300, D04 amount75, D05 amount40.

**Lời giải:** \(200+350+300+75+40=\mathbf{965}\) VND. Accepted orders=**5**, accepted element contributions=**6**, gồm **4 products và 2 fees**.

### Bài tập P — Đếm roots và elements

Có 20 raw orders, 5 ACCEPT, 15 HOLD; tổng phần tử expand từ những root có items array là19.

**Lời giải:** Root hold rate=**15/20=75%**, là tỷ lệ cố ý cao của bộ huấn luyện. `6/19` là tỷ lệ accepted lines trên all expanded elements, **không** phải element validity rate, vì root-level HOLD có thể chứa object valid riêng.

### Bài tập Q — Tổng khai báo sai

D20 có product qty2, price80 nhưng declared200.

**Lời giải:** Calculated = **160 VND**, chênh declared−calculated=**40 VND**, reason `TOTAL_MISMATCH`. Không tự sửa declared hoặc price nếu chưa có nguồn chứng cứ/approval.

### Bài tập R — Root không phải array nhưng SQL vẫn phải chạy

D08 có `items:"not an array"`. Vì sao `jsonb_array_elements(payload->'items')` trực tiếp nguy hiểm?

**Lời giải:** PostgreSQL hàm này yêu cầu JSON array; scalar có thể raise exception. Guard bằng CASE trả `[]` **chỉ cho thao tác expand**, đồng thời ghi `ITEMS_NOT_ARRAY` cho root. Không được dùng guard như một bước auto-fix.

### Bài tập S — Reference không độc lập

Một team xây reference bằng `SELECT declared_total_vnd FROM raw`, rồi so với chính declared_total.

**Lời giải:** Đó là đối chiếu vòng tròn, không chứng minh accuracy. Cần ledger/source-of-truth riêng, snapshot/as-of/currency/owner và coverage. Internal sum-of-items check vẫn hữu ích nhưng là một loại invariant khác.

### Bài tập T — SQL NULL và JSON null

Có `payload ? 'items'=false` cho một order, và order khác `payload ? 'items'=true`, `jsonb_typeof(payload->'items')='null'`.

**Lời giải:** Order đầu **missing key** (truy cập trả SQL NULL), order sau có **explicit JSON null**; reason khác nhau, không COALESCE cả hai thành mảng rỗng.

### Bài tập U — Numeric overflow và precision

Một product có `qty=1000000000` dù JSON number hợp lệ; hợp đồng qty tối đa1000.

**Lời giải:** `QTY_INVALID` do ngoài miền. Đối với tiền lớn, dùng NUMERIC/BigDecimal và miền; không dùng cast `int` trước kiểm tra hoặc `double` rồi làm tròn.

### Bài tập V — JSON duplicate keys

Văn bản gốc có `{"qty":2,"qty":"2"}`. Vì sao validate sau `::jsonb` có thể không phát hiện?

**Lời giải:** JSONB canonicalizes object keys, không lưu cả hai lần key xuất hiện; cần parser **strict duplicate detection trên raw bytes**. Giữ event/raw pointer để audit.

### Bài tập W — Schema evolution

Producer đổi `qty` thành `quantity` và `unit_price_vnd` thành `unitPrice` từ ngày rollout.

**Lời giải:** Đây là contract drift. Dùng source version/effective date, mapping được phê duyệt, shadow tests và versioned re-evaluation. Không tự đổi field tên tương tự nếu chưa chắc nghĩa/đơn vị.

### Bài tập X — Dữ liệu lỗi đến muộn

D12 HOLD thiếu qty, correction tới sau khi báo cáo đơn hàng đã được tạo.

**Lời giải:** Giữ D12 raw, nhận correction có source event/version và authorization, revalidate toàn root, đối soát independent reference, publish idempotently, restate các báo cáo bị ảnh hưởng. Theo dõi resolution latency, không sửa raw lịch sử.

## 25. Golden tests, tiêu chí nghiệm thu và checklist triển khai

### 25.1. Bộ test xác nhận hợp đồng

| Test ID | Input/điều kiện | Kỳ vọng |
|---|---|---|
| T01 | Root product-only hợp lệ | ACCEPT |
| T02 | Root product+fee chung array | ACCEPT, không coi khác shape là lỗi |
| T03 | Fee-only với description | ACCEPT |
| T04 | Optional tags vắng | ACCEPT nếu các rule khác PASS |
| T05 | Optional tags mảng rỗng | ACCEPT |
| T06 | Root thiếu `items` | MISSING_ITEMS |
| T07 | Root `items:null` | ITEMS_NULL |
| T08 | Root `items:[]` theo non-empty contract | ITEMS_EMPTY |
| T09 | Root `items` là scalar string | ITEMS_NOT_ARRAY |
| T10 | Mảng có scalar string | ELEMENT_NOT_OBJECT và path index |
| T11 | Mảng có JSON null element | NULL_ITEM |
| T12 | Mảng có nested array trực tiếp | NESTED_ARRAY_ITEM |
| T13 | Product thiếu `kind` | MISSING_KIND |
| T14 | Product `kind` là number/null | KIND_INVALID |
| T15 | Unknown `kind:"coupon"` | UNKNOWN_KIND |
| T16 | Product thiếu sku | MISSING_SKU |
| T17 | SKU sai regex/kiểu | SKU_INVALID |
| T18 | Product thiếu qty | MISSING_QTY |
| T19 | Qty JSON string `"2"` | QTY_INVALID |
| T20 | Qty fractional `1.5` | QTY_INVALID |
| T21 | Qty `2.0` với numeric-value contract | Hợp lệ nếu trong miền |
| T22 | Qty 0/-1/1001 | QTY_INVALID |
| T23 | Price thiếu hoặc <=0 | MISSING_PRICE/PRICE_INVALID |
| T24 | Fee thiếu fee_code | MISSING_FEE_CODE |
| T25 | Fee code ngoài enum | FEE_CODE_INVALID |
| T26 | Fee thiếu amount_vnd | MISSING_AMOUNT |
| T27 | Fee amount boolean/string/null | AMOUNT_INVALID |
| T28 | Product có tags null | TAGS_NOT_ARRAY |
| T29 | Tags array có number/boolean/null | TAG_ELEMENT_INVALID |
| T30 | Tags có 2 chuỗi giống nhau | TAG_DUPLICATE ở lần 2 |
| T31 | Hai product cùng SKU trong một order | DUPLICATE_SKU ở lần 2 |
| T32 | Product có field lạ `debug` | UNEXPECTED_FIELD |
| T33 | Root có field lạ | UNEXPECTED_ROOT_FIELD |
| T34 | Description chỉ khoảng trắng | DESCRIPTION_INVALID |
| T35 | Computed amount ≠ declared | TOTAL_MISMATCH nếu structure PASS |
| T36 | Payload sai nhiều fields | Nhiều issues nhưng một root HOLD |
| T37 | Dữ liệu sai container không được drop | Raw count giữ nguyên |
| T38 | Dữ liệu từ LEFT JOIN không có element | Không gọi đó là JSON null element |
| T39 | Raw JSON trùng object key | Strict parser báo lỗi trước JSONB |
| T40 | JSON number lớn ngoài miền | Domain failure, không tràn số |
| T41 | Reference timeout/503 | ERROR_EVALUATING, không NOT_FOUND |
| T42 | Reference final snapshot missing key | HOLD_REFERENCE_MISSING |
| T43 | Same source event ID identical replay | Skip side effect, giữ audit |
| T44 | Same event ID conflicting payload | HOLD source conflict, không chọn bản thắng |
| T45 | Array vượt size/depth budget | Quarantine/evaluation resource policy |
| T46 | Source schema đổi version | Shadow compare, không silent accept |
| T47 | Correction đến sau publication | Versioned revalidation + restatement |
| T48 | Cùng snapshot/rule/reference chạy lại | Cùng decisions và counts |
| T49 | Publication error | Không cho HOLD đi vào chính thức |
| T50 | Golden fixture D01–D20 | 5 ACCEPT, 15 HOLD, 15 issues |
| T51 | Accepted lines | 4 products + 2 fees = 6 |
| T52 | Accepted financial total | 840 product + 125 fee = 965 VND |
| T53 | Expanded physical array elements | 19 (16 object,1 string,1 null,1 array) |
| T54 | Corrected source record | Raw cũ còn nguyên, correction có version |

### 25.2. Tiêu chí nghiệm thu dữ liệu mẫu

Sau khi chạy các lệnh ở mục 11–16 và Java 17, các kết quả định lượng phải cùng thỏa:

\[
20=5\ \mathrm{ACCEPT}+15\ \mathrm{HOLD}.
\]

\[
6\ \mathrm{accepted\ lines}
=4\ \mathrm{products}+2\ \mathrm{fees}.
\]

\[
965=840\ \mathrm{product\ VND}
+125\ \mathrm{fee\ VND}.
\]

\[
19\ \mathrm{physical\ expanded\ elements}
=16\ \mathrm{objects}+1\ \mathrm{string}
+1\ \mathrm{JSON\ null}+1\ \mathrm{nested\ array}.
\]

Các issue codes trên D06–D20 phải khớp matrix mục 14.2. **Không** tự đổi test expected theo output của code nếu thấy lệch: phải kiểm tra dataset, contract, parser number semantics và implementation.

### 25.3. Checklist production

- [ ] Data product, source, business grain, contract/version và owner được xác định.
- [ ] Raw JSON/text được giữ bất biến, có source ID, event ID, checksum, offset và lineage.
- [ ] Parser có encoding/JSON syntax validation và strict duplicate-key policy.
- [ ] Có giới hạn payload size, array length, nested depth và error count.
- [ ] Root/array/path có required/optional/null policy rõ.
- [ ] Đã phân biệt missing field, explicit JSON null và SQL NULL.
- [ ] `jsonb_array_elements` chỉ chạy sau type guard, không làm root invalid mất khỏi denominator.
- [ ] Element index được ghi 0-based nhất quán; có stable line ID nếu cần correction.
- [ ] Hợp đồng mảng nêu rõ homogeneous, tagged union hay nested/matrix với ragged policy.
- [ ] Discriminator `kind` là required, có schema riêng cho mỗi nhánh.
- [ ] Mọi product/fee fields được kiểm tra đúng type, grammar, enum và domain.
- [ ] Optional fields khi hiện diện vẫn phải tuân type; explicit null không tự là absent.
- [ ] Mảng tags/array lồng được kiểm tra **từng element** và uniqueness đúng grain.
- [ ] Không dùng rules của `items` chung cho những nested arrays có schema khác.
- [ ] Number integrality và precision được thống nhất giữa PostgreSQL và Java.
- [ ] Không ép JSON string sang number, không tự rounding price/qty.
- [ ] Tất cả unknown keys/variants được xử lý theo contract version, không silent accept.
- [ ] Đã xác định SKU/fee uniqueness có phù hợp nghiệp vụ thật hay chỉ là rule demo.
- [ ] Có all-rule-results và primary reason, JSONPath, source/version/owner.
- [ ] Invalid root/element bị HOLD hoặc partial theo policy rõ; không tự lọc rồi publish tổng.
- [ ] Internal declared/computed total được đối soát bằng numeric/BigDecimal.
- [ ] Accuracy và completeness toàn nguồn được xác minh bằng reference/manifest **độc lập**.
- [ ] Technical evaluator errors khác payload invalid và reference missing.
- [ ] Event ID replay và payload conflict có idempotency/correction policy.
- [ ] Checkpoint chỉ tiến qua errors khi durable quarantine/ledger đã được xác nhận.
- [ ] Có approval, source correction, rule version và as-was-known/restated output.
- [ ] Dashboard không bỏ 15 HOLD ra khỏi raw quality denominator.
- [ ] SLI báo rõ root/event/element/issue grain và numerator/denominator.
- [ ] Có schema drift alerts cho new keys, new kinds, null rate và numeric type changes.
- [ ] Quarantine có owner/SLA, raw pointer, audit và resolution workflow.
- [ ] Golden tests gồm 20 orders, integer-vs-string, missing/null, nested array, duplicates và total mismatch.
- [ ] Có giới hạn CPU/RAM cho các arrays bất thường; nguồn bị lỗi không làm mất record.
- [ ] Publication tài chính/CDE có hard gates độc lập với ingestion status.
- [ ] Kiểm soát đủ sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**.

## Ghi nhớ

- **Mảng là array chưa đủ để đạt chất lượng dữ liệu.** Phải kiểm tra cả kiểu từng phần tử, nhánh schema, required/optional fields, miền giá trị và các arrays lồng.
- **Không đồng nhất không đồng nghĩa lỗi:** product và fee khác shape nhưng hợp lệ nếu có tagged union `kind` được hợp đồng cho phép; scalar/null/nested array lạc path thì phải HOLD.
- **Missing, JSON null, mảng rỗng và sai container type là các trạng thái khác nhau.** Không tự COALESCE về `[]` hoặc dùng CROSS JOIN làm mất root sai.
- **Lưu lỗi theo JSONPath và source identity**, phân biệt số issue rows với số root HOLD; raw phải bất biến, source correction/version cần có evidence.
- **Tính tổng và công bố chỉ sau các hard gates:** trong bộ 20 đơn, 5 ACCEPT có 6 dòng (4 product, 2 fee) tổng **965 VND**; 15 HOLD vẫn nằm trong raw denominator.
- **NUMERIC/BigDecimal, guard trước cast, kiểm tra duplicate keys ở parser, strict schema version, quarantine, idempotency và source reference độc lập** là các thành phần then chốt để đảm bảo DATA_QUALITY trên dữ liệu phân cấp.














