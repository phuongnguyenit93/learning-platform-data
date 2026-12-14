# Tách môi trường tạo gói khỏi môi trường có quyền công bố

Trong pipeline CI/CD, bước tạo package thường phải thực thi mã của dự án: cài dependency, chạy build script, tạo archive hoặc image. Những bước này xử lý source và dependency, nên phải được xem là môi trường có thể bị mã nguồn hoặc thành phần bên thứ ba tác động. Nếu cùng môi trường đó có token ghi registry, quyền tạo release hoặc credential production, một script độc hại có thể dùng quyền phát hành để thay thế package hợp lệ bằng nội dung khác.

Trong phần **Bản dựng có kiểm chứng** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **tách môi trường tạo gói khỏi môi trường có quyền công bố**. Phạm vi module là bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Mục tiêu là tạo package trong job ít quyền, chuyển artifact bất biến qua ranh giới được kiểm soát, xác minh nguồn gốc và digest, rồi chỉ cấp quyền publish trong job riêng có runner, identity và approval phù hợp.

## 1. Phân biệt tạo gói, công bố và triển khai

Các bước này thường nằm gần nhau trong một workflow nhưng có mục tiêu và quyền khác nhau:

| Hoạt động | Công việc | Quyền điển hình |
|---|---|---|
| Build | Biên dịch source, chạy test, tạo binary hoặc image | Đọc source; đọc dependency; không cần quyền publish |
| Package | Đóng gói file đã build thành tarball, archive hoặc image | Ghi workspace/artifact tạm; không cần quyền ghi registry |
| Verify | Kiểm tra digest, provenance, SBOM, chữ ký và security gate | Đọc artifact và bằng chứng; thường chỉ cần quyền đọc |
| Publish | Đưa đúng package đã xác minh lên registry hoặc release store | Quyền ghi đúng package/namespace; credential chỉ ở job này |
| Deploy | Đưa artifact đã phát hành vào môi trường chạy | Danh tính deploy riêng, role giới hạn tài nguyên và environment có approval |

**Tạo package không đồng nghĩa với công bố package.** Các lệnh như `npm pack`, `dotnet pack`, `mvn package` hoặc `docker build` có thể chạy trong job build. Việc upload candidate lên artifact store nội bộ cũng không cần quyền ghi vào registry phát hành. Quyền publish chỉ cần xuất hiện khi artifact đã qua các bước kiểm tra và cần được đưa vào kho chính thức.

Cũng cần phân biệt publish và deploy. Một package được công bố lên registry chưa chắc đã được triển khai production. Hai hành động có thể có người phê duyệt, identity, credential và audit trail khác nhau. Không dùng một token quyền rộng cho cả publish lẫn deploy chỉ để rút ngắn workflow.

## 2. Mô hình đe dọa khi dùng chung môi trường

Giả sử job build cài dependency, chạy script của dự án và tạo package. Nếu job này cũng có token `packages: write`, mã chạy trong dependency hoặc build script có thể đọc token từ environment, gọi API registry hoặc thay đổi package trước khi công bố. Một pull request từ fork càng không nên chạy trong môi trường có quyền publish.

Các tình huống cần mô hình hóa:

- Build script hoặc lifecycle hook bị sửa để đọc token publish.
- Dependency bị chiếm quyền thực thi mã trong lúc cài đặt.
- Action bên thứ ba trong job có thể truy cập token và workspace.
- Job dùng self-hosted runner lâu dài, nơi credential hoặc file từ lần chạy trước còn tồn tại.
- Artifact bị thay sau bước test nhưng trước bước publish.
- Job publish tải nhầm artifact từ pull request, workflow run khác hoặc commit khác.
- Publisher chạy script từ package trong môi trường có credential registry.
- Một người có quyền sửa workflow có thể bỏ điều kiện hoặc đưa secret vào job build.

Nếu build và publish cùng chạy trong một job, token publish thường hiện diện trong toàn bộ job context. Tách step trong cùng job không tạo ranh giới mạnh: các step chia sẻ runner, filesystem và nhiều thông tin ngữ cảnh. Tách thành job riêng với runner mới, quyền riêng và dữ liệu chuyển giao có xác minh giúp giảm phạm vi ảnh hưởng.

## 3. Kiến trúc tách môi trường và luồng promotion

Một thiết kế cơ bản có ba miền:

1. **Build/package:** nhận source đã xác định, chạy build và tạo candidate. Job chỉ có quyền đọc source và dependency, không nhận credential phát hành.
2. **Verify/promotion:** kiểm tra candidate, xác minh digest, provenance, source revision và security gate. Job chỉ đọc artifact và bằng chứng; không thực thi nội dung package.
3. **Publish:** chạy trong môi trường được bảo vệ, nhận đúng artifact đã xác minh và credential ghi đúng registry. Job không checkout rồi chạy lại script của dự án, không build lại package và không thực thi nội dung candidate.

```mermaid
flowchart LR
    A["Source commit đã review"] --> B["Build/package job<br/>quyền đọc"]
    B --> C["Candidate artifact<br/>digest bất biến"]
    C --> D["Verify job<br/>kiểm tra provenance và gate"]
    D --> E{"Đạt policy?"}
    E -->|Không| X["Dừng promotion"]
    E -->|Có| F["Publish job<br/>runner và identity riêng"]
    F --> G["Registry chính thức"]
    G --> H["Deploy job<br/>approval và role riêng"]
```

Artifact đi qua các job như dữ liệu cần xác minh. Publish job chỉ nhận candidate có danh tính rõ ràng: repository, workflow run, source commit, tên artifact và digest. Nếu artifact thay đổi sau khi xác minh, digest không còn khớp và promotion phải dừng.

Đối với hệ thống yêu cầu đảm bảo cao, dùng artifact store bất biến hoặc cơ chế promotion theo digest. Không tải lại package bằng tên mutable như `latest` rồi publish một nội dung khác. Không build lại ở publish job sau khi đã kiểm tra candidate; nếu phải build lại, đó là một build mới và cần chạy lại test, scan, provenance và phê duyệt.

## 4. Phân quyền theo job và theo tài nguyên

Quyền phải được cấp ở phạm vi nhỏ nhất cần thiết. Ví dụ với GitHub Actions:

| Job | `GITHUB_TOKEN` hoặc identity | Secret/credential |
|---|---|---|
| `build-package` | `contents: read` | Không có credential publish hoặc production |
| `verify-candidate` | Chỉ quyền đọc cần thiết | Không có token ghi registry |
| `publish` | `packages: write` cho GitHub Packages hoặc quyền ghi đúng registry | Token/credential chỉ có mặt trong bước publish |
| `deploy` | Quyền đọc artifact và `id-token: write` nếu dùng OIDC | Role cloud chỉ cho phép deploy tài nguyên mục tiêu |

Các điểm cần lưu ý:

- Đặt `permissions: contents: read` ở cấp workflow làm mặc định. Khai báo riêng quyền cho từng job cần thêm scope.
- Không cấp `packages: write`, `contents: write` hoặc `id-token: write` cho build job nếu nó không cần.
- Không dùng secret cấp repository cho toàn bộ workflow nếu chỉ publish job cần secret. Dùng environment secret hoặc truyền vào đúng step.
- Nếu registry hỗ trợ trusted publishing bằng OIDC, chỉ publish job mới nhận `id-token: write`; trust policy phải ràng buộc repository, workflow/ref hoặc environment.
- Nếu dùng token dài hạn, token phải giới hạn package/namespace, có thời hạn hoặc lịch luân chuyển, và được thu hồi khi không còn cần.
- Quyền runner, network và filesystem cũng là quyền. Job build không nên chạy trên runner có sẵn credential cloud hoặc truy cập mạng production.

`permissions` của GitHub Actions chỉ giới hạn `GITHUB_TOKEN`. Nó không tự giới hạn token riêng, secret, credential của runner hay quyền mạng. Vì vậy, phải kiểm tra toàn bộ danh tính và môi trường mà job có thể sử dụng.

## 5. Ranh giới giữa build runner và publish runner

Tách job chỉ có ý nghĩa khi môi trường thực thi thực sự được cô lập.

**Build runner** nên là môi trường dùng một lần hoặc được tái tạo, có quyền đọc source/dependency và truy cập các endpoint build cần thiết. Nó có thể chạy mã dự án nên phải được xem là có khả năng bị xâm nhập. Không đặt token registry, signing key, cloud credential hoặc secret production trên runner này.

**Publish runner** nên là runner hosted sạch hoặc self-hosted runner group riêng được harden và chỉ cho workflow phát hành đã review sử dụng. Không dùng chung workspace, Docker socket, home directory hoặc credential cache với build runner. Hạn chế network egress để chỉ truy cập artifact store, registry và dịch vụ xác minh cần thiết.

Nếu dùng self-hosted runner:

- Tạo runner group riêng cho publish; chỉ repository và workflow được phê duyệt mới sử dụng.
- Ưu tiên runner ephemeral/JIT và hủy instance sau job.
- Không chạy pull request/fork trên runner publish.
- Không để runner build truy cập máy quản trị runner hoặc network production.
- Đối chiếu runner ID với provisioning inventory và image đã được phê duyệt.
- Thu hồi runner credential, xóa workspace/volume và cập nhật inventory khi kết thúc.

Labels như `publisher` hoặc `production` chỉ hỗ trợ định tuyến. Quyền sử dụng phải được thực thi bằng runner group access, quyền đăng ký và policy của nền tảng.

## 6. Artifact promotion phải giữ nguyên byte đã xác minh

Candidate cần có định danh ổn định để chứng minh rằng package được publish chính là package đã test và scan.

Một promotion record nên chứa:

- Repository URI/ID và source commit SHA.
- Ref, event, workflow path/revision và run ID.
- Builder identity, runner/image version và toolchain.
- Artifact name, loại package, kích thước và digest.
- Provenance/attestation và danh tính signer/builder.
- SBOM, kết quả test, scan, license check và policy gate.
- Người hoặc policy phê duyệt publish, registry đích và package version.
- Publish result, registry digest/immutable version và thời điểm.

Digest nên được tính trên chính file candidate, ví dụ SHA-256 cho tarball hoặc OCI digest cho image. Publisher phải so sánh digest của dữ liệu vừa tải với digest đã được xác minh. Nếu registry trả về digest sau khi push, lưu và đối chiếu nó với digest mong đợi khi định dạng registry cho phép.

Không đặt manifest digest cạnh artifact rồi mặc nhiên tin cả hai nếu cùng do một job không tin cậy tạo ra. Manifest cần được liên kết với provenance/attestation có thể xác minh hoặc được ghi nhận qua một kênh kiểm soát độc lập. Checksum chỉ phát hiện thay đổi so với giá trị đã tin; nó không tự chứng minh nguồn tạo package là hợp lệ.

## 7. Xác minh provenance trước khi cấp quyền publish

Provenance phải trả lời được: artifact này được tạo từ repository/commit nào, bởi workflow và builder nào, với những đầu vào nào? Publish gate cần kiểm tra tối thiểu:

1. Repository và owner nằm trong allowlist.
2. Workflow identity và revision là workflow phát hành được bảo vệ.
3. Event/ref phù hợp, ví dụ push lên branch được bảo vệ hoặc tag release đã được kiểm soát.
4. Source commit SHA trùng với commit đã qua review và test.
5. Builder identity thuộc danh tính được tin cậy.
6. Artifact digest trùng với candidate đang chuẩn bị publish.
7. Các security gate bắt buộc đã thành công trên đúng artifact hoặc đúng build.
8. SBOM/provenance/chữ ký đáp ứng chính sách của tổ chức.

Attestation chỉ có giá trị khi xác minh cả signer/builder identity và các claim. Một file JSON tự tạo trong build job không tự trở thành provenance đáng tin. Nếu publisher chỉ ký lại artifact sau khi tải về, chữ ký đó chứng minh publisher đã ký file nào; nó không tự chứng minh file được tạo từ source đã review.

Nếu provenance không có hoặc không xác minh được, dừng publish và chuyển candidate sang quy trình điều tra/đánh giá. Không hạ security gate chỉ vì build job báo thành công.

## 8. Publisher không được thực thi nội dung package

Mục tiêu của publish job là đưa artifact đã xác minh vào registry. Job này không nên chạy script, plugin hoặc binary lấy từ chính package candidate.

Các thực hành cần tránh:

- Checkout source rồi chạy `npm install`, `npm run build` hoặc script dự án trong job có token publish.
- Cài package candidate để kiểm tra bằng cách thực thi lifecycle hook trong môi trường có credential.
- Chạy binary được đóng gói để “thử nhanh” trước khi publish.
- Dùng Dockerfile hoặc build script trong repository để build lại image ngay trong publisher job.
- Cho action bên thứ ba không cần thiết nhận token `packages: write`.
- Để token publish tồn tại trong environment của mọi step.

Thay vào đó, kiểm tra cấu trúc archive, metadata, digest, chữ ký và provenance bằng công cụ đã được tổ chức phê duyệt. Dùng publisher tool/action đã pin và review. Truyền credential vào đúng lệnh publish, tránh ghi token vào file hoặc log.

Với npm, nếu publish một tarball đã được tạo trước đó, cân nhắc dùng `npm publish <tarball> --ignore-scripts` để ngăn lifecycle script chạy trong publisher context. Kiểm tra hành vi theo phiên bản npm được pin và bảo đảm bước build/package cần thiết đã hoàn tất ở môi trường không có quyền publish.

## 9. Ví dụ GitHub Actions: tạo candidate riêng, publish bằng job có bảo vệ

Ví dụ sau tạo tarball trong job chỉ đọc source, sau đó tải artifact vào job publish. Các action dùng placeholder SHA đầy đủ; thay bằng commit SHA đã review. Ví dụ dùng GitHub Packages và token theo job. Script build chạy trong môi trường không có quyền ghi package; publisher chỉ nhận tarball và không checkout source.

```yaml
name: package-release

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build-package:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - uses: actions/setup-node@<40_HEX_COMMIT_SHA>
        with:
          node-version-file: .nvmrc

      - name: Install locked dependencies
        run: npm ci

      - name: Test and build
        run: npm test && npm run build

      - name: Create package candidate
        run: |
          mkdir -p dist
          npm pack --ignore-scripts --pack-destination dist

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: package-candidate
          path: dist/*.tgz
          if-no-files-found: error
          retention-days: 7

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build-package
    runs-on: ubuntu-24.04
    environment: package-publish
    permissions:
      contents: read
      packages: write
    steps:
      - name: Download candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: package-candidate
          path: dist

      - name: Verify artifact and provenance
        uses: ORG/trusted-artifact-verifier@<40_HEX_COMMIT_SHA>
        with:
          artifact-path: dist/
          source-repository: ${{ github.repository }}
          source-sha: ${{ github.sha }}
          expected-workflow: .github/workflows/package-release.yml

      - name: Publish verified tarball
        env:
          NODE_AUTH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: npm publish dist/*.tgz --ignore-scripts --registry=https://npm.pkg.github.com
```

Các điều kiện phải hoàn thiện trước khi dùng ví dụ:

1. Thay tất cả placeholder SHA bằng commit SHA đã xác minh cho action tương ứng. `ORG/trusted-artifact-verifier` là action minh họa; tổ chức phải thay bằng verifier đã review, pin và cấu hình theo chính sách provenance của mình.
2. `build-package` chỉ có `contents: read`. Nó không có `packages: write`, secret publish hoặc quyền OIDC.
3. `npm ci`, test, build và tạo candidate chạy trong runner build. Mọi script của dự án có thể thực thi ở đây nhưng không có credential công bố.
4. `publish` chạy trên runner/job mới, chỉ sau khi build thành công và trên push vào `main`. Điều kiện `if` không thay thế branch protection và review bắt buộc cho workflow.
5. Environment `package-publish` cần required reviewers và deployment branch rules chỉ cho phép ref được phê duyệt. Kiểm soát ai có thể sửa environment và workflow.
6. Verifier phải xác minh repository, workflow identity, source SHA, builder, provenance và digest của đúng tarball được tải. Không chỉ kiểm tra rằng file có tồn tại.
7. Publisher không checkout source và không chạy script của package. Token chỉ được truyền vào lệnh publish. Với GitHub Packages, repository và package cần được cấu hình để `GITHUB_TOKEN` có quyền ghi đúng package.
8. Nếu dùng registry khác, thay quyền `packages: write` và cách xác thực bằng credential giới hạn đúng package/namespace. Không cấp thêm quyền repository/cloud không cần thiết.

Trong hệ thống yêu cầu bảo đảm cao, có thể tách thêm job verify độc lập và dùng attestation do builder đáng tin tạo ra. Publish job vẫn phải kiểm tra lại digest trên chính artifact nó sẽ gửi đi để tránh thay đổi giữa bước verify và publish.

## 10. Bảo vệ approval và thay đổi workflow

Tách job không đủ nếu người không có thẩm quyền có thể sửa điều kiện publish, đổi action verifier hoặc thêm secret vào build job.

Các biện pháp cần có:

- Bảo vệ branch chứa workflow release bằng required review và CODEOWNERS cho `.github/workflows/`.
- Giới hạn ai có thể bỏ qua branch protection, environment approval hoặc tag protection.
- Dùng environment riêng cho publish; required reviewers và branch/tag deployment rules phải được cấu hình rõ.
- Ghi nhận mọi thay đổi đối với runner group, secret, permission và trusted verifier.
- Ghim reusable workflow và action vào SHA; review thay đổi trước khi nâng cấp.
- Không dùng `pull_request_target` để checkout và chạy mã PR trong context có quyền publish.
- Không để workflow từ fork tạo artifact rồi tự đưa artifact đó vào publish job.
- Kiểm tra `workflow_run` theo repository, workflow ID, event, head SHA và run ID trước khi nhận artifact.

Phê duyệt nên gắn với một promotion cụ thể: package/version, digest, source commit và registry đích. Phê duyệt chung cho “chạy workflow release” mà không cho biết artifact nào sẽ được publish làm giảm khả năng kiểm toán.

## 11. Xử lý lỗi và ứng phó khi phát hiện artifact bị thay đổi

Nếu digest không khớp, provenance không hợp lệ, builder identity không được tin hoặc approval thiếu, phải dừng publish. Không thử lại bằng cách tải `latest` hoặc rebuild nhanh trong publisher job.

Khi nghi ngờ build/publish bị xâm nhập:

1. Dừng promotion và vô hiệu hóa workflow publish liên quan.
2. Lưu run ID, source SHA, artifact name/digest, provenance, actor, environment approval và registry log.
3. Xác định job nào đã có quyền ghi và runner nào đã thực thi job.
4. Thu hồi/luân chuyển token registry, signing credential hoặc OIDC role có thể bị lộ.
5. Xác định package/version/digest đã được công bố và các consumer có thể đã tải.
6. Thu hồi, deprecate hoặc quarantine package bị ảnh hưởng theo khả năng registry; thông báo qua quy trình incident của tổ chức.
7. Tạo lại artifact trong builder sạch từ source và dependency đã xác minh, chạy lại test/scan/provenance.
8. Chỉ publish lại sau khi có phê duyệt mới và digest mới được ghi nhận.
9. Sửa policy, runner isolation, verifier và quyền để ngăn lặp lại.

Nếu registry không hỗ trợ xóa package hoặc tag, dùng quy trình đánh dấu phiên bản bị thu hồi, chặn tải/triển khai qua policy và phát hành phiên bản thay thế. Không xóa log hoặc bằng chứng trước khi điều tra hoàn tất.

## 12. Bằng chứng kiểm toán cho quá trình promotion

Mỗi lần publish cần tạo được một chuỗi bằng chứng liên kết build với registry:

| Bằng chứng | Nội dung cần lưu |
|---|---|
| Source identity | Repository/ID, ref, commit SHA và pull request/review liên quan |
| Build record | Workflow revision, run ID, job, builder/runner identity và toolchain |
| Candidate | Artifact name, media type, kích thước, digest và thời điểm tạo |
| Provenance | Signer/builder identity, source claims, workflow claims và external inputs |
| Security gates | Test, SCA/SAST, license, malware/image scan và policy result |
| Approval | Người phê duyệt, environment, package/version, digest và registry đích |
| Publish record | Actor/job, credential identity, registry response, immutable version/digest và thời điểm |
| Deployment linkage | Nếu triển khai, environment, artifact digest, approver và deployment ID |

Các ID như workflow run ID, artifact digest, package version và deployment ID giúp nối log CI với audit log của registry và hệ thống triển khai. Không lưu token hoặc secret trong hồ sơ kiểm toán; chỉ lưu identifier và metadata không nhạy cảm.

## 13. Checklist review tách môi trường build và publish

- **Build:** Job tạo package có chỉ quyền đọc source/dependency và không nhận credential phát hành?
- **Runner:** Build và publish dùng runner/workspace riêng; runner publish chỉ nhận workflow được bảo vệ?
- **Artifact:** Candidate có tên, run ID, source SHA và digest bất biến?
- **Provenance:** Builder, repository, workflow, commit và external inputs được xác minh?
- **Verify:** Security gate chạy trên đúng candidate sẽ được publish?
- **Promotion:** Publish job tải đúng artifact từ đúng repository/run và kiểm tra digest lần cuối?
- **Permission:** Chỉ publish job có quyền ghi đúng package/namespace?
- **Secret:** Token chỉ được truyền vào lệnh publish; không xuất hiện trong build, cache hoặc artifact?
- **Execution:** Publish job không checkout rồi chạy script/package content từ candidate?
- **Approval:** Environment có required reviewers và branch/tag rules?
- **Workflow:** File workflow, verifier và publisher action được bảo vệ, pin SHA và review?
- **Audit:** Có thể nối source SHA, artifact digest, approval, registry record và deployment?

Security gate nên từ chối promotion nếu build job có quyền publish, artifact không có provenance hợp lệ, digest thay đổi, source/ref không được phê duyệt, publisher dùng runner không thuộc group được phép hoặc environment chưa được duyệt. Ngoại lệ cần owner, lý do, phạm vi, biện pháp bù trừ và thời hạn.

## Kết luận

Tách môi trường tạo gói khỏi môi trường có quyền công bố làm giảm khả năng một script build hoặc dependency bị xâm nhập sử dụng credential phát hành. Hãy tạo candidate trong job ít quyền, chuyển artifact bất biến qua ranh giới có kiểm soát, xác minh provenance và digest, rồi publish trên runner riêng với quyền ghi hẹp và approval rõ ràng. Publisher nên xử lý artifact như dữ liệu đã được xác minh và chỉ thực hiện thao tác công bố. Khi source, builder, artifact, người phê duyệt và registry digest được liên kết trong audit record, tổ chức có thể chứng minh package được công bố chính là package đã vượt qua security gate.
