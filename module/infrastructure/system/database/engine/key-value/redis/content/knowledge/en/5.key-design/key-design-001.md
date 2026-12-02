# Quy ước đặt tên khóa và phân chia không gian tên trong Redis

## 1. Vì sao cần thiết kế tên khóa?

Redis lưu dữ liệu theo cặp **key–value**. Key có thể trỏ tới String, Hash, List, Set, Sorted Set, Stream hoặc các kiểu dữ liệu khác; với mỗi key, Redis chỉ lưu **một giá trị thuộc một kiểu tại một thời điểm**. Khi ứng dụng phát triển, hàng triệu key có thể cùng tồn tại. Nếu đặt tên tùy hứng, hai tính năng dễ ghi đè dữ liệu của nhau, việc điều tra lỗi trở nên khó khăn và thao tác dọn dẹp có thể ảnh hưởng ngoài phạm vi dự kiến.

Ví dụ, một ứng dụng thương mại điện tử có cache sản phẩm, giỏ hàng, phiên đăng nhập và giới hạn tốc độ đăng nhập. Các key `123`, `user42` hay `data` không thể hiện ai sở hữu hoặc dữ liệu phục vụ việc gì. Một quy ước tên có cấu trúc sẽ làm rõ:

- **Phạm vi sở hữu:** môi trường, dịch vụ, tenant (nếu có) và tính năng.
- **Đối tượng:** sản phẩm, người dùng, đơn hàng hay phiên làm việc được tham chiếu.
- **Mục đích:** chi tiết sản phẩm, mục giỏ hàng, bộ đếm, khóa đồng bộ hay luồng sự kiện.
- **Vòng đời:** dữ liệu được lưu lâu dài, có thời hạn (TTL) hay cần di trú khi đổi cấu trúc.

Mục tiêu của bài là tự thiết kế được tên key nhất quán, tách namespace theo phạm vi nghiệp vụ, tránh va chạm và hiểu ảnh hưởng của cách đặt tên đến vận hành Redis, bao gồm Redis Cluster và ứng dụng Java.

## 2. Namespace trong Redis là quy ước logic

Redis có một **không gian key phẳng** trong từng database. Dấu hai chấm (`:`) không tạo thư mục, bảng hay namespace vật lý; đó chỉ là một ký tự trong tên key. Chẳng hạn:

```text
prod:shop:catalog:product:p104:detail
prod:shop:catalog:product:p105:detail
prod:shop:cart:t_t7:u42:items
prod:shop:auth:session:s_a83f
```

Mọi dòng trên vẫn là một key độc lập. Nhờ quy ước prefix, người đọc có thể nhận ra nhóm `prod:shop:catalog:*` là dữ liệu catalog của dịch vụ `shop` trong môi trường `prod`. Redis không tự hiểu `catalog`, không tự phân quyền và không tự đặt TTL cho tất cả key cùng prefix.

**Phân biệt ba cơ chế dễ nhầm lẫn:**

| Cơ chế | Ý nghĩa | Giới hạn cần nhớ |
| --- | --- | --- |
| Prefix trong tên key | Gom nhóm logic, hỗ trợ đặt quy ước, tìm kiếm và áp dụng chính sách ở phía ứng dụng | Không tạo cách ly bộ nhớ hoặc quyền truy cập một cách tự động |
| Redis logical database (`SELECT 0`, `SELECT 1`, …) | Các không gian key tách nhau trong một Redis standalone nếu cấu hình cho phép | Không phải ranh giới bảo mật hoặc tài nguyên độc lập; Redis Cluster chỉ hỗ trợ database 0 |
| Instance/cluster riêng | Tách tài nguyên, cấu hình, khả năng vận hành và có thể tách quyền truy cập ở mức hạ tầng | Tốn chi phí vận hành hơn; phù hợp khi cần cách ly mạnh |

Với dữ liệu production quan trọng, namespace nên đi kèm kiểm soát quyền tại ứng dụng/Redis ACL và phương án cách ly hạ tầng phù hợp. Chỉ thêm prefix `prod:` không bảo vệ dữ liệu production khỏi một client có quyền ghi toàn bộ Redis.

## 3. Xây dựng một ngữ pháp tên key chung

Một mẫu tham khảo:

```text
<environment>:<service>:<domain>:<resource>:<id>[:<purpose>][:vN]
```

Các phần trong ngoặc nhọn góc là **chỗ giữ chỗ**, không phải ký tự phải nhập vào tên key. Không phải tính năng nào cũng cần đầy đủ mọi phần: giỏ hàng có thể có tenant và user ID; bộ đếm rate limit có thể có loại hành động và định danh actor; Stream có thể chỉ cần tên luồng. Điều quan trọng là mọi nhóm key có **một mẫu đã thống nhất** và sử dụng nhất quán.

| Thành phần | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| `environment` | Key thuộc môi trường nào? | `dev`, `staging`, `prod` |
| `service` | Dịch vụ nào sở hữu và chịu trách nhiệm? | `shop`, `payment` |
| `domain` | Key phục vụ lĩnh vực/tính năng nào? | `catalog`, `cart`, `auth` |
| `resource` | Key mô tả loại thực thể nào? | `product`, `session`, `order` |
| `id` | Bản ghi cụ thể nào? | `p104`, `o983`, `s_a83f` |
| `purpose` | Biến thể dữ liệu gì của thực thể? | `detail`, `items`, `meta`, `count` |
| `vN` (tùy chọn) | Phiên bản định dạng dữ liệu nào? | `v1`, `v2` |

### Quy ước ký tự và độ dài

1. Dùng **chữ thường, ASCII** cho các thành phần cố định như `prod`, `shop`, `cart`, `items`. Chọn một kiểu duy nhất cho tên nhiều từ, chẳng hạn `rate-limit`, rồi áp dụng đồng nhất.
2. Dùng dấu `:` làm ranh giới giữa các thành phần. Đối với ID động, không cho nhập trực tiếp dấu `:` hoặc phải mã hóa theo quy tắc có thể giải mã; tránh làm hỏng cách tách tên.
3. Giữ tên **đủ diễn đạt nhưng không dài vô ích**. Tên key chiếm bộ nhớ ở mỗi bản ghi; thêm 20 byte vào một triệu key tương đương ít nhất 20 MB cho phần chuỗi tên tăng thêm, chưa tính overhead của Redis và bộ cấp phát.
4. Quy định cách chuẩn hóa ID ngay từ đầu. Redis phân biệt `User42` với `user42`. Không chuyển chữ hoa/thường tùy tiện với mã định danh mà hệ thống nguồn coi là phân biệt.
5. Tránh đưa email, số điện thoại, token xác thực, mật khẩu, dữ liệu người dùng dạng thô vào tên key. Tên key có thể xuất hiện trong log, công cụ quản trị, bản sao lưu và kết quả quét. Dùng ID nội bộ không nhạy cảm hoặc định danh đã xử lý thích hợp; với dữ liệu ít entropy như IP, băm SHA-256 thuần không mặc nhiên bảo đảm ẩn danh.
6. Với ID do người dùng cung cấp, xác thực hoặc mã hóa thành phần trước khi ghép tên. Các ký tự `*`, `?`, `[`, `]` có ý nghĩa trong mẫu quét; `{` và `}` còn liên quan đến Redis Cluster hash tags.

Redis cho phép key dạng nhị phân, nhưng tên có cấu trúc và đọc được thường tốt hơn cho ứng dụng nghiệp vụ. Đừng mã hóa payload dài hoặc nội dung JSON vào key.

## 4. Phân chia namespace theo trách nhiệm

Giả sử hệ thống `shop` có những nhóm dữ liệu sau:

| Nhóm và mẫu key | Kiểu Redis điển hình | Ý nghĩa và vòng đời |
| --- | --- | --- |
| `prod:shop:catalog:product:p104:detail` | String lưu JSON/chuỗi | Cache thông tin sản phẩm; có thể TTL vài phút |
| `prod:shop:cart:t_t7:u42:items` | Hash | Các mục hàng trong giỏ của user `u42` thuộc tenant `t7` |
| `prod:shop:auth:session:s_a83f` | String hoặc Hash | Trạng thái phiên theo ID ngẫu nhiên, không chứa token bí mật trong tên |
| `prod:shop:rate-limit:login:actor:a91c` | String (counter) | Số lần thử đăng nhập trong một cửa sổ thời gian |
| `prod:shop:ranking:weekly:2026w48` | Sorted Set | Bảng xếp hạng theo tuần |
| `prod:shop:events:order-created` | Stream | Luồng sự kiện đơn hàng; cần chính sách retention/trim |
| `prod:shop:lock:order:o983:confirm` | String | Key khóa đồng bộ có TTL và quy trình sở hữu/giải phóng phù hợp |

Các TTL trong bảng là **gợi ý theo loại dữ liệu**, không phải mặc định mà Redis tự suy ra từ tên. Dữ liệu tồn tại vĩnh viễn hay có thời hạn phải được quyết định dựa trên nghiệp vụ, tính đúng đắn và nguồn dữ liệu gốc.

### Cấp service và cấp domain

Nên giao **một service chịu trách nhiệm chính** cho từng prefix. Ví dụ, `prod:shop:*` thuộc dịch vụ Shop; `prod:payment:*` thuộc Payment. Nếu hai service dùng chung Redis, cả hai vẫn không nên tùy ý ghi lên namespace của nhau. Việc chia sẻ key cần một hợp đồng dữ liệu rõ ràng và quyền truy cập thích hợp.

Trong service, nhóm theo **khái niệm nghiệp vụ** (`catalog`, `cart`, `auth`) hoặc một quy tắc cache đã được chuẩn hóa. Tránh tạo các tên tùy tiện như `temp1`, `user-data`, `mycache` chỉ để ứng dụng chạy được trước mắt. Khi thay đổi kiểu Redis của một giá trị, không nhất thiết phải đổi tên từ `:hash` sang `:string`; tên nên thể hiện chức năng, còn kiểu lưu trữ là một phần của hợp đồng dữ liệu.

### Cấp tenant trong hệ thống đa thuê bao

Nếu nhiều tenant dùng chung Redis, chèn tenant ID vào mọi nhóm key chứa dữ liệu riêng theo tenant:

```text
prod:shop:cart:t_t7:u42:items
prod:shop:cart:t_t9:u42:items
prod:shop:catalog:t_t7:product:p104:detail
prod:shop:catalog:t_t9:product:p104:detail
```

Hai tenant có thể cùng dùng ID người dùng `u42` hoặc sản phẩm `p104` nhưng key vẫn khác nhau. Tenant ID phải đến từ ngữ cảnh xác thực/ủy quyền đã được kiểm tra, không đơn thuần tin vào tham số client truyền lên. Prefix theo tenant hỗ trợ tránh nhầm dữ liệu; nó **không thay thế** việc kiểm tra quyền ở lớp ứng dụng hoặc cách ly Redis khi yêu cầu bảo mật cao.

Một số dữ liệu thực sự dùng chung toàn hệ thống, ví dụ danh mục cấu hình công khai, có thể có namespace riêng như `prod:shop:shared:...`, nhưng cần định nghĩa rõ phạm vi được dùng chung.

## 5. Tránh va chạm và đặt tên cho nhiều giá trị của cùng thực thể

Một key Redis không thể đồng thời đóng vai trò Hash chứa chi tiết đơn hàng và String chứa tổng tiền của đơn hàng. Ví dụ thiếu rõ ràng:

```text
prod:shop:order:o983
```

Nhóm A dùng key này với `HSET`, nhóm B gọi `SET` lên cùng tên sẽ thay giá trị, phá vỡ giả định về kiểu và nội dung của nhóm A. Các lệnh đọc tiếp theo có thể nhận lỗi `WRONGTYPE` hoặc dữ liệu sai.

Hãy tách vai trò:

```text
prod:shop:order:o983:detail
prod:shop:order:o983:total
prod:shop:order:o983:status
```

Nếu toàn bộ trường luôn được đọc/ghi như một đơn vị, một Hash `...:detail` với nhiều field có thể phù hợp hơn nhiều key nhỏ. Không tách chỉ vì có nhiều thuộc tính: số lượng key, khả năng đọc/ghi nguyên tử, kích thước dữ liệu và chính sách TTL cần cùng được cân nhắc.

### Tên theo thực thể hay theo truy vấn?

Đặt tên `...:product:p104:detail` cho phép truy cập trực tiếp khi biết product ID. Redis không có cơ chế truy vấn tùy ý theo từng thành phần tên key. Khi cần tìm tất cả sản phẩm của một category trong đường xử lý chính, hãy cân nhắc duy trì một Set/Sorted Set hoặc cấu trúc index phù hợp, thay vì thường xuyên quét toàn bộ prefix `...:product:*`.

Đối với cache được xác định bằng nhiều tham số, hãy chỉ dùng các thành phần đã được chuẩn hóa. Ví dụ `prod:shop:catalog:search:q_6d3e:v2` có thể biểu diễn cache của một bộ tham số truy vấn được canonicalize rồi tạo digest; nên tài liệu hóa cách sinh digest và tránh coi digest là một cơ chế ẩn danh mặc định.

## 6. Namespace, TTL và chính sách vòng đời

Redis cấp TTL **cho từng key**, không có lệnh gán TTL hàng loạt cho cả một prefix như một thư mục. Cùng namespace có thể chứa các key với tuổi thọ khác nhau; ứng dụng phải đặt TTL khi tạo/cập nhật theo chính sách của dữ liệu.

| Dữ liệu | Ví dụ chính sách | Điều cần kiểm soát |
| --- | --- | --- |
| Cache sản phẩm | Hết hạn sau vài phút; ví dụ `EX 300` | Dữ liệu gốc là nguồn sự thật, cần xử lý invalidation |
| Session | Hết hạn theo thời gian phiên; ví dụ 30 phút | Gia hạn và thu hồi phiên phải theo thiết kế xác thực |
| Rate limit | TTL theo cửa sổ, ví dụ 60 giây | Tính nguyên tử khi tăng counter và khởi tạo hạn sử dụng |
| Khóa đồng bộ | TTL ngắn, theo thời gian thao tác thực tế | Cần token sở hữu và giải phóng an toàn; TTL chỉ là một phần cơ chế |
| Stream sự kiện | Giới hạn độ dài/retention bằng chính sách trim | TTL của cả key khác với việc xóa các entry cũ |
| Index hoặc dữ liệu cần lưu lâu | Có thể không đặt TTL | Phải có chiến lược cập nhật/xóa theo nghiệp vụ |

Ví dụ thao tác tại Redis CLI:

```redis
SET prod:shop:catalog:product:p104:detail '{"id":"p104","name":"Áo thun"}' EX 300
TYPE prod:shop:catalog:product:p104:detail
TTL prod:shop:catalog:product:p104:detail
```

`TTL` trả về số giây còn lại; `-1` nghĩa là key tồn tại nhưng không có hạn sử dụng, `-2` nghĩa là key không tồn tại. Lệnh `SET` thông thường có thể xóa TTL cũ nếu ghi đè mà không chỉ định tùy chọn bảo toàn TTL phù hợp, nên logic cập nhật phải được kiểm tra theo từng trường hợp.

**Không đưa thời gian hết hạn trực tiếp vào tên key** nếu không có lý do về nghiệp vụ. Chẳng hạn `cache:product:p104:expires_at_...` khiến việc tìm key trở nên khó và không thay thế được TTL. Ngược lại, `ranking:weekly:2026w48` là hợp lý vì tuần là một phần định danh của bảng xếp hạng.

## 7. Redis Cluster: hash tags và chọn slot có chủ đích

Redis Cluster phân bổ key theo **hash slot**, không dựa vào phần prefix ngăn bởi dấu `:`. Hai key cùng tiền tố `prod:shop:cart:` vẫn có thể nằm ở hai slot khác nhau. Một số lệnh đa key hoặc giao dịch đòi hỏi các key liên quan cùng hash slot; nếu không, có thể nhận lỗi `CROSSSLOT`.

Redis Cluster hỗ trợ **hash tag**: khi key chứa cặp ngoặc nhọn hợp lệ với nội dung không rỗng, phần bên trong `{...}` được dùng để tính slot. Ví dụ hai key:

```text
prod:shop:cart:t_t7:{t7|u42}:items
prod:shop:cart:t_t7:{t7|u42}:meta
```

đều có hash tag `t7|u42`, vì thế cùng slot. Dù `items` và `meta` là các Hash riêng, thao tác đa key hỗ trợ cùng slot như:

```redis
EXISTS prod:shop:cart:t_t7:{t7|u42}:items prod:shop:cart:t_t7:{t7|u42}:meta
```

có thể thực hiện theo yêu cầu cùng slot của Cluster. Với dữ liệu String, hai key có cùng hash tag cũng có thể được dùng trong lệnh như `MGET`. Hash tag **không làm các key thành một đối tượng, không tự bảo đảm nguyên tử cho chuỗi thao tác riêng lẻ** và không thay thế thiết kế transaction/script khi cần.

**Nguyên tắc chọn hash tag:**

- Chỉ nhóm những key thực sự cần thao tác đa key trên cùng slot, ví dụ các key của một giỏ hàng cụ thể.
- Nên đưa đủ định danh để tránh gom quá nhiều đối tượng: `{t7|u42}` tốt hơn `{t7}` nếu mỗi giỏ hàng độc lập. Dùng duy nhất `{t7}` sẽ đẩy mọi key của tenant `t7` vào cùng một slot, dễ gây lệch phân phối và điểm nóng.
- Không đặt `{prod}` hoặc `{shop}` lên tất cả key của ứng dụng; việc này gần như vô hiệu hóa phân phối ngang của Cluster.
- Chuẩn hóa dấu ngoặc nhọn trong ID động. Một key có nhiều cặp ngoặc hoặc ngoặc rỗng có thể dẫn đến cách chọn tag ngoài dự kiến.
- Đừng tối ưu slot chỉ vì các key có cùng prefix. Nhiều lệnh chỉ cần một key; mặc định để Cluster tự phân phối là hợp lý.

Hash tag là công cụ tối ưu **phân bố và tính hợp lệ của thao tác đa key**; chính sách đặt prefix để tổ chức namespace vẫn cần được thiết kế riêng.

## 8. Áp dụng quy ước trong ứng dụng Java

Không nên ghép key bằng các chuỗi rải rác ở controller, service và job. Một lớp tạo key dùng chung giúp phát hiện ID sai định dạng sớm và bảo đảm cùng một thực thể luôn có cùng cách đặt tên.

Ví dụ dưới đây dùng Java tiêu chuẩn. Các ID đầu vào được yêu cầu là token chữ thường, số, gạch dưới hoặc gạch nối, độ dài từ 1 đến 64; nếu ID nguồn có dạng khác, hãy chuẩn hóa/mã hóa bằng quy tắc thống nhất trước khi gọi:

```java
import java.util.regex.Pattern;

public final class RedisKeys {
    private static final Pattern SEGMENT =
            Pattern.compile("[a-z0-9_-]{1,64}");

    private final String prefix;

    public RedisKeys(String environment, String service) {
        this.prefix = segment(environment) + ":" + segment(service);
    }

    public String cartItems(String tenantId, String userId) {
        return cartKey(tenantId, userId, "items");
    }

    public String cartMeta(String tenantId, String userId) {
        return cartKey(tenantId, userId, "meta");
    }

    public String productDetail(String productId) {
        return prefix + ":catalog:product:" + segment(productId) + ":detail";
    }

    private String cartKey(String tenantId, String userId, String purpose) {
        String tenant = segment(tenantId);
        String user = segment(userId);
        String hashTag = tenant + "|" + user;
        return prefix + ":cart:t_" + tenant + ":{" + hashTag + "}:" + purpose;
    }

    private static String segment(String value) {
        if (value == null || !SEGMENT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid Redis key segment");
        }
        return value;
    }
}
```

Sử dụng:

```java
RedisKeys keys = new RedisKeys("prod", "shop");
String itemsKey = keys.cartItems("t7", "u42");
String metaKey  = keys.cartMeta("t7", "u42");

// prod:shop:cart:t_t7:{t7|u42}:items
// prod:shop:cart:t_t7:{t7|u42}:meta
```

Cả hai key giỏ hàng có cùng hash tag và cùng convention. Dấu `|` dùng để phân tách hai ID bên trong hash tag không xuất hiện trong `tenantId` hoặc `userId` do quy tắc kiểm tra đầu vào, vì thế không nhập nhằng giữa các cặp ID. Ở hệ thống thực, hãy lấy `environment` và `service` từ cấu hình triển khai, chọn ID đã xác thực của tenant, và bổ sung hàm tạo key cho từng domain.

**Hợp đồng key nên được tài liệu hóa cùng code:** mẫu tên, chủ sở hữu, kiểu Redis, nguồn ID, TTL, hành vi đọc/ghi, chính sách quyền và cách xóa/di trú. Nếu dùng Lettuce, Jedis hoặc Spring Data Redis, lớp tạo key vẫn có thể dùng chung vì không phụ thuộc client cụ thể.

## 9. Quan sát, tìm kiếm và dọn dẹp theo namespace

Prefix nhất quán giúp nhân viên vận hành tìm key liên quan, nhưng **không nên dùng lệnh quét làm truy vấn nghiệp vụ thường xuyên**. Để khảo sát key của giỏ hàng, có thể dùng:

```bash
redis-cli --scan --pattern 'prod:shop:cart:*'
```

Tùy phiên bản/cấu hình client, cú pháp kết nối, xác thực và TLS sẽ cần được bổ sung phù hợp. Lệnh quét từ `redis-cli` sử dụng `SCAN` theo con trỏ thay vì một lệnh `KEYS` quét đồng bộ cả tập key. Khi làm việc trực tiếp với `SCAN`:

- Lặp đến khi cursor trở về `0`. Tham số `COUNT` chỉ là **gợi ý lượng công việc**, không bảo đảm mỗi lần trả về đúng số key đó.
- Một key có thể xuất hiện nhiều lần; key được thêm/xóa trong lúc quét có thể khiến kết quả không là một ảnh chụp nhất quán. Logic xử lý phải chịu được trùng lặp.
- `MATCH` chỉ lọc tên key; không làm dữ liệu tự phân vùng theo prefix. Với Redis Cluster, một lệnh `SCAN` trên một node chỉ duyệt dữ liệu node đó; cần xử lý từng primary khi muốn khảo sát toàn cluster.
- Tránh `KEYS prod:shop:*` trên hệ thống có lượng key lớn vì lệnh có thể gây chặn xử lý và ảnh hưởng độ trễ.

Để kiểm tra một key đã biết, các lệnh như sau thường an toàn và dễ diễn giải hơn:

```redis
TYPE prod:shop:catalog:product:p104:detail
TTL prod:shop:catalog:product:p104:detail
MEMORY USAGE prod:shop:catalog:product:p104:detail
```

Tên key cũng hỗ trợ cấu hình pattern cho Redis ACL, ví dụ nhóm `prod:shop:*` có thể được dùng trong chính sách key pattern nếu được thiết kế đúng. Tuy nhiên quyền truy cập còn phụ thuộc command/category được cấp và cấu hình hệ thống; ACL phải được kiểm thử. Không coi quy tắc tên là cơ chế bảo mật độc lập.

Khi xóa cache theo prefix, cần có quy trình kiểm tra phạm vi, giới hạn tốc độ và xử lý an toàn trên Cluster. Không nên ghép `KEYS` với thao tác xóa hàng loạt ngay trên production. Nếu yêu cầu là dọn theo sản phẩm hoặc tenant, có thể cần một index hoặc kế hoạch invalidation chuyên biệt thay vì phụ thuộc hoàn toàn vào quét tên.

## 10. Đổi tên, thay schema và quản lý phiên bản

Sửa namespace trên một ứng dụng đã chạy là **thay đổi hợp đồng dữ liệu**: code cũ, job nền và các bản triển khai chưa nâng cấp có thể vẫn đọc/ghi key theo mẫu cũ. Tốt nhất là lên kế hoạch:

1. Xác định mẫu tên hiện hành, dữ liệu cần giữ lại, TTL và mọi nơi đọc/ghi.
2. Định nghĩa tên mới có quy tắc duy nhất. Khi định dạng giá trị đổi không tương thích, dùng hậu tố rõ ràng như `:v2` nếu hai phiên bản phải cùng tồn tại.
3. Triển khai tương thích có kiểm soát: đọc key mới trước, nếu cần thì fallback về key cũ; ghi/cập nhật hoặc tái tạo cache theo chính sách nhất quán.
4. Giám sát tỷ lệ truy cập key cũ, lỗi sai kiểu và dung lượng key của hai phiên bản; chỉ dừng hỗ trợ key cũ khi mọi client liên quan đã chuyển đổi.
5. Dọn dữ liệu cũ theo TTL hoặc quy trình migration an toàn. Với trạng thái nghiệp vụ không thể tái tạo, cần kế hoạch chuyển dữ liệu rõ ràng trước khi bỏ key cũ.

Ví dụ:

```text
prod:shop:catalog:product:p104:detail:v1
prod:shop:catalog:product:p104:detail:v2
```

Không cần thêm `v1` vào mọi key ngay từ đầu. Chỉ version hóa nơi có hợp đồng cần phân biệt; quy định thống nhất vị trí phần phiên bản để công cụ kiểm tra và migration có thể dự đoán được.

## 11. Những sai lầm thường gặp

| Cách làm dễ lỗi | Vì sao có vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| Tên `user:1` được nhiều service dùng | Va chạm tên, không biết ai sở hữu | Thêm prefix service/domain và purpose |
| Lúc dùng `cart:42`, lúc dùng `Cart:42` | Redis phân biệt hai key, dữ liệu bị tách không chủ ý | Chuẩn hóa và tập trung xây dựng key |
| Ghép email/token trực tiếp vào key | Có thể lộ dữ liệu trong log, monitor hoặc truy vấn key | Dùng ID an toàn, kiểm soát truy cập và log |
| Cho client gửi tenant ID tùy ý | Có nguy cơ đọc/ghi dữ liệu giữa tenant | Lấy tenant từ ngữ cảnh đã xác thực/ủy quyền |
| Mọi key đều có `{shop}` trong Cluster | Dồn key vào một slot, gây điểm nóng | Chỉ gắn hash tag cho nhóm key thực sự cần cùng slot |
| Dùng `KEYS` để tìm key theo tiền tố trong request | Quét tập key lớn có thể làm tăng độ trễ | Truy cập trực tiếp theo ID hoặc duy trì index; dùng `SCAN` cho vận hành |
| Tin rằng `cache:*` tự hết hạn | Namespace không chứa chính sách TTL | Đặt và kiểm tra TTL trên từng key |
| Đổi từ `:v1` sang `:v2` trong một lần deploy | Client cũ có thể mất dữ liệu hoặc đọc sai schema | Có giai đoạn tương thích và migration |

## 12. Bài tập thiết kế

**Tình huống:** Dịch vụ `shop` chạy ở `prod`. Tenant `t7` có người dùng `u42`. Hệ thống cần hai key cho giỏ hàng (các mặt hàng và metadata), cache thông tin sản phẩm `p104` phiên bản schema `v2`, và một bộ đếm rate limit theo một actor đã được định danh an toàn. Hai key giỏ hàng cần có thể tham gia lệnh đa key trên Redis Cluster.

**Đề xuất tên:**

```text
prod:shop:cart:t_t7:{t7|u42}:items
prod:shop:cart:t_t7:{t7|u42}:meta
prod:shop:catalog:product:p104:detail:v2
prod:shop:rate-limit:login:actor:a91c
```

**Giải thích:** Hai key `items` và `meta` có chung hash tag `t7|u42`, đồng thời tenant xuất hiện trong namespace để tránh đụng tên với tenant khác. Cache sản phẩm có hậu tố `v2` vì schema được yêu cầu phân biệt. Bộ đếm rate limit nằm ở domain riêng; ID `a91c` ở đây chỉ là ví dụ minh họa cho định danh đã được xử lý phù hợp. Cache và bộ đếm cần TTL theo chính sách; giỏ hàng cần chính sách thời hạn và dữ liệu gốc rõ ràng. Nếu giỏ hàng là nguồn dữ liệu duy nhất, không thể chỉ giả định Redis tự bảo vệ nó khỏi eviction hoặc mất dữ liệu.

Tự kiểm tra thiết kế bằng các câu hỏi: Mỗi key có owner không? Có trùng key giữa hai tenant không? Các thao tác đa key cần cùng slot đã có hash tag phù hợp chưa? Kiểu dữ liệu và TTL có được ghi rõ trong hợp đồng không? Có thành phần nào làm lộ bí mật hoặc cần truy vấn bằng cách quét toàn bộ namespace không?

## 13. Quy tắc áp dụng cho nhóm phát triển

Để quy ước không chỉ tồn tại trên giấy, mỗi nhóm key mới nên được xem xét theo một mẫu khai báo ngắn:

```yaml
name: cart-items
owner: shop
key_pattern: "prod:shop:cart:t_<tenant>:{<tenant>|<user>}:items"
redis_type: hash
id_sources: "tenant và user đã xác thực, đã chuẩn hóa"
ttl_policy: "theo vòng đời giỏ hàng do sản phẩm quy định"
cluster_hash_tag: "<tenant>|<user>"
```

Đây là ví dụ **tài liệu hợp đồng**, không phải cấu hình Redis tự thực thi. Trong code, nên dùng một key factory chung, review các key mới như review API và kiểm tra hành vi TTL/Cluster khi triển khai. Nhờ vậy tên key vừa dễ đọc khi vận hành, vừa đủ ổn định để nhiều thành phần phát triển và nâng cấp độc lập.
