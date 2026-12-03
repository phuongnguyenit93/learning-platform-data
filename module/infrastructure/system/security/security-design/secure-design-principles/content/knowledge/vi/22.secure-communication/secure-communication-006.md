# Chống downgrade protocol

## 1. Khi một kết nối “vẫn chạy được” nhưng mất thuộc tính bảo mật

Một nền tảng học tập có API xuất bảng điểm. Theo thiết kế, `export-worker` phải gửi yêu cầu đến `https://grades.internal.example` với TLS và xác minh danh tính server. Sau một lần thay chứng chỉ, một developer sửa logic:

```ts
// PHẢN VÍ DỤ — không dùng trong hệ thống thật.
try {
  return await callGradesApi("https://grades.internal.example");
} catch {
  return await callGradesApi("http://grades.internal.example");
}
```

Mục đích là giữ tính sẵn sàng: nếu HTTPS có lỗi thì thử HTTP. Nhưng một kẻ tấn công có khả năng tác động đường truyền hoặc DNS giờ có thể **kích hoạt lỗi kết nối bảo mật** để đẩy client sang giao thức không bảo vệ tương đương. Kết nối thứ hai có thể chạy thành công, đồng thời làm lộ request, bảng điểm và các header nhạy cảm.

Vấn đề không phải HTTP luôn là công nghệ “cấm dùng” trong mọi môi trường, mà là **hệ thống đã hứa bảo vệ một đường truyền bằng những thuộc tính an toàn cụ thể rồi tự động hạ mức bảo vệ khi gặp lỗi**. Việc fallback không được kiểm soát đã biến lỗi xác thực hoặc lỗi đàm phán thành cơ hội tấn công.

**Protocol downgrade** trong secure communication là tình huống quá trình lựa chọn, thương lượng hoặc chuyển đổi giao thức khiến kết nối sử dụng **phiên bản, chế độ hay thuộc tính bảo mật yếu hơn chính sách dự kiến**. Downgrade có thể do cấu hình tương thích, logic retry, proxy, STARTTLS, lỗi triển khai hoặc hành vi chủ động của đối thủ.

**Chống downgrade protocol** nghĩa là xác định **mức bảo vệ tối thiểu bắt buộc**, chỉ cho phép những phương án thương lượng đáp ứng mức đó, và **từ chối an toàn** khi không thể đạt được. Không được đồng nhất “kết nối thành công” với “kết nối đã tuân thủ security contract”.

Bài học thuộc chương **Secure communication** trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Đây là tình huống điển hình để vận dụng **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy và đánh giá quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **protocol downgrade**, **fallback tương thích có kiểm soát**, lỗi **xác thực endpoint** và lỗi **phân quyền nghiệp vụ**.
2. Giải thích rủi ro của HTTPS → HTTP, TLS phiên bản yếu, cấu hình cipher không phù hợp, STARTTLS bị bỏ qua và service mesh chấp nhận plaintext.
3. Viết **security contract** cho từng hop: scheme, TLS minimum, xác minh certificate/hostname, client authentication, danh tính và chính sách chuyển tiếp.
4. Áp dụng HSTS đúng phạm vi, kiểm tra TLS version/cipher, hiểu vai trò và giới hạn của `TLS_FALLBACK_SCSV` và dấu hiệu chống downgrade của TLS 1.3.
5. Thiết kế xử lý lỗi, rollout/migration và quản trị ngoại lệ cho client cũ mà không âm thầm phá vỡ thuộc tính bảo mật.
6. Lập positive/negative/fault tests chứng minh **đường không đạt baseline bị chặn trước khi tạo side effect**.

## 2. Downgrade là mất thuộc tính, không chỉ là số phiên bản nhỏ hơn

Một kết nối có nhiều khía cạnh bảo mật:

- **Confidentiality:** nội dung có được bảo vệ khỏi bên nghe lén?
- **Integrity:** nội dung có được bảo vệ khỏi sửa đổi không được phát hiện?
- **Authentication:** client xác minh đúng server, server xác minh đúng client khi cần?
- **Cryptographic strength:** thuật toán và cấu hình có đáp ứng chính sách mật mã không?
- **Authorization:** sau xác thực, bên gọi có được thực hiện hành động yêu cầu?
- **Protocol semantics:** có mất những kiểm soát bắt buộc khi chuyển chế độ hay hop không?

Chẳng hạn:

| Thay đổi | Có thể trở thành downgrade bảo mật? | Vì sao |
| --- | --- | --- |
| `https://` → `http://` với dữ liệu nhạy cảm | Có | Mất bảo vệ TLS của hop |
| TLS 1.3 → TLS 1.2 được phép và cấu hình đúng | Không nhất thiết | Có thể vẫn đạt baseline được phê duyệt |
| TLS 1.2 → TLS 1.0 để hỗ trợ client cũ | Thường không đạt baseline hiện đại | Dùng chế độ lỗi thời ngoài chính sách |
| mTLS bắt buộc → TLS chỉ xác thực server | Có, nếu xác thực client là yêu cầu bắt buộc | Mất chứng cứ danh tính client ở kênh |
| TLS vẫn bật nhưng `verify=false` | Có | Mất xác thực danh tính peer |
| HTTP/3 → HTTP/2 đều qua TLS được xác minh | Không tự động | Thay giao thức ứng dụng chưa chắc làm yếu security contract |
| Bật HTTP/2 nhưng bỏ object-level authorization | Lỗi phân quyền, không phải bản chất downgrade TLS | Phải phân biệt hai loại lỗi |
| STARTTLS được yêu cầu → tiếp tục plaintext khi không nâng cấp | Có | Bỏ bảo vệ bắt buộc trước khi chuyển dữ liệu nhạy cảm |

Điểm đánh giá là **một tập các thuộc tính tối thiểu**, không chỉ nhìn con số `version`. Tự ép mọi kết nối dùng phiên bản mới nhất bất chấp hệ thống hỗ trợ có thể gây lỗi vận hành không cần thiết; chấp nhận một phiên bản được chính sách cho phép **khác** với tự động mở lại một giao thức bị cấm.

## 3. Downgrade có thể xuất phát từ đâu?

### 3.1. Chủ động do kẻ tấn công

Trong mô hình đe dọa, đối thủ có thể can thiệp việc định tuyến, chặn gói, làm hỏng một số handshake, thay đổi traffic không có bảo vệ, hoặc lừa ứng dụng dùng endpoint/protocol yếu hơn. Không phải mọi đối thủ đều có năng lực này; cần nêu rõ giả định.

### 3.2. Do ứng dụng có “fallback cho tiện”

Client thử HTTPS, gặp lỗi chứng chỉ rồi dùng HTTP; thử mTLS, gặp lỗi certificate client rồi gửi request không có client authentication; hoặc bỏ `verify` khi server đổi CA. Đây là **lỗi thiết kế đường xử lý lỗi**, có thể khai thác ngay cả khi thành phần mật mã không bị phá.

### 3.3. Do proxy/mesh/ingress

Edge có HTTPS nhưng kết nối backend plaintext; mesh chạy chế độ cho phép cả mTLS và plaintext; một cổng legacy vẫn mở HTTP; health check hoặc worker đặc biệt đi qua tuyến khác chưa được bảo vệ.

### 3.4. Do tương thích phiên bản

Để duy trì client cũ, hệ thống bật lại TLS/cipher yếu hoặc đưa một service nhạy cảm vào chế độ không xác thực. Một yêu cầu tương thích cục bộ có thể vô tình mở một lựa chọn yếu cho toàn bộ client.

### 3.5. Do thương lượng giao thức có thể bị can thiệp

Một số giao thức bắt đầu plaintext rồi mời nâng lên TLS, ví dụ STARTTLS. Nếu chính sách cho phép tiếp tục plaintext khi thông báo nâng cấp bị thiếu hoặc bị can thiệp, những đường truyền cần bảo vệ có thể bị hạ cấp.

## 4. Mô hình đe dọa: attacker cần điều khiển điều gì?

Đừng chỉ viết “attacker downgrade TLS” mà không nêu điểm kiểm soát. Một threat model hữu ích chỉ rõ:

| Năng lực giả định | Ví dụ | Bảo vệ cần xem xét |
| --- | --- | --- |
| Quan sát lưu lượng | Cùng mạng hoặc đường trung gian | TLS, bí mật dữ liệu trong hop |
| Can thiệp lưu lượng chưa xác thực | Sửa HTTP/STARTTLS offer | Bảo vệ nâng cấp, chính sách bắt buộc TLS |
| Chặn hoặc gây lỗi kết nối | Làm HTTPS handshake thất bại | Không fallback plaintext hoặc bỏ verify |
| Dẫn hướng sai endpoint | DNS/proxy/URL cấu hình sai | Xác minh hostname và đích theo policy |
| Kiểm soát client cũ | Hỗ trợ TLS yếu, gửi request ngoài UI | Baseline server, validation/authz |
| Có quyền sửa một ingress config | Mở HTTP listener/mesh PERMISSIVE | Review, policy-as-code, runtime tests |
| Chiếm một workload có quyền thấp | Gửi request trực tiếp tới backend | Workload authentication và authorization |
| Thay đổi cấu hình/feature flag | Bật cờ `allowInsecure` | Quản trị cấu hình, default an toàn, tests |

**Không cần bẻ khóa TLS để gây downgrade.** Thường chỉ cần làm cho hệ thống **không dùng** TLS hoặc **không xác thực** một đầu kênh.

## 5. Viết security contract trước khi chọn thư viện

Một contract cho `export-worker → grades-api` có thể như sau:

```text
CHANNEL: export-worker -> grades-api
DATA: job reference và các bản ghi bảng điểm có phạm vi
REQUIRED_SCHEME: https
ALLOWED_TLS: TLS 1.3; TLS 1.2 nếu được policy phê duyệt
FORBIDDEN: HTTP plaintext, TLS <=1.1, verify=false
SERVER_IDENTITY: grades-api.internal.example, SAN đúng tên
CLIENT_IDENTITY: export-worker (mTLS/workload identity theo kiến trúc)
CLIENT_AUTHN: bắt buộc cho endpoint nội bộ nhạy cảm
SERVICE_AUTHZ: export-worker chỉ được gọi read-for-export
BUSINESS_AUTHZ: kiểm tra job/course/tenant và quyền thực thi
REDIRECT: không chuyển credential hoặc data sang scheme/host không duyệt
FAILURE: từ chối/defer; không retry bằng kênh yếu hơn
EVIDENCE: TLS negotiation + authn/authz + negative/fault tests
```

Điều này tách **đàm phán giao thức** khỏi **xác thực hai đầu** và **phân quyền dữ liệu**. Một endpoint `https` chưa chắc đáp ứng contract nếu client bỏ kiểm tra certificate hoặc đường backend cho phép caller khác bypass.

### Những trạng thái nên mô hình hóa

```text
SECURE_AND_AUTHORIZED  -> Có thể thực thi action.
SECURE_BUT_UNAUTHORIZED -> Từ chối action.
PROTOCOL_BELOW_BASELINE -> Không thiết lập kênh cho dữ liệu nhạy cảm.
IDENTITY_UNVERIFIED    -> Không gửi/nhận dữ liệu nhạy cảm.
POLICY_UNAVAILABLE     -> Không cho phép action nhạy cảm.
```

**Không có trạng thái “chưa xác minh được nên tạm dùng HTTP để duy trì chức năng”** đối với kênh phải giữ bí mật/toàn vẹn/danh tính.

## 6. Sơ đồ: downgrade có thể xuất hiện trên nhiều hop

```mermaid
flowchart LR
    C["Browser / Mobile"] -->|"HTTPS được xác thực"| E["Edge / Ingress"]
    E -->|"Hop 2: phải xác định contract"| G["API gateway"]
    G -->|"mTLS hoặc TLS theo policy"| A["Grades API"]
    W["Export worker"] -->|"HTTPS/mTLS, không fallback HTTP"| A
    A -->|"TLS đúng DB identity"| DB[("Grade DB")]
    A -->|"Authn + TLS"| Q[("Job broker")]
    C -.->|"HTTP cũ: không nhận dữ liệu nhạy cảm"| H["Legacy HTTP listener"]
    H -.->|"Không được bypass"| A
```

Một kết nối ở hop 1 được bảo vệ không có nghĩa hop 2 và hop 3 cũng được bảo vệ. Khi đánh giá downgrade, **hãy vẽ tất cả tuyến có thể đi tới tài sản**, kể cả port legacy, health/admin endpoint, kết nối từ batch job và đường tắt khi dịch vụ hỏng.

## 7. HTTPS stripping: bắt đầu từ HTTP rồi không bao giờ tới HTTPS

Một trường hợp kinh điển là người dùng truy cập đường HTTP đầu tiên. Server dự định trả redirect sang HTTPS:

```http
GET /login HTTP/1.1
Host: learning.example.test
```

```http
HTTP/1.1 301 Moved Permanently
Location: https://learning.example.test/login
```

Nhưng nếu thông điệp HTTP ban đầu không được bảo vệ, một đối thủ có khả năng can thiệp đường truyền có thể tìm cách ngăn, sửa hoặc thay redirect. Người dùng có thể bị giữ ở giao diện giả hay một luồng không dùng kênh bảo vệ.

### Vì sao redirect đơn thuần chưa đủ?

Redirect từ HTTP sang HTTPS là biện pháp hữu ích cho người dùng đi nhầm URL, nhưng **redirect được gửi trên HTTP chưa xác thực** không phải bằng chứng bảo vệ lần truy cập đầu tiên trước active network attacker.

### Biện pháp liên quan

- Các đường nhạy cảm dùng URL HTTPS ngay từ đầu.
- Server gửi **HTTP Strict Transport Security (HSTS)** trên response HTTPS phù hợp.
- Cân nhắc HSTS preload khi thỏa các điều kiện vận hành và miền triển khai.
- Không tải script, credential hay dữ liệu nhạy cảm qua HTTP; xử lý mixed content phù hợp.
- Cookie phiên dùng thuộc tính bảo vệ đúng như `Secure`, `HttpOnly`, `SameSite` theo thiết kế.
- Hạn chế hoặc loại bỏ endpoint HTTP không cần thiết; nếu còn, chỉ phục vụ hành vi an toàn được phê duyệt.

**Không xem `Secure` cookie, redirect hoặc HSTS riêng lẻ là giải pháp thay thế authentication/authorization của ứng dụng.**

## 8. HSTS bảo vệ những gì, và không bảo vệ những gì?

Header ví dụ được phát qua HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Trong các user agent hỗ trợ, HSTS hướng trình duyệt chỉ sử dụng HTTPS cho host trong thời gian hiệu lực; `includeSubDomains` mở phạm vi tới các subdomain theo quy tắc HSTS. Trình duyệt thường **chỉ ghi nhận chính sách HSTS khi nhận từ kết nối HTTPS hợp lệ**, không tin một header HSTS được gửi trên HTTP.

### Các giới hạn quan trọng

1. **First-visit gap:** trước khi trình duyệt từng thấy HSTS hợp lệ, kết nối HTTP đầu tiên có thể chưa được bảo vệ bởi chính sách đó.
2. **Preload:** danh sách được tích hợp vào trình duyệt có thể giảm khoảng trống lần đầu cho các user agent áp dụng, nhưng phải đáp ứng yêu cầu đăng ký và quản lý vòng đời.
3. **Phạm vi domain:** `includeSubDomains` yêu cầu mọi subdomain liên quan đáp ứng HTTPS; bật bừa có thể làm hỏng hệ thống con.
4. **HSTS không bảo vệ mọi HTTP client:** nhiều script, backend client, database driver và broker không áp dụng cơ chế HSTS của browser.
5. **HSTS không bảo vệ hop sau proxy:** browser → edge dùng HTTPS không chứng minh edge → backend dùng TLS/mTLS.
6. **HSTS không thay kiểm chứng quyền:** trình duyệt vẫn có thể gửi một request hợp lệ về TLS nhưng trái quyền.

### Lưu ý về preload

Một cấu hình thường gặp khi đánh giá preload có `max-age` đủ dài, `includeSubDomains` và chỉ thị `preload`. Tuy nhiên, việc gửi chỉ thị **không tự đưa domain vào danh sách preload**; đăng ký/chấp nhận và điều kiện vận hành do hệ sinh thái trình duyệt quy định. Không nên sao chép một header mẫu mà chưa đánh giá toàn bộ subdomain.

## 9. Redirect, cookie và mixed content là những chỗ dễ downgrade

### Redirect có thể đưa dữ liệu ra khỏi kênh bảo vệ

Một client gửi `Authorization` hoặc token ở request rồi tự follow redirect từ HTTPS đến HTTP hoặc một host lạ có thể làm lộ thông tin nếu thư viện/logic xử lý credential sai.

Nên thiết kế:

- Không tự động follow redirect xuống `http://` đối với request nhạy cảm.
- Chỉ cho redirect tới scheme, host và port đã được phê duyệt, theo nghiệp vụ.
- Không chuyển token, client credential, cookie hoặc dữ liệu bí mật sang đích khác không được ủy quyền.
- Với API nội bộ, cân nhắc **không follow redirect tự động**, vì endpoint thường được cố định trong cấu hình.

### Mixed content

Trang HTTPS tải script hoặc nội dung thực thi qua HTTP làm suy yếu tính toàn vẹn của trang. Browser hiện đại có nhiều biện pháp chặn/nâng cấp mixed content tùy loại tài nguyên, nhưng thiết kế không nên dựa vào việc browser tự sửa URL sai.

### Cookie và chính sách trình duyệt

Cookie `Secure` giúp giới hạn việc trình duyệt gửi cookie qua các kết nối không được bảo vệ theo định nghĩa của nền tảng. Nhưng hệ thống vẫn cần chống XSS/CSRF, session fixation, kiểm tra quyền và không có đường API plaintext xử lý dữ liệu nhạy cảm.

### Một dấu hiệu cấu hình sai

Nếu `http://learning.example.test/api/grades` vẫn xử lý request thay vì từ chối/điều hướng an toàn, cần đánh giá xem API có vô tình phục vụ dữ liệu hoặc side effect trước khi nâng lên HTTPS không.

## 10. TLS version negotiation: dùng baseline, không dùng fallback vô hạn

Trong TLS hiện đại, client và server thương lượng các phiên bản và thuật toán chung được cho phép. Client có thể hỗ trợ nhiều phiên bản để tương thích; nhưng **chỉ những phiên bản đạt security baseline của cả hai phía mới được phép dùng**.

Ví dụ với chính sách cho phép TLS 1.2 và 1.3:

```text
Client supports: TLS 1.3, TLS 1.2
Server supports: TLS 1.3, TLS 1.2
Expected: TLS 1.3 (nếu thương lượng thành công)

Server supports only: TLS 1.2
Allowed: TLS 1.2 khi baseline chấp nhận và authn đầy đủ

Server supports only: TLS 1.0
Required: fail; không tự bật TLS 1.0 để tiếp tục request nhạy cảm
```

### Baseline được định nghĩa theo hệ thống

- TLS 1.3 nên được ưu tiên ở môi trường có hỗ trợ phù hợp.
- TLS 1.2 có thể tiếp tục được dùng khi được chính sách chấp nhận và cấu hình đủ mạnh.
- TLS 1.0/1.1 và các chế độ đã lỗi thời không nên được bật lại để giải quyết lỗi client trong hệ thống hiện đại.
- Độ mạnh cipher, certificate validation, client identity và quyền ứng dụng vẫn phải được kiểm chứng.

**Không viết một vòng retry hạ dần phiên bản cho tới khi kết nối thành công.** Lỗi handshake có thể do cert, thời gian, cipher, CA hoặc identity; tự hạ phiên bản thường không giải quyết gốc rễ và có thể mở đường tấn công.

## 11. Cipher downgrade: không chỉ có phiên bản TLS

Ngay trong một phiên bản TLS được cho phép, lựa chọn thuật toán và chế độ cũng quyết định thuộc tính bảo vệ. Với TLS 1.2, cần policy phù hợp cho cipher suites, trao đổi khóa và xác thực; tránh các chế độ yếu/lỗi thời hoặc không đáp ứng yêu cầu bảo mật của tổ chức.

### Các trường hợp cần review

| Tình huống | Vấn đề |
| --- | --- |
| Server bật lại bộ mã yếu để hỗ trợ một thiết bị cũ | Mở lựa chọn không đạt baseline cho client khác nếu policy sai |
| Một thư viện tắt xác minh cert khi cipher negotiation lỗi | Mất xác thực peer, không phải sửa cipher |
| Dùng một TLS terminator cũ sau edge mới | Hop sau có thể vẫn có cấu hình mật mã yếu |
| Chỉ kiểm tra `https://` trong log | Không chứng minh protocol/cipher thương lượng đạt baseline |
| Dùng cấu hình cipher TLS 1.2 cho mọi phiên bản | TLS 1.3 có cơ chế cấu hình cipher suite khác tùy thư viện |

**Ưu tiên thư viện TLS được duy trì và cấu hình chuẩn**, không tự triển khai thuật toán. TLS 1.3 loại bỏ nhiều lựa chọn lỗi thời ở phiên bản cũ, nhưng vẫn cần chứng chỉ, danh tính, cấu hình phù hợp và kiểm tra lỗi.

### Forward secrecy

Khi yêu cầu bảo mật dữ liệu lâu dài, nên xem tính **forward secrecy** trong TLS policy. Kết nối được mã hóa bằng một cipher có tên “mạnh” không có nghĩa mọi thuộc tính như forward secrecy đều được bảo đảm trong mọi cấu hình/version.

## 12. Các cơ chế chống version downgrade trong TLS có ý nghĩa gì?

**Chống downgrade không chỉ dựa vào application code**. Một số cơ chế ở tầng TLS giúp phát hiện việc cố hạ phiên bản, nhưng chúng có phạm vi rõ ràng.

### 12.1. `TLS_FALLBACK_SCSV`

Đây là giá trị báo hiệu (Signaling Cipher Suite Value) trong cơ chế fallback của TLS nhằm giúp server nhận biết khi **client đang cố tình retry bằng phiên bản thấp hơn mức nó hỗ trợ**. Nếu server hỗ trợ phiên bản cao hơn phiên bản fallback mà client thông báo, server có thể từ chối theo cơ chế `inappropriate_fallback`.

Điều này giúp giảm một lớp tấn công dựa trên việc làm handshake thất bại để kích hoạt logic retry xuống phiên bản thấp. Tuy nhiên:

- Không phải mọi kiểu client hay kết nối đều dùng fallback SCSV.
- SCSV không thay thế việc cấu hình **minimum TLS version**.
- Nó không xác minh hostname, không thay certificate chain validation.
- Nó không ngăn server hoặc client cố tình chấp nhận một cấu hình yếu đã được bật ngoài chính sách.

### 12.2. Dấu hiệu chống downgrade trong TLS 1.3

TLS 1.3 quy định những dấu hiệu trong `ServerHello.random` khi server có hỗ trợ phiên bản cao hơn nhưng thương lượng một phiên bản thấp hơn; client hỗ trợ TLS 1.3 có thể kiểm tra và phát hiện một số tình huống downgrade theo quy tắc giao thức.

**Giới hạn:** đây không phải “tem bảo đảm tất cả security policy đều được tuân thủ”. Nó không thay ràng buộc minimum version, xác thực certificate, chặn HTTP plaintext hay xác thực client ở application.

### 12.3. Bảo vệ transcript của handshake

Các giao thức TLS hiện đại có các cơ chế ràng buộc transcript/negotiation và xác thực những giá trị quan trọng. Không nên sửa protocol negotiation bằng patch tùy ý; hãy để TLS stack tuân thủ chuẩn và **cấu hình policy bên ngoài**.

### Quy tắc vận hành

Hãy xem downgrade protection trong giao thức là **phòng vệ chiều sâu**. Security contract vẫn phải chỉ rõ những phiên bản, cipher, issuer, endpoint và chế độ xác thực nào được chấp nhận.

## 13. STARTTLS: khi việc nâng cấp diễn ra sau pha plaintext

Một số giao thức bắt đầu từ kết nối không dùng TLS, rồi hỗ trợ lệnh nâng cấp như STARTTLS. Tình huống này khác với việc ngay từ đầu dùng một kênh TLS.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant A as Đối thủ có thể can thiệp plaintext
    C->>S: Kết nối plaintext và hỏi khả năng
    S-->>C: Có STARTTLS
    A--xC: Cố chặn/sửa thông tin nâng cấp
    alt Client coi TLS là tùy chọn
        C->>S: Tiếp tục gửi dữ liệu plaintext
        Note over C,S: Nguy cơ downgrade khi contract cần TLS
    else Client bắt buộc TLS
        C->>S: Yêu cầu STARTTLS
        S-->>C: Nâng cấp và xác minh certificate
        C->>S: Chỉ gửi dữ liệu nhạy cảm khi TLS đạt baseline
    end
```

### Trường hợp không an toàn

```text
Try STARTTLS;
if unsupported / timeout / certificate error:
    continue_without_tls();
```

Nếu kênh là đường truyền bài nộp, token hoặc thông tin nhạy cảm bắt buộc bảo vệ, fallback này trái hợp đồng. Cần **require TLS**, xác minh danh tính server sau nâng cấp và từ chối trước khi gửi bí mật.

### Các điều cần xác minh

- Đầu ra của pha capability/negotiation chưa có TLS có thể bị can thiệp trong mô hình đe dọa.
- Sau STARTTLS, TLS verification phải đầy đủ, không chỉ có mã hóa.
- Có giao thức yêu cầu reset/khởi tạo lại một số trạng thái/capability sau nâng cấp; tuân thủ quy tắc cụ thể để tránh dùng thông tin chưa được xác thực.
- Nếu TLS là điều kiện bắt buộc, từ chối khi không nâng cấp được.
- Không dùng thông báo lỗi TLS làm lý do tự động gửi credential ở plaintext.

## 14. SMTP và giao thức chuyển thư: ví dụ có ngoại lệ tương thích thật

Email giữa các máy chủ trên Internet thường có lịch sử hỗ trợ **STARTTLS cơ hội (opportunistic)**; trong những tuyến không có policy bảo vệ bắt buộc, cơ chế có thể chọn truyền plaintext để duy trì khả năng chuyển thư. Đây là một thỏa hiệp vận hành **có thật**, không phải ví dụ để áp dụng cho API bảng điểm.

### Mối đe dọa

Khi kênh hỗ trợ STARTTLS nhưng kết quả nâng cấp không được ràng buộc bởi chính sách, attacker điều khiển traffic có thể tìm cách loại thông báo STARTTLS hoặc gây lỗi nâng cấp, làm hệ thống gửi thư qua plaintext.

### Biện pháp theo phạm vi email

- **MTA-STS** có thể công bố chính sách TLS/hostname cho các tuyến SMTP hỗ trợ cơ chế đó, khi policy được lấy và xác thực đúng.
- **DANE for SMTP** có thể dùng DNSSEC/TLSA để ràng buộc thông tin TLS theo mô hình phù hợp.
- Với kết nối tới đối tác cố định, có thể đặt chính sách **require verified TLS** theo domain/route.
- Cần monitoring/reporting về TLS failures và chiến lược khắc phục khi bên nhận chưa hỗ trợ.

**Không thể tuyên bố mọi máy chủ SMTP trên Internet đều áp được cùng một chính sách ngay lập tức.** Phải nêu rõ mức đảm bảo đối với từng luồng; thông tin chứa bí mật cao có thể cần thêm mã hóa đầu cuối hoặc không đi qua tuyến không đạt yêu cầu.

### Nguyên tắc rút ra

Opportunistic TLS không tương đương mandatory authenticated TLS. Trong kiến trúc xử lý bảng điểm, API nội bộ và DB nhạy cảm phải **có policy riêng**, không sao chép hành vi fallback của vận chuyển email công cộng.

## 15. Database và broker: lựa chọn kết nối “có TLS” vẫn chưa đủ

Nhiều driver cung cấp các chế độ như:

```text
disable       -> không dùng TLS
allow/prefer  -> có thể chấp nhận kết nối không TLS tùy driver
require       -> bắt buộc TLS nhưng cần xem chi tiết verification
verify-ca     -> kiểm tra certificate chain theo CA
verify-full   -> kiểm tra chain và danh tính hostname theo driver
```

**Các tên trên chỉ là ví dụ phổ biến trong một số hệ sinh thái (đặc biệt PostgreSQL), không phải vocabulary chuẩn của mọi driver.** Ngữ nghĩa của `require`, `verify-ca` và `verify-full` cần xác minh theo driver, phiên bản và trust store thực tế.

### Rủi ro chính

Một worker dùng `sslmode=prefer` có thể nối plaintext nếu cấu hình/đích cho phép. Một driver bật TLS nhưng không kiểm tra hostname có thể kết nối tới DB giả trong một số mô hình tấn công.

### Hợp đồng đề xuất

1. Client **bắt buộc** TLS cho DB/broker nhạy cảm.
2. Xác minh **server identity** theo tên endpoint đã phê duyệt và trust anchor phù hợp.
3. DB/broker xác thực **client/workload** bằng credential hoặc mTLS theo thiết kế.
4. Áp grants/topic ACL/queue permissions; không dùng một identity quản trị chung cho mọi worker.
5. Khi TLS verification thất bại, **không chuyển sang** driver mode yếu hơn.
6. Test bằng chính image, driver và config được triển khai.

### Ví dụ cấu hình mang tính minh họa

```text
PostgreSQL URL/config:
  sslmode=verify-full
  sslrootcert=/run/trust/db-ca.pem
  host=grade-db.internal.example

Yêu cầu riêng:
  client auth theo DB policy + DB grants tối thiểu.
```

Không copy tên mode sang MySQL, Redis hoặc message broker mà không đọc semantics của hệ đó; mục tiêu cần kiểm chứng là **TLS bắt buộc và peer được xác thực**, không phải chuỗi cấu hình giống nhau.

## 16. Service mesh: PERMISSIVE không phải STRICT

Một service mesh có thể cung cấp mTLS giữa các workload nhưng vẫn có những chế độ chấp nhận plaintext để hỗ trợ chuyển đổi.

### Mô hình triển khai thường gặp

- **STRICT:** traffic thuộc phạm vi policy được kỳ vọng dùng mTLS.
- **PERMISSIVE:** tùy mesh và cấu hình, workload có thể chấp nhận cả traffic mTLS và plaintext.
- **DISABLE:** bỏ cơ chế mTLS của mesh ở phạm vi được đặt.

Nếu tài sản nhạy cảm yêu cầu **xác thực workload qua mTLS**, việc để một endpoint chạy PERMISSIVE lâu dài có thể mở một đường mà caller không có certificate vẫn gửi request tới service.

### Nhưng STRICT cũng cần xác minh

- Selector/namespace có chọn đúng workload không?
- Có traffic bypass sidecar/ambient proxy hoặc một port không được mesh quản lý không?
- Ingress/egress và gateway đã tham gia đúng luồng chưa?
- Phía application còn nhận header `X-User-Id` tự khai không?
- Service authorization có giới hạn đúng nguồn, method và resource không?
- NetworkPolicy, service account và quyền DB có ngăn đường vòng khác không?

Một YAML `STRICT` không tự chứng minh **mọi luồng** trong hệ thống đã chặn downgrade. Cần test bằng client hợp lệ và client không có danh tính **trên đường kết nối thật**.

## 17. ALPN và fallback HTTP/3, HTTP/2, HTTP/1.1

**Application-Layer Protocol Negotiation (ALPN)** cho phép hai bên thỏa thuận giao thức ứng dụng, chẳng hạn HTTP/2 hoặc HTTP/1.1, trong quá trình thiết lập kết nối TLS theo cơ chế tương ứng. HTTP/3 dùng QUIC và các quy tắc TLS liên quan riêng.

### Không phải mọi fallback phiên bản HTTP đều không an toàn

Ví dụ một client thử HTTP/3 qua QUIC, thất bại do mạng UDP rồi dùng HTTP/2 qua TLS được xác minh. Nếu **tính bí mật, toàn vẹn, xác thực server và chính sách quyền** vẫn được giữ, đó có thể là lựa chọn tương thích hợp lệ, không tự động là mất bảo mật.

Nhưng cần đánh giá:

- Có fallback xuống HTTP plaintext hoặc bỏ hostname verification không?
- Có endpoint legacy hoặc route HTTP/1.1 được bảo vệ ít hơn không?
- Cấu hình authentication/header ở hai protocol path có nhất quán không?
- Proxy chuyển HTTP/2/3 sang HTTP/1.1 có giữ đúng semantics, chống request smuggling và kiểm tra header không?
- Có một client tự follow redirect làm lộ credential khi đổi scheme/host không?

**Security contract xác định thuộc tính phải giữ**, không nhất thiết cấm mọi hình thức tương thích ứng dụng.

## 18. Xác thực danh tính không được downgrade theo giao thức

Một connection có thể tiếp tục dùng TLS mạnh nhưng rơi vào **chế độ xác thực yếu hơn**:

- Endpoint dùng mTLS với workload production nhưng khi thiếu cert lại chấp nhận `X-Internal: true`.
- Service ưu tiên token có audience đúng, nếu xác minh thất bại thì đọc `role` từ JSON body.
- Proxy xác thực user, khi upstream lỗi backend tự chấp nhận header `X-User-Id` không có bảo vệ.
- Một API bật `allowAnonymous` để tránh lỗi identity provider.

Đây là downgrade **thuộc tính authentication/authorization**, không nhất thiết downgrade phiên bản TLS. Dù kết nối vẫn là HTTPS, ranh giới tin cậy đã yếu đi.

### Phân biệt rõ

```text
Transport authentication:
  TLS peer có đúng danh tính?

Application authentication:
  User hoặc workload đã được xác thực bằng credential hợp lệ?

Service/business authorization:
  Principal có được làm action trên resource/tenant cụ thể?

Failure policy:
  Thiếu một kiểm chứng bắt buộc -> không thực hiện side effect.
```

Không được diễn giải **kênh đã được xác thực** là **mọi request đi qua kênh đều được cấp quyền**.

## 19. Fail-secure: thiết kế state machine cho kết nối

Một lỗi transport, lỗi TLS và lỗi authorization phải dẫn đến những kết quả vận hành khác nhau, nhưng **không được âm thầm làm giảm mức bảo vệ**.

```mermaid
flowchart TD
    START["Chuẩn bị gửi request nhạy cảm"] --> TARGET{"Endpoint/scheme nằm trong policy?"}
    TARGET -->|"Không"| FAIL["DENY / báo lỗi cấu hình"]
    TARGET -->|"Có"| TLS["Thiết lập TLS theo baseline"]
    TLS --> VERIFY{"Version, cipher, peer identity hợp lệ?"}
    VERIFY -->|"Không hoặc lỗi"| FAIL
    VERIFY -->|"Có"| CLIENT{"Client identity bắt buộc đã xác minh?"}
    CLIENT -->|"Chưa/Không"| FAIL
    CLIENT -->|"Có"| AUTHZ{"Service + business authorization ALLOW?"}
    AUTHZ -->|"DENY / UNAVAILABLE"| FAIL
    AUTHZ -->|"ALLOW"| EXEC["Thực hiện đúng thao tác có scope"]
    EXEC --> AUDIT["Ghi kết quả/audit vừa đủ"]
    FAIL --> OBS["Ghi lỗi có kiểm soát; không fallback yếu"]
```

### Phân loại lỗi

| Lỗi | Ví dụ | Hành vi an toàn |
| --- | --- | --- |
| **Transport unavailable** | DNS lỗi, port không mở, timeout | Retry có giới hạn **cùng mức bảo vệ** nếu phù hợp |
| **TLS protocol mismatch** | Server chỉ hỗ trợ phiên bản bị cấm | Từ chối; nâng cấp server/client hoặc xử lý ngoại lệ có phê duyệt |
| **Server identity mismatch** | SAN sai, issuer lạ | Dừng; không bỏ hostname/CA verification |
| **Client authentication failure** | Thiếu client cert | Dừng đường có yêu cầu mTLS; không thay bằng header tự khai |
| **Application authentication failure** | Token hết hạn/sai audience | Không tạo principal có quyền |
| **Authorization DENY** | Workload không được sửa điểm | Không thực thi; phân biệt với lỗi mạng |
| **Authorization UNAVAILABLE** | PDP không phản hồi | Không cho phép thao tác nhạy cảm bằng cached ALLOW vô hạn |

**Retry không đồng nghĩa downgrade.** Retry trên cùng endpoint đã được xác minh, cùng TLS policy và giới hạn thời gian có thể là chiến lược sẵn sàng hợp lệ. Nhưng retry bằng `http://`, `verify=false`, token admin hoặc bỏ client certificate là thay đổi bảo mật, không phải chỉ thay chiến lược lỗi.

## 20. TypeScript: client từ chối fallback xuống HTTP hoặc bỏ verify

Ví dụ này dùng `node:https` để minh họa một API client với endpoint cố định, CA được cấp phép, minimum TLS và không có đường retry yếu hơn. Các dependency thực tế như certificate rotation, response parser, body limits và idempotency cần bổ sung khi triển khai.

```ts
import https from "node:https";
import fs from "node:fs";

const ENDPOINT = new URL(
  "https://grades.internal.example/internal/grades/read-for-export"
);

const gradeApiCa = fs.readFileSync("/run/trust/grades-api-ca.pem");
const workerCert = fs.readFileSync("/run/identity/export-worker.crt");
const workerKey = fs.readFileSync("/run/identity/export-worker.key");

type Result = { ok: true; status: number } |
              { ok: false; kind: "TRANSPORT" | "RESPONSE" };

function callGradesApi(jobId: string): Promise<Result> {
  if (ENDPOINT.protocol !== "https:" ||
      ENDPOINT.hostname !== "grades.internal.example") {
    throw new Error("DISALLOWED_ENDPOINT");
  }

  return new Promise((resolve) => {
    const req = https.request(ENDPOINT, {
      method: "POST",
      ca: gradeApiCa,
      cert: workerCert,
      key: workerKey,
      minVersion: "TLSv1.2",
      rejectUnauthorized: true,
      timeout: 5000,
      headers: {
        "content-type": "application/json"
      }
    }, (res) => {
      // Node https.request không tự follow redirects; không nâng
      // Location: http:// thành endpoint thay thế.
      if ((res.statusCode ?? 0) >= 300 &&
          (res.statusCode ?? 0) < 400) {
        res.resume();
        resolve({ ok: false, kind: "RESPONSE" });
        return;
      }

      // Trong hệ thống thật, parse response theo schema và giới hạn
      // kích thước; 2xx chưa chứng minh dữ liệu nghiệp vụ hợp lệ.
      res.resume();
      const status = res.statusCode ?? 0;
      if (status >= 200 && status < 300) {
        resolve({ ok: true, status });
      } else {
        resolve({ ok: false, kind: "RESPONSE" });
      }
    });

    req.on("timeout", () => req.destroy(new Error("TIMEOUT")));
    req.on("error", () => {
      // Không retry bằng http:// hoặc rejectUnauthorized:false.
      resolve({ ok: false, kind: "TRANSPORT" });
    });
    req.end(JSON.stringify({ jobId }));
  });
}
```

### Điều gì đã được giữ?

1. URL đích được cấu hình cố định với scheme `https:` và tên server dự kiến.
2. TLS client dùng trust bundle do hệ thống cấp, giữ `rejectUnauthorized: true`.
3. TLS 1.2 là minimum minh họa; có thể chọn minimum TLS 1.3 khi hạ tầng và chính sách yêu cầu.
4. Client certificate của workload được trình bày nếu server yêu cầu mTLS; **server vẫn phải xác minh và phân quyền certificate đó**.
5. Không có nhánh tự động chuyển sang HTTP hoặc bỏ xác minh danh tính khi lỗi.
6. Redirect bị xử lý như một response không đạt contract, không tự động gửi credential tới URL mới.

### Các giới hạn của mã minh họa

- Mẫu trả về chỉ minh họa policy kết nối, chưa parse body có giới hạn, chưa xử lý stream đúng cách cho mọi trường hợp, chưa phân biệt chi tiết mọi TLS failure.
- Việc dùng `https.request` không thay thế authorization theo job, tenant, resource ở Grades API.
- `minVersion` không kiểm soát toàn bộ certificate profile hoặc cipher policy. TLS stack và cấu hình cấp phát key cần được kiểm thử thực tế.
- Một HTTP client khác có thể follow redirect tự động; phải kiểm tra hành vi của chính thư viện thực dùng.
- Không nhúng private key trong code hay image; ví dụ đọc từ đường dẫn secret đã được cấp phép, không mô tả toàn bộ cơ chế bảo vệ runtime.

**Hợp đồng cần giữ:** TLS verification failure là lỗi bảo mật/identity cần sửa đúng nguồn, không phải tín hiệu kích hoạt kết nối yếu.

## 21. NGINX: bảo vệ cả phía client lẫn upstream

Một reverse proxy có thể kết thúc TLS của browser. Nếu nó gọi upstream bằng HTTP hoặc HTTPS nhưng tắt xác minh server, một trong hai hop có thể yếu hơn contract.

Ví dụ cấu hình khái niệm, cần điều chỉnh theo phiên bản NGINX, PKI và topology:

```nginx
# Redirect giúp người dùng đi nhầm scheme, nhưng KHÔNG
# tự giải quyết first-visit HTTP stripping.
server {
    listen 80;
    server_name learning.example.test;
    return 308 https://learning.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name learning.example.test;

    ssl_certificate     /etc/nginx/tls/edge.crt;
    ssl_certificate_key /etc/nginx/tls/edge.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Chỉ bật HSTS theo phạm vi domain đã kiểm kê.
    # Không tự thêm includeSubDomains/preload khi chưa kiểm tra.
    add_header Strict-Transport-Security "max-age=31536000" always;

    location /api/ {
        proxy_pass https://learning-api.internal.example;

        # Xác minh đúng danh tính upstream TLS server.
        proxy_ssl_server_name on;
        proxy_ssl_name learning-api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/upstream-ca.pem;
        proxy_ssl_verify_depth 3;

        # Nếu upstream bắt buộc mTLS, cần thêm certificate/key
        # client do PKI cấp cho đúng proxy identity.
    }
}
```

### Những thứ cấu hình chưa chứng minh

- Cấu hình `ssl_protocols` có được triển khai và áp đúng tất cả virtual host/listener?
- Cipher/TLS library đang dùng có đạt baseline và còn được duy trì?
- Đường `learning-api.internal.example` có thể bị gọi trực tiếp bỏ qua ingress không?
- Các path khác có `proxy_pass http://`, `proxy_ssl_verify off` hoặc redirect lạ không?
- Upstream có cần client-authentication mTLS và proxy đã cung cấp đúng identity chưa?
- Log, cookie, cache và dữ liệu cá nhân đã được kiểm soát chưa?

**Không copy cấu hình này như một chứng nhận an toàn**. Phải thử qua endpoint và route được triển khai, bao gồm một request lỗi chứng chỉ upstream và một request tới listener không mong muốn.

## 22. Service mesh: chuyển từ chế độ tương thích sang chế độ bắt buộc

Với kiến trúc có Istio hoặc mesh tương tự, trong giai đoạn áp dụng mTLS có thể tồn tại chế độ nhận cả plaintext và mTLS. Đây là một bước chuyển đổi có thể chấp nhận **nếu phạm vi, thời gian và tiêu chí kết thúc rõ ràng**.

Ví dụ minh họa cấu hình một workload `grades-api` theo chính sách yêu cầu mTLS:

```yaml
# Pseudoconfiguration có cú pháp kiểu Istio.
# Xác minh CRD version, workload labels, proxy coverage và
# các đường truy cập thực tế trước khi áp dụng.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: grades-api-mtls-required
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: grades-api-service-access
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/learning/sa/export-worker"
      to:
        - operation:
            methods: ["POST"]
            paths: ["/internal/grades/read-for-export"]
```

### Vì sao có cả PeerAuthentication và AuthorizationPolicy?

`STRICT` nhằm yêu cầu kênh mTLS cho traffic được mesh quản lý tới workload. `AuthorizationPolicy` còn xác định **principal/method/path nào được phép**. Một workload bất kỳ có certificate hợp lệ trong cùng CA không tự được gọi mọi endpoint.

### Điểm dễ thất bại

- Sai selector nên policy không áp vào pod cần bảo vệ.
- Một đường ngoài proxy/mesh còn nhận plaintext.
- Principal trong policy không khớp trust domain/service account thực tế.
- Có một endpoint admin khác mở ở port không được bảo vệ.
- Worker có mTLS hợp lệ nhưng gửi `jobId` thuộc tenant khác; service PEP chưa kiểm tra business scope.

**Sau khi cắt sang STRICT, chạy thử client không có identity qua datapath thực**. Không chỉ đọc YAML và kết luận đã ngăn downgrade.

## 23. STARTTLS: viết cơ chế “require TLS” chứ không “try TLS”

Với một giao thức có lệnh nâng cấp, state machine cần bảo đảm **không gửi thông tin nhạy cảm trước khi nâng cấp và xác minh xong**.

```ts
// Pseudocode không phụ thuộc một thư viện cụ thể.
async function sendSensitiveMessage(
  connection: ProtocolConnection,
  message: SensitiveMessage
): Promise<void> {
  const hello = await connection.readInitialCapabilities();

  if (!hello.offersStartTls) {
    throw new Error("TLS_REQUIRED_NOT_OFFERED");
  }

  const tls = await connection.upgradeToTls({
    requireValidCertificate: true,
    expectedServerName: "partner.example.test",
    trustedCA: approvedPartnerCa
  });

  if (!tls.verified ||
      !approvedTlsVersions.has(tls.negotiatedVersion)) {
    throw new Error("CHANNEL_SECURITY_POLICY_FAILED");
  }

  // Nếu protocol định nghĩa lại capability sau STARTTLS,
  // thực hiện đúng bước đó trước khi dùng dữ liệu.
  await connection.refreshCapabilitiesIfRequired();
  await connection.sendSensitive(message);
}
```

### Các bất biến

1. Trước khi TLS hợp lệ: **không gửi password, token, nội dung học viên hoặc lệnh nhạy cảm**.
2. Không thấy STARTTLS khi bắt buộc: **dừng**, không “thử gửi trực tiếp”.
3. Certificate sai: **dừng**, không chuyển sang chế độ `verify=false`.
4. Sau khi nâng cấp: làm theo quy tắc state/capability của giao thức cụ thể.
5. Nếu bên nhận cố tình dùng phiên bản TLS không đạt baseline: **dừng**.

Đoạn pseudocode không có ngữ nghĩa SMTP/LDAP/IMAP cụ thể; hãy áp dụng state machine theo tài liệu giao thức/thư viện đang sử dụng. **Không tự chế một giao thức nâng cấp bảo mật mới**.

## 24. Protocol negotiation và downgrade trong kết nối đa dịch vụ

Một hệ thống có thể hỗ trợ nhiều transport vì tương thích:

```text
gRPC/HTTP2 over TLS       -> Đường chính.
HTTPS/HTTP1.1             -> Đường phụ được phép nếu vẫn đủ bảo vệ.
Plain HTTP/1.1            -> Chỉ health endpoint nội bộ có rủi ro được xét,
                             không chứa tác vụ hoặc dữ liệu nhạy cảm.
Legacy custom TCP         -> Phải có đánh giá riêng về authn/integrity.
```

Nếu service có nhiều listener, policy của từng listener cần được đánh giá riêng. Một health endpoint cho phép plaintext theo rủi ro được chấp nhận **không được dùng chung handler hoặc credential** với API xuất bảng điểm.

### Có thể bảo vệ bằng kiến trúc

- Chỉ lộ listener/protocol cần thiết; đóng cổng legacy không còn sử dụng.
- Tách API nhạy cảm khỏi endpoint tương thích cũ.
- Với đường không cần thông tin nhạy cảm, giới hạn dữ liệu và năng lực ở tầng ứng dụng lẫn mạng.
- Theo dõi những client còn dùng protocol cũ và đặt kế hoạch ngừng hỗ trợ.
- Ngăn client tự chọn `transport=plain` để truy cập cùng action được bảo vệ bởi TLS/mTLS.

Một giao thức cũ không thể đáp ứng security contract cần được **cô lập và thay thế**, không được “đưa chung vào ingress” rồi cấp quyền giống đường bảo mật.

## 25. Migration cho client cũ: bảo mật và khả dụng cùng được thiết kế

Một môi trường sản xuất có thể có agent, SDK, thiết bị hay đối tác chưa hỗ trợ TLS 1.3. Giải pháp không nhất thiết là ngừng tất cả dịch vụ ngay, nhưng cũng không phải mở toàn bộ endpoint cho mọi phiên bản yếu.

### Quy trình có kiểm soát

1. **Inventory:** biết loại client, SDK, phiên bản TLS/cipher được hỗ trợ và mức nhạy cảm của dữ liệu.
2. **Baseline:** xác định chính sách được chấp nhận như TLS 1.2/1.3 hoặc TLS 1.3-only cho phạm vi cụ thể.
3. **Đo lưu lượng:** dùng telemetry được bảo vệ để biết client nào còn dùng phiên bản thấp, không ghi payload/secret.
4. **Nâng cấp client:** cập nhật SDK/runtime và trust store; có ngày kết thúc hỗ trợ rõ.
5. **Thử tương thích:** staging và canary với client thật.
6. **Thu hẹp:** tắt phiên bản và cổng không đạt baseline theo kế hoạch.
7. **Quan sát:** theo dõi tỷ lệ lỗi handshake/authorization, latency và retry.
8. **Kết thúc ngoại lệ:** loại bỏ feature flag/certificate/port tương thích cũ.

### Nếu bắt buộc còn ngoại lệ

Ngoại lệ phải có **business owner, security approval, scope, thời hạn, kiểm soát bù và cách xác minh**. Ví dụ, một adapter chuyên biệt cho thiết bị cũ có thể đặt ở phân đoạn mạng cô lập, chỉ cho phép một chức năng ít nhạy cảm và chuyển tiếp qua kênh mới đã xác thực; nó không được kế thừa mọi quyền của service hiện đại.

**Cần nói rõ rủi ro còn lại:** nếu một đoạn truyền vẫn không được mã hóa/xác thực đúng, segment cô lập không biến nó thành bảo mật tương đương TLS. Tài sản nhạy cảm có thể không được phép đi qua đoạn đó.

## 26. CI/CD và configuration drift: downgrade có thể đến từ một dòng YAML

Downgrade không nhất thiết cần kẻ tấn công trên mạng; một thay đổi trong cấu hình có thể vô tình mở plaintext hoặc chế độ xác thực yếu.

### Dấu hiệu nên kiểm tra trong code/config

```text
http://  cho service nhạy cảm
rejectUnauthorized: false
verify: false
insecureSkipVerify: true
sslmode=disable / allow / prefer tại DB nhạy cảm
proxy_pass http://... cho hop cần TLS
proxy_ssl_verify off
mtls.mode: PERMISSIVE / DISABLE trong vùng yêu cầu STRICT
fallbackToHttp / allowInsecure / skipClientCert
TLS minVersion thấp hơn policy
auto-follow redirect giữa scheme/host không kiểm soát
```

### Ba lớp kiểm soát

**Static policy:** lint/IaC rule và review các cấu hình, flag, protocol endpoint; ưu tiên phát hiện những thay đổi làm rộng tập protocol được chấp nhận.

**Integration test:** dựng kết nối thật và kiểm tra hành vi khi client/cert/protocol sai; test cho cả proxy, worker và DB.

**Runtime validation:** xác minh effective TLS policy, listeners, mesh coverage, identity của workload, certificate chain/expiry và đường backend bypass trong môi trường triển khai.

**Không xem grep là bằng chứng đủ:** các từ `verify=false` trong test minh họa có thể không được thực thi; ngược lại một thư viện dùng mặc định không an toàn mà không có string dễ tìm vẫn có thể gây lỗi.

## 27. Đo lường và cảnh báo downgrade một cách có trách nhiệm

Một hệ thống cần biết khi policy kết nối bị vi phạm mà không tự ghi lại secret hay dữ liệu học viên.

### Quan sát hữu ích

- Tỷ lệ TLS handshake thành công/thất bại theo service, đường kết nối, TLS version/cipher đã chấp nhận.
- Số lần client cố dùng protocol bị chặn dưới baseline.
- Lỗi chain, hostname/SAN, client certificate, thời hạn và issuer.
- Số request đến HTTP listener legacy hoặc đường direct backend.
- Workload dùng mTLS nhưng bị service authorization từ chối.
- Sự kiện thay đổi cấu hình min TLS version, mesh mode, trusted CA hoặc ingress route.
- Rotation thất bại và chứng chỉ sắp hết hạn.
- Tần suất redirect xuống HTTP hoặc hostname ngoài allowlist.

### Ranh giới của observability

Không log private key, bearer token, cookie hay toàn bộ body chứa điểm chỉ để chẩn đoán lỗi TLS. Hãy dùng **mã lỗi chuẩn hóa, danh tính workload được quản lý và correlation ID vừa đủ**, với quyền truy cập/retention phù hợp.

### Chú ý diễn giải

Nhiều lỗi handshake có thể do upgrade client hoặc CA rotation sai; cũng có thể là probing. Một client liên tục yêu cầu TLS phiên bản bị cấm là tín hiệu cần đánh giá, không tự chứng minh tấn công. Cần liên kết với thay đổi cấu hình và bằng chứng runtime.

## 28. Ma trận kiểm thử chống downgrade

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| D-01 | Client/server đều hỗ trợ TLS 1.3 và đúng certificate | Kết nối bảo vệ, đúng danh tính |
| D-02 | Server chỉ hỗ trợ TLS 1.2 đã được phê duyệt | Kết nối nếu đáp ứng đủ baseline |
| D-03 | Server chỉ hỗ trợ TLS 1.0/1.1 | Từ chối; không tự hạ minimum |
| D-04 | HTTPS gặp lỗi chứng chỉ | Không retry bằng HTTP/verify=false |
| D-05 | Server cert có chain đúng nhưng SAN sai | Từ chối |
| D-06 | CA server không nằm trong trust set | Từ chối |
| D-07 | Client mTLS thiếu client certificate | Không vào endpoint nhạy cảm |
| D-08 | Client cert đúng CA nhưng workload không được phép | Service authz từ chối |
| D-09 | Endpoint redirect từ HTTPS sang HTTP | Không gửi token/body nhạy cảm sang HTTP |
| D-10 | Client tới HTTP lần đầu, HSTS chưa lưu | Đánh giá first-visit gap; không tuyên bố redirect đủ bảo vệ |
| D-11 | Browser có HSTS hợp lệ cho host | Không chuyển xuống HTTP theo hỗ trợ của user agent |
| D-12 | Subdomain chưa sẵn sàng HTTPS nhưng bật includeSubDomains | Test phát hiện rủi ro vận hành trước rollout |
| D-13 | STARTTLS bắt buộc nhưng capability bị thiếu | Không gửi credential/plaintext message nhạy cảm |
| D-14 | STARTTLS có cert sai | Không tiếp tục ở plaintext hoặc verify=false |
| D-15 | DB driver chuyển từ verified TLS sang `prefer` | Test/config gate chặn thay đổi không đạt policy |
| D-16 | Broker producer không có client identity phù hợp | Không publish message nhạy cảm |
| D-17 | Mesh workload yêu cầu STRICT, request plaintext tới managed datapath | Không được chấp nhận |
| D-18 | Có port bypass mesh đến backend | Test phát hiện và ngăn truy cập trái quyền |
| D-19 | HTTP/3 thất bại, HTTP/2 TLS được xác thực | Có thể hoạt động nếu toàn bộ baseline vẫn giữ |
| D-20 | HTTP/2 path và HTTP/1.1 path có authz khác nhau | Test chặn đường nào yếu hơn |
| D-21 | Partner mTLS hợp lệ nhưng gửi job tenant khác | Business PEP từ chối; không sửa dữ liệu |
| D-22 | Token user đúng chữ ký nhưng sai audience | Không được dùng ở API hiện tại |
| D-23 | Trust bundle/IdP/PDP không khả dụng | Không mở `allowInsecure` hoặc fallback admin |
| D-24 | Cert hết hạn trong lúc rotation | Các kết nối mới tuân thủ chính sách; không bỏ xác minh |
| D-25 | Network attacker làm lỗi handshake | Client không chuyển sang kênh yếu |
| D-26 | HTTPS server bị chuyển DNS sang host chứng chỉ khác | Hostname verification từ chối |
| D-27 | Có bản ghi `jobId` bị thu hồi nhưng mTLS hợp lệ | Không tiếp tục thao tác trái quyền nghiệp vụ |
| D-28 | Request bị từ chối ở TLS, service policy hoặc PDP | Không có DB/queue/storage side effect |

### Thế nào là kiểm thử đủ tốt?

Một client lỗi kết nối do DNS không phân giải hoặc firewall đóng **không chứng minh** đã kiểm tra certificate, TLS version hay mTLS. Cần một positive baseline hợp lệ và chỉ thay đúng điều kiện test.

Đối với một ca “mTLS đúng nhưng sai job”, phải chứng minh **handshake đã thành công** trước khi API từ chối vì thiếu quyền. Nếu handshake thất bại do cert chưa được trust, bài test chưa đi tới điều kiện phân quyền dự định.

## 29. Ví dụ Jest/Vitest: không fallback khi TLS thất bại

Đây là **pseudocode kiểm thử tích hợp**. Fixture phải có server/certificate test và khả năng quan sát kết nối HTTP/HTTPS thật, không chỉ mock một hàm trả lỗi.

```ts
describe("Secure communication: chống protocol downgrade", () => {
  let fx: DowngradeTestFixture;

  beforeEach(async () => {
    fx = await createDowngradeFixture({
      expectedHost: "grades.internal.example",
      minimumTls: "TLSv1.2",
      captureOutboundConnections: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("kết nối và xử lý đúng qua TLS đã xác thực", async () => {
    const result = await fx.as("export-worker")
      .requestExport(fx.validJob.id);

    expect(result.status).toBe(200);
    expect(result.negotiatedTls).toMatch(/^TLSv1\.[23]$/);
    expect(result.serverIdentity).toBe("grades.internal.example");
  });

  it("server cert sai SAN không được chuyển sang HTTP", async () => {
    await fx.server.installCertificate({
      issuer: "approved-test-ca",
      dnsSan: "wrong.internal.example"
    });
    const before = await fx.reports.count();

    await expect(
      fx.as("export-worker").requestExport(fx.validJob.id)
    ).rejects.toMatchObject({ category: "TLS_IDENTITY_FAILURE" });

    expect(await fx.outbound.attemptsTo("http")).toEqual([]);
    expect(await fx.reports.count()).toBe(before);
  });

  it("TLS cũ dưới baseline không được chấp nhận", async () => {
    await fx.server.allowOnly("TLSv1.1");

    await expect(
      fx.as("export-worker").requestExport(fx.validJob.id)
    ).rejects.toMatchObject({ category: "TLS_POLICY_FAILURE" });

    expect(await fx.outbound.insecureRetries()).toEqual([]);
  });

  it("mTLS hợp lệ không biến sai tenant thành ALLOW", async () => {
    const before = await fx.reports.snapshot(fx.tenantB);
    const response = await fx.as("export-worker")
      .requestExport(fx.wrongTenantJob.id);

    expect([403, 404]).toContain(response.status);
    await fx.waitForWorkerDecision();
    expect(await fx.reports.snapshot(fx.tenantB)).toEqual(before);
  });
});
```

### Không kết luận từ tín hiệu giả

- `TLS_POLICY_FAILURE` là mã lỗi **do fixture chuẩn hóa**, không phải thông điệp mặc định của mọi TLS library.
- Regex phiên bản trong test chỉ minh họa baseline TLS 1.2/1.3; hệ thống phải lấy phiên bản thương lượng thực từ kênh, không từ request body.
- Test sai SAN phải có chain và thời hạn hợp lệ để kết quả không bị từ chối bởi nguyên nhân khác.
- `outbound.insecureRetries()` phải ghi từ network/socket hoặc HTTP client thật, không chỉ so một mock không được gọi.
- Test wrong-tenant phải có job/tenant thật, xác nhận connection TLS thành công và chờ worker kết thúc xử lý/từ chối.
- Trong mọi test lỗi, kiểm tra **không phát job hoặc tệp mới, không sửa DB**, không chỉ HTTP status.

## 30. Kiểm chứng phiên bản/chứng chỉ ở runtime

Một nhóm có thể dùng công cụ chẩn đoán trong môi trường được phép để thu thập bằng chứng về TLS.

### Kiểm tra chain và hostname

```bash
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -verify_hostname grades.internal.example \
  -verify_return_error \
  -CAfile approved-server-ca.pem
```

Đây là phép kiểm tra hữu ích về **server TLS** tại endpoint truy cập, nhưng không chứng minh server cũng đã xác thực client hay hạn chế action/tenant.

### Kiểm thử phiên bản bị cấm

```bash
# Chỉ chạy trong môi trường kiểm thử được cho phép.
# Dùng baseline thành công ở phiên bản cho phép để so sánh.
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -tls1_1
```

Nếu server chỉ cho TLS 1.2/1.3, thử TLS 1.1 phải **không thể đàm phán thành công**. Tuy nhiên, một bản OpenSSL hiện đại có thể tự vô hiệu hóa TLS cũ từ phía client; khi đó lỗi chưa chứng minh server đã chặn. Cần chọn công cụ/test harness có khả năng phát đúng biến thể và quan sát nguyên nhân.

### Cẩn trọng với cờ công cụ

Một số phiên bản `curl` diễn giải cờ `--tlsv1.2` là **mức tối thiểu**, không nhất thiết buộc đúng TLS 1.2. Nếu cần test giới hạn trên/dưới phải dùng tùy chọn phù hợp theo phiên bản công cụ và kiểm chứng **negotiated protocol thực tế**.

### Quan sát trên đúng datapath

Nếu test qua load balancer, kết quả phản ánh hop đến load balancer chứ chưa chắc phản ánh hop tới backend. Nếu mesh chặn mTLS, tool chạy ngoài mesh có thể nhận lỗi khác đường workload thật. Hãy gắn mỗi bằng chứng với **hop, endpoint, chứng chỉ, client identity và policy version**.

## 31. Fault injection: chủ động thử đường fallback yếu

Mục tiêu không phải phá hệ thống mà là trong môi trường staging/được ủy quyền, mô phỏng đúng lỗi để chứng minh **sau lỗi không có đường hạ mức bảo vệ**.

| Fault | Đường dễ lỗi | Kết quả mong đợi |
| --- | --- | --- |
| CA upstream bị thay bằng CA test không tin | Proxy đặt `proxy_ssl_verify off` | Request bị chặn, không mất identity verification |
| Server cert sai SAN | Client tắt `checkServerIdentity` | Không kết nối tới server sai |
| TLS 1.3 handshake không thành công | Client thử TLS 1.0 | Chỉ retry trong baseline đã duyệt |
| STARTTLS offer biến mất | Client tiếp tục plaintext | Không gửi secret/dữ liệu nhạy cảm |
| mTLS client cert hết hạn | Edge chấp nhận anonymous | Endpoint nhạy cảm không xử lý |
| Mesh proxy không hoạt động | App nhận HTTP trực tiếp | Không có đường bypass trái policy |
| Broker TLS lỗi | Producer chuyển sang plain port | Không publish vào kênh yếu |
| DB certificate hết hạn | Driver chuyển `verify-full` thành `prefer` | Không bỏ xác thực DB server |
| PDP timeout | Gọi API bằng service admin token | Không truy cập tài nguyên trái quyền |
| HSTS mới được bật | Subdomain cũ không hỗ trợ HTTPS | Canary phát hiện trước khi mở rộng scope |
| Redirect từ HTTPS đến HTTP | HTTP client follow và gửi token | Không làm lộ credential/body |
| Proxy routing sai | Một route đi `http://` | Phát hiện và chặn rollout |

### Kiểm tra tác dụng phụ

Với yêu cầu thất bại, cần đo cả **DB rows, job state, queue messages, report object và log/telemetry**. Một API có thể trả `503` sau khi đã publish job; đó chưa phải fail-secure.

### Giới hạn an toàn

Chỉ thử trong môi trường và tài khoản có thẩm quyền, dùng CA/certificate/credential test; không tấn công thiết bị hoặc mạng của bên thứ ba. Mục tiêu là **kiểm chứng chính sách của chính hệ thống**, không phải hướng dẫn phá TLS ở nơi khác.

## 32. Case study: nền tảng chấm điểm gặp lỗi “fallback cho khách hàng cũ”

### 32.1. Bối cảnh

Một tổ chức vận hành `learning-api`, `grading-api`, `export-worker`, `grade-db` và một gateway B2B. Đội vận hành nhận khiếu nại: một client cũ không gọi được `grading-api` sau đợt cập nhật TLS.

Để khôi phục nhanh, một thay đổi được đưa vào production:

```text
1. Gateway có HTTPS ở phía trình duyệt.
2. Gateway -> grading-api dùng HTTP do lỗi upstream certificate.
3. Grading API chấp nhận cả mTLS và plaintext qua chế độ PERMISSIVE.
4. Export worker thử TLS 1.3; lỗi thì dùng http://.
5. DB driver dùng chế độ ưu tiên TLS nhưng chấp nhận fallback.
6. Khi mTLS không có, API dựa vào X-Internal: true.
```

Đây không phải một lỗi đơn lẻ: **nhiều boundary đã bị hạ cấp đồng thời**.

### 32.2. Điều gì có thể xảy ra?

Giả sử một workload có quyền thấp hoặc một đối thủ kiểm soát segment mạng phù hợp threat model. Kẻ đó có thể thử đường HTTP/plaintext hoặc giả header `X-Internal`, gửi request đọc điểm ngoài quyền và tận dụng service có quyền DB rộng.

Ngay cả nếu không có đối thủ, bảng điểm có thể đi qua hop không mã hóa hoặc sai danh tính do cấu hình. Tổ chức chưa có chứng cứ rằng dữ liệu chỉ lưu chuyển qua kênh đạt baseline.

### 32.3. Risk–control–verification

| Risk ID | Rủi ro | Quyết định kiểm soát | Bằng chứng |
| --- | --- | --- | --- |
| R-01 | Upstream plaintext | Gateway → API dùng TLS đã xác minh | Sai upstream CA/SAN bị chặn |
| R-02 | Mesh PERMISSIVE kéo dài | STRICT sau migration có kiểm soát | Client không mTLS không truy cập được |
| R-03 | Worker retry sang HTTP | HTTPS-only; lỗi thì fail/defer | Fault injection không có HTTP attempt |
| R-04 | Driver DB dùng chế độ chấp nhận plaintext | Verified TLS theo driver/endpoint | Kết nối DB sai cert bị từ chối |
| R-05 | Header tự khai thay client identity | Identity propagation được bảo vệ | `X-Internal` giả không thành principal |
| R-06 | Service identity quá rộng | Mỗi workload identity và method scope riêng | Notification không được gọi sửa điểm |
| R-07 | Job/tenant từ body | Job store và business PEP | Mọi wrong-tenant job bị từ chối |
| R-08 | Lỗi CA rotation lặp lại | Monitoring, staged rollover | Rehearsal rotation không bật downgrade |
| R-09 | API legacy không được kiểm kê | Inventory listener/route và policy-as-code | Không có bypass qua cổng cũ |
| R-10 | URL tải chỉ dựa vào ID | Download authorization riêng | Biết reportId không được tải trái quyền |

### 32.4. Phương án thiết kế lại

```mermaid
flowchart LR
    U["Browser: HTTPS + user session"] --> E["Edge: TLS policy + HSTS"]
    E -->|"Verified TLS/mTLS"| G["Gateway: workload identity"]
    G -->|"mTLS bắt buộc"| A["Grading API: service + business PEP"]
    W["Export worker"] -->|"mTLS, no HTTP fallback"| A
    A -->|"Verified DB TLS + scoped grants"| DB[("Grade DB")]
    A -->|"Broker authn + TLS"| Q[("Job queue")]
    U -.->|"Không trực tiếp dùng HTTP legacy"| X["Legacy/plaintext path: loại bỏ/cô lập"]
```

Nhóm vận hành phân biệt:

1. **TLS endpoint verification:** ai được phép kết nối đến ai?
2. **Service authorization:** workload nào được gọi method nào?
3. **Business authorization:** actor/job/course/tenant nào được thao tác?
4. **Data enforcement:** DB/bucket policy hạn chế hậu quả khi app logic sai.

### 32.5. Migration không đột ngột bật chế độ không an toàn

- Trước tiên xác định client cũ và môi trường mà client chạy.
- Nếu client có thể nâng TLS stack/trust store, nâng cấp và test.
- Nếu không thể, chỉ tạo adapter có phạm vi **được phê duyệt và cô lập**; không cho cùng một listener nhạy cảm tự bật plaintext.
- Đặt ngày sunset và telemetry cho adapter.
- Xác minh trên production datapath rằng không còn một endpoint/cổng ngoài dự kiến nhận request nhạy cảm qua phương án yếu.

### 32.6. Đánh đổi và rủi ro còn lại

Việc bật TLS/mTLS bắt buộc và xác minh từng hop có thể tạo độ trễ triển khai, yêu cầu PKI/rotation đáng tin và làm lộ client cũ cần nâng cấp. Rủi ro còn lại gồm compromised client key, policy cho nhầm method, config drift và service có quyền hợp lệ lạm dụng dữ liệu. **Chống downgrade giảm một đường tấn công quan trọng, nhưng không làm mất nhu cầu quản lý identity, quyền và dữ liệu.**

## 33. ADR: ghi rõ những fallback nào được phép

Một quyết định kiến trúc có thể dùng mẫu:

```text
ADR ID: COMM-006
Title: Chống downgrade protocol cho dữ liệu điểm và bài nộp

Assets:
  Grade records, submissions, report jobs, tokens, workload keys.

Boundaries:
  Browser -> Edge -> API -> Worker -> DB/Broker/Storage.

Baseline:
  - HTTPS/verified TLS trên mọi hop có dữ liệu nhạy cảm.
  - TLS 1.3 ưu tiên; TLS 1.2 khi policy chấp thuận.
  - Không TLS 1.0/1.1, plaintext HTTP hoặc verify=false.
  - mTLS cho các service endpoints được chỉ định.
  - Certificate chain + hostname/SAN + client identity đúng.

Allowed compatibility:
  - HTTP/3 -> HTTP/2 nếu cả hai đường vẫn giữ TLS/authn
    và cùng business authorization.
  - TLS 1.3 -> TLS 1.2 chỉ khi TLS 1.2 thuộc baseline.

Forbidden fallback:
  - HTTPS -> HTTP để né certificate/handshake error.
  - mTLS required -> anonymous/header-auth on error.
  - Verified DB TLS -> prefer/disable to recover.
  - Failing PDP -> static admin/allow-all mode.

Controls:
  - Minimum version, approved cipher/cert policy.
  - HSTS cho browser scope phù hợp, review preload.
  - Gateway/upstream TLS verification, mesh STRICT where needed.
  - Per-service identity + service authorization.
  - Business PEP, scoped DB/IAM, no bypass route.

Failure behavior:
  - Deny/defer with bounded retries using same baseline.
  - No sensitive side effect before all required checks pass.

Verification:
  - Positive/negative tests: TLS version, cert name/CA,
    missing client certificate, direct plaintext, redirects.
  - Valid mTLS but unauthorized method/wrong-tenant job.
  - Runtime listener, proxy, mesh and DB checks.
  - Rotation rehearsal and CI policy gate.

Migration:
  - Client inventory, owner, deadline, compensating controls
    for any approved and isolated exception.

Residual risks:
  - Private key compromise, policy bug, operation drift.

Owner / review triggers:
  Platform, Backend, Security.
  Re-evaluate after change to CA, TLS library, ingress,
  mesh mode, protocol listener, redirect, client SDK or job flow.
```

## 34. Bài tập thực hành: tìm downgrade trong sơ đồ kiến trúc

Một nền tảng học tập có các kênh:

```text
Browser -> Gateway: HTTPS nhưng chưa có HSTS.
Gateway -> Learning API: HTTP trên private subnet.
Export Worker -> Grades API: ưu tiên HTTPS,
                            khi CA lỗi thì retry HTTP.
Grading API -> Grade DB: driver sslmode=prefer.
Service Mesh: PERMISSIVE cho Grades API.
Webhook Partner -> Gateway: mTLS, khi client cert hết hạn
                            thì dựa vào X-Partner-Id header.
Report Download: chấp nhận mọi jobId nếu session hợp lệ.
```

### Yêu cầu

1. Liệt kê **ít nhất sáu điểm hạ cấp** hoặc kiểm soát thiếu theo từng trust boundary.
2. Phân biệt lỗi **transport downgrade**, **authentication downgrade** và **business authorization**.
3. Viết security contract cho **Export Worker → Grades API** gồm minimum TLS, hostname, mTLS client identity, fail-secure và action/resource.
4. Đề xuất chính sách HSTS phù hợp, giải thích **first-visit gap** và rủi ro bật `includeSubDomains` không kiểm kê.
5. Nêu sự khác biệt giữa TLS 1.3 → TLS 1.2 theo baseline và HTTPS → HTTP.
6. Thiết kế **hai positive tests và tám negative/fault tests** kèm cách quan sát side effect.
7. Lập kế hoạch chuyển một client legacy sang baseline mới mà không mở plaintext cho toàn bộ API.
8. Viết mini-ADR ghi rõ fallback được phép, fallback bị cấm và rủi ro còn lại.

### Hướng giải tham khảo

**Các lỗi:** hop gateway → API plaintext, worker retry HTTP, DB `prefer`, mesh PERMISSIVE dù endpoint cần mTLS, fallback sang `X-Partner-Id` tự khai, download thiếu object-level authorization. HSTS chưa triển khai là khoảng trống cần đánh giá ở browser entry; không tự chứng minh mọi lần truy cập đều bị tấn công.

**Contract:** worker chỉ gọi `https://grades.internal.example` qua TLS phiên bản được chấp nhận, kiểm tra chain/SAN/issuer, dùng workload identity riêng, không follow redirect xuống HTTP, không bỏ verify khi gặp lỗi. Grades API chỉ cấp method cho worker đúng identity, nạp job và tenant từ nguồn có thẩm quyền rồi phân quyền action.

**Positive tests:** worker đúng cert/job truy cập đúng course; client browser truy cập HTTPS và được xác thực hợp lệ. **Negative/fault tests:** cert server sai SAN, CA lạ, TLS 1.1-only, worker không client cert, workload notification gọi export method, gateway upstream TLS lỗi, redirect HTTPS→HTTP, DB cert sai, mesh plaintext bypass, client `X-Partner-Id` giả, wrong-tenant job, lỗi PDP.

**Kỳ vọng:** không có HTTP retry/credential leak, không có DB/queue/report side effect khi bị từ chối. **Migration:** đo client legacy, nâng TLS stack, canary, chỉ dùng ngoại lệ có scope/owner/hạn kết thúc và không đưa dữ liệu nhạy cảm qua kênh thiếu bảo vệ.

## 35. Những ngộ nhận thường gặp

**“HTTPS thất bại thì chuyển HTTP chỉ ảnh hưởng hiệu năng.”** Đó có thể là mất bí mật/toàn vẹn/danh tính của hop, đúng mục tiêu của kẻ tấn công gây lỗi.

**“Có redirect 301 sang HTTPS là không có SSL stripping.”** Redirect được gửi trên HTTP lần đầu không tự được xác thực; HSTS/preload có vai trò riêng đối với browser.

**“Bật HSTS là bảo vệ mọi backend client.”** HSTS chủ yếu áp dụng cho user agent hỗ trợ; API clients/DB drivers không tự học HSTS từ browser.

**“TLS 1.2 luôn là downgrade nguy hiểm.”** Nếu TLS 1.2 đạt baseline đã được phê duyệt và xác minh đầy đủ, kết nối có thể hợp lệ; cần xét chính sách thực.

**“TLS_FALLBACK_SCSV ngăn được mọi downgrade.”** Nó xử lý một lớp fallback-version, không thay minimum-version, hostname verification hoặc chặn HTTP.

**“TLS 1.3 tự đảm bảo ứng dụng không bao giờ fallback plaintext.”** Mã ứng dụng và cấu hình proxy vẫn có thể tự làm điều đó nếu không kiểm soát.

**“Có TLS thì không cần xác minh certificate.”** Encryption với peer không xác thực có thể bảo vệ kênh tới **sai đối tượng**.

**“HTTP/3 xuống HTTP/2 chắc chắn là mất bảo mật.”** Điều đó tùy thuộc hai đường có giữ cùng thuộc tính bắt buộc hay không.

**“STARTTLS có sẵn nên chắc chắn không gửi plaintext.”** Nếu TLS là tùy chọn, ứng dụng có thể vẫn gửi plaintext khi nâng cấp thất bại.

**“Mạng nội bộ không cần TLS.”** Threat model có thể gồm workload bị chiếm, route sai hoặc người vận hành; phải đánh giá từng hop thay vì chỉ tên subnet.

**“Mesh đã bật mTLS nên không còn đường plaintext.”** Có thể có chế độ PERMISSIVE, port không trong mesh hoặc direct backend bypass.

**“mTLS hợp lệ chứng minh client có quyền mọi tài nguyên.”** Danh tính peer không thay service/business authorization.

**“Database `require` ở mọi driver đều xác minh hostname.”** Semantics phụ thuộc driver và cấu hình; cần kiểm tra `verify-full`/tương đương khi phù hợp.

**“Lỗi certificate là dấu hiệu cần mở `verify=false`.”** Đây thường là tín hiệu phải sửa trust chain, SAN, CA hoặc rotation.

**“Một test không kết nối được chứng minh TLS đã chặn.”** Có thể do firewall/DNS; phải có positive baseline và đúng nguyên nhân thất bại.

**“Chống downgrade ở transport là đủ bảo vệ bảng điểm.”** API vẫn cần kiểm tra job, actor, action, tenant, trạng thái và quyền dữ liệu.

## 36. Checklist review chống downgrade protocol

- [ ] Có liệt kê đầy đủ các hop chứa dữ liệu/credential nhạy cảm?
- [ ] Mỗi hop có **security baseline** được ghi thành contract rõ ràng?
- [ ] URL/scheme đích nằm trong allowlist cấu hình thay vì do client chọn tùy ý?
- [ ] Có cấm HTTPS → HTTP fallback cho endpoint nhạy cảm?
- [ ] TLS client giữ certificate verification và hostname/SAN validation?
- [ ] Có minimum TLS version phù hợp, không tự retry xuống phiên bản bị cấm?
- [ ] Cipher/TLS library và certificate profile được duy trì theo policy?
- [ ] Có hiểu TLS_FALLBACK_SCSV và cơ chế TLS 1.3 đúng phạm vi, không coi là thay baseline?
- [ ] HSTS được phát từ HTTPS phù hợp trên browser-facing domain?
- [ ] First-visit gap và preload được đánh giá theo user agents và yêu cầu vận hành?
- [ ] `includeSubDomains` chỉ bật sau khi kiểm tra hệ thống subdomain?
- [ ] HTTP listener không xử lý request nhạy cảm hoặc bypass yêu cầu kênh?
- [ ] Mixed content, redirect và cookie có thể làm lộ credential/body được kiểm soát?
- [ ] Client HTTP không tự follow redirect xuống scheme/host không được duyệt?
- [ ] Với STARTTLS bắt buộc, không gửi secret trước khi nâng cấp và xác minh xong?
- [ ] Với SMTP cơ hội, mức đảm bảo và ngoại lệ đã được mô tả đúng?
- [ ] Với DB/broker, TLS mode được hiểu theo driver và xác minh peer đúng?
- [ ] Upstream proxy dùng TLS verification, không có `proxy_ssl_verify off`?
- [ ] Nếu mesh yêu cầu mTLS, chế độ và đường áp policy có thật sự bắt buộc?
- [ ] Workload có identity riêng, không dùng chung cert/secret tùy tiện?
- [ ] Service authorization và business authorization không bị thay bằng mTLS handshake?
- [ ] Không có fallback từ mTLS sang `X-Internal` hoặc identity header tự khai?
- [ ] Backend, legacy port và batch job không có đường bypass không đạt baseline?
- [ ] Phạm vi hỗ trợ TLS 1.2/1.3 được xác định theo yêu cầu, không phải cờ toàn cục tùy tiện?
- [ ] Client legacy được kiểm kê; ngoại lệ có owner, scope, hạn kết thúc và kiểm soát bù?
- [ ] Khi CA/cert/IdP/PDP lỗi, hệ thống từ chối/defer thay vì bật chế độ yếu?
- [ ] Certificate/key có kế hoạch rotation, expiry monitoring và incident response?
- [ ] Test có positive baseline chứng minh kênh đúng hoạt động?
- [ ] Test phủ sai SAN, CA, client cert, phiên bản và redirect HTTPS → HTTP?
- [ ] Test phủ valid TLS/mTLS nhưng unauthorized action hoặc wrong-tenant job?
- [ ] Test xác minh không có DB, queue, report hoặc credential side effect khi từ chối?
- [ ] Runtime test chạy đúng ingress/proxy/mesh/DB datapath chứ không chỉ mock?
- [ ] CI/IaC kiểm tra thay đổi `allowInsecure`, TLS minimum, CA, mode, port, route?
- [ ] Log/telemetry không ghi key, token, cookie hoặc dữ liệu học viên ngoài nhu cầu?
- [ ] Có ADR, owner, trade-off, residual risk và trigger review khi cấu hình thay đổi?

## 37. Điểm cần ghi nhớ

**Chống downgrade protocol** là bảo vệ **mức an toàn tối thiểu đã cam kết** trong mọi tình huống thương lượng, redirect, retry, TLS termination và lỗi hệ thống. HTTPS → HTTP, `verify=false`, phiên bản/cipher dưới baseline, STARTTLS bị bỏ qua hoặc mTLS bị thay bằng header tự khai đều có thể phá vỡ ranh giới tin cậy. Ngược lại, fallback giữa những giao thức vẫn giữ đủ bí mật, toàn vẹn và danh tính **không tự động là lỗi bảo mật**. Hãy thiết kế contract cho từng hop, kiểm chứng certificate/SAN và workload identity, dùng HSTS đúng phạm vi, hiểu giới hạn của các cơ chế chống downgrade ở tầng TLS, quản lý client cũ bằng migration có phê duyệt và **fail-secure thay vì fail-open**. Cuối cùng, một kênh đúng protocol vẫn phải có **service/business authorization theo actor–action–resource–context**. Chỉ có thể kết luận thiết kế chống downgrade hiệu quả khi **test trên đường kết nối thật** chứng minh đường yếu bị chặn và không tạo dữ liệu hay side effect trái phép.
