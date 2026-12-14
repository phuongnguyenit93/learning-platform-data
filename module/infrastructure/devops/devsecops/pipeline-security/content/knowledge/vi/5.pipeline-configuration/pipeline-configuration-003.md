# Khai báo rõ quyền, máy chạy, môi trường và nguồn đầu vào

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cấu hình pipeline CI/CD cần thể hiện rõ quyền, máy chạy, môi trường và nguồn đầu vào của từng công việc. Các khai báo này quyết định mã nào được thực thi, dữ liệu nào được đưa vào, credential nào có thể được sử dụng và artifact nào có thể đi tiếp đến bước phát hành. Nếu cấu hình chỉ dựa vào mặc định hoặc quyền kế thừa khó nhìn thấy, một thay đổi nhỏ trong workflow có thể mở rộng phạm vi truy cập ngoài dự kiến.

Một pipeline dễ kiểm soát cần cho người review biết mỗi job chạy vì sự kiện nào, dùng runner thuộc nhóm tin cậy nào, đọc tài nguyên nào, được ghi vào đâu, nhận secret hoặc danh tính nào, và chỉ được tác động đến môi trường nào. Các thông tin này phải được khai báo gần nơi sử dụng và có thể đối chiếu với policy của nền tảng CI/CD.

## 1. Cấu hình pipeline là hợp đồng bảo mật

Một cấu hình pipeline nên mô tả tối thiểu sáu nhóm thông tin:

| Nhóm khai báo | Nội dung | Câu hỏi bảo mật |
|---|---|---|
| Sự kiện và điều kiện | Push, pull request, tag, lịch chạy, dispatch, điều kiện của job | Ai có thể khiến job chạy và với dữ liệu nào? |
| Quyền và danh tính | Token, scope, role, OIDC, secret được phép sử dụng | Job có thể đọc, ghi, ký hoặc triển khai đến đâu? |
| Máy chạy | Runner pool, hệ điều hành, image, isolation, network | Mã chạy trên hạ tầng nào và có thể tiếp cận tài nguyên gì? |
| Môi trường | Development, test, staging, release, production; rule phê duyệt | Điều kiện nào cho phép job chạm đến môi trường đích? |
| Nguồn đầu vào | Repository/ref, workflow/action, dependency, tham số, secret, cache | Đầu vào có nguồn gốc và mức tin cậy nào? |
| Đầu ra và chuyển tiếp | Artifact, digest, SBOM, report, output giữa job | Kết quả nào được phép chuyển sang giai đoạn tiếp theo? |

Các nhóm này liên kết với nhau. Chẳng hạn, một job có thể được cấu hình chỉ đọc repository nhưng vẫn có thể gây rủi ro nếu chạy trên runner có sẵn credential production. Một job chạy trên runner dùng chung có thể ghi cache mà job phát hành đọc. Một job được gắn môi trường production có thể nhận secret của môi trường đó nếu policy nền tảng cho phép. Vì vậy, review cấu hình cần xem cả quyền được khai báo lẫn ngữ cảnh thực thi.

## 2. Khai báo quyền theo nguyên tắc tối thiểu

Mỗi workflow và job chỉ nên nhận các quyền cần cho nhiệm vụ cụ thể. Hãy xác định hành động thực tế trước khi cấp quyền: checkout mã thường cần quyền đọc repository; chạy test không cần quyền ghi repository; publish image cần quyền ghi đúng registry; triển khai cần quyền tác động lên đúng môi trường hoặc tài nguyên đích.

Nên bắt đầu từ trạng thái không cấp quyền hoặc quyền mặc định tối thiểu nếu nền tảng hỗ trợ, rồi mở rộng rõ ràng ở cấp job. Không dựa vào quyền mặc định rộng của tổ chức, repository hay tài khoản dịch vụ. Khi một job cần thêm quyền, ghi rõ lý do và giới hạn tài nguyên mà quyền đó áp dụng.

| Công việc | Quyền thường cần | Quyền nên tránh nếu không có yêu cầu riêng |
|---|---|---|
| Kiểm tra mã và chạy unit test | Đọc source, đọc dependency cần thiết | Ghi repository, publish artifact, đọc secret triển khai |
| Build artifact | Đọc source và dependency; ghi output của lần build | Sửa nhánh, thay tag release, triển khai production |
| Quét dependency và image | Đọc lockfile, package metadata và artifact cần quét | Ghi registry phát hành, đọc secret không liên quan |
| Publish package/image | Đọc artifact đã kiểm chứng; ghi đúng repository/namespace đích | Xóa artifact khác, quản trị registry, triển khai môi trường |
| Ký và tạo provenance | Sử dụng danh tính hoặc dịch vụ ký có phạm vi hẹp | Đọc khóa ký thô hoặc quản trị toàn bộ hệ thống ký |
| Deploy staging | Đọc artifact theo digest; cập nhật staging | Quyền production hoặc quyền quản trị cluster toàn cục |
| Deploy production | Đọc artifact đã duyệt; cập nhật ứng dụng/tài nguyên được chỉ định | Quyền ghi source, sửa policy bảo vệ hoặc cấp role cho người khác |

Tách quyền theo job thay vì cấp một token lớn cho toàn workflow. Một job publish không nên kế thừa quyền ghi repository nếu chỉ cần đẩy image. Một job triển khai không nên nhận quyền ký artifact nếu chỉ cần xác minh chữ ký và triển khai nội dung đã ký.

Với danh tính cloud, ưu tiên credential ngắn hạn được cấp qua cơ chế liên kết danh tính workload như OIDC. Trust policy ở phía cloud phải kiểm tra issuer, audience, repository, ref, workflow và môi trường phù hợp. Việc job được quyền yêu cầu OIDC token không tự động cho phép truy cập cloud; quyền thực tế còn phụ thuộc policy chấp nhận token và role được cấp. Chỉ bật quyền yêu cầu token trong job cần sử dụng nó.

Secret cũng cần được khai báo theo phạm vi hẹp. Ưu tiên secret gắn với môi trường hoặc job cần dùng, không đưa secret ở cấp toàn workflow nếu nhiều job không cần. Không truyền secret qua output, artifact, cache, tham số dòng lệnh hoặc log. Che giá trị trong log không ngăn mã đang chạy gửi secret ra ngoài.

## 3. Chọn runner theo mức độ tin cậy

Runner là nơi mã nguồn, script, action và dependency thực sự được thực thi. Cấu hình cần chỉ rõ nhóm runner, hệ điều hành hoặc image, kiến trúc, khả năng truy cập mạng và chính sách vòng đời của máy chạy.

Nên phân loại runner theo mục đích và mức độ tin cậy:

- **Runner cho mã chưa tin cậy:** dùng cho pull request từ fork hoặc nguồn bên ngoài; không có secret phát hành, không có quyền truy cập mạng nội bộ nhạy cảm và không chia sẻ workspace/cache với job đặc quyền.
- **Runner build tin cậy:** dùng cho revision đã qua kiểm soát; có thể đọc dependency và tạo artifact nhưng chỉ có quyền ghi vào vùng output của lần build.
- **Runner phát hành:** chỉ nhận job từ sự kiện và workflow phát hành đã được bảo vệ; có quyền ghi registry hoặc yêu cầu danh tính ký trong phạm vi cụ thể.
- **Runner triển khai:** có kết nối và danh tính để cập nhật môi trường đích; được giới hạn theo ứng dụng, namespace hoặc project cần quản lý.

Ưu tiên runner tạm thời, tạo riêng cho job hoặc nhóm job cùng mức tin cậy rồi hủy sau khi hoàn tất. Với runner dài hạn, phải kiểm soát ai có thể gửi job, tài khoản thực thi, cập nhật hệ điều hành, dữ liệu tồn dư, cache, socket và kết nối mạng. Không dùng cùng một máy tự quản lý cho pull request bên ngoài và job production có credential.

Khai báo nhãn runner không đồng nghĩa với bảo đảm image là bất biến. Ví dụ, nhãn `ubuntu-24.04` xác định một dòng image được nền tảng duy trì, nhưng các gói cài sẵn có thể được cập nhật theo thời gian. Nếu cần tái lập chặt chẽ, quản lý image riêng theo digest hoặc phiên bản bất biến, ghi nhận phiên bản công cụ và tạo runner từ image đã kiểm soát. Không cài công cụ mới nhất không cố định phiên bản trong lúc chạy phát hành.

Giới hạn mạng theo nhiệm vụ. Runner kiểm thử có thể cần truy cập registry dependency, nhưng thường không cần kết nối đến control plane hoặc metadata service của production. Runner triển khai chỉ nên kết nối đến endpoint đích cần thiết. Hạn chế egress giúp giảm khả năng mã bị xâm nhập tải thêm công cụ hoặc gửi dữ liệu ra ngoài.

## 4. Khai báo môi trường và cổng bảo vệ

Môi trường cần được mô hình hóa thành các đích có ranh giới rõ ràng, chẳng hạn `development`, `test`, `staging`, `release` và `production`. Mỗi môi trường có thể khác nhau về dữ liệu, secret, quyền triển khai, người phê duyệt và yêu cầu kiểm toán.

| Môi trường | Mục đích | Quyền và điều kiện nên áp dụng |
|---|---|---|
| Development | Tích hợp sớm, thử nghiệm thay đổi | Dữ liệu không nhạy cảm; quyền ghi giới hạn; không dùng credential production |
| Test | Chạy kiểm thử tự động và xác minh chức năng | Có thể tạo/xóa tài nguyên test; secret riêng; tự động dọn sau khi chạy |
| Staging | Kiểm tra bản phát hành gần production | Chỉ nhận artifact đã build; quyền triển khai riêng; xác minh digest và gate |
| Release | Đóng gói, ký hoặc publish artifact | Chỉ workflow phát hành được bảo vệ; danh tính ghi registry ngắn hạn; log đầy đủ |
| Production | Phục vụ người dùng thật | Phê duyệt độc lập; policy theo nhánh/tag; quyền triển khai hẹp; audit và kiểm tra sau triển khai |

Tên môi trường trong YAML chỉ là tham chiếu. Các bảo vệ như required reviewers, branch/tag restrictions, wait timer, secret theo môi trường và giới hạn người có quyền phê duyệt thường phải được cấu hình trong nền tảng CI/CD. Cần kiểm tra cả khai báo workflow lẫn cấu hình bảo vệ bên ngoài repository.

Không dùng một biến đầu vào tùy ý để chọn môi trường production. Nếu workflow cho phép chọn đích thủ công, dùng danh sách lựa chọn hữu hạn, kiểm tra lại giá trị ở job và ánh xạ đến môi trường đã định nghĩa. Người có quyền kích hoạt workflow không mặc nhiên được quyền phê duyệt triển khai. Với thay đổi nhạy cảm, người phê duyệt nên độc lập với người đề xuất hoặc người thay đổi policy.

## 5. Khai báo và kiểm soát nguồn đầu vào

Pipeline nhận dữ liệu từ nhiều nguồn, và mỗi nguồn có mức tin cậy riêng. Cấu hình nên nêu rõ nguồn, phiên bản hoặc định danh, cách xác minh và chủ thể có thể thay đổi nguồn đó.

| Nguồn đầu vào | Cách khai báo và kiểm soát |
|---|---|
| Mã nguồn | Xác định repository và ref; dùng revision cụ thể cho lần build; bảo vệ nhánh và tag phát hành |
| Workflow và action/plugin | Review thay đổi workflow; cố định action bên ngoài theo commit bất biến; quản lý reusable workflow theo phiên bản đã duyệt |
| Dependency | Dùng lockfile, cố định phiên bản trực tiếp/gián tiếp, xác minh checksum hoặc chữ ký và giới hạn registry |
| Image nền và công cụ | Chọn phiên bản rõ ràng; ưu tiên image theo digest; ghi nhận compiler, SDK và công cụ build |
| Tham số sự kiện | Xác định kiểu và phạm vi hợp lệ; coi nội dung pull request, issue và webhook là dữ liệu không đáng tin cậy |
| Secret và credential | Chỉ lấy trong job/môi trường được phép; ưu tiên credential ngắn hạn và giới hạn audience/scope |
| Cache | Phân vùng theo repository, nhánh và mức tin cậy; không để job không tin cậy ghi cache mà job phát hành tin cậy đọc |
| Artifact đầu vào | Dùng digest; xác minh chữ ký, provenance và chính sách trước khi sử dụng |

Đối với nguồn mã, cần phân biệt pull request từ fork, nhánh nội bộ, nhánh đã bảo vệ và tag phát hành. Một pull request có thể sửa workflow, script build hoặc file cấu hình. Job chạy mã đó không nên nhận secret hay quyền ghi phát hành. Khi build release, ghi lại commit, workflow revision và dependency đã dùng để có thể truy nguyên artifact.

Không dùng tag có thể thay đổi như bằng chứng duy nhất cho dependency hoặc artifact. Tag `latest` hoặc tag phiên bản có thể được di chuyển sang nội dung khác. Dùng digest hoặc tham chiếu commit bất biến khi nền tảng hỗ trợ, đồng thời xác minh nguồn và chữ ký nếu có.

### Kiểm tra tham số và dữ liệu từ sự kiện

Giá trị từ người dùng hoặc sự kiện repository có thể chứa ký tự đặc biệt, xuống dòng hoặc nội dung được thiết kế để thay đổi câu lệnh. Không chèn trực tiếp biểu thức chứa dữ liệu không tin cậy vào nội dung shell. Truyền giá trị qua biến môi trường, trích dẫn đúng và kiểm tra theo allowlist.

Ví dụ không an toàn:

```yaml
- name: Print pull request title
  run: echo "${{ github.event.pull_request.title }}"
```

Ví dụ an toàn hơn trong GitHub Actions:

```yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
```

Đưa dữ liệu vào biến môi trường tránh việc biểu thức được ghép trực tiếp vào cú pháp shell. Tuy nhiên, vẫn cần kiểm tra kiểu và ý nghĩa của giá trị trước khi dùng nó làm đường dẫn, tên tài nguyên, tùy chọn công cụ hoặc tham số triển khai.

## 6. Ví dụ cấu hình có quyền, runner và môi trường rõ ràng

Ví dụ sau dùng cú pháp GitHub Actions để minh họa cách giới hạn quyền theo job, chọn runner, chuyển artifact và bảo vệ job phát hành. Các giá trị `PINNED_COMMIT_SHA` là chỗ giữ chỗ; khi áp dụng phải thay bằng commit SHA đầy đủ đã được kiểm tra của từng action. Tên môi trường `release` cũng cần được tạo và cấu hình rule bảo vệ trong repository settings.

```yaml
name: pipeline-security-example

on: [push, pull_request]

# Không cấp quyền token mặc định cho toàn workflow.
permissions: {}

concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    # Chỉ xử lý pull request, main và tag phát hành theo quy ước.
    if: >-
      github.event_name == 'pull_request' ||
      github.ref == 'refs/heads/main' ||
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Build and test
        run: ./ci/build-and-test.sh

      - name: Upload build output
        uses: actions/upload-artifact@PINNED_COMMIT_SHA
        with:
          name: release-candidate
          path: dist/
          if-no-files-found: error
          retention-days: 2

  publish:
    needs: verify
    if: >-
      github.event_name == 'push' &&
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    timeout-minutes: 15
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Checkout release scripts
        uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Download build output from this workflow run
        uses: actions/download-artifact@PINNED_COMMIT_SHA
        with:
          name: release-candidate
          path: dist/

      - name: Obtain short-lived publishing identity
        run: ./ci/obtain-registry-identity.sh

      - name: Publish artifact
        run: ./ci/publish.sh dist/
```

Trong ví dụ này:

- `permissions: {}` đặt quyền mặc định của workflow về mức không cấp; job `verify` chỉ được đọc nội dung repository.
- `verify` không nhận secret phát hành và không có quyền ghi package. Pull request chỉ chạy build/test trong runner của job kiểm tra.
- `persist-credentials: false` tránh để checkout giữ token xác thực trong cấu hình Git của workspace sau khi checkout.
- Action bên ngoài phải được cố định bằng commit SHA đầy đủ đã kiểm duyệt; placeholder trong ví dụ không phải giá trị hợp lệ để dùng trực tiếp.
- `publish` chỉ chạy trên push tag theo quy ước `v...`, phụ thuộc job kiểm tra của cùng lần chạy và dùng môi trường `release`.
- `packages: write` minh họa quyền ghi package trên GitHub; nếu dùng registry khác, thay bằng quyền tương ứng và giới hạn theo namespace/repository.
- `id-token: write` chỉ cho phép job yêu cầu OIDC token. Trust policy của nhà cung cấp vẫn phải giới hạn repository, ref, workflow, audience và môi trường trước khi cấp role.
- Artifact được chuyển giữa các job trong cùng workflow run. Khi publish thực tế, nên xác minh digest và provenance trước khi ghi registry; quyền ghi tag hoặc xóa artifact cần được kiểm soát riêng.

Đây là ví dụ nền tảng cụ thể, không phải cấu hình dùng chung cho mọi hệ thống CI/CD. Với nền tảng khác, giữ nguyên nguyên tắc: quyền tối thiểu theo job, runner phù hợp với mức tin cậy, môi trường có rule bảo vệ và đầu vào có nguồn gốc rõ ràng.

## 7. Khai báo môi trường triển khai có bảo vệ

Một job triển khai cần xác định môi trường đích, danh tính sử dụng, artifact đầu vào và điều kiện được phép chạy. Cấu hình môi trường nên được quản lý độc lập với logic ứng dụng để thay đổi policy không đòi hỏi sửa script build.

Ví dụ cấu hình khái niệm cho các môi trường:

```yaml
environments:
  staging:
    allowed_refs:
      - refs/heads/main
    approval: automatic
    credentials: staging-deploy-role

  production:
    allowed_refs:
      - refs/tags/v*
    approval:
      required_reviewers: release-approvers
      prevent_self_approval: true
    credentials: production-deploy-role
    artifact_policy:
      require_digest: true
      require_valid_provenance: true
      require_security_gates: true
```

Đây là YAML mô tả ý tưởng, không phải schema chuẩn của một nhà cung cấp. Khi triển khai, ánh xạ các trường sang protected environments, deployment rules, branch/tag restrictions, reviewer rules, OIDC trust policy và policy kiểm tra artifact của nền tảng đang sử dụng.

Một job production cần nhận đúng artifact đã được kiểm tra ở giai đoạn trước. Tránh build lại trong job deploy vì nội dung tạo ra có thể khác artifact đã được kiểm chứng. Dùng digest để định danh artifact, kiểm tra chữ ký và provenance, sau đó triển khai cùng digest đó qua staging và production. Nếu cấu hình môi trường thay đổi theo đích, ghi nhận rõ thay đổi đó và kiểm soát như một đầu vào riêng.

## 8. Kiểm soát output, artifact và cache giữa các job

Output giữa job là một kênh dữ liệu. Chỉ truyền giá trị cần thiết, xác định định dạng và kiểm tra lại ở nơi tiêu thụ. Không truyền secret hoặc token qua output. Không giả định rằng output do một job tạo ra luôn đáng tin cậy; mức tin cậy phụ thuộc vào mã đã chạy, runner, nguồn đầu vào và quyền của job tạo ra output.

Artifact cần được đặt tên rõ, giới hạn thời gian lưu, ghi nhận digest và gắn với mã nguồn/lần chạy tạo ra nó. Job nhận artifact phải xác minh nguồn và tính toàn vẹn trước khi thực thi hoặc triển khai. Không dùng tên artifact hoặc tag có thể thay đổi làm bằng chứng duy nhất về danh tính nội dung.

Cache giúp giảm thời gian build nhưng có thể trở thành đường đầu độc dữ liệu. Phân vùng cache theo repository, nhánh hoặc mức tin cậy; không cho job từ fork ghi cache dùng chung với job phát hành. Không lưu secret, credential hoặc dữ liệu nhạy cảm vào cache. Nếu cache chứa công cụ hoặc dependency quan trọng, xác minh checksum hoặc tái tạo từ nguồn đã khóa khi cần đảm bảo độ tin cậy.

## 9. Quản lý cấu hình như mã và kiểm tra thay đổi

Workflow và các file cấu hình liên quan có thể quyết định quyền production, nguồn dependency, runner và điều kiện phát hành. Do đó, thay đổi cấu hình pipeline cần được xem là thay đổi bảo mật.

Các kiểm soát nên có:

1. Bảo vệ file workflow, script build, manifest môi trường và policy triển khai bằng review phù hợp.
2. Yêu cầu chủ sở hữu thành phần xem xét khi thay đổi runner, quyền token, secret mapping, OIDC trust hoặc trigger.
3. Dùng schema validation, linter và policy-as-code để phát hiện quyền quá rộng, action chưa pin, runner không phù hợp hoặc job production thiếu gate.
4. Kiểm tra diff cấu hình để xác định thay đổi về `permissions`, `runs-on`, `environment`, `uses`, `with`, `env`, `secrets`, `if` và trigger.
5. Thử nghiệm workflow trong repository hoặc môi trường không nhạy cảm trước khi áp dụng cho release/production.
6. Ghi lại người phê duyệt, phiên bản cấu hình và lần chạy sử dụng cấu hình đó.

Kiểm tra tự động có thể xác nhận cấu hình tuân thủ quy tắc, nhưng không thay thế review ngữ cảnh. Ví dụ, một runner label có thể hợp lệ về cú pháp nhưng trỏ đến pool có quyền mạng rộng; một job có thể khai báo `contents: read` nhưng script chạy trên runner vẫn đọc được file credential tồn dư. Cần kết hợp cấu hình, policy nền tảng và bằng chứng vận hành.

## 10. Những lỗi cấu hình thường gặp

| Lỗi | Tác động | Cách khắc phục |
|---|---|---|
| Dựa vào quyền mặc định rộng | Job mới có thể nhận quyền không cần thiết | Đặt quyền mặc định tối thiểu và khai báo theo job |
| Mọi job dùng chung runner | Mã không tin cậy có thể tiếp cận dữ liệu hoặc môi trường nhạy cảm | Tách runner theo mức tin cậy và dùng runner tạm thời |
| Dùng nhãn runner chung chung | Khó biết job thực sự chạy trên image và network nào | Chỉ rõ pool, image, phiên bản và chủ sở hữu runner |
| Dùng secret ở cấp workflow | Job không cần secret vẫn có thể truy cập | Gắn secret với job/môi trường cần dùng |
| Cho phép pull request chạy job có credential | Mã từ bên ngoài có thể làm lộ hoặc lạm dụng credential | Tách job không secret và chỉ cấp quyền cho sự kiện tin cậy |
| Chọn production bằng chuỗi đầu vào tùy ý | Người kích hoạt có thể hướng job đến môi trường nhạy cảm | Dùng lựa chọn hữu hạn và rule bảo vệ độc lập |
| Dùng action hoặc dependency theo tag thay đổi | Mã được thực thi có thể thay đổi giữa các lần chạy | Pin commit/digest và xác minh nguồn |
| Chia sẻ cache giữa PR và release | Job không tin cậy có thể đầu độc dữ liệu build | Phân vùng cache và xác minh nội dung |
| Triển khai theo tag artifact | Tag có thể bị di chuyển sang nội dung khác | Dùng digest và xác minh provenance |
| Chèn trực tiếp dữ liệu sự kiện vào shell | Có nguy cơ command injection | Truyền qua biến môi trường và kiểm tra allowlist |
| Chỉ khai báo environment trong YAML | Có thể thiếu reviewer hoặc branch restriction thực tế | Kiểm tra protected environment và policy của nền tảng |

## 11. Quy trình review một cấu hình pipeline

Khi review workflow hoặc thay đổi cấu hình, hãy đi theo thứ tự sau:

1. **Xác định trigger:** sự kiện nào chạy workflow, ai có thể tạo sự kiện và job nào được kích hoạt?
2. **Đọc điều kiện job:** nhánh, tag, actor, event và input nào quyết định một job có chạy không?
3. **Kiểm tra quyền:** quyền workflow và từng job có đúng phạm vi cần thiết không? Có quyền ghi, secret hoặc OIDC nào không cần thiết không?
4. **Kiểm tra runner:** pool, image, isolation, network, cache và vòng đời runner có phù hợp mức tin cậy của đầu vào không?
5. **Kiểm tra môi trường:** secret, reviewer, branch/tag rule và quyền triển khai có được cấu hình đúng ở nền tảng không?
6. **Truy nguồn đầu vào:** source ref, action, dependency, image, tham số và artifact có định danh bất biến hoặc cơ chế xác minh không?
7. **Kiểm tra luồng dữ liệu:** output, cache và artifact giữa job có thể bị sửa hoặc dùng sai mức tin cậy không?
8. **Xác minh gate:** test, scan, provenance, phê duyệt và policy có bắt buộc trước khi publish/deploy không?
9. **Kiểm tra audit:** có thể truy từ lần chạy đến revision, runner, danh tính, digest và người phê duyệt không?
10. **Ghi nhận quyết định:** lưu lý do cấp quyền, ngoại lệ, chủ sở hữu và thời hạn rà soát.

## 12. Checklist cấu hình

- [ ] Trigger và điều kiện chạy được khai báo rõ theo loại sự kiện, nhánh và tag.
- [ ] Quyền mặc định của workflow được giới hạn và quyền từng job được khai báo tường minh.
- [ ] Job kiểm thử, publish, ký và deploy có danh tính và quyền tách biệt.
- [ ] Runner được chọn theo mức độ tin cậy của mã; runner không chia sẻ dữ liệu nhạy cảm giữa các mức tin cậy.
- [ ] Image runner, công cụ và action được quản lý phiên bản; action bên ngoài được pin theo commit SHA.
- [ ] Môi trường staging/production có rule bảo vệ, giới hạn ref và phê duyệt phù hợp.
- [ ] Secret chỉ được cấp cho job/môi trường cần dùng; OIDC trust policy có điều kiện cụ thể.
- [ ] Dependency, image nền, source ref và artifact có nguồn gốc hoặc định danh có thể xác minh.
- [ ] Input từ pull request, webhook và dispatch được kiểm tra kiểu, allowlist và ngữ nghĩa.
- [ ] Cache/output/artifact được phân vùng, kiểm tra tính toàn vẹn và không chứa secret.
- [ ] Security gate và xác minh provenance là điều kiện bắt buộc trước phát hành/triển khai.
- [ ] Thay đổi workflow và policy được review, kiểm tra tự động và ghi nhận audit.

Khi quyền, runner, môi trường và nguồn đầu vào được khai báo tường minh, reviewer có thể lần theo một job từ sự kiện kích hoạt đến danh tính, máy chạy và tài nguyên mà nó tác động. Điều đó giúp pipeline giữ được nguyên tắc đặc quyền tối thiểu, bảo vệ ranh giới giữa mã chưa tin cậy và quy trình phát hành, đồng thời tạo đủ bằng chứng để kiểm toán artifact và bước triển khai.
