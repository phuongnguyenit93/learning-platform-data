# Chống drift giữa default và deployment

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **secure default**, **baseline bảo mật**, cấu hình mong muốn và cấu hình đang chạy; nhận diện *configuration drift* và *security drift*.
2. Truy vết cách một mặc định an toàn có thể bị thay đổi qua biến môi trường, bản build, chart, IaC, thao tác triển khai và sửa đổi trực tiếp trong runtime.
3. Thiết kế **bất biến bảo mật** (*security invariants*) và các ngoại lệ theo môi trường mà không vô tình biến ngoại lệ thành mặc định chung.
4. Kết hợp kiểm tra trước triển khai, chính sách tự động, quan sát trạng thái thực tế và quy trình khắc phục để phát hiện và ngăn drift.
5. Đánh giá tác động tới ranh giới tin cậy, đặc quyền tối thiểu, phòng vệ chiều sâu và khả năng phục hồi khi mặc định và môi trường triển khai không còn nhất quán.

## 1. Vấn đề: cấu hình mặc định an toàn chưa bảo đảm hệ thống đang chạy an toàn

Một nhóm phát triển thiết kế ứng dụng quản lý tài liệu với các mặc định:

- Tài liệu mới **riêng tư**, chỉ chia sẻ khi được cấp quyền rõ ràng.
- API quản trị chỉ được truy cập qua mạng quản trị.
- Dịch vụ chạy bằng tài khoản có quyền tối thiểu.
- Nhật ký không chứa token hoặc nội dung nhạy cảm.
- Giao tiếp tới hệ thống phụ thuộc dùng kênh mã hóa và xác minh danh tính.

Tuy vậy, khi triển khai lên production, một giá trị override cũ bật chế độ công khai cho tài liệu, một rule mạng mở API quản trị ra Internet hoặc tài khoản của dịch vụ được gán quyền rộng để xử lý sự cố. Khi đó, mã nguồn có **secure defaults** nhưng hệ thống vận hành thực tế không còn giữ được mức bảo vệ đó.

Sự khác biệt có thể xuất phát từ cấu hình, quy trình hoặc quyền hạn. Đây là vấn đề **drift**: trạng thái hiện hành đi lệch khỏi trạng thái đã được xác định và phê duyệt.

> **Quy tắc cốt lõi:** Bảo mật là thuộc tính của **toàn bộ hệ thống được triển khai**, không chỉ là thuộc tính của giá trị mặc định trong mã nguồn, file mẫu hoặc tài liệu kiến trúc.

Muốn chống drift, kiến trúc cần xác định giá trị mong muốn, kiểm tra đường đi từ source tới runtime, quan sát liên tục trạng thái thực tế và có cách đưa hệ thống về trạng thái an toàn.

## 2. Phân biệt default, baseline, desired state và actual state

Những khái niệm sau thường bị trộn lẫn, dẫn đến kiểm tra sai thứ cần kiểm tra:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Secure default** | Giá trị an toàn nếu không có cấu hình bổ sung | `DOCUMENT_PUBLIC_BY_DEFAULT=false` |
| **Security baseline** | Tập yêu cầu tối thiểu được tổ chức phê duyệt cho một loại hệ thống | Tài khoản ứng dụng không có quyền quản trị; chỉ mở cổng cần thiết |
| **Desired state** | Trạng thái mục tiêu cụ thể của một triển khai, gồm override đã được phê duyệt | Production có 3 replica, chỉ ingress công khai được phép, đường quản trị riêng |
| **Actual/observed state** | Cấu hình và hành vi thật sự tại thời điểm quan sát | Ingress đang mở thêm đường `/admin`; pod chạy với quyền cao hơn dự kiến |
| **Drift** | Chênh lệch không được phép hoặc chưa được quản lý giữa trạng thái thực và trạng thái mong muốn | Thao tác sửa trực tiếp trên cluster làm lệch manifest đã phê duyệt |

**Không phải mọi khác biệt với default đều là drift.** Production có thể cần nhiều replica hơn môi trường thử nghiệm, hoặc một tính năng được bật có chủ đích sau đánh giá rủi ro. Một override hợp lệ phải được thể hiện trong **desired state** hiện hành, có lý do, phạm vi và cơ chế kiểm chứng.

Ngược lại, nếu default được siết chặt ở phiên bản mới nhưng một file overlay cũ vẫn ghi đè bằng giá trị thiếu an toàn, hệ thống có thể vẫn “khớp manifest” mà **không khớp baseline bảo mật mới**. Vì vậy, cần đồng thời so sánh:

1. **Baseline ↔ desired state:** mục tiêu triển khai có tuân thủ các yêu cầu an toàn tối thiểu không?
2. **Desired state ↔ actual state:** hệ thống đang chạy có đúng với cấu hình đã được phê duyệt không?
3. **Hành vi thực ↔ giả định thiết kế:** cấu hình nhìn có vẻ đúng nhưng quyền hoặc đường truy cập thực tế có bị mở rộng không?

### 2.1. Hai kiểu drift cần nhận diện

**Deployment drift** là sự lệch giữa cấu hình khai báo và hệ thống đang chạy, chẳng hạn một kỹ sư sửa thủ công quyền của service account trong production mà không cập nhật nguồn cấu hình.

**Baseline/security drift** là sự suy giảm chuẩn an toàn qua thời gian: mô hình quyền bị nới lỏng, bộ default mới bị override bởi cấu hình cũ, môi trường mới thiếu một lớp bảo vệ hoặc ngoại lệ tạm thời biến thành vĩnh viễn. Baseline drift có thể xảy ra ngay cả khi công cụ triển khai báo “đồng bộ” vì chính trạng thái mong muốn đã không còn an toàn.

## 3. Mặc định bị thay đổi ở đâu trên hành trình triển khai?

Một giá trị trong mã nguồn có thể bị tác động bởi nhiều lớp. Cần xem xét **thứ tự ưu tiên và nguồn gốc** của cấu hình thay vì giả định rằng “không thấy override” tức là default sẽ được áp dụng.

```mermaid
flowchart LR
    A["Yêu cầu bảo mật<br/>baseline / invariants"]
    B["Mặc định trong mã<br/>và thư viện"]
    C["Build / cấu hình đóng gói"]
    D["IaC / chart / overlay<br/>theo môi trường"]
    E["Deployment pipeline<br/>secrets / variables"]
    F["Runtime thực tế<br/>process / network / identity"]
    G["Đo kiểm và quan sát<br/>effective state"]
    A --> B --> C --> D --> E --> F --> G
    G -. "Phát hiện lệch và khắc phục" .-> A
```

Các điểm thay đổi phổ biến:

| Điểm thay đổi | Ví dụ drift | Tác động |
| --- | --- | --- |
| **Application config** | Giá trị an toàn trong mã bị biến môi trường ghi đè | Đổi hành vi mặc định khi tạo dữ liệu, xác thực, ghi log |
| **Build artifact** | Tạo image khác với commit đã review; gắn tag có thể trỏ sang bản build mới | Mất tính truy vết và tính nhất quán của bản triển khai |
| **IaC, Helm, Kustomize** | Overlay production giữ `enableAdminEndpoint: true` | Bề mặt tấn công tăng dù cấu hình mẫu đã sửa |
| **CI/CD variables** | Biến bảo mật bị đặt thành giá trị khác giữa pipeline và cluster | Kết quả triển khai khó tái hiện |
| **Secret/config store** | Giá trị hoặc quyền đọc secret bị thay đổi không qua review | Rủi ro lộ bí mật hoặc cấp quyền sai |
| **Hệ điều hành/container** | Pod được cấp quyền cao hoặc mount dữ liệu nhạy cảm | Nới phạm vi ảnh hưởng khi tiến trình bị xâm phạm |
| **Cloud IAM, network, ingress** | Security group mở cổng hoặc vai trò dịch vụ nhận thêm quyền | Vượt ranh giới tin cậy, mở đường truy cập |
| **Thao tác runtime** | Sửa trực tiếp service, policy, database role trong sự cố | Desired state và actual state lệch nhau |
| **Phụ thuộc bên ngoài** | Thay đổi hành vi mặc định của công cụ, dịch vụ được quản lý hoặc bản cập nhật | Kiểm soát từng đúng trước đây không còn đủ |

Không phải mọi lớp đều tồn tại trong cùng một sản phẩm; quan trọng là nhóm **liệt kê đúng các nguồn cấu hình của hệ thống mình**, ai có thể sửa từng nguồn và kiểm tra điều gì xảy ra nếu nguồn đó biến mất.

### 3.1. Thứ tự ưu tiên cấu hình là một quyết định bảo mật

Giả sử một ứng dụng dùng các lớp cấu hình theo thứ tự:

```text
Giá trị mặc định trong ứng dụng
      ↓ ghi đè bởi
File cấu hình theo môi trường
      ↓ ghi đè bởi
Biến môi trường / secret store
      ↓ có thể bị ghi đè bởi
Tham số dòng lệnh hoặc cơ chế runtime
```

Thứ tự này **chỉ là ví dụ**; mỗi framework và hệ thống có quy tắc riêng. Nếu không kiểm tra quy tắc ưu tiên thực tế, hai người có thể đọc cùng một file nhưng dự đoán khác nhau về hành vi khi chạy.

Ngoài ra, **thiếu biến** khác với **biến rỗng**, và giá trị chuỗi `"false"` không phải boolean `false` trong mọi ngôn ngữ. Phải parse và xác minh rõ, thay vì chấp nhận bất kỳ chuỗi khác rỗng là `true`.

## 4. Đặt bất biến bảo mật làm rào chắn cho override

*Security invariant* là điều kiện **phải đúng ở mọi môi trường thuộc phạm vi áp dụng**, bất kể cách triển khai cụ thể. Ví dụ đối với dịch vụ quản lý tài liệu:

- API quản trị phải yêu cầu danh tính quản trị hợp lệ và phân quyền theo hành động.
- Tài liệu chưa được chia sẻ phải không thể được truy cập bởi tổ chức khác.
- Thông tin xác thực không được ghi vào log.
- Tài khoản xử lý tài liệu không được có quyền quản trị toàn bộ nền tảng.
- Kết nối chứa dữ liệu nhạy cảm phải được bảo vệ theo chính sách truyền dữ liệu của tổ chức.
- Khi không xác minh được quyền, thao tác nhạy cảm phải bị từ chối.

**Invariant khác với tham số vận hành.** Số replica, tài nguyên CPU và hostname thường có thể thay đổi theo môi trường. Ngược lại, “ứng dụng không được tự ý đọc dữ liệu của tenant khác” phải đúng dù chạy trên laptop, staging hay production.

Một bảng chính sách hữu ích:

| Thuộc tính | Bất biến hay được phép khác môi trường? | Chính sách |
| --- | --- | --- |
| Tài liệu mặc định là riêng tư | **Bất biến** | Không cho phép đổi thành công khai mặc định |
| Bỏ qua xác thực API dữ liệu | **Bất biến** | Không được bật trong môi trường có dữ liệu thật |
| Mức ghi log | **Có điều kiện** | Dev có thể chi tiết hơn, nhưng không được ghi secret ở bất kỳ môi trường nào |
| Public ingress cho API người dùng | **Có điều kiện** | Chỉ bật theo thiết kế định tuyến, có TLS và lớp kiểm soát truy cập phù hợp |
| Endpoint quản trị | **Bất biến về kiểm soát** | Không được bỏ qua xác thực; đường truy cập giới hạn theo chính sách |
| Số replica | **Tham số vận hành** | Thay đổi theo tải, không làm suy yếu kiểm soát bảo mật |
| Quyền service account | **Bất biến về đặc quyền tối thiểu** | Chỉ cấp quyền tương ứng nhiệm vụ, kể cả khi khắc phục sự cố |

Nếu có ngoại lệ bất khả kháng, phải mô tả **ai phê duyệt, tác động gì, giới hạn ở đâu, hết hạn khi nào và biện pháp bù trừ**. Một ngoại lệ bị copy thành cấu hình mẫu cho mọi môi trường có thể tạo ra một baseline mới thiếu an toàn mà không ai nhận ra.

## 5. Ví dụ thực hành: một biến cấu hình làm lệch secure default

Giả sử ứng dụng hỗ trợ cờ `PUBLIC_DOCUMENTS_BY_DEFAULT`. Giá trị an toàn là `false`. Nếu đọc biến như sau, cờ có thể bật ngoài ý muốn:

```ts
// Dễ sai: chuỗi "false" vẫn là truthy trong JavaScript.
const publicByDefault = Boolean(process.env.PUBLIC_DOCUMENTS_BY_DEFAULT);
```

Khi pipeline khai báo `PUBLIC_DOCUMENTS_BY_DEFAULT=false`, giá trị biến thực tế là chuỗi `"false"`. Kết quả của `Boolean("false")` là `true` và tài liệu mới có thể bị tạo ở trạng thái công khai.

Phương án đúng cần **parse chặt chẽ, mặc định an toàn và từ chối cấu hình sai**:

```ts
function parseBoolean(
  name: string,
  raw: string | undefined,
  secureDefault: boolean
): boolean {
  if (raw === undefined) return secureDefault;
  if (raw === "true") return true;
  if (raw === "false") return false;
  throw new Error("Invalid boolean configuration: " + name);
}

const deploymentEnv = process.env.DEPLOY_ENV ?? "production";
if (!["development", "staging", "production"].includes(deploymentEnv)) {
  throw new Error("Unknown deployment environment");
}

const publicByDefault = parseBoolean(
  "PUBLIC_DOCUMENTS_BY_DEFAULT",
  process.env.PUBLIC_DOCUMENTS_BY_DEFAULT,
  false
);

// Invariant bảo mật: không cho phép bật hành vi này ở bất cứ môi trường nào
// có dữ liệu người dùng. Ví dụ đơn giản này áp dụng cho mọi môi trường.
if (publicByDefault) {
  throw new Error("Security invariant violated: documents must default to private");
}
```

Đây là **ví dụ mã minh họa**, không phải bộ cấu hình production hoàn chỉnh. Ngoài việc validate khi khởi động, chính sách tạo tài liệu phải được thực thi trong tầng nghiệp vụ hoặc dữ liệu để các đường gọi khác không thể bỏ qua. Với yêu cầu nhạy cảm, việc ứng dụng **từ chối khởi động khi cấu hình vi phạm invariant** thường an toàn hơn là âm thầm bật chức năng nguy hiểm.

Mặc định giá trị môi trường là `production` trong ví dụ cũng giúp tránh trường hợp thiếu biến `DEPLOY_ENV` bị tự động coi là môi trường dev có quyền rộng. Nếu một sản phẩm bắt buộc phải xác định rõ môi trường, cũng có thể yêu cầu biến hiện diện và từ chối khởi động khi thiếu; lựa chọn phải được ghi trong chính sách.

### 5.1. Phân biệt *fail secure* với ngừng dịch vụ không cần thiết

Nếu chỉ dịch vụ tạo bản xem trước tài liệu sai cấu hình, kiến trúc nên **cô lập phần xem trước** thay vì cho phép nó chạy với quyền quản trị để giữ tính năng. Tùy hệ thống, có thể vô hiệu hóa phần xem trước trong khi các chức năng đọc tài liệu đã được phân quyền vẫn hoạt động. Điều quan trọng là không biến lỗi cấu hình thành một đường cấp quyền rộng.

## 6. Ví dụ triển khai: bảo vệ mặc định của một container

Với Kubernetes, một `Deployment` có thể thể hiện rõ một số lựa chọn cứng hóa. Ví dụ rút gọn dưới đây minh họa các **điều kiện ở tầng runtime**; tên image và cấu hình chỉ để minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-api
  template:
    metadata:
      labels:
        app: document-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: example.invalid/document-api@sha256:<digest-da-xac-minh>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**Cách đọc ví dụ:**

- Không tự mount token service account nếu workload không cần gọi Kubernetes API; nếu thật sự cần, phải dùng service account và quyền API tối thiểu.
- Chạy không phải root, từ chối tăng đặc quyền, giới hạn Linux capabilities và dùng seccomp profile phù hợp.
- Filesystem gốc chỉ đọc; ứng dụng muốn ghi cache hoặc file tạm cần mount volume phù hợp và giới hạn quyền ghi.
- Dùng **digest image đã xác minh** để trỏ tới đúng artifact; placeholder trong ví dụ phải được thay trước khi triển khai.
- Khai báo giới hạn tài nguyên để giảm phạm vi tác động khi một tiến trình bị quá tải.

Đây **không phải checklist đầy đủ**. Cần xét thêm quyền truy cập mạng, ingress, cơ chế xác thực người dùng, secrets, phân quyền workload, chính sách runtime và cách kiểm tra hành vi ứng dụng. Cấu hình `runAsNonRoot` không tự bảo đảm image có thể chạy với UID không phải root; phải kiểm thử với image thật.

### 6.1. Drift có thể xảy ra dù manifest an toàn

Giả sử manifest nguồn dùng `automountServiceAccountToken: false`, nhưng một chart hoặc overlay thay đổi thành `true`. Hoặc sau triển khai, một tài khoản đủ quyền trực tiếp sửa `Deployment` trên cluster.

Khi đó cần hai bước kiểm tra:

1. **Trước triển khai:** kiểm tra **manifest cuối cùng sau khi render và áp dụng override**, không chỉ file base. Cấu hình cuối cùng phải thỏa các policy bắt buộc.
2. **Sau triển khai:** đọc và so sánh **đối tượng thực đang tồn tại** với desired state; phân biệt khác biệt hợp lệ do hệ thống quản lý tự thêm trường với thay đổi có tác động bảo mật.

Ví dụ, số replica có thể được một bộ điều chỉnh tự động thay đổi hợp lệ; nhưng mở rộng quyền RBAC hoặc public ingress không nên được bỏ qua với lý do “runtime có nhiều trường khác với file nguồn”.

## 7. Những cách chống drift ở nhiều tầng

Chống drift hiệu quả đòi hỏi **nhiều lớp phòng vệ**. Nếu chỉ kiểm tra tại build, một thay đổi thủ công sau triển khai có thể lọt qua. Nếu chỉ chạy scanner định kỳ, cấu hình sai có thể tồn tại cho tới lần quét tiếp theo.

| Lớp kiểm soát | Cách áp dụng | Rủi ro được giảm |
| --- | --- | --- |
| **Mặc định trong ứng dụng** | Dùng giá trị an toàn, parse và validate nghiêm ngặt, thực thi bất biến khi khởi động và khi xử lý yêu cầu | Thiếu biến, biến sai kiểu, cấu hình mở rộng quyền |
| **Nguồn cấu hình có version** | IaC, chart, policy được quản lý bằng Git, có owner và review thay đổi | Cấu hình khó truy vết, sửa âm thầm |
| **Kiểm tra manifest đã render** | CI đánh giá kết quả hợp nhất base + overlays + variables | Overlay cũ vô hiệu hóa baseline |
| **Policy trước khi chấp nhận** | Kiểm tra admission/policy-as-code tại nơi tài nguyên được tạo hoặc sửa | Triển khai cấu hình vi phạm bất biến |
| **Quyền thay đổi tối thiểu** | Giới hạn tài khoản CI, quản trị viên và service account | Sửa trực tiếp môi trường, leo thang đặc quyền |
| **Đối chiếu runtime liên tục** | Quan sát actual state và cấu hình hiệu lực, so với desired state | Drift phát sinh sau triển khai |
| **Kiểm tra hành vi** | Kiểm thử truy cập, kiểm thử mạng, thử các trường hợp từ chối | “Manifest đúng” nhưng lớp bảo vệ không hoạt động |
| **Khắc phục và kiểm toán** | Alert, khôi phục có kiểm soát, ghi lại thay đổi và rủi ro | Drift tồn tại lâu hoặc tái diễn |

### 7.1. Một nguồn sự thật cho desired state

Chọn cơ chế quản lý thống nhất cho từng loại cấu hình: repository chứa IaC và policy, hệ thống quản lý secrets, quản lý IAM hoặc dịch vụ quản lý mạng. Mỗi thay đổi nên có đường dẫn truy vết tới người yêu cầu, review và bản triển khai.

“Single source of truth” không đồng nghĩa nhét **mọi bí mật** vào Git. Git có thể lưu **tham chiếu tới secret**, chính sách quyền và tên biến; giá trị bí mật thực phải nằm trong kho bí mật có kiểm soát truy cập phù hợp. Desired state có thể phân bố ở vài hệ thống chuyên trách nhưng cần có **mối liên kết và quyền sở hữu rõ ràng**.

### 7.2. Policy-as-code như một rào chắn

Ví dụ chính sách ở mức ý tưởng cho workload chứa dữ liệu nhạy cảm:

```text
DENY deployment khi:
  privileged == true
  OR allowPrivilegeEscalation != false
  OR runAsNonRoot != true
  OR rootFilesystemWritable == true
  OR serviceAccount có quyền wildcard không được phê duyệt

DENY ingress khi:
  đường quản trị công khai ngoài phạm vi được phép

DENY application config khi:
  defaultDocumentVisibility == "public"
  OR authorizationFallback == "allow"
```

Đây là **pseudocode chính sách**, không phải cú pháp một engine cụ thể. Khi hiện thực bằng công cụ policy-as-code, cần xác định đúng đường dẫn trường, loại tài nguyên, ngoại lệ được phép và cách xử lý khi thiếu giá trị. Đặc biệt, kiểm tra mặc định chỉ ở manifest không đủ nếu API hoặc dependency còn có đường cấu hình khác.

Nên dùng cùng một bộ quy tắc cơ bản ở **CI** và tại **điểm chấp nhận tài nguyên** để tránh tình trạng kiểm tra ở pipeline tốt nhưng người có quyền thay đổi trực tiếp vẫn tạo được cấu hình sai. Cần quyết định rõ hành vi khi bộ kiểm tra không khả dụng, nhất là với những chính sách bảo mật bắt buộc.

### 7.3. Phát hiện drift khi hệ thống đang chạy

Giải pháp quan sát cần đọc trạng thái **hiệu lực**, không chỉ việc một file có chứa dòng cấu hình:

- Trên Kubernetes: so sánh đối tượng trong cluster với cấu hình khai báo sau render; kiểm tra RBAC, workload, ingress và những admission có hiệu lực.
- Trên cloud: kiểm tra IAM role, policy, security group, cấu hình dịch vụ và mạng theo baseline được phê duyệt.
- Trong ứng dụng: ghi nhận trạng thái **các cờ bảo mật không nhạy cảm**, kết quả self-check và thử hành vi bằng request hợp lệ/trái quyền; không đưa secret vào dashboard hoặc log.
- Trong môi trường dữ liệu: xác minh quyền DB thực tế, quyền truy vấn theo tenant, quyền đối với backup và storage.

Kiểm tra cần phân biệt **drift do người dùng sửa** với thay đổi hợp lệ do autoscaler, controller hoặc quá trình quay vòng tài nguyên tạo ra. Nếu không, cảnh báo giả quá nhiều sẽ khiến drift nghiêm trọng bị bỏ qua.

## 8. Ví dụ xuyên suốt: drift sau một lần xử lý sự cố

Giả sử ứng dụng quản lý tài liệu của nhiều tổ chức có API quản trị. Theo thiết kế, API chỉ truy cập qua mạng quản trị, cần xác thực mạnh và kiểm tra vai trò. Trong một sự cố, để chẩn đoán nhanh, kỹ sư tạm thời mở một ingress từ Internet và cấp thêm quyền cho một tài khoản vận hành.

Sự cố ban đầu được khắc phục, nhưng ingress và quyền rộng **không bị thu hồi**. Hệ thống vẫn triển khai phiên bản ứng dụng mới bình thường; kiểm tra unit test vẫn xanh. Một tháng sau, thành phần quản trị có lỗi bị khai thác qua đường đã mở.

Phân tích:

| Câu hỏi | Trả lời |
| --- | --- |
| **Default an toàn là gì?** | API quản trị không công khai; quyền quản trị được cấp có giới hạn |
| **Drift xảy ra ở đâu?** | Ingress runtime và IAM/RBAC được sửa ngoài quy trình quản lý |
| **Ranh giới nào bị phá vỡ?** | Internet → vùng quản trị; tài khoản vận hành → quyền hệ thống |
| **Vì sao kiểm thử ứng dụng không phát hiện?** | Unit test không phản ánh cấu hình mạng và quyền runtime |
| **Lớp phòng vệ cần bổ sung?** | Hạn chế quyền thay đổi, policy admission/IAM, quét runtime, cảnh báo drift, expiry cho ngoại lệ |
| **Phục hồi đúng cách?** | Đóng ingress, thu hồi quyền tạm, kiểm tra log, xác minh cấu hình và xem xét dấu hiệu bị khai thác |

Không nên tự động kết luận “đã hết nguy cơ” chỉ vì ingress được đóng. Nếu đường mở đã tồn tại, cần xem xét khả năng đã có truy cập trái phép, kiểm tra hoạt động của danh tính liên quan và luân chuyển thông tin xác thực nếu có dấu hiệu bị lộ.

### 8.1. Thiết kế quy trình cấp quyền khẩn cấp có giới hạn

Nếu tổ chức có yêu cầu *break-glass access* (truy cập khẩn cấp), cơ chế cần:

1. Mục đích và phạm vi khẩn cấp rõ ràng; danh tính thao tác có thể quy trách nhiệm.
2. Quyền và thời hạn tối thiểu; tránh tài khoản hoặc khóa dùng chung không xác định chủ sở hữu.
3. Ghi nhận, cảnh báo việc kích hoạt và thu hồi quyền sau khi xử lý.
4. Đối chiếu runtime với desired state sau sự cố, kiểm tra các giá trị đã nới lỏng.
5. Lưu quyết định xử lý ngoại lệ và bằng chứng cho hoạt động review sau đó.

Một ngoại lệ có kiểm soát khác với “sửa tay rồi để đó”. Điểm khác biệt nằm ở trách nhiệm, thời hạn và khả năng chứng minh hệ thống đã trở về trạng thái an toàn.

## 9. Tổ chức vòng kiểm soát drift từ pull request đến runtime

```mermaid
flowchart TD
    A["Đề xuất thay đổi cấu hình"]
    B["Kiểm tra baseline và<br/>bất biến bảo mật"]
    C{"Có vi phạm?"}
    D["Review / chấp thuận ngoại lệ<br/>có hạn định hoặc sửa"]
    E["Render cấu hình cuối cùng<br/>và kiểm thử"]
    F{"Đạt yêu cầu?"}
    G["Triển khai có kiểm soát"]
    H["Quan sát actual state<br/>và kiểm thử hành vi"]
    I{"Phát hiện drift?"}
    J["Phân loại mức độ nghiêm trọng<br/>cô lập / rollback / khắc phục"]
    K["Ghi bằng chứng và cập nhật<br/>baseline / kiểm thử"]
    A --> B --> C
    C -->|"Có"| D --> B
    C -->|"Không"| E --> F
    F -->|"Không"| A
    F -->|"Có"| G --> H --> I
    I -->|"Không"| H
    I -->|"Có"| J --> K --> B
```

**Bước 1 — Xác định chuẩn.** Đặt invariants dựa trên tài sản và ranh giới tin cậy; quy định rõ chính sách áp dụng cho production, staging, môi trường phát triển và các công việc nền.

**Bước 2 — Review thay đổi.** Yêu cầu thay đổi quyền, mạng, tính năng nhạy cảm hoặc hệ thống quản lý khóa có chủ sở hữu và đánh giá tác động. Các thay đổi không liên quan bảo mật vẫn phải tránh phá bất biến.

**Bước 3 — Kiểm tra cấu hình kết quả.** Render toàn bộ template/overlay với các input được quản lý rồi validate **kết quả cuối**. Với cấu hình động, kiểm tra thêm điều kiện trước runtime.

**Bước 4 — Chặn sai lệch ở thời điểm triển khai.** Dùng quyền hạn tối thiểu và policy enforcement phù hợp; không xem CI là lớp bảo vệ duy nhất.

**Bước 5 — Đối chiếu sau triển khai.** Quan sát đúng môi trường đang chạy, không dựa hoàn toàn vào thông báo “deploy success”. Kiểm tra đối tượng, quyền và hành vi.

**Bước 6 — Khắc phục có kiểm soát.** Với drift làm lộ dữ liệu hoặc mở đường quản trị, ưu tiên giảm phơi nhiễm và xử lý sự cố theo mức độ rủi ro. Với drift ít nghiêm trọng hơn, có thể đưa về trạng thái đúng qua pipeline để giữ tính truy vết. Không tự động rollback vô điều kiện nếu bản trước có lỗ hổng hoặc việc rollback làm mất dữ liệu.

**Bước 7 — Ngăn lặp lại.** Cập nhật chính sách, kiểm thử và tài liệu quyết định; xác định vì sao thay đổi vượt qua được những lớp bảo vệ hiện có.

## 10. Chọn chiến lược xử lý khi phát hiện drift

Không nên áp dụng cùng một hành động cho mọi drift. Có thể chia:

| Tình huống | Ưu tiên | Cách xử lý đề xuất |
| --- | --- | --- |
| Ingress quản trị mở công khai trái policy | Cao, có nguy cơ lộ hệ thống | Thu hẹp quyền truy cập, đánh giá dấu hiệu xâm nhập, điều tra thay đổi |
| Tài khoản dịch vụ được cấp quyền wildcard | Cao, tăng phạm vi thiệt hại | Thu hồi quyền dư, kiểm tra ứng dụng phụ thuộc, giám sát hành vi liên quan |
| Cờ công khai tài liệu bật ngoài ý muốn | Cao, tác động trực tiếp tới bí mật | Chặn tạo/chia sẻ không an toàn, xác định dữ liệu bị ảnh hưởng, khôi phục chính sách |
| Replica tăng hợp lệ do autoscaler | Không nhất thiết là drift bảo mật | Ghi nhận điều kiện được phép, giảm cảnh báo giả |
| Chênh lệch mô tả/nhãn không ảnh hưởng kiểm soát | Thấp | Đồng bộ khi thích hợp, không làm gián đoạn dịch vụ |
| Baseline mới yêu cầu kiểm soát bổ sung, môi trường cũ chưa đáp ứng | Phụ thuộc rủi ro | Lập kế hoạch nâng cấp, theo dõi hạn hoàn tất và biện pháp tạm thời |

Tự động khắc phục hữu ích khi thao tác **an toàn, có thể lặp lại và đã được kiểm thử**. Nhưng nếu controller cứ sửa lại một cấu hình do thành phần khác sở hữu, hai hệ thống có thể liên tục ghi đè lẫn nhau. Trước khi bật chế độ tự sửa, phải xác định quyền sở hữu, thứ tự áp dụng, tác động lên sẵn sàng và cách phát hiện xung đột.

### 10.1. Chỉ số theo dõi

Một số chỉ số có ý nghĩa vận hành:

- **Tỷ lệ tài nguyên tuân thủ baseline** trong tập tài nguyên thuộc phạm vi kiểm soát.
- **Số drift có tác động bảo mật** đang mở theo mức nghiêm trọng.
- **Thời gian phát hiện** và **thời gian khắc phục** drift nguy hiểm.
- **Số ngoại lệ hết hạn** chưa được đóng và số ngoại lệ bị sao chép sang môi trường khác.
- **Tỷ lệ deployment bị policy chặn** có phân loại nguyên nhân, để phân biệt policy có ích với policy bị cấu hình sai.
- **Tỷ lệ đường đi chức năng đã được kiểm thử hành vi bảo mật**, ví dụ kiểm tra truy cập chéo tenant, thay vì chỉ đếm số file có chứa policy.

Chỉ số cần có phạm vi đo, chu kỳ và owner rõ ràng. “100% manifest hợp lệ” không chứng minh “100% dữ liệu được bảo vệ” nếu quyền và hành vi runtime không được kiểm tra.

## 11. Bài thực hành: điều tra drift giữa source và production

Một nhóm triển khai ứng dụng lưu trữ tài liệu. Các bằng chứng thu thập được:

```text
SECURITY BASELINE:
- default_document_visibility = private
- admin_endpoint_public = false
- document_worker_role = read:assigned_document, write:preview

APP DEFAULTS:
- default_document_visibility = private
- admin_endpoint_public = false

RENDERED PRODUCTION CONFIG:
- default_document_visibility = private
- admin_endpoint_public = false

OBSERVED PRODUCTION:
- default_document_visibility = public
- admin_endpoint_public = true
- document_worker_role = document:*

CHANGE HISTORY:
- Sửa runtime trực tiếp để xử lý sự cố 3 tuần trước
- Không có pull request hoặc bản ghi ngoại lệ còn hiệu lực
```

**Nhiệm vụ:**

1. Xác định ba drift cụ thể, nguồn bằng chứng và bất biến bị vi phạm.
2. Nêu ranh giới tin cậy bị tác động và tài sản có nguy cơ lộ hoặc bị sửa đổi.
3. Đề xuất thứ tự hành động giảm phơi nhiễm, kiểm tra ảnh hưởng và khôi phục cấu hình.
4. Chỉ ra vì sao kiểm tra default trong ứng dụng và kiểm tra rendered manifest vẫn có thể báo xanh.
5. Đề xuất một chốt kiểm soát cho mỗi giai đoạn: pull request, lúc áp dụng deployment và sau triển khai.
6. Viết một kịch bản kiểm thử giúp phát hiện sớm ít nhất một drift nêu trên.

### Hướng giải

Ba drift là: tài liệu mặc định bị chuyển sang công khai, API quản trị bị mở ra ngoài phạm vi dự kiến và quyền worker mở rộng thành wildcard. Cấu hình sản phẩm, manifest cuối và baseline đều an toàn, nhưng **actual state** đã bị sửa sau triển khai.

Điều tra cần xác định **thời điểm sửa, danh tính thực hiện, dữ liệu được tạo hoặc truy cập trong thời gian drift tồn tại** và khả năng bị khai thác. Phản ứng có thể gồm chặn tạo tài liệu công khai trái ý, khóa đường quản trị, thu hẹp quyền worker và kiểm tra nhật ký. Sau đó đồng bộ lại desired state và triển khai bằng đường quản lý chính thức. Tại lớp kiểm soát, có thể bổ sung quyền thay đổi hẹp, admission/policy enforcement, giám sát drift và cảnh báo thay đổi nhạy cảm.

**Ví dụ tiêu chí kiểm thử:** sau khi triển khai, tạo tài liệu mới bằng một người dùng thông thường rồi kiểm tra rằng tài khoản khác tenant không thể đọc tài liệu đó; đánh giá đường truy cập quản trị từ nguồn không thuộc mạng được phép; kiểm tra quyền thực tế của worker chỉ gồm các hành động đúng nhiệm vụ. Các kiểm thử cần chạy trong phạm vi môi trường thử nghiệm hoặc theo phương án kiểm thử production an toàn đã được duyệt.

## 12. Checklist trước và sau deployment

### Trước triển khai

- [ ] Biết baseline bảo mật, những bất biến và các ngoại lệ còn hiệu lực.
- [ ] Có danh sách nguồn cấu hình và **thứ tự ưu tiên thực tế** của chúng.
- [ ] Các giá trị mặc định an toàn; giá trị thiếu/sai kiểu không tự làm tăng quyền.
- [ ] Đánh giá manifest **sau khi render** và cấu hình cuối của từng môi trường.
- [ ] Kiểm tra quyền người dùng, service account, mạng, endpoint quản trị và bí mật.
- [ ] Policy kiểm tra được các điều kiện an toàn quan trọng, bao gồm trường hợp thiếu cấu hình.
- [ ] Bản build, image và cấu hình đủ khả năng truy vết về commit/phiên bản được review.
- [ ] Thay đổi bảo mật có người chịu trách nhiệm, review và bằng chứng kiểm thử.

### Sau triển khai và trong vận hành

- [ ] So sánh actual state với desired state, phân biệt khác biệt hợp lệ và không hợp lệ.
- [ ] Kiểm tra hành vi thật đối với truy cập trái quyền, quyền dữ liệu và đường quản trị.
- [ ] Phát hiện thay đổi ngoài pipeline, quyền wildcard và các cổng/đường truy cập phát sinh.
- [ ] Giám sát những cờ bảo mật có thể công khai an toàn mà không tiết lộ secret.
- [ ] Theo dõi các ngoại lệ tạm thời, thời hạn, phê duyệt và biện pháp bù trừ.
- [ ] Có quy trình giảm phơi nhiễm, điều tra và khôi phục an toàn nếu phát hiện drift.
- [ ] Sau sự cố, cập nhật baseline/policy và kiểm thử để ngăn drift tái diễn.

## 13. Câu hỏi tự đánh giá

1. Vì sao file cấu hình mặc định đúng không đủ để khẳng định production an toàn?
2. Deployment drift và security baseline drift khác nhau như thế nào? Có thể tồn tại cùng lúc không?
3. Vì sao cần kiểm tra manifest sau render thay vì chỉ đọc file base?
4. Nếu policy đã chặn cấu hình sai trong CI, tại sao còn cần kiểm tra ở runtime?
5. Vì sao ngoại lệ cấp quyền khẩn cấp cần thời hạn và đường thu hồi?
6. Khi phát hiện một cấu hình “lệch” nhưng là thay đổi do autoscaler tạo ra, bạn đánh giá nó thế nào?
7. Trong hệ thống nhiều tenant, bạn sẽ dùng kiểm thử hành vi nào để phát hiện một default quyền truy cập đã suy giảm?
8. Tình huống nào nên tự động sửa drift, và tình huống nào cần điều tra trước khi rollback?

**Ghi nhớ:** **Secure defaults chỉ có giá trị khi các kiểm soát vẫn đúng sau mọi bước cấu hình và triển khai.** Chống drift đòi hỏi ràng buộc kiến trúc bằng bất biến bảo mật, quản lý desired state có kiểm soát, kiểm tra cấu hình cuối, quan sát actual state, kiểm thử hành vi và phục hồi an toàn. Đây là cách duy trì nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công từ thiết kế cho tới vận hành.
