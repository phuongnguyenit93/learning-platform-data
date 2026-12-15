# Xử lý cache, artifact, biến bí mật và runner gây lỗi pipeline

## 1. Mục tiêu và bối cảnh

Một pipeline có thể chạy ổn định trong nhiều tuần rồi đột nhiên thất bại sau khi thay dependency, cập nhật image, rotate secret hoặc thay đổi hạ tầng runner. Có build bị treo ở bước cài package, build khác không tìm thấy file được tạo ở step trước, bước deploy nhận biến môi trường rỗng, hoặc step nằm mãi trong hàng đợi vì không có runner phù hợp.

Các lỗi này thường tập trung vào bốn thành phần:

- **Cache:** dữ liệu tạm để giảm thời gian tải và cài dependencies.
- **Artifact:** file đầu ra của một step cần được chuyển sang step khác hoặc lưu để tải xuống.
- **Variables và secrets:** cấu hình, token, key và thông tin xác thực được đưa vào môi trường build.
- **Runner:** môi trường thực thi step, gồm cloud runner của Atlassian và self-hosted runner do tổ chức vận hành.

Chẩn đoán đúng đòi hỏi phân biệt vai trò của từng thành phần. Cache không phải nơi lưu artifact lâu dài; artifact không tự động thay thế registry; secured variable không phải kho secret manager hoàn chỉnh; runner online cũng chưa chắc đáp ứng labels hoặc đủ tài nguyên cho step.

Bài thuộc chương **Xử lý sự cố** của module **COLLABORATION_BITBUCKET**. Module hướng dẫn cộng tác phát triển qua workspace, repository Git, branch, pull request và code review; người học áp dụng merge checks, Bitbucket Pipelines, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.

Sau bài học, bạn có thể:

1. Phân biệt cache, artifact, variables/secrets và runner trong Bitbucket Pipelines.
2. Xác định vì sao cache không được restore, không được lưu hoặc gây lỗi dependency.
3. Chẩn đoán artifact bị thiếu, sai đường dẫn, hết hạn hoặc không được tải vào step.
4. Kiểm tra variable scope, precedence, deployment environment và secured values.
5. Bảo vệ secrets, xử lý credential bị lộ và dùng OIDC khi phù hợp.
6. Kiểm tra runner status, labels, concurrency, queue, host resources và network.
7. Xử lý lỗi Docker service, memory, timeout và build container.
8. Đọc build log và runner log theo đúng nguồn, không làm lộ dữ liệu nhạy cảm.
9. Áp dụng quy trình khắc phục theo từng lớp và xác nhận pipeline chạy lại an toàn.

> **Phạm vi:** Bitbucket Pipelines là dịch vụ CI/CD của **Bitbucket Cloud**. Bitbucket Data Center không có Bitbucket Pipelines native; nếu repository chạy Jenkins, Bamboo hoặc CI khác thì áp dụng nguyên tắc cache/artifact/secret/runner tương ứng của chính CI đó. Menu, giới hạn và yêu cầu runner có thể thay đổi theo plan và release; kiểm tra tài liệu Atlassian hiện hành trước khi thay đổi production.

## 2. Hiểu bốn thành phần thường gây lỗi

### 2.1. Cache

Cache lưu dependencies hoặc dữ liệu có thể tái tạo, ví dụ npm download cache, Maven repository, Gradle cache hoặc pip cache. Pipeline có thể restore cache ở đầu build và dùng lại dữ liệu đó để tiết kiệm thời gian.

Cache là dữ liệu **có thể mất hoặc bị xóa**. Build phải vẫn chạy được khi cache trống, hết hạn hoặc không được restore.

### 2.2. Artifact

Artifact là file được tạo ra trong step, ví dụ:

- Binary hoặc package đã build.
- Test reports, coverage reports.
- File manifest, checksum hoặc release metadata.
- Log/debug bundle được giữ lại khi step thất bại.

Artifact có thể được chia sẻ giữa các step, tải từ trang kết quả pipeline hoặc gửi sang hệ thống lưu trữ riêng.

### 2.3. Variables và secrets

Variables cung cấp cấu hình như endpoint, branch name, build number, environment name và credential. Một số variables là mặc định của Pipelines; một số do workspace/repository/deployment admin định nghĩa.

**Secured variables** được mã hóa và được che trong build logs theo cơ chế masking. Dù vậy, script vẫn có thể làm lộ secret qua cách in, biến đổi, ghi file hoặc gửi ra ngoài.

### 2.4. Runner

Runner nhận step và thực thi script. Có hai nhóm:

- **Atlassian-hosted runner:** hạ tầng thực thi do Bitbucket Cloud cung cấp.
- **Self-hosted runner:** máy Linux, Windows hoặc macOS do tổ chức vận hành, đăng ký vào workspace/repository.

Self-hosted runner cho phép dùng network, công cụ hoặc hạ tầng riêng, nhưng đội vận hành phải chịu trách nhiệm về máy host, Docker, disk, memory, network, patching, logs và availability.

### 2.5. Bảng phân biệt nhanh

| Thành phần | Mục đích | Vòng đời | Dấu hiệu lỗi thường gặp |
| --- | --- | --- | --- |
| Cache | Tăng tốc tải/cài dependencies | Tạm thời, có thể expire/clear | Cache miss, stale dependency, cache không được lưu. |
| Artifact | Chuyển file đầu ra giữa steps hoặc tải về | Có giới hạn kích thước và retention | File không tồn tại, sai path, không download, expired. |
| Variable/secret | Cấu hình và xác thực | Theo scope và policy | Variable rỗng/sai value, thiếu scope, token expired, secret bị lộ. |
| Runner | Thực thi step | Theo trạng thái và capacity của runner | Offline, disabled, label mismatch, queue, OOM, network failure. |

## 3. Quy trình chẩn đoán tổng thể

### 3.1. Thu thập thông tin trước khi sửa

Ghi lại:

1. Repository, branch, commit SHA và pipeline/build number.
2. Step thất bại và timestamp.
3. Error message đầu tiên có ý nghĩa; không chỉ lấy dòng script failed.
4. Step chạy trên cloud runner hay self-hosted runner.
5. Runner name/UUID/status và labels nếu có.
6. Những thay đổi gần đây: lockfile, cache key, artifact path, YAML, variable, secret, runner image hoặc host.
7. Build trước đó thành công gần nhất và khác biệt giữa hai commit.

Không xóa cache, rotate toàn bộ secrets hoặc restart mọi runner ngay khi thấy pipeline đỏ. Trước tiên xác định lỗi thuộc cache, artifact, secret hay runner.

### 3.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Pipeline step thất bại hoặc chờ"] --> B{"Step đã được runner nhận?"}
    B -->|No| C["Kiểm tra runner status, labels, queue và capacity"]
    B -->|Yes| D{"Lỗi ở build setup / dependency?"}
    D -->|Yes| E["Kiểm tra cache path, key, expiry và kích thước"]
    D -->|No| F{"Step sau không thấy file?"}
    F -->|Yes| G["Kiểm tra artifact path, upload/download, size và expiry"]
    F -->|No| H{"Variable rỗng hoặc auth bị từ chối?"}
    H -->|Yes| I["Kiểm tra scope, precedence, deployment và secret/OIDC"]
    H -->|No| J["Kiểm tra build logs, Docker/service memory, network và timeout"]
    C --> K["Khắc phục một nguyên nhân, chạy lại step thử"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L{"Pipeline đã ổn định?"}
    L -->|No| M["Thu thập log và chuyển owner phù hợp"]
    L -->|Yes| N["Ghi root cause và prevention"]
~~~

### 3.3. Thứ tự kiểm tra an toàn

- Ưu tiên thao tác chỉ đọc: xem YAML, build log, cache list, artifact tab, variable names, runner status và runner logs.
- Thay đổi một yếu tố mỗi lần để biết yếu tố nào giải quyết lỗi.
- Dùng branch/test environment để kiểm chứng.
- Nếu cần xóa cache, chỉ xóa cache của repository liên quan.
- Nếu secret có dấu hiệu lộ, revoke/rotate secret bị ảnh hưởng ngay theo incident procedure.
- Không bật debug shell tracing hoặc in toàn bộ environment khi pipeline có secrets.

## 4. Cache: cách hoạt động và cấu hình

### 4.1. Predefined caches

Bitbucket Pipelines có các cache phổ biến:

| Cache | Thư mục điển hình |
| --- | --- |
| composer | ~/.composer/cache |
| dotnetcore | ~/.nuget/packages |
| gradle | ~/.gradle/caches |
| ivy2 | ~/.ivy2/cache |
| maven | ~/.m2/repository |
| node | node_modules |
| pip | ~/.cache/pip |
| sbt | ~/.sbt và ~/.ivy2/cache; cần cả sbt và ivy2 |

Cache Docker layer có lịch sử và giới hạn riêng; tài liệu hiện hành đánh dấu Docker layer cache deprecated trong Runtime v3. Không dựa vào Docker cache cũ như một phần bắt buộc của build Runtime v3.

### 4.2. Custom cache

Nếu tool không có predefined cache, khai báo path cụ thể:

~~~yaml
definitions:
  caches:
    npm-downloads:
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Install and test
        caches:
          - npm-downloads
        script:
          - npm ci
          - npm test
~~~

Ví dụ dùng npm download cache thay vì node_modules. Lệnh npm ci thường xóa node_modules trước khi cài; cache thư mục node_modules có thể bị xóa hoặc không đem lại hiệu quả như mong đợi.

### 4.3. File-based cache key

Custom cache có thể dựa trên file xác định dependency. Khi lockfile thay đổi, hash của key files thay đổi và Pipelines tạo cache version mới:

~~~yaml
definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        caches:
          - npm-downloads
        script:
          - npm ci
          - npm test
~~~

Các file trong cache key phải tồn tại trong repository/branch đang chạy. Nếu file nằm ngoài clone directory hoặc đường dẫn viết sai, build setup có thể báo **Cache key files could not be found**.

### 4.4. Cache lifecycle và giới hạn

Theo tài liệu Atlassian hiện hành:

- Cache được restore ở đầu build nếu có cache phù hợp.
- Cache mới được lưu sau successful build khi cache đang empty.
- Chỉ cache nhỏ hơn **1 GB sau compression** được lưu.
- Cache cũ hơn **1 tuần** tự động bị xóa và sẽ được tạo lại khi build thành công tiếp theo.
- Có thể xóa cache thủ công trên trang Pipelines của repository.
- Symlinks không được cache.
- Cache không nên chứa passwords, tokens hoặc credentials.

Điều này giải thích vì sao một build pass nhưng cache không xuất hiện: step có thể không thành công, thư mục cache rỗng, path không đúng hoặc archive vượt giới hạn.

## 5. Xử lý lỗi cache

### 5.1. Cache không được restore

Kiểm tra theo thứ tự:

1. Cache có xuất hiện trong **Pipelines → Caches** của repository không?
2. Có successful step nào chạy sau khi thêm cache definition không?
3. Thư mục thực tế mà package manager dùng có trùng cache path không?
4. Cache có vượt 1 GB sau compression không?
5. Cache đã quá một tuần chưa?
6. File-based key có tồn tại ở branch/commit đang build không?
7. Dependency lockfile có đổi khiến cache key tạo version mới không?
8. Có đang dùng predefined Docker cache trong Runtime v3 không?

### 5.2. Cache path sai

Ví dụ YAML khai báo cache:

~~~yaml
definitions:
  caches:
    pip-downloads:
      path: ~/.cache/pip
~~~

Nhưng build tool được cấu hình ghi vào một directory khác, ví dụ /root/.cache/pypoetry hoặc virtual environment riêng. Kết quả là cache directory rỗng.

Trong step, kiểm tra vị trí thực tế:

~~~bash
python -m pip cache dir
python -m pip cache info
ls -lah ~/.cache/pip
~~~

Chỉ điều chỉnh cache path sau khi xác định package manager thực sự dùng thư mục nào. Không cache cả virtual environment nếu môi trường chứa absolute paths hoặc binary phụ thuộc OS/architecture không tương thích.

### 5.3. Cache stale hoặc dependency bị hỏng

Triệu chứng:

- Build trước chạy được, build sau lỗi checksum/package.
- Dependency version không khớp lockfile.
- Một package đã được thay thế nhưng cache vẫn chứa nội dung cũ.
- Docker layer cache không được invalidated như dự kiến.

Khắc phục:

1. Xác minh lockfile và package registry.
2. Dùng file-based cache key dựa trên lockfile.
3. Xóa cache cụ thể nếu nghi ngờ nội dung hỏng.
4. Chạy một build sạch không cache để so sánh.
5. Khi build sạch pass, để một successful build tạo lại cache.

Không xóa cache định kỳ vô điều kiện nếu chưa có dấu hiệu; điều đó làm tăng thời gian build và tải package registry.

### 5.4. Build phụ thuộc vào cache

Nếu build chỉ pass khi cache tồn tại, pipeline có dependency không được khai báo hoặc cache chứa file sinh ra từ một bước trước.

Hãy chuyển dữ liệu cần thiết thành artifact hoặc tạo lại bằng script deterministic. Build phải có khả năng chạy từ trạng thái sạch, vì cache có thể expire hoặc bị clear bất cứ lúc nào.

## 6. Artifact: chuyển file giữa các step

### 6.1. Dùng artifact cho output cần thiết

Artifact phù hợp với:

- Build output như dist/, target/ hoặc package binary.
- Test reports và coverage reports.
- Manifest, checksum, release metadata.
- File cần được tải xuống từ pipeline result.

Không dùng artifact để thay thế artifact repository lâu dài hoặc kho lưu secrets.

### 6.2. Ví dụ upload và download artifact

~~~yaml
pipelines:
  default:
    - step:
        name: Build application
        script:
          - npm ci
          - npm test
          - npm run build
        artifacts:
          upload:
            - name: web-dist
              type: shared
              paths:
                - dist/**

    - step:
        name: Package application
        artifacts:
          download:
            - web-dist
        script:
          - test -d dist
          - tar -czf web-dist.tar.gz dist
~~~

Artifact path được tính tương đối từ clone directory (BITBUCKET_CLONE_DIR). Nếu file được tạo ở /tmp hoặc working directory khác, cần copy file vào clone directory trước khi upload.

### 6.3. Artifact types

- **Shared artifact:** được chuyển cho các step sau.
- **Scoped artifact:** giữ cho mục đích tải/xem trong phạm vi step, không được chuyển tiếp như shared artifact.
- **Test reports:** dùng cho các loại report được Pipelines hỗ trợ.

Artifact có giới hạn **1 GB**. Artifact được lưu **14 ngày** kể từ khi step tạo artifact hoàn tất. Nếu cần lưu lâu hơn hoặc lớn hơn giới hạn, dùng S3, JFrog Artifactory, Nexus hoặc artifact registry phù hợp.

### 6.4. Download behavior

- Mặc định step sau tải các shared artifacts khả dụng từ step trước.
- Có thể đặt download: false nếu step không cần artifact.
- Có thể chọn download theo tên artifact để giảm dữ liệu truyền.
- Artifact được tải có file permission mặc định 644; script cần executable permission có thể phải chmod lại.

## 7. Xử lý lỗi artifact

### 7.1. Artifact không xuất hiện ở step sau

Kiểm tra:

1. Step tạo file có thực sự chạy tới lệnh sinh file không?
2. File có nằm trong clone directory không?
3. Artifact path có đúng relative path và glob không?
4. Artifact có được khai báo ở đúng step tạo file không?
5. Step tiêu thụ có đặt download: false không?
6. Artifact có bị loại khỏi danh sách download không?
7. Artifact có vượt 1 GB không?
8. Artifact có hết hạn sau 14 ngày không?

### 7.2. Artifact được tạo trong parallel step

Các step trong cùng một parallel group không thể dùng artifact do step khác trong chính group đó tạo ra, vì các step chạy đồng thời. Nếu step C cần output của step A, đặt C sau khi parallel group hoàn tất.

Ví dụ:

~~~yaml
pipelines:
  default:
    - parallel:
        - step:
            name: Unit tests
            script:
              - npm run test:unit
        - step:
            name: Build package
            script:
              - npm run build
            artifacts:
              - dist/**
    - step:
        name: Integration test
        script:
          - test -d dist
          - npm run test:integration
~~~

Ở ví dụ này, Integration test nằm sau parallel group nên có thể nhận artifact của Build package.

### 7.3. Artifact path và glob sai

Nếu khai báo dist/** nhưng build tạo output ở build/ hoặc app/dist/, artifact sẽ không chứa file mong muốn.

Thêm lệnh chẩn đoán tạm thời:

~~~bash
pwd
printf 'Clone directory: %s\n' "$BITBUCKET_CLONE_DIR"
find "$BITBUCKET_CLONE_DIR" -maxdepth 4 -type f | sort | head -200
du -sh dist 2>/dev/null || true
~~~

Không in toàn bộ environment; chỉ hiển thị đường dẫn và file list cần thiết. Nếu output được tạo ngoài clone directory, copy nó vào một thư mục artifact rõ ràng.

### 7.4. Manual step không chạy được sau thời gian dài

Manual step phụ thuộc artifact từ step trước có thể không còn thực thi được sau khi artifact hết hạn. Nếu quy trình release cần chờ phê duyệt nhiều hơn 14 ngày, lưu package ở artifact repository ngoài và để manual step tải package theo version/checksum.

## 8. Variables: scope và precedence

### 8.1. Các cấp variables

Bitbucket Cloud hỗ trợ user-defined variables ở nhiều cấp. Thứ tự override từ cao xuống thấp:

**Pipeline > Deployment > Repository > Workspace**

| Cấp | Phạm vi | Dùng khi |
| --- | --- | --- |
| Workspace | Nhiều repositories trong workspace | Cấu hình dùng chung được quản lý tập trung. |
| Repository | Một repository | Endpoint hoặc config riêng cho repo. |
| Deployment | Môi trường deployment cụ thể | Staging/production có giá trị khác nhau. |
| Pipeline/custom | Pipeline hoặc lần chạy cụ thể | Override có kiểm soát cho một workflow. |

Nếu cùng tên variable tồn tại ở nhiều cấp, giá trị có precedence cao hơn sẽ được sử dụng. Đây là nguyên nhân phổ biến khiến deploy staging vô tình dùng endpoint hoặc credential khác với dự kiến.

### 8.2. Naming requirements

- Variable name phân biệt chữ hoa/thường.
- Chỉ dùng chữ và số ASCII cùng dấu gạch dưới.
- Không bắt đầu bằng chữ số.
- Không đặt tên PATH; có thể làm hỏng lệnh trong build.
- Kiểm tra đúng tên, không nhầm API_URL với Api_Url hoặc APIURL.

### 8.3. Deployment variables

Deployment variables chỉ áp dụng cho step khai báo đúng deployment environment:

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy production
          deployment: production
          script:
            - ./deploy.sh "$API_URL"
~~~

Nếu step thiếu deployment: production, variable của production environment sẽ không được áp dụng. Kiểm tra tên environment trong YAML có khớp environment đã cấu hình trên repository hay không.

### 8.4. Shared variables giữa các step

Các biến shell được export trong một step không tự tồn tại ở step tiếp theo vì mỗi step có môi trường thực thi riêng. Muốn chia sẻ output variable, dùng BITBUCKET_PIPELINES_VARIABLES_PATH và khai báo output-variables.

Giới hạn được tài liệu hiện hành nêu:

- Tối đa 50 output variables trong một pipeline.
- Tổng dung lượng 100 KB.
- Chỉ có ở các step tiếp theo.

Không dùng cơ chế output variables để truyền secrets giữa steps nếu có thể dùng secured variables, OIDC hoặc secret manager phù hợp.

## 9. Secured variables và bảo vệ secrets

### 9.1. Cấu hình secured variable

Trong repository settings, mở **Pipelines → Repository variables**, thêm variable và bật tùy chọn **Secured**. Workspace/deployment variables có cơ chế cấu hình tương ứng theo phạm vi.

Secured variables:

- Được mã hóa.
- Được ẩn trong build logs.
- Có automatic masking cho giá trị khớp, gồm một số biến thể URL-encoded.
- Không thể chỉnh sửa trực tiếp; muốn đổi phải replace hoặc delete rồi tạo lại.

### 9.2. Masking không thay thế secure coding

Masking là lớp giảm rủi ro, không phải bảo đảm mọi dạng dữ liệu dẫn xuất đều bị che. Secret có thể bị lộ khi:

- In từng phần của secret.
- Encode, hash hoặc biến đổi secret rồi in kết quả.
- Ghi secret vào artifact, file debug hoặc cache.
- Dùng shell tracing như set -x.
- Gọi curl -v hoặc bật debug của SDK có thể in Authorization header.
- Truyền secret vào command-line argument bị ghi trong process/log.
- Đưa secret vào URL hoặc commit file cấu hình.

Không chạy env, printenv hoặc set -x trên step có secrets. Khi debug, chỉ in tên biến và trạng thái có/không có giá trị, không in nội dung.

### 9.3. Scope secrets đúng nơi

- Workspace variable: chỉ dùng cho credential thực sự dùng chung giữa nhiều repositories.
- Repository variable: credential chỉ cần cho một repository.
- Deployment variable: credential dành riêng cho staging/production; có thể kết hợp environment permissions.
- OIDC: ưu tiên khi cloud provider hỗ trợ federated identity và temporary credentials.
- Secret manager ngoài: phù hợp với secret rotation, audit và dynamic retrieval.

### 9.4. Nếu secret đã bị lộ

1. Xác định secret, hệ thống đích và thời gian có thể bị lộ.
2. Revoke/rotate secret ngay theo incident process.
3. Cập nhật secured variable hoặc secret provider.
4. Kiểm tra logs, artifacts, caches, build output và repository history.
5. Kiểm tra xem secret có được dùng ngoài scope dự kiến không.
6. Xác nhận credential cũ không còn hiệu lực.
7. Ghi nhận nguyên nhân và ngăn việc in/ghi secret tái diễn.

Xóa secret khỏi log hoặc commit không làm credential cũ an toàn trở lại. Phải revoke/rotate trước.

## 10. Dùng OIDC thay cho long-lived cloud keys

### 10.1. Vì sao dùng OIDC?

Bitbucket Pipelines có thể phát hành OIDC token để step xác thực với resource server như AWS, GCP hoặc Vault mà không cần lưu cloud access key dài hạn trong Bitbucket.

Luồng khái quát:

1. Bật OIDC cho step.
2. Bitbucket tạo token định danh pipeline/step.
3. Cloud provider kiểm tra issuer, audience và claims.
4. IAM role/policy cho phép đúng repository/environment assume role.
5. Step nhận temporary credentials và thực hiện tác vụ.

### 10.2. Ví dụ YAML

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy with OIDC
          oidc: true
          script:
            - export AWS_ROLE_ARN="arn:aws:iam::123456789012:role/bitbucket-deploy"
            - export AWS_WEB_IDENTITY_TOKEN_FILE="$(pwd)/web-identity-token"
            - printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$AWS_WEB_IDENTITY_TOKEN_FILE"
            - aws sts get-caller-identity
            - ./deploy.sh
~~~

Ví dụ dùng giá trị minh họa; thay role ARN, region và trust policy theo cloud account. Không in token. Dọn token file sau khi sử dụng nếu workflow hoặc runner có thể giữ working directory.

### 10.3. Giới hạn trust policy

Không cấu hình trust policy cho phép mọi repository trong workspace nếu chỉ một repository/environment cần deploy production. Ràng buộc theo:

- Workspace UUID.
- Repository UUID.
- Deployment environment.
- Audience.
- Branch/claim nếu resource server hỗ trợ điều kiện phù hợp.

OIDC chỉ an toàn khi resource server kiểm tra claims đúng. Bật oidc: true mà trust policy quá rộng vẫn có thể cấp quyền ngoài ý muốn.

## 11. Runner: labels và scheduling

### 11.1. Runner scope

Self-hosted runner có thể được đăng ký ở workspace hoặc repository:

- Workspace runner có thể phục vụ nhiều repositories trong workspace theo permission/labels.
- Repository runner chỉ phục vụ repository được đăng ký.

Chọn scope theo yêu cầu cô lập, quyền truy cập network và mức độ chia sẻ tài nguyên.

### 11.2. runs-on và labels

Step cần runner phải khai báo runs-on. Runner được chọn khi có đủ **tất cả labels** yêu cầu:

~~~yaml
pipelines:
  default:
    - step:
        name: Build on Linux Docker runner
        runs-on:
          - self.hosted
          - linux
          - docker
          - build-large
        script:
          - ./build.sh
~~~

Nếu step yêu cầu labels không có runner nào đáp ứng, step có thể fail. Nếu có runner phù hợp nhưng tất cả đang bận, step sẽ chờ trong queue.

Linux Shell runner cần label linux.shell. Nếu bỏ label này, scheduler có thể coi step là Linux Docker runner và không chọn shell runner như mong đợi.

### 11.3. Phân biệt runner không phù hợp và runner bận

| Hiện tượng | Nguyên nhân |
| --- | --- |
| Step fail vì không có runner | Không có runner online với đủ labels. |
| Step nằm trong queue | Runner phù hợp có tồn tại nhưng đang bận hoặc concurrency limit đã đạt. |
| Step chạy trên sai host | Labels quá chung hoặc runner scope rộng; nhiều runner cùng match. |
| Step không nhận runner sau khi cài | Runner chưa đăng ký, disabled, offline hoặc registration chưa hoàn tất. |

## 12. Runner status, queue và capacity

### 12.1. Trạng thái runner

| Status | Ý nghĩa | Việc cần kiểm tra |
| --- | --- | --- |
| Unregistered | Runner được tạo nhưng chưa được chạy/đăng ký. Nếu không register trong một tuần, runner sẽ bị xóa. | Cài đúng lệnh đăng ký từ UI và kiểm tra registration logs. |
| Online | Runner đang hoạt động và có thể nhận step. | Kiểm tra labels, concurrency và host resources nếu vẫn queue. |
| Offline | Runner không sẵn sàng; có thể đã dừng hoặc mất network. | Kiểm tra process/service, host, outbound network và runner.log. |
| Disabled | Runner bị vô hiệu hóa tạm thời; scheduler không gửi step. | Xác nhận admin có chủ ý disable không, sau đó enable theo quy trình. |

Workspace/repository admin có thể xem trạng thái runner trong Pipelines settings.

### 12.2. Runner concurrency và queue

Workspace có global queue cho các step chạy trên self-hosted runners. Tài liệu Atlassian hiện hành nêu queue tối đa **1.000 steps** trên workspace; runner concurrency limit giới hạn số step thực thi cùng lúc.

Chỉ tăng concurrency nếu host có CPU, RAM, disk I/O và network đủ khả năng. Tăng concurrency khi host đã bão hòa có thể khiến mọi step chậm hơn hoặc OOM.

Tài liệu hiện hành cho phép điều chỉnh runner concurrency trên Standard/Premium workspace được liên kết với Atlassian organization. Kiểm tra plan và cấu hình hiện tại trước khi thay đổi.

### 12.3. Runner capacity

Theo dõi:

- CPU utilization và load average.
- Memory pressure, OOM kills và swap.
- Disk space, inode và I/O wait.
- Docker daemon/container count.
- Network throughput, DNS, TLS và registry access.
- Số build đang chạy và queue wait time.
- Runner version và trạng thái registration.

Không đặt nhiều runner trên cùng một máy nếu chúng tranh chấp chung working directory, Docker daemon hoặc tài nguyên. Nếu cần chia sẻ host, thiết kế concurrency và isolation rõ ràng.

## 13. Runner host, network và logs

### 13.1. Kiểm tra yêu cầu nền tảng

Yêu cầu thay đổi theo runner type/version. Theo tài liệu Atlassian hiện hành, một số mốc tham khảo:

- Linux Docker runner: host 64-bit Linux, tối thiểu khoảng 8 GB RAM, Docker 19.03+ và ít nhất 512 MB cho runner container.
- Linux Shell runner: Git 2.35+, Bash 3.2+, host 64-bit Linux và khoảng 8 GB RAM; yêu cầu Java phụ thuộc runner version.
- Windows runner: Windows 10+ hoặc Windows Server 2019+, PowerShell 5.0+ và Git 2.35+; kiểm tra yêu cầu Java theo runner version.
- macOS runner: macOS 10.15+ và kiểm tra Java/Git theo runner version.

Đây là mốc tham khảo, không thay thế Supported platforms/runner setup page của đúng phiên bản. Host cho build lớn hoặc service containers cần thêm tài nguyên.

### 13.2. Network

Self-hosted runner cần kết nối outbound tới Bitbucket Cloud và các hệ thống mà build sử dụng:

- Bitbucket Cloud APIs và runner control plane.
- Container registry, package registry và artifact repository.
- Git submodule sources.
- Secret manager/OIDC resource server.
- Deployment targets.
- DNS, proxy và TLS certificate endpoints.

Khi runner offline hoặc build setup treo, kiểm tra DNS resolution, proxy variables, firewall egress, TLS inspection và thời điểm certificate rotation. Không mở inbound public access vào runner chỉ để xử lý connectivity.

### 13.3. Runner logs

Build logs và service logs của step được xem trong Pipelines UI. Runner logs nằm trên host:

- Linux Docker runner: thường ở working directory theo UUID runner; mặc định working directory có thể là /tmp.
- Windows PowerShell runner: trong thư mục cài đặt atlassian-bitbucket-pipelines-runner, dưới working directory/temp và UUID.
- Linux/macOS shell runner: trong thư mục cài đặt runner, dưới temp và UUID.

Lấy runner UUID từ build step logs để tìm đúng runner.log. Xem cuối file để tìm lỗi đăng ký, network hoặc runner service. Không nhầm runner.log với build script output.

### 13.4. Runner version

Nếu runner version cũ, kiểm tra version hiện tại và version mới nhất hiển thị trong build logs/UI. Lên kế hoạch update runner theo tài liệu đúng OS/type; không xóa runner registration và tạo lại tùy tiện nếu chưa lưu config/labels.

## 14. Docker service, memory và timeout

### 14.1. Phân biệt build container và service containers

Một step có memory budget được chia giữa build container và các service containers. Build container cần ít nhất khoảng 1 GB; service containers dùng phần còn lại theo cấu hình.

Docker service trong Pipelines có mức mặc định 1 GB. Nếu dùng Pipe, step có thể cần Docker service ngay cả khi YAML không khai báo service một cách rõ ràng.

### 14.2. Lỗi Docker exceeded memory

Thông báo:

~~~text
Container 'docker' exceeded memory limit.
~~~

Thường có nghĩa Docker daemon/service cần nhiều memory hơn phần đã cấp. Tăng step size lên 2x không tự động tăng memory Docker service; phải cấu hình service memory riêng.

Ví dụ:

~~~yaml
definitions:
  services:
    docker:
      memory: 3072

pipelines:
  default:
    - step:
        name: Build container image
        size: 2x
        services:
          - docker
        script:
          - docker build -t example/app:test .
~~~

Ví dụ cấp 3 GB cho Docker service; cần tính tổng memory của step và các service khác. Không sao chép giá trị 3072 vào step 1x nếu service khác cũng cần memory; kiểm tra tổng budget của step.

### 14.3. Lỗi build container exceeded memory

Nếu build container OOM:

- Đo memory của test/build tool.
- Giảm concurrency của compiler/test runner.
- Chia test suite thành các shard hợp lý.
- Tắt tiến trình nền không cần thiết.
- Tăng step size nếu plan và workload phù hợp.
- Điều chỉnh JVM heap hoặc memory limit của tool.

Đừng nhầm lỗi memory của build container với lỗi memory của Docker service hoặc PostgreSQL/Redis service.

### 14.4. Timeout

Các nguyên nhân:

- Dependency registry chậm hoặc retry vô hạn.
- Cache miss làm tăng thời gian cài package.
- Runner queue wait quá lâu.
- Build/test bị treo.
- Docker build thiếu tài nguyên.
- Network tới deployment target bị chặn.
- Step max-time thấp hơn thời gian thực tế.

Xác định thời gian nằm ở queue, build setup hay script. Chỉ tăng max-time khi build có tiến triển hợp lý; timeout dài hơn không sửa được deadlock hoặc network retry vô hạn.

## 15. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| Cache không được sử dụng | Chưa có successful build, cache path rỗng/sai, quá 1 GB nén hoặc hết hạn | Kiểm tra Pipelines → Caches, path, build status, size và age. |
| Cache key files could not be found | Lockfile/key file sai tên hoặc không có trong branch | Kiểm tra path, file existence và glob ở commit đang build. |
| Build chỉ pass khi cache tồn tại | Script phụ thuộc file không được tạo lại | Tạo file deterministically hoặc chuyển output thành artifact. |
| Artifact không thấy ở step sau | Path không đúng, file không sinh, download false hoặc artifact không được chọn | Kiểm tra clone directory, upload/download config và artifact tab. |
| Artifact của parallel step không có | Step tiêu thụ nằm cùng parallel group | Đặt consumer sau parallel group. |
| Artifact quá lớn/không lưu | Vượt giới hạn 1 GB | Giảm package, chia output hoặc dùng artifact repository ngoài. |
| Manual deploy không còn artifact | Artifact đã hết hạn sau 14 ngày | Tải package từ registry ngoài theo version/checksum. |
| Variable rỗng | Sai tên/case, sai scope hoặc step không khai báo deployment | Kiểm tra variable names, precedence và deployment environment. |
| Deploy dùng nhầm credential | Variable cùng tên ở cấp cao hơn override giá trị dự kiến | Kiểm tra Pipeline → Deployment → Repository → Workspace. |
| Token bị 401/403 | Token hết hạn, revoke hoặc thiếu scope | Xác minh token type, expiry, scope và identity; rotate theo policy. |
| Secret hiện trong log | Script echo, set -x, debug mode hoặc secret bị biến đổi | Dừng log, rotate/revoke secret, rà artifacts/caches/history. |
| OIDC AssumeRole thất bại | oidc chưa bật, issuer/audience/claims/trust policy sai | Kiểm tra identity provider, audience, repository/environment claims và IAM role. |
| Runner offline | Process dừng, host/network lỗi | Kiểm tra service, runner.log, DNS, proxy và egress. |
| Runner unregistered | Runner chưa chạy đăng ký hoặc registration hết hạn | Dùng lệnh cài đặt mới từ UI và xác nhận online. |
| Runner online nhưng step queue | Labels không match hoặc concurrency đạt giới hạn | So sánh runs-on với labels; kiểm tra queue/capacity. |
| Step fail vì no matching runner | Không có runner online đủ labels | Sửa label hoặc khởi động runner đúng type/OS. |
| Runner chạy nhưng build setup fail | Docker/Git/Java/architecture/network không tương thích | Kiểm tra prerequisites, image platform, disk và runner logs. |
| Docker exceeded memory | Docker service thiếu memory | Cấp memory riêng cho Docker service và tính tổng step budget. |
| Build container exceeded memory | Build/test process OOM | Giảm concurrency/heap hoặc tăng step size. |
| Step timeout | Queue, registry, network, build treo hoặc max-time quá thấp | Tách queue/setup/script duration và xử lý bottleneck. |

## 16. Ví dụ pipeline tích hợp cache, artifact, secret và OIDC

Ví dụ sau minh họa một pipeline Node.js: cache npm download, upload artifact build, tải artifact ở step deploy và dùng OIDC để xác thực cloud role.

~~~yaml
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Test and build
        caches:
          - npm-downloads
        script:
          - npm ci
          - npm test
          - npm run build
          - test -d dist
        artifacts:
          upload:
            - name: web-dist
              type: shared
              paths:
                - dist/**

    - step:
        name: Deploy staging
        deployment: staging
        oidc: true
        artifacts:
          download:
            - web-dist
        script:
          - test -d dist
          - ./scripts/deploy-staging.sh
~~~

Lưu ý:

- Cache chỉ tối ưu npm download; npm ci vẫn có thể cài mới dependencies.
- Artifact chỉ chứa dist/**; file khác không tự được chia sẻ.
- Deployment variable của staging chỉ có khi step khai báo deployment: staging.
- OIDC cần cấu hình trust provider/role ở cloud provider trước.
- Không đưa cloud access key hoặc token vào YAML.
- Với production, thêm deployment permissions/approval và kiểm tra claims trong trust policy.

## 17. Case study: pipeline đột nhiên lỗi sau khi thêm cache và runner

### 17.1. Bối cảnh giả định

Một nhóm có pipeline Node.js:

- Step 1 cài dependencies, test và build.
- Step 2 đóng gói artifact.
- Step 3 deploy lên staging.
- Step 1 gần đây chuyển sang self-hosted Linux Docker runner.
- Team thêm cache node_modules và secured deployment token.

Sau thay đổi:

1. Build setup báo cache không được dùng.
2. Step 2 báo không tìm thấy dist/.
3. Step 3 báo token rỗng.
4. Một số build nằm trong queue.

### 17.2. Chẩn đoán

| Lỗi | Root cause giả định | Cách xử lý |
| --- | --- | --- |
| Cache miss liên tục | npm ci xóa node_modules; cache path không phù hợp | Cache ~/.npm và dùng package-lock.json làm key. |
| Không có dist/ ở step 2 | Build step chưa upload dist/** hoặc path khác clone directory | Kiểm tra file output và khai báo artifact upload đúng path. |
| Token rỗng | Step deploy thiếu deployment: staging hoặc variable được lưu ở cấp khác | Kiểm tra environment name và precedence. |
| Queue kéo dài | Runner online nhưng step yêu cầu label docker-large chưa có runner nào match | Đồng bộ runs-on và labels, thêm capacity phù hợp. |

### 17.3. Xác nhận sau sửa

- Chạy pipeline từ commit mới với cache trống.
- Xác nhận build vẫn pass và cache được lưu sau successful step.
- Xác nhận artifact web-dist xuất hiện trong step tiếp theo.
- Kiểm tra variable có mặt bằng cách chỉ in trạng thái set/unset.
- Xác nhận runner nhận step và queue time giảm.
- Thực hiện deploy staging và kiểm tra deployment log không chứa credential.

Không cần xóa toàn bộ workspace cache, thay tất cả secrets hoặc nâng concurrency toàn workspace nếu các lỗi đã được giải quyết ở đúng thành phần.

## 18. Bài thực hành: điều tra pipeline lỗi

### 18.1. Mục tiêu lab

Tạo một pipeline mẫu có cache, artifact, deployment variable và self-hosted runner (nếu có môi trường lab). Dùng dữ liệu giả, không đưa credential production vào YAML.

~~~text
Repository: pipeline-troubleshooting-lab
Runtime: Bitbucket Cloud Pipelines
Language: Node.js
Cache: npm download cache
Artifact: dist/**
Deployment: staging
Runner labels: self.hosted + linux + docker + lab
Secret: dummy value only
~~~

Nếu không có self-hosted runner, hoàn thành phần runner bằng tabletop exercise và ghi NOT RUN cho thao tác chưa thực thi.

### 18.2. Phần A — Cache

1. Tạo package-lock.json và cache key file.
2. Cấu hình custom cache path ~/.npm.
3. Chạy npm ci và npm test.
4. Kiểm tra cache trong UI sau successful build.
5. Thay package-lock.json và quan sát cache key mới.
6. Mô phỏng cache miss bằng cách xóa cache lab.
7. Xác nhận build vẫn chạy từ cache trống.

### 18.3. Phần B — Artifact

1. Build thư mục dist/.
2. Upload dist/** thành shared artifact.
3. Thêm step sau để download artifact theo tên.
4. Xác nhận file có trong step consumer.
5. Đặt download: false trong một step lab và quan sát file không được tải.
6. Tạo một file ngoài clone directory và xác minh nó không tự được upload.

### 18.4. Phần C — Variables và secrets

1. Tạo biến không nhạy cảm ở repository scope.
2. Tạo secured variable dummy.
3. Tạo deployment variable cho staging.
4. Khai báo deployment: staging ở đúng step.
5. In tên biến và trạng thái set/unset, không in giá trị secret.
6. Thay giá trị dummy và xác minh secured variable được replace theo UI.
7. Thực hành revoke/rotate bằng secret giả nếu cần.

### 18.5. Phần D — OIDC

Nếu có cloud sandbox:

1. Bật OIDC cho step lab.
2. Lấy issuer URL, audience và UUID/claims từ Pipelines settings.
3. Tạo identity provider và role với trust policy giới hạn repository/environment.
4. Gọi lệnh lấy identity của temporary role.
5. Xác minh step không cần long-lived access key.

Nếu không có sandbox, vẽ trust flow và ghi NOT RUN; không dùng cloud production role.

### 18.6. Phần E — Runner

1. Xem runner status ở workspace/repository settings.
2. Đối chiếu labels của runner với runs-on.
3. Kiểm tra runner UUID và runner version.
4. Xem runner.log theo UUID.
5. Mô phỏng mismatch label trong lab.
6. Khôi phục label phù hợp và xác nhận step được schedule.
7. Kiểm tra host CPU/RAM/disk/network trước khi tăng concurrency.

### 18.7. Phần F — Báo cáo lab

~~~text
Repository / commit SHA: ...
Pipeline build number: ...
Cache name/path/key files: ...
Cache restored: PASS / FAIL / NOT RUN
Cache saved after successful build: PASS / FAIL / NOT RUN
Cache size/age: ...
Artifact name/path: ...
Artifact uploaded: PASS / FAIL / NOT RUN
Artifact downloaded by next step: PASS / FAIL / NOT RUN
Artifact size/retention awareness: ...
Variable scope/precedence: ...
Secured variable configured: PASS / FAIL / NOT RUN
Secret exposure check: PASS / FAIL / NOT RUN
OIDC trust policy: PASS / FAIL / NOT RUN
Runner type/status/UUID: ...
Required labels / available labels: ...
Runner logs reviewed: PASS / FAIL / NOT RUN
Host CPU/RAM/disk/network: ...
Root cause: ...
Remediation: ...
Final pipeline result: PASS / FAIL / NOT RUN
~~~

### 18.8. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Cache** | Build chạy được với cache trống và cache key đúng. |
| **Artifact** | Output được upload/download đúng path và step. |
| **Variables** | Hiểu scope, precedence và deployment environment. |
| **Secrets** | Không in secret; biết rotate khi lộ. |
| **OIDC** | Mô tả được issuer, audience, claims và temporary role. |
| **Runner** | Xác minh status, labels, queue và host resources. |
| **Logs** | Thu thập evidence mà không lộ credential. |
| **Recovery** | Sửa đúng thành phần và pipeline chạy lại thành công. |

## 19. Checklist vận hành

### Cache

- [ ] Cache chỉ chứa dữ liệu có thể tái tạo, không chứa secret.
- [ ] Cache path khớp directory package manager thực sự sử dụng.
- [ ] File-based cache key dựa trên lockfile/dependency definition phù hợp.
- [ ] Key files tồn tại trong branch/commit đang build.
- [ ] Cache nhỏ hơn 1 GB sau compression.
- [ ] Có successful build để tạo cache.
- [ ] Build vẫn pass khi cache trống hoặc đã expire.
- [ ] Không dựa vào Docker layer cache deprecated trong Runtime v3.

### Artifact

- [ ] Artifact path tương đối từ clone directory và file thực sự tồn tại.
- [ ] Artifact được khai báo trong step tạo file.
- [ ] Step consumer download đúng artifact name.
- [ ] Không đặt download: false nếu step cần artifact.
- [ ] Không phụ thuộc artifact giữa các step cùng parallel group.
- [ ] Artifact không vượt giới hạn 1 GB.
- [ ] Quy trình release không phụ thuộc artifact Pipelines quá 14 ngày.
- [ ] Package dài hạn được lưu trong artifact repository/registry phù hợp.

### Variables và secrets

- [ ] Variable name đúng case và không dùng PATH.
- [ ] Scope đúng workspace/repository/deployment/pipeline.
- [ ] Precedence được kiểm tra trước khi deploy.
- [ ] Deployment step khai báo đúng environment.
- [ ] Secrets được đánh dấu secured hoặc lấy từ secret manager.
- [ ] Không echo secret, dùng set -x hoặc in toàn bộ environment.
- [ ] Không commit token/key vào repository hoặc YAML.
- [ ] Secret bị lộ được revoke/rotate; kiểm tra logs/artifacts/caches.
- [ ] OIDC trust policy giới hạn đúng repository/environment/audience.

### Runner

- [ ] Runner status là Online.
- [ ] Runner labels khớp tất cả runs-on labels.
- [ ] Runner type đúng Docker/Shell/Windows/macOS.
- [ ] Runner version và host platform được hỗ trợ.
- [ ] CPU/RAM/disk/network đủ cho concurrency thực tế.
- [ ] Docker daemon/service có memory budget phù hợp.
- [ ] Runner có outbound network tới Bitbucket, registry và deployment targets.
- [ ] Queue/concurrency được theo dõi trước khi tăng giới hạn.
- [ ] runner.log được lưu/thu thập theo UUID và bảo vệ khỏi secret exposure.

## 20. Ghi nhớ

- Cache giúp tăng tốc dependency download; nó là dữ liệu tạm và build phải chạy được khi cache trống.
- Cache chỉ được lưu sau successful build khi cache empty và nhỏ hơn 1 GB sau compression; cache cũ hơn một tuần sẽ bị xóa.
- File-based cache key nên dựa trên lockfile; cache path phải đúng thư mục package manager sử dụng.
- Artifact là output cần chuyển giữa steps hoặc tải về; path tính từ clone directory, giới hạn 1 GB và retention 14 ngày.
- Artifact trong cùng parallel group không thể được step khác trong group tiêu thụ; đặt consumer sau group.
- Variables có precedence Pipeline → Deployment → Repository → Workspace; kiểm tra đúng deployment environment.
- Secured variables được masking nhưng không bảo vệ khỏi mọi cách script làm lộ secret; không in environment hoặc bật shell tracing.
- OIDC cho phép lấy temporary cloud credentials mà không lưu long-lived cloud key; trust policy phải giới hạn repository/environment/audience.
- Runner online chưa chắc match labels hoặc còn capacity; kiểm tra status, labels, queue, concurrency và host resources.
- Runner logs và build logs nằm ở các nơi khác nhau; dùng runner UUID để tìm đúng runner.log.
- Lỗi Docker service memory khác với build container OOM; tăng step size không tự động tăng Docker service memory.
- Bitbucket Pipelines là dịch vụ Cloud; Data Center cần CI tích hợp riêng như Jenkins/Bamboo.

## Tài liệu tham khảo chính thức

- [Atlassian — Troubleshooting Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-pipelines/)
- [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Atlassian — Cache not used during Pipelines build](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-cache-related-issues/)
- [Atlassian — Resolve cache key files could not be found](https://support.atlassian.com/bitbucket-cloud/kb/resolving-cache-key-files-could-not-be-found-error-on-bitbucket-pipelines/)
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Atlassian — Artifacts related issues](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-issues-due-to-artifacts-related-issues/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/)
- [Atlassian — Configure runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Atlassian — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/)
- [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/)
- [Atlassian — Databases and service containers](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/)
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Global options](https://support.atlassian.com/bitbucket-cloud/docs/global-options/)
