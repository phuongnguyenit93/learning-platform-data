# Chọn đơn vị lưu: đối tượng, kết quả truy vấn, trang hay tập hợp

> **Học phần:** DATA_CACHING · **Chương:** Phạm vi dữ liệu

Trong hệ thống có cache, câu hỏi “dùng Redis hay Caffeine?” chỉ xuất hiện **sau** câu hỏi nền tảng hơn: **mỗi cache entry đại diện cho đơn vị dữ liệu nào?** Có thể lưu một đối tượng sản phẩm, toàn bộ kết quả tìm kiếm, riêng một trang phân trang, hoặc danh sách các sản phẩm thuộc một danh mục. Cùng một nguồn dữ liệu nhưng bốn lựa chọn dẫn đến cách đặt key, số lượng entry, xác suất cache hit, chi phí cập nhật và rủi ro dữ liệu cũ rất khác nhau.

Mục tiêu của học phần DATA_CACHING là giảm độ trễ và tải nguồn dữ liệu **đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng**. Việc chọn đơn vị lưu là bước thiết kế phạm vi dữ liệu, làm nền cho các bài thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả vận hành.

## 1. Sau bài này, bạn cần quyết định được điều gì?

Với mỗi luồng đọc dữ liệu, bạn cần trả lời:

1. Người dùng đang yêu cầu **một bản ghi, một kết quả theo bộ lọc, một trang kết quả, hay một nhóm dữ liệu có ý nghĩa nghiệp vụ**?
2. Các request nào được phép chia sẻ cùng một entry, và thuộc tính nào phải tham gia cache key?
3. Khi một bản ghi được tạo, sửa, xóa hoặc đổi quyền truy cập, **những entry nào có khả năng sai**?
4. Entry có kích thước bao nhiêu, bao nhiêu khóa có thể phát sinh, và bao nhiêu khóa được truy cập lại trước khi hết TTL?
5. Nếu cache miss hoặc cache ngừng hoạt động, hệ thống có trả về đúng kết quả từ nguồn không?

## 2. Bốn đơn vị lưu khác nhau như thế nào?

Giả sử dịch vụ bán hàng có dữ liệu:

- Một sản phẩm có `id`, `tenantId`, tên, giá, trạng thái và `updatedAt`.
- API `GET /products/735` trả chi tiết sản phẩm.
- API `GET /products?category=42&sort=newest&page=0&size=20` trả một trang danh mục.
- API `GET /products/search?q=keyboard&brand=A` trả kết quả tìm kiếm theo bộ lọc.
- Trang chủ cần một nhóm “20 sản phẩm nổi bật” được tuyển chọn theo quy tắc nghiệp vụ.

| Đơn vị cache | Entry lưu gì? | Key điển hình | Lợi thế | Rủi ro chính |
| --- | --- | --- | --- | --- |
| **Đối tượng** (*object/entity view*) | Một đối tượng hoặc DTO theo ID | `product:v3:t17:id735` | Nhiều màn hình dùng lại một đối tượng; invalidation theo ID | Không tự phản ánh thay đổi thứ tự, số lượng hoặc membership của danh sách |
| **Kết quả truy vấn** (*query result*) | Danh sách ID, bản ghi hoặc kết quả tính từ một bộ lọc | `search:v2:t17:hash(filters)` | Tránh chạy lại truy vấn/tính toán đắt tiền | Số tổ hợp khóa lớn; một bản ghi đổi có thể ảnh hưởng nhiều truy vấn |
| **Trang** (*page*) | Một lát cắt kết quả phân trang hoặc response đã dựng | `category-page:v4:t17:c42:sort-newest:p0:s20` | Phục vụ nhanh chính xác phần người dùng hay mở | Thêm/xóa/chuyển thứ tự có thể làm dịch chuyển nhiều trang |
| **Tập hợp** (*collection*) | Nhóm phần tử có ý nghĩa nghiệp vụ, thường là ID và thứ tự | `featured:v2:t17:locale-vi` | Key theo nhóm ổn định; thuận tiện tái sử dụng membership | Phải theo dõi phần tử nào vào/ra nhóm và đồng bộ với đối tượng |

**Phân biệt hai khái niệm dễ nhầm:** “Kết quả truy vấn” gắn với **đầu vào truy vấn bất kỳ** như từ khóa, nhiều bộ lọc, khoảng giá; “tập hợp” gắn với **một nhóm logic được định danh** như `featured-products`, `category:42:top20`, hoặc danh sách mã hàng mà hệ thống quản lý. Một tập hợp có thể được xây bằng truy vấn, nhưng key, cách cập nhật và phạm vi tái sử dụng của nó thường do nghiệp vụ quyết định.

Từ “trang” trong caching còn có thể chỉ **toàn bộ HTML/HTTP response**. Bài này tập trung vào **một trang của kết quả phân trang**; phần 5 giải thích thêm khi cache cả response HTTP.

## 3. Cache theo đối tượng: đơn vị nhỏ, dễ tái sử dụng

### 3.1. Chọn khi nào?

Một đối tượng là đơn vị hợp lý khi:

- Có ID ổn định và được đọc từ nhiều luồng khác nhau: chi tiết sản phẩm, giỏ hàng, gợi ý liên quan, trang danh mục.
- Từng đối tượng có thể cập nhật độc lập và có cách biết khi nào cần làm mới.
- Một số ID “nóng” được đọc nhiều lần trong khoảng TTL.
- Bản biểu diễn cache được phép dùng chung cho đúng tập người dùng.

Ví dụ một lần đọc `productView(tenant=17, id=735)` tạo cache entry:

~~~text
Key:
  product-view:v3:tenant=17:id=735

Value:
  {
    "id": 735,
    "name": "Bàn phím cơ",
    "displayPrice": 1250000,
    "currency": "VND",
    "updatedAt": "2026-01-12T08:30:00Z"
  }
~~~

Trong ví dụ này, `product-view` là **DTO đọc** đã được xác định rõ trường và quyền truy cập, không phải entity JPA đang được quản lý bởi một phiên làm việc. Đưa entity ORM có lazy proxy hoặc quan hệ hai chiều trực tiếp vào Redis có thể gây lỗi serialize, truy vấn bất ngờ hoặc phụ thuộc trạng thái persistence context.

### 3.2. Cache đối tượng không tương đương cache danh sách

Giả sử danh mục 42 được sắp theo `updatedAt DESC`. Khi sản phẩm 735 đổi tên và `updatedAt`:

- Entry đối tượng `product:735` cần bị vô hiệu hóa hoặc cập nhật.
- **Vị trí** của sản phẩm 735 trong danh mục có thể thay đổi.
- Danh sách ID hoặc trang đã lưu trước đó cũng có thể sai, **ngay cả khi từng đối tượng được đọc lại từ nguồn**.

Đây là lỗi phổ biến: cập nhật cache object nhưng quên invalidation cache chứa **membership, thứ tự và số lượng**.

### 3.3. Chọn representation nhỏ và an toàn

Nên cache DTO bất biến, chỉ gồm trường thực sự được sử dụng. Nếu thông tin giá, tồn kho hoặc quyền xem khác nhau theo người dùng, **không dùng chung** một `ProductView` với key chỉ dựa vào ID; có thể:

- Tách metadata công khai (`ProductPublicView`) khỏi giá cá nhân hóa.
- Thêm tenant, nhóm giá, locale, currency hoặc phiên bản quyền vào key **khi chúng thật sự làm thay đổi giá trị**.
- Không cache dữ liệu nhạy cảm nếu không có chính sách cách ly, xóa và kiểm soát tính mới tương xứng.

Hãy nhớ một object có thể có nhiều phiên bản biểu diễn: chi tiết, thẻ sản phẩm, kết quả mobile. Tránh đưa hàng loạt trường không dùng tới vào mọi entry; đồng thời tránh tạo quá nhiều biến thể khiến hit rate giảm.

## 4. Cache kết quả truy vấn: lợi khi truy vấn đắt và có mẫu lặp

### 4.1. Cái gì được lưu?

Một request tìm kiếm có thể phụ thuộc từ khóa, bộ lọc, sắp xếp, tenant, quyền truy cập và phiên bản dữ liệu. Hai kiểu value thường gặp:

**A. Lưu kết quả đầy đủ**

~~~text
search-result:v2:t17:filterhash=8fd... ->
  [{id: 735, name: ..., price: ...}, {id: 918, ...}, ...]
~~~

Phù hợp khi kết quả tương đối nhỏ, ít thay đổi và chi phí dựng response là phần đáng kể. Nhược điểm: cùng một sản phẩm bị nhân bản vào nhiều entry; cập nhật trường sản phẩm có thể buộc invalidation rất rộng.

**B. Lưu ID và metadata của kết quả**

~~~text
search-ids:v2:t17:filterhash=8fd... ->
  {ids: [735, 918, 221], total: 3, generatedAt: "..."}
~~~

Sau đó lấy các `ProductView` theo ID (có thể từ object cache), **giữ đúng thứ tự danh sách ID**. Cách này giảm trùng lặp nội dung nhưng phải tính thêm chi phí fan-out nhiều object lookup; nếu hydrate nhiều ID riêng lẻ tại DB có thể tạo N+1. Nên sử dụng batch lookup khi phù hợp.

Trường `total` cũng có vòng đời đúng đắn riêng. Một kết quả ID còn hợp lệ không đồng nghĩa con số tổng kết quả, facet hay aggregation còn chính xác.

### 4.2. Chuẩn hóa query key

Hai request cùng ngữ nghĩa phải tạo **cùng key**:

~~~text
?brand=A&color=black&sort=price_asc
?sort=price_asc&color=black&brand=A
~~~

Quy trình tạo khóa minh họa:

~~~text
1. Xác định tenant và phạm vi dữ liệu được phép đọc.
2. Chuẩn hóa filter: tên trường, giá trị, kiểu dữ liệu, giá trị mặc định.
3. Sắp xếp các filter không phụ thuộc thứ tự; giữ thứ tự nơi ngữ nghĩa cần.
4. Ghi rõ sort, locale, currency, projection, version của thuật toán.
5. Serialize theo định dạng xác định (canonical).
6. Hash biểu diễn chuẩn, thêm prefix và version cho cache key.
~~~

Không dùng trực tiếp toàn bộ query string chưa chuẩn hóa. Không đưa token, mật khẩu hoặc dữ liệu cá nhân thô vào key/log. Nếu dùng hash rút gọn, cần cân nhắc xác suất va chạm; việc hash **không tự bổ sung** tenant hay bảo đảm phân quyền.

### 4.3. Khi nào nên tránh?

Giả sử 100.000 request tìm kiếm tạo ra 95.000 tổ hợp filter khác nhau trong khoảng 5 phút, còn TTL dự kiến là 30 giây. Nhiều kết quả có thể hết hạn trước khi được truy cập lần hai. Chi phí lưu, tạo key, invalidation và bộ nhớ có thể lớn hơn số truy vấn tránh được.

Ngoài ra, thay đổi một sản phẩm có thể ảnh hưởng nhiều kết quả: không chỉ truy vấn trước đây **chứa** sản phẩm, mà cả truy vấn trước đây **chưa chứa** nó (do sản phẩm vừa đáp ứng bộ lọc). Vì vậy chỉ “tìm các query có ID này rồi xóa” thường **không đủ** để invalidation chính xác.

Ứng viên tốt hơn là số ít truy vấn lặp lại, truy vấn phân tích rất đắt, filter giới hạn hoặc bộ lọc được chuẩn hóa thành các nhóm ổn định.

## 5. Cache theo trang: một lát cắt cụ thể của kết quả

### 5.1. Trang phân trang

Với API:

~~~http
GET /products?category=42&sort=newest&page=0&size=20
~~~

Ta có thể lưu 20 mục của trang 0 thay vì toàn bộ danh mục. Key phải bao hàm:

~~~text
product-page:v4:tenant=17:category=42:
sort=newest:page=0:size=20:locale=vi
~~~

Đối với cursor pagination, key có thể dùng `cursor` đã được chuẩn hóa (hoặc token hash) thay vì `page`; phải giữ điều kiện truy vấn, sort và phạm vi dữ liệu. Không trộn trang của các kích thước hoặc thứ tự khác nhau.

**Vấn đề dịch chuyển trang:** Nếu một sản phẩm mới xuất hiện đầu danh mục, phần tử thứ 20 có thể chuyển sang trang 1. Khi đó trang 0 **và** trang 1 được cache trước đó có thể không còn tương thích. Xóa chỉ cache của sản phẩm mới là chưa đủ.

Với danh sách thay đổi liên tục, cân nhắc:

- TTL ngắn cho những trang đầu được truy cập nhiều.
- Version của danh mục/bộ lọc trong page key để tạo một “thế hệ” key mới khi membership/sort thay đổi.
- Cursor pagination có tiêu chí sắp xếp ổn định và, nếu nghiệp vụ đòi hỏi, cơ chế snapshot/nhất quán xuyên các trang.
- Không cache trang sâu nếu gần như không có lượt truy cập lặp lại.

Một cursor không tự động bảo đảm dữ liệu xuyên nhiều trang nhất quán khi bản ghi bị thêm, xóa hoặc đổi thứ tự; điều đó phụ thuộc query và cơ chế snapshot.

### 5.2. Cache cả trang HTML hoặc HTTP response

Trường hợp trang công khai như landing page hoặc trang danh mục tĩnh, có thể cache **toàn bộ response đã dựng**, gồm nội dung, ngôn ngữ và các biến thể có ảnh hưởng đến dữ liệu.

~~~text
http-page:v2:public:locale=vi:
path=/catalog/keyboard:theme=standard
~~~

Cache response cần đánh giá HTTP semantics:

- `Cache-Control`, `ETag`, `Last-Modified` và revalidation có ý nghĩa khác với một cache nội bộ.
- `Vary` xác định các request-header khiến response khác nhau; cần nhất quán với key của reverse proxy/CDN.
- Cookie, quyền đăng nhập, giá cá nhân hóa hoặc thông tin người dùng có thể khiến response không được chia sẻ công khai.
- Nếu cache toàn trang, chỉ một khối dữ liệu nhỏ thay đổi cũng có thể buộc tái dựng cả response.

**Trang phân trang** là một đơn vị kết quả của API; **trang HTTP** là một response hoàn chỉnh. Cùng gọi là “page cache” nhưng chi phí và ranh giới an toàn khác nhau.

## 6. Cache theo tập hợp: quản lý membership và thứ tự

Tập hợp là danh sách/phân nhóm được định danh theo nghiệp vụ, chẳng hạn:

~~~text
featured-products:v2:tenant=17:locale=vi ->
  {
    "orderedIds": [735, 102, 918, 221],
    "selectionVersion": 41,
    "generatedAt": "..."
  }
~~~

Ở đây value có thể là **danh sách ID có thứ tự**, sau đó dùng object cache để lấy chi tiết. Khi nhóm rất nhỏ và hiếm thay đổi, cũng có thể lưu cả các DTO để giảm số lần lookup.

### 6.1. Tập hợp khác kết quả truy vấn ở điểm nào?

| Câu hỏi | Tập hợp nghiệp vụ | Kết quả truy vấn linh hoạt |
| --- | --- | --- |
| Ai định nghĩa nhóm? | Quy tắc rõ ràng: “sản phẩm nổi bật”, “top 20 danh mục 42” | Tổ hợp filter do từng request cung cấp |
| Số lượng key | Thường biết trước hoặc tăng có kiểm soát | Có thể rất lớn theo bộ lọc và từ khóa |
| Khi nào cập nhật? | Theo sự kiện membership, lịch chọn lại, version nhóm | Theo thay đổi dữ liệu liên quan đến filter |
| Có thể lưu ID riêng? | Rất phù hợp | Phù hợp nếu tránh được fan-out tốn kém |
| Sai lệch hay gặp | ID đã bị xóa, nhóm đổi thứ tự, nhóm thiếu thành viên mới | Kết quả không còn khớp điều kiện, count/facet sai |

Ví dụ “sản phẩm nổi bật” do biên tập viên chọn 20 ID mỗi ngày có thể cache bằng một key theo tenant và locale. Nhưng “tất cả sản phẩm có giá 1–2 triệu, màu đen, còn hàng, sort theo đánh giá” thường nên được xem là kết quả truy vấn có nhiều biến thể.

### 6.2. Tách membership khỏi dữ liệu phần tử

Một kiến trúc thực dụng:

~~~text
GET /home/featured
       |
       v
Cache tập hợp: featured:t17 -> [735, 102, 918]
       |
       v
Batch lấy các ProductView:
   cache object theo ID -> miss thì đọc DB theo batch
       |
       v
Ghép kết quả theo đúng thứ tự [735, 102, 918]
       |
       v
Response
~~~

Ưu điểm: cập nhật tên sản phẩm không nhất thiết buộc tạo lại danh sách ID. Khi một ID bị loại khỏi nhóm, invalidation tập hợp là bắt buộc. **Tách cache không loại bỏ yêu cầu đồng bộ:** các version khác nhau giữa membership và object có thể tạo ảnh chụp dữ liệu không nhất quán.

Nếu “nhóm nổi bật” có thông tin chụp tại một thời điểm cụ thể, ví dụ bảng xếp hạng chốt lúc 09:00, có thể lưu **một snapshot gồm cả phần tử và giá trị** theo version. Khi đó bảo toàn tính nhất quán trong snapshot quan trọng hơn việc tái sử dụng object riêng lẻ.

## 7. Mỗi đơn vị dẫn đến chiến lược invalidation khác nhau

Xem sự kiện: sản phẩm 735 được đổi tên, tăng giá và chuyển từ danh mục 42 sang 43.

| Đơn vị | Thay đổi nào khiến entry có nguy cơ sai? | Phản ứng thường gặp |
| --- | --- | --- |
| Đối tượng `product:735` | Bất kỳ trường nào có trong DTO thay đổi | Evict/update theo ID sau khi thay đổi nguồn thành công |
| Truy vấn lọc theo giá/danh mục | Sản phẩm bắt đầu hoặc ngừng khớp filter, đổi thứ tự/count | Evict các họ truy vấn liên quan, tăng version dữ liệu hoặc TTL phù hợp |
| Trang của danh mục 42/43 | Thay đổi membership hay thứ tự làm dịch chuyển trang | Invalidate các page theo nhóm/version, không chỉ trang chứa 735 trước đó |
| Tập hợp `category:42:top20` | Sản phẩm rời nhóm hoặc thứ hạng đổi | Tính lại hoặc invalidate membership danh mục 42; có thể cả 43 |
| Trang HTTP dùng dữ liệu này | Response hiển thị trường/nhóm vừa đổi | Purge/revalidate response tương ứng, chú ý CDN và bản cache nhiều tầng |

### 7.1. TTL, eviction và invalidation không thay thế nhau

- **TTL** định giới hạn thời gian một entry được xem là hợp lệ theo chính sách; không tự phát hiện thay đổi ngay lập tức.
- **Eviction** giải phóng dung lượng theo kích thước/độ phổ biến/budget; một entry bị eviction vẫn có thể đang mới, còn một entry chưa bị eviction vẫn có thể đã cũ.
- **Invalidation** chủ động đánh dấu/xóa entry vì nguồn hoặc quy tắc đã thay đổi.

Nếu cần khống chế tuổi dữ liệu tính từ lần nạp, dùng chính sách hết hạn theo thời điểm ghi (`expire-after-write`) hoặc version tương ứng; chỉ dùng `expire-after-access` có thể khiến entry “nóng” tồn tại rất lâu dù nguồn đã đổi.

TTL ngắn làm giảm thời gian stale trong một số điều kiện nhưng cũng gây thêm miss, tăng tải nguồn và nguy cơ nhiều key hết hạn đồng thời. Lựa chọn dựa trên **ngưỡng stale được chấp nhận**, tần suất cập nhật, chi phí miss và cơ chế invalidation.

### 7.2. Invalidation phải tính cả thời điểm giao dịch hoàn tất

Khi cập nhật DB trong transaction, cần đảm bảo sự kiện xóa/cập nhật cache tương ứng với **dữ liệu đã commit**, không chỉ với việc hàm service trả về. Nếu xóa cache quá sớm, một request song song có thể nạp lại giá trị cũ trước khi DB commit.

Với ứng dụng nhiều instance, việc publish sự kiện invalidation, outbox hoặc key version giúp các instance nhận cùng thay đổi. Tuy nhiên vẫn cần xử lý lỗi gửi sự kiện và thứ tự thực thi; nếu yêu cầu nhất quán mạnh, không được mặc định rằng cache-aside + TTL đáp ứng được yêu cầu đó.

## 8. Quy trình chọn đơn vị cache

Sơ đồ quyết định đơn giản:

~~~mermaid
flowchart TD
    A["Xác định đoạn đọc tốn kém và lặp lại"] --> B{"Người dùng cần một đối tượng theo ID?"}
    B -->|Có| C["Ưu tiên đánh giá object cache"]
    B -->|Không| D{"Đầu ra là nhóm nghiệp vụ ổn định?"}
    D -->|Có| E["Đánh giá collection cache theo membership"]
    D -->|Không| F{"Có nhiều truy cập lặp vào cùng trang?"}
    F -->|Có| G["Đánh giá page cache theo bộ lọc + page/cursor"]
    F -->|Không| H{"Có truy vấn/tính toán đắt lặp cùng tham số?"}
    H -->|Có| I["Đánh giá query-result cache"]
    H -->|Không| J["Tối ưu nguồn; chưa thêm cache"]
    C --> K["Kiểm tra quyền, TTL, invalidation, hit, bộ nhớ"]
    E --> K
    G --> K
    I --> K
~~~

Sơ đồ là **điểm khởi đầu**, không cấm kết hợp các đơn vị. Một sản phẩm có thể nằm trong object cache, trong một tập hợp ID và xuất hiện ở trang 0; khi kết hợp, phải định nghĩa quan hệ invalidation và đo tổng chi phí.

### 8.1. Sáu phép thử trước khi quyết định

**1 — Ranh giới tái sử dụng.** Ai được đọc cùng một value? Có khác tenant, quyền, locale, currency, nhóm giá hay thời điểm không? Một cache key thiếu chiều dữ liệu có thể làm lộ thông tin.

**2 — Mẫu truy cập.** Trong cửa sổ tương đương TTL, có bao nhiêu request trên mỗi key? Top 1%, 5%, 10% key đóng góp bao nhiêu traffic? Cần đo theo key logic, không chỉ theo URL.

**3 — Tính mới và quan hệ phụ thuộc.** Khi DB thay đổi, object, query, trang, nhóm hoặc response nào bị ảnh hưởng? Có sự kiện thay đổi đáng tin hay chỉ dựa TTL?

**4 — Dung lượng.** Ước lượng số entry đồng thời × kích thước value, cộng key, metadata, serialization, overhead, replication và dự phòng. Đừng chỉ tính payload JSON.

**5 — Tải khi miss.** Một miss cần mấy câu SQL hoặc gọi downstream? Nhiều request cùng miss một key có gây *stampede* không? Cân nhắc single-flight/per-key locking, jitter TTL hoặc refresh có kiểm soát nếu cần.

**6 — Tiêu chí đo lại.** Độ trễ p50/p95/p99, hit/miss, số lần đọc DB, CPU, bộ nhớ cache, eviction, stale, lỗi khi cache hỏng có tốt lên không? Việc cache “có hit” chưa đủ để coi là thành công.

## 9. Ví dụ triển khai lớp đối tượng bằng Spring Cache

Ví dụ Spring Boot dùng Spring Cache với một phương thức đọc DTO:

~~~java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV3",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPublicView getPublicProduct(long tenantId, long productId) {
        return repository.findPublicView(tenantId, productId)
            .orElse(null);
    }
}
~~~

Đây là **minh họa phạm vi cache**, chưa phải cấu hình triển khai đầy đủ. Nó giả định `ProductPublicView` không chứa dữ liệu khác theo user và truy vấn luôn giới hạn theo tenant. Không cache `null` ở ví dụ này vì `unless` loại kết quả null; chính sách negative caching, nếu dùng, cần TTL ngắn và đánh giá khả năng dữ liệu mới xuất hiện.

- `cacheNames` phân biệt biểu diễn dữ liệu; suffix version hỗ trợ thay đổi schema/cache format.
- `key` chứa tenant và ID vì cả hai quyết định giá trị được phép chia sẻ.
- Provider phía dưới có thể là **Caffeine** (mỗi instance lưu cục bộ) hoặc **Redis** (dùng chung giữa các instance); cơ chế chia sẻ và invalidation khác nhau.
- Spring Cache áp dụng qua AOP proxy theo cấu hình thông thường: lời gọi nội bộ trong cùng instance có thể không đi qua proxy và không dùng annotation như dự kiến. Cần kiểm chứng hành vi ứng dụng thật.

**Lưu ý về ghi:** Ví dụ không có phương thức cập nhật; trong hệ thống thật, phải xác định đường invalidation sau commit, đồng thời xét các collection, query và page có liên quan. Chỉ thêm `@CacheEvict` cho product ID mà không xử lý danh mục có thể khiến trang danh sách giữ dữ liệu sai.

## 10. Bảng lựa chọn cho một dịch vụ thương mại

Giả sử workload được đo trong 10 phút ở giờ cao điểm:

| Luồng | Tần suất đọc | Đặc tính truy cập | Đơn vị nên thử trước |
| --- | --- | --- | --- |
| Chi tiết sản phẩm | 180 req/s | 80% lượt đọc thuộc 5% ID phổ biến; metadata ít đổi | **Đối tượng** theo tenant + ID |
| Tìm kiếm tự do | 70 req/s | 92% tổ hợp từ khóa/filter không lặp trong TTL dự kiến | **Chưa cache kết quả truy vấn**; tối ưu search, xem truy vấn phổ biến |
| Trang đầu danh mục | 90 req/s | Trang 0 xuất hiện thường xuyên; trang 20 rất hiếm | **Trang 0** hoặc **tập hợp top ID** theo danh mục |
| Danh sách “nổi bật” | 50 req/s | Cùng nhóm 20 ID cho mọi khách công khai cùng locale | **Tập hợp** ID; có thể đi cùng object cache |
| Giá sau đăng nhập | 100 req/s | Giá theo hợp đồng khách hàng và cập nhật gần thời gian thực | Đánh giá tính đúng đắn và key quyền trước; có thể không cache |

Các số liệu là **giả định để phân tích**, không phải ngưỡng khuyến nghị chung. Trong bài toán thực, một phương án có hit rate thấp vẫn có thể đáng giá nếu tránh phép tính cực kỳ đắt, và phương án hit rate cao có thể không chấp nhận được nếu dữ liệu sai gây hậu quả lớn.

### 10.1. Ước lượng số lượng entry

Giả sử có 40.000 sản phẩm, mỗi `ProductPublicView` chiếm 3 KiB payload. Nếu giữ tất cả:

~~~text
40.000 × 3 KiB = 120.000 KiB ≈ 117,2 MiB payload
~~~

Thực tế phải cộng overhead key/value, thư viện, serializer, fragmentation, replication và dự phòng. Nếu chỉ 4.000 sản phẩm nóng đủ phục vụ phần lớn request, giới hạn working set có thể làm bộ nhớ giảm đáng kể.

Ngược lại, cache query có 10 từ khóa × 20 bộ lọc × 5 kiểu sort × 30 trang có thể tạo **30.000 khóa** ngay cả trước khi tính tenant, locale và quyền truy cập. Không có nghĩa tất cả khóa sẽ đồng thời tồn tại, nhưng cho thấy vì sao key cardinality cần được ước lượng.

### 10.2. Ước lượng tiết kiệm thời gian trung bình của một đoạn đọc

Với object cache:

- Chi phí truy cập nguồn `T_source = 75 ms`.
- Lookup cache `T_lookup = 3 ms`, tính cho cả hit và miss.
- Tỷ lệ hit dự kiến `h = 0,85`.

Nếu bỏ qua chi phí ghi, chi phí bổ sung và biến động tải:

~~~text
E[T_cached] ≈ T_lookup + (1 - h) × T_source
            ≈ 3 + 0,15 × 75 = 14,25 ms
~~~

Đó là **ước lượng trung bình của đoạn đọc**, không phải p95 toàn endpoint. Hit rate đo trong hệ thống thật và độ trễ miss lúc cao điểm mới quyết định lợi ích thực tế. Với cache query có hit thấp, lookup, network và bộ nhớ có thể khiến lợi ích nhỏ.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Cache toàn bộ kết quả rồi tiếp tục phân trang phía ứng dụng | Value quá lớn, miss đắt, trả dữ liệu thừa | Chọn page, nhóm giới hạn hoặc ID list phù hợp |
| Cache riêng từng object nhưng tin rằng danh sách luôn mới | Membership, thứ tự, count sai | Theo dõi quan hệ từ update đến query/page/collection |
| Dùng URL thô làm key query | Tham số hoán vị tạo key khác hoặc thiếu tenant/quyền | Chuẩn hóa tham số, version hóa biểu diễn |
| Cache trang 0 bằng key không có `sort` hoặc `size` | Trả sai thứ tự hoặc số phần tử | Đưa mọi chiều quyết định output vào key |
| Đưa giá cá nhân hóa vào cache công khai | Có thể lộ thông tin hoặc trả giá sai | Phân tách dữ liệu công khai, key theo phạm vi được phép |
| Cache toàn bộ entity ORM | Lazy-loading, serialize thất bại, value cồng kềnh | Cache DTO đọc bất biến, projection có chủ đích |
| Chỉ dựa eviction để đảm bảo độ mới | Entry cũ vẫn tồn tại trong bộ nhớ | TTL theo chính sách và invalidation/version |
| Invalidate trước khi DB commit | Request đồng thời nạp lại dữ liệu chưa cập nhật | Thiết kế thời điểm invalidation sau commit và xử lý race |
| Lưu list ID và lấy từng đối tượng qua DB | N+1, giảm lợi ích cache | Batch hydrate, đo cả đường miss |
| Chọn TTL giống nhau cho mọi đơn vị | Tăng miss hoặc cho phép stale quá mức | Phân loại theo tính mới, chi phí miss, tần suất cập nhật |

## 12. Bài tập tình huống và gợi ý giải

Một dịch vụ học trực tuyến có:

1. `GET /courses/{id}`: xem metadata khóa học, nhiều người cùng truy cập.
2. `GET /courses?keyword=...&level=...&page=...`: tìm kiếm với nhiều bộ lọc, ít tổ hợp lặp.
3. `GET /home`: hiển thị 10 khóa học do biên tập viên chọn mỗi tuần.
4. `GET /my-progress`: trạng thái học tập riêng của từng người, thay đổi sau mỗi bài hoàn thành.

**Yêu cầu:** Chọn đơn vị cache cho từng luồng. Hãy chỉ ra key, sự kiện invalidation và rủi ro tính đúng đắn cần xử lý.

**Gợi ý giải:**

| Luồng | Định hướng | Invalidation và ranh giới |
| --- | --- | --- |
| Chi tiết khóa học | Cache DTO đối tượng `course-public:{courseId}:{locale}` | Xóa/cập nhật khi nội dung công khai đổi; tách học phí/cấp quyền nếu cá nhân hóa |
| Tìm kiếm khóa học | Ưu tiên query/index; chỉ thử query/page phổ biến | Key đầy đủ filter/sort/page; thêm/xóa khóa học cũng làm query cũ sai |
| 10 khóa học trên trang chủ | Tập hợp có thứ tự `featured-courses:{locale}` và object cache | Invalidate khi biên tập viên đổi danh sách; đảm bảo ID còn tồn tại |
| Tiến độ riêng | Không dùng cache chia sẻ theo URL chung; nếu cache phải có user/tenant phù hợp | Sự kiện hoàn thành bài học phải làm mới tiến độ; tính đúng đắn quan trọng hơn hit |

**Câu hỏi nâng cao:** Khi khóa học được xóa, vì sao xóa mỗi `course:{id}` chưa đủ? Vì key của nhóm nổi bật và các trang/query có thể vẫn chứa ID đã xóa, hoặc count và thứ tự vẫn tính theo bản ghi cũ. Cần theo dõi và xử lý cả membership, trang, tổng số và biểu diễn response.

## 13. Checklist cho thiết kế thực tế

Có thể dùng mẫu sau trong review:

~~~text
Luồng đọc/endpoint:
Nguồn dữ liệu và điểm tốn kém đã đo:
Đơn vị định cache: object / query / page / collection / phối hợp
Value là DTO, ID list, snapshot hay full response?
Key gồm: tenant / quyền / ID / filter / sort / page / locale / version
Mức độ trùng key trong TTL:
Ước lượng số entry, byte/entry và working set:
Độ cũ tối đa được chấp nhận:
Mutation nào làm object / membership / sort / count / page sai?
Chiến lược invalidation và thời điểm sau commit:
Cache miss / lỗi cache / stampede xử lý thế nào?
Tầng lưu: in-process Caffeine / Redis / HTTP cache / khác:
KPI đo trước-sau: p95/p99, nguồn, hit, memory, stale, lỗi:
Khi nào tắt cache hoặc thu hẹp phạm vi?
~~~

**Nguyên tắc chốt:** Chọn đơn vị nhỏ nhất **có thể tái sử dụng đủ nhiều** mà vẫn giữ được đúng ngữ nghĩa và ranh giới cập nhật của dữ liệu. Object cache tối ưu tái sử dụng theo ID; query cache tối ưu truy vấn lặp; page cache tối ưu lát cắt được xem nhiều; collection cache tối ưu một nhóm nghiệp vụ có thể quản lý membership. Việc chọn đúng đơn vị phải được xác nhận bằng phép đo, không chỉ dựa vào sự thuận tiện của annotation hay công nghệ cache.
