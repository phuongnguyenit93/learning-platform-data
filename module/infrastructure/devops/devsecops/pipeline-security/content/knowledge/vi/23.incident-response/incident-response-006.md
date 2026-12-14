# Xác định commit, lần chạy, cache và artifact có liên quan

Trong module `DEVSECOPS_PIPELINE_SECURITY`, khi một workflow, runner, credential hoặc artifact bị nghi xâm nhập, nhóm ứng phó cần dựng lại đường đi của thay đổi từ source đến môi trường triển khai. Việc xác định đúng commit, lần chạy CI, cache và artifact liên quan giúp trả lời những câu hỏi quan trọng: mã nào đã được thực thi, workflow revision nào điều khiển job, runner nào tạo đầu ra, dữ liệu nào được tái sử dụng, artifact digest nào được publish và service nào đã tiêu thụ artifact đó.

Không thể chỉ dựa vào tên branch, tag, tên file hoặc trạng thái xanh của workflow. Branch có thể tiến lên commit mới, tag có thể bị di chuyển, cache có thể được chia sẻ giữa trust level khác nhau và artifact có thể được tạo từ nhiều lần chạy. Điều tra cần liên kết các định danh bất biến như commit SHA, workflow revision, run/job ID, runner identity, cache key và artifact digest; đồng thời xác minh nguồn log và thời điểm của từng sự kiện.

## 1. Mục tiêu dựng lại chuỗi source-to-deploy

Mục tiêu là tạo được một đồ thị truy vết có thể kiểm chứng, từ source revision đến artifact và deployment. Mỗi liên kết phải dựa trên metadata hoặc bằng chứng có nguồn tin cậy, không dựa vào tên gần giống.

Những câu hỏi cần trả lời:

- Commit nào đã kích hoạt workflow và commit nào thực sự được checkout?
- Workflow file và reusable workflow revision nào đã điều khiển lần chạy?
- Event, actor, ref và repository nào tạo ra run/job?
- Job nào chạy trên runner nào, với image/toolchain nào?
- Dependency được tải từ registry nào và lockfile nào được dùng?
- Cache nào được đọc hoặc ghi, bởi job/repository/trust level nào?
- Artifact nào được tạo, digest là gì và được upload vào đâu?
- Artifact có provenance, SBOM, chữ ký và security evidence nào?
- Workflow hoặc service downstream nào đã tải, promote hoặc deploy digest đó?
- Những commit, run, cache entry, artifact và deployment nào nằm trong khoảng thời gian rủi ro?

Đầu ra của giai đoạn này thường là một timeline, danh sách định danh, bản đồ quan hệ và tập evidence reference. Những gì chưa xác minh phải được đánh dấu `suspected` hoặc `unknown`; không suy diễn rằng hai đối tượng giống nhau chỉ vì chúng có cùng branch, version hoặc file name.

## 2. Phân biệt các định danh cần thu thập

Mỗi lớp có định danh riêng. Một ID không thay thế được ID khác.

| Đối tượng | Định danh cần ghi | Vai trò |
|---|---|---|
| Repository | Repository ID, owner/name, URL nội bộ | Xác định nguồn code và ranh giới quyền |
| Commit | Full commit SHA, tree SHA, parent SHA | Định danh revision source cụ thể |
| Ref | Branch/tag và resolved commit SHA tại thời điểm event | Ghi nhãn tham chiếu; ref có thể thay đổi |
| Pull request | PR number/ID, head SHA, base SHA, author, merge SHA | Liên kết đóng góp và review với commit thực tế |
| Workflow | Path, workflow revision SHA, reusable workflow SHA | Xác định logic điều khiển pipeline |
| Run | Workflow run ID, attempt, event, actor, created/started/completed time | Xác định lần chạy cụ thể |
| Job/step | Job ID, job name, step, action SHA | Xác định đơn vị thực thi và dependency |
| Runner | Runner ID, group, image digest/version, instance ID | Xác định môi trường thực thi |
| Cache | Cache key, cache version/scope, creator run, timestamps | Xác định dữ liệu được tái sử dụng |
| Artifact | Artifact ID/name, digest, size, producer run/job | Xác định đầu ra build |
| Registry object | Registry/repository, package version/tag, manifest digest | Xác định nơi lưu và tham chiếu artifact |
| Deployment | Environment, cluster/account, resource ID, revision, deployed digest | Xác định nơi artifact được sử dụng |

Commit SHA không chứng minh artifact được build từ commit đó nếu thiếu provenance hoặc build record. Run ID không chứng minh artifact nào được tạo nếu không có producer link. Artifact name không chứng minh nội dung nếu không có digest. Thu thập các định danh theo cặp và xác minh mối liên hệ giữa chúng.

## 3. Xác định commit và source revision thực tế

Điều tra cần phân biệt commit được event tham chiếu, commit được workflow checkout và source tree thực sự được build. Một workflow có thể checkout merge commit của pull request, head commit, base commit hoặc một SHA được truyền vào input. Reusable workflow hoặc script có thể checkout thêm repository khác.

Thu thập:

- Repository ID và repository đầy đủ.
- Event type: `push`, `pull_request`, `workflow_dispatch`, `workflow_run` hoặc event khác.
- `ref`, head SHA, base SHA và merge SHA nếu có.
- SHA được checkout trong từng job; không chỉ dựa vào event payload.
- Commit của workflow file và reusable workflow.
- Submodule commit, Git LFS object, vendored source và generated code nếu có.
- Git tag creation/update/deletion audit và branch protection state.
- Pull request author, reviewers, approval, merge actor và thời điểm merge.

Với pull request, cần xác định pipeline test merge commit hay head commit. Với workflow dispatch, kiểm tra input ref và SHA thực tế được checkout. Với reusable workflow, ghi cả caller workflow và callee revision. Nếu build script clone repository khác hoặc tải source archive, ghi nguồn, ref và digest tương ứng.

Không dùng tên branch như `main` làm bằng chứng revision. Hãy resolve branch/tag thành commit SHA tại thời điểm event và so sánh với SHA được checkout. Nếu tag bị di chuyển sau incident, Git hosting audit hoặc immutable event record có thể cần thiết để xác định giá trị ban đầu.

## 4. Kiểm tra lịch sử commit và thay đổi đáng ngờ

Sau khi xác định commit liên quan, xem xét thay đổi trong source và các file điều khiển pipeline. Không giới hạn review ở mã ứng dụng; workflow, script build, Dockerfile, dependency manifest và policy cũng có thể thay đổi đường thực thi.

Các khu vực cần xem:

- `.github/workflows/**` hoặc thư mục pipeline tương đương.
- Reusable workflow, custom action và action metadata.
- `Dockerfile`, build script, Makefile, task runner và bootstrap script.
- Manifest, lockfile, dependency override và package source mapping.
- IaC, Helm chart, Kustomize, deployment manifest và migration script.
- Script tải binary, plugin, toolchain hoặc remote installer.
- CODEOWNERS, branch rules, tag ruleset và required status checks.
- OIDC trust policy, environment protection và runner group configuration nếu có thay đổi cùng thời điểm.

Tìm commit bất thường, force push, tag movement, thay đổi người review, commit được tạo bởi bot hoặc identity lạ, và thay đổi có thể làm giảm security gate. So sánh với revision cuối cùng được xác nhận là tin cậy. Một diff nhỏ như đổi action ref, thêm `permissions: write-all` hoặc bỏ `persist-credentials: false` có thể có tác động lớn hơn nhiều dòng mã ứng dụng.

Giữ commit SHA và patch/diff reference trong incident record. Không checkout hoặc chạy script từ commit nghi vấn trên máy/runner có credential. Có thể đọc source ở môi trường điều tra cô lập, read-only và không có secret.

## 5. Xác định workflow run và attempt liên quan

Một workflow có thể có nhiều lần chạy cho cùng commit, và một run có thể có nhiều attempt do retry hoặc rerun. Cần thu thập run ID và attempt number để tránh gộp các lần chạy khác nhau.

Thông tin cần ghi:

- Workflow run ID và attempt number.
- Workflow path, workflow revision và event type.
- Actor, triggering actor và người yêu cầu rerun nếu có.
- Ref, head SHA, base SHA và resolved checkout SHA.
- Run created/queued/started/completed time cùng timezone.
- Kết quả tổng thể và kết quả từng job.
- Job ID, job name, runner ID và step/action revision.
- Environment, permission, concurrency group và approval state.
- Artifact/cache upload/download reference.
- Cancel/retry/rerun event và người thực hiện.

Một run có thể thành công nhưng attempt sau đã tạo artifact khác hoặc dùng runner khác. Không chỉ lưu trạng thái cuối cùng. Ghi lại các attempt và output của từng attempt, đặc biệt nếu run được rerun sau khi thay đổi secret, workflow hoặc runner.

Nếu nền tảng có audit log riêng cho workflow dispatch, environment approval hoặc runner administration, lấy các record đó để bổ sung timeline. Job log đơn lẻ thường không thể chứng minh ai đã thay đổi setting ở cấp repository/organization.

## 6. Truy vết từng job, step và action được thực thi

Một run có thể gọi nhiều action, container, reusable workflow và script. Khi nghi ngờ một dependency thực thi bị xâm nhập, cần biết chính xác revision hoặc digest được dùng trong từng step.

Thu thập:

- Job ID/name và dependency graph `needs`.
- Step name, `uses` reference và resolved action commit SHA.
- Container image name/digest và registry nguồn.
- Reusable workflow path/ref/SHA và secrets/inputs được truyền.
- Script command, shell, working directory và environment context.
- Exit code, start/end time và log reference.
- Network/download reference nếu có thể thu thập hợp pháp và theo policy.
- Token permission và environment/secret scope của job.

Action được gọi bằng tag như `@v4` cần xác định revision thực tế mà runner đã tải. Nếu nền tảng không lưu resolved SHA, kiểm tra runner log, action cache, dependency mirror hoặc source đã pin để xác minh. Không giả định tag vẫn trỏ đến cùng code ở thời điểm điều tra.

Với container action, ghi digest image thực tế. Với action tải binary trong runtime, xác định URL, version, checksum/chữ ký và nguồn phát hành. Nếu không thể chứng minh revision thực thi, đánh dấu unknown và xem xét rebuild từ dependency đã xác minh.

## 7. Xác định runner và môi trường thực thi

Runner là nơi source, action và script được thực thi; nó cũng có thể là nơi credential được đưa vào. Cần xác định host/container cụ thể và trust level của runner.

Thông tin cần thu thập:

- Runner ID, name, group, labels và repository/organization scope.
- Hosted hay self-hosted; ephemeral hay persistent.
- Instance ID, VM/container ID, hostname và cloud account/project.
- Runner image version/digest, OS/kernel và toolchain.
- Runner agent version và registration lifecycle.
- Job ID được thực thi trên runner và thời gian.
- Workspace, cache, volume và temporary directory reference.
- Network route/egress, metadata access và identity gắn với instance.
- Các job trước/sau đã chạy trên cùng host nếu runner persistent.

Nếu runner persistent dùng chung nhiều job, mở rộng điều tra sang các job khác có thể đã truy cập workspace, process, cache hoặc credential tồn dư. Nếu runner ephemeral, kiểm tra snapshot, volume và cache ngoài instance. Không kết luận “runner sạch” chỉ vì instance đã bị xóa; có thể vẫn còn artifact, cache hoặc log được lưu ở nơi khác.

## 8. Truy vết cache được đọc và ghi trong các run liên quan

Cache có thể chứa dependency đã tải, build output, compiler state hoặc dữ liệu trung gian. Nếu cache được chia sẻ giữa job không tin cậy và job phát hành, một job có thể đầu độc dữ liệu mà job sau tin dùng.

Thu thập cho mỗi cache entry:

- Cache key đầy đủ và cache version/namespace nếu nền tảng có.
- Repository, branch/ref, workflow/job và trust level của writer.
- Run ID/job ID tạo cache và thời điểm ghi.
- Run ID/job ID đọc cache và thời điểm đọc.
- Runner image/toolchain, lockfile và build context liên quan.
- Cache path/content manifest hoặc digest nếu được hỗ trợ.
- Scope chia sẻ: repository, organization, branch hoặc runner host.
- TTL, eviction, restore-key và fallback behavior.
- Credential/config file hoặc dữ liệu nhạy cảm có nguy cơ nằm trong cache.

Đặc biệt kiểm tra restore key rộng có thể khôi phục cache từ branch khác. Một cache key theo tên branch không đủ chứng minh nguồn tin cậy. Xác định writer thực tế và xem job đọc cache có mức đặc quyền cao hơn job tạo cache hay không.

Không tải cache đáng ngờ vào runner có credential để “xem nội dung”. Nếu cần phân tích, export vào môi trường điều tra cô lập, read-only và không có quyền truy cập production. Ghi digest của bản export và nguồn cache. Nếu không có metadata writer hoặc không xác minh được integrity, coi cache là untrusted và không dùng để rebuild.

## 9. Kiểm tra dependency cache và package source

Cache package manager thường giữ archive, package metadata, compiled module hoặc source đã tải. Một package có thể được lấy từ registry nội bộ, public registry hoặc mirror. Điều tra cần biết nguồn và checksum, không chỉ tên package.

Kiểm tra:

- Lockfile digest và commit chứa lockfile.
- Package name, ecosystem, namespace, version và PURL.
- Registry URL, mirror, scope mapping và package source policy.
- Integrity hash/checksum được ghi trong lockfile hoặc metadata.
- Cache key có bao gồm lockfile digest và OS/architecture không.
- Lifecycle/install script có chạy khi restore hoặc cài package không.
- Package có bị overwrite, yanked, deprecated hoặc chuyển owner không.
- SBOM của artifact cuối cùng có phản ánh package thực tế không.

Không mặc định cache hit có nghĩa package đã được xác minh. Cache chỉ cho biết dữ liệu được tìm thấy theo key; cần xác minh checksum với nguồn tin cậy hoặc tải lại từ registry được allowlist. Nếu nghi cache poisoning, quarantine entry và rebuild từ package source đã xác minh.

## 10. Xác định artifact được tạo bởi từng lần chạy

Một run có thể tạo nhiều artifact: binary, archive, container image, SBOM, test report, provenance, deployment bundle hoặc package. Cần liên kết từng artifact với producer job và digest.

Thu thập:

- Artifact ID, name, type, size và retention state.
- Producer workflow run ID, attempt, job ID và commit SHA.
- Artifact digest/checksum và thuật toán hash.
- Upload time, storage location và registry URI.
- Image manifest digest/platform digest nếu là container.
- Tag/version/alias và lịch sử thay đổi tag.
- SBOM digest, provenance reference, signature bundle và test/scan report.
- Download/consume event, principal và downstream run.
- Artifact có bị transform/repackage sau khi tạo không.

Nếu một artifact được download rồi đóng gói lại, đầu ra mới phải có digest mới và record liên kết với input digest. Không coi file có cùng tên hoặc version là cùng artifact. Nếu registry hỗ trợ manifest list/multi-architecture image, phân biệt digest index với digest platform-specific manifest và xác định digest mà runtime thực tế kéo.

## 11. Truy vết tag, version và digest trong registry

Tag và version label có ích cho con người nhưng có thể thay đổi theo quyền registry. Điều tra cần xác định nội dung tại thời điểm publish và nội dung hiện đang được tham chiếu.

Đối với mỗi image/package:

- Ghi registry/repository/namespace và package coordinates.
- Resolve tag/version thành digest hiện tại.
- Lấy audit event cho push, overwrite, delete, retag hoặc replication.
- Xác định principal, token/service account và client đã thực hiện thao tác.
- So sánh digest trong CI upload record, registry manifest và deployment record.
- Xác định mirror/cache có thể đã phục vụ bản khác.
- Ghi consumer đã pull digest nào và thời điểm nào.

Nếu tag `stable` trỏ đến digest khác so với thời điểm deploy, cần tìm event lịch sử để xác định digest ban đầu. Không dùng trạng thái tag hiện tại để suy ra nội dung trong quá khứ. Nếu registry không lưu tag history đủ lâu, đánh dấu khoảng trống evidence và dùng build log, transparency record hoặc consumer metadata để bổ sung.

## 12. Liên kết artifact với provenance và bằng chứng kiểm tra

Provenance giúp xác minh artifact được tạo từ source, builder và invocation nào. Nó không tự chứng minh mọi test/scan đã đạt; các gate cần evidence riêng.

Với từng artifact digest, kiểm tra:

- Provenance subject digest có khớp artifact không.
- Repository/source commit có khớp commit đã xác định không.
- Builder identity, workflow revision và run ID có được chấp nhận không.
- Materials/dependency có khớp lockfile hoặc build record không.
- SBOM subject digest có đúng artifact không.
- Test/scan report tham chiếu đúng digest hoặc source snapshot phù hợp không.
- Scanner/rule/database/policy version và timestamp có đáp ứng freshness không.
- Signature signer identity, issuer, certificate/key ID và transparency evidence có hợp lệ không.
- Approval có gắn với đúng digest và environment không.

Không chỉ kiểm tra “có file provenance” hoặc “có chữ ký”. Một attestation có thể hợp lệ về chữ ký nhưng mô tả artifact khác hoặc builder không được tin cậy. Một test report có thể xanh nhưng thuộc run khác. So sánh subject, source, run ID, identity và policy context.

## 13. Truy vết artifact downstream và deployment

Sau khi xác định artifact được tạo, cần biết nó đã đi đâu. Artifact có thể được copy giữa registry, promote qua môi trường hoặc đóng gói thành release bundle.

Truy vết:

1. Tìm registry upload event và digest đầu ra.
2. Tìm download/pull event theo digest hoặc manifest.
3. Xác định workflow/job consumer, repository và principal.
4. Kiểm tra artifact có được transform, retag hoặc repackage không.
5. Xác định release record, approval và environment.
6. Kiểm tra deployment controller, cluster/account, namespace và resource ID.
7. Đối chiếu digest trong runtime với digest đã được ký/duyệt.
8. Liệt kê các service/replica đang chạy digest liên quan.

Với Kubernetes, có thể cần lấy image reference từ Pod/Deployment/ReplicaSet và đối chiếu `imageID` hoặc runtime-reported digest, không chỉ xem image tag trong manifest. Với cloud deployment service, lấy revision ID và artifact reference từ control plane audit. Với package cài vào host, cần inventory hoặc deployment agent record để xác định version/hash thực tế.

Nếu downstream consumer dùng mirror hoặc pull-through cache, xác định cache có thể đã phục vụ digest nào. Không giả định registry URI giống nhau nghĩa là nội dung giống nhau; so sánh digest.

## 14. Xây dựng timeline và đồ thị quan hệ

Timeline cho biết thứ tự sự kiện; đồ thị quan hệ cho biết các đối tượng liên kết với nhau ra sao. Cả hai cần thiết để đánh giá blast radius.

Ví dụ chuỗi quan hệ:

```text
Repository + Commit SHA
        |
        v
Workflow revision + Event + Run ID
        |
        v
Job/Step + Action SHA + Runner ID
        |
        +----> Cache read/write
        |
        v
Build output + Artifact digest
        |
        +----> SBOM / Provenance / Test / Scan / Signature
        |
        v
Registry object + Tag history
        |
        v
Downstream workflow / Consumer
        |
        v
Environment + Resource + Deployed digest
```

Timeline cần ghi timestamp gốc, timezone, nguồn log và độ tin cậy. Đồng hồ CI, runner, registry và cloud có thể lệch; không tự sắp xếp sự kiện theo timestamp nếu chưa hiểu clock skew. Ghi cả thời điểm xảy ra theo nguồn và thời điểm thu thập.

Đồ thị quan hệ nên có edge rõ như `triggered_by`, `checked_out`, `executed_on`, `read_cache`, `wrote_cache`, `produced`, `signed`, `uploaded`, `downloaded`, `promoted` và `deployed`. Mỗi edge cần source evidence hoặc trạng thái confidence.

## 15. Phân loại mức độ tin cậy của từng liên kết

Không phải mọi liên kết đều có bằng chứng trực tiếp. Dùng trạng thái để tránh kết luận quá mức.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Confirmed | Có log/attestation/audit xác nhận trực tiếp | Registry audit cho thấy run ID đã push digest cụ thể |
| Corroborated | Nhiều nguồn độc lập hỗ trợ cùng kết luận | CI output và registry record cùng chỉ đến một digest |
| Suspected | Có dấu hiệu hợp lý nhưng thiếu xác nhận | Cache key trùng với run đáng ngờ nhưng không có writer metadata |
| Unknown | Không có dữ liệu hoặc retention đã hết | Không còn runner log của job cũ |
| Ruled out | Đã kiểm tra có căn cứ và loại trừ | Deployment audit xác nhận service chưa từng kéo digest đó |

Ghi nguồn, thời điểm và người xác minh cho từng claim. Không nâng `suspected` thành `confirmed` chỉ vì nhiều báo cáo sao chép cùng một nguồn alert. Cần tìm nguồn độc lập như registry audit, cloud audit hoặc provenance signature.

## 16. Bảo toàn dữ liệu và chain of custody

Khi thu thập log, cache hoặc artifact, giữ bản gốc read-only và ghi metadata về cách thu thập. Không chạy artifact hoặc cache nghi vấn trong môi trường có credential.

Mỗi evidence item nên có:

- Evidence ID, mô tả và nguồn.
- Object identifier: commit SHA, run/job ID, cache key, artifact digest hoặc deployment ID.
- Timestamp nguồn và timestamp thu thập, kèm timezone.
- Người/service thu thập và phương pháp export.
- Checksum của bản export và vị trí lưu.
- Quyền truy cập, classification và retention.
- Lịch sử chuyển giao, truy cập và tạo bản sao.
- Ghi chú redaction/transform nếu có.

Nếu cần phân tích cache hoặc binary, tạo bản sao trong sandbox cô lập, không có secret và không có quyền truy cập production. Giữ bản gốc ở kho evidence. Hash giúp phát hiện thay đổi sau khi thu thập nhưng không tự xác minh nguồn ban đầu; cần đối chiếu audit và identity của nguồn.

Không ghi token, private key hoặc secret dạng rõ vào report. Dùng key ID, session ID, principal ID và reference đến secret manager. Nếu log gốc chứa secret, hạn chế quyền truy cập, giữ bản gốc theo quy trình và tạo bản redacted riêng để chia sẻ.

## 17. Ví dụ truy vấn Git để xác định commit và workflow change

Các lệnh sau chỉ đọc repository và minh họa cách lấy định danh. Chạy trong bản sao điều tra read-only, không chạy script hoặc hook từ revision đáng ngờ.

```bash
# Xác định commit, tree và parent.
git show --no-patch --format=fuller <COMMIT_SHA>
git rev-parse <COMMIT_SHA>^{tree}
git rev-list --parents -n 1 <COMMIT_SHA>

# Xem các file pipeline/dependency thay đổi trong commit.
git diff-tree --no-commit-id --name-status -r <COMMIT_SHA>
git show --format=fuller -- .github/workflows/

# So sánh với revision cuối cùng được xác nhận tin cậy.
git diff --stat <TRUSTED_COMMIT_SHA>..<COMMIT_SHA>
git diff <TRUSTED_COMMIT_SHA>..<COMMIT_SHA> -- \
  .github/workflows/ Dockerfile Makefile \
  package-lock.json pnpm-lock.yaml poetry.lock

# Resolve ref hiện tại; cần dùng audit/event history để xác định ref tại thời điểm cũ.
git rev-parse refs/heads/main
git rev-parse refs/tags/v<RELEASE_VERSION>^{commit}
```

Các giá trị trong dấu ngoặc nhọn là placeholder. `git rev-parse` cho biết ref hiện tại trong bản clone, không chứng minh ref trỏ đến SHA nào trong quá khứ. Dùng CI event record, Git hosting audit hoặc bản mirror có lịch sử để xác định giá trị tại thời điểm incident. Không chạy hook, build script hoặc test từ commit nghi vấn trên máy có credential.

## 18. Ví dụ truy vết artifact theo digest

Với container image, ghi nhận digest thay vì chỉ tên/tag. Ví dụ lệnh dưới đây đọc metadata registry bằng công cụ đã được phê duyệt; cú pháp cụ thể tùy registry và phiên bản công cụ.

```bash
IMAGE="registry.example.com/acme/payments-api"
TAG="v4.2.0"

# Resolve tag hiện tại thành digest để đối chiếu; đây không phải lịch sử tag.
crane digest "${IMAGE}:${TAG}"

# Inspect metadata của image đã được định danh bằng digest.
crane manifest "${IMAGE}@sha256:<RECORDED_DIGEST>" > image-manifest.json
sha256sum image-manifest.json
```

`<RECORDED_DIGEST>` phải lấy từ CI upload record, registry audit hoặc deployment record. Lệnh resolve tag hiện tại chỉ cho biết trạng thái hiện tại; không dùng nó để suy ra digest trong quá khứ. Nếu cần bằng chứng lịch sử, lấy registry audit/manifest retention hoặc transparency record. Bản manifest export cần được hash và lưu như evidence.

## 19. Ví dụ record truy vết source-to-artifact

Record khái niệm sau giúp liên kết các định danh. Đây không phải schema bắt buộc của CI platform.

```yaml
incident_id: INC-<ID>
repository:
  id: <REPOSITORY_ID>
  name: acme/payments-api
  event: push
  ref: refs/tags/v4.2.0
  commit_sha: <FULL_COMMIT_SHA>
workflow:
  path: .github/workflows/release.yml
  revision_sha: <WORKFLOW_COMMIT_SHA>
  run_id: <RUN_ID>
  attempt: 2
jobs:
  - job_id: <JOB_ID>
    name: build
    runner_id: <RUNNER_ID>
    runner_image_digest: sha256:<RUNNER_IMAGE_DIGEST>
    actions:
      - reference: <ACTION_REFERENCE>
        resolved_sha: <ACTION_COMMIT_SHA>
cache:
  - key: <CACHE_KEY>
    writer_run_id: <WRITER_RUN_ID>
    reader_run_id: <READER_RUN_ID>
    confidence: suspected
artifact:
  name: payments-api
  digest: sha256:<ARTIFACT_DIGEST>
  producer_run_id: <RUN_ID>
  registry: registry.example.com/acme/payments-api
  provenance_ref: <ATTESTATION_REFERENCE>
consumers:
  - environment: production
    deployment_id: <DEPLOYMENT_ID>
    deployed_digest: sha256:<DEPLOYED_DIGEST>
    confidence: unknown
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Không điền giá trị suy đoán. Mỗi trường cần có evidence reference và trạng thái confidence trong incident record thực tế. Không dùng record này làm authorization policy; nó phục vụ truy vết và điều phối điều tra.

## 20. Những lỗi truy vết thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu branch/tag | Không xác định được source revision tại thời điểm event | Lưu full commit SHA và resolved ref history |
| Gộp nhiều attempt của một run | Nhầm artifact/log giữa các lần chạy | Ghi run ID, attempt và job ID riêng |
| Không lưu workflow revision | Không biết logic pipeline nào đã thực thi | Lưu workflow file SHA, reusable workflow và action SHA |
| Dựa vào action tag | Không biết code thực tế đã tải | Xác định resolved commit SHA hoặc đánh dấu unknown |
| Không ghi runner ID/image | Bỏ sót host dùng chung hoặc image bị thay | Thu thập runner identity, group, image digest và lifecycle |
| Cache key chỉ theo branch | Không xác định writer hoặc trust level | Thu thập cache key, scope, writer/reader run và content digest |
| Coi cache hit là cache sạch | Có thể sử dụng dữ liệu bị đầu độc | Xác minh writer, integrity và rebuild nếu không tin cậy |
| Dựa vào artifact name/version | Nhầm nội dung khác nhau | Dùng digest và producer run/job link |
| Chỉ resolve tag hiện tại | Mất lịch sử tag movement | Dùng registry audit và deployment record lịch sử |
| Không truy downstream consumer | Bỏ sót service đã deploy artifact nghi vấn | Tìm pull event, deployment ID và runtime digest |
| Chạy artifact/cache nghi vấn để kiểm tra | Có thể kích hoạt mã độc hoặc lộ credential | Phân tích trong sandbox cô lập, read-only |
| Không lưu chain of custody | Khó chứng minh evidence không bị thay đổi | Ghi nguồn, collector, timestamp, checksum và access history |

## 21. Checklist xác định commit, run, cache và artifact liên quan

- [ ] Repository ID, event, actor, ref, head/base/merge SHA và checkout SHA được ghi.
- [ ] Workflow path/revision, reusable workflow SHA, action SHA và container digest được xác định.
- [ ] Run ID, attempt, job ID, step, runner ID và thời gian được ghi riêng.
- [ ] Runner group, image digest, ephemeral/persistent state, workspace và cache scope được xác định.
- [ ] Commit diff bao gồm workflow, build script, dependency, Dockerfile và deployment config được rà soát.
- [ ] Cache key, writer/reader run, trust level, lockfile và nội dung/digest liên quan được truy vết.
- [ ] Artifact ID/name/type, producer run/job, digest, registry URI và tag history được ghi.
- [ ] Provenance subject, source, builder, run ID và materials được xác minh.
- [ ] SBOM, test/scan report, signature và approval gắn với đúng digest hoặc source snapshot.
- [ ] Registry push/pull/delete/retag event và principal được kiểm tra.
- [ ] Downstream workflow, consumer, environment, resource ID và deployed digest được xác định.
- [ ] Timeline có timestamp nguồn, timezone, collector và độ tin cậy.
- [ ] Các liên kết được đánh dấu confirmed/corroborated/suspected/unknown/ruled out.
- [ ] Evidence được export read-only, hash, lưu nguồn và chain of custody.
- [ ] Cache/artifact đáng ngờ không được chạy trên runner có credential hoặc production access.
- [ ] Khoảng trống log/retention và giả thuyết chưa xác minh có owner xử lý.

## 22. Chuyển kết quả truy vết thành quyết định containment

Sau khi dựng được chuỗi quan hệ ban đầu, nhóm incident có thể xác định điểm chặn phù hợp. Nếu một commit đáng ngờ chỉ ảnh hưởng một workflow, có thể freeze workflow/repository đó. Nếu một cache entry bị ghi bởi job không tin cậy và được job release đọc, cần quarantine cache và đánh giá artifact được tạo từ entry đó. Nếu một digest đã được deploy, cần xác định service/environment và quyết định chặn promotion, isolate hoặc rollback theo quy trình vận hành.

Mỗi quyết định nên tham chiếu các định danh đã xác minh:

- Commit SHA và workflow revision cần chặn.
- Run/job/attempt cần cancel hoặc giữ lại.
- Runner ID/pool cần drain hoặc cô lập.
- Cache key/scope cần quarantine hoặc invalidate.
- Artifact digest/tag/package version cần block.
- Signer/principal/session cần revoke hoặc tạm dừng.
- Deployment ID/environment/service cần pause hoặc đánh giá.

Không dùng tên chung như “release mới nhất” hoặc “runner của team” trong yêu cầu containment nếu có thể xác định ID cụ thể. Nếu chưa biết digest hoặc run ID, ghi rõ unknown và giao owner truy vấn nguồn dữ liệu. Khi scope mở rộng hoặc thu hẹp, cập nhật incident record và thông báo các owner bị ảnh hưởng.

Truy vết commit, run, cache và artifact là bước nối các dấu vết rời rạc thành một chuỗi có thể kiểm chứng. Dùng commit SHA và workflow revision để xác định mã đã thực thi; run/job/runner ID để xác định môi trường thực thi; cache key và writer/reader metadata để đánh giá dữ liệu tái sử dụng; artifact digest và registry/deployment record để xác định nội dung đã phát hành và nơi đã tiêu thụ. Khi mỗi liên kết có nguồn, thời gian, confidence và chain of custody, nhóm có thể giới hạn đúng phạm vi sự cố, bảo toàn bằng chứng và đưa ra quyết định containment dựa trên dữ liệu thay vì suy đoán.
