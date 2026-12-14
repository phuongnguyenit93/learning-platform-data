# Chỉ nhận artifact từ nguồn và lần chạy đã được xác minh

Job triển khai thường có quyền thay đổi môi trường production, cập nhật image, chạy migration hoặc điều chỉnh hạ tầng. Nếu job chỉ tải một file có tên đúng, một image tag quen thuộc hoặc một package do workflow trước đó upload, nó có thể triển khai artifact được tạo từ pull request chưa review, workflow bị sửa, runner không tin cậy hoặc một lần chạy thất bại. Tên branch, tên workflow và trạng thái “build succeeded” hiển thị trong file metadata không đủ để chứng minh nguồn gốc.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, deployment phải chỉ nhận artifact khi có thể xác minh nguồn, workflow, lần chạy, builder, digest và các security gate bắt buộc. Quyết định cần dựa trên danh tính được cấp bởi CI control plane và attestation có chữ ký, sau đó đối chiếu với policy của môi trường đích. Artifact phải được tham chiếu bằng digest bất biến; approval cần gắn với chính digest đó. Job triển khai không được tự chọn một tag mutable hoặc tự build lại nội dung sau khi đã kiểm tra.

## 1. Vì sao deployment phải xác minh nguồn và lần chạy?

Artifact có thể đến từ nhiều nguồn trong cùng repository:

- Pull request từ fork hoặc contributor chưa được tin cậy.
- Branch phát triển hoặc branch chưa được bảo vệ.
- Workflow thử nghiệm có quyền và runner khác với release workflow.
- Workflow dispatch do người dùng khởi chạy với input tùy ý.
- Scheduled job hoặc reusable workflow có revision thay đổi.
- Lần chạy lại (rerun) hoặc attempt khác với lần chạy đã được phê duyệt.
- Runner self-hosted có thể đã bị thay đổi hoặc dùng chung giữa các trust tier.
- Registry tag bị ghi đè sau khi scan hoặc approval hoàn tất.

Nếu deployment chỉ kiểm tra package name/version hoặc tag, một artifact không phù hợp có thể được đặt dưới cùng tên. Nếu job kiểm tra provenance nhưng không kiểm tra lần chạy và workflow, một attestation hợp lệ từ workflow thử nghiệm vẫn có thể bị dùng cho production. Nếu approval chỉ gắn với release ticket mà không gắn digest, nội dung có thể bị thay đổi sau khi người phê duyệt xem xét.

Kiểm soát ở deployment là lớp bảo vệ cuối trước khi artifact tác động đến môi trường. Nó phải xác minh độc lập những điều kiện quan trọng thay vì tin vào metadata do producer tự ghi.

## 2. Xác định nguồn artifact được phép

Trước khi viết policy, cần định nghĩa nguồn hợp lệ cho từng service và môi trường. “Cùng tổ chức” hoặc “cùng repository” thường là điều kiện quá rộng.

Một nguồn hợp lệ có thể được xác định bởi:

- Repository/project ID bất biến từ source provider, không chỉ tên hiển thị.
- Tổ chức hoặc tenant sở hữu repository.
- Branch hoặc tag được bảo vệ và quy tắc bảo vệ tương ứng.
- Commit SHA chính xác đã được review và chấp nhận.
- Workflow file path, workflow identity và revision đã được review.
- Reusable workflow/action được pin theo commit hoặc digest đã duyệt.
- Event/trigger được phép, chẳng hạn protected push hoặc release event.
- Builder identity hoặc runner pool thuộc trust tier phù hợp.
- Environment và approval policy áp dụng cho lần phát hành.

Policy nên cho phép các nguồn cụ thể theo service. Ví dụ, production của service-api chỉ nhận artifact từ repository ID đã đăng ký, protected release workflow đã pin revision, protected tag hoặc commit được duyệt và builder pool chuyên dụng. Không chấp nhận một artifact chỉ vì tên package trùng với service.

Nếu repository được đổi tên, chuyển tổ chức hoặc chuyển quyền sở hữu, cần cập nhật policy dựa trên ID và xác minh lại. Không tự động mở rộng trust chỉ vì URL hoặc tên repository mới giống tên cũ.

## 3. Xác minh danh tính của workflow và lần chạy

Một workflow có tên release.yml không tự chứng minh nó là workflow phát hành đáng tin. Attestation và CI control plane cần cho biết workflow nào đã chạy, từ revision nào và trong bối cảnh nào.

Các thuộc tính cần kiểm tra:

| Thuộc tính | Mục đích |
|---|---|
| Repository/project ID | Xác định nguồn code chính xác |
| Source commit SHA | Xác định revision được build |
| Ref và ref protection | Xác nhận branch/tag thuộc policy được bảo vệ |
| Event/trigger | Phân biệt push, release, pull request, dispatch hoặc schedule |
| Workflow identity/path | Xác định workflow chịu trách nhiệm tạo artifact |
| Workflow revision | Xác minh định nghĩa pipeline đã review |
| Reusable workflow/action revision | Tránh phụ thuộc vào phiên bản mutable |
| Run ID và attempt | Liên kết artifact với đúng lần chạy và lần thử |
| Run conclusion | Xác nhận lần chạy kết thúc thành công theo CI control plane |
| Job identity và permissions | Xác định job nào tạo artifact và quyền đã được cấp |
| Builder/runner identity | Xác định môi trường thực thi có nằm trong trust policy |

Deployment cần kiểm tra cả attestation lẫn dữ liệu CI độc lập khi policy yêu cầu. Một producer có thể tự ghi run ID vào metadata; chỉ control plane mới xác nhận run đó tồn tại, thuộc repository nào, workflow revision nào, có thành công hay không và đã chạy dưới event nào.

### 3.1. Rerun và attempt

Một run có thể được chạy lại sau khi thất bại hoặc sau khi một bước được sửa. Không nên giả định mọi attempt của cùng run ID tạo ra cùng artifact. Gắn evidence với attempt cụ thể, digest cụ thể và thời điểm cụ thể.

Nếu CI provider chỉ hiển thị run ID mà không cung cấp attempt trong attestation, cần bổ sung metadata từ control plane hoặc dùng một execution identity duy nhất cho mỗi attempt. Deployment phải biết chính xác artifact nào được kiểm tra và phê duyệt; không chọn “artifact mới nhất của run” nếu có thể có nhiều attempt.

## 4. Xác minh source revision và trạng thái review

Tên branch có thể di chuyển; commit SHA xác định nội dung cụ thể. Deployment policy cần kiểm tra:

- Commit SHA trong provenance khớp commit được CI control plane ghi nhận.
- Commit thuộc repository được phép.
- Ref tại thời điểm build là ref được bảo vệ theo policy.
- Commit đã đáp ứng yêu cầu review, status check và merge policy.
- Workflow definition tại commit đó đã được review và không đến từ một thay đổi chưa được chấp nhận.
- Submodule, generated source hoặc source từ repository phụ cũng được ghi nhận nếu ảnh hưởng artifact.

Không suy ra commit đã review chỉ vì artifact được build từ main. Cần xác minh branch protection và trạng thái merge tại thời điểm build. Với release tag, kiểm tra tag trỏ tới commit nào, tag có được bảo vệ/ký theo policy không và liệu tag có bị di chuyển sau khi tạo hay không.

## 5. Ràng buộc artifact với digest cuối cùng

Artifact phải được định danh bằng digest của nội dung thực tế sẽ triển khai. Tên file, version, package coordinate hoặc image tag chỉ là tham chiếu dễ đọc và có thể thay đổi.

Quy trình:

1. Producer hoàn tất mọi bước build, đóng gói, ký nhúng và xử lý cuối.
2. Tính digest của package/image cuối.
3. Tạo provenance/attestation có subject là digest đó.
4. Publish artifact vào registry được kiểm soát.
5. Deployment tải đúng object theo digest.
6. Deployment hoặc verifier tính lại digest và so sánh với subject trong evidence.
7. Ghi digest thực tế vào deployment record.

Với OCI image, dùng digest của manifest hoặc index được triển khai, không chỉ dùng tag như stable hoặc latest. Với archive, installer hoặc binary, dùng hash của file cuối. Nếu registry hoặc promotion service repackage artifact, digest mới cần evidence mới hoặc một statement chuyển đổi có thể kiểm chứng.

Không rebuild trong deployment job rồi dùng provenance của build trước. Build mới tạo ra digest mới và cần chạy lại các gate, ký và tạo provenance cho chính artifact đó.

## 6. Xác minh provenance và chữ ký theo trust policy

Một attestation có chữ ký hợp lệ chưa đủ. Verifier cần kiểm tra:

- Chữ ký hợp lệ theo trust root được phê duyệt.
- Issuer và signer identity được phép tạo provenance cho service/môi trường.
- Subject digest trùng artifact đang được tải.
- Repository, commit, ref, event và workflow revision đáp ứng policy.
- Builder identity thuộc pool hoặc service được phép.
- Materials/dependencies quan trọng được ghi nhận và không vi phạm policy.
- Invocation/parameters không chứa cấu hình hoặc input bị cấm.
- Timestamp, certificate và trạng thái thu hồi phù hợp.
- Attestation không bị phát hành từ job test, pull request hoặc runner không tin cậy.

Chữ ký chứng minh statement được ký bởi một identity cụ thể và không bị thay đổi theo cơ chế ký. Nó không tự chứng minh signer có thẩm quyền, source đã được review hoặc artifact không có lỗ hổng. Trust policy phải xác định signer nào được phép tạo loại evidence nào.

Nếu thiếu provenance bắt buộc, subject digest không khớp hoặc signer không được phép, deployment phải fail closed hoặc đưa artifact vào quarantine. Không tự động bỏ qua kiểm tra vì registry artifact có tên đúng.

## 7. Kiểm tra security gate gắn với đúng artifact

Deployment nên xác minh rằng các gate bắt buộc đã chạy trên cùng digest:

- Vulnerability scan với SBOM/inventory của artifact cuối.
- Malware/file scan trên package/image cuối.
- Secret scan để tránh credential bị đóng gói.
- License/policy check theo thành phần thực tế.
- Signature và provenance verification.
- Kiểm tra package structure, image configuration và runtime policy.
- Test/quality gate cần thiết theo loại service.
- Approval/change record cho môi trường đích.

Mỗi kết quả cần ghi digest đầu vào, scanner/tool version, policy version, thời điểm và quyết định. Kết quả scan của binary trung gian không tự áp dụng cho package đã được ký nhúng hoặc repack. Nếu digest thay đổi sau gate, cần chạy lại các kiểm tra liên quan.

Một trạng thái “pipeline green” tổng quát không đủ nếu không thể truy ngược từng gate về đúng artifact. Deployment verifier cần xác nhận các evidence record cùng tham chiếu một digest và còn hiệu lực theo policy.

## 8. Gắn approval với digest, môi trường và thời điểm

Approval là quyết định cho phép một hành động cụ thể. Nếu approval chỉ ghi “đồng ý release version 2.4”, nội dung có thể bị thay đổi sau khi người phê duyệt xem xét.

Approval record nên liên kết:

- Artifact digest và package/image coordinate.
- Source commit và provenance reference.
- Environment đích, chẳng hạn staging hoặc production.
- Change/request ID và phạm vi triển khai.
- Người phê duyệt hoặc approval group.
- Thời điểm, policy version và kết quả kiểm tra trước approval.
- Deployment window hoặc điều kiện hết hiệu lực nếu có.

Nếu artifact digest, environment hoặc phạm vi thay đổi, approval cũ không tự động áp dụng. Với triển khai khẩn cấp, quy trình break-glass phải có identity riêng, lý do, thời hạn, audit và review sau sự kiện.

## 9. Tách build identity khỏi deployment identity

Builder tạo artifact; deployment identity đưa artifact đã xác minh vào môi trường. Tách hai vai trò giảm khả năng một job build bị chiếm quyền có thể tự phát hành hoặc triển khai trực tiếp.

**Builder identity** thường có quyền:

- Đọc source và dependency đã được phép.
- Tạo artifact trong vùng build/test hoặc release candidate.
- Gửi provenance/attestation đến evidence store theo policy.
- Không có quyền sửa production hoặc cấp quyền deploy.

**Deployment identity** thường có quyền:

- Đọc artifact đã phát hành theo digest.
- Đọc provenance, signature, SBOM và gate result.
- Yêu cầu verifier/policy engine đánh giá.
- Triển khai đúng artifact vào đúng environment.
- Không có quyền sửa artifact hoặc thay evidence.

Không dùng một service account chung vừa build, ký, promote và deploy nếu không có ranh giới quyền rõ ràng. Nếu nền tảng cần một workflow điều phối, hãy tách job và cấp identity theo từng bước, dùng token ngắn hạn và quyền tối thiểu.

## 10. Kiểm soát input và trigger của deployment workflow

Deployment workflow thường nhận input như package name, digest, environment, version hoặc release channel. Nếu các giá trị này đến trực tiếp từ pull request, webhook không xác thực hoặc người dùng không có quyền, workflow có thể bị điều hướng sang artifact hoặc môi trường ngoài policy.

Các kiểm soát:

- Chỉ nhận trigger được phép từ protected ref, release event hoặc deployment controller được xác thực.
- Xác thực người yêu cầu và quyền triển khai environment.
- Không tin input artifact coordinate/digest nếu chưa tra cứu và xác minh từ nguồn control plane.
- Allowlist repository, package namespace, registry và environment.
- Validate định dạng digest và từ chối tag mutable khi policy yêu cầu digest.
- Không dùng string interpolation của input không tin cậy trong shell command.
- Không cho pull request thay đổi environment protection hoặc deployment policy.
- Ghi lại actor, event, input đã chuẩn hóa và quyết định policy.

Nếu workflow dùng reusable workflow hoặc action để deploy, pin revision và kiểm tra nguồn phát hành. Một action được gọi bằng tag mutable có thể thay đổi hành vi mà không cần sửa workflow của repository.

## 11. Thứ tự kiểm tra trước khi cấp deployment credential

Không nên cấp production credential ngay khi job bắt đầu rồi mới kiểm tra artifact. Thực hiện các bước không cần quyền đặc biệt trước:

1. Xác thực actor, event, repository và environment request.
2. Tra cứu run/job trong CI control plane.
3. Kiểm tra source ref, commit, workflow revision, run conclusion và attempt.
4. Tải artifact theo digest từ registry được phép.
5. Xác minh digest, signature, provenance và builder identity.
6. Xác minh SBOM, scan result, policy và approval gắn với digest.
7. Kiểm tra deployment target và quyền của identity.
8. Chỉ sau khi policy đạt mới cấp token/credential ngắn hạn cho deployment.
9. Triển khai theo digest và ghi deployment record.
10. Thu hồi token/session sau khi hoàn tất hoặc khi job thất bại.

Credential có thể được cấp qua workload identity/OIDC với audience và subject ràng buộc. Không lưu token dài hạn trong workspace hoặc artifact. Nếu một gate thất bại, job không được nhận quyền ghi production.

## 12. Ví dụ policy xác minh trước triển khai

Đoạn dưới đây là pseudocode mô tả các điều kiện; tên trường và API cần ánh xạ theo CI provider, attestation format và deployment platform thực tế.

~~~text
INPUT:
  requested_environment
  artifact_digest
  producer_run_reference

REQUIRE:
  request.actor is authorized for requested_environment
  request.event is an allowed deployment trigger
  producer_run exists in the CI control plane
  producer_run.repository_id is the approved repository
  producer_run.conclusion == SUCCESS
  producer_run.source_commit == attestation.source_commit
  producer_run.workflow_revision is approved
  producer_run.ref is protected and allowed
  producer_run.event_type is allowed for release
  producer_run.attempt matches the artifact evidence
  artifact_digest == attestation.subject.digest
  signature verifies under the approved trust policy
  attestation.builder_identity is approved
  required materials and security gates reference artifact_digest
  approval.artifact_digest == artifact_digest
  approval.environment == requested_environment

ONLY THEN:
  issue short-lived deployment identity
  deploy artifact by immutable digest
  record actual deployed digest and result
OTHERWISE:
  deny deployment and preserve verification evidence
~~~

Đây là mô hình logic, không phải một lệnh có thể chạy nguyên trạng. Cần xác định cách xử lý rerun, nhiều attestation, nhiều platform manifest, certificate revocation và policy version. Khi một trường bắt buộc không có hoặc không thể xác minh, không tự suy đoán giá trị.

## 13. Ví dụ workflow triển khai theo digest

Ví dụ YAML sau minh họa tách bước xác minh khỏi bước triển khai. Action và command là placeholder; cần dùng công cụ đã review, pin revision và enforce policy ở service độc lập.

~~~yaml
jobs:
  verify:
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify producer run and artifact evidence
        run: ./ci/verify-deployment-input.sh
        env:
          ARTIFACT_DIGEST: INPUT_ARTIFACT_DIGEST
          PRODUCER_RUN_ID: INPUT_PRODUCER_RUN_ID

  deploy:
    needs: verify
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/exchange-deployment-identity.sh
      - name: Deploy verified image
        run: ./ci/deploy-by-digest.sh
        env:
          IMAGE_REF: registry.example.invalid/service@INPUT_ARTIFACT_DIGEST
~~~

Ví dụ này chỉ có ý nghĩa nếu verify-deployment-input.sh kiểm tra input với CI control plane, attestation, registry và approval; kết quả verify không thể bị thay bởi job không tin cậy; deployment identity chỉ được cấp sau khi policy đạt. Trong thực tế, nên truyền kết quả xác minh qua output có integrity hoặc policy service, không dựa vào biến môi trường do cùng job có thể sửa.

Không lấy producer_run_id hoặc artifact_digest từ input tùy ý rồi tin chúng. Xác thực rằng run ID thuộc repository/workflow/ref được phép và artifact digest là output thực tế của attempt tương ứng.

## 14. Xử lý khi nguồn hoặc lần chạy không hợp lệ

Các trường hợp cần từ chối hoặc quarantine:

- Artifact được tạo từ pull request/fork trong khi production chỉ chấp nhận protected release workflow.
- Repository ID, commit hoặc workflow revision không khớp allowlist.
- Run thất bại, bị hủy hoặc attempt không phải attempt tạo artifact được phê duyệt.
- Builder identity không nằm trong trust policy hoặc runner integrity chưa được xác minh.
- Attestation thiếu, chữ ký sai, signer không được phép hoặc subject digest không khớp.
- Artifact được tải theo tag mutable và không thể xác định digest thực tế.
- Scan/SBOM/provenance tham chiếu digest khác.
- Approval gắn với digest hoặc environment khác.
- Artifact được copy/repack sau gate mà không có evidence mới.
- Deployment input hoặc trigger đến từ actor/event không được phép.

Khi từ chối:

1. Không cấp hoặc thu hồi deployment credential nếu đã cấp.
2. Ghi lý do, policy rule, run ID, digest và evidence liên quan.
3. Quarantine artifact nếu có dấu hiệu bị thay đổi hoặc nguồn không rõ.
4. Thông báo cho owner của workflow/build và security team theo policy.
5. Điều tra nếu sai lệch có thể chỉ ra runner, registry hoặc identity bị xâm nhập.
6. Yêu cầu build lại hoặc tạo evidence đúng từ nguồn tin cậy.

Không tạo ngoại lệ chỉ để tránh gián đoạn. Nếu có quy trình break-glass, cần người có thẩm quyền, phạm vi rất hẹp, thời hạn, biện pháp giảm thiểu và audit sau triển khai.

## 15. Ghi nhận deployment để có thể kiểm toán

Sau triển khai, cần biết chính xác artifact nào đã chạy và ai đã cho phép hành động. Deployment record nên có:

- Service, environment và deployment target.
- Artifact/package/image coordinate và digest thực tế.
- Source repository ID, commit SHA và workflow revision.
- Producer run ID, attempt, job ID và builder identity.
- Provenance/attestation reference và signer identity.
- Digest của SBOM và security gate result/policy version.
- Approval/change request, actor và thời điểm.
- Deployment identity/principal và scope được cấp.
- Kết quả rollout, thời điểm bắt đầu/kết thúc và trạng thái.
- Rollback reference nếu triển khai bị đảo ngược.

Gửi record đến audit system độc lập với runner và ứng dụng. Không chỉ lưu tag production hoặc version string. Với triển khai nhiều kiến trúc, ghi digest của từng platform manifest thực tế được chạy hoặc digest index cùng mapping platform theo cơ chế của registry/runtime.

## 16. Rollback cũng phải dùng artifact đã xác minh

Rollback là một deployment đặc quyền khác. Không kéo một image tag cũ rồi giả định đó là bản trước đáng tin. Cần:

- Xác định digest đã chạy trước đó từ deployment record.
- Kiểm tra artifact đó vẫn còn trong trusted release registry.
- Xác minh signature, provenance và trạng thái policy hiện tại.
- Xác nhận không có incident hoặc advisory khiến artifact cũ không còn được phép sử dụng.
- Approval rollback gắn với digest và environment.
- Ghi lại digest thực tế sau rollback.

Nếu artifact trước đó không còn bằng chứng hoặc đã bị thu hồi, build/release một bản sửa đã được xác minh thay vì dùng lại một tag không rõ nội dung.

## 17. Phát hiện việc triển khai artifact sai nguồn

Theo dõi:

- Deployment không có producer run ID hoặc provenance reference.
- Run ID không tồn tại hoặc thuộc repository/workflow khác.
- Production deploy nhận artifact từ pull request/fork hoặc branch không được bảo vệ.
- Digest trong attestation, registry và deployment record không khớp.
- Một artifact được ký bởi signer không được phép hoặc builder lạ.
- Approval không tham chiếu digest thực tế.
- Deployment identity được cấp trước khi gate hoàn tất.
- Một workflow/action revision mutable được dùng trong release path.
- Tag bị di chuyển sau approval hoặc artifact bị ghi đè.
- Deployment record không có commit, run attempt hoặc actor.

Đặt cảnh báo khi có deploy bị từ chối, mismatch hoặc thiếu evidence. Nếu deploy đã thành công nhưng sau đó phát hiện nguồn không hợp lệ, xác định digest đang chạy, cô lập quyền tiếp theo và mở incident theo quy trình.

## 18. Checklist chỉ nhận artifact từ nguồn và lần chạy đã xác minh

- [ ] Repository/project ID, source commit và ref được xác minh từ nguồn tin cậy.
- [ ] Branch/tag protection và trạng thái review phù hợp với policy.
- [ ] Workflow identity, path, revision và reusable workflow/action revision được pin.
- [ ] Event/trigger được phép; pull request/fork không thể phát hành vào production.
- [ ] Run ID, attempt, job và conclusion được xác minh qua CI control plane.
- [ ] Builder/runner identity thuộc trust tier được chấp nhận.
- [ ] Artifact được lấy theo digest bất biến và digest được tính/đối chiếu lại.
- [ ] Signature và provenance có signer identity được phép, subject digest đúng.
- [ ] SBOM, scan result và security gate tham chiếu đúng digest cuối.
- [ ] Approval gắn với artifact digest, environment và change scope.
- [ ] Build identity và deployment identity được tách; quyền deploy chỉ cấp sau gate.
- [ ] Deployment dùng digest, không rebuild hoặc chọn tag mutable sau xác minh.
- [ ] Token/credential triển khai ngắn hạn, scope hẹp và được thu hồi sau job.
- [ ] Deployment record lưu digest thực tế, producer run, commit, signer, approver và actor.
- [ ] Có quy trình từ chối, quarantine, điều tra, rebuild và rollback bằng artifact đã xác minh.

## Kết luận

Deployment đặc quyền chỉ nên nhận artifact có nguồn và lần chạy được xác minh. Điều đó đòi hỏi kiểm tra repository ID, commit, ref, workflow revision, event, run/attempt, builder identity, provenance, chữ ký, digest và security gate bằng các nguồn tin cậy. Approval phải gắn với digest và environment cụ thể; deployment identity chỉ được cấp sau khi policy đạt. Khi triển khai theo digest bất biến và ghi lại producer run cùng artifact thực tế, tổ chức có thể truy vết ai tạo ra package, lần chạy nào tạo nó và vì sao môi trường đích được phép nhận. Artifact thiếu evidence hoặc không khớp phải bị từ chối/quarantine cho đến khi được xác minh hoặc build lại từ nguồn tin cậy.
