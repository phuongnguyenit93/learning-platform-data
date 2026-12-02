# Tích hợp pipeline xuất bản bằng danh tính máy build

Trong chuỗi build và phát hành, Nexus Repository cần nhận biết được pipeline nào đang xuất bản artifact và giới hạn pipeline đó trong đúng repository, đúng định dạng và đúng thao tác. Cách làm phù hợp là cấp cho mỗi pipeline hoặc nhóm pipeline một danh tính máy (service account) riêng, lưu credential trong secret store của CI và cấu hình client dùng danh tính đó khi publish.

Lab này xây dựng một luồng xuất bản có thể truy vết: tạo service account cho CI, gán quyền tối thiểu trên hosted repository, cấu hình credential an toàn, tích hợp Maven vào pipeline, kiểm chứng artifact sau khi upload và xem dấu vết hoạt động trong Nexus. Cuối bài có phần mở rộng cho npm và Docker để áp dụng cùng nguyên tắc cho các định dạng khác mà module sử dụng.

## 1. Mục tiêu và sơ đồ luồng

Sau khi hoàn thành, bạn có thể:

- Phân biệt tài khoản người dùng với danh tính máy build.
- Tạo role và service account chỉ có quyền cần thiết để publish.
- Cấp credential cho pipeline mà không ghi bí mật vào source code.
- Cấu hình Maven deploy vào hosted repository release hoặc snapshot.
- Tải lại artifact qua endpoint consumer và kiểm tra tính toàn vẹn.
- Xác minh request được ghi nhận dưới đúng danh tính máy trong log/audit.
- Áp dụng cùng mô hình credential cho npm hoặc Docker.

Luồng thực hành:

```mermaid
flowchart LR
    A[CI pipeline] --> B[Secret store]
    B --> C[Service account credential]
    C --> D[Maven / npm / Docker client]
    D --> E[Nexus hosted repository]
    E --> F[Group repository]
    F --> G[Consumer tải artifact]
    E --> H[Request / audit log]
```

Pipeline sử dụng service account để ghi vào hosted repository. Các ứng dụng và job chỉ tải dependency sử dụng danh tính consumer có quyền đọc. Group repository là endpoint phân phối; pipeline publish phải trỏ đến hosted repository được chỉ định.

## 2. Chuẩn bị môi trường

Cần có:

- Một Nexus Repository đang hoạt động và có HTTPS hợp lệ.
- Quyền quản trị để tạo user, role và repository test.
- Một CI runner có JDK, Maven và quyền truy cập mạng đến Nexus.
- Một project Maven nhỏ có thể build thành JAR.
- Secret store của CI để lưu username và password/token.
- Một hosted Maven repository và một group repository dùng để kiểm tra.

Dùng các tên minh họa sau trong lab; thay bằng tên thực tế của môi trường:

| Thành phần | Giá trị ví dụ | Vai trò |
|---|---|---|
| Service account | `svc-ci-maven-publisher` | Danh tính pipeline publish |
| Role | `role-ci-maven-publisher` | Tập quyền tối thiểu |
| Hosted release | `maven-releases` | Nhận artifact release |
| Hosted snapshot | `maven-snapshots` | Nhận artifact snapshot |
| Group download | `maven-public` | Endpoint consumer tải dependency |
| Secret username | `NEXUS_USERNAME` | Username trong CI secret store |
| Secret password | `NEXUS_PASSWORD` | Password hoặc token trong CI secret store |

Không dùng tài khoản quản trị Nexus để chạy pipeline. Không dùng tài khoản cá nhân của developer làm danh tính publish tự động.

## 3. Tạo role với quyền tối thiểu

Trong giao diện quản trị Nexus, mở phần Security và Roles (tên mục có thể thay đổi theo phiên bản). Tạo role `role-ci-maven-publisher` và chỉ thêm privilege cần để publish vào hosted repository đích.

Với Maven hosted repository, publisher thường cần quyền đọc/duyệt nếu pipeline có bước xác minh, cùng quyền thêm và cập nhật component trên repository tương ứng. Tên privilege cụ thể được Nexus tạo theo format và repository; chọn privilege gắn với đúng repository, không cấp quyền toàn hệ thống.

| Thao tác | Quyền cần xem xét | Phạm vi |
|---|---|---|
| Publish artifact | Add và edit component | Hosted release/snapshot được chỉ định |
| Xác minh artifact vừa publish | Read và browse | Hosted hoặc group cần kiểm tra |
| Tải dependency cho build | Read và browse | Group repository |
| Xóa artifact | Không cấp cho publisher mặc định | Chỉ cấp riêng nếu có quy trình cleanup được kiểm soát |
| Quản trị repository/user/role | Không cấp | Chỉ administrator |

Nếu pipeline chỉ xuất bản release, không cấp quyền ghi vào snapshot repository và ngược lại. Nếu một pipeline cần publish cả hai loại, chỉ gán cả hai repository privileges khi nhiệm vụ thực sự yêu cầu.

Tạo một user/service account có username `svc-ci-maven-publisher`, đặt mật khẩu/token mạnh theo cơ chế xác thực đang dùng và gán role vừa tạo. Ghi lại owner nghiệp vụ của account, pipeline được phép sử dụng và quy trình thu hồi khi pipeline ngừng hoạt động.

Không cấp quyền delete cho pipeline publish chỉ để dọn artifact thử nghiệm. Dùng version duy nhất và retention/cleanup policy để quản lý dữ liệu kiểm chứng.

## 4. Lưu credential trong CI secret store

Tạo hai secret trong CI:

- `NEXUS_USERNAME` = username của service account.
- `NEXUS_PASSWORD` = password hoặc token trong CI secret store.

Giới hạn secret theo project/environment cần publish. Với môi trường production, dùng protected environment hoặc cơ chế phê duyệt release của CI. Không đưa secret vào file POM, biến được in ra log, tham số dòng lệnh có thể bị ghi lại hoặc artifact build.

Maven có thể đọc biến môi trường trong `settings.xml`. Tạo file settings cho job với cấu trúc sau:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Giá trị `id` trong mỗi `server` phải khớp với `id` của repository tương ứng trong `distributionManagement`. File settings có thể được commit dưới dạng template không chứa bí mật; credential thật chỉ được cung cấp trong môi trường pipeline. Nếu CI sinh file settings lúc chạy, giới hạn quyền đọc và xóa file sau job.

Nếu Nexus dùng user token hoặc cơ chế token khác, tuân theo cách cấp và luân chuyển credential của phiên bản/cấu hình đang triển khai. Không giả định mọi phiên bản Nexus có cùng loại token hoặc cùng cách bật xác thực.

## 5. Cấu hình Maven project để publish

Trong POM, khai báo endpoint hosted release và snapshot. Đây là cấu hình đích publish, không phải URL group dùng để tải dependency.

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>sample-service</artifactId>
  <version>1.2.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Khi version kết thúc bằng `-SNAPSHOT`, Maven sử dụng `snapshotRepository`. Với version release như `1.2.0`, Maven dùng `repository`. Hosted repository phải có version/deployment policy phù hợp. Release nên dùng version bất biến và tạo version mới cho mỗi lần phát hành.

Không đặt username/password trong POM. POM chỉ chứa repository ID và URL; Maven ghép ID với server credential trong settings.

## 6. Tích hợp bước publish vào pipeline

### Lệnh build và deploy

Trong job chạy trên runner đã được cấp hai biến secret, thực hiện:

```bash
mvn --batch-mode --no-transfer-progress clean deploy
```

Goal `deploy` chạy các phase trước đó của lifecycle, bao gồm build, test và package theo cấu hình project, rồi publish artifact theo `distributionManagement`. Một lệnh `clean deploy` đã bao gồm các bước verify trước deploy; không cần chạy `clean verify` rồi chạy deploy lần nữa. Không dùng `-DskipTests` trong pipeline phát hành chỉ để né lỗi test.

Nếu job cần chọn file settings riêng, truyền đường dẫn bằng tùy chọn `-s`:

```bash
mvn --batch-mode --settings "$CI_MAVEN_SETTINGS" clean deploy
```

`CI_MAVEN_SETTINGS` là đường dẫn đến file settings tạm do CI tạo. Không in nội dung file settings ra log.

### Ví dụ GitHub Actions

Ví dụ sau minh họa một job chỉ publish khi có push lên nhánh `main`. Tạo repository secrets `NEXUS_USERNAME` và `NEXUS_PASSWORD`; tạo Maven settings template trong repository ở `.mvn/settings-ci.xml`, chỉ chứa biến môi trường như ví dụ trên.

```yaml
name: Publish to Nexus

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: nexus-ci
    env:
      NEXUS_USERNAME: ${{ secrets.NEXUS_USERNAME }}
      NEXUS_PASSWORD: ${{ secrets.NEXUS_PASSWORD }}
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Build, test and publish
        run: mvn --batch-mode --settings .mvn/settings-ci.xml clean deploy
```

Trong file workflow thực tế, biểu thức lấy secret của GitHub Actions phải viết đúng cú pháp `${{ secrets.NEXUS_USERNAME }}` và `${{ secrets.NEXUS_PASSWORD }}`. Ví dụ đang publish version snapshot vào môi trường CI; với release, chuyển project version sang version không có hậu tố `-SNAPSHOT`, dùng hosted release repository và environment production có phê duyệt.

Không cấp secret publish cho job chạy code pull request không đáng tin cậy, đặc biệt pull request từ fork. Tách job kiểm tra build (không có secret publish) khỏi job phát hành (chỉ chạy trên nhánh/tag và environment được bảo vệ). Nếu dùng Jenkins, GitLab CI hoặc nền tảng khác, áp dụng cùng nguyên tắc: lấy credential từ credential store, bind vào đúng stage publish và không in secret.

## 7. Xác minh artifact đã được xuất bản

Sau khi job thành công, kiểm tra cả phía Nexus và phía consumer.

1. Mở hosted repository trong Nexus và xác nhận tọa độ artifact, version, POM và file JAR.
2. Xem request log để xác nhận thao tác upload đến đúng repository.
3. Kiểm tra danh tính request là service account của pipeline (nếu log/audit của cấu hình hiện tại ghi nhận principal).
4. Dùng một local repository Maven mới để tải artifact qua endpoint group consumer.
5. So sánh SHA-256 của file tải về với file được tạo trong pipeline.

Ví dụ tải artifact bằng local repository tạm:

```bash
mvn --batch-mode -Dmaven.repo.local="$RUNNER_TEMP/m2-consumer-check" org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get -Dartifact=com.example.platform:sample-service:1.2.0-SNAPSHOT -Dtransitive=false
```

Cấu hình Maven settings của consumer để tải qua group repository `maven-public`. Ví dụ trên dùng version snapshot đúng với POM ở phần trước. Với release, đổi tọa độ sang version không có hậu tố `-SNAPSHOT` và kiểm tra hosted release repository.

Nếu cần kiểm tra hash, tính SHA-256 của JAR trong workspace build và file vừa tải về. Ví dụ trên runner Linux:

```bash
sha256sum target/sample-service-1.2.0-SNAPSHOT.jar
sha256sum "$DOWNLOADED_JAR"
```

Đặt `DOWNLOADED_JAR` thành đường dẫn file JAR vừa được Maven tải vào local repository tạm. Hai giá trị phải giống nhau. Với Windows có thể dùng `Get-FileHash -Algorithm SHA256`. Với môi trường có nhiều node hoặc proxy, xác minh request log cho thấy download đi qua endpoint group dự kiến.

Build thành công nhưng không tìm thấy request upload trong Nexus có thể là dấu hiệu job đã dùng nhầm profile, nhầm POM hoặc không chạy phase deploy. Artifact có trong hosted nhưng không tải được qua group thường liên quan đến group membership, URL hoặc quyền đọc.

## 8. Mở rộng mô hình danh tính máy cho npm và Docker

Nguyên tắc không đổi: một publisher account riêng cho pipeline, secret nằm trong CI, quyền ghi chỉ trên hosted repository tương ứng và consumer account chỉ có quyền đọc.

### npm

Tạo npm hosted repository và group/proxy endpoint cho consumer. Cấp token cho service account có quyền publish vào hosted npm repository. Trong job, tạo cấu hình npm tạm:

```ini
registry=https://nexus.example.com/repository/npm-hosted/
//nexus.example.com/repository/npm-hosted/:_authToken=${NEXUS_NPM_TOKEN}
always-auth=true
```

Đường dẫn token trong `.npmrc` phải khớp host và path của registry endpoint. Đặt biến token từ CI secret. Publish package thử nghiệm có tên/version duy nhất bằng `npm publish` với registry hosted; sau đó dùng consumer tải package qua group endpoint và xác minh integrity từ lockfile hoặc metadata.

Không dùng token publisher cho job chỉ chạy `npm ci`. Không lưu file `.npmrc` chứa token vào artifact hoặc cache CI.

### Docker

Xác định đúng Docker registry connector và port được cấu hình trong Nexus. Service account cần quyền push vào Docker hosted repository; consumer chỉ cần quyền pull từ endpoint group/proxy nếu triển khai mô hình đó.

Đăng nhập bằng password lấy từ secret store qua stdin:

```bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" | docker login nexus.example.com:18443 --username "$NEXUS_DOCKER_USER" --password-stdin
docker build -t nexus.example.com:18443/team/app:ci-12345 .
docker push nexus.example.com:18443/team/app:ci-12345
```

Sau khi push, pull image qua endpoint consumer và kiểm tra digest. Dùng tag duy nhất cho test; với phát hành, ghi nhận digest để đảm bảo triển khai đúng nội dung đã kiểm chứng.

## 9. Kiểm tra quyền và vòng đời service account

Chạy các phép thử sau trong repository test:

| Kiểm tra | Danh tính | Kết quả mong đợi |
|---|---|---|
| Upload vào hosted được chỉ định | Publisher | Thành công |
| Upload vào hosted không được cấp quyền | Publisher | Bị từ chối |
| Download từ group | Consumer | Thành công |
| Upload vào hosted bằng consumer | Consumer | Bị từ chối |
| Xóa artifact | Publisher | Bị từ chối nếu không được cấp delete |
| Publish version đã tồn tại khi redeploy bị cấm | Publisher | Bị từ chối theo policy |

Mã HTTP cụ thể có thể phụ thuộc phiên bản, cấu hình quyền và lớp reverse proxy. Đánh giá response cùng request/audit log để xác nhận đúng principal và đúng nguyên nhân.

Service account phải có owner, mục đích, danh sách pipeline được phép dùng và chu kỳ rà soát. Khi thay đổi người phụ trách, pipeline hoặc môi trường, cập nhật quyền tương ứng. Khi nghi ngờ credential bị lộ hoặc pipeline ngừng sử dụng:

1. Thu hồi hoặc vô hiệu hóa credential cũ.
2. Cấp credential mới qua secret store.
3. Cập nhật pipeline và xác minh một lần publish/download.
4. Xem log để phát hiện lần sử dụng bất thường.
5. Xóa secret cũ khỏi CI sau khi chuyển đổi hoàn tất.

Tách account theo môi trường hoặc mức độ tin cậy nếu cần giới hạn phạm vi sự cố. Không dùng chung một credential có quyền publish production cho mọi nhánh, mọi project và mọi developer.

## 10. Bài tập thực hành và tiêu chí hoàn thành

Thực hiện các nhiệm vụ sau trên môi trường test:

- [ ] Tạo role publisher với quyền add/edit đúng hosted repository.
- [ ] Tạo service account riêng và gán role.
- [ ] Lưu username/password hoặc token vào secret store của CI.
- [ ] Cấu hình Maven settings bằng biến môi trường và POM bằng distributionManagement.
- [ ] Chạy pipeline build, test và deploy thành công.
- [ ] Tải artifact qua group bằng consumer và local cache mới.
- [ ] So sánh SHA-256 của artifact upload và download.
- [ ] Thử upload bằng consumer và xác nhận bị từ chối.
- [ ] Kiểm tra request/audit log ghi nhận đúng danh tính máy build.
- [ ] Xác nhận log và artifact pipeline không chứa secret.

Bài thực hành đạt khi pipeline publish được artifact vào đúng hosted repository bằng service account, consumer tải được đúng nội dung qua endpoint phân phối, phép thử quyền âm bị từ chối và log có đủ bằng chứng truy vết. Lưu lại POM/settings template đã loại bí mật, cấu hình pipeline, role/privilege được cấp, tọa độ artifact, checksum và kết quả kiểm thử.

## 11. Sự cố thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Maven trả 401 | Secret thiếu/sai, token hết hạn hoặc server ID không khớp | Kiểm tra secret binding và ID trong settings/POM |
| Maven trả 403 | Service account thiếu quyền add/edit trên hosted | Kiểm tra role và privilege gắn đúng repository |
| Build thành công nhưng không có artifact trong Nexus | Job không chạy deploy, dùng nhầm profile/POM hoặc deploy URL khác | Kiểm tra command, effective POM và log deploy |
| Upload thành công nhưng consumer không tải được | Hosted chưa nằm trong group hoặc consumer thiếu quyền read | Kiểm tra group membership, URL và quyền |
| Release bị từ chối khi publish lại | Repository không cho redeploy | Tạo version release mới, giữ tính bất biến |
| Pipeline cá nhân chạy được nhưng CI thất bại | CI dùng user/settings/secret khác | Kiểm tra identity thực tế của job, settings path và biến môi trường |
| Log CI chứa credential | Lệnh hoặc bước debug in secret | Dừng phát hành, rotate credential và sửa cách truyền secret |

Khi có lỗi, giữ lại thời điểm, build ID, repository, tọa độ artifact, response đã loại bí mật và request ID. Đối chiếu request log/audit log để biết Nexus đã nhận request bằng danh tính nào. Không khắc phục lỗi bằng cách cấp quyền admin hoặc nhúng mật khẩu trực tiếp vào POM.

Một pipeline xuất bản đáng tin cậy phải có danh tính máy rõ ràng, quyền tối thiểu, credential được quản lý tập trung và bằng chứng cho cả upload lẫn download. Duy trì các kiểm tra này sau mỗi lần đổi credential, quyền repository hoặc cấu hình CI để bảo đảm chuỗi phát hành luôn truy vết được.

