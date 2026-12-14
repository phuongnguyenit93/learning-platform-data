# Liên kết artifact với lần chạy nguồn thay vì chọn theo tên gần nhất

Trong mô hình nhiều pipeline, một workflow có thể tạo artifact rồi kích hoạt workflow khác để kiểm thử, ký, promote hoặc triển khai. Nếu pipeline nhận chỉ tìm artifact có tên `latest`, `release` hoặc bản mới nhất của một nhánh, nó có thể lấy nhầm kết quả từ một lần chạy khác. Hai lần build có thể chạy đồng thời; một lần retry có thể tạo artifact mới; một pull request không đáng tin có thể tạo artifact cùng tên với bản phát hành. Tên artifact không xác định được chính xác lần chạy đã tạo ra nội dung.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, pipeline nhận phải liên kết artifact với **đúng lần chạy nguồn đã được xác định và xác minh**. Handoff cần mang định danh producer run/attempt, repository, workflow, source commit và artifact digest. Consumer xác minh danh tính producer, trạng thái run, revision nguồn, bằng chứng provenance và nội dung nhận được trước khi sử dụng. Nếu không thể xác minh đúng lần chạy hoặc artifact đã hết hạn, pipeline phải dừng và yêu cầu xử lý rõ ràng; không tự chuyển sang artifact gần nhất.

## 1. Vì sao chọn artifact theo tên gần nhất nguy hiểm?

Tên là nhãn dễ đọc, không phải định danh bảo mật. Một repository có thể chứa nhiều artifact cùng tên được tạo bởi các lần chạy, nhánh, commit hoặc môi trường khác nhau.

Các tình huống thường gây chọn nhầm:

- Hai lần chạy trên cùng nhánh hoàn tất không theo thứ tự bắt đầu; lần chạy cũ có thể kết thúc sau và trở thành artifact “mới nhất” theo thời gian upload.
- Một build từ pull request và một build từ nhánh phát hành tạo artifact cùng tên.
- Workflow retry tạo attempt mới, nhưng consumer tải artifact của attempt trước.
- Matrix build tạo nhiều artifact cho các kiến trúc hoặc cấu hình khác nhau; consumer chọn một bản bất kỳ.
- Pipeline release chạy sau một build khác trên cùng branch và lấy nhầm artifact vừa được upload gần nhất.
- Một người hoặc job có quyền ghi đè tag/tên artifact.
- Consumer bị trì hoãn trong queue; khi chạy, artifact mới hơn đã xuất hiện và che mất artifact được trigger ban đầu.
- Nhiều repository hoặc workflow dùng cùng tên artifact trong một registry hoặc kho lưu trữ chung.

Hậu quả có thể là kiểm thử một binary nhưng triển khai binary khác, đưa mã chưa review vào production, ký nhầm artifact hoặc tạo provenance không khớp với nội dung đang chạy. Đây là lỗi liên kết nguồn gốc và ranh giới tin cậy, không chỉ là lỗi chọn file.

## 2. Phân biệt tên artifact với định danh lần chạy nguồn

Một handoff an toàn cần định danh cả producer và artifact. Tên artifact có thể được giữ để dễ đọc, nhưng consumer phải dùng định danh bất biến hoặc duy nhất của lần chạy và nội dung.

| Thành phần | Ví dụ thông tin | Vai trò |
|---|---|---|
| CI platform/tenant | Nền tảng, tổ chức hoặc project | Xác định không gian run ID |
| Repository nguồn | Repository ID và namespace | Xác định nơi mã được lấy |
| Workflow/pipeline | Workflow ID và định nghĩa pipeline | Xác định quy trình tạo artifact |
| Workflow revision | Commit của file workflow/pipeline definition | Xác định logic build đã chạy |
| Producer run | Run ID và attempt | Xác định lần thực thi cụ thể |
| Producer job | Job/step ID hoặc matrix key | Xác định bước tạo artifact |
| Source revision | Commit SHA đầy đủ, PR/ref và trigger | Xác định mã nguồn được build |
| Artifact identity | Artifact ID, package/image name và version | Xác định đối tượng được lưu |
| Content digest | SHA-256 hoặc digest OCI | Xác định chính xác nội dung |
| Provenance | Attestation tham chiếu digest và builder | Chứng minh nguồn và quy trình tạo |

Run ID chỉ có ý nghĩa trong phạm vi nền tảng, project/repository và workflow tương ứng. Cần lưu các trường này cùng nhau. Với hệ thống có run attempt, lưu cả attempt vì lần chạy lại có thể tạo output khác dù run ID gốc không đổi.

## 3. Truyền định danh producer qua sự kiện handoff

Pipeline nhận nên lấy định danh producer từ sự kiện hoặc record handoff được tạo bởi hệ thống tin cậy. Không tự tìm run gần nhất bằng branch hoặc tên workflow sau khi consumer bắt đầu.

Một sự kiện handoff tối thiểu nên chứa:

- CI platform và repository ID của producer.
- Workflow/pipeline ID được phép tạo artifact.
- Run ID, attempt và job/artifact ID tạo ra output.
- Source commit SHA đầy đủ và ref/trigger liên quan.
- Artifact name để hiển thị, cùng digest để xác minh nội dung.
- Kết quả producer run và thời điểm hoàn tất.
- Provenance/attestation reference và digest nếu có.
- Mã định danh handoff/event để consumer chống xử lý nhầm hoặc lặp.

Consumer cần xác minh sự kiện đến từ nền tảng hoặc kênh đã xác thực. Nếu người dùng có thể truyền một `run_id` tùy ý qua input thủ công, consumer phải kiểm tra lại repository, workflow, trigger, source revision và quyền của người yêu cầu. Không tin một payload chỉ vì nó có cú pháp hợp lệ.

## 4. Xác minh producer trước khi tải artifact

Trước khi truy cập kho artifact, consumer cần kiểm tra producer run thuộc nguồn tin cậy và đáp ứng điều kiện handoff.

Các kiểm tra cần thực hiện:

1. CI platform, tổ chức/project và repository ID đúng allowlist.
2. Workflow ID và workflow definition revision đúng quy trình được phê duyệt.
3. Trigger hợp lệ, ví dụ push lên protected branch hoặc release tag đã được xác minh.
4. Run conclusion là thành công; các job bắt buộc đã hoàn tất.
5. Run ID và attempt khớp với sự kiện handoff.
6. Source commit SHA đúng revision consumer mong đợi hoặc revision được approval chỉ định.
7. Pull request đến từ fork hoặc nguồn không tin cậy không được coi là producer phát hành.
8. Builder identity và provenance đáp ứng policy nếu artifact sẽ được ký, promote hoặc deploy.

Không chỉ kiểm tra `conclusion=success`. Một workflow có thể thành công nhưng chạy từ nhánh không tin cậy, workflow definition bị thay đổi hoặc bỏ qua job bảo mật. Consumer phải kiểm tra danh tính, revision và các điều kiện phát hành phù hợp.

## 5. Chọn artifact bằng run ID và attempt cụ thể

Khi đã xác minh producer, consumer tải artifact từ đúng run/attempt đã được sự kiện chỉ định. Nếu API của nền tảng hỗ trợ artifact ID, dùng artifact ID cùng run ID; nếu chỉ hỗ trợ tên, ràng buộc truy vấn vào đúng run và kiểm tra kết quả trả về không mơ hồ.

- Không gọi API kiểu “download latest artifact for branch” trong pipeline phát hành.
- Không tìm artifact bằng tên toàn cục mà bỏ qua repository hoặc workflow nguồn.
- Không tự chọn phần tử đầu tiên/cuối cùng khi API trả về nhiều artifact cùng tên.
- Kiểm tra artifact thuộc đúng run ID, attempt và producer job.
- Kiểm tra artifact chưa hết hạn, chưa bị thu hồi và đúng loại output dự kiến.
- Tính digest nội dung sau khi tải và so sánh với digest trong handoff/provenance.
- Nếu artifact không còn tồn tại, fail rõ ràng; yêu cầu producer build lại và tạo handoff mới.

Một số nền tảng CI có cách biểu diễn run attempt hoặc artifact ID khác nhau. Dùng API chính thức và ghi nhận định danh thực tế mà nền tảng trả về. Không tự suy diễn attempt từ timestamp hoặc tên artifact.

## 6. Gắn source commit với sự kiện kích hoạt

Consumer cần xác minh artifact được build từ đúng revision mà sự kiện downstream dự định xử lý. Ví dụ, nếu workflow deploy được kích hoạt bởi release commit `A`, artifact producer phải có source commit `A` hoặc một revision được release policy cho phép.

- So sánh commit SHA trong handoff với commit SHA của event downstream.
- Với pull request, phân biệt head SHA, merge SHA và commit cuối cùng thực sự được build.
- Với tag, xác minh tag trỏ đến commit được duyệt; không chỉ tin tên tag.
- Với merge queue hoặc generated merge commit, lưu revision cây mã thực tế được build.
- Nếu producer build nhiều target từ cùng commit, gắn từng digest với platform/target cụ thể.
- Nếu source thay đổi sau khi artifact được tạo, yêu cầu build mới thay vì tái sử dụng artifact cũ theo tên.

Không dùng branch name như `main` làm bằng chứng duy nhất. Branch có thể di chuyển giữa lúc producer chạy và consumer bắt đầu.

## 7. Hạn chế quyền truy cập artifact giữa các pipeline

Pipeline nhận thường chỉ cần đọc một artifact từ producer cụ thể. Nó không cần quyền quản trị toàn bộ registry hoặc quyền đọc tất cả repository.

- Cấp quyền read-only cho repository/artifact cần thiết.
- Giới hạn token theo project, repository, workflow hoặc resource nếu nền tảng hỗ trợ.
- Dùng workload identity/OIDC và credential ngắn hạn thay cho personal access token dài hạn.
- Ràng buộc issuer, audience, repository, workflow và environment trong trust policy.
- Không truyền token ghi registry hoặc token deploy từ producer sang consumer.
- Tách quyền tải artifact, xác minh chữ ký, ký lại, promote và deploy.
- Audit thao tác đọc artifact, truy vấn run, tải report và truy cập registry.

Nếu consumer cần truy cập repository khác, xác định rõ chủ sở hữu và phê duyệt quan hệ tin cậy. Không mở quyền toàn tổ chức chỉ để tải một artifact.

## 8. Xử lý retry, re-run và chạy đồng thời

Retry làm cho khái niệm “lần chạy nguồn” cần chính xác hơn. Một run có thể có nhiều attempt; các attempt có thể tạo artifact khác nhau do thay đổi dependency, runner, cache hoặc đầu vào ngoài.

Quy tắc nên áp dụng:

- Handoff phải ghi run ID và attempt cụ thể.
- Mỗi attempt tạo artifact có ID/digest riêng; tránh ghi đè tên artifact dùng chung.
- Consumer chỉ dùng attempt được event hoặc approval chỉ định.
- Nếu attempt mới được chấp nhận, producer phát hành handoff mới; không sửa ngầm handoff cũ.
- Nếu run bị hủy hoặc thất bại, consumer không được dùng artifact dang dở từ attempt đó.
- Khi có nhiều run cùng branch, consumer không được suy ra run đúng bằng thời điểm kết thúc hoặc upload.
- Giữ quan hệ giữa run gốc, attempt, artifact và event để phục vụ điều tra.

Concurrency control có thể giúp tránh hai release cùng ghi vào một tag, nhưng không thay thế việc định danh producer. Dù pipeline được tuần tự hóa, vẫn cần liên kết digest với run/attempt cụ thể.

## 9. Xử lý matrix build và nhiều artifact đầu ra

Matrix build có thể tạo artifact riêng cho hệ điều hành, kiến trúc, runtime hoặc feature set. Nếu các artifact dùng chung tên, consumer có thể tải nhầm target hoặc chỉ lấy một phần kết quả.

- Đặt artifact identity riêng cho mỗi matrix key/target.
- Lưu platform, architecture, compiler/toolchain và build flags trong manifest.
- Tạo một manifest tổng hợp liệt kê tất cả output mong đợi cùng digest.
- Consumer kiểm tra tập artifact nhận được có đầy đủ, không thiếu và không trùng.
- Chọn target theo môi trường đích, không theo thứ tự trả về của API.
- Nếu có bước merge/package nhiều artifact, ghi rõ input digest và output digest.
- Không gộp artifact từ nhiều producer run khác nhau trừ khi policy cho phép và manifest ghi rõ quan hệ.

Ví dụ: release cần cả image `linux/amd64` và `linux/arm64`. Handoff phải chứa digest của từng image và digest index/manifest tổng hợp nếu được tạo. Consumer kiểm tra cả hai target trước khi promote.

## 10. Ranh giới tin cậy khi artifact đến từ pull request hoặc fork

Artifact do pull request từ fork hoặc nhánh chưa được tin cậy tạo ra là dữ liệu không đáng tin. Một pipeline downstream có thể chạy với quyền cao hơn producer, vì vậy việc tải artifact rồi thực thi script, binary hoặc test package có thể tạo đường nâng quyền.

- Không thực thi nội dung artifact từ PR/fork trong job có secret, token ghi registry, signing key hoặc quyền deploy.
- Nếu cần kiểm tra artifact, dùng runner tạm thời, sandbox và không có credential nhạy cảm.
- Không dùng artifact như một script cấu hình workflow tin cậy.
- Kiểm tra archive path, symlink, file đặc biệt và kích thước trước khi giải nén.
- Tách job nhận/kiểm tra dữ liệu khỏi job ký, publish hoặc deploy.
- Chỉ cho phép artifact từ protected branch hoặc release workflow đi vào luồng phát hành.
- Nếu cần đưa kết quả PR vào hệ thống tập trung, xử lý report như dữ liệu không tin cậy và xác thực cấu trúc trước khi upload.

Đặc biệt cẩn trọng với mô hình workflow được kích hoạt sau khi workflow PR hoàn tất. Downstream có thể nhận token hoặc quyền mặc định cao hơn. Phải xác minh nguồn run và không thực thi nội dung PR trong context có đặc quyền.

## 11. Xác minh digest, chữ ký và provenance sau khi tải

Ngay cả khi artifact được tải từ đúng run, nội dung vẫn cần được xác minh. Quyền truy cập đúng nguồn không bảo đảm file chưa bị thay đổi hoặc không bị thay thế.

1. Tải artifact theo run ID/attempt/artifact ID đã xác minh.
2. Kiểm tra registry/storage source và metadata trả về.
3. Tính digest của file hoặc package nhận được.
4. So sánh digest với handoff manifest và provenance subject.
5. Xác minh chữ ký/attestation theo trust root độc lập.
6. Kiểm tra repository, commit, workflow và builder claims trong provenance.
7. Kiểm tra SBOM, scan result và security gate gắn với đúng digest.
8. Chỉ sau khi tất cả điều kiện đạt mới cho phép bước tiếp theo.

Nếu artifact được đóng gói lại hoặc chuyển đổi giữa các registry, lưu digest nguồn và đích cùng bằng chứng chuyển đổi. Không coi artifact đã biến đổi là cùng một nội dung chỉ vì tên hoặc version giống nhau.

## 12. Manifest handoff có thể kiểm chứng

Producer nên tạo manifest mô tả artifact và lần chạy đã tạo ra nó. Manifest được lưu cùng artifact hoặc gửi qua một kênh handoff có xác thực; consumer xác minh chữ ký hoặc digest manifest trước khi tin các trường bên trong.

Ví dụ JSON khái niệm:

```json
{
  "handoff_id": "<unique-event-id>",
  "producer": {
    "platform": "ci.example.invalid",
    "repository_id": "<repository-id>",
    "workflow_id": "release-build",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<producer-run-id>",
    "attempt": 1,
    "job_id": "build-linux-amd64",
    "conclusion": "success"
  },
  "source": {
    "commit": "<full-source-commit-sha>",
    "ref": "refs/heads/main",
    "trigger": "push"
  },
  "artifact": {
    "id": "<artifact-id>",
    "name": "service-api-linux-amd64",
    "digest": "sha256:<artifact-digest>",
    "platform": "linux/amd64"
  },
  "evidence": {
    "provenance": "<attestation-reference>",
    "sbom": "<sbom-reference>",
    "security_gate": "passed"
  }
}
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Manifest thật cần có schema/version, timestamp, digest của các bằng chứng và chữ ký/attestation phù hợp. Không chấp nhận `conclusion`, `repository_id` hoặc `digest` chỉ vì chúng xuất hiện trong JSON; consumer phải đối chiếu với API nền tảng và trust policy.

## 13. Ví dụ lựa chọn artifact đúng lần chạy

YAML dưới đây mô tả ý định cấu hình ở mức khái niệm:

```yaml
handoff:
  producer:
    repository_id: approved-source-repository
    workflow_id: release-build
    run_id: event.producer_run_id
    attempt: event.producer_attempt
    source_commit: event.source_commit
  artifact:
    artifact_id: event.artifact_id
    expected_digest: event.artifact_digest
  validation:
    require_successful_run: true
    require_protected_source: true
    require_workflow_allowlist: true
    require_commit_match: true
    verify_digest: true
    verify_provenance: true
  selection:
    mode: exact-producer-run
    allow_latest_fallback: false
```

Đây không phải schema của một nền tảng CI cụ thể. Trong workflow thật, lấy run ID/attempt từ event context đã xác thực hoặc record handoff có chữ ký. Nếu dùng API tải artifact, truyền đúng run ID và artifact ID theo tài liệu nền tảng, sau đó xác minh response. Không thay `event.producer_run_id` bằng truy vấn run mới nhất của branch.

Với GitHub Actions dùng sự kiện `workflow_run`, trường `github.event.workflow_run.id` đại diện cho run nguồn của sự kiện; cần xác minh thêm repository, workflow, conclusion, head SHA/ref và attempt/artifact tương ứng. Không dùng `workflow_run` như bằng chứng rằng artifact từ PR là đáng tin hoặc an toàn để thực thi.

## 14. Xử lý artifact thiếu, hết hạn hoặc không khớp

Khi artifact của đúng run không còn truy cập được, không tìm artifact gần nhất để thay thế. Cần phân biệt các trường hợp:

- **Artifact hết retention:** yêu cầu producer build lại từ revision đã xác minh, tạo digest và handoff mới.
- **Run thất bại/hủy:** không dùng output dở dang; chạy lại producer theo quy trình.
- **Artifact ID không tồn tại:** kiểm tra handoff, quyền truy cập và lịch sử xóa; không đoán bằng tên.
- **Digest không khớp:** cách ly file, giữ log và điều tra nguồn/đường truyền/cache.
- **Provenance thiếu hoặc chữ ký sai:** dừng promotion/deploy cho đến khi có bằng chứng hợp lệ.
- **Source commit không khớp:** xác định event/producer nào sai; tạo handoff mới gắn với revision đúng.
- **Nhiều artifact trùng tên:** dùng artifact ID và digest; nếu không phân biệt được, fail closed.

Không tự động chuyển sang artifact từ run khác chỉ để pipeline tiếp tục. Nếu cần ngoại lệ khẩn cấp, phải có phê duyệt, phạm vi, lý do, digest cụ thể và thời hạn; ngoại lệ không được biến thành fallback mặc định.

## 15. Liên kết handoff với promotion và deployment

Consumer cần giữ nguyên mối liên hệ từ producer đến các giai đoạn tiếp theo:

- Ghi producer run/attempt, source commit và artifact digest trong deployment request.
- Kiểm tra digest trước khi promote sang registry hoặc môi trường tiếp theo.
- Dùng cùng digest qua staging và production nếu không có bước chuyển đổi nội dung.
- Nếu ký hoặc đóng gói lại tạo nội dung mới, ghi digest mới và quan hệ với digest đầu vào.
- Lưu consumer run ID, workflow revision, actor, approval và kết quả.
- Ghi digest thực tế được runtime tải/chạy, không chỉ version label.
- Khi rollback, tham chiếu artifact digest đã xác minh và producer run tương ứng.

Điều này giúp truy vết hai chiều: từ một deployment có thể tìm producer run và commit; từ producer run có thể biết artifact nào đã được promote hoặc deploy.

## 16. Ví dụ luồng handoff an toàn

```mermaid
flowchart TD
    A[Producer workflow builds source commit] --> B[Create artifact and compute digest]
    B --> C[Create signed handoff manifest]
    C --> D[Emit authenticated producer event]
    D --> E[Consumer validates repository/workflow/run/attempt]
    E --> F[Check source commit and producer conclusion]
    F --> G[Download artifact by exact run and artifact ID]
    G --> H[Verify digest, signature and provenance]
    H --> I{All checks pass?}
    I -->|No| J[Stop and quarantine; investigate]
    I -->|Yes| K[Run consumer checks and policy gates]
    K --> L[Promote/deploy exact digest]
    L --> M[Record producer and consumer run linkage]
```

Consumer event và manifest cần được bảo vệ khỏi giả mạo. Nếu hệ thống dùng queue hoặc event bus, xác thực producer, chống replay khi cần và lưu correlation ID để nối event với lần xử lý downstream.

## 17. Checklist liên kết artifact với đúng producer run

- [ ] Handoff mang CI platform, project/repository ID, workflow ID và workflow revision.
- [ ] Run ID, attempt, job/artifact ID và source commit SHA được truyền rõ ràng.
- [ ] Consumer lấy định danh từ event/manifest đã xác thực, không truy vấn `latest`.
- [ ] Producer repository, workflow, trigger, ref và conclusion được kiểm tra theo allowlist.
- [ ] Source commit khớp revision mà downstream dự định xử lý.
- [ ] Artifact được tải từ đúng run/attempt và artifact ID; không chọn theo tên toàn cục.
- [ ] Digest nội dung được tính lại và so sánh với handoff/provenance.
- [ ] Chữ ký, provenance, SBOM và security gate tham chiếu đúng digest.
- [ ] Matrix outputs có định danh theo platform/target và manifest tổng hợp.
- [ ] Retry/re-run có attempt riêng; artifact của attempt khác không bị dùng nhầm.
- [ ] Artifact từ PR/fork không đáng tin không được thực thi trong job có đặc quyền.
- [ ] Consumer dùng quyền read-only và credential ngắn hạn cho đúng repository/artifact.
- [ ] Artifact hết hạn hoặc thiếu bằng chứng làm pipeline dừng; không fallback sang bản mới nhất.
- [ ] Promotion/deploy lưu liên kết producer run, consumer run và digest thực tế.
- [ ] Có audit event cho tải, xác minh, từ chối, ngoại lệ và deploy.

## 18. Hồ sơ cần lưu để kiểm toán

Với mỗi lần handoff, lưu:

1. **Sự kiện:** handoff/event ID, nguồn phát, thời điểm, correlation ID và xác thực event.
2. **Producer:** CI platform, repository ID, workflow ID/revision, run ID, attempt, job và conclusion.
3. **Source:** commit SHA, ref, trigger, PR/review và trạng thái trust của nguồn.
4. **Artifact:** artifact ID, tên, loại, version, digest, platform và vị trí lưu.
5. **Bằng chứng:** manifest, chữ ký, provenance, SBOM, scan result và digest của từng bằng chứng.
6. **Consumer:** workflow/run/attempt, danh tính workload, quyền truy cập và quyết định xác minh.
7. **Kết quả:** tải thành công/thất bại, digest thực tế, lý do từ chối, quarantine hoặc exception.
8. **Tiếp nhận/phát hành:** promotion record, approver, môi trường, deployment ID và digest runtime.
9. **Lịch sử:** retry, artifact hết hạn, handoff thay thế, thay đổi policy và thao tác thủ công.

Rà soát lại khi thay CI platform, API artifact, event trigger, matrix strategy hoặc retention policy. Handoff an toàn phải chỉ rõ artifact nào được tạo bởi producer run nào, từ commit nào và attempt nào; consumer phải xác minh các quan hệ đó trước khi dùng. Tên gần nhất chỉ là tiện ích hiển thị, không phải cơ chế lựa chọn artifact cho phát hành.
