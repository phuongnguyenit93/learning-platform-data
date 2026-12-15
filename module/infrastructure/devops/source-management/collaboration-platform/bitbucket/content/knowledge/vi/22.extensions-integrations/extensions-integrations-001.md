# Kết nối Jenkins hoặc Bamboo và trả trạng thái build về Bitbucket Cloud

> **Chương:** Tích hợp mở rộng  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket bằng workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** **Bitbucket Cloud** làm nơi lưu mã nguồn và hiển thị **commit build statuses** từ CI bên ngoài; **Jenkins** hoặc **Bamboo Data Center** thực hiện build. Bài tập dùng workspace `commerce-team`, repo `payment-api`, Jenkins/Bamboo sandbox và địa chỉ giả định. Không cấu hình trên CI hoặc repository production nếu chưa được cấp quyền.

Nhóm phát triển `payment-api` lưu Git trên Bitbucket Cloud nhưng CI vẫn chạy bằng Jenkins vì có toolchain nội bộ. Nhóm khác dùng Bamboo Data Center để build và kiểm thử trên các agents có sẵn. Người review muốn thấy ngay trong pull request (PR): **commit mới nhất đã được build chưa, build đang chạy hay thất bại, và liên kết tới log nào?** Nếu kết quả chỉ nằm trong Jenkins/Bamboo, người review phải đổi công cụ thủ công và có thể nhầm một build xanh của commit cũ với commit hiện tại.

Giải pháp là nối **hai luồng**:

1. **Bitbucket → CI:** webhook hoặc cơ chế phát hiện thay đổi báo cho Jenkins/Bamboo biết có commit, branch hoặc PR cần kiểm tra.
2. **CI → Bitbucket:** Jenkins/Bamboo gửi **build status** gắn với **Git commit SHA**, có trạng thái, `key`, tên, mô tả và URL đến build run.

**Tư tưởng chính:** webhook dùng để **kích hoạt/đánh thức CI**; commit status dùng để **trả kết quả về Bitbucket**. Đây là hai chiều độc lập: webhook tới Jenkins thành công không chứng minh Jenkins đã gửi build status, và gửi build status `SUCCESSFUL` không chứng minh webhook từng hoạt động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ luồng Bitbucket Cloud → Jenkins/Bamboo → Bitbucket Cloud và chỉ rõ hai kênh tích hợp.
2. Phân biệt `push` webhook, PR webhook, SCM polling, branch indexing và commit-status REST API.
3. Chọn **Jenkins Bitbucket Branch Source** cho Multibranch Pipeline/Organization Folder và nhận biết plugin **Bitbucket** kiểu cũ có endpoint webhook khác.
4. Cấu hình một Jenkins Multibranch Pipeline: Bitbucket branch source, credentials, branch/PR discovery, Jenkinsfile, webhook và build-status notification.
5. Hiểu khi nào cần **Bitbucket Build Status Notifier** hoặc tự gọi API; tránh gửi status trùng.
6. Kết nối **Bamboo Data Center** bằng **Bitbucket Cloud source repository**, plan/branch detection, webhook trigger và credentials.
7. Giải thích việc Bamboo có thể tự cập nhật build status khi dùng đúng repository type và API token.
8. Tạo/đọc trạng thái build bằng REST API `/2.0/repositories/{workspace}/{repo_slug}/commit/{sha}/statuses/build`.
9. Sử dụng `key`, `state`, `name`, `description`, `url`, `refname` đúng mục đích.
10. Thiết kế `key` ổn định cho rerun, không để các status FAILED lịch sử vô tình chặn PR.
11. Phân biệt **source HEAD SHA**, merge test commit và build run number; gắn trạng thái đúng commit của PR.
12. Kết hợp build statuses với PR review, merge checks và branch restrictions mà không coi CI xanh là approval.
13. Bảo vệ tokens, webhook secrets, Jenkins agents, Bamboo agents và các nguồn PR chưa tin cậy.
14. Chẩn đoán lỗi không trigger, webhook 4xx/5xx, build status 401/403/404, SHA sai, key trùng và status `INPROGRESS` bị kẹt.
15. Hoàn thành bài lab an toàn với repository sandbox và không sử dụng credentials sản xuất.

**Điều kiện:** Biết Git SHA, PR, YAML, cơ bản về Jenkins Pipeline hoặc Bamboo plan. Cần quyền quản trị webhook/CI tương ứng; dùng account/token có phạm vi tối thiểu. Các menu có thể khác nhau theo phiên bản plugin/Bamboo; đối chiếu tài liệu chính thức trước khi thao tác.

## 2. Kiến trúc hai chiều: event đi, status về

```text
Developer pushes commit abc123 to feature/payment-timeout
                           │
                           ▼
                Bitbucket Cloud repository
                           │
                           │ repo:push / PR event
                           ▼
                Bitbucket Cloud webhook
                           │ HTTPS + signature
                 ┌─────────┴─────────┐
                 ▼                   ▼
               Jenkins             Bamboo
        (Multibranch job)        (Plan/branch)
                 │                   │
                 ├── Checkout Git SHA
                 ├── Build / lint / test
                 ├── Scan / package
                 └── Record CI outcome
                 │                   │
                 └─────────┬─────────┘
                           │
                           │ POST/PUT commit build status
                           ▼
                 Bitbucket Cloud REST API
                           │
                           ▼
               Build status on commit SHA
                           │
                  Commit / PR Builds panel
                           │
                 Reviewer + merge checks
                           │
                           ▼
                     Merge decision
```

Không nhất thiết cả Jenkins và Bamboo cùng chạy một repository. Nếu cùng chạy, cần xác định rõ công cụ nào kiểm tra việc gì, tránh job trùng và phân biệt hai status keys.

### 2.1. Phạm vi trách nhiệm

| Thành phần | Chịu trách nhiệm | Không thay thế |
| --- | --- | --- |
| **Bitbucket repository** | Git commits, branches, PR, quyền và merge policy | CI runtime |
| **Bitbucket webhook** | Gửi sự kiện đến external CI endpoint | Bảo đảm build hoàn tất |
| **Jenkins** | Lập lịch và chạy Jenkinsfile/jobs/agents | PR approvals |
| **Bamboo** | Chạy plan/jobs/stages/agents theo triggers | Bitbucket branch restrictions |
| **Commit status** | Báo kết quả của một phép kiểm tra gắn commit | Code Insights report chi tiết |
| **Merge checks** | Xem điều kiện merge theo cấu hình/gói | Kiểm thử thực chất |
| **Runner/agent** | Máy thực thi lệnh của CI | Webhook receiver hoặc source repo |

### 2.2. Trạng thái trên PR không nhất thiết là toàn bộ deployment

Build CI có thể thành công trên commit nhưng bản này chưa được triển khai lên Staging hoặc Production. Tránh đặt tên status `PRODUCTION-READY` nếu job chỉ chạy unit tests. Một số phép kiểm tra quan trọng nên có status riêng và tên giải thích rõ.

## 3. Chọn hướng tích hợp: native plugin hay REST API thủ công?

| Nhu cầu | Hướng ưu tiên | Điểm cần kiểm chứng |
| --- | --- | --- |
| Jenkins tự khám phá branches/PRs | **Bitbucket Branch Source** + Multibranch | Branch/PR discovery, Jenkinsfile và webhook |
| Jenkins freestyle job đơn giản | Plugin **Bitbucket** hoặc SCM trigger phù hợp | Endpoint `/bitbucket-hook/` và mapping SCM |
| Jenkins cần tự quyết trạng thái hoặc tên key | Build Status Notifier hay REST API | Không báo trạng thái hai lần |
| Bamboo Data Center có Bitbucket Cloud repo source | **Native Bamboo Bitbucket Cloud integration** | API token, plan trigger, FQDN |
| CI khác hoặc Bamboo chưa publish status | **Commit status REST API** | SHA/key/auth chính xác |
| Muốn bắt buộc build pass trước merge | **Bitbucket merge checks** | Quy tắc đánh giá latest commit và Premium enforcement |

Không nên lắp ba status notifiers cho cùng một Jenkins job chỉ vì mỗi công cụ đều tồn tại. Trước tiên kiểm tra plugin đã gửi status tự động hay chưa.

### 3.1. Hai thuật ngữ “build” dễ nhầm

- **Jenkins/Bamboo build run:** một lần thực thi CI có build number, agent, logs và artifacts.
- **Bitbucket build status:** đối tượng metadata trong Bitbucket gắn vào **commit**; có một `key` để phân biệt phép kiểm tra.

Một build run có thể tạo một hoặc vài statuses, nhưng **không tự** tạo trạng thái mới trong Bitbucket nếu plugin/REST integration chưa hoạt động.

## 4. Chuẩn bị tích hợp và quyền tối thiểu

### 4.1. Danh mục đầu vào

Trước khi thao tác, xác định:

```text
Workspace slug: commerce-team
Repository slug: payment-api
Jenkins URL: https://jenkins.example.test
Bamboo URL: https://bamboo.example.test
Branch: feature/payment-timeout
PR destination: main
Source HEAD: a full commit SHA, obtained from Bitbucket
Webhook events: push and/or PR created/updated
Status keys: ci/jenkins/unit, ci/bamboo/integration
```

Địa chỉ `example.test` chỉ mang tính minh họa; không sử dụng làm webhook thật.

### 4.2. Các quyền cần kiểm tra

| Tác vụ | Người/quyền nên thực hiện |
| --- | --- |
| Thêm webhook trong Bitbucket | Repository administrator hoặc quyền webhook phù hợp |
| Cấu hình Jenkins plugins/credentials | Jenkins administrator |
| Tạo Multibranch Pipeline | Jenkins project/job owner có quyền |
| Cấu hình Bamboo repository và plan | Bamboo admin/project admin theo thiết lập |
| Clone private repo | Identity có quyền đọc repository |
| Gửi commit status về repo | Identity/token có phạm vi API và quyền repo phù hợp |
| Cấu hình merge checks | Repository/project administrator tùy policy |
| Tự động tạo webhook | Credential được phép quản lý webhooks, không mặc định chỉ Read |

**Không dùng token admin workspace toàn quyền** khi một CI chỉ cần đọc mã và ghi status. Xác định scopes cho đúng plugin/version và API endpoint thay vì sao chép một tập scope rộng từ ví dụ cũ.

### 4.3. Tách ba loại credential

1. **SCM checkout credential:** đọc private Git source, chỉ cấp quyền ghi nếu thực sự cần push.
2. **Webhook management credential:** tạo/chỉnh webhook nếu chọn auto-registration.
3. **Commit-status credential:** gọi REST API để cập nhật trạng thái build.

Một integration có thể tái sử dụng credentials khi hợp lệ, nhưng tách ra giúp thu hồi theo chức năng và giảm tác động khi bị lộ.

## 5. Điều kiện mạng, HTTPS và webhook security

Bitbucket Cloud phải gửi HTTPS request tới endpoint CI mà nó được phép tiếp cận.

- Jenkins/Bamboo chạy trong private network có thể cần reverse proxy/gateway được kiểm soát.
- HTTPS certificate phải hợp lệ; không tắt kiểm tra TLS để “sửa nhanh” lỗi.
- Trên Jenkins, **Manage Jenkins → System → Jenkins Location** cần base URL đúng để auto-registration hoạt động.
- Với Bamboo, URL external phải là **FQDN** để build-status links hoạt động đúng theo Atlassian.
- Proxy/firewall phải cho phép inbound webhook đã được bảo vệ và outbound REST API đến Bitbucket.
- Tránh expose dashboard Jenkins/Bamboo, credentials và endpoints quản trị rộng ra Internet.

### 5.1. Kiểm tra chữ ký webhook

Với Bitbucket Branch Source, tài liệu plugin hướng dẫn cấu hình **webhook secret** và bật **signature verification** ở Bitbucket Endpoint. Secret dùng để xác minh payload đến từ nguồn đáng tin và chưa bị thay đổi theo cơ chế ký.

Cần:

1. Tạo secret đủ mạnh, lưu tại Jenkins credentials store.
2. Bật signature verification cho endpoint Bitbucket trong Jenkins.
3. Cấu hình cùng secret tại Bitbucket Cloud webhook.
4. Không log raw secret.
5. Rotate/reconfigure ở cả hai bên khi thay.
6. Giới hạn event types; tránh webhook listener thực thi code dựa vào URL không xác minh.

**Webhook nhận request hợp lệ không tự chứng minh người gửi có quyền chạy job production.** Job authorization và secret access vẫn cần kiểm soát ở Jenkins/Bamboo.

### 5.2. Vì sao không gửi token trong webhook URL?

URL có token có thể xuất hiện trong web server logs, reverse proxy, monitoring hoặc ticket. Hạn chế query tokens; ưu tiên cơ chế signature/header authentication được integration hỗ trợ. Không sao chép endpoints dạng anonymous trigger ngoài hướng dẫn chính thức của plugin.

## 6. Bitbucket webhook events nên đăng ký

Webhook Bitbucket Cloud có các sự kiện như:

| Event family | Mục đích thực tế | Lưu ý |
| --- | --- | --- |
| Repository **Push** | Phát hiện commits/refs mới | Thường là trigger CI chính |
| Pull request **Created** | Build PR mới | Cần plugin/plan hỗ trợ PR |
| Pull request **Updated** | Rebuild khi source/metadata thay đổi | Tránh phát sinh build không cần thiết |
| Pull request **Merged** | Xử lý trạng thái PR đã merge hoặc release trigger | Build theo nhánh đích có thể riêng |
| Pull request **Declined** | Dừng/cleanup PR jobs hoặc branch plan | Tránh chạy CI cho PR đã đóng |
| Commit status created/updated | Phát hiện có build status mới | **Không chọn làm trigger xây lại chính CI** |

### 6.1. Tránh vòng lặp webhook

Một lỗi thiết kế nguy hiểm:

```text
External CI finishes
   → posts commit status
   → Bitbucket emits commit-status-updated event
   → webhook triggers same CI again
   → another status posted
   → loop
```

Chỉ đăng ký các events thật sự cần: push/PR thay đổi mã. Nếu nhận cả status events, listener phải loại bỏ chúng khi quyết định tạo build. Cần idempotency theo `(repo, event, commit SHA, logical job)` để xử lý webhook retry.

### 6.2. Một event không bảo đảm đúng một build

Webhook có thể được gửi lại; plugin có thể scan branch hai lần; push vào nhánh đang có PR có thể kích hoạt branch job lẫn PR job. Do đó phải ghi nhận:

- Delivery/event identifier nếu có.
- Repository, branch, PR id, source SHA.
- Job/plan được chọn.
- Build number/run URL.
- Lý do trigger.
- Cơ chế deduplicate/throttle phù hợp.

Không kỳ vọng webhook là cơ chế exactly-once.

## 7. Jenkins: chọn đúng plugin

Hai plugin phổ biến có tên gần nhau nhưng không tương đương.

| Plugin Jenkins | Thường dùng cho | Webhook URL minh họa |
| --- | --- | --- |
| **Bitbucket Branch Source** | Multibranch Pipeline, Organization Folder, branch/PR discovery | `/bitbucket-scmsource-hook/notify` |
| **Bitbucket** (legacy-style webhook integration) | Freestyle/jobs có trigger “Build when a change is pushed to Bitbucket” | `/bitbucket-hook/` |
| **Bitbucket Build Status Notifier** | Chủ động gửi status bằng build step/Pipeline step | Không nhất thiết tự cung cấp chính webhook này |

**Đây là hai đường webhook khác nhau.** Không gửi webhook dành cho Bitbucket Branch Source tới `/bitbucket-hook/` rồi kỳ vọng multibranch auto-discovery hoạt động. Ngược lại, endpoint của plugin Bitbucket truyền thống yêu cầu **dấu `/` cuối**.

Tài liệu plugin Bitbucket Branch Source được bảo trì trong Jenkins project; khi chọn phiên bản, kiểm tra Jenkins core compatibility, plugin dependencies, security advisories và changelog.

### 7.1. Trường hợp nên dùng Branch Source

- Có nhiều feature branches.
- Muốn phát hiện PR và tạo PR jobs tự động.
- Có Jenkinsfile trong Git.
- Muốn quản trị tổ chức theo workspace/Organization Folder.
- Muốn plugin tự báo build status sau checkout và khi kết thúc.

### 7.2. Trường hợp plugin kiểu cũ còn dùng

- Một Freestyle job đơn giản đã tồn tại.
- Tổ chức chưa chuyển sang Multibranch.
- Chỉ cần trigger khi push thay đổi vào một repo/branch đã khai báo.

Không mặc nhiên di chuyển CI production giữa hai plugin mà chưa kiểm tra build history, credentials, webhook path và status keys.

## 8. Cấu hình Jenkins Bitbucket Branch Source

### 8.1. Cài và kiểm tra plugin

Trong Jenkins sandbox do bạn quản trị:

1. Vào **Manage Jenkins → Plugins**.
2. Cài/kiểm tra **Bitbucket Branch Source** và các dependencies tương ứng.
3. Kiểm tra Jenkins version/plugin compatibility.
4. Vào **Manage Jenkins → System** tìm Bitbucket Endpoints/Jenkins Location.
5. Xác nhận Jenkins URL là public HTTPS URL đúng qua reverse proxy.
6. Chuẩn bị credentials đúng kiểu do plugin hỗ trợ.

### 8.2. Credential Bitbucket Cloud

Plugin Branch Source hiện hỗ trợ những loại xác thực Cloud như:

- Repository/project/workspace **access token** theo scope: thường dùng Jenkins credential **Secret text**.
- User **Atlassian API token with scopes**: theo plugin user guide, dùng Jenkins credential **Username with password**, trong đó username là **Atlassian account email** và password là API token.
- OAuth consumer khi cần, theo hướng dẫn plugin.

**Không nhầm với Git HTTPS:** Atlassian hướng dẫn Git clone qua API token có thể dùng **Bitbucket username** hoặc static username; nhưng **plugin Branch Source khi gọi Bitbucket APIs bằng user API token yêu cầu account email** trong cấu hình được tài liệu plugin mô tả.

**Không sử dụng app passwords cũ** làm thiết kế mới: Atlassian đã ngừng hỗ trợ chúng trong năm 2026 theo tài liệu. Mọi credentials phải có expiry/rotation và được lưu trong Jenkins credential store, không hardcode trong Jenkinsfile.

### 8.3. Tạo Multibranch Pipeline

1. Jenkins → **New Item**.
2. Chọn **Multibranch Pipeline**.
3. Trong **Branch Sources**, chọn **Bitbucket**.
4. Chọn Bitbucket Cloud endpoint và credentials.
5. Nhập **repository owner** bằng Bitbucket **workspace slug**, ví dụ `commerce-team`.
6. Nhập **repository name/slug**, ví dụ `payment-api`.
7. Cấu hình traits phát hiện branches/PRs theo nhu cầu, xét tin cậy của fork PR.
8. Kiểm tra **Script Path** phù hợp, mặc định thường là `Jenkinsfile`.
9. Save và chạy **Scan Multibranch Pipeline Now** lần đầu.
10. Xác nhận branches và PR jobs được phát hiện, rồi kiểm tra builds/logs.

### 8.4. Organization Folder

Nếu một workspace có nhiều repositories, có thể dùng **Organization Folder** với Bitbucket Team/Project repository source để tự khám phá các repo được phép đọc.

Ưu điểm là giảm thao tác cấu hình từng repo. Rủi ro là một access token hoặc webhook quyền rộng có thể ảnh hưởng nhiều repositories; phải xem phạm vi và rate limits. Không mở organization folder tới mọi repository nhạy cảm nếu team CI không có chính sách phân tách.

## 9. Webhook của Jenkins Branch Source

### 9.1. Auto-register khi có quyền

Trong **Manage Jenkins → System → Bitbucket Endpoints**, nếu tích hợp hỗ trợ:

1. Chọn **Manage hooks**.
2. Dùng credential có đủ quyền tạo/sửa webhook ở Bitbucket.
3. Cung cấp Jenkins public URL đúng.
4. Cấu hình webhook signing secret/verification.
5. Save và kiểm tra webhook đã có trong repository settings.

Khi Bitbucket gửi event, Jenkins Branch Source có thể reindex repo/PR và kích hoạt job phù hợp.

### 9.2. Manual registration khi không cho Jenkins quản lý webhooks

Trong Bitbucket Cloud repository:

1. **Repository settings → Webhooks → Add webhook**.
2. Đặt tên, ví dụ `jenkins-branch-source`.
3. URL:

```text
https://jenkins.example.test/bitbucket-scmsource-hook/notify
```

4. Chọn events mà plugin cần, thông thường Push và PR updates theo trait/workflow.
5. Cấu hình shared secret nếu bật signature verification.
6. Save, gửi một push thử trên sandbox.
7. Xem **View requests** và log indexing Jenkins.

**Không gắn query parameter `server_url` dành cho Bitbucket Data Center** vào webhook Cloud nếu tài liệu không yêu cầu.

### 9.3. Xác minh webhook từ cả hai phía

| Vị trí | Cần xem |
| --- | --- |
| Bitbucket → Webhooks → View requests | HTTP status và response, event type, thời gian |
| Reverse proxy | Request có tới endpoint chính xác, TLS/ACL không chặn |
| Jenkins system log | Webhook được tiếp nhận, signature/matching |
| Multibranch → Scan log | PR/branch được khám phá |
| Branch/PR job | Được xếp lịch và có build number |
| Bitbucket commit/PR | Build status gắn đúng SHA và link Jenkins |

HTTP `2xx` ở webhook chỉ xác nhận tầng **nhận request**; nó không bảo đảm bước checkout/test/status publish đã đạt.

## 10. Jenkinsfile mẫu và status notification tự động

Một Jenkins Multibranch Pipeline đơn giản trong repository sandbox có thể dùng:

```groovy
pipeline {
    agent any

    options {
        timestamps()
        timeout(time: 20, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git rev-parse HEAD'
            }
        }

        stage('Validate') {
            steps {
                sh 'echo "Run the project checks here"'
                sh 'test -f README.md'
            }
        }
    }

    post {
        always {
            echo "Jenkins result: ${currentBuild.currentResult}"
            echo "Build URL: ${env.BUILD_URL}"
        }
    }
}
```

**Giả định:** Jenkins agent là Unix/Linux và repository có `README.md`. Với Windows agent, thay các shell commands bằng PowerShell/batch tương ứng. Đây là build lab, không phải test suite production.

### 10.1. Status tự động qua Branch Source

Theo user guide plugin, **Bitbucket Branch Source** có thể:

- Gửi `INPROGRESS` sau khi checkout SCM thành công.
- Gửi status cuối cùng khi build hoàn tất.
- Ánh xạ Jenkins `SUCCESS` → Cloud `SUCCESSFUL`, `FAILURE` → `FAILED`.
- Có cấu hình ánh xạ `UNSTABLE` thành `SUCCESSFUL` hoặc `FAILED`.
- Ánh xạ `ABORTED`/`NOT_BUILT` thành `FAILED` hoặc `STOPPED` theo cấu hình.

Không cần thêm `curl` chỉ để tạo một status y hệt nếu plugin đã hoạt động.

### 10.2. Nếu build thất bại trước checkout

Vì plugin thường tạo status `INPROGRESS` **sau checkout**, một lỗi cấu hình trước lúc checkout có thể khiến Bitbucket chưa có trạng thái mong đợi. Khi điều tra, kiểm tra Jenkins build logs và plugin notification logs thay vì cho rằng Bitbucket mất dữ liệu.

### 10.3. PR merge build và source SHA

Multibranch PR có thể checkout một **synthetic merge/test commit** để kiểm tra khả năng tích hợp với destination. SHA `git rev-parse HEAD` trong worker **không nhất thiết bằng** source branch HEAD của PR.

Khi tạo status thủ công cho PR, phải lấy **source HEAD SHA** theo metadata SCM/PR phù hợp; không lấy merge test SHA một cách máy móc. Điều này quyết định status có được Bitbucket gắn với PR hiện tại hay không.

## 11. Jenkins plugin Bitbucket kiểu cũ

Plugin **Bitbucket** có webhook Cloud dạng:

```text
https://jenkins.example.test/bitbucket-hook/
```

Lưu ý **trailing slash**. Plugin này thường dùng với jobs bật tùy chọn:

```text
Build when a change is pushed to Bitbucket
```

Khi nhận push, nó kiểm tra các job có trigger, SCM URL tương ứng và thay đổi mà Git SCM phát hiện, sau đó xếp lịch build.

### 11.1. Khác biệt với Branch Source

| Mục | Branch Source | Plugin Bitbucket truyền thống |
| --- | --- | --- |
| Mục tiêu | Multibranch, PR discovery | Trigger các jobs có SCM cấu hình |
| Endpoint Cloud | `/bitbucket-scmsource-hook/notify` | `/bitbucket-hook/` |
| Branch indexing | Là năng lực chính | Tùy multibranch trigger config |
| Tự gửi status | Có theo plugin trait | Không mặc định suy ra; kiểm tra notifier |
| Chọn plugin | Dự án Jenkinsfile nhiều branches/PRs | Job hiện hữu đơn giản |

Đừng trộn hai endpoints trong cùng một webhook. Nếu cùng cài cả hai plugins, phân biệt rõ webhook phục vụ job nào để tránh job được kích hoạt hai lần.

## 12. Jenkins Build Status Notifier: khi cần kiểm soát thủ công

Plugin **Bitbucket Build Status Notifier** cung cấp bước Pipeline như:

```groovy
bitbucketStatusNotify(
    buildState: 'INPROGRESS',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

Sau khi test:

```groovy
bitbucketStatusNotify(
    buildState: 'SUCCESSFUL',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

Khi thất bại:

```groovy
bitbucketStatusNotify(
    buildState: 'FAILED',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

Đây là **các ví dụ độc lập** về API của plugin, không phải ba lệnh luôn được gọi liên tiếp bất kể build result. Cần credentials mà plugin yêu cầu, quyền ghi status và đúng Git SCM context.

### 12.1. Không gửi status trùng

Nếu Branch Source đã tự publish status cho cùng build, đừng đồng thời bật notifier **với key khác** chỉ để tạo một build status tương đương. Có thể gây:

- Hai build statuses cho cùng job và SHA.
- Một status đỏ cũ không được cập nhật.
- Merge check nhầm số lượng builds.
- Reviewer không biết status nào là nguồn tiêu chuẩn.

Chọn một notifier chính; nếu cần custom, tắt auto notification theo **supported trait** và cấu hình key rõ ràng.

### 12.2. `UNSTABLE` nên được ánh xạ thế nào?

`UNSTABLE` trong Jenkins thường biểu thị tests hoặc quality checks có cảnh báo. Quyết định map sang FAILED hay SUCCESSFUL phải theo policy. Với test bắt buộc, thường nên FAILED hoặc một trạng thái không đạt gate. Không tự map mọi UNSTABLE → SUCCESSFUL chỉ để PR xanh.

## 13. Bamboo Data Center: kết nối repository Bitbucket Cloud

**Bamboo** trong bài này là hệ thống CI của Atlassian **Data Center**; **Bitbucket Cloud** vẫn là nơi lưu source và commit statuses. Không nhầm Bamboo Data Center với Bitbucket Data Center/Server.

Theo hướng dẫn Bamboo Data Center hiện hành, Bitbucket Cloud repositories có thể được cấu hình ở:

- **Global linked repositories:** dùng lại trong nhiều plans.
- **Plan-level repositories:** dùng trong plan.
- **Job-level repositories:** dùng trong job.

Hướng dẫn Atlassian ưu tiên **linked source repositories ở cấp global** khi nhiều plans cần tái sử dụng.

### 13.1. Điều kiện trước khi cấu hình

- Bamboo server/agent đã cài và khai báo Git capability phù hợp.
- Bamboo có network ra Bitbucket Cloud để clone/API.
- Credentials có đủ quyền đọc repository, PRs nếu cần.
- Bamboo URL là **fully qualified domain name (FQDN)**, quan trọng cho status link.
- Plan/job có permission và agent requirements phù hợp.
- Nếu dùng webhooks, Bitbucket Cloud phải gửi được HTTPS request đến Bamboo endpoint.
- Lựa chọn tài khoản/token theo hướng dẫn **Bamboo version đang dùng**.

### 13.2. Tạo Bitbucket Cloud source repository

1. Mở Bamboo Data Center ở khu vực cấu hình repository linked/global hoặc plan/job.
2. Chọn **Add repository**.
3. Chọn source repository type **Bitbucket Cloud** (không chọn Git generic nếu muốn native integration).
4. Đặt tên repository dễ hiểu.
5. Cấu hình credentials cho private repository: **Atlassian API token with scopes** hoặc phương án khác thực sự được bản Bamboo hỗ trợ.
6. Chọn **Workspace**, **Repository**, **Branch** phù hợp.
7. Bật **Enable webhooks** nếu muốn trigger theo event và hỗ trợ branch/PR detection.
8. Save và xác minh Bamboo clone/checkout được mã.
9. Tạo hoặc liên kết Bamboo plan sử dụng repository này.
10. Chạy thử một build trên branch sandbox và kiểm tra Bitbucket status.

**Quan trọng năm 2026:** app passwords đã bị ngừng hỗ trợ theo tài liệu Atlassian từ **9/6/2026**. Không dùng ví dụ cũ yêu cầu app password làm phương án mặc định. Dùng scoped API token và kiểm tra yêu cầu xác thực của phiên bản Bamboo.

### 13.3. Mối liên kết repository type và build statuses

Atlassian nêu **Bamboo tự cập nhật build statuses trong Bitbucket Cloud** khi plan được cấu hình với repository type được hỗ trợ (**Bitbucket Cloud**, trong số các loại phù hợp) và credentials hợp lệ (email + API token).

Build statuses có thể xuất hiện ở các màn hình **commit, branch và pull request** trong Bitbucket. Nếu cấu hình đúng, không cần thêm script `curl` riêng chỉ để gửi lại status của cùng plan.

## 14. Bamboo webhook: kích hoạt plan từ push và PR events

### 14.1. Tự đăng ký webhook từ Bamboo

Nếu Bamboo credentials có quyền quản trị webhooks ở Bitbucket Cloud:

1. Trong Bamboo source repository, bật **Enable webhooks**.
2. Dùng nút **Register webhook**.
3. Chọn credentials có quyền phù hợp với repository webhooks.
4. Cấu hình URL Bamboo mà Bitbucket Cloud có thể truy cập.
5. Kiểm tra webhook mới xuất hiện ở Bitbucket Cloud Repository settings.
6. Chạy một push hoặc tạo PR sandbox.
7. Xem plan trigger, build result và status trong Bitbucket.

### 14.2. Đăng ký thủ công từ Bitbucket

Trong **Repository settings → Webhooks → Add webhook**, theo hướng dẫn Bamboo:

```text
https://bamboo.example.test/rest/bitbucket-cloud/latest/webhooks
```

Những events được hướng dẫn:

- **Repository Push**.
- **Pull request Created**.
- **Pull request Updated**.
- **Pull request Merged**.
- **Pull request Declined**.

Sau đó trong Bamboo plan:

```text
Actions → Configure plan → Triggers → Add trigger
→ Bitbucket Cloud repository trigger
```

Tài liệu Bamboo nêu trigger theo repository event khác với polling. Không đăng ký hai cơ chế không cần thiết rồi thắc mắc vì sao builds lặp.

### 14.3. Khi webhook đã có nhưng plan không build

- Kiểm tra **Enable webhooks** trong source repository Bamboo.
- Kiểm tra trigger **Bitbucket Cloud repository trigger** đã có trong plan.
- Kiểm tra event type Bitbucket gửi.
- Kiểm tra webhook request/response ở Bitbucket settings.
- Xác minh Bamboo nhận request, credentials/permissions.
- Đối chiếu repo/branch/PR mà plan thực sự theo dõi.
- Xem build queue và agent availability.

Webhook HTTP thành công chỉ chứng minh request được nhận; plan còn cần phát hiện changes và được quyền/lập lịch chạy.

## 15. Bamboo build status: tự động hay gọi REST API?

Khi Bamboo sử dụng repository type **Bitbucket Cloud** và credentials đúng, hướng dẫn Atlassian xác nhận **build status updates được cấu hình tự động** cho private/public repositories.

### 15.1. Các bước xác minh

1. Chạy một Bamboo plan build bằng commit mới.
2. Mở kết quả build trong Bamboo, ghi plan key/build number/source SHA.
3. Mở đúng commit tại Bitbucket Cloud.
4. Kiểm tra build status và URL trỏ về Bamboo.
5. Mở PR chứa commit, kiểm tra Builds panel.
6. Nếu thiếu, kiểm tra log tích hợp Bamboo và credential.
7. Chỉ thêm custom REST notification sau khi xác nhận native integration không đáp ứng.

### 15.2. Troubleshooting logging theo Atlassian

Bamboo Support hướng dẫn xem logger packages:

```text
com.atlassian.bamboo.plugins.bitbucket.events
com.atlassian.bamboo.plugins.bitbucket.impl
```

Đội vận hành có thể bật logging có kiểm soát để thấy tại sao một status update không gửi được hoặc API response thất bại. Chỉ bật mức log chi tiết trong khoảng điều tra thích hợp; không đẩy tokens hoặc payload nhạy cảm vào nơi lưu lâu dài.

### 15.3. Không tự suy ra tất cả Bamboo plans có status

Nếu Bamboo plan dùng **Generic Git repository type**, thiếu API token hoặc Git checkout không xác định đúng repo, native behavior có thể không như mong muốn. Hãy so với điều kiện documented integration; không coi Bamboo server và Bitbucket Cloud cùng thuộc Atlassian là đủ để status tự hiện.

## 16. REST API: đường trả trạng thái từ bất kỳ CI nào

Bitbucket Cloud có nhóm API **Commit statuses**, tiêu biểu:

```text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
PUT  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

Base URL:

```text
https://api.bitbucket.org
```

### 16.1. Tạo một build status

Ví dụ JSON:

```json
{
  "key": "ci-jenkins-unit",
  "state": "SUCCESSFUL",
  "name": "Jenkins unit tests",
  "description": "Unit tests passed",
  "url": "https://jenkins.example.test/job/payment-api/42/",
  "refname": "feature/payment-timeout"
}
```

Đường dẫn request chứa **workspace slug, repository slug và Git commit SHA**, không chứa PR number thay cho SHA.

### 16.2. Ý nghĩa từng field

| Field | Vai trò | Chú ý |
| --- | --- | --- |
| `key` | Danh tính logic của build check trên commit | Dùng ổn định cho reruns |
| `state` | Trạng thái hiện tại | `INPROGRESS`, `SUCCESSFUL`, `FAILED`, `STOPPED` theo trường hợp hỗ trợ |
| `name` | Nhãn hiển thị | Nên đọc được, phân biệt suite |
| `description` | Tóm tắt ngắn | Không chứa tokens/logs nhạy cảm |
| `url` | Link tới trang chi tiết build | HTTPS, được cấp quyền xem |
| `refname` | Tên ref, quan trọng với PR association | Với PR dùng **source branch name** |

### 16.3. POST và PUT khác nhau

Theo REST API:

- **POST:** tạo build status; nếu `(commit, key)` đã tồn tại, **ghi đè** status tương ứng.
- **PUT:** cập nhật status cho cùng `(commit, key)` trên endpoint có `/statuses/build/{key}`.
- **GET list:** đọc toàn bộ statuses gắn với commit.
- **GET by key:** đọc một status cụ thể.

Một status mới `INPROGRESS` và kết quả cuối `SUCCESSFUL`/`FAILED` có thể dùng **cùng `key`** để thể hiện một phép kiểm tra logic qua thời gian.

### 16.4. Cách liên kết với PR

Tài liệu REST ghi rõ: để build status được liên kết với PR, payload nên có **`refname` bằng source branch của PR**.

Ví dụ:

```json
{
  "key": "ci-jenkins-unit",
  "state": "INPROGRESS",
  "url": "https://jenkins.example.test/job/payment-api/42/",
  "refname": "feature/payment-timeout"
}
```

Nếu status xuất hiện trên commit nhưng **không trong PR**, kiểm tra `refname`, SHA, đúng source repository/fork context và PR source HEAD, không chỉ xem response `201`.

## 17. Trạng thái có ý nghĩa gì?

| CI state | Bitbucket Cloud state | Khi dùng |
| --- | --- | --- |
| Job đang kiểm tra | `INPROGRESS` | Đã bắt đầu build, chưa có kết quả |
| Tests/build đạt | `SUCCESSFUL` | Đúng tập kiểm tra đã thực hiện đạt |
| Build/test lỗi | `FAILED` | Một bước bắt buộc thất bại |
| Job bị dừng/hủy/không chạy | `STOPPED` nếu plugin/API hỗ trợ trường hợp đó | Không coi như pass |

Jenkins Branch Source cho biết `ABORTED`/`NOT_BUILT` có thể được ánh xạ thành `FAILED` hoặc `STOPPED` theo configuration.

**Không dùng `SUCCESSFUL` để báo một job không hề chạy.** Đừng chuyển `FAILED` thành xanh để bỏ merge check mà không sửa/kiểm chứng lại nguyên nhân.

### 17.1. Khi test flaky

Một rerun có thể pass sau một lần fail vì test bất ổn. Nếu policy cho phép coi rerun mới nhất là kết quả, cần:

- Cùng SHA và `key` cho cùng phép kiểm tra logic.
- Ghi build URL mới và retry count trong CI.
- Có cơ chế báo lỗi flaky ở report khác.
- Không che vấn đề bằng cách tạo nhiều status keys và chỉ đếm status xanh.

### 17.2. Khi job hỏng trước khi gửi status cuối

Commit có thể kẹt `INPROGRESS` nếu CI server crash trước POST/PUT cuối. Cần cơ chế đối soát build stale: kiểm tra CI run còn hoạt động không, có thời gian timeout không, và cập nhật theo policy bởi identity được phép.

Không tự gửi `SUCCESSFUL` chỉ vì không tìm thấy error log.

## 18. Ví dụ REST API an toàn với Python tiêu chuẩn

Mục tiêu là có một notifier **tái sử dụng được** nếu plugin tự động không đáp ứng. Ví dụ dùng Python standard library, không cần cài thêm dependency. **Đây là mã tham khảo trong bài**, không tạo file trong repository thật.

### 18.1. Các biến đầu vào

```text
BB_WORKSPACE=commerce-team
BB_REPO=payment-api
BB_SOURCE_SHA=<full Git commit SHA của source PR>
BB_SOURCE_BRANCH=feature/payment-timeout
BB_BUILD_KEY=ci-jenkins-unit
BB_BUILD_STATE=INPROGRESS hoặc SUCCESSFUL hoặc FAILED
BB_BUILD_URL=https://jenkins.example.test/job/payment-api/42/
BB_API_TOKEN=<Atlassian API token do CI secret store cấp>
```

Token phải được inject từ Jenkins/Bamboo credential store. Không commit `.env` có giá trị thật, không print token, không gắn token vào URLs.

### 18.2. Python notifier

```python
#!/usr/bin/env python3
"""Publish a commit build status to Bitbucket Cloud using an API token."""
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing {name}")
    return value

def main():
    workspace = required("BB_WORKSPACE")
    repo = required("BB_REPO")
    sha = required("BB_SOURCE_SHA")
    key = required("BB_BUILD_KEY")
    state = required("BB_BUILD_STATE")
    build_url = required("BB_BUILD_URL")
    token = required("BB_API_TOKEN")

    if not re.fullmatch(r"[0-9a-fA-F]{40,64}", sha):
        raise ValueError("Use a full Git commit SHA, not a build number")
    if state not in {"INPROGRESS", "SUCCESSFUL", "FAILED", "STOPPED"}:
        raise ValueError("Unsupported build state")
    if urlparse(build_url).scheme != "https":
        raise ValueError("A valid HTTPS build URL is required")

    payload = {
        "key": key,
        "state": state,
        "name": os.environ.get("BB_BUILD_NAME", "External CI"),
        "description": os.environ.get("BB_DESCRIPTION", "External build"),
        "url": build_url,
    }
    branch = os.environ.get("BB_SOURCE_BRANCH", "").strip()
    if branch:
        payload["refname"] = branch

    url = (
        "https://api.bitbucket.org/2.0/repositories/"
        + quote(workspace, safe="")
        + "/"
        + quote(repo, safe="")
        + "/commit/"
        + quote(sha, safe="")
        + "/statuses/build"
    )
    data = json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            print("Commit status API HTTP", response.status)
    except HTTPError as error:
        # Report only HTTP status, never dump credentials/headers.
        print("Commit status API failed with HTTP", error.code, file=sys.stderr)
        raise
    except URLError:
        print("Commit status API network/TLS failure", file=sys.stderr)
        raise

if __name__ == "__main__":
    main()
```

**Điểm an toàn:** Bearer API token lấy từ environment/secret store, không nằm trong URL; log chỉ ghi HTTP status chứ không ghi Authorization header hoặc raw response có thể chứa dữ liệu không cần thiết.

**Giới hạn:** Đây là notifier đơn giản cho sandbox, chưa có retry/backoff, rate limiting, circuit breaker, optimistic concurrency hay dead-letter queue. Trong hệ thống thật cần thêm quan sát, timeout, phân quyền, phân loại HTTP 429/5xx và tránh job cũ ghi đè kết quả job mới.

### 18.3. Kiểm tra scope/token

Atlassian hỗ trợ **Bearer authentication cho Atlassian API tokens**, hoặc Basic với **Atlassian account email + API token**. Các scopes API token **khác** scopes OAuth/repository/project access tokens.

Điểm đáng lưu ý: trang REST Commit statuses hiện liệt kê `read:repository:bitbucket` cho API token khi POST/PUT; một số plugins lại yêu cầu thêm các scopes khác cho checkout, PR indexing hoặc quản lý webhook. **Đừng suy diễn rằng có scope API token đồng nghĩa có quyền repo thực tế.** Xác minh loại token, quyền account trên repo, scopes của đúng endpoint và cách plugin xử lý trước khi cấp thêm quyền.

## 19. Ví dụ gửi status bằng cURL để thử REST

Chỉ chạy trên **repository sandbox**, sau khi có token phù hợp và commit SHA hợp lệ.

```bash
# Giá trị phải do secret store/CI cung cấp; không gán token thật ở đây.
test -n "$BB_API_TOKEN"
test -n "$BB_SOURCE_SHA"

curl --fail-with-body --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/$BB_SOURCE_SHA/statuses/build" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data '{
    "key": "ci-jenkins-unit",
    "state": "INPROGRESS",
    "name": "Jenkins unit tests",
    "description": "Sandbox notification",
    "url": "https://jenkins.example.test/job/payment-api/42/",
    "refname": "feature/payment-timeout"
  }'
```

**Cảnh báo:** `curl --fail-with-body` cần curl đủ mới; trong môi trường cũ dùng `--fail --silent --show-error`. Không dùng `-v`/`--trace` hoặc in command kèm token lên console chia sẻ. Với Jenkins agents nơi command-line có thể bị tiến trình khác đọc, ưu tiên dùng client library/credential binding an toàn hơn là đưa Authorization header chứa secret lên process arguments.

### 19.1. Đọc status đã tạo

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/$BB_SOURCE_SHA/statuses"
```

Kết quả là danh sách statuses của SHA. Kiểm tra `key`, `state`, `refname`, `url` và ngày update. Không dựa duy nhất vào status color ở PR vì có thể đang nhìn nhầm commit.

### 19.2. Update bằng PUT

```text
PUT https://api.bitbucket.org/2.0/repositories/
    commerce-team/payment-api/commit/<sha>/statuses/build/ci-jenkins-unit
```

Body có `state: SUCCESSFUL` hoặc `FAILED` cùng metadata cập nhật. `key` ở URL là danh tính không được đổi bằng PUT. Nếu URL có ký tự cần percent-encoding, dùng HTTP client encoding đúng; ví dụ key chỉ chữ, số và dấu gạch nối để đơn giản.

## 20. Thiết kế `key` để rerun không làm merge check sai

**Đây là phần quan trọng nhất khi trả status thủ công.**

Bitbucket lưu **một đối tượng build status theo `(commit SHA, key)`**. Khi POST lại cùng key trên cùng SHA, trạng thái trước có thể bị ghi đè.

### 20.1. Cách sai: key bằng build number

```text
Commit abc123
  key=JENKINS-101   FAILED
  key=JENKINS-102   FAILED
  key=JENKINS-103   SUCCESSFUL
```

Bitbucket thấy **ba statuses khác nhau** trên cùng commit. Merge check kiểu “minimum successful builds with no failed builds” vẫn có thể **không cho merge** vì hai statuses FAILED cũ còn tồn tại.

### 20.2. Cách đúng với cùng một phép kiểm tra

```text
Commit abc123, key=ci-jenkins-unit
  Build #101 → FAILED
  Build #102 → INPROGRESS (overwrite)
  Build #102 → SUCCESSFUL (overwrite)

Final visible state of this logical check: SUCCESSFUL
```

Dùng key ổn định theo **hệ thống + tên logical check**, không theo build number:

```text
ci-jenkins-unit
ci-jenkins-security
ci-bamboo-integration
```

Build number nên nằm trong `url`, `description` hoặc log history của CI. Khi hai suites kiểm tra **khác nhau**, dùng **hai keys khác nhau** để không che kết quả của nhau.

### 20.3. Không phải mọi rerun đều nên ghi đè

Nếu policy cần giữ kết quả từng run để audit, nên lưu lịch sử đầy đủ trong Jenkins/Bamboo và một status **đại diện** cho latest logical check trong Bitbucket. Không thể vừa tạo status key mới cho mỗi lần chạy vừa mong một merge check **tự bỏ qua** các status FAILED lịch sử.

### 20.4. Tránh job cũ ghi đè job mới

Rerun chồng lấn:

```text
Build #202 starts → INPROGRESS
Build #203 starts → INPROGRESS
Build #203 succeeds → SUCCESSFUL
Build #202 fails late → FAILED  (stale overwrite!)
```

Cần chiến lược kiểm soát:

- Serialize/cancel outdated runs cho cùng commit + logical job.
- Có run-generation tracking hoặc coordinator đảm bảo chỉ latest run cập nhật.
- Kiểm tra trạng thái CI trước publish; không chỉ dựa vào timestamps.
- Đánh dấu superseded jobs, không cho chúng xuất bản status đại diện.
- Ghi audit lịch sử builds tại CI.

**Stable key giải quyết vấn đề số lượng statuses, nhưng tự nó không giải quyết race condition giữa builds.**

## 21. Xác định đúng source SHA của pull request

Trong Jenkins/Bamboo, một PR job có thể dùng:

1. **Source branch HEAD commit** — mã mà tác giả thực sự push.
2. **Synthetic merge commit** — CI test hợp nhất source với destination.
3. **Destination branch commit** — commit ở nhánh đích, không phải source PR.

Khi gửi status cho PR, Bitbucket cần ánh xạ đúng **source HEAD** và `refname` theo docs API.

### 21.1. Quy trình kiểm chứng

1. Mở PR và ghi **source repository, source branch và HEAD commit SHA**.
2. Mở build job và xem checkout mode: source-only hay PR merge strategy.
3. Kiểm tra commit được build so với SHA PR.
4. Nếu checkout synthetic merge, lấy source SHA từ SCM/PR metadata được plugin hỗ trợ.
5. Gửi commit status tới **đúng repository chứa SHA phù hợp**, và `refname` của source branch.
6. Kiểm tra trong PR Builds panel.
7. Khi PR có commit mới, chờ build/report cho **SHA mới**; không xem status SHA cũ là đủ.

**Không dùng `GIT_COMMIT` hoặc `git rev-parse HEAD` vô điều kiện** làm source SHA trong PR merge job. Không lấy commit của destination làm commit PR.

### 21.2. Với fork PR

Fork PR có thể có source repository khác target repository, và Jenkins cần credentials/permissions để đọc source. API status endpoint, commit ownership và refname cần kiểm tra theo kiểu PR/fork thực tế.

Không dùng credentials production để build PR code chưa tin cậy. Tách build environment và secrets; việc hiển thị status cho fork không được ưu tiên hơn bảo mật.

## 22. Build status, PR Builds panel và merge checks

Bitbucket Cloud hiển thị build statuses ở commit và trong PR:

- **Commits**: cột hoặc chi tiết builds theo từng commit.
- **PR Builds panel**: các trạng thái gắn với PR/commit tương ứng.
- Link `url`: mở Jenkins/Bamboo build run và logs, tùy quyền CI.

Theo Atlassian, biểu diễn chung có thể là:

- Tất cả các statuses liên quan đều xanh.
- Không có failed nhưng còn ít nhất một in-progress.
- Có ít nhất một build failed.

### 22.1. Enforce build xanh trước merge

Repository admin có thể cấu hình merge checks như:

- Minimum number of successful builds on last commit.
- No failed builds on last commit.
- Không còn build INPROGRESS theo lựa chọn checks.
- Approvals/unresolved tasks và các checks khác.

**Premium** cung cấp khả năng enforce để thực sự chặn merge khi chưa đạt; ở các gói khác, một số checks có thể ở mức cảnh báo. Kết hợp **branch restrictions** để không có đường bypass bằng direct push vào `main`.

### 22.2. Build từ external CI có thể dùng được

Merge checks của Bitbucket Cloud có thể đánh giá statuses đến từ:

- Bitbucket Pipelines.
- Jenkins/Bamboo integration.
- Apps/Marketplace integrations.
- Commit status REST API.

Không cần chạy Bitbucket Pipelines chỉ để có build status trên PR, nhưng phải bảo đảm nguồn status đáng tin và CI thực sự chạy tests tương ứng.

### 22.3. Một build xanh không thay code review

Jenkins `SUCCESSFUL` chứng minh những bước trong Jenkinsfile đạt tại thời điểm đó; nó không chứng minh:

- Không có lỗ hổng bảo mật ngoài tập kiểm thử.
- Business requirement đã đúng.
- Diff đã được reviewer xem.
- Merge conflict không còn.
- Đã được quyền deploy production.

Cần review, approvals, merge checks và deployment gates riêng.

## 23. Bảo mật cho webhook, tokens và external CI

### 23.1. Nguyên tắc phân vùng mức tin cậy

| Thành phần | Mức tin cậy cần xét | Biện pháp |
| --- | --- | --- |
| Bitbucket webhook endpoint | HTTP endpoint nhận payload bên ngoài | HTTPS, signature, event allowlist |
| Jenkins controller | Giữ credentials/quản lý agents | RBAC, plugin patching, không chạy untrusted code trên controller |
| Jenkins agents | Thực thi code repository | Network/secret isolation, ephemeral agents khi phù hợp |
| Bamboo server | Quản lý plans, credentials, webhooks | RBAC, cập nhật bảo mật, backups |
| Bamboo agents | Chạy builds | Không chạy PR chưa tin cậy cùng production credentials |
| Bitbucket API token | Quyền clone/PR/status/webhook | Least privilege, expiry, rotation |
| Commit status | Metadata có thể ảnh hưởng merge check | Source identity và status key có thể truy vết |

### 23.2. Chống webhook spoofing và SSRF

- Xác minh HMAC signature ở endpoint có hỗ trợ.
- Không tin URL repository hoặc build URL trong payload mà không validate.
- Không gọi arbitrary URLs do payload cung cấp.
- Không dùng webhook body làm shell command.
- Hạn chế anonymous endpoints và rate-limit.
- Log request ID/event/repo/SHA, không log Authorization secrets.
- Có cơ chế deduplicate và xử lý retries.

### 23.3. Chống token leakage

- Dùng Jenkins Credentials, Bamboo shared credentials hoặc secret manager.
- Không đưa API token vào Jenkinsfile/Specs trong Git.
- Không ghép token vào Git remote URL lưu lâu dài.
- Không `echo` token hoặc bật shell `set -x` khi token đang được sử dụng.
- Không gửi token vào PR comments, build artifacts, stdout/debug logs.
- Rotate khi có nhân sự thay đổi hoặc nghi compromise.
- Phân biệt credential clone, create webhook và publish status theo quyền.

### 23.4. Phân quyền PR chưa được tin cậy

Một PR có thể chỉnh Jenkinsfile, build scripts, dependency hooks và tests. Nếu Jenkins agent chạy với cloud credentials hoặc SSH key có quyền production, build mã chưa review có thể lạm dụng chúng.

Giải pháp: jobs/agents riêng cho PR, secrets chỉ ở trusted branches/release jobs, review những thay đổi CI configuration và hạn chế quyền mạng. Đừng mở rộng quyền chỉ để pipeline “xanh”.

## 24. Tránh chạy trùng, loop và tích hợp chồng chéo

Một repo có thể đồng thời bật:

- Bitbucket Pipelines `default`/PR.
- Jenkins Branch Source webhook.
- Jenkins old Bitbucket plugin webhook.
- Bamboo webhooks.
- SCM polling.
- Scheduled builds.

Nếu tất cả đều chạy cùng test:

```text
One push → 2 Jenkins runs + 1 Bamboo run + 1 Pipelines run
```

Hậu quả: lãng phí tài nguyên, nhiều build statuses, merge check phức tạp và noise trong PR.

### 24.1. Ma trận ownership cho CI

| Kiểm tra | Owner CI | Trigger | Status key |
| --- | --- | --- | --- |
| Unit tests | Jenkins | PR source update | `ci-jenkins-unit` |
| Integration tests | Bamboo | PR/branch event | `ci-bamboo-integration` |
| Static analysis | Một scanner được duyệt | PR update | `ci-security` |
| Packaging | Jenkins/Bamboo release plan | Approved main/tag | `ci-package` |

Không để hai hệ thống cùng ghi vào **cùng status key** trừ khi chúng phối hợp rõ ràng. Đồng thời không giữ hai notifiers độc lập cho **cùng job**.

### 24.2. Chọn một nguồn webhook chính

Với Jenkins Multibranch: dùng Branch Source webhook + polling fallback có cân nhắc, không thêm Bitbucket plugin hook cho cùng job.

Với Bamboo: dùng native Bitbucket Cloud webhook trigger hoặc polling theo nhu cầu, không đăng ký remote trigger legacy lặp lại.

Nếu còn hệ thống CI khác, xác định các status check names bắt buộc, tránh cạnh tranh key.

## 25. Quan sát và xử lý sự cố từ đầu đến cuối

| Triệu chứng | Nguyên nhân có thể | Nơi xác minh | Hướng xử lý |
| --- | --- | --- | --- |
| Push nhưng Jenkins không chạy | Webhook URL sai hoặc chưa bật trigger | Bitbucket View requests, Jenkins scan | Sửa endpoint đúng plugin |
| `/bitbucket-hook/` không kích hoạt Multibranch | Dùng legacy endpoint thay Branch Source | Jenkins plugin/docs | Dùng `/bitbucket-scmsource-hook/notify` |
| Webhook 401/403 | Signature, reverse proxy, RBAC | Proxy/Jenkins logs | Cấu hình secret/endpoint hợp lệ |
| Webhook 404 | Sai path hoặc plugin chưa có | Jenkins plugin list | Cài/chọn đúng plugin |
| Webhook 5xx | Controller/agent/network lỗi | Jenkins/Bamboo server logs | Xử lý lỗi dịch vụ, retry có kiểm soát |
| Webhook 2xx nhưng không có build | Event không khớp branch, SCM indexing/trigger chưa bật | Jenkins scan/Bamboo plan triggers | Chỉnh branch/PR discovery |
| Jenkins branch job không thấy PR | PR discovery trait/credential thiếu | Multibranch configuration | Sửa traits và read PR scope |
| Jenkins có build nhưng Bitbucket không có status | Auto notification bị tắt hoặc API auth lỗi | Jenkins plugin notifications | Bật/điều tra notifier |
| Bamboo plan build không xuất hiện | Repo type Generic Git hoặc thiếu token | Bamboo repository config | Chọn Bitbucket Cloud source repo |
| Bamboo webhook không trigger plan | `Enable webhooks` hoặc plan trigger thiếu | Bamboo plan trigger, View requests | Bật đúng trigger |
| Bamboo status thiếu | FQDN/token sai hoặc callback REST lỗi | Bamboo bitbucket loggers | Sửa credentials/URL |
| API POST 401 | Token sai/hết hạn | Secret store, auth method | Rotate/check token |
| API POST 403 | Quyền repo/scopes không đủ | Account role, scopes | Cấp đúng mức tối thiểu |
| API POST 404 | Workspace/repo/commit sai hoặc không có quyền xem | URL, SHA | Xác minh ref và permissions |
| Build status nằm ở commit nhưng PR không hiện | Thiếu/sai `refname`, source SHA sai | REST GET, PR source | Đặt source branch và đúng SHA |
| Status xanh nhưng PR vẫn bị chặn | Có FAILED/INPROGRESS keys khác | List statuses trên PR HEAD SHA | Xử lý check thật; ổn định key |
| Rerun tạo status FAILED lịch sử | `key` chứa build number | Status list | Stable key theo logical job |
| Hai CI systems ghi đè nhau | Dùng cùng key | Build metadata | Tách keys |
| Build INPROGRESS mãi | Job crash/status cuối không publish | CI job/logs | Reconcile stale state |
| CI report FAIL dù tests pass | Notifier/credentials lỗi | Post-build logs | Phân biệt CI test và status write |
| Job bị chạy hai lần | Hai webhook hoặc polling và webhook | Triggers/delivery records | Deduplicate/throttle |
| Build URL không mở được | Jenkins/Bamboo URL private sai FQDN | Browser/proxy | HTTPS URL truy cập được theo quyền |
| Build trên SHA cũ | PR nhận commit mới, job chưa chạy | PR HEAD và build SHA | Rebuild/latest status |
| Source PR từ fork không checkout được | Credentials/PR trust policy | Plugin and Git logs | Cách ly và cấp quyền read phù hợp |

### 25.1. Quy trình kiểm tra theo từng tầng

1. **Bitbucket event:** push/PR update thực sự xảy ra, source SHA gì?
2. **Webhook:** đúng URL plugin, đúng events, HTTP response và signature?
3. **CI ingestion:** Jenkins branch indexing hay Bamboo trigger có nhận?
4. **Job scheduling:** job/plan có match repo/branch/PR và có agent?
5. **Checkout:** CI checkout commit nào (source SHA hay merge test SHA)?
6. **Tests:** kết quả thật, exit codes, logs?
7. **Notifier:** plugin tự gửi hay custom REST script; có chạy ở mọi outcome?
8. **API response:** status create/update HTTP code, auth scope, commit URL?
9. **Bitbucket GET:** đúng `(SHA,key,state,refname,url)` chưa?
10. **PR:** merge check đánh giá latest commit và toàn bộ status keys nào?

Không sửa lỗi tầng 2 bằng cách cấp token admin hoặc tắt merge checks ở tầng 10.

## 26. Tình huống xuyên suốt: Jenkins và Bamboo cùng hỗ trợ một PR

### 26.1. Bối cảnh

```text
Workspace: commerce-team
Repository: payment-api
PR #42
Source: feature/payment-timeout
Destination: main
Source HEAD: abc123 (rút gọn minh họa)

CI system A: Jenkins unit tests
CI system B: Bamboo integration tests
```

### 26.2. Quy trình

1. Developer push source commit.
2. Bitbucket gửi webhook Push/PR Updated.
3. Jenkins Branch Source chọn PR job, build test ở môi trường cô lập.
4. Bamboo Plan trigger cho repository phù hợp và chạy integration test.
5. Jenkins gửi `ci-jenkins-unit` về **source HEAD SHA**.
6. Bamboo gửi `ci-bamboo-integration` về cùng SHA, qua native integration hoặc REST theo cấu hình.
7. Bitbucket hiển thị hai statuses và links.
8. Reviewer xem diff và logs, đối chiếu approvals/tasks.
9. Merge checks được cấu hình đánh giá build status trên commit mới nhất.
10. Chỉ sau khi cả hai checks thực sự đạt và quyền review đủ, người được phép mới merge.

### 26.3. Tình huống: Jenkins xanh, Bamboo đỏ

```text
Commit abc123:
  ci-jenkins-unit         SUCCESSFUL
  ci-bamboo-integration   FAILED
```

Không merge nếu policy yêu cầu không có failed builds. Điều tra Bamboo integration failure, sửa code/test/hạ tầng phù hợp. Không đổi key Bamboo rồi tạo một status xanh phụ.

### 26.4. Tình huống: Bamboo rerun đạt

```text
Commit abc123:
  ci-bamboo-integration   FAILED → INPROGRESS → SUCCESSFUL
```

Dùng cùng logical key (nếu manual API) để Bitbucket phản ánh trạng thái mới. Audit của những lần fail/pass vẫn tồn tại trong Bamboo run history.

### 26.5. Tình huống: có commit mới

Developer push commit `def456` lên PR. Build xanh của `abc123` **không còn là bằng chứng của HEAD mới**. Hệ thống phải build và báo status cho `def456`, giữ đúng `refname`, trước khi merge theo policy.

## 27. Bài thực hành

### Bài A — Vẽ sơ đồ hai chiều

Vẽ từ:

```text
Bitbucket Cloud → Webhook → Jenkins/Bamboo → Build →
Commit status REST API → Bitbucket PR Builds panel
```

Ghi tại mỗi mũi tên:

- Ai gửi request?
- URL loại nào?
- Credential nào cần?
- Có thể trả 2xx nhưng downstream vẫn fail không?
- Bằng chứng nào chứng minh chiều tích hợp hoạt động?

### Bài B — Jenkins Multibranch sandbox

Nếu bạn quản trị được Jenkins sandbox:

1. Kiểm tra plugin Bitbucket Branch Source.
2. Tạo scoped credential với access phù hợp.
3. Tạo Multibranch Pipeline trỏ Bitbucket Cloud repo sandbox.
4. Bật branch/PR discovery và chạy scan.
5. Tạo Jenkinsfile chỉ `echo`, checkout và kiểm tra file an toàn.
6. Thiết lập webhook đúng `/bitbucket-scmsource-hook/notify`.
7. Kích hoạt bằng một commit nhỏ.
8. Kiểm tra status trong Bitbucket và link Jenkins build.
9. Thử tạo commit mới, xác minh SHA và build mới.
10. Không thêm notifier thứ hai nếu plugin đã publish status.

### Bài C — So sánh endpoints

Có hai Jenkins plugins:

```text
Bitbucket Branch Source:
  /bitbucket-scmsource-hook/notify

Bitbucket:
  /bitbucket-hook/
```

Hãy giải thích plugin nào phù hợp với Multibranch PR discovery, vì sao trailing slash quan trọng ở legacy endpoint và cách kiểm tra webhook requests ở Bitbucket.

### Bài D — Bamboo plan sandbox

1. Trong Bamboo Data Center, chọn source repository type **Bitbucket Cloud**.
2. Dùng scoped API token (không dùng app password cũ).
3. Bật Enable webhooks.
4. Chọn Register webhook hoặc tạo thủ công tại Bitbucket.
5. Nếu tạo thủ công, dùng endpoint `/rest/bitbucket-cloud/latest/webhooks`.
6. Chọn Push và các PR events phù hợp.
7. Cấu hình Bitbucket Cloud repository trigger cho plan.
8. Push một commit test.
9. Xem Bamboo build result và status trên commit/PR.
10. Không thêm curl notifier nếu native integration đã đáp ứng.

### Bài E — REST sandbox không có CI thật

Với một commit đã tồn tại trong repo sandbox:

1. Chuẩn bị Atlassian API token đúng scope/quyền, lưu trong secret store.
2. Tạo status `INPROGRESS` với key `ci-training-unit`.
3. Dùng cùng key cập nhật thành `SUCCESSFUL` hoặc `FAILED` (theo tình huống giả lập).
4. GET danh sách statuses và đối chiếu.
5. Nếu commit là source HEAD của PR, đặt đúng `refname`.
6. Chứng minh status từ bài lab **không phải test thật**; không cấu hình nó như check bắt buộc ở production.
7. Thu hồi token lab khi hoàn thành theo policy.

### Bài F — Sửa key sai

Một job có ba lần build trên cùng commit:

```text
KEY=UNIT-101 FAILED
KEY=UNIT-102 FAILED
KEY=UNIT-103 SUCCESSFUL
```

Hãy thiết kế lại với `KEY=ci-jenkins-unit`, build number nằm trong URL và `description`, rồi giải thích vì sao PR merge check có thể bị chặn nếu giữ ba keys cũ.

### Bài G — Xử lý synthetic merge SHA

Jenkins PR job checkout commit merge thử nghiệm, nhưng Bitbucket PR HEAD là source commit khác. Hãy nêu:

- Không được mặc định dùng SHA HEAD trong Jenkins workspace.
- Tìm source SHA qua SCM/PR metadata phù hợp.
- Gửi status tới đúng repository/commit.
- Dùng source branch ở `refname`.
- Đọc lại Bitbucket PR Builds panel trước khi coi tích hợp thành công.

### Bài H — Threat model

Một external contributor mở PR và có thể sửa Jenkinsfile. Jenkins agent có credential truy cập production.

Hãy liệt kê nguy cơ và thiết kế lại:

- Dùng agent cô lập cho PR.
- Không cấp secret/deploy token.
- Giới hạn network.
- Bảo vệ thay đổi Jenkins configuration.
- Không dùng script từ PR để publish trạng thái `SUCCESSFUL` thay cho test thật.
- Enforce branch permissions và review trước merge.

## 28. Câu hỏi tự đánh giá

1. Vì sao Jenkins/Bamboo integration có hai chiều?
2. Webhook có vai trò gì và commit status có vai trò gì?
3. Build run khác Bitbucket commit status ở điểm nào?
4. Khi nào dùng Jenkins Bitbucket Branch Source?
5. Khi nào plugin Bitbucket truyền thống có thể phù hợp?
6. Hai endpoint webhook Jenkins Cloud tương ứng là gì?
7. Vì sao không nên trộn hai webhook endpoints?
8. Multibranch Pipeline phát hiện PR bằng cách nào?
9. Organization Folder khác Multibranch ở phạm vi nào?
10. Vì sao Jenkins base URL phải cấu hình đúng?
11. HMAC signature verification giúp chống điều gì?
12. HTTP 2xx của webhook có chứng minh CI pass không?
13. Với user API token, Jenkins Branch Source docs yêu cầu username dạng gì?
14. Vì sao app passwords cũ không nên dùng trong năm 2026?
15. Cần gì để Bamboo tự gửi build statuses?
16. Vì sao source repository type **Bitbucket Cloud** quan trọng trong Bamboo?
17. Bamboo webhook endpoint REST là gì?
18. Bamboo có những trigger events nào thường dùng?
19. `POST /statuses/build` dùng để làm gì?
20. `PUT /statuses/build/{key}` khác POST ở điểm nào?
21. `key` có vai trò gì?
22. Vì sao không gắn build number vào key khi chỉ muốn một status đại diện?
23. Khi nào nên dùng nhiều keys trên cùng commit?
24. `INPROGRESS`, `SUCCESSFUL`, `FAILED`, `STOPPED` biểu thị gì?
25. `refname` phải bằng nhánh nào khi báo status cho PR?
26. Vì sao source SHA khác synthetic merge SHA?
27. Vì sao build xanh của SHA cũ không đủ cho commit mới?
28. Khi nào plugin đã gửi status sẵn và không cần REST script?
29. Vì sao một status FAILED cũ có thể chặn merge dù rerun mới đạt?
30. Stable key có ngăn hoàn toàn race condition giữa concurrent reruns không?
31. Merge checks có thể đánh giá status từ CI bên ngoài không?
32. Premium enforcement khác checks chỉ cảnh báo như thế nào?
33. Build xanh có thay code review không?
34. Vì sao không dùng token admin để sửa lỗi 403 một cách máy móc?
35. Cách điều tra HTTP 404 status API là gì?
36. Làm sao biết webhook bị retry hoặc job chạy trùng?
37. Vì sao không nên trigger CI theo `repo:commit_status_updated` của chính job?
38. Với PR từ fork, cần làm gì để giữ secrets an toàn?
39. Nếu Bamboo status tự động hoạt động, thêm curl có nguy cơ gì?
40. Muốn audit đầy đủ lịch sử rerun, giữ ở đâu nếu Bitbucket status chỉ đại diện latest?

**Tiêu chí đạt:** Người học mô tả và thiết lập được ít nhất một đường Jenkins hoặc Bamboo nhận sự kiện từ Bitbucket; kiểm chứng status gắn đúng source commit/PR; dùng key ổn định, refname chính xác, tránh duplicate notifications và tách quyền webhook, SCM, status/merge checks.

## 29. Checklist triển khai thật

### Trước khi kết nối

- [ ] Xác nhận Bitbucket **Cloud**, không dùng API URL của Bitbucket Data Center.
- [ ] Ghi workspace slug, repo slug, PR source branch và full SHA.
- [ ] Chọn Jenkins Branch Source, legacy plugin hoặc Bamboo integration đúng use case.
- [ ] Kiểm tra plugin/Bamboo version, security advisories và compatibility.
- [ ] Lập bảng CI owner: logical job, status key, trigger, link.
- [ ] Xác định ai có quyền tạo webhook, đọc source và publish status.

### Webhook và CI

- [ ] HTTPS endpoint/FQDN chuẩn, certificate hợp lệ.
- [ ] Webhook path đúng plugin (Branch Source khác legacy).
- [ ] Signature secret được cấu hình và kiểm tra nếu hỗ trợ.
- [ ] Chỉ chọn Push/PR events cần thiết.
- [ ] Không chọn commit-status events để tạo build loop.
- [ ] Có deduplication, rate limiting, retry handling.
- [ ] Jenkins Multibranch/PR discovery hoặc Bamboo plan trigger hoạt động.
- [ ] Job thực sự chạy test với failure exit code được giữ.

### Gửi status

- [ ] Không gửi notifier thủ công nếu plugin đã tự publish status đúng.
- [ ] REST endpoint Cloud đúng workspace/repo/SHA.
- [ ] `key` ổn định theo logical job, không phải build number.
- [ ] Các suites khác nhau dùng keys khác nhau.
- [ ] `state` phản ánh kết quả thật; không tạo fake green.
- [ ] `refname` bằng source branch khi cần PR association.
- [ ] SHA là source HEAD của PR, không mặc định merge-test SHA.
- [ ] Status `url` là HTTPS link đến run cụ thể.
- [ ] Token có quyền đủ nhưng không dư, được lưu ở credential store.
- [ ] GET lại statuses và kiểm tra PR Builds panel.

### Merge và bảo mật

- [ ] Merge checks được cấu hình trên destination branch.
- [ ] Premium enforcement được bật nếu cần chặn merge cứng.
- [ ] Branch restrictions ngăn direct push bypass.
- [ ] PR review/approval vẫn là quy trình độc lập.
- [ ] Không chạy PR chưa tin cậy với production secrets.
- [ ] Jobs cũ không ghi đè statuses của reruns mới.
- [ ] Log/audit lưu run IDs, SHAs, key, state và HTTP outcome.
- [ ] Có quy trình xử lý stale INPROGRESS, token rotation và webhook failures.

## 30. Tài liệu tham khảo chính thức

Các nguồn dưới đây phân biệt rõ **Bitbucket Cloud**, **Jenkins plugin** và **Bamboo Data Center**:

- [Integrate your build system with Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-your-build-system-with-bitbucket-cloud/)
- [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [API token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Using API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Create an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/)
- [Jenkins Bitbucket Branch Source — plugin user guide](https://github.com/jenkinsci/bitbucket-branch-source-plugin/blob/master/docs/USER_GUIDE.adoc)
- [Jenkins Bitbucket plugin — Jenkins Plugins](https://plugins.jenkins.io/bitbucket/)
- [Jenkins Bitbucket Build Status Notifier — Jenkins Plugins](https://plugins.jenkins.io/bitbucket-build-status-notifier/)
- [Bamboo Data Center — Bitbucket Cloud repository integration](https://confluence.atlassian.com/bamboo/bitbucket-289277000.html)
- [Bamboo Data Center — Triggering a build using Bitbucket Cloud webhooks](https://confluence.atlassian.com/bamboo1000/triggering-a-bamboo-build-from-bitbucket-cloud-using-webhooks-1431537900.html)
- [Bamboo Support — Troubleshooting Bitbucket Cloud](https://support.atlassian.com/bamboo/kb/troubleshooting-bitbucket-cloud/)
- [Bamboo Data Center — Repository triggers when changes are committed](https://confluence.atlassian.com/bamboo/repository-triggers-the-build-when-changes-are-committed-289276902.html)
- [Bitbucket Cloud KB — Merge check fails with multiple commit statuses](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/)

**Ghi nhớ:** Kết nối Jenkins/Bamboo với Bitbucket Cloud cần **đúng webhook để CI nhận sự kiện**, **đúng checkout/PR source SHA**, và **đúng build status để Bitbucket hiển thị kết quả**. Với Jenkins, phân biệt webhook Branch Source và plugin Bitbucket kiểu cũ; với Bamboo, ưu tiên Bitbucket Cloud repository integration trước khi tự viết notifier. Khi dùng REST, cố định `key` theo logical check để reruns cập nhật cùng status, dùng `refname` của source PR branch, lưu `url` tới build run và kiểm tra merge checks trên commit mới nhất. Quyền/token, chữ ký webhook và cách ly mã PR chưa tin cậy là điều kiện không thể bỏ qua.
