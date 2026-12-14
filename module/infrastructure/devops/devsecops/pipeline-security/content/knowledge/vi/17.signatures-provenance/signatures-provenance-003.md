# Bảo vệ khóa ký hoặc danh tính được phép yêu cầu ký

Chữ ký giúp người nhận kiểm tra artifact hoặc provenance có gắn với một danh tính ký được tin cậy hay không. Nhưng chữ ký chỉ đáng tin khi quyền tạo chữ ký được kiểm soát. Nếu mọi job build đều đọc được private key, hoặc mọi workflow có thể yêu cầu dịch vụ ký ký bất kỳ dữ liệu nào, kẻ tấn công chiếm được một job có thể tạo chữ ký hợp lệ cho artifact độc hại. Vì vậy, cần bảo vệ cả **khóa ký** lẫn **danh tính và policy được phép sử dụng khóa**.

Trong phần **Chữ ký và nguồn gốc** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **bảo vệ khóa ký hoặc danh tính được phép yêu cầu ký**. Phạm vi module bao gồm bảo vệ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Mục tiêu là giữ private key trong hệ thống quản lý khóa phù hợp, cấp quyền ký cho workload identity cụ thể, giới hạn nội dung và ngữ cảnh được ký, tách nhiệm vụ build/verify/sign/publish, đồng thời duy trì quy trình luân chuyển, thu hồi và kiểm toán.

## 1. Chữ ký là một quyền có ảnh hưởng cao

Private signing key cho phép tạo chữ ký mà người nhận có thể chấp nhận nếu public key hoặc signer identity nằm trong trust policy. Vì vậy, quyền sử dụng khóa tương đương quyền phát hành một tuyên bố có thẩm quyền: artifact này đến từ builder này, provenance này được xác nhận, hoặc package này được tổ chức phát hành.

Một số tài sản cần bảo vệ:

- **Private key:** bí mật mật mã dùng để tạo chữ ký; nếu bị sao chép, kẻ tấn công có thể ký ngoài hệ thống kiểm soát.
- **KMS/HSM key handle:** tham chiếu đến khóa không xuất được; người có quyền gọi thao tác ký vẫn có thể lạm dụng khóa.
- **Workload identity:** danh tính service account, OIDC subject, service principal hoặc CI workload được cấp quyền ký.
- **Trust policy:** quy tắc xác định danh tính, repository, workflow, ref, environment hoặc mục đích nào được phép yêu cầu ký.
- **Signing service/API:** thành phần nhận yêu cầu ký và áp dụng policy; nếu service quá tin caller, nó trở thành signing oracle.
- **Verification policy và trust root:** quy tắc người nhận dùng để quyết định chữ ký nào được chấp nhận.

Bảo vệ file private key nhưng cấp quyền ký rộng cho một service account vẫn chưa đủ. Ngược lại, OIDC token ngắn hạn cũng không tự bảo đảm an toàn nếu trust policy cho phép mọi workflow trong organization yêu cầu ký mọi artifact.

## 2. Phân biệt khóa ký, danh tính ký và quyền yêu cầu ký

Có ba lớp thường bị gộp nhầm:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Khóa ký (key custody) | Private key được lưu và sử dụng ở đâu? | HSM, cloud KMS, signing service, ephemeral key |
| Danh tính ký (signer identity) | Ai hoặc workload nào đang yêu cầu ký? | OIDC subject của workflow, service account, certificate identity |
| Quyền ký (authorization) | Danh tính đó được phép ký dữ liệu nào trong điều kiện nào? | Chỉ workflow release đã bảo vệ, trên ref được phép, cho artifact thuộc repository cụ thể |

Khi dùng khóa KMS/HSM, private key có thể không bao giờ rời thiết bị hoặc dịch vụ quản lý khóa. Tuy nhiên, caller được cấp quyền `Sign` vẫn có thể yêu cầu ký nội dung tùy ý nếu policy không giới hạn. Khi dùng keyless signing, private key tạm thời được tạo cho phiên ký và certificate liên kết chữ ký với OIDC identity; lúc này trust policy phải xác minh đúng issuer và subject, cùng các claim liên quan.

Không dùng tên người dùng, tên runner hoặc label như `release` làm bằng chứng danh tính đủ mạnh. Chúng thường là metadata có thể đặt lại. Dùng danh tính workload được nền tảng xác thực bằng token/certificate và ràng buộc quyền ở phía signing service hoặc verifier.

## 3. Chọn mô hình lưu giữ khóa phù hợp

| Mô hình | Đặc điểm | Kiểm soát chính |
|---|---|---|
| HSM | Khóa được tạo/lưu và thao tác trong phần cứng bảo mật | Quản trị HSM tách biệt, quorum/dual control, backup và audit theo policy |
| Cloud KMS | Khóa được quản lý trong dịch vụ KMS, có API ký | IAM theo key resource, tách quyền sign và administer, log từng lần ký |
| Signing service | API nội bộ nhận request và áp dụng policy trước khi gọi KMS/HSM | Xác thực caller, validate claims, giới hạn payload/subject và ghi audit |
| Keyless signing | Workload lấy identity token ngắn hạn, tạo khóa phiên và certificate gắn identity | Trust OIDC issuer/subject, certificate validity, transparency evidence và verifier policy |
| File key được mã hóa | Private key mã hóa lưu trong secret store hoặc vault | Hạn chế decrypt/use, không đưa vào workspace/log/image, rotation và kiểm soát export |

Với khóa dùng để ký release hoặc provenance có giá trị cao, ưu tiên HSM/KMS hoặc signing service có kiểm soát. Tránh lưu private key lâu dài trong repository secret rồi đưa vào biến môi trường của job. Biến môi trường, process memory, debug log, core dump và workspace đều có thể trở thành đường rò rỉ.

Keyless signing giảm nhu cầu quản lý private key dài hạn, nhưng không loại bỏ nhu cầu bảo vệ quyền yêu cầu ký. Nếu attacker chiếm được workflow identity được trust policy chấp nhận, họ có thể yêu cầu cấp certificate hoặc ký trong thời gian token còn hiệu lực. Vì vậy, cần bảo vệ workflow, OIDC claims, runner và environment như một phần của chuỗi tin cậy.

## 4. Giới hạn danh tính được phép ký

Một signing identity nên đại diện cho một workload cụ thể, không phải tài khoản dùng chung cho mọi job. Thiết kế trust policy cần ràng buộc các thuộc tính phù hợp:

- Organization và repository ID/name được phép.
- Workflow path hoặc reusable workflow identity được phép.
- Event type phù hợp, ví dụ push vào branch được bảo vệ hoặc release workflow.
- Ref/branch/tag cụ thể; loại trừ pull request từ fork và branch không tin cậy.
- Environment được bảo vệ, chẳng hạn `artifact-signing` hoặc `production-release`.
- Audience (`aud`) dành riêng cho signing service.
- Thời hạn token và trạng thái xác thực của issuer.
- Loại chữ ký/predicate được phép và artifact/repository namespace mục tiêu.

Đối với GitHub Actions OIDC, `id-token: write` cho phép job yêu cầu OIDC token từ GitHub. Quyền này không tự cấp quyền cloud hay quyền ký; bên nhận token phải xác minh issuer, audience và claims rồi mới cấp quyền. Chỉ cấp `id-token: write` cho job ký. Không đặt quyền này ở cấp workflow nếu các job khác không cần.

Không chỉ kiểm tra tên branch. Branch có thể được bảo vệ bằng ruleset, nhưng cần xác minh event và workflow identity; không chấp nhận một pull request workflow chỉ vì tên ref có vẻ hợp lệ. Với reusable workflow, pin revision và xác minh danh tính workflow được gọi theo chính sách của tổ chức.

## 5. Ràng buộc signing service để tránh trở thành signing oracle

Signing service là dịch vụ có khả năng tạo chữ ký thay mặt tổ chức. Nếu service chỉ xác thực rằng caller có token hợp lệ mà không kiểm tra caller được ký nội dung gì, nó có thể bị lạm dụng để ký artifact không liên quan.

Một policy tốt cần:

1. Xác minh chữ ký token OIDC, issuer và audience.
2. Kiểm tra subject/repository/workflow/ref/environment theo allowlist.
3. Áp dụng policy theo loại đối tượng: container image, package, provenance hoặc release manifest.
4. Ràng buộc namespace/repository artifact mà caller được phép ký.
5. Xác minh digest được yêu cầu ký trùng với digest của artifact đã qua gate.
6. Chỉ cho phép predicate/type và schema đã được phê duyệt.
7. Ghi caller identity, claims đã kiểm tra, digest, key ID, policy version và kết quả.
8. Giới hạn tần suất, kích thước request và quyền gọi API để phát hiện lạm dụng.
9. Từ chối token hết hạn, audience sai, claim thiếu hoặc workflow không nằm trong trust policy.

Không để caller tự khai báo danh tính trong JSON request rồi tin trường đó. Danh tính phải được lấy từ token/certificate đã xác minh. Các trường metadata do caller cung cấp chỉ là input cần đối chiếu với claims đáng tin.

## 6. Tách nhiệm vụ build, verify, sign và publish

Job build thường chạy source, dependency và script do dự án kiểm soát. Nó nên được xem là môi trường có thể bị xâm nhập. Nếu job này đồng thời có quyền ký và publish, một lỗ hổng trong dependency có thể dẫn tới artifact độc hại được ký hợp lệ.

Một mô hình phân tách:

- **Build:** tạo candidate và metadata; chỉ có quyền đọc source/dependency.
- **Verify:** kiểm tra test, scan, digest, SBOM và provenance; không có private key hoặc quyền sign.
- **Sign:** nhận digest/provenance đã xác minh, dùng workload identity riêng và chỉ ký nội dung được policy cho phép.
- **Publish:** đưa đúng artifact đã ký lên registry; chỉ có quyền ghi package/namespace cần thiết.
- **Deploy:** dùng identity triển khai riêng; không kế thừa quyền ký hoặc quản trị khóa.

Sign job nên chạy trên runner sạch, ephemeral hoặc runner group riêng. Không dùng chung workspace, Docker socket, credential cache hoặc home directory với build job. Chuyển artifact qua store có kiểm soát; sign job tải artifact, tính lại digest và đối chiếu với kết quả verify trước khi yêu cầu ký.

Nếu signer chỉ ký digest, cần bảo đảm digest được gắn với source và provenance đã xác minh. Chữ ký trên digest không thay thế bước xác minh nguồn gốc hoặc security gate.

## 7. Bảo vệ khóa KMS/HSM bằng đặc quyền tối thiểu

Khi dùng KMS/HSM, tách ít nhất các vai trò:

| Vai trò | Quyền nên có | Quyền không nên có mặc định |
|---|---|---|
| Key administrator | Tạo, cấu hình, disable, rotation và policy của key | Không tự động có quyền ký nội dung phát hành |
| Signing workload | Gọi thao tác sign trên key cụ thể theo policy | Không export key, đổi policy, tạo key hoặc quản trị account |
| Verifier | Đọc public key/certificate và trust metadata | Không ký, disable key hoặc sửa trust root |
| Auditor | Đọc log và metadata kiểm toán | Không ký hoặc thay đổi cấu hình khóa |
| Break-glass operator | Xử lý sự cố theo phê duyệt/quorum | Không dùng cho hoạt động CI thường ngày |

Một số dịch vụ KMS gộp quyền IAM và key policy; cần xác minh cả hai lớp nếu nền tảng áp dụng. Scope quyền tới đúng key/version và đúng API sign. Không cấp quyền decrypt/export nếu workload chỉ cần sign. Không cho signing workload sửa key policy hoặc tự cấp thêm quyền cho mình.

Nếu dùng signing service trung gian, service identity là caller của KMS. Policy KMS nên chỉ cho service principal đó gọi đúng thao tác ký trên key đã định. API của service tiếp tục kiểm tra OIDC identity gốc của workflow để tránh việc mọi caller nội bộ đều được quyền ký như nhau.

## 8. Bảo vệ private key dạng file khi chưa thể dùng KMS/HSM

Một số hệ thống cũ vẫn dùng private key file. Nếu chưa thể chuyển ngay, áp dụng các biện pháp bù trừ:

- Lưu key mã hóa trong secret manager/vault có audit; chỉ workload ký được phép lấy hoặc giải mã.
- Không commit key vào Git, image, container layer, artifact, cache hoặc workspace dùng chung.
- Không truyền key qua command line, shell history hoặc log.
- Tạo file tạm với quyền chỉ owner đọc; đặt trong filesystem tạm và xóa sau khi ký.
- Hạn chế process, user và runner có thể đọc file.
- Không dùng key trên runner xử lý pull request/fork hoặc mã không tin cậy.
- Không bật debug/trace, không tạo core dump trong bước có key.
- Hạn chế số lần ký, thời hạn credential và scope của key.
- Theo dõi truy cập secret manager và sự kiện giải mã.
- Có quy trình rotation/revocation và kiểm tra artifact đã ký bằng key cũ.

Xóa file sau khi dùng là cần thiết nhưng không bảo đảm mọi bản sao trong memory, swap, snapshot hoặc log đều biến mất. Vì vậy, ưu tiên chuyển sang mô hình không xuất private key và dùng workload identity ngắn hạn.

## 9. Vòng đời khóa và xử lý rotation/revocation

Khóa ký cần vòng đời được quản lý như một tài sản production:

1. **Tạo:** tạo trong KMS/HSM hoặc signing platform; chọn thuật toán và kích thước khóa theo tiêu chuẩn tổ chức.
2. **Đăng ký trust:** công bố public key/certificate identity và policy xác minh cho consumer.
3. **Cấp quyền:** gắn signing workload identity vào đúng key và API cần thiết.
4. **Giám sát:** log mọi lần ký, lỗi xác thực, thay đổi policy, truy cập key và hoạt động quản trị.
5. **Rotation:** tạo key/version mới, cập nhật signer policy và verifier trust bundle; kiểm tra consumer trước khi chuyển hoàn toàn.
6. **Thu hồi:** disable key hoặc identity bị xâm nhập, cập nhật trust policy và thông báo consumer không chấp nhận chữ ký mới từ danh tính đó.
7. **Lưu trữ:** giữ public key, certificate, key ID, thời gian hiệu lực và log đủ lâu để xác minh artifact lịch sử theo policy.
8. **Hủy:** chỉ hủy key khi đã đánh giá ảnh hưởng tới artifact cũ, khả năng xác minh và yêu cầu lưu trữ.

Rotation không đồng nghĩa với thu hồi. Rotation định kỳ chuyển hoạt động sang key mới trong khi có thể vẫn cần xác minh chữ ký cũ. Revocation xảy ra khi key/identity không còn đáng tin; verifier cần biết từ thời điểm nào chữ ký phải bị từ chối hoặc cần điều tra thêm.

Nếu private key bị lộ, không chỉ tạo key mới rồi tiếp tục. Phải xác định khoảng thời gian và artifact có thể đã bị ký trái phép, thu hồi identity, kiểm tra transparency/audit log, đánh giá release đã phân phối và ký lại artifact đáng tin sau khi rebuild/verify.

## 10. Audit và phát hiện hành vi ký bất thường

Mỗi yêu cầu ký nên tạo audit record có thể liên kết với build và artifact:

- Timestamp và request ID.
- Caller identity, issuer, audience và claims đã xác minh.
- Repository, workflow, ref, event và run ID.
- Artifact digest, media type và predicate/type được ký.
- Key ID hoặc certificate identity, thuật toán và trạng thái trust.
- Policy version, quyết định allow/deny và lý do.
- Người phê duyệt/environment approval nếu có.
- Registry/package/release đích nếu request gắn với phát hành.

Các dấu hiệu cần cảnh báo:

- Identity không thuộc workflow allowlist yêu cầu ký.
- Ký từ pull request/fork hoặc ref không được phép.
- Một workflow ký số lượng digest bất thường hoặc nhiều artifact ngoài repository được phép.
- Yêu cầu ký xuất hiện ngoài release window hoặc không có build/verify run tương ứng.
- KMS key policy, IAM role, OIDC trust hoặc signer configuration bị thay đổi.
- Một key/version cũ tiếp tục được dùng sau rotation.
- Ký nhiều lần cùng digest nhưng khác metadata hoặc provenance.
- Có lỗi xác thực lặp lại, audience sai hoặc request từ workload/runner lạ.

Log ký nên được lưu ở hệ thống kiểm toán độc lập mà build job không thể sửa hoặc xóa. Không ghi private key, token OIDC đầy đủ hoặc secret vào audit record; chỉ ghi identity/claim cần thiết và identifier không nhạy cảm.

## 11. Ví dụ: keyless signing trong job riêng

Ví dụ GitHub Actions sau minh họa job ký file bundle bằng OIDC identity ngắn hạn. Job build/verify đã tạo và xác minh artifact trước đó. Sign job chỉ nhận artifact, không checkout source và không chạy script dự án. Các action cần được ghim vào commit SHA đầy đủ đã review.

```yaml
name: sign-release

on:
  workflow_run:
    workflows: ["verified-build"]
    types: [completed]

permissions:
  actions: read

jobs:
  sign:
    if: github.event.workflow_run.conclusion == 'success'
    runs-on:
      group: trusted-signers
      labels: ephemeral
    environment: artifact-signing
    permissions:
      actions: read
      id-token: write
    steps:
      - name: Download verified candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: release-candidate
          run-id: ${{ github.event.workflow_run.id }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          path: dist

      - name: Verify candidate digest and build provenance
        run: ./trusted-tools/verify-candidate.sh dist/

      - name: Sign artifact with workload identity
        run: |
          set -euo pipefail
          cosign sign-blob --yes \
            --bundle dist/service.sigstore.json \
            dist/service.tar.gz
```

Đây là khung minh họa, cần hoàn thiện policy trước khi dùng:

1. `workflow_run` có thể nhận artifact từ workflow khác, kể cả run có nguồn không tin cậy. Phải kiểm tra repository ID, workflow ID/name, event, head branch, head SHA, run ID và kết luận trước khi tải/verify. Không chỉ dựa vào tên workflow.
2. `GITHUB_TOKEN` chỉ có quyền `actions: read` cần để tải artifact của đúng run. Không cấp quyền ghi workflow hoặc repository cho job ký nếu không có nhu cầu độc lập đã được review.
3. `verify-candidate.sh` phải là công cụ tin cậy được pin/phát hành độc lập, không lấy script từ candidate hoặc checkout của pull request. Nó phải xác minh digest và provenance theo policy.
4. Job chỉ nhận `id-token: write`; không có quyền ghi package hoặc deploy. OIDC trust policy ở signing/identity provider phải ràng buộc issuer `https://token.actions.githubusercontent.com`, audience riêng, repository/workflow/ref/environment cụ thể và loại trừ workflow PR/fork.
5. Environment `artifact-signing` cần required reviewers và deployment branch rules. Người có thể sửa workflow, environment hoặc trust policy phải được kiểm soát riêng.
6. `cosign` cần phiên bản được pin trong image/toolchain đã phê duyệt. Với keyless signing, signer identity được liên kết với OIDC certificate; verifier phải kiểm tra certificate identity, issuer, transparency evidence và digest.
7. Nếu dùng KMS/HSM thay keyless, workload identity chỉ được gọi sign trên key cụ thể; key policy không cho workload export key hoặc quản trị policy.

Trong một triển khai `workflow_run`, `github.sha` của workflow nhận không nhất thiết là source SHA của run build. Luôn lấy source SHA từ metadata run nguồn đã xác minh và đưa vào verifier; không tự suy luận từ context của workflow ký.

## 12. Xác minh chữ ký ở phía nhận

Người tiêu thụ artifact phải kiểm tra chữ ký theo trust policy độc lập, không chỉ thấy file signature tồn tại.

Với keyless signing, verifier thường cần xác minh:

- Digest của artifact đúng với subject trong chữ ký/attestation.
- Certificate chain được cấp bởi trust root được chấp nhận.
- OIDC issuer đúng.
- Certificate identity/subject đúng workflow/repository/ref/environment được phép.
- Transparency log inclusion evidence hợp lệ nếu policy yêu cầu.
- Chữ ký chưa bị thu hồi hoặc identity chưa bị đánh dấu không tin cậy theo policy hiện hành.
- Provenance claims trỏ tới source commit, workflow và builder đã được phê duyệt.

Ví dụ xác minh blob:

```bash
cosign verify-blob \
  --bundle dist/service.sigstore.json \
  --certificate-identity "EXPECTED_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  dist/service.tar.gz
```

`EXPECTED_WORKFLOW_IDENTITY` phải khớp chính xác identity được chứng nhận và trust policy của tổ chức; không dùng wildcard rộng như toàn bộ organization nếu chỉ một workflow release được phép ký. Với KMS key-based signing, verifier phải kiểm tra public key/key ID và policy trust tương ứng. Chữ ký hợp lệ chỉ chứng minh danh tính đã ký nội dung; cần kiểm tra provenance và security gate để quyết định có chấp nhận artifact hay không.

## 13. Checklist bảo vệ khóa và danh tính ký

- **Key custody:** Private key nằm trong KMS/HSM hoặc hệ thống quản lý phù hợp; không nằm trong source, image, cache hay workspace?
- **Signer identity:** Danh tính ký đại diện cho một workload cụ thể, được xác thực bằng OIDC/certificate hoặc service identity?
- **Trust policy:** Có ràng buộc repository, workflow, event, ref, environment và audience?
- **Least privilege:** Chỉ sign job có quyền yêu cầu ký; không có quyền export key hoặc sửa key policy?
- **Separation:** Build, verify, sign, publish và deploy có identity/runner/quyền riêng?
- **Runner:** Signer runner sạch, ephemeral, được harden và chỉ nhận workflow đã bảo vệ?
- **Signing service:** Service xác minh claims, digest, predicate và namespace; không hoạt động như signing oracle?
- **Key lifecycle:** Có quy trình tạo, rotation, revoke, lưu public key/trust metadata và hủy key?
- **Audit:** Mỗi lần ký liên kết được caller, policy, key ID, digest, run ID và approval?
- **Verification:** Consumer kiểm tra certificate, issuer, identity, digest, transparency evidence và provenance?
- **Incident:** Có thể vô hiệu hóa identity/key, xác định artifact bị ký trong khoảng ảnh hưởng và thông báo consumer?

Security gate nên từ chối yêu cầu ký nếu caller identity không khớp policy, token sai issuer/audience, source/ref không được phép, digest chưa qua verify, builder không tin cậy hoặc approval thiếu. Ngoại lệ phải có owner, lý do, phạm vi, biện pháp bù trừ và thời hạn; không cấp quyền ký rộng chỉ để workflow chạy thành công.

## Kết luận

Chữ ký chỉ tạo ra bằng chứng đáng tin khi quyền ký được giới hạn và kiểm toán. Hãy giữ private key trong KMS/HSM hoặc dùng keyless identity ngắn hạn, ràng buộc signer với repository/workflow/ref/environment cụ thể, tách sign job khỏi build job, giới hạn signing service theo digest và policy, đồng thời quản lý rotation/revocation. Khi consumer xác minh signer identity, chữ ký, provenance và digest theo trust policy độc lập, tổ chức có thể tin cậy nguồn gốc artifact mà không phải trao khóa phát hành cho mọi job trong pipeline.
