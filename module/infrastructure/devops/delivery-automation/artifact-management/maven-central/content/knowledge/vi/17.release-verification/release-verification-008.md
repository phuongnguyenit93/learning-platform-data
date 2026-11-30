# Liên kết phiên bản với commit, tag và ghi chú phát hành

Khi một thư viện JVM được phát hành lên Maven Central, người dùng nhìn thấy tọa độ GAV như `org.acme.libs:vector-core:1.2.0`. Họ cần biết phiên bản đó được tạo từ mã nguồn nào, commit nào đã được duyệt, tag nào đánh dấu source release và thay đổi nào được công bố trong release notes. Nếu những liên kết này không rõ ràng, nhóm bảo trì khó điều tra lỗi và người dùng khó xác minh binary đang sử dụng có đúng với source được công bố hay không.

Trong chương **Kiểm chứng phát hành** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này hướng dẫn liên kết GAV/version với Git commit, release tag và ghi chú phát hành. Quy trình bao gồm tạo tag có thể kiểm chứng, bảo vệ tag, chạy CI từ đúng commit, ghi nhận nguồn build, tạo release notes và đối chiếu artifact đã công bố với đầu ra build. Mục tiêu là để mỗi bản phát hành có một chuỗi tham chiếu rõ ràng từ tọa độ Maven tới source và kết quả build.

## 1. Chuỗi liên kết cần có cho một release

~~~text
Maven coordinates (GAV)
        |
        v
Release version 1.2.0
        |
        v
Git tag v1.2.0
        |
        v
Git commit SHA
        |
        v
CI workflow + build inputs
        |
        v
Published JAR / POM / sources / Javadoc
        |
        +----> SHA-256 digest + PGP signature
        |
        +----> Release notes + changelog
        |
        +----> Build provenance / attestation (nếu có)
~~~

| Thành phần | Câu hỏi được trả lời |
| --- | --- |
| GAV | Người dùng yêu cầu chính xác artifact và version nào? |
| Git tag | Nhóm đánh dấu source release bằng tên nào? |
| Commit SHA | Tag trỏ chính xác tới trạng thái source nào? |
| CI run | Workflow nào đã build source đó, dùng toolchain và tham số nào? |
| Artifact digest | File đã build hoặc tải về có đúng từng byte theo digest đã ghi không? |
| PGP signature | File có khớp với khóa ký được tin cậy của publisher không? |
| Release notes | Bản phát hành thay đổi điều gì và người dùng cần lưu ý gì? |
| Provenance/attestation | Có bằng chứng có chữ ký về repository, commit và workflow đã tạo artifact không? |

Không có một trường đơn lẻ nào thay thế toàn bộ chuỗi này. Ví dụ `scm.tag` trong POM là tham chiếu hữu ích, nhưng không chứng minh JAR đã được build từ commit mà tag đang trỏ tới. Chữ ký PGP xác minh artifact bằng khóa ký, nhưng tự nó không cho biết source commit. Release notes mô tả thay đổi, nhưng không phải bằng chứng mật mã về nguồn tạo binary.

## 2. Quy ước ánh xạ GAV sang Git tag

Trước khi tạo tag, nhóm cần thống nhất cách đặt tên tag. Ví dụ:

| Kiểu dự án | GAV | Tag |
| --- | --- | --- |
| Repository phát hành một version chung | `com.acme.libs:vector-core:1.2.0` | `v1.2.0` |
| Multi-module có version riêng từng module | `com.acme.libs:vector-core:1.2.0` | `vector-core-1.2.0` |
| Module adapter version riêng | `com.acme.libs:vector-adapter:2.0.0` | `vector-adapter-2.0.0` |

Tên tag không bị Maven áp đặt. Điều quan trọng là quy ước nhất quán, duy nhất trong repository và có thể tra cứu ngược từ version. Nếu repository có nhiều artifact cùng version và được phát hành từ cùng commit, một tag chung như `v1.2.0` có thể phù hợp. Nếu các module có chu kỳ release độc lập, tag nên chỉ rõ module và version.

Không tự thêm tiền tố `v` vào GAV. Tag `v1.2.0` có thể tương ứng với Maven version `1.2.0`; đây là hai chuỗi thuộc hai hệ thống khác nhau. POM phải ghi đúng Maven version, còn `scm.tag` ghi đúng tên Git tag.

Nên duy trì release mapping gồm groupId, artifactId, Maven version, Git tag, commit SHA đầy đủ, CI run URL và release notes URL. Không rút gọn SHA thành một chuỗi quá ngắn khi lưu hồ sơ audit.

## 3. Kiểm tra source trước khi gắn tag

Tag phải trỏ tới commit chứa source đã được review và chấp thuận cho release. Trước khi tạo tag:

~~~bash
git status --short
git fetch origin --prune
git fetch origin --tags
git switch main
git pull --ff-only origin main
git log -1 --oneline --decorate
git rev-parse HEAD
~~~

Các lệnh trên giả định nhánh phát hành là `main`; thay bằng nhánh release của tổ chức. Kiểm tra:

- Working tree sạch; không có thay đổi chưa commit hoặc file build tạm bị đưa nhầm vào source.
- Commit release đã được merge qua quy trình review.
- CI checks bắt buộc trên commit đều đạt.
- Dependency lockfiles, build scripts, version và changelog đã được cập nhật.
- POM hoặc Gradle publication dùng đúng GAV dự kiến.
- Release notes phản ánh đúng phạm vi thay đổi giữa tag hiện tại và tag trước.
- Người phát hành đang ở đúng repository và đúng remote.

Không tạo tag từ branch name mà không xác nhận commit cụ thể. Branch có thể tiến thêm commit sau khi bạn kiểm tra; release phải gắn với SHA cố định.

Có thể kiểm tra những commit nằm giữa hai mốc release:

~~~bash
git log --oneline --decorate v1.1.0..HEAD
git diff --stat v1.1.0..HEAD
~~~

Thay `v1.1.0` bằng tag release gần nhất. Lệnh `git log` hỗ trợ soát nội dung thay đổi; nó không tự xác nhận các thay đổi đó đã được mô tả đầy đủ trong release notes.

## 4. Tạo annotated tag hoặc signed tag

Git có hai kiểu tag phổ biến:

- **Lightweight tag:** chỉ là một ref trỏ tới Git object, thường là commit.
- **Annotated tag:** tạo một tag object có tagger, thời gian và message. Đây là kiểu phù hợp cho mốc release.
- **Signed annotated tag:** annotated tag có thêm chữ ký mật mã. Người xác minh cần biết và tin cậy public key/fingerprint của người ký.

Tạo annotated tag:

~~~bash
git tag -a v1.2.0 -m "Release v1.2.0"
~~~

Tạo signed tag khi dự án đã cấu hình signing key:

~~~bash
git tag -s v1.2.0 -m "Release v1.2.0"
~~~

Nếu muốn chỉ định key ID, Git hỗ trợ `-u <key-id>` theo signing backend đang cấu hình. Không tạo lại tag bằng `-f` chỉ để sửa message sau khi tag đã được push; hãy xem tag release đã công bố là mốc cần bảo vệ.

Kiểm tra tag và commit mà tag trỏ tới:

~~~bash
git show --no-patch --format=fuller v1.2.0
git rev-parse "v1.2.0^{commit}"
git cat-file -t v1.2.0
~~~

Với annotated tag, `git cat-file -t v1.2.0` thường trả về `tag`; biểu thức `v1.2.0^{commit}` phân giải tới commit được tag tham chiếu. Ghi lại SHA đầy đủ của commit.

Nếu tag được ký:

~~~bash
git verify-tag v1.2.0
~~~

Kết quả xác minh chữ ký chỉ có giá trị khi fingerprint của khóa ký được đối chiếu với nguồn tin cậy theo chính sách nhóm. Một thông báo `Good signature` không tự xác minh danh tính người ký nếu khóa đó chưa được xác nhận.

**Git signed tag và PGP signature của artifact là hai chữ ký riêng.** Tag signature xác minh Git tag object; artifact signature xác minh byte của JAR/POM. Không coi việc xác minh một loại chữ ký là đã xác minh loại còn lại.

Tài liệu: [Git — git-tag](https://git-scm.com/docs/git-tag).

## 5. Push tag và bảo vệ mốc release

Sau khi kiểm tra local tag:

~~~bash
git push origin v1.2.0
~~~

Sau đó xác nhận remote có tag cùng commit:

~~~bash
git ls-remote --tags origin "v1.2.0"
git fetch origin --tags
git rev-parse "v1.2.0^{commit}"
~~~

`git ls-remote` hiển thị object ID của tag ref và có thể thêm dòng `^{}` cho peeled commit khi remote công bố annotated tag. So sánh commit SHA đã ghi với SHA sau khi fetch về.

Tag Git không tự bất biến. Người có quyền phù hợp vẫn có thể xóa hoặc force-update tag nếu server không bảo vệ. Với repository GitHub, có thể tạo ruleset áp dụng cho pattern tag release, giới hạn ai được tạo/cập nhật/xóa tag và chặn force updates theo chính sách tổ chức. Nếu repository hỗ trợ immutable releases, bật tính năng đó cho release đã công bố và tuân thủ quy trình tạo draft, đính kèm assets rồi publish.

Các kiểm soát nên có:

- Chỉ release automation hoặc nhóm maintainer được tạo tag release.
- Chặn xóa và force update tag đã phát hành.
- Bảo vệ tag pattern như `v*` hoặc pattern tag riêng của module.
- Yêu cầu review và CI status trước khi tạo tag.
- Lưu commit SHA và tag object ID trong release record.
- Nếu tag sai sau khi đã push, dừng pipeline, ghi nhận sự cố và xử lý theo quy trình release; không âm thầm di chuyển tag.

GitHub hướng dẫn quản lý ruleset và tag protection tại [Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository). Quyền và tùy chọn cụ thể tùy loại repository và chính sách của tổ chức.

## 6. CI phải build từ tag, không build từ branch đang thay đổi

Một pipeline release cần lấy source từ tag được yêu cầu và xác nhận tag trỏ đúng commit của event. Không nên build từ `main` sau đó gắn nhãn version của tag cũ; `main` có thể đã tiến thêm commit.

Ví dụ GitHub Actions rút gọn:

~~~yaml
name: Release JVM library

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify-source:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout release source
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Verify tag points to event commit
        shell: bash
        run: |
          set -euo pipefail
          TAG="$GITHUB_REF_NAME"
          test "$GITHUB_REF_TYPE" = "tag"
          TAG_COMMIT="$(git rev-parse "$TAG^{commit}")"
          test "$TAG_COMMIT" = "$GITHUB_SHA"
          git status --short
          git show --no-patch --format=fuller "$TAG"

      - name: Build and verify
        run: ./mvnw -B -ntp clean verify
~~~

Ví dụ này minh họa việc xác nhận source; trong pipeline thật, pin các GitHub Actions theo SHA đã được tổ chức phê duyệt, cấu hình Java/toolchain cụ thể và thêm bước xác minh signed tag nếu dự án yêu cầu. `fetch-depth: 0` giúp checkout có lịch sử và tag cần thiết cho các kiểm tra; nếu checkout strategy khác, phải bảo đảm tag object và commit đều được fetch.

Các điều kiện release:

1. Event là push tag theo pattern release.
2. `GITHUB_REF_NAME` là tag dự kiến.
3. `GITHUB_REF_TYPE` là `tag`.
4. Commit phân giải từ tag bằng `GITHUB_SHA`.
5. Tag signature hợp lệ nếu dự án yêu cầu signed tag.
6. Build dùng wrapper/toolchain đã được pin.
7. Build không tải source từ branch khác hoặc dùng file chưa được commit.
8. Deployment chỉ được tạo sau khi test và preflight đạt.

Với Maven, dùng Maven Wrapper (`./mvnw`) và ghi nhận Java/Maven version. Với Gradle, dùng Gradle Wrapper (`./gradlew`) và ghi nhận JDK/Gradle version. Wrapper giúp cố định phiên bản build tool, nhưng vẫn cần kiểm tra distribution URL/checksum và các plugin/dependency được dùng.

## 7. Gắn tag vào POM SCM metadata

POM nên trỏ tới repository mã nguồn và tag release tương ứng. Ví dụ:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme/vector-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/vector-core.git</developerConnection>
    <url>https://github.com/acme/vector-core</url>
    <tag>v1.2.0</tag>
</scm>
~~~

Nếu Git tag thực tế là `vector-core-1.2.0`, thì phần tử `tag` phải ghi đúng tên đó. Không dùng `HEAD`, `main` hoặc tag gần nhất nếu POM mô tả một release cố định. Giá trị tag là tên Git tag, không phải Maven version nếu hai chuỗi khác nhau.

Có thể bổ sung release notes URL trong tài liệu dự án hoặc trang GitHub Release. POM không có trường chuẩn chuyên biệt bắt buộc để biểu diễn release notes cho mọi công cụ Maven; không tự thêm phần tử XML không chuẩn vào POM. Dùng trang dự án, SCM, changelog hoặc release page để liên kết ghi chú phát hành.

Sau khi tạo POM, kiểm tra POM generated và POM tải từ Maven Central để bảo đảm `scm.tag` không bị bỏ sót hoặc thay bằng giá trị mặc định. Nếu dùng Gradle `maven-publish`, cấu hình `pom.scm.tag` trong publication; nếu dùng Maven, cấu hình `scm.tag` theo release profile hoặc cập nhật POM release theo chính sách dự án.

## 8. Viết release notes có thể truy ngược

Release notes là tài liệu cho người sử dụng và người bảo trì. Nó nên nói rõ phiên bản này thay đổi gì so với bản trước và những việc người dùng cần làm.

Nội dung nên có:

- **Phiên bản và ngày phát hành:** khớp Maven version và tag.
- **Tóm tắt:** một vài câu mô tả mục tiêu release.
- **Tính năng mới:** API, behavior hoặc khả năng mới.
- **Thay đổi không tương thích:** API bị xóa/đổi, behavior thay đổi, yêu cầu migration.
- **Sửa lỗi:** lỗi ảnh hưởng người dùng và điều kiện xảy ra.
- **Dependency/toolchain:** thay đổi dependency quan trọng, JDK tối thiểu, plugin hoặc môi trường build.
- **Cảnh báo:** known issues, deprecation, security advisory nếu có.
- **Liên kết truy vết:** tag, commit, changelog, issue/PR liên quan và tọa độ Maven.
- **Cách nâng cấp:** dependency declaration và hướng dẫn migration khi cần.

Mẫu:

~~~markdown
# Vector Core 1.2.0

Release date: 2026-11-30
Maven coordinates: com.acme.libs:vector-core:1.2.0
Git tag: v1.2.0
Source commit: FULL_COMMIT_SHA

## Highlights
- Added bulk vector normalization API.
- Reduced allocation in matrix multiplication.

## Breaking changes
- Removed deprecated LegacyVector constructor.
- See migration notes before upgrading from 1.x.

## Fixes
- Fixed boundary handling for empty input.
- Corrected overflow behavior in integer conversion.

## Dependencies and runtime
- Minimum JDK: 17.
- Updated the numerical backend dependency.

## Verification
- Build workflow: link to CI run.
- Published artifacts: Maven Central coordinates.
- Checksums/signatures: link to release verification record.

## Changes
- Compare: link to previous tag...v1.2.0
~~~

Thông tin trên chỉ là ví dụ. Không ghi "security fixes" nếu release không có sửa lỗi bảo mật đã xác nhận; không ghi JDK tối thiểu hoặc dependency update nếu chưa kiểm tra build metadata.

GitHub có thể tạo release notes tự động từ merged pull requests, contributors và changelog giữa hai tag. Hãy review nội dung được sinh để bảo đảm chỉ gồm thay đổi thực sự thuộc release; tiêu đề PR hoặc label không luôn mô tả đầy đủ tác động tới người dùng. Xem [GitHub — Automatically generated release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes).

## 9. Tạo GitHub Release từ tag đã tồn tại

Khi tag đã được push và xác minh, tạo release gắn với đúng tag. Với GitHub CLI:

~~~bash
gh release create v1.2.0 \
  --verify-tag \
  --title "Vector Core 1.2.0" \
  --generate-notes
~~~

`--verify-tag` yêu cầu tag đã tồn tại trên remote; lệnh không tự tạo tag từ default branch nếu tag chưa có. Sau khi sinh notes, đọc và chỉnh nội dung để bổ sung breaking changes, migration, dependency/toolchain và link commit/CI cần thiết.

Nếu release notes được quản lý trong file:

~~~bash
gh release create v1.2.0 \
  --verify-tag \
  --title "Vector Core 1.2.0" \
  --notes-file RELEASE_NOTES.md
~~~

Tùy phiên bản GitHub CLI, tên option có thể là `--notes-file`/`-F`; kiểm tra `gh release create --help` trong môi trường thực tế. Không đính kèm một JAR khác với JAR được phát hành lên Central. Nếu GitHub Release có binary assets, ghi digest và kiểm tra nội dung chúng khớp artifact được publish.

Một GitHub Release là trang công bố ghi chú và assets gắn với tag. Nó không tự chứng minh Maven Central đã nhận cùng binary. Cần liên kết release page với GAV, deployment ID và digest của artifact Central.

## 10. Ghi nhận commit và build inputs trong release record

Ngoài release notes dành cho người dùng, nhóm nên lưu một release record máy đọc được. Ví dụ:

~~~json
{
  "groupId": "com.acme.libs",
  "artifactId": "vector-core",
  "version": "1.2.0",
  "gitTag": "v1.2.0",
  "gitCommit": "FULL_COMMIT_SHA",
  "tagObject": "FULL_TAG_OBJECT_SHA",
  "repository": "https://github.com/acme/vector-core",
  "workflow": ".github/workflows/release.yml",
  "workflowRun": "https://github.com/acme/vector-core/actions/runs/123456789",
  "javaVersion": "17",
  "buildTool": "Maven Wrapper",
  "buildToolVersion": "PINNED_VERSION",
  "artifacts": [
    {
      "file": "vector-core-1.2.0.jar",
      "sha256": "FULL_SHA256_DIGEST"
    },
    {
      "file": "vector-core-1.2.0.pom",
      "sha256": "FULL_SHA256_DIGEST"
    }
  ],
  "releaseNotes": "https://github.com/acme/vector-core/releases/tag/v1.2.0"
}
~~~

Đây là schema minh họa, không phải định dạng chuẩn do Maven Central quy định. Tổ chức có thể lưu JSON trong hệ thống release, CI artifact bất biến hoặc release evidence store. Không đưa token, private key, passphrase hay credential vào record.

Release record cần phân biệt:

- `gitCommit`: commit source mà build phải dùng.
- `tagObject`: object ID của annotated/signed tag; khác với commit SHA mà tag trỏ tới.
- `workflowRun`: lần chạy CI đã tạo artifact.
- `sha256`: digest của từng file được phát hành.
- `releaseNotes`: trang mô tả thay đổi.

Nếu chỉ lưu tên tag mà không lưu commit SHA, việc xác minh sau này khó phát hiện tag đã bị di chuyển. Nếu chỉ lưu commit SHA mà không lưu artifact digest, chưa có bằng chứng binary tải về trùng với binary build.

## 11. Kiểm chứng artifact sau khi publish

Sau khi Central Publisher Portal báo `PUBLISHED`, tải POM và artifact từ Maven Central theo đúng GAV. Ví dụ:

~~~text
https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar
~~~

Có thể dùng `curl` để tải:

~~~bash
curl -fL -o published.pom \
  "https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom"

curl -fL -o published.jar \
  "https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar"
~~~

Tính SHA-256 của artifact build trong CI và artifact vừa tải:

~~~bash
sha256sum build/libs/vector-core-1.2.0.jar
sha256sum published.jar
~~~

Hai digest phải bằng nhau nếu file được publish chính là file build đã ghi nhận. Nếu khác:

1. Xác nhận đang tải đúng groupId/artifactId/version và đúng classifier.
2. Kiểm tra artifact trong bundle có bị thay đổi sau khi tạo digest không.
3. Kiểm tra CI có build lại lần thứ hai, dùng output khác hoặc upload nhầm file không.
4. So sánh deployment record, build logs, artifact storage và SHA-256.
5. Dừng việc tuyên bố release đã được xác minh cho tới khi giải thích được khác biệt.

Maven Central có thể cần thời gian đồng bộ/cache sau khi Portal báo `PUBLISHED`. Nếu URL chưa khả dụng ngay, chờ theo trạng thái đồng bộ và thử lại sau; không tạo một deployment trùng chỉ vì mirror chưa trả file ngay.

Ngoài SHA-256, xác minh PGP signature bằng public key/fingerprint đã tin cậy:

~~~bash
gpg --verify published.jar.asc published.jar
gpg --verify published.pom.asc published.pom
~~~

Nếu signature không hợp lệ hoặc fingerprint không khớp publisher đã xác nhận, dừng việc sử dụng artifact và xử lý như sự cố release. Hash chứng minh nội dung file giống với digest được so sánh; PGP signature cung cấp bằng chứng file được ký bởi khóa tương ứng. Cả hai không tự chứng minh source commit nếu không có liên kết provenance.

## 12. Kiểm chứng build provenance bằng attestation

Một build provenance attestation là bằng chứng có chữ ký liên kết artifact digest với thông tin nguồn và quy trình tạo artifact. Nếu dùng GitHub Actions, GitHub Artifact Attestations có thể ghi nhận repository, organization, workflow, environment, commit SHA và event đã kích hoạt build.

Ví dụ workflow tạo attestation cho JAR:

~~~yaml
name: Release and attest JVM artifact

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - name: Checkout release source
        uses: actions/checkout@v4

      - name: Build
        run: ./mvnw -B -ntp clean verify

      - name: Generate build provenance
        uses: actions/attest@v4
        with:
          subject-path: target/vector-core-1.2.0.jar
~~~

Ví dụ này cần được tích hợp vào workflow release thực tế; pin action theo SHA đã phê duyệt và chỉ cấp quyền `id-token`/`attestations` cho job cần tạo bằng chứng. Attestation cần được tạo cho đúng artifact cuối cùng được phát hành. Nếu build lại hoặc thay đổi JAR sau khi attestation, digest không còn khớp.

Người xác minh có thể dùng GitHub CLI:

~~~bash
gh attestation verify target/vector-core-1.2.0.jar \
  --repo acme/vector-core
~~~

Sau khi verify, kiểm tra thông tin predicate: repository, signer workflow, commit SHA, event và digest subject có khớp release record hay không. Đừng chỉ xem lệnh trả exit code 0 mà bỏ qua chính sách danh tính workflow mong đợi.

Artifact attestation cung cấp liên kết có chữ ký giữa artifact và build context; nó **không bảo đảm artifact an toàn, không có lỗ hổng hoặc được review đầy đủ**. Nhóm vẫn cần đánh giá source, dependency, test và chính sách phát hành. Tính năng, quyền repository và yêu cầu plan của GitHub có thể thay đổi; xem [GitHub — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) và [Establishing provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

## 13. Xử lý khi tag, notes và artifact không khớp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| POM ghi `scm.tag=v1.2.0` nhưng remote không có tag | Quên push tag hoặc sai tên tag | Kiểm tra remote, tạo lại release record đúng sau khi xác nhận source |
| Tag trỏ commit khác với CI SHA | Workflow build từ branch hoặc checkout sai ref | Dừng release, kiểm tra event/ref và rebuild từ tag đã xác minh |
| Tag bị force-update sau release | Ruleset chưa bảo vệ hoặc quyền ghi quá rộng | Ghi nhận incident, kiểm tra tag object/commit cũ và khóa quyền tag |
| Release notes liệt kê PR không có trong release | Chọn sai previous tag hoặc notes generator | So sánh commit range và sửa notes trước khi công bố |
| Release notes nói version khác GAV | Release title/template bị nhập sai | Đối chiếu version POM, artifact path, tag và release page |
| JAR tải từ Central có SHA-256 khác CI | Upload nhầm artifact, build không tái lập hoặc file bị thay đổi | Dừng xác nhận release, truy vết deployment và file bundle |
| Git tag signature hợp lệ nhưng JAR signature lỗi | Tag và artifact dùng chữ ký riêng | Xác minh từng loại chữ ký và fingerprint độc lập |
| Attestation trỏ commit khác tag | Build workflow nhận ref không đúng hoặc attestation gắn nhầm file | Không chấp nhận provenance; kiểm tra workflow, subject digest và commit |
| Tag đúng nhưng POM `scm.tag` là `HEAD` | POM metadata chưa được cập nhật cho release | Sửa cấu hình và phát hành version mới theo chính sách Central |

Nếu một component đã `PUBLISHED`, Maven Central không cho phép sửa hoặc xóa nội dung của version đó. Khi phát hiện POM hoặc binary sai, tạo version mới đã sửa, công bố release notes giải thích vấn đề và hướng dẫn người dùng nâng cấp. Không di chuyển tag để làm cho source trông như đã khớp với binary đã phát hành.

## 14. Quy trình release có thể kiểm chứng

~~~mermaid
flowchart TD
    A["Review và merge source"] --> B["Chốt GAV và release notes"]
    B --> C["Tạo annotated/signed tag"]
    C --> D["Push tag và bảo vệ tag"]
    D --> E["CI checkout tag"]
    E --> F["So sánh tag commit với event SHA"]
    F --> G["Build, test và tạo artifact"]
    G --> H["Ghi SHA-256 và build record"]
    H --> I["Ký artifact và tạo provenance"]
    I --> J["Publish qua Central Portal"]
    J --> K["Xác nhận deployment PUBLISHED"]
    K --> L["Tải artifact và so sánh digest"]
    L --> M["Xác minh chữ ký, POM, tag và release notes"]
    M --> N["Công bố release record"]
~~~

Một release chỉ được đánh dấu **verified** khi các liên kết sau đều có bằng chứng:

- GAV trong POM khớp đường dẫn và version đã duyệt.
- Tag remote tồn tại, đúng quy ước và trỏ tới commit release.
- CI build từ chính commit đó.
- Release notes khớp commit range giữa hai tag.
- Digest artifact tải từ Central khớp digest của file build đã lưu.
- PGP signature hợp lệ theo fingerprint đã tin cậy.
- Provenance/attestation (nếu tổ chức yêu cầu) chỉ tới đúng repository, workflow, commit và artifact digest.
- Release record lưu các ID/link cần thiết để người khác lặp lại việc kiểm chứng.

## 15. Checklist trước và sau phát hành

**Trước khi tạo tag**

- [ ] GAV và Maven version đã được chốt.
- [ ] Release branch/commit đã qua review và CI checks.
- [ ] Working tree sạch.
- [ ] Quy ước tag đã rõ và không trùng tag cũ.
- [ ] Release notes đã được review so với previous tag.
- [ ] POM/Gradle publication có SCM tag đúng dự kiến.

**Khi tạo tag và build**

- [ ] Dùng annotated tag; signed tag nếu chính sách yêu cầu.
- [ ] Xác minh tag signature và fingerprint.
- [ ] Push tag và xác nhận remote tag trỏ đúng commit SHA.
- [ ] Bảo vệ tag khỏi force update/xóa.
- [ ] CI build từ tag và so sánh tag commit với event SHA.
- [ ] Ghi toolchain, workflow run, commit SHA và artifact digest.

**Sau khi publish**

- [ ] Portal báo deployment `PUBLISHED`.
- [ ] POM tải về có GAV và `scm.tag` đúng.
- [ ] Artifact tải về có SHA-256 khớp file build.
- [ ] PGP signature được xác minh với fingerprint tin cậy.
- [ ] Release notes gắn đúng tag và version.
- [ ] Attestation (nếu có) xác nhận đúng workflow, commit và subject digest.
- [ ] Release record được lưu và có thể truy cập cho audit/support.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm chuẩn bị phát hành `com.acme.libs:vector-core:1.2.0`. Tag dự kiến là `v1.2.0`. Hãy xây dựng release evidence:

1. Kiểm tra working tree và commit release.
2. Tạo annotated tag hoặc signed tag `v1.2.0` từ commit đã review.
3. Lấy commit SHA mà tag trỏ tới; xác minh chữ ký nếu có.
4. Push tag, fetch lại từ remote và so sánh commit SHA.
5. Cấu hình CI chạy khi tag được push; kiểm tra tag commit bằng event SHA.
6. Cập nhật POM `scm.tag` và tạo release notes từ tag trước.
7. Build artifact, lưu SHA-256, workflow run URL và toolchain.
8. Publish qua Central Publisher Portal; sau khi `PUBLISHED`, tải lại JAR/POM và so sánh digest.
9. Xác minh PGP signature và attestation (nếu đã bật).
10. Tạo release record ghi GAV, tag, commit, digest và release notes URL.

**Câu 1.** Vì sao tag `v1.2.0` không nhất thiết phải giống Maven version `1.2.0`?

**Đáp án:** Git tag là nhãn source do repository quy ước; Maven version là một phần của GAV. Hai giá trị cần được liên kết nhất quán trong release record và POM, nhưng không bắt buộc có cùng chuỗi.

**Câu 2.** Annotated tag khác lightweight tag ở điểm nào?

**Đáp án:** Annotated tag là Git tag object chứa tagger, thời gian và message, có thể được ký. Lightweight tag chỉ là ref trỏ tới object. Annotated/signed tag phù hợp hơn để đánh dấu release.

**Câu 3.** `git verify-tag v1.2.0` thành công có chứng minh JAR trên Central được build từ tag đó không?

**Đáp án:** Không. Nó xác minh chữ ký tag. Cần kiểm tra CI build từ commit mà tag trỏ tới, đối chiếu artifact digest và provenance nếu có.

**Câu 4.** Vì sao CI phải so sánh tag commit với `GITHUB_SHA`?

**Đáp án:** Để phát hiện workflow checkout nhầm branch hoặc commit khác tag. Nếu hai SHA khác nhau, không nên tiếp tục publish dưới version đó.

**Câu 5.** Release notes tự sinh từ GitHub có thể được publish ngay mà không review không?

**Đáp án:** Không nên. Notes tự sinh giúp tổng hợp PR và contributors nhưng có thể thiếu breaking changes, migration hoặc mô tả tác động. Cần review theo commit range và nội dung thay đổi thực tế.

**Câu 6.** SHA-256 khớp có thay thế PGP signature và provenance không?

**Đáp án:** Không. SHA-256 so sánh tính toàn vẹn với một digest đã biết; PGP xác minh file khớp với khóa ký; provenance liên kết artifact với source/workflow. Mỗi loại bằng chứng trả lời một câu hỏi khác nhau.

**Câu 7.** Nếu phát hiện JAR đã `PUBLISHED` có lỗi, có thể force-update tag rồi upload lại cùng GAV không?

**Đáp án:** Không. Maven Central áp dụng chính sách bất biến với component đã công khai. Hãy tạo version mới có bản sửa, cập nhật release notes và hướng dẫn người dùng nâng cấp.

---

## Tài liệu tham khảo chính thức

- [Git — git-tag](https://git-scm.com/docs/git-tag)
- [Git — Signature format and signed tags](https://git-scm.com/docs/signature-format)
- [GitHub — Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
- [GitHub — Automatically generated release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes)
- [GitHub CLI — gh release create](https://cli.github.com/manual/gh_release_create)
- [GitHub — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
- [GitHub — Establishing provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

Tên lệnh, giao diện GitHub và tính năng attestation phụ thuộc phiên bản công cụ, loại repository và chính sách tổ chức. Hãy kiểm tra tài liệu tương ứng với môi trường đang dùng. Các giá trị GAV, tag, SHA và URL trong ví dụ chỉ minh họa, không đại diện cho một release đã được xác minh.

**Nguyên tắc áp dụng:** Mỗi version cần trỏ tới một tag, mỗi tag cần trỏ tới một commit, mỗi artifact cần có digest và chữ ký, còn release notes phải mô tả đúng commit range. Khi CI build từ chính commit đã gắn tag và artifact tải từ Central khớp digest đã lưu, nhóm có bằng chứng rõ ràng để giải thích bản phát hành được tạo từ đâu và gồm những thay đổi nào.

