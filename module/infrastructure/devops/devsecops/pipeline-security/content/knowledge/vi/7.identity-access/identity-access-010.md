# Truy vết hành động đến đúng lần chạy thay vì chỉ một tài khoản dùng chung

Trong pipeline CI/CD, nhiều lần build và triển khai có thể cùng sử dụng một tài khoản dịch vụ hoặc một workload role. Nếu nhật ký chỉ ghi “service account đã publish package” hoặc “tài khoản deploy đã cập nhật production”, nhóm điều tra sẽ khó xác định lần chạy nào thực hiện hành động, ai khởi tạo hoặc phê duyệt, mã nguồn nào được sử dụng và artifact nào đã được triển khai. Một tài khoản dùng chung cho biết principal nào có quyền, nhưng không đủ để giải thích ngữ cảnh của từng lần thực thi.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, mỗi hành động nhạy cảm cần được liên kết với một lần chạy cụ thể, job, workflow revision, commit, danh tính workload, tài nguyên đích và artifact digest. Mục tiêu là tạo được chuỗi truy vết từ người hoặc sự kiện khởi tạo, qua lần chạy CI/CD và credential được cấp, đến thay đổi cuối cùng trong registry hoặc môi trường triển khai. Chuỗi này hỗ trợ kiểm toán, điều tra sự cố, phát hiện lạm dụng và chứng minh quy trình phát hành đã tuân thủ policy.

## 1. Vì sao ghi nhận tài khoản là chưa đủ?

Một service account có thể được nhiều workflow hoặc nhiều lần chạy sử dụng. Ví dụ, một bot có quyền ghi package vào registry được gọi bởi pipeline kiểm thử, pipeline phát hành và tác vụ khẩn cấp. Log phía registry có thể chỉ hiện cùng một tên tài khoản cho mọi lần ghi. Khi package bị thay thế, nhóm không thể phân biệt lần ghi nào đến từ workflow nào nếu thiếu metadata liên kết.

Những câu hỏi điều tra cần trả lời:

- Ai hoặc sự kiện nào đã khởi tạo lần chạy?
- Người nào đã review hoặc phê duyệt hành động có rủi ro?
- Workflow nào và revision nào đã được nạp?
- Lần chạy, attempt và job cụ thể nào thực hiện hành động?
- Source repository, ref và commit SHA nào đã được checkout?
- Workload identity hoặc service account nào đã nhận quyền?
- Token được cấp cho audience và role nào, trong khoảng thời gian nào?
- Tài nguyên, package, artifact hoặc environment nào bị tác động?
- Kết quả là thành công, thất bại hay bị từ chối?

Nếu thiếu các thông tin này, log có thể chứng minh tài khoản có hành động nhưng không đủ để quy hành động về một lần chạy xác định. Việc dùng một tài khoản chung cũng làm tăng nguy cơ nhầm lẫn khi xoay vòng credential hoặc thu hồi quyền.

## 2. Phân biệt các chủ thể trong một lần chạy

Một lần triển khai thường liên quan đến nhiều chủ thể. Không nên gộp tất cả vào một trường “user” hoặc “account”.

| Chủ thể | Ý nghĩa | Bằng chứng cần lưu |
|---|---|---|
| Người khởi tạo (initiator) | Người hoặc hệ thống tạo sự kiện bắt đầu workflow | User/actor ID, event type, thời điểm và nguồn sự kiện |
| Người phê duyệt (approver) | Người xác nhận release hoặc environment gate | User ID, quyết định, thời điểm, lý do và đối tượng được phê duyệt |
| Workflow/run | Một lần thực thi định nghĩa pipeline | Repository, workflow path/revision, run ID, attempt và event |
| Job/runner | Đơn vị thực thi cụ thể trong lần chạy | Job ID/name, runner identity, runner group/image và thời gian |
| Workload identity | Danh tính tạm thời đại diện cho job | Issuer, subject, audience, claim liên quan và thời hạn token |
| Service account/role | Principal hoặc quyền được hệ thống đích sử dụng | Principal ID, role, scope và policy đã áp dụng |
| Artifact/resource | Đối tượng bị tạo hoặc thay đổi | Artifact digest, package/version, resource ID và environment |

Người khởi tạo không nhất thiết là người phê duyệt; người phê duyệt cũng không phải principal trực tiếp gọi API. Job có thể nhận workload identity, rồi được ánh xạ sang service principal ở cloud. Log cần giữ từng mối liên hệ này để phân biệt trách nhiệm của con người và hoạt động tự động.

## 3. Tạo khóa truy vết cho từng lần chạy

Nền tảng CI/CD thường cung cấp run ID hoặc build ID. Hãy dùng định danh do nền tảng tạo làm khóa chính để liên kết các log của lần chạy. Không tự tạo một ID ngẫu nhiên rồi bỏ qua ID nền tảng, vì hệ thống registry, cloud hoặc CI provider có thể không biết cách tra cứu ID đó.

Một bản ghi truy vết có thể bao gồm:

| Trường | Ví dụ nội dung | Mục đích |
|---|---|---|
| platform | Tên CI provider | Xác định hệ thống phát hành ID |
| repository_id | ID repository ổn định | Phân biệt repository cùng tên hoặc đổi tên |
| run_id | ID lần chạy | Liên kết sự kiện và run trong CI |
| run_attempt | Số lần chạy lại | Phân biệt lần chạy ban đầu và retry |
| job_id / job_name | ID hoặc tên job | Xác định job thực hiện hành động |
| workflow_ref / workflow_sha | Đường dẫn và revision workflow | Xác định logic điều phối |
| source_sha | Commit được checkout | Xác định mã nguồn thực tế |
| actor_id / approver_id | ID người khởi tạo/phê duyệt | Truy vết trách nhiệm con người |
| workload_subject | Subject của workload identity | Liên kết job với principal tạm thời |
| target_resource | Registry, package hoặc environment | Xác định đối tượng được tác động |
| artifact_digest | Digest của artifact | Xác định nội dung chính xác |
| operation / result | Publish, deploy, success/denied | Giải thích hành động và kết quả |

Run ID thường không đủ để phân biệt từng job hoặc từng attempt. Hãy kết hợp run ID với attempt, job ID và step/action nếu cần mức chi tiết đó. Nếu một lần chạy có nhiều artifact, lưu từng digest và quan hệ với job tạo ra chúng.

Không dùng timestamp hoặc tên branch làm khóa duy nhất. Nhiều job có thể chạy đồng thời; branch có thể thay đổi; tên workflow hoặc service account có thể được tái sử dụng. Định danh ổn định và các quan hệ giữa chúng mới tạo được chuỗi truy vết đáng tin.

## 4. Liên kết danh tính với lần chạy bằng claim và metadata

Workload identity có thể mang claim mô tả repository, ref, workflow hoặc lần chạy. Khi dùng OIDC federation, dịch vụ đích nên xác minh issuer, audience và các claim phù hợp trước khi cấp quyền. Nếu nền tảng cung cấp run ID, run attempt, workflow identity hoặc environment claim, có thể ghi nhận chúng để liên kết sự kiện cấp token với CI run.

Các nguyên tắc:

- Dùng issuer được cấu hình và tin cậy; kiểm tra chữ ký token theo metadata của issuer.
- Giới hạn audience cho dịch vụ nhận token.
- Kiểm tra repository/project, branch/tag, workflow và environment theo policy.
- Ghi nhận subject và các claim cần thiết trong audit event, không ghi token JWT nguyên vẹn.
- Liên kết sự kiện cấp credential với run ID, attempt và job ID khi nền tảng hỗ trợ.
- Cấp role theo nhu cầu của job và giới hạn thời hạn credential.

Claim trong token là bằng chứng do issuer phát hành, nhưng cần đánh giá issuer và trust policy. Một claim cho biết job đến từ repository cụ thể không tự chứng minh source đã được review hoặc artifact an toàn. Dịch vụ đích vẫn cần kiểm tra điều kiện phát hành, digest và provenance theo policy.

## 5. Ví dụ ghi metadata lần chạy trong GitHub Actions

GitHub Actions cung cấp các biến môi trường mặc định như GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT, GITHUB_JOB, GITHUB_REPOSITORY_ID, GITHUB_SHA, GITHUB_REF, GITHUB_WORKFLOW_REF, GITHUB_WORKFLOW_SHA, GITHUB_ACTOR và GITHUB_EVENT_NAME. Có thể đưa các trường không nhạy cảm này vào metadata của artifact hoặc bản ghi triển khai.

Ví dụ sau minh họa cách ghi metadata vào file để đính kèm cùng kết quả build. File chỉ chứa thông tin định danh; không đưa token, secret hoặc toàn bộ payload sự kiện vào artifact.

~~~yaml
steps:
  - name: Record CI execution context
    shell: bash
    run: |
      mkdir -p build-metadata
      {
        printf 'repository_id=%s\n' "$GITHUB_REPOSITORY_ID"
        printf 'repository=%s\n' "$GITHUB_REPOSITORY"
        printf 'run_id=%s\n' "$GITHUB_RUN_ID"
        printf 'run_attempt=%s\n' "$GITHUB_RUN_ATTEMPT"
        printf 'job=%s\n' "$GITHUB_JOB"
        printf 'workflow_ref=%s\n' "$GITHUB_WORKFLOW_REF"
        printf 'workflow_sha=%s\n' "$GITHUB_WORKFLOW_SHA"
        printf 'source_sha=%s\n' "$GITHUB_SHA"
        printf 'ref=%s\n' "$GITHUB_REF"
        printf 'actor=%s\n' "$GITHUB_ACTOR"
        printf 'event=%s\n' "$GITHUB_EVENT_NAME"
      } > build-metadata/execution-context.txt
~~~

Đây là metadata hỗ trợ truy vết, không phải attestation có chữ ký. File do job tạo có thể bị sửa bởi mã chạy trong cùng job. Với release cần mức bảo đảm cao, hãy tạo provenance hoặc attestation bằng builder identity đáng tin cậy, ký hoặc xác thực theo nền tảng, và liên kết metadata với artifact digest.

Trong một số trường hợp, GITHUB_ACTOR và GITHUB_TRIGGERING_ACTOR có thể khác nhau, chẳng hạn khi run được khởi chạy lại bởi người khác. Nếu cần phân biệt người tạo run ban đầu và người thao tác retry, ghi nhận cả hai theo khả năng nền tảng. Không coi actor là người đã phê duyệt environment; sự kiện phê duyệt cần được lấy từ audit log của environment hoặc hệ thống quản lý release.

## 6. Liên kết log CI/CD với cloud, registry và hệ thống triển khai

Một lần chạy có thể phát sinh log ở nhiều hệ thống. CI provider ghi workflow/job; identity provider ghi token exchange; cloud ghi API call; registry ghi push/pull package; hệ thống triển khai ghi thay đổi environment. Nếu mỗi hệ thống dùng một tên tài khoản chung và không lưu run metadata, việc nối các sự kiện sẽ rất khó.

Thiết kế liên kết nên theo hướng:

1. CI ghi run ID, attempt, job ID, repository, workflow revision và source SHA.
2. Workload identity mang các claim đã được trust policy xác minh; sự kiện token exchange được ghi lại cùng principal và role được cấp.
3. Job truyền correlation metadata không nhạy cảm vào request hoặc deployment annotation nếu API hỗ trợ.
4. Registry lưu actor/principal, package, version, digest và metadata nguồn phát hành.
5. Hệ thống triển khai lưu artifact digest, environment, deployment ID, workload principal và run reference.
6. Audit platform tập trung liên kết các bản ghi theo ID ổn định và khoảng thời gian.

Không phải API nào cũng hỗ trợ custom metadata. Trong trường hợp đó, dùng principal riêng theo workload hoặc environment, lưu sự kiện token exchange và liên kết bằng request ID, resource ID, timestamp cùng run ID ở phía CI. Ghi rõ giới hạn của mối liên kết để người điều tra không suy diễn rằng hai sự kiện cùng thời điểm chắc chắn thuộc một run.

## 7. Dùng correlation ID đúng cách

Correlation ID là định danh được truyền qua nhiều thành phần để liên kết các log thuộc cùng một hoạt động. Nó có thể là run ID kết hợp attempt, hoặc một ID riêng được tạo ở đầu luồng và truyền theo request. Correlation ID không thay thế danh tính đã xác thực và không được dùng như credential.

Quy tắc sử dụng:

- Ưu tiên ID ổn định từ CI provider; nếu cần ID riêng, giữ quan hệ với run ID gốc.
- Đưa correlation ID vào deployment annotation, request metadata hoặc log field khi hệ thống hỗ trợ.
- Không cho input của người dùng tùy ý ghi đè correlation ID đã được hệ thống xác thực.
- Không đặt secret, token hoặc thông tin cá nhân nhạy cảm bên trong ID.
- Dùng thêm trace ID/span ID cho tracing phân tán nếu cần, nhưng giữ riêng quan hệ với run/job identity.
- Không dùng correlation ID để quyết định quyền truy cập; authorization phải dựa trên danh tính và policy đã xác minh.

Một ID do job tự ghi vào log có thể bị mã độc giả mạo. Với hành động nhạy cảm, hệ thống nhận cần lấy principal từ xác thực của request, còn correlation metadata chỉ giúp liên kết request với run. Nếu có thể, dịch vụ đích nên lưu cả principal đã xác minh và correlation ID do CI cấp.

## 8. Truy vết phê duyệt và triển khai production

Đối với production, cần phân biệt ít nhất bốn sự kiện: tạo release, phê duyệt, cấp workload credential và thực hiện deploy. Chúng có thể do các chủ thể khác nhau đảm nhiệm.

Bản ghi phê duyệt nên gồm:

- Người phê duyệt và ID người dùng.
- Environment hoặc phạm vi triển khai.
- Artifact digest hoặc release reference được phê duyệt.
- Run ID, workflow hoặc deployment request liên quan.
- Thời điểm, quyết định và lý do nếu có.

Bản ghi triển khai nên gồm:

- Workload principal và role đã sử dụng.
- Run ID, attempt, job ID và workflow revision.
- Source commit và artifact digest thực tế.
- Environment, resource/deployment ID và kết quả.
- Thời điểm bắt đầu/kết thúc và correlation/request ID.

Gắn phê duyệt với artifact digest giúp tránh trường hợp phê duyệt một tên tag rồi tag bị di chuyển sang nội dung khác. Nếu artifact thay đổi sau khi phê duyệt, cần yêu cầu xác minh hoặc phê duyệt lại theo policy.

## 9. Bảo vệ chất lượng và tính toàn vẹn của audit trail

Audit trail chỉ hữu ích nếu dữ liệu đầy đủ, nhất quán và khó bị sửa đổi. Các rủi ro thường gặp:

- Job có quyền sửa hoặc xóa log của chính nó.
- Log chỉ lưu tên service account mà thiếu run/job metadata.
- Retry ghi đè kết quả của attempt trước.
- Nhiều repository dùng chung một principal khiến không thể quy hành động về nguồn cụ thể.
- Artifact hoặc deployment record không lưu digest.
- Thời gian giữa CI, cloud và registry không đồng bộ.
- Correlation ID do input bên ngoài kiểm soát và có thể bị giả mạo.

Các biện pháp:

- Gửi audit log đến hệ thống tập trung với quyền ghi riêng; job không có quyền xóa hoặc sửa log đã nhận.
- Giữ log theo chính sách lưu trữ và yêu cầu điều tra/tuân thủ.
- Đồng bộ thời gian của runner và hệ thống nhận log.
- Ghi riêng mỗi run attempt, job và deployment; không ghi đè sự kiện cũ.
- Dùng principal riêng theo ứng dụng, môi trường hoặc chức năng khi cần giảm sự nhập nhằng.
- Kiểm tra định kỳ khả năng truy vấn từ deployment ID ngược về run, commit, workflow và approver.
- Không ghi secret thô, token JWT, khóa riêng hoặc payload có dữ liệu nhạy cảm vào log.

## 10. Ví dụ cấu trúc bản ghi triển khai

Một bản ghi có cấu trúc có thể dùng JSON hoặc định dạng log chuẩn của tổ chức. Ví dụ dưới đây là dữ liệu minh họa; các giá trị định danh phải lấy từ hệ thống thực tế.

~~~json
{
  "event": "deployment.completed",
  "platform": "ci-provider",
  "repository_id": "repository-id",
  "repository": "organization/application",
  "run_id": "run-id",
  "run_attempt": 2,
  "job_id": "deploy-job-id",
  "workflow_ref": "organization/application/.github/workflows/release.yml@refs/heads/main",
  "workflow_sha": "workflow-commit-sha",
  "source_sha": "source-commit-sha",
  "actor_id": "initiating-user-id",
  "approver_id": "approving-user-id",
  "workload_subject": "verified-workload-subject",
  "service_principal": "deployment-principal-id",
  "environment": "production",
  "artifact_digest": "sha256:artifact-digest",
  "deployment_id": "target-deployment-id",
  "correlation_id": "run-id-attempt-job-id",
  "result": "success"
}
~~~

Không phải mọi hệ thống đều có đủ các trường trên. Có thể dùng null hoặc bỏ trường không được cung cấp; không tự suy ra actor, approver hoặc workload subject. Tách rõ dữ liệu do CI phát hành, dữ liệu do identity provider xác minh và dữ liệu do dịch vụ đích ghi nhận. Điều này giúp người điều tra biết trường nào là bằng chứng có nguồn gốc và trường nào chỉ là metadata do job truyền vào.

## 11. Checklist kiểm tra khả năng truy vết

- [ ] Mỗi workflow run có ID nền tảng, attempt và repository ID được ghi lại.
- [ ] Mỗi hành động nhạy cảm liên kết được với job ID và workflow revision.
- [ ] Source ref và commit SHA thực tế được checkout được ghi nhận.
- [ ] Người khởi tạo và người phê duyệt được ghi riêng.
- [ ] Workload identity, issuer, subject, audience và role được lưu theo khả năng nền tảng.
- [ ] Service principal hoặc tài khoản dịch vụ được ánh xạ đến run/job liên quan.
- [ ] Artifact digest được ghi trong publish và deployment record.
- [ ] Registry và cloud audit log giữ principal, resource, operation, request ID và kết quả.
- [ ] Correlation ID được truyền xuyên hệ thống nhưng không dùng thay credential hoặc authorization.
- [ ] Retry và từng attempt được lưu riêng, không ghi đè lịch sử.
- [ ] Audit log được gửi đến nơi lưu trữ có quyền ghi/xóa tách biệt và đồng bộ thời gian.
- [ ] Có thể truy vấn ngược từ deployment ID đến approver, run, commit, workflow và artifact.

## Kết luận

Truy vết đến đúng lần chạy đòi hỏi nhiều hơn tên tài khoản hoặc service account. Pipeline cần ghi nhận người khởi tạo, người phê duyệt, workflow run, attempt, job, source commit, workload identity, principal ở hệ thống đích và artifact digest. Correlation ID giúp liên kết log giữa CI, identity provider, registry và môi trường triển khai, nhưng quyền truy cập vẫn phải dựa trên danh tính đã xác thực và policy. Khi audit trail được lưu riêng, không bị job tự sửa và có đủ định danh ổn định, nhóm có thể xác định chính xác lần chạy nào đã tạo hoặc triển khai artifact, ai đã phê duyệt và tài khoản tự động nào đã thực hiện hành động.
