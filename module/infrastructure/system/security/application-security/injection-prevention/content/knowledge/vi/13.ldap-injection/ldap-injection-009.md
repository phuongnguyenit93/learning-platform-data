# LDAP error handling: xử lý lỗi an toàn để không biến directory thành điểm yếu bảo mật

## 1. Vì sao xử lý lỗi LDAP là một phần của phòng chống injection?

**LDAP** (*Lightweight Directory Access Protocol*) là giao thức truy vấn và quản lý thông tin thư mục, thường được dùng để tìm tài khoản, xác thực danh tính, tra cứu nhóm và đồng bộ hồ sơ người dùng. Trong hệ thống thực tế, ứng dụng có thể gửi yêu cầu `Bind`, `Search`, `Compare` hoặc `Modify` đến một LDAP directory như Active Directory hay OpenLDAP. Thông tin trả về gồm kết quả thành công, lỗi giao thức, lỗi quyền truy cập, lỗi dữ liệu, lỗi kết nối và giới hạn tài nguyên.

**LDAP error handling** là thiết kế cách phát hiện, phân loại, phản hồi, ghi log và phục hồi trước các lỗi ấy. Trong module *Injection Prevention*, chủ đề này quan trọng vì một đầu vào không tin cậy có thể bị nội suy vào **LDAP search filter** hoặc **Distinguished Name (DN)**, khiến directory xử lý nó như cú pháp. Nếu ứng dụng còn xử lý lỗi thiếu nhất quán, kẻ tấn công có thể:

- Dùng lỗi và thời gian phản hồi để suy đoán tài khoản, DN, nhóm hoặc cấu trúc thư mục.
- Gây lỗi filter, timeout hoặc vượt giới hạn tài nguyên rồi lợi dụng cơ chế **fallback mở quyền**.
- Khiến ứng dụng coi kết quả tìm kiếm **chưa đầy đủ** là đủ điều kiện cấp quyền.
- Tìm hiểu thông tin nội bộ qua thông báo lỗi thô, diagnostic message hoặc log chứa dữ liệu nhạy cảm.
- Kích hoạt retry vô hạn, lỗi tải directory hoặc cơ chế bỏ qua xác thực khi LDAP gặp sự cố.

**Nguyên tắc trung tâm:** Lỗi LDAP không được làm thay đổi ranh giới tin cậy. Đầu vào người dùng luôn phải được xử lý như dữ liệu; quyết định xác thực/phân quyền phải yêu cầu bằng chứng thành công rõ ràng; các lỗi hạ tầng phải được báo đúng loại nhưng **không trở thành đường vòng để cấp quyền**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt *không tìm thấy*, *thông tin xác thực không hợp lệ*, *bị từ chối quyền*, *lỗi cú pháp* và *directory tạm thời không sẵn sàng*.
2. Hiểu LDAP result codes và ngoại lệ của thư viện client, không ánh xạ tất cả về một câu trả lời.
3. Ngăn **LDAP injection** bằng filter escaping/parameterization, DN handling đúng ngữ cảnh, kết hợp lỗi an toàn.
4. Thiết kế đăng nhập và kiểm tra nhóm theo nguyên tắc **fail closed**, không tiết lộ tài khoản và không cấp quyền từ kết quả không đầy đủ.
5. Áp dụng timeout, giới hạn kết quả, retry có kiểm soát, referral policy và quan sát hệ thống.
6. Viết kiểm thử xác minh cả phản hồi bên ngoài lẫn side effect, hành vi xác thực và phân quyền.

## 2. Những lớp lỗi khác nhau trong một yêu cầu LDAP

Đừng gom mọi lỗi thành “không có user” hoặc “sai mật khẩu”. Một truy vấn LDAP có thể thất bại ở nhiều tầng:

| Lớp lỗi | Ví dụ | Ý nghĩa và phản ứng an toàn |
| --- | --- | --- |
| **Input contract** | `uid` quá dài, không đúng kiểu, chứa ký tự ngoài contract | Từ chối trước khi gọi LDAP; không thử tự sửa giá trị để làm query chạy |
| **Filter/DN construction** | Filter có dấu ngoặc hoặc escape sai; DN không hợp lệ | Xem là lỗi lập trình/cấu hình nếu dùng API an toàn; không gửi thẳng nội dung filter ra client |
| **Authentication** | Bind với mật khẩu sai, tài khoản không thể bind | Thất bại xác thực; trả thông báo đăng nhập chung để tránh user enumeration |
| **Authorization** | Search account thiếu quyền xem entry/attribute hoặc thao tác sửa | Không cấp quyền; sửa quyền của service account theo nhu cầu thực tế |
| **Lookup semantics** | Search trả 0 entry, nhiều entry, thiếu attribute bắt buộc | Phân loại theo contract; nhiều match không được chọn tùy tiện match đầu tiên |
| **Transport/TLS** | DNS, timeout mạng, lỗi TLS/certificate, mất kết nối | Lỗi phụ thuộc hạ tầng; không fallback sang xác thực yếu hơn |
| **Giới hạn LDAP** | `timeLimitExceeded`, `sizeLimitExceeded`, `adminLimitExceeded` | Kết quả có thể chưa đầy đủ; không dùng để khẳng định không có người dùng/không thuộc nhóm |
| **Referral** | Server trả liên kết tới directory khác | Chỉ đi theo referral theo chính sách tin cậy, tránh lộ credential và truy vấn ra ngoài phạm vi |
| **Concurrency/operation** | Connection pool hết, directory quá tải, lỗi khi cập nhật | Retry có điều kiện; không thực hiện side effect trùng hoặc bỏ qua kiểm tra quyền |

### “Không tìm thấy” không đồng nghĩa “directory hỏng”

Một search hoàn tất **thành công** với 0 kết quả thường có nghĩa không có entry khớp trong **search base**, scope, filter và tập dữ liệu mà caller được phép thấy. Nó không chứng minh người dùng đó không tồn tại ở mọi directory, hoặc không tồn tại ở nơi caller thiếu quyền.

Ngược lại, nếu request nhận timeout, limit exceeded hoặc kết quả còn dang dở, hệ thống **chưa có bằng chứng đầy đủ** để khẳng định 0 kết quả hay không thuộc nhóm. Nếu application authorization mặc định “không thấy nhóm nguy hiểm nên cho phép” thì lỗi tải sẽ biến thành bypass.

### Phân biệt lỗi của máy chủ và exception phía client

LDAP server thường trả một **LDAPResult** kèm `resultCode` và có thể có `diagnosticMessage`. Một thư viện như Java JNDI, Spring LDAP hoặc client khác sẽ chuyển kết quả đó thành exception; lỗi kết nối có thể phát sinh **trước khi có resultCode từ server**. Không nên giả định mọi exception đều có mã LDAP tương ứng, hoặc mọi thư viện đều ánh xạ cùng một mã theo cùng cách.

## 3. Những LDAP result codes quan trọng đối với bảo mật

Các mã sau mang ý nghĩa thông dụng theo mô hình LDAP; tình huống và diagnostic chi tiết có thể khác giữa các sản phẩm, phiên bản và operation.

| LDAP result code | Giá trị số | Khi nào đáng chú ý | Xử lý phù hợp |
| --- | ---: | --- | --- |
| `success` | 0 | Operation hoàn tất thành công | Chỉ xem là thành công **của operation đó**; kiểm tra dữ liệu và quyền nghiệp vụ tiếp |
| `timeLimitExceeded` | 3 | Server ngừng search vì giới hạn thời gian | Không dùng kết quả như toàn bộ directory; xem là lỗi chưa hoàn tất |
| `sizeLimitExceeded` | 4 | Search bị giới hạn số entry | Không tùy tiện lấy phần kết quả rồi cấp quyền |
| `compareFalse` / `compareTrue` | 5 / 6 | Kết quả logic của `Compare` | Đây là kết quả so sánh, không phải sự cố hạ tầng; không suy thêm quyền |
| `referral` | 10 | Server hướng tới directory khác | Theo policy về referral và trust; không tự follow đến đích tùy ý |
| `adminLimitExceeded` | 11 | Vượt giới hạn tài nguyên/chính sách server | Không suy rằng kết quả là âm tính; hạn chế query và điều tra |
| `constraintViolation` | 19 | Dữ liệu không phù hợp ràng buộc directory | Kiểm tra contract và schema; không phản hồi chi tiết nội bộ |
| `noSuchObject` | 32 | DN/đối tượng không tồn tại trong bối cảnh operation | Không tiết lộ cây DN; xem context search/base/authorization |
| `invalidDNSyntax` | 34 | DN không tuân cú pháp LDAP DN | Sửa DN builder; không ghép DN từ raw string |
| `invalidCredentials` | 49 | Thông tin xác thực Bind không được chấp nhận | Thông báo xác thực chung; không tiết lộ AD diagnostic subcode |
| `insufficientAccessRights` | 50 | Bind identity không được cấp quyền thực hiện operation | Fail closed; kiểm tra ACL và phân tách service role |
| `busy` | 51 | Directory đang bận | Retry ngắn, có backoff nếu an toàn; không bypass |
| `unavailable` | 52 | Directory hiện không sẵn sàng | Báo lỗi dịch vụ có kiểm soát; circuit breaker và health monitoring |
| `unwillingToPerform` | 53 | Server từ chối thao tác theo chính sách/trạng thái | Không coi là sai mật khẩu hay lỗi kết nối mặc định |
| `protocolError` | 2 | Lỗi giao thức/định dạng yêu cầu ở cấp LDAP | Điều tra code hoặc cấu hình; không để lỗi lộ chi tiết ra ngoài |

Các mã khác cũng có thể quan trọng, chẳng hạn `operationsError`, `objectClassViolation`, `invalidAttributeSyntax` và lỗi authentication-specific khác. Bảng không thay thế tài liệu giao thức và vendor; mục đích là cho thấy **những lỗi khác bản chất phải dẫn tới những quyết định bảo mật khác nhau**.

**Chú ý thực tế với Active Directory:** `diagnosticMessage` cho `invalidCredentials` đôi khi chứa mã phụ hoặc thông tin trạng thái tài khoản. Dù hữu ích để chẩn đoán vận hành trong phạm vi quyền hạn, nội dung này **không được trả về cho người đăng nhập** hoặc dùng làm API contract công khai. Có thể log loại lỗi nội bộ đã được chuẩn hóa với kiểm soát truy cập, thay vì nguyên văn diagnostic có dữ liệu nhận dạng.

## 4. Threat model: lỗi LDAP có thể bị biến thành tín hiệu hoặc bypass

Một luồng xác thực/tra cứu LDAP thông dụng:

```mermaid
flowchart TD
    A["Input chưa tin cậy: username, nhóm, tenant"] --> B["Parse + validate theo contract"]
    B --> C["Xây filter bằng API có escaping / substitution"]
    C --> D["Search bằng service identity ít quyền"]
    D --> E{"Kết quả hoàn chỉnh?"}
    E -->|"Không: timeout/limit/referral/error"| X["Không cấp quyền; báo lỗi an toàn"]
    E -->|"Có"| F{"Số entry và thuộc tính đúng contract?"}
    F -->|"0 hoặc không hợp lệ"| N["Không tìm thấy / không đủ bằng chứng"]
    F -->|"Đúng"| G["Xác thực/kiểm tra quyền độc lập"]
    G --> H{"Được phép?"}
    H -->|"Có"| I["Tiếp tục tác vụ"]
    H -->|"Không"| Y["Từ chối"]
```

Các kịch bản đáng lưu ý:

1. **Filter injection:** ứng dụng nối `username` vào `(uid=...)` mà không escape. Kẻ tấn công đưa ký tự đặc biệt để sửa cấu trúc filter, có thể làm search khớp nhiều entry ngoài ý định.
2. **Error-based enumeration:** trường đăng nhập báo “không có user”, “sai password”, “tài khoản bị khóa” với thông báo/HTTP status khác nhau, cho phép đoán tên tài khoản.
3. **Fail-open fallback:** khi LDAP `unavailable`, hệ thống bỏ qua bước kiểm tra nhóm hoặc cho phép một “emergency role” không được kiểm soát.
4. **Partial result authorization:** search nhóm bị `sizeLimitExceeded` nhưng code vẫn lấy entry đầu tiên và coi là kết quả đáng tin cho quyết định cấp quyền.
5. **Information leakage:** client nhận nguyên `matchedDN`, filter, hostname nội bộ, schema, stack trace hoặc chi tiết kết nối TLS.
6. **Retry amplification:** một input được thiết kế để gây query đắt/timeout khiến client retry liên tục, khuếch đại tải trên directory.
7. **Referral abuse:** thư viện tự follow referral sang endpoint không được tin cậy, có nguy cơ gửi truy vấn hoặc credential ra ngoài phạm vi.

Điểm chung là **kết quả lỗi trở thành một phần của bề mặt tấn công**. Xử lý lỗi an toàn phải bảo vệ cả quyết định quyền, metadata phản hồi và tài nguyên directory.

## 5. Fail closed: xác thực và phân quyền chỉ thành công khi có bằng chứng hợp lệ

*Fail closed* nghĩa là khi không đủ thông tin để kết luận một hành động được phép, ứng dụng **không cấp quyền mới** và không thực hiện hành động được bảo vệ. Nó **không** có nghĩa phải che giấu mọi lỗi hạ tầng bằng thông báo “sai mật khẩu”.

| Kết quả LDAP | Đối với đăng nhập | Đối với kiểm tra nhóm/quyền |
| --- | --- | --- |
| User not found theo search hoàn chỉnh | Trả thất bại đăng nhập chung | Không cấp quyền |
| Bind user trả `invalidCredentials` | Trả thất bại đăng nhập chung | Không cấp quyền |
| Bind/search thành công, policy không cho phép | Từ chối theo policy | Không cấp quyền |
| Server `busy` hoặc `unavailable` | Tạm thời không thể xác minh; không phát session mới | Không chuyển thành `ALLOW`; báo lỗi hạ tầng |
| Timeout, referral chưa xử lý hoặc search partial | Chưa xác minh xong; không phát session mới | Không suy quyền từ kết quả không đầy đủ |
| Lỗi filter/DN/config | Không tự “bỏ điều kiện” để tiếp tục | Không cấp quyền; log sự cố kỹ thuật |

Một lỗi cực kỳ nguy hiểm:

```java
// KHÔNG AN TOÀN: directory lỗi lại cho phép người dùng.
try {
    return directoryService.isMemberOf(userId, "admins");
} catch (Exception ex) {
    return true; // Fail open: mọi lỗi trở thành ALLOW.
}
```

Cách phân loại an toàn hơn:

```java
// Pseudocode: kết quả quyền chỉ có ALLOW nếu kiểm tra hoàn tất thành công.
try {
    return directoryService.isMemberOf(userId, "admins")
        ? Decision.ALLOW
        : Decision.DENY;
} catch (DirectoryUnavailableException ex) {
    auditDirectoryUnavailable(ex); // Không ghi password/filter thô.
    return Decision.ERROR;          // Không phải ALLOW hoặc DENY do policy.
} catch (DirectoryQueryException ex) {
    auditDirectoryQueryFailure(ex);
    return Decision.ERROR;
}
```

Ở đây `DirectoryUnavailableException`, `DirectoryQueryException` và `Decision` là các loại minh họa cần được định nghĩa trong ứng dụng. Lớp gọi phải quy định **`Decision.ERROR` không cho phép hành động**. Khi đáp ứng HTTP, có thể trả lỗi dịch vụ tạm thời thay vì lỗi authorization; điều quan trọng là không cấp quyền và không kích hoạt thao tác nhạy cảm.

### Có nên dùng dữ liệu cache khi directory mất kết nối?

Cache có thể cần cho độ sẵn sàng, nhưng **không phải bằng chứng quyền mới được cấp**. Nếu sản phẩm cho phép sử dụng claim/role đã phát hành trước đó khi LDAP tạm ngừng, phải có chính sách rõ về TTL, nguồn phát hành, chữ ký, khả năng thu hồi và thao tác nào được phép hoạt động với dữ liệu cũ. Không tạo cơ chế “LDAP lỗi nên cache cuối cùng mặc định là admin” và không gia hạn quyền vô thời hạn.

### Session đã phát hành thì sao?

Một lỗi kiểm tra lại LDAP không nhất thiết đồng nghĩa mọi phiên đang tồn tại đều bị hủy ngay lập tức: điều này phụ thuộc mô hình session, độ tươi của quyền và chính sách rủi ro. Nhưng **không được cấp thêm hoặc nâng quyền** khi bước kiểm tra bắt buộc thất bại. Với thao tác đặc quyền hoặc dữ liệu đặc biệt nhạy cảm, có thể yêu cầu xác minh lại và không sử dụng quyền cache khi directory không sẵn sàng.

## 6. Chuyển lỗi thành phản hồi công khai mà không tiết lộ thông tin

Directory thường trả chi tiết phục vụ vận hành: DN đã khớp một phần, thông tin lỗi bind, host, tổ chức OU, tên thuộc tính hoặc trạng thái tài khoản. Không đưa nguyên văn `diagnosticMessage`, `matchedDN`, thông tin kết nối hay stack trace ra HTTP response.

Một thiết kế API có thể dùng mã lỗi **ổn định, ít thông tin nhạy cảm**, trong khi log nội bộ có đủ correlation ID để điều tra:

| Tình huống tại backend | Phản hồi HTTP tham khảo | Thông tin công khai |
| --- | --- | --- |
| Request sai schema, ví dụ username không phải string | `400 Bad Request` | “Dữ liệu yêu cầu không hợp lệ” và mã trường nếu chính sách cho phép |
| Tên người dùng không tồn tại hoặc mật khẩu không đúng | `401 Unauthorized` | Cùng thông điệp “Thông tin đăng nhập không hợp lệ” |
| Người dùng xác thực nhưng không có quyền hành động | `403 Forbidden` | “Không có quyền thực hiện hành động” |
| Directory timeout, busy hoặc unavailable | `503 Service Unavailable` | “Dịch vụ xác thực tạm thời không khả dụng” và correlation ID |
| Lỗi code xây filter, cấu hình DN hoặc LDAP client | `500 Internal Server Error` hoặc mã lỗi hệ thống phù hợp | “Không thể xử lý yêu cầu” và correlation ID |
| Search gặp size/time limit, kết quả chưa hoàn tất | Thường `503` hoặc lỗi xử lý tùy kiến trúc | Không tiết lộ entry partial, không phát quyền |

Đây là **gợi ý thiết kế**, không phải ánh xạ bắt buộc của mọi giao thức API. Với các endpoint không phải đăng nhập, một kết quả **search thành công nhưng không có đối tượng** có thể là `404`; với endpoint đăng nhập công khai, việc phản hồi khác nhau cho “tên không có” và “password sai” dễ tạo oracle. Sản phẩm cần chọn contract phản hồi nhất quán theo nguy cơ, không đổi ý nghĩa lỗi để che lỗi vận hành.

### User enumeration qua nội dung và thời gian phản hồi

Một hệ thống có thể vô tình tiết lộ sự tồn tại tài khoản qua nhiều kênh:

- Thông báo “username không tồn tại” khác “password không đúng”.
- Mã HTTP, cấu trúc JSON, header, mã lỗi nội bộ hoặc redirect khác nhau.
- Thời gian xử lý: user không tồn tại chỉ cần search, user tồn tại thì thử Bind, dẫn tới độ trễ đo được.
- Các endpoint “quên mật khẩu”, đăng ký, kiểm tra nhóm hoặc tìm người dùng tiết lộ điều mà login cố che.
- Logging/monitoring công khai trả về account status cụ thể.

Trên bề mặt đăng nhập công khai, nên thống nhất phản hồi với các trường hợp sai thông tin xác thực. Rate limit, giám sát credential stuffing và chính sách timing/response hợp lý là các lớp bổ sung. **Không hứa thời gian phản hồi hoàn toàn hằng số**: LDAP, TLS, cache, mạng và hệ điều hành có độ trễ biến thiên. Mục tiêu là không cố ý tạo kênh phân biệt mạnh và không cung cấp diagnostic nhạy cảm.

Đối với hệ thống quản trị được cấp quyền, việc hiển thị trạng thái tài khoản chi tiết có thể là nhu cầu hợp lệ, nhưng phải qua authorization riêng. Không dùng cùng endpoint và response đó cho mọi người dùng Internet.

## 7. Lỗi cú pháp filter: tránh lỗi từ gốc bằng xây filter đúng API

LDAP search filter có cú pháp riêng. Một filter thông dụng:

```text
(&(objectClass=person)(uid=alice))
```

Nếu ứng dụng nối `username` trực tiếp:

```java
// KHÔNG AN TOÀN: giá trị username tham gia cấu trúc LDAP filter.
String filter =
    "(&(objectClass=person)(uid=" + untrustedUsername + "))";
NamingEnumeration<SearchResult> results =
    ctx.search("ou=people,dc=example,dc=org", filter, controls);
```

Các ký tự như `*`, `(`, `)`, dấu gạch chéo ngược và NUL có ý nghĩa đặc biệt trong LDAP search filter. Dữ liệu không được escape đúng có thể thay đổi ngữ nghĩa hoặc gây lỗi filter; đôi khi ứng dụng catch lỗi rồi vô tình thay filter chặt bằng filter rộng hơn. **Cách chữa lỗi filter không phải là thử lại bằng một filter ít ràng buộc hơn.**

### Filter escaping và DN escaping là hai thao tác khác nhau

Theo quy tắc filter string của LDAP, những ký tự đặc biệt cần được biểu diễn bằng escape ở ngữ cảnh **filter assertion value**. Ví dụ cách biểu diễn phổ biến:

| Ký tự dữ liệu | Escape trong LDAP filter assertion value |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL | `\00` |

Đây là các giá trị escape theo hex ở filter syntax (tham khảo nguyên tắc RFC 4515). Không nhầm chúng với escaping của **LDAP distinguished name** (DN), được quy định bằng các quy tắc khác cho dấu phẩy, dấu cộng, dấu bằng, ký tự đầu/cuối và các thành phần RDN (tham khảo RFC 4514).

**Không dùng HTML encoding, URL encoding hoặc SQL quoting làm hàm escape LDAP.** Chúng thuộc những ngữ cảnh khác. Nếu filter nhận được một chuỗi percent-encoded từ HTTP, tầng HTTP phải parse đúng contract trước; sau đó tầng LDAP xử lý assertion value theo cú pháp LDAP. Không chạy nhiều vòng decode/encode ngẫu nhiên để “thử sửa” filter lỗi.

### Ví dụ Java JNDI: truyền filter arguments thay vì ghép chuỗi

Java JNDI cung cấp overload `DirContext.search` nhận filter expression và `Object[] filterArgs`. Với LDAP provider phù hợp, nó thay giá trị vào vị trí đánh số và escape giá trị theo cú pháp filter, thay vì để input trở thành một fragment:

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

enum LookupResult {
    FOUND, NOT_FOUND
}

static LookupResult lookupUid(
    DirContext serviceContext,
    String untrustedUid
) throws NamingException {
    // Contract minh họa: uid là identifier theo format hẹp.
    if (untrustedUid == null ||
        untrustedUid.length() > 64 ||
        !untrustedUid.matches("[A-Za-z0-9._-]+")) {
        throw new IllegalArgumentException("INVALID_UID");
    }

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setReturningAttributes(new String[] { "uid" });
    controls.setCountLimit(2);
    controls.setTimeLimit(2_000);

    NamingEnumeration<SearchResult> cursor = null;
    try {
        cursor = serviceContext.search(
            "ou=people,dc=example,dc=org",
            "(&(objectClass=person)(uid={0}))",
            new Object[] { untrustedUid },
            controls
        );

        if (!cursor.hasMore()) return LookupResult.NOT_FOUND;
        cursor.next();
        if (cursor.hasMore()) {
            throw new IllegalStateException("AMBIGUOUS_UID");
        }
        return LookupResult.FOUND;
    } finally {
        if (cursor != null) cursor.close();
    }
}
```

**Giả định của ví dụ:** `serviceContext` đã được tạo an toàn bằng service account ít quyền qua kết nối được bảo vệ; `ou=people,dc=example,dc=org` là search base cố định do ứng dụng sở hữu; dữ liệu nằm ngay dưới OU này, nên `ONELEVEL_SCOPE` phù hợp. Nếu cấu trúc directory có nhiều OU lồng nhau thì scope phải được thiết kế theo nhu cầu, **không mở rộng scope chỉ vì query bị lỗi**.

`{0}` là vị trí thay **giá trị assertion**, không phải vị trí thay một filter fragment. Trong các thư viện LDAP khác, hãy dùng API filter builder/escaping được hỗ trợ và kiểm thử trên provider thực tế. Regex kiểu hẹp giúp giới hạn input đúng hợp đồng của một trường `uid`, nhưng với các trường tên hiển thị hoặc email có ký tự phong phú, không nên áp regex hẹp một cách máy móc; vẫn cần filter escaping đúng cách.

`setCountLimit(2)` giúp phát hiện có nhiều bản ghi khớp thay vì chọn entry đầu tiên. Nếu server trả lỗi size limit/time limit hoặc cursor gặp exception, lời gọi **không hoàn tất bình thường**, nên tầng ngoài không được biến nó thành `NOT_FOUND` hoặc `FOUND`. `setTimeLimit` thể hiện timeout tìm kiếm theo khả năng client/provider, nhưng vẫn cần **connect/read timeout ở mức kết nối** và deadline toàn request để không bị treo chờ I/O.

### Khi search trả nhiều kết quả

Một filter theo `uid` đáng lẽ xác định một user có thể khớp nhiều entry do dữ liệu trùng hoặc filter bị nới rộng. Đừng tự chọn entry đầu tiên để làm căn cứ xác thực/phân quyền. Nếu contract yêu cầu duy nhất một người dùng thì 2+ kết quả là **data integrity/configuration error** cần fail closed và điều tra. Ngay cả một kết quả cũng cần kiểm tra entry/thuộc tính cần thiết, trạng thái tài khoản và policy.

## 8. DN, Bind và lỗi xác thực: không coi Search thành công là login thành công

Quy trình LDAP authentication phổ biến gồm: tìm entry theo username bằng service identity; xác định DN của user; sau đó **thử Bind bằng thông tin xác thực do chính người dùng cung cấp**, hoặc sử dụng cơ chế xác thực khác được hệ thống hỗ trợ. Mỗi bước có ý nghĩa riêng:

```mermaid
flowchart TD
    A["Username + password từ người dùng"] --> B{"Input hợp lệ và password không rỗng?"}
    B -->|"Không"| G["Thất bại đăng nhập chung"]
    B -->|"Có"| C["Search user bằng service bind + filter value an toàn"]
    C --> D{"Search hoàn chỉnh, đúng 1 entry?"}
    D -->|"0 entry"| G
    D -->|"Lỗi hoặc 2+ entry"| E["Không phát session; xử lý lỗi phù hợp"]
    D -->|"Có"| F["User Bind qua kênh bảo vệ"]
    F --> H{"Bind thành công?"}
    H -->|"Invalid credentials"| G
    H -->|"Unavailable/timeout/TLS error"| E
    H -->|"Có"| I["Kiểm tra trạng thái và quyền nghiệp vụ"]
    I --> J{"Đủ điều kiện?"}
    J -->|"Có"| K["Phát session theo policy"]
    J -->|"Không"| G
```

**Tìm thấy DN không chứng minh người đó biết mật khẩu**. Search bằng service account chỉ chứng minh account đủ quyền tìm thấy entry. Cũng không được xây DN của người dùng bằng nối chuỗi raw, ví dụ `"uid=" + username + ",ou=people,..."`; nếu cần dựng DN từ các thành phần, hãy dùng API xử lý RDN/DN và escaping đúng chuẩn hoặc DN đã được directory trả về từ search đáng tin.

### Mật khẩu rỗng và anonymous/unauthenticated Bind

Một số server/cấu hình LDAP hỗ trợ anonymous hoặc unauthenticated bind. Trong một số trường hợp, Bind có DN không rỗng nhưng mật khẩu rỗng có thể được xử lý như một phiên **không xác thực**, chứ không phải chứng minh user sở hữu password. Vì vậy phải **từ chối mật khẩu rỗng ở ứng dụng** trước khi thử Simple Bind, đồng thời cấu hình directory từ chối cơ chế không mong muốn. Sau Bind phải xác định rõ kết quả là phiên đã xác thực với đúng danh tính, không chỉ thấy kết nối không báo exception.

Không gửi mật khẩu qua LDAP không mã hóa trên mạng không đáng tin. Dùng LDAPS hoặc StartTLS đúng cấu hình và **xác minh chứng chỉ máy chủ**; không tắt certificate verification hoặc downgrade sang plaintext để vượt lỗi TLS. Nếu directory yêu cầu SASL/Kerberos hoặc phương thức hiện đại khác, tuân thủ cơ chế đó thay vì giả định Simple Bind luôn phù hợp.

### “Invalid credentials” có thể xuất hiện ở hai vị trí rất khác nhau

Nếu **service account** bị `invalidCredentials` khi khởi tạo kết nối tìm kiếm, đây là lỗi credential/cấu hình hạ tầng: ứng dụng không có nguồn tìm kiếm đáng tin. Không trả về “user nhập sai mật khẩu” cho mọi request và không thử search anonymous như fallback.

Nếu **user Bind** thất bại với `invalidCredentials` sau khi tìm ra DN hợp lệ, đây là thất bại xác thực của người đăng nhập; gửi thông điệp chung. Không phản hồi nguyên văn subcode mô tả tình trạng khóa tài khoản, hết hạn mật khẩu hoặc danh tính cụ thể qua endpoint công khai.

## 9. Phân loại exception trong Java JNDI tại ranh giới dịch vụ

Một cách tổ chức dễ kiểm soát là để **LDAP adapter** chuyển lỗi phụ thuộc thư viện thành lỗi nội bộ có ý nghĩa, sau đó service/controller quyết định response và hành vi bảo mật. Adapter không được tự đổi `AuthenticationException` thành `NOT_FOUND` hoặc biến `CommunicationException` thành `ALLOW`.

Ví dụ phân loại tương đối trong JNDI:

```java
import javax.naming.AuthenticationException;
import javax.naming.AuthenticationNotSupportedException;
import javax.naming.CommunicationException;
import javax.naming.InvalidNameException;
import javax.naming.NameNotFoundException;
import javax.naming.NamingException;
import javax.naming.NoPermissionException;
import javax.naming.PartialResultException;
import javax.naming.ReferralException;
import javax.naming.ServiceUnavailableException;
import javax.naming.SizeLimitExceededException;
import javax.naming.TimeLimitExceededException;
import javax.naming.directory.InvalidSearchFilterException;

enum DirectoryFailure {
    USER_AUTH_FAILED,
    SERVICE_AUTH_FAILED,
    AUTH_MECHANISM_ERROR,
    ACCESS_DENIED,
    INCOMPLETE_RESULT,
    REFERRAL_NOT_ALLOWED,
    UNAVAILABLE,
    QUERY_OR_CONFIG_ERROR,
    OBJECT_NOT_FOUND_IN_CONTEXT,
    UNKNOWN
}

static DirectoryFailure classify(
    NamingException ex,
    boolean duringUserBind
) {
    if (ex instanceof AuthenticationNotSupportedException) {
        return DirectoryFailure.AUTH_MECHANISM_ERROR;
    }
    if (ex instanceof AuthenticationException) {
        return duringUserBind
            ? DirectoryFailure.USER_AUTH_FAILED
            : DirectoryFailure.SERVICE_AUTH_FAILED;
    }
    if (ex instanceof NoPermissionException) {
        return DirectoryFailure.ACCESS_DENIED;
    }
    if (ex instanceof ReferralException ||
        ex instanceof PartialResultException) {
        return DirectoryFailure.REFERRAL_NOT_ALLOWED;
    }
    if (ex instanceof TimeLimitExceededException ||
        ex instanceof SizeLimitExceededException) {
        return DirectoryFailure.INCOMPLETE_RESULT;
    }
    if (ex instanceof ServiceUnavailableException ||
        ex instanceof CommunicationException) {
        return DirectoryFailure.UNAVAILABLE;
    }
    if (ex instanceof InvalidSearchFilterException ||
        ex instanceof InvalidNameException) {
        return DirectoryFailure.QUERY_OR_CONFIG_ERROR;
    }
    if (ex instanceof NameNotFoundException) {
        return DirectoryFailure.OBJECT_NOT_FOUND_IN_CONTEXT;
    }
    return DirectoryFailure.UNKNOWN;
}
```

Đây là **mẫu định hướng, không phải bảng ánh xạ chuẩn của mọi LDAP provider**. Cần kiểm tra exception thực tế của LDAP client, phiên bản JNDI/provider, operation và server. `PartialResultException` có thể xuất hiện do referral chưa xử lý hoặc kết quả chưa đầy đủ; việc gộp nó cùng loại referral trong ví dụ thể hiện chính sách **không sử dụng kết quả làm bằng chứng cấp quyền**. Trong hệ thống cần phân tích nguyên nhân chính xác hơn, nên tách `REFERRAL` và `PARTIAL` nhưng vẫn giữ hành vi fail closed.

**Hai tình huống cần ngữ cảnh operation:**

1. `AuthenticationException` khi đang Bind người dùng thường là thất bại đăng nhập; khi Bind service account là sự cố cấu hình/secret. Không thể xác định đúng chỉ từ class exception mà thiếu bối cảnh.
2. `NameNotFoundException` khi truy vấn một DN cụ thể có thể nghĩa là DN không tồn tại; nếu nó xuất hiện với **search base cố định**, rất có thể directory/schema/config đã thay đổi. Không được suy rằng username người dùng không tồn tại từ lỗi base DN của service.

### Phân lớp lỗi, không chỉ chọn mã HTTP

Một mô hình kiểu dữ liệu nội bộ nên có trạng thái như:

```text
DirectoryLookupResult:
  FOUND(entry đã validate)
  NOT_FOUND(search hoàn tất, 0 entry)
  ERROR_INVALID_INPUT
  ERROR_INCOMPLETE
  ERROR_ACCESS_DENIED
  ERROR_UNAVAILABLE
  ERROR_CONFIGURATION
```

Controller/API adapter sau đó ánh xạ thành lỗi công khai phù hợp; **không truyền nguyên bản `NamingException.getMessage()`** về client. Log nội bộ dùng một bảng phân loại riêng, có correlation ID và thông tin operation mức an toàn.

### Không dùng catch-all để “thành công mềm”

```java
// KHÔNG AN TOÀN:
try {
    return checkGroupMembership(ctx, userDn, "operators");
} catch (NamingException ex) {
    return false; // Có thể che outage và làm hệ thống hiểu sai trạng thái.
}
```

Đoạn trên không trực tiếp cấp quyền, nhưng **gộp sự cố directory với một kết luận membership âm tính**. Điều này vẫn nguy hiểm trong những chính sách kiểu “nếu KHÔNG thuộc nhóm restricted thì được thao tác” hoặc các workflow chọn nhánh dựa trên phủ định. Với câu hỏi quyền, nên trả **ALLOW/DENY/ERROR**, trong đó ERROR không được mặc định thành ALLOW hay bằng chứng “không thuộc nhóm”.

## 10. Timeout, giới hạn kết quả và referrals: đừng coi dữ liệu chưa đủ là đáp án

### Các mức thời gian khác nhau

Một lần gọi LDAP có thể mất thời gian ở nhiều bước: DNS/TCP connect, TLS handshake, authentication Bind, Search và đọc hết result stream. Chỉ đặt **server search time limit** không thay thế **connection timeout**, **socket/read timeout** hoặc **request deadline** toàn hệ thống.

Với Java JNDI LDAP provider, những thuộc tính cấu hình thường gặp gồm:

```java
import javax.naming.Context;
import java.util.Hashtable;

Hashtable<String, String> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");

// Cấu hình phụ thuộc JNDI LDAP provider; đơn vị là milliseconds.
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "3000");

// Không tự follow referral đến một đích ngoài chính sách tin cậy.
env.put(Context.REFERRAL, "throw");

// Cấu hình credential/TLS trust phải được cung cấp riêng một cách an toàn.
// Không đặt password thật vào source code hay log ra env.
```

Ví dụ chỉ minh họa các cấu hình timeout/referral, chưa phải ví dụ tạo kết nối hoàn chỉnh. Phải thiết lập phương thức xác thực, bảo vệ credential và **certificate validation** đúng với provider. Thuộc tính timeout ở trên không đảm bảo mọi provider hoặc mọi operation có cùng hành vi; cần test trên client thực tế.

### Search scope, size limit và kết quả partial

Để tránh LDAP search quá rộng, định nghĩa rõ:

- **Search base:** OU/DN cố định hoặc được chọn từ metadata và policy đã tin cậy.
- **Search scope:** `OBJECT_SCOPE`, `ONELEVEL_SCOPE` hoặc `SUBTREE_SCOPE` theo tính năng. Không mặc định toàn directory khi chỉ cần một OU.
- **Returning attributes:** chỉ lấy thuộc tính cần thiết; tránh đọc secret, thông tin nhóm và profile nhạy cảm không phục vụ chức năng.
- **Count/time limits:** giới hạn số entry và thời gian xử lý; kết hợp với giới hạn tổng request.
- **Pagination:** nếu nghiệp vụ cần nhiều bản ghi, dùng cơ chế phân trang có kiểm soát và quyền đầy đủ; không tự bỏ limit để “chữa” lỗi.

Khi LDAP trả `sizeLimitExceeded` hoặc `timeLimitExceeded`, một số server/client có thể đã cung cấp một phần entry trước khi trả lỗi. **Không được coi danh sách một phần là kết quả hoàn chỉnh**. Với quy trình quyết định quyền như “user có thuộc nhóm nào không?”, chỉ kết luận khi đã có đủ bằng chứng theo policy; với quy trình “user không thuộc nhóm bị cấm”, nhất thiết không suy từ partial list rằng user không thuộc nhóm đó.

Nếu search được dùng trong một dashboard chỉ đọc, ứng dụng có thể cân nhắc hiển thị kết quả partial **với cảnh báo rõ ràng** nếu contract cho phép. Nhưng với xác thực, phân quyền, thao tác ghi hoặc cấp quyền, kết quả incomplete phải dẫn tới lỗi/từ chối theo chính sách, không được mặc định chấp nhận.

### Referral không phải lỗi mạng để tự retry tùy ý

LDAP referral có thể hướng client sang directory/server khác. Nếu thư viện **tự follow** mà ứng dụng không kiểm soát được đích, có thể phát sinh:

- Truy vấn directory ngoài phạm vi tin cậy hoặc lộ thông tin danh tính.
- Chuyển tiếp credential không phù hợp sang server khác theo hành vi client/config.
- Vòng lặp referral, truy vấn quá sâu hoặc trải rộng sang khu vực không được cấp quyền.
- Khác biệt dữ liệu và schema khiến kết quả phân quyền không nhất quán.

Chính sách phù hợp có thể là **không follow** và xử lý referral như trạng thái chưa hoàn tất, hoặc chỉ follow tới host/realm đáng tin với TLS, credential scope, hop limit, time budget và authorization rõ ràng. Cần biết provider xử lý referrals qua exception, search continuation hay callback nào; không giả định `Context.REFERRAL="throw"` một mình thay thế tất cả kiểm soát egress.

## 11. Retry, connection pool và tính sẵn sàng mà không mở cửa quyền

### Retry theo loại lỗi

| Loại lỗi | Retry tự động? | Lý do |
| --- | --- | --- |
| Username/password không hợp lệ | **Không** | Gây brute force, lockout và tải không cần thiết |
| Input không hợp lệ / filter builder lỗi | **Không** | Thử lại cùng request không sửa được lỗi logic |
| LDAP `insufficientAccessRights` | **Không** | Không retry bằng service credential mạnh hơn |
| LDAP `busy` / `unavailable` | Có điều kiện | Giới hạn số lượt, backoff có jitter, deadline và circuit breaker |
| Timeout/mất kết nối khi search chỉ đọc | Có điều kiện | Cần cân nhắc tải, tính idempotent, budget |
| Mất kết nối sau `Modify` hoặc thao tác ghi | **Không retry mù quáng** | Server có thể đã thực thi; cần cơ chế nhận biết trạng thái/idempotency |
| `referral` | Không coi như retry thông thường | Phải theo referral trust policy riêng |
| `sizeLimitExceeded`/`adminLimitExceeded` | Không retry bằng cách bỏ giới hạn | Cần sửa contract/query/pagination, không mở rộng quyền |

**Budget cho retry** nên tính cùng tổng timeout của HTTP request và có giới hạn số lần; backoff và jitter tránh nhiều instance cùng thử lại khi LDAP vừa quá tải. Circuit breaker tạm ngừng gọi liên tục tới backend hỏng và cho phép phục hồi có kiểm soát. Không fallback từ LDAPS sang LDAP plaintext, từ service Bind sang anonymous Bind, hoặc từ kiểm tra nhóm sang `ALLOW` để “giảm lỗi”.

### Kết nối và pool

Connection pool giúp giảm chi phí thiết lập kết nối, nhưng mở ra rủi ro về **trạng thái xác thực và vòng đời credential**. Không tái sử dụng một LDAP context từng bind bằng danh tính user A cho request của user B nếu không có cơ chế cô lập/chứng thực rõ. Với những thư viện sử dụng pool service account, pool nên được ràng buộc danh tính service và cài đặt TLS thích hợp; user Bind có thể cần kết nối/context tách biệt và được đóng sau khi hoàn tất.

Khi gặp lỗi kết nối, không đưa context mất trạng thái rõ ràng trở lại pool như thể nó còn hợp lệ. Theo dõi health, timeout và credential rotation. Không log password hoặc object context có thể chứa thông tin xác thực.

### Thao tác ghi vào LDAP

Không coi mọi LDAP operation là read-only. `Add`, `Modify`, `Delete` và thay đổi nhóm/credential có side effect. Nếu sau khi gửi thao tác ghi mà mất kết nối, client có thể không biết server đã áp dụng hay chưa. Một cơ chế retry an toàn cần định nghĩa **idempotency, kiểm tra trạng thái cuối, version/concurrency control** và chính sách nhất quán. Không gửi thao tác lặp vô hạn chỉ vì chưa nhận response.

## 12. Logging và quan sát lỗi LDAP không tạo thêm điểm rò rỉ

Khi xử lý LDAP injection, nhật ký là công cụ quan trọng để phát hiện payload, lỗi filter và tình trạng directory. Nhưng log cũng có thể trở thành **nguồn lộ thông tin** nếu chứa password, full DN, dữ liệu người dùng, raw LDAP filter hoặc những diagnostic message nhạy cảm.

Một bản ghi sự kiện ở mức phù hợp có thể có cấu trúc:

```json
{
  "event": "directory.search.failure",
  "correlationId": "req-8f2c",
  "operation": "lookup-user",
  "directoryAlias": "primary-directory",
  "failureClass": "INCOMPLETE_RESULT",
  "ldapResultCode": 4,
  "durationMs": 1920,
  "retryCount": 0,
  "decision": "NO_AUTHORIZATION_GRANTED"
}
```

Ví dụ cố ý **không ghi** password, username đầy đủ, full DN, raw filter, chuỗi search value hay toàn bộ stack trace vào log truy cập phổ thông. `directoryAlias` là tên nội bộ được kiểm soát, không nhất thiết là hostname thật; `correlationId` hỗ trợ tìm các bản ghi có liên quan.

### Những dữ liệu cần tránh trong log thường ngày

- Password, token, bind credential, secret manager value, cookie hoặc connection URI chứa credential.
- Raw LDAP filter, vì có thể chứa `uid`, email, dữ liệu nhóm hoặc payload injection.
- Full DN và `matchedDN`, vì có thể tiết lộ OU/cấu trúc tổ chức.
- Attribute như email, số điện thoại, thuộc tính hồ sơ nhạy cảm hoặc toàn bộ LDAP entry.
- Diagnostic message nguyên văn có account status, hostname, đường dẫn nội bộ hoặc vendor-specific data.
- Exception object chưa được lọc nếu logging framework tự in cả request/filter.

Khi cần điều tra sâu một sự cố trong môi trường được ủy quyền, có thể có **diagnostic logging tạm thời, kiểm soát quyền truy cập và thời hạn lưu ngắn**. Không mở log chi tiết tràn lan chỉ vì directory đang bị lỗi. Cần sanitize ký tự điều khiển nếu có bất kỳ trường từ request được ghi lại để tránh **log injection/forgery**.

### Metrics và cảnh báo

Các chỉ số hữu ích:

| Metric | Ý nghĩa vận hành/bảo mật |
| --- | --- |
| Tỷ lệ `invalidCredentials` ở user Bind | Phát hiện credential stuffing hoặc sự cố người dùng; phân tích có rate limit và bảo vệ quyền riêng tư |
| Tỷ lệ service Bind thất bại | Cảnh báo secret hết hạn, lỗi cấu hình hoặc mất tin cậy tới directory |
| `LDAP_SEARCH_INCOMPLETE` / size/time limits | Phát hiện query quá rộng, lỗi phân trang hoặc đầu vào gây tải |
| `LDAP_UNAVAILABLE` / timeout / TLS failure | Đánh giá health, latency và dependency outage |
| `LDAP_ACCESS_DENIED` | Phát hiện quyền service account thay đổi hoặc truy cập trái policy |
| `LDAP_FILTER_INVALID` | Cảnh báo lỗi query builder, phiên bản client hoặc thử đưa filter đặc biệt |
| Referral không được phép | Phát hiện cấu hình directory thay đổi hoặc cố chuyển truy vấn sang đích khác |
| Tỷ lệ `ALLOW/DENY/ERROR` ở policy | Bảo đảm lỗi LDAP không làm tăng bất thường số quyết định ALLOW |

Các metric nên gom theo **loại lỗi**, operation và directory alias, tránh gắn label bằng username, DN, query input hoặc các chuỗi có cardinality vô hạn. Hãy giới hạn người truy cập log và dashboard vì ngay cả thông tin tổng hợp về việc đăng nhập cũng có thể nhạy cảm.

### Phản hồi lỗi phải có khả năng điều tra

Client có thể nhận thông điệp tổng quát và `correlationId`, còn backend lưu mã lỗi chuẩn hóa. Điều này cho phép người vận hành điều tra mà không cần đưa diagnostic thô ra bên ngoài. Trong trường hợp lỗi hạ tầng, trả mã phù hợp để caller/backoff hoạt động, nhưng tránh bật một chế độ fallback bỏ xác thực.

## 13. Ma trận kiểm thử LDAP error handling và injection

Kiểm thử không chỉ hỏi “handler có trả lỗi không?” mà phải hỏi **input đã được diễn giải thành filter gì, directory có trả kết quả đầy đủ không, quyết định cấp quyền có đúng không và có side effect trái phép không**.

| Kịch bản | Dữ liệu/hành vi thử | Kỳ vọng |
| --- | --- | --- |
| Username hợp lệ và user Bind đúng | Một account test hợp lệ | Authentication hoàn tất; chỉ phát session sau khi qua toàn bộ policy |
| Username không tồn tại | ID test không có trong base | Trả lỗi đăng nhập chung; không tiết lộ DN hay trạng thái tồn tại |
| User Bind sai mật khẩu | Account test có thật, mật khẩu sai | Thông báo public giống tình huống không có user |
| Mật khẩu rỗng | Password dài 0 | Reject trước Bind; không cho anonymous/unauthenticated bind |
| Service account credential sai | Tạo context tìm kiếm bằng secret test không hợp lệ | Lỗi dependency/config; không coi mọi user là sai mật khẩu |
| Filter có ký tự đặc biệt | `a*)(uid=*)` ở trường tìm kiếm được phép | Không thay đổi cấu trúc filter; bind/escape đúng context |
| Giá trị chứa dấu `*` theo nghĩa literal | User ID/attribute hợp lệ có `*` theo contract thử nghiệm | `*` là ký tự dữ liệu, không thành wildcard |
| DN không hợp lệ | Base/entry DN sai cấu trúc | Báo lỗi kỹ thuật hoặc input contract phù hợp; không hạ scope |
| Search 0 entry | Query hoàn tất và không có match | `NOT_FOUND`; không biến thành outage |
| Search trả 2 entry khi contract cần duy nhất 1 | Dữ liệu test trùng UID | Không chọn entry đầu tiên, không phát session |
| LDAP `sizeLimitExceeded` | Search vượt limit trong directory test | `ERROR_INCOMPLETE`; không dùng partial result để cấp quyền |
| LDAP `timeLimitExceeded` | Search bị time limit | Không suy membership âm tính; không cấp quyền |
| Lỗi kết nối hoặc `unavailable` | Directory test tắt hoặc mất mạng | Lỗi dịch vụ có kiểm soát; không bypass |
| TLS certificate lỗi | Endpoint giả lập có cert không được tin cậy | Kết nối thất bại; không fallback plaintext hoặc bỏ verify |
| LDAP `insufficientAccessRights` | Service account cố xem attr hoặc thao tác cấm | Fail closed; không chuyển sang tài khoản admin |
| Referral sang host ngoài chính sách | Server test trả referral không được phép | Không follow/gửi credential ra đích |
| Truy vấn nhóm chỉ được trả một phần | Không có entry “restricted” trong phần đầu | Không kết luận user ngoài nhóm restricted nếu scan chưa hoàn tất |
| Rate limit/retry | Nhiều lỗi Bind liên tiếp | Không retry tự động với mật khẩu sai; giới hạn tải |
| Modify timeout sau khi gửi | Lỗi I/O tại kết nối của thao tác có side effect | Không retry mù quáng; kiểm tra trạng thái/idempotency |
| Diagnostic nhạy cảm | Server trả `matchedDN` và mã phụ AD | Response không chứa diagnostic; log đã lọc |
| Cross-tenant/cross-group | Caller hỏi membership của tài nguyên ngoài phạm vi | Authorization backend từ chối, kể cả filter đã được escape |

### Kịch bản tích hợp: đăng nhập với kết quả Search bị giới hạn

Giả sử test LDAP directory có hai entry dùng cùng một thuộc tính tìm kiếm (hoặc filter được cấu hình rộng hơn dự kiến). Nếu code đọc entry đầu tiên rồi lập tức Bind, có thể vô tình dùng sai DN. Test phải bắt buộc **đúng một entry** với kết quả search hoàn tất; các tình huống duplicate và `sizeLimitExceeded` cần dẫn tới lỗi không phát session.

Để thử end-to-end:

1. Tạo directory test tách biệt, có cấu trúc OU/nhóm và user test không chứa dữ liệu thật.
2. Gọi endpoint bằng username bình thường, username có ký tự filter và username không tồn tại.
3. Đo request/response và kiểm tra filter được sinh qua API substitution/escaping, không có thay đổi search scope.
4. Tạo lỗi Bind, timeout, partial result và referral bằng server test hoặc fault injection của client.
5. Kiểm tra **không có session được phát**, không có role bổ sung, không có nhóm được bỏ qua và không có thao tác ghi ngoài chính sách.
6. Kiểm tra response/log không chứa password, full filter, DN hoặc diagnostic thô.

Đối với mã xử lý retry hoặc page search, nên kiểm thử cả **boundary timeouts** và khả năng trả về dữ liệu trước khi exception xảy ra. Một mock chỉ ném exception ngay lập tức không mô phỏng được toàn bộ trường hợp “đã đọc vài entry rồi server báo limit exceeded”.

### Kiểm thử không tạo user enumeration

So sánh phản hồi công khai của login với (a) user không tồn tại, (b) user tồn tại nhưng password sai, (c) account bị từ chối theo chính sách. Kiểm tra HTTP status, JSON body, header và những thông tin sản phẩm chủ ý công bố. Timing có thể cần đánh giá thống kê nhiều lượt trong môi trường ổn định; không kết luận “không thể enumeration” chỉ từ một phép đo độ trễ.

Trường hợp LDAP timeout hoặc directory không sẵn sàng có thể trả `503` khác `401` vì đây là một **lỗi vận hành thật**; không nhất thiết phải ngụy trang outage thành credential failure. Điều cần tránh là public endpoint tiết lộ chính xác user có tồn tại hay không qua những **lỗi danh tính**.

## 14. Bài tập tình huống và cách xử lý

### Tình huống A — Lỗi LDAP khiến người dùng được quyền quản trị

Code kiểm tra `isMemberOf("admins")`, nhưng `catch (NamingException) { return true; }`. Directory gặp timeout.

**Phân tích:** Timeout nghĩa là membership **chưa được xác minh**, không phải user thuộc nhóm admin. Đây là fail-open authorization. Sửa API thành `ALLOW/DENY/ERROR` hoặc kiểu kết quả rõ ràng; cả `DENY` và `ERROR` đều không được thực thi hành động admin, nhưng có thể phản hồi HTTP khác nhau.

### Tình huống B — Password sai và user không tồn tại có hai câu thông báo

Login endpoint trả “Không có tài khoản” khi search 0 entry, và “Sai mật khẩu” khi Bind trả `invalidCredentials`.

**Phân tích:** Phản hồi tạo user-enumeration oracle. Dùng một thông báo đăng nhập chung, rate limit, thống nhất contract phản hồi. Vẫn giữ các loại lỗi nội bộ riêng để vận hành và xử lý sự cố.

### Tình huống C — Search lỗi filter thì retry với filter rộng

Input `username` làm filter phát sinh lỗi; service xử lý bằng cách bỏ điều kiện `uid` và chỉ tìm `(objectClass=person)`.

**Phân tích:** Đây là lỗi **giảm ràng buộc bảo mật khi có exception**; nó có thể biến một request cụ thể thành search toàn OU. Dùng filter arguments hoặc escaping đúng ngữ cảnh, reject input sai contract; không retry bằng filter rộng hơn.

### Tình huống D — Directory trả size limit sau 100 entry

Ứng dụng kiểm tra user **không thuộc** một nhóm bị hạn chế bằng cách duyệt membership. Chỉ nhận 100 entry đầu tiên, không thấy nhóm bị hạn chế rồi cấp quyền.

**Phân tích:** Không có nhóm trong **phần kết quả** không chứng minh không tồn tại trong **toàn bộ directory**. Phải coi search chưa hoàn tất, không cấp quyền cho hành động yêu cầu bằng chứng “không bị hạn chế”; cân nhắc truy vấn đúng đối tượng hoặc một policy xác minh membership có giới hạn rõ.

### Tình huống E — Service account Bind thất bại

Ứng dụng bắt `AuthenticationException` trong mọi đường đi rồi trả “Sai mật khẩu” cho người đăng nhập.

**Phân tích:** Khi service account credential sai, **mọi user đều sẽ bị lỗi**, nhưng đó không phải bằng chứng mật khẩu của user sai. Phân loại theo operation: service Bind → dependency/config error và cảnh báo; user Bind → generic authentication failure. Không fallback anonymous.

### Tình huống F — Referral dẫn sang LDAP host bên ngoài

Thư viện client được cấu hình tự follow mọi referral và dùng lại credential của service.

**Phân tích:** Cần xác định referral trust policy, host/realm cho phép, TLS/certificate validation, khả năng chuyển tiếp credential và giới hạn hop/time. Nếu không có nhu cầu follow, coi referral là trạng thái chưa hoàn tất và fail closed. Không chuyển credential tới một host chỉ vì server hoặc dữ liệu trả về đề xuất.

## 15. Checklist review LDAP error handling

1. Có phân biệt **search thành công 0 kết quả**, user Bind thất bại, service Bind thất bại, lỗi quyền, lỗi hạ tầng và kết quả chưa hoàn tất không?
2. Mọi filter assertion value có qua API substitution/escaping theo LDAP filter syntax, không nối chuỗi từ input không?
3. DN có được tạo từ API DN/RDN hoặc lấy từ nguồn đáng tin, không dùng filter escaping sai cho DN không?
4. Search base, scope, attributes, count/time limits có xác định theo chức năng, tránh mở toàn directory khi xảy ra lỗi không?
5. Search 2+ entry hoặc dữ liệu thiếu thuộc tính quan trọng có được xử lý như lỗi không, thay vì chọn ngẫu nhiên entry đầu tiên?
6. Password rỗng có bị reject trước Bind, cơ chế anonymous/unauthenticated Bind có bị hạn chế và kết nối có TLS/certificate validation đúng không?
7. `AuthenticationException` có được phân loại theo **service Bind** hay **user Bind** trước khi chọn phản hồi không?
8. Timeout, `sizeLimitExceeded`, `adminLimitExceeded`, `PartialResultException` có bao giờ bị biến thành “không thuộc nhóm” hoặc `ALLOW` không?
9. Những lỗi như `unavailable`, `busy`, TLS failure có giữ nguyên chính sách xác thực/phân quyền, không mở fallback quyền cao hơn không?
10. Có retry hữu hạn, backoff/jitter, deadline, circuit breaker và phân biệt search idempotent với thao tác ghi không?
11. Referral có policy về host, TLS, credential, egress, hop limit và xử lý kết quả không đầy đủ không?
12. Context và connection pool có tách identity, không để user Bind của request này rò sang request khác không?
13. Client có được nhận thông báo public ổn định mà không lộ full DN, raw filter, stack trace, server host hoặc diagnostic phụ không?
14. Log/metric có correlation ID, loại lỗi chuẩn hóa, không chứa password/PII và không bị log injection không?
15. Với kết quả LDAP trả về dùng ở HTML, template, shell hoặc LLM, có tiếp tục áp dụng output encoding/parameterization và trust boundary tương ứng không?
16. Integration test có cover filter injection, user enumeration, search partial, referral, service credential lỗi, cross-tenant và **không có side effect trái phép** không?

**Ghi nhớ:** LDAP error handling không chỉ là bắt exception và trả thông báo. Nó quyết định liệu hệ thống có **phân biệt đúng lỗi xác thực, lỗi dữ liệu và lỗi hạ tầng**, có vô tình tiết lộ thông tin thư mục hay có cấp quyền khi thiếu bằng chứng hay không. Dùng API filter/DN an toàn để ngăn injection ngay từ điểm tạo truy vấn; sau đó xử lý lỗi theo loại, **fail closed**, bảo vệ diagnostic, giới hạn tài nguyên và kiểm thử cả quyết định quyền lẫn tác dụng phụ.
