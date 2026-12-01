# Cấp phát bí mật qua cơ chế được quản lý và giới hạn quyền đọc

Trước khi đưa dịch vụ vào production, nhóm phải chứng minh rằng ứng dụng có thể nhận đúng bí mật cần thiết, đúng thời điểm và chỉ trong phạm vi được phép. Bí mật (secret) thường gồm mật khẩu database, API key, token, private key, chứng chỉ, thông tin xác thực của nhà cung cấp hoặc khóa mã hóa. Nếu lưu chúng trong mã nguồn, image, log hay file cấu hình dùng chung, một lỗi nhỏ trong quy trình phát hành có thể làm lộ quyền truy cập trên diện rộng.

Operational Readiness Review (ORR) cần xem xét cả cách tạo, lưu, cấp phát, sử dụng, xoay vòng, thu hồi và kiểm toán bí mật. Một secret manager được triển khai chưa đủ chứng minh dịch vụ sẵn sàng: workload còn phải xác thực được danh tính, được cấp quyền đúng, lấy được secret trong điều kiện vận hành bình thường, xử lý an toàn khi hệ thống cấp phát tạm thời không truy cập được và có quy trình thay thế khi secret bị lộ hoặc hết hạn.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bài học này tập trung vào việc cấp phát bí mật qua cơ chế được quản lý và giới hạn quyền đọc. Mục tiêu là để nhóm vận hành trả lời được: secret nào cần thiết, được lưu ở đâu, workload nào được đọc, quyền đó được cấp bằng cách nào, secret đến ứng dụng ra sao, ai theo dõi vòng đời và có thể thu hồi quyền khi xảy ra sự cố hay không.

## 1. Phân biệt cấu hình thông thường và bí mật

**Cấu hình (configuration)** mô tả cách ứng dụng hoạt động trong một môi trường: hostname, port, feature flag, timeout, tên queue, mức log hoặc giới hạn kết nối. **Bí mật (secret)** là dữ liệu mà nếu bị tiết lộ có thể cho phép truy cập trái phép, giả mạo danh tính, giải mã dữ liệu hoặc thực hiện hành động thay mặt một hệ thống hay người dùng.

Ví dụ:

| Giá trị | Phân loại thường gặp | Lý do |
|---|---|---|
| Tên dịch vụ database | Cấu hình | Có thể cần bảo vệ như thông tin hạ tầng, nhưng tự nó không cấp quyền truy cập |
| Port database | Cấu hình | Mô tả điểm kết nối, không phải thông tin xác thực |
| Mật khẩu database | Secret | Có thể cấp quyền đọc hoặc ghi dữ liệu |
| API key của nhà cung cấp | Secret | Có thể cho phép gọi dịch vụ bằng danh tính của tổ chức |
| Private key ký JWT | Secret | Có thể cho phép tạo token được tin cậy |
| Chứng chỉ public | Thường không bí mật | Dùng để công bố danh tính hoặc xác minh chữ ký |
| Private key của chứng chỉ | Secret | Có thể giả mạo endpoint hoặc giải mã tùy loại khóa |
| Feature flag không nhạy cảm | Cấu hình | Điều khiển hành vi ứng dụng |
| Token truy cập ngắn hạn | Secret | Có thể cấp quyền trong một khoảng thời gian |

Không phải mọi giá trị được gọi là “config” đều an toàn để chia sẻ. URL có thể chứa user/password, connection string có thể nhúng credential, và file cấu hình có thể trộn cả thông tin thường lẫn bí mật. Hãy phân loại theo tác động nếu giá trị bị lộ, không chỉ theo tên trường hoặc định dạng file.

Một nguyên tắc hữu ích là tách cấu hình khỏi secret trong cách lưu trữ và phân quyền. Cấu hình có thể được quản lý bằng hệ thống cấu hình hoặc artifact phát hành; secret nên nằm trong kho bí mật được kiểm soát, có audit và vòng đời riêng.

## 2. Vòng đời của một secret

Secret cần được quản lý từ lúc tạo đến khi không còn được sử dụng. Vòng đời điển hình gồm:

1. **Tạo hoặc tiếp nhận:** sinh credential hoặc nhận credential từ nhà cung cấp theo quy trình được phê duyệt.
2. **Đăng ký và lưu:** đưa secret vào secret manager hoặc kho được quản lý, gắn owner, mục đích, môi trường và chính sách vòng đời.
3. **Cấp quyền:** xác định workload hoặc vai trò nào được đọc đúng secret cần dùng.
4. **Cấp phát:** workload xác thực danh tính rồi nhận secret qua API, file mount, agent hoặc cơ chế tích hợp khác.
5. **Sử dụng:** ứng dụng giữ secret trong phạm vi và thời gian cần thiết, tránh ghi ra log hoặc truyền qua kênh không an toàn.
6. **Xoay vòng:** tạo phiên bản mới, chuyển ứng dụng sang phiên bản mới và xác minh hoạt động.
7. **Thu hồi hoặc hết hạn:** vô hiệu hóa credential cũ, xóa quyền không còn cần thiết và xác minh không còn consumer sử dụng.
8. **Kiểm toán:** lưu dấu vết ai hoặc workload nào đã truy cập metadata, phiên bản và thao tác quản trị; không ghi giá trị secret vào audit log.

Mỗi secret quan trọng cần có owner chịu trách nhiệm về mục đích, quyền truy cập, lịch xoay vòng và xử lý sự cố. Secret không có owner hoặc không rõ consumer là một khoảng trống readiness.

## 3. Sử dụng secret manager hoặc kho bí mật được quản lý

Secret manager là dịch vụ chuyên lưu giữ và cấp phát bí mật. Tùy nền tảng, nó có thể cung cấp mã hóa khi lưu và khi truyền, xác thực danh tính, phân quyền theo tài nguyên, phiên bản secret, audit log, rotation integration và cơ chế cấp credential động.

Một kiến trúc tham khảo:

~~~mermaid
flowchart TD
    A["Quản trị viên / quy trình cấp credential"] --> B["Secret manager"]
    B --> C["Secret version và policy"]
    W["Workload trong production"] --> I["Workload identity"]
    I --> P["IAM / access policy"]
    P -->|Cho phép đúng secret| B
    B -->|TLS, phiên bản được phép| W
    W --> R["Ứng dụng sử dụng credential"]
    B --> L["Audit log: danh tính, thao tác, thời điểm"]
    P --> L
    O["Nhóm vận hành / bảo mật"] --> L
    O -->|Rotation / revoke| B
~~~

Khi chọn hoặc cấu hình secret manager, xác minh:

- Dịch vụ có được tổ chức phê duyệt và có owner vận hành không?
- Secret được mã hóa khi lưu và khi truyền như thế nào? Ai quản lý khóa mã hóa?
- Danh tính workload được xác thực bằng cơ chế nào?
- Policy có giới hạn đến từng secret, phiên bản, môi trường và hành động không?
- Có audit log cho thao tác đọc, ghi, xóa, thay đổi policy và rotation không?
- Có versioning, rollback có kiểm soát và khả năng thu hồi không?
- Có quota, rate limit, availability target và phương án khi secret manager gián đoạn không?
- Có cảnh báo cho truy cập bất thường, secret sắp hết hạn và rotation thất bại không?

Không mặc định một dịch vụ mang nhãn “managed” tự động đáp ứng mọi yêu cầu. Nhóm vẫn phải kiểm tra cấu hình IAM, key policy, network path, backup hoặc replication, retention và trách nhiệm hỗ trợ.

## 4. Xác thực workload bằng danh tính, tránh credential dùng chung

Ứng dụng cần chứng minh mình là workload nào trước khi được đọc secret. Cách ưu tiên thường là dùng danh tính workload do nền tảng quản lý, chẳng hạn workload identity, service account, managed identity hoặc cơ chế federation tương đương.

### Danh tính workload hoạt động như thế nào?

1. Nền tảng gắn một danh tính có phạm vi rõ với workload hoặc service account.
2. Workload lấy token hoặc bằng chứng danh tính ngắn hạn từ cơ chế tin cậy của nền tảng.
3. Workload dùng danh tính đó để xác thực với secret manager.
4. Secret manager kiểm tra policy và chỉ trả về secret được phép.
5. Token danh tính hết hạn hoặc được làm mới theo chính sách; quyền có thể bị thu hồi ở lớp IAM.

Cách này tránh phải nhúng một credential dài hạn vào image hoặc cấu hình để workload dùng credential đó lấy các credential khác. Nếu nền tảng chưa hỗ trợ workload identity, cần có cơ chế bootstrap được kiểm soát, owner, giới hạn quyền, lịch xoay vòng và kế hoạch chuyển sang danh tính quản lý.

### Mỗi workload một danh tính phù hợp

Không nên dùng một service account có quyền đọc toàn bộ secret cho tất cả dịch vụ. Hãy tách danh tính theo ứng dụng, môi trường và vai trò vận hành. Ví dụ:

| Workload identity | Quyền đọc phù hợp | Quyền không nên có mặc định |
|---|---|---|
| Order API production | Secret kết nối Order database và khóa ký cần thiết cho API | Secret của Payment worker, staging hoặc backup admin |
| Payment worker production | Credential của nhà cung cấp thanh toán và secret database liên quan | Secret của Order API nếu không có nhu cầu |
| Order API staging | Secret riêng của staging | Credential production |
| CI deployment identity | Quyền triển khai workload hoặc tham chiếu secret theo quy trình phát hành | Quyền đọc mọi secret runtime |
| Nhân viên trực vận hành | Quyền chẩn đoán metadata hoặc thực hiện thao tác được phê duyệt | Quyền xem giá trị secret nếu công việc không yêu cầu |

Tách biệt production và non-production. Không tái sử dụng secret production trong môi trường thử nghiệm, máy cá nhân hoặc pipeline kiểm thử thông thường.

## 5. Áp dụng quyền tối thiểu cho thao tác đọc

Least privilege nghĩa là mỗi danh tính chỉ có những quyền cần thiết để thực hiện công việc, trong phạm vi và thời gian phù hợp. Với secret manager, cần giới hạn ít nhất theo các chiều:

- **Principal:** workload, service account, role hoặc người dùng nào được truy cập.
- **Resource:** secret cụ thể hoặc nhóm secret có cùng mục đích, không phải toàn bộ kho.
- **Action:** đọc giá trị, xem metadata, tạo phiên bản, cập nhật policy, xóa hoặc rotation.
- **Environment:** production, staging, development và từng tenant nếu có.
- **Version:** phiên bản hiện hành hoặc phiên bản được chỉ định.
- **Time:** quyền dài hạn cần thiết hay quyền tạm thời theo ticket/approval.
- **Network/context:** nguồn truy cập, workload boundary hoặc điều kiện xác thực bổ sung nếu nền tảng hỗ trợ.

Tách quyền đọc secret khỏi quyền quản trị secret. Một ứng dụng có thể cần đọc credential database nhưng không cần tạo, xóa hoặc đổi policy của secret đó. Một nhóm trực có thể cần xem trạng thái rotation mà không cần đọc giá trị private key.

### Ví dụ policy theo nguyên tắc tối thiểu

Ví dụ khái niệm:

~~~text
Principal: workload/order-api-production
Resource:  secret/prod/order/database
Actions:   read-current-version
Condition: approved production workload identity

Deny by default:
  - list all secret values
  - read secret/prod/payment/*
  - read secret/staging/*
  - create or delete secrets
  - change access policies
~~~

Đây là mô tả policy minh họa, không phải cú pháp của một nhà cung cấp cụ thể. Khi triển khai, dùng ngôn ngữ policy chính thức của nền tảng và kiểm tra thứ tự allow/deny, inheritance, wildcard, group membership và điều kiện áp dụng.

### Kiểm tra quyền hiệu quả

Không chỉ đọc policy trên giấy. Hãy xác minh:

- Workload được phép đọc đúng secret cần thiết.
- Workload không thể đọc secret của dịch vụ khác hoặc môi trường khác.
- Workload không thể sửa policy hoặc xóa secret nếu không có nhiệm vụ đó.
- Danh tính CI không tự động có quyền runtime rộng hơn.
- Người dùng không còn thuộc nhóm được cấp quyền sẽ mất quyền theo thời gian dự kiến.
- Quyền kế thừa từ project, folder, namespace hoặc group không vô tình mở rộng phạm vi.

Kiểm thử cả trường hợp được phép và bị từ chối. Kết quả từ chối phải được ghi nhận đủ để điều tra mà không làm lộ secret.

## 6. Cấp phát secret cho ứng dụng

Có nhiều cách đưa secret từ secret manager đến workload. Chọn theo nền tảng, ngôn ngữ runtime, yêu cầu reload, mức độ nhạy cảm và khả năng vận hành.

### 6.1. Lấy secret qua API khi ứng dụng khởi động hoặc khi cần

Ứng dụng xác thực bằng workload identity, gọi secret manager và lấy giá trị được phép. Có thể lấy lúc khởi động hoặc theo nhu cầu.

Ưu điểm:

- Không cần ghi secret vào image.
- Ứng dụng có thể kiểm soát phiên bản, cache trong bộ nhớ và xử lý lỗi.
- Có thể lấy lại secret khi rotation nếu ứng dụng hỗ trợ refresh.

Điểm cần lưu ý:

- Ứng dụng cần thư viện và logic xác thực, retry, timeout, cache và refresh.
- Secret manager trở thành dependency trong giai đoạn khởi động hoặc runtime.
- Nếu lấy secret mỗi request, tăng latency và tải; thường cần cache có TTL phù hợp.
- Không log response hoặc exception chứa giá trị secret.

### 6.2. Mount secret thành file qua cơ chế được quản lý

Một agent hoặc CSI driver có thể xác thực workload và mount secret thành file trong filesystem của container hoặc pod.

Ưu điểm:

- Ứng dụng đọc file theo giao diện quen thuộc.
- Có thể hạn chế file chỉ được mount vào container cần dùng.
- Một số cơ chế hỗ trợ cập nhật file khi secret rotation.

Điểm cần lưu ý:

- Kiểm tra permission, owner, mode, mount path và khả năng đọc từ container khác.
- Không mount vào thư mục được phục vụ công khai hoặc đưa vào artifact.
- Ứng dụng có theo dõi thay đổi file và nạp lại an toàn không?
- Cần hiểu cập nhật file có nguyên tử hay không và ứng dụng xử lý file cũ thế nào.
- Xác minh file không còn sau khi pod hoặc workload bị xóa theo kỳ vọng của nền tảng.

### 6.3. Inject thành environment variable

Một số nền tảng có thể inject secret vào environment của container khi khởi chạy.

Ưu điểm là ứng dụng dễ đọc và không cần logic gọi secret manager. Tuy nhiên, environment variable có thể xuất hiện trong process inspection, crash dump, diagnostic bundle, cấu hình debug hoặc công cụ quản trị tùy nền tảng. Giá trị thường không tự cập nhật trong process đang chạy khi secret rotation.

Nếu dùng environment variable:

- Chỉ inject vào container thực sự cần.
- Hạn chế quyền xem cấu hình process và debug.
- Không in toàn bộ environment vào log hoặc startup diagnostics.
- Có kế hoạch restart/redeploy an toàn khi secret đổi.
- Kiểm tra pipeline, manifest và công cụ quan sát không lưu giá trị.

Không đưa secret vào build argument hoặc image layer. Giá trị build-time có thể tồn tại trong lịch sử layer, cache build hoặc metadata của image.

### 6.4. Agent hoặc sidecar

Agent chạy cạnh ứng dụng có thể đảm nhiệm xác thực, lấy secret, refresh và ghi file vào volume dùng chung. Cách này giảm logic tích hợp trong ứng dụng, nhưng thêm một thành phần cần vận hành.

Cần xác định agent có được cấp danh tính riêng hay dùng danh tính của pod, secret có được chia sẻ qua volume với container khác không, cách agent cập nhật file, hành vi khi agent lỗi và metric nào cho biết việc cấp phát đang thất bại.

### So sánh phương thức cấp phát

| Phương thức | Ưu điểm | Rủi ro/vận hành cần kiểm soát |
|---|---|---|
| API fetch | Chủ động, linh hoạt phiên bản và refresh | Logic xác thực/retry; dependency runtime; nguy cơ log response |
| File mount/CSI | Giao diện file, tách secret khỏi image | File permission, mount scope, reload và cập nhật nguyên tử |
| Environment variable | Dễ tích hợp với ứng dụng cũ | Khó rotation nóng; có thể lộ qua process/debug; cần restart |
| Agent/sidecar | Tách logic cấp phát khỏi ứng dụng | Thêm thành phần, volume, identity và failure mode |

Không có phương thức phù hợp cho mọi ứng dụng. Hãy chọn phương thức đáp ứng được yêu cầu bảo mật và khả năng cập nhật, sau đó kiểm chứng cách ứng dụng thực sự sử dụng secret.

## 7. Ví dụ cấu hình Kubernetes an toàn hơn

Kubernetes Secret là một đối tượng chứa dữ liệu nhạy cảm, nhưng việc lưu giá trị trong Kubernetes Secret không tự động bảo đảm bí mật. Dữ liệu được biểu diễn bằng base64 không phải mã hóa. Cần cấu hình encryption at rest cho datastore của cluster, RBAC tối thiểu, bảo vệ backup, audit và giới hạn quyền đọc Secret trong namespace.

Một hướng triển khai là dùng workload identity cùng external secret provider hoặc CSI driver để workload đọc secret từ kho được quản lý. Manifest dưới đây chỉ minh họa cấu trúc và dùng tham chiếu giả; không chứa giá trị bí mật:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: production
  annotations:
    identity.example.org/role: order-api-production
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.org/order-api:VERSION
          volumeMounts:
            - name: database-credential
              mountPath: /var/run/secrets/database
              readOnly: true
      volumes:
        - name: database-credential
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: order-api-database
~~~

Các tên miền, annotation, driver và resource trên chỉ là ví dụ. Cấu hình thực tế phụ thuộc cloud provider, plugin identity và phiên bản CSI driver. Cần xác minh:

- Service account chỉ được gắn với workload dự kiến.
- Trust relationship ánh xạ đúng cluster, namespace và service account.
- Secret provider class chỉ tham chiếu secret của Order API production.
- Pod chỉ mount volume vào container cần sử dụng.
- File được mount read-only và có permission phù hợp với user chạy ứng dụng.
- RBAC không cho workload đọc toàn bộ Kubernetes Secret trong namespace.
- Node, kubelet, control plane, backup và audit có kiểm soát truy cập phù hợp.
- Cơ chế cập nhật secret có hoạt động với driver đang dùng; ứng dụng có reload hoặc được restart có kiểm soát.

Nếu dùng Kubernetes Secret đồng bộ từ external store, cần hiểu dữ liệu có thể được sao chép vào etcd và tồn tại trong backup của cluster. Secret manager bên ngoài không loại bỏ yêu cầu bảo vệ bản sao bên trong cluster.

## 8. Không để secret đi vào mã nguồn, image và pipeline

Một secret có thể bị lộ ở nhiều nơi ngoài secret manager:

- File source, file cấu hình mặc định, test fixture hoặc sample.
- Git history, pull request, patch, issue hoặc log CI.
- Dockerfile, build argument, image layer, image metadata hoặc build cache.
- Helm values, manifest, Terraform plan/state hoặc file render.
- Environment variable được in ra khi debug.
- Log ứng dụng, exception, trace attribute, metric label hoặc crash dump.
- Artifact, backup, snapshot hoặc diagnostic bundle.
- Máy phát triển, shell history, clipboard hoặc file tạm.

Quy trình phát hành nên dùng secret reference hoặc workload identity để lấy giá trị tại runtime. Pipeline thường chỉ cần quyền triển khai workload và cấu hình tham chiếu, không cần đọc mọi secret production.

### Kiểm soát trong CI/CD

- Dùng secret scanning cho repository và lịch sử commit theo khả năng của công cụ.
- Chặn hoặc cảnh báo khi phát hiện credential trong diff, artifact và log.
- Dùng danh tính pipeline ngắn hạn, giới hạn theo repository, branch, environment hoặc deployment target.
- Không truyền secret qua command line argument nếu có thể xuất hiện trong process list hoặc log.
- Không bật debug output có thể in biến nhạy cảm.
- Hạn chế quyền tải artifact và truy cập build cache.
- Tách quyền phê duyệt triển khai khỏi quyền đọc secret runtime.
- Có quy trình xử lý khi secret bị commit nhầm: thu hồi/rotate trước, rồi xử lý lịch sử và bản sao theo quy định.

Secret scanning giúp phát hiện một số mẫu credential, nhưng không thay thế thiết kế cấp phát an toàn. Một token hợp lệ có thể không bị công cụ nhận diện, và một secret bị lộ cần được thu hồi ngay cả khi đã xóa khỏi commit mới nhất.

## 9. Rotation: thay secret mà không gây gián đoạn

Rotation là việc thay một secret hoặc credential bằng phiên bản mới theo lịch hoặc khi có sự kiện bảo mật. Rotation cần được thiết kế cùng ứng dụng và hệ thống đích. Chỉ cập nhật giá trị trong secret manager không có nghĩa ứng dụng đã sử dụng giá trị mới.

### Quy trình rotation có kiểm soát

1. Xác định owner, consumer, nơi lưu bản sao và hệ thống chấp nhận credential.
2. Tạo credential mới hoặc phiên bản secret mới theo cơ chế của hệ thống đích.
3. Cấp quyền cho workload đọc phiên bản mới; nếu có thể, cho phép giai đoạn chuyển tiếp có kiểm soát.
4. Cập nhật secret manager và phát tín hiệu refresh hoặc triển khai lại workload.
5. Xác minh ứng dụng đã kết nối hoặc ký/xác thực thành công bằng credential mới.
6. Theo dõi lỗi xác thực, request thất bại và consumer còn dùng credential cũ.
7. Thu hồi credential cũ sau khi xác nhận không còn consumer hợp lệ sử dụng.
8. Ghi nhận kết quả, thời điểm, owner và ngoại lệ.

Với hệ thống hỗ trợ hai credential đồng thời, có thể dùng quy trình overlap: credential mới được kích hoạt trước, ứng dụng chuyển sang dùng, rồi credential cũ mới bị thu hồi. Nếu hệ thống chỉ cho phép một credential, cần phối hợp thời điểm cập nhật và có phương án khôi phục rõ ràng.

### Rotation tự động và thủ công

Rotation tự động giảm phụ thuộc vào thao tác con người nhưng cần kiểm soát tương thích, retry, lỗi một phần và thông báo cho consumer. Rotation thủ công có thể cần thiết với nhà cung cấp hoặc hệ thống cũ, nhưng phải có lịch, ticket, người phê duyệt, người thực hiện và bằng chứng hoàn tất.

Đối với private key ký hoặc mã hóa, rotation có thể cần công bố public key mới, chấp nhận cả key cũ và mới trong thời gian chuyển tiếp, cập nhật key identifier và kiểm tra dữ liệu đã ký trước đó. Không thu hồi key cũ khi còn dữ liệu hoặc token hợp lệ cần xác minh bằng key đó, trừ khi xử lý sự cố yêu cầu thu hồi khẩn cấp.

## 10. Thu hồi, hết hạn và xử lý secret bị lộ

Khi credential bị lộ, có thể cần thu hồi ngay thay vì đợi đến kỳ rotation. Quy trình ứng phó nên xác định:

- Ai có quyền disable hoặc revoke credential khẩn cấp?
- Hệ thống đích mất bao lâu để áp dụng trạng thái thu hồi?
- Có thể xác định workload, user hoặc IP nào đã đọc secret qua audit log không?
- Có consumer nào vẫn dùng credential cũ và cần được chuyển đổi không?
- Có cần thay credential liên quan, session, token, certificate hoặc key được suy ra từ secret đó không?
- Làm sao xác minh credential cũ không còn được chấp nhận?
- Có cần điều tra log truy cập, hành động đã thực hiện và phạm vi dữ liệu bị ảnh hưởng không?

Thu hồi quyền đọc secret trong IAM và thu hồi chính credential ở hệ thống đích là hai hành động khác nhau. Nếu ứng dụng đã lấy secret và giữ trong bộ nhớ, xóa quyền đọc mới không tự động làm credential đó mất hiệu lực. Cần vô hiệu hóa credential tại nơi xác thực, đồng thời restart hoặc refresh workload khi phù hợp.

Với secret hết hạn, cảnh báo cần được gửi đủ sớm để owner có thời gian rotation. Theo dõi cả ngày hết hạn của secret, chứng chỉ và credential tại hệ thống đích; hai thời hạn có thể khác nhau.

## 11. Xử lý khi secret manager hoặc cơ chế cấp phát không sẵn sàng

Secret manager là một dependency quan trọng. Nhóm phải quyết định ứng dụng hành xử thế nào khi không thể lấy hoặc làm mới secret.

### Khi khởi động

Nếu secret bắt buộc không lấy được, ứng dụng thường nên fail startup hoặc không trở thành ready thay vì chạy với credential mặc định hoặc cấu hình rỗng. Log cần cho biết tên logical secret, loại lỗi và correlation ID, nhưng không in giá trị hoặc token.

Cần có retry với backoff và jitter, timeout, giới hạn thời gian khởi động, cảnh báo và hướng dẫn điều tra. Không để nhiều replica khởi động lại liên tục và đồng thời gọi secret manager với tốc độ cao.

### Khi đang chạy

Nếu ứng dụng đã có secret hợp lệ trong bộ nhớ và secret manager tạm thời gián đoạn, có thể tiếp tục sử dụng giá trị hiện tại trong thời gian chính sách cho phép. Cần xác định:

- Secret hiện tại có thể dùng đến khi nào?
- Ứng dụng có được phép tiếp tục khi không thể refresh không?
- Có nguy cơ credential đã bị revoke hoặc lộ không?
- Có thể phân biệt lỗi tạm thời của secret manager với lỗi xác thực tại hệ thống đích không?
- Khi hết thời hạn an toàn, ứng dụng sẽ ngừng nhận request, chuyển degraded mode hay dừng?

Không áp dụng stale secret một cách mù quáng. Nếu có dấu hiệu secret bị xâm phạm, cần ưu tiên thu hồi và chặn sử dụng credential cũ theo incident procedure.

### Khi hệ thống đích từ chối credential

Không lặp vô hạn với cùng credential. Ghi nhận lỗi xác thực, kiểm tra phiên bản secret đang dùng, thời điểm rotation, đồng bộ thời gian, quyền của workload và trạng thái credential tại hệ thống đích. Định tuyến cảnh báo đến owner của secret và owner của dịch vụ đích.

## 12. Audit, giám sát và phát hiện truy cập bất thường

Secret manager cần cung cấp audit log cho các thao tác quan trọng. Log nên ghi nhận:

- Danh tính workload hoặc người dùng đã thực hiện thao tác.
- Secret resource hoặc logical identifier được truy cập.
- Hành động: read, write, version, policy change, delete, rotate hoặc revoke.
- Thời điểm, nguồn truy cập và kết quả allow/deny.
- Request ID hoặc correlation ID để liên kết với hoạt động vận hành.

Audit log không được chứa giá trị secret, token đầy đủ hoặc payload nhạy cảm. Hạn chế quyền sửa/xóa log, xác định retention và bảo đảm nhóm điều tra có thể truy xuất khi cần.

### Tín hiệu nên giám sát

| Tín hiệu | Ý nghĩa | Hành động có thể cần |
|---|---|---|
| Secret read denied tăng | Policy sai, workload identity sai hoặc có truy cập trái phép | Kiểm tra principal, resource, deployment và policy |
| Một workload đọc secret ngoài danh sách dự kiến | Quyền quá rộng hoặc hành vi bất thường | Xác minh owner, thu hẹp quyền và điều tra |
| Secret được đọc với tần suất đột biến | Vòng lặp refresh, retry storm hoặc truy cập bất thường | Kiểm tra client, agent và nguồn request |
| Rotation thất bại | Credential mới chưa được tạo hoặc consumer chưa chuyển đổi | Kích hoạt runbook rotation và theo dõi credential cũ |
| Secret/certificate sắp hết hạn | Có nguy cơ gián đoạn xác thực | Thông báo owner và bắt đầu rotation |
| Secret manager latency/error tăng | Workload có thể không khởi động hoặc refresh được | Kiểm tra dependency, quota, network và phương án dự phòng |
| Policy thay đổi ngoài lịch | Có thể mở rộng quyền hoặc làm mất quyền hợp lệ | Xác minh change record và người thực hiện |

Metric và log ứng dụng nên dùng logical secret name hoặc version ID nếu cần, không gắn giá trị bí mật vào label. Tránh tạo metric cardinality cao từ từng token hoặc credential.

## 13. Ví dụ: cấp phát credential database cho Order API

Giả sử Order API chạy nhiều replica trong production và cần kết nối PostgreSQL. Mật khẩu database được lưu trong secret manager; mỗi pod có service account riêng và được liên kết với workload identity.

Luồng hoạt động:

1. Pod khởi động với service account của Order API.
2. Nền tảng cấp token danh tính ngắn hạn cho workload.
3. Secret provider xác thực token và kiểm tra policy của secret database production.
4. Chỉ secret cần thiết được mount read-only vào container Order API.
5. Ứng dụng đọc credential khi khởi tạo connection pool; không ghi credential vào log.
6. Dashboard theo dõi lỗi mount, lỗi xác thực database, thời gian hết hạn và trạng thái rotation.
7. Khi rotation, hệ thống tạo credential mới, cập nhật secret version, làm mới pod hoặc reload cấu hình theo thiết kế, xác minh kết nối rồi thu hồi credential cũ.

Các kiểm tra ORR:

- Pod staging không đọc được secret production.
- Payment worker không đọc được secret của Order API nếu không có yêu cầu đã phê duyệt.
- Service account không có quyền list hoặc đọc mọi secret trong namespace.
- Container phụ không được mount volume chứa credential.
- Nếu secret manager không truy cập được lúc khởi động, pod không trở thành ready và có cảnh báo rõ.
- Nếu secret manager gián đoạn sau khi ứng dụng đã khởi động, hành vi sử dụng credential hiện tại tuân theo chính sách đã định nghĩa.
- Rotation được thử trong môi trường phù hợp và chứng minh ứng dụng dùng phiên bản mới.
- Khi credential cũ bị revoke, kết nối mới bằng credential cũ bị từ chối; consumer hợp lệ đã chuyển đổi.
- Audit log ghi nhận workload đọc đúng secret và không chứa giá trị credential.

Ví dụ này cần được điều chỉnh theo cơ chế database authentication thực tế. Nếu dùng IAM database authentication hoặc credential ngắn hạn, ứng dụng có thể lấy token theo chu kỳ thay vì mount mật khẩu tĩnh. Khi đó phải kiểm tra thời hạn token, làm mới connection pool và hành vi của connection đang tồn tại.

## 14. Bằng chứng cần có trong hồ sơ ORR

Phần cấu hình và bí mật nên lưu các bằng chứng sau:

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Secret inventory | Logical name, mục đích, môi trường, owner, consumer, loại secret và ngày hết hạn |
| Secret manager design | Dịch vụ được quản lý, vùng, mã hóa, availability và trách nhiệm vận hành |
| Workload identity map | Workload, service account/principal, trust relationship và phạm vi danh tính |
| Access policy | Principal, resource, action, condition, environment và người phê duyệt |
| Delivery mechanism | API, file mount, CSI, agent hoặc environment injection; nơi ứng dụng đọc secret |
| Runtime handling | Cache/refresh, permission, reload, timeout và xử lý khi dependency lỗi |
| Rotation procedure | Lịch, bước chuyển đổi, overlap, kiểm chứng và thu hồi credential cũ |
| Revocation/incident runbook | Người có quyền revoke, phạm vi ảnh hưởng, điều tra và khôi phục |
| Audit evidence | Log allow/deny, policy change, secret read và retention |
| CI/CD controls | Secret scanning, pipeline identity, artifact protection và cách truyền tham chiếu |
| Test evidence | Positive/negative access test, rotation test, expiry và secret manager outage |
| Ownership | Owner secret, owner ứng dụng, nhóm nền tảng/bảo mật và kênh escalation |

Không đưa giá trị secret vào hồ sơ ORR, ticket hoặc ảnh chụp. Bằng chứng cần cho thấy policy, resource ID, version ID, kết quả kiểm thử và người xác nhận; giá trị bí mật không phải bằng chứng cần lưu.

## 15. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Secret quan trọng đã được kiểm kê và có owner chưa? | Có inventory, mục đích, consumer và vòng đời |
| Secret được lưu trong kho được quản lý chưa? | Có mã hóa, kiểm soát truy cập, audit và trách nhiệm rõ |
| Workload xác thực bằng danh tính phù hợp chưa? | Identity riêng hoặc bootstrap được kiểm soát, có thời hạn và owner |
| Quyền đọc có theo least privilege không? | Chỉ đọc đúng secret, action, version và environment |
| Quyền quản trị có tách khỏi quyền runtime không? | Workload không tự thay policy hoặc xóa secret |
| Cách cấp phát có được kiểm soát không? | File/API/env/agent có permission, reload và failure behavior rõ |
| Secret có thể bị lộ qua source, image, pipeline hoặc log không? | Có secret scanning và kiểm soát artifact/diagnostic |
| Rotation có thể thực hiện mà không gây gián đoạn không? | Có quy trình, kiểm thử, overlap hoặc kế hoạch restart |
| Credential cũ có thể thu hồi không? | Có owner, quyền revoke và bằng chứng xác minh |
| Secret manager outage có hành vi an toàn không? | Có timeout, retry, cache policy, alert và runbook |
| Audit và cảnh báo có đủ không? | Có log allow/deny, policy change, expiry và truy cập bất thường |
| Nhóm trực có thể xử lý sự cố không? | Có quyền phù hợp, hướng dẫn và tuyến escalation |

Nếu một secret production không có owner, workload dùng credential chia sẻ quá rộng, secret có thể bị in vào log hoặc không thể thu hồi khi lộ, đó là khoảng trống readiness cần được giải quyết hoặc được người có thẩm quyền chấp nhận với biện pháp giảm thiểu và thời hạn rõ ràng.

## 16. Những sai lầm thường gặp

**Lưu secret trong repository rồi xóa ở commit sau.** Giá trị có thể vẫn tồn tại trong Git history, fork, clone hoặc artifact. Hãy revoke/rotate credential và xử lý các bản sao theo quy trình.

**Cho mọi workload quyền đọc toàn bộ secret.** Một lỗi ở một ứng dụng có thể làm lộ credential của nhiều dịch vụ. Tách danh tính và policy theo workload, môi trường và resource.

**Dùng một credential dài hạn để bootstrap mọi workload.** Credential gốc trở thành điểm rủi ro lớn. Ưu tiên workload identity hoặc credential ngắn hạn; nếu chưa thể, giới hạn quyền và vòng đời của bootstrap credential.

**Coi base64 là mã hóa.** Kubernetes Secret và các file encode base64 vẫn chứa dữ liệu có thể khôi phục. Cần encryption at rest, RBAC, audit và bảo vệ backup.

**Đưa secret vào image hoặc build argument.** Giá trị có thể tồn tại trong layer, cache hoặc metadata. Lấy secret tại runtime qua danh tính được quản lý.

**Cho rằng cập nhật secret manager tự động cập nhật ứng dụng.** Environment variable thường không đổi trong process đang chạy; file mount hoặc agent cũng phụ thuộc cơ chế refresh và reload. Phải kiểm chứng consumer đã dùng phiên bản mới.

**Thu hồi quyền IAM nhưng quên credential tại hệ thống đích.** Workload có thể đã giữ bản sao secret. Khi cần chặn sử dụng, revoke credential ở nơi xác thực và xử lý consumer đang chạy.

**Rotation không có overlap hoặc kế hoạch tương thích.** Credential mới có thể được tạo nhưng ứng dụng cũ vẫn đang sử dụng credential cũ. Cần xác minh từng consumer trước khi revoke.

**Audit log ghi cả giá trị bí mật.** Log trở thành một bản sao có rủi ro cao và thường có nhiều người truy cập hơn secret manager. Chỉ ghi metadata cần thiết.

**Không có kế hoạch khi secret manager gián đoạn.** Retry không giới hạn có thể gây quá tải và pod restart liên tục. Xác định timeout, backoff, cache policy, readiness và runbook.

## 17. Tiêu chí hoàn tất cấp phát bí mật

Bước đánh giá có thể được xem là hoàn tất khi:

- Secret quan trọng có mục đích, owner, consumer và chính sách vòng đời rõ ràng.
- Secret được lưu trong cơ chế được quản lý với mã hóa, audit và trách nhiệm vận hành phù hợp.
- Workload xác thực bằng danh tính có thể kiểm chứng; credential bootstrap được kiểm soát nếu còn cần.
- Policy giới hạn quyền đọc theo principal, resource, action, environment, version và thời gian khi phù hợp.
- Quyền đọc runtime được tách khỏi quyền quản trị, rotation và xóa secret.
- Cách cấp phát secret đến ứng dụng được tài liệu hóa; permission, reload, cache và xử lý lỗi đã được kiểm chứng.
- Secret không bị nhúng vào source, image, build artifact, log, trace hoặc metric.
- Rotation, hết hạn và revoke có quy trình, owner, cảnh báo và bằng chứng thử nghiệm.
- Hành vi khi secret manager hoặc hệ thống đích không sẵn sàng được xác định và có runbook.
- Audit log đủ để truy vết truy cập và thay đổi policy nhưng không chứa giá trị bí mật.
- Nhóm trực có quyền, công cụ và đầu mối để xử lý lỗi cấp phát hoặc sự cố lộ secret.

Khi nhóm có thể chứng minh workload nào được đọc secret nào, bằng danh tính gì, qua cơ chế nào, trong thời gian bao lâu và có thể thay thế hoặc thu hồi ra sao, việc cấp phát bí mật mới có đủ cơ sở để được chấp nhận trong ORR.
