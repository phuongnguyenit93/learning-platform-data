# Bài tập CI/CD: thiết kế pipeline có phân quyền, chống chạy trùng và đọc lại trạng thái

## 1. Bối cảnh bài thực hành

Bạn đang duy trì thư viện JVM `telemetry-core` với tọa độ Maven:

~~~text
com.example:telemetry-core:1.5.0
~~~

Nhóm muốn phát hành version mới lên Maven Central từ Git tag. Pipeline hiện tại chỉ chạy `mvn deploy` và đánh dấu job xanh khi lệnh kết thúc. Cách làm này có ba rủi ro:

- Pull Request hoặc mã nguồn chưa được review có thể vô tình tiếp cận publishing token.
- Hai workflow chạy đồng thời có thể upload cùng một release nhiều lần.
- Khi runner bị ngắt sau upload hoặc sau lệnh Publish, lần chạy lại không biết deployment đã ở trạng thái nào và có thể lặp thao tác.

Bài thực hành yêu cầu thiết kế pipeline có ba đặc tính:

1. **Phân quyền:** chỉ release từ tag được bảo vệ mới có thể vào job phát hành; publisher token chỉ được cấp cho job có approval.
2. **Chống chạy trùng:** cùng một repository/tag chỉ có một quy trình phát hành đang hoạt động; workflow retry phải tiếp tục deployment cũ.
3. **Đọc lại trạng thái:** trước khi upload hoặc publish, pipeline truy vấn release ledger và Central Publisher API để quyết định bước tiếp theo.

Ví dụ sử dụng GitHub Actions, Maven và Central Publisher API. Nếu dùng GitLab CI, Jenkins hoặc nền tảng khác, giữ nguyên các nguyên tắc phân quyền, khóa đồng thời, ledger bền vững và state reconciliation.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tách CI cho Pull Request khỏi release publishing.
2. Thiết lập protected tag và environment approval.
3. Giới hạn quyền của workflow và lưu Portal token trong environment secret.
4. Dùng concurrency group để tuần tự hóa release.
5. Thiết kế idempotency key và release ledger bền vững.
6. Upload bundle với publishingType USER_MANAGED và lưu deployment ID.
7. Poll state, chỉ Publish khi VALIDATED và resume khi PUBLISHING/PUBLISHED.
8. Xử lý timeout, retry, webhook lặp và kết quả upload không rõ ràng.
9. Kiểm chứng release bằng consumer project độc lập.

## 2. Kết quả cuối cùng và điều kiện đạt

Pipeline hoàn chỉnh phải tạo được một chuỗi bằng chứng:

~~~text
Protected Git tag
       |
       v
Commit SHA + build/test
       |
       v
Deployment bundle + SHA-256
       |
       v
Environment approval
       |
       v
Central upload + deployment ID
       |
       v
Publisher API: VALIDATED
       |
       v
Publish request + state polling
       |
       v
Publisher API: PUBLISHED
       |
       v
Clean Maven consumer verification
       |
       v
RELEASE_SUCCEEDED + release record
~~~

Không đạt nếu pipeline chỉ có BUILD SUCCESS, HTTP 201 sau upload hoặc trạng thái VALIDATED. Các trạng thái đó chưa chứng minh artifact đã công khai và có thể được consumer sử dụng.

## 3. Phân chia vai trò và quyền

Không cấp cùng một quyền cho người viết mã, người duyệt và job phát hành.

| Vai trò | Được phép | Không nên được cấp |
| --- | --- | --- |
| Contributor | Tạo branch, Pull Request, sửa source/POM/test | Central token hoặc quyền Publish |
| CI verifier | Checkout, build, test, tạo bundle, lưu log và checksum | Portal token, GPG private key dùng để release nếu job không ký |
| Release manager | Tạo/đề xuất tag release theo quy trình | Tự phê duyệt release do chính mình khởi tạo nếu policy yêu cầu độc lập |
| Approver | Duyệt job dùng environment `central-publish` | Sửa source hoặc secret trong lúc review release |
| Publisher identity | Upload, xem state và Publish trong namespace được cấp quyền | Quyền quản trị organization/repository không cần thiết |
| Repository administrator | Quản lý ruleset, environment reviewer và secret | Dùng tài khoản cá nhân làm credential CI lâu dài |

Portal user token đại diện cho user đã tạo token. Hãy dùng một publisher identity riêng cho CI, chỉ được cấp quyền namespace cần phát hành. Không dùng token cá nhân của developer trong repository secret dùng chung.

## 4. Tách Pull Request CI khỏi release CI

### Pull Request / branch CI

Pull Request cần kiểm tra chất lượng mã nguồn:

- Compile, unit test và integration test.
- Kiểm tra POM, dependency, license và API compatibility theo policy dự án.
- Tạo thử artifact hoặc bundle nếu cần kiểm tra cấu trúc.
- Không gọi Publisher API.
- Không nhận Portal token hoặc signing secret.

Mã nguồn từ fork hoặc branch chưa tin cậy có thể chạy trong job này mà không có quyền phát hành.

### Release CI

Chỉ chạy khi có Git tag release đã được bảo vệ, ví dụ `v1.5.0`:

- Xác minh tag, commit SHA và Maven version.
- Build/test lại từ đúng commit.
- Tạo bundle và checksum.
- Upload bundle sau khi environment approval được chấp thuận.
- Lưu deployment ID.
- Theo dõi validation, Publish và PUBLISHED.
- Chạy consumer verification và ghi release record.

Không dùng một điều kiện `if` đơn lẻ làm ranh giới bảo mật. Cần kết hợp protected tag/ruleset, quyền workflow tối thiểu, environment protection và secret scope.

## 5. Bảo vệ Git tag release

Trong repository settings, tạo ruleset hoặc tag protection cho pattern release, ví dụ:

~~~text
v*
~~~

Chính sách nên yêu cầu:

- Chỉ release manager hoặc release automation được tạo tag.
- Tag không được force-update hoặc xóa tùy tiện.
- Tag trỏ tới commit đã qua review và CI.
- Commit được dùng để build phải đúng commit của tag.
- Version Maven trong effective POM phải khớp version của tag sau khi bỏ tiền tố `v`.

Ví dụ kiểm tra trong shell:

~~~bash
set -eu

TAG="$GITHUB_REF_NAME"
TAG_COMMIT="$(git rev-parse "$TAG^{commit}")"

if [ "$TAG_COMMIT" != "$GITHUB_SHA" ]; then
  echo "Tag does not point to the workflow commit"
  exit 1
fi

EXPECTED_VERSION="${TAG#v}"
ACTUAL_VERSION="$(mvn -q help:evaluate \
  -Dexpression=project.version -DforceStdout)"

if [ "$ACTUAL_VERSION" != "$EXPECTED_VERSION" ]; then
  echo "Tag/POM version mismatch"
  exit 1
fi
~~~

Với multi-module build, không giả định mọi module cùng version. Kiểm tra effective GAV của từng publication/module và lưu manifest tương ứng.

## 6. Cấu hình GitHub Environment để duyệt phát hành

Tạo environment có tên:

~~~text
central-publish
~~~

Trong Settings → Environments:

1. Giới hạn deployment branch/tag cho release tag được bảo vệ.
2. Thêm Required reviewers là release manager hoặc team có thẩm quyền.
3. Bật Prevent self-review nếu policy yêu cầu người khởi tạo không tự duyệt.
4. Lưu secret `CENTRAL_AUTH_B64` trong environment, không đặt ở repository-wide secret nếu chỉ release job cần dùng.
5. Lưu secret của release ledger riêng nếu ledger yêu cầu xác thực.

Job khai báo `environment: central-publish` sẽ phải vượt qua protection rules trước khi chạy và trước khi truy cập environment secrets. Nhờ đó, PR verifier không thể đọc publishing token.

Lưu ý khả năng sử dụng Required reviewers phụ thuộc loại repository và GitHub plan. Hãy xác nhận tính năng này được bật cho repository thực tế. https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments

### Token Central Portal

Publisher API dùng user token. Sonatype hướng dẫn tạo token trong Central Portal; hai giá trị username/password của token được ghép bằng dấu hai chấm rồi Base64 encode. Request gửi:

~~~text
Authorization: Bearer <base64(username:password)>
~~~

Secret `CENTRAL_AUTH_B64` trong ví dụ là chuỗi Base64 đó. Không lưu username/password hoặc token trong POM, source, workflow YAML, artifact bundle hay log.

## 7. Tuần tự hóa release bằng concurrency

Hai lần chạy cùng lúc có thể cùng upload một GAV. Dùng concurrency group chung cho mọi workflow phát hành Central trong repository:

~~~yaml
concurrency:
  group: central-publishing-${{ github.repository }}
  queue: max
  cancel-in-progress: false
~~~

Ý nghĩa:

- Chỉ một workflow trong group được chạy tại một thời điểm.
- `queue: max` cho phép tối đa 100 workflow chờ trong group thay vì thay thế pending run cũ theo hành vi mặc định.
- `cancel-in-progress: false` tránh hủy một release đang upload hoặc publish.
- Các workflow khác trong cùng repository phải dùng cùng group name nếu chúng cùng phát hành lên Central.

Concurrency là khóa điều phối trong GitHub repository. Nó không phải idempotency và không tạo khóa toàn tổ chức giữa nhiều repository. Nếu nhiều repository dùng chung publisher identity/namespace, cần một release coordinator hoặc distributed lock chung bên ngoài GitHub concurrency.

Không bật `cancel-in-progress: true` cho job đang có side effect phát hành. Hủy runner không hủy chắc chắn deployment đang xử lý ở Portal. https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency

## 8. Idempotency: cùng một release chỉ có một deployment logic

Idempotency nghĩa là chạy lại cùng một yêu cầu phát hành không tạo thêm một deployment mới và không thực hiện lại thao tác Publish khi deployment cũ đã tiến xa hơn.

Tạo một idempotency key ổn định:

~~~text
<repository>:<git-tag>
~~~

Ví dụ:

~~~text
example-org/telemetry-core:v1.5.0
~~~

Lưu thêm các thuộc tính bất biến:

- Git commit SHA.
- GAV/PURL dự kiến.
- SHA-256 của bundle.
- Deployment name.
- Deployment ID do Portal trả về.
- Publishing type.
- State gần nhất và timestamp.
- CI run ID/URL và người duyệt.

Nếu cùng key nhưng commit hoặc bundle digest khác, pipeline phải dừng với lỗi conflict. Không tái sử dụng deployment cũ cho nội dung mới dưới cùng tag.

### API upload không thay thế release ledger

Publisher API mô tả tham số `name` và `publishingType` cho upload, nhưng tài liệu API không công bố một `Idempotency-Key` đảm bảo request upload lặp sẽ trả lại cùng deployment ID. Deployment name giúp người vận hành nhận diện deployment; không nên xem nó là khóa chống trùng do server bảo đảm.

Vì vậy, không retry POST upload mù khi response bị timeout. Hãy lưu ID ngay sau khi nhận, và nếu kết quả request không rõ ràng thì reconcile qua Deployments page/API trước khi quyết định gửi request mới. https://central.sonatype.org/publish/publish-portal-api/

## 9. Thiết kế release ledger bền vững

Runner filesystem, shell variable hoặc workflow output không đủ làm nơi lưu trạng thái duy nhất. Runner có thể bị hủy, job có thể chạy lại và artifact tạm có thể hết hạn.

Release ledger có thể là database, object store hỗ trợ conditional write hoặc service nội bộ. Yêu cầu tối thiểu:

- Có unique constraint/atomic create theo idempotency key.
- Có lock/lease để hai job không cùng claim một release.
- Lưu commit SHA, bundle digest và deployment ID.
- Có timestamp, state, CI run và error.
- Có thể đọc lại sau khi runner/job kết thúc.
- Chỉ publisher workflow được ghi; approver/auditor có thể đọc.

### State machine nội bộ

| Ledger state | Ý nghĩa | Hành động khi workflow chạy lại |
| --- | --- | --- |
| PREPARED | Đã kiểm tra bundle, chưa gửi upload | Có thể bắt đầu upload |
| UPLOAD_IN_FLIGHT | Đã ghi nhận ý định upload, chưa xác nhận ID | Reconcile Portal; không POST upload lại tự động |
| UPLOADED | Đã lưu deployment ID | Truy vấn state theo ID |
| VALIDATED | Portal validation đạt | Sau approval, có thể Publish |
| PUBLISH_IN_FLIGHT | Đã gửi yêu cầu Publish, response có thể chưa rõ | Truy vấn state; không POST lặp mù |
| PUBLISHING | Portal đang đồng bộ | Poll tiếp theo ID |
| PUBLISHED | Portal xác nhận publish | Bỏ qua upload/Publish; chạy consumer verification |
| CONSUMER_VERIFIED | Consumer test đạt | Ghi RELEASE_SUCCEEDED |
| FAILED | Portal hoặc gate bắt buộc thất bại | Lưu errors và dừng để điều tra |
| PUBLISHED_BUT_UNVERIFIED | Đã công bố nhưng consumer test chưa đạt | Điều tra; không upload lại cùng GAV |

Trước khi gửi upload, ghi `UPLOAD_IN_FLIGHT` bằng thao tác atomic. Sau khi API trả deployment ID, ghi `UPLOADED` và ID ngay lập tức. Nếu runner chết giữa hai bước, ledger sẽ cho biết request đang ở trạng thái chưa rõ; cần tìm deployment tương ứng trong Portal bằng deployment name, GAV/PURL và thời điểm.

Không tự động xóa ledger hoặc deployment FAILED để “làm sạch” trước khi lưu bằng chứng.

## 10. Chuẩn bị Maven để tạo bundle nhưng chưa upload

Job kiểm thử thông thường chạy trên Pull Request không cần Portal token. Khi release job đã được duyệt, nó build lại từ tag và tạo bundle đã ký.

Ví dụ cấu hình Maven plugin trong POM:

~~~xml
<properties>
    <central.skipUpload>false</central.skipUpload>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <skipUpload>${central.skipUpload}</skipUpload>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Trong release job, chạy:

~~~bash
mvn -B -ntp -Dcentral.skipUpload=true clean deploy
~~~

Property `central.skipUpload` là property của dự án được truyền vào cấu hình `skipUpload`. Plugin sẽ staging artifact và tạo bundle nhưng bỏ qua bước upload. Bundle mặc định thường nằm tại:

~~~text
target/central-publishing/central-bundle.zip
~~~

Kiểm tra bundle tồn tại, có thể giải nén và đúng cấu trúc trước khi gọi Publisher API:

~~~bash
test -s target/central-publishing/central-bundle.zip
unzip -t target/central-publishing/central-bundle.zip
sha256sum target/central-publishing/central-bundle.zip
~~~

Plugin không tự tạo mọi điều kiện phát hành. Sources/Javadoc JAR, chữ ký GPG và POM metadata vẫn cần được chuẩn bị theo publishing requirements. Vì release job tạo chữ ký, signing key/passphrase chỉ được cấp cho job đã qua environment protection; không đưa chúng vào Pull Request verifier. https://central.sonatype.org/publish/publish-portal-maven/

## 11. Workflow GitHub Actions mẫu

Ví dụ dưới đây cho thấy ranh giới giữa verify và publish. Tên action version chỉ để minh họa; trong production nên pin action theo commit SHA đã được review.

~~~yaml
name: Maven Central release

on:
  pull_request:
    branches: [main]
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify:
    if: github.event_name == 'pull_request' || startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Verify source and tests
        run: mvn -B -ntp clean verify

  publish:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    needs: verify
    runs-on: ubuntu-latest
    environment:
      name: central-publish
    concurrency:
      group: central-publishing-${{ github.repository }}
      queue: max
      cancel-in-progress: false
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Validate release tag and version
        run: ./ci/verify-release-ref.sh

      - name: Import release signing key
        env:
          SIGNING_KEY_B64: ${{ secrets.GPG_PRIVATE_KEY_B64 }}
        run: |
          set +x
          printf '%s' "$SIGNING_KEY_B64" | base64 --decode | gpg --batch --import

      - name: Build signed bundle without upload
        env:
          GPG_PASSPHRASE: ${{ secrets.GPG_PASSPHRASE }}
        run: mvn -B -ntp -Dcentral.skipUpload=true clean deploy

      - name: Publish or resume Central deployment
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
          RELEASE_LEDGER_URL: ${{ vars.RELEASE_LEDGER_URL }}
          RELEASE_LEDGER_TOKEN: ${{ secrets.RELEASE_LEDGER_TOKEN }}
        run: |
          set +x
          ./ci/central-release.sh \
            --bundle target/central-publishing/central-bundle.zip \
            --repository "$GITHUB_REPOSITORY" \
            --tag "$GITHUB_REF_NAME" \
            --commit "$GITHUB_SHA"
~~~

`central-release.sh` là adapter của bài thực hành, cần được triển khai theo thuật toán ở các mục tiếp theo và nối với release ledger của tổ chức. Workflow không đưa token vào job `verify`; environment approval phải hoàn tất trước khi job `publish` chạy và đọc secret.

Job publish build lại từ đúng commit đã qua verify để ký và tạo bundle. Nếu tổ chức dùng remote signing service, thay bước import key bằng cơ chế signer được quản trị; không xuất private key ra artifact.

Tên biến GPG trong workflow là ví dụ. Cấu hình Maven GPG plugin hoặc signer thực tế để nhận passphrase qua cơ chế secret được hỗ trợ ở chế độ batch/CI; không giả định plugin tự đọc mọi environment variable và không truyền passphrase trực tiếp trong command line.

## 12. Phân tích quyền của workflow mẫu

| Thành phần | Có secret không? | Vì sao |
| --- | --- | --- |
| Pull Request verifier | Không | Mã nguồn PR không được tiếp cận publisher credential |
| Tag verifier | Không | Chỉ build/test và xác nhận commit |
| Publish job trước approval | Chưa được chạy | Environment protection giữ job chờ reviewer |
| Publish job sau approval | Có Central token và signing credential cần thiết | Thực hiện side effect phát hành |
| Release ledger | Có credential riêng nếu ledger yêu cầu | Lưu và đọc deployment state bền vững |

Giữ `permissions: contents: read` nếu workflow không cần ghi tag, tạo release hoặc cập nhật repository. Không cấp `write-all` chỉ để thuận tiện.

Các script được gọi sau khi secret được cấp phải thuộc commit/tag tin cậy. Không tải và thực thi script từ URL không pin, PR artifact hoặc branch không được review trong job có publishing secret.

## 13. Upload bundle và lưu deployment ID

Central Publisher API nhận bundle qua:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request dùng `multipart/form-data`, part tên `bundle`. Hai query parameter hữu ích:

- `name`: tên dễ đọc của deployment.
- `publishingType`: `USER_MANAGED` hoặc `AUTOMATIC`.

Trong bài thực hành chọn `USER_MANAGED` để pipeline chỉ Publish sau khi deployment đã VALIDATED và job đã vượt qua approval gate.

Tạo deployment name ổn định từ service, tag và commit rút gọn, ví dụ:

~~~text
telemetry-core-v1.5.0-a1b2c3d
~~~

Giữ deployment name trong tập ký tự URL-safe như chữ thường, số và dấu gạch ngang; nếu dùng tên có khoảng trắng hoặc ký tự đặc biệt, URL-encode query parameter thay vì nối chuỗi trực tiếp.

Ví dụ request:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  --form "bundle=@target/central-publishing/central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED&name=${DEPLOYMENT_NAME}"
~~~

API trả HTTP 201 và body dạng text chứa deployment ID. Hãy:

1. Kiểm tra HTTP status là 201.
2. Đọc deployment ID từ response body.
3. Ghi ID vào release ledger ngay lập tức, cùng idempotency key, commit và bundle SHA-256.
4. Ghi state `UPLOADED`.
5. Không in Authorization header hoặc token ra log.

Tên deployment ổn định giúp reconcile khi kết quả upload không rõ ràng; nó không tự ngăn server tạo deployment mới. https://central.sonatype.org/publish/publish-portal-api/

## 14. Thuật toán upload idempotent

Pseudocode dưới đây mô tả cách adapter `central-release.sh` nên hoạt động:

~~~text
key = repository + ":" + tag
bundleSha = SHA256(bundle)
deploymentName = service + tag + shortCommit

acquire_atomic_lock(key)
record = ledger.read(key)

if record exists:
    if record.commit != currentCommit:
        fail "tag is already bound to another commit"
    if record.bundleSha != bundleSha:
        fail "tag is already bound to another bundle"

    if record.deploymentId exists:
        continue_with_existing_deployment(record.deploymentId)
        return
    else if record.state == UPLOAD_IN_FLIGHT:
        reconcile_portal_by_name_and_time(deploymentName)
        do_not_upload_again_automatically()
        return
    else if record.state != PREPARED:
        fail "record requires explicit operator recovery"
else:
    ledger.create_atomically(
        key,
        state = PREPARED,
        commit = currentCommit,
        bundleSha = bundleSha,
        deploymentName = deploymentName
    )

ledger.update(key, state = UPLOAD_IN_FLIGHT)
deploymentId = portal.upload(bundle, USER_MANAGED, deploymentName)
ledger.update(key, state = UPLOADED, deploymentId = deploymentId)
~~~

Khóa phải được giữ trong lúc kiểm tra/claim release để hai workflow không cùng thấy “chưa có record” rồi cùng upload. Dùng unique constraint hoặc compare-and-set; không dùng file tạm cục bộ làm distributed lock.

### Khoảng lỗi giữa upload và lưu ID

Có một tình huống không thể giải quyết bằng retry đơn giản:

1. Portal nhận bundle và tạo deployment.
2. Runner mất kết nối trước khi nhận body chứa deployment ID, hoặc chết trước khi ghi ID vào ledger.
3. Ledger còn `UPLOAD_IN_FLIGHT`.

Khi đó, đừng gửi POST upload lần nữa ngay. Dùng Portal Deployments page hoặc danh sách deployments của API để tìm theo deployment name, thời điểm, PURL/GAV và tài khoản publisher. Nếu xác định được deployment duy nhất, ghi ID vào ledger và resume. Nếu không thể phân biệt chắc chắn, dừng để người vận hành reconcile.

Đây là cách xử lý kết quả không rõ ràng; không có cơ sở để giả định upload API tự deduplicate theo tên.

## 15. Đọc lại state trước khi gọi Publish

Status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Ví dụ:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

Response có `deploymentId`, `deploymentName`, `deploymentState`, `purls` và `errors` khi thất bại. Luôn kiểm tra ID trả về trùng ID trong ledger.

| Portal state | Hành động của adapter |
| --- | --- |
| PENDING | Chờ và poll lại |
| VALIDATING | Chờ và poll lại |
| VALIDATED | Kiểm tra release record/approval; sau đó mới gọi Publish |
| PUBLISHING | Không gọi Publish lần nữa; tiếp tục poll |
| PUBLISHED | Bỏ qua upload/Publish; chuyển sang consumer verification |
| FAILED | Lưu errors, giữ deployment và dừng để điều tra |

Không quyết định từ log cũ hoặc biến môi trường của lần chạy trước. Lần chạy lại phải đọc state mới nhất từ Publisher API.

## 16. Gọi Publish đúng một lần theo state

Với USER_MANAGED deployment đã VALIDATED, endpoint Publish là:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Ví dụ:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
~~~

API trả HTTP 204 khi yêu cầu Publish được chấp nhận. HTTP 204 không thay thế việc đọc lại state; ngay sau đó deployment thường chuyển sang PUBLISHING.

Trước khi POST, adapter cần đọc state:

~~~text
if state == VALIDATED:
    ledger.write(PUBLISH_IN_FLIGHT)
    POST publish once
    read status again
elif state == PUBLISHING:
    skip POST and continue polling
elif state == PUBLISHED:
    skip POST and continue to consumer test
elif state == FAILED:
    stop and preserve errors
else:
    wait until state changes or timeout
~~~

Nếu POST Publish timeout hoặc mất response, đọc status lại trước khi retry. Nếu state là PUBLISHING/PUBLISHED thì không gửi lại. Nếu vẫn VALIDATED, kiểm tra kết quả request trước đó và áp dụng retry có kiểm soát theo runbook; không chạy vòng lặp POST vô hạn.

## 17. Poll state có giới hạn và resume sau timeout

Một poller cần có:

- Polling interval có giới hạn.
- Deadline tổng thể.
- Kiểm tra HTTP status và JSON parse.
- Xử lý `FAILED` ngay.
- Lưu state/timestamp sau mỗi lần quan sát.
- Giữ deployment ID nếu hết thời gian chờ.

Ví dụ logic Bash:

~~~bash
deadline=$((SECONDS + 1800))

while [ "$SECONDS" -lt "$deadline" ]; do
  response="$(curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
    "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}")"

  state="$(printf '%s' "$response" | jq -r '.deploymentState')"
  printf 'Deployment state: %s\n' "$state"

  case "$state" in
    PUBLISHED)
      exit 0
      ;;
    FAILED)
      printf '%s\n' "$response" | jq '.errors'
      exit 1
      ;;
    PENDING|VALIDATING|VALIDATED|PUBLISHING)
      sleep 10
      ;;
    *)
      echo "Unknown deployment state"
      exit 1
      ;;
  esac
done

echo "Polling deadline reached; keep deployment ID and resume later"
exit 2
~~~

Đây là poller minh họa trạng thái. Trong adapter thực tế, xử lý VALIDATED và gọi Publish theo mục 16; poller chỉ chờ PUBLISHED sau khi Publish đã được chấp nhận. Exit code timeout phải để ledger giữ state và deployment ID, không kích hoạt upload mới.

## 18. Consumer verification và release record

Sau khi API xác nhận PUBLISHED, chạy một consumer project độc lập:

~~~bash
VERIFY_REPO="$(mktemp -d)"
mvn -B -U \
  -Dmaven.repo.local="$VERIFY_REPO" \
  -f ci/consumer-smoke/pom.xml \
  clean verify
~~~

Consumer project khai báo đúng GAV release. Không chạy `mvn install` producer trước test, không dùng cùng Maven Reactor và không dùng cache đã có artifact từ lần trước. Nếu consumer test chưa resolve được ngay, retry có giới hạn để tính đến propagation; nếu vẫn lỗi, ghi `PUBLISHED_BUT_UNVERIFIED`.

Release record tối thiểu:

~~~json
{
  "idempotencyKey": "example-org/telemetry-core:v1.5.0",
  "repository": "example-org/telemetry-core",
  "tag": "v1.5.0",
  "commit": "<full-commit-sha>",
  "gav": "com.example:telemetry-core:1.5.0",
  "bundleSha256": "<bundle-sha256>",
  "deploymentName": "telemetry-core-v1.5.0-a1b2c3d",
  "deploymentId": "<central-deployment-id>",
  "portalState": "PUBLISHED",
  "consumerVerification": "PASS",
  "ciRun": "<workflow-run-url>",
  "approvedBy": "<reviewer>",
  "completedAt": "<utc-timestamp>",
  "releaseStatus": "RELEASE_SUCCEEDED"
}
~~~

Không ghi Central token, password, private key hoặc passphrase vào record. Giữ record cùng SBOM, provenance, checksum và CI evidence theo thời hạn lưu của tổ chức.

## 19. Bài kiểm thử lỗi: chứng minh pipeline có thể resume

Một pipeline chỉ chứng minh được idempotency khi đã thử các tình huống gián đoạn có chủ đích. Thực hiện trên sandbox namespace hoặc bundle thử nghiệm chưa phát hành production.

| Tình huống mô phỏng | Cách tạo lỗi | Kết quả bắt buộc |
| --- | --- | --- |
| Hai workflow cùng nhận một tag | Dispatch/re-run cùng release hai lần gần như đồng thời | Concurrency chỉ cho một publisher job chạy; ledger chỉ có một key |
| Cùng tag, bundle digest khác | Thay nội dung build nhưng giữ tag trong môi trường thử nghiệm | Ledger báo conflict; không upload |
| Runner chết sau upload | Dừng job sau HTTP 201 nhưng trước khi lưu ID | Ledger giữ UPLOAD_IN_FLIGHT; lần chạy lại reconcile Portal, không POST upload mù |
| Runner chết sau khi lưu ID | Dừng job sau khi ghi UPLOADED | Lần chạy lại truy vấn đúng deployment ID |
| Portal đang VALIDATING | Resume trong khi API trả VALIDATING | Poll tiếp, không upload thêm |
| Runner chết sau Publish request | Ngắt job sau HTTP 204 nhưng trước khi ghi state | Lần chạy lại đọc status; nếu PUBLISHING/PUBLISHED thì không gọi Publish lần nữa |
| Portal trả FAILED | Dùng bundle thử có validation lỗi | Lưu errors, giữ deployment và dừng |
| Reviewer từ chối approval | Reject environment deployment | Job không chạy; environment secret không được cấp cho job |
| Consumer test fail sau PUBLISHED | Dùng consumer test khai báo API/dependency sai | Ghi PUBLISHED_BUT_UNVERIFIED; không upload lại cùng GAV |

### Kiểm thử concurrency

Tạo hai workflow run cho cùng tag hoặc cùng key. Xác nhận:

- Chỉ một job có thể giữ lock release ledger.
- Job thứ hai chờ concurrency hoặc không claim được ledger.
- Không có hai deployment ID được ghi cho cùng idempotency key.
- Nếu một job đã PUBLISHED, job còn lại chỉ tiếp tục consumer verification/đọc record.

GitHub concurrency giúp xếp hàng trong cùng repository; ledger mới là nơi bảo vệ tính duy nhất của release logic, kể cả khi job chạy từ một workflow khác.

### Kiểm thử khoảng upload mơ hồ

Trong môi trường thử nghiệm, cho adapter ghi UPLOAD_IN_FLIGHT rồi mô phỏng mất response sau khi request được gửi. Khi chạy lại, adapter phải phát hiện record chưa có deployment ID và chuyển sang bước reconcile. Không được tự gọi lại upload chỉ vì ledger chưa thấy ID.

Nếu Portal có đúng một deployment khớp deterministic name, GAV/PURL và thời điểm, ghi deployment ID vào ledger rồi resume. Nếu có nhiều kết quả hoặc không xác định được, dừng để người vận hành chọn deployment đúng.

## 20. Khi cần phê duyệt sau Portal validation

Workflow mẫu dùng một approval gate trước khi upload. Cách này phù hợp khi reviewer duyệt tag, commit, test report và release plan trước khi pipeline tạo side effect bên ngoài.

Một số tổ chức yêu cầu approver phải xem kết quả Portal validation trước khi cho Publish. Khi đó tách luồng thành hai job:

1. `stage`: upload deployment với `USER_MANAGED`, lưu ID và chờ VALIDATED.
2. `publish`: dùng environment `central-publish` có required reviewers; sau approval, đọc lại status theo ID và chỉ gọi Publish nếu state vẫn là VALIDATED.

Job stage cũng cần environment riêng giới hạn tag release, quyền workflow và secret scope. Lưu ý Central user token có thể có quyền upload và Publish theo namespace của user; environment approval của job publish không tự thu hẹp quyền API token mà job stage đã nhận. Nếu không có token/identity riêng được cấp quyền phù hợp, phải bảo vệ code và environment của job stage như một job nhạy cảm.

Nếu tổ chức không cần phê duyệt sau validation, dùng một approval trước upload như workflow mẫu, hoặc dùng Maven plugin với `autoPublish=true` và `waitUntil=published`. Không trộn hai mô hình mà không xác định rõ ai có quyền quyết định thời điểm công bố.

## 21. Những lỗi thiết kế thường gặp

| Thiết kế sai | Rủi ro | Cách sửa |
| --- | --- | --- |
| Đặt Central token ở repository secret dùng cho mọi job | PR/fork hoặc script verifier có thể truy cập credential | Đặt trong environment secret của publisher job |
| Chỉ dùng `if: startsWith(tag)` để bảo vệ | Điều kiện workflow không thay thế tag ruleset và environment review | Kết hợp protected tag, environment protection và secret scope |
| Dùng `cancel-in-progress: true` cho publish | Runner bị hủy giữa upload/Publish trong khi Portal vẫn xử lý | Đặt false và resume theo deployment ID |
| Dùng concurrency làm idempotency | Workflow rerun sau khi job trước hoàn tất vẫn có thể upload lại | Dùng durable ledger với unique key |
| Chỉ lưu deployment ID trong biến shell | Mất khi runner/job kết thúc | Lưu vào ledger bền vững |
| Upload POST lại khi timeout | Portal có thể đã nhận request và tạo deployment | Reconcile theo deployment name/GAV/time trước |
| Publish POST lại khi response timeout | Deployment có thể đã chuyển PUBLISHING | Đọc status trước khi quyết định |
| Đánh dấu thành công ở VALIDATED | Artifact chưa được công bố | Chỉ qua publish gate khi state PUBLISHED |
| Dùng cùng Maven local repository của producer để test | Consumer test có thể lấy artifact local | Dùng project riêng và cache mới |
| Dùng cùng một key cho tag nhưng chấp nhận digest khác | Một release identity bị gắn với hai nội dung | Fail closed khi commit/digest khác |
| Tự động drop deployment FAILED trước khi lưu errors | Mất bằng chứng hỗ trợ điều tra | Lưu errors và giữ deployment khi cần support |
| Giả định GitHub concurrency khóa nhiều repository | Hai repo vẫn có thể publish song song | Dùng coordinator/distributed lock dùng chung |

## 22. Bài thực hành theo từng bước

Thực hiện lần lượt trong repository thử nghiệm:

1. **Thiết lập quyền:** tạo tag ruleset, environment `central-publish`, required reviewers và environment secrets.
2. **Tách CI:** tạo PR verifier không có Portal token; xác nhận workflow từ fork không thể đọc secret.
3. **Chuẩn bị Maven:** cấu hình plugin để `skipUpload` có thể bật bằng property; xác nhận bundle được tạo mà không upload.
4. **Thêm concurrency:** cấu hình group chung, `queue: max` và `cancel-in-progress: false` cho publisher job.
5. **Tạo ledger:** implement atomic create/lock, lưu idempotency key, commit, bundle digest, deployment name, deployment ID và state.
6. **Upload:** gọi Publisher API với `USER_MANAGED`; lưu deployment ID ngay khi nhận HTTP 201.
7. **Poll validation:** đọc state theo deployment ID; xử lý PENDING/VALIDATING/VALIDATED/FAILED.
8. **Publish:** chỉ gọi Publish khi state là VALIDATED và approval gate đã đạt.
9. **Resume:** nếu state PUBLISHING/PUBLISHED, bỏ qua Publish và tiếp tục bước phù hợp.
10. **Consumer test:** sau PUBLISHED, chạy consumer project với Maven repository cache sạch.
11. **Failure injection:** thử ít nhất hai lần chạy trùng, upload timeout mơ hồ và Publish timeout.
12. **Audit:** xuất release record, deployment ID, bundle SHA-256, commit, approval và kết quả consumer test.

### Sản phẩm cần nộp

- Workflow YAML có PR verifier và protected publish job.
- POM/plugin config tạo bundle không upload.
- Script preflight tag/version và bundle checksum.
- Adapter Publisher API có upload, status polling và Publish.
- Release ledger schema/API với unique idempotency key.
- Bảng test case gồm chạy trùng, timeout, FAILED và resume.
- Một release record minh họa đã có PUBLISHED và consumer verification PASS.

Không cần publish artifact thương mại hoặc version production để hoàn thành bài tập. Có thể dùng sandbox namespace và version thử nghiệm theo chính sách nhóm.

## 23. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Least privilege | PR verifier không có Portal token hoặc signing key |
| Release authorization | Chỉ protected tag đi vào publisher job; environment approval được áp dụng |
| Tag integrity | Commit SHA và Maven version khớp release tag |
| Build evidence | Có test result, bundle và SHA-256 |
| Concurrency | Hai publisher job cùng group không chạy đồng thời; release không bị cancel giữa chừng |
| Idempotency | Cùng key/commit/digest không tạo deployment mới khi rerun |
| Conflict detection | Cùng key nhưng commit/digest khác bị từ chối |
| Upload recovery | Timeout mơ hồ dẫn tới reconcile, không tự POST lại |
| State handling | Đọc state API; chỉ Publish khi VALIDATED; PUBLISHING/PUBLISHED không Publish lặp |
| Failure handling | FAILED lưu errors và giữ deployment khi cần |
| Consumer verification | Test từ project riêng với cache sạch sau PUBLISHED |
| Auditability | Release record nối tag, commit, bundle digest, deployment ID, approver và kết quả |

Một pipeline được đánh giá tốt khi có thể chứng minh các điều kiện này bằng log, ledger record và test run, không chỉ bằng lời mô tả.

## 24. Bài tập tự kiểm tra

**Câu 1.** Vì sao PR verifier không được có Central token?

*Đáp án:* Mã nguồn PR có thể đến từ fork hoặc thay đổi chưa được review. Không cấp publishing credential cho job chạy mã nguồn đó.

**Câu 2.** GitHub environment có Required reviewers giúp bảo vệ điều gì?

*Đáp án:* Job phải được duyệt trước khi chạy và truy cập environment secrets; nó tạo approval gate cho thao tác phát hành.

**Câu 3.** Concurrency group có thay thế release ledger không?

*Đáp án:* Không. Concurrency tuần tự hóa job trong phạm vi repository/group; ledger giữ idempotency và trạng thái qua các lần chạy.

**Câu 4.** Vì sao deployment name ổn định chưa đủ chống upload trùng?

*Đáp án:* API tài liệu hóa name như nhãn deployment, không cam kết deduplicate request theo name. Cần unique key và ledger; timeout mơ hồ phải reconcile.

**Câu 5.** HTTP 201 từ upload cho biết điều gì?

*Đáp án:* Portal đã nhận bundle và trả deployment ID; chưa chứng minh validation hoặc publish hoàn tất.

**Câu 6.** Khi status API trả VALIDATED, bước tiếp theo là gì?

*Đáp án:* Xác nhận approval gate và release record; sau đó gọi Publish đúng deployment ID.

**Câu 7.** Publish API timeout nhưng status trả PUBLISHING. Có gửi POST Publish lần nữa không?

*Đáp án:* Không. Tiếp tục poll state của deployment hiện tại.

**Câu 8.** Runner chết sau upload nhưng ledger chưa có deployment ID. Nên làm gì?

*Đáp án:* Giữ UPLOAD_IN_FLIGHT, tìm deployment tương ứng qua Portal/API bằng name, GAV/PURL và thời điểm; không upload lại mù.

**Câu 9.** Vì sao consumer verification cần Maven cache sạch?

*Đáp án:* Tránh resolve từ artifact đã cài hoặc cache cũ, qua đó xác nhận consumer tải release từ repository công khai.

**Câu 10.** Điều kiện nào cho phép ghi RELEASE_SUCCEEDED?

*Đáp án:* Portal state PUBLISHED, consumer verification đạt và release evidence được lưu đầy đủ.

## 25. Tài liệu tham khảo chính thức

- Sonatype Central — Publisher API (upload, publishingType, status, Publish): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Plugin (skipUpload, autoPublish, waitUntil): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- GitHub Docs — Managing Environments for Deployment: https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments
- GitHub Docs — Workflow Syntax and Concurrency: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency
- GitHub Docs — Deploying with GitHub Actions: https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments

**Điều cần ghi nhớ:** phân quyền giữ secret khỏi PR; environment approval kiểm soát ai cho phép phát hành; concurrency ngăn publisher job chạy đồng thời trong cùng group; release ledger bảo vệ idempotency qua các lần chạy; Publisher API state quyết định bước tiếp theo. Chỉ khi deployment là PUBLISHED, consumer test độc lập đạt và release record được lưu, pipeline mới ghi RELEASE_SUCCEEDED.
