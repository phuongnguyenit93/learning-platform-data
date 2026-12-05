# Phân tách khóa theo đơn vị thuê và người dùng

Trong ứng dụng phục vụ nhiều khách hàng tổ chức (**multi-tenant**), cùng một mã người dùng, mã tài nguyên hoặc tên cấu hình có thể xuất hiện ở nhiều **đơn vị thuê (tenant)**. Nếu cache chỉ dùng `userId` hoặc `resourceId` làm khóa, hai tenant có thể cùng trỏ tới một mục dữ liệu. Hệ quả không chỉ là kết quả sai: một tenant có thể nhận dữ liệu thuộc tenant khác, gây **rò rỉ dữ liệu xuyên tenant**.

Bài học thuộc chương **Khóa và giá trị** của module **DATA_CACHING**. Mục tiêu là thiết kế khóa cache phản ánh chính xác **phạm vi dữ liệu**, xác định khi nào cần `tenantId`, `userId` và các chiều khác, đồng thời đặt khóa trong một luồng **xác thực – phân quyền – truy xuất – invalidation** đúng. Đây là nền tảng để giảm độ trễ và tải nguồn với Caffeine, Redis và Spring Cache, nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.

## 1. Vì sao thiếu `tenantId` có thể gây rò rỉ dữ liệu?

Giả sử hệ thống SaaS quản lý hồ sơ người dùng của hai công ty:

| Tenant | Mã người dùng trong tenant | Giá trị hồ sơ |
| --- | --- | --- |
| `tenant-A` | `user-42` | Hồ sơ của An tại công ty A |
| `tenant-B` | `user-42` | Hồ sơ của Bình tại công ty B |

Một cách tạo khóa sai:

```text
key = "user:" + userId

tenant-A / user-42 -> user:user-42
tenant-B / user-42 -> user:user-42    # TRÙNG KHÓA
```

Nếu ứng dụng nạp hồ sơ A vào Redis trước, yêu cầu của B có thể **cache hit** và nhận hồ sơ A. Lỗi có thể chỉ xuất hiện khi cache đã được làm nóng, khiến việc thử nghiệm với cơ sở dữ liệu trực tiếp không phát hiện ra.

Khóa tối thiểu theo phạm vi tenant và người dùng:

```text
tenant-A / user-42 -> userProfile:v1:t:tenant-A:u:user-42
tenant-B / user-42 -> userProfile:v1:t:tenant-B:u:user-42
```

**Bất biến cần giữ:** hai kết quả có khả năng khác nhau theo tenant **không được dùng chung khóa cache**. Tương tự, hai kết quả khác nhau theo người dùng trong cùng tenant không được dùng chung khóa.

> Việc đưa `tenantId` vào key ngăn **va chạm không gian tên** khi được thực hiện đúng. Nó **không tự cấp quyền truy cập**. Một người dùng của tenant A vẫn không được phép yêu cầu key tenant B nếu không có quyền; hệ thống phải kiểm tra quyền trước khi đọc cache, kể cả khi dữ liệu đã có sẵn.

## 2. Phân biệt tenant, người dùng sở hữu và người đang truy cập

Trong ứng dụng nhiều tenant, cần tách ba danh tính:

- **`tenantId`:** đơn vị tổ chức chứa hoặc sở hữu dữ liệu. Một người có thể là thành viên của nhiều tenant.
- **`subjectUserId` / `ownerUserId`:** người dùng mà **bản ghi đang mô tả** hoặc thuộc về.
- **`viewerUserId` / `actorId`:** người đang gửi yêu cầu đọc. Người quản trị có thể xem hồ sơ của thành viên khác nếu được phân quyền.

Ví dụ một quản trị viên `admin-9` đọc hồ sơ `user-42` của `tenant-A`. Nếu giá trị cache là **hồ sơ thuần túy** và giống nhau với mọi người xem được phép, một khóa `tenant-A + user-42` có thể đủ; việc phân quyền vẫn thực hiện cho từng yêu cầu. Nhưng nếu phản hồi chứa trường `canEdit`, `isFollowing`, `visiblePrivateFields` hoặc dữ liệu cá nhân hóa theo người xem, giá trị đó **còn phụ thuộc `viewerUserId` và quyền hiện tại**.

| Giá trị cần cache | Phạm vi khóa hợp lý | Điều kiện |
| --- | --- | --- |
| Cấu hình chung cho mọi tenant, công khai và giống nhau | `global + configName + version` | Chỉ khi thực sự không phụ thuộc tenant, người dùng hay quyền |
| Cấu hình của một tenant | `tenantId + configName + version` | Mọi người đủ quyền trong tenant đọc cùng một bản giá trị |
| Hồ sơ gốc của người dùng thuộc tenant | `tenantId + subjectUserId + representationVersion` | Luôn kiểm tra quyền của người xem trước khi trả hồ sơ |
| Tùy chọn riêng của người dùng | `tenantId + subjectUserId + settingName` | Giá trị thuộc phạm vi tenant và một người dùng cụ thể |
| Phản hồi cá nhân hóa cho người đang xem | `tenantId + subjectUserId + viewerUserId + các chiều biến thiên` | Cần có chiến lược làm mới khi quyền, quan hệ hoặc sở thích thay đổi |
| Danh sách theo bộ lọc | `tenantId + filter + sort + page + locale + ...` | Biểu diễn chuẩn hóa mọi tham số làm thay đổi kết quả; phân quyền vẫn độc lập |

**Không phải mọi kết quả đều cần `viewerUserId`.** Nhân số khóa theo số người xem làm tăng dung lượng và độ phức tạp invalidation. Với dữ liệu nhạy cảm, thường tốt hơn khi cache **bản dữ liệu độc lập với người xem** rồi kiểm tra quyền và tạo phần hiển thị cá nhân hóa sau khi đọc. Chỉ cache cả phản hồi cá nhân hóa khi lợi ích đo được đủ lớn và có thể vô hiệu hóa đúng lúc quyền thay đổi.

## 3. Xác định ranh giới khóa theo chức năng nghiệp vụ

Trước khi ghép chuỗi, trả lời các câu hỏi theo thứ tự:

1. **Nguồn nào quyết định dữ liệu chính thức?** Ví dụ `users` trong PostgreSQL có khóa ghép `(tenant_id, user_id)`; truy vấn nguồn phải lọc theo tenant, không chỉ phụ thuộc bộ nhớ đệm.
2. **Kết quả thay đổi theo chiều nào?** Tenant, chủ sở hữu, người xem, quyền, ngôn ngữ, bộ lọc, mốc thời gian hay phiên bản schema?
3. **Có thể chia sẻ kết quả cho ai?** Tất cả người dùng, mọi người trong một tenant, hay chỉ một người đang truy cập?
4. **Khi nguồn đổi, những khóa nào phải hết hiệu lực?** Một hồ sơ, toàn bộ danh sách chứa người đó, hay tất cả kết quả theo một phiên bản chính sách?
5. **Khi tenant bị xóa hoặc ngừng hợp đồng, dữ liệu cache được dọn thế nào?** TTL, xóa theo chỉ mục, không gian tên hoặc vùng cache riêng phải đáp ứng chính sách lưu giữ.

Phạm vi của khóa phản ánh **đầu vào có ý nghĩa tạo ra kết quả**. Không có một mẫu `tenantId:userId` áp dụng cho mọi loại dữ liệu: endpoint trả danh sách hóa đơn của tenant còn phụ thuộc trang, bộ lọc, quyền dữ liệu và các thông số truy vấn.

## 4. Thiết kế cấu trúc khóa nhất quán

Một mẫu dễ đọc cho khóa logic:

```text
<app>:<environment>:<resource>:<schemaVersion>:t:<tenantId>:u:<userId>[:<dimension>:<value>...]
```

Ví dụ (các ID đã được chuẩn hóa và kiểm tra hợp lệ):

```text
billing:prod:userProfile:v3:t:0ab1...:u:94f2...:lang:vi-VN
billing:prod:userSettings:v2:t:0ab1...:u:94f2...
billing:prod:tenantPolicy:v5:t:0ab1...
billing:prod:publicCountries:v2:lang:vi-VN
```

### Vai trò từng thành phần

| Thành phần | Mục đích | Lưu ý |
| --- | --- | --- |
| `app` / `resource` | Phân biệt dịch vụ và loại giá trị | Tránh dùng chung `user:42` cho hồ sơ, quyền và tùy chọn |
| `environment` | Ngăn khóa môi trường thử nghiệm trộn vào production | Nên tách cả hạ tầng/credential giữa môi trường khi có thể |
| `schemaVersion` | Không dùng nhầm dữ liệu serialized theo cấu trúc cũ | Có kế hoạch chuyển phiên bản và thu hồi khóa cũ |
| `tenantId` | Phân tách kết quả giữa các đơn vị thuê | Lấy từ ngữ cảnh đã xác thực và kiểm tra quyền; dùng ID ổn định |
| `userId` | Phân tách dữ liệu theo người dùng liên quan | Phân biệt **subject** và **viewer** nếu kết quả phụ thuộc cả hai |
| `lang`, `filter`, `page`... | Phân biệt các biến thể kết quả | Chuẩn hóa định dạng và chỉ đưa chiều thực sự ảnh hưởng tới giá trị |

**Không nhét dữ liệu bí mật vào key.** Khóa Redis có thể xuất hiện trong log, trace, công cụ quản trị, snapshot hay thông báo lỗi. Tránh email, số điện thoại, access token, session secret hoặc thông tin định danh nhạy cảm. Ưu tiên mã nội bộ không có ý nghĩa nghiệp vụ và giới hạn quyền truy cập hệ thống cache.

### Va chạm khi nối chuỗi và dữ liệu nhập tùy ý

Phép nối không phân tách có thể va chạm:

```text
tenant="ab", user="c"  -> "abc"
tenant="a",  user="bc" -> "abc"
```

Ngay cả phép nối với dấu `:` cũng khó giải mã nếu ID được phép chứa `:` hoặc các ký tự điều khiển. Các lựa chọn đáng tin cậy gồm **UUID dạng chuẩn**, mã nội bộ đã giới hạn ký tự, **độ dài kèm theo giá trị**, hoặc mã hóa các thành phần bằng Base64url có quy tắc thống nhất. Đừng tự dùng một hàm `replace(":", "_")` vì nhiều đầu vào khác nhau có thể biến thành cùng một kết quả.

Nếu cần băm bộ lọc truy vấn lớn, hãy **chuẩn hóa dữ liệu đầu vào trước khi băm** (thứ tự field, kiểu, định dạng ngày giờ, khoảng trắng) và dùng hàm băm phù hợp với mức rủi ro va chạm; bản băm không thay thế kiểm tra tenant và quyền. Đừng tạo một key mới cho cùng truy vấn chỉ vì JSON được serialize theo thứ tự khác.

## 5. Ví dụ tạo khóa trong Java và Spring Cache

Giả sử mã tenant và mã người dùng là UUID nội bộ. Hàm sau tạo key chỉ từ ba giá trị đã được chuẩn hóa; danh sách ngôn ngữ được giới hạn để tránh key phát sinh vô hạn từ header tùy ý:

```java
package com.example.cache;

import java.util.Set;
import java.util.UUID;

public final class CacheKeys {
    private static final Set<String> SUPPORTED_LANGUAGES =
            Set.of("vi-VN", "en-US");

    private CacheKeys() {}

    public static String userProfile(UUID tenantId, UUID subjectUserId,
                                     String languageTag) {
        if (tenantId == null || subjectUserId == null) {
            throw new IllegalArgumentException("tenant/user must be set");
        }
        if (!SUPPORTED_LANGUAGES.contains(languageTag)) {
            throw new IllegalArgumentException("Unsupported language");
        }
        return "profile:v3:t:" + tenantId + ":u:" + subjectUserId
                + ":lang:" + languageTag;
    }
}
```

Khóa logic này cần được sử dụng **giống nhau ở mọi nơi**: đọc, ghi, cập nhật, invalidation và quan sát lỗi. Nếu một nhánh đặt `tenantId` trước còn nhánh khác bỏ qua `tenantId`, hệ thống sẽ tạo hai tập khóa không tương thích và làm giảm tính đúng đắn của invalidation.

### Quy trình đúng: phân quyền trước, đọc cache sau

```mermaid
flowchart TD
    A[Nhận request và danh tính đã xác thực] --> B{Actor được phép truy cập tenant và subject?}
    B -->|Không| F[Từ chối theo chính sách phân quyền]
    B -->|Có| C[Tạo key theo tenant, subject và biến thể]
    C --> D{Cache hit?}
    D -->|Có| E[Trả dữ liệu đã được cho phép]
    D -->|Không| G[Đọc nguồn với điều kiện tenantId và userId]
    G --> H[Ghi cache theo key đã chọn]
    H --> E
```

Ví dụ minh họa hai lớp tách biệt: **lớp ứng dụng** kiểm tra quyền; **lớp đọc cache** chỉ được gọi sau khi kiểm tra. Cấu hình Redis/Caffeine cụ thể được lược bỏ để tập trung vào ranh giới trách nhiệm.

```java
// Lớp sử dụng: gọi cho cả cache hit và cache miss.
@Service
public class ProfileService {
    private final AccessPolicy accessPolicy;
    private final CachedProfileReader cachedReader;

    public ProfileDto getProfile(Actor actor, UUID tenantId,
                                 UUID subjectUserId, String languageTag) {
        accessPolicy.requireCanReadProfile(actor, tenantId, subjectUserId);
        return cachedReader.read(tenantId, subjectUserId, languageTag);
    }
}

// Bean khác để Spring Cache proxy thực sự chặn lời gọi.
@Service
public class CachedProfileReader {
    private final ProfileRepository repository;

    @Cacheable(cacheNames = "profileV3",
        key = "T(com.example.cache.CacheKeys).userProfile(#p0, #p1, #p2)",
        unless = "#result == null")
    public ProfileDto read(UUID tenantId, UUID subjectUserId, String languageTag) {
        return repository.findByTenantIdAndUserId(tenantId, subjectUserId)
                .map(profile -> toDto(profile, languageTag))
                .orElse(null);
    }
}
```

Mã Java trên là **minh họa cấu trúc**, không phải dự án biên dịch độc lập: cần khai báo dependency, constructor, kiểu `Actor`, `ProfileDto`, `ProfileRepository` và xử lý lỗi theo dự án. `#p0`, `#p1`, `#p2` là tham số phương thức theo vị trí, giúp ví dụ không phụ thuộc tên tham số được lưu trong bytecode. Hàm `toDto` chỉ nên tạo các trường **không phụ thuộc người xem**; dữ liệu phụ thuộc người xem phải được tách hoặc thêm chiều phù hợp vào key.

**Vì sao phải phân quyền ngoài `CachedProfileReader`?** Một phương thức được `@Cacheable` bao quanh có thể trả cache hit mà không thực thi phần thân phương thức. Đừng đặt toàn bộ logic phân quyền trong phần thân của chính phương thức có `@Cacheable` rồi tin rằng nó được chạy cho mọi request. Với cấu hình AOP phức tạp, đừng dựa vào thứ tự của hai annotation để suy ra an toàn; đảm bảo mọi đường gọi, kể cả gọi nội bộ và đường gọi trực tiếp tới reader, đi qua một ranh giới kiểm tra quyền đã được thiết kế và kiểm thử.

Ngoài ra, **repository vẫn phải lọc theo `tenantId`**. Cache key đúng không bù được truy vấn SQL sai. Nếu `findById(userId)` vô tình lấy bản ghi từ tenant khác, ứng dụng sẽ lưu **sai giá trị dưới một key có vẻ hợp lệ**.

### Khi dùng Redis với Spring Cache

Trong ví dụ, `profileV3` là tên cache; RedisCacheManager của Spring thường thêm tiền tố tên cache và bộ phân tách vào khóa Redis thực tế (phụ thuộc cấu hình serializer/prefix). Vì vậy, một khóa logic `profile:v3:t:...` có thể trở thành `profileV3::profile:v3:t:...`. Cần kiểm tra cấu hình thực tế thay vì giả định rằng mẫu trong tài liệu chính là byte key trên Redis.

Trong **Caffeine** chạy trong từng instance, cùng một key không tự đồng bộ giá trị và invalidation giữa các instance. Trong **Redis dùng chung**, nhiều instance có thể đọc cùng một key nên việc thiếu `tenantId` sẽ ảnh hưởng rộng hơn. Hai lựa chọn đều cần cùng quy tắc tạo key và kiểm tra quyền.

## 6. Vấn đề đặc biệt: một người dùng thuộc nhiều tenant

Giả sử người dùng toàn cục `person-7` thuộc hai tổ chức:

```text
tenant-A / person-7 -> vai trò kế toán, ngôn ngữ vi-VN
tenant-B / person-7 -> vai trò người xem, ngôn ngữ en-US
```

Nếu dùng key `profile:person-7`, ứng dụng có thể lấy sai sở thích, trạng thái thành viên hoặc quyền tổ chức. **ID người dùng có tính duy nhất toàn hệ thống không làm `tenantId` trở nên dư thừa** nếu giá trị chứa dữ liệu thuộc từng tenant.

Hãy tách các loại dữ liệu nếu miền nghiệp vụ cho phép:

```text
globalIdentity:v1:user:person-7                # Thuộc tính toàn cục, do identity service quản lý
tenantMembership:v2:t:tenant-A:u:person-7       # Thành viên ở A
tenantMembership:v2:t:tenant-B:u:person-7       # Thành viên ở B
tenantPreferences:v1:t:tenant-A:u:person-7      # Sở thích trong A
tenantPreferences:v1:t:tenant-B:u:person-7      # Sở thích trong B
```

Không đưa trạng thái phân quyền vừa bị thu hồi vào cache thời gian dài rồi dùng như bằng chứng cấp quyền. Có thể cache dữ liệu membership để hiển thị, nhưng **quyết định bảo mật** cần cơ chế xác minh mới đủ theo giới hạn thu hồi quyền của nghiệp vụ. Tùy mô hình quyền, có thể dùng phiên bản chính sách, token ngắn hạn, danh sách thu hồi hoặc kiểm tra tại dịch vụ có thẩm quyền.

## 7. Ngữ cảnh tenant phải được xác minh và truyền xuyên suốt

Ứng dụng thường nhận tenant từ route `/tenants/{tenantId}`, subdomain hoặc header `X-Tenant-Id`. Những giá trị này chỉ thể hiện **tenant mà người gọi yêu cầu**, chưa chứng minh họ được quyền truy cập. Quy trình an toàn là:

1. Xác thực người gọi bằng cơ chế phù hợp.
2. Xác định tenant được yêu cầu, kiểm tra actor thuộc tenant đó hoặc có quyền được ủy nhiệm rõ ràng.
3. Kiểm tra quyền truy cập **tài nguyên cụ thể** (`subjectUserId`, vai trò, chính sách, quyền theo trường).
4. Truyền `tenantId` đã được xác nhận vào lớp tạo key và truy vấn nguồn.
5. Chỉ trả dữ liệu sau khi kiểm tra quyền thành công, kể cả khi cache hit.

Nếu dùng `ThreadLocal` để giữ tenant context trong Java, phải xử lý việc **dọn ngữ cảnh sau request** và truyền đúng context qua tác vụ bất đồng bộ. Trong môi trường reactive, scheduler hoặc worker, ngữ cảnh không tự động đi theo mọi thread; cần cơ chế truyền ngữ cảnh phù hợp với framework. **Rơi mất hoặc rò tenant context giữa các request có thể tạo key sai dù hàm ghép key đúng.**

Tránh tự động thay `tenantId` thiếu thành `default` trong cache dùng chung. Khi ngữ cảnh tenant bắt buộc mà bị thiếu, nên trả lỗi rõ ràng thay vì gộp nhiều tenant vào một không gian tên mặc định.

## 8. Invalidation đúng tenant, đúng người dùng, đúng biến thể

Giả sử `tenant-A/user-42` cập nhật tên hiển thị. Ứng dụng có hai phiên bản ngôn ngữ và một cache danh sách thành viên:

```text
profile:v3:t:tenant-A:u:user-42:lang:vi-VN
profile:v3:t:tenant-A:u:user-42:lang:en-US
members:v2:t:tenant-A:page:1:sort:name

profile:v3:t:tenant-B:u:user-42:lang:vi-VN  # tenant B, phải độc lập
```

Nếu chỉ xóa khóa `lang:vi-VN` thì bản `en-US` vẫn cũ. Nếu xóa theo một mẫu không gắn tenant, ta có thể xóa nhầm cache B hoặc làm tăng tải cho toàn hệ thống. Thay đổi tên cũng có thể làm danh sách đã cache sai thứ tự/sai nội dung.

### Thiết kế invalidation theo sự kiện

```text
Event: UserProfileChanged
  tenantId = tenant-A
  subjectUserId = user-42
  version = 18

Consumer:
  - xác định các biến thể profile của tenant-A/user-42
  - xóa hoặc làm mới chúng với quy tắc kiểm soát version
  - làm mất hiệu lực các danh sách phụ thuộc trong tenant-A
  - không đụng tới tenant-B/user-42
```

Thông báo nên phát **sau khi giao dịch nguồn đã commit**; nếu không được phép bỏ sót, cân nhắc outbox giao dịch hoặc cơ chế tương đương. Consumer cần chịu được thông báo trùng và sai thứ tự, đồng thời không nạp phiên bản cũ từ read replica chưa đồng bộ.

Trong Spring Cache, `@CacheEvict(cacheNames="profileV3", key=...)` có thể loại đúng một biến thể nếu key giống hệt nhánh đọc. Tuy nhiên, `@CacheEvict(allEntries=true)` trên cache dùng chung sẽ xóa **tất cả tenant và người dùng** trong vùng đó; chỉ dùng khi chủ đích thực sự là làm lạnh toàn vùng và tải nguồn có thể chịu được. Phương thức cập nhật nghiệp vụ cần lưu ý thời điểm commit và không chỉ dựa vào việc một eviction được gọi thành công.

**Không chạy `KEYS prefix*` thường xuyên trên Redis production** để tìm tất cả khóa của một tenant: lệnh `KEYS` có thể gây nghẽn trên kho khóa lớn. `SCAN` phân trang ít chặn hơn nhưng vẫn có chi phí và không thay thế thiết kế chỉ mục khóa, namespace version hoặc bản đồ phụ thuộc. Khi cần xóa tenant, có thể dùng vùng cache riêng, tập chỉ mục các khóa theo tenant, version trong key hoặc job dọn dẹp có giới hạn tốc độ và quan sát được.

## 9. TTL, eviction và dung lượng trong hệ nhiều tenant

Phân tách key giúp đúng dữ liệu, nhưng số mục cache có thể tăng nhanh. Ví dụ giả định:

```text
100 tenant × 5.000 user/tenant × 3 biến thể/người = 1.500.000 mục
Giá trị trung bình 2 KiB/mục -> khoảng 2,86 GiB dữ liệu thô
```

Con số trên **chưa tính bộ nhớ cho key, metadata, cấu trúc Redis/Caffeine, bộ phân bổ và sao chép**. Nếu một tenant tạo lượng biến thể bất thường, tenant đó có thể chiếm phần lớn bộ nhớ, làm eviction dữ liệu của các tenant khác (**noisy neighbor**).

Các biện pháp cần cân nhắc:

- **Giới hạn cardinality:** chỉ cache các biến thể thực sự được sử dụng, chuẩn hóa locale, sort/filter và giới hạn page size; không cache vô hạn mọi tổ hợp query string.
- **TTL theo loại dữ liệu:** hồ sơ ít đổi có thể khác cấu hình quyền phải thu hồi nhanh. TTL dài không bù cho invalidation thiếu; TTL ngắn không bảo đảm an toàn của thao tác nhạy cảm.
- **Giới hạn dung lượng/weight:** Caffeine hỗ trợ giới hạn cục bộ qua `maximumSize` hoặc `maximumWeight`; Redis có chính sách giới hạn bộ nhớ và eviction tùy cấu hình. Hãy kiểm tra hành vi eviction thực tế.
- **Công bằng giữa tenant:** xét quota, giới hạn tần suất, phân vùng key hoặc cụm/vùng cache riêng cho tenant có yêu cầu tách biệt và mức sử dụng lớn.
- **Kiểm soát cold start/cache stampede:** khi nhiều key cùng hết hạn hoặc một tenant lớn bị invalidation hàng loạt, dùng giới hạn đồng thời, coalescing/single-flight, jitter TTL và đường fallback kiểm soát tải nguồn.

Redis Cluster có cú pháp **hash tag** `{...}` để định vị các key vào cùng slot. Đưa toàn bộ key của một tenant lớn vào một hash tag có thể tạo điểm nóng một slot/nút. Chỉ dùng cùng slot khi có nhu cầu thao tác đa key cần đồng định vị và đã đánh giá phân bố tải; **phân tách tenant trong tên key không đòi hỏi gom tenant vào cùng slot**.

## 10. Lỗi riêng của negative caching và dữ liệu phân quyền

Cache kết quả “không tìm thấy” có thể giảm truy vấn lặp nhưng dễ làm sai phạm vi:

```text
Sai:   missingUser:user-42
Đúng:  missingUser:v1:t:tenant-A:u:user-42
```

Một tài nguyên không tồn tại trong tenant A có thể tồn tại trong tenant B. Nếu negative key thiếu tenant, kết quả `not found` của A có thể che mất bản ghi hợp lệ ở B. Khi dữ liệu mới được tạo, phải invalidation các negative key liên quan; negative TTL thường cần ngắn và được lựa chọn theo tần suất tạo dữ liệu.

**Không cache kết quả `403 Forbidden` như thể đó là `404 Not Found` dùng chung**, và không biến quyền truy cập đã bị từ chối của một actor thành sự thật toàn cục cho tenant hay user khác. Cần phân biệt:

```text
404: tài nguyên không tồn tại trong phạm vi tra cứu có thẩm quyền
403: actor hiện tại không được phép truy cập tài nguyên này
```

Tùy chính sách bảo mật, giao diện có thể cố ý không tiết lộ tài nguyên tồn tại hay không, nhưng lớp phân quyền và cache vẫn phải giữ đúng ngữ nghĩa nội bộ. Quyền có thể thay đổi thường xuyên; nếu cache một quyết định truy cập, key phải chứa **đầy đủ ngữ cảnh quyết định** và có cơ chế vô hiệu hóa ngay khi chính sách/quan hệ thay đổi theo yêu cầu an toàn. Với nhiều hệ thống, kiểm tra quyền bằng nguồn đáng tin cậy cho mỗi thao tác quan trọng sẽ đơn giản và an toàn hơn.

## 11. Kiểm chứng bằng ma trận tình huống

Trước khi coi một chiến lược key là hoàn chỉnh, tối thiểu phải kiểm chứng các trường hợp:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tenant A và B có cùng `userId` | Hai key khác nhau; đọc B không nhận bản ghi A ngay cả khi cache A đã nóng |
| Cùng người có mặt trong hai tenant với quyền khác nhau | Phản hồi, cấu hình và quyền không lẫn giữa tenant |
| Hai actor trong cùng tenant xem cùng hồ sơ | Cùng dùng bản dữ liệu trung tính nếu được phép; dữ liệu cá nhân hóa được tách đúng |
| Actor không có quyền, key đã tồn tại | Vẫn bị từ chối; cache hit không bỏ qua kiểm tra quyền |
| Đọc cache miss | Truy vấn nguồn bắt buộc có `tenantId`; không ghi nhầm dữ liệu tenant khác |
| Đọc với `vi-VN` và `en-US` | Hai biến thể riêng nếu nội dung khác nhau; locale chưa hỗ trợ không tạo key tùy ý |
| Cập nhật hồ sơ tenant A | Các biến thể và danh sách phụ thuộc của A được làm mới; cache B không bị tác động |
| Tạo user sau một lần `not found` | Negative cache được vô hiệu hóa hoặc hết hạn trong giới hạn đã cam kết |
| Thay đổi quyền/thu hồi quyền khi cache nóng | Không tiếp tục tiết lộ nội dung chỉ vì bản cache cũ còn sống |
| Mất ngữ cảnh tenant trong tác vụ bất đồng bộ | Trả lỗi/không cho phép thao tác, không fallback sang tenant mặc định |
| Một tenant có tải rất lớn | Giới hạn bộ nhớ và tải nguồn bảo vệ các tenant còn lại theo mục tiêu vận hành |

Khi đo hiệu quả, theo dõi **hit/miss rate, p95/p99 latency, dung lượng cache, eviction, tải lên nguồn, lỗi invalidation và độ cũ dữ liệu**. Không nên gắn `tenantId` hoặc `userId` của hàng triệu thực thể thành label Prometheus riêng vì gây cardinality cao; có thể gộp theo loại tenant, gói dịch vụ hoặc dùng phân tích log/tracing có kiểm soát để điều tra tenant cụ thể. Log phải được lọc dữ liệu nhạy cảm và phân quyền truy cập.

## 12. Quy trình áp dụng cho một endpoint mới

Giả sử bạn cần cache `GET /tenants/{tenantId}/users/{userId}/preferences?lang=vi-VN`:

1. **Xác định bản chất giá trị:** tùy chọn người dùng trong tenant, có thể khác theo `lang`.
2. **Xác định nguồn có thẩm quyền:** repository/truy vấn lấy bằng **cả `tenantId` và `userId`**.
3. **Kiểm tra actor:** xác thực và xác minh quyền đọc tài nguyên trong tenant được yêu cầu.
4. **Chuẩn hóa chiều biến thiên:** kiểm tra UUID, chuẩn hóa locale và chọn schema version.
5. **Tạo khóa:** ví dụ `preferences:v2:t:<tenantId>:u:<userId>:lang:vi-VN` với mã định danh an toàn.
6. **Chọn TTL và chính sách lỗi:** mức stale phải phù hợp tác động của tùy chọn; quyết định khi Redis lỗi thì đọc nguồn hay trả lỗi.
7. **Lập bản đồ invalidation:** thay đổi một tùy chọn phải làm hết hiệu lực mọi biểu diễn liên quan trong đúng tenant và người dùng.
8. **Đo và thử tình huống đối kháng:** thử va chạm tenant, cache hit khi bị từ chối quyền, miss từ DB, đa ngôn ngữ, cold cache và tải đồng thời.

Điểm cần ghi nhớ là **khóa cache phải mô tả chính xác phạm vi của giá trị đang lưu**, còn **phân quyền và truy vấn nguồn phải thực sự cưỡng chế phạm vi đó**. Khi thiết kế đúng ba lớp này, cache theo tenant và người dùng mới vừa giúp giảm độ trễ và tải dữ liệu, vừa tránh lẫn dữ liệu giữa khách hàng, hỗ trợ TTL/invalidation có kiểm soát và mở rộng được với Caffeine, Redis hoặc Spring Cache.
