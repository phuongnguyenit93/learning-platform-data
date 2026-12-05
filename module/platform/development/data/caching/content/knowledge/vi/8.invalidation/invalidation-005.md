# Vô hiệu hóa danh sách, trang và kết quả tìm kiếm

## Mục tiêu học tập

Trong chương **Vô hiệu hóa** của module **DATA_CACHING**, bài này giúp bạn kiểm soát việc cache các kết quả **phụ thuộc nhiều bản ghi**: danh sách, trang phân trang, kết quả tìm kiếm, tổng số kết quả và facet. Sau bài học, bạn có thể:

- Phân biệt vô hiệu hóa cache một entity với vô hiệu hóa **truy vấn tập hợp** (*collection/query-result cache*).
- Giải thích vì sao thao tác tạo, sửa hoặc xóa một bản ghi có thể ảnh hưởng đến **nhiều danh sách và trang**, kể cả khi bản ghi chưa nằm trong kết quả đã cache.
- Thiết kế cache key đủ tham số: tenant, quyền, bộ lọc, sort, locale, cursor hoặc số trang, phiên bản và phạm vi tìm kiếm.
- Lựa chọn giữa **xóa trực tiếp**, **evict theo nhóm**, **chỉ mục phụ thuộc**, **generation/version trong cache key**, **TTL và tái kiểm chứng**.
- Giải quyết các điểm dễ sai: offset pagination dịch trang, cursor mất tính nhất quán, kết quả tìm kiếm thay đổi thứ hạng, sự kiện trễ, ghi lại bản cũ sau invalidation và nhiều tầng cache.
- Hiểu vai trò của **Caffeine, Redis và Spring Cache**, cách kiểm thử và đo độ mới, hit ratio, độ trễ, tải nguồn và chi phí dung lượng.

## 1. Vì sao vô hiệu hóa kết quả tập hợp khó hơn một bản ghi?

Với cache chi tiết sản phẩm, nếu bản ghi `SKU-123` thay đổi, key như sau thường có thể xác định trực tiếp:

```text
catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

Nhưng một sản phẩm còn có thể xuất hiện trong nhiều kết quả:

- Trang đầu danh sách sản phẩm đang bán.
- Trang 2 của danh mục phụ kiện.
- Kết quả tìm kiếm từ khóa `"bàn phím"`.
- Danh sách lọc theo giá, thương hiệu, tình trạng còn hàng.
- Danh sách sắp xếp theo giá tăng dần hoặc mức độ phổ biến.
- Số lượng kết quả, facet thương hiệu, khoảng giá và các bộ lọc động.
- Danh sách cá nhân hóa theo tenant, khu vực hoặc quyền truy cập.

Ví dụ, cache chứa một trang:

```json
{
  "items": ["SKU-101", "SKU-123", "SKU-205"],
  "total": 126,
  "page": 1,
  "pageSize": 3,
  "sort": "price_asc"
}
```

Nếu `SKU-123` tăng giá, nó có thể **rời trang 1**, sản phẩm từ trang 2 có thể **chuyển lên**, và tổng số item trên từng trang thay đổi về nội dung dù `total` không đổi. Xóa chỉ cache chi tiết `SKU-123` **không** cập nhật danh sách đã lưu.

Nếu thêm một sản phẩm mới có giá thấp hơn cả ba sản phẩm trên, trang 1 thay đổi **dù sản phẩm mới chưa từng xuất hiện trong danh sách được cache**. Đây là lý do không thể chỉ dựa vào danh sách ID hiện có trong value để quyết định tất cả phụ thuộc.

**Vô hiệu hóa cache kết quả tập hợp** là quá trình xác định bản sao của các truy vấn nào không còn đáp ứng hợp đồng về độ mới/tính đúng đắn sau một thay đổi dữ liệu, rồi làm cho chúng không thể tiếp tục được phục vụ như giá trị hợp lệ.

## 2. Phân loại tác động của thay đổi nguồn dữ liệu

Để xác định phạm vi invalidation, hãy tách ba kiểu tác động.

### 2.1. Nội dung item thay đổi nhưng tư cách thành viên không đổi

Ví dụ sửa trường mô tả ngắn của một sản phẩm, trong khi truy vấn chỉ lọc theo category, sort theo giá, và response chứa cả tên/mô tả.

Tác động:

- Cache chi tiết sản phẩm có thể cũ.
- Trang chứa sản phẩm có thể cũ **nếu value lưu cả dữ liệu mô tả**.
- Trang chỉ chứa ID có thể chưa cần đổi **nếu** phép lọc, thứ tự và số lượng không phụ thuộc trường mô tả và kết quả đọc chi tiết được nạp tươi riêng.

Vì vậy, phải biết cache đang lưu **danh sách ID**, **DTO đầy đủ**, hay một bản ghi tổng hợp khác.

### 2.2. Thay đổi tư cách thành viên của tập kết quả

Ví dụ một sản phẩm chuyển `status=DRAFT` sang `ACTIVE`, rời một danh mục, đổi brand, đổi khoảng giá hay trở nên hết hàng.

Tác động:

- Một truy vấn trước đây không chứa sản phẩm có thể bắt đầu chứa nó.
- Một truy vấn trước đây chứa sản phẩm có thể không còn chứa nó.
- `totalCount`, danh sách facet và số trang có thể đổi.

**Chỉ evict những trang đang chứa ID bị sửa là không đủ**. Cần phân tích cả bộ lọc **trước và sau** thay đổi hoặc dùng phương án vô hiệu hóa theo nhóm/generation.

### 2.3. Thay đổi thứ tự hoặc điểm xếp hạng

Ví dụ sửa giá khi sort theo `price_asc`, tăng lượt mua khi sort theo `popular_desc`, hoặc thay đổi thông tin dùng cho ranking của search engine.

Tác động:

- Item có thể di chuyển từ trang 4 lên trang 1.
- Các item khác bị dịch vị trí giữa nhiều trang.
- `nextCursor` hoặc kết quả xếp hạng theo truy vấn có thể thay đổi.

Ngay cả khi `totalCount` giữ nguyên, nội dung phân trang và cursor vẫn có thể không còn đúng với trạng thái nguồn mới.

### 2.4. Ma trận tác động ban đầu

| Thao tác nguồn | Chi tiết item | Danh sách ID | Trang lưu DTO | Count/facet/search |
| --- | --- | --- | --- | --- |
| Sửa mô tả không ảnh hưởng lọc/sort | Có thể cần xóa | Có thể giữ nếu chỉ lưu ID | Cần cập nhật nếu chứa mô tả | Search có thể đổi nếu mô tả được index |
| Sửa giá dùng để lọc/sort | Cần xóa | Có thể đổi thành viên/thứ tự | Có thể ảnh hưởng nhiều trang | Khoảng giá, thứ tự và facet có thể đổi |
| Tạo sản phẩm mới | Có key mới | Có thể thêm thành viên | Có thể dịch nhiều trang | Count/search/facet có thể đổi |
| Xóa hoặc ngừng bán | Cần xóa | Có thể bỏ thành viên | Có thể dịch trang | Count/search/facet có thể đổi |
| Thay đổi tồn kho | Tùy value | Ảnh hưởng list lọc `inStock` | Ảnh hưởng trang nếu có tồn kho | Facet trạng thái và availability có thể đổi |

Bảng trên là **các khả năng cần xét**, không phải danh sách tự động đầy đủ. Phụ thuộc thực tế do hợp đồng truy vấn, schema và index quyết định.

## 3. Thiết kế cache key cho danh sách và kết quả tìm kiếm

Mục tiêu: **cùng một truy vấn logic và cùng phạm vi dữ liệu phải ra cùng key; truy vấn khác kết quả không được trùng key**.

Một mẫu:

```text
<app>:<env>:<domain>:<schemaVersion>:<scope>:<queryHash>:<pageOrCursor>
```

Ví dụ:

```text
catalog:prod:product-list:v2:tenant-42:qh-ae103:page-1:size-20
catalog:prod:product-search:v4:tenant-42:qh-c4b9e:cursor-h82
```

`queryHash` nên được tạo từ biểu diễn **chuẩn hóa** của các tham số có ảnh hưởng:

```json
{
  "tenant": "42",
  "locale": "vi",
  "search": "ban phim",
  "filter": {
    "category": "accessories",
    "minPrice": 100000,
    "maxPrice": 600000,
    "inStock": true
  },
  "sort": [
    ["price", "asc"],
    ["id", "asc"]
  ],
  "pageSize": 20,
  "querySchemaVersion": 4
}
```

Các điểm cần xác định:

1. **Phạm vi kết quả:** tenant, locale, region, đơn vị tiền tệ, nhóm phân quyền hoặc chính sách hiển thị khi có ảnh hưởng.
2. **Đầu vào truy vấn:** search phrase, filter, sort, page size, offset/page hoặc cursor; query default phải được chuẩn hóa.
3. **Sort có thứ tự ổn định:** thêm tiêu chí tie-breaker như `id ASC` khi cần; chỉ sort theo giá có nhiều giá trùng có thể làm thứ tự không ổn định.
4. **Hash không tự thay thế phân quyền:** nếu cùng từ khóa nhưng người dùng có quyền thấy dữ liệu khác nhau, key phải phân biệt phạm vi quyền phù hợp hoặc không cache chia sẻ.
5. **Không ghi nguyên token, email hoặc thông tin nhạy cảm trong key/log**. Nếu hash của đầu vào có miền đoán được, đừng coi hash là một lớp bảo mật.
6. **Không gộp page number và cursor** vào cùng kiểu key nếu chúng có ngữ nghĩa khác nhau.
7. **Nhất quán giữa nơi đọc, ghi và invalidation:** dùng một builder/canonicalizer dùng chung theo hợp đồng.

Một `queryHash` cố định **không cho biết tập dữ liệu đã thay đổi**. Chính sách invalidation/generation/TTL vẫn phải được xây dựng riêng.

## 4. Phân trang theo offset: một thay đổi có thể làm dịch nhiều trang

Giả sử dữ liệu được sắp theo giá tăng dần và `pageSize=3`:

```text
Trước khi thêm X:

Trang 1: [A, B, C]
Trang 2: [D, E, F]
Trang 3: [G, H, I]
```

Nếu thêm X với giá thấp nhất:

```text
Sau khi thêm X:

Trang 1: [X, A, B]
Trang 2: [C, D, E]
Trang 3: [F, G, H]
Trang 4: [I]
```

Mặc dù X chỉ ở trang 1, **mọi trang tiếp theo trong ví dụ đều dịch nội dung**. Nếu chỉ invalidation trang 1 hoặc chỉ những trang chứa X, các trang khác sẽ tiếp tục phục vụ bản sao đã lỗi thời.

Tương tự, xóa A hoặc đổi giá C làm thứ tự thay đổi có thể ảnh hưởng cả nhiều trang phía sau.

### 4.1. Vì sao offset dễ gặp trùng/bỏ sót item giữa request?

Ngay cả khi **không cache**, nếu client tải trang 1 rồi trang 2 tại hai thời điểm khác nhau và dữ liệu có thêm/xóa, cách dùng `OFFSET` có thể dẫn đến một item lặp hoặc bị bỏ sót giữa hai lần tải.

Cache nhiều trang với thời điểm nạp khác nhau làm hiện tượng đó phức tạp hơn. Vô hiệu hóa đúng là cần thiết nhưng **không tự tạo một snapshot nhất quán qua nhiều request**.

Giải pháp tùy yêu cầu:

- Dùng **cursor/keyset pagination** với thứ tự ổn định khi phù hợp.
- Nếu cần duyệt một snapshot không đổi, lưu snapshot ID hoặc version mà nguồn có khả năng hỗ trợ.
- Giảm TTL cho trang thay đổi nhanh, ưu tiên cache trang đầu có lưu lượng cao hơn khi các trang sau ít được dùng.
- Định nghĩa hợp đồng UX: danh sách liên tục cập nhật hay ảnh chụp kết quả tại một thời điểm?

### 4.2. Kết quả sort/filter phụ thuộc cả hai phía thay đổi

Khi item B đổi category từ `phones` sang `accessories`, cần kiểm tra:

- Danh sách `category=phones` có thể mất B.
- Danh sách `category=accessories` có thể thêm B.
- Các trang sắp theo giá/popularity của **cả hai danh mục** có thể đổi.
- Count/facet của cả hai nhóm có thể thay đổi.

Vì vậy, sự kiện cập nhật nên cung cấp đủ **trạng thái trước/sau**, hoặc consumer có cơ chế truy vấn tác động, thay vì chỉ gửi `entityId` rồi hy vọng xóa đúng mọi query đã bị ảnh hưởng.

## 5. Cursor pagination: tốt hơn offset ở một số khía cạnh, nhưng không miễn invalidation

Với keyset pagination, cursor thường mã hóa vị trí theo khóa sort, ví dụ:

```text
sort = created_at DESC, id DESC
cursor = (created_at=2026-12-05T02:00:00Z, id=SKU-123)
```

Request trang kế tiếp có thể tìm những item có cặp `(created_at, id)` nhỏ hơn cursor theo quan hệ sort đã định.

Ưu điểm: việc thêm item mới ở đầu danh sách không nhất thiết làm những item phía sau cursor bị dịch như offset. Tuy nhiên:

- Item có thể thay đổi trường sort rồi **băng qua ranh giới cursor**.
- Xóa, đổi trạng thái hoặc điều chỉnh quyền có thể làm thay đổi kết quả.
- Cursor có thể mất hiệu lực khi schema/filter/sort đổi.
- Cache result trả về cho một cursor vẫn có TTL và có thể cũ sau cập nhật.

**Cursor không đảm bảo snapshot cố định** nếu nguồn không cung cấp snapshot/version tương ứng. Khi cursor dựa vào index tìm kiếm bất đồng bộ, cần xét cả độ trễ đồng bộ chỉ mục.

Nên thiết kế cursor đủ ngữ cảnh, có giới hạn hiệu lực hoặc phiên bản truy vấn nếu cần, và **không nhầm cursor với mã cho phép bỏ qua kiểm tra quyền**.

## 6. Search results phức tạp hơn list do index và ranking

Một kết quả tìm kiếm có thể phụ thuộc:

- Nội dung các trường được index: tên, mô tả, tag.
- Bộ lọc: category, region, availability, khoảng giá.
- Thuật toán ranking: độ liên quan, độ mới, popularity, sponsorship.
- Facet: số lượng theo brand, category, khoảng giá.
- Quyền truy cập, tenant, locale và thời điểm index được cập nhật.

Ví dụ sản phẩm bị sửa tên từ `"chuột không dây"` sang `"chuột gaming"`:

- Search `"không dây"` có thể mất sản phẩm.
- Search `"gaming"` có thể thêm sản phẩm.
- Điểm liên quan và vị trí kết quả có thể thay đổi ở các query khác.
- Facet/count có thể cập nhật muộn nếu search index đồng bộ bất đồng bộ.

Không khả thi trong mọi hệ thống để liệt kê **tất cả query từng được cache có thể bị ảnh hưởng bởi một lần sửa tài liệu**. Mỗi truy vấn tìm kiếm còn có thể có vô số kết hợp từ khóa và filter.

Do đó, search-result caching thường kết hợp một hoặc nhiều cách:

1. **TTL ngắn và có giới hạn** cho query result biến động nhanh.
2. **Generation theo index/tenant/nhóm dữ liệu**, khi thay đổi được xác nhận và cần làm mới tập kết quả.
3. **Invalidation có chọn lọc** cho những query phổ biến mà hệ thống có thể xác định phụ thuộc.
4. **Version của snapshot/index** khi nguồn tìm kiếm hỗ trợ.
5. **Không cache** một số truy vấn cực kỳ cá nhân hóa, ít tái sử dụng hoặc cần đúng ngay lập tức.

**Điểm quan trọng:** cache sạch không bảo đảm kết quả search đúng bằng database nếu **search index vẫn chậm cập nhật**. Phải đo riêng *indexing lag* và *cache invalidation lag*.

## 7. Những chiến lược vô hiệu hóa phổ biến

### 7.1. Xóa trực tiếp từng key chính xác

Thích hợp khi số query liên quan nhỏ và xác định được:

```text
DEL catalog:prod:category:v2:tenant-42:category-phones:page-1
DEL catalog:prod:category-count:v2:tenant-42:category-phones
```

Ưu điểm: giới hạn tác động, không làm mất cache không liên quan. Nhược điểm: phải biết trước **đúng tập key**; với hàng triệu biến thể query, danh sách key dễ không đầy đủ.

### 7.2. Vô hiệu hóa theo nhóm (*group-level invalidation*)

Nếu một thay đổi có thể ảnh hưởng mọi trang trong category `phones`, có thể xóa toàn bộ cache nhóm đó hoặc **tăng generation** cho nhóm. Ví dụ:

```text
Group: catalog:prod:list:tenant-42:category-phones
Affected: pages, sorts, filters thuộc nhóm này
```

Ưu điểm: an toàn hơn việc đoán chỉ một số trang. Đánh đổi: cache bị lạnh rộng, origin QPS tăng; độ chính xác của ranh giới nhóm rất quan trọng.

### 7.3. Chỉ mục phụ thuộc (*reverse dependency index*)

Tại lúc cache một truy vấn, có thể ghi quan hệ:

```text
product SKU-123 -> query keys đang chứa/đang phụ thuộc SKU-123
```

Khi `SKU-123` đổi, tìm các query key từ chỉ mục rồi evict.

**Giới hạn:** lưu **chỉ những query đang chứa sản phẩm** không bắt được trường hợp sản phẩm trước đây không phù hợp nhưng sau thay đổi lại **được thêm vào kết quả**. Muốn đúng hơn, phải theo dõi phụ thuộc theo **predicate**, category, range hoặc các thế hệ kết quả; hoặc kết hợp group-level invalidation.

Reverse index còn có chi phí RAM, việc làm sạch mapping khi TTL/eviction và race khi nhiều request cùng nạp hoặc invalidation.

### 7.4. Generation/version trong cache key

Thay vì xóa mọi key thuộc một nhóm, có thể lưu số generation hiện hành:

```text
Generation của tenant-42/category-phones: 17

Key kết quả:
catalog:prod:category-list:v3:tenant-42:phones:g17:sort-price:page-1

Sau khi có thay đổi ảnh hưởng nhóm:
Generation tăng lên 18

Key được đọc lần sau:
catalog:prod:category-list:v3:tenant-42:phones:g18:sort-price:page-1
```

Những query đọc theo generation mới **không còn truy cập entry g17**. Entry cũ có thể tiếp tục chiếm RAM đến TTL/eviction hoặc được dọn theo kế hoạch.

Điều kiện thiết kế:

- **Tăng generation nguyên tử** ở cơ chế lưu trạng thái có đủ độ tin cậy.
- Reader phải lấy generation đúng phạm vi; nếu cache generation quá lâu tại L1, reader vẫn có thể dùng key cũ.
- Với nhiều nhóm phụ thuộc, cần quy tắc snapshot/đọc generation nhất quán phù hợp.
- Không làm generation trở thành key mới sau **mọi request**; chỉ đổi khi có dữ liệu ảnh hưởng.
- Cần TTL/cleanup và giám sát memory của các generation cũ, nhất là nhóm nhiều query.

**Generation là công cụ tránh dùng lại key cũ, không tự tạo tính nhất quán mạnh**: thời điểm thay đổi database, phát sự kiện tăng generation và thời điểm reader thấy generation mới cần có hợp đồng rõ.

### 7.5. TTL và revalidation như lớp bảo vệ bổ sung

TTL ngắn giới hạn thời gian tái sử dụng một entry kể từ lúc lưu, hữu ích khi không thể tìm mọi phụ thuộc. Nhưng dữ liệu có thể cũ **ngay sau khi nguồn cập nhật**; TTL không tạo bảo đảm đồng bộ tức thời.

Có thể dùng sourceVersion, indexVersion, ETag hoặc mốc `validatedAt` để quyết định kiểm tra lại khi cần, lưu ý nếu hỏi nguồn cho mọi hit thì lợi ích giảm tải có thể biến mất.

| Chiến lược | Mức chính xác tiềm năng | Chi phí/giới hạn |
| --- | --- | --- |
| Exact-key eviction | Cao nếu biết **đủ** key bị ảnh hưởng | Khó tổng hợp đầy đủ cho tìm kiếm/filter |
| Group eviction | An toàn hơn cho phạm vi rộng xác định | Nhiều miss, cold cache, tải nguồn |
| Reverse dependency | Chọn lọc tốt cho phụ thuộc được ghi lại | Metadata và cleanup phức tạp; khó bắt item mới gia nhập query |
| Generation | Đổi thế hệ key nhanh, giảm nhu cầu quét hàng triệu key | Cần generation nhất quán, phát sinh key thế hệ cũ |
| TTL/revalidation | Dễ triển khai khi phụ thuộc không xác định | Không bảo đảm luôn mới; tăng số lần đọc nguồn |

Không có một lựa chọn đúng cho mọi workload; thường phải **kết hợp nhiều phương án**.

## 8. Thiết kế luồng cập nhật và vô hiệu hóa

Ví dụ cập nhật sản phẩm:

```mermaid
flowchart TD
    A[Nhận lệnh sửa sản phẩm] --> B[Kiểm tra quyền và dữ liệu]
    B --> C[Transaction ghi DB và ghi sự kiện outbox]
    C -->|Commit thành công| D[Publisher phát ProductChanged]
    C -->|Rollback| E[Không phát thông báo cập nhật đã commit]
    D --> F[Consumer xác định domain/query group liên quan]
    F --> G[Tăng generation hoặc xóa đúng key]
    G --> H[Thông báo L1 cache khi cần]
    H --> I[Đọc mới nạp từ nguồn theo generation hiện tại]
```

### 8.1. Sau commit không có nghĩa không bao giờ mất event

Nếu code chỉ gọi `cache.evict(...)` trong tiến trình **sau khi database commit**, tiến trình vẫn có thể crash giữa lúc commit và lúc evict. Khi cần độ tin cậy, dùng **transactional outbox** để ghi sự kiện cùng transaction với dữ liệu thay đổi, rồi xuất bản bất đồng bộ, kết hợp retry và reconciliation.

Một event có thể mang:

```json
{
  "eventId": "evt-8274",
  "entityType": "PRODUCT",
  "entityId": "SKU-123",
  "tenantId": "42",
  "sourceVersion": 51,
  "before": {
    "category": "phones",
    "priceBand": "mid",
    "status": "ACTIVE"
  },
  "after": {
    "category": "accessories",
    "priceBand": "high",
    "status": "ACTIVE"
  }
}
```

`before` và `after` là **phần thuộc tính tối thiểu cần cho phân loại phụ thuộc**, không nhất thiết là toàn bộ bản ghi. Quyền truy cập và thông tin nhạy cảm phải được xử lý theo hợp đồng bảo mật.

### 8.2. Sự kiện có thể trùng và đến sai thứ tự

Không nên giả định message broker đảm bảo đúng một lần và luôn có thứ tự tổng thể. Cần:

- Dùng `eventId` để nhận biết event đã xử lý; lưu dedup theo thời gian phù hợp.
- Dùng `sourceVersion` tăng đơn điệu **theo entity/aggregate** nếu cần phân biệt thay đổi mới và cũ.
- Tính toán group bị ảnh hưởng từ event đáng tin, hoặc đối chiếu lại với nguồn khi thiếu thông tin.
- Khi nhận lặp event, không làm cache đọc lại giá trị thấp hơn hoặc gây xóa hàng loạt không kiểm soát.
- Nếu mất event, có TTL/reconciliation giúp giảm thời gian tồn tại của kết quả lỗi thời.

**Với generation kiểu tăng số**, một event lặp có thể tăng generation nhiều lần nếu không dedup, làm cache lạnh không cần thiết. Về tính đúng đắn, phải xác định quy tắc khi event cũ đến sau event mới, đặc biệt khi event chứa `before/after`.

### 8.3. Thay đổi ở một tenant không nên làm lạnh mọi tenant

Nếu query result được phân biệt theo tenant, group invalidation cũng nên mang tenant tương ứng. Gọi `allEntries=true` trên một cache name dùng chung nhiều tenant có thể làm mất toàn bộ bản sao, tăng tải nguồn, dù thường không gây lộ dữ liệu trực tiếp.

Phạm vi invalidation nên phù hợp phạm vi quyền và key: app, environment, domain, tenant, category hoặc version, tùy hợp đồng.

## 9. Race condition: bản kết quả cũ được ghi lại sau khi đã invalidation

Đây là lỗi phổ biến với cache-aside:

```text
T1  Request A cache miss, bắt đầu truy vấn trang 1 từ DB
T2  DB trả dữ liệu thế hệ cũ; A chưa kịp ghi cache
T3  Request B sửa sản phẩm, commit
T4  B evict cache trang 1
T5  A ghi lại kết quả trang 1 **cũ** vào cùng key
T6  Request C hit trang cũ dù đã evict tại T4
```

**Xóa cache sau commit một lần không ngăn được A ghi lại bản cũ.**

### 9.1. Generation giúp giới hạn “hồi sinh” key cũ

Một luồng có generation:

```text
T1  A đọc generation=17 và dùng key ...:g17:page-1
T2  A truy vấn nguồn
T3  B commit thay đổi, tăng group generation 17 -> 18
T4  A có thể ghi kết quả cũ vào key ...:g17:page-1
T5  C đọc generation hiện tại=18 -> tìm key ...:g18:page-1
```

Reader C **không bị hit lại key thế hệ 17**, miễn là nó nhìn thấy generation 18 và dùng chính xác key đó. Tuy nhiên:

- Nếu thế hệ tại L1 bị cache quá lâu, reader có thể vẫn dùng `g17`.
- Nếu A lấy generation từ một nguồn chưa đồng bộ, phải xác định hành vi nhất quán.
- Nếu đọc generation và đọc nguồn không cùng snapshot, vẫn cần hiểu rõ thời điểm dữ liệu được cho là hợp lệ.
- Giá trị `g17` cần TTL hoặc dọn dẹp để không chiếm bộ nhớ lâu dài.

### 9.2. Evict lần hai có đủ không?

Một cách đôi khi gặp là **double deletion** (xóa trước/sau với độ trễ). Đây không phải bảo đảm tổng quát vì request chậm có thể hoàn tất ngoài khoảng chờ dự kiến và điều kiện race thay đổi. Với yêu cầu độ mới nghiêm ngặt, cần version/fencing, generation hoặc một cơ chế đồng bộ/nguồn có thẩm quyền đáp ứng hợp đồng.

### 9.3. Hai tầng cache làm race phức tạp hơn

Giả sử L1 là Caffeine ở từng JVM, L2 là Redis:

1. Consumer xóa query key ở Redis.
2. Instance A vẫn giữ trang cũ trong L1.
3. Instance B đọc L2 miss và nạp trang mới.
4. Hai người dùng nhận kết quả khác nhau tùy route.

Với nhiều tầng, cần cơ chế truyền invalidation/generation đến L1 hoặc TTL ở L1 đủ ngắn theo mức stale chấp nhận. **Xóa Redis không tự động xóa Caffeine trên các instance khác.**

## 10. Redis: từ exact-key eviction đến generation

### 10.1. Xóa chính xác key

```text
DEL catalog:prod:category-list:v2:tenant-42:phones:page-1
DEL catalog:prod:category-count:v2:tenant-42:phones
```

Lệnh này rõ phạm vi và rẻ hơn quét keyspace lớn khi biết key. Với nhiều key, có thể dùng `UNLINK` khi phù hợp để giảm thời gian thu hồi bộ nhớ trên thread chính; tuy nhiên cần kiểm tra hành vi Redis và tác động tải thực tế.

### 10.2. Không dùng `KEYS` trong đường request production

Không nên làm:

```text
KEYS catalog:prod:product-search:*
DEL <mọi key tìm được>
```

`KEYS` quét toàn keyspace và có thể gây ảnh hưởng nặng khi nhiều key. `SCAN` cho phép duyệt tăng dần theo cursor nhưng **không đảm bảo snapshot nhất quán hoặc một lần xóa nguyên tử cho cả namespace**; khi dữ liệu thay đổi trong lúc quét, cần xử lý trùng/bỏ sót theo hợp đồng SCAN. Quét theo prefix quy mô lớn trong luồng request có thể tăng độ trễ và tải Redis.

Cần cân nhắc group generation hoặc các chỉ mục phụ thuộc thiết kế có chủ đích thay vì quét mọi key search mỗi lần một sản phẩm thay đổi.

### 10.3. Generation trong Redis

Ví dụ key metadata:

```text
GET catalog:prod:gen:tenant-42:category-phones
INCR catalog:prod:gen:tenant-42:category-phones
```

`INCR` tăng generation của **một key** theo cách nguyên tử tại Redis. Ứng dụng dùng giá trị đó để xây query-result key thế hệ tương ứng.

Các ràng buộc triển khai:

- Khi metadata generation **chưa tồn tại**, có thể coi là 0 theo hợp đồng, nhưng tránh xóa/reset metadata khiến thế hệ cũ được dùng lại.
- Đọc generation là một lookup bổ sung; nếu cache nó ở L1, phải kiểm soát độ trễ invalidation.
- Đọc thế hệ mới trước khi nguồn tìm kiếm/index đã sẵn sàng có thể tạo value từ index cũ; phải phối hợp thứ tự phát sự kiện và thời điểm index áp dụng thay đổi.
- Redis Cluster phân bố key theo hash slot; thao tác nhiều key cần tuân thủ ràng buộc slot và tránh tạo hot slot do hash tag không hợp lý.
- Metadata generation là trạng thái điều khiển quan trọng, không nên để bị eviction tùy ý như cache result nếu việc reset có thể làm reader quay lại key cũ.

### 10.4. Chỉ mục phụ thuộc trong Redis

Một phương án là duy trì tập key query liên quan đến từng entity hoặc group bằng Redis Set, rồi khi update đọc các thành viên để evict.

Đánh đổi:

- Ghi **mapping** khi tạo entry; cần xử lý race giữa việc tạo entry và invalidate.
- Mapping phải được dọn khi entry TTL/evict, nếu không số thành viên tăng dù result không còn.
- Một group có nhiều biến thể có thể chứa hàng trăm nghìn key; chi phí bộ nhớ, đọc tập lớn và xóa hàng loạt tăng mạnh.
- Redis Cluster có giới hạn thao tác nguyên tử trên nhiều key ở các slot khác nhau.
- Index lưu entity **đã xuất hiện** không bắt được entity **sắp xuất hiện** do thay đổi filter/ranking.

Với nhiều query động, group generation kết hợp TTL có thể đơn giản và an toàn hơn reverse index toàn diện.

## 11. Caffeine: invalidation tại tiến trình và giới hạn đa instance

Caffeine cho phép xóa một entry theo key hoặc nhiều entry theo tập key, và xóa toàn cache object. Ví dụ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;

Cache<String, ProductListPage> listPages = Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .build();

listPages.invalidate("tenant-42:phones:price-asc:page-1");
listPages.invalidateAll(List.of(
        "tenant-42:phones:price-asc:page-2",
        "tenant-42:phones:price-asc:page-3"
));
```

Ví dụ giả định key được tạo đúng hợp đồng và các key cần xóa đã biết. `invalidateAll()` không tham số sẽ xóa **toàn bộ cache object**, không phải chỉ category hoặc tenant nếu các nhóm đó cùng nằm trong cache.

Điểm cần lưu ý:

- TTL giúp hạn chế thời gian dữ liệu cũ nhưng không thay cho invalidation khi yêu cầu độ mới cao.
- `invalidate` trong JVM A không thông báo JVM B.
- Nếu nạp list bất đồng bộ, kết quả được trả sau khi có invalidation vẫn có thể gây race, tùy luồng/provider; cần generation hoặc cơ chế khóa/phiên bản phù hợp.
- Dùng cache riêng theo domain/tenant có thể giảm phạm vi `invalidateAll`, nhưng quá nhiều cache object cũng làm cấu hình/bộ nhớ phức tạp.

Nếu có Redis L2, yêu cầu nhất quán phải tính cả luồng xóa hoặc đổi generation ở hai tầng.

## 12. Spring Cache: evict có phạm vi, không nhầm annotation với chiến lược đầy đủ

Spring Cache cho phép đánh dấu thao tác cache và eviction bằng annotation. Ví dụ:

```java
@Cacheable(
    cacheNames = "product-list",
    key = "#tenantId + ':' + #category + ':' + #page + ':' + #size"
)
public ProductListPage listProducts(
        String tenantId, String category, int page, int size) {
    return repository.findPage(tenantId, category, page, size);
}
```

Đây là **ví dụ thu gọn**: nếu kết quả còn phụ thuộc sort, filter, locale hoặc quyền, key trên **chưa đủ** và cần được mở rộng. Việc gọi `@Cacheable` không tự nhận biết entity nào tác động tới từng trang.

Có thể xóa cả một cache name:

```java
@CacheEvict(cacheNames = "product-list", allEntries = true)
public void evictAllProductLists() {
    // Lệnh evict toàn bộ product-list cache theo provider.
}
```

**Cảnh báo:** `allEntries = true` có thể loại **mọi trang của mọi tenant** trong cache name đó. Nó có thể hữu ích như biện pháp dự phòng khi phạm vi nhỏ, nhưng với hệ thống đa tenant/traffic cao có thể gây cold cache và tăng QPS nguồn.

Ngoài ra:

- `@CacheEvict` không tự bảo đảm sự kiện thay đổi đã **commit**; cần kiểm soát transaction và thứ tự.
- Trong cấu hình proxy Spring thông thường, lời gọi nội bộ `this.method()` không đi qua proxy cache interceptor; cần kiểm chứng thực tế.
- Nếu dùng RedisCacheManager, cách đặt prefix và chiến lược xóa theo cache name có thể tác động hiệu suất; không mặc định mọi evict-all rẻ hoặc không khóa đường phục vụ.
- Nếu dùng CaffeineCacheManager, eviction ở một instance không làm mất bản sao tại instance khác.
- Dữ liệu sort/filter/search phức tạp thường cần **dịch vụ invalidation theo domain**, generation, outbox và TTL riêng bên ngoài annotation.

### 12.1. Lắng nghe sự kiện sau commit

Có thể dùng Spring `@TransactionalEventListener(phase = AFTER_COMMIT)` để thực hiện logic sau khi transaction thành công trong cùng ứng dụng:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    invalidationService.invalidateAffectedGroups(event);
}
```

Đoạn này minh họa **thời điểm xử lý sự kiện sau commit trong tiến trình**, chưa phải cơ chế giao sự kiện bền vững. Nếu tiến trình chết sau commit trước khi listener thực thi hoặc xuất bản thông báo, invalidation có thể bị mất. Khi cần bảo đảm, dùng transactional outbox và consumer có retry/idempotency/reconciliation.

## 13. Kế hoạch chọn chiến lược theo loại dữ liệu

| Trường hợp | Cách tiếp cận nên thử | Đổi lại |
| --- | --- | --- |
| Danh sách category ít filter, có owner rõ | Evict nhóm category hoặc tăng generation khi create/update/delete | Cache nhóm lạnh sau thay đổi |
| Trang 1 của danh sách công khai, biến động nhanh | TTL ngắn, invalidation theo event khi khả thi | Tăng origin QPS nếu TTL quá ngắn |
| Trang offset thứ 20 ít được đọc | Cân nhắc không cache hoặc TTL ngắn; kiểm tra hit thật | Không tiết kiệm được nhiều request nguồn |
| Kết quả search tùy ý với rất nhiều query | TTL giới hạn, generation theo index/tenant nếu phù hợp, admission theo hot query | Không thể invalidation chính xác mọi query bằng entity-ID index đơn giản |
| Kết quả có ranking/personalization | Tách scope, tính TTL/rủi ro; có thể không cache chia sẻ | Key cardinality cao, nguy cơ rò rỉ nếu scope thiếu |
| Count/facet của bộ lọc | Cache và invalidation cùng hợp đồng với query, hoặc tách cache có version | Phải giữ count và items tương thích |
| Trang chứa chỉ ID, chi tiết đọc riêng | Giữ list ID khi chỉ field hiển thị thay đổi, evict detail | Có thêm lượt đọc và yêu cầu nhất quán khi ghép |

**Chọn cache theo lợi ích thật:** nếu trang sâu chỉ có một lượt xem rồi không lặp lại, cache nhiều trang có thể tốn RAM và làm phức tạp invalidation hơn giá trị đem lại.

## 14. Chọn mục tiêu độ mới và đo hiệu quả vận hành

Một thiết kế hoàn chỉnh cần nêu rõ:

- **Mức dữ liệu cũ cho phép:** ví dụ “trang danh mục có thể trễ tối đa 30 giây”, khác với “mọi lần đọc luôn đúng ngay sau commit”.
- **Thời điểm event:** commit nguồn, cập nhật search index, tăng generation, invalidation L1/L2, nạp lại kết quả.
- **Hành vi khi event lỗi:** retry, reconciliation, giới hạn TTL và cảnh báo.
- **Mức ảnh hưởng tối đa:** invalidation một category/tenant hay toàn bộ ứng dụng; lượng origin QPS tăng khi cache lạnh.
- **Độ tin cậy của read path:** key generation có đồng nhất trên mọi instance không, version có thể bị reset/mất không, sort/filter có được chuẩn hóa không.

### 14.1. Chỉ số nên đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Query-result hit ratio** theo domain | Bao nhiêu lookup list/search được phục vụ từ cache |
| **Origin/search QPS** | Tải lên database và search index sau khi evict hoặc tăng generation |
| **p50/p95/p99 latency** | Trải nghiệm người dùng, nhất là khi nhiều trang cùng cache miss |
| **Eviction/invalidation count** | Số key/group bị loại chủ động so với do thiếu RAM |
| **Invalidation lag** | Khoảng từ source commit tới khi reader không còn dùng thế hệ cũ theo hợp đồng |
| **Indexing lag** | Khoảng từ source commit tới khi search index phản ánh thay đổi |
| **Stale query-result rate** | Tỷ lệ kết quả không khớp trạng thái nguồn/index tại mốc đối chiếu đáng tin |
| **Affected key count/group cold miss** | Có vô hiệu hóa quá rộng gây bão tải lại không |
| **Generation metadata health** | Reset hoặc sai lệch generation giữa instance, tồn kho key thế hệ cũ |
| **Cache memory/key cardinality** | Query variants và generation cũ có chiếm quá nhiều RAM không |
| **Count/items/facets mismatch** | Các phần của response có được tạo từ trạng thái tương thích không |

Một kết quả cache có hit ratio cao vẫn có thể **sai** nếu trả danh sách đã cũ. Ngược lại, vô hiệu hóa mọi trang sau mỗi lần cập nhật có thể làm độ mới tốt nhưng khiến nguồn quá tải, p99 tăng. Cần đo **cả correctness, freshness, latency, origin load và capacity**.

### 14.2. Kiểm thử bắt buộc

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Tạo sản phẩm giá thấp ở đầu danh sách offset | Trang 1 và các trang bị dịch không tiếp tục phục vụ dữ liệu cũ ngoài ngân sách |
| Xóa item ở trang 1 | Các trang phía sau, count/facet được xử lý đúng |
| Đổi category A → B | Invalidation nhóm A và B, kể cả query trước đó chưa chứa item |
| Đổi giá ảnh hưởng sort/filter | Query theo giá được làm mới; sort có tie-breaker ổn định |
| Sửa mô tả không ảnh hưởng sort/filter | Nếu list lưu DTO thì làm mới phần nội dung; nếu chỉ ID thì đánh giá riêng |
| Search index cập nhật chậm | Cache invalidation không tự được coi là đã đồng bộ search |
| Event bị gửi lặp hoặc sai thứ tự | Không gây reset generation hoặc phục vụ version cũ |
| Request nạp chậm hoàn tất sau evict | Không hồi sinh key cũ đang được reader thế hệ mới dùng |
| Evict Redis nhưng L1 còn entry | Có cơ chế invalidation/TTL L1 theo SLA |
| Hết TTL nhóm nhiều hot query | Có giới hạn concurrent load và chống stampede |
| Tenant A cập nhật item | Không làm lộ dữ liệu/đánh nhầm key tenant B; cân nhắc phạm vi evict |
| Bộ nhớ Redis gần giới hạn | Key thế hệ cũ có TTL/cleanup; metadata điều khiển không bị mất tùy tiện |

## 15. Bài tập tình huống

Dịch vụ thương mại điện tử cache kết quả danh sách sản phẩm theo `tenant`, `category`, `sort`, `page` và `size`. Có hai trang offset (mỗi trang ba sản phẩm), sắp tăng dần theo giá:

```text
Trang 1: [A=100, B=200, C=300]
Trang 2: [D=400, E=500, F=600]
Tổng số sản phẩm: 6
```

Cache có TTL 5 phút. Sau khi hai trang được nạp, quản trị viên thêm sản phẩm `X=150` vào cùng category.

**Câu hỏi:**

1. Nội dung đúng của trang 1, trang 2 và tổng số sản phẩm sau khi tạo X là gì?
2. Vì sao xóa chi tiết `product:X` không xử lý được các trang đã cache?
3. Vì sao chỉ xóa trang 1 vẫn có thể khiến trang 2 không còn đúng?
4. Nếu cập nhật B từ category `phones` sang `accessories`, có thể cần invalidation những nhóm nào?
5. Search `"gaming"` chứa một tập item. Khi sửa mô tả của item chưa có mặt trong kết quả làm nó bắt đầu khớp từ khóa, reverse index chỉ lưu item đã xuất hiện có tìm ra đủ query cần evict không?
6. Mô tả ngắn một cách dùng generation `g17 → g18` để tránh request đang tải trang cũ ghi lại entry mà reader mới tiếp tục dùng.
7. Khi dùng Redis, vì sao không nên chạy `KEYS catalog:prod:search:*` trong đường request production?
8. Nếu Spring Cache gọi `@CacheEvict(allEntries=true)` trên `product-list`, phạm vi có thể rộng tới đâu?
9. Nếu database đã cập nhật nhưng search index chưa kịp nhận thay đổi, việc xóa cache search có đảm bảo dữ liệu hiện ngay không?
10. Những chỉ số nào cho biết nhóm đang **vô hiệu hóa quá rộng** hoặc **quá hẹp**?

**Gợi ý đối chiếu:**

- Sau khi thêm X: trang 1 `[A=100, X=150, B=200]`, trang 2 `[C=300, D=400, E=500]`; `total=7`. F chuyển sang trang 3 trong mô hình offset.
- `product:X` không phải key của các query-result cache; trang 1 và trang 2 đã lưu ID/dữ liệu tập hợp cũ.
- Thêm một item ở giữa làm nhiều trang bị dịch, nên invalidation chỉ trang đầu chưa đủ.
- Cả nhóm category cũ `phones` và nhóm mới `accessories` có thể đổi thành viên, thứ tự và count.
- Reverse index chỉ dựa vào ID trong kết quả **không** bắt được một item mới trở thành match; cần predicate/group generation hoặc TTL hỗ trợ.
- Reader đưa generation vào key; sau commit tăng generation, reader thấy g18 sẽ không truy cập key g17 dù một request cũ ghi trễ vào g17. Cần đảm bảo đọc generation đúng và dọn g17.
- `KEYS` có thể gây quét chặn/tốn tài nguyên trên keyspace lớn; `SCAN` không cung cấp một transaction invalidation toàn namespace.
- Có thể xóa toàn bộ cache name `product-list` trên provider, kể cả các trang/scope không liên quan nếu dùng chung một cache name.
- Không; index có độ trễ riêng, cần đo indexing lag và cache lag.
- Vô hiệu hóa quá rộng: origin QPS, cold misses, p99 và số group/key evict tăng mạnh. Quá hẹp: stale query-result, sai count/facet, invalidation lag và cảnh báo correctness tăng.

## Ghi nhớ

**Danh sách, trang và kết quả tìm kiếm là cache của một phép truy vấn, không chỉ là tập cache của các bản ghi đã xuất hiện.** Tạo/xóa/đổi bộ lọc hay thứ tự của một item có thể làm nhiều trang, số lượng kết quả và facet thay đổi. Vì thế cần phân tích **phụ thuộc truy vấn**, thiết kế key đủ scope/filter/sort/page, rồi chọn exact eviction, group invalidation, reverse index, generation hoặc TTL theo khả năng quản lý và yêu cầu độ mới. Generation giúp tránh reader thế hệ mới dùng lại key cũ nhưng cần giữ metadata nhất quán và dọn cache thế hệ cũ. Redis, Caffeine và Spring Cache cung cấp cơ chế lưu/xóa, **không tự suy ra quan hệ phụ thuộc nghiệp vụ**. Cuối cùng, phải xác minh đúng đắn khi source/index/event thay đổi, chống race/stampede, và đo đồng thời **hit ratio, độ trễ, tải nguồn, độ mới và dung lượng**.
