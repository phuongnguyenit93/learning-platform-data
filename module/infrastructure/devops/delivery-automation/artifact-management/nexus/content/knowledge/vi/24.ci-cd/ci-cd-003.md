# Dùng danh tính chỉ đọc cho kiểm thử pull request

## 1. Bối cảnh và mục tiêu

Một nhóm phát triển dùng Sonatype Nexus Repository làm nguồn dependency thống nhất. CI chạy lint, unit test, integration test và build khi có pull request (PR). Runner cần tải package từ Maven, npm, PyPI, NuGet hoặc Docker registry nội bộ.

Một cách triển khai thiếu an toàn là cấp cho mọi job một tài khoản Nexus có quyền publish để dùng chung. PR có thể thay đổi source, build script, workflow, dependency hook, Dockerfile hoặc test harness. Mã chạy trong job có thể đọc biến môi trường và file cấu hình mà runner được cấp. Nếu credential có quyền add, edit, delete hoặc quản trị repository, một PR không đáng tin cậy có thể gây thay đổi ngoài mục đích kiểm thử.

Bài này thiết kế **danh tính chỉ đọc dành riêng cho kiểm thử pull request**. Danh tính chỉ truy cập repository cần thiết để tải dependency và metadata phục vụ test. Nó không có quyền publish, thay đổi cấu hình hoặc xóa artifact.

Bài thuộc chương **CI/CD** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **dùng danh tính chỉ đọc cho kiểm thử pull request**.

Sau bài này, bạn có thể:
1. Xác định quyền Nexus tối thiểu cho PR test job.
2. Phân biệt browse và read, đồng thời cấp đúng quyền download.
3. Chọn group/proxy endpoint thay vì cấp quyền ghi vào hosted.
4. Tạo service identity/token riêng cho workload CI.
5. Tách credential của PR, main build và release pipeline.
6. Hiểu giới hạn secret của PR từ fork trên GitHub Actions.
7. Tránh chuyển Nexus secret vào workflow chạy mã không đáng tin.
8. Kiểm chứng positive/negative authorization bằng HTTP và package manager.
9. Kiểm tra cache, credential helper và log để tránh kết luận sai.
10. Xây dựng quy trình rotation, audit và xử lý khi PR job làm lộ token.

> Ví dụ Nexus URL, repository, role, workflow và secret name trong bài là minh họa. Tên privilege phụ thuộc Nexus version, format và repository đã tạo. Kiểm tra privilege thực tế trên instance. GitHub Actions là ví dụ cụ thể; cùng nguyên tắc least privilege áp dụng cho GitLab CI, Jenkins, Azure Pipelines và CI runner khác.

## 2. Vì sao PR cần danh tính riêng?

### 2.1. PR chạy mã do tác giả PR đề xuất

Một PR có thể thay đổi:
- Build script và test script.
- Pipeline YAML/workflow.
- Dependency manifest và package lifecycle hook.
- Dockerfile/build container.
- Plugin, compiler hoặc test harness.
- Cấu hình tải artifact và registry endpoint.

Mã này có thể chạy trên runner có network và biến môi trường của job. Vì vậy, bất kỳ token nào được đưa vào job cần được xem như có thể bị mã trong job đọc hoặc sử dụng.

### 2.2. Rủi ro khi dùng publisher token trong PR

Giả sử CI dùng một Nexus identity có quyền:

~~~text
maven-public: read
maven-releases: add, edit, delete
npm-hosted: add, edit, delete
repository administration: update
~~~

PR job chỉ cần tải Maven dependency, nhưng token có thêm quyền publish. Nếu mã PR bị lợi dụng để lấy token, hậu quả có thể gồm:
- Publish package giả vào hosted repository.
- Thay artifact cùng path nếu deployment policy cho phép.
- Xóa component cần cho build hoặc rollback.
- Thay đổi cấu hình repository nếu có admin privilege.
- Truy cập repository khác được gán cho cùng identity.
- Làm nhiễu audit vì nhiều job cùng dùng một identity.

PR test job chỉ cần resolve dependency thì không cần quyền publisher hoặc administrator.

### 2.3. Tách identity theo vòng đời pipeline

| Loại job | Mục đích | Nexus identity |
| --- | --- | --- |
| Pull request validation | Resolve dependency, build, test | Read-only PR identity |
| Main branch build | Resolve dependency, build package | Read-only build identity |
| Release publish | Upload package đã được duyệt | Publisher identity |
| Promotion/release management | Promote artifact giữa hosted repos | Release manager identity |
| Cleanup/retention | Xóa artifact hết hạn | Operator/retention identity |

Tách identity giới hạn tác động khi job, runner hoặc token bị xâm nhập. Nó cũng giúp audit biết credential được dùng cho mục đích nào.

## 3. Chọn endpoint cho PR

### 3.1. Consumer dùng group hoặc proxy đã được duyệt

Một cấu trúc Maven minh họa:

~~~text
maven-releases       hosted
maven-snapshots      hosted
maven-central        proxy
maven-pr-validation group
  - maven-releases
  - maven-central
~~~

PR runner dùng một URL:

~~~text
https://nexus.example.internal/repository/maven-pr-validation/
~~~

Group tạo endpoint cho consumer. Pipeline không cần biết tất cả member. Nếu PR không cần dependency nội bộ, group chỉ nên chứa proxy upstream được duyệt. Nếu cần package private, chỉ đưa hosted member phù hợp vào group.

### 3.2. Quyền group và direct member khác nhau

Quyền trên group có phạm vi khi request đi qua group endpoint. Nó không tự cấp quyền truy cập trực tiếp member URL.

- Read trên maven-pr-validation cho phép tải nội dung qua group.
- Nó không mặc nhiên cho phép gọi trực tiếp maven-releases.
- Nếu workflow trỏ thẳng vào hosted member, identity cần privilege riêng trên member.

Vì vậy, cấu hình package manager phải dùng đúng group URL. Không cấp read trên tất cả hosted member chỉ để chữa lỗi vì job đang dùng sai endpoint.

Nguồn: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html).

### 3.3. Không dùng group làm endpoint publish

Group phục vụ truy cập tổng hợp. Release pipeline upload vào hosted repository theo endpoint cụ thể và publisher identity riêng.

~~~text
PR resolve:     /repository/maven-pr-validation/
Release upload: /repository/maven-releases/
~~~

Không đưa publisher credential vào PR workflow chỉ để dùng chung script.

### 3.4. Lập danh sách nội dung cần đọc

Trước khi tạo role, xác định:
- Format: Maven, npm, Docker, PyPI, NuGet hoặc Raw.
- Repository/group cần đọc.
- Dependency public hay private.
- Client cần download hay browse/search metadata.
- Có cần nhiều group theo môi trường không.
- Endpoint có chứa snapshot hoặc package chưa được duyệt không.

PR identity càng ít repository thì phạm vi tác động khi lộ càng nhỏ.

## 4. Browse và read trong Nexus

### 4.1. Read cho phép tải artifact

Nexus phân biệt repository content actions:

| Action | Ý nghĩa |
| --- | --- |
| read | Tải nội dung qua client, REST hoặc HTTP |
| browse | Xem nội dung trong UI Browse/search; không thay thế quyền download |
| add | Thêm nội dung |
| edit | Sửa nội dung bằng request được hỗ trợ |
| delete | Xóa nội dung |

PR package manager thường cần **read**. Browse chỉ cần khi workflow thực sự dùng search/browse endpoint hoặc operator cần UI Browse.

Nguồn: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html) và [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html).

### 4.2. Không nhầm browse với read

Một role chỉ có browse có thể xem metadata hoặc nội dung trong UI nhưng package manager không tải được artifact. Ngược lại, read có thể tải qua client mà không cấp UI Browse navigation.

Nếu Maven/npm báo 403 khi resolve:
1. Xác định request là metadata hay binary.
2. Kiểm tra identity.
3. Kiểm tra read trên group endpoint.
4. Không vội thêm wildcard hoặc add/edit.
5. Thử cùng request bằng account lab có đúng read privilege.

### 4.3. Search có nuance theo version

Sonatype ghi nhận lịch sử: Nexus 3.57.0 yêu cầu repository read cho search trong một số trường hợp; từ 3.76.0, search được khôi phục để không còn đòi read như trước. Nếu job chỉ cần search metadata nhưng không download, kiểm tra version và privilege cụ thể. Không dùng role mẫu cũ mà không test lại.

### 4.4. Privileges có tính cộng dồn

Nexus privilege cấp quyền, không phải deny rule. Nếu user có read trên group và role khác cấp wildcard cho hosted repository, quyền rộng vẫn có hiệu lực.

Khi PR identity có thể upload ngoài dự kiến:
- Kiểm tra tất cả role trực tiếp.
- Kiểm tra role lồng nhau.
- Kiểm tra external group mapping.
- Kiểm tra default/anonymous role.
- Tìm wildcard privilege.
- Gỡ privilege rộng tại role nguồn.

Không cố tạo role read-only khác để phủ định quyền add/delete đã được cấp.

## 5. Tạo PR identity trong Nexus

### 5.1. Dùng service account riêng cho workload

Không dùng tài khoản cá nhân của developer cho CI. Tạo service identity có tên mô tả job:

~~~text
ci-pr-maven-reader
ci-pr-node-reader
ci-pr-container-puller
~~~

Identity riêng theo workload/format giúp audit request dễ hiểu, rotate một token không ảnh hưởng pipeline khác, cấp đúng repository scope và gắn owner/lifecycle.

### 5.2. Service Account Tokens

Sonatype Service Account Tokens được giới thiệu từ Nexus Repository **3.97.0** trong các sản phẩm/deployment được hỗ trợ. Đây là token có tên, gắn role, có thể đặt expiration và dành cho automation/CI/CD.

Self-hosted cần administrator bật Service Account Realm trong Security > Realms. Nexus Cloud có realm do Sonatype quản lý. Token hiển thị một lần khi tạo; phải lưu ngay vào secret manager. Basic authentication dùng tên service account làm username và token làm password có tiền tố sat. Bearer có thể dùng nếu format/client hỗ trợ.

Nguồn: [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

Nếu Nexus chưa hỗ trợ service account tokens, dùng cơ chế identity được phiên bản đó hỗ trợ; không giả định tính năng 3.97 có trên bản cũ. Tránh dùng admin/password cá nhân làm phương án thay thế.

### 5.3. Role read-only mẫu

~~~text
Role: ci-pr-artifact-reader

Privileges:
  - repository-view:maven2:maven-pr-validation:read
  - repository-view:npm:npm-pr-validation:read
  - repository-view:docker:docker-pr-pull:read
~~~

Đây là biểu diễn dễ đọc, không phải cú pháp import role. Chọn repository view privilege thực tế trong Nexus UI/API. Chỉ thêm browse nếu use case cần.

Không thêm:
- add
- edit
- delete
- repository-admin
- nx-admin
- repository administration
- quyền quản lý user/role/realm/script/task

Nếu role dùng nhiều format, xác minh từng repository/client. Một privilege Docker read không cấp Maven read.

### 5.4. Kiểm tra effective permissions

Sau khi gán role:
1. Dùng account/service account PR.
2. Tải dependency qua group.
3. Thử publish vào hosted lab.
4. Thử PUT hoặc DELETE trong repository lab.
5. Kiểm tra quyền UI/API quản trị.
6. Kiểm tra role lồng nhau/wildcard.
7. Dùng account test sạch, không tái sử dụng credential admin.

PR identity đạt yêu cầu khi read cần thiết thành công và mọi write/admin action ngoài phạm vi bị từ chối.

## 6. Có nên đưa secret vào PR job?

### 6.1. Public dependency: ưu tiên không cần secret

Nếu PR chỉ cần dependency public, cân nhắc:
- Nexus proxy/group cho public dependencies.
- Anonymous read cho đúng repository public nếu policy cho phép.
- Egress allowlist để runner chỉ truy cập Nexus.
- Không đưa token vào PR job.

Anonymous access chỉ phù hợp khi nội dung thực sự public. Không bật anonymous trên group chứa private hosted member. Test bằng client không credential để chứng minh đường truy cập public.

### 6.2. Private dependency: token chỉ dành cho PR đáng tin cậy

Nếu PR cần private dependency, có thể cần read-only credential. Trước khi cấp:
- Xác định PR đến từ branch nội bộ hay fork.
- Xác định ai có quyền sửa workflow/build script.
- Kiểm soát approval và runner isolation.
- Token chỉ read trên repository cần thiết.
- Token không dùng cho endpoint publish.
- Xem xét token ngắn hạn/ephemeral nếu nền tảng hỗ trợ.

Read-only token vẫn là secret: mã PR có thể lấy token và dùng ngoài job để tải toàn bộ nội dung mà role cho phép. Read-only giảm hậu quả, không loại bỏ rủi ro lộ dữ liệu private.

### 6.3. PR từ fork: không inject Nexus token mặc định

PR từ fork thường là mã do contributor bên ngoài kiểm soát. Workflow có thể chạy code của PR, package hook, test script và build tools. Nếu token Nexus được truyền vào environment, code có thể đọc token và gửi ra ngoài.

Với GitHub Actions, workflow chạy trên pull_request từ fork mặc định nhận GITHUB_TOKEN read-only và không nhận repository secrets. Tuy nhiên, đây không bảo vệ một Nexus token mà workflow chủ động inject từ secret hoặc lấy qua một bước khác.

Nguyên tắc:
- Không truyền Nexus secret vào job chạy code từ fork.
- Public dependencies nên dùng anonymous access có giới hạn hoặc proxy không cần secret.
- Private dependencies cần quy trình tin cậy khác: PR nội bộ được kiểm soát, maintainer-run workflow hoặc job tách biệt chỉ tải artifact cần thiết.
- Không bật write token/secrets cho fork PR như cách chữa build lỗi.
- Không checkout/execute mã fork trong privileged workflow.

Nguồn: [GitHub fork PR settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [Compromised Runners](https://docs.github.com/en/actions/concepts/security/compromised-runners).

### 6.4. Cẩn trọng với pull_request_target

GitHub pull_request_target chạy workflow theo context base repository và có thể có quyền/secrets cao hơn pull_request. Nó hữu ích cho metadata/label/comment tasks có kiểm soát, nhưng nguy hiểm nếu checkout và chạy code do fork gửi lên trong cùng privileged job.

Không:
- Dùng pull_request_target rồi checkout head của fork.
- Chạy script/test/build từ PR fork trong job có Nexus secrets.
- Nạp file cấu hình do fork tạo vào script có quyền.
- Tải action/script không tin cậy rồi chạy với credential.
- Dùng cache chung chứa secret hoặc dữ liệu private cho job không tin cậy.

Nguồn: [Securely Using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).

## 7. Ví dụ GitHub Actions

### 7.1. Public dependency qua anonymous Nexus group

Nếu repository/group được cho phép anonymous read, workflow PR có thể không cần Nexus credential:

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Maven mirror
        run: |
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings>
            <mirrors>
              <mirror>
                <id>nexus-pr</id>
                <mirrorOf>*</mirrorOf>
                <url>https://nexus.example.internal/repository/maven-pr-public/</url>
              </mirror>
            </mirrors>
          </settings>
          EOF

      - name: Test
        run: ./mvnw -B verify
~~~

Mẫu này giả định endpoint public/read được từ runner và certificate trust hợp lệ. Nếu repository private, không đổi sang publisher token để làm workflow chạy.

### 7.2. Private dependency trong PR nội bộ đáng tin cậy

Nếu tổ chức cho phép PR từ branch nội bộ nhận read-only secret, tách job/condition theo event và trust policy. Workflow có thể dùng secret reference được inject bởi CI platform:

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-private-dependencies:
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Configure private Maven mirror
        env:
          NEXUS_USER: (inject NEXUS_PR_READ_USER secret here)
          NEXUS_TOKEN: (inject NEXUS_PR_READ_TOKEN secret here)
        run: |
          test -n "$NEXUS_USER"
          test -n "$NEXUS_TOKEN"
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<EOF
          <settings>
            <servers>
              <server>
                <id>nexus-pr</id>
                <username>$NEXUS_USER</username>
                <password>$NEXUS_TOKEN</password>
              </server>
            </servers>
            <mirrors>
              <mirror>
                <id>nexus-pr</id>
                <mirrorOf>*</mirrorOf>
                <url>https://nexus.example.internal/repository/maven-pr-private/</url>
              </mirror>
            </mirrors>
          </settings>
          EOF
          chmod 600 "$HOME/.m2/settings.xml"

      - name: Test
        run: ./mvnw -B verify
~~~

Placeholder trong env cần được thay bằng cú pháp secret reference chính thức của CI platform. Đây là minh họa, cần review kỹ trước khi dùng. Condition kiểm tra fork origin chỉ là một lớp phân biệt nguồn PR; nó không tự chứng minh branch nội bộ hoặc contributor là đáng tin. Người có quyền tạo branch có thể vẫn sửa workflow/test script. Secret được inject vào job có thể bị mã chạy trong job đọc.

Với workflow có mức tin cậy cao:
- Chỉ chạy private-dependency job sau approval/merge vào branch được bảo vệ.
- Tách validation không secret cho fork khỏi job lấy private dependency.
- Dùng runner ephemeral, không tái sử dụng workspace/cache nhạy cảm.
- Tách environment/secret có reviewer protection.
- Pin action về commit SHA theo policy.
- Giới hạn network egress và token scope.
- Có rotation/revocation plan.

### 7.3. Release publish chỉ chạy trên protected branch/tag

Publisher credential chỉ xuất hiện ở workflow release riêng:

~~~yaml
name: release-publish

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  publish:
    environment: production-release
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Build
        run: ./mvnw -B verify

      - name: Publish to Nexus
        env:
          NEXUS_PUBLISH_USER: (inject protected NEXUS_PUBLISH_USER secret)
          NEXUS_PUBLISH_TOKEN: (inject protected NEXUS_PUBLISH_TOKEN secret)
        run: |
          test -n "$NEXUS_PUBLISH_USER"
          test -n "$NEXUS_PUBLISH_TOKEN"
          ./mvnw -B deploy
~~~

Ví dụ cần điều chỉnh theo Maven server ID, profile và release policy thực tế. Bật environment protection, reviewer, branch/tag protection và workflow permissions. Không dùng cùng secret/value cho PR read và release publish.

### 7.4. Giới hạn của workflow mẫu

- GitHub Actions trigger policy khác theo repository visibility và organization settings.
- Fork PR mặc định không nhận repository secrets, nhưng org có thể thay đổi policy.
- permissions: contents: read giới hạn GITHUB_TOKEN, không tự giới hạn Nexus token.
- Checkout mã fork không làm secret an toàn nếu job đã inject secret.
- Không in secret không ngăn mã độc gửi secret qua network.
- Workflow snippet không thay thế threat model và review.

Xem [Workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) và [Fork PR settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository).

## 8. Cấu hình package manager dùng read-only identity

### 8.1. Maven

Maven consumer dùng group URL và thông tin xác thực read-only trong settings.xml nếu endpoint private:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-pr</id>
      <username>ci-pr-reader</username>
      <password>REDACTED_IN_EXAMPLE</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-pr</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-pr-group/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Server id phải trùng mirror id. Không đưa password rõ vào Git. Trong CI, sinh file runtime từ secret, đặt permission hạn chế và xóa sau job. Maven deploy dùng distributionManagement/server và publisher identity riêng trong release job.

### 8.2. npm

Cấu hình registry đọc qua npm group:

~~~ini
registry=https://nexus.example.internal/repository/npm-pr-group/
always-auth=true
~~~

Nếu registry private, credential cấu hình theo scope host/path trong runtime secret. Không commit token trong .npmrc. PR job chỉ cần install; không chạy npm publish bằng read identity.

npm lifecycle scripts có thể chạy mã từ dependency trong quá trình install. Với PR không đáng tin, token có thể bị đọc bởi script dependency. Dùng dependency public/anonymous hoặc tách bước có secret khỏi execution mã không tin cậy. Có thể giảm lifecycle scripts nếu build cho phép, nhưng kiểm tra tác động trước khi áp dụng.

### 8.3. Docker/OCI

PR thường chỉ cần pull image base hoặc image dependency. Cấp read trên Docker proxy/group phù hợp. Không cấp quyền push vào hosted registry.

Credential có thể lưu bằng Docker credential helper/store. Tránh ghi config.json có token thành artifact/cache. Test trên runner sạch để tránh image local cache che lỗi credential hoặc quyền.

### 8.4. Python/PyPI

pip consumer dùng index/group endpoint; chỉ cấp download/read. Không đặt upload token vào pip config. Credential dành cho twine/publish chỉ thuộc job release. Kiểm tra index URL, package source và nguy cơ dependency confusion; read-only không tự bảo đảm package đến từ nguồn đúng nếu index policy sai.

### 8.5. NuGet và các format khác

NuGet restore cần credential read theo format/client. NuGet push cần API key/publish credential riêng. Dùng token theo tài liệu version/format và test thao tác push bị từ chối cho PR identity.

## 9. Positive/negative tests cho PR identity

### 9.1. Positive test: download được

Dùng artifact đã biết trên group:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_PR_USER:$NEXUS_PR_TOKEN" \
  --output /tmp/pr-smoke-artifact.jar \
  "https://nexus.example.internal/repository/maven-pr-group/com/acme/demo/1.0/demo-1.0.jar"
~~~

Kiểm tra HTTP status, file không rỗng, checksum khớp manifest đáng tin cậy, request đi đúng group URL và access log ghi đúng PR identity.

### 9.2. Negative test: không thể upload

Trong repository lab, thử upload bằng PR identity:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --user "$NEXUS_PR_USER:$NEXUS_PR_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/maven-internal-hosted/pr-authz-test/smoke-test.txt"
~~~

Kết quả phải bị từ chối theo policy. Status phụ thuộc endpoint, reverse proxy và security configuration; kiểm tra Nexus log để xác nhận nguyên nhân authorization.

Không thử write trực tiếp trên release repository production.

### 9.3. Negative test: không thể delete

Trong repository lab, tạo test asset bằng operator identity, sau đó thử DELETE bằng PR identity. Kết quả phải bị từ chối. Nếu API cần read/browse bổ sung để xác định asset, phân biệt lỗi không tìm thấy với lỗi authorization.

### 9.4. Kiểm tra không có quyền quản trị

Đánh giá role hiệu lực:
- Không có wildcard repository privilege.
- Không có repository-admin privilege.
- Không có nx-admin.
- Không có user/role/realm management.
- Không có script execution.
- Không có delete/add/edit ngoài scope.

Kiểm tra nested roles, group mapping và anonymous/default role. Chỉ nhìn tên role ci-pr-reader là chưa đủ.

### 9.5. Ma trận nghiệm thu

| Kiểm tra | Kỳ vọng |
| --- | --- |
| GET qua group | Thành công |
| GET private asset ngoài scope | Bị từ chối |
| Browse UI/search nếu không cần | Không được cấp |
| PUT/POST upload | Bị từ chối |
| DELETE asset | Bị từ chối |
| Repository configuration update | Bị từ chối |
| User/role/realm management | Bị từ chối |
| Release publish credential | Không có trong PR job |
| Token value trong log | Không xuất hiện |
| Fork PR nhận private Nexus secret | Không |
| Runner mới tải uncached dependency | Thành công theo đúng quyền |

## 10. Cache và các bẫy kiểm chứng

### 10.1. Local cache có thể che lỗi

Maven local repository, npm cache, pip cache, Docker image cache và CI cache có thể giữ dependency đã tải. PR job có thể pass dù Nexus identity sai hoặc token đã bị revoke.

Để xác nhận credential:
- Dùng cache key riêng cho thử nghiệm.
- Dùng runner/container sạch.
- Chọn artifact chưa cache trong test repository.
- Kiểm tra Nexus access log.
- Không xóa cache dùng chung production tùy tiện.

### 10.2. CI cache không được chứa secret

Không cache settings.xml có password, .npmrc có token, Docker config.json có auth, pip.conf chứa credential, NuGet.Config có password/API key hoặc environment dump.

Nếu cache dependency, cache nội dung package không chứa credential. Kiểm tra cache key để tránh PR không tin cậy ghi dữ liệu được workflow privileged dùng lại.

### 10.3. Dependency lifecycle scripts

npm install, Maven plugin, Python build backend hoặc Docker build có thể thực thi mã. Không cho rằng “download dependency” luôn là thao tác dữ liệu thụ động. Secret trong process environment có thể bị đọc bởi plugin/hook.

Đối với PR ngoài:
- Không inject secret vào job chạy dependency code không tin cậy.
- Ưu tiên public proxy anonymous với nội dung được duyệt.
- Hoặc tách fetch private artifact sang job được bảo vệ, không chạy PR code ở đó.
- Chỉ chuyển artifact đã kiểm chứng sang job untrusted qua cơ chế an toàn, không chuyển credential.

## 11. Bảo vệ runner và network

### 11.1. Runner ephemeral

Runner dùng chung có thể còn credential, workspace, Docker config, Maven settings hoặc process từ job trước. Với PR không đáng tin:
- Ưu tiên runner ephemeral/one-job.
- Không chạy fork PR trên runner có persistent Nexus credential.
- Không mount Docker socket hoặc host credential nếu không cần.
- Xóa workspace và secret file sau job.
- Giới hạn network egress theo policy.
- Không chia sẻ cache giữa untrusted PR và release job nếu cache có thể ghi/đọc chéo.

### 11.2. Chỉ cho runner truy cập Nexus cần thiết

Network control có thể giới hạn Nexus host/port, upstream proxy được tổ chức cho phép, Git hosting và service CI cần thiết. Không cho PR job tùy ý gửi secret tới Internet khi job có credential.

Egress restriction không thay least privilege. Nếu job có quyền read private artifact, nó vẫn có thể gửi bytes artifact ra ngoài. Đánh giá cả tính nhạy cảm của package, không chỉ quyền write.

### 11.3. Không dùng credential của runner làm credential developer

PR token nên thuộc service account do CI quản lý. Không sao chép password cá nhân vào variable dùng chung. Credential độc lập có owner và lifecycle rõ hơn.

## 12. Rotation, expiry và incident response

### 12.1. Rotation định kỳ

Mỗi PR identity cần owner team, repository scope, secret reference, ngày cấp/expiry, consumer pipeline, lần kiểm tra gần nhất, rotation window và quy trình revoke.

Service Account Tokens của Nexus từ 3.97.0 hỗ trợ expiration và token named/role-scoped. Chọn expiry phù hợp; tránh Never nếu không có lý do vận hành. Token hiển thị một lần khi tạo nên phải lưu ngay trong secret store.

### 12.2. Khi token bị lộ trong PR

1. Revoke token hoặc thu hẹp quyền ngay theo incident policy.
2. Xác định token có quyền trên repository nào.
3. Xác định PR/workflow/run/runner đã tiếp cận token.
4. Kiểm tra access log từ thời điểm token được cấp.
5. Rà soát download bất thường, publish/delete và thay đổi cấu hình.
6. Tạo token mới với scope tối thiểu nếu job vẫn cần.
7. Không cấp token mới cho workflow không tin cậy trước khi khắc phục nguyên nhân.
8. Kiểm tra cache, artifact, log và fork có thể giữ secret.
9. Ghi incident evidence không chứa token value.

### 12.3. Read-only không có nghĩa rủi ro bằng không

Read-only token không thể sửa repository, nhưng có thể đọc package private trong scope, lấy source archive/internal binary, tải model/image/tài liệu nội bộ, dùng băng thông và làm lộ topology/version qua metadata.

Chỉ cấp read cho nội dung job cần và tránh secret trong fork PR. Nếu private dependency không thể truy cập an toàn trong PR từ fork, tách job/approval hoặc thiết kế test không cần private dependency.

## 13. Các mô hình triển khai CI khác

### 13.1. GitLab CI

Tách job:
- Merge request validation: read-only variable chỉ dành cho trusted internal context hoặc không có secret với fork.
- Default branch build: read-only build identity.
- Release: protected variables và publisher identity.

Dùng protected variables/runners theo policy GitLab và kiểm tra pipeline source/branch trước khi expose secret. Không chỉ dựa tên biến hoặc rule do chính PR sửa được.

### 13.2. Jenkins

Tách credential ID:
- nexus-pr-read.
- nexus-main-read.
- nexus-release-publish.

Folder/job permission và credential scope phải phù hợp. PR job không nên chạy trên node có persistent publisher credential hoặc quyền truy cập Jenkins credential store ngoài phạm vi. Scripted pipeline do PR kiểm soát có thể đọc credential được bind vào step; masking không ngăn exfiltration.

### 13.3. Azure Pipelines và runner khác

Dùng service connection/variable group riêng, branch/environment checks, protected resource approvals và job identity. Chỉ authorize secret variable group cho pipeline/job cần thiết. Kiểm tra fork build có nhận protected resource không theo cấu hình thực tế.

### 13.4. Quy tắc chung

Dù CI platform nào:
- Tách PR, main build và release identity.
- Không đưa publisher secret vào untrusted PR.
- Read-only token chỉ cho group cần thiết.
- Runner không tin cậy không chia sẻ state với privileged runner.
- Mọi quyền có positive và negative test.
- Rotation/audit có owner.
- Không để log/cache/artifact lưu credential.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xác minh |
| --- | --- | --- |
| Maven/npm restore trả 401 | Secret thiếu/sai, auth scheme hoặc token hết hạn | Kiểm tra secret reference, service account và realm |
| Restore trả 403 | Có identity nhưng thiếu read trên group | Role và repository-view read |
| Browse UI không hiện nhưng Maven resolve được | Có read mà không có browse | Có thể là thiết kế đúng |
| Browse được nhưng restore thất bại | Chỉ có browse, thiếu read | Test download bằng client |
| PR upload được package | Add/edit hoặc wildcard được cấp từ role khác | Effective role và negative test |
| Direct hosted URL bị 403 nhưng group URL thành công | Quyền chỉ cấp trên group | Kiểm tra request endpoint |
| Fork PR không lấy được private dependency | Secrets không được truyền theo default policy | Tách trusted job/approval hoặc anonymous public proxy |
| Fork PR vẫn nhận Nexus token | Workflow chủ động inject token hoặc policy đã mở | Kiểm tra event, secret scope và audit |
| PR job làm lộ token | Secret có mặt trong job chạy mã untrusted | Revoke, audit, isolate runner |
| Build pass dù token sai | Local/CI cache đã có dependency | Dùng runner/cache sạch và uncached artifact |
| Release job dùng read-only token | Secret/credential mapping sai | Publish smoke test và release configuration |
| 401 sau rotation | Runner vẫn dùng secret cũ | Secret rollout, runner/cache và token metadata |
| Token read-only vẫn đọc package nhạy cảm | Group scope quá rộng | Tách group/repository và token scope |
| Client truy cập Internet trực tiếp | Mirror/index chưa ép qua Nexus | Verbose client log và egress policy |
| Docker pull pass sau revoke | Image đã cache hoặc anonymous access | Runner sạch, image digest mới và test không credential |

### 14.1. Runbook điều tra nhanh

1. Xác định PR là internal branch hay fork.
2. Xác định event/trigger và workflow file thực sự chạy.
3. Kiểm tra job có nhận Nexus secret hay không.
4. Xác định Nexus identity, token name/ID và role.
5. Xác định endpoint: group hay direct member.
6. Kiểm tra read/browse/add/edit/delete và wildcard.
7. Chạy test bằng runner sạch và cache trống.
8. Kiểm tra Nexus access log, HTTP status và request identity.
9. Nếu token có thể lộ, revoke và rà soát audit.
10. Tách private dependency job khỏi untrusted PR nếu không thể bảo vệ secret.

Không yêu cầu contributor gửi token/password để debug. Chỉ cần secret reference, role, endpoint đã bỏ credential, timestamp, status và run ID.

## 15. Bài thực hành: thiết lập PR reader và chứng minh không có quyền ghi

### 15.1. Bối cảnh lab

Nexus lab có:

~~~text
maven-pr-group       (group)
maven-pr-hosted      (hosted, test nội bộ)
maven-releases       (hosted, release)
npm-pr-group         (group)
~~~

Tạo service identity:

~~~text
ci-pr-reader
Role: ci-pr-read-only
~~~

Role chỉ có read trên các group cần thiết. Publisher identity được giữ riêng cho release lab.

### 15.2. Phần A — Tạo role

1. Tạo role ci-pr-read-only.
2. Thêm repository-view read trên maven-pr-group.
3. Thêm npm-pr-group read nếu pipeline cần npm.
4. Không thêm add/edit/delete.
5. Không thêm repository administration hoặc system administration.
6. Kiểm tra role lồng nhau và external group mapping.
7. Tạo service account/user riêng và gán role.

Nếu Nexus hỗ trợ Service Account Tokens trên version đang chạy, tạo token gắn role và expiry phù hợp. Nếu không, dùng cơ chế identity được hỗ trợ và ghi rõ version.

### 15.3. Phần B — Cấu hình consumer

Cấu hình Maven mirror tới maven-pr-group. Dùng anonymous access nếu repository public được duyệt; nếu private, cấp secret chỉ cho trusted context được phép.

Chạy dependency resolution trên runner sạch. Xác minh request xuất hiện trong Nexus log dưới đúng identity.

### 15.4. Phần C — Negative tests

Dùng repository test:
1. GET artifact qua group: phải thành công.
2. PUT file vào maven-pr-hosted: phải bị từ chối.
3. DELETE test asset: phải bị từ chối.
4. Thay đổi repository configuration: phải bị từ chối.
5. Mở giao diện Security/Users: không có quyền quản trị.
6. Truy cập direct hosted URL: không được cấp quyền chỉ từ group.

Ghi HTTP response và kiểm tra log; không chỉ dựa vào job exit code.

### 15.5. Phần D — PR fork threat test

Trong repository test:
1. Tạo PR từ fork.
2. Xác nhận workflow chạy không nhận Nexus secret.
3. Thêm test step chỉ ghi nhận secret variable có tồn tại hay không, không in giá trị.
4. Xác nhận private PR token không tồn tại trong environment của job fork.
5. Xác nhận job vẫn có thể dùng public dependency route nếu cấu hình.
6. Thử private dependency: workflow phải chuyển sang trusted/approval process thay vì inject publisher token.
7. Kiểm tra pull_request_target không checkout/chạy mã fork cùng secret.

Không đưa giá trị secret vào code test, log hoặc commit.

### 15.6. Phần E — Kiểm tra release separation

1. Chạy PR validation với read-only identity.
2. Xác nhận publisher secret không khai báo trong PR job.
3. Chạy release workflow riêng trong protected environment.
4. Publish vào hosted release lab bằng publisher identity.
5. Xác minh PR identity không thể thực hiện cùng lệnh publish.
6. Ghi log/audit và credential name.

### 15.7. Phiếu bằng chứng

~~~text
Nexus version/edition:
CI platform:
PR event/source:
Nexus repository groups:
PR service identity:
Role:
Token name/expiry (không ghi token):
Group read test:
Direct member test:
Upload negative test:
Delete negative test:
Admin privilege negative test:
Anonymous/public dependency result:
Fork PR secret availability:
Trusted PR secret policy:
Runner type/ephemeral:
Cache state:
Release publisher identity:
Nexus access log reference:
HTTP status and timestamp:
Reviewer/owner:
~~~

### 15.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Identity tách biệt | PR reader và release publisher khác nhau |
| Repository scope tối thiểu | Chỉ group cần cho dependency |
| Read được cấp đúng | Client tải artifact qua group |
| Browse chỉ cấp khi cần | Không dùng browse thay read |
| Không có write | Add/edit bị từ chối |
| Không có delete | Delete bị từ chối |
| Không có admin | Repository/system administration bị từ chối |
| Group/direct member rõ ràng | URL và privilege được kiểm tra riêng |
| Fork PR không có Nexus secret | Workflow test chứng minh |
| Private dependency có trust boundary | Approval hoặc trusted job rõ ràng |
| Cache test sạch | Chứng minh request thực sự tới Nexus |
| Release credential tách riêng | Chỉ protected release job sử dụng |
| Secret không rò | Log/cache/artifact không chứa token |
| Audit có owner | Run ID, identity, endpoint, status và thời gian |

## 16. Câu hỏi tự đánh giá

1. Vì sao PR test job chỉ cần quyền đọc dependency?
2. Read và browse trong Nexus khác nhau thế nào?
3. Read trên group có cho phép truy cập direct member URL không?
4. Vì sao quyền Nexus được cộng dồn qua nhiều role?
5. Một read-only token vẫn có thể gây rủi ro gì nếu bị lộ?
6. Vì sao fork PR không nên nhận Nexus secret dù GITHUB_TOKEN mặc định read-only?
7. pull_request_target có rủi ro gì khi workflow chạy code từ fork?
8. Vì sao public dependency qua anonymous proxy có thể an toàn hơn inject secret vào fork job?
9. Khi nào cần trusted/approved job để tải private dependency?
10. Vì sao publisher token phải tách khỏi PR identity?
11. Local cache có thể khiến test credential sai cho kết quả pass như thế nào?
12. Làm sao chứng minh PR identity không có quyền add/edit/delete?
13. Vì sao không nên dùng credential cá nhân developer cho CI?
14. Khi token bị lộ, cần revoke và audit những gì?
15. Bằng chứng nào xác nhận release publish chỉ chạy trong protected context?

**Tiêu chí hoàn thành:** người học thiết kế được PR identity riêng có quyền read tối thiểu qua group/proxy, không có quyền publish/delete/admin; cấu hình pipeline không chuyển secret vào PR fork không đáng tin; tách publisher identity sang protected release job; và chứng minh hành vi bằng positive/negative authorization test, cache sạch cùng audit evidence.
