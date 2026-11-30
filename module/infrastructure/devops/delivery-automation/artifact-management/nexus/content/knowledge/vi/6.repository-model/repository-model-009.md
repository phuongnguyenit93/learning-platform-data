# Tránh tạo quá nhiều kho mà không có ranh giới quản trị rõ ràng

## 1. Mục tiêu: quản lý repository theo trách nhiệm, không theo số lượng dự án

Trong một hệ thống Sonatype Nexus Repository phục vụ Maven, npm, Docker và CI/CD, các nhóm thường đề nghị tạo thêm repository khi xuất hiện dự án mới, pipeline mới, nhánh mới hoặc môi trường mới. Ban đầu, mỗi kho riêng có vẻ đơn giản. Nhưng sau một thời gian, quản trị viên khó trả lời: **ai chịu trách nhiệm, ai được publish, ai được đọc, chính sách lưu giữ nào đang áp dụng và kho nào còn được sử dụng?**

Bài học thuộc chương **Mô hình repository** này hướng dẫn cách thiết kế số lượng repository vừa đủ, với ranh giới quản trị có thể giải thích và kiểm chứng. Mục tiêu không phải đạt một con số repo thấp nhất bằng mọi giá. Mục tiêu là **mỗi repository có một lý do tồn tại và một chủ sở hữu rõ ràng**.

Sau bài học, bạn có thể:

- Phân biệt ranh giới **repository**, **namespace/package**, **quyền truy cập**, **chính sách phát hành**, **retention** và **blob store**.
- Quyết định khi nào tái sử dụng hosted/proxy/group, khi nào dùng content selector, và khi nào cần tạo hosted hoặc group mới.
- Thiết kế topology hợp lý cho Maven, npm và Docker thay vì một repository cho từng dự án.
- Phát hiện repository/proxy bị trùng, group chồng chéo, cấu hình CI khó bảo trì hoặc kho không có người chịu trách nhiệm.
- Xây dựng quy trình yêu cầu, phê duyệt, kiểm kê, ngừng sử dụng và hợp nhất repo có kiểm soát.

> **Nguyên tắc trung tâm:** Tạo repository khi cần **ranh giới vận hành và quản trị khác biệt có thể chứng minh**. Tên nhóm, tên dịch vụ hoặc tên nhánh chỉ là metadata của tổ chức và package, chưa tự nó tạo ra nhu cầu có repository riêng.

## 2. Hiểu đúng các tầng phân chia trong Nexus Repository

Một repository không tương đương một thư mục tùy ý. Nexus hỗ trợ các **format**, **type** và **chính sách** ảnh hưởng trực tiếp đến cách client resolve/publish artifact.

| Tầng phân chia | Chức năng | Ví dụ | Có nhất thiết cần repo mới? |
|---|---|---|---|
| **Format** | Quy định giao thức, tên package, metadata, lệnh client | Maven2, npm, Docker/OCI | Thường cần repository tương ứng đúng format; group không gộp lẫn format tùy ý |
| **Type** | Xác định hướng luồng artifact | hosted, proxy, group | Cần phân biệt hosted cho publish, proxy cho upstream, group cho endpoint đọc |
| **Repository** | Ranh giới cấu hình type/format, URL, chính sách, membership, quyền | `maven-releases`, `npm-central-proxy` | Chỉ tạo khi ranh giới khác biệt thực sự |
| **Namespace/package/image path** | Phân biệt artifact thuộc dự án hay nhóm nào trong cùng repo | `com.acme.payments`; `@acme/payments`; `team/payments` | Thường **không** cần repo mới |
| **Role/privilege/content selector** | Giới hạn người dùng, thao tác hoặc vùng nội dung | Team A chỉ được publish dưới namespace của mình | Thường tái sử dụng repo, nhưng cần kiểm thử phạm vi quyền |
| **Group repository** | Gom các repo cùng format để client truy cập qua một URL | `maven-public`, `npm-all` | Tạo khi nhóm consumer cần tập nguồn khác nhau |
| **Blob store** | Nơi lưu bytes và dữ liệu liên quan tới artifact | Filesystem, object storage hỗ trợ | **Không** tạo blob store riêng cho từng repository theo mặc định |

Ví dụ, hai dự án Java có tọa độ Maven `com.acme.billing:api:1.2.0` và `com.acme.inventory:api:3.1.0` có thể **cùng publish vào `maven-releases`** nhưng vẫn phân biệt chính xác bằng `groupId/artifactId/version`.

Với npm, `@acme/billing` và `@acme/inventory` là hai package trong cùng registry. Với Docker, `registry.example.org/team-a/billing:1.2.0` và `registry.example.org/team-b/inventory:3.1.0` là hai image path có thể cùng nằm trong một Docker hosted repository nếu quy tắc quyền và retention cho phép.

### 2.1. Hosted, proxy và group giải quyết các vấn đề khác nhau

~~~mermaid
flowchart LR
  DEV["Developer / CI (download)"] --> G["Group: maven-public"]
  G --> HR["Hosted: maven-releases"]
  G --> HS["Hosted: maven-snapshots"]
  G --> PX["Proxy: maven-central-proxy"]
  PX --> U["Maven Central (upstream)"]
  CI["CI publisher"] --> HR
  CI --> HS
~~~

- **Hosted** giữ artifact tổ chức tự phát hành. Ví dụ Maven có thể tách `releases` và `snapshots` để áp dụng quy tắc version/redeploy và retention khác nhau.
- **Proxy** trỏ tới một upstream và cache nội dung để người dùng không cần truy cập trực tiếp registry công cộng. Một proxy có thể phục vụ **nhiều group/đội**.
- **Group** cung cấp URL đọc tổng hợp. Thứ tự member quan trọng: Nexus tra cứu theo thứ tự và có thể chọn artifact từ member xuất hiện trước. Với Maven, thường đặt **local hosted trước external proxy**.

**Không publish vào group hoặc proxy.** Pipeline phát hành phải chỉ định đúng **hosted repository**. Còn developer hoặc CI khi tải dependency thường sử dụng URL group để giảm số điểm cấu hình.

### 2.2. Những thứ KHÔNG phải repository

Không nên tạo mới một repository chỉ để có:

- Một namespace `com.acme.foo` khác trong cùng Maven release repository.
- Một dự án npm có scope `@acme` hoặc package mới.
- Một microservice Docker với path `team/service` và tag theo version.
- Một branch Git `feature/*` hoặc một lần chạy pipeline.
- Một nhóm developer muốn URL riêng nhưng thực chất dùng **cùng nguồn dependency, quyền và policy** với nhóm khác.
- Một blob store mới cho mỗi repository; blob store là ranh giới lưu trữ có bài toán hiệu năng và backup riêng.

Nếu cần cách ly **đọc dữ liệu mật**, yêu cầu pháp lý, upstream khác, chính sách lưu giữ khác hoặc giới hạn xuất bản khác biệt, kho riêng có thể là quyết định chính xác. Không áp dụng nguyên tắc gộp bằng mọi giá.

## 3. Hậu quả của việc tạo repository tràn lan

Giả sử công ty có 12 đội Java, mỗi đội tự tạo `<team>-releases`, `<team>-snapshots`, `<team>-central-proxy` và `<team>-public`. Khi đó chỉ riêng Maven đã có **48 repository**. Nhiều proxy cùng trỏ về Maven Central, còn group lặp lại gần như giống nhau.

Về mặt vận hành, số repository lớn chưa chắc gây lỗi ngay. Vấn đề là **độ phức tạp tăng tuyến tính theo cấu hình, còn quan hệ giữa các cấu hình có thể phức tạp hơn**:

| Hiện tượng | Nguyên nhân | Tác động thực tế |
|---|---|---|
| Proxy tới cùng một upstream bị nhân bản | Mỗi team tự tạo `maven-central-proxy` | Cache phân tán, khó chỉnh TLS/credential và routing rule nhất quán |
| Group dài, nhiều member không cần thiết | Dùng một group khổng lồ cho mọi team | Resolve chậm hơn, khó xác định artifact đến từ nguồn nào |
| Trùng tọa độ package ở nhiều hosted | Không có quy tắc namespace và thứ tự member | Group có thể lấy phiên bản từ nguồn không mong muốn |
| Tài khoản CI có quyền rộng | Mỗi pipeline được cấp `*` cho tiện | Tăng rủi ro ghi đè, xóa hoặc đọc dữ liệu ngoài phạm vi |
| Cleanup policy mỗi kho một kiểu | Không có chuẩn retention/snapshot | Release còn cần bị xóa hoặc artifact hết hạn tồn tại quá lâu |
| Repo không có người sở hữu | Dự án kết thúc nhưng repo vẫn hoạt động | Không biết có thể ngừng, archive hay xoá |
| Blob store chia nhỏ theo mỗi repo | Nhầm ranh giới storage với repository | Tăng overhead quản lý, cleanup/indexing/backup |
| CI cấu hình nhiều URL | Không có endpoint download chuẩn | Đổi upstream hoặc migrate Nexus phải sửa rất nhiều pipeline |
| Tài liệu và audit không theo kịp | Không có quy trình tạo, thay đổi, ngừng repo | Khó kiểm soát compliance, quyền và provenance |

Sonatype khuyến nghị **tránh duplicate proxy tới cùng URL**, **tái sử dụng proxy** trong các group phù hợp, **giữ group gọn** và đặt local hosted trước proxy. Đây là những tối ưu theo mô hình Nexus, không chỉ là quy ước đặt tên.

## 4. Khung quyết định: có thật sự cần tạo repository mới?

Khi có yêu cầu `“team tôi cần kho riêng”`, cần đánh giá **ranh giới** thay vì suy từ tên team.

### 4.1. Sáu câu hỏi bắt buộc trước khi phê duyệt

| Câu hỏi | Có thể dùng repo hiện tại khi... | Có lý do tạo repo mới khi... |
|---|---|---|
| **1. Format/type có khác?** | Cùng Maven hosted release, cùng npm hosted hoặc Docker hosted | Cần format/type khác vì giao thức và hướng luồng khác |
| **2. Ai được đọc, ai được ghi?** | Cùng phạm vi đọc; quyền ghi có thể phân theo namespace bằng privilege phù hợp | Cần tách dữ liệu mật hoặc tenant để không thể đọc chéo |
| **3. Nguồn upstream và mức tin cậy có khác?** | Cùng registry công cộng và routing policy | Upstream nội bộ/đối tác riêng; chính sách supply-chain khác |
| **4. Quy tắc phát hành có khác?** | Cùng immutable/redeploy và version convention | Một bên cho phép snapshot ghi lại, bên kia cấm redeploy release |
| **5. Retention/backup/SLA có khác?** | Cùng chính sách giữ, cleanup, yêu cầu khôi phục | Có giới hạn pháp lý, lưu lâu hơn, vùng lưu trữ hoặc mục tiêu DR riêng |
| **6. Ownership và vận hành có rõ?** | Chủ sở hữu, hỗ trợ sự cố và chi phí nằm cùng nhóm quản trị | Có chủ sở hữu riêng với trách nhiệm và quy trình phê duyệt tách biệt |

**Một thay đổi hợp lệ phải mô tả điểm khác biệt có thể kiểm thử**: ví dụ “image của bộ phận tài chính chỉ tài khoản đã được cấp vai trò cụ thể mới được đọc”. Mệnh đề “team A thích có một URL riêng” thường chưa đủ.

Không phải yêu cầu nào cũng nên giải quyết bằng content selector. Sonatype khuyến nghị dùng **content selector chủ yếu để cấp quyền ghi theo namespace**, còn **hạn chế đọc dữ liệu mật** thì nên dùng hosted riêng với quyền đọc rõ ràng. Quan trọng hơn, privilege trong Nexus **cộng dồn**: một role rộng có thể làm mất ý nghĩa của selector hạn chế.

### 4.2. Cây quyết định đề xuất

~~~mermaid
flowchart TD
  A["Có yêu cầu repository mới"] --> B{"Format hoặc type khác?"}
  B -->|Có| C["Tạo repo phù hợp format/type"]
  B -->|Không| D{"Có ranh giới đọc bí mật / tuân thủ / tenant?"}
  D -->|Có| E["Xét hosted riêng và group giới hạn"]
  D -->|Không| F{"Upstream, publish, retention hoặc SLA khác?"}
  F -->|Có| G["Xét repo riêng hoặc group riêng có kiểm chứng"]
  F -->|Không| H{"Cần kiểm soát ghi theo namespace?"}
  H -->|Có| I["Dùng content selector + role có phạm vi"]
  H -->|Không| J["Tái sử dụng repo/group hiện có"]
  C --> K["Gán owner, quyền, retention, backup, review date"]
  E --> K
  G --> K
  I --> K
  J --> K
~~~

Cây này là **quy trình quản trị gợi ý**, không phải thuật toán tự động tạo repository. Mọi nhánh tạo mới đều phải xác định impact tới client, secret, upstream, group, storage và backup.

## 5. Mô hình chuẩn cho nhóm sử dụng Maven, npm và Docker

Ví dụ tổ chức có nhiều dịch vụ Java/Node.js, Docker image được triển khai qua CI/CD. Một **điểm xuất phát** dễ quản trị:

| Format | Repository | Type | Mục đích |
|---|---|---|---|
| Maven2 | `maven-releases` | Hosted | Thư viện nội bộ release, ưu tiên immutable |
| Maven2 | `maven-snapshots` | Hosted | Snapshot phục vụ phát triển, giữ ngắn hơn |
| Maven2 | `maven-central-proxy` | Proxy | Cache Maven Central |
| Maven2 | `maven-public` | Group | Endpoint đọc chung: hosted trước proxy |
| npm | `npm-hosted` | Hosted | Package nội bộ `@company/*` |
| npm | `npmjs-proxy` | Proxy | Cache registry npm công cộng |
| npm | `npm-all` | Group | Endpoint đọc chung cho ứng dụng Node.js |
| Docker | `docker-hosted` | Hosted | Image do CI build và phát hành |
| Docker | `dockerhub-proxy` | Proxy | Cache image từ registry bên ngoài theo cấu hình |
| Docker | `docker-all` | Group | Endpoint pull chung nếu format/version/cách kết nối hỗ trợ và đã kiểm thử |

Đây là **ví dụ 10 repository cho ba hệ sinh thái**, không phải công thức bắt buộc. Với tổ chức chỉ dùng Maven, có thể bắt đầu bằng bốn repo Maven. Với dữ liệu nhạy cảm, hai đơn vị có quy định riêng, môi trường mạng tách biệt hoặc policy bảo mật khác, số repo cần nhiều hơn.

### 5.1. Một bản thiết kế nhóm chung

~~~mermaid
flowchart TB
  subgraph Publishers["Nguồn phát hành"]
    B1["CI Payments"]
    B2["CI Catalog"]
    B3["CI Billing"]
  end
  subgraph Nexus["Nexus Repository"]
    MH["Maven hosted releases"]
    MS["Maven hosted snapshots"]
    MP["Maven Central proxy"]
    MG["Maven public group"]
  end
  PUB["Maven Central"] --> MP
  B1 --> MH
  B2 --> MH
  B3 --> MS
  MH --> MG
  MS --> MG
  MP --> MG
  MG --> CON["Dev / CI / CD resolve"]
~~~

Cách này giúp cùng một proxy phục vụ nhiều nhóm, pipeline publish vào hosted theo quyền riêng, client tải qua endpoint group ổn định. Cần thiết kế thứ tự member và namespace để không xảy ra trùng artifact giữa hosted và proxy.

### 5.2. Maven: phân biệt release, snapshot, project namespace

Thay vì tạo `billing-releases` và `inventory-releases`, có thể phân biệt package:

~~~text
maven-releases (hosted)
  com/company/billing/service-api/1.4.0/service-api-1.4.0.jar
  com/company/inventory/stock-api/2.1.0/stock-api-2.1.0.jar

maven-snapshots (hosted)
  com/company/billing/service-api/1.5.0-SNAPSHOT/...
~~~

Pipeline dùng `distributionManagement` để publish đúng hosted:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Client resolve qua group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Quyền publish nên gắn với tài khoản service hoặc content selector chỉ cho namespace có quyền sở hữu; credential đặt trong secret CI. **Release version cố định** nên áp dụng chính sách chống ghi đè phù hợp, còn snapshot có vòng đời và cleanup riêng. Khi namespace của team A và B được dùng chung hosted, hãy kiểm thử account A **không thể publish** tọa độ của B.

### 5.3. npm: scope là ranh giới tên package, không phải kho mới

Nhiều team dùng chung `npm-hosted` và `npm-all`:

~~~text
npm-hosted:
  @company/billing-client@1.2.0
  @company/catalog-client@3.0.1

npmjs-proxy:
  lodash, express, ...

npm-all (group):
  npm-hosted + npmjs-proxy
~~~

Cấu hình đọc mặc định trong `.npmrc`:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
~~~

Lệnh publish phải trỏ đích hosted cụ thể:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

Một team mới phát hành `@company/checkout` thường chỉ cần được cấp **quyền ghi phù hợp vào namespace** và quy ước version. Chỉ tạo hosted riêng khi phạm vi đọc dữ liệu, chính sách retention hoặc quyền độc lập thực sự cần thiết.

Với npm, cần kiểm tra `publishConfig.registry`, registry theo scope, lockfile và secret: client có thể vô tình publish vào URL không mong muốn nếu các nguồn cấu hình ghi đè nhau.

### 5.4. Docker: image path và connector khác repository

Một Docker hosted có thể chứa nhiều image:

~~~text
registry.example.org:5001/team-a/payments:1.4.0
registry.example.org:5001/team-b/catalog:2.3.0
~~~

`:5001` là **connector port minh họa**. Trong Nexus, Docker client thường dùng host/port hoặc reverse-proxy route riêng; đừng suy từ URL Maven `/repository/maven-releases/` để ghép vào lệnh Docker.

Tách `docker-hosted` của image tự build khỏi `dockerhub-proxy` cache image bên ngoài. Một Docker group có thể cung cấp endpoint đọc chung khi format và cách triển khai hỗ trợ; phải kiểm thử auth, tag, manifest và layer blob.

Nếu các team cùng push vào Docker hosted, content selector cần bao quát đúng đường API `/v2/...`, manifest, tag và blob. **Không nên coi quy tắc prefix của image path là kiểm soát an ninh đủ mạnh trước khi kiểm thử cả push lẫn pull theo digest**. Với image mật của khách hàng hoặc đơn vị kinh doanh cần cách ly đọc, hosted riêng thường dễ bảo đảm ranh giới hơn.

## 6. Dùng group để thống nhất đường đọc, nhưng không để group mất kiểm soát

Group là công cụ **giảm số endpoint client phải nhớ**. Nó không phải “nơi chứa tất cả package bất kể nguồn nào”.

### 6.1. Quy tắc xây dựng group

1. **Chỉ gom repository cùng định dạng hỗ trợ.** Một Maven group không phải registry chứa cả npm và Docker.
2. **Đặt hosted nội bộ trước proxy** khi cần ưu tiên artifact nội bộ; xác định rõ quy tắc chống trùng tọa độ với upstream.
3. **Không thêm member vô cớ.** Mỗi proxy ngoài có thể làm tăng số lần tìm kiếm và chi phí resolve.
4. **Tạo group riêng cho tập consumer thật sự khác biệt.** Ví dụ: nhóm thử nghiệm cần thêm một proxy đối tác, còn các nhóm khác không được truy cập.
5. **Không tạo vòng lặp group/proxy.** Kiểm tra remote URL, quan hệ group lồng nhau và tránh proxy vòng về nguồn.
6. **Kiểm thử permission của group.** Người có quyền đọc group có thể đọc nội dung các member **qua endpoint group**, ngay cả khi họ không có quyền truy cập trực tiếp từng member.

Ví dụ:

~~~text
maven-public (group chung)
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy

maven-partner-read (group dành cho consumer được phép)
  1. maven-releases
  2. partner-maven-proxy
  3. maven-central-proxy
~~~

Group riêng được tạo **vì tập nguồn và quyền đọc khác nhau**, không vì muốn có tên URL mang tên team. Khi thêm proxy đối tác, cần review cả tính bảo mật của upstream, credential dùng giữa Nexus và đối tác, HTTPS/TLS và routing rules.

### 6.2. Routing rules và dependency confusion

Khi package nội bộ có tên/tọa độ trùng gói công cộng, một proxy không được kiểm soát có thể là nguồn ngoài ý muốn. **Routing rules** giúp giới hạn path/namespace nào được proxy truy vấn ở upstream. Ví dụ, có thể chặn namespace nội bộ `com/company/*` trên Maven public proxy hoặc chỉ cho phép các namespace bên ngoài thực sự cần.

Routing rules và thứ tự group cần đi cùng **quy định namespace của tổ chức**. Chỉ đưa hosted lên đầu chưa phải giải pháp tuyệt đối cho vấn đề dependency confusion, đặc biệt khi artifact nội bộ chưa được publish hoặc metadata không khớp.

## 7. Quyền truy cập: ranh giới thực sự nằm ở đâu?

Nexus sử dụng **role-based access control (RBAC)**. Privilege có thể áp dụng cho nội dung repository, quản trị repository và chức năng hệ thống. Quyền **cộng dồn** giữa các role: một quyền rộng có thể khiến quyền theo content selector mất tác dụng.

| Vai trò ví dụ | Được thực hiện | Tránh cấp |
|---|---|---|
| `developer-consumer` | Read/browse group chứa dependency được phê duyệt | Publish, delete, repo-admin |
| `ci-publisher-maven` | Add vào hosted và namespace của pipeline | Edit/delete trên tất cả hosted, admin |
| `ci-publisher-npm` | Publish các package nội bộ thuộc phạm vi được cấp | Quyền quản trị repo hoặc wildcard trên các format |
| `ci-publisher-docker` | Push image vào path được cấp quyền | Push/xóa image của team khác |
| `security-auditor` | Xem danh mục và báo cáo theo quyền thích hợp | Đổi group membership/cleanup |
| `repository-admin` | Quản lý kho, remote, permission, storage | Dùng thông tin quản trị làm CI token |

Trong Nexus, các privilege như `nx-repository-view-{format}-{repository}-read`, `...-add` và `...-delete` liên quan thao tác trên nội dung; quyền `nx-repository-admin-...` dùng cho cấu hình quản trị. Tên hiển thị và quyền cụ thể có thể khác theo phiên bản.

### 7.1. Khi nào content selector giúp giảm số hosted?

Nếu mọi team đều **được phép đọc** package của nhau nhưng chỉ được **ghi** package do mình phát hành, có thể dùng một hosted chung và tạo privilege theo namespace:

~~~text
Hosted: maven-releases

Team Payments:
  Có thể đọc: group/hosted phù hợp
  Có thể publish: com/company/payments/*

Team Inventory:
  Có thể đọc: group/hosted phù hợp
  Có thể publish: com/company/inventory/*
~~~

Đây là sơ đồ **chính sách logic**, không phải biểu thức CSEL có thể dán trực tiếp. Biểu thức thật phải dùng cú pháp Content Selector Expression Language (CSEL), đường path thực tế và permission được hệ thống chấp nhận. Test cả thao tác add, edit và delete với tài khoản giả lập.

Content selector **không phải quyền deny**. Nếu account đồng thời có privilege wildcard cho hosted, việc giới hạn ghi theo namespace không còn hiệu lực thực tế.

### 7.2. Khi nào buộc phải có hosted riêng?

Ví dụ phòng pháp chế lưu package có chứa nội dung không được phép chia sẻ với các đội khác. Nếu đặt chung hosted đang được đọc rộng rãi qua `npm-all`, một content selector write không giải quyết vấn đề.

Thiết kế phù hợp hơn:

~~~text
npm-hosted-common -> npm-all (nhóm thông thường)
npm-hosted-legal  -> npm-legal-read (nhóm người có quyền)

CI Legal -> chỉ publish npm-hosted-legal
Consumer thông thường -> không có quyền xem qua group nào chứa legal
~~~

Kiểm tra mọi group membership và các role có wildcard; nếu vô tình thêm `npm-hosted-legal` vào `npm-all`, ranh giới riêng tư có thể bị phá vỡ **qua endpoint group**. Repo riêng chỉ hữu ích khi chính sách quyền và sơ đồ group được áp dụng nhất quán.

## 8. Retention, immutability, backup và blob store

Tạo riêng repository đôi khi là quyết định đúng để tách **vòng đời dữ liệu**, nhưng không nên nhầm repository với blob store.

| Nhu cầu | Đề xuất | Lý do |
|---|---|---|
| Maven release quan trọng, cần có thể rollback lâu dài | Hosted releases có policy cấm redeploy, retention dài | Artifact cố định, dễ tái lập |
| Snapshot thay đổi thường xuyên | Hosted snapshots riêng với cleanup phù hợp | Không để snapshot đè/quá tải release |
| Proxy cache công cộng lớn | Dùng lại một proxy/format, có cache và cleanup điều chỉnh | Tránh nhân bản dữ liệu và số lần truy vấn remote |
| Docker image lớn, tăng nhanh | Cân nhắc blob store hoặc profile retention riêng sau khi đo dung lượng | Tách khối lượng IO/backup theo nhu cầu thực |
| Artifact regulated/đòi hỏi RPO/RTO riêng | Cân nhắc hosted và storage/DR riêng sau đánh giá | Tuân thủ và khả năng khôi phục |
| Nhiều team chung SLA và storage | Dùng chung hosted và blob store phù hợp | Đơn giản hóa vận hành |

Nexus hỗ trợ nhiều repository cùng sử dụng một blob store. Theo hướng dẫn **Storage Planning** của Sonatype, không nên **chia blob store theo từng repository** mặc định; số blob store lớn làm tăng overhead liên quan cleanup/indexing và có thể tác động hiệu năng database. Một số trường hợp nên tách theo format, khối lượng Docker, mức độ quan trọng hoặc mục tiêu lưu trữ, nhưng cần có bằng chứng dung lượng, hiệu năng và kế hoạch backup.

### 8.1. Cleanup phải có chủ đích

Cleanup policy giúp xác định đối tượng cần xóa theo tiêu chí đã cấu hình. Một số edition/phiên bản có khác biệt về tính năng và cách gán policy; **không mặc định mọi bản đều có cùng bộ tính năng cleanup**. Kiểm tra entitlement và tài liệu ứng với phiên bản Nexus trước khi dựa vào automation.

Quy trình đúng thường là:

1. Định nghĩa retention theo loại artifact và yêu cầu phát hành/rollback.
2. Gán cleanup policy cho repository phù hợp, không gộp release và snapshot nếu ràng buộc khác nhau.
3. Lập lịch cleanup task, quan sát đối tượng bị ảnh hưởng.
4. Với cấu hình sử dụng xóa mềm, có thể cần compact blob store để thực sự thu hồi dung lượng.
5. Xác minh dependency/CD vẫn truy cập được artifact còn nằm trong thời gian giữ.

**Đừng dùng cleanup để “giải quyết số repo nhiều” mà không biết repository nào còn chứa release đang được sử dụng.** Thu hồi dung lượng phải gắn với bảo toàn dữ liệu và khả năng restore.

### 8.2. Backup theo mức độ quan trọng của dữ liệu

Hosted chứa artifact do tổ chức tạo; mất hosted có thể khiến CD không thể rollback hoặc build cần thư viện nội bộ bị lỗi. Proxy về nguyên tắc có upstream nhưng cache có thể quan trọng với khả năng vận hành khi upstream không có sẵn. Vì vậy chủ repo cần xác định:

- Có cần backup data trong repository này không?
- Dữ liệu nằm ở blob store nào và database nào quản lý metadata?
- Backup có nhất quán giữa database, blob và cấu hình không?
- Đã thử restore và resolve/pull lại artifact chưa?
- Mức RPO/RTO phù hợp với yêu cầu khôi phục của team nào?

Không mặc định backup riêng từng blob store có thể restore độc lập từng repository. Hãy theo cơ chế backup/restore được Sonatype hỗ trợ cho mô hình triển khai.

## 9. Chuẩn hóa tên, ownership và hồ sơ repository

Tên nên đủ ý nghĩa để người vận hành đoán được format, vai trò và phạm vi; tránh viết tắt khó giải thích hoặc nhúng thông tin dễ thay đổi.

Một quy ước gợi ý:

~~~text
<format>-<purpose>[-<scope>]

maven-releases        # hosted, stable release
maven-snapshots       # hosted, snapshot
maven-central-proxy   # proxy Maven Central
maven-public          # group đọc chung
npm-hosted            # hosted npm nội bộ
npmjs-proxy           # proxy npmjs
npm-all               # group npm
docker-hosted         # hosted image nội bộ
dockerhub-proxy       # proxy Docker Hub
docker-all            # group Docker đọc chung
npm-legal-hosted      # ngoại lệ: dữ liệu mật/độc lập
~~~

**Không lấy tên folder hay số dự án làm cơ sở duy nhất.** Với cùng `format` và `purpose`, nên tái sử dụng repository trừ khi có khác biệt về ACL, retention, upstream, SLA hoặc pháp lý. Tên cũng không thay thế metadata ownership.

### 9.1. Bảng registry metadata tối thiểu

Duy trì một **repository catalog** do nhóm quản trị Nexus sở hữu. Dưới đây là ví dụ vài trường:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `repository_name` | Tên duy nhất trên Nexus | `maven-releases` |
| `format/type` | Maven2, npm, Docker; hosted/proxy/group | Maven2/hosted |
| `business_owner` | Ai chịu trách nhiệm giá trị nghiệp vụ/dữ liệu | Platform Engineering |
| `technical_owner` | Ai hỗ trợ cấu hình và sự cố | Artifact Operations |
| `consumers/publishers` | Ai được đọc/ghi; tài khoản dịch vụ | CI pipelines đã phê duyệt |
| `upstream_url` | Nguồn bên ngoài với proxy, nếu có | Maven Central |
| `members_order` | Member và thứ tự nếu là group | Hosted, snapshot, proxy |
| `deployment_policy` | Cho phép/cấm ghi đè, read-only | Disable redeploy |
| `retention/cleanup` | Cách giữ và xóa artifact | Release 24 tháng (chỉ ví dụ) |
| `blob_store/backup` | Vùng dữ liệu và phương án khôi phục | Blob store chung, backup ngày |
| `sensitivity` | Nội bộ, chia sẻ, hạn chế | Nội bộ |
| `review_date` | Khi nào xem lại quyền và mức sử dụng | Mỗi quý |
| `decommission_owner` | Ai quyết định đóng/hợp nhất | Chủ sở hữu nghiệp vụ |

Các giá trị retention/backup trong bảng chỉ mang tính minh họa, phải dựa trên chính sách tổ chức và nghĩa vụ tuân thủ. Không ghi mật khẩu upstream, token hoặc secret trực tiếp vào catalog.

## 10. Quy trình tạo kho mới có kiểm soát

### 10.1. Mẫu đề nghị tạo repository

Có thể áp dụng mẫu ngắn gọn cho ticket hoặc pull request cấu hình:

~~~yaml
# Ví dụ hồ sơ xét duyệt; KHÔNG phải Nexus REST API payload.
request:
  requester_team: "Legal Platform"
  contact_owner: "legal-platform-oncall"
  format: "npm"
  type: "hosted"
  proposed_name: "npm-legal-hosted"
  purpose: "Lưu package npm hạn chế phạm vi đọc"
  existing_repository_considered: "npm-hosted"
  why_reuse_not_sufficient: "Consumer thường không được đọc package Legal"
  permitted_publishers: ["ci-legal-publisher"]
  permitted_readers: ["ci-legal-consumer"]
  consumer_group: "npm-legal-read"
  retention_rule: "Theo chính sách dữ liệu của Legal"
  deployment_policy: "Không cho ghi đè release"
  backup_restore_owner: "Platform Engineering"
  security_review_required: true
  review_date: "YYYY-MM-DD"
  retirement_trigger: "Đóng sản phẩm hoặc thay đổi phạm vi tuân thủ"
~~~

**Quy trình:**

1. **Tìm repo đang có:** cùng format/type, cùng upstream, cùng retention và security classification.
2. **Thử giải pháp nhẹ hơn:** namespace, content selector, role, routing rule, thêm member vào group phù hợp hoặc mở group riêng cho consumer có nguồn khác.
3. **Xác định lý do tạo mới:** chứng minh một ranh giới đáng tin cậy; ghi rõ owner và khả năng bàn giao.
4. **Review bảo mật/vận hành:** privilege, khả năng lộ dữ liệu qua group, credential, HTTPS, upstream, blob store, cleanup, backup và quota.
5. **Tạo bằng quy trình quản lý cấu hình:** UI/API/IaC nếu tổ chức có cơ chế hỗ trợ; tránh sửa trực tiếp DB hoặc blob store.
6. **Kiểm thử:** với identity publisher/consumer và identity không có quyền; xác minh đúng behavior read/write/publish/deny.
7. **Bổ sung catalog và lịch review:** repository mới chỉ được coi là đưa vào quản trị khi hồ sơ và giám sát đã đầy đủ.

### 10.2. Ma trận quyền nghiệm thu

| Thao tác thử | Consumer | Publisher đúng scope | Publisher sai scope | Repo admin |
|---|---|---|---|---|
| Resolve package được phép | Allow | Theo thiết kế | Theo thiết kế | Allow |
| Publish namespace/team của mình | Deny | Allow | Deny | Theo chính sách |
| Publish namespace của team khác | Deny | Deny | Deny | Theo chính sách |
| Xóa package release | Deny | Thường Deny | Deny | Chỉ khi có quy trình |
| Sửa group membership hoặc remote URL | Deny | Deny | Deny | Allow |

Đây là tiêu chí **kiểm thử mong muốn**, không phải quyền mặc định của Nexus. Cần tạo role/privilege để đạt hành vi tương ứng; riêng tình huống bảo mật đọc phải kiểm tra group có làm lộ nội dung member hay không.

## 11. Hợp nhất và loại bỏ các repository dư thừa

Giảm repository sprawl trong hệ thống đã hoạt động cần làm theo quy trình **không làm gãy build**, vì nhiều pipeline có thể đã hardcode URL hoặc token theo repo.

### 11.1. Lập danh mục trước khi động vào cấu hình

Thu thập từng repository:

- Format/type, URL, upstream, group membership/order, blob store.
- Chủ sở hữu, lý do tồn tại, các service account, role/privilege.
- Dấu vết sử dụng từ request logs, CI/CD configuration, registry URL trong Maven/npm/Docker, thông tin phát hành.
- Số lượng artifact/bytes, package/phiên bản đang được sử dụng hoặc có ràng buộc retention.
- Cleanup task, backup/restore, incident gần đây và sự khác nhau giữa các group.

**Không kết luận repo không dùng chỉ vì vài ngày không có request.** Một kho chỉ phục vụ rollback hoặc release hàng quý có thể rất ít truy cập nhưng vẫn quan trọng.

### 11.2. Ví dụ hợp nhất nhiều proxy trùng upstream

Trạng thái cũ:

~~~text
team-a-central-proxy -> https://repo.maven.apache.org/maven2/
team-b-central-proxy -> https://repo.maven.apache.org/maven2/
team-c-central-proxy -> https://repo.maven.apache.org/maven2/

team-a-public, team-b-public, team-c-public
~~~

Mục tiêu có thể là:

~~~text
maven-central-proxy -> https://repo.maven.apache.org/maven2/
maven-public -> hosted releases/snapshots + maven-central-proxy
~~~

Các bước an toàn:

1. **Xác minh** các proxy hiện tại thật sự tương đương về upstream, credentials, routing rules, caching và policy bảo mật.
2. **Chọn proxy chung** hoặc tạo mới có kiểm soát nếu không có proxy phù hợp; không thay đổi URL upstream bừa bãi.
3. **Xác định** danh sách pipeline/consumer sử dụng từng endpoint và cơ chế chuyển URL.
4. **Cấu hình group đích**, quyền và thứ tự member; kiểm tra lấy đúng artifact từ hosted và proxy.
5. **Chạy thử** Maven resolve trong môi trường sạch (không chỉ dựa vào cache `~/.m2`); quan sát log và checksum.
6. **Chuyển dần** CI/CD/nhóm phát triển sang URL chuẩn, theo dõi lỗi 401/403/404 và latency.
7. **Đặt repo cũ vào trạng thái không còn được sử dụng theo quy trình** (ví dụ đổi cấu hình client, giới hạn ghi nếu phù hợp); đừng xóa tức thời.
8. **Chỉ decommission** khi có owner xác nhận, không còn dependency cần thiết và phương án khôi phục đáp ứng yêu cầu.

### 11.3. Thận trọng khi hợp nhất hosted

Với hosted, không thể coi việc đổi URL group là đã di chuyển dữ liệu. Artifact có thể nằm ở nhiều hosted, cùng coordinate/version nhưng bytes khác nhau hoặc metadata khác nhau. Trước khi hợp nhất:

- Lập danh sách **coordinate/version/digest** và kiểm tra xung đột.
- Bảo toàn tính bất biến và provenance của release.
- Sử dụng quy trình export/import/migration được hỗ trợ; kiểm chứng metadata, checksum và quyền.
- Điều chỉnh destination của `mvn deploy`, `npm publish`, `docker push` riêng với đường download.
- Đảm bảo backup/restore và phương án rollback trước khi xóa hosted cũ.

Việc tắt một repo không đồng nghĩa blob được thu hồi ngay. Cleanup, soft delete và compact blob store có vòng đời khác nhau; xác minh chính sách phù hợp trước khi xóa dữ liệu.

## 12. Điều hành lâu dài: đo mức độ phức tạp, không chỉ đếm repo

Không có một **giới hạn số repo “chuẩn” cho mọi tổ chức**. Cần đo chi phí quản trị và khả năng giải thích topology.

| Chỉ số gợi ý | Cách dùng | Dấu hiệu cần xem lại |
|---|---|---|
| Repo không có owner/review date | Audit catalog theo kỳ | Chủ sở hữu vắng mặt hoặc thay đổi mà không bàn giao |
| Số proxy cùng upstream | Kiểm tra URL/credential/routing của các proxy | Nhiều proxy trùng chức năng mà không có lý do chính sách |
| Group có nhiều member | Đánh giá hiệu năng resolve và tập nguồn thật sự cần | Group quá dài, lặp nguồn, có member không dùng |
| Credential có wildcard | Kiểm tra IAM/RBAC | CI có quyền admin, delete hoặc đọc chéo quá mức |
| Repo không có policy retention | Kiểm tra cleanup và yêu cầu pháp lý | Dung lượng tăng, khả năng xóa release quan trọng |
| Blob store và task cleanup | Quan sát dung lượng, latency, thời gian backup | Tạo một blob store cho mọi repository |
| Repo ít truy cập | Kết hợp usage + lịch phát hành + nhu cầu rollback | Đề xuất review, **chưa vội xóa** |
| Sự cố “artifact không tìm thấy” | Phân loại theo group order, upstream, cache, quyền | Topology khó đoán, URL hardcode không nhất quán |

**Nhịp quản trị gợi ý:** mỗi quý review owner, quyền, proxy upstream và group; mỗi tháng quan sát dung lượng, cleanup, tài khoản CI; trong mỗi đợt phát hành hoặc migration kiểm chứng đường download và publish. Đây là lịch gợi ý, cần điều chỉnh theo SLA và rủi ro của tổ chức.

## 13. Bài thực hành: thiết kế lại kho cho bốn đội

### 13.1. Đề bài

Một doanh nghiệp có bốn đội: `Payments`, `Catalog`, `Shipping` và `Identity`. Mỗi đội có:

- Hai hosted Maven: releases và snapshots.
- Một Maven proxy trỏ Maven Central.
- Một Maven group riêng chứa ba repo trên.
- Một npm hosted, npm proxy và npm group riêng dù cùng registry công cộng.
- Các image Docker phát hành bằng tên path riêng, nhưng ba đội muốn có Docker hosted riêng chỉ để “dễ nhìn”.

Tất cả đội đọc thư viện công cộng và nội bộ từ cùng nguồn, không có dữ liệu mật phân cách giữa các team. Release cần bất biến; snapshots chỉ giữ ngắn hạn. Đội `Identity` còn cần một kho package **bí mật**, chỉ một nhóm consumer có quyền đọc.

**Yêu cầu:** đề xuất topology mới, chỉ rõ số lượng repo và ngoại lệ hợp lệ. Không thay đổi hệ thống thật trong bài tập.

### 13.2. Gợi ý thiết kế và lý do

- **Maven chung:** `maven-releases`, `maven-snapshots`, `maven-central-proxy`, `maven-public`. Dùng namespace theo team và quyền publish có phạm vi.
- **npm chung:** `npm-hosted`, `npmjs-proxy`, `npm-all`. Các đội dùng scope/package path, hạn chế publish bằng quyền phù hợp.
- **Docker chung:** `docker-hosted` cho image nội bộ, `dockerhub-proxy` khi cần upstream; tạo `docker-all` nếu các consumer thực sự cần một endpoint group và môi trường hỗ trợ. Team phân biệt image theo namespace/path.
- **Ngoại lệ Identity:** một hosted riêng cho package bí mật, kèm group đọc giới hạn **nếu cần**; tránh đưa hosted ấy vào group chung. Áp dụng phân quyền/cleanup/backup theo nhu cầu riêng.

Với topology mẫu có `docker-all`, tập chung gồm **10 repository**; ngoại lệ Identity làm tăng thêm hosted và có thể một group. Kết quả **không cố định**: số repository phụ thuộc vào ranh giới quyền, format, upstream và mục tiêu vận hành đã xác minh. Nếu không cần Docker proxy/group thì số repo nhỏ hơn.

### 13.3. Phiếu kiểm tra PASS/FAIL

| Tiêu chí | PASS khi... |
|---|---|
| Không duplicate proxy | Mỗi upstream/format có proxy dùng chung hoặc có giải thích policy rõ |
| Group vừa đủ | Member hợp lệ, thứ tự có chủ đích, không chứa dữ liệu bí mật ngoài phạm vi |
| Publish đúng tuyến | Pipeline ghi hosted được chỉ định, không ghi vào group |
| Quyền tối thiểu | Team A không publish namespace B; consumer thường không đọc kho Identity |
| Vòng đời rõ ràng | Release, snapshot và image có chính sách giữ/xóa đã được phê duyệt |
| Storage hợp lý | Blob store chia theo khối lượng/DR thực tế, không chia máy móc mỗi repo |
| Có ownership | Mỗi repository có người chịu trách nhiệm, review date và quy trình ngừng sử dụng |
| Migration an toàn | Có kế hoạch đổi URL, kiểm tra artifact và rollback trước khi bỏ repo cũ |

## 14. Câu hỏi tự kiểm tra

1. **Hai team Java có namespace Maven khác nhau nhưng cùng quyền đọc và retention. Có cần hai releases hosted?** Thường không; dùng chung hosted với namespace và quyền publish phù hợp.
2. **Khi nào nên tạo hai hosted cùng format?** Khi cần ranh giới đọc bảo mật, quy tắc publish/retention hay yêu cầu vận hành độc lập thật sự.
3. **Một group chứa repository mật nhưng user chỉ có quyền đọc group, không có quyền trực tiếp trên member mật. Có thể lộ dữ liệu?** Có; quyền qua group có thể cho truy cập nội dung member qua endpoint group. Phải kiểm tra membership và role thực tế.
4. **Bốn proxy cùng trỏ Maven Central có phải bốn cache cần thiết?** Không mặc định; một proxy có thể tái sử dụng bởi nhiều group nếu chính sách và cấu hình tương đương.
5. **Tạo một blob store cho mỗi repository có lợi ích mặc định?** Không; Sonatype cảnh báo overhead hiệu năng khi blob store bị chia quá nhỏ.
6. **Content selector có thể từ chối quyền đã cấp bằng một role rộng không?** Không. Các privilege cộng dồn; phải loại bỏ quyền rộng từ chính role cấu hình.
7. **Nên xóa ngay repo không có request tuần qua?** Không; cần đối chiếu owner, lịch release, nhu cầu rollback, retention và phụ thuộc CI/CD.
8. **Tạo kho riêng cho mỗi nhánh có giúp build tái lập?** Không bắt buộc. Version/digest bất biến, namespace, chính sách phát hành và đường resolve rõ ràng quan trọng hơn số repository.

## Tài liệu tham khảo Sonatype

- [Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): tái sử dụng proxy, group order, hạn chế group lớn, routing rules.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, group và quyền truy cập qua group.
- [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): cách chọn format/type và đặc điểm repository.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policy, remote storage, cleanup configuration.
- [Privileges](https://help.sonatype.com/en/privileges.html) và [Content Selectors](https://help.sonatype.com/en/content-selectors.html): RBAC, quyền cộng dồn, selector và ranh giới đọc/ghi.
- [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html): lưu ý đặc biệt về quyền và đường path khi push/pull Docker.
- [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): retention, cleanup tasks và quá trình thu hồi dung lượng.
- [Storage Guide](https://help.sonatype.com/en/storage-guide.html) và [Storage Planning](https://help.sonatype.com/en/storage-planning.html): blob store, tránh chia quá nhỏ và cân nhắc backup/hiệu năng.

*Các tên repository, tên nhóm, URL, quyền và thời hạn retention trong bài đều là ví dụ minh họa. Khi áp dụng cho hệ thống thật, cần kiểm tra version/edition, các định dạng được hỗ trợ, tính năng theo license, chính sách bảo mật và yêu cầu lưu giữ của tổ chức.*
