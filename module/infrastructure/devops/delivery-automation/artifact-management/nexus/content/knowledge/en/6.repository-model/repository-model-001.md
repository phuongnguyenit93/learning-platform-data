# Hosted: lưu artifact mà tổ chức sở hữu và xuất bản

> **Chương:** Mô hình repository. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành.

## 1. Bài toán: artifact nội bộ được phát hành cho ai và ở đâu?

Giả sử một doanh nghiệp có ba nhóm sản phẩm. Nhóm nền tảng xây dựng thư viện Java `com.acme:pricing-core:1.4.2`; nhóm frontend phát hành gói npm `@acme/ui-kit@2.1.0`; nhóm backend tạo Docker image `payment-api:1.8.0`. Nhiều pipeline CI/CD và máy phát triển cần tải đúng bản phát hành, nhưng các artifact này không được đăng lên kho công cộng.

Nếu chỉ chuyển JAR qua email, sao chép thư viện vào Git hoặc đẩy image vào registry không quản lý quyền, nhóm vận hành khó trả lời: **ai đã xuất bản bản này, nội dung có bị ghi đè không, những ai được phép tải, bản nào cần giữ để rollback và lấy lại khi khôi phục hệ thống thế nào?**

Trong Sonatype Nexus Repository, **hosted repository** là kho mà tổ chức trực tiếp đưa nội dung vào để lưu trữ và phân phối. Nó đóng vai trò điểm xuất bản chính thức cho các bản build nội bộ hoặc artifact bên thứ ba mà tổ chức có quyền lưu trữ/phân phối. Một hosted repository không tự đi ra registry công cộng để tìm dependency khi client yêu cầu một gói chưa có.

Sau bài này, người học có thể thiết kế hosted repository theo định dạng, định tuyến pipeline publish đúng kho, cấu hình kiểm soát ghi đè và quyền truy cập, sau đó kiểm chứng khả năng tải lại và lưu giữ artifact.

## 2. Hosted nằm ở đâu trong mô hình repository của Nexus?

Nexus Repository dùng ba loại repository thông dụng. Sự khác nhau nằm ở **nguồn tạo nội dung và cách client truy cập**:

| Loại | Ai đưa artifact vào? | Nexus làm gì? | Ví dụ |
| --- | --- | --- | --- |
| **Hosted** | Nhóm phát triển, pipeline, quản trị viên có quyền upload | Nhận, lưu metadata/binary và phục vụ artifact đã publish | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Nội dung gốc ở một registry upstream; Nexus tải về theo yêu cầu client | Đại diện upstream, cache nội dung và metadata theo chính sách | `maven-central-proxy`, `npmjs-proxy` |
| **Group** | Không phải nguồn nội dung độc lập; kết hợp repository thành viên | Cho consumer một endpoint truy vấn chung | `maven-public`, `npm-group`, `docker-group` |

```mermaid
flowchart LR
    A["Mã nguồn + CI"] -->|"Build/test và publish"| H["Hosted: artifact nội bộ"]
    U["Registry công cộng"] -->|"Tải theo yêu cầu"| P["Proxy: cache bên ngoài"]
    H --> G["Group cùng định dạng"]
    P --> G
    G -->|"Resolve / pull"| C["CI consumer / Developer / Runtime"]
```

Trong kiến trúc thông dụng, producer **publish thẳng vào hosted**, consumer **đọc từ group** nếu group chứa hosted đó. Một số edition/format hỗ trợ **writable group** được định tuyến tới hosted đã chọn, chẳng hạn npm group ở edition thương mại; đây là tính năng cấu hình riêng. Khi thiết kế cơ bản và phân quyền rõ ràng, cần xác định hosted là **đích lưu trữ cuối cùng** của thao tác publish, dù producer truy cập qua writable group hoặc trực tiếp.

**Hosted khác Git:** Git lưu mã nguồn và lịch sử commit; hosted lưu kết quả build/đóng gói để ứng dụng khác dùng mà không phải biên dịch lại. **Hosted cũng khác blob store:** hosted là cấu hình repository, định dạng và chính sách truy cập; blob store là nơi chứa dữ liệu nhị phân, còn database lưu metadata và mối liên kết. Nhiều repository có thể dùng chung một blob store theo thiết kế.

## 3. Artifact nào nên được đưa vào hosted?

| Loại nội dung | Ví dụ | Cách phân phối thường gặp |
| --- | --- | --- |
| Thư viện Java nội bộ | `com.acme:pricing-core:1.4.2` | Maven hosted releases; consumer khai báo trong `pom.xml` |
| Bản Java phát triển | `com.acme:pricing-core:1.5.0-SNAPSHOT` | Maven hosted snapshots; dùng cho kiểm thử tích hợp, có vòng đời ngắn hơn |
| Package npm dùng chung | `@acme/ui-kit@2.1.0` | npm hosted; client `npm install` hoặc `npm ci` |
| Container image | `payment-api:1.8.0` và digest `sha256:...` | Docker hosted; runtime `docker pull` hoặc Kubernetes image reference |
| Binary phát hành độc lập | Tệp `.zip`, `.tar.gz` và checksum | Raw hosted hoặc định dạng tương ứng nếu công cụ hỗ trợ |
| Artifact bên thứ ba không có nguồn proxy phù hợp | Thư viện vendor được cấp phép phân phối nội bộ | Hosted riêng với chính sách bản quyền, nguồn gốc và quyền truy cập |

Một artifact **có thể xuất hiện trong hosted mà không phải do tổ chức viết ra**, ví dụ thư viện thương mại do vendor cung cấp. Trước khi upload, cần xác minh điều khoản cấp phép và giữ lại nguồn gốc. “Tổ chức sở hữu và xuất bản” ở đây chủ yếu nói tới **quyền kiểm soát kênh phân phối**, không mặc nhiên khẳng định quyền tác giả của mọi binary trong kho.

Nên tránh biến hosted thành nơi đổ mọi file build tạm. Artifact hữu ích phải có định danh, version, chủ sở hữu, khả năng truy vết pipeline và quy tắc lưu giữ tương ứng với vòng đời phát hành.

## 4. Một hosted repository được cấu thành bởi những gì?

Khi tạo repository trong giao diện quản trị Nexus, người vận hành cần xác định tối thiểu:

| Trường/khái niệm | Ý nghĩa | Ví dụ hoặc lưu ý |
| --- | --- | --- |
| **Format** | Giao thức/cấu trúc artifact | `maven2`, `npm`, `docker`, `raw`; format chọn trước type |
| **Type = Hosted** | Nexus nhận dữ liệu được publisher upload | Không có `Remote Storage URL` như proxy |
| **Name** | Định danh repository, xuất hiện trong endpoint hoặc routing | `maven-releases`, `npm-hosted` |
| **Blob store** | Backend lưu tệp nhị phân | Cần capacity, backup và quyền truy cập phù hợp |
| **Deployment policy** | Cho phép publish mới, cho ghi đè hay chỉ đọc | `Disable redeploy`, `Allow redeploy`, `Read-only` |
| **Version policy (Maven)** | Chỉ nhận release, chỉ snapshot hoặc mixed theo cấu hình | Tách release và snapshot để quản trị khác nhau |
| **Cleanup/retention** | Quy tắc giữ/xóa component | Phù hợp yêu cầu rollback, tuân thủ và tiết kiệm lưu trữ |
| **Repository privileges** | Quyền riêng cho consumer/publisher/admin | Phân quyền theo đúng format và tên kho |
| **Đường truy cập** | URL/host/cổng hoặc Docker routing | Maven/npm thường dùng `/repository/<name>/`; Docker cần routing phù hợp client |

Ví dụ một bộ kho khởi đầu:

```text
maven-releases        (maven2 hosted, release, Disable redeploy)
maven-snapshots       (maven2 hosted, snapshot, policy theo vòng đời dev)
maven-central-proxy   (maven2 proxy -> Maven Central)
maven-public          (maven2 group: releases + snapshots nếu cho phép + proxy)

npm-hosted            (npm hosted, package nội bộ)
npmjs-proxy           (npm proxy -> npm registry)
npm-group             (npm group: hosted + proxy)

docker-hosted         (docker hosted, image nội bộ)
dockerhub-proxy       (docker proxy, nếu cần)
docker-group          (docker group: hosted + proxy)
```

Nexus quản lý repository **theo định dạng**; `maven-public` không thể gộp thẳng Maven và npm trong cùng endpoint. Ngoài ra, `maven-public` chỉ nhìn thấy những hosted/proxy mà quản trị viên thực sự thêm vào group.

### 4.1. Chính sách publish: vì sao `Disable redeploy` quan trọng?

Nexus hỗ trợ các deployment policy thường gặp cho hosted:

| Policy | Hành vi | Tình huống sử dụng |
| --- | --- | --- |
| **Disable redeploy** | Một component đã tồn tại không được publish đè theo định danh tương ứng | Release đã chốt để phát hành/rollback; đây là mặc định phổ biến |
| **Allow redeploy** | Cho phép ghi đè component đã có | Môi trường thử nghiệm hoặc một số workflow snapshot; phải chấp nhận mất tính bất biến |
| **Read-only** | Không nhận thêm deployment | Đóng băng kho để điều tra, di chuyển hoặc ngừng phát hành |

Chính sách không thay thế mọi kiểm soát: nếu user có quyền **delete** hoặc quản trị viên thay policy, dữ liệu vẫn có thể bị xóa hay thay thế bằng thao tác khác. Vì vậy hãy kết hợp `Disable redeploy` với phân quyền tối thiểu, backup và nhật ký phát hành. Với Docker, một số phiên bản có cấu hình chuyên biệt cho phép redeploy tag `latest` khi đã disable redeploy; chỉ bật nếu chấp nhận tag động và không dùng `latest` làm định danh phát hành.

Maven `1.4.2` là **release version**; còn `1.5.0-SNAPSHOT` phục vụ phát triển và có thể được cập nhật theo workflow snapshot. Chọn chính sách snapshot dựa trên cách Maven tạo snapshot metadata/timestamp và lịch cleanup, không tùy tiện áp dụng policy release cho mọi kho.

## 5. Tạo hosted repository trong giao diện quản trị

Với tài khoản có quyền quản trị repository thích hợp, vào **Settings → Repositories → Create Repository** (tên menu có thể hơi khác giữa Nexus One UI và Classic UI), sau đó:

1. Chọn **Format** (ví dụ Maven, npm, Docker hoặc Raw) rồi chọn **Hosted**.
2. Đặt **Name** nhất quán, ví dụ `maven-releases`; xác nhận không trùng kho đã có.
3. Chọn **Blob store** và kiểm tra không gian lưu trữ, phương án backup và khả năng truy cập của Nexus.
4. Đặt **Deployment policy** theo vòng đời nội dung; với Maven còn xác định **Version policy** (`Release` hoặc `Snapshot`) và các thuộc tính định dạng cần thiết.
5. Nếu là Docker, cấu hình **routing** và TLS cho Docker CLI theo phiên bản Nexus; xác nhận cổng/hostname hoặc path phù hợp.
6. Lưu repository, ghi nhận endpoint mà publisher/consumer phải dùng và tạo role đọc/ghi tương ứng.
7. Thực hiện một lần publish vào lab và tải ngược chính artifact đó, sau đó kiểm tra metadata và quyền.

**Không cấp role quản trị repository cho mọi pipeline** chỉ để chúng có thể publish. Người tạo kho và người publish artifact là hai vai trò khác nhau. Việc tạo repository yêu cầu quyền `repository-admin`; upload artifact sử dụng nhóm quyền `repository-view` cho kho cụ thể.

### Sơ đồ quyền và trách nhiệm

```mermaid
flowchart TD
    R["Repository admin"] -->|"Tạo và cấu hình"| H["Hosted repository"]
    P["CI publisher có add/edit cần thiết"] -->|"Publish"| H
    H -->|"Tệp + metadata"| B["Database và blob store"]
    H --> G["Group cùng format"]
    G -->|"Read"| C["CI consumer / developer"]
```

## 6. Maven hosted: phát hành thư viện Java nội bộ

### 6.1. Tách `maven-releases` và `maven-snapshots`

Maven dùng tọa độ `groupId:artifactId:version`. Ví dụ:

```text
com.acme:pricing-core:1.4.2           -> maven-releases
com.acme:pricing-core:1.5.0-SNAPSHOT  -> maven-snapshots
```

Tách hai kho giúp release có chính sách bất biến và giữ lâu hơn, trong khi snapshot có thể dọn thường xuyên. Nếu producer cố publish version `1.4.2` vào hosted chỉ nhận snapshot, phải nhận lỗi thay vì đổi policy kho một cách tùy tiện.

### 6.2. `pom.xml`: khai báo đích xuất bản

Trong dự án `pricing-core`, cấu hình ví dụ:

```xml
<project>
  <!-- Thông tin của artifact được build -->
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>

  <distributionManagement>
    <repository>
      <id>nexus-release-publisher</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshot-publisher</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Đây là **đoạn minh họa các phần quan trọng của POM**; với dự án thực tế cần một POM hợp lệ có `modelVersion` và cấu hình build thích hợp. URL `nexus.example.internal` là tên mẫu, cần thay bằng địa chỉ thật.

Trong `settings.xml` của CI, `server.id` phải khớp `distributionManagement.repository.id` hoặc `snapshotRepository.id`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publisher</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshot-publisher</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Tài khoản `NEXUS_USER` và secret `NEXUS_TOKEN` phải được CI cấp qua secret store. Không commit token vào Git, không in cấu hình có token ra log và không dùng tài khoản `admin` cho pipeline.

Sau khi chạy kiểm thử, producer publish:

```bash
mvn -B -s /path/to/ci-settings.xml clean deploy
```

Maven deploy plugin sử dụng `distributionManagement` để đưa JAR, POM và metadata thích hợp lên hosted. Nếu đổi version sang `1.5.0-SNAPSHOT`, Maven sẽ dùng `snapshotRepository`. Artifact chưa có thể được xuất bản thành công; thử đẩy lại cùng **release** dưới policy `Disable redeploy` phải bị từ chối.

### 6.3. Consumer tải qua group

Dịch vụ `order-service` chỉ cần khai báo dependency:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

Trên runner, có thể đặt Maven mirror trong `settings.xml` trỏ tới `maven-public`:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>external:*</mirrorOf>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </mirror>
</mirrors>
```

`external:*` mirror các repository bên ngoài localhost/file; nếu muốn mirror mọi repository, có thể dùng `*` sau khi đánh giá workflow. Group phải chứa `maven-releases` và proxy cần thiết; nếu consumer dùng snapshot, cần thêm `maven-snapshots` theo chính sách. Khi endpoint đọc yêu cầu auth, định danh `<server>` phải trùng `id` của mirror `nexus-maven-public`, dùng **credential chỉ đọc**.

## 7. npm hosted: publish package nội bộ

Một package scoped `@acme/ui-kit` có thể dùng `npm-hosted` làm đích publish và `npm-group` làm endpoint cài dependency.

Trong `package.json` của thư viện:

```json
{
  "name": "@acme/ui-kit",
  "version": "2.1.0",
  "private": false,
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Thuộc tính `private: false` có nghĩa npm CLI **cho phép publish**, không có nghĩa Nexus tự công khai package ra Internet; tính riêng tư do registry/role/network quyết định. Cần kiểm tra nội dung sẽ publish bằng `npm pack --dry-run` trước khi phát hành, tránh đóng gói secrets, file build rác hoặc `.env`.

```bash
# Cài package từ group cho consumer (đảm bảo lockfile phù hợp endpoint).
npm ci --registry=https://nexus.example.internal/repository/npm-group/

# Publish từ dự án thư viện tới hosted.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Phải cấu hình npm authentication cho endpoint và phiên bản npm client đang sử dụng. Theo tài liệu Sonatype, một phương án là bật **npm Bearer Token Realm** và đăng nhập bằng `npm login --auth-type=legacy --registry=...`; một phương án khác là cấu hình basic auth phù hợp với user token. Chọn **một cách** theo policy của tổ chức, bảo vệ `.npmrc` và thu hồi token khi job kết thúc. Không dùng token có quyền ghi tại endpoint cài dependency nếu không cần.

Đối với consumer, `package-lock.json` có thể chứa URL `resolved` trỏ tới registry trước đây. Khi chuyển từ npmjs sang group, kiểm tra lockfile và lưu lượng của build: chỉ thay `--registry` chưa bảo đảm mọi tarball đều được lấy qua Nexus. Không dùng tên package nội bộ dễ va chạm với package bên ngoài; chuẩn hóa scope và chính sách phân giải để hạn chế dependency confusion.

## 8. Docker hosted: registry image nội bộ

Trong Nexus, `docker (hosted)` đóng vai trò private container registry. Sau khi build và kiểm tra image, pipeline push lên hosted; hệ thống triển khai pull từ hosted hoặc Docker group.

**Lưu ý quan trọng về endpoint Docker:** Docker CLI không dùng đường dẫn HTTP tiêu chuẩn `/repository/docker-hosted/` giống Maven/npm. Từ Nexus Repository **3.83.0**, Sonatype hỗ trợ **path-based routing** (được khuyến nghị), với dạng tên image `nexus.example.internal/docker-hosted/<namespace>/<image>:<tag>` sau khi bật routing. Các cài đặt cũ có thể dùng subdomain, reverse proxy hoặc port connector; chỉ triển khai một cơ chế phù hợp với phiên bản và hạ tầng.

Ví dụ **đã cấu hình path-based routing, TLS và phân quyền**:

```bash
docker build -t payment-api:1.8.0 .
docker tag payment-api:1.8.0 nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker login nexus.example.internal
docker push nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

# Consumer kéo trực tiếp hosted; nếu dùng group, thay docker-hosted bằng
# tên docker group đã bật cùng cơ chế routing.
docker pull nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

Để dùng port connector ở bản cài legacy, URL sẽ có dạng `registry.example.internal:5001/team-payment/payment-api:1.8.0` và connector phải trỏ đúng `docker-hosted`; không trộn cú pháp hai cơ chế. Các đường dẫn/host nêu trên chỉ là minh họa, **không tự hoạt động nếu chưa cấu hình routing và chứng chỉ hợp lệ**.

**Tag không phải content hash:** `payment-api:1.8.0` về mặt kỹ thuật có thể bị gán lại tùy deployment policy, trong khi digest `sha256:...` xác định nội dung manifest cụ thể. Với production, lưu image digest ở bước publish, kiểm tra digest khi pull và ưu tiên triển khai bằng `image@sha256:...` để tránh vô tình dùng image khác dù tag trông giống nhau. Nếu dùng multi-platform image, xác định rõ digest của manifest list và digest của từng platform khi kiểm tra.

## 9. Kiểm soát publish bằng role và quyền hạn

Nexus phân biệt quyền xem/tải nội dung với quyền thay đổi nội dung và quyền quản trị cấu hình. Các **repository-view privileges** thường có những action:

| Action | Ý nghĩa | Ví dụ chủ thể |
| --- | --- | --- |
| `browse` | Xem danh sách/nội dung ở giao diện và khả năng browse/search thích hợp | Developer, support |
| `read` | Tải nội dung artifact bằng client/API | CI consumer, runtime |
| `add` | Thêm nội dung bằng yêu cầu tương ứng, thường HTTP POST | CI publisher nếu format/luồng yêu cầu |
| `edit` | Sửa/đẩy nội dung theo yêu cầu tương ứng, thường HTTP PUT | CI publisher nếu client/format yêu cầu |
| `delete` | Xóa nội dung | Chỉ nhóm vận hành được ủy quyền, không cấp mặc định |

**Ví dụ role cho Maven hosted:** producer có quyền `nx-repository-view-maven2-maven-releases-add`/`edit` và quyền đọc/browse cần thiết; consumer chỉ có `read` qua group hoặc hosted cụ thể. Tên/chuỗi privilege phải được kiểm tra trong Nexus instance sau khi repository đã được tạo. Không cấp `nx-repository-view-*-*-*` hoặc `nx-admin` cho toàn bộ CI vì chúng bao phủ nhiều định dạng/kho và hành động.

Để **upload thủ công qua giao diện**, Sonatype yêu cầu thêm `nx-component-upload` và quyền phù hợp trên repository, không thể suy ra upload UI hoạt động chỉ vì credential dùng được Maven deploy plugin. Upload bằng API/CLI và upload bằng UI có thể đi qua các quyền/hành động khác nhau; phải thử bằng đúng công cụ thực tế.

| Danh tính | Maven hosted | npm hosted | Docker hosted | Quyền quản trị Nexus |
| --- | --- | --- | --- | --- |
| `ci-maven-publisher` | Publish `maven-releases` (và snapshot nếu giao việc) | Không | Không | Không |
| `ci-npm-publisher` | Không | Publish `npm-hosted` | Không | Không |
| `ci-image-publisher` | Không | Không | Push `docker-hosted` | Không |
| `ci-consumer` | Read qua `maven-public` | Read qua `npm-group` | Pull qua `docker-group` | Không |
| `nexus-repo-admin` | Cấu hình kho/policy theo phạm vi | Cấu hình kho | Cấu hình kho | Chỉ quyền thực sự cần |

Danh tính **OS service account** chạy tiến trình Nexus là một lớp khác với Nexus application user. Việc Nexus chạy bằng Linux user `nexus` không cấp cho pipeline quyền publish; pipeline vẫn phải xác thực bằng credential/token được RBAC cho phép. Trên môi trường production, lưu trữ bí mật trong secret manager CI, xoay vòng token, dùng TLS, ghi log truy cập và xem xét vô hiệu hóa anonymous read đối với nội dung cần hạn chế.

## 10. Định danh phiên bản, nguồn gốc và tính bất biến

Hosted giúp lưu artifact, nhưng **nội dung đáng tin cậy** còn phụ thuộc cách tạo và phát hành:

1. **Gắn version rõ ràng:** Maven release `1.4.2`, npm `2.1.0`, Docker tag theo release; tránh dùng version động cho bản production.
2. **Build và kiểm thử trước khi publish:** pipeline phải chặn khi unit/integration test, policy hoặc scan bắt buộc chưa đạt.
3. **Ghi nguồn gốc:** commit/tag Git, build ID, pipeline/job, người phê duyệt, timestamp, công cụ build và các dependency/lockfile liên quan.
4. **Tính chính xác của nội dung:** lưu checksum của file, digest của image; với yêu cầu supply chain nâng cao, áp dụng ký artifact và xác minh chữ ký theo hệ thống được chọn.
5. **Publish một lần cho release:** cấu hình chống redeploy khi phù hợp, tránh sửa binary sau khi đã đưa lên môi trường dùng chung.
6. **Thăng cấp cùng artifact:** staging và production nên dùng cùng binary/image đã được duyệt, không build lại từ nhánh Git có thể thay đổi để tạo một nội dung khác.

Ví dụ quy ước đơn giản:

```text
Release:  com.acme:pricing-core:1.4.2
Source:   git tag pricing-core/v1.4.2
Build:    ci/job/12458
Target:   maven-releases
SHA-256:  <sha256-cua-file-jar>
Policy:   disable redeploy, giữ theo lịch vòng đời release
```

Nexus có thể quản lý metadata và checksum, nhưng không phải mọi thông tin provenance đều được tự động ghi đủ để đáp ứng kiểm toán. Pipeline cần xuất bản/lưu bản ghi phát hành ở nơi phù hợp. Cũng cần hiểu rằng **hosted repository không mặc nhiên quét bảo mật, xác thực license hay ký artifact**. Những kiểm soát này phụ thuộc edition, tính năng được cấp quyền hoặc công cụ tích hợp trong CI/CD.

## 11. Dung lượng, retention, cleanup và khả năng khôi phục

Artifact có vòng đời khác nhau: snapshot có thể chỉ cần giữ vài tuần, bản release quan trọng cần giữ lâu để tái triển khai/rollback, image lớn có thể làm đầy blob store. Chính sách mẫu:

| Kho | Ví dụ chính sách do tổ chức đề xuất | Điều cần bảo vệ |
| --- | --- | --- |
| `maven-snapshots` | Giữ những bản còn được dùng và dọn snapshot không còn tải sau khoảng thời gian xác định | Build đang tích hợp hoặc cần tái hiện lỗi |
| `maven-releases` | Hạn chế xóa, chỉ dọn khi hết yêu cầu lưu trữ/rollback | Release production, phiên bản có yêu cầu audit |
| `npm-hosted` | Dọn bản prerelease/tạm, giữ bản được dự án đang sử dụng | `package-lock.json` và bản phát hành không thể tái tạo |
| `docker-hosted` | Xóa theo chu kỳ phát hành, trạng thái triển khai và digest được bảo vệ | Image production, phiên bản rollback, manifest nhiều kiến trúc |

Các ngày giữ trong hệ thống thực tế cần dựa trên yêu cầu sản phẩm, bảo mật, hợp đồng và dung lượng, **không có một ngưỡng áp dụng đúng cho mọi tổ chức**. Sonatype hỗ trợ **cleanup policy** tùy edition và phiên bản; cần xác minh quyền sử dụng và tiêu chí policy được hỗ trợ trong môi trường đang vận hành.

Điểm vận hành cần lưu ý:

- **Preview trước khi dọn production:** dùng chức năng preview/report nếu khả dụng; đây là ảnh chụp theo thời điểm, danh sách thực tế có thể thay đổi trước khi task chạy.
- **Phân biệt soft delete và thu hồi dung lượng:** cleanup có thể đánh dấu thành phần xóa mềm; thao tác compact blob store mới thu hồi dung lượng lưu trữ theo quy trình được hỗ trợ.
- **Không dọn chỉ theo tuổi:** cần rà version/digest hiện được deploy và các cam kết lưu giữ để tránh xóa mất bản rollback.
- **Theo dõi dung lượng:** tổng kích thước repository, dung lượng blob store, tốc độ tăng trưởng, lỗi ghi và ngưỡng free space; có kế hoạch mở rộng trước khi đầy đĩa.
- **Đặt quyền xóa riêng:** pipeline publish thường không cần quyền delete; quy trình cleanup cần owner và khả năng giám sát rõ ràng.

**Backup phải bao gồm cả database/metadata lẫn blob store tương ứng.** Database chứa đường tham chiếu đến component/asset và blob store chứa bytes; sao lưu chỉ một phần có thể khiến bản khôi phục hiển thị artifact nhưng không tải được. Lập lịch backup nhất quán, thử restore ở môi trường tách biệt và xác nhận checksum/digest của artifact. Backup không thay thế chính sách chống redeploy và HA không thay thế backup.

## 12. Tích hợp CI/CD: thiết kế luồng publish và consume

Một quy trình phù hợp cho producer và consumer thường có cấu trúc:

```mermaid
flowchart TD
    A["Commit / Merge / Tag"] --> B["Build + Test + Scan theo policy"]
    B --> C{"Đạt điều kiện phát hành?"}
    C -- "Không" --> X["Dừng pipeline, ghi lỗi"]
    C -- "Có" --> D["Gán version + checksum/digest"]
    D --> E["CI publisher -> Hosted"]
    E --> F["Xác minh upload, lưu release record"]
    F --> G["Consumer -> Group/Hosted"]
    G --> H["Deploy cùng artifact đã kiểm chứng"]
```

Các trách nhiệm không nên trộn vào một credential:

- **Pipeline build** được phép publish vào hosted đúng format và đúng repository, không có quyền quản trị hoặc xóa tùy ý.
- **Pipeline triển khai** chỉ cần quyền download/pull. Nếu cần promotion qua một quy trình nâng cao, cấp quyền riêng cho tác vụ promotion theo edition và API hỗ trợ.
- **Nhóm quản trị Nexus** duy trì repository config, quyền, retention, dung lượng, log, backup/restore và nâng cấp.
- **Người sử dụng thư viện** khai báo version trong Maven/npm manifest/lockfile hoặc image digest, không sao chép binary thủ công giữa các nhóm.

Để kiểm chứng build tái lập, hãy chạy một consumer trên môi trường CI sạch, trỏ hoàn toàn vào endpoint được phép và đối chiếu checksum/digest với release record. Artifact “có thể download” mới là một phần của thành công; cần kiểm tra tính đúng version, quyền và nguồn gốc.

## 13. Lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Các bước xử lý có căn cứ |
| --- | --- | --- |
| `401 Unauthorized` khi publish | Credential chưa gửi, token sai/hết hạn, realm chưa kích hoạt | Kiểm tra URL, cơ chế đăng nhập theo client Maven/npm/Docker và secret CI; tránh in token ra log |
| `403 Forbidden` khi publish | Có danh tính nhưng thiếu quyền `add`/`edit` hoặc role phù hợp | Kiểm tra quyền `repository-view` trên đúng **hosted**, không nhầm với quyền read group |
| `400 Bad Request` khi upload Maven | Gói sai định dạng, version sai version policy, metadata không hợp lệ | Xác minh `groupId:artifactId:version`, đích release/snapshot và response từ Nexus |
| Publish lần hai thất bại | Deployment policy `Disable redeploy` đang bảo vệ release | Tăng version để phát hành thay đổi, không bật `Allow redeploy` chỉ để vượt lỗi |
| Consumer báo `404 Not Found` | Chưa publish, trỏ sai endpoint, hosted chưa là member group, version khai báo sai | Tra Browse, URL repository, group member, artifact coordinates và client logs |
| npm publish lỗi auth | npm client/realm hoặc `.npmrc` không khớp phương án Nexus hỗ trợ | Kiểm tra npm Bearer Token Realm, `--auth-type=legacy` khi dùng cách login tương ứng; quyền publish |
| `docker push` lỗi `404`, `405` hoặc không nhận endpoint | Sai hostname/path/port, routing chưa bật hoặc reverse proxy định tuyến sai | Xác nhận path-based routing hay connector/subdomain và TLS; kiểm tra Docker registry API `/v2/` |
| Upload chạy nhưng thiếu/không đọc được file | Blob store lỗi quyền/dung lượng, dữ liệu và metadata không đồng nhất | Kiểm tra log, trạng thái blob store, free space, backup và quy trình khôi phục phù hợp |
| Kho lớn, cleanup chạy mà không giảm disk ngay | Soft delete nhưng chưa compact blob store | Kiểm tra cleanup task/compact task và tình trạng blob store; tuyệt đối không xóa file blob thủ công |

Phải phân biệt **lỗi của hosted** với lỗi ở proxy/group. Ví dụ `404` khi consumer gọi `maven-public` có thể do member group thiếu `maven-releases`; upload cùng artifact vào hosted không tự sửa cấu hình group. Với `403`, quyền đọc group cũng không tự cấp quyền publish vào hosted.

## 14. Bài thực hành: phát hành artifact nội bộ có kiểm soát

**Bối cảnh lab:** Một đội cần đưa `com.acme:pricing-core:1.4.2` lên Nexus để dịch vụ `order-service` sử dụng, có thể bổ sung npm và Docker. Lab đã có Nexus chạy bằng tài khoản hệ thống phù hợp, TLS và đủ dung lượng. Các tên domain/package dưới đây là ví dụ.

### Chuẩn bị

1. Tạo `maven-releases` (maven2 hosted, `Release`, `Disable redeploy`) và `maven-snapshots` (maven2 hosted, `Snapshot`, policy phù hợp với phát triển).
2. Tạo `maven-central-proxy` và group `maven-public`, thêm hosted/proxy thành viên đúng thứ tự và phạm vi cho phép.
3. Tạo user/role `ci-maven-publisher` chỉ có quyền publish đúng hosted; tạo `ci-maven-reader` chỉ được đọc endpoint consumer.
4. Kiểm tra blob store, repository URL, TLS, dung lượng và chính sách sao lưu; đảm bảo máy CI kết nối được.

### Thao tác và chứng cứ

| Bước | Thao tác | Điều kiện PASS |
| --- | --- | --- |
| 1 | Build và kiểm thử `pricing-core`, lưu commit/tag/version | Có JAR/POM đúng phiên bản và pipeline test thành công |
| 2 | Chạy Maven deploy bằng credential publisher | Artifact xuất hiện trong `maven-releases`, có path/version đúng |
| 3 | Chạy consumer từ runner sạch qua `maven-public` | `order-service` phân giải được dependency `1.4.2` |
| 4 | Đối chiếu checksum của file tiêu thụ và file phát hành | Hai checksum trùng, có release record |
| 5 | Thử publish lại cùng version dưới policy cấm ghi đè | Nexus từ chối overwrite; artifact cũ không đổi |
| 6 | Dùng credential consumer thử publish | Bị từ chối; credential consumer vẫn tải được |
| 7 | Publish version `1.4.3` hợp lệ | Bản cũ vẫn còn và bản mới có thể truy xuất độc lập |
| 8 | Kiểm tra policy cleanup bằng preview (nếu hỗ trợ) | Không chọn nhầm release đang dùng/được giữ để rollback |
| 9 | Thử restore backup sang lab cách ly | Tải được `1.4.2` và `1.4.3` với checksum đúng |

**Bài mở rộng npm:** publish `@acme/ui-kit@2.1.0` vào `npm-hosted`, cài từ `npm-group`, xác minh quyền read/publish và lockfile. **Bài mở rộng Docker:** push image `payment-api:1.8.0` vào `docker-hosted`, pull bằng consumer, đối chiếu digest và thử credential không có quyền push. Cả hai phần mở rộng dùng cùng nguyên tắc: hosted tiếp nhận và lưu trữ; group là endpoint consume; RBAC và policy quyết định thao tác được phép.

### Câu hỏi tự kiểm tra

1. Tại sao thư viện `pricing-core` cần publish vào hosted mà không chỉ proxy Maven Central?
2. Vì sao Maven release `1.4.2` nên dùng `Disable redeploy`, nhưng snapshot có thể cần policy khác?
3. Tại sao role `read` trên group không đồng nghĩa có quyền `add/edit` vào hosted?
4. Một Docker image có tag `1.8.0` có luôn là đúng một nội dung duy nhất không? Cần kiểm tra thêm gì?
5. Nếu đã backup blob store mà quên database, vì sao không thể tin rằng mọi artifact sẽ được khôi phục?

Người học đạt yêu cầu khi có **artifact đã phát hành, quy trình consume lặp lại được, bằng chứng tính toàn vẹn, chính sách ghi đè được kiểm thử và phân quyền publish/đọc được xác minh**.

## 15. Nguồn tham khảo chính thức

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): định nghĩa hosted và các kho Maven release/snapshot mặc định.
- [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) và [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): tạo kho, format, blob store, deployment policy.
- [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html), [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html), [Uploading Components](https://help.sonatype.com/en/uploading-components.html): quyền đọc/ghi, upload CLI/UI và quản trị repository.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): cấu hình `distributionManagement` và `settings.xml`.
- [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) và [npm Security](https://help.sonatype.com/en/npm-security.html): xuất bản npm package và cơ chế xác thực.
- [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) và [Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker hosted, tag/digest và cấu hình routing.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): chính sách dọn, lưu trữ và bảo vệ dữ liệu.
