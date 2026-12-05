# Theo dõi quan hệ giữa bản ghi nguồn và kết quả dẫn xuất

> **Chương:** Vô hiệu hóa  
> **Module:** DATA_CACHING

Một sản phẩm có thể xuất hiện trong cache chi tiết sản phẩm, danh sách theo danh mục, kết quả tìm kiếm, bảng xếp hạng và báo cáo tổng hợp. Khi giá sản phẩm thay đổi, xóa riêng key chi tiết chưa đủ: các **kết quả dẫn xuất** cũng có thể trở nên sai. Muốn vô hiệu hóa đúng và không xóa cả cache một cách lãng phí, hệ thống cần biết **bản ghi nguồn nào ảnh hưởng đến những kết quả cache nào**, kể cả trường hợp bản ghi trước đó *không xuất hiện* trong một kết quả nhưng sau cập nhật lại thỏa điều kiện lọc.

Bài học thuộc module **DATA_CACHING**, hướng đến thiết kế cache giảm độ trễ và tải database/API mà vẫn bảo đảm tính đúng đắn, độ mới và dung lượng. Trọng tâm là lập mô hình và theo dõi **quan hệ phụ thuộc giữa bản ghi nguồn với dữ liệu dẫn xuất**; sau đó áp dụng vào thiết kế cache key, TTL, invalidation, eviction, chống cache stampede, cache phân tán và các cách triển khai với Caffeine, Redis, Spring Cache.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đồ thị phụ thuộc **bản ghi nguồn → kết quả dẫn xuất → cache key** và xác định phạm vi thay đổi do một thao tác ghi.
2. Phân biệt phụ thuộc **theo ID hiện hữu**, **theo tập kết quả/truy vấn**, **theo nhóm** và **theo phép tổng hợp**.
3. Chọn chiến lược theo dõi quan hệ: mapping trực tiếp, chỉ mục ngược, tag/namespace, generation/version hoặc TTL có kiểm soát.
4. Xử lý các ca thêm, sửa, xóa, chuyển nhóm và đổi thuộc tính dùng để lọc/sắp xếp mà không bỏ sót key.
5. Thiết kế invalidation sau commit, chống race với loader và đồng bộ giữa các instance.
6. Đo độ trễ invalidation, số key ảnh hưởng, stale hit, tải nguồn và bộ nhớ của metadata quan hệ phụ thuộc.

## 2. Vì sao một lần ghi có thể làm sai nhiều cache key?

Giả sử database có bản ghi:

~~~json
{
  "id": 42,
  "tenantId": "acme",
  "categoryId": "keyboard",
  "price": 159000,
  "stock": 12,
  "active": true
}
~~~

Ứng dụng cache nhiều cách nhìn trên cùng tập sản phẩm:

~~~text
tenant:acme:product:42
tenant:acme:category:keyboard:page:1:sort:price
tenant:acme:search:active:true:price:max200000:page:1
tenant:acme:category:keyboard:count
tenant:acme:homepage:top-products
tenant:acme:inventory:total-by-category
~~~

Nếu cập nhật `price = 259000`, ít nhất có thể xảy ra:

- **Chi tiết sản phẩm** phải hiển thị giá mới.
- **Danh sách sort theo giá** có thể đổi vị trí của sản phẩm và làm các page thay đổi.
- **Kết quả lọc `price <= 200000`** có thể không còn chứa sản phẩm.
- **Bảng xếp hạng/top sản phẩm** có thể thay đổi thứ tự nếu điểm xếp hạng liên quan tới giá.
- **Đếm sản phẩm theo danh mục** có thể **không đổi** nếu chỉ đổi giá; không nhất thiết phải invalidate.
- **Tổng tồn kho** có thể **không đổi** nếu chỉ đổi giá và công thức tổng không dựa vào giá.

Vì vậy, không thể dùng quy tắc “sản phẩm đổi ⇒ xóa tất cả cache” như giải pháp mặc định. Cần xác định **trường nào đổi** và **mỗi kết quả dựa vào những trường nào** để cân bằng độ chính xác với chi phí nạp lại.

## 3. Phân biệt dữ liệu nguồn và kết quả dẫn xuất

**Dữ liệu nguồn** là trạng thái có thẩm quyền tại database, một API hoặc hệ thống quản lý dữ liệu. **Kết quả dẫn xuất** là giá trị được tạo từ một hay nhiều nguồn, chẳng hạn DTO được join, kết quả lọc/sắp xếp, số đếm, tổng doanh thu hoặc báo cáo.

| Đối tượng | Ví dụ | Loại phụ thuộc |
| --- | --- | --- |
| Bản ghi nguồn | `products(id=42)` | Dữ liệu gốc được cập nhật trong transaction. |
| DTO chi tiết | `ProductDetails(42)` | Phụ thuộc trực tiếp sản phẩm 42, có thể thêm bảng giá/khuyến mãi. |
| Danh sách danh mục | `keyboard?page=1&sort=price` | Phụ thuộc **tập bản ghi** thỏa danh mục, điều kiện và thứ tự. |
| Kết quả tìm kiếm | `active=true, price<=200000` | Phụ thuộc **predicate**, có thể đổi thành viên khi dữ liệu đổi. |
| Số đếm | `count(keyboard)` | Phụ thuộc trạng thái tập bản ghi, đặc biệt thêm/xóa/chuyển nhóm. |
| Báo cáo doanh thu | `revenue(tenant=acme, day=...)` | Phụ thuộc nhiều đơn hàng/giao dịch và quy tắc tổng hợp. |

Đồ thị logic:

~~~mermaid
flowchart LR
    P[products:42] --> D[ProductDetails:42]
    P --> L[Category keyboard - sorted pages]
    P --> S[Search active and price range]
    P --> H[Homepage ranking]
    P --> C[Category count]
    O[orders for tenant acme] --> R[Revenue report]
    P -. Nếu phép tính dùng thông tin sản phẩm .-> R
    D --> K1[Cache detail key]
    L --> K2[Cache list keys]
    S --> K3[Cache search keys]
    H --> K4[Cache homepage key]
    C --> K5[Cache count key]
    R --> K6[Cache report key]
~~~

Mũi tên biểu diễn **khả năng phụ thuộc**; không có nghĩa mọi thao tác cập nhật sản phẩm đều bắt buộc vô hiệu hóa mọi node. Một cơ chế tốt xét **loại thay đổi** hoặc **trường dữ liệu thay đổi**, nhưng không được tối ưu đến mức bỏ sót quan hệ.

## 4. Phụ thuộc trực tiếp và phụ thuộc theo truy vấn: khác biệt cốt lõi

### 4.1. Phụ thuộc theo ID đã xuất hiện

Cache `product:42` chứa dữ liệu từ `products.id = 42`. Nếu bản ghi đổi hoặc bị xóa, dễ xác định key chi tiết bị ảnh hưởng.

Một kết quả danh sách cũng có thể ghi lại các ID mà nó đang chứa:

~~~text
category:keyboard:page:1 -> [product:10, product:42, product:67]
~~~

Khi sản phẩm 42 đổi giá, danh sách đang chứa nó có khả năng cần cập nhật hoặc vô hiệu hóa. Nhưng chỉ lưu quan hệ “list chứa các ID nào” **chưa đủ** để bao phủ kết quả truy vấn.

### 4.2. Phụ thuộc theo predicate, kể cả bản ghi trước đó vắng mặt

Giả sử cache kết quả:

~~~sql
SELECT id, price
FROM products
WHERE tenant_id = 'acme'
  AND active = TRUE
  AND price <= 200000
ORDER BY price ASC
LIMIT 20 OFFSET 0;
~~~

Sản phẩm 99 có giá `249000` nên **không nằm trong danh sách cache**. Khi giảm giá xuống `179000`, sản phẩm này bắt đầu **thỏa predicate** và có thể phải xuất hiện trên trang 1.

Nếu hệ thống chỉ invalidate danh sách chứa ID 99 trước đó, nó **không xóa được danh sách này** vì ID 99 chưa từng có mặt. Đây là lỗi *missing membership dependency*.

**Kết luận:** đối với truy vấn tập hợp, cần theo dõi quan hệ ở cấp **miền truy vấn/predicate/nhóm**, không chỉ ở cấp ID thành viên hiện tại. Điều này đặc biệt quan trọng khi **INSERT**, **DELETE**, thay đổi khóa ngoại, phân loại, trạng thái active hoặc điều kiện lọc.

### 4.3. Phụ thuộc vào thứ tự và phân trang

Nếu danh sách được sắp xếp theo giá, thay đổi giá có thể làm sản phẩm di chuyển từ trang 3 lên trang 1. Khi đó:

- Trang 1 có thể thêm sản phẩm.
- Trang 3 có thể thiếu sản phẩm.
- Trang 2 cũng có thể đổi do dịch chuyển vị trí theo `LIMIT/OFFSET`.

Không được mặc định chỉ invalidate trang từng chứa bản ghi. Với phân trang có thứ tự động, đôi khi cần invalidate **cả nhóm query/page** hoặc dùng một generation chung cho bộ kết quả.

## 5. Mô hình quan hệ: từ bản ghi nguồn đến các cache phụ thuộc

Có hai chiều liên hệ cơ bản:

~~~text
Chiều thuận (forward dependencies):
  cacheKey -> {source records / domain groups / predicates}

Chiều ngược (reverse dependencies):
  sourceRecordOrGroup -> {cacheKeys}
~~~

Ví dụ một index ngược:

~~~text
dep:record:tenant:acme:product:42
  -> {
       "tenant:acme:product:42",
       "tenant:acme:category:keyboard:page:1:sort:price",
       "tenant:acme:homepage:top-products"
     }
~~~

Một lần cập nhật sản phẩm có thể tìm các cache key trong tập trên để xóa. Tuy nhiên:

1. Index phải được cập nhật khi cache key được tạo, thay thế, hết hạn hoặc eviction.
2. Các key phụ thuộc query **không thể xác định đầy đủ chỉ từ ID đã xuất hiện**.
3. Một sản phẩm có thể nằm trong vô số kết quả tìm kiếm tùy filter và page.
4. Metadata index cũng tiêu tốn bộ nhớ và có thể hỏng đồng bộ.
5. Khi cache được xây dựng cùng lúc với một event thay đổi nguồn, cần chống race giữa **đăng ký dependency** và **công bố entry**.

Do đó, theo dõi chính xác từng ID rất hợp với tập phụ thuộc **nhỏ, ổn định, xác định được**, còn query động thường cần một chiến lược theo **nhóm/tag/generation**.

## 6. Bốn chiến lược theo dõi phụ thuộc

| Chiến lược | Biểu diễn quan hệ | Ưu điểm | Nhược điểm / điều kiện |
| --- | --- | --- | --- |
| **Key trực tiếp** | Bản ghi ID → key cố định | Đơn giản, xóa nhanh, ít metadata. | Không đủ cho danh sách, search và aggregate. |
| **Reverse index** | Source ID/group → tập cache key hiện có | Invalidate chính xác nhiều kết quả đã biết. | Tốn metadata; khó xử lý thành viên mới của query; cần cleanup/race control. |
| **Tag hoặc nhóm phụ thuộc** | Thay đổi nguồn → nhóm cache cần làm mới | Hợp với category, tenant, báo cáo theo ngày; không phải lưu mọi cạnh ID–key. | Có thể xóa rộng, tạo nhiều miss sau cập nhật. |
| **Generation/version trong key** | Cache key chứa phiên bản nhóm nguồn | Thay generation để key cũ không còn được đọc. | Key cũ còn chiếm bộ nhớ tới TTL/eviction; cần nguồn version chung, xử lý race và tính thứ tự. |

### Cây quyết định đơn giản

~~~mermaid
flowchart TD
    A[Nhận biết một loại thay đổi nguồn] --> B{Chỉ ảnh hưởng key trực tiếp xác định được?}
    B -->|Có| C[Invalidate hoặc update key trực tiếp]
    B -->|Không| D{Có tập key dẫn xuất nhỏ và quản lý được?}
    D -->|Có| E[Reverse index / registry các key phụ thuộc]
    D -->|Không| F{Có thể gom vào tag / group hợp lý?}
    F -->|Có| G[Invalidate nhóm hoặc tăng generation]
    F -->|Không| H[TTL hữu hạn + refresh + xem lại cấu trúc dữ liệu]
    C --> I[Kiểm thử consistency và độ mới]
    E --> I
    G --> I
    H --> I
~~~

Chiến lược có thể **kết hợp**, chẳng hạn xóa key chi tiết trực tiếp và tăng generation cho danh sách theo danh mục. Không phải nơi nào cũng cần một đồ thị dependency đầy đủ được lưu liên tục.

## 7. Xác định thay đổi qua dữ liệu trước và sau khi ghi

Một sự kiện thay đổi có ý nghĩa hơn việc chỉ phát “product 42 đã cập nhật”. Để xác định các nhóm bị ảnh hưởng, nên biết **phần dữ liệu trước và sau** hoặc ít nhất các trường thuộc dependency:

~~~json
{
  "eventId": "evt-0123",
  "type": "ProductUpdated",
  "tenantId": "acme",
  "productId": 42,
  "old": {
    "categoryId": "keyboard",
    "price": 159000,
    "active": true
  },
  "new": {
    "categoryId": "accessory",
    "price": 149000,
    "active": true
  },
  "version": 9
}
~~~

Ví dụ sản phẩm **chuyển từ keyboard sang accessory**:

- Key chi tiết sản phẩm 42 thay đổi.
- Nhóm danh sách `keyboard` cần bỏ sản phẩm; nhóm `accessory` có thể phải thêm sản phẩm.
- Count theo hai danh mục có thể thay đổi.
- Các query lọc theo giá/active có thể thay đổi membership, thứ tự hoặc cả hai.
- Dashboard tổng hợp theo category có thể thay đổi.

Nếu chỉ nhìn `new.categoryId = accessory` mà không biết giá trị cũ, hệ thống có thể **bỏ quên cache keyboard**. Nếu chỉ nhìn các cache key đang chứa sản phẩm 42, nó có thể **bỏ quên một query accessory hiện chưa có sản phẩm đó**.

### Các thao tác cơ bản và phạm vi liên quan

| Thay đổi | Quan hệ phải xét |
| --- | --- |
| **INSERT** | Những query **có thể bắt đầu chứa** bản ghi mới; index nhóm/count/tổng hợp. |
| **UPDATE thuộc tính hiển thị** | Key trực tiếp và các kết quả đang dùng trường đó. |
| **UPDATE thuộc tính lọc/sort** | Cả tập kết quả cũ, tập kết quả mới và các trang bị dịch chuyển. |
| **UPDATE khóa ngoại/category** | **Nhóm cũ lẫn nhóm mới**. |
| **DELETE** | Key chi tiết, các query đang chứa bản ghi, count/tổng hợp liên quan. |
| **Thay đổi nhiều bản ghi trong một transaction** | Hợp nhất tập dependency, tránh phát nhiều đợt invalidate không cần thiết. |

Thông tin old/new phải được lấy theo transaction/source đáng tin cậy, không tự đoán old state từ cache vì cache có thể đã cũ.

## 8. Thiết kế cache key để tìm quan hệ dễ hơn

Cache key vừa là định danh dữ liệu, vừa giúp nhóm những kết quả phụ thuộc:

~~~text
product:v2:tenant:acme:id:42
category-page:v3:tenant:acme:category:keyboard:sort:price:page:1
search:v4:tenant:acme:filter:8ce0...:sort:price:page:1
summary:v1:tenant:acme:day:2026-12-05
~~~

Quy tắc thực hành:

1. Luôn tách **tenant** và mọi ngữ cảnh có ảnh hưởng tới kết quả/quyền.
2. Chuẩn hóa filter/sort/page để các yêu cầu tương đương tạo cùng một key; không phụ thuộc thứ tự tham số tùy ý.
3. Có version/schema khi cấu trúc payload hoặc cách tính kết quả thay đổi.
4. Tách prefix theo loại dữ liệu để dễ đo và lên chính sách TTL/dung lượng riêng.
5. **Không dựa duy nhất vào việc quét key bằng pattern** để xác định phụ thuộc khi ghi: scan diện rộng tốn I/O, có thể không bao phủ đầy đủ và tạo rủi ro vận hành.

Với search filter có nhiều điều kiện động, key đã băm filter giúp độ dài gọn, nhưng bản thân hash **không cho biết query phụ thuộc bản ghi nào**. Cần thêm metadata/tag/group hoặc chấp nhận TTL giới hạn thay vì cố suy quan hệ từ tên key.

## 9. Reverse index: theo dõi một bản ghi đang nuôi những cache key nào

Giả sử ứng dụng cache vài loại kết quả đã biết và muốn xóa đúng các key liên quan sản phẩm 42. Có thể lưu một tập phụ thuộc trong Redis:

~~~text
Data cache:
  cache:product:tenant:acme:id:42
  cache:homepage:tenant:acme

Reverse dependency set:
  dep:product:tenant:acme:id:42
      -> cache:product:tenant:acme:id:42
      -> cache:homepage:tenant:acme
~~~

Minh họa các lệnh Redis:

~~~redis
SET cache:product:tenant:acme:id:42 '{"id":42,"price":159000}' EX 300
SET cache:homepage:tenant:acme '{"topIds":[42,7,13]}' EX 180

SADD dep:product:tenant:acme:id:42 cache:product:tenant:acme:id:42
SADD dep:product:tenant:acme:id:42 cache:homepage:tenant:acme
EXPIRE dep:product:tenant:acme:id:42 600

# Khi product 42 thay đổi, tìm các key đã đăng ký.
SMEMBERS dep:product:tenant:acme:id:42

# Ứng dụng xóa các key trả về (minh họa cụ thể).
DEL cache:product:tenant:acme:id:42 cache:homepage:tenant:acme
~~~

**Đây là ví dụ khái niệm, chưa phải giao thức production hoàn chỉnh.** Các câu `SET` và `SADD` không tự tạo một transaction nhất quán với database, và TTL 600 giây cho reverse set chỉ là giá trị minh họa.

### Những điểm cần giải quyết khi đưa reverse index vào thực tế

- **Đăng ký trước hay sau ghi entry?** Nếu cache value đã công bố nhưng dependency chưa được ghi, một event đến ngay lúc đó có thể bỏ sót entry.
- **Làm sạch cạnh cũ:** entry hết TTL/eviction nhưng vẫn còn trong reverse set sẽ tạo **stale dependency**. Nếu không dọn, index tăng vô hạn.
- **TTL index:** reverse set không nên hết hạn **trước** mọi entry mà nó bảo vệ; nhưng một value được refresh thêm TTL có thể sống lâu hơn index ban đầu. Cần tái đăng ký/renew index đúng cách.
- **Cạnh giữa nhiều bản ghi:** một trang top-products có thể phụ thuộc hàng trăm bản ghi; lưu mọi cạnh làm metadata lớn.
- **Thêm thành viên mới:** chỉ mục ngược theo ID **không thấy** một bản ghi vừa bắt đầu thỏa filter khi trước đó vắng mặt.
- **Race khi tải và invalidate:** một loader cũ có thể đăng ký dependency hoặc ghi cache **sau** khi sự kiện xóa đã chạy.
- **Quyền, tenant và dữ liệu nhạy cảm:** tránh ghi raw filter chứa bí mật vào index; quản lý prefix theo tenant.

Khi cần tạo entry và đăng ký index nguyên tử **trong Redis**, có thể dùng script Lua/transaction Redis phù hợp; nhưng tính nguyên tử này **không mở rộng tới database bên ngoài**. Để bảo vệ race với cập nhật nguồn, còn cần version/generation hoặc một giao thức nhất quán bổ sung.

## 10. Phụ thuộc theo tag hoặc nhóm: giải quyết query membership

Một cách đơn giản hơn lưu mọi cạnh ID–query là định nghĩa các **nhóm phụ thuộc**:

~~~text
tag:tenant:acme:product:42
tag:tenant:acme:category:keyboard
tag:tenant:acme:category:accessory
tag:tenant:acme:products-active
tag:tenant:acme:catalog-search
tag:tenant:acme:inventory-summary
~~~

Quy tắc lựa chọn tag theo loại event:

| Event | Nhóm cần xem xét |
| --- | --- |
| Sản phẩm 42 đổi mô tả | `product:42` và nhóm nào hiển thị mô tả. |
| Sản phẩm 42 đổi giá | `product:42`, category pages sort theo giá, search có lọc/sort giá. |
| Sản phẩm đổi keyboard → accessory | Nhóm **keyboard và accessory**, count và search liên quan. |
| Tạo sản phẩm mới active | Danh sách/category/search/count có thể nhận bản ghi mới. |
| Xóa sản phẩm | Key chi tiết, danh sách đang có sản phẩm, kết quả tổng hợp. |

Tag có thể được cài thành **danh sách key cần xóa**, **generation token**, hoặc cấu trúc index theo nhóm. Không phải thư viện cache nào cũng hỗ trợ tag trực tiếp. Khi thiếu API tag, ứng dụng tự thiết kế cách ánh xạ hoặc sử dụng key phiên bản.

**Đánh đổi:** một event có thể invalidate **nhiều kết quả không thật sự thay đổi**, làm tăng miss; nhưng điều này thường an toàn hơn **bỏ sót** cache sai trong nghiệp vụ yêu cầu độ mới. Chọn mức độ nhóm dựa trên lượng key, chi phí nạp và tần suất ghi.

## 11. Generation/version trong key: thay đổi namespace thay vì liệt kê key

Đối với hàng nghìn page/filter trong cùng danh mục, liệt kê từng key để `DEL` có thể rất tốn công. Một giải pháp là lưu **generation của nhóm dữ liệu** và đưa generation vào cache key.

~~~text
Generation hiện tại cho keyboard: 7

category-page:tenant:acme:keyboard:g7:sort:price:page:1
category-page:tenant:acme:keyboard:g7:sort:price:page:2

Database commit sản phẩm ảnh hưởng keyboard.
Ứng dụng tăng generation của nhóm keyboard lên 8.

Request mới tra:
category-page:tenant:acme:keyboard:g8:sort:price:page:1

Key g7 không còn được request mới sử dụng dù vẫn tồn tại trong Redis.
~~~

Ví dụ Redis:

~~~redis
# Khởi tạo generation tại thời điểm provision (giả định đã có).
SET gen:tenant:acme:category:keyboard 7

# Trước khi tạo cache key, ứng dụng đọc generation hiện hành.
GET gen:tenant:acme:category:keyboard

# Sau khi transaction nguồn commit thành công và cần invalidation.
INCR gen:tenant:acme:category:keyboard
~~~

Điều kiện đúng là mọi request đọc cùng nhóm phải lấy **generation đủ mới**, không tiếp tục dùng generation cục bộ cũ mà không có chính sách đồng bộ. Nếu cả Redis và Caffeine được dùng, việc cache generation trong từng JVM có thể làm kéo dài thời gian thấy key phiên bản cũ.

### Cơ chế này giải quyết điều gì?

- Không cần liệt kê/xóa tất cả các key query cũ ngay tại đường ghi.
- Bản ghi mới **chưa từng nằm trong kết quả** vẫn làm nhóm query được tải lại, giải quyết thiếu sót của index theo ID hiện hữu.
- Có thể gộp nhiều query trong một tag hợp lý; thay nhóm tag ảnh hưởng toàn bộ key của nhóm.

### Chi phí và giới hạn

- **Key cũ chưa tự mất:** các phiên bản `g7` chiếm bộ nhớ cho đến TTL/eviction/cleanup. TTL hữu hạn rất quan trọng.
- **Cold miss theo thế hệ:** khi tăng generation, các key `g8` chưa có; có thể phát sinh stampede nếu không dùng single-flight/refresh.
- **Độ rộng tag:** tăng generation của toàn bộ catalog cho một thay đổi nhỏ có thể làm rất nhiều kết quả miss.
- **Event trễ:** nếu lần tăng generation chỉ xảy ra sau khi event được xử lý, cache có thể còn trả thế hệ cũ trong **khoảng từ commit đến khi xử lý event**.
- **Đọc dữ liệu nguồn quá cũ:** một loader đọc replica chưa cập nhật dù dùng generation mới vẫn có thể lưu nội dung cũ. Generation không sửa lỗi nhất quán nguồn.
- **Nhiều tag:** nếu query phụ thuộc nhiều nhóm, key phải chứa token tương ứng hoặc một generation tổng hợp đủ bao phủ; không được chỉ đổi một token mà quên nhóm còn lại.

### Race khi nạp dưới generation

Luồng an toàn hơn:

1. Đọc generation `g` **trước** khi dựng/tải kết quả.
2. Tạo cache key mang `g`; đọc hoặc tải dữ liệu.
3. Trước khi công bố kết quả, kiểm tra generation có còn là `g` hay không, nếu policy cần ngăn stale fill.
4. Nếu generation đổi, không lưu kết quả dưới key thế hệ mới một cách mù quáng; có thể bỏ kết quả, tải lại hoặc để key `g` cũ hết hạn.

**Lưu ý:** kiểm tra rồi ghi bằng hai lệnh tách rời vẫn có **race giữa lần kiểm tra và lần ghi**. Nếu cần bảo đảm mạnh, dùng thao tác kiểm tra–ghi nguyên tử ở cùng cache store, token fencing hoặc thiết kế giao thức theo version. Nếu luôn ghi vào **key chứa generation đã đọc trước khi tải**, một thay đổi generation sau đó khiến key cũ bị bỏ qua bởi những request tra thế hệ mới, dù entry cũ vẫn có thể được tạo.

## 12. Thu thập dependency khi xây dựng kết quả

Một số hệ thống có thể ghi quan hệ phụ thuộc **động** ngay khi thực hiện loader. Ví dụ loader của trang chủ đọc danh sách ID nổi bật từ database và dùng thông tin từng sản phẩm:

~~~text
Loader homepage:
  1. Đọc ranking hiện hành.
  2. Đọc products {42, 7, 13}.
  3. Xây payload homepage.
  4. Ghi metadata phụ thuộc:
       source:product:42 -> homepageKey
       source:product:7  -> homepageKey
       source:product:13 -> homepageKey
       group:ranking:tenant:acme -> homepageKey
  5. Công bố/cache kết quả theo giao thức nhất quán.
~~~

**Tại sao phải ghi cả group:ranking?** Vì khi một sản phẩm 99 đột nhiên lọt top, trang chủ cũ **không hề đọc sản phẩm 99**. Chỉ index theo ID đã đọc không thể biết rằng ranking hiện tại phải thay đổi. Phụ thuộc của một kết quả query không chỉ là những row đã trả về mà còn là **predicate, thứ tự, giới hạn và tập nguồn có thể tác động đến lựa chọn**.

### Tính nguyên tử khi công bố kết quả

Giả sử một event invalidate xảy ra giữa việc dựng dữ liệu và ghi dependency. Nếu dependency chưa được đăng ký, event có thể xóa **không đúng/không đủ key**, rồi loader vẫn ghi bản cũ vào cache.

Các hướng phòng vệ:

- Chụp **version/generation** trước khi tải và kiểm tra điều kiện khi công bố.
- Ghi payload + metadata quan hệ bằng thao tác nguyên tử **trong cùng cache store** khi khả thi.
- Nếu không thể giao dịch nguyên tử qua các store, dùng invalidation sau commit, fencing token, retry và TTL giới hạn.
- Có cơ chế cleanup metadata khi entry hết TTL/eviction; tránh giữ reverse edges vĩnh viễn.

Không nên khóa database và Redis trong một transaction phân tán chỉ để làm bài toán đơn giản, trừ khi đã đánh giá chi phí và yêu cầu consistency. Việc dùng version và TTL thường dễ vận hành hơn, nhưng **mức đảm bảo phải được ghi rõ**.

## 13. Từ thay đổi nguồn tới invalidation: mốc commit và độ tin cậy

Một lần ghi không nên phát invalidation như thể dữ liệu đã thay đổi **trước khi database commit thành công**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Write service
    participant DB as Database
    participant E as Event / Outbox
    participant K as Cache / Generation
    U->>S: Update product 42
    S->>DB: Bắt đầu transaction, ghi thay đổi
    S->>DB: Commit
    DB-->>S: Commit thành công
    S->>E: ProductChanged old/new, version
    E->>K: Invalidate keys hoặc tăng group generation
    K-->>E: Xử lý xong
~~~

Sơ đồ thể hiện **thứ tự logic**. Nếu thao tác publish event chỉ thực hiện sau commit bằng một lệnh thông thường, tiến trình có thể sập **ngay sau commit nhưng trước lúc gửi sự kiện**. Khi yêu cầu đảm bảo sự kiện cuối cùng được xử lý, dùng:

1. **Transactional outbox:** ghi row sự kiện **trong cùng transaction database** với dữ liệu nguồn, sau đó worker vận chuyển event có retry.
2. **Change Data Capture (CDC):** đọc thay đổi đã commit từ log cơ sở dữ liệu, biến thành sự kiện phục vụ invalidation.
3. **Listener AFTER_COMMIT:** phù hợp khi cần gọi invalidation sau commit trong một tiến trình, nhưng **một mình không bảo đảm giao hàng bền vững qua crash**.

Các event thường cần `eventId`, tenant, loại thay đổi, old/new keys/tags và version hoặc thời điểm commit phù hợp. Consumer phải xử lý event **lặp lại** an toàn; khi event đến không đúng thứ tự, phải có logic version để tránh ghi đè dữ liệu mới.

### Lỗi nguồn và lỗi cache khác nhau

Nếu database đã commit nhưng Redis timeout, **dữ liệu nguồn đã thay đổi**. Không được ngụy trang thành “database rollback”. Cần log/metric riêng, retry, dead-letter/alert nếu quá hạn và TTL dự phòng khi có thể chấp nhận độ cũ hữu hạn. Với dữ liệu cần tính đúng đắn mạnh tại bước giao dịch, phải dùng nguồn có thẩm quyền thay vì coi invalidation bất đồng bộ là cam kết tức thời.

## 14. Spring Cache: xóa key trực tiếp khác xóa kết quả query

Spring Cache cung cấp `@Cacheable` và `@CacheEvict` để xử lý key cụ thể theo biểu thức. Ví dụ:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto detail(String tenantId, Long productId) {
        return repository.findDetail(tenantId, productId);
    }

    @Cacheable(cacheNames = "categoryPages",
               key = "#p0 + ':' + #p1 + ':' + #p2 + ':' + #p3")
    public List<ProductDto> categoryPage(
            String tenantId, String category,
            int page, long generation) {
        return repository.findCategoryPage(tenantId, category, page);
    }
}
~~~

Trong `categoryPage`, tham số `generation` phải được lấy từ một nguồn version được chia sẻ/đồng bộ phù hợp **trước khi gọi phương thức qua Spring proxy**. Nó tham gia cache key, không nhất thiết tham gia phép SELECT. Một lần thay đổi category generation khiến lời gọi mới dùng key khác. Nếu mã **gọi lại chính phương thức trong cùng bean**, proxy cache mặc định có thể không áp dụng, vì vậy cần kiểm thử đường gọi thực tế.

Ví dụ invalidation key chi tiết bằng CacheManager:

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void invalidateDetail(String tenantId, Long id) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing productDetails cache");
        }
        cache.evict(tenantId + ":" + id);
    }
}
~~~

`@CacheEvict(cacheNames = "productDetails", key = "...")` cũng có thể xóa key trực tiếp. Tuy nhiên, một annotation cho `productDetails` **không tự suy được** danh sách `categoryPages`, search, count hay report đã dùng product 42. Đó là **quan hệ nghiệp vụ**, cần event handler, reverse index, tag hoặc generation như các mục trên.

### Spring event sau commit (ví dụ rút gọn)

~~~java
public record ProductChanged(
    String tenantId, Long productId,
    String oldCategory, String newCategory) {}

@Component
public class ProductCacheEvents {
    private final ProductCacheInvalidator invalidator;
    private final GroupGenerationService generationService;

    public ProductCacheEvents(
            ProductCacheInvalidator invalidator,
            GroupGenerationService generationService) {
        this.invalidator = invalidator;
        this.generationService = generationService;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        invalidator.invalidateDetail(event.tenantId(), event.productId());
        generationService.bumpCategory(
            event.tenantId(), event.oldCategory());
        if (!event.oldCategory().equals(event.newCategory())) {
            generationService.bumpCategory(
                event.tenantId(), event.newCategory());
        }
    }
}
~~~

`GroupGenerationService` là abstraction giả định do ứng dụng triển khai bằng Redis/nguồn generation thích hợp. Ví dụ chỉ bao phủ **key chi tiết và category groups**, chưa bao phủ các search/report khác. Handler cần thêm quan hệ theo từng loại thay đổi. Listener `AFTER_COMMIT` giúp tránh xử lý cache khi transaction rollback nhưng **không bảo đảm sự kiện được giao sau crash**; nếu cần bền vững phải dùng outbox/CDC. Nếu category có thể null, phải xử lý null theo contract thay vì gọi `equals` không an toàn.

### Caffeine cục bộ so với Redis chia sẻ

Nếu Spring Cache dùng **CaffeineCacheManager**, một lần `evict` chỉ xóa trong **một JVM**. Những instance khác vẫn có bản cũ cho đến khi nhận sự kiện invalidation hoặc hết TTL. Với **RedisCacheManager**, nhiều instance có thể dùng chung key Redis; nhưng nếu còn cache cục bộ L1 thì chỉ xóa Redis **không tự xóa L1**. Phải kiểm soát phạm vi ở mọi tầng.

## 15. Caffeine và Redis trong hệ thống phân tán

Một kiến trúc thường gặp:

~~~text
Request
   |
   v
Local Caffeine L1 (theo instance)
   |
   v
Shared Redis L2
   |
   v
Database / Upstream
~~~

Xét một lần update sản phẩm:

1. Database commit bản mới.
2. Sự kiện invalidation được phát/ghi bền vững.
3. Redis xóa hoặc đổi generation của nhóm liên quan.
4. Mỗi instance Caffeine nhận thông báo để xóa các entry L1 liên quan hoặc hết TTL theo chính sách.
5. Request đọc mới tải bản cập nhật từ nguồn nếu chưa có cache phù hợp.

Nếu một instance bỏ lỡ event, L1 vẫn có thể trả bản cũ dù Redis đã đúng. Phương án giảm rủi ro gồm **TTL L1 ngắn**, version/generation chung, event consumer có replay/reconciliation hoặc chấp nhận độ cũ được định nghĩa. Đừng quảng bá “invalidate Redis là đủ cho mọi tầng” khi hệ thống còn local cache.

### Không dùng cache hit làm bằng chứng consistency

Một cache hit chỉ có nghĩa key còn trong cache và được provider xem là hợp lệ theo các quy tắc nội bộ. Nó không chứng minh version bằng database. Với dữ liệu quan trọng như tồn kho giao dịch, hạn mức hoặc quyền, phải xác minh tại nguồn có thẩm quyền/cơ chế nhất quán phù hợp ở bước quyết định.

## 16. Race đọc–ghi: stale repopulation

Ngay cả khi event invalidation được xử lý đúng **sau commit**, một loader đã bắt đầu trước đó có thể ghi lại kết quả cũ:

~~~text
T1  Reader A miss cache, bắt đầu SELECT và lấy snapshot version 8.
T2  Writer B commit product version 9.
T3  B invalidate detail và các group liên quan.
T4  Reader A kết thúc tải và ghi version 8 vào cache.
T5  Reader C có thể hit version 8.
~~~

**Đây là lỗi stale repopulation.** Xóa key ở T3 không ngăn một thao tác `SET` muộn ở T4.

Các biện pháp theo mức bảo đảm:

- **Generation trong key:** loader ghi vào key gắn thế hệ nó đọc **trước khi tải**; request sau invalidation dùng generation mới và bỏ qua key cũ.
- **Compare-and-set theo version/fencing token:** chỉ công bố kết quả khi version/generation còn phù hợp, dùng thao tác kiểm tra–ghi nguyên tử trong cache store khi cần.
- **Tuần tự hóa load và update theo cùng phạm vi:** có thể cần một giao thức phức tạp; khóa cục bộ không bảo vệ node khác.
- **TTL hữu hạn + invalidation:** giảm thời gian tồn tại bản cũ, nhưng chỉ có thể cam kết giới hạn độ cũ nếu nguồn và thời hạn được kiểm soát tương ứng.

Đặc biệt với **generation**, nếu loader đọc từ replica trễ sau khi generation đã tăng, kết quả vẫn có thể cũ dù key mang generation mới. Cần đánh giá consistency của database/replica và trình tự publish event.

## 17. Độ chính xác của dependency và chi phí vận hành

Theo dõi quan hệ có hai lỗi đối xứng:

| Loại lỗi | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Thiếu phụ thuộc (under-invalidation)** | Search không chứa product 99 nên không được invalidate khi product 99 vừa trở nên phù hợp. | Trả kết quả sai/cũ, vi phạm độ mới. |
| **Phụ thuộc quá rộng (over-invalidation)** | Mỗi thay đổi giá xóa toàn bộ cache catalog. | Tỷ lệ miss tăng, nạp nguồn nhiều, có thể stampede. |

Trong nhiều hệ thống, **under-invalidation gây rủi ro tính đúng đắn lớn hơn**, nhưng over-invalidation liên tục cũng có thể làm hệ thống mất lợi ích cache. Mục tiêu là phạm vi đủ bảo thủ để đúng, nhưng đủ hẹp để vẫn hiệu quả.

### Chi phí metadata

Giả sử có 100.000 query cache và mỗi query đăng ký trung bình 50 source ID:

~~~text
100.000 × 50 = 5.000.000 cạnh dependency logic
~~~

Đây là **5 triệu quan hệ**, chưa tính overhead lưu key, set, metadata, TTL hoặc duplication giữa các node. Nếu key sống 2 phút nhưng reverse index sống nhiều giờ, metadata có thể tồn đọng. Vì vậy:

- Đo số cạnh dependency trên mỗi key và mỗi source.
- Dọn metadata khi key hết hạn/eviction, hoặc dùng TTL được thiết kế không làm bỏ sót entry còn sống.
- Giới hạn số cạnh tối đa và dùng group/tag cho quan hệ fan-out lớn.
- Không ghi riêng từng cạnh ID–query nếu điều kiện membership động khiến nó vẫn **không đầy đủ**.

**Một dependency graph chính xác tuyệt đối có thể đắt hơn phần lợi ích cache đem lại.** Khi query tùy ý rất đa dạng, có thể chọn TTL ngắn, nhóm coarse generation hoặc tối ưu lại nguồn truy vấn thay vì cố lưu mọi cạnh.

## 18. Đo độ mới và hiệu quả của invalidation

Nên theo dõi các nhóm chỉ số sau:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `invalidation_events_total` theo loại change | Có bao nhiêu thay đổi nguồn cần xử lý? |
| `invalidation_keys_total` theo cache group | Mỗi event làm mất bao nhiêu cache key? |
| `dependency_edges` hoặc size index | Chi phí bộ nhớ của metadata phụ thuộc đang tăng ra sao? |
| `generation_bumps_total` | Có nhóm nào bị thay version quá thường xuyên? |
| **Commit-to-invalidation lag p50/p95/p99** | Mất bao lâu sau commit thì cache bắt đầu tránh bản cũ? |
| **Event retry / dead-letter / backlog** | Có event lỗi hoặc bị mắc kẹt không? |
| **Stale-hit/version mismatch** | Có trả bản cũ vượt giới hạn nghiệp vụ? |
| **Cache hit/miss, origin loads** | Invalidation có tạo quá nhiều miss và tải lại? |
| **Single-flight joins/load failures** | Có stampede khi một nhóm query cùng mất hiệu lực? |
| **Cache memory/eviction** | Generation làm phình các key thế hệ cũ không? |

Đừng chỉ đo **số lệnh DEL**: điều đó không biết có bao nhiêu stale hit, query nào bị bỏ sót hoặc liệu các instance L1 đã đồng bộ. Cũng đừng chỉ đo hit rate: hit rate cao vẫn có thể trả version cũ.

### Một phép thử so sánh hai chiến lược

Giả định một hệ thống có 20.000 key tìm kiếm; mỗi lần thay đổi sản phẩm:

- Chiến lược **xóa tất cả**: 20.000 key bị ảnh hưởng, tạo nhiều miss sau sự kiện.
- Chiến lược **generation theo category**: chỉ các category cũ/mới bị đổi thế hệ; số key miss ít hơn nếu query được nhóm đúng.

Đo ở cùng lưu lượng: số key bị ảnh hưởng, origin QPS, p95/p99 request latency, bộ nhớ của key cũ, thời gian xử lý event, độ mới và số stale hit. Nếu có search xuyên category, chiến lược nhóm category **không đủ** trừ khi search key cũng mang generation phù hợp hoặc được invalidate riêng.

## 19. Ma trận kiểm thử thay đổi nguồn

| Kịch bản | Quan hệ cần được phản ánh | Điều cần kiểm chứng |
| --- | --- | --- |
| Product 42 đổi mô tả | Key chi tiết và những nơi hiển thị mô tả | Không xóa count không liên quan nếu không cần. |
| Product 42 đổi giá | Detail, sort/filter theo giá, ranking tùy công thức | Kết quả query mới đúng cả **thành viên và thứ tự**. |
| Product 42 chuyển keyboard → accessory | Nhóm **cũ và mới** | Cả hai danh sách/count được làm mới. |
| Product 99 vừa thỏa điều kiện filter | Query trước đó **không có** ID 99 | Không bỏ sót invalidation dựa trên membership cũ. |
| INSERT sản phẩm mới | Query có thể chứa bản ghi mới, count | Không chỉ tìm index ngược theo ID mới. |
| DELETE sản phẩm | Detail, list, tổng hợp, negative cache | Không trả entry cũ quá giới hạn độ mới. |
| Loader đang chạy khi invalidation | Tác vụ đọc trước/sau commit | Không stale-repopulate trái policy; generation được kiểm tra. |
| Hai event đến sai thứ tự | Generation/version và event ID | Không dùng event cũ để ghi đè cache mới. |
| Một event xử lý lặp | Idempotency của invalidation | Không làm sai dữ liệu, không tăng version quá mức không cần thiết. |
| Cache bị eviction, reverse index chưa dọn | Quan hệ đã hết hạn | Index không tăng vô hạn; không bỏ sót entry khác. |
| Một instance L1 bỏ lỡ thông báo | Đồng bộ nhiều tầng | Có TTL/replay/reconciliation phù hợp. |
| Redis timeout sau commit | Đường retry/outbox và quan sát lỗi | Không báo sai rằng database chưa commit. |
| Tenant A và B trùng product ID | Namespace và chính sách phân tách | Không invalidate nhầm hoặc rò dữ liệu giữa tenant. |

Với test concurrency, dùng barrier/latch để tạo thứ tự **loader lấy bản cũ → writer commit → invalidation → loader ghi kết quả**, sau đó xác minh version được phục vụ. Test tuần tự đọc–ghi bình thường không phát hiện race này.

## 20. Bài tập áp dụng

### Bài A — Sản phẩm mới xuất hiện trong kết quả tìm kiếm

Cache query `price <= 200000` hiện chứa sản phẩm 10 và 20; không chứa sản phẩm 99 có giá 250000. Writer đổi giá 99 thành 180000. Nếu reverse index chỉ lưu các ID hiện diện trong query, chuyện gì xảy ra?

**Gợi ý:** index không liên kết product 99 với query nên bỏ sót invalidation. Cần dependency theo predicate/group/generation cho query có thể nhận thêm thành viên.

### Bài B — Chuyển danh mục

Product 42 chuyển `keyboard → accessory`. Vì sao chỉ invalidate tag `accessory` không đủ?

**Gợi ý:** nhóm keyboard cũng cần bỏ product 42 hoặc cập nhật count; phải xét cả old và new values.

### Bài C — Generation và TTL

Danh sách keyboard từ `g7` được cache TTL 10 phút. Sau commit, generation chuyển sang `g8`. Key `g7` có bị xóa khỏi Redis ngay không? Có thể trả lại `g7` không?

**Gợi ý:** key cũ vẫn có thể tồn tại tới TTL/eviction; request đúng quy ước phải tra `g8` nên không dùng `g7`. Nếu instance giữ generation cũ, nó vẫn có thể đọc g7 — cần đồng bộ generation.

### Bài D — Bảo đảm sau commit

Database commit thành công rồi service sập trước lúc publish `ProductChanged`. Có thể chỉ dựa vào `@TransactionalEventListener(AFTER_COMMIT)` để cam kết event chắc chắn đến Redis không?

**Gợi ý:** không. Listener sau commit không là kênh giao hàng bền vững qua crash. Cân nhắc transactional outbox hoặc CDC, cùng retry và xử lý event lặp.

### Bài E — Reverse index lớn

Một cache có 300.000 query key và mỗi query chứa 100 product ID. Ước lượng số cạnh quan hệ và nêu hai rủi ro.

**Gợi ý:** khoảng 30 triệu cạnh logic; tốn RAM, khó dọn khi key hết hạn, race registration và vẫn bỏ sót query membership mới. Cân nhắc group/generation hoặc TTL.

### Bài F — Event xử lý trễ

Writer commit version 10 rồi version 11. Event version 11 tới trước event version 10. Nếu consumer dùng event để **ghi value vào cache**, rủi ro nào xuất hiện? Nếu chỉ invalidate thì sao?

**Gợi ý:** update cache bằng payload cũ ở event 10 có thể ghi lùi từ version 11 về 10; cần fencing/version. Invalidation lặp/trễ thường không ghi dữ liệu cũ, nhưng có thể gây miss thừa hoặc race với loader; cần định nghĩa idempotency và version theo policy.

## 21. Checklist thiết kế

- [ ] Có bảng nguồn dữ liệu → trường thay đổi → loại kết quả dẫn xuất có thể bị ảnh hưởng.
- [ ] Xét **INSERT, UPDATE, DELETE** và old/new values, không chỉ key chứa bản ghi đã có.
- [ ] Phân biệt dependency **ID hiện hữu** với dependency theo **query predicate, thứ tự, phân trang, tổng hợp**.
- [ ] Chọn key trực tiếp, reverse index, tag hoặc generation theo fan-out và chi phí.
- [ ] Không dùng quét toàn bộ Redis keyspace làm đường xử lý thường xuyên của mọi ghi.
- [ ] Thiết kế đăng ký/cleanup dependency index và race khi công bố cache entry.
- [ ] Chỉ phát thay đổi đã commit; có retry/outbox/CDC nếu cần giao hàng bền vững.
- [ ] Có event ID, version và xử lý idempotent/đúng thứ tự khi cần.
- [ ] Có cơ chế tránh stale repopulation (generation/fencing/version hoặc consistency contract rõ).
- [ ] Cache key và dependency namespace cô lập tenant, quyền và tham số kết quả.
- [ ] Đồng bộ invalidation tới mọi tầng L1/L2 và mọi instance có liên quan.
- [ ] Có TTL/eviction hợp lý cho cả dữ liệu cache và metadata dependency.
- [ ] Single-flight/giới hạn đồng thời bảo vệ nguồn sau khi một nhóm key bị vô hiệu hóa.
- [ ] Đo commit-to-invalidation lag, stale hits, miss/load và chi phí bộ nhớ.
- [ ] Với dữ liệu giao dịch quan trọng, vẫn dùng nguồn có thẩm quyền ở bước quyết định.

## Tổng kết

**Theo dõi quan hệ giữa bản ghi nguồn và kết quả dẫn xuất** là nền tảng để vô hiệu hóa cache **đúng phạm vi**. Với key chi tiết, quan hệ theo ID thường đủ. Với danh sách, tìm kiếm, phân trang và tổng hợp, phải xét **điều kiện chọn thành viên, thứ tự và nhóm dữ liệu**, kể cả những bản ghi *chưa nằm trong kết quả cache* nhưng có thể xuất hiện sau cập nhật. Reverse index phù hợp với phụ thuộc rõ và hữu hạn; tag/group generation phù hợp với tập query lớn và động; TTL là giới hạn dự phòng chứ không thay thế invalidation khi cần độ mới. Mọi lựa chọn đều cần giải quyết **thời điểm commit, event trễ/lặp, stale repopulation, cache nhiều instance và chi phí metadata**. Hãy đánh giá bằng **độ mới thực tế, số stale hit, số key bị invalidate, tải nguồn, độ trễ và bộ nhớ**, không chỉ cache hit rate.
