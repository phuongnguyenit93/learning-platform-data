# Phân biệt cấu hình tường minh với giá trị mặc định của nền tảng

Khi khai báo một workload, manifest thường chỉ chứa những trường mà người viết chủ động chọn. Nhiều trường khác có thể được nền tảng tự điền hoặc áp dụng hành vi mặc định khi workload được tạo và chạy. Vì vậy, một manifest ngắn vẫn có thể tạo ra một workload với nhiều quyết định vận hành mà người viết chưa nhìn thấy trực tiếp.

**Cấu hình tường minh** là giá trị được người thiết kế hoặc người triển khai ghi rõ trong manifest hay trong lớp cấu hình của công cụ triển khai. **Giá trị mặc định của nền tảng** là giá trị hoặc hành vi được một thành phần tự áp dụng khi cấu hình không cung cấp lựa chọn tương ứng. Hai loại này cùng góp phần tạo nên cấu hình hiệu lực của workload.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách cluster duy trì trạng thái mong muốn thông qua scheduling, discovery, lưu trữ và vòng đời workload. Phân biệt cấu hình tường minh với giá trị mặc định giúp giải thích vì sao cùng một manifest có thể hoạt động khác nhau giữa các cluster, phiên bản Kubernetes, namespace hoặc môi trường triển khai. Đây cũng là cơ sở để kiểm soát rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố.

## 1. Cấu hình tường minh và giá trị mặc định

### Cấu hình tường minh

Một giá trị được khai báo tường minh khi người viết chỉ định trực tiếp trong cấu hình. Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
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
          image: registry.example.com/web:2.4.1
          imagePullPolicy: IfNotPresent
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Manifest này thể hiện rõ số replica, image, chính sách kéo image và ngân sách tài nguyên của container. Người đọc có thể thấy các lựa chọn quan trọng ngay trong file và review chúng cùng thay đổi mã nguồn.

### Giá trị mặc định

Giá trị mặc định được áp dụng khi trường tương ứng không được cung cấp hoặc được để ở trạng thái mà API coi là chưa chỉ định. Ví dụ, một Pod không khai báo restartPolicy thường nhận giá trị mặc định Always. Một Service không khai báo type thường nhận ClusterIP.

Giá trị mặc định giúp giảm cấu hình lặp lại và tạo hành vi chuẩn cho các trường hợp phổ biến. Tuy nhiên, nếu người triển khai không biết giá trị nào được áp dụng, manifest có thể che giấu một quyết định ảnh hưởng đến tài nguyên, bảo mật, lưu lượng hoặc vòng đời ứng dụng.

### Cấu hình hiệu lực là kết quả của nhiều lớp

Không phải mọi giá trị mặc định đều được sinh ra ở cùng một nơi. Một workload thường đi qua nhiều lớp:

1. **Công cụ đóng gói và triển khai:** Helm chart có thể khai báo giá trị mặc định trong values.yaml; template sử dụng các giá trị đó để render manifest. Một pipeline hoặc công cụ nội bộ cũng có thể bổ sung giá trị trước khi gửi manifest.
2. **API server của Kubernetes:** API server xác thực đối tượng và áp dụng defaulting theo schema/API cho những trường có giá trị mặc định.
3. **Admission:** admission plugin hoặc mutating webhook có thể bổ sung hay thay đổi trường trước khi đối tượng được lưu. Ví dụ, LimitRange trong namespace có thể điền request/limit mặc định cho container.
4. **Controller và control plane:** controller có thể tạo đối tượng con hoặc thực hiện hành vi theo quy tắc mặc định của loại workload. Scheduler sử dụng schedulerName và các quy tắc placement để chọn node.
5. **Node và môi trường thực thi:** kubelet, container runtime, CNI, CSI hoặc thành phần mạng/lưu trữ có thể áp dụng hành vi riêng khi thực thi workload.

Do đó, cần hỏi rõ “default của thành phần nào?”. Giá trị mặc định trong Helm chart không đồng nghĩa với giá trị mặc định của Kubernetes API. Giá trị được API server lưu cũng không nhất thiết mô tả toàn bộ hành vi thực tế của runtime hoặc plugin trên node.

## 2. Những lớp mặc định thường gặp trong Kubernetes

### Mặc định ở API và đối tượng workload

Một số trường phổ biến có giá trị mặc định do API Kubernetes quy định. Bảng sau nêu các ví dụ thường gặp; hành vi cụ thể cần được đối chiếu với phiên bản cluster đang vận hành.

| Đối tượng hoặc trường | Khi không khai báo | Ý nghĩa vận hành |
|---|---|---|
| Deployment.spec.replicas | Mặc định 1 replica | Workload có thể chỉ chạy một Pod dù người viết nghĩ rằng nền tảng tự tăng số bản sao |
| Deployment.spec.strategy | RollingUpdate; maxSurge và maxUnavailable mặc định 25% | Thay Pod theo chiến lược cập nhật tuần tự với giới hạn tăng/giảm replica mặc định |
| Deployment.spec.revisionHistoryLimit | Mặc định 10 revision | Giới hạn số revision cũ được giữ lại để hỗ trợ rollback |
| Deployment.spec.progressDeadlineSeconds | Mặc định 600 giây | Khoảng thời gian theo dõi tiến độ rollout trước khi báo điều kiện ProgressDeadlineExceeded |
| Pod.spec.restartPolicy | Always | Kubelet tiếp tục khởi động lại container theo chính sách khi tiến trình kết thúc |
| Pod.spec.dnsPolicy | ClusterFirst trong trường hợp thông thường | Pod sử dụng cấu hình DNS của cluster, trừ khi có lựa chọn khác hoặc chế độ mạng đặc biệt |
| Pod.spec.schedulerName | default-scheduler | Pod được xử lý bởi scheduler mặc định nếu không chỉ định scheduler khác |
| Pod.spec.terminationGracePeriodSeconds | 30 giây | Tiến trình có khoảng thời gian mặc định để kết thúc trước khi bị dừng cưỡng bức |
| Service.spec.type | ClusterIP | Service được công bố nội bộ cluster theo cơ chế ClusterIP |
| Service.spec.sessionAffinity | None | Không yêu cầu duy trì phiên theo client IP ở cấp Service |
| ServicePort.protocol | TCP | Cổng Service sử dụng TCP nếu không chỉ định giao thức khác |
| ServicePort.targetPort | Dùng cùng giá trị với port nếu bỏ trống | Service chuyển tiếp đến cổng tương ứng trên endpoint |
| ContainerPort.protocol | TCP | Giao thức cổng container được hiểu là TCP |

Một số trường được tạo hoặc tính toán trong quá trình xử lý. Ví dụ, ClusterIP có thể được cấp tự động khi tạo Service kiểu ClusterIP; đây là giá trị do cluster phân bổ, không phải địa chỉ mà người viết manifest nên tự đoán trước.

Các default trên cần đọc cùng loại workload. Pod thông thường có restartPolicy mặc định là Always, nhưng Job và CronJob chỉ chấp nhận Never hoặc OnFailure trong Pod template; khi khai báo tác vụ batch, hãy đặt restartPolicy phù hợp một cách tường minh.

### Mặc định phụ thuộc vào giá trị khác

Một số mặc định không phải một hằng số độc lập mà được xác định dựa trên cấu hình đã cung cấp. Chính sách kéo image là ví dụ quan trọng:

- Nếu image không có tag hoặc dùng tag latest, imagePullPolicy mặc định là Always.
- Nếu image có tag khác latest và không khai báo imagePullPolicy, mặc định là IfNotPresent.
- Giá trị imagePullPolicy được đặt khi đối tượng được tạo. Nếu sau đó chỉ thay tag image, Kubernetes không tự tính lại chính sách này.

Ví dụ, Pod được tạo lần đầu với image web:1.0 có thể được lưu cùng imagePullPolicy IfNotPresent. Khi manifest đổi image thành web:latest nhưng bỏ trống imagePullPolicy, đối tượng đã tồn tại có thể vẫn giữ IfNotPresent. Vì vậy, khi đổi cách gắn tag, hãy kiểm tra cả image và imagePullPolicy thực tế.

### Mặc định do namespace hoặc admission policy

Kubernetes cho phép quản trị viên thiết lập mặc định theo namespace. LimitRange có thể điền requests hoặc limits mặc định cho container nếu manifest không khai báo. ResourceQuota có thể giới hạn tổng mức sử dụng hoặc yêu cầu tài nguyên của namespace.

Điều này có nghĩa hai namespace có thể xử lý cùng một Pod manifest nhưng tạo ra cấu hình hiệu lực khác nhau do chính sách admission khác nhau. Mutating webhook cũng có thể bổ sung nhãn, annotation, sidecar, security context hoặc trường cấu hình khác.

Không nên giả định một giá trị được điền từ LimitRange hay webhook là mặc định toàn cluster. Hãy kiểm tra chính sách đang áp dụng cho namespace và cấu hình webhook liên quan.

### Mặc định ở chart, template và công cụ triển khai

Một Helm chart có thể đặt replicaCount là 1, image tag là một phiên bản cụ thể hoặc service.type là ClusterIP trong values.yaml. Đây là mặc định của chart. Người dùng có thể ghi đè bằng file values theo môi trường hoặc bằng tham số triển khai.

Kustomize có thể áp dụng patch và overlay theo môi trường. Một hệ thống CI/CD cũng có thể render template hoặc chèn biến trước khi gửi manifest đến API server. Những giá trị này xuất hiện trong YAML được render, nhưng không nhất thiết là default của Kubernetes.

Khi review thay đổi, nên phân biệt ba tài liệu:

- Cấu hình nguồn mà đội phát triển duy trì.
- Manifest sau khi chart/template/overlay đã render.
- Đối tượng mà API server chấp nhận và lưu sau defaulting cùng admission.

Nếu chỉ xem file values.yaml, người vận hành chưa chắc biết manifest cuối cùng có những trường nào.

## 3. Ví dụ: một manifest ngắn có nhiều hành vi ẩn

Xét manifest sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: example/catalog:1.2
~~~

Người viết chỉ khai báo tên Deployment, selector, label và image. Khi API server xử lý, một số trường mặc định có thể được áp dụng, chẳng hạn replicas của Deployment, chiến lược rollout và các trường mặc định trong Pod. Nhưng manifest không nói rõ:

- Có bao nhiêu replica được mong muốn.
- CPU và memory request/limit là bao nhiêu.
- Ứng dụng cần readiness probe nào trước khi nhận traffic.
- Thời gian graceful shutdown phù hợp là bao lâu.
- Pod có cần truy cập Kubernetes API hay không.
- Service được công bố theo loại nào.
- Workload được phép chạy trên nhóm node nào.

Một phần có thể có giá trị mặc định của API; phần khác không có default phù hợp với nhu cầu ứng dụng. Việc manifest được chấp nhận không chứng minh các quyết định vận hành đã được thiết kế đầy đủ.

Ví dụ, nếu bỏ requests và không có LimitRange hoặc limit tương ứng để API điền request, scheduler không có ngân sách CPU/memory do người triển khai yêu cầu để dùng làm cơ sở lập lịch. Khi container có limit nhưng thiếu request, Kubernetes có thể dùng giá trị limit làm request theo quy tắc defaulting. Nếu bỏ readiness probe, Kubernetes không tự hiểu logic nghiệp vụ để xác định thời điểm ứng dụng đủ khả năng nhận request. Nếu bỏ cả giới hạn tài nguyên và chính sách mặc định tương ứng, container có thể tiêu thụ tài nguyên theo điều kiện thực tế và chính sách khác của node/namespace.

## 4. Vì sao phải phân biệt hai loại cấu hình?

### Khả năng tái lập và tính nhất quán giữa môi trường

Một manifest được triển khai ở cluster A và cluster B có thể cho kết quả khác nhau nếu:

- Phiên bản Kubernetes hoặc API khác nhau.
- Helm chart có phiên bản hoặc values mặc định khác nhau.
- Namespace có LimitRange hoặc ResourceQuota khác nhau.
- Mutating webhook khác nhau.
- CNI, CSI, ingress controller hoặc runtime có cấu hình khác nhau.
- Chính sách bảo mật của cluster khác nhau.

Khai báo tường minh những quyết định quan trọng giúp giảm phụ thuộc vào các khác biệt ngoài ý muốn. Tuy nhiên, không thể làm mọi thứ giống nhau chỉ bằng manifest: cần quản lý cả phiên bản công cụ, policy và cấu hình cluster.

### Review và kiểm soát thay đổi

Khi một thay đổi được khai báo tường minh, reviewer có thể thấy ý định ngay trong diff. Nếu hành vi phụ thuộc vào default, diff có thể rất nhỏ dù kết quả vận hành thay đổi do nâng phiên bản Kubernetes hoặc chart.

Ví dụ, chart nâng phiên bản có thể thay đổi giá trị mặc định của resource requests hoặc probe. Nếu đội vận hành chỉ cập nhật phiên bản chart mà không kiểm tra manifest đã render, workload có thể nhận cấu hình khác mà không có trường nào được sửa trực tiếp trong file values riêng của đội.

### Tài nguyên và scheduling

CPU/memory requests ảnh hưởng đến quyết định scheduling và cách tính mức sử dụng tài nguyên. Limits ảnh hưởng đến việc giới hạn tài nguyên khi container chạy. Nếu các giá trị này bị bỏ trống, workload có thể được lập lịch và sử dụng tài nguyên theo cách người viết không dự tính.

LimitRange có thể điền mặc định, nhưng đó là chính sách namespace. Khi chuyển workload sang namespace khác, kết quả có thể đổi. Với workload quan trọng, hãy xác định rõ request/limit theo tải và SLO, rồi kiểm tra quota tương ứng.

### Bảo mật và quyền truy cập

Một số mặc định ảnh hưởng trực tiếp đến quyền và bề mặt tấn công. Ví dụ, Pod thường được gắn ServiceAccount mặc định nếu không chỉ định serviceAccountName. Việc có tự động mount token hay không còn phụ thuộc cấu hình ServiceAccount, Pod và chính sách cluster.

Nếu workload không cần gọi Kubernetes API, nhóm triển khai nên xem xét tắt automountServiceAccountToken ở Pod hoặc ServiceAccount phù hợp. Nếu cần API, hãy gán ServiceAccount riêng và cấp RBAC tối thiểu. Không nên dựa vào tên ServiceAccount mặc định như một cơ chế phân quyền có chủ đích.

### Vòng đời, rollout và khả năng phục hồi

Default restartPolicy, chiến lược Deployment hoặc thời gian kết thúc Pod ảnh hưởng đến cách workload phản ứng với lỗi và cập nhật. Giá trị mặc định có thể phù hợp với ứng dụng phổ thông nhưng không nhất thiết phù hợp với ứng dụng có thời gian shutdown dài, xử lý giao dịch hoặc yêu cầu rollout nghiêm ngặt.

Hãy chọn tường minh các trường có ảnh hưởng đến tính sẵn sàng, khả năng rollback và thời gian gián đoạn mà hệ thống có thể chấp nhận.

## 5. Khi nào nên khai báo tường minh?

Không cần lặp lại mọi default trong mọi manifest. Một cấu hình quá dài có thể làm khó review và vô tình khóa workload vào một hành vi cụ thể mà sau này nền tảng đã cải thiện. Hãy khai báo tường minh những quyết định quan trọng với tính đúng đắn, bảo mật, hiệu năng và khả năng tái lập.

| Nhóm quyết định | Nên cân nhắc khai báo tường minh | Lý do |
|---|---|---|
| Image | Registry, tag bất biến hoặc digest; imagePullPolicy phù hợp | Tránh phụ thuộc tag thay đổi và quy tắc kéo image không mong muốn |
| Replica và rollout | replicas hoặc cơ chế autoscaling; strategy, maxSurge, maxUnavailable khi cần kiểm soát | Làm rõ năng lực phục vụ và mức gián đoạn cho phép |
| Tài nguyên | CPU/memory requests và limits theo đặc tính ứng dụng | Giúp scheduler và cơ chế giới hạn tài nguyên có thông tin phù hợp |
| Readiness và startup | Probe cùng ngưỡng, chu kỳ và timeout phù hợp | Xác định thời điểm workload đủ điều kiện nhận traffic |
| Shutdown | terminationGracePeriodSeconds và xử lý SIGTERM của ứng dụng | Cho phép hoàn tất công việc đang xử lý |
| Bảo mật | serviceAccountName, automountServiceAccountToken, securityContext và quyền cần thiết | Tránh cấp quyền rộng hoặc phụ thuộc vào default không rõ |
| Lưu trữ | StorageClass, access mode và yêu cầu dung lượng khi phù hợp | Làm rõ loại lưu trữ và vòng đời dữ liệu |
| Scheduling | nodeSelector, affinity, tolerations hoặc topology spread khi có yêu cầu | Đảm bảo workload chạy trên nhóm node phù hợp |
| Discovery | Service type, port, targetPort và selector | Làm rõ cách workload được công bố và kết nối |

Ngược lại, có thể giữ một số giá trị mặc định khi chúng ổn định, phù hợp với chuẩn của tổ chức và không ảnh hưởng đến quyết định quan trọng của ứng dụng. Ví dụ, nếu TCP là giao thức mong muốn cho mọi Service port trong hệ thống, việc lặp lại protocol: TCP có thể không tạo thêm nhiều giá trị cho reviewer. Điều quan trọng là đội phải biết đó là một lựa chọn có chủ đích.

## 6. Cách kiểm tra cấu hình hiệu lực

Để biết workload thực sự nhận giá trị nào, hãy kiểm tra qua từng lớp thay vì chỉ đọc manifest nguồn.

### Đọc manifest đã render

Với Helm, render chart cùng file values của môi trường để xem YAML cuối trước khi gửi lên cluster:

~~~bash
helm template catalog ./chart -f values-prod.yaml
~~~

So sánh kết quả giữa môi trường hoặc giữa phiên bản chart để phát hiện thay đổi do template và chart defaults.

Với manifest thông thường, review file sau khi overlay hoặc pipeline đã tạo ra. Nếu pipeline có bước thay biến, hãy xem artifact YAML cuối cùng mà nó chuẩn bị áp dụng.

### Yêu cầu API server áp dụng defaulting bằng server-side dry run

Có thể dùng server-side dry run để yêu cầu API server xác thực, default và chạy admission theo khả năng hỗ trợ dry-run của các thành phần:

~~~bash
kubectl apply --dry-run=server -f workload.yaml -o yaml
~~~

Kết quả giúp nhìn thấy đối tượng sau khi API server xử lý mà không lưu thay đổi. Mutating webhook chỉ được gọi trong dry-run nếu webhook cho phép thao tác dry-run theo cấu hình sideEffects phù hợp. Nếu webhook không hỗ trợ, lệnh có thể báo lỗi hoặc không thực hiện được đầy đủ luồng admission mong muốn.

Server-side dry run không mô phỏng toàn bộ quá trình controller, scheduler, kubelet, runtime, CNI hay CSI thực thi workload. Nó cho biết kết quả ở lớp API/admission tại thời điểm kiểm tra.

### Đọc đối tượng đã lưu trong cluster

Sau khi apply thật, đọc đối tượng từ API:

~~~bash
kubectl get deployment catalog -o yaml
kubectl get pod <pod-name> -o yaml
kubectl get service catalog -o yaml
~~~

Đây là góc nhìn hữu ích về các trường đã lưu và status hiện tại. Cần phân biệt spec với status, trường do API defaulting với trường do controller hoặc cluster cấp phát, và giá trị được lưu với hành vi runtime.

### Kiểm tra tài liệu API và chính sách namespace

~~~bash
kubectl explain deployment.spec
kubectl explain pod.spec.containers.resources
kubectl get limitrange
kubectl describe limitrange
kubectl get resourcequota
~~~

kubectl explain giúp tra cứu schema và mô tả trường của API mà cluster công bố. LimitRange và ResourceQuota cho biết một phần chính sách tài nguyên ở namespace. Để hiểu đầy đủ thay đổi do admission, cần kiểm tra các webhook và policy mà quản trị viên đã cài đặt.

### Dùng diff để review trước khi áp dụng

~~~bash
kubectl diff -f workload.yaml
~~~

Diff giúp so sánh cấu hình nguồn với đối tượng hiện tại theo cách kubectl hỗ trợ. Nó không thay thế việc render chart hoặc kiểm tra admission. Khi có khác biệt khó giải thích, hãy so sánh manifest đã render, kết quả server-side dry run và đối tượng đã lưu.

## 7. Một quy trình làm việc có thể lặp lại

Khi chuẩn bị khai báo workload, có thể dùng quy trình sau:

1. **Xác định ý định vận hành.** Ghi rõ workload cần phục vụ bao nhiêu replica, loại lưu lượng, tài nguyên, lưu trữ, quyền và yêu cầu phục hồi.
2. **Chọn những trường cần cố định.** Khai báo tường minh các quyết định ảnh hưởng đến bảo mật, tính sẵn sàng, scheduling và khả năng tái lập.
3. **Ghi nhận các default được chấp nhận.** Nếu giữ default, xác định nó đến từ API, chart, admission hay môi trường thực thi; ghi lại giả định quan trọng trong tài liệu hoặc review.
4. **Render cấu hình.** Kết xuất chart/template/overlay bằng đúng values của môi trường mục tiêu.
5. **Kiểm tra server-side dry run.** Xem defaulting và admission có bổ sung hoặc thay đổi trường nào.
6. **Review diff và policy.** Kiểm tra resource requests/limits, RBAC, ServiceAccount, storage, rollout và quota.
7. **Triển khai và quan sát.** Đọc đối tượng đã lưu, conditions, events, Pod, endpoint và metrics để xác nhận hành vi thực tế.
8. **Kiểm tra sau nâng cấp.** Khi nâng Kubernetes, chart hoặc admission policy, render và so sánh lại vì default có thể thay đổi theo phiên bản.

Quy trình này tạo ra đường đi rõ ràng từ ý định ban đầu đến cấu hình cuối và hành vi trên cluster.

## 8. Tình huống thực tế: cùng manifest, hai kết quả khác nhau

Một nhóm phát triển có manifest Deployment không khai báo replicas, resources hoặc imagePullPolicy. Nhóm triển khai manifest lên hai namespace:

- Namespace dev không có LimitRange và dùng chart phiên bản A.
- Namespace prod có LimitRange điền request/limit mặc định và dùng chart phiên bản B.

Trong namespace dev, Deployment có thể nhận replicas mặc định của API, còn container không có request/limit do manifest hoặc policy cung cấp. Trong namespace prod, chart có thể render replicas khác và admission có thể điền tài nguyên cho container. Hai workload có cùng file nguồn nhưng cấu hình hiệu lực không giống nhau.

Khi workload prod không schedule được, nguyên nhân có thể liên quan đến request được LimitRange điền kết hợp với ResourceQuota hoặc năng lực node. Khi workload dev dùng tài nguyên vượt dự tính, nguyên nhân có thể là thiếu request/limit. Nếu nhóm chỉ xem manifest nguồn, họ có thể không thấy khác biệt này.

Cách điều tra:

1. Render chart A và B bằng values thực tế để so sánh manifest.
2. Chạy server-side dry run trong đúng namespace nếu quyền và policy cho phép.
3. Đọc Deployment và Pod đã lưu để xác nhận replicas, imagePullPolicy và resources.
4. Kiểm tra LimitRange, ResourceQuota và các admission policy.
5. Kiểm tra Events, node capacity và trạng thái scheduling.
6. Thống nhất những giá trị cần đưa vào cấu hình nguồn để tránh khác biệt không chủ ý.

Giải pháp không nhất thiết là khai báo mọi trường trong manifest. Đội cần quyết định rõ trường nào thuộc chuẩn chung, trường nào được phép khác theo môi trường và ai chịu trách nhiệm duy trì các default đó.

## 9. Những nhầm lẫn thường gặp

**“Trường không xuất hiện trong manifest có nghĩa là không có giá trị.”** Trường có thể được API server default, admission, chart hoặc thành phần thực thi áp dụng. Cần kiểm tra lớp đã tạo ra giá trị.

**“Giá trị nhìn thấy trong values.yaml là giá trị Kubernetes sẽ chạy.”** Helm template hoặc pipeline có thể biến đổi giá trị trước khi gửi lên API. Admission tiếp tục có thể sửa đối tượng.

**“kubectl get -o yaml cho biết ai đã đặt giá trị.”** Lệnh cho thấy đối tượng API đã lưu tại thời điểm đọc, nhưng thường không chỉ rõ giá trị đến từ manifest, API defaulting, webhook hay controller. Muốn biết nguồn gốc, cần so sánh với manifest đã render và kết quả dry-run.

**“Khai báo tường minh mọi default luôn tốt hơn.”** Lặp lại mọi default có thể làm manifest dài, tăng chi phí bảo trì và khóa cấu hình vào hành vi của phiên bản hiện tại. Hãy ưu tiên các quyết định quan trọng và ghi nhận rõ các default được chấp nhận.

**“Default giống nhau ở mọi cluster.”** Phiên bản Kubernetes, chart, admission policy, namespace và plugin có thể khác nhau. Không nên suy luận từ một cluster sang cluster khác khi chưa kiểm tra cấu hình.

**“API defaulting mô tả đầy đủ hành vi runtime.”** API object chỉ là một phần của hệ thống. Scheduler, kubelet, runtime, CNI và CSI còn thực hiện các quyết định ở những bước sau.

## 10. Tự kiểm tra

1. Một Deployment bỏ trống replicas. Giá trị nào có thể được API áp dụng, và vì sao nhóm triển khai production vẫn cần xác định chiến lược số replica?
2. Một Helm chart đặt service.type là ClusterIP trong values.yaml. Đây là default của thành phần nào? Làm thế nào để kiểm tra manifest thực sự được render?
3. Một namespace có LimitRange nhưng manifest không khai báo CPU request. Vì sao workload có thể nhận request khác với workload cùng manifest ở namespace khác?
4. Pod được tạo với image web:1.0 và không khai báo imagePullPolicy. Sau đó image được đổi thành web:latest. Vì sao cần đọc lại imagePullPolicy đã lưu?
5. Server-side dry run giúp phát hiện những thay đổi nào? Nó không mô phỏng được những phần nào của quá trình chạy workload?
6. Hãy chọn ba trường trong một Deployment của bạn cần khai báo tường minh vì ảnh hưởng đến tính sẵn sàng, bảo mật hoặc scheduling. Giải thích lý do và xác định default nào vẫn có thể giữ lại.

Khi phân biệt được cấu hình tường minh và giá trị mặc định, người học có thể review manifest có chủ đích, dự đoán cấu hình hiệu lực, phát hiện khác biệt giữa môi trường và truy nguyên hành vi của workload qua API server, admission, controller và node. Đây là kỹ năng cần thiết để khai báo workload Kubernetes ổn định, an toàn và dễ vận hành.
