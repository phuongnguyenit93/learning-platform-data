# Cấu hình mặc định ít đặc quyền

## 1. Tại sao trạng thái mặc định phải ít đặc quyền?

Một hệ thống mới cài đặt thường chưa được người vận hành tinh chỉnh. Trong giai đoạn đó, nếu mọi tài khoản mặc định có quyền quản trị, mọi API đều được truy cập hoặc dịch vụ tự có quyền đọc toàn bộ dữ liệu, chỉ một thao tác sai hoặc một tài khoản bị chiếm đoạt có thể ảnh hưởng đến toàn hệ thống.

**Cấu hình mặc định ít đặc quyền (least-privilege defaults)** là cách thiết kế để một danh tính, một dịch vụ hoặc một tính năng **chỉ có những quyền tối thiểu đã được xác định là cần thiết ngay khi được tạo hoặc kích hoạt**. Quyền bổ sung phải được cấp rõ ràng, theo phạm vi cụ thể, có người chịu trách nhiệm và có thể thu hồi. Các khả năng không cần cho hoạt động bình thường nên bị vô hiệu hóa từ đầu.

Nguyên tắc này kết hợp hai ý:

- **Least privilege (đặc quyền tối thiểu):** mỗi chủ thể chỉ được thao tác trên các tài nguyên cần cho nhiệm vụ, vào thời gian và điều kiện cần thiết.
- **Secure by default (mặc định an toàn):** nếu người dùng hoặc người triển khai không thay đổi gì, hệ thống vẫn bắt đầu với cấu hình hạn chế; quyền ngoài phạm vi không tự phát sinh.

Mục tiêu không phải “cấm tất cả để rồi ứng dụng không chạy”. Mục tiêu là **cho phép đúng tác vụ được phê duyệt trong lúc từ chối các tác vụ còn lại**. Vì vậy cấu hình phải được đánh giá bằng cả tình huống được phép và tình huống không được phép.

Ví dụ: khi đăng ký tài khoản trên một nền tảng học tập, người dùng thông thường có thể xem thông tin công khai và khóa học mình đã mua; họ không được mặc định có quyền xuất danh sách học viên của toàn hệ thống, truy cập dữ liệu thanh toán hay quản trị lớp học. Nếu một dịch vụ xuất báo cáo chỉ cần đọc bản tổng hợp đã giới hạn, nó không nên mặc định nhận quyền ghi, xóa hoặc đọc toàn bộ bảng giao dịch gốc.

### 1.1. Những loại đặc quyền cần xem xét

| Loại đặc quyền | Ví dụ cấp quá rộng | Mặc định phù hợp hơn |
| --- | --- | --- |
| **Danh tính người dùng** | Tài khoản mới được gán vai trò `admin`. | Tài khoản mới có vai trò cơ sở với tập quyền được xác định và kiểm chứng. |
| **Quyền thao tác** | Dịch vụ chỉ cần đọc lại có `read/write/delete`. | Tách quyền `read` khỏi `write`, `delete`; chỉ cấp thao tác thật sự cần. |
| **Phạm vi tài nguyên** | Được truy cập tất cả tenant, dự án hoặc bucket. | Chỉ được truy cập tài nguyên thuộc phạm vi công việc, theo tenant/đối tượng đã xác minh. |
| **Quyền thời gian** | Quyền sản xuất duy trì vĩnh viễn sau một lần hỗ trợ. | Quyền nâng cao có thời hạn và tự hết hiệu lực khi công việc kết thúc. |
| **Quyền mạng** | Mọi cổng quản trị mở từ Internet. | Chỉ công bố cổng cần thiết; đường quản trị giới hạn nguồn và danh tính. |
| **Quyền workload** | Container chạy dưới root và có mọi capability. | Chạy bằng danh tính không có đặc quyền cần thiết, bỏ capability không dùng. |
| **Quyền dữ liệu** | Bất cứ service account nào đọc được backup và secret. | Phân tách danh tính dịch vụ, giới hạn quyền đến đúng kho và bí mật. |
| **Quyền triển khai** | Mọi developer đều có thể sửa production. | Tách quyền duyệt và quyền triển khai; cấp quyền theo nhiệm vụ. |

“Ít đặc quyền” không đồng nghĩa với “ít vai trò nhất”. Một vai trò duy nhất nhưng có quyền bao trùm thường nguy hiểm hơn một số vai trò được thiết kế cho trách nhiệm khác nhau. Ngược lại, tạo quá nhiều vai trò nhưng không quản lý được ai dùng chúng cũng không tăng an toàn.

## 2. Phân biệt trạng thái mặc định, quyền được cấp và hành vi được kiểm tra

Cấu hình mặc định chỉ thực sự có ích khi hệ thống **thực thi** nó tại nơi truy cập tài nguyên. Không thể suy ra một người có quyền chỉ vì nút “Xóa” đang ẩn trên giao diện; không thể suy ra một dịch vụ được bảo vệ vì chỉ có API Gateway kiểm tra token mà API nghiệp vụ tin toàn bộ tham số do client gửi.

Có thể xem điều kiện cho phép truy cập qua bốn câu hỏi:

1. **Ai yêu cầu?** Danh tính đã xác thực của người dùng, service account hoặc workload.
2. **Muốn làm gì?** Hành động cụ thể như đọc, sửa, xóa, xuất dữ liệu, cấp quyền.
3. **Trên tài nguyên nào?** Đối tượng cụ thể, tenant, namespace, bảng, file hay secret.
4. **Trong điều kiện nào?** Ngữ cảnh quyền sở hữu, trạng thái tài nguyên, môi trường, thời gian hoặc yêu cầu phê duyệt.

Một quyền mặc định tốt phải giới hạn đủ cả bốn yếu tố. “Đã đăng nhập” mới chứng minh danh tính, chưa chứng minh được quyền đọc một đơn hàng hay truy cập dự án của người khác.

**Default deny** nghĩa là nếu không có quy tắc cho phép có hiệu lực, kết quả là **từ chối**. Khi engine phân quyền trả về “không xác định”, timeout hoặc lỗi cấu hình, một thao tác nhạy cảm cũng không được tự đổi thành cho phép (**fail securely**). Hệ thống có thể cung cấp thông báo lỗi, retry có kiểm soát và phương án khôi phục, nhưng không bỏ qua kiểm tra quyền để tăng khả dụng.

Phân biệt hai lớp trách nhiệm:

- **Cấu hình cấp phát:** khi tạo user, role, token, service account, bucket hoặc workload, chỉ cấp quyền tối thiểu.
- **Kiểm tra lúc sử dụng:** khi một yêu cầu thực sự đọc/sửa dữ liệu, thành phần sở hữu tài nguyên vẫn phải xác thực và phân quyền theo ngữ cảnh hiện tại.

Cả hai lớp cần tồn tại. Cấp phát đúng nhưng một endpoint bỏ kiểm tra sẽ vẫn gây lộ dữ liệu; kiểm tra API đúng nhưng credential của workload có quyền quản trị toàn hệ thống sẽ mở rộng hậu quả nếu workload bị chiếm đoạt.

## 3. Bắt đầu từ trust boundary và đường đi của quyền

Trong thiết kế hệ thống, **trust boundary** là nơi yêu cầu, dữ liệu hoặc đặc quyền chuyển giữa các miền tin cậy. Đặc quyền mặc định cần được xét ở mỗi lần băng qua ranh giới đó, kể cả giữa các dịch vụ nội bộ.

```mermaid
flowchart LR
    B["Trình duyệt"] -->|Token người dùng| G["API Gateway"]
    G -->|Danh tính đã xác minh| A["Course API"]
    A -->|Service identity| D[("Course DB")]
    A -->|Service identity| E["Enrollment Service"]
    E -->|Tác vụ giới hạn| Q[("Event Queue")]
    Q -->|Consumer identity| W["Notification Worker"]
    W -->|Credential riêng| P["Email provider"]
```

Sơ đồ là ví dụ luồng dữ liệu; **các mũi tên không đại diện cho quyền đã được cấp**. Nếu Notification Worker chỉ cần gửi email, mặc định của nó không cần quyền ghi vào Course DB. Nếu Course API phải xác định quyền xem nội dung, nó cần chính sách cho tài nguyên khóa học cụ thể; không được tin rằng mọi yêu cầu đi qua Gateway đều có quyền với tất cả khóa học.

Một phương pháp rà soát hữu ích là lập **ma trận chủ thể – hành động – tài nguyên – điều kiện**:

| Chủ thể | Hành động mặc định được phép | Phạm vi | Không được mặc định có |
| --- | --- | --- | --- |
| Học viên | Xem hồ sơ của mình, xem khóa học đã có quyền | Đúng user ID và enrollment được xác minh | Xem hồ sơ người khác, sửa điểm, xuất dữ liệu cả lớp |
| Giảng viên | Cập nhật nội dung khóa học mình quản lý | Khóa học được phân công | Cấp quyền quản trị toàn hệ thống, đọc dữ liệu thanh toán |
| Course API | Đọc dữ liệu khóa học cần để trả API | Các bảng/view liên quan; theo ràng buộc nghiệp vụ | Xóa database, đọc tất cả secret hạ tầng |
| Notification Worker | Đọc thông điệp thuộc queue thông báo; gọi API gửi email | Queue và credential được chỉ định | Đọc queue thanh toán, thay đổi role, truy cập DB nghiệp vụ |
| Job sao lưu | Đọc dữ liệu cần backup và ghi nơi lưu backup | Kho dữ liệu, đường backup đã chọn | Quyền xóa backup cũ tùy ý hay sửa ứng dụng |
| CI deploy cho staging | Triển khai staging bằng artifact đã duyệt | Namespace và cấu hình staging | Quyền tự triển khai production hoặc đổi chính sách IAM |

Ma trận là **điểm khởi đầu để thẩm định**, không tự động là chính sách cuối cùng. Ví dụ “học viên được xem khóa học đã mua” còn phải xử lý khoản mua bị hoàn, khóa học bị khóa, token cũ, đa tenant và trạng thái dịch vụ xác minh quyền. “Service chỉ đọc một bảng” cũng có thể quá rộng nếu bảng chứa dữ liệu của nhiều tenant; cần hạn chế hàng, cột hoặc sử dụng API/view được kiểm soát.

## 4. Thiết lập các mặc định an toàn tại từng lớp

### 4.1. Tài khoản người dùng, role và thao tác quản trị

Mỗi loại người dùng cần một **vai trò khởi tạo rõ ràng** và không tự thăng quyền khi cấu hình thiếu. Khi tạo tài khoản:

- Vai trò cơ sở chỉ chứa các quyền phục vụ tác vụ của người dùng mới.
- Không tự thêm người dùng vào nhóm có đặc quyền cao chỉ vì email thuộc một miền nào đó; điều kiện cấp quyền phải được xác minh và chấp thuận.
- Các quyền quản trị, hỗ trợ xem dữ liệu nhạy cảm, truy xuất hàng loạt và thay đổi phân quyền cần được cấp theo quy trình riêng.
- Hạn chế vai trò gộp “superuser” cho thao tác thường ngày; có cơ chế **break-glass** cho sự cố với xác minh danh tính mạnh, thời hạn, ghi log và rà soát sau sử dụng.
- Khi chuyển vai trò hoặc nghỉ việc, có quy trình thu hồi credential, phiên và quyền liên quan.

Ví dụ về mô tả quyền theo RBAC ở mức ý tưởng (không phụ thuộc một hệ thống IAM cụ thể):

```yaml
roles:
  learner:
    permissions:
      - resource: enrollment
        actions: [read_self]
      - resource: course
        actions: [read_if_enrolled]
  instructor:
    permissions:
      - resource: course
        actions: [read_assigned, update_assigned]
  security_admin:
    permissions:
      - resource: access_policy
        actions: [read, change_with_approval]

account_creation:
  default_roles: [learner]
  allow_self_assign_role: false
  allow_unknown_permissions: false
```

Các tên `read_self` và `read_if_enrolled` chỉ là nhãn chính sách. Ứng dụng phải **tự thực thi ràng buộc “self”, “enrolled” và “assigned” ở phía server**. Nếu chính sách chỉ kiểm tra tên hành động `read` mà không kiểm tra đối tượng, nguy cơ truy cập chéo đối tượng vẫn tồn tại.

**RBAC** hiệu quả khi quyền gắn với vai trò tương đối ổn định. Nếu quyền phụ thuộc vào chủ sở hữu, tenant, trạng thái enrollment hoặc thời gian, có thể bổ sung **ABAC** (thuộc tính người dùng/tài nguyên/ngữ cảnh) hoặc quy tắc dựa trên quan hệ (**ReBAC**). Cách nào cũng phải mặc định từ chối khi thiếu thông tin đáng tin cậy.

### 4.2. API và tài nguyên đa tenant: cấp quyền trên đối tượng cụ thể

Một lỗi phổ biến là cấp quyền `order:read` rồi cho đọc mọi `order_id`. Trong hệ thống đa tenant, mặc định phải hạn chế theo **tenant được xác minh** và quyền trên **tài nguyên cụ thể**.

```python
# Pseudocode để minh họa chính sách, không phải ứng dụng hoàn chỉnh.
def get_course(request, course_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # Lấy tenant từ ngữ cảnh đã xác minh, không lấy từ tham số tự khai.
    course = repository.get_scoped(
        course_id=course_id,
        tenant_id=actor.active_tenant_id,
    )
    if course is None:
        raise NotFound()

    decision = policy.may_read_course(actor, course)
    if decision is not True:  # DENY, UNKNOWN hoặc lỗi đều không cấp quyền.
        raise Forbidden()

    return project_allowed_fields(actor, course)
```

Đoạn trên thể hiện bốn lớp: **xác thực → giới hạn truy vấn → kiểm tra quyền đối tượng → chỉ trả trường được phép**. Một hệ thống thực tế còn cần xử lý lỗi hạ tầng, log an toàn, chống rò thông tin qua thông báo lỗi và kiểm tra tương tự cho đường export, cache, GraphQL resolver, batch job hoặc endpoint quản trị.

Với API thay đổi trạng thái, cần thêm kiểm soát theo **hành động và trạng thái hiện tại**. Quyền đọc khóa học không ngầm cho phép đổi giáo viên phụ trách, xóa đăng ký hay hoàn tiền.

### 4.3. Service account, token và bí mật

Một dịch vụ thường có khả năng gây tác động rộng hơn tài khoản người dùng vì được gọi liên tục và truy cập nhiều hệ thống. Tránh dùng chung credential quản trị cho mọi dịch vụ.

Mặc định an toàn nên có các đặc điểm:

- Mỗi workload có danh tính riêng; quyền được cấp theo tác vụ, tài nguyên và môi trường (dev/staging/production).
- Service account không có quyền tạo vai trò mới, đọc mọi secret hoặc sửa chính sách của chính nó nếu không thật sự cần.
- Token có scope và audience phù hợp; thời hạn được cân nhắc theo rủi ro, có khả năng xoay vòng và thu hồi.
- Ưu tiên credential ngắn hạn hoặc danh tính workload được quản lý khi nền tảng hỗ trợ; không lưu khóa lâu dài trong mã nguồn hay image.
- Secret được cung cấp qua cơ chế quản lý bí mật có quyền truy cập giới hạn, có audit và quy trình xoay vòng.
- Credential dùng cho một đối tác không được tái sử dụng ở đối tác khác hoặc cấp thêm quyền chỉ để xử lý một tình huống lỗi.

Ví dụ **policy giả lập**: nếu worker chỉ đọc queue `course-notifications` và gọi dịch vụ gửi email, không nên có `queue:*`, `database:*` hay `iam:*`.

```yaml
principal: notification-worker-prod
grants:
  - resource: queue/course-notifications
    actions: [receive, acknowledge]
  - resource: secret/email-provider-token
    actions: [read]
default_effect: deny
```

Đây là định dạng minh họa cho mô hình quyền; các dịch vụ IAM cụ thể có cú pháp và cách đánh giá chính sách khác nhau. Chỉ sao chép nguyên tắc **quyền được liệt kê cụ thể**, không áp dụng trực tiếp đoạn YAML vào cloud mà chưa kiểm tra semantics của nhà cung cấp.

### 4.4. Dữ liệu, object storage và bản sao lưu

Dữ liệu mới tạo nên ở chế độ **private** trừ khi có yêu cầu công khai được phê duyệt. Cần phân biệt quyền đọc, ghi, liệt kê, xóa, thay đổi ACL/chính sách và quyền tạo URL chia sẻ. Một bucket private nhưng cho phép public URL không kiểm soát thời hạn vẫn có thể làm lộ dữ liệu.

Mặc định hợp lý:

- Chặn truy cập ẩn danh/public ở kho dữ liệu nhạy cảm; quyền chia sẻ công khai phải là ngoại lệ rõ ràng.
- DB account chỉ có thao tác và bảng/view cần dùng; công việc đọc báo cáo không cần quyền `DROP TABLE`.
- Hạn chế truy vấn theo tenant và đối tượng ở lớp nghiệp vụ hoặc cơ chế dữ liệu phù hợp; không coi “đã kết nối database” là đủ quyền.
- Backup và snapshot phải được mã hóa, giới hạn danh tính đọc/khôi phục/xóa, có cơ chế bảo vệ chống xóa hoặc thay đổi trái phép phù hợp với yêu cầu phục hồi.
- Dữ liệu xuất ra, cache, log, tệp tạm và bản sao lưu cũng kế thừa yêu cầu bảo vệ của dữ liệu nguồn.

**Mã hóa hỗ trợ bảo mật dữ liệu nhưng không thay thế phân quyền**. Nếu một tài khoản có quyền giải mã và đọc quá rộng, mã hóa không sửa được lỗi cấp quyền đó.

### 4.5. Mạng và cổng dịch vụ

Một workload chỉ cần kết nối tới các phụ thuộc đã định danh không nên mặc định liên lạc được với toàn bộ mạng nội bộ. Hạn chế cả **ingress** (ai gọi vào) và **egress** (được gọi ra đâu) ở những khu vực có rủi ro cao; nếu sử dụng chính sách default deny, bổ sung có chủ đích DNS, giám sát và luồng liên lạc hợp lệ để hệ thống vẫn hoạt động.

Ví dụ Kubernetes NetworkPolicy dưới đây chỉ thể hiện **chặn ingress/egress theo cách Kubernetes hỗ trợ** đối với các Pod được chọn. Nó không thay thế xác thực dịch vụ, cũng không đảm bảo hiệu lực nếu CNI không thực thi NetworkPolicy.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: course-api-default-deny
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: course-api
  policyTypes:
    - Ingress
    - Egress
```

Policy này không chỉ định allow rule nên chặn ingress và egress **đối với các Pod được chọn** khi tính năng được mạng hỗ trợ. Muốn dịch vụ chạy, cần định nghĩa riêng allow rule chính xác cho các luồng Gateway → Course API, Course API → DB, DNS và các phụ thuộc được phép. Trước khi triển khai, cần test cả lưu lượng được phép lẫn đường mạng bị cấm; không bật mặc định deny trên production một cách mù quáng.

### 4.6. Quyền của tiến trình và container

Hãy dùng cơ chế hệ điều hành/container để giảm khả năng một lỗ hổng trong ứng dụng trở thành quyền truy cập host hoặc tài nguyên khác. Ví dụ Kubernetes Pod có thể đặt cấu hình theo hướng sau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: course-api
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/course-api:1.0.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
```

`automountServiceAccountToken: false` phù hợp khi Pod **không cần** truy cập Kubernetes API bằng token được gắn tự động. Nếu ứng dụng thực sự cần API đó, phải cấu hình danh tính và RBAC theo tác vụ. Ví dụ image là địa chỉ minh họa và manifest chỉ biểu thị một số mặc định an toàn; tính tương thích còn phụ thuộc image, runtime, volume, nhu cầu ghi file và chính sách của cụm.

Không gán quyền `privileged`, mount socket container runtime hoặc filesystem host để xử lý một lỗi cấu hình thông thường. Nếu có ngoại lệ, cần xác định chức năng, phạm vi và biện pháp bù trừ trước khi phê duyệt.

### 4.7. Tính năng, giao diện quản trị, log và triển khai

Secure defaults còn áp dụng cho **những thứ đang bật**:

- Tắt endpoint debug, tài khoản thử nghiệm, giao diện quản trị mở công khai và quyền upload/execute không cần thiết trong môi trường vận hành.
- Log mặc định đủ để điều tra truy cập và thay đổi quyền nhưng không ghi password, access token, secret, dữ liệu thanh toán hoặc toàn bộ payload nhạy cảm.
- CI/CD dùng danh tính triển khai riêng từng môi trường; production có kiểm soát phê duyệt và giảm người có quyền thay đổi trực tiếp.
- Tạo hạ tầng mới từ template có giới hạn quyền, cấu hình bảo mật và kiểm tra policy tự động; không dựa vào thao tác sửa thủ công sau khi triển khai.
- Khi tính năng mới có quyền đọc dữ liệu nhạy cảm, mặc định phải tắt cho nhóm người dùng chưa được cấp; feature flag không thay thế kiểm soát quyền ở backend.

Một endpoint debug bị tắt nhưng credential admin tồn tại vĩnh viễn, hoặc một pipeline quét secret thành công nhưng có quyền deploy toàn bộ hệ thống, vẫn có rủi ro cao. Cấu hình phải được đánh giá theo **khả năng thực tế của danh tính**.

## 5. Thiết kế phép cấp quyền theo luồng công việc thực tế

### Bước 1 — Liệt kê chủ thể, tài nguyên, thao tác và điều kiện

Tạo danh sách user role, service account, job, pipeline, đối tác và thành phần quản trị. Với mỗi chủ thể xác định đúng tác vụ nghiệp vụ và dữ liệu cần. Nếu chưa có bằng chứng công việc cần một quyền, hãy để quyền đó **không được cấp** và đưa vào rà soát.

### Bước 2 — Phân tách quyền đọc, thay đổi, quản trị và chia sẻ

Không gộp “xử lý khóa học” thành một quyền `course:*`. Ví dụ quyền đọc một khóa học, cập nhật nội dung, công bố khóa học, xóa và thay đổi người sở hữu có mức ảnh hưởng khác nhau. Tách vai trò để ngăn một hoạt động phổ biến trở thành đường nâng quyền.

### Bước 3 — Chọn điều kiện cấp quyền và giới hạn thời gian

Quyền cần gắn với tài nguyên cụ thể, tenant, trạng thái nghiệp vụ và thời hạn khi thích hợp. Với quyền hỗ trợ sự cố hoặc thao tác rủi ro cao, ưu tiên cấp tạm thời (just-in-time), yêu cầu phê duyệt và tự thu hồi. Không để quyền khẩn cấp tồn tại như cấu hình mặc định sau khi sự cố kết thúc.

### Bước 4 — Viết chính sách mặc định từ chối và thiết kế lỗi an toàn

Quy tắc cho phép phải được khai báo rõ ràng; tránh kiểm tra theo kiểu “không thấy deny thì allow”. Xử lý các trường hợp thiếu thuộc tính, token sai audience, không xác định được tenant, policy engine lỗi, quyền bị thu hồi hoặc cache còn dữ liệu cũ. Đối với thao tác nhạy cảm, các tình huống không xác minh được phải từ chối hoặc trả lỗi có kiểm soát.

### Bước 5 — Đo lường nhu cầu quyền và thu hẹp an toàn

Quan sát quyền **thực sự được sử dụng** trong các luồng hợp lệ để tìm quyền dư. Tuy nhiên, dữ liệu quan sát không chứng minh rằng quyền chưa thấy sử dụng là vô ích: còn có luồng định kỳ, chạy lúc sự cố, backup, khôi phục hoặc kết thúc kỳ tài chính. Xác minh với owner, thử ở môi trường phù hợp, rồi mới thu hẹp quyền và theo dõi lỗi.

### Bước 6 — Đưa cấu hình vào template, pipeline và vòng đời quyền

Dùng Infrastructure as Code, policy-as-code, các vai trò chuẩn và baseline để quyền ít đặc quyền trở thành trạng thái **được tạo tự động**. Rà soát quyền theo lịch và theo biến cố (đổi nhân sự, đổi dịch vụ, đổi tenant, kết thúc dự án, đổi vendor, phát hiện secret lộ). Quyền đã cấp cần có lý do, người sở hữu và quy tắc thu hồi.

## 6. Ví dụ từ quyền quá rộng đến mặc định an toàn

Giả sử hệ thống có `Report Worker` tạo báo cáo tiến độ học tập. Thiết kế ban đầu cấp cho nó credential dùng chung với Course API, quyền đọc/ghi toàn bộ database và được tải mọi file từ object storage vì “dễ tích hợp”.

**Tình huống đe dọa:** một phụ thuộc của Report Worker có lỗi thực thi lệnh. Nếu tiến trình bị điều khiển, kẻ tấn công có thể dùng chính credential của worker để sửa bảng điểm, xuất dữ liệu của mọi tenant hoặc xóa tệp lưu trữ, dù chức năng hợp lệ chỉ là tạo báo cáo.

| Hạng mục | Trước khi cải thiện | Mục tiêu mặc định |
| --- | --- | --- |
| Danh tính | Credential dùng chung với API nghiệp vụ | Service identity riêng `report-worker` |
| Dữ liệu | `SELECT/INSERT/UPDATE/DELETE` mọi bảng | Quyền đọc trên view/bảng báo cáo được giới hạn; không có ghi/xóa |
| Tenant | Có thể đọc toàn bộ tenant | Lấy phạm vi tenant từ job đã xác minh; dùng kiểm tra theo tenant |
| Object storage | Có thể đọc/xóa mọi bucket | Chỉ ghi báo cáo vào vùng lưu được chỉ định; không có quyền xóa |
| Network | Truy cập tự do đến mọi dịch vụ | Chỉ được kết nối tới nguồn báo cáo và nơi xuất báo cáo cần thiết |
| Token | Secret dùng lâu dài, không xác định owner | Credential theo workload, quản lý tập trung, theo dõi và xoay vòng |
| Kiểm chứng | Chỉ test báo cáo tạo thành công | Test báo cáo đúng **và** test từ chối sửa điểm, đọc chéo tenant, xóa tệp |

**Mục tiêu bảo mật được diễn đạt rõ:**

> `OBJ-REPORT-01`: Report Worker chỉ được đọc dữ liệu phục vụ báo cáo cho tenant được ủy quyền và ghi tệp vào vùng báo cáo đã chỉ định; ngay cả khi worker bị điều khiển, credential của nó không có quyền thay đổi kết quả học tập, quản lý danh tính hoặc xóa dữ liệu nguồn.

Mục tiêu trên là một **giới hạn quyền** đối với credential, không phải cam kết “nếu worker bị chiếm đoạt thì không thể gây hại”. Kẻ tấn công vẫn có thể lạm dụng quyền tạo báo cáo hoặc đọc dữ liệu trong phạm vi hợp lệ. Vì thế cần kiểm soát thêm job authorization, giới hạn dung lượng/tần suất, xác thực nguồn yêu cầu, phát hiện bất thường và lưu vết.

### 6.1. Kiểm thử có thể chứng minh mục tiêu

| Loại kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Positive** | Report Worker đọc dữ liệu tenant A cho job được xác thực | Tạo được báo cáo tenant A đúng các trường được phép |
| **Negative — hành động** | Worker cố `UPDATE` kết quả học tập | DB/IAM từ chối, không thay đổi dữ liệu |
| **Negative — đối tượng** | Job tenant A thử truy cập dữ liệu tenant B | Bị chặn theo phạm vi tenant |
| **Negative — tài nguyên** | Worker gọi API xóa tệp lưu trữ | Không có quyền xóa; thao tác thất bại |
| **Negative — đặc quyền** | Worker yêu cầu thay đổi IAM role hoặc đọc secret khác | Bị từ chối |
| **Failure** | Policy engine/nguồn xác minh tenant bị timeout | Không cấp quyền dựa trên suy đoán; lỗi được ghi nhận an toàn |
| **Regression** | Triển khai lại worker từ template/IaC | Không tái xuất hiện role quản trị hoặc wildcard ngoài dự kiến |

Test dương tính đảm bảo nguyên tắc đặc quyền tối thiểu **không chặn chức năng hợp lệ**; test âm tính chứng minh giới hạn đặc quyền có hiệu lực. Tùy công nghệ, bằng chứng có thể gồm integration test, chính sách IAM, quyền database, policy engine, thử nghiệm mạng và log từ yêu cầu bị từ chối.

## 7. Quản lý ngoại lệ, nâng quyền và sự thay đổi cấu hình

Công việc vận hành đôi khi cần quyền cao hơn baseline. Để tránh biến ngoại lệ thành cấu hình mặc định mới, một ngoại lệ nên có:

1. **Lý do nghiệp vụ hoặc sự cố cụ thể**, chủ sở hữu yêu cầu và người phê duyệt phù hợp.
2. **Phạm vi hẹp:** hành động, tài nguyên, môi trường, thời hạn và điều kiện truy cập.
3. **Xác minh danh tính mạnh** khi thao tác nhạy cảm; không dùng tài khoản chia sẻ thiếu truy vết.
4. **Theo dõi và ghi nhận** ai đã kích hoạt, làm gì, trên tài nguyên nào và kết quả.
5. **Thu hồi đúng hạn**, kiểm tra lại sau sử dụng và phương án quay về baseline.

Tài khoản break-glass cần được thiết kế riêng cho trường hợp hệ thống cấp quyền thông thường không còn hoạt động; phải kiểm soát lưu giữ, truy cập, cảnh báo sử dụng và kiểm tra định kỳ. Không dùng tài khoản đó làm tài khoản service thông thường.

Khi **chuyển hệ thống cũ** từ quyền rộng sang quyền tối thiểu, cần đánh giá phụ thuộc thật: quyền dùng theo mùa, job ban đêm, khôi phục backup và luồng sự cố. Có thể ghi nhận quyền đang sử dụng, thử chính sách trong môi trường kiểm soát, giới hạn từng nhóm rồi mới thực thi rộng. Tránh hai cực đoan: giữ `admin` mãi vì sợ lỗi, hoặc thu hồi quyền sản xuất hàng loạt mà chưa hiểu các tác vụ hợp lệ.

**Configuration drift** (cấu hình lệch khỏi chuẩn) là một rủi ro dài hạn. Ngay cả khi template ban đầu an toàn, quyền thủ công cấp trong sự cố có thể còn tồn tại. Hãy so sánh cấu hình thực tế với policy/IaC được duyệt, cảnh báo quyền `*`, tài nguyên public, tài khoản đặc quyền không dùng và ngoại lệ hết hạn; quy trình sửa sai cần có owner và lịch xử lý.

## 8. Các sai lầm phổ biến khi đặt mặc định ít đặc quyền

**Gán `admin` lúc khởi tạo rồi “siết sau”.** Cửa sổ thời gian trước khi siết có thể đủ để dữ liệu bị lộ hoặc credential bị lợi dụng. Baseline phải được đặt trước khi tài nguyên nhận lưu lượng hoặc dữ liệu thật.

**Ẩn nút chức năng được xem là phân quyền.** Người dùng vẫn có thể gửi HTTP request trực tiếp. Server phải kiểm tra quyền trên hành động và đối tượng trong mỗi đường truy cập quan trọng.

**Chỉ giới hạn theo vai trò, không giới hạn theo đối tượng.** Vai trò `teacher` không mặc nhiên có quyền sửa khóa học của mọi giảng viên. Điều kiện “được phân công” phải được xác minh.

**Chấp nhận quyền `*` để tránh lỗi cấu hình.** Wildcard tăng bán kính ảnh hưởng nếu credential bị lộ. Chỉ cấp quyền mới sau khi xác định chính xác hành động/tài nguyên nào cần, có thể đo kiểm bằng hoạt động hợp lệ.

**Chỉ áp dụng cho user, quên workload và CI/CD.** Service account, pipeline, backup và job nền thường có quyền lớn, thời gian sống dài và ít tương tác người dùng. Chúng cần identity và policy riêng.

**Lỗi policy engine thì tự cho phép.** Mặc định cho phép khi không quyết định được quyền biến sự cố vận hành thành sự cố bảo mật. Hành vi khi lỗi phải được thiết kế, test và giám sát.

**Chỉ kiểm tra lúc tạo tài khoản.** Quyền thay đổi khi dữ liệu đổi owner, enrollment hết hạn hoặc role bị thu hồi. Hệ thống cần kiểm tra tại thời điểm sử dụng với chiến lược cache và thu hồi phù hợp.

**Không có bằng chứng âm tính.** API trả thành công với tài khoản hợp lệ không chứng minh người sai quyền bị chặn. Mỗi đường truy cập quan trọng cần ca kiểm thử từ chối.

## 9. Bài tập áp dụng: cấu hình mặc định cho hệ thống bài kiểm tra

Một nền tảng học tập mở chức năng thi trực tuyến. Có bốn chủ thể: `student`, `instructor`, `grading-worker` và `deployment-bot`. Hệ thống chứa đề thi chưa công bố, bài nộp, điểm, đáp án và kết quả tổng hợp. Tài khoản mới được tạo không có cấu hình quyền thủ công.

**Yêu cầu:**

1. Đặt role khởi tạo cho người dùng mới và liệt kê quyền tối thiểu của từng chủ thể. Phân biệt đọc, nộp, chấm, công bố và sửa điểm.
2. Xác định ít nhất hai trust boundary cần kiểm tra quyền.
3. Đề xuất cơ chế đối với trường hợp giảng viên phải sửa điểm do có khiếu nại.
4. Viết ít nhất ba negative test và một failure test.
5. Nêu cách kiểm tra rằng cài đặt lại môi trường không trả về cấu hình quyền rộng.

**Gợi ý xử lý:**

| Chủ thể | Mặc định nên có | Không có mặc định |
| --- | --- | --- |
| Student | Xem bài thi được giao, nộp bài của chính mình trong thời gian hợp lệ, xem kết quả sau khi công bố | Đọc đề thi chưa mở, đáp án bí mật, bài nộp của người khác, chỉnh điểm |
| Instructor | Quản lý đề thi và xem bài nộp trong lớp được phân công, thao tác công bố theo chính sách | Quản lý bài thi thuộc lớp khác, sửa mọi điểm không qua quy trình |
| Grading Worker | Đọc bài nộp được giao để chấm và ghi kết quả vào phạm vi chấm được phê duyệt | Cấp vai trò, thay đổi danh tính, đọc toàn bộ lớp khác hoặc xóa đề thi |
| Deployment Bot | Triển khai vào đúng môi trường, dùng artifact đã được duyệt | Tự cấp thêm IAM, đọc dữ liệu bài nộp, thay quyền production tùy ý |

Ranh giới ví dụ: **trình duyệt → Exam API** (xác thực và phân quyền trên bài thi, lớp, thời gian) và **Grading Worker → kho bài nộp/điểm** (danh tính workload, quyền theo nhiệm vụ). Việc sửa điểm có thể yêu cầu vai trò có quyền cụ thể, lý do, phê duyệt thứ hai cho thay đổi nhạy cảm, ghi audit và giới hạn thời gian. Negative test tối thiểu: học viên truy cập đáp án chưa công bố; giảng viên sửa bài của lớp khác; grading worker yêu cầu quyền admin. Failure test: nguồn chính sách không phản hồi, thao tác công bố/sửa điểm phải từ chối có kiểm soát. Template hạ tầng và các bài kiểm tra policy cần xác minh quyền sau mỗi lần triển khai.

## 10. Checklist trước khi đưa thiết kế vào sử dụng

- [ ] Mọi user role, service account, pipeline và job nền đã có chủ sở hữu cùng nhiệm vụ nghiệp vụ được mô tả.
- [ ] Tài khoản mới không nhận quyền quản trị, xuất dữ liệu hoặc thay đổi IAM ngoài nhu cầu đã duyệt.
- [ ] Quyền được giới hạn theo **hành động, tài nguyên, tenant, điều kiện và thời gian** khi phù hợp.
- [ ] Cả việc **cấp phát quyền mặc định** và **kiểm tra lúc truy cập tài nguyên** đều được thực thi phía server/hạ tầng.
- [ ] Chính sách từ chối khi thiếu allow hợp lệ; lỗi xác minh quyền không tự biến thành allow.
- [ ] Secret, token, DB credential, backup, cổng mạng và quyền workload được cấu hình theo nhu cầu tối thiểu.
- [ ] Các endpoint debug, tính năng quản trị và quyền public không cần thiết bị tắt trước triển khai.
- [ ] Có test thành công cho tác vụ hợp lệ, test từ chối cho yêu cầu trái quyền và test khi phụ thuộc lỗi.
- [ ] Có cơ chế cấp quyền tạm thời, ghi audit, thu hồi và rà soát ngoại lệ.
- [ ] Policy/IaC và kiểm tra định kỳ có khả năng phát hiện quyền cấp quá rộng hoặc cấu hình bị lệch.

**Kết quả mong đợi** là một bản đồ rõ ràng từ *nhiệm vụ hợp lệ → danh tính → hành động và tài nguyên cần thiết → quyền mặc định → kiểm soát thực thi → bằng chứng kiểm thử*. Khi có lỗ hổng ở một thành phần, đặc quyền tối thiểu giúp giới hạn những gì kẻ tấn công có thể làm bằng chính danh tính của thành phần đó. Khi thiết kế một tính năng mới, mặc định an toàn giúp nhóm phát triển xét quyền và ranh giới tin cậy **trước khi triển khai** thay vì chỉ sửa khi phát hiện sự cố.
