# Ranh giới tin cậy khi gọi pipeline dùng chung hoặc pipeline ở kho khác

Pipeline CI/CD thường gọi workflow dùng chung, pipeline ở repository khác hoặc dịch vụ build do một nhóm nền tảng quản lý. Cách tổ chức này giúp chuẩn hóa build, scan, ký artifact và deploy, nhưng cũng tạo thêm ranh giới tin cậy. Một repository gọi pipeline bên ngoài đang trao cho mã và workflow bên ngoài quyền chạy trong ngữ cảnh của mình. Nếu pipeline dùng chung bị thay đổi, tham chiếu không được pin, nhận input không an toàn hoặc được cấp secret quá rộng, tác động có thể lan đến nhiều repository và môi trường.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xác định rõ bên gọi (caller), bên được gọi (callee), chủ sở hữu của từng phần workflow, danh tính thực thi, quyền và dữ liệu đi qua ranh giới. Pipeline dùng chung chỉ được nhận quyền tối thiểu, phiên bản đã được xác minh và input theo hợp đồng rõ ràng. Caller phải kiểm tra nguồn và phiên bản callee; callee phải xác thực caller và không mặc nhiên tin mọi tham số, artifact hoặc event payload nhận được. Mỗi lần gọi cần để lại bằng chứng về workflow revision, identity, permissions, inputs, outputs và kết quả.

## 1. Nhận diện các ranh giới tin cậy

Một pipeline gọi workflow ở repository khác có thể liên quan đến nhiều chủ sở hữu và miền quyền khác nhau:

- **Caller repository:** nơi chứa mã ứng dụng, workflow kích hoạt và cấu hình đầu vào.
- **Reusable workflow repository:** nơi nhóm nền tảng hoặc nhóm bảo mật quản lý workflow dùng chung.
- **Action/plugin repository:** nơi lưu logic được workflow gọi ở từng step.
- **Artifact/registry:** nơi caller và callee trao đổi package, image, report hoặc bundle.
- **Identity/secret provider:** nơi cấp token, secret và workload identity cho từng job.
- **Runner/pool:** nơi mã của caller hoặc callee thực thi và có thể truy cập workspace/network.
- **Deployment environment:** nơi workflow downstream có thể thay đổi hạ tầng hoặc phát hành phần mềm.

Mỗi miền có owner, policy và mức tin cậy riêng. Việc repository thuộc cùng một tổ chức không có nghĩa mọi workflow trong đó đều đáng tin như nhau. Repository thử nghiệm, fork, project của đối tác và workflow production cần được phân loại riêng.

| Ranh giới | Câu hỏi cần trả lời | Kiểm soát trọng tâm |
|---|---|---|
| Caller → callee | Ai được phép gọi và gọi phiên bản nào? | Allowlist caller, pin revision, review và contract |
| Callee → runner | Mã nào chạy, bằng user và quyền nào? | Runner isolation, image pinning, least privilege |
| Caller → secret | Secret nào được cấp cho callee? | Explicit mapping, scope hẹp, thời hạn ngắn |
| Caller ↔ callee inputs/outputs | Dữ liệu nào được truyền và có thể bị giả mạo không? | Schema/type validation, semantic checks, output validation |
| Pipeline → artifact store | Ai có thể đọc/ghi artifact nào? | Repository scope, digest, immutable storage, provenance |
| Pipeline → deployment | Ai có quyền deploy và theo điều kiện nào? | Protected environment, approval, OIDC trust policy |

## 2. Phân biệt caller identity và callee identity

Caller là workflow hoặc repository khởi tạo lời gọi. Callee là workflow dùng chung được thực thi. Hai bên có thể chạy dưới cùng một nền tảng CI nhưng không nên bị xem là một danh tính duy nhất.

Ghi nhận riêng:

- Repository ID và owner của caller.
- Workflow ID, revision và run ID/attempt của caller.
- Repository, workflow path và revision của callee.
- Job/step cụ thể thực thi trong callee.
- Danh tính workload/service account và issuer/audience của token được cấp.
- Runner pool, runner image digest và environment.
- Caller đã được xác thực theo allowlist hoặc trust policy nào.

Một callee có thể được gọi bởi nhiều repository. Nếu callee có quyền publish hoặc deploy, phải biết chính xác caller nào đang yêu cầu hành động đó. Không dùng tên repository hoặc tên hiển thị làm định danh duy nhất nếu nền tảng cung cấp ID ổn định.

## 3. Chỉ gọi pipeline từ nguồn và phiên bản đã được phê duyệt

Tham chiếu đến workflow hoặc action dùng chung là một dependency thực thi. Nếu caller tham chiếu nhánh di động hoặc tag có thể ghi đè, cùng một workflow file có thể chạy mã khác nhau giữa hai lần build.

- Ưu tiên pin reusable workflow/action vào commit SHA đầy đủ hoặc revision bất biến được tổ chức kiểm soát.
- Xác minh repository nguồn, publisher/owner và đường dẫn workflow chính xác.
- Review thay đổi workflow như thay đổi mã có đặc quyền; kiểm tra permission, secret, runner, network và deploy behavior.
- Dùng protected branch, required review và code owner cho repository pipeline dùng chung.
- Quản lý phiên bản phát hành và lịch nâng cấp; không tự động lấy `main`, `latest` hoặc tag có thể di chuyển cho pipeline nhạy cảm.
- Lưu revision của callee thực tế đã chạy trong provenance/decision record.
- Khi cần cập nhật, tạo pull request, đánh giá diff và chạy kiểm thử tương thích trước khi rollout.

Pin SHA giúp cố định nội dung nhưng không tự chứng minh nội dung an toàn. Cần xác minh nguồn, review code và kiểm soát quyền của workflow.

## 4. Hợp đồng tin cậy giữa caller và callee

Pipeline dùng chung nên công bố hợp đồng rõ ràng để caller biết điều kiện gọi, dữ liệu cần cung cấp, quyền được yêu cầu và kết quả sẽ nhận. Hợp đồng cũng giúp callee từ chối lời gọi không hợp lệ.

Một contract nên mô tả:

- Caller/repository/project nào được phép sử dụng.
- Workflow revision và runner/environment được hỗ trợ.
- Inputs: tên, kiểu, giới hạn, giá trị mặc định và cách xác thực.
- Secrets: tên tham chiếu, mục đích, scope, thời hạn và job nào được dùng.
- Permissions: quyền API/registry/cloud tối thiểu cho từng job.
- Outputs: schema, ý nghĩa, nguồn gốc và cách kiểm tra.
- Artifacts: loại, repository đích, digest, retention và provenance.
- Điều kiện fail, timeout, retry và xử lý ngoại lệ.
- Versioning, deprecation, compatibility và thông báo thay đổi.
- Owner, contact vận hành và quy trình ứng phó sự cố.

Không dùng hợp đồng mơ hồ như “cần quyền ghi repository”. Nêu rõ repository nào, API nào, thao tác nào và thời điểm nào cần quyền đó.

## 5. Cấp permission tối thiểu cho reusable workflow

Một workflow dùng chung có thể phục vụ nhiều caller nhưng không cần nhận quyền tối đa mà caller sở hữu. Quyền phải được giới hạn theo job và hành động.

- Đặt permission mặc định ở mức không có quyền hoặc chỉ đọc nếu nền tảng hỗ trợ.
- Caller chỉ cấp các scope cần thiết; callee không được tự nâng quyền vượt quyền caller cho phép.
- Tách job đọc source, scan, upload report, ký artifact và deploy.
- Job scan không cần quyền ghi source hoặc deploy.
- Job publish chỉ ghi vào repository/namespace đã chỉ định.
- Job deploy chỉ có quyền vào environment cụ thể sau approval.
- Tránh dùng token tổ chức hoặc token cá nhân có quyền quản trị.
- Audit mọi thay đổi permission và quyền mà reusable workflow yêu cầu.

Nếu một reusable workflow cần nhiều quyền cho các giai đoạn khác nhau, chia thành job hoặc workflow riêng để giới hạn thời gian và phạm vi credential. Không cấp quyền rộng cho toàn bộ workflow chỉ vì một step cuối cần quyền đó.

## 6. Truyền secret tường minh, không kế thừa toàn bộ

Secret là một trong những đường vượt ranh giới nguy hiểm nhất. Khi caller truyền secret cho callee, callee và mọi step chạy trong context tương ứng có thể truy cập secret đó.

- Chỉ truyền secret mà callee thực sự cần.
- Dùng mapping tường minh theo tên và mục đích; tránh cơ chế kế thừa tất cả secret như `inherit` trừ khi đã đánh giá và giới hạn đầy đủ.
- Tách secret theo môi trường; không truyền secret production vào workflow scan hoặc test thông thường.
- Ưu tiên OIDC/workload identity với trust condition ràng buộc caller, callee, workflow, branch và environment.
- Token phải có scope tối thiểu, audience đúng và thời hạn ngắn.
- Không truyền secret qua input thường, output, artifact, log hoặc event payload.
- Không để callee dùng secret caller cung cấp cho mục đích khác ngoài hợp đồng.
- Nếu secret cần cho một job duy nhất, chỉ inject vào job/step đó.

Nếu callee được gọi bởi nhiều repository, không dùng một secret chung có quyền rộng cho mọi caller. Có thể dùng trust policy theo caller hoặc cấp credential riêng theo project. Ghi nhận secret reference đã khử giá trị và danh tính workload, không ghi secret value.

## 7. Xác thực caller trong pipeline ở repository khác

Khi pipeline callee có thể được gọi từ nhiều repository, nó cần kiểm tra caller trước khi thực hiện hành động nhạy cảm. Việc workflow được kích hoạt thành công không chứng minh caller có quyền publish hoặc deploy.

Kiểm tra theo policy:

- Repository ID/namespace caller có trong allowlist không?
- Caller workflow có đúng ID/path/revision không?
- Trigger có phải từ protected branch/tag hoặc event được phép không?
- Source commit có qua review/required checks theo policy không?
- Caller có được phép yêu cầu environment hoặc artifact repository cụ thể không?
- Workload identity claims có đúng issuer, audience và subject không?
- Inputs có khớp với tài sản caller được phép thao tác không?

Không chỉ kiểm tra tên organization hoặc domain. Một tổ chức có thể chứa repository thử nghiệm hoặc project có quyền hạn khác nhau. Với thao tác đặc quyền, dùng định danh repository/project ổn định và trust policy hẹp.

## 8. Xác thực và chuẩn hóa inputs

Input từ caller là dữ liệu cần kiểm tra, kể cả khi caller thuộc cùng tổ chức. Workflow có thể được kích hoạt bởi pull request, dispatch event, API hoặc người dùng có thể kiểm soát một phần tham số.

Áp dụng các kiểm soát:

- Khai báo schema/type rõ ràng: string, boolean, number, enum hoặc object theo khả năng nền tảng.
- Giới hạn độ dài, kích thước, ký tự và số lượng phần tử.
- Dùng allowlist cho environment, registry, repository, branch và deployment target.
- Chuẩn hóa đường dẫn, tên artifact và identifier trước khi dùng trong shell/API.
- Không ghép trực tiếp input vào shell command hoặc expression có thể tạo command injection.
- Kiểm tra semantic: giá trị có thuộc tài sản caller được phép thao tác không?
- Từ chối input không hợp lệ thay vì âm thầm dùng giá trị mặc định nhạy cảm.
- Không cho caller tùy ý chỉ định role, signing key, secret name hoặc production environment nếu policy không cho phép.

Kiểm tra kiểu dữ liệu chưa đủ. Một chuỗi `production` có thể hợp lệ về mặt cú pháp nhưng caller không có quyền triển khai production. Cần xác minh cả quyền và ngữ cảnh.

## 9. Coi outputs và artifacts từ callee là dữ liệu cần xác minh

Caller không nên tin mọi output do reusable workflow trả về. Nếu callee bị thay đổi hoặc bị chiếm quyền, output có thể chứa digest sai, đường dẫn không an toàn hoặc trạng thái giả.

- Xác minh schema và kiểu output.
- Kiểm tra digest artifact bằng cách tính lại hoặc truy vấn registry.
- Xác minh provenance, chữ ký và subject digest.
- Kiểm tra output environment/repository nằm trong allowlist.
- Không thực thi script hoặc binary chỉ vì callee trả về đường dẫn.
- Không dùng output chứa dữ liệu không tin cậy làm shell command, SQL, URL hoặc tên file mà chưa validate.
- Gắn output với caller run, callee run/attempt và artifact ID.
- Nếu output thiếu hoặc mâu thuẫn, dừng handoff và điều tra.

Output `success=true` chỉ phản ánh điều kiện mà callee báo cáo. Caller vẫn cần xác minh bằng chứng độc lập cho các hành động có đặc quyền như ký, publish hoặc deploy.

## 10. Kiểm soát checkout và nguồn mã trong reusable workflow

Workflow dùng chung có thể thao tác trên hai repository khác nhau: repository chứa workflow và repository chứa mã ứng dụng. Nếu không chỉ rõ, bước checkout có thể lấy nhầm source hoặc workflow logic.

- Xác định rõ repository và commit của source cần build/scan.
- Xác định rõ revision của reusable workflow/action được thực thi.
- Không dùng nhánh mặc định của callee thay cho source commit của caller.
- Nếu callee checkout repository của caller, kiểm tra repository ID và SHA từ event đã xác thực.
- Nếu callee checkout repository riêng, pin revision và xác minh nguồn như dependency.
- Không để input caller điều khiển tùy ý repository/token có quyền truy cập.
- Ghi cả source revision lẫn workflow revision trong provenance.

Một build có thể lấy đúng source nhưng chạy workflow definition đã thay đổi; hoặc chạy đúng workflow nhưng checkout nhầm source. Cần ghi và kiểm tra hai revision độc lập.

## 11. Cẩn trọng với event payload và biểu thức workflow

Event payload từ pull request, issue, dispatch hoặc webhook có thể chứa dữ liệu do người ngoài kiểm soát như branch name, title, label, commit message hoặc input. Nếu chèn trực tiếp vào shell hoặc expression, dữ liệu có thể làm thay đổi câu lệnh hoặc logic workflow.

- Không nội suy trực tiếp title, branch name, comment hoặc input tự do vào shell script.
- Chuyển dữ liệu qua biến môi trường/parameter an toàn và quote đúng theo shell.
- Kiểm tra allowlist cho tên ref, environment, target và repository.
- Dùng API có tham số thay vì xây URL/command từ chuỗi không tin cậy.
- Không dùng event payload làm bằng chứng danh tính; xác minh actor/claims qua nền tảng.
- Hạn chế quyền của job xử lý payload và không cấp secret production.
- Review workflow trigger có thể chạy trong context đặc quyền sau sự kiện PR.

Ví dụ nguy hiểm về mặt thiết kế là lấy branch hoặc title từ event rồi nối vào một lệnh shell. Cách an toàn hơn là validate giá trị, truyền như một argument riêng và tránh để shell diễn giải nó như cú pháp.

## 12. Bảo vệ runner và network giữa các pipeline

Reusable workflow có thể chạy trên runner do caller cung cấp hoặc runner do platform team quản lý. Xác định ai kiểm soát runner và các job nào khác có thể chạy trên đó.

- Dùng runner tạm thời cho job có secret hoặc quyền publish/deploy.
- Tách runner pool cho mã không tin cậy và pipeline phát hành.
- Pin runner image/toolchain hoặc ghi lại digest/version thực tế.
- Không mount host root, Docker socket hoặc credential home vào job không tin cậy.
- Giới hạn outbound network theo endpoint cần thiết cho build/scan/publish.
- Dọn workspace, process, credential helper và cache sau job.
- Không chia sẻ cache ghi được giữa caller không tin cậy và callee đặc quyền.
- Ghi runner ID, pool, image digest, network policy và job/run ID.

Nếu callee chạy trên runner của caller, không giả định runner đã được bảo vệ chỉ vì workflow dùng chung do nhóm platform quản lý. Cần xác minh runner trust zone và khả năng cô lập giữa các job.

## 13. Cách xử lý pull request/fork qua workflow dùng chung

Pull request từ fork có thể sửa source và một phần workflow hoặc cấu hình mà pipeline đọc. Nếu workflow downstream có secret hoặc quyền ghi, việc gọi reusable workflow có thể tạo đường nâng quyền.

- Xác định rõ workflow nào chạy mã PR và workflow nào thực hiện publish/deploy.
- Không cấp secret production, signing key hoặc token ghi rộng cho job xử lý fork.
- Scan mã PR trong runner cô lập và không có credential không cần thiết.
- Nếu cần upload report, tách job nhận report khỏi job thực thi source; validate report trước khi xử lý.
- Không dùng artifact từ fork làm script cấu hình cho job tin cậy.
- Chỉ promote artifact từ workflow/revision đã qua policy release.
- Dùng protected environment và approval độc lập với trạng thái PR.
- Kiểm tra trigger kiểu `workflow_run` hoặc downstream event có thể chạy với quyền cao hơn context ban đầu.

Không cho rằng một reusable workflow đã được review có thể làm cho source PR trở nên đáng tin. Workflow logic và dữ liệu đầu vào là hai đối tượng cần đánh giá riêng.

## 14. Ranh giới khi dùng pipeline ở tổ chức hoặc nhà cung cấp bên ngoài

Pipeline bên ngoài tổ chức có thể được vận hành bởi đối tác hoặc nhà cung cấp. Cần đánh giá như một dịch vụ bên thứ ba có quyền thực thi, truy cập mã và có thể nhận dữ liệu nội bộ.

- Xác minh pháp nhân/nhà cung cấp, repository nguồn, publisher và quy trình phát hành.
- Pin workflow/action theo revision bất biến.
- Xác định source code, artifact, log và metadata nào được gửi ra ngoài.
- Không cấp quyền truy cập toàn bộ organization nếu chỉ cần một repository.
- Ràng buộc OIDC trust theo issuer, audience, subject, repository và workflow cụ thể.
- Đánh giá retention, vị trí dữ liệu, telemetry, support access và quy trình xóa.
- Có quy trình revoke integration/token và dừng pipeline khi nhà cung cấp bị compromise.
- Lưu audit log về lời gọi, dữ liệu trao đổi và hành động được thực hiện.

Nếu không thể xác minh danh tính hoặc giới hạn quyền của pipeline bên ngoài, không dùng nó cho thao tác ký artifact hoặc deploy production.

## 15. Ví dụ reusable workflow với quyền và secret tường minh

Ví dụ GitHub Actions dưới đây minh họa caller pin reusable workflow vào commit SHA và truyền một secret upload riêng. Cấu hình thực tế cần điều chỉnh theo repository, policy và phiên bản nền tảng:

```yaml
name: application-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  scan:
    uses: example-org/secure-pipelines/.github/workflows/sast.yml@<full-commit-sha>
    permissions:
      contents: read
      security-events: write
    with:
      scan_mode: full
      report_format: sarif
    secrets:
      scanner_upload_token: ${{ secrets.SCANNER_UPLOAD_TOKEN }}
```

Điểm cần review:

- `example-org/secure-pipelines` phải là repository được phê duyệt.
- `<full-commit-sha>` phải được thay bằng SHA đầy đủ đã review; không dùng tag/branch di động.
- Permission chỉ bao gồm quyền đọc source và upload kết quả cần thiết.
- Secret upload phải có scope hẹp cho project scanner; không dùng `secrets: inherit` nếu không có lý do và đánh giá riêng.
- Callee cần kiểm tra caller và chỉ dùng token ở bước upload.
- Job xử lý pull request từ fork không được nhận credential nếu nền tảng không bảo đảm trust boundary phù hợp.

Ví dụ này không tự giải quyết mọi rủi ro. Cần xác minh hành vi thực tế của nền tảng về permission inheritance, secret availability, caller context và runner.

## 16. Ví dụ pipeline ở repository khác với handoff có kiểm tra

```mermaid
flowchart TD
    A[Caller repository workflow] --> B[Validate caller source and trigger]
    B --> C[Invoke pinned shared workflow]
    C --> D[Callee validates caller identity and inputs]
    D --> E[Run isolated scan/build with minimal permissions]
    E --> F[Create artifact and provenance]
    F --> G[Return digest and run-bound outputs]
    G --> H[Caller verifies schema, digest and attestation]
    H --> I{Trust checks pass?}
    I -->|No| J[Stop and record rejection]
    I -->|Yes| K[Continue to protected release gate]
```

Caller không nên coi output của callee là đáng tin chỉ vì lời gọi kết thúc thành công. Hãy xác minh digest, attestation và liên kết run/attempt trước khi promote.

## 17. Kiểm thử hợp đồng và thay đổi của pipeline dùng chung

Pipeline dùng chung có thể ảnh hưởng nhiều repository. Trước khi phát hành phiên bản mới, cần kiểm tra cả tính tương thích và hành vi bảo mật.

- Kiểm tra input hợp lệ, input thiếu, input sai kiểu và input vượt giới hạn.
- Kiểm tra caller không thuộc allowlist bị từ chối.
- Kiểm tra secret không được cấp khi không cần và không xuất hiện trong log/output.
- Kiểm tra quyền của từng job đúng với contract.
- Kiểm tra output schema, artifact digest, provenance subject và error state.
- Kiểm tra timeout, retry, cancel và artifact hết hạn không dẫn đến fallback không an toàn.
- Kiểm tra PR/fork không thể truy cập secret hoặc job đặc quyền.
- Kiểm tra phiên bản cũ/new tương thích với caller và quy trình rollback.
- Thực hiện rollout theo nhóm repository trước khi áp dụng rộng.

Thay đổi permission, secret mapping, runner, network hoặc deploy logic cần review bảo mật riêng. Ghi version, migration notes, owner và ngày deprecation cho caller.

## 18. Xử lý khi reusable workflow hoặc pipeline nguồn bị compromise

Nếu phát hiện pipeline dùng chung có lỗ hổng hoặc bị chiếm quyền, phạm vi ảnh hưởng có thể gồm tất cả caller đã chạy phiên bản đó.

1. Xác định repository/workflow revision và thời gian phiên bản đáng ngờ có thể được gọi.
2. Tạm dừng lời gọi mới hoặc thu hồi revision/permission bị ảnh hưởng theo quy trình.
3. Liệt kê caller run ID/attempt, runner, secret reference và artifact được tạo.
4. Xác định token, OIDC role, registry và environment mà callee có thể truy cập.
5. Thu hồi/rotate credential có khả năng bị lộ; kiểm tra audit log của dịch vụ đích.
6. Cách ly artifact, digest và provenance do phiên bản đáng ngờ tạo ra.
7. Build lại từ workflow revision đã xác minh trên runner sạch.
8. Thông báo owner caller qua quy trình incident nội bộ và ghi nhận trạng thái từng repository.
9. Phát hành revision đã sửa, yêu cầu caller pin phiên bản mới và xác minh bằng contract test.
10. Lưu bằng chứng, phạm vi ảnh hưởng, quyết định và bài học để cập nhật trust policy.

Không chỉ cập nhật tag mới rồi giả định mọi caller đã dùng phiên bản an toàn. Caller có thể vẫn pin revision cũ; cần truy vấn thực tế revision đã chạy và có hành động migration rõ ràng.

## 19. Checklist ranh giới tin cậy cho pipeline dùng chung

- [ ] Caller, callee, owner và trust zone của từng repository được xác định.
- [ ] Workflow/action dùng chung được pin vào commit SHA hoặc revision bất biến đã review.
- [ ] Repository nguồn, publisher, workflow path và workflow revision được xác minh.
- [ ] Contract định nghĩa caller allowlist, input/output, permission, secret, artifact và versioning.
- [ ] Caller/callee identity và run/attempt được ghi riêng.
- [ ] Permission mặc định ở mức tối thiểu; quyền nhạy cảm tách theo job.
- [ ] Secret được truyền tường minh, scope hẹp, ngắn hạn; tránh kế thừa toàn bộ.
- [ ] OIDC trust policy ràng buộc issuer, audience, repository, workflow, branch và environment.
- [ ] Inputs được kiểm tra schema, giới hạn và quyền; event payload không được tin mặc định.
- [ ] Outputs/artifacts được xác minh schema, digest, signature và provenance.
- [ ] Source revision và workflow revision được ghi riêng trong provenance.
- [ ] Runner/network/cache được phân vùng theo mức tin cậy; job PR không dùng runner đặc quyền.
- [ ] Artifact từ fork không được thực thi trong context có secret hoặc quyền deploy.
- [ ] Cross-repository token chỉ có quyền đọc/ghi đúng repository và hành động cần thiết.
- [ ] Có contract tests, review thay đổi, versioning, deprecation và rollback.
- [ ] Có playbook khi pipeline dùng chung bị compromise và inventory caller bị ảnh hưởng.

## 20. Hồ sơ cần lưu để kiểm toán

Với mỗi lần gọi pipeline dùng chung hoặc pipeline ở repository khác, lưu:

1. **Caller:** platform, organization/project, repository ID, workflow ID/revision, run ID/attempt, trigger và source commit.
2. **Callee:** repository, workflow path, revision/commit SHA, version contract, owner và job/step thực thi.
3. **Trust decision:** caller allowlist, identity claims, issuer/audience/subject, policy revision và kết quả xác minh.
4. **Permissions:** token scopes, secret references đã khử giá trị, role, resource và thời gian hiệu lực.
5. **Inputs/outputs:** schema version, giá trị không nhạy cảm, validation result, output reference và artifact ID/digest.
6. **Execution:** runner ID/pool/image digest, network policy, job result và các lần retry.
7. **Artifacts/evidence:** digest, provenance, SBOM, signature, scan report và registry location.
8. **Approval/deploy:** approver, environment, decision record, deployment ID và digest runtime.
9. **Change/incident:** phiên bản callee thay đổi, caller migration, exception, credential rotation và sự cố liên quan.

Rà soát lại khi thêm caller mới, thay workflow revision, mở rộng secret/permission, đổi runner hoặc thay cách truyền artifact. Pipeline dùng chung chỉ an toàn khi caller và callee có ranh giới rõ, mỗi bên xác minh bên kia, dữ liệu trao đổi được kiểm tra và mọi quyền đặc biệt đều có owner cùng bằng chứng kiểm toán.
