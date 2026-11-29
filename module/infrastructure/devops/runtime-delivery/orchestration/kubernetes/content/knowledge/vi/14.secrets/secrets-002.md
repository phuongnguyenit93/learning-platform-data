# Phân biệt mã hóa base64 với mã hóa bảo vệ dữ liệu

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn**.

Ở chương **Secret**, bài này giải thích một nhầm lẫn bảo mật rất phổ biến: **giá trị được biểu diễn dưới dạng base64 trong YAML của Kubernetes Secret không có nghĩa giá trị đó đã được mã hóa bảo mật**.

Sau bài học, bạn có thể:

1. Phân biệt **encoding (biểu diễn dữ liệu)**, **encryption (mã hóa bảo mật)** và **hashing (băm)**.
2. Giải thích cách Kubernetes xử lý `Secret.data`, `Secret.stringData` và loại Secret như `Opaque` hoặc `kubernetes.io/tls`.
3. Phân tích dữ liệu Secret trên đường từ công cụ triển khai đến **API server, etcd, kubelet và container**, xác định lớp bảo vệ nào cần thiết ở mỗi bước.
4. Đọc đúng ý nghĩa của TLS in transit, **encryption at rest** cho tài nguyên API và các giải pháp dùng KMS.
5. Nhận diện các đường lộ bí mật qua RBAC, Git, shell history, logs, môi trường tiến trình, container và backup.
6. Thực hành với **giá trị giả hoàn toàn không nhạy cảm**, so sánh Secret được dùng qua biến môi trường và volume, đồng thời kiểm chứng thay đổi của Secret.

> **Quy tắc an toàn:** Không dùng mật khẩu/token/cert thật trong ví dụ, không ghi Secret thật vào commit Git và không dán kết quả `kubectl get secret -o yaml` từ production vào ticket, chat hay CI log. Bài lab chỉ dùng chuỗi giả như `demo-only-not-real`.

## 1. Encoding không phải encryption

### 1.1. Base64 dùng để **biểu diễn byte**, không để giữ bí mật

**Base64 encoding** chuyển dãy byte thành tập ký tự văn bản tiện để đặt trong JSON, YAML hoặc một giao thức xử lý text. Nó có tính chất:

- Hai bên có thể **encode** và **decode** mà không cần một secret key.
- Tất cả người đọc được chuỗi base64 đều có thể tự decode để lấy byte ban đầu.
- Đây là phép biến đổi có thể đảo ngược theo chuẩn biểu diễn; không đảm bảo tính bí mật, tính toàn vẹn hay xác thực.
- Một số chuỗi base64 có dấu `=` ở cuối do padding, nhưng dấu này **không** mang ý nghĩa bảo mật.

Ví dụ trên Bash với một giá trị công khai dùng cho lab:

```bash
# Chuỗi giả công khai; ví dụ này không chứa credential thật.
printf '%s' 'demo-only' | base64
# ZGVtby1vbmx5

printf '%s' 'ZGVtby1vbmx5' | base64 --decode
# demo-only
```

Tùy hệ điều hành, cú pháp decode có thể là `base64 -d`, `base64 --decode` hoặc `base64 -D`. Điều cốt lõi: **không có mật khẩu hay khóa giải mã nào được yêu cầu**.

Nếu một attacker đọc được `data.password: ZGVtby1vbmx5`, attacker không phải phá mật mã: chỉ cần decode. Vì vậy, gọi base64 là “mã hóa password trong Secret” mà không giải thích sẽ tạo **cảm giác an toàn sai**.

### 1.2. Encryption cần **khóa** và thuật toán bảo vệ

**Encryption** biến plaintext thành ciphertext theo một thuật toán và khóa thích hợp. Bên không có quyền truy cập khóa giải mã không thể đơn giản dùng một lệnh base64 decode để lấy lại plaintext.

Ví dụ các cơ chế bảo vệ khác nhau:

- **TLS** mã hóa lưu lượng trên đường truyền giữa client và Kubernetes API server khi xác thực/kết nối được cấu hình đúng.
- **Encryption at rest** trên API server, khi được bật cho Secret, mã hóa giá trị được lưu trong etcd.
- **KMS** giúp tích hợp quản lý khóa và mã hóa dữ liệu với một hệ thống quản lý khóa, tùy kiến trúc và phiên bản cluster.

Encryption không tự giải quyết mọi rủi ro: ứng dụng cần dùng dữ liệu **dạng đọc được** ở một thời điểm; danh tính có quyền API đọc Secret cũng có thể nhận lại nội dung bí mật qua API. Bảo vệ khóa, quyền truy cập, backup và môi trường runtime vẫn cần thiết.

### 1.3. Hashing cũng khác hai cơ chế trên

**Hashing** tạo giá trị băm, thường dùng kiểm tra dữ liệu hoặc lưu **password verifier** khi kết hợp thuật toán băm mật khẩu thích hợp, salt và cấu hình chống brute-force.

| Cơ chế | Có thể đảo ngược trực tiếp? | Cần khóa bí mật để lấy plaintext? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Base64 encoding** | **Có**, decode trực tiếp | **Không** | Biểu diễn byte dưới dạng text |
| **Encryption** | Có, nếu được cấp khóa/phương thức phù hợp | **Có**, theo thiết kế bảo mật | Giữ bí mật khi lưu trữ/truyền tải |
| **Hashing mật khẩu** | Không có thao tác “giải mã” để lấy password gốc | Không theo nghĩa khóa giải mã | Xác minh mật khẩu mà không cần lưu plaintext |

Không dùng base64 để lưu password của người dùng như thể đó là hash. Cũng không coi mã băm thông thường (như SHA-256 trực tiếp trên password) là giải pháp password storage hoàn chỉnh; ứng dụng cần một cơ chế password hashing phù hợp, chẳng hạn Argon2id, bcrypt hoặc scrypt theo tiêu chuẩn tổ chức.

**Tóm tắt:** base64 trả lời “**biểu diễn byte thế nào?**”; encryption trả lời “**ai có thể đọc dữ liệu?**”; hashing mật khẩu trả lời “**làm sao xác minh bí mật mà không phải lưu lại nó?**”.

## 2. Kubernetes Secret chứa gì?

`Secret` là object API, thường thuộc **một namespace**, dùng lưu lượng nhỏ dữ liệu như password ứng dụng, token, chứng chỉ TLS, Docker registry credentials hoặc dữ liệu nhạy cảm khác.

Một Secret có thể được Pod tham chiếu để nạp dữ liệu vào biến môi trường, mount thành file hoặc dùng trong một số chức năng tích hợp (ví dụ image pull). Kubernetes Secret có giới hạn kích thước **1 MiB cho một object Secret**; không dùng làm kho lưu tập tin lớn hoặc cơ sở dữ liệu.

### 2.1. `data`: các giá trị trong biểu diễn base64

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-secret
  namespace: secret-lab
type: Opaque
data:
  example: ZGVtby1vbmx5
```

Ở đây `example` là tên key; `ZGVtby1vbmx5` là biểu diễn base64 của `demo-only`. **Không có lớp encryption nào được tạo ra chỉ vì giá trị đặt trong `data`.**

YAML này chứa chuỗi mã hóa biểu diễn mà ai đọc được có thể giải mã. Một file Git có Secret.data base64 không hề được bảo vệ tốt hơn chỉ vì nó khó đọc bằng mắt thường.

### 2.2. `stringData`: cách nhập plaintext thuận tiện

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-secret
  namespace: secret-lab
type: Opaque
stringData:
  example: demo-only
```

`stringData` cho phép gửi giá trị dưới dạng string bình thường; **API server chuyển nội dung đó thành dữ liệu Secret tương ứng khi ghi object**. Khi đọc object từ API, giá trị được trả về thông thường nằm trong `data` ở dạng base64, chứ không còn một bản `stringData` được quản lý như field có thể đọc độc lập.

Điểm khác biệt:

| Field | Khi viết manifest | Khi đọc lại Secret | Rủi ro cần nhớ |
| --- | --- | --- | --- |
| `data` | Phải đưa giá trị đã base64 encode | API trả dữ liệu dưới dạng chuỗi base64 | Decode được; Git/CI log vẫn có thể lộ dữ liệu |
| `stringData` | Ghi chuỗi trực tiếp | API lưu/hiển thị dưới `data` | Plaintext xuất hiện ngay trong manifest và công cụ áp dụng |

Hai field không phải hai mức bảo mật. `stringData` thuận tiện cho tạo Secret và demo, nhưng không tương thích tốt với một số workflow **server-side apply**; trong production hãy chọn luồng quản trị Secret đã kiểm thử thay vì nghĩ có thể commit giá trị `stringData` vào Git.

### 2.3. Khi cùng key xuất hiện ở cả `data` và `stringData`

Về mặt API, nếu bạn cung cấp cùng key ở hai field, nội dung từ `stringData` **được ưu tiên** khi xử lý Secret. Điều này có thể làm cấu hình cuối khác với giá trị base64 mà người review nhìn thấy.

Tránh trộn hai cách định nghĩa trên cùng một key. Hãy dùng một luồng tạo/rotate rõ ràng và kiểm tra đối tượng cuối cùng bằng công cụ an toàn, nhưng **không công khai giá trị Secret thật để “verify”**.

### 2.4. Secret type không biến base64 thành encryption

Những `type` thường gặp:

| Secret type | Mục đích tiêu biểu | Lưu ý |
| --- | --- | --- |
| `Opaque` | Key/value tùy ý | Không áp đặt schema bảo mật cho ứng dụng |
| `kubernetes.io/tls` | Chứng chỉ và private key TLS | Thường dùng key `tls.crt` và `tls.key`; bảo vệ private key là bắt buộc |
| `kubernetes.io/dockerconfigjson` | Credential truy cập container registry | Nội dung vẫn cần bảo vệ khỏi log/Git/RBAC sai |
| `kubernetes.io/basic-auth` | Username/password dạng text | Không tự triển khai HTTP authentication cho ứng dụng |
| `kubernetes.io/ssh-auth` | Khóa SSH | Khả năng lộ private key phải được kiểm soát |
| `bootstrap.kubernetes.io/token` | Một loại token phục vụ bootstrap theo cơ chế phù hợp | Không phải lựa chọn để giữ mọi application secret |

Những loại này giúp API và workload hiểu **cấu trúc và mục đích**, không thay đổi nguyên tắc dữ liệu phải được bảo vệ bằng quyền truy cập, TLS, encryption at rest và vận hành đúng.

Với ServiceAccount, Kubernetes hiện đại thường ưu tiên token **ngắn hạn/bound** qua TokenRequest và projected service account token, thay vì tự động tạo Secret token lâu dài cho mọi ServiceAccount. Không gán nhầm toàn bộ rủi ro token cho định dạng Secret.

## 3. Dữ liệu Secret đi qua những lớp nào?

Một Secret có thể đi từ người phát triển đến cluster theo luồng sau:

```mermaid
flowchart TD
    A["Nguồn credential / hệ thống quản lý bí mật"]
    B["CLI, GitOps, CI/CD hoặc external secret controller"]
    C["Kubernetes API server\nTLS + Authentication + Authorization"]
    D[("etcd\nEncryption at rest nếu được cấu hình")]
    E["Kubelet trên node chạy Pod"]
    F["Pod: secret volume / env / image pull"]
    G["Ứng dụng xử lý giá trị plaintext cần thiết"]
    A --> B
    B -->|"API request qua TLS"| C
    C -->|"Ghi tài nguyên API"| D
    D -->|"Đọc qua API server"| C
    C -->|"Giá trị được cung cấp tới node theo quyền phù hợp"| E
    E --> F --> G
```

Các lớp bảo vệ không thay thế nhau:

1. **Source/CI/CD:** bí mật không nên được commit, in vào logs hoặc nằm trong image.
2. **Kết nối tới API server:** dùng TLS và xác minh danh tính endpoint, bảo vệ kubeconfig/credential của client.
3. **Kubernetes API:** authentication, RBAC và admission quyết định ai có thể tạo, sửa, đọc hoặc làm lộ Secret qua workload.
4. **etcd:** nếu encryption at rest được cấu hình cho loại tài nguyên phù hợp, byte lưu ở tầng storage được bảo vệ theo cơ chế đã chọn.
5. **Node/kubelet:** cần giới hạn quyền truy cập host, dữ liệu được chuyển đến node và cách kubelet trình bày Secret cho container.
6. **Ứng dụng:** phải bảo vệ bí mật **sau khi nó đã được giải mã để sử dụng**, tránh log, debug endpoint, crash dump hoặc gửi qua kết nối không bảo mật.

**Một lớp bị thiếu không được tự động bù bằng lớp khác.** Ví dụ, TLS bảo vệ đường truyền nhưng không mã hóa bản sao Secret đã nằm trong Git; encryption at rest bảo vệ dữ liệu lưu trong etcd nhưng không ngăn tài khoản có quyền `get secrets` đọc qua API.

## 4. Encryption at rest cho Secret trong etcd

### 4.1. Vì sao cần bảo vệ dữ liệu lúc lưu?

API server lưu trạng thái cluster vào **etcd**. Secret là một loại tài nguyên API, và nội dung của nó có thể nằm trong hệ thống lưu trữ control plane. Nếu chỉ dựa vào `data` base64, người có bản sao dữ liệu etcd có thể tìm cách giải mã biểu diễn đó.

Kubernetes hỗ trợ **encryption at rest** thông qua cấu hình ở **API server**, áp dụng cho các loại tài nguyên đã được chỉ định trong cấu hình. Tùy môi trường (kubeadm, Kubernetes tự quản, managed Kubernetes), cơ chế này **có thể đã bật hoặc chưa bật**; không được khẳng định mọi cluster đều encrypt Secret trong etcd chỉ vì đã tạo object loại `Secret`.

Khi được cấu hình đúng:

- API server mã hóa dữ liệu phù hợp **trước khi lưu** vào etcd.
- Khi một client được phép đọc Secret qua API, API server trả lại giá trị theo định dạng API (thường `data` base64), tức client có quyền vẫn nhận được **byte nội dung gốc sau khi decode**.
- Cấu hình provider, khóa, thứ tự provider và quy trình rotate key quyết định mức bảo vệ dữ liệu khi lưu.
- Bản backup/snapshot, log, dữ liệu lưu trữ ngoài API server và bí mật đã tồn tại trước khi bật encryption cần được đánh giá riêng.

**Không chỉnh encryption configuration trên control plane theo bài lab này.** Thay đổi sai có thể khiến API server không giải mã được dữ liệu đã lưu hoặc gây gián đoạn nghiêm trọng. Quản trị viên cluster cần runbook, kiểm thử backup/restore, quản lý khóa và quy trình chuyển đổi/rotation tương ứng phiên bản.

### 4.2. KMS và các dạng quản lý khóa

Kubernetes có thể dùng các **encryption providers** được hỗ trợ trong cấu hình API server; việc tích hợp với **Key Management Service (KMS)** giúp tách quản lý khóa khỏi một số thành phần ứng dụng và hỗ trợ các chính sách quản trị khóa.

Điều cần phân biệt:

| Cơ chế | Chống được gì? | Không tự chống được gì? |
| --- | --- | --- |
| `data` base64 | Vấn đề biểu diễn byte trong YAML/JSON | Đọc trộm giá trị |
| TLS API client ↔ API server | Nghe lén/chỉnh sửa lưu lượng trên đường truyền khi xác thực đúng | Lộ Secret trong Git, quyền API quá rộng, plaintext trong Pod |
| Encryption at rest API server ↔ etcd storage | Đọc dữ liệu lưu trong etcd nếu attacker không có khóa thích hợp | Client hợp lệ được phép `get`, Pod bị xâm nhập, bản sao plaintext khác |
| KMS quản lý khóa | Hỗ trợ bảo vệ/rotation/quản trị khóa theo thiết kế | Tự động phân quyền từng Secret đến mọi người dùng hoặc ngăn app log credential |
| RBAC | Giới hạn ai được gọi API hoặc thao tác workload | Mã hóa byte trong etcd, kiểm soát mạng TCP giữa Pod |
| Secret volume/env | Cung cấp giá trị cho Pod theo yêu cầu | Biến plaintext thành dữ liệu không thể bị lộ trong container |

Với môi trường managed, cần xem tài liệu/sự bảo đảm thực tế của nhà cung cấp về encryption at rest và quyền truy cập khóa. Câu “KMS đã bật” không đủ để chứng minh mọi backup, mọi bản sao và mọi hệ thống thứ ba đều được mã hóa theo cùng chính sách.

### 4.3. Rotation khóa không đồng nghĩa rotation credential

Hai hoạt động thường bị nhầm:

- **Rotate encryption key của etcd/KMS:** thay khóa dùng để bảo vệ dữ liệu đã lưu. Credential ứng dụng (ví dụ password database) có thể vẫn là **cùng giá trị**.
- **Rotate application secret:** thay password/token/private key mà ứng dụng dùng để kết nối hệ thống khác. Cần phối hợp với hệ thống đích, workload và thời gian chuyển đổi.

Nếu password database đã lộ, chỉ rotate khóa encryption at rest **không thu hồi** password bị lộ. Ngược lại, thay password ứng dụng không tự đảm bảo bản backup etcd cũ đã được bảo vệ bằng cấu hình khóa mới.

## 5. Base64 trong Git, manifest và CI/CD vẫn là lộ bí mật

Một manifest như:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: prod-db-credential
type: Opaque
data:
  password: YW55b25lLWNhbi1kZWNvZGU=
```

chỉ chứa **chuỗi minh họa không nhạy cảm**; vẫn cho thấy người đọc repository có thể decode dữ liệu. Việc commit Secret.data base64 vào Git tạo rủi ro:

- Giá trị có thể tồn tại lâu trong **lịch sử Git**, kể cả sau khi xóa một commit hoặc file ở HEAD.
- CI/CD có thể ghi manifest, patch, diff, command-line arguments hoặc stderr vào logs.
- Artifact, cache, backup và bản sao workspace có thể giữ dữ liệu.
- Nhân viên có quyền đọc repo nhưng không nên biết credential sản xuất vẫn có thể giải mã nội dung.
- Secret scanning đơn giản có thể bỏ sót một chuỗi mã hóa biểu diễn; không được dùng base64 để “né” scanner.

### 5.1. Hướng quản lý Secret an toàn hơn

Tùy tổ chức, có thể dùng:

- **Hệ thống quản lý bí mật bên ngoài** và controller tích hợp để cấp/rotate Secret hoặc cung cấp dữ liệu khi runtime cần.
- **GitOps secret encryption** với hệ thống quản lý khóa (ví dụ cơ chế Sealed Secrets hoặc SOPS theo kiến trúc đã chọn): lưu **ciphertext thực sự** trong Git, quản lý khóa/khả năng decrypt ở đúng trust boundary.
- **Secrets Store CSI Driver** hoặc giải pháp tương đương để cung cấp giá trị từ secret manager cho Pod theo chính sách, chú ý cách đồng bộ/lưu bản sao vào Kubernetes Secret nếu bật.
- **CI/CD secret variables** và identity-based access, tránh ghi credential thành artifact hoặc in ra output.

Mỗi giải pháp vẫn có trade-off về audit, rotation, blast radius, tính sẵn sàng của secret manager, versioning và startup dependency. **Không có giải pháp nào cho phép ứng dụng dùng password mà tuyệt đối không bao giờ có plaintext trong memory hoặc runtime.**

### 5.2. Những cách tạo Secret có thể lộ qua CLI

Ví dụ lệnh minh họa cú pháp:

```bash
# Chỉ dùng chuỗi giả. Không đưa password thật sau --from-literal trên máy dùng chung.
kubectl create secret generic demo-credential \
  -n secret-lab \
  --from-literal=username=demo-user \
  --from-literal=password=demo-only-not-real
```

`--from-literal` thuận tiện cho lab nhưng với credential thật có nguy cơ xuất hiện trong **shell history**, process arguments, terminal recording hoặc pipeline logs.

Tạo từ file `--from-file` tránh đặt plaintext trực tiếp trong argument, **nhưng file đầu vào vẫn nhạy cảm** và phải được cấp quyền file, mã hóa/lưu trữ, dọn dẹp theo chính sách. Dùng hệ thống cấp bí mật phù hợp thường tốt hơn việc lưu một plaintext file tạm trên máy cá nhân.

Không bật chế độ shell debug `set -x` quanh đoạn tạo/rotate Secret thật; không chạy `kubectl get secret ... -o json` rồi đẩy nguyên output vào hệ thống quan sát chung.

## 6. RBAC và namespace: ai có thể đọc Secret?

Secret thường là tài nguyên **namespaced**: `secret/demo-credential` ở `secret-lab` khác với Secret cùng tên ở namespace khác. Tuy nhiên, namespace **không tự động tạo ranh giới bảo mật hoàn chỉnh**; quyền đọc qua API phụ thuộc authentication/RBAC/admission và các quyền quản trị khác.

### 6.1. Những quyền nhạy cảm cần xét

Để đọc một Secret theo tên, danh tính thường cần quyền `get` trên resource `secrets` trong namespace tương ứng. Quyền `list` hoặc `watch` với Secret có thể làm lộ dữ liệu của **nhiều** Secret, không chỉ metadata.

```bash
# Các lệnh kiểm tra quyền; không in giá trị Secret.
kubectl auth can-i get secrets -n secret-lab
kubectl auth can-i list secrets -n secret-lab
kubectl auth can-i watch secrets -n secret-lab
kubectl auth can-i get secret/demo-credential -n secret-lab
```

Nếu một nhóm chỉ cần xem **tên** Secret để chẩn đoán, cấp `list secrets` có thể là quá rộng vì phản hồi API chứa `data`. Hãy thiết kế quyền cụ thể, service account riêng và công cụ quan sát không tiết lộ giá trị.

### 6.2. Pod đọc Secret qua volume không cần app tự có quyền API get Secret

Đây là điểm tinh tế:

1. Người/công cụ triển khai tạo Pod với tham chiếu tới Secret.
2. Kubernetes/kubelet lấy Secret theo cơ chế hệ thống khi Pod cần sử dụng.
3. Container đọc dữ liệu đã được cung cấp qua file hoặc env.

**Ứng dụng không bắt buộc phải có Role cho phép `get secrets` qua Kubernetes API** chỉ để đọc file Secret được mount đúng cách. Vì vậy, cấp cho ServiceAccount của Pod quyền `list/get secrets` để “giúp Secret mount hoạt động” thường **không cần thiết** và mở rộng bề mặt tấn công.

Ngược lại, danh tính có quyền **tạo/chỉnh sửa Pod hoặc exec vào Pod** có thể có nhiều con đường gián tiếp để tiếp cận giá trị Secret mà Pod sử dụng, tùy admission, Pod Security, workload permissions và isolation. Khi đánh giá quyền trên Secret, **không chỉ** nhìn `get secrets`.

### 6.3. Ví dụ Role giới hạn đọc đúng một Secret

Nếu một controller thực sự cần gọi API để đọc một Secret cụ thể, có thể giới hạn bằng `resourceNames`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-credential"]
    verbs: ["get"]
```

**Đây chỉ là định nghĩa Role, chưa cấp quyền cho ai**; cần RoleBinding trỏ tới chủ thể được phê duyệt. Tránh cấp `list/watch` toàn namespace nếu controller chỉ cần `get` một object đã biết tên. Role và RoleBinding không mã hóa dữ liệu; chúng chỉ giới hạn truy cập API theo quyền đã cấp.

## 7. Secret được đưa vào Pod bằng những cách nào?

Hai cách phổ biến nhất là **biến môi trường** và **Secret volume**.

### 7.1. Dùng làm biến môi trường

```yaml
containers:
  - name: app
    image: busybox:1.36
    env:
      - name: DB_PASSWORD
        valueFrom:
          secretKeyRef:
            name: demo-credential
            key: password
```

Khi container khởi chạy, giá trị Secret được nạp vào **environment** của tiến trình. Rủi ro bao gồm ứng dụng tự in env trong debug, crash dump, trace hoặc các lệnh thu thập trạng thái tiến trình.

**Quan trọng:** Khi object Secret được sửa, environment của **container đang chạy không được tự động cập nhật**. Muốn ứng dụng nhận giá trị mới theo cách này, cần khởi chạy lại container/Pod hoặc rollout có kiểm soát.

### 7.2. Mount Secret thành file

```yaml
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: credential-files
        mountPath: /etc/demo-credential
        readOnly: true
volumes:
  - name: credential-files
    secret:
      secretName: demo-credential
```

Kubelet trình bày key của Secret dưới dạng file tương ứng trong mount, ví dụ `/etc/demo-credential/password`. Trên Linux, Kubernetes thường dùng một cơ chế lưu Secret volume trong bộ nhớ (như `tmpfs`) và bảo vệ theo cơ chế node/kubelet; đừng suy ra mọi hệ điều hành/runtime hay mọi đường lộ đã được xóa bỏ.

**Cập nhật có điều kiện:** Secret volume thông thường có thể được kubelet cập nhật khi Secret thay đổi, nhưng việc đồng bộ là **eventual** (có độ trễ) và **ứng dụng phải đọc lại file** mới dùng giá trị mới. Mount thông qua `subPath` **không nhận cập nhật tự động** theo cùng cơ chế.

### 7.3. So sánh hai cách tiêu thụ

| Tiêu chí | Env từ Secret | Secret volume |
| --- | --- | --- |
| Cách ứng dụng nhận dữ liệu | Giá trị trong biến môi trường khi khởi động container | Đọc file ở mount path |
| Secret thay đổi khi Pod đang chạy | **Không tự cập nhật** giá trị env | Kubelet có thể cập nhật nội dung file sau độ trễ nếu mount thông thường |
| Ứng dụng có tự reload? | Thông thường cần restart/redeploy | Cần ứng dụng đọc lại hoặc có cơ chế reload |
| Rủi ro lộ | In env, dump tiến trình, log, debug | Quyền đọc file, lỗi mount, log nội dung file |
| Phạm vi tiếp cận | Mỗi container được inject theo cấu hình | Mỗi container mount volume theo cấu hình |
| Khi nên dùng | Ứng dụng chỉ đọc config lúc startup, có kế hoạch rollout khi rotate | Ứng dụng hỗ trợ reload file/chứng chỉ hoặc cần quyền file cụ thể |

Không có đáp án “volume luôn an toàn hơn env” trong mọi threat model. Quan trọng là quyền tối thiểu trong container, app không log giá trị và cơ chế rotate/reload đã được thử nghiệm.

### 7.4. Secret thiếu key hoặc không tồn tại

Nếu Pod tham chiếu Secret/key bắt buộc nhưng Secret chưa tồn tại, kubelet có thể báo `CreateContainerConfigError` hoặc lỗi mount và Pod chưa hoạt động bình thường. Kiểm tra:

```bash
kubectl get secret demo-credential -n secret-lab
kubectl describe pod POD_NAME -n secret-lab
kubectl get events -n secret-lab --sort-by=.metadata.creationTimestamp
```

Không cần in giá trị password để xác minh **Secret đã tồn tại, tên/key có đúng, namespace có khớp**. Các trường `optional: true` của tham chiếu Secret có thể làm hệ thống tiếp tục khi Secret/key chưa có, nhưng chỉ phù hợp khi ứng dụng thực sự chịu được cấu hình vắng mặt.

## 8. Rotation: thay credential không chỉ là sửa `Secret.data`

Một vòng thay credential cần phối hợp **hệ thống cấp phát, Kubernetes Secret và ứng dụng tiêu thụ**.

Ví dụ password database:

1. Đánh giá hệ thống đích có hỗ trợ **hai credential cùng hợp lệ** trong thời gian chuyển đổi hay không.
2. Tạo credential mới trong secret manager và giới hạn người có quyền xem.
3. Cập nhật Secret bằng luồng đã phê duyệt hoặc dùng Secret version/name mới.
4. Đảm bảo ứng dụng **nạp lại** giá trị: rollout Pod nếu dùng env; reload file hoặc restart nếu dùng mount nhưng ứng dụng không hỗ trợ hot reload.
5. Kiểm tra ứng dụng thật sự kết nối được bằng credential mới.
6. Thu hồi credential cũ khi không còn client sử dụng, rồi kiểm tra log/backup/traces không lưu plaintext ngoài dự kiến.

**Không thu hồi credential cũ trước khi workload mới sẵn sàng**, trừ khi tình huống là phản ứng sự cố lộ khóa đòi hỏi hành động khẩn cấp. Ngược lại, đừng giữ credential cũ vô thời hạn vì “đã sửa Secret rồi”.

### 8.1. Mutable và immutable Secret

Kubernetes hỗ trợ `immutable: true` cho Secret. Với loại này, dữ liệu Secret không thể bị sửa như một Secret mutable thông thường sau khi đã tạo; muốn thay phiên bản thường phải tạo object mới phù hợp và thay tham chiếu/rollout theo kế hoạch.

`immutable` giúp giảm thay đổi ngoài ý muốn và có lợi về hành vi watch/kubelet ở một số quy mô, nhưng **không tự mã hóa thêm dữ liệu**, không thay thế RBAC và không có nghĩa Secret không thể bị xóa bởi danh tính có quyền.

### 8.2. Dùng annotation checksum để kích hoạt rollout khi cần

Với Deployment dùng env từ Secret, cập nhật Secret **không tự làm Deployment tạo Pod mới**. Một cách thường gặp trong Helm/GitOps là gắn **checksum của dữ liệu đã được quản lý an toàn** vào `spec.template.metadata.annotations`, để khi source secret thay đổi thì Pod template đổi và tạo rollout.

Lưu ý:

- Annotation chỉ là **tín hiệu đổi template**; nó không phải nơi đặt plaintext hoặc giá trị Secret.
- Workflow phải thực sự tính lại checksum và áp Deployment khi Secret thay đổi; Kubernetes **không tự tính checksum**.
- Hash/định danh không được lựa chọn theo cách làm lộ nội dung có entropy thấp; đánh giá chính sách metadata/logging.
- Rollout không chứng minh credential mới đã hoạt động; vẫn cần smoke test.

## 9. Thực hành: thấy tận mắt base64 không bảo vệ nội dung

Lab có ba mục tiêu: tạo Secret bằng `stringData` với dữ liệu giả, xem API trả `data` base64, rồi quan sát sự khác nhau giữa **env** và **mount file** khi Secret bị cập nhật.

### 9.1. Chuẩn bị an toàn

Yêu cầu cluster lab, namespace riêng, quyền tạo Secret/Pod và image `busybox:1.36` có thể tải được. Các ví dụ dùng **giá trị công khai không nhạy cảm**:

```text
username = demo-user
password = demo-only-not-real
```

Kiểm tra context để không thao tác nhầm cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create secrets -n default
kubectl auth can-i create pods -n default
kubectl create namespace secret-lab
```

Nếu `secret-lab` đã tồn tại và có tài nguyên của người khác, **không dùng/xóa namespace đó**. Chọn một namespace lab riêng rồi thay tên namespace trong các manifest/lệnh bên dưới.

### 9.2. Tạo Secret bằng `stringData`

Tạo file `demo-secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credential
  namespace: secret-lab
  labels:
    lesson: secret-base64
type: Opaque
stringData:
  username: demo-user
  password: demo-only-not-real
```

Áp dụng:

```bash
kubectl apply -f demo-secret.yaml
kubectl get secret demo-credential -n secret-lab
kubectl describe secret demo-credential -n secret-lab
```

Thông thường `kubectl describe secret` hiển thị tên key và kích thước dữ liệu chứ không in plaintext. Tuy nhiên, việc “không nhìn thấy password ở output describe” **không chứng minh Secret đã được mã hóa**.

### 9.3. Quan sát API trả base64 và decode chuỗi giả

Chỉ với Secret có dữ liệu **demo không nhạy cảm** này:

```bash
kubectl get secret demo-credential -n secret-lab \
  -o jsonpath='{.data.username}{"\n"}'

kubectl get secret demo-credential -n secret-lab \
  -o yaml
```

Bạn sẽ thấy key `username` được biểu diễn dưới `data` bằng base64, tương đương:

```text
ZGVtby11c2Vy
```

Kiểm chứng:

```bash
printf '%s' 'ZGVtby11c2Vy' | base64 --decode
# demo-user
```

Đây là bằng chứng trực tiếp rằng **người có quyền đọc Secret qua API lấy lại được plaintext**, ngay cả khi encryption at rest được bật trong etcd. **Không thực hiện lệnh in/decode này với credential thật trong ticket, terminal có ghi hình hay CI pipeline**.

### 9.4. Tạo Pod dùng cả env và Secret volume

Tạo file `secret-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-consumer
  namespace: secret-lab
  labels:
    lesson: secret-base64
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      env:
        - name: DEMO_USERNAME
          valueFrom:
            secretKeyRef:
              name: demo-credential
              key: username
      volumeMounts:
        - name: credential-files
          mountPath: /etc/demo-credential
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: credential-files
      secret:
        secretName: demo-credential
```

Hai đường tiêu thụ Secret trong cùng Pod:

- Biến env `DEMO_USERNAME` lấy từ key `username`.
- File `/etc/demo-credential/username` và `/etc/demo-credential/password` được tạo nhờ secret volume.

`automountServiceAccountToken: false` vì container lab không gọi Kubernetes API trực tiếp. Mount Secret **không yêu cầu** container được cấp quyền `get secrets` trong RBAC của ServiceAccount.

Áp dụng và quan sát:

```bash
kubectl apply -f secret-consumer.yaml
kubectl wait --for=condition=Ready pod/secret-consumer \
  -n secret-lab --timeout=120s

kubectl describe pod secret-consumer -n secret-lab
```

Vì tất cả giá trị đều là **dữ liệu giả** trong lab, có thể in ra để xác minh:

```bash
kubectl exec -n secret-lab secret-consumer -c reader -- \
  sh -c 'printf "env=%s file=%s\n" "$DEMO_USERNAME" "$(cat /etc/demo-credential/username)"'
```

Kỳ vọng:

```text
env=demo-user file=demo-user
```

**Không** sao chép cách `cat`/`printf` này vào production với secret thật: giá trị có thể được thu thập trong log, history hoặc bản ghi của terminal.

### 9.5. Thay Secret và so env với volume

Chỉ dùng giá trị giả, patch Secret:

```bash
kubectl patch secret demo-credential -n secret-lab \
  --type=merge \
  -p '{"stringData":{"username":"demo-user-v2","password":"demo-only-rotated"}}'
```

Chờ kubelet đồng bộ volume thông thường (có thể có độ trễ), rồi kiểm tra:

```bash
kubectl exec -n secret-lab secret-consumer -c reader -- \
  sh -c 'printf "env=%s file=%s\n" "$DEMO_USERNAME" "$(cat /etc/demo-credential/username)"'
```

Kỳ vọng sau khi volume được đồng bộ:

```text
env=demo-user file=demo-user-v2
```

Đây là điểm cần quan sát:

1. Environment của **container hiện đang chạy vẫn giữ giá trị lúc startup**.
2. Secret volume thông thường **có thể được cập nhật sau một khoảng trễ**.
3. Ứng dụng đọc file một lần lúc startup có thể vẫn dùng dữ liệu cũ ngay cả khi file đã đổi; phải có cơ chế reload.

Nếu file chưa thay ngay, kiểm tra Pod/Secret, đường mount và chờ kubelet sync; không kết luận Secret chưa được cập nhật chỉ sau một lần đọc vài giây. Nếu bạn dùng `subPath` mount vào một file đơn lẻ, cơ chế cập nhật tự động này **không hoạt động** như mount Secret thông thường.

### 9.6. Tại sao API read và encryption at rest không mâu thuẫn?

Người học có thể thắc mắc: “Nếu etcd được mã hóa, sao `kubectl get secret` vẫn đọc được?”

Vì đó là **hai lớp khác nhau**. API server có trách nhiệm lưu và lấy dữ liệu theo cấu hình, và sau khi một caller được **authentication + authorization** cho phép đọc Secret, API server cung cấp dữ liệu qua HTTPS theo schema Secret API. Base64 ở `data` chỉ là định dạng biểu diễn, hoàn toàn không cho biết etcd đang lưu dưới dạng nào.

Lab này **không chứng minh cluster đã bật hay chưa bật encryption at rest**; việc đó phải được kiểm tra ở cấu hình hạ tầng/control plane theo quy trình quản trị.

### 9.7. Dọn tài nguyên lab

```bash
kubectl delete pod secret-consumer -n secret-lab
kubectl delete secret demo-credential -n secret-lab

# Chỉ xóa namespace khi do bạn tạo riêng, không có dữ liệu cần giữ.
kubectl delete namespace secret-lab
```

Không chạy lệnh xóa namespace nếu đã có workload khác trong đó. Nếu giữ namespace chung, chỉ xóa đúng Pod và Secret demo. Các manifest `demo-secret.yaml`/`secret-consumer.yaml` nằm trên máy của bạn chỉ chứa giá trị giả; với credential thật cần chính sách xử lý file, artifact và lịch sử riêng.

## 10. Những tình huống lộ Secret phổ biến

### 10.1. “Đã base64 nên commit được vào Git”

**Sai.** Người đọc repository decode được; lịch sử Git và artifact vẫn giữ dữ liệu ngay cả khi file bị xóa khỏi commit mới.

**Hướng xử lý:** Không commit plaintext/base64 của credential thật. Dùng hệ thống secret management hoặc encryption thực sự cho GitOps. Nếu lỡ commit, **rotate credential** trước; xóa file/làm sạch history chỉ là phần giảm phạm vi lộ sau đó.

### 10.2. “Đã bật encryption at rest nên mọi người có quyền get đều không xem được”

**Sai.** Encryption at rest bảo vệ bytes lưu ở etcd trong phạm vi cấu hình. Một caller được RBAC cho phép đọc Secret vẫn nhận dữ liệu qua API và decode được.

**Hướng xử lý:** Thiết kế RBAC tối thiểu, giới hạn RoleBinding/ClusterRoleBinding, bảo vệ kubeconfig và audit những hành động nhạy cảm.

### 10.3. “App không có get secrets nên không thể làm lộ Secret đã mount”

**Sai.** App đọc được file/env trong container theo thiết kế, không cần quyền API get Secret. Nếu Pod bị chiếm quyền, attacker có thể truy cập dữ liệu mà container có quyền đọc.

**Hướng xử lý:** Pod Security, container securityContext, quyền trên file và mount, giảm network egress theo chính sách thích hợp, kiểm soát exec/debug và vòng đời credential.

### 10.4. “Secret đổi thì mọi container dùng giá trị mới ngay”

**Sai.** Env của container đang chạy không đổi; volume có thể được cập nhật sau độ trễ, nhưng ứng dụng phải reload, còn `subPath` không nhận cập nhật tự động.

**Hướng xử lý:** Định nghĩa kế hoạch rotation dựa trên cách tiêu thụ Secret, readiness/rollout và xác nhận credential cũ đã được thu hồi.

### 10.5. “Chỉ cần giữ Secret trong một namespace là tách biệt hoàn toàn”

**Sai.** Namespace giúp phân nhóm API; RBAC cấp quyền liên namespace, quyền tạo Pod/exec, operator hoặc cluster-admin có thể làm mở rộng phạm vi truy cập. Node, kubelet và control plane cũng là thành phần dùng chung.

**Hướng xử lý:** Đánh giá toàn bộ trust boundary, quyền API, admission, NetworkPolicy và hardening node. Khi cần tenant isolation mạnh hơn, cân nhắc tách cluster theo threat model.

### 10.6. “KMS encryption tự bảo vệ cả bản backup, shell history và log”

**Sai.** KMS/encryption at rest hoạt động trong phạm vi tích hợp; một bản dump môi trường, screenshot, Git patch hoặc artifact pipeline chứa plaintext nằm **ngoài** phạm vi ấy.

**Hướng xử lý:** Inventory mọi nơi dữ liệu đi qua, backup encryption, log redaction, quy trình thu hồi và quyền truy cập khóa.

## 11. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân cần xét | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| Pod `CreateContainerConfigError` | Secret/key bắt buộc không tồn tại, sai namespace hoặc tham chiếu lỗi | `kubectl describe pod` và Events; `get secret` để kiểm tra tên/key, không in giá trị |
| Pod bị `ContainerCreating` lâu | Secret volume, kubelet, CSI/mount hoặc vấn đề node | Pod Events, trạng thái node, driver/projection theo môi trường |
| App nhận password cũ sau rotation | Env không cập nhật khi container đang chạy, ứng dụng cache giá trị | Kiểm tra cách consume; rollout/reload có kiểm soát |
| Secret volume chưa thấy giá trị mới | Kubelet sync có độ trễ, Secret chưa đổi, dùng `subPath` | Đọc Pod spec, Secret resourceVersion, mount mode; không lộ giá trị |
| `kubectl get secret` bị `Forbidden` | RBAC thiếu quyền trong namespace, context sai | `kubectl config current-context`, `kubectl auth can-i`, RoleBinding |
| Secret có `data` nhưng value nhìn như ký tự ngẫu nhiên | Base64 representation | Với dữ liệu giả có thể decode; với production không in ra log |
| Ứng dụng lộ token trong logs | App in env, config, exception hoặc header | Thu hồi token, giảm log, redaction, kiểm tra artifact và audit |
| Đã bật encryption at rest nhưng vẫn đọc Secret qua API | Bình thường: caller có quyền được API server cung cấp dữ liệu | Giới hạn RBAC; encryption at rest không thay authorization |
| Sau đổi Secret, Service vẫn trả lỗi | Workload chưa reload, downstream credential chưa đổi đồng bộ | Kiểm tra rollout, app logs đã redact, readiness và hệ thống đích |
| Secret bị xóa nhưng volume hoặc dữ liệu vẫn ở nơi khác | Pod/runtime/backups/caches hoặc file đã sao chép có vòng đời riêng | Rà soát bản sao, thu hồi credential, không chỉ xóa object API |
| Pod restart do Secret bị thay | Có thể do operator/reloader hoặc Pod template thay đổi, không phải hành vi tự động của mọi Secret | Kiểm tra Deployment events, annotations và công cụ reconcile |

Các lệnh **chủ yếu chỉ đọc metadata** để điều tra:

```bash
kubectl config current-context
kubectl get secrets -n NAMESPACE
kubectl describe secret SECRET_NAME -n NAMESPACE
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE --sort-by=.metadata.creationTimestamp
kubectl auth can-i get secrets -n NAMESPACE
```

**Cẩn trọng:** `kubectl get secret -o json/yaml`, `kubectl exec ... printenv`, `kubectl logs` và lệnh debug chạy trong Pod có thể xuất giá trị thực nếu ứng dụng hoặc tool in ra. Chỉ chia sẻ metadata/trạng thái đã được rà soát, không in password để chứng minh một vấn đề RBAC.

## 12. Checklist bảo vệ Secret theo từng lớp

- [ ] **Nguồn bí mật:** Secret thật không nằm trong source code, image, ConfigMap công khai hoặc Git dưới dạng plaintext/base64.
- [ ] **Định dạng:** mọi người trong team hiểu `data` base64 là encoding, `stringData` là plaintext input; cả hai không phải encryption.
- [ ] **Truyền tải:** client–API server qua TLS được xác thực; kubeconfig/token và chứng chỉ được bảo vệ.
- [ ] **Quyền API:** kiểm soát `get/list/watch` Secret cùng các quyền tạo Pod, exec/debug, RoleBinding và ClusterRoleBinding.
- [ ] **Lưu trữ:** xác minh encryption at rest của tài nguyên Secret theo chính sách cluster; quản lý KMS/khóa và backup riêng.
- [ ] **Namespace:** Secret ở đúng namespace; không coi namespace là ranh giới an ninh duy nhất.
- [ ] **Pod:** mỗi container chỉ được nạp Secret cần thiết; tránh automount API token khi không dùng Kubernetes API.
- [ ] **Runtime:** giảm quyền container, hạn chế exec/logging nhạy cảm, bảo vệ Secret file và credential trong memory.
- [ ] **Cập nhật:** biết app dùng env hay mounted files; đã thử reload, subPath và chiến lược rollout.
- [ ] **Rotation:** có kế hoạch đồng bộ credential mới ở cả hệ thống cấp phát và ứng dụng; thu hồi giá trị cũ đúng lúc.
- [ ] **Tính bất biến:** hiểu `immutable: true` nếu dùng; quản lý version/name mới khi cần.
- [ ] **Sự cố lộ bí mật:** ưu tiên revoke/rotate, sau đó điều tra Git history, CI logs, backups, artifact và audit.
- [ ] **Quan sát:** dashboard/alerts chỉ ghi metadata cần thiết, không chứa plaintext của Secret.
- [ ] **Khôi phục:** backup/restore cluster và secret manager được mã hóa, phân quyền và kiểm thử; kiểm tra liệu restore có đưa credential đã thu hồi quay lại không.

## 13. Câu hỏi tự kiểm tra

1. Tại sao một Secret có `data.password` ở dạng base64 vẫn có thể bị đọc bởi người có quyền `get secrets`?
2. Base64 khác encryption và hashing ở đâu? Cơ chế nào cần khóa?
3. `stringData` có “an toàn hơn” `data` vì được Kubernetes chuyển thành base64 khi lưu không?
4. TLS tới API server bảo vệ những gì? Tại sao nó không bảo vệ bản plaintext trong Git?
5. Khi bật encryption at rest, một user được phép đọc Secret qua API có còn đọc được giá trị không?
6. Vì sao việc mã hóa dữ liệu trong etcd không thay thế RBAC hoặc hardening node?
7. Pod dùng `secretKeyRef` để nạp env có tự nhận password mới khi Secret bị patch không?
8. Khi Secret mount dưới dạng volume thông thường, app có lập tức dùng giá trị mới không? Trường hợp `subPath` thì sao?
9. Một ứng dụng chỉ đọc Secret volume có cần ServiceAccount với quyền API `get secrets` không?
10. Vì sao `kubectl create secret --from-literal=password=...` có rủi ro trên máy thật?
11. Nếu password đã bị lộ trong Git, chỉ xóa file và rotate khóa KMS có đủ không?
12. Trường `immutable: true` bảo vệ Secret theo khía cạnh nào và không bảo vệ khía cạnh nào?
13. Tại sao quay lui Deployment về image cũ có thể không sửa được lỗi Secret rotation?
14. Vì sao không thể khẳng định một cluster mã hóa Secret ở etcd chỉ bằng việc nhìn thấy `data` chứa base64?

**Gợi ý:** (1) decode không cần khóa; (2) base64 biểu diễn, encryption cần khóa, hash mật khẩu dùng xác minh; (3) không; (4) bảo vệ dữ liệu khi truyền, không bảo vệ Git; (5) có, API server phục vụ caller hợp lệ; (6) quyền API và plaintext runtime là các lớp khác; (7) không, cần restart/reload thích hợp; (8) volume cập nhật eventual, app phải đọc lại, `subPath` không tự nhận cập nhật; (9) không chỉ để mount; (10) history/process arguments/log; (11) không, phải rotate credential thực và rà soát bản sao; (12) giới hạn sửa data sau tạo, không phải encryption; (13) hệ thống đích và workload phải dùng credential tương thích; (14) base64 là định dạng phản hồi API, không chứng minh cấu hình at-rest.

## Tổng kết

**Base64 là encoding, không phải encryption.** Kubernetes Secret dùng `data` với biểu diễn base64 hoặc `stringData` để nhận plaintext thuận tiện; cả hai **không tự bảo vệ bí mật** nếu người không phù hợp đọc được manifest hoặc phản hồi API. Secret chỉ an toàn trong một **hệ thống bảo vệ nhiều lớp**: nguồn và pipeline không làm lộ credential, TLS bảo vệ truyền tải, API server kiểm soát truy cập, encryption at rest/KMS bảo vệ dữ liệu lưu theo cấu hình, kubelet và container được harden, ứng dụng không log giá trị và có quy trình rotate/revoke.

Khi vận hành Kubernetes, cần hiểu đường đi của Secret từ **API → etcd → node → ứng dụng**, tránh đánh đồng “đã base64” với “đã mã hóa”, đồng thời phân biệt cập nhật **env** và **Secret volume**. Kiểm thử bằng dữ liệu giả, giới hạn quyền truy cập và xác minh từng lớp bảo vệ sẽ giúp triển khai workload theo trạng thái mong muốn mà không tạo thêm một điểm lộ bí mật trong quá trình debug hoặc rollout.
