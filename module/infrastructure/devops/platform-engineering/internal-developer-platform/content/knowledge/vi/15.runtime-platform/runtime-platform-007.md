# Tách cấu hình ứng dụng khỏi cấu hình vận hành cụm dùng chung

Internal Developer Platform (IDP) cung cấp môi trường thực thi để các nhóm phát triển triển khai dịch vụ trên hạ tầng được quản lý tập trung. Trong một cluster Kubernetes dùng chung, nhiều service có thể cùng sử dụng node, network, storage, ingress, DNS, identity integration, observability agent và các thành phần nền tảng. Mỗi service cũng có cấu hình riêng như image, số replica, feature flag, endpoint dependency, timeout và giới hạn tài nguyên. Nếu hai nhóm cấu hình này bị trộn lẫn, một thay đổi nhỏ của ứng dụng có thể vô tình tác động tới toàn cluster; ngược lại, thay đổi vận hành cluster có thể làm ứng dụng ngừng hoạt động mà không có hợp đồng tương thích rõ ràng.

Tách cấu hình ứng dụng khỏi cấu hình vận hành cụm dùng chung là cách xác định ranh giới trách nhiệm, quyền thay đổi và vòng đời cho từng lớp cấu hình. Nhóm ứng dụng quản lý hành vi của service và những thuộc tính triển khai thuộc phạm vi service. Đội nền tảng quản lý cluster, add-on, network, storage, policy và năng lực dùng chung. IDP kết nối hai phía thông qua các capability và contract được công bố, để developer yêu cầu những gì ứng dụng cần mà không phải tự quản trị thành phần hạ tầng cấp cluster.

Sự phân tách này không chỉ là đặt file vào hai repository khác nhau. Nó cần schema cấu hình rõ ràng, quyền sở hữu có thể kiểm tra, quy trình GitOps, cơ chế promotion, thứ tự rollout, kiểm soát secret, policy và khả năng quan sát. Mục tiêu là để mỗi thay đổi được thực hiện ở đúng phạm vi, có thể review, rollback và truy vết.

## 1. Hai lớp cấu hình có mục đích khác nhau

Một hệ thống chạy trên cluster thường có nhiều lớp cấu hình. Có thể gom chúng thành hai nhóm chính:

**Application configuration** mô tả ứng dụng cần chạy như thế nào và hành vi của ứng dụng trong một môi trường cụ thể. Ví dụ: image version, command, replica count, environment variables, feature flags, timeout, connection reference, resource requests/limits và health probe.

**Shared cluster operations configuration** mô tả cluster và các dịch vụ nền tảng dùng chung được xây dựng, bảo vệ, mở rộng và vận hành ra sao. Ví dụ: Kubernetes version, CNI, CSI, ingress controller, DNS integration, node pool, cluster autoscaler, admission policy, cluster-wide observability agent và cơ chế identity federation.

| Thuộc tính | Cấu hình ứng dụng | Cấu hình vận hành cluster |
|---|---|---|
| Mục tiêu | Điều khiển hành vi và cách chạy của một service | Duy trì năng lực, bảo mật và độ tin cậy của cluster |
| Phạm vi ảnh hưởng | Một workload, service hoặc nhóm service | Một namespace, nhiều namespace hoặc toàn cluster |
| Owner chính | Application team/service owner | Platform engineering hoặc cluster operations |
| Nhịp thay đổi | Theo release và nhu cầu sản phẩm | Theo lịch vận hành, nâng cấp, capacity và policy |
| Cách review | Code review và test của service | Platform review, compatibility test và change control |
| Quyền thực thi | Deploy vào phạm vi được cấp | Thay đổi cluster/add-on và tài nguyên cấp cao |
| Rollback | Thường theo release hoặc revision của service | Có thể cần rollback theo cluster, node pool hoặc add-on |
| Rủi ro chính | Hành vi sai hoặc lỗi của một ứng dụng | Ảnh hưởng chéo và blast radius rộng |

Ranh giới này là ranh giới trách nhiệm, không nhất thiết là hai loại file tuyệt đối tách biệt. Một manifest Deployment chứa cấu hình workload nhưng được Kubernetes lưu trong API server của cluster. Điều quan trọng là ai sở hữu nội dung, ai được phép thay đổi và thay đổi đó ảnh hưởng tới phạm vi nào.

## 2. Phân loại cấu hình theo lớp

Để tránh nhầm lẫn, nên phân loại cấu hình theo đối tượng được điều khiển và vòng đời của nó.

### 2.1. Cấu hình ứng dụng

Những cấu hình thường thuộc application team:

- Image repository, image digest hoặc release version.
- Command, arguments và application-specific environment variables.
- Replica count hoặc autoscaling target trong giới hạn policy.
- Resource requests và limits của container.
- Liveness, readiness và startup probe.
- Feature flag, timeout, retry policy và concurrency của ứng dụng.
- Endpoint hoặc service binding tới dependency.
- ConfigMap/Secret reference theo contract được IDP cung cấp.
- Ingress route hoặc service exposure được yêu cầu qua API chuẩn.
- Pod labels và annotations phục vụ catalog, ownership và telemetry.

Application team có thể khai báo nhu cầu tài nguyên hoặc capability, nhưng không nhất thiết có quyền tự tạo node pool, thay đổi CNI hay cài cluster add-on.

### 2.2. Cấu hình vận hành cluster

Những cấu hình thường thuộc platform team:

- Kubernetes control plane version và node operating system.
- Node pool, instance type, taints, labels và autoscaler.
- CNI, network routing, cluster DNS và egress gateway.
- CSI driver, storage class và snapshot controller.
- Ingress controller, gateway controller và certificate integration.
- Service mesh control plane và cấu hình mặc định cấp cluster.
- Admission controller, Pod Security policy và policy engine.
- Cluster RBAC baseline, identity integration và audit settings.
- Metrics/logging/tracing agents và telemetry pipeline.
- Cluster autoscaler, node maintenance và upgrade strategy.
- Quota baseline, priority class và cấu hình scheduler.

Những thành phần này có thể phục vụ nhiều service. Thay đổi cần được đánh giá theo compatibility, capacity, blast radius và thứ tự rollout.

### 2.3. Cấu hình thuộc vùng giao tiếp

Một số cấu hình nằm ở ranh giới giữa hai nhóm. Ví dụ, application team muốn public một HTTP endpoint; platform team vận hành ingress controller, certificate issuer và gateway. Application team khai báo hostname, path và backend service theo contract; platform team duy trì controller, policy và chứng thư.

Tương tự, application team yêu cầu một database hoặc queue; platform team quản lý operator, cluster add-on hoặc dịch vụ cloud dùng chung. Ứng dụng chỉ nhận service binding, endpoint và secret reference được cấp. Nó không cần quyền quản trị operator hoặc backend storage.

Một nguyên tắc hữu ích là: application team khai báo nhu cầu và các thuộc tính riêng của service; platform team cung cấp capability, schema, giới hạn và cơ chế thực thi.

## 3. Xác định quyền sở hữu và ranh giới trách nhiệm

Nếu không có owner rõ ràng, cấu hình sẽ bị sửa bởi nhiều nhóm hoặc không ai chịu trách nhiệm khi có lỗi. IDP nên gắn owner với từng đối tượng cấu hình và từng capability.

| Đối tượng | Owner đề xuất | Người tiêu thụ |
|---|---|---|
| Application config và release values | Service owner | Deployment controller/runtime |
| Application image và build metadata | Application team | Registry và deployment pipeline |
| Namespace request và workload manifests | Application team theo policy | Kubernetes API |
| Namespace baseline, quota và default policy | Platform team | Các service trong namespace |
| CNI, CSI, ingress và DNS add-on | Platform team | Cluster workloads |
| Node pool và cluster autoscaler | Platform/cluster operations | Scheduler và workloads |
| Cluster RBAC baseline và admission | Platform/security | Developer và workload identities |
| Service binding contract | Platform capability owner | Application team |
| Secret value | Secret owner hoặc security-approved system | Workload được cấp quyền |
| Cluster upgrade plan | Platform operations | Tất cả workload trên cluster |

### 3.1. RACI tham khảo

RACI giúp phân biệt người thực hiện, người chịu trách nhiệm cuối cùng, người cần tham vấn và người cần được thông báo.

| Hoạt động | Application team | Platform team | Security | SRE/Operations |
|---|---|---|---|---|
| Thay feature flag và app timeout | A/R | I | C nếu liên quan policy | C |
| Cập nhật image và release | A/R | C | C | I |
| Cấp namespace theo profile | C | A/R | C | I |
| Nâng cấp Kubernetes | I | A/R | C | R/C |
| Thay CNI hoặc CSI | I | A/R | C | R/C |
| Thay cluster-wide admission policy | C | R | A/C | C |
| Cấu hình service binding | R | A/R theo capability | C | I |
| Xử lý incident do app config | A/R | C | I | R/C |
| Xử lý incident cluster-wide | C | A/R | C | R |

RACI thực tế cần phù hợp cơ cấu tổ chức. Một người hoặc một nhóm có thể đảm nhiệm nhiều vai trò, nhưng phải biết ai có quyền phê duyệt cuối cùng cho thay đổi có blast radius lớn.

### 3.2. Quyền sở hữu phải được thực thi

Ghi tên owner trong README hoặc YAML là chưa đủ. Quyền cần được thực thi qua:

- Repository permissions và CODEOWNERS.
- Kubernetes RBAC theo namespace và API group.
- Cloud IAM và workload identity.
- Policy engine kiểm tra resource type, namespace và field được phép.
- Admission control ngăn thay đổi cluster-scoped từ workload team.
- Approval rules cho production và shared infrastructure.
- Audit log liên kết actor, commit, pipeline và operation.

Developer có thể được phép tạo Deployment trong namespace của mình nhưng không được phép sửa ClusterRole, StorageClass, CRD hoặc cluster-wide NetworkPolicy. Cơ chế này giúp self-service vẫn an toàn khi số lượng team tăng.

## 4. Contract giữa ứng dụng và nền tảng

Ứng dụng không nên phụ thuộc vào chi tiết triển khai nội bộ của cluster. Nó nên tiêu thụ capability qua contract ổn định.

Một contract có thể định nghĩa:

- Tên capability và phiên bản API.
- Các trường request và response.
- Giá trị mặc định và giới hạn.
- Cách xác thực và phân quyền.
- SLA/SLO hoặc mức hỗ trợ.
- Cách xử lý lỗi và retry.
- Thời hạn deprecation.
- Tương thích ngược và quy trình nâng cấp.

Ví dụ, ứng dụng yêu cầu một endpoint HTTP thông qua resource route. Contract có thể cung cấp hostname, TLS mode và backend service name. Platform team có thể thay ingress controller hoặc gateway implementation mà không bắt từng ứng dụng sửa manifest, miễn là contract công bố không thay đổi.

### 4.1. Capability thay cho quyền quản trị cluster

Các capability thường được IDP công bố:

| Capability | Yêu cầu từ ứng dụng | Platform quản lý |
|---|---|---|
| HTTP exposure | Hostname, path, service port | Ingress/gateway, TLS, DNS, policy |
| Database binding | Engine, size profile, backup class | Operator/provider, network, backup, identity |
| Message queue | Queue/topic name, retention profile | Broker cluster, quota, authentication |
| Object storage | Bucket purpose, lifecycle profile | Storage account, encryption, IAM |
| Secret binding | Secret reference và access purpose | Secret manager, rotation, access policy |
| Observability | Service metadata và telemetry intent | Agent, collector, backend và retention |
| Autoscaling | Target metric và min/max replicas trong policy | HPA/VPA integration, cluster capacity |

Application team yêu cầu capability qua portal, API hoặc manifest. Platform team có thể thay cách triển khai phía sau mà không làm lộ các chi tiết như subnet ID, controller namespace hoặc credentials quản trị.

### 4.2. Version hóa contract

Contract cần có version và quy tắc thay đổi. Thêm trường tùy chọn có default hợp lý thường dễ tương thích hơn đổi ý nghĩa một trường đang dùng. Xóa field, đổi enum, đổi default hoặc siết giới hạn có thể là breaking change.

Khi contract thay đổi:

1. Công bố phiên bản và migration guide.
2. Kiểm tra consumer đang sử dụng.
3. Hỗ trợ giai đoạn chuyển tiếp nếu có breaking change.
4. Theo dõi adoption.
5. Ngừng phiên bản cũ sau thời hạn đã công bố.

Không nên để ứng dụng phụ thuộc vào field nội bộ của chart hoặc CRD do platform team có thể thay đổi mà không có compatibility promise.

## 5. Tổ chức repository và nguồn cấu hình chuẩn

Repository structure nên phản ánh ownership và vòng đời. Không có một cấu trúc duy nhất, nhưng cần tránh để app team và platform team cùng sửa một nguồn cấu hình mà không có quy tắc.

Một mô hình tham khảo:

~~~text
application-repo/
  src/
  Dockerfile
  deploy/
    base/
      deployment.yaml
      service.yaml
      configmap.yaml
    overlays/
      dev/
        kustomization.yaml
        values.yaml
      staging/
        kustomization.yaml
        values.yaml
      production/
        kustomization.yaml
        values.yaml

platform-config-repo/
  clusters/
    dev/
      cluster-addons/
      policies/
      namespaces/
    staging/
      cluster-addons/
      policies/
      namespaces/
    production/
      cluster-addons/
      policies/
      namespaces/
  capabilities/
    ingress/
    database/
    messaging/
  fleet/
    upgrade-waves/
    node-pools/
~~~

Application repository chứa code, build và cấu hình triển khai của service. Platform repository chứa cấu hình vận hành cluster, add-on, policy, capability implementation và fleet lifecycle. Một số tổ chức có thể dùng nhiều repository hoặc mono-repo; điều quan trọng là quyền sở hữu và pipeline được phân tách rõ.

### 5.1. Tách file không thay thế tách quyền

Đặt app config và cluster config trong hai folder khác nhau nhưng dùng chung một credential quản trị vẫn không tạo ra boundary. Cần kết hợp:

- CODEOWNERS hoặc reviewer theo đường dẫn.
- Branch protection và required checks.
- CI identity khác nhau cho application và platform pipeline.
- Backend state và cloud account/project tách theo phạm vi.
- Kubernetes RBAC theo namespace và cluster scope.
- Approval riêng cho thay đổi production hoặc cluster-wide.

### 5.2. Tránh sao chép cấu hình

Nếu mọi service tự copy cấu hình ingress, monitoring agent hoặc network policy, các bản sao sẽ lệch nhau. Platform nên cung cấp template, module hoặc capability version hóa. Application repository chỉ khai báo tham số thuộc service và reference tới capability đã được hỗ trợ.

Không nên để một chart platform chứa mọi giá trị riêng của từng ứng dụng. Tương tự, không nên đưa node pool, CNI hoặc cluster version vào values file của một service.

## 6. Ví dụ Kubernetes: workload config và cluster config

Kubernetes là ví dụ rõ về ranh giới giữa workload và cluster. Một Deployment, Service và ConfigMap có thể thuộc application team trong namespace được cấp. ClusterRole, CRD, StorageClass, CNI configuration và node pool thuộc phạm vi quản trị cluster.

### 6.1. Cấu hình workload thuộc ứng dụng

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: team-commerce
  labels:
    app.kubernetes.io/name: order-api
    platform.example/service-id: svc-order
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.internal/commerce/order-api@sha256:abc123
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: APP_ENV
              value: staging
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: order-database
                  key: connection-url
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          livenessProbe:
            httpGet:
              path: /live
              port: http
~~~

Manifest này mô tả workload và những nhu cầu của service. Nó không tự định nghĩa node pool, CNI hoặc ingress controller. Namespace, service account và secret phải được cấp theo contract và policy của nền tảng.

### 6.2. Cấu hình baseline thuộc nền tảng

Ví dụ ResourceQuota và LimitRange cho namespace có thể được quản lý bởi platform repository hoặc controller của IDP:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-commerce-quota
  namespace: team-commerce
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
~~~

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: team-commerce
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
~~~

Các giá trị chỉ là ví dụ. Quota thực tế cần được tính theo capacity cluster, số service, mức ưu tiên và nhu cầu đã thống nhất. Platform team chịu trách nhiệm áp dụng và điều chỉnh baseline; service owner khai báo requests/limits phù hợp với workload trong phạm vi quota.

### 6.3. Cluster-scoped configuration

Các đối tượng như ClusterRole, StorageClass, CustomResourceDefinition, node pool, CNI và cluster-wide admission policy thường có phạm vi rộng hơn namespace. Chúng nên được quản lý trong platform pipeline với review và quyền riêng. Không cấp quyền tạo hoặc sửa những đối tượng này cho application service account.

## 7. Cấu hình ứng dụng theo môi trường

Ứng dụng thường cần giá trị khác nhau giữa development, staging và production. Tuy nhiên, việc thay đổi giá trị môi trường không nên buộc build lại cùng một image nếu code và artifact không thay đổi.

Nên phân biệt:

- **Build-time configuration:** tham số thực sự cần trong quá trình build; nên giới hạn vì làm artifact phụ thuộc môi trường.
- **Deploy-time configuration:** replica, resource requests, probe, route và các thuộc tính gắn với deployment.
- **Runtime configuration:** feature flag, endpoint, timeout, business limit và hành vi có thể thay đổi khi service đang chạy.
- **Secret configuration:** credentials, token, certificate private key; cần secret manager và access control.
- **Platform binding:** tham chiếu tới capability do nền tảng cung cấp như database, queue, storage hoặc identity.

Một nguyên tắc hữu ích là build một artifact bất biến, sau đó đưa cấu hình phù hợp vào lúc deploy hoặc runtime. Điều này giúp cùng một image được kiểm thử và promote qua các môi trường.

### 7.1. Environment overlay

Kustomize hoặc Helm có thể dùng base configuration và overlay theo môi trường. Overlay chỉ nên chứa giá trị thay đổi hợp lệ theo service, chẳng hạn replica, hostname hoặc profile. Cấu hình cluster-wide vẫn thuộc platform repository.

Ví dụ values:

~~~yaml
application:
  name: order-api
  image:
    repository: registry.example.internal/commerce/order-api
    digest: sha256:abc123
  replicas: 3
  runtime:
    logLevel: info
    requestTimeout: 2s
  resources:
    requests:
      cpu: 250m
      memory: 256Mi
    limits:
      cpu: "1"
      memory: 1Gi
platformBindings:
  database:
    claim: order-database
  ingress:
    exposure: internal
    routeProfile: standard
~~~

Đây là hợp đồng minh họa giữa ứng dụng và IDP. Chart hoặc controller sẽ kiểm tra schema, giới hạn và quyền của caller trước khi tạo resource. Không nên để một giá trị do developer gửi có thể tự chọn privileged mode hoặc tắt policy bảo mật.

### 7.2. Không nhúng cấu hình môi trường vào image

Nếu build riêng image cho staging và production chỉ để thay endpoint hoặc log level, pipeline sẽ tạo nhiều artifact khó kiểm soát. Tốt hơn là giữ image bất biến và inject cấu hình lúc deploy/runtime.

Một số cấu hình có thể cần build-time như feature compile hoặc frontend public configuration. Khi đó phải công bố rõ vì thay đổi sẽ tạo artifact mới và cần promotion lại.

## 8. ConfigMap, Secret và cách ứng dụng nhận cấu hình

Trong Kubernetes, ConfigMap phù hợp với dữ liệu cấu hình không bí mật; Secret hoặc external secret integration dùng cho dữ liệu nhạy cảm. Tuy nhiên, Kubernetes Secret mặc định không nên được xem là một kho bí mật hoàn chỉnh nếu chưa cấu hình encryption at rest, RBAC và quy trình quản lý phù hợp.

### 8.1. Cấu hình không bí mật

ConfigMap có thể được mount thành file hoặc đưa vào environment variables. Hai cách có semantics cập nhật khác nhau:

- Environment variables thường chỉ được đọc khi container khởi động; thay đổi ConfigMap không tự cập nhật process đang chạy.
- Volume mount có thể được cập nhật theo cơ chế kubelet, nhưng ứng dụng phải đọc lại file và xử lý reload.
- Một số ứng dụng cần restart có kiểm soát để nhận cấu hình mới.

IDP và deployment pipeline nên định nghĩa rõ thay đổi config có trigger rollout hay cần runtime reload. Không nên giả định mọi service đều tự reload an toàn.

### 8.2. Secret

Secret nên được lấy từ secret manager hoặc cơ chế external secrets đã được platform phê duyệt. Application manifest chỉ tham chiếu secret name/key hoặc binding ID. Secret value không nên nằm trong Git, values file, ticket hoặc log.

Quy trình secret cần xác định:

- Ai là owner và ai được đọc.
- Cách tạo và rotation.
- Thời hạn và cách thu hồi.
- Cách workload nhận secret.
- Hành vi khi secret thay đổi.
- Audit truy cập.
- Cách xử lý khi secret bị lộ.

### 8.3. Runtime config và reload

Với cấu hình cần thay đổi mà không deploy image mới, ứng dụng có thể đọc từ config service hoặc mounted file. Cần có schema validation, version, audit, rollout strategy và rollback.

Một config update không hợp lệ có thể làm service không khởi động hoặc thay đổi hành vi ngoài ý muốn. Nên validate trước khi publish, hỗ trợ canary hoặc gradual rollout và giữ phiên bản cấu hình trước đó để rollback.

## 9. GitOps và nguồn sự thật cho từng lớp

GitOps dùng Git làm nguồn khai báo mong muốn và controller liên tục đối chiếu trạng thái cluster với cấu hình đã được phê duyệt. Trong mô hình tách lớp, có thể có application delivery pipeline và platform operations pipeline riêng.

**Application GitOps** quản lý workload manifests, release values, service route request và runtime config thuộc service. **Platform GitOps** quản lý cluster add-ons, policies, namespaces baseline, node pools, storage/network capabilities và fleet configuration.

Hai pipeline có thể chạy độc lập nhưng cần contract để phối hợp. Ví dụ platform pipeline phải cài ingress controller và cấp gateway class trước khi application pipeline tạo route sử dụng capability đó.

### 9.1. Thứ tự bootstrap và triển khai

Một thứ tự phổ biến:

1. Cluster foundation: network, identity, control plane và node pools.
2. Cluster add-ons: CNI/CSI integration, DNS, ingress/gateway, metrics/logging agents.
3. Platform policy: admission, RBAC baseline, quota, network policy defaults.
4. Tenant namespace và service bindings.
5. Application workloads.
6. Application-specific config và route.

Thứ tự thực tế phụ thuộc kiến trúc. Một số controller có thể được cài sau cluster bootstrap; một số capability được tạo theo từng service. Cần định nghĩa dependency rõ để GitOps không liên tục báo lỗi vì resource nền tảng chưa sẵn sàng.

### 9.2. Drift và reconciliation

Nếu một người sửa trực tiếp cluster ngoài GitOps, trạng thái thực tế sẽ khác desired state. Controller có thể phát hiện và reconcile theo policy. Với cluster config, cần hạn chế thao tác thủ công vì một thay đổi có thể ảnh hưởng nhiều service.

Không phải mọi drift đều nên tự động revert ngay. Trong incident, operator có thể áp dụng hotfix tạm thời. Hệ thống cần ghi nhận exception, thời hạn, owner và kế hoạch đưa thay đổi trở lại nguồn chuẩn.

### 9.3. Tách pipeline và identity

Application pipeline không nên dùng credentials có quyền sửa cluster add-ons. Platform pipeline không cần quyền sửa source code hoặc business config của mọi service.

Nên dùng:

- Workload identity riêng cho mỗi pipeline.
- RBAC theo namespace cho app deployment.
- Cluster-scoped role chỉ cho platform operations.
- Approval và protected branch cho cluster-wide changes.
- Environment-specific credentials hoặc federation.
- Audit log liên kết commit, actor, pipeline run và operation.

## 10. Rollout cấu hình ứng dụng và cấu hình cluster

Hai loại thay đổi có blast radius khác nhau nên cần quy trình rollout khác nhau.

| Loại thay đổi | Cách rollout phù hợp | Kiểm soát chính |
|---|---|---|
| Feature flag hoặc runtime value | Config rollout, canary hoặc gradual update | Validation, owner, rollback |
| App image và deployment values | Rolling/canary/blue-green deployment | Health checks, SLO, release approval |
| Namespace quota hoặc policy | Rollout theo tenant/namespace | Capacity, exception và impact analysis |
| Ingress controller hoặc service mesh | Canary theo cluster hoặc node pool | Compatibility và traffic health |
| CNI/CSI hoặc Kubernetes version | Upgrade wave, maintenance window | Conformance, backup và recovery |
| Cluster-wide admission policy | Shadow/audit mode rồi enforce theo giai đoạn | False positive và exception |

### 10.1. Compatibility trước khi rollout

Trước khi nâng cấp platform capability, cần biết consumer nào đang sử dụng. Ví dụ, thay đổi ingress controller có thể ảnh hưởng annotation, TLS behavior, timeout hoặc routing. Thay đổi CNI có thể ảnh hưởng network policy, IP allocation hoặc node restart.

Quy trình nên:

1. Thu thập inventory consumer từ catalog và cluster.
2. Kiểm tra contract/version đang được dùng.
3. Chạy conformance và integration test trên cluster thử nghiệm.
4. Rollout theo canary hoặc upgrade wave.
5. Theo dõi lỗi và SLO của workload.
6. Dừng rollout nếu có tín hiệu bất thường.
7. Rollback hoặc forward-fix theo runbook.

### 10.2. Tránh thay đổi cluster trong release của ứng dụng

Một deployment application nên được kiểm soát như một release service. Nâng cấp cluster add-on nên có change window và kế hoạch riêng, trừ trường hợp security fix khẩn cấp. Khi hai thay đổi lớn xảy ra đồng thời, việc xác định nguyên nhân lỗi trở nên khó hơn.

Nếu bắt buộc phối hợp, release plan cần nêu rõ dependency và thứ tự: platform capability được nâng cấp và xác minh trước, sau đó application mới chuyển sang contract mới.

## 11. Bảo vệ cluster dùng chung

Cluster dùng chung cần nhiều lớp bảo vệ vì workload của các nhóm có mức tin cậy và mức quan trọng khác nhau.

### 11.1. Namespace và RBAC

Namespace tạo ranh giới tổ chức và scope cho nhiều policy. RBAC nên giới hạn developer vào namespace/team được giao. Không cấp quyền đọc secret toàn cluster hoặc sửa ClusterRole cho service account của ứng dụng.

### 11.2. Admission policy

Admission policy có thể kiểm tra:

- Container image đến từ registry được phép.
- Không dùng privileged container nếu không có ngoại lệ.
- Không mount hostPath tùy tiện.
- Resource requests/limits được khai báo.
- Security context và runAsUser phù hợp.
- Labels/annotations bắt buộc cho ownership và cost allocation.
- Namespace, service account và secret reference hợp lệ.
- Pod không dùng host network hoặc host PID ngoài policy.

Policy cần có chế độ audit hoặc dry-run trước khi enforce để phát hiện workload cũ có thể bị chặn. Ngoại lệ phải có owner, lý do, phạm vi và thời hạn.

### 11.3. Network và identity boundary

Network policy mặc định deny có thể giới hạn luồng east-west giữa namespace. Workload identity giúp service chỉ nhận quyền tới dependency cần thiết. Không nên coi namespace là ranh giới đủ mạnh cho workload không tin cậy nếu cluster chưa được harden và các shared component có quyền rộng.

### 11.4. Resource isolation

ResourceQuota, LimitRange, requests/limits, priority class và node placement giúp giảm noisy neighbor. Platform team cần theo dõi capacity tổng thể và tránh đặt quota cao hơn nhiều so với capacity có thể phục vụ.

## 12. Cấu hình autoscaling: trách nhiệm ở đâu?

Autoscaling là ví dụ thường gây nhầm lẫn giữa ứng dụng và cluster.

- Application team hiểu tải và latency của service, nên đề xuất metric, target, min/max replicas và behavior phù hợp.
- Platform team cung cấp metric pipeline, HPA/VPA support, cluster autoscaler, node pool và guardrail.
- SRE/operations theo dõi capacity, saturation và tác động lên các workload khác.

Ứng dụng có thể khai báo HPA trong namespace nếu được phép. Nhưng nó không nên tự thay đổi cluster autoscaler hoặc cấu hình node pool. Một HPA tăng replica không tạo ra node capacity nếu cluster không còn khả năng mở rộng.

Quy trình cần kết hợp app-level scaling với cluster-level capacity planning. HPA target quá thấp có thể tạo nhiều pod; cluster autoscaler phản ứng chậm có thể gây pending pods; quota thấp có thể ngăn scale dù node còn trống.

## 13. Quản lý thay đổi và cấu hình nhạy cảm

Mọi cấu hình cần được phân loại theo mức độ nhạy cảm và tác động:

| Loại cấu hình | Ví dụ | Kiểm soát |
|---|---|---|
| Public/non-sensitive | Log level, display name | Review và schema validation |
| Operational | Timeout, replica, resource profile | Owner review, test và rollout |
| Security-sensitive | Network allow-list, RBAC, Pod security | Platform/security approval |
| Secret | Password, token, private key | Secret manager, access audit, rotation |
| Cluster-critical | CNI, CSI, control plane, admission | Change management, canary, recovery plan |

Không lưu secret trong Git hoặc plan artifact công khai. Không đưa private key hoặc token vào annotation, ConfigMap hay log. Khi secret bị lộ, cần thu hồi credential, rotation, kiểm tra access history và đánh giá các bản sao có thể còn tồn tại.

### 13.1. Policy và approval theo blast radius

Thay đổi application config trong một service staging có thể chỉ cần review của service owner. Thay đổi network policy trong namespace production có thể cần platform/security review. Nâng cấp CNI hoặc cluster version cần đánh giá toàn bộ workload và có maintenance plan.

Approval nên dựa trên:

- Phạm vi tài nguyên bị ảnh hưởng.
- Mức criticality và môi trường.
- Thay đổi quyền hoặc security boundary.
- Khả năng rollback.
- Mức độ tương thích với consumer.
- Thời gian và mức độ gián đoạn dự kiến.

## 14. Quan sát và truy vết cấu hình

Khi xảy ra lỗi, đội vận hành cần biết service đang chạy image nào, cấu hình nào, profile nào và cluster capability version nào. Nếu thiếu metadata, khó phân biệt lỗi do app release hay do platform rollout.

Mỗi workload nên có metadata liên kết:

- Service ID và system ID.
- Environment ID và namespace.
- Owner team.
- Application release/image digest.
- Application config revision hoặc checksum.
- Platform profile/capability version.
- Cluster ID và region.
- Git commit, pipeline run và operation ID.

Không ghi giá trị secret vào metadata hoặc telemetry. Chỉ ghi version/reference hoặc checksum an toàn.

### 14.1. Metrics và signals

Application team theo dõi:

- Request rate, error rate và latency.
- Saturation của process, thread pool và connection pool.
- Crash/restart, readiness và liveness.
- Config reload failures.
- Feature flag evaluation hoặc dependency errors.

Platform team theo dõi:

- Node capacity, pending pods và scheduling latency.
- API server health và admission latency.
- CNI/CSI errors, DNS latency và ingress health.
- Cluster autoscaler activity.
- Add-on version và conformance.
- Policy denials, quota pressure và cross-namespace traffic findings.

Khi có incident, correlation ID và revision metadata giúp liên kết application release với platform change.

## 15. Ví dụ end-to-end: ứng dụng yêu cầu capability database

Giả sử team Commerce phát triển order-api và cần PostgreSQL cho staging.

**Bước 1: Application team khai báo nhu cầu.** Service manifest chỉ nêu database capability, engine, size profile, backup class và môi trường. Nhóm không khai báo subnet, node pool hoặc quyền quản trị cluster.

**Bước 2: IDP kiểm tra contract.** Nền tảng xác minh service owner, quota, data classification, environment policy và quyền yêu cầu database.

**Bước 3: Platform capability xử lý.** Database platform controller hoặc provider adapter chọn backend phù hợp, tạo database, network access, backup policy và identity binding.

**Bước 4: Cấp service binding.** IDP đăng ký endpoint và secret reference trong secret manager, sau đó cung cấp binding name cho namespace của order-api.

**Bước 5: Application deploy.** Application pipeline triển khai image và cấu hình app tham chiếu tới binding. Nó không cần quyền thay đổi database operator hoặc cluster storage driver.

**Bước 6: Verify.** Health check xác nhận ứng dụng kết nối được database. Catalog ghi quan hệ service-resource và owner.

**Bước 7: Nâng cấp nền tảng.** Platform team nâng database operator hoặc CSI driver qua quy trình riêng, kiểm thử tương thích và rollout theo wave. Application team chỉ cần thay đổi nếu contract hoặc version capability yêu cầu.

~~~mermaid
sequenceDiagram
    participant App as Application Team
    participant IDP as Internal Developer Platform
    participant Platform as Platform Capability
    participant Cluster as Shared Cluster
    participant Secret as Secret Manager
    App->>IDP: Request PostgreSQL capability
    IDP->>IDP: Validate owner, quota and policy
    IDP->>Platform: Create database binding
    Platform->>Cluster: Apply approved platform resources
    Platform->>Secret: Create scoped credential
    Secret-->>IDP: Secret reference
    Platform-->>IDP: Endpoint and binding metadata
    IDP-->>App: Database service binding
    App->>Cluster: Deploy order-api using binding
    Cluster-->>App: Workload becomes Ready
~~~

Ví dụ cho thấy ứng dụng khai báo capability và tiêu thụ binding; nền tảng sở hữu cách capability được cung cấp và vận hành trên cluster.

## 16. Những anti-pattern thường gặp

- **Một repository chứa mọi thứ nhưng không có ownership:** mọi nhóm có thể sửa cả app config lẫn cluster config.
- **Application pipeline dùng cluster-admin:** một lỗi pipeline hoặc credential leak có thể ảnh hưởng toàn cluster.
- **Nhúng node pool hoặc CNI vào values của service:** ứng dụng phụ thuộc vào chi tiết vận hành và có thể thay đổi phạm vi cluster.
- **Mỗi service tự cài ingress controller hoặc metrics agent:** tạo nhiều bản triển khai và xung đột tài nguyên dùng chung.
- **Platform team quản lý cả business feature flags:** thay đổi sản phẩm bị nghẽn qua đội nền tảng.
- **Không có contract cho capability:** service phụ thuộc vào annotation hoặc field nội bộ không được version hóa.
- **Build image riêng cho từng môi trường:** khó chứng minh artifact đã test chính là artifact được phát hành.
- **Dùng ConfigMap cho secret:** thông tin nhạy cảm có thể bị đọc qua quyền không phù hợp.
- **Thay cluster add-on cùng lúc với nhiều app release:** khó khoanh vùng nguyên nhân khi có lỗi.
- **Reconcile drift không có exception:** hotfix trong incident bị ghi đè.
- **Không theo dõi consumer trước platform upgrade:** thay đổi cluster làm hỏng workload không được chuẩn bị.
- **Coi namespace là security boundary tuyệt đối:** bỏ qua kernel, node, control plane và quyền cluster-scoped.

## 17. Checklist tách cấu hình

Trước khi đưa một capability hoặc service vào vận hành, hãy kiểm tra:

- [ ] Mỗi trường cấu hình có owner và nguồn sự thật rõ ràng.
- [ ] Application config chỉ điều khiển phạm vi service được cấp.
- [ ] Cluster config chỉ được thay đổi qua platform workflow.
- [ ] Contract giữa app và platform có schema, version và compatibility rule.
- [ ] Repository và CODEOWNERS phản ánh đúng trách nhiệm.
- [ ] Application pipeline không có cluster-admin hoặc quyền provider rộng.
- [ ] Platform pipeline dùng workload identity và approval phù hợp.
- [ ] Secrets nằm trong secret manager và có rotation/audit.
- [ ] ConfigMap/Secret reload semantics đã được xác định.
- [ ] Platform capabilities có version và deprecation policy.
- [ ] GitOps dependencies và bootstrap order đã rõ.
- [ ] Cluster-wide changes có canary, upgrade wave và rollback/recovery plan.
- [ ] Workload có metadata revision để truy vết app và platform version.
- [ ] Có metrics riêng cho app health và cluster health.
- [ ] Drift và emergency exception có owner, audit và expiry.

## 18. Lộ trình triển khai

IDP có thể thực hiện việc tách cấu hình theo các giai đoạn:

1. **Kiểm kê cấu hình:** thu thập manifest, Helm values, Terraform, cluster add-ons, scripts và pipeline hiện tại.
2. **Phân loại theo owner:** đánh dấu application, platform, shared capability, secret và cluster-critical config.
3. **Xác định contract:** chuẩn hóa schema, defaults, versioning, giới hạn và cách request capability.
4. **Tách quyền:** thiết lập repository permission, RBAC, IAM và workload identity theo phạm vi.
5. **Tổ chức GitOps:** tạo application delivery flow và platform operations flow có dependency rõ.
6. **Chuẩn hóa runtime config:** dùng immutable artifact, environment overlay và secret reference.
7. **Áp dụng policy:** ngăn app team sửa cluster-scoped resource và kiểm tra workload theo baseline.
8. **Thiết lập rollout:** canary, upgrade wave, maintenance window và rollback cho platform changes.
9. **Bổ sung observability:** liên kết app revision, config revision, platform capability version và cluster.
10. **Đánh giá định kỳ:** đo số thay đổi cross-team, thời gian chờ, policy violations, failed rollouts và incident blast radius.

Nên bắt đầu với một capability có ranh giới rõ như ingress hoặc database binding. Chuẩn hóa contract và quyền trước, sau đó tách pipeline và repository theo nhu cầu. Mở rộng từng capability giúp giảm rủi ro và tạo ví dụ chuẩn cho các nhóm khác áp dụng.

## 19. Kết luận

Tách cấu hình ứng dụng khỏi cấu hình vận hành cụm dùng chung giúp mỗi nhóm kiểm soát đúng phần trách nhiệm của mình. Application team quản lý image, runtime behavior, deployment values và service-specific configuration. Platform team quản lý cluster, add-on, network, storage, identity baseline, policy và capability dùng chung. IDP kết nối hai phía qua contract ổn định, service binding và workflow có phân quyền.

Khi ownership được thực thi trong repository, pipeline, IAM và Kubernetes RBAC; khi GitOps tách application delivery khỏi platform operations; và khi rollout được điều phối theo blast radius, các nhóm có thể phát hành ứng dụng độc lập hơn mà vẫn giữ cluster dùng chung an toàn, nhất quán và có thể vận hành.
