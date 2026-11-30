# Phân biệt kho mã nguồn, kho artifact và bộ nhớ đệm của công cụ build

## 1. Vì sao cần phân biệt ba nơi lưu trữ?

Trong một hệ thống CI/CD, cùng một ứng dụng có thể xuất hiện dưới nhiều dạng: mã nguồn trong Git, tệp JAR hoặc gói npm trong Sonatype Nexus Repository, image trong Docker registry và các tệp được lưu tạm trên máy build. Chúng liên quan với nhau nhưng **không thể thay thế cho nhau**.

Ví dụ, nhóm phát triển vừa merge mã của dịch vụ `checkout-api` vào nhánh `main`. CI chạy thành công và tạo ra `checkout-api-1.4.2.jar`. Sau đó, môi trường production cần triển khai phiên bản `1.4.2`. Nếu chỉ lưu mã nguồn, production sẽ phải tự build lại; nếu chỉ dựa vào cache trên máy CI, tệp có thể biến mất khi runner bị thay mới. Một kho artifact được quản lý giúp lưu và phân phối đúng tệp đã được kiểm thử.

Trong phạm vi quản lý artifact bằng **Sonatype Nexus Repository**, cần hiểu ba khái niệm sau:

1. **Kho mã nguồn (source code repository)** quản lý lịch sử thay đổi của mã và các tệp cấu hình dự án.
2. **Kho artifact (artifact repository/registry)** lưu các gói, thư viện và image được tạo ra hoặc cần dùng trong quá trình build, phát hành.
3. **Bộ nhớ đệm của công cụ build (build cache)** giữ lại dữ liệu có thể tái sử dụng để những lần build sau nhanh hơn; dữ liệu này thường có thể bị xóa và tạo lại.

> **Câu hỏi trọng tâm:** Nếu cần biết *mã nào đã thay đổi*, hãy tìm trong kho mã nguồn; nếu cần lấy *gói nào đã được phát hành*, hãy tìm trong kho artifact; nếu cần biết *vì sao lần build này nhanh hơn*, hãy xem cơ chế cache.

## 2. So sánh bản chất và trách nhiệm

| Tiêu chí | Kho mã nguồn | Kho artifact | Build cache |
| --- | --- | --- | --- |
| Mục đích chính | Cộng tác phát triển, theo dõi thay đổi, review | Phân phối và kiểm soát đầu ra build hoặc dependency dạng gói | Giảm thời gian tải dependency và/hoặc tính toán lại |
| Dữ liệu điển hình | `.java`, `.ts`, `Dockerfile`, `pom.xml`, `package.json`, pipeline YAML | JAR, WAR, gói npm, Docker/OCI image, metadata và checksum | Dependency đã tải, kết quả tác vụ biên dịch, lớp Docker build |
| Cách định danh | Repository, branch, tag, commit SHA | Tọa độ gói + phiên bản, hoặc image digest; tag cũng thường dùng để tra cứu | Đường dẫn, khóa cache, fingerprint của đầu vào |
| Ai ghi dữ liệu? | Lập trình viên, bot, hệ thống quản lý mã | Quy trình CI/release, người hoặc công cụ publish; proxy có thể lấy từ upstream | Maven, npm, Gradle, BuildKit, CI runner... |
| Thời điểm sử dụng | Viết, review, checkout mã | Resolve dependency, publish, deploy, rollback | Trong hoặc giữa các lần build |
| Vòng đời | Theo lịch sử và chính sách lưu mã | Theo phiên bản, quyền truy cập, retention, cleanup, backup | Theo TTL, dung lượng, khóa cache, vòng đời runner |
| Khi bị xóa | Có thể mất lịch sử và khả năng truy xuất mã nếu không có bản sao | Có thể mất đầu ra đã phát hành và khả năng rollback | Chủ yếu làm build chậm hơn; có thể phải tải/tính toán lại |
| Ví dụ | GitHub, GitLab, Gitea | Sonatype Nexus Repository, các package registry | `~/.m2/repository`, npm cache, Gradle build cache, Docker BuildKit cache |

Lưu ý hai ranh giới quan trọng:

- `~/.m2/repository` là **kho cục bộ của Maven**: nó chứa dependency đã tải và artifact cài bằng `mvn install`. Về vai trò trong pipeline, phần dependency đã tải hoạt động như cache, nhưng không đồng nghĩa với toàn bộ khái niệm *task/output build cache* của Gradle hoặc BuildKit.
- Một **proxy repository trong Nexus cũng lưu bản sao các gói tải từ upstream**, nên có tính chất cache ở cấp máy chủ. Tuy vậy, nó vẫn thuộc hệ thống quản lý repository, với endpoint, metadata, phân quyền và chính sách riêng; không phải thư mục cache cục bộ của runner.

## 3. Hành trình từ commit đến production

```mermaid
flowchart TD
    A[Developer sửa mã] --> B[Git: commit / pull request / tag]
    B --> C[CI checkout đúng commit]
    C --> D[Build và test]
    L[Cache cục bộ hoặc từ xa của công cụ build] <-->|Tái sử dụng dependency / kết quả trung gian| D
    N[Nexus group: nguồn dependency thống nhất] -->|Tải dependency| D
    U[Upstream registry, ví dụ Maven Central] -->|Nexus proxy truy xuất khi cần| N
    D -->|Publish bản build đạt kiểm thử| H[Nexus hosted: artifact phiên bản cụ thể]
    H --> E[Triển khai staging / production]
    E --> F[Quan sát, đối soát phiên bản, rollback]
    F -->|Lấy lại artifact đã phát hành khi rollback| H
```

Sơ đồ là luồng logic: group repository có thể chứa thành viên hosted và proxy; mũi tên từ upstream biểu diễn việc proxy truy xuất gói khi cần, không có nghĩa mọi gói đều tải lại từ internet. Ở hệ thống Docker, endpoint và quyền push/pull được cấu hình theo Docker repository/connector tương ứng.

Hãy theo dõi một lần phát hành giả định:

1. Git ghi nhận commit `a1b2c3d` chứa mã nguồn và khai báo dependency. Commit giúp xác định *nguồn đầu vào*, chưa chứng minh một tệp triển khai cụ thể đã được tạo.
2. CI checkout đúng commit, resolve thư viện từ Nexus Maven group. Maven có thể dùng lại các dependency đã tồn tại trong `~/.m2/repository`.
3. CI chạy kiểm thử, đóng gói tệp JAR và publish bản release `com.example:checkout-api:1.4.2` vào Nexus Maven hosted.
4. Pipeline triển khai lấy **chính artifact đã publish** lên staging, rồi promotion cùng artifact đó lên production. Không build lại từ branch `main` ở mỗi môi trường.
5. Khi sự cố xuất hiện, nhóm vận hành có thể lấy artifact phiên bản trước còn lưu trong Nexus để rollback; kiểm tra Git SHA và metadata build để truy vết nguồn gốc.

Git SHA, artifact version và cache key biểu thị **ba loại danh tính khác nhau**. Để truy vết chính xác, CI nên ghi mối liên hệ giữa commit, build run, version và checksum/digest của artifact.

## 4. Nexus quản lý artifact bằng hosted, proxy và group

Nexus Repository giúp tập trung việc lưu, phân phối và kiểm soát các định dạng như Maven, npm và Docker. Ba kiểu repository phổ biến giải quyết những yêu cầu khác nhau:

| Kiểu Nexus repository | Dùng để làm gì? | Nguồn dữ liệu | Ví dụ |
| --- | --- | --- | --- |
| **Hosted** | Tiếp nhận và phục vụ artifact do tổ chức publish | CI hoặc tài khoản được cấp quyền upload/push | `maven-releases`, `maven-snapshots`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Đại diện cho registry bên ngoài, tải và lưu bản sao khi cần | Maven Central, npm registry hoặc upstream khác | `maven-central-proxy`, `npm-proxy` |
| **Group** | Cho client một endpoint đọc chung từ nhiều hosted/proxy | Những repository thành viên được cấu hình | `maven-public`, `npm-group`, `docker-group` |

Ví dụ với Maven: `maven-public` có thể gom `maven-releases`, `maven-snapshots` và `maven-central-proxy`. Developer chỉ cần cấu hình một URL đọc. Khi cần thư viện nội bộ, group có thể tra hosted; khi cần thư viện công khai, nó có thể đi qua proxy. **Publish** vẫn cần trỏ đến repository có khả năng nhận bản ghi, thường là hosted phù hợp, thay vì mặc định đẩy vào group hoặc proxy.

Một số điểm dễ nhầm:

- **Hosted là nơi lưu artifact của tổ chức**, nhưng không tự bảo đảm tính bất biến nếu policy cho phép ghi đè. Cần cấu hình deployment/retention policy phù hợp với release.
- **Proxy có cache** để giảm truy cập upstream, nhưng trạng thái và tính khả dụng còn phụ thuộc TTL, metadata, cleanup, chính sách mạng và upstream; không coi proxy là kho lưu trữ vĩnh viễn của mọi dependency.
- **Group tạo điểm truy cập logic** từ các repository thành viên; nó không đồng nghĩa với một thư mục vật lý độc lập chứa bản sao của mọi gói.
- **Nexus không thay Git hoặc CI**: Nexus quản lý gói và registry; Git theo dõi thay đổi mã; CI chịu trách nhiệm build, test và publish.

## 5. Nhận diện đúng danh tính của từng loại dữ liệu

### 5.1. Commit, branch và tag trong Git

Commit SHA như `a1b2c3d...` nhận diện một commit và trạng thái cây tệp tương ứng. Branch như `main` là tham chiếu có thể tiến tới commit mới; tag thường dùng để đánh dấu bản phát hành nhưng cũng có thể bị di chuyển nếu quy trình không bảo vệ. Mã nguồn có thể build ra kết quả khác nhau nếu compiler, base image, dependency động hoặc môi trường thay đổi.

Vì vậy, **cùng một commit không tự động bảo đảm cùng một artifact**. Muốn tái lập build, cần kiểm soát phiên bản công cụ, dependency, cấu hình và nguồn tải. Muốn deploy đúng bản đã kiểm thử, cần phân phối đúng artifact đã được tạo.

### 5.2. Tọa độ và checksum/digest của artifact

Các định dạng định danh artifact theo quy ước riêng:

| Định dạng | Ví dụ định danh | Cần chú ý |
| --- | --- | --- |
| Maven | `com.example:checkout-api:1.4.2` | `groupId:artifactId:version`; có thể có `classifier` và `packaging` |
| npm | `@example/ui-kit@2.3.1` | Tên package + version; `dist-tag` như `latest` là con trỏ có thể đổi |
| Docker/OCI | `registry.example.org/checkout-api:1.4.2` | Tag thuận tiện nhưng có thể được gán lại; digest `sha256:...` nhận diện nội dung manifest |

Phiên bản đọc được bằng mắt phục vụ con người và quy trình release; checksum hay digest hỗ trợ xác minh **đúng nội dung**. Với Docker, deployment theo digest hữu ích khi cần bảo đảm kéo đúng image, vì tag không nhất thiết bất biến. Với Maven release, thông thường nên ngăn redeploy cùng phiên bản; Maven `-SNAPSHOT` lại có ngữ nghĩa phát triển và cơ chế metadata riêng.

### 5.3. Khóa cache có thể thay đổi hoặc hết hạn

Cache dùng khóa từ đầu vào, chẳng hạn phiên bản hệ điều hành, file lock, hash dependency hoặc fingerprint của tác vụ. Một khóa sai có thể khiến hệ thống tái sử dụng dữ liệu cũ không phù hợp; khóa quá chi tiết làm tỷ lệ cache hit thấp.

- **Dependency/download cache**: giảm số lần tải thư viện từ registry; Maven local repository hoặc npm cache là ví dụ phổ biến.
- **Build output/task cache**: tái sử dụng kết quả biên dịch hoặc tác vụ khi các đầu vào tương ứng không đổi; Gradle build cache là một ví dụ.
- **Layer cache**: Docker BuildKit tái sử dụng các bước build image khi điều kiện cache còn hợp lệ.

Một cache hit giúp **tăng tốc build**, không phải bằng chứng rằng bản build đã được kiểm thử, phê duyệt hoặc phát hành. Cache có thể bị xóa theo chính sách dung lượng hoặc khi máy runner bị thay thế.

## 6. Minh họa với Maven, npm và Docker

Các URL, tên gói và phiên bản sau đây là **ví dụ giả định**, cần thay bằng endpoint và thông tin xác thực thực tế của hệ thống.

### 6.1. Maven: dependency qua group, publish vào hosted

Một ứng dụng Java có thể cấu hình Maven đọc dependency từ `maven-public`. Trong `settings.xml` của developer/CI, mirror định tuyến yêu cầu qua Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Khi chạy:

```bash
mvn -B -s settings.xml clean verify
```

Maven tìm dependency tại local repository (`~/.m2/repository` trên môi trường Unix thông thường) trước khi tải những dữ liệu cần thiết từ remote. Nexus group sẽ phục vụ gói từ các repository thành viên hoặc thông qua proxy tới upstream nếu cần. Lệnh `verify` giúp thực hiện các phase đến `verify`; **không tự publish** JAR vào Nexus hosted.

Để publish bằng Maven Deploy Plugin, dự án cần khai báo đích tương ứng, ví dụ trong `pom.xml`:

```xml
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
```

Sau khi CI đáp ứng các điều kiện kiểm thử/phê duyệt của tổ chức, phase `deploy` có thể upload artifact đến hosted thích hợp:

```bash
mvn -B -s settings.xml deploy
```

Credential của `<server>` tương ứng các `id` deploy cần đặt trong cấu hình Maven an toàn của CI, không hard-code mật khẩu trong `pom.xml` hoặc Git. Ví dụ `settings.xml` phía trên mới mô tả mirror đọc và **chưa có credential**; nếu môi trường yêu cầu xác thực, phải bổ sung theo cơ chế quản lý bí mật của CI.

**Đối chiếu ba nơi:** `pom.xml` nằm trong Git; bản JAR đã publish nằm trong Nexus hosted; dependency tải về `~/.m2/repository` được dùng lại trên runner khi còn phù hợp.

### 6.2. npm: cài qua group, publish package riêng

Client npm có thể đọc dependency từ group:

```ini
# .npmrc cho thao tác cài đặt
registry=https://nexus.example.org/repository/npm-group/
```

```bash
npm ci
```

`npm ci` cài dependency dựa trên lockfile và yêu cầu lockfile phù hợp với manifest; npm dùng cache nội bộ (thường tại `~/.npm/_cacache` trên Unix) để tránh tải lại khi có thể. Đối với package nội bộ, quy trình publish chỉ định hosted:

```bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
```

Publish cần quyền ghi và cách cấp token/credential thích hợp. File `package-lock.json` lưu trong Git chốt graph dependency ở mức cần thiết cho quy trình cài; file này **không thay thế** các tarball mà registry phục vụ. `npm ci` không có nghĩa là package được publish vào Nexus.

### 6.3. Docker: image trong registry, layer cache trên builder

Giả sử Nexus Docker hosted được xuất qua connector `registry.example.org:5001`. CI có thể thực hiện:

```bash
docker build -t registry.example.org:5001/checkout-api:1.4.2 .
docker push registry.example.org:5001/checkout-api:1.4.2
```

`docker build` tạo image và có thể tận dụng cache layer/BuildKit trên builder; `docker push` upload image và manifest vào Docker hosted đã được cấu hình nhận push. Lúc deploy, runtime pull image từ registry và có thể dùng digest đã ghi lại sau khi publish để bảo đảm nội dung.

Tùy thiết kế triển khai, nhóm vận hành có thể cung cấp một Docker group connector để pull image từ nhiều hosted/proxy. **Docker registry thường được truy cập qua host/port connector phù hợp**, không suy ra URL Docker push bằng cách nối tùy ý `/repository/<name>/` như endpoint Maven. Cần cấu hình TLS, quyền truy cập và cổng của Nexus trước khi áp dụng lệnh ví dụ.

**Đối chiếu ba nơi:** `Dockerfile` và mã dịch vụ nằm trong Git; image đã push nằm trong Nexus Docker hosted; các layer tạm phục vụ build nằm trong cache trên builder và có thể biến mất khi builder bị xóa.

## 7. Nguyên tắc thiết kế và vận hành

### 7.1. Build một lần, triển khai nhiều môi trường

Mục tiêu của pipeline phát hành là: **cùng một artifact đi qua kiểm thử, staging và production**. Nếu mỗi môi trường checkout `main` rồi build lại, dependency hoặc toolchain có thể thay đổi giữa các lần chạy. Thay vì vậy:

1. Gắn artifact với version, commit SHA, CI run và checksum/digest.
2. Publish artifact đạt điều kiện phát hành vào repository có chính sách rõ ràng.
3. Deploy theo version/digest đã xác nhận; khi cần rollback, lấy lại artifact trước đó từ kho.

Promotion có thể triển khai bằng cách thay đổi metadata/quy trình phê duyệt hoặc chuyển/copy artifact theo cơ chế được hỗ trợ; điểm cốt lõi là **không âm thầm build lại nội dung**.

### 7.2. Đặt quyền và chính sách theo đúng vai trò

| Nhu cầu | Thiết lập/kiểm soát phù hợp |
| --- | --- |
| Developer đọc dependency | Quyền đọc group/proxy/hosted cần thiết |
| CI publish bản nội bộ | Tài khoản dịch vụ có quyền ghi đúng hosted đích; cấp quyền tối thiểu |
| Production kéo gói/image | Quyền đọc repository được phép; không cần quyền deploy |
| Bảo vệ release | Chính sách hạn chế redeploy/overwrite, quản lý version và kiểm soát tag |
| Kiểm soát dung lượng | Cleanup/retention policy khác nhau cho snapshot, release, proxy cache |
| Bảo vệ khả năng phục hồi | Sao lưu dữ liệu artifact và metadata/cơ sở dữ liệu Nexus nhất quán; thử khôi phục |

Không coi cache của CI là cơ chế backup, cũng không mặc định rằng Git có thể khôi phục nguyên trạng mọi artifact: upstream package, công cụ build và môi trường có thể đã thay đổi. Các biện pháp kiểm tra thành phần, quét lỗ hổng, chữ ký và SBOM cần được tích hợp theo công cụ và chính sách cụ thể; việc lưu artifact trên Nexus tự nó không đồng nghĩa mọi gói đều an toàn.

### 7.3. Xử lý sự cố theo vị trí dữ liệu

| Triệu chứng | Cần kiểm tra trước | Lý do |
| --- | --- | --- |
| CI checkout sai phiên bản mã | Git ref, commit SHA của job, webhook/trigger | Sai đầu vào từ kho mã nguồn |
| Build không tìm thấy thư viện | Khai báo version, quyền đọc Nexus group, thành viên/proxy, upstream, mạng, cache cục bộ | Lỗi resolve dependency có thể nằm ở nhiều tầng |
| `mvn deploy` bị từ chối | URL hosted, credentials, quyền ghi, version/redeploy policy | Build thành công chưa có nghĩa publish được |
| npm cài package cũ | Lockfile, version range, npm cache, metadata/TTL của proxy | Package resolution và các lớp cache là các vấn đề khác nhau |
| Docker pull được tag nhưng nội dung không như dự kiến | Image digest, lịch sử push, chính sách tag và registry endpoint | Tag có thể trỏ sang image khác |
| Runner mới build chậm | Cache key, cache store, local dependency cache, mạng | Cache bị mất ảnh hưởng hiệu năng, không nhất thiết là mất release |
| Không thể rollback release cũ | Retention của hosted, artifact version/digest, quyền đọc, backup | Artifact đã phát hành cần được giữ theo yêu cầu phục hồi |

Khi cần loại trừ cache lỗi thời, hãy xác định **đúng tầng** trước khi hành động: local Maven/npm, task cache, Docker layer cache hay proxy cache của Nexus. Xóa cache trên một runner không làm sạch proxy cache trong Nexus; thay đổi chính sách proxy cũng không tự sửa cache task của Gradle. Mọi thao tác xóa hoặc invalidation nên thực hiện có chủ đích vì có thể kéo theo tải lại lớn, tăng thời gian build hoặc ảnh hưởng các pipeline đang chạy.

## 8. Bài tập tự kiểm tra

**Tình huống A.** Bạn cần biết ai sửa `pom.xml`, thay đổi dòng nào và được review ở pull request nào. Nơi nào là nguồn thông tin chính?

**Đáp án:** Kho mã nguồn (Git): lịch sử commit, diff và pull request.

**Tình huống B.** CI đã kiểm thử `checkout-api:1.4.2` và production cần chạy lại đúng bản đã qua kiểm thử. Có nên checkout branch và build lại?

**Đáp án:** Nên lấy artifact/image đã publish từ Nexus theo version được quản lý và xác minh checksum/digest. Build lại có thể tạo nội dung khác nếu đầu vào hoặc môi trường thay đổi.

**Tình huống C.** Một máy runner mới mất nhiều thời gian tải dependency, trong khi release cũ vẫn pull bình thường. Vấn đề liên quan cơ chế nào?

**Đáp án:** Ưu tiên kiểm tra cache cục bộ/remote của công cụ build, cấu hình Nexus group/proxy và đường mạng. Release còn trong Nexus hosted không có nghĩa runner mới có sẵn dependency trong cache riêng.

**Tình huống D.** Trong Nexus, `npm-group` đọc được gói nội bộ và gói công khai. Pipeline muốn xuất bản package nội bộ mới thì nên dùng endpoint nào?

**Đáp án:** Endpoint của npm **hosted** được cấp quyền publish, chẳng hạn `npm-hosted`. Group thường dành cho truy xuất tổng hợp, còn proxy là đường đọc đến registry bên ngoài.

## 9. Ghi nhớ khi thiết kế pipeline

Hãy phân chia trách nhiệm rõ ràng: **Git giữ nguồn và lịch sử thay đổi; Nexus giữ và phân phối artifact; cache giúp quá trình build nhanh hơn**. Với Nexus, chọn **hosted** cho gói cần publish, **proxy** để truy xuất upstream có kiểm soát, **group** để đơn giản hóa endpoint đọc cho client. Kết nối mỗi release với commit, CI run và checksum/digest, rồi cấu hình quyền truy cập, chính sách lưu giữ và backup theo mức độ quan trọng của artifact.
