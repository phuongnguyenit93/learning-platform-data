# Điều kiện ổn định tính năng, feature gate và ảnh hưởng khi dùng API thử nghiệm

> **Chương: API và đối tượng.** Trong mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, mục tiêu là hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Bài này giúp đánh giá độ ổn định của tính năng/API trước khi đưa manifest và quy trình vận hành vào cluster.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các mức **Alpha, Beta, Stable/GA** và ý nghĩa của chúng đối với rủi ro vận hành.
2. Phân biệt **mức trưởng thành của tính năng**, **phiên bản API** (`v1alpha1`, `v1beta1`, `v1`) và **feature gate**.
3. Xác định vì sao cùng một manifest có thể hợp lệ ở cluster này nhưng không được hỗ trợ ở cluster khác.
4. Kiểm tra API đang được phục vụ, tìm schema tương ứng và xác minh trạng thái feature gate theo loại cluster.
5. Lập kế hoạch thử nghiệm, theo dõi deprecation, nâng cấp/di chuyển API và khôi phục khi thay đổi tính năng ảnh hưởng workload.

## 1. “Kubernetes hỗ trợ” có nhiều ý nghĩa khác nhau

Kubernetes phát triển liên tục. Một cơ chế scheduling, networking hoặc autoscaling có thể mới được giới thiệu nhưng chưa đủ trải nghiệm triển khai thực tế để đảm bảo hành vi ổn định trong nhiều phiên bản. Để tránh nhầm lẫn, hãy tách ba câu hỏi:

- **Tính năng đã trưởng thành đến đâu?** Alpha, Beta hay Stable/GA thể hiện mức cam kết, kỳ vọng về kiểm thử, hỗ trợ và tương thích.
- **API phiên bản nào đang được phục vụ (*served*)?** `apiVersion` trong manifest lựa chọn group/version và schema để API server đọc hoặc ghi tài nguyên.
- **Cơ chế cần thiết đã được bật chưa?** Một số tính năng bị kiểm soát bởi **feature gate** tại một hay nhiều thành phần Kubernetes; một số API còn được bật/tắt bằng cấu hình phục vụ API riêng.

Ba câu hỏi này có liên quan nhưng **không đồng nhất**. Chẳng hạn, một tính năng Beta có thể được bật mặc định theo một bản phát hành, nhưng không đồng nghĩa mọi cluster managed đều cho phép cấu hình nó; một loại tài nguyên có `apiVersion: v1` không có nghĩa mọi hành vi mới bổ sung vào tài nguyên ấy đều đã GA.

```mermaid
flowchart TD
    A["Muốn sử dụng một cơ chế Kubernetes"] --> B{"Bản Kubernetes có triển khai tính năng?"}
    B -->|Không| X["Chọn phương án tương thích hoặc nâng cấp có kế hoạch"]
    B -->|Có| C{"API group/version được phục vụ?"}
    C -->|Không| X
    C -->|Có| D{"Có feature gate hay điều kiện nền tảng?"}
    D -->|Có| E["Kiểm tra gate, thành phần liên quan, provider và cấu hình"]
    D -->|Không| F["Kiểm tra schema, RBAC, admission, môi trường"]
    E --> F
    F --> G["Thử nghiệm chức năng và tình huống lỗi"]
    G --> H["Mới quyết định phạm vi triển khai"]
```

**Ví dụ trực quan:** API server có thể chấp nhận một trường `spec` trong manifest, nhưng một controller chưa hỗ trợ hoặc một gate cần thiết bị tắt có thể khiến hành vi mong muốn không xảy ra. Ngược lại, lỗi `no matches for kind ... in version ...` thường xảy ra **trước** giai đoạn controller xử lý: API group/version hoặc `kind` chưa được cung cấp trong cluster.

## 2. Các giai đoạn trưởng thành của tính năng: Alpha, Beta, Stable/GA

| Giai đoạn | Mục đích và kỳ vọng | Mặc định thường gặp | Rủi ro và cách dùng |
|---|---|---|---|
| **Alpha** | Cơ chế ở giai đoạn thử nghiệm; giao diện, hành vi và dữ liệu có thể thay đổi hoặc bị loại bỏ giữa các phiên bản. | Feature gate Alpha **thường tắt mặc định** nếu có gate. | Chỉ nên đánh giá trong môi trường lab/canary được kiểm soát; không dựa vào hợp đồng tương thích dài hạn. |
| **Beta** | Tính năng đã qua thử nghiệm rộng hơn, hướng đến sử dụng thực tế và tiếp tục nhận phản hồi; vẫn có thể còn giới hạn. | Feature gate Beta **thường bật mặc định** nếu có gate, nhưng phải kiểm tra theo từng phiên bản. | Có thể cân nhắc triển khai với kế hoạch kiểm thử, giám sát, rollback và xem kỹ các thay đổi của bản phát hành. |
| **Stable / GA** | Tính năng được công bố ổn định, có cam kết tương thích và hỗ trợ theo chính sách dự án. | Tính năng thường sẵn dùng; feature gate tương ứng có thể còn tồn tại trong giai đoạn chuyển tiếp hoặc đã bị loại khỏi danh sách gate. | Phù hợp làm nền tảng lâu dài hơn, nhưng vẫn phải xác minh phiên bản, phụ thuộc hạ tầng và API lifecycle. |

**Lưu ý quan trọng:** “Alpha tắt, Beta bật” là quy ước **phổ biến**, không phải định luật cho mọi tính năng hoặc mọi bản Kubernetes. Giá trị mặc định có thể đổi khi tính năng tiến qua các giai đoạn; một số gate có điều kiện riêng và có thể bị khóa ở trạng thái nhất định. Bảng feature gate chính thức **theo đúng phiên bản** và tài liệu nhà cung cấp là nguồn quyết định.

### Trưởng thành không tương đương “không có lỗi”

GA thể hiện mức cam kết hỗ trợ/tương thích cao hơn, **không** bảo đảm workload luôn sẵn sàng, không gây downtime hoặc đáp ứng được yêu cầu bảo mật của mọi hệ thống. Ngay cả với API GA, vẫn có thể gặp lỗi cấu hình, sai RBAC, thiếu quyền admission, không đủ tài nguyên scheduler, lỗi CSI/CNI hoặc thay đổi hành vi có chủ đích theo chính sách deprecation.

Các tính năng thường trải qua quá trình đề xuất/đánh giá và kiểm thử theo các đợt phát hành Kubernetes (có thể tham khảo tài liệu đề xuất cải tiến *KEP* của từng tính năng). Không nên chỉ nhìn tên trường mà kết luận tính năng đã GA.

## 3. Phiên bản API khác với trạng thái của feature gate

### 3.1 Đọc `apiVersion` như thế nào?

Trong manifest, `apiVersion` chỉ **group/version** của API, còn `kind` là loại đối tượng. Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  # Phần selector và template được lược bỏ để tập trung vào apiVersion.
```

`apps/v1` là **API ổn định** cho loại Deployment được dùng ở đây. Nó **không** cho biết phiên bản cluster, không phải tag image của ứng dụng và cũng không tự nói tính năng mới nào của Deployment đã được bật.

Hậu tố phiên bản API thường có ý nghĩa sau:

| Ký hiệu | Cách hiểu thường gặp | Ví dụ dạng group/version |
|---|---|---|
| `v1alpha1`, `v1alpha2` | API Alpha: schema/hành vi có thể thay đổi không tương thích, kể cả giữa hai bản alpha. | `features.example.io/v1alpha1` *(giả định, không phải API cài sẵn)*. |
| `v1beta1`, `v1beta2` | API Beta: độ tin cậy và kỳ vọng tương thích cao hơn Alpha, nhưng vẫn cần theo dõi các chính sách chuyển phiên bản. | `features.example.io/v1beta1` *(giả định)*. |
| `v1`, `v2` | Các phiên bản API GA trong group tương ứng, ví dụ `apps/v1`, `autoscaling/v2`. | `apps/v1`, `networking.k8s.io/v1`. |

`v2` **không** có nghĩa Beta, và `v1beta1` **không** có nghĩa bản Kubernetes 1.x đang chạy. Các số và hậu tố thuộc phiên bản **API cụ thể**; `v1` của group này khác `v1` của group khác. API lõi có thể chỉ ghi `v1` mà không có tiền tố group.

### 3.2 Tính năng Alpha/Beta có bắt buộc dùng API `v1alpha1`/`v1beta1` không?

**Không.** Một tính năng mới có thể được bổ sung thành một trường hoặc một hành vi trong tài nguyên đã dùng API GA. Ngược lại, một CRD do bên thứ ba định nghĩa có thể công bố phiên bản `v1beta1` bất kể Kubernetes đang triển khai các feature gate nào. Cần đánh giá **độc lập** tuổi đời của tính năng, trạng thái API và cam kết của nhà phát triển CRD/controller.

Ví dụ dưới chỉ minh họa cú pháp của một **custom resource giả định**. Nó **không có thật** trên cluster Kubernetes thông thường và không được đem `apply` trừ khi đã cài đúng CRD:

```yaml
apiVersion: tasks.example.io/v1alpha1
kind: BatchPlan
metadata:
  name: sample-plan
spec:
  executionMode: experimental
```

Ở đây, group `tasks.example.io`, phiên bản `v1alpha1` và `kind: BatchPlan` do người viết CRD quy định. Sự hiện diện của `v1alpha1` không ngầm kích hoạt feature gate nào trong Kubernetes lõi.

### 3.3 API *served* và phiên bản lưu trữ (*storage*)

API server có thể phục vụ **nhiều phiên bản của cùng một tài nguyên** trong giai đoạn chuyển đổi. Client gửi/nhận dữ liệu ở phiên bản được yêu cầu; hệ thống có thể cần chuyển đổi giữa phiên bản truy cập và phiên bản lưu dữ liệu.

- **Served version:** phiên bản mà client có thể gọi và ghi trong `apiVersion`.
- **Storage version:** phiên bản dùng để lưu đối tượng phía sau API server. Với CRD, các phiên bản được khai báo bằng `spec.versions` và đánh dấu `served`/`storage`; CRD có thể cần conversion webhook khi schema khác nhau đáng kể.
- **Manifest còn dùng phiên bản đã bị gỡ:** API server có thể từ chối manifest cũ dù đối tượng đang lưu trong cluster được hệ thống chuyển đổi và phục vụ ở phiên bản mới. Vì vậy cần quản lý **cả client/manifests và dữ liệu đã lưu**.

Không tự suy đoán rằng đổi chuỗi `apiVersion` là đủ: trường dữ liệu, giá trị mặc định, yêu cầu validation hoặc ngữ nghĩa có thể khác giữa hai phiên bản.

## 4. Feature gate là gì, hoạt động ở đâu?

**Feature gate** là cơ chế cho phép bật/tắt một phần chức năng do dự án Kubernetes định nghĩa khi chức năng đó còn trong quá trình triển khai hoặc chuyển giao. Một gate thường có **tên**, **giá trị mặc định** và **giai đoạn phát triển theo phiên bản Kubernetes**. Ví dụ về mặt cú pháp cấu hình:

```text
--feature-gates=TenGate=true
--feature-gates=GateA=true,GateB=false
```

> `TenGate`, `GateA`, `GateB` ở đây là **tên giả lập để minh họa định dạng**; không phải tên gate hợp lệ để sao chép và chạy. Gate thực tế, thành phần hỗ trợ, giá trị mặc định và quyền đổi giá trị phải lấy từ tài liệu của **đúng phiên bản**.

### 4.1 Bật gate không giống bật API group/version

Có ít nhất hai loại điều kiện cấu hình phải phân biệt:

1. **Feature gate:** điều khiển một khả năng/nhánh thực thi trong thành phần như API server, controller manager, scheduler, kubelet hoặc kube-proxy tùy tính năng.
2. **Cấu hình phục vụ API (API enablement):** quyết định group/version của API có được phục vụ hay không, ví dụ thông qua cơ chế `--runtime-config` trên API server khi phù hợp; với CRD, group/version do CRD và `served: true` quyết định.

Một API thử nghiệm được phục vụ chưa chắc feature liên quan đã sẵn sàng end-to-end; bật một feature gate cũng không tự sinh ra một CRD còn thiếu. Tính năng có thể yêu cầu thêm admission plugin, controller, RBAC, CSI/CNI, kernel hoặc provider integration.

### 4.2 Gate có thể nằm trên nhiều thành phần

Ví dụ một tính năng liên quan scheduling có thể cần thành phần scheduler hiểu một hành vi mới, còn API server phải chấp nhận trường cấu hình tương ứng. Tương tự, tính năng chạy container có thể phụ thuộc hỗ trợ của kubelet trên node **và** API server. Bật gate ở **một** thành phần không bảo đảm các thành phần khác đã hoạt động đồng nhất.

| Nơi cấu hình/kiểm tra | Ý nghĩa cần lưu ý |
|---|---|
| `kube-apiserver` | Có thể kiểm soát khả năng API nhận biết/cho phép một số trường hoặc cơ chế. |
| `kube-controller-manager` | Có thể kiểm soát một số vòng đối soát hoặc xử lý của controller. |
| `kube-scheduler` | Có thể kiểm soát logic xếp lịch cụ thể. |
| `kubelet` trên từng node | Có thể kiểm soát hành vi ở node, cần tránh cấu hình không đồng nhất khi tính năng phụ thuộc kubelet. |
| Add-on/driver/controller bên ngoài | Có thể có cơ chế bật tính năng **riêng**, không nhất thiết cùng hệ thống feature gate của Kubernetes lõi. |

Tên gate giống nhau không có nghĩa phải cấu hình ở **mọi** component: chỉ cấu hình nơi tài liệu tính năng yêu cầu. Ở self-managed, việc sửa cờ khởi động có thể đòi hỏi thay manifest/static Pod và làm thành phần khởi động lại; ở managed Kubernetes, người dùng thường **không có quyền** chỉnh trực tiếp cờ của control plane.

### 4.3 Điều gì xảy ra khi gate chuyển sang GA?

Một tính năng được công bố GA có thể tiếp tục được điều khiển bởi gate trong một khoảng thời gian, được khóa mặc định hoặc có gate bị **loại bỏ** ở những bản sau. Vì vậy:

- Không giả định gate luôn tồn tại mãi và có thể đặt `GateName=false` trên mọi phiên bản.
- Một lệnh khởi động chứa tên gate **đã bị loại bỏ** có thể gây lỗi cấu hình hoặc không được chấp nhận; cần xem release notes và danh sách gate của phiên bản đích.
- Khi nâng cấp, phải đối chiếu **các giá trị mặc định thay đổi**, gate bị xóa/khóa và điều kiện tương thích giữa thành phần/nodes.

## 5. Điều kiện để dùng một API thử nghiệm một cách có kiểm soát

Để một ứng dụng dùng được API/feature thử nghiệm, thường phải thỏa **nhiều lớp điều kiện**, không chỉ `kubectl apply` không báo lỗi:

| Lớp điều kiện | Câu hỏi kiểm chứng | Rủi ro nếu bỏ qua |
|---|---|---|
| **Phiên bản cluster** | Bản Kubernetes hiện tại và bản nâng cấp dự kiến có hỗ trợ cơ chế này không? | API hoặc trường biến mất/đổi nghĩa sau nâng cấp. |
| **API discovery** | Group/version và `kind` thực sự được phục vụ hay chưa? | Lỗi `no matches for kind ... in version ...`. |
| **Feature gate** | Gate cần thiết có bật trên đúng các component không? Giá trị mặc định phiên bản này là gì? | Trường bị từ chối, bỏ qua theo cơ chế liên quan hoặc workload không đạt hành vi mong muốn. |
| **Validation và admission** | Schema, webhook, chính sách tổ chức, quota và RBAC có chấp nhận object không? | Request bị từ chối hoặc bị biến đổi. |
| **Bộ điều khiển thực thi** | Controller, scheduler, kubelet hoặc add-on đã triển khai chức năng chưa? | Object có thể được lưu nhưng không được thực thi như kỳ vọng. |
| **Hạ tầng & dữ liệu** | CNI/CSI, node kernel, cloud provider, storage/backup có đáp ứng điều kiện không? | Lỗi runtime, kẹt Pod hoặc mất tính khả dụng/dữ liệu. |
| **Vận hành** | Có giám sát, quy trình rollback, bản sao lưu và quyền kiểm thử hay không? | Phát hiện lỗi muộn, khó quay về cấu hình an toàn. |

Đối với Alpha, mỗi lớp điều kiện cần được xác nhận kỹ hơn vì hành vi triển khai và API có thể thay đổi nhanh. Với Beta, cần xem **hạn chế còn được công bố**, mức hỗ trợ của môi trường và lộ trình GA. Với GA, vẫn cần xem giới hạn thực tế như topology đa AZ, storage, network và chính sách bảo mật.

## 6. Ảnh hưởng thực tế khi chọn API thử nghiệm

### 6.1 Rủi ro tương thích sau nâng cấp

Tình huống: nhóm ứng dụng viết manifest cho `v1alpha1` của một custom resource hoặc API thử nghiệm. Ở bản hiện tại, cấu hình được chấp nhận và controller đã chạy. Sau khi nâng cấp:

- Phiên bản API cũ có thể **không còn được phục vụ**, khiến `kubectl apply`, pipeline CI/CD hoặc công cụ GitOps không thể đọc/ghi các manifest cũ.
- Trường trong `spec` có thể đổi tên, cấu trúc hoặc ý nghĩa; bộ chuyển đổi phiên bản (nếu có) cần được kiểm thử.
- Gate có thể đổi mặc định, bị khóa, đổi giai đoạn hoặc bị loại khỏi bản mới.
- Client, operator, webhook và automation dùng API cũ có thể hỏng dù các Pod đang chạy vẫn chưa bị thay đổi ngay.

Do đó phải quét **tất cả nơi sử dụng API**: Git manifests, Helm/Kustomize, Terraform/provider, operator, webhook, script, client SDK và pipeline. Không chỉ kiểm tra các object đang hiển thị trong cluster.

### 6.2 Deprecation khác với removal

**Deprecated** nghĩa là API/tính năng đã có kế hoạch ngừng sử dụng và cần chuyển sang phương án mới, nhưng có thể vẫn đang được phục vụ trong phiên bản hiện tại. **Removed** nghĩa là phiên bản API không còn được phục vụ trong bản được nhắc tới; một yêu cầu mới sử dụng phiên bản đó sẽ thất bại.

```mermaid
flowchart LR
    A["API được giới thiệu"] --> B["API hoạt động và có phiên bản thay thế"]
    B --> C["API cũ bị deprecate\nCảnh báo và thời gian di chuyển"]
    C --> D["Bản Kubernetes sau loại bỏ API cũ"]
    D --> E["Manifest/client cũ không dùng được\nCần phiên bản được phục vụ"]
```

Chính sách tương thích và thời hạn giữ lại phiên bản API **khác nhau theo mức Alpha/Beta/GA**, và phải kiểm tra tài liệu API deprecation của Kubernetes. Các phiên bản Alpha nói chung không có cam kết tương thích như API GA; một số phiên bản thử nghiệm có thể bị loại bỏ mà không có đường nâng cấp tự động. Với API ổn định, dự án tuân theo các nguyên tắc tương thích/deprecation chặt chẽ hơn, nhưng “GA” không có nghĩa mọi group/version cũ được phục vụ vĩnh viễn.

### 6.3 Rủi ro dữ liệu và khôi phục

Khi thử một cơ chế storage, controller hoặc custom resource, thay đổi API có thể ảnh hưởng đến **dữ liệu đã lưu**, các finalizer, version chuyển đổi hoặc quá trình thu hồi tài nguyên. Một lệnh rollback deployment ứng dụng **không nhất thiết** khôi phục schema, trạng thái etcd, volume hay dữ liệu bên ngoài. Nếu áp dụng CRD có nhiều version, cần làm rõ storage version, khả năng chuyển đổi và tình trạng của conversion webhook trước khi nâng cấp.

Một bản snapshot etcd cũng không thay thế backup **dữ liệu ứng dụng** nằm trong PersistentVolume hoặc hệ thống database bên ngoài; phạm vi sao lưu phải khớp với RPO/RTO của dịch vụ.

### 6.4 Rủi ro phối hợp nhiều nhóm và managed Kubernetes

- Một cluster dùng chung có thể chứa workload của nhiều nhóm; bật gate ở mức control plane/node có thể ảnh hưởng ngoài ứng dụng thử nghiệm.
- Nhà cung cấp managed có thể áp dụng lịch nâng cấp, chính sách feature gate, giới hạn API hoặc add-on khác môi trường self-managed; không nên cho rằng quyền cấu hình giống nhau.
- CRD/operator của bên thứ ba có **lịch phát hành và chính sách tương thích riêng**. Một phiên bản `v1` của CRD không chứng minh bộ operator hỗ trợ mọi bản Kubernetes hoặc mọi hành vi của ứng dụng.
- Dùng API thử nghiệm trong RBAC, admission hoặc networking cần đánh giá khả năng từ chối/cho phép sai vì lỗi cấu hình có thể làm gián đoạn triển khai trên cả namespace.

## 7. Kiểm tra API và dấu hiệu feature gate bằng `kubectl`

Các lệnh dưới đây dùng để **đọc trạng thái**; chúng không bật tính năng và không sửa cluster. Hãy kiểm tra context trước:

```bash
kubectl config current-context
kubectl version
kubectl api-versions
kubectl api-resources
kubectl api-resources --api-group=apps -o wide
kubectl get --raw='/apis'
kubectl get --raw='/apis/apps/v1'
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec.strategy --api-version=apps/v1
```

| Cách kiểm tra | Có thể kết luận | **Không** thể kết luận |
|---|---|---|
| `kubectl version` | Phiên bản client và server được trả về, làm cơ sở tra feature gates theo release. | Gate cụ thể đang bật. |
| `kubectl api-versions` | Group/version được API server công bố đang phục vụ. | Hành vi end-to-end của feature, controller đã hoạt động hoặc gate đã bật. |
| `kubectl api-resources -o wide` | Tài nguyên/kind, API group, phạm vi namespaced và các thao tác được quảng bá. | Có đủ quyền RBAC, admission, quota để tạo tài nguyên. |
| `kubectl get --raw='/apis/...'` | Thông tin discovery của group/version mà API server công bố. | Tính ổn định thực tế hoặc trạng thái gate riêng. |
| `kubectl explain ...` | Schema/thông tin trường được công bố cho phiên bản API đang hỏi. | Mọi component đều hỗ trợ hành vi của trường trong điều kiện runtime. |

**Không có một lệnh `kubectl` dùng chung cho mọi cluster** để xuất chính xác danh sách mọi gate đang bật ở tất cả control-plane component và worker node. Muốn xác minh gate cần kết hợp thông tin phiên bản với cấu hình thực tế, hướng dẫn nhà cung cấp và kiểm thử có kiểm soát.

### 7.1 Với cluster tự quản

Đội nền tảng có thể kiểm tra cấu hình khởi động của từng thành phần có liên quan, ví dụ manifest static Pod của control plane trên node, tham số kubelet hoặc cấu hình hệ thống triển khai cluster. **Không** suy đoán gate đã bật chỉ vì thấy tên gate trong tài liệu hay chỉ vì một node đang chạy.

Nếu có quyền đọc Pod gương (*mirror Pod*) của API server trong cluster do `kubeadm` cấu hình, câu lệnh sau có thể giúp xem một phần lệnh khởi động; **không bảo đảm** phù hợp với mọi kiến trúc hoặc cho thấy toàn bộ cấu hình:

```bash
kubectl -n kube-system get pods -l component=kube-apiserver -o yaml
```

Ở các cluster khác, tên/label và vị trí khai báo khác nhau; ở managed Kubernetes, control plane có thể **không hiển thị**. Ngoài API server còn phải kiểm tra chính xác các thành phần mà tài liệu gate yêu cầu. Với gate có trạng thái mặc định, **vắng cờ cấu hình không đồng nghĩa tắt**.

### 7.2 Với cluster được quản lý

Đọc ma trận phiên bản và bảng tính năng được nhà cung cấp hỗ trợ, cấu hình node pool/control plane có thể chỉnh, release notes, chính sách nâng cấp và SLA. Nếu không có quyền thay control-plane flags, hãy chọn tính năng mà dịch vụ **công bố hỗ trợ** hoặc liên hệ quản trị viên/nhà cung cấp. Không cố triển khai một workload giả định gate bật chỉ dựa vào trải nghiệm trên cluster tự quản.

### 7.3 Thử kiểm tra schema mà không ghi dữ liệu bền vững

Khi đã có **manifest thật** và biết namespace đích tồn tại, có thể dùng:

```bash
kubectl apply --dry-run=client -f experimental.yaml -o yaml
kubectl apply --dry-run=server -f experimental.yaml
kubectl diff -f experimental.yaml
```

Các lệnh trên **đòi hỏi bạn đã có tệp `experimental.yaml` hợp lệ**, không phải tên tệp được tạo sẵn trong bài. `--dry-run=client` có giới hạn vì không đánh giá đầy đủ admission/validation của server. `--dry-run=server` gửi yêu cầu qua API nhưng không lưu đối tượng; nó vẫn phụ thuộc RBAC, namespace và việc webhook chấp nhận dry-run. `kubectl diff` giúp so sánh với trạng thái hiện tại nhưng có thể trả mã thoát khác 0 khi có khác biệt và tùy kiểu tài nguyên có thể liên quan server-side dry-run. **Dry-run thành công không chứng minh tính năng chạy đúng** khi controller, scheduler hoặc kubelet thực thi.

## 8. Quy trình đưa một tính năng thử nghiệm vào đánh giá

Giả sử nhóm muốn dùng một tính năng scheduling mới được đánh dấu **Beta** ở bản Kubernetes mà họ dự kiến nâng cấp. Thay vì bật ngay trên production, triển khai theo các bước:

1. **Xác định chính xác tên và phạm vi:** ghi tên tính năng, KEP/tài liệu chính thức, gate nếu có, API group/version và các trường manifest liên quan; chỉ rõ tính năng áp dụng cho scheduler, API server, kubelet hay add-on nào.
2. **Khóa ma trận phiên bản:** ghi bản hiện tại, bản đích, default gate của **từng bản**, API served, ràng buộc OS/node pool/CNI/CSI, và khả năng chỉnh cấu hình ở managed/self-managed.
3. **Xác định mục tiêu/chỉ số:** ví dụ “Pod được trải qua ba miền lỗi”, “không tăng quá ngưỡng thời gian Pending”, “không ảnh hưởng workload hiện tại”. Đặt điều kiện chấp nhận và điều kiện dừng rõ ràng.
4. **Lập môi trường thử độc lập:** dùng lab hoặc canary pool và workload đại diện; sao lưu cấu hình/dữ liệu cần thiết, ghi kế hoạch quay về phiên bản/cấu hình an toàn nếu có hỗ trợ.
5. **Kiểm tra API và cấu hình:** discovery, schema, gate từng component, quyền, admission và các giới hạn nhà cung cấp; chạy server-side dry-run trên manifest thật.
6. **Thử vận hành thực tế:** áp dụng có kiểm soát; quan sát Pod scheduling, events, conditions, readiness, controller logs/metrics và hiệu quả khi thay node hoặc giảm năng lực tài nguyên trong môi trường được phép.
7. **Nâng cấp thử trước:** chạy bài kiểm thử trên phiên bản Kubernetes mục tiêu; xác nhận tài nguyên cũ, toolchain GitOps/CI, operator và driver vẫn tương thích.
8. **Quyết định phạm vi production:** chỉ mở rộng khi có người sở hữu, dashboard/alert, runbook, giới hạn ảnh hưởng, quy trình rollback hoặc forward-fix và đường di chuyển khỏi API thử nghiệm nếu sau này bị loại.

### Ma trận kiểm thử mẫu

| Kịch bản | Kỳ vọng | Tín hiệu cần quan sát |
|---|---|---|
| Tạo object bằng API đang được phục vụ | API nhận/ghi đúng schema. | Kết quả dry-run, phản hồi API, events. |
| Gate tắt tại lab (nếu tài liệu hỗ trợ) | Hành vi khi tắt đúng như đặc tả; không gây lỗi dây chuyền. | Validation, scheduling/controller, logs. |
| Gate bật theo đúng component | Hành vi mới đạt tiêu chí chấp nhận. | Object `status`, điều kiện Pod, metrics. |
| Đổi phiên bản Kubernetes thử nghiệm | Manifests/client/operator vẫn dùng phiên bản API được phục vụ. | Discovery, smoke tests, lỗi deprecated API. |
| Node hoặc add-on thiếu hỗ trợ | Hệ thống báo lỗi rõ và có kế hoạch xử lý. | Pod events, node conditions, controller logs. |
| Quay về cấu hình trước đó | Có thể khôi phục chức năng mà không mất dữ liệu vượt RPO. | Kết quả diễn tập, tính nhất quán dữ liệu. |

Không **cố tình tắt gate hoặc gây lỗi node** trong production để kiểm thử nếu chưa có quy trình, phê duyệt và ranh giới ảnh hưởng phù hợp. Đặc biệt, việc quay về bản Kubernetes cũ không phải lúc nào được hỗ trợ; kế hoạch khôi phục có thể cần **forward-fix**, chuyển API, thay cấu hình workload hoặc khôi phục môi trường mới.

## 9. Chuẩn bị nâng cấp khi có API bị deprecate

Một quy trình nâng cấp an toàn không dừng ở việc đảm bảo Deployment đã Ready trước khi nâng cấp:

| Giai đoạn | Việc cần thực hiện |
|---|---|
| **Kiểm kê** | Xác định API deprecated từ release notes và API deprecation guide; quét manifests, Helm/Kustomize, GitOps, CRDs, operator, client SDK, webhook, script. |
| **Phát hiện truy cập cũ** | Khi môi trường cho phép, xem cảnh báo API server, audit/metrics liên quan truy cập API deprecated; tránh chỉ nhìn object hiện có. |
| **Chuyển đổi** | Đổi sang group/version được phục vụ; sửa trường, giá trị mặc định và ngữ nghĩa theo tài liệu của API đích; cập nhật công cụ phụ thuộc. |
| **Kiểm tra dữ liệu** | Với CRD, kiểm tra `served`, `storage`, conversion webhook và đường di chuyển dữ liệu lưu trữ; kiểm tra backup/PV riêng. |
| **Thử nghiệm** | Chạy server-side dry-run, triển khai lab, mô phỏng rollout, khôi phục, kiểm thử quyền và tích hợp. |
| **Thực thi** | Nâng cấp trong lịch phù hợp; theo dõi API errors, admission errors, Pending Pod, rollout và các chỉ số dịch vụ. |
| **Dọn dẹp** | Xóa manifests còn gọi API cũ, thu hồi gate cấu hình đã bị loại bỏ, cập nhật runbook và policy kiểm thử tự động. |

### Ví dụ thay API trong manifest

Giả sử một tài nguyên ở phiên bản thử nghiệm cũ được công bố có phiên bản GA mới. Không thực hiện thay thế mù quáng như:

```diff
-apiVersion: group.example.io/v1beta1
+apiVersion: group.example.io/v1
 kind: SampleResource
```

`group.example.io` và `SampleResource` trong ví dụ là **tên giả định**. Đây chỉ là thao tác đổi dòng đầu để minh họa: ngoài `apiVersion`, cần đọc migration guide vì schema, selector, default, điều kiện cập nhật và controller tương ứng có thể thay đổi. Nếu là CRD, cần xác minh CRD đã khai báo phiên bản mới `served: true`, và nếu có chuyển đổi dữ liệu thì conversion được thiết lập đúng.

## 10. Các hiểu lầm và lỗi thường gặp

| Nhận định/triệu chứng | Vì sao dễ sai? | Cách xử lý |
|---|---|---|
| “`apps/v1` là GA nên mọi trường mới của Deployment đều GA.” | Phiên bản API và maturity của từng tính năng không phải một. | Tra feature gate/KEP và tài liệu trường theo bản Kubernetes. |
| “Beta lúc nào cũng bật.” | Default của gate có thể đổi hoặc khác theo bản và nhà cung cấp. | Tra bảng gate **theo đúng version**, kiểm chứng cấu hình. |
| “`kubectl api-versions` có tên group là tính năng đã hoạt động.” | Discovery chỉ chứng minh API được công bố phục vụ. | Kiểm tra gate, controller, các phụ thuộc và kiểm thử hành vi. |
| “Bật gate trên API server là xong.” | Một số feature cần kubelet, scheduler, controller hoặc add-on đồng bộ. | Xác định thành phần theo tài liệu tính năng; kiểm chứng toàn đường đi. |
| “Dry-run thành công nghĩa là triển khai an toàn.” | Dry-run chưa chạy workload, chưa chứng minh readiness hay tương thích dữ liệu. | Chạy lab/canary và kiểm thử lỗi/khôi phục. |
| `no matches for kind ... in version ...` | API group/version chưa được phục vụ, sai `kind`, thiếu CRD. | Dùng discovery, đối chiếu phiên bản, cài đúng CRD nếu được phép. |
| `unknown field ...` hoặc bị admission từ chối | Schema không có trường, kiểu sai, gate/policy/validation không đáp ứng. | Xác định lỗi từ API response, `kubectl explain`, event và tài liệu gate/version. |
| “Đã deprecate thì API lập tức biến mất.” | Deprecation và removal là các trạng thái khác nhau. | Xem chính xác phiên bản bắt đầu cảnh báo và phiên bản removal. |
| “Đổi apiVersion là migration xong.” | Có thể thay schema, ngữ nghĩa, default, storage và yêu cầu operator. | Dựa trên hướng dẫn migration và thử trên bản đích. |
| “Có backup etcd thì đã backup mọi dữ liệu.” | Dữ liệu database/volume có thể lưu ngoài etcd. | Backup dữ liệu ứng dụng theo cơ chế phù hợp và thử restore. |

## 11. Câu hỏi tự kiểm tra

1. Một cluster chấp nhận manifest `apiVersion: apps/v1`. Bạn có thể kết luận một tính năng autoscaling mới liên quan Deployment đã GA chưa? Vì sao?
2. Khi xem `kubectl api-versions`, bạn thấy group/version mong muốn. Những điều kiện nào vẫn cần xác minh trước khi triển khai?
3. Feature gate khác gì việc API server phục vụ một API group/version?
4. Vì sao gate có thể cần được kiểm tra trên kubelet và scheduler, không chỉ API server?
5. API `v1beta1` đã bị deprecate nhưng còn được phục vụ. Có thể tiếp tục dùng mãi mà không thay đổi pipeline không?
6. Nếu đang dùng một CRD có cả `v1beta1` và `v1`, tại sao cần xem `served`, `storage` và conversion webhook?
7. Bật một gate Beta trên cluster managed có thể gặp những giới hạn gì?
8. Hãy nêu ít nhất bốn bước giảm rủi ro trước khi dùng API thử nghiệm cho workload production.

**Gợi ý đáp án:** (1) Không, `apps/v1` cho biết API của Deployment; trạng thái tính năng riêng phải tra theo release/KEP. (2) Gate, controller, RBAC, admission, node/add-on, dữ liệu, version nâng cấp và kiểm thử hành vi. (3) Gate điều khiển chức năng ở các thành phần; phục vụ group/version điều khiển API truy cập được. (4) Một số feature có cả logic scheduling và thực thi trên node. (5) Không, cần biết thời điểm removal và chuyển client/manifests. (6) Client và dữ liệu lưu ở các version có thể cần chuyển đổi để không mất tương thích. (7) Không có quyền chỉnh control plane, gate và lịch nâng cấp phụ thuộc provider. (8) Kiểm kê, khóa ma trận version, lab/canary, dry-run, kiểm thử runtime, backup/rollback, giám sát và kế hoạch migration.

## Tài liệu tham khảo chính thức

- [Kubernetes Feature Gates](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/): danh sách gate, giai đoạn, trạng thái mặc định và các bản Kubernetes liên quan.
- [Kubernetes API Deprecation Policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/): nguyên tắc ổn định, deprecation và removal của API.
- [Kubernetes Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/): hướng dẫn chuyển các API đã ngừng được phục vụ.
- [Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/): cách làm việc với API, discovery và phiên bản tài nguyên.

## Kết luận

Khi đánh giá một tính năng Kubernetes, hãy đọc **mức trưởng thành Alpha/Beta/GA**, **API group/version thực sự đang phục vụ**, **feature gate trên các thành phần liên quan** và **phụ thuộc runtime** như bốn mảnh ghép riêng. Với API thử nghiệm, khả năng `apply` thành công mới là một điều kiện ban đầu: cần kiểm chứng hành vi khi vận hành, đường nâng cấp/migration, dữ liệu và phương án khôi phục trước khi coi tính năng là phù hợp với yêu cầu sẵn sàng của workload.
