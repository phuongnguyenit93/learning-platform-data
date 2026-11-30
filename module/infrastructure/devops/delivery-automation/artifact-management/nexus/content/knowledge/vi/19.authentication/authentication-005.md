# Cấu hình realms và thứ tự xử lý xác thực

> **Chương:** Xác thực  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, lưu giữ, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Security Realm là thành phần nhận diện và xác minh credential theo cơ chế xác thực.
2. Phân biệt realm xác thực với nguồn danh tính, user/group và repository privilege.
3. Hiểu vì sao thứ tự active realms quan trọng khi nhiều realm có thể xử lý request hoặc credential.
4. Chọn realm phù hợp cho local user, LDAP và các luồng token/API key của Docker, npm, NuGet.
5. Thay đổi active realm có kiểm soát, kiểm tra thứ tự và giữ đường đăng nhập quản trị.
6. Chẩn đoán 401/403, lỗi token, login không nhất quán và sự cố sau khi đổi realm.

## 1. Realm nằm ở đâu trong chuỗi xác thực?

Nexus Repository có nhiều cơ chế nhận credential. Một request có thể mang username/password qua HTTP Basic, bearer token, API key hoặc thông tin xác thực do hệ thống danh tính ngoài cung cấp. **Security Realm** là thành phần mở rộng mà Nexus sử dụng để nhận biết và xử lý các kiểu xác thực đó.

Cần tách bốn khái niệm:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Security Realm | Request dùng cơ chế xác thực nào và credential được xử lý ra sao? | Nexus local realm, LDAP realm, Docker Bearer Token Realm |
| Identity source | Danh tính được quản lý ở đâu? | Nexus local users, LDAP directory |
| User/group/role | Request được gắn với danh tính và nhóm nào? | `ci-publisher`, `platform-readers` |
| Authorization privilege | Danh tính được phép làm gì trên repository? | Read `maven-public`, publish `maven-releases` |

Một user được xác thực thành công chưa chắc có quyền đọc hoặc publish repository. Ngược lại, tạo role/privilege cũng không khiến credential sai trở nên hợp lệ.

~~~mermaid
flowchart TD
    A["Client gửi request + credential"] --> B["Nexus nhận request"]
    B --> C["Các active realms xử lý cơ chế xác thực phù hợp"]
    C --> D{"Xác thực thành công?"}
    D -->|Không| E["401 / challenge / từ chối"]
    D -->|Có| F["Xác định user và group"]
    F --> G["Authorization kiểm tra privilege"]
    G --> H{"Được phép?"}
    H -->|Có| I["Thực hiện thao tác repository"]
    H -->|Không| J["403 / từ chối"]
~~~

Mã HTTP thực tế còn phụ thuộc endpoint, anonymous access, client, reverse proxy và kiểu challenge. Sơ đồ mô tả logic chính, không phải cam kết mọi request đều trả một status code cố định.

## 2. Security Realm là gì?

Nexus có thể kích hoạt nhiều realm để hỗ trợ các giao thức và nguồn danh tính khác nhau.

| Realm/cơ chế | Vai trò | Trường hợp thường gặp |
| --- | --- | --- |
| Nexus Authenticating Realm | Xác thực tài khoản local do Nexus quản lý | Admin, developer hoặc service account local |
| LDAP Realm | Tích hợp xác thực danh tính qua LDAP | User thuộc directory doanh nghiệp |
| Docker Bearer Token Realm | Hỗ trợ bearer-token challenge/flow của Docker Registry client | docker login, pull/push image |
| npm Bearer Token Realm | Xử lý luồng token mà npm client dùng với registry | npm install, npm publish |
| NuGet API-Key Realm | Xử lý API key theo cách NuGet client gửi tới repository | Push package bằng NuGet CLI/dotnet |
| Realm tích hợp khác | Hỗ trợ cơ chế đặc thù theo phiên bản/edition | Các integration hoặc client riêng |

Tên hiển thị và khả năng có sẵn thay đổi theo Nexus Repository version/edition. Kiểm tra danh sách **Security → Realms** trên instance đang vận hành và tài liệu tương ứng. Không giả định mọi realm trong bảng đều có mặt hoặc được hỗ trợ giống nhau ở mọi bản.

### 2.1. Realm và identity source không phải một

Realm local có thể xử lý local accounts; LDAP Realm kết nối directory được cấu hình. Một LDAP user sau khi xác thực vẫn cần được ánh xạ vào role/group/privilege Nexus phù hợp.

Token realm cũng không nhất thiết là nơi tạo user. Nó có thể nhận token từ client, xác minh token và gắn request với danh tính tương ứng theo cơ chế Nexus.

### 2.2. Realm không phải repository

Realm là cơ chế xác thực ở lớp bảo mật. Repository là đích mà request muốn truy cập. Docker Bearer Token Realm không phải Docker repository; kích hoạt realm không tự tạo registry endpoint hay cấp quyền push image.

Tương tự, npm Bearer Token Realm không thay thế npm hosted/proxy/group. Client vẫn cần URL đúng và user/token có quyền trên repository mục tiêu.

## 3. Active realms và thứ tự xử lý

Trong trang **Security → Realms**, Nexus cho phép quản trị viên chọn các realm active từ những realm có sẵn. Khi nhiều cơ chế xác thực được bật, thứ tự danh sách active là một phần cấu hình bảo mật cần được quản lý có chủ đích.

Thứ tự quan trọng vì một request có thể được nhiều cơ chế hoặc realm hỗ trợ xem xét. Ví dụ, client gửi HTTP Authorization header; Nexus cần nhận diện đó là credential dạng Basic hay Bearer và áp dụng cơ chế phù hợp. Realm xử lý thành công có thể xác lập danh tính cho request; hành vi khi realm không nhận diện hoặc không xác thực được phụ thuộc loại realm và phiên bản.

**Không diễn giải thứ tự theo quy tắc đơn giản như “realm đầu tiên luôn thắng” hoặc “Nexus luôn thử mọi realm đến khi thành công”.** Hành vi cụ thể phụ thuộc loại realm, scheme credential, phiên bản và cách request được gửi. Khi thay đổi thứ tự, hãy dùng client thật và test matrix để chứng minh kết quả.

### 3.1. Nguyên tắc sắp xếp

- Bật đúng realm mà client thực tế cần; không bật tất cả chỉ để “chắc chắn”.
- Giữ realm xác thực tài khoản quản trị/local đang cần để vận hành.
- Bật realm token/API key cho hệ sinh thái cần nó, ví dụ Docker, npm hoặc NuGet.
- Giữ các realm tích hợp directory cần cho người dùng doanh nghiệp.
- Xem xét realm nào xử lý giao thức phổ biến và realm nào dành cho client/endpoint cụ thể.
- Thử request Basic, Bearer/API key, anonymous và user bị thu hồi trong môi trường lab trước khi áp dụng production.
- Ghi lại danh sách, thứ tự, lý do và cách rollback.

Một thứ tự phù hợp cho một Nexus instance không nhất thiết phù hợp instance khác. Đừng sao chép active realm list từ môi trường khác mà không kiểm tra protocol và user flow tại chỗ.

### 3.2. Ví dụ kiểm kê realm

Bảng dưới là mẫu kiểm kê, không phải thứ tự mặc định bắt buộc:

| Realm | Cần bật? | Client sử dụng | Kiểm thử cần có |
| --- | --- | --- | --- |
| Nexus Authenticating Realm | Theo mô hình local account | UI/API và client dùng local user | Local user login |
| LDAP Realm | Nếu tổ chức dùng LDAP | User thuộc directory | Login, group mapping, LDAP outage |
| Docker Bearer Token Realm | Nếu cung cấp Docker registry auth | Docker/OCI | /v2/, challenge, login, pull/push |
| npm Bearer Token Realm | Nếu cung cấp npm auth token | npm CLI | npm view, install và publish |
| NuGet API-Key Realm | Nếu NuGet push flow cần | NuGet CLI/dotnet | Restore và push qua hosted |
| Anonymous access | Không phải realm | Client không gửi credential | Read chỉ khi policy cho phép; write phải bị chặn |

Anonymous access là lựa chọn truy cập/danh tính, không nên gọi nhầm nó là một Security Realm.

## 4. Các nhóm realm và cách chúng tương tác

### 4.1. Local authentication và LDAP

Nếu doanh nghiệp dùng local Nexus user, realm hỗ trợ local authenticating phải được cấu hình. Nếu dùng LDAP, Nexus cần kết nối directory, bind/search/group mapping theo cấu hình.

Với request từ LDAP user:

1. Client gửi credential theo auth scheme được hỗ trợ.
2. Realm LDAP xác thực với directory.
3. Nexus xác định user/group theo mapping.
4. Authorization kiểm tra privilege trên repository.

Nếu LDAP outage hoặc group mapping sai, user có thể không truy cập được dù Nexus repository đang khỏe. Việc chuyển sang local account chỉ nên là quy trình break-glass có kiểm soát, không phải cách sửa lâu dài cho LDAP.

### 4.2. Docker Bearer Token Realm

Docker Registry client thường truy cập /v2/ và có thể nhận WWW-Authenticate challenge trỏ tới token service. Token flow phải nhất quán giữa Docker client, Nexus, reverse proxy và realm tương ứng.

Kiểm tra:

- Docker Bearer Token Realm đã được bật theo hướng dẫn phiên bản.
- Challenge trả về URL realm/service mà Docker client có thể truy cập.
- Reverse proxy giữ các header cần thiết như WWW-Authenticate và request authorization.
- User/service account có quyền pull hoặc push trên repository phù hợp.
- TLS certificate hợp lệ ở registry endpoint và token endpoint.

Realm hỗ trợ xác thực Docker request; nó không tạo connector port, virtual host, Docker hosted/proxy/group hoặc repository privilege.

### 4.3. npm Bearer Token Realm

npm CLI có thể lưu và gửi token gắn với registry URL trong .npmrc. Khi dùng token, Nexus phải có realm hỗ trợ flow tương ứng.

Credential phải gắn đúng host/path; read token dùng cho group, publish token dùng cho hosted. Khi npm ci thành công nhưng npm publish bị từ chối, cần so sánh endpoint và quyền trước khi thay thứ tự realm.

### 4.4. NuGet API-Key Realm

NuGet client có thể gửi API key trong thao tác push theo giao thức NuGet. Nexus cần realm/cơ chế phù hợp để nhận dạng request đó. API key không tự động tương đương mật khẩu admin; cách Nexus xác minh và ánh xạ credential phụ thuộc cấu hình và phiên bản.

Kiểm tra riêng:

- Client đang dùng NuGet v2 hay v3 endpoint.
- URL push trỏ tới hosted repository.
- API key/credential được truyền đúng cách.
- User có privilege publish trên hosted.
- Restore source/group và push endpoint được tách biệt.

## 5. Active realm order và lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Local user không đăng nhập được | Realm local không active hoặc request được xử lý theo cơ chế khác | Active list, auth log, thử local account lab |
| LDAP user đăng nhập thất bại | LDAP realm/connection/group mapping lỗi | Directory connectivity, bind/search và mapping |
| Docker trả 401 liên tục | Bearer realm thiếu, challenge/token URL sai hoặc proxy làm mất header | /v2/, WWW-Authenticate, realm và proxy log |
| npm token bị từ chối | npm Bearer Token Realm chưa bật hoặc token path/scope sai | Active realm, .npmrc, token host/path |
| NuGet push lỗi xác thực | API-Key Realm/endpoint/client flow không tương thích | NuGet client version, push URL, auth log |
| Login thành công nhưng pull/push bị 403 | Xác thực thành công nhưng thiếu privilege | Role, repository và action cần thiết |
| Một client chạy, client khác lỗi sau thay đổi | Realm order hoặc auth scheme xử lý khác nhau | So header/client version và test từng flow |
| Anonymous có thể đọc ngoài dự kiến | Anonymous access/repository privilege rộng | Anonymous user, repository privileges |
| Sau khi bỏ realm, UI/API quản trị lỗi | Realm bị loại vẫn cần cho user flow đó | Khôi phục cấu hình theo rollback |

### 5.1. Không lấy status code làm chẩn đoán duy nhất

- 401 Unauthorized thường liên quan credential thiếu/sai hoặc challenge, nhưng proxy/client có thể làm thay đổi biểu hiện.
- 403 Forbidden thường chỉ ra user đã được nhận diện nhưng thao tác không được phép; cần xác minh identity và privilege.
- 404 Not Found có thể là sai path/repository/package hoặc response được dùng để không tiết lộ tài nguyên.
- 5xx có thể đến từ Nexus, LDAP, token service, reverse proxy hoặc upstream.

Đọc Nexus request/auth logs cùng log reverse proxy và client. Không ghi token/password thô vào log điều tra.

## 6. Quy trình thay đổi active realms an toàn

Thay đổi realm có thể làm mất khả năng đăng nhập quản trị hoặc gián đoạn client đang hoạt động. Trước khi chỉnh production, chuẩn bị:

1. **Kiểm kê client:** Maven, npm, Docker, NuGet, UI/API và integration đang dùng.
2. **Kiểm kê identity source:** local users, LDAP users/groups, service accounts, token và anonymous behavior.
3. **Chụp cấu hình hiện tại:** danh sách realm active và thứ tự; ghi thời điểm/người thực hiện.
4. **Xác định request flow:** client gửi Basic, Bearer, API key hay credential khác; kiểm tra challenge.
5. **Dựng test identity:** local reader, LDAP reader, service account publisher và anonymous test nếu phù hợp.
6. **Thay đổi trong cửa sổ được duyệt:** bật realm cần thiết hoặc điều chỉnh order từng thay đổi một.
7. **Kiểm thử ngay:** UI/API admin, local/LDAP login, Docker /v2/, npm read/publish, NuGet restore/push.
8. **Theo dõi log:** 401/403 tăng, login failure, token challenge, repository request và latency.
9. **Rollback:** khôi phục danh sách/order trước đó nếu luồng thiết yếu thất bại.

Không xóa user hoặc reset credential khi bài toán thực chất là realm order. Không đổi nhiều realm và privilege cùng lúc vì sẽ khó xác định nguyên nhân regression.

## 7. Phân biệt realm với role và privilege

Sau xác thực, Nexus kiểm tra quyền. Nên thiết kế role theo công việc:

| Nhóm | Quyền minh họa | Không nên cấp |
| --- | --- | --- |
| Developer | Read group repository | Repository admin |
| CI consumer | Read dependency/image từ group | Write/delete |
| CI publisher | Add/publish vào hosted được giao | Admin, cleanup toàn kho |
| Repository operator | Quản lý repository theo nhiệm vụ | Dùng chung credential với build |
| Nexus administrator | Security, realm và cấu hình instance | Credential dùng trong job thường |

Ví dụ: bật Docker Bearer Token Realm giúp Docker request được xác thực theo flow; service account ci-image-publisher vẫn cần privilege push trên Docker hosted. Nếu account chỉ có read trên group thì push không thành công dù token hợp lệ.

Cùng nguyên tắc áp dụng cho npm và NuGet: token realm không thay role, và role không thay endpoint đúng.

## 8. Ví dụ kiểm thử theo client

### 8.1. Local user và LDAP

Kiểm thử từ UI/API hoặc công cụ được tổ chức hỗ trợ, ghi lại:

- User identity mà Nexus ghi nhận.
- Realm/identity source xử lý request theo log hiện có.
- User/group mapping và privilege đọc một repository lab.
- Kết quả khi user bị disable hoặc credential hết hiệu lực.

Không thử bằng tài khoản admin chính trong một bài test nhiều lần login sai; dùng tài khoản lab và tránh lockout.

### 8.2. Docker

~~~bash
curl -i https://docker.example.com/v2/
docker login docker.example.com
docker pull docker.example.com/team/base-image:1.0.0
~~~

/v2/ có thể trả 401 kèm challenge khi anonymous access không bật; đó có thể là bước bình thường của bearer flow. Tiếp tục kiểm tra token realm, login và pull bằng user có quyền đọc.

### 8.3. npm

~~~bash
npm whoami --registry=https://nexus.example.com/repository/npm-all/
npm view @example/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

npm whoami phụ thuộc hỗ trợ của endpoint/client; nếu không có, kiểm tra request đọc package và auth log. Publish thử package/version mới vào npm hosted bằng publisher account trong lab.

### 8.4. NuGet

~~~bash
dotnet nuget list source
dotnet restore Sample.sln --configfile NuGet.Config
~~~

Restore dùng source/group phù hợp; push thử package lab vào NuGet hosted bằng endpoint upload/API key được Nexus công bố. Không dùng group làm push target theo giả định.

## 9. Quan sát và audit

Theo dõi các chỉ số/sự kiện sau khi thay đổi realm:

- Số login failure/401 theo client và repository.
- Tỷ lệ 403 theo user/role, giúp nhận diện thiếu privilege.
- Số request token challenge và lỗi token exchange.
- LDAP bind/search/group mapping failures.
- Các thay đổi active realms và người thực hiện.
- Credential/token được tạo, rotate, revoke theo quy trình audit hỗ trợ.
- Pull/push success của CI và thời gian phục hồi sau thay đổi.

Không phải mọi Nexus edition/version đều cung cấp metric cùng tên. Có thể kết hợp request log, audit log, reverse proxy log và CI telemetry. Che hoặc loại Authorization header, API key, password và token khỏi log tập trung.

### 9.1. Mẫu bảng change record

| Trường | Nội dung |
| --- | --- |
| Mục đích | Client/flow nào cần realm |
| Nexus version | Phiên bản/edition |
| Trạng thái trước | Active realms + thứ tự |
| Thay đổi | Realm thêm/bỏ/di chuyển |
| Danh tính thử | Local, LDAP, read-only, publisher |
| Test | UI, API, Docker, npm, NuGet |
| Kết quả | Status và log reference đã che secret |
| Rollback | Cấu hình order cũ và người thực hiện |
| Theo dõi | 401/403, auth errors, CI failure |

## 10. Bài thực hành: sắp xếp realm cho nhiều hệ sinh thái

**Bối cảnh:** Một Nexus instance phục vụ local administrator, LDAP developer accounts, Docker registry, npm registry và NuGet hosted. CI cần pull dependency/image và publish package bằng service account.

### Nhiệm vụ A — kiểm kê

Lập danh sách realm có sẵn/đang active trên instance lab. Ghi từng client, auth scheme và identity source. Đánh dấu realm không còn client sử dụng để đánh giá, không tự động tắt.

### Nhiệm vụ B — xây dựng thứ tự có lý do

1. Bảo đảm đường quản trị local hoặc break-glass đã được xác minh.
2. Kích hoạt realm cần cho local/LDAP users.
3. Kích hoạt Docker/npm/NuGet token/API-key realms chỉ khi repository/client thực sự dùng.
4. Ghi thứ tự active theo UI thực tế.
5. Giải thích vì sao mỗi realm cần có mặt và request nào sẽ dùng nó.
6. Chọn một thứ tự thử nghiệm trong lab; không giả định thứ tự mẫu là mặc định cho mọi phiên bản.

### Nhiệm vụ C — test matrix

| Test | Client/identity | Thao tác | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| A | Local admin lab | Đăng nhập UI/API | Quản trị tiếp tục hoạt động |
| B | LDAP developer | Đọc repository lab | Auth và group mapping đúng |
| C | Docker read user | /v2/, login, pull | Bearer flow và read privilege đúng |
| D | Docker publisher | Push image lab vào hosted | Write privilege đúng |
| E | npm read user | npm view qua group | Token được nhận diện, read được |
| F | npm publisher | Publish package lab vào hosted | Token và write privilege đúng |
| G | NuGet consumer | Restore qua group | Source/auth phù hợp |
| H | NuGet publisher | Push package lab vào hosted | API key/auth và write privilege đúng |
| I | Anonymous | Request theo policy | Chỉ thao tác được phép mới thành công |
| J | User thiếu privilege | Thử write vào hosted | Bị từ chối ở lớp authorization |

### Nhiệm vụ D — diễn tập rollback

Trong lab, bỏ một realm mà test client phụ thuộc, quan sát biểu hiện, rồi khôi phục danh sách/order trước. Ghi lại sự khác nhau giữa lỗi auth và lỗi privilege. Không thực hiện thao tác này trên production đang phục vụ người dùng.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Active realms | Tên realm theo đúng thứ tự UI |
| Identity sources | Local/LDAP/SSO |
| Clients | Maven, npm, Docker, NuGet, UI/API |
| Auth schemes | Basic, Bearer, API key hoặc cơ chế khác |
| Roles | Read/publish/admin theo nhiệm vụ |
| Tests | Login, challenge, pull, push, restore |
| Audit | Thời điểm/người đổi realm và log đã làm sạch |
| Rollback | Cấu hình trước thay đổi và kết quả khôi phục |

### Câu hỏi tự đánh giá

1. Security Realm khác identity source như thế nào?
2. Vì sao bật Docker Bearer Token Realm không tự tạo Docker repository?
3. Realm order có thể ảnh hưởng request khi nhiều cơ chế xác thực được bật ra sao?
4. Vì sao không nên nói “realm đầu tiên luôn thắng” nếu chưa xác minh hành vi phiên bản?
5. Authentication khác authorization như thế nào?
6. Vì sao token hợp lệ vẫn có thể nhận 403 khi publish?
7. Khi nào cần Nexus Authenticating Realm và khi nào cần LDAP Realm?
8. Docker/npm/NuGet token realms xử lý client flow nào?
9. Trước khi thay đổi active realms production cần kiểm kê và giữ rollback gì?
10. Vì sao không nên bật mọi realm chỉ để phòng client mới?
11. Làm thế nào phân biệt lỗi 401, 403, sai endpoint và upstream failure?
12. Những thông tin nào phải được ghi vào change record sau khi đổi realm?

## 11. Ghi nhớ

- **Realm là cơ chế xác thực credential theo giao thức; role/privilege là lớp phân quyền.** Hai lớp liên quan nhưng không thay thế nhau.
- Nexus có thể dùng local authentication, LDAP và các token/API-key realm cho Docker, npm, NuGet hoặc client được hỗ trợ. Tên và khả năng thay đổi theo phiên bản/edition.
- Active realm list và thứ tự cần được quản lý có chủ đích. Hành vi phụ thuộc realm, auth scheme và phiên bản; không áp dụng quy tắc “realm đầu tiên thắng” cho mọi trường hợp.
- Bật đúng realm cho client thực sự sử dụng; duy trì đường đăng nhập quản trị/local hoặc break-glass đã kiểm chứng.
- Test riêng Basic/Bearer/API key, local/LDAP, anonymous, read-only và publisher. Sau authentication, kiểm tra privilege tại repository mục tiêu.
- Khi thay đổi, chụp cấu hình trước, đổi từng bước, kiểm tra client matrix, theo dõi auth logs và giữ rollback.
- Không ghi token/password vào log; quản lý service account, rotate/revoke credential và audit thay đổi realm theo quy trình.

## Tài liệu tham khảo

- [Sonatype — Security in Nexus Repository](https://help.sonatype.com/en/security.html)
- [Sonatype — Realms](https://help.sonatype.com/en/realms.html)
- [Sonatype — LDAP Configuration](https://help.sonatype.com/en/ldap.html)
- [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-registry.html)
- [Sonatype — npm Repositories](https://help.sonatype.com/en/npm-registry.html)
