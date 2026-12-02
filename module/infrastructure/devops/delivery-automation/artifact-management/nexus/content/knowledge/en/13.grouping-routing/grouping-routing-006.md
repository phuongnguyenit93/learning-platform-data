# Phân biệt quy tắc định tuyến với content selector

## Mục tiêu bài học

Trong Sonatype Nexus Repository, **Routing Rules** và **Content Selectors** đều có thể nhắc đến namespace hoặc đường dẫn artifact. Vì cùng nhìn vào path, hai khái niệm này dễ bị dùng nhầm. Chọn sai cơ chế có thể khiến proxy truy cập upstream không cần thiết, package nội bộ bị lộ qua group, hoặc pipeline hợp lệ bị chặn.

Bài thuộc chương **Group và định tuyến** của module vận hành Nexus Repository để quản lý hosted/proxy/group, quyền truy cập và luồng CI/CD. Sau bài học, bạn có thể:

- Phân biệt mục tiêu và luồng xử lý của Routing Rule với Content Selector.
- Xác định Routing Rule được gắn vào proxy repository nào, hoạt động theo request upstream ra sao và dùng chế độ ALLOW/BLOCK thế nào.
- Tạo Content Selector để giới hạn namespace/path, liên kết selector với privilege, role, group hoặc user.
- Hiểu vì sao Content Selector không tự thu hồi các quyền rộng khác; nhận diện nguy cơ group repository cho phép đọc vượt phạm vi mong muốn.
- Thiết kế group/proxy/hosted, quyền publish và policy chống dependency confusion.
- Viết và kiểm thử matcher/CSEL expression trên path thực tế, tránh regex phức tạp và giả định sai về Docker/HA.
- Chẩn đoán 401/403/404 và trường hợp “được tải từ upstream nhưng user không được đọc” hoặc “user được ghi sai namespace”.

> **Bối cảnh phiên bản:** Nội dung hướng đến Nexus Repository 3.x. UI có thể khác giữa Nexus One UI và Classic UI. Routing Rules của Nexus Repository 3 được áp dụng cho **proxy repositories**; không nhầm với automatic/manual routing của Nexus Repository 2. Tên menu, quyền và hỗ trợ format cần đối chiếu phiên bản đang vận hành.

## 1. Một path, hai lớp kiểm soát khác nhau

Xét một request Maven:

~~~text
GET /repository/maven-public/com/acme/payments/billing-sdk/1.4.0/billing-sdk-1.4.0.pom
~~~

Request đi qua các lớp: client xác thực với Nexus; Nexus kiểm tra quyền đọc repository/content; nếu cần lấy nội dung từ proxy, Nexus kiểm tra routing rule của **proxy** trước khi gọi upstream.

Hai câu hỏi khác nhau:

- **Routing Rule:** “Proxy này có được phép hỏi remote cho path này không?”
- **Content Selector:** “Principal này được phép đọc hoặc ghi nội dung path nào trong repository?”

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker / CI"] --> Auth["Nexus xác thực identity"]
    Auth --> Permission{"Repository privilege / selector"}
    Permission -->|Bị từ chối| Deny["401/403 theo ngữ cảnh"]
    Permission -->|Được phép| Repo{"Repository type"}
    Repo -->|Hosted| Hosted["Nexus phục vụ nội dung đã publish"]
    Repo -->|Proxy| Rule{"Routing Rule của proxy"}
    Repo -->|Group| Group["Group resolve member phù hợp"]
    Group --> Member["Hosted hoặc Proxy member"]
    Member --> Rule
    Rule -->|BLOCK| Stop["Không gọi upstream theo path đó"]
    Rule -->|ALLOW| Remote["Gửi request tới remote"]
    Remote --> Cache["Cache nội dung theo proxy policy"]
    Hosted --> Result["Response cho client"]
    Cache --> Result
~~~

Sơ đồ diễn tả logic học tập; thứ tự kiểm tra quyền, group resolution và response cụ thể phụ thuộc request, format và phiên bản. Điểm cốt lõi: **routing rule tác động vào đường remote của proxy; content selector thuộc hệ thống authorization**.

| Tiêu chí | Routing Rule | Content Selector |
|---|---|---|
| Câu hỏi | Proxy có được request remote path này không? | Principal được phép truy cập nội dung path nào? |
| Mục đích | Giới hạn traffic/namespace được lấy từ upstream | Phân vùng quyền đọc/ghi nội dung theo path/namespace |
| Phạm vi | **Proxy repository** | Repository privilege/authorization theo selector |
| Biểu thức | ALLOW/BLOCK và Java regular expression | Search expression theo cú pháp CSEL |
| Liên kết | Rule gắn vào proxy; một rule có thể dùng ở nhiều proxy | Selector → Repository Content Selector privilege → role/group/user |
| Thay thế RBAC? | Không | Không; selector là một phần của privilege model |
| Điều khiển upstream traffic? | **Có** | **Không** |
| Tự bảo đảm artifact an toàn? | Không | Không |

**Không dùng một cơ chế để làm thay cơ chế kia.** BLOCK namespace nội bộ trên Maven Central proxy ngăn proxy hỏi public upstream cho namespace đó. Nhưng nếu user có quyền đọc hosted nội bộ chứa package, họ vẫn có thể đọc package từ hosted. Ngược lại, selector chỉ cấp quyền đọc namespace Payments không tự ngăn proxy hỏi Maven Central về namespace nội bộ.

## 2. Routing Rule: giới hạn request từ proxy tới upstream

### 2.1. Routing Rule giải quyết vấn đề nào?

Khi build yêu cầu dependency qua Nexus proxy, Nexus có thể chuyển request tới remote nếu nội dung chưa cache hoặc cần làm mới theo cache policy. Không phải proxy nào cũng nên truy vấn mọi namespace:

- Maven Central proxy chỉ nên tải namespace public, không nên hỏi upstream cho package do tổ chức sở hữu.
- npm public proxy nên tránh scope nội bộ như @acme.
- Proxy của vendor chỉ cần một số namespace package do vendor phát hành.
- Nhiều proxy có thể dùng chung quy tắc ALLOW/BLOCK đã được review.

Routing Rule lọc **request path trước khi proxy gọi remote**. Nó giảm request không cần thiết, tránh truy vấn namespace không thuộc nguồn và hỗ trợ giảm một số rủi ro dependency confusion.

### 2.2. Hai chế độ: ALLOW và BLOCK

| Mode | Ý nghĩa | Diễn giải |
|---|---|---|
| BLOCK | Path match matcher sẽ bị chặn | Path không match vẫn có thể được phép theo các điều kiện còn lại |
| ALLOW | Path match matcher được phép | Chỉ path match rule được đi qua; path không match bị hạn chế |

Ví dụ:

- **BLOCK** namespace nội bộ trên public proxy: không để proxy public truy vấn package mà công ty tự sở hữu.
- **ALLOW** một số namespace vendor trên proxy đối tác: giới hạn proxy vào tập path cần thiết.

Đọc kỹ nghĩa của mode trước khi viết matcher. Biểu thức đúng cú pháp nhưng chọn sai mode có thể chặn gần như toàn bộ dependency production.

### 2.3. Tạo rule và gắn vào proxy

Theo tài liệu Sonatype hiện hành:

1. Mở **Settings → Routing Rules**.
2. Chọn tạo rule, đặt tên, chọn mode ALLOW hoặc BLOCK.
3. Thêm matcher dạng **Java regular expression**.
4. Dùng phần **Test Path** để kiểm tra path trước khi lưu.
5. Mở **Settings → Repositories**, chọn proxy repository cần kiểm soát.
6. Ở trường **Routing Rule**, chọn rule và lưu proxy.
7. Kiểm thử request qua proxy trực tiếp và qua group chứa proxy đó bằng identity phù hợp.

Theo tài liệu, quyền xem hoặc thay đổi routing rules yêu cầu privilege **nx-all**. Đây là quyền rộng; chỉ cấp cho nhóm quản trị Nexus, không đưa vào service account build.

Một routing rule có thể được gắn vào **nhiều proxy repository**, nhưng mỗi proxy chỉ có thể gắn **một rule** tại một thời điểm theo mô hình Sonatype mô tả. Nếu cần nhiều điều kiện cho cùng proxy, hãy gom matcher vào đúng rule và test toàn bộ tổ hợp.

### 2.4. Ví dụ matcher Maven

Maven path chuyển dấu chấm trong groupId thành dấu slash. Giả sử public Maven proxy không được hỏi upstream cho namespace nội bộ com.acme.internal.

Mode: **BLOCK**

~~~regex
^/com/acme/internal/.*
~~~

| Test path | Kết quả | Diễn giải |
|---|---|---|
| /com/acme/internal/billing/1.2.0/billing-1.2.0.pom | Match | Proxy không hỏi Maven Central |
| /com/acme/payments/billing-sdk/1.4.0/billing-sdk-1.4.0.pom | Không match | Không thuộc namespace bị block |
| /org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom | Không match | Dependency public vẫn được phép |

Dấu slash đầu path quan trọng. Test Path trên UI tự bổ sung leading slash theo tài liệu; khi viết matcher hãy đối chiếu dạng path thật.

### 2.5. Ví dụ matcher npm

Public npm proxy có thể cần tránh scope nội bộ @acme. Path scope có thể được URL-encode theo request thực tế. Đừng giả định tên scope hiển thị luôn giống byte path HTTP.

Ý tưởng matcher:

~~~regex
^/@acme(?:/|%2[fF]).*
~~~

Đây chỉ là ví dụ giải thích trường hợp slash trong scope có thể được biểu diễn/mã hóa; **không dùng production trước khi xác minh path thực tế bằng access log và Test Path**. Thu thập path của request metadata và tarball, rồi tạo matcher hẹp nhất. Một matcher chỉ khớp metadata nhưng không khớp tarball có thể khiến npm view thành công nhưng npm ci thất bại.

### 2.6. Ví dụ matcher proxy vendor

Giả sử Maven proxy trỏ tới remote chỉ phục vụ namespace com.vendor.sdk và com.vendor.api. Có thể dùng ALLOW với các matcher:

~~~regex
^/com/vendor/sdk/.*
^/com/vendor/api/.*
~~~

Kiểm tra cả path hợp lệ và không hợp lệ. Namespace có thể có thư mục con nhiều cấp; matcher phải bao quát path hợp lệ mà không mở rộng sang namespace chưa được duyệt.

### 2.7. Regex có thể gây vấn đề hiệu năng

Matcher Routing Rule là Java regex. Regex phức tạp hoặc backtracking lớn có thể tiêu tốn CPU và trong trường hợp cực đoan gây **Regular Expression Denial of Service (ReDoS)**. Sonatype khuyến nghị dùng Repository Firewall cho các yêu cầu quản lý proxy phức tạp hơn.

Thực hành tốt:

- Dùng neo ^ ở đầu path và pattern cụ thể theo namespace.
- Ưu tiên literal path segment; tránh .* lặp lồng nhau hoặc nhóm backtracking không cần thiết.
- Không viết một regex khổng lồ để thay mọi chính sách nguồn và bảo mật.
- Test path hợp lệ, path gần giống, path được encode và path dài trong staging.
- Review matcher, theo dõi latency và lỗi request sau khi gắn rule.

## 3. Content Selector: giới hạn quyền truy cập theo nội dung

### 3.1. Selector không tự cấp quyền

Content Selector là biểu thức tìm nội dung/path cụ thể trong repository. Để user có quyền, cần chuỗi cấu hình:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
Group / User
~~~

Nếu tạo selector nhưng chưa gắn vào privilege hoặc chưa gán privilege cho role, user không nhận quyền theo selector. Ngược lại, nếu user đã có privilege browse/read rộng trên toàn repository, một selector hẹp **không tự thu hồi** quyền rộng đó.

Quyền hiệu lực là tổng hợp các privilege được gán cho user/group/role. Thêm một selector hẹp vào role không làm quyền đọc toàn repository ở role khác biến mất.

### 3.2. Tạo Content Selector

Theo UI Nexus One:

1. Mở **Settings → Content Selectors**.
2. Chọn **Create selector**.
3. Nhập tên và Search Expression theo cú pháp CSEL.
4. Dùng **Preview** để chọn repository hoặc group repository và xem kết quả; preview chỉ hiển thị tối đa 10 kết quả theo tài liệu nhằm giới hạn tác động hiệu năng.
5. Lưu selector sau khi xác minh kết quả.
6. Mở Security/Privileges, tạo loại **Repository Content Selector**.
7. Chọn repository, selector và action cần thiết (browse, read, add, edit, delete tùy nhu cầu và hỗ trợ).
8. Gán privilege vào custom role rồi gán role cho group/user/service account.
9. Test bằng chính identity đó và các identity khác.

Classic UI có thể đặt Content Selectors tại **Settings → Repository → Content Selectors**. Tên menu và vị trí thao tác thay đổi theo phiên bản.

### 3.3. Cú pháp và thuộc tính path

CSEL thường dùng thuộc tính path với đường dẫn có **leading slash**. Với Maven, có thể dùng thuộc tính format-specific như maven.groupId, maven.artifactId, maven.version khi enhanced support khả dụng.

Ví dụ selector namespace Payments:

~~~text
path =^ "/com/acme/payments/"
~~~

Ý nghĩa: chọn path bắt đầu bằng /com/acme/payments/.

Ví dụ biểu thức Maven:

~~~text
maven.groupId == "com.acme.payments"
~~~

Tùy format/phiên bản, thuộc tính enhanced có thể lọc theo component field thay vì chỉ path. Dùng CSEL reference và Preview trên repository thực để xác nhận expression.

### 3.4. Phân quyền ghi cho namespace của team

Sonatype khuyến nghị dùng Content Selectors để **cấp write access vào namespace của team** trong repository chia sẻ. Ví dụ một Maven hosted chung có thể chứa nhiều groupId nếu mô hình privilege và format đáp ứng yêu cầu.

Một selector minh họa:

~~~text
maven.groupId =^ "com.acme.payments"
~~~

Liên kết selector với Repository Content Selector privilege trên Maven hosted repository; chọn các action cần cho publisher như browse/read/add/edit theo workflow upload. Không cấp delete nếu publisher không cần; quyền xóa release nên có quy trình riêng.

**Cảnh báo:** Publish Maven có thể gửi nhiều asset (POM, JAR, metadata, checksum, sources). Privilege phải cho phép các thao tác cần thiết và cần test bằng đúng Gradle/Maven deploy client. Preview khớp chưa chứng minh upload sẽ thành công.

### 3.5. Đọc private content: ưu tiên repository riêng

Sonatype khuyến nghị **không dùng Content Selector làm cơ chế chính để giới hạn read access** khi mục tiêu là giữ nội dung riêng tư. Nên:

- Đưa private package vào **hosted repository riêng**.
- Chỉ cấp privilege đọc repository đó cho role/group/user được phép.
- Giữ public group chung không chứa private hosted hoặc không mở quyền tới private content.
- Nếu group có private member, audit quyền group và privilege trên các member liên quan.

Lý do: selector không thu hồi privilege rộng khác; group repository có thể cho phép truy cập content mà người quản trị tưởng đã bị giới hạn theo member. Tách private repository giúp ranh giới đọc dễ kiểm chứng hơn.

## 4. Group repository làm thay đổi bề mặt quyền

### 4.1. Group là endpoint tổng hợp

Một Maven group có thể gồm:

~~~text
maven-company (group)
├── maven-internal-releases (hosted)
├── maven-snapshots (hosted)
└── maven-central-proxy (proxy)
~~~

Client chỉ cần URL đọc của group. Khi cấp quyền đọc group, người dùng có thể tiêu thụ nội dung từ các member mà group phục vụ theo cấu hình. Do đó **quyền ở group không thể suy luận chỉ bằng cách xem privilege trên một member**.

Ví dụ sai lầm:

- Platform tạo maven-company gồm private hosted và public proxy.
- Analytics được dự định chỉ đọc proxy.
- Một role khác lại cấp read trên toàn group maven-company.
- Analytics có thể đọc private hosted qua group dù người quản trị chỉ nghĩ họ có quyền đọc proxy.

Quyền hiệu lực phụ thuộc tất cả role/privilege gán cho user, group và anonymous identity. Cần kiểm tra effective permissions.

### 4.2. Mô hình đề xuất

| Nhu cầu | Thiết kế nên xem xét |
|---|---|
| Mọi team được đọc dependency public | Group public chỉ chứa proxy/member đã duyệt |
| Chỉ Payments đọc private package | Hosted riêng, role read chỉ cho Payments |
| Nhiều team publish trong mono-hosted | Content Selector privilege giới hạn namespace ghi sau khi test format |
| Team chỉ đọc một số upstream vendor | Proxy riêng có Routing Rule ALLOW theo namespace vendor |
| Private release qua endpoint group | Group riêng có member private và read chỉ cho consumer được duyệt |

~~~mermaid
flowchart LR
    PublicProxy["maven-central-proxy"] --> PublicGroup["maven-public group"]
    PublicGroup --> Analytics["Analytics: read public"]
    PublicGroup --> Platform["Platform CI: read public"]
    PrivateHosted["maven-payments-private hosted"] --> PrivateGroup["maven-payments-read group"]
    PrivateGroup --> Payments["Payments: read private"]
    ReleaseCI["Payments release CI"] -->|"Publish only"| PrivateHosted
~~~

Tách private group và public group giúp quyền dễ rà soát. Tuy nhiên cần bảo đảm user Payments không có thêm anonymous/default/global privilege làm policy khác dự kiến; test cả identity thực tế, không chỉ một role.

## 5. Routing Rule và Content Selector phối hợp

### 5.1. Tình huống chống dependency confusion

Tổ chức sở hữu namespace com.acme.internal, đồng thời dùng Maven Central proxy lấy package public.

**Mục tiêu A — public proxy không tìm package nội bộ trên upstream**

Tạo Routing Rule BLOCK cho path namespace nội bộ và gắn vào maven-central-proxy:

~~~regex
^/com/acme/internal/.*
~~~

**Mục tiêu B — chỉ Payments CI được publish namespace của họ**

Tạo CSEL theo Maven groupId:

~~~text
maven.groupId =^ "com.acme.internal.payments"
~~~

Liên kết selector với Repository Content Selector privilege trên maven-payments-hosted; gán privilege vào payments-publisher role và role cho service account release CI Payments.

**Mục tiêu C — team khác không đọc private package**

Đưa package private vào hosted riêng; không đưa hosted này vào maven-public. Chỉ cấp read ở repository/private group cho consumer được duyệt. Không trông cậy selector hẹp để xóa bỏ quyền group rộng.

~~~mermaid
flowchart TD
    PubCI["Payments protected release CI"] -->|"Selector privilege: write namespace"| Hosted["maven-payments-hosted"]
    Consumer["Approved Payments consumer"] -->|"Read private group"| PrivateGroup["maven-payments-read"]
    Hosted --> PrivateGroup
    GeneralCI["General CI"] --> PublicGroup["maven-public group"]
    PublicGroup --> PublicProxy["maven-central-proxy"]
    PublicProxy --> Route{"Routing Rule BLOCK internal namespace"}
    Route -->|Path com/acme/internal| Deny["Không truy cập Maven Central"]
    Route -->|Namespace public| Central["Maven Central"]
~~~

Trong mô hình:

- Routing Rule không quyết định Payments CI được ghi hosted; privilege/role quyết định.
- Content Selector không quyết định public proxy được gọi Maven Central; Routing Rule làm việc đó.
- Tách private repository/group là ranh giới đọc quan trọng.
- Namespace nội bộ không được lấy từ public proxy; consumer được duyệt mới đọc private hosted.

**Routing Rule không phải malware scanner, license policy hay CVE scanner.** Nếu cần chặn dependency theo risk/license, dùng giải pháp policy/supply-chain phù hợp như Repository Firewall/IQ theo edition và cấu hình, không biến regex path thành bộ phân tích chất lượng package.

## 6. Content Selectors theo format: điểm cần thận trọng

Content Selector hỗ trợ nhiều format nhưng có hai mức:

- **Enhanced support:** có thuộc tính format-specific để lọc component.
- **Basic support:** chỉ lọc theo format và path.

Theo tài liệu Sonatype hiện hành, Enhanced support gồm Maven, NuGet, Terraform và Swift; Basic support gồm Cargo, Helm, Docker, npm, Raw, Go, Composer và RubyGems. Danh sách thay đổi theo phiên bản; kiểm tra Content Selector Reference của bản triển khai.

| Format | Thuộc tính/kiểu lọc cần xem | Hệ quả |
|---|---|---|
| Maven | maven.groupId, maven.artifactId, maven.version, path | Có thể lọc namespace/version chi tiết |
| npm | Chủ yếu path, format (basic) | Phải hiểu URL encoding của scope |
| Docker | Chủ yếu path, format (basic), có lưu ý riêng | Manifest/tag/path có cấu trúc đặc biệt |
| Helm | path, format (basic) | Không suy thuộc tính chart như Maven |
| Raw | path, format (basic) | Cần quy ước path nội bộ |

### 6.1. Docker cần kiểm thử riêng

Docker registry protocol có manifest, tag, blob và endpoint khác URL Maven thông thường. Content Selector chỉ match path image tag chưa chắc bao phủ mọi request manifest/layer hoặc upload cần thiết.

Trước khi bật selector Docker:

1. Xác định endpoint/connector Docker mà client thực sự gọi.
2. Dùng access log để thu thập path cho pull và push.
3. Dùng selector Preview nếu có và thử cả manifest/layer/push.
4. Xác nhận role consumer và publisher không có privilege rộng khác.
5. Test image theo tag và digest ở repository staging.

Không copy selector Maven rồi thay tên namespace để dùng cho Docker.

### 6.2. Regex và triển khai HA/PostgreSQL

Với triển khai PostgreSQL/HA, Sonatype khuyến nghị tránh regex phức tạp trong Content Selectors nếu có thể. UI có thể xác thực theo Java regex, nhưng distributed search/PostgreSQL có ràng buộc về biểu thức và chi phí thực thi. Regex kém hiệu quả có thể ảnh hưởng hiệu năng.

Ưu tiên toán tử đơn giản:

~~~text
path =^ "/com/acme/payments/"
~~~

Tránh regex âm tính phức tạp chỉ để mô tả “mọi thứ trừ một namespace”. Cấp quyền theo hướng **chỉ cấp những gì cần** và đặt private content ở repository riêng thường dễ vận hành hơn.

## 7. CSEL và Routing Rule: hai ngôn ngữ khác nhau

| Nội dung | Routing Rule matcher | Content Selector expression |
|---|---|---|
| Ngôn ngữ | Java regular expression | CSEL |
| Mục tiêu | Match request path remote | Search/filter repository content cho privilege |
| Ví dụ | ^/com/acme/internal/.* | path =^ "/com/acme/internal/" |
| Dữ liệu so khớp | Request path của proxy | Thuộc tính content/component: path và format-specific fields |
| Nơi kiểm thử | Test Path trong Routing Rules | Preview trong Content Selectors |
| Hậu quả match | Cho phép/chặn proxy request theo mode | Content khớp được privilege cho phép theo action |
| Gán vào | Proxy repository | Repository Content Selector privilege → role/user/group |

Không lấy cú pháp regex của Routing Rule dán vào CSEL. Cũng không lấy CSEL path expression làm matcher Routing Rule. Hai editor có thể cùng hiện chữ “expression” nhưng semantics khác nhau.

### 7.1. Ví dụ song song

**Routing Rule — BLOCK trên proxy:**

~~~regex
^/org/acme/internal/.*
~~~

Ý nghĩa: proxy không fetch request path thuộc namespace đó từ upstream.

**Content Selector — chọn namespace:**

~~~text
path =^ "/org/acme/internal/"
~~~

Ý nghĩa: biểu thức chọn content có path bắt đầu bằng namespace đó. User chỉ nhận quyền nếu selector được gắn vào privilege/role với action tương ứng, repository cụ thể và không có privilege rộng hơn.

## 8. Kiểm thử trước khi triển khai

### 8.1. Routing Rule test matrix

| Path | Expected | Kiểm tra |
|---|---|---|
| /com/acme/internal/payments/1.0/payments-1.0.pom | BLOCK trên public proxy | Namespace nội bộ không lên upstream |
| /com/acme/public/client/1.0/client-1.0.pom | ALLOW | Public dependency vẫn fetch |
| /org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom | ALLOW | Dependency Maven Central phổ biến |
| /com/acme/internalX/tool/1.0/tool-1.0.pom | Theo boundary đã định | Không block nhầm prefix gần giống |

Sử dụng Test Path trên UI, sau đó thử download qua proxy thật. Path pass trong editor chưa chứng minh upstream/network/permission hoạt động.

### 8.2. Content Selector permission test matrix

Tạo các danh tính:

- payments-publisher: được ghi namespace Payments.
- analytics-reader: chỉ đọc dependency public được phép.
- payments-consumer: đọc private package đã duyệt.
- platform-admin: quản trị repository theo change policy.

| Thử nghiệm | Identity | Expected |
|---|---|---|
| Browse/read release Payments | payments-consumer | ALLOW |
| Publish dưới namespace Payments | payments-publisher | ALLOW theo actions cần |
| Publish dưới namespace Analytics | payments-publisher | DENY |
| Đọc private Payments qua public group | analytics-reader | DENY |
| Đọc package public | analytics-reader | ALLOW |
| Sửa routing rule | payments-publisher | DENY |
| Đọc/cấu hình repository quản trị | platform-admin | Theo privilege vận hành |

Test quyền hiệu lực với nhiều role, không chỉ selector một mình. Nếu analytics-reader có anonymous/default/global privilege đọc rộng, selector hẹp không bảo đảm private package được giữ kín.

### 8.3. Kiểm thử với client thật

~~~bash
# Maven - đọc dependency qua group; settings dùng identity thử nghiệm
mvn -B -ntp -s settings.xml dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -Dtransitive=false

# npm - đọc metadata qua Nexus registry
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.org/repository/npm-public/
~~~

Đây là lệnh kiểm thử đọc. Maven settings và npm auth phải được cấp qua secret store; không chạy publish/delete production khi chưa có change approval. Với Docker, dùng docker pull trên image test, sau đó thử image/digest mà policy cần chặn.

## 9. API và quản trị bằng cấu hình

Nexus REST API Reference có các nhóm endpoint:

| Nhóm API | Hành động tiêu biểu | Mục đích |
|---|---|---|
| Routing rules | GET/POST/PUT/DELETE resource v1/routing-rules | Liệt kê/tạo/sửa/xóa rule |
| Content selectors | GET/POST/PUT/DELETE resource v1/security/content-selectors | Quản lý selector |
| Privileges | Endpoint repository content selector privilege | Kết nối selector với repository/action |
| Roles/users | Security API tương ứng | Gán privilege cho role và identity |

**Lưu ý về API path:** Base path và phiên bản API có thể hiển thị khác giữa tài liệu và bản cài. API Reference hiện hành liệt kê resource routing-rules và security/content-selectors; hãy mở **API docs của instance** hoặc tài liệu đúng phiên bản để lấy path/schema chính xác trước khi script. Không copy endpoint chưa xác minh vào automation production.

Một workflow Infrastructure as Code nên:

1. Lưu matcher/CSEL và ý nghĩa policy trong Git.
2. Review thay đổi path/namespace với owner và Security.
3. Validate bằng Test Path/Preview trên staging.
4. Apply bằng service account quản trị giới hạn và audit.
5. Chạy auth/routing test matrix bằng service account consumer/publisher.
6. Theo dõi 401/403/404, proxy request và CI failures sau triển khai.
7. Có cấu hình rollback và người chịu trách nhiệm.

Không cho CI build thông thường quyền nx-all hoặc quyền tạo/xóa routing rule, selector, privilege và role.

## 10. Quy trình thiết kế: từ yêu cầu tới policy

1. **Liệt kê nguồn và namespace:** hosted nội bộ theo team, proxy public/partner, group endpoint dự án đang dùng.
2. **Xác định người tiêu thụ:** ai cần đọc package nào; ai được publish; nguồn ngoài nào được phép.
3. **Tách câu hỏi kiểm soát:** request nào không được đi tới upstream (Routing Rule); user nào được đọc/ghi content nào (Content Selector/privilege).
4. **Thiết kế private boundary:** private artifacts cần bảo mật đọc nên để hosted riêng; tránh đưa vào public group.
5. **Tạo rule/selectors nhỏ:** matcher neo theo namespace; CSEL dùng path/format attribute phù hợp.
6. **Test path và quyền hiệu lực:** Test Path, Preview, client thật và từng identity.
7. **Triển khai theo change:** ghi owner, impact, thời gian, rollback, metrics.
8. **Audit định kỳ:** rà role/privilege rộng, anonymous/default roles, group members, proxy rule và repository không còn owner.

| Yêu cầu | Cơ chế phù hợp đầu tiên |
|---|---|
| Chặn Maven Central proxy hỏi namespace nội bộ | Routing Rule BLOCK trên proxy |
| Chỉ lấy hai namespace từ proxy đối tác | Routing Rule ALLOW trên proxy |
| Chỉ Payments CI ghi com.acme.mobile | Content Selector → privilege → role |
| Chỉ Finance đọc package bí mật | Hosted/private group riêng, read privilege giới hạn |
| Ngăn runner truy cập registry công cộng trực tiếp | Network egress/proxy policy + client config |
| Chặn component malware/license risk | Repository Firewall/IQ hoặc policy scanner phù hợp |
| Không lộ artifact qua group | Thiết kế group/member và read privilege riêng |

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Artifact public không tải qua proxy | BLOCK match nhầm hoặc ALLOW không match | Test Path bằng URL path thật, kiểm tra mode và rule gắn đúng proxy |
| Artifact nội bộ vẫn được fetch từ public proxy | Rule chưa gắn, matcher sai, group gọi proxy khác hoặc path khác | Kiểm tra member proxy thực, logs và path encoding |
| Selector Preview đúng nhưng publisher 403 | Selector chưa gắn privilege, thiếu action hoặc role chưa gán | Kiểm tra selector → privilege → role → user, thử client |
| User đọc private dù selector không match | Có privilege rộng khác trên group/member, anonymous/default role | Audit effective permissions; tách private hosted/group |
| Group trả artifact nhưng member riêng bị từ chối | User có quyền group rộng | Kiểm tra quyền group và member; không suy quyền từ một màn hình |
| npm package nội bộ không resolve | Scope/path encoding hoặc matcher chỉ khớp metadata/tarball một phần | Thu path thật, test metadata và tarball |
| Docker pull được manifest nhưng thiếu layer | Connector/selector/path mismatch, blob/permission hoặc upstream | Kiểm tra manifest, blob paths, auth và log |
| Regex gây latency | Matcher/CSEL phức tạp hoặc backtracking | Đơn giản hóa pattern, đo trên staging |
| Rule không hiệu lực với hosted | Đang thử hosted thay vì proxy | Xác định proxy member thực; rule chỉ áp dụng proxy |
| API tạo selector lỗi | Sai API schema/path hoặc privilege | Đối chiếu API docs đúng phiên bản |

### Tình huống A — Routing Rule chặn package mà Content Selector cho phép

Maven client có quyền đọc namespace Payments trên hosted. Nhưng nó resolve qua maven-central-proxy, nơi Routing Rule BLOCK namespace com.acme. Request qua proxy bị chặn. **Content Selector không thể ghi đè Routing Rule** vì selector chỉ cấp quyền trong authorization model.

Cách xử lý: kiểm tra nguồn nội bộ có hosted đúng không; bảo đảm group consumer chứa hosted cần thiết; hoặc điều chỉnh routing policy public proxy theo chủ đích. Không mở public upstream cho namespace nội bộ để chữa group thiếu member.

### Tình huống B — Selector cấp read nhưng user vẫn đọc toàn bộ

Role A có Repository Content Selector privilege chỉ cho namespace Payments. Nhưng user đồng thời thuộc group B được gán privilege browse/read toàn bộ maven-company. Selector hẹp không thu hồi quyền role B. Bỏ quyền rộng không phù hợp, đánh giá effective permissions và tách private repository khi cần.

### Tình huống C — Team ghi được namespace ngoài phạm vi

payments-publisher có selector quá rộng, ví dụ prefix /com/acme/pay. Nó có thể match cả /com/acme/payroll/. Dùng boundary có dấu slash rõ, Preview path gần giống, test namespace cho phép/từ chối và chỉ cấp action tối thiểu.

### Tình huống D — Rule hoạt động trên proxy riêng nhưng group vẫn trả package

Group chứa hosted nội bộ và proxy. Routing Rule chặn proxy fetch namespace nội bộ, nhưng hosted đã có package đó nên group vẫn có thể phục vụ content từ hosted. Đây có thể là hành vi đúng. Nếu policy muốn consumer chỉ đọc một nguồn, thiết kế group/member và privilege tương ứng thay vì kỳ vọng Routing Rule xóa nội dung hosted.

## 12. Bài tập thực hành

### Bài 1 — Chặn namespace nội bộ trên proxy public

Công ty sử dụng:

- maven-central-proxy → Maven Central.
- maven-internal-hosted → package nội bộ.
- maven-public → group gồm hai repo.
- Namespace nội bộ: com.acme.internal.

Yêu cầu:

1. Tạo Routing Rule BLOCK cho namespace nội bộ và gắn vào proxy Maven Central.
2. Viết ít nhất bốn Test Path: package nội bộ, package public hợp lệ, prefix gần giống và path sai.
3. Publish package test vào hosted, đọc qua group để chứng minh rule không chặn đường hosted.
4. Chứng minh request namespace nội bộ không được gửi tới Maven Central.
5. Ghi nhận kết quả trên staging trước production.

**Kết quả mong đợi:** public proxy không hỏi upstream cho namespace nội bộ; hosted vẫn phục vụ package đã publish theo quyền đọc.

### Bài 2 — Chỉ cho Payments publish namespace của họ

Một Maven hosted dùng chung có namespace com.acme.payments và com.acme.analytics. Mỗi team có CI service account riêng.

Yêu cầu:

1. Tạo CSEL cho maven.groupId bắt đầu bằng com.acme.payments.
2. Tạo Repository Content Selector privilege trên hosted với action cần thiết.
3. Gán vào payments-publisher; không cấp delete nếu không cần.
4. Thử publish namespace Payments (thành công) và Analytics (bị từ chối).
5. Audit privilege rộng khác trên service account.

### Bài 3 — Giữ private package khỏi Analytics

Analytics được đọc Maven Central và thư viện shared nhưng không được đọc private Payments. Hosted private đang nằm trong group chung.

Yêu cầu:

1. Xác định vì sao selector hẹp không thu hồi group read privilege rộng.
2. Thiết kế maven-public và maven-payments-private-read với member phù hợp.
3. Cấp Analytics chỉ read public/shared; Payments read private.
4. Test HTTP GET cùng tọa độ bằng hai identity.
5. Kiểm tra anonymous/default role không mở rộng quyền.

### Bài 4 — Chọn đúng công cụ

Với mỗi yêu cầu sau, chọn Routing Rule, Content Selector, RBAC/repository separation hay network policy và giải thích:

- Không hỏi public remote cho namespace nội bộ.
- Chỉ CI release ghi com.acme.mobile.
- Chỉ Finance đọc package bí mật.
- Chặn runner truy cập registry công cộng trực tiếp.
- Chặn component có CVE nghiêm trọng.
- Không cho proxy vendor tải ngoài danh sách package đã duyệt.

## 13. Checklist nghiệm thu

- [ ] Xác định repository hosted/proxy/group và member xử lý request thực tế.
- [ ] Routing Rule chỉ gắn vào proxy; mode ALLOW/BLOCK đúng mục tiêu.
- [ ] Matcher là Java regex đúng path có leading slash; Test Path có case dương/âm và prefix gần giống.
- [ ] Rule không dùng regex phức tạp; đã review hiệu năng và rủi ro.
- [ ] Content Selector dùng CSEL đúng thuộc tính format/path; Preview trên repository thật.
- [ ] Selector được gắn vào Repository Content Selector privilege, role, group/user đúng chuỗi.
- [ ] Action được cấp tối thiểu; CI read/publish/delete tách identity và quyền.
- [ ] Audit effective permissions, anonymous/default role và privilege group rộng.
- [ ] Private read content ở hosted/private group riêng khi cần ranh giới bảo mật.
- [ ] Test group và member trực tiếp; hiểu hosted có thể phục vụ content dù proxy rule block.
- [ ] npm scope/path encoding và Docker manifest/layer được test bằng client thật.
- [ ] Với HA/PostgreSQL, hạn chế regex Content Selector và kiểm tra performance.
- [ ] API/automation dùng schema đúng phiên bản Nexus, có review/audit/rollback.
- [ ] Network egress không cho CI bypass Nexus khi policy yêu cầu.
- [ ] Có owner, change record, metrics và runbook cho 401/403/404.

## Tài liệu tham khảo chính thức

- [Sonatype — Routing Rules](https://help.sonatype.com/en/routing-rules.html): mode ALLOW/BLOCK, Java regex, gắn rule vào proxy, Test Path và khác biệt với Nexus Repository 2.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): CSEL, selector → privilege, Preview, hỗ trợ format và best practices read/write.
- [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC, privilege, role, user/group và Content Selector.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxy, cache, routing rules và dependency confusion.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): anonymous privilege, selector phức tạp và nguyên tắc cấp quyền.
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API cho routing rules, content selectors và security privileges.
- [Sonatype Support — Private repositories in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/24581189750035-How-to-create-private-repositories-in-Nexus-Repository-3): hosted/group và quyền đọc nội dung riêng.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group và hoạt động proxy cache.
