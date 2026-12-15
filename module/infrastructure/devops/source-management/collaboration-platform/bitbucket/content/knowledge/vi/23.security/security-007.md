# Bảo vệ pipeline và runner trước pull request từ nguồn không tin cậy trong Bitbucket Cloud

> **Chương:** Bảo mật  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã/phát hành theo nhóm.  
> **Phạm vi:** Bảo vệ luồng **Bitbucket Cloud Pipelines**, runner do Atlassian vận hành và **self-hosted runners** khi cần kiểm tra mã của pull request (PR) chưa được tin cậy; bảo vệ credentials, network, artifacts, cache, CI configuration, quyền merge và quyền triển khai. Tên workspace, repository, label, environment và đường dẫn trong ví dụ là giả định. Không thực hiện tấn công hoặc tiết lộ secret trong bài tập.

Một nhóm cho phép lập trình viên gửi PR sửa lỗi vào repository `commerce-team/payment-api`. Cùng lúc, một self-hosted runner của nhóm có đường mạng đến kho dữ liệu nội bộ và giữ token deploy Staging. Một PR có thể thay đổi `package.json`, `Dockerfile`, `bitbucket-pipelines.yml` và file test. Nếu nhóm cho chạy ngay các script của PR trên runner đó, **người viết PR có thể ảnh hưởng trực tiếp đến các lệnh mà runner thực thi**, trước khi PR được phê duyệt. Người tấn công không cần được cấp quyền merge để làm điều này; chỉ cần một đường CI cho phép mã của họ chạy trong môi trường quá nhiều đặc quyền.

Giải pháp là thiết kế **ranh giới tin cậy (trust boundary)** rõ ràng: việc kiểm tra mã chưa được duyệt phải chạy trên tài nguyên **cách ly, ít quyền, không có secret nhạy cảm**; build và deployment có đặc quyền chỉ chạy trong luồng **đã được bảo vệ, được duyệt và có danh tính phát hành được xác minh**.

**Nguyên tắc cốt lõi:** *PR là đầu vào không tin cậy; mã kiểm thử, script cài dependencies, Dockerfile và cả CI YAML trong PR cũng là đầu vào không tin cậy.* Secured variables, manual trigger hoặc container không tự biến đầu vào đó thành an toàn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt PR **cùng repository**, PR **từ fork**, nhánh đã bảo vệ và release workflow theo mức độ tin cậy.
2. Giải thích hành vi `pipelines.pull-requests` của Bitbucket Cloud, bao gồm việc **PR từ fork không tự kích hoạt** loại pipeline này theo tài liệu hiện hành.
3. Hiểu tại sao PR trong cùng repo vẫn có thể thực thi mã hoặc pipeline YAML chưa được review.
4. Vẽ trust boundary giữa Bitbucket Cloud, CI script, cloud-hosted runner, self-hosted runner, secret store và hạ tầng nội bộ.
5. Nhận diện nguy cơ từ `npm install`/`npm ci`, package lifecycle scripts, test commands, Docker builds, Git hooks, công cụ xây dựng và dependencies.
6. Phân biệt khả năng cách ly **Cloud Linux Docker**, **self-hosted Linux Docker**, **Linux Shell**, **Windows** và **macOS**.
7. Giải thích vì sao runner labels và quyền repository/workspace không phải biện pháp sandbox mã.
8. Cấu hình pipeline PR để chạy kiểm tra ít đặc quyền, không `deployment`, không OIDC cấp quyền cloud và không gọi self-hosted runner nhạy cảm.
9. Thiết kế luồng được bảo vệ sau merge: build/release artifact có provenance, staging/production gates và runner riêng.
10. Quản trị scoped API tokens, SSH keys, deployment variables, secured variables và OIDC trust policies.
11. Hiểu nguy cơ **cache poisoning**, **artifact poisoning**, image/tag mutable và thay đổi script sau khi review.
12. Kết hợp branch permissions, merge checks, PR reviews và deployment permissions đúng mục đích.
13. Lập kế hoạch xử lý PR từ fork trên Bitbucket hoặc Jenkins/Bamboo mà không cấp secret một cách vô tình.
14. Kiểm thử một chính sách CI an toàn trên repository sandbox và viết runbook khi nghi runner/secret bị xâm nhập.

**Điều kiện:** Hiểu Git/PR, cấu trúc `bitbucket-pipelines.yml`, cách xem Pipelines và Runner Settings. Thực hành thay đổi cấu hình cần quyền phù hợp; chỉ thử với repository, runner và credentials giả lập/sandbox do nhóm cho phép. Bài không giả định tổ chức đã có Premium.

## 2. Khái niệm “không tin cậy” trong CI

**Không tin cậy (untrusted)** không khẳng định người gửi PR có ác ý. Nó có nghĩa **mã chưa đi qua các kiểm soát đủ để được phép sử dụng đặc quyền của hệ thống**.

Nguồn có thể chưa tin cậy:

- PR từ một người bên ngoài tổ chức.
- PR từ một fork của repository.
- PR từ contributor có Write nhưng chưa được review.
- Dependency mới được thêm từ package registry công cộng.
- Dockerfile hoặc base image chưa được thẩm định.
- Git submodule, plugin, build tool hoặc script do repository tải về.
- File đầu vào của job, ví dụ cấu hình scanner hay nội dung comment PR.
- Một pipeline được kích hoạt qua webhook từ integration bên ngoài.

Độ tin cậy tăng dần khi qua review, kiểm thử, phê duyệt và xuất bản artifact, nhưng **không trở thành tuyệt đối**. Ngay cả protected branch vẫn có thể chứa bug hoặc dependency độc hại.

### 2.1. Phân vùng tin cậy đề xuất

| Vùng | Nguồn mã | Hạ tầng chạy | Secret/network được phép |
| --- | --- | --- | --- |
| **Zone A — PR verification** | Mã PR, kể cả chưa review | Cloud-hosted Linux Docker hoặc runner riêng được cách ly chặt | Không có production secret, không vào mạng nội bộ nhạy cảm |
| **Zone B — Protected CI** | Mã đã merge theo policy | Hosted hoặc runner kiểm soát chặt | Chỉ credential build/test cần thiết |
| **Zone C — Release packaging** | Protected commit và artifacts đã kiểm chứng | Runner chuyên trách | Quyền publish registry hạn chế |
| **Zone D — Staging** | Artifact được chấp nhận | Runner/deployment identity riêng | Staging-only permissions |
| **Zone E — Production** | Artifact release được ủy quyền | Runner/identity tách biệt | Quyền production tối thiểu và được giám sát |

Đây là mô hình **thiết kế**, không phải một cấu hình mà Bitbucket tự tạo.

### 2.2. Phân biệt ba dạng tin cậy

- **Trust của người gửi:** account/contributor được xác minh và có quyền gì?
- **Trust của mã:** diff/dependencies/scripts đã được review, test và scan chưa?
- **Trust của môi trường:** runner có secret, mạng, file và quyền nào?

Một nhân viên có Write access có thể vô tình đưa dependency nguy hiểm vào mã. **Quyền Git không làm mã chạy trong CI tự động trở nên an toàn.**

## 3. Mô hình đường đi của PR và nơi mã được thực thi

```text
Contributors / dependencies
         │
         ▼
  Source branch hoặc fork
         │
         ▼
  Pull request vào main
         │
         ├──────► Code review / branch policy / approvals
         │
         └──────► CI validation
                      │
          ┌───────────┴───────────────────┐
          ▼                               ▼
  Low-trust PR runner            High-trust internal runner
  - no prod credentials          - registry/deployment credentials
  - no private network           - private network
  - isolated workspace           - privileged tooling
          │                               ▲
          │                               │
          └──── chỉ sau khi đáp ứng policy ────┘
                         │
                         ▼
                  Protected branch
                         │
                         ▼
              Trusted build / package
                         │
                         ▼
                Approved deployment
```

Đường từ PR sang runner có quyền cao **không** nên được quyết định chỉ bằng tên branch hay label. Cần có tổ hợp branch protection, review, pipeline permissions, environment gates, IAM và kiểm soát runner.

### 3.1. Đừng xem “CI job xanh” là tín hiệu duy nhất

Một PR có thể:

- Thay unit test để test không còn kiểm tra điều kiện quan trọng.
- Bỏ một scanner trong YAML.
- Đổi package install script.
- Thêm đoạn build tải binary từ Internet.
- Tạo output giả để qua kiểm tra.
- Gây tác động lên runner rồi vẫn trả exit code `0`.

Vì vậy CI result phải đi cùng **review của diff, thay đổi CI config, artifact provenance và chính sách merge**.

## 4. Hai loại PR: cùng repo và từ fork

### 4.1. PR cùng repository

Ví dụ:

```text
Repository: commerce-team/payment-api
source branch: feature/new-checkout
target branch: main
```

Theo tài liệu **Pipeline start conditions**, `pipelines.pull-requests` được kích hoạt khi PR phù hợp được tạo/cập nhật. Bitbucket **merge nhánh đích vào nhánh làm việc để kiểm tra** trước khi chạy; nếu không merge được, pipeline dừng.

Mã từ source branch có thể thay đổi:

- `bitbucket-pipelines.yml`.
- `package.json`/lockfile.
- Script mà CI gọi.
- Dockerfile.
- Tệp test và cấu hình test.
- File artifact được CI xuất ra.

**Điểm quan trọng:** người có quyền push lên source branch có thể khiến pipeline chạy các thay đổi mới **trước khi nhánh đó được merge**. Không nên cấp những secrets/quyền đặc biệt cho tất cả PR chỉ vì PR thuộc cùng repository.

### 4.2. PR từ fork

Ví dụ:

```text
Fork: contributor/payment-api
Target: commerce-team/payment-api
```

Tài liệu `Pipeline start conditions` của Bitbucket Cloud nêu rõ:

> Pull requests from a forked repository don't trigger the pipeline.

Nghĩa là **`pull-requests` Pipelines ở repository đích không tự chạy vì PR bắt nguồn từ fork** theo hành vi được tài liệu hiện hành mô tả. Đây là một giới hạn/biện pháp mặc định, **không phải cam kết mã từ fork sẽ không bao giờ được thực thi**.

Mã fork vẫn có thể được chạy nếu:

- Người quản trị tự checkout code từ fork vào một workflow khác.
- Jenkins/Bamboo hoặc CI bên ngoài bật fork PR discovery.
- Một custom/manual/API workflow được cấu hình để build mã source.
- Người dùng sao chép patch và chạy trên máy/runner có quyền.
- Có cơ chế tự động hóa bổ sung của tổ chức hoặc sản phẩm trong tương lai.

Không thiết kế chính sách bảo mật dựa duy nhất vào “fork PR không tự trigger”.

### 4.3. Các thay đổi về cross-workspace forks

Atlassian đã công bố thay đổi đối với forks giữa các workspaces trong năm 2026. Vì quyền tạo PR và quan hệ fork có thể khác theo phạm vi workspace, trước khi áp dụng workflow cần kiểm tra **trạng thái sản phẩm hiện hành** và repository origin. Điểm bảo mật không đổi: **đánh giá mức tin cậy của source code, không dựa vào việc có hay không nút Fork.**

### 4.4. Bảng so sánh tình huống

| Trường hợp | PR pipeline tự động? | Rủi ro chính | Quyết định đề xuất |
| --- | --- | --- | --- |
| PR từ source branch cùng repo | Có thể chạy theo `pull-requests` | PR thay script/YAML và chạy bằng context CI | Chỉ CI ít quyền, no prod secrets |
| PR từ fork | Không tự trigger `pull-requests` theo tài liệu | External/manual jobs có thể fetch mã fork | Chỉ chạy trên isolated infrastructure |
| Push trực tiếp vào `main` | `branches.main` nếu cấu hình | Quyền push/bypass không được bảo vệ | Branch restrictions + review |
| Manual pipeline trên source branch | Theo quyền người trigger | Chạy YAML hoặc code chưa review | Không dùng quyền production |
| CI ngoài Bitbucket tự khám phá forks | Phụ thuộc Jenkins/Bamboo config | PR scripts có thể dùng CI credentials | Isolated PR jobs, no secrets |
| Release từ protected tag | Theo `tags`/custom pipeline | Tag hoặc artifact có thể bị thay nếu policy yếu | Protected source + immutable digest + IAM |

## 5. Phân biệt event, trigger và quyền thực thi

`bitbucket-pipelines.yml` có nhiều cách kích hoạt:

- `default`: chạy theo pushes khi không có rule chuyên biệt.
- `branches`: chạy khi push vào branch phù hợp.
- `pull-requests`: chạy theo PR source branch phù hợp.
- `tags`: chạy theo Git tags.
- `custom`: chạy theo thao tác manual, schedule, API hoặc orchestration được hỗ trợ.

**Trigger không phải authorization boundary.** Một pipeline `custom` vẫn có thể bị chạy bởi người được cấp quyền phù hợp, kể cả khi source branch chưa qua review; một `branches: main` vẫn cần branch permissions để tránh direct push bypass.

### 5.1. Cùng một commit có thể chạy nhiều pipelines

Atlassian nêu `pull-requests` chạy **ngoài** `branches`/`default` nếu các conditions cùng khớp. Ví dụ source branch được push khi PR đang mở có thể kích hoạt một branch build và một PR build.

Nếu branch/default pipeline chứa secret hoặc dùng trusted runner còn PR pipeline không có, phải kiểm tra **cả hai đường kích hoạt**. Không chỉ bảo vệ `pull-requests` rồi quên rằng `default` có thể chạy trên chính nhánh PR.

### 5.2. `[skip ci]` không phải dấu hiệu được phép merge

Commit message có thể chứa `[skip ci]` hoặc `[ci skip]` để bỏ qua trigger được hỗ trợ. Nếu CI checks bắt buộc trong merge policy, reviewer phải xác định build cho **commit mới nhất** thật sự đã chạy/đạt, không chấp nhận trạng thái xanh ở một commit trước đó.

### 5.3. Tập tin YAML có thể bị sửa trong PR

Điểm cần review:

```text
bitbucket-pipelines.yml
scripts/ci.sh
scripts/deploy.sh
Dockerfile
package.json
pnpm-lock.yaml
yarn.lock
gradle files
pom.xml
.github or other CI metadata
```

Những tệp này thường quyết định **lệnh nào sẽ chạy**, **chạy ở đâu** và **nhận credential nào**. Không xem thay đổi một dòng trong YAML là ít rủi ro hơn thay đổi hàng trăm dòng ứng dụng.

## 6. Phân tích bề mặt tấn công CI

| Đầu vào PR | Hành vi có thể bị ảnh hưởng | Nguy cơ nếu CI nhiều quyền | Phòng vệ |
| --- | --- | --- | --- |
| `bitbucket-pipelines.yml` | Chọn script/image/`runs-on`/`oidc` | Chuyển job sang runner/credential nhạy cảm | Review YAML, tách trust zones, permissions |
| `package.json` | `preinstall`/`postinstall`/test scripts | Script chạy với env secrets | No secrets in PR jobs, pinned deps |
| Dockerfile | `RUN` commands, base image | Lạm dụng privileged Docker host | Build ở môi trường cô lập, pin images |
| Shell scripts | Bất kỳ lệnh trong job | Ghi file host, gọi network | Limited user, isolated runner |
| Dependency lockfile | Versions/URLs/transitive deps | Supply-chain compromise | Lockfile review, registry policy |
| Test fixtures | Parser input/file processing | Resource exhaustion/exploits | Timeouts, memory limits |
| PR metadata | Branch name/PR title/comment | Injection khi CI nối vào shell/URLs | Quoting, validation, no `eval` |
| Build artifacts | Binary/report dùng ở step sau | Đầu độc release hoặc scanner | Provenance, checksum, re-build trusted |
| Cache | Thư mục dependencies/build layers | Thực thi code cache bị thay | Separate cache trust boundaries |
| Webhook payload | External event fields | Job trigger/trust confusion | Signature verification, allowlist |
| Runner labels | Chọn runner phù hợp | PR chạy trên host nội bộ | Không cho PR route vào trusted labels |

**Một script độc hại không nhất thiết có vẻ nguy hiểm trong diff:** nó có thể được gọi gián tiếp từ `npm test`, Maven plugin, Makefile hoặc công cụ khác.

## 7. Bí mật trong Pipelines: secured variables không là sandbox

Bitbucket Cloud hỗ trợ biến ở các cấp:

```text
Pipeline variable
      >
Deployment variable
      >
Repository variable
      >
Workspace variable
```

Theo tài liệu **Variables and secrets**, `Secured` giúp mã hóa/che giá trị trong UI/logs và masking một số dạng xuất hiện của secret. Nó **không ngăn một script đang chạy dùng credential được cấp**.

### 7.1. Điều có thể xảy ra nếu mã PR được cấp secret

```text
Unreviewed PR script
       │
       ▼
Pipeline process has API_TOKEN in environment
       │
       ├── Legitimate use: publish, download, deploy
       └── Unauthorized use: access resources beyond PR's purpose
```

Ngay cả khi log không hiển thị chuỗi token, chương trình vẫn có quyền thực hiện hành động mà token cho phép.

### 7.2. Ba sai lầm thường gặp

1. **“Biến được đánh dấu Secured nên PR không thể lấy.”** Sai: che log không đồng nghĩa cô lập khỏi script.
2. **“Không `echo` token trong YAML thì an toàn.”** Chưa đủ: mã trong dependency/script vẫn có thể sử dụng token.
3. **“Token chỉ tồn tại vài phút nên không rủi ro.”** Token ngắn hạn vẫn có thể gây hậu quả khi còn hiệu lực nếu quyền quá rộng.

### 7.3. Chính sách secret theo zone

| Zone | Credential được cấp |
| --- | --- |
| PR untrusted | Không có deployment/registry publish/cloud IAM secrets |
| Protected CI | Chỉ read-only artifacts hoặc test registry khi thật sự cần |
| Release build | Token publish có scope package/repository cụ thể |
| Staging | Staging-only service account / OIDC role |
| Production | Production-only identity với điều kiện approval và IAM chặt |

**Không đặt production credential trong workspace variable** nếu nó có thể được đưa vào nhiều jobs/repos không cần dùng. Dùng deployment-specific variables hoặc secret management được kiểm soát, và vẫn giới hạn luồng nào được vào deployment environment.

## 8. Dữ liệu có thể bị lộ không chỉ qua log

Các đường ra cần đánh giá:

- Outbound HTTP requests.
- Build artifacts và test reports.
- Cache upload và shared variables.
- Docker image layers, history và build args.
- Process environment hoặc file `.npmrc`, `.pypirc`, `.m2/settings.xml`.
- CI service/container logs.
- PR comments hoặc commit statuses được bot tạo.
- Package registry uploads hoặc external endpoints.
- Self-hosted machine disk, home directory, cloud metadata endpoints.

**Masking chỉ bảo vệ một phần nội dung log**, không kiểm soát mọi đường truyền dữ liệu. Phòng vệ hiệu quả nhất là **không cấp secret cho bước chưa đáng tin ngay từ đầu**, sau đó giảm quyền mạng và filesystem.

### 8.1. Secrets trong artifact

Một PR job tạo file test report có thể vô tình đưa `.env` hoặc cấu hình nhạy cảm vào pattern `artifacts: - ...`. Không upload toàn bộ thư mục dự án nếu có khả năng chứa tokens hoặc dữ liệu riêng tư.

Chỉ lưu những file cần dùng; dùng allowlist đường dẫn, kiểm tra contents, đặt retention phù hợp và loại bỏ secrets.

### 8.2. Secret scopes cần kiểm tra

- Workspace variables có thể ảnh hưởng nhiều repos.
- Repository variables ở repo PR có thể có phạm vi rộng hơn dự kiến.
- Deployment variables chỉ dành cho steps/stages gắn environment tương ứng.
- Pipeline variables có độ ưu tiên cao hơn các cấp khác; tránh để user runtime override đích triển khai mà không kiểm soát.
- OIDC token có thể được tạo nếu step được cấu hình và cloud trust policy cho phép; không coi đó là “không có secret” nếu role cho quyền mạnh.

## 9. Runner là ranh giới tin cậy quan trọng

Bitbucket Pipelines có hai mô hình thực thi chính:

- **Cloud-hosted runner:** Atlassian quản lý hạ tầng phù hợp với từng step.
- **Self-hosted runner:** tổ chức vận hành máy/VM/agent và chủ động cho jobs dùng tài nguyên đó.

Một self-hosted runner có thể có network tới Git nội bộ, database, registry hoặc Kubernetes. Nếu chạy PR code trên runner đó, PR có thể được thực thi **gần những tài sản nhạy cảm hơn** so với cloud-hosted CI không có private routes.

### 9.1. Bảng lựa chọn theo runner type

| Loại | Chạy step ở đâu? | Isolation | Chính sách cho PR untrusted |
| --- | --- | --- | --- |
| Cloud Linux Docker | Docker container trên hạ tầng Atlassian | Container, resource controls theo sản phẩm | Ưu tiên cho kiểm thử ít quyền |
| Self-hosted Linux Docker | Container trên Docker host tự quản | Một số cách ly container, host vẫn do tổ chức quản trị | Chỉ nếu runner tách biệt, no secrets/network |
| Self-hosted Linux Shell | Bash trực tiếp trên Linux host | Không tự tạo Docker container cho mỗi step | **Không dùng chung với host nhạy cảm** |
| Self-hosted Windows | PowerShell trực tiếp trên Windows host | Shell trên host | Máy chuyên dụng/VM cô lập nếu buộc dùng |
| Self-hosted macOS | Bash trực tiếp trên Mac host | Shell trên host | Host/VM chuyên dụng, không có signing keys nhạy cảm |
| Self-hosted ARM64 Linux Docker | Container trên ARM64 host | Phụ thuộc runner/runtime hỗ trợ | Chỉ khi architecture cần và cách ly đạt |

**Không kết luận Cloud-hosted là “an toàn tuyệt đối”.** Mã vẫn có network egress, có thể tải dependencies và sẽ dùng mọi credential được cấp cho step. Cloud-hosted chỉ giúp giảm tiếp xúc với hạ tầng nội bộ và trách nhiệm làm sạch host.

### 9.2. Không chạy mọi workload trên một máy

Một host vừa chạy PR lint jobs vừa chạy production signing/deployment có thể tích lũy files, processes hoặc credentials. Dù job không có token trực tiếp, network hoặc volume trên host có thể chứa khả năng truy cập không mong muốn.

**Tách runner theo ranh giới bảo mật, không chỉ theo ngôn ngữ build.**

## 10. Self-hosted Linux Shell, Windows và macOS: rủi ro tồn lưu

Atlassian nêu rõ các shell-based runners chạy scripts **trên host**, không có Docker isolation mặc định, và việc dọn build directory không loại bỏ mọi side effects.

Ví dụ side effects:

- Cài package ở system-wide path.
- Thay file user/home, PATH, shell profile.
- Tạo background process hoặc scheduled job.
- Thay đổi quyền file ngoài build directory.
- Thay service hoặc cấu hình toolchain.
- Tạo file chứa token hoặc generated credentials.
- Làm bẩn cache/home cho job tiếp theo.

### 10.1. Vì sao dọn working directory chưa đủ?

```text
Job A: unreviewed PR
      │
      ├── Build directory (runner tries to clean)
      └── System/user locations (may persist)
                         │
                         ▼
Job B: trusted release
      │
      └── May be affected by state left outside build directory
```

Đây là **rủi ro cross-job contamination**. Hãy dùng máy/VM hoặc tài khoản chuyên dụng và có cơ chế **tái tạo môi trường sạch** trước trusted release.

### 10.2. Phòng vệ cơ bản

- Không chạy PR chưa review trên shell runner có quyền production.
- Dùng tài khoản OS quyền tối thiểu; không admin/root nếu không cần.
- Dùng máy/VM cách ly về mạng và dữ liệu.
- Theo dõi host integrity, process/network activity.
- Giới hạn filesystem permissions và credential store.
- Không giữ SSH private keys hoặc signing keys trên shared runners.
- Cập nhật runner/OS/Git/Java/PowerShell/Xcode theo phiên bản hỗ trợ.
- Tái tạo host từ image đáng tin khi có dấu hiệu nhiễm bẩn.

### 10.3. Không coi PowerShell execution policy là sandbox

Windows runner có yêu cầu thực thi generated PowerShell scripts theo chính sách. Việc đặt `RemoteSigned` hoặc các lựa chọn khác chỉ ảnh hưởng cách PowerShell xác định script được chạy; nó **không thay thế sandbox, RBAC hoặc antivirus**. Không khuyến nghị tắt rộng execution policy chỉ để chạy PR chưa tin cậy.

## 11. Linux Docker self-hosted: cách ly có giới hạn

Linux Docker runner thường là lựa chọn tốt hơn shell host cho workloads cần toolchain/container. Tuy nhiên tổ chức vẫn quản lý Docker daemon và host.

### 11.1. Cảnh báo quan trọng

- Quyền điều khiển Docker socket thường rất mạnh đối với host.
- Privileged containers, host mounts hoặc Docker-in-Docker cần đánh giá rủi ro.
- Container có thể vẫn truy cập network nội bộ host.
- Image base/dependency chưa được kiểm chứng có thể thực thi code.
- Một runner dùng chung nhiều repositories có thể cho phép workloads khác trust level chạy trên cùng hạ tầng.

**Không tự động cho PR chạy Linux Docker runner chỉ vì nó có Docker.** Chỉ dùng khi host được đặt trong zone riêng, network egress được giới hạn, không có secret/volumes nhạy cảm và có kế hoạch cleanup.

### 11.2. Quy tắc Docker host đề xuất

| Khu vực | Phòng vệ |
| --- | --- |
| Docker daemon | Không mount socket vào untrusted containers; giới hạn user/permissions |
| Images | Pin digest khi khả thi, scan vulnerabilities, dùng nguồn đã duyệt |
| Network | Chặn private production subnets và metadata endpoints |
| Volumes | Không mount host secrets hoặc service config |
| Filesystem | Temporary working data, cleanup và disk quotas |
| Logs | Không ghi tokens hoặc raw credential configs |
| Runner agent | Patch thường xuyên, tách token đăng ký |
| Scheduling | Dành riêng runner cho trust zone và repository scope |

Cách ly Docker giúp giảm một phần rủi ro, không loại bỏ nguy cơ container escape hoặc misconfiguration.

## 12. Runner labels: công cụ lập lịch, không phải kiểm soát bảo mật

Step tự chọn self-hosted runner qua `runs-on`, ví dụ:

```yaml
- step:
    name: Internal build
    runs-on:
      - self.hosted
      - linux
      - ci.internal
    script:
      - echo "Run on internal Linux Docker runner"
```

Mọi nhãn yêu cầu phải khớp runner có sẵn. **Label `ci.internal` không phải authorization policy**; nó không xác minh code có được review hay không.

### 12.1. Một PR thay YAML có thể thay đường chạy

```text
PR author edits bitbucket-pipelines.yml
  │
  └── changes runs-on labels
             │
             ▼
  Scheduler may select a matching runner if allowed by scope/settings
```

Không dựa vào “developer hứa không thay labels”. Phòng vệ phải nằm **ngoài quyền tự sửa của PR**:

- Runner nhạy cảm chỉ đăng ký trong phạm vi repo/zone phù hợp.
- Repo cho untrusted PR không được quyền dùng runner có prod access.
- Network/IAM của host không cho PR chạm production.
- CI config/security-sensitive scripts được review.
- Production credentials chỉ cấp trong protected deployment workflow.

### 12.2. Repository runner và workspace runner

- **Repository runner:** sẵn cho repo được liên kết theo quyền và label.
- **Workspace runner:** có thể phục vụ nhiều repositories thuộc workspace theo cấu hình.

Workspace runner có network mạnh gây rủi ro lớn nếu nhiều repo có contributors khác nhau có thể điều phối jobs tới cùng host. Trước khi dùng chung, kiểm tra toàn bộ repo/branches có thể truy cập runner đó.

### 12.3. Ví dụ hai trust zones

```text
Runner group pr.sandbox
  - isolated network
  - no deployment token
  - low-privileged CI identity
  - temporary working environment

Runner group release.trusted
  - protected repo only
  - controlled registry access
  - deployment credentials bounded to environments
  - reviewed build configuration
```

Với PR chưa tin cậy, lựa chọn tốt nhất thường là **không thêm `runs-on` self-hosted** và dùng cloud-hosted step ít quyền.

## 13. Secrets với runner host: phân biệt ba chỗ lưu

| Vị trí | Ví dụ | Rủi ro |
| --- | --- | --- |
| Bitbucket secured variables | `STAGING_TOKEN` | Script ở step được cấp token có thể dùng |
| Runner host/OS user profile | `~/.ssh`, credential helper | State có thể tồn lưu/đọc bởi job |
| Cloud metadata / network service | Instance role, metadata credentials | Process có network có thể lấy quyền ngoài YAML |

Chỉ xóa secured variables khỏi PR job **không đủ** nếu runner host vẫn giữ token trong file hoặc instance identity có quyền cao.

### 13.1. Giới hạn access ngay tại cloud/registry

Ngay cả trusted runner bị xâm nhập cũng không nên có quyền toàn cloud account. Sử dụng:

- IAM role scoped tới resource/environment.
- Short-lived credentials nếu có thể.
- Registry token chỉ push đúng namespace/package.
- Network policies hạn chế target.
- Audit logs cho hành động nhạy cảm.
- Separate identities cho Test/Staging/Production.

### 13.2. Không dùng “secret có mặt hay không” làm kiểm tra duy nhất

Một pipeline PR không được phép lấy production token, nhưng vẫn có thể đọc dữ liệu nhạy cảm nếu host có thể truy cập unauthenticated internal services. Phải kiểm soát **network và identity của machine**, không chỉ environment variables.

## 14. Cấu hình YAML mẫu: PR kiểm thử ít quyền

Ví dụ sau giả định repository sandbox có `README.md`. `pull-requests` không gắn `deployment`, `runs-on`, `oidc` hay credentials:

```yaml
image: alpine:3.20

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR verification - low trust sandbox
          max-time: 10
          script:
            - echo "Review code from a pull request only"
            - echo "Commit $BITBUCKET_COMMIT"
            - test -f README.md
            - echo "No secrets, no deployment, no private runner"

  branches:
    main:
      - step:
          name: Protected-branch validation example
          max-time: 10
          script:
            - echo "Protected branch checks belong here"
            - test -f README.md

  custom:
    approved-release-simulation:
      - step:
          name: Verify protected release intent
          script:
            - echo "Review source and artifact before deployment"
      - step:
          name: Manual staging simulation
          trigger: manual
          deployment: staging
          script:
            - echo "Sandbox only; no real deployment"
```

**Điều kiện bắt buộc trước khi sao chép:**

1. `main` phải được bảo vệ bằng branch permissions/review policy.
2. Workspace/repository **không cấp secret nhạy cảm cho PR context**; YAML mẫu không tự vô hiệu hóa biến có sẵn.
3. Mọi PR job chỉ chạy trên environment thực sự ít quyền.
4. `staging` phải có deployment environment đúng tên nếu muốn chạy custom pipeline mô phỏng.
5. Manual trigger ở đây là bước sau một step tự động, không phải step đầu tiên.
6. Script chỉ dùng `echo`/`test`, không thực hiện deploy thật.
7. Nếu repo khác tên nhánh hoặc chưa có `README.md`, chỉnh theo sandbox.

### 14.1. Vì sao không có `runs-on` ở PR step?

Không có `runs-on` self-hosted, job sử dụng hạ tầng cloud-hosted thông thường theo cấu hình/entitlement. Điều này tránh chọn nhầm runner nội bộ, **nhưng chỉ an toàn nếu không cấp credential/khả năng truy cập nhạy cảm khác cho job**.

### 14.2. Vì sao không đặt `deployment: test` trên PR?

`deployment` có thể đưa deployment variables vào step tương ứng và ghi nhận activity trên Deployments dashboard. Nếu chỉ lint/unit test mã PR, nó không cần danh tính triển khai. Có thể sử dụng một test environment thật cho mã được kiểm soát, nhưng phải xây trust boundary riêng và tuyệt đối không nhầm với production.

### 14.3. PR từ fork có chạy YAML này không?

Theo tài liệu hiện hành, **không tự kích hoạt** Pipelines theo `pull-requests` cho PR từ fork. Nếu nhóm muốn kiểm thử mã fork bằng CI khác, dùng hạ tầng/trust zone ít quyền riêng thay vì cấp quyền của repository đích.

## 15. Ví dụ Node.js: mã kiểm thử có thể thực thi script của PR

Trong repository Node.js, một PR pipeline thực tế thường cần:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Untrusted PR - Node checks
          max-time: 15
          script:
            - npm ci
            - npm run lint --if-present
            - npm test --if-present
```

**Giả định:** repository có `package.json` và lockfile hợp lệ; `npm ci` cài dependencies, những scripts trong `package.json`/dependencies có thể được thực thi. Nếu không có test script, `--if-present` có thể khiến step xanh dù **không có test thật**.

### 15.1. Điều cần nhớ khi dùng `npm ci`

- `npm ci` dùng lockfile nhưng **không chứng minh package an toàn**.
- Package lifecycle scripts có thể chạy trong quá trình cài đặt.
- `npm test` thực thi script từ **source branch của PR**.
- Một dependency mới có thể chứa native binaries hoặc code chưa được đánh giá.
- `npm run lint --if-present` không bắt buộc repository có lint script.

**Giải pháp không phải chỉ đổi sang `npm ci --ignore-scripts`.** Tùy project, nó có thể làm build không đúng hoặc chỉ chặn lifecycle scripts của quá trình cài đặt, trong khi test/build script vẫn là mã PR. Biện pháp thực chất là **chạy trên sandbox không secret/không quyền nội bộ**.

### 15.2. Khi nào dùng `--ignore-scripts`?

Dùng trong job chuyên kiểm tra dependency metadata hoặc khi project tương thích với việc không chạy lifecycle scripts. Ví dụ:

```bash
npm ci --ignore-scripts
npm audit --omit=dev
```

Cần xác minh lockfile và package manager behavior, network egress và dữ liệu đầu ra. `npm audit` có thể gọi registry và không thay thế kiểm tra mã; một build không có tests vẫn chưa đủ để merge.

### 15.3. Với Maven/Gradle/Python cũng có nguy cơ

- Maven plugins và lifecycle goals có thể thực thi mã.
- Gradle scripts/plugins là code được thực thi.
- Python build backends và setup hooks có thể chạy khi build/install.
- Makefile, CMake và shell helper scripts cũng tương tự.

Đừng chỉ dựa vào việc dùng ngôn ngữ “ít rủi ro hơn”. Bảo vệ môi trường trước khi chạy project build tool.

## 16. Docker build và nguy cơ image/host

Một Dockerfile từ PR chứa `RUN` commands. Docker build có thể thực thi các lệnh này trong container build, kéo base image, packages và external scripts.

### 16.1. Lựa chọn an toàn hơn

- PR build trên hạ tầng cách ly, không có Docker socket/host volumes nhạy cảm.
- Không cấp registry publish token hoặc cloud deploy credential.
- Không dùng `--privileged` hay mount host secrets chỉ để build dễ hơn.
- Pin base image digest và kiểm tra scanner khi phù hợp.
- Xem xét BuildKit secrets chỉ ở trusted workflow với policy và không đưa vào artifact.
- Không đẩy PR image vào production registry namespace có write quyền chung.
- Dùng image tag/namespace tạm và cleanup đúng quy trình nếu PR cần image thử.

### 16.2. Phân biệt hai loại Docker

| Khái niệm | Vai trò | Nguy cơ |
| --- | --- | --- |
| Step chạy trong Docker container | Cách CI thực thi lệnh | Còn network/secrets; không sandbox tuyệt đối |
| Step dùng Docker daemon để build image | Có thể tạo containers/build contexts | Docker socket/privileges có thể tác động host |

Một Cloud Docker step vẫn có thể chạy nguy hiểm nếu được cấp quá nhiều credentials. Một self-hosted Docker step còn cần bảo vệ Docker daemon và host network.

## 17. Cache poisoning giữa PR và trusted build

**Cache** được thiết kế để tăng tốc độ, không phải nguồn dữ liệu được phép tin cậy vô điều kiện.

Ví dụ:

```text
PR job downloads dependencies
       │
       ▼
Cache contains build/compiled files
       │
       ▼
Trusted branch job restores same cache
       │
       ▼
Trusted job may consume unreviewed contents
```

Nếu cache writable bởi PR và được reuse bởi trusted release, tổ chức phải đánh giá rủi ro **cache poisoning**. Chi tiết chia sẻ cache phụ thuộc engine, cache key, repository/runner và runtime; đừng giả định mọi cache toàn cục hoặc luôn cách ly tuyệt đối.

### 17.1. Quy tắc cache

1. Không đưa tokens hoặc credential files vào cache path.
2. Không coi một thư mục cache đã phục hồi là output release đã kiểm chứng.
3. Dùng cache keys phụ thuộc lockfile/runtime, tách các môi trường khác trust level khi kiến trúc hỗ trợ.
4. Không cache binary/script có thể thực thi giữa PR và production workflows nếu không kiểm soát nguồn.
5. Cân nhắc bỏ cache ở PR khi khó bảo đảm tính toàn vẹn.
6. Thực hiện clean install/build ở trusted stage, kiểm tra integrity.
7. Không phụ thuộc cache để đảm bảo reproducibility; pin dependencies.
8. Rà bước clear/rotate cache khi nghi bị ảnh hưởng.

### 17.2. Không nhầm cache với artifact

| Cache | Artifact |
| --- | --- |
| Tăng tốc bằng dữ liệu có thể tái sử dụng | Chuyển output giữa steps |
| Có thể tồn tại qua builds tùy cấu hình | Thuộc pipeline run/retention tương ứng |
| Không nên được xem như nguồn chân lý | Có thể dùng cho workflow nhưng cần provenance |
| Có thể chứa compiled dependencies | Có thể chứa test report, binary, package |
| Không thay thế versioned registry | Không thay thế trusted release registry dài hạn |

Cả cache và artifact đều là **dữ liệu do một job tạo ra**; nếu job chưa tin cậy, output cũng chưa được tin cậy.

## 18. Artifact poisoning và luồng build-once-promote

Một lỗi nguy hiểm là coi artifact của PR chưa review là bản release production hợp lệ.

```text
PR build (untrusted)
     │
     ▼
Build output / artifact X
     │
     ├── Review code? (maybe later)
     │
     ▼
Publish/deploy X with trusted credentials  ← risky if X not verified
```

**Quy trình phù hợp hơn:**

```text
PR build (isolated, no secrets)
     │
     ▼
PR review + branch protections + merge checks
     │
     ▼
Protected main commit
     │
     ▼
Trusted build → immutable artifact digest D
     │
     ▼
Scan/attest/verify D
     │
     ▼
Deploy staging D → approved production D
```

### 18.1. Chỉ build một lần ở trust zone đủ cao

**Build once, promote same digest** phù hợp khi bản build được tạo từ protected source và pipeline đã được kiểm soát. Không đồng nghĩa có thể dùng bất kỳ PR artifact nào như artifact production.

### 18.2. Kiểm tra provenance

Với artifact release cần ghi:

- Git commit SHA.
- Repository/branch hoặc approved release ref.
- Pipeline run ID.
- Toolchain/image và dependency lockfile.
- Package/image digest.
- Scanner/test outcomes.
- Identity đã publish.
- Môi trường đã được phép triển khai.

Bản release từ artifact không có nguồn gốc rõ là rủi ro ngay cả khi PR tác giả đáng tin.

## 19. Branch permissions và merge checks là lớp kiểm soát quan trọng

Bitbucket Cloud cung cấp branch restrictions và merge checks theo gói/quyền.

### 19.1. Bảo vệ nhánh đích

Đối với `main` hoặc `release/*`:

- Hạn chế direct push hoặc ép thay đổi qua PR theo policy.
- Giới hạn ai được merge.
- Yêu cầu reviewer/approvals.
- Yêu cầu successful CI builds trên commit mới nhất.
- Xử lý unresolved tasks/security findings theo policy.
- Không cho bypass bằng cách đổi branch hoặc force push tùy tiện.
- Quản trị ai được chỉnh branch restrictions và CI settings.

### 19.2. Premium và khả năng enforcement

Một số merge checks có thể chỉ cảnh báo ở gói không hỗ trợ enforcement. **Bitbucket Cloud Premium** cung cấp các checks được enforce theo khả năng sản phẩm và cấu hình. Đừng coi UI hiển thị dấu cảnh báo là bảo đảm PR bị chặn.

### 19.3. CI xanh vẫn không đủ

Một PR độc hại có thể chỉnh test scripts để báo xanh. Reviewer vẫn phải kiểm tra:

- Diff trong `bitbucket-pipelines.yml`.
- Thay đổi `runs-on`, `deployment`, `oidc`, `image`, `services`, `caches`.
- Những lệnh `curl`, `wget`, download binary, package lifecycle hooks.
- Quyền repo và endpoint có thể truy cập.
- Artifact/data flows.
- Nguyên nhân test bị bỏ qua hoặc success giả.

Một merge policy tốt là **defense in depth**, không chỉ dùng một condition.

## 20. Deployment permissions: khóa môi trường, không chỉ đặt `manual`

Bitbucket Deployments hỗ trợ Test, Staging, Production. `deployment: production` giúp gắn environment, nhưng **không tự triển khai** hoặc bảo vệ permission theo tên.

### 20.1. `trigger: manual` có nghĩa gì?

Manual step yêu cầu người có Write repository chủ động bấm chạy theo workflow. Nó **không tự chứng minh** người đó đã được QA hoặc security phê duyệt.

### 20.2. Custom deployment permissions ở Premium

Atlassian mô tả custom deployment permissions chỉ dành cho **Bitbucket Cloud Premium**. Repository Admin có thể giới hạn users/groups hoặc theo branch/permission settings; automatic/scheduled deployments cũng có thể bị pause để chờ người được phép.

Với Production cần:

- Branch/source được cho phép theo policy.
- Người có quyền triển khai.
- Artifacts/digest đã được duyệt.
- Secret hoặc OIDC role chỉ cấp cho production step.
- IAM tại cloud provider không cho user/runner ngoài zone deploy.
- Kiểm tra health/rollback sau deploy.

**Không cấp production token cho repository-wide variable** nếu PR workflows có thể dùng nó, dù production step là manual.

## 21. OIDC: credential ngắn hạn vẫn có thể bị lạm dụng

Bitbucket Pipelines hỗ trợ **OpenID Connect (OIDC)** để bước chạy yêu cầu identity token khi được cấu hình. Điều này giúp giảm việc lưu long-lived cloud keys trong Bitbucket.

Ví dụ an toàn về mặt khai báo:

```yaml
pipelines:
  custom:
    inspect-trusted-oidc:
      - step:
          name: OIDC trust placeholder
          deployment: staging
          oidc: true
          script:
            - echo "No token is printed"
            - echo "No cloud role is assumed in this lab"
```

**Không coi `oidc: true` là tự có quyền**. Phải cấu hình trust policy ở resource server và giới hạn identity chính xác.

### 21.1. Những điều kiện cần ràng buộc

Tùy cloud/identity provider, policy nên xác minh:

- Issuer/Audience của Bitbucket workspace.
- Repository UUID.
- Deployment environment UUID nếu step là deployment.
- Branch/ref hoặc claim phù hợp nếu resource server cho phép.
- Role permissions và resource scope.
- Token lifetime, session/step context.

Atlassian có hướng dẫn `sub` OIDC chứa repository UUID, có thể chứa deployment environment UUID và step UUID. Nếu role chỉ kiểm tra **workspace issuer** mà không giới hạn repository/environment, PR chưa tin cậy có thể có đường xin quyền rộng nếu được cấp OIDC trong step phù hợp.

### 21.2. OIDC phải tách khỏi PR job

- PR validation: không khai báo `oidc: true` nếu không thực sự cần.
- Protected deployment: khai báo OIDC chỉ trong step được ủy quyền.
- Cloud trust policy không cho một repository hoặc environment lạ assume role.
- Không log `BITBUCKET_STEP_OIDC_TOKEN`.
- Không cho permission sửa cloud role trust rộng hơn cần thiết.

**OIDC giảm rủi ro lưu khóa dài hạn nhưng không thay thế ranh giới tin cậy của pipeline.**

## 22. `runs-on`, `deployment`, `oidc` và `script`: review cả bốn

Một PR thay đổi:

```yaml
runs-on:
  - self.hosted
  - linux
  - release.trusted
oidc: true
deployment: production
script:
  - echo "Example only"
```

**Sự xuất hiện của ba thuộc tính đầu là tín hiệu cần xem xét rất kỹ**, ngay cả khi script đang chỉ `echo`. Nếu job được chạy trong ngữ cảnh có quyền, việc review muộn có thể không ngăn được các tác động đã xảy ra.

### 22.1. Checklist review CI YAML

| Trường YAML | Câu hỏi |
| --- | --- |
| `pipelines.pull-requests` | PR nào được kích hoạt, có fork không? |
| `pipelines.default` | Có chạy trên mọi source branch ngoài PR không? |
| `pipelines.branches` | Rule nào dùng trusted credentials? |
| `runs-on` | Runner labels nào, host có mạng/secret gì? |
| `deployment` | Environment nào, variables/permissions gì? |
| `oidc` | Role nào có thể được assume? |
| `image` | Image nguồn nào, có pin digest không? |
| `services` | Dịch vụ/container nào có quyền rộng? |
| `caches` | Có chia cache giữa trust zones không? |
| `artifacts` | Đã hạn chế path và loại bỏ secrets chưa? |
| `script` | Tải/run code từ đâu, có lifecycle hooks không? |
| `trigger` | Auto/manual/API path đã được bảo vệ chưa? |

Đừng xem một thay đổi nhỏ trong YAML là “chỉ tối ưu CI”.

## 23. Mô hình release riêng khỏi PR validation

Mẫu tối giản dưới đây mô phỏng phát hành từ protected branch và không chứa lệnh triển khai thật.

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Protected source checks
          max-time: 15
          script:
            - echo "Run reviewed tests before release"
            - echo "Commit $BITBUCKET_COMMIT"

      - step:
          name: Publish release identity (simulation)
          script:
            - mkdir -p release
            - printf '%s\n' "$BITBUCKET_COMMIT" > release/commit.txt
          artifacts:
            - release/commit.txt

      - step:
          name: Staging deployment gate (simulation)
          deployment: staging
          trigger: manual
          oidc: true
          script:
            - test -f release/commit.txt
            - echo "No actual deployment"

      - step:
          name: Production deployment gate (simulation)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -f release/commit.txt
            - echo "No actual deployment"
```

**Chú ý:** Không nên bật `oidc: true` ngay cả trong sandbox thật nếu account đã cấu hình cloud trust role rộng; trong bài lab, có thể **bỏ hai dòng `oidc: true`** để bảo đảm không tạo OIDC token. Chúng được giữ ở ví dụ để cho thấy nơi OIDC *sẽ được cấu hình* trong kiến trúc release, không phải hướng dẫn tạo quyền.

**Yêu cầu thực tế:** protected `main`, deployment permissions/approval, IAM role restriction, release artifact digest và health checks phải được bổ sung. File `release/commit.txt` chỉ là commit identity, không chứng minh package đã được build đúng nguồn.

### 23.1. Có nên gắn self-hosted runner vào production step?

Nếu thật sự cần mạng nội bộ cho deployment, dùng `runs-on` chỉ với runner dành riêng cho Production, không chia sẻ với PR jobs. Tuy nhiên **runner label tự nó không là bảo vệ**. Hạ tầng và IAM phải ngăn CI chưa được duyệt sử dụng credential/resource production.

### 23.2. Giảm time-of-check to time-of-use

Có thể xảy ra:

```text
Reviewer approved commit A
Contributor pushes commit B
Build status A is green
Manual release starts from wrong ref
```

Trước khi promote, xác minh **đúng source SHA/digest mới nhất** và approval/checks áp dụng cho phiên bản được phát hành. Không chỉ kiểm tra tên branch mà bỏ qua phiên bản nội dung.

## 24. Webhook và external CI: Jenkins/Bamboo cũng phải cách ly PR

Nếu tổ chức dùng Jenkins hoặc Bamboo thay Pipelines (hoặc cùng lúc), Bitbucket webhook có thể kích hoạt external CI. Đây là một đường đưa mã PR lên môi trường khác.

### 24.1. Các lỗi thường gặp

- Multibranch Jenkins phát hiện PR từ fork và chạy Jenkinsfile của PR với credential có đặc quyền.
- Bamboo plan cho PR có thể dùng shared agent lưu credential của release plan.
- Webhook endpoint không xác minh nguồn hoặc bị spam, dẫn đến build bị kích hoạt ngoài ý muốn.
- CI tự clone fork code trên host có SSH key hoặc network production.
- Một bot báo `SUCCESSFUL` lên Bitbucket mà chưa chạy kiểm tra thực.

### 24.2. Phòng vệ

1. Xem rõ fork/PR discovery settings của Jenkins Branch Source/Bamboo.
2. Không cấp secrets cho build từ nguồn chưa được tin cậy.
3. Dùng agents/nodes riêng cho PR jobs.
4. Protect Jenkinsfile/Bamboo Specs, hạn chế quyền sửa trusted CI configuration.
5. Áp webhook signature verification và event allowlist nếu tích hợp hỗ trợ.
6. Dùng token chỉ có quyền đọc source và ghi status cần thiết.
7. Không cho PR job gọi production deploy hoặc publish registry production.
8. Đối chiếu commit SHA trong build với PR source HEAD.
9. Dùng status keys ổn định và merge checks trên last commit.
10. Rà network path từ external CI tới dịch vụ nội bộ.

**Không cho rằng vì Bitbucket Cloud không tự trigger fork PR Pipelines nên Jenkins/Bamboo cũng không thể chạy mã fork.** Hai hệ thống có trigger và trust model riêng.

## 25. Network segmentation cho self-hosted runner

Một runner trong mạng doanh nghiệp có thể tiếp cận dịch vụ mà hosted runner không thấy. Nếu đó là runner nhận PR code, nguy cơ tăng đáng kể.

### 25.1. Các vùng mạng gợi ý

```text
Internet / Bitbucket Cloud
          │
          ▼
   PR runner subnet
   - outbound to approved package registries
   - no route to prod cluster
   - no cloud instance metadata access
   - no internal customer DB
          │
          │   NO direct trust
          ▼
   CI/release subnet
   - reviewed source only
   - limited registry access
          │
          ▼
   Deployment subnet
   - scoped role to staging/production
   - approvals + audit
```

Đừng mở inbound tới runner host chỉ để nhận pipeline jobs nếu không cần; self-hosted runner agent có cơ chế liên lạc với Bitbucket Cloud. Webhook tới Jenkins/Bamboo là đường đi **khác**, cần quản trị riêng.

### 25.2. Hạn chế outbound egress

- Cho phép endpoints cần cho Bitbucket/registry theo docs và network policy.
- Chặn kết nối đến production subnets từ PR sandbox.
- Chặn cloud metadata endpoints khi không cần.
- Có DNS/proxy logs để điều tra.
- Giới hạn lưu lượng/network abuse.
- Không tắt TLS verification.
- Nếu cần tải dependency từ Internet, dùng proxy/repository mirror có controls.

Không dựa duy nhất vào danh sách IP tĩnh không được bảo trì; Atlassian có thể cập nhật ranges/endpoints.

## 26. Cấp quyền tối thiểu cho pipeline identity

### 26.1. Tách nhân sự khỏi service identity

Tài khoản developer có MFA nhưng service account được dùng trong CI cần quản trị riêng:

- Token chỉ read Git khi kiểm tra PR.
- Token chỉ publish package cho release job.
- Token chỉ update build statuses, không quản lý workspace.
- IAM role deploy chỉ dùng cho môi trường cần thiết.
- Rotation/expiry của tokens có owner rõ ràng.

### 26.2. Không dùng account admin cá nhân cho CI lâu dài

Nếu token cá nhân admin bị lộ, quyền có thể lan sang các repositories hoặc workspace rộng hơn nhu cầu CI. Dùng scoped API token hoặc cơ chế short-lived auth, kiểm tra quyền thực tế của actor, không chỉ token scopes.

### 26.3. Rà token trong môi trường có PR

Nếu CI cần `BITBUCKET_PACKAGES_TOKEN`, registry token hoặc SSH key, xác minh:

- Token scope chỉ tới đúng package/repo.
- Job có thể nhận token ở PR branch nào.
- Token có được gắn vào artifact, cache hay logs không.
- Có runner host credential “ngoài YAML” không.
- Service account có quyền viết vào nguồn của chính PR không.
- Khi mất token, có thể revoke và rotate nhanh không.

**Không cung cấp `write:repository:bitbucket` hoặc quyền publish package chỉ để chạy lint/unit tests.**

## 27. Chống lạm dụng tài nguyên và giới hạn tác động

PR chưa tin cậy có thể gây:

- CPU/RAM exhaustion.
- Disk fill bằng logs/artifacts.
- Network egress lớn.
- Tạo quá nhiều processes.
- Gọi dependency registry quá mức.
- Spam retries/parallel jobs.
- Giữ runner bận làm chậm release.

### 27.1. Biện pháp

- Đặt `max-time` phù hợp trong từng step.
- Giới hạn parallelism và số jobs theo policy.
- Quotas CPU/RAM/disk cho PR sandbox.
- Giới hạn kích thước artifacts và logs.
- Có network egress policy/rate-limit.
- Tách capacity PR và trusted release.
- Tự động dọn cache/artifacts theo retention.
- Theo dõi queue, failed runs, anomalous runtime.
- Không cho PR tự tăng step size hoặc chọn runner đặc quyền qua YAML mà không có boundary bên ngoài.

### 27.2. Không coi timeout là bảo mật đầy đủ

`max-time: 10` giảm thời gian một job chạy nhưng **không ngăn** hành vi dùng secret hoặc truy cập hạ tầng trong 10 phút đầu. Quotas/timeout chỉ là một lớp giảm blast radius.

## 28. Audit và khả năng điều tra

Để phát hiện vấn đề, ghi nhận ít nhất:

| Dữ liệu | Vì sao quan trọng |
| --- | --- |
| PR ID, source repo/branch | Định danh mã chưa được tin cậy |
| Commit SHA | Xác định đúng nội dung đã chạy |
| Pipeline run/step ID | Liên kết logs/artifacts |
| Runner ID, type, labels | Biết host nào thực thi |
| Trigger (push/PR/manual/API) | Xác định đường kích hoạt |
| CI config version | Biết YAML/script nào được dùng |
| Secrets/roles **theo tên quyền** | Đánh giá exposure mà không log secret |
| Network/destination logs | Phát hiện truy cập đáng ngờ |
| Artifacts/cache metadata | Xem output nào được tiêu thụ |
| PR review/merge history | Xác định policy có được tuân thủ |
| Deployment/change records | Biết có tác động sản xuất không |

Đừng lưu raw secrets hoặc OIDC tokens để “dễ điều tra”. Log chỉ cần metadata cần thiết và được phân quyền truy cập.

### 28.1. Nhìn vào build success và commit hiện tại

Một PR có commit mới cần build/check trên **last commit** theo policy. Nếu PR đã thay YAML hoặc scripts nhưng chỉ có status xanh từ commit trước, không xem đó là bằng chứng mới.

### 28.2. Khi runner status `UNHEALTHY`

Bitbucket glossary mô tả runner có trạng thái `UNHEALTHY` khi cleanup chưa thành công và cần can thiệp. Xem đây là **tín hiệu vận hành cần điều tra**, đặc biệt với Shell runner có thể tồn lưu state. Đừng chỉ restart runner rồi tiếp tục release mà không hiểu nguyên nhân.

## 29. Quy trình phản ứng khi nghi PR đã ảnh hưởng runner

Một sự cố có thể bắt đầu từ dấu hiệu nhẹ: CI bất thường, credential xuất hiện trong log, new outbound destination, file lạ trên host hoặc production access trái phép.

### 29.1. 10 bước đầu

1. **Dừng hoặc tạm vô hiệu hóa** pipeline/runner liên quan theo thẩm quyền; tránh tiếp tục chạy trusted jobs trên host nghi bị xâm nhập.
2. **Đánh dấu runner/quyền sử dụng** để không bị scheduler cấp thêm job.
3. Ghi nhận PR, commit SHA, pipeline ID, runner ID, thời điểm và trạng thái.
4. Bảo tồn logs/metadata an toàn, không công bố dữ liệu nhạy cảm.
5. Xác định tất cả credentials/roles/network resources mà runner có thể sử dụng.
6. Thu hồi/rotate token, key và sessions nghi bị lộ, kể cả credentials trên host/metadata.
7. Kiểm tra artifact/cache/registry đã được ghi hoặc sử dụng sau job.
8. Đối chiếu IAM/network/audit logs để xác định truy cập bất thường.
9. **Tái tạo runner từ nguồn đáng tin** khi có dấu hiệu compromise; không chỉ xóa working directory.
10. Rà runbook, merge policy, CI scripts, trust zones rồi mới phục hồi workload.

### 29.2. Vì sao thay token chưa đủ?

Nếu host bị xâm nhập nhưng vẫn giữ quyền network hoặc cloud instance identity, thay một token có thể không loại bỏ đường tấn công. Cần xử lý **root cause và mọi loại credential**, kiểm tra tác động đến registry/deployment/data và tránh cấp lại secrets cho host chưa sạch.

### 29.3. Không xóa bằng chứng trước khi điều tra

Nếu nghi compromise, không xóa ngay toàn bộ logs, build history hoặc artifact metadata mà chưa lưu evidence theo quy trình incident response. Cân nhắc pháp lý/compliance nếu dữ liệu khách hàng có thể bị ảnh hưởng.

## 30. Troubleshooting: từ PR đến runner và quyền

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| PR từ fork không tự chạy Pipelines | Hành vi mặc định của `pull-requests` | Source fork vs same-repo | Dùng quy trình review/CI sandbox riêng nếu cần |
| PR cùng repo chạy hai pipelines | Overlap `pull-requests` và `default`/`branches` | Trigger definitions | Tách checks/trust levels, tránh duplicates |
| PR pipeline nhận được production token | Workspace/repo variables hoặc OIDC/host credential quá rộng | Scope/runner/IAM | Thu hồi và thiết kế lại secret boundary |
| PR job chạy trên internal runner | YAML `runs-on`/runner scope cho phép | Runner labels và repository scope | Tách runner/zone, không dựa labels đơn lẻ |
| Linux Shell job để lại file lạ | Script đã sửa host ngoài workdir | Host integrity/logs | Quarantine/recreate host |
| Windows runner job làm thay đổi profile | Shell execution trên host | Windows account/files | Tách host và cleanup theo policy |
| Docker runner container truy cập host | Privileged/socket/volume/network config | Docker daemon/mounts | Loại quyền, cô lập host |
| Tests xanh dù không chạy | `--if-present` hoặc script bị thay | CI logs, package scripts | Enforce test suites và review |
| PR build dùng biến sai | Variable precedence/overrides | Pipeline/deployment/repo/workspace values | Tách scopes, tránh collisions |
| Build bị chặn vì thiếu OIDC | `oidc` chưa bật/role policy quá chặt | YAML/trust policy | Chỉ bật cho trusted step, sửa đúng policy |
| PR job không cần OIDC nhưng có token | YAML/CI config cho OIDC | `oidc` và IAM trust | Tắt quyền của PR, rà cloud logs |
| Cache sau PR làm trusted job khác thường | Cache poisoned/shared | Cache keys/provenance | Clear/segregate caches, clean rebuild |
| Production image không giống Staging | Rebuild/tag mutable | Digests/provenance | Promote immutable digest |
| PR mới có build status từ commit cũ | Latest SHA chưa kiểm tra | PR HEAD/build SHA | Rebuild theo commit hiện tại |
| Manual deploy từ branch chưa review | Manual trigger không phải review gate | Source ref/permissions | Chỉ protected branch + IAM |
| Premium deployment bị pause | Custom permissions | Environment allowlist | Authorized user xử lý |
| Repo không có required merge check | Plan/config mismatch | Repository settings | Xem enforcement và branch rules |
| Runner offline/busy | Không có runner khớp/thiếu capacity | `runs-on`, status, queue | Khắc phục hạ tầng, không đổi trust boundary |
| Fork code chạy trong Jenkins dù Pipelines không chạy | External PR discovery khác | Jenkins/Bamboo settings | Isolated agents và no secrets |
| Secret không hiển thị nhưng vẫn bị dùng | Secured masking chỉ ở logs | Runtime access path | Revoke/least privilege/sandbox |
| CI bị tăng chi phí bất thường | Job spam hoặc resource exhaustion | Pipeline triggers/usage | Rate-limit/quota/stop stale jobs |
| Token hết hạn làm trusted deploy fail | Rotation chưa được quản trị | Token expiry/audit | Rotate theo policy, không mở scope |
| PR script thêm outbound request lạ | Dependency/plugin/config change | Logs/network/proxy | Review, isolate, investigate |
| Runner status UNHEALTHY | Cleanup fail | Agent log/host state | Điều tra trước khi reuse |
| Build status xanh nhưng chưa merge được | Review/tasks/merge checks chưa đạt | PR policy | Đáp ứng policy, không bypass |

### 30.1. Trình tự debug không phá trust boundary

1. Xác định **source repo**: same-repo hay fork?
2. Xác định **trigger**: PR, push, default, custom hay external webhook?
3. Xem YAML/CI config **của đúng commit**.
4. Kiểm tra runner thực thi là cloud hay self-hosted; OS/labels/scope?
5. Ghi nhận variables/credentials **theo tên**, không in giá trị.
6. Kiểm tra mạng/host/volume/instance identity.
7. Kiểm tra build commands thực thi (kể cả dependencies lifecycle hooks).
8. Kiểm tra cache/artifact consumers.
9. Đối chiếu status trên **PR HEAD SHA**, branch permissions và merge checks.
10. Nếu nghi compromise, chuyển sang incident response; không chỉ retry build.

## 31. Bài thực hành phòng vệ an toàn

### Bài A — Phân loại trust zones

Cho năm job:

1. PR từ contributor ngoài repo cần unit tests.
2. PR cùng repo sửa `bitbucket-pipelines.yml`.
3. Build container image từ protected `main`.
4. Deploy Staging sau review.
5. Production deployment cần quyền IAM và approval.

Hãy chọn runner/permissions/secrets cho từng job. Đánh giá thêm nơi nào cần cache, artifact provenance và runtime audit.

### Bài B — Kiểm tra pipeline không secret

Trên **repository sandbox**:

1. Tạo file YAML từ mục 14.
2. Xác minh PR step **không** có `runs-on`, `deployment`, `oidc: true`.
3. Xác minh repo/workspace không có credential nhạy cảm cấp cho PR.
4. Tạo một PR từ branch cùng repo chứa thay đổi README không nguy hiểm.
5. Quan sát PR pipeline và logs.
6. Đối chiếu commit SHA, không chạy external deployment.
7. Sau đó xác minh `main` branch pipeline là luồng riêng.
8. Không thực hiện thử trích xuất secret hoặc network nội bộ.

### Bài C — Tình huống PR từ fork

Một contributor tạo PR từ fork, nhưng Bitbucket `pull-requests` không tự chạy.

Hãy trả lời:

- Đây có phải lỗi `bitbucket-pipelines.yml` không?
- Vì sao không nên tự bật external Jenkins job chạy trên trusted agent?
- Nếu muốn thử code fork, cần runner/credentials/network như thế nào?
- Khi build source branch fork, cần đối chiếu đúng SHA nào?
- Làm sao reviewer xem kết quả mà không cấp quyền merge/production?

### Bài D — Review YAML nguy cơ cao

Một PR thêm:

```yaml
runs-on:
  - self.hosted
  - linux
  - release.trusted
deployment: production
oidc: true
script:
  - echo "Run validation"
```

**Yêu cầu:** chỉ ra ít nhất năm câu hỏi bảo mật trước khi chạy. Không cần thực thi snippet. Hãy nêu vì sao việc script hiện chỉ `echo` không phải bằng chứng runner/identity đã an toàn.

### Bài E — Bảo vệ cache và artifact

Một PR build tạo dependency cache; sau merge, release job dùng lại cache và publish image.

Hãy:

1. Xác định liệu cache được chia sẻ qua trust boundary không.
2. Đề xuất clean install/rebuild từ protected commit.
3. Kiểm chứng lockfile và package integrity.
4. Xuất image digest, gắn source SHA và pipeline ID.
5. Không cho untrusted PR job publish trực tiếp image production.
6. Thiết kế retention/clear cache khi nghi bị đầu độc.

### Bài F — Runner Linux Shell có production network

Runner `linux.shell` nằm trong data center và chứa credentials trong HOME của service account. Một team muốn dùng nó chạy PR từ fork vì tests mất nhiều phút trên cloud.

Hãy thiết kế lại:

- Không dùng host đó cho PR.
- Dùng cloud-hosted hoặc isolated PR runner.
- Tách network/identity, bỏ credential host không cần thiết.
- Tái tạo runner từ image sạch trước trusted releases.
- Giới hạn resource use và log/audit.
- Chọn policy khi CI quá tải mà không phải mở quyền.

### Bài G — OIDC trust policy

Một cloud role đang cho phép mọi step từ workspace có thể assume role. Hãy trả lời:

- Vì sao `oidc: true` không tự an toàn?
- Repo UUID và deployment environment UUID có ý nghĩa gì?
- Vì sao phải tách role staging/production?
- Source PR code có thể truy cập role nào nếu trust quá rộng?
- Cần sửa IAM policy và deployment permissions ra sao?

### Bài H — Diễn tập xử lý sự cố trên giấy

Một PR build chạy trên runner có network nội bộ; sau build xuất hiện outbound connections bất thường và runner báo `UNHEALTHY`.

Hãy viết incident checklist với:

- Ngừng cấp job cho runner.
- Bảo toàn logs và IDs.
- Kiểm kê credentials/roles/network exposure.
- Revoke/rotate secrets nếu nghi bị lộ.
- Kiểm tra cache, artifacts và registry output.
- Tái tạo host từ nguồn đáng tin.
- Đối chiếu production activity.
- Kiểm tra policy trước khi đưa runner quay lại.

**Không tạo một PR cố tình đánh cắp secret để thử quy trình.** Dùng mock events/giả lập sự cố.

## 32. Câu hỏi tự đánh giá

1. Vì sao PR được xem là nguồn mã chưa tin cậy trước khi review?
2. PR cùng repo có thể sửa những phần nào ảnh hưởng CI?
3. Fork PR có tự kích hoạt `pipelines.pull-requests` theo tài liệu không?
4. Vì sao câu trả lời về fork không cho phép kết luận external CI luôn an toàn?
5. `pull-requests` và `default` có thể cùng chạy không?
6. `[skip ci]` có làm mã trở thành được review không?
7. Secured variable trong Bitbucket bảo vệ điều gì?
8. Secured masking có ngăn script sử dụng secret không?
9. Tại sao workspace variable chứa production token nguy hiểm với PR?
10. Deployment variables khác repository variables ở điểm nào?
11. Pipeline variable có thể override deployment variable không?
12. Phân biệt Cloud Linux Docker và self-hosted Linux Docker?
13. Vì sao Linux Shell/Windows/macOS runners rủi ro cross-job state?
14. `runs-on` labels có tự chặn unreviewed code không?
15. Vì sao không chia runner có prod network cho PR jobs?
16. Docker socket và privileged containers có rủi ro gì?
17. Container isolation có là sandbox tuyệt đối không?
18. Vì sao `npm ci` vẫn có thể chạy code từ dependency?
19. `--ignore-scripts` có đủ bảo vệ mọi loại PR jobs không?
20. Một `RUN` trong Dockerfile có thể làm gì trong build?
21. Cache poisoning là gì?
22. Vì sao cache không nên được xem là nguồn tin cậy của release?
23. Artifact poisoning khác cache poisoning thế nào?
24. Vì sao không deploy artifact từ PR chưa review?
25. Build once/promote same digest nên bắt đầu ở trust zone nào?
26. OIDC có loại bỏ mọi nguy cơ từ mã PR không?
27. Cloud trust policy nên kiểm tra những claims nào?
28. Vì sao branch restrictions phải đi cùng merge checks?
29. Manual deployment có tương đương review approval không?
30. Custom deployment permissions cần gói nào?
31. Khi PR thay pipeline YAML, các trường nào phải review kỹ?
32. Vì sao Git commit SHA khác với image digest?
33. Vì sao build xanh của commit cũ không đủ sau khi PR có commit mới?
34. Jenkins/Bamboo chạy mã fork khác gì với Bitbucket Pipelines trigger mặc định?
35. Nếu runner `UNHEALTHY`, việc restart ngay có đủ không?
36. Trong tình huống token bị lộ, thay password tài khoản có đủ không?
37. Vì sao cần log CI config version và runner identity?
38. Network egress policy có tác dụng gì cho PR runner?
39. Timeout job có ngăn mọi hành vi có hại không?
40. Những điều kiện nào phải đạt trước khi release production?

**Tiêu chí đạt:** Người học giải thích được khác biệt same-repo/fork PR; thiết kế một PR pipeline ít quyền, không dùng trusted runner/secrets; bảo vệ runner host, cache, artifact và OIDC; kết hợp branch/merge/deployment policies; viết được runbook xử lý khi CI có dấu hiệu bị xâm nhập.

## 33. Checklist đánh giá repository và runner

### Nhận nguồn không tin cậy

- [ ] Đã xác định PR same-repo hay fork.
- [ ] Đã kiểm tra trigger `pull-requests`, `default`, `branches`, custom và external CI.
- [ ] Đã hiểu fork PR không tự trigger Pipelines theo tài liệu hiện hành.
- [ ] Có review bắt buộc với CI YAML/scripts/dependency changes.
- [ ] Không dùng account/repo role làm bằng chứng tuyệt đối về code trust.

### Secrets và identities

- [ ] Không cấp production secret cho PR jobs.
- [ ] Workspace/repository variables được rà mức độ phơi lộ.
- [ ] Secured variables không bị nhầm với sandbox.
- [ ] Secrets không xuất hiện trong artifacts/caches/logs.
- [ ] API tokens có scopes tối thiểu và rotation.
- [ ] OIDC chỉ bật cho steps có yêu cầu; IAM trust giới hạn repo/environment.
- [ ] Không có instance identity ngoài YAML cho PR runner truy cập prod.
- [ ] Không chia sẻ signing keys với PR job.

### Runner

- [ ] PR jobs dùng Cloud-hosted hoặc runner cô lập.
- [ ] Self-hosted runner nhạy cảm không được PR route tới dù labels thay đổi.
- [ ] Shell/Windows/macOS runner chạy trực tiếp host được tính trong threat model.
- [ ] Docker socket/volumes/privileged mode bị giới hạn.
- [ ] Network của PR runner không truy cập production.
- [ ] Runner dùng OS account ít quyền và có cleanup/rebuild plan.
- [ ] Workspace runners được rà các repos được phép sử dụng.
- [ ] Có giám sát `UNHEALTHY`, queue, disk và outbound traffic.

### Quy trình phát hành

- [ ] `main`/release refs có branch restrictions và code review.
- [ ] Merge checks được enforce theo plan nếu cần.
- [ ] Build kiểm chứng trên commit mới nhất.
- [ ] Artifact release được xây dựng từ trusted source, có digest/provenance.
- [ ] Không sử dụng cache PR như artifact production tin cậy.
- [ ] Staging/production có permissions và IAM tách biệt.
- [ ] Manual gate không thay thế quyền người triển khai.
- [ ] Có health checks, rollback và incident runbook.

### Vận hành

- [ ] CI logs không in credentials.
- [ ] Trigger/runner/commit/run IDs được theo dõi.
- [ ] Có alert bất thường về token access hoặc network.
- [ ] Có khả năng disable runner nhanh khi nghi compromise.
- [ ] Có khả năng rotate toàn bộ credentials liên quan.
- [ ] Có phương án tạo lại runner từ nguồn đáng tin.
- [ ] Nhóm định kỳ kiểm tra dependency/base image và quyền.
- [ ] Đã diễn tập xử lý sự cố bằng scenario giả lập, không xâm nhập thật.

## 34. Tài liệu tham khảo chính thức

Các tài liệu sau ưu tiên **Atlassian Bitbucket Cloud**, không nhầm với Bitbucket Data Center/Server:

- [Pipeline start conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Variables and secrets — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Step options (`runs-on`, `oidc`, `trigger`, `max-time`) — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Configure bitbucket-pipelines.yml — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/)
- [Bitbucket Cloud Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Runners comparison — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Set up Linux Shell runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up Windows runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up macOS runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Configure a runner in YAML](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Custom deployment permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Set up and monitor deployments — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Use branch permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Cache dependencies — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Use artifacts in steps — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/)
- [Bitbucket Cloud Pipelines glossary](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-glossary/)
- [Fork a repository (2026 cross-workspace policy changes)](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Jenkins Bitbucket Branch Source plugin — user guide](https://github.com/jenkinsci/bitbucket-branch-source-plugin/blob/master/docs/USER_GUIDE.adoc)
- [Docker Engine security](https://docs.docker.com/engine/security/)

**Ghi nhớ:** **PR từ nguồn chưa được kiểm chứng là code chưa đáng tin, kể cả khi chỉ sửa test hoặc CI YAML**. Bitbucket Cloud không tự kích hoạt `pull-requests` Pipelines cho fork PR theo tài liệu hiện hành, nhưng same-repo PR và external CI vẫn có thể thực thi code trước review. Hãy chạy PR tests **không secret, ít quyền, cách ly hạ tầng/mạng**, không để `runs-on`, deployment variables hoặc OIDC mở đường đến trusted runners. Sau review và merge, mới build artifact có provenance từ protected commit, promote đúng digest qua các môi trường được phân quyền. Secured masking, Docker, manual trigger và runner labels đều cần được bổ sung bằng branch protections, IAM, audit và incident response.
