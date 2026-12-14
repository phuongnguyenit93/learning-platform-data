# Phân biệt tự khai báo metadata với bằng chứng được xác thực

Artifact trong pipeline thường đi kèm metadata như tên package, version, commit SHA, branch, người tạo, thời điểm build, kết quả scan hoặc môi trường phát hành. Những trường này rất hữu ích để tìm kiếm và vận hành, nhưng bản thân chúng chỉ là các giá trị được ghi trong một tài liệu. Nếu producer tự tạo file JSON/YAML và ghi rằng artifact đến từ branch được bảo vệ, được scan an toàn hoặc được build bởi runner tin cậy, consumer chưa có cơ sở để biết các tuyên bố đó có đúng hay không.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần phân biệt metadata tự khai báo với bằng chứng có thể xác minh. Bằng chứng mạnh phải có nguồn phát hành đáng tin cậy, được bảo vệ khỏi sửa đổi, gắn với digest chính xác của artifact và có thể kiểm tra độc lập theo policy. Chữ ký số giúp xác thực nguồn ký và phát hiện thay đổi nội dung, nhưng không tự chứng minh mọi claim trong tài liệu là đúng. Consumer phải xác minh chữ ký, danh tính signer, trust policy, subject digest và các dữ liệu đầu vào; sau đó đối chiếu với nguồn độc lập khi cần.

## 1. Metadata là mô tả; bằng chứng cần có nguồn tin cậy

Metadata thường trả lời câu hỏi “đây là gì?” hoặc “producer muốn mô tả điều gì?”. Ví dụ:

- Tên package, version, branch hoặc tag.
- Commit SHA, repository URL và tên workflow.
- Người hoặc service được khai báo là tác nhân build.
- Thời gian build, môi trường, runner label và toolchain version.
- Kết quả kiểm thử, scan, approval hoặc trạng thái release.
- Danh sách dependency và license được ghi trong manifest.

Các trường trên có thể đúng, sai, lỗi thời hoặc bị tạo bởi mã không đáng tin cậy. Định dạng có cấu trúc như JSON, YAML, XML hoặc một manifest chuẩn không tự làm cho nội dung trở thành bằng chứng. Một file có trường sourceCommit và buildStatus chỉ chứng minh rằng file chứa các chuỗi đó.

Bằng chứng được xác thực cần cho phép consumer kiểm tra ít nhất:

1. Ai hoặc hệ thống nào phát hành statement?
2. Danh tính đó có nằm trong trust policy cho loại artifact này không?
3. Statement có bị sửa sau khi phát hành không?
4. Statement nói về đúng artifact đang được tải hoặc triển khai không?
5. Các claim quan trọng có được ràng buộc với workflow, source và builder đáng tin không?
6. Có nguồn độc lập nào xác nhận các sự kiện mà producer khai báo không?

Không phải mọi metadata đều cần chữ ký. Metadata hiển thị như tên thân thiện hoặc mô tả release có thể chỉ phục vụ UX. Nhưng bất kỳ trường nào được dùng để quyết định publish, sign, deploy hoặc cấp quyền phải được xác minh theo nguồn và policy phù hợp.

## 2. Ví dụ: cùng một claim nhưng mức độ tin cậy khác nhau

Giả sử một package có file release-info.json với nội dung nói rằng package được tạo từ commit đã review và đã vượt qua vulnerability scan. Có nhiều trường hợp khác nhau:

| Cách cung cấp | Điều consumer thực sự biết | Mức bảo đảm |
|---|---|---|
| Producer ghi file JSON không chữ ký | Producer đã ghi các giá trị trong file | Tự khai báo, không xác thực nguồn |
| File JSON có checksum nằm cạnh package | File khớp checksum nếu checksum được bảo vệ độc lập | Chỉ phát hiện thay đổi khi checksum đáng tin |
| File JSON được ký bằng khóa bất kỳ | Người giữ khóa đã ký nội dung này | Xác thực khóa, chưa chứng minh khóa/signer đáng tin |
| Attestation được ký bởi identity của builder đã xác minh | Builder identity được xác thực đã phát hành statement về digest cụ thể | Có thể tin theo policy nếu nguồn và quy trình được chấp nhận |
| Attestation hợp lệ, được đối chiếu với CI control plane, workflow revision, registry digest và policy | Các claim quan trọng có thêm xác nhận độc lập | Bằng chứng mạnh hơn, có thể kiểm toán |

Một chữ ký hợp lệ không biến claim sai thành sự thật. Nếu job pull request có thể lấy khóa ký release, job đó có thể ký một statement giả nhưng chữ ký vẫn hợp lệ về mặt toán học. Trust policy phải kiểm tra signer identity, workflow, repository, ref, event, environment và quyền của builder; đồng thời phải bảo đảm job không tin cậy không thể sử dụng identity phát hành.

## 3. Phân biệt các loại dữ liệu đi kèm artifact

Các loại tài liệu thường được dùng trong pipeline có mục đích khác nhau:

| Loại | Nội dung | Điều nó có thể chứng minh |
|---|---|---|
| Manifest/metadata | Tên, version, mô tả, commit được khai báo | Giá trị producer đã ghi |
| Checksum file | Hash của một hoặc nhiều file | Tính toàn vẹn nếu hash được lấy từ nguồn tin cậy |
| Digital signature | Chữ ký trên artifact hoặc statement | Nội dung đã được signer tương ứng ký và chưa bị thay đổi theo cơ chế ký |
| SBOM | Thành phần phần mềm được liệt kê | Inventory theo phương pháp và nguồn tạo SBOM |
| Provenance | Source, builder, materials và quy trình tạo artifact | Claim về cách artifact được tạo, nếu statement và signer được xác thực |
| Attestation | Statement có subject, predicate và envelope/transport | Claim có cấu trúc, có thể xác minh chữ ký và policy |
| CI audit event | Run, job, workflow, actor, permission và trạng thái từ control plane | Sự kiện được nền tảng CI ghi nhận |
| Registry record | Package coordinate, digest, actor và thời điểm push | Sự kiện lưu trữ do registry ghi nhận |

SBOM không phải chữ ký; provenance không mặc nhiên được xác thực; checksum không chứng minh nguồn gốc; chữ ký không chứng minh package không có lỗ hổng. Các bằng chứng bổ sung cho nhau và phải được liên kết với cùng artifact digest.

## 4. Chữ ký xác thực điều gì và không xác thực điều gì?

Chữ ký số có thể giúp xác minh:

- Nội dung được ký không bị thay đổi kể từ khi ký, theo thuật toán và định dạng sử dụng.
- Chữ ký được tạo bởi private key tương ứng với public key/certificate được xác minh.
- Statement hoặc artifact được một signer cụ thể phát hành.

Chữ ký không tự xác minh:

- Người giữ private key có thẩm quyền ký artifact này hay không.
- Runner hoặc workflow có thực sự chạy như claim trong statement hay không.
- Source code có được review hay không.
- Dependency có an toàn hoặc không có lỗ hổng hay không.
- Scan result có đầy đủ và đúng với artifact cuối hay không.
- Artifact đã được tạo bởi một build process sạch, không bị can thiệp.
- Certificate hoặc key chưa bị lộ tại thời điểm ký.

Do đó, xác minh chữ ký phải gồm hai phần: xác minh mật mã và xác minh trust policy. Phần mật mã kiểm tra chữ ký/certificate chain và nội dung; trust policy quyết định signer nào, workflow nào, source nào và bối cảnh nào được phép tạo bằng chứng cho loại artifact đang xét.

## 5. Ràng buộc statement với đúng artifact bằng digest

Một attestation cần chỉ rõ subject mà statement mô tả. Với package hoặc binary, subject thường là digest mật mã của file cuối. Với OCI image, dùng digest của manifest hoặc index thực tế được lưu và triển khai.

Nếu statement chỉ ghi package name và version, consumer có thể tải nhầm object khác cùng tên/version hoặc một tag đã bị thay đổi. Nếu statement gắn với digest trung gian nhưng release job upload một package đã repack, statement không còn mô tả trực tiếp object phát hành.

Quy tắc:

- Tính digest sau mọi bước có thể thay đổi nội dung artifact.
- Đưa digest đó vào subject của provenance/attestation.
- Khi tải artifact, tính hoặc lấy digest từ registry và so sánh với subject.
- Xác minh chữ ký trên đúng statement và đúng subject.
- Nếu package thay đổi, tạo digest mới và bằng chứng mới.
- Lưu liên kết giữa digest nguồn, digest sau biến đổi và record promotion nếu có.

Không dùng tên file, tag mutable, branch hoặc version string thay cho digest. Các giá trị đó có thể là metadata hữu ích nhưng không định danh bất biến nội dung.

## 6. Trust policy phải kiểm tra danh tính signer và bối cảnh build

Không nên tin mọi chữ ký được tạo bởi một CA hoặc mọi attestation có định dạng hợp lệ. Policy cần xác định signer nào được phép phát hành statement cho artifact và điều kiện nào phải đúng.

Các thuộc tính thường cần kiểm tra:

- Issuer: hệ thống identity nào cấp chứng thư hoặc token cho signer.
- Subject/workload identity: repository, workflow, service account hoặc workload cụ thể.
- Audience: token được cấp cho đúng dịch vụ hoặc mục đích.
- Repository/project ID và namespace.
- Source ref: branch/tag được bảo vệ, không chỉ tên branch tùy ý.
- Event type: push, release hoặc workflow dispatch được cho phép; pull request/fork có thể bị loại trừ.
- Workflow identity và revision: file workflow/action đã được review và pin.
- Environment: release/deploy environment có approval theo policy.
- Builder identity: runner hoặc build service thuộc pool tin cậy.
- Thời gian: certificate/token hợp lệ, timestamp và thời điểm ký phù hợp.

Các claim cần được kiểm tra chính xác theo issuer và định dạng attestation. Tránh wildcard quá rộng cho subject, repository hoặc workflow. Nếu policy chấp nhận mọi workflow trong một tổ chức, một workflow thử nghiệm hoặc bị sửa có thể phát hành attestation được consumer tin cậy.

## 7. Nguồn bằng chứng độc lập và giới hạn của self-report

Một provenance statement thường được builder tạo ra. Nếu builder hoặc job có thể tự khai mọi trường mà không có ràng buộc, statement vẫn là self-report dù đã được ký. Mức bảo đảm tăng khi claim được tạo từ control plane hoặc được đối chiếu với nguồn độc lập.

Ví dụ nguồn đối chiếu:

| Claim | Nguồn có thể đối chiếu |
|---|---|
| Repository và commit | CI checkout event, source provider API, immutable commit SHA |
| Workflow revision | CI control plane, workflow file revision, action pinning record |
| Actor và trigger | CI event metadata và audit log |
| Runner/builder identity | Runner manager, cloud instance identity, builder service record |
| Permission được cấp | CI job permission context, token issuance log |
| Dependency/materials | Lockfile, registry digest, package manager resolution log |
| Artifact digest | Hash tính độc lập, registry manifest/digest |
| Publish event | Registry audit log và package record |
| Deployment target | Deployment controller/audit event, environment approval |
| Scan result | Scanner service record có digest đầu vào, policy version và timestamp |

Nguồn độc lập cũng có thể sai hoặc bị xâm nhập. Cần đánh giá nguồn gốc, quyền quản trị, khả năng chống sửa và đồng bộ thời gian. Mục tiêu là tránh để một job tự tạo artifact, tự viết metadata, tự ký metadata và tự phê duyệt chính artifact đó.

## 8. Ví dụ metadata tự khai báo và attestation có thể xác minh

Ví dụ metadata tự khai báo:

~~~json
{
  "package": "service-api",
  "version": "2.4.1",
  "sourceCommit": "abc123",
  "builder": "trusted-release-runner",
  "scanStatus": "passed"
}
~~~

Tài liệu trên không có thông tin chứng minh ai tạo ra nó, liệu nội dung có bị sửa hay không, hoặc package nào chính xác được mô tả. Trường builder và scanStatus chỉ là claim.

Một attestation có thể xác minh cần thêm cấu trúc và bằng chứng:

~~~json
{
  "subject": [
    {
      "name": "service-api-2.4.1.tar.gz",
      "digest": {
        "sha256": "DIGEST_OF_FINAL_PACKAGE"
      }
    }
  ],
  "predicateType": "https://example.invalid/build-provenance",
  "predicate": {
    "source": {
      "repository": "organization/service-api",
      "commit": "FULL_COMMIT_SHA"
    },
    "builder": {
      "id": "trusted-builder-identity"
    },
    "workflow": {
      "revision": "REVIEWED_WORKFLOW_REVISION"
    },
    "materials": [
      {
        "uri": "registry/package",
        "digest": {
          "sha256": "DEPENDENCY_DIGEST"
        }
      }
    ]
  }
}
~~~

Đây là ví dụ giản lược để minh họa subject và predicate, không phải một statement hoàn chỉnh theo schema chuẩn hoặc một chữ ký thực tế. Consumer vẫn cần xác minh envelope/chữ ký, issuer, signer identity, certificate/key, transparency hoặc trust root theo nền tảng, sau đó áp dụng policy. Các chuỗi như trusted-builder-identity không tự tạo ra niềm tin nếu không được ràng buộc với identity provider và control plane.

## 9. Xác minh SBOM và scan result

SBOM tự khai báo có thể được tạo từ manifest hoặc dependency graph mà producer cung cấp. Nếu package cuối có file hoặc component được thêm sau đó, SBOM có thể không phản ánh đầy đủ nội dung. Vì vậy:

- Gắn SBOM với digest của artifact được mô tả.
- Ưu tiên tạo hoặc kiểm tra inventory từ package cuối sau mọi bước đóng gói.
- Ghi công cụ, phiên bản, phương pháp và nguồn dữ liệu tạo SBOM.
- Xác minh chữ ký/attestation của SBOM nếu policy yêu cầu.
- Đối chiếu component quan trọng với lockfile, registry và package thực tế.
- Tạo scan result với digest đầu vào, scanner version, database/policy version và thời điểm.
- Không dùng kết quả scan của digest cũ cho artifact đã thay đổi.

Một SBOM được ký vẫn có thể thiếu component nếu công cụ tạo SBOM không quan sát được thành phần đó. Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành của SBOM; nó không bảo đảm chất lượng inventory. Consumer cần hiểu phương pháp tạo và giới hạn của dữ liệu.

## 10. Xác minh chữ ký và attestation theo nhiều lớp

Một quy trình verifier có thể thực hiện theo thứ tự:

1. Tải artifact theo digest bất biến từ registry được phê duyệt.
2. Tính lại digest và so sánh với reference mong đợi.
3. Tải signature/attestation từ nguồn được phép.
4. Xác minh chữ ký mật mã và certificate/key chain theo trust root.
5. Xác minh issuer, signer identity, audience và thời điểm.
6. Kiểm tra subject digest trong statement khớp artifact vừa tải.
7. Kiểm tra predicate: repository, commit, workflow, builder, materials và invocation.
8. Đối chiếu claim quan trọng với CI/registry/scanner audit record độc lập.
9. Áp dụng policy cho loại release, environment và mức độ rủi ro.
10. Ghi quyết định verifier cùng digest, policy version và nguồn evidence.

Không chỉ kiểm tra rằng “có chữ ký”. Một chữ ký từ identity không được phép, statement sai subject hoặc provenance từ workflow pull request không đáng tin cho release production. Verifier cần fail closed khi thiếu trường bắt buộc hoặc không thể xác minh trust chain.

## 11. Ví dụ policy kiểm tra claim

Policy dưới đây là pseudocode minh họa logic, không phải cú pháp có thể chạy trực tiếp trên mọi verifier:

~~~text
ACCEPT artifact only if:
  artifact.digest == attestation.subject.digest
  signature verifies under an approved trust root
  signer.issuer is an approved CI identity issuer
  signer.repository_id is the expected repository
  signer.workflow_ref is an approved protected workflow
  signer.source_ref is an allowed protected ref
  signer.event_type is an allowed release trigger
  signer.environment is the approved release environment
  provenance.builder_id is an approved builder
  provenance.source_commit is the reviewed commit
  required materials and security results are present
  required independent audit records match
otherwise:
  REJECT or QUARANTINE
~~~

Policy thực tế cần định nghĩa cách xử lý trường thiếu, wildcard, thời gian, key rotation, certificate revocation và ngoại lệ. Không nên mặc định bỏ qua trường không có trong statement; nếu claim đó là điều kiện phát hành, thiếu bằng chứng phải dẫn đến từ chối hoặc quarantine.

## 12. Rủi ro khi ký bằng identity mà job không tin cậy có thể dùng

Nếu mọi job trong repository có thể yêu cầu cùng một signing identity, mã pull request có thể tạo attestation trông giống release hợp lệ. Các biện pháp:

- Chỉ job được bảo vệ mới có quyền yêu cầu signing identity.
- Ràng buộc identity với repository ID, workflow revision, protected ref, event và environment.
- Không cấp signing permission cho job test hoặc job chạy mã từ fork.
- Dùng signing service/HSM/KMS để giữ private key ngoài workspace runner.
- Signing service kiểm tra workload identity và policy trước khi ký.
- Tách quyền tạo artifact, quyền yêu cầu ký và quyền phê duyệt promotion.
- Audit mọi signing request theo digest, principal, run ID và workflow.
- Có quy trình revoke key/certificate và xử lý artifact được ký trong khoảng thời gian nghi ngờ.

Giữ private key trong HSM không đủ nếu mọi job đều được phép yêu cầu HSM ký dữ liệu tùy ý. Policy của signing service phải giới hạn ai được ký, loại statement nào và subject digest nào.

## 13. Lưu trữ và bảo vệ evidence

Evidence cần tồn tại đủ lâu để xác minh release, điều tra sự cố và đáp ứng yêu cầu kiểm toán. Lưu chữ ký, attestation, SBOM, scan result và approval record trong hệ thống có quyền truy cập riêng.

Các nguyên tắc:

- Lưu evidence cùng reference bất biến đến artifact digest.
- Tách quyền upload artifact khỏi quyền sửa/xóa evidence.
- Dùng immutable storage, retention lock hoặc audit log append-only khi phù hợp.
- Ghi issuer, signer, timestamp, policy version và verifier result.
- Giữ lịch sử key/certificate rotation để xác minh artifact đã ký trước đây.
- Không lưu private key, token bearer hoặc secret trong statement.
- Có thể truy xuất evidence bằng package coordinate và digest mà không cần tin vào metadata do package tự chứa.

Nếu cần xác minh artifact cũ sau khi certificate hết hạn hoặc key đã rotate, cần timestamp và trust policy lưu trữ phù hợp. Hết hạn certificate không nhất thiết làm chữ ký lịch sử mất giá trị, nhưng verifier phải đánh giá thời điểm ký, trạng thái thu hồi và chính sách tin cậy áp dụng.

## 14. Phát hiện metadata giả hoặc evidence không nhất quán

Theo dõi các tín hiệu:

- Metadata tự khai báo builder, branch hoặc scan status nhưng không có attestation tương ứng.
- Chữ ký hợp lệ nhưng signer identity không thuộc workflow/repository được phép.
- Attestation subject digest không trùng artifact được tải hoặc triển khai.
- Provenance khai source commit khác CI checkout event.
- Workflow revision hoặc action version không khớp policy đã review.
- Scan result tham chiếu digest cũ hoặc thiếu scanner/policy version.
- Registry ghi nhận principal publish khác release identity dự kiến.
- Signing request xuất hiện từ runner, event hoặc environment không được phép.
- SBOM không khớp package cuối hoặc thiếu component được phát hiện khi phân tích.
- Audit evidence bị thiếu, timestamp không hợp lý hoặc có khoảng trống không giải thích được.

Khi phát hiện sai lệch, không sửa metadata để khớp. Giữ nguyên statement, chữ ký, artifact digest và audit record để điều tra. Xác định nguồn claim sai, signer/identity liên quan và những consumer đã chấp nhận artifact đó.

## 15. Ứng phó khi bằng chứng không thể xác minh

1. Dừng promotion, publish hoặc deploy của artifact liên quan.
2. Đưa artifact vào quarantine và ghi digest, producer, signer cùng lý do.
3. Bảo toàn attestation, signature, certificate chain, transparency/audit reference và CI/registry log.
4. Kiểm tra signer identity, trust root, workflow policy và trạng thái key/certificate.
5. Đối chiếu source commit, builder, materials, scan result và digest từ các nguồn độc lập.
6. Nếu signer hoặc credential có thể bị xâm nhập, revoke/rotate và rà soát các statement/artifact khác trong khoảng thời gian liên quan.
7. Build lại hoặc tạo lại evidence từ builder đã xác minh nếu cần.
8. Chỉ chấp nhận artifact sau khi verifier xác nhận đúng digest và toàn bộ policy bắt buộc đạt.

Nếu artifact đã được triển khai, xác định digest thực tế trong môi trường, đánh giá khả năng bị ảnh hưởng và thực hiện quy trình incident response. Một attestation không xác minh được không tự chứng minh artifact độc hại, nhưng cũng không đủ điều kiện để vượt qua trust gate.

## 16. Checklist phân biệt metadata tự khai báo và bằng chứng xác thực

- [ ] Các trường metadata chỉ phục vụ mô tả được phân biệt với claim dùng trong quyết định bảo mật.
- [ ] Artifact được định danh bằng digest cuối cùng, không chỉ bằng tên hoặc tag.
- [ ] Provenance/attestation có subject digest khớp artifact.
- [ ] Chữ ký được xác minh theo trust root và signer identity được cho phép.
- [ ] Trust policy kiểm tra issuer, audience, repository, workflow, ref, event và environment.
- [ ] Job không tin cậy không thể sử dụng signing identity của release.
- [ ] Source, workflow, builder, materials và scan result được đối chiếu với nguồn độc lập phù hợp.
- [ ] SBOM mô tả đúng package cuối và có phương pháp/nguồn tạo rõ ràng.
- [ ] Scan result gắn với digest, scanner version, policy version và thời điểm.
- [ ] Registry publish record và deployment record tham chiếu đúng digest.
- [ ] Evidence được lưu tập trung, chống sửa đổi và có retention phù hợp.
- [ ] Có quy trình quarantine, điều tra và revoke khi claim hoặc chữ ký không xác minh được.

## Kết luận

Metadata tự khai báo chỉ cho biết producer đã ghi điều gì; nó không tự xác thực nguồn gốc hoặc tính đúng đắn của claim. Chữ ký số chứng minh nội dung được ký bởi một key cụ thể và giúp phát hiện thay đổi, nhưng chỉ có giá trị trong một trust policy xác định signer, workflow, source, event và environment được phép. Bằng chứng build đáng tin cần gắn với digest cuối, có identity phát hành được kiểm soát, được đối chiếu với CI/registry/scanner record độc lập và được lưu để kiểm toán. Khi consumer xác minh cả chữ ký lẫn nội dung claim theo policy, pipeline mới có cơ sở phân biệt một mô tả do producer tự khai với bằng chứng có thể dùng để quyết định phát hành.
