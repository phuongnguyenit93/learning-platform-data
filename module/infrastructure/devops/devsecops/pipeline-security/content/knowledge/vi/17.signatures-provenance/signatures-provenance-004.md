# Chỉ ký sau khi kiểm tra đúng artifact và đúng điều kiện

Trong module `DEVSECOPS_PIPELINE_SECURITY`, chữ ký số giúp xác nhận artifact hoặc attestation được tạo bởi một danh tính ký cụ thể và nội dung được ký không bị thay đổi. Tuy nhiên, chữ ký hợp lệ không tự chứng minh phần mềm an toàn, được build từ source đúng hoặc đã vượt qua security gate. Nếu pipeline ký nhầm file, ký tag có thể di chuyển, ký artifact chưa qua kiểm tra hoặc cấp quyền ký cho job chạy mã không tin cậy, chữ ký có thể hợp thức hóa một đầu ra không được phép phát hành.

Vì vậy, quyết định ký phải diễn ra sau khi pipeline xác định chính xác artifact bằng digest, xác minh nguồn gốc bản dựng, kiểm tra kết quả test và security gate, đánh giá điều kiện release và xác nhận danh tính thực thi được phép ký. Job ký cần nhận đúng artifact đã kiểm tra và chỉ có quyền ký đối tượng đó. Bước publish/deploy sau đó phải tiêu thụ cùng digest đã ký, không tải lại theo tên hoặc tag rồi giả định nội dung vẫn giống nhau.

## 1. Chữ ký xác nhận điều gì và không xác nhận điều gì?

Chữ ký số gắn một bằng chứng mật mã với dữ liệu hoặc digest. Bên xác minh có thể kiểm tra chữ ký bằng khóa công khai hoặc trust root tương ứng, đồng thời đánh giá danh tính ký và thông tin chứng thư/attestation theo policy.

Chữ ký có thể giúp xác nhận:

- Nội dung được xác minh khớp với dữ liệu mà chủ thể ký đã ký.
- Chữ ký được tạo bởi private key tương ứng với public key hoặc danh tính được xác minh.
- Thông tin danh tính, issuer, thời điểm và transparency record có thể được kiểm tra nếu hệ thống ký cung cấp.
- Artifact hoặc attestation có thể được liên kết với một build run, repository, revision hay workflow nếu dữ liệu ký chứa các thông tin đó và bên xác minh kiểm tra chúng.

Chữ ký không tự chứng minh:

- Source code không có lỗ hổng hoặc hành vi độc hại.
- Dependency và toolchain không bị xâm nhập.
- Artifact đã vượt qua test, scan hoặc policy gate.
- Artifact được build từ commit đã review nếu provenance không được xác minh.
- Người hoặc workload ký có thẩm quyền phát hành artifact đó.
- Tag, tên file hoặc đường dẫn registry vẫn trỏ đến cùng nội dung.

Một artifact độc hại vẫn có thể được ký hợp lệ nếu job ký được cấp quyền quá rộng hoặc kiểm tra trước khi ký bị bỏ qua. Do đó, chữ ký là một phần của chuỗi bằng chứng; quyết định ký phải dựa trên điều kiện đã xác minh độc lập.

## 2. Xác định chính xác artifact sẽ được ký

Trước khi ký, pipeline phải xác định đối tượng bằng digest mật mã. Tên file, tên package, tag container hoặc release label có thể được đổi hoặc trỏ sang nội dung khác. Digest giúp xác định chính xác byte hoặc manifest mà chữ ký cần bảo vệ.

Thông tin tối thiểu cần ghi nhận:

- Loại artifact: archive, package, binary, container image, chart hoặc tập tin triển khai.
- Repository và source commit SHA.
- Workflow revision, run ID và job tạo artifact.
- Artifact digest và thuật toán hash.
- Registry/bucket hoặc vị trí lưu trữ và namespace.
- Provenance/attestation reference của lần build.
- Test evidence và kết quả security gate gắn với digest đó.
- Điều kiện release: tag/ref, environment, approval và policy version.

Với container image, ký theo digest của manifest, ví dụ `registry.example.com/payments/api@sha256:...`, thay vì chỉ ký tag `v2.4.1` hoặc `latest`. Với file package, tính digest của đúng file sẽ phát hành rồi ký file hoặc một statement chứa digest đó. Với bundle nhiều file, dùng archive bất biến hoặc manifest được chuẩn hóa và ký digest của đối tượng đã xác định.

Không lấy digest kỳ vọng từ cùng một thư mục chưa tin cậy chứa artifact nếu kẻ tấn công có thể sửa cả file lẫn checksum. Digest kỳ vọng phải đến từ build record, provenance hoặc kho bằng chứng được bảo vệ và xác thực. Nếu artifact được tải từ registry, xác minh digest sau khi tải và tiếp tục dùng chính digest đó trong bước ký.

## 3. Điều kiện phải đạt trước khi cấp quyền ký

Ký là hành động có tác động cao vì downstream consumer có thể xem chữ ký là tín hiệu tin cậy. Trước khi ký, pipeline cần đánh giá một tập điều kiện được xác định trước và có thể kiểm toán.

| Điều kiện | Bằng chứng cần kiểm tra | Khi không đạt |
|---|---|---|
| Nguồn và revision hợp lệ | Repository ID, commit SHA, ref/tag và trạng thái review | Không ký; yêu cầu xác minh source hoặc review |
| Builder được tin cậy | Provenance, builder identity, workflow revision và run ID | Không ký nếu nguồn build không xác định hoặc không được phép |
| Artifact toàn vẹn | Digest khớp với build record và object đã tải | Dừng pipeline, giữ bằng chứng để điều tra |
| Test đạt | Test evidence tham chiếu cùng artifact digest và test suite revision | Không ký nếu test thiếu, thất bại hoặc không khớp digest |
| Security gate đạt | SAST, dependency scan, container scan, secret scan và policy result theo yêu cầu | Không ký khi gate bắt buộc thất bại hoặc thiếu dữ liệu |
| SBOM/provenance đầy đủ | SBOM và attestation gắn với đúng artifact | Yêu cầu tạo lại bằng chứng hoặc xử lý ngoại lệ được duyệt |
| Release được phép | Tag/ref được bảo vệ, environment rule và approval | Không ký nếu release chưa được phê duyệt |
| Danh tính job hợp lệ | OIDC claims, runner identity, workflow/job identity và audience | Từ chối yêu cầu ký |
| Policy version đúng | Phiên bản policy đang hiệu lực và quyết định đánh giá | Không dùng kết quả từ policy cũ hoặc không xác định |

Không phải mọi loại artifact đều cần cùng một bộ gate. Tổ chức cần định nghĩa policy theo mức độ rủi ro, loại sản phẩm và môi trường đích. Tuy nhiên, các điều kiện bắt buộc phải được biểu diễn rõ ràng; không suy ra “đã đạt” chỉ vì một job trước đó kết thúc với exit code 0.

Nếu một gate không chạy, report không có hoặc dữ liệu không gắn được với digest, kết quả phải là `unknown`/`incomplete` và không được coi là pass. Không biến thiếu bằng chứng thành trạng thái thành công mặc định.

## 4. Xác minh provenance trước khi ký

Provenance mô tả cách artifact được tạo: source, builder, workflow, tham số và materials liên quan. Nó giúp consumer đánh giá artifact có đến từ quy trình build được phép hay không.

Trước khi ký artifact, kiểm tra provenance theo các thuộc tính phù hợp:

- **Subject:** digest của artifact trong provenance phải trùng với artifact đang chuẩn bị ký.
- **Source:** repository và commit phải thuộc nguồn được phép; revision phải đáp ứng branch/tag protection và review policy.
- **Builder:** danh tính builder, workflow và môi trường build phải nằm trong danh sách tin cậy.
- **Invocation:** run ID, workflow revision, tham số build và event phải phù hợp với release.
- **Materials:** dependency, base image và toolchain quan trọng phải được ghi nhận theo policy.
- **Authenticity:** attestation/provenance phải có chữ ký hoặc cơ chế xác thực nguồn phát hành.
- **Freshness/context:** bằng chứng phải thuộc đúng lần build và không được tái sử dụng từ run khác.

Không chỉ kiểm tra rằng “có file provenance”. Một attestation có thể hợp lệ về chữ ký nhưng mô tả artifact khác, repository khác hoặc builder không được chấp nhận. Cần xác minh nội dung claims theo policy và so sánh digest với đối tượng sẽ ký.

Provenance cũng không chứng minh source an toàn. Nó cung cấp thông tin về nguồn và quy trình tạo artifact; test, scan và review vẫn cần được đánh giá riêng. Nếu build pipeline hoặc builder identity bị xâm nhập, provenance có thể mô tả chính xác một lần build không đáng tin. Vì vậy, trust policy của builder và quyền thay đổi workflow phải được bảo vệ.

## 5. Gắn test evidence và security gate với đúng digest

Kết quả test chỉ có giá trị đối với artifact cụ thể đã được kiểm thử. Nếu test chạy trên digest `A` nhưng job ký nhận digest `B`, không được dùng kết quả test của `A` để cho phép ký `B`.

Mỗi evidence nên ghi:

- Artifact digest được kiểm tra.
- Source commit và build run ID.
- Test suite revision và runner/test image identity.
- Công cụ scan và phiên bản rule/database khi cần.
- Kết quả từng gate, ngưỡng policy và thời điểm đánh giá.
- Report digest hoặc vị trí lưu bằng chứng bất biến.
- Policy version và danh tính tạo/duyệt quyết định.

Security gate có thể bao gồm SAST, SCA/dependency scan, secret scan, container/image scan, IaC scan, license policy, test coverage hoặc kiểm tra SBOM. Chỉ đưa gate phù hợp với sản phẩm vào policy, nhưng phải quy định rõ ngưỡng chấp nhận, ngoại lệ và người có quyền phê duyệt.

Không ký khi scanner thất bại do lỗi hạ tầng rồi coi đó là không có finding. Phân biệt `pass`, `fail`, `error` và `not_run`. Nếu gate bắt buộc có trạng thái `error` hoặc `not_run`, pipeline phải dừng hoặc chuyển sang quy trình ngoại lệ được kiểm soát. Không để mã kiểm thử hoặc action bên thứ ba tự ghi một file `passed.json` mà job ký tin ngay; xác minh nguồn report, run ID, digest và schema.

## 6. Kiểm tra điều kiện release và approval

Artifact có thể vượt qua build/test nhưng chưa được phép phát hành. Trước khi ký, kiểm tra ngữ cảnh release:

- Tag hoặc ref thuộc quy ước phát hành và được bảo vệ.
- Commit được tag trỏ đến đúng revision đã review.
- Workflow release là workflow được phê duyệt và không bị sửa trái phép.
- Environment protection rule đã đạt.
- Required reviewer hoặc approval độc lập đã được ghi nhận khi policy yêu cầu.
- Release window, change ticket hoặc yêu cầu vận hành đã đáp ứng nếu áp dụng.
- Không có incident/deny rule đang chặn artifact, commit, dependency hoặc builder.

Approval phải gắn với artifact digest và môi trường đích. Nếu artifact thay đổi sau approval, digest khác phải được đánh giá và phê duyệt lại. Không để approval chỉ dựa trên tên release hoặc tag có thể di chuyển.

Người sửa workflow hoặc policy ký không nên mặc nhiên là người duy nhất phê duyệt phát hành. Với artifact có quyền tác động cao, tách người đề xuất, người review, danh tính build, signer và release approver; nếu đội ngũ nhỏ, áp dụng kiểm soát bù trừ như hai người phê duyệt hoặc audit độc lập.

## 7. Tách quyền build, verify, sign và publish

Không nên cấp private signing key hoặc quyền gọi signing service cho toàn bộ workflow. Tách trách nhiệm thành các job hoặc dịch vụ có identity và permission riêng.

| Vai trò | Nhiệm vụ | Quyền nên có | Quyền cần tránh |
|---|---|---|---|
| Build | Tạo artifact từ source | Đọc source/dependency, ghi artifact tạm | Ký release, deploy production |
| Verify | Xác minh digest, provenance, test và gate | Đọc artifact và evidence | Sửa artifact, dùng signing key |
| Sign | Ký đúng digest khi policy đạt | Gửi yêu cầu ký có claims; nhận kết quả chữ ký | Sửa source, build lại hoặc publish tùy ý |
| Publish | Đưa artifact đã ký lên registry | Đọc artifact và ghi đúng namespace | Ký nội dung tùy ý hoặc quản trị registry |
| Deploy | Triển khai artifact đã ký và được duyệt | Đọc digest và cập nhật môi trường đích | Thay đổi artifact hoặc trust policy |

Signer nên xác minh request từ workflow/job được phép và nhận digest đã được xác định. Nếu signing service hỗ trợ policy enforcement, hãy để service kiểm tra identity, repository, workflow, ref, audience và attestation thay vì tin mọi caller có thể gọi API.

Không truyền signing key qua artifact, output, cache hoặc biến môi trường có thể bị mã build đọc. Ưu tiên keyless signing qua workload identity hoặc khóa được giữ trong KMS/HSM. Nếu buộc phải dùng khóa file, giới hạn quyền đọc, thời gian tồn tại và runner chuyên dụng; không lưu khóa lâu dài trên image runner.

## 8. Chọn mô hình ký và bảo vệ khóa

### Ký bằng khóa được quản lý

Khóa riêng được lưu trong KMS, HSM hoặc signing service; pipeline chỉ được quyền yêu cầu ký theo policy. Cách này giúp giữ key material ngoài runner và có audit ở dịch vụ ký. Cần giới hạn principal, key usage, resource và điều kiện request. Không cấp quyền export private key nếu không cần.

### Ký keyless bằng workload identity

Trong mô hình keyless, job chứng minh danh tính bằng OIDC token; hệ thống ký phát hành chứng thư ngắn hạn hoặc liên kết chữ ký với identity và issuer. Consumer xác minh chữ ký cùng certificate identity, issuer và transparency evidence theo policy.

Keyless không có nghĩa ai chạy CI cũng được ký. Trust policy phải ràng buộc issuer, audience, subject, repository, workflow, ref và environment phù hợp. Job chạy mã pull request hoặc action chưa tin cậy không được có quyền yêu cầu chữ ký phát hành.

### Khóa tĩnh trong runner

Đây là lựa chọn có rủi ro cao hơn vì key material có thể bị đọc, sao chép hoặc tồn tại sau job. Nếu không thể tránh:

- Lưu trong secret manager hoặc HSM-backed service khi có thể.
- Dùng key riêng theo sản phẩm/môi trường, không dùng một key toàn tổ chức.
- Giới hạn signer process và filesystem access.
- Không để key xuất hiện trong log, command line, cache, artifact hoặc crash dump.
- Xoay vòng và có quy trình xử lý khi key bị nghi lộ.
- Ghi key ID và danh tính sử dụng, không ghi private key.

## 9. Ký digest bất biến, không ký một tên có thể thay đổi

Tag và tên artifact là nhãn tham chiếu. Một tag như `stable`, `latest` hoặc `v3` có thể được di chuyển sang digest khác nếu registry cho phép. Nếu pipeline ký hoặc kiểm tra chỉ dựa trên tag, một lần thay đổi sau đó có thể khiến consumer tải nội dung khác.

Quy trình an toàn:

1. Build và tạo artifact.
2. Tính digest.
3. Lưu artifact theo digest trong kho có quyền phù hợp.
4. Xác minh provenance, test evidence và security gate cho digest đó.
5. Yêu cầu signer ký digest cụ thể.
6. Publish/promote đúng digest đã ký.
7. Xác minh digest tại registry đích.
8. Gắn tag sau khi publish nếu cần, nhưng tag phải trỏ đến cùng digest.

Nếu registry hỗ trợ immutable tag hoặc retention lock, bật theo policy. Dù vậy, downstream vẫn nên xác minh digest. Tag immutability là một lớp kiểm soát registry, không thay thế định danh nội dung.

Không tải lại artifact bằng tag sau khi ký. Nếu bắt buộc tải lại từ registry, so sánh digest với giá trị đã ký trước khi sử dụng. Nếu digest không khớp, từ chối deploy và điều tra thay đổi.

## 10. Ví dụ ký container image bằng Cosign sau khi kiểm tra

Ví dụ sau minh họa trình tự keyless signing với Cosign. Các biến phải được lấy từ build record đáng tin cậy; không lấy tag hoặc digest từ input tùy ý của pull request.

```bash
set -euo pipefail

IMAGE="registry.example.com/payments/api"
DIGEST="sha256:<VERIFIED_IMAGE_DIGEST>"
IMAGE_REF="${IMAGE}@${DIGEST}"

# Các bước verify-provenance.sh và evaluate-release-gates.sh phải
# xác minh subject digest, builder, source, test evidence và policy.
./ci/verify-provenance.sh "$IMAGE_REF"
./ci/evaluate-release-gates.sh "$IMAGE_REF"
./ci/verify-release-approval.sh "$IMAGE_REF"

# Chỉ job có workload identity đã được trust policy giới hạn mới ký.
cosign sign --yes "$IMAGE_REF"

# Xác minh chữ ký theo identity và issuer mong đợi.
cosign verify \
  --certificate-identity "https://github.com/acme/payments-api/.github/workflows/release.yml@refs/tags/v*" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

`<VERIFIED_IMAGE_DIGEST>` là placeholder; cần thay bằng digest thực tế đã được xác minh. Ví dụ minh họa lệnh Cosign keyless, không phải policy hoàn chỉnh. Certificate identity chính xác phụ thuộc workflow/ref và cấu hình issuer; không dùng wildcard rộng nếu policy yêu cầu một workflow/ref cụ thể. Trust policy OIDC và quyền phát hành cần được cấu hình ở nền tảng CI. Các script `verify-*` là thành phần phải được bảo vệ và review; chúng cần kiểm tra evidence thật, không chỉ trả về exit code thành công.

Trong hệ thống thực tế, nên để bước verify và signer tách biệt. Nếu job ký chạy script từ cùng revision không tin cậy mà nó đang ký, mã đó có thể thay đổi logic kiểm tra hoặc gọi signer trực tiếp. Job ký chỉ nên thực thi logic xác minh đã được kiểm soát, lấy artifact theo digest và nhận request có policy rõ.

## 11. Ví dụ kiểm soát quyết định ký trong pipeline

Pseudocode sau thể hiện quyết định fail-closed. Nó không phải schema của một CI platform cụ thể.

```text
function authorize_signing(request):
    require request.repository in approved_repositories
    require request.workflow_revision in approved_workflows
    require request.ref matches protected_release_ref
    require request.environment == "release"

    artifact = fetch_by_digest(request.artifact_digest)
    require digest(artifact) == request.artifact_digest

    provenance = verify_attestation(request.provenance_reference)
    require provenance.subject_digest == request.artifact_digest
    require provenance.builder in approved_builders
    require provenance.source_commit == request.source_commit

    evidence = load_test_and_security_evidence(request.evidence_reference)
    require evidence.subject_digest == request.artifact_digest
    require evidence.policy_version == current_policy_version
    require evidence.all_required_gates == "passed"

    approval = verify_release_approval(request.approval_reference)
    require approval.artifact_digest == request.artifact_digest
    require approval.environment == request.environment

    return signing_service.sign(request.artifact_digest)
```

Các `require` phải kiểm tra bằng chứng có chữ ký hoặc nguồn xác thực phù hợp. Không tin các giá trị do job caller tự khai nếu chúng không được ràng buộc với OIDC claims, attestation hoặc hệ thống approval. Nếu một bằng chứng thiếu, hết hạn, không khớp digest hoặc không thể xác minh, từ chối ký.

## 12. Ký package, file và attestation

Không phải artifact nào cũng là container image. Với package hoặc binary, có thể ký file trực tiếp hoặc tạo attestation chứa subject digest. Quy trình vẫn cần xác định chính xác byte được ký và cách consumer xác minh.

Đối với file:

- Tính digest của file sau khi build và trước khi ký.
- Xác minh provenance và gate tham chiếu cùng digest.
- Ký file hoặc statement chứa digest theo định dạng được tổ chức hỗ trợ.
- Lưu chữ ký/bundle ở vị trí tách biệt, có thể truy xuất và không ghi đè file gốc.
- Khi verify, kiểm tra chữ ký, certificate/identity, issuer và subject digest.

Đối với attestation:

- Xác định subject là artifact cụ thể bằng digest.
- Ghi predicate phù hợp như provenance, SBOM hoặc test result.
- Ký attestation bằng identity được kiểm soát.
- Kiểm tra schema, issuer, signer identity và nội dung claims.
- Lưu attestation cùng artifact reference và policy version.

Một SBOM được ký chỉ chứng minh SBOM đó được ký bởi identity tương ứng và nội dung không đổi. Nó không tự chứng minh SBOM đầy đủ hoặc phản ánh chính xác artifact. Cần xác minh SBOM được tạo từ đúng artifact/build materials và kiểm tra subject digest.

## 13. Chống TOCTOU giữa kiểm tra và ký

TOCTOU (time-of-check to time-of-use) xảy ra khi đối tượng thay đổi sau khi kiểm tra nhưng trước khi ký hoặc publish. Pipeline có thể xác minh một file, sau đó một process khác thay file cùng đường dẫn trước khi signer đọc.

Các biện pháp giảm rủi ro:

- Dùng object bất biến theo digest hoặc versioned object storage.
- Chuyển artifact sang vùng chỉ đọc trước khi verify.
- Giới hạn quyền ghi vào artifact store; job test/scan không có quyền ghi đè object.
- Signer tự lấy artifact theo digest và xác minh digest ngay trước khi ký.
- Không dùng thư mục workspace chia sẻ có thể ghi bởi process khác.
- Tránh symlink hoặc đường dẫn động có thể trỏ sang file khác sau khi kiểm tra.
- Publish theo digest và xác minh lại ở registry đích.
- Gắn approval và evidence với digest thay vì file name/tag.

Nếu signer chỉ nhận một đường dẫn local, cần bảo đảm không có process khác có quyền thay đổi file hoặc thư mục cha trong khoảng thời gian verify/sign. Một cách tốt hơn là signer đọc từ kho bất biến bằng digest, tự tính lại hash và chỉ ký sau khi xác minh policy.

## 14. Xử lý ngoại lệ và kết quả gate không đạt

Không nên cho phép một cờ `skip-signature-check`, `force-release` hoặc biến môi trường do người gọi workflow tự đặt để bỏ qua điều kiện ký. Ngoại lệ cần được quản lý như một quyết định release có tác động cao.

Nếu policy cho phép ngoại lệ:

- Ghi rõ gate nào được miễn và lý do.
- Gắn ngoại lệ với artifact digest, release, môi trường và thời hạn.
- Yêu cầu approver có thẩm quyền độc lập với người tạo artifact.
- Ghi nhận risk owner và biện pháp bù trừ.
- Không miễn kiểm tra tính toàn vẹn, danh tính signer hoặc xác minh nguồn gốc cơ bản.
- Đưa ngoại lệ vào attestation/audit record để downstream có thể đánh giá.

Nếu provenance không hợp lệ, digest không khớp hoặc danh tính builder/signer không được phép, không ký. Nếu scanner hoặc test gặp lỗi hạ tầng, trạng thái phải là incomplete/error chứ không phải pass. Quy trình phục hồi cần chạy lại gate hoặc xử lý ngoại lệ được phê duyệt; không tự động ký để giữ tiến độ release.

## 15. Xác minh chữ ký sau khi ký và trước khi triển khai

Việc signer trả về thành công chưa đủ để chứng minh artifact được publish đúng. Pipeline cần xác minh chữ ký và digest sau khi ký, sau khi upload và trước khi deploy.

Consumer/downstream cần kiểm tra:

- Chữ ký hợp lệ theo thuật toán và trust root được chấp nhận.
- Subject digest trong chữ ký/attestation trùng với artifact được tải.
- Certificate identity hoặc key ID thuộc signer được phép.
- Issuer đúng và certificate/identity còn đáp ứng policy.
- Transparency evidence hoặc timestamp hợp lệ nếu quy trình yêu cầu.
- Provenance trỏ đến builder, source và workflow được tin cậy.
- Test/security evidence tham chiếu đúng digest và policy version.
- Release approval gắn với đúng digest và environment.

Không chỉ kiểm tra “có chữ ký”. Một artifact có thể có chữ ký từ một key hợp lệ nhưng key đó không được phép ký sản phẩm này. Một chữ ký có thể hợp lệ nhưng subject digest khác artifact đã tải. Policy xác minh phải kiểm tra cả cryptographic validity lẫn authorization context.

Trước deployment, tải artifact theo digest đã ghi trong release record, xác minh lại chữ ký và provenance, rồi deploy đúng digest đó. Không resolve tag mới tại thời điểm deploy nếu tag có thể đã thay đổi sau khi release được duyệt.

## 16. Kiểm toán hoạt động ký và ứng phó khi signer bị xâm nhập

Audit cần cho biết ai hoặc workload nào đã yêu cầu ký, artifact nào được ký, bằng chứng nào đã được kiểm tra và policy nào cho phép quyết định.

Các trường nên lưu:

- Artifact name/type và digest.
- Repository, source commit, ref/tag, workflow revision, run ID và job ID.
- Builder identity, runner image/identity và provenance reference.
- Test evidence, security gate results và policy version.
- Approval identity, environment và change/release reference.
- Signer identity, issuer, certificate/key ID và thời điểm ký.
- Signature/attestation bundle reference và transparency record nếu có.
- Registry destination, digest sau publish và deployment reference.
- Kết quả verify ở downstream và các lần từ chối ký.

Không ghi private key, token hoặc credential vào audit. Lưu metadata đủ để truy vết và bảo vệ log khỏi việc job đang được kiểm toán sửa/xóa.

Khi nghi ngờ signer hoặc key bị xâm nhập:

1. Ngừng cấp quyền ký mới cho identity/key bị ảnh hưởng.
2. Thu hồi hoặc vô hiệu hóa credential/session và cập nhật trust policy.
3. Xác định khoảng thời gian, artifact digest, repository và run ID có liên quan.
4. Rà soát chữ ký/attestation được tạo trong khoảng đó và xác minh log dịch vụ ký.
5. Đánh dấu digest nghi ngờ trong denylist hoặc policy chặn tiêu thụ; không giả định xóa tag sẽ vô hiệu chữ ký.
6. Kiểm tra artifact đã publish/deploy và quyết định thu hồi, rebuild hoặc triển khai lại.
7. Xoay vòng key hoặc chuyển sang identity mới; kiểm thử consumer trust policy.
8. Lưu bằng chứng, thời điểm, owner và quyết định phục hồi.

Chữ ký đã tạo thường không tự biến mất khi key bị thu hồi. Consumer cần policy cập nhật để từ chối signer/key hoặc digest bị ảnh hưởng, và tổ chức cần xác định artifact nào phải bị chặn. Nếu dùng keyless, thay đổi trust policy và issuer identity cũng cần được truyền đến các consumer để tránh tiếp tục tin một identity đã bị xâm nhập.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Ký ngay sau build | Artifact có thể chưa qua test, scan hoặc review | Đặt verify và security gate trước signer |
| Chỉ ký tag hoặc tên file | Tag/tên có thể trỏ sang nội dung khác | Ký digest bất biến |
| Lấy digest từ cùng workspace chưa tin cậy | File và checksum có thể cùng bị thay đổi | Lấy digest từ build record/provenance được xác thực |
| Không xác minh subject của provenance | Provenance hợp lệ nhưng mô tả artifact khác | So sánh subject digest, source, builder và run ID |
| Test evidence không gắn digest | Kết quả test có thể thuộc artifact khác | Ràng buộc report với digest, suite revision và run ID |
| Cấp key cho toàn workflow | Mã build/test có thể tự ký artifact tùy ý | Tách signer và dùng KMS/HSM hoặc keyless policy |
| Tin OIDC token hợp lệ là đủ | Workflow không được phép có thể lấy credential ký | Ràng buộc issuer, audience, subject, ref, workflow và environment |
| Publish lại theo tag sau khi ký | Có thể phát hành digest khác | Publish và deploy đúng digest đã ký |
| Bỏ qua gate khi scanner lỗi | Artifact thiếu bằng chứng vẫn được ký | Fail closed; phân biệt fail/error/not_run |
| Chỉ kiểm tra có chữ ký | Không xác minh signer hoặc subject có được phép | Kiểm tra identity, issuer, digest và policy |
| Nghĩ thu hồi key xóa được chữ ký cũ | Consumer vẫn có thể chấp nhận chữ ký đã phát hành | Cập nhật trust policy/denylist và đánh giá artifact bị ảnh hưởng |

## 18. Checklist chỉ ký sau khi xác minh

- [ ] Artifact được định danh bằng digest và lấy từ nguồn lưu trữ được kiểm soát.
- [ ] Digest kỳ vọng đến từ build record/provenance đáng tin, không từ cùng đầu vào chưa xác minh.
- [ ] Provenance được xác minh về subject, source, builder, workflow, run ID và materials theo policy.
- [ ] Test evidence và security gate tham chiếu cùng artifact digest.
- [ ] Gate có trạng thái rõ `pass`, `fail`, `error` hoặc `not_run`; thiếu bằng chứng không được coi là pass.
- [ ] Release ref/tag được bảo vệ và approval gắn với digest cùng environment.
- [ ] Job ký có identity riêng và trust policy giới hạn repository, workflow, ref, audience và environment.
- [ ] Signing key nằm trong KMS/HSM/service hoặc dùng keyless; không lưu private key lâu dài trên runner.
- [ ] Signer tự xác minh artifact digest và policy ngay trước khi ký.
- [ ] Artifact gốc bất biến giữa bước verify, sign và publish; không có đường ghi cạnh tranh.
- [ ] Chữ ký/attestation gắn với digest, identity signer và bằng chứng phù hợp.
- [ ] Publish và deploy đúng digest đã ký; xác minh lại tại registry và consumer.
- [ ] Audit ghi source, builder, evidence, approval, signer, digest và policy version.
- [ ] Có quy trình chặn digest, thu hồi identity/key và đánh giá artifact khi signer bị xâm nhập.

Chữ ký chỉ tạo ra giá trị tin cậy khi pipeline ký đúng đối tượng và đúng điều kiện. Xác minh digest, provenance, test evidence, security gate, release approval và danh tính signer trước khi cấp quyền ký; sau đó publish và deploy chính digest đã ký. Khi trách nhiệm build, verify, sign và publish được phân tách, pipeline có thể chứng minh không chỉ ai đã ký artifact mà còn vì sao artifact đó đủ điều kiện để được ký và đưa vào môi trường tiếp theo.
