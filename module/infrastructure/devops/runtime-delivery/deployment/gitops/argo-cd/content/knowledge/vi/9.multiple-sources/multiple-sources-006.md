# Đánh giá tính tái lập khi nhiều revision cùng thay đổi

Với một Application có nhiều source, câu hỏi “đã triển khai commit nào” thường chưa đủ. Một lần tạo manifests có thể sử dụng commit của nhiều Git repository, phiên bản chart, values riêng và những dependency ngoài danh sách source. Muốn tái tạo kết quả, cần ghi lại bộ đầu vào thực sự được dùng.

Bài học giúp bạn phân biệt ref yêu cầu với revision đã resolve, nhận ra tổ hợp trung gian khi các nguồn thay đổi độc lập và xây quy trình promotion, kiểm chứng, rollback theo một bộ revision.

Ví dụ thực hành chỉ dùng hai ConfigMap để quan sát sự tương thích giữa nguồn. Các ký hiệu A1, A2, B1, B2 là tên ngắn trong bài, cần được thay bằng commit thật khi thao tác.

## 1. Phân biệt ba mức tái lập

| Mức | Câu hỏi cần trả lời |
| --- | --- |
| Tái lập đầu vào | Có lấy lại đúng source, revision và tham số đã chọn không? |
| Tái lập manifests | Từ đầu vào đó có tạo được cùng ý nghĩa tài nguyên Kubernetes không? |
| Tái lập hành vi chạy | Workload, dữ liệu và hệ thống ngoài có hoạt động như lần trước không? |

Khóa các commit là nền tảng quan trọng nhưng chưa giải quyết mọi mức. Cùng commit có thể tham chiếu remote base thay đổi được; cùng YAML Deployment có thể dùng image tag đã bị ghi lại; cùng image có thể kết nối cơ sở dữ liệu đã thay schema.

Trong bài, đánh giá tính tái lập bắt đầu từ đầu vào và manifests. Khả năng khôi phục hành vi ứng dụng còn cần kế hoạch về dữ liệu, dịch vụ ngoài và kiểm thử tương thích.

Không dùng trạng thái `Synced` như bằng chứng duy nhất. Nó cho biết kết quả so sánh desired với live theo cấu hình, không xác nhận mọi đầu vào đã được lưu giữ hoặc bộ nguồn đã được kiểm tra về ý nghĩa nghiệp vụ.

## 2. Xem một lần render là một bộ nguồn có thứ tự

Có thể mô tả đầu vào:

~~~text
Nguồn 1: repository + path/chart + requested ref + resolved revision
Nguồn 2: repository + path/chart + requested ref + resolved revision
...
Tham số: values, image overrides, patches, release name, namespace
Công cụ: Helm/Kustomize/plugin và các tùy chọn ảnh hưởng render
Phụ thuộc: remote base, chart dependency, artifact bên ngoài
~~~

Với hai source, gọi bộ revision đã chọn là:

~~~text
R = (A1, B1)
~~~

Đây là một cặp, không phải phép nối hai tên branch thành một revision Git mới. Cần giữ cả danh tính source và thứ tự để hiểu mỗi phần tử thuộc nguồn nào.

Argo CD sinh manifests từ các source và kết hợp chúng. Nếu hai source tạo cùng resource identity, source đứng sau có ưu tiên và có warning tương ứng. Vì vậy, thứ tự source cũng có thể ảnh hưởng kết quả. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Không chỉ ghi danh sách hash rời rạc. Một hash cần đi cùng repository, path/chart và vai trò. Đổi thứ tự source mà không đổi hash vẫn có thể thay đổi resource được chọn khi trùng.

## 3. Ref yêu cầu khác revision đã resolve

| Khai báo | Ý nghĩa | Cần ghi thêm |
| --- | --- | --- |
| `targetRevision: main` | Theo đầu branch Git | Commit thực tế tại lần so sánh hoặc sync |
| `targetRevision: v1.4.2` trên Git | Theo tag Git | Commit mà tag trỏ đến |
| Full Git commit SHA | Chọn nội dung Git cụ thể | Repository và khả năng lấy lại commit |
| Chart version `1.4.2` | Chọn package chart | Nguồn package và chính sách giữ/bất biến |
| Khoảng chart version | Chọn version phù hợp điều kiện | Version thực tế đã được chọn |

Branch hoặc tag có thể thay đổi ý nghĩa. Full commit pin giữ định danh nội dung Git, nhưng parameter override vẫn có thể tác động kết quả. Các chiến lược được mô tả tại [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Ví dụ `main` là yêu cầu theo dõi; `a1b2...` là kết quả resolve ở một thời điểm. Báo cáo chỉ ghi “main” không đủ để tái tạo lần triển khai sau khi branch đã tiến thêm.

Tên tag giống nhau ở hai repository cũng không tạo quan hệ nguyên tử. `v2.0.0` của nguồn A và `v2.0.0` của nguồn B có thể được tạo vào hai thời điểm khác nhau và chưa từng được kiểm tra cùng nhau.

## 4. Tổ hợp trung gian xuất hiện như thế nào?

Giả sử hai nguồn thay đổi độc lập:

~~~mermaid
flowchart LR
    A["T0: A1 + B1 đã kiểm chứng"] --> B["T1: nguồn A có A2, B vẫn B1"]
    B --> C["T2: nguồn B có B2"]
    A --> D["Tổ hợp A1 + B1"]
    B --> E["Có thể quan sát A2 + B1"]
    C --> F["Tổ hợp A2 + B2"]
~~~

Nếu một lần resolve diễn ra giữa T1 và T2, nó có thể tạo bộ `(A2, B1)`. Nếu chỉ kiểm tra sau T2, bạn có thể chỉ thấy `(A2, B2)`. Controller không nhất thiết quan sát hoặc triển khai mọi trạng thái trung gian.

Hai nguồn cùng theo branch `main` không có một Git commit chung để khóa “thời điểm hiện tại của cả hai”. Tương tự, hai pull request được merge gần nhau không tạo giao dịch liên repository.

Từ mô hình đó, có thể suy ra: khi khả năng tương thích yêu cầu A2 và B2 đi cùng, theo branch độc lập cần một quy trình điều phối thêm. Đừng dựa vào tốc độ merge hoặc khoảng polling như bảo đảm tính nhất quán.

Auto-sync có thể triển khai một bộ desired mới khi phát hiện khác biệt theo chính sách. Tắt `selfHeal` không bảo đảm thay đổi live được giữ trong multi-source: thay đổi ở source khác vẫn có thể kích hoạt auto-sync. Xem [Automatic Self-Healing](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automatic-self-healing).

## 5. Chuẩn bị ví dụ hai nguồn có hợp đồng dữ liệu

Nguồn A, repository `shared-config.git`:

~~~text
shared-config/
└── apps/
    └── orders/
        └── shared/
            └── contract.yaml
~~~

Nội dung ở commit A1:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-contract
data:
  supportedMode: v1
~~~

Nguồn B, repository `runtime-config.git`:

~~~text
runtime-config/
└── environments/
    └── dev/
        └── runtime.yaml
~~~

Nội dung ở commit B1:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  expectedMode: v1
~~~

Quy ước của bài: `supportedMode` phải bằng `expectedMode`. Đây là hợp đồng dùng để quan sát, không phải quy tắc Kubernetes tự áp dụng cho hai ConfigMap.

Tạo A2 bằng cách đổi `supportedMode` thành `v2`. Tạo B2 bằng cách đổi `expectedMode` thành `v2`.

| Bộ revision | Dữ liệu quan sát | Đánh giá theo hợp đồng bài |
| --- | --- | --- |
| A1, B1 | v1, v1 | Phù hợp |
| A2, B1 | v2, v1 | Không phù hợp |
| A1, B2 | v1, v2 | Không phù hợp |
| A2, B2 | v2, v2 | Phù hợp |

Cả bốn tổ hợp vẫn có thể là YAML hợp lệ. Đây là lý do validation cấu trúc và sync thành công chưa thay thế kiểm tra tương thích giữa các nguồn.

## 6. Application theo hai branch để quan sát

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-multi-dev
  namespace: argocd
spec:
  project: orders-lab
  sources:
    - repoURL: https://git.example.com/platform/shared-config.git
      targetRevision: main
      path: apps/orders/shared

    - repoURL: https://git.example.com/teams/orders/runtime-config.git
      targetRevision: main
      path: environments/dev

  destination:
    server: https://kubernetes.default.svc
    namespace: orders-multi-lab
~~~

Thay URL bằng hai repository lab. Chuẩn bị namespace, project cho phép cả hai source và ConfigMap, cùng credential đọc từng repository nếu private. Hai thư mục chỉ chứa manifests phục vụ bài để việc phát hiện công cụ không làm thay đổi ý định.

Application chưa bật auto-sync. Bạn có thể xem những tổ hợp được render mà chưa yêu cầu apply lên cluster.

Tại A1 và B1:

~~~powershell
argocd app get orders-multi-dev --hard-refresh
argocd app manifests orders-multi-dev
argocd app diff orders-multi-dev
~~~

Sau khi nguồn A có A2 nhưng B chưa có B2, refresh và xem lại. Kết quả có thể xuất hiện v2 ở `orders-contract` nhưng v1 ở `orders-runtime`. Sau khi B2 được công bố, kiểm tra bộ v2/v2.

Không biến thử nghiệm này thành thay đổi nguồn sản xuất. Các commit, branch và Application cần thuộc môi trường lab.

## 7. Khóa bộ revision đã được chấp nhận

Khi muốn triển khai A2 cùng B2, cập nhật Application hoặc nguồn sinh Application để chọn hai commit thật:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/platform/shared-config.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_A2
      path: apps/orders/shared

    - repoURL: https://git.example.com/teams/orders/runtime-config.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_B2
      path: environments/dev
~~~

Các chuỗi trên là placeholder, cần thay bằng commit đã xác minh. Giữ thứ tự, URL và path tương ứng.

Nếu Application được quản lý trong một repository phát hành, một commit của repository đó có thể ghi lại cặp reference A2/B2. Commit phát hành không gộp lịch sử hai repo, nhưng nó biểu diễn quyết định chọn bộ đầu vào.

Điều cần đạt là cập nhật một cấu hình có đầy đủ cặp revision, thay vì chỉnh source A trước, chờ một lúc rồi chỉnh source B trên đối tượng Application đang tự triển khai.

Ngay cả khi cặp reference được cập nhật trong một Application manifest, apply các resource Kubernetes vẫn không trở thành giao dịch nguyên tử trên toàn cluster. Một số resource có thể cập nhật trước, resource khác thất bại. Cần kế hoạch tương thích và đánh giá operation riêng.

## 8. Đọc đúng revision của comparison và operation

Một Application multi-source có dữ liệu theo nhiều ngữ cảnh:

| Ngữ cảnh | Source đi cùng | Revision đi cùng |
| --- | --- | --- |
| So sánh live/desired hiện tại | `status.sync.comparedTo.sources` | `status.sync.revisions` |
| Kết quả operation đã ghi nhận | `status.operationState.syncResult.sources` | `status.operationState.syncResult.revisions` |
| Một mục history | `status.history[].sources` | `status.history[].revisions` |

Các trường đa nguồn được mô tả trong [kiểu dữ liệu Application của Argo CD](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go). Kiểm tra schema và dữ liệu thực tế của phiên bản đang cài.

Điểm quan trọng là ghép **sources và revisions cùng một ngữ cảnh**. Không ghép revision của operation cũ với `spec.sources` hiện tại nếu spec đã đổi URL, path hoặc thứ tự.

Có thể xem:

~~~powershell
argocd app get orders-multi-dev --show-operation
argocd app history orders-multi-dev
kubectl -n argocd get application orders-multi-dev -o json
~~~

Để tóm tắt comparison bằng PowerShell:

~~~powershell
$appSnapshot = kubectl -n argocd get application orders-multi-dev -o json | ConvertFrom-Json

$comparisonSources = @($appSnapshot.status.sync.comparedTo.sources)
$comparisonRevisions = @($appSnapshot.status.sync.revisions)

if ($null -eq $appSnapshot.status.sync.comparedTo.sources -or
    $null -eq $appSnapshot.status.sync.revisions -or
    $comparisonSources.Count -ne $comparisonRevisions.Count) {
  throw 'Chua co du lieu comparison multi-source day du de ghep revision'
}

for ($sourceIndex = 0; $sourceIndex -lt $comparisonSources.Count; $sourceIndex++) {
  [pscustomobject]@{
    Repository = $comparisonSources[$sourceIndex].repoURL
    Path = $comparisonSources[$sourceIndex].path
    Chart = $comparisonSources[$sourceIndex].chart
    Requested = $comparisonSources[$sourceIndex].targetRevision
    Resolved = $comparisonRevisions[$sourceIndex]
  }
}
~~~

Bảng này tóm tắt một snapshot comparison, chưa xác nhận operation nào đã apply bộ đó. Đọc thêm phase, thời điểm và syncResult của operation cần điều tra.

Nếu dữ liệu chưa đầy đủ hoặc có lỗi resolve, đừng tự điền tên branch vào cột resolved commit để làm báo cáo trông hoàn chỉnh. Ghi rõ phần chưa xác minh.

## 9. Lưu một hồ sơ phát hành có đủ đầu vào

Một file hồ sơ của quy trình có thể có dạng:

~~~yaml
releaseId: orders-release-2026-11
application: orders-multi-dev

orderedSources:
  - role: shared-contract
    repository: https://git.example.com/platform/shared-config.git
    path: apps/orders/shared
    resolvedCommit: REPLACE_WITH_FULL_COMMIT_A2

  - role: runtime-config
    repository: https://git.example.com/teams/orders/runtime-config.git
    path: environments/dev
    resolvedCommit: REPLACE_WITH_FULL_COMMIT_B2

validation:
  expectedSupportedMode: v2
  expectedRuntimeMode: v2
  result: pending
~~~

Đây là định dạng hồ sơ do quy trình tự đặt, không phải một Kubernetes CRD hay file mà Argo CD tự hiểu để khóa source.

Hồ sơ thực tế có thể bổ sung phiên bản công cụ, tham số render, identity của artifact và vị trí bằng chứng validation. Giữ reference đến nội dung được kiểm tra thay vì chỉ ghi “đã test bản mới nhất”.

Nếu dùng Helm chart cùng Git values, bộ đầu vào cần có chart repository/name/version, Git values commit, thứ tự file, values inline và parameters. Source chỉ cung cấp values vẫn ảnh hưởng manifests dù không tự sinh resource riêng.

Nếu có người sửa trực tiếp parameter trên Application, commit source có thể không còn mô tả toàn bộ ý định triển khai. Tìm đúng nguồn quản lý Application và lưu các override được chấp nhận vào quy trình có truy vết.

## 10. Khóa source chưa khóa dependency và công cụ

Một số đầu vào dễ bị bỏ sót:

| Đầu vào khác | Vì sao ảnh hưởng tái lập? |
| --- | --- |
| Kustomize remote base theo branch | Có thể đổi dù commit source chính cố định |
| Helm chart/dependency bên ngoài | Nội dung hoặc version resolve có thể thay đổi |
| Plugin và phiên bản công cụ | Logic render hoặc khả năng xử lý có thể khác |
| Giá trị ngẫu nhiên hoặc thời gian trong template | Cùng nguồn có thể sinh nội dung mới |
| API capabilities và render options | Template có thể chọn nhánh đầu ra khác |
| Secret được lấy từ hệ thống ngoài | Cần ghi identity/version theo chính sách, không lưu bí mật tùy tiện |

Argo CD nêu việc remote base hoặc nguồn upstream có thể khiến manifests ở cùng Git revision thay đổi ý nghĩa. Xem [Ensuring Manifests at Git Revisions Are Truly Immutable](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#ensuring-manifests-at-git-revisions-are-truly-immutable).

Một ví dụ khác là Helm dùng `randAlphaNum` khi render: giá trị ngẫu nhiên có thể tạo diff lặp lại. Cần thiết kế giá trị ổn định qua cơ chế cấu hình phù hợp; không chỉ lặp lại sync. Xem [Argo CD Helm — Random Data](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

Không bỏ qua trường thay đổi ngẫu nhiên trong báo cáo chỉ để hai bản render có vẻ giống nhau. Trước hết xác định nó có thuộc hành vi triển khai cần tái lập không và sửa nguồn gây bất định khi phù hợp.

Khi nâng Argo CD, Helm, Kustomize hoặc plugin, build lại các bộ nguồn tiêu biểu và xem diff. Một bộ commit đã giữ nguyên vẫn cần được kiểm chứng trên môi trường render mới.

## 11. Image digest và dữ liệu chạy là các lớp riêng

Ví dụ Deployment ở commit cố định nhưng dùng:

~~~yaml
image: registry.example.com/orders-api:release
~~~

Nếu tag `release` được ghi lại đến nội dung khác, Pod tạo sau có thể chạy image khác dù chuỗi manifests không đổi. Digest giúp chọn nội dung image cụ thể; xem [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/#updating-images).

Cần phân biệt:

- Git commit chọn cấu hình.
- Chart version chọn package template.
- OCI manifest digest chọn artifact ở registry.
- Container image digest chọn nội dung chạy của workload.
- Snapshot hoặc phiên bản dữ liệu thuộc quy trình khác.

Trong hồ sơ tái lập, chỉ ra những lớp nào đã được khóa và những lớp nào còn thay đổi được. Không ghi “tái lập hoàn toàn” nếu chỉ có hai Git SHA.

Khôi phục manifests cũ không hoàn tác migration dữ liệu hoặc thay đổi trong dịch vụ bên ngoài. Quy trình rollback cần xác nhận khả năng chạy của phiên bản cũ với trạng thái dữ liệu hiện có.

## 12. Promotion theo bộ đầu vào đã kiểm chứng

Một quy trình đề xuất:

1. Các đội phát hành source A và B vào những revision xác định.
2. Pipeline hoặc người phụ trách tạo một ứng viên `(A2, B2)`.
3. Build bộ manifests, kiểm tra cấu trúc và hợp đồng tương thích.
4. Review cặp reference cùng diff với bản đang chấp nhận.
5. Cập nhật một nguồn cấu hình phát hành có đủ mọi reference.
6. Triển khai vào môi trường thử nghiệm và ghi kết quả.
7. Promotion bộ reference đã kiểm chứng sang môi trường tiếp theo, cùng các khác biệt môi trường có chủ đích.

Quy trình này là đề xuất tổ chức vận hành, không phải chức năng khóa giao dịch mà multi-source tự cung cấp.

Nếu dev và prod có values khác nhau, “cùng phiên bản phát hành” cần định nghĩa rõ phần chung và phần riêng. Không thể chỉ ghi “đã test A2/B2 ở dev” mà bỏ qua prod values làm thay đổi quyền, lưu trữ hoặc topology.

Sync windows có thể kiểm soát thời điểm triển khai, nhưng không chọn thay bạn một cặp revision tương thích. Chờ đến cùng một khung giờ trong khi vẫn theo hai branch thay đổi được chưa chứng minh bộ đầu vào đã được review.

Với thay đổi cần nhiều bước, thiết kế tương thích chuyển tiếp có thể cho phép A2 làm việc với cả B1 và B2. Khi đó các tổ hợp trung gian được kiểm tra và chấp nhận rõ, thay vì cố giả định chúng không bao giờ xuất hiện.

## 13. Rollback theo bộ revision và trạng thái operation

Khi gặp sự cố, xác định trước:

- Bộ revision đang được comparison quan sát.
- Bộ revision operation gần nhất đã áp dụng.
- Operation có hoàn tất hay còn tài nguyên lỗi.
- Bộ revision trước đó đã được kiểm chứng.
- Có migration hoặc dữ liệu ngoài nào giới hạn việc quay lại.

Ví dụ bản tốt là A1/B1, bản lỗi là A2/B2. Đưa riêng A về A1 có thể tạo A1/B2 chưa được kiểm tra. Cần quay lại một bộ tương thích hoặc chọn tổ hợp chuyển tiếp có bằng chứng.

Ưu tiên giữ quyết định rollback trong nguồn quản lý Application để controller tiếp tục đối soát nhất quán. Nếu sử dụng history rollback theo quy trình sự cố, kiểm tra khả năng của phiên bản và chính sách auto-sync; Argo CD không cho history rollback khi automated sync đang bật. Tham khảo [Automated Sync Semantics](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

History là bằng chứng hữu ích nhưng không thay thế lưu giữ nguồn. Một history ID không bảo đảm chart package, commit, dependency hoặc image cũ vẫn còn lấy được.

Cũng không suy ra operation thất bại đồng nghĩa mọi resource vẫn ở trạng thái cũ. Đọc kết quả từng resource và live state để biết phần nào đã thay đổi trước khi quyết định bước tiếp theo.

## 14. Kiểm chứng tái lập bằng hai lần render

Có thể kiểm tra theo hai lớp:

**So sánh artifact render.** Lưu kết quả manifests với cùng bộ nguồn, công cụ và tham số, rồi thực hiện một lần render độc lập theo quy trình. So sánh nội dung để phát hiện đầu vào ngoài hoặc bất định.

**So sánh ý nghĩa tài nguyên.** Một khác biệt về thứ tự khóa YAML hoặc khoảng trắng không nhất thiết thay đổi tài nguyên. Khi cần, sử dụng cách chuẩn hóa có quy định rõ để so sánh cấu trúc, giữ nguyên thứ tự list có ý nghĩa và các trường ảnh hưởng triển khai.

Không tự loại mọi annotation hoặc dữ liệu biến động chỉ để hash giống nhau. Nếu chọn fingerprint của artifact, ghi cách xuất và chuẩn hóa để người khác kiểm tra lại được.

Trong lab có thể lưu đầu ra:

~~~powershell
argocd app manifests orders-multi-dev | Set-Content -LiteralPath ./orders-multi-render.yaml -Encoding utf8
Get-FileHash -LiteralPath ./orders-multi-render.yaml -Algorithm SHA256
~~~

Hash nhận diện file đã lưu theo đúng biểu diễn đó. Nó không tự xác nhận identity của source, tính tương thích hoặc live state.

Lặp lại việc đọc từ cache chưa phải phép kiểm tra render độc lập. Khi cần xác minh tái lập, kiểm soát cách lấy nguồn và môi trường render. Hard refresh có thể hỗ trợ đọc lại nguồn, nhưng vẫn cần biết phiên bản, dependency và bộ revision thực tế.

Manifests có thể chứa bí mật. Nếu lưu artifact hoặc fingerprint trong pipeline, chọn nơi lưu và phạm vi truy cập phù hợp, không đẩy toàn bộ output lên một kho công khai chỉ để làm bằng chứng.

## 15. Đánh giá theo tiêu chí rõ ràng

| Tiêu chí | Câu hỏi đánh giá |
| --- | --- |
| Định danh nguồn | Có đủ repository, path/chart, thứ tự và revision đã resolve không? |
| Đầu vào ổn định | Có branch/tag mutable, version range hoặc tham số ngoài chưa ghi nhận không? |
| Dependency | Có khóa và giữ được các nguồn phụ thuộc không? |
| Công cụ | Có biết binary, plugin và options tạo manifests không? |
| Tương thích | Bộ revision đã được kiểm tra cùng nhau hay chỉ từng nguồn riêng lẻ? |
| Quan sát operation | Có biết bộ nào đã apply và phần nào thất bại không? |
| Lưu giữ | Có lấy lại được commit, package, artifact, image trong thời gian yêu cầu không? |
| Quyền truy cập | Credential và trust có cho phép thực hiện lại việc đọc nguồn không? |
| Runtime | Dữ liệu và dịch vụ ngoài có kế hoạch tương thích/khôi phục không? |

Có thể dùng mức đánh giá nội bộ như “đủ tái lập manifests”, “còn dependency thay đổi được” hoặc “chưa đủ bằng chứng”. Không cần một điểm số tổng hợp che mất tiêu chí đang thiếu.

Một bản render giống nhau nhưng không có kiểm tra hợp đồng A/B vẫn có thể là bộ tái lập được của một cấu hình sai. Tính ổn định và tính đúng là hai yêu cầu cần đánh giá cùng nhau.

## 16. Bài thực hành và hồ sơ kết quả

Thực hiện trên hai repository lab:

1. Tạo A1/B1 và Application chưa bật auto-sync.
2. Ghi requested ref và resolved revision của từng source.
3. Xem manifests, xác nhận hợp đồng v1/v1.
4. Tạo A2 trước B2, refresh và ghi tổ hợp quan sát được.
5. Tạo B2, xác nhận tổ hợp v2/v2.
6. Pin hai commit A2/B2 trong nguồn quản lý Application.
7. Tiến thêm branch main ở một repository, chứng minh cấu hình đã pin vẫn chọn cặp cũ.
8. Dựng lại bộ A1/B1 và so sánh khả năng rollback của cả cặp.
9. Ghi nhận kết quả trước khi quyết định sync tài nguyên lab.

Nếu Application thật đang auto-sync, refresh có thể kích hoạt hoạt động theo chính sách khi phát hiện diff. Không dùng Application sản xuất để tạo tổ hợp không tương thích chỉ nhằm quan sát.

Mẫu hồ sơ:

~~~text
Application and snapshot time:
Ordered sources:
Requested refs:
Resolved revisions:
Comparison context:
Operation revisions and phase:
Render tools/options:
External dependencies:
Image/artifact identities:
Compatibility checks:
Rendered artifact evidence:
Known limits:
Approved source of release configuration:
~~~

Bạn hoàn thành bài khi chỉ ra được bộ đầu vào cụ thể của một lần triển khai, phân biệt nó với tên branch đang theo dõi và chứng minh rằng quy trình promotion hoặc rollback chọn đúng một tổ hợp đã được kiểm tra.
