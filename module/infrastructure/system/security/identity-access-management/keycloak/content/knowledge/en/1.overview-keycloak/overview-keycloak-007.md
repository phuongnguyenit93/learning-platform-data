# Các thành phần quản trị, tài khoản, giao thức và dữ liệu

Khi nhìn một hệ thống Keycloak, cần phân biệt nơi quản trị cấu hình, nơi người dùng quản lý tài khoản, các endpoint mà ứng dụng tích hợp và lớp lưu trữ phía sau. Những thành phần này có thể cùng thuộc một dịch vụ nhưng phục vụ các chủ thể và quyền hạn khác nhau.

Ví dụ xuyên suốt bài là realm `learning`, ứng dụng `learning-portal` và API `course-api`. Quản trị viên cấu hình cách đăng nhập; học viên tự quản lý một số thông tin tài khoản; ứng dụng sử dụng giao thức để đăng nhập và gọi API. Không có thành phần nào yêu cầu ứng dụng phải dùng một ngôn ngữ hay framework cụ thể.

## 1. Bản đồ tổng thể

```mermaid
flowchart TB
    AD[Quản trị viên] --> AC[Admin Console]
    AU[Tự động hóa được cấp quyền] --> AR[Admin REST API]
    U[Người dùng] --> UC[Account Console]
    B[Trình duyệt và ứng dụng] --> P[Endpoint OIDC hoặc SAML]
    AC --> K[Dịch vụ Keycloak và cấu hình realm]
    AR --> K
    UC --> K
    P --> K
    K --> DB[Cơ sở dữ liệu]
    K <--> C[Lớp cache và trạng thái cụm]
    K <--> EXT[LDAP hoặc IdP ngoài nếu tích hợp]
    OPS[Hệ thống giám sát] --> M[Health và metrics nếu được bật]
```

Sơ đồ biểu diễn các nhóm chức năng, không khẳng định chúng là các máy chủ tách biệt. Trong triển khai thật, proxy, tên miền, mạng nội bộ, database và các node Keycloak được bố trí theo yêu cầu vận hành.

| Nhóm thành phần | Chủ thể thường sử dụng | Mục tiêu |
|---|---|---|
| Quản trị | Quản trị viên, công cụ tự động hóa | Quản lý realm, client, người dùng và chính sách |
| Tài khoản | Người dùng cuối | Tự quản lý thông tin và yếu tố đăng nhập được cho phép |
| Giao thức | Client, trình duyệt, API | Trao đổi yêu cầu xác thực, token và thông điệp liên kết |
| Dữ liệu | Keycloak và các hệ thống tích hợp | Lưu cấu hình, danh tính, thông tin xác thực và trạng thái cần thiết |

## 2. Nhóm quản trị: Admin Console và Admin REST API

### Admin Console

Admin Console là giao diện để thực hiện các tác vụ quản trị. Realm là phạm vi logic chứa những đối tượng như user, group, role và client. Quản trị viên cần chú ý realm đang được chọn trước khi đọc hoặc thay đổi cấu hình. Một deployment có thể phục vụ nhiều realm. [Keycloak Server Administration — Configuring realms](https://www.keycloak.org/docs/latest/server_admin/#_configuring-realms).

Trong ví dụ, đổi redirect URI của `learning-portal` ở realm `learning` không đồng nghĩa đã đổi cấu hình một client trùng tên ở realm `testing`. Tên client chỉ có ý nghĩa cùng ngữ cảnh chứa nó.

Các nhóm đối tượng cần nhận diện khi đọc cấu hình:

| Đối tượng | Cách hiểu trong nền tảng đào tạo |
|---|---|
| Realm | Không gian cấu hình và danh tính, ví dụ `learning` |
| Client | Bên tích hợp với Keycloak, ví dụ cổng học viên hoặc một dịch vụ |
| User | Tài khoản người dùng hoặc biểu diễn người dùng từ nguồn được liên kết |
| Role | Nhãn vai trò được dùng trong mô hình quyền |
| Group | Nhóm người dùng để quản lý tư cách thành viên và các ánh xạ phù hợp |
| Client scope và mapper | Cấu hình phạm vi và cách đưa thông tin vào thông điệp/token |
| Authentication flow | Cách tổ chức các bước xác thực |
| Identity provider/User federation | Cấu hình quan hệ với nguồn danh tính hoặc kho người dùng bên ngoài |

Role `instructor` phục vụ ứng dụng không tự trở thành quyền quản trị Keycloak. Ngược lại, cấp quyền quản trị user cho một nhân viên hỗ trợ có thể cho phép họ tác động đến danh tính dù họ không có quyền sửa khóa học. Hai mô hình quyền cần được xác định theo mục đích của từng hệ thống.

### Admin REST API

Admin REST API cung cấp giao diện quản trị bằng chương trình. Ví dụ, một quy trình được cấp quyền có thể tạo tài khoản, đọc cấu hình client hoặc quản lý nhóm. Tài liệu API xác định endpoint, phương thức và biểu diễn dữ liệu. [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Đây là API có quyền quản trị, không phải đường tắt cho mọi lời gọi của trình duyệt người dùng. Một access token dành cho `course-api` không mặc nhiên được phép gọi Admin REST API.

Ví dụ đường dẫn quản trị thường gặp, tính tương đối từ base URL phù hợp của hệ thống:

```text
/admin/realms/learning/users
```

Không cần cấp toàn quyền realm cho một công cụ chỉ làm một tác vụ hẹp. Tự động hóa phải có danh tính và quyền tương ứng với nhiệm vụ, đồng thời có cách lưu vết thay đổi để xác định ai đã tác động đến cấu hình.

## 3. Nhóm tài khoản: Account Console và trải nghiệm đăng nhập

Account Console phục vụ người dùng quản lý tài khoản của chính mình. Tùy chính sách và tính năng được cấu hình, người dùng có thể sửa hồ sơ, thiết lập yếu tố xác thực hoặc quản lý các liên kết danh tính. [Keycloak Getting Started — Account Console](https://www.keycloak.org/getting-started/getting-started-docker).

Đường dẫn ví dụ của realm:

```text
https://sso.example.com/realms/learning/account/
```

Khi học viên An vào trang này để thêm phương thức xác thực, An đang thao tác trên tài khoản của mình. An không có quyền quản lý toàn bộ học viên chỉ vì đã đăng nhập thành công vào Account Console.

Ngoài Account Console, người dùng còn gặp các trang đăng nhập và những bước cần hoàn thành, chẳng hạn xác minh email hoặc cập nhật thông tin bắt buộc nếu realm yêu cầu. Đây là trải nghiệm do Keycloak điều phối trong quá trình xác thực. Nó khác với trang hồ sơ nghiệp vụ của ứng dụng đào tạo, nơi có thể chứa lịch học, chứng chỉ và sở thích học tập.

| Nhu cầu | Thành phần phù hợp trong ví dụ |
|---|---|
| Học viên thiết lập phương thức đăng nhập của mình | Account Console hoặc luồng tài khoản được tích hợp |
| Nhân viên hỗ trợ quản lý tài khoản của học viên | Chức năng quản trị với quyền phù hợp |
| Học viên xem tiến độ khóa học | Ứng dụng đào tạo |
| Quản trị viên thay đổi chính sách xác thực của realm | Admin Console hoặc Admin REST API |

Phân biệt các màn hình theo chủ thể và quyền giúp tránh việc tự xây một trang “hồ sơ” rồi đưa vào đó cả chức năng quản trị nhạy cảm mà không có ranh giới rõ ràng.

## 4. Nhóm giao thức: ứng dụng nói chuyện với Keycloak thế nào?

### OIDC và OAuth 2.0

Với OIDC, client có thể lấy metadata discovery của realm, chuyển người dùng tới authorization endpoint và trao đổi theo luồng đã cấu hình. Token endpoint phục vụ việc nhận token theo grant hợp lệ. Endpoint khóa công khai hỗ trợ các bên xác minh token phù hợp. [Keycloak — OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Một số đường dẫn thường thấy:

```text
/realms/learning/.well-known/openid-configuration
/realms/learning/protocol/openid-connect/auth
/realms/learning/protocol/openid-connect/token
/realms/learning/protocol/openid-connect/certs
/realms/learning/protocol/openid-connect/userinfo
```

Những đường dẫn trên là ví dụ nhận diện. Base URL, relative path và cách công bố hostname phụ thuộc cấu hình triển khai. Client nên dùng metadata và thư viện giao thức phù hợp thay vì ghép mọi URL theo phỏng đoán.

**Front channel** là phần trao đổi đi qua trình duyệt, chẳng hạn chuyển hướng đăng nhập. **Back channel** là trao đổi trực tiếp giữa các thành phần, chẳng hạn backend đổi authorization code lấy token. Phân biệt hai kênh giúp hiểu tại sao một URL mở được bằng trình duyệt chưa bảo đảm backend có thể truy cập endpoint tương ứng.

Ví dụ, trình duyệt học viên mở được `sso.example.com`, nhưng mạng backend lại không phân giải được hostname đó. Trang đăng nhập có thể hoạt động trong khi bước đổi code thất bại. Đây là vấn đề kết nối/cấu hình của kênh trao đổi, không thể kết luận mật khẩu người dùng sai.

### SAML

Client dùng SAML trao đổi thông điệp và metadata SAML theo cấu hình của hai bên. Cần phân biệt assertion SAML, ID token và access token OIDC/OAuth; chúng không phải các định dạng thay thế tùy ý cho nhau.

Một hệ thống có thể dùng OIDC cho cổng học viên và SAML cho một ứng dụng doanh nghiệp khác. Sự cùng tồn tại này không bắt buộc hai ứng dụng phải dùng cùng bộ thư viện. Điều chúng cần chia sẻ là cấu hình tin cậy và hiểu đúng giao thức đã chọn.

### Endpoint giao thức và endpoint quản trị

Token endpoint cấp token theo yêu cầu giao thức hợp lệ. Admin REST API quản lý tài nguyên quản trị. UserInfo trả thông tin người dùng trong ngữ cảnh giao thức được cho phép. Không nên sử dụng các endpoint này thay thế lẫn nhau chỉ vì tất cả đều trả dữ liệu qua HTTP.

## 5. Nhóm dữ liệu: lưu gì, ở đâu và nguồn nào là chuẩn?

Keycloak có dữ liệu cấu hình realm/client, dữ liệu danh tính và những trạng thái phục vụ đăng nhập. Một phần thông tin có thể đến từ kho bên ngoài như LDAP hoặc từ IdP được liên kết. Cần xác định nguồn chuẩn của từng loại dữ liệu trước khi lập quy trình đồng bộ.

| Loại dữ liệu | Ví dụ | Câu hỏi thiết kế |
|---|---|---|
| Cấu hình | Client, redirect URI, flow, mapper | Ai sửa và thay đổi được đưa qua các môi trường thế nào? |
| Danh tính | User, thuộc tính hồ sơ, liên kết IdP | Keycloak hay một hệ thống ngoài sở hữu giá trị gốc? |
| Thông tin xác thực | Thông tin cần thiết để kiểm tra phương thức đăng nhập | Thành phần nào quản lý vòng đời, ai được tiếp cận bản sao lưu? |
| Phiên | Trạng thái phiên người dùng/client | Cơ chế lưu và thời hạn trong phiên bản triển khai là gì? |
| Sự kiện | Đăng nhập, lỗi xác thực, thay đổi quản trị được ghi nhận | Có bật thu thập, nơi lưu và thời gian lưu là bao lâu? |
| Dữ liệu nghiệp vụ | Điểm thi, tiến độ học, hóa đơn | Vì sao dữ liệu này cần ở ứng dụng thay vì dịch vụ danh tính? |

### Database và cache không có cùng vai trò

Database giữ dữ liệu bền vững của Keycloak theo mô hình và cấu hình được triển khai. Lớp cache giúp giảm truy cập lặp lại và hỗ trợ hoạt động nhiều node. Keycloak có hướng dẫn riêng về cache phân tán và trạng thái phiên; không nên suy ra rằng mọi phiên chỉ nằm trong RAM hoặc mọi cache đều là nguồn dữ liệu chuẩn. [Keycloak — Configuring distributed caches](https://www.keycloak.org/server/caching).

Nếu nhiều node cùng phục vụ một realm, việc mỗi node chạy được không đủ chứng minh trạng thái và cấu hình được chia sẻ đúng. Đội vận hành còn cần kiểm tra database, cơ chế cụm, cache và các kết nối liên quan theo topology đã chọn.

### Export cấu hình không đồng nghĩa sao lưu đầy đủ

Realm export hữu ích cho một số nhu cầu cấu hình và chuyển dữ liệu, nhưng có giới hạn về tính nhất quán và loại dữ liệu được bao gồm. Tài liệu hiện hành nêu rằng export không bao gồm mọi trạng thái như phiên đã lưu và một số dữ liệu sự kiện. Vì vậy phải thiết kế backup/restore theo phạm vi khôi phục cần đạt, thay vì coi một file JSON là toàn bộ trạng thái hệ thống. [Keycloak — Importing and exporting realms](https://www.keycloak.org/server/importExport).

Trong ví dụ đào tạo, khôi phục Keycloak mà quên database ứng dụng không phục hồi tiến độ học. Ngược lại, khôi phục dữ liệu khóa học mà thiếu danh tính hoặc liên kết tài khoản có thể làm học viên không truy cập được hồ sơ của mình. Kế hoạch phục hồi cần kiểm tra cả hai phía và các liên kết giữa chúng.

## 6. Management interface phục vụ vận hành

Tên gọi **management interface** dễ bị nhầm với Admin Console. Trong cấu hình máy chủ Keycloak, management interface phục vụ các endpoint vận hành như health và metrics khi được bật. Nó có thể dùng HTTP server/port tách khỏi giao diện chính. Nó không phải Admin REST API để tạo user hay cấu hình client. [Keycloak — Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Health trả lời một số câu hỏi về trạng thái instance; metrics cung cấp số liệu vận hành. Một probe báo thành công không thay thế kiểm thử đầy đủ luồng đăng nhập của một client cụ thể. Ví dụ, Keycloak có thể đang chạy nhưng client `learning-portal` vẫn có redirect URI sai.

## 7. Đi qua một yêu cầu hoàn chỉnh

Một tình huống minh họa kết nối các nhóm thành phần:

1. Quản trị viên cấu hình client `learning-portal` trong đúng realm bằng chức năng quản trị.
2. Học viên mở cổng học viên; client bắt đầu đăng nhập qua endpoint giao thức.
3. Keycloak sử dụng cấu hình, dữ liệu danh tính và nguồn bên ngoài nếu cần để xử lý xác thực.
4. Client hoàn tất giao thức và nhận thông điệp/token thích hợp; API kiểm tra access token và quyền trước khi trả khóa học.
5. Học viên mở Account Console để tự quản lý phương thức đăng nhập được phép.
6. Hệ thống giám sát quan sát health/metrics, còn đội hỗ trợ đối chiếu sự kiện danh tính và sự kiện nghiệp vụ khi điều tra lỗi.

Khi khảo sát một deployment, hãy vẽ rõ bốn nhóm thành phần trên, gắn chủ thể sử dụng và nguồn dữ liệu của chúng. Cách nhìn này giúp xác định đúng nơi thay đổi cấu hình, đúng endpoint cần tích hợp và đúng thành phần cần điều tra khi một chức năng không hoạt động.
