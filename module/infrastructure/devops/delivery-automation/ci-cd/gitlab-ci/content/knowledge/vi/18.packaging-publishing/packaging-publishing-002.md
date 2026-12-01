# Xuất bản thư viện Java vào kho Maven theo quyền được cấp

Bài học thuộc chương **Đóng gói và xuất bản** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một thư viện Java sau khi được biên dịch và kiểm thử cần được đưa vào kho Maven để các ứng dụng hoặc thư viện khác có thể khai báo dependency và tải về. Maven thực hiện việc này qua phase `deploy` của lifecycle mặc định. Trong GitLab CI/CD, job xuất bản cần cấu hình đúng đích repository, xác thực bằng credential có quyền ghi package, bảo vệ thông tin xác thực và chỉ chạy từ ref được phép phát hành.

Bài học này trình bày cách cấu hình `distributionManagement`, phân biệt release và snapshot, sử dụng GitLab Maven Package Registry, cấp quyền bằng CI job token hoặc deploy token và cấu hình pipeline xuất bản có kiểm soát.

## 1. Phân biệt build artifact, GitLab job artifact và Maven repository

Ba khái niệm thường bị nhầm lẫn:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| Maven artifact | Đơn vị phần mềm được định danh bằng groupId, artifactId, version và packaging | `com.example:payment-client:1.4.0` |
| GitLab job artifact | File đầu ra được GitLab lưu từ một job để tải xuống hoặc chuyển cho job khác trong pipeline | `target/payment-client-1.4.0.jar` |
| Maven repository | Kho lưu trữ Maven artifact cùng POM, metadata và các file liên quan để consumer tải dependency | GitLab Maven Package Registry, Nexus hoặc Artifactory |

Một job có thể lưu JAR thành GitLab job artifact để job khác dùng trong cùng pipeline. Nhưng để các project khác khai báo dependency Maven và tải thư viện theo tọa độ Maven, cần publish JAR cùng POM vào một Maven repository.

Xuất bản thư viện cũng khác triển khai ứng dụng. Maven `deploy` đưa package lên repository; nó không tự cài ứng dụng lên máy chủ hoặc Kubernetes. Công việc triển khai ứng dụng thường là một job hoặc quy trình riêng sử dụng artifact đã được publish.

## 2. Định danh thư viện bằng tọa độ Maven

Maven nhận diện một artifact qua các thành phần chính:

- `groupId`: nhóm hoặc namespace của tổ chức, thường dùng tên miền đảo ngược như `com.example.platform`.
- `artifactId`: tên thư viện, ví dụ `payment-client`.
- `version`: phiên bản, ví dụ `1.4.0` hoặc `1.5.0-SNAPSHOT`.
- `packaging`: loại gói, thường là `jar` với thư viện Java.

Ví dụ trong `pom.xml`:

```xml
<groupId>com.example.platform</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Với tọa độ trên, Maven tạo file JAR có tên thường là `payment-client-1.4.0.jar` và POM tương ứng. Khi publish, repository lưu các file theo cấu trúc thư mục dựa trên `groupId`, `artifactId` và `version`.

Tọa độ phải ổn định và không trùng với thư viện khác trong cùng repository. Khi phát hành phiên bản mới, tăng version theo chính sách versioning của dự án. Không dùng cùng một version release cho hai nội dung binary khác nhau vì consumer sẽ khó xác định chính xác mã nào đang được sử dụng.

## 3. Cấu hình đích xuất bản bằng `distributionManagement`

Trong `pom.xml`, phần `distributionManagement` khai báo Maven repository đích cho lệnh `mvn deploy`:

```xml
<distributionManagement>
    <repository>
        <id>gitlab-maven</id>
        <name>GitLab Maven Package Registry</name>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </repository>
    <snapshotRepository>
        <id>gitlab-maven</id>
        <name>GitLab Maven Snapshot Registry</name>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </snapshotRepository>
</distributionManagement>
```

Thay `gitlab.example.com` bằng hostname GitLab của tổ chức và `1234` bằng project ID thực tế. Với GitLab.com, dùng hostname `gitlab.com`. URL trên là endpoint Maven Package Registry ở cấp project.

Hai phần có vai trò riêng:

- `repository` là đích cho phiên bản release, tức version không kết thúc bằng `-SNAPSHOT`.
- `snapshotRepository` là đích cho phiên bản snapshot, tức version kết thúc bằng `-SNAPSHOT`.
- `id` là tên định danh repository trong cấu hình Maven. Giá trị này phải khớp với `<server><id>` trong `settings.xml` để Maven lấy đúng credential.
- `url` là endpoint mà Maven dùng để upload package.

GitLab Maven Package Registry dùng cùng endpoint project cho release và snapshot; Maven chọn cấu hình phù hợp dựa trên hậu tố version. Với một Maven repository khác, URL hoặc chính sách release/snapshot có thể khác nhau theo hệ thống.

Không đặt username, password, access token hoặc job token trực tiếp trong `pom.xml`. POM thường được commit vào repository và có thể được đọc bởi mọi người có quyền xem mã nguồn. Credential phải được cung cấp riêng qua Maven settings hoặc secret store của CI.

## 4. Release và snapshot

Maven phân biệt release với snapshot bằng hậu tố `-SNAPSHOT` trong version:

| Loại | Ví dụ | Repository được chọn | Đặc điểm |
| --- | --- | --- | --- |
| Snapshot | `1.5.0-SNAPSHOT` | `snapshotRepository` | Bản phát triển có thể được cập nhật; repository quản lý metadata để consumer nhận bản snapshot mới |
| Release | `1.4.0` | `repository` | Phiên bản phát hành; nên giữ bất biến sau khi publish |

Snapshot phù hợp cho tích hợp liên tục khi nhóm muốn project khác thử bản đang phát triển. Release phù hợp với phiên bản đã được kiểm thử và phê duyệt để consumer sử dụng ổn định.

Một quy trình thường gặp:

1. Nhánh phát triển giữ version `1.5.0-SNAPSHOT` và publish snapshot sau khi các kiểm tra cần thiết thành công.
2. Khi chuẩn bị phát hành, nhóm cập nhật version thành `1.5.0`, kiểm tra changelog và tạo protected tag `v1.5.0`.
3. Pipeline từ protected tag chạy kiểm thử và `mvn deploy` để publish release.
4. Sau khi phát hành, không ghi đè nội dung của version `1.5.0`; bản sửa tiếp theo dùng version mới như `1.5.1`.

Không publish release version lặp lại với nội dung khác nhau. Một số repository chặn redeploy release, một số repository có thể cho phép ghi đè tùy cấu hình; dù hành vi nào, thay đổi binary dưới cùng tọa độ version đều làm giảm khả năng tái lập và truy vết.

## 5. Xác thực khi publish vào GitLab Maven Package Registry

Maven cần credential để upload package. Với GitLab CI/CD, có thể dùng `CI_JOB_TOKEN` hoặc một deploy token có scope phù hợp.

### Dùng `CI_JOB_TOKEN`

`CI_JOB_TOKEN` là token ngắn hạn do GitLab cấp cho job. Với GitLab Maven Package Registry, cách xác thực Maven phổ biến là username `gitlab-ci-token` và password là giá trị `CI_JOB_TOKEN` của job.

Ví dụ file Maven `settings.xml`:

```xml
<settings>
    <servers>
        <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Maven liên kết credential với repository dựa trên `id`. Vì vậy `gitlab-maven` trong `settings.xml` phải khớp với `id` đã khai báo trong `distributionManagement`. Biểu thức `${env.CI_JOB_TOKEN}` tham chiếu biến môi trường tại thời điểm Maven đọc settings; file settings không chứa token cố định.

Job token phù hợp khi pipeline publish trong project sở hữu package và người khởi chạy pipeline có quyền cần thiết. Nếu truy cập project khác, cần kiểm tra chính sách job token allowlist và quyền truy cập package của project đích. Job token không phải quyền vượt qua mọi chính sách của GitLab.

### Dùng Deploy Token

Deploy token phù hợp khi cần credential riêng cho package registry, ví dụ một hệ thống CI hoặc project consumer cần đọc package từ project khác. Khi tạo token, chỉ cấp scope cần thiết:

- `write_package_registry` để publish package.
- `read_package_registry` để tải package.

GitLab hiển thị username và token khi tạo deploy token. Lưu chúng vào CI/CD variables hoặc secret manager; không commit vào POM, `settings.xml` cố định hoặc script. Với biến trong GitLab, bật Masked và Hidden nếu phiên bản hỗ trợ, giới hạn Protected khi chỉ dùng trên protected ref và chọn environment scope phù hợp.

Không cấp scope ghi cho job chỉ cần đọc dependency. Không dùng personal access token có quyền rộng nếu job token hoặc deploy token đủ đáp ứng yêu cầu.

## 6. Tạo Maven settings an toàn trong job

Có thể tạo `settings.xml` trong thư mục home của Runner ngay khi job chạy. Ví dụ dùng `CI_JOB_TOKEN`:

```yaml
publish_library:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  script:
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - mvn --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
```

Here-document dùng delimiter có dấu nháy (`'EOF'`) nên shell ghi nguyên văn `${env.CI_JOB_TOKEN}` vào file. Maven sẽ đọc biến môi trường khi nạp settings. Token không bị thay thế thành chuỗi trong lệnh `cat` và không cần echo ra log.

File settings được tạo trong home của container job và biến mất khi container bị hủy theo vòng đời Runner. Không upload thư mục `$HOME/.m2` thành artifact hoặc cache nếu file settings có chứa credential thực tế. Nếu dùng Deploy Token, thay username/password trong settings bằng biến CI tương ứng, ví dụ `${env.MAVEN_DEPLOY_USER}` và `${env.MAVEN_DEPLOY_TOKEN}`.

## 7. Xuất bản thư viện bằng `mvn deploy`

Maven `deploy` là phase cuối của lifecycle mặc định. Khi chạy:

```bash
./mvnw --batch-mode --no-transfer-progress clean deploy
```

Maven thực hiện các phase đứng trước `deploy`, bao gồm biên dịch, kiểm thử, đóng gói và các bước verify được cấu hình trong project, sau đó upload artifact cùng POM lên repository đã khai báo trong `distributionManagement`.

Nên dùng Maven Wrapper (`mvnw`) để cố định phiên bản Maven trong project. Nếu project không có Wrapper, hãy pin Maven trong image CI và quản lý nâng cấp có chủ đích.

Trước khi publish, xác minh:

- Build và test thành công.
- `groupId`, `artifactId`, `version` và `packaging` đúng.
- Version release không có hậu tố `-SNAPSHOT`.
- Repository ID trong POM khớp server ID trong settings.
- URL endpoint đúng project hoặc repository đích.
- Credential còn hiệu lực và có quyền ghi package.
- Job chỉ chạy trên branch/tag được phép publish.

## 8. Ví dụ GitLab CI publish release từ protected tag

Giả sử POM đã được cập nhật lên version `1.4.0`, `distributionManagement` trỏ đến GitLab Maven Package Registry và nhánh/tag phát hành đã được bảo vệ. Job sau chỉ chạy khi pipeline được tạo từ protected tag:

```yaml
stages:
  - verify
  - publish

maven_verify:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  script:
    - chmod +x mvnw
    - ./mvnw --batch-mode --no-transfer-progress clean verify

publish_release:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - chmod +x mvnw
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - ./mvnw --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
  environment:
    name: package-registry
```

Pipeline trên có hai stage:

1. `maven_verify` chạy `clean verify` để biên dịch, kiểm thử, đóng gói và thực hiện các bước xác minh được cấu hình.
2. `publish_release` chỉ xuất hiện với protected tag. Lệnh `clean deploy` chạy lại lifecycle cần thiết rồi upload release package.

Trong project thực tế, cần bảo đảm version trong POM khớp với tag, ví dụ tag `v1.4.0` tương ứng POM version `1.4.0`. Có thể thêm bước kiểm tra version trước khi publish để ngăn tag và package không đồng nhất. Nếu không muốn build/test lặp lại ở stage publish, có thể thiết kế pipeline truyền đúng artifact Maven đã tạo, nhưng phải bảo đảm POM, metadata và mọi file cần thiết được publish cùng nhau; không chỉ upload riêng JAR.

`environment` ở đây chỉ giúp GitLab ghi nhận job theo môi trường quản lý; nó không thay thế quyền ghi của package registry. Nếu tổ chức yêu cầu phê duyệt phát hành, có thể dùng protected environment và `when: manual` để giới hạn người được phép kích hoạt job.

## 9. Publish snapshot từ nhánh phát triển

Nếu POM đang có version `1.5.0-SNAPSHOT`, Maven sẽ chọn `snapshotRepository` khi chạy `deploy`. Có thể tạo job publish snapshot từ nhánh mặc định:

```yaml
publish_snapshot:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - chmod +x mvnw
    - mkdir -p "$HOME/.m2"
    - |
      cat > "$HOME/.m2/settings.xml" <<'EOF'
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${env.CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - ./mvnw --settings "$HOME/.m2/settings.xml" --batch-mode --no-transfer-progress clean deploy
```

Job này giả định POM trên nhánh mặc định đã mang version kết thúc bằng `-SNAPSHOT`. Nếu POM là release version, Maven sẽ chọn `repository` chứ không chọn `snapshotRepository`. Hãy quản lý version trong source control hoặc dùng quy trình versioning đã được kiểm thử; không tự thay version tùy tiện trong CI mà không bảo đảm POM được publish và consumer có thể sử dụng đúng tọa độ.

Snapshot có thể được cập nhật nhiều lần, vì vậy consumer nên dùng snapshot khi chấp nhận thay đổi trong quá trình phát triển. Với môi trường production, ưu tiên release version bất biến đã được kiểm thử và phê duyệt.

## 10. Quyền publish và quyền đọc package

Việc job có credential không đồng nghĩa job được quyền upload. Cần kiểm tra cả danh tính token, quyền của người tạo pipeline, phạm vi project và chính sách package registry.

| Cách xác thực | Dùng cho | Điều cần kiểm tra |
| --- | --- | --- |
| `CI_JOB_TOKEN` | Publish từ pipeline của project và truy cập package theo quyền job | Người khởi chạy pipeline có quyền cần thiết; project/token policy cho phép thao tác; cross-project access nằm trong allowlist nếu cần |
| Project/group Deploy Token | Publish hoặc tải package bằng credential chuyên biệt | Token có scope `write_package_registry` hoặc `read_package_registry` tương ứng; token chưa hết hạn và còn được cấp quyền |
| Personal Access Token | Trường hợp đặc biệt cần quyền gắn với người dùng | Scope có thể rộng; chỉ dùng khi các loại token phù hợp hơn không đáp ứng và phải quản lý vòng đời/thu hồi chặt chẽ |

Một số điểm thực hành:

- Tách token chỉ đọc và token ghi. Job chạy test hoặc consumer chỉ cần `read_package_registry`.
- `CI_JOB_TOKEN` được GitLab cấp riêng cho từng job, nên biến này cũng tồn tại trong các job khác; quyền thực tế bị giới hạn bởi chính sách job token và quyền của người khởi chạy pipeline. Chỉ thực hiện thao tác publish trong job phát hành. Nếu cần một credential ghi chỉ được cấp cho job đó, dùng Deploy Token lưu trong CI/CD variable được bảo vệ và giới hạn environment scope thành `package-registry`, đồng thời chỉ khai báo environment này ở job publish.
- Nếu pipeline từ fork hoặc nguồn không tin cậy, không cấp credential publish.
- Với job token truy cập project khác, cấu hình job token allowlist ở project đích và kiểm tra quyền người dùng liên quan.
- Thu hồi token ngay khi nghi ngờ lộ hoặc khi không còn cần thiết; dùng thời hạn hết hạn và quy trình xoay vòng.
- Không in token bằng `echo`, không bật debug trace khi xử lý secret và không lưu settings có credential vào artifact/cache.

## 11. Consumer tải thư viện từ Maven repository

Sau khi publish thành công, project khác có thể khai báo repository và dependency trong `pom.xml`:

```xml
<repositories>
    <repository>
        <id>gitlab-maven</id>
        <url>https://gitlab.example.com/api/v4/projects/1234/packages/maven</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>payment-client</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

Consumer cần quyền đọc package. Trong CI, có thể cấu hình Maven server cùng ID `gitlab-maven` với `CI_JOB_TOKEN` nếu job token được phép truy cập project sở hữu package, hoặc dùng Deploy Token có `read_package_registry`. Với project khác, kiểm tra allowlist và quyền truy cập cross-project trước khi chẩn đoán là lỗi Maven.

Nếu Maven trả lỗi `401 Unauthorized` hoặc `403 Forbidden`, hãy kiểm tra URL, server ID, username/password, scope token, quyền project và job token allowlist. Nếu trả `404 Not Found`, kiểm tra tọa độ artifact, version, project ID và package đã được publish vào đúng registry chưa.

## 12. Kiểm tra package sau khi xuất bản

Sau `mvn deploy`, không nên chỉ dựa vào exit code của job. Hãy xác minh package có thể được consumer tải và dùng:

1. Kiểm tra log Maven cho biết upload JAR và POM thành công.
2. Mở GitLab Package Registry của project và tìm đúng `groupId`, `artifactId`, `version`.
3. Tạo một job hoặc project consumer nhỏ với quyền đọc để resolve dependency.
4. Kiểm tra nội dung JAR và POM, bao gồm dependency metadata và version.
5. Ghi lại commit, tag và pipeline ID đã tạo package để truy vết.
6. Nếu repository yêu cầu signature, checksum hoặc staging/release promotion, thực hiện theo chính sách repository.

Với thư viện được sử dụng rộng rãi, nên có quy trình phát hành bao gồm review thay đổi API, cập nhật version, changelog, kiểm thử tương thích và thông báo cho consumer. CI có thể tự động hóa upload nhưng quyết định phát hành vẫn phải tuân theo chính sách quản trị của tổ chức.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `401 Unauthorized` khi deploy | Thiếu credential, sai username/password hoặc token hết hạn | Kiểm tra Maven `settings.xml`, biến CI và token còn hiệu lực; không in secret ra log |
| `403 Forbidden` khi deploy | Token xác thực được nhưng không có quyền ghi hoặc job token bị giới hạn | Kiểm tra role, scope `write_package_registry`, protected ref và allowlist |
| Maven không dùng credential đã cấu hình | `<server><id>` không khớp `distributionManagement` repository ID | Đồng bộ ID trong POM và settings |
| Upload vào sai repository | Sai project ID, hostname hoặc endpoint | Kiểm tra URL Maven registry và project sở hữu package |
| Snapshot bị gửi như release | Version không kết thúc bằng `-SNAPSHOT` | Kiểm tra version trong POM; Maven chọn repository theo hậu tố version |
| Release bị từ chối hoặc ghi đè | Version đã tồn tại và repository không cho redeploy | Tăng version và phát hành bản mới; không tái sử dụng release version cho binary khác |
| Consumer không tải được dependency | Sai tọa độ, thiếu quyền đọc hoặc project đích chưa được allowlist | Kiểm tra repository URL, dependency coordinates, `read_package_registry` và job token allowlist |
| Token xuất hiện trong log hoặc artifact | Script echo secret, debug trace hoặc upload settings | Xoay vòng/thu hồi token, xóa dữ liệu bị lộ theo quy trình và chuyển secret sang CI variables/secret manager |

## 14. Tình huống tự kiểm tra

**Tình huống 1:** POM khai báo `<version>1.5.0-SNAPSHOT</version>`. Khi chạy `mvn deploy`, Maven dùng phần nào trong `distributionManagement`?

**Trả lời:** Maven dùng `snapshotRepository`, vì version kết thúc bằng `-SNAPSHOT`.

**Tình huống 2:** `distributionManagement` khai báo repository ID là `gitlab-maven`, nhưng settings dùng server ID `maven-gitlab`. Vì sao upload có thể không xác thực được?

**Trả lời:** Maven ghép credential với repository dựa trên ID. Hai ID không khớp nên Maven không tìm được server credential tương ứng. Hãy dùng cùng một ID ở cả POM và settings.

**Tình huống 3:** Job có `CI_JOB_TOKEN` nhưng upload trả `403 Forbidden`. Cần kiểm tra gì?

**Trả lời:** Kiểm tra quyền của người khởi chạy pipeline, chính sách package registry, project đích và job token allowlist nếu truy cập cross-project. Có token không có nghĩa token được phép ghi vào mọi project.

**Tình huống 4:** Một job consumer chỉ tải thư viện từ Maven registry. Token cần scope nào?

**Trả lời:** Deploy Token chỉ cần scope `read_package_registry`. Không cấp `write_package_registry` nếu job không publish package.

**Tình huống 5:** Nhóm đã publish JAR thành GitLab job artifact nhưng project khác không thể khai báo dependency Maven để tải. Vì sao?

**Trả lời:** GitLab job artifact chỉ là file đầu ra của pipeline. Muốn consumer dùng tọa độ Maven, cần publish JAR và POM vào Maven repository bằng `mvn deploy` hoặc cơ chế publish tương ứng.

## Kết luận

Xuất bản thư viện Java yêu cầu cấu hình đúng tọa độ Maven, `distributionManagement` và credential có quyền ghi vào repository. Maven `deploy` chạy các phase cần thiết rồi upload package; version `-SNAPSHOT` được gửi đến `snapshotRepository`, còn release version được gửi đến `repository`. Trong GitLab CI/CD, ưu tiên `CI_JOB_TOKEN` hoặc Deploy Token với scope tối thiểu, lưu credential trong Maven settings được tạo tại runtime và chỉ cho job publish chạy trên ref được bảo vệ. Sau khi upload, kiểm tra package trong registry và xác minh một consumer có quyền đọc thực sự resolve được dependency.
