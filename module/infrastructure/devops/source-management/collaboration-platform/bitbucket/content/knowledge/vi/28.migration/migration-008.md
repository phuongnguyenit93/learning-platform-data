# Cập nhật remote, token, webhook, CI và liên kết Jira

Sau khi chuyển Bitbucket sang máy chủ mới, workspace mới hoặc Bitbucket Cloud, repository có thể đã xuất hiện ở đích nhưng công việc của nhóm vẫn chưa hoàn tất. Máy của developer có thể push tới remote cũ; CI có thể checkout URL cũ; token của bot không còn quyền; webhook vẫn gọi endpoint cũ; Jira không còn nhận thông tin branch, commit và pull request. Những kết nối này thường nằm ngoài dữ liệu Git nên cần được kiểm kê, cập nhật và kiểm thử riêng.

Bài học này hướng dẫn hoàn tất các kết nối sau migration: **Git remotes, SSH/HTTP credentials, access tokens, webhook, CI/CD, runner, build status và Jira Application Links**. Quy trình được chia theo ba tình huống: di chuyển Bitbucket Data Center sang máy chủ mới; chuyển repository giữa hai Bitbucket Cloud workspaces; và chuyển Bitbucket Server/Data Center sang Cloud bằng Bitbucket Cloud Migration Assistant (BCMA). Mỗi phương án có phạm vi dữ liệu được chuyển khác nhau.

Bài học thuộc chương **Di chuyển** của mô-đun **COLLABORATION_BITBUCKET**. Người học áp dụng các thao tác này trong hệ thống cộng tác phát triển gồm Git repositories, branches, pull requests, code review, merge checks, Bitbucket Pipelines, runners, webhook và Jira. **Bitbucket Pipelines là dịch vụ CI/CD của Bitbucket Cloud; Bitbucket Data Center tích hợp CI với Bamboo, Jenkins hoặc CI server khác qua REST/API.** Không nhầm hai mô hình khi lập kế hoạch.

> **Nguyên tắc vận hành:** coi migration là một lần đổi đích của toàn bộ chuỗi phát triển. Repository chỉ là một mắt xích; remotes, credentials, webhook, CI và Jira phải cùng trỏ tới đích mới, có quyền phù hợp và được xác nhận bằng thao tác thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt di chuyển Data Center sang máy chủ khác, chuyển Cloud workspace và chuyển Data Center sang Cloud.
2. Đọc clone URL mới và xác định HTTPS hay SSH.
3. Cập nhật origin, upstream và các Git remotes khác mà vẫn giữ working tree.
4. Phân biệt Bitbucket base URL, SSH base URL, SSH port và context path.
5. Lập kế hoạch kiểm tra SSH keys, host fingerprints, HTTP access tokens và API credentials.
6. Tạo token mới theo nguyên tắc least privilege, chuyển integration rồi thu hồi token cũ.
7. Kiểm kê webhook ở cấp project/repository, URL, events, secret và endpoint nhận.
8. Cập nhật Bamboo/Jenkins/CI server cho Data Center hoặc Pipelines variables/runners cho Cloud.
9. Kiểm tra build status, deployment credentials, runner labels và build agents.
10. Tái lập Jira Application Links, OAuth và kiểm tra hai chiều.
11. Phát hiện các URL còn sót trong submodules, scripts, manifests, documentation và Git LFS.
12. Thực hiện cutover theo thứ tự, kiểm thử sau migration và xử lý rollback.

## 2. Xác định đúng loại migration

Trước khi thay URL hay tạo lại token, hãy xác định nguồn và đích. Các tính năng và loại cấu hình không giống nhau giữa Data Center và Cloud.

| Tình huống | Điều được chuyển chính | Việc phải kiểm tra/cấu hình lại |
| --- | --- | --- |
| **Data Center → Data Center, máy chủ mới** | Có thể di chuyển Bitbucket home, database, plugins và cấu hình theo quy trình physical move | Base URL, SSH base URL/port, reverse proxy, database connection, Jira links, CI endpoints, external integrations |
| **Cloud workspace A → workspace B** | Repository được transfer sang workspace mới; ID workspace mới có thể làm URL thay đổi | Groups/grants, project settings, deployment variables, workspace variables, workspace SSH keys, runners và local remotes |
| **Server/Data Center → Cloud bằng BCMA** | Git history và nhiều trường dữ liệu pull request; users được chọn theo migration plan | Webhooks, build statuses, merge checks, default reviewers, branch policies/settings, app data, SSH keys, secrets, LFS, submodules và permissions cần rà theo báo cáo migration |

### 2.1. Data Center chuyển sang máy chủ mới

Đây thường là một lần move cùng một instance. Atlassian mô tả quy trình tổng quát gồm chuẩn bị migration, di chuyển data, di chuyển installation và cập nhật BITBUCKET_HOME; nếu database được export/import, cần cập nhật bitbucket.properties để trỏ tới database mới. Khi giữ nguyên database/home và toàn bộ cấu hình, nhiều token, webhook và application data có thể đi cùng instance, nhưng vẫn phải kiểm tra endpoint, certificate, network và credential thực tế sau khi khởi động.

### 2.2. Cloud workspace chuyển sang workspace khác

Workspace mới có ID khác sẽ làm repository URL thay đổi. Khi transfer repository hoàn tất, Bitbucket cập nhật URL trên server; local clones và automation vẫn phải cập nhật remote. Atlassian lưu ý deployment variables không được transfer trong quy trình workspace-to-workspace; groups, permissions, project settings và workspace settings như SSH keys, runners, workspace variables cần được cấu hình tại đích.

### 2.3. Data Center chuyển sang Cloud

BCMA có thể chuyển Git repository information và một số thông tin pull request. Tuy nhiên, BCMA không chuyển toàn bộ cài đặt và tích hợp. Tài liệu post-migration của Atlassian yêu cầu tạo groups/grants, thêm default reviewers, cấu hình branch permissions, merge checks, webhook và kết nối Jira lại. Git LFS content và các URL trong .gitmodules cần xử lý thủ công theo hướng dẫn.

### 2.4. Dùng migration report thay cho giả định

Với BCMA, đọc **pre-migration report** cho từng migration plan; kiểm tra warnings/errors và danh sách đối tượng được chọn. Phạm vi có thể thay đổi theo phiên bản công cụ, loại workspace và tùy chọn migration. Với Cloud workspace transfer, kiểm tra danh sách post-migration tasks của Atlassian. Không suy luận rằng một setting đã được chuyển chỉ vì repository xuất hiện ở đích.

## 3. Kiểm kê trước cutover

Tạo inventory có owner, nguồn, đích, cách xác thực và bước kiểm tra. Một kết nối không có owner thường bị bỏ sót.

| Nhóm | Dữ liệu cần ghi | Ví dụ |
| --- | --- | --- |
| Git remotes | Repo, remote name, URL cũ, URL mới, protocol | origin, upstream, HTTPS/SSH |
| SSH | User keys, repository access keys, host fingerprint, SSH port/base URL | Developer laptop, deployment key |
| Tokens | Token owner/scope, permission, expiry, integration consumer | CI bot, deployment bot, REST client |
| Webhooks | Project/repository, event list, endpoint, secret owner, receiver owner | Jenkins, chat notification, deployment service |
| CI/CD | CI server URL, checkout URL, credentials, triggers, build status callback | Bamboo, Jenkins, custom CI |
| Pipelines Cloud | bitbucket-pipelines.yml, variables, deployment environments, runner labels | Workspace/repo/deployment settings |
| Jira | Jira URL, Bitbucket URL, Application Links, OAuth, user mapping | Jira DC, Jira Cloud |
| Các URL khác | .gitmodules, Git LFS, scripts, badges, package registry, docs | Submodule, artifact store |

### 3.1. Thu thập remote từ developer và automation

- Chạy git remote -v trong mỗi clone quan trọng.
- Kiểm tra cả origin, upstream, remote dành cho fork và remote dùng để mirror.
- Tìm URL Bitbucket cũ trong pipeline YAML, Jenkinsfile, Bamboo Specs, deployment scripts, container build files và documentation.
- Kiểm tra Git submodules và Git LFS.
- Lấy danh sách job/agent đang checkout từ CI server.

### 3.2. Kiểm tra quyền và freeze

Trước cutover:

1. Thông báo thời gian chuyển và thời điểm ngừng push vào nguồn.
2. Xác định ai được phép ghi vào đích trong giai đoạn kiểm thử.
3. Đóng hoặc hạn chế writes ở nguồn trong thời gian đồng bộ cuối.
4. Ghi nhận commit cuối cùng và migration report.
5. Giữ nguồn ở chế độ read-only hoặc chỉ cho phép truy cập theo runbook trong thời gian chuyển tiếp.
6. Xác nhận backup/recovery point và owner quyết định rollback.

Không cho cả source và target nhận writes tự do cùng lúc nếu chưa có chiến lược đồng bộ hai chiều. Điều này dễ tạo hai lịch sử phát triển phân kỳ.

## 4. Xác định clone URL mới

Luôn lấy URL từ nút **Clone** của repository ở đích. Không tự ghép URL theo phỏng đoán vì project key, workspace ID, context path, SSH port và clone path có thể khác nhau.

### 4.1. Các dạng URL thường gặp

| Nền tảng | HTTPS | SSH |
| --- | --- | --- |
| Bitbucket Data Center | https://bitbucket.example.com/scm/PROJ/repo.git | ssh://git@bitbucket.example.com:7999/PROJ/repo.git |
| Bitbucket Cloud | https://bitbucket.org/workspace/repo.git | git@bitbucket.org:workspace/repo.git |

Đây là ví dụ định dạng. Clone URL thực tế có thể khác tùy server, reverse proxy, project key và cấu hình SSH.

### 4.2. Base URL và SSH base URL của Data Center

**Bitbucket base URL** là URL gốc mà Bitbucket dùng cho các liên kết được tạo ngoài request hiện tại, ví dụ email notifications. System Admin đặt tại **Administration → Settings → Server settings → Base URL**.

**SSH base URL** và SSH port là cấu hình riêng cho Git SSH. Khi không đặt SSH base URL, Bitbucket dùng host của base URL cùng SSH port. Với port không chuẩn, URL thường có dạng ssh://git@host:port/PROJECT/repo.git.

Sau migration, kiểm tra cả hai:

- Base URL dùng HTTPS và hostname public mà người dùng truy cập.
- SSH base URL dùng hostname/port được load balancer hoặc port forwarding công bố.
- SSH enabled, SSH port và firewall rules.
- Host fingerprint của server mới có được phân phối/verify an toàn hay không.

### 4.3. Context path

Nếu Data Center dùng context path như /bitbucket, cấu hình server.context-path trong shared/bitbucket.properties, cập nhật base URL và reverse proxy. Application Links đã tạo trước khi đổi context path cần được tạo lại bằng URL mới. **SSH clone URL không mang context path**; SSH endpoint và port được cấu hình riêng.

## 5. Cập nhật Git remote tại local

Không cần clone lại chỉ vì hostname hoặc workspace ID đổi. Có thể giữ working tree và cập nhật URL remote.

### 5.1. Xem remote hiện tại

~~~bash
git remote -v
git remote get-url --all origin
git status --short
~~~

Kiểm tra trạng thái working tree trước khi đổi URL. Commit hoặc stash công việc chưa hoàn tất theo quy trình của nhóm; thay đổi remote không tự lưu hay đồng bộ các file local.

### 5.2. Cập nhật origin

~~~bash
git remote set-url origin https://bitbucket.org/new-workspace/payment-api.git
git remote -v
~~~

Ví dụ SSH:

~~~bash
git remote set-url origin git@bitbucket.org:new-workspace/payment-api.git
git remote -v
~~~

Với Data Center, dùng chính xác URL được nút Clone cung cấp, ví dụ:

~~~bash
git remote set-url origin https://git.example.com/scm/PAY/payment-api.git
~~~

### 5.3. Cập nhật nhiều remote

Nếu repository dùng fork, upstream có thể trỏ về repository nguồn, còn origin trỏ về fork cá nhân. Cập nhật từng remote theo vai trò:

~~~bash
git remote set-url origin <URL-fork-moi>
git remote set-url upstream <URL-repository-chinh-moi>
git remote -v
~~~

Không đặt cả origin và upstream về cùng một URL nếu workflow còn phụ thuộc fork.

### 5.4. Xác minh kết nối trước khi push

~~~bash
git ls-remote origin
git fetch origin --prune
git branch -vv
~~~

Kiểm tra branches/tags có mặt và upstream tracking đúng. Sau đó push một branch kiểm thử được phép; không dùng git push --force để thử kết nối. Nếu cần kiểm tra quyền ghi, tạo branch riêng và xóa sau khi hoàn tất.

### 5.5. Cập nhật CI checkout URL

Thay remote URL trong:

- Jenkins job/folder/shared library configuration.
- Bamboo plan/repository configuration và Specs.
- Script gọi git clone, git fetch hoặc git submodule update.
- Container build, deployment scripts và automation chạy ngoài CI.

Sau khi sửa, chạy một build thử trên branch an toàn và xác nhận job fetch đúng repository/branch/commit.

## 6. SSH keys và host fingerprints

SSH gồm hai loại khóa cần phân biệt:

1. **User/client SSH key:** public key gắn với user hoặc repository access key, dùng để xác thực người thực hiện Git operation.
2. **Server host key/fingerprint:** nhận diện máy chủ SSH, giúp client xác minh đang kết nối đúng endpoint.

### 6.1. Sau khi chuyển máy chủ Data Center

- Nếu đây là cùng instance được di chuyển nguyên trạng, user keys có thể còn trong dữ liệu; vẫn phải xác minh quyền và khả năng xác thực.
- Nếu tạo instance mới, import repository hoặc chuyển sang Cloud, không giả định key mappings tự chuyển.
- Đăng ký public keys ở tài khoản/đích mới theo policy.
- Kiểm host fingerprint mới qua kênh quản trị đáng tin cậy trước khi chấp nhận.
- Cập nhật known_hosts theo hướng dẫn; không tắt host key checking để vượt lỗi.

### 6.2. Kiểm tra SSH

~~~bash
ssh -T git@bitbucket.org
git ls-remote git@bitbucket.org:new-workspace/payment-api.git
~~~

Với Data Center, thay host và port theo SSH clone URL. Bitbucket SSH server không phải shell SSH thông thường; mục tiêu là kiểm tra Git authentication và repository authorization.

### 6.3. Key của CI và deployment

Kiểm tra deploy keys/repository access keys, workspace SSH keys và keys trong CI credentials store. Đặt tên theo consumer, owner và môi trường; tránh dùng một private key chung cho nhiều pipeline không liên quan.

## 7. HTTP access tokens và API credentials

Token là credential có quyền truy cập. Migration là thời điểm thích hợp để rà scope, owner và expiry, sau đó thay token khi cần.

### 7.1. Bitbucket Data Center

Data Center hỗ trợ HTTP access tokens cho user, project và repository:

- Personal token dùng cho Git qua HTTPS hoặc REST API.
- Project/repository token cấp quyền ở phạm vi team/repository, phù hợp với integration.
- Token không dùng để đăng nhập web UI.
- Project/repository token có thể dùng Bearer authentication; kiểm tra hướng dẫn theo phiên bản khi dùng Git LFS.
- Token đã đặt expiry không thể chỉnh ngày hết hạn sau khi tạo.

Atlassian khuyến nghị **một token cho mỗi integration** để có thể thu hồi riêng khi credential bị lộ hoặc integration không còn dùng.

### 7.2. Bitbucket Cloud

Cloud có các loại access token theo scope, ví dụ workspace-level và repository-level access tokens, ngoài credentials của người dùng. Chọn loại token theo consumer và quyền cần thiết; không dùng một token cá nhân làm credential dài hạn cho mọi CI jobs.

### 7.3. Quy trình chuyển token an toàn

1. Inventory token hiện có: tên, owner, scope, consumer, expiry và vị trí lưu.
2. Xác định target có hỗ trợ loại token tương ứng không.
3. Tạo token mới tại target với quyền tối thiểu.
4. Cập nhật token trong secret manager/CI credential store.
5. Chạy Git fetch/clone, REST API hoặc deployment test.
6. Theo dõi logs và xác nhận integration dùng token mới.
7. Thu hồi token cũ sau khi tất cả consumer đã chuyển.
8. Ghi ngày hết hạn và owner của token mới.

Không ghi token vào command history, URL remote, repository, pipeline YAML, ticket hoặc log. Nếu token từng được commit vào Git hoặc gửi qua chat, hãy coi như đã lộ và rotate ngay.

### 7.4. Ví dụ HTTP token cho Git

Với personal token Data Center, Git có thể hỏi username và dùng token thay password:

~~~text
HTTPS remote: https://git.example.com/scm/PAY/payment-api.git
Username: account-name
Password: <personal-http-access-token>
~~~

Với project/repository token, tuân theo kiểu xác thực được tài liệu phiên bản hỗ trợ; không mặc định token của mọi scope dùng chung Basic Auth. Bearer header là ví dụ cho REST/API:

~~~bash
curl -H "Authorization: Bearer <TOKEN>" \
  https://git.example.com/rest/api/latest/projects/PAY/repos/payment-api
~~~

Chuỗi TOKEN trong ví dụ chỉ là giá trị giả để minh họa, không phải token dùng được.

## 8. Secret store và credential mapping

Token có thể nằm trong nhiều nơi ngoài Bitbucket:

- Jenkins Credentials, folder credentials hoặc credential binding.
- Bamboo shared credentials và plan variables.
- Bitbucket Cloud workspace/repository/deployment variables.
- Vault, AWS Secrets Manager, Azure Key Vault hoặc secret manager nội bộ.
- Kubernetes Secrets, runner environment và deployment platform.
- Developer credential helper/keychain.

Lập bảng ánh xạ:

| Consumer | Credential cũ | Credential đích | Scope cần | Owner |
| --- | --- | --- | --- | --- |
| Jenkins checkout | DC HTTP token | Token của đích | Read repository | CI owner |
| Release pipeline | Deployment token | Token mới | Deploy staging/prod theo môi trường | Release owner |
| Webhook receiver | Webhook secret | Secret được đồng bộ/rotate | Verify payload | Integration owner |
| Jira integration | Application Link/OAuth | Link/OAuth mới | Read development data | Jira + Bitbucket admins |

Khi chuyển secret, thay giá trị trong secret manager trước, chạy consumer test, rồi revoke credential cũ. Không để một token cũ và một token mới cùng tồn tại vô thời hạn.

## 9. Webhook: URL, events và secret

Webhook cho phép Bitbucket gửi event tới CI server hoặc dịch vụ ngoài khi có push, pull request và các sự kiện đã chọn. Một webhook có URL, event subscriptions và tùy chọn xác thực.

### 9.1. Kiểm kê webhook

Ở Data Center, webhook có thể được tạo ở project hoặc repository; webhook cấp project được kế thừa bởi repositories trong project. Vì vậy cần kiểm cả hai cấp để tránh bỏ sót hoặc tạo webhook trùng.

Inventory mỗi webhook:

- Project/repository scope.
- Event types được chọn.
- Endpoint URL cũ và endpoint URL mới.
- HTTP auth hoặc webhook secret.
- TLS certificate/CA của receiver.
- Owner của receiver.
- Expected response và cách theo dõi lỗi.

### 9.2. Bảo mật webhook Data Center

Atlassian hỗ trợ bảo vệ webhook bằng secret token hoặc Basic Authentication. Khi đặt secret, request được ký HMAC (mặc định HMAC-SHA256) và gửi header X-Hub-Signature. Receiver phải tính lại HMAC từ raw request body với cùng secret và so sánh chữ ký.

~~~text
X-Hub-Signature: sha256=<HMAC-SHA256-signature>
~~~

Luôn dùng HTTPS. Không log secret hoặc toàn bộ Authorization header. Receiver nên kiểm chữ ký bằng constant-time comparison, chống replay theo cơ chế ứng dụng và xử lý payload lặp theo cách idempotent.

### 9.3. Sau migration

- Nếu endpoint đổi hostname/path, cập nhật webhook URL tại target.
- Nếu receiver đổi secret, phối hợp rotate secret ở hai phía.
- Nếu endpoint vẫn giữ nguyên, vẫn kiểm TLS, allowlist, DNS và auth.
- Với BCMA, webhooks không được migration assistant chuyển sang Cloud; cần tạo lại theo post-migration runbook.
- Với Cloud workspace transfer, kiểm tra và xác nhận từng webhook ở đích thay vì giả định chúng tự được chuyển.

### 9.4. Tránh nhận event hai lần

Nếu cả source và target cùng phát webhook trong thời gian cutover, CI có thể chạy build/deploy hai lần. Hãy:

1. Chọn thời điểm dừng webhook ở source hoặc tạm tắt consumer.
2. Tạo/cấu hình webhook tại target.
3. Gửi test event hoặc thực hiện push trên branch thử.
4. Xác nhận receiver nhận đúng một event.
5. Chuyển traffic và tắt webhook source theo kế hoạch.

## 10. CI/CD trong Bitbucket Data Center

Bitbucket Data Center tích hợp **Bamboo hoặc Jenkins** qua Application Links và các integration/plugin được hỗ trợ. CI server khác có thể gửi build information tới Bitbucket qua REST API.

### 10.1. Những gì cần cập nhật

- Repository clone URL và credential.
- Webhook trigger endpoint.
- Build plan/job source configuration.
- Build status/reporting callback URL.
- CI-to-Bitbucket Application Link/OAuth.
- Agent/runner network access và certificate trust.
- Shared libraries, build scripts và submodule URLs.
- Deployment credentials, artifact registry và package registry.
- Environment variables, secure variables và service accounts.

### 10.2. Bamboo/Jenkins

Sau khi Data Center được chuyển:

1. Kiểm Application Link giữa Bitbucket và CI server.
2. Kiểm CI server gọi đúng Bitbucket base URL.
3. Sửa repository URL trong từng plan/job hoặc source control configuration.
4. Cập nhật HTTP token/SSH credential trong credential store.
5. Kiểm webhook trigger và build status callback.
6. Chạy build thử, mở Builds/Build Status trong Bitbucket và xác nhận commit/PR hiển thị kết quả.

Atlassian nêu Integrated CI/CD cho Data Center hỗ trợ Bamboo và Jenkins; CI khác có thể tích hợp qua REST resources. Việc chỉ sửa webhook URL chưa đủ để build status và log/artifact links hiển thị đúng trong Bitbucket.

### 10.3. Không nhầm với Bitbucket Pipelines

**Bitbucket Pipelines là CI/CD của Bitbucket Cloud.** Trong Data Center, pipeline có thể là Bamboo/Jenkins/custom CI, không có cùng mô hình bitbucket-pipelines.yml và Cloud runners.

Nếu migration từ Data Center sang Cloud, cần chọn một trong hai hướng:

- Tiếp tục dùng Bamboo/Jenkins/custom CI và cập nhật kết nối tới Cloud.
- Chuyển workflow sang Bitbucket Pipelines bằng cách thiết kế lại steps, caches, artifacts, deployments, variables và runners. Đây là công việc chuyển CI/CD, không phải chỉ copy YAML hoặc tự động migrate mọi build plan.

## 11. Bitbucket Pipelines và runners sau migration Cloud

### 11.1. File pipeline và settings

File bitbucket-pipelines.yml được lưu trong Git repository, vì vậy nội dung file đi cùng repository nếu repository được chuyển đầy đủ. Nhưng biến, credentials, runner registrations và workspace-level settings được quản lý ngoài file; cần kiểm tra và thiết lập ở workspace đích.

### 11.2. Các scope của variables

| Scope | Phạm vi | Việc cần kiểm tra |
| --- | --- | --- |
| Workspace | Dùng chung cho repositories trong workspace | Tạo lại/đối chiếu ở workspace mới |
| Repository | Dùng cho một repository | Kiểm tồn tại, quyền và giá trị |
| Deployment | Gắn với môi trường deployment | Atlassian nêu deployment variables không được transfer trong Cloud workspace-to-workspace transfer |
| Secured | Giá trị nhạy cảm được che/mask | Tạo hoặc thay secret mới; secured variables chỉ replace/delete, không edit trực tiếp |

Atlassian mô tả thứ tự ưu tiên khi trùng tên là Pipeline → Deployment → Repository → Workspace. Ghi lại tên biến, scope và consumer; không xuất secret plaintext ra file inventory.

### 11.3. Runner

Bitbucket Cloud có **repository runners** và **workspace runners**:

- Repository runner chỉ chạy cho một repository.
- Workspace runner có thể phục vụ nhiều repositories trong workspace.

Sau khi chuyển workspace:

1. Kiểm runner nào đang dùng.
2. Cài/register runner tại workspace/repository mới.
3. Kiểm runner labels trong bitbucket-pipelines.yml.
4. Cập nhật network egress, proxy, allowlist, certificates và access tới private registry.
5. Kiểm concurrency/queue và capacity.
6. Chạy pipeline test trên từng loại runner cần thiết.

Không coi việc file pipeline còn nguyên là bằng chứng runner đã hoạt động.

### 11.4. Secrets và deployment variables

Secured variables được mã hóa và che trong build logs; Atlassian nêu secured variables chỉ có thể được thay thế hoặc xóa. Khi migrate, tạo giá trị mới trong đúng scope và chạy test deployment có kiểm soát. Không đặt token trực tiếp trong bitbucket-pipelines.yml.

## 12. Liên kết Jira và Application Links

Bitbucket có thể liên kết với Jira Data Center hoặc Jira Cloud. Migration có thể thay đổi hostname, base URL, userbase, OAuth credential hoặc platform; cần kiểm tra link ở cả hai phía.

### 12.1. Data Center ↔ Jira Data Center

Full integration yêu cầu **Application Link hai chiều**:

- Bitbucket có link trỏ tới Jira.
- Jira có link trỏ ngược về Bitbucket.
- Authentication mode ở hai đầu khớp nhau.
- User có quyền xem dữ liệu liên quan.

Nếu URL Jira hoặc Bitbucket thay đổi, kiểm Application Links. Nếu Jira báo application offline và cung cấp tùy chọn Relocate, xác nhận URL mới rồi thực hiện relocation wizard; nếu context path của Bitbucket đổi, Atlassian yêu cầu tạo lại Application Links theo URL mới.

### 12.2. Bitbucket Data Center ↔ Jira Cloud

Tài liệu Bitbucket Data Center hỗ trợ link tới Jira Cloud qua Application Links và OAuth. Nếu Bitbucket nằm sau firewall, xem xét application tunnel; nếu không dùng tunnel, endpoint cần HTTPS/certificate hợp lệ và firewall phải cho phép kết nối theo IP/domain Atlassian hiện hành.

### 12.3. Bitbucket Cloud ↔ Jira

Sau khi chuyển Data Center sang Cloud, kết nối lại workspace với Jira theo hướng dẫn dành cho Jira Data Center hoặc Jira Cloud tương ứng. Không tái sử dụng giả định rằng AppLink Data Center cũ tự hoạt động trong Cloud.

### 12.4. Kiểm tra tích hợp Jira

- Commit message có issue key như PAY-123.
- Jira issue hiển thị branch, commit, pull request và build/deployment information.
- Người dùng có quyền Jira phù hợp để xem development panel.
- Các link issue/repository mở đúng host mới.
- Smart Commit/issue transition hoạt động theo policy.
- OAuth/Application Link authentication không lỗi.

Bitbucket Data Center bắt đầu scan commit messages cho issue keys ở lần push đầu tiên sau khi Application Link được tạo; có thể cần thời gian để dữ liệu xuất hiện.

## 13. URL và liên kết khác cần tìm sau migration

Remote Git và webhook không phải những URL duy nhất trong hệ thống.

| Vị trí | Ví dụ | Cách xử lý |
| --- | --- | --- |
| .gitmodules | URL submodule | Cập nhật URL rồi git submodule sync |
| Git LFS | Endpoint LFS và object store | Cấu hình lại LFS và migrate objects nếu cần |
| Pipeline/Jenkinsfile | Clone URL, REST URL, API endpoint | Cập nhật và chạy test build |
| README/docs | Clone badge, links, instructions | Sửa URL và thông báo cho team |
| Deployment scripts | Git/API/package endpoints | Cập nhật secret và endpoint |
| Container/package registry | Registry URL, credentials | Login/pull/push thử |
| Web application | Webhook receiver URL | Kiểm DNS, TLS, allowlist và auth |
| Jira/Confluence | Application Links, issue links | Recreate/relocate và test |
| Monitoring | Health checks, log collectors | Đổi endpoint/labels |

### 13.1. Git submodules

Nếu .gitmodules còn trỏ về source cũ, clone repository chính có thể thành công nhưng git submodule update --init --recursive thất bại hoặc checkout code từ nguồn cũ.

~~~bash
git config -f .gitmodules --get-regexp url
git submodule sync --recursive
git submodule update --init --recursive
~~~

Sau khi sửa .gitmodules, commit thay đổi đó và xác minh tất cả thành viên/CI sử dụng URL mới.

### 13.2. Git LFS

Trong BCMA, Git LFS content cần được migrate thủ công theo hướng dẫn Atlassian. Sau khi thiết lập LFS ở Cloud, kiểm tra:

~~~bash
git lfs env
git lfs fetch --all
git lfs fsck
~~~

Chạy trên repository test hoặc theo kế hoạch có kiểm soát; đảm bảo endpoint LFS mới chứa objects cần thiết trước khi ngừng nguồn cũ.

## 14. Trình tự cutover đề xuất

Một migration có nhiều consumer nên chuyển theo các giai đoạn:

1. **Inventory:** thu thập remotes, tokens, webhooks, CI, Jira và external URLs.
2. **Prepare target:** cấu hình base URL, SSH, permissions, projects, groups và integration endpoints.
3. **Provision credentials:** tạo token/SSH keys/webhook secrets mới và lưu ở secret manager.
4. **Configure integrations:** cập nhật CI, webhook receiver, Jira Application Links và Pipelines.
5. **Freeze source writes:** chốt commit cuối và tránh source/target cùng nhận ghi.
6. **Update remotes:** gửi clone URL đích và hướng dẫn developer/automation.
7. **Validate:** Git clone/fetch/push, webhook, CI build/status, Jira development panel.
8. **Switch traffic:** chuyển DNS/proxy hoặc hướng dẫn sử dụng target mới.
9. **Monitor:** theo dõi lỗi auth, failed webhook, failed builds và Jira links.
10. **Retire source:** chỉ ngừng source khi owner xác nhận tất cả consumer đã chuyển và thời gian rollback kết thúc.

~~~mermaid
flowchart TD
    A["Inventory connections"] --> B["Prepare target URLs and access"]
    B --> C["Create target tokens and secrets"]
    C --> D["Reconfigure webhook, CI and Jira"]
    D --> E["Freeze source writes"]
    E --> F["Update remotes and automation"]
    F --> G["Run acceptance tests"]
    G --> H{"All integrations pass?"}
    H -->|No| I["Fix target or rollback by runbook"]
    I --> G
    H -->|Yes| J["Switch users and traffic to target"]
    J --> K["Monitor and retire source after approval"]
~~~

## 15. Runbook: cập nhật remote và xác minh developer

Ví dụ một nhóm chuyển repository payment-api từ Data Center cũ sang Cloud workspace mới.

### Trước cutover

- Ghi commit SHA cuối cùng trên source.
- Xác nhận target đã có branches/tags/commits.
- Xác nhận permissions và branch restrictions.
- Chuẩn bị HTTPS token hoặc SSH key ở target.
- Thông báo URL mới cho nhóm.

### Tại local clone

~~~bash
git status --short
git remote -v
git remote set-url origin git@bitbucket.org:new-workspace/payment-api.git
git remote -v
git ls-remote origin
git fetch origin --prune
git branch -vv
~~~

### Kiểm tra cuối

1. So sánh commit SHA của branch chính với migration report.
2. Checkout branch cần thiết và xác minh upstream.
3. Push branch thử nếu được cấp quyền.
4. Tạo PR thử nếu migration plan cho phép.
5. Xác nhận không còn push vào source cũ.

## 16. Runbook: xoay vòng token cho CI

Ví dụ Jenkins đang dùng một personal HTTP token cũ để checkout.

1. Tạo token mới tại target, ưu tiên project/repository token hoặc service identity phù hợp.
2. Chỉ cấp quyền Read nếu job chỉ checkout; cấp thêm quyền cần thiết nếu job thực hiện API calls.
3. Đặt expiry và ghi owner/consumer.
4. Cập nhật Jenkins Credentials bằng secret manager hoặc giao diện quản trị.
5. Chạy job checkout/test.
6. Xác nhận logs không chứa token.
7. Thu hồi token cũ.

~~~text
Credential name: bitbucket-payment-api-read
Owner: team-ci
Scope: repository payment-api / read
Consumer: Jenkins folder payments
Expiry: theo policy
Rotation contact: ci-oncall
~~~

Không sử dụng credential name mẫu như một secret. Token thật không xuất hiện trong file này.

## 17. Runbook: tạo lại webhook

1. Mở repository/project ở target.
2. Tạo webhook với URL receiver mới.
3. Chọn đúng event types mà CI/receiver cần.
4. Tạo hoặc đồng bộ webhook secret qua secret manager.
5. Cập nhật receiver để verify X-Hub-Signature.
6. Kiểm TLS certificate và network route.
7. Gửi test push/PR event trên branch thử.
8. Kiểm receiver logs và xác nhận payload được xử lý một lần.
9. Tắt webhook source theo cutover plan.

Nếu webhook receiver thay đổi domain, kiểm DNS, firewall allowlist, proxy, rate limit và certificate chain. Không dùng HTTP không mã hóa cho webhook mang payload/credentials nhạy cảm.

## 18. Runbook: nối lại CI/CD

### Data Center

- Recreate/verify Application Link giữa Bitbucket và Bamboo/Jenkins.
- Sửa checkout URL và credentials.
- Sửa webhook triggers và callback/build status URLs.
- Kiểm agent network tới Bitbucket mới.
- Kiểm artifact/deployment endpoints.
- Chạy build test và xác nhận build status hiển thị trên commit/PR.

### Cloud Pipelines

- Kiểm bitbucket-pipelines.yml và runner labels.
- Tạo lại workspace variables và deployment variables cần thiết.
- Kiểm repository variables; thay thế secured secrets theo policy.
- Register workspace/repository runners ở đúng scope.
- Kiểm runner labels, architecture, image, network và proxy.
- Chạy pipeline test trên branch an toàn.
- Kiểm deployment environment và quyền deploy.

## 19. Runbook: nối lại Jira

### Data Center

1. Kiểm Bitbucket base URL và Jira URL.
2. Mở Application Links ở Bitbucket và Jira.
3. Dùng Relocate hoặc recreate link theo tình huống.
4. Kiểm link hai chiều và authentication mode.
5. Kiểm OAuth connections.
6. Push commit có issue key thử nghiệm.
7. Xác nhận Jira Development panel hiển thị branch/commit/PR/build.

### Cloud

1. Chọn hướng dẫn kết nối Bitbucket Cloud với Jira Cloud hoặc Jira Data Center.
2. Cấp quyền admin cần thiết để kết nối.
3. Cấu hình Application Link/OAuth theo hướng dẫn của cặp sản phẩm.
4. Xác minh người dùng có quyền xem development information.
5. Kiểm issue key, commit, branch, PR và build status.

## 20. Ma trận kiểm thử sau migration

| Kịch bản | Kết quả mong muốn | Bằng chứng |
| --- | --- | --- |
| Local clone dùng HTTPS | Authentication thành công | git ls-remote |
| Local clone dùng SSH | Host fingerprint và user key hợp lệ | ssh -T, git ls-remote |
| Fetch branch/tag | Đúng refs ở target | git fetch, git branch -a |
| Push branch thử | Được phép theo policy | Commit/branch ở target |
| Push vào protected branch | Bị chặn theo branch permissions | Server response |
| Token CI checkout | Token mới có scope đúng | CI job log đã che secret |
| Token REST API | API trả dữ liệu đúng quyền | API response |
| Webhook push event | Receiver nhận event đúng một lần | Receiver log/event ID |
| Webhook PR event | Payload và signature hợp lệ | HMAC validation log |
| CI trigger | Job chạy từ target repo | Build ID/commit SHA |
| Build status | Kết quả gắn đúng commit/PR | Bitbucket Builds panel |
| Pipelines Cloud | YAML chạy trên runner đúng label | Pipeline run |
| Deployment | Dùng secret môi trường đích | Deployment log |
| Jira issue key | Issue hiển thị development activity | Jira Development panel |
| AppLink/OAuth | Hai ứng dụng giao tiếp được | Application Links status |
| Submodule | Clone/init thành công | git submodule update |
| Git LFS | Objects fetch và integrity check đạt | git lfs fsck |
| Old source | Không còn writes ngoài kế hoạch | Audit/source access log |

## 21. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| repository not found | Remote URL/project key/workspace ID sai hoặc thiếu quyền | Copy lại Clone URL và kiểm permissions |
| HTTPS 401/403 | Token hết hạn, sai scope hoặc user không có quyền | Tạo token mới với least privilege và cập nhật credential |
| SSH Permission denied publickey | Public key chưa đăng ký ở target hoặc sai account | Kiểm key mapping và SSH enabled |
| SSH host key warning | Host fingerprint của endpoint đã đổi | Xác minh fingerprint qua admin channel trước khi cập nhật known_hosts |
| SSH kết nối sai port | SSH base URL/port/firewall chưa cập nhật | Kiểm Clone URL và SSH settings |
| Clone URL chứa context path sai | Base URL/context path hoặc reverse proxy sai | Kiểm server.context-path, Base URL và proxy |
| Webhook không tới receiver | URL cũ, DNS/firewall/TLS hoặc receiver down | Gửi test event và xem delivery/receiver logs |
| Webhook signature invalid | Secret hai phía không khớp hoặc body đã bị biến đổi | Đồng bộ secret và verify raw body HMAC |
| Webhook nhận event hai lần | Source và target cùng active | Tắt nguồn cũ theo cutover plan, xử lý idempotency |
| Jenkins/Bamboo không checkout | Credential/remote URL cũ | Cập nhật SCM URL và credential store |
| Build chạy nhưng status không hiện | AppLink/plugin/callback hoặc build status API sai | Kiểm CI integration và callback URL |
| Pipeline không tìm runner | Runner chưa register hoặc label sai | Register runner và đối chiếu labels |
| Pipeline deploy sai môi trường | Deployment variables hoặc environment mapping thiếu | Recreate variables và kiểm deployment config |
| Secured variable không sửa được | Cloud chỉ cho replace/delete | Tạo giá trị mới rồi cập nhật consumer |
| Jira không hiển thị commit/PR | AppLink/OAuth một chiều, URL cũ hoặc thiếu quyền | Kiểm hai đầu, authentication và View Development Tools |
| Jira báo application offline | Jira/Bitbucket đã chuyển URL | Dùng Relocate hoặc recreate Application Link |
| Issue key không được nhận diện | Commit message thiếu key hoặc chưa có link | Push commit test có issue key sau khi tạo link |
| Submodule checkout fail | .gitmodules vẫn trỏ source cũ | Sửa URL và chạy git submodule sync |
| LFS object thiếu | LFS content không nằm trong migration assistant | Migrate objects và kiểm tra LFS endpoint |
| Build agent không truy cập target | Firewall, proxy, CA hoặc DNS | Kiểm network từ chính agent/runner |

### Thứ tự chẩn đoán

~~~text
1. Xác định loại migration và nền tảng source/target.
2. Copy clone URL mới trực tiếp từ target.
3. Kiểm DNS, TLS, proxy, context path và SSH port.
4. Kiểm local remote và credential.
5. Kiểm user/group/repository permissions.
6. Kiểm token scope, expiry và consumer credential store.
7. Kiểm webhook URL, events, secret và receiver logs.
8. Kiểm CI SCM URL, trigger, build status và runner.
9. Kiểm Jira Application Links/OAuth hai chiều.
10. Kiểm submodules, LFS và external URLs.
11. Ghi evidence và chỉ retire source khi owner chấp nhận.
~~~

## 22. Bài thực hành 1: chuyển local remote

**Bối cảnh:** repository inventory-api chuyển từ Data Center cũ sang Cloud workspace platform-team.

Thực hiện:

1. Chạy git status --short và lưu trạng thái working tree.
2. Chạy git remote -v.
3. Lấy HTTPS hoặc SSH Clone URL từ repository mới.
4. Chạy git remote set-url origin <NEW_URL>.
5. Chạy git ls-remote origin.
6. Chạy git fetch origin --prune.
7. Đối chiếu branch/tag và commit SHA.
8. Push branch thử nếu được cấp quyền.

**Kết quả cần nộp:** remote mới, output xác minh đã loại bỏ secret, commit SHA đối chiếu và kết quả push thử.

## 23. Bài thực hành 2: xoay token và webhook

**Bối cảnh:** Jenkins và webhook receiver đang dùng endpoint/token của Bitbucket cũ.

1. Inventory token, webhook URL, event subscriptions và owner.
2. Tạo token mới ở target với quyền Read repository.
3. Cập nhật Jenkins Credentials.
4. Tạo webhook target với endpoint receiver và secret mới.
5. Kiểm receiver xác minh X-Hub-Signature.
6. Chạy Jenkins build thử bằng commit mới.
7. Xác nhận webhook chỉ kích hoạt một build.
8. Thu hồi token cũ và tắt webhook source sau khi owner xác nhận.

**Kết quả cần nộp:** bảng token/consumer, test log đã che secret, webhook event và build status.

## 24. Bài thực hành 3: hoàn tất Jira và Cloud Pipelines

**Bối cảnh:** nhóm chuyển Data Center sang Cloud, Jira vẫn là Jira Cloud.

1. Kiểm tra BCMA migration report và danh sách webhook/build settings không được chuyển.
2. Kết nối Bitbucket Cloud workspace với Jira Cloud theo tài liệu hiện hành.
3. Xác minh issue key trong commit test.
4. Recreate workspace/repository/deployment variables cần thiết.
5. Register runner mới và kiểm label trong pipeline YAML.
6. Chạy pipeline build/test trên branch thử.
7. Kiểm deployment environment và secret scope.
8. Xác nhận Jira Development panel hiển thị branch/commit/PR.

**Kết quả cần nộp:** Application Link/OAuth status, pipeline run, runner status và Jira issue test.

## 25. Câu hỏi tự kiểm tra

1. **Vì sao migration không kết thúc khi repository đã xuất hiện ở đích?** Vì remote, credentials, webhook, CI và Jira là các kết nối độc lập cần chuyển.
2. **Ba loại migration trong bài là gì?** DC sang máy chủ mới, Cloud workspace sang workspace khác, và Server/DC sang Cloud.
3. **Lấy clone URL mới ở đâu?** Từ nút Clone của repository đích.
4. **Lệnh đổi URL remote là gì?** git remote set-url.
5. **Đổi remote có xóa working tree không?** Không; nhưng cũng không tự lưu các thay đổi local chưa commit.
6. **Vì sao cần kiểm upstream?** Fork workflow có thể dùng origin cho fork và upstream cho repository chính.
7. **Bitbucket base URL dùng để làm gì?** Là root URL cho liên kết được tạo ngoài request, ví dụ email notifications.
8. **SSH base URL có giống base URL web không?** Không; SSH base URL/port là cấu hình riêng.
9. **Context path có nằm trong SSH clone URL không?** Không; SSH dùng endpoint/port riêng.
10. **SSH user key và host key khác nhau thế nào?** User key xác thực người dùng; host key xác minh máy chủ.
11. **HTTP access token Data Center dùng cho gì?** Git HTTPS và REST API, không dùng đăng nhập web UI.
12. **Token nên dùng chung cho nhiều integration không?** Không; dùng một token cho mỗi integration.
13. **Project/repository token Data Center hỗ trợ kiểu xác thực nào?** Theo tài liệu, Bearer authentication; kiểm tra version và Git LFS compatibility.
14. **Vì sao token mới cần scope nhỏ?** Giảm ảnh hưởng nếu credential bị lộ.
15. **Webhook gồm các thành phần nào?** Event subscriptions, endpoint URL và tùy chọn xác thực.
16. **Webhook Data Center secret ký payload bằng gì?** HMAC-SHA256 mặc định và header X-Hub-Signature.
17. **Vì sao cần tắt webhook source sau cutover?** Tránh cùng event kích hoạt hai consumer/build.
18. **Data Center tích hợp CI với sản phẩm nào theo Integrated CI/CD?** Bamboo và Jenkins; CI khác có thể dùng REST API.
19. **Bitbucket Pipelines thuộc nền tảng nào?** Bitbucket Cloud.
20. **File bitbucket-pipelines.yml nằm ở đâu?** Trong repository và được version control.
21. **Deployment variables có được transfer trong Cloud workspace transfer không?** Atlassian nêu không được transfer; cần ghi lại và tạo lại.
22. **Runner Cloud có những scope nào?** Repository runner và workspace runner.
23. **BCMA có chuyển webhooks không?** Không; phải tạo lại sau migration.
24. **BCMA có chuyển build statuses và merge checks không?** Theo danh sách hiện hành, các repository settings này không được chuyển.
25. **BCMA có chuyển Git LFS content không?** Cần migrate thủ công theo hướng dẫn.
26. **Vì sao .gitmodules cần cập nhật?** URL submodule không tự được sửa khi repository chuyển.
27. **Application Link hai chiều có ý nghĩa gì?** Bitbucket và Jira đều có link tới nhau để full integration.
28. **Khi Jira báo Application Link offline sau đổi URL thì làm gì?** Kiểm URL/network và dùng Relocate hoặc recreate link theo tình huống.
29. **Khi nào Jira bắt đầu scan issue keys trong commit?** Từ lần push đầu sau khi Application Link được tạo.
30. **Khi nào được retire source?** Khi owner xác nhận tất cả remotes, token, webhook, CI, Jira và luồng phát triển đã hoạt động ở target.

## 26. Checklist hoàn tất migration

**Phạm vi và inventory**

- [ ] Xác định rõ source/target và loại migration.
- [ ] Đọc BCMA pre-migration report hoặc Cloud workspace transfer checklist nếu áp dụng.
- [ ] Có inventory remotes, tokens, SSH, webhook, CI, Jira và external URLs.
- [ ] Chốt source writes và commit SHA cuối cùng.

**Git và credentials**

- [ ] Base URL, context path, reverse proxy và SSH base URL/port đúng.
- [ ] Developer remotes và CI checkout URLs trỏ về target.
- [ ] SSH user keys được gắn đúng account ở target.
- [ ] Host fingerprint được xác minh an toàn.
- [ ] Token mới có scope tối thiểu, owner và expiry.
- [ ] CI/secret manager đã dùng credential mới.
- [ ] Token cũ được revoke sau khi chuyển xong.

**Webhook và CI/CD**

- [ ] Webhooks được tạo ở đúng project/repository scope.
- [ ] Event subscriptions và endpoint đúng.
- [ ] Webhook secret/HMAC được kiểm tra.
- [ ] Không còn source và target cùng kích hoạt một build.
- [ ] Bamboo/Jenkins AppLinks hoặc CI REST integration hoạt động.
- [ ] Build status gắn đúng commit/PR.
- [ ] Cloud Pipelines variables và deployment environments được kiểm.
- [ ] Workspace/repository runners đã register và labels khớp.

**Jira và các liên kết**

- [ ] Jira Application Links/OAuth được tạo lại hoặc relocate.
- [ ] Link hai chiều và authentication mode hợp lệ.
- [ ] Issue key, branch, commit, PR và build xuất hiện trong Jira.
- [ ] .gitmodules, Git LFS, registry và deployment URLs đã cập nhật.

**Chấp nhận và đóng migration**

- [ ] Clone/fetch/push test thành công.
- [ ] Webhook test nhận đúng một event.
- [ ] CI/Pipelines build và deployment test thành công.
- [ ] Branch restrictions/merge checks và reviewer settings được xác minh.
- [ ] Team đã nhận thông báo URL và hướng dẫn sử dụng mới.
- [ ] Có owner, thời gian rollback và tiêu chí retire source.

## 27. Tài liệu Atlassian chính thức đã đối chiếu

1. [Migrating Bitbucket Data Center to another server — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/migrating-bitbucket-data-center-to-another-server-1721011373.html) — chuyển home/database/installation, BITBUCKET_HOME và bitbucket.properties.
2. [Specify the Bitbucket base URL — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/specify-the-bitbucket-base-url-1721011544.html) — base URL và email links.
3. [Change Bitbucket's context path — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/change-bitbucket-s-context-path-1721011591.html) — server.context-path, proxy, AppLinks và SSH URL.
4. [Enable SSH access to Git repositories — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/enable-ssh-access-to-git-repositories-1721011696.html) — SSH keys, SSH base URL và port.
5. [HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html) — personal/project/repository tokens, scopes và authentication.
6. [Managing HTTP access tokens — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/managing-http-access-tokens-1721011870.html) — edit/delete tokens và expiry policy.
7. [Manage webhooks — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/manage-webhooks-1791787843.html) — event URLs, project/repository webhooks và HMAC secret.
8. [Integrate your CI/CD pipeline — Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html) — Bamboo/Jenkins và integrated CI/CD.
9. [Link your CI server — Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/link-your-ci-server-1822722437.html) — Application Links và build status.
10. [Link Bitbucket with Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html) — Jira Data Center/Cloud, Application Links và OAuth.
11. [Troubleshooting Jira Integration](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-jira-integration-779171834.html) — link hai chiều và Relocate khi URL thay đổi.
12. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/) — BCMA và giới hạn migration.
13. [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/) — dữ liệu được/không được chuyển, Git LFS, submodules và repository settings.
14. [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/) — groups, permissions, webhooks, merge checks, Jira và local remotes.
15. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — workspace ID, deployment variables, runners, SSH keys và local remotes.
16. [Variables and secrets — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — workspace/repository/deployment variables và secured variables.
17. [Runners — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — workspace runners và repository runners.

*Lưu ý phiên bản và phạm vi:* Nội dung được đối chiếu theo tài liệu Atlassian ngày **15/12/2026**. Các trang Data Center đang hiển thị 10.1–11.0 tùy tính năng; Cloud migration guidance và workspace-transfer behavior có thể thay đổi theo BCMA version, loại workspace và migration plan. Với BCMA, luôn đọc pre-migration report và trang “What gets migrated” mới nhất trước khi cutover. Không đưa token, private key, webhook secret hoặc password thật vào bài lab, Git, manifest hay log. Không retire source trước khi owner xác nhận Git, webhook, CI và Jira ở target hoạt động.
