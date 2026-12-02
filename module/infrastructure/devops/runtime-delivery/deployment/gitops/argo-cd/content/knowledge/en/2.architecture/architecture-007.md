# Phân biệt cluster cài Argo CD và cluster triển khai ứng dụng

## Mục tiêu bài học

Sau bài này, bạn có thể xác định nơi chạy các thành phần Argo CD và nơi chứa workload; đọc đúng destination trong Application; phân biệt kubeconfig context, tên cluster đăng ký và địa chỉ API; giải thích yêu cầu kết nối, phân quyền và tác động sự cố trong mô hình nhiều cluster.

Bài thuộc chương **Kiến trúc** của module `DEVOPS_ARGO_CD`. Hiểu rõ hai vai trò cluster giúp vận dụng GitOps đúng nơi, tránh đặt Application nhầm cluster hoặc nhầm rằng cài Argo CD ở đâu thì mọi ứng dụng đều phải chạy ở đó.

## 1. Hai vai trò có thể nằm trên cùng hoặc khác cluster

**Cluster cài Argo CD** là cluster Kubernetes chứa các thành phần của một instance Argo CD: API server, repository server, application controller và các thành phần được cài kèm theo cấu hình. Trong bài này gọi là **cluster quản lý**.

**Cluster triển khai ứng dụng** là cluster được Application chọn làm destination, nơi có các tài nguyên workload như Deployment, Service, ConfigMap hoặc Rollout. Trong bài này gọi là **cluster đích**.

| Câu hỏi | Cluster quản lý | Cluster đích |
| --- | --- | --- |
| Chứa Pod của Argo CD ở đâu? | Có, với instance đang xét | Không bắt buộc |
| Chứa Application theo cài đặt mặc định ở đâu? | Trong namespace quản lý Argo CD | Không cần chỉ vì nó là đích |
| Chứa Deployment của ứng dụng ở đâu? | Có nếu cũng được chọn làm đích | Có theo destination |
| Đóng vai trò gì? | Vận hành lớp phân phối và đối soát | Chạy và quản lý workload Kubernetes |

Một cluster có thể đồng thời giữ cả hai vai trò. Ví dụ môi trường học tập chỉ có một cluster: Argo CD ở namespace `argocd`, ứng dụng ở namespace `catalog-dev`. Trong hệ thống khác, Argo CD ở `management`, còn ứng dụng ở `prod-east` và `prod-west`.

Argo CD hỗ trợ quản lý nhiều cluster; Application xác định cluster và namespace đích. [Tổng quan Argo CD](https://argo-cd.readthedocs.io/en/stable/).

## 2. Mô hình tập trung nhìn từ tài nguyên

```mermaid
flowchart LR
    GIT[Git cấu hình] --> REPO
    USER[Người vận hành] --> UI
    subgraph M[Cluster quản lý]
        UI[Argo CD API server]
        REPO[Repo-server]
        CTRL[Application controller]
        APP[Application CR]
        UI --> APP
        APP --> CTRL
        REPO --> CTRL
    end
    subgraph E[Cluster prod-east]
        APIE[Kubernetes API]
        WE[Deployment và Service ứng dụng]
        APIE --> WE
    end
    subgraph W[Cluster prod-west]
        APIW[Kubernetes API]
        WW[Deployment và Service ứng dụng]
        APIW --> WW
    end
    CTRL -->|Quan sát và sync| APIE
    CTRL -->|Quan sát và sync| APIW
```

Đây là mô hình kết nối trực tiếp thông dụng: application controller ở cluster quản lý sử dụng Kubernetes API của các cluster đích. Các controller Kubernetes tại đích tiếp tục vận hành workload của chúng. Repo-server tạo manifest mong muốn, còn controller chịu trách nhiệm đối soát và điều phối sync. [Kiến trúc Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Trong mô hình này, cluster đích không cần cài thêm một instance Argo CD chỉ để được instance trung tâm quản lý. Tuy nhiên, nếu manifest yêu cầu API mở rộng như `Rollout`, cluster đích phải có CRD và controller tương ứng; việc đã có chúng ở cluster quản lý không tự làm API đó tồn tại ở cluster đích.

Application nằm trong cluster quản lý cũng không có nghĩa tài nguyên mà nó phân phối phải nằm cùng cluster. Đối tượng quản lý và đối tượng được quản lý có thể ở hai Kubernetes API độc lập.

## 3. Đừng nhầm bốn loại tên và địa chỉ

| Thông tin | Nó thuộc đâu? | Ví dụ |
| --- | --- | --- |
| Kubeconfig context | Cấu hình client Kubernetes trên máy hoặc môi trường đang dùng | `prod-east-admin` |
| Tên cluster trong Argo CD | Bản ghi cluster của một instance Argo CD | `prod-east` |
| Kubernetes API server URL | Điểm kết nối API của cluster | `https://k8s.prod-east.example.com` |
| Namespace | Phạm vi tài nguyên bên trong một cluster | `catalog-prod` |

Kubeconfig context liên kết thông tin cluster, user và namespace cho công cụ như `kubectl`. Một cluster có thể được truy cập qua nhiều context dùng tài khoản khác nhau. Tên context không phải thuộc tính tự động có trên mọi máy. [Tổ chức truy cập bằng kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/).

Tên cluster trong Argo CD cũng không bắt buộc trùng context. Chẳng hạn, quản trị viên dùng context `prod-east-admin` để đăng ký cluster với tên `prod-east`; Application sau đó tham chiếu bản ghi trong Argo CD hoặc server URL phù hợp.

Còn một URL khác cần tách rõ:

```text
https://argocd.platform.example.com → API/UI của Argo CD
https://k8s.prod-east.example.com   → Kubernetes API của cluster đích
```

Đăng nhập CLI vào API Argo CD không tự làm `kubectl` đổi context. Chuyển context `kubectl` cũng không tự đổi destination của Application đang được lưu trong Argo CD.

## 4. Cùng cluster: ý nghĩa của kubernetes.default.svc

Nếu triển khai vào chính cluster nơi Argo CD đang chạy, có thể dùng địa chỉ nội bộ:

```yaml
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-dev
```

Đây là địa chỉ Kubernetes API được dùng cho cluster nội bộ của instance Argo CD. Nó không phải ký hiệu “cluster hiện đang được chọn trên laptop”. Hướng dẫn khởi đầu của Argo CD dùng địa chỉ này khi triển khai trong cùng cluster. [Đăng ký cluster và triển khai nội bộ](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Ví dụ Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: catalog-team
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

Ví dụ giả định repository thật thay cho URL mẫu, AppProject `catalog-team` đã cho phép nguồn/đích, namespace đích tồn tại và quyền cần thiết đã được cấu hình.

Có hai namespace với hai vai trò:

- `metadata.namespace: argocd` là nơi đặt đối tượng Application của ví dụ.
- `destination.namespace: catalog-dev` là namespace đích cho workload.

Destination namespace cung cấp namespace cho tài nguyên có namespace khi manifest chưa khai báo riêng. Nó không biến tài nguyên cluster scoped thành tài nguyên namespace hoặc tự ghi đè mọi namespace đã được chỉ định trong manifest. [Tham chiếu Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Cài Argo CD trong namespace `argocd` cũng không có nghĩa mọi ứng dụng nên được đặt vào namespace đó. Nơi chạy lớp quản lý và nơi chạy workload cần được chọn theo quyền và tổ chức vận hành.

## 5. Khác cluster: Application cần destination đã được đăng ký

Để instance Argo CD trung tâm quản lý một cluster ngoài, cần có thông tin kết nối và cơ chế xác thực phù hợp. Argo CD lưu cấu hình cluster dưới dạng Kubernetes Secret trong namespace quản lý, bao gồm danh tính, server và cấu hình truy cập theo phương thức sử dụng. [Cấu hình cluster theo khai báo](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Khi bản ghi `prod-east` đã được đăng ký đúng, destination có thể tham chiếu theo tên:

```yaml
destination:
  name: prod-east
  namespace: catalog-prod
```

Hoặc tham chiếu theo server URL tương ứng:

```yaml
destination:
  server: https://k8s.prod-east.example.com
  namespace: catalog-prod
```

Đây là hai cách khai báo thay thế. Không đặt cả `name` và `server` cho cùng một destination. Tên được dùng phải là tên trong instance Argo CD, không mặc định là tên context trên máy bạn. [Destination trong Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ phần khác biệt so với Application dev:

```yaml
metadata:
  name: catalog-prod-east
  namespace: argocd
spec:
  project: catalog-team
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/prod
  destination:
    name: prod-east
    namespace: catalog-prod
  syncPolicy: {}
```

Đây là trích đoạn để nhìn quan hệ nguồn/đích, chưa phải một tài nguyên hoàn chỉnh có `apiVersion` và `kind`. Application vẫn được lưu ở cluster quản lý; Deployment của `catalog-prod-east` sẽ được tạo ở cluster `prod-east` khi sync thành công.

Đăng ký cluster không tự sao chép ứng dụng hoặc tự tạo Application cho mọi repository. ApplicationSet dùng Cluster generator có thể tự sinh Application từ danh sách cluster nếu được cấu hình; đó là một lớp tự động hóa riêng.

## 6. Đăng ký cluster là thiết lập quyền truy cập

Hai lệnh quan sát thường dùng trước khi thiết kế kết nối:

```bash
kubectl config get-contexts
argocd cluster list
```

Lệnh đầu cho biết context mà client Kubernetes đang có; lệnh sau cho biết các cluster instance Argo CD hiện tại biết tới. Hai danh sách phục vụ hai hệ thống cấu hình khác nhau.

Một cách đăng ký bằng CLI có dạng:

```bash
argocd cluster add prod-east-admin --name prod-east
```

Đây là ví dụ thao tác cấu hình, không phải lệnh chỉ đọc. Theo quy trình mặc định được tài liệu khởi đầu mô tả, lệnh có thể tạo ServiceAccount `argocd-manager` và binding với quyền quản trị ở cluster được context chọn. Cần thiết kế quyền trước khi dùng cho hệ thống thực tế. [Hành vi cluster add](https://argo-cd.readthedocs.io/en/stable/getting_started/), [tham chiếu lệnh](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Có thể dùng cấu hình theo khai báo hoặc phương thức xác thực tích hợp nền tảng thay cho cùng một mẫu token ở mọi nơi. Bất kể cách làm, cần xác định:

- Argo CD sẽ kết nối tới API endpoint nào từ môi trường của nó?
- Danh tính nào được dùng ở cluster đích?
- Danh tính đó được đọc và thay đổi những tài nguyên nào?
- Credential hoặc trust được quản lý, luân chuyển và thu hồi thế nào?

Quyền quản trị dùng lúc đăng ký và quyền chạy lâu dài cần được xem xét theo mô hình vận hành. Không nên suy rằng Argo CD phải có toàn quyền ghi trên mọi cluster chỉ vì công cụ có thể hỗ trợ nhiều cluster.

## 7. Kết nối mạng có nhiều đường độc lập

| Luồng kết nối | Mục đích | Nếu lỗi thì có thể ảnh hưởng |
| --- | --- | --- |
| Người dùng → Argo CD API | UI/CLI, thao tác quản lý | Người dùng không đăng nhập hoặc gọi thao tác được |
| Repo-server → Git/chart/dependency | Lấy nguồn, sinh manifest | Không tạo được trạng thái mong muốn |
| Controller → Kubernetes API đích | Quan sát và sync | Không đọc hoặc thay đổi tài nguyên đích được |
| Kubelet ở đích → container registry | Tải image chạy Pod | Manifest áp dụng được nhưng Pod không tải image |
| Workload → hệ thống phụ thuộc | Chức năng của ứng dụng | Ứng dụng có thể chạy nhưng phục vụ lỗi |

Kết nối thành công từ laptop tới API `prod-east` không chứng minh Pod controller ở cluster quản lý cũng tới được API đó. Một endpoint private, địa chỉ loopback trong kubeconfig hoặc đường VPN chỉ tồn tại trên máy người dùng có thể tạo ra khác biệt này.

Tương tự, quyền pull image của workload không được thay thế bằng credential đọc Git của Argo CD. Hai loại credential thuộc hai luồng sử dụng khác nhau.

Mô hình GitOps thường được gọi là pull vì agent lấy trạng thái mong muốn từ nguồn. Trong topology trung tâm này, controller vẫn phải chủ động kết nối tới Kubernetes API của các cluster đích để đối soát và đồng bộ. Cần nhìn cả chiều lấy cấu hình lẫn chiều quản lý API khi thiết kế firewall và mạng.

## 8. Các lớp phân quyền cần cùng cho phép

Để một người triển khai được workload, nhiều điều kiện phải đồng thời phù hợp:

1. Người đó hoặc automation có quyền thực hiện thao tác qua Argo CD.
2. AppProject cho phép nguồn, destination và loại tài nguyên tương ứng.
3. Cấu hình cluster cho phép phạm vi được quản lý.
4. Danh tính mà Argo CD dùng được Kubernetes RBAC tại đích cho phép.
5. Các cơ chế kiểm soát khác ở API đích chấp nhận tài nguyên.

AppProject có thể giới hạn cluster/namespace và loại tài nguyên. Đây là chính sách trong Argo CD; nó không tự tạo RoleBinding ở cluster ngoài. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Ví dụ, AppProject cho phép `catalog-prod` ở `prod-east` nhưng ServiceAccount của Argo CD không được tạo ConfigMap tại đó. Application vẫn có thể gặp lỗi quyền khi sync. Ngược lại, credential cluster có quyền rộng nhưng AppProject không cho destination thì thao tác qua Application vẫn bị giới hạn bởi project.

Cluster quản lý giữ thông tin có thể cho phép truy cập cluster đích, nên quyền truy cập namespace cấu hình và credential của Argo CD có ý nghĩa đối với toàn bộ phạm vi được quản lý. [External Cluster Credentials và Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/).

## 9. Lựa chọn topology theo ranh giới vận hành

| Topology | Điểm thuận lợi | Điều cần thiết kế |
| --- | --- | --- |
| Argo CD và workload cùng cluster | Đơn giản cho môi trường nhỏ, ít đường kết nối ngoài | Tài nguyên và quyền của lớp quản lý cùng môi trường ứng dụng |
| Một Argo CD quản lý nhiều cluster | Tập trung quan sát và cấu hình CD | Kết nối tới nhiều API, phạm vi quyền và ảnh hưởng sự cố trung tâm |
| Mỗi cluster hoặc nhóm cluster có instance riêng | Tách phạm vi quản lý và quyền theo môi trường | Quản lý nhiều instance, cấu hình chung và quy trình cập nhật |
| Kết hợp theo vùng hoặc mức tin cậy | Linh hoạt theo nhóm vận hành và mạng | Xác định rõ instance nào sở hữu từng Application/tài nguyên |

Bảng là phân tích thiết kế, không phải một yêu cầu phải tách riêng cluster cho mọi trường hợp. Cần cân nhắc số cluster, yêu cầu mạng, quyền, khối lượng Application và khả năng khôi phục.

Nếu hai instance cùng được cấp quyền quản lý một tài nguyên, phải xác định rõ quyền sở hữu để tránh chúng ghi đè nhau. Cùng trỏ một Git repository không tự làm các instance phối hợp an toàn.

Tách cluster quản lý khỏi production giúp tách một số ranh giới vận hành, nhưng không tự tạo tính sẵn sàng cao cho Argo CD. Pod, storage, phụ thuộc, mạng và quy trình khôi phục của lớp quản lý vẫn cần được thiết kế riêng.

## 10. Điều gì xảy ra khi một phía gặp sự cố?

### Cluster quản lý hoặc Argo CD gặp sự cố

Workload đã triển khai ở cluster đích tiếp tục do Kubernetes ở đó quản lý. Nếu các controller của Argo CD ngừng hoạt động, các thay đổi cần chúng thực hiện sẽ không được đối soát hoặc sync trong thời gian đó. Việc UI không truy cập được cũng cần phân biệt với việc toàn bộ controller đã ngừng.

Ví dụ: production vẫn phục vụ bình thường nhưng không nhận bản phát hành mới vì Argo CD trung tâm không hoạt động. Khi khôi phục, phải kiểm tra lại nguồn và policy trước khi các vòng tự động tiếp tục xử lý những thay đổi đang chờ.

### Cluster đích không truy cập được

Argo CD có thể vẫn hoạt động và đọc Git, nhưng không thể quan sát hoặc sync đúng tới cluster đích đó. Những cluster đích khác có kết nối độc lập không nhất thiết chịu cùng lỗi. Trạng thái cũ trong UI không nên được dùng làm bằng chứng rằng tài nguyên hiện tại vẫn như lần quan sát trước.

### Git hoặc nguồn render không truy cập được

Hai cluster có thể đều đang khỏe nhưng việc lấy trạng thái mong muốn mới bị cản trở. Cần tách tình trạng nguồn cấu hình khỏi tình trạng API cluster và sức khỏe ứng dụng.

Khôi phục Argo CD bao gồm cấu hình và dữ liệu quản lý thích hợp; sao lưu dữ liệu ứng dụng ở cluster đích là một trách nhiệm khác. Git không tự chứa mọi credential hoặc mọi dữ liệu runtime. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 11. Kiểm chứng ứng dụng đang được quản lý ở đâu

Giả sử các context minh họa là `management-admin` và `prod-east-admin`. Có thể lần theo hai phía bằng các lệnh chỉ đọc:

```bash
# Kiểm tra Application trong cluster quản lý
kubectl --context management-admin -n argocd get application catalog-prod-east -o yaml

# Xem thông tin mà Argo CD đang sử dụng
argocd app get catalog-prod-east
argocd cluster list

# Kiểm tra workload ở cluster đích
kubectl --context prod-east-admin -n catalog-prod get deployment catalog-api
kubectl --context prod-east-admin -n catalog-prod get pods,services
```

Các tên là ví dụ; cần chọn context thật. Khi đọc Application, tập trung vào `metadata.namespace`, `spec.destination` và source/revision. Khi đọc workload, kiểm tra đúng context và namespace đích.

| Hiện tượng | Cách suy luận hữu ích |
| --- | --- |
| Không thấy Application ở prod-east | Có thể bình thường vì Application nằm ở cluster quản lý |
| Không thấy Deployment trong namespace argocd | Kiểm tra destination, không suy ra workload chưa được triển khai |
| Dùng tên context làm destination.name rồi lỗi | Đối chiếu tên cluster đã đăng ký trong Argo CD |
| Đổi kubectl context nhưng Application vẫn triển khai chỗ cũ | Destination lưu trong Application chưa thay đổi |
| Sync tới external cluster bị timeout | Kiểm tra đường mạng từ Argo CD tới API đích |
| Pod báo ImagePullBackOff sau sync | Kiểm tra image/registry từ cluster đích |

Gỡ bản ghi cluster khỏi Argo CD không đồng nghĩa hủy cluster Kubernetes. Việc thay đổi đăng ký còn có thể tác động tới ApplicationSet dùng danh sách cluster, nên cần xét vòng đời Application và workload khi thiết kế quy trình thêm/bớt cluster. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

## 12. Bài tập phân tích topology

Một instance Argo CD chạy ở cluster `management`, namespace `argocd`. Application `catalog-prod-east` có destination là `prod-east`, namespace `catalog-prod`. Máy người vận hành đang chọn context `prod-west-admin`.

1. Application CR trong mô hình bài học nằm ở cluster nào?
2. Deployment của ứng dụng dự kiến nằm ở đâu?
3. Context hiện tại trên máy có tự làm Application chuyển sang prod-west không?
4. Ai cần kết nối được tới API prod-east để Argo CD đối soát?
5. Nếu management bị gián đoạn, các Pod catalog đã chạy có tự bị xóa không?
6. Nếu đổi destination thành `https://kubernetes.default.svc`, đích triển khai của instance này sẽ là phía nào?

Gợi ý: Application ở management; workload ở prod-east/catalog-prod; context client và destination là cấu hình riêng; controller cần đường truy cập và quyền phù hợp; mất lớp CD không tự xóa workload; địa chỉ nội bộ chỉ về cluster nơi instance Argo CD đang chạy trong mô hình này.

Khi đọc bất kỳ thiết kế Argo CD nào, hãy xác định rõ **instance chạy ở đâu, Application được lưu ở đâu, destination là cluster nào và danh tính nào được dùng để truy cập đích**. Bốn thông tin này giúp liên kết kiến trúc, mạng và quyền với hành vi triển khai thực tế.