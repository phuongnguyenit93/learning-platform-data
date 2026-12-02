# Phân biệt đẩy lệnh triển khai với bộ điều khiển kéo cấu hình

Trong một quy trình triển khai, có hai cách phổ biến để đưa thay đổi đến môi trường đích. Với mô hình **push-based deployment**, pipeline hoặc deployment runner chủ động kết nối đến môi trường và gửi lệnh cập nhật. Với mô hình **pull-based GitOps**, một bộ điều khiển chạy trong hoặc gần môi trường đích theo dõi nguồn cấu hình đã khai báo, lấy trạng thái mong muốn và tự điều chỉnh hệ thống để khớp với trạng thái đó.

Khác biệt quan trọng nằm ở nơi khởi tạo hành động triển khai và nơi giữ quyền truy cập. Push thường đưa credential triển khai đến runner bên ngoài; pull thường để controller trong môi trường đích chủ động lấy cấu hình và áp dụng. Cả hai đều có thể tự động hóa, kiểm soát và kiểm toán tốt nếu được thiết kế đúng. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, hiểu rõ hai mô hình giúp chọn kiến trúc phù hợp với ranh giới mạng, quyền truy cập, tần suất phát hành và yêu cầu vận hành.

## 1. Mô hình push-based deployment

Trong mô hình push, pipeline CI/CD hoặc một deployment service có quyền truy cập vào môi trường đích. Sau khi build và kiểm tra artifact, pipeline gọi API của nền tảng, chạy lệnh triển khai hoặc cập nhật tài nguyên từ bên ngoài.

Luồng tổng quát:

1. CI lấy mã nguồn, build artifact và chạy các kiểm tra.
2. Pipeline xác định môi trường và artifact cần triển khai.
3. Runner lấy credential hoặc token có quyền trên môi trường đích.
4. Runner kết nối đến API server, deployment endpoint hoặc máy chủ quản trị.
5. Runner gửi manifest, lệnh hoặc thay đổi cấu hình.
6. Nền tảng áp dụng thay đổi và trả kết quả cho pipeline.
7. Pipeline chờ rollout, kiểm tra health và ghi nhận release.

```mermaid
flowchart LR
    A[Source repository] --> B[CI build and test]
    B --> C[Artifact registry]
    B --> D[CD runner]
    C --> D
    D -->|Push deploy command| E[Target environment]
    E --> F[Runtime workloads]
    E -->|Deployment status| D
```

Runner là thành phần khởi tạo kết nối đến môi trường. Vì vậy, runner cần mạng đến target và credential có đủ quyền để thực hiện các thao tác được giao. Trong nhiều hệ thống, credential được cấp ngắn hạn qua workload identity hoặc federation thay vì lưu khóa dài hạn.

Push model thường dễ tích hợp với pipeline hiện có vì build, kiểm tra, phê duyệt và triển khai có thể nằm trong cùng một workflow. Nó cũng phù hợp khi cần điều phối nhiều hệ thống đích từ một release pipeline trung tâm.

## 2. Mô hình pull-based GitOps

Trong GitOps, trạng thái mong muốn của môi trường được mô tả bằng cấu hình khai báo và lưu trong một nguồn có version, thường là Git repository hoặc artifact cấu hình bất biến. Một controller trong môi trường đích theo dõi nguồn này, lấy thay đổi đã được phê duyệt và áp dụng chúng.

Controller không chỉ chạy một lệnh deploy duy nhất. Nó liên tục so sánh trạng thái mong muốn với trạng thái thực tế, sau đó thực hiện các hành động cần thiết để đưa hệ thống về trạng thái đã khai báo. Quá trình này gọi là **reconciliation**.

Luồng tổng quát:

1. CI build artifact, kiểm thử và publish gói bất biến.
2. Pipeline hoặc người phát hành cập nhật tham chiếu artifact trong cấu hình mong muốn.
3. Thay đổi cấu hình được review và merge vào nhánh hoặc nguồn phát hành được quản trị.
4. GitOps controller trong môi trường đích phát hiện revision mới.
5. Controller lấy cấu hình, xác minh và áp dụng tài nguyên.
6. Controller tiếp tục quan sát trạng thái thực tế và reconcile khi có drift.
7. Trạng thái đồng bộ và health được báo về hệ thống quan sát hoặc release workflow.

```mermaid
flowchart TD
    A[Source code] --> B[CI build and test]
    B --> C[Immutable artifact registry]
    B --> D[Update desired-state repository]
    D --> E[Review and merge]
    E --> F[GitOps controller]
    C --> F
    F --> G[Reconcile target environment]
    G --> H[Runtime workloads]
    H --> I[Observe actual state]
    I --> F
```

Trong mô hình này, controller thường khởi tạo kết nối đi ra để lấy cấu hình từ Git hoặc registry. Pipeline không cần trực tiếp mở kết nối quản trị vào cluster cho mỗi lần triển khai. Tuy nhiên, controller vẫn cần quyền trong phạm vi tài nguyên mà nó quản lý và cần được cấp quyền đọc nguồn cấu hình.

## 3. Khác biệt về nơi khởi tạo và quyền truy cập

| Khía cạnh | Push-based deployment | Pull-based GitOps |
|---|---|---|
| Thành phần khởi tạo thay đổi | Pipeline hoặc deployment runner bên ngoài | Controller trong hoặc gần môi trường đích |
| Hướng kết nối thường gặp | Runner kết nối vào target | Controller lấy cấu hình từ nguồn đã khai báo |
| Credential chính | Runner cần quyền triển khai trên target | Controller cần quyền đọc nguồn và áp dụng tài nguyên trong scope |
| Nguồn trạng thái mong muốn | Có thể nằm trong pipeline, script, manifest hoặc release request | Thường là repository/nguồn cấu hình khai báo đã version hóa |
| Cách phát hiện drift | Thường qua bước kiểm tra hoặc lần chạy pipeline tiếp theo | Reconciliation định kỳ hoặc theo sự kiện |
| Vòng đời thay đổi | Thường gắn với một lần chạy pipeline | Controller tiếp tục hoạt động sau mỗi lần apply |
| Khả năng audit | Pipeline log, approval và deployment record | Git history, review/approval, controller events và sync status |
| Phù hợp khi | Trung tâm phát hành cần điều phối nhiều đích hoặc thao tác theo workflow | Môi trường cần trạng thái khai báo và tự sửa drift liên tục |

Khác biệt này không có nghĩa push luôn kém an toàn hoặc pull luôn an toàn. Một runner có thể dùng credential ngắn hạn, scope hẹp và network isolation tốt. Một controller có thể trở thành điểm rủi ro lớn nếu có quyền quản trị quá rộng, theo dõi repository không đáng tin cậy hoặc áp dụng thay đổi chưa được review.

## 4. Reconciliation loop là trung tâm của GitOps

Trong GitOps, controller liên tục so sánh:

- **Desired state:** trạng thái được mô tả trong nguồn cấu hình đã chọn, chẳng hạn số replica, image digest, service, policy và cấu hình runtime.
- **Actual state:** trạng thái đang tồn tại trong cluster hoặc môi trường đích.

Nếu hai trạng thái khác nhau, controller xác định hành động cần thiết và áp dụng để giảm sai lệch. Sau đó, nó quan sát lại trạng thái thực tế và tiếp tục cho đến khi đạt trạng thái mong muốn hoặc phát hiện lỗi cần xử lý.

```mermaid
flowchart TD
    A[Read desired state] --> B[Observe actual state]
    B --> C{States match?}
    C -->|Yes| D[Report Synced and wait]
    D --> A
    C -->|No| E[Calculate reconciliation actions]
    E --> F[Apply permitted changes]
    F --> G[Observe result and health]
    G --> H{Converged?}
    H -->|Yes| D
    H -->|No| I[Retry, report error or require intervention]
    I --> A
```

Reconciliation giúp hệ thống tự khôi phục khi một thay đổi ngoài quy trình làm trạng thái thực tế lệch khỏi khai báo. Ví dụ, nếu một replica bị xóa thủ công trong khi desired state yêu cầu ba replica, controller có thể tạo lại replica còn thiếu.

Tuy nhiên, không phải mọi drift đều nên tự động ghi đè. Một số thay đổi ngoài ý muốn cần được sửa tự động; một số thay đổi có thể là thao tác khẩn cấp hoặc dữ liệu runtime do hệ thống tự sinh. Cần xác định resource nào được controller quản lý, trường nào do controller sở hữu và cách xử lý thay đổi ngoài luồng.

## 5. Git hoặc nguồn cấu hình trở thành nơi lưu trạng thái mong muốn

GitOps thường dùng Git làm nguồn có lịch sử cho trạng thái mong muốn. Thay đổi cấu hình đi qua commit, pull request, review và merge. Nhờ đó, nhóm có thể biết ai thay đổi gì, vì sao và revision nào được controller áp dụng.

Một repository cấu hình có thể tổ chức theo môi trường:

```text
deployment-config/
  applications/
    orders-api/
      base/
      overlays/
        development/
        staging/
        production/
```

Đây chỉ là một cách tổ chức. Có thể dùng repository riêng cho mỗi môi trường, nhiều ứng dụng trong một repository hoặc cấu trúc theo team. Quyết định cần cân bằng giữa quyền sở hữu, blast radius, khả năng tái sử dụng và yêu cầu phê duyệt.

Một thay đổi desired state có thể chỉ là cập nhật image digest, replica count, resource limits hoặc routing policy. Commit cần tham chiếu artifact bất biến đã qua kiểm tra; không nên chỉ dùng tag có thể bị ghi đè.

Git lưu lịch sử cấu hình nhưng không tự động chứng minh mọi cấu hình đều an toàn. Cần schema validation, policy-as-code, review bắt buộc và quyền merge phù hợp, đặc biệt với production.

## 6. Tích hợp CI với GitOps CD

Trong mô hình kết hợp, CI và GitOps controller có trách nhiệm tách biệt:

**CI** lấy source code, build artifact, chạy unit/integration test, scan, tạo SBOM và provenance, sau đó publish artifact bất biến.

**Release automation** cập nhật tham chiếu artifact trong desired-state repository. Thay đổi này có thể được tạo thành pull request tự động để reviewer xem digest, môi trường, scope và các thay đổi tài nguyên.

**GitOps controller** theo dõi nguồn cấu hình đã được phê duyệt, lấy revision mới và reconcile môi trường đích.

**Verification** theo dõi sync status, rollout health và kiểm tra nghiệp vụ sau khi controller áp dụng thay đổi.

Pipeline CI không nhất thiết phải có quyền trực tiếp vào production cluster. Nó có thể chỉ cần quyền publish artifact và tạo pull request cập nhật desired state. Controller có quyền áp dụng thay đổi trong namespace hoặc phạm vi được giao.

Ví dụ, sau khi build `orders-api:4.2.0`, CI publish image và lấy digest. Một automation cập nhật digest trong cấu hình staging, tạo pull request và chạy validation. Khi merge, controller staging reconcile. Sau khi staging verification đạt, một pull request riêng cập nhật digest trong cấu hình production; approval production gắn với chính thay đổi đó.

## 7. Quản lý môi trường và promotion

GitOps có thể hỗ trợ promotion bằng cách thay đổi revision hoặc tham chiếu artifact giữa các overlay môi trường. Có hai cách phổ biến:

- **Promote cùng một commit cấu hình:** thay đổi đã được kiểm tra ở một môi trường được chuyển tiếp theo một chuỗi commit hoặc pull request, giữ lại cùng artifact digest.
- **Promote cùng artifact digest qua các overlay:** mỗi môi trường có cấu hình riêng, nhưng tham chiếu đến cùng nội dung artifact đã được CI build và xác minh.

Không nên build lại ứng dụng chỉ vì chuyển từ staging sang production. Cấu hình có thể khác nhau, nhưng artifact ứng dụng cần giữ cùng digest nếu mục tiêu là promote đúng gói đã kiểm tra.

Quyền truy cập cần được tách theo môi trường. Controller staging không nên có quyền reconcile production. Một repository dùng chung vẫn có thể có rule bảo vệ nhánh, CODEOWNERS hoặc approval riêng cho thư mục production; tuy nhiên, cần bảo đảm controller chỉ theo dõi đúng path và scope.

Promotion không chỉ là merge commit. Cần kiểm tra target ID, secrets, quota, schema compatibility, capacity và rollout policy trước khi controller áp dụng cấu hình production.

## 8. Phân quyền và ranh giới bảo mật

Push và pull đặt credential ở các vị trí khác nhau, do đó mô hình đe dọa cũng khác nhau.

### Với push-based deployment

- Runner cần credential hoặc token có quyền triển khai.
- Runner cần network path đến API hoặc endpoint quản trị của target.
- Credential có thể bị lộ qua log, process environment hoặc runner bị xâm nhập nếu quản lý không tốt.
- Một runner dùng chung cho nhiều môi trường có thể trở thành điểm tập trung quyền quá rộng.

Có thể giảm rủi ro bằng credential ngắn hạn, workload identity, runner tách biệt theo môi trường, network allowlist, least privilege và audit log.

### Với pull-based GitOps

- Controller cần quyền đọc repository hoặc artifact source.
- Controller cần quyền ghi tài nguyên trong scope được quản lý.
- Repository hoặc nhánh cấu hình trở thành bề mặt điều khiển môi trường.
- Thay đổi độc hại được merge có thể được controller tự động áp dụng.
- Controller có quyền cluster-wide sẽ làm tăng blast radius nếu bị xâm nhập hoặc cấu hình sai.

Có thể giảm rủi ro bằng quyền merge chặt chẽ, signed commit hoặc policy tương ứng, branch protection, controller riêng theo môi trường/namespace, RBAC hẹp, admission policy và audit log. Không nên cấp quyền cluster-admin cho mọi controller chỉ để tránh lỗi permission.

## 9. Secrets trong mô hình GitOps

Git history giữ lại các phiên bản cấu hình lâu dài, vì vậy không nên commit secret dạng plaintext vào repository. Xóa secret ở commit mới không loại bỏ giá trị khỏi lịch sử đã lưu.

Các cách quản lý thường dùng:

- Lưu secret bên ngoài Git trong secret manager và để workload/controller tham chiếu.
- Dùng công cụ mã hóa secret trước khi commit, với khóa giải mã được quản lý tách biệt và quyền giới hạn.
- Dùng external secrets controller để đồng bộ secret từ hệ thống quản lý bí mật vào môi trường đích.
- Dùng workload identity để controller hoặc ứng dụng lấy credential ngắn hạn.

Secret reference cần gắn với đúng môi trường và workload. Controller chỉ được đọc những secret cần thiết; ứng dụng không nên có quyền truy cập toàn bộ kho bí mật. Cần có quy trình rotate, audit và thu hồi khi credential bị lộ.

Push model cũng cần bảo vệ secrets trong pipeline và runner. Điểm khác biệt là nơi secret được lấy và nơi credential có quyền triển khai tồn tại, chứ không phải một mô hình tự động giải quyết bài toán secrets.

## 10. Drift, thay đổi khẩn cấp và ngoại lệ

Drift xuất hiện khi actual state khác desired state. Nguyên nhân có thể là thao tác thủ công, autoscaler, một controller khác, sự cố runtime hoặc thay đổi không được ghi lại trong repository.

Trước khi bật auto-reconcile, cần xác định:

- Resource nào do GitOps controller sở hữu hoàn toàn?
- Field nào được controller quản lý và field nào do nền tảng/runtime tự điều chỉnh?
- Thay đổi ngoài luồng sẽ bị ghi đè, cảnh báo hay đưa vào quy trình review?
- Có resource nào cần giữ nguyên vì chứa dữ liệu runtime hoặc trạng thái không thể tái tạo?
- Ai được phép thực hiện emergency change và cách ghi lại thay đổi đó sau sự cố?

Trong tình huống khẩn cấp, người vận hành có thể cần sửa trực tiếp để khôi phục dịch vụ. Sau đó, desired state cần được cập nhật để phản ánh trạng thái đã được chấp nhận; nếu không, controller có thể hoàn tác thao tác khẩn cấp ở lần reconcile tiếp theo.

Không phải mọi drift đều là lỗi. Ví dụ, số replica thực tế có thể thay đổi do horizontal autoscaler trong khi desired state chỉ khai báo min/max hoặc autoscaling policy. Cần xác định quyền sở hữu field để controller không liên tục chống lại một controller khác.

## 11. Git revert không đồng nghĩa rollback dữ liệu

Một ưu điểm của GitOps là có thể tạo commit mới khôi phục cấu hình về revision trước. Controller sẽ reconcile trạng thái mong muốn đã được khôi phục. Tuy nhiên, việc revert manifest chỉ thay đổi cấu hình; nó không tự động đảo ngược dữ liệu đã ghi, migration database hoặc tác dụng phụ của ứng dụng.

Trước khi revert, cần xác minh:

- Artifact cũ vẫn tồn tại và có thể tải về.
- Cấu hình cũ còn tương thích với schema và dữ liệu hiện tại.
- Secrets, endpoint và API dependency cũ vẫn hoạt động.
- Việc đổi lại traffic hoặc replica không gây mất session hoặc công việc đang chạy.
- Migration có thể đảo ngược hay cần roll-forward/restore riêng.

Nếu dữ liệu đã chuyển sang định dạng mới không tương thích với phiên bản cũ, rollback manifest có thể làm ứng dụng cũ lỗi. Khi đó, cần quyết định roll-forward hoặc phục hồi dữ liệu theo kế hoạch đã chuẩn bị.

## 12. Bootstrap và vận hành controller

Pull-based GitOps có một phụ thuộc ban đầu: controller phải được cài đặt và có quyền đọc nguồn cấu hình trước khi nó có thể tự quản lý các ứng dụng khác. Quá trình cài đặt controller ban đầu thường được gọi là bootstrap.

Bootstrap có thể được thực hiện bằng một pipeline push có quyền giới hạn, công cụ quản trị cluster hoặc quy trình cài đặt được kiểm soát. Sau khi controller hoạt động, nó có thể quản lý cấu hình ứng dụng và một số thành phần nền tảng theo phạm vi được thiết kế.

Controller cần được vận hành như một thành phần production:

- Có resource request/limit và replica phù hợp.
- Có readiness/liveness và metric cho sync duration, reconcile error, queue depth và source fetch failure.
- Có RBAC tối thiểu và network access chỉ đến nguồn cần thiết.
- Có version pinning, upgrade plan và backup cấu hình quan trọng.
- Có cơ chế xử lý repository unavailable, credential hết hạn hoặc manifest lỗi.
- Có quy trình khôi phục nếu controller hoặc nguồn cấu hình không hoạt động.

Nếu controller tạm thời mất kết nối với Git, workload đang chạy thường vẫn tiếp tục phục vụ theo trạng thái hiện tại; tuy nhiên, thay đổi mới và tự sửa drift sẽ bị trì hoãn. Cần hiểu hành vi của công cụ cụ thể, đặc biệt với resource deletion, pruning và retry.

## 13. Khi nào chọn push, pull hoặc mô hình kết hợp?

| Tình huống | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Pipeline trung tâm triển khai đến nhiều loại nền tảng | Push | Một workflow điều phối nhiều target và thao tác theo release |
| Cluster không cho phép inbound management connection | Pull/GitOps | Controller trong cluster lấy cấu hình qua kết nối đi ra |
| Muốn desired state có lịch sử và drift reconciliation | Pull/GitOps | Repository là nguồn cấu hình có version và controller liên tục đối chiếu |
| Quy trình triển khai gồm nhiều thao tác ngoài cluster | Push hoặc hybrid | Pipeline điều phối approval, DNS, database và dịch vụ ngoài |
| Cần quản lý nhiều cluster độc lập theo cùng mẫu cấu hình | Pull/GitOps | Mỗi cluster có controller và scope riêng |
| Cần bootstrap controller hoặc thao tác một lần | Push/bootstrap | Cần cơ chế cài đặt ban đầu trước khi pull controller hoạt động |

Mô hình kết hợp thường thực tế: CI dùng push để build/publish artifact và cập nhật repository cấu hình; GitOps controller pull desired state và reconcile cluster. Các thao tác ngoài phạm vi controller, như tạo hạ tầng cloud, phê duyệt thay đổi database hoặc cập nhật DNS, có thể vẫn do pipeline hoặc hệ thống chuyên trách điều phối.

## 14. Ví dụ: phát hành Orders API bằng GitOps

Giả sử CI build `orders-api` từ một commit, chạy test và security scan rồi publish image với digest bất biến. CI tạo pull request cập nhật digest trong cấu hình staging. Pull request được kiểm tra schema, policy, resource limits và API compatibility trước khi merge.

GitOps controller staging theo dõi path cấu hình staging, phát hiện revision mới và reconcile Deployment. Controller cập nhật workload, theo dõi rollout và báo trạng thái sync. Nhóm chạy smoke test và xác minh các luồng tạo đơn, truy vấn trạng thái và kết nối message broker.

Sau khi staging đạt tiêu chí, release automation tạo pull request riêng cập nhật cùng digest trong overlay production. Reviewer kiểm tra target, scope, rollout strategy và approval. Controller production chỉ theo dõi cấu hình production và có quyền trong namespace được giao. Sau khi merge, controller reconcile production; hệ thống quan sát theo dõi readiness, error rate, latency và metric nghiệp vụ.

Nếu cấu hình production gây lỗi nhưng artifact vẫn hợp lệ, nhóm có thể sửa cấu hình qua pull request mới. Nếu code trong artifact có lỗi, cần tạo artifact mới và cập nhật digest. Nếu cần khôi phục cấu hình, tạo commit revert hoặc sửa desired state, đồng thời đánh giá riêng ảnh hưởng đến dữ liệu và migration.

## 15. Các lỗi thường gặp khi áp dụng GitOps

**Repository không được bảo vệ:** người không có quyền có thể merge cấu hình production và controller tự động áp dụng. Dùng branch protection, review và policy.

**Controller có quyền quá rộng:** lỗi hoặc xâm nhập controller ảnh hưởng toàn cluster. Tách controller và giới hạn RBAC theo scope.

**Nhiều controller cùng quản lý một field:** các controller liên tục ghi đè lẫn nhau. Xác định ownership rõ ràng.

**Commit secret plaintext:** bí mật tồn tại trong Git history. Dùng secret manager hoặc cơ chế mã hóa được quản lý.

**Dùng tag artifact có thể thay đổi:** cùng cấu hình nhưng nội dung image có thể khác theo thời điểm pull. Pin digest bất biến.

**Tự động prune resource không kiểm soát:** tài nguyên bị xóa khi không còn trong manifest, có thể làm mất dữ liệu. Thiết kế deletion policy và bảo vệ stateful resource.

**Không xử lý drift khẩn cấp:** controller hoàn tác thay đổi cứu hộ vì desired state chưa được cập nhật. Ghi lại emergency change vào repository sau khi ổn định.

**Coi Git revert là rollback toàn diện:** dữ liệu và tác dụng phụ vẫn tồn tại. Đánh giá migration và khả năng tương thích riêng.

**Không giám sát controller:** source fetch lỗi hoặc reconcile bị kẹt nhưng không ai phát hiện. Theo dõi sync status, error và thời gian hội tụ.

## 16. Checklist lựa chọn và triển khai mô hình

Trước khi áp dụng push hoặc pull, hãy xác nhận:

- Đã xác định thành phần khởi tạo deployment và nơi lưu credential.
- Network path và inbound/outbound policy phù hợp với môi trường.
- Artifact được định danh bằng digest/checksum bất biến.
- Desired state có nguồn quản lý, version history và review phù hợp.
- Target, namespace và resource scope được giới hạn rõ.
- Runner hoặc controller chỉ có quyền tối thiểu cần thiết.
- Secrets không được lưu plaintext trong repository hoặc log.
- Các thay đổi cấu hình có validation, policy gate và audit trail.
- Drift và emergency change có quy trình xử lý rõ ràng.
- Controller có bootstrap, health, capacity, upgrade và recovery plan nếu dùng GitOps.
- Pruning và deletion policy bảo vệ resource chứa dữ liệu.
- Rollback cấu hình được đánh giá cùng schema, dữ liệu và dependency.
- Release record liên kết commit cấu hình, artifact digest, target và kết quả triển khai.

Push-based deployment để pipeline chủ động gửi thay đổi đến môi trường; pull-based GitOps để controller trong môi trường lấy desired state và liên tục reconcile. Chọn đúng mô hình cần dựa trên ranh giới mạng, vị trí credential, yêu cầu kiểm toán và cách vận hành. Dù chọn cách nào, artifact bất biến, cấu hình có kiểm soát, quyền tối thiểu và khả năng xác minh trạng thái vẫn là những điều kiện cốt lõi của một quy trình triển khai an toàn.
