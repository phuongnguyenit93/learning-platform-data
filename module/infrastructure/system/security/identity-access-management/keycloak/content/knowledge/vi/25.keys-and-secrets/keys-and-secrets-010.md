# Tách khóa, client và bí mật giữa các môi trường

## Mục tiêu và phạm vi

Một nền tảng học tập có thể có môi trường phát triển, kiểm thử, staging và production. Nếu những môi trường này dùng chung khóa ký, client secret hoặc tài khoản kết nối, một sự cố ở nơi thử nghiệm có thể ảnh hưởng trực tiếp tới đăng nhập và dữ liệu thật.

Bài học thuộc chương **Khóa và bí mật**, giúp bạn:

- Thiết kế ranh giới giữa các môi trường ở cấp triển khai, realm, issuer, client và kho bí mật.
- Phân biệt cấu hình nên được chuẩn hóa với khóa, credential và trạng thái phải độc lập.
- Quảng bá thay đổi cấu hình từ môi trường thấp lên production mà không mang theo bí mật hoặc dữ liệu người dùng.
- Kiểm chứng API từ chối token khác môi trường và pipeline không thể dùng nhầm credential sản xuất.
- Xử lý trường hợp đã sao chép khóa hoặc bí mật production sang môi trường thử nghiệm.

Ví dụ dùng Keycloak làm nền tảng quản lý danh tính tập trung cho portal, API khóa học và tác vụ đồng bộ. Các nguyên tắc áp dụng cho nhiều ngôn ngữ và kiểu triển khai, không phụ thuộc framework ứng dụng cụ thể. Tên domain, client, đường dẫn kho và phiên bản trong bài đều là minh họa.

## 1. Tách môi trường là giới hạn phạm vi tin cậy

### 1.1. Những sự cố cần ngăn chặn

Giả sử staging được phép:

- Cho lập trình viên thử các cấu hình đăng nhập mới.
- Tạo người dùng thử có role quản trị.
- Tăng mức log khi chẩn đoán.
- Thay đổi provider và restart thường xuyên.

Production lại phải bảo vệ tài khoản thật, quyền truy cập thật và tính sẵn sàng của hệ thống. Hai bên có mức độ tin cậy vận hành khác nhau. Nếu dùng chung credential, người có quyền ở staging có thể vô tình hoặc cố ý sử dụng quyền đó tại production.

Mục tiêu tách môi trường có thể diễn đạt thành bốn yêu cầu:

```text
Credential ở dev/staging không xác thực được với tài nguyên production.
Token do issuer dev/staging phát hành không được API production chấp nhận.
Thao tác xoay hoặc xóa ở non-production không làm đổi trạng thái production.
Khôi phục hoặc tái tạo non-production không cần đọc bí mật production.
```

Không thể đạt các yêu cầu này chỉ bằng cách đổi màu giao diện hoặc thêm hậu tố `-dev` vào tên client. Tên giúp con người nhận biết; quyền và chuỗi tin cậy mới quyết định khả năng truy cập thực tế.

### 1.2. Cấu hình giống nhau không đồng nghĩa giá trị bí mật giống nhau

Staging nên có cấu hình đủ gần production để thử được flow, role, mapper và quá trình triển khai. Sự tương đồng này không đòi hỏi dùng cùng private key, mật khẩu hay tài khoản bên ngoài.

| Thành phần | Có thể chuẩn hóa giữa môi trường | Phần cần độc lập hoặc ánh xạ theo môi trường |
|---|---|---|
| Authentication flow | Cấu trúc bước và chính sách đã kiểm soát | Tài khoản thật, phiên, credential và đầu kết nối |
| Client scope, role, mapper | Mô hình và ý nghĩa nghiệp vụ | Gán quyền cho người dùng/service account thật |
| Client | Loại ứng dụng, flow cần bật, cấu hình PKCE | Bản đăng ký cụ thể, redirect URI, secret, khóa client |
| Realm signing | Thuật toán và yêu cầu độ mạnh | Cặp khóa riêng/công khai, vòng đời và lịch xoay |
| SMTP, LDAP, IdP ngoài | Kiểu tích hợp và chính sách TLS | Tài khoản, credential, endpoint, phạm vi dữ liệu |
| Kho bí mật | Cách cấp quyền và phân phối | Namespace, quyền đọc, giá trị và phiên bản |
| Vận hành | Quy trình kiểm tra và quan sát | Quyền quản trị, dữ liệu log, backup và phục hồi |

## 2. Chọn ranh giới triển khai và realm

### 2.1. Realm tạo ranh giới quản lý logic

Realm là không gian quản lý người dùng, client, role và group. Mỗi realm có cấu hình và các tài nguyên quản lý riêng. Các khái niệm realm và quyền quản trị được mô tả trong [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Có thể tạo các realm riêng trên một triển khai, chẳng hạn `learning-dev` và `learning-prod`. Điều đó giúp tách namespace danh tính, nhưng các realm vẫn có thể dùng chung:

- Tiến trình hoặc cụm Keycloak.
- Database và đường sao lưu.
- Hệ thống file, volume hoặc provider cấp khóa.
- Quản trị viên cấp cao, pipeline và credential quản lý triển khai.
- Tài nguyên CPU, bộ nhớ và khả năng chịu lỗi.

Vì vậy, riêng realm không phải ranh giới cách ly tương đương máy chủ hoặc tài khoản hạ tầng riêng. Một sự cố ở quyền quản trị cao, tiến trình hoặc nguồn dữ liệu dùng chung có thể ảnh hưởng nhiều realm.

### 2.2. Mức tách nên theo rủi ro thực tế

| Phương án | Lợi ích | Phụ thuộc chung cần hiểu |
|---|---|---|
| Client dev và prod trong cùng realm | Ít thành phần để vận hành | Cùng issuer, danh tính và nhiều chính sách realm; không tạo ranh giới môi trường mạnh |
| Realm riêng trong cùng triển khai | Tách namespace và nhiều cấu hình quản lý | Chung vận hành, quản trị cấp cao, hạ tầng và nguồn dữ liệu |
| Triển khai riêng cho production và non-production | Giảm phạm vi lỗi và quyền dùng chung | Vẫn cần kiểm tra IAM, kho bí mật, pipeline, backup và dịch vụ ngoài |
| Triển khai cùng tài khoản hạ tầng/kho riêng theo môi trường | Ranh giới sâu hơn cho quyền và dữ liệu | Tăng chi phí vận hành và yêu cầu quản lý cấu hình nhất quán |

Với hệ thống có dữ liệu thật và yêu cầu bảo mật đáng kể, nên thiết kế production tách khỏi hạ tầng thử nghiệm theo mức rủi ro tổ chức chấp nhận. Nếu do giới hạn nguồn lực phải dùng chung một số lớp, ghi rõ lớp nào dùng chung, ai có quyền và sự cố nào có thể vượt ranh giới.

Một triển khai riêng nhưng dùng chung tài khoản quản trị toàn quyền, cùng secret production trong pipeline dev và cùng bản sao database vẫn chưa đạt mục tiêu cách ly.

```mermaid
flowchart TB
    T[Mẫu cấu hình được kiểm soát] --> D[Triển khai dev]
    T --> S[Triển khai staging]
    T --> P[Triển khai production]
    VD[Kho bí mật dev] --> D
    VS[Kho bí mật staging] --> S
    VP[Kho bí mật production] --> P
    D --> AD[Ứng dụng và API dev]
    S --> AS[Ứng dụng và API staging]
    P --> AP[Ứng dụng và API production]
```

Các mũi tên từ kho bí mật chỉ đi tới workload của cùng môi trường. Mẫu cấu hình được chia sẻ không chứa các giá trị bí mật của ba kho.

## 3. Issuer là một phần của danh tính môi trường

### 3.1. Dùng issuer rõ ràng và ổn định

Ví dụ triển khai riêng nhưng giữ cùng tên realm:

| Môi trường | Issuer minh họa |
|---|---|
| Dev | `https://sso.dev.example.org/realms/learning` |
| Staging | `https://sso.staging.example.org/realms/learning` |
| Production | `https://sso.example.org/realms/learning` |

Tên realm giống nhau không làm ba issuer giống nhau. Ngược lại, đổi tên client thành `portal-dev` trong cùng issuer không tạo ra một máy chủ phát hành độc lập.

Cấu hình discovery của Keycloak được công bố ở đường dẫn `/realms/{realm-name}/.well-known/openid-configuration`. Client có thể dùng metadata này để lấy endpoint của đúng issuer. Xem [Keycloak: Securing applications and services with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

Ứng dụng production phải lấy metadata từ issuer production được cấu hình tin cậy. Không đọc `iss`, `jku` hoặc URL khác do token tự cung cấp rồi tải khóa tùy ý từ mạng để quyết định tin cậy.

### 3.2. Client ID có thể giống, nhưng bản đăng ký phải riêng

Có thể sử dụng client ID `course-api` trong cả ba realm/triển khai để chuẩn hóa cấu hình. Trong mỗi môi trường, đó là một bản đăng ký độc lập. Không cần làm client ID bí mật và cũng không coi việc thêm tên môi trường vào ID là biện pháp thay thế tách issuer.

Nếu cùng dùng audience `course-api`, API production càng phải xác minh issuer chính xác. Token staging có thể mang cùng audience và role nhưng vẫn phải bị từ chối tại production.

```text
Token A:
  iss = https://sso.staging.example.org/realms/learning
  aud = course-api
  role = course-admin

API production chỉ tin:
  iss = https://sso.example.org/realms/learning
  aud chứa audience đã cấu hình cho API

Kết quả: Token A bị từ chối trước khi cấp quyền quản trị.
```

Không dùng claim tự đặt như `environment=prod` làm bằng chứng duy nhất. Một issuer staging có thể phát hành claim mang chuỗi đó nếu cấu hình bị thay đổi; API vẫn phải dựa vào issuer và khóa đã được tin cậy từ trước.

### 3.3. Chữ ký hợp lệ chưa đủ

Bên xác minh cần ràng buộc thuật toán, issuer, audience, thời gian và loại token đúng mục đích. Các yêu cầu này được trình bày trong [RFC 8725, phần 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Mã giả cho API production:

```text
config = load_trusted_production_configuration()
key_set = cache_scoped_to(config.issuer, config.jwks_uri)

claims = verify_with_library(
    token,
    trusted_keys = key_set,
    allowed_algorithms = config.allowed_algorithms,
    expected_issuer = config.issuer,
    expected_audience = config.api_audience
)

validate_time_and_token_purpose(claims)
apply_production_authorization_policy(claims)
```

Không cache khóa chỉ theo `kid` trên toàn bộ hệ thống. `kid` là gợi ý chọn khóa trong ngữ cảnh tập khóa, không phải định danh toàn cầu của môi trường. Cache phải được phân vùng theo issuer tin cậy và cấu hình tương ứng. Hai realm có `kid` giống nhau không được khiến API dùng nhầm khóa hoặc bỏ qua kiểm tra issuer.

## 4. Khóa ký và khóa mã hóa phải có vòng đời riêng

### 4.1. Không sao chép private key giữa môi trường

Production và non-production có thể dùng cùng thuật toán, nhưng phải tạo vật liệu khóa độc lập. Nếu dùng chung private key, nơi có mức bảo vệ thấp hơn có thể tạo chữ ký bằng vật liệu mà nơi còn lại đang tin cậy.

Ngay cả khi các API đều kiểm tra issuer đúng, việc tái sử dụng khóa vẫn làm tăng rủi ro: người có private key có khả năng tự tạo nội dung token và ký nó. Không coi kiểm tra issuer là lý do để chấp nhận chia sẻ private key.

Cần tách:

- Khóa ký token và các hiện vật liên quan của từng realm/môi trường.
- Khóa mã hóa hoặc giải mã của các tích hợp cần dùng.
- Khóa riêng của client khi xác thực bằng chữ ký.
- Quyền truy cập provider khóa hoặc hệ thống quản lý khóa bên ngoài.
- Bản sao lưu có chứa vật liệu khóa và quyền khôi phục chúng.

Với các khóa hoặc chứng thư chỉ có tính công khai, việc phân phối cho bên xác minh là bình thường. Điều cần kiểm soát là chúng được gắn vào **tập tin cậy nào**. Không đưa khóa công khai staging vào tập tin cậy của API production chỉ để một bài kiểm thử chạy qua.

### 4.2. Không xoay đồng loạt chỉ vì dùng chung mẫu cấu hình

Mẫu cấu hình có thể quy định thuật toán và lịch nhắc xoay, nhưng thời điểm thực hiện cần được điều phối theo môi trường. Thử quy trình ở dev/staging trước rồi áp dụng production giúp phát hiện lỗi mà không kéo mọi môi trường vào cùng sự cố.

Việc xoay có hai mốc: bắt đầu ký bằng khóa mới và ngừng tin khóa cũ. Giữ khóa cũ để xác minh hiện vật còn hợp lệ theo kế hoạch của chính môi trường đó. Không dùng lịch token staging để tính thời điểm gỡ khóa production.

Nếu nguồn khóa từng bị sao chép sang môi trường ít tin cậy, tình huống cần được đánh giá như khả năng lộ private key. Giữ khóa cũ trong thời gian dài để bảo toàn token có thể tiếp tục giữ khả năng giả mạo. Khi đó phải dùng kế hoạch ứng cứu, không chỉ lịch xoay định kỳ.

## 5. Tách client, redirect URI và quyền service account

### 5.1. Mỗi môi trường có tập URL cho phép riêng

Ví dụ client web `learning-portal`:

| Trường | Staging | Production |
|---|---|---|
| URL ứng dụng | `https://portal.staging.example.org` | `https://portal.example.org` |
| Redirect URI | `https://portal.staging.example.org/oidc/callback` | `https://portal.example.org/oidc/callback` |
| Web origin cần cho phép | `https://portal.staging.example.org` | `https://portal.example.org` |
| Đích sau đăng xuất | URL đã đăng ký của staging | URL đã đăng ký của production |
| Credential backend | Giá trị riêng của staging | Giá trị riêng của production |

Ngoài redirect URI, kiểm tra Root URL, Home URL, Admin URL, post-logout redirect URI và các URL gọi ngược phù hợp cấu hình thực tế. Một trường còn trỏ staging có thể gửi thông báo hoặc kết quả giao thức tới sai môi trường.

Đăng ký URI chính xác, chỉ cho phép những đích cần thiết. Không thêm `localhost`, domain dev hoặc wildcard rộng vào client production để tiện thử. Thực hành đối chiếu redirect URI chính xác và tránh open redirect được mô tả trong [RFC 9700, phần 4.1.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.1.3).

CORS và Web Origins không thay thế xác thực hay phân quyền API. Việc một trình duyệt bị chặn đọc response không chứng minh token staging không dùng được khi gửi từ công cụ ngoài trình duyệt. Phải kiểm tra token tại nơi chấp nhận yêu cầu.

### 5.2. Public client không cần secret giả

Ứng dụng chạy hoàn toàn trong trình duyệt hoặc ứng dụng native không thể bảo vệ một client secret nhúng trong mã phân phối cho người dùng. Thiết kế loại client và flow đúng, chẳng hạn Authorization Code với PKCE phù hợp yêu cầu, thay vì tạo một secret rồi cho rằng mỗi môi trường đã được bảo vệ.

Backend confidential client cần credential độc lập theo môi trường. Nó có thể là secret hoặc vật liệu khóa của phương thức xác thực được chọn. Không đặt secret backend vào gói JavaScript, cấu hình frontend công khai hoặc biến được công cụ build đưa vào mã trình duyệt.

Việc tách môi trường không thay thế thiết kế flow đúng: mỗi môi trường vẫn cần cấu hình kiểu client, redirect URI và yêu cầu xác thực phù hợp.

### 5.3. Service account ở staging không có quyền production

Tác vụ CI, đồng bộ hoặc quản trị nên có client/service account theo môi trường và mục đích. Chỉ cấp role, scope và quyền quản trị tối thiểu để thực hiện nhiệm vụ.

Một client staging không nên có credential có thể gọi Admin API production. Pipeline dựng dữ liệu thử không cần được đọc danh sách người dùng thật. Nếu có quy trình quảng bá thay đổi vào production, dùng danh tính triển khai production được kiểm soát riêng, thay vì cấp thêm role cho cùng credential dev.

Không chỉ xét tên role. Một role `realm-admin` trong môi trường không đúng có thể là quyền rất lớn. Cần đối chiếu issuer, realm đích, client quản trị và endpoint thật của thao tác.

## 6. Tách kho bí mật và các kết nối ra ngoài

### 6.1. Namespace riêng phải đi cùng quyền riêng

Ví dụ cấu trúc tham chiếu trong kho quản lý bí mật:

```text
learning/dev/oidc/portal-client-secret
learning/staging/oidc/portal-client-secret
learning/prod/oidc/portal-client-secret

learning/dev/smtp/credential
learning/staging/smtp/credential
learning/prod/smtp/credential
```

Đây là quy ước minh họa cho kho ngoài, không phải đường dẫn chuẩn bắt buộc của Keycloak. Một workload staging chỉ nên đọc nhánh staging. Nếu cả ba nhánh đều đọc được bằng cùng danh tính, đổi tên chưa tạo ra cách ly quyền.

Một biểu thức `${vault.portalSecret}` trong hai triển khai có thể có cùng tên logic, miễn provider và kho cấp giá trị của đúng môi trường. Phải xác minh namespace, đường mount, resolver và quyền workload; không mặc định biểu thức tự nhận biết dev hay prod.

Các trường và quy tắc sử dụng Vault cần theo khả năng phiên bản Keycloak đang chạy. Xem [Keycloak: Using a vault](https://www.keycloak.org/server/vault). Không thêm tham chiếu vào một trường bất kỳ rồi giả định giá trị sẽ được phân giải.

### 6.2. Mỗi kết nối ngoài có ranh giới tương ứng

| Phụ thuộc | Thiết kế non-production | Điều không nên mang từ production |
|---|---|---|
| SMTP | Máy chủ thử/sandbox, tài khoản riêng, người nhận được kiểm soát | Credential gửi mail thật và tập địa chỉ người dùng thật |
| LDAP | Thư mục thử hoặc OU/phạm vi được cấp riêng theo chính sách | Bind account production có quyền rộng, toàn bộ dữ liệu thư mục thật |
| IdP OIDC ngoài | Bản đăng ký client riêng, callback staging rõ ràng | Client secret và tập redirect URI của client production |
| Tích hợp SAML | Entity ID, endpoint và tập tin cậy được quản lý riêng | Khóa riêng production hoặc metadata trộn nhiều môi trường ngoài ý muốn |
| Database | Database/credential theo ranh giới triển khai | Tài khoản production cấp quyền cho workload thử nghiệm |
| Logging và backup | Quyền và thời hạn lưu phù hợp dữ liệu thử | Bản sao chứa credential hoặc dữ liệu production để tiện debug |

Nếu phải dùng cùng một IdP doanh nghiệp để nhân viên đăng nhập vào nhiều môi trường, vẫn nên có bản đăng ký tích hợp và credential riêng. Cùng nguồn người dùng không bắt buộc dùng cùng client secret. Cần giới hạn ai được vào môi trường thử và tránh ánh xạ nhóm quyền production thành quyền quá rộng một cách tự động.

Nếu yêu cầu kiểm thử cần dữ liệu gần thật, thiết kế bộ dữ liệu đã giảm nhận dạng hoặc dữ liệu tổng hợp. Không sao chép toàn bộ directory chỉ vì tài khoản bind được đặt chế độ đọc. Quyền đọc vẫn có thể làm lộ dữ liệu cá nhân và cấu trúc tổ chức.

### 6.3. Môi trường thử không được tạo tác động thật ngoài ý muốn

Một lỗi import SMTP production vào staging có thể khiến thư đặt lại mật khẩu thử đến người dùng thật. Một lỗi LDAP writable có thể sửa hồ sơ thật. Một lỗi cấu hình endpoint có thể làm tác vụ thử gọi API production.

Dùng nhiều lớp để giảm rủi ro:

- Credential riêng và quyền tối thiểu.
- Endpoint được quản lý theo môi trường.
- Egress/network policy chặn đường không cần thiết.
- Tài khoản, địa chỉ email và dữ liệu thử có kiểm soát.
- Kiểm tra cấu hình trước khi cho workload chạy tác vụ nền.

Không chỉ dựa vào một cờ `ENV=staging`. Mạng và quyền cần hỗ trợ ranh giới đó ngay cả khi ứng dụng bị cấu hình sai.

## 7. Quảng bá cấu hình, không sao chép trạng thái production

### 7.1. Những gì nên đi qua quy trình phát hành

Một thay đổi cấu hình có thể gồm:

- Thêm role hoặc client scope đã duyệt.
- Thay mapper với ý nghĩa nghiệp vụ rõ ràng.
- Cập nhật authentication flow và chính sách MFA.
- Thay cấu trúc client hoặc quy tắc hạn chế redirect URI.
- Điều chỉnh cấu hình provider theo mẫu đã kiểm soát.

Những giá trị phụ thuộc môi trường được lấy từ lớp cấu hình riêng. Khóa và secret được tạo hoặc cấp tại môi trường đích. Người dùng thật, phiên, OTP/WebAuthn credential, token và trạng thái broker không phải dữ liệu cần đi theo gói quảng bá thông thường.

Không dùng thao tác sao chép toàn bộ database hoặc một bản xuất chứa thông tin nhạy cảm làm phương pháp mặc định để tạo staging. Chúng có thể kéo theo vật liệu khóa, credential, người dùng và cấu hình ra ngoài phạm vi bảo vệ ban đầu. Định dạng và nội dung bản xuất phải được đánh giá theo phiên bản và tùy chọn cụ thể; không coi mọi export là đã làm sạch sẵn.

### 7.2. Dùng mẫu chung và lớp tham số theo môi trường

Ví dụ cấu hình ý định:

```yaml
# Tài liệu ý định triển khai, không phải schema import realm của Keycloak.
application: learning-portal
clientId: learning-portal
flows:
  authorizationCode: true
  pkceRequired: true

environments:
  staging:
    issuer: https://sso.staging.example.org/realms/learning
    redirectUri: https://portal.staging.example.org/oidc/callback
    clientCredentialRef: learning/staging/oidc/portal-client-secret
  production:
    issuer: https://sso.example.org/realms/learning
    redirectUri: https://portal.example.org/oidc/callback
    clientCredentialRef: learning/prod/oidc/portal-client-secret
```

Quy trình triển khai ánh xạ tài liệu này sang cấu hình được Keycloak hỗ trợ. Không tự đưa các trường minh họa vào Admin API hoặc import realm rồi mặc định chúng có tác dụng.

Bộ dựng cấu hình nên dùng danh sách trường cho phép và validate kiểu dữ liệu. Một thao tác tìm-thay domain trên file export có thể bỏ sót URL, secret nhúng, mapper hoặc trạng thái provider. Những trường không được hỗ trợ cần làm quá trình dựng thất bại có giải thích, thay vì bị bỏ qua âm thầm.

### 7.3. Các bước quảng bá có thể kiểm tra được

```text
Mẫu cấu hình + thay đổi được duyệt
    -> dựng bản cấu hình theo môi trường
    -> kiểm tra issuer/URL/tham chiếu/quyền
    -> triển khai bằng danh tính của môi trường đích
    -> cấp secret và khóa riêng tại đích
    -> thử luồng đăng nhập/API/thu hồi phù hợp
    -> lưu bằng chứng không chứa giá trị bí mật
```

Các giá trị trả về từ Admin API, export hoặc công cụ triển khai có thể bị che, bỏ hoặc thay bằng placeholder tùy ngữ cảnh. Không dùng chuỗi đã che như `**********` làm credential khôi phục. Quy trình phải biết giá trị nào là tham chiếu, giá trị nào do nguồn ngoài cấp và giá trị nào không có trong artifact.

## 8. CI/CD phải biết mình đang thao tác môi trường nào

### 8.1. Không suy môi trường chỉ từ tên branch

Một pipeline có thể mang tên `deploy-staging` nhưng vẫn gọi nhầm URL production do biến bị ghi đè. Trước thao tác có ghi, cần ràng buộc một tập thông tin đã kiểm soát:

```text
target environment
expected issuer
expected admin/API endpoint
expected realm
credential identity/scope
secret namespace
artifact/configuration revision
```

Nếu thông tin không khớp, dừng trước khi ghi. Không tự đổi qua endpoint khác sau khi gặp lỗi xác thực, không tìm credential có quyền cao hơn để “thử lại cho được”.

Danh tính deploy staging không có quyền triển khai production. Quyền đọc secret production không được trao cho mọi job chỉ vì cùng chạy trên một hệ thống CI. Artifact dùng chung nên chứa cấu hình và phần mềm, không chứa secret đã được chèn sẵn từ một môi trường.

### 8.2. Kiểm tra metadata công khai trước khi phát hành

Ví dụ Bash chỉ đọc discovery của issuer production đã xác định trước:

```bash
EXPECTED_ISSUER='https://sso.example.org/realms/learning'

curl --fail --silent --show-error \
  "$EXPECTED_ISSUER/.well-known/openid-configuration" \
  | jq --arg expected "$EXPECTED_ISSUER" \
      'if .issuer == $expected then
         {issuer, authorization_endpoint, token_endpoint, jwks_uri}
       else
         error("unexpected issuer")
       end'
```

Đây là kiểm tra issuer trong metadata. Pipeline cần kiểm tra tiếp các endpoint theo policy và xử lý đúng exit code của công cụ, kể cả lỗi trong pipeline shell. Không coi lệnh minh họa này là một hệ thống deploy hoàn chỉnh.

Không in access token quản trị, client secret hoặc toàn bộ biến môi trường để chứng minh đang vào đúng production. Dùng định danh workload, tên môi trường, revision và metadata an toàn.

### 8.3. Drift cần được phát hiện theo môi trường

Nếu một người thêm redirect dev vào client production bằng tay, lần phát hành tiếp theo phải nhận ra sai lệch. Cần có cách so sánh cấu hình hiện tại với ý định đã duyệt mà không kéo secret thật vào diff công khai.

Lưu ý rằng khác biệt theo môi trường có thể là hợp lệ: endpoint, credential reference, tài khoản và thời điểm xoay không cần giống nhau. So sánh nên chuẩn hóa những trường được phép khác, đồng thời vẫn phát hiện khóa dùng chung hoặc quyền bị cấp rộng.

## 9. Ma trận xác minh ranh giới

### 9.1. Kiểm tra âm tính quan trọng như kiểm tra thành công

Một lần đăng nhập production thành công chưa chứng minh staging bị cách ly. Cần thử cả những đường lẽ ra phải bị chặn, bằng tài khoản và công cụ đã được phép trong môi trường kiểm soát.

| Tình huống | Kết quả mong đợi |
|---|---|
| Token production, đúng audience và quyền gọi API production | Được chấp nhận khi mọi điều kiện khác đều đúng |
| Token staging mang cùng audience và role gọi API production | Bị từ chối do issuer/tập tin cậy không đúng |
| Token dev tự khai `environment=production` | Bị từ chối; claim đó không tạo sự tin cậy |
| Token production sai audience | Bị từ chối dù chữ ký đúng |
| Credential client staging gửi tới token endpoint production | Không xác thực được theo bản đăng ký production |
| Danh tính deploy staging gọi Admin API production | Bị chặn ở quyền hoặc ranh giới kết nối đã thiết kế |
| Workload dev đọc secret namespace production | Bị từ chối |
| Client production yêu cầu redirect tới callback staging hoặc localhost | Bị từ chối nếu không nằm trong thiết kế được duyệt |
| Job email staging | Chỉ đi tới dịch vụ/người nhận thử được cho phép |
| Tái tạo staging từ mẫu cấu hình | Hoạt động với khóa và secret staging, không cần đọc dữ liệu production |

Không dùng credential thật của production để “thử xem staging có nhận không” khi có thể chứng minh bằng metadata, quyền kho và thử token đã kiểm soát. Mỗi bài kiểm thử phải tránh tự tạo một đường rò rỉ mới.

### 9.2. Chứng minh khóa riêng không bị tái sử dụng

Với khóa bất đối xứng, có thể so sánh fingerprint của phần khóa công khai hoặc JWK thumbprint để phát hiện cùng vật liệu khóa ở nhiều môi trường. Không cần xuất private key để làm việc đó.

So sánh `kid` riêng lẻ không đủ:

- Hai `kid` khác nhau vẫn có thể trỏ cùng vật liệu khóa.
- Hai `kid` giống nhau có thể đại diện các khóa khác nhau trong hai issuer.

Kết quả kiểm kê nên gắn fingerprint với môi trường, issuer, thuật toán, mục đích và provider. Đối với secret dùng chung, dựa vào nguồn cấp, phiên bản và quy trình kiểm soát; không xuất toàn bộ plaintext ra một file để so sánh.

### 9.3. Kiểm tra đường phục hồi và node mới

Một node mới hoặc môi trường vừa phục hồi có thể dùng image/config cũ với mount nhầm namespace. Vì vậy, kiểm tra ranh giới cần bao phủ cả:

- Node được dựng mới từ artifact hiện tại.
- Khôi phục database và kết nối tới kho secret đúng môi trường.
- Mở rộng cụm sang vùng khác.
- Tác vụ nền như đồng bộ LDAP, gửi email hoặc gọi Admin API.
- Hành vi của ứng dụng khi discovery/JWKS tạm không truy cập được.

Không cho phép lỗi mạng làm ứng dụng chuyển sang issuer dự phòng của môi trường khác. Phương án sẵn sàng cao phải giữ cùng ranh giới tin cậy đã thiết kế, không chọn một nguồn danh tính yếu hơn vì nó còn hoạt động.

## 10. Khi phát hiện đã dùng chung khóa hoặc secret

### 10.1. Phân loại trước khi sửa

Ví dụ phát hiện staging và production có cùng fingerprint khóa ký. Cần trả lời:

1. Có cùng vật liệu khóa riêng hay chỉ trùng tên `kid`?
2. Khóa nằm ở đâu: provider, file, image, database snapshot hay backup?
3. Ai và workload nào đã đọc được nguồn chứa khóa?
4. Những API nào đang tin khóa đó và có kiểm tra issuer/audience đúng không?
5. Có credential khác cũng được sao chép cùng lần dựng staging không?

Không chỉ đổi `kid` hoặc đổi tên provider. Những thao tác đó không thay vật liệu khóa đã bị chia sẻ.

### 10.2. Khóa production đã sang nơi ít tin cậy

Nếu khả năng lộ private key production là có thật, xử lý như một sự cố có phạm vi phù hợp:

- Tạo khóa production mới tại nguồn an toàn, xác nhận mọi nơi phát hành đã chuyển.
- Quyết định rút tin cậy khóa cũ tại các bên xác minh, gồm cache JWKS và những bên pin khóa cố định.
- Đánh giá cần kết thúc phiên, thu hồi quyền hoặc yêu cầu đăng nhập lại ở đâu.
- Xử lý bản sao ở staging, artifact, image, backup và quyền truy cập liên quan.
- Theo dõi token/lỗi và hành vi bất thường trong giới hạn quan sát có được.

Chỉ tạo thêm khóa mới nhưng giữ khóa bị lộ được tin vô thời hạn không hoàn tất xử lý. Một token giả có thể có thời hạn do kẻ giữ private key tự đặt, nên không đủ để chờ “access token bình thường hết hạn”.

### 10.3. Secret kết nối đã dùng chung

Với client secret, SMTP credential hoặc LDAP bind password, tạo giá trị riêng tại nguồn sở hữu và chuyển đúng workload. Sau khi xác minh, thu hồi giá trị dùng chung theo mức độ khẩn cấp.

Đổi secret chỉ ở staging không làm production hết phụ thuộc vào giá trị cũ. Đổi giá trị tại nguồn dùng chung có thể làm cả hai phía lỗi. Cần kiểm kê mọi nơi tiêu thụ và phối hợp, thay vì sửa từng file mà không biết quyền phía hệ thống đích.

Không đưa giá trị production vào một kho staging mới rồi gọi đó là tách môi trường. Namespace mới phải chứa giá trị mới, với quyền truy cập mới phù hợp.

## 11. Sao lưu, dữ liệu và phục hồi theo môi trường

Bản sao lưu production nằm trong ranh giới bảo vệ production, kể cả khi chưa được khôi phục. Người có thể tải snapshot chứa khóa và credential có thể có khả năng vượt các kiểm soát ở Admin Console.

Khi cần tạo dữ liệu thử:

1. Ưu tiên dữ liệu tổng hợp hoặc tập đã được giảm nhận dạng theo quy trình.
2. Dựng realm/client từ cấu hình được kiểm soát.
3. Tạo người dùng, role assignment và credential thử riêng.
4. Cấp khóa và secret từ kho non-production.
5. Kiểm tra tác vụ nền và egress trước khi mở môi trường cho người dùng thử.

Không dựa vào bước “sau khi clone sẽ xóa secret” nếu bản clone đã được tạo ở nơi có quyền rộng hoặc đã khởi động và gọi hệ thống thật. Bản sao nhạy cảm đã tồn tại trong khoảng đó và có thể đã bị đọc.

Nếu tổ chức có nhu cầu phục hồi production vào môi trường cách ly để diễn tập, phải có thiết kế riêng về quyền, mạng, dữ liệu và tiêu hủy. Nó không tương đương staging thông thường cho lập trình viên sử dụng hằng ngày.

## 12. Bài tập áp dụng

Một nhóm dùng ba realm trong cùng cụm Keycloak. Client ID đều là `portal`. Để tiện thử, họ:

- Sao chép provider khóa production sang staging.
- Dùng chung secret của backend portal.
- Thêm `https://portal.dev.example.org/*` vào redirect URI của client production.
- Cho pipeline dev đọc toàn bộ kho secret.
- Chỉ cấu hình API kiểm tra chữ ký và audience `course-api`.

**Yêu cầu:** chỉ ra các đường vượt ranh giới và đề xuất thứ tự khắc phục.

**Hướng phân tích:**

1. API thiếu kiểm tra issuer nên có thể chấp nhận token ngoài môi trường nếu khớp chữ ký và audience. Cần ràng buộc nguồn phát hành và tập khóa đúng, đồng thời thử token chéo môi trường.
2. Provider khóa bị sao chép làm phát sinh nguy cơ private key production bị sử dụng ở staging. Cần đánh giá sự cố, tạo vật liệu mới và rút sự tin cậy cũ theo kế hoạch phù hợp; đổi tên realm hoặc `kid` không đủ.
3. Secret backend dùng chung cho phép credential từ môi trường thấp được thử với client production. Cấp credential độc lập tại từng bản đăng ký và thu hồi giá trị dùng chung.
4. Redirect URI của production cho phép đích dev, tạo đường đưa kết quả giao thức sang nơi ít tin cậy. Thu hẹp về callback production chính xác, kiểm tra cả logout và các URL khác.
5. Pipeline dev có thể đọc production secret, nên quyền kho phải được thu hẹp cùng với việc cấp lại những giá trị có khả năng đã lộ.
6. Ba realm chung cụm vẫn chung một số lớp rủi ro. Sau khắc phục khẩn cấp, đánh giá tách production ở cấp triển khai, quản trị, dữ liệu và backup.

Thứ tự cụ thể phụ thuộc bằng chứng đang bị khai thác và mức ảnh hưởng. Cần phối hợp sửa nơi phát hành, nơi xác minh và nơi lưu credential; không hoàn thành từng mục riêng lẻ rồi bỏ qua đường còn lại.

Một bản kiểm kê ranh giới hữu ích có thể viết như sau:

```text
Môi trường: production
Issuer và realm: giá trị đã được xác minh
Deployment/database/backup: ranh giới và người có quyền
Client: bản đăng ký, kiểu, flow, callback, audience
Khóa: fingerprint công khai, provider, chủ sở hữu, vòng đời
Secret: tham chiếu và phiên bản, không có plaintext
Danh tính triển khai: quyền và phạm vi
Tích hợp ngoài: endpoint, tài khoản/client, dữ liệu được truy cập
Bằng chứng từ chối chéo môi trường: mã kiểm thử và kết quả
Ngoại lệ còn dùng chung: lý do, rủi ro, người chịu trách nhiệm
```

Năng lực cần đạt là giải thích được một người hoặc workload có quyền ở staging **vẫn không có khả năng dùng quyền đó tại production**. Bằng chứng phải đến từ khóa độc lập, issuer được ràng buộc, client và credential riêng, quyền hạ tầng đúng phạm vi và các phép thử từ chối chéo môi trường.