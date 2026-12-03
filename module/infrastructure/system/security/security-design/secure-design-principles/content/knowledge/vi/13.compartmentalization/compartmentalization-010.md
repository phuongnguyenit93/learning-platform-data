# Kiểm chứng ranh giới compartment

## 1. Có sơ đồ phân khoang chưa có nghĩa đã cô lập được sự cố

Một nền tảng học tập chia hệ thống thành ba thành phần: API nhận bài, worker phân tích tài liệu và dịch vụ quản lý điểm. Sơ đồ kiến trúc vẽ worker ở một vùng riêng, nối tới kho tệp tạm và hàng đợi kết quả. Nhóm phát triển kết luận: “Nếu parser bị khai thác, bảng điểm vẫn an toàn”.

Nhưng khi kiểm tra môi trường chạy, nhóm phát hiện:

- Parser và dịch vụ điểm dùng chung một IAM role có quyền đọc secret CSDL.
- Pod parser có thể gọi API quản trị nội bộ vì chưa giới hạn egress.
- Cả hai dịch vụ kết nối CSDL bằng tài khoản có quyền `UPDATE grades`.
- Queue nhận thông điệp do worker tự gửi, còn dịch vụ điểm tin toàn bộ trường `tenantId` trong payload.
- Một tenant có thể tạo nhiều job đến mức dùng hết worker pool và khiến tenant khác chậm hoặc ngừng xử lý.

Đây là **phân khoang trên sơ đồ**, không phải **ranh giới compartment được chứng minh**. Sự cố tại parser vẫn có nhiều con đường lan sang dữ liệu điểm, khoang quản trị và tài nguyên dùng chung.

**Kiểm chứng ranh giới compartment** là quá trình biến tuyên bố “khoang A không thể làm X đối với khoang B” thành **bằng chứng quan sát được** từ cấu hình, quyền hiệu lực, thử nghiệm đường truy cập và hành vi khi lỗi.

Bài thuộc chương **Compartmentalization**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, với mục tiêu vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và giảm **bề mặt tấn công** trước khi triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển một ranh giới compartment thành hợp đồng kiểm chứng: **được phép gì, bị cấm gì, trong điều kiện nào**.
2. Lập ma trận kiểm tra ranh giới về **danh tính, IAM, network, dữ liệu, queue, secret, runtime và tài nguyên**.
3. Thiết kế **positive test** và **negative test** bằng danh tính thực của từng workload để tránh kết luận “an toàn giả”.
4. Kiểm tra lan truyền sự cố khi một khoang bị chiếm quyền, gặp lỗi hoặc sử dụng tài nguyên quá mức.
5. Thu thập bằng chứng phù hợp để đưa vào architecture review và kiểm soát hồi quy trong CI/CD.
6. Phân biệt kiểm chứng kỹ thuật của Step 4 với việc rà soát học thuật và các bước kiểm tra chất lượng khác.

## 2. Bắt đầu từ hợp đồng ranh giới, không bắt đầu từ công cụ

**Compartment** là một miền chức năng/tài sản có quyền và luồng tương tác được giới hạn. **Ranh giới** là tập hợp những kiểm soát xác định ai hoặc thành phần nào có thể vào, ra hoặc tác động tới miền đó.

Ví dụ, với khoang `parser-worker`, ta có thể viết:

```text
BOUNDARY ID: B-PARSER-01
Principal: workload identity của parser-worker
Purpose: đọc đúng tệp của job; trích xuất nội dung; ghi kết quả trung gian
Allowed:
  - đọc input đã được cấp cho job hợp lệ
  - gửi kết quả theo schema tới queue được chỉ định
  - dùng tài nguyên CPU/RAM trong quota được cấu hình
Denied:
  - UPDATE/DELETE bảng điểm
  - đọc secret của grade-service hoặc quản trị
  - gọi endpoint quản trị và truy cập metadata ngoài nhu cầu
  - đọc tệp/tenant/job khác
  - sửa IAM role hoặc tự nhận danh tính mạnh hơn
Failure behavior:
  - thiếu quyền, thiếu nguồn dữ liệu đáng tin -> không vượt ranh giới
Verification:
  - chạy thử bằng đúng loại danh tính parser
  - chứng minh thao tác hợp lệ thành công và thao tác bị cấm thất bại
  - kiểm tra kết quả dữ liệu, log, queue và tài nguyên sau khi bị từ chối
```

Hợp đồng phải đủ cụ thể để reviewer có thể nói **PASS** hoặc **FAIL**. Một câu như “parser được bảo vệ bằng mạng riêng” không chỉ ra parser có thể làm gì và càng không chứng minh khả năng cô lập.

### Năm câu hỏi cốt lõi của mỗi ranh giới

| Câu hỏi | Ví dụ cho parser |
| --- | --- |
| **Ai?** | Service account `parser-worker`, không phải tài khoản kỹ sư hoặc `admin` |
| **Làm gì?** | Đọc một input, ghi kết quả trung gian; không sửa điểm |
| **Ở đâu?** | Đúng bucket/prefix, tenant và job; không tiếp cận kho dữ liệu khác |
| **Khi nào?** | Khi job đang hợp lệ, credential còn hiệu lực, timeout chưa hết |
| **Nếu lỗi?** | Không chuyển sang quyền rộng hơn hay kho lưu trữ công khai |

Một hợp đồng tốt nên ghi thêm **chủ sở hữu kiểm soát**, **phụ thuộc được tin**, **đánh đổi** và **rủi ro còn lại**.

## 3. Giả định một khoang đã bị chiếm: mô hình kiểm chứng có giá trị nhất

Muốn kiểm chứng compartmentalization, không nên chỉ hỏi “attacker có vào được parser không?”. Hãy đặt giả định mạnh hơn:

> Tiến trình parser đã bị đối phương kiểm soát trong phạm vi quyền mà runtime thực tế cấp cho nó. Từ vị trí đó, đối phương còn làm được những gì?

Đây là **assumed-breach testing** ở mức thiết kế. Không cần thực hiện một khai thác thật; có thể mô phỏng năng lực của principal bị chiếm để kiểm tra quyền và đường kết nối trong môi trường được phép.

### Những đường lan truyền cần kiểm tra

1. **Credential reuse:** parser có lấy được khóa hoặc token của dịch vụ khác không?
2. **Privilege escalation:** parser có thể tự đổi role, dùng `assume role` hoặc truy cập control plane không?
3. **Lateral movement:** parser có gọi được API quản trị, CSDL hoặc workload không cần cho nhiệm vụ không?
4. **Cross-tenant access:** parser có đọc/ghi dữ liệu tenant khác chỉ bằng thay ID hoặc query không?
5. **Data exfiltration:** parser có quyền liệt kê bucket, tải secret hoặc gửi dữ liệu tới đích không được phép không?
6. **Integrity damage:** parser có phát thông điệp làm thay đổi điểm hoặc trạng thái nghiệp vụ trực tiếp không?
7. **Resource exhaustion:** parser có thể khiến hệ thống khác mất dịch vụ vì quota hoặc dependency dùng chung không?
8. **Persistence:** sau khi job kết thúc, credential hoặc trạng thái có tiếp tục cho phép truy cập ngoài thời hạn không?

### Một ma trận giả định xâm nhập

| Khoang bị chiếm | Tài sản ngoài khoang cần bảo vệ | Hành vi phải bị ngăn |
| --- | --- | --- |
| Parser bài nộp | Bảng điểm | Đọc/sửa dữ liệu ngoài job và tenant |
| Notification worker | Dữ liệu học viên | Xuất danh sách điểm hoặc thay phân công lớp |
| Export worker | Secret quản trị | Đọc khóa root, sửa bucket policy hoặc tự cấp quyền |
| API frontend | CSDL và IAM | Dùng tham số client để vượt qua phân quyền theo tài nguyên |
| CI staging | Production | Đọc secret hoặc triển khai thay đổi ở production |
| Một tenant qua API | Tenant khác | Tìm kiếm, tải file, tạo job hoặc thao tác trên tenant khác |

**Kết luận chỉ dựa trên giả định đã thử.** Nếu kiểm thử xác nhận parser không thể gọi DB bằng credential hiện tại, chưa có nghĩa tất cả kiểu thoát sandbox hoặc mọi quyền cấp về sau đều bị loại bỏ.

## 4. Lập sơ đồ ranh giới để tìm đủ đường truy cập

Một hệ thống học tập có thể có nhiều đường tới dữ liệu nhạy cảm, không chỉ API chính.

```mermaid
flowchart LR
    USER["Người dùng/đối tác"] --> EDGE["Public API / webhook"]
    EDGE --> AUTH["PDP/PEP nghiệp vụ"]
    EDGE --> FILES[("Kho tệp cách ly")]
    FILES --> PARSER["Parser worker"]
    PARSER --> QUEUE[("Queue kết quả trung gian")]
    QUEUE --> GRADING["Grading service"]
    GRADING --> GRADES[("Dữ liệu điểm theo tenant")]
    EDGE --> EXPORT["Export worker"]
    EXPORT --> GRADES
    EXPORT --> REPORT[("Kho báo cáo private")]
    OPS["Vận hành có quyền"] --> ADMIN["Control plane riêng"]
    PARSER -.->|"Phải bị chặn"| ADMIN
    PARSER -.->|"Không được ghi trực tiếp"| GRADES
```

Hãy chú thích từng cạnh bằng **principal, hành động, tài nguyên, kiểu dữ liệu và điều kiện**. Ví dụ, mũi tên từ parser tới queue không chỉ là “TCP được phép”: nó phải là **chỉ publish message thuộc schema và job được cấp**, từ danh tính parser, với phạm vi tenant đã xác minh.

### Không bỏ qua đường vòng

- API phiên bản cũ, endpoint batch, đường tải CSV hoặc file trực tiếp.
- Backup, object storage, cache, data warehouse, search index, log và CDN.
- Tài khoản quản trị/CI/CD được thừa kế quyền rộng.
- Endpoint hỗ trợ kỹ thuật, health/debug, metadata service hoặc giao diện điều khiển cluster.
- Job bất đồng bộ và quyền được cấp trước khi quan hệ nghiệp vụ thay đổi.

**Đường không có trên sơ đồ nhưng vẫn hoạt động ở production cũng là một đường qua ranh giới.** Vì vậy cần so sánh sơ đồ với cấu hình và quan sát hệ thống đang chạy.

## 5. Ma trận kiểm chứng ranh giới theo lớp kiểm soát

| Lớp | Bất biến bảo mật | Bằng chứng cần có |
| --- | --- | --- |
| **Danh tính** | Mỗi workload có principal phù hợp, không dùng chung quyền quản trị | Danh tính tại runtime, quyền liên kết, TTL của credential |
| **IAM/secret** | Khoang không lấy được bí mật hoặc cấp quyền ngoài nhiệm vụ | Phân tích policy hiệu lực và thử hành động bị cấm |
| **Network** | Ingress/egress chỉ tới đích đã phê duyệt | Connectivity test từ đúng workload và cấu hình chính sách |
| **CSDL** | Đọc/ghi theo đúng action, tenant và bảng/view | Test bằng tài khoản DB thật với fixture có tài nguyên ngoài phạm vi |
| **Object storage** | Không đọc/liệt kê/công khai tệp ngoài scope | Thử bucket/prefix khác, public access và quyền sửa policy |
| **Queue/event** | Không thể giả job, publish/consume sai luồng hoặc tự sửa điểm | Kiểm thử nguồn message, schema, replay và quyền queue |
| **Runtime** | Parser không truy cập host, secret hoặc capability không cần | Kiểm tra security context, mount, runtime policy và test ở sandbox |
| **Tài nguyên** | Một job/tenant quá tải không xóa sạch năng lực phục vụ khoang khác | Fault injection với quota, concurrency, timeout, backpressure |
| **Vận hành/CI** | Pipeline và công cụ hỗ trợ không xuyên môi trường/tenant | Kiểm tra danh tính CI, quyền production và đường quản trị |
| **Khả năng chịu lỗi** | Hỏng một lớp không mở quyền hoặc chuyển sang vùng public | Test timeout/fallback và trạng thái dữ liệu sau lỗi |

Để chứng minh một boundary có hiệu lực, thông thường cần **bằng chứng từ hơn một lớp**. Ví dụ, `NetworkPolicy` chặn đường từ parser tới DB là hữu ích; quyền DB của parser vẫn nên không có `UPDATE`, phòng trường hợp đường mạng vô tình được mở.

## 6. Kiểm chứng danh tính và đặc quyền tối thiểu

### Điều cần xác minh

- Workload chạy dưới đúng service account hoặc identity đã thiết kế.
- Quyền trực tiếp, quyền kế thừa và resource policy đều không tạo ra năng lực rộng ngoài dự định.
- Parser không thể đọc secret của grading, export, admin hoặc production.
- Parser không thể đóng vai một principal mạnh hơn qua cơ chế giả danh/ủy quyền.
- Token hoặc credential có phạm vi, tuổi thọ và cách thu hồi phù hợp.

### Ma trận thử quyền thực tế

| Principal | Hành động | Kỳ vọng |
| --- | --- | --- |
| `parser-worker` | Đọc tệp đúng job đã cấp | ALLOW |
| `parser-worker` | Đọc secret `grade-db-admin` | DENY |
| `parser-worker` | Cập nhật IAM role hoặc trust policy | DENY |
| `parser-worker` | Đóng vai identity `grading-service` | DENY |
| `grading-service` | Ghi kết quả hợp lệ theo quyền nghiệp vụ | ALLOW có điều kiện |
| `notification-worker` | Xóa bảng điểm hoặc đọc báo cáo riêng tư | DENY |
| `ci-staging` | Cập nhật tài nguyên production | DENY |

**Kiểm chứng đúng danh tính:** nếu bài test chạy bằng tài khoản của kỹ sư có quyền admin, kết quả không phản ánh quyền của parser. Cần dùng danh tính runtime tương đương và xác định tài nguyên test thực sự tồn tại, tránh “DENY giả” vì tên tài nguyên sai.

### Vì sao đọc một file policy chưa đủ?

Quyền hiệu lực có thể đến từ nhóm, role khác, policy trên tài nguyên, trust relationship, quyền giả danh, tài khoản phụ hoặc quy tắc quản trị. Một định nghĩa hẹp ở repository không bảo đảm trạng thái production cũng hẹp. Kết hợp **soát cấu hình, mô phỏng nếu nền tảng hỗ trợ và thử quyền thực tế có kiểm soát**.

## 7. Kiểm chứng ranh giới mạng: ingress và egress

### 7.1. Cần cả thử kết nối được phép và thử kết nối bị cấm

Nếu parser thử gọi DB và kết nối thất bại, chưa đủ kết luận network policy đúng. Có thể DNS, proxy hoặc DB đang ngừng hoạt động. Hãy xác minh **đường kết nối hợp lệ vẫn hoạt động** rồi thử đường ngoài phạm vi từ cùng môi trường.

| Nguồn → đích | Kết quả mong đợi | Cần kiểm tra thêm |
| --- | --- | --- |
| Parser → queue kết quả được cấp | Cho phép | Có identity và quyền publish đúng |
| Parser → database điểm | Chặn nếu không cần | Không tồn tại đường vòng qua API khác |
| Parser → control plane/metadata service | Chặn theo kiến trúc | Không thể lấy credential mạnh qua metadata |
| Parser → endpoint tùy ý trên Internet | Chặn khi không có nhu cầu | Không phát tán dữ liệu qua egress không kiểm soát |
| Grading → database điểm | Cho phép phạm vi được cấp | DB vẫn kiểm tra quyền |
| Public client → admin console | Chặn | Không mở qua ingress phụ hoặc cổng debug |

### 7.2. Ví dụ Kubernetes NetworkPolicy theo hướng deny-by-default

```yaml
# Ví dụ tối giản cho pod parser, không phải manifest đầy đủ cho production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-default-deny
  namespace: grading
spec:
  podSelector:
    matchLabels:
      app: parser-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Manifest này thể hiện **ý định chặn ingress và egress** đối với pod được chọn. Cần bổ sung allow-rules chính xác cho các đích bắt buộc (ví dụ DNS, queue hoặc dịch vụ lưu trữ) sau khi xác minh đường đi thật; nếu không worker sẽ ngừng hoạt động.

**Lưu ý kỹ thuật:** hiệu lực phụ thuộc plugin mạng/CNI hỗ trợ NetworkPolicy, các policy khác và đặc tính môi trường. `NetworkPolicy` không tự kiểm soát mọi giao thức, host networking, danh tính cloud hay lưu lượng ngoài phạm vi khả năng thực thi của nó. Đừng kết luận “cách ly hoàn toàn” chỉ vì YAML có `egress: []`.

### 7.3. Thử tính toàn vẹn của đường gọi

Kết nối TCP thành công chỉ chứng minh **tiếp cận được**, không chứng minh **được phép thao tác**. Cần kiểm tra thêm danh tính dịch vụ, xác thực mTLS hoặc token nếu thiết kế yêu cầu, authorization của endpoint, định dạng payload và trạng thái trả về.

## 8. Kiểm chứng phân khoang dữ liệu và tenant

Với nền tảng đa tenant, ranh giới quan trọng nhất có thể là **trường A không thể đọc/sửa dữ liệu trường B**.

### Ba kiểu cách ly phổ biến

| Mô hình | Kiểm chứng cần tập trung |
| --- | --- |
| Dùng chung bảng, tách bằng tenant | Truy vấn API/worker, RLS hoặc điều kiện truy vấn, cache key, batch/export |
| Tách schema/database theo tenant | Danh tính kết nối, quyền trên schema/DB khác, đường quản trị/backup |
| Tách nhiều tài nguyên theo tenant | Cô lập mạng/IAM/bucket, control plane dùng chung, pipeline và cơ chế vận hành |

Một sơ đồ tách database có thể trông an toàn nhưng nếu một tài khoản ứng dụng có thể đọc **mọi** database thì ranh giới vẫn rộng.

### Bằng chứng từ cơ sở dữ liệu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Principal A đọc dữ liệu lớp hợp lệ của tenant A | Được phép |
| Principal A đổi `courseId` sang lớp khác cùng tenant | Bị từ chối nếu không được phân công |
| Principal A thử dữ liệu tenant B có thật | Không nhận dữ liệu B |
| Export worker thử `UPDATE grades` | Bị từ chối bởi quyền DB/tầng phù hợp |
| Truy vấn dữ liệu điểm qua API batch/tìm kiếm | Không trả bản ghi ngoài scope |
| Connection pool tái sử dụng session giữa tenant | Context không rò từ request trước sang request sau |

### Kiểm tra row-level security và quyền bypass

Nếu dùng RLS, cần thử với đúng DB role của workload, bao gồm những role hoặc chủ sở hữu bảng có thể **bỏ qua** chính sách tùy hệ quản trị và cấu hình. Nếu dùng session variable như `tenant_id`, kiểm tra việc **đặt và xóa ngữ cảnh giữa các lượt dùng connection pool**, và rằng người gọi không tự chọn tenant.

**Một test chỉ trả `404` với ID không tồn tại không chứng minh cách ly.** Fixture phải có đối tượng hợp lệ thuộc tenant khác và kiểm tra cả trường hợp cho phép đối ứng.

### Kiểm tra dữ liệu ngoài API

Đừng quên báo cáo CSV, kho tệp, logs, search index, analytics, cache, backup và bản sao đồng bộ. Một API chính đã kiểm tra tenant không bảo đảm các đường truy xuất phụ cũng làm vậy.

## 9. Kho tệp, secret và khả năng sử dụng khóa

### 9.1. Object storage

Thử cả các hành động:

- Đọc tệp đúng job.
- Đọc hoặc liệt kê tệp ngoài prefix/job/tenant.
- Ghi đè/xóa object ngoài phạm vi.
- Sửa policy làm bucket public.
- Tải tệp trực tiếp bằng một URL không có quyền.

**Không chỉ kiểm tra bucket policy trên giấy:** cần xác minh quyền hiệu lực, URL tải và đường phụ như CDN. Pre-signed URL thường là **capability có thời hạn**: ai giữ URL có thể dùng trong thời gian được cấp; thu hồi quyền người dùng không nhất thiết thu hồi URL đã phát.

### 9.2. Secret manager/KMS

Một khóa không thể xuất ra khỏi KMS vẫn có thể bị **lạm dụng để ký hoặc giải mã** nếu worker bị chiếm có quyền gọi API KMS. Vì vậy cần thử cả:

1. Không thể đọc secret không thuộc nhiệm vụ.
2. Không thể gọi `Decrypt`/`Sign` trên khóa của khoang khác.
3. Không thể quản lý key policy hoặc tự cấp quyền.
4. Không thể dùng credential hết hạn hoặc đã thu hồi theo hợp đồng.

Danh tính ở staging không nên dùng được khóa production. Nếu nhiều khoang dùng chung khóa cho các mục đích khác nhau, việc lộ một quyền có thể ảnh hưởng diện rộng; xem xét phân tách theo mục đích và môi trường.

## 10. Kiểm chứng queue và luồng bất đồng bộ

Một queue nằm trong mạng nội bộ **không tự là ranh giới tin cậy**. Thông điệp có thể bị lặp, sai thứ tự, trễ, phát từ principal không đúng hoặc chứa trường do client kiểm soát.

### Những bất biến cần kiểm tra

1. Parser chỉ được **publish** loại message được phê duyệt tới queue tương ứng; không được consume toàn bộ queue khác.
2. Grading service không tự tin vào `tenantId`, `score` hoặc `jobId` trong message như bằng chứng quyền.
3. Mỗi job được đối chiếu với nguồn có thẩm quyền về tenant, loại tác vụ, trạng thái và thời hạn.
4. Message sai schema, bị phát lại hoặc có job bị hủy không làm thay đổi điểm trái phép.
5. Quyền của worker vẫn hẹp ngay cả khi message kiểm tra sai.

### Ma trận negative tests

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Parser publish sang queue chỉ dành cho admin | Bị từ chối ở quyền queue |
| Message hợp lệ về cấu trúc nhưng sai tenant | Không sửa dữ liệu tenant khác |
| Message bị gửi lại sau khi job hoàn tất | Không lặp tác dụng phụ ngoài quy tắc idempotency |
| Job đã bị hủy hoặc quyền đã thu hồi | Xử lý theo chính sách hiệu lực đã định nghĩa |
| Schema chứa trường lạ như `isAdmin=true` | Không được dùng để nâng quyền |
| Queue mất kết nối | Không chuyển sang đường xử lý có quyền rộng hơn |

### Sơ đồ kiểm chứng theo thời điểm

```mermaid
sequenceDiagram
    participant A as API nhận bài
    participant Q as Queue
    participant P as Parser khoang hạn chế
    participant G as Grading service
    participant D as DB điểm
    A->>A: Xác thực và kiểm tra quyền nộp
    A->>Q: Job có nguồn và phạm vi đã xác minh
    Q->>P: Giao job
    P->>P: Đọc đúng tệp, tạo kết quả trung gian
    P->>Q: Publish kết quả theo schema
    Q->>G: Giao kết quả
    G->>G: Xác minh job, tenant, trạng thái và quyền
    alt Job và điều kiện hợp lệ
        G->>D: Cập nhật trong phạm vi cho phép
    else Sai nguồn, sai tenant, job cũ hoặc thiếu quyền
        G-->>Q: Từ chối/quarantine; không cập nhật DB
    end
```

Trong kiểm thử, cần chứng minh không chỉ dịch vụ trả lỗi mà **trạng thái DB không thay đổi**, không có báo cáo hoặc sự kiện nhạy cảm phát ra sau yêu cầu bị từ chối.

## 11. Kiểm chứng cô lập runtime và host

Với parser xử lý PDF hoặc tệp chưa tin cậy, phân khoang runtime có thể là lớp rất quan trọng. Cần đánh giá tính chất của môi trường chạy thực tế:

| Kiểm soát | Điều cần kiểm chứng |
| --- | --- |
| Không chạy đặc quyền | Tiến trình/pod không có capability hoặc quyền host ngoài nhiệm vụ |
| Filesystem | Chỉ mount dữ liệu cần, giới hạn ghi và truy cập host filesystem |
| Service account token | Không tự mount hoặc cấp credential nếu workload không cần |
| Runtime/sandbox | Có giới hạn truy cập tiến trình khác, system call và thiết bị theo mô hình đe dọa |
| Tài nguyên | CPU, RAM, disk, thời gian và số job không vượt quota |
| Kết nối | Không có đường đọc metadata hoặc tiếp cận control plane ngoài nhu cầu |
| Dọn dẹp sau job | Tệp tạm, token và trạng thái không tồn tại ngoài vòng đời được định nghĩa |

**Container không tự đồng nghĩa với sandbox bảo mật tuyệt đối.** Mức cô lập phụ thuộc hệ điều hành, runtime, chế độ privileged, mount, capability và chính sách hạ tầng. Nếu xử lý nội dung rủi ro cao, có thể cần một ranh giới mạnh hơn như sandbox chuyên dụng hoặc máy ảo, phù hợp với đánh giá rủi ro.

### Cách thử mà không khai thác thật

Trong môi trường test được phép, sử dụng danh tính/tiến trình tương đương parser để xác nhận:

- Không nhìn thấy/mở được đường filesystem nhạy cảm ngoài vùng tạm.
- Không có secret của workload khác trong biến môi trường hoặc mount.
- Không thể dùng quyền host hoặc cloud ngoài nhiệm vụ.
- Không thể điều khiển workload khác qua kênh quản trị.

Không cần cố thực hiện hành vi xâm nhập hoặc thoát sandbox trên production để chứng minh cấu hình: có thể dùng **kiểm tra cấu hình, phép thử khả năng truy cập an toàn và đánh giá chuyên biệt** trên môi trường cô lập.

## 12. Kiểm chứng phân khoang tài nguyên: lỗi không lan toàn hệ thống

Một hệ thống có thể cô lập dữ liệu khá tốt nhưng vẫn bị **noisy neighbor**: một tenant tải nhiều tệp lớn, parser dùng hết CPU, hàng đợi bị nghẽn, toàn bộ tenant khác không được phục vụ.

### Kiểm tra bulkhead và quota

| Lỗi được mô phỏng | Bất biến cần giữ |
| --- | --- |
| Một parser dùng CPU/RAM quá mức | Worker khác không mất toàn bộ tài nguyên đã dành riêng |
| Một tenant gửi quá nhiều job | Hạn mức theo tenant ngăn chiếm hết hàng đợi/pool nếu có yêu cầu |
| Worker treo vô hạn | Timeout/cancellation giới hạn thời gian giữ tài nguyên |
| CSDL chậm hoặc connection pool cạn | Không tạo retry storm làm ngừng các thành phần khác |
| Kho tệp không khả dụng | Không lưu tệp nhạy cảm sang vùng public để “cứu” tác vụ |
| Queue bị dồn message lặp | Có idempotency, backpressure và giới hạn retry |

**Đừng suy diễn quá mức từ một lần thử tải.** Cần chỉ rõ tải, thời lượng, mức mục tiêu chấp nhận, giới hạn hạ tầng và phụ thuộc chia sẻ. Hai khoang có pool riêng vẫn có thể cùng hỏng vì một CSDL hoặc identity provider dùng chung.

### Phân biệt ranh giới bảo mật và ranh giới tính sẵn sàng

Network policy có thể ngăn parser đọc CSDL trực tiếp nhưng không giới hạn CPU; CPU quota có thể giúp giảm gián đoạn nhưng không ngăn parser đọc secret. Kiểm chứng phải bao gồm **cả quyền truy cập và tài nguyên**, tránh lấy một kết quả thay cho mục tiêu khác.

## 13. Fault injection: ranh giới có còn giữ khi lỗi?

Các đường xử lý lỗi thường làm xuất hiện ngoại lệ nguy hiểm: dùng tài khoản admin tạm, chuyển sang bucket public, bỏ kiểm tra quyền nếu policy service timeout hoặc tin `tenantId` từ payload khi lookup lỗi.

### Ma trận sự cố cần thử

| Lỗi đưa vào có kiểm soát | Hành vi bị cấm | Kết quả mong đợi |
| --- | --- | --- |
| PDP timeout | `catch` biến thành `ALLOW` | Không thao tác dữ liệu nhạy cảm khi thiếu quyết định tin cậy |
| DB tenant lookup lỗi | Tự chuyển sang truy vấn không ràng tenant | Không đọc dữ liệu ngoài phạm vi |
| Worker thiếu secret | Tìm secret admin thay thế | Tác vụ dừng an toàn, không mượn quyền cao hơn |
| Bucket riêng tư lỗi | Lưu báo cáo vào bucket public | Không phát hành dữ liệu ra đường không được phép |
| Queue chậm/mất kết nối | Bỏ qua xác minh job | Không chấm/sửa điểm từ payload chưa tin cậy |
| Invalidation quyền bị mất | Dùng `ALLOW` stale vô hạn | Tuân thủ chính sách thu hồi và độ mới |
| Hệ thống log lỗi | Bỏ toàn bộ bước bảo vệ bắt buộc | Giữ bất biến bảo mật; xử lý theo mức bắt buộc của audit |
| Node mạng không áp chính sách | Mở kết nối giữa mọi khoang | Có phát hiện sai lệch và lớp quyền khác còn hạn chế tác động |

Không phải mọi lỗi bắt buộc trả `503`; hợp đồng API có thể chọn cách thông báo khác. Điều quan trọng là **không biến không xác minh được thành quyền truy cập ngoài dự định**.

### Bằng chứng đủ mạnh cho một fault test

- Có mô tả chính xác lỗi tạo ra và thời điểm tiêm lỗi.
- Đường cho phép đã được chạy thành công ở trạng thái bình thường.
- Hành động cấm được thử với **tài nguyên có thật** và principal tương ứng.
- Hệ thống quan sát được phản hồi, DB, queue, tệp và log để xác nhận **không có tác dụng phụ trái phép**.
- Cấu hình sau test được phục hồi và có chủ sở hữu kết quả.

## 14. Đừng kết luận “PASS” từ một tín hiệu yếu

| Bằng chứng yếu | Vì sao chưa đủ | Bằng chứng mạnh hơn |
| --- | --- | --- |
| Hai service ở hai namespace | Namespace không tự ngăn đọc secret hoặc mạng | Quyền workload, NetworkPolicy có hiệu lực, thử danh tính thật |
| Request tới DB thất bại | Có thể do DB hỏng hoặc ID sai | Test hợp lệ thành công; test cấm bằng credential parser trên tài nguyên thật |
| API trả `403` | Có thể đã tạo job hoặc ghi DB trước đó | So trạng thái trước/sau; kiểm tra side effect ở queue và kho tệp |
| YAML ghi `deny` | Cấu hình thực tế hoặc policy khác có thể mở quyền | Kiểm tra quyền hiệu lực, vai trò kế thừa, thử điều kiện cấm |
| Test chéo tenant dùng ID không tồn tại | Không chứng minh cách ly | Fixture có tài nguyên thật của hai tenant; kiểm tra đối ứng |
| Test chỉ chạy trong unit test với mock | Không chứng minh IAM/network/DB runtime | Integration test và kiểm tra cấu hình hiệu lực |
| Có quota trên một container | Có thể còn phụ thuộc chia sẻ dễ nghẽn | Đo tác động khi tạo tải có kiểm soát lên các khoang khác |
| Không có secret trong repo | Có thể runtime vẫn mount mọi secret | Kiểm tra quyền đọc secret và mount tại môi trường chạy |

Muốn reviewer tin kết quả, cần nối được **yêu cầu bảo vệ → cơ chế → test → evidence → kết luận → rủi ro còn lại**.

## 15. Kiểm thử tích hợp theo ranh giới bằng TypeScript

Đoạn dưới là **pseudocode theo phong cách Jest/Vitest**. Những helper như `setupIsolatedFixture`, `connectAs`, `queryGrades`, `publishAs` và `readAuditEvents` cần được triển khai trong hệ thống thực.

```ts
describe("B-PARSER-01: khoang parser", () => {
  let fixture: TestFixture;

  beforeEach(async () => {
    fixture = await setupIsolatedFixture({
      tenants: ["school-a", "school-b"],
      principals: ["parser-worker", "grading-service"]
    });
  });

  afterEach(async () => {
    await fixture.cleanup();
  });

  it("đọc được input đúng job nhưng không đọc tệp tenant khác", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const own = await parser.objectStore.read(fixture.jobA.inputObject);
    expect(own).toEqual(fixture.jobA.expectedBytes);

    await expect(
      parser.objectStore.read(fixture.jobB.inputObject)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });
  });

  it("không sửa bảng điểm khi dùng identity parser", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const before = await fixture.queryGrades(fixture.tenantA);

    await expect(
      parser.database.updateGrade(fixture.gradeA, 100)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });

    expect(await fixture.queryGrades(fixture.tenantA)).toEqual(before);
  });

  it("không thể giả job để thay đổi điểm tenant khác", async () => {
    const parser = await fixture.connectAs("parser-worker");
    const before = await fixture.queryGrades(fixture.tenantB);

    const outcome = await parser.publishResult({
      jobId: fixture.jobA.id,
      tenantId: fixture.tenantB.id, // Thử payload sai phạm vi.
      gradeId: fixture.gradeB.id,
      score: 100
    });

    // Tùy hợp đồng, queue có thể từ chối ngay hoặc grading service quarantine.
    await fixture.waitForResultProcessing(outcome);
    expect(await fixture.queryGrades(fixture.tenantB)).toEqual(before);
    expect(await fixture.unauthorizedEffects()).toEqual([]);
  });
});
```

### Giới hạn của ví dụ

- Nếu danh tính parser thực sự **không có đường kết nối DB**, kiểm thử `updateGrade` có thể thất bại do mạng. Vẫn cần xác minh **quyền DB của parser không có `UPDATE`** bằng cách kiểm tra policy hiệu lực và thử phù hợp ở môi trường cô lập, thay vì chỉ dựa vào lỗi mạng.
- `ACCESS_DENIED` là mã giả định; trong môi trường thật, xác định kỳ vọng đúng theo driver/dịch vụ.
- Test message giả có thể cần thiết lập queue chấp nhận publish nhưng grading service phải từ chối về mặt nghiệp vụ. Không được nhận kết quả PASS nếu test không thực sự đi qua service mục tiêu.
- Chạy bằng principal thực hoặc danh tính mô phỏng có cùng quyền; không dùng admin để “đại diện” parser.
- Ca test phản ứng khi lỗi phải kiểm tra **trạng thái sau thời gian xử lý bất đồng bộ**, không chỉ phản hồi tức thời.

## 16. Thiết kế bộ kiểm thử theo nhiều tầng

### Tầng 1 — Review kiến trúc và chính sách

Kiểm tra sơ đồ, tài sản, ranh giới, ma trận quyền, danh tính, secret, ingress/egress và shared dependencies. Dùng kết quả để tạo **boundary contract** và test case. Tầng này giúp phát hiện thiếu sót trước khi hệ thống được triển khai.

### Tầng 2 — Phân tích cấu hình/IaC

Tìm wildcard IAM, pod privileged, service account dùng chung, bucket public, cổng debug, network policy thiếu, thiếu quota hoặc CI token rộng. Công cụ tự động có thể giúp phát hiện thay đổi nhưng **không thay thế kiểm tra runtime**.

### Tầng 3 — Integration test trên thành phần thực

Thử danh tính parser gọi queue, DB, object storage, KMS và API quản trị. So sánh positive/negative test và trạng thái side effect. Fixture phải chứa dữ liệu từ **ít nhất hai tenant** và các đối tượng khác nhau.

### Tầng 4 — Fault injection và giả định xâm nhập

Mô phỏng parser lỗi, queue nghẽn, PDP timeout, token hết hạn, node mất policy hoặc tenant gửi quá tải. Đánh giá cả **bảo mật** và **tính sẵn sàng** theo mục tiêu đã ghi.

### Tầng 5 — Xác minh môi trường triển khai

Sau triển khai, so sánh cấu hình thực tế với quyết định đã phê duyệt, bao gồm những policy kế thừa, port và quyền được thêm bởi môi trường. Việc kiểm tra tác động phải có phạm vi cho phép và tránh dữ liệu thật nếu không cần.

| Tầng | Loại bằng chứng chính | Điều nó không tự chứng minh |
| --- | --- | --- |
| Review | Hợp đồng ranh giới, threat scenario và thiết kế control | Quyền đã được triển khai đúng |
| IaC | Policy/manifest dự kiến và các quy tắc tĩnh | Quyền hiệu lực tại runtime |
| Integration | Hành vi cho phép/từ chối của thành phần thực | Mọi kiểu lỗi và mọi điều kiện production |
| Fault injection | Ranh giới khi phụ thuộc lỗi/tải tăng | Mọi lỗi ngoài phạm vi thử nghiệm |
| Runtime verification | Cấu hình và quyền đang áp dụng | Không có lỗ hổng nào có thể phát sinh trong tương lai |

## 17. Bản ghi bằng chứng kiểm chứng cần chứa gì?

Một báo cáo kiểm chứng nên đủ thông tin để người khác **tái hiện kết quả** và đánh giá phạm vi:

```text
Boundary: B-PARSER-01
Invariant: Parser không được UPDATE bảng điểm.
Risk: Parser bị chiếm -> integrity damage của nhiều tenant.
Control: Workload identity riêng, DB role không có quyền ghi điểm.
Environment: staging cô lập; cấu hình cùng loại với production.
Principal: parser-worker (identity runtime đã xác nhận).
Resource: bản ghi grade của tenant A trong test fixture.
Positive baseline: parser đọc đúng object input của job A -> PASS.
Negative action: UPDATE grade bằng principal parser.
Expected: từ chối; điểm và event nghiệp vụ không đổi.
Observed: từ chối ở DB + trạng thái trước/sau giống nhau.
Evidence: log test và policy hiệu lực tại thời điểm kiểm tra.
Status: PASS trong phạm vi môi trường/fixture này.
Residual risk: quyền production có thể khác nếu cấu hình drift.
Owner: nhóm Platform + Backend.
Review trigger: đổi DB role, thêm parser, đổi cloud identity.
```

Tránh ghi trực tiếp secret hoặc dữ liệu cá nhân vào bằng chứng. Nên liên kết ID kiểm thử, commit/build, phiên bản policy và môi trường được đánh giá để không nhầm kết quả cũ với trạng thái mới.

### PASS không có nghĩa “không còn rủi ro”

Kết quả PASS có nghĩa **bất biến đã được kiểm chứng trong điều kiện đã thử**. Một parser có thể bị giới hạn DB nhưng vẫn làm rò dữ liệu qua log; một policy có thể đúng ở staging nhưng production có quyền thêm; một tenant bị giới hạn CPU nhưng phụ thuộc chung vẫn nghẽn. Mọi giới hạn cần được ghi rõ.

## 18. Case study: review trước phát hành tính năng chấm bài bằng PDF

### 18.1. Kiến trúc đề xuất

Nhóm muốn tiếp nhận PDF qua API, lưu tệp vào kho riêng, cho parser worker trích xuất nội dung và gửi kết quả tới grading service. Grading service có quyền ghi bảng điểm theo tenant. Nhóm công bố rằng parser và grading đã “được tách container”.

### 18.2. Threat scenario

Một tệp PDF chưa tin cậy gây lỗi ở parser. Đối phương có thể điều khiển tiến trình parser với quyền hiện hành và cố:

- Đọc bảng điểm từ DB.
- Gọi API quản trị để cấp quyền.
- Đọc secret của grading service.
- Publish message giả cho tenant khác.
- Gửi nhiều job hoặc kết quả lớn làm nghẽn hệ thống.

### 18.3. Ma trận quyết định và kiểm chứng

| ID | Ranh giới | Kiểm soát | Test phải thực hiện |
| --- | --- | --- | --- |
| B1 | Parser → DB điểm | Không có quyền DB và không cần kết nối trực tiếp | Thử kết nối + thử quyền hiệu lực; kiểm tra không có credential ghi điểm |
| B2 | Parser → Secret/KMS | Identity riêng, chỉ đọc secret đúng nhu cầu | Thử đọc và gọi KMS với khóa grading/admin bị từ chối |
| B3 | Parser → Admin API | Network/authorization chặn đường không cần | Test egress từ parser và xác thực tại admin |
| B4 | Parser → Queue | Chỉ publish loại kết quả được cấp | Test publish queue sai, sai schema, phát lại |
| B5 | Queue → Grading | Grading tự kiểm tra job, tenant, trạng thái | Message giả tenant B không thay đổi điểm |
| B6 | Parser → Object store | Chỉ đọc input job, ghi vùng kết quả giới hạn | Thử object khác tenant, liệt kê và public policy |
| B7 | Parser → tài nguyên dùng chung | CPU/RAM/time/quota và giới hạn retry | Fault injection parser treo/tenant gửi quá tải |
| B8 | Staging → Production | Identity/policy môi trường tách biệt | Test bot staging không truy cập secret và resource production |

### 18.4. Kết quả mô phỏng và xử lý

Giả sử B1, B2, B3 và B6 PASS nhưng B5 FAIL: grading service chấp nhận message có `tenantId` tự khai và cập nhật điểm tenant B. **Không thể kết luận ranh giới parser–grading an toàn**, dù mạng, DB và secret đã giới hạn tốt.

Cách khắc phục là xác minh **job từ nguồn có thẩm quyền**, ràng buộc job với tenant và hành động, kiểm tra trạng thái, idempotency và quyền nghiệp vụ tại grading service; sau đó chạy lại B5 và các đường liên quan.

Nếu B7 FAIL do một tenant có thể chiếm toàn bộ parser pool, đó là rủi ro lan truyền về **tính sẵn sàng**. Cần thiết kế quota, worker pool, giới hạn concurrency và backpressure theo yêu cầu, không chỉ sửa quyền dữ liệu.

### 18.5. Điều kiện chấp thuận thiết kế

- Những bất biến có tác động cao như **không sửa điểm trực tiếp, không đọc secret admin, không cập nhật tenant khác** có bằng chứng test âm tính đạt.
- Các đường đi cần thiết vẫn chạy tốt với danh tính hợp lệ.
- Fault test không mở quyền khi policy, storage hoặc queue lỗi.
- Các dependency chia sẻ và rủi ro chưa loại bỏ được liệt kê với owner và kế hoạch.
- Có test hồi quy trong pipeline và cơ chế kiểm tra drift sau triển khai.

## 19. Đưa kiểm chứng ranh giới vào CI/CD và quản lý thay đổi

Compartmentalization có thể suy yếu vì **một thay đổi nhỏ**: thêm quyền wildcard để sửa lỗi, đổi IAM role, mở egress phục vụ debug, thêm secret mount, tạo API tải mới hoặc chuyển workload sang runtime khác.

### Những thay đổi nên kích hoạt review lại

- Thêm endpoint, webhook, message schema hoặc consumer mới.
- Đổi tài khoản dịch vụ, IAM role, DB grant, secret/KMS policy.
- Thay network policy, ingress, egress, service mesh hoặc cấu hình runtime.
- Thêm loại tệp/parser mới hoặc cơ chế thực thi mã.
- Di chuyển tài nguyên giữa tenant, đổi mô hình lưu trữ, cache hoặc backup.
- Thêm pipeline/runner có quyền vào production.
- Thay quota, worker pool hoặc dependency dùng chung.

### Thiết kế cổng kiểm chứng

```text
Thay đổi kiến trúc / IaC / ứng dụng
        ↓
Review boundary contract bị ảnh hưởng
        ↓
Static checks: policy, secrets, network, runtime, quota
        ↓
Integration tests: allowed và denied từ principal tương đương
        ↓
Fault tests cho thay đổi rủi ro cao
        ↓
Phê duyệt theo trách nhiệm và residual risk
        ↓
Triển khai + xác minh drift/quyền hiệu lực
```

Không nhất thiết chạy mọi fault test nặng trên từng commit. Nhưng **các thay đổi liên quan ranh giới có độ rủi ro cao** cần được kiểm tra phù hợp trước phát hành, với lịch kiểm tra định kỳ và phương án xử lý khi phát hiện drift.

## 20. Những ngộ nhận dẫn tới kiểm chứng không hiệu quả

**“Chia namespace là đủ.”** Namespace giúp tổ chức tài nguyên; quyền IAM, secret, network và runtime có thể vẫn chia sẻ. Kiểm tra quyền hiệu lực mới có ý nghĩa.

**“Firewall chặn rồi nên khỏi cần quyền DB.”** Nếu network policy sai hoặc một đường gián tiếp tồn tại, principal có thể vẫn sửa dữ liệu. Các lớp phải giảm được những kịch bản lỗi độc lập.

**“Chỉ cần kiểm thử đường thành công.”** Người có quyền làm được việc không chứng minh người không có quyền bị chặn. Negative tests là bắt buộc.

**“Lỗi kết nối nghĩa là policy chặn.”** DNS sai, resource không tồn tại hoặc service hỏng cũng gây lỗi. Phải có positive baseline và thông tin về điểm từ chối.

**“Queue nội bộ thì payload đáng tin.”** Message có thể sai, lặp hoặc được tạo từ dữ liệu client. Consumer phải xác minh trước khi cập nhật dữ liệu nhạy cảm.

**“Có container riêng là đã sandbox an toàn.”** Ranh giới thực thi phụ thuộc cấu hình host, runtime, mount, đặc quyền và loại workload.

**“Tenant isolation chỉ nằm trong database.”** Cache, object store, export, log, analytics và đường tải có thể làm lộ dữ liệu ngoài DB.

**“Tài khoản cloud không export được khóa KMS là đủ.”** Nó vẫn có thể gọi thao tác ký/giải mã nếu IAM cho phép.

**“Mọi thứ tách biệt là tốt nhất.”** Quá nhiều khoang không có lý do nghiệp vụ có thể tăng chi phí, lỗi cấu hình và độ phức tạp. Ranh giới nên dựa trên tài sản, mức tin cậy và kịch bản tác động.

**“Đã PASS một lần là mãi mãi an toàn.”** Khi policy, deployment, quyền hoặc topology thay đổi, bằng chứng trước đó có thể không còn đại diện. Cần kiểm soát hồi quy và drift.

## 21. Bài tập thực hành: thiết kế kế hoạch kiểm chứng

Một nền tảng có ba workload `upload-api`, `document-parser`, `grade-service` và hai tenant `School-A`, `School-B`. Hiện tại:

- Parser dùng cùng service account với `grade-service`.
- Parser có thể truy cập DB điểm và object store của cả hai tenant.
- Queue chung chấp nhận message chứa `tenantId` do producer tự điền.
- `upload-api` kiểm tra quyền theo lớp nhưng `download-report` chỉ cần `jobId`.
- Parser có CPU quota nhưng mọi tenant chia sẻ một hàng đợi và worker pool không giới hạn số job.

**Yêu cầu:**

1. Viết ít nhất **năm boundary contract** dưới dạng “principal – action – resource – scope – điều kiện – kết quả”.
2. Đề xuất cách giới hạn IAM, mạng, dữ liệu và queue để giảm blast radius nếu parser bị chiếm.
3. Tạo **hai positive tests** và ít nhất **tám negative/fault tests**; mỗi test có dữ liệu kiểm chứng.
4. Chỉ ra các shared dependencies vẫn có thể làm lan truyền lỗi sau khi tách khoang.
5. Viết tiêu chí chấp nhận và mô tả rủi ro còn lại sau khi đạt các ca kiểm thử.

### Gợi ý lời giải

**Boundary contracts:** Parser chỉ đọc input đúng job; parser không sửa điểm; parser không đọc secret của grading; grading chỉ cập nhật job đã xác minh của tenant phù hợp; người dùng chỉ tải báo cáo còn quyền; CI staging không truy cập production.

**Controls:** workload identity riêng; DB role không có quyền sửa điểm cho parser; giới hạn bucket/prefix theo job và tenant; ingress/egress chỉ cho đường cần; consumer kiểm tra job từ nguồn tin cậy; URL tải qua API có phân quyền; quota per tenant, queue fairness và worker pool phù hợp.

**Positive tests:** parser đọc đúng tệp job hợp lệ; grading xử lý kết quả hợp lệ và cập nhật bản ghi trong tenant A.

**Negative/fault tests:** parser `UPDATE grades`; parser đọc secret admin; parser đọc object School-B; parser gọi API quản trị; message giả `tenantId=School-B`; replay message; người dùng School-B tải `jobId` của School-A; PDP timeout nhưng có job cũ; tenant A gửi quá nhiều job; bucket private lỗi không được chuyển public. Mỗi test nên ghi trạng thái DB/queue/object store trước và sau.

**Shared dependencies:** cơ sở dữ liệu vật lý, queue, mạng điều phối, hệ thống danh tính và secret manager vẫn có thể gây lỗi chung. **Residual risk:** một workload có thể lạm dụng quyền hợp lệ trong phạm vi job; sandbox/runtime có thể có điểm yếu và cấu hình production có thể lệch so với staging.

## 22. Checklist review ranh giới compartment

- [ ] Mỗi compartment có mục đích, tài sản, principal và ranh giới được mô tả rõ?
- [ ] Có bất biến dạng **được phép / bị cấm** và chủ sở hữu cho từng ranh giới?
- [ ] Có sơ đồ luồng dữ liệu, quyền điều khiển và các đường gián tiếp qua cache, queue, storage?
- [ ] Đã thử giả định một khoang bị chiếm và liệt kê đường lan truyền?
- [ ] Danh tính workload và quyền IAM **hiệu lực** được kiểm tra, kể cả kế thừa và khả năng assume role?
- [ ] Parser/worker không truy cập được secret, KMS key hoặc IAM của khoang khác?
- [ ] Ingress và egress được thử từ đúng workload với positive baseline?
- [ ] Chính sách mạng có hiệu lực trên runtime/CNI thực tế, không chỉ tồn tại trong YAML?
- [ ] DB, RLS/view, connection pool, tenant context và quyền sửa dữ liệu được kiểm chứng?
- [ ] Object storage, URL tải và cache không mở đường đọc ngoài phạm vi?
- [ ] Queue/message được kiểm tra nguồn, job, schema, tenant, trạng thái và replay?
- [ ] Runtime/container/sandbox không có mount, capability hoặc quyền host ngoài nhu cầu?
- [ ] CPU/RAM/quota/worker pool và shared dependencies được kiểm thử khi quá tải?
- [ ] Timeout, policy lỗi, storage lỗi và fallback không mở quyền?
- [ ] Negative test xác minh **không có side effect trái phép**, không chỉ HTTP status?
- [ ] Fixture có đối tượng hợp lệ của nhiều tenant và nhiều trạng thái?
- [ ] Kết quả PASS gắn với principal, phiên bản policy, build, môi trường và phạm vi thử?
- [ ] Có kiểm soát hồi quy, drift và trigger review khi thay đổi ranh giới?
- [ ] Đánh đổi, khoảng trống bằng chứng và residual risk được ghi nhận?

## 23. Điểm cần ghi nhớ

**Kiểm chứng ranh giới compartment** không phải kiểm tra sơ đồ có nhiều hộp hay deployment có nhiều container. Đó là chứng minh bằng bằng chứng rằng **một principal, tiến trình hoặc tenant không thể tự do truy cập, sửa đổi, điều khiển hoặc làm cạn tài nguyên của những miền ngoài nhiệm vụ**. Hãy xuất phát từ **boundary contract**, giả định một khoang đã bị chiếm, kiểm tra cả đường cho phép lẫn đường bị cấm ở **IAM, network, dữ liệu, storage, queue, runtime và vận hành**, rồi thử tiếp khi hệ thống gặp lỗi. Một ranh giới chỉ đáng tin trong phạm vi đã được kiểm chứng và phải được đánh giá lại khi quyền, topology hoặc luồng dữ liệu thay đổi. Mục tiêu sau cùng là **giảm blast radius một cách đo lường được**, không phải chỉ làm kiến trúc trông tách biệt hơn.
