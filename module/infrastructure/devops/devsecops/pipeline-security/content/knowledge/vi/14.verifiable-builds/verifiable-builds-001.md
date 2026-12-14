# Liên kết đầu vào mã nguồn với cấu hình, công cụ và kết quả dựng

Trong `DEVSECOPS_PIPELINE_SECURITY`, một artifact phát hành không chỉ được tạo từ mã nguồn. Kết quả build còn phụ thuộc vào cấu hình pipeline, script được gọi, dependency đã phân giải, compiler, builder image, tham số, biến môi trường và nền tảng thực thi. Nếu chỉ lưu commit SHA mà không ghi nhận các đầu vào còn lại, nhóm vận hành khó chứng minh artifact được tạo từ đúng cấu hình đã review và đúng công cụ đã phê duyệt.

Bản dựng có thể kiểm chứng (verifiable build) liên kết **đầu vào**, **quy trình thực thi** và **đầu ra** bằng các định danh bất biến cùng bằng chứng có thể xác minh. Mục tiêu là trả lời được: mã nào đã được build; cấu hình nào điều khiển build; dependency và toolchain nào đã được sử dụng; builder nào thực hiện; lần chạy nào tạo ra kết quả; và artifact digest nào tương ứng với toàn bộ thông tin đó.

Một commit được review không tự chứng minh artifact được tạo từ commit đó. Một workflow thành công cũng không chứng minh artifact không bị thay đổi sau build. Cần tạo provenance/attestation gắn với digest của artifact, xác minh chữ ký và policy ở bước publish/deploy, rồi bảo đảm các bước sau sử dụng đúng digest đã xác minh.

## 1. Mô hình đầu vào và đầu ra của một bản dựng

Một build có thể được mô hình hóa thành tập đầu vào, môi trường thực thi, các bước xử lý và tập đầu ra. Để có thể kiểm chứng, mỗi thành phần có ảnh hưởng tới kết quả cần được định danh hoặc mô tả đủ rõ để tái xác định.

| Nhóm | Ví dụ | Thông tin cần ghi nhận |
|---|---|---|
| Mã nguồn | Repository, commit, submodule, Git LFS object, source archive | URI repository, commit SHA, revision của submodule và digest nội dung được checkout. |
| Cấu hình build | Workflow YAML, reusable workflow, Makefile, Dockerfile, build script, pipeline template | Repository/path, commit hoặc digest của cấu hình, phiên bản template và tham số điều khiển. |
| Dependency | Package trực tiếp/bắc cầu, module, plugin, base image | Tên, phiên bản đã phân giải, nguồn tải và digest/checksum. |
| Công cụ | Compiler, linker, SDK, package manager, scanner, builder | Phiên bản, digest image/binary, nguồn phát hành và danh tính toolchain. |
| Môi trường | Hệ điều hành, kiến trúc CPU, runner image, container runtime, locale | Image digest, platform/architecture và thuộc tính môi trường có ảnh hưởng tới kết quả. |
| Tham số | Target, build mode, feature flag, compiler flag, biến cấu hình công khai | Giá trị không bí mật, nguồn cấp và cách tham số ảnh hưởng tới build. |
| Tài nguyên ngoài | API, dependency mirror, generated code service, schema hoặc dữ liệu build | URI, revision/digest và chính sách tin cậy của nguồn. |
| Thực thi | Builder identity, workflow/run ID, thời gian, job/step | Danh tính builder, invocation ID, thời điểm bắt đầu/kết thúc và trạng thái. |
| Đầu ra | Binary, package, container image, manifest, SBOM | Tên artifact, digest, định dạng, nền tảng và liên kết tới bằng chứng build. |

Không phải mọi thuộc tính của môi trường đều cần đưa vào provenance. Cần xác định những yếu tố có thể làm thay đổi kết quả hoặc ảnh hưởng quyết định bảo mật. Không ghi secret value, token, private key hoặc toàn bộ environment dump vào provenance; chỉ ghi tên/định danh của cấu hình không bí mật khi cần truy vết.

## 2. Liên kết mã nguồn với revision bất biến

Đầu vào mã nguồn phải được xác định bằng revision bất biến. Tên nhánh như `main`, `release` hoặc tag có thể thay đổi hoặc trỏ tới commit khác theo thời gian. Khi build bắt đầu, ghi nhận commit SHA thực tế được checkout và liên kết với repository URI.

Các điểm cần kiểm tra:

- Repository URI phải chỉ rõ nguồn được phép; tránh nhầm repository fork, mirror hoặc namespace giả mạo.
- Commit SHA phải là revision thực tế được build, không chỉ là tên branch/tag được yêu cầu.
- Với pull request, ghi cả head commit, base commit và merge candidate/tree thực tế nếu nền tảng tạo nội dung hợp nhất.
- Submodule phải được pin vào commit cụ thể; ghi URI và revision của từng submodule.
- Git LFS hoặc source archive phải được xác minh digest; commit pointer không thay thế xác minh nội dung object đã tải.
- Generated source, vendored code và file được tạo trước build cần có nguồn gốc và quy trình tạo rõ ràng.
- Checkout phải sạch và không chứa thay đổi ngoài commit đã ghi nhận; nếu có patch áp dụng trong build, ghi digest và nguồn của patch.

Với build từ merge queue hoặc merge commit, không mặc định rằng head SHA của pull request là source revision duy nhất. Artifact được tạo từ merge candidate nào phải được ghi đúng candidate đó. Nếu base branch thay đổi và candidate được tạo lại, build mới cần có invocation và provenance mới.

## 3. Liên kết cấu hình build với mã nguồn

Cấu hình build quyết định lệnh nào chạy, dependency nào được tải, biến nào được dùng, runner nào được chọn và gate nào có hiệu lực. Cấu hình này có thể nằm cùng repository với ứng dụng hoặc ở repository riêng.

Phạm vi cần ghi nhận có thể bao gồm:

- Workflow/pipeline definition và reusable workflow được gọi.
- Script build, test, package, signing và deploy được gọi trực tiếp hoặc gián tiếp.
- Dockerfile, build context, Makefile, task definition và compiler/build flags.
- Template dùng chung, plugin, action và policy-as-code có ảnh hưởng tới build.
- File cấu hình được đọc từ repository khác hoặc được tải từ dịch vụ ngoài.
- Các tham số runtime có thể thay đổi đường đi của build hoặc tập đầu vào.

Nếu workflow nằm trong repository riêng, provenance cần liên kết revision của cả repository ứng dụng và repository cấu hình. Chỉ ghi source commit của ứng dụng sẽ bỏ qua khả năng pipeline definition bị thay đổi độc lập. Với template/action bên ngoài, cần ghi commit SHA hoặc digest đã resolve thay vì chỉ ghi tên hoặc tag trôi nổi.

### Tham số bên ngoài và tham số nội bộ

Nên phân biệt tham số do người gọi hoặc sự kiện cung cấp với tham số nội bộ do builder tạo ra. Tham số bên ngoài có thể gồm target, build profile, release channel hoặc feature option. Tham số nội bộ có thể gồm đường dẫn workspace, ID job, cách builder tổ chức bước chạy hoặc thông tin nền tảng.

Ghi lại các tham số không bí mật có ảnh hưởng tới kết quả. Nếu một tham số chứa secret, không ghi giá trị; thay vào đó ghi tên tham số, secret identifier/version hoặc một định danh kiểm soát được mà không làm lộ bí mật. Cần xác minh tham số thực tế không bị thay đổi ngoài policy giữa lúc review và lúc thực thi.

## 4. Khóa và xác minh dependency được sử dụng

Dependency là một phần của đầu vào build dù không nằm trong source repository. Một manifest có khoảng phiên bản chưa đủ để xác định nội dung đã tải. Cần ghi kết quả phân giải thực tế và xác minh integrity của package.

Các nguyên tắc:

- Dùng lockfile hoặc cơ chế pinning tương ứng với package manager.
- Chạy chế độ locked/frozen để build không âm thầm cập nhật dependency.
- Ghi dependency trực tiếp và bắc cầu cùng phiên bản, registry/URI và digest khi có.
- Xác minh checksum, chữ ký hoặc metadata integrity theo policy của hệ sinh thái.
- Ghi nhận base image, action, plugin và reusable workflow theo digest/commit bất biến.
- Kiểm tra dependency tải động hoặc được tạo trong build; không bỏ qua vì chúng không xuất hiện trong manifest ban đầu.
- Tạo SBOM cho artifact/image khi phù hợp và liên kết SBOM với digest đầu ra.

Provenance nên mô tả dependency đã resolve chứ không chỉ ghi nội dung manifest. Nếu package manager tải package khác với lockfile hoặc dùng registry ngoài policy, build phải thất bại hoặc yêu cầu ngoại lệ được phê duyệt. Artifact không thể được coi là có thể kiểm chứng nếu một phần đầu vào quan trọng không được định danh.

## 5. Xác định toolchain và builder

Toolchain có thể làm thay đổi kết quả ngay cả khi source và dependency không đổi. Compiler version, linker, SDK, build plugin, container runtime, OS libraries, architecture và builder image đều có thể ảnh hưởng tới artifact.

Thông tin nên ghi nhận:

- Builder identity: dịch vụ hoặc workload thực sự điều phối và thực hiện build.
- Builder image digest hoặc image/version được phê duyệt.
- Compiler, linker, SDK và build tool version/digest.
- Hệ điều hành, kiến trúc, runtime và các thuộc tính môi trường quan trọng.
- Phiên bản action/plugin/reusable workflow được dùng.
- Cấu hình build và policy version tại thời điểm thực thi.
- Invocation ID, workflow/run ID, job ID và thời điểm thực hiện.

Không nên coi hostname runner hoặc tên pool là builder identity đủ mạnh. Hostname có thể tái sử dụng và không chứng minh image hoặc cấu hình của máy. Builder identity cần được xác thực và quản lý bởi nền tảng build hoặc dịch vụ ký/attestation đáng tin cậy.

### Builder phải nằm trong ranh giới tin cậy

Nếu job build có thể tự tạo một file provenance bất kỳ rồi tự ký bằng secret có sẵn, bằng chứng đó có thể bị làm giả khi mã trong job bị xâm nhập. Nên để builder service hoặc thành phần attestation được bảo vệ độc lập ghi nhận invocation và tạo provenance sau khi xác định đầu vào/đầu ra. Khóa ký không nên được trao cho mã build không tin cậy. Khi dùng workload identity, trust policy phải ràng buộc đúng repository, workflow, ref, builder và môi trường.

Một attestation có chữ ký hợp lệ chỉ chứng minh rằng signer đã ký nội dung đó. Nó không tự chứng minh builder không bị xâm nhập hoặc các claim trong provenance là đúng. Cần đánh giá danh tính signer, cách builder ghi nhận dữ liệu, mức cô lập và policy tin cậy.

## 6. Ghi nhận đầu ra bằng digest bất biến

Sau khi build hoàn tất và artifact đã ở trạng thái cuối cùng, tính digest của từng đầu ra cần phát hành. Digest phải được tính trên đúng byte sẽ được scan, ký, publish và deploy.

Các yêu cầu:

- Xác định rõ artifact name, loại, platform/architecture và digest.
- Dùng SHA-256 hoặc thuật toán được policy chấp nhận; lưu thuật toán cùng giá trị digest.
- Nếu có nhiều file/package, ghi digest cho từng artifact hoặc một manifest có digest của từng thành phần.
- SBOM và provenance cần tham chiếu đúng subject/artifact digest.
- Không chỉnh sửa, đóng gói lại hoặc ký lại theo cách làm thay đổi nội dung mà vẫn giữ provenance cũ.
- Nếu artifact được transform, strip, compress, sign hoặc repackage sau build, ghi nhận bước transform và tạo bằng chứng cho đầu ra mới.
- Publish/deploy theo digest đã xác minh; tag chỉ là nhãn tham chiếu.

Digest tạo liên kết nội dung giữa các bước. Nếu job scan kiểm tra digest A nhưng job deploy tải tag đã di chuyển sang digest B, kết quả scan không còn áp dụng cho artifact được triển khai. Hãy truyền digest đã xác minh qua metadata hoặc artifact reference được bảo vệ, không truyền một tag có thể thay đổi.

## 7. Provenance và attestation

Provenance là mô tả có cấu trúc về nguồn gốc và quy trình tạo artifact. Attestation là một tuyên bố được đóng gói theo định dạng có thể xác minh, thường được ký hoặc gắn với danh tính builder. Một định dạng phổ biến là in-toto Statement kết hợp predicate SLSA Provenance; các hệ sinh thái có thể sử dụng định dạng khác nhưng vẫn cần thể hiện subject, builder, build definition, materials và thông tin lần chạy.

Một provenance hữu ích thường cho biết:

- **Subject:** artifact đầu ra được định danh bằng digest.
- **Build type:** loại quy trình/build definition đã được sử dụng.
- **External parameters:** tham số do người gọi/sự kiện cung cấp có ảnh hưởng tới build.
- **Internal parameters:** thông tin cấu hình nội bộ cần thiết để hiểu build.
- **Resolved dependencies/materials:** source revision, workflow/config, dependency, toolchain hoặc tài nguyên đầu vào đã được resolve.
- **Builder:** danh tính và phiên bản của builder được tin cậy.
- **Invocation metadata:** ID lần chạy, thời gian bắt đầu/kết thúc và thông tin thực thi cần thiết.

Ví dụ JSON dưới đây là minh họa rút gọn về mối liên kết giữa artifact và build. Tên miền, digest và ID đều là giá trị mẫu; triển khai thực tế phải tuân theo schema và phiên bản predicate được công bố.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/service",
      "digest": {
        "sha256": "<artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://build.example.invalid/types/container-v1",
      "externalParameters": {
        "source": {
          "uri": "git+https://example.invalid/team/service",
          "digest": {
            "gitCommit": "<source-commit>"
          }
        },
        "target": "linux-amd64"
      },
      "internalParameters": {
        "pipelineConfigDigest": "sha256:<config-digest>"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/team/pipeline-config",
          "digest": {
            "gitCommit": "<config-commit>"
          }
        },
        {
          "uri": "pkg:oci/builder@1.4.2",
          "digest": {
            "sha256": "<builder-image-digest>"
          }
        },
        {
          "uri": "pkg:generic/library@3.2.0",
          "digest": {
            "sha256": "<dependency-digest>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://build.example.invalid/builders/protected-ci"
      },
      "metadata": {
        "invocationId": "run-<id>",
        "startedOn": "2026-12-14T10:00:00Z",
        "finishedOn": "2026-12-14T10:04:30Z"
      }
    }
  }
}
```

Đây là ví dụ khái niệm để minh họa các mối liên kết, không phải mẫu đầy đủ cho mọi hệ thống. Khi triển khai, phải dùng schema chính thức, kiểm tra kiểu dữ liệu và yêu cầu bắt buộc của predicate. Không tự đặt trường rồi giả định verifier sẽ hiểu hoặc thực thi chúng.

## 8. Ai tạo provenance và khi nào?

Provenance nên được tạo bởi builder hoặc thành phần attestation có thể xác minh nguồn dữ liệu. Nếu chính script do pull request kiểm soát tạo provenance, script có thể ghi source commit giả, bỏ dependency hoặc khai báo builder không đúng.

Một quy trình đáng tin cậy có thể gồm:

1. Orchestrator xác định repository, event, ref, commit và merge candidate từ nguồn có thẩm quyền.
2. Builder kiểm tra cấu hình workflow và ghi nhận revision của build definition cùng các thành phần được gọi.
3. Dependency resolver/build system ghi nhận các dependency đã thực sự tải và sử dụng.
4. Builder thực thi trong môi trường đã định danh, lưu invocation ID và trạng thái.
5. Sau khi artifact hoàn tất, thành phần tin cậy tính digest và liên kết digest với invocation.
6. Attestation service tạo provenance từ dữ liệu được ghi nhận, ký bằng danh tính builder được quản lý.
7. Artifact và attestation được lưu ở nơi có thể truy xuất, với quyền sửa/xóa hạn chế.

Không để job build tự truy cập private key ký provenance hoặc tự quyết định builder identity. Nếu hệ thống dùng keyless signing, identity provider và trust policy vẫn phải bảo đảm chỉ builder/workflow được phê duyệt mới có thể nhận danh tính signer.

## 9. Xác minh provenance trước publish và deploy

Provenance chỉ hữu ích khi bước tiêu thụ artifact xác minh chữ ký và đánh giá policy. Không chỉ kiểm tra rằng file attestation tồn tại.

Verifier cần kiểm tra:

- Chữ ký hợp lệ và signer/issuer thuộc danh sách được tin cậy.
- Subject digest trong attestation khớp chính xác artifact đang được xử lý.
- Builder identity là builder được phê duyệt cho loại artifact đó.
- Source repository và commit nằm trong phạm vi cho phép.
- Workflow/build definition và revision cấu hình đúng với policy.
- Dependency/materials đáp ứng pinning, integrity, nguồn và policy bảo mật.
- Invocation ID, thời gian và trạng thái build hợp lệ; không dùng attestation cũ cho artifact khác.
- Artifact được scan và publish chính là subject digest đã xác minh.
- Các security gate và approval bắt buộc đã đạt trên đúng source/candidate/artifact.

### Policy ví dụ

```text
ALLOW publish only if:
    signature_is_valid(attestation)
    AND signer_identity == approved_builder_identity
    AND subject.digest == candidate_artifact.digest
    AND source.repository == approved_repository
    AND source.commit == approved_release_commit
    AND build_config.revision == approved_pipeline_revision
    AND builder.image_digest in approved_builder_images
    AND all_required_materials_are_pinned_and_verified
    AND required_security_gates == PASS
    AND release_approval_is_current
```

Đây là policy logic minh họa. Cú pháp và claim thực tế phụ thuộc verifier, attestation format và hệ thống CI. Các điều kiện phải được thực thi ở phía publish/deploy hoặc policy service độc lập; không chỉ nằm trong script mà job có thể sửa.

## 10. Phân biệt provenance, reproducible build và build verification

Ba khái niệm hỗ trợ nhau nhưng trả lời các câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Bằng chứng điển hình | Giới hạn |
|---|---|---|---|
| Provenance | Artifact được tạo từ đầu vào và builder nào? | Attestation có chữ ký, subject digest, materials và invocation metadata | Phụ thuộc độ tin cậy của builder và dữ liệu provenance. |
| Reproducible build | Có thể tạo lại artifact tương đương từ cùng đầu vào không? | Hai hoặc nhiều build độc lập cho digest giống nhau theo quy trình xác định | Không tự chứng minh source hoặc builder ban đầu là đáng tin. |
| Build verification | Artifact có đáp ứng policy về source, config, toolchain, test và security không? | Chữ ký/provenance đã xác minh, policy result, test/scan evidence và digest | Chỉ mạnh bằng policy, verifier và bằng chứng được kiểm tra. |

Reproducibility là một kiểm soát mạnh khi có thể đạt được, nhưng không phải mọi hệ thống đều tạo artifact bit-for-bit giống nhau do timestamp, random seed, filesystem order hoặc môi trường. Có thể chuẩn hóa các yếu tố này hoặc dùng kiểm tra tương đương theo policy. Dù build có tái lập, vẫn cần xác minh nguồn, dependency và builder.

## 11. Giảm đầu vào không khai báo và build không xác định

Một build khó kiểm chứng nếu script tự tải thêm công cụ, đọc file ngoài workspace, dùng package mới nhất hoặc truy cập dữ liệu thay đổi theo thời gian mà không ghi nhận. Những đầu vào ẩn làm giảm khả năng tái lập và tạo đường đưa mã ngoài review vào artifact.

Các biện pháp:

- Dùng lockfile và pinning cho dependency; ghi digest của artifact được tải.
- Giới hạn network egress trong build; dùng mirror/registry được quản lý.
- Không tải script và pipe trực tiếp vào shell mà không xác minh chữ ký/digest.
- Ghi nhận generated source, schema, code generator và dữ liệu đầu vào có ảnh hưởng tới kết quả.
- Xác định build context chính xác; loại secret, file tạm và dữ liệu không cần khỏi context.
- Chuẩn hóa timestamp, locale, timezone, timezone database, architecture và build flags khi cần tái lập.
- Ghi lại feature flag và tham số build không bí mật.
- Tránh đọc file từ host hoặc thư mục dùng chung không nằm trong source snapshot đã định danh.
- Ghi nhận network dependency hoặc từ chối kết nối ngoài danh sách được phê duyệt.

Nếu không thể loại bỏ một đầu vào động, ghi rõ URI/revision/digest hoặc metadata đủ để xác định nó. Không được tuyên bố build có thể tái lập khi đầu vào quan trọng vẫn chưa được khóa hoặc truy vết.

## 12. Bảo vệ ranh giới giữa build và publish

Build job thường cần thực thi mã nguồn và dependency, vì vậy có thể có mức tin cậy thấp hơn job publish. Không trao quyền ghi registry chính thức, ký release hoặc deploy production cho job build chỉ để thuận tiện.

Luồng khuyến nghị:

1. Build job chạy trong runner cách ly, nhận source/config đã xác định và tạo artifact ứng viên.
2. Builder tạo provenance gắn với artifact digest; job verify không có credential publish.
3. Verification job chỉ đọc artifact/attestation, xác minh chữ ký, source, config, materials và security gates.
4. Publish job riêng nhận credential ngắn hạn sau khi policy đạt, rồi đẩy đúng digest đã xác minh.
5. Deploy job nhận artifact theo digest và danh tính theo môi trường sau phê duyệt.

Không build lại source ở job publish nếu mục tiêu là phát hành chính artifact đã kiểm tra. Nếu phải transform hoặc repackage, tạo digest và provenance mới cho đầu ra mới, sau đó chạy lại các gate cần thiết. Mọi thay đổi nội dung đều làm mất hiệu lực bằng chứng gắn với digest cũ.

## 13. Ví dụ luồng build có thể kiểm chứng

Ví dụ dưới đây mô tả một pipeline khái niệm. Tên trường không phải cú pháp của nhà cung cấp cụ thể.

```yaml
jobs:
  build:
    runner: isolated-build-runner
    permissions:
      source: read
      candidate_artifact: write
      release_registry: none
      production: none
    inputs:
      source_commit: immutable_commit_sha
      pipeline_config_revision: immutable_config_revision
      dependencies: locked_and_verified
      builder_image: approved_digest
    steps:
      - checkout_exact_source_revision
      - verify_lockfiles_and_materials
      - build_with_recorded_parameters
      - calculate_artifact_digest
      - store_candidate_by_digest

  attest_and_verify:
    needs: [build]
    identity: trusted_attestation_service
    permissions:
      candidate_artifact: read
      provenance: create_for_verified_invocation
      release_registry: none
    steps:
      - verify_builder_invocation
      - create_signed_provenance_for_artifact_digest
      - verify_source_config_materials_and_policy

  publish:
    needs: [attest_and_verify]
    condition: provenance_and_security_policy_pass
    identity: short_lived_publish_identity
    permissions:
      release_registry: write_designated_artifact
    input: verified_artifact_digest
    steps:
      - publish_existing_artifact_by_digest
```

Trong thực tế, builder và attestation service có thể được tích hợp trong cùng nền tảng. Điều quan trọng là job chạy mã không thể tự giả mạo danh tính builder hoặc lấy khóa ký để tạo bằng chứng tùy ý. Quyền ghi release chỉ được cấp cho job publish riêng sau khi verifier xác nhận đúng digest và policy.

## 14. Xử lý thay đổi đầu vào và build lại

Bất kỳ thay đổi nào ở đầu vào có thể làm thay đổi artifact hoặc tính hợp lệ của provenance. Cần xác định khi nào phải chạy lại build và khi nào cần tạo attestation mới.

| Thay đổi | Hành động cần thực hiện |
|---|---|
| Source commit thay đổi | Tạo invocation/build mới; provenance phải tham chiếu commit mới. |
| Merge candidate/base thay đổi | Build lại candidate thực tế; không dùng provenance của head cũ cho merge tree mới. |
| Workflow/build script/template thay đổi | Xác định revision cấu hình mới; review và tạo provenance mới. |
| Dependency/lockfile thay đổi | Resolve, xác minh và ghi materials mới; build lại và chạy lại gate liên quan. |
| Builder image/toolchain thay đổi | Đánh giá image/tool mới; ghi digest/version và tạo provenance mới. |
| Build parameter/feature flag thay đổi | Xác định ảnh hưởng, ghi tham số mới và build lại nếu ảnh hưởng output. |
| Artifact được transform/repackage | Tính digest mới và tạo attestation cho đầu ra sau transform. |
| Artifact bị copy sang registry khác | Xác minh nội dung digest không đổi; giữ liên kết với provenance ban đầu. |

Không sửa provenance cũ để thay source/config/materials sau khi build. Provenance là bản ghi của một invocation cụ thể; khi đầu vào hoặc đầu ra thay đổi, tạo bằng chứng mới. Nếu artifact được copy mà digest không đổi, có thể giữ provenance ban đầu và ghi thêm metadata phân phối/copy theo policy.

## 15. Kiểm thử và xác minh bản dựng

Một quy trình verifiable build cần kiểm thử cả trường hợp đúng và trường hợp bị thao túng. Các bài kiểm tra nên bao gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| Source commit khớp release candidate | Provenance ghi đúng repository và commit. |
| Workflow config lấy từ revision không được phê duyệt | Policy từ chối publish. |
| Dependency không khớp lockfile/digest | Build thất bại trước khi thực thi package. |
| Builder image digest ngoài allowlist | Verification từ chối artifact. |
| Attestation chữ ký sai hoặc signer không tin cậy | Không publish/deploy. |
| Subject digest không khớp artifact đang kiểm tra | Từ chối bằng chứng và chặn hành động. |
| Provenance thiếu materials quan trọng | Trạng thái không đầy đủ; chặn theo policy. |
| Build job tự tạo provenance giả | Verifier không chấp nhận vì signer/builder identity không hợp lệ. |
| Artifact bị thay đổi sau khi scan | Digest mismatch; phải xác minh và scan lại. |
| Tag registry bị di chuyển sau xác minh | Deploy theo digest đã phê duyệt, không theo tag mới. |
| Build được lặp lại với cùng đầu vào | So sánh digest hoặc kết quả reproducibility theo khả năng của dự án. |
| Secret value xuất hiện trong provenance | Kiểm tra thất bại; loại bỏ dữ liệu và xử lý credential nếu bị lộ. |

Nên có kiểm thử định kỳ cho verifier, trust root, key rotation, builder identity và policy version. Một attestation hợp lệ về chữ ký nhưng sai source/config cần bị từ chối bởi policy nội dung.

## 16. Điều tra khi provenance không khớp

Nếu source, config, dependency, builder hoặc artifact digest không khớp, dừng publish/deploy và điều tra. Không tự sửa metadata để khớp với artifact hiện có.

Quy trình xử lý:

1. Ghi artifact digest, attestation reference, signer identity, repository, commit, workflow và invocation ID.
2. Xác minh chữ ký, trust root, builder identity và thời điểm tạo bằng nguồn độc lập.
3. So sánh source/config revision, lockfile, dependency digest, builder image và tham số với release candidate đã phê duyệt.
4. Kiểm tra runner/job có thay đổi ngoài baseline, tải input động hoặc truy cập network ngoài policy không.
5. Xác định artifact nào đã được scan, publish hoặc deploy bằng digest không khớp.
6. Thu hồi credential có nguy cơ; kiểm tra signing/publish identity và audit registry/production.
7. Cô lập runner/builder nếu có dấu hiệu bị xâm nhập; tái tạo từ image đã xác minh.
8. Build lại từ đầu vào được kiểm soát, tạo provenance mới và chạy lại security gate.
9. Lưu nguyên nhân, phạm vi ảnh hưởng và bằng chứng khắc phục.

Nếu builder identity hoặc signing key bị nghi ngờ, cần xem xét mọi attestation được tạo trong khoảng thời gian ảnh hưởng. Không chỉ thu hồi khóa mà bỏ qua artifact đã được ký trước đó; cần đánh giá lại tính tin cậy và trạng thái phát hành của chúng.

## 17. Bằng chứng cần lưu để kiểm toán

| Bằng chứng | Trường cần có | Mục đích |
|---|---|---|
| Source snapshot | Repository URI, commit SHA, merge candidate, submodule/LFS revision | Xác định chính xác mã nguồn được build. |
| Build definition | Workflow/config repository, revision/digest, script/template/action reference | Xác định quy trình điều khiển build. |
| Materials | Dependency name/version/source/digest, base image và toolchain | Xác định đầu vào ngoài source. |
| Invocation | Builder identity, run/job ID, thời gian, target và tham số không bí mật | Truy vết lần thực thi. |
| Output | Artifact name/type/platform và digest | Xác định nội dung được phát hành. |
| Provenance/attestation | Predicate type/version, signer, signature, subject và materials | Chứng minh liên kết source–builder–artifact theo policy. |
| Verification decision | Policy version, signer/builder allowlist, gate result và lý do allow/deny | Chứng minh điều kiện publish/deploy đã được kiểm tra. |
| Release/deploy | Artifact digest, registry reference, environment, actor/identity và thời điểm | Nối bằng chứng build với hành động thực tế. |

Lưu bằng chứng ở hệ thống có quyền truy cập hạn chế và chống sửa/xóa bởi job build. Giữ liên kết giữa provenance, SBOM, security scan, artifact registry và deployment audit. Không lưu secret value, bearer token hoặc private key trong metadata. Thời hạn lưu cần đáp ứng nhu cầu điều tra và yêu cầu kiểm toán của tổ chức.

## 18. Checklist triển khai

- [ ] Source repository, commit SHA, merge candidate, submodule và LFS object được xác định chính xác.
- [ ] Workflow, reusable workflow, build script, Dockerfile và template được ghi revision/digest.
- [ ] Dependency được khóa và xác minh; materials thực tế được ghi nhận trong provenance.
- [ ] Builder image, compiler, SDK, plugin và toolchain có phiên bản/digest được phê duyệt.
- [ ] Tham số và môi trường có ảnh hưởng tới kết quả được ghi nhận; secret value không xuất hiện trong provenance.
- [ ] Checkout/build context sạch; đầu vào động, generated source và network dependency được truy vết.
- [ ] Builder identity được xác thực; job chạy mã không thể tự lấy khóa ký hoặc giả mạo attestation.
- [ ] Artifact digest được tính sau khi nội dung hoàn tất và gắn với đúng invocation.
- [ ] Provenance/attestation dùng schema được hỗ trợ, có chữ ký và subject digest chính xác.
- [ ] Verifier kiểm tra signer, issuer, source, config, builder, materials, invocation và security policy.
- [ ] Publish/deploy sử dụng đúng digest đã xác minh; không build lại hoặc lấy tag có thể thay đổi.
- [ ] Mọi thay đổi source/config/dependency/toolchain/parameter/transform tạo bằng chứng build mới khi cần.
- [ ] Kiểm thử âm tính chứng minh provenance sai, thiếu hoặc không khớp sẽ bị từ chối.
- [ ] Audit nối được source, build definition, materials, builder, artifact, policy và deployment.
- [ ] Có quy trình xử lý mismatch, thu hồi credential và đánh giá artifact khi builder/signing identity bị nghi ngờ.

Liên kết đầu vào mã nguồn với cấu hình, công cụ và kết quả dựng giúp xác định artifact được tạo như thế nào và từ những gì. Khi builder ghi nhận materials thực tế, tạo provenance có chữ ký gắn với digest, và bước phát hành xác minh bằng chứng theo policy độc lập, pipeline có thể chứng minh mối liên hệ giữa source đã review và artifact được triển khai thay vì chỉ dựa vào trạng thái xanh của một lần chạy CI.
