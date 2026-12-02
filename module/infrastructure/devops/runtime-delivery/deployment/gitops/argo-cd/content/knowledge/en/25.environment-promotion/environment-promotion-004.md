# Áp dụng cổng kiểm tra và quyền phê duyệt trước production

Một lần promotion lên production cần trả lời được hai câu hỏi: bản nào đã đủ bằng chứng để triển khai, và ai được phép cho bản đó đi tiếp. Cổng kiểm tra xác nhận điều kiện kỹ thuật; phê duyệt gắn quyết định với người có trách nhiệm và một tập thay đổi cụ thể. Hai việc này cần phối hợp nhưng không thay thế nhau.

Trong module **DEVOPS_ARGO_CD**, Git lưu desired state và Argo CD đối soát với Kubernetes. Vì vậy, cổng trước production phải nằm đúng trên đường thay đổi desired state hoặc đường thực hiện sync. Một nút Approve của CI không tự chặn Argo CD nếu auto-sync vẫn theo dõi một nhánh Git đã nhận thay đổi chưa được kiểm soát.

Bài học thiết kế luồng promotion, quyền Git/Argo CD, sync windows và phép thử trên môi trường `prod-lab` dùng ConfigMap. Đây là lab riêng, không phải production thật. Các URL, nhóm SSO, commit và digest placeholder phải được thay bằng dữ liệu thực trước khi áp dụng.

## 1. Phân biệt cổng kỹ thuật, phê duyệt và quyền thực thi

| Cơ chế | Câu hỏi nó trả lời | Điều nó không tự bảo đảm |
|---|---|---|
| Build/test/scan/policy gate | Candidate có đạt điều kiện đã định không? | Ai có quyền chấp nhận tác động production |
| Review/approval | Người được giao trách nhiệm chấp nhận candidate nào? | Candidate đã được triển khai hoặc workload khỏe |
| Quyền merge Git | Ai được làm desired state production thay đổi? | Quyền yêu cầu sync qua mọi đường Argo CD |
| Quyền sync Argo CD | Ai được yêu cầu triển khai Application cụ thể? | Mọi revision tùy ý đều đã qua review |
| Sync window | Khi nào việc sync được cho phép? | Ai đã phê duyệt một release cụ thể |
| Kubernetes RBAC/admission | Credential và manifest có được API đích chấp nhận không? | Đã kiểm thử nghiệp vụ hoặc hoàn tất phê duyệt phát hành |

Một luồng có nhiều người bấm nút nhưng không gắn approval với commit/digest vẫn có thể triển khai nhầm bản. Một luồng có hàng chục test nhưng cho phép token bất kỳ sửa thẳng production path cũng chưa có ranh giới rõ ràng.

Cần xác định ba nhóm trách nhiệm: người tạo candidate, người đánh giá/phê duyệt và người hoặc hệ thống thực hiện promotion. Một tổ chức nhỏ có thể có vai trò kiêm nhiệm theo quy trình, nhưng không nên nhầm quyền kỹ thuật hiện có với bằng chứng phê duyệt cho lần phát hành đang xét.

## 2. Chọn điểm thực thi của cổng trước production

Có hai mô hình phổ biến:

| Mô hình | Cổng chính | Điều kiện để có ý nghĩa |
|---|---|---|
| Merge đã phê duyệt, Argo CD auto-sync | PR/nhánh production được bảo vệ | Mọi đường ghi desired state phải đi qua yêu cầu kiểm tra/phê duyệt |
| Merge desired state rồi sync thủ công | PR và quyền yêu cầu sync | Không có luồng tự sync hoặc tác nhân khác vượt qua bước chờ |

```mermaid
flowchart LR
    B[Build một artifact bất biến] --> S[Triển khai và kiểm thử staging]
    S --> P[PR promotion production]
    P --> G{Kiểm tra đạt?}
    G -->|Có| R{Người có trách nhiệm phê duyệt?}
    R -->|Có| M[Merge desired state được bảo vệ]
    M --> D[Argo CD auto-sync hoặc sync được kiểm soát]
    D --> V[Kiểm tra rollout và kết quả phục vụ]
    G -->|Chưa| F[Giữ candidate, sửa hoặc tạo bản mới]
```

Với auto-sync, pipeline có thể chỉ cần cập nhật Git mà không giữ token gọi Argo CD API. Khi commit đã vào nguồn được Application theo dõi, controller có thể tự triển khai theo policy; do đó approval phải hoàn tất **trước bước đó**. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu dùng CI environment có required reviewers, approval của environment chỉ bảo vệ job gắn environment đó. Nếu job chờ approval nằm sau một commit production mà Argo CD đã auto-sync, cổng đang đặt quá muộn. Cần để job được bảo vệ kiểm soát chính việc publish desired state, hoặc sử dụng mô hình sync thủ công được kiểm soát riêng.

## 3. Định nghĩa candidate bất biến và phạm vi được phê duyệt

Build một artifact rồi đưa cùng artifact qua các môi trường giúp biết production nhận đúng nội dung đã kiểm thử. Với container, dùng digest hoặc cơ chế định danh bất biến phù hợp; không dùng một tag có thể bị đẩy lại làm bằng chứng duy nhất.

Một hồ sơ candidate có thể ghi:

```yaml
releaseId: rel-checkout-0042
artifact:
  image: registry.example.com/commerce/checkout
  digest: '<SHA256_DIGEST_DA_KIEM_CHUNG>'
stagingEvidence:
  deploymentRevision: '<STAGING_CONFIG_SHA>'
  testReport: https://ci.example.com/runs/0042/tests
target:
  application: checkout-prod-lab
  project: commerce-prod
  clusterId: prod-lab-c001
  namespace: prod-lab
  sourceRevision: '<PRODUCTION_CONFIG_SHA_DU_KIEN>'
  renderedManifestHash: '<HASH_OUTPUT_RENDER_PRODUCTION>'
change:
  dataMigration: none
  rollbackPlan: docs/releases/rel-checkout-0042.md
```

Đây là schema hồ sơ minh họa, không phải resource mà Argo CD tự đọc để chặn sync. Placeholder phải được thay bằng kết quả thật của luồng release. Với lab ConfigMap cuối bài, artifact được mô phỏng bằng release marker; nó không chứng minh một image đã được scan hoặc một dịch vụ đã qua kiểm thử.

Không coi field `approved: true` do tác giả PR tự sửa trong YAML là bằng chứng người khác đã phê duyệt. Approval phải truy xuất được từ hệ thống có danh tính và quyền phù hợp, gắn với revision/diff hoặc candidate mà hệ thống đó bảo vệ.

Phê duyệt cần nêu cả các thay đổi cấu hình production, không chỉ image. Cùng image nhưng thay quyền, resource request, endpoint phụ thuộc, migration hay Secret reference vẫn có thể tạo tác động mới. Nếu nội dung được render thay đổi sau approval, phải đánh giá lại phần thay đổi tương ứng.

## 4. Xây cổng kiểm tra theo loại bằng chứng

Một bộ kiểm tra hợp lý có thể gồm:

| Cổng | Bằng chứng cần gắn với candidate | Ví dụ điều kiện không cho đi tiếp |
|---|---|---|
| Artifact | Digest, nguồn build, kết quả kiểm tra được chọn | Không xác định được artifact hoặc nội dung không đúng bản đã thử |
| Staging | Revision đang chạy và kết quả test | Test fail, chưa hoàn tất hoặc đang trỏ bản khác |
| Render production | Manifest cuối cùng với đúng values/overlay | Source/path sai, resource ngoài phạm vi, thiếu dữ liệu cấu hình |
| Schema/policy | Kết quả kiểm tra đúng output render | Namespace/cluster/loại resource không được phép |
| Diff và phạm vi | Thay đổi so với production hiện tại | Xóa resource hoặc mở RBAC ngoài kế hoạch |
| Dữ liệu | Kế hoạch migration/backup/khôi phục tương ứng | Không có đường xử lý thay đổi dữ liệu cần thiết |
| Sẵn sàng vận hành | Owner, quan sát, cửa sổ triển khai, phương án dừng | Không có người nhận trách nhiệm hoặc không có tiêu chí kiểm chứng |

Các cổng không nhất thiết đều là một công cụ riêng. Điều cần rõ là input, người/hệ thống phát hành kết quả, thời điểm và tiêu chí đạt. Một dấu xanh không có source revision hoặc artifact ID khó dùng làm bằng chứng promotion.

Render với cấu hình production, không chỉ tái sử dụng output staging. Có thể kiểm tra schema bằng dry-run hoặc schema phù hợp và kiểm tra policy theo môi trường. Server-side dry-run cần quyền/kết nối đúng cluster dùng thử hoặc môi trường được cho phép; nó không phải phép thử đầy đủ mọi phụ thuộc runtime.

Với test chạy lâu, đặt thời hạn sử dụng bằng chứng theo nhu cầu. Ví dụ một lần load test của tuần trước có thể không còn đại diện nếu cấu hình, dữ liệu hoặc phụ thuộc đã đổi. Thời hạn cụ thể là quyết định kỹ thuật của hệ thống, không phải một con số chung của Argo CD.

## 5. Bảo vệ Git và tính mới của approval

Nếu production Application theo một nhánh Git, quyền ghi vào nhánh đó nằm trên đường triển khai. Yêu cầu PR, kiểm tra bắt buộc và review phải có hiệu lực cho mọi tác nhân có thể cập nhật nguồn production, bao gồm bot và tài khoản quản trị theo chính sách đã chọn.

Với GitHub, có thể cấu hình required reviews, required status checks, review từ code owner và cơ chế xử lý approval cũ khi diff thay đổi. Một cấu hình cần được thử bằng PR thật: push commit mới sau approval phải dẫn tới việc kiểm tra/phê duyệt lại theo quy tắc đã định. Xem [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Ngoài tác giả PR, cần xét ai có thể dismiss review, bỏ qua protection, đổi workflow CI hoặc phát hành status check bắt buộc. Một check tên `production-policy` chỉ có giá trị khi được phát hành bởi nguồn đáng tin cậy; tên giống nhau không tự chứng minh nó chạy đúng kiểm tra.

CODEOWNERS giúp chọn người review, nhưng chỉ có file CODEOWNERS chưa bắt buộc approval. Khi yêu cầu nhiều nhóm cùng tham gia, kiểm tra rule thực tế; nhiều owner trên một pattern không tự thành yêu cầu đủ mọi nhóm.

| Vai trò Git | Quyền mong muốn minh họa |
|---|---|
| Tác giả candidate | Tạo branch/PR, không ghi thẳng nguồn production |
| Reviewer ứng dụng | Đánh giá thay đổi logic/cấu hình và bằng chứng staging |
| Reviewer nền tảng khi cần | Đánh giá destination, RBAC, policy và tài nguyên dùng chung |
| Bot promotion | Chỉ cập nhật phạm vi được giao qua đường bảo vệ |
| Người quản lý rule | Sửa rule theo quy trình quản trị, không dùng làm bước phát hành thường xuyên |

Nếu bot tạo commit mới, rebase hoặc tự giải quyết conflict sau approval, cần đảm bảo kết quả merge vẫn được kiểm tra theo yêu cầu. Approval cho một diff cũ không nên được dùng để hợp thức hóa nội dung mới chưa được đánh giá.

## 6. Quyền phê duyệt CI không tự trở thành quyền Argo CD

Một số hệ thống CI có environment protection để người được giao phê duyệt job production. Với GitHub Actions, job được duyệt và vượt các protection rule mới được tiếp tục và truy cập environment secret theo cơ chế của nền tảng. Có thể cấu hình chặn tự phê duyệt khi tính năng phù hợp tài khoản/repo. Xem [Reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments).

Thiết kế cần xác định job sau approval sẽ làm gì:

- Publish/update desired state production đã được kiểm chứng vào đường Git được bảo vệ.
- Hoặc yêu cầu sync đúng Application/revision qua danh tính release có phạm vi phù hợp.
- Hoặc chỉ ghi nhận quyết định, trong khi một hệ thống khác thực thi; khi đó phải có ràng buộc rõ giữa quyết định và hệ thống thực thi.

Không để một job không được bảo vệ giữ token có thể sync mọi Application production trong khi job có approval chỉ làm việc phụ. Cũng không cho code không đáng tin cậy chạy với credential production chỉ vì nó nằm trong cùng workflow release.

Quyền trên Git, CI, Argo CD và Kubernetes là các mặt phẳng khác nhau. Ghi rõ danh tính ở từng mặt phẳng, quyền được cấp và đường có thể bypass. Nếu một người được sync trực tiếp bằng Argo CD dù chưa qua job CI, nút approval của job không kiểm soát toàn bộ đường production đó.

## 7. AppProject và role cho luồng release có phạm vi hẹp

Ví dụ AppProject cho môi trường dùng thử `prod-lab`, chỉ cho ConfigMap:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce-prod
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/commerce/promotion-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: prod-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: observer
      groups:
        - commerce-prod-observers
      policies:
        - p, proj:commerce-prod:observer, applications, get, commerce-prod/checkout-prod-lab, allow
    - name: release
      groups:
        - commerce-prod-release
      policies:
        - p, proj:commerce-prod:release, applications, get, commerce-prod/checkout-prod-lab, allow
        - p, proj:commerce-prod:release, applications, sync, commerce-prod/checkout-prod-lab, allow
```

Đây là phạm vi mẫu, không dùng nguyên cho workload production chứa Deployment/Secret hoặc cluster khác. Thay URL và destination theo lab. Nhóm SSO phải có thật, được cấu hình đúng và không mang role rộng khác ngoài ý định.

Role release không cần được cấp update Application, update Project, tạo cluster hoặc quản trị repo credential chỉ để yêu cầu sync. Source revision được cập nhật ở nguồn quản lý khai báo theo luồng promotion đã phê duyệt. Nếu Application do root/ApplicationSet sở hữu, sửa đúng nguồn đó để thay đổi không bị ghi lại.

Phải kiểm tra global default policy và mọi role khác của user/token. Chỉ đọc một role hẹp trong AppProject không chứng minh danh tính không có quyền admin hoặc quyền rộng từ cấu hình chung. Quyền Kubernetes đích cũng phải phù hợp với resource thật; AppProject không tự tạo RoleBinding tại cluster đích.

## 8. Giữ quyền sync gắn với desired revision

Một điểm cần kiểm tra theo phiên bản là khả năng yêu cầu sync sang revision khác revision khai báo trong Application. Không suy rằng chỉ cấp `sync`, không cấp `update`, là đã chặn mọi đường triển khai revision khác.

Tài liệu Argo CD mô tả từ 3.2 có cấu hình yêu cầu quyền override khi sync một revision khác desired source:

```yaml
data:
  application.sync.requireOverridePrivilegeForRevisionSync: "true"
```

Đây là fragment của `argocd-cm`, phải hợp nhất vào nguồn đang quản lý ConfigMap. Nó ảnh hưởng hành vi phân quyền ở cấp instance, cần kiểm tra hỗ trợ/hiệu lực trên bản cài và diễn tập với tài khoản thật. Không thay toàn bộ ConfigMap bằng một key này.

Khi cơ chế được hỗ trợ và bật, người chỉ có sync không nên được đổi sang revision tùy ý nếu thiếu override. Quyền override còn liên quan việc sync manifest tùy ý; không cấp nó như quyền thông thường cho người chỉ cần thực hiện một promotion đã được duyệt. Tham khảo [RBAC — override](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action) và [mã xử lý sync](https://github.com/argoproj/argo-cd/blob/stable/server/application/application.go).

Tài liệu hiện hành cũng có cơ chế tách quyền rollback khỏi sync bằng cấu hình opt-in. Ở chế độ tương thích mặc định của cơ chế đó, rollback vẫn có thể dùng kiểm tra quyền sync. Vì thế phải đánh giá rollback như một đường thực thi cần kiểm soát, không chỉ xem cột override trả về no rồi kết luận mọi đường revision đã đóng.

Nếu áp dụng tính năng tách quyền rollback, kiểm tra key và phiên bản hỗ trợ, cấp quyền riêng theo chính sách rồi thử hành vi. Không sao chép cấu hình mới vào một bản cũ và xem việc API nhận ConfigMap là bằng chứng cơ chế đã hoạt động.

Desired revision nên được pin tới commit cấu hình đã review khi cần gắn chặt phê duyệt với một bản. Nếu Application theo branch đang thay đổi, người thực hiện phải xác định commit thực sẽ được sync và xử lý trường hợp branch tiến thêm sau approval. Phê duyệt cho commit A không tự phê duyệt commit B vừa vào branch.

## 9. Dùng sync window để giới hạn thời gian, không thay approval

Ví dụ fragment thêm vào project để cho `checkout-prod-lab` sync trong một khung giờ minh họa:

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: '0 9 * * 1-5'
      timeZone: Asia/Ho_Chi_Minh
      duration: 2h
      applications:
        - checkout-prod-lab
      manualSync: false
```

Thay lịch theo kế hoạch thực tế. Với allow window khớp Application, chỉ thời gian allow đang active mới cho phép sync, trừ các ngoại lệ hiệu lực đã cấu hình. Active deny window khớp có thể chặn cả khi có allow. Nếu không có window nào khớp, không được suy rằng mọi sync đều bị cấm.

`manualSync: false` ở đây không cho phép dùng ngoại lệ manual sync để vượt cửa sổ đang chặn. Nó không trao quyền sync cho người dùng; Argo CD RBAC vẫn được kiểm tra. Người có quyền sửa project/window có thể thay ranh giới này, nên không cấp quyền đó chỉ để người release tự mở cửa sổ cho mình.

```bash
argocd proj windows list commerce-prod
argocd app get checkout-prod-lab
```

Đọc trạng thái khớp thực tế và timezone. Một cron hợp lệ về cú pháp vẫn có thể tạo cửa sổ sai múi giờ hoặc sai tập Application.

Một số phiên bản có tùy chọn `syncOverrun` để điều khiển operation đang chạy khi chuyển qua ranh giới window. Kiểm tra tính năng và hành vi bản cài nếu rollout có thể kéo dài qua cửa sổ; không giả định đóng window sẽ tự undo những resource đã apply hoặc luôn cho phép operation hoàn tất. Xem [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Window trả lời “khi nào”, approval trả lời “candidate nào được chấp nhận bởi ai”. Dùng cả hai khi cần, nhưng không lấy việc đồng hồ đã tới 9 giờ làm bằng chứng một release cụ thể đã được phê duyệt.

## 10. Lab: source production được pin, không bật auto-sync

Chuẩn bị Argo CD lab trong cluster được context `management` quản lý, namespace workload `prod-lab` và repo Git dùng thử. Repo có phần resource được Argo CD đọc riêng với hồ sơ release:

```text
promotion-lab/
├── environments/prod/
│   ├── kustomization.yaml
│   └── configmap.yaml
├── releases/rel-checkout-0042.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

`environments/prod/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-release
data:
  releaseId: rel-checkout-0042
  artifactMarker: tested-candidate-0042
```

`environments/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

Hồ sơ release nằm ngoài path Kustomize workload để không bị apply như một Kubernetes resource không có schema. Trong lab, marker đại diện candidate; không dùng nó làm bằng chứng về image digest hoặc chất lượng runtime thật.

`argocd/project.yaml` dùng project ở phần 7. `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-prod-lab
  namespace: argocd
spec:
  project: commerce-prod
  source:
    repoURL: https://git.example.com/commerce/promotion-lab.git
    targetRevision: '<PRODUCTION_CONFIG_SHA_DA_PHE_DUYET>'
    path: environments/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: prod-lab
```

Thay repo/SHA bằng dữ liệu thật. `prod-lab` là namespace dùng thử, không phải production. Namespace được nền tảng tạo trước; Application không dùng CreateNamespace và không chứa tài nguyên cấp cluster.

Vì Application pin SHA, source workload phải được commit trước, rồi nguồn định nghĩa Application mới tham chiếu SHA đó. Nếu dùng monorepo, không yêu cầu file Application tự chứa SHA của chính commit đang được tạo. Luồng cập nhật Application là một thay đổi được review riêng hoặc được công cụ promotion quản lý đúng phạm vi.

Không thêm automated sync trong baseline. Tạo Application không tự là quyết định release; người thực hiện sẽ kiểm tra candidate, quyền và window trước lần sync.

## 11. Lab: cấu hình cổng Git và thử candidate bị chặn

Trên repo dùng thử, cấu hình rule cho branch chứa desired state production theo chính sách đã chọn: PR bắt buộc, check bắt buộc có nguồn phát hành đáng tin cậy, reviewer phù hợp và xử lý approval cũ khi diff đổi. Nếu dùng CI environment approval, đặt nó ở job kiểm soát publish/promotion hoặc yêu cầu sync, không ở một job chạy sau khi triển khai đã hoàn tất.

Các check có thể được đặt tên rõ mục đích, chẳng hạn `render-prod`, `prod-policy`, `staging-evidence`. Đây là tên minh họa; phải có triển khai CI thực phát hành kết quả tương ứng. Bài không coi việc thêm tên check vào hồ sơ YAML là đã tạo cổng kiểm tra.

Chạy hai bài thử trên PR lab:

| Bài thử | Cách tạo tình huống | Kỳ vọng |
|---|---|---|
| Kết quả kiểm tra không đạt | Candidate thiếu bằng chứng hoặc một check thực sự fail | Không merge/publish desired state production qua đường được bảo vệ |
| Nội dung đổi sau approval | Push một thay đổi reviewable mới sau lần duyệt | Hệ thống yêu cầu kiểm tra/phê duyệt lại theo rule đã cấu hình |

Nếu hệ thống vẫn cho merge bằng bypass, xác định danh tính và quyền bypass. Không kết luận gate hoạt động chỉ vì tài khoản tác giả bình thường bị chặn trong khi bot release có thể ghi thẳng cùng nguồn mà không qua rule.

Với candidate hợp lệ, người duyệt cần đọc cả diff production và bằng chứng liên kết. Ví dụ check render có thể được chuẩn bị bằng:

```bash
kubectl kustomize environments/prod
kubectl --context management apply --dry-run=server --validate=strict \
  -k environments/prod -n prod-lab
```

Namespace phải tồn tại và người chạy có quyền dry-run phù hợp trong lab. Dry-run không chứng minh test staging, approval hoặc khả năng phục vụ của ứng dụng. Những bằng chứng này đến từ các cổng tương ứng.

Sau khi PR đủ điều kiện, merge theo danh tính được giao quyền và ghi lại commit production thực tế. Chỉ lúc đó cập nhật desired SHA của Application theo nguồn quản lý đã kiểm soát. Bằng chứng cần truy ngược được từ Application revision tới PR, candidate và kết quả kiểm tra.

## 12. Lab: kiểm tra quyền và cửa sổ chặn

Dùng tài khoản observer trước, kiểm tra quyền hiệu lực:

```bash
argocd account can-i get applications commerce-prod/checkout-prod-lab
argocd account can-i sync applications commerce-prod/checkout-prod-lab
```

Với đúng role mẫu và không có quyền bổ sung, observer được get nhưng không được sync. Sau đó dùng tài khoản release trong phiên riêng hoặc đăng nhập lại đúng danh tính, kiểm tra:

```bash
argocd account can-i sync applications commerce-prod/checkout-prod-lab
argocd account can-i update applications commerce-prod/checkout-prod-lab
argocd account can-i override applications commerce-prod/checkout-prod-lab
argocd account can-i update projects commerce-prod
argocd account can-i sync applications commerce-prod/another-app
```

Kỳ vọng lần lượt là yes, no, no, no, no. `account can-i` kiểm tra quyền Argo CD, không kiểm tra kết quả CI hoặc quyền Kubernetes đích. Xem [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Nếu có bật yêu cầu override cho revision sync, bổ sung phép thử trên lab với một SHA khác chưa được duyệt và sync dry-run theo khả năng của bản CLI. Kỳ vọng bị từ chối vì thiếu override. Không thử đường này trên production; kiểm tra no ở quyền override riêng chưa đủ chứng minh cờ ràng buộc revision đã có hiệu lực.

Để thử sync window mà không chờ lịch production minh họa, quản trị viên lab có thể tạm khai báo deny window liên tục trong **project lab**:

```yaml
spec:
  syncWindows:
    - kind: deny
      schedule: '* * * * *'
      timeZone: Etc/UTC
      duration: 2m
      applications:
        - checkout-prod-lab
      manualSync: false
```

Sau khi window active và được Application nhận diện, người release dù có sync vẫn phải bị window chặn. Đọc `argocd app get` và danh sách windows để xác nhận nguyên nhân, thay vì xem mọi lỗi sync đều là cổng thời gian hoạt động đúng.

Sau phép thử, quản trị viên đưa project lab về lịch mong muốn theo nguồn khai báo. Không giao quyền sửa project cho release operator để tự mở gate. Việc sửa deny window ở đây là thao tác diễn tập policy, không phải mô hình phê duyệt một release production bằng cách nới project cho mỗi lần triển khai.

## 13. Thực hiện sync và xác nhận sau promotion

Khi candidate đã được duyệt, desired SHA đúng và cửa sổ cho phép, người release đọc lại Application/diff trước khi thực hiện:

```bash
argocd app get checkout-prod-lab
argocd app diff checkout-prod-lab
argocd app sync checkout-prod-lab
argocd app wait checkout-prod-lab --sync --timeout 120
kubectl --context management -n prod-lab get configmap checkout-release \
  -o jsonpath='{.data.releaseId}'
```

Kết quả lab phải là release ID đã phê duyệt. Đối chiếu source revision và thời điểm operation; không chỉ đọc một status cũ đã được cache. Với môi trường thật, kiểm tra cả digest/image thực, rollout, health và tín hiệu phục vụ theo runbook.

Ghi nhận các mốc riêng: approval, merge/publish desired state, bắt đầu sync, operation hoàn tất và kiểm tra phục vụ đạt. Chúng không nhất thiết cùng thời điểm hoặc cùng người thực hiện.

Synced nghĩa desired/live đạt điều kiện đối soát của Argo CD; Healthy phản ánh health assessment của resource. Cả hai không tự chứng minh tỷ lệ lỗi nghiệp vụ, latency, tính đúng dữ liệu hoặc trải nghiệm người dùng đã đạt. Chọn tiêu chí quan sát sau release phù hợp dịch vụ và quy định ai quyết định tiếp tục/dừng khi chỉ số xấu.

Có thể dùng hook để kiểm tra sau apply, nhưng PostSync không phải cổng trước production vì workload đã được đưa xuống cluster. Với full sync/hook, phải hiểu vòng đời và đường thực hiện; selective sync có thể không chạy hook. Không biến một thao tác bỏ qua hook thành bằng chứng đã đi qua đủ kiểm thử. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Nếu rollout nhiều cluster/Application, ghi rõ gate áp dụng cho một Application, một nhóm hay toàn release. Một Application dev đã Healthy không tự phê duyệt mọi prod Application; một nhóm rollout dừng không thay thế kiểm soát quyền người có thể sync trực tiếp nhóm sau.

## 14. Xử lý thất bại, rollback và ngoại lệ có trách nhiệm

Khi gate fail, giữ nguyên desired state production chưa được phê duyệt. Sửa candidate hoặc tạo bản mới, chạy lại những bằng chứng bị ảnh hưởng. Không đổi tên một check hoặc đánh dấu thành công thủ công để tiếp tục mà không có quyết định ngoại lệ được ghi nhận.

Nếu sync đã bắt đầu, thay đổi có thể đã được apply một phần. Dừng một operation hoặc đóng window không tự hoàn tác resource đã ghi. Cần đọc operation result và trạng thái thực trước khi quyết định retry, sửa tiến hoặc rollback.

Kế hoạch khôi phục nên xác định revision/config/artifact đã kiểm chứng, phạm vi dữ liệu và danh tính được quyền thực hiện. Với GitOps, cập nhật desired state ở đúng nguồn để lần reconcile sau không đưa hệ thống trở lại bản lỗi. Một lệnh rollback trực tiếp không sửa Git và có thể bị policy/auto-sync hoặc nguồn cha ảnh hưởng.

Với migration dữ liệu, revert image/manifest không bảo đảm database quay về schema/dữ liệu cũ. Approval cho release nên bao gồm đánh giá tương thích và phương án phục hồi/sửa tiến cần thiết từ trước.

Ngoại lệ khẩn cấp cần có phạm vi rõ: sự cố nào, người quyết định, candidate hoặc thao tác được phép, thời hạn, người thực hiện và bằng chứng kiểm tra sau cùng. Dùng quyền tạm thời theo cơ chế tổ chức đã định thay vì giữ một token admin dùng cho mọi lần release. Sau xử lý, đưa thay đổi về Git, thu hồi quyền tạm và xem lại nguyên nhân phải dùng ngoại lệ.

Một ngoại lệ được ghi nhận không đồng nghĩa tự động mở tất cả cổng. Có thể cần tiếp tục giữ ranh giới namespace, quyền Kubernetes và bảo vệ dữ liệu trong khi rút gọn một số bước kiểm tra theo quyết định sự cố cụ thể.

## 15. Kiểm toán luồng phê duyệt bằng bằng chứng

Một release production nên nối được các thông tin sau:

| Bằng chứng | Mục đích |
|---|---|
| Candidate/release ID và artifact digest | Xác định nội dung thực được phát hành |
| Source/config SHA và output render được kiểm tra | Xác định desired state đã được đánh giá |
| Kết quả staging/CI cùng revision | Chứng minh cổng kỹ thuật áp dụng cho đúng bản |
| Approval với danh tính và thời điểm | Xác định quyết định của người có trách nhiệm |
| PR/merge hoặc bước publish production | Xác định lúc desired state được đưa vào nguồn theo dõi |
| Operation Argo CD và danh tính thực hiện | Xác định lần sync thực tế |
| Kết quả rollout/kiểm tra phục vụ | Xác định kết quả sau triển khai |
| Ngoại lệ và thay đổi quyền nếu có | Giải thích đường thực hiện khác baseline |

Các tình huống cần diễn tập định kỳ gồm: check fail, approval cũ sau commit mới, user thiếu quyền sync, user có sync nhưng window chặn, yêu cầu revision khác thiếu override, desired SHA sai, rollout fail và khôi phục theo runbook. Mỗi tình huống phải bị chặn hoặc xử lý tại đúng lớp dự kiến; token hết hạn không phải bằng chứng một cổng approval được thiết kế đúng.

Kiểm tra lại sau nâng cấp Argo CD, thay nhà cung cấp Git/CI, thay role SSO hoặc chuyển Application sang ApplicationSet. Một cấu hình vẫn parse được không bảo đảm mọi đường quyền và override có hành vi cũ.

Luồng đạt yêu cầu khi chỉ candidate đủ bằng chứng mới được publish vào production, approval gắn với đúng nội dung, người thực hiện có quyền đủ hẹp, thời gian triển khai được kiểm soát khi cần, và kết quả thực tế được xác nhận sau sync. Khi các bước đó nối thành một chuỗi có thể truy vết, cổng kiểm tra và quyền phê duyệt mới trở thành phần vận hành của GitOps thay vì những dấu xác nhận rời rạc.