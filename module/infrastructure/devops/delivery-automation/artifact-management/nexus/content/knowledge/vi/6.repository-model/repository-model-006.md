# Quy ước đặt tên, URL và chủ sở hữu repository trong Nexus Repository

## 1. Vì sao quy ước repository là một phần của kiến trúc?

Khi một nhóm đầu tiên đưa Sonatype Nexus Repository vào sử dụng, họ có thể tạo các kho tên `releases`, `snapshots` và `public`. Nhưng khi tổ chức có thêm nhiều nhóm Java, frontend và nền tảng container, những tên chung chung nhanh chóng trở nên khó quản lý: không rõ kho nào thuộc nhóm nào, đâu là endpoint dành cho tải dependency, đâu là nơi CI được phép publish và ai quyết định xóa artifact cũ.

Vấn đề này không chỉ ảnh hưởng cách hiển thị trong giao diện Nexus. **Tên repository là một phần của URL và cấu hình client**, có thể xuất hiện trong hàng trăm tệp `settings.xml`, `.npmrc`, pipeline CI và tài liệu triển khai. Thay đổi tùy tiện tên, URL hoặc chủ sở hữu có thể làm build thất bại, ngăn phát hành hoặc gây nhầm lẫn quyền truy cập.

Bài thuộc chương **Mô hình repository**, trong module vận hành **Sonatype Nexus Repository** để quản lý, phân phối và kiểm soát artifact qua Maven, npm, Docker, CI/CD. Trọng tâm là thiết kế **quy ước đặt tên, URL và chủ sở hữu repository** có thể duy trì khi nhiều nhóm cùng sử dụng, đồng thời kết nối với loại hosted/proxy/group, chính sách lưu giữ, phân quyền, sao lưu và xử lý sự cố.

### Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt tên repository Nexus với tọa độ package, hostname, đường dẫn tải xuống và blob store.
2. Đề xuất một quy tắc tên nhất quán theo **định dạng**, **phạm vi sử dụng** và **chức năng kho**.
3. Công bố endpoint ổn định cho Maven, npm và Docker, tách đường **đọc** và **ghi**.
4. Gắn chủ sở hữu rõ ràng cho repository, artifact, hạ tầng và các quyết định bảo mật.
5. Tạo bản ghi đăng ký repository để hỗ trợ onboarding, audit, retention và vận hành.
6. Lập kế hoạch đổi tên, chuyển endpoint hoặc chuyển quyền sở hữu mà có thể kiểm chứng và phục hồi.

> Toàn bộ hostname, tên nhóm, port và tên repository sau đây là **ví dụ thiết kế**. Chúng không đại diện cho một hệ thống Nexus đã được triển khai. Khi áp dụng, cần kiểm tra định dạng, tên hợp lệ, tính năng và cách cấu hình cụ thể trong phiên bản Nexus Repository 3 đang sử dụng.

## 2. Đặt đúng tên cho đúng đối tượng

Một bài toán thường gặp là cùng từ “kho” lại được dùng để nói đến repository Nexus, Maven package, npm scope, Docker registry và nơi lưu file vật lý. Trước khi đặt quy ước, phải tách chúng ra.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Nexus repository name** | `maven-platform-releases` | Định danh một repository cụ thể trong Nexus; thường xuất hiện trong đường dẫn `/repository/<name>/` |
| **Repository format** | `maven2`, `npm`, `docker` | Giao thức và kiểu dữ liệu mà repository hỗ trợ |
| **Repository type** | `hosted`, `proxy`, `group` | Repository lưu nội bộ, cache upstream hay kết hợp các thành viên để đọc |
| **Maven coordinates** | `com.example.platform:shared-api:1.4.0` | Danh tính một component Maven; độc lập với tên repository |
| **npm package identity** | `@platform/ui-kit@2.1.0` | Scope, tên package và phiên bản của gói npm |
| **Docker image reference** | `registry.example.internal/team/api:1.4.0` | Registry hostname, repository/image path và tag; có thể dùng digest thay tag |
| **Public base URL** | `https://nexus.example.internal/` | Điểm vào mà client dùng, thường đứng sau TLS reverse proxy |
| **Blob store** | `blobs-artifacts` | Nơi Nexus lưu dữ liệu nội dung, gắn với repository theo cấu hình |

Ví dụ, `maven-platform-releases` **không phải** `groupId` Maven. Một thư viện `com.example.platform:shared-api:1.4.0` có thể được lưu trong repository `maven-platform-releases`, nhưng consumer vẫn khai báo đúng tọa độ Maven chứ không đưa tên repository vào `groupId`.

Tương tự, tên kho Docker `docker-platform-hosted` trong Nexus không đồng nghĩa Docker client phải dùng tên này làm hostname. Cách publish registry phụ thuộc Docker connector, reverse proxy và URL bên ngoài.

### 2.1. Ba repository type và hướng truy cập

| Loại | Vai trò | Quy ước đọc/ghi |
| --- | --- | --- |
| **Hosted** | Nexus tiếp nhận và lưu artifact được publish trực tiếp vào dịch vụ | **Ghi** vào hosted, **đọc** trực tiếp hoặc qua group |
| **Proxy** | Nexus kết nối upstream và cache nội dung cần thiết | Thường **đọc** qua group; không là đích CI publish artifact nội bộ |
| **Group** | Tập hợp nhiều kho **cùng định dạng** thành điểm truy cập chung | Thường là **endpoint đọc**; không dùng làm đích publish |

Giữa những kho cùng định dạng, có thể có nhiều mức tin cậy và chính sách khác nhau. Không nên gộp mọi kho vào một group chỉ vì công cụ hỗ trợ. Group nào chứa kho nào cần phản ánh nhóm người dùng, nguồn gói được tin cậy và chính sách phân quyền.

~~~mermaid
flowchart LR
  C["Maven consumer"] -->|"Resolve qua URL chuẩn"| G["maven-platform-public (group)"]
  G --> H1["maven-platform-releases (hosted)"]
  G --> H2["maven-platform-snapshots (hosted)"]
  G --> P["maven-central-proxy (proxy)"]
  P --> U["Maven Central"]
  B["CI producer"] -->|"Publish release"| H1
  B -->|"Publish snapshot"| H2
~~~

Sơ đồ làm rõ mối quan hệ quan trọng: **URL consumer** trỏ tới group; **URL publisher** trỏ tới hosted cụ thể. Quy ước tên nên thể hiện ngay sự khác biệt này.

## 3. Những câu hỏi phải trả lời trước khi đặt tên

Không nên bắt đầu bằng việc đặt một tên thật ngắn. Trước tiên cần hiểu phạm vi của kho:

1. **Định dạng nào?** Maven 2, npm, Docker hoặc một format khác Nexus hỗ trợ.
2. **Kho phục vụ mục đích gì?** Lưu release, lưu snapshot, cache upstream, gom các kho để tải, hay tách dữ liệu theo yêu cầu bảo mật?
3. **Phạm vi người dùng?** Toàn công ty, một tổ chức con, một team, một sản phẩm, hay một môi trường cô lập?
4. **Ai publish?** Những pipeline/tài khoản dịch vụ cụ thể nào được phép ghi?
5. **Ai consume?** Các nhóm/runner/deployment nào cần quyền đọc?
6. **Retention và tính bất biến?** Release cần giữ lâu, snapshot có thể dọn định kỳ, image thử nghiệm có thể có vòng đời ngắn.
7. **Tính ổn định URL?** Nếu nhóm sở hữu đổi tên, URL có được giữ nguyên hay phải có kế hoạch chuyển đổi?

Mục tiêu của việc phân loại không phải tạo thật nhiều repository. Quá nhiều kho làm tăng overhead quản trị, quyền và đường dẫn; quá ít kho khiến khó tách trách nhiệm, retention và khả năng truy cập. Chỉ tạo ranh giới repository mới khi có lý do vận hành đủ rõ.

### 3.1. Tiêu chí nên dùng để tách repository

| Nhu cầu khác biệt | Có thể cần tách kho? | Ví dụ |
| --- | --- | --- |
| Release bất biến và snapshot thay đổi liên tục | **Thường có** | Hai Maven hosted với version/deployment policy khác nhau |
| Hai nhóm cần quyền upload độc lập | **Có thể** | Hosted riêng khi không thể phân tách đủ bằng cơ chế quyền và namespace hiện có |
| Cache từ hai upstream có chính sách khác nhau | **Có thể** | Proxy riêng cho registry công khai và registry đối tác |
| Cùng định dạng, cùng chính sách và cùng owner | **Chưa chắc** | Nhiều package nội bộ có thể cùng dùng một hosted |
| Dev/staging/production dùng cùng một release đã kiểm thử | **Không mặc định** | Giữ một release bất biến và cho các môi trường tải cùng tọa độ |
| Dữ liệu chịu quy định lưu giữ hoặc vùng mạng riêng | **Thường cần đánh giá tách biệt** | Repository và quyền theo miền tin cậy |

Môi trường **production** không tự động đòi một Nexus repository riêng. Nếu quy trình là “build một lần, kiểm thử và triển khai lại đúng artifact đó”, việc tách repository theo môi trường có thể làm xuất hiện bước copy hoặc publish lại không cần thiết. Chỉ thêm yếu tố môi trường vào tên khi thật sự có khác biệt về vùng tin cậy, quyền hoặc vòng đời.

## 4. Một quy ước tên repository có thể áp dụng

### 4.1. Công thức đề xuất

Một công thức dễ đọc là:

~~~text
<format>-<scope>-<purpose>
~~~

Trong đó:

- **format**: `maven`, `npm`, `docker` (tên thường dễ hiểu cho người dùng; trong Nexus Maven thường là format `maven2`).
- **scope**: `platform`, `commerce`, `company`, `central`, `npmjs` hoặc tên nguồn/phạm vi đã thống nhất.
- **purpose**: `releases`, `snapshots`, `hosted`, `proxy`, `public`, `read`... theo tập từ vựng được tổ chức định nghĩa.

Đây là **quy ước nội bộ gợi ý**, không phải cú pháp bắt buộc của sản phẩm Nexus. Trước khi tạo, hãy kiểm tra tính hợp lệ của tên theo giao diện/API ở phiên bản đang sử dụng.

Để dễ tích hợp URL và cấu hình tự động, nên dùng chữ thường ASCII, dấu gạch ngang và tên không có khoảng trắng. Tránh tên dễ nhầm như `repo1`, `temp`, `test-new`, tên nhân viên, tên dự án đổi liên tục hoặc viết tắt chỉ một nhóm hiểu.

### 4.2. Danh mục tên minh họa

| Nexus repository name | Format | Type | Vai trò |
| --- | --- | --- | --- |
| `maven-platform-releases` | maven2 | hosted | Bản release thư viện nền tảng |
| `maven-platform-snapshots` | maven2 | hosted | Bản phát triển của thư viện nền tảng |
| `maven-central-proxy` | maven2 | proxy | Cache từ Maven Central |
| `maven-platform-public` | maven2 | group | Điểm đọc Maven chuẩn |
| `npm-frontend-hosted` | npm | hosted | Package npm nội bộ |
| `npm-npmjs-proxy` | npm | proxy | Cache npm registry upstream |
| `npm-frontend-public` | npm | group | Điểm đọc npm của frontend |
| `docker-commerce-hosted` | docker | hosted | Image nội bộ của commerce |
| `docker-dockerhub-proxy` | docker | proxy | Cache image từ Docker Hub |
| `docker-commerce-read` | docker | group | Điểm pull image cho commerce |

Trong tập tên này, hậu tố **releases/snapshots** diễn đạt policy của Maven; hậu tố **hosted/proxy/public/read** diễn đạt chức năng khác. Người quản trị vẫn phải xác minh **type thực tế trong Nexus**; tên chỉ hỗ trợ nhận biết, không thay thế cấu hình.

### 4.3. Đặt tên theo phạm vi sở hữu, không theo người đang trực

Một tên như `maven-phuong-releases` gắn trách nhiệm với cá nhân rất dễ lỗi thời khi nhân sự chuyển nhóm. Thay vào đó, dùng tên miền sản phẩm hoặc team ổn định, ví dụ `maven-payments-releases`. Chủ sở hữu người thật được ghi trong hệ thống ownership/rota liên quan và có thể cập nhật mà không đổi URL.

Nếu nhóm `payments` đổi thành `billing-platform`, không có nghĩa phải đổi tên Nexus repository ngay. **Ổn định đường dẫn** thường quan trọng hơn việc làm cho tên phản ánh tuyệt đối cơ cấu tổ chức mới nhất.

### 4.4. Nhất quán trong tổ chức

Ban hành từ điển tên và tài liệu ánh xạ ngắn:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| Format token | `maven` | Một token chuẩn cho mỗi định dạng |
| Scope token | `platform` | Tên đội/sản phẩm/nguồn theo danh mục đã thống nhất |
| Purpose token | `releases` | Chỉ dùng cho repository được cấu hình chính sách release tương ứng |
| Repository name | `maven-platform-releases` | Duy nhất trong Nexus instance, giữ ổn định sau khi công bố |
| Display purpose | “Thư viện Java nền tảng đã phát hành” | Mô tả bằng ngôn ngữ người dùng hiểu |
| Owner | Platform Libraries | Có nhóm chịu trách nhiệm chính và kênh liên hệ rõ ràng |

Không nhất thiết phải cho mọi công ty dùng đúng các token trên. Điều cần giữ là **một định nghĩa thống nhất** và **không dùng cùng một token để biểu diễn nhiều nghĩa khác nhau**.

## 5. Thiết kế URL ổn định và dễ công bố

### 5.1. Tách public URL khỏi cổng backend

Nexus có thể chạy ứng dụng trên cổng nội bộ, thường thấy là `8081`, trong khi người dùng truy cập qua hostname HTTPS:

~~~text
Public URL:    https://nexus.example.internal/
Proxy/Ingress: HTTPS 443
Backend:       Nexus web listener :8081 (minh họa)
~~~

Cấu hình host port, ingress, load balancer hoặc cổng container có thể khác. **URL được công bố cho consumer phải là địa chỉ họ thực sự truy cập được**, không phải một cổng nội bộ được sao chép từ màn hình cài đặt.

Lợi ích của hostname ổn định là có thể thay reverse proxy, di chuyển máy hoặc đổi backend port mà không cần sửa từng pipeline. Khi thiết kế DNS và TLS, tránh phụ thuộc địa chỉ IP máy chủ hoặc hostname tạm của container.

### 5.2. Maven và npm: định dạng đường dẫn

Với Maven và npm trên Nexus Repository 3, URL repository thường có mẫu:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

Dựa trên quy ước ở trên, các endpoint có thể là:

| Client | Thao tác | URL |
| --- | --- | --- |
| Maven consumer | Resolve dependency | `https://nexus.example.internal/repository/maven-platform-public/` |
| Maven publisher release | Deploy | `https://nexus.example.internal/repository/maven-platform-releases/` |
| Maven publisher snapshot | Deploy | `https://nexus.example.internal/repository/maven-platform-snapshots/` |
| npm consumer | Install | `https://nexus.example.internal/repository/npm-frontend-public/` |
| npm publisher | Publish | `https://nexus.example.internal/repository/npm-frontend-hosted/` |

Trong thực tế, **public** là một hậu tố do tổ chức chọn cho *group repository*, không mang nghĩa kho tự động mở quyền đọc ẩn danh. Một group tên `maven-platform-public` hoàn toàn có thể yêu cầu xác thực. Nếu dễ gây hiểu nhầm, dùng hậu tố `group` hoặc `read` thay cho `public` và ghi rõ quyền.

Lưu ý phải dùng **repository name chính xác** trong URL, kể cả ký tự gạch ngang, và giữ dấu `/` kết thúc khi công cụ yêu cầu. Nếu Nexus được công bố dưới một context path không phải gốc, đường dẫn cần có tiền tố tương ứng theo cấu hình proxy thực tế.

### 5.3. Maven: cấu hình đường đọc và đường ghi

Tệp `settings.xml` dùng cho Maven consumer có thể đưa các dependency repository qua group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-platform-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` có nghĩa Maven sẽ dùng mirror cho các remote repository phù hợp; chỉ nên áp dụng khi group đáp ứng được các nguồn dependency của dự án. Nếu hệ thống dùng repository riêng khác, cần thiết kế mirror pattern thích hợp. Với repository yêu cầu xác thực, bổ sung `<server>` theo ID `nexus-maven-read` ở môi trường được bảo vệ secrets.

Đối với producer, `pom.xml` mô tả đích deploy qua `distributionManagement`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-platform-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-platform-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Hai `id` này phải khớp với cấu hình `<servers>` cấp credential publish trong Maven settings của CI. Phiên bản có hậu tố `-SNAPSHOT` đi tới `snapshotRepository`; phiên bản release dùng `repository`. Không dùng tài khoản admin cho build và không lưu mật khẩu trong POM.

Tọa độ ví dụ:

~~~text
com.example.platform:shared-api:1.4.0
~~~

có đường dẫn asset POM điển hình trong kho Maven:

~~~text
/repository/maven-platform-releases/com/example/platform/shared-api/1.4.0/shared-api-1.4.0.pom
~~~

Maven package identity vẫn là `groupId:artifactId:version`; URL kho chỉ cho biết **nơi lưu và truy cập**.

### 5.4. npm: registry đọc và endpoint publish

Frontend có thể đặt trong `.npmrc`:

~~~ini
registry=https://nexus.example.internal/repository/npm-frontend-public/
~~~

Khi publish nội bộ, pipeline hướng tới hosted:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-frontend-hosted/
~~~

Tài khoản và token phải được cấp qua secret manager hoặc cấu hình xác thực an toàn của npm client. Nếu package có scope như `@platform/ui-kit`, quy ước scope thuộc **hệ sinh thái npm** và phải được quản lý riêng với tên Nexus repository. Có thể thiết kế ánh xạ registry theo scope khi có yêu cầu, nhưng không phải cứ có npm scope là phải tạo thêm một hosted repository.

### 5.5. Docker: tách repository name và registry endpoint

Docker client không sử dụng URL Maven/npm dạng `/repository/docker-commerce-hosted/` làm tên registry khi `docker push`. Nó nói chuyện với **Docker Registry HTTP API V2** và yêu cầu một endpoint registry phù hợp; giao diện bên ngoài thường là hostname HTTPS, hoặc hostname kèm cổng đã công bố:

~~~text
docker-push.example.internal
docker-read.example.internal
~~~

Ví dụ kiến trúc minh họa:

| Hostname công khai | Nhiệm vụ | Docker repository | Backend |
| --- | --- | --- | --- |
| `docker-push.example.internal:443` | CI push | `docker-commerce-hosted` | Docker connector `:5001` |
| `docker-read.example.internal:443` | Consumer pull | `docker-commerce-read` | Docker connector `:5002` |

**5001 và 5002 là cổng ví dụ do người quản trị cấu hình**, không phải cổng Docker connector mặc định được bật sẵn trên mọi Nexus. Reverse proxy phải định tuyến đúng từng hostname tới Docker repository phù hợp và hỗ trợ `/v2/`, TLS, xác thực, upload body lớn và timeout. Cơ chế Docker Bearer Token Realm và thiết lập connector cần kiểm tra theo phiên bản Nexus.

Client sẽ thao tác bằng địa chỉ công khai:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:1.4.0 docker-push.example.internal/team/billing-api:1.4.0
docker push docker-push.example.internal/team/billing-api:1.4.0

docker login docker-read.example.internal
docker pull docker-read.example.internal/team/billing-api:1.4.0
~~~

Cú pháp `team/billing-api` là **tên image/repository path bên trong registry**, không phải Nexus repository name. Khi cần độ ổn định phát hành, triển khai theo **image digest** là cách chặt chẽ hơn tag có thể được gán lại.

### 5.6. Sơ đồ ánh xạ tên và đường đi

~~~mermaid
flowchart TB
  subgraph Clients["Người dùng và công cụ"]
    M["Maven / Gradle"]
    N["npm"]
    D["Docker client"]
    CI["CI/CD publishers"]
  end
  subgraph Public["Giao diện HTTPS công khai"]
    H["nexus.example.internal:443"]
    DR["docker-read.example.internal:443"]
    DW["docker-push.example.internal:443"]
  end
  subgraph NX["Nexus Repository"]
    MP["maven-platform-public (group)"]
    MH["maven-platform-releases (hosted)"]
    NP["npm-frontend-public (group)"]
    NH["npm-frontend-hosted (hosted)"]
    DG["docker-commerce-read (group)"]
    DH["docker-commerce-hosted (hosted)"]
  end
  M --> H
  N --> H
  CI --> H
  D --> DR
  CI --> DW
  H --> MP
  H --> MH
  H --> NP
  H --> NH
  DR --> DG
  DW --> DH
~~~

Sơ đồ là bản đồ **logic** các luồng. Trên thực tế, request Maven/npm được phân biệt bằng repository path, còn Docker hostname được định tuyến tới connector riêng. Các đường trong sơ đồ không có nghĩa mọi client đều được quyền truy cập mọi repository.

## 6. Quy ước chủ sở hữu: ai chịu trách nhiệm điều gì?

Một Nexus dùng chung thường có ít nhất ba loại trách nhiệm khác nhau:

1. **Chủ sở hữu artifact (producer owner):** nhóm phát triển thư viện, package hoặc image; quyết định nội dung, version, kiểm thử và hỗ trợ consumer.
2. **Chủ sở hữu repository/service (repository owner):** nhóm chịu trách nhiệm chính về nhu cầu của kho, phạm vi người dùng, retention, người được publish và quyết định vòng đời; ở kho dùng chung có thể là nhóm platform hoặc một nhóm sản phẩm được ủy quyền.
3. **Đội vận hành Nexus (service operator):** quản lý hạ tầng, tính sẵn sàng, blob store, cấu hình, backup/restore, giám sát, nâng cấp và sự cố của dịch vụ.

Một nhóm có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng **vai trò phải được ghi rõ**, tránh tình trạng cả hai đội cùng tin rằng bên kia chịu trách nhiệm.

### 6.1. Owner không đồng nghĩa quyền admin

| Quyền/trách nhiệm | Artifact owner | Repository owner | Nexus operator |
| --- | --- | --- | --- |
| Xác định version, release note, chất lượng package | Chính | Theo dõi chính sách | Hỗ trợ hạ tầng |
| Chấp nhận consumer và phạm vi sử dụng | Tham vấn | Chính | Thực thi kỹ thuật |
| Xác định retention theo nhu cầu sản phẩm | Đề xuất, xác nhận bản đang dùng | Chính | Cấu hình và giám sát |
| Cấp/revoke tài khoản CI publish theo yêu cầu đã duyệt | Yêu cầu | Phê duyệt theo phạm vi | Thực thi quyền trong Nexus/IAM |
| Tạo/sửa repository, group, proxy, connector | Nêu nhu cầu | Yêu cầu và phê duyệt phạm vi | Thực thi và kiểm tra |
| Sửa lỗi artifact sai hoặc thiếu metadata | Chính | Điều phối | Hỗ trợ truy vết lưu trữ |
| Khôi phục Nexus sau hỏng dữ liệu | Cung cấp bản cần xác minh | Xác định mức ưu tiên nghiệp vụ | Chính |
| Phê duyệt xóa release đang phục vụ production | Xác nhận tác động | Chính theo quy trình | Chỉ thực thi sau quyết định hợp lệ |

Bảng trên là **ma trận phân định trách nhiệm gợi ý**, không phải cơ chế phân quyền mặc định của Nexus. Thao tác nào có thể tách biệt tới mức nào còn phụ thuộc privilege, role và phiên bản phần mềm. Một repository owner có thể cần quyền xem cấu hình và đề xuất thay đổi nhưng không cần tài khoản admin toàn cục.

### 6.2. Người chịu trách nhiệm chính và người thay thế

Mỗi repository đang phục vụ build hoặc deployment cần có:

- **Một owning team duy nhất** chịu trách nhiệm chính, ví dụ `Platform Libraries`, tránh “nhiều người cùng phụ trách” nhưng không ai nhận yêu cầu.
- **Địa chỉ liên hệ của team/on-call** để xử lý lỗi và phê duyệt thay đổi trong giờ ngoài hành chính khi cần.
- **Người hoặc nhóm thay thế** khi owner vắng mặt.
- **Chủ sở hữu nghiệp vụ của artifact**, nếu kho dùng chung cho nhiều producer.
- **Nexus service operator** và escalation path khi lỗi thuộc hạ tầng.
- **Người duyệt retention/xóa dữ liệu** phù hợp chính sách tổ chức.

Không nên gắn quyền sở hữu lâu dài với tên cá nhân duy nhất. Nếu cá nhân chuyển bộ phận, metadata chủ sở hữu phải được cập nhật nhưng **URL không tự động đổi**.

## 7. Sổ đăng ký repository: một nguồn sự thật dùng chung

Quy ước chỉ có giá trị nếu mọi người có thể tra cứu được. Một **repository registry** hoặc bản ghi đăng ký nên được quản lý như cấu hình hạ tầng, tài liệu có kiểm soát hoặc hệ thống CMDB theo cách tổ chức sử dụng. Không cần tạo hệ thống lớn ngay; bảng thống nhất cũng có thể đáp ứng giai đoạn đầu.

### 7.1. Bộ trường tối thiểu

| Trường | Nội dung bắt buộc hoặc ví dụ |
| --- | --- |
| Repository name | `maven-platform-releases` |
| Nexus instance / environment | Instance thật và vùng mạng, ví dụ `internal-primary` |
| Format / type | `maven2 / hosted` |
| Mục đích sử dụng | Bản release của thư viện nền tảng |
| Public URL | `https://nexus.example.internal/repository/maven-platform-releases/` |
| Read endpoint / publish endpoint | Group cho consumer, hosted cho producer |
| Owning team | `Platform Libraries` |
| Contact / escalation | Kênh hỗ trợ nội bộ có người trực |
| Artifact namespace | `com.example.platform` hoặc scope/image namespace áp dụng |
| Publisher identities | Danh sách CI service account/role được cấp |
| Consumer scope | Các nhóm/runner được quyền đọc |
| Retention / immutability | Quy tắc giữ release, cấm redeploy, ngoại lệ được duyệt |
| Storage | Blob store được gán và nhu cầu dự phòng |
| Group members / upstream | Khi type là group hoặc proxy |
| Security classification | Nội bộ, đối tác, công khai theo phân loại tổ chức |
| SLA/SLO hoặc mức ưu tiên | Mức ảnh hưởng nếu kho không sẵn sàng |
| Status và last reviewed | Đang dùng, chuyển đổi, ngừng sử dụng; lần rà soát gần nhất |

Không phải mọi trường đều dùng cho mọi loại repository. Proxy cần `upstream URL` và owner quản lý nguồn; group cần `members` và chính sách chọn thứ tự; hosted cần owner artifact/publisher và deployment policy.

### 7.2. Ví dụ hồ sơ khai báo

Một mô hình biểu diễn minh họa trong tài liệu nội bộ:

~~~yaml
repository:
  name: maven-platform-releases
  format: maven2
  type: hosted
  purpose: "Bản phát hành Maven của nhóm nền tảng"
  ownerTeam: platform-libraries
  operatorTeam: platform-infrastructure
  publicUrl: "https://nexus.example.internal/repository/maven-platform-releases/"
  readGroup: maven-platform-public
  artifactNamespace:
    - com.example.platform
  publisherRole: ci-platform-maven-publisher
  consumerAccess: authenticated-internal
  deploymentPolicy: "disable-redeploy"
  retentionClass: long-lived-release
  criticality: high
  lifecycleStatus: active
  lastReviewed: "2026-11-30"
~~~

Đây là **định dạng minh họa cho một bản ghi đăng ký**; không phải API payload hay tệp cấu hình Nexus có thể đưa vào hệ thống để tự động tạo repository. Trường `deploymentPolicy` mang ý nghĩa chính sách mong muốn; khi triển khai phải kiểm tra lựa chọn và tên thuộc tính thật của Nexus.

### 7.3. Đối chiếu sổ đăng ký với cấu hình thật

Định kỳ kiểm tra những trường quan trọng:

- Repository có còn tồn tại với **đúng tên, format, type** đã ghi không?
- Public URL có thực sự hoạt động từ runner CI và client không?
- Hosted có đúng version/deployment policy, blob store và quyền publish đã duyệt không?
- Group có đúng member và thứ tự dự kiến không?
- Proxy có upstream hợp lệ, cơ chế xác thực và chính sách cache đã thống nhất không?
- Owner và kênh hỗ trợ có còn hoạt động không?
- Retention có làm mất package cần rollback không?
- Có repository nào đang được sử dụng nhưng chưa đăng ký hoặc không còn owner không?

Sự lệch giữa tài liệu và cấu hình nên được xử lý qua quy trình thay đổi có kiểm soát. Không lấy tên repository làm bằng chứng duy nhất về quyền hay chính sách thật.

## 8. Đặt tên và quyền truy cập phải đi cùng nhau

Naming và ownership tạo ra kỳ vọng, nhưng **Nexus privilege/role mới là cơ chế thực thi**. Trong một môi trường nhiều nhóm, ví dụ:

| Danh tính | Cần làm gì | Phạm vi quyền nên có |
| --- | --- | --- |
| Developer consumer | Resolve package nội bộ và dependency cần thiết | Read/browse trên group và repository liên quan theo thiết kế |
| `ci-platform-maven-publisher` | Publish release/snapshot Maven của platform | Ghi đúng hosted được cấp, không xóa release |
| `ci-frontend-npm-publisher` | Publish package npm của frontend | Ghi vào `npm-frontend-hosted`, không ghi kho Maven/Docker |
| `ci-commerce-docker-publisher` | Push image commerce | Push vào `docker-commerce-hosted` qua connector đúng |
| Nexus operator | Quản trị cấu hình, backup, restore, xử lý lỗi | Quyền admin trong phạm vi vận hành theo quy định |

Tên service account chỉ là ví dụ; quyền thực tế phải đối chiếu với các privilege cụ thể của Nexus, format và loại repository. Nếu CI chỉ cần upload, không cấp quyền `delete`, sửa cấu hình kho hoặc admin toàn hệ thống.

Với kho dùng chung, cần kiểm tra cả **quyền đọc qua group** và quyền trên thành viên mà cơ chế bảo mật của bản Nexus yêu cầu. Nếu người dùng nhìn thấy kết quả Search khác nhau, cần xem xét quyền trước khi cho rằng package bị thiếu.

### 8.1. Chính sách phát hành và retention theo loại

| Repository | Quy tắc điển hình | Chủ sở hữu quyết định |
| --- | --- | --- |
| `maven-platform-releases` | Release bất biến, giữ theo vòng đời sản phẩm | Artifact owner xác nhận bản còn dùng; repository owner duyệt retention |
| `maven-platform-snapshots` | Cho phép snapshot thay đổi; cleanup bản cũ phù hợp | Producer/consumer xác nhận yêu cầu test, owner duyệt chính sách |
| `maven-central-proxy` | Cache/TTL và cleanup theo nhu cầu tải | Owner dịch vụ cân nhắc phụ thuộc upstream và năng lực lưu |
| `npm-frontend-hosted` | Bảo vệ phiên bản package được dùng trong lockfile | Frontend/package owner |
| `docker-commerce-hosted` | Giữ image/digest gắn với release còn triển khai | Ứng dụng owner cùng release manager |

Nexus có khả năng quản lý cleanup policy và scheduled tasks tùy phiên bản/loại kho. Việc xóa component và thu hồi dung lượng blob store có thể là các bước khác nhau. **Không đổi retention chỉ dựa trên tên**; xem metadata sử dụng thực tế và yêu cầu rollback.

## 9. Quy trình tạo repository mới

Quy trình này giúp tránh trùng lặp và bảo đảm repository có người chịu trách nhiệm ngay từ đầu.

### Bước 1 — Gửi nhu cầu

Nhóm yêu cầu cung cấp format, package namespace, mục đích (đọc, publish, proxy upstream), dự kiến producer/consumer, dung lượng, retention, độ nhạy dữ liệu và owner. Ví dụ:

~~~text
Team:             Platform Libraries
Format:           Maven 2
Namespace:        com.example.platform
Need:             Releases, snapshots, Maven Central dependencies
Producer:         CI platform-libraries
Consumers:        Java services nội bộ
Retention:        Release dài hạn; snapshot có cleanup
Owner contact:    #platform-libraries
~~~

### Bước 2 — Kiểm tra có thể tái sử dụng kho hiện hữu không

Đầu tiên hỏi liệu gói có thể dùng hosted hoặc group đang hoạt động với cùng phân quyền và lifecycle. Nếu có, thêm producer/consumer theo quy trình thay vì tạo repository mới chỉ để có một tên riêng.

Nếu cần tách, xác định ranh giới: ai được ghi, dữ liệu có mức tin cậy nào, giữ bao lâu, upstream nào và phải tách nhóm người dùng ra sao.

### Bước 3 — Duyệt tên và URL

Áp dụng quy ước:

~~~text
Format = maven
Scope  = platform
Purpose = releases

Repository name = maven-platform-releases
Public URL = https://nexus.example.internal/repository/maven-platform-releases/
~~~

Kiểm tra tên chưa được dùng và không gây nhầm với kho khác. Ghi rõ endpoint consumer group và hosted publish trong bản ghi đăng ký. Với Docker, duyệt thêm registry hostname và connector/route `/v2/`.

### Bước 4 — Thiết lập policy và owner

Owner duyệt phạm vi producer/consumer, bất biến release, cleanup, bảo vệ thông tin xác thực. Operator triển khai cấu hình repository, blob store, upstream/group members, quyền và kết nối TLS. Với một release Maven, cần kiểm soát policy để tránh ghi đè cùng một phiên bản đã công bố.

### Bước 5 — Kiểm thử bằng client thật

Kiểm tra từ môi trường đại diện: Maven resolve/deploy, npm install/publish hoặc Docker pull/push. Kiểm tra tài khoản consumer không thể ghi, tài khoản publisher không thể ghi kho ngoài phạm vi, và artifact có đúng metadata/checksum cần thiết.

### Bước 6 — Công bố và bàn giao

Công bố sổ đăng ký, URL, ví dụ cấu hình client và kênh hỗ trợ. Owner xác nhận đã nhận trách nhiệm; service operator ghi nhận kiểm tra giám sát, backup và tác động tới dung lượng. Chỉ xem là hoàn thành khi producer và ít nhất một consumer chạy thành công.

~~~mermaid
flowchart TD
  A["Nhu cầu mới"] --> B{"Có thể dùng kho hiện tại?"}
  B -->|"Có"| C["Cấp quyền / chuẩn hóa client"]
  B -->|"Không"| D["Duyệt name, type, URL, owner"]
  D --> E["Cấu hình policy, security, storage"]
  E --> F["Thử publish và consume"]
  C --> F
  F --> G{"Thử nghiệm đạt?"}
  G -->|"Không"| H["Sửa cấu hình và kiểm tra lại"]
  H --> F
  G -->|"Có"| I["Đăng ký và công bố endpoint"]
~~~

## 10. Đổi tên repository, chuyển owner và thay endpoint

Sau khi nhiều nhóm dùng Nexus, repository name và URL trở thành **giao diện kỹ thuật có phụ thuộc bên ngoài**. Không thể xem một thao tác đổi tên kho chỉ là làm đẹp giao diện.

### 10.1. Vì sao thay URL có tác động lớn?

Ví dụ nhóm đang sử dụng URL:

~~~text
https://nexus.example.internal/repository/maven-platform-public/
~~~

Nó có thể xuất hiện trong:

- Maven `settings.xml` của developer và runner CI.
- Cấu hình Gradle hoặc build tool khác.
- Tài liệu setup và template pipeline.
- Cấu hình cache hoặc artifact proxy cấp trên.
- Script kiểm tra vận hành và danh sách allowlist network.
- Các biến môi trường và secret mapping.

Với Docker, thay hostname registry còn ảnh hưởng trực tiếp **image reference** được sử dụng trong manifest triển khai và secret đăng nhập. Việc chuyển Docker registry endpoint vì thế phải xem cả pipeline build, Helm/Kubernetes manifests và cơ chế image pull.

Không giả định có thể đổi tên trực tiếp trong Nexus hoặc một bản sao URL cũ sẽ tự chuyển hướng đúng. Khả năng rename/migrate tùy phiên bản và format; lên kế hoạch bằng **endpoint mới, phép thử và giai đoạn chuyển đổi** thay vì phụ thuộc một thao tác UI chưa được xác minh.

### 10.2. Quy trình chuyển đổi có kiểm soát

1. **Lập danh sách phụ thuộc:** producer, consumer, group members, mirror/registry config, tài khoản, pipeline, manifest deployment.
2. **Ghi lại trạng thái ban đầu:** URL, owner, policy, danh sách phiên bản và checksum/digest của artifact quan trọng.
3. **Chuẩn bị đích mới:** tạo repository/endpoint theo quy ước mới nếu thực sự cần; xác minh format, type, policy và quyền.
4. **Đối chiếu dữ liệu:** bảo đảm package quan trọng có thể tải đúng nội dung. Với release bất biến, so checksum/digest và metadata; không publish byte khác dưới cùng một tọa độ.
5. **Chuyển consumer theo đợt:** thử từ runner sạch, môi trường phát triển rồi rollout tới các nhóm. Theo dõi `404`, `401`, `403`, tốc độ build và lỗi dependency.
6. **Chuyển producer đúng thời điểm:** bảo vệ chống publish song song cùng version sang hai nơi không thống nhất.
7. **Đóng endpoint cũ khi không còn phụ thuộc:** có kế hoạch quay lại và owner phê duyệt việc ngừng sử dụng.

Nếu chỉ **thay owner team**, thường chỉ cần cập nhật đăng ký, nhóm liên hệ, vai trò duyệt và quyền thích hợp; không nên đổi repository name/URL chỉ để phản ánh cơ cấu tổ chức.

### 10.3. Tránh xung đột component trong group

Giả sử cùng tọa độ Maven:

~~~text
com.example.platform:shared-api:1.4.0
~~~

xuất hiện ở hai hosted repository với byte khác nhau. Khi cả hai được thêm vào một group, việc resolve có thể phụ thuộc thứ tự và cơ chế xử lý của phiên bản Nexus. Đây là **xung đột nguồn dữ liệu**, không thể chữa bằng cách đổi tên repository rồi bỏ qua sự khác biệt.

Trước khi thay thành viên group hoặc thực hiện migration, phải so sánh tọa độ và checksum của bản release quan trọng. Không thiết kế hai pipeline độc lập có thể ghi hai nội dung khác nhau dưới cùng một release version.

## 11. Từ quy ước tới quản trị vận hành

### 11.1. Sao lưu và khôi phục

Repository registry cần mô tả **đối tượng phải khôi phục** và mức ưu tiên. Backup Nexus không chỉ là một thư mục file JAR; cần tính đến metadata/database, blob store và cấu hình dịch vụ có thể tái tạo nhất quán theo hướng dẫn phiên bản đang dùng.

Trong thử nghiệm restore, kiểm tra:

- Các repository name, format và type khôi phục đúng.
- Group members, upstream proxy, deployment/cleanup policy còn phù hợp.
- Blob store và metadata khớp nhau; asset tiêu biểu có checksum/digest đúng.
- Tài khoản/role và đường truy cập client được thiết lập trở lại an toàn.
- Maven/npm/Docker client có thể tải artifact tiêu biểu qua **public endpoint đã công bố**.

Nếu môi trường khôi phục dùng hostname tạm, phải có phương án cập nhật DNS/proxy theo kế hoạch để giữ hợp đồng URL với consumer khi vận hành trở lại.

### 11.2. Giám sát theo owner

Ngoài giám sát tiến trình Nexus, cần có cách xác định **owner khi lỗi gắn với một repository**:

| Tín hiệu | Điều tra ban đầu | Owner xử lý chính |
| --- | --- | --- |
| Maven publish `403` | CI account, privilege, hosted đích | Service operator và repository owner |
| Maven release redeploy bị từ chối | Version trùng, deployment policy | Artifact owner và repository owner |
| Npm package mất khỏi Search | Filter, quyền, chỉ mục, trạng thái upstream | Owner artifact cùng operator |
| Docker pull qua group `404` | Image/tag, members, connector, quyền | Owner image và operator |
| Proxy upstream lỗi | URL upstream, DNS, TLS, rate limit, cache | Service operator; repository owner xác định tác động |
| Blob store tăng dung lượng | Retention, số build, snapshots và cache | Operator cùng repository owner |

Mọi sự cố nên ghi: repository name, format, type, public URL, client, thời điểm, HTTP status, tọa độ gói/image, tài khoản vai trò (không tiết lộ secrets) và owner. Cấu trúc tên ổn định giúp liên hệ nhanh khi có hàng trăm repository.

### 11.3. Rà soát định kỳ

Một vòng kiểm tra định kỳ có thể đặt theo chu kỳ phù hợp tổ chức (ví dụ mỗi quý):

- Có repository nào không còn producer hoặc consumer và cần đưa vào quy trình ngừng sử dụng không?
- Mỗi repository còn owner, người thay thế và kênh hỗ trợ hoạt động không?
- Quyền của tài khoản CI còn gắn đúng nhóm và đúng hosted không?
- URL công khai có đang được dùng đúng trong template của các dự án không?
- Snapshot/preview và proxy cache có tăng vượt dự báo không?
- Có artifact phục vụ production nào nằm trong kho sắp bị dọn không?
- Backup/restore test còn đáp ứng RPO/RTO đã cam kết không?

Rà soát không có nghĩa tự động xóa kho “không truy cập gần đây”. Một release lâu không tải vẫn có thể cần cho rollback hoặc tái tạo một bản phát hành theo chính sách lưu giữ.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đặt `repo1`, `releases2`, `newrepo` | Người mới không biết kho dùng cho ai hoặc mục đích gì | Dùng format-scope-purpose và registry |
| Tên repository gắn với cá nhân | Đổi nhân sự dẫn tới tên và owner sai | Gắn với team/domain ổn định |
| Dùng một URL group cho cả resolve và publish | Build có thể tải được nhưng deploy thất bại | Công bố riêng endpoint read và write |
| Dùng tên Nexus repo làm Maven groupId/npm scope | Package identity khó quản lý và gây nhầm lẫn | Thiết kế namespace package độc lập |
| Đưa cổng backend `:8081` vào mọi pipeline | Đổi triển khai hạ tầng phải sửa hàng loạt client | Dùng DNS + HTTPS URL công khai ổn định |
| Đưa `/repository/docker-hosted/` làm tên Docker registry | Docker client không nói chuyện đúng endpoint V2 | Dùng Docker connector/hostname registry |
| Tạo một hosted cho mỗi package dù cùng policy | Tăng đáng kể chi phí quyền, cấu hình, cleanup | Tái sử dụng repository khi có thể |
| Gộp tất cả hosted/proxy vào group chung | Mơ hồ trust boundary, khả năng xung đột package | Thiết kế member theo mục đích và consumer |
| Đặt `public` rồi mặc định cho anonymous read | Rủi ro lộ artifact nội bộ | Quyền do RBAC quyết định, tên chỉ diễn đạt mục đích |
| Không đăng ký owner và escalation | Sự cố hoặc thay retention không ai phê duyệt | Owner team và liên hệ bắt buộc |
| Đổi tên/URL mà không kiểm tra dependent clients | CI/CD và deployment lỗi diện rộng | Inventory, thử nghiệm, rollout theo đợt |
| Ghi đè release đã dùng | Không thể tái hiện đúng artifact và rollback | Release bất biến, version mới cho thay đổi |

## 13. Bài thực hành: thiết kế repository catalog cho một công ty

**Bối cảnh:** công ty có ba nhóm: Platform viết thư viện Java; Frontend phát hành package npm; Commerce triển khai Docker image. Các nhóm cần một Nexus Repository dùng chung. CI của mỗi nhóm phải publish được artifact của mình, còn client của nhóm khác chỉ cần đọc các package được phép. Nhóm hạ tầng vận hành dịch vụ Nexus và cung cấp HTTPS qua `nexus.example.internal`.

### Yêu cầu A — Thiết kế repository

Đề xuất tối thiểu:

1. Hai hosted Maven để tách release và snapshot, một Maven Central proxy, một Maven group.
2. Một npm hosted, một npm proxy và một npm group.
3. Một Docker hosted và một Docker group; cân nhắc Docker proxy nếu thực sự cần cache upstream.
4. Name theo quy ước **format-scope-purpose**.
5. Ghi rõ kho nào nhận publish và kho nào là endpoint đọc.

Một bảng khởi đầu tham khảo:

| Repository | Type | Owner đề xuất | Public consumer/publisher |
| --- | --- | --- | --- |
| `maven-platform-releases` | hosted | Platform Libraries | Publisher ghi; group đọc |
| `maven-platform-snapshots` | hosted | Platform Libraries | Publisher ghi; group đọc theo policy |
| `maven-central-proxy` | proxy | Platform Infrastructure | Consumer qua Maven group |
| `maven-platform-public` | group | Platform Infrastructure | Maven consumer |
| `npm-frontend-hosted` | hosted | Frontend | npm publisher ghi |
| `npm-npmjs-proxy` | proxy | Platform Infrastructure | npm consumer qua group |
| `npm-frontend-public` | group | Platform Infrastructure | npm consumer |
| `docker-commerce-hosted` | hosted | Commerce | Docker publisher push |
| `docker-commerce-read` | group | Platform Infrastructure | Docker consumer pull |

Đây là một phương án, không phải số kho bắt buộc. Nếu nhóm Commerce cần cache Docker Hub, thêm `docker-dockerhub-proxy` với owner và upstream rõ ràng.

### Yêu cầu B — Hoàn thiện URL và quyền

Từ bảng, xác định:

- URL Maven **read** và URL Maven **release/snapshot write**.
- URL npm **install** và **publish**.
- Hostname Docker **pull** và **push**, cổng công khai 443 và connector/route backend tương ứng.
- Role của từng publisher và consumer; kiểm chứng tài khoản nhóm A không thể ghi kho nhóm B.
- Owner chịu trách nhiệm nội dung package, owner phê duyệt chính sách và operator thực hiện thay đổi.

### Yêu cầu C — Kiểm tra bằng client

Chọn một artifact tiêu biểu:

~~~text
Maven:  com.example.platform:shared-api:1.4.0
npm:    @platform/ui-kit@2.1.0
Docker: docker-push.example.internal/team/api:1.4.0
~~~

Hãy chỉ ra client nào tải từ group, client nào publish vào hosted, đường dẫn/registry nào sẽ dùng và loại bằng chứng cần lưu: pipeline run, response, tọa độ/digest, checksum, account/role kiểm thử. Tên package, version và URL là ví dụ, không yêu cầu publish lên một dịch vụ thật nếu chưa có môi trường lab được cấp quyền.

### Yêu cầu D — Xử lý thay đổi tổ chức

Sau sáu tháng, Platform Libraries đổi tên nhóm thành Core Developer Experience. Repository đã có 80 dự án đang dùng.

Hãy nêu quyết định về tên `maven-platform-releases`, URL nhóm đang dùng, cách cập nhật owner/contact, các chính sách cần rà soát và điều kiện nào mới thực sự biện minh việc chuyển endpoint. Một phương án hợp lý là **giữ URL ổn định**, cập nhật thông tin ownership và quyền khi cần, rồi chỉ di chuyển nếu có yêu cầu kiến trúc cụ thể và kế hoạch migration được kiểm chứng.

## 14. Checklist nghiệm thu quy ước repository

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| Tên repository theo quy tắc thống nhất | Danh sách name, format, type, scope và purpose |
| Không nhầm tên kho với package namespace | Maven groupId, npm scope, Docker image path được định nghĩa riêng |
| URL công khai ổn định | DNS, TLS, routing và ví dụ client thành công |
| Endpoint đọc và ghi được tách | Group đọc, hosted publish theo từng định dạng |
| Docker registry có endpoint đúng | Kiểm tra `/v2/`, hostname/connector, push/pull |
| Owner và operator rõ ràng | Team, contact, escalation, quyền phê duyệt |
| Quyền đúng phạm vi | Consumer không publish; publisher không ghi ngoài kho được cấp |
| Retention và bất biến có chủ sở hữu | Release/snapshot/cache/image có policy được duyệt |
| Group/proxy được mô tả | Member, order, upstream và lý do sử dụng |
| Repository registry được rà soát | Cấu hình thật trùng khớp bản ghi |
| Thay đổi URL có quy trình | Inventory phụ thuộc, kiểm chứng, rollout và phương án quay lại |
| Backup/restore xét cả cấu hình URL | Thử restore và tải package tiêu biểu thành công |

### Câu hỏi tự đánh giá

1. Tại sao tên một Nexus repository có thể trở thành **hợp đồng API** với các dự án đang build?
2. Tại sao không nên đổi tên kho mỗi khi nhóm sở hữu đổi tên?
3. Một thư viện Maven có thể thuộc namespace `com.example.platform` nhưng nằm trong repository `maven-platform-releases` được không? Hai tên dùng để làm gì?
4. Sự khác nhau giữa owner của artifact, owner repository và Nexus operator là gì?
5. Vì sao Maven/npm client thường dùng đường dẫn `/repository/<name>/` trong khi Docker client cần registry hostname/connector phù hợp?
6. Khi có nhiều nhóm cùng dùng group, làm thế nào hạn chế xung đột gói và việc cấp quyền quá rộng?
7. Trước khi thay endpoint của một kho đang có production consumer, cần thu thập bằng chứng và kế hoạch nào?
8. Vì sao policy retention phải có chủ sở hữu và yêu cầu rollback rõ ràng ngay từ khi tạo repository?

**Tiêu chí hoàn thành:** người học có thể lập một **repository catalog** gồm tên, định dạng, loại, URL công khai, producer/consumer, chủ sở hữu, quyền và retention; chỉ ra endpoint đọc/ghi đúng cho Maven/npm/Docker; và trình bày quy trình kiểm tra an toàn khi tạo kho hoặc đổi tên/URL trên dịch vụ Nexus dùng chung.
