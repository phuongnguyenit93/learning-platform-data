# Lựa chọn phạm vi Application theo quyền sở hữu và vòng đời tài nguyên

## Mục tiêu bài học

Sau bài này, bạn có thể xác định tài nguyên nào nên thuộc cùng một Application, phân biệt bên sở hữu cấu hình với bên sử dụng tài nguyên, tách những vòng đời khác nhau và đánh giá tác động của sync, prune hoặc xóa Application.

Bài thuộc chương **Application** của module `DEVOPS_ARGO_CD`. Ranh giới Application quyết định phạm vi một thay đổi Git được đối soát và vận hành, nên cần được chọn theo trách nhiệm và vòng đời thực tế thay vì chỉ theo vị trí thư mục hoặc số lượng file YAML.

## 1. Application là một ranh giới vận hành

Một Application nối nguồn manifest với đích Kubernetes và các chính sách liên quan. Khi chọn phạm vi của nó, bạn đang chọn một tập tài nguyên để quan sát, đồng bộ, phân quyền và xử lý vòng đời cùng nhau.

Ví dụ, Application `catalog-prod-east` có thể quản lý:

```text
Deployment/catalog-api
Service/catalog-api
ConfigMap/catalog-config
Ingress/catalog-api
```

Tập này thường có cùng đội chịu trách nhiệm và cùng nhịp phát hành. Nhưng một Namespace dùng chung, database có dữ liệu lâu dài hoặc operator phục vụ nhiều nhóm có thể có quyết định quản lý khác.

Câu hỏi quan trọng là:

> Nếu Application này được cập nhật, ngừng phục vụ hoặc bị xóa, những tài nguyên nào thực sự nên thay đổi theo cùng quyết định?

Một Application không bắt buộc tương ứng với một repository, một namespace hoặc một Pod. Cũng không có quy tắc mọi microservice phải dùng chính xác cùng một cách chia Application.

## 2. Phân biệt ba loại quan hệ sở hữu

| Quan hệ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Trách nhiệm tổ chức | Đội nào được quyết định thay đổi và chịu trách nhiệm sự cố? | Đội catalog duyệt cấu hình API |
| Nguồn điều khiển cấu hình | Application/controller nào được quản lý đối tượng hoặc field? | Argo CD quản lý Deployment; HPA quản lý số replica theo thiết kế |
| Owner/dependent Kubernetes | Đối tượng nào liên hệ qua cơ chế vòng đời của Kubernetes? | ReplicaSet sở hữu các Pod được tạo |

Argo CD có cơ chế resource tracking bằng annotation hoặc label tùy cấu hình. Tracking giúp liên hệ tài nguyên với Application; nó không có nghĩa mọi workload đều có Kubernetes owner reference trỏ trực tiếp tới Application. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Đội sử dụng một tài nguyên cũng chưa chắc sở hữu tài nguyên đó. Ví dụ, nhiều dịch vụ dùng chung ingress controller nhưng không nên mỗi Application dịch vụ đều quản lý Deployment của ingress controller.

Cần xác định cả cấp đối tượng lẫn cấp field. Một ranh giới Application rõ vẫn có thể gặp xung đột nếu manifest cố giữ `replicas` cố định trong khi autoscaler cũng đang thay field đó.

## 3. Bắt đầu từ chủ sở hữu và đơn vị phát hành

Một cách lập nhóm hợp lý là tìm những tài nguyên cùng có:

- Bên chịu trách nhiệm review và vận hành.
- Nhịp phát hành hoặc quảng bá môi trường.
- Nhu cầu quyền và destination tương thích.
- Chính sách sync và khôi phục tương tự.
- Kỳ vọng bị loại bỏ cùng nhau khi kết thúc vòng đời.

| Câu hỏi thiết kế | Nếu câu trả lời khác nhau rõ rệt |
| --- | --- |
| Ai được duyệt thay đổi? | Cân nhắc tách để quyền phản ánh trách nhiệm |
| Có phát hành và rollback cùng nhau không? | Cân nhắc tách các nhịp độc lập |
| Có cùng sống/chết không? | Cân nhắc tách tài nguyên tồn tại lâu hơn |
| Có cùng cluster và phạm vi quyền không? | Cần thiết kế destination/project phù hợp |
| Một phần lỗi có nên chặn mọi phần còn lại không? | Đánh giá lại phạm vi đồng bộ |

Đây là tiêu chí ra quyết định, không phải công thức bắt buộc mỗi câu trả lời khác nhau đều phải tạo thêm Application. Tách quá nhỏ cũng tăng số quan hệ, cấu hình và thao tác cần điều phối.

## 4. Ví dụ chia phạm vi cho một sản phẩm

Giả sử hệ thống bán hàng có catalog, checkout, database và một số thành phần nền tảng:

```mermaid
flowchart TD
    PLATFORM[Đội platform] --> FOUNDATION[Application nền tảng theo cluster]
    FOUNDATION --> NS[Namespace và chính sách nền]
    FOUNDATION --> OPER[Operator, CRD hoặc dịch vụ dùng chung]
    CATALOG[Đội catalog] --> CA[Application catalog theo môi trường]
    CA --> CW[Deployment, Service, ConfigMap của catalog]
    CHECKOUT[Đội checkout] --> CH[Application checkout theo môi trường]
    CH --> CHW[Deployment, Service, ConfigMap của checkout]
    DATA[Đội hoặc trách nhiệm dữ liệu] --> DB[Phạm vi quản lý database và dữ liệu]
    CA -.->|Sử dụng| DB
    CH -.->|Sử dụng| DB
```

Sơ đồ là một phương án thiết kế minh họa, không phải yêu cầu luôn tách database thành Application riêng. Quyết định phụ thuộc vào trách nhiệm thật, controller đang quản lý dữ liệu và khả năng khôi phục.

| Nhóm | Tài nguyên tiêu biểu | Lý do cân nhắc chung phạm vi |
| --- | --- | --- |
| `catalog-dev` | Workload và cấu hình riêng của catalog dev | Một nhịp phát hành của đội catalog |
| `checkout-dev` | Workload và cấu hình riêng của checkout dev | Có thể phát hành độc lập |
| `cluster-platform` | Một số thành phần dùng chung theo cluster | Đội platform quản lý quyền và vòng đời |
| `data-services` hoặc phạm vi dữ liệu thích hợp | Khai báo database, storage theo thiết kế | Vòng đời dài hơn một lần triển khai ứng dụng |

Một thay đổi API catalog không nên vô tình mang quyền nâng cấp CRD của operator toàn cluster nếu hai việc thuộc hai quyết định khác nhau.

## 5. Tài nguyên dùng chung cần một nguồn điều khiển rõ ràng

Danh tính tài nguyên phụ thuộc cluster, group/kind, namespace khi có và name. Hai file ở hai repository khác nhau vẫn có thể mô tả cùng một đối tượng live.

Ví dụ xung đột:

```text
Application catalog-prod:
  ConfigMap shared-settings trong namespace shop-prod

Application checkout-prod:
  ConfigMap shared-settings trong namespace shop-prod
```

Nếu hai Application cùng quản lý đối tượng này, sync từ bên này có thể thay đổi cấu hình mà bên kia kỳ vọng. Nội dung hiện đang giống nhau cũng không làm vòng đời hoặc quyền sở hữu tự rõ ràng.

Những lựa chọn thiết kế:

- Đặt đối tượng dùng chung vào một phạm vi do bên sở hữu thực sự quản lý; các ứng dụng chỉ tham chiếu theo cơ chế Kubernetes phù hợp.
- Tạo các đối tượng riêng có danh tính khác nhau khi cấu hình không cần là một đối tượng chung.
- Tái sử dụng template/base để sinh tài nguyên riêng cho từng môi trường, thay vì để nhiều Application cùng sở hữu một đối tượng.

Tái sử dụng mã cấu hình và chia sẻ một tài nguyên live là hai việc khác nhau. Hai namespace khác nhau có thể chứa ConfigMap cùng tên mà vẫn là hai đối tượng độc lập.

Argo CD có tùy chọn phát hiện và làm sync thất bại khi gặp tài nguyên đã thuộc Application khác:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Tùy chọn là lớp kiểm tra hữu ích khi phù hợp thiết kế, không tự phân chia lại ownership cho bạn. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

## 6. Namespace và tài nguyên cluster scoped có phạm vi lớn hơn tên Application

### Namespace dùng chung

Nếu nhiều Application chạy trong cùng namespace, cần quyết định ai quản lý Namespace object, ResourceQuota, LimitRange hoặc chính sách chung của nó.

Một Application dịch vụ có thể triển khai vào namespace đã được platform chuẩn bị mà không cần sở hữu vòng đời Namespace object. Việc chọn `destination.namespace` cũng không đồng nghĩa Application tự quản lý mọi tài nguyên có trong namespace đó.

Nếu một Application quản lý Namespace object và Namespace bị xóa, tác động có thể vượt ngoài các đối tượng bạn nghĩ thuộc riêng Application dịch vụ. Vì vậy ranh giới xóa phải được đánh giá ở cả cấp namespace, không chỉ danh sách file workload.

### Tài nguyên cluster scoped

CRD, ClusterRole hoặc StorageClass không thuộc namespace. Đặt chúng trong source của `catalog-dev` không làm tác động tự giới hạn ở catalog dev.

Các tài nguyên này thường cần quyền và quy trình thay đổi rộng hơn một ứng dụng. Có thể tách thành phần nền tảng khi chủ sở hữu, nhịp nâng cấp hoặc phạm vi tác động khác với workload của đội.

Một Application có thể chứa tài nguyên namespaced và cluster scoped khi được phép. Tính hợp lệ kỹ thuật không tự chứng minh đó là ranh giới vận hành tốt.

## 7. Vòng đời triển khai khác vòng đời dữ liệu

Deployment thường có thể được tạo lại từ Git. Dữ liệu database hoặc storage có thể không tái tạo được chỉ bằng cùng YAML.

Ví dụ, đội muốn xóa môi trường demo nhưng giữ dữ liệu để điều tra; hoặc muốn thay ứng dụng mà không thay database. Nếu gom tất cả vào một vòng xóa duy nhất, quyết định ngừng workload có thể kéo theo quyết định dữ liệu chưa được chấp thuận.

Cần xác định riêng:

- Ai sở hữu PVC, database custom resource và cấu hình sao lưu?
- Ai được quyết định xóa dữ liệu?
- Dữ liệu cần tồn tại bao lâu sau khi Application workload ngừng?
- StorageClass/PV reclaim policy và controller dữ liệu sẽ xử lý việc xóa thế nào?
- Quy trình khôi phục đã được kiểm chứng chưa?

Kubernetes có vòng đời PVC/PV và reclaim policy riêng. Với những provisioner hỗ trợ chính sách Delete, việc giải phóng/xóa có thể dẫn tới xóa tài sản storage bên dưới; Retain có hành vi khác. Phải đọc đúng cấu hình thực tế. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Tách Application dữ liệu là một công cụ tổ chức, không thay thế backup hoặc bảo đảm dữ liệu không bị xóa. Cần phối hợp policy của Argo CD, Kubernetes và operator/storage provider.

## 8. Tách prune khỏi xóa Application

Có hai sự kiện cần phân biệt:

| Sự kiện | Câu hỏi |
| --- | --- |
| Tài nguyên biến mất khỏi manifest mong muốn | Có prune đối tượng live tương ứng không? |
| Đối tượng Application bị xóa | Có cascade xóa các tài nguyên do nó quản lý không? |

Prune được điều khiển bởi yêu cầu/chính sách sync và tùy chọn liên quan. Xóa Application còn liên quan tới cách xóa và finalizer. Application có `resources-finalizer.argocd.argoproj.io` có thể thực hiện cascading deletion của tài nguyên được quản lý. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Một ví dụ annotation trên tài nguyên cần chính sách giữ riêng:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
```

Đây là trích đoạn minh họa hai lựa chọn riêng: ngăn prune và ngăn dọn tài nguyên trong luồng xóa Application tương ứng. Chúng không bảo vệ tài nguyên khỏi mọi con đường xóa, chẳng hạn thao tác trực tiếp hoặc xóa namespace chứa nó. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Không nên dùng annotation giữ tài nguyên để che một ranh giới chưa rõ ai sở hữu. Nếu một tài nguyên bị giữ lại sau khi Application biến mất, phải biết ai tiếp tục quản lý, giám sát và xử lý nó về sau.

Với tài nguyên quan trọng, có thể thiết kế bước xác nhận trước các thao tác xóa theo khả năng của phiên bản và quy trình. Quyết định đó cần đi cùng quyền và trách nhiệm cụ thể.

## 9. AppProject giúp thực thi ranh giới quyền

AppProject nhóm Application và có thể hạn chế repository, destination, loại tài nguyên và quyền thao tác ứng dụng. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Ví dụ ranh giới:

```text
Project catalog-team:
  nguồn được tin cậy của đội catalog
  các namespace catalog ở cluster được phép
  những loại tài nguyên workload cần thiết

Project platform:
  nguồn platform
  tài nguyên cluster scoped theo nhiệm vụ
  người vận hành và review phù hợp
```

Nếu một Application vừa chứa Deployment của một đội vừa chứa cluster-wide RBAC do đội khác quản lý, khó cấp quyền đúng cho hai trách nhiệm đó. Tách Application cùng project thích hợp có thể giúp mô hình quyền dễ giải thích hơn.

Tuy nhiên, project không tạo giao dịch vòng đời cho mọi Application trong nó. Xóa một Application không có nghĩa tự động xóa tất cả Application cùng project. Cũng không được suy rằng giới hạn trên UI thay thế hoàn toàn Kubernetes RBAC của danh tính Argo CD ở đích.

## 10. Chọn kích thước Application: tránh gom quá rộng hoặc tách quá vụn

### Gom quá rộng

Một Application chứa toàn bộ nền tảng và mọi dịch vụ có thể dẫn tới:

- Diff lớn, khó xác định người cần review từng phần.
- Quyền rộng hơn nhu cầu của một đội.
- Những chính sách sync hoặc xóa khó phù hợp cho mọi tài nguyên.
- Một phần lỗi làm luồng đồng bộ chung khó quan sát.
- Quyết định phát hành và khôi phục của nhiều nhóm bị gắn vào nhau.

### Tách quá vụn

Mỗi ConfigMap, Service hoặc Deployment đều thành Application riêng có thể làm tăng:

- Số cấu hình nguồn/đích và policy phải duy trì.
- Quan hệ phụ thuộc phải điều phối.
- Số trạng thái và thao tác mà người vận hành phải theo dõi.
- Khả năng cập nhật không đồng bộ giữa những tài nguyên thực sự cần đi cùng.

Điểm bắt đầu thường hữu ích là một đơn vị workload có chủ sở hữu, môi trường, đích và vòng đời rõ. Sau đó tách thêm ở nơi có khác biệt thật về quyền hoặc vòng đời, thay vì dựa trên số file.

Nhiều tài nguyên nằm trong cùng Application cũng không tạo một giao dịch cơ sở dữ liệu “tất cả hoặc không có gì”. Sync có thể có phần đã thành công và phần thất bại; thiết kế ứng dụng vẫn phải chịu được trạng thái chuyển tiếp.

## 11. Phụ thuộc giữa Application cần được biểu diễn và vận hành

Ví dụ Application dịch vụ cần operator/CRD có trước, hoặc phải có một Secret được hệ thống bí mật cung cấp. Tách phạm vi làm ownership rõ hơn nhưng không làm dependency biến mất.

Cần quyết định:

- Điều kiện nền tảng nào phải sẵn sàng trước?
- Làm sao xác minh điều kiện đó?
- Nếu dependency bị nâng cấp hoặc tạm không sẵn sàng thì workload xử lý thế nào?
- Ai phối hợp thay đổi phá vỡ tương thích?

Sync phases và waves hỗ trợ thứ tự tài nguyên trong quá trình sync theo cấu hình. Không nên mặc định hai Application độc lập đã có một đồ thị phụ thuộc toàn hệ thống chỉ vì chúng cùng ở một repository. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

ApplicationSet giúp sinh nhiều Application theo một template, nhưng các Application vẫn có tài nguyên và vòng đối soát riêng. Multiple sources giúp kết hợp đầu vào của một Application; nó không phải cách chung để nhập mọi ứng dụng độc lập vào cùng vòng đời. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 12. ApplicationSet và Application cha mở rộng phạm vi vòng đời

Với ApplicationSet, Application được sinh có thể có owner reference tới ApplicationSet, cùng finalizer theo cấu hình. Khi kết quả generator thay đổi hoặc ApplicationSet bị xóa, vòng đời các Application con và workload có thể bị ảnh hưởng. `preserveResourcesOnDeletion` là một lựa chọn liên quan việc giữ workload, không đồng nghĩa giữ nguyên mọi đối tượng Application trong mọi cách xóa. [ApplicationSet Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Tương tự, một Application cha quản lý các manifest Application con có thể prune chúng khi nguồn cha loại bỏ khai báo và policy cho phép. Hệ quả sau đó phụ thuộc vòng đời của từng Application con.

Vì vậy phải đọc chuỗi quản lý:

```text
Nguồn quản lý cha
  → ApplicationSet hoặc Application cha
    → Application con
      → tài nguyên workload
        → tài nguyên phụ thuộc và dữ liệu
```

Không chỉ đánh giá quyền xóa một Deployment. Quyền thay đổi dữ liệu generator hoặc source của lớp cha có thể tác động tới nhiều phạm vi con cùng lúc.

## 13. Đánh giá một ranh giới bằng ma trận quyết định

Trước khi tạo hoặc tách Application, có thể lập bảng:

| Tài nguyên/nhóm | Chủ sở hữu | Nhịp thay đổi | Khi xóa workload? | Quyền cần thiết |
| --- | --- | --- | --- | --- |
| Deployment/Service catalog | Đội catalog | Theo release catalog | Thường dọn cùng dịch vụ | Namespace catalog |
| ConfigMap riêng catalog | Đội catalog | Theo cấu hình/release | Thường dọn cùng dịch vụ | Namespace catalog |
| Namespace dùng chung | Platform | Theo môi trường | Không theo một dịch vụ đơn lẻ | Tạo/xóa namespace |
| Operator/CRD dùng chung | Platform hoặc đội chuyên trách | Theo upgrade nền tảng | Không dọn theo catalog | Cluster scoped |
| PVC/database | Trách nhiệm dữ liệu được chỉ định | Theo kế hoạch dữ liệu | Theo quyết định giữ/xóa riêng | Quyền tài nguyên dữ liệu |

Đây là ví dụ để thảo luận. Khi thông tin trong một hàng khác đáng kể với phần còn lại, hãy xem có cần phạm vi riêng, policy riêng hoặc cơ chế quản lý khác không.

Một quyết định đủ rõ cần trả lời được: **ai sửa, ai duyệt, ai sync, ai được xóa và ai phục hồi**. Nếu các câu trả lời mâu thuẫn, tên thư mục đẹp chưa giải quyết được vấn đề.

## 14. Khi thay đổi ranh giới đã tồn tại

Chuyển một tài nguyên từ Application A sang B không chỉ là di chuyển file Git. Argo CD còn có tracking, lịch sử quản lý, policy prune và đối tượng live hiện có.

Một kế hoạch chuyển giao cần bao gồm:

1. Kiểm kê danh tính tài nguyên và những bên phụ thuộc.
2. Xác định nguồn/đội sở hữu sau chuyển đổi.
3. Đánh giá prune, finalizer và chính sách dữ liệu trước khi loại khỏi source cũ.
4. Lập cách ngừng quản lý ở bên cũ và tiếp nhận ở bên mới mà không tạo hai vòng đối soát xung đột.
5. Kiểm tra quyền, desired manifest và tracking sau chuyển giao.
6. Xác minh dữ liệu, dịch vụ và đường khôi phục.

Không có một thứ tự lệnh chung an toàn cho mọi migration: Namespace, CRD, PVC và Deployment có các hệ quả khác nhau. Tùy chọn phát hiện shared resource cũng có thể yêu cầu xử lý ownership trước khi Application mới nhận tài nguyên.

Trong lần tách phạm vi, giữ rõ đâu là thay đổi tổ chức quản lý và đâu là thay đổi cấu hình ứng dụng. Đổi cả tên đối tượng, namespace, image và chủ sở hữu cùng lúc làm việc đánh giá khó hơn.

## 15. Bài tập thiết kế

Một Application hiện chứa frontend, API, Namespace `shop-prod`, CRD của database operator và PVC có dữ liệu. Frontend do đội web phát hành hằng ngày; API do đội commerce phát hành riêng; operator do platform nâng cấp; dữ liệu phải giữ sau khi ngừng frontend.

Hãy đề xuất:

1. Những nhóm tài nguyên nào có cùng chủ sở hữu và vòng đời?
2. Namespace và CRD nên thuộc phạm vi nào?
3. Ai được phép quyết định giữ/xóa PVC và dữ liệu bên dưới?
4. Nếu xóa frontend Application, bạn muốn tác động tới những đối tượng nào?
5. Có dependency nào cần điều phối sau khi tách?
6. Cần xem policy gì trước khi chuyển các tài nguyên hiện có sang Application mới?

Một phương án hợp lý có thể tách web, commerce và platform, rồi thiết kế trách nhiệm dữ liệu riêng hoặc policy phù hợp. Điều cần chứng minh là quyền và vòng đời được giải thích rõ, không phải đạt một số lượng Application cố định.

Hoàn thành bài khi bạn có thể chọn phạm vi Application bằng **chủ sở hữu, quyền, nhịp phát hành và kỳ vọng xóa/giữ tài nguyên**, đồng thời chỉ ra những dependency vẫn phải quản lý. Ranh giới rõ làm diff, sync và xử lý sự cố trong GitOps dễ hiểu hơn.