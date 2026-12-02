# Xuất bản đủ dữ liệu nhị phân cùng siêu dữ liệu phụ thuộc trong Sonatype Nexus Repository

## Mục tiêu bài học

Một pipeline có thể báo **publish thành công**, nhưng ứng dụng tiêu thụ vẫn không build được vì chỉ có file JAR mà thiếu POM, npm package thiếu dependency metadata, hoặc Docker image có manifest tham chiếu đến layer không đọc được. Để artifact thực sự tái sử dụng được qua CI/CD, cần phát hành **cả nội dung nhị phân và thông tin phụ thuộc có ý nghĩa theo từng định dạng**.

Trong **Sonatype Nexus Repository**, nhiệm vụ của nhóm phát hành là đảm bảo một phiên bản package có thể được tìm thấy, đọc được, kiểm tra được và sử dụng đúng từ một client sạch — chứ không đơn thuần có một bản ghi trong giao diện quản trị.

Sau bài học thuộc chương **Quy trình xuất bản**, người học có thể:

1. Phân biệt nội dung byte, metadata theo giao thức package, metadata nội bộ Nexus và dữ liệu provenance/bảo mật bổ sung.
2. Xác định bộ artifact cần publish của Maven, npm, Docker/OCI; hiểu Maven POM, npm `package.json`/registry metadata và Docker manifest/config/layer.
3. Thiết kế luồng phát hành có các bước build, kiểm thử, kiểm tra metadata, publish vào hosted, tải lại qua group/endpoint đọc và đối chiếu checksum/digest.
4. Xử lý dependency bắc cầu, parent/BOM, npm dependencies/peer dependencies, image tag/digest và image đa kiến trúc.
5. Kiểm soát quyền, version bất biến, retry sau lỗi upload, retention/backup và khả năng rollback.
6. Phân biệt “đã có byte” với “client tiêu thụ được” và viết bài kiểm thử end-to-end trên CI runner sạch.

> **Lưu ý phiên bản:** Ví dụ tập trung vào Nexus Repository 3, nhưng chính sách repository, tính năng, HTTP endpoint và cách phân phối từng định dạng có thể khác theo phiên bản/edition. Lệnh và hostname minh họa cần được điều chỉnh, xác minh trên phiên bản Maven/npm/Docker/Nexus đang dùng trước khi áp dụng production.

## 1. “Xuất bản đầy đủ” nghĩa là gì?

Một artifact được coi là **đủ để tiêu thụ** khi một client được cấp quyền có thể nhận đúng phiên bản và toàn bộ nội dung/phụ thuộc cần thiết theo giao thức package, sau đó hoàn thành các thao tác kiểm thử đã thỏa thuận.

Ví dụ đơn giản:

- Với **Maven**, một JAR phải đi cùng POM phù hợp để Maven hiểu GAV và các dependencies; đôi khi còn cần parent POM, BOM, các module phụ hoặc classifier.
- Với **npm**, một tarball chứa mã nguồn đã đóng gói phải đi cùng metadata package/phiên bản mà npm registry dùng để phân giải, gồm các khai báo dependency và URL/integrity phù hợp.
- Với **Docker/OCI**, một image bao gồm manifest và các đối tượng mà manifest tham chiếu: config, layers, hoặc các manifest con trong một multi-platform index.

Điều đó không có nghĩa mọi byte và mọi metadata phải nằm trong một file duy nhất. Nexus quản lý **asset, component, đường dẫn và blob** theo cấu trúc/format tương ứng, trong khi client sử dụng các API/metadata của riêng hệ sinh thái.

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Binary/content** | Byte thực tế của một tài nguyên | `.jar`, npm `.tgz`, OCI image layer |
| **Metadata theo định dạng** | Giúp tool phân giải package, phụ thuộc, nội dung cần tải | Maven POM, npm package metadata, Docker/OCI manifest |
| **Metadata quản lý trong Nexus** | Mapping repository, asset/path, thông tin lưu trữ và trạng thái | Component/asset, blob reference, checksum, thông tin theo format |
| **Provenance/attestation bổ sung** | Ghi lại ai/điều kiện nào tạo và phê duyệt bản phát hành | CI run, commit, chữ ký, SBOM, kết quả kiểm thử |

**Một tệp metadata theo ý nghĩa nghiệp vụ vẫn là dữ liệu byte khi lưu/truyền.** Ví dụ POM là XML được tải như một asset; Docker manifest là JSON có digest riêng. Không đồng nhất “metadata” với một bảng cơ sở dữ liệu cụ thể.

### 1.1. Cái gì không đủ?

| Cách làm chưa đủ | Hậu quả có thể xảy ra |
| --- | --- |
| Chỉ upload JAR vào hosted | Maven thiếu POM/dependencies hoặc không phân giải đúng module |
| Publish POM có version/GAV sai | Client tải nhầm/không tìm được asset, dependency tree sai |
| Publish npm tarball không qua luồng registry phù hợp | Registry metadata/version/dist-tags không tương thích với npm client |
| Chỉ lưu Docker image dưới dạng file tar tùy ý | Docker Registry client không tự có manifest/layer theo API registry |
| Chỉ kiểm tra `200 OK` của một URL | Không chứng minh đủ transitive dependencies, plugin hoặc image layers |
| Chỉ kiểm tra Nexus UI/search | Có thể chưa kiểm tra được byte thật, quyền của client hoặc runtime |
| Chỉ so tên tag/version | Tag hoặc release bị thay nội dung có thể trả byte khác lần trước |
| Có backup blob nhưng thiếu metadata/cấu hình | Restore có thể không tái lập được ánh xạ từ package đến nội dung |

### 1.2. Quy trình tổng quát

~~~mermaid
flowchart TD
    SRC["Source/commit và dependency đã kiểm soát"]
    B["Build + test"]
    PACK["Đóng gói binary + metadata đúng định dạng"]
    CHECK["Kiểm tra GAV/version, dependencies, checksum, license"]
    PUB["Publish qua giao thức vào Nexus hosted"]
    GET["Client sạch tải lại từ endpoint đọc"]
    VERIFY["Kiểm byte, dependency graph và smoke test"]
    REC["Lưu vết release, retention, backup và khả năng rollback"]

    SRC --> B --> PACK --> CHECK --> PUB --> GET --> VERIFY --> REC
~~~

Nexus có thể chứa nhiều **hosted** cho các định dạng khác nhau; các **proxy** giúp truy cập/cache dependency từ upstream, và **group** thường dùng làm endpoint đọc tổng hợp. Với quy trình phổ biến, **publish trực tiếp vào hosted**, rồi cho các client tiêu thụ đọc qua group/registry endpoint phù hợp. Không mặc định mọi group đều là đích ghi.

## 2. Thiết kế hợp đồng phát hành trước khi viết lệnh

Một pipeline phát hành nên biết rõ:

- **Định danh:** package name hoặc GAV, version, repository đích, định dạng và classifier/tag khi cần.
- **Bộ nội dung:** JAR/POM/module, npm tarball/manifest metadata, OCI manifest/config/layers.
- **Quan hệ phụ thuộc:** dependency bắc cầu, BOM/parent, registry source, image base và external runtime prerequisites.
- **Tính bất biến:** cùng một version release hoặc digest phải tham chiếu nội dung đã duyệt; tag động được quản lý riêng.
- **Quyền:** ai được ghi, ai chỉ được đọc; không dùng admin token trong mọi CI job.
- **Xác minh:** hash/digest kỳ vọng, thử tải lại từ một client khác và chạy smoke test.
- **Nguồn gốc:** commit, CI run, toolchain, môi trường, bản phê duyệt, yêu cầu SBOM/chữ ký nếu áp dụng.
- **Vòng đời:** thời gian giữ, khả năng rollback, RPO/RTO và backup.

Ví dụ bản ghi phát hành độc lập với định dạng:

~~~yaml
release:
  service: payment-api
  version: "2.4.0"
  sourceCommit: "<commit-id-from-ci>"
  ciRun: "<ci-run-id>"
  repository: "<hosted-repository>"
  artifacts:
    - name: "<package-or-image-reference>"
      sha256: "<verified-hex-digest>"
  approvedFor: ["staging"]
  provenanceRef: "<immutable-build-record>"
~~~

Đây là **schema minh họa cho hồ sơ phát hành**, không phải YAML cấu hình Nexus, không phải cấu trúc dữ liệu mà Nexus tự tạo hoặc bắt buộc lưu. Nên liên kết dữ liệu này với CI, hệ thống phê duyệt hoặc kho lưu hồ sơ được quản trị.

## 3. Phân biệt đường publish và đường consume

~~~mermaid
flowchart LR
    CI["CI publisher"]
    MH["Maven hosted"]
    NH["npm hosted"]
    DH["Docker hosted"]
    MG["Maven group đọc"]
    NG["npm group đọc"]
    DG["Docker endpoint đọc/group nếu hỗ trợ"]
    MP["Maven proxy"]
    NP["npm proxy"]
    DP["Docker proxy"]
    CONS["Developer / CI / CD consumers"]

    CI -->|"mvn deploy"| MH
    CI -->|"npm publish"| NH
    CI -->|"docker push"| DH

    MH --> MG
    MP --> MG
    NH --> NG
    NP --> NG
    DH --> DG
    DP --> DG

    CONS -->|"Maven resolve"| MG
    CONS -->|"npm install"| NG
    CONS -->|"Docker pull"| DG
~~~

*Mô hình logic; không ngụ ý Maven/npm/Docker có cùng đường URL, hoặc Docker group được mọi phiên bản hỗ trợ như nhau.*

### 3.1. Hosted là nơi kiểm soát bản xuất bản

- Maven hosted nhận JAR, POM và những asset đi kèm qua Maven deploy.
- npm hosted nhận package qua npm registry publish protocol.
- Docker hosted nhận manifest và blobs qua Docker Registry API.
- Proxy có mục đích **đọc/cache từ nguồn ngoài**, không phải nơi tự ý upload release nội bộ.
- Group giúp **đọc tổng hợp** các repository member đúng định dạng, không lưu bản sao độc lập của tất cả nội dung.

### 3.2. Quyền và endpoint phải tách biệt

Một CI publisher chỉ nên có quyền publish vào hosted cần thiết. Một job kiểm thử hoặc triển khai chỉ cần quyền đọc ở endpoint được phép. Maven deployment credentials, npm token và Docker login secret nên do secret manager/CI cấp tại runtime. Không đưa tài khoản quản trị, mật khẩu hoặc token thật vào `pom.xml`, `package.json`, Dockerfile hay repository Git.

Với Docker, hostname/port/connector và reverse proxy phải được cấu hình phù hợp với registry client; không tự áp dụng URL kiểu `/repository/<name>/` của Maven/npm cho mọi Docker deployment.

## 4. Maven: bộ nội dung cần xuất bản

Một thư viện Java có tọa độ:

~~~text
vn.example.platform:payment-client:2.4.0
~~~

Bản release thông thường có thể gồm:

~~~text
vn/example/platform/payment-client/2.4.0/
├── payment-client-2.4.0.jar
├── payment-client-2.4.0.pom
├── payment-client-2.4.0-sources.jar    (nếu phát hành)
└── payment-client-2.4.0-javadoc.jar    (nếu phát hành)
~~~

Đây là **Maven logical layout**. Nexus quyết định cách lưu byte trong blob store; checksum và version metadata cũng có thể được Maven/Nexus xử lý theo hành vi phiên bản.

### 4.1. JAR và POM cùng quan trọng

- **JAR** cung cấp mã thư viện được build.
- **POM** mô tả `groupId`, `artifactId`, `version`, `packaging`, dependency và metadata theo Maven.
- **Parent POM** hoặc **BOM** có thể cung cấp dependency management; consumer phải phân giải được các tham chiếu đó.
- **Classifier** như `sources`/`javadoc` là các asset bổ sung cùng GAV khi dự án có phát hành.
- **`maven-metadata.xml`** tham gia vào phân giải version/snapshot theo Maven; không được coi là bản thay thế của POM hoặc JAR.

Một JAR compile được trên máy publisher không chứng minh một runner mới có đủ transitive dependencies. Maven client thường phải đọc POM và các POM phụ thuộc; vì vậy **kiểm tra publish JAR phải đi cùng kiểm tra POM và dependency tree**.

### 4.2. Ví dụ POM với dependency thực sự

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

**Chú ý:** dependency `slf4j-api` trong ví dụ chỉ để minh họa Maven metadata, không khẳng định có dependency này trong một sản phẩm `payment-client` thực tế. Với release thật, thông tin phải lấy từ chính source/POM đã kiểm thử.

### 4.3. Đặc biệt với Maven SNAPSHOT

Phiên bản `2.5.0-SNAPSHOT` có thể được Maven ánh xạ sang các asset timestamped và thông tin snapshot metadata. Publisher phải dùng repository với version policy phù hợp; consumer phải có Maven repository snapshot được bật. Một POM/JAR tồn tại trong hosted chưa bảo đảm Maven client sẽ tải được nếu cấu hình client chỉ cho phép release.

**Không thay thế release ổn định bằng SNAPSHOT khi đang triển khai production.** Với rollback, dùng một phiên bản/digest được ghi nhận, giữ byte và POM tương ứng theo chính sách.

## 5. Maven: publish JAR/POM từ project CI

### 5.1. Khai báo nơi deploy

Trong Maven project, cấu hình `distributionManagement` (đoạn thuộc `<project>`):

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Version release được deploy vào release hosted, version SNAPSHOT vào snapshot hosted theo Maven. Maven sẽ publish các artifact được gắn với project/lifecycle; **không suy diễn rằng mọi file nằm trong `target/` đều được đính kèm và upload tự động**. Nếu yêu cầu sources/javadocs hoặc artifacts phụ, phải cấu hình plugin tương ứng để attach đúng vào quá trình build/deploy.

### 5.2. Maven credentials

Mục `<server>` trong settings phải có ID khớp chính xác với `distributionManagement.repository.id`, không phải chỉ khớp hostname:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-releases</id>
      <username>CI_INJECTS_USER_HERE</username>
      <password>CI_INJECTS_TOKEN_HERE</password>
    </server>
    <server>
      <id>nexus-maven-snapshots</id>
      <username>CI_INJECTS_SNAPSHOT_USER_HERE</username>
      <password>CI_INJECTS_SNAPSHOT_TOKEN_HERE</password>
    </server>
  </servers>
</settings>
~~~

Các chữ `CI_INJECTS_...` là **chỗ giữ chỗ**, không phải giá trị thực và không phải cú pháp nội suy biến Maven. Khi chạy thật, CI phải nạp secret an toàn bằng cơ chế được kiểm tra trên phiên bản Maven và runner đang dùng. Không commit file settings có credential và không in nội dung secret ra log.

### 5.3. Lệnh phát hành

Từ source Maven đã được kiểm thử và phê duyệt:

~~~bash
mvn --batch-mode --settings ./ci-publish-settings.xml clean verify
mvn --batch-mode --settings ./ci-publish-settings.xml deploy
~~~

Hai lệnh minh họa các giai đoạn. Theo cấu hình lifecycle Maven, `deploy` cũng có thể thực hiện các phase trước đó; thực tế nên xây pipeline tránh build trùng không cần thiết và **bảo đảm byte được kiểm thử chính là byte được publish**. Có thể sử dụng một workflow build-once/promote đã được thiết kế và hỗ trợ thay vì build lại từ source ở phase phát hành nếu yêu cầu tính bất biến cao.

Không dùng `-DskipTests` vô điều kiện để “đẩy nhanh release” mà không có bằng chứng test độc lập trên cùng artifact. Nếu có công cụ khác package artifact, phải ghi lại byte sau từng giai đoạn.

### 5.4. Trường hợp publish file JAR không xuất phát từ project

Nếu nhà cung cấp chỉ gửi JAR/POM đã xác minh, có thể dùng `deploy-file`:

~~~bash
mvn --batch-mode --settings ./ci-publish-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-sdk-1.2.0.jar \
  -DpomFile=./incoming/vendor-sdk-1.2.0.pom \
  -DrepositoryId=nexus-maven-releases \
  -Durl=https://nexus.example.internal/repository/maven-releases/
~~~

Phải đọc POM gốc xem GAV, dependency, BOM/parent và điều kiện giấy phép có đúng không. **Không tự tạo generated POM nếu JAR yêu cầu dependencies bắc cầu**; nếu không có POM, chỉ tạo POM tối thiểu khi đã xác minh thật sự phù hợp. Version Maven Deploy Plugin ở đây là ví dụ cần kiểm tra tương thích Maven/JDK và policy thực tế.

## 6. Maven: kiểm tra từ một consumer mới

Sau publish, dùng một Maven settings **chỉ đọc** trỏ đến group có hosted release và proxy phù hợp.

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Nếu group cần authentication, nạp credential đọc vào settings với ID `nexus-maven-public`. Không dùng credential publisher làm mặc định cho mọi consumer.

Ví dụ thử tải dependency và transitive dependencies:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-release-smoke \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=vn.example.platform:payment-client:2.4.0 \
  -Dtransitive=true
~~~

Kết quả cần kiểm tra:

1. Maven lấy được **POM và JAR** đúng GAV qua group.
2. Parent/BOM và transitive dependencies được resolve từ các nguồn được phép.
3. Checksum JAR tải lại khớp artifact được CI publish.
4. Consumer project compile/test, không chỉ lệnh `dependency:get`.
5. Runner sử dụng local repository sạch; tránh trường hợp cache `.m2` cũ khiến build thành công giả.

Không suy diễn `mvn dependency:tree` chạy trên publisher là đủ; nó có thể sử dụng local artifact chưa được Nexus phục vụ.

## 7. npm: tarball và metadata package phải nhất quán

Với npm, package phát hành thường bao gồm **tarball chứa nội dung package** và **metadata registry** về tên, version, dependencies, thông tin phân phối và dist-tag. Công cụ npm publish quản lý giao thức phù hợp để hosted registry phục vụ các yêu cầu này.

Một `package.json` tối giản:

~~~json
{
  "name": "@example/ui-kit",
  "version": "1.8.0",
  "description": "Thư viện giao diện nội bộ",
  "main": "./dist/index.js",
  "files": ["dist", "README.md"],
  "dependencies": {
    "lodash": "^4.17.21"
  },
  "peerDependencies": {
    "react": "^18.0.0"
  }
}
~~~

**Đây là dữ liệu minh họa.** Không khẳng định các package/version trên là bắt buộc cho sản phẩm thật. Đối với release thực tế, dependency metadata, entry points, module type và các điều kiện khác cần khớp với source code đã kiểm thử.

### 7.1. Những loại dependency metadata quan trọng

| Trường npm | Ý nghĩa | Điều cần kiểm chứng |
| --- | --- | --- |
| `dependencies` | Package cần thiết trong môi trường chạy thông thường | Version range, khả năng cài từ registry được phép |
| `peerDependencies` | Khả năng tương thích với package do ứng dụng tích hợp sử dụng | Version range, hành vi npm client, test integration |
| `optionalDependencies` | Package có thể được bỏ qua khi cài trong điều kiện nhất định | Tính năng nào hoạt động khi dependency không có |
| `devDependencies` | Dependency phục vụ build/test package | Không giả định tất cả được cài như dependency runtime của consumer |
| `bundledDependencies` | Dependency có thể được đóng gói trong tarball | Nội dung tarball/giấy phép và kích thước |
| `exports`, `main`, `types` | Xác định entry points và kiểu type definitions | Consumer import/require/typecheck được |
| `files`, `.npmignore` | Kiểm soát file được đưa vào tarball | Không thiếu `dist/`; không để lộ secret/source nhạy cảm |
| `engines` | Tương thích runtime dự kiến | Node/npm versions mà tổ chức hỗ trợ |

Một `package-lock.json` của **ứng dụng tiêu thụ** giúp cố định dependency tree trong điều kiện phù hợp. Không nhầm lockfile với metadata cần thiết trong tarball của thư viện; với thư viện, khai báo package version và dependency range trong `package.json` vẫn rất quan trọng.

### 7.2. Kiểm tra gói trước khi publish

Từ thư mục npm package:

~~~bash
npm run build
npm test
npm pack --dry-run
~~~

Các script `build`/`test` là ví dụ, chỉ chạy khi dự án đã khai báo và được thiết kế tương ứng. `npm pack --dry-run` cho thấy file dự kiến nằm trong package; hãy kiểm tra đầu ra và đảm bảo có `dist/`, entrypoint và loại trừ secret/file không nên phân phối.

Có thể tạo tarball thử bằng `npm pack` để kiểm tra nội dung, nhưng **không tự upload file tarball bằng cách chép file bất kỳ vào blob store**. Hãy publish qua npm CLI/registry protocol được Nexus hỗ trợ.

### 7.3. Publish vào npm hosted

Ví dụ hosted endpoint:

~~~text
https://nexus.example.internal/repository/npm-hosted/
~~~

CI publisher dùng cấu hình registry và token được cung cấp tại runtime. Ví dụ lệnh:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Nếu package có scope và chính sách truy cập phù hợp, kiểm tra `publishConfig.registry` trong `package.json` khi cần để tránh publish sang nhầm public registry. **Không dùng token thực trong lệnh hoặc file được commit**. Cấu hình authentication npm (token/path scope/realm) phải được kiểm tra trên phiên bản npm/Nexus đang dùng.

**Vấn đề version:** khác với tạo một tag Git mới, `npm publish` thường phát hành một package-version cụ thể. Nếu cùng name/version đã tồn tại, registry có thể cấm publish lại; không bypass chính sách phát hành bất biến để sửa byte âm thầm. Tạo version mới theo chính sách semver/phát hành.

### 7.4. Npm dist-tag là metadata động

`latest` không phải tên một bản binary cố định. Dist-tag có thể chuyển tham chiếu giữa các version đã phát hành, tùy chính sách registry:

~~~text
@example/ui-kit@1.8.0  -> một phiên bản tarball đã publish
@example/ui-kit@1.9.0  -> phiên bản tarball khác
dist-tag latest         -> có thể trỏ đến 1.9.0
~~~

Vì vậy, triển khai bằng `npm install @example/ui-kit@latest` có thể nhận version khác ở thời điểm sau. Với build cần tái lập, nên có lockfile được kiểm soát và dùng `npm ci` trong ứng dụng tiêu thụ khi phù hợp, kết hợp policy kiểm soát registry.

### 7.5. Kiểm tra npm từ một client sạch

Client đọc qua group npm chứa hosted và proxy được phép:

~~~bash
npm view @example/ui-kit@1.8.0 --json \
  --registry=https://nexus.example.internal/repository/npm-read/

npm pack @example/ui-kit@1.8.0 \
  --registry=https://nexus.example.internal/repository/npm-read/
~~~

Lệnh `npm pack` qua registry có thể lấy tarball để kiểm tra package thực. Với smoke test đầy đủ, tạo dự án consumer riêng rồi chạy `npm ci` (nếu đã có lockfile phù hợp) và kiểm tra import/typecheck/runtime. Kiểm tra `dist.tarball`, `dist.integrity` theo metadata registry và hash/content thực khi có quy trình xác minh.

Một package xuất hiện trong `npm view` nhưng thiếu tarball hoặc thiếu `dist/index.js` vẫn chưa đáp ứng hợp đồng phát hành.

## 8. Docker/OCI: manifest phải tham chiếu tới blob sẵn sàng tải

Docker image khác Maven/npm: client làm việc với **Registry HTTP API**. Một image thường gồm:

- **Tag**: tên dễ đọc như `team/payment-api:2.4.0`.
- **Manifest**: tài liệu mô tả config và layers theo digest; chính manifest cũng có digest.
- **Config**: JSON mô tả cấu hình image, thông tin layer và các thuộc tính khác.
- **Layers**: các blob chứa nội dung filesystem thay đổi theo các layer.
- **Image index/manifest list**: có thể tham chiếu nhiều manifest theo nền tảng khi phát hành multi-platform image.

~~~mermaid
flowchart TD
    TAG["Tag: payment-api:2.4.0"]
    INDEX["OCI index / manifest list (nếu đa nền tảng)"]
    AMD["Manifest linux/amd64"]
    ARM["Manifest linux/arm64"]
    CONF["Config digest"]
    L1["Layer digest A"]
    L2["Layer digest B"]

    TAG --> INDEX
    INDEX --> AMD
    INDEX --> ARM
    AMD --> CONF
    AMD --> L1
    AMD --> L2
~~~

*Các manifest theo platform thường tham chiếu tập config/layer riêng; sơ đồ chỉ giản lược một nhánh để minh họa. Một image đơn nền tảng có thể không cần image index.*

**Không upload riêng một file `.tar` lên Maven/npm hosted rồi gọi đó là Docker registry image.** Docker client cần metadata và blobs có quan hệ đúng theo giao thức registry. Dùng `docker push` hoặc công cụ OCI được hỗ trợ.

### 8.1. Build, gắn tag và push vào Docker hosted

Ví dụ registry endpoint đã được cấu hình HTTPS, DNS, quyền và Docker connector/reverse proxy phù hợp:

~~~bash
docker build -t registry-push.example.internal/team/payment-api:2.4.0 .
docker login registry-push.example.internal
docker push registry-push.example.internal/team/payment-api:2.4.0
~~~

Tài khoản login cần quyền push đúng Docker hosted. Trên CI nên dùng phương thức cung cấp credential không lộ mật khẩu trong command history/log; `docker login --password-stdin` là một cách khi phù hợp với secret manager. Không để lộ Docker credential trong Dockerfile hay image layers.

Docker client/registry thực hiện việc truyền manifest và các blob cần thiết theo protocol; **không phải thao tác chép file thủ công vào blob store**.

### 8.2. Kiểm tra digest chứ không chỉ tag

Sau push, dùng công cụ client phù hợp để truy vấn manifest tại registry:

~~~bash
docker buildx imagetools inspect registry-push.example.internal/team/payment-api:2.4.0
~~~

Lệnh này yêu cầu Docker Buildx có tính năng `imagetools`; với client không hỗ trợ, dùng registry/OCI client được tổ chức phê duyệt. Lưu **digest của manifest hoặc image index phù hợp** vào hồ sơ phát hành. Sau đó test pull từ **endpoint đọc thực** và so digest:

~~~bash
docker pull registry-read.example.internal/team/payment-api:2.4.0
docker image inspect registry-read.example.internal/team/payment-api:2.4.0
~~~

`docker image inspect` giúp xem thông tin image local; để so chính xác manifest/index digest từ registry, cần công cụ/nguồn thông tin tương ứng. Không tự giả định Image ID, config digest và manifest digest là một giá trị duy nhất.

### 8.3. Tag là tham chiếu có thể thay đổi

~~~text
Ngày 1: payment-api:stable -> manifest digest A
Ngày 5: payment-api:stable -> manifest digest B
~~~

Nếu deploy chỉ định `:stable`, một node mới pull vào ngày 5 có thể nhận nội dung B, trong khi node cũ vẫn chạy A. Với release cần chính xác byte đã kiểm thử, giữ tham chiếu dạng:

~~~text
registry-read.example.internal/team/payment-api@sha256:<manifest-or-index-digest>
~~~

Đây chỉ là mẫu cú pháp, không phải digest thực. Cần bảo đảm digest đó vẫn được registry phục vụ và không bị cleanup trước thời gian rollback.

### 8.4. Multi-platform image

Nếu ứng dụng chạy cả `linux/amd64` và `linux/arm64`, một tag có thể trỏ đến image index chứa các manifest cho từng nền tảng. Buildx có thể dùng trong pipeline để build/push đa nền tảng, khi builder/registry hỗ trợ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry-push.example.internal/team/payment-api:2.4.0 \
  --push .
~~~

Khi kiểm thử, cần pull/run trên các nền tảng mục tiêu hoặc môi trường tương ứng; không kết luận image đa nền tảng đầy đủ vì một máy amd64 pull thành công. Ghi nhận **digest của index** và/hoặc manifest theo nền tảng đúng yêu cầu triển khai.

## 9. Binary và metadata phải phù hợp, không chỉ cùng version

Một trong những lỗi nguy hiểm là **metadata nói một đằng, byte làm một nẻo**:

| Định dạng | Ví dụ sai lệch | Tác động |
| --- | --- | --- |
| Maven | POM version `2.4.0`, JAR từ build `2.3.9` | Consumer nhận code khác kỳ vọng, khó rollback |
| Maven | POM thiếu transitive dependency | Build hoặc runtime thiếu class |
| Maven | Parent/BOM không thể resolve qua group | Maven lỗi khi xây dựng dependency graph |
| npm | `package.json` trỏ `main=dist/index.js` nhưng tarball thiếu `dist/` | `import` hoặc `require` lỗi |
| npm | Metadata registry nói có version, tarball không tải được | `npm install` thất bại |
| npm | `peerDependencies` sai phạm vi tương thích | Conflict hoặc lỗi lúc tích hợp |
| Docker | Manifest tham chiếu đến layer/config không đọc được | Docker pull hoặc chạy container thất bại |
| Docker | Tag được đổi đích sau khi kiểm thử | Production nhận image chưa được phê duyệt |
| Chung | Chỉ có checksum của tên file, không so nội dung thực | Không xác minh được bản đã tải có đúng byte |

**Quy tắc nghiệm thu:** kiểm tra byte đã publish **từ chính endpoint client sẽ dùng**, không dựa duy nhất vào file local của publisher hay trạng thái UI.

## 10. Chống lỗi upload dở dang và retry nguy hiểm

Một lần publish có thể bị ngắt giữa chừng vì timeout, mất mạng, backend lưu trữ đầy, token hết hạn hoặc upstream/build tool lỗi. Khi CI nhìn thấy một request thất bại, chưa chắc toàn bộ quá trình là “chưa ghi gì”.

Ví dụ:

1. Maven đã upload JAR nhưng upload POM hoặc metadata không hoàn thành.
2. npm publish bị lỗi ở thời điểm client chờ phản hồi, trong khi registry đã nhận một phần hoặc toàn bộ request.
3. Docker đã push layers nhưng chưa publish manifest/tag hoàn chỉnh; một số blobs có thể tồn tại mà tag chưa phân giải được.

Các giao thức và phiên bản có các cơ chế transaction/retry riêng; **không mặc định blob store và metadata/datastore có một transaction ACID chung cho mọi loại artifact**.

### 10.1. Hành vi an toàn khi pipeline timeout

- Kiểm tra trạng thái package/version trên hosted bằng API/client được hỗ trợ.
- Tải lại nội dung và POM/tarball/manifest từ endpoint đọc, kiểm tra checksum/digest.
- Nếu toàn bộ phiên bản đã đúng, ghi nhận trạng thái thành công sau xác minh; tránh publish lại chỉ vì mất phản hồi.
- Nếu thiếu asset hoặc nội dung sai, xác định nguyên nhân và dùng quy trình sửa/khôi phục được Nexus và format hỗ trợ.
- Nếu release policy cấm redeploy, không tắt bất biến để ép retry trùng tọa độ.
- Ghi log sự cố và những package/consumer có thể bị ảnh hưởng.

**Không sửa trực tiếp blob store hoặc database Nexus** để tạo asset, sửa checksum hoặc xóa một file khi thấy upload lỗi. Các thao tác này có thể phá vỡ quan hệ metadata–binary.

### 10.2. Publish idempotent là mục tiêu thiết kế

Một workflow nhập hay phát hành nên xử lý được tình huống “pipeline chạy lại”:

~~~text
Đọc trạng thái target version/tag
        |
        +-- Chưa có --> publish theo giao thức được hỗ trợ
        |
        +-- Đã có, byte + metadata khớp --> verify rồi kết thúc phù hợp
        |
        +-- Đã có, byte/metadata khác --> dừng, yêu cầu điều tra
        |
        +-- Không rõ / backend lỗi --> không ghi đè; giữ bằng chứng và khôi phục
~~~

Với npm, Maven và Docker, cách định danh version/tag khác nhau; cần viết bước kiểm tra tương ứng. Docker tag có thể cập nhật nhưng digest không nên bị thay cùng nội dung; quy định khi nào được di chuyển tag và khi nào phải chặn là một phần của release policy.

## 11. Gắn artifact với commit, test và provenance

Nexus Repository cung cấp nơi lưu/phân phối package; nó không tự đảm bảo tất cả các chứng cứ về quá trình build đã được tạo, ký và phê duyệt.

Một release cần hồ sơ:

| Thuộc tính | Nội dung |
| --- | --- |
| Source | Commit, tag Git, repository nguồn |
| Build | CI run, pipeline, toolchain Maven/npm/Node/Docker/JDK |
| Tests | Đơn vị, tích hợp, security scan, smoke test liên quan |
| Artifact identity | GAV, npm name/version, Docker repository + digest |
| Byte integrity | SHA-256/registry digest, cách và nơi xác minh |
| Dependencies | POM/dependency tree, npm lockfile/package metadata, base image digest |
| Approval | Người/luồng phê duyệt và phạm vi môi trường |
| Operational | Retention, rollback window, backup/restore test |

### 11.1. SBOM, chữ ký và attestation

Khi tổ chức yêu cầu, có thể tạo SBOM, provenance hoặc chữ ký để chứng minh thông tin nguồn gốc và thành phần package. Tuy nhiên:

- SBOM không thay thế byte artifact hoặc POM/package metadata.
- Chữ ký/digest không tự chứng minh một dependency không có lỗ hổng.
- Một checksum trùng chỉ chứng minh tính giống byte so với giá trị tham chiếu; muốn xác định nhà xuất bản cần kênh tin cậy/chữ ký/chính sách.
- Cách lưu chữ ký/SBOM/attestations cho Maven, npm hoặc OCI phụ thuộc công cụ và khả năng hỗ trợ định dạng của Nexus/registry hiện tại.

Không tự cho rằng mọi edition Nexus Repository đã tích hợp sẵn đầy đủ SCA, chính sách cấp phép, ký image và provenance. Những chức năng đó có thể cần sản phẩm/công cụ và quy trình riêng.

### 11.2. Không nhầm metadata provenance với metadata dependency

`pom.xml` hoặc `package.json` giúp client phân giải dependency. CI run/commit/chữ ký giúp kiểm toán **quy trình tạo và phê duyệt**. Cả hai cần được liên kết khi phát hành quan trọng, nhưng không phải cùng một kiểu dữ liệu hay có thể thay thế cho nhau.

## 12. Phân quyền và bảo vệ phiên bản

### 12.1. Tách vai trò đọc và publish

| Chủ thể | Nơi truy cập | Quyền tối thiểu cần kiểm tra |
| --- | --- | --- |
| Maven publisher | Maven hosted release/snapshot phù hợp | Deploy đúng repository, không admin |
| npm publisher | npm hosted | Publish version theo chính sách, không sửa role |
| Docker publisher | Docker hosted registry | Push image đã duyệt, không xóa toàn hệ thống |
| CI consumer | Group/endpoint đọc | Chỉ tải và xem metadata được phép |
| Deployment agent | Registry/repository release | Pull bản đã phê duyệt theo version/digest |
| Nexus admin | Cấu hình hệ thống | Quyền quản trị theo quy trình thay đổi được kiểm soát |

Kiểm thử **quyền âm tính**: tài khoản đọc phải bị từ chối khi publish, account publisher không được thay đổi role/repository. Không dùng secret admin làm “giải pháp nhanh” khi job bị `401` hoặc `403`.

### 12.2. Các policy cốt lõi

- Release Maven cần chính sách hạn chế ghi đè, SNAPSHOT có lifecycle khác.
- npm package/version đã công bố không được thay byte tùy tiện; dist-tag có thể cập nhật theo quy trình.
- Docker nên giữ tham chiếu theo digest cho bản triển khai cần tái lập, phân biệt các tag động như `stable`, `latest`.
- Retention phải giữ đủ thời gian cho production rollback, kiểm toán và build lại.
- Cleanup cần xét các manifest/layer đang tham chiếu, các package cũ vẫn đang deploy; không dùng lệnh xóa blob trực tiếp.

## 13. Kiểm thử sau publish: ba mức chứng cứ

### Mức 1 — Publish được công cụ báo thành công

Kiểm tra exit code, HTTP status và log CI. Đây là điều kiện cần nhưng chưa đủ.

### Mức 2 — Đọc lại được từ Nexus

Thử bằng **tài khoản chỉ đọc**, **runner khác** và **local cache trống**. Ví dụ:

| Định dạng | Kiểm tra |
| --- | --- |
| Maven | Download POM/JAR qua group, checksum đúng |
| npm | `npm view`, `npm pack`/install qua group, đúng version và tarball |
| Docker | Pull qua registry endpoint thực tế, manifest/layer đầy đủ, digest khớp |

### Mức 3 — Dùng được trong ứng dụng

- Maven: project tiêu thụ chạy `dependency:tree`, compile, test và tình huống runtime chính.
- npm: project consumer install từ registry, import/typecheck/build và chạy chức năng sử dụng package.
- Docker: chạy image/pod trên platform mục tiêu, kiểm entrypoint, health và dependency runtime.

Sơ đồ nghiệm thu:

~~~mermaid
flowchart LR
    A["Publish OK"] --> B["GET/PULL từ client mới"]
    B --> C["Integrity + dependency metadata OK"]
    C --> D["Consumer compile / install / run OK"]
    D --> E["Ghi release evidence + cho phép promote"]
~~~

Đối với phát hành quan trọng, chỉ sau mức 3 mới nên đánh dấu bản package **đủ điều kiện triển khai**.

## 14. Chuẩn hóa workflow trong CI/CD

Một luồng pipeline thực tiễn:

~~~text
1. Source commit + build environment cố định
2. Restore/resolve dependencies từ nguồn được phê duyệt
3. Build, unit/integration/security tests
4. Package binary và metadata theo định dạng
5. Xác minh version, POM/package.json/manifest, hash, license
6. Phê duyệt release và bảo vệ secret publish
7. Publish vào hosted phù hợp
8. Client độc lập tải lại từ endpoint đọc
9. So hash/digest và chạy consumer smoke test
10. Lưu hồ sơ provenance + retention/rollback
11. Promote/triển khai đúng artifact đã xác minh
~~~

### 14.1. Điểm kiểm soát theo định dạng

| Gate | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Trước build | GAV, dependency/plugin versions | package version, lockfile, Node/npm | Dockerfile, base image digest, platform |
| Sau build | JAR/POM, classifiers, tests | `npm pack --dry-run`, dependency metadata, tests | Manifest/layer/image config, smoke test |
| Publish | `mvn deploy` tới hosted | `npm publish` tới hosted | `docker push` tới hosted registry |
| Verify | Maven group + transitive deps | npm read/group + tarball/integrity | Pull endpoint + manifest/index digest |
| Bất biến | Không redeploy release cùng GAV | Không thay byte cùng name/version | Digest cố định, tag policy rõ ràng |
| Rollback | GAV đã giữ | Version + lockfile | Image digest đã kiểm thử |

### 14.2. Cẩn thận với build lại ở giai đoạn publish

Ví dụ, pipeline A build và test JAR, pipeline B build lại JAR để deploy. Hai byte có thể khác nhau do timestamp, toolchain, dependencies hoặc config. Nếu quy trình yêu cầu **“test artifact nào, release artifact đó”**, cần đảm bảo reuse đúng gói đã test hoặc có biện pháp reproducible build và xác minh hash tương ứng.

Tương tự, Docker image build lại ở từng môi trường có thể thay base image hoặc dependency, làm khác digest. Nên ghi lại digest đã kiểm thử và triển khai theo digest thay vì build lại không kiểm soát.

## 15. Retention, cleanup, backup và khả năng rollback

Một release hoàn chỉnh chưa đủ nếu hệ thống xóa mất asset cần thiết vài ngày sau.

### 15.1. Tính toàn vẹn sau cleanup

- Maven release giữ POM/JAR và các module/classifier cần thiết trong cửa sổ rollback.
- npm package/version còn tarball và metadata registry phù hợp để consumer tải lại.
- Docker manifest/index và các config/layer tham chiếu phải vẫn tải được; tag không phải bằng chứng tồn tại của blob.
- Proxy cache có thể không chứa đầy đủ nội dung upstream; khi upstream mất, dependency chưa cache có thể không tải được.

Khi cleanup xóa một component hoặc tag, không được tính dung lượng thu hồi theo cách cộng kích thước danh nghĩa mà bỏ qua layer dùng chung, xóa trễ hoặc backend versioning. Dùng chính sách/tác vụ Nexus hỗ trợ, không thao tác trực tiếp blob store.

### 15.2. Backup phải bảo vệ cả blob lẫn metadata

Nexus có thể cần nhiều thành phần để phục hồi: **blob, metadata/datastore, cấu hình repository và credential/secret theo cơ chế bảo vệ riêng**. Sao lưu chỉ một bên có thể tạo tham chiếu không tìm được byte hoặc byte không được ánh xạ tới package.

Một cuộc diễn tập restore nên:

1. Chọn bản Maven release, npm package và Docker image đã lưu tọa độ/version/digest.
2. Backup theo quy trình được hỗ trợ, đảm bảo trạng thái metadata và blob nhất quán.
3. Restore trên môi trường cách ly, với phiên bản/backend tương thích.
4. Kiểm tra repository, role và endpoint.
5. Tải lại ba artifact bằng client thật, đối chiếu hash/digest, chạy consumer smoke test.
6. Đo RPO/RTO và cập nhật runbook.

Một object storage bucket có replication/versioning **không tự thay thế** kế hoạch backup nhất quán của Nexus.

## 16. Xử lý sự cố: byte có nhưng client vẫn không dùng được

| Triệu chứng | Nhóm nguyên nhân | Hướng chẩn đoán |
| --- | --- | --- |
| Maven tải JAR nhưng thiếu class | POM không khai báo dependency, scope sai hoặc runtime prereq thiếu | Kiểm POM, `dependency:tree`, consumer runtime |
| Maven báo thiếu parent POM | Parent/BOM chưa có qua group/proxy | Kiểm `parent`, `dependencyManagement`, repository sources |
| Maven SNAPSHOT không tìm thấy | Group không có snapshot member hoặc Maven client chưa bật snapshot | Kiểm version policy, profile repositories, metadata |
| npm publish thành công nhưng import package lỗi | Tarball thiếu `dist/`, sai `main`/`exports`, metadata dependency | `npm pack --dry-run`, `npm view`, smoke test |
| npm lấy version khác mong đợi | `latest`/dist-tag, version range, lockfile, metadata cache | Kiểm `npm view`, package-lock và registry scope |
| Docker pull `manifest unknown` | Tag/manifest chưa publish được, sai endpoint/repository | So push log, registry tag và client request |
| Docker pull thiếu layer | Layer/blob không đọc được, backend lỗi hoặc nội dung chưa đủ | Kiểm logs Nexus, manifest, digest và storage |
| Docker amd64 chạy được, arm64 lỗi | Thiếu platform manifest hoặc build/test sai kiến trúc | Kiểm image index, manifests từng platform |
| Upload `401/403` | Token sai/hết hạn, role hoặc endpoint không đúng | Kiểm identity, secret scope, repository privilege |
| Upload `400/409` | Sai format/policy, version đã tồn tại, redeploy bị cấm | Kiểm báo lỗi chi tiết, GAV/name/version và policy |
| UI có package nhưng download lỗi | Asset/metadata trỏ blob lỗi, index không phản ánh đọc, quyền | Test GET/PULL thực, logs, backend, backup |
| Publish xong nhưng staging lấy byte khác | Tag/version thay đổi, group member xung đột, cache | So digest/hash, nguồn, khóa release |
| Một lần retry bị báo “already exists” | Publish trước đã hoàn tất hoặc một phần, immutable policy | Xác minh asset/hash, không ghi đè tùy tiện |

### 16.1. Runbook điều tra

1. Thu thập **định danh chính xác**: GAV/packaging/classifier, npm name/version hoặc Docker image tag/digest.
2. Xem publisher đã dùng đúng hosted URL/registry và credential chưa.
3. Kiểm tra metadata đúng định dạng: POM, npm registry metadata hoặc Docker manifest/index.
4. Kiểm tra các byte được tham chiếu có tải được bằng client chỉ đọc không.
5. So SHA-256/manifest digest với hồ sơ build đã phê duyệt.
6. Chạy một consumer mới với cache sạch để loại trừ artifact local che giấu lỗi.
7. Phân biệt lỗi của Nexus backend, reverse proxy/TLS, quyền, repository member hoặc nguồn upstream.
8. Nếu nghi mất/hỏng blob, bảo vệ log/bằng chứng và dùng phương án restore/repair được **phiên bản Nexus hỗ trợ**, không sửa DB/blob trực tiếp.

## 17. Bài tập tình huống

### Bài tập 1 — Maven JAR đã có, POM thiếu dependency

CI publish `payment-client:2.4.0.jar` và POM không có `<dependencies>`. Máy developer build được, nhưng runner mới báo `NoClassDefFoundError`.

**Câu hỏi:** có thể kết luận release hoàn chỉnh chưa? Nên kiểm gì?

**Gợi ý đáp án:** Chưa. Kiểm POM được tải từ hosted/group, transitive dependencies, parent/BOM, scope và runtime use case. Build với local Maven repo sạch, đối chiếu POM với source đã kiểm thử. Nếu phiên bản đã phát hành sai, dùng revision mới/quy trình sửa có kiểm soát thay vì ghi đè release.

### Bài tập 2 — npm tarball thiếu file build

Một package `@example/ui-kit@1.8.0` publish thành công, nhưng khi cài trong consumer thì báo không có `dist/index.js`.

**Câu hỏi:** sai ở đâu trong workflow?

**Gợi ý đáp án:** Bước đóng gói/kiểm tra tarball và consumer smoke test bị thiếu. Kiểm `files`/`.npmignore`, `main`/`exports`, script build và `npm pack --dry-run`. Không sửa cùng version đã phát hành âm thầm; tạo version mới sau kiểm thử.

### Bài tập 3 — Docker tag thay đổi sau khi staging pass

Staging đã test `payment-api:stable` với digest A. Hôm sau tag `stable` trỏ sang digest B và production dùng lại tag đó.

**Câu hỏi:** có đảm bảo production chạy image đã test không?

**Gợi ý đáp án:** Không. Tag có thể thay đích. Lưu digest A của manifest/index đã được kiểm thử, triển khai theo `image@sha256:...`, đảm bảo registry giữ nội dung và ghi provenance/approval.

### Bài tập 4 — Upload timeout

CI gọi `mvn deploy`, kết nối ngắt khi gần xong. Chạy lại thì Nexus trả lỗi do release đã tồn tại.

**Câu hỏi:** có nên tắt Disable redeploy không?

**Gợi ý đáp án:** Không. Xác minh JAR, POM, checksum và khả năng tải qua group trước. Nếu đã đầy đủ, ghi nhận kết quả thích hợp; nếu chưa, dùng quy trình khôi phục/sửa được hỗ trợ và giữ nguyên tắc immutable release.

### Bài tập 5 — Phân biệt dependency metadata với SBOM

Nhóm có SBOM của bản phát hành Maven nhưng POM thiếu khai báo một dependency. Họ cho rằng SBOM đã liệt kê package nên Maven sẽ kéo được.

**Câu hỏi:** nhận định này sai ở đâu?

**Gợi ý đáp án:** SBOM giúp mô tả thành phần/provenance, không tự thay POM để Maven dependency resolution. Phải sửa metadata theo định dạng Maven và kiểm thử client; SBOM là chứng cứ bổ sung.

### Bài tập 6 — Backup chỉ còn blob

Nhóm backup toàn bộ blob store nhưng không có metadata/datastore. Sau sự cố, UI Nexus cài mới chạy được nhưng Maven/npm/Docker client không tìm được các bản release.

**Câu hỏi:** có thể coi backup hoàn chỉnh không?

**Gợi ý đáp án:** Không. Cần backup nhất quán các thành phần hỗ trợ ánh xạ package/version đến byte, cấu hình và phục hồi. Diễn tập restore rồi GET/PULL đúng version/digest từ client sạch.

## 18. Checklist nghiệm thu release

| Hạng mục | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Định danh | GAV, packaging, classifier | Package name/version/scope | Repository/tag và digest |
| Binary | JAR/WAR và các asset cần | Tarball chứa file đã build | Manifest, config, layers |
| Metadata | POM, parent/BOM, dependencies | package.json, registry metadata, dist-tags | Manifest/index và descriptors |
| Integrity | SHA-256 của file được tải | Tarball hash/`dist.integrity` | Manifest/index/layer digests |
| Quyền | Deploy hosted; read group | Publish hosted; install read group | Push hosted; pull read endpoint |
| Kiểm thử | Consumer Maven từ local repo sạch | npm install/consumer từ registry | Pull/run trên platform mục tiêu |
| Bất biến | Không tự ghi đè release GAV | Không thay byte cùng name/version | Pin digest; tag policy rõ |
| Provenance | Commit, CI run, test | Commit, CI run, lock/metadata | Build metadata, base digest, CI run |
| Retention | Giữ POM/JAR cho rollback | Giữ version/tarball | Giữ manifest và blob tham chiếu |
| Phục hồi | Restore và resolve lại GAV | Restore và install package | Restore và pull theo digest |

Trước khi phê duyệt triển khai, hãy có bằng chứng cho ít nhất một chuỗi **publish → readback → integrity check → consumer smoke test** tương ứng định dạng sử dụng, cùng quy trình backup/restore và người chịu trách nhiệm release.

## 19. Tổng kết

**Xuất bản artifact hoàn chỉnh không phải thao tác “có một file trong Nexus” mà là phát hành đúng cả byte lẫn metadata phụ thuộc để client tiêu thụ được.** Maven cần JAR/POM và các dependency/parent/BOM phù hợp; npm cần tarball và metadata package có thể phân giải; Docker/OCI cần manifest, config, layers và digest nhất quán.

Trong Sonatype Nexus Repository, luồng thực hành phổ biến là **build/test → đóng gói đúng định dạng → publish vào hosted bằng quyền tối thiểu → client sạch tải lại qua endpoint đọc → kiểm checksum/digest và chạy consumer test → lưu provenance và bảo vệ retention/backup**. Thao tác kiểm thử sau publish phải xét đúng bộ asset và quan hệ phụ thuộc; chỉ kiểm HTTP 200 hay giao diện UI là chưa đủ.

Để phát hành có thể rollback và kiểm toán, hãy giữ version release bất biến, ghi lại chính xác byte đã kiểm thử, chống retry ghi đè nguy hiểm và diễn tập khôi phục cả metadata lẫn blob theo quy trình được hỗ trợ.
