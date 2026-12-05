# Quản lý khóa theo phiên bản lược đồ dữ liệu

> **Học phần:** DATA_CACHING · **Chương:** Khóa và giá trị

Cache giúp giảm độ trễ và số lượt đọc nguồn dữ liệu, nhưng giá trị lưu trong cache không nhất thiết còn tương thích sau khi ứng dụng thay đổi. Một khóa từng trỏ tới chuỗi JSON cũ có thể được ứng dụng mới đọc thành DTO mới; một khóa không chứa `tenantId` có thể gây dùng chung dữ liệu sai phạm vi; hoặc bộ lọc tìm kiếm đã đổi ý nghĩa nhưng vẫn trùng khóa cũ. **Quản lý khóa theo phiên bản lược đồ dữ liệu** là cách chủ động tách các hợp đồng cache không tương thích, hỗ trợ triển khai nhiều phiên bản cùng lúc và chuyển đổi không phải xóa toàn bộ cache.

Trong module `DATA_CACHING`, thiết kế này kết nối trực tiếp các chủ đề **cache key**, **serialization**, **TTL**, **eviction**, **invalidation**, cache phân tán, Caffeine, Redis và Spring Cache. Mục tiêu cuối cùng vẫn là tối ưu hiệu năng **mà không đánh đổi tính đúng đắn, độ mới và dung lượng**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao ứng dụng mới có thể gặp lỗi hoặc trả kết quả sai khi đọc cache của phiên bản cũ.
2. Phân biệt phiên bản **hợp đồng cache** với phiên bản phần mềm, phiên bản bản ghi và thế hệ invalidation.
3. Thiết kế tên cache/key chứa phiên bản, namespace và các chiều dữ liệu ảnh hưởng kết quả.
4. Xác định khi nào cần tăng phiên bản và khi nào chỉ cần xóa/làm mới entry.
5. Lập kế hoạch chuyển đổi giữa các phiên bản khi nhiều instance đang chạy đồng thời, bao gồm TTL, rollback và đo lường dung lượng.
6. Áp dụng cách đặt tên version vào Spring Cache với Caffeine hoặc Redis.

## 2. Vấn đề: cùng key, hai hợp đồng dữ liệu

Giả sử phiên bản A lưu metadata sản phẩm như sau:

~~~json
{
  "id": 735,
  "name": "Bàn phím cơ",
  "price": 1250000
}
~~~

Sau nâng cấp, ứng dụng B muốn dùng hợp đồng mới:

~~~json
{
  "id": 735,
  "name": "Bàn phím cơ",
  "price": {
    "amountMinor": 1250000,
    "currency": "VND"
  },
  "stockStatus": "IN_STOCK"
}
~~~

Ở ví dụ, `amountMinor` biểu diễn đơn vị nhỏ nhất của tiền; VND có 0 chữ số thập phân nên giá 1.250.000 VND tương ứng 1.250.000 đơn vị nhỏ nhất. **Kiểu của `price` đã đổi từ số sang đối tượng.** Nếu cả hai phiên bản cùng đọc `product:735`, ứng dụng B có thể thất bại khi deserialize, bỏ qua trường, hoặc hiểu sai dữ liệu. Ngược lại, ứng dụng A cũng có thể đọc nhầm bản do B ghi.

Một thay đổi còn nguy hiểm hơn: key cũ `product:735` không bao gồm tenant, trong khi sản phẩm 735 có thể tồn tại ở nhiều tenant. Khi thêm tính đa tenant, việc giữ key cũ có thể dẫn đến trả dữ liệu sai chủ sở hữu. **Đây là lỗi về tính đúng đắn và ranh giới quyền**, không chỉ là lỗi format.

Thay vì cùng ghi/đọc một key, ta có thể tách:

~~~text
catalog:product-view:v1:tenant=17:id=735
catalog:product-view:v2:tenant=17:id=735
~~~

Mỗi keyspace phải ứng với một **hợp đồng đọc/ghi cụ thể**. Trong giai đoạn chuyển đổi, bản A đọc/ghi `v1`, bản B đọc/ghi `v2`. Khi `v2` miss, ứng dụng B đọc từ nguồn dữ liệu được phép và tạo value đúng hợp đồng mới.

> **Lưu ý:** Prefix phiên bản chỉ giúp tách hợp đồng. Nó không tự làm dữ liệu mới, không thay thế kiểm tra quyền, không tự ngăn cache stampede và không bảo đảm bản ghi trong `v2` là đúng nếu logic tạo value đã sai.

## 3. “Phiên bản” nào đang được quản lý?

Từ *version* có nhiều nghĩa. Nhầm lẫn chúng dẫn tới tăng key không cần thiết hoặc bỏ sót một thay đổi nguy hiểm.

| Loại phiên bản | Trả lời câu hỏi | Ví dụ | Khi thay đổi |
| --- | --- | --- | --- |
| **Phiên bản hợp đồng cache** (*cache schema/contract version*) | Bên đọc cần hiểu cấu trúc và ngữ nghĩa nào? | `product-view:v3` | Khi key, value, serializer hoặc ngữ nghĩa đọc thay đổi không tương thích |
| **Phiên bản ứng dụng** | Bản build nào đang chạy? | `app 2.14.7` | Mỗi release/build; thường **không** cần đổi key theo từng lần phát hành |
| **Phiên bản dữ liệu/record** | Bản ghi nguồn đã được cập nhật mấy lần? | `product.version=83` | Khi thực thể được sửa theo quy tắc nguồn |
| **Thế hệ invalidation** (*generation/epoch*) | Những cache entry của nhóm này còn thuộc thế hệ hiện hành không? | `category:42:g=19` | Khi muốn làm vô hiệu một nhóm kết quả mà không xóa từng key |
| **Phiên bản serialization** | Byte payload được encode/decode theo định dạng nào? | `codec=json-v2` | Khi thay đổi định dạng vật lý; có thể nằm trong hợp đồng cache |

**Không dùng số phiên bản ứng dụng cho mọi key:** deploy mới có thể chỉ thay log, sửa lỗi endpoint khác hoặc cải thiện truy vấn SQL mà không đổi cách diễn giải cache. Nếu tự động tăng `cache:vN` theo mỗi build, hệ thống sẽ chịu thêm miss và bộ nhớ khi rollout dù dữ liệu vẫn tương thích.

**Không đồng nhất version schema với version bản ghi:** `product-view:v3` cho biết *cách hiểu value*; `product.version=83` cho biết *trạng thái của một sản phẩm*. Thay giá của sản phẩm là sự kiện dữ liệu cần invalidation hoặc cập nhật entry, thường **không đòi v4** cho toàn bộ schema.

## 4. Định nghĩa hợp đồng cache trước khi tạo key

Một hợp đồng cache tốt phải được mô tả đủ cụ thể để hai nhóm phát triển hiểu cùng một entry:

| Thành phần | Câu hỏi cần chốt | Ví dụ |
| --- | --- | --- |
| Mục đích value | Cache metadata, giá, quyền, danh sách ID hay response? | `ProductPublicView` |
| Định dạng value | JSON, binary, DTO; định dạng trường và giá trị null? | JSON UTF-8, `price.amountMinor` |
| Phạm vi chia sẻ | Tenant, người dùng, nhóm giá, locale nào được dùng chung? | Chia theo tenant + locale |
| Key canonicalization | Tham số viết/chuẩn hóa ra sao? | `tenant=17:id=735:locale=vi` |
| Freshness | Cho phép cũ bao lâu, thời điểm nào phải invalidate? | TTL 10 phút, xóa sau khi sửa sản phẩm |
| Chiến lược miss | Đọc từ nguồn nào, có thể đọc bản cũ không? | Query DB, chuyển sang DTO v3 |
| Bảo mật | Dữ liệu nào không được đặt vào key/log/value chung? | Không có token hay thông tin cá nhân trong key |
| Giới hạn dung lượng | Bao nhiêu entry, kích thước tối đa, eviction? | Bộ nhớ dự toán theo working set |

Với nhiều service cùng truy cập Redis, hợp đồng cần có **chủ sở hữu**: service nào ghi value và bên nào được phép đọc. Tự ý đổi JSON của entry dùng chung có thể làm service khác gặp lỗi dù ứng dụng ghi đã triển khai thành công.

### 4.1. Cấu trúc key đề xuất

Một mẫu có thể dùng:

~~~text
<application>:<environment>:<cache-purpose>:v<schema-version>:<dimensions>
~~~

Ví dụ:

~~~text
catalog:prod:product-public:v3:tenant=17:locale=vi:id=735
catalog:prod:product-page:v2:tenant=17:category=42:sort=newest:page=0:size=20
catalog:prod:featured-ids:v1:tenant=17:locale=vi
~~~

Các đoạn trong key có chức năng riêng:

- `catalog`: namespace/chủ sở hữu cache.
- `prod`: môi trường; không trộn test/staging với production nếu chia Redis.
- `product-public`: loại dữ liệu hoặc projection; tránh nhầm DTO chi tiết với DTO danh sách.
- `v3`: phiên bản hợp đồng cache.
- Các chiều sau cùng: **mọi đầu vào ảnh hưởng trực tiếp tới nội dung hoặc người được phép đọc**, chẳng hạn tenant, id, locale, sort, filter.

Không có định dạng duy nhất bắt buộc. Điều quan trọng là key phải **deterministic**, nhất quán giữa các instance, dễ theo dõi và được quản lý bằng một quy ước trong dự án. Namespace và version không thay thế quyền kiểm soát ở tầng ứng dụng.

### 4.2. Những thông tin không nên đưa vào key

- Token xác thực, mật khẩu, cookie phiên, thông tin cá nhân thô.
- Timestamp mỗi request hoặc UUID ngẫu nhiên: gần như xóa bỏ khả năng tái sử dụng.
- Toàn bộ object được serialize tùy ý: thứ tự field, format và serializer có thể thay đổi.
- ID người dùng khi value thực sự công khai và giống nhau cho mọi người: tạo cardinality không cần thiết. Ngược lại, **nếu nội dung khác theo người dùng thì phải cách ly đúng**.

Với filter động, tạo biểu diễn chuẩn hóa rồi hash để key không quá dài. Hash dùng để rút gọn **không** tự bảo đảm tính bí mật; phải cân nhắc va chạm hash, cách tạo canonical string và chính sách ghi log.

## 5. Khi nào phải tăng phiên bản hợp đồng?

Không phải thay đổi code nào cũng buộc tăng version. Hãy xét **entry cũ có còn đọc đúng với code mới** và **entry mới có còn đọc đúng với code cũ đang chạy đồng thời** hay không.

| Thay đổi | Có cần tăng schema version? | Giải thích |
| --- | --- | --- |
| `price` đổi từ số sang object | **Có** | Reader cũ/mới có thể không tương thích |
| Thêm tenant vào phạm vi cache key vì trước đó thiếu | **Có**, đồng thời sửa logic phân quyền | Keyspace cũ không đảm bảo cách ly |
| Đổi serializer JSON sang binary không tương thích | **Có** hoặc dùng envelope/migration tương thích | Reader phải hiểu format byte mới |
| Thay thuật toán chọn “top sản phẩm” làm thay đổi ý nghĩa value | **Nên có** | Kết quả cùng key có ngữ nghĩa mới |
| Thay cách sort hoặc chuẩn hóa filter trong key | **Thường có** | Hai key cũ/mới có thể ánh xạ khác nhau |
| Chỉ bổ sung trường JSON tùy chọn, reader cũ bỏ qua an toàn | **Tùy hợp đồng** | Chỉ giữ version nếu đã chứng minh tương thích hai chiều trong giai đoạn mixed rollout |
| Cập nhật giá của một sản phẩm | **Không** | Đây là invalidation/update của dữ liệu, không phải đổi schema |
| Tối ưu SQL nhưng kết quả không đổi | **Không** | Hợp đồng cache giữ nguyên |
| Tăng giới hạn bộ nhớ hoặc đổi thuật toán eviction | **Không** | Thay chính sách vận hành, không đổi cách hiểu entry |
| Tăng/giảm TTL | **Không nhất thiết** | Là thay đổi chính sách thời hạn, cần kiểm tra TTL entry cũ có phù hợp yêu cầu mới không |

**Quy tắc thực hành:** Tăng version nếu không thể đảm bảo reader hiện tại và reader đang triển khai song song hiểu **cùng một value, cùng một phạm vi quyền và cùng một ngữ nghĩa**.

### 5.1. “Thêm field” chưa chắc an toàn

Giả sử JSON cũ:

~~~json
{"id": 735, "name": "Bàn phím cơ"}
~~~

JSON mới:

~~~json
{"id": 735, "name": "Bàn phím cơ", "visible": true}
~~~

Nếu reader mới coi `visible` thiếu là `false`, cache cũ có thể khiến sản phẩm đang hiển thị bị ẩn. Mặc dù chỉ **thêm một field**, thay đổi này không tương thích về ngữ nghĩa. Ngược lại, nếu reader mới xác định default an toàn, reader cũ chấp nhận trường thừa và không có thay đổi quyền, có thể vẫn dùng version hiện tại. Quyết định phải dựa trên **hợp đồng thực tế**, không dựa vào hình thức thêm/xóa field.

### 5.2. Đổi ý nghĩa mà không đổi kiểu còn nguy hiểm hơn

`price: 1250000` có thể đã biểu diễn VND, sau đó được hiểu là xu/đơn vị nhỏ nhất. Decoder vẫn đọc được số nên **không có exception**, nhưng trả giá sai. Version phải tính cả **ngữ nghĩa**, không chỉ cấu trúc dữ liệu.

## 6. Chuyển đổi v2 → v3 khi triển khai nhiều instance

Một Redis dùng chung có thể được truy cập đồng thời bởi ứng dụng v2 và v3 trong rolling deployment. Tách keyspace giúp mỗi phiên bản đọc định dạng mà nó hiểu.

~~~mermaid
flowchart LR
    A["Instance ứng dụng cũ"] --> B["Keyspace product-public:v2"]
    C["Instance ứng dụng mới"] --> D["Keyspace product-public:v3"]
    B --> E["Nguồn dữ liệu chuẩn: DB/service"]
    D --> E
    F["Sự kiện cập nhật sản phẩm"] --> G["Invalidate keyspace còn đang phục vụ"]
    G --> B
    G --> D
~~~

### 6.1. Kịch bản triển khai an toàn

**Giai đoạn 0 — Chuẩn bị**

1. Ghi lại keyspace cũ, schema cũ, TTL, số entry, cách invalidation và consumer đang đọc.
2. Thiết kế `v3`: value, key dimensions, serializer, expiry, phạm vi quyền, chính sách đọc miss.
3. Kiểm tra tài nguyên đủ cho hai keyspace tồn tại song song; định nghĩa giới hạn key cũ.
4. Bổ sung metrics theo cache/phiên bản và kế hoạch rollback.

**Giai đoạn 1 — Đưa code mới vào từng phần**

1. Instance cũ tiếp tục đọc/ghi `v2`.
2. Instance mới **chỉ đọc `v3`**. Miss thì đọc nguồn chuẩn, tính DTO v3 rồi ghi `v3`.
3. Mọi sự kiện thay đổi ảnh hưởng cả hai phiên bản đang được sử dụng phải làm mới hoặc invalidate **cả v2 và v3** theo chiến lược đã xác nhận.
4. Giám sát miss burst, p95/p99, CPU DB, lỗi decode, bộ nhớ Redis và tỷ lệ stale.

**Giai đoạn 2 — Hoàn tất rollout**

1. Xác nhận không còn reader/writer v2 (kể cả job, worker, instance dự phòng).
2. Dừng đường ghi v2 và code invalidation v2 **sau khi** chắc chắn không còn consumer.
3. Để TTL cũ hết hạn hoặc xóa theo namespace đã được kiểm tra, giới hạn phạm vi xóa và có kế hoạch phục hồi.
4. Theo dõi tốc độ thu hồi dung lượng và tỉ lệ hit v3 đã ổn định.

**Giai đoạn 3 — Thu hồi hợp đồng cũ**

Chỉ xóa code hỗ trợ v2 sau khi kế hoạch rollback không cần v2 nữa hoặc rollback đã được thiết kế để tự làm nóng lại v2 từ nguồn chuẩn.

### 6.2. Vì sao không tự động đọc fallback từ v3 về v2?

Ví dụ cách đọc **không an toàn**:

~~~text
GET key_v3
  miss -> GET key_v2
          -> deserialize as v3  (nguy hiểm)
~~~

Đọc `v2` như `v3` có thể lặp lại chính lỗi phiên bản được tạo ra để tránh. Nếu thật sự muốn tận dụng dữ liệu cũ, cần một **bộ chuyển đổi v2 → v3** rõ ràng, đã kiểm thử, và phải chứng minh:

- Value cũ chứa đủ dữ liệu để tạo ra ngữ nghĩa mới.
- Không vượt qua ranh giới tenant/quyền hoặc dùng dữ liệu quá cũ.
- Decoder v2 và transformer không nhầm với payload mới.
- Có cơ chế xử lý lỗi và giá trị thiếu; nếu không chuyển đổi được, đọc nguồn chuẩn.

Đối với thay đổi quyền, tiền tệ, cách tính giá hoặc logic nghiệp vụ, thường an toàn và dễ kiểm chứng hơn nếu **bỏ qua cache cũ và nạp lại từ nguồn**.

### 6.3. Dual-write có cần thiết?

Có thể xuất hiện yêu cầu ghi cả `v2` lẫn `v3` trong một giai đoạn để hỗ trợ hệ thống cũ, nhưng dual-write tạo thêm chi phí và nguy cơ một nhánh ghi thất bại khiến hai cache không nhất quán. Chỉ triển khai nếu có consumer thật sự cần, có chuyển đổi hợp đồng đúng và có chính sách xử lý lỗi rõ ràng. Phần lớn trường hợp dùng **mỗi phiên bản chỉ ghi vào keyspace của mình và đọc nguồn khi miss** là đủ.

### 6.4. Kịch bản rollback

Nếu quay lại code v2:

- Nếu key v2 vẫn tồn tại và còn đúng: code cũ có thể dùng chúng.
- Nếu v2 đã hết TTL: code cũ tự nạp lại từ nguồn, miễn là nguồn và mapping dữ liệu vẫn tương thích.
- Nếu đổi schema DB hoặc nghiệp vụ khiến code cũ không thể đọc nguồn, version cache **không giải quyết** được rollback; phải có kế hoạch tương thích dữ liệu nguồn riêng.
- Không tạo lại key v2 từ DTO v3 theo phép ép kiểu tùy tiện.

Rollback thành công cần thử cả tình huống **cache ấm** và **cache trống**.

## 7. TTL và invalidation giữa nhiều phiên bản

Giữ v2/v3 song song làm tăng khối lượng invalidation. Tùy loại dữ liệu, một thay đổi có thể ảnh hưởng không chỉ đối tượng ID mà cả danh sách ID, kết quả truy vấn và trang phân trang.

Ví dụ sự kiện `ProductUpdated(tenant=17, id=735)`:

~~~text
DB commit thay đổi product 735
  |
  +-- evict product-public:v2:tenant=17:id=735
  |
  +-- evict product-public:v3:tenant=17:id=735
  |
  +-- invalidate nhóm/page/query có dữ liệu hoặc membership chịu ảnh hưởng
~~~

Không thể luôn xóa mọi query bằng cách liệt kê entry **đang chứa** ID 735. Nếu thay đổi khiến sản phẩm **mới bắt đầu** thỏa filter, các query trước đây chưa chứa ID cũng có thể sai. Có thể sử dụng TTL ngắn theo yêu cầu, epoch/version theo danh mục hoặc một cơ chế dependency tracking khi thực sự cần.

### 7.1. TTL không phải schema migration

Đặt TTL 5 phút cho key v2 có nghĩa entry có thể tự hết hạn sau khoảng thời gian đó nếu không được làm mới theo chính sách; không chứng minh reader v3 có thể giải mã v2. Ngược lại, tăng `v3` mà không thiết kế TTL có thể khiến key v2 chiếm bộ nhớ rất lâu, đặc biệt khi cache không cấu hình expiry.

Khuyến nghị thực dụng:

- Xác định **TTL của từng keyspace** và thời gian duy trì reader cũ.
- Dùng expiration **dựa trên thời điểm ghi** nếu muốn giới hạn tuổi dữ liệu; chỉ dựa `expire-after-access` có thể giữ key nóng rất lâu.
- Cho phép jitter TTL ở nhóm key lớn để giảm hết hạn đồng loạt, nhưng không vượt ngưỡng stale tối đa đã cam kết.
- Xem eviction là giới hạn dung lượng, **không** phải cam kết dữ liệu luôn mới.
- Khi cần xóa key do thay đổi nguồn, bố trí invalidation gắn với **commit thành công**, đồng thời kiểm soát race giữa request miss và mutation.

### 7.2. Hai dạng version có thể cùng tồn tại

Đôi khi cần cả contract version và generation:

~~~text
catalog:prod:category-page:v3:tenant=17:category=42:g=19:page=0:size=20
~~~

Ở đây:

- `v3` chỉ đổi khi định nghĩa key/value/serializer/semantics của trang thay đổi.
- `g=19` tăng khi dữ liệu danh mục 42 thay đổi theo cách làm các trang cũ không còn hợp lệ.

Tăng `g` tránh phải biết chính xác mọi page key cũ, nhưng khiến key cũ **không còn được tham chiếu** và vẫn tồn tại tới TTL/eviction. Cần đo bộ nhớ và xác định nguồn lưu generation có khả năng chia sẻ nhất quán giữa instance. Nếu lấy generation từ Redis rồi Redis gặp lỗi, phải có hành vi fallback rõ ràng; không mặc định tự cộng generation tại từng instance.

## 8. Thực hành với Spring Cache: version ở tên cache

Đối với một DTO công khai theo tenant và product ID, cách đơn giản là đặt phiên bản ở **cache name**. Spring Cache sẽ sử dụng cache name cùng key để phân vùng entry theo provider.

~~~java
public record ProductPublicViewV3(
    long id,
    String name,
    long amountMinor,
    String currency,
    String stockStatus
) {}
~~~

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
    public ProductPublicViewV3 getPublicView(long tenantId, long productId) {
        return repository.findViewV3(tenantId, productId).orElse(null);
    }
}
~~~

Trong thiết kế này:

- `productPublicViewV3` là tên namespace cache logic, gắn với hợp đồng DTO.
- Key chứa `tenantId` và `productId` để cách ly kết quả theo phạm vi được phép.
- `unless = "#result == null"` chỉ bỏ qua việc cache null; nếu cần negative caching, hãy thiết kế trường hợp đó riêng.
- Không đặt một biến thể dữ liệu theo user hoặc nhóm giá vào namespace này khi key chưa thể hiện biến thể tương ứng.

**Provider ảnh hưởng cách key được lưu vật lý:** với RedisCacheManager, tên cache thường tham gia prefix của Redis key theo cấu hình; với CaffeineCacheManager, tên cache chọn vùng cache trong bộ nhớ của từng instance. Không dựa vào giả định về dấu phân cách hoặc serialization mặc định; kiểm tra cấu hình thực tế và những key được tạo.

### 8.1. Version hóa tên cache hay version hóa key?

Hai phương án đều hợp lý nhưng phục vụ nhu cầu khác nhau:

| Phương án | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| Đặt version trong cache name | `productPublicViewV3` + `tenant:id` | Cả cache dùng chung một hợp đồng; dễ cấu hình TTL/metrics theo cache |
| Đặt version trong key | `productPublicView` + `v3:tenant:id` | Một cache name cần chứa nhiều biến thể; phải kiểm soát chính sách eviction/TTL chung |
| Có version ở cả hai | `productPublicViewV3` + `v3:tenant:id` | Thường trùng lặp; chỉ dùng khi có lý do rõ (ví dụ nhiều tầng cache khác nhau có namespace độc lập) |

Chọn **một quy ước nhất quán** theo provider và cách quản trị. Đối với Spring Cache dùng annotation, đặt version ở cache name thường đơn giản hơn. Đối với thao tác Redis trực tiếp, phiên bản trong prefix của key giúp dễ quan sát và chuyển đổi.

### 8.2. TTL cấu hình ở provider, không ở `@Cacheable`

Ví dụ cấu hình Java dành cho Redis cache theo Spring Data Redis (mang tính minh họa, cần đối chiếu phiên bản thư viện):

~~~java
@Bean
RedisCacheManagerBuilderCustomizer cacheVersionTtls() {
    return builder -> builder.withCacheConfiguration(
        "productPublicViewV3",
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(10))
            .disableCachingNullValues()
    );
}
~~~

Đoạn này chỉ cho thấy cache name có thể liên kết với chính sách TTL. Để hoạt động cần có các import, starter Spring Data Redis và cấu hình kết nối/serializer thích hợp. **Không mặc định** rằng JSON DTO v3 tương thích với serializer cũ. Cấu hình serializer phải đồng bộ giữa producer và consumer; với dữ liệu dùng chung giữa service, nên định nghĩa schema/codec tường minh.

Với Caffeine, có thể cấu hình TTL và maximumSize riêng theo tên cache tùy cấu hình CacheManager đang dùng. Các instance giữ cache riêng; nâng version ở tên cache không tự phát thông báo invalidation tới instance cũ.

### 8.3. Giới hạn của annotation khi invalidation

Ví dụ `@CacheEvict(cacheNames = "productPublicViewV3", key = "...")` có thể giúp xóa entry theo ID, nhưng phải xem xét:

1. Lệnh ghi DB đã **commit** trước khi xóa cache hay chưa?
2. Trong rolling deployment còn instance nào đang ghi/đọc `productPublicViewV2` không?
3. Bản ghi đó còn xuất hiện trong cache của query, danh mục hoặc page không?
4. Có đường ghi khác (batch, job, admin API) bỏ qua phương thức evict không?

Theo cách tích hợp proxy thông thường, self-invocation trong cùng bean có thể không chạy interceptor Spring Cache. Ngoài ra, thứ tự transaction và cache advice cần được kiểm chứng; gắn `@CacheEvict` đơn thuần không bảo đảm mọi trường hợp đều evict **sau commit**. Với thay đổi quan trọng, cân nhắc cơ chế after-commit/outbox phù hợp kiến trúc.

## 9. Redis trực tiếp: namespace và giới hạn keyspace

Khi ứng dụng tự dùng Redis thay vì Spring Cache, có thể viết:

~~~text
SET catalog:prod:product-public:v3:tenant=17:id=735
    <serialized ProductPublicViewV3>
    EX 600
~~~

Đây là cú pháp biểu diễn ý tưởng (payload có thể là JSON/binary), không phải lệnh có thể chạy nguyên văn với ký hiệu `<...>`. Redis keyspace **không có cấu trúc phân cấp thật** theo dấu hai chấm: prefix là quy ước đặt tên, không phải cơ chế phân quyền.

### 9.1. Tránh lệnh xóa toàn bộ hoặc liệt kê chặn máy chủ

Trong môi trường dùng chung, không sử dụng `FLUSHALL`/`FLUSHDB` chỉ để di chuyển một hợp đồng cache. Hai lệnh đó ảnh hưởng nhiều dữ liệu ngoài phạm vi bài toán. Lệnh `KEYS` trên keyspace lớn có thể làm nghẽn Redis vì quét đồng bộ.

Thường ưu tiên:

- Version mới + TTL để key cũ tự rút dần.
- Nếu cần dọn chủ động, chạy **SCAN có giới hạn và xóa theo batch**, đúng prefix đã kiểm tra, theo kế hoạch vận hành phù hợp; `SCAN` không cung cấp snapshot cố định và có thể trả trùng phần tử, nên việc dọn cần idempotent.
- Dùng metrics dung lượng/keyspace để xác nhận dọn đúng.

Đừng quên các entry trong Redis có thể không có TTL nếu code cũ không đặt expiry. Với trường hợp đó, chỉ chờ expiration sẽ **không** giải phóng dung lượng.

### 9.2. Khi có nhiều tầng cache

Một service có thể dùng Caffeine trước Redis:

~~~text
API -> Caffeine (local v3) -> Redis (shared v3) -> Database
~~~

Cả hai tầng cần hiểu cùng hợp đồng `v3`; nếu Caffeine giữ object v2 nhưng Redis đã chuyển v3, thay đổi phiên bản ở Redis **không tự sửa** local cache. Cần cập nhật cache name ở cả hai tầng, và thiết kế invalidation cho các bản sao local nếu dữ liệu cần mới hơn TTL.

Version không thay thế chiến lược *cache stampede*: khi v3 mới trống, nhiều instance có thể đồng thời truy vấn nguồn cho cùng key nóng. Cần cân nhắc làm nóng có kiểm soát, giới hạn song song theo key, TTL jitter, hoặc cơ chế phối hợp giữa instance nếu nguy cơ đáng kể.

## 10. Dự toán chi phí chuyển phiên bản

Giả sử theo số liệu minh họa:

- `v2` có 100.000 entry, mỗi entry trung bình **2 KiB payload**.
- `v3` dự kiến có cùng số entry và kích thước, quá trình rollout tạm thời giữ hai phiên bản.

~~~text
Một keyspace:
100.000 × 2 KiB = 200.000 KiB ≈ 195,3 MiB payload

Hai keyspace tồn tại song song:
2 × 195,3 ≈ 390,6 MiB payload
~~~

Con số này **chưa tính** overhead Redis/Caffeine, bytes của key, allocator, fragmentation, serializer, replica, buffers và chênh lệch kích thước value mới. Dung lượng thực tế cần lấy từ đo lường, không suy thẳng từ payload. Nếu Redis gần giới hạn `maxmemory`, rollout v3 có thể làm các key nóng của cả v2/v3 bị eviction liên tục, giảm hit rate và tăng tải DB.

Chi phí còn nằm ở **cold miss**: mỗi instance v3 hoặc keyspace Redis v3 mới có thể tạo làn sóng miss lúc triển khai. Cần đo:

- Miss rate/hit rate theo `v2`, `v3` và theo tenant/nhóm dữ liệu ở mức cardinality an toàn.
- Độ trễ p95/p99 request; thời gian và số lượt đọc nguồn khi miss.
- Tốc độ tăng số entry, memory used, eviction, expired keys.
- Lỗi deserialize, lỗi không khớp schema, trả dữ liệu sai ngữ cảnh.
- Số instance/job còn dùng hợp đồng cũ.

Một triển khai “không có exception” vẫn có thể thất bại nếu giá, quyền hoặc membership bị sai mà không phát sinh lỗi kỹ thuật.

## 11. Những lỗi thực tế cần tránh

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Đổi kiểu/ý nghĩa value nhưng giữ key cũ | Đọc sai kiểu hoặc sai ngữ nghĩa | Tăng schema version hoặc có migration đã kiểm thử |
| Gắn version bằng mỗi build number | Cache cold liên tục, tốn RAM và tăng tải nguồn | Chỉ bump khi hợp đồng không tương thích |
| Bump version nhưng thiếu tenant trong key mới | Tiếp tục trả dữ liệu sai phạm vi | Thiết kế đầy đủ chiều xác định value và kiểm tra quyền |
| Reader v3 fallback đọc trực tiếp bytes v2 | Decode sai, bỏ qua thay đổi nghiệp vụ | Miss đọc nguồn hoặc transformer an toàn, có kiểm thử |
| Chỉ invalidate v3 khi v2 vẫn phục vụ | Người dùng trên instance cũ vẫn thấy stale | Duy trì invalidation cho mọi keyspace đang hoạt động |
| Coi TTL là đảm bảo tất cả entry cũ đã biến mất | Entry không TTL hoặc expire-after-access vẫn còn | Kiểm tra expiry/consumers, dọn theo phạm vi khi cần |
| Tăng generation mỗi lần đọc | Hit rate gần bằng 0 | Chỉ tăng generation khi dữ liệu phụ thuộc thay đổi |
| Rollout vào Redis gần hết RAM | Eviction hàng loạt, DB spike | Dự toán hai keyspace, kiểm soát rollout và prewarm |
| Xóa toàn Redis để “fix cache” | Mất cache/dữ liệu không liên quan | Tách namespace và cleanup có mục tiêu |
| Chỉ đổi Redis mà quên Caffeine local | Instance tiếp tục trả value cũ | Thiết kế version và invalidation cho toàn bộ tầng cache |

## 12. Bài tập thiết kế

Ứng dụng quản lý khóa học có API `GET /courses/{id}`. Hệ thống hiện lưu:

~~~text
Key: course:735
Value: {"id":735,"title":"Redis căn bản","price":990000}
TTL: 30 phút
~~~

Một yêu cầu mới thay đổi giá thành object `{"amountMinor":990000,"currency":"VND"}` và bắt buộc tách dữ liệu theo tenant. Hệ thống có 12 instance, rolling deployment trong 20 phút, dùng Redis dùng chung và Caffeine local.

**Yêu cầu:**

1. Đề xuất key v2 và định nghĩa value v2.
2. Có nên đọc fallback `course:735` khi v2 miss? Vì sao?
3. Khi khóa học 735 đổi giá trong lúc cả hai phiên bản đang chạy, cần làm gì?
4. Nêu rủi ro bộ nhớ và tải DB khi đưa v2 vào dùng.
5. Đề xuất ít nhất bốn metric theo dõi để biết rollout thành công.

### Gợi ý lời giải

**1.** Một key có thể là `learning:prod:course-public:v2:tenant=17:id=735`. Value v2 tường minh schema tiền tệ; nếu khóa học có phân quyền hoặc giá theo người học, phải đưa thêm các chiều tương ứng **hoặc tách cache**.

**2.** Không nên decode trực tiếp key cũ, vì JSON và ngữ nghĩa giá không tương thích, hơn nữa key cũ thiếu tenant. Cho v2 miss đọc dữ liệu từ nguồn theo tenant, tạo value v2. Chỉ chuyển đổi từ v1 nếu đã chứng minh không vi phạm quyền và chuyển đổi đúng.

**3.** Sau khi thay đổi nguồn thành công, invalidate object key của **mọi phiên bản còn phục vụ**. Đồng thời đánh giá các collection/page chứa khóa học và cache Caffeine trên từng instance. Nếu quyền hoặc giá cần nhất quán mạnh, có thể phải chọn chính sách đọc khác thay vì chỉ cache-aside + TTL.

**4.** Hai phiên bản cùng tồn tại tăng memory; v2 lạnh tạo burst query nguồn; key v1 không TTL hoặc local cache không được làm sạch có thể còn lại lâu. Cần theo dõi và dự phòng.

**5.** Theo dõi p95/p99 API, hit/miss theo version, query/s DB, Redis memory/evictions, số entry theo version, lỗi decode và độ cũ/đúng của giá. Chỉ coi thành công khi **tính đúng đắn** lẫn hiệu năng đáp ứng yêu cầu.

## 13. Checklist trước khi bump cache schema

~~~text
Tên cache / chủ sở hữu:
Phiên bản hiện tại -> phiên bản mới:
Vì sao không tương thích (key, value, serialization, semantics, quyền)?
Các chiều tạo key có đủ tenant, quyền, locale, filter và version?
Value v3 và quy tắc decode/encode đã được định nghĩa?
Code cũ và code mới có thể chạy song song?
Reader mới xử lý miss bằng nguồn chuẩn hay transformer?
Mutation nào phải invalidate cả hai version trong rollout?
Các cache object / query / page / collection liên quan?
TTL của mỗi version; key cũ có thể không có expiry?
Ngân sách RAM và chi phí làm nóng cache mới?
Kịch bản rollback khi cache mới/trống/cũ?
Metrics và điều kiện dừng rollout?
Điều kiện ngừng consumer v2 và dọn keyspace cũ?
~~~

Việc quản lý khóa theo phiên bản thành công khi **mỗi reader hiểu đúng entry của mình**, dữ liệu được chia sẻ đúng phạm vi, thay đổi nguồn được phản ánh theo yêu cầu độ mới và giai đoạn chuyển đổi không gây quá tải. Tăng version là công cụ tách hợp đồng; hiệu quả thực tế vẫn phải được xác nhận bằng TTL/invalidation phù hợp và số liệu đo từ hệ thống.
