# Kiểm tra schema và tính tương thích của khai báo trước khi áp dụng

## Vì sao phải kiểm tra trước khi áp dụng?

Một tệp YAML có thể đúng cú pháp nhưng vẫn không phải là một khai báo Kubernetes hợp lệ. Chẳng hạn, trường **replica** viết nhầm thành **replicas**, một giá trị số được đặt trong dấu nháy khiến kiểu dữ liệu không đúng, hoặc **apiVersion** không còn được cluster hỗ trợ. Những lỗi này có thể khiến API server từ chối đối tượng, làm pipeline triển khai thất bại hoặc khiến workload không đạt trạng thái mong muốn.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách khai báo workload để điều phối container trên cluster. Trước khi áp dụng, cần kiểm tra ba lớp:

1. **Cú pháp và cấu trúc:** YAML có phân tích được không, các trường có đúng kiểu và đúng vị trí không?
2. **Schema và quy tắc API:** API server có nhận đúng loại tài nguyên, phiên bản API, trường bắt buộc và giá trị được phép không?
3. **Tính tương thích với cluster đích:** cluster có phục vụ API đó, có CRD và dependency cần thiết, có chấp nhận chính sách admission, quyền truy cập và giới hạn tài nguyên liên quan không?

Kiểm tra thành công giúp giảm lỗi do khai báo. Nó chưa chứng minh Pod chắc chắn được lập lịch, image chắc chắn tải được hoặc ứng dụng chắc chắn hoạt động. Những điều kiện ở thời điểm chạy cần được kiểm tra ở các bước triển khai và vận hành tiếp theo.

## 1. Phân biệt cú pháp, schema, ngữ nghĩa và khả năng chạy

Các lớp kiểm tra có phạm vi khác nhau:

| Lớp kiểm tra | Kiểm tra điều gì? | Ví dụ lỗi |
|---|---|---|
| Cú pháp YAML | Cấu trúc tài liệu, thụt lề, dấu phân cách và kiểu dữ liệu YAML | Thụt lề sai, dấu hai chấm thiếu hoặc chuỗi không được đóng |
| Schema Kubernetes | Tên trường, vị trí, kiểu, trường bắt buộc và giá trị được định nghĩa trong API | Viết **spec.replica** thay vì **spec.replicas**; đặt chuỗi vào trường số |
| Validation ngữ nghĩa | Quan hệ giữa các trường và quy tắc của loại tài nguyên | Selector của Deployment không khớp nhãn trong Pod template |
| Admission và chính sách cluster | Quy tắc do admission plugin, policy hoặc webhook của cluster áp dụng | Pod vi phạm chính sách bảo mật hoặc namespace vượt ResourceQuota |
| Điều kiện vận hành | Tài nguyên và dependency thực tế tại thời điểm chạy | Không có node đủ tài nguyên, không kéo được image hoặc PVC không bind được |

Một trình phân tích YAML chỉ xác nhận được lớp đầu tiên. Một schema validator có thể kiểm tra nhiều trường ở lớp thứ hai, nhưng nếu dùng schema không khớp phiên bản cluster thì kết quả có thể sai lệch. API server của cluster đích là nguồn kiểm tra quan trọng nhất cho schema và các quy tắc admission mà cluster đang thực thi.

## 2. Xác định API và phiên bản mà cluster hỗ trợ

Mỗi đối tượng Kubernetes được xác định bởi ít nhất ba thông tin:

- **apiVersion:** nhóm và phiên bản API, ví dụ **apps/v1** hoặc **v1**.
- **kind:** loại đối tượng, ví dụ **Deployment**, **Service** hoặc **ConfigMap**.
- **metadata:** tên, namespace, nhãn và các thông tin định danh khác.

Không nên lấy **apiVersion** từ một ví dụ cũ rồi mặc định rằng cluster hiện tại vẫn hỗ trợ. Kubernetes phát triển API theo phiên bản; một số API beta có thể bị thay thế hoặc loại bỏ sau các lần nâng cấp. Hãy kiểm tra trực tiếp API được cluster công bố.

~~~bash
# Xem phiên bản client và cluster
kubectl version

# Liệt kê các API group/version mà API server phục vụ
kubectl api-versions

# Xem các resource thuộc API group apps
kubectl api-resources --api-group=apps

# Xem schema của Deployment theo API version cụ thể
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain deployment.spec.strategy --api-version=apps/v1
~~~

**kubectl api-resources** cho biết resource nào được API server công bố, tên đầy đủ, API group, phạm vi namespace và tên viết tắt. **kubectl explain** tra cứu cấu trúc trường dựa trên schema API mà kubectl lấy từ cluster. Khi kiểm tra một khai báo, cần tra đúng resource và API version của khai báo đó.

Ví dụ, Deployment chuẩn hiện dùng **apps/v1**. Nếu manifest dùng một API version không được cluster phục vụ, API server thường trả lỗi không nhận diện được resource hoặc không tìm thấy endpoint API tương ứng. Sửa đúng phiên bản API là cần thiết trước khi kiểm tra sâu hơn.

Phiên bản kubectl cũng cần tương thích với phiên bản kube-apiserver theo chính sách version skew của Kubernetes. Một client quá cũ có thể không hiểu trường mới; client quá mới có thể gửi yêu cầu không phù hợp với cluster cũ. Trong pipeline, nên cố định phiên bản kubectl theo môi trường triển khai và kiểm tra phiên bản cluster trước khi nâng cấp công cụ.

## 3. Đọc schema để kiểm tra cấu trúc khai báo

Schema mô tả hình dạng hợp lệ của một đối tượng API. Với workload, schema xác định các trường như **spec.replicas**, **spec.selector**, **spec.template**, **spec.strategy** và các trường lồng nhau trong Pod specification.

Ví dụ, một phần schema của Deployment có thể được tìm hiểu bằng:

~~~bash
kubectl explain deployment.spec
kubectl explain deployment.spec.template.spec.containers
kubectl explain deployment.spec.template.spec.containers.resources
kubectl explain deployment.spec.template.spec.containers.readinessProbe
~~~

Khi đọc schema, chú ý các điểm sau:

- **Tên và vị trí trường:** trường phải xuất hiện đúng cấp trong cây đối tượng. **resources** thuộc container; **replicas** thuộc Deployment spec.
- **Kiểu dữ liệu:** số nguyên, chuỗi, boolean, object, list và map không thể thay thế tùy ý cho nhau.
- **Trường bắt buộc:** một số loại tài nguyên cần có selector, template hoặc trường định danh hợp lệ.
- **Giá trị cho phép:** enum, định dạng cổng, protocol, quantity tài nguyên và các ràng buộc riêng của API.
- **Trường đã bị loại bỏ:** trường từng có trong API cũ có thể không còn được chấp nhận ở phiên bản mới.

Ví dụ lỗi thường gặp:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replica: 3 # Sai tên trường; schema dùng "replicas"
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
~~~

Khai báo trên có thể là YAML hợp lệ, nhưng **replica** không phải trường đúng của Deployment. Nếu không bật kiểm tra trường nghiêm ngặt, một số trường không nhận diện được có thể bị cảnh báo hoặc bị bỏ qua tùy API server và cấu hình. Khi đó, người vận hành có thể tưởng rằng đã yêu cầu ba bản sao trong khi cấu hình thực tế không thể hiện điều đó.

Một ví dụ khác là khai báo sai kiểu:

~~~yaml
spec:
  replicas: "3" # Chuỗi; trường replicas cần giá trị số nguyên
~~~

Việc đặt dấu nháy quanh **3** làm giá trị YAML trở thành chuỗi. Không nên dựa vào việc một công cụ có thể tự chuyển đổi kiểu trong một trường hợp cụ thể; hãy khai báo đúng kiểu theo schema.

## 4. Kiểm tra phía client và phía API server

Kubernetes hỗ trợ dry-run để thử xử lý yêu cầu mà không lưu thay đổi vào cluster. Có hai chế độ cần phân biệt.

### Client-side dry-run

~~~bash
kubectl apply --dry-run=client -f workload.yaml
~~~

Chế độ này xử lý ở phía kubectl, không gửi yêu cầu tạo hoặc cập nhật đối tượng tới API server. Nó hữu ích để kiểm tra một số lỗi cục bộ và luồng tạo manifest, nhưng không thể xác nhận đầy đủ API version, schema hiện tại, quyền truy cập hay admission policy của cluster đích. Kết quả client-side dry-run không thay thế kiểm tra phía server.

### Server-side dry-run

~~~bash
kubectl apply --dry-run=server --validate=strict -f workload.yaml
~~~

Lệnh này gửi yêu cầu tới API server với cờ dry-run. API server thực hiện các bước xử lý request có thể áp dụng cho dry-run, gồm xác thực API, kiểm tra schema, defaulting, validation và admission; thay đổi không được lưu bền vững vào etcd. Đây là cách kiểm tra phù hợp hơn trước khi áp dụng manifest lên chính cluster đích.

Chế độ **--validate=strict** yêu cầu từ chối các trường không được nhận diện hoặc sai cấu trúc theo khả năng field validation của server. Các chế độ field validation thường gặp:

| Chế độ | Hành vi |
|---|---|
| **strict** | Từ chối request nếu có trường không nhận diện hoặc không đúng cấu trúc |
| **warn** | Chấp nhận request nếu các validation khác đạt, đồng thời trả cảnh báo về trường không hợp lệ |
| **ignore** | Bỏ qua cảnh báo field validation; trường không nhận diện có thể bị loại bỏ theo quy tắc API |

Với kiểm tra trước triển khai, nên dùng strict để phát hiện lỗi chính tả và trường không tương thích sớm. Hãy đọc toàn bộ cảnh báo và lỗi do API server trả về; không xem một lệnh kết thúc thành công là bằng chứng rằng mọi điều kiện vận hành đã được thỏa mãn.

Có thể xem đối tượng sau khi API server xử lý và áp dụng các giá trị mặc định:

~~~bash
kubectl apply --dry-run=server --validate=strict -f workload.yaml -o yaml
~~~

Đầu ra này hữu ích để quan sát cách server diễn giải đối tượng, nhưng vẫn chỉ là kết quả dry-run. Không có đối tượng nào được lưu để controller xử lý.

### Admission webhook và dry-run

Server-side dry-run đi qua các bước admission phù hợp, vì vậy có thể phát hiện chính sách do admission controller hoặc webhook thực hiện. Tuy nhiên, webhook phải khai báo hỗ trợ dry-run thông qua trường **sideEffects** với giá trị phù hợp như **None** hoặc **NoneOnDryRun**. Nếu webhook có side effect không tương thích với dry-run, API server có thể từ chối request.

Dry-run không được dùng để kích hoạt tác vụ bên ngoài như gửi thông báo, tạo tài nguyên ngoài cluster hoặc ghi dữ liệu vào hệ thống khác. Webhook và hệ thống tích hợp phải tuân thủ hợp đồng dry-run để việc kiểm tra không gây side effect.

## 5. Kiểm tra tính tương thích với cluster đích

Một manifest đúng schema vẫn có thể không tương thích với môi trường triển khai. Tính tương thích cần được kiểm tra trên nhiều phương diện.

### API version và tính năng

- API group/version phải được API server phục vụ.
- Trường được sử dụng phải tồn tại trong phiên bản Kubernetes đích.
- Một số tính năng phụ thuộc feature gate hoặc cấu hình của bản phân phối.
- API beta cũ có thể đã bị thay thế hoặc loại bỏ sau nâng cấp.
- Phiên bản kubectl phải nằm trong phạm vi tương thích với kube-apiserver.

Không nên chỉ kiểm tra manifest trên cluster phát triển rồi giả định cluster staging hoặc production có cùng API. Các môi trường có thể chạy phiên bản Kubernetes khác nhau hoặc cài đặt những extension khác nhau.

### Custom Resource Definition (CRD)

Các tài nguyên như **Deployment** được Kubernetes tích hợp sẵn; những tài nguyên mở rộng như **Certificate**, **IngressRoute** hoặc tài nguyên do tổ chức tự định nghĩa có thể đến từ CRD. Trước khi áp dụng custom resource, cần xác nhận:

1. CRD tương ứng đã được cài đặt trên cluster.
2. CRD đang phục vụ đúng group/version và kind trong manifest.
3. Schema của CRD mô tả đúng trường và kiểu dữ liệu đang dùng.
4. Conversion webhook, nếu có, đang sẵn sàng cho các phiên bản được khai báo.
5. Controller/operator chịu trách nhiệm xử lý custom resource đã được cài đặt và hoạt động.

Có thể kiểm tra CRD và schema của custom resource bằng:

~~~bash
kubectl get crd
kubectl api-resources --api-group=example.io
kubectl explain widgets --api-version=example.io/v1
~~~

Tên **widgets** và API group **example.io** trong ví dụ cần được thay bằng resource thực tế. Nếu CRD chưa tồn tại, server-side dry-run của custom resource sẽ không thể xác thực như một loại API đã đăng ký. Hãy cài CRD và chờ API discovery cập nhật trước khi kiểm tra custom resource. Việc dry-run một CRD không làm CRD được lưu, nên không thể giả định custom resource trong cùng lượt dry-run đã nhìn thấy loại mới.

Với CRD, schema OpenAPI v3 và các quy tắc validation như CEL có thể kiểm tra cấu trúc và ràng buộc của custom resource. Cần kiểm tra schema đúng với phiên bản CRD đang cài đặt. Một schema không đầy đủ hoặc cấu hình bảo toàn trường tùy ý có thể khiến một số lỗi không được phát hiện theo cách mong đợi.

### Dependency của workload

Workload thường tham chiếu đến các đối tượng hoặc dịch vụ khác. Ví dụ:

| Dependency | Điều cần xác minh |
|---|---|
| Namespace | Namespace đích đã tồn tại hoặc được tạo ở bước trước |
| ServiceAccount | Tên tài khoản được Pod tham chiếu đã tồn tại và có quyền cần thiết |
| Secret và ConfigMap | Đúng tên, đúng namespace, có các key mà container yêu cầu |
| PersistentVolumeClaim | PVC đã tồn tại hoặc có thể được provision theo StorageClass |
| StorageClass | StorageClass được tham chiếu có trên cluster và provisioner hoạt động |
| CRD và operator | API mở rộng và controller xử lý custom resource đã sẵn sàng |
| Service | Selector, port và targetPort phù hợp với Pod template |

Server-side dry-run không lưu đối tượng, vì vậy một manifest tạo Namespace hoặc CRD ở chế độ dry-run không làm đối tượng đó xuất hiện để làm dependency cho request tiếp theo. Khi kiểm tra một tập manifest có quan hệ phụ thuộc, hãy xác định thứ tự cài đặt thực tế và bảo đảm dependency đã tồn tại ở cluster đích.

### Admission policy, RBAC và quota

Cluster có thể áp dụng Pod Security Admission, ResourceQuota, LimitRange, ValidatingAdmissionPolicy hoặc admission webhook riêng. Một workload có thể đúng schema nhưng bị từ chối do policy của namespace hoặc tổ chức.

Người thực hiện triển khai cũng cần quyền RBAC phù hợp. Có thể kiểm tra một số quyền trước:

~~~bash
kubectl auth can-i create deployments.apps -n demo
kubectl auth can-i patch deployments.apps -n demo
kubectl auth can-i create services -n demo
~~~

Thay **demo** bằng namespace đích. Server-side dry-run gửi request thật tới API server nên cũng chịu kiểm tra xác thực và authorization của request đó. Tuy nhiên, quyền áp dụng tài nguyên và quyền đọc các tài nguyên liên quan có thể khác nhau; hãy xác nhận đúng quyền mà pipeline sẽ dùng.

ResourceQuota và LimitRange có thể từ chối đối tượng hoặc áp dụng giá trị mặc định, ví dụ giới hạn tổng CPU/bộ nhớ hoặc yêu cầu container khai báo requests/limits. Kiểm tra namespace và policy trước khi áp dụng giúp phân biệt lỗi khai báo với giới hạn của môi trường.

### Trường bất biến và trạng thái đang tồn tại

Một số trường không thể thay đổi sau khi đối tượng được tạo. Ví dụ, **spec.selector** của Deployment là trường bất biến. Manifest có thể hợp lệ khi tạo mới nhưng bị từ chối khi cập nhật Deployment đang tồn tại nếu selector thay đổi.

Đây là lý do cần kiểm tra manifest với cluster đích có trạng thái hiện tại tương ứng. Kiểm tra trên một cluster trống có thể không phát hiện xung đột cập nhật với tài nguyên đang chạy.

## 6. Ví dụ kiểm tra một Deployment và Service

Giả sử cần triển khai dịch vụ web trong namespace **demo**. Manifest sau khai báo Deployment có ba bản sao và Service nội bộ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
  labels:
    app: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

Trước khi kiểm tra, cần bảo đảm namespace **demo** đã tồn tại. Nếu chưa có, hãy tạo namespace trong một bước được kiểm soát và xác minh nó đã xuất hiện trên cluster đích.

Thực hiện các bước sau:

~~~bash
# 1. Xác nhận API và schema cơ bản
kubectl api-versions
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain service.spec --api-version=v1

# 2. Gửi yêu cầu dry-run tới API server, từ chối trường không hợp lệ
kubectl apply --dry-run=server --validate=strict -f web.yaml

# 3. Xem kết quả server đã xử lý và áp dụng default
kubectl apply --dry-run=server --validate=strict -f web.yaml -o yaml

# 4. So sánh khai báo với trạng thái hiện tại
kubectl diff -f web.yaml
~~~

Ở ví dụ này, Deployment selector và Pod template cùng dùng nhãn **app: web**; Service cũng chọn Pod bằng nhãn đó. Port của Service trỏ tới cổng có tên **http** trong container. Nếu đổi nhãn ở Pod template nhưng quên cập nhật selector hoặc Service selector, schema vẫn có thể hợp lệ nhưng ứng dụng có thể không được quản lý hoặc không nhận lưu lượng như dự định. Đây là ví dụ cho thấy kiểm tra schema phải đi cùng kiểm tra quan hệ giữa các đối tượng.

**kubectl diff** giúp xem thay đổi dự kiến so với tài nguyên hiện có. Lệnh này không áp dụng thay đổi. Nếu diff cho thấy trường bất biến bị thay đổi hoặc một đối tượng sắp bị thay thế, hãy đánh giá tác động trước khi triển khai.

## 7. Quy trình preflight trước khi áp dụng

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Xác định môi trường đích.** Chọn đúng kube-context và namespace; kiểm tra phiên bản cluster để tránh chạy nhầm môi trường.
2. **Kiểm tra manifest.** Phân tích YAML, kiểm tra tên trường, kiểu dữ liệu, tài liệu nhiều đối tượng và các giá trị bắt buộc.
3. **Kiểm tra API discovery.** Xác nhận API group/version, kind, CRD và tính năng cần dùng có trên cluster.
4. **Tra schema.** Dùng **kubectl explain** để xác minh trường lồng nhau, kiểu dữ liệu và quy tắc của resource.
5. **Kiểm tra server-side dry-run ở chế độ strict.** Gửi manifest tới đúng cluster đích để API server thực hiện validation và admission mà không lưu thay đổi.
6. **Kiểm tra dependency và quyền.** Xác nhận namespace, ServiceAccount, Secret, ConfigMap, PVC, StorageClass, CRD, RBAC, quota và policy.
7. **Xem diff.** So sánh manifest với trạng thái hiện tại, chú ý trường bất biến, thay đổi image, selector, tài nguyên và cấu hình bảo mật.
8. **Áp dụng theo quy trình triển khai.** Chỉ sau khi các kiểm tra cần thiết đạt mới thực hiện apply; sau đó theo dõi rollout và trạng thái workload.

Sơ đồ quy trình:

~~~mermaid
flowchart TD
    A[Manifest YAML] --> B[Kiểm tra cú pháp và cấu trúc]
    B --> C{YAML hợp lệ?}
    C -- Không --> X[Sửa manifest]
    X --> B
    C -- Có --> D[Kiểm tra API discovery và schema]
    D --> E{API và schema tương thích?}
    E -- Không --> X
    E -- Có --> F[Server-side dry-run strict]
    F --> G{API server chấp nhận?}
    G -- Không --> X
    G -- Có --> H[Kiểm tra dependency, RBAC, quota và policy]
    H --> I{Preflight đạt?}
    I -- Không --> X
    I -- Có --> J[Review diff và tác động]
    J --> K[Áp dụng theo quy trình]
    K --> L[Theo dõi rollout và runtime]
~~~

Trong CI/CD, các bước kiểm tra có thể được tự động hóa. Cần chạy kiểm tra server-side với credential và context tương ứng môi trường đích; kiểm tra trên cluster phát triển không thay thế kiểm tra trên staging hoặc production nếu phiên bản, CRD hay policy khác nhau. Pipeline cũng nên lưu lại log validation và diff để người review hiểu vì sao một thay đổi được chấp nhận.

## 8. Những gì dry-run không thể bảo đảm

Server-side dry-run rất hữu ích nhưng có giới hạn rõ ràng:

- Không lưu tài nguyên, không tạo Deployment thật và không kích hoạt controller để tạo Pod.
- Không chứng minh scheduler sẽ tìm được node có đủ CPU, bộ nhớ, topology hoặc thiết bị cần thiết.
- Không tải image để xác nhận registry, tag, chứng thực hay kiến trúc image.
- Không chứng minh PVC sẽ bind hoặc volume sẽ mount thành công tại node.
- Không kiểm tra đầy đủ khả năng kết nối mạng, DNS, Service endpoint hay NetworkPolicy ở thời điểm chạy.
- Không xác nhận ứng dụng khởi động thành công, vượt qua probe hoặc xử lý được lưu lượng thực tế.
- Không thể kiểm tra dependency chỉ được tạo bởi một request dry-run trước đó vì request trước không lưu đối tượng.

Do đó, preflight là cổng kiểm tra chất lượng khai báo. Sau khi apply, vẫn cần theo dõi rollout, Pod events, logs, readiness và endpoint để xác nhận trạng thái thực tế.

## 9. Đọc lỗi validation và chọn hướng xử lý

| Dấu hiệu hoặc thông báo | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **no matches for kind** hoặc không tìm thấy API | API version sai, CRD chưa cài hoặc resource không được phục vụ | Kiểm tra **kubectl api-versions**, **kubectl api-resources** và CRD |
| **unknown field** | Sai chính tả, trường đã bị loại bỏ hoặc schema không hỗ trợ | Tra **kubectl explain**, dùng đúng tên trường và API version |
| **cannot unmarshal** hoặc sai kiểu | Chuỗi/số/boolean/object được khai báo không đúng kiểu | Sửa kiểu dữ liệu YAML theo schema |
| **field is immutable** | Cập nhật trường không cho phép thay đổi sau khi tạo | Đánh giá tạo resource mới hoặc thiết kế lại cập nhật theo quy trình an toàn |
| **Forbidden** | Người dùng hoặc service account thiếu RBAC | Kiểm tra identity và quyền trên đúng namespace/resource |
| **exceeded quota** | Namespace vượt ResourceQuota | Kiểm tra quota và requests/limits; điều chỉnh theo chính sách được duyệt |
| Admission webhook từ chối | Manifest vi phạm policy hoặc webhook không chấp nhận dry-run | Đọc message từ webhook, kiểm tra policy và cấu hình sideEffects |
| Custom resource không được nhận diện | CRD chưa có hoặc version/kind không được phục vụ | Cài đúng CRD, kiểm tra served version và đợi API discovery cập nhật |

Không nên xử lý lỗi bằng cách xóa trường hoặc chuyển sang **--validate=ignore** chỉ để lệnh chạy qua. Trước hết phải hiểu vì sao server từ chối. Bỏ qua validation có thể làm mất trường khi API server xử lý đối tượng hoặc che giấu lỗi cấu hình khiến workload hoạt động khác dự kiến.

## 10. Tự kiểm tra mức độ hiểu

1. Một YAML parse thành công có đủ chứng minh Deployment hợp lệ không? **Không.** Cần kiểm tra schema, quy tắc API, admission và tính tương thích với cluster.
2. **kubectl apply --dry-run=client** có xác nhận được admission policy của cluster đích không? **Không.** Lệnh client-side không gửi request tới API server.
3. Vì sao nên dùng **--dry-run=server --validate=strict**? **Vì API server đích có thể kiểm tra API version, schema, validation và admission; strict giúp phát hiện trường không nhận diện hoặc sai cấu trúc.**
4. Một custom resource chưa được nhận diện dù YAML đúng. Cần kiểm tra gì? **CRD đã được cài chưa, group/version/kind có được phục vụ không và schema có khớp không.**
5. Server-side dry-run thành công có chứng minh Pod sẽ chạy không? **Không.** Scheduler, image registry, storage, mạng và sức khỏe ứng dụng chỉ có thể được xác nhận qua các kiểm tra vận hành phù hợp.
6. Vì sao phải kiểm tra diff trên cluster đích? **Vì trạng thái hiện có có thể làm phát sinh xung đột cập nhật, trường bất biến hoặc tác động khác với việc tạo mới.**

Kiểm tra schema và tính tương thích giúp biến manifest thành một thay đổi có thể đánh giá trước khi áp dụng. Người vận hành cần biết API server đang hỗ trợ gì, dùng dry-run strict trên đúng cluster, xác minh dependency và policy, rồi xem diff để hiểu tác động. Khi các bước này đạt, việc apply sẽ có cơ sở rõ ràng hơn; rollout và kiểm tra runtime tiếp tục xác nhận workload thực sự hoạt động như mong muốn.
