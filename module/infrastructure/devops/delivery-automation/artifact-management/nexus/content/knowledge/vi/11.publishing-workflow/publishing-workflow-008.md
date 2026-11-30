# Liên kết artifact với commit nguồn và lần chạy build

## 1. Mục tiêu và bài toán truy vết

Khi Nexus Repository được dùng để quản lý artifact trong pipeline CI/CD, đội vận hành phải trả lời được một câu hỏi quan trọng: **file JAR, package npm hoặc Docker image đang được triển khai được tạo từ commit nào và bởi lần chạy build nào?** Biết một version như `1.4.0` là chưa đủ để chứng minh nguồn gốc binary.

Trong module vận hành Sonatype Nexus Repository, hosted repository nhận artifact do tổ chức phát hành; proxy và group giúp developer/CI tải lại. Bài học thuộc chương **Quy trình xuất bản** này tập trung vào việc duy trì liên kết bền vững giữa **source code → build → artifact → Nexus → deployment**.

Sau bài này, bạn có thể:

1. Phân biệt Git commit, Git tag, CI run ID, run attempt, package version và checksum/digest.
2. Thiết kế bản ghi nguồn gốc build (build record) cho mỗi artifact được publish.
3. Gắn source revision vào POM/JAR, npm package hoặc Docker image khi phù hợp.
4. Đối chiếu dữ liệu Nexus với build record và xác minh bytes bằng hash.
5. Phân biệt metadata tự khai báo với SBOM, chữ ký và provenance attestation.
6. Điều tra tình huống cùng version nhưng khác bytes, rerun và tag bị thay đổi.

> **Thông điệp cốt lõi:** Một release đáng truy vết cần ít nhất **source repository + full commit ID + CI run/attempt + artifact identity + digest của bytes đã publish**. Nexus lưu trữ artifact nhưng liên kết đó không tự xuất hiện chỉ vì package có version.

## 2. Các định danh không thể thay thế lẫn nhau

| Thông tin | Nó trả lời câu hỏi gì? | Ví dụ minh họa | Giới hạn |
|---|---|---|---|
| Source repository | Nơi chứa mã nguồn | `https://git.example.org/platform/billing` | Không xác định phiên bản source |
| Git commit ID | Snapshot source thực tế | SHA đầy đủ của `git rev-parse HEAD` | Không xác định môi trường/input build |
| Git ref/tag | Nhánh/tag tham chiếu source | `refs/tags/v1.4.0` | Ref có thể di chuyển nếu không bảo vệ |
| CI run ID + attempt | Lần chạy pipeline đã thực thi | `run 84271 / attempt 2` | Một run có thể tạo nhiều outputs |
| Artifact GAV/name/version | Package người dùng yêu cầu | `com.acme:billing-sdk:1.4.0` | Không luôn bất biến khi cho redeploy |
| Digest | Đúng bytes/manifest nào? | `sha256:<hash>` | Không tự chứng minh ai đã build |
| Release approval | Ai đã phê duyệt và theo policy nào? | ID của gate/ticket | Cần bằng chứng liên kết đúng digest |

Mối quan hệ **không phải 1–1**:

- Một Git commit có thể được build nhiều lần, trên các runner khác nhau.
- Một CI run có thể tạo POM, JAR, sources JAR, npm tarball, SBOM và nhiều Docker image.
- Một version Maven hoặc npm có nhiều asset; mỗi asset có bytes và checksum riêng.
- Một Docker tag có thể trỏ tới digest khác theo thời gian nếu registry cho phép thay đổi.
- Hai lần build cùng commit có thể tạo bytes khác nếu dependency, timestamp, toolchain hoặc môi trường thay đổi.

### 2.1. Sơ đồ truy vết

~~~mermaid
flowchart TD
  SRC["Source repo + full commit SHA"] --> RUN["CI workflow + run ID + attempt"]
  RUN --> BUILD["Build, tests, policy gates"]
  BUILD --> M["Maven POM / JAR"]
  BUILD --> N["npm tarball"]
  BUILD --> D["Docker OCI manifest / index"]
  M --> H["Content digest từng output"]
  N --> H
  D --> H
  H --> NX["Nexus hosted: repository + path + digest"]
  SRC --> REC["Release build record"]
  RUN --> REC
  NX --> REC
  REC --> CD["CD đối chiếu rồi triển khai"]
~~~

Các mũi tên biểu thị bằng chứng **CI phải ghi nhận**, không có nghĩa Nexus tự thu thập mọi metadata source/run.

## 3. Chuẩn dữ liệu tối thiểu của build record

Một bản ghi truy vết cần tìm được **từ artifact quay về source** và **từ một build run đi tới mọi artifact đã tạo**.

| Nhóm | Trường đề xuất | Mục đích |
|---|---|---|
| Source | `repositoryUrl`, `commit`, `ref`, `dirty` | Xác định source checkout |
| CI | `system`, `project`, `workflow`, `runId`, `attempt`, `runUrl` | Truy log và cấu hình build |
| Artifact | `format`, `hostedRepository`, `coordinate`, `path`, `downloadUrl` | Tìm artifact trên Nexus |
| Integrity | `sha256` hoặc registry manifest digest | Xác nhận bytes |
| Input/build | Toolchain, lockfile digest, dependency/base-image digest | Hỗ trợ tái lập |
| Governance | Checks, approvals, thời điểm publish, publisher | Kiểm soát phát hành |
| Links | SBOM, attestation, chữ ký, release ticket | Điều tra supply chain |

### 3.1. Ví dụ manifest liên kết một Maven JAR

Đây là **schema nội bộ minh họa**, không phải cấu trúc JSON mà Nexus tự tạo, cũng chưa phải attestation SLSA:

~~~json
{
  "schema": "https://example.org/build-record/v1",
  "source": {
    "repositoryUrl": "https://git.example.org/platform/billing-sdk",
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "ref": "refs/tags/v1.4.0",
    "dirty": false
  },
  "ci": {
    "system": "example-ci",
    "workflow": "release-billing-sdk",
    "runId": "84271",
    "attempt": 2,
    "runUrl": "https://ci.example.org/builds/84271/attempts/2"
  },
  "artifact": {
    "format": "maven2",
    "repository": "maven-releases",
    "coordinate": "com.acme.billing:billing-sdk:1.4.0",
    "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "verification": {
    "tests": "passed",
    "publishedArtifactDigest": "matched"
  }
}
~~~

Tất cả SHA và thông tin host/run trong ví dụ là **giả lập**. SHA dài toàn chữ `a` không phải hash của JAR thật. Build thực tế phải lấy SHA từ checkout và tính digest trên **output cuối cùng**. Nếu một release có bốn asset, cần danh sách bốn output hoặc bốn record cùng tham chiếu run và commit.

### 3.2. Dùng khóa nhận diện đủ cụ thể

Đối với Maven:

~~~text
format + nexus repository + groupId + artifactId + version + asset path + sha256
~~~

Đối với npm:

~~~text
registry + package name + version + tarball URL + integrity/digest
~~~

Đối với Docker:

~~~text
registry + image path + manifest/index digest
~~~

Chỉ dùng tên `billing-sdk` hoặc version `1.4.0` có thể trỏ tới nhiều binary ở nhiều kho. Đối với Docker multi-platform, phân biệt digest của **index/manifest list** và digest của **manifest mỗi platform**.

## 4. Lấy đúng commit từ source đã checkout

Trên runner có Git checkout thực tế:

~~~bash
git rev-parse --verify HEAD
git status --porcelain
git remote get-url origin
~~~

- `git rev-parse HEAD` cho full commit ID của cây source checkout.
- `git status --porcelain` giúp xác định tracked/untracked changes có thể ảnh hưởng build.
- `git remote get-url origin` cho remote hiện có, nhưng cần chuẩn hóa URL và không vô tình ghi credential được nhúng trong URL.

**Không dùng tên branch để suy commit sau khi publish**: branch có thể đã tiến lên. Với release từ tag, xác minh tag được bảo vệ, tag trỏ commit đúng và job checkout commit tương ứng.

**Pull request workflows:** một số CI build synthetic merge commit. Vì vậy cần lưu SHA thực sự checkout, không tự kết luận SHA sự kiện bằng SHA của branch contributor. Nếu dùng submodule, lưu commit từng submodule. Nếu source có generated files hoặc dependencies lấy động từ ngoài Git, phải ghi thêm input để hiểu khác biệt giữa hai build cùng commit.

### 4.1. Phân biệt CI run và attempt

Ví dụ GitHub Actions có các biến:

~~~text
GITHUB_REPOSITORY  -> repository của workflow
GITHUB_SHA         -> SHA theo event
GITHUB_REF         -> ref theo event
GITHUB_RUN_ID      -> ID run
GITHUB_RUN_ATTEMPT -> số lần thực thi/re-run
GITHUB_SERVER_URL  -> URL instance
~~~

GitHub ghi rõ workflow rerun sử dụng cùng `GITHUB_SHA` và `GITHUB_REF` của event ban đầu; nhưng attempt thay đổi, và môi trường/build output vẫn có thể khác. Với GitLab/Jenkins, ánh xạ các biến tương ứng sang schema chung, không giả định mọi hệ thống đều có các biến tên giống GitHub.

Một khóa build đủ rõ:

~~~text
<ci-system>/<ci-project>/<workflow>/<run-id>/<attempt>/<output-id>
~~~

Cần thêm `output-id` nếu build matrix tạo nhiều image hay JAR khác nhau trong một lần chạy.

## 5. Gắn digest vào bytes cuối cùng

### 5.1. Maven/npm hoặc các asset dạng file

Trên môi trường Linux:

~~~bash
sha256sum target/billing-sdk-1.4.0.jar
sha256sum pom.xml
sha256sum dist/billing-client-1.4.0.tgz
~~~

Tên file là ví dụ; chỉ tính khi file thực sự tồn tại. SHA-256 của file **khác** Git commit SHA. Hash của JAR không bao phủ POM khác đi theo version; do đó với release Maven có ràng buộc cao, ghi digest **cả POM và JAR**, cùng assets đính kèm được phát hành.

### 5.2. Vị trí tính digest trong pipeline

1. Checkout commit cố định và xác minh source.
2. Resolve dependencies theo policy, build và test.
3. Đóng gói output hoàn chỉnh.
4. Tính digest **trước upload**, trên chính file sẽ upload.
5. Publish tới Nexus hosted.
6. Tra/download lại output từ Nexus và đối chiếu digest.
7. Chỉ đánh dấu `verified` sau khi trùng bytes và các kiểm tra cần thiết đạt.

Nếu pipeline **đóng gói lại** giữa bước hash và bước publish, hash ban đầu có thể không còn đúng. Một bản upload được báo `200/201` cũng không thay thế việc kiểm tra artifact path và checksum của file trên hosted.

### 5.3. SHA-256 có chứng minh nguồn gốc không?

Không. SHA-256 chỉ liên kết với **nội dung bytes**. Bất kỳ ai cũng có thể tính hash của file giả. Muốn chứng minh hệ thống CI đã build từ commit nào, cần record từ **trusted builder** và có thể dùng chữ ký/attestation với chính sách xác minh.

## 6. Maven: lưu SCM trong POM, commit trong JAR nếu cần

### 6.1. Khai báo source trong POM

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>1.4.0</version>

  <scm>
    <connection>scm:git:https://git.example.org/platform/billing-sdk.git</connection>
    <url>https://git.example.org/platform/billing-sdk</url>
    <tag>v1.4.0</tag>
  </scm>
</project>
~~~

`scm.url`/`scm.connection` giúp người dùng tìm source repository, `scm.tag` nêu ref release. **Đây là metadata tự khai báo**, không chứng minh chính JAR được build từ tag đó. Build record vẫn lưu commit SHA đầy đủ và digest.

### 6.2. Gắn revision vào JAR Manifest

Nếu muốn người vận hành kiểm tra metadata ngay trong JAR, Maven JAR Plugin có thể nhận biến môi trường do CI cung cấp:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <version>3.4.2</version>
      <configuration>
        <archive>
          <manifestEntries>
            <Build-Commit>${env.BUILD_COMMIT}</Build-Commit>
            <Build-Run>${env.BUILD_RUN_ID}</Build-Run>
          </manifestEntries>
        </archive>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Ví dụ xác minh:

~~~bash
unzip -p target/billing-sdk-1.4.0.jar META-INF/MANIFEST.MF
sha256sum target/billing-sdk-1.4.0.jar
~~~

Chỉ dùng `BUILD_COMMIT`, `BUILD_RUN_ID` nếu đã kiểm tra chúng không rỗng và được lấy từ job đáng tin. Chèn **run ID/timestamp vào bytes** làm cho hai build cùng commit khó tạo binary giống hệt; với mục tiêu reproducible builds, có thể chỉ chèn revision ổn định và lưu run ID trong record **ngoài** JAR.

### 6.3. Nhớ kiểm chứng các asset riêng biệt

Một `mvn deploy` có thể phát hành POM, JAR, sources, Javadoc, checksums và metadata qua nhiều HTTP requests. Cần ghi rõ digest từng file version quan trọng. `maven-metadata.xml` có thể thay đổi khi các version khác được publish, nên đừng coi nó là bytes bất biến độc quyền của một release.

## 7. Gradle: đưa revision vào MavenPublication

Với `maven-publish`, một project Gradle có thể công bố source URL/tag trong metadata POM:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                scm {
                    url.set("https://git.example.org/platform/billing-sdk")
                    tag.set("v1.4.0")
                }
            }
        }
    }
}
~~~

Có thể thêm `Build-Commit` vào JAR manifest bằng cấu hình task Java, nhưng cần bảo đảm giá trị được tính tại thời điểm build và được Gradle theo dõi như **input** để tránh cache/up-to-date logic sai. Một cách đơn giản khác là không ghi run ID vào JAR mà dùng build record độc lập lưu GAV, POM/JAR SHA-256 và CI run.

**Lưu ý:** `mavenJava` là tên publication trong Gradle, không phải một định danh có thể thay thế Nexus hosted repository hoặc artifact GAV.

## 8. npm: package version và tarball

`package.json` có thể mô tả repository nguồn:

~~~json
{
  "name": "@acme/billing-client",
  "version": "1.4.0",
  "repository": {
    "type": "git",
    "url": "git+https://git.example.org/platform/billing-client.git"
  }
}
~~~

Nhưng `repository` không xác định commit của lần publish. Pipeline cần record:

~~~text
source commit + CI run/attempt
+ npm registry hosted URL
+ package name/version
+ tarball digest/integrity
~~~

Để quan sát package sẽ chứa gì:

~~~bash
npm ci
npm test
npm pack --dry-run
npm pack
~~~

Sau khi xác định tarball file thực sự được tạo, tính SHA-256. Nếu lệnh `npm publish` **đóng gói lại một workspace đã thay đổi**, tarball đưa lên Nexus có thể khác file trước đó; cần publish đúng bytes đã kiểm chứng hoặc đọc lại tarball từ hosted rồi đối chiếu.

Tính năng `npm publish --provenance` và trusted publishing/OIDC được npm mô tả cho hệ sinh thái npm registry có điều kiện hỗ trợ riêng. **Không giả định Nexus npm hosted tự cung cấp cùng tính năng**. Với Nexus nội bộ, dùng external build record/attestation nếu chưa có cơ chế được xác minh.

## 9. Docker/OCI: OCI revision label và image digest

OCI quy định các nhãn/annotation giúp truy vết nguồn:

- `org.opencontainers.image.source`: source URL.
- `org.opencontainers.image.revision`: source revision.
- `org.opencontainers.image.version`: version logic.
- `org.opencontainers.image.created`: ngày/giờ build.

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
ARG SOURCE_COMMIT
ARG APP_VERSION
LABEL org.opencontainers.image.source="https://git.example.org/platform/billing"
LABEL org.opencontainers.image.revision="${SOURCE_COMMIT}"
LABEL org.opencontainers.image.version="${APP_VERSION}"
COPY build/libs/billing-app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Lệnh minh họa, áp dụng cho connector Docker hosted được cấu hình phù hợp:

~~~bash
SOURCE_COMMIT="$(git rev-parse HEAD)"
docker build \
  --build-arg SOURCE_COMMIT="$SOURCE_COMMIT" \
  --build-arg APP_VERSION="1.4.0" \
  -t registry.example.org:5001/team/billing:1.4.0 .
docker push registry.example.org:5001/team/billing:1.4.0
~~~

`registry.example.org:5001` là địa chỉ mẫu, không phải connector mặc định. Với production nên pin base image bằng digest, tránh `FROM` tag thay đổi ngầm.

Sau push, lấy **manifest/index digest từ registry** bằng công cụ phù hợp (chẳng hạn `docker buildx imagetools inspect`). Lưu digest trong record và triển khai bằng:

~~~text
registry.example.org:5001/team/billing@sha256:<manifest-or-index-digest>
~~~

Docker **tag có thể bị đổi đích**, còn digest định danh manifest/index cụ thể. Nếu multi-platform, ghi loại digest và platform cần thiết. **Label revision không phải chữ ký**: người có quyền build/push hoàn toàn có thể tự ghi SHA sai vào image.


## 10. Tìm artifact trên Nexus và đối chiếu build record

Nexus hỗ trợ **Browse/Search**, REST API cho **Components** và **Assets**. Các trường thường hữu ích khi đối chiếu:

~~~text
repository, format, group/name/version,
asset path, download URL, checksum (nếu API trả về)
~~~

Các endpoint đọc phổ biến:

~~~http
GET /service/rest/v1/search?repository=maven-releases
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
GET /service/rest/v1/components/{id}
GET /service/rest/v1/assets/{id}
~~~

Danh sách có thể có `continuationToken`: không được kết luận đã liệt kê hết nếu mới đọc trang đầu. Với Maven, chọn đúng **hosted repository** và `asset.path`; group có thể phục vụ từ một hosted hoặc proxy member khác. Với Docker, nên tra manifest digest từ registry khi muốn đối chiếu image.

Ví dụ JSON asset **rút gọn**, chỉ là một tập trường minh họa:

~~~json
{
  "repository": "maven-releases",
  "format": "maven2",
  "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
  "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
  "checksum": {
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
~~~

Không phải mọi phiên bản/API đều cung cấp SHA-256. Nếu API thiếu loại hash cần dùng, tải bytes từ Nexus và tính bằng công cụ tin cậy, đừng tự suy SHA-256 từ SHA-1 hoặc từ tên file.

### 10.1. Nexus Tagging là tính năng theo license

Sonatype có tính năng **Tagging** cho một số edition được cấp phép, hỗ trợ gắn tag vào **component** để nhóm các artifact của một CI run hoặc release train.

Ví dụ tên tag quy ước:

~~~text
billing-build-84271
~~~

Tagging có API và cần privilege `nx-tags` thích hợp. **Tag gắn với component, không phải mỗi asset**, nên chưa đủ chứng minh hash từng file. Không mặc định Nexus Community có tính năng này. Nếu không có Tagging, CI vẫn có thể ghi build record trong release catalog hoặc CI artifact store được bảo vệ.

## 11. Lưu build record ở đâu và tin được tới mức nào?

| Cách lưu | Ưu điểm | Giới hạn |
|---|---|---|
| Version/tag hoặc commit trong tên artifact | Dễ tra cứu | Không chứng minh binary hoặc CI run |
| POM SCM, JAR manifest, OCI revision label | Dễ đọc trực tiếp trên package | Tự khai báo, có thể bị gắn sai |
| Nexus Tagging (khi có license) | Nhóm nhiều component theo build | Không ký metadata, không gắn tới từng asset |
| JSON record trong CI/release catalog | Liên kết source/run/output/digest | Cần bảo vệ sửa/xóa, backup và retention |
| SBOM gắn vào digest | Thông tin thành phần phần mềm | Không tự chứng minh build source |
| Ký provenance/attestation | Có thể kiểm chứng claim về builder/inputs/output | Cần trusted builder, chữ ký, policy và lưu trữ |

Một quy trình nên có trạng thái riêng:

| Trạng thái | Ý nghĩa |
|---|---|
| `candidate` | Build/test xong, có digest local |
| `published` | Artifact đã được upload lên Nexus |
| `verified` | Đọc lại từ Nexus, xác nhận bytes khớp |
| `released` | Approval/policy gate đạt và CD được phép dùng |
| `partial/failed` | Một phần upload/verify thất bại hoặc bị chặn |

**Không đánh dấu released khi chỉ thấy một file POM đã upload.** Một Maven publication có thể có POM, JAR, sources/Javadoc và metadata; quy trình upload có thể thất bại giữa chừng.

Build record nên chỉ được sửa bởi trusted CI/publisher, lưu đủ lâu để hỗ trợ rollback/audit, và không chứa secret/token/private key. Nếu cần bảo đảm chống giả mạo, dùng cơ chế ký/attestation hoặc storage có chính sách bất biến.

## 12. SBOM và build provenance không phải một thứ

Theo SLSA, provenance là thông tin có thể xác minh về artifact được tạo **ở đâu, khi nào, như thế nào và bởi builder nào**. Với in-toto statement, subject digest liên kết claim với bytes đầu ra cụ thể.

Các trường khái niệm thường gặp:

- `subject`: artifact name và digest.
- `predicateType`: `https://slsa.dev/provenance/v1` khi dùng schema SLSA v1.
- `buildDefinition`: build type, parameters và inputs đã resolve.
- `runDetails.builder.id`: builder identity.
- `runDetails.metadata.invocationId`: ID thực thi nếu được cung cấp.

**Một JSON build record tự viết không tự trở thành attestation SLSA hợp lệ.** Để có chứng thực đáng tin, builder phải được kiểm soát và statement phải đáp ứng schema, được ký/phát hành bằng identity tin cậy, rồi consumer xác minh chữ ký và policy.

| Bằng chứng | Kiểm tra được | Không chứng minh một mình |
|---|---|---|
| SHA-256 | Bytes có trùng không? | Ai build |
| SBOM | Thành phần/dependencies của software | Source commit và run |
| GAV/version | Package consumer yêu cầu | Bytes không bị ghi đè |
| Build record | Liên hệ source, run, digest, approvals | Chống sửa nếu không có bảo vệ |
| Attestation có xác minh | Builder công bố input/workflow/output nào | Code hoàn toàn không có lỗ hổng |

Sonatype Lifecycle và Repository Firewall hỗ trợ đánh giá rủi ro dependency trong quy trình riêng; chúng không thay thế truy vết commit và build run của output.

## 13. Quy trình publish có kiểm chứng

~~~mermaid
sequenceDiagram
  autonumber
  participant Git as Git Repository
  participant CI as CI Pipeline
  participant NX as Nexus Hosted
  participant REC as Release Catalog
  participant CD as CD/Consumer
  CI->>Git: Checkout full commit
  CI->>CI: Build, test, policy gate
  CI->>CI: Đóng gói + tính digest từng output
  CI->>NX: Publish tới hosted
  NX-->>CI: Kết quả upload
  CI->>NX: Download/inspect và verify digest
  NX-->>CI: Bytes/digest cần kiểm chứng
  CI->>REC: Ghi record verified + approvals
  CD->>REC: Lấy release được duyệt
  REC-->>CD: Reference + digest
  CD->>NX: Resolve/pull đúng artifact
  CD->>CD: Kiểm tra integrity rồi deploy
~~~

Một mẫu bash ngắn để thu dữ liệu ban đầu (runner Linux lab, các biến CI đã được cấp trước):

~~~bash
set -euo pipefail
SOURCE_COMMIT="$(git rev-parse --verify HEAD)"
test -n "$SOURCE_COMMIT"
test -n "$CI_RUN_ID"
test -n "$CI_RUN_ATTEMPT"

# Kiểm tra workspace sạch TRƯỚC khi build.
if [ -n "$(git status --porcelain)" ]; then
  echo "Workspace chưa sạch" >&2
  exit 1
fi

mvn -B -ntp clean verify
FILE="target/billing-sdk-1.4.0.jar"
test -f "$FILE"
sha256sum "$FILE"
printf 'source=%s run=%s attempt=%s\n' \
  "$SOURCE_COMMIT" "$CI_RUN_ID" "$CI_RUN_ATTEMPT"
~~~

Đây chỉ là mẫu ghi evidence, **chưa publish**. Nếu job publish chạy ở runner khác, chuyển chính file đã build/test qua artifact store và verify digest trước upload. Không tự build lại từ cùng commit rồi coi đó là cùng binary.

**Hai chiều truy vết:**

- Từ deployment → digest thực tế → Nexus asset → build record → CI run/attempt → commit.
- Từ commit → mọi build runs/attempts → output digests → releases → môi trường đã triển khai.

## 14. Điều tra khi liên kết không nhất quán

| Hiện tượng | Nguyên nhân cần xem | Bằng chứng |
|---|---|---|
| Cùng GAV nhưng SHA-256 khác | Redeploy, nhiều hosted, group order, proxy cache | Repository/path/digest và lịch sử publish |
| Cùng SHA nguồn nhưng JAR khác | JDK/build tool, timestamp, dependency động, runner | Run attempt, input digests, toolchain |
| Nexus có file nhưng record chỉ `published` | Verify/record job lỗi | CI stage logs, checksum Nexus |
| Record `verified` nhưng file không còn | Cleanup/retention, lỗi quyền hoặc ghi sai path | Asset API, cleanup history, backup |
| Docker tag đã duyệt nhưng digest thay đổi | Tag bị retarget hoặc platform/index khác | Registry digest, image reference CD |
| npm tarball khác bản `npm pack` | Repack từ workspace đổi, nhầm package | Tarball tải lại và hash |
| POM SCM đúng nhưng JAR không rõ nguồn | Metadata tự khai không chứng minh build | CI trusted run và binary digest |
| Không có Nexus Tagging API | Edition/license hoặc quyền `nx-tags` | Phiên bản, entitlement, REST docs |

### 14.1. Quy trình khi cùng version nhưng bytes khác

1. Ghi lại cả hai URL, repository, GAV và checksum; **không xóa cache ngay**.
2. Kiểm tra hosted/proxy member nào phục vụ từng request.
3. Đọc build record theo **digest**, không chỉ theo version.
4. So sánh full commit, CI run và attempt, toolchain, publish timestamp.
5. Nếu không xác nhận được bản đã phê duyệt, tạm ngừng promotion.
6. Xử lý bằng một version mới theo quy trình; tránh ghi đè âm thầm release đã được tiêu thụ.

### 14.2. Rerun cùng commit nhưng binary khác

Ngay cả khi CI rerun dùng cùng source SHA, bytes có thể đổi do timestamp trong JAR/ZIP, dynamic dependencies, base image tag, toolchain, locale hoặc build run ID nhúng vào file. Khác digest **chưa chắc là tấn công** nhưng là dấu hiệu phải điều tra và đánh giá lại trước khi phát hành.

### 14.3. Docker tag đổi đích

Nếu record phê duyệt digest A nhưng CD pull tag ra digest B, cần xác minh tag history/quyền push, platform và manifest/index. Nên pin image bằng digest, bảo vệ nguồn/registry và đưa việc so digest vào CD gate.

## 15. Chính sách giữ chuỗi truy vết liên tục

- Release Maven/npm nên có version bất biến; tách release khỏi snapshot.
- Image production nên dùng manifest/index digest thay vì tag đơn lẻ.
- Chỉ trusted CI được publish; không cấp tài khoản Nexus admin cho job thông thường.
- Git release tag/ref được bảo vệ; CI lưu commit thật sự checkout.
- Mỗi output có digest và record liên kết run + attempt.
- Lưu policy/test evidence, SBOM/attestation nếu được yêu cầu.
- Backup Nexus và release catalog; retention bảo đảm đủ thời gian rollback/audit.
- Xác minh bytes sau publish và trước deployment.

Không nên coi hash, tag, commit hay một ghi chú trong release ticket là bằng chứng đầy đủ nếu đứng riêng lẻ.

## 16. Bài thực hành: truy nguồn một Maven release

**Môi trường:** Git repository lab, Nexus `maven-releases` hosted và `maven-public` group, CI có run ID/attempt và tài khoản publisher giới hạn quyền. Không thử ghi đè artifact production.

### Bài A — Thu thập metadata nguồn

1. Checkout một commit và ghi full SHA.
2. Ghi source URL, ref, trạng thái dirty và submodule commits (nếu có).
3. Ghi CI system, workflow, run ID, attempt và run URL.
4. Ghi version Maven/JDK và input/lockfile cần thiết.
5. Chạy build/test của thư viện lab.

### Bài B — Publish và xác minh

1. Chọn GAV chưa tồn tại, tính hash POM/JAR cuối cùng.
2. Publish vào đúng hosted `maven-releases`.
3. Truy vấn Nexus Browse/Search hoặc REST Assets API để tìm đúng đường dẫn.
4. Tải lại POM/JAR, tính SHA-256 và đối chiếu record.
5. Đánh dấu record `verified` chỉ khi bytes khớp và bằng chứng đầy đủ.
6. Dùng consumer tải cùng GAV qua `maven-public` và kiểm tra checksum.

### Bài C — Tình huống giả lập

**Tình huống 1:** `run=84271, attempt=1` và `attempt=2` cùng commit nhưng hash khác. Nêu ba nguyên nhân, xác định bản được phát hành theo record và giải thích cách bảo vệ GAV.

**Tình huống 2:** Maven client tải `1.4.0` thành công qua group nhưng digest khác hosted chính. Xác định group member order, cache, quyền và nguồn artifact. Không xóa/overwrite trước khi thu thập bằng chứng.

**Tình huống 3:** Docker tag `billing:1.4.0` được một node resolve thành digest khác record; đề xuất cách pin digest và kiểm chứng CD.

### Tiêu chí PASS

| Tiêu chí | Kết quả cần có |
|---|---|
| Source | Full commit SHA, repository URL, ref |
| Build | CI run ID + attempt, workflow, log URL |
| Output | Hosted repository, artifact path/GAV hoặc image digest |
| Integrity | SHA-256/digest khớp bytes đã publish |
| Policy | Publisher có quyền tối thiểu, release immutable |
| Verification | Consumer tải đúng artifact, build record `verified` |
| Incident | Giải thích được commit/tag/version/digest khác nhau |

## 17. Câu hỏi tự kiểm tra

1. **Commit SHA có đủ định danh JAR?** Không; cần digest bytes và run.
2. **Vì sao cần attempt bên cạnh run ID?** Để phân biệt các lần chạy lại.
3. **Tag Docker có bất biến tuyệt đối không?** Không; dùng digest và policy bảo vệ.
4. **SCM tag trong POM có là chữ ký không?** Không, chỉ là metadata khai báo.
5. **Nexus Tagging gắn vào component hay asset?** Component; tính năng theo license.
6. **SBOM có thay thế provenance?** Không; mục đích khác nhau.
7. **Cùng commit cho hai checksum khác có nghĩa bị tấn công?** Chưa đủ bằng chứng, cần điều tra input.
8. **Khi nào record ở trạng thái verified?** Sau khi Nexus artifact được đối chiếu digest.
9. **Một CI run có thể tạo nhiều outputs?** Có; ghi digest từng output.
10. **Nếu POM và JAR cùng GAV nhưng POM đổi?** Dependency graph có thể thay đổi; cần kiểm tra cả POM.
11. **Nên đặt release catalog cùng chính sách retention với gì?** Artifact, audit và rollback requirements.
12. **Từ production tìm source bắt đầu ở đâu?** Reference + digest thực tế đang chạy, sau đó tra record → run → commit.

## Tài liệu tham khảo

- [Sonatype – Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html): component/asset cho các format.
- [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html) và [Search API](https://help.sonatype.com/en/search-api.html): tìm component, asset, phân trang.
- [Sonatype – Tagging](https://help.sonatype.com/en/tagging.html) và [Automation](https://help.sonatype.com/en/automation.html): gắn tag cho component theo entitlement.
- [Apache Maven – SCM URLs](https://maven.apache.org/pom-scm-urls.html): thông tin SCM trong POM.
- [OCI – Image Annotations](https://specs.opencontainers.org/image-spec/annotations/): source, revision, version, created.
- [SLSA – Build Provenance](https://slsa.dev/spec/v1.2/build-provenance): mô hình buildDefinition, runDetails và subject digest.
- [GitHub – Re-running workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs): SHA/ref và rerun.
- [npm – Provenance](https://docs.npmjs.com/generating-provenance-statements/) và [Trusted publishing](https://docs.npmjs.com/trusted-publishers/): phạm vi registry hỗ trợ.

*Hostname, tọa độ Maven, CI run, commit và chuỗi checksum trong bài đều là ví dụ. Phải đối chiếu với phiên bản Nexus, edition/license, registry, CI và chính sách bảo mật/lưu giữ của tổ chức.*
