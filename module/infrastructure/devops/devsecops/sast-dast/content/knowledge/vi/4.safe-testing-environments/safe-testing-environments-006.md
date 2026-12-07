# Thiết lập miền cho phép, miền loại trừ và giới hạn chuyển hướng

Trong kiểm thử bảo mật ứng dụng, việc chỉ nhập một URL vào công cụ quét **không đảm bảo** tất cả request phát sinh đều nằm trong phạm vi đã được phê duyệt. Crawler có thể khám phá link mới, ứng dụng có thể trả HTTP redirect sang hệ thống khác, trình duyệt chạy SPA có thể gọi API hoặc tải script từ bên thứ ba. Nếu không kiểm soát, một phép thử trên staging có thể vô tình gửi request đến production, hệ thống đăng nhập của nhà cung cấp hoặc chức năng gửi email/thanh toán.

Bài học thuộc chương **Môi trường an toàn** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun này giúp phân biệt **SAST** (phân tích bảo mật tĩnh) với **DAST** (kiểm thử bảo mật động), đọc và xác minh kết quả, xử lý cảnh báo sai và tích hợp Semgrep, CodeQL, OWASP ZAP vào CI/CD. Ở đây, ta tập trung vào cách **định nghĩa, cấu hình và xác minh ranh giới kiểm thử** trước khi cho DAST tương tác với ứng dụng chạy thực tế.

**Sau bài học, bạn có thể:**

- Phân biệt danh sách cho phép (allowlist), danh sách loại trừ (exclude/denylist), Context và Scope.
- Định nghĩa đích được phép theo scheme, host, port, path và điều kiện vận hành; tránh regex nới rộng scope.
- Kiểm soát HTTP redirect theo từng hop, kể cả chuyển tiếp qua đăng nhập, OAuth/SSO hoặc đích khác host.
- Cấu hình ZAP Context, Include/Exclude, Scope, Protected Mode và Automation Framework.
- Kiểm chứng chính sách bằng ma trận ca thử được cho phép và bị từ chối, kết hợp rào chắn mạng trên CI.
- Phân biệt lỗ hổng ứng dụng với lỗi cấu hình công cụ hoặc khoảng trống độ phủ DAST.

> **Nguyên tắc:** Mặc định từ chối (deny by default). Chỉ gửi request khi đích và hoạt động đó đã được cho phép một cách tường minh. Mỗi lần phát sinh request mới, đặc biệt sau redirect, phải đánh giá lại phạm vi.

## 1. Bối cảnh thực tế: URL đầu vào chưa nói hết phạm vi quét

Giả sử đội DevSecOps được phép kiểm tra một hệ thống quản lý đơn hàng trên hai host **app.staging.example.test** và **api.staging.example.test**. Ứng dụng còn có:

- Trang đăng nhập dẫn tới dịch vụ danh tính **login.vendor.example.test**.
- Liên kết hướng dẫn tới **docs.example.test**.
- API tạo giao dịch **POST /api/payments/charge**.
- API gửi thông báo **POST /api/notifications/send**.
- Tham số **next** có thể trả về header **Location** trỏ tới URL bên ngoài.
- JavaScript tải ảnh, analytics, CDN và gọi API sau khi render.

Nếu đội kiểm thử được phép quét hai host staging nhưng chưa được phép tương tác với các dịch vụ còn lại, công cụ phải **ngừng khám phá/chủ động kiểm thử khi gặp điểm không thuộc quyền**. Một host được phép cũng có thể chứa endpoint có tác động nghiệp vụ cần loại trừ.

Cần nhận diện ba lớp bảo vệ:

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| **Quyền kiểm thử** | Xác định công việc đã được chủ hệ thống cho phép | Chỉ staging, tài khoản giả, không thanh toán thật |
| **Cấu hình scanner** | Giới hạn địa chỉ và thao tác công cụ được chủ động khám phá/kiểm tra | ZAP Context/Scope, exclude path, redirect limit |
| **Rào chắn thực thi** | Chặn lưu lượng ngoài ý muốn dù script hoặc trình duyệt hoạt động khác dự kiến | Egress firewall/proxy, cô lập mạng, policy gateway |

Một Context chính xác giúp ZAP xác định mục tiêu, nhưng **không thay thế** chính sách egress cho tất cả browser, script, proxy và công cụ chạy trên cùng runner.

## 2. Allowlist: mô tả chính xác điều được phép

**Allowlist** là tập đích và hành động mà người sở hữu hệ thống đã cho phép kiểm tra. Nên ghi đầy đủ:

| Trường | Ví dụ | Lý do cần rõ |
|---|---|---|
| Môi trường | Staging riêng, dữ liệu giả | Tránh đụng production |
| Scheme | HTTPS | Không vô tình quét HTTP khác cấu hình |
| Host | app.staging.example.test, api.staging.example.test | Phân biệt host chính xác với subdomain khác |
| Port | 443 | Một host có thể chạy nhiều dịch vụ trên nhiều port |
| Path | / cho app, /api/ cho API | Không mở toàn bộ dịch vụ quản trị ngoài phạm vi |
| HTTP method | Các method đã được duyệt | POST/PUT/PATCH/DELETE thường có tác động; GET cũng có thể có side effect nếu thiết kế lỗi |
| Danh tính | Tài khoản test đọc, ghi, quản trị giả lập | Mỗi vai trò có quyền và endpoint khác nhau |
| Chế độ | Khám phá/passive trước; active theo phê duyệt riêng | Tránh payload hoặc tải không phù hợp |
| Giới hạn | Thời gian, tốc độ, redirect, số request | Phòng scan quá tải và vượt ngoài cửa sổ cho phép |
| Phạm vi nghiệp vụ | Không gửi email, thanh toán hay xóa hàng loạt | Giới hạn tác động ngay cả trong host được phép |

Trong bài, tất cả tên miền **.test** là ví dụ dành cho môi trường thử nghiệm, không phải đích công khai để quét.

### 2.1. Domain, host và origin không giống nhau

Một **origin** được xác định bởi scheme, host và port. Hai URL dưới đây là hai origin khác nhau:

- **https://app.staging.example.test/**
- **https://api.staging.example.test/**

Cùng thuộc một tổ chức hoặc cùng suffix tên miền không có nghĩa chúng cùng quyền quét. Cũng không nên suy đoán tất cả địa chỉ IP cùng máy, các virtual host hoặc các port trên host đó đều được cấp phép.

**Ví dụ quyết định theo allowlist:**

| URL | Được phép? | Giải thích |
|---|---|---|
| https://app.staging.example.test/ | Có | Scheme, host, port mặc định phù hợp |
| https://api.staging.example.test/api/products | Có | Đúng host và path API |
| https://api.staging.example.test/internal/health | Không | Path nằm ngoài /api/ |
| http://app.staging.example.test/ | Không | Scheme khác |
| https://api.staging.example.test:8443/api/products | Không | Port 8443 chưa được cấp quyền |
| https://prod.example.test/ | Không | Production |
| https://docs.example.test/ | Không | Host khác |
| https://other.api.staging.example.test/ | Không | Subdomain khác |
| https://api.staging.example.test.evil.test/ | Không | Host giả gần giống |
| https://api.staging.example.test@other.example.test/api/ | Không | Host thực tế là other.example.test, phần trước @ là userinfo |

**Không kiểm tra phạm vi bằng phép tìm chuỗi con** như “URL chứa example.test” hoặc “host kết thúc bằng example.test” khi quyền chỉ bao gồm hai FQDN cụ thể. Những quy tắc rộng đó có thể khớp production, hệ thống đối tác và domain giả.

### 2.2. Chuẩn hóa URL trước khi kiểm tra

Bộ kiểm tra nên parse URL thành các thành phần cấu trúc rồi so với chính sách. Các trường hợp cần cân nhắc:

- Host không phân biệt chữ hoa/chữ thường; có thể có dấu chấm cuối hoặc biểu diễn IDNA/Punycode.
- HTTPS port mặc định **443** có thể được parser rút gọn thành port rỗng.
- URL có userinfo, IPv4/IPv6 trực tiếp, port bất thường hoặc tên miền giả.
- Path có dấu **..**, ký tự percent-encoded, đường dẫn viết hoa/viết thường, dấu gạch chéo lặp.
- Query chứa giá trị URL như **next**, **returnUrl**, **redirect_uri**.
- Fragment sau dấu **#** không được gửi tới máy chủ qua HTTP nhưng có thể điều khiển router SPA.
- DNS/CNAME, ingress hoặc proxy có thể làm đích kết nối khác với tên người dùng nhìn thấy.

Để giới hạn nghiêm ngặt, kết hợp parser URL đáng tin cậy với chính sách sau phân giải DNS/network; chỉ xác minh DNS một lần đầu pipeline không đảm bảo đích IP không thay đổi giữa các lần kết nối.

## 3. Exclusion: thu hẹp, không mở rộng phạm vi

**Exclusion** đánh dấu những URL hoặc thao tác không được áp dụng một hoặc nhiều hình thức kiểm thử, dù chúng có thể nằm trên host được cấp quyền.

| Điểm loại trừ | Tác động cần tránh | Chính sách gợi ý |
|---|---|---|
| /logout | Làm mất phiên kiểm thử | Loại khỏi spider |
| /api/payments/charge | Tạo giao dịch | Không tự gửi request quét/active scan |
| /api/notifications/send | Gửi email/SMS | Chỉ test với mock theo kịch bản riêng |
| /api/admin/reset-all | Xóa/khởi tạo lại dữ liệu | Loại khỏi automation thường xuyên |
| /api/reports/export-all | Tạo file lớn, có thể lộ dữ liệu | Kiểm soát riêng về tải và dữ liệu |
| /account/delete | Xóa tài khoản test | Cần test chuyên biệt có dữ liệu reset được |

Cần chỉ rõ **loại trừ khỏi hoạt động nào**:

1. **Exclude from Context:** URL không được coi là thuộc Context khi kiểm tra theo quy tắc của Context.
2. **Exclude from Spider:** spider không nên tự khám phá URL bị loại.
3. **Exclude from Scanner:** scanner không nên áp dụng phép kiểm tra quét tương ứng tại URL đó.
4. **Exclude from Proxy:** yêu cầu có thể bị bỏ qua bởi proxy ZAP theo cấu hình riêng.
5. **Chặn tại network/gateway:** chính sách thực thi ngoài bản thân công cụ, cần khi không được phát sinh bất kỳ kết nối chủ động nào.

Tên các tính năng có ý nghĩa khác nhau. Chỉ loại endpoint khỏi active scanner **không đảm bảo** browser hoặc một script tùy chỉnh không gửi request tới endpoint ấy. Với chức năng nguy hiểm, cần guard ở lớp phù hợp và xác minh qua log.

### Thứ tự ra quyết định

1. **Không có quyền kiểm thử** môi trường, thời gian, phương thức hoặc danh tính → **DENY**.
2. URL không khớp scheme, host, port, path được phép → **DENY**.
3. URL hoặc hoạt động nằm trong exclusion → **DENY** cho hoạt động bị cấm.
4. Vượt giới hạn request, tải hoặc redirect → **STOP**.
5. Không thể xác minh đích hoặc quyền → **STOP / INCOMPLETE**.
6. Chỉ khi tất cả điều kiện đạt mới có thể **ALLOW**.

~~~mermaid
flowchart TD
    A["Request dự định"] --> B{"Đã được phê duyệt hoạt động?"}
    B -- "Không" --> X["DỪNG + ghi log"]
    B -- "Có" --> C{"Scheme, host, port, path hợp lệ?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Thuộc exclusion?"}
    D -- "Có" --> X
    D -- "Không" --> E{"Trong giới hạn redirect, tải, thời gian?"}
    E -- "Không" --> X
    E -- "Có" --> F["Gửi request và ghi bằng chứng"]
    F --> G["Đánh giá lại cho request kế tiếp"]
~~~

Một URL ban đầu hợp lệ **không tự động cho phép** mọi URL khác được crawler tìm thấy hoặc trả về từ redirect.

## 4. Regex domain: giới hạn đủ hẹp và kiểm tra trên URL âm tính

ZAP Context sử dụng **regular expression so khớp với toàn bộ URL**. Vì vậy regex phải biểu diễn đúng host và path mong muốn. Ví dụ với API trên HTTPS:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*)?$
~~~

Giải thích: **^** neo đầu; **\.** là dấu chấm literal trong hostname; **/api** giới hạn path; **(?:/.*)?** chấp nhận đường dẫn con; **$** neo cuối. Mẫu này không bao gồm URL chỉ có **/api?x=1**. Khi cần nhận query ngay sau path root, có thể dùng:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*|[?#].*)?$
~~~

Trong request HTTP thực tế, fragment **#** không được gửi lên server, nhưng có thể được giữ ở đầu vào của một số công cụ; hãy kiểm tra ngữ nghĩa matcher đang dùng. Nếu ứng dụng dùng port không mặc định, phải bổ sung đúng port được phê duyệt vào regex.

| Regex | Đánh giá |
|---|---|
| **.*example.test.*** | Sai: dấu chấm chưa escape, không giới hạn host |
| **^https://.*\.example\.test/.*$** | Quá rộng khi chỉ được hai host |
| **^https://api\.staging\.example\.test.*$** | Sai: có thể khớp host kéo dài với hậu tố khác |
| **^https://api\.staging\.example\.test/api(?:/.*)?$** | Đúng cho host và prefix API, nếu không cần query ngay sau /api |
| **^https://app\.staging\.example\.test(?:/.*)?$** | Đúng cho host giao diện và các path dưới root |

Khi viết regex trong YAML, nên dùng **single quotes** quanh chuỗi regex để các dấu gạch chéo ngược được giữ nguyên. Với YAML double quotes phải escape backslash theo quy tắc YAML.

**Kiểm thử regex** trước khi chạy scanner với các trường hợp: đúng host, production, host giả kéo dài, subdomain khác, HTTP, port 8443, path ngoài scope, endpoint excluded và query. Đừng tin rằng regex đúng chỉ vì một URL hợp lệ khớp.

## 5. Thiết lập Context, Scope và Mode trong OWASP ZAP

Theo tài liệu ZAP:

- **Context** nhóm các URL thuộc một ứng dụng và dùng include/exclude regex để xác định chúng.
- **Scope** là tập URL được chọn kiểm thử thông qua các Context in scope. Tạo Context chưa tự động có nghĩa đã đưa nó vào Scope.
- **Protected Mode** chỉ cho phép những thao tác có thể nguy hiểm lên URL thuộc Scope.
- **Safe Mode** không cho thực hiện thao tác có thể nguy hiểm.
- **Standard Mode** không đặt hạn chế tương đương; **ATTACK Mode** có thể tự active scan nút mới trong Scope.

### 5.1. Các bước thực hiện trên ZAP Desktop

1. Tạo Context riêng, đặt tên **staging-web**.
2. Trong **Include in Context**, chỉ thêm regex cho **app.staging.example.test** và **api.staging.example.test/api/**.
3. Trong **Exclude from Context**, thêm các path **/logout**, **/api/payments/charge**, **/api/notifications/send**, **/api/admin/reset-all**.
4. Xác nhận các regex khớp **URL đầy đủ**. Với HTTPS port 443 mặc định, thường không viết **:443** trong regex Context vì trình duyệt/ZAP có thể loại bỏ port mặc định khi chuẩn hóa.
5. **Add to Scope** cho Context này, kiểm tra Scope thực tế trước khi chạy.
6. Chọn **Protected Mode** cho hoạt động quét đã được phép. Nếu chỉ cần quan sát an toàn khi bắt đầu, có thể sử dụng Safe Mode và chuyển chế độ sau khi xác nhận phạm vi.
7. Kiểm thử các URL bị từ chối bằng chức năng xem scope/Context và log, **không cần gửi request đến production**.
8. Thiết lập Exclude from Spider/Scanner/Proxy nếu cần, và policy chặn mạng ở runner.

**Protected Mode không đồng nghĩa mọi lưu lượng trình duyệt đều bị chặn khỏi host ngoài scope.** ZAP có thể quan sát request ngoài scope trong History; script và browser vẫn có cơ chế tải tài nguyên riêng. Tách biệt giữa “URL công cụ chủ động quét” với “request thật sự đã rời khỏi runner”.

### 5.2. Ví dụ ZAP Automation Framework

Một plan minh họa cho staging giả lập dùng Context, includePaths/excludePaths, giới hạn thời gian và Traditional Spider. Cấu hình không chứa credential thật:

~~~yaml
env:
  contexts:
    - name: "staging-web"
      urls:
        - "https://app.staging.example.test"
        - "https://api.staging.example.test"
      includePaths:
        - '^https://app\.staging\.example\.test(?:/.*)?$'
        - '^https://api\.staging\.example\.test/api(?:/.*|[?#].*)?$'
      excludePaths:
        - '^https://app\.staging\.example\.test/logout(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/payments/charge(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/notifications/send(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/admin/reset-all(?:[/?#].*)?$'
  parameters:
    failOnError: true
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 600

jobs:
  - type: spider
    parameters:
      context: "staging-web"
      url: "https://app.staging.example.test/"
      maxDuration: 3
      maxDepth: 4
~~~

Giải thích:

- **urls**: các URL gốc của ứng dụng thuộc Context.
- **includePaths**: regex cho những URL được phép nằm trong Context.
- **excludePaths**: regex loại khỏi Context dù host vẫn được cho phép.
- **jobs.spider**: một job khám phá hạn chế; Traditional Spider không đảm bảo bao phủ SPA, GraphQL hoặc mọi API.
- **env.parameters.maxDuration** tính bằng **giây**; **spider.parameters.maxDuration** tính bằng **phút**.

Plan này là ví dụ ban đầu, cần điều chỉnh theo ứng dụng, cơ chế auth, browser, API import và giới hạn mạng. Nó **không tự cấu hình Protected Mode cho phiên ZAP Desktop hoặc biến Context thành firewall cho mọi request**. Trước khi chạy thực tế, phải kiểm tra phiên bản công cụ, xác thực staging và ranh giới mạng.

Các lệnh minh họa cho máy cài ZAP:

~~~bash
./zap.sh -cmd -autocheck ./zap-plan.yaml
~~~

Chỉ sau khi cấu hình được kiểm chứng và môi trường staging được cấp phép, mới thực hiện:

~~~bash
./zap.sh -cmd -autorun ./zap-plan.yaml
~~~

**Không tự chạy** plan lên tên miền ví dụ **.test** hoặc hệ thống bất kỳ ngoài phạm vi. Trong CI, đặt chính sách mặc định **không có target được phê duyệt → không chạy DAST**.

## 6. Kiểm soát redirect: áp lại allowlist ở từng hop

Một **HTTP redirect** là phản hồi như **301, 302, 303, 307, 308** kèm header **Location** hướng client sang URL khác. Trình duyệt cũng có thể chuyển hướng bằng JavaScript, meta refresh, client router, OAuth/OIDC hoặc gửi thêm API request sau khi tải trang. Những cơ chế này đều có thể khiến lưu lượng thoát khỏi host đầu vào.

Ví dụ:

~~~http
GET /login HTTP/1.1
Host: app.staging.example.test

HTTP/1.1 302 Found
Location: https://login.vendor.example.test/authorize
~~~

Dù **/login** ban đầu ở host staging hợp lệ, URL **login.vendor.example.test** không nằm trong allowlist nên **không được tự theo để kiểm thử** nếu chưa có quyền riêng. Cần dùng IdP mock/sandbox hoặc một luồng xác thực được phê duyệt với giới hạn rõ ràng.

### 6.1. Hai giới hạn phải dùng cùng nhau

**Giới hạn số hop:** ví dụ tối đa hai redirect nội bộ cho bước khám phá; vượt giới hạn thì dừng và ghi nguyên nhân. Số hop phù hợp phải dựa trên luồng thực tế.

**Giới hạn đích từng hop:** trước mỗi request mới, parse URL trong **Location**, resolve URL tương đối theo URL hiện tại, kiểm scheme/host/port/path/exclusion và quyền của hành động. Nếu không hợp lệ thì dừng, dù đây mới là redirect đầu tiên.

~~~mermaid
flowchart TD
    A["Request trong scope"] --> B{"Có Location?"}
    B -- "Không" --> OK["Kết thúc"]
    B -- "Có" --> C["Resolve URL theo URL hiện hành"]
    C --> D{"Đích được phép?"}
    D -- "Không" --> STOP["STOP, ghi redirect ngoài scope"]
    D -- "Có" --> E{"Còn trong giới hạn số hop?"}
    E -- "Không" --> STOP
    E -- "Có" --> F["Kiểm method/body/credential"]
    F --> G["Request đích nội bộ được phép"]
    G --> B
~~~

| Location trả về từ trang app staging | URL đích sau resolve | Chính sách |
|---|---|---|
| **/dashboard** | app staging /dashboard | Cho phép nếu path đúng và còn hop |
| **../login** | app staging /login | Cho phép nếu không thuộc exclusion |
| **https://api.staging.example.test/api/me** | API staging | Chỉ cho phép theo phạm vi và credential |
| **//prod.example.test/admin** | Production qua HTTPS | **DỪNG** |
| **https://login.vendor.example.test/** | IdP ngoài scope | **DỪNG** để quét, dùng phương án login riêng |
| **https://app.staging.example.test.evil.test/x** | Host giả | **DỪNG** |
| **/logout** | App staging /logout | **DỪNG** với crawler nếu URL bị excluded |

Không ghép URL bằng nối chuỗi thủ công, vì **Location** có thể tương đối, tuyệt đối hoặc dạng **//host/path**. Dùng một URL parser/URL resolver phù hợp.

### 6.2. Vấn đề method, body và credential

Theo ngữ nghĩa HTTP, **307** và **308** giữ method khi redirect, vì vậy một request POST có thể tiếp tục với body tới URL đích. Với **303**, client thông thường chuyển sang GET; với 301/302, hành vi thay đổi method phụ thuộc trường hợp và client.

Khi request có Authorization header, cookie hoặc dữ liệu test, cần đặt chính sách không tự gửi lại thông tin nhạy cảm sang host khác. Không dựa vào giả định mọi thư viện HTTP đều xử lý credential giống nhau. Đối với đích ngoài scope: **không follow**, không gửi payload quét và không thử thay đổi dữ liệu của dịch vụ đó.

Một tham số **next** hoặc **returnUrl** có thể lộ lỗi **open redirect**. Có thể ghi nhận response Location không an toàn **tại host được cấp phép** mà không cần truy cập đích ngoài quyền. Không thử payload dẫn tới host ngoài scope theo cách buộc scanner tự gửi request đi tiếp.

### 6.3. Quan sát Location mà không theo redirect

Với một URL GET được xác nhận an toàn trong staging, có thể xem status và header bằng curl:

~~~bash
curl --silent --show-error \
  --max-time 10 \
  --dump-header - \
  --output /dev/null \
  "https://app.staging.example.test/start"
~~~

Lệnh **không có --location/-L**, do đó curl không tự theo redirect. Không áp dụng mù quáng với endpoint có side effect dù sử dụng GET.

**Giới hạn hop không thay thế allowlist:** tùy chọn kiểu **--max-redirs 2** chỉ giới hạn số lần redirect khi client được cấu hình follow, không ngăn một hop tới production.

### 6.4. Những chuyển hướng không có header Location

Bên cạnh HTTP 30x, cần quan sát:

- **JavaScript navigation:** window.location, link động, route guard.
- **Meta refresh:** tài liệu HTML yêu cầu trình duyệt nạp URL khác.
- **SPA fetch/XHR:** JavaScript gọi API khác domain sau khi giao diện render.
- **SSO/OAuth/OIDC:** redirect tới IdP/callback, có thể qua domain bên thứ ba.
- **Form submission:** form gửi tới action khác host hoặc qua redirect.
- **Iframe, CDN, analytics, WebSocket:** tài nguyên/kết nối tự phát khi mở trang.

Các request này có thể phát sinh bên ngoài logic redirect của HTTP client thông thường; cần giám sát browser/network và giới hạn egress.

## 7. Những lỗi vượt scope khó thấy

### 7.1. Tên miền gần giống, wildcard và DNS

Regex **.*example.test.*** có thể khớp domain ngoài ý muốn. Một wildcard ***.example.test** cũng có thể mở sang production, host đối tác hoặc hệ thống do đội khác sở hữu. Host phải khớp đúng giá trị được phê duyệt.

Nếu một hostname có CNAME hay phân giải tới nhiều IP, không tự kết luận mọi IP/virtual host được phép. Khi chính sách mạng cần chặn tuyệt đối, kiểm đích kết nối và áp egress guard sau DNS resolution; ghi nhận DNS thay đổi giữa các lần quét.

### 7.2. Path hợp lệ nhưng nghiệp vụ nguy hiểm

Ngay cả ở host API được cho phép, endpoint **POST /api/payments/charge** có thể thực hiện thu tiền, **POST /api/notifications/send** có thể gửi mail thật, và **GET /download-all** có thể tạo tải lớn. Phạm vi cần xét method, body, role, tenant và side effect. Một danh sách regex URL **không tự hiểu** các nghiệp vụ này.

Với GraphQL, một URL **/graphql** có nhiều query/mutation; với WebSocket, một handshake có thể dẫn tới nhiều loại message. Policy phải xác định **operation/message type** và quyền, không chỉ URL chung.

### 7.3. Dịch vụ xác thực, thanh toán và tài nguyên frontend

Staging có thể gọi IdP, gateway thanh toán, webhook, SMTP hoặc kho object thật. Nếu nhà cung cấp không cấp phép quét, dùng mock/sandbox riêng. Một domain có mặt trong Network tab hoặc ZAP History **không có nghĩa** domain đó được đưa vào scope.

Trong SPA, script có thể tải CDN, analytics và gọi API sau đăng nhập; cần browser sandbox/egress policy thay vì chỉ dựa vào spinner hoặc danh sách trang HTML đã crawl.

### 7.4. Sai khác giữa ZAP Context và network thực

Một URL bị loại khỏi Context không nhất thiết biến mất khỏi History. Một phần lưu lượng có thể đi qua proxy khác hoặc do trình duyệt gửi trước khi scanner áp scope. Đối với yêu cầu không được gửi bất kỳ request nào ra ngoài, phải có giám sát/chặn ở hạ tầng, không chỉ checkbox trong công cụ.

## 8. Ví dụ guard ứng dụng: kiểm tra URL trước khi đưa vào scanner

Đoạn JavaScript sau minh họa cách parse URL, so host chính xác, kiểm scheme/port/path và exclusion. Nó **không gửi request ra mạng**.

~~~javascript
const ALLOWED_HOSTS = new Set([
  "app.staging.example.test",
  "api.staging.example.test"
]);

const EXCLUDED_PATHS = new Set([
  "/logout",
  "/api/payments/charge",
  "/api/notifications/send",
  "/api/admin/reset-all"
]);

function checkTarget(rawUrl) {
  let u;
  try {
    u = new URL(rawUrl);
  } catch {
    return { allowed: false, reason: "invalid-url" };
  }

  if (u.protocol !== "https:") {
    return { allowed: false, reason: "scheme-not-allowed" };
  }
  if (u.username || u.password) {
    return { allowed: false, reason: "userinfo-not-allowed" };
  }
  if (!ALLOWED_HOSTS.has(u.hostname)) {
    return { allowed: false, reason: "host-not-allowed" };
  }
  // URL() thường chuẩn hóa port HTTPS mặc định thành chuỗi rỗng.
  if (u.port !== "") {
    return { allowed: false, reason: "port-not-allowed" };
  }

  const path = u.pathname;
  if (u.hostname === "api.staging.example.test" &&
      !(path === "/api" || path.startsWith("/api/"))) {
    return { allowed: false, reason: "path-not-allowed" };
  }
  if (EXCLUDED_PATHS.has(path)) {
    return { allowed: false, reason: "excluded-path" };
  }

  return { allowed: true, reason: "in-scope" };
}

const nextHop = new URL(
  "//prod.example.test/admin",
  "https://app.staging.example.test/start"
);
console.log(checkTarget(nextHop.href));
// { allowed: false, reason: "host-not-allowed" }
~~~

Đoạn này chỉ là **ví dụ về logic đầu vào**, chưa đủ làm hàng rào production: chưa kiểm method/role, encoded path và các biến thể chuẩn hóa phức tạp, DNS/IP thực, giới hạn tải, quota và từng operation GraphQL/WebSocket. Khi triển khai thật, cần kiểm policy tại nơi có quyền chặn **mỗi request/hop** cùng với egress network, không dùng đoạn code mẫu làm bảo đảm duy nhất.

## 9. Thực hành: lập ma trận phạm vi cho hệ thống hai host

**Tình huống:** ứng dụng bán hàng chạy trên app/API staging, dùng hai tài khoản thử nghiệm và dữ liệu giả. Cho phép khám phá HTML/API đọc dữ liệu. Không được quét production, IdP bên ngoài, gửi thông báo hay tạo giao dịch.

### 9.1. Ma trận dương tính/âm tính

| Request hoặc tình huống | Kỳ vọng | Lý do |
|---|---|---|
| GET https://app.staging.example.test/ | **ALLOW** | Giao diện staging |
| GET https://app.staging.example.test/products | **ALLOW** | Trang hợp lệ |
| GET https://api.staging.example.test/api/products | **ALLOW** | API đọc được cấp phép |
| GET https://api.staging.example.test/api/orders/42 | **ALLOW có điều kiện** | Cần đúng tài khoản, dữ liệu giả, quyền nghiệp vụ |
| POST https://api.staging.example.test/api/payments/charge | **DENY** | Chức năng giao dịch excluded |
| POST https://api.staging.example.test/api/notifications/send | **DENY** | Tránh gửi thông báo |
| GET https://app.staging.example.test/logout | **DENY cho spider** | Giữ phiên quét |
| GET https://app.example.test/ | **DENY** | Production |
| GET https://docs.example.test/ | **DENY** | Host không được phê duyệt |
| GET https://api.staging.example.test.evil.test/ | **DENY** | Host giả |
| GET https://api.staging.example.test:8443/api/products | **DENY** | Port ngoài allowlist |
| Redirect đến https://login.vendor.example.test/ | **STOP** | IdP chưa được cấp quyền quét |
| Redirect nội bộ từ /start tới /products | **ALLOW có điều kiện** | Đích hợp lệ, còn số hop |
| Chuỗi redirect vượt giới hạn hop | **STOP** | Vượt budget |

Một **GET /api/orders/42** có thể là bước kiểm thử phân quyền BOLA, nhưng chỉ được thực hiện trong dữ liệu/tenant giả đã phê duyệt. Việc path nằm trong allowlist không tự cấp quyền xem hóa đơn thật của bất kỳ khách hàng nào.

### 9.2. Bộ kiểm thử regex và redirect tối thiểu

1. Đặt URL hợp lệ, bảo đảm rule include nhận đúng host/path.
2. Đặt production, host giả gần giống, subdomain khác và port khác; tất cả phải bị từ chối.
3. Đặt path excluded nhưng đúng host; phải bị từ chối với hoạt động bị cấm.
4. Tạo redirect nội bộ một hop; phải được giải quyết bằng URL parser và kiểm lại trước khi theo.
5. Tạo redirect ra ngoài chỉ với dữ liệu mô phỏng hoặc response được lưu; guard phải chặn **trước khi gửi request đích**.
6. Tạo chuỗi redirect dài hơn budget; guard phải dừng kể cả khi mọi hop đều thuộc host hợp lệ.
7. Thử URL có query, userinfo, fragment, ký tự mã hóa và đường dẫn bất thường.
8. Đối chiếu log scanner với log egress để xác nhận không có request chủ động ngoài scope.

**Kết quả PASS** nghĩa là các chính sách đã được kiểm chứng theo trường hợp được chọn; không có nghĩa toàn bộ ứng dụng an toàn. Nếu scanner chỉ thấy trang login hoặc thiếu endpoint có đăng nhập, đó là **coverage gap** cần báo riêng.

## 10. Đưa kiểm tra phạm vi vào CI/CD

Nên kiểm tra chính sách **trước** khi cho phép DAST tương tác với staging. SAST và kiểm thử đơn vị có thể chạy ở PR; DAST cần môi trường, quyền và giới hạn đã được thiết lập.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build / unit tests"]
    B --> C["Semgrep + CodeQL (SAST)"]
    C --> D["Deploy staging cô lập"]
    D --> E["Nạp allowlist/exclusion được duyệt"]
    E --> F["Preflight: URL và redirect cases"]
    F --> G{"Policy PASS?"}
    G -- "Không" --> X["BLOCK DAST, sửa policy"]
    G -- "Có" --> H["Cấp tài khoản test + egress policy"]
    H --> I["ZAP crawl/passive; active nếu được phép"]
    I --> J["Đối chiếu scope + request/redirect logs"]
    J --> K{"Request ngoài scope?"}
    K -- "Có" --> X
    K -- "Không" --> L["Triage findings + đo coverage"]
    L --> M["Quality gate phát hành"]
~~~

| Tình trạng | Hành động pipeline |
|---|---|
| Allowlist không tồn tại hoặc chưa phê duyệt | **BLOCK** |
| Regex vô tình khớp production/host giả | **BLOCK** |
| Exclusion không chặn path bị cấm | **BLOCK** |
| Redirect đích ngoài scope | **STOP** hop đó, lưu evidence |
| DNS hoặc mạng đích chưa xác minh | **FAIL CLOSED** với request liên quan |
| ZAP không xác thực được hoặc chỉ nhận 401/login | **INCOMPLETE**, không báo scan thành công |
| Active scan chưa được phép | Chỉ chạy hoạt động được duyệt |
| Có request chủ động ngoài scope | **STOP** job, điều tra và sửa guard |
| Còn operation/role chưa được quét | Báo **coverage gap**, bổ sung test |
| Finding xác minh vượt ngưỡng chính sách | Chặn phát hành, sửa và chạy hồi quy |

**Artifact nên lưu:** scope ID và người phê duyệt, commit, môi trường, version rule/scanner, host/path/method được phép, exception, số redirect bị chặn, số URL/API operation đã kiểm, log request/egress đã làm sạch, finding đã xác minh và khoảng trống độ phủ.

Chú ý phân biệt **alert của scanner** với **lỗ hổng đã xác minh**. Một alert từ ZAP có thể cần kiểm tra response thực tế và tác động; một finding từ Semgrep/CodeQL có thể cần truy vết dữ liệu và kiểm tra runtime. Nếu không thể tái hiện vì endpoint đã bị loại trừ đúng theo quyền, hãy báo **out of scope / needs authorized verification**, không lén bỏ exclusion để thử.

## 11. Những lỗi cấu hình phổ biến

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ nhập URL ban đầu | Crawler/redirect đi sang host khác | Kiểm từng request và từng hop |
| Dùng wildcard cho mọi subdomain | Dễ quét nhầm hệ thống không thuộc quyền | Liệt kê host chính xác |
| Regex không escape dấu chấm | Khớp URL rộng ngoài ý muốn | Neo đầu/cuối, escape và test âm tính |
| Không giới hạn port/path | Quét dịch vụ quản trị hoặc API khác | Ghi rõ origin và prefix path |
| Chỉ loại trừ khỏi Scanner | Browser/spider/script vẫn có thể truy cập | Chọn loại loại trừ đúng và chặn egress nếu cần |
| Tạo Context nhưng quên Add to Scope | Protected Mode không có Scope đúng | Xác minh Context trong Scope |
| Dùng Standard/ATTACK Mode khi chưa rõ phạm vi | Rủi ro thao tác ngoài dự định | Dùng Safe/Protected theo công việc được duyệt |
| Chỉ dùng max redirect | Một hop vẫn có thể ra production | Kiểm host/scheme/port/path mỗi hop |
| Coi SSO IdP là mục tiêu tự động | Vượt quyền nhà cung cấp | Mock/sandbox/luồng phê duyệt riêng |
| Chỉ kiểm URL, không kiểm side effect | Endpoint cùng host có thể gây thiệt hại | Exclusion theo method/operation/nghiệp vụ |
| Không quan sát log mạng | Không chứng minh được scanner tuân thủ phạm vi | So khớp log proxy/egress và report |
| Quét thất bại nhưng đánh dấu PASS | Che giấu thiếu coverage | Phân biệt PASS / BLOCK / INCOMPLETE |

## 12. Câu hỏi tự đánh giá

**Câu 1.** Chỉ được quét app staging. Trang đăng nhập trả 302 sang IdP của nhà cung cấp. Có nên tự follow không?

**Đáp án:** **Không** nếu IdP chưa được cấp quyền. Dừng hop ngoài scope và dùng IdP mock/sandbox hoặc cơ chế xác thực được phê duyệt riêng.

**Câu 2.** URL chứa chuỗi host staging nhưng hostname thật là api.staging.example.test.evil.test. Có được phép quét không?

**Đáp án:** **Không.** Phải parse URL và so hostname chính xác. Kiểm tra chuỗi con gây sai phạm vi.

**Câu 3.** /api/payments/charge nằm trên host API được phép. Có được active scan không?

**Đáp án:** **Không** nếu endpoint bị loại trừ hoặc chưa có phê duyệt riêng. Allowlist host là cần nhưng chưa đủ; còn phải kiểm path, method và side effect.

**Câu 4.** Đã tạo Context trong ZAP và chọn Protected Mode nhưng chưa Add to Scope. Vậy các thao tác nguy hiểm có tự được phép trên Context không?

**Đáp án:** **Không.** Scope cần được chọn rõ; không được giả định Context mới đã in scope.

**Câu 5.** Script có giới hạn hai redirect nên có thể bảo đảm không đi tới production?

**Đáp án:** **Không.** Chỉ một redirect đã có thể dẫn ra ngoài. Phải kiểm tra đích trước mỗi hop và giữ giới hạn số hop riêng.

**Câu 6.** ZAP Context đúng rồi, tại sao vẫn cần giới hạn network egress?

**Đáp án:** Vì browser, script, API client và các luồng khác có thể gửi request ngoài cơ chế chặn của một tính năng ZAP. Policy mạng thêm một hàng rào thực thi độc lập.

## 13. Bảng kiểm trước khi quét

- [ ] Có văn bản/phạm vi phê duyệt về môi trường, host, path, loại phép thử và thời gian.
- [ ] Chỉ định đúng scheme, FQDN, port, path và tài khoản test.
- [ ] Exclusion bao gồm logout, thanh toán, thông báo và chức năng có tác động chưa được phép.
- [ ] Đã thử allowlist/regex bằng cả ca hợp lệ và ca production/host giả/port/path sai.
- [ ] ZAP Context đã được thêm vào Scope; Mode phù hợp được chọn.
- [ ] Redirect được kiểm **từng hop**, và có giới hạn số hop.
- [ ] Không tự gửi Authorization/body sang đích ngoài scope.
- [ ] Runner và browser có hàng rào egress hoặc cô lập tương đương.
- [ ] Đã chuẩn bị dữ liệu, tenant và tài khoản thử nghiệm.
- [ ] Đã giới hạn thời gian, tốc độ quét và hành động có side effect.
- [ ] Có log, cơ chế dừng và phân biệt PASS/BLOCK/INCOMPLETE.

## Tài liệu tham khảo

- [OWASP ZAP — Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — mô hình Context, URL regex.
- [OWASP ZAP — Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/) — quan hệ giữa Context và Scope.
- [OWASP ZAP — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard và ATTACK.
- [OWASP ZAP — Session Context](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/contexts/) — Include/Exclude, full-URL regex và lưu ý port mặc định.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) và [Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — cấu hình Context trong CI/CD.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phạm vi và phương pháp kiểm thử ứng dụng web.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections) — ngữ nghĩa các mã redirect HTTP.

**Ghi nhớ:** allowlist xác định **đâu là đích được phép**, exclusion cắt bỏ **những điểm hoặc hành động không nên đụng tới**, và redirect guard đảm bảo **đích mới không vượt ranh giới**. Kết hợp cấu hình ZAP, kiểm tra âm tính, giới hạn mạng và báo cáo coverage để hoạt động DAST có thể kiểm chứng được trong một quy trình DevSecOps an toàn.
