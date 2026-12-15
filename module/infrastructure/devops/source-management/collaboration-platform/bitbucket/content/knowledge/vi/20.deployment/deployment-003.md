# Kiểm soát quyền triển khai và cổng xác nhận thủ công

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển dùng workspace, repository Git, branch, pull request (PR), code review và Bitbucket Pipelines để đưa mã từ phát triển sang kiểm thử rồi phát hành. Một pipeline chạy thành công **không tự đồng nghĩa** thay đổi được phép lên môi trường production. Tổ chức cần trả lời riêng hai câu hỏi: **ai được quyền kích hoạt triển khai** và **ở thời điểm nào mới được tiếp tục triển khai**.

Bài học thuộc chương **Triển khai** của module `COLLABORATION_BITBUCKET`, tập trung vào **deployment permissions** và **cổng xác nhận thủ công (manual gate)** trong Bitbucket Cloud Pipelines. Sau khi học, bạn có thể:

- Phân biệt quyền xem repository, quyền Write/chạy pipeline, quyền quản trị repository và **quyền triển khai trên từng environment**.
- Khai báo `deployment: staging` hoặc `deployment: production` trong `bitbucket-pipelines.yml` để Bitbucket theo dõi môi trường tương ứng.
- Thêm `trigger: manual` ở step hoặc stage và hiểu chính xác các điều kiện để tiếp tục.
- Hiểu các giới hạn của manual gate: người có **repository Write** có thể bấm tiếp tục nếu không bị các quyền triển khai bổ sung hạn chế; một cú bấm **không tự chứng minh đã có phê duyệt độc lập**.
- Thiết lập **custom deployment permissions** cho người dùng/nhóm trên **Bitbucket Premium**, và biết cách giới hạn triển khai theo branch cùng các tùy chọn quản trị được hỗ trợ.
- Dùng **deployment variables** an toàn để tách bí mật staging/production.
- Bảo đảm build/test và code review hoàn tất trước bước phát hành, giữ **cùng một artifact/revision** qua các môi trường khi phù hợp.
- Giải thích vì sao manual step có thể không còn chạy được khi artifact đã hết hạn, hoặc pipeline bị tạm dừng vì deployment khác.
- Đọc deployment history, xác định ai kích hoạt triển khai, xử lý lỗi quyền, workflow bị pause và đề xuất rollback có kiểm soát.

> **Phạm vi:** Bitbucket **Cloud Pipelines và Deployments**, không tự áp dụng các menu/tính năng này cho Bitbucket Data Center. Một số kiểm soát về **người/nhóm được deploy, hạn chế branch và chính sách quản trị environment** chỉ có trên **gói Premium**. Cấu hình giao diện có thể thay đổi theo thời gian. Ví dụ triển khai thật chỉ là template và **không được chạy trên production** nếu chưa có script, credentials, phê duyệt và phương án khôi phục được tổ chức kiểm tra.

## 2. Ba câu hỏi phải phân biệt trước khi phát hành

Một thay đổi code có thể đi qua các cổng kiểm soát khác nhau:

| Câu hỏi | Kiểm soát liên quan | Tại sao không thay thế nhau? |
| --- | --- | --- |
| **Mã đã sẵn sàng được merge chưa?** | PR approvals, reviewer, build status, merge checks, branch restrictions | Merge được phép không có nghĩa môi trường production đã sẵn sàng phát hành. |
| **Pipeline đã đạt điều kiện để chạy bước tiếp theo chưa?** | Test/build steps, `trigger: manual` và thứ tự step/stage | Bước manual tạo điểm dừng, nhưng không tự giới hạn ai có thể bấm như danh sách người duyệt riêng. |
| **Ai thực sự được đưa artifact vào production?** | Quyền Write của repository, **deployment permissions**, branch/environment restrictions và quyền của tài khoản triển khai | Người xem PR hay có quyền merge không nhất thiết có quyền deploy; ngược lại một người được phép deploy vẫn phải qua những cổng khác. |

Ví dụ:

- Lan có quyền **Write** trên repository và mở được PR, nhưng không thuộc nhóm phát hành production → Lan có thể chạy một số pipeline, **không được tiếp tục deployment** nếu production đã giới hạn đúng bằng deployment permissions.
- Minh là người duyệt mã và có thể approve PR, nhưng chỉ có **Read** → Minh không thể bấm chạy manual pipeline chỉ vì là reviewer.
- Hoa thuộc nhóm được phép deploy production và có repository **Write** → Hoa vẫn cần đọc bằng chứng build, đúng commit/artifact và cửa sổ phát hành trước khi cho bước manual chạy.
- Một tác vụ **tự động/scheduled** tới environment bị giới hạn có thể bị tạm dừng chờ người đủ quyền; không nên nghĩ lịch chạy tự động bỏ qua được deployment permissions.

**Nguyên tắc:** Quyền triển khai phải được xem là **lớp quyền bổ sung**, không suy ra từ quyền merge, quyền xem Jira hay việc thấy nút trong giao diện.

## 3. Mô hình luồng phát hành có cổng xác nhận

```text
Feature branch --PR/code review--> main
      |                            |
      |                       Branch restrictions
      |                       + merge checks
      |                            |
      +----------------------------v
                          Pipelines: build/test
                              Unit / integration
                              SCA / quality checks
                                    |
                               BUILD PASS?
                               /        \
                             NO         YES
                             |           |
                         Dừng sửa      Tạo artifact
                                         |
                                         v
                                 Deployment staging
                                 Kiểm tra smoke/QA
                                         |
                                MANUAL APPROVAL GATE
                                         |
                            Ai được chạy tiếp? (Write)
                            Có trong deployment ACL?
                            Commit/artifact có đúng?
                            Change window đã mở?
                                         |
                                         v
                                Deployment production
                                  Health check
                                  Audit / rollback
```

**Những bước kiểm soát thuộc hệ thống khác nhau:**

1. **PR và merge checks** nằm trong quy trình hợp nhất mã.
2. **Build/test và manual step** được định nghĩa trong `bitbucket-pipelines.yml`.
3. **Deployment environment và quyền deploy** được cấu hình tại **Repository settings → Pipelines → Deployments**.
4. **Credentials thực sự thay đổi production** được cấp riêng bởi cloud provider/cluster/secret manager; Bitbucket không tự có đặc quyền đó.
5. **Quy trình phê duyệt nghiệp vụ** có thể yêu cầu người khác kiểm tra ticket, thay đổi hệ thống và lịch vận hành; manual step chỉ là điểm thực hiện thao tác.

Không được gọi “merge xong” là “đã triển khai”: Git ref `main` thay đổi và môi trường sản xuất chạy phiên bản mới là hai sự kiện khác nhau.

## 4. Khai báo và quản lý Deployment Environments

### 4.1. Environment là tài nguyên theo dõi phát hành

Bitbucket Cloud Deployments có ba **loại môi trường logic** cơ bản: **Test → Staging → Production**. Khi bật Pipelines, repository thường có những environment mặc định này; nhóm có thể thêm/đổi tên environment theo phạm vi được hỗ trợ. Từng environment có:

- Tên và **environment type**.
- Lịch sử deployment, trạng thái và pipeline run liên quan.
- **Deployment variables** riêng như endpoint/secret cho staging hoặc production.
- Các hạn chế quyền triển khai trên gói/tính năng phù hợp.
- Các deployment checks và cơ chế concurrency liên quan khi được cấu hình.

Trong YAML, một step dùng:

```yaml
- step:
    name: Deploy to staging
    deployment: staging
    script:
      - ./ci/deploy.sh staging
```

`deployment: staging` nói với Bitbucket đây là step của environment tên `staging`. Nó **không tự copy artifact hoặc deploy**; chính script/pipe được khai báo mới thực hiện hành động, và cần credentials phù hợp. Nếu chỉ ghi `echo "deployed"`, Bitbucket có thể theo dõi step là deployment thành công dù hạ tầng thực tế **chưa đổi phiên bản**. Vì vậy đừng dùng deployment label của production cho một bước giả lập trong repository sản xuất.

### 4.2. Thứ tự môi trường trong file YAML

Khi có nhiều deployment environments trong một pipeline, Bitbucket yêu cầu tuân theo **thứ tự loại**:

1. Test.
2. Staging.
3. Production.

Không bắt buộc pipeline có đủ cả ba loại. Trong một loại, có thể dùng những environment khác nhau theo cấu hình tổ chức.

Ví dụ hợp lệ:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./ci/build.sh
      - step:
          name: Deploy test
          deployment: test
          script:
            - ./ci/deploy.sh test
      - step:
          name: Deploy staging
          deployment: staging
          trigger: manual
          script:
            - ./ci/deploy.sh staging
      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - ./ci/deploy.sh production
```

**Điều kiện của ví dụ:** Các lệnh `./ci/build.sh` và `./ci/deploy.sh` là **script nội bộ giả định**, không được bài này tự tạo. Người học phải bảo đảm chúng tồn tại, được review và xử lý đúng artifact/revision. Không chạy mẫu này nguyên trạng trên repository thật.

Việc khai báo `deployment: production` không **tự bật** giới hạn chỉ admin/nhóm phát hành. Hãy mở settings của environment để xác nhận policy đang có hiệu lực.

### 4.3. Cách quản trị environment trong UI

1. Mở repository trong Bitbucket Cloud.
2. Chọn **More actions (…) → Settings**.
3. Trong phần **Pipelines**, mở **Deployments**.
4. Chọn environment cần quản lý, ví dụ `Production`.
5. Kiểm tra **tên, loại environment, deployment variables và phần quyền triển khai** có sẵn cho gói.
6. Khi cần environment mới, thêm dưới đúng loại Test/Staging/Production rồi dùng **đúng tên** trong YAML.
7. Mở dashboard Deployments để đọc lịch sử và tình trạng từng environment.

Tên trong `deployment: ...` phải khớp **tên environment đã cấu hình**. Loại môi trường dùng để sắp thứ tự và hiển thị, không tự quyết định nhóm nào được truy cập.

## 5. Ma trận quyền: đọc, chạy pipeline, quản trị và deploy

| Vai trò/quyền | Có thể làm gì? | Điều không được suy ra |
| --- | --- | --- |
| **Repository Read** | Xem mã hoặc kết quả được phép | Không được chạy manual pipeline chỉ với quyền Read. |
| **Repository Write** | Thay đổi mã trong phạm vi cho phép; chạy/tiếp tục manual pipelines phù hợp | Không tự vượt qua deployment permissions đã hạn chế production. |
| **Repository Admin** | Quản trị repository và cấu hình Deployments/Pipelines | Không phải lựa chọn mặc định cho mọi người phát hành; nguyên tắc đặc quyền tối thiểu vẫn áp dụng. |
| **Được thêm vào danh sách deployment permissions** | Đủ điều kiện được xét quyền deploy environment đã chọn | Nếu không có Write của repository thì **vẫn không thể tự kích hoạt deployment**. |
| **PR reviewer / merge approver** | Đánh giá mã, phê duyệt hoặc merge trong quyền tương ứng | Quyền PR review/merge không tự trở thành quyền deploy. |
| **Service account / cloud role** | Thực hiện API deployment khi có credential/scope hợp lệ | Quyền trong Bitbucket không tự cấp quyền ở Kubernetes, AWS hoặc hệ thống đích. |

**Quy tắc kết hợp:** Nếu environment được giới hạn bằng custom deployment permissions, người bấm deploy cần **cả quyền chạy pipeline trên repository** và **được phép deploy environment**. Một người Read dù nằm trong allowlist deployment cũng không thể tự bấm chạy. Cần tránh cấp Admin chỉ để người dùng thực hiện một hành động phát hành đã được quản trị.

## 6. Deployment permissions trên Bitbucket Premium

### 6.1. Phân biệt các hình thức giới hạn

Trong phần Deployments của repository, nhóm có thể gặp:

- Giới hạn chỉ **admin** được deploy vào environment theo tùy chọn hỗ trợ.
- Giới hạn deploy theo **branch** để chỉ nguồn mã được tin cậy như `main` đi vào production.
- **Custom deployment permissions**: chỉ những user/group nằm trong danh sách cho phép mới được kích hoạt deployment vào environment.
- Chính sách khác như **deployment checks**, quyền cloud role và cổng doanh nghiệp bên ngoài.

Theo tài liệu Atlassian, **custom deployment permissions chỉ dành cho Bitbucket Premium**. Các tùy chọn hạn chế chỉ-admin/branch trong Deployments cũng phải kiểm tra mức gói hiện tại; không mô tả chúng như quyền luôn có trên Free/Standard.

**Không trộn lẫn:** Branch restriction trên Git kiểm soát push/merge branch; branch restriction trong **Deployments** kiểm soát nhánh được phép **triển khai đến môi trường**. Hai loại có thể hỗ trợ cùng một chính sách nhưng không thay thế nhau.

### 6.2. Thiết lập danh sách người/nhóm được deploy

Điều kiện: Pipelines đã bật, repository có deployment environment, người thực hiện có **repository Admin**, gói Premium và công ty đã xác định nhóm phát hành.

1. Mở **Repository → More actions (…) → Settings → Pipelines → Deployments**.
2. Chọn environment **Production**.
3. Tại **Deployment permissions**, chọn **Allow selected users or groups to deploy to this environment**.
4. Chọn **Add users or groups**, tìm nhóm phát hành (ví dụ `release-managers`) hoặc người được chỉ định.
5. Chọn **Confirm** và kiểm tra danh sách sau khi lưu.
6. Kiểm tra user được cấp quyền còn có **repository Write**, nếu cần tự bấm manual deployment.
7. Thử nghiệm bằng **tài khoản Write không được phép** để xác nhận không thể deploy production.
8. Thử nghiệm bằng **tài khoản Write được cho phép** trên lab để xác nhận khả năng kích hoạt.
9. Ghi nhận ai phê duyệt thay đổi ACL, thời gian hiệu lực và kế hoạch thu hồi quyền sau đợt phát hành.

Tài liệu Atlassian ghi giới hạn tối đa **100 user/group cộng lại trên mỗi environment**. Khi không có user/group nào được cấu hình trong chế độ custom, hành vi trở về thiết lập hiện hành dựa trên tùy chọn **Allow only admins to deploy to this environment**; không tự suy ra “không ai được deploy”.

### 6.3. Tác động với pipeline tự động và scheduled

Điểm rất quan trọng: **deployment permissions có quyền ưu tiên đối với deployment tự động hoặc scheduled**. Nếu môi trường bị hạn chế, step có thể **bị dừng/tạm chờ** và cần **người đủ quyền cho phép tiếp tục**, dù pipeline ban đầu được trigger tự động.

Ví dụ:

```text
Push main -> Build PASS -> Staging PASS
                            |
                      Production step
                      deployment permissions:
                      only release-managers
                            |
                     PAUSED / awaiting user
                            |
                Người đủ Write + ACL cho phép
                            |
                         Continue
```

Do đó việc thêm custom deployment permissions là thay đổi **hành vi vận hành**, không chỉ thay một danh sách ACL. Trước khi bật cho production, kiểm tra các pipeline đang chạy theo lịch và quy trình ứng phó khi không có release manager trực.

### 6.4. Quyền triển khai và nghĩa vụ phê duyệt độc lập

Một user được cho phép bấm “Continue” không nhất thiết là **người đã kiểm thử hoặc phê duyệt business change**. Nếu quy trình bắt buộc **nguyên tắc hai người (four-eyes principle)**, cần thêm bằng chứng:

- Người thực hiện code review/PR approval có được tách khỏi người deploy hay không?
- Ticket release/change request đã được người phụ trách chấp thuận chưa?
- Có thể truy vết người đồng ý, thời điểm và nội dung phiên bản được đồng ý không?
- Có policy hoặc deployment check được hệ thống cưỡng chế, hay chỉ là quy trình thủ công?

**Manual gate + ACL người được deploy** giúp kiểm soát ai bấm và khi nào chạy; nó **không tự cung cấp cơ chế hai người duyệt độc lập bắt buộc**. Muốn cưỡng chế đầy đủ, phải tích hợp kiểm soát phê duyệt phù hợp theo tính năng/tổ chức.

## 7. Manual gate: `trigger: manual` hoạt động như thế nào?

### 7.1. Cách cấu hình

`trigger: manual` đặt trên **step**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./ci/build-and-test.sh
      - step:
          name: Manual production deployment
          deployment: production
          trigger: manual
          script:
            - ./ci/deploy.sh production
```

Khi step trước hoàn thành thành công, pipeline **chờ thao tác tiếp tục trong giao diện Pipelines**. Bitbucket không tự chạy `./ci/deploy.sh production` chỉ vì commit đã được push.

Theo tài liệu chính thức, manual steps/stages:

1. **Không thể là step/stage đầu tiên** của một pipeline tự động.
2. Chỉ được tiếp tục **theo đúng thứ tự** cấu hình; không bỏ qua một manual step ở giữa để chạy step sau.
3. Chỉ được trigger khi step/stage trước đó **thành công**.
4. Cần người thao tác có **repository Write** và tuân thủ deployment permissions áp dụng.
5. Được tiếp tục từ **giao diện Pipelines**, không tự biến thành phê duyệt độc lập chỉ vì có nút bấm.

Khi muốn **cả pipeline chỉ chạy theo yêu cầu**, dùng **`pipelines.custom`** thay vì đặt `trigger: manual` ở step đầu.

### 7.2. Custom pipeline khác manual step

| Nhu cầu | Cấu hình | Kết quả |
| --- | --- | --- |
| Tự động chạy build khi push, sau đó chờ production | `branches.main` + step cuối `trigger: manual` | Build tự chạy; người có quyền tiếp tục phần deploy. |
| Chỉ chạy toàn bộ job khi người có quyền chủ động bấm Run pipeline | `pipelines.custom` | Pipeline không tự chạy theo push; bước đầu có thể là step tự động **bên trong một pipeline được khởi chạy thủ công**. |
| Muốn nhiều bước cùng chịu một cổng thủ công | `stage` với `trigger: manual` | Cả stage chỉ chạy khi được tiếp tục; áp dụng giới hạn stage tương ứng. |
| Chỉ giới hạn ai deploy production | Custom deployment permissions ở environment | Phải kiểm tra **gói Premium**, Write và user/group được phép. |
| Chỉ hạn chế merge vào main | Branch restrictions và merge checks | Không tự tạo cổng deploy, vẫn phải có deployment policy riêng. |

**Ví dụ custom pipeline** (không triển khai thật):

```yaml
pipelines:
  custom:
    inspect-release:
      - step:
          name: Inspect selected commit
          script:
            - echo "Inspecting commit $BITBUCKET_COMMIT"
            - git rev-parse HEAD
```

Người đủ quyền có thể chọn `Pipelines → Run pipeline`, chọn branch và custom pipeline để chạy. Đây là **pipeline được kích hoạt thủ công**, không phải một step manual bắt buộc phải có step trước.

### 7.3. Manual stage

Khi muốn một cổng trước **cả nhóm bước** như deploy staging/production, có thể đặt `trigger: manual` trên **stage**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and verify
          script:
            - ./ci/build-and-test.sh
      - stage:
          name: Production release stage
          deployment: production
          trigger: manual
          steps:
            - step:
                name: Publish release
                script:
                  - ./ci/deploy.sh production
            - step:
                name: Verify production health
                script:
                  - ./ci/check-health.sh production
```

**Khác biệt:** Khi `trigger: manual` nằm trên stage, bạn xác nhận **cả stage**. Không đặt thêm một manual step **bên trong** stage: stage không hỗ trợ manual child step; nếu cần hai cổng phê duyệt tách biệt, dùng các step/stage hợp lệ ở các vị trí riêng.

Trong deployment stage, quyền deployment được áp dụng cho toàn bộ stage theo cơ chế tương ứng và deployment variables có thể được dùng trong các step thuộc stage. Cần kiểm tra giới hạn step/parallel và artifact khi phối hợp với nhiều stage.

## 8. Ví dụ đầy đủ: build một lần, staging trước, production có cổng thủ công

### 8.1. Giả định của ví dụ

Repository Maven Java có `pom.xml` ở gốc, dùng JDK 21 và tạo JAR trong `target/`. Nhóm đã chuẩn bị hai script **được code review**:

- `ci/deploy.sh` nhận tên environment và đường dẫn **artifact có kiểm chứng**, sử dụng credential từ môi trường đó.
- `ci/smoke-test.sh` chạy health checks sau khi staging hoặc production đổi phiên bản.

Các script này **không được tạo trong bài**; YAML dưới là **template tích hợp**, chỉ hoạt động sau khi nhóm xây dựng và kiểm thử chúng. Không điền endpoint production, token hoặc tài khoản có quyền cao vào file YAML.

### 8.2. Cấu hình `bitbucket-pipelines.yml`

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Build, test and package
          caches:
            - maven
          script:
            - java -version
            - mvn -B -ntp clean verify
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
          artifacts:
            - "target/*.jar"
            - "target/surefire-reports/**"

      - step:
          name: Deploy same artifact to staging
          deployment: staging
          script:
            - test -x ci/deploy.sh
            - ./ci/deploy.sh staging target/*.jar
            - ./ci/smoke-test.sh staging

      - step:
          name: Approve and deploy to production
          deployment: production
          trigger: manual
          script:
            - test -x ci/deploy.sh
            - ./ci/deploy.sh production target/*.jar
            - ./ci/smoke-test.sh production
```

**Đây không phải lệnh triển khai vào một provider cụ thể.** Script `ci/deploy.sh` trong repo phải tự xác minh chính xác một artifact JAR, identity/digest, environment, quyền và chiến lược rollback; không được dùng glob `target/*.jar` mà không xử lý trường hợp nhiều JAR. Nếu dùng image chỉ có Maven nhưng thiếu CLI của cloud provider, phải cung cấp công cụ triển khai theo phương pháp đã được thẩm định.

### 8.3. Ý nghĩa của cổng trong pipeline

- **Build step** chạy theo push vào `main`, test trước khi lưu JAR.
- **Staging step** gắn với môi trường `staging`; deployment variables staging có hiệu lực cho bước này.
- **Production step** được chờ ở `trigger: manual`; nếu có custom deployment permissions, **chỉ người có Write và nằm trong allowlist** mới được kích hoạt.
- **Không rebuild** lại JAR giữa staging và production; sử dụng artifacts được truyền từ build step (theo mặc định download artifacts) để giảm sai khác dependency/source.
- Khi step trước fail, không được tự bấm qua để chạy production.
- Nếu production đã có một deployment in progress, Bitbucket có thể tạm dừng job deployment tiếp theo vào cùng environment.
- Reviewer phải đối chiếu source commit, build status, PR approvals và môi trường trước khi bấm.

**Giới hạn lớn:** Artifact của Bitbucket Pipelines được giữ **14 ngày** sau step tạo artifact. Khi hết hạn, manual step/stage ở phía sau cần artifact **không thể chạy tiếp** trong run đó. Với release cần chờ lâu hơn, nên dùng **artifact registry/storage bất biến được quản trị**, giữ checksum/version rồi thiết kế pipeline phát hành mới theo quy trình đúng quyền, thay vì phụ thuộc vào artifact tạm.

## 9. Quản lý deployment variables và secrets đúng môi trường

### 9.1. Scope của variables

Bitbucket Pipelines cho phép cấu hình biến ở những cấp thường gặp:

| Cấp biến | Phạm vi | Ví dụ phù hợp |
| --- | --- | --- |
| **Workspace variables** | Nhiều repository trong workspace | Thông số chung ít nhạy cảm, token chỉ khi bắt buộc và được quản trị. |
| **Repository variables** | Một repository | Endpoint test, feature flags cấp repo. |
| **Deployment variables** | Một **deployment environment** cụ thể | `DEPLOY_ENDPOINT`, secret triển khai staging/production. |
| **Pipeline variables** | Giá trị truyền cho một lần chạy hỗ trợ | Release input không nhạy cảm hoặc version đã được kiểm soát. |

Theo tài liệu Atlassian, thứ tự ghi đè tên biến thường là **Pipeline → Deployment → Repository → Workspace**. Không dùng chung tên biến nhạy cảm ở nhiều cấp mà không hiểu tên nào sẽ thắng trong từng step. Đặc biệt, không sử dụng input tùy ý của custom pipeline như một cách ghi đè destination production ngoài policy.

### 9.2. Cấu hình secrets production

Quy trình:

1. Mở **Repository settings → Pipelines → Deployments → Production**.
2. Tạo deployment variable, ví dụ `DEPLOY_TARGET` hoặc `DEPLOY_CREDENTIAL`, và bật **secured** với secret phù hợp.
3. Cấp cho cloud/cluster role **chỉ quyền cần để deploy** vào môi trường đó; ưu tiên credential ngắn hạn/OIDC nếu nhà cung cấp hỗ trợ.
4. Với staging, dùng **biến và credential khác**, không tái sử dụng token production.
5. Trong YAML, chỉ đọc `$DEPLOY_TARGET` hoặc `$DEPLOY_CREDENTIAL` ở bước deployment được phép; không commit giá trị.
6. Kiểm tra logs, artifacts, cache và output của tool trước khi kết luận secret đã được che đủ; một secret bị biến đổi có thể không được masking đầy đủ.
7. Khi thay người deploy, sửa group ACL và rotate/revoke credential theo chính sách.

```yaml
pipelines:
  custom:
    review-deployment-config:
      - step:
          name: Check non-secret configuration
          deployment: test
          script:
            - test -n "$DEPLOY_TARGET"
            - echo "Deployment configuration present"
```

Đoạn trên chỉ kiểm tra **có biến hay không**, không thực hiện deployment. Nếu chạy nó với `deployment: test`, Bitbucket vẫn có thể **ghi nhận một deployment thành công** trên dashboard dù ứng dụng không thay đổi. Chỉ dùng với environment **lab riêng** và hiểu rõ tác động lịch sử; cách thực hành hoàn toàn không tạo deployment record sẽ được trình bày ở mục 14.

### 9.3. Tại sao manual không đủ bảo vệ secret?

Một người có repository Write có thể chỉnh `bitbucket-pipelines.yml` trên branch mà họ sở hữu. Nếu họ được quyền chạy một step có secret production, lệnh trong step có thể đọc secret trong phạm vi quyền được cấp.

Vì vậy phải kết hợp:

- Kiểm soát ai có quyền **chỉnh pipeline config và merge vào branch bảo vệ**.
- Giới hạn ai được **trigger deployment environment**.
- Tách **deployment variables** theo environment; không đặt production token toàn cục.
- Kiểm soát **branch được phép deploy** vào production khi gói hỗ trợ.
- Dùng tài khoản/role cloud ít quyền nhất và định danh release.
- Rà soát mã CI, script deploy, pipe, runner và các dependency được tải khi deploy.

**Secured variable giúp giảm lộ giá trị trong UI/logs, không biến mã không tin cậy thành an toàn**. Người được chạy code ở môi trường có credential cần được kiểm soát riêng.

## 10. Quy trình phê duyệt production: checklist trước khi bấm Continue

Cổng manual có giá trị khi người phát hành thực sự kiểm chứng bằng chứng. Một quy trình tối thiểu:

| Nhóm kiểm tra | Nội dung phải xác nhận |
| --- | --- |
| **Nguồn mã** | Đúng repository, branch đích, commit hash và PR đã merge. |
| **Chất lượng** | Build/test và các kiểm tra bắt buộc đạt; không chỉ nhìn build của commit cũ. |
| **Phê duyệt** | PR approvals, release/change request, người duyệt độc lập nếu chính sách yêu cầu. |
| **Artifact** | Artifact ID/digest, phiên bản trên staging, không rebuild tùy tiện. |
| **Môi trường** | `deployment: production` đúng tên, không nhầm staging; scripts và endpoints chính xác. |
| **Quyền** | Người bấm có Write + quyền deploy production; credential/role đúng phạm vi. |
| **Cửa sổ triển khai** | Không trùng maintenance, incident hoặc freeze; có kênh thông báo và người trực. |
| **Quan sát** | Metrics, health checks, error budget và dashboard sẵn sàng. |
| **Khôi phục** | Biết phiên bản trước, snapshot/backup thích hợp, cách rollback, người chịu trách nhiệm. |

**Không bấm Continue khi:** Chưa rõ commit nào sẽ deploy, artifact từ build khác, có sự cố đang diễn ra, chưa có rollback, build bắt buộc fail, hoặc người phát hành chưa được ủy quyền.

### 10.1. Thao tác ở giao diện Pipelines

1. Vào **Repository → Pipelines**, chọn pipeline run của **commit dự định phát hành**.
2. Xác nhận build/staging đã hoàn thành phù hợp; mở logs khi cần.
3. Tìm step/stage **manual** đang chờ.
4. Đọc tên môi trường, commit, trạng thái trước đó, thông tin deployment và bằng chứng release approval.
5. Người đủ quyền chọn nút **Run/Continue** (tên có thể thay đổi theo giao diện).
6. Theo dõi deployment step, kiểm tra health, ghi release ID/commit và kết luận.
7. Nếu thất bại, đánh giá nguyên nhân trước khi rerun; không bấm lại liên tục khi hệ thống đích có thể đã nhận lệnh deploy.

### 10.2. Không biến manual gate thành nút “bỏ qua kiểm thử”

Manual steps chỉ được chạy **theo thứ tự** sau các bước trước đã thành công. Nếu build fail, sửa lỗi và tạo build mới; đừng tạo một “release-only” custom pipeline có production credentials để đi tắt khỏi kiểm thử mà không có policy độc lập.

Nếu tổ chức cần hotfix, rollback hoặc emergency deploy, nên có **quy trình được công bố trước** với quyền, approval/audit và giới hạn rõ ràng; không trao Admin đại trà trong lúc khẩn cấp.

## 11. Deployment history, concurrency và artifact retention

### 11.1. Theo dõi ai đã triển khai và bản gì

Trong **Deployments dashboard**, bạn có thể xem:

- Environment và deployment history.
- Pipeline run và trạng thái triển khai.
- **Ai kích hoạt** nếu đó là manual step.
- Thời điểm triển khai.
- Commit và diff so với lần deploy trước.
- Jira work items được liên kết qua issue key khi tích hợp phù hợp.

Các dữ liệu này giúp kiểm toán và đối chiếu release, nhưng không chứng minh tuyệt đối **bản thực sự đang chạy ngoài hạ tầng** nếu script deployment bị lỗi hoặc chỉ echo success. Health check, provider deployment ID và monitoring vẫn cần thiết.

### 11.2. Chỉ một deployment đang chạy trong cùng environment

Bitbucket Cloud Deployments theo dõi việc **chỉ có một deployment in progress trên mỗi environment**. Một pipeline khác muốn deploy cùng environment trong lúc đó có thể bị **pause**, và được tiếp tục sau khi lượt đang chạy kết thúc.

Tình huống:

```text
Pipeline A -> production deployment đang chạy
Pipeline B -> production deployment muốn bắt đầu
                         |
                         v
                    PAUSED / queued
                         |
                         v
       Kiểm tra A xong, xác minh B vẫn cần deploy
                         |
                         v
               Người được quyền resume B
```

Không tự động tiếp tục B chỉ vì A đã xong: B có thể chứa commit **cũ hơn** hoặc bị vượt qua bởi release khác. Cần so sánh commit/artifact và kế hoạch phiên bản, tránh stale deployment ghi đè bản mới.

### 11.3. Artifact hết hạn sau 14 ngày

Theo tài liệu Step options và Pipeline artifacts, artifact Pipelines được lưu **14 ngày** kể từ khi tạo. Khi manual step ở sau cần artifact đã hết hạn, nó **không thể chạy** trong pipeline run đó.

Giải pháp vận hành:

- Đặt thời gian phê duyệt hợp lý.
- Dùng artifact registry có checksum, immutable release version và retention phù hợp khi cần chờ lâu.
- Không tự rebuild một branch di động rồi gọi đó là “cùng bản đã kiểm thử”.
- Lưu commit hash, digest, build ID, test status để đối soát; khi cần chạy mới phải dùng workflow được phê duyệt.
- Với manual deployment không dùng artifact trong run, vẫn kiểm tra chính xác bản nguồn và trạng thái current production.

## 12. Rủi ro vượt cổng và biện pháp bảo vệ nhiều lớp

| Rủi ro | Cách xảy ra | Biện pháp |
| --- | --- | --- |
| Người có Write bất kỳ bấm deploy | Có manual step nhưng **không** có ACL environment | Bật deployment permissions trên gói hỗ trợ, xác nhận bằng tài khoản âm tính. |
| Chỉ hạn chế branch Git nhưng deployment vẫn chạy từ branch khác | Branch merge restriction không thay deployment branch restriction | Cấu hình hạn chế branch ngay ở Deployments khi hỗ trợ. |
| Production token ở workspace variables | Nhiều job/nhánh có thể tiếp cận secret rộng hơn cần thiết | Chuyển sang **deployment secured variable**, phân tách môi trường. |
| PR YAML bị chỉnh để gọi lệnh phá hoại | Người sửa branch thay script deploy trước khi chạy | Review YAML và scripts, protect main, hạn chế quyền runner/cloud role. |
| Người triển khai cũng tự phê duyệt business change | Manual gate không bắt buộc “hai người” | Áp dụng quy trình/phần mềm phê duyệt độc lập và lưu bằng chứng. |
| Bước manual bị giữ quá 14 ngày | Artifact đã hết hạn | Dùng artifact registry bất biến và pipeline phát hành phù hợp. |
| Rerun deploy nhân đôi tác dụng | Script không idempotent, timeout sau khi provider đã tạo release | Release ID, idempotency key, kiểm tra trạng thái đích trước khi retry. |
| Pipeline mới deploy commit cũ hơn | Queue/pause sai thứ tự hoặc tiếp tục run cũ | So sánh target revision, environment history và current version trước khi deploy. |
| Deployment dashboard báo xanh nhưng provider chưa cập nhật | Script chỉ in log hoặc không xác minh trạng thái | Bắt buộc health/provider status và nonzero exit code khi lỗi. |
| Deployment permission làm dừng job tự động | ACL có hiệu lực trên scheduled/automatic deploy | Cập nhật lịch trực và quy trình resume; kiểm tra trước khi bật policy. |
| Dùng self-hosted runner đặc quyền cho PR chưa tin cậy | Script/runner có network và credentials production | Tách runner, hạn chế nguồn trigger, deployment permissions và sandbox. |
| Cần emergency hotfix nên tắt hết quyền | Chưa có quy trình break-glass | Thiết kế trước tài khoản/quy trình khẩn cấp có audit, timeout và thu hồi quyền. |

**Bảo vệ hiệu quả là tổ hợp**, không phải chỉ một dòng YAML. Quyền dựa trên con người, mã được review, bí mật môi trường, quyền cloud/cluster, health check và khả năng khôi phục phải nhất quán.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không có nút Continue/Run manual | Không có repository Write, step chưa đến lượt, hoặc deployment permission chặn | Kiểm tra Write, trạng thái trước step, ACL environment và UI. |
| `trigger: manual` ở bước đầu bị từ chối | Manual step/stage không được đứng đầu pipeline tự động | Thêm bước build đầu tiên hoặc chuyển toàn pipeline sang `custom`. |
| Bước manual không chạy dù build trước đã pass | Artifact đã hết hạn, deployment khác in progress, quyền chưa đủ | Xem tuổi artifact, deployment dashboard và permissions. |
| Người Read được thêm vào allowlist vẫn không deploy được | Chưa có repository Write | Cấp Write đúng phạm vi nếu công việc thực sự cần; không cấp Admin vô cớ. |
| Environment không thấy trong dashboard | Không khai báo `deployment` đúng tên hoặc chưa có step chạy | Kiểm tra YAML và environment configuration. |
| YAML lỗi thứ tự deployment | Đặt production trước staging/test | Sắp xếp Test → Staging → Production. |
| Người không thuộc nhóm phát hành vẫn deploy được | Deployment ACL chưa bật/nhầm environment, tùy chọn admin-only khác | Xác nhận policy đang hoạt động và thử với tài khoản không được phép. |
| Scheduled deploy bị pause sau khi thêm ACL | Custom deployment permissions ưu tiên hơn automated/scheduled | Sắp lịch người có quyền resume và thiết kế approval phù hợp. |
| Pipeline dùng staging secret khi deploy production | Dùng sai `deployment` hoặc biến tên trùng/scope nhầm | Kiểm tra tên environment, variable precedence, không in secret. |
| Build xanh nhưng merge/release bị chặn | Thiếu approval, merge check hoặc gate khác | Mở PR checklist và deployment pipeline, phân biệt lớp kiểm soát. |
| Bước deploy thành công nhưng app không đổi version | Script không deploy thật hoặc kiểm tra health thiếu | Xem provider job ID, revision đang chạy, script exit code. |
| Rerun sau 14 ngày không được | Pipeline artifacts đã hết hạn | Dùng release artifact registry hoặc quy trình tạo run mới với digest cố định. |
| Hai pipeline cùng deploy production | Concurrency control pause lượt đến sau | Đối chiếu release chronology, không cho pipeline cũ lấn phiên bản mới. |
| Bị lỗi 403 tại API cloud provider | Token thiếu scope/role ở hệ thống đích | Kiểm tra IAM/role/cloud policy; quyền Bitbucket không tự cấp quyền provider. |
| Không mở được phần custom permissions | Gói chưa Premium hoặc người dùng không có repo Admin | Xác nhận plan và quyền; không cam kết tính năng tồn tại ở Free/Standard. |

Quy trình điều tra hữu ích: **(1) đúng pipeline/commit? → (2) đúng environment? → (3) step trước đã pass? → (4) có Write và deployment ACL? → (5) artifact còn hạn? → (6) deployment concurrency? → (7) quyền/health ở hệ thống đích?**.

## 14. Bài thực hành an toàn: thử manual gate không triển khai thật

### 14.1. Mục tiêu và phạm vi

Tạo một **custom pipeline chỉ dùng echo và artifact văn bản** để quan sát cổng thủ công mà **không gắn `deployment: production`** và **không gọi bất kỳ dịch vụ production**. Nhờ vậy người học thấy cách pause/continue mà không tạo lịch sử triển khai giả hoặc vô tình đổi trạng thái ứng dụng thật.

**Điều kiện:** Repository lab, người dùng có Write được cấp phép và Pipelines đã bật. Chỉ thực hành bằng dữ liệu giả.

### 14.2. Cấu hình lab

```yaml
image: alpine:3.20

pipelines:
  custom:
    approval-gate-lab:
      - step:
          name: Prepare a mock release
          script:
            - mkdir -p out
            - printf "mock-release=%s\n" "$BITBUCKET_COMMIT" > out/release.txt
            - cat out/release.txt
          artifacts:
            - "out/release.txt"

      - step:
          name: Manually review and continue
          trigger: manual
          script:
            - test -s out/release.txt
            - echo "Manual gate passed in lab"
            - cat out/release.txt
```

**Ý nghĩa:** Custom pipeline chỉ chạy khi người đủ quyền chủ động chọn chạy. Step thứ nhất ghi `out/release.txt`. Step thứ hai **chờ thao tác manual**; sau khi được tiếp tục, kiểm tra artifact được chuyển thành công. Không có `deployment` nên đây là **mô phỏng cổng**, **không tạo một deployment record**.

Image `alpine:3.20` chỉ là tag minh họa; kiểm tra image/tag còn được hỗ trợ và chính sách sử dụng trước khi chạy.

### 14.3. Các bước thực hành

1. Tạo branch lab, thêm YAML vào `bitbucket-pipelines.yml` và yêu cầu review trong phạm vi thử nghiệm.
2. Mở **Pipelines → Run pipeline**, chọn branch và `approval-gate-lab`.
3. Kiểm tra step `Prepare a mock release` thành công; step manual vẫn đang chờ.
4. Ghi lại commit hash và đường dẫn mock artifact.
5. Với tài khoản có Write được phép, tiếp tục step manual trên UI.
6. Xác nhận logs hiển thị đúng commit trong `out/release.txt` và step hoàn thành.
7. Thử dùng tài khoản chỉ có Read để xác nhận **không** thể tự kích hoạt manual pipeline.
8. Với tổ chức có Premium, dùng **environment lab riêng** để thử custom deployment permissions bằng hai tài khoản: một trong allowlist, một ngoài allowlist. Không dùng Production thật.
9. Quan sát rằng trong pipeline **không có deployment** ở ví dụ này, nên custom deployment ACL **không được kiểm tra**: đó là điểm phân biệt giữa thử manual và thử quyền environment.
10. Gỡ/hoàn nguyên cấu hình và các quyền lab tạm thời theo quy trình.

### 14.4. Bài tập tình huống

| Tình huống | Quyết định đúng |
| --- | --- |
| Developer có Write nhưng không thuộc nhóm production | Có thể chạy pipeline thường; không được tiếp tục production deployment nếu ACL được cấu hình đúng. |
| Người quản lý phát hành có trong allowlist nhưng chỉ có Read | Vẫn không thể chạy/tiếp tục manual deployment; cần Write phù hợp. |
| Step build fail, production manual đang ở sau | Không thể bỏ qua bước fail; cần sửa và chạy lại theo quy trình. |
| Release chờ phê duyệt 16 ngày và cần artifact của build | Artifact Pipelines có thể đã hết hạn (14 ngày); cần kho artifact được quản trị hoặc quy trình chạy mới. |
| PR đã merge nhưng không có người được phép deploy trực | Không tùy tiện mở ACL cho mọi developer; kích hoạt quy trình on-call/escalation. |
| Team muốn “bấm deploy = đủ hai người duyệt” | Chưa đủ; cần quy trình/hệ thống bắt buộc phê duyệt độc lập và lưu bằng chứng. |
| Scheduled production deploy ngừng chạy sau khi thêm deployment ACL | Đây có thể là hành vi được tài liệu mô tả; cần người có quyền resume. |
| Một lần release được gửi lên production hai lần | Kiểm tra idempotency, target revision, concurrency và trạng thái provider trước khi retry. |

### 14.5. Biên bản xác minh

```text
Repository / branch / commit: [repo lab / branch / full hash]
Pipeline: approval-gate-lab
Step 1 result: [SUCCESSFUL/FAILED, artifact path]
Manual gate: [đang chờ / đã tiếp tục / bị từ chối]
Người thao tác (được phép ghi nhận): [user hoặc role]
Repository permission: [Read/Write/Admin]
Environment: [không dùng deployment thật ở lab]
Premium deployment ACL test (nếu có):
  Environment lab / user allowlist / user denied / result
Artifact: [mock release file, còn hạn hay không]
Audit: [pipeline run URL, timestamp, step logs đã che bí mật]
Kết luận: [manual gate hoạt động / cần sửa quyền / cần kiểm tra thêm]
```

## 15. Câu hỏi tự kiểm tra

1. Người được merge PR có tự được triển khai production không? Vì sao?
2. Một step `trigger: manual` khác custom pipeline ở điểm nào?
3. Có thể đặt `trigger: manual` ở step đầu của pipeline tự động không?
4. Ai có thể tiếp tục một manual step trong Bitbucket Cloud?
5. Deployment permissions bổ sung điều kiện gì so với repository Write?
6. Tại sao user có tên trong deployment allowlist nhưng chỉ có repository Read vẫn không deploy được?
7. Những tùy chọn hạn chế môi trường nào phụ thuộc gói Premium?
8. Khi một deployment environment có ACL tùy chỉnh, automatic/scheduled steps có thể bị tác động ra sao?
9. Vì sao `deployment: production` không tự chứng minh ứng dụng đã được phát hành?
10. Nếu dùng `trigger: manual` trên stage, có thể đặt thêm manual step ở trong stage không?
11. Vì sao một JAR kiểm thử trên staging nên được tái sử dụng cho production thay vì rebuild từ branch?
12. Artifact Pipelines tồn tại bao lâu, và điều gì xảy ra nếu manual gate chờ quá hạn?
13. Điều gì có thể xảy ra khi pipeline B deploy vào production trong lúc pipeline A còn đang triển khai?
14. Deployment variable, repository variable và pipeline variable có thứ tự ghi đè như thế nào?
15. Vì sao manual gate không tự bảo đảm nguyên tắc hai người phê duyệt?
16. Nếu người dùng bị chặn ở Bitbucket nhưng script deploy thất bại với cloud 403, hai vấn đề quyền khác nhau thế nào?

## 16. Checklist hoàn thành

- [ ] Tôi phân biệt được PR review/merge checks, manual step và deployment permissions.
- [ ] Tôi biết Bitbucket Pipelines dùng `deployment: environment-name` để theo dõi triển khai.
- [ ] Tôi biết thứ tự loại môi trường Test → Staging → Production.
- [ ] Tôi biết người tiếp tục manual step cần quyền Write; manual step không được đứng đầu pipeline tự động.
- [ ] Tôi có thể phân biệt `pipelines.custom` và `trigger: manual`.
- [ ] Tôi biết manual trigger có thể đặt trên stage nhưng không đặt manual child step trong stage.
- [ ] Tôi biết custom deployment permissions theo user/group là tính năng Premium.
- [ ] Tôi biết người chỉ có Read dù thuộc allowlist không tự được chạy deployment.
- [ ] Tôi hiểu quyền deployment cũng có thể tạm dừng scheduled/automated pipelines.
- [ ] Tôi biết cách cấu hình deployment environment, user/group và deployment variables ở UI.
- [ ] Tôi bảo vệ main/CI scripts, dùng secured variables riêng cho staging và production.
- [ ] Tôi hiểu manual gate không thay thế approval độc lập hoặc quyền cloud provider.
- [ ] Tôi biết artifact cần đúng revision/digest và thời hạn lưu là 14 ngày.
- [ ] Tôi biết theo dõi Deployments history, người kích hoạt, trạng thái và concurrency.
- [ ] Tôi có thể phân biệt lỗi quyền Bitbucket, quyền cloud provider và lỗi script deploy.
- [ ] Tôi thực hành được manual gate trong môi trường lab **không triển khai thật**.
- [ ] Tôi có phương án rollback, audit và xác minh version trước mọi bước phát hành quan trọng.

**Kết luận:** Một quy trình triển khai có kiểm soát phải đặt **quyền** và **thời điểm phát hành** trên hai lớp riêng: **`trigger: manual`** tạo điểm dừng để con người quyết định tiếp tục, còn **deployment permissions** xác định **những ai được quyền thực hiện deployment vào từng environment**. Khi kết hợp với bảo vệ branch, PR review, build/merge checks, secrets theo môi trường, artifact bất biến và quan sát sau phát hành, nhóm mới có thể triển khai Bitbucket Cloud an toàn, truy vết được và không trao quyền quá mức.

## Tài liệu tham khảo chính thức

- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Set custom deployment permissions for your environments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Scheduled and manually triggered pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/)
- [Step options: trigger and deployment — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Stage options: manual deployment stages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/)
- [Bitbucket deployment guidelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Deployment concurrency control — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/concurrency-control/)
- [Enable and add deployment checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [View your pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/)
