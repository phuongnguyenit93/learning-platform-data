# Đánh giá rủi ro trước khi chạy thành phần ngoài trong job có bí mật

Trong module `DEVSECOPS_PIPELINE_SECURITY`, workflow CI/CD thường sử dụng action, plugin, script cài đặt, package, container image và dịch vụ do bên thứ ba cung cấp. Các thành phần này giúp chuẩn hóa build, kiểm thử, quét bảo mật và phát hành. Tuy nhiên, khi chạy trong một job có secret hoặc credential, mã bên thứ ba có thể hoạt động trong cùng ngữ cảnh với token, biến môi trường, workspace, filesystem và kết nối mạng của job. Một thành phần bị xâm nhập hoặc có hành vi vượt quá mục đích có thể làm lộ credential, thay đổi artifact hoặc mở đường đến hệ thống triển khai.

Vì vậy, trước khi chạy thành phần ngoài trong job có bí mật, nhóm cần đánh giá cả **nguồn gốc và tính toàn vẹn của thành phần**, **quyền mà job cung cấp**, **dữ liệu mà thành phần có thể đọc/ghi**, **hành vi mạng**, **dependency bắc cầu** và **khả năng kiểm toán**. Việc một action phổ biến, có nhiều lượt sử dụng hoặc được pin theo phiên bản không tự chứng minh nó an toàn. Quyết định sử dụng phải dựa trên bằng chứng phù hợp với mức độ nhạy cảm của job.

## 1. Xác định thành phần ngoài và ngữ cảnh thực thi

“Thành phần bên thứ ba” không chỉ là action được gọi bằng một dòng `uses`. Bất kỳ mã hoặc dịch vụ nào không do nhóm trực tiếp kiểm soát và được pipeline nạp, thực thi hoặc tin cậy đều có thể tạo ra rủi ro chuỗi cung ứng.

| Loại thành phần | Ví dụ | Ranh giới cần đánh giá |
|---|---|---|
| CI action/plugin | Action của marketplace, plugin Jenkins, task extension | Mã thực thi, quyền token, input/output, dependency và cập nhật phiên bản |
| Reusable workflow | Workflow dùng lại từ repository khác | Workflow caller/callee, quyền được truyền, secret mapping và revision được tham chiếu |
| Script cài đặt | Script tải qua `curl`, package bootstrapper, installer shell/PowerShell | Nguồn tải, tính toàn vẹn, lệnh chạy và quyền của process |
| Package/tool | Package npm, pip, Maven, NuGet, binary CLI | Registry, maintainer, dependency bắc cầu, install hook và checksum |
| Container image | Image scanner, build tool, deploy helper | Image digest, base image, entrypoint, user, capability và mount |
| Git submodule/source checkout | Repository phụ hoặc mã build được kéo về | Repository owner, commit, quyền truy cập và script được gọi |
| Dịch vụ SaaS/API | Scanner hosted, release service, artifact broker | Dữ liệu gửi đi, quyền OAuth/App, retention và trust boundary |
| Runner extension | Agent helper, credential provider, cache plugin | Quyền trên host, process, workspace, token và mạng |

Trước khi đánh giá, hãy xác định chính xác thành phần nào sẽ chạy, ở job nào, trên runner nào, trong sự kiện nào và với credential nào. Một action chạy trong job kiểm thử không có secret có thể có mức rủi ro khác với cùng action chạy trong job publish có quyền ghi registry hoặc job deploy có quyền production.

Không đánh giá thành phần tách rời khỏi workflow. Cần xem cả chuỗi gọi: workflow nạp action, action gọi script, script tải package, package chạy install hook và các tiến trình con kế thừa biến môi trường. Một thành phần có thể không trực tiếp đọc secret trong mã nguồn nhưng vẫn có thể truy cập chúng qua process environment hoặc dịch vụ credential mà job cho phép.

## 2. Lập danh sách quyền và dữ liệu mà job có thể cung cấp

Rủi ro của thành phần ngoài phụ thuộc vào quyền sẵn có trong job. Trước khi review thành phần, hãy lập inventory của ngữ cảnh thực thi.

| Tài nguyên trong job | Câu hỏi cần trả lời | Ví dụ rủi ro |
|---|---|---|
| Secret/biến môi trường | Secret nào được đưa vào job và bước nào có thể đọc? | Action đọc token registry hoặc API key |
| CI token | Token có quyền đọc/ghi repository, package, release hay không? | Plugin dùng token ghi để sửa repository |
| Workload identity | Job có thể yêu cầu OIDC token hoặc assume role không? | Action lấy credential cloud ngắn hạn |
| Filesystem/workspace | Thành phần đọc/ghi được thư mục nào, file credential nào? | Script đọc file cấu hình hoặc ghi đè artifact |
| Cache/output | Thành phần có thể ghi dữ liệu được job tin cậy khác đọc không? | Đầu độc cache hoặc output giữa job |
| Network | Có thể kết nối registry, metadata service, API nội bộ hoặc internet nào? | Gửi secret ra endpoint bên ngoài hoặc tải payload bổ sung |
| Process/runner | Có thể spawn process, truy cập socket, service account hoặc host interface nào? | Lạm dụng container socket hoặc credential trên runner |
| Artifact | Có thể sửa binary, image, SBOM, provenance hoặc signing input không? | Thay artifact trước khi ký/phát hành |
| Log | Có thể ghi input, environment, request/response hoặc debug trace không? | Làm lộ token trong log hoặc report |

Hãy phân biệt quyền khai báo trong workflow với quyền thực tế của runner. Một job có `contents: read` vẫn có thể chạy trên máy chứa credential tĩnh hoặc có network access rộng. Ngược lại, job có `id-token: write` cho phép các bước trong job yêu cầu OIDC token theo cơ chế nền tảng; role mà dịch vụ đích cấp còn phụ thuộc trust policy. Cần đánh giá toàn bộ đường truy cập, không chỉ một trường permission.

## 3. Xác minh nguồn gốc và danh tính nhà cung cấp

Nguồn tải đáng tin là bước đầu tiên, nhưng không đủ. Hãy xác định ai duy trì thành phần, ai có quyền phát hành, repository nguồn có được bảo vệ không và quy trình release có thể kiểm tra được không.

Các câu hỏi cần đặt ra:

- Thành phần đến từ repository, registry hoặc marketplace chính thức nào?
- Nhà cung cấp hoặc maintainer là ai? Có thể xác minh danh tính và quyền quản lý repository không?
- Repository có hoạt động bảo trì, quy trình review và lịch sử phát hành rõ ràng không?
- Có thông báo bảo mật, chính sách xử lý lỗ hổng và kênh liên hệ không?
- Bản phát hành có chữ ký, checksum, provenance hoặc attestation để xác minh không?
- Có thay đổi quyền sở hữu, maintainer, namespace hoặc package transfer gần đây không?
- Nhà cung cấp có thu thập telemetry hoặc gửi dữ liệu về dịch vụ bên ngoài không?
- Có thể tải và lưu bản sao đã kiểm duyệt trong registry nội bộ không?

Không dùng số lượt tải, số sao hoặc mức độ phổ biến làm bằng chứng duy nhất. Một package phổ biến vẫn có thể bị chiếm tài khoản maintainer, bị phát hành phiên bản độc hại hoặc có dependency bị xâm nhập. Ngược lại, một thành phần ít phổ biến có thể phù hợp nếu nguồn gốc, mã nguồn, quy trình phát hành và phạm vi quyền được xác minh tốt.

Với dịch vụ SaaS, đánh giá thêm dữ liệu được gửi đi, vị trí xử lý/lưu trữ, thời gian lưu, quyền truy cập của nhân viên nhà cung cấp, khả năng xóa dữ liệu và cơ chế thu hồi OAuth/App authorization. Không gửi source, log hoặc secret đến dịch vụ ngoài nếu chưa có cơ sở nghiệp vụ và phê duyệt phù hợp.

## 4. Pin phiên bản và xác minh tính toàn vẹn

Pinning giúp pipeline sử dụng đúng mã đã được review, giảm nguy cơ một tag hoặc nhãn thay đổi âm thầm. Nhưng pinning chỉ xác định phiên bản; nó không chứng minh phiên bản đó không có lỗ hổng hoặc không độc hại.

Ưu tiên theo loại thành phần:

| Thành phần | Cách cố định | Bằng chứng bổ sung |
|---|---|---|
| GitHub Action | Commit SHA đầy đủ, không chỉ tag di động | Review source, release notes, provenance/attestation nếu có |
| Reusable workflow | Commit SHA hoặc ref bất biến được quản lý | Review workflow, caller/callee permissions và secret mapping |
| Container image | Digest `sha256:...` | Image signature, provenance, SBOM và scan result |
| Package | Phiên bản cụ thể và lockfile; checksum khi hỗ trợ | Registry origin, package signature/provenance và dependency tree |
| Binary/installer | Version và checksum/chữ ký đã xác minh | Nguồn tải, signer identity và build provenance |
| Script từ URL | Revision/commit hoặc artifact bất biến | Kiểm tra nội dung trước khi thực thi; xác minh checksum/chữ ký |

Ví dụ tham chiếu action theo commit SHA:

```yaml
steps:
  - name: Run approved scanner
    uses: vendor/security-scan@<FULL_COMMIT_SHA_REVIEWED>
```

`<FULL_COMMIT_SHA_REVIEWED>` là placeholder, không phải giá trị có thể sao chép vào workflow. Cần thay bằng SHA đầy đủ của commit đã được kiểm tra. Ghi lại phiên bản, nguồn, ngày review và người phê duyệt trong hồ sơ dependency hoặc pull request.

Với package, giữ lockfile được review và tránh cài đặt từ registry không được phép. Với image, dùng digest thay vì tag như `latest`. Với script cài đặt, tránh chạy trực tiếp nội dung tải từ URL mà không kiểm tra. Nếu không có chữ ký/provenance, cần áp dụng biện pháp bù trừ như review source, checksum độc lập và lưu bản sao đã phê duyệt.

## 5. Review mã và hành vi thực thi

Khi thành phần có mã nguồn công khai hoặc có thể kiểm tra, review tập trung vào những điểm có thể làm lộ dữ liệu hoặc mở rộng quyền.

Các vùng cần xem xét:

- Đọc biến môi trường, secret, file cấu hình và credential helper.
- Truy cập CI token, OIDC endpoint, metadata service hoặc socket của runner.
- Gửi dữ liệu ra network, telemetry endpoint hoặc domain không được giải thích.
- Tải và thực thi mã tiếp theo trong lúc chạy.
- Thay đổi PATH, shell profile, Git config, credential store hoặc trust store.
- Ghi file ngoài workspace, sửa artifact, cache hoặc output của job.
- Chạy lệnh với quyền root/admin hoặc yêu cầu capability đặc biệt.
- Thực thi install script, lifecycle hook, post-action hoặc tiến trình nền.
- Xử lý input không tin cậy trong shell, template, SQL hoặc câu lệnh hệ thống.
- Ghi log request/response, command line hoặc dữ liệu nhạy cảm.

Review cần xem cả mã chính và dependency bắc cầu. Một action có mã nguồn ngắn nhưng cài thêm package không cố định hoặc gọi script từ URL khác có thể đưa phần lớn rủi ro vào chuỗi phụ thuộc. Với thành phần đóng, không thể review source, hãy yêu cầu bằng chứng thay thế như chứng nhận, tài liệu hành vi, chữ ký, SBOM, đánh giá độc lập và khả năng kiểm soát dữ liệu.

Không cần đọc thủ công mọi dòng mã trong mọi trường hợp. Có thể dùng scanner, static analysis, dependency review và sandbox để bổ sung bằng chứng. Tuy nhiên, kết quả tự động không thay thế quyết định về quyền: ngay cả mã không có finding đã biết vẫn không nên được cấp secret không cần thiết.

## 6. Đánh giá dependency bắc cầu và chuỗi cài đặt

Một thành phần có thể kéo theo nhiều dependency khác, trong đó một package gián tiếp có quyền chạy mã trong lúc cài đặt hoặc thực thi. Cần biết toàn bộ dependency tree, nguồn registry, phiên bản và lifecycle hook.

Các biện pháp kiểm soát:

1. Duy trì lockfile và review thay đổi dependency.
2. Cố định phiên bản trực tiếp lẫn gián tiếp khi hệ sinh thái hỗ trợ.
3. Dùng registry được phê duyệt hoặc proxy nội bộ có chính sách kiểm soát.
4. Xác minh checksum/chữ ký và provenance của package khi có.
5. Quét lỗ hổng, malware và license theo chính sách tổ chức.
6. Kiểm tra install scripts, postinstall hooks và package manager plugins.
7. Theo dõi maintainer, quyền publish và thay đổi namespace của package quan trọng.
8. Tạo SBOM hoặc dependency inventory cho toolchain và artifact.

Không nên chạy lệnh cài đặt không cố định trong job có secret, ví dụ tải script mới nhất rồi thực thi ngay. Nếu thành phần cần bootstrap dependency, hãy tạo image hoặc bundle đã kiểm duyệt trước, rồi sử dụng phiên bản cố định trong pipeline phát hành.

## 7. Đánh giá quyền mà thành phần yêu cầu

Thành phần ngoài cần được cấp đúng quyền cho tác vụ của nó. Một action quét source thường chỉ cần đọc repository và ghi report. Nó không cần ghi mã nguồn, tạo tag release, publish package hoặc deploy production.

| Mục đích thành phần | Quyền có thể cần | Quyền cần xem xét từ chối |
|---|---|---|
| Checkout source | Đọc repository | Ghi repository, quản trị branch |
| Static analysis | Đọc source, ghi report của job | Đọc secret phát hành, publish artifact |
| Dependency scanner | Đọc lockfile/package metadata và artifact cần quét | Ghi registry, xóa package |
| Container scanner | Đọc image theo digest, ghi kết quả scan | Đẩy image thay thế, sửa tag release |
| Release helper | Đọc artifact đã kiểm chứng, ghi đúng registry | Đọc secret không liên quan, deploy production |
| Deployment action | Đọc digest, gọi API môi trường đích | Ghi source, ký artifact hoặc quản trị toàn cloud |
| Signing client | Yêu cầu dịch vụ ký cho digest đã xác định | Đọc private key thô, ký tùy ý mọi nội dung |

Nếu một action yêu cầu quyền rộng hơn chức năng dự kiến, hãy hỏi nhà cung cấp lý do và tìm cách thu hẹp. Nếu không thể thu hẹp, cân nhắc thay thế hoặc chạy nó trong job riêng không có secret, rồi chỉ chuyển kết quả đã xác minh sang job đặc quyền.

## 8. Cô lập thành phần ngoài khỏi secret

Nguyên tắc an toàn nhất là không để mã bên thứ ba không cần thiết chạy trong cùng job với secret. Khi phải sử dụng thành phần ngoài trong một job có credential, hãy giảm khả năng tiếp cận credential và dữ liệu nhạy cảm.

Các cách thiết kế:

- Tách job kiểm tra/scan khỏi job publish hoặc deploy.
- Job chạy action bên thứ ba chỉ nhận token đọc hoặc không có token nếu không cần.
- Chỉ đưa secret vào đúng step/job cần dùng; không đặt secret ở cấp workflow nếu nhiều step không cần.
- Không để action không tin cậy chạy trước hoặc sau step nhận secret trong cùng job nếu nó có thể truy cập environment hoặc workspace.
- Dùng runner tạm thời, workspace sạch và cache phân vùng.
- Giới hạn egress, chỉ cho phép endpoint cần thiết.
- Không gắn production role hoặc `id-token: write` vào job chạy plugin không cần federation.
- Tránh truyền secret qua output, artifact, cache hoặc command-line argument.
- Dùng credential ngắn hạn, scope hẹp và thu hồi khi hoàn tất.

Trong nhiều nền tảng CI, các step trong cùng job chia sẻ một số tài nguyên như workspace và environment. Vì vậy, tách step không phải ranh giới cô lập đủ mạnh để bảo vệ secret khỏi một step độc hại. Nếu cần cách ly, hãy tách sang job/runner riêng và chỉ chuyển dữ liệu không nhạy cảm đã xác minh.

### Ví dụ tách job scan khỏi job publish

```yaml
name: third-party-component-boundary

on:
  push:
    branches: [main]

permissions: {}

jobs:
  scan:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run approved scanner
        uses: vendor/security-scan@<APPROVED_FULL_COMMIT_SHA>
        with:
          output: scan-report.json
      - name: Upload report
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: scan-report
          path: scan-report.json

  publish:
    needs: scan
    runs-on: ubuntu-24.04
    if: github.ref == 'refs/heads/main'
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify source and scan result
        run: ./ci/verify-release-evidence.sh
      - name: Obtain scoped identity and publish
        run: ./ci/publish-with-workload-identity.sh
```

Các SHA trong ví dụ là placeholder và phải thay bằng commit SHA đầy đủ đã được review. Đây là cấu hình minh họa cho GitHub Actions; môi trường `release`, branch protection, OIDC trust policy và registry permission cần được cấu hình riêng. Job `scan` chỉ có quyền đọc source và không nhận secret phát hành. Job `publish` có quyền ghi package và yêu cầu OIDC token, vì vậy chỉ nên chạy trên revision tin cậy và không nên gọi action bên thứ ba chưa được đánh giá trong cùng job.

Artifact report giữa hai job là dữ liệu đầu vào cần xác minh. Job publish cần kiểm tra run ID, repository, commit SHA, digest và trạng thái scan; không coi tên file hoặc việc job scan thành công là bằng chứng đầy đủ. Nếu scanner là gate bắt buộc, xác minh kết quả theo schema và policy đã định nghĩa trước khi publish.

## 9. Kiểm soát input và output của thành phần

Thành phần bên thứ ba có thể nhận input từ pull request, branch name, issue/comment, webhook, file cấu hình hoặc biến môi trường. Input cần được kiểm tra theo schema và allowlist trước khi đưa vào shell, template hoặc API.

Không nội suy trực tiếp dữ liệu không tin cậy vào câu lệnh shell. Truyền qua biến môi trường hoặc input có kiểu, sau đó xác thực định dạng và ý nghĩa. Không giả định action sẽ tự xử lý injection an toàn nếu tài liệu không mô tả rõ.

Output cũng cần được kiểm soát:

- Xác định field nào là dữ liệu, field nào có thể ảnh hưởng điều kiện workflow.
- Không dùng output do thành phần không tin cậy tạo ra để chọn role, environment hoặc registry đích mà không kiểm tra.
- Không để output chứa secret hoặc credential.
- Xác minh report, artifact và digest trước khi job khác sử dụng.
- Hạn chế quyền ghi cache và artifact; tách vùng lưu theo mức tin cậy.
- Ghi nhận phiên bản thành phần và run ID đã tạo output.

Một scanner có thể trả về trạng thái `success` nhưng report vẫn có thể thiếu, sai schema hoặc thuộc commit khác. Gate cần kiểm tra cả mã thoát, tính đầy đủ của report, revision được quét và policy threshold.

## 10. Đánh giá mạng và dữ liệu gửi ra ngoài

Thành phần bên thứ ba có thể gọi endpoint bên ngoài để tải dependency, kiểm tra license, gửi telemetry hoặc tải kết quả lên SaaS. Trong job có secret, khả năng mạng rộng làm tăng nguy cơ exfiltration.

Trước khi cho phép chạy, xác định:

- Domain/IP và dịch vụ mà thành phần cần kết nối.
- Dữ liệu được gửi đi: source code, package metadata, log, report, token hay environment metadata.
- Có telemetry mặc định hoặc crash reporting không?
- Có thể tắt telemetry hoặc giới hạn dữ liệu gửi không?
- TLS và xác minh chứng thư có được bật đúng không?
- Có endpoint nội bộ, cloud metadata service hoặc registry nhạy cảm nào mà runner không cần truy cập không?
- Có proxy/egress policy để giới hạn kết nối không?

Không cho phép runner có secret truy cập internet không giới hạn nếu công việc chỉ cần một vài registry/API xác định. Có thể dùng egress proxy hoặc firewall allowlist theo nhóm runner. Tuy nhiên, allowlist cần được thiết kế theo domain/IP thực tế và cập nhật có kiểm soát; không mở rộng tùy tiện khi một action yêu cầu thêm endpoint.

Với SaaS scanner, gửi source code hoặc artifact có thể tạo rủi ro dữ liệu và quyền sở hữu trí tuệ. Xác minh điều khoản, data retention, vùng xử lý, quyền truy cập và cách xóa dữ liệu. Nếu không thể chứng minh dịch vụ phù hợp với phân loại dữ liệu, dùng scanner nội bộ hoặc chạy ở runner không có secret.

## 11. Bằng chứng và tiêu chí chấp nhận

Quyết định chấp nhận một thành phần nên dựa trên bằng chứng có thể lưu và xem lại. Một bảng đánh giá giúp nhóm ghi nhận lý do chấp thuận, hạn chế và người chịu trách nhiệm.

| Tiêu chí | Bằng chứng cần thu thập | Kết quả cần ghi |
|---|---|---|
| Nguồn gốc | Repository/registry chính thức, maintainer, ownership | Xác minh được/không xác minh được |
| Tính toàn vẹn | Commit SHA, digest, checksum, chữ ký | Định danh bất biến và cách xác minh |
| Bảo trì | Release history, security policy, advisory | Đang được duy trì, rủi ro EOL hoặc không rõ |
| Mã và dependency | Source review, SBOM, lockfile, scan | Finding, dependency đáng chú ý và ngoại lệ |
| Quyền | Token scope, secret access, filesystem, network | Quyền tối thiểu và quyền không cần thiết |
| Hành vi dữ liệu | Input/output, telemetry, log, data retention | Dữ liệu được đọc, ghi và gửi đi |
| Cô lập | Runner, job boundary, cache và network policy | Cách ngăn tiếp cận secret và job khác |
| Kiểm toán | Version, owner, approval, run ID, artifact evidence | Có thể truy xuất và thu hồi |

Có thể dùng thang quyết định ba mức:

- **Chấp nhận:** nguồn gốc và phiên bản xác định được; quyền phù hợp; hành vi dữ liệu rõ; không có finding vượt ngưỡng; có owner và kế hoạch cập nhật.
- **Chấp nhận có điều kiện:** còn rủi ro có thể kiểm soát bằng cô lập, quyền thấp, egress hạn chế, không cấp secret hoặc thời hạn ngoại lệ rõ ràng.
- **Từ chối:** nguồn gốc không xác minh được, yêu cầu quyền không phù hợp, hành vi gửi dữ liệu không minh bạch, lỗ hổng nghiêm trọng chưa xử lý hoặc không thể cô lập khỏi credential nhạy cảm.

Không chấp nhận chỉ vì “cần cho build chạy”. Nếu thành phần cần quyền rộng hơn nhiệm vụ, hãy tìm cách thay thế, tự xây dựng phần tối thiểu cần thiết hoặc tách nó khỏi job có bí mật.

## 12. Kiểm tra và phê duyệt trước khi đưa vào pipeline

Quy trình review có thể tổ chức thành các bước:

1. **Ghi nhận yêu cầu:** ai đề xuất, thành phần dùng cho mục đích gì và job nào cần nó?
2. **Phân loại dữ liệu:** job có secret, token ghi, OIDC, dữ liệu khách hàng hoặc quyền production không?
3. **Xác minh nguồn:** kiểm tra repository/registry, maintainer và nguồn phát hành.
4. **Cố định phiên bản:** chọn commit SHA, digest hoặc package version/lockfile cụ thể.
5. **Đánh giá mã và dependency:** review quyền, network, install hook, telemetry và dependency bắc cầu.
6. **Đánh giá quyền job:** xác định token, secret, filesystem, cache, network và tài nguyên có thể truy cập.
7. **Chạy thử cô lập:** dùng runner tạm thời, dữ liệu giả và không có secret thật; quan sát network, file và process nếu cần.
8. **Định nghĩa điều kiện sử dụng:** job/event/ref/environment nào được phép gọi thành phần?
9. **Phê duyệt:** owner kỹ thuật và owner bảo mật chấp thuận theo mức rủi ro; ghi nhận ngoại lệ.
10. **Giám sát sau khi dùng:** theo dõi advisory, release mới, thay đổi maintainer, quyền và hành vi bất thường.

Với thành phần có quyền cao hoặc được sử dụng rộng, yêu cầu review độc lập và phê duyệt của nhóm nền tảng/bảo mật. Với thay đổi phiên bản, lặp lại đánh giá ở mức phù hợp; không tự động tin mọi phiên bản mới của một thành phần đã được chấp thuận trước đó.

## 13. Quản lý cập nhật, thu hồi và ứng phó

Chấp thuận một phiên bản không có nghĩa chấp thuận vĩnh viễn. Maintainer có thể thay đổi, package có thể bị chuyển quyền sở hữu, dependency mới có thể có lỗ hổng và một action có thể thay đổi hành vi ở phiên bản kế tiếp.

Hãy duy trì:

- Danh mục thành phần ngoài, phiên bản, digest/commit, nguồn và owner.
- Mục đích sử dụng, workflow/job được phép gọi và quyền được cấp.
- SBOM hoặc dependency tree cho thành phần quan trọng.
- Ngày review gần nhất, ngoại lệ và hạn rà soát tiếp theo.
- Kênh theo dõi advisory, release và sự cố của nhà cung cấp.
- Quy trình pin phiên bản mới, kiểm thử, phê duyệt và promote.

Khi phát hiện thành phần bị xâm nhập hoặc có lỗ hổng nghiêm trọng:

1. Ngừng gọi phiên bản bị ảnh hưởng hoặc khóa job có secret nếu cần.
2. Xác định repository, workflow, run ID và runner đã thực thi thành phần.
3. Thu hồi/rotate credential có thể đã bị truy cập.
4. Kiểm tra audit log của registry, cloud, secret manager và môi trường triển khai.
5. Xác định artifact, cache, report hoặc image được tạo trong khoảng thời gian liên quan.
6. Thu hồi artifact hoặc tag bị nghi ngờ; build lại từ nguồn và phiên bản đã xác minh.
7. Cập nhật dependency pin/policy và kiểm thử lại đường chạy.
8. Ghi nhận phạm vi ảnh hưởng, bằng chứng, owner và quyết định phục hồi.

Nếu một action có thể truy cập secret trong nhiều repository, việc ứng phó cần xem xét toàn bộ phạm vi cài đặt và quyền, không chỉ repository đầu tiên phát hiện. Cần rà soát các lần chạy trước đó và xác định credential nào có thể đã bị lộ.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ pin tag phiên bản | Tag có thể được di chuyển sang mã khác | Pin commit SHA hoặc digest bất biến |
| Cho rằng action phổ biến là an toàn | Không đánh giá ownership, dependency hoặc hành vi thực tế | Thu thập bằng chứng nguồn gốc, review và quyền |
| Chạy action bên ngoài trong job có secret | Action có thể truy cập credential của job | Tách job hoặc loại bỏ secret khỏi ngữ cảnh |
| Chỉ review action chính | Dependency bắc cầu hoặc installer có thể chạy mã khác | Kiểm tra dependency tree, lockfile và install hook |
| Cho phép network egress rộng | Thành phần có thể gửi dữ liệu ra endpoint ngoài dự kiến | Allowlist endpoint và theo dõi egress |
| Dùng `curl | sh` trong job phát hành | Chạy nội dung tải động với quyền job | Pin artifact, xác minh chữ ký/checksum và review trước |
| Dùng chung cache giữa job không tin cậy và job phát hành | Đầu độc cache hoặc dữ liệu đầu vào | Phân vùng cache và xác minh nội dung |
| Coi step là ranh giới cô lập | Step độc hại có thể tiếp cận workspace/environment chung | Tách job/runner và chỉ chuyển dữ liệu đã xác minh |
| Tin report chỉ vì action trả về success | Report có thể thiếu, sai revision hoặc bị giả mạo | Kiểm tra schema, run ID, commit, digest và policy |
| Không có quy trình thu hồi | Thành phần bị xâm nhập tiếp tục chạy trong pipeline | Duy trì inventory, owner và khả năng disable nhanh |

## 15. Checklist đánh giá thành phần ngoài trong job có bí mật

- [ ] Xác định chính xác action/plugin/script/package/image/dịch vụ và job sẽ sử dụng nó.
- [ ] Xác định secret, CI token, OIDC, filesystem, cache, network và artifact mà job có thể truy cập.
- [ ] Xác minh repository/registry nguồn, maintainer, ownership và quy trình phát hành.
- [ ] Pin commit SHA, digest hoặc phiên bản bất biến; xác minh checksum/chữ ký/provenance khi có.
- [ ] Review mã, install hook, tiến trình con, telemetry và dependency bắc cầu.
- [ ] Đánh giá input/output và khả năng ghi cache, artifact, log hoặc thay đổi môi trường.
- [ ] Giới hạn quyền token và role; từ chối quyền không cần thiết.
- [ ] Không cấp secret hoặc OIDC cho job chạy mã ngoài chưa được tin cậy.
- [ ] Tách thành phần ngoài khỏi job publish/deploy nếu không cần chạy cùng credential.
- [ ] Dùng runner tạm thời, workspace sạch và egress hạn chế.
- [ ] Kiểm thử trong môi trường cô lập với dữ liệu giả trước khi dùng credential thật.
- [ ] Có owner, approval, version record, SBOM/evidence và lịch rà soát.
- [ ] Có cách vô hiệu hóa thành phần, thu hồi credential và xác định artifact bị ảnh hưởng.

Thành phần ngoài chỉ nên được chạy trong job có bí mật khi nhóm hiểu được nguồn gốc, mã và dependency, phạm vi dữ liệu, quyền thực thi và hành vi mạng của nó. Khi không thể chứng minh các điều kiện đó, hãy loại secret khỏi job, tách thành phần sang runner riêng hoặc chọn giải pháp khác. Ranh giới quan trọng nhất là bảo đảm mã chưa được tin cậy không thể sử dụng credential chỉ vì nó được đặt cạnh một bước phát hành trong cùng pipeline.
