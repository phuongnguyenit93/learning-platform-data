# Thiết kế label cho ứng dụng, phiên bản, môi trường và chủ sở hữu

## Mục tiêu bài học

Một cluster Kubernetes có thể chứa hàng trăm Deployment, Service, Pod, Job, ConfigMap và Secret. Nếu chỉ dựa vào tên tài nguyên, rất khó trả lời: “Những Pod nào thuộc ứng dụng đặt hàng?”, “Bản nào đang chạy ở staging?”, “Nhóm nào chịu trách nhiệm?”, hoặc “Service này nên chuyển lưu lượng tới những Pod nào?”. **Label** cung cấp một cách gắn metadata có cấu trúc để tìm kiếm, nhóm và lựa chọn tài nguyên theo các tiêu chí ổn định.

Sau bài học, bạn có thể:

- Giải thích label là gì, nằm ở đâu trong `metadata`, khác tên tài nguyên, namespace và annotation thế nào.
- Thiết kế bộ label nhất quán cho **ứng dụng**, **instance**, **thành phần**, **phiên bản**, **môi trường** và **nhóm sở hữu**.
- Vận dụng các nhãn quy ước `app.kubernetes.io/*` cùng các khóa riêng có tiền tố DNS của tổ chức.
- Chọn đúng label **ổn định** cho Deployment/ReplicaSet/Service selector và dùng label **biến đổi** cho truy vấn, quan sát, báo cáo.
- Viết manifest cho Namespace, Deployment, Service; dùng `kubectl` lọc bằng equality-based và set-based selector.
- Hiểu tác động của việc sửa nhãn lên rollout, endpoint của Service, network policy và các hệ thống quản trị.
- Tự triển khai và quan sát một ví dụ trên cluster lab; chẩn đoán lỗi selector không khớp, metadata không được kế thừa hoặc nhãn phiên bản sai.
- Áp dụng label trong triển khai, cập nhật, giám sát và kiểm soát workload Kubernetes theo trạng thái mong muốn.

**Kiến thức nền:** biết Pod, Deployment, Service và cú pháp YAML cơ bản. Bài thuộc chương *Namespace và metadata* của module điều phối Kubernetes, có liên hệ đến networking, scheduling, RBAC, autoscaling và vận hành an toàn. Các lệnh thay đổi tài nguyên ở phần thực hành chỉ dành cho cluster lab riêng.

## 1. Từ câu hỏi vận hành đến một hệ thống label nhất quán

Giả sử nhóm phát triển nền tảng thương mại điện tử gồm `catalog-api`, `orders-api` và `checkout-worker`. Mỗi ứng dụng có thể có nhiều instance, môi trường `dev`/`staging`/`prod` và phiên bản đang được rollout. Nếu chỉ dùng tên Pod như `orders-api-746cd9f5c6-q2jmx`, bạn khó biết một Pod cụ thể thuộc phiên bản nào hoặc nhóm nào vận hành.

Một tập label cho Pod `orders-api` có thể là:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: commerce-platform
    app.kubernetes.io/version: "2.4.1"
    app.kubernetes.io/managed-by: helm
    example.com/environment: prod
    example.com/owner-team: commerce-backend
```

**Đây là đoạn metadata minh họa**, không phải manifest đầy đủ. Prefix `example.com` là miền ví dụ; trong dự án thật, dùng miền DNS do tổ chức quản lý hoặc một prefix có quy ước và tránh xung đột với hệ thống khác.

Nhờ cấu trúc đó, bạn có thể trả lời:

| Câu hỏi | Label cần quan sát |
|---|---|
| Pod thuộc ứng dụng nào? | `app.kubernetes.io/name` |
| Hai cài đặt của cùng một ứng dụng khác nhau ở đâu? | `app.kubernetes.io/instance` |
| Pod là API, worker hay frontend? | `app.kubernetes.io/component` |
| Những ứng dụng này cùng thuộc hệ thống nào? | `app.kubernetes.io/part-of` |
| Pod này chạy phiên bản nào? | `app.kubernetes.io/version` |
| Công cụ/quy trình nào đang quản lý tài nguyên? | `app.kubernetes.io/managed-by` |
| Tài nguyên thuộc dev, staging hay production? | `example.com/environment` |
| Nhóm nào chịu trách nhiệm? | `example.com/owner-team` |

Tuy nhiên, **không phải label nào cũng nên dùng để chọn backend Service hoặc định danh Pod của Deployment**. Phiên bản và nhóm sở hữu có thể thay đổi. Một thiết kế tốt phân loại label theo mục đích trước khi dùng chúng trong selector.

## 2. Label trong Kubernetes là gì?

Label là một cặp **khóa–giá trị dạng chuỗi** được đặt trong `metadata.labels` của đối tượng Kubernetes. Một đối tượng có thể có nhiều label; Kubernetes và các hệ thống tích hợp sử dụng label để tổ chức, tìm kiếm và, trong nhiều API, **lựa chọn tập đối tượng** cần tác động.

Ví dụ một Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-web
  namespace: example-lab
  labels:
    app.kubernetes.io/name: demo-web
    app.kubernetes.io/component: frontend
    example.com/environment: lab
spec:
  containers:
    - name: nginx
      image: nginx:1.28.0-alpine
```

Manifest chỉ nhằm minh họa vị trí `metadata.labels`. Namespace `example-lab` phải tồn tại trước khi tạo Pod. Khi dùng controller như Deployment, bạn nên khai báo label ở **Pod template** để các Pod mới nhận được chúng.

### 2.1. Namespace và label giải quyết hai việc khác nhau

- **Namespace** phân chia phạm vi tên đối tượng và là cơ sở cho một số cơ chế quản lý quyền/chính sách/tài nguyên. Chẳng hạn `orders-api` có thể tồn tại ở namespace `staging` và `production` mà không xung đột tên.
- **Label** mô tả và phân nhóm đối tượng theo nhiều chiều trong một namespace hoặc xuyên nhiều namespace mà bạn có quyền quan sát.
- **Selector** là điều kiện dùng để tìm hoặc liên kết tài nguyên theo label; ví dụ Service chọn Pod bằng một tập label.

Một label như `example.com/environment: prod` **không chuyển** Pod sang namespace production và không cấp/thay đổi quyền RBAC. Namespace cũng **không tự động truyền** mọi label của nó cho Deployment/Pod bên trong.

### 2.2. Label khác tên và UID

| Thuộc tính | Vai trò chính | Điều cần nhớ |
|---|---|---|
| `metadata.name` | Tên tài nguyên trong phạm vi phù hợp (namespace hoặc toàn cluster) | Dùng để truy xuất chính xác một đối tượng |
| `metadata.namespace` | Namespace chứa đối tượng namespaced | Không phải nhãn hay ranh giới bảo mật tuyệt đối |
| `metadata.uid` | Định danh duy nhất cho một lần tồn tại của đối tượng | Pod bị xóa/tạo lại sẽ có UID khác dù tên được tái sử dụng |
| `metadata.labels` | Phân loại, tìm kiếm và lựa chọn đối tượng | Có thể thay đổi nếu API/chính sách cho phép |
| `metadata.annotations` | Metadata mô tả hoặc cấu hình không dùng như label selector | Có thể lưu nội dung dài hơn; vẫn không nên chứa bí mật |

**Không dùng label để thay thế định danh duy nhất của Pod.** Hai Pod cùng ứng dụng và cùng phiên bản thường có tập label giống nhau: đó chính là mục đích để Service hoặc controller quản lý theo nhóm.

## 3. Quy tắc cú pháp label và những giới hạn cần nhớ

Một label có dạng:

```text
<tùy-chọn-prefix-DNS>/<tên-khóa>: <giá-trị>
```

Ví dụ:

```yaml
labels:
  app.kubernetes.io/name: orders-api
  example.com/owner-team: commerce-backend
  example.com/environment: staging
  cost-center: "42"
```

Phần trước dấu gạch chéo là **prefix**, thường là DNS subdomain thuộc tổ chức; phần sau là **name** của khóa. Khóa không có prefix cũng được Kubernetes hỗ trợ, nhưng nên dùng prefix riêng khi label là quy ước của một hệ thống/tổ chức để giảm xung đột.

| Phần | Quy tắc chính | Ví dụ hợp lệ |
|---|---|---|
| Prefix (nếu có) | DNS subdomain hợp lệ, tối đa 253 ký tự; dùng chữ thường theo quy tắc DNS, các nhãn con phân tách bằng dấu chấm | `app.kubernetes.io`, `example.com` |
| Name của khóa | Không quá 63 ký tự; bắt đầu/kết thúc bằng chữ hoặc số; bên trong có thể dùng `-`, `_`, `.` | `name`, `owner-team`, `build.version` |
| Giá trị | Chuỗi tối đa 63 ký tự; có thể rỗng; nếu không rỗng phải bắt đầu/kết thúc bằng chữ hoặc số, ở giữa cho phép `-`, `_`, `.` | `prod`, `orders-api`, `v2.4.1`, `42` |

Giá trị label **phân biệt chữ hoa/chữ thường** và phải tuân theo mẫu ký tự hợp lệ. Không có giá trị boolean hay số dạng YAML ở tầng Kubernetes label; hãy biểu diễn chúng thành chuỗi. Với giá trị trông giống số hoặc phiên bản, **đặt trong dấu nháy** để tránh YAML parser tự diễn giải kiểu dữ liệu:

```yaml
labels:
  app.kubernetes.io/version: "2.4.1"
  example.com/cost-center: "42"
  example.com/compliance-reviewed: "true"
```

Các ví dụ không phù hợp:

| Label không phù hợp | Vì sao? | Cách sửa |
|---|---|---|
| `example.com/owner: team A` | Giá trị chứa dấu cách | `example.com/owner: team-a` |
| `app.kubernetes.io/version: "2.4.1+build.8"` | Dấu `+` không hợp lệ trong giá trị label | Dùng `"2.4.1"` ở label, thông tin build đầy đủ trong annotation |
| `example.com/git-commit: "<một SHA dài 64 ký tự>"` | Giá trị vượt 63 ký tự nếu giữ nguyên 64 ký tự | Dùng commit ngắn có kiểm soát hoặc lưu SHA đầy đủ trong annotation |
| `example.com/owner-email: team@example.com` | Ký tự `@` không hợp lệ; email cá nhân cũng không thích hợp | Dùng slug nhóm trong label, liên hệ trong hệ thống quản trị |
| `kubernetes.io/my-company-flag: on` | Prefix `kubernetes.io` thuộc phạm vi Kubernetes dành riêng | Chọn prefix riêng thuộc tổ chức |

Kubernetes dành các prefix `kubernetes.io/` và `k8s.io/` cho các thành phần hệ thống. Bộ nhãn khuyến nghị `app.kubernetes.io/*` là **quy ước chuẩn được công bố riêng** để nhận diện ứng dụng, có thể dùng theo định nghĩa của nó.

### 3.1. Vì sao không đưa dữ liệu tùy ý vào label?

Label nên là **giá trị ngắn, có tập giá trị được quản lý và hữu ích cho việc nhóm/chọn**. Tránh token, password, URL có tham số nhạy cảm, nội dung JSON lớn, email cá nhân hoặc một nhãn riêng cho mỗi request. Label xuất hiện trong nhiều API, công cụ giám sát và log; chúng **không phải nơi lưu bí mật**.

Hệ thống metric có thể chuyển một số label thành chiều phân nhóm. Nếu dùng ID duy nhất liên tục đổi như request ID, timestamp hoặc toàn bộ commit hash cho mọi Pod, số tổ hợp metric có thể tăng mạnh (*high cardinality*), ảnh hưởng lưu trữ và truy vấn. Chỉ dùng version/build label khi nó thật sự phục vụ quản lý phiên bản và có kiểm soát số lượng giá trị.

## 4. Bộ label khuyến nghị cho ứng dụng

Kubernetes công bố các nhãn phổ biến với prefix `app.kubernetes.io/`. Đây là **quy ước chuẩn hóa cách diễn đạt**, không phải việc Kubernetes tự điền đủ tất cả các trường cho mọi đối tượng.

| Label khuyến nghị | Ý nghĩa | Ví dụ | Độ ổn định |
|---|---|---|---|
| `app.kubernetes.io/name` | Tên ứng dụng/phần mềm chính | `orders-api` | Thường ổn định |
| `app.kubernetes.io/instance` | Định danh một lần cài đặt/instance ứng dụng | `orders-prod` | Thường ổn định trong vòng đời instance |
| `app.kubernetes.io/component` | Vai trò thành phần trong kiến trúc | `api`, `worker`, `frontend` | Thường ổn định |
| `app.kubernetes.io/part-of` | Hệ thống/sản phẩm lớn hơn mà thành phần thuộc về | `commerce-platform` | Tương đối ổn định |
| `app.kubernetes.io/version` | Phiên bản của ứng dụng hoặc thành phần | `"2.4.1"` | **Thay đổi khi release** |
| `app.kubernetes.io/managed-by` | Công cụ quản lý ứng dụng | `Helm` hoặc `kustomize` | Thay đổi khi chuyển phương thức quản lý |

Lưu ý: chữ thường/chữ hoa ở **giá trị** do tổ chức quyết định; ví dụ thường gặp của `managed-by` là `Helm`. Nên thống nhất cách ghi một lần, không tạo nhiều biến thể `Helm`/`helm`/`HELM` nếu hệ thống báo cáo dựa trên so khớp chính xác.

### 4.1. Phân biệt `name`, `instance` và `part-of`

Giả sử cùng một ứng dụng `orders-api` được triển khai thành hai instance độc lập:

```text
Sản phẩm: commerce-platform
  ├── Ứng dụng: orders-api
  │   ├── Instance: orders-staging
  │   └── Instance: orders-prod
  └── Ứng dụng: checkout-worker
      └── Instance: checkout-prod
```

- `name` giúp nhận diện **ứng dụng**.
- `instance` giúp phân biệt **lần triển khai cụ thể**, ví dụ release Helm hoặc instance theo tenant/môi trường.
- `part-of` liên kết các ứng dụng thành **hệ thống lớn**.
- `component` tách vai trò của các workload trong cùng ứng dụng nếu cần.

Không nhất thiết mọi tài nguyên phải có đủ sáu nhãn; chọn một bộ tối thiểu mà các công cụ quản trị thực sự sử dụng, sau đó bổ sung nhất quán theo nhu cầu.

### 4.2. Quy tắc đề xuất cho module thực hành

Với môi trường nhiều nhóm, có thể đặt chuẩn nội bộ:

```yaml
labels:
  app.kubernetes.io/name: orders-api
  app.kubernetes.io/instance: orders-staging
  app.kubernetes.io/component: api
  app.kubernetes.io/part-of: commerce-platform
  app.kubernetes.io/version: "2.4.1"
  app.kubernetes.io/managed-by: Helm
  example.com/environment: staging
  example.com/owner-team: commerce-backend
```

**Giá trị `managed-by` phải đúng với cách ứng dụng được vận hành.** Nếu workload do chart Helm quản lý, label thường do chart tạo. Nếu đang áp dụng manifest YAML thủ công, đừng gắn `managed-by: Helm` chỉ để giống ví dụ: như vậy tạo thông tin sai lệch và có thể làm công cụ audit hiểu nhầm.

## 5. Thiết kế label môi trường và chủ sở hữu

Kubernetes không bắt buộc mọi cluster phải có một khóa chính thức duy nhất cho `environment` hoặc `owner`. Tổ chức có thể chọn **custom label có prefix riêng** và thống nhất tài liệu với đội platform, DevOps, security, FinOps.

Một chính sách đơn giản:

| Thuộc tính | Khóa đề xuất | Giá trị cho phép | Mục đích |
|---|---|---|---|
| Môi trường | `example.com/environment` | `dev`, `staging`, `prod`, `lab` | Báo cáo theo môi trường, lọc workload |
| Nhóm sở hữu | `example.com/owner-team` | `commerce-backend`, `platform`, `data` | Điều phối trách nhiệm, báo cáo vận hành |
| Đơn vị chi phí nếu cần | `example.com/cost-center` | Slug/mã có kiểm soát | Phân bổ chi phí, đối chiếu inventory |
| Mức độ quản trị nếu cần | `example.com/tier` | `critical`, `standard`, `experimental` | Hỗ trợ chính sách, dashboard; không tự thay thế SLA |

**Đặt các giá trị theo danh mục đã thỏa thuận**, ví dụ một nhóm chỉ có slug `commerce-backend` thay vì lúc thì `commerce`, lúc thì `commerce_backend`. Một nhãn sai chính tả thường không gây lỗi API nhưng khiến tài nguyên biến mất khỏi kết quả lọc hoặc bị phân loại sai.

### 5.1. Chọn môi trường bằng namespace hay label?

Thông thường nên **tách môi trường bằng namespace, cluster hoặc cả hai** theo yêu cầu bảo mật/vận hành; label môi trường làm lớp metadata để tổ chức và truy vấn.

Ví dụ:

```text
Cluster staging
  namespace orders-staging
    labels: example.com/environment=staging
    Deployment/Pod:
      example.com/environment=staging

Cluster production
  namespace orders-prod
    labels: example.com/environment=prod
    Deployment/Pod:
      example.com/environment=prod
```

Tương tự, một cluster lab có thể chứa nhiều namespace, mỗi namespace mang nhãn `environment=lab`. **Nhãn môi trường không thay thế ranh giới phân quyền**: Pod mang `environment=prod` trong namespace dev không tự được chuyển sang production hay được bảo vệ bằng chính sách production.

### 5.2. Label trên Namespace có tự xuất hiện trên Pod không?

**Không.** Namespace có:

```yaml
metadata:
  name: orders-staging
  labels:
    example.com/environment: staging
    example.com/owner-team: commerce-backend
```

thì các Pod trong namespace đó **không tự được gắn** hai nhãn trên. Nếu dashboard, Service selector hoặc policy chọn Pod bằng label, hãy bảo đảm nhãn được khai báo trong `Pod.metadata.labels` hoặc `Deployment.spec.template.metadata.labels`.

Một admission controller do tổ chức cài có thể tự thêm nhãn theo quy tắc, nhưng đó là **chính sách bổ sung của cluster**, không phải hành vi mặc định của mọi Kubernetes.

### 5.3. Nhãn chủ sở hữu không phải tài khoản đăng nhập

`example.com/owner-team: commerce-backend` giúp biết nhóm chịu trách nhiệm xử lý incident hoặc yêu cầu thay đổi. Nó **không**:

- Cấp quyền `kubectl apply` cho thành viên nhóm.
- Định nghĩa `ServiceAccount` mà Pod sử dụng.
- Thay thế `RoleBinding`, `ClusterRoleBinding` hoặc chính sách RBAC.
- Cung cấp địa chỉ liên hệ riêng tư an toàn.

Quyền thực tế phụ thuộc RBAC và hệ thống nhận dạng. Nếu cần danh bạ chủ sở hữu, dùng một hệ thống inventory hoặc annotation chứa tham chiếu không nhạy cảm thay vì đưa email cá nhân vào label.

## 6. Quan trọng nhất: label để truy vấn khác label để chọn workload

Label có hai kiểu sử dụng thường gặp:

1. **Inventory/observability labels:** giúp con người hoặc công cụ truy vấn, phân loại, quan sát, báo cáo.
2. **Selection labels:** được controller hoặc đối tượng như Deployment/Service dùng để **quyết định đối tượng nào thuộc tập quản lý hoặc nhận lưu lượng**.

Hai kiểu có thể dùng chung một số khóa, nhưng selection labels cần đặc biệt ổn định.

### 6.1. Deployment selector phải khớp Pod template

Xét:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/instance: orders-staging
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/instance: orders-staging
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "2.4.1"
        example.com/environment: staging
        example.com/owner-team: commerce-backend
    spec:
      containers:
        - name: api
          image: example.invalid/orders-api:2.4.1
```

Image `example.invalid` chỉ là ví dụ, không thể chạy thật. Điểm cần quan sát:

- `spec.selector.matchLabels` sử dụng ba giá trị **ổn định** để định danh tập Pod.
- `template.metadata.labels` chứa **ít nhất các label cần khớp selector**, cùng các nhãn bổ sung.
- `app.kubernetes.io/version` và `example.com/owner-team` nằm ở Pod template **nhưng không nằm trong selector**.

Với Deployment `apps/v1`, `spec.selector` là trường quan trọng và **không thể chỉnh sửa như một trường thông thường sau khi Deployment đã được tạo**. Vì vậy cần thiết kế selector từ đầu; việc sửa lại sai có thể đòi hỏi thay thế tài nguyên theo một kế hoạch migration có kiểm soát.

### 6.2. Tại sao không đưa version vào selector Deployment?

Nếu selector là:

```yaml
selector:
  matchLabels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/version: "2.4.1"
```

thì khi cập nhật Pod template sang phiên bản `"2.4.2"`, selector không còn khớp template. Deployment có thể bị API từ chối cấu hình mới hoặc gặp ràng buộc không thay đổi được selector; bản thân cách thiết kế cũng không phù hợp rolling update.

**Version biến đổi theo release; selector nhận diện workload phải bền qua nhiều release.**

Tương tự, không nên dùng các thuộc tính thường xuyên đổi như:

- Thời gian tạo hoặc ngày triển khai.
- Commit hash/build ID.
- Nhóm sở hữu có thể được chuyển giao.
- Môi trường nếu nó được biểu diễn ở tầng khác hoặc có thể đổi theo quy trình migration.

Riêng `environment` đôi khi ổn định trong vòng đời một Deployment, nhưng dùng trong selector vẫn có thể gây khó khăn khi chuyển môi trường/quy ước. Với đa số Deployment ứng dụng, bộ `name + instance + component` là lựa chọn dễ duy trì.

### 6.3. Service selector nên chọn tất cả replica phù hợp

Service có thể định nghĩa:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-staging
    app.kubernetes.io/component: api
  ports:
    - port: 80
      targetPort: 8080
```

Đây là ví dụ một Service không khai báo namespace; API sẽ dùng namespace đích của yêu cầu tạo. Service dùng điều kiện tương đương **AND** giữa các cặp khóa–giá trị ở `spec.selector`. Chỉ những Pod phù hợp với bộ nhãn mới được chọn làm backend.

Service thông thường dùng các endpoint đã sẵn sàng từ Pod; việc Pod có nhãn khớp **chưa đủ** nếu readiness probe chưa đạt. EndpointSlice phản ánh các backend tương ứng; không phải selector lúc nào cũng tạo ra endpoint đang sẵn sàng.

### 6.4. Sơ đồ quan hệ Deployment – Pod – Service

```mermaid
flowchart TB
    D["Deployment orders-api<br/>selector: name + instance + component"] --> RS["ReplicaSet"]
    RS --> PA["Pod A<br/>version 2.4.1<br/>Ready"]
    RS --> PB["Pod B<br/>version 2.4.1<br/>Ready"]
    RS --> PC["Pod C<br/>version 2.4.2<br/>Starting"]
    S["Service orders-api<br/>selector: name + instance + component"] -. "Chọn theo label" .-> PA
    S -. "Chọn theo label" .-> PB
    S -. "Chọn theo label" .-> PC
    CLIENT["Client"] --> S
    PA -. "Endpoint Ready" .-> READY["Tập endpoint sẵn sàng"]
    PB -. "Endpoint Ready" .-> READY
    PC -. "Chưa Ready" .-> WAIT["Chưa nhận lưu lượng thông thường"]
```

Sơ đồ là minh họa **một giai đoạn rolling update**; thực tế Deployment có thể đang quản lý hai ReplicaSet, mỗi ReplicaSet có Pod template khác nhau. Service selector giữ nguyên qua release để ứng dụng không phải đổi địa chỉ logic khi bản mới được đưa vào.

### 6.5. Các selector không phải lúc nào cũng có cùng cú pháp

- **Deployment/ReplicaSet** dùng `spec.selector.matchLabels` và/hoặc `matchExpressions` (đối tượng `LabelSelector`).
- **Service `spec.selector`** là map khóa–giá trị theo equality; không nhận `matchExpressions` ở cấu trúc này.
- **NetworkPolicy `podSelector`/`namespaceSelector`** có thể hỗ trợ cách diễn đạt `LabelSelector`, giúp chọn tập Pod hoặc namespace.
- **Node affinity/Pod affinity** có cấu trúc selector và semantics riêng, không phải mọi chỗ đều nhận nguyên chuỗi `kubectl -l`.

Luôn đọc đúng schema của đối tượng. Nếu muốn Service chọn đồng thời hai version trong rollout, **đừng đặt version vào Service selector**; giữ các label định danh ổn định.

## 7. Label selector: cách Kubernetes lọc đối tượng

Với `kubectl`, `-l` hay `--selector` giúp chọn đối tượng theo label. Một selector có thể là equality-based hoặc set-based.

### 7.1. Equality-based selector

```bash
# Một điều kiện
kubectl get pods -l 'app.kubernetes.io/name=orders-api'

# Hai điều kiện AND, phân cách bằng dấu phẩy
kubectl get pods -l 'app.kubernetes.io/name=orders-api,example.com/environment=staging'

# Điều kiện không bằng (bao gồm đối tượng thiếu key theo semantics selector)
kubectl get pods -l 'example.com/environment!=prod'
```

Tùy môi trường, điều kiện không bằng có thể chọn cả đối tượng **không có nhãn đó**. Nếu cần xác minh rằng nhãn phải tồn tại, hãy kết hợp với một điều kiện presence.

### 7.2. Set-based selector

```bash
# Thuộc một tập giá trị cho trước
kubectl get pods -l 'example.com/environment in (dev,staging)'

# Không thuộc tập
kubectl get pods -l 'example.com/environment notin (prod)'

# Có label owner-team, bất kể giá trị
kubectl get pods -l 'example.com/owner-team'

# Không có label owner-team
kubectl get pods -l '!example.com/owner-team'
```

Các ví dụ dùng dấu nháy đơn để tránh shell diễn giải dấu `!` hoặc dấu ngoặc. Các hệ điều hành/shell khác nhau có quy tắc quote riêng; hãy xem cú pháp phù hợp khi dùng PowerShell hoặc cmd.

### 7.3. Selector là AND; không có toán tử OR tổng quát cho nhiều khóa

Ví dụ:

```text
app.kubernetes.io/name=orders-api,example.com/environment=prod
```

nghĩa là **cùng lúc** khớp ứng dụng `orders-api` **và** môi trường `prod`. Selector không diễn đạt một OR tổng quát giữa hai khóa khác nhau theo cú pháp ngắn của `kubectl -l`. `in (x,y)` biểu đạt nhiều giá trị **cho cùng một khóa**.

### 7.4. Một số thao tác xem label với kubectl

```bash
# Xem toàn bộ label của Pod trong một namespace
kubectl -n orders-staging get pods --show-labels

# Hiển thị một vài label thành cột để so sánh
kubectl -n orders-staging get pods \
  -L app.kubernetes.io/name,app.kubernetes.io/version,example.com/owner-team

# Chọn đúng nhóm Pod thuộc ứng dụng và instance
kubectl -n orders-staging get pods \
  -l 'app.kubernetes.io/name=orders-api,app.kubernetes.io/instance=orders-staging'

# Quan sát namespace có môi trường staging
kubectl get namespaces -l 'example.com/environment=staging'
```

Các lệnh đọc trên có thể bị `Forbidden` nếu danh tính thiếu quyền. Dùng `kubectl auth can-i list pods -n orders-staging` để phân biệt quyền với lỗi selector. Khi thay đổi/đọc trên cluster thực, luôn thêm `--context <context-da-xac-minh>` hoặc dùng kubeconfig được quản lý theo quy trình.

## 8. Label khác annotation: dùng đúng loại metadata

Kubernetes có hai cơ chế metadata phổ biến:

| Tiêu chí | Label | Annotation |
|---|---|---|
| Mục đích | Nhóm, tìm kiếm, selector, quan sát, policy | Thông tin bổ sung, cấu hình tích hợp, tham chiếu |
| Cấu trúc | Cặp khóa–giá trị ngắn theo quy tắc label | Cặp khóa–giá trị chuỗi; giá trị linh hoạt và dài hơn |
| Được dùng trong label selector? | **Có** | **Không** |
| Có phù hợp với dữ liệu dài? | Không | Phù hợp hơn nhưng vẫn có giới hạn kích thước |
| Có an toàn để lưu secret? | Không | **Không** |

Ví dụ kết hợp:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
    app.kubernetes.io/version: "2.4.1"
    example.com/owner-team: commerce-backend
  annotations:
    example.com/source-revision: "a32b71e091b9f279fd3a1230c0ffee0012345678"
    example.com/runbook-url: "https://docs.example.invalid/runbooks/orders-api"
    example.com/release-note: "Deploy bao gồm sửa timeout của endpoint thanh toán"
```

Các URL và revision trên là dữ liệu giả. Nhãn `version` phục vụ query/nhóm; annotation `source-revision` cho biết chính xác một commit dùng để dựng image nếu pipeline cập nhật đúng. Không nên đưa raw JWT, token, connection string, mật khẩu hoặc thông tin PII vào hai loại metadata này.

**Lưu ý:** tổng kích thước annotation có giới hạn (thường được Kubernetes mô tả tối đa 256 KiB cho annotations trên một object). Annotation là metadata, không phải nơi lưu log/binary lớn hoặc hồ sơ lịch sử đầy đủ.

### 8.1. Label phiên bản khác với image tag

Một image có thể được tham chiếu bởi tag hoặc digest:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
```

Label `app.kubernetes.io/version: "2.4.1"` là **thông tin do người/công cụ khai báo**. Kubernetes không bắt buộc nó bằng image tag và không tự cập nhật label khi image bị đổi bằng `kubectl set image`. Để biết container thực sự dùng image nào, xem `spec.containers[].image` cùng `status.containerStatuses[].imageID` và dữ liệu provenance đáng tin cậy.

Với phiên bản có metadata phức tạp (ví dụ SemVer có dấu cộng hoặc commit SHA dài), đặt một version label hợp lệ và lưu build revision đầy đủ trong annotation hoặc hệ thống phát hành.

## 9. Cấu trúc manifest hoàn chỉnh: Namespace, Deployment và Service

Ta sẽ thiết kế ví dụ chạy **NGINX** làm ứng dụng web mẫu. Mục tiêu là làm rõ **bốn loại nhãn: ứng dụng, phiên bản, môi trường, chủ sở hữu**, và cách selector chọn Pod. Đây là workload stateless đơn giản để học, không phải hệ thống production.

### 9.1. Chuẩn hóa bộ label cho lab

| Ý nghĩa | Khóa | Giá trị trong lab | Dùng trong selector? |
|---|---|---|---|
| Ứng dụng | `app.kubernetes.io/name` | `nginx-demo` | **Có** |
| Instance | `app.kubernetes.io/instance` | `sample-shop-lab` | **Có** |
| Thành phần | `app.kubernetes.io/component` | `frontend` | **Có** |
| Hệ thống | `app.kubernetes.io/part-of` | `sample-shop` | Thường chỉ để phân nhóm |
| Phiên bản ứng dụng/demo | `app.kubernetes.io/version` | `"1.28.0"` | **Không** |
| Công cụ quản lý | `app.kubernetes.io/managed-by` | `manifests` | Không |
| Môi trường | `example.com/environment` | `lab` | Không trong ví dụ |
| Chủ sở hữu | `example.com/owner-team` | `platform-learning` | Không |

Với phần mềm demo dựa trên image NGINX, version label dùng giá trị phiên bản NGINX được chọn để học. Với ứng dụng thật, label này nên đại diện cho **phiên bản của ứng dụng mà đội triển khai phát hành**, không mặc nhiên bằng phiên bản reverse proxy hay sidecar.

### 9.2. File `namespace.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: labels-lab
  labels:
    example.com/environment: lab
    example.com/owner-team: platform-learning
    app.kubernetes.io/part-of: sample-shop
```

**Chú ý:** namespace có label của nó nhưng không tự truyền chúng cho Pod. Ta sẽ khai báo riêng tại Pod template.

### 9.3. File `workload.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-demo
  namespace: labels-lab
  labels:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
    app.kubernetes.io/part-of: sample-shop
    app.kubernetes.io/version: "1.28.0"
    app.kubernetes.io/managed-by: manifests
    example.com/environment: lab
    example.com/owner-team: platform-learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: nginx-demo
      app.kubernetes.io/instance: sample-shop-lab
      app.kubernetes.io/component: frontend
  template:
    metadata:
      labels:
        app.kubernetes.io/name: nginx-demo
        app.kubernetes.io/instance: sample-shop-lab
        app.kubernetes.io/component: frontend
        app.kubernetes.io/part-of: sample-shop
        app.kubernetes.io/version: "1.28.0"
        app.kubernetes.io/managed-by: manifests
        example.com/environment: lab
        example.com/owner-team: platform-learning
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-demo
  namespace: labels-lab
  labels:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
    app.kubernetes.io/part-of: sample-shop
    app.kubernetes.io/managed-by: manifests
    example.com/environment: lab
    example.com/owner-team: platform-learning
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Đọc manifest theo ba vùng:**

1. `Deployment.metadata.labels` dùng để phân loại **chính đối tượng Deployment** khi truy vấn. Nhãn này **không tự chép** xuống Pod.
2. `Deployment.spec.template.metadata.labels` là label **mỗi Pod mới được Deployment/ReplicaSet tạo**; vì thế phải có các khóa phục vụ selector.
3. `Service.spec.selector` chọn Pod theo bộ label ổn định, không chứa version, environment hoặc owner. `Service.metadata.labels` phục vụ quản trị **Service object**, không phải điều kiện chọn backend.

**Vì sao Service không có version label?** Service tên `nginx-demo` ổn định và trỏ tới workload qua nhiều bản cập nhật. Gắn version cố định vào metadata của Service dễ khiến người quan sát hiểu sai khi một rollout đang có đồng thời Pod thuộc hai phiên bản.

### 9.4. Tại sao version label trong Pod template tạo ra rollout?

Với Deployment, phần `spec.template` là **mẫu Pod**. Khi bạn cập nhật label trong `spec.template.metadata.labels`, mẫu Pod thay đổi; Deployment controller có thể tạo ReplicaSet mới và thực hiện rollout ngay cả khi image chưa đổi.

Vì vậy, với phiên bản ứng dụng mới, hãy cập nhật **cả image và version label trong Pod template** như một thay đổi được review. Nếu chỉ sửa label ngoài `Deployment.metadata.labels`, các Pod hiện có và Pod mới không tự mang version mong muốn.

Việc sửa trực tiếp label ở **Pod do Deployment quản lý** thường không phải cách quản lý bền vững: controller có thể tạo lại Pod từ template cũ, hoặc việc xóa label nhận diện làm Pod không còn khớp Service/ReplicaSet selector.

## 10. Thực hành trên cluster lab: tạo, truy vấn và kiểm tra selector

### 10.1. Chuẩn bị và xác nhận cluster đích

Bạn cần `kubectl` và một cluster lab có Node đủ tài nguyên và quyền tạo Namespace, Deployment, Service, Pod. Ví dụ có thể dùng `kind` với Docker/container engine phù hợp; toàn bộ lệnh sau dùng context `kind-label-design-lab` để tránh dựa vào current-context.

Chỉ tạo cluster local nếu bạn sở hữu môi trường đó và chưa có cluster cùng tên:

```bash
# Các lệnh đầu chỉ đọc trạng thái công cụ
kubectl version --client
kind version
kind get clusters

# Chỉ chạy khi chưa có cluster "label-design-lab" được người khác dùng
kind create cluster --name label-design-lab

# Kiểm tra đích cụ thể
kubectl --context kind-label-design-lab cluster-info
kubectl --context kind-label-design-lab get nodes -o wide
kubectl config get-contexts
```

Nếu đã có cluster lab riêng, bạn có thể dùng context lab đó và điều chỉnh **toàn bộ** ví dụ tương ứng. Không chạy lệnh tạo/xóa cluster hoặc Namespace trên production chỉ để thực hành label.

### 10.2. Tạo Namespace trước, rồi kiểm tra workload

Lưu hai file `namespace.yaml` và `workload.yaml` ở các mục trước. Với file tạo Namespace và file tạo workload riêng, có thể xác minh ràng buộc server-side rõ ràng hơn:

```bash
# Xem Namespace đã tồn tại hay chưa trên đúng cluster
kubectl --context kind-label-design-lab get namespace labels-lab

# Dựng object ở client trước khi ghi
kubectl --context kind-label-design-lab \
  apply --dry-run=client -f namespace.yaml -o yaml

# Tạo Namespace lab
kubectl --context kind-label-design-lab apply -f namespace.yaml

# Namespace đã tồn tại nên có thể kiểm tra server-side workload
kubectl --context kind-label-design-lab -n labels-lab \
  apply --dry-run=server -f workload.yaml -o yaml

# Xem khác biệt trước khi ghi (exit code 1 thường nghĩa là có diff)
kubectl --context kind-label-design-lab -n labels-lab \
  diff -f workload.yaml

# Áp dụng Deployment và Service
kubectl --context kind-label-design-lab -n labels-lab \
  apply -f workload.yaml

# Đợi Deployment đạt điều kiện rollout
kubectl --context kind-label-design-lab -n labels-lab \
  rollout status deployment/nginx-demo --timeout=180s
```

Nếu Namespace đã tồn tại trước bài lab và có tài nguyên người khác, **dừng lại và chọn tên Namespace riêng** cùng bộ manifest tương ứng. Với `kubectl diff`, exit code 1 có thể chỉ rằng có khác biệt, không phải lỗi API; exit code lớn hơn 1 thường là lỗi cần điều tra.

### 10.3. Xem các đối tượng mang label

```bash
# Xem namespace và các tài nguyên thuộc namespace
kubectl --context kind-label-design-lab get namespace labels-lab --show-labels
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod --show-labels

# Dùng nhãn ứng dụng để xem nhiều loại đối tượng
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod \
  -l 'app.kubernetes.io/name=nginx-demo'

# Hiển thị version và owner thành các cột
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -L app.kubernetes.io/version,example.com/owner-team
```

Khi thành công, các Pod mới mang `app.kubernetes.io/version=1.28.0`, `example.com/environment=lab` và `example.com/owner-team=platform-learning`. Số lượng Pod sẵn sàng thông thường là 2 nếu image được kéo thành công và Node đủ tài nguyên.

**Quan sát quan trọng:** nhãn của Namespace là thuộc tính của Namespace; các Pod có nhãn môi trường/owner vì **chúng đã được khai báo trong Pod template**, không phải do Kubernetes tự kế thừa.

### 10.4. Truy vấn theo app, version, environment và owner

```bash
# Tất cả Pod của ứng dụng trong namespace lab
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo'

# Giao của hai điều kiện: app và môi trường
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo,example.com/environment=lab'

# Phiên bản cụ thể
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/version=1.28.0'

# Nhóm sở hữu
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'example.com/owner-team=platform-learning'

# Lựa chọn từ một tập giá trị
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'example.com/environment in (lab,staging)'
```

Nhờ cùng một quy ước, bạn có thể áp dụng các selector này trong script báo cáo, truy vấn sự kiện hoặc tích hợp observability. Tuy nhiên, đừng sử dụng label như tiêu chí xác thực quyền: chúng là metadata có thể được sửa bởi những danh tính được cấp quyền tương ứng.

### 10.5. Kiểm tra Service selector và EndpointSlice

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  describe service nginx-demo

kubectl --context kind-label-design-lab -n labels-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-demo

kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo,app.kubernetes.io/instance=sample-shop-lab,app.kubernetes.io/component=frontend' -o wide
```

Mục tiêu đối chiếu:

1. Label trong `Service.spec.selector` khớp với các Pod.
2. Pod ứng dụng đạt Ready.
3. EndpointSlice có backend thuộc Service, phản ánh các Pod phù hợp.

Nếu Service không có endpoint sẵn sàng, **không kết luận ngay Service bị lỗi**. Có thể selector sai, Pod chưa Ready, Deployment không tạo được Pod hoặc networking chưa hoạt động.

### 10.6. Kiểm tra truy cập Service từ trong cluster

```bash
kubectl --context kind-label-design-lab -n labels-lab run service-check \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'nslookup nginx-demo && wget -q -O - http://nginx-demo'

kubectl --context kind-label-design-lab -n labels-lab \
  get pod service-check -w

# Sau khi Pod hoàn tất, dừng watch bằng Ctrl+C và xem log
kubectl --context kind-label-design-lab -n labels-lab \
  logs pod/service-check
```

Nếu DNS và Service dataplane hoạt động, `nslookup` phân giải tên Service và `wget` trả nội dung NGINX. Pod `service-check` là Pod độc lập dùng để kiểm tra; nó **không** mang toàn bộ label của Deployment và cũng không phải backend Service `nginx-demo`.

Bạn có thể dùng `port-forward` để thử từ máy quản trị:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  port-forward service/nginx-demo 8080:80
```

Ở terminal khác gọi `curl -i http://localhost:8080/`, rồi nhấn `Ctrl+C` để đóng tunnel. Đây chỉ là cơ chế thử nghiệm, không phải cách công bố API production.

### 10.7. Dọn dẹp đúng đích

Chỉ chạy các lệnh sau nếu Namespace và cluster kind thực sự do bạn tạo riêng cho bài lab:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod

kubectl --context kind-label-design-lab \
  delete namespace labels-lab

# Chỉ xóa cluster local nếu không còn workload/dữ liệu cần giữ
kind delete cluster --name label-design-lab
```

Xóa Namespace sẽ xóa tài nguyên trong namespace đó; xóa cluster kind loại bỏ **cả cluster local**, phạm vi rộng hơn. Không chạy các lệnh này trên cluster dùng chung.

## 11. Cập nhật version và owner mà không phá selector

Khi phát hành một phiên bản mới, hai nguồn thường cần đồng bộ:

- **Image được ứng dụng thực sự chạy** và thông tin về nguồn build.
- **Version label trên Pod template** để người vận hành và hệ thống quản lý nhìn thấy đúng phiên bản.

### 11.1. Quy trình cập nhật an toàn

Giả sử `orders-api` sẽ chuyển từ `2.4.1` sang `2.4.2` trong staging. Trong manifest versioned:

```diff
 spec:
   template:
     metadata:
       labels:
-        app.kubernetes.io/version: "2.4.1"
+        app.kubernetes.io/version: "2.4.2"
     spec:
       containers:
         - name: api
-          image: registry.example.invalid/orders-api:2.4.1
+          image: registry.example.invalid/orders-api:2.4.2
```

Đoạn diff chỉ minh họa ý tưởng, không phải patch áp dụng được lên một object hoàn chỉnh. Khi review, xác minh rằng:

1. Label version phù hợp phiên bản release và image/digest đã được build.
2. `Deployment.spec.selector` **không đổi**.
3. `Service.spec.selector` **không đổi**, nên Service có thể chọn Pod phiên bản cũ và mới trong rolling update.
4. Readiness probe và cấu hình rollout bảo đảm Pod mới chỉ nhận lưu lượng khi đã sẵn sàng.
5. Rollback phải tính cả schema/data và phụ thuộc bên ngoài; `rollout undo` không tự khôi phục dữ liệu.

Khi rollout, có thể có **hai version cùng hiện diện** trong một thời gian. Truy vấn theo `app.kubernetes.io/version` giúp xem tiến độ nếu nhãn được duy trì đúng. Tùy chiến lược, Pod cũ bị thu hẹp khi Pod mới đủ Ready/Available.

### 11.2. Chuyển owner-team phải làm sao?

Giả sử nhóm `commerce-backend` bàn giao `orders-api` cho `payments-platform`. Việc đổi label ownership:

```yaml
example.com/owner-team: payments-platform
```

là **thay đổi metadata và quy trình sở hữu**, không phải chỉ đổi quyền Kubernetes. Cần đồng bộ inventory, on-call, RBAC nếu trách nhiệm vận hành thực sự chuyển, dashboard và manifest source of truth.

Nếu sửa `Deployment.spec.template.metadata.labels`, thay đổi đó là thay đổi Pod template và có thể gây rollout. Cân nhắc phối hợp với lịch phát hành, ảnh hưởng PodDisruptionBudget, tài nguyên và chính sách. Nếu chỉ sửa nhãn `Deployment.metadata.labels`, Pod đang chạy không tự đổi owner label.

**Không đưa owner-team vào selector chỉ để “bảo đảm Pod thuộc đội mình”.** Khi đội chịu trách nhiệm đổi, selector ấy có thể khiến workload khó cập nhật hoặc Service mất backend.

## 12. Vì sao chỉnh label bằng kubectl có thể gây bất ngờ?

CLI cho phép gắn nhãn một tài nguyên:

```bash
# Chỉ trên namespace lab đã được xác nhận
kubectl --context kind-label-design-lab \
  label namespace labels-lab example.com/cost-center=training --overwrite

# Xem kết quả
kubectl --context kind-label-design-lab \
  get namespace labels-lab --show-labels
```

Lệnh trên **chỉnh trực tiếp label của Namespace**, không tự thêm label đó cho các Pod. Nếu Namespace cũng đang được quản lý qua manifest/GitOps, thay đổi thủ công có thể tạo **drift** và bị quy trình đồng bộ tiếp theo cập nhật lại.

### 12.1. Sửa Deployment.metadata.labels không sửa Pod template

Giả sử chạy:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  label deployment nginx-demo example.com/owner-team=team-b --overwrite
```

Thao tác này chỉ thay nhãn của **Deployment object**; nó không cập nhật `spec.template.metadata.labels` nên các Pod do Deployment quản lý có thể vẫn giữ `owner-team=platform-learning`. Trong hệ thống thật, nên sửa manifest nguồn và áp dụng có review để label trên nhiều tầng nhất quán.

### 12.2. Đổi nhãn định danh trên Pod có thể làm mất lưu lượng

Nếu một Pod đang là backend của Service và bạn bỏ nhãn `app.kubernetes.io/name=nginx-demo`, Pod đó có thể không còn khớp `Service.spec.selector`. EndpointSlice sẽ cập nhật theo cơ chế bất đồng bộ, và Service có thể không chuyển lưu lượng mới đến Pod đó nữa.

Với Pod do ReplicaSet quản lý, sửa nhãn nhận diện còn làm controller quan sát tập Pod khác với dự kiến. Việc “vá nhanh” nhãn của một Pod có thể dẫn tới Pod mới hoặc thay đổi endpoint không mong muốn.

Vì thế, bài lab **không yêu cầu bạn xóa hoặc đổi label selector trực tiếp trên Pod đang phục vụ**. Dùng `kubectl get` và `describe` để học; khi cần sửa chính thức, thay đổi declarative manifest/Pod template và xem trước tác động.

### 12.3. Đổi selector Deployment không phải một bản sửa metadata đơn giản

Trong `apps/v1`, selector Deployment là bất biến sau khi tạo. Nếu quy ước identity label cũ không phù hợp, cần kế hoạch migration: tạo Deployment/Service mới hoặc chuyển lưu lượng theo các bước được kiểm soát, tránh xóa Deployment production chỉ để sửa một chuỗi.

Làm đúng từ giai đoạn thiết kế giúp hạn chế các bước migration rủi ro về sau.

## 13. Label trong networking, scheduling, policy và quản trị

Label không chỉ phục vụ tìm kiếm bằng `kubectl`:

### 13.1. Networking và Service

- Service dùng label selector để chọn Pod backend.
- Ingress/Gateway thường định tuyến tới Service; selector của Service vẫn ảnh hưởng đường đi tới Pod.
- Khi readiness thay đổi, tập endpoint sẵn sàng của Service thay đổi, dù label không đổi.
- NetworkPolicy có thể chọn Pod/namespace theo label. **CNI/dataplane phải hỗ trợ thực thi NetworkPolicy**; việc tạo policy chưa chứng minh chính sách đã có hiệu lực.

### 13.2. Scheduling

`nodeSelector` dùng **label của Node**, không phải label của Pod. Ví dụ:

```yaml
spec:
  nodeSelector:
    example.com/node-pool: batch
```

Đây là đoạn PodSpec minh họa, không phải một Deployment hoàn chỉnh. Label Node do hệ thống hạ tầng/nền tảng quản lý có thể được scheduler dùng để chọn Node phù hợp. Đừng dùng nhãn `owner-team` của Pod với suy nghĩ nó sẽ tự chọn Node của nhóm đó.

Ngoài `nodeSelector`, scheduling còn có node affinity/anti-affinity, Pod affinity/anti-affinity, topology spread và taints/tolerations. Một số cơ chế này sử dụng label trên Node hoặc Pod để biểu diễn ràng buộc. **Đổi label có thể ảnh hưởng scheduling của Pod mới** mà không nhất thiết làm Pod đã chạy bị di chuyển ngay.

### 13.3. RBAC và bảo mật

RBAC chuẩn thường phân quyền theo loại tài nguyên, động từ, namespace, tên tài nguyên và các ràng buộc liên quan; **không nên coi label môi trường hoặc chủ sở hữu là ranh giới ủy quyền**.

Ví dụ, `example.com/environment: prod` trên Pod không tự làm quyền `get pods` hoặc `delete pods` mạnh hơn/yếu hơn. Tương tự, Namespace có nhãn `owner-team=platform` không tự sinh RoleBinding cấp quyền cho nhóm platform.

Nhưng label **có thể ảnh hưởng chính sách khác**: NetworkPolicy dùng namespaceSelector, admission controller hoặc policy engine bên ngoài có thể lọc tài nguyên theo label. Nếu quy trình bảo mật phụ thuộc label, cần giới hạn quyền sửa label và kiểm chứng policy/độ tin cậy của nguồn khai báo.

### 13.4. Autoscaling và quan sát

HPA có thể thay đổi số replica Deployment theo metric nếu được cấu hình. Label như `app.kubernetes.io/name` hoặc `environment` giúp các dashboard nhóm dữ liệu, nhưng **đổi label không tự kích hoạt HPA** và không tạo Node mới.

Khi thu thập metric/log, nên dùng nhãn ứng dụng, instance, environment và owner có giá trị ổn định; hạn chế biến chúng thành chuỗi cực dài/duy nhất cho mỗi request. Các hệ thống observability có thể yêu cầu relabeling riêng và không mặc định thu thập toàn bộ Kubernetes label.

## 14. Thiết kế chuẩn label cho nhóm nhiều ứng dụng

Một quy ước khả thi cần có **schema**, **tập giá trị cho phép**, **người chịu trách nhiệm**, **quy tắc thay đổi** và **cách kiểm chứng**.

### 14.1. Đề xuất bảng quy tắc nội bộ

| Trường | Bắt buộc? | Ai cập nhật? | Thay đổi khi nào? | Có thể dùng trong selector? |
|---|---|---|---|---|
| `app.kubernetes.io/name` | Có cho workload ứng dụng | Chủ repository/service | Khi đổi định danh ứng dụng, hiếm | **Có** |
| `app.kubernetes.io/instance` | Có nếu cần phân biệt instance | Hệ thống triển khai | Khi tạo/migration instance | **Có** |
| `app.kubernetes.io/component` | Nên có với ứng dụng nhiều vai trò | Nhóm ứng dụng | Khi kiến trúc component thay đổi | **Có** nếu ổn định |
| `app.kubernetes.io/part-of` | Nên có | Chủ sản phẩm/nền tảng | Khi hệ thống được tổ chức lại | Chủ yếu inventory |
| `app.kubernetes.io/version` | Nên có ở Pod template | CI/CD hoặc release automation | **Mỗi release** | **Không** cho selector ổn định |
| `app.kubernetes.io/managed-by` | Khi có tool quản lý xác định | Helm/GitOps/manifests | Khi đổi phương thức quản lý | Chủ yếu inventory |
| `example.com/environment` | Có | Nền tảng/CI | Khi thay môi trường | Không trong selector workload mặc định |
| `example.com/owner-team` | Có | Quản trị service catalog | Khi bàn giao trách nhiệm | Không |

Không nên viết policy “mọi tài nguyên phải có tất cả các label” mà không phân biệt loại tài nguyên. Ví dụ Namespace có thể chỉ cần environment/owner; Service có thể không cần version; ReplicaSet và Pod có thể có thêm các label do Kubernetes controller tự quản lý.

### 14.2. Những trường nên kiểm soát bằng CI/admission

1. **Cú pháp:** key/value hợp lệ, không có khoảng trắng hoặc chuỗi quá dài.
2. **Danh mục:** environment chỉ thuộc `dev`/`staging`/`prod`/`lab`; owner-team nằm trong danh sách nhóm thật.
3. **Nhất quán:** nhãn ứng dụng/instance/component của Pod template khớp Deployment selector và Service selector.
4. **Phiên bản:** Pod template version phù hợp release đang dự định triển khai; image/digest được lưu và review.
5. **Phạm vi:** namespace đích khớp môi trường, không có tài nguyên cluster-scoped ngoài ý định.
6. **Quyền:** tài khoản triển khai chỉ có quyền phù hợp; policy không bị bypass bằng cách tự đổi nhãn.
7. **Tác động rollout:** thay đổi Pod template, kể cả metadata, có thể tạo rollout; đánh giá tài nguyên và cửa sổ bảo trì.

Các kiểm tra này có thể được thực hiện bằng review manifest, linter, schema validation, policy-as-code hoặc admission controller, tùy công cụ đội sử dụng. **Đây là lựa chọn vận hành, không phải tất cả tính năng có sẵn khi mới cài Kubernetes.**

## 15. Khắc phục sự cố liên quan đến label và selector

### 15.1. Service không có endpoint dù Pod đang Running

Giả sử Service `orders-api` chọn:

```yaml
selector:
  app.kubernetes.io/name: orders-api
  app.kubernetes.io/instance: orders-staging
  app.kubernetes.io/component: api
```

Nhưng các Pod mang `app.kubernetes.io/component: backend` thay vì `api`. Service selector không khớp, nên Service không tìm thấy những Pod như bạn dự định.

Quy trình kiểm tra:

```bash
# Chọn đúng context/namespace trước khi chẩn đoán
kubectl --context staging-context -n orders-staging \
  describe service orders-api

kubectl --context staging-context -n orders-staging \
  get pods --show-labels

kubectl --context staging-context -n orders-staging \
  get pods -l 'app.kubernetes.io/name=orders-api,app.kubernetes.io/instance=orders-staging,app.kubernetes.io/component=api'

kubectl --context staging-context -n orders-staging \
  get endpointslices -l kubernetes.io/service-name=orders-api
```

`staging-context` và `orders-staging` ở ví dụ là tên minh họa; dùng context/namespace thực đã được xác minh. Đọc label selector thực tế của Service, nhãn Pod, readiness và EndpointSlice. Nếu selector đúng nhưng Pod chưa Ready, hãy điều tra probe/image/application thay vì tùy ý thay nhãn.

### 15.2. Vì sao tìm namespace có label rồi không thấy Pod?

`kubectl get namespaces -l 'example.com/environment=prod'` chỉ lọc **Namespace objects**. Nó không truy vấn Pod bên trong những namespace đó.

Tương tự, `kubectl get pods -A -l 'example.com/environment=prod'` tìm các **Pod mang nhãn ấy**, không tự động chọn Pod chỉ vì Namespace của chúng mang `environment=prod`. Nếu Pod template thiếu nhãn, truy vấn sẽ không trả chúng.

Đây là khác biệt giữa “chọn namespace theo nhãn” và “chọn Pod theo nhãn”: hai đối tượng có `metadata.labels` độc lập.

### 15.3. Label version không khớp image

Nguyên nhân thường là:

- Pipeline chạy `kubectl set image` nhưng không cập nhật label version ở Pod template.
- Chỉ sửa `Deployment.metadata.labels` mà quên `spec.template.metadata.labels`.
- Image tag có thể bị tái sử dụng; Pod thực tế chạy image digest khác kỳ vọng.
- Các Pod cũ và mới đang tồn tại song song trong rolling update.

Cần kiểm tra:

```bash
kubectl --context staging-context -n orders-staging \
  get deployment orders-api -o yaml

kubectl --context staging-context -n orders-staging \
  get pods -l 'app.kubernetes.io/name=orders-api' \
  -L app.kubernetes.io/version

kubectl --context staging-context -n orders-staging \
  rollout history deployment/orders-api
```

Quan sát `spec.template.metadata.labels`, `spec.template.spec.containers[].image` và trạng thái Pod/imageID. Khi rollout bị kẹt, xem Events/describe/log; đừng gắn version label mới cho Pod cũ để làm dashboard “đẹp” hơn.

### 15.4. Bảng triệu chứng thường gặp

| Triệu chứng | Cần kiểm tra đầu tiên | Nguyên nhân có thể |
|---|---|---|
| `kubectl -l ...` không trả đối tượng | Namespace/context, `--show-labels`, cú pháp selector | Sai khóa/giá trị, khác chữ hoa, Pod thiếu nhãn, sai đích |
| Service không có endpoint | `describe service`, Pod labels, readiness, EndpointSlice | Selector không khớp hoặc Pod không Ready |
| Update Deployment bị từ chối | `spec.selector`, `template.metadata.labels`, Events/API error | Selector bất biến hoặc selector không khớp template |
| Pod thuộc Deployment bị tạo lại bất ngờ | Pod ownerReferences, ReplicaSet, event, thay đổi template | Đổi label template/Pod làm controller đối soát |
| Báo cáo owner thiếu một số Pod | Owner label ở Namespace và Pod template | Tưởng Namespace label được tự kế thừa; giá trị không nhất quán |
| HPA không chọn đúng workload | `scaleTargetRef`, HPA status, Deployment | HPA chọn đối tượng bằng tên/tham chiếu, không đơn thuần theo owner label |
| NetworkPolicy không như kỳ vọng | `namespaceSelector`/`podSelector`, CNI thực thi | Nhầm scope nhãn hoặc backend mạng không thực thi policy |
| Pod mới bị `Pending` sau đổi label Node | Node labels, scheduling constraints | Label Node được dùng bởi nodeSelector/affinity không còn khớp |
| Dashboard ghi sai version | Label version, Pod template, image/digest | Label không đồng bộ với release thật |

### 15.5. Đừng sửa selector trước khi hiểu ai sử dụng nó

Một nhãn có thể tham gia đồng thời:

- Deployment selector và owner/controller relationship.
- Service selector quyết định đường đi request.
- NetworkPolicy hoặc admission policy.
- Scheduler affinity/topology.
- Dashboard hoặc hệ thống cảnh báo.

Vì vậy trước khi thay đổi quy ước nhãn đã dùng trong production, nên kiểm tra manifest, policy và các công cụ liên quan. Một giá trị trông như “metadata trang trí” có thể là đầu vào của cơ chế điều khiển.

## 16. Tình huống tổng hợp: rollout, on-call và lọc theo môi trường

Một nhóm vận hành `payments-api` trên staging và production. Sau khi triển khai bản mới, tỷ lệ lỗi tăng ở production. Nhóm muốn biết Pod version mới, ai đang chịu trách nhiệm và Service đang chuyển lưu lượng tới phiên bản nào.

Giả sử có bộ quy ước:

```yaml
app.kubernetes.io/name: payments-api
app.kubernetes.io/instance: payments-prod
app.kubernetes.io/component: api
app.kubernetes.io/part-of: commerce-platform
app.kubernetes.io/version: "3.2.0"
example.com/environment: prod
example.com/owner-team: payments-platform
```

Quy trình suy luận:

1. **Xác minh đích:** chọn chính xác context production và namespace; đừng dựa vào tên thư mục repo hoặc current-context cũ.
2. **Nhận diện workload:** lọc theo `name=payments-api` và `instance=payments-prod`; xem Deployment và các ReplicaSet đang tồn tại.
3. **So sánh phiên bản:** dùng cột `-L app.kubernetes.io/version` để thấy tập Pod cũ/mới, đồng thời kiểm tra image/digest thực tế.
4. **Kiểm tra Service:** Service selector chỉ dùng identity ổn định; xem EndpointSlice và readiness để biết Pod nào sẵn sàng nhận request.
5. **Xác định nhóm:** owner-team giúp tìm runbook/on-call trong service catalog; RBAC vẫn quyết định ai được phép thay đổi.
6. **Xử lý lỗi thực:** xem Events, log, metric và khả năng tương thích dữ liệu. Nếu rollback, kiểm tra tác động database/schema riêng.
7. **Sửa nguồn cấu hình:** cập nhật version/image/owner label qua pipeline hoặc manifest đúng quy trình, rồi xác minh sau rollout.

Ở đây label giúp **quan sát đúng tập tài nguyên** và hỗ trợ con người truy nguyên trách nhiệm; Deployment/Service controller và probe mới là cơ chế điều khiển số bản sao và backend sẵn sàng.

## 17. Bài tập tự kiểm tra

### Bài 1 — Chọn label đúng mục đích

Cho một API `inventory-api` ở production, version `4.1.0` do nhóm `supply-backend` quản lý. Hãy viết tập metadata label có ít nhất:

- `app.kubernetes.io/name` và `app.kubernetes.io/instance`.
- `app.kubernetes.io/version`.
- Label môi trường của tổ chức.
- Label nhóm sở hữu của tổ chức.

Sau đó giải thích label nào bạn sẽ đặt trong `Deployment.spec.selector.matchLabels` và **vì sao không đặt version hoặc owner vào đó**.

### Bài 2 — Dự đoán kết quả selector

Giả sử có bốn Pod trong cùng namespace:

| Pod | `app.kubernetes.io/name` | `app.kubernetes.io/version` | `example.com/environment` |
|---|---|---|---|
| A | `orders-api` | `2.4.1` | `staging` |
| B | `orders-api` | `2.4.2` | `staging` |
| C | `orders-api` | `2.4.2` | `prod` |
| D | `catalog-api` | `1.7.0` | `staging` |

Trả lời:

1. Selector `app.kubernetes.io/name=orders-api` trả Pod nào?
2. Selector `app.kubernetes.io/name=orders-api,example.com/environment=staging` trả Pod nào?
3. Selector `app.kubernetes.io/version in (2.4.1,2.4.2)` trả Pod nào?
4. Nếu Service chỉ được phép chọn cả hai bản A và B, nên chọn theo khóa ổn định nào?

**Gợi ý:** A, B, C cùng ứng dụng; A và B cùng staging; version là chiều lọc hữu ích nhưng không nên khóa Service vào version cụ thể trong rollout.

### Bài 3 — Chẩn đoán Service không có backend

Một Service có `spec.selector.app.kubernetes.io/component=api` nhưng tất cả Pod mới mang `component=backend`. Deployment vẫn có `readyReplicas=3`.

Hãy giải thích:

- Tại sao Deployment có thể Ready trong khi Service không có endpoint phù hợp?
- Bạn sẽ dùng những lệnh `kubectl get`/`describe` nào để xác minh?
- Nên chỉnh Pod template, Service selector hay cả hai? Bạn cần xét những ràng buộc nào trước khi sửa?

**Gợi ý:** phải hiểu bộ selector mong muốn từ thiết kế gốc và các policy đang sử dụng. Không đưa ra kết luận “đổi Pod label bất kỳ là đủ” khi chưa rõ Deployment selector và phạm vi ảnh hưởng.

### Bài 4 — Nhãn Namespace và nhãn Pod

Namespace `production` có `example.com/environment=prod`. Một Pod trong đó chỉ có `app.kubernetes.io/name=orders-api`.

Tại sao `kubectl get pods -n production -l 'example.com/environment=prod'` có thể không trả Pod này? Cần đổi ở phần nào của Deployment để Pod mới mang môi trường đúng? Nếu chỉ gắn label trực tiếp lên Namespace, RBAC và network policy có tự giống Pod label không?

### Bài 5 — Review trước khi thay đổi

Một PR sửa:

```diff
 spec:
   selector:
     matchLabels:
       app.kubernetes.io/name: orders-api
-      app.kubernetes.io/version: "2.4.1"
+      app.kubernetes.io/version: "2.4.2"
```

Hãy nhận diện vấn đề thiết kế. Với Deployment đã tồn tại, việc đổi selector này có thể bị API từ chối do trường bất biến; kể cả khi tạo mới, đưa version vào selector vẫn không phù hợp rolling update. Đề xuất selector ổn định và vị trí phù hợp cho version label.

### Câu hỏi ghi nhớ

1. Label khác Namespace và annotation như thế nào?
2. Tại sao nên dùng `app.kubernetes.io/*` cho metadata nhận diện ứng dụng?
3. Khi nào cần prefix DNS cho custom label? Vì sao không tự sử dụng prefix `kubernetes.io/`?
4. Kích thước tối đa thông thường của label value là bao nhiêu? Vì sao SemVer có dấu cộng có thể không dùng trực tiếp làm value?
5. `Deployment.metadata.labels` khác `Deployment.spec.template.metadata.labels` như thế nào?
6. Vì sao Service selector không nên chứa `app.kubernetes.io/version`?
7. Namespace mang label `owner-team` có làm Pod kế thừa không?
8. Dùng `kubectl -l` với hai điều kiện cách nhau bởi dấu phẩy có ý nghĩa gì?
9. Label `owner-team` có cấp quyền RBAC không?
10. Việc đổi nhãn Pod hoặc Node có thể ảnh hưởng đến Service, NetworkPolicy và scheduling như thế nào?

## 18. Tổng kết

**Label là metadata khóa–giá trị để phân loại và chọn tài nguyên Kubernetes.** Với ứng dụng nhiều môi trường, nên chuẩn hóa nhãn ứng dụng/instance/component bằng `app.kubernetes.io/*`, đồng thời dùng custom label có prefix riêng cho môi trường và nhóm sở hữu. Version là thông tin quan sát quan trọng nhưng biến đổi theo release.

Ba nguyên tắc cần nhớ:

1. **Selector nên dựa trên định danh ổn định.** Deployment và Service cần chọn đúng Pod qua các lần cập nhật mà không bị phụ thuộc vào version hay owner-team.
2. **Label tồn tại trên từng đối tượng cụ thể.** Label của Namespace, Deployment, Service và Pod template không tự được đồng bộ lẫn nhau; cần khai báo nhất quán qua manifest/CI.
3. **Metadata phải phản ánh thực tế và được kiểm chứng.** Label không thay thế RBAC, readiness, image provenance hoặc kiểm tra ứng dụng; thay đổi nhãn có thể tác động trực tiếp đến lưu lượng, policy và scheduling.

Khi thiết kế label đúng ngay từ đầu, bạn có thể tìm workload theo ứng dụng, phiên bản, môi trường và chủ sở hữu; triển khai phiên bản mới, quan sát rollout, chẩn đoán Service và quản trị Kubernetes nhất quán theo nguyên tắc trạng thái mong muốn.
