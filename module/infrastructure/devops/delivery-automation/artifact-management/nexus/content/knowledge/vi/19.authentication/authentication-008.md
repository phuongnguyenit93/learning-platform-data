# Xác định phạm vi và rủi ro của truy cập ẩn danh

> **Chương:** Xác thực. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: mở tải công khai mà không mở toàn bộ kho

Một tổ chức dùng Nexus Repository để phân phối một số package và binary cho đối tác, máy build bên ngoài và người dùng không có tài khoản. Nhóm vận hành bật **Allow anonymous access** để người dùng tải được một file. Sau đó họ phát hiện anonymous principal có thể duyệt và tải nội dung từ nhiều repository khác, gồm cả artifact nội bộ.

Truy cập ẩn danh hữu ích khi cần phân phối công khai, nhưng lựa chọn bật ở cấp server có thể tạo bề mặt truy cập rộng hơn dự kiến. Anonymous user không phải tài khoản riêng cho từng người truy cập: mọi request không được xác thực được xử lý dưới cùng danh tính anonymous. Điều đó ảnh hưởng cả phân quyền lẫn khả năng quy trách nhiệm.

Sau bài này, người học có thể:

1. Giải thích anonymous access và phân biệt nó với user đã đăng nhập.
2. Phân biệt global anonymous access với privilege của anonymous role và cài đặt riêng của repository.
3. Thiết kế quyền anonymous chỉ đọc một repository hoặc phạm vi nội dung cần công khai.
4. Nhận diện rủi ro lộ metadata, tải hàng loạt, proxy abuse, ghi/xóa nhầm và khó truy vết.
5. Kiểm chứng hành vi bằng request không có credential, kiểm tra UI, API và client format-specific.
6. Chọn cách tắt, giới hạn hoặc công bố repository phù hợp với yêu cầu phân phối.

Tên repository/user/URL trong bài là ví dụ. Tên menu có thể khác giữa Nexus One UI và Classic UI; hãy đối chiếu với phiên bản self-hosted đang vận hành.

## 2. Anonymous access thực chất là gì?

Khi request truy cập Nexus UI hoặc tải component mà không gửi credential hợp lệ, Nexus có thể xử lý request dưới anonymous user nếu global anonymous access đang bật. Anonymous user là principal hệ thống để áp role/privilege; nó không phải danh tính cá nhân có mật khẩu để người dùng đăng nhập.

```mermaid
flowchart TD
    R["HTTP request"] --> A{"Có credential hợp lệ?"}
    A -- "Có" --> U["User / identity đã xác thực"]
    A -- "Không" --> G{"Global anonymous access bật?"}
    G -- "Không" --> D["Từ chối request cần xác thực"]
    G -- "Có" --> N["Anonymous principal"]
    U --> RBAC["Roles → privileges"]
    N --> RBAC
    RBAC --> C{"Privilege cho thao tác/path?"}
    C -- "Có" --> ALLOW["Cho phép thao tác"]
    C -- "Không" --> DENY["403 / access denied"]
```

**Bật anonymous access không tự động cấp quyền ghi nếu role chỉ có read/browse.** Quyền cuối cùng do RBAC, privilege và content selector áp dụng. Tuy nhiên nếu anonymous role chứa privilege rộng, request không xác thực có thể đọc nhiều repository hoặc thực hiện thao tác ngoài dự kiến.

Theo tài liệu Sonatype hiện hành, khi bật anonymous access, request từ người chưa xác thực được áp dụng permission của anonymous user. Mặc định anonymous user được gán role nx-anonymous, có quyền health check read, search read và repository read/browse cho mọi format. Role mặc định là read-only, nhưng vẫn có thể làm lộ toàn bộ artifact trong phạm vi repository. Xem [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html) và [Users](https://help.sonatype.com/en/users.html).

## 3. Ba lớp cần kiểm tra trước khi mở truy cập

Không nên chỉ nhìn một checkbox. Hãy kiểm tra ba lớp độc lập:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Global anonymous access** | Request không credential có được xử lý dưới anonymous principal không? | Settings → Security → Anonymous Access |
| **Anonymous role/privileges** | Principal anonymous được phép làm gì? | Read/browse cho repository cụ thể |
| **Repository/format-specific setting** | Format đó có thêm điều kiện riêng không? | Docker anonymous pull cần setting ở repository |

### 3.1. Global switch

Trong Nexus One UI thường vào **Settings → Security → Anonymous Access**. Trong Classic UI, menu có thể là **Settings → Security → Anonymous Access** hoặc **Settings → Anonymous Access**, tùy phiên bản. Cần quyền cấu hình tương ứng để xem/thay đổi setting.

Tại đây, quản trị viên có thể:

- Bật/tắt **Allow anonymous users to access the server**.
- Đặt username profile cho anonymous user nếu cần.
- Chọn security realm dùng để xác định/ủy quyền anonymous user.

Realm quyết định nơi user được định nghĩa. Không chọn realm đặc thù theo format repository làm realm cho anonymous user. Bật realm và cấp repository privilege là hai việc có vai trò khác nhau.

Khi global switch tắt, request không credential không nhận quyền anonymous. User đã xác thực vẫn được xử lý theo role/privilege riêng. Tắt anonymous là lựa chọn phù hợp khi mọi nội dung cần bảo vệ hoặc khi tổ chức yêu cầu xác định người tải.

### 3.2. Role và privilege

Nexus dùng RBAC: privilege được gán cho role; role được gán cho user hoặc group. Với anonymous, role được gán cho anonymous user quyết định thao tác mà mọi request không xác thực được phép làm.

Privilege repository thường có dạng:

```text
nx-repository-view-<format>-<repository>-<action>
```

Ví dụ với Maven2 repository tên public-maven:

```text
nx-repository-view-maven2-public-maven-read
nx-repository-view-maven2-public-maven-browse
```

Với Raw repository tên public-downloads:

```text
nx-repository-view-raw-public-downloads-read
nx-repository-view-raw-public-downloads-browse
```

Ý nghĩa chính:

- **read:** cho phép đọc/tải component hoặc asset trong repository tương ứng.
- **browse:** cho phép duyệt nội dung trong UI/đường dẫn mà privilege bao phủ.
- **search-read:** cho phép dùng chức năng search; chỉ thêm nếu thực sự cần.
- **add/edit/delete:** quyền ghi/sửa/xóa. Không cấp cho anonymous chỉ vì người dùng cần tải file.

Tên privilege phải khớp format và repository ID thật. Kiểm tra danh sách privilege trong UI/API; ví dụ trên không tự tạo repository hoặc cấp quyền.

### 3.3. Repository-specific setting

Một số format có cơ chế bổ sung. Docker là trường hợp điển hình: anonymous pull còn cần Docker Bearer Token Realm và tùy chọn **Allow anonymous Docker pulls for this repository**. Các điều kiện format-specific không thay thế global anonymous setting hoặc RBAC.

Vì vậy, xác minh cả ba lớp khi kiểm tra Docker hoặc format có connector riêng. Các client có thể xử lý anonymous khác nhau; không suy luận từ một lần thử Docker CLI rằng mọi client đều bị chặn. Xem [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

## 4. Vì sao role mặc định có thể quá rộng?

Role mặc định nx-anonymous được Sonatype mô tả với quyền read/browse cho repository của mọi format và quyền search-read. Điều này thuận tiện cho Nexus được thiết kế công khai, nhưng nguy hiểm nếu cùng instance chứa cả artifact nội bộ và public.

Ví dụ instance có:

| Repository | Nội dung | Mức công khai dự kiến |
| --- | --- | --- |
| public-maven | Thư viện OSS do công ty phát hành | Public read |
| public-downloads | Installer và tài liệu phát hành | Public read |
| internal-maven | Package dùng trong hệ thống nội bộ | Authenticated only |
| private-npm | Package độc quyền | Authenticated only |
| docker-release | Image triển khai nội bộ | Authenticated only |
| raw-staging | Artifact chưa phê duyệt | CI/release team only |

Nếu anonymous role có read/browse trên mọi repository, người ngoài có thể tải package nội bộ hoặc enumerate nội dung chỉ dành cho nhân viên. Quyền chỉ đọc vẫn có thể làm lộ source package, thư viện proprietary, tên dự án, version chưa phát hành, metadata build, cấu trúc nội bộ hoặc file cấu hình bị upload nhầm.

**Quy tắc thiết kế:** bắt đầu từ danh sách nội dung cần công khai, rồi cấp quyền đúng repository/path đó. Không dùng quyền read-all chỉ vì có một repository cần public.

Sonatype khuyến nghị tránh dùng anonymous role mặc định trong production; nếu bắt buộc anonymous, tạo custom role hạn chế repository được phép truy cập. Xem [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) và [Access Control](https://help.sonatype.com/en/access-control.html).

## 5. Cấp anonymous access cho đúng một repository

Giả sử chỉ public-maven cần công khai tải package. Các repository còn lại phải yêu cầu xác thực.

### 5.1. Tạo custom role

Quản trị viên tạo role, ví dụ anonymous-public-maven-reader, chứa tối thiểu:

```text
nx-repository-view-maven2-public-maven-read
nx-repository-view-maven2-public-maven-browse
```

Chỉ thêm nx-search-read nếu người tải cần tìm kiếm bằng Nexus UI/API. Nếu consumer biết chính xác package URL/version và không cần search UI, không cấp search theo thói quen.

Đối với Raw, dùng privilege tương ứng format raw và repository ID. Không copy nguyên privilege Maven2 sang Raw/NuGet/npm/Docker vì format và repository name là thành phần của privilege.

### 5.2. Gán role cho anonymous user

Quy trình tổng quát theo hướng dẫn Sonatype:

1. Tạo custom role với read/browse trên repository công khai.
2. Mở **Settings → Security → Users**.
3. Chọn anonymous user trong local realm.
4. Thay role mặc định rộng bằng custom role theo cấu hình/version UI hiện hành.
5. Xác nhận anonymous access được bật và realm của anonymous user phù hợp local authorizing realm/cấu hình instance.
6. Lưu thay đổi và kiểm tra lại role thực tế của anonymous user.

Không cố sửa system role mặc định nếu UI không cho phép; tạo role riêng rồi gán role đó cho anonymous principal. Tài liệu hỗ trợ Sonatype mô tả cách giới hạn anonymous vào một repository bằng custom role chứa privilege read/browse của repository đó và thay role trên anonymous user. Xem [How to grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository).

### 5.3. Không cấp quyền ghi cho anonymous

Anonymous role không nên có:

- add, edit, delete trên repository.
- Quyền quản lý repository, security realm, role/user hoặc task.
- Quyền upload/publish package.
- Quyền script/admin hoặc API quản trị.

Nếu đối tác cần upload, tạo danh tính riêng, role riêng, credential có thể thu hồi và giới hạn namespace. Không dùng anonymous write để đơn giản hóa onboarding.

## 6. Rủi ro vận hành và chuỗi cung ứng

### 6.1. Rò rỉ artifact và metadata

Read/browse có thể để lộ package proprietary, binary chưa công bố, tài liệu khách hàng, tên module/team/sản phẩm, version, metadata build, dependency, source revision hoặc file cấu hình chứa endpoint/certificate/dữ liệu nhạy cảm do người dùng upload nhầm.

Tách repository public và private theo mục đích giúp giảm sai cấu hình. Nếu cùng repository có public/private path, dùng content selector/privilege có phạm vi rõ và kiểm thử kỹ; không để privilege wildcard khác vô tình mở rộng quyền.

### 6.2. Tải hàng loạt và tiêu thụ tài nguyên

Người ngoài có thể tải tự động package, file lớn hoặc quét nhiều path. Hệ quả gồm băng thông tăng, disk/network I/O, request queue dài, tải Search/metadata và chi phí egress.

Nếu anonymous được phép dùng proxy repository, request công khai có thể kích hoạt Nexus lấy nội dung từ upstream và cache theo hành vi proxy. Điều này tiêu thụ upstream bandwidth/storage và tăng tải Nexus.

Biện pháp:

- Chỉ mở endpoint cần thiết; đặt reverse proxy/WAF/CDN/rate limit phù hợp trước Nexus khi kiến trúc hỗ trợ.
- Giới hạn kích thước/loại artifact được publish công khai và retention hợp lý.
- Theo dõi request rate, response bytes, status code, repository, remote IP và principal.
- Cảnh báo download spike, path enumeration, request lặp hoặc traffic bất thường.
- Không bật anonymous Search toàn instance nếu chỉ cần tải theo URL cố định.

### 6.3. Khó quy trách nhiệm

Nhiều người dùng khác nhau được ghi nhận dưới cùng principal anonymous. Log server có thể ghi anonymous user và thông tin request/network, nhưng không có danh tính cá nhân đã xác thực để quy hành động cho từng người.

Nếu cần xác định ai tải gì, thu hồi một người cụ thể, áp quota/role riêng cho đối tác hoặc chứng minh lịch sử theo user, hãy yêu cầu đăng nhập/token cá nhân hoặc identity federation. Anonymous access không đáp ứng audit theo từng người.

### 6.4. Anonymous write là rủi ro đặc biệt cao

Nếu cấp add/edit/delete cho anonymous, bất kỳ client nào truy cập endpoint đều có thể thay đổi nội dung trong phạm vi được cấp. Hậu quả có thể là thay binary/package, đưa artifact giả mạo vào nguồn phân phối, xóa release, ghi đè version hoặc dùng dung lượng repository để gây từ chối dịch vụ.

Không có use case phân phối công khai hợp lý nào cần anonymous write vào hosted repository. Upload phải dùng publisher identity có thể kiểm toán và thu hồi.

## 7. Docker có hai lớp anonymous riêng

Để cho phép anonymous pull qua Docker:

1. Bật **Docker Bearer Token Realm** trong Settings → Realms.
2. Bật global **Allow anonymous users to access the server**.
3. Mở Docker repository cần public.
4. Bật **Allow anonymous Docker pulls for this repository** trong Repository Connectors.
5. Đảm bảo anonymous principal có privilege read phù hợp, chẳng hạn nx-view/repository view theo cấu hình.
6. Kiểm tra group và member connector nếu người dùng pull qua group.

Với group repository, setting anonymous pull của group connector điều khiển pull qua group connector; nếu truy cập thẳng member repository connector, setting riêng của member áp dụng.

**Cảnh báo:** Sonatype lưu ý bỏ chọn anonymous Docker pulls ở repository ảnh hưởng Docker CLI cụ thể; các Docker-compatible client khác như Podman vẫn có thể tuân theo global anonymous access. Muốn chặn mọi client không xác thực, cần tắt global anonymous access. Xem [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

Không mở Docker repository bằng anonymous chỉ vì một job cần pull. CI có thể dùng service account/token read-only để tạo audit trail, giới hạn quyền và thu hồi credential.

## 8. Kiểm thử anonymous access

Không kiểm tra bằng browser đang đăng nhập hoặc terminal còn credential cache. Dùng phiên sạch, không cookie/token.

### 8.1. Test HTTP không credential

Ví dụ kiểm tra file Raw public:

```bash
curl --include --fail \
  "https://nexus.example.internal/repository/public-downloads/acme/agent/2.4.1/agent.tar.gz"
```

Thử file trong repository private:

```bash
curl --include \
  "https://nexus.example.internal/repository/internal-downloads/acme/agent/2.4.1/agent.tar.gz"
```

Kết quả kỳ vọng khi chỉ public một repository:

| Request không credential | Kết quả mong đợi |
| --- | --- |
| File tồn tại trong public-downloads | 200 và nội dung đúng |
| File tồn tại trong internal-downloads | 401/403 hoặc response không tiết lộ nội dung |
| Search/browse private repository | Bị từ chối nếu không được cấp |
| PUT vào public hosted | 401/403 |
| DELETE artifact | 401/403 |

Không chỉ kiểm tra status code. Với 401/403, bảo đảm response không chứa nội dung artifact hoặc metadata nhạy cảm ngoài dự kiến.

### 8.2. Test package client

Với Maven/NuGet/npm, chạy consumer không credential và chỉ trỏ public endpoint. Kiểm tra package public tải được, package private không tải được. Dùng cache sạch để tránh false positive do package đã có sẵn.

Với Docker:

```bash
docker logout nexus.example.internal
docker pull nexus.example.internal/docker-public/team/app:2.4.1
```

Lệnh phải chạy ở Docker config/user sạch hoặc credential store không còn entry của Nexus. Đừng giả định docker logout xóa được mọi credential nếu Docker CLI đang dùng helper có behavior riêng chưa kiểm tra.

### 8.3. Ma trận quyền

| Principal | Public repo | Private repo | Publish hosted | Search |
| --- | --- | --- | --- | --- |
| Anonymous | Read đúng phạm vi | Deny | Deny | Chỉ nếu đã cấp |
| Developer authenticated | Theo role | Theo role | Thường deny | Theo role |
| CI reader | Read endpoint cần cho build | Theo role | Deny | Không cần nếu không dùng |
| CI publisher | Read/publish theo repo được giao | Theo role | Add/edit đúng hosted | Chỉ khi cần |
| Administrator | Theo nhiệm vụ quản trị | Theo nhiệm vụ quản trị | Theo policy quản trị | Có |

Mỗi ô phải được thử bằng request thực tế; không suy ra chỉ từ tên role.

## 9. Giám sát và phản ứng khi lạm dụng

Theo dõi access/request log và metrics theo principal, repository/format, path, HTTP method, status, duration, bytes trả về, remote IP/proxy identity, request rate và proxy cache hit/miss.

| Tín hiệu | Ý nghĩa có thể | Hành động |
| --- | --- | --- |
| Download bytes tăng đột biến | Scraping, mirror mới hoặc release được dùng rộng | Xác minh nguồn traffic và giới hạn phù hợp |
| Nhiều 404 trên private paths | Path enumeration hoặc client cấu hình sai | Kiểm tra IP/user-agent/request pattern |
| Anonymous truy cập repository nội bộ | Role/privilege quá rộng | Tắt hoặc thu hẹp role; rà log |
| PUT/DELETE từ anonymous | Cấp sai privilege hoặc auth bypass | Chặn thao tác, kiểm tra RBAC và incident |
| Search request tăng mạnh | Public search bị quét | Bỏ search-read nếu không cần; cân nhắc rate limit |
| Proxy cache/upstream tăng mạnh | Anonymous request kích hoạt tải upstream | Giới hạn endpoint, kiểm tra cache và nguồn request |

Khi phát hiện mở nhầm repository:

1. Tắt global anonymous access nếu public không thiết yếu hoặc phạm vi mất kiểm soát.
2. Nếu vẫn cần public, thay role anonymous bằng custom role giới hạn.
3. Rà anonymous principal và privilege wildcard/content selector.
4. Xác minh không có anonymous add/edit/delete.
5. Rà access log, xác định repository/path và thời gian bị truy cập.
6. Đánh giá artifact nhạy cảm đã tải; rotate credential/secret nếu file cấu hình hoặc token bị lộ.
7. Kiểm tra consumer public còn tải đúng endpoint sau khi khôi phục policy.
8. Ghi incident, owner, root cause và bằng chứng kiểm thử.

## 10. Khi nào nên bật, giới hạn hoặc tắt?

| Nhu cầu | Hướng phù hợp |
| --- | --- |
| Tất cả repository đều private | Tắt global anonymous access |
| Chỉ một số binary/package công khai | Bật global nhưng gán custom anonymous role chỉ read/browse repository cần thiết |
| Public UI/search không cần thiết, chỉ tải qua URL | Không cấp search-read; chỉ cấp read/browse cần thiết |
| Đối tác cần tải và có audit theo từng đối tác | Tạo identity/token riêng thay vì anonymous |
| CI cần tải package | Dùng CI reader/service account read-only |
| CI cần publish | Dùng publisher identity với add/edit trên hosted cụ thể |
| Docker public pull | Đánh giá global, Bearer Token Realm và repository-level anonymous pull |
| Public static downloads quy mô lớn | Cân nhắc CDN/reverse proxy trước Nexus, giữ quyền publish ở Nexus |

Nếu nội dung cần phân phối rộng nhưng không cần Search/UI, thiết kế public download endpoint riêng có thể giảm bề mặt lộ metadata. Reverse proxy/CDN không tự sửa sai RBAC ở Nexus; backend vẫn cần policy đúng.

Nexus Repository Cloud có mô hình authenticated access bắt buộc và không cung cấp anonymous access như self-hosted. Không áp dụng hướng dẫn bật global anonymous của self-hosted cho tenant Cloud. Xem [Nexus Repository Cloud](https://help.sonatype.com/en/nexus-repository-cloud.html).

## 11. Bài thực hành: chỉ công khai một repository

**Bối cảnh lab:** Nexus self-hosted có Raw hosted public-downloads, Maven hosted internal-maven, Raw hosted private-downloads và một Docker repository private. Anonymous access hiện bật với cấu hình mặc định. Có một file test vô hại trong từng repository.

### Thực hiện

1. Ghi baseline: global anonymous setting, role của anonymous user, privilege và Docker repository-level setting.
2. Dùng HTTP session không credential thử GET file ở cả public và private repository; ghi status và bytes nhận được.
3. Tạo role anonymous-public-downloads-reader chỉ có Raw read/browse trên public-downloads; thêm search-read chỉ nếu lab cần Search.
4. Thay role rộng trên anonymous user bằng custom role; giữ nguyên role authenticated của user khác.
5. Test lại Raw: public file tải được; private Raw và private Maven bị từ chối.
6. Thử PUT/DELETE không credential vào public hosted và xác nhận bị từ chối.
7. Thử Browse/Search private; bảo đảm không lộ tên artifact/version ngoài phạm vi.
8. Test Docker: kiểm tra Bearer Token Realm, global setting và repository-level setting; dùng Docker client sạch.
9. Nếu tổ chức dùng Podman/client OCI khác, kiểm thử riêng vì behavior có thể khác Docker CLI.
10. Xem request log, nhận diện anonymous principal, repository/path/status/bytes và lưu bằng chứng.
11. Thực hiện rollback trong lab: tắt global anonymous hoặc khôi phục custom role; xác minh authenticated consumer vẫn hoạt động.
12. Ghi runbook: owner public repository, quyền anonymous, lý do công khai, cách tắt khẩn cấp và lịch review.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| AUTH-ANON-01 | Xác định global anonymous setting | Screenshot/config export |
| AUTH-ANON-02 | Inventory privilege của anonymous principal | Role/privilege list |
| AUTH-ANON-03 | Custom role chỉ đọc repository công khai | Role definition và privilege IDs |
| AUTH-ANON-04 | Public artifact tải được không credential | HTTP 200 và hash đúng |
| AUTH-ANON-05 | Private repository không truy cập được | HTTP 401/403, không có bytes nhạy cảm |
| AUTH-ANON-06 | Anonymous không PUT/DELETE được | Request denied |
| AUTH-ANON-07 | Search/browse chỉ trong phạm vi được cấp | UI/API test |
| AUTH-ANON-08 | Docker anonymous được kiểm tra theo ba lớp | Realm/global/repository-level test |
| AUTH-ANON-09 | Access logs đủ để điều tra abuse | Principal, path, method, status, bytes/time |
| AUTH-ANON-10 | Có cách tắt khẩn cấp và owner review | Runbook đã duyệt |

**Câu hỏi tự kiểm tra:** Anonymous user có phải tài khoản riêng cho từng người truy cập không? Vì sao role mặc định có thể làm lộ nhiều repository dù chỉ có read? Global anonymous switch và repository privilege khác nhau thế nào? Làm sao chỉ công khai một Raw/Maven repository? Vì sao search-read không phải lúc nào cũng cần? Docker anonymous pull cần thêm điều kiện nào? Vì sao tắt repository-level Docker pull có thể chưa chặn Podman? Khi nào nên dùng CI reader thay cho anonymous?

Người học đạt yêu cầu khi giới hạn anonymous access vào đúng repository công khai, chứng minh private repository và thao tác ghi bị từ chối, đồng thời có bằng chứng log và quy trình tắt khẩn cấp.

## 12. Tài liệu tham khảo chính thức

- [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): global switch, anonymous user profile/realm và privilege mặc định.
- [Sonatype — Users](https://help.sonatype.com/en/users.html): anonymous user và khuyến nghị giới hạn role.
- [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC, role, privileges và anonymous role.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): tránh default anonymous role trong production; tạo custom role theo repository.
- [Sonatype Support — Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository): custom role và privilege read/browse theo repository.
- [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html): Docker Bearer Token Realm và điều kiện anonymous pull ở global/repository level.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): giới hạn quyền theo path/namespace.
- [Sonatype — Nexus Repository Cloud](https://help.sonatype.com/en/nexus-repository-cloud.html): authenticated access bắt buộc trên Cloud.
