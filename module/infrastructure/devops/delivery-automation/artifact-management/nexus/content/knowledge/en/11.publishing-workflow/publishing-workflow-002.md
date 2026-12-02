# Đặt phiên bản phát hành và phiên bản phát triển nhất quán

> **Chương:** Quy trình xuất bản  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành, bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, chính sách lưu giữ, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản phát triển**, **ứng viên phát hành** và **bản phát hành ổn định**; xác định mục đích và điều kiện xuất bản từng loại.
2. Đặt version theo quy tắc thống nhất cho **Maven**, **npm** và **Docker**, tôn trọng sự khác nhau giữa SNAPSHOT, prerelease, registry tag và digest.
3. Liên kết version với **Git commit**, pipeline build, artifact checksum/image digest và hồ sơ phát hành để truy vết hoặc rollback.
4. Thiết kế đích publish trong **Nexus hosted**, đường đọc qua **group/proxy**, cùng version policy, quyền truy cập và chính sách không ghi đè release.
5. Tự động kiểm tra Git tag, version trong POM/package.json và artifact được CI/CD triển khai; phát hiện lỗi đặt version trùng hoặc dùng sai kênh phát hành.

## 1. Vì sao phải thống nhất quy tắc version?

Một CI pipeline có thể tạo JAR, package npm và Docker image. Các nhóm khác sử dụng artifact ấy ở nhiều thời điểm và môi trường. Một version đáng tin cậy phải trả lời được: đây là bản nào, được build từ commit nào, đã được kiểm thử chưa, tải ở repository nào, và sau này có lấy lại **đúng nội dung đã dùng** được không?

Ví dụ, pipeline publish JAR cùng tọa độ `com.example:pricing-core:1.0.0` sau mỗi commit. Một nhóm tải sớm sẽ có bytes khác với nhóm tải muộn nếu Nexus cho ghi đè. Tương tự, Docker tag `latest` hoặc npm dist-tag `next` có thể được chuyển sang phiên bản mới bất cứ lúc nào. Nếu CD chỉ lưu tên tag, việc điều tra sự cố và rollback sẽ khó kiểm chứng.

Cần tách ba lớp nhận diện:

| Lớp | Trả lời | Ví dụ |
| --- | --- | --- |
| **Version của component** | Đây là phát hành logic nào? | `2.4.0`, `2.4.0-rc.1`, `2.4.0-SNAPSHOT` |
| **Nguồn và lần build** | Artifact đến từ mã nguồn/pipeline nào? | Git commit `abc1234`, CI run `build-4812` |
| **Định danh nội dung** | Byte thực tế nào đã được lưu/triển khai? | SHA-256 của JAR hoặc Docker `sha256` digest |

**Quy tắc chính:** Một stable release phải gắn với nội dung đã được phê duyệt và không bị thay thế âm thầm. Version giúp con người hiểu vòng đời; checksum/digest và provenance giúp máy móc xác minh chính xác artifact.

## 2. Ba trạng thái: development, prerelease và release

| Trạng thái | Mục đích | Ví dụ | Kỳ vọng vận hành |
| --- | --- | --- | --- |
| **Development / snapshot** | Tích hợp thay đổi liên tục, chạy CI, thử nghiệm nội bộ | Maven `2.4.0-SNAPSHOT`; npm `2.4.0-dev.16` | Có thể có bản mới thường xuyên, cần nhận diện lần build và cleanup |
| **Release candidate (RC)** | Đóng băng ứng viên cho kiểm thử tích hợp, QA, chấp thuận | `2.4.0-rc.1` | Giữ cố định nội dung ứng viên trong suốt quá trình đánh giá |
| **Stable release** | Phân phối cho consumer/production theo hợp đồng hỗ trợ | `2.4.0` | Không ghi đè, lưu lâu đủ để rollback và kiểm toán |

Một chu kỳ ví dụ:

~~~text
2.4.0-SNAPSHOT  ->  2.4.0-rc.1  ->  2.4.0  ->  2.4.1-SNAPSHOT
                build thử      chốt release   tiếp tục phát triển
~~~

Không mặc định rằng `-rc.1` đã là stable. Với Maven, một version không kết thúc bằng `-SNAPSHOT` thường thuộc nhóm release khi Nexus kiểm tra Maven version policy, nhưng **đạt điều kiện kỹ thuật của repository không đồng nghĩa đã được phê duyệt kinh doanh/QA**. Nếu không muốn candidate xuất hiện trong repository stable, dùng hosted riêng hoặc cơ chế staging/quy trình kiểm soát phù hợp với sản phẩm và edition.

### 2.1. Khi nào tăng MAJOR, MINOR, PATCH?

Semantic Versioning (SemVer) là quy tắc tham khảo phổ biến:

- **MAJOR** khi thay đổi API không tương thích theo hợp đồng công khai.
- **MINOR** khi bổ sung khả năng tương thích ngược.
- **PATCH** khi sửa lỗi nhưng giữ tương thích ngược.

Ví dụ `2.3.2` → `2.3.3` khi vá lỗi; `2.3.2` → `2.4.0` khi thêm API tương thích; `2.3.2` → `3.0.0` khi phá vỡ hợp đồng. Tổ chức có thể chọn chiến lược khác, miễn là ghi rõ ý nghĩa của version và sử dụng nhất quán.

**Chú ý:** npm áp dụng cấu trúc SemVer; Maven có cơ chế so sánh version và qualifier riêng, không phải bản sao hoàn toàn của thuật toán thứ tự SemVer. Docker tag còn có quy tắc ký tự và độ dài riêng. Không đưa nguyên văn mọi chuỗi SemVer vào Docker tag: ví dụ ký tự `+` trong build metadata SemVer không hợp lệ với tag Docker.

## 3. Ánh xạ version cho Maven, npm và Docker

| Mục đích | Maven | npm | Docker |
| --- | --- | --- | --- |
| Build phát triển #16 | `2.4.0-SNAPSHOT` | `2.4.0-dev.16` | `2.4.0-dev.16-gabc1234` |
| Ứng viên số 1 | `2.4.0-rc.1` | `2.4.0-rc.1` | `2.4.0-rc.1` |
| Release ổn định | `2.4.0` | `2.4.0` | `2.4.0` |
| Định danh đầy đủ | `groupId:artifactId:version` | `@scope/name@version` | `registry/team/image:tag` hoặc `@sha256:...` |
| Nguồn publish | Maven hosted | npm hosted | Docker hosted registry |
| Cần ghim nội dung | Bản release không ghi đè + checksum | Package version, integrity/lockfile | Digest từ registry |

**Maven SNAPSHOT:** Maven deploy plugin có thể tạo các file timestamped khác nhau dưới một version logic, ví dụ `2.4.0-SNAPSHOT`. Consumer dùng metadata và update policy để chọn snapshot; bản đang resolve có thể thay đổi qua thời gian. Muốn tái hiện lỗi của một CI run, cần lưu bản snapshot cụ thể, checksum, Git SHA và pipeline ID.

**npm prerelease:** `2.4.0-SNAPSHOT` về mặt cú pháp có thể là prerelease string hợp lệ, nhưng **npm không có hành vi Maven SNAPSHOT**. Nếu muốn publish sau mỗi build, đặt version mới như `2.4.0-dev.16`, `2.4.0-dev.17`. Phải bảo đảm hai job chạy song song không chọn trùng version.

**Docker tag:** Tag `2.4.0` thuận tiện để đọc nhưng có thể bị gán lại khi policy cho phép. Cần ghi digest sau khi push và dùng digest cho quá trình deploy yêu cầu nội dung bất biến. Với image đa kiến trúc, phân biệt digest manifest từng nền tảng và digest của image index/manifest list.

**Nhất quán không bắt buộc mọi component có cùng con số version.** Backend `2.4.0`, UI library `1.9.3` và worker `3.1.1` có thể phát hành chung qua một `releaseId` ghi rõ từng version/digest.

## 4. Nguồn version trong Git và metadata build

Một dự án nên có **nguồn version chuẩn** và một quy tắc tự động xác minh:

- **Maven:** version thực tế từ POM hiệu lực (`project.version`); cần xét parent và multi-module nếu có.
- **npm:** version trong `package.json` và khóa dependency tương ứng trong `package-lock.json`.
- **Docker:** image tag do CI sinh từ version của service cùng Git ref; không lấy giá trị tùy ý từ máy của người triển khai.
- **Git:** tag release bảo vệ như `v2.4.0` chỉ tới **commit đã chốt**. CI phải xác minh tag, commit checkout và POM/package version khớp nhau.

| Metadata | Lưu điều gì? | Dùng ở đâu? |
| --- | --- | --- |
| Git commit SHA | Mã nguồn chính xác được checkout | CI provenance, image OCI label, hồ sơ release |
| Git release tag | Điểm phát hành được phê duyệt | Trigger pipeline release; đối chiếu version |
| CI pipeline/job ID | Lần build và log kiểm thử | Báo cáo release, truy vết |
| Component version | GAV Maven, npm package version, image tag | Repository Nexus và consumer |
| Checksum / image digest | Nội dung artifact đã công bố | Verification, CD, rollback |
| Release manifest | Tập version/digest đã triển khai chung | Staging/production, audit |

Git tag **không tự bảo đảm** một JAR hay image được build từ đúng commit vì toolchain, dependencies và môi trường build còn ảnh hưởng. CI cần ghi nhận thông tin này và đối chiếu bytes được xuất bản.

Ví dụ một bản ghi release cấp sản phẩm (đây là mẫu hồ sơ, không phải cấu hình bắt buộc của Nexus):

~~~yaml
releaseId: platform-2026.11.30
gitRef: refs/tags/v2.4.0
commit: abc1234def5678
components:
  pricing-client:
    maven: com.example.platform:pricing-client:2.4.0
    sha256: "<checksum-JAR-tu-pipeline>"
  ui-kit:
    npm: "@example/ui-kit@1.9.3"
    integrity: "<integrity-thuc-te>"
  inventory-api:
    image: "registry.example.com/team/inventory-api@sha256:<digest-thuc-te>"
~~~

Một `releaseId` có thể chứa nhiều component version khác nhau. Khi chuyển môi trường, phải dùng lại chính manifest đã được kiểm thử/chấp thuận thay vì hỏi registry “bây giờ latest là gì”.

## 5. Cấu hình Nexus tương ứng với vòng đời phát hành

| Repository ví dụ | Format + type | Version/kênh phù hợp | Hành vi chủ đạo |
| --- | --- | --- | --- |
| `maven-snapshots` | Maven 2 + hosted | `-SNAPSHOT` | CI development publish; cleanup snapshot theo chính sách |
| `maven-releases` | Maven 2 + hosted | Không có `-SNAPSHOT` | Release pipeline publish; ngăn redeploy cùng asset |
| `maven-central-proxy` | Maven 2 + proxy | Dependency bên ngoài | Resolve/cache upstream, không nhận publish nội bộ |
| `maven-public` | Maven 2 + group | Đọc cả nội bộ và proxy | Client resolve dependency qua một endpoint |
| `npm-internal` | npm + hosted | Version prerelease và stable | CI publish package theo version và dist-tag |
| `npm-proxy` / `npm-all` | npm + proxy / group | Dependency và package nội bộ | Tải qua endpoint được cấu hình |
| `docker-internal` | Docker + hosted | Image theo CI build/tag | Push image, ghi digest |
| `docker-proxy` / `docker-all` | Docker + proxy / group | Image bên ngoài/nội bộ | Pull/cache qua endpoint Docker phù hợp |

Tên trong bảng là ví dụ, không phải cấu hình mặc định. **Publish vào hosted**, còn dependency được tải từ group hoặc proxy phù hợp. Không trộn các format Maven, npm, Docker trong cùng một group; Docker Registry API cần connector/host/port hoặc reverse proxy thích hợp.

### 5.1. Version policy khác deployment/write policy

Với Maven hosted, thường có:

- `RELEASE`: chấp nhận version không phải `-SNAPSHOT`.
- `SNAPSHOT`: chấp nhận `-SNAPSHOT`.
- `MIXED`: chấp nhận cả hai khi quy trình thực sự cần.

**Deployment/write policy** là lớp cấu hình riêng: có cho ghi đè asset đã tồn tại hay không? `RELEASE` **không tự ngăn ghi đè**. Release đáng tin cậy cần thêm policy không redeploy (ví dụ tùy chọn chỉ cho ghi một lần theo phiên bản), quyền publish hạn chế và kiểm tra trong CI.

Với candidate `2.4.0-rc.1`, cần bổ sung policy nhóm sản phẩm: dù có thể qua quy tắc version `RELEASE`, nó vẫn không được coi là stable khi chưa phê duyệt.

### 5.2. Quyền publish và retention

Tách credential **development publisher** và **release publisher**; chỉ release pipeline được kích hoạt từ Git ref bảo vệ mới có quyền ghi repository stable. Developer/CD thường chỉ cần quyền đọc. Secret nằm trong cơ chế quản lý của CI, không in ra log hay commit lên Git.

Bản phát triển/snapshot thường có retention ngắn, còn release phải giữ theo vòng đời hỗ trợ, nhu cầu rollback và quy định quản trị. Proxy cache có thể cleanup độc lập; group không phải kho chứa bản sao vật lý của mọi member. Các tác vụ xóa/compact blob và sao lưu metadata/database + blob store phải được thực hiện qua phương án Nexus hỗ trợ, tránh can thiệp trực tiếp filesystem.

## 6. Luồng từ phát triển đến production

~~~mermaid
flowchart TD
    A["Git commit phát triển"] --> B["CI test + kiểm tra quality gate"]
    B --> C["Publish bản phát triển lên hosted"]
    C --> D["Kiểm thử tích hợp"]
    D --> E["Chọn commit và version ứng viên"]
    E --> F["Release pipeline theo Git ref bảo vệ"]
    F --> G["Build/package và kiểm thử release"]
    G --> H["Publish stable vào hosted phù hợp"]
    H --> I["Lưu GAV, npm version, checksum/digest, CI ID"]
    I --> J["Deploy staging đúng artifact"]
    J --> K{"Đạt phê duyệt?"}
    K -->|Đạt| L["Deploy production cùng nội dung"]
    K -->|Không| M["Dừng, chọn ứng viên khác"]
    L --> N["Giữ release để rollback"]
~~~

**Build một lần, deploy nhiều môi trường**: Staging và production phải tiêu thụ cùng một bộ artifact đã kiểm thử. Nếu tổ chức yêu cầu phê duyệt *trước* khi đưa dữ liệu vào release hosted, có thể dùng kho staging và cơ chế promotion/copy **được edition/format hỗ trợ**, bảo toàn bytes; không mặc định mọi Nexus có chức năng promote giống nhau.

Một release pipeline cần chặn sớm các tình huống: Git tag không khớp version trong POM/package.json; release version đã tồn tại; user không có quyền; quality gate thất bại; checksum/digest sau upload không khớp bản được chấp thuận.

## 7. Ví dụ Maven: phát triển SNAPSHOT, phát hành release

Dự án Maven có `groupId=com.example.platform`, `artifactId=pricing-client`. Khi đang phát triển, `pom.xml` có `<version>2.4.0-SNAPSHOT</version>`. Đích publish cần khai báo rõ:

~~~xml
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
~~~

Khi `project.version` kết thúc `-SNAPSHOT`, Maven deploy sử dụng `snapshotRepository`; sau khi version được chốt thành `2.4.0`, nó dùng `repository`. Maven `settings.xml` ở CI cần có `<server>` với ID khớp và secret tương ứng; `mirror`/group dùng để **tải dependency**, không thay `distributionManagement`.

Ví dụ kiểm thử và publish trên CI đã có Maven settings:

~~~bash
mvn -B -s /secure/ci-settings.xml clean verify
mvn -B -s /secure/ci-settings.xml deploy
~~~

Lệnh `deploy` cũng thực thi các phase trước nó theo Maven lifecycle. Hai lệnh minh họa gate rồi publish; pipeline thật có thể cấu hình tránh build/kiểm thử hai lần nhưng vẫn giữ gate trước publish.

Khi chốt release `2.4.0`:

1. Cập nhật POM và các module phụ thuộc để effective version là `2.4.0`, kiểm thử thay đổi.
2. Commit version release, gắn tag bảo vệ `v2.4.0` vào **đúng commit** được phép phát hành.
3. CI xác nhận tag/version/commit, chạy kiểm thử và publish lên Maven release hosted chỉ một lần.
4. Lưu GAV, SHA-256 của JAR/POM cần thiết, commit và pipeline run.
5. Sau phát hành, chuyển nhánh phát triển sang `2.4.1-SNAPSHOT` hoặc `2.5.0-SNAPSHOT` theo kế hoạch.

Có thể dùng Maven Versions Plugin để hỗ trợ chỉnh POM trong quy trình quản lý phiên bản (các lệnh sau **sửa working tree**, cần review và commit trước tag):

~~~bash
mvn -B versions:set -DnewVersion=2.4.0 -DgenerateBackupPoms=false
mvn -B versions:commit
~~~

Chọn version plugin và khả năng chạy trên multi-module theo chuẩn tổ chức; đừng chạy trên checkout CI tạm rồi gắn tag mà không lưu thay đổi version vào Git. Với SNAPSHOT, muốn tái hiện chính xác lần build, lưu thêm tọa độ timestamped/metadata đã resolve và checksum; chỉ ghi `2.4.0-SNAPSHOT` chưa đủ vì nó có thể được cập nhật.

## 8. Ví dụ npm: prerelease có version riêng, stable đi qua kênh đã duyệt

Giả sử frontend library `@example/ui-kit` đang chuẩn bị `2.4.0`. npm dùng **SemVer** và quản lý thêm **dist-tag** (như `next`, `latest`). Hai khái niệm không được nhầm:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Package version | `@example/ui-kit@2.4.0-dev.16` | Một version cụ thể, cần không trùng với lần publish khác |
| Prerelease version | `2.4.0-rc.1` | Một ứng viên cụ thể để QA |
| Stable version | `2.4.0` | Bản chính thức theo hợp đồng phát hành |
| Dist-tag `next` | Trỏ tới `2.4.0-dev.16` | Alias có thể thay đổi khi publish bản thử mới |
| Dist-tag `latest` | Trỏ tới `2.4.0` | Kênh mặc định thường dùng, **không phải** checksum hay bằng chứng QA |

### 8.1. Publish bản phát triển

Mỗi lần CI publish một npm package mới, phải chọn một version chưa được dùng; ví dụ pipeline build #16 tạo `2.4.0-dev.16`:

~~~bash
# Chạy trong checkout CI dùng secret/token của npm hosted.
npm version 2.4.0-dev.16 --no-git-tag-version
npm ci
npm test
npm publish \
  --registry=https://nexus.example.com/repository/npm-internal/ \
  --tag next
~~~

Lệnh `npm version --no-git-tag-version` cập nhật metadata trong working tree mà không tự tạo Git tag; nó không thay quy trình lưu nguồn version. CI cần ghi nhận package version cuối, commit SHA và build ID vào manifest. Trong các nhánh chạy song song, dùng build counter/chuỗi định danh duy nhất để tránh hai job đều chọn `2.4.0-dev.16`.

Dùng `--tag next` để bản đang phát triển không vô tình thay `latest`. Một ứng dụng muốn dùng bản cụ thể nên pin `@example/ui-kit@2.4.0-dev.16` hoặc lockfile chính xác; dùng alias `next` có thể cho kết quả khác ở lần cài sau.

### 8.2. Publish stable

Trong commit release đã chốt, `package.json` phải có `"version": "2.4.0"` và lockfile liên quan phải nhất quán; CI phải đối chiếu với Git ref như `v2.4.0`. Sau khi chạy đầy đủ quality gate:

~~~bash
npm ci
npm test
npm publish \
  --registry=https://nexus.example.com/repository/npm-internal/ \
  --tag latest
~~~

Ví dụ sử dụng `latest` khi đây là kênh stable đã được tổ chức quy định. Một tổ chức khác có thể dùng dist-tag theo hệ thống sản phẩm riêng, nhưng phải chọn có chủ đích. Nếu stable version `2.4.0` đã tồn tại, pipeline cần dừng và điều tra thay vì tự xóa/tái publish; hành vi cho phép unpublish và publish lại phụ thuộc registry/version/chính sách Nexus.

**Không chép token thật vào `.npmrc` được commit.** Dùng CI secret, registry URL và scope đúng. Khi consumer chạy `npm ci`, kiểm tra lockfile và URL khóa bên trong: thay CLI `--registry` không chắc thay được mọi URL `resolved` đã có.

## 9. Ví dụ Docker: đặt tag dễ hiểu và deploy theo digest

Giả sử image `inventory-api` được CI đẩy lên Docker hosted registry:

~~~text
registry.example.com/team/inventory-api:2.4.0-dev.16-gabc1234
registry.example.com/team/inventory-api:2.4.0-rc.1
registry.example.com/team/inventory-api:2.4.0
~~~

Với bản phát triển, tag gồm version mục tiêu, build ID và short Git SHA giúp truy vết. Với stable, tag `2.4.0` dễ nhìn, nhưng CD nên dùng **digest** đã xác minh.

Ví dụ release pipeline (cần thay registry, version và Git SHA thật):

~~~bash
REGISTRY=registry.example.com
IMAGE="$REGISTRY/team/inventory-api"
VERSION=2.4.0
GIT_SHA=abc1234def5678

docker build \
  --label "org.opencontainers.image.version=$VERSION" \
  --label "org.opencontainers.image.revision=$GIT_SHA" \
  -t "$IMAGE:$VERSION" .

# Ví dụ CI có DOCKER_USER/DOCKER_TOKEN lấy từ secret manager.
printf '%s' "$DOCKER_TOKEN" | \
  docker login "$REGISTRY" -u "$DOCKER_USER" --password-stdin

docker push "$IMAGE:$VERSION"

# Nếu môi trường có Docker Buildx, đọc digest trên registry sau push:
docker buildx imagetools inspect "$IMAGE:$VERSION"
~~~

Cần ghi `sha256` digest được registry trả về (manifest hoặc manifest index phù hợp) vào release manifest. Việc dùng `docker buildx imagetools inspect` phụ thuộc phiên bản Docker/Buildx và quyền truy cập; không mặc định output có cùng cú pháp với mọi công cụ.

Khi triển khai:

~~~text
# Ví dụ giá trị định danh đã được CD ghi nhận:
registry.example.com/team/inventory-api@sha256:<digest-da-kiem-chung>
~~~

Staging và production phải sử dụng **cùng image digest** nếu mục tiêu là “build một lần, deploy nhiều lần”. Đừng build lại từ Git tag ở mỗi môi trường. Hai lần build từ cùng commit vẫn có thể khác bytes bởi base image, timestamp, dependency hoặc công cụ build.

**Docker tag khác npm dist-tag:** Docker `latest` chỉ là tag image thông thường; npm `latest` là dist-tag trỏ tới một package version. Cả hai đều có thể thay đổi và đều không thay thế việc ghim định danh nội dung khi triển khai production.

## 10. Các cổng kiểm soát version trong CI/CD

Phần lớn lỗi version có thể chặn trước khi upload. Một release pipeline nên kiểm tra những điều kiện sau:

| Điểm kiểm tra | Khi chạy development | Khi chạy release ổn định |
| --- | --- | --- |
| Git ref | Nhánh/commit được phép | Tag/commit phát hành được bảo vệ |
| Version trong source | SNAPSHOT hoặc prerelease theo quy tắc | Version stable đúng Git tag |
| Build ID | Có định danh phân biệt từng bản | Có pipeline ID và provenance gắn vào release |
| Chất lượng | Test/quét theo policy nhánh | Tất cả quality gate trước publish |
| Đích Nexus | Hosted dev/snapshot đúng format | Hosted release với credential chuyên dụng |
| Collision | SNAPSHOT xử lý theo policy; npm prerelease phải unique | **Từ chối overwrite** cùng release version/content path |
| Output | Ghi version + commit + checksum/digest | Ghi release manifest được chấp thuận |
| CD | Dev/test, có thể cập nhật thường xuyên | Staging → production trên cùng artifact |

### 10.1. Ví dụ kiểm tra Git tag khớp Maven POM

Đoạn Bash sau dùng cho một thư viện Maven có version cấp root. Nó giả định biến `CI_GIT_TAG` đã được pipeline lấy từ ref Git **đáng tin cậy** và checkout đúng commit:

~~~bash
set -eu

if [ -z "$CI_GIT_TAG" ]; then
  echo "Missing release Git tag" >&2
  exit 1
fi

case "$CI_GIT_TAG" in
  v*) EXPECTED_VERSION="$(printf '%s' "$CI_GIT_TAG" | sed 's/^v//')" ;;
  *) echo "Git release tag must start with v" >&2; exit 1 ;;
esac

case "$EXPECTED_VERSION" in
  *-SNAPSHOT|*-dev*|*-rc*)
    echo "Stable release version contains a development marker" >&2
    exit 1
    ;;
esac

ACTUAL_VERSION="$(mvn -q -B -s /secure/ci-settings.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate \
  -Dexpression=project.version -DforceStdout)"

if [ "$ACTUAL_VERSION" != "$EXPECTED_VERSION" ]; then
  echo "Git tag and Maven POM version differ" >&2
  exit 1
fi

echo "Release version verified"
~~~

Phiên bản Maven Help Plugin trong ví dụ cần được kiểm chứng/pin theo chuẩn tổ chức. Với **multi-module**, cần kiểm tra version của **từng module được publish**, không chỉ root project. Quy tắc nhận diện prerelease thực tế nên là một validator rõ ràng phù hợp chiến lược version đã chọn; biểu thức ví dụ không phải bộ phân tích SemVer đầy đủ.

Đối với npm, CI đọc `package.json` bằng Node.js:

~~~bash
PACKAGE_VERSION="$(node -p "require('./package.json').version")"
echo "Package version: $PACKAGE_VERSION"
~~~

So sánh version này với tag Git hoặc release metadata đã được duyệt; kiểm tra lockfile và registry endpoint trước `npm publish`. Docker image tag phải được **sinh từ cùng metadata release**, sau push so sánh version/commit label với manifest và lưu digest.

### 10.2. Lưu release manifest sau khi xuất bản

Một manifest tối thiểu gồm:

~~~text
Release ID:        platform-2026.11.30
Component:         pricing-client
Version:           2.4.0
Git tag / commit:  v2.4.0 / abc1234def5678
CI run:            release-build-4812
Nexus repository:  maven-releases (hosted)
Artifact:          com.example.platform:pricing-client:2.4.0
SHA-256:           <hash-thuc-te>
Quality gates:     <ket-qua-kiem-thu>
Approval:          <tham-chieu-phe-duyet-neu-co>
~~~

Với npm, ghi package version và integrity; với Docker, ghi registry URL, tag và digest. Hồ sơ nên có chính sách quyền đọc/ghi và retention rõ ràng. **Không ghi mật khẩu/token vào manifest hay build log.**

## 11. Quyền, lưu giữ và khả năng rollback

**Quyền publish:** CI development chỉ ghi vào hosted dev/snapshot; CI release có credential riêng và chỉ hoạt động từ ref được bảo vệ. Người sử dụng thư viện/CD có quyền đọc group/hosted phù hợp. Việc chỉ đặt tên repository `maven-releases` không tự bảo vệ artifact nếu ACL hoặc write policy cho phép ghi đè.

**Retention:** Maven snapshots, npm prerelease và image build thử nghiệm có thể dọn theo thời gian hoặc số bản cần giữ. Release cần giữ đủ lâu cho các phiên bản đang chạy, quy trình rollback, hỗ trợ khách hàng hoặc kiểm toán. Proxy cache có quy tắc lưu giữ riêng. Không xóa artifact chỉ vì đã nhiều ngày không được tải: một bản production đang hoạt động có thể không phải tải lại trong thời gian dài.

**Rollback:** Khi phát hành `2.5.0` lỗi, CD chọn lại GAV/version/npm package đã lưu hoặc Docker digest của `2.4.0` và đối chiếu nội dung. Không build lại từ tag cũ rồi mặc định bytes giống nhau; nên dùng bản đã được Nexus giữ. Nếu artifact cũ không còn và chỉ có tên version trong manifest, rollback có thể không thực hiện được.

**Backup:** Volume bền vững khác bản backup; cần sao lưu nhất quán dữ liệu blob và metadata/database theo hướng dẫn đúng phiên bản Nexus, có kiểm thử restore. Cleanup/xóa asset ở mức logic có thể chưa thu hồi dung lượng blob vật lý ngay, tùy tác vụ bảo trì/compaction; không tự xóa blob bằng lệnh hệ điều hành.

## 12. Các lỗi version thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| Maven SNAPSHOT deploy vào release bị từ chối | `project.version` có `-SNAPSHOT` nhưng URL/version policy là RELEASE | Kiểm tra POM, `distributionManagement` và hosted đích |
| Maven release deploy lần hai bị từ chối | Write policy không cho redeploy, artifact đã tồn tại | Xem commit, checksum và nguyên nhân; thường tạo version mới |
| Maven consumer vẫn lấy snapshot cũ | Local Maven cache, snapshot metadata/update policy | Thử runner sạch/`-U`, xem timestamped snapshot và Nexus group |
| npm báo version đã tồn tại | Hai CI job chọn trùng prerelease version hoặc release đã publish | Cấp version duy nhất, giữ log collision, không xóa bản cũ tùy tiện |
| Consumer npm nhận bản dev ngoài ý muốn | Prerelease publish bằng `--tag latest` hoặc consumer dùng dist-tag biến động | Kiểm tra `npm dist-tag`, lockfile và policy kênh |
| Production dùng image khác dù tên tag không đổi | Docker tag bị push lại, CD không ghim digest | Xác minh image digest ở registry và manifest deploy |
| Git tag `v2.4.0` nhưng JAR có version `2.5.0-SNAPSHOT` | Pipeline bỏ kiểm tra source version/checkout ref | Chặn từ gate so sánh Git tag và POM |
| Nhiều nhóm đụng tọa độ/version | Không có namespace/`groupId`/scope/image path và hợp đồng version | Chuẩn hóa định danh package, tăng version đúng quy trình |
| Không thể rollback | Artifact cũ đã cleanup hoặc thiếu digest/checksum | Kiểm tra retention, release manifest và backup/restore |
| `401/403` lúc publish | Credential hoặc role sai, hoặc CI gọi nhầm endpoint | Kiểm tra auth, hosted target và quyền write |
| `404` khi tải dependency | Group thiếu hosted member, GAV sai, cache/upstream lỗi | Kiểm tra group, proxy, POM/npm registry và cache |
| Build cùng commit nhưng bytes khác nhau giữa staging/production | Build lại từng môi trường, toolchain/dependency thay đổi | Dùng artifact đã publish, giữ checksum/digest và deploy lại đúng bản |

Khi điều tra, ghi **Git ref, version thực tế, repository URL, CI run, HTTP status/message và checksum/digest**. Không sửa tất cả policy cùng lúc hoặc cấp quyền admin chỉ để một lệnh publish chạy qua.

## 13. Bài thực hành: chuẩn hóa phát hành cho ba định dạng

**Bối cảnh:** Đội phát triển có thư viện Java `pricing-client`, package npm `@example/ui-kit` và dịch vụ Docker `inventory-api`. CI chạy mỗi commit; công ty muốn release `2.4.0` với bằng chứng rõ ràng để staging/production dùng cùng nội dung.

### Nhiệm vụ A — lập bảng quy tắc

Điền version phù hợp và các endpoint:

| Component | Development build #16 | RC #1 | Stable release |
| --- | --- | --- | --- |
| Maven `pricing-client` | ? | ? | ? |
| npm `@example/ui-kit` | ? | ? | ? |
| Docker `inventory-api` | ? | ? | ? |

**Gợi ý:** Maven `2.4.0-SNAPSHOT` → `2.4.0-rc.1` → `2.4.0`; npm `2.4.0-dev.16` → `2.4.0-rc.1` → `2.4.0`; Docker `2.4.0-dev.16-gabc1234` → `2.4.0-rc.1` → `2.4.0`, kèm digest riêng ở mỗi bản.

### Nhiệm vụ B — thiết kế pipeline

1. Vẽ luồng Git commit/tag → CI quality gate → Nexus hosted → staging → production và xác định thời điểm chốt artifact.
2. Chọn hosted Maven/npm/Docker để publish; chọn group/proxy cho client đọc dependency. Giải thích vì sao không publish vào group.
3. Viết quy tắc kiểm tra Git tag khớp POM/package.json và image tag; từ chối release version bị trùng.
4. Ghi release manifest gồm GAV/package/version/image digest, Git SHA, CI run, checksum và trạng thái QA.
5. Thiết kế quyền publish riêng cho development và release, retention cho snapshot/prerelease và phương án rollback bằng artifact cũ.

### Nhiệm vụ C — xử lý lỗi trong môi trường lab

- CI định deploy `2.4.0-SNAPSHOT` lên `maven-releases`.
- npm prerelease `2.4.0-dev.16` được publish với `--tag latest`.
- CD pull Docker `inventory-api:latest` thay vì digest đã duyệt.

Với mỗi tình huống, hãy chỉ ra lỗi cấu hình/version, tác động có thể xảy ra và gate CI/CD ngăn tái diễn. Chỉ thao tác trên artifact lab; không xóa hoặc overwrite dữ liệu production để thực hành.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Component và version | Maven GAV / npm name@version / Docker tag |
| Vòng đời | Development, RC hay stable |
| Git ref | Commit SHA, tag hoặc branch |
| CI | Job ID, test/scan/approval theo policy |
| Nexus | Hosted đích, group đọc, quyền publish |
| Bất biến | Checksum JAR/npm integrity/Docker digest |
| Triển khai | Staging và production dùng đúng artifact nào |
| Rollback | Phiên bản/digest cũ còn giữ và tải lại được |
| Storage/backup | Retention policy và phép thử restore |

## 14. Câu hỏi tự đánh giá

1. Khác biệt giữa Maven `2.4.0-SNAPSHOT`, `2.4.0-rc.1` và `2.4.0` là gì?
2. Vì sao `versionPolicy=RELEASE` không tự cấm ghi đè bản release?
3. npm dist-tag `latest` khác package version `2.4.0` như thế nào?
4. Vì sao npm development publish cần version không trùng giữa các CI run?
5. Vì sao Docker tag `2.4.0` chưa bảo đảm production dùng cùng bytes với staging?
6. Git tag `v2.4.0` có đủ chứng minh một image được build từ đúng commit không?
7. Nếu các component phát hành chung nhưng có version khác nhau, hồ sơ nào xác định tập artifact được triển khai?
8. Khi release mới lỗi, vì sao rollback nên dùng artifact/digest đã lưu thay vì build lại source cũ?
9. Vì sao không nên xóa snapshot/release còn cần cho debug, hỗ trợ và rollback?
10. Khi Maven consumer vẫn thấy SNAPSHOT cũ, cần kiểm tra cache và metadata nào?
11. Mối liên hệ giữa source version, Git ref, CI run, Nexus hosted và checksum/digest là gì?
12. Cần bổ sung bước kiểm soát nào nếu một CI job có thể publish cùng release version hai lần?

## 15. Ghi nhớ

- **Development, RC và stable** có yêu cầu version, kiểm thử, quyền và retention khác nhau; phân loại ngay từ Git/CI trước khi publish.
- **Maven SNAPSHOT** có cơ chế timestamp/metadata riêng; **npm prerelease** cần version riêng và dist-tag chỉ là alias; **Docker tag** có thể thay đổi nên cần lưu digest.
- **Nhất quán là có quy tắc và truy vết**, không bắt buộc tất cả component tăng cùng một version. Release manifest gắn những component thực sự đi cùng một lần triển khai.
- **CI publish vào hosted**, consumer đọc từ group/proxy đúng format. Version policy, deployment/write policy và quyền truy cập phải phối hợp để bảo vệ stable release.
- **Một stable release phải có bằng chứng nguồn gốc và định danh nội dung**: Git SHA, CI run, GAV/npm version, checksum/digest; không ghi đè cùng version sau khi đã phát hành.
- **Build một lần, deploy nhiều môi trường bằng đúng artifact**. Retention, backup nhất quán và thử restore giúp khôi phục khi cần.
