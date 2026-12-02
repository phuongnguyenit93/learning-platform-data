# Cấu hình kho nguồn, xác thực upstream và kết nối HTTP trong Nexus Repository

## 1. Bối cảnh: proxy repository là cầu nối giữa client và nguồn bên ngoài

Trong chuỗi build và phát hành, **Sonatype Nexus Repository** thường đứng giữa Maven, Gradle, npm, Docker và những registry ở bên ngoài tổ chức. Thay vì cho mọi runner CI truy cập Internet để tải từng dependency, nhóm nền tảng cấu hình **proxy repository** trỏ tới nguồn được phép rồi công bố một endpoint ổn định cho client nội bộ.

Ví dụ, một dịch vụ Java cần package từ Maven Central. Công ty dùng một Nexus proxy tên `maven-central-proxy` với upstream `https://repo.maven.apache.org/maven2/`, sau đó đưa proxy này vào group `maven-public`. Developer hoặc CI chỉ biết URL group:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Khi gói chưa có trong cache, Nexus phải kết nối tới nguồn ngoài. Nếu cấu hình **remote storage URL** sai, chứng chỉ không đáng tin, thông tin xác thực upstream hết hạn hoặc firewall chặn kết nối, tất cả client có thể thấy lỗi resolve dù URL Nexus nội bộ vẫn mở được.

Bài thuộc chương **Proxy và cache** của module vận hành Sonatype Nexus Repository. Chủ đề trực tiếp là **cấu hình kho nguồn, xác thực upstream và kết nối HTTP**; nội dung kết nối với hosted/proxy/group, Maven, npm, Docker Registry, quyền truy cập, CI/CD, chính sách cache, giám sát và xử lý sự cố.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Nexus public endpoint**, **remote storage URL**, **upstream credentials** và **HTTP outbound proxy**.
2. Lựa chọn upstream hợp lệ cho Maven, npm, Docker và tạo proxy repository đúng format.
3. Cấu hình xác thực Nexus → upstream mà không nhầm với xác thực client → Nexus.
4. Kiểm tra DNS, TCP, TLS, HTTP status, timeout và chính sách kết nối tới kho nguồn.
5. Giải thích đường đi của một **cache miss** so với **cache hit** và tác động của upstream lỗi.
6. Tổ chức một bài thử end-to-end từ client đến Nexus và upstream, có bằng chứng để khoanh vùng sự cố.

> Tất cả hostname, tài khoản và tên repository trong bài chỉ là **minh họa**. Các tùy chọn UI và HTTP client, đặc biệt với Docker proxy, xác thực và truststore, có thể khác theo phiên bản/gói Nexus Repository đang triển khai. Khi thao tác trên hệ thống thật, hãy xác nhận tài liệu vận hành và chính sách bảo mật của tổ chức.

## 2. Bốn địa chỉ và danh tính không được nhầm

Một sơ đồ điển hình:

~~~mermaid
flowchart LR
    C["Maven / Gradle / npm / Docker / CI"] -->|"HTTPS + client credentials"| E["Nexus public endpoint"]
    E --> G["Group repository (đọc)"]
    G --> H["Hosted nội bộ"]
    G --> P["Proxy repository"]
    P -->|"HTTP(S) + upstream credentials"| U["Upstream registry"]
    P <-->|"Đọc/ghi cache"| B["Blob store + metadata"]
    A["Nexus admin"] -->|"Cấu hình"| P
~~~

Sơ đồ thể hiện luồng logic. Việc lưu metadata, blob store và truyền trả response có thể đan xen theo format, cache policy và phiên bản; không phải mọi request đều gọi upstream.

| Khái niệm | Ví dụ | Người/công cụ sử dụng |
| --- | --- | --- |
| **Public Nexus URL** | `https://nexus.example.internal/` | Browser, REST API và client nội bộ tùy endpoint |
| **Repository URL** | `https://nexus.example.internal/repository/maven-public/` | Maven/Gradle consumer tải artifact |
| **Remote storage URL** | `https://repo.maven.apache.org/maven2/` | Chính **Nexus proxy** gọi tới upstream khi cần |
| **Outbound HTTP proxy** | `http://egress-proxy.internal:3128` | Máy/Nexus HTTP client sử dụng nếu mạng yêu cầu đi qua proxy trung gian |
| **Client identity** | `ci-dependency-reader` | CI xác thực **với Nexus** để đọc package |
| **Upstream identity** | `nexus-upstream-reader` | Nexus xác thực **với upstream private registry** |

Hai lớp có thể sử dụng HTTPS nhưng **không cùng endpoint hay cùng tài khoản**.

### 2.1. Inbound proxy khác outbound proxy

Từ “proxy” trong kiến trúc này có thể nói đến ít nhất ba đối tượng:

- **Nexus repository type = proxy**: cache package từ upstream theo từng định dạng.
- **Reverse proxy/ingress phía trước Nexus**: nhận HTTPS của client, thường qua cổng 443, chuyển vào ứng dụng Nexus.
- **Forward HTTP proxy phía ngoài**: giúp Nexus truy cập mạng ngoài qua cổng egress đã kiểm soát.

Nếu client báo không kết nối được `nexus.example.internal`, hãy kiểm tra **inbound path**. Nếu UI Nexus mở được nhưng proxy repository không tải được gói lần đầu, hãy kiểm tra **outbound path** từ Nexus tới upstream, kể cả forward proxy nếu có.

### 2.2. Vì sao proxy không giống hosted và group?

| Loại repository | Chức năng | Đường ghi/tải |
| --- | --- | --- |
| **Hosted** | Lưu package do nhóm nội bộ publish | CI upload vào hosted; consumer có thể đọc qua group |
| **Proxy** | Truy xuất/cache package từ remote upstream | Consumer đọc; Nexus tự truy xuất remote khi cần |
| **Group** | Gộp các member cùng format thành điểm đọc | Consumer resolve qua group; không phải nơi publish trực tiếp |

Đối với Maven và npm, client thường dùng `/repository/<name>/`. Docker client sử dụng **Docker Registry API V2** qua hostname/cổng registry được cấu hình, không dùng Maven-style path làm tên image khi `docker pull`. Ở cả ba trường hợp, việc chọn upstream và xác thực của proxy vẫn là công việc phía **Nexus**.

## 3. Chọn upstream trước khi mở cấu hình

Một kho nguồn không phải chỉ là URL có thể trả HTTP 200. Người quản trị cần xác định **định dạng, chủ sở hữu nguồn, phạm vi sử dụng, chính sách truy cập và khả năng tin cậy**.

### 3.1. Bảng nguồn minh họa

| Định dạng | Nexus proxy | Upstream tham khảo | Lưu ý |
| --- | --- | --- | --- |
| Maven 2 | `maven-central-proxy` | `https://repo.maven.apache.org/maven2/` | Đúng layout Maven, POM/JAR/metadata |
| npm | `npm-npmjs-proxy` | `https://registry.npmjs.org/` | npm registry metadata, tarball và URL trong phản hồi |
| Docker | `docker-dockerhub-proxy` | `https://registry-1.docker.io` | Đúng đặc tính Docker Hub, token challenge, giới hạn pull và cấu hình index theo bản Nexus |
| Maven private | `maven-partner-proxy` | `https://packages.partner.example/maven/` | Thường cần upstream auth, TLS/CA và owner rõ ràng |
| npm private | `npm-partner-proxy` | `https://npm.partner.example/registry/` | Auth/token, scope, quyền và metadata phụ thuộc provider |

**Đặc biệt với Docker Hub:** cấu hình chuẩn có thể cần trường Docker Index hoặc lựa chọn Docker Hub đặc thù trong UI Nexus, không chỉ đặt remote URL. Hãy dùng mẫu được phiên bản Nexus đang chạy hỗ trợ và thử bằng Docker client; không sao chép nguyên một URL từ ví dụ Maven vào Docker proxy.

### 3.2. Kiểm tra nguồn có thực sự phù hợp

Trước khi tạo proxy:

1. Xác định upstream **chính thức hoặc được tổ chức phê duyệt**; không lấy URL từ một trang tìm kiếm không rõ nguồn.
2. Đảm bảo đúng **format/protocol**. Maven repository URL cần phục vụ layout Maven; npm dùng npm Registry API; Docker dùng Registry V2.
3. Kiểm tra upstream có cho **proxy/mirroring/cache** theo điều khoản và chính sách nội bộ không.
4. Đánh giá nguồn công khai hay private, có yêu cầu credential/token hay hạn chế IP không.
5. Xác định ai chịu trách nhiệm xử lý thay đổi upstream, hết hạn credential và sự cố.
6. Chọn có cần **repository riêng** để tách quyền, trust boundary, chính sách cache hoặc vòng đời không.

Không gộp upstream không đáng tin vào group dùng chung cho package nội bộ chỉ vì việc resolve tạm thời trở nên dễ dàng hơn. Cần có quy tắc namespace, thứ tự member, quyền và kiểm tra tính toàn vẹn.

## 4. Tạo Maven proxy repository trỏ tới Maven Central

### 4.1. Cấu hình trong Administration

Giả sử Nexus đã có đường ra Internet và tài khoản có quyền quản trị repository. Quy trình thường gặp trong Nexus Repository 3:

1. Đăng nhập Nexus bằng tài khoản được ủy quyền.
2. Mở **Administration → Repositories**.
3. Chọn tạo repository mới định dạng **maven2 (proxy)**.
4. Đặt **Name** là `maven-central-proxy`.
5. Tại **Remote storage**, nhập `https://repo.maven.apache.org/maven2/`.
6. Chọn **Blob store**, version/layout policy và những tùy chọn cache phù hợp với loại nguồn theo giao diện thực tế.
7. Xác nhận mục **HTTP client** và **Authentication**; Maven Central public thông thường **không cần upstream credentials**.
8. Lưu, kiểm tra trạng thái **Online**, và ghi lại tên repository cùng URL public của Nexus.
9. Thêm proxy vào Maven group đọc như `maven-public` nếu cần; xác nhận member và thứ tự theo thiết kế.

Các tên field như `Remote storage`, `HTTP`, `Authentication`, `Connection`, `Content max age` có thể được nhóm khác nhau giữa các phiên bản. Không cần tự thêm credential cho upstream công khai khi nguồn không yêu cầu.

### 4.2. Phân biệt hai URL Maven

~~~text
Nexus proxy remote storage:
https://repo.maven.apache.org/maven2/

URL dành cho Maven/Gradle consumer:
https://nexus.example.internal/repository/maven-public/
~~~

Client không cần biết Maven Central remote URL trong cấu hình build nếu tổ chức đã chuẩn hóa Nexus group. Cấu hình Maven mirror minh họa:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` chỉ phù hợp nếu group bao phủ những repository cần thiết của dự án. Có thể phải điều chỉnh mirror pattern khi doanh nghiệp có nguồn package riêng khác. Maven client có thể cần credential **để đăng nhập Nexus** nếu group private; điều này **không phải** upstream credentials.

Gradle tương đương:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}
~~~

Dù client là Maven hay Gradle, proxy repository giúp Nexus giảm phụ thuộc vào upstream khi nội dung đã cache phù hợp. Việc cache metadata và nội dung phụ thuộc chính sách freshness của Nexus, không phải bảo đảm mọi request sau đều không gọi remote.

### 4.3. Kiểm thử bằng một artifact tồn tại

Dùng một Maven POM public đã biết, ví dụ:

~~~text
org.apache.commons:commons-lang3:3.14.0

Đường dẫn POM:
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Lệnh test từ client có quyền:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}s size=%{size_download}B\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

Lệnh này mô tả một request **GET tới asset cụ thể**, không kiểm tra bằng cách mở gốc repository và suy ra lỗi 404. Với Nexus private, phải dùng cơ chế credential an toàn; `curl` không credentials có thể gặp 401 dù proxy hoạt động đúng.

Sau lần đọc đầu, kiểm tra repo proxy trong **Browse** và đối chiếu log truy cập để hiểu đã có cache hay chưa. Nếu trước đó gói đã nằm trong cache, thử nghiệm không chứng minh được cache miss. Muốn kiểm chứng cache miss, dùng gói/version chưa cache trong môi trường lab được cấp phép thay vì xóa cache production.

## 5. Cấu hình upstream private: ai đăng nhập vào ai?

Với upstream riêng tư, Nexus có thể phải đăng nhập bằng username/password, access token hoặc một cơ chế được **cả Nexus HTTP client và upstream** hỗ trợ. Cần phân biệt rõ hai cuộc hội thoại:

~~~mermaid
sequenceDiagram
  participant C as CI consumer
  participant N as Nexus group/proxy
  participant U as Private upstream
  C->>N: GET package + credential đọc Nexus
  N->>N: Kiểm tra RBAC và cache
  alt Cache hit còn hợp lệ
    N-->>C: Trả package từ cache
  else Cần truy vấn upstream
    N->>U: GET package + upstream authentication
    U-->>N: Package / metadata hoặc auth error
    N->>N: Cập nhật cache theo cơ chế hỗ trợ
    N-->>C: Trả kết quả phù hợp
  end
~~~

Client credentials và upstream credentials nên khác nhau. Quyền của một upstream service account cũng nên **read-only trong phạm vi repository remote** được proxy, không phải tài khoản quản trị upstream.

### 5.1. Cấu hình upstream authentication trong UI

Ví dụ có một Maven remote repository:

~~~text
Remote URL:
https://packages.partner.example/maven/

Nexus proxy:
maven-partner-proxy
~~~

Một quy trình cấu hình hợp lý:

1. Tạo/kiểm tra **maven2 proxy** với remote URL chính xác, bao gồm path Maven nếu provider dùng context path.
2. Kiểm tra phía upstream cho phép **GET artifact và metadata** bằng service account hoặc token được cấp.
3. Trong phần **HTTP Client / Authentication** của proxy, chọn cơ chế được upstream và bản Nexus hỗ trợ (thường là username/password cho Basic auth; cơ chế khác cần kiểm chứng).
4. Nhập bí mật qua kênh quản trị an toàn; không để username/password/token trong **Remote storage URL**, tên repository hoặc tài liệu public.
5. Lưu cấu hình và thử fetch **một asset đã biết tồn tại nhưng chưa cache**.
6. Xác nhận authentication không bị lỗi, thông tin cache được phục vụ và consumer chỉ nhận quyền đọc phù hợp.
7. Ghi owner, thời hạn và cơ chế rotation của credential trong hệ thống quản lý bí mật, không ghi giá trị secret vào repository catalog.

Một số upstream dùng token **ở vị trí password của HTTP Basic**; điều này chỉ đúng khi provider tuyên bố hỗ trợ. Nếu upstream yêu cầu OAuth, Bearer, mTLS hoặc header đặc thù, không mặc định Nexus proxy có thể hỗ trợ tất cả hình thức đó theo cùng một field. Phải xác nhận chức năng ở phiên bản đã cài hoặc cân nhắc một giải pháp tích hợp được hỗ trợ.

### 5.2. Vì sao không nên đặt secret trong URL?

Không dùng cấu hình dạng:

~~~text
https://myuser:mysecret@packages.partner.example/maven/
~~~

URL này có thể xuất hiện trong log, screenshot, error message, configuration export hoặc history. Ngoài rủi ro lộ thông tin, URL có ký tự đặc biệt trong password dễ bị parse sai và không phù hợp quy trình rotation. Hãy dùng **cơ chế authentication riêng** của Nexus.

Nếu nghi ngờ secret từng lộ trong log hoặc source control, cần thực hiện quy trình thu hồi/rotation chứ không chỉ xóa dòng cấu hình.

### 5.3. Phân biệt 401, 403 và 407

| HTTP status | Thường liên quan đến | Cần kiểm tra |
| --- | --- | --- |
| **401 Unauthorized** từ Nexus | Client chưa xác thực đúng với Nexus | Credential client, realm, server ID hoặc token |
| **401 Unauthorized** từ upstream | Nexus chưa xác thực đúng với remote | Upstream credential, token hết hạn, auth method |
| **403 Forbidden** | Danh tính có thể hợp lệ nhưng không có quyền đọc | RBAC Nexus hoặc ACL upstream tùy nguồn trả lỗi |
| **407 Proxy Authentication Required** | Outbound forward proxy yêu cầu xác thực | HTTP forward proxy credentials và egress config |
| **429 Too Many Requests** | Upstream áp dụng rate limit/quota | Rate-limit headers, upstream plan, caching và tải CI |

Cùng một mã 401 hoặc 403 trả về cho client **không tự chứng minh** mã đó do Nexus hay upstream sinh ra. Phải đối chiếu **request path, Nexus log, upstream log nếu có, trạng thái cache và timestamp**. Proxy repository có thể chuyển đổi hoặc bao gói lỗi khi trả cho client.

### 5.4. Rotation credential không được làm gián đoạn CI

Một quy trình rotation cơ bản:

1. Xác định những proxy repository dùng upstream credential cũ.
2. Tạo và kiểm thử credential mới với **ít quyền nhất**, nếu upstream cho phép song song trong giai đoạn chuyển.
3. Cập nhật cơ chế lưu bí mật/cấu hình Nexus theo quy trình bảo mật.
4. Dùng một asset chưa cache để kiểm tra xác thực thực sự đi tới remote; cache hit không xác nhận credential mới đúng.
5. Kiểm tra HTTP status, tốc độ, lỗi và lịch build CI trong cửa sổ thay đổi.
6. Thu hồi credential cũ sau khi đã xác nhận không còn phụ thuộc.
7. Ghi kết quả và người sở hữu thời hạn rotation tiếp theo.

Đừng dùng `curl -u user:password` với password thật trong tài liệu hoặc lệnh có thể lưu process list/history; nếu cần xác minh, sử dụng phương án secret file/credential store hoặc lệnh tương tác phù hợp chính sách môi trường.

## 6. Kết nối HTTP: DNS, TCP, TLS và HTTP client

Một remote URL đúng **về mặt cú pháp** vẫn có thể không truy cập được từ nơi Nexus đang chạy.

### 6.1. Đường đi kết nối

~~~mermaid
flowchart LR
  N["Nexus HTTP client"] --> D["DNS resolver"]
  D --> F["Firewall / NAT / egress policy"]
  F --> Q{"Có forward proxy?"}
  Q -->|"Không"| T["TLS tới upstream"]
  Q -->|"Có"| FP["Corporate forward proxy"]
  FP --> T
  T --> H["HTTP request / redirects / response"]
  H --> U["Upstream registry"]
~~~

Sơ đồ là mô hình logic. DNS lookup, NAT, HTTP CONNECT tunnel và TLS có thể diễn ra theo trình tự khác tùy deployment. Phải kiểm tra từ **cùng vùng mạng, container hoặc node** nơi Nexus chạy, không chỉ từ laptop developer.

### 6.2. DNS và TCP

Khi truy cập lần đầu, Nexus cần phân giải hostname và có đường TCP tới cổng upstream (thường HTTPS 443). Trong Kubernetes hoặc container, khả năng phân giải DNS và outbound network policy có thể khác với máy host.

Các câu hỏi cần trả lời:

- DNS của Nexus có trả IP hợp lệ, không trỏ tới endpoint nội bộ sai?
- Firewall/NAT cho phép kết nối tới upstream hoặc egress proxy không?
- Upstream có yêu cầu allowlist địa chỉ IP nguồn của Nexus không?
- Có DNS split-horizon làm hostname private resolve khác ở máy Nexus không?
- Nếu upstream chuyển DNS/IP, cấu hình egress có thích ứng hay đang phụ thuộc IP cố định?

Không dùng việc `ping` thất bại để kết luận HTTPS bị chặn: nhiều upstream chặn ICMP nhưng vẫn phục vụ TCP 443.

### 6.3. TLS và truststore

Với HTTPS, Nexus phải tin tưởng chuỗi chứng chỉ phía upstream. Các lỗi thường gặp:

| Lỗi | Giả thuyết |
| --- | --- |
| `PKIX path building failed` hoặc trust anchor missing | Chứng chỉ CA chưa được truststore Nexus/JVM tin cậy |
| Hostname verification failed | Chứng chỉ không bao phủ hostname truy cập |
| Certificate expired/not yet valid | Chứng chỉ hoặc đồng hồ hệ thống có vấn đề |
| Handshake failure | Không tương thích giao thức/cipher, mTLS hoặc middlebox TLS |
| Remote server redirects tới hostname khác | Cần kiểm tra chứng chỉ và chính sách chuyển hướng ở đích mới |

Nexus có thể có **truststore được quản lý trong ứng dụng** và cấu hình sử dụng truststore phù hợp cho proxy HTTP client tùy phiên bản. Ở môi trường Java, truststore/JVM và CA chain cũng có thể liên quan. Cần xác nhận vị trí cấu hình được bản Nexus hỗ trợ; không chỉ cài CA vào OS rồi mặc định JVM/Nexus sẽ tin.

**Không bỏ kiểm tra TLS** hoặc chuyển remote URL sang HTTP không mã hóa chỉ để vượt qua lỗi chứng chỉ. Nếu upstream dùng CA nội bộ, nhập CA đáng tin vào truststore theo quy trình kiểm soát thay đổi, sau đó thử lại.

### 6.4. Redirect, Host và reverse proxy

Upstream có thể trả redirect khi tải metadata hoặc tarball. Khi đó cần xem:

- Redirect chuyển đến hostname nào; hostname mới có trong allowlist/egress?
- Client HTTP có hỗ trợ kiểu redirect này theo format không?
- Chứng chỉ, proxy credentials và policy có cho phép truy cập đích không?
- Có chuyển hướng từ HTTPS xuống HTTP ngoài ý muốn không?
- Có URL tarball/metadata tuyệt đối trỏ tới host khác không, đặc biệt với npm?

Không cố sửa bằng cách viết lại tất cả header `Host` hoặc thêm credential vào mọi redirect. Việc tự động gửi credential tới host khác có thể rò rỉ bí mật; phải theo cơ chế an toàn được Nexus và upstream hỗ trợ.

## 7. Outbound corporate HTTP proxy: lớp trung gian khác Nexus proxy repository

Một số doanh nghiệp chặn Internet trực tiếp. Nexus phải đi qua **forward proxy**:

~~~text
Nexus -> egress-proxy.internal:3128 -> repo.maven.apache.org:443
~~~

Trong trường hợp này có hai cấu hình độc lập:

1. **Nexus remote storage URL** chỉ đến repository đích, ví dụ `https://repo.maven.apache.org/maven2/`.
2. **HTTP outbound proxy settings** chỉ đến máy forward proxy, ví dụ `egress-proxy.internal:3128`, kèm authentication nếu mạng yêu cầu.

Thông thường phần quản trị **System / HTTP** của Nexus có các thiết lập HTTP/HTTPS proxy hoặc cấu hình kết nối tương đương tùy phiên bản. Trong một số bố trí, vẫn có tùy chọn HTTP client ở từng proxy repository. Hãy phân biệt **cấu hình egress toàn hệ thống** với **upstream authentication của từng repository**; không nhập username của forward proxy vào ô credential của Maven Central upstream.

### 7.1. Bảng trách nhiệm

| Cấu hình | Chứa thông tin gì? | Ai quản lý? |
| --- | --- | --- |
| Remote storage URL | HTTPS endpoint Maven/npm/Docker upstream | Repository owner và Nexus operator |
| Upstream authentication | Service credential đọc registry riêng | Owner upstream và Nexus operator |
| Corporate forward proxy | Host/port/credential egress | Network/security team và Nexus operator |
| Nexus public reverse proxy | Hostname, TLS, đường vào client | Ingress/platform operator |
| Nexus RBAC | Quyền developer/CI trên hosted/proxy/group | IAM/Nexus operator theo phê duyệt |
| Group members | Tập repository dùng để resolve | Repository owner và Nexus operator |

### 7.2. Test từ cùng mạng không có nghĩa bỏ qua cơ chế Nexus

Nếu được phép, có thể dùng một host chẩn đoán **cùng vùng egress** để kiểm tra DNS và HTTPS. Nhưng kết quả từ `curl` trên host không bảo đảm Nexus process đang dùng **đúng JVM truststore, proxy settings hoặc danh tính upstream**. Bằng chứng cuối cùng vẫn là Nexus proxy thực hiện một request cache miss thành công.

Với forward proxy dùng xác thực, `407` là dấu hiệu cần kiểm tra egress proxy, không nên thay credential của upstream khi chưa phân biệt.

## 8. Ví dụ npm proxy: registry metadata và tarball

Một repository npm proxy tham chiếu đến npm upstream được duyệt:

~~~text
Nexus repository:  npm-npmjs-proxy
Format/type:       npm / proxy
Remote URL:        https://registry.npmjs.org/
Public read group: https://nexus.example.internal/repository/npm-group/
~~~

Trong `.npmrc` của client:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Kiểm tra một package đã biết bằng npm:

~~~bash
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.internal/repository/npm-group/
~~~

Ví dụ chỉ minh họa lookup một version công khai; cần kiểm tra package/version còn được upstream hỗ trợ và quyền đọc thực tế. Nếu upstream là **npm private registry** của đối tác, Nexus proxy có thể cần cơ chế authentication tương thích với provider. npm metadata và tarball URL có thể liên quan đến nhiều request; chỉ xác nhận URL gốc trả HTTP 200 là chưa đủ.

### 8.1. Npm scope không đồng nghĩa Nexus repository name

Package `@company/ui-kit` có **npm scope** thuộc danh tính package. Một scope có thể dùng hosted nội bộ; scope khác dùng proxy upstream. Nexus repository name như `npm-group` chỉ là tên nguồn bên trong Nexus, không thay thế cú pháp scope.

Nếu client npm có nhiều registry theo scope, hãy kiểm tra `.npmrc` và chính sách công ty để tránh một package nội bộ bị lấy từ nguồn ngoài ngoài ý muốn. Token npm client để đọc Nexus **khác** token upstream mà Nexus dùng khi proxy một registry private.

### 8.2. Một số tình huống dễ nhầm

- **`npm ping` thành công nhưng `npm install` lỗi:** ping không bảo đảm tarball có thể tải; kiểm tra metadata, tarball, quyền và redirect.
- **Metadata có nhưng tarball 404:** xem cache, upstream object URL, format path và policy của provider.
- **Install lần đầu chậm nhưng lần sau nhanh:** có thể là Nexus proxy cache hoặc npm client cache; cần kiểm tra cả hai.
- **Private scope trả 401:** xác định request lỗi xảy ra ở client→Nexus hay Nexus→private registry trước khi đổi token.

## 9. Docker proxy: Registry V2 và những điều khác Maven/npm

Docker client thường dùng image reference:

~~~text
docker-read.example.internal/library/nginx:1.27
~~~

và giao tiếp với Docker Registry HTTP API V2 ở:

~~~text
https://docker-read.example.internal/v2/
~~~

Không dùng URL Maven-style `https://nexus.example.internal/repository/docker-dockerhub-proxy/` làm tên registry trong `docker pull`. Nexus phải có **Docker repository connector/endpoint** được công bố qua host/cổng phù hợp hoặc reverse proxy được bản triển khai hỗ trợ.

### 9.1. Hai luồng xác thực Docker độc lập

1. **Docker client → Nexus Docker repository:** client có thể cần `docker login` và Nexus phải có cơ chế xác thực Docker thích hợp, ví dụ Docker Bearer Token Realm khi cấu hình yêu cầu.
2. **Nexus Docker proxy → upstream registry:** Nexus phải nói chuyện với upstream theo cơ chế Registry V2 và xử lý upstream credentials/registry token challenges theo format và bản Nexus.

Một phản hồi **401 kèm `WWW-Authenticate` từ `GET /v2/`** có thể là **challenge bình thường**, không tự chứng minh registry hỏng. Kết quả `docker login` và `docker pull` với image được biết tồn tại mới kiểm tra đầy đủ luồng xác thực, quyền và tải layer.

### 9.2. Docker Hub có giới hạn và thiết lập đặc thù

Docker Hub có thể áp dụng giới hạn tải theo tài khoản/IP và yêu cầu lựa chọn index/remote storage riêng khi định cấu hình proxy trên Nexus. Các tên tùy chọn và endpoint có thể thay đổi theo phiên bản. Do đó:

- Chọn đúng mẫu cấu hình Docker Hub được Nexus hỗ trợ.
- Xác nhận remote URL và **Docker Index**/quy tắc đối với Docker Hub nếu UI yêu cầu.
- Dùng upstream credential phù hợp chính sách và giới hạn dịch vụ.
- Theo dõi phản hồi 429, rate-limit headers và quota thay vì xem đó là lỗi blob store.
- Kiểm tra một image cụ thể qua Docker group/proxy với manifest và layer thực sự.

Không giả định pull một image đã cache thành công là bằng chứng upstream credential còn hiệu lực. Cần kiểm tra một image/tag chưa cache trong môi trường thử nghiệm khi kiểm chứng rotation.

### 9.3. Thử Docker endpoint

Trong môi trường đã thiết lập DNS/TLS và Docker group:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/library/nginx:1.27
~~~

Đây là image/tag minh họa; trước khi dùng trong lab hãy xác nhận tag có thật, truy cập upstream hợp lệ và danh sách image namespace đúng với cấu hình Docker proxy. Nếu Docker connector phục vụ registry qua `hostname:port` thay vì HTTPS 443, cần dùng đúng endpoint đó trong lệnh và bảo vệ TLS theo kiến trúc thực tế.

Khi lỗi, đối chiếu ba điểm: **client registry endpoint**, **Nexus Docker proxy configuration**, **remote registry response**. Một UI Nexus hoạt động bình thường không chứng minh Docker connector hay outbound Docker Hub khỏe.

## 10. HTTP cache: cache hit, cache miss và trạng thái lỗi

Upstream chỉ được gọi khi cần theo quy tắc proxy/cache, không phải trong mọi request. Một cái nhìn thực tế:

~~~mermaid
flowchart TD
    A["Client yêu cầu asset"] --> B["Nexus kiểm tra quyền, repository và metadata"]
    B --> C{"Nội dung cache dùng được?"}
    C -->|"Có"| D["Đọc cache, trả client"]
    C -->|"Không/cần kiểm tra"| E["Kết nối upstream"]
    E --> F{"Upstream trả nội dung hợp lệ?"}
    F -->|"Có"| G["Cập nhật cache theo policy"]
    G --> H["Trả client"]
    F -->|"Không"| I["Áp dụng xử lý lỗi và negative cache nếu phù hợp"]
    I --> J["Trả lỗi hoặc kết quả theo cơ chế hỗ trợ"]
~~~

Không nên coi sơ đồ như thuật toán bắt buộc của mọi request: metadata revalidation, partial content, Docker layer streaming và cách cập nhật cache phụ thuộc format, version, TTL và trạng thái upstream.

### 10.1. Content max age, metadata max age và negative cache

Một số cấu hình thường gặp ở proxy repository:

| Khái niệm | Mục đích | Rủi ro khi đặt không phù hợp |
| --- | --- | --- |
| **Content max age** | Kiểm soát khoảng thời gian Nexus coi cache nội dung là đủ mới trước khi cần kiểm tra theo cơ chế hỗ trợ | Quá ngắn tăng truy cập upstream; quá dài có thể khiến nội dung thay đổi chậm được nhận biết |
| **Metadata max age** | Điều chỉnh thời gian cache/revalidation metadata theo định dạng | Metadata quá cũ khiến snapshot/version mới chưa được nhận biết |
| **Negative cache / Not-found TTL** | Ghi nhớ kết quả “không tìm thấy” trong một khoảng thời gian để tránh truy vấn lặp | Artifact vừa được publish upstream có thể vẫn 404 cho tới khi cache hết hạn hoặc được xử lý đúng cách |
| **Auto blocking / remote health** | Giảm truy vấn lặp tới upstream liên tục thất bại theo cơ chế Nexus | Khi nguồn đã phục hồi có thể cần quan sát trạng thái, retry hoặc can thiệp được hỗ trợ |

Tên chính xác, giá trị mặc định và cách hành xử có thể khác theo Nexus version và format. **Không đặt các giá trị TTL chỉ dựa trên tốc độ**; phải xét nhu cầu cập nhật, vòng đời artifact, tính ổn định của upstream và tải CI.

Ví dụ: CI vừa publish package lên registry private upstream. Nexus trước đó đã truy vấn và nhận `404`, tạo **negative cache**. Một request ngay sau khi publish có thể vẫn trả `404` cho tới khi thời hạn not-found cache được xử lý. Trường hợp này khác lỗi upstream credential hoặc thiếu quyền.

### 10.2. Cache hit không xác nhận kết nối remote đang khỏe

Nếu một POM/JAR đã cache, client có thể tải được trong khi upstream đang lỗi DNS hoặc token hết hạn. Điều này có lợi cho khả năng phục vụ dependency đã có, nhưng có thể che sự cố tới khi cần tải version mới.

Do đó hệ thống giám sát nên xem **khả năng phục vụ artifact đã cache** và **khả năng lấy artifact mới từ upstream** là hai kịch bản riêng.

### 10.3. Không xóa cache production để thử lỗi

Dọn cache hoặc xóa negative cache có thể là thao tác xử lý sự cố hợp lệ **theo chức năng Nexus hỗ trợ và quy trình được duyệt**, nhưng không phải bước đầu tiên mỗi khi build báo 404. Việc xóa cache lớn:

- Làm tăng lượng tải ra upstream.
- Có thể đụng quota/rate limit.
- Kéo dài build do cache miss hàng loạt.
- Làm mất dấu vết để điều tra nguyên nhân ban đầu.

Ưu tiên kiểm tra một artifact chưa cache trong **lab** hoặc sử dụng chức năng bảo trì nhắm đúng repository/tình huống theo quy trình được cho phép.

## 11. Hiệu năng HTTP: timeout, retry và độ trễ kết nối

Tốc độ một proxy repository chịu ảnh hưởng của cả upstream và backend Nexus:

~~~text
Client → TLS/reverse proxy → Nexus metadata/cache
                                |
                                +→ TCP/TLS upstream nếu cache miss
                                +→ Blob store read/write
                                +→ Retry/timeout/queue nếu lỗi
~~~

Khi một request chậm, cần phân biệt:

- **DNS/connect timeout:** chưa thiết lập được đường tới upstream hoặc forward proxy.
- **TLS handshake timeout/error:** vấn đề chứng chỉ, giao thức hoặc middlebox.
- **Upstream response timeout:** kết nối đã có nhưng server không phản hồi đủ nhanh.
- **Read/stream timeout:** dữ liệu truyền bị gián đoạn, throughput thấp, backend bị giới hạn.
- **Nexus local bottleneck:** metadata/blob store hoặc CPU/GC chậm, ngay cả khi upstream khỏe.

### 11.1. Tại sao không đặt timeout/retry “càng lớn càng tốt”?

Một timeout quá ngắn có thể làm Nexus coi upstream chậm thành lỗi. Nhưng timeout quá dài giữ request và tài nguyên kết nối, khiến hàng đợi kéo dài khi upstream thật sự không phục vụ được.

Retry có thể hữu ích cho lỗi tạm thời nhưng cũng **khuếch đại lưu lượng** trong một outage hoặc khi upstream đã trả `429`. Cần hiểu endpoint, HTTP method, giới hạn backend và cơ chế retry của Nexus trước khi điều chỉnh.

Một nguyên tắc hợp lý: đo baseline, xác định lỗi xảy ra ở kết nối hay trong quá trình đọc, thay đổi có kiểm soát, rồi quan sát p95/p99, 5xx/429, số connection và tải I/O trong giai đoạn representative.

### 11.2. Nhiều CI runner và giới hạn upstream

Giả sử 80 runner cùng bắt đầu build, mỗi runner cần hàng trăm Maven POM/JAR. Với proxy cache còn lạnh, Nexus có thể phải liên hệ upstream nhiều lần; tốc độ toàn hệ thống có thể phụ thuộc:

- Cache hit ratio và trạng thái metadata.
- Số request nhỏ và mức kết nối đồng thời.
- Rate limit/concurrency quota của upstream.
- Đường mạng egress và corporate forward proxy.
- Độ trễ blob store khi ghi cache, rồi đọc lại.
- Số job CI và cách lưu cache dependency tại runner.

Không mặc định tăng bandwidth là giải pháp nếu upstream trả 429 hoặc proxy HTTP connection pool đang bị giới hạn. Cần phân tích từng lớp rồi tối ưu có số liệu.

## 12. Kiểm chứng upstream theo lớp: một quy trình thực tế

### Bước 1 — Ghi nhận request lỗi và loại cache

Lưu tối thiểu: thời gian, format, Nexus repository, client URL, package name/version, HTTP status, có/không có cache, tên CI job và tầng nào ghi nhận lỗi. Không cần ghi password, token hoặc giá trị `Authorization`.

Ví dụ:

~~~text
Client: Maven CI runner
Read URL: https://nexus.example.internal/repository/maven-public/
Asset: org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
Nexus member: maven-central-proxy
Remote storage: https://repo.maven.apache.org/maven2/
Observed: cache-miss request failed
~~~

### Bước 2 — Kiểm tra Nexus public endpoint từ client

Dùng một asset cụ thể, không chỉ thử trang chủ UI. Với HTTPS:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

Các mốc `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` là thời điểm **tích lũy** kể từ đầu request, không phải những khoảng thời gian độc lập để cộng. TTFB cao có thể do kết nối, proxy, Nexus, cache hoặc upstream; **không tự quy hết cho một backend**.

### Bước 3 — Kiểm tra cấu hình repository

Trong Administration, xác định:

- Proxy repository thực sự **Online** hay bị đánh dấu gặp sự cố.
- Remote storage URL chính xác cho đúng format.
- Credential upstream hiện được phép đọc repository hay không.
- HTTP client proxy settings, timeout, retry và truststore.
- Negative cache/metadata cache có thể khiến nội dung mới chưa xuất hiện hay không.
- Group đang chứa đúng proxy member, không trỏ nhầm hosted hoặc một remote khác.

Nếu Nexus đang phục vụ cache hit, phải chọn kịch bản cache miss kiểm soát để thử outbound.

### Bước 4 — Quan sát kết nối outbound

Trong môi trường cho phép, dùng công cụ mạng từ **cùng vùng chạy Nexus** để kiểm tra DNS, đường kết nối và TLS. Ví dụ các lệnh đọc thường có trên Linux:

~~~bash
# Kiểm tra DNS.
getent hosts repo.maven.apache.org

# Kiểm tra HTTPS ở mức request.
curl -I --connect-timeout 5 https://repo.maven.apache.org/maven2/
~~~

`curl -I` gửi HEAD tới URL gốc; upstream có thể trả redirect, 403 hoặc 404 cho endpoint gốc, nên kết quả này **chỉ giúp quan sát kết nối**, không chứng minh Maven asset có thể tải. Với phép thử nội dung, dùng **GET tới một asset cụ thể** phù hợp format và xác thực.

Nếu Nexus chạy trong Kubernetes, phải kiểm tra môi trường/pod/network namespace thích hợp theo quyền được cấp, không chỉ chạy lệnh trên laptop hoặc một node ngẫu nhiên. Nếu outbound đi qua corporate proxy, công cụ thử phải dùng đúng proxy đó; nếu không, kết quả không đại diện.

### Bước 5 — Đối chiếu log và kết quả client

Xem log ở cùng khoảng thời gian:

| Nguồn log/metric | Tín hiệu cần tìm |
| --- | --- |
| Maven/npm/Docker client | Request, tọa độ, URL, HTTP status, timeout |
| Reverse proxy phía trước Nexus | Lỗi kết nối inbound, response time, 502/504 |
| Nexus repository/request log | Proxy member, upstream request, credential/remote error |
| Forward HTTP proxy/egress | CONNECT, 407, blocked host, reset/timeout |
| Upstream (nếu kiểm soát) | 401/403/404/429/5xx, quota và IP allowlist |
| DNS/TLS/storage/host metrics | Resolve failure, handshake, backlog, CPU, I/O |

Có thể cần sử dụng các chức năng logging/monitoring khác nhau tùy bản Nexus; không giả định luôn có một log mang tên nhất định chứa đầy đủ thông tin. Không bật debug logging dài hạn trên production nếu có nguy cơ log nhạy cảm hoặc gây tải quá mức.

### Bước 6 — Can thiệp ít nhất và thử lại

Nếu đã xác định nguyên nhân, chỉ thay một biến hợp lý:

- Sửa remote storage URL sai path.
- Cập nhật credential upstream hết hạn.
- Bổ sung CA tin cậy bằng cơ chế được hỗ trợ.
- Sửa forward proxy host/port hoặc egress policy.
- Điều chỉnh cache/timeout có bằng chứng và theo quy trình.
- Sửa group members nếu client đang đọc nhầm nguồn.

Thử lại một asset đã biết, ghi nhận thời điểm, mã HTTP, checksum khi cần và kết quả từ client thực. Tránh thực hiện nhiều thay đổi một lúc vì khó xác định biện pháp nào giải quyết được lỗi.

## 13. Bảng chẩn đoán lỗi chi tiết

| Triệu chứng | Nhóm nguyên nhân | Kiểm tra ưu tiên |
| --- | --- | --- |
| UI Nexus chạy nhưng package chưa cache không tải được | Kết nối outbound hoặc upstream | Remote URL, DNS/TLS, egress, upstream logs |
| Artifact đã cache tải được, version mới thất bại | Upstream lỗi/credential hoặc negative cache | Test cache miss, remote auth, TTL |
| Remote URL trả nội dung HTML thay vì Maven POM | Sai path/format hoặc trang login/SSO | GET asset cụ thể, Content-Type và upstream endpoint |
| HTTP 401 phía client | Client credentials tới Nexus | Nexus realm, group read role, client settings |
| HTTP 401 do upstream | Remote credentials | Upstream account, token expiry, auth method |
| HTTP 407 | Corporate forward proxy | Egress proxy auth và cấu hình HTTP proxy |
| HTTP 403 | RBAC hoặc allowlist upstream | Phân biệt nơi tạo response, tài khoản và IP |
| HTTP 404 chỉ với package mới publish | Negative cache, metadata TTL, sai path/version | Cache policy và nguồn package thực |
| HTTP 404 cả package đã biết | Wrong repo/group member, upstream URL sai | Nexus Browse, configuration, GET direct upstream |
| HTTP 429 khi nhiều runner chạy | Upstream rate limit/quota | Rate headers, credential, CI concurrency và cache |
| HTTP 502/504 từ gateway | Proxy/backend/upstream không đáp ứng | Proxy logs, Nexus connection và timeout |
| `PKIX path building failed` | Certificate trust | Nexus/JVM truststore, CA chain |
| Docker `/v2/` trả HTML | Trỏ sai host/connector vào UI | Docker registry routing, connector và proxy |
| Docker `GET /v2/` trả 401 challenge | Có thể là xác thực chuẩn | `WWW-Authenticate`, `docker login/pull` |
| npm metadata có nhưng tarball lỗi | URL asset, redirect/auth, upstream | Xem request tarball thực |
| Build chỉ chậm lần đầu | Cache miss hoặc mạng/upstream | Cache client vs Nexus cache, TTFB |
| Build chậm cả cache hit | Nexus metadata/blob/network local | p95 latency và backend metrics |

**Quy tắc quan trọng:** không có một HTTP status nào đủ để suy ra nguồn lỗi khi request đi qua nhiều proxy và hệ thống xác thực. Luôn trả lời “lỗi xuất hiện ở chặng nào?” trước khi sửa cấu hình.

## 14. Bảo mật chuỗi cung ứng khi proxy upstream

Proxy repository giúp kiểm soát nguồn và cache, nhưng nó **không tự chứng nhận artifact là an toàn**. Một nội dung độc hại ở upstream được duyệt vẫn có thể được proxy vào nội bộ.

### 14.1. Kiểm soát nguồn theo mức tin cậy

Một mô hình:

~~~text
maven-internal (group):
  - maven-releases
  - maven-snapshots (nếu được phép)

maven-external (group):
  - maven-central-proxy

maven-public (group cho consumer chung, nếu chính sách cho phép):
  - các member được phê duyệt theo thứ tự và quyền cụ thể
~~~

Không bắt buộc mọi tổ chức tách group như trên. Tuy nhiên, khi có nguy cơ **dependency confusion**, không nên gộp nguồn có cùng namespace mà không kiểm soát. Ngoài member order, cần dùng namespace policy, bộ lọc source phía Gradle, quyền upload, bất biến release và kiểm chứng checksum/chữ ký hoặc dependency verification khi phù hợp.

### 14.2. Thực hành an toàn cho upstream credentials

- Sử dụng **tài khoản dịch vụ riêng** cho từng upstream có yêu cầu xác thực, với quyền đọc tối thiểu.
- Không dùng tài khoản admin của upstream hoặc credential cá nhân của một developer.
- Lưu secret bằng công cụ/field được hệ thống hỗ trợ; không đưa vào URL hoặc tài liệu.
- Xác định owner, ngày hết hạn, quy trình rotation và khả năng thu hồi.
- Giới hạn quyền thay đổi remote URL, upstream authentication, forward proxy và group members.
- Đối chiếu log/thay đổi cấu hình nếu phát hiện upstream đột ngột đổi host hoặc trả nội dung bất thường.
- Mã hóa đường truyền bằng HTTPS và xác minh hostname/chứng chỉ.

### 14.3. Ghi nhận nguồn gốc và tính toàn vẹn

Khi một package được dùng trong release CI:

- Lưu **tọa độ và version** Maven/npm hoặc **image digest** Docker.
- Ghi repo Nexus và, nếu cần cho audit, upstream được proxy theo cấu hình tại thời điểm tải.
- Dùng checksum, chữ ký, SBOM, vulnerability scanning và quy trình phê duyệt theo mức rủi ro.
- Tránh dùng phiên bản động hoặc snapshot trôi nổi trong production khi cần build tái lập.
- Bảo vệ hosted release khỏi redeploy không được phép; proxy cache chỉ là một lớp phân phối.

Không đánh đồng “đã đi qua Nexus” với “đã được phê duyệt bảo mật”; chất lượng nguồn và artifact là trách nhiệm liên ngành giữa security, platform và nhóm ứng dụng.

## 15. Quản trị độ tin cậy: owner, capacity, backup và thay đổi upstream

### 15.1. Hồ sơ quản lý một proxy repository

Mỗi proxy quan trọng nên có bản đăng ký:

| Thuộc tính | Ví dụ |
| --- | --- |
| Nexus repository | `maven-central-proxy` |
| Format/type | `maven2/proxy` |
| Remote storage URL | `https://repo.maven.apache.org/maven2/` |
| Parent group | `maven-public` |
| Owner | Platform Infrastructure |
| Upstream owner | Maven Central / nhà cung cấp thực tế |
| Authentication | Không dùng / private read-only (không ghi giá trị secret) |
| Network route | Direct hoặc corporate egress proxy |
| TLS trust | CA chain công khai hoặc CA nội bộ được quản lý |
| Cache policy | Metadata/content/negative cache theo cấu hình |
| Capacity | Blob store, dung lượng và tốc độ tăng |
| Criticality | Ảnh hưởng CI nếu upstream hoặc Nexus lỗi |
| Last verified | Ngày thử cache miss và người thực hiện |
| Incident contact | On-call, escalation và upstream support |

Bản đăng ký không chứa password/token. Với upstream private, chỉ lưu tham chiếu secret và owner chịu trách nhiệm rotation theo chính sách công ty.

### 15.2. Chính sách lưu giữ và hiệu năng

Khi Nexus phục vụ nhiều runner, cache proxy tăng dung lượng và có thể cần cleanup policy. Dọn quá mạnh khiến dependency phải tải lại từ upstream, làm tăng cache miss và nguy cơ vướng rate limit. Giữ mọi thứ mãi mãi thì tăng chi phí storage, backup và độ phức tạp vận hành.

Cần theo dõi:

- Dung lượng blob store và số asset tăng theo thời gian.
- P95/p99 độ trễ cache hit và cache miss.
- Số request upstream, tỷ lệ lỗi 4xx/5xx/429 và timeout.
- Khối lượng CI đồng thời, các task cleanup/backup cạnh tranh I/O.
- Số version phục vụ production còn cần rollback hoặc tái tạo build.

Cấu hình cleanup không được làm mất release nội bộ cần giữ; hosted và proxy thường có retention khác nhau. Việc xóa asset khỏi repository và thu hồi vật lý dung lượng blob store có thể cần các tác vụ riêng tùy bản Nexus.

### 15.3. Backup và khôi phục

Proxy cache có thể được tải lại từ upstream trong một số tình huống, nhưng **không phải lúc nào cũng tái tạo được y hệt**: upstream có thể xóa version, mất quyền truy cập, thay nội dung hoặc bị ngừng dịch vụ.

Trong DR, cần phân biệt dữ liệu hosted bắt buộc bảo toàn với proxy cache theo yêu cầu nghiệp vụ. Kế hoạch khôi phục Nexus phải xét **metadata/database, blob store và cấu hình repository/auth**, tuân thủ tính nhất quán theo bản triển khai. Khi restore, kiểm tra Maven/npm/Docker client tải một artifact tiêu biểu; nếu cần audit/tái tạo build thì đối chiếu checksum/digest.

### 15.4. Thay đổi remote URL không phải sửa tên vô hại

Đổi một proxy upstream từ nhà cung cấp A sang B có thể làm cùng tên package/version được lấy từ nguồn khác. Trước thay đổi:

1. Kiểm tra format, trust boundary, nội dung có tồn tại và được phép sao chép/cache.
2. Xác định dependency/CI consumer phụ thuộc nguồn cũ.
3. Đối chiếu checksum/digest cho các artifact quan trọng.
4. Xem cache hiện tại có thể che sự khác biệt giữa hai nguồn không.
5. Thử upstream mới bằng repository lab riêng và quyền đọc phù hợp.
6. Chuyển có kiểm soát, đo 404/429/5xx và thời gian resolve.
7. Chuẩn bị rollback và thông báo owner/consumer.

Không thay một private upstream bằng public registry chỉ để tạm vượt lỗi auth; như vậy có thể phá ranh giới bảo mật và dẫn đến dependency confusion.

## 16. Bài thực hành tổng hợp: thiết lập và điều tra một Nexus proxy

### 16.1. Bối cảnh lab

Bạn có Nexus Repository 3 trong mạng nội bộ, một Maven group `maven-public`, một proxy `maven-central-proxy`, và một hosted release `maven-releases`. Nhóm ứng dụng chỉ được truy cập Nexus; Nexus được phép kết nối tới Maven Central qua chính sách egress đã duyệt.

Mục tiêu: cấu hình upstream, kiểm chứng cache miss/hit, phân biệt auth và kết nối, rồi viết checklist vận hành.

### 16.2. Phần A — Thiết lập

1. Kiểm tra `maven-central-proxy` là **maven2/proxy**, remote URL là `https://repo.maven.apache.org/maven2/`.
2. Ghi rõ đường egress direct hay corporate forward proxy, cùng owner chịu trách nhiệm.
3. Xác nhận chứng chỉ TLS upstream được Nexus tin cậy và proxy không dùng credential không cần thiết.
4. Đưa `maven-central-proxy` vào `maven-public` theo chính sách group.
5. Từ một Maven/Gradle client thử tải một POM/JAR public cụ thể qua `maven-public`, không gọi trực tiếp Maven Central.
6. Ghi lại thời gian và log Nexus ở lần tải thứ nhất, rồi tải lại từ môi trường client có cache phù hợp để phân biệt hai lớp cache.

### 16.3. Phần B — Upstream private

Giả định có **upstream lab** do người hướng dẫn quản lý:

~~~text
Remote: https://packages.lab.example/maven/
Repo:   maven-lab-private-proxy
Auth:   service account read-only
~~~

Các bước:

1. Tạo Maven proxy riêng cho upstream lab, không chỉnh proxy production.
2. Đăng ký owner của remote, hostname và phương thức auth được hỗ trợ.
3. Cấu hình credential bằng kênh an toàn của Nexus (không chèn vào URL).
4. Dùng một artifact đã biết tồn tại và chưa cache để xác nhận Nexus xác thực tới upstream.
5. Thử trường hợp credential bị từ chối **trong lab** để quan sát HTTP 401/403 và xác định log của nguồn.
6. Khôi phục credential hợp lệ, chứng minh một request cache miss mới hoạt động; không chỉ thử cache hit cũ.
7. Ghi lại quy trình rotation và quy tắc không tiết lộ secret.

### 16.4. Phần C — Tình huống lỗi mô phỏng

| Tình huống | Dấu hiệu lab | Câu hỏi cần trả lời |
| --- | --- | --- |
| DNS outbound sai | Nexus không resolve được remote host | Lỗi DNS xảy ra trong môi trường chạy Nexus hay trên client? |
| TLS CA nội bộ chưa tin | Handshake/PKIX failure | Truststore nào được Nexus HTTP client sử dụng? |
| Forward proxy yêu cầu auth | HTTP 407 | Có đang nhầm forward proxy credential với upstream credential không? |
| Remote username/token sai | HTTP 401 khi cache miss | Cache hit có che lỗi credential không? |
| Not-found cache | Version mới vẫn 404 trong một thời gian | Negative TTL và metadata freshness như thế nào? |
| Upstream giới hạn pull | HTTP 429 | Nexus/CI đang tải bao nhiêu request, có rate-limit header không? |
| Docker trỏ nhầm endpoint | `/v2/` trả HTML | Client có đang đến UI thay vì Docker connector không? |

**Không tạo tình huống bằng cách làm hỏng DNS, truststore hoặc credential trên Nexus production.** Lab riêng và các thay đổi có thể hoàn tác là điều kiện cần cho bài thực hành.

### 16.5. Mẫu phiếu bằng chứng

~~~text
Repository format/type:
Nexus repository:
Public client URL:
Remote storage URL:
Upstream owner:
Upstream auth type (KHÔNG ghi secret):
Outbound route / forward proxy:
TLS trust configuration:
Known existing artifact:
Cache state before test:
Client HTTP status:
Nexus/upstream status evidence:
Elapsed time / TTFB:
Root cause:
Change applied:
Retest result:
Rollback plan:
Operator / review date:
~~~

### 16.6. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Phân biệt ba loại proxy | Nexus proxy repo, reverse proxy, forward HTTP proxy |
| Remote URL đúng format | Maven/npm/Docker upstream phù hợp client protocol |
| Endpoint công khai đúng | Consumer dùng group/registry hostname do tổ chức công bố |
| Upstream auth tách biệt | Credential Nexus→remote khác client→Nexus |
| Secret được bảo vệ | Không xuất hiện trong URL, Git, log hoặc tài liệu |
| TLS và mạng hoạt động | DNS, TCP, HTTPS và trust chain hợp lệ từ Nexus |
| Cache miss thật sự được thử | Asset mới có nguồn ngoài và log outbound phù hợp |
| Cache hit được phân biệt | Không nhầm Gradle/npm/Docker client cache với Nexus cache |
| HTTP error được phân loại | 401/403/407/404/429/502/504 được đối chiếu theo từng lớp |
| Proxy/group đúng cấu hình | Repository member, upstream, version/scope/trust boundary |
| Có owner/rotation | Chịu trách nhiệm source, credentials và xử lý outage |
| Retention/backup có kiểm soát | Không xóa dữ liệu cần rollback hoặc làm mất tính tái hiện build |

### Câu hỏi tự đánh giá

1. Vì sao một Maven client thường chỉ cần URL `maven-public`, còn Nexus phải biết URL Maven Central?
2. Một request tải thành công từ proxy cache có chứng minh upstream đang hoạt động không?
3. Điểm khác nhau giữa upstream credentials và Nexus consumer credentials là gì?
4. Vì sao HTTP 407 thường khiến bạn kiểm tra forward HTTP proxy trước?
5. Nếu upstream private vừa publish package nhưng client vẫn 404, ngoài URL sai còn phải kiểm tra cơ chế cache nào?
6. Vì sao đổi remote URL của một proxy có thể trở thành sự kiện bảo mật chuỗi cung ứng?
7. Docker Hub proxy có thể cần cấu hình nào khác một Maven proxy thông thường?
8. Một response `401 + WWW-Authenticate` ở Docker `/v2/` có luôn là lỗi không?
9. Nếu CA upstream không được Nexus trust, biện pháp an toàn hơn việc bỏ HTTPS là gì?
10. Bạn cần đo ở những lớp nào để phân biệt lỗi 504 do inbound reverse proxy, Nexus HTTP client hay upstream chậm?

**Tiêu chí hoàn thành:** người học cấu hình được Nexus proxy với đúng remote storage URL và format, sử dụng cơ chế xác thực upstream an toàn, giải thích đường kết nối HTTP/TLS/egress, kiểm tra được cả cache miss và cache hit từ client, rồi khoanh vùng lỗi dựa trên bằng chứng ở từng lớp mà không phá quyền truy cập hoặc độ tin cậy của kho artifact chung.
