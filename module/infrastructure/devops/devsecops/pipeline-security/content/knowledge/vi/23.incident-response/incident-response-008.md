# Tái dựng từ nguồn và môi trường sạch đã được xác minh

Trong module `DEVSECOPS_PIPELINE_SECURITY`, sau khi phát hiện source, workflow, runner, dependency hoặc credential có thể đã bị xâm nhập, tổ chức cần tạo lại artifact từ một chuỗi đầu vào đáng tin cậy. Không nên tiếp tục phát hành từ runner cũ, workspace cũ hoặc cache chưa xác minh chỉ vì pipeline đã chạy lại thành công. Môi trường build có thể còn persistence; dependency có thể bị thay thế; workflow có thể gọi action không còn đáng tin; và artifact được tạo trong khoảng thời gian compromise có thể không phản ánh đúng source đã review.

Tái dựng an toàn bắt đầu bằng việc xác định source revision được phê duyệt, khôi phục workflow và toolchain từ nguồn có thể xác minh, tạo runner sạch, lấy dependency từ registry được phép, build artifact mới, rồi kiểm tra digest, SBOM, provenance, chữ ký và security gate. Mỗi đầu vào cần có nguồn và phiên bản rõ ràng. Artifact mới phải được coi là một đối tượng mới, có digest và evidence riêng; không ghi đè lịch sử hoặc dùng kết quả kiểm tra cũ để hợp thức hóa đầu ra mới.

## 1. Mục tiêu của trusted rebuild

Trusted rebuild là quy trình tạo lại phần mềm sau incident bằng source, dependency, workflow, builder và môi trường đã được xác minh. Mục tiêu không chỉ là tạo ra một binary hoặc image hoạt động, mà còn chứng minh được artifact đến từ đâu và các kiểm soát bắt buộc đã chạy trên đúng artifact đó.

Một trusted rebuild cần đạt các mục tiêu:

- Chọn đúng repository và commit đã được review, không lấy source từ branch/tag chưa xác minh.
- Khôi phục workflow, action, script và policy từ revision tin cậy.
- Dùng runner mới hoặc môi trường đã được tái tạo từ image sạch.
- Pin toolchain, base image và dependency; xác minh nguồn và integrity.
- Tránh tái sử dụng cache, workspace hoặc build output từ môi trường nghi compromise.
- Tạo artifact mới, tính digest sau bước đóng gói cuối cùng và lưu theo định danh bất biến.
- Tạo SBOM, provenance và test/scan evidence gắn với đúng digest hoặc source snapshot.
- Xác minh signer, chữ ký, approval và policy trước khi publish hoặc deploy.
- Lưu build record và audit để có thể tái dựng quyết định sau này.

Trusted rebuild không tự động chứng minh source không có mã độc hoặc mọi lỗ hổng đã được phát hiện. Nó chứng minh quá trình tạo artifact có đầu vào và môi trường được kiểm soát theo tiêu chí đã định. Review source, threat analysis, scan và kiểm thử vẫn cần thiết.

## 2. Khi nào cần tái dựng từ đầu?

Không phải mọi incident đều yêu cầu rebuild toàn bộ sản phẩm. Tuy nhiên, nếu một thành phần có thể đã làm thay đổi source, dependency, toolchain, build output hoặc bằng chứng, cần xác định artifact nào còn đáng tin.

Các tình huống thường yêu cầu trusted rebuild:

- Runner hoặc build host bị nghi compromise, có persistence hoặc credential tồn dư.
- Cache được tạo bởi job không tin cậy đã được job phát hành sử dụng.
- Dependency registry/mirror có dấu hiệu bị xâm nhập hoặc package bị thay byte.
- Workflow/action/reusable workflow bị thay đổi ngoài review hoặc có quyền vượt quá nhu cầu.
- Build tool, compiler, base image hoặc bootstrap script không còn nguồn gốc xác minh được.
- Artifact digest không khớp build record, provenance hoặc registry metadata.
- Signing identity bị lạm dụng trong khoảng thời gian tạo artifact.
- Không thể chứng minh artifact đang triển khai được tạo từ commit đã phê duyệt.
- Security evidence cũ, sai subject hoặc được tạo bởi identity không đáng tin.
- Incident response yêu cầu loại bỏ mọi đầu vào có thể bị ảnh hưởng và tạo release mới.

Nếu chỉ một artifact bị nghi vấn, có thể tái dựng riêng artifact đó cùng các dependency và môi trường liên quan. Nếu builder image, shared action, signer hoặc trust root bị compromise, phạm vi cần mở rộng đến mọi artifact được tạo bằng thành phần đó trong khoảng thời gian rủi ro.

## 3. Xác định trust boundary trước khi build

Trước khi tạo artifact, lập danh sách các thành phần phải được xác minh. Không giả định một nguồn tin cậy chỉ vì nó nằm trong cùng organization hoặc đã được sử dụng lâu.

| Thành phần | Câu hỏi xác minh | Bằng chứng cần giữ |
|---|---|---|
| Source repository | Repository có đúng owner và quyền truy cập không? | Repository ID, audit, branch/tag rules |
| Source revision | Commit nào được review và phê duyệt? | Full commit SHA, PR review, merge record |
| Workflow | Workflow revision có được bảo vệ không? | Workflow commit SHA, CODEOWNERS, review record |
| Action/reusable workflow | Code thực thi có được pin và review không? | Full commit SHA, source reference, approval |
| Build runner | Image và host có sạch, đúng baseline không? | Runner image digest, provisioning record, scan result |
| Toolchain | Compiler, package manager và build tools có nguồn rõ không? | Version, digest/checksum, signature, source |
| Dependency | Package đến từ registry được phép và đúng version không? | Lockfile, PURL, checksum, registry audit |
| Cache | Writer và nội dung có đáng tin không? | Cache key, creator run, scope, digest hoặc quyết định invalidate |
| Artifact store | Artifact được lưu và bảo vệ ra sao? | Digest, producer run, registry audit, immutability policy |
| Signer | Identity/key có được xác minh và không bị compromise không? | Issuer, subject, key/certificate ID, audit |
| Deployment target | Environment và resource scope có đúng không? | Approval, target identity, deployment policy |

Nếu một thành phần không thể xác minh, đánh dấu `unknown` và quyết định có thể thay thế nó bằng nguồn khác hay cần giữ freeze. Không tự coi unknown là trusted. Với thành phần dùng chung, xác định mọi sản phẩm và workflow phụ thuộc để đánh giá blast radius.

## 4. Chọn source revision đã được phê duyệt

Source là điểm bắt đầu của trusted rebuild. Cần xác định commit được chấp thuận sau review và bảo đảm workflow checkout đúng commit đó.

Các bước:

1. Xác định repository ID và owner chính thức.
2. Chọn commit SHA đầy đủ đã qua review/approval theo quy trình.
3. Kiểm tra parent commit, tree SHA và diff với revision cuối cùng được tin cậy.
4. Rà soát thay đổi trong workflow, action, build script, Dockerfile, manifest, lockfile và deployment config.
5. Xác minh submodule, Git LFS, generated source và repository phụ được sử dụng.
6. Kiểm tra branch/tag protection, force-push và tag movement trong khoảng thời gian incident.
7. Ghi source SHA vào build record và provenance.

Không dùng branch `main`, tag `stable` hoặc tên release làm định danh duy nhất. Những ref này có thể thay đổi. Nếu tổ chức dùng signed commit hoặc signed tag, xác minh signer và trust policy; chữ ký hợp lệ không thay thế review và kiểm tra nội dung.

Nếu commit cuối cùng đã bị ảnh hưởng, chọn revision sạch trước đó hoặc tạo commit remediation mới được review. Không xóa lịch sử để che thay đổi. Giữ liên kết giữa incident, commit bị ảnh hưởng, commit remediation và artifact được tái dựng.

## 5. Khôi phục workflow và dependency thực thi

Workflow và action có thể truy cập token, secret, workspace và network của job. Vì vậy, chúng phải được xác minh như mã thực thi có quyền.

Trước khi build:

- Khôi phục workflow từ commit đã review và xác minh file hash/revision.
- Rà soát trigger, `permissions`, environment, secret scope và OIDC permission.
- Xác nhận pull request không tin cậy không chạy trong job có credential phát hành.
- Pin action/reusable workflow bên ngoài bằng full commit SHA.
- Xác minh container action theo image digest và registry source.
- Rà soát script bootstrap, install hook, Makefile, build plugin và tool download.
- Kiểm tra CODEOWNERS, branch rules, required checks và approval.
- Xác nhận reusable workflow chỉ nhận input/secret cần thiết.
- Chạy lint và policy-as-code trên workflow đã khôi phục.

Không lấy workflow từ runner hoặc cache bị ảnh hưởng. Nếu cần dùng backup, xác minh thời điểm tạo, commit nguồn và quyền sửa. Không coi bản backup là sạch chỉ vì nó được lưu trước khi incident được phát hiện; compromise có thể đã tồn tại lâu hơn thời gian phát hiện.

## 6. Tái tạo runner từ image sạch

Runner cũ có thể chứa process nền, runner agent bị sửa, credential tạm, workspace hoặc cache không đáng tin. Với runner bị nghi compromise, ưu tiên drain/cô lập và tạo instance mới từ image đã được phê duyệt.

Một quy trình tái tạo:

1. Ghi runner ID, group, labels, instance ID, image version và job liên quan.
2. Thu thập log/snapshot cần thiết nếu an toàn và theo chính sách pháp chứng.
3. Thu hồi registration token, instance identity và credential có thể bị lạm dụng.
4. Tạo instance mới từ image có digest đã xác minh.
5. Cài runner agent và toolchain từ nguồn tin cậy, pin version và kiểm tra checksum/chữ ký.
6. Áp dụng baseline hardening, user không đặc quyền, filesystem phù hợp và network egress giới hạn.
7. Đảm bảo workspace/cache sạch và process cleanup sau mỗi job.
8. Cấp identity ngắn hạn chỉ cho runner pool và job class cần thiết.
9. Chạy kiểm tra health, configuration drift và test không có secret.
10. Đưa runner vào pool giới hạn, theo dõi rồi mới mở rộng.

Không tái sử dụng snapshot của runner bị compromise bằng cách chỉ thay hostname hoặc registration token. Snapshot có thể chứa persistence. Nếu runner image dùng chung, xác minh nguồn build image, package, startup script và signer của image.

## 7. Xác minh toolchain và build environment

Build tool có thể ảnh hưởng trực tiếp đến binary hoặc image. Compiler, linker, package manager, SDK, container runtime và build plugin cần được pin và lấy từ nguồn tin cậy.

Ghi nhận:

- Tên, phiên bản và digest của compiler/build tool.
- OS/base image và image digest của runner/container build.
- Package manager version và configuration.
- Build flags, environment variables có ảnh hưởng đến output.
- Plugin, extension và script được gọi trong build.
- Nguồn tải tool, checksum/chữ ký và thời điểm xác minh.
- Architecture, locale, timezone và dependency môi trường nếu ảnh hưởng tính tái lập.
- Build invocation và workflow revision.

Không tải tool từ URL không được phê duyệt trong lúc build. Không dùng `latest` cho base image hoặc tool container nếu không resolve và ghi digest. Nếu dùng mirror nội bộ, xác minh quy trình đồng bộ và audit của mirror. Với toolchain có khả năng ký release, xác minh chữ ký từ publisher theo trust root đã được phê duyệt.

## 8. Lấy dependency từ nguồn đã xác minh

Dependency là một trong những nguồn đầu vào có thể bị thay thế mà không làm thay đổi source code của ứng dụng. Trusted rebuild cần khóa dependency resolution và xác minh package integrity.

Các yêu cầu:

- Dùng manifest và lockfile đã được review, ghi digest của lockfile.
- Cài đặt theo chế độ frozen/locked để không tự cập nhật resolution.
- Allowlist registry/namespace và xác định source mapping.
- Xác minh checksum/integrity theo metadata tin cậy.
- Kiểm tra package signature/provenance nếu hệ sinh thái hỗ trợ.
- Xác định dependency trực tiếp, bắc cầu, vendored và tải động.
- Quét vulnerability và malware theo policy.
- Tạo SBOM từ artifact cuối cùng, không chỉ từ manifest.
- Ghi package coordinates/PURL, version và registry source vào build evidence.

Không dùng package cache chưa xác minh. Nếu lockfile thiếu integrity hoặc package source không rõ, tải lại từ registry được phê duyệt và xác minh độc lập. Nếu package đã bị nghi đầu độc, quarantine package/version/digest và kiểm tra các artifact được build từ package đó.

## 9. Quyết định sử dụng hay loại bỏ cache

Cache có thể tiết kiệm thời gian nhưng cũng có thể mang dữ liệu do job không tin cậy ghi vào. Sau incident, không mặc định cache cũ là hợp lệ.

Có thể cân nhắc tái sử dụng cache khi:

- Xác định được writer, run ID, repository và trust level.
- Cache key bao gồm lockfile/source/toolchain/configuration liên quan.
- Integrity hoặc content manifest có thể xác minh.
- Cache không chứa secret hoặc credential.
- Writer không thuộc nguồn không tin cậy và cache không được chia sẻ sai trust boundary.
- Policy cho phép cache age và database freshness hiện tại.

Nếu thiếu một trong các bằng chứng quan trọng, invalidate/quarantine cache và tải dependency hoặc build lại từ nguồn đã xác minh. Không đưa cache nghi vấn vào runner có signing/deploy credential để kiểm tra. Phân tích cache trong môi trường cô lập, read-only.

Cache mới nên được tạo bởi runner tin cậy, phân vùng theo repository/trust level và key theo digest của lockfile/toolchain. Ghi creator run và timestamp để điều tra sau này.

## 10. Cô lập quá trình build và giới hạn quyền

Build job không cần quyền production. Nó thường chỉ cần đọc source/dependency và ghi artifact vào vùng tạm hoặc registry build. Tách build khỏi sign, publish và deploy giúp giảm tác động nếu build script hoặc dependency độc hại.

Nguyên tắc:

- Dùng user không đặc quyền và filesystem workspace có phạm vi.
- Không cấp signing key hoặc production secret cho build job.
- Giới hạn token ở `contents: read` hoặc quyền đọc cần thiết.
- Chỉ cấp network egress tới source, dependency registry và dịch vụ build cần dùng.
- Không mount Docker socket/host path hoặc credential của host nếu không cần.
- Dùng runner ephemeral hoặc tái tạo sạch sau job nhạy cảm.
- Tách cache và artifact theo trust level.
- Không thực thi artifact từ PR trong job có quyền ghi/publish.
- Ghi log build và metadata mà không tiết lộ secret.

Nếu build cần truy cập private dependency, cấp token đọc ngắn hạn và chỉ trong job cần thiết. Token phải hết hạn hoặc được thu hồi sau khi build; không lưu trong cache hoặc artifact. Không dùng token ghi registry nếu build chỉ cần tải package.

## 11. Thực hiện build và ghi nhận đầu ra

Sau khi source, workflow, runner, toolchain và dependency đã được xác minh, thực hiện build theo invocation có thể tái hiện.

Build record nên lưu:

- Source repository và full commit SHA.
- Workflow revision, run ID, job ID và attempt.
- Builder identity và runner image digest.
- Toolchain versions/digests và build flags.
- Lockfile digest, dependency sources và materials.
- Thời điểm build, architecture và environment context.
- Artifact name/type, size và digest.
- Cache entries đã dùng hoặc xác nhận không dùng cache.
- Exit status và log reference.

Tính digest sau khi hoàn tất mọi bước đóng gói, strip, signing envelope hoặc biến đổi ảnh hưởng nội dung. Nếu artifact được repackage sau build, tính digest mới và ghi quan hệ input/output. Không ghi đè artifact cũ hoặc tag cũ mà không giữ lịch sử.

## 12. Reproducible build và mức độ có thể tái lập

Reproducible build là khả năng tạo cùng output từ cùng source và điều kiện build được xác định. Nó giúp phát hiện khác biệt bất ngờ và hỗ trợ xác minh artifact. Tuy nhiên, không phải mọi dự án đều có thể đạt bit-for-bit reproducibility ngay lập tức.

Để tăng tính tái lập:

- Pin source revision, dependency, base image và toolchain.
- Khóa build flags, locale, timezone và biến môi trường ảnh hưởng output.
- Loại bỏ timestamp ngẫu nhiên hoặc ghi nhận cách chuẩn hóa.
- Dùng dependency registry/mirror có metadata và checksum ổn định.
- Ghi invocation và builder image digest.
- Tách dữ liệu runtime/secret khỏi artifact build.
- So sánh digest giữa các build độc lập khi có thể.
- Điều tra mọi khác biệt thay vì tự động chấp nhận output mới.

Nếu build không tái lập hoàn toàn, provenance cần ghi rõ yếu tố không xác định và policy đánh giá mức chấp nhận. Một digest khác không tự động chứng minh compromise, nhưng phải được giải thích. Ngược lại, hai build có cùng digest cũng không chứng minh source/builder đáng tin nếu cả hai cùng dùng một môi trường đã bị xâm nhập.

## 13. Tạo SBOM và provenance cho artifact mới

Artifact tái dựng cần inventory và nguồn gốc gắn với đúng digest. SBOM mô tả thành phần; provenance mô tả source, builder và invocation. Hai loại bằng chứng bổ sung nhau.

SBOM nên ghi:

- Artifact subject và digest.
- Format/schema version như SPDX hoặc CycloneDX.
- Component identity, version, supplier/PURL và dependency relationships.
- Generator/tool version, scope và timestamp.
- Những phần không được phân tích hoặc không nhận diện được.

Provenance nên ghi:

- Subject artifact digest.
- Source repository và commit SHA.
- Builder identity, workflow revision và run ID.
- Build invocation, parameters và materials/dependencies.
- Thời điểm tạo và reference đến attestation.

Không coi SBOM là bằng chứng package an toàn. Không coi provenance là bằng chứng test đã pass. Consumer cần xác minh chữ ký, signer/issuer, subject digest và claims theo trust policy, sau đó đối chiếu với test/scan evidence và approval.

## 14. Chạy lại các security gate trên đúng artifact

Artifact mới có digest mới phải được đánh giá theo policy. Không tái sử dụng test hoặc scan report từ artifact cũ chỉ vì source commit hoặc version label giống nhau.

Các gate thường cần xem xét:

- Unit/integration/E2E test theo artifact và test suite revision.
- SAST/secret scan trên source snapshot đã được xác minh.
- SCA trên lockfile/SBOM và artifact cuối cùng.
- Container/image scan trên image digest.
- IaC/configuration scan trên deployment bundle đã xác định.
- Malware/package integrity checks theo policy.
- Provenance và signature verification.
- Policy kiểm tra permission, workflow, identity và release approval.

Mỗi report cần có subject phù hợp, commit/run ID, tool/rule/database version, timestamp và kết quả. Gate phải phân biệt `passed`, `failed`, `error`, `not_run`, `stale` và `unknown`. Không coi scanner timeout hoặc database không khả dụng là không có finding.

Nếu advisory database mới hơn so với lần scan trước, đánh giá lại theo freshness policy. Nếu policy/rule set thay đổi, xác định loại evidence nào phải chạy lại. Khi report không thể liên kết với digest hoặc source snapshot, tạo report mới.

## 15. Ký artifact bằng identity đã được khôi phục

Chỉ ký artifact sau khi digest và evidence được xác minh. Signing job nên tách khỏi build job và nhận identity ngắn hạn từ trust policy hẹp.

Trước khi ký:

- Xác minh artifact digest từ kho lưu trữ tin cậy.
- Kiểm tra provenance subject và builder identity.
- Xác minh required security gate đã đạt trên đúng digest/source snapshot.
- Kiểm tra approval và release context.
- Xác nhận signer identity, issuer, audience và policy không bị compromise.
- Đảm bảo job ký không chạy mã PR hoặc action chưa review.

Chữ ký xác nhận signer đã ký nội dung tương ứng; nó không tự chứng minh artifact không có lỗ hổng. Nếu signer cũ bị compromise, consumer cần áp dụng trust policy và danh sách digest bị ảnh hưởng; không chỉ tạo key mới rồi tin mọi chữ ký cũ.

## 16. Ví dụ build sạch với dependency lockfile

Ví dụ dưới đây minh họa một job build không có quyền ghi source, dùng lockfile và tạo artifact. Các phiên bản tool/runner phải được pin theo baseline của tổ chức; cú pháp cụ thể phụ thuộc hệ sinh thái.

```yaml
name: trusted-rebuild

on:
  workflow_dispatch:
    inputs:
      source_commit:
        description: Reviewed full commit SHA
        required: true
        type: string

permissions: {}

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    outputs:
      artifact_digest: ${{ steps.digest.outputs.value }}
    steps:
      - name: Checkout approved source
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          ref: ${{ inputs.source_commit }}
          persist-credentials: false

      - name: Verify source revision
        env:
          EXPECTED_COMMIT: ${{ inputs.source_commit }}
        run: ./ci/verify-reviewed-commit.sh "$EXPECTED_COMMIT"

      - name: Install locked dependencies
        run: ./ci/install-dependencies-frozen.sh

      - name: Build
        run: ./ci/build-release.sh --output dist/

      - name: Calculate artifact digest
        id: digest
        run: ./ci/write-artifact-digest-output.sh dist/release.tar.gz

      - name: Upload artifact
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-${{ steps.digest.outputs.value }}
          path: dist/release.tar.gz
```

Đây là khung minh họa, không phải workflow production dùng trực tiếp. Input `source_commit` là dữ liệu không tin cậy; `verify-reviewed-commit.sh` phải kiểm tra SHA hợp lệ, repository đúng và commit nằm trong tập revision được phê duyệt. Không cho phép caller chọn commit tùy ý để nhận credential phát hành. `install-dependencies-frozen.sh` phải dùng chế độ frozen/locked và registry allowlist. `write-artifact-digest-output.sh` cần tính digest thực từ file hoàn tất, không tin digest do input cung cấp.

Job này không có `id-token: write`, quyền publish hoặc deploy. Upload artifact của CI không tương đương publish release; artifact cần được verify, scan, ký và promote qua job có identity riêng. Placeholder action SHA phải được thay bằng full commit SHA đã review.

## 17. Ví dụ kiểm tra digest và provenance trước promotion

Job downstream cần tải artifact theo producer run đã xác định, tính lại digest và kiểm tra attestation trước khi promote. Pseudocode:

```text
artifact = trusted_store.fetch(producer_run_id, artifact_id)
actual_digest = sha256(artifact.bytes)

require actual_digest == build_record.artifact_digest
require verify_provenance_signature(build_record.provenance)
require provenance.subject_digest == actual_digest
require provenance.source_commit == approved_commit
require provenance.builder_identity in trusted_builders
require required_gate_evidence.subject_digest == actual_digest
require required_gate_evidence.status == "passed"
require evidence_is_fresh(required_gate_evidence, current_policy)
require approval.subject_digest == actual_digest
require approval.environment == target_environment

promote_exact_digest(actual_digest)
```

Đây là pseudocode, không phải API của một nền tảng cụ thể. `trusted_store`, signature verification, freshness và approval validation phải dùng nguồn được bảo vệ độc lập với job build. Nếu thiếu provenance, sai digest hoặc thiếu gate bắt buộc, dừng promotion và chuyển incident/release owner đánh giá.

## 18. So sánh artifact cũ và artifact tái dựng

Nếu cần xác định mức độ ảnh hưởng, so sánh artifact cũ với artifact mới bằng digest và phân tích nội dung trong môi trường an toàn. Không chạy artifact nghi vấn trên hệ thống có credential.

Các bước so sánh:

- Ghi digest, size, metadata và nguồn của từng artifact.
- So sánh file list, package inventory và SBOM.
- So sánh binary/container layer hoặc archive content theo công cụ phù hợp.
- Đối chiếu dependency version, source commit và build materials.
- Xác minh provenance, signer và thời điểm ký.
- Xác định khác biệt có thể giải thích bằng toolchain, timestamp hoặc build parameters.
- Điều tra khác biệt không giải thích được và cập nhật scope incident.

Không giả định artifact mới phải có cùng digest với artifact cũ. Rebuild sạch có thể tạo digest khác do timestamp, nondeterminism hoặc dependency đã được cập nhật. Điều quan trọng là giải thích được khác biệt và có evidence mới. Nếu cần bit-for-bit reproducibility, định nghĩa môi trường và quy tắc chuẩn hóa trước khi so sánh.

## 19. Phục hồi artifact đã phát hành và deployment

Sau khi artifact mới vượt qua gate, cần xử lý các bản cũ đã publish hoặc deploy. Không chỉ thay tag mới rồi coi sự cố đã kết thúc.

Các bước:

1. Liệt kê digest cũ và package/version/tag liên quan.
2. Xác định artifact nào đã được tải hoặc deploy theo registry/deployment audit.
3. Quarantine digest bị ảnh hưởng và chặn promotion tiếp.
4. Xác định service, environment, cluster/namespace và instance đang chạy digest đó.
5. Quyết định rollback hoặc forward fix với service owner; đánh giá schema/data compatibility.
6. Deploy digest mới đã ký và xác minh, không resolve tag di động.
7. Xác nhận runtime digest sau rollout khớp release record.
8. Theo dõi health, metrics, logs và security alerts.
9. Giữ lịch sử artifact cũ, quyết định quarantine và deployment record để audit.

Nếu artifact cũ đã được copy ra ngoài registry, quarantine trong registry không thu hồi được bản sao. Consumer inventory, package mirror và deployment records cần được kiểm tra. Với khách hàng hoặc hệ thống downstream, thông báo theo quy trình disclosure/incident của tổ chức.

## 20. Khôi phục theo từng giai đoạn

Không nên mở toàn bộ pipeline và production deployment ngay sau khi một build mới thành công. Mở lại theo từng giai đoạn giúp xác nhận kiểm soát trong phạm vi nhỏ.

| Giai đoạn | Hoạt động | Điều kiện chuyển tiếp |
|---|---|---|
| Read-only | Điều tra source, log, registry và identity | Evidence được bảo toàn; scope có owner |
| Isolated validation | Lint/test/scan trên runner sạch, không secret phát hành | Toolchain, source và runner được xác minh |
| Trusted build | Tạo artifact mới từ commit đã duyệt | Build record, digest và provenance được tạo |
| Quarantine publish | Lưu artifact mới trong vùng chưa được consumer production tin cậy | Signature, SBOM và gate được xác minh |
| Staging deploy | Deploy digest mới vào staging bằng identity riêng | Rollout, health và audit đạt tiêu chí |
| Canary production | Mở phạm vi nhỏ với approval độc lập | Monitoring không phát hiện bất thường |
| Full restoration | Mở lại release/deploy theo policy | IC và owner xác nhận điều kiện phục hồi |

Mỗi giai đoạn cần có người phê duyệt, thời gian quan sát và tiêu chí quay lại freeze. Nếu phát hiện mismatch hoặc dấu hiệu compromise, dừng mở rộng và quay về containment.

## 21. Những lỗi trusted rebuild thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Rebuild trên runner cũ | Persistence hoặc credential tồn dư có thể tiếp tục ảnh hưởng | Tái tạo runner từ image sạch đã xác minh |
| Dùng branch/tag thay commit SHA | Source có thể thay đổi giữa các bước | Pin full commit SHA và lưu resolved ref |
| Khôi phục workflow từ backup không xác minh | Backup có thể đã bị sửa trước incident | Xác minh nguồn, thời điểm, review và revision |
| Dùng action tag di động | Code action có thể khác lần chạy trước | Pin full commit SHA và review cập nhật |
| Cài dependency không frozen | Build có thể kéo package khác với lockfile | Dùng lockfile, registry allowlist và integrity verification |
| Tái sử dụng cache không rõ writer | Có thể đưa dữ liệu đầu độc vào build mới | Invalidate/quarantine cache và rebuild từ nguồn sạch |
| Dùng base image `latest` | Toolchain/OS thay đổi ngoài review | Pin image digest và ghi version |
| Dùng credential production trong build | Build script/dependency có thể truy cập quyền nhạy cảm | Tách build identity khỏi signer/publisher/deployer |
| Chỉ kiểm tra artifact name/tag | Nhầm nội dung hoặc artifact khác | Tính digest và xác minh subject/provenance |
| Dùng test/scan report cũ | Gate không mô tả artifact mới | Chạy lại gate trên đúng digest/source snapshot |
| Ký trước khi verify | Chữ ký hợp thức hóa artifact chưa được kiểm tra | Verify evidence và approval trước signing |
| Ghi đè artifact cũ | Mất bằng chứng và khó truy vết | Lưu immutable/versioned artifact records |
| Mở production ngay sau build pass | Chưa xác nhận deployment control và runtime | Khôi phục theo giai đoạn, staging/canary và monitoring |

## 22. Checklist trusted rebuild

- [ ] Repository và source commit được chọn từ nguồn đã xác minh và qua review.
- [ ] Workflow revision, action/reusable workflow SHA và build script được kiểm tra.
- [ ] Branch/tag rules, CODEOWNERS, required checks và environment protection được xác minh.
- [ ] Runner cũ bị ảnh hưởng được drain/cô lập; runner mới được tạo từ image digest tin cậy.
- [ ] Toolchain, base image, package manager và build plugin được pin và xác minh nguồn.
- [ ] Dependency lockfile được review; cài đặt frozen; registry/namespace được allowlist.
- [ ] Cache không rõ nguồn được invalidate/quarantine; cache mới phân vùng theo trust level.
- [ ] Build job không có signing key, production secret hoặc quyền deploy.
- [ ] Build invocation, materials, runner, workflow revision và source SHA được ghi.
- [ ] Artifact mới có digest sau bước đóng gói cuối cùng và được lưu bất biến.
- [ ] SBOM được tạo từ artifact cuối cùng và gắn đúng subject digest.
- [ ] Provenance xác nhận source, builder, workflow, invocation và artifact digest.
- [ ] Test/SAST/SCA/secret/image/IaC gate chạy theo policy với evidence mới.
- [ ] Scanner/rule/database version và freshness được ghi nhận.
- [ ] Signer identity, issuer và trust policy được xác minh trước khi ký.
- [ ] Publish/deploy chỉ dùng digest đã ký và đã qua gate.
- [ ] Artifact cũ bị ảnh hưởng được quarantine và downstream consumer được xác định.
- [ ] Runtime digest sau deploy khớp release record.
- [ ] Khôi phục theo giai đoạn, có approval và monitoring tăng cường.
- [ ] Build record, evidence, incident link và quyết định được lưu cho audit.

Trusted rebuild là cách đưa pipeline trở lại trạng thái có thể tin cậy sau khi một phần chuỗi cung ứng bị nghi xâm nhập. Hãy bắt đầu từ source revision và workflow đã được review, tạo runner sạch, xác minh toolchain/dependency, loại bỏ cache không rõ nguồn, rồi build artifact mới với digest và provenance riêng. Chạy lại các gate bắt buộc trên đúng artifact, ký bằng identity đã được khôi phục và chỉ promote sau khi approval cùng deployment policy đạt yêu cầu. Việc khôi phục theo từng giai đoạn và giữ đầy đủ evidence giúp tổ chức chứng minh artifact mới được tạo từ nguồn và môi trường sạch đã xác minh, thay vì chỉ dựa vào một lần chạy pipeline thành công.
