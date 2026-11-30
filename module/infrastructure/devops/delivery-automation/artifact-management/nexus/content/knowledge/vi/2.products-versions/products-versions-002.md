# Phân biệt Nexus Repository 3 với tài liệu Nexus Repository 2 cũ

## 1. Vì sao phải phân biệt hai thế hệ Nexus?

**Sonatype Nexus Repository** là dịch vụ quản lý artifact trong chuỗi build và phát hành: lưu gói nội bộ, làm bộ nhớ đệm cho kho bên ngoài, phân phối phiên bản đã kiểm soát và cung cấp điểm truy cập ổn định cho Maven, npm, Docker và các hệ sinh thái khác. Trong thực tế vận hành DevOps, người học thường tìm được nhiều hướng dẫn có tên “Nexus Repository Manager” nhưng viết cho **Nexus Repository 2 (NXRM2)**, trong khi hệ thống đang chạy **Nexus Repository 3 (NXRM3)**.

Đây là hai thế hệ kiến trúc khác nhau, không phải hai giao diện gần giống nhau của cùng một phần mềm. Những ý tưởng cốt lõi như *hosted*, *proxy* và *group* vẫn hữu ích, nhưng đường dẫn truy cập, REST API, mô hình lưu trữ, quyền truy cập và một số quy trình phát hành đã thay đổi. Sao chép nguyên một lệnh hoặc đường dẫn từ tài liệu NXRM2 có thể dẫn đến `404`, `401/403`, cấu hình sai CI/CD hoặc phương án sao lưu thiếu dữ liệu.

**Mốc vòng đời:** Sonatype chính thức kết thúc vòng đời Nexus Repository 2 vào **30/06/2025** và không còn phát hành tính năng hoặc bản sửa lỗi cho dòng này. Tài liệu NXRM2 vì vậy nên được xem là nguồn tham khảo lịch sử khi phân tích hệ thống cũ, không phải hướng dẫn mặc định cho triển khai mới. [Nguồn: Sonatype – Nexus Repository 2 Sunsetting Information](https://help.sonatype.com/en/sonatype-nexus-repository-2-sunsetting-information.html).

Sau bài học, bạn có thể:

1. Nhận ra tài liệu đang mô tả NXRM2 hay NXRM3 qua URL, API, giao diện và thuật ngữ.
2. Đối chiếu cấu hình repository, lưu trữ, phân quyền và thao tác CI/CD giữa hai thế hệ.
3. Điều chỉnh ví dụ Maven, npm, Docker từ tài liệu cũ sang endpoint đúng của NXRM3.
4. Lập danh sách những điểm phải kiểm thử trước khi di trú NXRM2 sang NXRM3.

## 2. Bảng đối chiếu nhanh

| Khía cạnh | Nexus Repository 2 (tài liệu cũ) | Nexus Repository 3 (hệ thống hiện đại) | Tác động khi thực hành |
|---|---|---|---|
| Kiến trúc | Dòng sản phẩm cũ, mô hình dữ liệu và tính năng riêng | Thiết kế lại kiến trúc và mô hình quản lý component | Không coi “nâng số phiên bản” là giữ nguyên mọi thiết lập |
| URL ứng dụng mặc định | Thường chạy với context path `/nexus` | Thường chạy ở context path gốc `/` | Kiểm tra base URL do hệ thống triển khai thực tế cung cấp |
| URL Maven repository | `/nexus/content/repositories/<id>` | `/repository/<name>` | Đổi URL trong `settings.xml`, `pom.xml` và job CI |
| URL group | `/nexus/content/groups/<id>` | `/repository/<group-name>` | Cập nhật endpoint dùng để tải dependency |
| REST API quản trị | Nhiều ví dụ dùng `/service/local/...` | REST API điển hình dưới `/service/rest/v1/...`, có OpenAPI/Swagger | Viết lại cách gọi API và cách xử lý dữ liệu trả về |
| Cấu trúc dữ liệu artifact | Nội dung thường được quản lý theo cấu trúc thư mục repository | Quản lý *component*, *asset*, metadata trong database và nội dung nhị phân trong *blob store* | Không thao tác trực tiếp các file bên trong blob store |
| Giao diện quản trị | Màn hình, menu, biểu tượng và thuật ngữ NXRM2 | Có *Classic UI* hoặc *Nexus One UI* tùy bản phát hành/cấu hình | Làm theo tên chức năng, kiểm tra phiên bản và UI thực tế |
| Hệ sinh thái gói | Nặng về Maven và các định dạng/plugin của thời NXRM2 | Hỗ trợ nhiều hệ sinh thái như Maven, npm, Docker, PyPI, NuGet, raw... tùy phiên bản và edition | Chọn đúng **format** trước khi tạo repository |
| Quyền theo đường dẫn | Tài liệu NXRM2 thường nhắc *Repository Targets* | *Content Selectors* và privilege tương ứng | Phải thiết kế lại biểu thức và vai trò quyền |
| Staging/promote | Có mô hình *Staging Suite* của NXRM2 | Staging/tagging/API theo khả năng của edition; quy trình không tương đương 1:1 | Thiết kế lại bước phê duyệt/phát hành |
| Proxy và routing | Có các quy tắc routing riêng của NXRM2 | Routing rules của NXRM3 có ngữ nghĩa, vị trí áp dụng khác | Không chép lại quy tắc cũ nguyên xi |
| Tự động dọn kho | Scheduled tasks và cơ chế dọn theo tính năng cũ | Cleanup policies, cleanup tasks và quản lý xóa dữ liệu blob | Kiểm tra chu kỳ thu hồi dung lượng thực tế |
| Plugin/tích hợp | API và extension theo kiến trúc NXRM2 | Extension/API theo NXRM3 và giới hạn từng bản | Plugin hoặc script NXRM2 không tương thích tự động |

**Lưu ý về phiên bản:** “Nexus Repository 3” bao trùm rất nhiều minor release. Một tính năng xuất hiện trong tài liệu NXRM3 cũng có thể không có trong bản 3.x đang chạy, hoặc đã thay đổi ở bản mới hơn. Cần kiểm tra **số phiên bản cụ thể, edition (Community/Pro), kiểu triển khai (self-hosted/cloud) và giao diện** trước khi áp dụng.

## 3. Nhận biết tài liệu NXRM2 trong vòng 30 giây

Một tài liệu có khả năng viết cho NXRM2 nếu xuất hiện một hoặc nhiều dấu hiệu sau:

- URL mặc định bắt đầu bằng `http://localhost:8081/nexus/` và có phần `/content/repositories/` hoặc `/content/groups/`.
- Ví dụ quản trị sử dụng `/service/local/repositories` hay cấu trúc API `/service/local/...`.
- Hướng dẫn tìm *Repository Targets*, *Staging Suite* kiểu cũ, *Virtual/Shadow Repositories*, hoặc plugin chỉ dành cho NXRM2.
- Ảnh chụp giao diện có cách bố trí menu và hộp thoại đặc trưng của Nexus Repository Manager 2.
- Phần cấu hình kho yêu cầu chép artifact trực tiếp vào thư mục lưu trữ của NXRM2, hoặc phụ thuộc vào file cấu hình/đường dẫn riêng của phiên bản 2.

Ngược lại, ví dụ về `/repository/<repo>`, `/service/rest/v1`, `Blob Stores`, `Content Selectors`, `Components` hoặc `Assets` thường hướng đến NXRM3. Đây là **dấu hiệu nhận diện**, chưa đủ để kết luận toàn bộ hướng dẫn phù hợp với bản 3.x của bạn.

Quy trình kiểm tra một bài viết trước khi làm theo:

1. Xem tiêu đề, phiên bản và ngày cập nhật; phát hiện mọi tên `Nexus 2`, `NXRM2`, `Repository Manager 2.x`.
2. Tìm URL và API trong ví dụ. Nếu thấy `/service/local/` hoặc `/content/repositories/`, khoanh vùng các lệnh cần chuyển đổi.
3. Đối chiếu tên menu và chức năng trong **chính giao diện** máy chủ đang dùng.
4. Tra REST API/Swagger và tài liệu theo release của NXRM3 trước khi thay lệnh quản trị.
5. Thử ở môi trường kiểm thử với tài khoản hạn chế quyền trước khi cập nhật pipeline sản xuất.

## 4. URL: cùng một artifact nhưng không cùng đường dẫn

Giả sử có repository Maven tên `maven-releases` và group tổng hợp tên `maven-public`. Với cùng host `nexus.example.com`, hai thế hệ có các đường dẫn *mặc định điển hình*:

| Mục đích | Ví dụ NXRM2 | Ví dụ NXRM3 |
|---|---|---|
| Repository được quản lý | `https://nexus.example.com/nexus/content/repositories/maven-releases/` | `https://nexus.example.com/repository/maven-releases/` |
| Group dùng tải dependency | `https://nexus.example.com/nexus/content/groups/maven-public/` | `https://nexus.example.com/repository/maven-public/` |
| API quản trị | `https://nexus.example.com/nexus/service/local/...` | `https://nexus.example.com/service/rest/v1/...` |
| Tài liệu API | Hướng dẫn API legacy của NXRM2 | Swagger/OpenAPI của phiên bản NXRM3 đang chạy |

Với Maven, đường dẫn của một asset trong repository sẽ tiếp tục nằm sau phần endpoint repo:

```text
# Repository endpoint của NXRM3
https://nexus.example.com/repository/maven-releases/

# Ví dụ một asset Maven bên dưới endpoint đó
https://nexus.example.com/repository/maven-releases/com/acme/payment-api/1.4.2/payment-api-1.4.2.jar
```

**Không áp dụng quy tắc URL của Maven cho Docker.** Docker client gọi Registry API từ gốc `/v2/` của registry hostname/port; phần cấu hình Docker được trình bày riêng ở mục 7.

### Có thể giữ lại URL kiểu NXRM2 không?

Trong một số cấu hình di trú, NXRM3 có capability **`NXRM2 style URLs`** để đáp ứng lại các URL repository/group kiểu cũ. Sonatype yêu cầu xét cả **context path** tương thích, ví dụ đặt `nexus-context-path=/nexus` nếu muốn giữ cấu trúc cũ.

Đó là cơ chế chuyển tiếp có điều kiện, **không phải** cam kết rằng mọi URL NXRM2 sẽ chạy trên NXRM3. Đặc biệt:

- Không chuyển đổi được REST API `/service/local/...` sang API NXRM3.
- Không bao gồm mọi URL duyệt repository cũ.
- Cần kiểm tra capability, context path và reverse proxy tại môi trường thực tế.
- Về lâu dài nên sửa cấu hình khách hàng để gọi endpoint NXRM3 trực tiếp.

Tham khảo: [Sonatype – Upgrade Wizard: Legacy URL Paths](https://help.sonatype.com/en/nexus-repository-3-upgrade-wizard.html) và [Sonatype Support – Enable Nexus 2 URL Paths in Nexus 3](https://support.sonatype.com/hc/en-us/articles/39325029843219-Repository-How-to-enable-Nexus-2-URL-paths-in-Nexus-3).

## 5. Những khái niệm giữ nguyên và những khái niệm đổi nghĩa

### 5.1. Hosted, proxy, group vẫn là ba nền tảng

| Loại repository | Vai trò | Ví dụ sử dụng |
|---|---|---|
| **Hosted** | Nhận và lưu gói do tổ chức xuất bản | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Tải, lưu cache và phân phối gói từ upstream | `maven-central` trỏ Maven Central, `npm-proxy` trỏ npm registry |
| **Group** | Cung cấp một endpoint đọc tổng hợp từ các member phù hợp | `maven-public` gồm hosted và proxy; `npm-group` gồm hosted và proxy |

```mermaid
flowchart LR
    CI[Build / CI] -->|publish| H[Hosted repository]
    DEV[Developer / CI] -->|download| G[Group repository]
    G --> H
    G --> P[Proxy repository]
    P --> U[Upstream registry]
```

Điểm quan trọng khi áp dụng tài liệu cũ: tên *hosted/proxy/group* có thể giống, nhưng **phải tạo repository theo format**. Maven group không thay thế npm group; Docker cần registry endpoint đúng giao thức. Group chủ yếu phục vụ truy xuất nội dung; việc publish thông thường hướng vào hosted repository theo format. Đừng dùng group như đích publish mặc định.

### 5.2. Component khác asset; blob store khác database

NXRM3 phân biệt:

- **Component:** gói logic được định danh bằng tọa độ của hệ sinh thái; ví dụ Maven `com.acme:payment-api:1.4.2`.
- **Asset:** tệp hoặc đối tượng thuộc component, ví dụ `payment-api-1.4.2.jar`, `payment-api-1.4.2.pom` và các tệp liên quan. Một component có thể có nhiều asset.
- **Blob store:** nơi lưu dữ liệu nhị phân của asset; có thể là lưu trữ file hoặc loại lưu trữ được phiên bản/edition hỗ trợ.
- **Database:** lưu thông tin cấu hình, metadata và ánh xạ quản lý nội dung (với NXRM3 hiện đại sử dụng H2 hoặc PostgreSQL theo mô hình triển khai).

Ví dụ: một bản Maven release có cả JAR, POM và sources JAR. Số **asset** có thể lớn hơn số **component**. Với Docker, quan hệ giữa manifest, tag và layer càng khiến việc đếm file vật lý không đại diện cho số image phiên bản logic.

Điều này tác động trực tiếp tới vận hành:

1. Không tự copy, đổi tên, xóa file trong `<data-dir>/blobs` để “sửa” package; ứng dụng cần metadata nhất quán với blob.
2. Khi sao lưu và khôi phục, phải bảo đảm **database và blob stores khớp cùng trạng thái**; sao lưu riêng database không đủ để khôi phục artifact.
3. Khi dung lượng đĩa chưa giảm sau cleanup, kiểm tra tiến trình soft delete và compact blob store, thay vì xóa thủ công.
4. Khi điều tra lỗi `404` hoặc mất component, xem cả permission, repository endpoint, metadata và trạng thái lưu trữ.

Nguồn: [Sonatype – Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html), [How Components Are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html) và [Changes During Upgrade](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).

### 5.3. Nội dung tài liệu cũ không thể quy đổi từng nút bấm

Một số cặp khái niệm hữu ích khi tra cứu:

| Từ khóa NXRM2 | Hướng xử lý trong NXRM3 |
|---|---|
| `Repository Targets` | Xem `Content Selectors` và quyền repository/content selector; chuyển đổi biểu thức có kiểm thử |
| `Repository ID` và tên hiển thị riêng | Kiểm tra **name** của repository NXRM3, vì tên này tham gia URL truy cập |
| `Staging Suite`, `Staging Repository` | Thiết kế lại luồng staging/promote theo khả năng thực tế của NXRM3, tagging/API hoặc pipeline CI/CD |
| `Virtual/Shadow Repository` | Kiểm tra Feature Equivalency Matrix; không giả định có loại repository thay thế tương đương |
| `Automatic Routing` hoặc routing theo group | Xem routing rules của NXRM3 và cấu hình trên proxy repository |
| Script gọi `/service/local` | Dùng REST API hiện hành, cập nhật xác thực, tham số và JSON trả về |
| Plugin cài cho NXRM2 | Kiểm tra plugin thay thế được hỗ trợ trên release NXRM3 tương ứng |

Ví dụ, quyền “chỉ đọc package thuộc đường dẫn của một nhóm” nên được thiết kế bằng content selector phù hợp với format/path, rồi gắn privilege và role. Không được chép nguyên biểu thức chính quy dùng trong Repository Targets của NXRM2 và coi đó là cú pháp Content Selector Expression Language (CSEL).

## 6. REST API và phân quyền: hai chỗ dễ làm hỏng automation

### 6.1. REST API

Tài liệu NXRM2 có thể minh họa:

```http
GET /nexus/service/local/repositories
```

Đối với NXRM3, điểm bắt đầu thực tế là OpenAPI/Swagger của instance. Một ví dụ phổ biến để liệt kê repository là:

```http
GET /service/rest/v1/repositories
```

Hoặc kiểm tra bằng `curl` nếu người gọi có quyền phù hợp:

```bash
# NEXUS_BASE là URL gốc của instance NXRM3, không chứa /repository/...
# NEXUS_USER và NEXUS_PASSWORD được cung cấp qua secret của môi trường CI.
curl -fsS \
  -u "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

Ở môi trường thực tế, cần:

- Đọc schema, tham số, phương thức và mã HTTP được hỗ trợ bởi API của **instance đang chạy**; một số endpoint phụ thuộc phiên bản/edition.
- Không thay `/service/local/` bằng `/service/rest/v1/` theo kiểu tìm–thay toàn cục: đường dẫn, JSON/XML và cơ chế phân trang có thể khác nhau.
- Cất credential trong secret manager của CI, không commit password/token vào repository mã nguồn hoặc ví dụ cấu hình.
- Cấp quyền hẹp cho service account: tài khoản build chỉ cần đọc group hoặc upload hosted tùy nhiệm vụ.

Tài liệu Swagger của NXRM3 có thể truy cập tại `<nexus-base>/service/rest/swagger.json`; giao diện API có trong phần quản trị (vị trí phụ thuộc Classic UI hoặc Nexus One UI). [Nguồn: Sonatype – Automation](https://help.sonatype.com/en/automation.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

### 6.2. Quyền repository

Một mô hình phân quyền thực dụng:

| Chủ thể | Quyền điển hình | Điểm cần kiểm soát |
|---|---|---|
| Lập trình viên tải dependency | Đọc/browse các repository hoặc group cần thiết | Không cấp quyền publish nếu không có nhu cầu |
| CI build phát hành | Đọc dependency; tạo/upload artifact vào hosted đã chỉ định | Giới hạn theo repository, format và hành động |
| Nhân sự quản trị | Tạo repo, cấu hình blob stores, tasks, privileges | Tách tài khoản quản trị khỏi credential pipeline |
| Docker client | Quyền đọc/push tới Docker repository; realm xác thực thích hợp | Kích hoạt Docker Bearer Token Realm khi cần |

Trong NXRM3, privilege repository có thể gắn với format, tên repository và hành động (read/browse/add/edit/delete). Với quyền theo phần đường dẫn, **content selector** giúp thu hẹp phạm vi, nhưng phải kiểm tra cách các route, package metadata và asset thực tế được truy cập. Một selector quá hẹp có thể cho phép đọc JAR nhưng chặn POM hoặc metadata khiến build lỗi khó hiểu.

## 7. Chuyển các ví dụ client thường gặp sang Nexus Repository 3

Các tên repository và hostname dưới đây chỉ là ví dụ. Trước khi chạy, xác nhận repository thực sự tồn tại, các member trong group đúng và TLS/credential đã được thiết lập.

### 7.1. Maven: đọc qua group, publish vào hosted

Trong `~/.m2/settings.xml` của môi trường kiểm thử hoặc máy build, có thể đặt mirror để tải dependency qua group NXRM3:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Trong `pom.xml`, cấu hình đích phát hành cho các repository **hosted** được phân tách theo chính sách release/snapshot:

```xml
<distributionManagement>
  <repository>
    <id>maven-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>maven-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

ID trong `<servers>` của `settings.xml` cần khớp ID của đích deploy, và thông tin xác thực phải lấy qua cơ chế secret phù hợp. Ví dụ này minh họa URL/mapping; cấu hình `mirrorOf=*` cần group có đủ các dependency/plugin repository mà build sử dụng. Một script cũ deploy vào `/nexus/content/repositories/releases/` cần được đổi theo tên repository hosted trên NXRM3, không chỉ bỏ `/nexus`.

### 7.2. npm: registry tải về có thể khác registry publish

```bash
# Tải dependency từ group npm của tổ chức.
npm config set registry https://nexus.example.com/repository/npm-group/

# Khi phát hành package nội bộ, hướng vào npm hosted phù hợp.
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
```

Với package có `publishConfig.registry` trong `package.json`, giá trị đó cũng phải khớp endpoint hosted NXRM3. Xác thực npm có thể cần token hoặc cấu hình `.npmrc` tùy bản npm/Nexus; không đưa token vào mã nguồn. Cần kiểm tra scope, metadata, tên repository và quyền write nếu gặp `E401` hoặc `E403`.

### 7.3. Docker: registry là hostname/port, không phải đường dẫn Maven

Giả sử `registry.example.com` được reverse proxy hoặc Docker connector ánh xạ tới một **docker-hosted** trong NXRM3:

```bash
docker login registry.example.com
docker tag payment-api:1.4.2 registry.example.com/team/payment-api:1.4.2
docker push registry.example.com/team/payment-api:1.4.2
```

Khi dùng **port connector**, registry có thể là `nexus.example.com:18080` thay vì `registry.example.com`. Không chạy `docker login nexus.example.com/repository/docker-hosted`; Docker client luôn cần endpoint Registry API `/v2/` phù hợp. Với Docker/Podman, cấu hình realm **Docker Bearer Token Realm** và quyền repository phải chính xác. TLS certificate, proxy headers, hostname công khai, mapping cổng và HTTPS cũng là một phần của cấu hình.

Tài liệu chính thức: [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

### 7.4. CI/CD: thay endpoint nhưng cũng kiểm tra hành vi

Một pipeline thường có hai đường đi độc lập:

```mermaid
flowchart TD
    S[Source code] --> B[Build / test]
    G[Maven / npm / Docker group hoặc proxy] -->|dependency, base image| B
    B --> P[Publish]
    P --> H[Hosted repository]
    H --> D[Deployment / release]
```

Khi cập nhật từ tài liệu NXRM2, kiểm tra đủ bốn yếu tố của mỗi thao tác: **giao thức/format**, **endpoint**, **quyền**, **hành vi mong đợi**. Ví dụ pipeline build Maven tải JAR thành công chưa chứng minh pipeline đã publish thành công; quyền read và add khác nhau. Với Docker, việc cấu hình được Docker hosted không đồng nghĩa registry group/proxy và reverse proxy hoạt động đúng.

## 8. Lưu giữ artifact, sao lưu và xử lý sự cố

### 8.1. Cleanup: xóa metadata chưa chắc trả ngay dung lượng

Trong NXRM3, quy trình retention thường gồm:

1. Xác định chính sách lưu giữ theo định dạng, bản release/snapshot, tuổi artifact hoặc lần sử dụng cuối; tiêu chí hỗ trợ tùy phiên bản/edition.
2. Gắn cleanup policy vào repository và xem trước tác động nếu tính năng cho phép.
3. Chạy/sắp lịch cleanup task để đánh dấu những nội dung đủ điều kiện xóa.
4. Chạy tác vụ **compact blob store** khi phù hợp để thu hồi dung lượng vật lý sau quá trình xóa mềm.
5. Kiểm tra chỉ số dung lượng và khả năng tải những artifact cần giữ, đặc biệt với Docker layers/manifests.

Không tự dùng lệnh hệ điều hành xóa các blob để “tối ưu dung lượng”. Với artifact quan trọng cần phục hồi, thử chính sách và khả năng restore ở môi trường phi sản xuất. [Nguồn: Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### 8.2. Sao lưu: phải đi kèm đúng dữ liệu

Một bản sao lưu phục vụ khôi phục NXRM3 cần xét ít nhất **database, blob stores và cấu hình cần thiết** của instance, cùng dữ liệu ngoài máy chủ như chứng thư, secret hoặc cấu hình reverse proxy nếu chúng không nằm trong snapshot. Kiểm tra phương pháp sao lưu theo bản phát hành và kiểu database; một hướng dẫn cũ chỉ nhắc “copy thư mục repository” của NXRM2 không đủ cho NXRM3.

Với NXRM3 hiện đại, **H2** và **PostgreSQL** là các lựa chọn database được tài liệu chính thức mô tả; **OrientDB** là lựa chọn lịch sử, không còn được hỗ trợ từ **NXRM3 3.71.0** trở lên. Một bài cũ hướng dẫn sao lưu hoặc chỉnh OrientDB phải được đối chiếu với release hiện tại trước khi làm theo. [Nguồn: Sonatype – Upgrade to 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html).

### 8.3. Bảng triệu chứng khi làm theo tài liệu cũ

| Triệu chứng | Giả thuyết cần kiểm tra trước | Kiểm tra/xử lý phù hợp |
|---|---|---|
| Maven GET trả `404` | Dùng `/nexus/content/...` trên NXRM3; sai repository name | Đọc URL từ cấu hình repository NXRM3; thử tải qua `/repository/<name>/` |
| API cũ trả `404` | Script còn gọi `/service/local/` | Tra API Swagger; chuyển cả phương thức, endpoint và schema |
| Tải artifact trả `401/403` | Credential, role/privilege, anonymous access hoặc content selector | Thử bằng tài khoản dịch vụ với quyền tối thiểu đã cấp; xem log và HTTP status |
| Maven báo không tìm thấy POM | Group thiếu member, thứ tự nhóm hoặc metadata/permission không phù hợp | Kiểm tra GAV, group, hosted/proxy, thông tin truy cập POM và JAR |
| `npm publish` bị từ chối | Gửi vào group/proxy hoặc thiếu quyền add/edit | Publish vào npm-hosted; kiểm tra login/token, scope và chính sách deploy |
| `docker login` lỗi | Registry trỏ nhầm path `/repository/...`, thiếu realm, TLS hoặc reverse proxy sai | Xác minh hostname/port connector, `/v2/`, Docker Bearer Token Realm |
| Cleanup đã chạy nhưng ổ đĩa còn đầy | Artifact chỉ mới soft-delete; chưa compact | Kiểm tra cleanup task và compaction theo phiên bản/loại blob store |
| Script sao lưu không tìm thấy OrientDB | Dùng hướng dẫn 3.x đời đầu cho bản 3.71+ | Xác định H2/PostgreSQL và thực hiện backup/restore đúng loại database |

## 9. Di trú NXRM2 sang NXRM3: thay đổi có kiểm soát

Chuyển từ NXRM2 sang NXRM3 **không phải** chỉ nâng file thực thi tại chỗ và dùng lại nguyên metadata. Do mô hình lưu trữ/kiến trúc khác, cần quy trình di trú có kiểm thử và lựa chọn công cụ theo edition, phiên bản nguồn/đích.

### 9.1. Ví dụ kiểm kê một hệ thống NXRM2

| Hạng mục đang có | Ví dụ phát hiện | Quyết định cần đưa ra với NXRM3 |
|---|---|---|
| Repository | `releases`, `snapshots`, `central`, `public` | Chọn format, hosted/proxy/group, tên repo và thứ tự member |
| URL tiêu thụ | `/nexus/content/groups/public/` | Sửa các consumer hoặc có kế hoạch compatibility tạm thời |
| Tài khoản | User CI dùng quyền deploy rộng | Tạo service account/role tối thiểu theo kho cần publish |
| Lưu trữ | Dữ liệu lớn, retention chưa rõ | Ước lượng dung lượng di trú, blob store và chính sách cleanup |
| Plugin và staging | Script/plugin hoặc Staging Suite của NXRM2 | Xác minh feature parity và thiết kế lại các bước thiếu tương đương |
| Tích hợp | Jenkins, Maven, npm, Docker, webhooks | Kiểm thử endpoint, xác thực và luồng build/release toàn tuyến |
| Vận hành | Backup, proxy, LDAP, logs, scheduled tasks | Rà soát thành phần không tự được di trú hoặc có cấu hình khác |

### 9.2. Những cách chuyển dữ liệu không được nhầm lẫn

- **Upgrade Wizard:** tùy edition và release; di trú cấu hình/nội dung từ NXRM2 sang instance NXRM3 đích mới với điều kiện tiên quyết cụ thể. Đây không phải một tính năng có trên mọi bản NXRM3.
- **Repository Import Task:** nhập nội dung từ thư mục mà máy chủ NXRM3 đọc được; một số cấu hình, metadata hoặc loại repository cần xử lý riêng. Không nên coi import nội dung là di trú toàn bộ hệ thống.
- **Proxying repository cũ:** cho NXRM3 proxy nội dung được truy cập từ NXRM2 trong giai đoạn chuyển tiếp; phụ thuộc vào việc NXRM2 vẫn còn phục vụ và không đảm bảo đã kéo toàn bộ dữ liệu.
- **Xuất bản lại từ CI/CD:** có thể phù hợp với tập artifact nhỏ, tái tạo được; phải kiểm soát tính bất biến phiên bản, checksum và lịch sử phát hành.

**Giới hạn phiên bản quan trọng (theo hướng dẫn Sonatype tại thời điểm biên soạn):** để di trú **NXRM2 Pro** qua Upgrade Wizard, tài liệu Sonatype chỉ định NXRM3 **3.93.2** làm đích ban đầu, sau đó mới nâng tiếp. Không dùng **3.94.0 trở lên** làm đích wizard; từ **3.96.0** Upgrade Wizard đã bị loại khỏi sản phẩm. Các điều kiện cho Community Edition khác với Pro. Vì thế, không được lấy bài hướng dẫn “migrate bằng wizard” từ vài năm trước rồi tìm nút đó trên NXRM3 mới nhất. Luôn đọc lại tài liệu di trú chính thức, ma trận tương thích và release notes trước khi chạy.

Nguồn: [Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html), [Upgrade Wizard](https://help.sonatype.com/en/nexus-repository-3-upgrade-wizard.html), [Feature Equivalency Matrix](https://help.sonatype.com/en/feature-equivalency-matrix.html).

### 9.3. Trình tự triển khai được khuyến nghị

1. **Inventory:** thống kê repository, format, kích thước, component/asset quan trọng, users/roles, realms, API scripts, plugin và tất cả consumer.
2. **Đối chiếu tính năng:** tra ma trận tương đương; chỉ rõ những thứ cần thiết kế lại (staging, repository targets, routing, plugin tùy biến).
3. **Chọn đích hỗ trợ:** xác định edition, release/upgrade path, database, yêu cầu tài nguyên và phương án chuyển dữ liệu đúng tài liệu hiện hành.
4. **Khôi phục thử từ backup:** xác nhận dữ liệu nguồn có thể phục hồi và bản sao chứa đầy đủ metadata, binary và cấu hình.
5. **Di trú trên staging:** chạy quy trình bằng bản sao, ghi lại thời gian, lỗi, dung lượng và những thành phần phải cấu hình thủ công.
6. **Kiểm chứng chức năng:** so sánh danh sách, checksum của mẫu artifact; thử Maven resolve/deploy, npm install/publish, Docker pull/push, quyền read/write và retention.
7. **Chuyển traffic:** cập nhật DNS, reverse proxy, credential, URL và cấu hình CI; xác định cửa sổ chuyển đổi, hạn chế ghi đồng thời nếu phương án di trú yêu cầu.
8. **Giám sát và chốt:** theo dõi logs, HTTP 4xx/5xx, storage/database, tốc độ tải/push; giữ kế hoạch rollback dựa trên dữ liệu nhất quán.

Không mặc định mọi repository, quyền, plugin hoặc scheduled task sẽ di trú đầy đủ. Theo tài liệu Sonatype, một số cấu hình NXRM2 như virtual repository, routing rules, staging configuration và các plugin của bên thứ ba không có cơ chế chuyển trực tiếp tương đương. Hãy ghi rõ phần phải tái cấu hình trước khi cắt traffic. [Nguồn: Changes During the Upgrade Process](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).

## 10. Tình huống thực hành: sửa hướng dẫn cũ cho pipeline phát hành

**Bối cảnh:** một nhóm nâng cấp máy chủ lên NXRM3. Tài liệu Jenkins cũ viết:

```text
MAVEN_REPO=https://nexus.example.com/nexus/content/repositories/releases/
MAVEN_GROUP=https://nexus.example.com/nexus/content/groups/public/
NEXUS_API=https://nexus.example.com/nexus/service/local/
```

Đồng thời, người quản trị định phục hồi artifact bằng cách chép trực tiếp thư mục repository cũ sang data directory của NXRM3.

**Cách xử lý:**

1. Xác nhận máy đích là NXRM3, xem tên và format repo thật trong giao diện quản trị. Giả sử cấu hình mới có `maven-releases` (hosted) và `maven-public` (group).
2. Đổi cấu hình **download** sang `https://nexus.example.com/repository/maven-public/`; cấu hình **deploy** sang `https://nexus.example.com/repository/maven-releases/`.
3. Kiểm tra script nào đang gọi `NEXUS_API`: mỗi endpoint `/service/local/...` phải được đối chiếu với OpenAPI/Swagger hiện tại và sửa riêng theo chức năng.
4. Tạo/kiểm tra role cho Jenkins: đọc group và publish hosted; thử trên artifact thử nghiệm với một version riêng.
5. Chọn quy trình di trú hoặc import được Sonatype hỗ trợ; bảo toàn database/blob consistency. Không copy dữ liệu NXRM2 vào blob store NXRM3 bằng thao tác file thủ công.
6. Chạy thử một build: resolve dependency, publish thử, đọc lại checksum, kiểm tra metadata và logs. Chỉ chuyển production job sau khi đạt các tiêu chí này.

**Kết quả mong đợi:** cả đường đọc, đường ghi và thao tác quản trị đều chỉ đến chức năng NXRM3 thích hợp. Pipeline không còn phụ thuộc API cũ; dữ liệu lưu trữ được chuyển bằng cơ chế có kiểm soát.

## 11. Tóm tắt ghi nhớ

- **NXRM2 và NXRM3 là hai kiến trúc khác nhau.** Hãy xác định release/edition trước khi làm theo bất cứ tài liệu nào.
- **Dấu hiệu dễ nhận nhất:** NXRM2 hay dùng `/nexus/content/...` và `/service/local/...`; NXRM3 thông dụng dùng `/repository/...` và `/service/rest/v1/...`.
- **Hosted/proxy/group vẫn là khái niệm cốt lõi**, nhưng repo phải khớp format và client. Maven/npm dùng endpoint repo; Docker dùng registry hostname/port và `/v2/`.
- **Quyền và storage đã thay đổi:** Content Selectors, privilege, components/assets, database và blob store quyết định cách vận hành.
- **Đừng tự động dịch script hoặc copy file cũ.** Kiểm tra API, ma trận tính năng, cách di trú, backup/restore và thực nghiệm CI/CD trước khi đưa vào sản xuất.

### Nguồn tham khảo chính thức

1. [Sonatype – Nexus Repository 2 Sunsetting Information](https://help.sonatype.com/en/sonatype-nexus-repository-2-sunsetting-information.html).
2. [Sonatype – Feature Equivalency Matrix](https://help.sonatype.com/en/feature-equivalency-matrix.html).
3. [Sonatype – Changes During the Upgrade Process](https://help.sonatype.com/en/changes-during-the-upgrade-process.html).
4. [Sonatype – Upgrade from Nexus Repository 2](https://help.sonatype.com/en/upgrade-from-nexus-repository-2.html).
5. [Sonatype – Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).
6. [Sonatype – Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html).
7. [Sonatype – Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).
8. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).
