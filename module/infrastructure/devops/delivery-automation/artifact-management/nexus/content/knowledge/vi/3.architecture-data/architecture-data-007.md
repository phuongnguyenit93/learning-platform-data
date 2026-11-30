# Phân biệt cấu hình hệ thống với cấu hình từng repository trong Nexus Repository

## 1. Bài toán: thay đổi một nơi, ảnh hưởng đến đâu?

Trong hệ thống **Sonatype Nexus Repository**, quản trị viên có thể vừa cấu hình cổng truy cập của dịch vụ, kết nối LDAP, proxy HTTP đi ra Internet, vừa cấu hình các kho Maven, npm và Docker phục vụ CI/CD. Các tùy chọn này nằm ở những **phạm vi tác động khác nhau**. Nhầm phạm vi có thể gây lỗi trên một repository, nhiều repository hoặc toàn bộ instance.

Ví dụ:

- Đổi địa chỉ **upstream** trong một Maven proxy repository chủ yếu ảnh hưởng đến các yêu cầu đi qua repository đó (và các group đang chứa nó).
- Đổi **HTTP proxy toàn hệ thống** có thể khiến nhiều proxy repository cùng không kết nối được đến upstream.
- Tắt **security realm** đang dùng để xác thực có thể khiến người dùng của nhiều repository không đăng nhập được.
- Chỉnh **thứ tự thành viên của Maven group** chỉ thay đổi cách group đó tìm artifact; các repository thành viên vẫn có cấu hình riêng.
- Thay **blob store** của một repository cần xét dữ liệu đang nằm ở đâu, trong khi tạo hoặc giám sát blob store là công việc quản trị tài nguyên dùng chung.

Vì vậy, trước khi thay cấu hình, cần trả lời ba câu: **thiết lập thuộc phạm vi nào, repository nào tham chiếu tới nó và thay đổi sẽ ảnh hưởng đến luồng đọc/ghi nào?**

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt ba lớp: **runtime/triển khai**, **cấu hình instance và tài nguyên dùng chung**, **cấu hình từng repository**.
2. Nhận diện các quan hệ *định nghĩa tập trung → tham chiếu ở repository* và trường hợp *ghi đè mặc định*.
3. Xác định tác động khi chỉnh hosted, proxy hoặc group repository cho Maven, npm, Docker.
4. Chọn nơi sửa đúng, kiểm tra bằng UI/API và đánh giá tác động đến CI/CD, phân quyền, dọn dẹp, lưu trữ, sao lưu.

## 2. Mô hình ba lớp cấu hình

Từ góc nhìn vận hành, có thể chia cấu hình thành ba lớp. Đây là **mô hình phân tích phạm vi** để tránh nhầm lẫn, không phải ba nhóm menu cố định của mọi phiên bản giao diện Nexus.

| Lớp | Đối tượng quản lý | Ví dụ | Phạm vi có thể bị ảnh hưởng |
|---|---|---|---|
| **Lớp 1: Runtime/triển khai** | Quá trình chạy Nexus, JVM, mạng, filesystem, container/orchestrator | Cổng ứng dụng, context path, data directory, JVM memory, database connection, reverse proxy/TLS, secret của service | Một instance hoặc các node tùy kiến trúc triển khai |
| **Lớp 2: Instance và tài nguyên dùng chung** | Chính sách hoặc tài nguyên được định nghĩa cho Nexus instance | Realm, user/role/privilege, anonymous access, HTTP outbound defaults, SMTP, blob stores, routing rules, cleanup policies, scheduled tasks | Nhiều repository sử dụng chung, đôi khi toàn bộ instance |
| **Lớp 3: Repository** | Một repository cụ thể, được định danh bằng tên, format, type | Hosted deployment policy; proxy remote URL/cache; group member/order; blob store được chọn; cleanup policy được áp dụng; online/offline; Docker connector | Repository đó, cộng các client/group phụ thuộc vào nó |

```mermaid
flowchart TD
    RT["Runtime / hạ tầng<br/>HTTP port, context path, JVM, DB, TLS"] --> NX["Nexus Repository instance"]
    NX --> G["Cấu hình dùng chung<br/>Realms, roles, outbound HTTP, tasks"]
    NX --> BS["Blob stores / policies / routing rules"]
    NX --> MR["Repository: Maven hosted"]
    NX --> PR["Repository: Maven proxy"]
    NX --> GR["Repository: Maven group"]
    BS -. "tham chiếu / áp dụng" .-> MR
    BS -. "tham chiếu / áp dụng" .-> PR
    GR --> MR
    GR --> PR
    G -. "xác thực và kiểm soát quyền" .-> MR
    G -. "xác thực và kiểm soát quyền" .-> PR
    G -. "xác thực và kiểm soát quyền" .-> GR
```

Sơ đồ thể hiện **quan hệ phụ thuộc**. Dù cấu hình nằm ở repository, client sử dụng group vẫn có thể bị tác động. Dù blob store được tạo ở khu vực quản trị chung, việc chọn blob store lại nằm trong cấu hình hosted/proxy repository.

**Phân biệt thêm:** file `settings.xml` của Maven, `.npmrc`, Docker `config.json`, Jenkinsfile hay GitHub Actions workflow là **cấu hình client/CI**, không phải cấu hình hệ thống Nexus. Chúng quyết định client gọi địa chỉ nào, dùng credential nào. Khi Nexus đổi endpoint, cả cấu hình server và client có thể cần được rà soát.

## 3. Cấu hình runtime: ứng dụng chạy như thế nào?

Với **Nexus Repository self-hosted**, các tùy chọn runtime thường nằm ở file cấu hình, biến môi trường hoặc nền tảng triển khai; ví dụ:

| Thiết lập | Nơi quản lý thường gặp | Vì sao không phải cấu hình repository? |
|---|---|---|
| Cổng HTTP ứng dụng | `$data-dir/etc/nexus.properties`, tham số triển khai, mapping container/ingress | Cổng này phục vụ toàn bộ ứng dụng |
| Context path | `nexus-context-path` trong `nexus.properties` | Thay đổi base path của nhiều URL API và repository |
| JVM heap, GC, tài nguyên | File vmoptions/thiết lập container/JVM, theo hướng dẫn phiên bản | Ảnh hưởng năng lực xử lý chung |
| Data directory, kết nối database | Cấu hình triển khai và môi trường | Cấu hình cùng dữ liệu metadata của instance |
| TLS, DNS, load balancer, reverse proxy | Hạ tầng phía trước Nexus hoặc cấu hình kết nối | Quyết định cách client truy cập Nexus |
| Các secret của service | Secret manager, Kubernetes Secret hoặc file bảo vệ theo cơ chế được hỗ trợ | Không gắn riêng vào một repo chỉ vì một pipeline sử dụng |

Ví dụ file cấu hình **minh họa**, áp dụng khi cách triển khai và phiên bản hỗ trợ các thuộc tính tương ứng:

```properties
# $data-dir/etc/nexus.properties (self-hosted)
application-port=8081
nexus-context-path=/
```

Trong Nexus Repository 3, hãy giữ tùy chỉnh trong `$data-dir/etc/nexus.properties` thay vì sửa `$install-dir/etc/nexus-default.properties`, bởi file sau chứa mặc định của bản cài đặt và có thể thay đổi khi nâng cấp. Đổi context path hoặc public hostname cũng đòi hỏi kiểm tra reverse proxy, URL repository, API client và webhook. Cấu hình runtime thường có yêu cầu restart hoặc rollout tùy thiết lập; cần đọc hướng dẫn của chính phiên bản đang chạy.

**Không nhầm hai loại cổng:** `application-port=8081` là cổng HTTP chính của instance; *Docker repository port connector* (nếu dùng cách định tuyến theo port) được cấu hình trên từng Docker repository, nhưng mỗi cổng vẫn là tài nguyên mạng dùng chung và phải không xung đột với cổng khác.

Với **Nexus Repository Cloud**, phần lớn thiết lập OS/JVM/database/service được nhà cung cấp quản lý. Không giả định người vận hành Cloud có thể sửa `nexus.properties` hoặc dùng Docker port connector như bản self-hosted.

Nguồn: [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

## 4. Cấu hình instance: chính sách và tài nguyên dùng chung

### 4.1. Authentication và authorization

**Authentication** trả lời “đây là ai?”; **authorization** trả lời “người này được làm gì?”.

Các cấu hình bảo mật cấp instance thường gồm:

- **Realms**: xác định nguồn/cơ chế xác thực đang kích hoạt, thứ tự ưu tiên; ví dụ local, LDAP, Docker Bearer Token Realm cho luồng Docker phù hợp.
- **Users, roles, privileges**: định nghĩa chủ thể và quyền; privilege repository có thể giới hạn theo format, tên repository và hành động.
- **Anonymous access**: bật/tắt luồng truy cập không đăng nhập ở mức instance, kết hợp với vai trò/quyền của anonymous user.
- **Content selectors**: định nghĩa điều kiện lọc nội dung để gắn với privilege; có thể được sử dụng để hạn chế một tập đường dẫn/asset.

Một người dùng đăng nhập vào **instance**, không “đăng nhập riêng vào cơ sở user” của mỗi Maven repository. Nhưng họ có thể được cấp quyền đọc `maven-public` mà không có quyền ghi vào `maven-releases`. Vì vậy, khi gặp `403` trên một repository, chưa chắc vấn đề nằm ở realm; cần so sánh với quyền áp dụng cho repository đó.

Ví dụ ma trận quyền tối thiểu:

| Nhóm/tài khoản | Group tải dependency | Hosted phát hành | Quyền quản trị |
|---|---|---|---|
| Developer | Đọc/browse `maven-public` | Không mặc định có quyền ghi | Không |
| CI build | Đọc/browse `maven-public` | Add/read cần thiết cho `maven-releases` hoặc `maven-snapshots` | Không |
| Operator | Theo vai trò công việc | Theo vai trò công việc | Chỉ quyền quản trị cần dùng |

Các tên repository và vai trò trên chỉ là ví dụ. Chi tiết privilege phụ thuộc format, API thao tác và phiên bản. Không cấp quyền toàn bộ instance chỉ để giải quyết một lỗi publish.

**Hệ quả của thay đổi phạm vi:** vô hiệu hóa LDAP realm có thể ảnh hưởng nhiều nhóm người dùng; chỉnh riêng quyền add cho `maven-releases` chỉ ảnh hưởng thao tác ghi vào kho đó của những vai trò liên quan.

Nguồn: [Authentication](https://help.sonatype.com/en/authentication.html), [Realms](https://help.sonatype.com/en/realms.html), [Security Management API](https://help.sonatype.com/en/security-management-api.html).

### 4.2. HTTP outbound defaults và HTTP proxy ra ngoài

Một Nexus proxy repository có thể lấy dependency từ Maven Central, npm registry hoặc một registry của đối tác. Khi máy chủ cần đi qua proxy mạng của doanh nghiệp, thiết lập **HTTP/HTTPS outbound proxy** thường được quản lý chung ở phần HTTP settings của instance.

Tuy nhiên, **HTTP request settings trong từng proxy repository có thể ghi đè các giá trị mặc định của instance** khi tùy chọn override tương ứng được bật. Cần phân biệt:

| Trường hợp | Vị trí chỉnh hợp lý | Tác động |
|---|---|---|
| Cả Maven Central và npm đều không ra Internet do proxy doanh nghiệp đổi host | HTTP/HTTPS proxy cấp instance | Nhiều proxy repository có thể bị ảnh hưởng |
| Chỉ `maven-central` timeout vì upstream phản hồi chậm | HTTP request settings trên chính `maven-central` (nếu phiên bản cho phép) | Repository đó và nhóm tiêu thụ nó |
| Chỉ một upstream yêu cầu tài khoản riêng | HTTP authentication trong **proxy repository** tương ứng | Không cần dùng chung credential cho mọi upstream |
| Một upstream có chứng thư TLS chưa được tin cậy | Truststore/certificate và cấu hình tin cậy theo cơ chế được hỗ trợ | Có thể cần thao tác vừa ở instance vừa ở repo |

Lưu ý hai chữ “proxy” khác nhau:

- **HTTP forward proxy** của mạng doanh nghiệp giúp Nexus đi ra ngoài; đây là cấu hình kết nối mạng.
- **Nexus proxy repository** là kho lưu cache nội dung một registry upstream; nó có remote URL, cache settings và quyền repository riêng.

Nếu remote URL sai thì sửa trong repository; nếu toàn bộ kết nối ra Internet sai thì kiểm tra cấu hình HTTP toàn instance trước. Việc thay HTTP timeout mặc định toàn instance chỉ để chữa một upstream có thể làm thay đổi thời gian chờ của nhiều kho khác.

Nguồn: [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.3. Blob stores: tạo chung, chọn riêng

Blob store là nơi giữ **dữ liệu nhị phân** của artifact. Có thể có nhiều blob store như `default`, `releases-store`, `snapshots-store`; chúng được tạo và quản trị tại phần **Blob Stores**. Cấu hình của một hosted/proxy repository có trường **Blob Store** để chọn nơi đặt dữ liệu của nó. Group repository tập hợp kết quả truy xuất từ thành viên, không cần sở hữu tập asset giống một hosted/proxy.

```mermaid
flowchart LR
    R1["maven-releases<br/>hosted"] --> B1["releases-store<br/>blob store"]
    R2["maven-snapshots<br/>hosted"] --> B2["snapshots-store<br/>blob store"]
    R3["maven-central<br/>proxy"] --> B2
    RG["maven-public<br/>group"] --> R1
    RG --> R2
    RG --> R3
```

Một blob store có thể được nhiều repository dùng chung. Điều này làm thay đổi **bán kính sự cố**: một blob store không truy cập được có thể khiến nhiều repository cùng lỗi, ngay cả khi cấu hình repository của chúng vẫn hợp lệ.

**Cần nhớ:**

1. Tạo blob store và giám sát dung lượng là hoạt động trên **tài nguyên dùng chung**; gắn repository vào blob store là một quyết định **của repository**.
2. **Soft quota** của blob store là ngưỡng cảnh báo, không phải hạn mức cứng để chặn mọi thao tác ghi.
3. Không tự đổi đường dẫn blob store đang sử dụng hoặc di chuyển/xóa file vật lý bằng lệnh hệ điều hành. Hãy dùng hướng dẫn/tác vụ migration phù hợp với loại blob store và release.
4. Backup/restore phải giữ tính nhất quán giữa metadata/database và dữ liệu blob; chỉ sao lưu “cấu hình repository” không đủ để khôi phục artifact.

Nguồn: [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

### 4.4. Cleanup policies, routing rules và scheduled tasks

Đây là các ví dụ rõ nhất về **định nghĩa một nơi, áp dụng nơi khác**:

| Đối tượng dùng chung | Định nghĩa ở đâu? | Liên hệ với repository | Tác động cần đánh giá |
|---|---|---|---|
| **Cleanup policy** | Phần Cleanup Policies | Chọn một hoặc nhiều policy cho hosted/proxy repository tương ứng | Thay nội dung policy có thể ảnh hưởng đến mọi repository đang áp dụng |
| **Routing rule** | Phần Routing Rules | Gán rule vào một hoặc nhiều proxy repository | Có thể chặn/cho phép các đường dẫn gửi tới upstream |
| **Scheduled task** | Phần Tasks/administration | Một task có thể thao tác trên repo hoặc blob store được chỉ định; có task trên toàn instance | Cần xem tham số task, lịch chạy và phạm vi nguồn lực |
| **Content selector** | Phần Security | Gắn selector với privilege/role để giới hạn nội dung truy cập | Sửa selector đang được dùng chung có thể thay đổi quyền của nhiều chủ thể |

Ví dụ: bạn có một cleanup policy tên `expire-old-snapshots` và áp dụng nó cho hai repository. Việc sửa tiêu chí của policy **có thể thay đổi cả hai repository**; chỉ tháo policy khỏi một repository là thay đổi phạm vi hẹp hơn.

Một lưu ý về lưu giữ: cleanup thường **đánh dấu xóa mềm** nội dung. Dung lượng thực tế có thể chỉ được thu hồi sau bước cleanup liên quan và **compact blob store**. Chính sách, tính năng và UI có thể khác nhau theo phiên bản và edition (Community, Pro, Enterprise, Cloud). Không giả định một tính năng cleanup nâng cao có mặt trong mọi gói.

Nguồn: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Routing Rules](https://help.sonatype.com/en/routing-rules.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 5. Cấu hình riêng của repository: format, type và hành vi

Mỗi repository có **format** (Maven, npm, Docker, v.v.), **type** (hosted/proxy/group nếu format hỗ trợ) và **name** riêng. Cấu hình của repository trả lời các câu hỏi:

- Repository này phục vụ **định dạng** nào?
- Nó **lưu bản phát hành nội bộ**, **proxy upstream** hay **tổng hợp các kho khác**?
- Nó dùng **blob store nào**, áp dụng **policy nào**, có đang **online** hay không?
- Nó cho phép **publish/redeploy** hoặc truy cập nội dung như thế nào?
- Client sẽ truy cập repository qua **endpoint** nào?

**Cần phân biệt name với URL:** ở NXRM3, endpoint repository thường chứa tên của kho, ví dụ `https://nexus.example.com/repository/maven-public/`. Reverse proxy, context path và kiểu định tuyến của Docker có thể tạo ra URL công khai khác, nên luôn lấy endpoint thực tế từ triển khai.

### 5.1. Hosted repository

Hosted là nơi Nexus lưu trữ artifact được nhóm tự phát hành: `maven-releases`, `npm-hosted`, `docker-hosted`. Những trường quan trọng thường gồm:

- **Name, format, online/offline**.
- **Blob store**: nơi lưu dữ liệu nhị phân.
- **Deployment policy**: điều khiển cách chấp nhận hoặc từ chối deploy/redeploy; tránh vô tình cho ghi đè release bất biến.
- **Format-specific settings**: chẳng hạn Maven version policy (Release/Snapshot/Mixed) và layout policy.
- **Cleanup policies** được chọn cho repository, nếu tính năng sẵn có.

Ví dụ, `maven-releases` có thể yêu cầu version release và cấm redeploy. `maven-snapshots` có thể chấp nhận snapshot phù hợp chính sách. Đó là hai **cấu hình repository khác nhau**, dù cùng một Nexus instance, cùng LDAP và thậm chí cùng blob store.

### 5.2. Proxy repository

Proxy lấy artifact từ upstream và giữ cache; ví dụ `maven-central` trỏ tới Maven Central hoặc `npm-proxy` trỏ npm registry. Các cấu hình điển hình:

| Trường trong proxy | Ý nghĩa | Khi nào cần kiểm tra? |
|---|---|---|
| **Remote storage URL** | Địa chỉ upstream cụ thể | Chỉ một kho không tải được dependency |
| **Maximum component age** | Tuổi cache component trước khi kiểm tra thay đổi | Upstream cập nhật nhưng Nexus còn trả bản cache |
| **Maximum metadata age** | Tuổi cache danh sách phiên bản/metadata | Phiên bản mới chưa xuất hiện trong index |
| **Negative cache TTL** | Thời gian ghi nhớ kết quả “không tìm thấy” | Một version vừa xuất bản nhưng tiếp tục nhận `404` |
| **Remote authentication** | Credential để Nexus truy cập upstream | Upstream private trả `401/403` |
| **HTTP request override** | Timeout/retry/cookies... riêng cho upstream | Một upstream chậm hoặc có yêu cầu kết nối đặc thù |
| **Routing rule** | Giới hạn request được gửi đến upstream | Muốn chặn truy vấn một namespace nhất định |

Các thông số cache và authentication ở đây thuộc **repository**, dù có thể phụ thuộc cấu hình HTTP/truststore ở instance. Không nên thay remote URL của một npm proxy đã có dữ liệu tùy tiện; Sonatype khuyến nghị tạo proxy mới trong tình huống cần đổi upstream để tránh lỗi cache.

### 5.3. Group repository

Group cung cấp một điểm truy cập chung, thường để **download** dependency từ nhiều repository cùng format. Các trường quan trọng là:

- **Member repositories**: danh sách thành viên.
- **Thứ tự thành viên**: ảnh hưởng repository nào được tra cứu và trả kết quả trước; thường cân nhắc đặt hosted ưu tiên trước proxy.
- **Name, format, online/offline** và những tuỳ chọn đặc thù format.
- **Writable Repository**: tùy chọn có trên group **npm và Docker** được Sonatype hỗ trợ để chuyển các yêu cầu ghi phù hợp vào một repository được chỉ định. Không được mặc định mọi group chỉ đọc, cũng không mặc định group Maven hỗ trợ chức năng tương tự.

Ví dụ:

```text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-snapshots (hosted)
  3. maven-central (proxy)
```

Đổi member/order của `maven-public` ảnh hưởng đến các Maven client dùng endpoint group; nó **không** trực tiếp đổi remote URL hoặc deployment policy của từng member. Tuy nhiên, nếu đổi chính `maven-central`, group cũng chịu tác động vì đang phụ thuộc vào nó.

Nguồn: [Repository Management](https://help.sonatype.com/en/repository-management.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 6. Quy tắc kế thừa, ghi đè và tham chiếu: tránh hiểu sai

Từ “global” không có nghĩa **mọi repository bắt buộc nhận cùng một giá trị**, và “repository setting” không có nghĩa **không phụ thuộc gì khác**.

### 6.1. Ba kiểu quan hệ thường gặp

| Kiểu quan hệ | Ví dụ | Cách hiểu đúng |
|---|---|---|
| **Mặc định → override** | HTTP request timeout mặc định của instance; proxy repository có override riêng | Repo dùng mặc định khi không override; khi bật override, giá trị riêng chi phối các request phù hợp của repo đó |
| **Định nghĩa → tham chiếu** | Blob store, cleanup policy, routing rule; repository chọn/gắn chúng | Đổi định nghĩa dùng chung có thể ảnh hưởng đến mọi repo tham chiếu |
| **Cấp quyền → kiểm tra theo tài nguyên** | Role có privilege cho một repository | Cơ chế xác thực dùng chung; quyền được kiểm tra theo repo/hành động/nội dung |

**Không suy đoán thứ tự ưu tiên cho mọi thuộc tính.** Một số trường trong UI được quản lý toàn cục, một số hỗ trợ override, một số chỉ là tham chiếu đến đối tượng dùng chung. Cần đọc mô tả trường hoặc schema API cụ thể, nhất là khi nâng cấp phiên bản.

### 6.2. Ví dụ về bán kính tác động

Giả sử có các repository:

```text
                    Nexus instance
                    HTTP outbound proxy
                           |
        +------------------+----------------+
        |                                   |
   maven-central                         npm-proxy
    (proxy)                              (proxy)
        |                                   |
   maven-public                          npm-group
    (group)                               (group)
```

- **Sửa HTTP outbound proxy chung** có thể ảnh hưởng cả hai nhánh Maven và npm.
- **Sửa `maven-central` remote URL** ảnh hưởng nhánh Maven và những consumer của `maven-public`, không trực tiếp thay `npm-proxy`.
- **Sửa group member `maven-public`** thay cách group tìm kiếm, không làm mất/đổi thành phần lưu trong hosted repository.
- **Vô hiệu hóa realm** đang dùng cho tài khoản CI có thể ảnh hưởng cả pipeline Maven lẫn npm nếu chúng cùng xác thực qua realm đó.

Trong thực hành, “phạm vi bị ảnh hưởng” luôn gồm cả **phụ thuộc gián tiếp** (group, CI, registry, người dùng), không chỉ nơi lưu trường cấu hình.

## 7. Phân loại các yêu cầu thực tế

Hãy dùng bảng sau như bảng tra cứu khi nhận một ticket vận hành.

| Yêu cầu hoặc sự cố | Phạm vi cấu hình cần kiểm tra trước | Lý do |
|---|---|---|
| Đổi cổng web chính `8081` | Runtime/hạ tầng | Cổng của ứng dụng Nexus |
| Tăng JVM heap | Runtime/hạ tầng | Tài nguyên toàn tiến trình |
| Đổi URL công khai từ HTTP sang HTTPS | Reverse proxy/TLS và base URL; kiểm tra lại client | Nhiều endpoint có thể đổi |
| Tạo kết nối LDAP | Instance: realm/security | Nhiều người dùng/repository cùng sử dụng |
| Chỉ cho CI deploy vào một hosted Maven | Instance: role/privilege **gắn repository cụ thể** | Phân quyền được định nghĩa tập trung nhưng kiểm tra theo tài nguyên |
| Đổi corporate HTTP forward proxy | Instance: HTTP outbound settings | Nhiều proxy repository cùng cần truy cập Internet |
| Đổi upstream của `npm-proxy` | Repository: remote URL; cân nhắc tạo repo mới | Mỗi proxy repository có nguồn riêng |
| Maven Central chậm nhưng npm bình thường | Repository: HTTP request override/cache của proxy tương ứng | Tối ưu hẹp cho một upstream |
| Tạo khu vực lưu binary riêng cho release | Shared: tạo blob store; repo: chọn blob store | Đối tượng dùng chung + liên kết sử dụng |
| Cấm redeploy Maven release | Hosted repository: deployment policy | Chính sách ghi của riêng kho |
| Maven build chưa thấy snapshot mới | Proxy cache, group membership, Maven version policy | Phụ thuộc vị trí artifact và đường đọc |
| Thêm hosted vào `maven-public` | Group repository: membership/order | Quyết định kết quả lookup của group |
| Chặn npm package từ một namespace upstream | Routing rule định nghĩa chung, gắn vào proxy tương ứng | Giới hạn request đến upstream |
| Xóa gói cũ của hai repository theo cùng tiêu chí | Cleanup policy dùng chung + gắn vào hai repo + task tương ứng | Tiêu chí chung, áp dụng theo repo |
| Docker cần một cổng riêng | Docker repository connector + mạng/firewall/TLS | Trường repo sử dụng tài nguyên cổng toàn host |
| Disk đầy ở blob store chứa nhiều repo | Shared blob store, cleanup/compaction, dung lượng hạ tầng | Sự cố lan rộng đến các repo dùng chung |
| Một Maven user bị `403` khi publish | Privilege/role và hosted repository; kiểm tra auth | Realm có thể hoạt động nhưng quyền ghi thiếu |

## 8. Ba tình huống kỹ thuật xuyên suốt Maven, npm và Docker

### 8.1. Maven: cache mặc định toàn hệ thống không quyết định chính sách release

**Bối cảnh:** đội phát triển lấy dependency qua `maven-public`; Jenkins phát hành `com.acme:order-api:2.3.0` lên `maven-releases`.

```mermaid
flowchart LR
    CI["Jenkins / Maven"] -->|"resolve"| G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central (proxy)"]
    P -->|"outbound HTTP"| OUT["Maven Central"]
    CI -->|"deploy"| H
    H --> BS["release blob store"]
```

Các nơi cần cấu hình:

1. **Instance:** tài khoản/role của Jenkins; HTTP outbound proxy nếu mạng doanh nghiệp cần đi ra Internet.
2. **Proxy:** URL Maven Central và component/metadata cache, credentials upstream nếu có.
3. **Group:** member/order của `maven-public`.
4. **Hosted:** Maven version policy, deployment policy và blob store của `maven-releases`.
5. **Client:** `settings.xml`/`pom.xml` của Maven dùng group để resolve và hosted để deploy.

Ví dụ phần cấu hình **client** trong `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>company-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
</distributionManagement>
```

Nếu Jenkins resolve được dependency nhưng deploy trả `403`, đừng tăng HTTP timeout toàn hệ thống; hãy kiểm tra **quyền add/edit** của tài khoản và **deployment policy** trên `maven-releases` trước. Nếu toàn bộ Maven proxy trả lỗi kết nối upstream, hãy kiểm tra remote URL, network proxy và TLS theo hướng truy vấn.

### 8.2. npm: nhiều người cùng dùng instance, chính sách ghi khác nhau

Giả sử có `npm-hosted`, `npm-proxy` và `npm-group`:

```bash
# Client dùng group để cài dependency
npm config set registry https://nexus.example.com/repository/npm-group/

# Ví dụ: chủ động publish vào hosted đã được phân quyền
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
```

Trong cấu hình hỗ trợ **Writable Repository** của npm group, người quản trị có thể chỉ định hosted đích cho request ghi qua group; thao tác cụ thể cần đối chiếu phiên bản và thiết lập hiện hữu. Nếu không cấu hình khả năng đó, hãy dùng trực tiếp hosted như ví dụ để dễ kiểm soát quyền và luồng phát hành.

Nếu `npm install` gặp `404` ở package mới xuất bản trên upstream, kiểm tra **negative cache TTL** và metadata cache của `npm-proxy`. Nếu `npm publish` bị `403`, kiểm tra token/privilege và đích publish. Hai sự cố có phạm vi cấu hình khác nhau dù xảy ra trên cùng một Nexus instance.

### 8.3. Docker: realm cấp instance, endpoint và định tuyến gắn repository

Khi chạy Docker registry trên Nexus, các lớp có quan hệ chặt chẽ:

- **Instance:** bật realm xác thực Docker thích hợp (self-hosted), thiết lập user/roles/privileges; bảo đảm TLS và reverse proxy khả dụng.
- **Repository:** chọn Docker hosted/proxy/group, các tùy chọn Docker Registry API, routing mode hoặc port connector theo cơ chế hỗ trợ; chọn blob store và policy.
- **Hạ tầng mạng:** DNS, listener, load balancer và firewall phải trỏ client vào đúng registry endpoint.
- **Client:** đăng nhập và push/pull theo URL của registry thực tế.

Ví dụ với **port connector** riêng cho `docker-hosted` trên hệ thống self-hosted:

```bash
docker login registry.example.com:18080
docker tag order-api:2.3.0 registry.example.com:18080/team/order-api:2.3.0
docker push registry.example.com:18080/team/order-api:2.3.0
```

Nhưng các phiên bản mới hơn cũng hỗ trợ **path-based routing**, bắt đầu từ dòng 3.83.0; Cloud sử dụng kiểu này, còn port connector chỉ phù hợp một số triển khai self-hosted. Vì vậy không được coi `18080` hoặc host riêng là quy tắc bắt buộc của mọi Docker repository. Chọn **một mô hình định tuyến đang được instance hỗ trợ**, rồi kiểm tra hướng dẫn của chính mô hình đó.

Nếu Docker `login`/push lỗi `401`, phân biệt lỗi realm/token/quyền khỏi lỗi hostname/TLS/định tuyến; không vội sửa deployment policy của Maven hoặc HTTP proxy mặc định của instance.

Nguồn: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

## 9. Cách quan sát cấu hình từ UI và REST API

Vị trí các menu thay đổi giữa **Classic UI** và **Nexus One UI**; một số tính năng phụ thuộc release, edition hoặc Cloud/self-hosted. Hãy kiểm tra màn hình thực tế và tài liệu đi kèm bản đang chạy.

### 9.1. Quy trình kiểm tra trên UI

1. Xác định phiên bản/edition và mô hình triển khai.
2. Tìm cấu hình **instance** tương ứng: Security/Realms, HTTP, Blob Stores, Cleanup Policies, Routing Rules, Tasks hoặc runtime/infra.
3. Mở **Repositories**, chọn repository đích và kiểm tra format/type/name/online, URL, storage, cấu hình theo hosted/proxy/group.
4. Theo dõi các liên kết dùng chung: blob store đã chọn, policy/rule được gắn, group có chứa repository đó không.
5. Đối chiếu với cách **client** gọi vào Nexus: URL Maven/npm, registry Docker, secret CI, role của service account.
6. Ghi nhận trạng thái trước thay đổi, chỉ sửa phạm vi cần thiết và xác minh lại các luồng đọc/ghi phụ thuộc.

### 9.2. Một API read-only để kiểm kê repository

REST API của Nexus Repository 3 thông thường có endpoint liệt kê repository:

```http
GET /service/rest/v1/repositories
```

Ví dụ chỉ đọc, dùng credential được cấp qua biến môi trường/secret:

```bash
# NEXUS_BASE ví dụ: https://nexus.example.com
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

Kết quả có thể gồm các trường như `name`, `format`, `type`, `url` và những thông tin phù hợp quyền API/phiên bản. Danh sách này giúp kiểm tra repository có tồn tại nhưng **không thay thế toàn bộ thông tin instance** như realm, HTTP proxy hay chi tiết blob store. Khi cần một trường cụ thể, xem OpenAPI/Swagger của instance và endpoint chuyên dụng tương ứng.

**Không tự động thay mọi cấu hình qua một API:** các API quản lý repository, security, cleanup, blob stores có quyền truy cập và điều kiện khác nhau. Chỉ chạy thao tác ghi khi đã có bản kê cấu hình cũ, phạm vi phụ thuộc và phương án kiểm chứng.

Nguồn: [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html), [Repository Management](https://help.sonatype.com/en/repository-management.html).

## 10. Quy trình thay đổi cấu hình an toàn trong CI/CD

Đối với một yêu cầu thay đổi, hãy thực hiện theo trình tự:

**Bước 1 — Mô tả tác động mong muốn.** Ví dụ: “Chỉ giảm negative cache TTL cho `npm-proxy` để nhận nhanh package mới”, hoặc “Cấp quyền publish Maven release cho user CI”.

**Bước 2 — Xác định nơi sở hữu cấu hình.** Phân loại runtime, instance/shared resource, repository hay client. Nếu có tham chiếu (cleanup policy, blob store, group, routing rule), liệt kê đầy đủ nơi đang dùng.

**Bước 3 — Xác định phạm vi chịu ảnh hưởng.** Truy vết: repo đích → group chứa repo → CI/job/developer dùng endpoint → hạ tầng/secret đi kèm. Với thay đổi instance, liệt kê tất cả repo và nhóm dùng cùng cấu hình.

**Bước 4 — Đặt tiêu chí kiểm thử.** Ví dụ:

- Maven: resolve được bản đã có, phát hành thử thành công theo policy, cấm redeploy release khi được yêu cầu.
- npm: install qua group, publish vào đích đúng, kiểm tra cache metadata.
- Docker: login, pull, push đúng endpoint với chứng thư và quyền cần thiết.
- Storage: kiểm tra trạng thái blob store, file/dung lượng, cleanup và khả năng restore.
- Security: tài khoản được phép vẫn hoạt động, tài khoản không được phép vẫn bị từ chối.

**Bước 5 — Thay đổi và theo dõi.** Áp dụng ở môi trường kiểm thử khi có thể, ghi thời điểm/thông số thay đổi; giám sát HTTP 4xx/5xx, log, trạng thái repository, job CI và cảnh báo dung lượng. Các thay đổi runtime cần thêm kế hoạch restart/rollout, còn sửa membership/policy phải kiểm tra gián tiếp các consumer.

**Bước 6 — Hoàn nguyên nếu không đạt.** Hoàn nguyên **đúng phạm vi** đã sửa, đối chiếu lại cấu hình dùng chung và kết quả build; đừng xóa dữ liệu trong blob store để “rollback” một lỗi cấu hình.

### Ví dụ ticket hoàn chỉnh

> **Yêu cầu:** “Maven build của team A không thấy version vừa publish trên upstream; npm vẫn hoạt động bình thường.”
>
> **Điều tra:** Build đi qua `maven-public` → `maven-central`; upstream đã có version, nhưng Nexus đang cache metadata/not-found. Xác minh version thuộc repository đúng, group có member tương ứng và tài khoản có quyền đọc.
>
> **Thay đổi hợp lý:** Điều chỉnh metadata/negative cache của **Maven proxy repository** có vấn đề nếu các dấu hiệu phù hợp; không đổi HTTP proxy chung hoặc toàn bộ nhóm quyền truy cập.
>
> **Xác minh:** Maven tải được version mới; npm không bị ảnh hưởng; theo dõi tăng request tới upstream và cân nhắc phục hồi TTL sau thời gian cần thiết.

## 11. Những nhầm lẫn hay gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Repo dùng LDAP nên LDAP phải cấu hình trong repo.” | LDAP/realm thuộc security của instance; privilege có thể hạn chế theo repo. |
| “Đổi proxy mặc định là đổi remote URL của Maven Central.” | HTTP forward proxy cấp instance khác với remote URL của Nexus proxy repository. |
| “Tạo blob store đồng nghĩa artifact tự chuyển sang đó.” | Repo phải tham chiếu blob store phù hợp; di chuyển dữ liệu đang tồn tại cần quy trình riêng. |
| “Gắn cleanup policy thì dung lượng giảm ngay.” | Còn phụ thuộc cleanup task, xóa mềm và compaction; cần kiểm tra edition/phiên bản. |
| “Group có member là tất cả member nhận cùng cấu hình.” | Group chỉ tổng hợp/định tuyến truy cập; hosted/proxy member vẫn giữ cấu hình riêng. |
| “Group luôn không thể publish.” | Một số group npm/Docker hỗ trợ writable repository; kiểm tra format và phiên bản. |
| “Docker connector port là cổng chính của Nexus.” | Connector thuộc từng Docker repository và chiếm cổng trên host; cổng ứng dụng chính là thiết lập runtime khác. |
| “Một repository trả `403` thì phải tắt xác thực toàn hệ thống.” | Kiểm tra quyền của tài khoản với repo/hành động trước; realm có thể vẫn đúng. |
| “Sửa file `nexus-default.properties` để lưu cấu hình lâu dài.” | Với self-hosted, tùy chỉnh thường đặt ở `$data-dir/etc/nexus.properties` theo hướng dẫn chính thức. |
| “Mọi bản Nexus 3 có cùng menu và tính năng.” | Release, edition, Cloud/self-hosted và kiểu UI quyết định các tùy chọn sẵn có. |

## 12. Bài tập áp dụng

**Tình huống A:** Toàn bộ proxy repository Maven và npm cùng timeout ngay sau khi hạ tầng đổi HTTP forward proxy.

- Phạm vi ưu tiên: **instance** và kết nối mạng outbound. Kiểm tra global proxy settings, mạng/DNS, TLS; sau đó xem repo nào đang override settings.

**Tình huống B:** Jenkins chỉ không thể ghi artifact vào `maven-releases`, nhưng resolve dependency qua `maven-public` thành công.

- Phạm vi ưu tiên: **hosted repository** (deployment/version policy) và **privilege cho tài khoản Jenkins**; so sánh URL đọc và URL deploy.

**Tình huống C:** Quản trị viên tăng dung lượng cho một blob store dùng chung của ba kho.

- Phạm vi ưu tiên: **blob store và hạ tầng lưu trữ**, kèm ba repo tham chiếu. Kiểm tra monitor/backup/khả năng mở rộng; không chỉnh từng repository nếu không có nhu cầu đổi blob store.

**Tình huống D:** User Docker `login` được nhưng `push` vào registry vẫn bị từ chối.

- Phạm vi ưu tiên: xác minh **route/endpoint Docker**, **quyền add/write trên repository đích** và **writable target** nếu đi qua group hỗ trợ. Không kết luận ngay là lỗi của realm vì bước login đã thành công.

### Ghi nhớ

1. **Runtime** quyết định Nexus chạy và được truy cập ra sao.
2. **Instance/shared resources** định nghĩa xác thực, quyền, mạng outbound, lịch vận hành và tài nguyên có thể dùng lại.
3. **Repository** quyết định định dạng, kiểu hosted/proxy/group, upstream, thành viên, cache, chính sách ghi và tài nguyên nó sử dụng.
4. **Cấu hình client/CI** chọn URL/credential để sử dụng Nexus; là một lớp phụ thuộc bên ngoài dịch vụ.
5. Trước khi sửa, truy vết **mặc định/override**, **định nghĩa/tham chiếu** và **group/client phụ thuộc** để giới hạn tác động đúng nhu cầu.

### Tài liệu tham khảo Sonatype

1. [Repository Management](https://help.sonatype.com/en/repository-management.html).
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).
3. [Repository Types](https://help.sonatype.com/en/repository-types.html).
4. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html).
5. [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html).
6. [Authentication](https://help.sonatype.com/en/authentication.html) và [Realms](https://help.sonatype.com/en/realms.html).
7. [Blob Stores](https://help.sonatype.com/en/blob-stores.html).
8. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) và [Routing Rules](https://help.sonatype.com/en/routing-rules.html).
9. [Docker Registry](https://help.sonatype.com/en/docker-registry.html).
10. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).
