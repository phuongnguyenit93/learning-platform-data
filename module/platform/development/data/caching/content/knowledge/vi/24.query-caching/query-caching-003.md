# Thiết kế khóa cho bộ lọc, sắp xếp và phân trang

## 1. Vì sao cache truy vấn khó hơn cache theo ID?

Trong module **DATA_CACHING**, chúng ta học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Với `GET /products/42`, cache key thường có thể bắt đầu từ tenant và ID. Nhưng với **cache truy vấn** như `GET /products?category=books&status=ACTIVE&sort=price:asc&page=2&size=20`, một kết quả phụ thuộc đồng thời vào **tập bộ lọc, ngữ nghĩa sắp xếp, vị trí trang, kích thước trang, phạm vi dữ liệu được phép xem và phiên bản cách diễn giải truy vấn**.

Giả sử API có hai yêu cầu:

~~~http
GET /api/products?status=ACTIVE&category=books&sort=price:asc&page=0&size=20
GET /api/products?category=books&size=20&page=0&sort=price:asc&status=ACTIVE
~~~

Nếu application hiểu cả hai giống nhau, chúng nên tạo **cùng một khóa chuẩn hóa** để tăng hit rate. Nhưng hai yêu cầu sau thường **không** được dùng chung khóa:

~~~http
GET /api/products?category=books&sort=price:asc&page=0&size=20
GET /api/products?category=books&sort=price:desc&page=0&size=20
~~~

Đổi `asc` thành `desc` làm kết quả thay đổi, ngay cả khi **tập sản phẩm** giống nhau. Tương tự, trang 0 và trang 1 là hai slices khác nhau.

> **Bất biến thiết kế:** Nếu hai yêu cầu có thể trả **hai representation khác nhau** theo hợp đồng nghiệp vụ, chúng phải có cache key khác nhau (hoặc một mô hình value bao trùm với việc chọn đúng slice). Hai yêu cầu chỉ nên nhập chung key khi application **chứng minh được chúng tương đương về ngữ nghĩa kết quả**.

Bài thuộc chương **Cache truy vấn** tập trung vào bộ lọc, sort và paging, nhưng cũng liên hệ TTL, eviction, invalidation, cache stampede, Redis/Caffeine, Spring Cache và đo hiệu quả vận hành. **Cache key không phải cơ chế phân quyền**: người gọi vẫn phải được kiểm tra quyền và phạm vi dữ liệu đúng ở nguồn ứng dụng.

## 2. Xác định một “truy vấn tương đương” trước khi viết công thức key

Không nên lấy URL nguyên văn làm key mà chưa xác định **hợp đồng truy vấn chuẩn**. Hãy biểu diễn kết quả bằng hàm khái niệm:

\[
R = F(D,\ T,\ A,\ P,\ S,\ G,\ V),
\]

trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `D` | Dataset/snapshot được truy vấn | Catalog đã publish, index generation 27 |
| `T` | Phạm vi tenant hoặc partition | `tenant=t7` |
| `A` | Phạm vi quyền và chính sách hiển thị | Public, user-specific hoặc role/version |
| `P` | Bộ lọc và cách hiểu giá trị | Status, category, price range, keyword |
| `S` | Thứ tự sắp xếp đầy đủ | `price ASC, id ASC` |
| `G` | Phân trang/giới hạn kết quả | Page 2, size 20; hoặc cursor |
| `V` | Phiên bản quy ước truy vấn/representation | `query-v4`, locale, projection |

Nếu thay đổi một thành phần có thể làm `R` đổi, key phải phản ánh sự thay đổi đó **hoặc được version-gate qua dataset generation/đường invalidation có bảo đảm phù hợp**.

Ví dụ một key thiết kế tốt có thể chứa *fingerprint* của bản canonical query:

~~~text
catalog-search:v4:sha256:<digest-of-canonical-query>
~~~

Đây chỉ là ví dụ định dạng. Nội dung canonical query phải bao gồm tenant, loại truy vấn, bộ lọc, sort, page hoặc cursor, locale, permission scope, projection và các yếu tố thật sự làm thay đổi kết quả. **Băm một query bị thiếu chiều vẫn là một key sai**, chỉ khó nhận biết hơn.

Nếu API cần xác minh độ mới theo **`sourceVersion`** hoặc index generation, phải xác định phiên bản lấy từ nguồn đáng tin, được kiểm tra trên cache HIT và liên hệ thế nào với dữ liệu trả về. Chỉ thêm một tên trường vào key mà không kiểm chứng phiên bản và ranh giới nhất quán chưa đủ để ngăn stale reads.

## 3. Chuẩn hóa bộ lọc: cùng nghĩa thì cùng key

Một API có thể nhận nhiều dạng đầu vào tương đương:

~~~http
GET /products?status=ACTIVE&category=books
GET /products?category=books&status=ACTIVE
GET /products?status=active&category=books
~~~

Ba yêu cầu có thể cùng kết quả **chỉ khi** backend định nghĩa `status` không phân biệt chữ hoa/thường. Chuẩn hóa nên thực hiện **một lần** thành `NormalizedQuery` đã validate, dùng **chính đối tượng đó** để:

1. Sinh SQL hoặc điều kiện truy vấn cho nguồn.
2. Sinh cache key.
3. Ghi log/debug có che giá trị nhạy cảm.
4. Áp chính sách paging/limit.
5. Sinh ETag/version hoặc metadata có liên quan nếu cần.

Không được để **key generator normalize khác query engine**. Nếu cache gộp hai giá trị mà database xem khác nhau, kết quả sai sẽ bị cache HIT lặp lại.

| Dạng dữ liệu | Chuẩn hóa phù hợp khi hợp đồng cho phép | Không được tự suy |
| --- | --- | --- |
| Enum/status | Parse enum, viết canonical `ACTIVE` | Mọi bộ lọc đều không phân biệt hoa/thường |
| Category ID | Resolve ID dạng chuẩn, kiểm tra tenant | Alias/category name luôn tương đương |
| Boolean | Parse thành `true`/`false` chuẩn | `missing` và `false` luôn giống nhau |
| Decimal | Parse số, chuẩn `10.0` thành `10` nếu so sánh số thực sự tương đương | Đổi đơn vị tiền hoặc làm tròn trước khi query |
| String search | Trim/chuyển whitespace theo quy tắc search | Xóa dấu tiếng Việt hay lowercase tùy tiện |
| Multi-value OR filter | Loại trùng, sort nếu thứ tự không ảnh hưởng | Mọi list filter đều không có thứ tự |
| Date/time | Parse timezone, đổi về instant/range canonical | Local date và instant là một |
| Null/empty | Phân biệt hoặc hợp nhất theo contract | `null`, `""`, bỏ tham số luôn giống nhau |

**Nguyên tắc:** chỉ canonicalize khi hai input cho **cùng điều kiện lọc tại nguồn**. Tính “tương đương” phải được xác minh bằng test, không dựa trên vẻ giống nhau của chuỗi.

## 4. Bộ lọc nhiều giá trị: khi nào được sắp xếp danh sách?

Một API nhận danh sách status theo phép **OR**:

~~~http
GET /products?status=ACTIVE&status=DRAFT
GET /products?status=DRAFT&status=ACTIVE
GET /products?status=ACTIVE&status=ACTIVE&status=DRAFT
~~~

Nếu semantics là `status IN (ACTIVE, DRAFT)`, ba input trên có thể canonicalize thành:

~~~json
{"statuses":["ACTIVE","DRAFT"]}
~~~

Vì `IN` không phụ thuộc thứ tự của các giá trị và duplicate không ảnh hưởng kết quả. Khi tạo key, sort các giá trị và remove duplicates giúp cache hit tốt hơn.

Nhưng nếu input là **một pipeline ưu tiên** hoặc một danh sách có trọng số:

~~~http
GET /recommendations?preferred=books&preferred=electronics
GET /recommendations?preferred=electronics&preferred=books
~~~

thứ tự có thể quyết định thứ hạng; **không được sort mảng preferred**. Cũng không gộp các phép AND/OR khác nhau thành một key:

~~~text
status=ACTIVE AND category=books
status=ACTIVE OR  category=books
~~~

Một bộ lọc chứa nhóm logic phức tạp cần **cây biểu thức canonical** (operator và operands được chuẩn hóa theo ngữ nghĩa). Với các toán tử giao hoán như AND/OR có thể chuẩn hóa thứ tự các con **khi chắc chắn** query engine không gắn side effect/score/order; đối với `NOT`, range, proximity và ranking phải giữ đúng semantics.

### Duplicates trong URL không phải lúc nào cũng rõ nghĩa

Một framework có thể xử lý `?status=A&status=B` thành list, hoặc chọn phần tử đầu/cuối nếu binding sai. Trước khi canonicalize, hãy **định nghĩa chính xác cách parse repeated parameters**. Nếu source chỉ lấy status cuối mà key lại sort cả list, hai hệ thống sẽ không tương thích.

## 5. Missing, null, empty và default: bốn trường hợp dễ nhầm

Xét `minPrice`, `q`, `includeInactive`:

~~~http
GET /products
GET /products?q=
GET /products?includeInactive=false
GET /products?minPrice=0
~~~

Các trường hợp có thể khác nhau:

- **Tham số vắng mặt:** không áp bộ lọc hoặc dùng giá trị mặc định.
- **Chuỗi rỗng:** có thể được coi như không áp filter **nếu** API contract nói vậy.
- **`false`:** yêu cầu rõ tính năng tắt; có thể tương đương default hoặc không.
- **`minPrice=0`:** khác không có minPrice nếu nguồn có giá âm, null hoặc điều kiện nghiệp vụ khác.

Ví dụ API định nghĩa `includeInactive` mặc định `false`; nếu cả hai đường build SQL giống nhau, có thể chuẩn hóa thiếu tham số và `false` vào cùng giá trị. Ngược lại, nếu default của API đổi theo tenant hoặc feature flag, key cần chứa **policy version/tenant setting** để tránh reuse nhầm.

**Lưu ý dữ liệu `null` ở SQL:** `price >= 0` có thể loại row có `price IS NULL`, trong khi không có filter giá có thể bao gồm row đó. Vì thế không được mặc định `minPrice=0` tương đương “không lọc”.

## 6. Keyword search: normalization phải theo đúng search engine

Text search thường có nhiều transformation:

~~~text
raw keyword: "  Cà   phê  "
normalized by an example contract: "cà phê"
~~~

Nếu engine xử lý case-insensitive và collapse nhiều dấu cách trong query, việc `trim` và gom whitespace có thể hợp lý. Nhưng nếu search phân biệt dấu tiếng Việt, `ca phe` **không tương đương** `cà phê`. Nếu engine phân biệt exact phrase trong dấu ngoặc kép, tự loại khoảng trắng giữa các từ cũng có thể làm thay đổi kết quả.

Các yếu tố phải xét trong key/phiên bản policy:

- Trình phân tích search (`analyzer`) và phiên bản tokenizer.
- Locale, accent sensitivity, stemming và từ đồng nghĩa.
- Fuzzy search distance, match mode, fields tìm kiếm.
- Ranking algorithm/version và bộ trọng số tính score.
- Tìm kiếm theo index snapshot/generation nếu indexing bất đồng bộ.
- Hợp đồng dữ liệu: full-text query khác prefix/substring search.

Nếu index đổi synonym hoặc ranking logic trong khi URL giữ nguyên, **key cũ có thể sai về kết quả hoặc thứ tự**. Dùng `search-policy-vN`, index generation hoặc invalidation khi cần; chỉ đổi hash algorithm mà không thay canonical semantics chưa đủ.

## 7. Range, tiền tệ và timezone là những chiều ẩn của filter

Một filter số tiền:

~~~http
GET /products?minPrice=10.0&maxPrice=100.00&currency=USD
~~~

Có thể normalize thành:

~~~json
{
  "price": {
    "min": "10",
    "max": "100",
    "currency": "USD"
  }
}
~~~

khi nguồn dùng cùng đơn vị và so sánh decimal tương đương. Không được gộp `USD 10` với `VND 10`, hoặc âm thầm dùng floating-point dẫn tới `10.00` và `9.999999` khác nhau. Với tiền, `BigDecimal` hoặc đơn vị nhỏ nhất như cent theo currency là lựa chọn thường an toàn hơn double.

Với ngày/giờ:

~~~http
GET /events?from=2026-12-05T00:00:00+07:00
GET /events?from=2026-12-04T17:00:00Z
~~~

Hai mốc chỉ cùng một instant nếu API xem chúng là instant. Có thể canonicalize về UTC ISO 8601 sau parse. Nhưng:

~~~http
GET /events?day=2026-12-05&timezone=Asia/Ho_Chi_Minh
GET /events?day=2026-12-05&timezone=UTC
~~~

là **hai khoảng ngày địa phương khác nhau**; không bỏ timezone khỏi key. Nếu filter `last=24h` phụ thuộc `now`, key chỉ chứa chuỗi `last24h` có thể bị reuse cho khoảng thời gian khác nhau. Cần chọn:

1. Cố định **asOf/snapshot time bucket** được đưa vào key, nếu nghiệp vụ cho phép.
2. TTL ngắn và chấp nhận cửa sổ stale đo được.
3. Không cache truy vấn trượt `now` nếu yêu cầu realtime.
4. Gắn source watermark/generation cho dữ liệu theo thời gian.

**Đừng bỏ qua clock và timezone** khi thiết kế key cho dashboard theo ngày, giao dịch, tồn kho hoặc dữ liệu có cửa sổ trượt.

## 8. Sắp xếp là một phần của danh tính kết quả

Hai yêu cầu khác sort không được mặc định dùng chung key:

~~~http
GET /products?sort=price,asc&sort=name,asc
GET /products?sort=name,asc&sort=price,asc
~~~

SQL diễn giải khác nhau:

~~~sql
ORDER BY price ASC, name ASC
ORDER BY name ASC, price ASC
~~~

**Thứ tự các điều kiện `ORDER BY` là có ý nghĩa**, do đó không được sort các trường sort theo tên khi canonicalize. Một biểu diễn chuẩn nên là **danh sách có thứ tự**:

~~~json
{
  "sort": [
    {"field":"price","direction":"ASC"},
    {"field":"name","direction":"ASC"},
    {"field":"id","direction":"ASC"}
  ]
}
~~~

Trong đó `id ASC` là tie-breaker bổ sung (nếu phù hợp) để tạo thứ tự tổng (total order) ổn định. Nếu hai sản phẩm cùng giá và tên, việc không có tie-breaker có thể khiến chúng đổi vị trí qua các lần chạy; kết quả trang cũng không ổn định.

Cần đưa vào key những lựa chọn làm thay đổi thứ tự:

- Trường sort và **thứ tự ưu tiên của các trường**.
- `ASC`/`DESC`.
- `NULLS FIRST`/`NULLS LAST` nếu engine/policy hỗ trợ.
- Collation/locale cho sort theo string.
- Ranking/search score algorithm/version cho tìm kiếm.
- Tie-breaker và quy tắc tách duplicate sort fields.

**Chỉ chấp nhận sort fields trong allowlist** được ánh xạ sang cột/biểu thức đã xác minh; cache key không ngăn SQL injection. Đừng chèn trực tiếp tên cột tùy ý từ client vào câu SQL.

## 9. Sort mặc định và tie-breaker: key phải phản ánh query sau chuẩn hóa

Giả sử API có default:

~~~text
sort=createdAt:DESC, id:ASC
page=0
size=20
~~~

Hai URL:

~~~http
GET /products?category=books
GET /products?category=books&sort=createdAt,desc&sort=id,asc&page=0&size=20
~~~

có thể dùng chung key nếu ứng dụng đã validate và áp cùng quy tắc. Nhưng khi default đổi từ `createdAt DESC` sang `popularity DESC`, **bộ key cũ có thể trả sai thứ tự** nếu không tăng `queryPolicyVersion` hoặc invalidate theo deployment.

### Bẫy của phân trang khi thiếu thứ tự ổn định

Giả sử có 100 sản phẩm cùng `price=100` và query:

~~~sql
SELECT id, price
FROM products
ORDER BY price ASC
LIMIT 20 OFFSET 20;
~~~

Database có thể trả 20 row trong nhóm cùng giá theo thứ tự khác ở các lần thực thi. Đặt một cache key rất chuẩn **không sửa được query không xác định thứ tự**. Cần:

~~~sql
ORDER BY price ASC, id ASC
LIMIT 20 OFFSET 20;
~~~

Các vấn đề vẫn còn khi data thay đổi giữa việc lấy page 0 và page 1; phần cursor/snapshot sẽ phân tích sau.

## 10. Offset paging: pageIndex, pageSize và giới hạn phải nằm trong key

Offset paging phổ biến:

~~~http
GET /products?category=books&sort=price,asc&page=0&size=20
GET /products?category=books&sort=price,asc&page=1&size=20
GET /products?category=books&sort=price,asc&page=0&size=50
~~~

Khi dữ liệu và sort giống nhau, ba yêu cầu vẫn trả **ba tập con khác nhau**. Key phải chứa **page index/offset và page size/limit** sau khi normalization.

Một biểu diễn:

~~~json
{
  "filter": {"categoryId":"books"},
  "sort": [{"field":"price","direction":"ASC"},{"field":"id","direction":"ASC"}],
  "paging": {"mode":"OFFSET","pageIndex":1,"pageSize":20}
}
~~~

Nếu API nhận `offset` và `limit` thay vì `page`, có thể canonicalize sang `offset`/`limit` **khi hai cách nhập thật sự cùng semantics**. Nếu page là 1-based tại public API còn nội bộ 0-based, chuẩn hóa sau parse; đừng gộp page 1 của hai hợp đồng khác nhau vì chỉ cùng con số.

### Bảo vệ capacity và nguồn dữ liệu

- `pageSize` phải có **maximum**; ví dụ tối đa 100.
- `pageIndex` hoặc `offset` sâu cần kiểm soát; offset paging có thể tốn DB work dù result có ít dòng.
- `size=0` phải có policy rõ: reject hoặc “count-only”, không tự coi như default 20.
- Negative page/offset phải reject, không tạo key cho truy vấn bất hợp lệ.
- Mỗi `size` khác nhau tạo key khác nếu API trả page-size khác; người dùng có thể tạo nhiều key bằng các biến thể hiếm gặp.

**Không cache vô hạn mọi tổ hợp** page/size/filter chỉ vì Redis còn RAM. Phải có admission policy và đo hit rate theo độ sâu trang.

## 11. Cursor paging: cursor không phải số trang được mã hóa

Keyset/cursor paging xử lý một số vấn đề của OFFSET bằng cách dựa trên **vị trí trong thứ tự sắp xếp**:

~~~sql
SELECT id, created_at
FROM products
WHERE tenant_id = :tenantId
  AND category_id = :categoryId
  AND (
      created_at < :lastCreatedAt
      OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

Ví dụ query trang đầu:

~~~http
GET /products?category=books&sort=createdAt,desc&limit=20
~~~

Trang tiếp theo:

~~~http
GET /products?category=books&sort=createdAt,desc&limit=20&cursor=<opaque-token>
~~~

**Không được chỉ dùng cache key từ cursor**. Cursor cần được hiểu trong cùng:

- Tenant, authorization scope và dataset/visibility policy.
- Bộ lọc, sort đầy đủ và limit.
- Schema/cursor format version.
- Snapshot/generation nếu API hứa đọc một ảnh chụp nhất quán.
- Expiry và tính hợp lệ của token.

Một cursor tốt thường là token **opaque có ký/mã xác thực**, chứa ví dụ `lastCreatedAt`, `lastId`, sort/query fingerprint và expiry. Server phải kiểm tra token thuộc đúng query/scope, không chỉ base64 decode rồi tin nội dung. Nếu token chứa thông tin nhạy cảm, ký **không đồng nghĩa mã hóa**; cần mã hóa hoặc token ngẫu nhiên tra server-side state.

### Cursor có bảo đảm không bỏ/trùng khi dữ liệu thay đổi?

Cursor dựa trên keyset giúp ổn định hơn offset trong nhiều workload, nhưng **không tự bảo đảm snapshot isolation** nếu row được thêm/xóa/đổi sort key giữa các trang. Cần snapshot token, `asOf` watermark, database snapshot hoặc định nghĩa eventual paging semantics được chấp nhận.

Cache key của từng cursor-page nên chứa **fingerprint của canonical filter/sort/scope cùng cursor position/snapshot**, không dùng token chưa xác minh của người dùng làm quyền truy cập. Query chỉ có một pageIndex thì không đủ đại diện cho cursor paging.

## 12. Ví dụ end-to-end: tương đương và khác nhau thế nào?

Giả sử API có policy:

- `status` là enum uppercase, có thể nhận nhiều giá trị OR.
- `category` là ID đã validate, phân biệt tenant.
- `minPrice` là decimal (không âm) với currency cố định trong query scope.
- `sort` mặc định `createdAt DESC, id ASC`; khi sort theo price luôn thêm `id ASC` làm tie-breaker.
- `page` 0-based, default 0; `size` default 20, tối đa 100.
- Locale là `vi-VN`; projection là `product-summary-v3`.

| Hai yêu cầu | Có thể chung key? | Lý do |
| --- | --- | --- |
| `status=ACTIVE&DRAFT` và `status=DRAFT&ACTIVE` | Có, nếu parser nhận cả hai dưới dạng set OR | Đổi thứ tự filter set không đổi kết quả |
| `status=ACTIVE&status=DRAFT` và `status=DRAFT&status=ACTIVE` | Có | Tập giá trị giống nhau |
| `minPrice=10.0` và `minPrice=10.00` | Có khi so sánh decimal tương đương | Cùng giá trị số trong cùng currency |
| Bỏ sort và sort đúng default | Có | Query engine áp cùng ORDER BY |
| `sort=price:ASC,name:ASC` và `sort=name:ASC,price:ASC` | **Không** | Thứ tự ưu tiên sort khác |
| `page=0,size=20` và `page=1,size=20` | **Không** | Slice khác |
| `page=0,size=20` và `page=0,size=50` | **Không** | Kích thước result khác |
| Tenant t7 và tenant t8 | **Không** | Nguồn và quyền khác |
| Locale `vi-VN` và `en-US` | Không nếu representation/collation khác | Nội dung hoặc sort khác |
| Cursor khác trên cùng filter | Thường **không** | Vị trí slice khác |
| Query policy v3 và v4 | Không nếu semantics khác | Ranking/default/collation đã đổi |

**Điểm thực hành:** chuẩn hóa để **gộp những khác biệt không ảnh hưởng kết quả**, nhưng tuyệt đối không gộp những khác biệt về điều kiện chọn row, thứ tự row, slice, phạm vi truy cập hoặc representation.

## 13. Canonical query: định nghĩa một cấu trúc có phiên bản

Một **canonical query** là đối tượng đã validate và normalize, không phải URL thô hoặc `Map.toString()`. Tên trường phải cố định, kiểu dữ liệu phải rõ, thứ tự field trong serialization phải ổn định và không được bỏ sót các chiều ảnh hưởng kết quả.

Ví dụ canonical representation:

~~~json
{
  "keySchemaVersion": "qkey-v4",
  "queryPolicyVersion": "catalog-search-v7",
  "tenantId": "t7",
  "visibilityScope": "PUBLIC_PUBLISHED",
  "locale": "vi-VN",
  "projection": "product-summary-v3",
  "keyword": "cà phê",
  "statuses": ["ACTIVE", "DRAFT"],
  "categoryId": "books",
  "minPrice": "10",
  "maxPrice": "100",
  "currency": "USD",
  "sort": [
    "price:ASC",
    "id:ASC"
  ],
  "paging": {
    "mode": "OFFSET",
    "pageIndex": 1,
    "pageSize": 20
  }
}
~~~

Các đặc điểm cần review:

1. **Version của key schema:** đổi khi cấu trúc/encoding key thay đổi.
2. **Version của query policy:** đổi khi mặc định filter/sort, collation, ranking hoặc projection thay đổi.
3. **Tenant và phạm vi hiển thị:** không bao giờ gộp hai bộ kết quả khác quyền.
4. **Filter canonical:** giá trị dạng số/enum/list được chuẩn hóa theo semantics nguồn.
5. **Sort list giữ thứ tự:** phần tử đầu có mức ưu tiên cao nhất; có tie-breaker.
6. **Paging mode và tham số:** OFFSET khác CURSOR; page/size phải nằm trong key.
7. **Locale/projection:** khi representation hoặc thứ tự text thay đổi, key không thể bỏ chiều đó.
8. **Nguồn/snapshot:** khi query lấy từ index generation hoặc dataset snapshot khác, cần phản ánh version/generation nếu freshness contract yêu cầu.

**Không dùng `HashMap.toString()` làm canonical representation**: thứ tự phần tử/định dạng lồng nhau có thể khác và có thể gây ambiguity. Tốt hơn là một cấu trúc kiểu dữ liệu rõ, serialization ổn định hoặc encoding có length-prefix.

## 14. Tách RawSearch, NormalizedSearch và truy vấn thật

Một luồng xử lý có thể thiết kế như sau:

~~~mermaid
flowchart TD
    H["HTTP query params thô"] --> P["Parse + validation + authorization"]
    P --> N["Normalize thành NormalizedSearch"]
    N --> K["Canonical serialization và cache fingerprint"]
    N --> Q["Build SQL/search query từ cùng DTO"]
    K --> C{"Cache GET theo key"}
    C -->|"HIT"| R["Trả PageResult có đúng projection"]
    C -->|"MISS"| Q
    Q --> D[("Database / search index")]
    D --> W["Cache PUT key + TTL/version"]
    W --> R
~~~

**Điểm quan trọng nhất:** key và query thật lấy tham số từ **cùng một `NormalizedSearch`**. Nếu controller tự bỏ default size ở key nhưng repository lại dùng default size 50, kết quả cached sẽ không còn đúng.

Một mô hình Java tối giản:

~~~java
import java.math.BigDecimal;
import java.util.List;

public record SortTerm(String field, String direction) {}

public record NormalizedSearch(
        String tenantId,
        String visibilityScope,
        String localeTag,
        String projectionVersion,
        String queryPolicyVersion,
        String keyword,
        List<String> statuses,
        String categoryId,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        String currency,
        List<SortTerm> sort,
        int pageIndex,
        int pageSize) {
}
~~~

`NormalizedSearch` nên là immutable value object, tạo **sau** khi đã xác thực tenant/authorization context, parse, validate và áp default. Không cho caller truyền tùy ý `visibilityScope="ADMIN"` từ query string. Quyền và scope phải được suy ra từ security context, chính sách nghiệp vụ và nguồn đáng tin.

Nếu ứng dụng dùng `Spring Data Pageable` hoặc `Sort`, hãy chuẩn hóa những thuộc tính cần thiết sang DTO ổn định thay vì lấy `Pageable.toString()` rồi băm; một DTO cho key giúp contract không phụ thuộc tình cờ vào phiên bản `toString()` của framework.

## 15. Java: chuẩn hóa status, decimal, sort và paging có kiểm soát

Đây là ví dụ **một phần normalizer** cho query có status theo OR, price range và sort. Nó giả định endpoint có status case-insensitive theo enum, keyword trim/collapse whitespace và giá trị page/size do API cho phép. Những giả định này **phải trùng với logic truy vấn dữ liệu**.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class SearchNormalizer {
    private static final Set<String> SORT_FIELDS =
            Set.of("price", "createdAt", "name", "id");

    private SearchNormalizer() {}

    static List<String> statuses(List<String> rawStatuses) {
        if (rawStatuses == null) return List.of();
        return rawStatuses.stream()
                .map(String::trim)
                .map(x -> x.toUpperCase(Locale.ROOT))
                .peek(x -> {
                    if (!Set.of("ACTIVE", "DRAFT").contains(x)) {
                        throw new IllegalArgumentException(
                                "Unsupported status");
                    }
                })
                .distinct()
                .sorted()
                .toList();
    }

    static String keyword(String raw) {
        if (raw == null) return null;
        String normalized = raw.trim().replaceAll("\\s+", " ");
        return normalized.isEmpty() ? null : normalized;
    }

    static String decimal(BigDecimal raw) {
        if (raw == null) return null;
        BigDecimal value = raw.stripTrailingZeros();
        if (value.signum() == 0) return "0";
        return value.toPlainString();
    }

    static List<SortTerm> sort(List<SortTerm> requested) {
        List<SortTerm> terms =
                requested == null || requested.isEmpty()
                ? new ArrayList<>(List.of(
                        new SortTerm("createdAt", "DESC")))
                : new ArrayList<>(requested);

        Set<String> seen = new java.util.HashSet<>();
        List<SortTerm> canonical = new ArrayList<>();

        for (SortTerm term : terms) {
            if (term == null ||
                    !SORT_FIELDS.contains(term.field())) {
                throw new IllegalArgumentException("Unsupported sort");
            }
            String direction =
                    term.direction().toUpperCase(Locale.ROOT);
            if (!direction.equals("ASC") &&
                    !direction.equals("DESC")) {
                throw new IllegalArgumentException("Invalid direction");
            }
            if (!seen.add(term.field())) {
                throw new IllegalArgumentException(
                        "Duplicate sort field");
            }
            canonical.add(new SortTerm(term.field(), direction));
        }

        if (!seen.contains("id")) {
            canonical.add(new SortTerm("id", "ASC"));
        }
        return List.copyOf(canonical);
    }

    static void validatePaging(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Invalid page or page size");
        }
    }
}
~~~

**Đây là các hàm phụ trợ** dùng trong service tạo `NormalizedSearch`, chưa phải controller/repository hoàn chỉnh. Chúng cố ý:

- Sort status list **vì nó là set OR**.
- Giữ nguyên thứ tự `SortTerm` trong `sort`.
- Dùng `BigDecimal.stripTrailingZeros()` để thống nhất `10.0`/`10.00`.
- Từ chối sort fields ngoài allowlist, direction không hợp lệ, field trùng và paging vượt giới hạn.
- Bổ sung `id ASC` tie-breaker nếu chưa có.

**Không copy logic keyword này cho mọi search engine.** Ví dụ không lowercase hoặc bỏ dấu: normalizer phải khớp chính xác tokenizer/collation/phrase matching của nguồn. Trong sản phẩm thật còn cần kiểm tra range `min <= max`, currency, permission scope, locale, category ID, sort NULL semantics và chính sách maximum offset.

### Một chi tiết về hiệu năng

`peek` trong Stream ở ví dụ phù hợp để minh họa validate trước khi lưu danh sách, nhưng trong code production có thể tách validate thành `map` rõ ràng để dễ đọc. Phần quan trọng là mọi raw input **được validate trước khi cache lookup**; key không thể được tạo từ input không hợp lệ.

## 16. Java: sinh key không mơ hồ bằng JSON canonical và SHA-256

Khi canonical representation dài, không nên đặt toàn bộ keyword/filter JSON làm Redis key: vừa tốn memory, dễ lộ dữ liệu nhạy và tăng độ dài key. Có thể băm **một serialization có thứ tự cố định**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class QueryCacheKeyFactory {
    private final ObjectMapper mapper;

    public QueryCacheKeyFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String key(NormalizedSearch q) {
        Map<String, Object> canonical = new LinkedHashMap<>();
        canonical.put("keySchema", "qkey-v4");
        canonical.put("policy", q.queryPolicyVersion());
        canonical.put("tenant", q.tenantId());
        canonical.put("scope", q.visibilityScope());
        canonical.put("locale", q.localeTag());
        canonical.put("projection", q.projectionVersion());
        canonical.put("keyword", q.keyword());
        canonical.put("statuses", q.statuses());
        canonical.put("category", q.categoryId());
        canonical.put("minPrice",
                SearchNormalizer.decimal(q.minPrice()));
        canonical.put("maxPrice",
                SearchNormalizer.decimal(q.maxPrice()));
        canonical.put("currency", q.currency());
        canonical.put("sort", q.sort().stream()
                .map(s -> s.field() + ":" + s.direction())
                .toList());
        canonical.put("pagingMode", "OFFSET");
        canonical.put("pageIndex", q.pageIndex());
        canonical.put("pageSize", q.pageSize());

        try {
            byte[] encoded = mapper.writeValueAsBytes(canonical);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(encoded);
            return "catalog-search:qkey-v4:" +
                    HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException |
                 NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Cannot compute query cache key", e);
        }
    }
}
~~~

Điều kiện để ví dụ hoạt động đúng:

1. **Không truyền DTO chưa normalize**: `statuses`, `sort`, `locale` và decimal phải đã canonical.
2. `LinkedHashMap` duy trì thứ tự field khi Jackson serialize map theo cấu hình mặc định; **cấu hình serialization phải được cố định và test giữa các phiên bản**.
3. Các giá trị `null` được đưa vào map có chủ ý; không đổi `null` thành omitted hoặc vice versa giữa deployments nếu semantics cần phân biệt.
4. `keySchema` và `policy` được đưa vào input hash; prefix cho phép thao tác với toàn bộ namespace.
5. `SHA-256` giúp giảm chiều dài và có xác suất collision rất thấp, nhưng **không phải mã hóa bảo mật**. Một attacker biết bộ lọc có thể thử đoán hash của query có không gian nhỏ.
6. Nếu key representation có thông tin nhạy dễ đoán, cân nhắc **HMAC-SHA-256 với secret quản lý đúng**, không log raw canonical JSON chứa thông tin nhạy và không đưa secret trực tiếp vào key.
7. Trong môi trường có quá nhiều cache keys, digest 64 hex characters có overhead đáng kể. Có thể phân tích overhead/độ dài và phương án digest khác theo threat model, nhưng không cắt hash tùy tiện rồi bỏ qua collision risk.

**Băm sai canonical query không sửa được key collision về ngữ nghĩa.** Nếu thiếu `pageSize`, hai kết quả 20 và 50 items vẫn có digest bằng nhau. Nếu key chứa tenant đáng tin và page hợp lệ, hashing chỉ làm cách biểu diễn gọn và ít lộ tham số thô.

## 17. Tích hợp Spring Cache: dùng cùng DTO để truy vấn và sinh key

Với `QueryCacheKeyFactory` được đăng ký như Spring bean, service có thể dùng một `NormalizedSearch` cho cả lookup và SQL:

~~~java
@Configuration
@EnableCaching
public class QueryCacheConfiguration {
    @Bean("queryCacheKeyFactory")
    QueryCacheKeyFactory queryCacheKeyFactory(
            ObjectMapper mapper) {
        return new QueryCacheKeyFactory(mapper);
    }
}

@Service
public class ProductSearchService {
    private final ProductSearchRepository repository;

    public ProductSearchService(
            ProductSearchRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "@queryCacheKeyFactory.key(#p0)",
        unless = "#result == null"
    )
    public SearchPage<ProductSummary> search(
            NormalizedSearch query) {
        return repository.search(query);
    }
}
~~~

Ví dụ giả định `SearchPage<T>` là immutable result chứa items, page metadata, version/cursor khi cần; `ProductSearchRepository` là interface minh họa, không có sẵn trong Spring. Có thể định nghĩa `SearchPage` dưới dạng record với `List.copyOf(items)` để tránh caller sửa payload trong Caffeine.

Các điều kiện:

- Controller chỉ tạo `NormalizedSearch` **sau authorization/validation**, rồi gọi service **qua Spring-managed proxy**, không gọi `this.search(...)` nội bộ trong cùng bean.
- Repository dùng chính `query` đã normalize. Không được tự đổi default paging/sort ở lớp repository.
- `@Cacheable` dùng cache logic `catalogSearch`; phải cấu hình đúng `CacheManager` và TTL/serializer. Một annotation **không tự quy định TTL**.
- Nếu Spring Boot có nhiều `CacheManager`, chọn `cacheManager="sharedCacheManager"` hoặc `cacheResolver` rõ ràng; đừng để routing mơ hồ.
- `@Cacheable(sync=true)` có thể giúp loader cùng key trong một cache instance **nếu provider hỗ trợ**, không tự tạo single-flight xuyên các JVM.
- `unless="#result == null"` tránh cache null khi method trả null; một page rỗng nhưng hợp lệ vẫn là **kết quả khác null** và có thể được cache theo policy.

**Một câu hỏi correctness:** khi product bị cập nhật, cache entry theo query nào phải bị evict? `@Cacheable` không tự trả lời được. Thiết kế invalidation/generation ở những phần sau là bắt buộc để tránh stale search results.

## 18. Redis/Caffeine và tên cache vật lý: key nào thực sự được lưu?

Nếu dùng **RedisCacheManager**, Spring Data Redis thường tạo Redis key vật lý từ cache prefix và key đã serialize:

~~~text
Logical cacheName: catalogSearch
SpEL key: catalog-search:qkey-v4:<digest>
Physical Redis key (ví dụ): catalogSearch::catalog-search:qkey-v4:<digest>
~~~

Dấu `::` và prefix thực tế phụ thuộc `RedisCacheConfiguration` và serializer, không phải contract tuyệt đối cho mọi phiên bản. Kiểm tra cấu hình production trước khi làm `SCAN`, `DEL` hoặc dashboard.

Nếu dùng **CaffeineCacheManager**, `catalogSearch` nằm **trong heap của từng JVM**, với key Java `String`. Tám Spring Boot replicas có thể tạo tám bản sao cho cùng canonical key; RAM/heap overhead tăng theo số JVM và invalidation không tự đồng bộ.

Một ví dụ cấu hình Redis TTL cho cache truy vấn:

~~~java
RedisCacheConfiguration searchPolicy =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(45))
                .disableCachingNullValues();

RedisCacheManager redisManager =
        RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(searchPolicy)
                .withInitialCacheConfigurations(
                        Map.of("catalogSearch", searchPolicy))
                .build();
~~~

Đây là cấu hình minh họa, cần thêm imports, serializer/key prefix và connection factory thực tế. TTL 45 giây **không phải giá trị mặc định tối ưu**; phải đo độ mới dữ liệu, tần suất cập nhật, QPS và phân bố query keys.

Caffeine có thể dùng `maximumSize`, `maximumWeight`, `expireAfterWrite`, `recordStats`; Redis có `maxmemory`/eviction policy. **TTL không thay thế capacity bound**, đặc biệt với search query có tập key rất lớn.

## 19. Cache value: chỉ items hay cả metadata, total count và facets?

Kết quả phân trang thường không chỉ có danh sách items:

~~~json
{
  "items": [
    {"id":42,"name":"Bàn học","price":120},
    {"id":43,"name":"Tủ sách","price":150}
  ],
  "pageIndex":1,
  "pageSize":2,
  "totalElements":857,
  "totalPages":429,
  "sort":["price:ASC","id:ASC"],
  "sourceGeneration":27
}
~~~

Nếu cache result này theo key filter+sort+page+size, cần đảm bảo **value metadata phản ánh cùng một query/snapshot**:

- `items` chỉ là page 1, size 2.
- `totalElements` đôi khi được lấy bằng **query count riêng**; nếu count và items đến từ snapshot khác nhau, client có thể thấy tổng không khớp với thực tế.
- `totalPages` phụ thuộc `totalElements` và `pageSize`.
- Facets (`categoryCounts`, `priceBuckets`) có thể phụ thuộc **bộ lọc nhưng không phụ thuộc sort/page**; nếu cache riêng, key contract phải khác.
- `nextCursor` nếu có, phải gắn với query fingerprint/sort/generation; không thể tái sử dụng tùy tiện cho một bộ lọc khác.
- `sourceGeneration` giúp phân tích mức nhất quán nhưng chỉ hữu ích nếu được cập nhật và kiểm tra đúng.

### Khi nào tách count-cache?

Nếu `COUNT(*)` đắt nhưng được dùng lại giữa nhiều trang, có thể định nghĩa key riêng:

~~~text
catalog-count:v3:<fingerprint of tenant+scope+filter+datasetVersion>
catalog-page:v4:<fingerprint of tenant+scope+filter+sort+page+size+version>
~~~

**Count-key thường không cần sort/page** nếu count không phụ thuộc chúng, nhưng phải giữ **tenant, permission scope, filters và dataset visibility**. Count có thể được cache với TTL khác page data và có thể khác snapshot; ứng dụng phải quyết định liệu sự không khớp tạm thời có được phép không.

Không bỏ `sort` khỏi page-key chỉ vì count-key bỏ sort. Đó là hai **loại truy vấn** có hai hợp đồng value khác nhau.

## 20. Truy vấn thật phải ràng buộc parameter, không copy cache key vào SQL

Một repository có thể dùng SQL query:

~~~sql
SELECT p.id, p.name, p.price, p.created_at
FROM products p
WHERE p.tenant_id = :tenantId
  AND (:categoryId IS NULL OR p.category_id = :categoryId)
  AND (:minPrice IS NULL OR p.price >= :minPrice)
  AND (:maxPrice IS NULL OR p.price <= :maxPrice)
  AND p.status IN (:statuses)
ORDER BY p.price ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

Đây là **ví dụ cho một case khi sort=price ASC, status filter có ít nhất một giá trị**; cách bind một list rỗng vào `IN (:statuses)` phụ thuộc driver/query framework và **không có semantics SQL duy nhất**. Trong code thật cần build điều kiện theo DTO đã normalize, xử lý danh sách status rỗng rõ ràng và chọn `ORDER BY` từ allowlist, không ghép raw sort field vào SQL.

Các bất biến:

1. Parameters như tenant, category, min/max, limit/offset phải được bind/validate, không nối raw user text.
2. Cùng canonical query tạo cùng `WHERE`/`ORDER BY`/`LIMIT`/`OFFSET`.
3. Sort động chỉ chọn từ **allowlist cột/biểu thức cố định**; không dùng cache key làm cơ chế chống injection.
4. Filter permission được áp trong SQL/nguồn với source of truth đúng, không chỉ trong cache key.
5. Query engine/search index version phải được theo dõi nếu ảnh hưởng phép match/ranking.
6. Thay đổi schema/default/collation cần thay query policy version hoặc invalidate.

**Không sao chép query key của user vào SQL làm mệnh đề chính**. Key là định danh bản kết quả; query thực thi phải tuân theo ràng buộc nguồn và policy validation.

## 21. Lỗi khi cache một kết quả “đúng key” nhưng sai bản dữ liệu

Hình dung trang 0 lọc `status=ACTIVE`, sort `createdAt DESC, id DESC`. Database thêm một sản phẩm mới ở đầu danh sách sau khi cache trang 0 nhưng trước khi client hỏi trang 1:

~~~text
T0: Trang 0 có các ID 100..81 (đã cache).
T1: INSERT sản phẩm ID 101 ở đầu thứ tự.
T2: Trang 1 được truy vấn trên dữ liệu mới theo OFFSET 20.
T3: ID 81 có thể xuất hiện lại ở trang 1.
~~~

Ở đây mỗi key page 0/page 1 có thể **đúng cấu trúc** và mỗi result có thể hợp lệ riêng tại thời điểm truy vấn, nhưng hành trình phân trang có **duplicate/missing rows** do dataset thay đổi. Cache key tự nó không bảo đảm snapshot consistency giữa các trang.

Có ba lựa chọn phổ biến:

| Hợp đồng | Chiến lược | Giá phải trả |
| --- | --- | --- |
| Best-effort browsing | OFFSET + TTL, chấp nhận biến động | Có thể trùng/thiếu khi insert/delete |
| Stable keyset paging | Cursor chứa last sort tuple, sort total order | Dễ ổn định hơn nhưng vẫn không bảo đảm snapshot khi row đổi |
| Snapshot-consistent pagination | Giữ index generation/asOf/snapshot token trong request/key | Chi phí lưu snapshot/DB isolation và quản lý token |

**Không nên hứa “không bao giờ trùng sản phẩm qua nhiều trang” chỉ vì có `id` tie-breaker.** Tie-breaker ổn định thứ tự trong một snapshot; nó không đóng băng dataset giữa hai request.

## 22. Invalidation một sản phẩm có thể ảnh hưởng nhiều query keys

Một sản phẩm đổi giá hoặc status có thể ảnh hưởng rất nhiều cache entries:

~~~mermaid
flowchart TD
    U["Product 42 đổi price/status ở DB"] --> A["Query status=ACTIVE sort=price"]
    U --> B["Query category=books page=0"]
    U --> C["Query price 100..200 page=1"]
    U --> D["Query text='bàn' page=3"]
    U --> E["Count category=books"]
    U --> F["Facet count theo status/category"]
~~~

Nếu chỉ `@CacheEvict(cacheNames="productById", key="t7:42")`, các cached result lists có thể vẫn chứa product 42 với giá cũ, hoặc không loại nó khỏi kết quả khi status đổi.

Điều này là bản chất của **cache truy vấn**: một row thuộc **nhiều kết quả dẫn xuất**, và cache key theo filter/sort/page giúp tra nhanh nhưng khiến invalidation khó hơn cache key theo ID.

Các chiến lược:

1. **TTL ngắn** cho query results nếu nghiệp vụ chấp nhận eventual consistency; đơn giản nhưng không chặn stale trong khoảng TTL.
2. **Versioned generation** cho từng dataset/search index; key có generation, writer công bố generation mới sau commit/reindex theo contract.
3. **Dependency index** ánh xạ entity → các query keys có liên quan, nhưng chi phí tracking, cleanup và concurrency cao; một product đổi có thể ảnh hưởng cả page mà nó **chưa từng xuất hiện** trong cached result.
4. **Invalidation theo category/tenant scope** với key namespace hoặc tags nếu backend hỗ trợ, không mặc định Redis có tag-purge như CDN.
5. **Clear toàn cache truy vấn** khi thay đổi hiếm và working set nhỏ, nhưng có thể gây miss avalanche.
6. **Không cache** các query nhạy với cập nhật cực nhanh nếu invalidation không kinh tế.

**Chỉ nhớ tập query đang chứa product 42 chưa đủ:** khi product tăng giá hoặc đổi status, nó có thể **di chuyển vào** một trang/query trước đây không chứa nó. Dependency index đơn giản chỉ theo membership hiện tại có thể bỏ sót những cached results cần invalidate.

## 23. Tenant, phân quyền và projection: không thể chỉ cache theo filter công khai

Hai người dùng cùng gửi:

~~~http
GET /products?status=ACTIVE&sort=name,asc&page=0&size=20
~~~

không có nghĩa họ được thấy cùng dữ liệu. Hệ thống có thể có:

- Tenant t7 và t8 có catalog riêng.
- Role buyer chỉ xem sản phẩm đã publish; role editor xem cả draft.
- User A chỉ được xem một nhóm chi nhánh, user B chỉ được xem nhóm khác.
- Product visibility thay đổi theo market, hợp đồng, subscription hoặc permission policy version.
- Response có cột/field khác nhau theo projection `PUBLIC` vs `INTERNAL`.

**Cache key phải chứa đủ chiều ảnh hưởng result** hoặc sử dụng cache riêng/không cache theo chính sách. Ví dụ:

~~~text
scope = tenantId:t7 | visibility:PUBLIC_PUBLISHED | policy:v5
scope = tenantId:t7 | visibility:EDITOR_DRAFTS | policy:v5
~~~

Nếu permission là tập phức tạp tùy user, đơn giản chỉ ghi `role=EDITOR` có thể **chưa đủ**: hai editor có thể có row-level access khác nhau. Lựa chọn:

1. Chỉ cache **tập kết quả công khai chung** tại Redis, còn filter quyền cá nhân được kiểm tra ở nguồn/trong đường xử lý đúng đắn.
2. Cache theo **scope fingerprint** bắt nguồn từ quyền đã xác minh, với version/invalidation khi quyền đổi; cần cân nhắc cardinality và rủi ro dữ liệu.
3. Cache theo user ở private store nếu thực sự cần, với TTL ngắn/giới hạn dung lượng và bảo vệ PII.
4. **Bypass cache truy vấn** cho kết quả quá nhạy hoặc chính sách đổi nhanh.

**Tăng số chiều trong key không tự chứng minh authorization**: kể cả khi GET cache HIT, ứng dụng phải xác minh request được phép truy cập kết quả tương ứng; không dùng tenant/user-supplied scope từ URL làm quyền cấp phát.

Nếu kết quả còn được cache ở tầng HTTP/browser/CDN, cần thiết kế **`Vary`** cho các request headers thực sự đổi representation (ví dụ `Accept-Language`) và chính sách shared/private phù hợp. `Vary` của HTTP không tự thêm locale hoặc permission scope vào **Redis/Caffeine query key**; hai lớp cache cần có hợp đồng riêng, nhất quán.

## 24. Invalidation bằng generation: đổi khóa thay vì truy lùng mọi truy vấn

Với cache truy vấn có rất nhiều filter/sort/page kết hợp, việc evict tất cả cached keys bằng `SCAN` có thể đắt và nhiều race. Một cách thiết kế là **generation token**:

~~~text
catalog-query-generation:t7 = g27

Trước update:
    catalog-search:qkey-v4:<digest of tenant t7 + g27 + normalizedQuery>

Sau khi dữ liệu nguồn/index đã sẵn sàng:
    catalog-query-generation:t7 = g28

Lượt đọc mới:
    catalog-search:qkey-v4:<digest of tenant t7 + g28 + normalizedQuery>
~~~

Các key generation cũ vẫn có thể tồn tại đến TTL/eviction, nhưng reader đã biết generation mới **không dùng lại chúng**. Loader đã lấy g27 rồi bị pause sau update có thể ghi **vào namespace g27**, không đè key g28, nếu code khóa generation ngay từ lúc tạo key.

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant G as Generation source
    participant D as DB/index
    participant R as Redis
    participant B as Writer B
    A->>G: Đọc generation g27
    A->>D: Query g27 (có thể bị pause)
    B->>D: Commit dữ liệu/index g28
    B->>G: Công bố generation g28
    B-->>A: Reader A tiếp tục xử lý request cũ
    A->>R: PUT key có g27, TTL hữu hạn
    Note over R: Không ghi đè key g28
~~~

**Giới hạn quan trọng:**

- **Nguồn generation phải đáng tin và nhất quán**, ví dụ metadata version có cơ chế công bố đúng ranh giới; nếu nó nằm trong một Redis key có thể mất ghi khi failover, reader có thể quay lại g27 nếu không có bảo vệ.
- Đọc generation và đọc data/index phải liên hệ theo **một snapshot/generation hợp lệ** nếu yêu cầu nhất quán chặt; chỉ tăng số generation không tự tạo snapshot DB.
- Nếu query lấy từ search index cập nhật bất đồng bộ, chỉ công bố g28 **sau khi index/representation tương ứng đã sẵn sàng** theo hợp đồng; nếu không sẽ cache bản g27 dưới key g28.
- Nếu từng tenant có nhiều updates/s, tăng generation mọi update sẽ làm mất toàn bộ hit rate của tenant. Có thể partition theo category/index shard hoặc dùng version buckets có kiểm soát.
- Generation cũ phải có TTL/eviction và ngân sách dung lượng; **không mặc định việc tăng generation đã giải phóng RAM**.

Khi data cần read-your-writes, có thể mang **minimum acceptable version** vào context để caller không quay lại generation cũ, hoặc bypass cache và đọc nguồn. Mô hình versioned key là một công cụ, không phải bằng chứng mọi dữ liệu đã hội tụ.

## 25. TTL cho query result, empty result và paging metadata

TTL nên chọn theo **độ biến động của tập kết quả** và hợp đồng stale, không chỉ theo số lần query được gọi.

| Loại truy vấn | Rủi ro | Hướng chính sách |
| --- | --- | --- |
| Danh mục sản phẩm công khai ít thay đổi | Stale tên/ảnh/giá hiển thị | TTL vừa phải, event/generation khi cần |
| Tồn kho chính xác cho giữ hàng | Quyết định sai số lượng | Không dùng cached page làm nguồn quyết định |
| Empty search result | “Không có sản phẩm” khi bản ghi vừa tạo | TTL ngắn hoặc invalidate khi create |
| Category count/facets | Số lượng đổi khi insert/delete/status | TTL khác page nếu chịu lệch; generation khi cần |
| Trang sâu ít được gọi | Mỗi filter/page mới tạo entry ít tái sử dụng | Bypass cache hoặc TTL ngắn hơn |
| Trending/ranking theo thời gian | Ranking thay đổi dù row không đổi | As-of bucket hoặc ranking policy version |
| Truy vấn “last 5 minutes” | Filter đổi theo đồng hồ | Sliding bucket/short TTL/bypass |

**Result rỗng là một giá trị cache hợp lệ**, không phải Redis `nil` hoặc lỗi DB. Nó có thể giúp chống cache penetration với những bộ lọc không trả kết quả; nhưng nếu query tương lai có thể khớp row mới, hãy giới hạn TTL và xử lý invalidation.

Các lỗi **DB timeout, HTTP 503, permission denied hoặc search index unavailable** không được cache dưới dạng empty page, vì chúng không chứng minh “không có kết quả”.

TTL của metadata `totalElements` có thể khác TTL của `items`; nếu lưu cả hai trong cùng value, nên gắn cùng snapshot hoặc mô tả rõ consistency để caller không hiểu nhầm giá trị tổng là chính xác.

### TTL jitter cho nhiều query keys

Nếu một job làm ấm 5.000 query keys với cùng TTL 60 giây đúng một thời điểm, chúng có thể hết hạn đồng loạt, đẩy tải về source. Có thể thêm jitter nhỏ, ví dụ từ 50 đến 70 giây **theo ngẫu nhiên ở lúc ghi**, khi hợp đồng cho phép. Jitter giúp phân tán expiry nhưng **không** giải quyết 100 request cùng hỏi **một hot query key**.

`CacheResolver`, `@Cacheable`, Redis TTL và Caffeine `expireAfterWrite` thuộc các tầng API khác nhau; cần xác định TTL ở manager/cache provider được chọn, không mong key factory quyết định TTL tự động.

## 26. Cardinality: bộ lọc và phân trang có thể nhân số khóa rất nhanh

Giả sử một endpoint có các lựa chọn quan sát trong một cửa sổ TTL:

| Chiều query | Số biến thể khả thi trong ví dụ |
| --- | ---: |
| Category | 10 |
| Status filter sets | 4 |
| Sort mode | 3 |
| Page index | 50 |
| Page size | 2 |

Số tổ hợp tối đa theo mô hình tích là:

\[
10 \times 4 \times 3 \times 50 \times 2 = 12{,}000\ \text{query keys}.
\]

Nếu 30 tenant tương tự đều truy cập hết mọi tổ hợp, có thể tới:

\[
12{,}000 \times 30 = 360{,}000\ \text{keys}.
\]

Với giả định **mỗi cached page trung bình 8 KiB payload** (chưa tính Redis object overhead, key, serialization, allocator, index và replication), dữ liệu payload đã là:

\[
360{,}000\times 8\ \mathrm{KiB}
=2{,}880{,}000\ \mathrm{KiB}
\approx 2.75\ \mathrm{GiB}.
\]

Đây là **ước lượng giới hạn theo giả định mọi biến thể đều được cache và còn sống**, không phải forecast usage thật. Trong thực tế traffic thường tập trung vào một số filter và trang đầu; admission policy có thể làm tập entry nhỏ hơn nhiều. Nhưng một attacker hoặc crawler có thể tạo hàng nghìn bộ lọc/offset hiếm gặp, làm cache churn dù hit rate trung bình của hot set cao.

**Các biện pháp:**

1. Giới hạn `pageSize`, `pageIndex` và offset sâu.
2. Cache **trang 0–N** có tái sử dụng cao; không nhất thiết cache mọi deep page.
3. Chỉ cache query sau validation; loại những filter không có ý nghĩa hoặc quá dài.
4. Theo dõi **unique query fingerprints**, key churn, resident bytes, evictions, p95/p99.
5. Dùng TTL ngắn/weight-based admission cho value lớn, cân đối hot vs cold.
6. Rate-limit user/crawler theo request QPS, không chỉ cache entry count.
7. Khi dùng Caffeine ở nhiều JVM, nhân ngân sách local cache theo số instance; `maximumWeight` không đồng nghĩa heap bytes chính xác.

**Một key canonical đúng về mặt logic vẫn có thể tệ về mặt kinh tế.** Canonicalization làm giảm key trùng nghĩa, nhưng không thể tránh toàn bộ không gian tổ hợp.

## 27. Hot query, cache stampede và query coalescing

Một query phổ biến:

~~~http
GET /products?category=books&status=ACTIVE&sort=popularity,desc&page=0&size=20
~~~

được 1.000 client gọi cùng lúc. Khi Redis/Caffeine entry hết hạn hoặc bị evicted, nhiều request có thể cùng query database. Đây là **cache stampede**, ngay cả khi key đã canonical hoàn hảo.

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as DB
    A->>R: GET canonicalKey
    B->>R: GET canonicalKey
    R-->>A: MISS
    R-->>B: MISS
    A->>D: Query filter/sort/page
    B->>D: Query giống hệt
    D-->>A: Page result
    D-->>B: Page result
    A->>R: SETEX key result
    B->>R: SETEX key result
~~~

Hướng xử lý theo mức cần thiết:

- Trong **một JVM**, Caffeine atomic `cache.get(key, loader)` hoặc `@Cacheable(sync=true)` với provider hỗ trợ có thể gom caller cùng key.
- Trên **nhiều JVM**, local single-flight không đủ; có thể dùng Redis cache shared kết hợp per-key coordination/lease nếu số liệu duplicate source calls chứng minh cần.
- Với distributed lock, cần timeout, owner token, release an toàn; nếu dữ liệu cần correctness mạnh, stale writer vẫn phải bị chặn bằng version/fencing ở nơi publish.
- Dùng bounded source QPS, queue/bulkhead, backoff khi Redis outage; tránh đẩy toàn bộ cache miss đồng thời vào DB.
- TTL jitter phân tán nhiều keys hết hạn cùng lúc, còn một hot key vẫn cần coalescing.
- Tránh lock toàn bộ cache vì một key chậm sẽ làm những query không liên quan bị chặn.

**Key canonical giúp gom đúng các yêu cầu giống nhau.** Nhưng nếu key quá rộng, nó trả dữ liệu sai; nếu key quá chi tiết, nó làm giảm khả năng gom request và tạo quá nhiều loader.

## 28. Multi-tier Caffeine L1 + Redis L2: cùng key chưa đủ để đồng bộ

Một kiến trúc nhiều tầng:

~~~mermaid
flowchart TD
    U["HTTP request"] --> L["Caffeine L1 / từng JVM"]
    L -->|"MISS"| R[("Redis L2 / shared")]
    R -->|"MISS"| D[("Database / search index")]
    D -->|"Page result có TTL + generation"| R
    R -->|"Promote hot query"| L
~~~

Một canonical query key có thể được dùng ở cả L1/L2. Nhưng hệ thống còn phải quyết định:

1. **L1 TTL** ngắn hay dài hơn L2? Nếu L2 đã stale, L1 có thể promote bản stale và làm kéo dài cửa sổ sai.
2. Khi source update, có invalidate L2 và **tất cả JVM L1** liên quan không?
3. Nếu một JVM offline khi nhận event invalidation, có TTL/version dự phòng không?
4. Khi Redis failover do replication bất đồng bộ, primary mới có thể không còn write mới; L1 của một JVM có thể mới hơn L2.
5. `CompositeCacheManager` trong Spring Cache **không tự tạo** pipeline L1→L2 và invalidation đa JVM; cần adapter/service rõ ràng.
6. Caffeine `maximumSize`/`maximumWeight` và Redis `maxmemory` là **hai ngân sách khác nhau**.
7. Query key theo tenant/permission phải được giữ qua mọi tầng; không để L1 tạo key thiếu scope rồi L2 tạo đủ scope.

Đối với query rất đa dạng, thêm L1 có thể chỉ nhân bản các entry ít tái sử dụng trong heap mỗi JVM mà không tăng hit rate đáng kể. Hãy đo hit rate **có điều kiện** của L1 và L2, source QPS, heap GC và network trước khi thêm một tầng.

## 29. Đo lường để biết key design có hiệu quả thật hay không

| Metric | Vì sao cần | Phân đoạn hữu ích |
| --- | --- | --- |
| Query cache hit/miss | Key canonical có tạo reuse không? | Cache name, endpoint, filter family |
| Unique canonical fingerprints | Bao nhiêu biến thể query thực sự xuất hiện? | Tenant class, page depth bucket |
| Raw-to-canonical ratio | Cùng một query có nhiều URL dạng khác nhau không? | Normalization rule version |
| Key cardinality/churn | Có tạo quá nhiều entry ít reuse không? | Page/size/sort bucket |
| P50/P95/P99 query latency | Caching có giảm tail latency không? | Cache HIT vs MISS vs source |
| Source DB/index QPS | Có thật sự giảm tải nguồn không? | Query template, cost bucket |
| Redis used_memory/evicted_keys | Có bị eviction trước TTL không? | Cache namespace, node |
| Caffeine heap/GC/evictions | L1 có gây áp lực JVM không? | Cache name/instance |
| Stale-read/version mismatch | Trả kết quả cũ sau update bao lâu? | Query family, generation |
| Invalidations/generation changes | Có đang thổi bay hit rate quá thường xuyên? | Category/tenant class |
| Empty-page hit rate | Có cache các kết quả không tồn tại quá lâu không? | Query class |
| Authorization isolation failures | Có khả năng trộn scope không? | Security test/alert |

**Đừng gắn raw keyword, user ID, cursor hay digest của từng query làm metric label**: cardinality bùng nổ và có nguy cơ tiết lộ thông tin. Ghi trace/query fingerprint có lấy mẫu, tôn trọng privacy và chỉ giữ thông tin cần thiết.

### Một ước lượng latency đơn giản

Giả sử 10.000 search requests/s, cache hit rate \(h=0.75\), mỗi MISS cần một query nguồn, không tính prefetch/batch:

\[
Q_{\mathrm{source}}\approx 10{,}000(1-0.75)
=2{,}500\ \mathrm{queries/s}.
\]

Nếu canonicalization biến các URL đồng nghĩa thành cùng key và tăng hit rate thực tế lên 0.85, source QPS lý tưởng giảm còn:

\[
10{,}000(1-0.85)=1{,}500\ \mathrm{queries/s}.
\]

Đây là mô hình giả định không có concurrent miss amplification, error retries, stampede hoặc invalidation storms. Tăng hit rate **không đủ** nếu một normalization rule sai làm lộ dữ liệu tenant khác hoặc trả thứ tự sai.

## 30. Kiểm thử key: sự tương đương phải là một tính chất được kiểm tra

Những bài test quan trọng nhất không chỉ assert key string có prefix đúng, mà kiểm tra **hai query có cùng semantics cho cùng key, và hai query có thể khác result phải khác key**.

### Ma trận tình huống

| Test | Input A và B | Điều mong đợi |
| --- | --- | --- |
| Filter order | category trước status vs status trước category | **Cùng key** |
| Set filter order | statuses `[DRAFT, ACTIVE]` vs `[ACTIVE, DRAFT]` | Cùng key |
| Duplicate OR value | `[ACTIVE, ACTIVE]` vs `[ACTIVE]` | Cùng key |
| Decimal text | minPrice 10.0 vs 10.00 | Cùng key nếu source semantics giống |
| Default sort | Bỏ sort vs cung cấp sort mặc định | Cùng key |
| Sort priority | `price,name` vs `name,price` | **Khác key** |
| Sort direction | `price ASC` vs `price DESC` | Khác key |
| Page index | page 0 vs page 1 | Khác key |
| Page size | size 20 vs 50 | Khác key |
| Locale/collation | vi-VN vs en-US | Khác key khi ảnh hưởng result |
| Tenant/scope | t7 public vs t8 public | Khác key |
| Permission policy | cùng tenant nhưng policy v4 vs v5 | Khác key nếu row visibility đổi |
| Projection | summary v3 vs detail v3 | Khác key hoặc cache name |
| Index generation | g27 vs g28 | Khác key nếu generation là key dimension |
| Cursor | last tuple khác | Khác key |
| Query input invalid | size 1.000, field sort lạ | Reject trước khi tạo key |

### Một ví dụ JUnit cho hai thuộc tính cốt lõi

~~~java
@Test
void setOrderDoesNotChangeKey() {
    NormalizedSearch first = baseSearch(
            List.of("DRAFT", "ACTIVE"), 0, 20);
    NormalizedSearch second = baseSearch(
            List.of("ACTIVE", "DRAFT"), 0, 20);

    assertEquals(
            keyFactory.key(withNormalizedStatuses(first)),
            keyFactory.key(withNormalizedStatuses(second)));
}

@Test
void pageSizeChangesKey() {
    NormalizedSearch page20 =
            baseSearch(List.of("ACTIVE"), 0, 20);
    NormalizedSearch page50 =
            baseSearch(List.of("ACTIVE"), 0, 50);

    assertNotEquals(
            keyFactory.key(page20), keyFactory.key(page50));
}
~~~

`baseSearch` và `withNormalizedStatuses` là **test fixtures minh họa**, không có sẵn trong JUnit. Trước khi chạy, chúng cần tạo `NormalizedSearch` có đủ các field và thực thi đúng normalizer ở phần trên. Thực tế nên dùng **parameterized tests/property-based tests** để khám phá nhiều tổ hợp, không chỉ hai ví dụ.

### Đừng chỉ test hash equality

Cần thêm một lớp **oracle/query-equivalence test**: chạy cả hai input qua repository với dataset kiểm soát và so result sau khi normalize. Nếu normalizer tự hợp nhất hai query cho cùng key nhưng SQL lọc khác, hash equality test sẽ PASS mà sản phẩm vẫn sai.

Khi kiểm tra **query equivalence**, hãy so cả **membership, thứ tự items và page metadata**, không chỉ so hai tập ID bỏ qua thứ tự. Hai truy vấn có cùng tập row nhưng thứ tự sort khác vẫn có thể là hai kết quả trang khác nhau.

## 31. Kiểm thử integration, concurrency và tính nhất quán giữa các trang

1. **Proxy Spring:** gọi method `@Cacheable` qua Spring bean proxy, không self-invocation; xác nhận HIT thật sự không gọi repository lần thứ hai.
2. **Serialization:** ghi/đọc Redis với `SearchPage` thật, đảm bảo serializer/version tương thích và không mất metadata.
3. **Cross-tenant:** cùng filter/sort/page khác tenant không dùng chung key; kết quả không lộ dữ liệu.
4. **Visibility changes:** role/policy thay đổi; query được invalidate/versioned; không trả page thuộc quyền cũ.
5. **Sort tie-breaker:** nhiều rows cùng price/date; pagination không đổi thứ tự tùy ý trong cùng snapshot.
6. **Offset mutation:** insert/delete giữa page 0 và page 1, ghi rõ duplicate/missing theo hợp đồng best-effort.
7. **Cursor context:** token của query A dùng trên query B phải bị reject; cursor đã hết hạn hoặc bị sửa phải reject.
8. **Invalidation:** product từ ACTIVE sang INACTIVE; query list/count/facets chịu tác động được invalidated theo policy.
9. **Late loader:** A load g27 rồi bị pause, B commit/publish g28, A PUT phải không đè g28.
10. **Empty result:** cache empty page với TTL ngắn, sau insert item phải được invalidate hoặc không trả empty quá SLA.
11. **Redis outage:** cache error khác MISS; source fallback có rate limit, không biến lỗi thành empty list.
12. **Stampede:** nhiều JVM cùng MISS hot query, đo duplicate source loads và kiểm tra single-flight.
13. **Cardinality attack:** thử nhiều filter/offset ngẫu nhiên, đo eviction, used memory và p99.
14. **Rollout version:** hai app versions với policy key khác nhau, kiểm tra migration/double-memory và không dùng nhầm representation.
15. **Locale/timezone:** so query có timezone khác, search accent/collation khác và canonicalization đúng từng trường hợp.

Các test race nên dùng **barrier/latch và fake repository/clock** để điều khiển thứ tự chạy, không chỉ sleep ngẫu nhiên. Đối với Redis/Caffeine production, quan sát metrics thực tế sau canary để xác minh hit rate, source QPS và stale-read budget.

## 32. Case study: trang tìm kiếm catalog nhiều tenant

Bối cảnh: một SaaS có 8 Spring Boot instances, Redis làm cache chia sẻ cho trang danh sách sản phẩm. API nhận category, status list, khoảng giá, keyword, sort, page/size và locale. Có Caffeine local cho cấu hình UI nhưng **không cache local mọi search page** vì cardinality cao.

**Sự cố ban đầu:**

- Cache key dùng chuỗi URL thô, nên đổi thứ tự query parameters tạo hai entries dù cùng kết quả.
- Key không chứa `pageSize`, khiến page size 20 đôi khi nhận 50 items hoặc ngược lại.
- Key dùng `sort=price` nhưng không lưu direction, dẫn tới asc/desc dùng chung result.
- Default sort chỉ có `price`, thiếu `id` tie-breaker; các sản phẩm đồng giá xuất hiện lệch trang.
- Role editor có thể thấy draft nhưng cache key thiếu visibility scope.
- Sau một update giá, nhiều cached pages vẫn giữ thứ tự cũ.
- Những request page sâu và query ngẫu nhiên làm Redis churn dù hit rate trang đầu cao.

**Lộ trình chỉnh sửa:**

1. Tạo `RawSearch` parser và `NormalizedSearch` immutable; nguồn và key factory cùng dùng DTO sau validation.
2. Chuẩn hóa status OR theo tập, decimal theo giá trị số, default page/size/sort; giới hạn size tối đa 100.
3. Sort giữ thứ tự ưu tiên và luôn có unique ID tie-breaker trong truy vấn thật.
4. Thêm tenantId, trusted visibility scope, locale, projection, queryPolicyVersion vào canonical object.
5. Tạo fingerprint trên canonical JSON đã ổn định; không log raw keyword/permission fields.
6. Redis `catalogSearch` với TTL theo contract; không cache các page sâu ít reuse hoặc query quá rộng.
7. Khi nguồn commit product status/price, dùng event/generation hoặc invalidation scope đáng tin; đo thời gian hội tụ.
8. Dùng source version/generation để loader cũ không publish lại kết quả stale vào namespace mới.
9. Nếu cần cursor pagination, thêm cursor query fingerprint và snapshot policy; không nhầm `cursor` với page number.
10. Thử tính đúng đắn qua tenant/role, insert giữa hai trang, lỗi Redis, concurrent miss và canary nhiều app versions.
11. Đo raw-to-canonical ratio, unique keys, Redis memory/eviction, source QPS, p99 và stale-read rate.
12. Sau khi đạt số liệu, mới cân nhắc Caffeine L1 cho **nhóm hot canonical queries**, không nhân vô hạn mọi search page vào heap từng JVM.

**Mục tiêu:** giảm số key trùng nghĩa và tải DB **mà không đánh đổi việc trả đúng danh sách, đúng thứ tự, đúng trang và đúng quyền**. Những giá trị TTL/QPS cụ thể cần được xác nhận bằng workload thật.

## 33. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai hoặc đắt? | Cách sửa |
| --- | --- | --- |
| Dùng raw URL làm key | Thứ tự tham số/default có thể tạo key trùng nghĩa | Canonical query |
| Băm `Map.toString()` | Serialization có thể không ổn định/ambiguous | Cấu trúc/encoding ổn định, có version |
| Không đưa pageSize vào key | Trả sai số items/metadata | Key chứa mode + page + size |
| Sort field nhưng bỏ direction | ASC/DESC có thể chia key | Cả field, direction, NULL policy |
| Sort danh sách ORDER BY theo alphabet | Đổi độ ưu tiên sort | Giữ thứ tự sort, validate |
| Thiếu tie-breaker duy nhất | Trang bị reorder trong cùng snapshot | Stable total order, unique ID |
| Bỏ tenant/permission scope | Nguy cơ rò rỉ dữ liệu | Scope từ security context, isolation tests |
| Dùng SHA-256 như mã hóa bí mật | Query có thể bị đoán qua dictionary | Không log PII; HMAC khi cần |
| Gộp null/empty/zero tùy tiện | Query engine có thể phân biệt | Canonicalize đúng semantics |
| Xóa dấu tiếng Việt vô điều kiện | Sai search matching/collation | Theo analyzer và policy version |
| Bỏ timezone ở lọc ngày | Khác khoảng thời gian | Chuyển instant đúng hoặc giữ timezone |
| Cache `last24h` rất lâu | Khoảng thời gian trượt theo now | As-of bucket, TTL ngắn hoặc bypass |
| Chỉ invalidate product-by-id | Query list/count/facets vẫn stale | Generation/invalidation graph |
| Clear toàn cache mỗi update | Miss avalanche, source QPS tăng | TTL/scope version/admission |
| Cache mọi deep page | Cardinality và overhead lớn | Giới hạn page depth/cache admission |
| `@Cacheable(sync=true)` được coi là distributed lock | Multi-JVM vẫn nạp trùng | Local+distributed coordination khi cần |
| Thêm `version` nhưng không kiểm tra khi PUT | Loader cũ vẫn đè bản mới | Conditional publish/generation |
| Cache timeout DB thành empty page | Trả sai không có kết quả | Error khác empty legitimate |
| CompositeCacheManager được coi là L1→L2 | Chọn cache theo tên, không tự read-through | Multi-tier adapter có test |
| Giảm p99 bằng cách gộp khác quyền vào key | Vi phạm isolation/correctness | Chấp nhận thêm cardinality hoặc bypass |

## 34. Câu hỏi tự kiểm tra

1. Vì sao `/products?status=A&category=B` và `/products?category=B&status=A` có thể dùng chung cache key?
2. Khi nào đổi chữ hoa/thường của keyword hoặc trạng thái tạo kết quả khác?
3. Với filter `status IN (A,B)`, tại sao có thể sort/deduplicate status list? Điều gì khác khi list biểu diễn thứ tự ưu tiên?
4. `minPrice=0` có luôn tương đương bỏ `minPrice` không? Giải thích trường hợp NULL.
5. Vì sao `ORDER BY price ASC, name ASC` khác `ORDER BY name ASC, price ASC`?
6. Một tie-breaker `id ASC` giúp ích gì? Có tự bảo đảm snapshot-consistent paging khi data đổi giữa hai request không?
7. Phân biệt `page=0,size=20` với `page=0,size=50` trong key.
8. Cursor token cần chứa/kiểm tra những thông tin gì để không bị dùng sang filter/scope khác?
9. Hai local dates cùng ngày nhưng timezone khác có thể tạo cùng khoảng UTC không? Khi nào không?
10. Vì sao `last24h` có thể cần time bucket/asOf trong key?
11. Với query có cùng filter nhưng sort/page khác, liệu có thể dùng một key count chung không?
12. Tại sao `SHA-256` không đủ để giữ bí mật keyword/tenant nếu thông tin có thể đoán?
13. Vì sao Spring `@Cacheable` không tự đặt TTL Redis và không tự invalidate cached search pages?
14. Khi giá product thay đổi, chỉ biết cached queries hiện chứa nó đã đủ invalidation chưa?
15. Generation token cần được công bố ở thời điểm nào nếu search index cập nhật bất đồng bộ?
16. Với 10 categories, 4 status sets, 3 sort modes, 50 pages, 2 page sizes và 30 tenants, có tối đa bao nhiêu key theo mô hình tích?
17. `@Cacheable(sync=true)` trên Caffeine có bảo đảm chỉ một source query trên 8 JVM không?
18. Vì sao một cache HIT cao nhưng vẫn trả dữ liệu sai quyền/nhầm trang không thể coi là thành công?
19. Làm cách nào kiểm thử một cặp query được canonicalize chung thực sự có cùng kết quả từ repository?
20. Nếu loader v7 ghi sau khi writer phát generation g28, chiến lược key nào giảm khả năng đè bản mới?
21. Khi nào nên bỏ caching deep pages hoặc kết quả trượt thời gian?
22. Thiết kế một `NormalizedSearch` cho API tìm kiếm có locale, category, price, sort, cursor và permission scope.

## 35. Kết luận: khóa đúng ngữ nghĩa trước khi tối ưu hit rate

**Thiết kế khóa cho bộ lọc, sắp xếp và phân trang là bài toán xác định danh tính của một kết quả truy vấn.** Bộ lọc phải được chuẩn hóa theo đúng semantics nguồn; thứ tự `ORDER BY` phải được giữ và bổ sung tie-breaker ổn định; page index, page size hoặc cursor/snapshot phải có mặt theo loại phân trang. Tenant, scope quyền, locale, projection và query policy version là những chiều không được bỏ quên nếu chúng ảnh hưởng kết quả.

Một canonical key có thể được băm để gọn hơn, nhưng **hash không sửa được query bị thiếu chiều, không thay authorization và không đảm bảo dữ liệu mới nhất**. Query cache còn cần TTL, capacity, admission, invalidation/generation, chống stampede và kiểm thử race khi nguồn thay đổi.

Trong **DATA_CACHING**, hãy dùng một `NormalizedSearch` đã validate làm nguồn chung cho **repository và key factory**, triển khai Caffeine/Redis/Spring Cache theo hợp đồng cụ thể, và đánh giá thành công bằng **tính đúng đắn, hit/miss, số unique keys, nguồn QPS, p95/p99, bộ nhớ và stale-read** — không chỉ bằng số lượng cache HIT.

**Cache truy vấn tốt là cache nhận ra những yêu cầu thật sự tương đương, tách mọi yêu cầu có thể khác kết quả và giữ chi phí cùng độ cũ trong giới hạn đo được.**
