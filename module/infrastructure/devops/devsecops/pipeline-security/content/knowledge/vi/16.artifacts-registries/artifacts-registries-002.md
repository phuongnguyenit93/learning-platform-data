# Liên kết artifact với commit, lần chạy và môi trường tạo ra

Một artifact được lưu trong registry chỉ cho biết một gói, image hoặc binary đang tồn tại ở một vị trí. Để tin cậy và có thể kiểm toán artifact đó, tổ chức cần trả lời được: nó được tạo từ commit nào, pull request nào đã đưa thay đổi vào, workflow và lần chạy nào đã thực hiện build, builder nào đã chạy, môi trường build có những đầu vào gì, và artifact đã được đưa đến môi trường triển khai nào. Nếu các mối liên hệ này chỉ nằm rải rác trong log hoặc được ghi bằng tag có thể thay đổi, nhóm khó chứng minh artifact production chính là bản đã được kiểm tra.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, mỗi artifact cần có định danh nội dung bất biến và bộ metadata/provenance liên kết nó với nguồn, lần chạy, builder và môi trường tạo ra. Khi triển khai, tiếp tục ghi nhận digest đó cùng môi trường đích, phê duyệt và kết quả. Mục tiêu là tạo chuỗi truy vết hai chiều: từ một commit có thể tìm các artifact và lần triển khai liên quan; từ một artifact đang chạy có thể lần ngược về nguồn mã và quy trình đã tạo nó.

## 1. Chuỗi truy vết từ nguồn đến môi trường chạy

Một chuỗi truy vết đầy đủ thường gồm các mắt xích:

1. **Nguồn mã:** repository, commit SHA, nhánh/tag, pull request và trạng thái review.
2. **Đầu vào build:** lockfile, dependency đã resolve, image nền, toolchain, module và dữ liệu được dùng để tạo artifact.
3. **Lần chạy pipeline:** workflow, job, run ID, attempt, trigger, tham số và kết quả security gate.
4. **Builder:** danh tính workload, runner image, hệ điều hành, kiến trúc và cấu hình build.
5. **Artifact:** loại, tên, phiên bản, digest, SBOM và các tệp đầu ra liên quan.
6. **Bằng chứng:** provenance, attestation, chữ ký, kết quả kiểm tra và thời điểm tạo.
7. **Registry và promotion:** repository/package trong registry, thời điểm publish, lần promote và lịch sử thay đổi metadata.
8. **Triển khai:** digest được triển khai, môi trường đích, người/phê duyệt, workflow deploy và kết quả thực tế.

Mỗi mắt xích cần một định danh ổn định và một quan hệ có thể xác minh. Ví dụ, tên tag `release-2026.12` có thể giúp người vận hành tìm bản phát hành, nhưng quan hệ tin cậy phải dựa trên digest artifact và provenance đã ký. Một run ID cần đi kèm nền tảng CI và repository vì cùng một số ID có thể tồn tại ở nhiều dự án hoặc tổ chức.

```mermaid
flowchart LR
    A[Repository + commit] --> B[Reviewed pull request]
    B --> C[Workflow run + attempt]
    C --> D[Builder identity + build environment]
    D --> E[Artifact + immutable digest]
    E --> F[Signed provenance / attestation]
    F --> G[Artifact registry]
    G --> H[Promotion decision]
    H --> I[Deployment environment + event]
```

Sơ đồ thể hiện các quan hệ cần được lưu. Một hệ thống có thể tạo provenance trong lúc build, lưu artifact ở registry và ghi sự kiện deploy ở hệ thống CD riêng; các thành phần này phải chia sẻ định danh để nối được chuỗi.

## 2. Dùng digest làm định danh chính của artifact

Tag, tên file và version label thuận tiện cho người dùng nhưng có thể bị ghi đè hoặc trỏ sang nội dung khác. Digest mật mã được tính từ nội dung artifact giúp định danh chính xác dữ liệu đã tạo.

- Ghi digest của artifact sau khi đóng gói, ví dụ SHA-256 của image manifest, package hoặc archive theo định dạng phù hợp.
- Dùng digest trong provenance, registry metadata, quyết định promotion và manifest triển khai.
- Không chỉ lưu tên tag như `latest`, `stable` hoặc `production`; tag là nhãn tra cứu, không phải bằng chứng nội dung.
- Nếu artifact gồm nhiều thành phần, ghi digest từng thành phần và digest của manifest/index tổng hợp.
- Với image đa kiến trúc, ghi digest manifest list và digest image con thực tế được chạy theo platform.
- Khi tải artifact từ registry, tính hoặc xác minh digest nhận được so với digest đã được phê duyệt.

Ví dụ tham chiếu:

```text
Registry: registry.example.invalid/platform/service-api
Tag tra cứu: 2.8.0
Digest bất biến: sha256:<digest-cua-image-manifest>
```

Tag giúp con người nhận biết release; digest xác định nội dung cụ thể. Nếu tag bị cập nhật, digest cũ vẫn cho biết artifact nào đã được build và triển khai. Không dùng placeholder digest trong cấu hình thật; lấy digest từ kết quả publish đã xác minh.

## 3. Liên kết artifact với commit nguồn

Commit SHA là định danh của trạng thái repository tại một thời điểm. Provenance cần ghi chính xác revision đã được checkout và dùng trong build, không chỉ tên nhánh hiện tại hoặc tên release.

Thông tin nguồn nên bao gồm:

- URL hoặc định danh repository và hệ thống lưu trữ mã.
- Commit SHA đầy đủ của source chính.
- Nhánh hoặc tag kích hoạt workflow, nếu có.
- Pull request ID, commit được review và commit cuối cùng đã merge.
- Trạng thái working tree khi build; build phát hành nên từ revision sạch, đã xác định.
- Submodule, Git LFS object, generated source hoặc repository phụ có ảnh hưởng đến output.
- Thông tin xác minh chữ ký commit/tag khi chính sách yêu cầu.

Không dùng tên nhánh như `main` làm bằng chứng nguồn vì nhánh tiếp tục di chuyển. Với pull request, phân biệt commit head được review, merge commit hoặc commit sau khi merge thực sự được build. Nếu workflow build từ merge queue hoặc tạo merge commit tổng hợp, ghi revision cuối cùng của cây mã được build.

Nếu source được sửa trong lúc build, có file được sinh hoặc patch được áp dụng sau checkout, ghi nhận thay đổi đó như một đầu vào bổ sung. Tránh build phát hành từ workspace bẩn hoặc từ nội dung không thể truy ngược đến commit đã review.

## 4. Ghi nhận pull request và quyết định review

Commit cho biết nội dung nguồn, còn pull request và lịch sử review cho biết thay đổi đã đi qua quy trình kiểm soát nào. Khi cần kiểm toán một artifact, có thể cần chứng minh thay đổi đã được review và các security gate đã đạt trước khi merge.

Nên liên kết:

- Pull request ID/URL nội bộ, repository và commit head.
- Commit merge hoặc revision cuối cùng được build.
- Người/nhóm phê duyệt và trạng thái code owner review.
- Required status checks cùng kết quả tại thời điểm merge.
- Ngoại lệ hoặc bypass, lý do, người phê duyệt và ticket liên quan.
- Thời điểm merge và workflow run đã build revision đó.

Không đưa token, thông tin cá nhân không cần thiết hoặc nội dung bí mật của pull request vào provenance công khai. Chỉ ghi metadata cần thiết để chứng minh nguồn và trạng thái kiểm soát; liên kết chi tiết có thể được lưu trong hệ thống nội bộ với quyền truy cập phù hợp.

## 5. Liên kết với workflow run và attempt cụ thể

Một workflow có thể chạy nhiều lần cho cùng commit: chạy tự động, chạy lại do lỗi hạ tầng, chạy thủ công hoặc chạy sau khi thay đổi tham số. Vì vậy, chỉ ghi tên workflow hoặc run ID có thể chưa đủ.

Ghi tối thiểu:

- Nền tảng CI và định danh tổ chức/project/repository.
- Workflow file hoặc pipeline definition cùng revision của nó.
- Workflow run ID và attempt/job ID cụ thể.
- Trigger: push, pull request, tag, schedule, dispatch hoặc nguồn sự kiện khác.
- Thời điểm bắt đầu/kết thúc và trạng thái cuối.
- Tham số build không bí mật, matrix/target platform và môi trường được chọn.
- Kết quả test, scan, policy gate và phê duyệt có liên quan.
- Run nào tạo artifact digest đang xét; không suy luận từ run gần nhất.

Nếu một run được retry, attempt mới có thể dùng runner, dependency hoặc trạng thái cache khác. Ghi rõ attempt tạo artifact cuối cùng và không gộp log của các lần chạy khác nhau thành một bằng chứng duy nhất.

## 6. Ghi nhận danh tính builder và môi trường build

Builder là hệ thống hoặc workload thực hiện build. Danh tính builder giúp xác định ai hoặc thành phần nào chịu trách nhiệm tạo artifact. Môi trường build mô tả điều kiện thực thi có thể ảnh hưởng đến output.

Metadata builder nên gồm:

- Danh tính workload hoặc service account được xác minh, ví dụ OIDC subject/issuer theo policy.
- Nền tảng CI, runner pool và loại runner (hosted, self-hosted, ephemeral).
- Digest image runner/container, OS version, kiến trúc và toolchain.
- Phiên bản compiler, SDK, runtime, package manager và build tool.
- Build parameters không bí mật, locale, timezone và các biến có ảnh hưởng đến kết quả.
- Trạng thái cache, nguồn cache và policy chia sẻ.
- Danh tính job/step có quyền ký hoặc publish artifact.

Không chỉ ghi nhãn runner như `linux-latest`; nhãn có thể trỏ đến image khác theo thời gian. Nếu nhà cung cấp không cho pin runner image, ghi lại phiên bản thực tế mà job sử dụng và nêu giới hạn. Với build nhạy cảm, ưu tiên runner tạm thời được tạo từ image đã kiểm soát.

## 7. Phân biệt môi trường build và môi trường triển khai

Môi trường build là nơi mã được biên dịch, đóng gói và tạo artifact. Môi trường triển khai là nơi artifact được cài đặt hoặc chạy, ví dụ staging hoặc production. Hai môi trường này có mục đích và quyền khác nhau, cần được ghi riêng.

**Môi trường build** cần mô tả:

- Runner image, OS, architecture và toolchain.
- Dependency đã resolve, registry/mirror và digest đầu vào.
- Network egress, cache, filesystem và cấu hình thực thi.
- Danh tính builder và quyền được cấp trong job.
- Tham số build, timestamp chuẩn hoặc seed nếu có ảnh hưởng.

**Môi trường triển khai** cần mô tả:

- Tên/ID môi trường, cluster/project/account/namespace hoặc vùng triển khai.
- Digest artifact được cài đặt.
- Cấu hình runtime không bí mật và tham chiếu secret theo chính sách.
- Workflow deploy, danh tính deployer, người phê duyệt và thời điểm.
- Kết quả triển khai, health check, rollout/rollback và trạng thái thực tế.

Không ghi secret runtime vào metadata. Dùng tên tham chiếu hoặc ID của secret manager và lưu log truy cập riêng. Không build lại artifact chỉ để nhúng cấu hình hoặc credential riêng của production; ưu tiên promote cùng một digest qua các môi trường và cung cấp cấu hình runtime tại thời điểm triển khai.

## 8. Provenance và attestation

**Provenance** là mô tả có cấu trúc về nguồn và quy trình tạo artifact: subject là artifact nào, builder nào thực hiện, invocation nào được chạy và materials/inputs nào đã được sử dụng. **Attestation** là bằng chứng được đóng gói theo một định dạng có thể xác minh, thường được ký bởi danh tính đáng tin cậy.

Một provenance hữu ích thường có các phần:

- **Subject:** tên và digest của artifact được mô tả.
- **Builder:** danh tính hệ thống hoặc workload tạo artifact.
- **Build definition:** workflow, script hoặc định nghĩa build được sử dụng.
- **Invocation:** tham số và ngữ cảnh chạy không bí mật.
- **Materials:** source commit, dependency, image nền, toolchain và đầu vào khác.
- **Metadata:** thời điểm, run ID, revision của workflow và các thông tin cần để truy vết.

Các định dạng như in-toto Statement và SLSA provenance cung cấp cấu trúc để mô tả quan hệ này. Việc dùng một định dạng chuẩn giúp công cụ downstream kiểm tra policy nhất quán. Tuy nhiên, provenance chỉ đáng tin khi được tạo bởi builder được xác minh, gắn đúng digest và được bảo vệ khỏi sửa đổi bởi job không có quyền.

## 9. Ký và xác minh attestation

Attestation cần được ký hoặc bảo vệ bằng cơ chế cho phép xác minh danh tính phát hành. Có thể dùng khóa ký được quản lý trong KMS/HSM hoặc cơ chế keyless dựa trên workload identity/OIDC tùy nền tảng.

Các nguyên tắc:

- Chỉ job phát hành hoặc dịch vụ chứng thực được ủy quyền mới có quyền tạo chữ ký.
- Danh tính ký phải liên kết với repository, workflow và builder cụ thể.
- Không lưu private key ký trong repository hoặc đưa vào job kiểm tra mã không đáng tin.
- Attestation phải tham chiếu đúng digest artifact; không ký một tag có thể đổi.
- Bên nhận cần xác minh chữ ký, trust root, issuer, subject, thời hạn và policy trước khi sử dụng.
- Policy cần kiểm tra source repository, commit, workflow, builder, security gate và materials theo mức rủi ro.
- Lưu bằng chứng và log xác minh để có thể điều tra về sau.

Chữ ký hợp lệ chỉ chứng minh bằng chứng được tạo bởi danh tính tương ứng và không bị thay đổi sau khi ký. Nó không tự chứng minh source an toàn hoặc builder không bị chiếm quyền. Cần kiểm tra danh tính ký và các claim trong provenance.

## 10. Lưu metadata trong registry và hệ thống bằng chứng

Registry thường hỗ trợ metadata như tag, label, annotation, manifest, release notes hoặc liên kết đến attestation. Các trường này hữu ích để tìm kiếm nhưng có thể có quyền sửa riêng và không phải lúc nào cũng bất biến.

Thiết kế lưu trữ nên tách:

- **Artifact content:** image/package/binary định danh bằng digest và lưu trong repository có quyền ghi hạn chế.
- **Human-readable tags:** version, channel hoặc release label để tra cứu; không dùng làm định danh duy nhất.
- **Provenance/attestation:** bằng chứng có chữ ký, liên kết bằng digest và lưu trong registry hoặc kho chứng thực được bảo vệ.
- **Build metadata:** run ID, commit, builder, môi trường và kết quả gate; lưu trong hệ thống có audit.
- **Deployment record:** digest đã triển khai, môi trường, phê duyệt và kết quả rollout.

Đặt quyền ghi/xóa registry và metadata riêng biệt. Một job build không nên có quyền sửa hoặc xóa bằng chứng sau khi publish. Bật immutability/retention lock nếu nền tảng hỗ trợ và bảo vệ audit log khỏi tài khoản workload thông thường.

## 11. Ví dụ metadata liên kết artifact

Đoạn JSON sau minh họa một hồ sơ nội bộ để nối artifact với nguồn, run và môi trường build. Đây là cấu trúc tham khảo, không phải schema bắt buộc của một registry:

```json
{
  "artifact": {
    "name": "service-api",
    "version": "2.8.0",
    "digest": "sha256:<artifact-digest>",
    "registry": "registry.example.invalid/platform/service-api"
  },
  "source": {
    "repository": "https://code.example.invalid/platform/service-api",
    "commit": "<full-commit-sha>",
    "pull_request": "<reviewed-pr-reference>",
    "workflow_revision": "<workflow-commit-sha>"
  },
  "build": {
    "platform": "ci-platform/project",
    "workflow": "release.yml",
    "run_id": "<run-id>",
    "attempt": 2,
    "builder_identity": "<verified-workload-subject>",
    "runner_image_digest": "sha256:<runner-image-digest>",
    "toolchain": "<toolchain-manifest-reference>",
    "started_at": "<UTC-timestamp>"
  },
  "evidence": {
    "sbom_digest": "sha256:<sbom-digest>",
    "provenance_reference": "<signed-attestation-reference>",
    "security_gate": "passed"
  }
}
```

Không ghi access token, secret, private key hoặc dữ liệu cá nhân không cần thiết vào hồ sơ. Giá trị trong dấu ngoặc nhọn là placeholder. Dùng ID thật từ hệ thống nguồn, định dạng thời gian thống nhất và digest được tính từ nội dung artifact thực tế.

## 12. Xác minh quan hệ trước khi promote hoặc deploy

Trước khi đưa artifact từ registry sang môi trường khác, kiểm tra:

1. Digest tải về có khớp digest đã được build và phê duyệt không?
2. Provenance/attestation có chữ ký hợp lệ và subject trỏ đúng digest không?
3. Repository, commit và workflow có thuộc nguồn được phép không?
4. Builder identity có nằm trong allowlist và đáp ứng policy không?
5. Dependency/materials có được xác minh và security gate có đạt không?
6. Run ID/attempt có khớp lần chạy tạo artifact cuối cùng không?
7. Artifact có được tạo từ revision đã review, không phải workspace bẩn hoặc nhánh không tin cậy không?
8. Phê duyệt môi trường và quyền deploy có hợp lệ không?

Nếu một trường bắt buộc thiếu hoặc không xác minh được, dừng promotion và chuyển sang quy trình xử lý ngoại lệ có owner, lý do và thời hạn. Không tự động chấp nhận artifact chỉ vì nó nằm trong registry nội bộ; registry có thể chứa artifact thử nghiệm hoặc artifact do job có quyền rộng ghi vào.

## 13. Liên kết artifact qua các môi trường

Một quy trình phát hành có thể promote cùng một artifact qua development, staging và production. Mỗi lần promote cần ghi một sự kiện riêng nhưng giữ nguyên digest nội dung.

| Sự kiện | Metadata cần lưu |
|---|---|
| Publish | Digest, registry repository, version/tag, source commit, run ID và provenance reference. |
| Deploy development | Digest, môi trường, workflow deploy, thời điểm và kết quả. |
| Promote staging | Digest giữ nguyên, security gate, phê duyệt và trạng thái rollout. |
| Promote production | Digest giữ nguyên, approver, ticket/release reference, deployment identity và kết quả. |
| Rollback | Digest trước/sau, lý do, người phê duyệt, sự cố liên quan và trạng thái phục hồi. |

Nếu cần thay đổi cấu hình giữa các môi trường, quản lý cấu hình như một đầu vào triển khai riêng và ghi revision hoặc digest của cấu hình đó. Không thay artifact bằng một build khác mà vẫn giữ cùng version label. Nếu phải rebuild, tạo digest và provenance mới, sau đó chạy lại các security gate cần thiết.

## 14. Truy vết khi có sự cố hoặc lỗ hổng

Khi phát hiện lỗ hổng trong một commit, dependency hoặc toolchain, nhóm cần tìm nhanh artifact và môi trường bị ảnh hưởng. Ngược lại, khi phát hiện artifact đáng ngờ trong production, nhóm cần lần ngược về commit, workflow và builder đã tạo nó.

### Từ commit đến artifact

- Tìm provenance/materials chứa commit SHA.
- Lấy danh sách artifact digest được tạo từ revision đó.
- Tra cứu registry, tag, SBOM và các lần promote.
- Xác định môi trường nào đã chạy từng digest.
- Đánh giá artifact nào cần chặn, rebuild hoặc rollback.

### Từ artifact đến commit

- Lấy digest từ registry hoặc runtime deployment record.
- Tìm attestation có subject trùng digest.
- Xác minh chữ ký và builder identity.
- Đọc source revision, workflow run/attempt và dependency materials.
- Kiểm tra phê duyệt, security gate và lịch sử thay đổi.
- Nếu không có provenance hoặc digest không khớp, xem artifact là chưa đủ bằng chứng và điều tra theo quy trình sự cố.

Không suy luận nguồn gốc từ tag, tên image hoặc thời điểm tạo file. Những trường đó có thể bị sửa hoặc trùng lặp.

## 15. Quyền truy cập, retention và tính toàn vẹn của metadata

Metadata có giá trị bảo mật vì nó hỗ trợ quyết định phát hành và điều tra. Nếu người có quyền publish artifact cũng có thể sửa provenance hoặc xóa audit log, chuỗi bằng chứng có thể bị phá vỡ.

- Tách quyền build, publish artifact, ký attestation, promote và deploy.
- Giới hạn quyền sửa/xóa tag, manifest, release metadata và attestation.
- Lưu audit log registry và CI ở hệ thống có quyền ghi hạn chế.
- Bảo vệ provenance/attestation bằng chữ ký và lưu bản sao theo retention policy.
- Đặt thời hạn lưu artifact, SBOM, provenance và deployment record phù hợp với vòng đời sản phẩm và yêu cầu kiểm toán.
- Đồng bộ thời gian giữa CI, registry, signing service và hệ thống deploy.
- Không ghi secret vào labels, annotations, build arguments, provenance hoặc log.
- Kiểm tra quyền đọc metadata nhạy cảm và dữ liệu nội bộ liên kết với pull request.

Khi cần xóa artifact, ghi lại ai yêu cầu, lý do, digest và phạm vi. Không xóa bằng chứng cần cho điều tra hoặc nghĩa vụ lưu trữ mà chưa qua quy trình được phê duyệt.

## 16. Các lỗi thường gặp làm đứt chuỗi truy vết

- Chỉ ghi tag release mà không lưu digest.
- Ghi tên nhánh thay cho commit SHA đầy đủ.
- Không phân biệt workflow run với attempt tạo artifact.
- Rebuild từ cùng commit nhưng dùng dependency, runner hoặc toolchain khác mà không ghi nhận.
- Provenance được tạo nhưng không ký hoặc không xác minh builder identity.
- Attestation tham chiếu tag thay vì digest artifact.
- Artifact được sao chép sang registry khác nhưng metadata/provenance không đi cùng hoặc digest bị thay đổi.
- Deploy dùng tag có thể di chuyển nên runtime không chạy đúng nội dung đã phê duyệt.
- Build metadata chứa secret hoặc dữ liệu nhạy cảm.
- Không lưu deployment record nên không thể xác định digest nào đang chạy ở môi trường nào.
- Registry cho phép ghi đè hoặc xóa metadata mà không có audit.

Khắc phục bằng cách xác định trường bắt buộc trong policy, kiểm tra tự động trước publish/promote và từ chối artifact thiếu bằng chứng. Các ngoại lệ cần có owner, thời hạn và biện pháp bù.

## 17. Checklist liên kết artifact với nguồn và môi trường

- [ ] Mỗi artifact có digest bất biến được tính từ nội dung thực tế.
- [ ] Provenance liên kết digest với repository và commit SHA đầy đủ.
- [ ] Pull request, review, code owner và required checks được ghi nhận khi phù hợp.
- [ ] Workflow run ID, attempt, job, trigger và revision workflow được lưu.
- [ ] Builder identity được xác minh; runner image, OS, architecture và toolchain được ghi nhận.
- [ ] Dependency/materials và đầu vào build quan trọng có version/digest.
- [ ] SBOM, provenance và attestation tham chiếu cùng artifact digest.
- [ ] Chữ ký attestation được xác minh theo trust policy.
- [ ] Registry lưu artifact theo digest; tag chỉ dùng làm nhãn tra cứu.
- [ ] Quyền publish, ký, sửa metadata, promote và deploy được tách biệt.
- [ ] Mỗi môi trường deploy ghi digest, workflow, danh tính, phê duyệt và kết quả.
- [ ] Cùng một digest được promote qua các môi trường; rebuild tạo digest/provenance mới.
- [ ] Có thể truy vết từ commit đến artifact/deployment và ngược lại.
- [ ] Retention, audit log và quy trình xóa artifact được quản lý.
- [ ] Không có secret hoặc dữ liệu nhạy cảm không cần thiết trong metadata/provenance.

## 18. Hồ sơ cần lưu cho mỗi lần phát hành

Một bộ hồ sơ phát hành có thể kiểm toán nên gồm:

1. **Nguồn:** repository, commit SHA, pull request, review, tag/release và trạng thái working tree.
2. **Lần chạy:** CI platform, workflow revision, run ID, attempt, trigger, job và thời điểm.
3. **Builder/môi trường:** workload identity, runner image digest, OS, architecture, toolchain và cấu hình build không bí mật.
4. **Materials:** lockfile, dependency đã resolve, image nền, module và digest đầu vào.
5. **Artifact:** tên, version, registry, digest và danh sách file/package được phát hành.
6. **Bằng chứng:** SBOM, provenance, attestation, chữ ký, kết quả test/scan và security gate.
7. **Promotion/deployment:** digest, môi trường, cấu hình triển khai, approver, deployer identity, thời điểm và kết quả.
8. **Ngoại lệ/rollback:** lý do, người phê duyệt, artifact thay thế, digest trước/sau và ticket liên quan.

Rà soát lại khi thay đổi CI platform, cách publish, registry, builder image, định dạng provenance hoặc quy trình deploy. Chuỗi truy vết chỉ có giá trị khi các định danh được nối bằng digest và bằng chứng có thể xác minh, từ commit được review đến lần chạy tạo artifact và môi trường đang sử dụng artifact đó.
