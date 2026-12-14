# Mặc định tối thiểu và chỉ nâng quyền tại job có nhu cầu

Pipeline CI/CD có nhiều công việc: lấy mã nguồn, lint, kiểm thử, quét bảo mật, đóng gói, ký artifact và triển khai. Mỗi công việc cần một tập quyền khác nhau. Nếu toàn bộ workflow nhận quyền ghi repository, quyền phát hành package và quyền truy cập cloud, một lỗ hổng trong bất kỳ bước nào cũng có thể trở thành đường chiếm quyền phát hành.

Trong phần **Danh tính và quyền** của module `DEVSECOPS_PIPELINE_SECURITY`, nguyên tắc cần áp dụng là **mặc định cấp quyền tối thiểu và chỉ nâng quyền tại job thực sự cần quyền đó**. Phạm vi module bao gồm bảo vệ toàn bộ pipeline từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Vì vậy, quyền phải gắn với đúng danh tính, công việc, tài nguyên và thời điểm sử dụng. Job kiểm thử thường chỉ cần đọc mã. Job xuất bản package cần quyền ghi package. Job triển khai có thể cần danh tính OIDC để nhận credential ngắn hạn từ cloud. Những nhu cầu này nên được tách thành các ranh giới quyền riêng.

## 1. Quyền tối thiểu là gì?

Quyền tối thiểu (least privilege) là nguyên tắc chỉ cấp cho một danh tính những quyền cần thiết để hoàn thành nhiệm vụ được giao, trong phạm vi tài nguyên và thời gian phù hợp. Trong CI/CD, danh tính có thể là:

- Người dùng hoặc nhóm được phép sửa workflow, phê duyệt pull request và phát hành.
- Token tự động do nền tảng CI cấp cho một lần chạy hoặc một job.
- Service account hoặc workload identity dùng để truy cập cloud, registry hay hệ thống triển khai.
- Runner hoặc máy build có quyền truy cập mạng, filesystem, secret và dịch vụ nội bộ.
- Action, plugin hoặc script chạy trong job và sử dụng token mà job được cấp.

Cấp quyền tối thiểu không chỉ là chọn một scope nhỏ trong token. Cần xem toàn bộ đường đi của quyền: ai tạo danh tính, ai có thể yêu cầu credential, credential được cấp cho job nào, tài nguyên nào chấp nhận nó, quyền có thời hạn bao lâu và log nào chứng minh nó đã được sử dụng.

Một mô hình thực tế nên trả lời bốn câu hỏi:

1. **Ai?** Danh tính nào thực hiện hành động: người dùng, job token, service account hay workload identity?
2. **Làm gì?** Hành động cụ thể là đọc mã, ghi package, tạo release, ký artifact hay triển khai?
3. **Ở đâu?** Quyền áp dụng cho repository, package, namespace, cloud project hay environment nào?
4. **Trong bao lâu?** Credential có được cấp đúng lúc cần và tự hết hạn hoặc bị thu hồi sau đó không?

Nếu không xác định được một quyền cụ thể phục vụ bước nào, quyền đó cần được xem xét lại.

## 2. Vì sao không nên dùng một token quyền rộng cho cả pipeline?

Giả sử workflow có các bước kiểm thử, tạo image và triển khai production. Nếu workflow dùng một token có quyền ghi repository, ghi package và truy cập môi trường production, mọi bước chạy trong workflow có thể trở thành điểm sử dụng token. Một lỗ hổng trong dependency, script build hoặc action bên thứ ba có thể tận dụng quyền của token để thực hiện hành động ngoài mục đích ban đầu.

Rủi ro tăng lên khi workflow xử lý pull request từ fork hoặc mã chưa được review. Mã không đáng tin cậy có thể được thực thi trong job; nếu job có secret hoặc token ghi rộng, người gửi pull request có thể tìm cách làm lộ hoặc lạm dụng quyền đó.

Các hậu quả thường gặp:

- Sửa hoặc xóa mã, tag, release hay cấu hình repository.
- Ghi package hoặc image độc hại vào registry của tổ chức.
- Thay đổi artifact hoặc metadata phát hành.
- Lấy credential để truy cập cloud, cluster hay hệ thống nội bộ.
- Bỏ qua hoặc làm sai lệch bằng chứng kiểm tra và phê duyệt.
- Dùng quyền của runner để di chuyển sang tài nguyên khác trong mạng nội bộ.

Tách quyền theo job làm giảm phạm vi ảnh hưởng. Nếu job kiểm thử chỉ có quyền đọc repository, việc chiếm job đó không tự động cung cấp quyền ghi package hoặc triển khai. Nếu job deploy chỉ có quyền yêu cầu OIDC và nhận một role cloud giới hạn cho environment production, credential đó không cần xuất hiện trong job chạy pull request.

## 3. Phân biệt các lớp quyền trong pipeline

Không có một cơ chế quyền duy nhất bao phủ toàn bộ CI/CD. Cần phân biệt token của nền tảng, credential của hệ thống bên ngoài, quyền của runner và quyền của con người.

| Lớp quyền | Ví dụ | Cách giới hạn |
|---|---|---|
| Quyền repository | Đọc source, ghi nội dung, tạo release, quản lý pull request | Token theo repository, scope chỉ đọc hoặc chỉ ghi đúng tài nguyên cần thiết, branch protection |
| Quyền package/registry | Pull image, push package, xóa tag | Tách quyền đọc và ghi, giới hạn theo package/namespace, chỉ cấp cho job publish |
| Quyền cloud | Đọc object storage, cập nhật service, deploy workload | Workload identity/OIDC, role theo project và resource, policy theo subject/audience |
| Quyền environment | Triển khai staging hoặc production | Environment protection, phê duyệt, giới hạn branch/ref và người được phép deploy |
| Quyền runner | Đọc filesystem, truy cập mạng, dùng Docker socket hoặc máy chủ nội bộ | Runner cô lập, dùng một lần, network policy, không chạy job không tin cậy trên runner đặc quyền |
| Quyền của con người | Review workflow, phê duyệt release, quản trị secret | Nhóm trách nhiệm riêng, MFA, review bắt buộc và kiểm toán thao tác quản trị |

Một job có thể có token repository chỉ đọc nhưng vẫn có thể truy cập một secret được truyền vào môi trường. Ngược lại, token không có quyền ghi repository không có nghĩa runner không thể truy cập mạng nội bộ. Vì vậy, cần xem token, secret, identity federation, filesystem và network như các lớp kiểm soát độc lập nhưng liên quan với nhau.

## 4. Đặt mặc định quyền thấp và khai báo rõ quyền theo job

Với GitHub Actions, trường `permissions` điều khiển phạm vi quyền của `GITHUB_TOKEN`. Nếu workflow khai báo một hoặc nhiều quyền, các quyền không được nêu sẽ bị đặt thành `none`. Nếu không khai báo, quyền mặc định có thể phụ thuộc thiết lập ở cấp repository hoặc tổ chức. Do đó, workflow nhạy cảm nên khai báo mặc định rõ ràng và review mọi thay đổi quyền.

Ví dụ đặt mặc định chỉ đọc source:

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Test and build
        run: ./ci/test-and-build.sh
```

Trong ví dụ này, workflow và job `verify` chỉ cần đọc nội dung repository. `persist-credentials: false` ngăn action checkout lưu credential của Git vào cấu hình repository trong workspace sau bước lấy mã. Các placeholder SHA phải được thay bằng commit SHA đầy đủ của action đã được review.

Khi một job cần thêm quyền, hãy khai báo đúng scope tại job đó. Ví dụ:

| Nhu cầu | Quyền có thể cần | Job phù hợp |
|---|---|---|
| Checkout và kiểm thử mã | `contents: read` | `verify`, `test`, `scan` |
| Tải hoặc xuất bản package lên GitHub Packages | `packages: read` hoặc `packages: write` | `consume`, `publish` |
| Gửi báo cáo SARIF vào Code Scanning | `security-events: write` cùng quyền đọc cần thiết | `security-scan` |
| Yêu cầu token OIDC từ GitHub | `id-token: write` | `deploy` hoặc job cần workload identity |
| Tạo hoặc cập nhật nội dung repository | `contents: write` | Job release/automation được kiểm soát |
| Tạo release hoặc cập nhật pull request | Scope tương ứng như `contents: write` hoặc `pull-requests: write` tùy API | Job release/bot riêng |

Không cấp tất cả các quyền trên cho mọi job. Cần kiểm tra tài liệu của action và API thực tế để xác định scope cần thiết; một action yêu cầu quyền rộng hơn nhu cầu của job là tín hiệu cần review hoặc thay thế.

### Quyền workflow và quyền job

Quyền ở cấp workflow tạo mặc định cho các job. Quyền khai báo tại một job có thể thay thế mặc định đó bằng tập quyền cụ thể của job. Khi job khai báo `permissions`, các scope không nêu trong block đó bị đặt thành `none`, do vậy cần liệt kê đầy đủ những quyền job thực sự cần.

Ví dụ, nếu workflow mặc định có `contents: read`, job publish có thể khai báo `contents: read` và `packages: write`. Job đó vẫn giữ quyền đọc source nhưng có thêm quyền ghi package. Job verify không nhận `packages: write`.

Một số lưu ý:

- `permissions` áp dụng cho `GITHUB_TOKEN` của job; nó không tự giới hạn token riêng, secret hoặc credential được truyền từ bên ngoài.
- Không thể thu hẹp `GITHUB_TOKEN` riêng cho từng step bằng một block `permissions` cấp step. Nếu hai bước cần mức quyền khác nhau, tách chúng thành các job riêng.
- Composite action chạy bên trong job và sử dụng quyền của job đó. Nó không tạo một ranh giới bảo mật độc lập.
- Reusable workflow được gọi có thể duy trì hoặc giảm quyền được truyền vào; nó không thể tự nâng quyền vượt quá quyền mà caller cấp.
- Khi không cần token API, tránh truyền `github.token` hoặc biến `GITHUB_TOKEN` vào script/action.

## 5. Nâng quyền tại đúng job cần thiết

Một pipeline điển hình có thể chia thành các miền quyền sau:

| Job | Nhiệm vụ | Quyền đề xuất |
|---|---|---|
| `verify` | Checkout, lint, test, build | `contents: read` |
| `security-scan` | Quét mã và dependency, xuất báo cáo | `contents: read`; thêm `security-events: write` nếu thực sự upload SARIF |
| `publish` | Đẩy package/image đã được kiểm tra | `contents: read`, `packages: write` nếu registry yêu cầu |
| `deploy` | Triển khai artifact vào cloud | `contents: read`, `id-token: write`; role cloud được giới hạn riêng |
| `release-notes` | Tạo release hoặc cập nhật nội dung repository | Chỉ scope API cần thiết, thường có thể là `contents: write` |

Job không cần quyền ghi thì không nên có quyền ghi. Job không cần secret thì không được nhận secret. Job không cần quyền truy cập production thì không nên chạy trong environment có secret hoặc role production.

Việc tách job còn giúp log và audit dễ đọc: có thể xác định job nào đã nhận quyền ghi package, job nào đã yêu cầu OIDC và job nào đã thực hiện deploy. Đặt tên job và step theo hành động thực tế để người review dễ đối chiếu với policy.

### Không nhầm điều kiện chạy với ranh giới quyền

Điều kiện như `if: github.ref == 'refs/heads/main'` có thể giới hạn lúc job chạy, nhưng không thay thế permission, branch protection hoặc environment protection. Nếu người có quyền sửa workflow có thể bỏ điều kiện, job có thể chạy trong bối cảnh khác. Cần bảo vệ workflow bằng review bắt buộc/CODEOWNERS, branch rules và kiểm soát người có quyền bỏ qua policy.

Đặc biệt, tránh dùng `pull_request_target` để checkout và thực thi mã từ pull request không đáng tin trong workflow có quyền của repository đích. Workflow chạy trong ngữ cảnh đặc quyền phải coi dữ liệu sự kiện và artifact từ workflow không đáng tin là đầu vào cần xác minh.

## 6. Ví dụ: job kiểm thử chỉ đọc, job triển khai mới nhận OIDC

Ví dụ sau minh họa việc chia quyền giữa job xác minh và job deploy. Các action được ghim bằng placeholder commit SHA đầy đủ; thay placeholder bằng SHA đã kiểm tra trong repository thực tế. Script triển khai giả định đã cấu hình client của cloud provider để lấy OIDC token từ runner và chỉ nhận role phù hợp với repository, ref và environment.

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests and build
        run: ./ci/test-and-build.sh

      - name: Upload candidate artifact
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Download candidate artifact
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify artifact provenance
        run: ./ci/verify-provenance.sh dist/

      - name: Deploy with workload identity
        run: ./ci/deploy-using-oidc.sh dist/
```

Điểm quan trọng trong ví dụ:

1. Job `verify` chỉ có `contents: read`. Nó có thể checkout mã và chạy test/build nhưng không có quyền yêu cầu OIDC hay ghi package.
2. Job `deploy` chỉ chạy sau khi `verify` thành công và khi sự kiện là push lên `main`. Điều kiện này là lớp kiểm soát bổ sung; branch protection và review workflow vẫn cần được cấu hình.
3. Chỉ job `deploy` nhận `id-token: write`, cho phép nó yêu cầu OIDC token. Quyền này không tự cấp quyền trong cloud.
4. Cloud provider cần có trust policy kiểm tra audience và subject của token, giới hạn repository, ref hoặc GitHub Environment được chấp nhận. Role cloud chỉ nên cho phép triển khai dịch vụ và môi trường cần thiết.
5. Environment `production` nên bật required reviewers, giới hạn branch/tag được phép deploy và quản lý secret theo environment nếu còn secret dài hạn cần dùng.
6. Bước xác minh phải kiểm tra digest/provenance của artifact sẽ triển khai. Không build lại artifact khác sau khi xác minh rồi triển khai artifact mới mà không chạy lại gate.

Nếu một job cần xuất bản package, hãy tạo job `publish` riêng với `packages: write` và chỉ truyền credential vào đúng lệnh publish. Không cần cấp `id-token: write` cho job publish nếu nó không dùng workload identity. Nếu một job cần upload SARIF, chỉ job đó nhận `security-events: write`; các job khác vẫn giữ quyền đọc.

## 7. OIDC và credential ngắn hạn

OIDC (OpenID Connect) cho phép workload trong pipeline chứng minh danh tính với cloud provider hoặc hệ thống bên ngoài mà không phải lưu một access key dài hạn trong repository secret. Job yêu cầu token OIDC, rồi provider xác minh issuer, audience và các claim trước khi cấp credential tạm thời.

Một cấu hình đáng tin cậy cần giới hạn:

- **Issuer:** Chỉ chấp nhận issuer OIDC đúng của nền tảng CI.
- **Audience:** Token phải dành cho đúng dịch vụ hoặc provider mong đợi.
- **Subject/claims:** Ràng buộc repository, organization, ref, branch, tag, environment hoặc reusable workflow theo chính sách.
- **Role:** Role chỉ có quyền trên tài nguyên và hành động cần cho job.
- **Thời hạn:** Credential tạm thời có thời hạn ngắn và không được ghi vào artifact, cache hay log.

`id-token: write` chỉ cho phép job yêu cầu token từ nền tảng CI. Nếu trust policy của cloud chấp nhận quá rộng, ví dụ bất kỳ branch nào của repository hoặc bất kỳ workflow nào trong organization, job không mong muốn vẫn có thể nhận role. Vì vậy, permission trong workflow và trust policy ở cloud phải được review cùng nhau.

Nếu nền tảng hoặc hệ thống đích chưa hỗ trợ OIDC, dùng secret tạm thời hoặc credential được quản lý tập trung, giới hạn scope và thời hạn, chỉ truyền vào job cần dùng, luân chuyển định kỳ và thu hồi ngay khi nghi ngờ lộ. Không đưa credential vào cache hoặc artifact để chia sẻ giữa job.

## 8. Secret, runner và hành động bên thứ ba

Quyền của token chỉ là một phần của danh tính job. Secret và môi trường thực thi cũng quyết định khả năng của job.

**Secret theo nhu cầu:** Chỉ truyền secret vào step hoặc job cần sử dụng. Tốt hơn nữa, đặt secret nhạy cảm trong environment có protection rules và required reviewers. Không đưa secret production vào workflow chạy pull request từ fork hoặc workflow kiểm thử mã chưa được tin cậy.

**Runner theo mức độ tin cậy:** Runner dùng một lần giúp giảm nguy cơ job sau kế thừa file, process, credential hoặc cấu hình từ job trước. Với self-hosted runner, tách runner group theo repository và loại workload; không chạy mã từ fork trên runner có quyền truy cập mạng nội bộ hoặc máy chủ production. Không cấp quyền quản trị Docker/socket nếu job không cần.

**Action và dependency:** Action bên thứ ba có thể sử dụng token và secret mà job được cấp. Ghim action vào commit SHA đã review, giới hạn danh sách action được phép, xem xét thay đổi phiên bản và tránh truyền token rộng vào action không cần thiết. Action được ghim SHA vẫn cần được đánh giá nguồn và mã; ghim phiên bản giúp cố định nội dung nhưng không tự chứng minh nội dung đó an toàn.

**Dữ liệu sự kiện:** Không đưa trực tiếp dữ liệu do người dùng hoặc pull request kiểm soát vào lệnh shell. Truyền qua biến môi trường hoặc xử lý bằng thư viện phù hợp, kiểm tra đầu vào và tránh nội suy không an toàn. Không thực thi script hoặc artifact do workflow không tin cậy tạo ra trong job có quyền phát hành nếu chưa xác minh nguồn và nội dung.

## 9. Review và kiểm toán thay đổi quyền

Quyền workflow là một phần của cấu hình bảo mật. Một thay đổi nhỏ như thêm `contents: write`, `packages: write` hoặc `id-token: write` có thể làm thay đổi đáng kể khả năng của pipeline.

Trong review pull request, kiểm tra:

- Có thay đổi block `permissions` ở workflow hoặc job không?
- Scope mới có gắn với một bước cụ thể và có giải thích lý do không?
- Có thể thay quyền ghi bằng quyền đọc hoặc bỏ quyền hoàn toàn không?
- Có job nào chạy mã từ fork, dependency hoặc action chưa tin cậy nhưng lại nhận secret/token rộng không?
- Job nhận OIDC có trust policy phía cloud giới hạn đúng repository, ref, environment và audience không?
- Có quyền nào đang được kế thừa ngoài dự kiến từ thiết lập repository/organization không?
- Action hoặc reusable workflow mới có được ghim và review không?
- Environment protection, người phê duyệt và log triển khai có đủ để truy vết không?

Nên ghi nhận danh tính, workflow run, job, quyền đã cấp, environment, artifact digest, người phê duyệt và hành động triển khai. Nhật ký cần cho phép trả lời ai đã yêu cầu credential, job nào đã nhận role, tài nguyên nào bị thay đổi và artifact nào được đưa vào môi trường.

Định kỳ đối chiếu quyền khai báo với quyền thực tế đã dùng. Nếu job không sử dụng một scope trong thời gian dài, hãy đánh giá loại bỏ scope đó. Khi phát hiện token hoặc secret có thể đã lộ, thu hồi credential, kiểm tra hoạt động sử dụng và đánh giá artifact hoặc môi trường bị ảnh hưởng.

## 10. Checklist áp dụng nguyên tắc quyền tối thiểu

- **Mặc định:** Workflow có khai báo `permissions` rõ ràng với quyền đọc tối thiểu không?
- **Theo job:** Mỗi job có block quyền riêng phù hợp với nhiệm vụ không?
- **Tách quyền:** Job test, scan, publish và deploy đã được chia theo nhu cầu quyền chưa?
- **Token:** `GITHUB_TOKEN` có scope và thời hạn phù hợp? Có token riêng nào được truyền không cần thiết không?
- **OIDC:** Chỉ job cần cloud identity mới có `id-token: write`? Trust policy có ràng buộc audience, subject và role không?
- **Secret:** Secret chỉ có mặt ở job/environment cần dùng? Pull request không đáng tin có thể truy cập secret không?
- **Runner:** Job khác mức độ tin cậy có dùng chung runner hoặc workspace không?
- **Action:** Action bên thứ ba có được ghim vào SHA đã review và nhận đúng quyền tối thiểu không?
- **Phê duyệt:** Deploy production có environment protection và required reviewers không?
- **Kiểm toán:** Có thể truy vết người, job, quyền, artifact và môi trường của mỗi lần triển khai không?

Security gate nên chặn workflow nếu job không có lý do rõ ràng yêu cầu quyền ghi, quyền OIDC hoặc secret nhạy cảm; nếu trust policy cho phép danh tính quá rộng; hoặc nếu deploy không gắn với artifact đã xác minh. Ngoại lệ cần có người chịu trách nhiệm, phạm vi, lý do và thời hạn.

## Kết luận

Mặc định tối thiểu giúp giảm khả năng một lỗi trong job kiểm thử hoặc action bên thứ ba trở thành sự cố phát hành. Hãy đặt quyền đọc làm nền, tách job theo nhiệm vụ, chỉ cấp quyền ghi package hoặc repository tại job tương ứng và chỉ cấp OIDC cho job cần truy cập hệ thống bên ngoài. Kết hợp permission của nền tảng với trust policy cloud, secret theo environment, runner cô lập và kiểm toán artifact sẽ tạo ra ranh giới quyền rõ ràng từ lúc lấy mã đến khi triển khai.
