# Ảnh container cùng quyền chạy tối thiểu

Một image Keycloak được kiểm chứng cần đi cùng một cách chạy có giới hạn quyền. Image có nguồn rõ ràng nhưng chạy privileged vẫn tạo bề mặt lớn; container chạy non-root nhưng chứa credential production trong layer vẫn làm lộ bí mật khi image bị đọc.

Mục tiêu là biết chính xác artifact nào đang chạy, process được phép truy cập gì và những quyền nào thực sự cần cho chức năng danh tính. Việc giảm quyền phải được kiểm thử với startup, đăng nhập, MFA, token và tác vụ vận hành liên quan.

Bài học mở đầu chương **Triển khai Kubernetes**, tập trung vào image, security context, filesystem, ServiceAccount và ranh giới quyền của workload Keycloak. Nội dung áp dụng cho nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Phân biệt các lớp quyền

| Lớp | Quyết định điều gì? | Ví dụ |
|---|---|---|
| Nội dung image | Mã, provider, theme và công cụ có trong artifact | Phiên bản Keycloak, extension đã đóng gói |
| Linux process | UID/GID, capability, syscall và filesystem | Non-root, bỏ capability không cần |
| Kubernetes workload | Volume, host namespace, cấu hình container | Không mount host filesystem, không privileged |
| Kubernetes API | Workload được gọi API nào | ServiceAccount và RBAC |
| Mạng | Workload đi tới và nhận từ đâu | Proxy, database, LDAP/IdP theo thiết kế |
| Credential ứng dụng | Quyền tại hệ thống ngoài | Tài khoản database, SMTP, kho khóa |
| Keycloak realm | Quyền danh tính/nghiệp vụ | Admin role, client scope, service account role |

Các lớp bổ sung cho nhau. Tắt token ServiceAccount không làm mất credential database đã cấp cho process. Chạy UID không đặc quyền không tự giới hạn các role mà một Keycloak admin có.

## 2. Chọn image có nguồn và phiên bản rõ

Một quy trình phù hợp bắt đầu bằng bản phân phối được chọn, phiên bản cụ thể và nguồn artifact được kiểm soát. Nếu tổ chức tự xây image, cần biết base image, provider và cách build.

Nên nhận diện image bằng digest của artifact đã kiểm chứng thay vì chỉ một tag có thể được ghi đè:

```text
registry.example.com/iam/keycloak@sha256:<digest-da-duoc-kiem-chung>
```

Đây là mẫu reference; phải thay placeholder bằng digest thật trước khi triển khai.

Digest giúp xác định nội dung, nhưng không tự chứng minh nguồn đó đáng tin hoặc artifact không có lỗi bảo mật. Cần kết hợp kiểm tra nguồn, quy trình build, dependency và bằng chứng kiểm thử.

### Kiểm kê thành phần bổ sung

Provider và theme chạy trong hoặc ảnh hưởng trực tiếp tới trang/hành vi của hệ thống danh tính. Với mỗi thành phần, cần có:

- Chủ sở hữu và mục đích sử dụng.
- Phiên bản, nguồn và dependency.
- Tương thích với phiên bản Keycloak.
- Quy trình cập nhật và kiểm thử.
- Quyền đưa artifact mới vào image/registry.

Không tải provider hoặc script tùy ý từ Internet mỗi lần pod khởi động. Điều đó làm artifact đang chạy phụ thuộc vào một nguồn có thể thay đổi ngoài pipeline.

## 3. Chuẩn bị image trước, chạy optimized khi phù hợp

Keycloak có những build options và runtime options khác nhau. Chuẩn bị server trong pipeline giúp hạn chế công việc thay đổi artifact khi pod khởi động.

Một image đã được build phù hợp có thể khởi động theo mô hình:

```text
start --optimized
```

Điều này giả định artifact đã được chuẩn bị bằng đúng phiên bản, tập build options và provider. Nó không tự tối ưu hoặc sửa một image thiếu thành phần.

Các provider cần có trước bước build tương ứng. Không chép thêm vào container đang chạy rồi coi đó là phát hành hoàn chỉnh; thay đổi phải tạo một artifact mới có thể kiểm thử và truy vết.

### Không đưa secret vào image

Tránh đóng gói:

- Mật khẩu database, client secret và token.
- Credential quản trị tạm thời.
- Private key production ngoài thiết kế quản lý khóa.
- Database dump hoặc realm export chứa dữ liệu nhạy cảm.
- Credential dùng để tải artifact từ kho riêng.

Xóa file ở layer sau không bảo đảm nó biến mất khỏi image history/cache. Build argument, log pipeline và build context cũng không mặc nhiên là kênh bí mật an toàn.

## 4. Non-root là điều kiện đầu tiên, không phải toàn bộ thiết kế

`runAsNonRoot: true` thể hiện yêu cầu process không chạy UID 0. Có thể chỉ định UID/GID số khi đã xác nhận image hỗ trợ chúng.

Cần phân biệt:

- Process non-root trong container.
- Container runtime có chạy rootless hay không.
- Cách user namespace ánh xạ UID với host.

Chúng là những cơ chế khác nhau. Không thấy UID 0 trong container không đủ để suy ra mọi quan hệ với host đã được loại bỏ.

### Không chọn UID tùy ý mà bỏ qua quyền file

Image có thể có artifact hoặc thư mục runtime với ownership cụ thể. Đổi UID/GID có thể khiến server không đọc được cấu hình, không ghi được dữ liệu tạm hoặc không truy cập được volume cần thiết.

Giải pháp là chuẩn bị quyền đúng trong image/volume và kiểm thử. Không xử lý mặc định bằng `chmod 777`, chạy root hoặc thêm một init container toàn quyền để sửa mọi thư mục.

Với volume, `fsGroup` có thể hỗ trợ quyền nhóm theo cơ chế storage/nền tảng, nhưng tác dụng và chi phí cần được kiểm tra. Nó không phải một lệnh tự động sửa mọi ownership của image.

## 5. Capability, privilege escalation và seccomp

### Bỏ capability không cần

Một container có thể có capability Linux dù không chạy privileged. Với workload Keycloak thông thường, cần đánh giá việc bỏ toàn bộ capability rồi chỉ bổ sung nếu có nhu cầu cụ thể được chứng minh.

Không cấp capability quản trị mạng hoặc hệ thống chỉ vì một cổng/volume chưa được cấu hình đúng. Server ứng dụng không cần được quản trị host để phục vụ đăng nhập.

### Chặn privilege escalation

`allowPrivilegeEscalation: false` hạn chế những đường tăng quyền theo cơ chế của runtime. Nó không thu hồi quyền đã được cấp sẵn cho process hoặc credential ứng dụng.

### Dùng seccomp phù hợp

`seccompProfile: RuntimeDefault` dùng profile mặc định của runtime thay vì để process không bị giới hạn syscall theo cách đó. Phạm vi thực tế phụ thuộc runtime/nền tảng.

Nếu một extension không hoạt động, xác định thao tác bị chặn và lý do. Không chuyển sang profile không hạn chế hoặc privileged chỉ để tránh chẩn đoán.

Các admission policy như chuẩn Pod Security ở mức phù hợp có thể giúp ngăn manifest đi ngược ý định, nhưng vẫn cần kiểm thử chức năng của workload.

## 6. Filesystem chỉ đọc và đường ghi có giới hạn

`readOnlyRootFilesystem: true` giúp ngăn process tùy ý ghi vào root filesystem của image. Các mount writable vẫn có thể ghi; cần giới hạn chúng theo nhu cầu.

Keycloak/provider có thể cần đường tạm hoặc dữ liệu runtime tùy phiên bản và cấu hình. Xác định các đường cần thiết trong bài kiểm thử thay vì mở quyền ghi cho toàn bộ image.

Nguyên tắc:

- Giữ artifact server, provider và theme bất biến khi chạy.
- Chỉ mount writable ở đường cần thiết.
- Đặt ngân sách dung lượng cho dữ liệu tạm/ephemeral storage.
- Không dùng writable mount đè toàn `/opt/keycloak` để che lỗi quyền nhỏ.
- Không lưu database production vào filesystem tạm của pod.

Một `emptyDir` có thể phù hợp với dữ liệu tạm được phép mất khi pod bị thay. Nó không thay thế database hoặc backup cho dữ liệu cần lưu bền.

### Những đường ví dụ cần kiểm chứng

Các đường như `/tmp` hoặc một phần thư mục dữ liệu runtime có thể cần được mount writable trong mô hình cụ thể. Không khẳng định một tập đường giống nhau cho mọi image/provider.

Nếu startup đang cố build lại server, mở thêm quyền ghi có thể chỉ che việc image chưa được chuẩn bị đúng. Phải phân biệt nhu cầu runtime hợp lệ với artifact build thiếu.

## 7. Ví dụ PodSpec với ý định hạn chế quyền

Đoạn dưới là phần cấu hình để ghép vào manifest workload đã chuẩn bị. Nó không phải một deployment production hoàn chỉnh. UID/GID `1000`, các mount writable và ngân sách tài nguyên là ví dụ phải được xác nhận với image thật.

```yaml
spec:
  serviceAccountName: keycloak-runtime
  automountServiceAccountToken: false

  hostNetwork: false
  hostPID: false
  hostIPC: false

  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    fsGroup: 1000
    seccompProfile:
      type: RuntimeDefault

  containers:
    - name: keycloak
      image: registry.example.com/iam/keycloak@sha256:<verified-digest>
      args:
        - start
        - --optimized

      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL

      resources:
        requests:
          cpu: '1'
          memory: 1Gi
          ephemeral-storage: 256Mi
        limits:
          cpu: '2'
          memory: 2Gi
          ephemeral-storage: 1Gi

      volumeMounts:
        - name: temporary-files
          mountPath: /tmp
        - name: runtime-data
          mountPath: /opt/keycloak/data

  volumes:
    - name: temporary-files
      emptyDir:
        sizeLimit: 128Mi
    - name: runtime-data
      emptyDir:
        sizeLimit: 256Mi
```

Điều kiện đi kèm:

- Thay image placeholder bằng reference thật đã kiểm chứng.
- ServiceAccount được tạo riêng, không có RoleBinding ngoài nhu cầu.
- Database, hostname, secret, TLS/proxy, probe và mạng được cấu hình riêng.
- Image đã có các lựa chọn build-time cần thiết và hỗ trợ optimized startup.
- Dữ liệu dưới các mount ví dụ đã được phân loại là dữ liệu runtime phù hợp để mất theo vòng đời pod.
- Sizing được đo lại với tải và khả năng phụ thuộc của môi trường.

Không coi việc manifest được admission chấp nhận là bằng chứng Keycloak hoạt động đúng. Ngược lại, một lỗi quyền cần được giải thích trước khi nới cấu hình.

## 8. ServiceAccount và RBAC chỉ cấp khi cần

Nhiều workload Keycloak không cần gọi Kubernetes API trong quá trình phục vụ. Nếu cơ chế triển khai/discovery đang dùng không yêu cầu token API, không tự mount token vào pod.

`automountServiceAccountToken: false` giảm một credential không cần thiết. Nếu một thành phần thật sự cần API, xác định đúng tài nguyên, namespace, thao tác và cơ chế token phù hợp thay vì cấp `cluster-admin`.

Ví dụ, discovery dựa trên database hoặc DNS không tự có nhu cầu đọc mọi Secret qua Kubernetes API. Một hướng discovery khác có thể có yêu cầu riêng; phải kiểm tra đúng cơ chế.

### Quyền của người vận hành cũng quan trọng

Người có thể `exec`, sửa PodSpec, thay image hoặc mount Secret có thể tiếp cận credential hay thay mã chạy trong workload. Quyền đọc Secret trực tiếp không phải đường duy nhất tới bí mật.

Giới hạn các quyền sửa workload, chạy container bổ sung và thao tác chẩn đoán ở namespace danh tính. Audit cần xác định ai đã thực hiện thay đổi, không chỉ ai đăng nhập Admin Console.

## 9. Secret mount và biến môi trường

Secret runtime cần được cấp qua hệ thống được quản lý, không chép vào image. Với mỗi secret, xác định:

- Container nào thực sự cần đọc.
- File/biến nào chứa giá trị.
- UID/GID nào đọc được.
- Cách process nhận giá trị mới sau rotation.
- Công cụ log/debug nào có thể vô tình xuất nội dung.

File secret read-only không có nghĩa mọi container trong pod đều cần được mount cùng file. Sidecar và init container cũng phải được cấp quyền theo nhiệm vụ.

Mode file cần phù hợp ownership thực tế. Một file chỉ owner đọc nhưng owner là root có thể làm process non-root không dùng được. Hãy chọn quyền đủ hẹp và hoạt động được, thay vì tăng lên quyền đọc cho mọi bên mà không kiểm tra.

Biến môi trường cũng có thể bị lộ qua chẩn đoán, dump hoặc quyền truy cập process. Không in toàn bộ environment để chứng minh secret đã được nạp.

## 10. Không dùng quyền host ngoài nhu cầu

Workload Keycloak thông thường không cần:

- Chia sẻ PID/IPC namespace của host.
- Truy cập container runtime socket.
- Mount root filesystem của host.
- Chạy privileged.
- Sử dụng host network chỉ để đi tới database hoặc nhận ingress.

Nếu một thành phần nền tảng đặc biệt yêu cầu quyền rộng, phải tách rõ đó là thành phần nào và vì sao, không truyền toàn bộ quyền sang server danh tính.

Một sidecar có quyền cao hoặc mount nhạy cảm vẫn mở rộng phạm vi của pod. Đánh giá toàn PodSpec, không chỉ container có tên `keycloak`.

## 11. Quyền mạng và quyền ứng dụng vẫn phải giới hạn

Non-root không ngăn process dùng database credential để đọc dữ liệu được cấp hoặc kết nối tới một dịch vụ ngoài mà mạng cho phép.

Thiết kế mạng nên giới hạn:

- Inbound từ ingress/proxy và thành phần quản trị được chọn.
- Truyền thông cluster giữa đúng thành viên.
- Health/metrics từ nguồn vận hành phù hợp.
- Egress tới database, DNS, LDAP, IdP, SMTP hoặc kho khóa thực sự cần.

Cách biểu diễn chính sách phụ thuộc CNI và nền tảng. Không giả định mọi NetworkPolicy đều hỗ trợ giới hạn theo hostname ngoài giống một firewall có khả năng đó.

Credential database và provider cũng phải có quyền riêng phù hợp. Một container đã giảm quyền Linux vẫn có thể gây ảnh hưởng lớn nếu giữ một tài khoản database superuser.

## 12. Tài nguyên và dung lượng tạm là phần của kiểm soát

CPU, memory và ephemeral storage không chỉ ảnh hưởng hiệu năng; chúng giới hạn mức tiêu thụ và cách hệ thống suy giảm.

Cần đo:

- Startup và mức dùng ổn định.
- Login/token ở tải mục tiêu, gồm các loại credential quan trọng.
- Cache lạnh, rollout và node mới tham gia.
- Tệp tạm/log và provider tùy chỉnh.
- Hành vi khi gần limit hoặc phụ thuộc chậm.

Limit quá thấp có thể gây throttling hoặc bị kết thúc do thiếu bộ nhớ. Limit quá rộng có thể cho một workload chiếm tài nguyên của môi trường. Chọn theo bằng chứng và kế hoạch dung lượng, không chỉ sao chép con số minh họa.

Nếu mount dữ liệu tạm vào bộ nhớ, phải tính tác động vào ngân sách bộ nhớ của môi trường tương ứng. Không coi `emptyDir` là dung lượng miễn phí.

## 13. Chuỗi cung ứng và quyền thay artifact

Một người sửa được image hoặc provider có thể thay hành vi hệ thống danh tính mà không cần role quản trị realm. Vì vậy, quyền build/push/promote image là quyền đặc biệt quan trọng.

Các lớp cần đánh giá gồm:

- Review thay đổi Dockerfile, provider và theme.
- Quyền đọc/ghi registry.
- Kiểm tra dependency/lỗ hổng với quy trình xử lý kết quả.
- Thông tin thành phần và nguồn build khi tổ chức áp dụng.
- Chính sách chỉ triển khai artifact đã được chấp nhận.
- Cập nhật định kỳ và khả năng quay lại artifact tương thích.

Không biến một kết quả scanner “không thấy lỗi” thành bảo đảm image an toàn. Nó không xác minh mọi logic provider hoặc cấu hình quyền runtime.

Image rollback cũng cần xét database/schema và runtime configuration. Chạy lại image cũ không tự hoàn tác migration hoặc làm credential cũ trở nên an toàn.

## 14. Kiểm chứng quyền hiệu lực

Cần xem cả manifest được gửi lên và pod thực tế sau admission/mutation. Một controller, sidecar injector hoặc policy có thể thêm container/volume hoặc thay cấu hình.

Có thể đọc riêng các trường không nhạy cảm bằng công cụ Kubernetes, ví dụ:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.securityContext}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.containers[*].securityContext}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.automountServiceAccountToken}'
```

Các lệnh trên quan sát cấu hình pod, chưa thay thế mọi bằng chứng runtime. Cần kết hợp trạng thái process/runtime, sự kiện và bài kiểm thử được phép. Không thêm shell hoặc công cụ mạnh vào image production chỉ để một lệnh chẩn đoán thuận tiện hơn.

Nếu cần `exec` hoặc container chẩn đoán, dùng quyền và phạm vi có kiểm soát, bảo vệ output và gỡ quyền/tài nguyên tạm sau khi dùng.

## 15. Ma trận kiểm thử

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Startup bằng user đã chọn | Thành công với image/volume được chuẩn bị đúng |
| Ghi vào artifact server/provider | Không được phép ngoài thiết kế |
| Ghi vào đường runtime đã chọn | Hoạt động trong quyền và dung lượng được cấp |
| Login/MFA/token/logout cần thiết | Không bị giảm quyền làm hỏng flow |
| Provider tùy chỉnh | Không đòi quyền host/capability ngoài nhu cầu đã đánh giá |
| Secret mount | Đúng container/UID đọc được, bên không cần không được cấp |
| Kubernetes API | Workload không có token/quyền ngoài yêu cầu |
| Mạng | Không có inbound/egress ngoài phạm vi đã chốt |
| Tái tạo pod | Không mất dữ liệu cần lưu bền và không cần sửa tay filesystem |
| Rotation secret | Process nhận giá trị mới theo cơ chế đã kiểm chứng |
| Overload/đầy dữ liệu tạm | Hành vi có giới hạn, không làm ghi tràn ngoài mục tiêu |
| Pod sau mutation | Mọi container/init/sidecar giữ đúng ý định bảo vệ |

Không thực hiện phép thử bằng credential hoặc dữ liệu thật ngoài phạm vi được phép. Với quyền ghi và API, có thể dùng tài nguyên kiểm thử cô lập và kiểm tra kết quả mà không xuất secret.

## 16. Chẩn đoán lỗi mà không mở toàn quyền

### Pod bị từ chối vì non-root

Kiểm tra metadata user của image và UID/GID đã khai báo. Chuẩn bị image hỗ trợ user không đặc quyền; không bỏ yêu cầu non-root chỉ để pod được tạo.

### Server không đọc được file cấu hình hoặc secret

Kiểm tra owner, group, mode và mount thực tế. `fsGroup` hoặc quyền của volume có thể khác kỳ vọng; sửa đúng phạm vi thay vì cho mọi user đọc.

### Server báo filesystem chỉ đọc

Xác định chính xác đường và lý do ghi. Nếu là build hoặc cài provider lúc startup, sửa pipeline. Nếu là dữ liệu runtime hợp lệ, cấp mount writable giới hạn và kiểm thử dung lượng.

### Chỉ hoạt động khi thêm capability hoặc privileged

Xác định thao tác nào thật sự cần quyền và thành phần nào thực hiện. Với server danh tính thông thường, đó có thể là dấu hiệu image hoặc tích hợp đang làm công việc không nên xảy ra trong runtime.

### Pod có token API dù đã định không cấp

Kiểm tra PodSpec thực tế, ServiceAccount, volume projection và các thành phần được inject. Xác định container nào cần gì và sửa nguồn cấu hình tạo credential không cần thiết.

### Tái tạo pod làm mất cấu hình/dữ liệu

Kiểm tra dữ liệu đó có đang được giữ trong filesystem ephemeral hay không. Không giải quyết bằng cách giữ pod cũ sống mãi; chuyển dữ liệu cần lưu bền về đúng tầng và bổ sung backup/restore.

## 17. Ví dụ triển khai cho nền tảng học tập

Đội nền tảng xây image với Keycloak và các provider cần dùng, chạy bước chuẩn bị server trong pipeline và phát hành theo digest. Credential database/SMTP được cấp ở runtime.

Trong môi trường thử, workload dùng non-root, bỏ capability, không cho tăng quyền và root filesystem chỉ đọc. Bài kiểm thử phát hiện provider tùy chỉnh muốn ghi tệp vào thư mục artifact.

Nhóm xác định đó là dữ liệu runtime, chỉnh provider/cấu hình theo khả năng hỗ trợ để dùng đường được cấp riêng và đặt ngân sách dung lượng. Không đổi toàn container sang root hoặc writable chỉ để lỗi biến mất.

Cơ chế discovery được chọn không cần Kubernetes API nên pod không tự mount token ServiceAccount. Nhóm cũng kiểm tra sidecar giám sát không vô tình nhận database secret.

Sau khi login, MFA, token, restart và rotation đều được kiểm chứng, cùng artifact được promote với runtime configuration phù hợp môi trường production.

## 18. Tiêu chí hoàn thành

Một image và quyền chạy tối thiểu có đủ cơ sở vận hành khi:

- Artifact có nguồn/phiên bản cụ thể và tập provider được kiểm kê.
- Secret không nằm trong image layer, build log hoặc artifact ngoài ý định.
- Process chạy non-root, không có capability/privilege escalation ngoài nhu cầu.
- Seccomp và policy nền tảng phù hợp được áp dụng.
- Filesystem writable được giới hạn, dữ liệu cần lưu bền nằm đúng tầng.
- ServiceAccount/RBAC và token API chỉ được cấp khi cần.
- Mọi container/init/sidecar được đánh giá cùng workload chính.
- Mạng, credential ứng dụng và quyền vận hành bổ sung cho giới hạn Linux.
- Có bằng chứng startup và các flow danh tính hoạt động đúng sau hardening.

Quyền tối thiểu là tập quyền đủ để Keycloak thực hiện nhiệm vụ đã xác định, cùng khả năng chứng minh những quyền khác không cần được giữ. Image bất biến và runtime được giới hạn giúp các replica có thể được tái tạo mà không dựa vào sửa tay hoặc đặc quyền tạm thời.