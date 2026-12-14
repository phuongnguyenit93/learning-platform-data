# Ghi lại nguồn đầu vào và danh tính hệ thống dựng

Trong module **DEVSECOPS_PIPELINE_SECURITY**, artifact chỉ có thể được kiểm chứng khi tổ chức biết nó được tạo từ những đầu vào nào và hệ thống nào đã thực hiện quá trình build. Một commit SHA đơn lẻ không mô tả toàn bộ bản dựng: dependency, submodule, base image, compiler, plugin, workflow, script tải dữ liệu và tham số build đều có thể ảnh hưởng đến kết quả. Tương tự, tên người bấm nút chạy pipeline không xác định đầy đủ hệ thống thực thi, quyền đã dùng hoặc builder thực sự tạo artifact.

Bằng chứng provenance cần liên kết artifact với **nguồn đầu vào đã giải quyết thực tế** và **danh tính builder đã xác minh**. Thông tin này giúp điều tra khi phát hiện dependency độc hại, xác định các artifact bị ảnh hưởng bởi một runner hoặc toolchain bị xâm nhập, kiểm tra policy trước khi publish/deploy và hỗ trợ tái tạo bản dựng. Dữ liệu phải được thu thập từ hệ thống thực thi và các nguồn có thẩm quyền; một file metadata do chính mã build tự khai báo không đủ để chứng minh nguồn gốc.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Liệt kê các nhóm đầu vào ảnh hưởng đến artifact và phân biệt đầu vào khai báo với đầu vào thực tế đã được giải quyết.
- Ghi nhận source repository, revision, dependency, toolchain, build definition, image và dữ liệu ngoài.
- Xác định builder identity, workload identity, runner và workflow context một cách riêng biệt.
- Thiết kế provenance gắn với digest artifact và có thể xác minh chữ ký/danh tính phát hành.
- Tránh ghi secret hoặc dữ liệu nhạy cảm vào provenance, log và build manifest.
- Tích hợp thu thập materials và builder identity vào pipeline, sau đó áp dụng policy để từ chối bằng chứng thiếu hoặc không khớp.
- Lưu bằng chứng có thể truy vấn, kiểm toán và liên kết với các lần publish/deploy.

## 1. Vì sao phải ghi nguồn đầu vào và builder identity?

Khi có sự cố, câu hỏi đầu tiên thường là artifact nào bị ảnh hưởng. Để trả lời, cần biết artifact đó được tạo từ source nào, dependency nào, toolchain nào, workflow nào và builder nào. Nếu chỉ lưu tên release hoặc số phiên bản, tổ chức có thể không phân biệt được hai artifact cùng tên nhưng được build từ đầu vào khác nhau.

Ghi nguồn đầu vào và builder identity phục vụ các mục tiêu:

- **Truy nguyên:** liên kết digest artifact với repository, commit, dependency và lần chạy cụ thể.
- **Đánh giá tác động:** tìm tất cả artifact dùng một package, base image, compiler hoặc action bị phát hiện có vấn đề.
- **Xác minh nguồn:** kiểm tra artifact được build từ repository và workflow được phê duyệt.
- **Kiểm soát quyền:** xác định workload nào đã nhận credential hoặc thực hiện build, publish, ký và deploy.
- **Điều tra:** phân biệt sự cố ở source, dependency, runner, toolchain hay control plane.
- **Tái tạo:** cung cấp manifest đầu vào và thông tin môi trường để chạy lại build.
- **Kiểm toán:** chứng minh một artifact cụ thể đi qua builder và policy nào trước khi phát hành.

Provenance không thay thế review mã, quét lỗ hổng hay xác minh chữ ký của dependency. Nó cung cấp bằng chứng về mối liên hệ giữa đầu vào, builder và đầu ra để các kiểm soát khác có dữ liệu đáng tin cậy hơn.

## 2. Phân biệt các khái niệm liên quan

Các trường dữ liệu thường được gộp chung nhưng có mục đích khác nhau:

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| Source identity | Định danh mã nguồn và revision | Repository ID, commit SHA, tag, submodule commit. |
| Materials / resolved dependencies | Các đầu vào được dùng hoặc được giải quyết trong build | Package và digest, base image digest, compiler image, action commit. |
| Build definition | Quy tắc mô tả cách tạo artifact | Workflow file, reusable workflow, build script, build type và tham số. |
| Builder identity | Danh tính hệ thống chịu trách nhiệm thực hiện build | Dịch vụ CI hoặc builder workload được tổ chức tin cậy. |
| Runner identity | Danh tính môi trường/worker thực thi một job | VM ID, runner ID, Kubernetes pod/service account hoặc image digest. |
| Workflow actor | Người hoặc ứng dụng kích hoạt sự kiện | Tài khoản tạo pull request hoặc người bấm nút release. |
| Invocation identity | Định danh lần chạy cụ thể | Workflow run ID, job ID hoặc invocation URI. |
| Artifact identity | Định danh nội dung đầu ra | Tên artifact cùng SHA-256 digest hoặc OCI digest. |

Builder identity không đồng nghĩa với actor. Người dùng có thể khởi tạo workflow nhưng builder service mới là hệ thống thực hiện build. Runner cũng không nhất thiết là builder identity: runner là môi trường thực thi; builder identity mô tả hệ thống/quy trình được tin cậy chịu trách nhiệm tạo bằng chứng. Cần ghi nhận các định danh này riêng để tránh suy luận sai về nguồn gốc.

## 3. Lập danh mục đầy đủ các nhóm đầu vào

Một build thường sử dụng nhiều đầu vào ngoài source chính. Danh mục cần bao gồm mọi thành phần có thể ảnh hưởng đến artifact hoặc quyết định build.

| Nhóm đầu vào | Ví dụ cần ghi nhận | Nguồn thu thập phù hợp |
|---|---|---|
| Source chính | Repository, commit SHA, ref, tag, source archive digest | SCM API, checkout metadata và build service. |
| Submodule và source phụ | Submodule commit, Git LFS object, generated source, vendored code | Git metadata, lockfile và công cụ checkout. |
| Dependency | Package name, ecosystem, version, registry, digest | Package manager, lockfile, proxy/mirror và dependency scanner. |
| Toolchain | Compiler, linker, SDK, runtime, package manager, build plugin | Build image manifest, version query và image digest. |
| Base image | OS image, container base, builder image | OCI manifest, registry metadata và digest. |
| Build definition | Workflow, reusable workflow, action, script, template và tham số | SCM revision, CI control plane và workflow execution record. |
| Dữ liệu ngoài | Schema, API response snapshot, codegen input, fixture và file tải về | Fetch log, URI, version, digest và nguồn upstream. |
| Cache | Cache key, nguồn tạo, materials được khôi phục | Cache service metadata và job/run identity. |
| Cấu hình môi trường | OS, kiến trúc, locale, timezone, biến ảnh hưởng build | Runner image, job configuration và build environment record. |
| Công cụ bảo mật | Scanner, signer, attestation generator và policy bundle | Tool image/version, policy repository và service identity. |

Không phải mọi trường đều cần được đưa vào một provenance record theo cùng mức chi tiết. Hãy ưu tiên những đầu vào thực sự ảnh hưởng artifact, đồng thời lưu manifest chi tiết hơn trong hệ thống build để có thể truy vấn khi cần. Nếu một đầu vào không xác định được, ghi nhận là unknown hoặc incomplete; không tự giả định nó không ảnh hưởng.

## 4. Phân biệt đầu vào khai báo và đầu vào thực tế

Manifest hoặc workflow mô tả điều pipeline dự định sử dụng. Nhưng môi trường thực thi có thể resolve một phiên bản khác, tải thêm binary, theo redirect tới host khác hoặc lấy dữ liệu từ cache không được khai báo. Vì vậy, cần phân biệt ba lớp:

- **Declared inputs:** những gì source, lockfile, workflow hoặc cấu hình yêu cầu.
- **Observed inputs:** những gì package manager, runner, builder và network thực tế đã tải hoặc sử dụng.
- **Verified inputs:** những đầu vào đã được đối chiếu với nguồn, digest, chữ ký hoặc policy được chấp nhận.

Ví dụ, lockfile khai báo package `library-x` ở phiên bản `2.4.1`. Build thực tế có thể tải package từ registry mirror nội bộ; provenance cần ghi phiên bản và digest thực tế, đồng thời lưu upstream/reference của mirror nếu có. Nếu một script tải thêm `compiler-helper` từ URL trực tiếp, đầu vào này cũng phải được ghi nhận thay vì chỉ liệt kê dependency trong lockfile.

### Cách đối chiếu

1. Thu thập manifest và lockfile từ đúng commit.
2. Thu thập log resolution hoặc metadata từ package manager/proxy.
3. So sánh phiên bản và digest được yêu cầu với bytes thực tế đã dùng.
4. Ghi nhận redirect, mirror, cache hit/miss và nguồn tải nếu chúng ảnh hưởng nguồn gốc.
5. Thu thập image digest và version thực tế của toolchain.
6. Ghi nhận các file/dữ liệu được tạo hoặc tải thêm trong build.
7. Phân loại sai lệch và từ chối promotion nếu đầu vào quan trọng không được giải thích.

Không tạo provenance chỉ từ nội dung YAML do repository cung cấp. Dữ liệu thực tế cần đến từ CI control plane, builder, package manager, registry, image runtime hoặc hệ thống giám sát có thẩm quyền.

## 5. Ghi nhận source repository và revision

Source identity cần đủ chính xác để xác định nội dung được build. Tên nhánh hoặc tag không phải định danh bất biến vì chúng có thể được di chuyển hoặc cập nhật.

Các trường nên ghi:

- Repository URL chuẩn và định danh repository ổn định nếu nền tảng cung cấp.
- Tổ chức/namespace sở hữu repository.
- Commit SHA đầy đủ được checkout.
- Ref hoặc tag kích hoạt workflow.
- Commit base/head nếu build từ pull request.
- Submodule commit và Git LFS object được sử dụng.
- Source archive digest nếu build từ archive thay vì checkout Git.
- Trạng thái review/branch protection hoặc release reference có liên quan.

Với pull request, ghi cả revision được kiểm tra và quan hệ với base branch. Không chỉ ghi tên pull request hoặc số PR. Với build release, ghi commit SHA thực tế được đóng gói và tag/release reference liên kết tới commit đó.

### Không dùng ref mutable làm source identity duy nhất

Các giá trị như `main`, `release`, `latest` hoặc tag có thể di chuyển. Chúng hữu ích để mô tả ngữ cảnh nhưng không đủ để xác định nội dung. Hãy lưu commit SHA hoặc digest của source archive và dùng nó trong policy xác minh.

Nếu tag được ký, lưu kết quả xác minh signer và commit đích. Chữ ký tag không thay thế việc ghi commit SHA; cần biết chính xác tag đã trỏ tới nội dung nào tại thời điểm build.

## 6. Ghi nhận dependency và materials

Materials là những đầu vào có liên quan tới việc tạo artifact. Với dependency, không chỉ ghi tên và version; cần ghi nguồn và digest để có thể phân biệt nội dung thực tế.

Với mỗi package hoặc module quan trọng, lưu:

- Package URL hoặc định danh chuẩn theo hệ sinh thái khi có.
- Version đã resolve.
- Registry/proxy/mirror và upstream được biết.
- Digest/checksum của package bytes.
- Chữ ký/provenance reference và kết quả xác minh nếu có.
- Quan hệ trực tiếp hay bắc cầu.
- Lockfile hoặc dependency graph đã tạo ra resolution.
- Trạng thái policy, advisory và ngoại lệ nếu có.

Với base image hoặc toolchain image, ghi OCI digest, registry, repository, platform/architecture và chữ ký/provenance theo policy. Với action/plugin, ghi repository, commit SHA hoặc package digest, version và permission được sử dụng.

### Dependency bắc cầu và package tải động

Dependency bắc cầu thường không xuất hiện trực tiếp trong file cấu hình chính. Dùng package manager để thu thập dependency graph đã resolve, sau đó liên kết từng node với version/digest. Nếu package có install script tải thêm binary, binary đó cũng là material cần ghi nhận.

Với dữ liệu tải động từ API hoặc URL, lưu URI nguồn, thời điểm, version/snapshot và digest nội dung. Không ghi credential hoặc query string chứa token. Nếu dữ liệu thay đổi theo thời gian và không thể snapshot, đánh dấu build có input động và ghi rõ giới hạn tái tạo.

## 7. Ghi nhận build definition và quy trình thực thi

Build definition mô tả cách đầu vào được biến đổi thành artifact. Nếu workflow hoặc script thay đổi, cùng source commit có thể tạo đầu ra khác.

Thông tin nên ghi:

- Đường dẫn workflow/pipeline file và commit chứa nó.
- Reusable workflow hoặc template được tham chiếu, kèm commit/digest bất biến.
- Action/plugin và phiên bản thực tế.
- Build script, Makefile, Dockerfile, build configuration và digest nếu được đóng gói riêng.
- Build type hoặc loại quy trình (ví dụ compile, package, container image build).
- Tham số bên ngoài ảnh hưởng kết quả, không bao gồm secret value.
- Các tham số nội bộ do builder/control plane áp dụng nếu có thể ghi nhận.
- Trigger type, ref, environment và approval context.

Workflow file có thể tham chiếu action bằng tag mutable hoặc tải script từ URL. Khi đó, chỉ lưu workflow commit là chưa đủ; cần ghi revision/digest của action, script và template đã được resolve thực tế.

### Workflow identity và builder identity

Workflow identity mô tả quy trình được chạy; builder identity mô tả hệ thống được tin cậy thực hiện build. Một workflow có thể chạy trên nhiều runner khác nhau, hoặc gọi một dịch vụ build từ xa. Cần lưu cả workflow reference lẫn builder identity để người tiêu thụ biết quy trình nào yêu cầu build và hệ thống nào tạo artifact.

Không cho phép mã trong pull request tự gán `builder.id` hoặc workflow identity bằng biến môi trường rồi coi đó là bằng chứng. Những giá trị này phải được tạo hoặc xác minh bởi control plane/builder đáng tin cậy.

## 8. Xác định builder identity

Builder identity là định danh của hệ thống hoặc workload chịu trách nhiệm thực hiện build và tạo provenance. Nó có thể là dịch vụ CI được quản lý, một build service chuyên dụng hoặc một builder workload có danh tính được liên kết với nền tảng.

Một builder identity đáng tin nên có:

- Định danh ổn định và có thể xác minh.
- Chủ sở hữu chịu trách nhiệm vận hành.
- Nguồn cấp danh tính và issuer rõ ràng.
- Ràng buộc repository, workflow, project hoặc tổ chức được phép sử dụng.
- Quyền tối thiểu để đọc materials và ghi artifact/provenance.
- Vòng đời credential và cơ chế thu hồi.
- Audit log cho invocation, quyền đã dùng và kết quả.
- Quy trình bảo vệ image, control plane, runner và build definition.

Không nên dùng một chuỗi tùy ý như `trusted-builder` làm danh tính nếu không có cơ chế xác minh nó. Người tiêu thụ cần biết danh tính đó đến từ issuer nào, chữ ký được xác minh ra sao và policy nào cho phép nó tạo artifact.

## 9. Phân biệt builder, runner, actor và signer

Một lần build có thể liên quan đến nhiều danh tính:

| Danh tính | Vai trò | Ví dụ |
|---|---|---|
| Actor/initiator | Khởi tạo sự kiện hoặc yêu cầu workflow | Người tạo PR, bot cập nhật dependency hoặc người bấm release. |
| Workflow identity | Quy trình CI được kích hoạt | Repository + workflow file + ref đã được xác minh. |
| Builder identity | Hệ thống chịu trách nhiệm thực thi quy trình build và tạo provenance | Managed CI builder hoặc build service identity. |
| Runner identity | Máy/VM/pod cụ thể chạy job | Ephemeral VM ID, runner group và image digest. |
| Source identity | Mã nguồn được checkout | Repository ID và commit SHA. |
| Signer identity | Danh tính ký artifact hoặc attestation | KMS/HSM key identity hoặc keyless certificate identity. |
| Publisher identity | Workload đưa artifact vào registry/release store | Package publisher role hoặc registry service account. |

Các danh tính này có thể trùng về mặt kỹ thuật trong một số nền tảng, nhưng không nên gộp về mặt khái niệm. Ví dụ, người khởi tạo build không nhất thiết là người ký artifact; runner VM không nhất thiết là builder authority; signer có thể là dịch vụ tách biệt chỉ ký digest sau khi policy đạt.

### Không nhầm người chạy workflow với người sở hữu artifact

Nếu một người bấm nút release, điều đó không chứng minh người đó trực tiếp tạo artifact. Artifact được tạo bởi builder identity, có source/materials và invocation cụ thể. Audit cần giữ cả actor và builder để truy nguyên yêu cầu cũng như thực thi.

## 10. Xác minh danh tính builder qua workload identity

Workload identity/OIDC có thể cung cấp credential ngắn hạn để builder chứng minh danh tính với dịch vụ provenance, registry hoặc cloud. Trust policy nên giới hạn issuer, audience, subject, repository, workflow và environment cần thiết.

Các điểm kiểm tra:

- Issuer phải là identity provider đã được tin cậy.
- Audience phải dành cho dịch vụ nhận token.
- Subject hoặc claims phải xác định đúng repository/workflow/ref/environment.
- Token phải còn hiệu lực và chữ ký được xác minh theo metadata của issuer.
- Role được nhận chỉ có quyền cần thiết cho build hoặc tạo provenance.
- Token không được truyền cho job PR/fork không đáng tin cậy nếu role có quyền nhạy cảm.
- Builder không được dùng cùng role với production runtime hoặc deploy nếu không có lý do rõ ràng.

Một token OIDC hợp lệ chỉ chứng minh workload đáp ứng điều kiện identity của issuer. Dịch vụ đích vẫn phải ánh xạ nó vào role có quyền tối thiểu. Không chấp nhận claim do script tự tạo hoặc biến môi trường không được nền tảng xác thực.

### Ràng buộc builder identity theo repository và workflow

Không chỉ kiểm tra tổ chức sở hữu repository. Một tổ chức có thể có repository thử nghiệm, fork, dự án lưu trữ mã không tin cậy và workflow phát hành production. Role tạo provenance cho release cần ràng buộc repository và workflow cụ thể, ref được bảo vệ và builder service được phê duyệt.

Nếu dùng reusable workflow, ghi cả workflow caller và reusable workflow revision. Pin reusable workflow theo commit SHA hoặc cơ chế bất biến tương đương để một thay đổi upstream không âm thầm thay đổi quy trình được tin cậy.

## 11. Ví dụ provenance gắn artifact với materials và builder

Đoạn JSON sau minh họa cấu trúc theo hướng in-toto Statement và SLSA Provenance v1. Đây là ví dụ rút gọn để giải thích các trường quan trọng; schema thực tế phải tuân theo phiên bản chuẩn và công cụ attestation được tổ chức sử dụng.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "service-api.tar.gz",
      "digest": {
        "sha256": "<ARTIFACT_SHA256>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build-types/containerized-release/v1",
      "externalParameters": {
        "repository": "https://example.internal/org/service-api",
        "commit": "<FULL_COMMIT_SHA>",
        "workflow": ".github/workflows/release.yml"
      },
      "resolvedDependencies": [
        {
          "uri": "pkg:npm/example-library@4.2.1",
          "digest": {
            "sha256": "<DEPENDENCY_SHA256>"
          }
        },
        {
          "uri": "oci://registry.example.internal/build/toolchain",
          "digest": {
            "sha256": "<TOOLCHAIN_DIGEST>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/builders/release-v3"
      },
      "metadata": {
        "invocationId": "https://ci.example.internal/runs/<RUN_ID>"
      }
    }
  }
}
```

Các giá trị giữ chỗ phải được thay bằng định danh và digest thực tế. `builder.id` phải trỏ tới builder identity được người tiêu thụ tin cậy theo policy; không phải một nhãn tự khai báo trong script. `subject.digest` phải khớp chính xác artifact được publish/deploy. `resolvedDependencies` cần phản ánh materials thực tế đã được giải quyết, không chỉ danh sách dependency dự kiến trong manifest.

Provenance đầy đủ theo schema được chọn có thể chứa thêm invocation metadata, thời gian bắt đầu/kết thúc, byproducts và thông tin khác. Không tự thêm trường tùy ý rồi giả định verifier sẽ hiểu; sử dụng thư viện và phiên bản schema được hỗ trợ.

## 12. Thu thập materials từ hệ thống thực thi

Để provenance phản ánh thực tế, cần thu thập dữ liệu tại nơi dependency được resolve và toolchain được khởi chạy.

Các nguồn dữ liệu hữu ích:

- SCM checkout metadata: repository, commit SHA, ref, submodule và LFS.
- Package manager resolution: package/version, lockfile, registry, integrity/digest và dependency tree.
- Proxy/mirror logs: upstream, cache hit/miss, endpoint và digest nếu có.
- Container runtime: image name, digest, platform và image configuration.
- Build system: compiler, linker, SDK, plugin, command và build parameters.
- CI control plane: workflow file, action/reusable workflow revision, run ID, job ID và trigger.
- Runner agent: runner identity, image version, architecture và lifecycle.
- Network monitor: domain/endpoint được gọi trong build, nếu policy yêu cầu và hệ thống có thể quan sát.
- Artifact store: output name, digest, media type, package version và upload identity.

Không phải mọi nguồn đều có độ tin cậy như nhau. Ưu tiên dữ liệu được tạo bởi control plane hoặc dịch vụ quản lý; dùng log runner như bằng chứng bổ sung. Nếu script trong repository có thể sửa file manifest sau build, manifest đó cần được bảo vệ hoặc xác minh với dữ liệu độc lập.

### Thu thập dependency bắc cầu

Dependency graph cần được resolve trong đúng workspace và lockfile của commit được build. Một lệnh liệt kê package từ máy developer hoặc lần build khác không chứng minh pipeline đã dùng đúng cùng dependency.

Ví dụ lệnh thu thập tùy hệ sinh thái:

```bash
npm ls --all --json > dependency-tree.json
go list -m -json all > go-modules.json
mvn dependency:tree -DoutputFile=dependency-tree.txt
```

Các lệnh chỉ là ví dụ. Chúng cần chạy trong môi trường build sạch, với package manager version được pin. Đầu ra có thể chứa URL nội bộ hoặc thông tin nhạy cảm; lọc credential trước khi lưu và liên kết file với run ID cùng commit SHA.

## 13. Ghi nhận đầu vào tải qua mạng và dữ liệu động

Một số đầu vào không xuất hiện trong lockfile: schema tải từ API, binary tải trong script, file generated từ dịch vụ, model, font, fixture hoặc dữ liệu cấu hình. Nếu nó ảnh hưởng artifact, cần được ghi nhận.

Với mỗi đầu vào ngoài:

- URI hoặc định danh nguồn không chứa secret.
- Nhà cung cấp/upstream và endpoint thực tế sau redirect.
- Version, snapshot, release ID hoặc thời điểm thu thập.
- Digest nội dung đã tải.
- Chữ ký/provenance nếu nguồn cung cấp.
- Danh tính workload thực hiện fetch.
- Policy xác minh và kết quả.
- Artifact hoặc bước build sử dụng đầu vào đó.

Không ghi token trong URL, query string, header hoặc log. Nếu endpoint chứa query parameter nhạy cảm, lưu URI đã loại bỏ thông tin bí mật và ghi reference an toàn tới cấu hình kết nối.

### Dữ liệu thay đổi theo thời gian

Nếu build sử dụng API trả dữ liệu thay đổi theo thời gian, hãy lưu snapshot có kiểm soát hoặc ghi rõ đây là input động. Nếu không thể tái tạo dữ liệu, provenance cần thể hiện giới hạn đó. Không ghi một URL chung rồi tuyên bố đủ để tái tạo build.

## 14. Ghi nhận cache và trạng thái môi trường

Cache có thể thay đổi nội dung thực tế được dùng. Provenance cần ghi nhận cache key và nguồn tạo khi cache ảnh hưởng đầu vào hoặc được dùng thay cho việc tải mới.

Các thông tin có thể ghi:

- Cache service/namespace và cache key.
- Digest lockfile hoặc manifest làm cơ sở cho cache key.
- Run ID/identity tạo cache nếu có.
- Package hoặc file được khôi phục từ cache và digest đã xác minh.
- Cache hit/miss, thời điểm tạo và policy trust tier.
- Image digest, OS, architecture và toolchain version của runner.
- Các biến môi trường ảnh hưởng build, không bao gồm secret value.

Không coi cache là nguồn gốc độc lập. Nếu không xác định được ai tạo cache hoặc nội dung không được xác minh, không sử dụng nó cho release build. Cache từ job PR không nên được dùng bởi job ký/publish/deploy.

## 15. Không để secret lọt vào provenance

Provenance cần đủ thông tin để truy vết nhưng không được trở thành nơi lưu credential. Các giá trị như token, password, private key, signed URL có credential, secret environment variable hoặc nội dung cấu hình nhạy cảm không được ghi vào attestation.

Thay vì lưu giá trị secret:

- Ghi tên/reference của secret hoặc loại credential nếu cần audit.
- Ghi role/scope được nhận, không ghi access token.
- Ghi issuer, audience và subject claim cần thiết đã được xác minh, loại bỏ claim nhạy cảm không cần thiết.
- Ghi ID của certificate/key hoặc KMS key reference, không ghi private key.
- Ghi endpoint đã loại bỏ query parameter bí mật.
- Ghi hash/reference của cấu hình nếu policy cho phép và không thể dùng hash để suy ngược secret yếu.

Trước khi lưu provenance, kiểm tra các trường external parameters, invocation và environment để bảo đảm script không đưa secret vào. Masking log không thay thế việc lọc dữ liệu trước khi tạo attestation.

## 16. Ký và xác minh provenance

Provenance phải được bảo vệ để người tiêu thụ biết ai tạo và dữ liệu chưa bị thay đổi. Có thể dùng chữ ký khóa được quản lý trong KMS/HSM hoặc cơ chế keyless dựa trên workload identity/certificate tạm thời.

Quy trình xác minh nên kiểm tra:

1. Envelope/statement đúng schema và phiên bản được hỗ trợ.
2. Chữ ký hợp lệ và trust anchor/issuer được chấp nhận.
3. Signer identity đúng builder service hoặc attestation service được phê duyệt.
4. Subject digest khớp artifact đang được đánh giá.
5. Source repository và commit nằm trong phạm vi được phép.
6. Workflow/build type đúng policy; không phải workflow PR/fork không tin cậy.
7. Materials quan trọng có digest và nguồn hợp lệ.
8. Invocation/run ID và thời gian hợp lý, không mâu thuẫn với audit của CI.
9. Không có trường bắt buộc bị thiếu hoặc bị khai báo bởi nguồn không tin cậy.

Chữ ký hợp lệ không chứng minh builder không bị xâm nhập. Cần bảo vệ builder image, control plane, identity federation, policy và quyền ký. Nếu signer có thể ký mọi artifact mà không kiểm tra source/workflow, provenance có thể hợp lệ về mật mã nhưng không đạt trust policy.

## 17. Thiết kế policy cho builder identity

Policy nên quy định builder nào được tạo provenance cho loại artifact nào. Tránh một danh tính chung được phép tạo attestation cho mọi repository và mọi môi trường.

Ví dụ ma trận:

| Builder identity | Source/workflow được phép | Artifact được phép tạo | Không được phép |
|---|---|---|---|
| `builder-pr-validation` | Workflow validation trong repository được chỉ định | Test report và artifact tạm | Provenance release, package publish hoặc production deploy. |
| `builder-release-service-api` | Workflow release đã bảo vệ của `service-api` | Artifact release của service đó | Build source từ fork hoặc repository khác. |
| `builder-container-release` | Workflow image build được phê duyệt | OCI image và provenance của image | Ghi package vào namespace ngoài phạm vi. |
| `builder-repro-check` | Quy trình rebuild độc lập, read-only materials | Bằng chứng so sánh/rebuild | Sửa artifact tham chiếu hoặc tự phê duyệt release. |

Policy nên ràng buộc issuer, audience, repository ID, workflow path/revision, ref, environment và builder service. Nếu một điều kiện dùng wildcard, cần các điều kiện khác đủ chặt và có lý do được phê duyệt.

### Phân tách quyền builder và publisher

Builder tạo artifact và provenance; publisher đưa artifact vào registry hoặc release store. Có thể hai chức năng do cùng dịch vụ thực hiện, nhưng cần phân tách quyền logic và audit. Job build không nên có quyền ghi đè package đã phát hành nếu chỉ cần tạo artifact tạm. Job publisher chỉ nên publish digest đã được xác minh, không chạy lại build script.

## 18. Kiểm tra tính đầy đủ và nhất quán của provenance

Một attestation có thể được ký hợp lệ nhưng vẫn thiếu materials hoặc chứa dữ liệu mâu thuẫn. Policy cần kiểm tra tính đầy đủ, không chỉ sự hiện diện của file.

Các phép kiểm tra:

- Subject digest khớp chính xác artifact.
- Commit trong provenance khớp revision được checkout và source policy.
- Workflow identity khớp workflow đã được review/pin.
- Builder identity khớp allowlist và runner/build service record.
- Dependency manifest khớp materials được resolve thực tế.
- Toolchain/base image digest khớp runner/build image record.
- Invocation ID tồn tại trong CI control plane và không bị trùng bất thường.
- Thời điểm build phù hợp với log và certificate validity.
- Các đầu vào quan trọng không có trạng thái unknown ngoài ngưỡng policy.
- Không có secret value hoặc dữ liệu nhạy cảm trong statement.

Nếu provenance thiếu một trường tùy chọn, có thể tiếp tục theo policy. Nếu thiếu source commit, builder identity hoặc subject digest đối với artifact release, thường phải dừng promotion vì không thể xác minh quan hệ giữa đầu vào, builder và đầu ra.

### Fail closed cho bằng chứng bắt buộc

Nếu verifier không truy cập được trust service, transparency log hoặc nguồn identity cần thiết, không diễn giải lỗi đó thành thành công. Đánh dấu trạng thái unverifiable, retry theo chính sách hoặc dừng phát hành. Mọi ngoại lệ phải có owner, lý do, thời hạn và kiểm soát bù trừ.

## 19. Tích hợp vào pipeline CI/CD

Thu thập provenance cần diễn ra xuyên suốt pipeline, không phải thêm một file JSON sau khi build xong mà không có liên kết với dữ liệu thực tế.

Một luồng tham khảo:

1. **Source checkout:** control plane ghi repository ID, commit SHA, ref, event và workflow identity.
2. **Dependency resolution:** package manager/proxy ghi package, version, digest, upstream và lockfile.
3. **Toolchain setup:** runner ghi image digest, OS, architecture, compiler, SDK và plugin.
4. **Build invocation:** builder ghi build type, tham số không nhạy cảm, invocation ID và thời gian.
5. **Artifact output:** artifact store tính digest và trả reference bất biến.
6. **Provenance generation:** builder liên kết subject digest với source, materials, workflow và builder identity.
7. **Attestation signing:** signer được bảo vệ ký statement; raw key không nằm trên runner.
8. **Policy verification:** verifier kiểm tra signer, subject, source, builder, materials và tính đầy đủ.
9. **Publish/promotion:** publisher chỉ nhận artifact digest đã qua policy; audit ghi package/version và identity.
10. **Deployment:** deployment record tham chiếu cùng digest, environment, approver và kết quả.

### Không tạo provenance bằng cách tin output do job tự khai báo

Một script trong repository có thể ghi file `provenance.json` với bất kỳ builder ID hoặc commit nào. Nếu dịch vụ attestation chỉ ký file đó mà không lấy dữ liệu từ control plane/builder, kẻ tấn công có thể tạo bằng chứng giả.

Hãy để builder service hoặc attestation service lấy thông tin invocation và identity từ nguồn có thẩm quyền. Nếu pipeline gửi parameters, verifier cần kiểm tra chúng với claims và log độc lập. Không để job PR/fork tự sử dụng signer identity của release builder.

## 20. Ví dụ cấu hình thu thập nguồn và danh tính trong CI

Ví dụ GitHub Actions sau minh họa việc ghi một số metadata không nhạy cảm trong job. Đây là dữ liệu hỗ trợ; provenance đáng tin cậy vẫn cần được tạo và ký bởi dịch vụ/Action attestation được phê duyệt, lấy identity từ nền tảng và gắn với digest artifact thực tế.

```yaml
permissions: {}

jobs:
  build_release:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout exact revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Record non-secret build context
        env:
          SOURCE_COMMIT: ${{ github.sha }}
          SOURCE_REPOSITORY: ${{ github.repository }}
          WORKFLOW_REF: ${{ github.workflow_ref }}
          RUN_ID: ${{ github.run_id }}
        run: |
          mkdir -p build-metadata
          printf 'commit=%s\n' "$SOURCE_COMMIT" > build-metadata/context.txt
          printf 'repository=%s\n' "$SOURCE_REPOSITORY" >> build-metadata/context.txt
          printf 'workflow_ref=%s\n' "$WORKFLOW_REF" >> build-metadata/context.txt
          printf 'run_id=%s\n' "$RUN_ID" >> build-metadata/context.txt
          ./trusted-tools/record-observed-materials --output build-metadata/materials.json

      - name: Build artifact
        run: ./trusted-tools/build-release --output dist/

      - name: Generate and verify provenance
        run: ./trusted-tools/attest-release \
          --artifact dist/service-api.tar.gz \
          --metadata build-metadata/context.txt \
          --materials build-metadata/materials.json
```

Các action/công cụ trong ví dụ là chỗ giữ chỗ và cần được pin theo commit SHA đầy đủ. `id-token: write` chỉ cho phép job yêu cầu OIDC token; trust policy phía dịch vụ đích phải xác minh issuer, audience, repository, workflow và ref. File `context.txt` do job tạo không phải bằng chứng identity độc lập. Công cụ attestation phải đối chiếu metadata với control plane, tính digest của artifact và ký statement bằng danh tính được quản lý. Không đưa secret vào file metadata hoặc output.

Trong hệ thống thực tế, ưu tiên action hoặc build service tạo provenance theo chuẩn được tổ chức hỗ trợ. Nếu tự triển khai, cần kiểm tra schema, chữ ký, builder identity và nguồn materials bằng verifier độc lập trước khi publish.

## 21. Lưu trữ, truy vấn và liên kết bằng chứng

Provenance cần được lưu ở nơi có thể tra cứu theo artifact digest, source commit, builder identity và invocation ID. Nếu chỉ lưu trong workspace runner rồi hủy runner, bằng chứng có thể mất hoặc bị sửa trước khi lưu.

Hệ thống lưu trữ nên:

- Bảo vệ tính toàn vẹn và chữ ký của attestation.
- Giới hạn quyền ghi/xóa; builder chỉ được ghi bằng chứng của invocation thuộc phạm vi.
- Hỗ trợ truy vấn theo subject digest, repository, commit, builder và thời gian.
- Liên kết provenance với SBOM, vulnerability scan, signature, release record và deployment record.
- Lưu policy version và kết quả xác minh.
- Có retention phù hợp với vòng đời artifact và yêu cầu điều tra/tuân thủ.
- Gửi audit log tới hệ thống độc lập với runner và registry nếu phù hợp.
- Không chứa secret hoặc dữ liệu cá nhân không cần thiết.

Khi artifact được copy hoặc promote qua nhiều registry, giữ digest và provenance gốc. Nếu quá trình chuyển đổi làm thay đổi bytes, tính digest mới và tạo bằng chứng liên kết đầu vào/đầu ra của bước chuyển đổi; không tái sử dụng provenance của artifact cũ cho nội dung mới.

## 22. Sử dụng provenance để điều tra sự cố

Khi một dependency, toolchain hoặc builder bị phát hiện có vấn đề, provenance cho phép xác định phạm vi ảnh hưởng theo materials và builder identity.

Quy trình điều tra:

1. Xác định package/toolchain/runner hoặc builder identity bị ảnh hưởng và khoảng thời gian rủi ro.
2. Truy vấn provenance theo material digest, builder ID, source commit và invocation time.
3. Lập danh sách artifact subject digest được tạo trong phạm vi.
4. Liên kết artifact với package version, release và deployment record.
5. Kiểm tra signer, policy decision và log quyền của builder.
6. Cách ly artifact chưa triển khai; đánh giá artifact đã triển khai theo quy trình incident.
7. Thu hồi credential, cập nhật trust policy hoặc builder image nếu cần.
8. Build lại từ source/materials đã xác minh và tạo provenance mới.
9. Lưu kết quả điều tra và liên kết artifact cũ/mới để hỗ trợ kiểm toán.

Nếu provenance thiếu materials hoặc builder identity, ghi nhận khoảng trống và dùng log registry, package proxy, CI control plane và network telemetry để bổ sung. Không tự suy diễn một đầu vào không được ghi nhận là “không được sử dụng”.

## 23. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi commit SHA | Không biết dependency, toolchain hoặc workflow thực tế | Ghi materials, build definition và builder identity. |
| Chỉ ghi người bấm nút | Nhầm actor với hệ thống thực thi build | Ghi actor, workflow, builder, runner và signer riêng. |
| Dùng tên nhánh làm source identity | Nhánh có thể thay đổi sau build | Ghi commit SHA và source digest. |
| Chỉ liệt kê dependency trong manifest | Bỏ sót dependency bắc cầu và binary tải động | Thu thập resolved materials từ package manager/proxy/build runtime. |
| Tin metadata do build script tự ghi | Mã không tin cậy có thể giả mạo builder/source | Lấy identity và invocation từ control plane/builder đáng tin cậy. |
| Không ghi digest artifact | Provenance không gắn với bytes cụ thể | Tính subject digest và xác minh lại trước publish/deploy. |
| Gộp runner identity với builder identity | Không xác định được quyền và trách nhiệm thực tế | Ghi runner, builder service và workflow context riêng. |
| Ghi raw token vào provenance | Bằng chứng trở thành nơi rò rỉ secret | Chỉ lưu role/scope/reference và claims cần thiết đã lọc. |
| Chỉ kiểm tra chữ ký | Có thể chấp nhận signer không được phép hoặc materials sai | Kiểm tra identity, subject, source, builder, materials và policy. |
| Lưu provenance trong workspace | Có thể mất hoặc bị sửa cùng runner | Lưu vào kho độc lập có kiểm soát và audit. |

## 24. Checklist ghi nguồn đầu vào và builder identity

- [ ] Artifact có tên và digest bất biến; subject digest được liên kết với provenance.
- [ ] Source repository, repository ID, commit SHA, ref/tag và submodule revision được ghi nhận.
- [ ] Workflow/build definition, reusable workflow, action/plugin và commit/digest của chúng được ghi lại.
- [ ] Dependency trực tiếp/bắc cầu có package identity, version, registry/upstream và digest.
- [ ] Base image, toolchain, compiler, SDK và build plugin có version/digest thực tế.
- [ ] Dữ liệu tải qua mạng, schema, generated input và binary ngoài được ghi URI nguồn, digest và thời điểm.
- [ ] Declared inputs được đối chiếu với observed inputs; sai lệch được giải thích hoặc từ chối.
- [ ] Builder identity có issuer, owner, scope và cơ chế xác minh; không phải nhãn tự khai báo.
- [ ] Runner identity, workflow identity, actor, signer và publisher được phân biệt.
- [ ] OIDC/federation trust policy ràng buộc issuer, audience, repository, workflow, ref và environment cần thiết.
- [ ] Provenance được tạo từ control plane/builder đáng tin cậy, ký hoặc bảo vệ và xác minh theo schema được hỗ trợ.
- [ ] Materials phản ánh đầu vào thực tế, gồm dependency bắc cầu, toolchain và cache quan trọng.
- [ ] Không có secret value, raw token, private key hoặc URL chứa credential trong metadata.
- [ ] Subject digest, source, builder, materials và invocation được kiểm tra nhất quán trước publish/deploy.
- [ ] Provenance và audit được lưu ở kho độc lập, truy vấn được theo digest, commit, builder và run ID.
- [ ] Có quy trình truy vấn provenance để xác định artifact bị ảnh hưởng khi dependency hoặc builder gặp sự cố.

Nếu một mục chưa đạt, ghi rõ artifact, source, material hoặc builder chưa xác minh, nguồn dữ liệu còn thiếu, owner và điều kiện cần hoàn tất trước khi promotion. Ưu tiên các artifact phát hành production và builder có quyền tạo bằng chứng hoặc truy cập credential nhạy cảm.

## Kết luận

Ghi nguồn đầu vào và danh tính hệ thống dựng là nền tảng để truy nguyên artifact và đánh giá độ tin cậy của quá trình build. Provenance cần liên kết subject digest với source revision, dependency/materials đã resolve, build definition, invocation và builder identity được xác minh. Hãy thu thập dữ liệu từ control plane, package manager, registry, runner và builder; đối chiếu đầu vào khai báo với đầu vào thực tế; phân biệt builder với actor, runner và signer; đồng thời bảo vệ chữ ký và không đưa secret vào bằng chứng. Khi provenance đầy đủ được lưu ở kho độc lập và được kiểm tra trước publish/deploy, tổ chức có thể xác định artifact được tạo từ đâu, bởi hệ thống nào và chịu ảnh hưởng ra sao khi một thành phần trong chuỗi build gặp sự cố.
