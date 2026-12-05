# Đưa ngôn ngữ, múi giờ và ngữ cảnh truy cập vào khóa khi cần

## 1. Mục tiêu và tình huống mở đầu

Trong module **DATA_CACHING**, cache được thiết kế để giảm độ trễ và tải lên nguồn dữ liệu, đồng thời vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một trong những quyết định quan trọng nhất là chọn các thành phần tạo nên **cache key**: hai request có cùng key sẽ có cơ hội nhận **cùng một giá trị đã lưu**. Nếu bỏ sót ngữ cảnh làm thay đổi kết quả, cache có thể trả sai ngôn ngữ, sai ngày giờ hoặc thậm chí tiết lộ dữ liệu thuộc phạm vi truy cập khác.

Xét API `GET /products/42/card`. Cùng sản phẩm `42` nhưng người dùng có thể nhận:

- Bản tiếng Việt: tên sản phẩm “Điện thoại”, nhãn “Còn hàng”.
- Bản tiếng Anh: “Phone”, “In stock”.
- Giờ mở bán hiển thị theo `Asia/Ho_Chi_Minh` hoặc `America/New_York`.
- Bản công khai chỉ có tên và mô tả; nhân viên được phép xem thêm trường nội bộ.

Nếu chỉ cache với key `product:42`, kết quả của request đầu tiên có thể được dùng sai cho các request còn lại. Ngược lại, nếu luôn thêm mọi header, mã người dùng và múi giờ vào key, hệ thống sẽ tạo nhiều bản sao không cần thiết, giảm hit rate và tăng bộ nhớ.

Bài học thuộc chương **Khóa và giá trị** này hướng dẫn cách quyết định **khi nào phải thêm ngôn ngữ, múi giờ và ngữ cảnh truy cập vào key**, cách chuẩn hóa chúng, tích hợp với Spring Cache/Caffeine/Redis và kiểm chứng bằng bài thử đúng đắn lẫn số liệu vận hành.

Sau bài học, bạn cần thực hiện được bốn việc: xác định chiều ngữ cảnh nào thực sự làm thay đổi giá trị; tạo key ổn định, không va chạm; giữ ranh giới truy cập an toàn; và kiểm soát chi phí phát sinh từ số lượng biến thể key.

## 2. Quy tắc gốc: cùng key phải đồng nghĩa với cùng kết quả được phép chia sẻ

Xét hai request `A` và `B` tại cùng một trạng thái dữ liệu nguồn. Chúng có thể dùng chung một cache entry **chỉ nếu** giá trị trả về tương đương đối với mục đích của API **và** cả hai request đều được phép nhận giá trị đó.

Có thể xem key như một hàm:

~~~text
key = f(
    identity của tài nguyên,
    phiên bản định dạng cache,
    các đầu vào thực sự làm thay đổi kết quả,
    phạm vi được phép chia sẻ kết quả
)
~~~

Không nên suy ra key từ toàn bộ request một cách máy móc. Ví dụ, `User-Agent` có thể không liên quan đến kết quả; `Accept-Language` có thể chỉ là một đề xuất và được hệ thống quy về một locale hiệu lực. Tương tự, một trường `timeZone` chỉ nên trở thành thành phần key nếu nó làm thay đổi phép tính, bộ lọc hoặc cách trình bày đang được lưu trong cache.

| Đầu vào/ngữ cảnh | Thêm vào key khi nào? | Có thể bỏ qua khi nào? |
| --- | --- | --- |
| ID tài nguyên | Khi key đại diện cho tài nguyên cụ thể | Không bỏ nếu bỏ sẽ trộn các tài nguyên |
| Tenant/tổ chức | Khi tài nguyên hoặc quyền truy cập được phân vùng theo tenant | Dữ liệu được xác nhận công khai và giống hệt giữa các tenant |
| Ngôn ngữ/locale hiệu lực | Khi văn bản, nhãn hoặc định dạng trong **giá trị cache** thay đổi theo locale | Cache chỉ lưu dữ liệu chuẩn, dịch/format sau khi lấy cache |
| Múi giờ hiệu lực | Khi ngày, giờ địa phương, phạm vi “hôm nay” hoặc phép tính phụ thuộc múi giờ | Cache chứa instant UTC hoặc dữ liệu bất biến với múi giờ |
| Phạm vi xem/visibility | Khi các nhóm người được nhận **những trường/kết quả khác nhau** | Mọi request đã được cho phép nhận đúng cùng một projection công khai |
| User ID | Khi giá trị thực sự cá nhân hóa theo người dùng | Giá trị giống nhau cho nhóm đã được chứng minh an toàn để chia sẻ |
| Phiên bản schema/cache | Khi cách diễn giải key/value thay đổi sau deploy | Không nhất thiết tạo key mới cho từng bản build không ảnh hưởng dữ liệu |

**Quan trọng:** key là công cụ phân vùng giá trị, **không thay cho bước xác thực và phân quyền**. Một request trái phép phải bị chặn trước khi trả dữ liệu, kể cả khi dữ liệu đã có sẵn trong cache.

## 3. Ngôn ngữ và locale: lưu biến thể đã được chọn, không lưu nguyên header

### 3.1. Phân biệt ngôn ngữ yêu cầu và locale hiệu lực

Ví dụ client gửi:

~~~http
GET /products/42/card HTTP/1.1
Accept-Language: fr-CA,fr;q=0.9,en-US;q=0.7
~~~

Hệ thống chỉ hỗ trợ `vi-VN` và `en-US`. Sau khi phân tích thứ tự ưu tiên và áp dụng chính sách fallback, locale thực sự dùng để tạo response có thể là `en-US`. Khi ấy, nếu response **không chứa** locale được yêu cầu hoặc thông tin khác phụ thuộc nguyên header, key nên dùng `en-US`, thay vì lưu toàn bộ chuỗi `Accept-Language`.

Thiết kế một quy tắc rõ ràng để chọn locale, ví dụ: tham số locale hợp lệ do API quy định → cài đặt ngôn ngữ của tài khoản → `Accept-Language` → mặc định `vi-VN`. Thứ tự này chỉ là một **chính sách minh họa**; sản phẩm phải chọn và thống nhất một chính sách của mình.

Quy trình đề xuất:

1. Xác định nguồn ngôn ngữ theo thứ tự ưu tiên đã công bố.
2. Phân tích locale theo BCP 47 (chẳng hạn `vi-VN`, `en-US`); chuẩn hóa dạng viết.
3. Ánh xạ đến tập locale thực sự được hỗ trợ, áp dụng fallback nhất quán.
4. Dùng **locale hiệu lực** để tạo nội dung và key, nếu nội dung thay đổi theo nó.
5. Chỉ hợp nhất hai locale vào một key khi **toàn bộ dữ liệu cache trả về** giống nhau, bao gồm cả metadata.

Ví dụ với sản phẩm `42`:

| Request | Locale hiệu lực | Phần dữ liệu cache | Key logic |
| --- | --- | --- | --- |
| Người dùng chọn `vi-VN` | `vi-VN` | `name = "Điện thoại"` | `product-card:v2:id=42:lang=vi-VN` |
| Người dùng chọn `en-US` | `en-US` | `name = "Phone"` | `product-card:v2:id=42:lang=en-US` |
| Người dùng gửi `fr-CA`, fallback `en-US` | `en-US` | `name = "Phone"` | Có thể dùng key `...:lang=en-US` |
| Người dùng chọn `en-US` nhưng API chỉ trả ID và mã sản phẩm | `en-US` | Không có trường phụ thuộc ngôn ngữ | Có thể dùng `product-core:v2:id=42` |

Nếu response trả về `requestedLanguage=fr-CA`, bản của `fr-CA` và `en-US` **không còn tương đương hoàn toàn**, kể cả khi phần tên sản phẩm trùng nhau. Khi đó hãy tách phần dữ liệu bất biến để cache chung, hoặc giữ các biến thể riêng.

### 3.2. Locale còn ảnh hưởng gì ngoài bản dịch?

Locale có thể thay đổi thứ tự sắp xếp chuỗi, thông báo lỗi, số thập phân, phân cách hàng nghìn, định dạng ngày hoặc số đo. Tuy nhiên, đừng mặc định rằng locale luôn quyết định **tiền tệ**: cùng `en-US` vẫn có thể có giá hiển thị bằng VND hoặc USD theo yêu cầu riêng. Nếu API lưu **giá quy đổi** trong cache, phải xét thêm currency, tỷ giá/phiên bản tỷ giá và chính sách làm mới.

Cách tiết kiệm bộ nhớ thường là cache **mô hình dữ liệu chuẩn** như ID, mã, timestamp UTC, số lượng và tiền tệ gốc; chuyển đổi văn bản hoặc format ở lớp trình bày. Nếu thao tác dịch hoặc render tốn CPU, có thể cache một lớp presentation đã địa phương hóa sau khi đo hiệu quả.

### 3.3. Tránh các key ngôn ngữ không ổn định

Hai request tương đương có thể viết `VI-vn`, `vi-VN` hoặc một danh sách `Accept-Language` khác nhau. Đưa nguyên input vào key gây phân mảnh cache. Một resolver chuẩn hóa phải cho ra **một giá trị canonical** để cả đường đọc, ghi và invalidation dùng chung.

Không đưa toàn bộ HTTP header, query string tự do hay bất cứ giá trị do client chọn không giới hạn vào key nếu chưa xác thực và chuẩn hóa. Nếu server chỉ hỗ trợ bốn locale, số lượng biến thể ngôn ngữ của mỗi tài nguyên cũng nên được giữ ở tối đa bốn, trừ khi sản phẩm có lý do khác.

## 4. Múi giờ: phân biệt thời điểm tuyệt đối và ngày giờ địa phương

### 4.1. Khi **không cần** múi giờ trong key

Một sự kiện mở bán có thời điểm nguồn `2026-12-05T02:00:00Z`. Nếu API trả về timestamp UTC:

~~~json
{
  "productId": 42,
  "saleStartsAt": "2026-12-05T02:00:00Z"
}
~~~

Giá trị không đổi theo địa điểm của người xem. Cache theo `productId` và phiên bản dữ liệu là đủ; ứng dụng phía client có thể chuyển timestamp sang giờ địa phương. Thêm `Asia/Ho_Chi_Minh` hay `Europe/Paris` vào key trong trường hợp này chỉ tạo bản sao thừa.

### 4.2. Khi **phải xét** múi giờ trong key

Nếu server trực tiếp trả nội dung đã quy đổi:

~~~json
{
  "productId": 42,
  "saleStartsAtLocal": "2026-12-05 09:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Một người ở `Europe/Paris` sẽ nhận thời gian và tên múi giờ khác. Nếu toàn bộ JSON được cache, phải thêm múi giờ hiệu lực vào key, hoặc chuyển đổi phần trình bày **sau** khi đọc dữ liệu dùng chung.

Các API như `GET /orders/today`, `GET /calendar/daily-summary`, `GET /store/open-now` còn phụ thuộc vào **ranh giới ngày và giờ theo múi giờ**. “Hôm nay” tại TP.HCM và New York không nhất thiết là cùng một khoảng thời gian UTC.

Với báo cáo theo ngày địa phương:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate localDate = LocalDate.of(2026, 12, 5);

Instant from = localDate.atStartOfDay(zone).toInstant();
Instant to = localDate.plusDays(1).atStartOfDay(zone).toInstant();
// Truy vấn khoảng [from, to) theo UTC.
~~~

Dùng `LocalDate.plusDays(1).atStartOfDay(zone)` thay vì tự cộng đúng 24 giờ: ngày địa phương tại những múi giờ có daylight saving time (DST) có thể dài 23 hoặc 25 giờ. Dùng ID vùng IANA như `America/New_York`; chỉ dùng offset `-05:00` sẽ không mô tả đầy đủ thay đổi DST.

Một key cho báo cáo đã tổng hợp và định dạng theo ngày địa phương có thể là:

~~~text
orders-day:v2:tenant=t17:date=2026-12-05:zone=Asia%2FHo_Chi_Minh
~~~

Nếu **kết quả chỉ là số lượng đơn** dựa trên khoảng UTC, có thể chuẩn hóa key bằng chính `fromInstant` và `toInstant` thay vì luôn lưu thêm zone. Khi kết quả bao gồm nhãn ngày địa phương, quy tắc làm tròn hoặc lịch kinh doanh theo vùng, zone vẫn có thể tạo ra khác biệt.

### 4.3. Xử lý thời gian thay đổi theo thời điểm hiện tại

Key `dashboard:today` là không đủ: sau khi qua nửa đêm theo múi giờ của người dùng, nó có thể vẫn chứa dữ liệu của hôm trước. Key cần bao gồm **ngày đã được giải quyết theo zone** hoặc một định danh khoảng thời gian tương ứng. TTL và lịch làm mới phải xét cả biến động dữ liệu trong ngày, không chỉ thay đổi ngày.

Ví dụ:

~~~text
daily-sales:v1:tenant=t17:day=2026-12-05:zone=Asia%2FHo_Chi_Minh
~~~

Khi chuyển sang `2026-12-06`, request dùng key ngày mới. Key cũ có thể tồn tại đến khi hết TTL nhưng không được chọn làm kết quả “hôm nay”. TTL giới hạn theo lần cập nhật nguồn dữ liệu; có thể cân nhắc hết hạn quanh ranh giới ngày để tránh giữ các bản sao cũ lâu không cần thiết.

Với `open-now` hoặc các giá trị thay đổi từng phút, chỉ thêm zone vào key **chưa đủ**: kết quả còn phụ thuộc thời điểm hiện tại. Cần bucket thời gian có giới hạn, TTL ngắn có chủ đích, hoặc không cache phần kết quả động.

## 5. Ngữ cảnh truy cập: bảo vệ ranh giới chia sẻ dữ liệu

### 5.1. Phân biệt xác thực, phân quyền và biến thể dữ liệu

Giả sử hai tài khoản cùng xem sản phẩm `42`. Hệ thống xác nhận cả hai có quyền xem sản phẩm công khai. Nếu response giống hệt nhau, chúng **có thể dùng chung cache entry**. Không cần đưa user ID vào key chỉ vì request có đăng nhập.

Nhưng nếu tài khoản quản lý được xem giá vốn, email nhà cung cấp hoặc ghi chú nội bộ, response đã thay đổi theo quyền. Một key công khai `product:42` không được phép chứa cả hai loại phản hồi.

| Loại response | Phạm vi chia sẻ có thể dùng | Nguyên tắc |
| --- | --- | --- |
| Danh mục sản phẩm công khai, không cá nhân hóa | Chung toàn hệ thống | Chỉ những trường công khai |
| Thông tin riêng của tenant | Theo tenant | Tenant lấy từ ngữ cảnh xác thực đáng tin cậy |
| Nội dung riêng của user | Theo user hoặc không cache | Mỗi người một vùng dữ liệu; tuyệt đối tránh cache chung |
| Nội dung cho nhóm “người xem/quản trị” | Theo nhóm **nếu thực sự đồng nhất** | Kiểm tra mọi trường, ràng buộc tài nguyên, chính sách và phiên bản |
| Quyết định phân quyền theo thuộc tính động | Thường kiểm tra mỗi request | Key chỉ chứa role thường không đủ |

**Ví dụ lỗi:** cả quản trị viên của tenant A và quản trị viên của tenant B đều có role `ADMIN`. Key `product:42:role=ADMIN` vẫn có thể lộ dữ liệu tenant A cho tenant B. Key phải xét tenant và các điều kiện khác ảnh hưởng đến response.

**Ví dụ lỗi khác:** hai người đều có role `MANAGER` nhưng chỉ một người được gán phụ trách cửa hàng X. Key theo `MANAGER` không đủ cho số liệu cửa hàng X nếu ABAC hoặc quan hệ sở hữu làm thay đổi tập dữ liệu được xem.

### 5.2. Kiểm tra quyền trước mỗi lần lấy từ cache

Một thiết kế an toàn có trình tự:

~~~mermaid
flowchart TD
    A[Request] --> B[Xác thực và lấy principal]
    B --> C{Được quyền xem tài nguyên?}
    C -- Không --> D[Trả 403 / 404 theo chính sách]
    C -- Có --> E[Xác định projection và ngữ cảnh tin cậy]
    E --> F[Tạo cache key]
    F --> G{Cache hit?}
    G -- Có --> H[Trả dữ liệu được phép xem]
    G -- Không --> I[Đọc nguồn và tạo projection]
    I --> J[Ghi cache theo TTL/chính sách]
    J --> H
~~~

Không nhận `tenantId`, `role` hoặc `visibility` từ query parameter của client rồi mặc định tin rằng chúng đúng. Phải lấy hoặc xác nhận chúng qua principal, quan hệ tài nguyên và chính sách quyền tại server.

**Thay đổi quyền** là một trường hợp đặc biệt: key có role hoặc permission phiên bản cũ không giúp phát hiện quyền bị thu hồi nếu ứng dụng không kiểm tra quyền hiện tại. Chặn truy cập bằng cơ chế tin cậy ở mỗi request; tùy mức nhất quán cần thiết, thêm revision của policy/quyền, invalidation khi ACL đổi, hoặc bỏ cache phần quyết định quyền. **TTL không phải cơ chế bảo mật cho việc thu hồi quyền tức thì.**

### 5.3. Không làm lộ bí mật qua key

Không dùng nguyên văn access token, JWT, session cookie, email, số điện thoại hoặc thông tin cá nhân nhạy cảm làm key. Key có thể hiện trong Redis CLI, metric, log, trace và dump bộ nhớ. Nếu phải phân vùng theo user, ưu tiên định danh nội bộ mờ, có quy định lưu trữ/quan sát phù hợp; tránh log key đầy đủ.

**Hash hoặc Base64 không tự giải quyết việc phân quyền.** Base64 chỉ thay đổi cách biểu diễn, vẫn có thể giải mã; hash thông thường cũng không thay thế yêu cầu xác thực hay chống rò rỉ dữ liệu gốc.

## 6. Thiết kế quy ước key có thể bảo trì

Một key nhiều thành phần cần có **namespace, schema version, identity và những chiều thực sự ảnh hưởng đến giá trị**. Ví dụ logic:

~~~text
data-caching:prod:product-card:v3:tenant=t17:id=42:lang=vi-VN:zone=Asia%2FHo_Chi_Minh:view=public
~~~

Ở đây `prod` đại diện môi trường triển khai, `v3` là phiên bản schema/key, `tenant` phân vùng tài nguyên, `lang` và `zone` chỉ có mặt vì response đã được bản địa hóa, `view` đại diện một projection chia sẻ có chứng minh. Trong Redis, Spring Cache có thể tự ghép prefix dạng `cacheName::key`; kiểm tra cấu hình thực tế để không tạo namespace khó hiểu hoặc va chạm giữa cache.

### 6.1. Quy tắc kỹ thuật cho một key ổn định

1. **Chuẩn hóa trước khi tạo key:** locale hiệu lực, IANA zone hợp lệ, ID tenant từ server, projection đã được kiểm soát. Cùng một đầu vào có ý nghĩa giống nhau phải ra một key.
2. **Tránh nhập nhằng dấu phân cách:** encode từng thành phần bằng cách ổn định, hoặc dùng cấu trúc có phân tách/độ dài rõ ràng. Key `a:b:c` không an toàn nếu giá trị `a` cũng có thể chứa dấu `:` mà không escape.
3. **Định nghĩa thứ tự cố định:** không lặp thứ tự của map/header tùy ý.
4. **Version khi đổi định dạng:** nếu thay trường của value, serializer hoặc ngữ nghĩa key, nâng schema version và có kế hoạch hết hạn key cũ.
5. **Giới hạn cardinality:** chỉ cho phép locale/zone/view đã xác thực hoặc chuẩn hóa; không dùng chuỗi client tùy ý để sinh vô hạn key.
6. **Nhất quán đường đọc/xóa:** khi invalidation, phải tính đúng các biến thể hoặc dùng revision/namespace để các key cũ không còn được truy cập.

Một giá trị cần phân biệt dữ liệu nguồn thay đổi theo thời gian và phiên bản schema. `v3` trong ví dụ là **phiên bản định dạng cache**, không mặc nhiên là version của sản phẩm. Nếu muốn kiểm soát race cập nhật, cần quản lý revision dữ liệu hoặc cơ chế kiểm tra khác.

### 6.2. Ví dụ Spring Cache: authorize trước, cache sau

Ví dụ dưới đây thể hiện hai bean riêng biệt để kiểm tra quyền trước khi gọi phương thức `@Cacheable`. Các service hỗ trợ và kiểu miền nghiệp vụ là phần của ứng dụng, được lược bỏ:

~~~java
@Service
public class ProductReadFacade {
    private final AccessService access;
    private final LocaleResolver localeResolver;
    private final ZoneResolver zoneResolver;
    private final CachedProductView cachedProduct;

    public ProductReadFacade(
            AccessService access,
            LocaleResolver localeResolver,
            ZoneResolver zoneResolver,
            CachedProductView cachedProduct) {
        this.access = access;
        this.localeResolver = localeResolver;
        this.zoneResolver = zoneResolver;
        this.cachedProduct = cachedProduct;
    }

    public ProductView get(
            CurrentUser user, long productId,
            Locale requestedLocale, String requestedZone) {

        AccessDecision decision =
            access.requireCanView(user, productId);

        Locale locale = localeResolver.resolveSupported(requestedLocale);
        ZoneId zone = zoneResolver.resolveSupported(requestedZone);

        // viewId chỉ được chia sẻ khi projection thực sự giống nhau.
        String viewId = decision.provenSharedViewId();

        return cachedProduct.load(
            decision.tenantId(), productId, locale, zone, viewId);
    }
}

@Service
public class CachedProductView {
    private final ProductRepository repository;

    public CachedProductView(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productView",
        key = "@productKeyFactory.forView(#p0, #p1, #p2, #p3, #p4)",
        unless = "#result == null"
    )
    public ProductView load(
            String tenantId, long productId,
            Locale locale, ZoneId zone, String viewId) {

        return repository.loadAuthorizedProjection(
            tenantId, productId, locale, zone, viewId);
    }
}
~~~

Giả định `AccessService.requireCanView` thực thi kiểm tra quyền theo **tài nguyên và principal hiện tại**, và `loadAuthorizedProjection` chỉ tạo dữ liệu của projection đã được phép. Trong ứng dụng thực, mọi đường gọi tới `CachedProductView` phải tuân thủ ranh giới truy cập này; có thể đặt thêm kiểm tra tại service/repository. Cần tránh gọi nội bộ cùng bean khiến Spring proxy của `@Cacheable` không chạy.

Factory tạo key ổn định, encode thành phần để không va chạm dấu phân cách:

~~~java
@Component("productKeyFactory")
public class ProductKeyFactory {
    public String forView(
            String tenantId, long productId,
            Locale locale, ZoneId zone, String viewId) {

        return "v3"
            + "|t=" + encode(tenantId)
            + "|id=" + productId
            + "|lang=" + encode(locale.toLanguageTag())
            + "|zone=" + encode(zone.getId())
            + "|view=" + encode(viewId);
    }

    private String encode(String part) {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(part.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

Các import Java được lược bỏ. `encode` là **mã hóa biểu diễn để giữ ranh giới key**, không phải mã hóa bảo mật. Đầu vào cho factory phải được kiểm soát. Nếu `ProductView` chỉ chứa thời điểm UTC và không có trình bày theo múi giờ, hãy **bỏ `zone` khỏi factory lẫn cache method** sau khi đánh giá toàn bộ dữ liệu trả về; ví dụ cố tình giữ zone vì `loadAuthorizedProjection` tạo dữ liệu đã địa phương hóa.

Khi Spring Boot dùng Caffeine ở L1 và Redis ở L2, key của từng tầng phải mang cùng ngữ nghĩa và chính sách chia sẻ; khác biệt trong cách tạo key dễ dẫn đến sai dữ liệu giữa instance. Chỉ khai báo nhiều `CacheManager` không tự biến Spring Cache thành read-through nhiều tầng. Cần triển khai bộ điều phối hoặc thư viện hỗ trợ rõ ràng, đồng thời kiểm tra TTL và invalidation.

## 7. Giảm số lượng biến thể key bằng cách tách dữ liệu và cách trình bày

Giả sử có 50.000 sản phẩm, 5 locale, 3 vùng thời gian hiển thị và 4 projection. Số biến thể lý thuyết nếu lưu mọi tổ hợp:

~~~text
50.000 × 5 × 3 × 4 = 3.000.000 cache entries
~~~

Nếu trung bình một entry chiếm khoảng 1 KiB cho value và phần biểu diễn key **chưa kể overhead của cache**, dữ liệu thô đã khoảng 2,9 GiB; thực tế có thể cao hơn đáng kể vì object/metadata, allocator và replication. Không phải mọi tổ hợp đều được truy cập, nhưng phép tính là tín hiệu để xem lại thiết kế.

Có ba cách thường hiệu quả:

- **Cache phần chung:** giữ `ProductCore(id, sku, rawPrice, startsAtUtc)` theo `tenant + id + schema`; dịch nhãn, format thời gian theo request ở phía trên.
- **Cache các biến thể tốn chi phí nhất:** khi dịch nội dung hoặc xây dựng projection tốn nhiều công, lưu riêng theo `effectiveLocale` hoặc `view`, chỉ thêm zone nếu server thực sự format theo zone.
- **Giới hạn miền giá trị:** hỗ trợ một tập locale/zone/view hợp lệ, đo số key được tạo và loại bỏ trường không ảnh hưởng kết quả.

Kiến trúc có thể mô tả như sau:

~~~mermaid
flowchart LR
    R[Request với locale, zone, user] --> A[Xác thực và phân quyền]
    A --> C[Đọc ProductCore đã cache theo tenant + ID]
    C --> P[Chọn bản dịch / projection được phép]
    P --> F[Format theo locale và zone]
    F --> O[Response]
~~~

Cách này không nhất thiết nhanh nhất trong mọi trường hợp. Nếu format rất nặng và cùng một biến thể được dùng nhiều lần, cache phần presentation theo các chiều cần thiết có thể hợp lý. Quyết định bằng p95/p99, tỉ lệ hit, số key, memory và số lượt đọc nguồn.

## 8. TTL, invalidation và dữ liệu đã đổi ngữ cảnh

**Đúng key** là điều kiện cần nhưng chưa đủ. Entry có thể cũ sau khi dịch lại tên sản phẩm, cập nhật vùng kinh doanh, đổi vai trò, di chuyển tài nguyên sang tenant khác hoặc sửa dữ liệu nguồn.

| Sự kiện | Biến thể bị ảnh hưởng | Hướng xử lý |
| --- | --- | --- |
| Sửa tên sản phẩm gốc | Có thể mọi locale dùng fallback hoặc dựa trên tên gốc | Evict các biến thể liên quan hoặc nâng revision nội dung |
| Sửa bản dịch tiếng Việt | Các key tiếng Việt và locale fallback vào bản đó | Evict đúng tập biến thể; cần biết quan hệ fallback |
| Đổi lịch mở bán UTC | Mọi bản hiển thị giờ địa phương của sự kiện | Evict mọi zone/view liên quan |
| Đổi cấu hình hiển thị projection | Các key theo `viewId` | Tăng version projection hoặc evict có mục tiêu |
| Thu hồi quyền của user | Quyết định truy cập hiện tại và có thể key cá nhân | Xác thực/authorize mỗi request; invalidation không thay thế việc kiểm tra quyền |
| Qua nửa đêm địa phương | Các endpoint “hôm nay” | Chuyển sang key ngày/interval mới; quản lý TTL key cũ |

Hai chiến lược thường dùng:

1. **Invalidation có mục tiêu:** duy trì chỉ mục hoặc danh sách biến thể được phép để xóa một nhóm key khi dữ liệu đổi. Cần đánh giá chi phí và tránh quét toàn bộ Redis bằng `KEYS` trong môi trường tải lớn.
2. **Version/revision trong key:** thay đổi revision khi dữ liệu/projection đổi, request mới đọc namespace mới; các key cũ hết hạn theo TTL. Cần quản lý nơi lấy revision sao cho chi phí không xóa hết lợi ích cache.

Nếu dùng **L1 Caffeine + L2 Redis**, xóa một key trong Redis không tự xóa bản sao của các JVM. Có thể dùng sự kiện invalidation đa instance, TTL L1 ngắn và/hoặc kiểm tra revision. Redis Pub/Sub không phải hàng đợi phát lại thông báo khi instance tạm ngắt; hệ thống cần một biện pháp dự phòng phù hợp với giới hạn stale.

Khi một key hot bị invalidation, nhiều request có thể miss đồng thời (**cache stampede**). Dùng single-flight theo key ở từng JVM, điều tiết số lần gọi nguồn, TTL jitter và cơ chế phối hợp phân tán khi cần. `@Cacheable(sync = true)` không mặc nhiên tạo khóa phân tán giữa các instance, và không dùng cùng `unless` trong một annotation. Tránh biến sự kiện đổi một bản dịch thành một đợt nạp lại mọi bản địa hóa cùng lúc nếu nguồn chưa chịu được tải đó.

## 9. Cache ở HTTP/CDN cũng phải tôn trọng biến thể

Key của Spring Cache/Redis là **cache bên trong ứng dụng**. Khi thêm reverse proxy, CDN hoặc cache HTTP, chính sách biến thể còn phải được định nghĩa ở lớp HTTP:

- Nếu **representation thực sự thay đổi** theo `Accept-Language`, có thể dùng header `Vary: Accept-Language` và chính sách cache phù hợp. Header `Vary` dựa trên request header; nó không tự chuẩn hóa về locale hiệu lực giống key ứng dụng.
- Nếu response thay đổi theo một header múi giờ đã được công bố, reverse proxy cần có chiến lược key/`Vary` tương ứng, hoặc chuyển format múi giờ sang client để cache chung.
- Với dữ liệu riêng theo user, áp dụng `Cache-Control: private` hoặc `no-store` theo nhu cầu; bảo đảm shared cache không phân phối nội dung nhạy cảm cho người khác. `private` cho phép cache cá nhân nhưng cấm shared cache lưu response; `no-store` yêu cầu không lưu.
- **`Vary` không phải cơ chế kiểm soát quyền.** Luôn phân quyền trước khi trả dữ liệu; đừng trông cậy vào việc khác token hoặc khác role trong header để bảo vệ cache dùng chung.

Chỉ dùng `public` cho response mà hệ thống chủ động xác nhận được phép chia sẻ. Việc server dùng Redis nội bộ không có nghĩa response HTTP cũng an toàn để CDN cache.

## 10. Kịch bản kiểm thử: kiểm tra cả key đúng lẫn dữ liệu đúng

Một bài test key tốt không chỉ so sánh chuỗi key. Nó còn kiểm tra **response và quyền truy cập thực tế**, đặc biệt khi nhiều instance có thể chia sẻ Redis.

| Trường hợp | Kỳ vọng | Sai sót muốn phát hiện |
| --- | --- | --- |
| `vi-VN` và `en-US`, bản dịch khác nhau | Không dùng chung giá trị đã địa phương hóa | Thiếu locale trong key |
| `VI-vn` và `vi-VN` sau chuẩn hóa | Cùng key khi cùng locale hiệu lực | Key phân mảnh vì input thô |
| `fr-CA` fallback `en-US`, response giống nhau | Có thể dùng chung key `en-US` | Lưu dư theo header nguyên bản |
| Cùng timestamp UTC, response trả ISO UTC | Cùng key dù hai múi giờ request khác nhau | Thêm chiều zone không cần thiết |
| Response có `localTime` theo hai zone | Khác key hoặc format sau cache | Trả sai giờ địa phương |
| Báo cáo “hôm nay” trước/sau nửa đêm theo zone | Sử dụng ngày/interval phù hợp | Key “today” bị giữ qua ngày |
| Cùng ID sản phẩm ở tenant A và tenant B | Không trộn dữ liệu | Thiếu tenant trong key |
| User A có quyền, user B không có quyền | B bị từ chối dù cache hit | Coi cache là lớp phân quyền |
| Hai user có cùng role nhưng phạm vi chi nhánh khác | Không chia sẻ projection không tương đương | Dựa vào role đơn giản |
| Quyền bị thu hồi sau khi entry được tạo | Request mới bị chặn | Chỉ dựa vào TTL của entry |
| Đổi tên/bản dịch trong khi request miss | Không vượt ngưỡng stale đã cam kết | Race khi nạp lại và invalidation |
| Hai instance chia sẻ Redis, một instance còn L1 cũ | Hành vi stale đúng giới hạn | L2 evict nhưng L1 không cập nhật |

Với múi giờ có DST, bổ sung ca kiểm thử quanh ngày chuyển giờ: khoảng local day có thể không dài đúng 24 giờ. Với dữ liệu nhạy cảm, thêm test phân quyền xuyên tenant ngay cả khi cache đã được làm nóng bởi người có quyền cao hơn.

Đo hiệu quả ở cả hai nhóm:

**Đúng đắn:** số response sai locale, sai date boundary, số trường bị lộ sai projection, số stale read vượt ngưỡng. Mục tiêu lỗi lộ dữ liệu truy cập phải là **0**.

**Hiệu năng và chi phí:** hit/miss theo loại key, số key thực dùng, Redis memory, eviction, heap Caffeine, DB QPS, p50/p95/p99 và độ trễ khi chuẩn hóa ngữ cảnh. Hệ nhiều tầng cần đo riêng hit rate L1 và hit rate L2 **trên số request L1 miss**.

Nếu key có tỉ lệ hit thấp dù cùng sản phẩm được truy cập thường xuyên, hãy xem có đang lưu quá nhiều locale/zone/view không cần thiết hay không trước khi tăng RAM.

## 11. Bài thực hành tổng hợp

Xây hai endpoint dựa trên cùng bảng `products`:

~~~text
GET /products/{id}/core
    -> { id, sku, startsAtUtc }

GET /products/{id}/card?lang=vi-VN&zone=Asia/Ho_Chi_Minh
    -> { id, localizedName, startsAtLocal, visibilityFields }
~~~

**Nhiệm vụ A — Phân tích dữ liệu.** Xác định `core` không phụ thuộc locale/zone; `card` phụ thuộc ngôn ngữ, múi giờ và projection. Lập ma trận request cho tenant A/B, người dùng public/manager và hai zone. Ghi rõ điều kiện nào khiến hai request có thể dùng chung kết quả.

**Nhiệm vụ B — Triển khai.** Dùng Spring Cache với Caffeine cho môi trường một JVM, sau đó thử Redis khi chạy hai instance. Tạo resolver chuẩn hóa ngôn ngữ và múi giờ, kiểm tra quyền trước khi gọi lớp cache, viết `CacheKeyFactory` với schema version và encode ổn định. Nếu dùng hai tầng, xác định rõ cùng một ý nghĩa key ở L1/L2 và cách invalidation đi tới mọi instance.

**Nhiệm vụ C — Thử lỗi.** Tạo một bản dịch mới, đổi thời điểm mở bán, thu hồi quyền của người dùng và gửi request đồng thời ngay sau một lần invalidation. Kiểm tra không có lẫn tenant, không trả biến thể sai, không bypass quyền, không vượt cửa sổ stale đã định nghĩa.

**Nhiệm vụ D — Đo chi phí.** So sánh hai phương án: (1) cache toàn bộ `card` theo tất cả biến thể và (2) cache `core` chung rồi format theo request. Giữ nguyên workload và đo p95, số entry, bộ nhớ, DB QPS. Báo cáo vì sao lựa chọn cuối đáp ứng cả tốc độ, đúng đắn và ngân sách cache.

### Tiêu chí tự đánh giá

Trước khi chốt một key mới, tự trả lời được các câu hỏi:

1. **Giá trị cache thực sự thay đổi theo chiều này hay chỉ response ngoài cache thay đổi?**
2. **Ngôn ngữ và múi giờ đã được chuẩn hóa thành giá trị hiệu lực chưa?**
3. **Hai request có cùng key đã được chứng minh có thể chia sẻ toàn bộ dữ liệu và đã được phân quyền chưa?**
4. **Thay đổi dữ liệu, bản dịch hoặc ACL sẽ làm key cũ mất hiệu lực bằng cách nào?**
5. **Số tổ hợp key và dung lượng tăng bao nhiêu nếu thêm chiều này?**
6. **Các bài thử nhiều tenant, khác locale, DST, thu hồi quyền và nhiều instance đã đạt chưa?**

Thiết kế cache key tốt không có nghĩa là key dài nhất. Key phải chứa **đúng các chiều cần phân biệt kết quả và phạm vi chia sẻ**, đồng thời loại bỏ những chiều không làm thay đổi dữ liệu. Đây là nền tảng để áp dụng TTL, eviction, invalidation, Caffeine, Redis và Spring Cache mà vẫn giữ được hiệu quả vận hành.
