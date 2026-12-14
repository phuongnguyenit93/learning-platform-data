# Liên kết log, artifact, báo cáo và gói triển khai với cùng lần chạy

Một lần chạy CI/CD có thể tạo ra hàng trăm bản ghi ở nhiều hệ thống: SCM ghi nhận commit và pull request; CI ghi log từng job; scanner tạo report; builder tạo image hoặc package; registry ghi nhận upload; signing service phát hành chữ ký/attestation; deployment controller tạo release; runtime và control plane ghi trạng thái sau triển khai. Nếu các dữ liệu này không được liên kết bằng định danh ổn định, đội vận hành khó chứng minh artifact nào được tạo từ lần chạy nào, report nào đã đánh giá artifact đó, và gói triển khai nào thực sự được đưa vào môi trường.

Trong `DEVSECOPS_PIPELINE_SECURITY`, cần tạo một chuỗi bằng chứng có thể truy vấn từ trigger đến runtime. Mỗi đối tượng giữ ID riêng của nó, nhưng phải có quan hệ rõ ràng với `pipeline_run_id`, `job_id`, `attempt_id`, `artifact_digest`, `report_id`, `release_id` và `deployment_id`. Tên file, tag, branch hoặc timestamp gần nhau chỉ hỗ trợ tìm kiếm; chúng không đủ làm khóa liên kết đáng tin cậy.

Mục tiêu là có thể trả lời chính xác: **run nào tạo artifact này; job nào tạo từng output; report nào đánh giá đúng digest; chữ ký/provenance nào xác nhận nguồn gốc; package/deployment bundle nào chứa artifact; và deployment nào đã sử dụng chính digest đó**. Quan hệ phải được ghi bởi producer hoặc control plane có thẩm quyền, bảo vệ khỏi sửa đổi và giữ được qua retry, promotion, rollback cũng như quá trình lưu trữ.

## 1. Mô hình chuỗi bằng chứng của một lần chạy

Một pipeline run không phải một file log duy nhất. Nó là một nhóm đối tượng có quan hệ cha/con hoặc producer/consumer:

| Đối tượng | Định danh chính | Quan hệ cần lưu |
|---|---|---|
| Trigger/event | `event_id` | Nguồn kích hoạt run nào |
| Pipeline run | `run_id` | Repository, source revision, workflow revision và event nguồn |
| Job/attempt | `job_id`, `attempt_id` | Thuộc run nào, chạy trên runner nào, phụ thuộc job nào |
| Log stream | `log_stream_id` hoặc storage object ID | Được tạo bởi job/attempt nào, sequence và thời gian nào |
| Artifact | Digest nội dung | Được job/run nào tạo, từ input nào |
| Report | `report_id` và report digest | Đánh giá target/digest nào bằng tool/policy nào |
| Attestation/signature | Envelope/bundle digest, signer identity | Xác nhận artifact/report/provenance nào |
| Release/package bundle | Bundle digest hoặc release ID | Chứa artifact, manifest và metadata nào |
| Deployment | `deployment_id` | Đã triển khai artifact/bundle digest nào vào target nào |
| Runtime observation | Resource UID/version hoặc observation ID | Trạng thái nào được quan sát sau deployment |

Không ép mọi hệ thống dùng cùng một ID. Hãy giữ ID gốc của từng hệ thống và thêm correlation/mapping do hệ thống tin cậy tạo ra. Điều này cho phép tra cứu hai chiều mà không làm mất nguồn gốc của record.

## 2. Dùng run ID và correlation ID đúng vai trò

`run_id` nhận diện một lần chạy pipeline trong CI provider. `correlation_id` nối các hệ thống và downstream process có thể không thuộc cùng một provider. Hai giá trị này bổ sung cho nhau:

- `run_id`: định danh run trong một CI instance/project.
- `job_id`: định danh job hoặc step thuộc run.
- `attempt_id`: định danh một lần thực thi cụ thể của job khi retry.
- `correlation_id`: liên kết event, run, artifact, report và deployment xuyên hệ thống.
- `parent_run_id`: run upstream đã yêu cầu downstream run.
- `release_id`/`deployment_id`: định danh vòng đời phát hành và triển khai.

Một correlation ID không phải credential và không được dùng để cấp quyền. Nó chỉ giúp truy vấn và nối sự kiện. Không cho payload không tin cậy tự đặt hoặc ghi đè correlation ID authoritative. Receiver nên tạo hoặc xác minh giá trị, sau đó truyền qua API/queue theo schema đã định.

## 3. Ghi nguồn gốc khi run bắt đầu

Liên kết artifact về sau chỉ đáng tin khi run record có source context chính xác. Khi nhận trigger và bắt đầu run, lưu:

- CI provider/instance, organization/project ID và `run_id`.
- `event_id`, `correlation_id`, `parent_run_id` nếu có.
- Repository ID, provider/host và canonical repository reference.
- Trigger type, ref, branch/tag hoặc pull request ID.
- Commit SHA thực tế được checkout; merge/synthetic commit nếu khác.
- Workflow path, workflow repository và workflow revision.
- Reusable workflow, action/plugin và toolchain version có ảnh hưởng đến build.
- Initiator, authenticated caller, effective workload identity và runner identity.
- Thời điểm event, receive, queue, start và trạng thái authorization.

Ghi riêng revision trong webhook với revision thực tế checkout. CI có thể build merge ref hoặc snapshot được tạo sau khi trigger; chỉ ghi branch không đủ để xác định nội dung đầu vào.

## 4. Định danh job, attempt và runner

Một run có thể fan-out thành nhiều job, một job có thể retry, và mỗi attempt có thể chạy trên runner khác. Nếu chỉ liên kết bằng run ID, sẽ không xác định được log hoặc artifact do attempt nào tạo.

Mỗi job/attempt nên lưu:

- `job_id`, `attempt_id`, job name và stage.
- Parent run ID và dependency/job relationship.
- Runner ID, runner pool, host/instance/node ID và runner image/version.
- Start/end timestamp, execution status, exit code và retry reason.
- Workspace/cache identity hoặc reference nếu ảnh hưởng đến trust boundary.
- Input artifact digests và output artifact digests.
- Log stream IDs, report IDs và evidence object references.

Không tái sử dụng cùng một attempt ID cho lần retry mới. Nếu CI provider chỉ cung cấp attempt number, kết hợp nó với provider, project, run ID và job ID để tạo khóa có phạm vi rõ ràng.

## 5. Dùng digest nội dung để định danh artifact

Tên artifact, tag hoặc version có thể thay đổi. Digest của nội dung là khóa phù hợp hơn để xác định chính xác artifact được đánh giá và triển khai.

Với mỗi artifact, lưu:

- Artifact type: container image, package, binary, archive, chart, manifest hoặc bundle.
- Registry/repository hoặc storage location đã được allowlist.
- Digest đầy đủ và thuật toán hash.
- Media type, size và platform/architecture nếu có.
- Tag/version hiển thị như metadata phụ.
- Producer run/job/attempt ID và builder identity.
- Source revision và workflow revision.
- Thời điểm tạo/upload và registry event ID.
- Quan hệ với input artifact nếu là sản phẩm transform.

Không dùng `latest`, tag release hoặc tên file làm định danh duy nhất. Nếu một tag được di chuyển sang digest khác, record phải giữ lịch sử tag mapping và không được làm thay đổi liên kết của report/deployment cũ.

## 6. Liên kết một run với nhiều artifact

Một run có thể tạo nhiều output: image cho nhiều service, binary cho nhiều nền tảng, chart, SBOM, release archive, deployment manifest và tài liệu phát hành. Lưu danh sách artifact riêng, mỗi artifact có digest và producer relationship.

Ví dụ:

| Artifact | Producer | Digest/reference |
|---|---|---|
| API image | `job-build-api` / attempt 1 | `sha256:<api-digest>` |
| Worker image | `job-build-worker` / attempt 1 | `sha256:<worker-digest>` |
| Helm chart | `job-package-chart` / attempt 2 | `sha256:<chart-digest>` |
| SBOM archive | `job-generate-sbom` / attempt 1 | `sha256:<sbom-digest>` |
| Deployment manifest bundle | `job-render-release` / attempt 1 | `sha256:<manifest-digest>` |

Các giá trị trên là placeholder. Trong record thực tế, dùng digest được tính và xác minh từ content store/registry. Không gắn toàn bộ artifact vào job cuối cùng chỉ vì job đó upload tất cả; giữ producer job cho từng output và uploader job nếu hai vai trò khác nhau.

## 7. Phân biệt producer, uploader, promoter và deployer

Artifact có thể được tạo bởi builder, upload bởi job khác, promote qua registry và triển khai bởi controller khác. Những identity này cần được ghi riêng:

- **Producer:** job/builder tạo nội dung artifact.
- **Uploader:** principal đẩy artifact vào registry/storage.
- **Verifier:** service xác minh digest, signature, provenance hoặc report.
- **Promoter:** principal chuyển artifact sang channel/repository/environment khác.
- **Deployer:** workload/controller áp dụng artifact vào target.

Nếu các bước dùng cùng một service account, vẫn ghi từng operation và effective identity tại thời điểm thực hiện. Không suy ra producer từ người upload hoặc deployer từ người bấm nút release.

## 8. Liên kết log với job và attempt cụ thể

Log stream nên có metadata gắn với job/attempt ngay khi được tạo. Không dựa vào tên file như `build.log` hoặc thư mục ngày tháng để ghép sau.

Metadata đề xuất:

- `log_stream_id` hoặc immutable object ID.
- CI provider, project ID, run ID, job ID và attempt ID.
- Runner ID/host ID và execution environment.
- Log source: stdout, stderr, agent, executor, build tool hoặc control plane.
- Sequence number/chunk index nếu log được chia đoạn.
- Source timestamp, ingest timestamp và timezone.
- Content digest, size, encoding và compression metadata.
- Redaction status và parser/schema version.
- Storage URI/reference và access classification.

Nếu log được lưu theo nhiều chunk, manifest cần liệt kê thứ tự chunk, digest và byte/record range. Một object tổng hợp có thể thuận tiện cho người đọc, nhưng vẫn cần giữ mapping về nguồn và thứ tự ban đầu.

## 9. Phân biệt log do job phát ra với audit log authoritative

Job có thể in nội dung tùy ý vào stdout/stderr. Vì vậy, dòng log `security_gate=passed` do script in ra không phải bằng chứng authoritative rằng policy engine đã cho phép release.

Tách ít nhất các nguồn:

- Job output: stdout/stderr và log từ process trong job.
- Runner/agent log: assignment, lifecycle, executor và runner state.
- CI control-plane audit: trigger, permission, approval, job state và runner assignment.
- Registry audit: upload, tag mutation, delete, pull và promotion.
- Scanner/policy service report: execution status, findings và decision.
- Signing/provenance service: signer identity, subject digest và attestation.
- Deployment/control-plane audit: API operation, principal và resource target.
- Runtime telemetry: image/process/resource thực tế sau triển khai.

Mỗi loại log có producer identity và mức tin cậy khác nhau. Collector cần lưu `source_type`, `producer_id` và provenance của event; không trộn tất cả thành một text stream rồi bỏ metadata nguồn.

## 10. Liên kết report với đúng target digest

Một report chỉ có ý nghĩa khi xác định chính xác nó đã đánh giá đối tượng nào. Scanner có thể quét source commit, filesystem, container image, package, IaC plan hoặc deployment resource. Report cần khai báo target type và target identity.

Thông tin cần có:

- `report_id` và report content digest.
- Scanner/tool name, version, plugin/ruleset/database version.
- Target type và target digest/reference.
- Source run/job/attempt ID tạo report.
- Scan start/end, execution status và coverage.
- Policy ID/revision, threshold profile và exception/suppression references.
- Finding summary và raw report location.
- Decision được tạo từ report nào và vào thời điểm nào.

Không chỉ liên kết report với run. Một run có thể quét source trước build và image sau build; hai report có target khác nhau. Lưu target digest hoặc source revision cụ thể để downstream xác định report có áp dụng cho artifact hiện tại hay không.

## 11. Tách report execution, finding và policy decision

Ba loại dữ liệu này có thể được tạo bởi các thành phần khác nhau:

| Thành phần | Ý nghĩa | Ví dụ trường |
|---|---|---|
| Scan execution | Scanner có chạy thành công và đủ coverage không? | `scan_status`, `coverage`, `tool_version`, `report_digest` |
| Findings | Scanner phát hiện điều gì trên target? | Finding ID, rule ID, severity, location, target digest |
| Policy decision | Findings và context có cho phép hành động không? | `decision`, policy revision, exception ID, reason code |

Không suy ra `allow` từ report có zero finding nếu scanner failed, coverage thiếu hoặc report không hợp lệ. Không sửa report gốc để phản ánh suppression; lưu raw findings và kết quả policy sau khi áp dụng exception riêng.

## 12. Liên kết SBOM, scan report và artifact

SBOM là mô tả thành phần của một artifact cụ thể. Cần lưu digest của chính SBOM và liên kết tới subject artifact mà SBOM mô tả.

Các quan hệ nên có:

- SBOM `subject_digest` bằng digest artifact được tạo hoặc được kiểm kê.
- SBOM producer job/run và tool/version.
- SBOM file digest và format/schema version.
- Scan report target digest khớp artifact hoặc ghi rõ source-level target.
- Scanner database/ruleset version và scan timestamp.
- Report digest và storage reference.
- Policy decision tham chiếu report ID, target digest và policy revision.

Không cho rằng SBOM thuộc một run thì tự động thuộc mọi artifact của run. Nếu run tạo nhiều image, mỗi SBOM cần gắn với đúng image digest hoặc ghi rõ SBOM là aggregate bundle bao gồm các subject nào.

## 13. Liên kết chữ ký và provenance

Chữ ký xác nhận một subject theo identity/key và trust policy. Provenance mô tả cách artifact được tạo. Record phải nối chữ ký/attestation với đúng artifact digest, builder identity, source revision và run.

Lưu:

- Attestation/envelope/bundle digest và storage reference.
- Subject artifact digest(s).
- Predicate/type, schema version và issuer.
- Signer/workload identity, certificate/key ID và trust root reference.
- Producer run/job/attempt ID.
- Source repository/commit và workflow revision.
- Build parameters và materials/dependencies references nếu có.
- Verification result, verifier version và policy revision.

Không chỉ ghi `signature_valid=true`. Record phải chỉ ra subject, signer identity, issuer và trust policy đã dùng. Một chữ ký hợp lệ từ signer không được phép phát hành production vẫn không đủ để promotion.

## 14. Liên kết package hoặc deployment bundle với các thành phần

Gói triển khai có thể chứa nhiều artifact và cấu hình: image digest, chart, manifest, values, policy reference, migration bundle, config package và release metadata. Cần có manifest nội bộ mô tả chính xác thành phần nào được đóng gói.

Mỗi bundle nên có:

- `bundle_id` và digest của bundle hoàn chỉnh.
- Manifest có digest cho từng thành phần.
- Producer run/job/attempt và build identity.
- Source revision/workflow revision.
- Artifact digest, chart/package version và config revision.
- SBOM, scan report, signature/provenance references.
- Environment/channel dự kiến và dependency relationship.
- Thời điểm tạo, publish và promotion.

Nếu bundle chỉ chứa tham chiếu tới image tag, consumer vẫn có thể nhận image khác sau khi tag bị thay. Hãy ghi digest cố định trong manifest và xác minh digest khi deployment controller tải artifact.

## 15. Ví dụ manifest liên kết deployment bundle

Ví dụ JSON minh họa một bundle chứa image, chart, cấu hình và bằng chứng:

```json
{
  "schema_version": "1.0",
  "bundle_id": "release-2026.12.14-42",
  "bundle_digest": "sha256:<bundle-digest>",
  "producer": {
    "ci_provider": "ci.example.internal",
    "run_id": "run-9912",
    "job_id": "job-package-release",
    "attempt_id": "attempt-1",
    "correlation_id": "corr-<id>"
  },
  "source": {
    "repository_id": "repo-4821",
    "commit": "<full-commit-sha>",
    "workflow_revision": "<workflow-commit-sha>"
  },
  "components": [
    {
      "type": "container-image",
      "name": "service-api",
      "digest": "sha256:<image-digest>"
    },
    {
      "type": "helm-chart",
      "name": "service-api-chart",
      "digest": "sha256:<chart-digest>"
    },
    {
      "type": "configuration",
      "name": "production-values",
      "digest": "sha256:<config-digest>"
    }
  ],
  "evidence": {
    "sbom_digest": "sha256:<sbom-digest>",
    "scan_report_digest": "sha256:<report-digest>",
    "provenance_digest": "sha256:<provenance-digest>",
    "signature_ref": "attestation://release-2026.12.14-42"
  }
}
```

Đây là schema minh họa, không phải chuẩn bundle chung. Các ID và digest phải được sinh từ artifact thực tế. Manifest không được chứa secret value; cấu hình nhạy cảm nên được tham chiếu bằng secret/config version có quyền truy cập riêng.

## 16. Xử lý nhiều nền tảng và image index

Container multi-architecture có thể có image index digest và nhiều platform manifest digest. Cần biết deployment runtime kéo subject nào và report/provenance bao phủ cấp nào.

Lưu riêng:

- Image index/manifest list digest.
- Platform tuple: OS, architecture, variant nếu có.
- Child manifest digest cho từng platform.
- SBOM/scan report áp dụng ở index-level hay child-manifest-level.
- Runtime-resolved digest trên node.
- Signature/attestation subject và quy tắc xác minh liên quan.

Không so sánh runtime digest của child manifest với index digest rồi kết luận mismatch nếu registry/runtime có semantics multi-platform. Record cần giữ quan hệ parent/child để verifier xác định digest nào đã được phê duyệt.

## 17. Xử lý artifact được transform hoặc đóng gói lại

Artifact có thể bị nén, ký, thêm metadata, repackage, rebase image hoặc chuyển định dạng trước deployment. Mỗi lần transform tạo output digest mới và cần provenance liên kết với input.

Một transform record nên có:

- Input digest(s) và loại input.
- Output digest(s) và loại output.
- Transform job/run/attempt ID.
- Tool name/version và workflow revision.
- Builder/transformer identity và permission scope.
- Tham số transform không nhạy cảm.
- Report/validation result sau transform.
- Attestation/provenance mới cho output.

Không tái sử dụng report của input như report của output nếu transform có thể thay đổi nội dung hoặc cấu trúc. Không copy chữ ký cũ sang artifact mới; subject digest phải khớp nội dung được ký.

## 18. Xử lý retry và nhiều attempt tạo artifact

Một job retry có thể tạo artifact digest khác do timestamp, dependency drift, nondeterministic build hoặc thay đổi input. Không gắn mọi artifact của các attempt vào một kết quả duy nhất.

Ghi rõ:

- Run ID, job ID và attempt ID cho từng lần tạo.
- Source/workflow/dependency revisions của attempt.
- Artifact digest từng attempt.
- Report/signature/provenance tương ứng với digest từng attempt.
- Lý do attempt được chọn làm release candidate.
- Artifact của attempt thất bại có bị quarantine hoặc xóa theo policy không.
- Side effect đã xảy ra trước retry.

Nếu hai attempt có cùng digest, vẫn giữ cả producer records và quan hệ idempotent/duplicate. Cùng digest không chứng minh cùng môi trường build hoặc cùng quyền; provenance mới có thể vẫn cần thiết.

## 19. Xử lý fan-out và downstream pipeline

Một run có thể kích hoạt pipeline khác cho từng component, platform hoặc environment. Mỗi downstream run cần ID riêng và parent relationship rõ ràng.

Thông tin liên kết:

- Parent run/event ID và source pipeline identity.
- Downstream provider/project/run/job IDs.
- Trigger action, target và authorization decision.
- Artifact digest được truyền giữa hai pipeline.
- Correlation ID được giữ hoặc mapping với trace ID riêng.
- Downstream source/workflow revision nếu pipeline downstream build lại.
- Kết quả và artifact mới do downstream tạo.

Phân biệt pipeline downstream chỉ consume/promote artifact với pipeline downstream rebuild từ source. Nếu rebuild, artifact mới có producer identity và digest mới; không gán producer là run upstream.

## 20. Liên kết promotion giữa registry hoặc environment

Promotion có thể sao chép artifact giữa registry, namespace hoặc channel. Một promotion hợp lệ thường giữ nguyên content digest, nhưng metadata, signature reference hoặc repository location có thể khác.

Record promotion nên có:

- Source registry/repository và destination registry/repository.
- Artifact digest trước/sau và xác minh nội dung có giữ nguyên không.
- Promotion job/run/attempt ID và principal.
- Approval/change reference và policy decision.
- Source/destination channel và thời điểm.
- Signature/provenance verification result.
- Registry event IDs và tag mapping.

Nếu copy làm thay đổi manifest/digest hoặc package được re-sign/repackage, ghi đây là transform với input/output digest. Không giả định cùng tag ở hai registry có cùng nội dung.

## 21. Liên kết deployment với bundle và artifact thực tế

Deployment record cần trỏ tới bundle digest và từng artifact digest mà controller đã áp dụng. Chỉ ghi release name hoặc chart version là chưa đủ.

Lưu:

- `deployment_id`, target environment/account/cluster/namespace.
- Bundle digest và manifest digest.
- Image/package/chart digest thực tế được resolve.
- Source release/run/job IDs và correlation ID.
- Deployment controller identity và effective permission.
- Approval/change reference và policy decision.
- Start/end, rollout status, health và post-deploy verification.
- Resource UID/version và runtime observation references.
- Rollback/compensating action nếu có.

Nếu deployment controller resolve tag thành digest, lưu cả tag ban đầu và digest thực tế. Nếu runtime dùng child manifest của multi-arch image, giữ mapping tới index digest đã phê duyệt.

## 22. Ghi log và report reference theo storage object bất biến

Storage URI có thể đổi do move/retention hoặc object có thể bị ghi đè nếu bucket cho phép. Record cần có ID/digest độc lập với đường dẫn hiển thị.

Đối với mỗi object log/report/evidence, lưu:

- Object ID hoặc immutable version ID.
- Storage provider/bucket/container và canonical path không chứa credential.
- Content digest, size và media type.
- Producer ID và run/job/attempt relationship.
- Creation/upload/ingest time.
- Retention/immutability state nếu có.
- Encryption/access classification và policy reference.
- Original/raw object reference và sanitized/rendered derivative reference nếu có.

Nếu object được copy sang evidence vault, giữ cả source object ID, destination object ID và digest verification result. Không thay source reference bằng URL tạm thời hoặc signed URL có credential trong query string.

## 23. Bảo vệ log và report khỏi bị sửa hoặc thay thế

Job không tin cậy không được có quyền sửa report authoritative sau khi scanner/policy service đã phát hành. Artifact producer cũng không được ghi đè evidence của run khác.

Biện pháp:

- Dùng object versioning hoặc immutable storage cho log/report quan trọng.
- Tách quyền upload, read, overwrite, delete và retention administration.
- Mỗi producer chỉ ghi vào namespace/run path của chính nó.
- Ghi content digest ngay khi ingest và xác minh khi đọc/export.
- Ký manifest/evidence bundle khi cần bảo vệ integrity xuyên hệ thống.
- Audit việc thay đổi metadata, tag, retention và access policy.
- Giữ raw report bất biến; suppression/annotation được lưu thành record riêng.
- Theo dõi duplicate object ID, digest mismatch và log gap.

Không tuyên bố object bất biến nếu admin hoặc service account có thể overwrite/delete mà không có audit và kiểm soát bù. Hash phát hiện thay đổi sau khi tính, nhưng cần bảo vệ nơi lưu hash/manifest để tránh thay cả dữ liệu lẫn checksum.

## 24. Tạo manifest quan hệ cho một lần chạy

Một run manifest có thể là index trung tâm liệt kê mọi log, artifact, report và downstream object. Manifest cần được tạo bởi trusted collector hoặc CI control plane sau khi biết các object reference.

Các trường gợi ý:

- Schema/version, manifest ID và creation time.
- CI provider/project/run/job/attempt IDs.
- Event/source/workflow identity.
- Actor/effective principal/runner identity references.
- Input artifacts và dependency materials.
- Output artifacts với digest và producer job.
- Log stream/object references và content digests.
- Scan/SBOM/report references, target digest và policy decision.
- Signature/provenance references và verification status.
- Release/package bundle references.
- Deployment IDs, targets và observed results.
- Completeness state và missing evidence reasons.

Manifest không nên tự khẳng định thành công nếu một producer chưa gửi bằng chứng. Dùng trạng thái `complete`, `partial`, `incomplete` hoặc `unknown` theo schema; liệt kê object bắt buộc còn thiếu.

## 25. Ví dụ run manifest

Ví dụ YAML minh họa cách nối đối tượng bằng ID và digest:

```yaml
schemaVersion: evidence.example.internal/v1
kind: PipelineRunEvidence
run:
  provider: ci.example.internal
  projectId: project-4821
  runId: run-9912
  correlationId: corr-<id>
  source:
    repositoryId: repo-4821
    commit: <full-commit-sha>
    workflowRevision: <workflow-commit-sha>
  jobs:
    - jobId: job-build-api
      attemptId: attempt-1
      runnerId: runner-51
      logs:
        - objectId: logobj-001
          digest: sha256:<log-digest>
      outputs:
        - type: container-image
          digest: sha256:<image-digest>
          producerJobId: job-build-api
  reports:
    - reportId: scan-001
      targetDigest: sha256:<image-digest>
      reportDigest: sha256:<report-digest>
      status: completed
      decision: allow
  package:
    bundleId: release-42
    bundleDigest: sha256:<bundle-digest>
  deployments:
    - deploymentId: deploy-42
      target: production/cluster-a
      bundleDigest: sha256:<bundle-digest>
      status: verified
completeness:
  status: complete
  missingEvidence: []
```

Schema trên chỉ minh họa. Trường `status: verified` phải được lấy từ deployment controller/runtime evidence có thẩm quyền; không cho producer tự khai mà không có bằng chứng. Placeholder cần được thay bằng ID/digest thực tế, và manifest cần được bảo vệ như evidence.

## 26. Kiểm tra tính đầy đủ và nhất quán của quan hệ

Collector hoặc evidence assembler nên kiểm tra các invariant trước khi đánh dấu manifest complete:

- Mỗi job thuộc đúng run/project/provider.
- Mỗi attempt có job parent và thời gian hợp lý.
- Mỗi log stream có producer/job/attempt reference.
- Mỗi artifact output có producer job và digest hợp lệ.
- Mỗi report target khớp artifact/source digest mà report tuyên bố đánh giá.
- Mỗi signature/attestation subject khớp digest tương ứng.
- Mỗi package manifest chứa đúng component digest đã xác minh.
- Mỗi deployment record tham chiếu bundle/artifact digest đã publish.
- Mọi downstream run có parent event/run relationship.
- Không có ID trùng ngoài phạm vi hoặc mapping mâu thuẫn.
- Timestamp, event sequence và lifecycle transition không tự mâu thuẫn.

Nếu thiếu một quan hệ bắt buộc, đánh dấu `incomplete` và ghi reason code. Không tự ghép theo tên gần giống hoặc timestamp trong cùng phút để làm đầy manifest.

## 27. Xử lý report stale hoặc không còn áp dụng

Report gắn với artifact digest cụ thể có thể vẫn còn đúng với digest đó, nhưng không tự động áp dụng cho artifact mới hoặc deployment context khác.

Kiểm tra:

- Report target digest/source revision có khớp artifact được triển khai không.
- Scanner/tool/ruleset/database version có đáp ứng freshness policy không.
- Report execution status và coverage có hoàn chỉnh không.
- Policy revision hiện tại có yêu cầu re-evaluate không.
- Artifact có được transform/repackage sau scan không.
- Exception/suppression còn hiệu lực và đúng scope không.
- Report có bị revoke/quarantine hoặc thay thế bởi report mới không.

Nếu artifact digest không đổi nhưng advisory database/policy thay đổi, quyết định release có thể cần đánh giá lại. Lưu report cũ và decision cũ như lịch sử; tạo decision mới tham chiếu cùng digest nhưng policy/report context mới.

## 28. Xử lý artifact bị quarantine hoặc thu hồi

Khi artifact bị phát hiện có vấn đề, cần tìm tất cả package, release và deployment đang tham chiếu digest đó.

Chuỗi truy nguyên nên hỗ trợ:

1. Từ digest tìm producer run/job/attempt và builder identity.
2. Tìm SBOM, scan report, signature/provenance và policy decision của digest.
3. Tìm release/package bundle chứa digest.
4. Tìm promotion event và registry location/tag liên quan.
5. Tìm deployment đã áp dụng bundle hoặc artifact đó.
6. Tìm runtime resource đang chạy digest tương ứng.
7. Ghi quarantine/revoke event và trạng thái remediation.

Không xóa artifact hoặc report trước khi ghi lại digest, registry event và các consumer liên quan. Quarantine nên ngăn promotion/deployment mới, trong khi incident response xác định cách xử lý workload đã chạy.

## 29. Truy vấn từ run tới toàn bộ evidence

Một truy vấn điều tra bắt đầu từ `run_id` nên tìm được log, artifact, report, package và deployment thông qua quan hệ đã lưu. Ví dụ SQL giả lập:

```sql
SELECT r.run_id,
       j.job_id,
       l.object_id AS log_object_id,
       a.digest AS artifact_digest,
       s.report_id,
       p.bundle_digest,
       d.deployment_id,
       d.target,
       d.status
FROM pipeline_runs r
LEFT JOIN pipeline_jobs j
  ON j.run_id = r.run_id
LEFT JOIN log_objects l
  ON l.job_id = j.job_id
LEFT JOIN artifacts a
  ON a.producer_job_id = j.job_id
LEFT JOIN scan_reports s
  ON s.target_digest = a.digest
LEFT JOIN package_components pc
  ON pc.artifact_digest = a.digest
LEFT JOIN packages p
  ON p.bundle_id = pc.bundle_id
LEFT JOIN deployments d
  ON d.bundle_digest = p.bundle_digest
WHERE r.run_id = 'run-9912';
```

Đây là pseudocode; schema thực tế có thể cần join qua manifest ID, attempt ID, project/provider scope và bảng quan hệ nhiều-nhiều. Không join chỉ bằng tag hoặc tên file. Tránh tạo Cartesian product khi run có nhiều artifact, report và deployment; truy vấn từng quan hệ hoặc aggregate theo object ID.

## 30. Truy vấn ngược từ digest tới producer và consumer

Khi có digest đáng ngờ, truy vấn ngược phải tìm được nơi tạo và mọi nơi đã dùng:

```sql
SELECT a.digest,
       a.producer_run_id,
       a.producer_job_id,
       a.source_commit,
       s.report_id,
       s.decision,
       p.bundle_digest,
       d.deployment_id,
       d.environment,
       d.status
FROM artifacts a
LEFT JOIN scan_reports s
  ON s.target_digest = a.digest
LEFT JOIN package_components pc
  ON pc.artifact_digest = a.digest
LEFT JOIN packages p
  ON p.bundle_id = pc.bundle_id
LEFT JOIN deployments d
  ON d.bundle_digest = p.bundle_digest
WHERE a.digest = 'sha256:<full-digest>';
```

Nếu deployment tham chiếu artifact trực tiếp thay vì bundle, truy vấn cần bao gồm quan hệ đó. Giữ query scope theo tenant/project và audit người thực hiện truy vấn khi dữ liệu nhạy cảm.

## 31. Truy vấn report có thể áp dụng cho artifact

Trước khi promotion, cần tìm report đã đánh giá đúng digest và đáp ứng freshness/policy:

```sql
SELECT report_id, target_digest, scanner_version,
       ruleset_revision, scan_status, coverage,
       policy_revision, decision, completed_at
FROM scan_reports
WHERE target_digest = 'sha256:<full-digest>'
ORDER BY completed_at DESC;
```

Consumer phải kiểm tra scan status, coverage, freshness, policy revision và exception scope. Chọn report mới nhất theo timestamp không đủ nếu report mới nhất failed hoặc target không đúng. Giữ raw report digest để xác minh nội dung khi đọc.

## 32. Bảo vệ manifest và evidence bundle

Run manifest là chỉ mục quan hệ có giá trị cao. Nếu attacker sửa manifest để trỏ sang report pass giả hoặc artifact khác, các bằng chứng riêng lẻ có thể vẫn nguyên vẹn nhưng chuỗi truy nguyên bị sai.

Bảo vệ manifest bằng cách:

- Tạo bởi collector/assembler có identity riêng.
- Chỉ nhận object reference từ producer đã xác thực.
- Validate mọi ID/digest/relationship trước khi ghi.
- Version hóa manifest; không overwrite bản đã phát hành.
- Ký manifest hoặc lưu digest trong audit store độc lập khi cần.
- Tách quyền tạo, approve, read và delete.
- Ghi mọi correction như version mới có actor/reason/reference.
- Giữ manifest gốc khi có tranh chấp hoặc incident.

Nếu phát hiện mapping sai, không sửa im lặng. Tạo correction event giải thích mapping cũ, mapping mới, lý do và các quyết định release/deployment bị ảnh hưởng.

## 33. Lưu trữ và retention đồng bộ giữa các loại bằng chứng

Log, report, artifact và package có thể có retention khác nhau. Nếu log bị xóa trước artifact hoặc report bị xóa trước deployment, chuỗi bằng chứng có thể đứt.

Retention design cần:

- Xác định thời hạn cho run metadata, raw logs, scan reports, SBOM, provenance, signatures và package manifests.
- Giữ manifest/relationship metadata ít nhất đủ lâu để tham chiếu object liên quan.
- Có legal/incident hold ngăn xóa tự động.
- Ghi trạng thái object expired/deleted và actor/reason.
- Lưu digest và metadata tối thiểu khi raw object hết hạn nếu policy cho phép.
- Kiểm tra backup/restore và integrity sau phục hồi.
- Tránh signed URL hoặc storage credential hết hạn làm mất khả năng tra cứu; lưu stable object reference.

Không giữ raw source, secret hoặc log nhạy cảm vô thời hạn chỉ để bảo toàn liên kết. Có thể giữ metadata/digest/reference theo retention policy, nhưng phải thể hiện rõ object gốc đã hết hạn và bằng chứng hiện không còn truy cập được.

## 34. Quy trình thu thập evidence sau mỗi run

Một evidence assembler có thể thực hiện các bước:

1. Nhận run/job/attempt completion event từ CI control plane.
2. Xác minh producer identity và schema của event.
3. Lấy source/workflow/actor/permission metadata từ nguồn authoritative.
4. Thu thập log object references và content digests.
5. Thu thập artifact output digests cùng producer job/attempt.
6. Thu thập SBOM, scanner report, policy decision và signature/provenance references.
7. Thu thập package/release manifest và promotion event.
8. Khi có deployment, nối deployment ID, target, bundle digest và runtime observation.
9. Validate quan hệ, thời gian và completeness.
10. Phát hành versioned run manifest và lưu audit event.

Assembler không nên phụ thuộc vào runner để xác nhận chính nó đã làm gì. Runner có thể gửi metadata hỗ trợ, nhưng control plane, registry, policy service và deployment controller cần cung cấp bằng chứng authoritative cho từng phần.

## 35. Ví dụ luồng liên kết evidence

```mermaid
flowchart TD
    A[SCM event and source revision] --> B[Pipeline run]
    B --> C[Jobs and attempts]
    C --> D[Job logs and runner evidence]
    C --> E[Artifact digests]
    E --> F[SBOM and scan reports]
    F --> G[Policy decision]
    E --> H[Signature and provenance]
    G --> I[Release package manifest]
    H --> I
    I --> J[Promotion event]
    J --> K[Deployment bundle and target]
    K --> L[Runtime observation]
    D --> M[Run evidence manifest]
    E --> M
    F --> M
    H --> M
    I --> M
    L --> M
```

Mũi tên thể hiện quan hệ cần ghi, không phải mọi hệ thống phải dùng cùng một công cụ. Một run có thể tạo nhiều artifact và nhiều report; manifest cần lưu quan hệ nhiều-nhiều thay vì giả định một run tương ứng một artifact.

## 36. Trạng thái completeness của evidence

Không phải mọi run đều có deployment hoặc package. Schema cần phân biệt đối tượng không áp dụng với bằng chứng bắt buộc bị thiếu.

Trạng thái gợi ý:

| Trạng thái | Ý nghĩa |
|---|---|
| `COMPLETE` | Tất cả evidence bắt buộc theo loại run đã được liên kết và xác minh |
| `PARTIAL` | Một số evidence đã có nhưng một bước/producer chưa hoàn tất |
| `INCOMPLETE` | Thiếu một hoặc nhiều evidence bắt buộc hoặc quan hệ không xác minh được |
| `UNKNOWN` | Không thể xác định completeness do nguồn authoritative không khả dụng |
| `NOT_APPLICABLE` | Loại run không tạo đối tượng đó theo thiết kế/policy |

Ví dụ, lint-only run có thể không có artifact/deployment và ghi `NOT_APPLICABLE` cho các nhóm đó. Release run thiếu digest hoặc scan report bắt buộc phải là `INCOMPLETE`, không phải `COMPLETE` với danh sách rỗng.

## 37. Phát hiện và xử lý liên kết bị đứt

Một relationship có thể bị đứt vì producer không phát event, ID mapping sai, object hết hạn, retry không được ghi hoặc tag bị di chuyển.

Phát hiện bằng:

- Referential integrity: parent ID tồn tại và đúng scope.
- Completeness deadline: producer đã kết thúc nhưng object bắt buộc chưa xuất hiện.
- Digest consistency: report/signature/package/deployment cùng trỏ đúng subject.
- Lifecycle consistency: không có deployment trước publication nếu policy cấm.
- Correlation coverage: downstream event có parent/correlation reference.
- Storage availability: object reference vẫn đọc được và hash khớp.
- Duplicate detection: ID trùng nhưng nội dung/producer khác nhau.

Khi đứt liên kết, tạo evidence gap với loại quan hệ, producer dự kiến, thời điểm phát hiện và owner xử lý. Không ghép tự động theo filename hoặc timestamp gần nhau. Nếu không thể phục hồi bằng nguồn authoritative, giữ trạng thái incomplete và đánh giá ảnh hưởng đến release/deployment.

## 38. Xử lý artifact hoặc report được lưu lại dưới ID mới

Một object có thể được export, mirror hoặc copy vào evidence vault. ID storage mới không có nghĩa nội dung mới; quan hệ copy cần được ghi.

Record copy nên có:

- Source object ID/version và source storage reference.
- Destination object ID/version và destination reference.
- Digest/size trước và sau copy.
- Actor/service thực hiện copy.
- Timestamp và transfer method.
- Encryption/access classification ở destination.
- Verification result và lỗi nếu có.

Nếu digest thay đổi do format conversion, compression hoặc redaction, ghi đây là derivative với `derived_from` reference và digest riêng. Không thay thế raw evidence bằng derivative mà không lưu quan hệ và lý do.

## 39. Chỉ số chất lượng liên kết evidence

Theo dõi các chỉ số phản ánh khả năng truy nguyên:

- Tỷ lệ run có manifest được phát hành.
- Tỷ lệ job có log reference và attempt mapping.
- Tỷ lệ artifact có producer run/job/attempt và digest.
- Tỷ lệ report có target digest khớp artifact.
- Tỷ lệ SBOM có subject digest hợp lệ.
- Tỷ lệ signature/provenance có signer và subject được xác minh.
- Tỷ lệ package manifest có component digest đầy đủ.
- Tỷ lệ deployment có bundle/artifact digest và runtime observation.
- Số evidence gap theo producer/source/relationship type.
- Tỷ lệ object reference hết hạn hoặc digest mismatch.
- Độ trễ từ run completion đến manifest completeness.

Không tối ưu tỷ lệ completeness bằng cách tự đánh dấu đối tượng không có là `NOT_APPLICABLE`. Phải có policy xác định loại run nào bắt buộc tạo report, artifact hoặc deployment evidence.

## 40. Checklist liên kết evidence cho mỗi run

Trước khi đóng evidence manifest của một release run, hãy xác nhận:

- [ ] Run ID, provider/project scope và correlation ID được ghi.
- [ ] Source repository ID, actual commit và workflow revision được xác minh.
- [ ] Mọi job/attempt có runner identity và execution status.
- [ ] Log streams được liên kết bằng job/attempt ID và object digest.
- [ ] Mọi artifact có digest, type, registry và producer job.
- [ ] Artifact được tạo qua retry/fan-out có attempt và parent relationship riêng.
- [ ] SBOM/report target đúng source revision hoặc artifact digest.
- [ ] Scan execution, findings và policy decision được lưu riêng.
- [ ] Signature/provenance subject và signer identity khớp artifact digest.
- [ ] Package/deployment bundle manifest liệt kê component digest.
- [ ] Promotion giữ digest hoặc ghi transform input/output digest.
- [ ] Deployment record trỏ tới bundle/artifact digest thực tế.
- [ ] Runtime observation/post-deploy result có nguồn authoritative.
- [ ] Manifest completeness phản ánh đúng evidence còn thiếu.
- [ ] Raw logs/reports/artifacts được bảo vệ và retention phù hợp.

## 41. Checklist điều tra từ run, report hoặc digest

Khi truy nguyên một sự cố hoặc release:

- [ ] Từ run ID tìm được tất cả job/attempt và log object.
- [ ] Từ job/attempt tìm được output artifact digest và producer identity.
- [ ] Từ digest tìm được SBOM, scan reports, signature và provenance.
- [ ] Từ report xác định được target digest, scanner version, policy và decision.
- [ ] Từ bundle digest tìm được package manifest và component mapping.
- [ ] Từ artifact/bundle tìm được promotion và deployment IDs.
- [ ] Từ deployment tìm được target, effective principal và runtime observation.
- [ ] Các object copy/derivative có source reference và digest mapping.
- [ ] Evidence gaps, stale reports, revoked artifacts và tag mutations được thể hiện.
- [ ] Manifest/audit trail có integrity, access control và chain of custody phù hợp.

## 42. Nguyên tắc áp dụng

Liên kết log, artifact, report và gói triển khai bằng ID và digest ổn định, không dựa vào tên file, tag hoặc timestamp gần nhau. Giữ ID riêng của event, run, job, attempt, log stream, report, artifact, bundle và deployment; thêm correlation/parent relationship để truy vấn xuyên hệ thống. Mỗi artifact cần producer job và digest; mỗi report cần target digest; mỗi signature/provenance cần subject và signer; mỗi package manifest cần liệt kê component digest; mỗi deployment cần ghi digest thực tế đã áp dụng.

Tạo run manifest bởi collector tin cậy, kiểm tra tính đầy đủ và nhất quán của mọi quan hệ, bảo vệ object và manifest khỏi sửa đổi, và giữ raw evidence cùng metadata nguồn theo retention policy. Phân biệt `COMPLETE`, `PARTIAL`, `INCOMPLETE`, `UNKNOWN` và `NOT_APPLICABLE`; không tự ghép hoặc tự điền quan hệ thiếu. Khi có retry, fan-out, transform, promotion hoặc multi-architecture image, lưu rõ input/output digest và producer identity. Chuỗi bằng chứng chỉ được coi là đầy đủ khi có thể đi từ nguồn mã và lần chạy đến đúng report, artifact, bundle và deployment thực tế.
