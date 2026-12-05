# Phân biệt dữ liệu dùng chung với dữ liệu riêng của người dùng

## 1. Vì sao phạm vi dữ liệu quan trọng khi thiết kế cache?

Cache giúp giảm độ trễ và tải nguồn dữ liệu bằng cách tái sử dụng kết quả đã tính hoặc đã đọc. Tuy nhiên, một kết quả chỉ được tái sử dụng an toàn khi yêu cầu hiện tại có quyền nhận kết quả đó và kết quả thực sự phù hợp với ngữ cảnh hiện tại. Nếu cache trộn dữ liệu của hai người dùng hoặc hai tổ chức, ứng dụng có thể trả nhầm thông tin riêng tư dù truy vấn cache vẫn thành công.

Hãy xét một trang chi tiết sản phẩm. Tên sản phẩm và mô tả công khai có thể giống nhau với mọi khách hàng. Nhưng giá bán có thể phụ thuộc hợp đồng của từng khách hàng, giỏ hàng thuộc về một người dùng, còn số lượng tồn có thể phụ thuộc kho hàng hoặc khu vực giao hàng. Các phần dữ liệu này không có cùng phạm vi sử dụng.

Trong bài này:

- **Dữ liệu dùng chung** là dữ liệu mà nhiều người hoặc nhiều phạm vi người dùng được phép sử dụng cùng một kết quả vì kết quả giống nhau trong cùng ngữ cảnh.
- **Dữ liệu riêng của người dùng** là dữ liệu gắn với danh tính, tài khoản, quyền hạn, hành vi hoặc lựa chọn của một người dùng; chỉ được tái sử dụng trong đúng phạm vi được phép.
- **Phạm vi dữ liệu (data scope)** là tập người dùng hoặc ngữ cảnh được phép nhận cùng một giá trị cache.

Phạm vi không nhất thiết trùng với bảng trong cơ sở dữ liệu. Một bảng sản phẩm có thể chứa trường công khai, trường chỉ dành cho một tenant và trường cá nhân hóa. Cần phân loại theo **kết quả mà ứng dụng trả về**, không chỉ theo tên bảng hoặc tên API.

## 2. Những phạm vi thường gặp

| Phạm vi | Ai có thể dùng chung? | Ví dụ | Thành phần định danh thường cần có trong khóa |
| --- | --- | --- | --- |
| Toàn hệ thống (global) | Mọi người dùng được phép xem cùng một kết quả | Danh sách quốc gia, cấu hình công khai, danh mục sản phẩm chung | Loại dữ liệu, mã đối tượng, phiên bản và các biến thể như ngôn ngữ |
| Theo khu vực hoặc thị trường | Người dùng trong cùng khu vực có cùng kết quả | Giá niêm yết theo thị trường, phương thức giao hàng tại một vùng | Khu vực/thị trường, tiền tệ, mã đối tượng |
| Theo tổ chức hoặc tenant | Người dùng thuộc cùng một tổ chức và đủ quyền | Cấu hình tenant, bảng giá hợp đồng của công ty | Tenant ID, loại dữ liệu, mã đối tượng |
| Theo nhóm hoặc quyền | Người có cùng ngữ cảnh quyền được phép xem cùng kết quả | Danh mục tính năng theo gói dịch vụ, nội dung theo nhóm quyền | Tenant, nhóm/quyền hoặc phiên bản chính sách |
| Theo người dùng | Chỉ một tài khoản hoặc chủ thể cụ thể được nhận kết quả | Hồ sơ, giỏ hàng, lịch sử xem, thông báo chưa đọc | Tenant nếu có, user ID và loại dữ liệu |
| Theo phiên hoặc yêu cầu | Chỉ phù hợp với một phiên hay một yêu cầu cụ thể | Kết quả tạm thời có trạng thái riêng, dữ liệu chứa token phiên | Session ID hoặc request context; cân nhắc không cache nếu thời gian sống quá ngắn |

Đây là các mức phạm vi phổ biến, không phải thứ bậc quyền truy cập cố định. Dữ liệu theo nhóm chỉ được dùng chung khi thành viên trong nhóm thực sự nhận cùng một biểu diễn và có cùng quyền. Hai người cùng vai trò vẫn có thể có quyền khác nhau do quyền sở hữu bản ghi hoặc chính sách theo tài nguyên.

### Ví dụ phân loại theo nghiệp vụ

| Dữ liệu | Phạm vi hợp lý | Lý do |
| --- | --- | --- |
| Tên và mô tả sản phẩm công khai | Toàn hệ thống hoặc theo thị trường/ngôn ngữ | Nội dung giống nhau trong cùng thị trường và ngôn ngữ |
| Giá theo hợp đồng của doanh nghiệp | Theo tenant hoặc theo hợp đồng/khách hàng | Giá phụ thuộc thỏa thuận riêng |
| Giỏ hàng | Theo người dùng | Mỗi người dùng có các mặt hàng và số lượng riêng |
| Số lượng tồn kho | Theo kho, vùng hoặc kênh bán | Kết quả phụ thuộc nơi lấy hàng và quy tắc phân bổ |
| Bảng điều khiển quản trị | Theo tenant và quyền truy cập | Dữ liệu tổng hợp có thể chứa thông tin nội bộ của tổ chức |
| Gợi ý sản phẩm cá nhân hóa | Theo người dùng hoặc hồ sơ cá nhân hóa | Kết quả được tính từ lịch sử và sở thích riêng |

Một điểm cần chú ý: dữ liệu có thể chuyển phạm vi theo tham số. Giá sản phẩm là dữ liệu dùng chung nếu mọi người trong một thị trường nhận cùng giá niêm yết; cùng dữ liệu ấy trở thành dữ liệu theo khách hàng nếu có chiết khấu hợp đồng. Không nên gắn nhãn "giá sản phẩm luôn công khai" hoặc "dữ liệu sản phẩm luôn riêng tư" mà không xem quy tắc nghiệp vụ.

## 3. Xác định phạm vi từ kết quả trả về

Trước khi chọn cache key, hãy xác định những yếu tố nào có thể làm thay đổi kết quả hoặc quyền được nhận kết quả. Có thể lần lượt đặt các câu hỏi:

1. **Kết quả có giống nhau với mọi người không?** Nếu có, dữ liệu có thể thuộc phạm vi dùng chung, sau khi xác nhận không có biến thể ẩn.
2. **Kết quả có phụ thuộc tổ chức/tenant không?** Ví dụ tenant có bảng giá, cấu hình, dữ liệu hoặc quy tắc riêng.
3. **Kết quả có phụ thuộc người dùng hoặc quyền truy cập không?** Ví dụ hồ sơ, giỏ hàng, quyền sở hữu bản ghi, vai trò, gói dịch vụ hoặc quyền được cấp riêng.
4. **Kết quả có phụ thuộc ngữ cảnh yêu cầu không?** Ngôn ngữ, tiền tệ, vùng, múi giờ, kênh bán, phiên bản API, thử nghiệm A/B và bộ lọc có thể làm thay đổi kết quả.
5. **Chính sách quyền có thể thay đổi trong lúc cache còn sống không?** Nếu có, cần cơ chế làm mới hoặc vô hiệu hóa tương ứng; TTL đơn thuần có thể không đủ.

Mọi yếu tố làm thay đổi nội dung trả về cần được biểu diễn trong khóa, hoặc được bảo đảm cố định bởi phạm vi cache và cách truy cập. Mọi yếu tố quyết định người gọi có được phép nhận kết quả cần được kiểm tra bằng cơ chế phân quyền. **Cache key giúp phân vùng dữ liệu; cache key không thay thế xác thực và phân quyền.**

### Sơ đồ quyết định phạm vi

```mermaid
flowchart TD
    A["Xác định kết quả cần cache"] --> B{"Mọi người dùng đủ điều kiện nhận cùng kết quả?"}
    B -->|Có| C["Cache dùng chung"]
    B -->|Không| D{"Kết quả phụ thuộc tổ chức hoặc tenant?"}
    D -->|Có| E["Cache theo tenant"]
    D -->|Không| F{"Kết quả phụ thuộc danh tính/quyền cá nhân?"}
    F -->|Có| G["Cache theo người dùng hoặc phạm vi quyền"]
    F -->|Không| H["Cache theo ngữ cảnh yêu cầu hoặc xem lại khả năng cache"]
    C --> I["Đưa mọi biến thể kết quả vào key"]
    E --> I
    G --> I
    H --> I
    I --> J["Kiểm tra quyền trước khi trả dữ liệu"]
```

Nếu câu trả lời không rõ ràng, hãy chọn phạm vi hẹp hơn cho đến khi quy tắc nghiệp vụ được xác nhận. Việc giảm phạm vi dùng chung có thể làm giảm tỷ lệ hit, nhưng việc dùng chung sai phạm vi có thể gây rò rỉ dữ liệu.

## 4. Thiết kế cache key theo phạm vi

Khóa cache phải định danh được cả **đối tượng** lẫn **ngữ cảnh làm thay đổi kết quả**. Có thể dùng tiền tố để nhìn ra phạm vi:

```text
# Dữ liệu công khai
catalog:product:v2:market=VN:locale=vi:sku=SKU-42

# Dữ liệu dùng chung trong một tenant
tenant:acme:pricing-policy:v1:segment=enterprise

# Dữ liệu riêng của một người dùng
tenant:acme:user:usr-8f31:cart:v1
```

Trong các ví dụ:

- Khóa `catalog` không có user ID vì nội dung được xác định bởi thị trường, ngôn ngữ và sản phẩm, và mọi người đủ điều kiện trong ngữ cảnh đó nhận cùng kết quả.
- Khóa `tenant` có tenant ID để dữ liệu của tổ chức A không trùng với dữ liệu của tổ chức B.
- Khóa giỏ hàng có cả tenant và user ID để tách biệt dữ liệu từng tài khoản trong từng tổ chức.

Nếu mã người dùng chỉ duy nhất trong phạm vi tenant, bỏ tenant ID có thể tạo va chạm giữa các tổ chức. Ngay cả khi user ID hiện tại là duy nhất toàn hệ thống, đưa tenant vào khóa vẫn giúp thể hiện ranh giới nghiệp vụ và giảm nguy cơ sai khi thay đổi cách cấp mã.

### Không bỏ sót chiều dữ liệu

Giả sử kết quả giá phụ thuộc vào sản phẩm, thị trường, tiền tệ và hợp đồng khách hàng. Khóa chỉ gồm mã sản phẩm là chưa đủ:

```text
# Không đủ ngữ cảnh nếu giá khác nhau theo khách hàng
price:SKU-42

# Ví dụ khóa có các chiều ảnh hưởng kết quả
price:v3:tenant=acme:customer=C-17:market=VN:currency=VND:sku=SKU-42
```

Nếu thiếu `tenant`, `customer`, `market` hoặc `currency` trong khi chúng làm thay đổi giá, người dùng có thể nhận giá của khách hàng khác hoặc sai thị trường. Tương tự, nếu kết quả phụ thuộc ngôn ngữ mà khóa không có `locale`, một yêu cầu tiếng Việt có thể nhận nội dung tiếng Anh.

Ngược lại, không nên đưa mọi thông tin người gọi vào mọi khóa. Thêm user ID vào cache của danh mục công khai sẽ tạo một bản sao cho từng người, làm giảm khả năng tái sử dụng và tăng dung lượng. Chỉ đưa một chiều vào khóa khi chiều đó làm thay đổi kết quả hoặc ranh giới tái sử dụng.

### Quy tắc tạo khóa

- Dùng định dạng nhất quán, có tiền tố theo loại dữ liệu và phiên bản khi cần thay đổi cấu trúc.
- Phân cách hoặc mã hóa từng thành phần rõ ràng để hai bộ tham số khác nhau không tạo cùng chuỗi.
- Chuẩn hóa giá trị trước khi tạo khóa: chữ hoa/thường, đơn vị tiền tệ, locale, giá trị mặc định và thứ tự tham số.
- Không đưa mật khẩu, access token, session secret hoặc thông tin cá nhân dạng thô vào key. Key có thể xuất hiện trong log, công cụ giám sát hoặc giao diện quản trị cache. Dùng mã định danh nội bộ/opaque ID; nếu cần giảm khả năng suy đoán, có thể băm thành phần định danh, nhưng băm không thay thế kiểm soát truy cập.
- Khi thay đổi ý nghĩa dữ liệu hoặc cách tuần tự hóa, cân nhắc tăng phiên bản key để tránh đọc nhầm mục cũ.

## 5. Phân tách dữ liệu dùng chung và dữ liệu riêng trong cùng một màn hình

Một API hoặc màn hình thường kết hợp nhiều phần có phạm vi khác nhau. Ví dụ trang sản phẩm hiển thị tên/mô tả chung, giá hợp đồng riêng của khách hàng và trạng thái yêu thích riêng của người dùng. Nếu lưu toàn bộ đối tượng kết hợp dưới một khóa chung, dữ liệu cá nhân có thể bị chia sẻ. Nếu lưu toàn bộ theo user ID, phần dữ liệu công khai bị nhân bản cho từng người.

Một thiết kế rõ ràng hơn là cache các phần theo phạm vi riêng rồi ghép kết quả sau khi kiểm tra quyền:

```text
catalog:product:v2:locale=vi:sku=SKU-42
    -> tên, mô tả và ảnh công khai

tenant:acme:customer-price:v1:customer=C-17:sku=SKU-42
    -> giá theo hợp đồng của khách hàng

tenant:acme:user:usr-8f31:favorite:sku=SKU-42
    -> trạng thái yêu thích của người dùng
```

Khi dựng phản hồi, ứng dụng đọc phần công khai, xác định tenant và người dùng từ ngữ cảnh đã xác thực, kiểm tra quyền đối với giá hợp đồng, rồi lấy phần riêng tương ứng. Cách phân tách này giúp đặt TTL, chính sách invalidation và quyền truy cập độc lập cho từng phần.

Không phải lúc nào cũng cần tạo ba cache. Nếu phần riêng quá nhỏ, thay đổi liên tục hoặc ít được tái sử dụng, đọc trực tiếp từ nguồn có thể đơn giản và an toàn hơn. Quyết định nên dựa trên đo lường lợi ích, kích thước và yêu cầu độ mới.

## 6. Cache dùng chung về hạ tầng không có nghĩa dữ liệu được dùng chung

Hai khái niệm thường bị nhầm:

- **Cache dùng chung về hạ tầng:** nhiều máy chủ ứng dụng cùng truy cập một dịch vụ cache, ví dụ Redis.
- **Dữ liệu dùng chung về phạm vi:** nhiều người dùng được phép nhận cùng một giá trị.

Một Redis dùng chung có thể lưu cả danh mục công khai, cấu hình theo tenant và giỏ hàng theo user. Các mục vẫn phải có khóa và quy tắc truy cập tách biệt. Ngược lại, Caffeine nằm trong bộ nhớ riêng của một tiến trình vẫn có thể lưu dữ liệu cá nhân của nhiều người dùng đi qua tiến trình đó; dữ liệu riêng vẫn cần khóa đúng phạm vi.

| Công nghệ | Vị trí lưu | Hệ quả khi chọn phạm vi |
| --- | --- | --- |
| Caffeine | Bộ nhớ trong một tiến trình Java | Mỗi tiến trình có cache riêng; key vẫn phải phân biệt tenant/user và biến thể kết quả |
| Redis | Dịch vụ cache truy cập qua mạng, có thể dùng chung giữa nhiều tiến trình | Dễ tái sử dụng dữ liệu giữa máy chủ; càng cần namespace, key đúng phạm vi và kiểm soát quyền |
| Spring Cache | Lớp trừu tượng trong ứng dụng Spring | `CacheManager` và provider quyết định nơi lưu; biểu thức key phải phản ánh phạm vi nghiệp vụ |

Tiền tố `tenant:acme:` trong Redis key giúp tổ chức và tra cứu dữ liệu, nhưng **không tự nó tạo ra ranh giới bảo mật**. Cần kiểm soát ai được gọi ứng dụng, ai được truy cập Redis, quyền truy cập theo tenant, cấu hình mạng và thông tin xác thực. Không cho client tự do đọc cache chỉ vì họ biết một key.

## 7. Ví dụ với Spring Cache

Giả sử ứng dụng có một phương thức lấy chi tiết sản phẩm công khai và một phương thức lấy giỏ hàng của người dùng:

```java
@Service
public class CatalogService {

    @Cacheable(
        cacheNames = "publicProduct",
        key = "#sku + ':' + #locale"
    )
    public ProductView getPublicProduct(String sku, String locale) {
        return productRepository.loadPublicView(sku, locale);
    }
}

@Service
public class CartService {

    @Cacheable(
        cacheNames = "userCart",
        key = "#tenantId + ':' + #userId"
    )
    public CartView getCart(String tenantId, String userId) {
        return cartRepository.loadCart(tenantId, userId);
    }

    @CacheEvict(
        cacheNames = "userCart",
        key = "#tenantId + ':' + #userId"
    )
    public void updateCart(String tenantId, String userId, CartUpdate update) {
        cartRepository.applyUpdate(tenantId, userId, update);
    }
}
```

Đây là ví dụ minh họa; các kiểu `ProductView`, `CartView`, repository và cấu hình cache cần tồn tại trong ứng dụng thực tế. Với `publicProduct`, cùng SKU và locale có thể dùng chung kết quả công khai. Với `userCart`, key bao gồm tenant và user để mỗi tài khoản có mục riêng. Khi giỏ hàng thay đổi, ví dụ xóa mục cache cũ để lần đọc tiếp theo tải lại dữ liệu.

Trong ứng dụng thật, `tenantId` và `userId` phải đến từ ngữ cảnh đã xác thực hoặc được kiểm tra quyền ở tầng dịch vụ. Không được tin một `userId` tùy ý do client gửi lên rồi chỉ dựa vào cache key để quyết định quyền truy cập. Nếu cùng một người có thể hoạt động trong nhiều tenant, phải xác minh người đó là thành viên của tenant đang yêu cầu.

Biểu thức nối chuỗi ở ví dụ phù hợp khi các mã có định dạng đã giới hạn và dấu phân cách không gây nhập nhằng. Nếu thành phần key có thể chứa dấu phân cách hoặc định dạng phức tạp, hãy dùng bộ tạo khóa có cấu trúc, mã hóa từng thành phần hoặc `KeyGenerator` riêng. Cấu hình TTL, giới hạn kích thước, serializer và quyền truy cập phụ thuộc provider; `@Cacheable` tự nó không đặt ra các chính sách này.

## 8. Invalidation và độ mới theo đúng phạm vi

Khi dữ liệu nguồn thay đổi, cần xác định mục cache nào bị ảnh hưởng:

| Sự kiện | Phạm vi cần xem xét vô hiệu hóa |
| --- | --- |
| Mô tả sản phẩm công khai thay đổi | Mục sản phẩm dùng chung theo SKU và các biến thể locale |
| Tenant A thay đổi bảng giá | Mục giá thuộc tenant A; không xóa giá tenant B nếu độc lập |
| Người dùng cập nhật giỏ hàng | Mục giỏ hàng của đúng tenant và user |
| Quyền của một người dùng bị thu hồi | Các kết quả phụ thuộc quyền của người đó; phải bảo đảm quyền mới có hiệu lực ngay theo yêu cầu nghiệp vụ |
| Chính sách chung thay đổi | Các mục phụ thuộc chính sách, có thể trên nhiều tenant hoặc nhóm |

TTL giới hạn thời gian một mục được tái sử dụng, nhưng không phải lúc nào cũng đáp ứng yêu cầu thu hồi quyền hoặc xóa dữ liệu. Nếu quyền vừa bị thu hồi, ứng dụng có thể phải kiểm tra quyền hiện tại trước khi trả dữ liệu cache, chủ động xóa mục liên quan hoặc dùng phiên bản quyền trong key để các mục cũ không còn được chọn.

Trong hệ thống nhiều máy chủ, invalidation cần tới được mọi nơi đang giữ bản sao. Với Caffeine cục bộ, xóa ở một tiến trình không tự xóa cache ở tiến trình khác. Với Redis dùng chung, xóa đúng key có thể tác động tới các ứng dụng cùng sử dụng mục đó, nhưng cần tránh xóa quá rộng. Có thể dùng sự kiện thay đổi, danh sách key theo đối tượng hoặc namespace có phiên bản để quản lý invalidation ở quy mô lớn.

Không nên dựa vào thao tác quét toàn bộ keyspace theo mẫu ở mỗi lần cập nhật. Khi số lượng key tăng, việc quét và xóa hàng loạt có thể tốn tài nguyên. Thiết kế key và chỉ mục invalidation từ đầu giúp xóa theo phạm vi chính xác hơn.

## 9. Các lỗi phạm vi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Bỏ tenant ID khỏi key của dữ liệu theo tenant | Người thuộc tenant này có thể nhận dữ liệu tenant khác | Đưa tenant vào key và kiểm tra membership/quyền ở tầng dịch vụ |
| Bỏ user ID khỏi key của hồ sơ hoặc giỏ hàng | Người dùng có thể nhìn thấy dữ liệu của tài khoản khác | Dùng key theo user, kèm tenant khi cần |
| Dùng chung cache cho kết quả có quyền khác nhau | Rò rỉ dữ liệu hoặc hiển thị nội dung vượt quyền | Phân loại theo quyền/tài nguyên; kiểm tra quyền trước khi trả kết quả |
| Dùng user ID cho mọi cache công khai | Nhiều bản sao giống nhau, tăng dung lượng và giảm hit rate | Chỉ thêm user ID khi kết quả thực sự phụ thuộc người dùng |
| Dùng một đối tượng kết hợp công khai và riêng tư trong cache chung | Trường cá nhân bị phát tán cùng phần công khai | Tách phần dữ liệu theo phạm vi rồi ghép ở tầng ứng dụng |
| Coi TTL là cơ chế phân quyền | Dữ liệu có thể vẫn được trả sau khi quyền đã thay đổi | Xác thực/phân quyền mỗi lần truy cập; invalidation hoặc phiên bản quyền khi cần |
| Cho client tự chọn cache key hoặc đọc Redis trực tiếp | Có thể dò hoặc truy cập dữ liệu của chủ thể khác | Ứng dụng tự tạo key từ danh tính đã xác thực; giới hạn quyền truy cập cache |

### Cache HTTP, CDN và phản hồi cá nhân hóa

Phạm vi dữ liệu cũng quan trọng với cache ở trình duyệt, reverse proxy và CDN. Một phản hồi công khai có thể phù hợp để cache dùng chung nếu chính sách cho phép. Phản hồi phụ thuộc đăng nhập hoặc chứa dữ liệu cá nhân cần chính sách phù hợp, chẳng hạn `Cache-Control: private` để giới hạn cache riêng của người dùng hoặc `Cache-Control: no-store` khi không nên lưu phản hồi. Việc chọn directive phải dựa trên độ nhạy cảm và hành vi client/proxy mong muốn.

Header `Vary` cho biết phản hồi thay đổi theo header yêu cầu nào, ví dụ `Accept-Language`. Nó giúp HTTP cache phân biệt một số biến thể, nhưng không thay thế xác thực và phân quyền. Đặc biệt, không nên cho rằng thêm `Vary: Authorization` là đủ để bảo vệ mọi phản hồi riêng tư khỏi mọi cấu hình proxy/CDN. Hãy kiểm tra chính sách cache thực tế của toàn bộ đường đi và dùng directive phù hợp.

## 10. Đo lường sau khi phân vùng cache

Phân vùng đúng thường làm giảm rủi ro rò rỉ và giúp chính sách invalidation rõ hơn. Tuy nhiên, key quá chi tiết có thể làm tăng số mục và giảm tỷ lệ hit. Sau khi thay đổi thiết kế, hãy đo ít nhất:

- **Hit/miss theo cache và phạm vi:** cache công khai, tenant và user có hành vi rất khác nhau; một tỷ lệ tổng hợp có thể che giấu cache nào đang kém hiệu quả.
- **Độ trễ p95/p99:** so sánh đường đọc cache với đường tải từ nguồn, gồm cả chi phí mạng và giải tuần tự hóa nếu dùng Redis.
- **Số lượt đọc nguồn:** xác nhận cache thực sự giảm truy vấn hoặc lời gọi dịch vụ.
- **Dung lượng và eviction:** key theo từng user có thể làm số mục tăng nhanh; theo dõi kích thước, số lượng và tần suất bị loại.
- **Độ mới và tính đúng đắn:** kiểm tra dữ liệu sau cập nhật, đổi tenant, đổi quyền và đăng xuất/đăng nhập tài khoản.

Hit rate cao không chứng minh phân vùng đúng. Một cache dùng chung sai phạm vi có thể có hit rate rất cao vì nhiều người cùng đọc một key, nhưng đó lại là dấu hiệu của nguy cơ lộ dữ liệu. Kiểm thử phải xác minh người dùng A không thể nhận dữ liệu của người dùng B hoặc tenant B, kể cả khi cả hai yêu cầu dùng chung một máy chủ ứng dụng hay một Redis.

## 11. Checklist trước khi đưa cache vào vận hành

- [ ] Đã mô tả ai được phép nhận từng loại kết quả.
- [ ] Đã xác định dữ liệu dùng chung ở mức global, khu vực, tenant hoặc nhóm.
- [ ] Đã xác định dữ liệu riêng theo user, session hoặc quyền tài nguyên.
- [ ] Cache key bao gồm mọi chiều làm thay đổi kết quả và ranh giới tenant/user cần thiết.
- [ ] Key không chứa mật khẩu, token hoặc thông tin cá nhân dạng thô.
- [ ] Dữ liệu công khai và riêng tư được tách khi có thể có chính sách khác nhau.
- [ ] Ứng dụng xác thực và phân quyền trước khi trả dữ liệu cache.
- [ ] Đã xác định cách invalidation khi dữ liệu, membership hoặc quyền thay đổi.
- [ ] Đã kiểm tra cache HTTP/CDN nếu phản hồi đi qua proxy hoặc trình duyệt.
- [ ] Đã đo hit/miss, độ trễ, truy vấn nguồn, dung lượng và eviction theo từng phạm vi.

## 12. Tự kiểm tra

Một ứng dụng bán hàng có ba dữ liệu: (a) tên sản phẩm và mô tả công khai theo ngôn ngữ; (b) giá theo hợp đồng của doanh nghiệp; (c) giỏ hàng của người dùng. Ứng dụng chạy nhiều instance và cùng truy cập Redis.

1. Đề xuất phạm vi và một ví dụ key cho từng dữ liệu.
2. Nếu key giá hợp đồng chỉ gồm mã sản phẩm, vấn đề nào có thể xảy ra?
3. Vì sao việc nhiều instance dùng chung Redis không có nghĩa giỏ hàng được cache chung cho mọi người?
4. Khi người dùng bị thu hồi quyền xem bảng giá, chỉ chờ TTL hết có luôn đáp ứng yêu cầu không?

**Đáp án gợi ý:**

1. Tên/mô tả có thể dùng chung theo SKU và locale, ví dụ `catalog:product:v1:locale=vi:sku=SKU-42`. Giá hợp đồng cần phạm vi tenant và khách hàng/hợp đồng, ví dụ `tenant:acme:price:v1:contract=C-17:sku=SKU-42`. Giỏ hàng cần tenant và user, ví dụ `tenant:acme:user=usr-8f31:cart:v1`.
2. Giá của các tenant hoặc hợp đồng khác nhau có thể bị trộn vào cùng mục cache.
3. Redis là hạ tầng dùng chung; mỗi giỏ hàng vẫn có key riêng theo chủ thể và ứng dụng chỉ được đọc key phù hợp với người dùng đã xác thực.
4. Không. Nếu yêu cầu thu hồi có hiệu lực ngay, cần kiểm tra quyền hiện tại và invalidation/phiên bản quyền phù hợp; TTL có thể để dữ liệu cũ tồn tại quá lâu.

Khi thiết kế cache cho một tính năng, hãy bắt đầu từ câu hỏi **ai được phép nhận cùng một kết quả**. Từ câu trả lời đó mới quyết định phạm vi key, nơi lưu, chính sách TTL, invalidation và cách đo hiệu quả. Cách làm này giúp tận dụng cache mà vẫn giữ đúng ranh giới dữ liệu giữa người dùng và tổ chức.
