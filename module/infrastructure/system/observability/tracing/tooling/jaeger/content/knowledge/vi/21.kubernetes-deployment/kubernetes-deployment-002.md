# Triển khai Jaeger v2 bằng Helm chart phù hợp phiên bản

Helm giúp đóng gói các Kubernetes resources cần cho Jaeger thành một release có thể cài đặt, cấu hình, nâng cấp và rollback. Tuy nhiên, một Helm chart có tên Jaeger không tự động tương thích với mọi Jaeger release. Chart version, application version, image tag, cấu trúc cấu hình Jaeger v2, storage backend và phiên bản Kubernetes phải được đối chiếu trước khi triển khai.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector. Cấu hình pipeline, receiver, processor, exporter, extension và storage của nó có thể khác đáng kể so với các chart được xây dựng cho Jaeger v1 hoặc Jaeger Operator cũ. Nếu chart chỉ tạo một Jaeger v1 all-in-one deployment, việc đổi image sang Jaeger v2 không đủ để biến chart đó thành chart tương thích. Các template, ConfigMap, ports, probes, service và storage wiring cũng phải phù hợp với ứng dụng mới.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung trình bày cách chọn chart phù hợp, kiểm tra Chart version và App version, xác minh image và values schema, triển khai Jaeger v2 trên Kubernetes, cấu hình OTLP và storage, quản lý Secret, kiểm thử release, nâng cấp và rollback có kiểm soát.

## 1. Helm chart, application version và image version

Một Helm chart có nhiều phiên bản cần phân biệt:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Chart version | Phiên bản của gói Helm và templates | 1.8.2 |
| appVersion | Phiên bản ứng dụng mà chart hướng tới | 2.23.0 |
| Image tag | Phiên bản container image thực sự chạy | 2.23.0 |
| Image digest | Định danh bất biến của image artifact | sha256:... |
| Kubernetes version | Phiên bản API/runtime của cluster | 1.xx |

Chart version và appVersion không nhất thiết có cùng số. Chart có thể thay đổi template mà không thay đổi Jaeger app; Jaeger có thể phát hành phiên bản mới mà chart chưa được cập nhật. Một số chart cho phép override image tag, do đó appVersion trong Chart.yaml không đảm bảo image thực tế đang chạy đúng phiên bản đó.

Khi triển khai, cần ghi nhận ít nhất chart name, chart version, appVersion, image repository, image tag/digest và Kubernetes version. Không chỉ nhìn tên release hoặc tên chart để kết luận Jaeger đang chạy bản nào.

### 1.1. Vì sao chart cũ có thể không phù hợp Jaeger v2?

Chart dành cho Jaeger v1 có thể chứa:

- Cấu trúc cấu hình command-line flags cũ.
- ConfigMap theo schema v1.
- Service ports hoặc container ports không khớp.
- Readiness/liveness probes dùng endpoint không còn phù hợp.
- Deployment topology giả định all-in-one, collector/query riêng hoặc agent daemonset cũ.
- Environment variables và storage wiring theo phiên bản trước.
- Jaeger Operator CRD hoặc custom resource không còn tương ứng.
- RBAC, ServiceAccount và security context không phù hợp với image mới.

Jaeger v2 sử dụng pipeline và component model dựa trên OpenTelemetry Collector. Vì vậy, phải kiểm tra chart có hỗ trợ Jaeger v2 và cấu hình của release mục tiêu hay không. Không dùng một chart v1 rồi chỉ sửa image tag.

### 1.2. Chọn chart theo bằng chứng tương thích

Trước khi chọn chart, xác nhận:

1. Chart được phát hành từ repository hoặc OCI registry đáng tin cậy.
2. Tài liệu chart ghi rõ Jaeger v2 release được hỗ trợ.
3. appVersion hoặc image defaults khớp release mục tiêu.
4. Templates tạo đúng command, config file và ports cần thiết.
5. Values schema có thể cấu hình storage, OTLP, probes, resources và security.
6. Chart có release notes và lịch sử bảo trì.
7. Chart hỗ trợ Kubernetes version của cluster.
8. Chart không kéo theo Jaeger Operator/CRD cũ nếu deployment không sử dụng.
9. Có quy trình nâng cấp và rollback đã được kiểm thử.

Nếu chưa có chart upstream tương thích với release cần chạy, có thể duy trì chart nội bộ hoặc chart đã được tổ chức kiểm định. Khi đó, owner phải chịu trách nhiệm theo dõi thay đổi Jaeger v2, cập nhật templates và kiểm thử chart theo từng release.

## 2. Xác định chart repository và phiên bản

Chart có thể được phân phối qua Helm repository truyền thống hoặc OCI registry. Cách thêm repository phụ thuộc nguồn phát hành; luôn lấy URL từ tài liệu chính thức hoặc repository được tổ chức phê duyệt.

### 2.1. Khám phá chart repository

Với Helm repository:

~~~bash
helm repo add jaeger <documented-helm-repository-url>
helm repo update
helm search repo jaeger --versions
~~~

Với OCI registry, dùng chart reference theo tài liệu của publisher:

~~~bash
helm show chart oci://<registry>/<namespace>/<chart> --version <chart-version>
~~~

Không tự suy đoán URL repository hoặc chart name từ tên dự án. Một repository có thể chứa nhiều chart khác nhau, ví dụ chart ứng dụng, chart operator hoặc chart phụ trợ.

### 2.2. Đọc Chart.yaml và metadata

Kiểm tra:

~~~bash
helm show chart <chart-reference> --version <chart-version>
~~~

Xác minh:

- name.
- version.
- appVersion.
- kubeVersion nếu chart khai báo.
- dependencies.
- maintainers và sources.
- annotations hoặc metadata về support.

Nếu chart khai báo kubeVersion, so sánh với cluster. Nếu không khai báo, vẫn phải kiểm tra Kubernetes APIs mà templates sử dụng. Trường appVersion chỉ là metadata; xác minh image tag trong values và rendered manifest.

### 2.3. Đọc values mặc định

~~~bash
helm show values <chart-reference> --version <chart-version>
~~~

Đọc toàn bộ values để hiểu:

- image.repository, image.tag và image.pullPolicy.
- command/args.
- configuration hoặc configMap.
- service ports và protocols.
- ingress/gateway.
- resources và replicas.
- probes.
- securityContext và podSecurityContext.
- serviceAccount/RBAC.
- persistence/PVC nếu chart hỗ trợ.
- storage credentials.
- nodeSelector, affinity và tolerations.
- network policy và monitoring integration.

Không sao chép một values.yaml từ blog hoặc chart version khác mà không so sánh schema. Một key bị đổi tên hoặc bị bỏ qua có thể khiến Helm cài thành công nhưng ứng dụng chạy với cấu hình mặc định ngoài dự kiến.

## 3. Đối chiếu Jaeger v2 với chart

Chart phù hợp phải tạo được đúng cấu hình runtime Jaeger v2. Kiểm tra các lớp sau:

### 3.1. Container image và entrypoint

Image phải là Jaeger v2 distribution được chọn. Kiểm tra repository, tag/digest, architecture và entrypoint. Một chart có thể đặt command hoặc args riêng để chạy binary/config cũ. Nếu chart override entrypoint, cần xác minh command đó hợp lệ với image v2.

Không dựa vào appVersion để xác nhận container. Render manifest rồi đọc image field của Deployment/StatefulSet thực tế.

### 3.2. Cấu hình pipeline

Jaeger v2 configuration dựa trên component model của OpenTelemetry Collector. Cấu hình triển khai có thể gồm:

- Receivers để nhận OTLP.
- Processors để batch, enrich hoặc xử lý span.
- Exporters để ghi trace tới storage.
- Extensions cho health, authentication hoặc storage integration.
- Service pipelines nối receiver, processor và exporter.
- Query components để phục vụ truy vấn theo cấu hình Jaeger.

Tên component, schema và thành phần có sẵn phụ thuộc Jaeger release/distribution. Không giả định mọi Collector Contrib component đều nằm trong Jaeger image. Nếu cần connector hoặc processor không có trong distribution, phải chọn cách triển khai đã được kiểm chứng, chẳng hạn Collector Contrib riêng.

Chart cần cho phép mount hoặc render file cấu hình đúng schema. Kiểm tra ConfigMap được mount vào đúng path và command của container đọc chính file đó.

### 3.3. Service ports

Đối chiếu receiver và service ports:

- OTLP/gRPC thường dùng cổng 4317.
- OTLP/HTTP thường dùng cổng 4318.
- Jaeger Query/UI dùng endpoint và port được cấu hình trong release.
- Health/metrics endpoints có thể có port riêng.

Các số cổng trên là quy ước phổ biến, không thay thế cấu hình thực tế. Service port, targetPort, container listener, NetworkPolicy và Ingress phải khớp nhau. Không expose receiver OTLP ra Internet nếu không có xác thực, TLS và kiểm soát truy cập phù hợp.

### 3.4. Probes và graceful shutdown

Probe phải kiểm tra trạng thái phù hợp của Jaeger v2 process và component cần thiết. Không dùng endpoint health của chart cũ nếu image mới không cung cấp endpoint đó.

- startupProbe cho thời gian khởi động và tải cấu hình.
- readinessProbe ngăn gửi traffic khi receiver/query chưa sẵn sàng.
- livenessProbe phát hiện process bị kẹt theo tiêu chí phù hợp.
- terminationGracePeriodSeconds dành thời gian đóng listener và flush dữ liệu nếu ứng dụng hỗ trợ.

Probe quá gắt có thể làm pod restart liên tục khi storage chậm. Probe quá lỏng có thể để traffic đi vào pod chưa sẵn sàng.

## 4. Chuẩn bị cluster Kubernetes

Trước khi cài Jaeger, kiểm tra cluster và namespace:

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
kubectl create namespace observability
~~~

Nếu namespace đã tồn tại, không cần tạo lại. Xác nhận quyền triển khai và policy của cluster.

### 4.1. Quyền và admission policy

Kiểm tra:

- Người triển khai có quyền tạo Deployment, Service, ConfigMap, Secret và PVC không.
- Pod Security Admission hoặc policy engine có chặn securityContext không.
- Có yêu cầu image registry allowlist hoặc signature verification không.
- Namespace có ResourceQuota/LimitRange không.
- NetworkPolicy mặc định có deny traffic không.
- ServiceAccount có đúng quyền tối thiểu không.

Chart có thể render resource hợp lệ nhưng bị admission controller từ chối khi tạo. Kiểm tra events sau khi Helm install.

### 4.2. Capacity và scheduling

Tính toán CPU/memory requests và limits theo throughput, số span, batch size, storage latency và số replica. Xác nhận node có capacity và topology phù hợp. Collector/Jaeger thường chịu tải tăng theo traffic; không đặt requests quá thấp chỉ để pod dễ schedule.

Với workload cần ổn định, cân nhắc topology spread, anti-affinity và disruption budget theo khả năng của chart. Không nhân replicas nếu pipeline chứa stateful processing mà chưa thiết kế routing phù hợp.

### 4.3. Storage backend

Jaeger v2 có thể dùng storage backend được release và distribution hỗ trợ. Trong production, xác định backend ngoài tiến trình Jaeger, khả năng mở rộng, authentication, TLS, retention và backup.

Chart có thể triển khai Jaeger process mà không triển khai database. Không mặc định cài chart Jaeger là đã có storage production-ready. Nếu chart có dependency storage, kiểm tra rõ đó là thành phần thử nghiệm hay production và ai chịu trách nhiệm vận hành.

## 5. Thiết kế values theo môi trường

Tách values theo môi trường để quản lý thay đổi:

~~~text
deploy/
  jaeger/
    values-common.yaml
    values-dev.yaml
    values-staging.yaml
    values-production.yaml
~~~

Giữ các thiết lập dùng chung trong common values và override riêng theo môi trường. Không đưa password, token, private key hoặc credentials vào values file commit Git.

### 5.1. Ví dụ values minh họa

Cấu trúc dưới đây chỉ minh họa các ý cần cấu hình. Tên key phải đối chiếu với values schema của chart được chọn; không phải mọi chart đều dùng cùng schema:

~~~yaml
image:
  repository: cr.jaegertracing.io/jaegertracing/jaeger
  tag: "2.23.0"
  pullPolicy: IfNotPresent

replicaCount: 2

service:
  type: ClusterIP
  ports:
    otlpGrpc: 4317
    otlpHttp: 4318
    query: 16686

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 2Gi

podSecurityContext:
  runAsNonRoot: true

securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true

terminationGracePeriodSeconds: 30
~~~

Không áp dụng nguyên đoạn values này nếu chart không định nghĩa các key tương ứng. Một số chart dùng object khác, có thể cần config block riêng hoặc không hỗ trợ replicaCount như ví dụ.

### 5.2. Tách cấu hình Jaeger v2

Giữ cấu hình Jaeger v2 thành file riêng hoặc values block được chart hỗ trợ. Ví dụ cấu trúc logic:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  # Khai báo exporter storage theo backend và Jaeger release thực tế.

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [<configured-storage-exporter>]
~~~

Đây là khung minh họa, không phải file cấu hình hoàn chỉnh để chạy. Thay exporter bằng storage component được Jaeger v2 release hỗ trợ; bổ sung extension/query component và service pipeline theo tài liệu tương ứng. Không để placeholder trong cấu hình production.

### 5.3. Quản lý cấu hình theo version

Mỗi lần nâng chart hoặc Jaeger, lưu:

- Chart version.
- appVersion.
- Image tag/digest.
- Values đã áp dụng.
- Config schema/version.
- Kubernetes version.
- Storage backend/version.
- Release notes và quyết định thay đổi.

Pin chart version trong lệnh cài đặt và pipeline CI/CD. Tránh tham chiếu chart mới nhất mà không có review.

## 6. Quản lý Secret và thông tin xác thực

Không lưu credentials trong values.yaml, ConfigMap, command line hoặc Git. Dùng Kubernetes Secret được tạo từ quy trình bảo mật, External Secrets hoặc workload identity theo nền tảng.

Một số chart cho phép tham chiếu Secret hiện có. Kiểm tra values schema để biết cách inject biến môi trường, mount file hoặc secure settings.

Ví dụ tạo Secret từ file cục bộ:

~~~bash
kubectl create secret generic jaeger-storage-auth \
  --namespace observability \
  --from-file=credentials=./storage-credentials
~~~

File credentials phải được bảo vệ và không commit vào repository. Trong CI/CD, dùng secret store của pipeline hoặc workload identity; tránh in giá trị Secret trong logs.

### 6.1. Quyền truy cập

Cấp quyền tối thiểu cho Jaeger:

- Đọc/ghi storage theo chức năng.
- Đọc Secret cần thiết trong namespace nếu chart yêu cầu.
- Không cấp quyền cluster-admin cho Jaeger workload.
- Tách service account của Jaeger và automation deploy.
- Giới hạn Query UI/API theo network và identity.

Nếu dùng external storage, xác nhận TLS và authentication từ pod tới backend. Không tắt certificate verification để vượt qua lỗi cấu hình.

## 7. Cài đặt release với chart version đã pin

Sau khi xác minh chart reference, chart version, values và config, có thể render trước:

~~~bash
helm template jaeger <chart-reference> \
  --namespace observability \
  --version <chart-version> \
  -f values-common.yaml \
  -f values-staging.yaml \
  > rendered-jaeger.yaml
~~~

Đọc rendered manifest để kiểm tra:

- Image repository/tag/digest.
- Deployment/StatefulSet và replicas.
- ConfigMap và mount path.
- Container command/args.
- Service ports và targetPorts.
- Probes.
- Resources và security context.
- Secret references.
- Ingress/NetworkPolicy.
- PVC và storage class nếu có.

Sau khi review, cài đặt:

~~~bash
helm upgrade --install jaeger <chart-reference> \
  --namespace observability \
  --version <chart-version> \
  -f values-common.yaml \
  -f values-staging.yaml \
  --wait \
  --timeout 10m
~~~

Trong pipeline production, cân nhắc dùng --atomic để Helm tự rollback khi upgrade thất bại trong thời gian chờ. Hiểu rõ phạm vi rollback và hook behavior của chart trước khi bật. Không dùng --create-namespace nếu namespace đã được quản lý riêng bởi nền tảng mà không có quy ước cho phép.

### 7.1. Xem trạng thái release

~~~bash
helm list -n observability
helm status jaeger -n observability
helm get values jaeger -n observability
helm get manifest jaeger -n observability
~~~

So sánh values đã lưu với manifest thực tế. Lệnh helm get values mặc định có thể hiển thị user-supplied values; dùng tùy chọn phù hợp nếu cần xem computed values. Không gửi output có Secret hoặc dữ liệu nhạy cảm vào ticket công khai.

## 8. Kiểm tra sau cài đặt

### 8.1. Kiểm tra Kubernetes resources

~~~bash
kubectl get pods,deployments,services -n observability -o wide
kubectl get events -n observability --sort-by=.lastTimestamp
kubectl describe pod <jaeger-pod> -n observability
~~~

Xác nhận:

- Pod Ready.
- Không có CrashLoopBackOff hoặc OOMKilled.
- Image đúng tag/digest.
- ConfigMap và Secret mount thành công.
- Service có endpoints.
- Probe không thất bại.
- Resource usage trong giới hạn.
- Events không có admission hoặc scheduling error.

### 8.2. Kiểm tra logs

~~~bash
kubectl logs deployment/<jaeger-deployment> -n observability
~~~

Đọc startup logs để xác nhận config được parse, receiver bind đúng port, storage connection thành công và query component khởi động. Nếu chart tạo nhiều container hoặc sidecar, kiểm tra container cụ thể.

Không chỉ dựa vào trạng thái Pod Running. Một process có thể chạy nhưng pipeline thiếu exporter, receiver chưa được nối vào traces pipeline hoặc storage write đang lỗi.

### 8.3. Kiểm tra service endpoints

~~~bash
kubectl get svc,endpoints,endpointslices -n observability
~~~

Xác nhận Service selector trỏ đúng pod, targetPort trùng listener và endpoint có địa chỉ Ready. Nếu ứng dụng không gửi được OTLP, kiểm tra cả DNS và NetworkPolicy từ namespace ứng dụng.

### 8.4. Kiểm tra OTLP end-to-end

Tạo một workload test có instrumentation OpenTelemetry và gửi một số request. Kiểm tra:

1. SDK export thành công tới OTLP endpoint.
2. Collector/Jaeger receiver nhận span.
3. Pipeline xử lý không drop ngoài dự kiến.
4. Storage exporter ghi dữ liệu.
5. Jaeger Query tìm được trace.
6. Trace có service.name, span tree, timestamps và status đúng.

Một port mở không chứng minh trace đã vào storage. Cần xác minh bằng TraceId hoặc service/operation/time range trong Jaeger UI/Query.

### 8.5. Kiểm tra Query UI/API exposure

Nếu dùng Ingress hoặc Gateway:

- TLS certificate hợp lệ.
- Authentication được bật.
- Query UI/API không bị expose công khai ngoài dự kiến.
- Path prefix và rewrite đúng.
- Backend service/port đúng.
- NetworkPolicy giới hạn nguồn truy cập.
- CORS và proxy headers đúng nếu có browser client.

Giữ OTLP receiver ở mạng nội bộ hoặc bảo vệ bằng TLS/authentication và policy phù hợp. Query UI có thể chứa dữ liệu vận hành nhạy cảm, cần kiểm soát truy cập.

## 9. Cấu hình Ingress và network

Ingress chỉ nên phục vụ Query UI/API nếu chart và kiến trúc cần. OTLP receiver thường được truy cập nội bộ qua ClusterIP hoặc gateway riêng; không dùng cùng public route cho mọi protocol nếu không có thiết kế rõ.

Một số điều cần kiểm tra:

- Ingress controller hỗ trợ protocol cần thiết.
- gRPC có cấu hình HTTP/2 phù hợp.
- HTTP/OTLP route giữ nguyên path theo receiver.
- Timeout đủ cho payload và query.
- TLS termination và backend TLS phù hợp.
- Authentication không làm hỏng OTLP client.
- Rate limiting phù hợp với query traffic.
- NetworkPolicy cho phép đúng nguồn.

Nếu có service mesh, kiểm tra mTLS, sidecar injection, protocol detection và routing. Một cổng gRPC có thể hoạt động khác HTTP/1.1; khai báo service port name/protocol theo yêu cầu mesh.

## 10. Storage và tính bền vững

Jaeger chart không tự đảm bảo storage bền vững. Phải xác định storage backend và cách quản lý dữ liệu.

### 10.1. External storage

Trong production, storage thường được vận hành như một dịch vụ riêng hoặc cluster chuyên dụng. Jaeger cần endpoint, credentials, TLS và schema phù hợp. Chart phải inject cấu hình đó vào Jaeger v2 đúng cách.

Kiểm tra:

- Backend version được hỗ trợ.
- Network connectivity từ namespace Jaeger.
- Authentication và TLS.
- Index/template/schema migration.
- Retention và capacity.
- Backup/snapshot và restore test.
- Query latency và write rejection.

### 10.2. Persistent volume

Nếu deployment dùng local/embedded storage hoặc queue cần giữ qua restart, kiểm tra PVC, storage class, access mode và filesystem permissions. Không dùng ephemeral container filesystem cho dữ liệu cần tồn tại qua pod replacement.

Với StatefulSet, xác minh claim template và chính sách giữ/xóa PVC khi Helm uninstall hoặc scale down. Không xóa release hoặc PVC để thử rollback nếu chưa biết dữ liệu nằm ở đâu.

### 10.3. Collector queue và Jaeger storage là hai lớp khác nhau

Nếu có Collector riêng trước Jaeger, persistent queue của Collector chỉ giữ telemetry đang chờ export. Nó không thay thế retention của Jaeger storage. Ngược lại, Jaeger storage không thể phục hồi span chưa từng được export khỏi SDK hoặc Collector.

Cần có dashboard riêng cho queue, exporter errors, storage capacity và retention.

## 11. Triển khai topology và scale

Jaeger v2 có thể được triển khai cùng pipeline nhận trace và query theo cấu hình release. Tách receiver, gateway, query hoặc storage thành các deployment riêng phụ thuộc kiến trúc và component được hỗ trợ. Không sao chép topology của Jaeger v1 hoặc Operator cũ mà chưa xác minh với Jaeger v2.

### 11.1. Replica count

Tăng replicas cho workload stateless có thể tăng khả năng nhận request và query, nhưng phải xem state của processor. Tail sampling cần routing các span cùng TraceId tới cùng sampler instance; scale ngẫu nhiên có thể làm trace bị chia tách. Nếu dùng stateful connector/processor, thiết kế routing hoặc deployment topology theo tài liệu component.

### 11.2. Horizontal Pod Autoscaler

Nếu chart hỗ trợ HPA, chọn metric phản ánh tải thực tế như CPU, memory hoặc custom metrics phù hợp. CPU thấp không đảm bảo pipeline không bị nghẽn ở network/storage. Theo dõi queue growth, exporter latency và receiver refusal cùng autoscaling.

HPA không thay thế capacity planning cho storage. Khi query load tăng, scale query layer có thể giúp; khi backend write chậm, thêm Jaeger replicas có thể làm storage quá tải hơn.

### 11.3. Pod disruption và availability

Với nhiều replicas, cân nhắc PodDisruptionBudget, topology spread và anti-affinity. Kiểm tra readiness để traffic không gửi tới pod chưa sẵn sàng. Đặt termination grace period đủ cho shutdown theo khả năng flush của component.

Không đặt PDB hoặc replica count theo mẫu máy móc. Một replica duy nhất không thể duy trì availability khi node drain; quá nhiều replica lại tăng chi phí và storage load.

## 12. Nâng cấp chart và Jaeger v2

Chart upgrade và Jaeger upgrade là hai thay đổi có thể độc lập. Chart mới có thể chỉ thay templates; app image mới có thể thay config schema hoặc storage behavior. Ghi nhận cả hai.

### 12.1. Trước khi nâng cấp

1. Ghi chart version, appVersion, image digest và values hiện tại.
2. Đọc release notes của chart.
3. Đọc release notes/migration guide của Jaeger target version.
4. So sánh values schema.
5. Kiểm tra Kubernetes API compatibility.
6. Kiểm tra storage backend compatibility và migration.
7. Kiểm tra ConfigMap, Secret, probes, ports và service names.
8. Backup storage nếu thay đổi schema hoặc index.
9. Render manifest mới và review diff.
10. Test trong staging.

### 12.2. Render và diff

~~~bash
helm template jaeger <chart-reference> \
  --namespace observability \
  --version <target-chart-version> \
  -f values-common.yaml \
  -f values-production.yaml \
  > rendered-target.yaml
~~~

So sánh manifest đã render với bản hiện tại được lưu trong hệ thống quản lý cấu hình. Có thể dùng Helm diff plugin nếu tổ chức đã cài và phê duyệt. Kiểm tra đặc biệt các thay đổi có thể thay pod, PVC, Service, ConfigMap, Secret, ingress hoặc RBAC.

Không giả định mọi thay đổi values có thể được Helm merge theo cách mong muốn. Key bị bỏ có thể giữ giá trị cũ hoặc nhận default mới tùy cách upgrade và chart. Kiểm tra computed values và manifest sau upgrade.

### 12.3. Thực hiện upgrade có kiểm soát

~~~bash
helm upgrade jaeger <chart-reference> \
  --namespace observability \
  --version <target-chart-version> \
  -f values-common.yaml \
  -f values-production.yaml \
  --wait \
  --timeout 10m
~~~

Theo dõi pod rollout, logs, endpoints, receiver metrics, exporter errors và Query API. Chạy một trace canary xuyên suốt pipeline. Không kết thúc change window chỉ vì Helm báo release deployed.

### 12.4. Rollback

Xem history:

~~~bash
helm history jaeger -n observability
~~~

Rollback về revision trước:

~~~bash
helm rollback jaeger <revision> -n observability --wait --timeout 10m
~~~

Helm rollback khôi phục Kubernetes manifests của release, nhưng không tự đảo ngược mọi thay đổi dữ liệu trong storage. Nếu Jaeger upgrade đã chạy migration hoặc thay đổi index schema, cần kế hoạch tương thích riêng. Không rollback image cũ vào storage đã được nâng cấp nếu Jaeger version cũ không hỗ trợ schema mới.

## 13. Quản lý CRD và Operator

Một số chart triển khai Operator hoặc cài CRD. Cần phân biệt chart Jaeger application với chart Jaeger Operator.

- Nếu chỉ chạy Jaeger v2 Deployment trực tiếp, không cài Operator/CRD nếu không cần.
- Nếu dùng Operator, xác nhận phiên bản Operator hỗ trợ Jaeger v2 release mục tiêu.
- Đọc migration guide của CRD và custom resources.
- Quản lý CRD lifecycle riêng theo tài liệu chart/operator.

Helm có hành vi đặc biệt với CRD đặt trong thư mục crds của chart: CRD không được nâng cấp hoặc xóa tự động giống resource template thông thường. Khi chart thay đổi CRD, cần thực hiện quy trình nâng cấp CRD riêng theo hướng dẫn của publisher. Không xóa CRD để khắc phục lỗi Helm vì có thể ảnh hưởng mọi custom resource trong cluster.

## 14. Bảo mật và hardening

Cấu hình chart cần đáp ứng policy của cluster:

- Chạy non-root nếu image hỗ trợ.
- Không cho privilege escalation.
- Read-only root filesystem nếu ứng dụng hỗ trợ.
- Drop Linux capabilities không cần thiết.
- Dùng seccomp profile phù hợp.
- Không chạy hostNetwork/hostPID nếu không có lý do rõ.
- Dùng ServiceAccount riêng.
- Giới hạn RBAC.
- Dùng Secret hoặc workload identity cho storage.
- Bật TLS/authentication cho đường truyền phù hợp.
- Giới hạn Ingress và OTLP network exposure.
- Ghim image digest và xác minh nguồn image.
- Quản lý vulnerability scanning và image update.
- Ghi audit cho thao tác deploy/upgrade/rollback.

Một số securityContext có thể làm image không khởi động nếu ứng dụng cần ghi vào filesystem hoặc dùng UID cụ thể. Kiểm thử trong staging và điều chỉnh quyền thư mục/volume đúng cách; không tắt toàn bộ hardening chỉ để pod chạy.

## 15. Troubleshooting Helm deployment

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Helm không tìm thấy chart | Repository/OCI reference sai hoặc chưa cập nhật index | Kiểm tra chart source và version |
| Không có chart version mong muốn | Repository chưa phát hành hoặc đã loại version | Kiểm tra publisher release history |
| Helm install thành công nhưng pod crash | Image/command/config không tương thích | Xem rendered manifest và container logs |
| Config parse error | Jaeger v1 config hoặc schema sai cho v2 | Đối chiếu config docs của đúng Jaeger release |
| Pod Ready nhưng không có trace | Receiver/pipeline/exporter chưa nối đúng | Kiểm tra OTLP receiver, service port và storage export |
| OTLP connection refused | Service targetPort sai hoặc receiver chưa bind | Kiểm tra Service, endpoints và logs |
| ImagePullBackOff | Registry auth, image tag hoặc architecture sai | Kiểm tra image reference và pull Secret |
| PVC Pending | StorageClass hoặc access mode không phù hợp | Kiểm tra PVC events và provisioner |
| Helm upgrade timeout | Probe sai, pod chưa ready hoặc storage chậm | Kiểm tra rollout, events và startup logs |
| UI không truy cập được | Ingress path/TLS/service port sai | Kiểm tra ingress controller và backend service |
| Storage write lỗi | Credentials, TLS, backend health hoặc schema | Kiểm tra exporter logs và backend health |
| Rollback không khôi phục dữ liệu | Storage migration không đảo ngược theo Helm | Áp dụng kế hoạch restore/schema riêng |
| Chart tạo CRD cũ | Dùng chart Operator hoặc chart v1 | Xác minh chart purpose và compatibility |

### 15.1. Các lệnh điều tra

~~~bash
helm status jaeger -n observability
helm history jaeger -n observability
helm get values jaeger -n observability
helm get manifest jaeger -n observability

kubectl get pods -n observability -o wide
kubectl get events -n observability --sort-by=.lastTimestamp
kubectl describe deployment <jaeger-deployment> -n observability
kubectl logs deployment/<jaeger-deployment> -n observability
kubectl get svc,endpoints,endpointslices -n observability
~~~

Khi có lỗi, bắt đầu từ rendered manifest, sau đó xem resource thực tế và logs. Không thay nhiều values cùng lúc; mỗi lần chỉ thay một nhóm liên quan để biết thay đổi nào giải quyết lỗi.

## 16. Thực hành: triển khai Jaeger v2 trên staging

### Bước 1: Chọn chart

Tìm chart từ nguồn đáng tin cậy. Xác nhận tài liệu chart nói rõ hỗ trợ Jaeger v2 release mục tiêu. Ghi chart version, appVersion và image repository/tag.

### Bước 2: Đọc values schema

Chạy helm show values và kiểm tra các key cần cho image, config, ports, probes, resources, security và storage. Không lấy values của chart/operator khác.

### Bước 3: Chuẩn bị namespace và Secret

Tạo namespace nếu cần. Cấp Secret chứa storage credentials qua quy trình bảo mật. Xác nhận ServiceAccount và NetworkPolicy.

### Bước 4: Chuẩn bị Jaeger v2 configuration

Tạo cấu hình OTLP receiver, processors và storage exporter đúng schema của release. Xác nhận component có trong Jaeger distribution hoặc triển khai Collector Contrib riêng nếu cần.

### Bước 5: Render chart

Dùng helm template với chart version đã pin và các values theo môi trường. Đọc manifest để xác nhận image, command, config mount, ports, probes, resources và Secret references.

### Bước 6: Cài release

Dùng helm upgrade --install với --version rõ ràng, --wait và timeout phù hợp. Theo dõi rollout và Kubernetes events.

### Bước 7: Xác minh ingest và query

Gửi trace test qua OTLP. Xác nhận receiver accepted, storage write thành công và Jaeger Query tìm được trace. Kiểm tra UI/API qua endpoint đã được bảo vệ.

### Bước 8: Thử nâng cấp

Chọn chart/Jaeger version tiếp theo trong staging. So sánh values schema và rendered manifests, chạy trace canary và kiểm tra storage compatibility.

### Bước 9: Thử rollback

Rollback Helm revision trong staging. Xác nhận pod, config, service và query hoạt động. Nếu có migration storage, kiểm tra quy trình phục hồi riêng thay vì giả định Helm rollback đủ.

### Bước 10: Ghi lại release record

Lưu chart version, appVersion, image digest, values revision, config revision, Kubernetes version, storage version và kết quả kiểm thử. Dùng record này làm căn cứ cho lần nâng cấp tiếp theo.

## 17. Nguyên tắc vận hành

- Chọn chart có bằng chứng hỗ trợ Jaeger v2 release mục tiêu.
- Phân biệt chart version, appVersion, image tag và digest.
- Không biến chart Jaeger v1 thành chart v2 chỉ bằng cách đổi image.
- Pin chart version và image digest trong production.
- Đọc values schema và release notes trước khi nâng.
- Render manifest và review trước khi áp dụng.
- Xác minh command, config path, receiver ports, probes và storage.
- Không lưu credentials trong values công khai hoặc Git.
- Tách Query UI exposure khỏi OTLP ingestion khi cần.
- Kiểm thử trace end-to-end, không chỉ kiểm tra pod Ready.
- Xác định storage retention, backup và migration độc lập với Helm.
- Quản lý CRD lifecycle riêng nếu dùng Operator.
- Thử upgrade/rollback trên staging.
- Theo dõi receiver, exporter, storage và query health sau deploy.
- Ghi release inventory để có thể tái lập deployment.

## 18. Checklist hoàn thành

- [ ] Xác định đúng Jaeger v2 release mục tiêu.
- [ ] Chọn chart từ nguồn đáng tin cậy và xác nhận chart hỗ trợ release đó.
- [ ] Ghi chart version, appVersion và image tag/digest.
- [ ] Xác minh Kubernetes version và API compatibility.
- [ ] Đọc values schema của đúng chart version.
- [ ] Xác nhận chart không mang cấu hình Jaeger v1 không tương thích.
- [ ] Kiểm tra command, args và config mount path.
- [ ] Cấu hình OTLP receiver và Service ports đúng.
- [ ] Xác nhận storage exporter/backend tương thích.
- [ ] Quản lý credentials qua Secret hoặc workload identity.
- [ ] Đặt resources, probes và graceful shutdown phù hợp.
- [ ] Render và review manifest trước khi cài.
- [ ] Cài release với chart version đã pin.
- [ ] Kiểm tra pod, events, logs, services và endpoints.
- [ ] Gửi trace test và xác minh query trong Jaeger.
- [ ] Bảo vệ Query UI/API và OTLP receiver.
- [ ] Có storage backup/retention độc lập.
- [ ] Kiểm tra CRD lifecycle nếu dùng Operator.
- [ ] Thử upgrade và rollback trên staging.
- [ ] Ghi release record và kết quả kiểm thử.

## Tài liệu tham khảo

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger project Helm charts and release sources](https://github.com/jaegertracing/helm-charts)
- [Helm — Charts](https://helm.sh/docs/topics/charts/)
- [Helm — Values files](https://helm.sh/docs/chart_template_guide/values_files/)
- [Helm — Upgrade](https://helm.sh/docs/helm/helm_upgrade/)
- [Helm — Rollback](https://helm.sh/docs/helm/helm_rollback/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
