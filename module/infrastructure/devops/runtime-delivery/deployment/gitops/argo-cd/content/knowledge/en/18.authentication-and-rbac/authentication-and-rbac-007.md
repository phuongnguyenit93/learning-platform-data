# Giới hạn quyền exec, logs và thao tác tài nguyên con theo nhu cầu

Một người được xem tình trạng Application chưa chắc cần đọc mọi log, mở shell trong container hoặc xóa Pod để xử lý sự cố. Những nhu cầu này có tác động và phạm vi khác nhau, dù đều xuất hiện trong cùng cây tài nguyên của Argo CD.

Thiết kế quyền nên bắt đầu từ nhiệm vụ vận hành: quan sát gì, trên ứng dụng nào, có cần thay đổi runtime không và khi nào quyền đó được thu hồi. Không dùng một role vận hành chung với mọi action chỉ để mọi nút trong UI đều hoạt động.

Bài thuộc chương **Xác thực và RBAC** của module **DEVOPS_ARGO_CD**, tập trung vào tách quyền logs/exec, giới hạn update/delete đối với resource bên dưới Application và kiểm chứng các ranh giới đó trong lab.

## 1. Tách các mức nhu cầu trước khi viết policy

| Nhu cầu | Khả năng Argo CD cần đánh giá | Điều chưa cần tự cấp |
|---|---|---|
| Xem trạng thái, cây resource | applications/get | logs, exec hoặc sửa live |
| Đọc log để điều tra | applications/get và logs/get phù hợp | Terminal trong container |
| Chạy chẩn đoán trong container | applications/get và exec/create phù hợp | Sửa Application hoặc xóa workload |
| Xóa một nhóm Pod để controller tạo lại | Fine-grained delete resource phù hợp | Xóa Application hoặc mọi kind |
| Restart Deployment qua action | Resource action cụ thể | Mọi resource action hoặc update rộng |
| Sửa một object live có chủ đích | Fine-grained update resource phù hợp | Mọi field/object trong ứng dụng |

Đây là cách phân loại để chốt yêu cầu. Quyền hiệu lực còn phải được đối chiếu với default policy, group/role khác và cấu hình phiên bản.

### Viết một câu trách nhiệm có thể review

Ví dụ: “Nhóm hỗ trợ được đọc logs của Application catalog-api-staging, không cần terminal và không được sửa/xóa Application”.

Câu này giúp chọn resource/action/object rõ hơn yêu cầu “cấp quyền support”. Nếu phải cấp thêm khả năng khác, ghi lý do và phạm vi bổ sung thay vì mở wildcard cho cả role.

## 2. Quyền logs riêng với quyền đọc Application

Ví dụ role đọc logs cho một app:

```csv
p, role:catalog-log-reader, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-log-reader, logs, get, catalog-staging/catalog-api-staging, allow
g, org:catalog-support, role:catalog-log-reader
```

Object ở đây là project/Application trong mô hình Application CR ở control plane. Nó không phải namespace/Pod.

Mã server hiện hành đọc Application với kiểm tra quyền và kiểm tra thêm `logs/get` khi xử lý Pod logs. Đây là lý do cần phân biệt hai khả năng. [Pod logs API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/application.go).

### Giới hạn truy vấn không phải giới hạn quyền

Ví dụ một lệnh đọc có mục tiêu:

```bash
argocd app logs catalog-api-staging --container api --tail 50 --since-seconds 600
```

Lựa chọn container, số dòng và khoảng thời gian giúp giảm dữ liệu cần xem. Chúng không tự biến policy cấp toàn app thành policy chỉ được đọc đúng một container hoặc đúng 50 dòng.

CLI hỗ trợ những bộ lọc truy vấn này theo phiên bản. [argocd app logs](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_logs/).

### Logs có thể chứa dữ liệu cần giới hạn người đọc

Log do workload phát ra có thể mang thông tin nghiệp vụ hoặc dữ liệu mà ứng dụng ghi nhầm. Quyền chỉ đọc không đồng nghĩa mọi người đều nên được xem nội dung đó.

Đừng dựa vào việc UI che dữ liệu của Kubernetes Secret để suy rằng mọi chuỗi nhạy cảm do ứng dụng tự ghi ra log cũng được che giống vậy. Phân loại ứng dụng và nhu cầu điều tra trước khi mở logs trên toàn project.

## 3. Exec là quyền thực thi trong runtime

Ví dụ role terminal cho đúng một app:

```csv
p, role:catalog-terminal, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-terminal, exec, create, catalog-staging/catalog-api-staging, allow
g, org:catalog-runtime-operators, role:catalog-terminal
```

Web terminal hiện hành kiểm tra quyền đọc Application, quyền `exec/create` và quan hệ Pod với ứng dụng trước khi mở phiên. [Terminal handler](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/terminal.go).

### Phạm vi app không phải phạm vi câu lệnh

Policy `exec/create` không diễn đạt một allow-list như “chỉ được chạy id và đọc một file”. Người có shell có thể thực thi trong giới hạn quyền runtime của container và những tài nguyên container truy cập được.

Tên role `readonly-terminal` không tạo ra terminal chỉ đọc. Root filesystem chỉ đọc hoặc container non-root cũng không tự hạn chế mọi ảnh hưởng mạng, CPU, dữ liệu được mount hoặc credential đã có trong môi trường.

### Quyền có thể đi theo credential của workload

Nếu Pod có ServiceAccount token hoặc credential khác, quyền thực thi trong container có thể cho phép sử dụng những khả năng mà credential đó cấp. Vì vậy phải review workload đích, không chỉ policy Argo CD.

Kubernetes có cơ chế ServiceAccount và việc tự động mount token tương ứng; những cấu hình này thuộc runtime của Pod. [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

Khi mục tiêu chỉ là đọc logs hoặc trạng thái, cấp đúng khả năng đó giúp tránh mở một đường thực thi không cần thiết.

## 4. Tách feature flag, Argo CD RBAC và quyền Kubernetes

Để terminal hoạt động cần nhiều điều kiện, không chỉ một dòng policy:

```mermaid
flowchart TD
    A[Danh tính được xác thực] --> B[applications/get và exec/create]
    B --> C[Web terminal được bật]
    C --> D[Pod/container thuộc phạm vi và đang chạy]
    D --> E[Đường kết nối và quyền API Kubernetes phù hợp]
    E --> F[Shell có trong container và được cấu hình cho phép]
```

Đây là các điều kiện cần kiểm tra, không cam kết mọi implementation đánh giá theo đúng thứ tự sơ đồ.

Một phần cấu hình tính năng:

```yaml
data:
  exec.enabled: "true"
  exec.shells: "sh"
```

Chỉ thay đổi trong nguồn quản lý bản cài và áp dụng/nạp lại theo hướng dẫn đúng phiên bản. Không bật trên hệ thống dùng chung chỉ để làm một thử nghiệm quyền.

Hướng dẫn chính thức mô tả feature flag, shell và yêu cầu quyền Kubernetes có thể khác theo phiên bản/đường thực thi. [Web-based Terminal](https://argo-cd.readthedocs.io/en/stable/operator-manual/web_based_terminal/).

### Shell allow-list không phải command allow-list

`exec.shells` chọn những shell Argo CD thử dùng để bắt đầu phiên. Khi shell đã mở, việc nó chạy được những gì phụ thuộc runtime; bỏ bash khỏi danh sách không có nghĩa sh chỉ còn được đọc dữ liệu.

Nếu yêu cầu tổ chức là chỉ chạy một thao tác chẩn đoán được định nghĩa, cân nhắc một workflow hoặc action có nội dung được review thay vì cấp shell tương tác.

### Không mở quyền cluster rộng vì một lỗi terminal

Một lỗi có thể do container thiếu shell, Pod chưa chạy, proxy không truyền phiên kết nối hoặc identity thực thi thiếu quyền API. Xác định lớp lỗi trước khi sửa Role/ClusterRole.

Quyền Kubernetes cho server/credential đích cần được thiết kế theo namespace và mô hình cài đặt. Không sao chép một rule apiGroups wildcard cho toàn cluster khi chưa xác định request cần thiết.

## 5. Fine-grained update/delete của resource con

Các request update/delete resource bên dưới Application có dạng action:

```text
<action>/<group>/<kind>/<namespace>/<name>
```

Ví dụ cho phép xóa Pod trong một namespace thuộc đúng app:

```csv
p, role:catalog-pod-recycler, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-pod-recycler, applications, delete//Pod/catalog-staging/*, catalog-staging/catalog-api-staging, allow
```

Đọc hai phạm vi:

| Thành phần | Điều nó giới hạn |
|---|---|
| Object catalog-staging/catalog-api-staging | Application được xét quyền |
| delete//Pod/catalog-staging/* | Thao tác, API group, kind, namespace và tên resource |

Group rỗng của Pod tạo ra dấu `//`. `v1` là apiVersion của Pod, không phải API group để đưa vào vị trí này.

### Chọn tên cụ thể hoặc prefix có lý do

Tên Pod do Deployment sinh thường thay đổi. Nếu dùng pattern, ghi vì sao pattern bao phủ đúng các Pod cần thao tác và vẫn giữ object Application cụ thể.

Không dùng `delete/*` để tránh xử lý tên động. Pattern đó có thể bao phủ những loại resource khác ngoài Pod.

Ví dụ quyền update một ConfigMap cụ thể, nếu workflow thật sự cần:

```csv
p, role:diagnostic-config-editor, applications, update//ConfigMap/catalog-staging/diagnostic-flags, catalog-staging/catalog-api-staging, allow
```

Quyền này giới hạn danh tính object; nó không tự là chính sách chỉ được sửa một key data cụ thể. Nếu cần giới hạn field, phải dùng thiết kế/policy có khả năng biểu đạt yêu cầu đó.

## 6. Kiểm tra cấu hình inheritance trước khi kết luận phạm vi

Cơ chế fine-grained mặc định từ các phiên bản mới tách update/delete của Application với update/delete resource bên dưới. Phiên bản cũ hoặc tùy chọn duy trì inheritance có thể cho hành vi khác.

Field cần đọc theo phiên bản:

```text
server.rbac.disableApplicationFineGrainedRBACInheritance
```

Khi đánh giá request resource con, server hiện hành có những nhánh khác nhau tùy thiết lập inheritance. [Live resource permission handling](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/application/application.go).

### Không chỉ thử đường được phép

Nếu thiết kế cho xóa Pod nhưng không xóa Application, cần kiểm tra riêng:

```text
applications / delete / project/app
applications / delete//Pod/namespace/name / project/app
applications / delete/apps/Deployment/namespace/name / project/app
```

Ba request này có ý nghĩa khác nhau. Một lần xóa Pod thành công chưa chứng minh hai quyền còn lại đã bị từ chối.

### Xóa Application có lifecycle riêng

Cho quyền delete Application có thể cho phép đường cascading deletion theo cấu hình/finalizer của app. Không dùng một deny resource con làm phương án bảo vệ dữ liệu khi cùng chủ thể vẫn có đường xóa Application khác.

Tương tự, annotation retention như Prune/Delete cho các đường sync hoặc Application cleanup không thay toàn bộ chính sách cho thao tác xóa trực tiếp resource. Giới hạn quyền phải được kiểm tra theo chính request đang dùng.

### Đọc glob đủ các thành phần

Argo CD glob matching không coi `/` là separator như filesystem. Giữ đủ group/kind/namespace/name và kiểm tra những chuỗi gần giống nhưng phải bị chặn.

Cú pháp fine-grained, thay đổi inheritance và lưu ý glob được mô tả tại [RBAC — Fine-grained Permissions](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#fine-grained-permissions-for-updatedelete-action).

## 7. Resource action có thể phù hợp hơn quyền sửa rộng

Nếu nhu cầu là restart Deployment qua action đã được cung cấp, có thể biểu đạt:

```csv
p, role:catalog-restarter, applications, get, catalog-staging/catalog-api-staging, allow
p, role:catalog-restarter, applications, action/apps/Deployment/restart, catalog-staging/catalog-api-staging, allow
```

Đây là quyền gọi action có tên, khác với quyền update mọi Deployment hoặc mọi field trong app.

Tuy nhiên, object vẫn là Application. Với dạng action này, không tự thêm namespace/tên Deployment vào cuối đường action rồi suy rằng đã tạo một giới hạn instance mới được hỗ trợ.

### Action cần được review cả nội dung và phạm vi

Một action có thể sửa resource hoặc tạo những resource liên quan tùy định nghĩa. Cấp `action/*` không tương đương chỉ cấp restart.

Đối chiếu action có trong phiên bản và những thay đổi nó thực hiện. [Resource Actions](https://argo-cd.readthedocs.io/en/stable/operator-manual/resource_actions/).

Nếu một app chứa nhiều workload nhưng chỉ một workload được phép thao tác, cân nhắc lại ranh giới Application hoặc workflow chuyên biệt có kiểm soát. Đừng giả định mọi yêu cầu giới hạn chi tiết đều có thể biểu đạt bằng một chuỗi RBAC ngắn.

## 8. Live mutation cần được nối lại với Git

Một chỉnh sửa resource qua UI hoặc action có thể làm live khác desired. Khi self-heal hoặc sync tiếp theo chạy, Argo CD có thể đưa cấu hình về nguồn đã khai báo theo chính sách tương ứng.

Điều đó không có nghĩa thay đổi live không gây tác động. Một scale, restart hoặc patch có thể ảnh hưởng workload trước khi được đối soát lại.

| Nhu cầu | Hướng xử lý nên xác định |
|---|---|
| Thay đổi cấu hình lâu dài | Sửa nguồn khai báo và review/sync |
| Thao tác chẩn đoán tạm thời | Role/action có phạm vi, ghi mục đích và thời điểm |
| Khắc phục khẩn cấp bằng live patch | Ghi thay đổi thực tế và đưa trạng thái cuối về nguồn đúng owner |
| Xóa Pod để controller tạo lại | Review tác động availability và consumer trước khi thao tác |

Không cấp sync rộng để chữa một lỗi exec; cũng không cấp update rộng chỉ vì một action được chọn chưa được hỗ trợ.

### Thu hồi quyền và kết thúc phiên là hai kiểm chứng

Khi bỏ quyền terminal, kiểm chứng request mở phiên mới bị chặn và đánh giá những phiên đã mở theo cơ chế thật của phiên bản. Không suy rằng một lần can-i mới mô tả đầy đủ trạng thái của mọi kết nối đang tồn tại.

Với quyền tạm thời, ghi owner, phạm vi, thời gian kết thúc và cách kiểm chứng thu hồi. Tên group có chữ “temporary” không tự tạo cơ chế hết hạn.

## 9. Ma trận role theo nhu cầu vận hành

Một cách chia để bắt đầu:

| Role | get Application | logs/get | exec/create | Delete Pod | Update app |
|---|---|---|---|---|---|
| metadata-reader | Có | Chưa cấp | Chưa cấp | Chưa cấp | Chưa cấp |
| log-reader | Có | Có trên app cần thiết | Chưa cấp | Chưa cấp | Chưa cấp |
| terminal-operator | Có | Tùy nhu cầu riêng | Có trên app cần thiết | Chưa cấp | Chưa cấp |
| pod-recycler | Có | Tùy nhu cầu riêng | Chưa cấp | Có theo kind/ns/name | Chưa cấp |

“Chưa cấp” nói về role đang thiết kế. Tổng quyền của người dùng còn có thể đến từ global/default/project role khác.

### Default readonly có thể đã cấp logs rộng

Đừng dùng built-in readonly làm nền rồi thêm deny ngẫu nhiên để cố biến nó thành một role chỉ đọc metadata. Đọc policy mặc định và quyền dựng sẵn của phiên bản; những quyền mặc định có quy tắc hiệu lực riêng.

Cấu hình nhỏ hơn ở một role mới không tự giảm quyền rộng đã có. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Object theo namespace Application

Ví dụ trong bài dùng `project/app` cho Application ở control plane. Nếu Application CR nằm ở namespace khác theo tính năng tương ứng, object có thể là `project/application-namespace/app`.

Namespace của action resource con là namespace của resource đích; namespace trong object identity lại là nơi đặt Application CR. Không thay hai vị trí này cho nhau.

## 10. Lab: một workload chỉ phát log và có shell để quan sát

Dùng instance Argo CD và namespace `access-lab` dành riêng cho thực hành. Chuẩn bị danh tính reader/log-reader/terminal theo cơ chế xác thực đã hoạt động; không dùng phiên admin để đại diện cho các role.

Trong bài, người quản trị lab triển khai workload và chuẩn bị quyền nền tảng. Những người thử role chỉ thực hiện thao tác đã được cấp. Không gắn Secret nghiệp vụ hoặc token ServiceAccount tự động vào workload lab.

### 10.1. Manifest Deployment

Trong path `labs/runtime-access` của repository lab:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: access-demo
  namespace: access-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: access-demo
  template:
    metadata:
      labels:
        app: access-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - while true; do echo access-lab-heartbeat; sleep 10; done
          resources:
            requests:
              cpu: 5m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
```

Image mẫu có tag cụ thể trong danh sách official image; môi trường thực tế có thể dùng mirror/digest đã được quản trị xác minh. [Official BusyBox image metadata](https://raw.githubusercontent.com/docker-library/official-images/master/library/busybox).

Các cấu hình runtime giúp bài thực hành ít phụ thuộc vào quyền ghi filesystem hoặc credential. Chúng không biến exec thành một khả năng chỉ đọc theo nghĩa RBAC.

### 10.2. Project và Application lab

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: access-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: access-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: access-demo
  namespace: argocd
spec:
  project: access-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/runtime-access
  destination:
    server: https://kubernetes.default.svc
    namespace: access-lab
```

Thay repository bằng nguồn thật; namespace đích được cấp trước. Allow-list có cả những loại child cần quan sát trong mô hình lab.

Người quản trị lab commit/push, tạo project/Application, review và sync. Xác nhận Deployment/Pod chạy và log có chuỗi heartbeat trước khi dùng các danh tính thử quyền.

### 10.3. Khai báo ba role độc lập

Ví dụ phần policy dành riêng cho lab:

```yaml
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:lab-metadata, applications, get, access-lab/access-demo, allow
    p, role:lab-logs, applications, get, access-lab/access-demo, allow
    p, role:lab-logs, logs, get, access-lab/access-demo, allow
    p, role:lab-terminal, applications, get, access-lab/access-demo, allow
    p, role:lab-terminal, exec, create, access-lab/access-demo, allow
    g, org:lab-metadata-readers, role:lab-metadata
    g, org:lab-log-readers, role:lab-logs
    g, org:lab-terminal-operators, role:lab-terminal
```

Giá trị group phải khớp những danh tính lab đã chuẩn bị. Role mặc định trong ví dụ không có policy rộng bổ sung. Không ghi đè RBAC hệ thống dùng chung bằng đoạn rút gọn này.

## 11. Lab: kiểm chứng logs và exec riêng nhau

### 11.1. Xác minh danh tính trước mỗi nhóm kiểm tra

Dùng phiên/context riêng đã đăng nhập đúng nhóm, không bị token automation khác ghi đè. Đọc thông tin người dùng và hỏi quyền:

```bash
argocd account get-user-info
argocd account can-i get applications access-lab/access-demo
argocd account can-i get logs access-lab/access-demo
argocd account can-i create exec access-lab/access-demo
argocd account can-i delete applications access-lab/access-demo
argocd account can-i update applications access-lab/access-demo
```

`can-i` không thực hiện delete/update thật. [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Kỳ vọng theo role của lab:

| Role | Đọc app | Đọc logs | Mở exec | Xóa/sửa Application |
|---|---|---|---|---|
| lab-metadata | Cho phép | Từ chối | Từ chối | Từ chối |
| lab-logs | Cho phép | Cho phép | Từ chối | Từ chối |
| lab-terminal | Cho phép | Từ chối | Cho phép | Từ chối |

Nếu kết quả khác, điều tra quyền hiệu lực và danh tính trước khi thử runtime. Không bổ sung wildcard để ép bảng khớp.

### 11.2. Kiểm tra logs bằng role lab-logs

```bash
argocd app logs access-demo --container observer --tail 5
```

Ghi chuỗi heartbeat và việc role không có terminal. Lặp request logs dưới role metadata để kiểm tra từ chối theo policy, không cần mở một shell để chứng minh quyền logs đã đúng.

Nếu can-i cho phép nhưng không có log, kiểm tra Pod/container, trạng thái chạy, số dòng/thời gian truy vấn và quyền API Kubernetes của đường thực thi. Đừng coi mọi kết quả trống là lỗi RBAC.

### 11.3. Chuẩn bị terminal ở lớp nền tảng lab

Người quản trị xác minh feature flag, shell và quyền/kết nối Kubernetes theo đúng cách cài/version. Nếu feature chưa được cấp cho lab, kiểm chứng RBAC vẫn có giá trị nhưng chưa thể kết luận runtime terminal hoạt động.

Không cấp ClusterRole rộng cho người thử để bỏ qua một lỗi ở đường server. Quyền của chủ thể Argo CD và quyền identity server dùng xuống cluster là hai lớp riêng.

### 11.4. Kiểm tra terminal bằng role lab-terminal

Trong UI, mở đúng Application/Pod/container `observer` của lab và dùng những lệnh quan sát đơn giản:

```sh
id
pwd
echo terminal-lab-ok
exit
```

Ghi rằng phiên được mở và đóng đúng workload, không đọc environment/credential hoặc dữ liệu ngoài bài. Không sửa file, cài công cụ hay gây tải để kiểm chứng một quyền mở terminal.

Sau đó xác minh role logs/metadata không thể mở terminal qua đường tương ứng. Một nút UI không hiện chưa phải toàn bộ bằng chứng; đối chiếu kết quả quyền và response thực tế khi cần.

### 11.5. Thử object ngoài phạm vi bằng phép hỏi quyền

```bash
argocd account can-i get logs access-lab/another-app
argocd account can-i create exec another-project/access-demo
```

Mục tiêu là phát hiện việc vô tình mở phạm vi app/project. Không cần tạo hoặc truy cập workload của đội khác để thử giới hạn này.

## 12. Lab: kiểm tra quyền resource con mà không xóa workload thật

Chuẩn bị một policy thử nghiệm cục bộ hoặc role lab được quản trị review:

```csv
p, role:lab-pod-recycler, applications, get, access-lab/access-demo, allow
p, role:lab-pod-recycler, applications, delete//Pod/access-lab/*, access-lab/access-demo, allow
```

Tạo ma trận các request phải được xét khác nhau:

| Resource/action/object | Kỳ vọng của role |
|---|---|
| applications / delete//Pod/access-lab/access-demo-example / access-lab/access-demo | Cho phép theo pattern |
| applications / delete/apps/Deployment/access-lab/access-demo / access-lab/access-demo | Từ chối |
| applications / delete//Pod/another-lab/example / access-lab/access-demo | Từ chối |
| applications / delete / access-lab/access-demo | Từ chối |
| applications / update/apps/Deployment/access-lab/access-demo / access-lab/access-demo | Từ chối |

Dùng công cụ kiểm tra policy hoặc danh tính lab phù hợp, ví dụ:

```bash
argocd account can-i 'delete//Pod/access-lab/access-demo-example' applications access-lab/access-demo
argocd account can-i 'delete/apps/Deployment/access-lab/access-demo' applications access-lab/access-demo
argocd account can-i delete applications access-lab/access-demo
```

Tên Pod example chỉ dùng để xét matching; một kết quả can-i không chứng minh Pod đó tồn tại hoặc thuộc cây resource của app.

### Nếu cần thử xóa Pod runtime

Đây là bước bổ sung chỉ dành cho workload lab đã được chốt tác động. Ghi Pod/UID trước, kỳ vọng controller tạo Pod mới và khả năng gián đoạn của app một replica.

Không dùng force delete, không xóa Deployment và không dùng bài này để thao tác trên production. Sau thử nghiệm, đối chiếu Pod mới, Deployment còn nguyên và trạng thái đối soát.

Mục tiêu chính của bài đã được đáp ứng bằng ma trận không phá hủy; không cần phát sinh thao tác xóa thật chỉ để có ảnh chụp “thành công”.

### Kết thúc quyền lab

Thu hồi group/role hoặc credential tạm theo đường đã cấp, rồi kiểm chứng request mới. Đóng các phiên terminal và xác nhận trạng thái những kết nối liên quan theo cơ chế của hệ thống.

Ghi các resource lab còn tồn tại và owner thu hồi. Không nâng role quan sát thành role admin để dọn bài; việc thu hồi có thể do danh tính quản trị lab thực hiện đúng phạm vi.

## 13. Điều tra lỗi và duy trì quyền theo nhu cầu

| Quan sát | Điều cần đọc trước khi đổi quyền |
|---|---|
| Xem app được nhưng logs bị chặn | logs/get trên đúng object và quyền hiệu lực |
| Logs được phép nhưng trả trống | Container, thời gian/tail, Pod state và quyền API runtime |
| Exec bị từ chối | applications/get, exec/create và danh tính thực tế |
| Can-i exec cho phép nhưng terminal không mở | Feature flag, Pod/container, shell, transport và quyền Kubernetes |
| Terminal vào nhầm phạm vi dự kiến | Object identity, app grouping và những policy rộng khác |
| Chỉ muốn restart nhưng có thể sửa nhiều hơn | Action cụ thể so với update/action wildcard |
| Xóa Pod được và xóa Application cũng được | Inheritance, default/global role hoặc delete app được cấp từ đâu? |
| Live patch quay về nguồn cũ | Sync/self-heal và nguồn desired đã được cập nhật chưa? |
| Bỏ group mà còn phiên hoạt động | Claims/session/connection và quy trình kết thúc phiên |
| Policy bị phục hồi ngoài ý định | Nguồn Helm/Kustomize/GitOps đang sở hữu RBAC |

### Ghi bằng chứng đủ dùng

Giữ subject/role, Application, action, resource identity, thời điểm và kết quả. Không đính kèm token hay nội dung logs nhạy cảm chỉ để chứng minh người dùng có quyền.

Nếu cần theo dõi hành động terminal, xác minh hệ thống audit/ghi nhận thực sự thu thập được gì. Một event mở phiên không tự là bản ghi đầy đủ mọi câu lệnh và mọi dữ liệu trong phiên.

### Review khi ứng dụng thay đổi runtime

Một role exec từng được chấp thuận cho workload không có credential có thể cần được xem lại khi Pod được thêm Secret, ServiceAccount quyền cao hoặc đường truy cập dữ liệu mới.

Tương tự, việc gộp nhiều workload vào cùng Application có thể mở rộng phạm vi logs/exec dựa trên object app. Quyết định tổ chức Application cần được đánh giá cùng policy runtime access.

## 14. Kết quả cần đạt

Bạn cần chọn đúng khả năng quan sát hoặc thao tác cho từng nhiệm vụ, viết policy logs/exec riêng và kiểm tra update/delete resource con theo đúng action/object cùng cấu hình inheritance.

Quyền có phạm vi rõ vẫn cần được đối chiếu với runtime của workload, tổng policy và đường thực thi Kubernetes. Khi có ma trận kiểm chứng và cơ chế thu hồi phù hợp, đội vận hành có thể điều tra ứng dụng mà không phải cấp một tập quyền rộng chỉ để mọi thao tác trong UI đều sẵn có.