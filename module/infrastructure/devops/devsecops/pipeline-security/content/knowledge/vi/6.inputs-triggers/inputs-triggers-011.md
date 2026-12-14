# Giới hạn quyền của luồng kiểm thử đóng góp từ fork

## Vì sao pull request từ fork cần một ranh giới riêng

Một dự án có thể nhận đóng góp từ repository fork do người ngoài tổ chức kiểm soát. Để review thay đổi, CI thường checkout mã của pull request rồi chạy build, test, lint và scan. Những bước này thực thi script, dependency, build plugin và workflow do contributor có thể thay đổi. Mã được kiểm tra vì thế phải được xem là đầu vào không tin cậy cho đến khi được review và hợp nhất theo chính sách.

Rủi ro tăng mạnh nếu job kiểm thử có thể đọc secret, token ghi repository, credential cloud, signing key, cache phát hành hoặc mạng nội bộ. Một pull request độc hại có thể sửa test script, package lifecycle script hoặc workflow để lấy credential, sửa artifact, giả mạo kết quả hoặc tìm cách thoát khỏi runner. Việc contributor chỉ gửi mã qua pull request không làm cho mã đó trở nên an toàn.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, luồng kiểm thử đóng góp từ fork cần một miền thực thi riêng: xác minh sự kiện và repository, chạy mã ứng viên với quyền tối thiểu, không cấp secret nhạy cảm, dùng runner cô lập, kiểm soát network/cache/artifact và tách mọi thao tác có quyền ghi hoặc deploy sang một workflow tin cậy có điều kiện riêng. Mục tiêu là vẫn kiểm tra được đóng góp mà không trao cho mã chưa review quyền tác động đến repository gốc hoặc môi trường phát hành.

Sau bài học này, người đọc có thể:

- Phân biệt repository gốc, fork, head repository, base repository và commit được kiểm tra.
- Thiết kế workflow kiểm thử pull request với token read-only và không có secret.
- Nhận diện rủi ro của pull_request_target, workflow_run và các trigger có quyền cao.
- Ngăn mã từ fork truy cập credential, runner đặc quyền, cache phát hành và mạng nội bộ.
- Xử lý an toàn workflow file, shell input, artifact và kết quả từ pull request.
- Phân tách kiểm thử không tin cậy khỏi comment, label, merge, publish và deployment.
- Thiết lập kiểm thử, audit và quy trình xử lý khi phát hiện pull request tìm cách vượt ranh giới.

## 1. Hiểu đúng các thành phần của pull request từ fork

Một pull request từ fork có ít nhất hai repository:

- **Base repository:** repository đích nhận đóng góp, thường là repository chính thức của dự án.
- **Head repository:** repository nguồn chứa nhánh đóng góp, có thể thuộc tài khoản hoặc tổ chức khác.
- **Base branch:** nhánh đích mà pull request đề xuất hợp nhất vào.
- **Head branch:** nhánh trong fork chứa thay đổi.
- **Head SHA:** commit cụ thể do contributor gửi.
- **Base SHA:** commit của nhánh đích tại thời điểm tạo hoặc cập nhật pull request.
- **Merge ref/merge SHA:** trạng thái tích hợp mà nền tảng tạo để kiểm tra thay đổi cùng nhánh đích, nếu nền tảng hỗ trợ.

Không được suy luận quyền từ tên nhánh hoặc tên người gửi. Một fork có thể đặt tên nhánh là main, release hoặc production; tên đó không làm cho mã trở thành mã tin cậy. Hãy xác định repository ID/owner, head SHA, base repository và event type từ dữ liệu nền tảng.

### Luồng dữ liệu

```mermaid
flowchart LR
    A[Contributor controls fork] --> B[Pull request event]
    B --> C[Trusted CI control plane]
    C --> D[Validate repository, event and SHA]
    D --> E[Isolated untrusted runner]
    E --> F[Build and test candidate code]
    F --> G[Read-only result and report]
    H[Protected base branch] --> I[Trusted release workflow]
    I --> J[Approval and security gates]
    J --> K[Publish or deploy]
    G -. no credential handoff .-> I
```

CI control plane có trách nhiệm xác định job nào được chạy và runner nào được cấp. Runner kiểm thử thực thi mã ứng viên nhưng không được sở hữu quyền phát hành. Kết quả kiểm thử là bằng chứng để reviewer xem xét; nó không tự cấp quyền merge hoặc deploy.

## 2. Mô hình đe dọa của mã từ fork

Một pull request có thể thay đổi nhiều hơn source code. Contributor có thể chỉnh:

- Build script, test script và package lifecycle script.
- Dependency manifest, lockfile, Git submodule và URL tải binary.
- CI workflow, composite action và reusable workflow reference.
- Dockerfile, container entrypoint và build argument.
- Test fixture, plugin, compiler configuration và script bootstrap.
- File cấu hình khiến tool gửi dữ liệu ra ngoài hoặc đọc file nhạy cảm.
- Artifact path, report metadata và tên cache key.

Các đường tấn công thường gặp:

| Đường tấn công | Ví dụ | Tác động có thể xảy ra |
|---|---|---|
| Secret exfiltration | Script đọc biến môi trường hoặc file credential | Lộ token, registry credential hoặc cloud key |
| Token abuse | Job dùng token có quyền ghi | Sửa branch, tạo release hoặc thay đổi cấu hình |
| Runner persistence | Script tạo process nền, service hoặc file startup | Job sau bị can thiệp trên runner dùng lại |
| Cache poisoning | Ghi dữ liệu vào cache được job tin cậy dùng lại | Build tin cậy nhận dependency hoặc binary bị thay đổi |
| Artifact substitution | Tạo artifact/report giả hoặc tráo file | Reviewer hoặc workflow sau dùng nhầm output |
| Network pivot | Gọi metadata endpoint hoặc dịch vụ nội bộ | Truy cập tài nguyên ngoài phạm vi kiểm thử |
| Workflow manipulation | Sửa workflow để thêm bước tải/chạy mã | CI thực thi hành vi ngoài mục đích kiểm tra |
| Shell injection | Chèn tiêu đề/branch name vào command | Thực thi lệnh ngoài dự kiến |
| Resource abuse | Vòng lặp, fork bomb, tải dữ liệu lớn | Cạn CPU, memory, disk hoặc quota |

Đánh giá rủi ro phải tính đến quyền thực tế của runner. Nếu runner không có secret nhưng có quyền truy cập network nội bộ hoặc Docker socket, mã không tin cậy vẫn có thể tác động đến hệ thống khác. Nếu runner được gọi là ephemeral nhưng có credential cloud gắn ở cấp instance, mã vẫn có thể lấy credential trong thời gian job chạy.

## 3. Phân loại trust context trước khi chạy

Không phải mọi pull request đều có cùng mức tin cậy. Tuy nhiên, không nên dùng việc contributor là thành viên tổ chức như bằng chứng duy nhất để cấp quyền cao.

| Loại đóng góp | Cách xem xét | Quyền kiểm thử đề xuất |
|---|---|---|
| Fork công khai từ bên ngoài | Mã và workflow do bên ngoài kiểm soát | Runner cô lập, token read-only, không có secret |
| Fork thuộc tổ chức khác | Có quan hệ tổ chức nhưng owner vẫn kiểm soát repository nguồn | Xem như không tin cậy nếu chưa có quy trình xác minh riêng |
| Branch nội bộ từ contributor chưa có quyền review | Mã có thể chưa được kiểm tra; workflow có thể thay đổi | Chạy như workload không tin cậy |
| Branch nội bộ từ maintainer được phép | Có quyền repository cao hơn nhưng vẫn cần kiểm soát thay đổi | Theo permission và branch policy; không mặc định cấp production secret |
| Pull request đã được review và merge | Mã đã qua quy trình bảo vệ nhánh | Có thể chuyển sang build/release identity riêng sau merge |
| Workflow dispatch của release manager | Người gọi có thể được xác thực nhưng input vẫn cần kiểm tra | Quyền theo role, protected environment và approval |

Nguyên tắc an toàn là phân loại theo quyền kiểm soát đối với mã và workflow thực thi, không chỉ theo nơi repository được lưu. Một pull request từ branch nội bộ có thể nguy hiểm tương đương fork nếu contributor có thể sửa script được chạy trong job.

### Tách bốn quyết định

1. **Cho phép tạo CI run:** event và repository có hợp lệ không?
2. **Cho phép chạy mã ứng viên:** runner nào, quyền nào và network nào được cấp?
3. **Cho phép thay đổi repository:** ai có quyền comment, label, approve hoặc merge?
4. **Cho phép phát hành/triển khai:** source đã merge, artifact đã xác minh và approval đã đủ chưa?

Không gộp các quyết định này vào một token hoặc một workflow có quyền rộng.

## 4. Dùng trigger phù hợp cho kiểm thử pull request

Với GitHub Actions, workflow dùng event pull_request thường phù hợp cho kiểm thử mã pull request. Khi pull request đến từ fork công khai, nền tảng áp dụng các giới hạn bảo vệ như không cấp repository secrets cho workflow và cung cấp GITHUB_TOKEN với quyền read-only theo chính sách mặc định cho fork. Tổ chức vẫn cần khai báo permissions rõ ràng và kiểm tra cấu hình repository vì các mặc định có thể thay đổi theo policy.

Không suy rộng mặc định của fork công khai cho mọi pull request. Pull request từ branch trong cùng repository có thể chạy với quyền và secret được cấu hình cho repository; với fork riêng tư, tổ chức cũng có thể thay đổi chính sách cấp secret hoặc token cho workflow từ fork. Nếu contributor có thể sửa mã hoặc script được thực thi, hãy xem mã đó là không tin cậy và kiểm tra cài đặt Actions ở cả cấp organization lẫn repository trước khi bật luồng kiểm thử. Cấu hình bảo vệ phải được xác nhận bằng một lần chạy thử từ đúng loại fork và event dự kiến.

Ví dụ workflow kiểm thử tối thiểu:

```yaml
name: fork-pr-validation

on:
  pull_request:
    branches:
      - main

permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 20
    steps:
      - name: Checkout candidate
        uses: actions/checkout@<VERIFIED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./scripts/test.sh
```

Ví dụ này minh họa các điểm chính:

- Chỉ chạy khi có pull request vào nhánh được chỉ định.
- Workflow/job có quyền tối thiểu.
- Checkout dùng revision bất biến đã được xác minh.
- Credential được checkout action lưu lại trong Git config bị tắt.
- Test script được xem là mã không tin cậy và chạy trong runner phù hợp.
- Không truyền repository secret, token ghi, signing key hoặc deployment credential.

Trong triển khai thật, cần pin action bằng commit SHA đã review và thay placeholder bằng revision cụ thể. Nếu test cần dependency install script, hãy xem chúng là mã thực thi không tin cậy và giữ runner không có secret. Có thể dùng chế độ hạn chế install script nếu hệ sinh thái hỗ trợ và dự án vẫn kiểm thử đúng hành vi cần thiết.

### Khai báo quyền rõ ràng

Đặt permissions ở cấp workflow là rỗng hoặc tối thiểu, sau đó cấp riêng cho từng job. Chỉ cấp contents: read nếu checkout cần đọc source. Nếu job cần đọc metadata pull request, cân nhắc pull-requests: read. Không cấp contents: write, packages: write, actions: write, checks: write, id-token: write hoặc quyền quản trị cho job kiểm thử thông thường.

Không dựa vào quyền mặc định của tổ chức hoặc repository. Khi cấu hình thay đổi, workflow có thể nhận quyền rộng hơn dự kiến. Quyền tường minh giúp reviewer thấy job nào có thể truy cập API.

## 5. Vì sao pull_request_target nguy hiểm khi chạy mã từ fork

GitHub Actions có event pull_request_target dành cho thao tác cần chạy trong ngữ cảnh repository gốc, ví dụ xử lý metadata hoặc gắn nhãn pull request. Workflow của event này lấy định nghĩa từ nhánh mặc định của base repository và có thể nhận secret cùng GITHUB_TOKEN theo quyền được cấu hình. Điều đó hữu ích cho metadata automation, nhưng rất nguy hiểm nếu workflow checkout hoặc thực thi mã từ fork.

Mẫu rủi ro thường gọi là “pwn request”:

1. Contributor tạo pull request và sửa test script hoặc workflow.
2. Workflow privileged chạy do pull_request_target.
3. Workflow checkout head SHA hoặc tải script từ fork.
4. Job thực thi mã chưa review trong ngữ cảnh có secret hoặc token ghi.
5. Mã có thể đọc credential và dùng quyền repository gốc.

### Quy tắc sử dụng pull_request_target

- Chỉ dùng cho thao tác metadata cần ngữ cảnh base repository.
- Không checkout head repository hoặc head SHA trong job có quyền cao.
- Không chạy script, action, package install, build tool hoặc test từ pull request.
- Không tải và thực thi binary/artifact do pull request tạo.
- Không đưa title, body, branch name hoặc comment trực tiếp vào shell command.
- Cấp quyền API tối thiểu; nếu chỉ đọc metadata thì chỉ cấp quyền đọc.
- Giữ workflow và action được gọi ở revision tin cậy của base repository.
- Kiểm tra actor và trạng thái pull request bằng API/policy khi hành động cần quyền ghi.
- Nếu cần comment hoặc label, dùng job riêng với quyền hẹp và dữ liệu đã chuẩn hóa.

Một workflow pull_request_target có thể an toàn khi chỉ đọc metadata và thực hiện thao tác giới hạn. Nó trở nên nguy hiểm khi đưa mã hoặc dữ liệu không tin cậy vào ngữ cảnh có đặc quyền.

### Metadata không phải command

Tiêu đề, mô tả, tên branch và comment đều do người dùng kiểm soát. Không nội suy chúng trực tiếp vào chuỗi shell. Truyền dữ liệu qua biến môi trường và xử lý như input; xác thực độ dài, encoding và allowlist nếu có thao tác đặc biệt.

Ví dụ nguyên tắc an toàn:

```yaml
- name: Inspect pull request title
  env:
    PR_TITLE: validated_event_title
  shell: bash
  run: |
    printf '%s\n' "$PR_TITLE"
```

validated_event_title ở đây là placeholder cho giá trị đã được đưa vào environment theo cơ chế context mapping của nền tảng. Không thay placeholder bằng cách nối chuỗi event vào script shell. Nếu cần truyền giá trị qua output hoặc command line, dùng serialization an toàn và không tạo code từ dữ liệu đó.

## 6. Bảo vệ các trigger có đặc quyền khác

### workflow_run

GitHub Actions workflow_run có thể chạy sau một workflow khác và có thể được định nghĩa trong base repository với quyền/secret của repository đó. Đây là ranh giới đặc biệt: workflow trước có thể đã chạy mã không tin cậy, còn workflow sau có quyền cao hơn.

Nếu workflow_run cần đọc artifact của workflow trước:

- Xác minh workflow nguồn, event type, repository, branch, head SHA và conclusion.
- Xác minh run ID và artifact gắn với đúng lần chạy.
- Coi nội dung artifact là dữ liệu không tin cậy.
- Không thực thi script, binary hoặc package được tải từ artifact.
- Kiểm tra path, kích thước, file type và digest trước khi phân tích.
- Giải nén trong sandbox; chống path traversal, symlink và archive bomb.
- Không đưa nội dung artifact vào shell hoặc workflow expression.
- Không để artifact từ PR quyết định trực tiếp deployment, release hoặc permission.

Tốt nhất, giữ workflow_run ở vai trò tổng hợp metadata/report. Nếu cần đánh giá artifact, dùng scanner sandbox không có secret và trả kết quả qua kênh có định danh rõ.

### issue_comment và workflow_dispatch

Một comment như /retest hoặc lệnh thủ công có thể khởi chạy workflow. Không coi nội dung comment là lệnh shell. Kiểm tra actor, quyền trên repository, pull request liên quan, trạng thái PR và loại hành động được cho phép. Giới hạn input bằng schema và allowlist.

Nếu lệnh comment yêu cầu test lại, hãy kích hoạt workflow pull_request không có secret. Không dùng comment để biến một pull request không tin cậy thành workflow privileged. Nếu cần thao tác metadata như gắn label, dùng quyền riêng và không thực thi mã PR.

### Trigger từ workflow khác

Khi workflow A gọi workflow B hoặc API nội bộ, xác minh repository, workflow identity, run ID, SHA và event nguồn. Không truyền token rộng từ workflow có quyền cao cho workflow kiểm thử. Nếu downstream cần quyền riêng, cấp workload identity riêng sau khi kiểm tra policy.

## 7. Không cấp secret cho mã chưa review

Mã trong pull request có thể đọc mọi secret mà job được phép truy cập. Masking trong log không bảo vệ khỏi mã chủ động mã hóa hoặc gửi secret qua network.

Với kiểm thử từ fork:

- Không truyền repository/environment secret.
- Không cấp personal access token hoặc GitHub App token có quyền ghi.
- Không cấp registry publish token, signing key, cloud credential hoặc production connection.
- Không bật id-token: write cho job chạy mã không tin cậy.
- Không dùng secrets: inherit cho reusable workflow kiểm thử.
- Không đặt credential trong runner image, home directory hoặc service account.
- Không cho job đọc metadata service hoặc credential endpoint không cần thiết.
- Dùng mock service, test account và fixture giả nếu test cần xác thực.
- Nếu test bắt buộc cần một secret thật, tách khỏi PR workflow và yêu cầu quy trình phê duyệt/review riêng.

### Token của CI

GITHUB_TOKEN hoặc token tương đương nên chỉ có quyền đọc cần thiết. Không cấp quyền ghi chỉ để đăng comment, cập nhật status hoặc upload artifact nếu nền tảng đã có cơ chế riêng. Nếu phải thực hiện một thao tác ghi sau kiểm thử, tách thành job tin cậy không chạy mã PR và chỉ cấp quyền cho đúng API/resource.

Không tái sử dụng token từ runner vào artifact hoặc cache. Không xuất token thành output để job khác sử dụng. Mọi token phải có thời hạn và scope giới hạn; khi job kết thúc, không để credential còn hiệu lực trong runner dùng lại.

## 8. Tách runner không tin cậy khỏi runner phát hành

Runner là một phần của trust boundary. Một fork PR có thể cố ghi file, tạo process nền, sửa toolchain, truy cập socket hoặc thăm dò network.

### Runner kiểm thử

Ưu tiên runner hosted hoặc ephemeral được cấp cho một job, với:

- Instance mới hoặc môi trường bị hủy sau job.
- Không có secret hoặc credential production.
- Token read-only và scope repository tối thiểu.
- Không có quyền truy cập mạng nội bộ.
- Metadata endpoint bị chặn nếu job không cần.
- Không có Docker socket hoặc hostPath nhạy cảm.
- CPU, memory, disk, process và thời gian chạy có giới hạn.
- Workspace và temp riêng; cleanup/teardown được xác minh.
- Egress chỉ tới registry/proxy và dịch vụ kiểm thử được phép.

### Self-hosted runner

Không chạy mã từ fork trên persistent self-hosted runner có quyền truy cập tài nguyên nội bộ hoặc secret. Nếu có yêu cầu dùng self-hosted:

- Dùng pool riêng cho workload không tin cậy.
- Runner phải ephemeral, tốt nhất là VM riêng cho từng job.
- Tách network segment và không có route đến production.
- Giới hạn repository nào có thể sử dụng runner group.
- Không cấp host admin, cloud role hoặc registration token cho job.
- Hủy runner sau job và xác minh deregistration.
- Không chia sẻ local cache, workspace hoặc disk với runner phát hành.
- Cách ly và rebuild khi cleanup/integrity check thất bại.

Không coi label untrusted hoặc pr là biện pháp bảo vệ nếu repository không bị giới hạn quyền sử dụng pool. Quyền chọn runner group cần được enforce tại control plane.

## 9. Network egress và truy cập dịch vụ

Mã kiểm thử có thể dùng curl, package manager hoặc script tùy ý để gửi dữ liệu ra ngoài. Nếu runner có egress Internet không giới hạn, việc không cấp secret vẫn không loại bỏ nguy cơ rò rỉ source, test data hoặc token ngắn hạn.

Thiết kế network:

- Chặn inbound từ Internet.
- Chỉ cho phép truy cập CI control plane và các endpoint build cần thiết.
- Dùng package proxy được phê duyệt thay vì cho phép mọi registry.
- Chặn cloud metadata endpoint và private service network.
- Hạn chế truy cập artifact registry phát hành và secret manager.
- Kiểm soát DNS, proxy bypass và redirect đến host không được phép.
- Theo dõi kết nối mới, upload lớn và DNS bất thường.
- Dùng network policy riêng cho untrusted runner pool.

Nếu test cần gọi API bên ngoài, dùng mock server hoặc allowlist endpoint cụ thể. Không mở toàn bộ mạng nội bộ để test integration tiện hơn. Với integration test cần dịch vụ riêng, cấp môi trường test cô lập có dữ liệu giả và credential không có quyền production.

## 10. Bảo vệ cache khỏi đóng góp không tin cậy

Cache có thể là đường truyền giữa job. Một pull request có thể tạo dữ liệu cache mà workflow tin cậy vô tình sử dụng nếu cache scope, key hoặc runner local storage không được tách.

Rủi ro:

- Cache chứa binary/compiler output do PR tạo.
- Cache key không bao gồm lockfile hoặc toolchain version.
- Cache restore từ prefix rộng hoặc từ trust domain khác.
- Persistent runner dùng chung thư mục package cache.
- Job đặc quyền thực thi file được khôi phục từ cache mà không xác minh.
- Một workflow khác tin cache vì tên key trông giống cache chính thức.

Kiểm soát:

- Không cho PR fork ghi cache mà release/deploy workflow tiêu thụ.
- Tách cache theo repository, branch/trust class và toolchain.
- Dùng key có lockfile hash, OS/architecture và version công cụ.
- Không cache secret, token, credential hoặc private key.
- Chỉ cache dependency có thể tái tạo; xác minh hash trước khi thực thi.
- Với self-hosted runner, dùng cache store riêng hoặc hủy local cache sau job.
- Kiểm tra semantics cache của nền tảng; không giả định key prefix tự tạo ranh giới quyền.

Cache từ PR có thể hữu ích cho chính luồng PR, nhưng không được trở thành nguồn đầu vào tin cậy cho build phát hành chỉ vì cache hit.

## 11. Artifact và report từ fork là dữ liệu không tin cậy

Artifact do job kiểm thử tạo ra có thể chứa binary, script, HTML report, test result, coverage hoặc file nén. Workflow privileged không được thực thi artifact chỉ vì nó được upload bằng action chính thức.

Khi cần tiêu thụ artifact:

- Liên kết artifact với repository, workflow run ID, event type và head SHA.
- Xác minh tên, path, kích thước và digest.
- Chỉ nhận định dạng được phép; giới hạn số file và kích thước giải nén.
- Giải nén trong sandbox và ngăn path traversal/symlink escape.
- Render report theo cơ chế an toàn; không mở HTML/script chủ động trong ngữ cảnh có credential.
- Không chạy binary, shell script hoặc package từ artifact.
- Không dùng artifact PR làm input trực tiếp cho deploy hoặc signing.
- Ghi lại ai tạo artifact, runner nào, commit nào và job nào.

Nếu workflow cần dùng output của PR trong một job privileged, hãy chuyển output thành dữ liệu đã kiểm tra theo schema, không truyền executable. Dùng digest và provenance để xác minh nguồn; vẫn cần đánh giá nội dung và không trao quyền dựa trên metadata do artifact tự khai báo.

## 12. Bảo vệ workflow và thay đổi cấu hình CI

Contributor có thể sửa file workflow trong pull request. Điều này là một phần bình thường của review nhưng cũng có nghĩa pipeline có thể được thay đổi để cố truy cập quyền ngoài dự kiến.

Kiểm soát:

- Dùng CODEOWNERS cho thư mục workflow, script build, policy và runner config.
- Yêu cầu owner review thay đổi workflow nhạy cảm.
- Bảo vệ nhánh đích bằng required checks và review.
- Giới hạn ai có quyền bypass protection.
- Pin action/reusable workflow theo commit SHA.
- Không cho workflow PR thay đổi runner group hoặc environment production.
- Review permission diff, secret mapping, event trigger và network changes.
- Dùng workflow tin cậy từ base branch cho metadata automation.
- Kiểm tra thay đổi branch protection/ruleset và repository Actions settings.

Một workflow PR có thể tự khai báo permissions, nhưng quyền thực tế còn bị giới hạn bởi policy của repository/organization. Không dựa vào điều đó để bỏ qua review; kiểm tra cấu hình effective và thử nghiệm các đường cấp quyền.

## 13. Xử lý an toàn dữ liệu event và shell input

Payload pull request chứa nhiều trường do contributor kiểm soát: title, body, branch name, commit message, file path và comment. Các trường này có thể chứa ký tự điều khiển, chuỗi shell, Markdown/HTML hoặc nội dung lớn bất thường.

Không làm:

- Nối trực tiếp title/body/branch vào câu lệnh shell.
- Dùng eval, shell expansion hoặc template sinh script từ event data.
- Dùng tên branch làm path mà không chuẩn hóa và giới hạn root.
- Dùng comment làm lệnh tùy ý.
- Hiển thị HTML không sanitize trong dashboard nội bộ.
- Tải URL từ payload mà không kiểm tra host và redirect.

Nên:

- Truyền dữ liệu qua environment hoặc input có schema.
- Quote biến đúng theo shell và không ghép thành source code.
- Kiểm tra length, encoding, ký tự cho phép và giá trị hợp lệ.
- Dùng API/SDK thay cho lệnh shell khi có thể.
- Giới hạn quyền của process xử lý metadata.
- Ghi log giá trị đã lọc; không log token hoặc payload nhạy cảm.
- Dùng identifier ổn định như repository ID, PR number và SHA thay cho tên hiển thị khi có thể.

## 14. Reusable workflow và secret mapping

Reusable workflow có thể giúp chuẩn hóa kiểm thử PR. Nhưng caller/callee cần một hợp đồng rõ ràng về quyền và input.

- Workflow kiểm thử không nhận secret production.
- Không dùng secrets: inherit nếu workflow con chỉ cần một tập dữ liệu nhỏ.
- Cấp GITHUB_TOKEN permissions ở cấp job.
- Pin reusable workflow theo revision bất biến.
- Kiểm tra input không thể chọn runner đặc quyền, environment production hoặc URL tùy ý.
- Workflow con không được tự gọi dịch vụ phát hành với credential của caller.
- Nếu cần report/comment, dùng một workflow metadata riêng với quyền tối thiểu và không checkout/chạy mã PR.

Ví dụ reusable workflow kiểm thử:

```yaml
jobs:
  fork-tests:
    uses: company/ci-library/.github/workflows/pr-tests.yml@<VERIFIED_FULL_COMMIT_SHA>
    permissions:
      contents: read
```

Workflow được gọi phải khai báo rõ workflow_call inputs và không yêu cầu secret. Cần pin commit SHA đã review; placeholder ở ví dụ không phải revision có thể dùng trực tiếp.

## 15. Khi nào cần thao tác metadata có quyền ghi?

Một số dự án muốn bot tự gắn label, comment hướng dẫn hoặc yêu cầu reviewer. Đây là hành động có quyền ghi, nhưng không cần cùng job thực thi mã PR.

Tách thành hai luồng:

- **Luồng kiểm thử:** event pull_request, runner không tin cậy, token read-only, không secret, chỉ tạo check/test report.
- **Luồng metadata:** workflow tin cậy chạy từ base branch, không checkout/chạy mã PR, xác minh actor/event/PR state và chỉ có quyền ghi đúng loại metadata cần thiết.

Nếu phải cấp pull-requests: write để comment hoặc label, cấp trong job riêng, sau khi dữ liệu được kiểm tra. Không cấp contents: write hoặc actions: write nếu không cần. Không để job metadata tải artifact PR rồi chạy script bên trong.

### Kiểm tra actor

Actor có thể là contributor, bot hoặc maintainer. Nếu policy yêu cầu người có quyền repository thực hiện hành động, kiểm tra quyền qua API hoặc cơ chế authorization của nền tảng; không chỉ so sánh chuỗi username. Account có thể đổi tên hoặc bị chiếm, và event payload không phải là bằng chứng đầy đủ về quyền hiện tại.

## 16. Đường dẫn nguy hiểm: workflow_run và artifact của PR

Một pattern phổ biến là workflow kiểm thử pull request upload artifact, sau đó workflow_run tải artifact và thực hiện bước publish/comment. Cách này nguy hiểm nếu workflow_run có secret và coi artifact là đáng tin.

Ví dụ các sai lầm:

- Tải artifact theo tên chung mà không xác minh run ID.
- Dùng artifact từ workflow khác hoặc event khác.
- Giải nén archive với path traversal.
- Chạy script trong artifact để tạo release note.
- Dùng dữ liệu artifact để chọn environment hoặc credential.
- Gắn artifact vào release chỉ vì workflow trước kết thúc success.
- Không xác minh head SHA và base repository.

Nếu cần tạo report hoặc comment từ kết quả PR, workflow_run chỉ nên xử lý dữ liệu có schema, giới hạn kích thước và không thực thi nội dung. Tốt hơn là tạo report trong workflow PR rồi dùng API tin cậy đọc check result. Bất kỳ artifact nào đi qua ranh giới workflow đều cần xác minh nguồn và nội dung.

## 17. Quy trình review trước khi merge

Reviewer cần xem cả mã ứng dụng và thay đổi có thể ảnh hưởng CI:

- Workflow mới hoặc sửa trigger, permissions, runner labels và environment.
- Manifest/lockfile và script cài dependency.
- Dockerfile, container entrypoint, build script và test script.
- Action/reusable workflow reference và revision pin.
- Thay đổi network, URL tải binary hoặc registry.
- Artifact path, cache key và output được truyền giữa job.
- Các bước dùng secret hoặc yêu cầu OIDC token.
- Thay đổi CODEOWNERS, branch protection hoặc policy.
- Bất kỳ điều kiện nào khiến job bị skip hoặc check bắt buộc biến mất.

Pull request từ fork không được tự phê duyệt thay đổi workflow nhạy cảm. Yêu cầu CODEOWNER hoặc maintainer có trách nhiệm review; nếu thay đổi workflow làm thay đổi quyền, cần kiểm tra policy effective trước khi merge.

## 18. Ví dụ ma trận quyền cho luồng fork

Bảng sau là mẫu thiết kế, cần ánh xạ sang quyền thực tế của CI platform:

| Job | Mã được thực thi | Token/secret | Runner | Hành động được phép |
|---|---|---|---|---|
| Validate event | Workflow tin cậy từ base | Không cần secret; quyền đọc metadata nếu cần | Runner nhỏ, không có quyền deploy | Xác minh repository, event, SHA |
| Build/test PR | Source và script từ fork | Token đọc tối thiểu; không secret | Hosted/ephemeral untrusted pool | Build/test và tạo report |
| Scan artifact | Artifact PR được coi là dữ liệu không tin cậy | Không secret; không credential phát hành | Sandbox riêng, network hạn chế | Quét và tạo kết quả |
| Comment/label | Script tin cậy từ base | Token metadata write hẹp | Runner riêng hoặc job metadata | Comment/label theo policy |
| Release | Source đã merge và review | Workload identity/credential phát hành riêng | Runner release riêng | Publish artifact đã xác minh |
| Deploy | Artifact digest đã qua gate | OIDC role theo environment và approval | Runner deploy riêng | Deploy ứng dụng được chỉ định |

Không tái sử dụng cùng runner hoặc token cho build/test PR và release/deploy. Kết quả của PR là input cho quyết định review, không phải giấy phép phát hành.

## 19. Tình huống thực tế: pull request dùng pull_request_target để lấy secret

Giả sử repository có workflow pull_request_target nhằm tự động chạy kiểm tra. Workflow checkout head SHA của pull request rồi chạy test script. Một contributor sửa script để đọc environment variables và gửi dữ liệu ra ngoài.

**Tài sản bị đe dọa:** repository token, secret CI, registry credential, source nội bộ và quyền ghi của bot.

**Đường tấn công:** pull request được mở → pull_request_target chạy trong base context → workflow checkout mã fork → script không tin cậy được thực thi với quyền của job → credential có thể bị lấy và dùng để sửa repository hoặc phát hành.

**Dấu hiệu cần tìm:** workflow dùng pull_request_target cùng checkout head SHA; log có lệnh tải/chạy script từ fork; token permission rộng; network egress lạ; App/API audit có hành động không tương ứng với maintainer.

**Kiểm soát phòng ngừa:** dùng pull_request cho build/test; giữ pull_request_target cho metadata-only; không checkout hoặc thực thi mã PR trong job có secret; quyền token tối thiểu; runner cô lập; CODEOWNERS cho workflow; test negative để chứng minh fork không nhận credential.

**Ứng phó nếu đã xảy ra:** tắt workflow và dừng run liên quan; thu hồi token/secret có thể đã bị đọc; rà soát API audit, repository changes, release và artifact; xác định các PR/run bị ảnh hưởng; rebuild artifact trên runner sạch; sửa workflow và kiểm thử lại trước khi bật.

## 20. Kiểm thử bảo vệ fork trước khi áp dụng

Nên có test fixture hoặc repository sandbox để xác nhận các điều kiện deny.

Các test cần thực hiện:

1. Pull request từ fork không nhận repository/environment secret.
2. GITHUB_TOKEN chỉ có quyền read-only cần thiết.
3. Workflow không thể yêu cầu OIDC token hoặc cloud role production.
4. Job không thể truy cập self-hosted runner release/deploy.
5. Job không thể truy cập metadata endpoint và private network.
6. Job không thể ghi cache mà release workflow sử dụng.
7. Workflow không thể sửa branch protection hoặc repository settings.
8. pull_request_target metadata workflow không checkout hoặc chạy head code.
9. workflow_run không thực thi artifact từ pull request.
10. Title, branch name và comment chứa shell metacharacter không làm thay đổi lệnh.
11. Artifact path traversal, archive lớn và file type không hợp lệ bị từ chối.
12. Runner bị hủy hoặc làm sạch sau job và không nhận job tiếp theo.
13. PR sửa workflow để thêm quyền vẫn bị policy/review bảo vệ chặn trước merge.
14. Required check thất bại hoặc bị thiếu thì merge không được phép theo branch policy.

Test cần chứng minh kết quả thực tế: không có secret được cấp, không có credential được đổi, không có runner đặc quyền được chọn, không có artifact được thực thi và không có hành động ghi/deploy xảy ra. Chỉ thấy job màu xanh không đủ.

## 21. Giám sát và audit

Audit record nên liên kết:

base repository ID → head repository ID → pull request number → head/base SHA → event type → workflow/run ID → actor ID → runner ID/pool → token permissions → secret exposure policy → cache/artifact references → check conclusion → merge actor

Theo dõi:

- Pull request từ fork chạy trên runner không đúng trust class.
- Workflow fork có permissions hoặc secret mapping bất thường.
- pull_request_target checkout head SHA hoặc gọi script từ fork.
- workflow_run tải artifact từ run/event không đúng.
- Job yêu cầu id-token hoặc quyền ghi ngoài policy.
- Runner có kết nối đến metadata endpoint, private network hoặc host không allowlist.
- Cache được ghi bởi untrusted job và đọc bởi release workflow.
- Artifact PR được đưa vào release/deploy.
- Workflow file, runner group, CODEOWNERS hoặc branch protection thay đổi.
- Token hoặc credential được dùng sau khi job kết thúc.

Log cần được lưu ngoài quyền sửa của job không tin cậy. Không ghi token, secret hoặc toàn bộ environment. Ghi nhận permission set, principal, runner identity, run ID, SHA, policy version và kết quả quyết định.

## 22. Ứng phó khi phát hiện luồng fork vượt ranh giới

1. **Dừng run và cách ly runner:** ngăn job tiếp tục, chặn egress và giữ bằng chứng cần thiết.
2. **Thu hồi credential:** revoke token, App installation token, cloud session, registry credential hoặc secret có thể đã bị truy cập.
3. **Xác định phạm vi:** tìm pull request, workflow run, head SHA, runner ID, cache, artifact và service đã được truy cập.
4. **Kiểm tra repository:** xem branch, workflow, label, release, setting và permission có bị thay đổi không.
5. **Kiểm tra artifact:** quarantine output PR và artifact được tạo trong khoảng ảnh hưởng; xác minh digest/provenance.
6. **Rà soát downstream:** tìm workflow_run, release hoặc deployment đã tiêu thụ kết quả từ PR.
7. **Sửa policy:** tách trigger, runner, permission, cache và network; thêm negative tests.
8. **Khôi phục:** rebuild từ commit đã review trên runner sạch, cấp lại credential theo scope tối thiểu và bật workflow sau khi gate pass.
9. **Ghi nhận:** lưu incident ID, nguyên nhân, thời gian, consumer, credential xử lý và biện pháp ngăn tái diễn.

Nếu token có quyền ghi đã bị lộ, kiểm tra cả hành động đã thực hiện sau thời điểm lộ, không chỉ pull request ban đầu. Nếu runner persistent có thể bị xâm nhập, quarantine toàn bộ pool và điều tra mọi job dùng chung host.

## 23. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Kiểm kê trigger:** pull_request, pull_request_target, workflow_run, issue_comment, workflow_dispatch và workflow-to-workflow.
2. **Phân loại nguồn:** fork công khai, fork tổ chức, branch nội bộ và workflow đã review.
3. **Giới hạn token:** permissions rỗng hoặc read-only; không secret và không OIDC cho untrusted jobs.
4. **Tách runner:** hosted/ephemeral pool cho PR; runner riêng cho release và deploy.
5. **Giới hạn network:** chặn metadata/private network và chỉ allowlist dependency/test endpoints.
6. **Tách cache/artifact:** trust domain riêng, digest, schema và không thực thi output PR trong job privileged.
7. **Bảo vệ workflow:** CODEOWNERS, branch protection, pin action và review permission diff.
8. **Tách metadata automation:** workflow tin cậy, không checkout mã PR, quyền ghi hẹp.
9. **Thêm negative tests:** secret, token, runner, network, cache, artifact, shell input và trigger misuse.
10. **Diễn tập incident:** giả lập fork PR tìm cách lấy credential hoặc đưa artifact vào workflow privileged.

Đo hiệu quả bằng tỷ lệ PR fork chạy đúng runner class; số job untrusted có secret/permission ngoài policy; số cache/artifact cross-trust bị chặn; số workflow privileged checkout mã PR; và thời gian thu hồi credential khi phát hiện vi phạm.

## 24. Danh sách kiểm tra trước khi cho phép kiểm thử fork

- [ ] Base repository, head repository, owner, event type và commit SHA được xác định rõ.
- [ ] Mã từ fork được phân loại là không tin cậy cho đến khi review/merge.
- [ ] Build/test dùng pull_request hoặc trigger tương đương với quyền tối thiểu.
- [ ] Workflow permissions được khai báo rõ; GITHUB_TOKEN chỉ read-only cần thiết.
- [ ] Không có repository/environment secret, PAT, App write token, signing key hoặc production credential.
- [ ] Không cấp id-token hoặc cloud role cho job chạy mã không tin cậy.
- [ ] pull_request_target chỉ xử lý metadata và không checkout/chạy head code.
- [ ] workflow_run không thực thi artifact hoặc script từ workflow PR.
- [ ] issue_comment/workflow_dispatch input được xác minh và không chạy như shell command.
- [ ] Runner hosted/ephemeral, không chia sẻ host hoặc cache với release/deploy.
- [ ] Self-hosted runner group không cho fork PR truy cập pool đặc quyền.
- [ ] Network egress bị giới hạn; metadata endpoint và production network bị chặn.
- [ ] Cache được tách trust domain và không được PR ghi rồi release sử dụng.
- [ ] Artifact được xác minh run ID, SHA, digest, schema và không được thực thi trong privileged job.
- [ ] Workflow, build script, CODEOWNERS và runner config có review phù hợp.
- [ ] Action và reusable workflow được pin theo revision bất biến đã review.
- [ ] Metadata write được tách khỏi job thực thi mã PR.
- [ ] Có negative tests chứng minh secret, token, runner, network và cache không thể bị vượt ranh giới.
- [ ] Có audit record liên kết PR, SHA, run, runner, permission và artifact.
- [ ] Có playbook dừng run, quarantine runner, revoke credential và xác định artifact bị ảnh hưởng.

## Kết luận

Luồng kiểm thử từ fork phải cho phép mã đóng góp được build và test trong một miền quyền thấp. Pull request là đầu vào không tin cậy; workflow, runner, cache, artifact và event data đều cần được kiểm soát để mã chưa review không tiếp cận secret, token ghi, cloud identity, network nội bộ hoặc runner phát hành.

Dùng trigger kiểm thử phù hợp, quyền read-only, runner cô lập, egress hạn chế và cache/artifact tách biệt. Giữ các thao tác metadata có quyền ghi trong workflow tin cậy không thực thi mã PR; đặc biệt tránh checkout hoặc chạy mã fork trong pull_request_target hay workflow_run có quyền cao. Khi các ranh giới này được kiểm thử và kiểm toán, dự án có thể nhận đóng góp bên ngoài mà không biến CI thành đường nâng quyền vào repository gốc hoặc môi trường production.
