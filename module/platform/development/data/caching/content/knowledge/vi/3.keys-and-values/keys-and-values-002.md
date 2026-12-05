# Chuẩn hóa thứ tự tham số, kiểu dữ liệu và giá trị mặc định

## 1. Vì sao chuẩn hóa đầu vào quyết định tính đúng của cache?

Trong chương **Khóa và giá trị** của module **DATA_CACHING**, một cache key phải định danh đúng kết quả mà ứng dụng có thể tái sử dụng. Hai yêu cầu có **cùng ý nghĩa nghiệp vụ** nên thường dùng cùng key để tăng hit ratio; hai yêu cầu có **kết quả có thể khác nhau** phải được phân biệt để tránh trả nhầm dữ liệu.

Xét API tra cứu sản phẩm:

~~~http
GET /catalog/search?q=ssd&page=0&size=20&inStock=false
GET /catalog/search?size=20&inStock=false&q=ssd&page=0
GET /catalog/search?q=ssd
~~~

Giả sử API áp dụng mặc định `page=0`, `size=20`, `inStock=false` và các tham số này không phụ thuộc thứ tự trên URL. Cả ba request trên được hiểu như nhau. Nếu lấy nguyên chuỗi query làm key, hệ thống tạo ba mục cache cho một kết quả, làm giảm hiệu quả và tốn bộ nhớ.

Chiều ngược lại còn nguy hiểm hơn. Nếu hai request chỉ khác `tenantId` hoặc quyền xem giá nhưng bị chuẩn hóa thành cùng key, cache có thể trả kết quả của người dùng hoặc tenant khác. Khi đó hit ratio cao lại che giấu lỗi về **tính đúng đắn và cách ly dữ liệu**.

**Nguyên tắc gốc:** *Chỉ hợp nhất hai cách biểu diễn đầu vào khi hợp đồng nghiệp vụ xác nhận chúng cho cùng một kết quả, trong cùng ngữ cảnh và cùng phiên bản logic.*

Mục tiêu học tập:

1. Phân biệt tham số **không có thứ tự** và tham số mà thứ tự mang ý nghĩa.
2. Chuẩn hóa kiểu số, chuỗi, boolean, thời gian, danh sách và object theo ngữ nghĩa.
3. Xử lý nhất quán giá trị **vắng mặt, `null`, rỗng và mặc định**.
4. Tạo biểu diễn chuẩn (*canonical representation*) trước khi hash hoặc ghép cache key.
5. Áp dụng một quy tắc key nhất quán cho **Caffeine, Redis và Spring Cache**, đồng thời kiểm tra hiệu quả và tính đúng.

## 2. Cache key biểu diễn một phép tính, không chỉ một URL

Giả sử kết quả được xác định bởi:

\[
R = f(\text{tenant},\text{quyền truy cập},\text{bộ lọc},\text{sắp xếp},\text{phân trang},\text{phiên bản logic},\text{dữ liệu hiện tại})
\]

Cache lưu một bản sao của `R`. Do đó, key phải chứa các đầu vào **có thể làm thay đổi kết quả**. Dữ liệu nguồn thay đổi theo thời gian được xử lý bằng TTL, invalidation hoặc revision/version; không phải lúc nào cũng cần đưa timestamp hiện tại vào key.

Gọi `N(x)` là bước tạo **đầu vào hiệu lực** và `E(x)` là bước mã hóa chuẩn để tạo key. Ta muốn:

- Nếu `x` và `y` thực sự tương đương theo nghiệp vụ, `E(N(x)) = E(N(y))`.
- Nếu chúng có thể cho hai kết quả khác nhau, biểu diễn trước khi hash phải khác nhau. Hash vẫn có xác suất va chạm về mặt lý thuyết, dù với hàm băm mật mã phù hợp xác suất này cực nhỏ.

Đừng lấy việc “hai request trông giống nhau” làm định nghĩa tương đương. Phải dựa vào cách service **thực sự parse, kiểm tra, áp dụng default và truy vấn**.

### Một quy trình đáng tin cậy

~~~mermaid
flowchart TD
  A["Request / method arguments"] --> B["Parse đúng schema"]
  B --> C["Validate và xác định ngữ nghĩa"]
  C --> D["Áp dụng default theo ngữ cảnh"]
  D --> E["Chuẩn hóa kiểu, thứ tự, chuỗi"]
  E --> F["Tạo cấu trúc canonical có phiên bản"]
  F --> G["Mã hóa ổn định / hash nếu cần"]
  G --> H["Cache key"]
  H --> I["Caffeine hoặc Redis qua Spring Cache / mã ứng dụng"]
~~~

Không đổi thứ tự tùy tiện: ví dụ chuyển mọi giá trị sang chuỗi trước khi parse kiểu có thể biến `"false"` thành một giá trị truthy trong một số ngôn ngữ, hoặc khiến `"01"` và `1` bị xử lý trái với hợp đồng.

## 3. Chuẩn hóa thứ tự tham số

### 3.1. Thứ tự của các cặp query parameter độc lập

Với API mà thứ tự các trường không ảnh hưởng đến kết quả:

~~~http
GET /products?category=keyboard&page=2&size=20
GET /products?size=20&category=keyboard&page=2
~~~

Hai URL có thể trở thành cùng một cấu trúc chuẩn:

~~~json
{
  "category": "keyboard",
  "page": 2,
  "size": 20
}
~~~

Quy trình đúng là parse thành **các trường có tên**, xác định dữ liệu hiệu lực, sau đó mã hóa bằng một thứ tự cố định (ví dụ thứ tự schema hoặc thứ tự tên thuộc tính). Không phải “sort nguyên chuỗi URL” bằng phép so sánh chữ cái rồi hy vọng mọi thứ đúng.

Đặc biệt, URL có tham số lặp lại:

~~~http
GET /products?brand=A&brand=B
~~~

Nếu bộ parser lấy **giá trị đầu tiên** hoặc **giá trị cuối**, thứ tự có thể tác động đến kết quả. Trước khi canonicalize, phải định nghĩa rõ các khóa được phép xuất hiện nhiều lần và cách xử lý.

### 3.2. Danh sách dạng tập hợp: có thể sắp xếp và bỏ trùng

Giả sử `brand` là bộ lọc tập hợp: chọn sản phẩm thuộc **A hoặc B**, không quan tâm thứ tự hay số lần lặp:

~~~http
GET /products?brand=B&brand=A
GET /products?brand=A&brand=B&brand=A
~~~

Cả hai có thể chuẩn hóa thành:

~~~json
{"brands":["A","B"]}
~~~

Ở đây ta được phép **deduplicate rồi sort** bởi service đã định nghĩa `brands` là một *set*. Cần sắp xếp theo quy tắc xác định, ví dụ mã thương hiệu đã chuẩn hóa và so sánh theo mã Unicode hoặc byte UTF-8; nếu nhiều ngôn ngữ cùng sinh key, phải dùng cùng quy tắc.

Nếu service dùng số lần xuất hiện làm trọng số, hoặc sử dụng giá trị đầu tiên làm ưu tiên, thì phép bỏ trùng hoặc sort vừa nêu là sai.

### 3.3. Danh sách có thứ tự: tuyệt đối giữ thứ tự

Với nhiều tiêu chí sắp xếp, vị trí quyết định độ ưu tiên:

~~~http
GET /products?sort=price:asc&sort=rating:desc
GET /products?sort=rating:desc&sort=price:asc
~~~

Request thứ nhất ưu tiên **giá**, request thứ hai ưu tiên **đánh giá**. Vì thế chúng cần hai key khác nhau. Tương tự, thứ tự phần tử cần được giữ trong pipeline xử lý, các bước workflow, danh sách có mức ưu tiên và các tham số positional.

| Kiểu đầu vào | Thứ tự thường có ý nghĩa? | Canonicalize an toàn khi nào? |
| --- | --- | --- |
| Các trường object đã định danh bằng tên | Không | Sắp xếp tên trường hoặc viết theo thứ tự schema cố định |
| Bộ lọc `brands={A,B}` có nghĩa tập hợp | Không | Sort + bỏ trùng sau khi đã xác nhận ngữ nghĩa |
| `sort=[price:asc,rating:desc]` | Có | Giữ nguyên thứ tự và mã hóa cả vị trí |
| Tọa độ `[lat, lon]` | Có | Giữ thứ tự, kiểu và đơn vị |
| Tham số hàm theo vị trí `find(tenant,id)` | Có | Gán tên theo hợp đồng hàm, không sort theo giá trị |
| Các key lặp không có hợp đồng rõ ràng | Chưa xác định | Parse/validate trước; có thể từ chối request không hợp lệ |

**Quy tắc:** chỉ sort **thành phần có tính giao hoán**; không sort mọi array cho “đồng nhất”.

## 4. Chuẩn hóa kiểu dữ liệu: trước hết phải hiểu kết quả nghiệp vụ

Chuyển mọi thứ thành `String` có vẻ đơn giản nhưng dễ gây va chạm logic. `true`, `"true"`, `1` hoặc `"1"` có thể giống nhau trong API A và khác nhau trong API B. Chuẩn hóa cần diễn ra sau bước parse có schema.

| Nhóm giá trị | Vấn đề thường gặp | Hướng chuẩn hóa |
| --- | --- | --- |
| Số nguyên | `"01"`, `1`, `1.0`, dấu `+` | Parse thành integer **nếu** schema cho phép; mã hóa `1` theo một dạng duy nhất |
| Số thập phân | `"1.50"`, `"1,50"`, `1.5`, lỗi dấu phẩy và độ chính xác | Dùng decimal chính xác / minor units cho tiền, quy định scale và cách mã hóa |
| Boolean | `"true"`, `"false"`, `"1"`, `"0"`, `1`, `0` | Chỉ chấp nhận các biến thể được API quy định, sau đó mã hóa `true`/`false` |
| Chuỗi | Khoảng trắng, chữ hoa/thường, Unicode tổ hợp/dựng sẵn | Trim/case fold/NFC **chỉ khi** logic tìm kiếm cũng coi chúng tương đương |
| Enum | `"asc"`, `"ASC"`, alias cũ/mới | Validate rồi chuyển về mã enum chuẩn, nhất quán phiên bản |
| Ngày/giờ | Time zone, offset, millis/nanos, ngày lịch | Phân biệt `Instant` với `LocalDate`; thống nhất timezone và độ chính xác |
| Array/list | Lặp, thứ tự, kiểu phần tử | Giữ thứ tự hoặc sort/dedup tùy ngữ nghĩa thật |
| Object/map | Thứ tự key, object lồng nhau, thuộc tính không có | Mã hóa đệ quy và xử lý rạch ròi missing/null/default |

### 4.1. Số: không dùng biểu diễn tùy tiện

Giả sử `page` là số nguyên không âm. Nếu parser chấp nhận cả `page=01` và `page=1`, thì hai chuỗi cùng có giá trị hiệu lực `1`. Sau khi parse và validate, mã hóa cố định thành `int:1`.

Nhưng nếu `productCode` là định danh chuỗi, `"00123"` **khác** `"123"`. Đừng convert định danh sang số vì sẽ làm mất số 0 đầu.

Đối với tiền, tránh xây key từ `double/float` khi nghiệp vụ dùng số thập phân chính xác. Có thể dùng `BigDecimal` đã chuẩn hóa theo quy tắc nghiệp vụ, hoặc một số nguyên đơn vị nhỏ nhất:

~~~text
priceMinorUnits:int:150000
currency:enum:VND
~~~

Phải thống nhất cách xử lý `1.0` và `1.00`: chúng chỉ được coi là tương đương nếu hệ thống cũng coi scale của chúng là không có ý nghĩa. Quy định rõ cách xử lý số âm 0, giá trị không hữu hạn (`NaN`/`Infinity`) và lỗi tràn phạm vi. Tránh chuẩn hóa theo dấu phân cách thập phân của locale máy chủ.

### 4.2. Chuỗi: “trông giống nhau” chưa chắc cùng nghĩa

Nếu API search *thực sự* trim từ khóa, `q=%20ssd%20` và `q=ssd` có thể thành một đầu vào hiệu lực. Nếu tìm kiếm phân biệt chữ hoa/thường, `q=SSD` và `q=ssd` phải được tách.

Unicode có thể biểu diễn cùng một chữ bằng các chuỗi code point khác nhau. Có thể dùng Unicode NFC **nếu** tầng xử lý nguồn cũng có cùng ngữ nghĩa; áp dụng NFC đơn lẻ ở cache khi tầng search không áp dụng sẽ tạo key sai. Tránh tự ý xóa dấu tiếng Việt, đổi chữ hoa/thường, gộp khoảng trắng hoặc chuyển mọi locale về một giá trị.

Với query URL, parse/percent-decode theo đúng một quy tắc được xác định. Một số byte có thể mang ý nghĩa riêng trong URL ký số hoặc đường dẫn; decode/encode nhiều lần hoặc normalize URL thô có thể làm thay đổi tài nguyên.

### 4.3. Thời gian: thời điểm và ngày lịch là hai loại khác nhau

Hai timestamp:

~~~text
2026-12-05T09:00:00+07:00
2026-12-05T02:00:00Z
~~~

chỉ cùng một thời điểm (*Instant*). Nếu nghiệp vụ tra cứu sự kiện theo instant, có thể canonicalize về UTC với precision cố định. Nếu bộ lọc là **ngày lịch theo khu vực**, `2026-12-05` ở Hà Nội và ở California không tự động là cùng một khoảng thời gian.

Không tùy tiện cắt phần milliseconds hoặc làm tròn giờ nếu logic nguồn vẫn phân biệt mức chính xác đó. Với dữ liệu phụ thuộc timezone, timezone hiệu lực phải là một phần của cấu trúc đầu vào.

## 5. Giá trị thiếu, null, rỗng và mặc định

Đây là nguyên nhân phổ biến khiến key thiếu hoặc thừa biến thể. Bốn trạng thái có thể khác nghĩa:

| Đầu vào | Dạng biểu diễn | Có thể hiểu là |
| --- | --- | --- |
| Không truyền `page` | *missing* | Áp dụng default hiện tại |
| `page=null` | Giá trị `null` theo giao thức/schema | Có thể là lỗi, reset, hoặc áp dụng default |
| `page=` | Chuỗi rỗng | Có thể là lỗi parse hoặc một giá trị rỗng hợp lệ |
| `page=0` | Giá trị tường minh | Trang đầu tiên |

**Không được tự giả định** cả bốn trường hợp giống nhau. Ví dụ với JSON PATCH, **không có thuộc tính** thường là “giữ nguyên”, còn `"nickname": null` có thể là “xóa nickname”; canonicalize hai trường hợp thành một sẽ sai.

### 5.1. Chỉ hợp nhất sau khi áp dụng default thực tế

Giả sử hợp đồng của `GET /catalog/search` quy định:

~~~text
page: missing -> 0
size: missing -> 20
inStock: missing -> false
sort: missing -> [relevance:desc]
q: missing -> ""
~~~

Khi đó:

~~~http
GET /catalog/search?q=ssd
GET /catalog/search?inStock=false&size=20&page=0&sort=relevance:desc&q=ssd
~~~

có thể dùng cùng key **nếu** việc áp dụng default ở service tạo ra cùng truy vấn và các điều kiện khác như tenant, locale, quyền truy cập cũng giống nhau.

Một chuỗi rỗng `q=` chỉ được gộp với `q` vắng mặt nếu parser và service định nghĩa rõ chúng tương đương. `null` có thể hoàn toàn không được API cho phép. Đừng “cứ coalesce tất cả về rỗng” chỉ để tiết kiệm key.

### 5.2. Default không phải hằng số bất biến theo thời gian

Giả sử bản phát hành v1 mặc định `size=20`, còn v2 đổi thành `size=50`. Nếu key từ request thiếu `size` được xây từ *raw request* mà không ghi kích thước hiệu lực, cùng một chuỗi key có thể chỉ hai tập kết quả khác nhau qua các bản phát hành.

Giải pháp thường là:

- **Resolve default trước khi sinh key**: key ghi `size=20` hoặc `size=50` của request hiệu lực.
- **Version hóa key schema/logic** khi quy tắc diễn giải, thuật toán tìm kiếm, phép lọc hoặc serialization thay đổi.
- Với default phụ thuộc **tenant, locale, user, thời điểm, cấu hình hoặc feature flag**, đưa biến quyết định vào khóa **hoặc** dùng một revision/invalidation phù hợp; không chỉ lấy default toàn cục.
- Đảm bảo các instance có cùng quy tắc trong giai đoạn triển khai cuốn chiếu (*rolling deployment*), hoặc dùng namespace version tách biệt.

### 5.3. Mặc định theo ngữ cảnh cần phân vùng đúng

Nếu locale mặc định dựa trên `Accept-Language` hoặc lựa chọn tài khoản, cùng URL có thể trả nội dung ngôn ngữ khác nhau. Khi đó key phải phản ánh **locale hiệu lực**, không chỉ locale được ghi tường minh trong query.

Tương tự, tenant được xác định từ authentication context, không được tin nguyên `tenantId` do client tự gửi. Nếu giá phụ thuộc phân hạng khách hàng, “cùng SKU” chưa đủ để chia sẻ cache. **Hash key không thay thế kiểm tra authorization.**

## 6. Canonical representation: mã hóa có cấu trúc để tránh đụng khóa

Sau khi đã có đầu vào hiệu lực, bước cuối cần một serialization **ổn định, xác định, không mơ hồ**. Hai cấu trúc khác nhau không được vô tình thành cùng chuỗi trước khi hash.

### 6.1. Vì sao nối chuỗi đơn giản là nguy hiểm?

~~~text
key = tenant + ":" + filter
~~~

Hai cặp:

~~~text
tenant = "a:b", filter = "c"    -> "a:b:c"
tenant = "a",   filter = "b:c"  -> "a:b:c"
~~~

cho cùng key dù là hai đầu vào khác nhau. Đổi delimiter từ `:` sang `|` chỉ di chuyển vấn đề nếu delimiter có thể xuất hiện trong giá trị. Thêm giá trị rỗng, `null` và array lồng nhau sẽ làm độ mơ hồ tăng nữa.

Các hướng vững hơn:

1. Dùng **format canonical có schema và type tag** cho tất cả trường, bao gồm array length, index và các loại null/missing theo hợp đồng.
2. Dùng **length-prefix** cho byte của trường và giá trị: `length + bytes`, tránh phụ thuộc delimiter.
3. Nếu dùng JSON, đừng mặc nhiên coi việc stringify một object thông thường ở mọi ngôn ngữ là canonical. Cần quy tắc cố định về thứ tự property, number, Unicode, null và array; có thể chọn một chuẩn canonical JSON được cả hai phía tuân thủ.
4. Có thể hash bản canonical bằng SHA-256 để key gọn và tránh đưa chuỗi dài vào cache. **Phải sửa lỗi canonicalization trước khi hash**; hash không cứu được hai đầu vào khác nhau đã bị serialize trùng.

Phân biệt hai khái niệm:

- **Semantic collision:** hai yêu cầu khác nghĩa bị chuẩn hóa thành một bản canonical. Đây là lỗi thiết kế logic.
- **Hash collision:** hai bản canonical khác nhau tình cờ cho cùng digest. Với digest mật mã đủ dài, xác suất này rất thấp nhưng không tuyệt đối bằng 0.

### 6.2. Một cấu trúc chuẩn mẫu

Sau parse và áp dụng default, nội dung logic có thể là:

~~~json
{
  "schema": "catalog-search-key-v3",
  "scope": {
    "tenant": "42",
    "locale": "vi-VN",
    "priceTier": "retail"
  },
  "query": "ssd",
  "page": 0,
  "size": 20,
  "inStock": false,
  "brands": ["A", "B"],
  "sort": [
    {"field": "price", "direction": "asc"},
    {"field": "rating", "direction": "desc"}
  ]
}
~~~

Trong ví dụ này:

- Các thuộc tính object được mã hóa theo thứ tự cố định hoặc canonical encoding thống nhất.
- `brands` là set nên được sắp xếp trước; `sort` là list ưu tiên nên **giữ thứ tự**.
- `page` và `size` là integer; `inStock` là boolean. Không serialize tất cả thành chuỗi nhập từ URL.
- `scope` thể hiện các yếu tố làm thay đổi kết quả và quyền dùng chung bản sao.
- `schema` là phiên bản của **quy tắc key**, không phải TTL hay thời gian hiện tại.

Key thực tế có thể là:

~~~text
catalog:search:v3:<sha256-of-canonical-bytes>
~~~

Chuỗi trong dấu nhọn là ký hiệu giải thích, không phải digest thật. Nếu nhiều nền tảng cùng gọi Redis, họ phải thống nhất **chính xác canonical bytes và cách hash**; chỉ thống nhất tên trường là chưa đủ.

## 7. Ví dụ Java: tạo key ổn định cho một phép tìm kiếm

Ví dụ dưới đây dùng Java 17+. Nó nhận một **`EffectiveSearch` đã được validate và resolve default**. Code chỉ xử lý bước mã hóa key, vì parser và hợp đồng nghiệp vụ cần được xây riêng cho từng API.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.TreeSet;

record SortRule(String field, String direction) {}

record EffectiveSearch(
    String tenantId, String locale, String priceTier, String query,
    int page, int size, boolean inStock,
    List<String> brandIds, List<SortRule> sort
) {}

final class CacheKeys {
    private CacheKeys() {}

    static String forCatalogSearch(EffectiveSearch x) {
        // Contract: x is non-null, validated, defaults already resolved;
        // tenant, locale, query, enum values and strings already normalized.
        try {
            MessageDigest d = MessageDigest.getInstance("SHA-256");
            part(d, "schema", "catalog-search-key-v3");
            part(d, "tenant:string", x.tenantId());
            part(d, "locale:string", x.locale());
            part(d, "priceTier:enum", x.priceTier());
            part(d, "query:string", x.query());
            part(d, "page:int", Integer.toString(x.page()));
            part(d, "size:int", Integer.toString(x.size()));
            part(d, "inStock:bool", Boolean.toString(x.inStock()));

            // brands are a SET by this endpoint's business contract.
            List<String> brands =
                List.copyOf(new TreeSet<>(x.brandIds()));
            part(d, "brandCount:int", Integer.toString(brands.size()));
            for (int i = 0; i < brands.size(); i++) {
                part(d, "brand[" + i + "]:string", brands.get(i));
            }

            // sort is an ORDERED list; preserve each position.
            part(d, "sortCount:int", Integer.toString(x.sort().size()));
            for (int i = 0; i < x.sort().size(); i++) {
                SortRule rule = x.sort().get(i);
                part(d, "sort[" + i + "].field:enum", rule.field());
                part(d, "sort[" + i + "].direction:enum", rule.direction());
            }
            return "catalog:search:v3:" +
                HexFormat.of().formatHex(d.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private static void part(MessageDigest d, String name, String value) {
        bytes(d, name);
        bytes(d, value);
    }

    private static void bytes(MessageDigest d, String text) {
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        // 32-bit signed length, big-endian, followed by exact UTF-8 bytes.
        d.update(ByteBuffer.allocate(4).putInt(utf8.length).array());
        d.update(utf8);
    }
}
~~~

**Điểm cần hiểu trong ví dụ:**

1. `EffectiveSearch` phản ánh **tham số hiệu lực**, không phải `Map<String,String>` tùy thứ tự từ HTTP request.
2. Tên trường mang **type tag** (`:int`, `:bool`, `:string`, `:enum`); mỗi tên và giá trị được mã hóa bằng độ dài byte UTF-8 rồi nội dung. Điều này loại bỏ nhầm lẫn do delimiter và giữ ranh giới dữ liệu.
3. `TreeSet` dùng cho `brandIds` vì hợp đồng quy định đó là tập hợp. Chỉ sử dụng khi các ID đã được chuẩn hóa, không có `null` và so sánh tự nhiên đúng theo quy tắc đã chọn.
4. `sort` được mã hóa theo vị trí; đổi thứ tự thay đổi digest.
5. `tenantId`, `locale` và `priceTier` nằm trong digest. Trong hệ thống thật, cần thêm mọi chiều còn tác động đến kết quả như phân quyền, thị trường, feature/config revision; việc chọn các chiều này là quyết định nghiệp vụ.
6. Code không kiểm tra độ dài quá lớn hoặc giá trị không hợp lệ vì chúng phải bị từ chối ở validation trước đó. Hãy giới hạn kích thước request, số phần tử và độ dài trường để bảo vệ tài nguyên.

Vì digest không cho người vận hành nhìn ra nguồn gốc key, nên ghi metrics theo **loại cache**, schema version, tenant/segment đã ẩn danh khi cần; không log toàn bộ dữ liệu nhạy cảm. Hash thường không phải một cơ chế bảo mật dữ liệu có entropy thấp, vì đầu vào có thể đoán được.

## 8. Nối key generator với Caffeine, Redis và Spring Cache

### 8.1. Caffeine và Redis: cùng quy tắc, nơi lưu khác nhau

~~~java
String key = CacheKeys.forCatalogSearch(effectiveSearch);

// L1 Caffeine: key được sử dụng trong một JVM.
ProductSearchResult local = caffeineCache.getIfPresent(key);

// L2 Redis: ứng dụng khác có thể dùng lại cùng key.
// redisTemplate.opsForValue().get(key);  // minh họa API
~~~

Một function sinh key có thể tái sử dụng ở cả L1 và L2. Nhưng **dùng cùng key không tự bảo đảm độ mới**: khi DB thay đổi, cả Caffeine của từng instance và Redis phải theo cơ chế TTL/invalidation đã thiết kế. Nếu Redis bị evict mà Caffeine vẫn giữ bản cũ, Caffeine có thể tiếp tục trả bản đó đến khi bản local hết hạn hoặc được evict.

Thêm hai cache managers cũng không tự tạo một cache L1 → L2. Nếu triển khai chuỗi nhiều tầng, cần viết/kiểm thử luồng lookup, điền cache, thời gian sống, event invalidation và fallback riêng.

### 8.2. Spring Cache: chỉ dùng key generator sau khi resolve default

Trong Spring Cache, có thể cung cấp một bean `KeyGenerator` tùy chỉnh:

~~~java
@Configuration
@EnableCaching
class CachingConfig {
    @Bean("catalogSearchKeyGenerator")
    KeyGenerator catalogSearchKeyGenerator() {
        return (target, method, params) ->
            CacheKeys.forCatalogSearch((EffectiveSearch) params[0]);
    }
}

@Service
class CatalogSearchService {
    @Cacheable(
        cacheNames = "catalogSearch",
        keyGenerator = "catalogSearchKeyGenerator"
    )
    public ProductSearchResult search(EffectiveSearch effectiveSearch) {
        // Compute result from the source of truth on cache miss.
        return fetchFromDatabase(effectiveSearch);
    }
}
~~~

Đoạn mã rút gọn, giả định đã có `ProductSearchResult` và `fetchFromDatabase`. Import Spring tương ứng và cấu hình `CacheManager` theo provider thực tế. `EffectiveSearch` cần được xây trước khi gọi `search(...)`; nếu để method tự áp dụng default **bên trong body** sau khi Spring Cache đã tính key, generator sẽ chưa nhìn thấy giá trị hiệu lực.

Lưu ý thêm:

- `@Cacheable` thông qua Spring proxy; gọi trực tiếp method cùng bean (*self-invocation*) thường bỏ qua interception.
- Khi một bean có nhiều method dùng chung generator, phải định nghĩa hợp đồng tham số hoặc phân biệt method; đoạn generator trên **chỉ dùng cho method có tham số đầu tiên là `EffectiveSearch`**.
- `cacheNames` là namespace logic; nếu dùng nhiều method, kiểu kết quả hoặc phiên bản schema khác nhau mà chia sẻ namespace, phải đảm bảo key phân vùng đầy đủ.
- `@CacheEvict`, thời điểm commit DB, TTL và serialization value cần được thiết kế thống nhất với key. Ghi dữ liệu nguồn rồi xóa cache vẫn có thể gặp race với request miss đang đọc giá trị cũ.

## 9. Bảng đối chiếu các tình huống phải cùng hoặc khác key

Giả định theo hợp đồng API ví dụ: `page` mặc định `0`, `size` mặc định `20`, `inStock` mặc định `false`, `sort` mặc định `relevance:desc`, `q` được trim, `brands` là set mã đã chuẩn hóa, còn `sort` là list có thứ tự.

| Yêu cầu A | Yêu cầu B | Cùng key? | Lý do |
| --- | --- | --- | --- |
| `?q=ssd&page=0` | `?page=0&q=ssd` | **Có** | Thứ tự trường query độc lập |
| `?q=ssd` | `?q=ssd&size=20&page=0&inStock=false` | **Có** | Default hiệu lực giống nhau |
| `?brand=B&brand=A` | `?brand=A&brand=B&brand=A` | **Có** | `brand` là tập hợp, bỏ trùng hợp lệ |
| `?sort=price:asc&sort=rating:desc` | `?sort=rating:desc&sort=price:asc` | **Không** | Thứ tự ưu tiên sắp xếp khác |
| `?page=1` | `?page=01` | **Có**, nếu parser chấp nhận `01` | Cùng integer hiệu lực `1` |
| `?q=%20ssd%20` | `?q=ssd` | **Có** | API ví dụ trim `q` |
| `?q=SSD` | `?q=ssd` | **Tùy** | Chỉ gộp nếu tìm kiếm thực sự không phân biệt chữ hoa/thường |
| `?minPrice=0` | Không có `minPrice` | **Tùy** | Không gộp nếu “không lọc giá” khác “giá ≥ 0” |
| Tenant A, cùng query | Tenant B, cùng query | **Không** | Phạm vi dữ liệu độc lập |
| Cùng request trước/sau khi sửa cách diễn giải `sort` | Cùng raw URL | **Phải tách theo revision/version phù hợp** | Logic khác, cache cũ có thể không còn đúng |

Không nên tạo key với tất cả trường “cho chắc” nếu trường không làm thay đổi kết quả; làm như vậy tăng cardinality và giảm hit ratio. Nhưng **nếu chưa chứng minh được hai giá trị tương đương**, ưu tiên giữ khác key đến khi có hợp đồng rõ ràng.

## 10. Kiểm thử tính chuẩn và không đồng nhất sai

Một bộ unit test cho key generator phải kiểm tra cả hai hướng:

- **Equivalent inputs → same key:** đổi thứ tự query độc lập, viết default tường minh so với bỏ qua, đổi thứ tự set, định dạng integer hợp lệ theo parser.
- **Different semantics → different key:** đổi tenant, role/segment khi ảnh hưởng kết quả, thay thứ tự sort, đổi page, đổi schema version, thay giá trị có nghĩa.

Ví dụ pseudocode cho test:

~~~java
// normalizeRequest() must use the SAME parser and default rules as production.
assertEquals(
    key(normalizeRequest("?brand=B&brand=A&page=0")),
    key(normalizeRequest("?brand=A&brand=B&brand=A"))
);

assertNotEquals(
    key(normalizeRequest("?sort=price:asc&sort=rating:desc")),
    key(normalizeRequest("?sort=rating:desc&sort=price:asc"))
);

assertNotEquals(
    key(normalizeRequest("?page=1", tenantA)),
    key(normalizeRequest("?page=1", tenantB))
);
~~~

Đây là minh họa tên hàm ở mức thiết kế, không phải test Java chạy ngay. Nên bổ sung những trường hợp có thể phá hợp đồng:

1. **Missing/null/empty/default:** kiểm tra cả các trường hợp bị từ chối, không chỉ các input hợp lệ.
2. **Kiểu dữ liệu:** `"01"`, số cực đại/cực tiểu, thập phân, dấu âm, boolean alias, chuỗi Unicode có tổ hợp và dựng sẵn, locale/timezone.
3. **Collection lồng nhau:** set đổi thứ tự mà key ổn định; list có thứ tự đổi vị trí mà key khác; số lượng phần tử lớn, giá trị có dấu `:`, `|`, Unicode và chuỗi rỗng.
4. **Property-based testing:** tạo nhiều phép hoán vị/biến thể của cùng bộ lọc; khẳng định key bất biến với phép biến đổi được phép.
5. **Cross-language golden vectors:** với cùng cấu trúc chuẩn, Java/Go/Node.js tạo cùng byte và digest; lưu các vector cố định để phát hiện khác biệt UTF-8, số, date, enum hoặc canonical JSON.
6. **Integration:** gọi qua Spring proxy thật, kiểm tra Caffeine/Redis hit, kiểm tra hành vi cập nhật, TTL và cache miss; không suy đoán chỉ từ unit test key.

**Không dựa vào “key khác nhau trong vài test” làm chứng minh không bao giờ collision.** Với hệ thống có tính đúng đắn cao, bảo vệ bằng schema typed, validation, serialization không mơ hồ, cách ly quyền và các test bất biến trên logic nghiệp vụ.

## 11. Vận hành: chuẩn hóa đúng nhưng cache vẫn có thể kém hiệu quả

Chuẩn hóa giúp tăng hit ratio bằng cách gộp những request tương đương, nhưng có thể làm hại hệ thống nếu canonicalization tốn nhiều CPU hoặc key vẫn có cardinality khổng lồ.

Theo dõi ít nhất:

| Chỉ số | Điều cần tìm |
| --- | --- |
| Hit/miss ratio theo cache, key schema và endpoint | Các biến thể đầu vào vô ích có khiến một kết quả bị chia thành nhiều key? |
| Số key và phân bố cardinality theo tenant/locale/segment | Có đang thêm chiều không cần thiết hoặc người dùng riêng lẻ vào key? |
| p50/p95/p99 lookup và thời gian sinh key | Chi phí parse/normalize/hash có ăn mất lợi ích cache? |
| Redis memory/eviction; Caffeine estimated size, eviction/heap | Có cần giới hạn số tổ hợp, value size hoặc TTL? |
| Database QPS và thời gian truy vấn khi cache miss | Hit ratio tăng có thực sự giảm tải nguồn dữ liệu? |
| Tỷ lệ invalidation/stale/error | Có trường nào làm thay đổi kết quả nhưng chưa nằm trong key hoặc luồng evict? |

### Thay đổi canonicalization trong sản xuất

Nếu v2 mã hóa `brands` theo thứ tự request còn v3 coi `brands` là set, triển khai code mới dùng chung Redis với code cũ có thể gây miss bất thường hoặc tái sử dụng không đúng. Cách rollout dễ kiểm soát là đổi namespace từ `catalog:search:v2` sang `catalog:search:v3`, quan sát hit ratio và cold miss, để các key cũ hết TTL hoặc xóa theo kế hoạch.

Nếu dùng một nguồn key cho nhiều lớp, cần đồng bộ việc triển khai sang Caffeine, Redis và Spring Cache. Khi version tăng, key cũ không tự biến mất và vẫn chiếm bộ nhớ cho tới lúc hết hạn hoặc được loại. Với dữ liệu thay đổi, vẫn cần invalidation theo nguồn chân lý; canonicalization **không thay thế TTL, eviction, chống cache stampede hay cơ chế nhất quán**.

Key có chứa dữ liệu scope nhạy cảm nên được bảo vệ khỏi log/debug tùy tiện. Không đưa access token, email, số thẻ hoặc dữ liệu riêng tư vào tên key nếu không cần; key hash không tự làm cho dữ liệu an toàn. Việc cache kết quả phải tiếp tục kiểm tra authorization trên mọi đường truy cập.

## 12. Bài thực hành: thiết kế một bộ chuẩn hóa có kiểm chứng

Một hệ thống tìm kiếm vé có đầu vào:

~~~text
tenantId, origin, destination, departureDate, timezone,
passengers, cabinClass, sort, currency, page, pageSize
~~~

Yêu cầu giả định:

- `origin` và `destination` là mã sân bay phân biệt rõ ràng; không tự bỏ số 0 nếu mã có số.
- `departureDate` là **ngày địa phương** tại vùng bay đi, không phải `Instant` UTC.
- `passengers` là danh sách khách có loại vé và độ tuổi; hệ thống phải xác định thứ tự khách có ảnh hưởng giá hay không.
- `sort` gồm nhiều tiêu chí ưu tiên theo thứ tự.
- `pageSize` mặc định `25`; `currency` mặc định theo lựa chọn tài khoản.
- `tenantId` được lấy từ phiên đăng nhập đã xác thực.

Hãy làm lần lượt:

1. Viết schema kiểu dữ liệu và **ngữ nghĩa** cho từng trường, đặc biệt là các danh sách.
2. Quy định cách parse, các giá trị bị từ chối, cách resolve default và ngữ cảnh cần đưa vào key.
3. Xây `EffectiveSearch`, sau đó mã hóa theo thứ tự cố định, có phiên bản schema và ranh giới giá trị rõ ràng.
4. Viết ba cặp request **phải cùng key** và ba cặp **phải khác key**, giải thích bằng kết quả nghiệp vụ.
5. Tích hợp key đó vào một lớp cache, thử miss/hit, thay đổi default và triển khai phiên bản mới; đo hit ratio, p95/p99 và QPS nguồn.

**Câu hỏi tự kiểm tra:** Nếu hai request khác raw URL nhưng cùng tham số hiệu lực, khi nào chúng còn phải tách key? Nếu đổi default từ `pageSize=25` sang `pageSize=50`, thành phần nào trong key cần đổi? Nếu Spring Cache tính key *trước khi* service resolve default, điều gì có thể sai?

Bạn hoàn thành bài khi có thể giải thích **vì sao hai đầu vào được hoặc không được chia sẻ một bản sao cache**, triển khai được canonical representation có thể kiểm chứng và giữ quy tắc đó thống nhất giữa các lớp cache. Đây là nền tảng để thiết kế cache key có độ chính xác cao, kiểm soát TTL/invalidation, tránh tải thừa và đo hiệu quả vận hành cho **DATA_CACHING**.
