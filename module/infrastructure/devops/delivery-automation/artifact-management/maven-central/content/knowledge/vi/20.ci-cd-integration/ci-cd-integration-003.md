# Kiểm tra tương ứng giữa tag, version và commit nguồn

Một release Maven Central cần truy vết được artifact đã phát hành về đúng source revision đã review. Ba thông tin phải khớp nhau là **Git tag**, **version của project/artifact** và **commit mà pipeline thực sự build**. Nếu tag `v1.4.0` trỏ tới commit A nhưng pipeline build nhánh `main` ở commit B, artifact có thể mang version 1.4.0 nhưng nội dung không đến từ source revision được gắn nhãn release.

Một release gate nên xác minh chuỗi liên kết trước khi build và publish:

~~~text
release tag
    |
    v
tag object resolves to commit SHA
    |
    v
CI checks out exactly that commit
    |
    v
Maven/Gradle project version matches tag version
    |
    v
published GAV and release metadata record the same version + commit
~~~

Bài học thuộc chương **Tích hợp CI/CD** trong quy trình phân phối thư viện JVM lên Maven Central. Nội dung hướng dẫn cách tạo và bảo vệ tag release, xác minh tag trỏ đúng commit, đối chiếu version Maven/Gradle, xử lý multi-module build và lưu metadata để người dùng có thể lần ngược artifact về source code.

Sau bài học, bạn có thể:

- Giải thích vai trò của tag, commit SHA, project version và GAV trong một release.
- Phân biệt annotated tag, lightweight tag và signed tag.
- Xác minh tag tồn tại, trỏ tới đúng commit đang checkout và thuộc nhánh release được phép.
- Chuẩn hóa quy ước tag như `v1.4.0` thành artifact version `1.4.0`.
- Kiểm tra version hiệu lực trong Maven và Gradle trước khi đóng gói.
- Thiết lập GitHub Actions hoặc CI tương đương để chỉ build từ tag đã xác minh.
- Ghi lại tag, commit, version và GAV trong release record.

## 1. Bốn định danh cần được liên kết

Các thông tin dưới đây trả lời những câu hỏi khác nhau:

| Thông tin | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Git tag | Release được đặt tên là gì? | `v1.4.0` |
| Commit SHA | Chính xác source code nào được build? | `a4f8c9...` (đầy đủ 40 ký tự) |
| Project version | Build tool đang tạo version nào? | `1.4.0` |
| GAV | Artifact nào sẽ được consumer resolve? | `com.acme.codec:codec-core:1.4.0` |

Git tag là một ref có tên trong repository. Tag có thể trỏ tới commit trực tiếp hoặc tới một tag object (annotated tag) rồi mới tới commit. Commit SHA xác định nội dung cây source và lịch sử tại thời điểm đó.

Project version được Maven hoặc Gradle dùng để đặt version của artifact. Khi publish lên Maven Central, version đó trở thành phần thứ ba của GAV. Tên tag thường có tiền tố `v` để dễ đọc; tiền tố này không nhất thiết xuất hiện trong Maven version.

Ví dụ quy ước:

~~~text
Git tag:        v1.4.0
Tag commit:     a4f8c9d...
Maven version:  1.4.0
Gradle version: 1.4.0
GAV:            com.acme.codec:codec-core:1.4.0
~~~

Nếu repository dùng quy ước khác như `release-1.4.0`, hãy định nghĩa phép ánh xạ rõ ràng. Không xóa tiền tố theo cách phỏng đoán hoặc lấy version từ tên nhánh.

## 2. Annotated tag và signed tag cho release

Git hỗ trợ hai loại tag phổ biến:

- **Lightweight tag:** chỉ là ref trỏ tới một object, thường là commit.
- **Annotated tag:** có tag object riêng, lưu tagger, thời điểm tạo, thông điệp và object được gắn nhãn.
- **Signed annotated tag:** annotated tag có chữ ký mật mã để người nhận xác minh người ký và tính toàn vẹn của tag object.

Git khuyến nghị annotated tag cho release; lightweight tag phù hợp hơn với nhãn tạm thời hoặc riêng tư. Một signed tag có thể được kiểm tra bằng `git verify-tag` khi môi trường build có keyring và trust policy phù hợp.

Tạo annotated tag:

~~~bash
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

Tạo signed tag:

~~~bash
git tag -s v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

Xác minh chữ ký:

~~~bash
git verify-tag v1.4.0
~~~

Signed Git tag và chữ ký GPG/PGP của artifact là hai cơ chế khác nhau:

| Cơ chế | Bảo vệ đối tượng nào? | Mục đích |
| --- | --- | --- |
| Signed Git tag | Tag object và thông tin gắn tag | Xác minh tag do người giữ khóa tin cậy tạo |
| GPG/PGP artifact signature | POM, JAR, sources/Javadoc và file phát hành | Cho consumer kiểm tra chữ ký của artifact |

Một tag có chữ ký hợp lệ không tự chứng minh JAR đã publish được ký đúng. Ngược lại, JAR có chữ ký hợp lệ cũng không chứng minh pipeline đã build từ tag được phê duyệt.

Tài liệu: [Git — git-tag](https://git-scm.com/docs/git-tag).

## 3. Quy tắc bất biến cho release tag

Một tag release đại diện cho một version đã được phát hành hoặc chuẩn bị phát hành. Không di chuyển tag đã dùng sang commit khác để thay nội dung release.

Git cho phép force-update tag bằng `git tag -f` hoặc `git push --force`. Khả năng kỹ thuật đó không nên trở thành quy trình sửa release. Hãy bảo vệ pattern tag release bằng repository ruleset hoặc branch/tag protection của nền tảng Git.

Quy tắc nên áp dụng:

- Chỉ release manager hoặc workflow được cấp quyền mới được tạo tag release.
- Yêu cầu tag theo quy ước version đã thống nhất.
- Ưu tiên annotated tag; yêu cầu signed tag nếu chính sách supply-chain cần xác minh danh tính người tạo.
- Chặn force update và xóa tag release sau khi tạo.
- Không tái sử dụng tên tag cho commit khác.
- Nếu source cần sửa sau khi tag, tạo commit mới và version/tag mới.

Nếu pipeline thất bại trước khi publish, có thể chạy lại build từ chính tag và commit đó sau khi xác định nguyên nhân môi trường. Nếu phải sửa source, tạo release version mới theo chính sách versioning; không di chuyển tag cũ sang commit mới.

GitHub có tài liệu về immutable releases và tag protection trong [Using immutable releases and tags](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases) và [Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).

## 4. Xác minh tag thực sự trỏ tới commit đang build

Đừng chỉ kiểm tra tên tag có tồn tại. Hãy resolve tag về commit SHA rồi so sánh với `HEAD` của workspace.

Ví dụ Bash:

~~~bash
set -euo pipefail

RELEASE_TAG="${RELEASE_TAG:?RELEASE_TAG is required}"
TAG_REF="refs/tags/${RELEASE_TAG}"

git show-ref --verify --quiet "$TAG_REF"

TAG_COMMIT="$(git rev-parse "${TAG_REF}^{commit}")"
HEAD_COMMIT="$(git rev-parse HEAD)"

if [ "$TAG_COMMIT" != "$HEAD_COMMIT" ]; then
  printf 'Tag %s points to %s, but checkout is %s\n' \
    "$RELEASE_TAG" "$TAG_COMMIT" "$HEAD_COMMIT" >&2
  exit 1
fi

printf 'Verified tag %s at commit %s\n' "$RELEASE_TAG" "$TAG_COMMIT"
~~~

Biểu thức `^{commit}` yêu cầu Git peel tag object tới commit cuối cùng. Nó hoạt động với cả annotated tag và lightweight tag. Sau đó, so sánh SHA đầy đủ để xác nhận workspace đang build đúng commit.

### Yêu cầu annotated tag

Nếu release policy yêu cầu annotated tag, kiểm tra object type:

~~~bash
TAG_OBJECT_TYPE="$(git cat-file -t "$TAG_REF")"

if [ "$TAG_OBJECT_TYPE" != "tag" ]; then
  printf 'Release tag must be annotated: %s\n' "$RELEASE_TAG" >&2
  exit 1
fi
~~~

Một lightweight tag sẽ trả object type `commit`, nên bị từ chối bởi kiểm tra này.

### Yêu cầu signed tag

Nếu chính sách yêu cầu chữ ký:

~~~bash
git verify-tag "$RELEASE_TAG"
~~~

Lệnh chỉ thành công khi Git xác minh được chữ ký theo cấu hình trust/keyring của runner. Đưa public key/fingerprint của người phát hành vào trust store được quản lý; không chỉ kiểm tra rằng tag có vẻ chứa chữ ký. Nếu runner không có key tin cậy, bước verify phải thất bại thay vì bỏ qua.

### Kiểm tra workspace sạch

Trước khi build, kiểm tra không có thay đổi tracked hoặc file chưa được theo dõi:

~~~bash
if [ -n "$(git status --porcelain)" ]; then
  printf 'Release workspace is not clean\n' >&2
  git status --short >&2
  exit 1
fi
~~~

Build từ workspace đã bị chỉnh sửa có thể tạo artifact không tương ứng với commit SHA mà tag đại diện. Các file metadata được tạo sau bước kiểm tra cần được quản lý riêng và không làm thay đổi source trước khi đóng gói.

## 5. Đảm bảo tag nằm trên nhánh release được phép

Một tag có thể được tạo từ bất kỳ commit nào trong repository, kể cả commit chưa được merge vào nhánh release chính thức. Nếu quy trình yêu cầu release chỉ từ `main` hoặc `release/*`, hãy kiểm tra ancestry.

Ví dụ kiểm tra tag commit là ancestor của `origin/main`:

~~~bash
RELEASE_BRANCH="main"

git fetch origin \
  "+refs/heads/${RELEASE_BRANCH}:refs/remotes/origin/${RELEASE_BRANCH}"

if ! git merge-base --is-ancestor \
  "$TAG_COMMIT" "refs/remotes/origin/$RELEASE_BRANCH"; then
  printf 'Tag commit is not contained in release branch %s\n' \
    "$RELEASE_BRANCH" >&2
  exit 1
fi
~~~

Nếu tổ chức phát hành từ nhánh maintenance như `release/1.x`, thay tên nhánh bằng giá trị release policy. Không áp dụng cứng `main` cho repository có mô hình release branch khác.

Kiểm tra ancestry cho biết commit đã nằm trong lịch sử nhánh được phép; nó không thay thế review, approval hoặc bảo vệ quyền tạo tag.

## 6. Chuẩn hóa tag version và artifact version

Một repository cần một quy ước ánh xạ tag sang version. Ví dụ:

| Tag | Version đưa vào Maven/Gradle |
| --- | --- |
| `v1.4.0` | `1.4.0` |
| `v1.4.1` | `1.4.1` |
| `v2.0.0-rc.1` | `2.0.0-rc.1` |

Với quy ước `v<version>`, có thể loại bỏ đúng một ký tự `v` ở đầu:

~~~bash
case "$RELEASE_TAG" in
  v*) TAG_VERSION="${RELEASE_TAG#v}" ;;
  *)
    printf 'Expected a release tag beginning with v: %s\n' \
      "$RELEASE_TAG" >&2
    exit 1
    ;;
esac

if [ -z "$TAG_VERSION" ]; then
  printf 'Release version is empty\n' >&2
  exit 1
fi
~~~

Không tự động xóa các chuỗi như `release-`, `v` hoặc prefix khác nếu chưa có quy tắc chính thức. Việc chuẩn hóa phải được định nghĩa một lần và dùng giống nhau trong build, release notes, POM, Gradle publication và release record.

Không bắt buộc mọi dự án phải dùng SemVer, nhưng phải dùng một quy tắc version nhất quán. Nếu tag có suffix như `-rc.1`, cần quyết định rõ đây là pre-release, có được publish lên Central hay chỉ dùng cho thử nghiệm.

## 7. Đối chiếu version hiệu lực của Maven

Maven version có thể được khai báo trực tiếp trong POM hoặc thông qua CI-friendly properties như `${revision}` và `${changelist}`. Vì vậy, không nên chỉ đọc dòng <version> trong file POM rồi kết luận version artifact.

Dùng Maven Help Plugin để lấy `project.version` đã được Maven evaluate:

~~~bash
PROJECT_VERSION="$(
  mvn -B -q \
    org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
    -Dexpression=project.version \
    -DforceStdout
)"
~~~

Nếu project sử dụng CI-friendly versions, truyền property release vào Maven. Ví dụ POM:

~~~xml
<version>${revision}${changelist}</version>

<properties>
    <revision>1.4.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
~~~

Trong release gate, truyền version đã chuẩn hóa từ tag vào đúng lệnh lấy version và lưu kết quả vào biến để so sánh:

~~~bash
PROJECT_VERSION="$(
  mvn -B -q \
  -Drevision="$TAG_VERSION" \
  -Dchangelist= \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
  -Dexpression=project.version \
  -DforceStdout
)"
~~~

Maven sẽ evaluate version thành `1.4.0` nếu tag version là `v1.4.0`. Sau khi lấy version, so sánh chính xác:

~~~bash
if [ "$PROJECT_VERSION" != "$TAG_VERSION" ]; then
  printf 'Tag version %s does not match Maven project version %s\n' \
    "$TAG_VERSION" "$PROJECT_VERSION" >&2
  exit 1
fi
~~~

Apache Maven hỗ trợ các CI-friendly placeholders `${revision}`, `${sha1}` và `${changelist}`. Với multi-module build, dependency giữa các module nên dùng `${project.version}` theo hướng dẫn Maven; khi install/deploy CI-friendly versions, cần xử lý POM đã flatten để consumer nhận version cụ thể.

Tài liệu: [Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html) và [Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html).

## 8. Đối chiếu version hiệu lực của Gradle

Gradle sử dụng thuộc tính `Project.version` để xác định version của publication. Một cách phổ biến là nhận release version qua Gradle project property.

Ví dụ trong `build.gradle.kts`:

~~~kotlin
version = providers.gradleProperty("releaseVersion")
    .orElse("0.0.0-SNAPSHOT")
    .get()

tasks.register("printReleaseVersion") {
    doLast {
        println(project.version.toString())
    }
}
~~~

Ở local development, project dùng fallback `0.0.0-SNAPSHOT`. Trong CI release, truyền version đã chuẩn hóa từ tag:

~~~bash
PROJECT_VERSION="$(
  ./gradlew -PreleaseVersion="$TAG_VERSION" -q printReleaseVersion
)"
~~~

Sau đó so sánh:

~~~bash
if [ "$PROJECT_VERSION" != "$TAG_VERSION" ]; then
  printf 'Tag version %s does not match Gradle project version %s\n' \
    "$TAG_VERSION" "$PROJECT_VERSION" >&2
  exit 1
fi
~~~

Gradle `providers.gradleProperty()` có thể lấy giá trị từ command-line `-P`, system properties, biến môi trường `ORG_GRADLE_PROJECT_` và các file `gradle.properties`. Cách dùng Provider API giúp version được lấy từ build environment theo một nguồn rõ ràng.

Với Groovy DSL, cấu hình tương đương:

~~~groovy
version = providers.gradleProperty('releaseVersion')
    .orElse('0.0.0-SNAPSHOT')
    .get()

tasks.register('printReleaseVersion') {
    doLast {
        println project.version
    }
}
~~~

Tài liệu: [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) và [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html).

## 9. Multi-module build cần xác minh từng component

Một tag repository có thể tạo ra nhiều GAV. Nếu các module phát hành chung một version, cần xác nhận tất cả publication dùng cùng version đã chuẩn hóa. Nếu mỗi module có version riêng, release manifest phải ánh xạ từng GAV tới version tương ứng.

Ví dụ một Maven reactor:

~~~text
codec-suite
├── codec-api       com.acme.codec:codec-api:1.4.0
├── codec-core      com.acme.codec:codec-core:1.4.0
├── codec-jackson   com.acme.codec:codec-jackson:1.4.0
└── codec-bom       com.acme.codec:codec-bom:1.4.0
~~~

Đối với Maven, lấy effective `project.version` từ từng module publishable hoặc kiểm tra effective POM của từng GAV. Không chỉ kiểm tra root aggregator nếu child module có thể override version.

Đối với Gradle, có thể tạo task in release coordinates của các project:

~~~kotlin
tasks.register("printReleaseCoordinates") {
    doLast {
        allprojects
            .sortedBy { it.path }
            .forEach { target ->
                println(
                    "${target.path}|${target.group}|${target.name}|${target.version}"
                )
            }
    }
}
~~~

Chạy:

~~~bash
./gradlew -PreleaseVersion="$TAG_VERSION" -q printReleaseCoordinates
~~~

Đối chiếu từng module publishable với release manifest. Nếu module không thuộc release train, ghi rõ lý do loại khỏi publication. Không giả định mọi project trong build đều là artifact công khai.

Nếu dự án dùng version độc lập cho module, manifest nên có một dòng cho mỗi component:

~~~text
module       groupId             artifactId       version
codec-api    com.acme.codec      codec-api        1.4.0
codec-core   com.acme.codec      codec-core       1.4.0
codec-tools  com.acme.codec      codec-tools      2.3.1
codec-bom    com.acme.codec      codec-bom        1.4.0
~~~

Tag có thể đại diện một đợt phát hành gồm nhiều version. Trong trường hợp đó, không bắt buộc mọi artifact version đều bằng chuỗi tag; nhưng quan hệ giữa tag, commit và từng GAV phải được khai báo rõ, review và lưu lại.

## 10. GitHub Actions: chỉ build từ tag đã xác minh

GitHub Actions có thể chạy workflow khi push tag. Khi cần kiểm tra ancestry hoặc signed tag, checkout phải có đủ tag và lịch sử Git; `actions/checkout` mặc định chỉ lấy một commit, nên đặt `fetch-depth: 0` để fetch toàn bộ history và tags.

Ví dụ workflow tập trung vào bước xác minh source identity:

~~~yaml
name: Verify release source

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify-release:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout tagged source
        uses: actions/checkout@v7
        with:
          fetch-depth: 0

      - name: Verify tag and commit
        shell: bash
        env:
          RELEASE_TAG: ${{ github.ref_name }}
        run: |
          set -euo pipefail

          TAG_REF="refs/tags/${RELEASE_TAG}"
          git show-ref --verify --quiet "$TAG_REF"

          TAG_COMMIT="$(git rev-parse "${TAG_REF}^{commit}")"
          HEAD_COMMIT="$(git rev-parse HEAD)"

          test "$TAG_COMMIT" = "$HEAD_COMMIT"

          test "$(git cat-file -t "$TAG_REF")" = "tag"
          git verify-tag "$RELEASE_TAG"

          TAG_VERSION="${RELEASE_TAG#v}"
          test -n "$TAG_VERSION"

          printf "tag=%s\n" "$RELEASE_TAG"
          printf "commit=%s\n" "$TAG_COMMIT"
          printf "version=%s\n" "$TAG_VERSION"
~~~

Ví dụ yêu cầu annotated tag và chữ ký hợp lệ. Nếu tổ chức chưa yêu cầu signed tag, bỏ `git verify-tag` và quyết định riêng có bắt buộc annotated tag hay không. Khi yêu cầu signed tag, runner phải được provision public key/fingerprint tin cậy trước khi chạy.

Trong workflow phát hành thực tế, thêm bước đối chiếu Maven/Gradle version sau bước xác minh tag. Chỉ cấp Central user token và khóa ký cho job sau khi các kiểm tra source/version đã đạt và job đang chạy từ tag được bảo vệ.

GitHub mô tả `GITHUB_REF` và `GITHUB_SHA` theo từng event trong [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows). Dù workflow cung cấp các biến này, vẫn nên resolve tag bằng Git và so sánh với `HEAD` để kiểm tra object thực sự được build.

Tài liệu checkout: [actions/checkout](https://github.com/actions/checkout).

## 11. Build từ tag đã xác minh, không build từ branch tip

Sau khi xác minh tag, pipeline phải build chính commit đó. Với GitHub Actions, checkout event tag thường đã đặt HEAD ở commit được gắn tag; bước so sánh SHA chứng minh điều đó.

Trong CI tổng quát, có thể checkout detached HEAD từ tag commit:

~~~bash
git checkout --detach "$TAG_COMMIT"

CHECKED_OUT_COMMIT="$(git rev-parse HEAD)"
test "$CHECKED_OUT_COMMIT" = "$TAG_COMMIT"
~~~

Detached HEAD phù hợp với release build vì không phụ thuộc branch tip có thể thay đổi khi workflow đang chạy.

Không dùng các cách sau làm nguồn version hoặc source identity duy nhất:

- Build branch `main` sau khi nhận sự kiện tag.
- Dùng `git describe --tags` mà không kiểm tra tag có khớp chính xác HEAD hay không; lệnh có thể trả tag gần nhất dù commit có thêm thay đổi.
- Dùng short SHA làm bằng chứng duy nhất; lưu full commit SHA.
- Dùng version lấy từ workflow input mà không đối chiếu với tag và effective project version.

Có thể dùng `git describe --tags --exact-match HEAD` như một kiểm tra bổ sung để xác nhận HEAD có tag khớp chính xác, nhưng vẫn cần kiểm tra tag ref và commit SHA.

## 12. Ghi release metadata để truy vết artifact

Sau khi tag, commit và version đã khớp, tạo một release record. Record có thể được lưu như build artifact hoặc đính kèm cùng deployment metadata.

Ví dụ `release-metadata.txt`:

~~~text
releaseTag=v1.4.0
sourceCommit=a4f8c9d3a6e2...
projectVersion=1.4.0
groupId=com.acme.codec
artifactId=codec-core
buildRun=release-1842
sourceBranch=main
~~~

Với multi-module, ghi một dòng cho mỗi GAV hoặc lưu một manifest JSON/CSV có cấu trúc. Ghi đầy đủ commit SHA, không chỉ short SHA. Có thể bổ sung:

- Repository URL và source revision.
- Tagger/release actor và kết quả verify-tag.
- Build tool version, JDK version và runner image.
- Dependency lock/verification metadata.
- SHA-256 của JAR, POM, sources/Javadoc và bundle.
- Central deployment ID và trạng thái publish.

Không đưa token, private key, passphrase hoặc Authorization header vào release record. Metadata này giúp đối chiếu artifact đã publish với tag và commit trong Git khi cần điều tra hoặc tái lập build.

Lưu ý: tag, commit và project version khớp nhau là điều kiện truy vết quan trọng nhưng chưa đủ để bảo đảm build bit-for-bit reproducible. Dependency có thể thay đổi, toolchain có thể khác và thời gian build có thể tác động vào archive. Dùng version dependency cụ thể, locking/verification phù hợp và reproducible-build settings để kiểm soát thêm các yếu tố đó.

## 13. Release gate tổng hợp cho Maven và Gradle

Một release pipeline có thể chia thành các cổng theo thứ tự:

| Cổng | Kiểm tra | Điều kiện qua |
| --- | --- | --- |
| 1. Tag policy | Tag có đúng pattern, là annotated/signed theo policy và không bị thay thế | Tag hợp lệ và thuộc quyền release |
| 2. Source identity | Tag resolve về commit và commit bằng HEAD | SHA đầy đủ khớp |
| 3. Branch policy | Commit nằm trên release branch được phép | Ancestry check thành công |
| 4. Workspace | Không có thay đổi chưa commit | `git status --porcelain` rỗng |
| 5. Version mapping | Version hiệu lực Maven/Gradle khớp version chuẩn hóa từ tag | Chuỗi version khớp chính xác |
| 6. Multi-module coordinates | Mọi GAV publishable khớp manifest | Không có module sai version |
| 7. Build/test | Test và kiểm tra dependency/provenance đạt | CI checks thành công |
| 8. Publish | Đóng bundle, ký artifact, upload Central | Chỉ publish sau các cổng trước |

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Push release tag"] --> B["Fetch tags và Git history"]
    B --> C["Resolve tag object về commit SHA"]
    C --> D{"Tag SHA = checkout HEAD?"}
    D -->|Không| X["Fail: sai source revision"]
    D -->|Có| E["Kiểm tra annotated/signed tag và branch policy"]
    E --> F{"Tag policy đạt?"}
    F -->|Không| X
    F -->|Có| G["Chuẩn hóa tag thành project version"]
    G --> H["Đọc effective Maven/Gradle version"]
    H --> I{"Version khớp?"}
    I -->|Không| Y["Fail: version mismatch"]
    I -->|Có| J["Kiểm tra GAV từng module"]
    J --> K["Build, test và tạo release metadata"]
    K --> L["Ký artifact, tạo bundle và publish"]
~~~

Không cấp publishing credentials trước khi các cổng source identity và version mapping hoàn tất. Như vậy, lỗi tag/version sẽ dừng pipeline trước khi job có quyền upload artifact.

## 14. Các tình huống mismatch và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tag là `v1.4.0` nhưng Maven version là `1.4.1` | POM/property chưa được cập nhật hoặc workflow truyền nhầm revision | Dừng release, sửa version mapping và tạo tag đúng cho commit đã review |
| Tag resolve về SHA khác HEAD | Checkout nhầm branch/ref hoặc tag đã bị di chuyển | Dừng build; fetch lại ref và xác minh tag policy |
| Tag là lightweight nhưng policy yêu cầu annotated | Tag được tạo bằng `git tag` không có `-a` | Tạo tag release hợp lệ theo quy trình; không âm thầm bỏ kiểm tra |
| Signed tag không verify được | Runner thiếu public key, key không được tin cậy hoặc chữ ký sai | Cập nhật trust store hoặc điều tra tag; không bỏ qua lỗi verify |
| Tag commit không nằm trên release branch | Tag tạo từ commit chưa được merge hoặc sai nhánh | Chọn commit đã được duyệt trên nhánh được phép |
| Root Maven version khớp nhưng child module sai | Module override version riêng | Kiểm tra effective POM của từng module và đối chiếu manifest |
| Gradle root version khớp nhưng subproject sai | Subproject đặt version độc lập | In và kiểm tra version của từng project publishable |
| Tag đúng nhưng artifact không tái lập | Dependency/toolchain hoặc build environment thay đổi | Pin dependency/toolchain, locking/verification và lưu build metadata |
| Release đã publish nhưng phát hiện sai commit | Tag/version/commit gate bị bỏ qua hoặc dữ liệu release bị sửa | Không ghi đè GAV đã phát hành; điều tra provenance và phát hành version sửa mới |

Nếu version hoặc commit sai, dừng pipeline trước publish. Không sửa file POM hoặc build script trong workspace CI để làm cho chuỗi version “trông có vẻ khớp” mà không tạo commit/tag đã review. Artifact phải được build từ source revision mà tag đại diện.

## 15. Bài thực hành: xác minh tag và GAV

Giả sử repository `codec-suite` có quy ước:

~~~text
Tag:       v1.4.0
Version:   1.4.0
Commit:    commit được duyệt trên main
GAV:       com.acme.codec:codec-core:1.4.0
~~~

Thực hành:

1. Tạo một commit release candidate trên nhánh `main` và bảo đảm CI test đã đạt.
2. Tạo annotated tag `v1.4.0` trên đúng commit.
3. Lấy tag commit bằng `git rev-parse "refs/tags/v1.4.0^{commit}"`.
4. Checkout tag ở detached HEAD và xác nhận `git rev-parse HEAD` khớp.
5. Kiểm tra object type bằng `git cat-file -t refs/tags/v1.4.0`.
6. Nếu dùng signed tag, chạy `git verify-tag v1.4.0`.
7. Chuẩn hóa tag thành version `1.4.0`.
8. Lấy Maven `project.version` hoặc Gradle `project.version` trong CI và so sánh.
9. Với multi-module, lập danh sách GAV của tất cả module publishable và kiểm tra từng version.
10. Tạo `release-metadata.txt` chứa tag, full commit SHA, project version và GAV.
11. Thử thay POM thành `1.4.1` trong một nhánh thực hành; xác nhận release gate từ chối tag `v1.4.0`.
12. Chỉ sau khi các kiểm tra đạt mới đưa bước build/sign/upload vào release pipeline.

Không cần publish artifact thật để hoàn thành bài tập. Mục tiêu là chứng minh pipeline dừng được khi tag, commit hoặc version không khớp.

### Câu hỏi tự kiểm tra

1. Git tag và commit SHA trả lời hai câu hỏi khác nhau nào?
2. Vì sao annotated tag phù hợp với release hơn lightweight tag?
3. Signed Git tag khác GPG signature của JAR như thế nào?
4. `^{commit}` trong `git rev-parse` có tác dụng gì?
5. Vì sao phải so sánh tag commit với `HEAD`?
6. Khi tag `v1.4.0` nhưng project version là `1.4.1`, pipeline cần xử lý thế nào?
7. Maven CI-friendly versions cho phép truyền release version qua property nào?
8. Vì sao multi-module build phải kiểm tra từng GAV publishable?
9. `fetch-depth: 0` trong GitHub Actions hỗ trợ việc xác minh nào?
10. Vì sao không được di chuyển tag đã dùng sang commit mới để sửa release?

## 16. Checklist trước khi publish Maven Central

- [ ] Tag theo đúng naming convention và version policy của dự án.
- [ ] Tag là annotated tag; signed tag được xác minh nếu policy yêu cầu.
- [ ] Tag ref được resolve thành commit SHA đầy đủ.
- [ ] Tag commit SHA khớp với HEAD đang build.
- [ ] Commit thuộc nhánh release được phép.
- [ ] Workspace sạch trước khi build.
- [ ] Tag version được chuẩn hóa theo một quy tắc duy nhất.
- [ ] Maven effective `project.version` khớp version từ tag.
- [ ] Gradle `project.version` khớp version từ tag.
- [ ] Mọi module publishable có GAV khớp release manifest.
- [ ] Pipeline checkout tag/commit cụ thể, không build branch tip.
- [ ] GitHub Actions fetch đủ tags/history khi cần kiểm tra ancestry/signature.
- [ ] Release metadata lưu tag, full commit SHA, version, GAV và build run.
- [ ] Dependency/toolchain được quản lý để tăng khả năng tái lập.
- [ ] Publishing secrets chỉ được cấp sau khi source/version gates đạt.
- [ ] Tag release được bảo vệ khỏi force update và deletion.
- [ ] Không tái sử dụng tag hoặc GAV đã phát hành cho source khác.

## Tài liệu tham khảo chính thức

- [Git — git-tag](https://git-scm.com/docs/git-tag): annotated, signed và lightweight tag; verify tag.
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse): resolve ref/tag về commit object.
- [Git — git-merge-base](https://git-scm.com/docs/git-merge-base): kiểm tra quan hệ ancestry giữa commit và nhánh.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows): tag push event, GITHUB_REF và GITHUB_SHA.
- [GitHub — actions/checkout](https://github.com/actions/checkout): checkout ref/SHA và fetch-depth để lấy lịch sử/tag.
- [GitHub — Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases): bảo vệ tag và release asset khỏi thay đổi.
- [Apache Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html): sử dụng revision/changelist trong POM và multi-module build.
- [Apache Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): lấy giá trị expression project.version cho script.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): truyền project property qua -P, system property và environment variable.
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html): truy cập group, name và version trong Project.

