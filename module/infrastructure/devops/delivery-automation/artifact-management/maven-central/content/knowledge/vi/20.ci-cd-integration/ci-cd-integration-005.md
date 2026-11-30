# Giới hạn quyền và tránh cấp bí mật cho mã chưa được tin cậy

Một pipeline CI/CD có thể chạy mã do contributor gửi qua pull request, cài dependency, thực thi plugin Maven/Gradle, chạy test và tạo artifact. Những bước này đều có thể thực thi mã tùy ý trong runner. Nếu pipeline đồng thời có quyền ghi repository, token Maven Central hoặc khóa ký, một thay đổi chưa được review có thể biến job kiểm thử thành đường phát hành trái phép hoặc làm lộ credential.

Với thư viện JVM công bố lên Maven Central, ranh giới quan trọng là **mã cần kiểm tra và mã được phép phát hành**. Pull request, nhánh chưa bảo vệ và artifact do chúng tạo ra phải được xem là dữ liệu chưa đáng tin cậy. Chúng có thể chạy kiểm tra cần thiết trong môi trường giới hạn quyền. Chỉ release job lấy source từ tag/commit đã được bảo vệ, qua gate phê duyệt và nhận secret cần thiết mới được phép ký hoặc publish.

Bài thuộc chương **Tích hợp CI/CD**, tập trung vào cách giới hạn quyền của CI identity, phân loại trigger theo mức độ tin cậy, bảo vệ secret và signing key, cấu hình release job cho Maven Central, cùng các biện pháp bảo vệ runner, cache và artifact.

## 1. Hiểu ranh giới tin cậy trong pipeline

Không phải mọi job trong cùng một workflow đều có mức tin cậy như nhau. Một pipeline có thể xử lý nhiều nguồn đầu vào:

- Pull request từ fork hoặc contributor chưa được review.
- Pull request từ nhánh trong cùng repository.
- Push lên nhánh phát triển.
- Push lên nhánh được bảo vệ.
- Tag release do người có quyền tạo.
- Workflow được gọi thủ công.
- Workflow chạy tiếp sau một workflow khác.
- Artifact hoặc cache được tạo từ một lần chạy trước.

Mỗi nguồn có quyền sửa code, build script, POM, Gradle settings, workflow YAML hoặc file chạy trong pipeline ở mức khác nhau. Một thay đổi trong `pom.xml`, `build.gradle.kts`, Maven extension hay Gradle plugin có thể thực thi mã trong quá trình build. Vì vậy, việc một job chỉ chạy lệnh `mvn verify` hoặc `gradle check` không có nghĩa job đó an toàn để nhận secret.

### 1.1. Chia pipeline thành các vùng quyền

| Vùng | Nguồn đầu vào | Quyền nên có | Secret |
|---|---|---|---|
| Kiểm tra pull request | Mã đang chờ review, gồm cả fork | Đọc source, chạy test, tạo báo cáo | Không có Central token hoặc signing key |
| Kiểm tra nhánh chính | Commit đã qua quy trình review | Đọc repository, chạy test và kiểm tra chất lượng | Chỉ secret thật sự cần thiết, theo phạm vi hẹp |
| Chuẩn bị release | Tag/commit đã bảo vệ | Đọc source, tạo artifact và provenance | Có thể nhận secret ký nếu cần |
| Publish | Release đã qua gate | Quyền gửi deployment tới Central | Central token và signing key, chỉ trong job này |
| Consumer verification | Artifact public đã publish | Đọc Maven Central, chạy consumer test | Không cần quyền ghi hoặc secret publish |

Một pipeline có thể dùng nhiều workflow hoặc nhiều job. Dù chọn cách nào, cần bảo đảm job chạy mã chưa tin cậy không thể lấy secret từ job release, runner dùng chung, cache hoặc artifact.

### 1.2. Build script cũng là mã thực thi

Không chỉ file Java/Kotlin mới có thể chứa mã nguy hiểm. Các vị trí sau có thể thay đổi hành vi của CI:

- `pom.xml`, Maven extensions và plugin configuration;
- `.mvn/extensions.xml`, `.mvn/maven.config`, wrapper scripts;
- `build.gradle`, `build.gradle.kts`, `settings.gradle(.kts)`;
- Gradle init scripts, convention plugins và dependency resolution rules;
- workflow YAML, shell scripts, Makefile và Dockerfile;
- test code, annotation processors, code generators và integration tests.

Không cấp credential cho một job chỉ vì mục tiêu hiển thị của nó là “test”. Job đó thực thi toàn bộ mã và plugin mà build khai báo.

## 2. Phân loại trigger theo mức độ tin cậy

Trigger quyết định workflow chạy khi nào và trong ngữ cảnh repository nào. Hãy xác định nguồn code thực sự được checkout và quyền của token trong từng trigger.

| Trigger | Cách dùng thường gặp | Cách xử lý an toàn |
|---|---|---|
| `pull_request` | Kiểm tra thay đổi đang chờ review | Chạy test không secret, token chỉ đọc |
| `push` lên nhánh phát triển | Kiểm tra commit đã được push | Không cấp quyền publish |
| `push` lên tag release | Khởi chạy quy trình release | Chỉ chấp nhận tag được bảo vệ và kiểm tra đúng commit |
| `workflow_dispatch` | Chạy thủ công | Kiểm tra ref, quyền người chạy và protected environment |
| `pull_request_target` | Xử lý metadata của PR trong ngữ cảnh base repository | Không checkout hoặc thực thi mã PR |
| `workflow_run` | Chạy workflow sau khi workflow khác hoàn tất | Không tin artifact hoặc dữ liệu từ workflow trước nếu chưa xác minh |

Không đánh giá độ tin cậy chỉ dựa vào tên trigger. Ví dụ, `push` có thể xảy ra trên một nhánh thử nghiệm chưa được bảo vệ; `workflow_dispatch` có thể cho phép người dùng chọn ref bất kỳ nếu không giới hạn; tag cũng có thể được tạo bởi người không có thẩm quyền release nếu repository chưa thiết lập rule bảo vệ.

### 2.1. Pull request từ fork

Pull request từ fork là trường hợp cần thận trọng đặc biệt vì người gửi có thể kiểm soát toàn bộ source code và build configuration trong nhánh của họ.

Với GitHub Actions, workflow `pull_request` chạy trong ngữ cảnh pull request. Secret repository thông thường không được chuyển cho workflow của fork; `GITHUB_TOKEN` của fork pull request mặc định bị giới hạn quyền đọc. Tuy nhiên, cần kiểm tra thiết lập repository/organization vì chính sách quyền token có thể được thay đổi. Pull request từ nhánh cùng repository cũng vẫn là mã chưa được review; không nên mặc định chúng an toàn để nhận secret chỉ vì không đến từ fork.

Với mọi pull request:

- Chỉ chạy những bước cần thiết để compile, test và kiểm tra chất lượng.
- Không đưa Central username/password, GPG private key hoặc passphrase vào environment.
- Không dùng runner phát hành có quyền truy cập signing key.
- Không tải artifact từ PR rồi thực thi trong job có quyền cao.
- Không cho workflow PR ghi tag, tạo release hoặc publish package.
- Giữ `GITHUB_TOKEN` ở mức đọc tối thiểu.

### 2.2. Pull request nội bộ cũng cần được giới hạn

Một contributor có quyền tạo branch trong repository vẫn có thể gửi thay đổi chưa được review. Nếu workflow của repository tham chiếu repository-level secrets trong job `pull_request`, mã thay đổi từ PR có thể tìm cách đọc hoặc gửi secret ra ngoài.

Do đó, đừng dựa vào phân biệt “fork” và “cùng repository” làm ranh giới bảo mật duy nhất. Đặt Central token và signing key trong protected environment chỉ release job được phép sử dụng; không khai báo chúng ở cấp workflow hoặc repository nếu các job kiểm tra có thể truy cập.

## 3. Tránh dùng sai pull_request_target và workflow_run

Một số trigger có thể chạy workflow với quyền của repository đích hoặc trong ngữ cảnh có secret. Nếu kết hợp chúng với việc checkout và thực thi mã chưa tin cậy, pipeline có thể tạo lỗ hổng nghiêm trọng.

### 3.1. pull_request_target

`pull_request_target` chạy workflow trong ngữ cảnh của base repository. Workflow có thể nhận secret và `GITHUB_TOKEN` với quyền theo cấu hình repository. Trigger này hữu ích cho tác vụ metadata như gắn label, phản hồi hoặc quản lý issue.

Rủi ro xuất hiện khi workflow:

1. Dùng `pull_request_target`.
2. Checkout commit hoặc branch do người gửi PR kiểm soát.
3. Chạy script, build, test, package manager hoặc plugin từ code đó.
4. Đồng thời có secret hoặc token quyền ghi.

Không chạy Maven, Gradle, shell script, test hay bất kỳ build step nào từ PR head trong workflow đặc quyền này. Nếu cần phân tích metadata PR, chỉ đọc các trường dữ liệu cần thiết và không chuyển nội dung chưa tin cậy vào shell command.

### 3.2. workflow_run

`workflow_run` có thể khởi chạy một workflow mới sau khi workflow khác hoàn thành. Workflow tiếp theo có thể có secret hoặc quyền cao hơn workflow ban đầu. Vì vậy, artifact và output của workflow trước phải được xem là dữ liệu không đáng tin cậy, nhất là khi workflow trước được kích hoạt bởi pull request.

Không dùng workflow đặc quyền để tải rồi chạy script hoặc binary từ artifact do PR tạo. Nếu cần lấy artifact để phân tích:

- Kiểm tra workflow nguồn, event, repository, commit SHA và run ID.
- Chỉ đọc file cần thiết, không thực thi nội dung.
- Xác minh checksum và nguồn gốc theo cơ chế đã định.
- Không đưa artifact PR vào release job.
- Tốt nhất, release job build lại từ tag/commit đã được bảo vệ.

### 3.3. Không nội suy dữ liệu PR trực tiếp vào shell

Tên branch, tiêu đề PR, nội dung issue, commit message và tên tag đều có thể chứa chuỗi do người dùng kiểm soát. Tránh nội suy trực tiếp vào script:

~~~yaml
- name: Print pull request title
  run: echo "${{ github.event.pull_request.title }}"
~~~

Giá trị được nội suy vào script trước khi shell chạy có thể làm thay đổi câu lệnh. Nếu cần dùng dữ liệu đó, truyền qua environment variable rồi trích dẫn an toàn:

~~~yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
~~~

Environment variable không tự làm cho dữ liệu trở thành đáng tin cậy; vẫn cần trích dẫn và không dùng nó như một phần của lệnh, đường dẫn hoặc biểu thức shell có thể thực thi.

## 4. Cấp quyền tối thiểu cho CI token

CI thường có một token tự động để checkout source, đọc repository hoặc gọi API. Token này tách biệt với Maven Central publishing token và GPG signing key.

Với GitHub Actions, `GITHUB_TOKEN` được tạo theo từng workflow run và quyền có thể giới hạn bằng `permissions`. Đặt mặc định không cấp quyền, rồi chỉ cấp quyền cần thiết cho từng job:

~~~yaml
permissions: {}

jobs:
  verify:
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify
        run: ./mvnw --batch-mode clean verify
~~~

Giá trị `<FULL_REVIEWED_COMMIT_SHA>` là chỗ cần thay bằng commit SHA đầy đủ đã xác minh của action. Trong pipeline production, pin action bằng full commit SHA để tránh một tag action bị thay đổi nội dung ngoài ý muốn.

`contents: read` đủ cho nhiều job checkout và build. Nếu job cần tạo comment, cập nhật check hoặc tạo release, hãy cấp đúng scope tương ứng trong chính job đó sau khi đánh giá rủi ro. Không cấp `write-all` hoặc quyền ghi repository cho toàn workflow chỉ để một bước nhỏ có thể gọi API.

### 4.1. Giới hạn quyền ghi của token

Một số nguyên tắc:

- Đặt `permissions: {}` ở cấp workflow nếu có thể, rồi mở đúng quyền ở từng job.
- Dùng `contents: read` cho build/test thông thường.
- Không cấp `contents: write`, `packages: write` hoặc quyền quản trị nếu job không cần.
- Không chuyển `GITHUB_TOKEN` sang script hoặc action không cần nó.
- Dùng `persist-credentials: false` trong checkout nếu bước sau không cần Git credentials.
- Kiểm tra quyền mặc định của repository và organization, nhất là chính sách token cho fork pull request.
- Không nhầm quyền `GITHUB_TOKEN` với quyền của secret Central.

Một job có `contents: read` vẫn có thể thực thi mã độc trong runner và gửi dữ liệu đọc được ra mạng. Quyền token tối thiểu giảm phạm vi thiệt hại, nhưng không thay thế runner isolation và việc không cấp secret.

## 5. Bảo vệ Central token và khóa ký

Một release Maven Central thường cần ít nhất hai nhóm credential độc lập:

1. **Central publishing token:** xác thực publisher với Central Publishing Portal.
2. **Signing key:** private key và passphrase dùng để ký artifact.

Ngoài ra còn có CI token, credential repository nội bộ hoặc credential lấy secret từ secret manager. Không dùng một token cho tất cả mục đích.

### 5.1. Đặt secret trong kho bí mật phù hợp

Đối với GitHub Actions, ưu tiên environment secrets gắn với environment release, ví dụ `maven-central-release`. Cấu hình environment để:

- Chỉ cho phép deployment từ protected branch/tag đã định.
- Yêu cầu reviewer phê duyệt trước khi job nhận environment secret.
- Giới hạn ai có thể approve release.
- Dùng wait timer hoặc quy tắc bảo vệ bổ sung nếu quy trình cần.
- Không cho workflow PR thông thường tham chiếu environment này.

Đối với GitLab CI, dùng CI/CD variables được đánh dấu protected và masked/hidden theo khả năng phiên bản GitLab, chỉ khả dụng trên protected branch/tag. Cấu hình protected environment để giới hạn người được phép deploy. Việc đánh dấu masked không phải bảo đảm tuyệt đối rằng secret không thể bị lộ; mã độc vẫn có thể gửi giá trị ra ngoài mà không in nguyên văn.

### 5.2. Chỉ đưa secret vào job thực sự cần

Không khai báo Central token ở cấp workflow/global environment nếu tất cả job đều có thể truy cập. Hãy đưa secret vào publish job hoặc bước cần dùng, sau khi environment protection đã được thông qua.

Ví dụ với Maven, `settings.xml` có thể tham chiếu biến môi trường:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

ID `central` phải khớp với `publishingServerId` của plugin Central Publishing Maven nếu dùng plugin đó. Biến môi trường phải được cấp từ protected environment khi job publish chạy.

Với Gradle, có thể lấy credential bằng Provider API:

~~~kotlin
val centralUsername = providers.environmentVariable("CENTRAL_USERNAME")
val centralPassword = providers.environmentVariable("CENTRAL_PASSWORD")
~~~

Chỉ đọc và sử dụng provider trong cấu hình publishing cần thiết. Không ghi giá trị ra file build, task output, exception message hoặc log.

### 5.3. Signing key cần được bảo vệ riêng

GPG private key có thể được lưu trong secret store dưới dạng secret đã mã hóa. Khi release job cần ký:

- Chỉ import key vào runner/job phát hành.
- Giữ file key và keyring trong thư mục tạm có quyền truy cập hạn chế.
- Không commit key, passphrase hoặc file keyring.
- Không in nội dung secret, biến môi trường hoặc lệnh có chứa passphrase.
- Không upload keyring, Maven settings có credential hoặc thư mục Gradle/Maven chứa secret thành artifact/cache.
- Xóa file tạm khi job kết thúc; ưu tiên runner dùng một lần.
- Có quy trình thu hồi/đổi khóa nếu phát hiện lộ.

Không nhầm public key dùng để xác minh chữ ký với private key dùng để ký. Public key có thể được công bố theo quy trình xác minh; private key và passphrase phải luôn được giữ bí mật.

### 5.4. Không dùng command line để truyền secret

Tránh truyền token hoặc passphrase trực tiếp như đối số dòng lệnh, vì chúng có thể xuất hiện trong process list, debug log hoặc trace của runner. Dùng secret store và environment variable/credential provider theo hướng dẫn của action hoặc plugin.

Không bật `set -x`, Maven debug `-X`, Gradle `--debug` hoặc dump toàn bộ environment trong job có credential trừ khi đã có cơ chế lọc bí mật được kiểm chứng. Masking của CI không thay thế việc tránh tạo log chứa secret.

## 6. Bảo vệ release tag và protected environment

Release job thường được kích hoạt bởi tag như `v2.1.0`. Tag là tên trỏ tới commit; nếu người không có thẩm quyền có thể tạo hoặc di chuyển tag, họ có thể cố khởi chạy release job từ source chưa được phê duyệt.

Vì vậy, bảo vệ cả hai lớp:

- **Tag/ref:** chỉ release manager hoặc automation được ủy quyền mới tạo tag phù hợp; hạn chế xóa/di chuyển tag.
- **Environment:** chỉ release job được phép deploy và secret chỉ có sau khi gate phê duyệt hoàn tất.

### 6.1. Kiểm tra tag trước khi publish

Release workflow nên xác minh:

- Ref là tag, không phải branch.
- Tag tuân theo quy ước version của dự án.
- Tag trỏ tới commit đã được review/merge vào nhánh release được bảo vệ.
- Version trong tag khớp version Maven/Gradle và POM.
- Commit được checkout chính là commit đã qua verification.
- Không có thay đổi source hoặc build script giữa verification và publish.

Không dùng tên tag làm version mà không validate. Chuỗi tag có thể chứa ký tự bất ngờ hoặc không theo quy ước versioning của dự án.

### 6.2. Environment approval là một gate, không phải kiểm tra source

Protected environment giúp kiểm soát ai có thể deploy và khi nào secret được cung cấp. Reviewer vẫn cần kiểm tra source commit, tag, release manifest, bundle và kết quả test. Một tag được bảo vệ nhưng trỏ tới commit sai vẫn có thể tạo release sai nếu gate chỉ kiểm tra rằng tag tồn tại.

## 7. Tách verify và publish thành các job độc lập

Job verify xử lý mã có thể chưa được tin cậy, vì vậy không có Central token hoặc signing key. Job publish chạy trên tag đã bảo vệ, nhận secret qua protected environment và build từ đúng source revision.

Một workflow GitHub Actions minh họa:

~~~yaml
name: Verify and publish

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ['v*']

permissions: {}

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      matrix:
        java: ['17', '21']
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          persist-credentials: false
      - uses: actions/setup-java@<FULL_REVIEWED_COMMIT_SHA>
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - name: Verify without publishing credentials
        run: ./mvnw --batch-mode clean verify

  publish:
    if: github.ref_type == 'tag'
    needs: verify
    runs-on: ubuntu-latest
    environment:
      name: maven-central-release
    permissions:
      contents: read
    concurrency:
      group: central-release-${{ github.ref }}
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@<FULL_REVIEWED_COMMIT_SHA>
        with:
          ref: ${{ github.ref }}
          persist-credentials: false
      - uses: actions/setup-java@<FULL_REVIEWED_COMMIT_SHA>
        with:
          distribution: temurin
          java-version: '21'
          server-id: central
          server-username: CENTRAL_USERNAME
          server-password: CENTRAL_PASSWORD
      - name: Publish release
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
        run: ./mvnw --batch-mode -Prelease deploy
~~~

Các chuỗi `<FULL_REVIEWED_COMMIT_SHA>` là placeholder; thay bằng full commit SHA đã xác minh của từng action. Các placeholder biểu thức GitHub Actions trong ví dụ cần được thay đúng trước khi dùng. Ví dụ chỉ minh họa cấu trúc, cần điều chỉnh theo plugin Central và signing configuration của dự án.

Điểm cần giữ:

- `verify` chạy cho pull request, branch và tag nhưng không nhận secret publish.
- `publish` chỉ chạy khi ref là tag và `verify` thành công.
- `maven-central-release` phải được cấu hình required reviewers và giới hạn deployment ref/tag.
- Central username/password là environment secrets, chỉ được cấp trong publish job.
- `setup-java` dùng tên biến môi trường cho `server-username` và `server-password`; giá trị thực được inject từ secret store.
- Release job checkout tag một cách tường minh và build từ tag đó.
- Không tải artifact do pull request tạo rồi đưa thẳng vào job publish.

Nếu quy trình cần GPG signing, chỉ thêm private key và passphrase vào publish job theo cách action/plugin hỗ trợ. Không cấp chúng cho `verify`.

### 7.1. Build lại từ tag hay chuyển artifact giữa các job?

Build lại trong publish job từ protected tag giúp giảm nguy cơ dùng nhầm artifact do PR tạo. Đổi lại, cần bảo đảm cùng commit, Maven/Gradle Wrapper, plugin version, JDK và cấu hình được dùng ở verify và publish.

Nếu muốn promote đúng artifact đã kiểm thử thay vì build lại, chỉ dùng artifact được tạo từ commit/tag đã bảo vệ bởi workflow tin cậy. Xác minh run ID, commit SHA, checksum và provenance trước khi ký/publish. Không lấy artifact từ workflow PR chỉ vì tên file và version trùng nhau.

### 7.2. Tránh hai release job chạy đồng thời

Dùng concurrency group hoặc cơ chế lock tương đương để tránh hai workflow cùng publish một version. Cấu hình không tự hủy job đang publish giữa chừng nếu publisher không hỗ trợ hủy an toàn. Khi job bị gián đoạn, kiểm tra trạng thái deployment trên Central trước khi retry để tránh tạo deployment trùng hoặc hiểu nhầm kết quả.

## 8. Ví dụ GitLab CI với protected tag và variables

GitLab CI có thể tách verify và publish theo cùng nguyên tắc. Ví dụ rút gọn:

~~~yaml
stages:
  - verify
  - publish

verify:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
  script:
    - ./mvnw --batch-mode clean verify

publish:
  stage: publish
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: maven-central-release
  script:
    - ./mvnw --batch-mode -Prelease deploy
~~~

Đây là ví dụ khung. Cần cấu hình trong GitLab:

- Tag pattern release là protected tag và chỉ release manager được tạo.
- Central username/password, signing key và passphrase là protected CI/CD variables.
- Environment `maven-central-release` là protected environment, giới hạn người deploy.
- Job verify không nhận các biến protected và không dùng runner có keyring/credential release.
- Runner publish được cô lập và có quyền truy cập repository cần thiết.
- `CI_JOB_TOKEN` được giới hạn theo quyền và allowlist cần thiết; không mở quyền truy cập project khác nếu job không cần.

`masked` hoặc `hidden` giúp hạn chế hiển thị giá trị trong giao diện/log, còn `protected` giới hạn ref có thể nhận biến. Cần kiểm tra cấu hình merge request pipeline và fork theo phiên bản GitLab đang dùng; không giả định mọi loại MR đều có cùng chính sách biến và token.

## 9. Bảo vệ runner, cache và artifact

Secret không chỉ bị lộ qua dòng lệnh. Runner, cache và artifact có thể trở thành đường truyền dữ liệu giữa job không tin cậy và job release.

### 9.1. Runner

Ưu tiên runner ephemeral hoặc runner được tạo mới cho từng job release. Nếu dùng self-hosted runner:

- Tách runner release khỏi runner nhận pull request.
- Không cho job untrusted chạy trên runner có GPG key, Maven settings hoặc quyền mạng nội bộ.
- Dùng tài khoản hệ điều hành ít quyền và workspace riêng.
- Không tái sử dụng home directory có credential giữa các job.
- Xóa workspace và file tạm sau job; kiểm tra process nền và service còn tồn tại.
- Giới hạn network egress tới dịch vụ cần thiết nếu hạ tầng cho phép.

Một job untrusted có thể để lại tiến trình, file cấu hình, binary hoặc thay đổi môi trường runner. Chỉ xóa thư mục workspace không đủ nếu runner persistent và dùng chung.

### 9.2. Cache

Cache có thể chứa dependency, build output hoặc file cấu hình. Không cache:

- `settings.xml` có credential;
- GPG keyring hoặc private key;
- file `.env`;
- token hoặc file chứa secret;
- thư mục home của release runner có credential;
- artifact chưa kiểm tra từ workflow untrusted.

Không dùng chung cache có thể ghi bởi pull request chưa tin cậy và cache được restore trong release job. Tách cache key theo OS, toolchain, lockfile và trust boundary; job release có thể bỏ cache hoặc dùng cache chỉ đọc được tạo bởi workflow tin cậy.

### 9.3. Artifact

Artifact do PR tạo có thể chứa executable, script, JAR hoặc file cấu hình độc hại. Không tải artifact PR rồi chạy trong job có secret. Nếu cần xem xét artifact PR, giải nén và phân tích trong môi trường sandbox không có credential.

Đối với artifact release:

- Gắn với commit SHA, tag, workflow run ID và version.
- Tạo checksum và lưu cùng release record.
- Xác minh nguồn gốc trước khi promote.
- Không cho phép file artifact ghi đè script hoặc workflow trong publish job.
- Không đưa secret, settings hoặc keyring vào artifact upload.

### 9.4. Pin action và dependency của pipeline

Action bên thứ ba có thể chạy mã trong runner và truy cập token/secret mà job được cấp. Hãy:

- Pin action bằng full commit SHA đã review.
- Chỉ dùng action cần thiết và từ publisher đáng tin cậy.
- Theo dõi security advisory và nâng SHA có kiểm soát.
- Hạn chế action có quyền truy cập rộng.
- Pin Maven/Gradle plugin và dependency theo chính sách dự án.
- Dùng dependency verification/lockfile khi phù hợp.

Pin SHA giúp cố định nội dung action tại một commit; nó không tự chứng minh action an toàn. Vẫn cần review mã nguồn, publisher và quyền action yêu cầu.

## 10. Bảo vệ dữ liệu đầu vào và log của workflow

Dữ liệu PR, branch, tag và commit có thể được dùng làm input cho script. Hãy tránh nội suy trực tiếp vào shell, SQL, đường dẫn hoặc câu lệnh hệ thống.

Không in toàn bộ environment để debug trong job có secret. Cũng không dùng `set -x`, Maven debug `-X`, Gradle `--debug` hoặc dump toàn bộ environment trong job có credential trừ khi đã có cơ chế lọc bí mật được kiểm chứng.

Cần kiểm tra các đường rò rỉ thường gặp:

- Exception hoặc stack trace có chứa URL kèm token.
- Maven/Gradle log in repository URL hoặc credential.
- Test failure dump system properties và environment.
- Cache/artifact upload chứa `settings.xml`, `.gradle/gradle.properties` hoặc keyring.
- Build scan hoặc telemetry gửi dữ liệu nhạy cảm ra dịch vụ ngoài.
- Shell script ghi secret vào file tạm mà không xóa.
- Secret được encode/biến đổi khiến masking không nhận diện.

Masking là lớp hỗ trợ hiển thị, không phải cơ chế ngăn mã độc đọc secret. Biện pháp chính vẫn là không cấp secret cho job không tin cậy.

## 11. Khi nào dùng OIDC và credential ngắn hạn?

Nếu CI cần truy cập cloud secret manager hoặc dịch vụ hỗ trợ federation, ưu tiên OIDC/workload identity để đổi danh tính workflow lấy credential ngắn hạn thay vì lưu cloud key dài hạn trong CI.

Tuy nhiên, không giả định Maven Central Publishing Portal tự hỗ trợ OIDC cho mọi cấu hình. Với Central, dùng loại publishing token được Portal và plugin phát hành hỗ trợ; bảo vệ token đó bằng environment/variable scope, approval và rotation. OIDC có thể giúp job lấy secret từ secret manager, nhưng không biến Central token thành token OIDC nếu Portal/plugin không hỗ trợ cơ chế đó.

Tách rõ:

- CI identity dùng để checkout hoặc gọi API repository.
- Identity dùng để truy cập secret manager.
- Central publishing token dùng để gửi deployment.
- GPG private key dùng để ký artifact.

Mỗi danh tính có quyền, vòng đời và quy trình thu hồi riêng.

## 12. Xử lý sự cố khi nghi ngờ secret bị lộ

Nếu phát hiện token hoặc signing key xuất hiện trong log, artifact, cache hay runner:

1. Dừng các workflow release đang chờ hoặc chưa bắt đầu nếu chúng có thể tiếp tục sử dụng secret bị lộ.
2. Thu hồi/rotate Central token trong Portal hoặc secret store theo quy trình tổ chức.
3. Nếu private signing key bị lộ, đánh giá mức độ ảnh hưởng, chuyển sang key mới và cập nhật quy trình xác minh/công bố fingerprint.
4. Xóa hoặc giới hạn quyền truy cập log, artifact và cache có chứa dữ liệu nhạy cảm.
5. Kiểm tra lịch sử deployment Central, GAV và thời điểm phát hành để phát hiện publish ngoài ý muốn.
6. Kiểm tra runner persistent, service account, workflow modification và audit log.
7. Khôi phục pipeline từ cấu hình đã review, chạy consumer/release verification và ghi nhận sự cố.

Không chỉ xóa dòng log rồi coi sự cố đã kết thúc. Nếu secret từng được đưa vào job có thể thực thi mã không tin cậy, hãy giả định mã đó có thể đã đọc và gửi secret ra ngoài.

## 13. Checklist trước khi bật quyền publish

Trước khi bật Central publishing trong CI, kiểm tra:

**Nguồn và trigger**

- [ ] Pull request/fork chỉ chạy job không có Central token hoặc signing key.
- [ ] Không thực thi PR head trong `pull_request_target`.
- [ ] Không tin artifact từ `workflow_run` hoặc workflow PR nếu chưa xác minh nguồn gốc.
- [ ] Release chỉ chạy từ protected tag/commit đã được review.
- [ ] `workflow_dispatch` có kiểm tra ref và người chạy.

**Quyền và secret**

- [ ] CI token có quyền tối thiểu theo từng job.
- [ ] Central token nằm trong protected environment/variable scope.
- [ ] Signing key và passphrase chỉ được cấp cho bước cần ký.
- [ ] Không truyền secret qua command-line argument hoặc in ra log.
- [ ] Repository secrets không được tham chiếu trong verify job.
- [ ] Có người review/phê duyệt release theo quy trình.

**Runner, cache và artifact**

- [ ] Runner untrusted tách khỏi runner release.
- [ ] Release job dùng runner sạch hoặc ephemeral.
- [ ] Cache PR không được restore vào release job.
- [ ] Không upload `settings.xml`, keyring, `.env` hoặc home directory có secret.
- [ ] Artifact release gắn với tag/commit và checksum.
- [ ] Action bên thứ ba được pin bằng full commit SHA và review.

**Publish và hậu kiểm**

- [ ] Release job build từ đúng tag/commit đã bảo vệ.
- [ ] POM, GAV, JAR, sources/Javadoc và chữ ký đã được kiểm tra.
- [ ] Central deployment được theo dõi đến trạng thái cuối.
- [ ] Consumer verification chạy độc lập, không cần secret ghi.
- [ ] Có quy trình rotate/revoke token và xử lý key compromise.

## 14. Bài tập thực hành

Một repository có workflow GitHub Actions như sau:

- `pull_request` chạy `mvn verify`.
- Job verify nhận `CENTRAL_USERNAME`, `CENTRAL_PASSWORD` và GPG passphrase ở cấp workflow.
- Workflow có trigger `pull_request_target`.
- Khi PR được mở, workflow checkout commit của PR rồi chạy Maven.
- Job publish dùng cùng self-hosted runner với job verify.
- Một workflow `workflow_run` tải artifact từ PR rồi chạy script đóng gói release.
- `GITHUB_TOKEN` có `contents: write` cho toàn workflow.
- Tag release không có ruleset bảo vệ.

Hãy xác định:

1. Những đường nào có thể làm lộ Central token hoặc signing key?
2. Vì sao `pull_request_target` kết hợp checkout PR head nguy hiểm?
3. Vì sao artifact từ PR không được thực thi trong `workflow_run` có quyền cao?
4. Cần giới hạn `GITHUB_TOKEN` như thế nào?
5. Cần tách runner và cache ra sao?
6. Release job cần những điều kiện nào trước khi nhận secret?
7. Nếu token đã xuất hiện trong log, cần thực hiện các bước nào?

**Gợi ý:** Bỏ secret khỏi workflow/job verify; dùng `pull_request` cho kiểm tra không secret; không checkout/execute PR head trong `pull_request_target`; không chạy artifact untrusted trong workflow đặc quyền; đặt quyền token tối thiểu; tách runner release; dùng protected tag và protected environment có reviewer; rotate token và đánh giá signing key nếu nghi ngờ lộ.

Một pipeline phát hành an toàn không dựa vào việc contributor có ý định tốt. **Mọi mã chưa được review đều có thể thực thi lệnh trong runner; vì vậy hãy giới hạn quyền mặc định, giữ secret ngoài job kiểm tra, bảo vệ tag/environment và chỉ cấp Central token cùng signing key cho release job đã được kiểm soát.**

## Tài liệu tham khảo chính thức

- [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — quyền token, action, runner và các ranh giới tin cậy.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions) — phạm vi và cách sử dụng secret.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows) — khác biệt giữa pull_request, pull_request_target, push và workflow_run.
- [GitHub Actions — Managing environments for deployment](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment) — required reviewers và deployment branch/tag rules.
- [GitHub Actions — Workflow permissions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication) — giới hạn quyền của GITHUB_TOKEN.
- [GitLab CI/CD — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/) — bảo vệ pipeline và dữ liệu đầu vào.
- [GitLab CI/CD — Protected variables](https://docs.gitlab.com/ci/variables/#protect-a-cicd-variable) — giới hạn biến bí mật theo protected refs.
- [GitLab CI/CD — Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/) — giới hạn người được phép deploy.
- [GitLab CI/CD — CI job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) — quyền và allowlist của CI_JOB_TOKEN.
