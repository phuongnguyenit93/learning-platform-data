# Kiểm tra cấu hình, thay đổi quyền và thay đổi điều kiện chạy

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cấu hình pipeline quyết định mã nào được chạy, chạy trong ngữ cảnh nào, job nào được cấp credential và artifact nào có thể đi tới bước phát hành. Một thay đổi nhỏ trong YAML có thể làm workflow chạy trên một loại sự kiện mới, cấp thêm quyền ghi cho token, bỏ qua security gate hoặc cho phép nhánh không được bảo vệ triển khai production. Vì vậy, cấu hình CI/CD phải được xem là mã có tác động bảo mật và cần được kiểm tra như source code.

Bài này tập trung vào ba nhóm thay đổi thường gặp:

- **Kiểm tra cấu hình:** xác minh cú pháp, schema, cấu trúc, tham chiếu, giá trị mặc định và sự phù hợp với chính sách bảo mật.
- **Thay đổi quyền:** đánh giá danh tính, token, secret, quyền truy cập tài nguyên và phạm vi của từng job trước và sau thay đổi.
- **Thay đổi điều kiện chạy:** đánh giá event, branch/tag, path filter, biểu thức `if`, dependency giữa job, approval và điều kiện triển khai.

Mục tiêu không chỉ là để workflow chạy thành công. Cần chứng minh workflow chỉ chạy trong những hoàn cảnh được phép, chỉ nhận quyền cần thiết và không thể bỏ qua bước kiểm soát khi cấu hình thay đổi.

## 1. Cấu hình pipeline là một phần của mặt phẳng điều khiển

Workflow thường chứa hoặc tham chiếu đến trigger, job, runner, action, script, secret, environment, quyền token và bước triển khai. Người có quyền sửa cấu hình có thể thay đổi đường đi của dữ liệu và quyền thực thi. Ví dụ, thêm một event trigger có thể làm workflow chạy từ pull request bên ngoài; thêm `id-token: write` có thể cho phép job yêu cầu danh tính liên kết với cloud; thay đổi một biểu thức `if` có thể bỏ qua bước xác minh artifact.

Vì vậy, cần quản lý cấu hình theo các nguyên tắc:

1. Cấu hình được lưu trong version control, có lịch sử thay đổi và review độc lập.
2. File workflow, script build/deploy, policy và file định nghĩa runner có owner rõ ràng.
3. Quyền mặc định thấp; quyền bổ sung được khai báo tại job cần dùng.
4. Điều kiện chạy được viết rõ ràng, dễ kiểm tra và có test cho cả trường hợp được phép lẫn bị từ chối.
5. Security gate được thực thi bằng cơ chế có thể kiểm chứng, không phụ thuộc vào tên job hoặc cam kết trong tài liệu.
6. Cấu hình được kiểm tra ở pull request và được xác minh lại trước khi đưa vào môi trường nhạy cảm.

```mermaid
flowchart TD
    A[Thay đổi workflow / policy] --> B[Review chủ sở hữu]
    B --> C[Kiểm tra cú pháp và schema]
    C --> D[Kiểm tra policy bảo mật]
    D --> E[Kiểm thử trigger và quyền]
    E --> F{Tất cả kiểm tra đạt?}
    F -->|Không| G[Chặn merge và xử lý lỗi]
    F -->|Có| H[Merge vào branch được bảo vệ]
    H --> I[Chạy pipeline theo điều kiện đã duyệt]
    I --> J[Security gate và xác minh artifact]
    J --> K[Approval / deploy có kiểm soát]
```

Sơ đồ mô tả vòng đời thay đổi cấu hình. Mỗi cổng cần tạo ra bằng chứng như kết quả lint, báo cáo policy, test case, review approval hoặc log của lần chạy. Chỉ có trạng thái “workflow xanh” chưa chứng minh rằng quyền và điều kiện chạy là an toàn.

## 2. Kiểm kê các thành phần cần kiểm tra

Trước khi viết policy, hãy xác định những file và tham số có thể làm thay đổi hành vi bảo mật. Danh sách phụ thuộc nền tảng, nhưng thường gồm:

| Thành phần | Thay đổi có thể ảnh hưởng | Câu hỏi cần kiểm tra |
|---|---|---|
| Trigger / event | Thời điểm và nguồn kích hoạt workflow | Ai có thể tạo event này? Có bao gồm fork hoặc tag không tin cậy không? |
| Branch, tag và path filter | Phạm vi source được đưa vào pipeline | Có thể chạy trên ref chưa bảo vệ? Có vô tình bỏ qua security check không? |
| Job condition (`if`) | Job nào được thực thi hoặc bỏ qua | Điều kiện có thể bị dữ liệu đầu vào điều khiển không? Có đường chạy thay thế không? |
| Job dependency (`needs`) | Thứ tự và điều kiện phụ thuộc | Deploy có thực sự phụ thuộc vào test, scan và provenance không? |
| `permissions` | Quyền token/API của workflow và job | Quyền mới có vượt quá nhu cầu? Quyền cấp ở workflow hay job? |
| Secret và environment | Credential nào được đưa vào job | Job/event/ref nào có thể truy cập? Secret có bị kế thừa không? |
| Runner và container | Mức cô lập và tài nguyên máy chạy | Runner có đặc quyền, mạng nội bộ, cache hoặc workspace dùng chung không? |
| Action và reusable workflow | Mã bên ngoài được thực thi | Tham chiếu có bất biến? Nguồn và quyền của action có đáng tin không? |
| Artifact và cache | Dữ liệu đi giữa các job | Có thể bị thay thế, đầu độc hoặc dùng nhầm giữa mức tin cậy không? |
| Environment và deploy | Quyền thay đổi hệ thống đích | Có approval, identity riêng và xác minh artifact không? |

Nên lưu danh mục workflow cùng chủ sở hữu, repository, trigger, runner pool, quyền, secret/environment, artifact đầu ra và mức độ quan trọng. Danh mục này giúp người review hiểu tác động của một thay đổi mà không phải suy luận từ một đoạn YAML riêng lẻ.

## 3. Kiểm tra cấu hình theo nhiều lớp

Không có một công cụ duy nhất có thể xác nhận toàn bộ tính an toàn của workflow. Kết hợp các lớp kiểm tra sau để phát hiện lỗi từ cú pháp đến hành vi.

### 3.1. Cú pháp và schema

Kiểm tra YAML có parse được, key có đúng tên và giá trị có đúng kiểu theo schema của nền tảng. Những lỗi như thụt lề sai, đặt `permissions` nhầm cấp, viết sai tên event hoặc dùng giá trị không hợp lệ có thể làm workflow không chạy hoặc có hành vi khác dự kiến.

Các bước cơ bản:

- Dùng YAML parser hoặc linter phù hợp để phát hiện lỗi cú pháp và cấu trúc.
- Dùng validator hiểu schema của nền tảng CI để kiểm tra event, job, step, permission, expression và reusable workflow.
- Kiểm tra các key bị lặp, trường không được hỗ trợ và giá trị mặc định có thể gây hiểu nhầm.
- Xác nhận file nằm trong đúng thư mục workflow hoặc vị trí cấu hình mà nền tảng nhận diện.
- Kiểm tra tham chiếu tới script, action, container image, reusable workflow và file policy có tồn tại, đúng đường dẫn và đúng phiên bản.

Với GitHub Actions, `actionlint` có thể kiểm tra cấu trúc workflow, biểu thức và một số lỗi phổ biến. Có thể kết hợp `yamllint` để kiểm tra quy ước YAML; tuy nhiên, YAML lint không thay thế validator hiểu ngữ nghĩa GitHub Actions. Với nền tảng khác, dùng validator và schema chính thức của nền tảng đó.

### 3.2. Ngữ nghĩa và giá trị mặc định

Một file hợp lệ về cú pháp vẫn có thể mở quyền quá rộng. Review phải xem cấu hình sau khi áp dụng các giá trị mặc định, kế thừa và override:

- Quyền token ở cấp workflow có thể được job kế thừa hoặc bị ghi đè ở cấp job.
- Secret có thể được truyền tường minh, kế thừa từ caller hoặc lấy từ environment.
- Điều kiện job có thể phụ thuộc event, ref, kết quả job trước hoặc trạng thái approval.
- `continue-on-error`, `always()`, `failure()`, `cancelled()` và các biểu thức điều khiển luồng có thể làm thay đổi cách security gate ảnh hưởng đến kết quả cuối.
- Một reusable workflow hoặc action có thể thực hiện thêm hành động mà file caller không thể hiện trực tiếp.

Đọc tài liệu nền tảng và kiểm tra quyền hiệu lực trong lần chạy thử. Không suy ra hành vi chỉ từ cách đặt tên job, comment hoặc ý định của người viết.

### 3.3. Kiểm tra bảo mật và policy-as-code

Policy-as-code chuyển các yêu cầu bảo mật thành quy tắc có thể chạy tự động. Ví dụ, policy có thể từ chối workflow nếu:

- Không khai báo quyền mặc định tối thiểu.
- Job được kích hoạt từ pull request không tin cậy nhưng có secret hoặc quyền ghi.
- Action hoặc container image quan trọng dùng tag có thể thay đổi thay vì tham chiếu bất biến.
- Job deploy không gắn environment được bảo vệ hoặc không phụ thuộc các security gate bắt buộc.
- Job có quyền `id-token: write` nhưng trust policy không ràng buộc repository, ref, workflow hoặc audience phù hợp.
- Một job không tin cậy chạy trên runner có quyền truy cập mạng nội bộ hoặc credential nhạy cảm.
- Artifact được triển khai mà không xác minh digest và provenance.

Policy cần có owner, phiên bản, lý do và quy trình ngoại lệ. Tránh tạo quy tắc chỉ dựa trên tên job như `security-scan` hoặc `deploy-prod`; tên có thể thay đổi mà không làm hành vi thực tế an toàn hơn. Hãy kiểm tra cấu trúc, quyền, dependency và điều kiện thực thi.

## 4. Kiểm tra thay đổi quyền

Quyền là một phần nhạy cảm nhất của cấu hình pipeline. Mỗi pull request thay đổi `permissions`, secret, environment, OIDC, service account hoặc runner cần có đánh giá riêng. Review nên so sánh quyền trước và sau thay đổi, đồng thời xác định job, event và tài nguyên được hưởng quyền mới.

### 4.1. Hiểu phạm vi quyền

Trong GitHub Actions, có thể đặt quyền ở cấp workflow và ghi đè ở cấp job. Khi khai báo `permissions`, các quyền không được liệt kê sẽ bị đặt về `none` theo quy tắc của nền tảng. Đây là cơ sở tốt để dùng allowlist quyền rõ ràng.

Một số quyền cần đặc biệt chú ý:

| Quyền | Khả năng đáng lưu ý | Câu hỏi review |
|---|---|---|
| `contents: write` | Ghi source, branch hoặc nội dung repository tùy API | Job có thực sự cần commit, tag hoặc sửa repository không? |
| `pull-requests: write` | Tạo/sửa comment, label hoặc thao tác pull request | Job có thể ghi nội dung do mã không tin cậy tạo ra không? |
| `packages: write` | Phát hành hoặc cập nhật package | Có giới hạn package/namespace và branch phát hành không? |
| `actions: write` | Quản lý một số tài nguyên hoặc lần chạy Actions | Vì sao job cần quyền quản lý workflow/run? |
| `id-token: write` | Yêu cầu OIDC token | Trust policy phía cloud có ràng buộc đúng identity và audience không? |
| `attestations: write` | Tạo attestation/provenance | Job có chỉ attestate artifact do chính build đáng tin tạo ra không? |
| `deployments: write` | Tạo/cập nhật deployment record | Quyền này có bị dùng thay cho quyền deploy thực tế quá rộng không? |
| `security-events: write` | Gửi kết quả security analysis | Chỉ job scan tin cậy nào cần gửi kết quả? |

Danh sách và ý nghĩa quyền phụ thuộc nền tảng, phiên bản và API. Hãy xác minh với tài liệu của hệ thống đang sử dụng; bảng trên là gợi ý review cho GitHub Actions, không phải ma trận quyền chung cho mọi CI.

### 4.2. Quy trình review permission diff

Khi một thay đổi thêm hoặc mở rộng quyền, người review cần xác định:

1. Quyền nào được thêm, tăng từ `read` lên `write`, hoặc chuyển từ job riêng lên workflow-wide?
2. Event nào có thể kích hoạt job đó: `pull_request`, `push`, tag, schedule, manual dispatch hay event từ repository khác?
3. Mã nào được thực thi khi quyền có hiệu lực: source của pull request, script trong branch tin cậy, action bên thứ ba hay reusable workflow?
4. Tài nguyên nào có thể truy cập và quyền có bị giới hạn theo repository, package, cloud project, namespace hoặc environment không?
5. Có thể thay quyền dài hạn bằng OIDC/workload identity hoặc token ngắn hạn không?
6. Bằng chứng nào chứng minh job thực sự cần quyền đó và không có cách hẹp hơn?
7. Quyền có được thu hồi khi job kết thúc, khi workflow thất bại hoặc khi owner thay đổi không?

Không phê duyệt quyền chỉ vì một bước build hiện tại đang lỗi. Trước hết xác định API hoặc tài nguyên cần thao tác, rồi cấp quyền nhỏ nhất ở job thực hiện thao tác đó. Nếu phải mở rộng tạm thời để điều tra, cần giới hạn thời gian, ghi nhận owner và có lịch thu hồi.

### 4.3. Ví dụ khai báo quyền tối thiểu

```yaml
name: verify-and-release

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

# Mặc định workflow chỉ đọc nội dung repository.
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test-and-scan.sh

  attest:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/build.sh
      - uses: actions/attest-build-provenance@<FULL_COMMIT_SHA>
        with:
          subject-path: dist/**

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: attest
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/verify-provenance.sh dist/
      - run: ./ci/deploy.sh dist/
```

Đây là khung minh họa, không phải workflow hoàn chỉnh để đưa thẳng vào production. Các action cần được pin bằng commit SHA đầy đủ đã xác minh; bước chuyển artifact giữa job cần được cấu hình rõ; `verify-provenance.sh` phải kiểm tra policy thực tế; environment `production` phải có protection rule và trust policy OIDC tương ứng. Ví dụ cho thấy quyền `id-token` và `attestations` chỉ được cấp ở job có nhiệm vụ liên quan.

### 4.4. Kiểm soát secret và identity cùng với permission

Quyền token và secret là hai mặt của cùng một ranh giới. Khi review permission diff, cần tìm thêm:

- Thay đổi `secrets: inherit`, tham số truyền secret hoặc biến môi trường.
- Thay đổi environment mà job tham chiếu, vì environment có thể cung cấp secret và protection rule.
- Thay đổi trust policy OIDC, audience hoặc subject claim ở cloud provider.
- Thay đổi service account, role, IAM binding, registry credential hoặc deploy key.
- Thay đổi runner pool có thể khiến job tiếp cận credential hoặc mạng nội bộ.

Masking log không thay thế giới hạn secret. Mã được chạy trong job có thể gửi secret ra ngoài qua network hoặc ghi vào artifact. Cách bảo vệ chính là không đưa secret vào job không cần nó, giới hạn quyền của secret và kiểm soát mã được thực thi khi secret hiện diện.

## 5. Kiểm tra thay đổi điều kiện chạy

Điều kiện chạy quyết định mã nào có thể đi tới một bước pipeline và trong ngữ cảnh nào. Một điều kiện sai có thể khiến job phát hành chạy trên pull request, làm scan bị bỏ qua hoặc cho phép deploy khi job xác minh chưa thành công.

### 5.1. Kiểm tra event và nguồn kích hoạt

Với mỗi event, hãy xác định actor, source ref, commit được checkout, quyền token và secret mà nền tảng cấp. Những event cùng tên có thể chạy trong ngữ cảnh bảo mật khác nhau.

Các câu hỏi cần đặt ra:

- Pull request có thể đến từ fork hoặc contributor chưa được tin cậy không?
- Workflow có nhận event từ repository khác, bot, release hoặc deployment event không?
- `workflow_dispatch` có cho phép người dùng tự chọn ref hoặc input ảnh hưởng tới deploy không?
- Scheduled workflow có chạy với quyền và source ref nào khi branch mặc định thay đổi?
- Event tag có kiểm tra tag được tạo bởi ai, có thể di chuyển hay không và tag trỏ tới commit nào không?
- Có event nào kích hoạt workflow đặc quyền rồi thực thi nội dung từ pull request hoặc branch không tin cậy không?

Với GitHub Actions, cần đặc biệt cẩn trọng khi dùng `pull_request_target`. Event này chạy trong ngữ cảnh của repository đích và có thể có quyền hoặc secret cao hơn `pull_request`. Không checkout rồi thực thi mã do pull request cung cấp trong job có quyền cao. Nếu cần kiểm tra pull request, dùng workflow read-only, runner phù hợp và không đưa secret vào job.

### 5.2. Kiểm tra branch, tag và path filter

Branch filter và tag filter cần khớp với quy tắc bảo vệ thực tế. Chỉ kiểm tra chuỗi tên branch là chưa đủ nếu người dùng có thể tạo ref cùng tên ở repository hoặc ngữ cảnh khác. Với job phát hành, nên kiểm tra event, repository và ref cụ thể, đồng thời bảo vệ branch/tag ở nền tảng quản lý source.

Path filter giúp giảm số lần chạy nhưng có thể tạo lỗ hổng vận hành nếu file quan trọng không nằm trong danh sách theo dõi. Ví dụ, thay đổi script build hoặc policy nhưng workflow scan không được kích hoạt vì path filter chỉ theo dõi thư mục `src/`.

Khi dùng path filter:

- Bao gồm workflow, script, dependency lockfile, Dockerfile, policy và cấu hình build có thể ảnh hưởng artifact.
- Xác định hành vi khi thay đổi nhiều path hoặc rename file.
- Kiểm tra giới hạn và cách nền tảng tính path filter, nhất là với pull request so với push.
- Bảo đảm security check bắt buộc vẫn có trạng thái kết quả rõ ràng. Một workflow bị bỏ qua do filter có thể khiến required check ở trạng thái pending hoặc tạo hiểu nhầm rằng đã kiểm tra.
- Có thể tách workflow nhanh theo path khỏi workflow security nền tảng luôn chạy, tùy yêu cầu của dự án.

### 5.3. Kiểm tra biểu thức `if`

Biểu thức điều kiện nên đơn giản, có thể đọc và được test. Cần chú ý:

- Điều kiện phải nêu rõ event và ref khi job có quyền phát hành hoặc deploy.
- Không dùng một biểu thức `if` như cơ chế duy nhất để bảo vệ secret hoặc production. Hệ thống đích vẫn phải từ chối danh tính không hợp lệ.
- Kiểm tra hành vi khi job trước bị skip, fail hoặc cancelled. `needs` và các hàm trạng thái có thể ảnh hưởng đến việc job sau có chạy hay không.
- Dùng ngoặc để thể hiện rõ ưu tiên `&&` và `||`; tránh điều kiện dài có nhiều nhánh khó review.
- Không ghép dữ liệu do người dùng kiểm soát trực tiếp vào shell command. Expression interpolation có thể tạo command injection nếu dữ liệu được chèn vào script không an toàn.
- Kiểm tra các điều kiện phủ định. Điều kiện kiểu “không phải pull request” có thể vô tình cho phép mọi event còn lại, kể cả event không dự kiến.

Ví dụ điều kiện chặt hơn cho job chỉ được chạy khi push vào branch `main`:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

Điều kiện này chỉ kiểm tra event và ref. Nó không chứng minh branch đã được bảo vệ, artifact đáng tin hoặc người thực hiện có quyền phê duyệt. Các kiểm soát đó cần được cấu hình riêng và xác minh ở các lớp tương ứng.

### 5.4. Kiểm tra dependency và trạng thái security gate

Job triển khai cần phụ thuộc rõ ràng vào các bước kiểm tra bắt buộc. Hãy xác định:

- Test, scan, policy check và provenance job có nằm trong dependency chain của deploy không?
- Có đường chạy nào bỏ qua job bắt buộc thông qua `if`, `continue-on-error`, `always()` hoặc workflow khác không?
- Nếu scan bị lỗi, không chạy được hoặc trả kết quả không xác định, pipeline có fail closed theo chính sách không?
- Security gate có kiểm tra kết quả thực tế và mức độ nghiêm trọng, hay chỉ kiểm tra job đã kết thúc?
- Approval có gắn với đúng commit, digest artifact, môi trường và lần chạy không?

Không dùng `always()` một cách tùy tiện cho job deploy. Hàm này có thể khiến job chạy sau khi dependency thất bại hoặc bị hủy, nếu biểu thức không kiểm tra trạng thái phù hợp. Nếu cần chạy bước thu thập log hoặc cleanup bất kể kết quả, tách nó khỏi job phát hành và không cấp quyền deploy.

## 6. Kiểm thử điều kiện và quyền bằng ma trận

Review bằng mắt không đủ để xác nhận biểu thức phức tạp. Tạo ma trận test đại diện cho cả trường hợp được phép và bị từ chối. Mỗi test cần xác định event, ref, actor, quyền, secret, runner và kết quả mong đợi.

| Tình huống | Job kiểm tra | Job build/attest | Job deploy production |
|---|---|---|---|
| Pull request từ fork | Chạy với quyền đọc, không secret | Không chạy | Không chạy |
| Pull request nội bộ | Chạy với quyền tối thiểu | Không phát hành | Không chạy |
| Push lên branch feature | Chạy theo policy | Không tạo release artifact | Không chạy |
| Push lên `main` đã bảo vệ | Chạy test/scan | Build và attest theo policy | Chờ gate và approval |
| Tag phát hành hợp lệ | Kiểm tra commit/tag | Build hoặc xác minh artifact theo release policy | Chỉ deploy nếu tag và provenance hợp lệ |
| Manual dispatch trên ref không được phép | Có thể bị từ chối hoặc chỉ chạy kiểm tra | Không cấp quyền phát hành | Không chạy |
| Event không nằm trong allowlist | Không chạy job nhạy cảm | Không chạy | Không chạy |
| Artifact sai digest hoặc provenance | Kiểm tra phát hiện lỗi | Bị chặn | Bị chặn |
| Token OIDC sai audience hoặc repository | Không ảnh hưởng job đọc | Không lấy được identity nhạy cảm | Hệ thống đích từ chối |

Ngoài ma trận trên, nên test tình huống job trước bị skip, fail hoặc cancelled; người chạy không có quyền approval; path filter bỏ qua file workflow; và một thay đổi chỉ sửa script build hoặc policy. Kết quả cần được lưu như bằng chứng cho pull request.

### Kiểm thử thay đổi quyền

- So sánh token scope hoặc permission set trước/sau khi sửa.
- Chạy job thử trong repository sandbox với credential giả lập hoặc tài nguyên không nhạy cảm.
- Thử gọi API mà job không được phép dùng và xác nhận hệ thống trả về từ chối.
- Kiểm tra OIDC claim thực tế, audience, issuer, subject và thời hạn token; thử token từ repository/ref không được phép.
- Xác nhận job không nhận secret khi chạy từ event không tin cậy.

### Kiểm thử thay đổi điều kiện

- Tạo test event/ref cho từng nhánh logic của `if`.
- Xác minh job deploy không chạy khi bất kỳ gate bắt buộc nào fail hoặc bị skip.
- Kiểm tra tag giả, branch tương tự tên, repository khác và event không mong đợi.
- Thử path filter bằng thay đổi file source, workflow, script, dependency và policy.
- Xác nhận điều kiện không thể bị điều khiển qua title, body, branch name hoặc input tùy ý để thực thi shell command.

## 7. Ví dụ kiểm tra cấu hình trong pull request

Một quy trình review có thể chạy các kiểm tra theo thứ tự sau:

```yaml
name: workflow-policy-check

on:
  pull_request:
    paths:
      - '.github/workflows/**'
      - 'ci/**'
      - 'policy/**'
      - 'Dockerfile*'
      - '*lock*'

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Validate workflow syntax
        run: actionlint
      - name: Validate YAML style
        run: yamllint .github/workflows
      - name: Check pipeline security policy
        run: ./ci/check-pipeline-policy.sh
      - name: Test workflow conditions
        run: ./ci/test-workflow-conditions.sh
```

Ví dụ chỉ minh họa cấu trúc. Các công cụ cần được cài đặt hoặc cung cấp trong runner theo phiên bản đã khóa. Nếu workflow này chỉ chạy khi một số path thay đổi, cần có workflow hoặc required check khác bảo đảm thay đổi policy quan trọng không bị bỏ lọt. Pull request từ fork vẫn phải chạy trên runner cô lập, không có secret và không có quyền ghi.

Script `check-pipeline-policy.sh` nên kiểm tra cấu trúc và thuộc tính có ý nghĩa bảo mật, chẳng hạn permission scope, event, action pinning, runner labels, secret inheritance, job dependencies và environment. Script không nên chỉ tìm chuỗi từ khóa đơn giản; parser hiểu YAML và schema sẽ giảm false positive/negative.

## 8. Review thay đổi theo mức độ rủi ro

Không phải mọi thay đổi workflow đều có tác động như nhau. Có thể phân loại thay đổi để yêu cầu mức review phù hợp.

| Mức | Ví dụ | Review và kiểm chứng nên có |
|---|---|---|
| Thấp | Đổi tên job, sửa comment, điều chỉnh log không chứa dữ liệu nhạy cảm | Review thông thường và lint |
| Trung bình | Thêm bước test, đổi dependency, thay path filter, đổi runner image | Owner review, lint, scan và test trigger liên quan |
| Cao | Thêm event, đổi `if`, sửa `needs`, thêm secret, đổi runner pool, sửa reusable workflow | Security/Platform owner review, permission diff, ma trận trigger và kiểm thử sandbox |
| Rất cao | Tăng quyền ghi, thêm `id-token: write`, đổi trust policy, bỏ security gate, thay điều kiện deploy production | Review độc lập, policy approval, kiểm thử từ chối, xác minh audit và kế hoạch rollback |

Mức rủi ro phải dựa trên tác động thực tế. Một thay đổi path filter có thể là rủi ro rất cao nếu nó khiến scan bắt buộc không chạy. Một thay đổi `if` ngắn có thể mở đường deploy production. Ngược lại, một thay đổi nhiều dòng trong job lint không nhất thiết làm tăng quyền.

Các file nhạy cảm nên có CODEOWNERS hoặc cơ chế tương đương. Ví dụ:

```text
.github/workflows/       @platform-security
ci/deploy/               @release-owners
policy/                  @security-engineering
```

Đây là cú pháp minh họa cho CODEOWNERS; nhóm phải tồn tại và được cấp đúng quyền review. CODEOWNERS hỗ trợ chỉ định reviewer, nhưng branch protection/ruleset cần được cấu hình để yêu cầu approval thực sự. Không giả định chỉ có file CODEOWNERS là đã cưỡng chế review.

## 9. Phát hiện cấu hình trôi lệch và thay đổi ngoài quy trình

Pipeline có thể bị thay đổi qua giao diện quản trị, API, token bot hoặc script tự động mà không đi qua pull request. Cần đối chiếu cấu hình đang hoạt động với cấu hình đã được version control phê duyệt.

Các biện pháp:

- Bật audit log cho thay đổi workflow, branch protection, runner, secret, environment, repository permission và ứng dụng tích hợp.
- Giới hạn người có quyền sửa trực tiếp cấu hình trên giao diện hoặc API; ưu tiên thay đổi qua pull request có review.
- Định kỳ xuất hoặc truy vấn cấu hình thực tế và so sánh với policy trong repository.
- Cảnh báo khi quyền token, runner label, event trigger, environment protection hoặc trust policy thay đổi ngoài quy trình.
- Gắn owner và ticket/change record với ngoại lệ; có ngày hết hạn và kiểm tra sau khi ngoại lệ kết thúc.
- Giữ lịch sử phiên bản cấu hình và bằng chứng approval để có thể xác định ai thay đổi, thay đổi gì và tác động đến lần chạy nào.

Nếu phát hiện drift, xác định trước thay đổi có hợp lệ hay là hành động ngoài quy trình. Không tự động ghi đè cấu hình thực tế nếu chưa hiểu tác động đến pipeline đang chạy. Với thay đổi trái phép, thu hồi credential liên quan, khôi phục từ phiên bản được phê duyệt và kiểm tra các lần chạy trong khoảng thời gian bị ảnh hưởng.

## 10. Rollout và rollback thay đổi cấu hình

Thay đổi quyền hoặc điều kiện chạy có thể chặn release hợp lệ hoặc mở quyền ngoài ý muốn. Nên triển khai theo từng bước:

1. Tạo pull request mô tả lý do, phạm vi, job/event bị ảnh hưởng và quyền mới hoặc bị thu hồi.
2. Chạy lint, schema validation, policy check và test matrix trong môi trường không nhạy cảm.
3. Yêu cầu owner của workflow và security/platform reviewer phê duyệt tùy mức rủi ro.
4. Merge vào branch được bảo vệ và quan sát các lần chạy đầu tiên; kiểm tra permission hiệu lực, trigger, gate và audit record.
5. Chỉ bật quyền deploy hoặc credential production sau khi xác nhận các điều kiện phụ thuộc đã hoạt động như thiết kế.
6. Nếu có lỗi, rollback cấu hình qua commit có review hoặc revert có kiểm soát. Thu hồi token đã cấp quá rộng và xác minh không còn workflow run sử dụng quyền cũ.

Rollback file YAML không tự thu hồi token đã phát hành, secret đã bị lộ hoặc artifact đã được publish. Khi thay đổi có liên quan đến credential, cần có bước thu hồi/rotate riêng. Khi điều kiện chạy bị mở rộng, cần xem xét các workflow run đã xảy ra trong thời gian cấu hình đó có hiệu lực.

## 11. Các lỗi thường gặp khi kiểm tra cấu hình

| Lỗi | Hậu quả | Cách phát hiện hoặc xử lý |
|---|---|---|
| Chỉ chạy YAML lint | File hợp lệ cú pháp nhưng quyền hoặc logic nguy hiểm | Bổ sung schema validation và security policy check |
| Quyền workflow-wide quá rộng | Mọi job có thể kế thừa quyền không cần thiết | Dùng quyền mặc định read-only và scope theo job |
| Thêm `id-token: write` mà không sửa trust policy | Nhiều workflow có thể yêu cầu cloud identity | Ràng buộc issuer, audience, repository, ref, workflow và environment |
| Điều kiện chỉ kiểm tra tên branch | Có thể bỏ sót event hoặc ngữ cảnh repository | Kiểm tra cả event, repository, ref và identity |
| Dùng `pull_request_target` rồi checkout mã PR | Mã không tin cậy chạy trong ngữ cảnh đặc quyền | Tách workflow, không thực thi mã PR trong job có secret/quyền cao |
| Dùng `always()` cho job deploy | Deploy có thể chạy sau gate fail hoặc skip | Kiểm tra trạng thái dependency rõ ràng; chỉ dùng `always()` cho cleanup/log không đặc quyền |
| Path filter bỏ sót file policy | Thay đổi bảo mật không kích hoạt kiểm tra | Bao gồm workflow/script/policy/dependency và test rename/path |
| `continue-on-error` ở security scan | Pipeline vẫn có thể xanh khi scan thất bại | Quy định fail-closed và ngoại lệ có approval, thời hạn |
| Action dùng tag mutable | Mã thực thi thay đổi ngoài review | Pin SHA đầy đủ và cập nhật qua PR |
| Review không xem reusable workflow | Quyền thực tế nằm trong file khác với file đang review | Theo dõi nguồn workflow, phiên bản và quyền caller/callee |
| Rollback YAML nhưng không thu hồi token | Credential cũ vẫn có thể được sử dụng | Thu hồi/rotate credential và kiểm tra log truy cập |

## 12. Checklist cho người review

Trước khi phê duyệt thay đổi pipeline, có thể dùng checklist sau. Mỗi câu trả lời “có” hoặc “không” cần đi kèm bằng chứng phù hợp với mức rủi ro.

- [ ] Trigger mới có nguồn và actor được xác định rõ không?
- [ ] Pull request từ fork hoặc mã không tin cậy có bị giới hạn quyền và secret không?
- [ ] Branch/tag được phép có bảo vệ ở nền tảng quản lý source không?
- [ ] Path filter có bao gồm workflow, script, policy và dependency quan trọng không?
- [ ] Biểu thức `if` có kiểm tra đúng event, repository, ref và trạng thái dependency không?
- [ ] Job deploy có phụ thuộc tất cả test, scan, policy và provenance gate bắt buộc không?
- [ ] Permission diff đã được liệt kê, giải thích và giới hạn ở job cần dùng chưa?
- [ ] Secret, OIDC, service account và runner có được kiểm soát cùng với quyền token không?
- [ ] Action, container image và reusable workflow có tham chiếu bất biến không?
- [ ] Artifact có digest và provenance được xác minh trước khi triển khai không?
- [ ] Có test cho trường hợp được phép và bị từ chối không?
- [ ] Thay đổi có owner, approval, audit log và kế hoạch rollback/thu hồi credential không?

## 13. Đo lường hiệu quả kiểm soát cấu hình

Các chỉ số nên phản ánh khả năng phát hiện và ngăn thay đổi nguy hiểm:

- Tỷ lệ workflow được lint và kiểm tra policy tự động trước merge.
- Tỷ lệ workflow khai báo permission tối thiểu và phân quyền ở cấp job.
- Số lần thay đổi quyền ghi, OIDC hoặc trust policy được review độc lập.
- Tỷ lệ workflow nhạy cảm có owner/CODEOWNERS và branch protection thực thi approval.
- Tỷ lệ trigger và biểu thức điều kiện có test case cho trường hợp từ chối.
- Số cấu hình drift hoặc thay đổi ngoài quy trình được phát hiện và thời gian xử lý.
- Tỷ lệ deploy production có security gate, approval và artifact provenance hợp lệ.
- Thời gian thu hồi credential sau thay đổi sai hoặc sự cố quyền.

Không nên chỉ tối ưu tỷ lệ workflow chạy thành công. Một workflow có thể chạy thành công vì được cấp quyền quá rộng hoặc vì security gate bị bỏ qua. Đo lường cần kết hợp tính sẵn sàng với bằng chứng về quyền hiệu lực, điều kiện chạy, kết quả policy và khả năng từ chối truy cập không hợp lệ.

## 14. Câu hỏi tự đánh giá

1. Khi một pull request thay đổi `permissions`, hệ thống có chỉ ra rõ quyền mới, job nhận quyền và event có thể kích hoạt job không?
2. Nếu điều kiện `if` của deploy bị sửa, test nào chứng minh pull request, branch không được bảo vệ và event không hợp lệ vẫn bị chặn?
3. Có cách nào để một job deploy chạy khi scan hoặc provenance job bị skip, fail hay cancelled không?
4. Một path filter có thể khiến thay đổi workflow hoặc script build không chạy security check không?
5. Job có `id-token: write` có thể nhận cloud role từ repository hoặc environment khác không?
6. Nếu một action hoặc reusable workflow được cập nhật, ai review quyền và hành vi mới của nó?
7. Nếu cấu hình bị thay đổi trực tiếp qua API, tổ chức phát hiện drift và xác định người thực hiện bằng cách nào?
8. Khi rollback một thay đổi cấp quyền, token hoặc secret đã phát hành được thu hồi bằng quy trình nào?

Một quy trình kiểm tra cấu hình tốt phải chứng minh được cả hai chiều: thay đổi hợp lệ vẫn cho phép pipeline hoàn thành công việc, còn thay đổi hoặc ngữ cảnh không hợp lệ bị từ chối tại đúng lớp. Kết quả lint, policy, test matrix, review approval và audit log tạo thành bằng chứng để duy trì ranh giới tin cậy của pipeline qua mỗi lần thay đổi.
