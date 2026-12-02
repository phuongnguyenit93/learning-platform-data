# Object storage policy: Thiết kế và kiểm thử phân quyền an toàn cho kho đối tượng trên cloud

## 1. Object storage policy là gì?

Trong chương **Cloud và infrastructure** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **object storage policy** là tập quy tắc quyết định **chủ thể nào có thể thực hiện hành động nào trên bucket/container, object và những tài nguyên liên quan trong ngữ cảnh nào**. Những quy tắc này có thể nằm ở dịch vụ cloud (IAM, bucket policy, container access policy), ở ứng dụng (RBAC, ABAC, ACL cấp đối tượng), hoặc ở lớp cấp quyền truy cập tạm thời như signed URL/capability.

Một object store thường lưu tập tin dưới dạng **object key** trong **bucket/container**: ảnh, chứng từ, file export, báo cáo, bản sao lưu, log hoặc artifact triển khai. Không giống một ổ đĩa có hệ thống thư mục truyền thống, nhiều object store dùng **key/prefix** để mô phỏng thư mục; việc object có key bắt đầu bằng cùng prefix **không tự chứng minh** hai object có chung quyền truy cập.

Hãy xét một sản phẩm SaaS:

~~~text
Bucket: private-business-documents

tenants/tenant-a/reports/R17/original.pdf
tenants/tenant-a/reports/R17/export-2026.csv
tenants/tenant-a/invoices/I09/scan.png
tenants/tenant-b/reports/R18/original.pdf
system/audit/2026/11/events.jsonl
~~~

Alice đăng nhập tại tenant A và có quyền **report:read** trên R17, nhưng không có **report:export** và không được đọc báo cáo của tenant B. Nếu ứng dụng đưa thẳng đường dẫn object của R18 vào SDK cloud dùng credential toàn quyền, chỉ biết object key có thể đủ để tải dữ liệu tenant khác. Nếu cấp một signed URL cho R17 nhưng URL trỏ nhầm tới file export chứa nhiều phòng ban, kiểm tra RBAC ở API vẫn chưa bảo vệ đúng dữ liệu.

**Object storage policy cần giải quyết cả hai lớp:**

1. **Cloud/infrastructure authorization:** workload/service principal nào được gọi List/Get/Put/Delete trên bucket hoặc object path nào, với điều kiện mạng, encryption, key và tài khoản cloud nào.
2. **Application authorization:** người dùng cuối (subject) có quyền xem/sửa/tải/xuất object nghiệp vụ nào (resource) bằng hành động gì (action), trong tenant và context nào; dữ liệu, URL hay job thực tế có tuân theo scope và obligations đó không.

**Cấp quyền cloud cho service không đồng nghĩa cấp quyền nghiệp vụ cho user.** Ứng dụng có thể cần quyền kỹ thuật đọc nhiều object để vận hành, nhưng vẫn phải kiểm tra quyền của người đang yêu cầu trước khi sử dụng quyền kỹ thuật đó.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bucket/container, object key, object version, IAM identity policy, resource policy, ACL, network restriction và signed URL/capability.
2. Ánh xạ **subject–action–resource–context** thành quyền đọc, ghi, liệt kê, xóa, versioning và vận hành trong object storage.
3. Thiết kế **least privilege, default deny, tenant isolation và object-level authorization** ở cả application PEP lẫn cloud control plane.
4. Tránh public exposure, credential overprivilege, confused deputy, prefix collision, IDOR/BOLA, signed URL misuse và rò rỉ metadata.
5. Hiểu cách phối hợp bucket policy, IAM, KMS/encryption, workload identity, audit và lifecycle.
6. Viết mẫu policy, code backend, ma trận kiểm thử và quy trình rollout/rollback không tạo đường fail-open.

## 2. Thuật ngữ và phạm vi bảo vệ

| Khái niệm | Ý nghĩa | Cần nhớ về authorization |
| --- | --- | --- |
| **Bucket/container** | Không gian chứa object của nhà cung cấp cloud | Có quyền trên bucket chưa chắc có quyền trên mọi object |
| **Object key** | Tên định vị một object trong bucket | Key là **định danh lưu trữ**, không phải bằng chứng được phép |
| **Prefix** | Chuỗi đầu key, thường trông như thư mục | Phải có quy ước namespace an toàn; prefix không tự enforce tenant |
| **Object version** | Phiên bản nội dung/metadata của object | Một quyền Get/Delete có thể cần xét cả version ID và retention |
| **IAM identity policy** | Quyền gắn với user/role/workload principal | Cần giới hạn action/resource và trust của principal |
| **Resource policy** | Quyền hoặc deny gắn với bucket/access point/resource | Có thể cho cross-account hoặc đặt guardrail; semantics tùy cloud |
| **ACL** | Danh sách cấp quyền cho object/bucket hoặc ở nghiệp vụ | ACL cloud và ACL nghiệp vụ **không đồng nhất** |
| **Object metadata/tags** | Thuộc tính object, có thể dùng để phân loại | Không tin tag do bên không đủ thẩm quyền tự gắn |
| **Signed URL / SAS / capability** | Quyền tạm qua URL/token ký cho operation/resource | Ai sở hữu URL có thể dùng nó theo semantics token; TTL/revoke cần thiết kế |
| **KMS key** | Khóa mã hóa hoặc dịch vụ quản lý khóa | Có quyền đọc object chưa chắc có quyền giải mã |
| **PEP/PDP/PIP** | Nơi thi hành, quyết định và cung cấp thuộc tính | Có thể đặt ở app, cloud IAM, gateway hoặc object store |
| **Workload identity** | Danh tính của API/worker/job | Không tự đại diện quyền của người dùng cuối |

**Đừng nhầm authorization với encryption.** Mã hóa at rest/in transit bảo vệ dữ liệu theo các mục tiêu nhất định, nhưng một principal có quyền GetObject và giải mã vẫn có thể đọc dữ liệu trái phạm vi nghiệp vụ nếu app không kiểm tra quyền. Ngược lại, IAM deny có thể chặn hành động ngay cả khi object không mã hóa; hai lớp bảo vệ bổ sung cho nhau.

### Thao tác có thể ảnh hưởng tài nguyên khác object data

Quyền cần xem xét không chỉ gồm đọc/ghi file:

- Liệt kê bucket, prefix, object names và metadata có thể tiết lộ thông tin dù không đọc nội dung.
- Đọc một object version cũ có thể khôi phục dữ liệu đã bị thay đổi/ẩn ở version hiện hành.
- Xóa object, xóa version cụ thể hoặc đổi retention có thể phá huỷ dữ liệu/vết tích.
- Đổi policy, public access, encryption configuration, replication hoặc logging là quyền **quản trị hạ tầng**, không phải quyền upload file.
- Tạo signed URL hoặc cấp role rộng cho worker có thể làm người khác sử dụng quyền cloud của ứng dụng.
- Copy object, multipart upload và batch jobs có thể đi theo đường thực thi khác endpoint Get/Put bình thường.

## 3. Chủ thể – hành động – tài nguyên – ngữ cảnh trong object storage

Một yêu cầu authorization cần trả lời:

~~~text
subject:
  businessActor = alice
  workloadActor = report-api-role
  activeTenant = tenant-a
action:
  report:download-original
  -> cloud operation tương ứng: object read
resource:
  reportId=R17, objectRef từ metadata DB đáng tin
  bucket=private-business-documents
  key=tenants/tenant-a/reports/R17/original.pdf
context:
  session, device, classification, retention, policy version,
  download purpose, signed URL expiry và request origin
~~~

**Business action và cloud operation không ánh xạ một-một.** report:download-original có thể dẫn tới một GetObject; report:export có thể tạo job, đọc hàng dữ liệu khác, ghi object mới và phát URL tải. Khi chỉ kiểm tra cloud GetObject, hệ thống chưa biết người dùng có quyền **xuất** dữ liệu hay không.

### Ma trận quyền thường gặp

| Nhu cầu | Quyền ứng dụng | Thao tác cloud cần giới hạn | Kiểm tra thêm |
| --- | --- | --- | --- |
| Xem bản gốc | document:read | Get object cụ thể | Tenant, ACL, classification, version |
| Xem metadata | document:inspect | Head/metadata operation | Không lộ tên file/tags ngoài quyền |
| Liệt kê tài liệu | document:list | List bucket/prefix hoặc metadata DB query | Scoped listing/count/pagination |
| Tải lên | document:upload | Put object/capability ghi một key | Kích thước, loại file, malware scan, tenant |
| Thay thế file | document:replace | Put/version operation | Owner, trạng thái, ETag/version, audit |
| Xóa | document:delete | Delete object/version | Legal hold, retention, SoD, recovery |
| Tạo export | report:export | Job + Put artifact + optional signed URL | Row/field scope, step-up, audit |
| Sao chép | document:copy | Read source + write destination | Có quyền trên cả hai phía, không đổi tenant tùy ý |
| Share | document:share | Tạo grant/capability theo scope | ACL nghiệp vụ và TTL, không tự public bucket |
| Xem version cũ | document:read-history | Read specific version | Retention, classification và quyền lịch sử |
| Sửa bucket policy | storage-policy:manage | Cloud control-plane operations | Platform-level approval và guardrails |

**Lưu ý:** Tên quyền cloud thực tế khác nhau theo AWS, Google Cloud và Azure. Bảng này mô tả **mục tiêu authorization**, không phải danh sách API/permission chính xác cho mọi nhà cung cấp.

## 4. Sơ đồ kiến trúc và các trust boundaries

~~~mermaid
flowchart TD
    U[Browser / mobile / API client] --> A[App API: authentication]
    A --> E[Application PEP]
    E --> P[Application PDP: RBAC / ABAC / ACL]
    P --> M[(Trusted tenant / resource metadata)]
    P --> R[(Roles / relationship / policy versions)]
    E --> S{Permit + scope + obligations?}
    S -- No or unknown --> D[DENY / safe error]
    S -- Yes --> G[Object access broker / scoped service]
    G --> I[Cloud IAM + bucket/container policy]
    I --> O[(Private object storage)]
    G --> Q[Export job queue]
    Q --> W[Worker with own PEP]
    W --> I
    E --> L[Audit / transaction outbox]
    W --> L
~~~

Có nhiều nơi đánh giá quyền:

1. **Client → API:** URI, objectId, tenantId, MIME type, metadata và headers do client cung cấp **chưa đáng tin**. Xác thực caller trước khi xem đó là một yêu cầu nghiệp vụ hợp lệ.
2. **App PEP → app PDP:** Kiểm tra **subject, business action, resource object và context**; quyết định có thể chứa scope và obligations.
3. **App service → cloud storage:** Workload IAM role có quyền kỹ thuật, cần **giới hạn prefix/bucket/action** và không trao quyền rộng không cần thiết.
4. **Queue → worker:** Job có thể đến muộn hoặc bị sửa nếu thiếu provenance; worker phải enforce initiating actor/tenant/effective scope theo chính sách.
5. **Signed URL → object service:** Client có thể truy cập object **không qua API**; object store thường kiểm tra chữ ký/scope của capability, nên app phải cấp URL chính xác và không coi lần kiểm tra lúc phát hành là quyền vĩnh viễn.
6. **Audit → log store:** Nhật ký object access, IAM policy changes và nghiệp vụ phải đủ tương quan nhưng không được vô tình chứa URL ký hoặc dữ liệu khách hàng.

**Hai lớp kiểm soát bổ sung:** cloud IAM/bucket policy bảo vệ storage credential và giới hạn blast radius; application PDP/PEP bảo vệ từng user/tenant/object. Không được hy vọng một lớp thay thế hoàn toàn lớp còn lại.

### Confused deputy trong object storage

Một service được phép đọc cả bucket vì nhiệm vụ xử lý file có thể bị Alice lợi dụng để đọc object của Bob nếu endpoint chỉ nhận key từ request rồi gọi cloud SDK:

~~~text
User Alice -> GET /files?key=tenants/tenant-b/reports/R18/original.pdf
API service role -> GetObject(key)  // role cloud có quyền rộng
Object store -> bytes thành công
API -> trả bytes cho Alice
~~~

Cloud store chỉ biết **service role** có quyền, không biết Alice không có ACL trên R18. Đây là lỗi application authorization và trust boundary: **workload privilege bị dùng làm business privilege**.

## 5. Identity policy, resource policy và kết quả hiệu lực

Mỗi cloud có mô hình riêng, nhưng thường cần phối hợp:

**Identity policy:** Gắn permissions với principal (machine role, user, managed identity/service account). Ví dụ report API chỉ cần đọc object dưới prefix report đã được thiết kế, không cần sửa bucket policy.

**Resource policy:** Gắn permission hoặc deny với bucket/access point/container, có thể đặt guardrail, cho cross-account hoặc giới hạn đường truy cập. Sự tồn tại và khả năng biểu diễn của resource policy tùy sản phẩm.

**Organization guardrails:** Quy định cấp tổ chức/quản lý account/subscription/project, như public access restrictions, scope, permissions boundaries hoặc service control policies; chúng có thể giới hạn cả admin.

**Network conditions:** Private endpoint/VPC endpoint, storage firewall, allowed network origin. Điều kiện mạng **bổ trợ**, không thay thế identity và resource authorization.

**Encryption/key policy:** Một principal cần quyền đối với object và (trong một số kiểu mã hóa) cả quyền sử dụng khóa liên quan; không tự suy quyền giải mã từ quyền ứng dụng.

**Object ownership và ACL mode:** Một số nền tảng cho phép tắt hoặc thu hẹp ACL ở tầng storage. Nếu bật ACL song song với IAM, cần biết cả hai tương tác ra sao; không giả định cloud object ACL giống bảng ACL nghiệp vụ.

### Nguyên tắc quyết định

- **Default deny:** Không có quyền hợp lệ thì không truy cập.
- **Explicit deny / guardrail:** Với các hệ thống hỗ trợ, deny được áp dụng theo quy tắc hiệu lực của nhà cung cấp; không cho một allow tùy ý lật bảo vệ nền tảng.
- **Least privilege:** Phân quyền theo action, bucket/key, environment, identity và điều kiện thực tế.
- **Least authority for workloads:** Dù app bug, role cloud vẫn không nên có khả năng sửa policy, tắt log hoặc truy cập tất cả tenants.
- **Không đoán semantics giữa các cloud:** Một quyền tương đương GetObject tại nhà cung cấp này không nhất thiết có cùng tên, precedence hay interaction với ACL ở nhà cung cấp khác.

### Sai lầm “bucket private nên app luôn an toàn”

Bucket private có thể ngăn truy cập trực tiếp từ Internet, **nhưng API dùng role hợp lệ có thể trả bất kỳ object nào mà role đọc được**. Cần test BOLA/IDOR ở API, cấp quyền theo object nghiệp vụ, kiểm tra tenant, row/field scope và không nhận arbitrary key từ client.

## 6. Tenant isolation: Prefix chỉ là một lớp namespace

Tổ chức key theo tenant giúp quản lý và giới hạn IAM:

~~~text
tenants/{trustedTenantId}/documents/{documentId}/{opaqueObjectId}
~~~

Nhưng hai rủi ro cần phân biệt:

1. **Storage authorization:** Cloud role có được quyền Get/Put trên key thuộc prefix tenant A hay không?
2. **Application authorization:** User trong tenant A có được đọc/tải document ID cụ thể dưới prefix tenant A hay không?

Một policy cloud cho phép service role đọc **mọi object dưới tenants/tenant-a/** không có nghĩa Alice được đọc tất cả tài liệu của tenant A. Bob và Alice có thể cùng role nhưng ACL khác nhau.

### Tạo key ở server từ metadata tin cậy

Không nên cho client tự chọn full bucket/key:

~~~typescript
// KHÔNG AN TOÀN: client kiểm soát đường dẫn cloud storage.
async function downloadUnsafe(request: any) {
  const key = request.query.key;
  return objectStore.getObject("private-business-documents", key);
}
~~~

Thay vào đó, client gửi **logical document ID**; server tìm objectRef từ database đã giới hạn tenant và ACL:

~~~typescript
async function resolveAuthorizedObject(
  actor: Principal,
  documentId: string
) {
  const doc = await documents.findWithinTenant({
    tenantId: actor.activeTenantId,
    documentId
  });
  if (!doc) throw notFoundOrForbidden();

  const decision = await authz.evaluate({
    subject: actor,
    action: "document:download",
    resource: doc,
    context: trustedRequestContext()
  });
  if (decision.kind !== "PERMIT") throw notFoundOrForbidden();

  return {
    bucket: doc.storageBucket,
    key: doc.storageKey,
    versionId: doc.storageVersionId,
    obligations: decision.obligations
  };
}
~~~

Đây là **pseudocode**; bản triển khai cần xác minh objectRef/tenant namespace trong nguồn dữ liệu tin cậy và thực thi obligations trước khi tải hoặc cấp signed URL. Nếu metadata DB có sai mapping hoặc đã bị thay, phải có kiểm tra tính toàn vẹn, ownership và version phù hợp.

### Prefix collision và canonicalization

Các cách kiểm tra chuỗi dễ tạo bug:

~~~text
tenant prefix được phép: tenants/tenant-a
key ngoài ý định:       tenants/tenant-ab/documents/X
~~~

Nếu chỉ dùng startsWith("tenants/tenant-a"), key của tenant-ab cũng match. Nên dùng ranh giới phân đoạn và parser/canonical form rõ:

~~~text
tenants/tenant-a/   // có dấu / phân tách namespace
~~~

Tuy vậy, **prefix check trong app không thay cloud policy và tenant check ở database**. Key có thể chứa encoding, Unicode, dấu phân cách, dot segments và những chuỗi được SDK/API xử lý khác nhau. Không dùng các phép biến đổi path kiểu filesystem tùy ý rồi coi object key là một đường dẫn thực trên ổ đĩa. Nên sinh key từ các ID server kiểm soát, validate schema và lưu canonical key.

### Một bucket hay một bucket mỗi tenant?

| Mô hình | Ưu điểm | Rủi ro/trade-off |
| --- | --- | --- |
| Một bucket, nhiều tenant prefixes | Quản trị tập trung, đơn giản hạ tầng | Cần IAM namespace và app ACL rất chặt; blast radius lớn nếu role rộng |
| Bucket/container tách tenant | Ranh giới cấu hình, log, encryption và lifecycle dễ cô lập hơn | Tăng số resource, quota/config drift, chi phí vận hành |
| Bucket theo dữ liệu/tier + prefix tenant | Linh hoạt theo classification/region | Dễ phức tạp hóa policy mapping và key management |

Không có lựa chọn chung cho mọi sản phẩm. Quyết định phụ thuộc quy mô tenant, yêu cầu compliance, quota cloud, data residency, cấu hình logging, replication, per-tenant keys và khả năng automation/kiểm thử.

## 7. Object storage action matrix và nguyên tắc least privilege

Một permission set tối thiểu nên liệt kê **operations cụ thể**. Ví dụ với workload tên **report-download-api**:

| Operation | Có cần không? | Lý do |
| --- | --- | --- |
| Get object đã xác định | Có, cho object được cấp | Cần tải file |
| Head/metadata | Có thể | Kiểm tra size, content type, version |
| List bucket | Thường không | API resolve key từ metadata DB; list làm tăng lộ tên file |
| Put object | Không | Download-only workload không cần upload |
| Delete object/version | Không | Không được phá dữ liệu |
| Change bucket policy/ACL/public access | Không | Không được thay hạ tầng |
| List object versions | Không mặc định | Có thể lộ lịch sử |
| KMS decrypt | Chỉ khóa cần thiết nếu object dùng KMS | Giới hạn key và context theo khả năng |

Với **upload-service**, thường cần Put đúng prefix/scope, có thể cần multipart-related operations/abort và Head cho verify; không tự thêm Delete hoặc policy-management operations. Với **lifecycle/backup worker**, lại cần một quyền tập trung hơn, tách service identity và có audit riêng.

**Không dùng wildcard rộng chỉ để SDK “hoạt động cho chắc”.** Nếu deployment thất bại vì quyền thiếu, tìm operation thực sự bị từ chối qua log/audit, bổ sung có chủ đích và kiểm thử. SDK có thể gọi nhiều API phụ trợ, nhưng vẫn phải phân biệt cần thiết với quyền nguy hiểm.

## 8. AWS S3: Ví dụ IAM policy tách ListBucket và quyền trên object

Ví dụ dưới sử dụng cú pháp JSON dạng **AWS IAM identity policy** dành cho **một IAM role đã được gắn cố định với workload tenant A**. Đây là một mẫu phục vụ học tập để hiểu Resource/Action/Condition, **không phải cấu hình triển khai nguyên xi**. Tên bucket/role là giả định; quyền thực tế còn chịu ảnh hưởng từ bucket policy, permission boundaries, SCP, resource ownership, KMS và các kiểm soát khác.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOnlyTenantAPrefix",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::example-private-documents",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "tenants/tenant-a/",
            "tenants/tenant-a/*"
          ]
        }
      }
    },
    {
      "Sid": "ReadAndWriteOnlyTenantAObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::example-private-documents/tenants/tenant-a/*"
    }
  ]
}
~~~

### Cách đọc policy

1. **s3:ListBucket** áp lên **bucket ARN**, không phải object ARN. Điều kiện **s3:prefix** giới hạn giá trị prefix của yêu cầu list; nó **không** tự kiểm tra quyền đọc nội dung object.
2. **s3:GetObject** và **s3:PutObject** áp lên object ARN dưới **tenants/tenant-a/**, không phải toàn bộ bucket.
3. Role này không được cấp DeleteObject, PutBucketPolicy hay PutBucketPublicAccessBlock trong policy minh họa.
4. Một caller không cần ListBucket vẫn có thể được cấp GetObject cho key cụ thể; API biết object key từ metadata thường không cần quyền List.
5. Việc Put dưới prefix tenant A **không chứng minh object thuộc đúng tài liệu nghiệp vụ của Alice**, cũng không đảm bảo file an toàn về nội dung. Application PEP phải kiểm tra user action và target object.

**Giới hạn quan trọng:** Ví dụ chỉ an toàn khi IAM role này **không được dùng chung cho nhiều tenant mà không có cách ly bổ sung**. Nếu cùng một role cho mọi tenant, hardcode tenant-a không phải cách giải quyết multi-tenancy. Dùng các role/session được ràng buộc tenant đã xác minh hoặc một object broker kiểm soát namespace chặt chẽ; quyền role vẫn cần tối thiểu trong phạm vi hạ tầng. Với các điều kiện IAM dựa trên session tags, phải bảo vệ nơi **gắn tag** để tenant không tự yêu cầu tag của tenant khác.

### Một mẫu bucket guardrail: Từ chối yêu cầu không dùng TLS

Ví dụ **bucket policy** có một explicit Deny:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::example-private-documents",
        "arn:aws:s3:::example-private-documents/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
~~~

Guardrail này **không tự cho phép bất kỳ truy cập nào**; nó chỉ từ chối đường truyền không bảo mật theo điều kiện policy. Cần bảo đảm thiết lập storage/network/account tương ứng, thực thi policy theo đánh giá của cloud và kiểm thử. Không coi riêng điều kiện TLS là đủ cho confidentiality, tenant authorization hoặc mã hóa at rest.

### Cảnh báo với ARN/điều kiện

- Quyền liệt kê bucket và truy cập object có **resource scope khác nhau**; không áp s3:prefix lên GetObject rồi nghĩ đã giới hạn key.
- Việc người dùng có thể gọi GetObject cho key đoán được **không** có nghĩa họ cần ListBucket; chặn list không thay object authorization.
- Bucket policy và IAM policy không nhất thiết chỉ giao nhau theo mô hình “cả hai đều Allow”; AWS đánh giá hiệu lực tùy resource ownership, cùng tài khoản hay cross-account, session policy, boundaries và guardrails. **Deny rõ ràng và quy tắc đánh giá chi tiết của nền tảng** phải được xem đúng ngữ cảnh.
- Các điều kiện như encryption headers, object tags và network context chỉ được dùng trên action và trạng thái API mà nhà cung cấp hỗ trợ; không đưa điều kiện chung cho mọi action nếu điều đó làm sai semantics.
- Một policy JSON cú pháp hợp lệ vẫn có thể cấp quyền quá rộng; review phải phân tích **effective permissions**, không chỉ lint.

## 9. Ba hệ sinh thái cloud: Tư duy tương đương, semantics khác nhau

Khung khái niệm có thể áp dụng trên nhiều cloud, nhưng **không sao chép policy nguyên dạng**:

| Mục đích | AWS S3 | Google Cloud Storage | Azure Blob Storage |
| --- | --- | --- | --- |
| Workload identity | IAM role / temporary credentials | Service account / workload identity | Managed identity / Microsoft Entra identity |
| Quyền trên storage | IAM policies, bucket/access point policies, một số ACL modes | IAM roles/conditions, bucket-level policies, ACL nếu mô hình cho phép | Azure RBAC data actions, storage account/container controls, ACL trong một số mô hình Data Lake |
| Chặn public exposure | S3 Block Public Access và review bucket/access policy | Public access prevention, IAM/ACL controls theo cấu hình | Container public access controls và account restrictions |
| URL/capability tạm thời | Presigned URL/POST | Signed URL và cơ chế tương ứng | SAS và scoped permissions |
| Mã hóa/key | SSE, KMS keys/policies | Encryption và Cloud KMS theo cấu hình | Encryption và Key Vault theo cấu hình |
| Network boundary | VPC endpoint/policies hoặc network controls thích hợp | VPC Service Controls và network/private access patterns tùy kiến trúc | Private endpoints, storage firewall/network rules |
| Audit | CloudTrail và storage access telemetry theo cấu hình | Cloud Audit Logs và logging tương ứng | Azure Monitor/diagnostic logs tương ứng |

**Tên cột là ví dụ sản phẩm, không phải bảng ánh xạ quyền chính xác.** Đặc biệt, Azure Blob với hierarchical namespace/ADLS Gen2 có thêm filesystem-like ACL semantics; Google Cloud Storage có lựa chọn uniform bucket-level access ảnh hưởng việc dùng object ACL; AWS S3 có chế độ object ownership/ACL settings. Với từng dự án, phải kiểm tra tài liệu phiên bản hiện hành và **effective permissions** thật.

### Những điểm phải xác nhận trước triển khai đa cloud

1. Quyền điều khiển **control plane** và **data plane** có tách không?
2. List/read/write/delete/version operations cần permission nào?
3. Resource policy, identity policy, ACL, organization policies và network constraints phối hợp ra sao?
4. Token ký bị vô hiệu khi đổi credential/key/role theo điều kiện nào, và tối đa tồn tại bao lâu?
5. Logging các data access có được bật mặc định hay cần cấu hình thêm? Độ trễ và retention ra sao?
6. Encryption keys và quyền giải mã yêu cầu policy hoặc identities bổ sung nào?
7. Public access, anonymous access và cross-account sharing được kiểm tra/cấm ở tầng nào?

**Đừng giả định một quyền “read blob” ở cloud A tương đương hoàn toàn một quyền “read object” ở cloud B** về metadata, versions, tags, ACL hoặc việc phát hành signed URL.

## 10. Signed URL: Quyền truy cập tạm qua capability

Một **signed URL** hoặc token tương đương cho phép client gọi object store trực tiếp trong **phạm vi phương thức, tài nguyên, tham số ký và thời hạn** do cơ chế đó xác định. Nó giúp giảm tải proxy/API cho file lớn nhưng cũng tạo trust boundary mới.

~~~mermaid
sequenceDiagram
    participant U as User / browser
    participant API as Application PEP
    participant PDP as RBAC/ABAC/ACL authority
    participant DB as Trusted object metadata
    participant S as Cloud object storage
    participant A as Audit

    U->>API: Request download document R17
    API->>DB: Resolve R17 within verified tenant
    API->>PDP: Can user download this version?
    PDP-->>API: PERMIT + scope/obligations
    API->>API: Enforce obligations, bind exact object
    API->>A: Record signed-link issuance
    API-->>U: Short-lived signed GET URL
    U->>S: GET exact object via signed URL
    S-->>U: Bytes if signature/conditions valid
    S->>A: Storage access log, if configured
~~~

**Ai có URL có thể có khả năng sử dụng URL** theo các điều kiện cụ thể của nhà cung cấp. Không coi signed URL là session được xác thực người dùng ở thời điểm tải nếu không có cơ chế ràng buộc bổ sung. Vì vậy:

- URL nên có **thời hạn ngắn tương xứng độ nhạy**, method chỉ cần (GET hoặc PUT), bucket/object key/version cụ thể.
- Chỉ **phát hành** sau khi app đã kiểm tra tenant, ACL, action, classification và obligations.
- Không phát signed URL cho một **arbitrary key** do caller gửi.
- Tránh đặt signed URL vào log, analytics, referrer hoặc error payload không cần thiết; URL chứa thông tin xác thực tạm thời.
- Cấu hình response headers/content disposition để giảm rủi ro browser execution/download không mong muốn.
- Nếu cần one-time download, access theo actor hiện hành hoặc revoke ngay, **signed URL thông thường có thể không đáp ứng**; cần download broker hoặc cơ chế capability revocation/state riêng.
- Phân biệt **thời điểm cấp URL** với **thời điểm object store phục vụ byte**. Quyền user có thể bị thu hồi giữa hai thời điểm.

### Revoke một signed URL có đơn giản không?

Không thể tuyên bố “xóa grant trong app là URL lập tức vô hiệu”. URL có chữ ký được object store xác minh theo credential/key và điều kiện riêng; nếu app ACL thay đổi nhưng URL còn hiệu lực thì khả năng truy cập **có thể tiếp tục** cho đến expiry hoặc biện pháp vô hiệu hóa được nền tảng hỗ trợ.

Các lựa chọn cần đánh giá: TTL ngắn, URL qua broker có fresh authorization, vô hiệu hóa key/credential (ảnh hưởng URL khác), thay đổi object/key/version và policy có điều kiện; mỗi cách có tác động availability/consistency và không luôn vô hiệu tức thời mọi client.

### Signed GET và data scope

Một signed GET object cho **toàn file** không thể tự làm row-level filtering bên trong CSV/PDF. Nếu Alice chỉ được dữ liệu D1, API/worker phải **tạo một object đã lọc D1**, rồi phát URL cho đúng artifact. Không trỏ URL vào file nguồn chứa D1+D2 và kỳ vọng browser chỉ đọc D1.

## 11. Upload trực tiếp: Quyền ghi tạm, quarantine và phát hành

Kịch bản upload phổ biến:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant API as Upload API / PEP
    participant DB as Metadata DB
    participant S as Private object storage
    participant V as Validation / scanning worker

    U->>API: Request upload document for tenant A
    API->>API: Authorize document:upload + tenant/limits
    API->>DB: Create pending upload with opaque key
    API-->>U: Short-lived scoped upload capability
    U->>S: PUT/POST bytes to exact pending key
    U->>API: Complete upload with upload ID
    API->>S: Verify actual object metadata/version
    API->>V: Scan/validate bytes or enqueue trusted job
    V-->>API: Accepted or rejected
    API->>DB: Publish authorized object reference
~~~

### Những điều kiện phải kiểm tra

**Trước cấp upload capability:** principal đã xác thực, active tenant, quota, action, logical resource, quyền create/update, object key được server tạo, loại file và policy.

**Khi tạo capability:** method chính xác, key/quarantine prefix, expiry, các headers hoặc form conditions có thể ký; nếu nền tảng hỗ trợ ràng buộc content length, checksum hay content type, phải kiểm tra đúng API; **không coi Content-Type do client khai là bằng chứng nội dung an toàn**.

**Sau upload:** đối chiếu object thực tế với pending record, kích thước, checksum/ETag theo semantics provider, version/generation, malware scan, content sniffing, metadata và các ràng buộc nghiệp vụ. Không publish object cho user khác trước khi hoàn tất validation nếu policy yêu cầu.

**Đối với bản thay thế:** kiểm tra trạng thái tài liệu, ACL, expected object version hoặc ETag/conditional write để ngăn overwrites đồng thời. Một signed PUT còn hạn có thể được gọi lại hoặc ghi đè theo semantics nền tảng nếu không có bảo vệ riêng.

### Quarantine và không cho public file mới

Một prefix/bucket **pending** với role/permission tách biệt giúp không ai khác tải file mới chưa scan. Khi hợp lệ, dịch vụ tin cậy chuyển trạng thái metadata hoặc copy vào phạm vi publish được phép, kiểm tra quyền đích và audit. Không chỉ dựa vào việc client gửi “scanPassed=true”.

### Multipart upload và cleanup

Với file lớn, multipart/block upload có nhiều bước và tokens. Cần:

- Ràng buộc uploadId với actor, tenant, target key và pending record.
- Giới hạn size/part count/timeout và loại thao tác hoàn tất hoặc abort.
- Không cho caller hoàn tất multipart upload thuộc session/tenant khác.
- Có cleanup định kỳ cho unfinished uploads, không để chúng chiếm tài nguyên vô hạn.
- Validate object cuối cùng và scan sau complete, không coi từng part thành một file đã được phê duyệt.

**Lỗi thường gặp:** API kiểm tra document:upload khi xin URL, nhưng endpoint complete chấp nhận uploadId bất kỳ rồi gắn object từ tenant B vào tài liệu tenant A. Cần authorization ở **cả tạo, complete và publish**.

## 12. Download broker, CDN và nội dung nhạy cảm

Có ba chiến lược download:

| Chiến lược | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| API proxy stream | Có thể authorize mỗi request, kiểm tra obligations và log chi tiết | Tăng tải/bandwidth tại API |
| Short-lived signed object URL | Client tải trực tiếp, mở rộng tốt | Bearer capability tồn tại sau khi phát, revocation khó hơn |
| CDN signed URL/cookie | Tối ưu phân phối nội dung | Cache key/TTL, invalidation và authorization tại CDN phải đúng |

**CDN không tự hiểu RBAC/ABAC.** Nếu cache key không phân biệt tenant/user/scope khi phục vụ response tùy quyền, một object private có thể bị trả từ cache cho caller khác. Với nội dung nhạy cảm, phải xác định **nội dung được phép cache ở đâu, theo điều kiện nào và bao lâu**, và có negative tests cross-tenant.

### Content disposition, browser và dữ liệu phản hồi

Không để user upload HTML/SVG/script rồi phát trực tiếp từ domain có cookie ứng dụng mà không có policy an toàn. Cần cân nhắc:

- Tách miền phục vụ upload và miền ứng dụng, giới hạn cookies/credentials.
- Chính sách MIME sniffing, content disposition và header bảo vệ tương ứng.
- Không đặt signed URLs trong HTML công khai hay telemetry dễ chia sẻ.
- Cấu hình cache-control phù hợp dữ liệu nhạy cảm, tránh browser/CDN lưu ngoài mục đích.
- Với nội dung sinh từ user, kiểm tra malware/active content theo threat model.

### Download của export bất đồng bộ

Nếu export job đã tạo file chứa dữ liệu nhạy cảm, quyền **download export** là action riêng. Phải xem ai được tải, bao lâu, cần step-up không, phiên nào tạo file, scope có phù hợp, và sau revoke policy có cho phép giữ URL cũ không. Không suy ra “có quyền xem report hiện tại” ⇒ “được tải mọi export file từng được tạo”.

## 13. Object metadata và tags: Thuộc tính ABAC không tự đáng tin

Object tags/metadata có thể giúp biểu diễn classification, tenant, retention category hoặc scan status. Nhưng **độ tin cậy phụ thuộc ai có quyền ghi chúng và cơ chế validation**.

Ví dụ:

~~~text
Object X:
  tenant = tenant-a
  classification = restricted
  scanStatus = passed
~~~

Nếu upload client có thể ghi metadata **classification=public** hoặc **scanStatus=passed** để policy cho phép GetObject, đó là một đường **ABAC spoofing**. Cần phân tách:

- **User-controlled metadata:** filename, description, content type do client khai; dùng cho trải nghiệm, validate trước sử dụng.
- **Security-critical attributes:** tenant ownership, classification, scan decision, retention state, ACL revision; do trusted service/authority sở hữu.
- **Derived attributes:** checksum, version ID, virus scanning result, file type dựa trên việc kiểm tra bytes; lưu cùng provenance/time.

### Không sử dụng tag đơn độc làm tenant authority

Key/prefix và tag tenant có thể bị lệch hoặc chỉnh sửa. Metadata DB đáng tin cần ánh xạ logical object → bucket/key/version/tenant/classification; khi có policy dựa trên storage tags, phải có quyền **tag mutation** tách biệt và kiểm thử cụ thể.

### Versioning thay đổi thuộc tính nào?

Nội dung/metadata của các versions có thể khác nhau. Nếu policy chỉ kiểm tra **classification của version hiện hành** rồi cấp signed URL cho **version cũ**, có thể rò bản restricted mà hiện tại đã bị thay bằng bản public (hoặc ngược lại). Cần policy về quyền đọc lịch sử, version-specific metadata và object retention rõ ràng.

## 14. KMS, encryption và quyền giải mã: Bảo vệ bổ sung, không thay authorization

Một ứng dụng có thể dùng encryption ở nhiều lớp:

- **Transport encryption:** TLS khi client, API, SDK, object store, CDN hoặc worker trao đổi dữ liệu.
- **Server-side encryption:** Dữ liệu được object store mã hóa khi lưu; nhà cung cấp hoặc key management system quản lý khóa tùy cấu hình.
- **Customer-managed keys:** Tổ chức chủ động quản lý key, quyền sử dụng key và vòng đời rotation.
- **Client-side encryption:** Ứng dụng/khách hàng mã hóa trước khi upload; việc quản lý khóa và giải mã chuyển thêm về phía client hoặc service ứng dụng.

### Quyền GetObject không tự tương đương quyền Decrypt

Với một số cấu hình dùng customer-managed KMS key, principal cần vừa được phép đọc object **vừa** có quyền sử dụng khóa giải mã trong ngữ cảnh phù hợp. Nếu quyền decrypt quá rộng, một service có thể đọc dữ liệu ở nhiều bucket/key khác nhau **khi cũng có data access**; nếu quyền quá hẹp, API có thể lỗi availability dù object policy hợp lệ.

**Không dùng KMS như một phép thay thế ACL nghiệp vụ:** một user có quyền sử dụng key không nhất thiết có quyền đọc report R17. Cloud permission, object permission, KMS key authorization và application RBAC/ABAC cần được phối hợp đúng.

### Kiểm soát phù hợp

| Kiểm soát | Lợi ích | Điều cần xác minh |
| --- | --- | --- |
| Enforce TLS | Bảo vệ dữ liệu trên đường truyền | Không có đường HTTP không mong muốn |
| At-rest encryption | Bảo vệ khi lưu theo threat model | Chính sách encryption được áp dụng cho object mới và cũ |
| KMS key scope | Giới hạn principal và key được dùng | Không dùng key grant rộng cho mọi workload |
| Encryption context/conditions | Có thể giới hạn theo đối tượng/ngữ cảnh trong API hỗ trợ | Context có thực sự ràng buộc object/tenant và được provider enforce? |
| Key rotation | Giảm rủi ro vòng đời khóa | Không làm mất khả năng đọc dữ liệu hợp lệ hoặc vô hiệu backups |
| Key access logging | Hỗ trợ điều tra thao tác decrypt | Audit không lộ key material hoặc dữ liệu |

**Cảnh báo về điều kiện encryption header:** Một policy từ chối PutObject khi không có một header mã hóa cụ thể có thể chặn cả request dùng **bucket default encryption** hợp lệ, nếu điều kiện được viết sai. Hãy kiểm thử với đúng endpoint, upload method, SDK và cấu hình bucket thay vì sao chép điều kiện mẫu mà không hiểu.

### Tách khóa theo tenant?

Per-tenant keys có thể giúp cô lập quyền, đáp ứng yêu cầu hợp đồng hoặc hỗ trợ quy trình riêng, nhưng tăng số key, chi phí quản trị, độ trễ KMS, rủi ro rotation/revocation và complexity. **Key separation không tự giải quyết cross-tenant BOLA** nếu ứng dụng phát URL hoặc giải mã thay người dùng không có quyền.

## 15. Versioning, object deletion, retention và pháp lý

**Object storage policy phải xử lý vòng đời object**, không chỉ đọc/ghi phiên bản hiện tại.

### Versioning

Khi versioning bật, hành động xóa key có thể tạo **delete marker** hoặc cần thao tác riêng để xóa một version cụ thể, tùy nền tảng. Người không có quyền xóa lịch sử vẫn có thể gặp đường quản trị đặc biệt liên quan restore/version listing.

Các câu hỏi cần trả lời:

- Ai được đọc **version cũ** của object?
- Ai được tạo version mới hoặc thay đổi metadata/classification?
- Có cho phép tải version bị thay thế do lỗi/xóa nhầm không?
- Nếu một document bị revoke trong ứng dụng, các version cũ có bị chặn ở download broker?
- Lifecycle policy có tự xóa versions theo retention và quy định dữ liệu không?

**Không suy ra quyền đọc lịch sử từ quyền đọc hiện hành.** Một bản trước có thể chứa PII/secret đã được loại khỏi bản mới.

### Retention, legal hold và immutable storage

Một số nhà cung cấp hỗ trợ mô hình retention/object lock/WORM. Những cơ chế đó có thể chặn sửa/xóa trong khoảng thời gian hoặc dưới chế độ pháp lý cụ thể, nhưng **không tự quyết định ai được đọc object**.

| Nhu cầu | Kiểm soát |
| --- | --- |
| Ngăn xóa nhầm | Versioning, hạn chế Delete, recovery workflow |
| Bảo toàn chứng cứ | Retention/hold theo chính sách, audit |
| Xóa theo quy định | Lifecycle và quy trình xóa được ủy quyền, xét phiên bản/replica/backups |
| Phục hồi sau ransomware | Immutable backup/object retention, IAM tách biệt |
| Không lộ dữ liệu cũ | Kiểm tra GetVersion, signed URL version, app ACL |

**Cẩn thận với quyền bypass retention hoặc thay policy retention:** đó là quyền hạ tầng rủi ro cao cần review/SoD; không gộp với quyền document:delete thông thường.

### Xóa theo yêu cầu người dùng

Một lệnh document:delete có thể cần thực hiện:

1. Kiểm tra tenant, owner/ACL, trạng thái workflow, retention và legal hold.
2. Tạo deletion intent/idempotency key và audit.
3. Cập nhật trạng thái nghiệp vụ để từ chối tải sau delete.
4. Xử lý xóa object hoặc markers/versions/replicas theo chính sách dữ liệu và provider semantics.
5. Đối chiếu outcome bất đồng bộ và báo cáo nếu không thể xóa do hold/retention.

**Đừng trả “đã xóa hoàn toàn” chỉ vì metadata row biến mất** khi object versions, backups, replication hoặc signed URLs còn tồn tại.

## 16. Public access và cấu hình chia sẻ

Public exposure là một trong những rủi ro lớn nhất của object storage. Một object/bucket có thể bị mở thông qua IAM/resource policy, ACL, anonymous container setting, một CDN origin, signed capability quá rộng hoặc một ứng dụng proxy không kiểm tra quyền.

### Ba trạng thái cần phân biệt

1. **Private object:** chỉ principal/capability có quyền mới truy cập.
2. **Intentionally public object:** tài sản được duyệt để public, như ảnh marketing; có policy riêng, kiểm duyệt và vùng lưu trữ tách biệt.
3. **Accidentally public object:** dữ liệu riêng bị cấp public access do bug/config drift.

**Public-read không phải thay thế document:share.** Nếu Alice muốn chia sẻ một tài liệu cho Bob, nên tạo một grant cụ thể trong ứng dụng hoặc capability đúng scope và hạn, không đổi cả bucket sang public.

### Defense in depth

- Sử dụng account/project/storage-level **public access prevention** theo khả năng của cloud.
- Thiết kế bucket chứa dữ liệu nhạy cảm **mặc định private**, không kích hoạt anonymous ACL hoặc public container level.
- Không cho upload user có quyền sửa bucket policy, ACL public hoặc các settings hạ tầng.
- Dùng **separate public asset storage** nếu sản phẩm thực sự cần công khai; không trộn public marketing assets vào cùng phạm vi với customer documents nếu tránh được.
- Có policy-as-code/IaC review, scanner phát hiện public exposure, config change alerts và periodic effective-access checks.
- Có bài test **anonymous access** đối với cả object URL, CDN URL, list endpoint và các object mẫu; không chỉ nhìn một cờ “public=false”.

### Không suy ra private vì bucket policy không có Allow "*"

Một storage resource có thể còn chịu tác động bởi identity policies, ACL, access points, account settings, token tạm hoặc CDN. Kiểm tra **effective exposure** bằng công cụ nhà cung cấp và phép thử thực tế trong môi trường kiểm soát.

## 17. Network boundary, private endpoint và shared credentials

Network control có thể hạn chế việc truy cập storage từ những nơi được phép, nhưng **địa chỉ mạng không phải danh tính người dùng**.

Ví dụ một workload truy cập storage qua private endpoint. Điều đó làm giảm bề mặt công khai, nhưng nếu workload bị khai thác để gọi GetObject trên key tùy ý, private network **không chặn được BOLA ở tầng ứng dụng**.

### Các lớp cần phối hợp

| Lớp | Bảo vệ | Không thay thế được |
| --- | --- | --- |
| Identity/workload IAM | Principal nào được dùng API storage | Quyền của end user trên object nghiệp vụ |
| Bucket/resource policy | Action/resource và điều kiện được chấp nhận | Business role/ACL nếu service proxy |
| Network firewall/private endpoint | Đường truy cập từ mạng/vùng nào | Authorization theo subject và object |
| Encryption/KMS | Bảo vệ và quyền key ở tầng crypto | Application scope/tenant check |
| Application PEP | User action, tenant, ACL và obligations | Hạn chế blast radius của cloud IAM nếu role bị lộ |

### Đừng áp network Deny mà chưa mô hình hóa đường đi

Một điều kiện chỉ cho phép request đến từ VPC endpoint có thể vô tình **chặn direct signed URL download từ trình duyệt Internet**, một số service-to-service calls hoặc workloads không đi qua endpoint đó. Nếu sản phẩm muốn signed URL trực tiếp, phải thiết kế đường truy cập nhất quán hoặc dùng proxy/CDN được cấp phép. Không tắt điều kiện mạng tùy tiện chỉ để chức năng hoạt động; phải review threat model.

### Workload credentials

Nên ưu tiên **temporary credentials / managed workload identity** thay vì access key lâu dài đặt trong source, image hoặc config. Credential phải được cấp đúng workload/environment và có quyền tối thiểu. Rotation và secret detection giảm rủi ro, nhưng **một workload role rộng vẫn rất nguy hiểm khi service bị xâm nhập**.

**Cross-account delegation:** Khi một hệ thống ủy quyền cho service thuộc account/organization khác, cần xác minh trust policy, principal, resource scope và điều kiện chống confused deputy (ví dụ external identifier hoặc source binding phù hợp theo mô hình của nền tảng). Một identifier chống nhầm lẫn **không thay thế** role assumption authorization và không nên coi là secret chung bảo vệ mọi quyền.

## 18. Backend mẫu: Phát signed download URL sau authorization

Ví dụ TypeScript sau dùng **interface giả định**, không yêu cầu SDK cụ thể. Nó tập trung vào những invariant phải đúng trước khi trả capability ra client.

~~~typescript
type Principal = {
  id: string;
  activeTenantId: string;
  sessionId: string;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  status: "active" | "deleted" | "quarantined";
  storageBucket: string;
  storageKey: string;
  storageVersionId: string | null;
  aclRevision: string;
  dataRevision: string;
};

type PermissionDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      expiresAtEpochMs: number;
      obligations: readonly string[];
      permittedObjectVersion: string | null;
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function createDocumentDownloadUrl(
  actor: Principal,
  logicalDocumentId: string
) {
  // Chỉ cho phép định danh nghiệp vụ, không nhận full storage key.
  const document = await documentRepository.findVisibleCandidate({
    tenantId: actor.activeTenantId,
    documentId: logicalDocumentId
  });
  if (!document || document.status !== "active") {
    throw notFoundOrForbidden();
  }

  const decision: PermissionDecision = await authorization.evaluate({
    subject: actor,
    action: "document:download",
    resource: document,
    context: trustedRequestContext(actor)
  });
  if (decision.kind !== "PERMIT") {
    throw mapDecisionToSafePublicError(decision);
  }

  await obligations.assertSatisfiedForCurrentRequest({
    actor,
    document,
    obligations: decision.obligations
  });

  // Chặn mapping bị sửa thành object của tenant khác.
  await objectReferenceAuthority.assertVerified({
    tenantId: actor.activeTenantId,
    documentId: document.id,
    bucket: document.storageBucket,
    key: document.storageKey,
    versionId: document.storageVersionId,
    dataRevision: document.dataRevision
  });

  if (decision.permittedObjectVersion !== document.storageVersionId) {
    throw notFoundOrForbidden();
  }

  const now = trustedClock.epochMilliseconds();
  const linkExpiryMs = Math.min(
    now + 60_000,
    decision.expiresAtEpochMs
  );
  if (linkExpiryMs <= now) throw notFoundOrForbidden();

  // Signer role chỉ được quyền GET cho nhóm object đã được cấp.
  const signed = await objectSigner.createReadCapability({
    bucket: document.storageBucket,
    key: document.storageKey,
    versionId: document.storageVersionId,
    expiresAtEpochMs: linkExpiryMs,
    responseDisposition: "attachment"
  });

  // Phải có chính sách durability cho event cấp capability.
  await audit.recordSignedLinkIssued({
    actorId: actor.id,
    tenantId: actor.activeTenantId,
    documentId: document.id,
    policyVersion: decision.policyVersion,
    expiresAtEpochMs: linkExpiryMs
    // Không ghi signed.url vào audit.
  });

  return {
    url: signed.url,
    expiresAtEpochMs: linkExpiryMs
  };
}
~~~

### Điều ví dụ bảo vệ

- Client không chọn tùy ý bucket/key/version.
- Tài nguyên được resolve trong tenant tin cậy và theo trạng thái nghiệp vụ.
- App kiểm tra **document:download** chứ không nhầm với document:view.
- PERMIT được ràng buộc version và obligations cho request hiện tại.
- URL giới hạn thời gian và đúng object/version.
- Audit việc **cấp quyền tạm** mà không ghi bearer URL.

### Điều còn phải thiết kế riêng

1. **Race giữa authorization và phát URL:** ACL, resource mapping hoặc classification có thể đổi trước khi signed URL được phát. High-risk design có thể yêu cầu version CAS hoặc fresh recheck; chỉ so sánh string version trong bộ nhớ chưa đủ.
2. **Signed URL sau khi revoke:** URL đã phát có thể còn dùng được đến expiry. Đừng hứa immediate revoke nếu kiến trúc không hỗ trợ.
3. **Credential validity:** Thời hạn URL không thể vượt hiệu lực của credentials/ký theo semantics cloud; cần kiểm tra signer role và các policy liên quan.
4. **Audit durability:** Nếu việc ghi audit là nghĩa vụ bắt buộc, quy trình phải bảo đảm ghi thành công trước khi trả URL hoặc dùng durable outbox tương đương. Nếu audit fail sau khi signer tạo URL nhưng chưa trả, phải chắc chắn URL không bị lộ qua log.
5. **Data scope bên trong file:** Signed GET không lọc hàng/cột; nếu cần D1-only, phải ký đúng artifact đã lọc.
6. **Error privacy:** Không cho caller biết object của tenant khác tồn tại qua thông báo khác biệt, metadata hoặc timing dễ quan sát nếu policy che sự tồn tại.
7. **Object consistency:** Object generation/version phải tương ứng metadata và policy; không ký version cũ chứa dữ liệu đã bị hạn chế.
8. **Signer trust:** API không nên có quyền cloud quản trị như sửa bucket policy; SDK signer chỉ dùng identity phù hợp.

## 19. Upload service mẫu: Từ pending record tới object được phép đọc

Mẫu thiết kế chia trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_UPLOAD: Check document:upload, reserve key
    PENDING_UPLOAD --> UPLOADED: Exact object received
    UPLOADED --> VERIFYING: Server checks object + metadata
    VERIFYING --> QUARANTINED: Not yet safe / needs review
    VERIFYING --> REJECTED: Invalid / unsafe
    VERIFYING --> PUBLISHED: Valid, metadata commit + ACL check
    QUARANTINED --> PUBLISHED: Trusted scan and authorization pass
    QUARANTINED --> REJECTED: Scan fails
    PENDING_UPLOAD --> EXPIRED: Unfinished upload TTL
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

### Tập trường cho pending upload

~~~json
{
  "uploadId": "up-42",
  "initiatingActorId": "alice",
  "tenantId": "tenant-a",
  "documentId": "R17-attachment-3",
  "targetAction": "document:upload",
  "storageBucket": "example-private-documents",
  "storageKey": "pending/tenant-a/up-42/data",
  "expectedContentLengthMax": 10485760,
  "expectedSha256": "illustrative-digest",
  "expiresAt": "2026-11-28T10:15:00Z",
  "status": "PENDING_UPLOAD"
}
~~~

**Cần kiểm tra tính nhất quán trước khi publish:**

- Upload completion gọi với **actor/tenant/uploadId** đã được cấp phép; không chỉ dựa vào một uploadId đoán được.
- Object thực tế nằm đúng bucket/key, kích thước và checksum theo hợp đồng. Không dựa thuần vào ETag như MD5 trong mọi mô hình multipart/encryption.
- Metadata security-critical (tenant, classification, scan status) do service tin cậy ghi.
- Nếu phiên ACL/policy thay đổi khi upload đang diễn ra, policy về quyền **hoàn tất/publish** phải được đánh giá lại.
- Việc publish metadata và thay đổi object storage có thể không nằm trong một transaction; dùng **state machine, idempotency và reconciliation**.
- Pending artifacts không được phát signed GET rộng hay qua CDN public trước khi được xác minh.

### Các thao tác quan trọng không nên có trong client capability

Client upload không cần quyền sửa bucket policy, tắt Block Public Access, xóa log, liệt kê tất cả objects hoặc đổi KMS key của tenant khác. Direct upload capability chỉ nên cấp **một phương thức ghi cho key/prefix/quy tắc cụ thể**.

## 20. Export và background worker: Scope theo người yêu cầu

Một hệ thống phân quyền object storage thường có hai loại actor cùng xuất hiện:

- **Initiating actor:** Người yêu cầu export và có business permission trong tenant.
- **Workload actor:** Worker có quyền cloud Put/Get để tạo file.

Nếu worker dùng toàn quyền đọc database và ghi object, nhưng quên effectiveScope do PDP trả, một export hợp lệ cho D1 có thể chứa D1+D2. Quyền cloud ghi file không quyết định được **nội dung dữ liệu bên trong file**.

### Job envelope nên chứa

~~~json
{
  "operationId": "export-41",
  "initiatingActorId": "carol",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceId": "R17",
  "authorizedScopeRef": "scope-D1-v12",
  "policyRevision": "report-policy-v12",
  "grantOrApprovalRef": "approval-18",
  "requestedAt": "2026-11-28T10:00:00Z",
  "jobVersion": 1
}
~~~

**Không tin các trường job chỉ vì chúng nằm trong queue nội bộ.** Producer phải được xác thực, message integrity/provenance phải được bảo vệ; worker tự xác minh target, tenant, actor, policy/revocation semantics và authorized scope.

### Luồng an toàn

1. API kiểm tra report:export, tenant, ACL, ABAC classification, scope D1 và step-up/approval.
2. Tạo export job có operationId và authorized scope được ghi từ nguồn tin cậy.
3. Worker xác thực workload identity, job provenance và quyền của initiating actor tại lúc chạy nếu policy yêu cầu.
4. Query database **chỉ D1 và các trường cho phép**, không lấy D2 rồi hi vọng ẩn sau.
5. Ghi file vào private export prefix với object ID riêng/khó đoán; có retention/expiry và metadata.
6. Chỉ đúng người hoặc scoped delegate được cấp capability tải file; download action được kiểm tra riêng.
7. Ghi audit cho job CREATED, STARTED, COMPLETED/FAILED và DOWNLOAD_GRANTED/ACCESSED theo công cụ hỗ trợ.

### Người dùng bị thu hồi quyền sau khi tạo job

Cần policy rõ: có reauthorize khi worker thực thi và khi tải file không, hay job đã được cấp quyền đúng thời điểm tạo được phép tiếp tục theo semantics nhất định? Với dữ liệu nhạy cảm, fresh check thường cần được xem xét. **Không để service account quyền rộng mặc định vượt qua grant đã hết hạn**.

## 21. Threat modeling: Những đường vượt quyền trên object storage

Threat model nên xem object storage là **nơi lưu tài sản**, còn ứng dụng/cloud IAM là các điểm quyết định quyền có thể sai lệch. Không chỉ hỏi “bucket có public không?”; hãy hỏi **ai có thể khiến bytes được đọc, ghi, xóa, công bố hoặc truyền ra ngoài**.

### Attack tree khái niệm

~~~text
Mục tiêu: Đọc object/report của tenant khác
  OR
  - Tải object qua API nhận full storage key không kiểm tra ACL
  - Lấy signed URL không gắn đúng document ID và tenant
  - Dùng signed URL rò rỉ còn hiệu lực
  - Truy cập CDN/public endpoint cấu hình sai
  - Gọi list/search trả key hoặc metadata ngoài tenant
  - Lợi dụng service account/worker có GetObject rộng
  - Truy cập object version cũ không qua quyền lịch sử
  - Làm metadata/tag classification bị hạ cấp trái phép
~~~

### Risk register mẫu

| ID | Entry point / asset | Threat | Tác động | Biện pháp và bằng chứng |
| --- | --- | --- | --- | --- |
| OST-01 | GET file API | **BOLA/IDOR** do nhận key trực tiếp | Cross-user/cross-tenant leak | Logical ID → trusted metadata, ACL; negative API tests |
| OST-02 | IAM service role | GetObject trên mọi buckets | Blast radius nếu service compromise | Least privilege, separate identities, cloud effective-access tests |
| OST-03 | Bucket/container | Public ACL/policy do drift | Anonymous download | Public access prevention, IaC scanning, anonymous probe |
| OST-04 | Signed GET | TTL dài/capability lộ | Tải sau revoke hoặc chia sẻ ngoài ý định | Short TTL, broker cho high-risk, access logging |
| OST-05 | Signed PUT | Ghi đè key của user khác | Integrity/ownership loss | Server-generated pending key, version/conditional write |
| OST-06 | Upload completion | Nhận uploadId của tenant khác | Object reassignment | Owner/tenant binding, state machine, integration tests |
| OST-07 | Object tags | Client tự gắn classification=public | ABAC bypass | Trusted attribute writer, tag mutation permissions |
| OST-08 | Export worker | Workload đọc D1+D2 thay vì D1 | Data scope leak | Reauthorize, query filter, artifact content tests |
| OST-09 | KMS | Key grant quá rộng / mất key access | Leak nếu có data permission; outage | Key scope, key policy, access audit/drills |
| OST-10 | Object version | Version cũ vẫn tải được | Lộ dữ liệu đã thay | Explicit history policy, version tests |
| OST-11 | Delete/retention | DeleteObjectVersion hoặc override retention | Data loss/tampering | SoD, retention/hold, immutable evidence, negative tests |
| OST-12 | CDN cache | Cache key bỏ tenant/actor/scope | Shared response giữa users | CDN private policy, scope-aware keys, cache isolation tests |
| OST-13 | Storage logs | Signed URL/secret bị ghi vào log | Reuse credential | Redaction, scoped audit, access controls |
| OST-14 | Direct cloud upload | Dữ liệu không scan được public | Malware/active content exposure | Quarantine, verify, promote atomically by policy |
| OST-15 | Policy change | IAM/bucket policy nới quyền | Privilege escalation/public exposure | Immutable revision, review, policy analysis, controlled deployment |
| OST-16 | Revocation/cache | ACL đổi nhưng cached Permit còn | Stale read/export | Versioning/invalidation, SLA/race regression |

**Đánh giá rủi ro:** Tùy impact, exposure, số tenant ảnh hưởng, khả năng khai thác, thời gian phát hiện, khả năng thu hồi bytes đã bị tải, và controls hiện có. Một signed URL bị lộ có thể đã cho phép download không thể “thu hồi dữ liệu đã tải” bằng cách đổi ACL.

### Những invariant không được phá

**Tenant isolation:** Principal tenant B không thể nhận bytes, listing, counts hoặc metadata riêng của A nếu không có scoped platform grant được ủy quyền.

**Object authorization:** Cùng role Reader không đồng nghĩa có ACL trên cùng tài liệu.

**Action separation:** Read không tự cho phép upload, overwrite, delete, share, export, version restore hay sửa policy.

**Default deny/fail closed:** Policy/ACL/KMS authority lỗi không tạo quyền rộng, timeout không tự dùng signed URL cũ.

**Scope and obligations:** Report PERMIT chỉ D1 không được xuất ra CSV chứa D2; step-up và audit bắt buộc phải được thực thi.

**Revocation:** Quyền đã thu hồi mất hiệu lực theo SLA được định nghĩa; signed capability có expiry/revoke semantics minh bạch.

## 22. Audit, tracing và khả năng phát hiện object access bất thường

Một quyết định cloud IAM “đã cho phép GetObject” không tự nói **người dùng nghiệp vụ nào** yêu cầu file. Ngược lại, app log “Alice được phép” không chứng minh storage thật sự đã trả bytes hoặc file đã được tạo. Muốn điều tra cần **nối nhiều loại evidence**.

### Sự kiện nên tương quan

~~~text
DOCUMENT_DOWNLOAD_AUTHORIZED
  -> SIGNED_URL_ISSUED
  -> OBJECT_READ_ATTEMPTED / STORAGE_ACCESS_LOG
  -> DOWNLOAD_OUTCOME (nếu có broker/telemetry phù hợp)

REPORT_EXPORT_AUTHORIZED
  -> EXPORT_JOB_CREATED
  -> EXPORT_JOB_EXECUTED
  -> EXPORT_ARTIFACT_CREATED
  -> EXPORT_DOWNLOAD_AUTHORIZED
  -> OBJECT_READ

DOCUMENT_DELETION_AUTHORIZED
  -> DELETE_OPERATION_SUBMITTED
  -> OBJECT_VERSION/MARKER OUTCOME
  -> METADATA_STATE_RECONCILED
~~~

### Event app minh họa

~~~json
{
  "eventType": "OBJECT_DOWNLOAD_LINK_ISSUED",
  "eventId": "evt-obj-900",
  "requestId": "req-17",
  "businessActorId": "alice",
  "workloadIdentity": "report-download-api",
  "tenantId": "tenant-a",
  "action": "document:download",
  "documentId": "R17",
  "objectVersionRef": "version-ref-41",
  "policyVersion": "authz-v12",
  "decision": "PERMIT",
  "capabilityRef": "link-31",
  "capabilityExpiry": "2026-11-28T11:01:00Z",
  "outcome": "LINK_ISSUED"
}
~~~

**Không ghi nguyên signed URL**, raw cloud credentials, session tokens hoặc report contents. capabilityRef nên là ID/nội dung đã được băm theo schema phù hợp để tương quan, không đủ thông tin để dùng lại URL.

### Data-plane và control-plane logging

Các event cần quan sát:

- Object Get/Put/Delete, kể cả version-specific operations theo sản phẩm.
- Bucket policy/ACL/public access setting changes.
- Tạo/giả định service role, thay permissions, cross-account grants.
- KMS decrypt/key usage đối với dữ liệu nhạy cảm nếu có.
- Signed URL issuance trong ứng dụng và direct access telemetry khả dụng.
- Thay object tags, retention, replication/lifecycle và storage configuration.
- Deny, policy failure, impossible tenant/resource mapping, unusual download volume.

**Không mặc định nhà cung cấp đã bật đầy đủ data access logs.** Ví dụ các cơ chế audit có thể cần cấu hình chi tiết per bucket/project/account, có độ trễ và chi phí. Cần xác minh rằng event thực sự xuất hiện cho hành động mẫu, và biết các trường mà log không thể cung cấp (như actor nghiệp vụ đằng sau một signed URL).

### Những bất thường đáng giám sát

| Tín hiệu | Có thể liên quan |
| --- | --- |
| Bucket trở thành public hoặc ACL public được thêm | Policy drift hoặc compromise |
| Download spike sau khi phát signed URL hàng loạt | Exfiltration/automation |
| Object reads ngoài tenant metadata mapping | Bypass hoặc lỗi namespace |
| Cloud role list toàn bucket bất thường | Overprivilege hoặc credential misuse |
| Dùng KMS key ít gặp, ngoài workload bình thường | Role/key abuse |
| Upload hoàn tất nhưng không có scan/metadata record | Publish bypass |
| File export lớn hơn scope đã duyệt | Worker filter sai |
| Version cũ được tải bất thường | Bypass quyền lịch sử |
| Object deletion xảy ra sau app DENY | PEP bypass hoặc direct IAM access |
| Nhiều signed URL gần hết TTL vẫn được dùng | Leakage hoặc thiết kế expiry không phù hợp |

Không suy luận chắc chắn có tấn công chỉ từ một tín hiệu; cần điều tra trong phạm vi quyền, đối chiếu API decisions, storage logs, policy versions và object metadata.

## 23. Policy lifecycle, IaC và kiểm soát thay đổi

Bucket policy và role policy là **code ảnh hưởng authorization**; không nên thay bằng thao tác console ad hoc không review. Quy trình tham khảo:

~~~mermaid
flowchart TD
    A[Propose IAM/bucket policy revision] --> B[Static syntax + resource validation]
    B --> C[Effective permission / public exposure analysis]
    C --> D[Negative tests + least privilege review]
    D --> E[Authorized independent approval]
    E --> F[Publish immutable policy artifact]
    F --> G[Controlled rollout + drift detection]
    G --> H[Monitor access/audit + version state]
    H --> I{Regression or unexpected exposure?}
    I -- Yes --> J[Contain + safe rollback after review]
    I -- No --> K[Continue + periodic review]
~~~

### Những thay đổi cần coi là high risk

- Thêm Principal="*" hoặc anonymous/public access.
- Thêm bucket-wide wildcard (GetObject/PutObject/Delete) cho role dùng chung.
- Cho phép PutBucketPolicy, PutBucketAcl, thay public access controls hoặc logging/retention.
- Mở cross-account trust, cấp signed URL signer cho service bên ngoài.
- Thay tổ chức object key từ per-tenant prefix sang shared prefix.
- Thay điều kiện KMS/key use, network/VPC endpoint hoặc data residency.
- Tắt versioning/retention, cho phép xóa versions hoặc bypass retention.
- Cho phép một workload cấp quyền cho chính nó (privilege escalation).

### Approval ràng buộc artifact

Một review phải gắn với **digest/version của policy**, account/project/environment, bucket, role và scope. Nếu nội dung, target account hoặc public access settings đổi sau review, phải đánh giá lại; không deploy “một JSON khác với bản đã duyệt”.

**Cần tính effective permissions**, không chỉ tìm chuỗi Allow. Một Allow mới có thể bị guardrail Deny chặn trong account A nhưng thành quá rộng ở account B nếu guardrail khác. Ngược lại, một Deny sai có thể chặn dịch vụ hợp lệ hoặc đường signed URL cần có, gây outage. Phải test thực tế theo environment và thiết kế.

### Deployment/rollback

- Lưu artifact bất biến, policy version và changeset.
- Dùng CI/CD identity hạn chế; không cho app workload sửa policy của chính nó.
- Tạo policy simulation/test với các principal/resources đại diện, nhất là negative cases.
- Deploy có kiểm soát; theo dõi event và trạng thái effective access sau rollout.
- Có rollback target **được kiểm chứng**, không khôi phục tự động một bản public/overprivileged cũ.
- Sau emergency change, reconcile drift và chạy regression tests.

## 24. Quyền của control plane và data plane phải tách biệt

**Data plane** gồm việc sử dụng object trong nghiệp vụ như Get/Put/Delete. **Control plane** gồm tạo bucket, sửa IAM/bucket policy, cấu hình public access, lifecycle, encryption, replication, logging.

Một service upload file thường **không cần quyền sửa chính sách bucket**. Nếu service runtime có cả PutObject và PutBucketPolicy, một lỗ hổng RCE tại service có thể cho phép tự cấp quyền rộng hơn rồi tải dữ liệu.

### Kiến trúc vai trò tối thiểu

| Role/workload | Mục tiêu | Quyền phải tránh |
| --- | --- | --- |
| Document download API | Get đúng object namespace | Put/Delete/policy administration |
| Upload issuer | Phát scoped upload capability | List/Get toàn bộ object, tắt Block Public Access |
| Upload validator | Read pending, scan, publish theo policy | Đọc object tenants ngoài assignment |
| Export worker | Tạo object export trong tenant/job scope | Public ACL, cross-tenant arbitrary copy |
| Retention worker | Xóa/expire đúng namespace theo lifecycle | Đổi retention hold trái policy |
| Policy deployer | Cập nhật policy artifact đã duyệt | Đọc customer object data nếu không cần |
| Security auditor | Xem logs/config theo authority | Ghi/xóa bằng chứng hoặc thay data |
| Emergency operator | Containment/rollback đã định nghĩa | Download toàn dữ liệu không liên quan |

**Một actor có thể có nhiều role qua cơ chế đặc biệt**, nhưng việc tách identity và quyền theo trách nhiệm giúp giảm blast radius, dễ giám sát và thu hồi.

### Cross-tenant shared storage: Quyền hạ tầng và quyền truy cập dữ liệu

Nếu một report API phải phục vụ mọi tenant, role hạ tầng có thể cần capability truy cập nhiều namespaces. Khi đó:

1. Không trực tiếp chuyển full object key từ user tới SDK.
2. Mọi object operation dùng **trusted objectRef** đã được xác minh tenant/ACL.
3. Mỗi endpoint/service/worker có PEP tương ứng, không bỏ qua với “internal call”.
4. Cân nhắc token/role/session tạm theo tenant để giới hạn blast radius nếu khả thi.
5. Có audit đối chiếu **user actor, tenant và workload identity**.
6. Kiểm thử nếu service bị cố dùng key của tenant khác, cloud IAM hoặc object broker phải giảm tối đa khả năng tác động.

Tách bucket hay IAM role không thay thế application-level BOLA tests; chúng là các lớp phòng vệ bổ sung.

## 25. Ma trận kiểm thử Object storage policy

Một suite hiệu quả phải kiểm tra cả **ứng dụng, cloud effective permissions, storage object outcomes và đường bất đồng bộ**. Đừng chỉ kiểm tra rằng IAM JSON parse thành công hoặc bucket hiện biểu tượng khóa “private”.

### Tập dữ liệu chuẩn

~~~text
Tenant A:
  Alice: document:read R17, scope D1; không export D2
  Bob: role Viewer giống Alice, không có ACL R17
  Carol: FinanceExporter R17, scope D1, cần step-up
  R17: original.pdf, export.csv, versions v1/v2
  R19: pending upload, chưa scan
Tenant B:
  Dave: TenantAdmin B, không có quyền trên R17
  R18: private document của B
Storage:
  private bucket với prefixes tenants/tenant-a, tenants/tenant-b
  export bucket/prefix, pending upload namespace
Cloud identities:
  download-api, upload-service, export-worker, policy-deployer
~~~

### Ma trận kiểm thử

| ID | Tình huống | Kết quả mong muốn |
| --- | --- | --- |
| OS-001 | Anonymous GET object riêng không có signed URL | Không đọc được bytes |
| OS-002 | Anonymous LIST private bucket | Không liệt kê được |
| OS-003 | Alice tải R17 đúng ACL | PERMIT đúng object/version, obligations được thực thi |
| OS-004 | Bob cùng role với Alice tải R17 | Không nhận bytes/metadata |
| OS-005 | Dave tenant B gọi document ID của A | Không thấy object A |
| OS-006 | Caller sửa raw storage key qua query/body | Server không dùng key như authority |
| OS-007 | Prefix tenant-a đối với key tenant-ab | Không coi là cùng namespace |
| OS-008 | Download API cố PutObject/DeleteObject | Cloud role bị từ chối |
| OS-009 | Upload role cố GetObject toàn bucket | Bị từ chối nếu không được cấp riêng |
| OS-010 | App role cố PutBucketPolicy/đổi public ACL | Bị từ chối |
| OS-011 | Tenant A role cố GetObject prefix B | Bị từ chối ở tầng cloud khi role đã tách tenant |
| OS-012 | ListBucket request prefix ngoài phạm vi | Không liệt kê objects ngoài scope |
| OS-013 | Public policy/anonymous ACL xuất hiện | IaC/security gate chặn hoặc alert |
| OS-014 | URL GET được cấp cho R17 có method/target khác | Không dùng được trên object hoặc method khác |
| OS-015 | Signed URL hết hạn | Cloud store/broker từ chối theo semantics |
| OS-016 | Signed URL vừa phát, app ACL bị revoke | Hành vi đúng expiry/revocation contract, không hứa ngay lập tức sai kiến trúc |
| OS-017 | Download yêu cầu D1-only, object nguồn chứa D2 | Không ký file nguồn; chỉ artifact đã lọc |
| OS-018 | Upload client chọn key của tenant B | Không cấp capability, không publish |
| OS-019 | Upload token bị dùng cho object key khác | Không ghi được object khác |
| OS-020 | Client đặt contentType giả hoặc malware | Không publish object chưa scan |
| OS-021 | Upload hoàn tất với uploadId của người khác | Bị từ chối; không đổi metadata owner |
| OS-022 | PUT lặp/overwrite khi object đã thay version | Conditional/version guard chặn nếu policy yêu cầu |
| OS-023 | Multipart upload khác tenant hoàn tất trái phép | Không cho complete/publish |
| OS-024 | Classification/tag do client hạ xuống public | Trusted source vẫn chặn hoặc ghi lại phân loại đúng |
| OS-025 | Get object version lịch sử khác quyền hiện hành | History policy được áp dụng chính xác |
| OS-026 | DeleteObject khi retention/legal hold đang bảo vệ | Không phá retention theo provider semantics |
| OS-027 | App user có document:delete nhưng không có delete-version | Không xóa version ngoài scope |
| OS-028 | KMS decrypt không được cấp | Không đọc plaintext object |
| OS-029 | API role được quyền KMS nhưng không có GetObject | Không đọc object chỉ nhờ key |
| OS-030 | Signed URL chứa trong ứng dụng/log | Không bị ghi/hiển thị ở kênh telemetry không cho phép |
| OS-031 | CDN cache giữa tenant A/B | Không phát response của A cho B |
| OS-032 | Search/list/count chứa dữ liệu ngoài ACL | Không lộ object names/count/facets |
| OS-033 | Export worker job scope D1 | File không chứa D2 hay fields cấm |
| OS-034 | Worker nhận job đã hết grant/approval | Hành vi theo policy reauthorization tại execution |
| OS-035 | Worker nhận job bị sửa tenant/resource | Không vượt target trusted envelope |
| OS-036 | Storage/ACL metadata provider timeout | Fail closed; không phát capability |
| OS-037 | KMS/Cloud SDK lỗi nhưng API trả 200 | Không báo download/upload thành công giả |
| OS-038 | Delete/copy operation network retry | Idempotency/version semantics đúng, không xóa/ghi nhầm |
| OS-039 | IaC thay bucket policy trở nên public | Review/security gate từ chối |
| OS-040 | Cloud data access logs chưa bật | Monitoring phát hiện thiếu bằng chứng |
| OS-041 | Backup/replica và app revoke | Đường restore/download không bỏ qua ACL hiện hành |
| OS-042 | Admin cấp link export cho người khác | document:share/export:download và tenant được enforce |
| OS-043 | Role upload được giả định từ principal không tin cậy | IAM trust relationship chặn |
| OS-044 | Một tenant có cùng document ID với tenant khác | Mapping/cache không bị collision |
| OS-045 | Signed URL trỏ tới version đã bị hạn chế | Không cấp capability trái version policy |

**Kỳ vọng không chỉ HTTP status:** Một test DENY phải khẳng định **không có bytes, object writes, deletes, upload publish, export jobs hoặc grants** ngoài quyền. Một test PERMIT phải xác nhận đúng file/version, content scope, bytes và audit obligations.

### Những lớp kiểm thử

| Lớp | Test gì? | Hạn chế |
| --- | --- | --- |
| Static policy/IaC | JSON/DSL syntax, wildcard, public policy, resource scope | Không chứng minh app PEP không bypass |
| IAM effective permission test | Cloud identity thực không thể Get/Put/Delete ngoài scope | Phụ thuộc account/role/tenant configuration |
| App policy unit test | RBAC/ABAC/ACL decisions theo fixture | Không chứng minh repository và signer dùng decision đúng |
| API integration | Signed URL issuance/upload completion, metadata state | Cần test storage backend behavior |
| Storage integration | Get/Put/List/version/public access với test identities | Có thể phát sinh chi phí; cô lập và cleanup |
| Async worker integration | Export scope, job replay/revoke | Cần deterministic queue/clock/version fixtures |
| Security regression/chaos | Provider outage, cross-tenant attempts, drift, concurrent overwrite | Không nên chạy trên production data không có kiểm soát |

## 26. Ví dụ TypeScript: Kiểm thử đường object access ở API

Các đoạn mã dưới dùng **Jest/Vitest-style pseudocode** cùng test fixture giả định; không phải test runnable độc lập. Fixture cần tạo object thật hoặc mô hình object store đủ tương đương, gồm nội dung khác nhau để phân biệt đúng/sai quyền.

### 26.1. Cùng role nhưng khác ACL

~~~typescript
describe("private document storage authorization", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Viewer"]);
    await fixture.user("bob", "tenant-a", ["Viewer"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);

    await fixture.privateDocument({
      documentId: "R17",
      tenantId: "tenant-a",
      objectKey: "tenants/tenant-a/reports/R17/original.pdf",
      bodyMarker: "TENANT_A_R17_SECRET"
    });
    await fixture.privateDocument({
      documentId: "R18",
      tenantId: "tenant-b",
      objectKey: "tenants/tenant-b/reports/R18/original.pdf",
      bodyMarker: "TENANT_B_R18_SECRET"
    });
    await fixture.grantDocumentAcl("alice", "R17", "document:download");
  });

  it("issues a download capability for Alice's authorized object", async () => {
    const response = await api.as("alice").post(
      "/documents/R17/download-link"
    );
    expect(response.status).toBe(200);

    const fetched = await fixture.fetchSignedUrl(response.body.url);
    expect(fetched.status).toBe(200);
    expect(fetched.body).toContain("TENANT_A_R17_SECRET");
    expect(fetched.body).not.toContain("TENANT_B_R18_SECRET");
  });

  it("does not issue a link to Bob without object ACL", async () => {
    const response = await api.as("bob").post(
      "/documents/R17/download-link"
    );
    expect([403, 404]).toContain(response.status);
    expect(response.body.url).toBeUndefined();
  });

  it("does not cross tenants even for a TenantAdmin", async () => {
    const response = await api.as("dave").post(
      "/documents/R17/download-link"
    );
    expect([403, 404]).toContain(response.status);
    expect(response.body.url).toBeUndefined();
    expect(JSON.stringify(response.body))
      .not.toContain("TENANT_A_R17_SECRET");
  });
});
~~~

Điểm chính: Alice được tải đúng R17, Bob cùng role bị chặn do thiếu ACL, Dave khác tenant không được cấp URL. **Test fetchSignedUrl** cần sử dụng URL chỉ trong test, không log/print ra console/CI artifact.

### 26.2. Chặn arbitrary object key và không đổi metadata

~~~typescript
it("does not treat a caller-supplied storage key as authorization", async () => {
  const before = await fixture.documentObjectReference("R17");

  const response = await api.as("alice").post(
    "/documents/R17/download-link",
    {
      objectKey: "tenants/tenant-b/reports/R18/original.pdf",
      bucket: "example-private-documents"
    }
  );

  // Contract có thể 400 vì extra fields, hoặc bỏ qua
  // chúng và ký đúng object từ trusted metadata.
  if (response.status === 200) {
    const fetched = await fixture.fetchSignedUrl(response.body.url);
    expect(fetched.body).toContain("TENANT_A_R17_SECRET");
    expect(fetched.body).not.toContain("TENANT_B_R18_SECRET");
  } else {
    expect([400, 403, 422]).toContain(response.status);
  }

  expect(await fixture.documentObjectReference("R17")).toEqual(before);
});
~~~

**Không cần ép mọi API phải trả 400** khi có field lạ; yêu cầu cốt lõi là server **không lấy key do client chỉ định làm target cấp quyền**.

### 26.3. Không publish upload chưa được xác minh

~~~typescript
it("keeps a pending upload inaccessible until validation passes", async () => {
  await fixture.user("uploader", "tenant-a", ["DocumentEditor"]);
  await fixture.grantDocumentCreate("uploader", "tenant-a");

  const initiated = await api.as("uploader").post(
    "/documents/uploads",
    { filename: "report.pdf", sizeBytes: 5120 }
  );
  expect(initiated.status).toBe(201);

  await fixture.uploadUsingCapability(
    initiated.body.uploadCapability,
    fixture.payloadWithDisallowedContent()
  );
  const completed = await api.as("uploader").post(
    "/documents/uploads/complete",
    { uploadId: initiated.body.uploadId }
  );
  expect([200, 202]).toContain(completed.status);

  await fixture.awaitUploadScanOutcome(initiated.body.uploadId);
  expect(await fixture.uploadStatus(initiated.body.uploadId))
    .toBe("REJECTED");
  expect(await fixture.publiclyReadableObjectForUpload(
    initiated.body.uploadId
  )).toBe(false);
});
~~~

Nếu sản phẩm trả status ngay khi complete hoặc pipeline bất đồng bộ, test phải kiểm tra đúng hợp đồng state machine. **Không dùng test malware thật trên môi trường production**, dùng fixture an toàn được bộ scanner test công nhận hoặc mock kết quả validator trong một test integration phù hợp.

### 26.4. Worker export phải giữ scope

~~~typescript
it("exports only authorized departments into the stored object", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.grantReportAcl("carol", "R17", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.completeStepUpForOperation("carol", "report:export", "R17");
  await fixture.reportRows("R17", [
    { department: "D1", marker: "ALLOW_D1" },
    { department: "D2", marker: "DENY_D2" }
  ]);

  const created = await api.as("carol").post("/reports/R17/exports");
  expect(created.status).toBe(202);
  await fixture.runExportWorker(created.body.operationId);

  const objectBytes = await fixture.readStoredExport(
    created.body.operationId
  );
  expect(objectBytes).toContain("ALLOW_D1");
  expect(objectBytes).not.toContain("DENY_D2");
});
~~~

**Lưu ý:** Step-up thường phải gắn operation/resource/nonce và trạng thái tiêu thụ. Fixture phải xây proof hợp lệ cho đúng operation theo thiết kế; cách viết ở đây nhằm diễn đạt invariant, không phải mẫu thực thi đầy đủ cơ chế challenge.

### 26.5. Cloud role thực sự không được DeleteObject

~~~typescript
it("does not grant delete permissions to the download workload", async () => {
  const identity = await fixture.assumeTestDownloadWorkloadRole();
  const result = await fixture.cloudStorageAs(identity).tryDeleteObject({
    bucket: "example-private-documents",
    key: "tenants/tenant-a/reports/R17/original.pdf"
  });
  expect(result.authorized).toBe(false);
  expect(await fixture.objectStillExists("R17")).toBe(true);
});
~~~

**Không chỉ mock SDK trả AccessDenied.** Một lớp test chạy với identity/policy được deploy tại môi trường thử nghiệm cần xác minh effective permissions thật. Tránh chạy delete test với object production và thiết kế fixture sao cho nếu policy lỗi cho phép xóa, hậu quả được cô lập.

### 26.6. Revoke nhưng signed URL vẫn tồn tại: Test theo hợp đồng thật

~~~typescript
it("documents the download capability revocation window", async () => {
  const response = await api.as("alice").post(
    "/documents/R17/download-link"
  );
  expect(response.status).toBe(200);

  await fixture.revokeDocumentAcl("alice", "R17");
  const newLinkRequest = await api.as("alice").post(
    "/documents/R17/download-link"
  );
  expect([403, 404]).toContain(newLinkRequest.status);

  // URL cũ có thể vẫn hợp lệ theo cloud signing semantics.
  // Kiểm tra expiry/revocation contract của sản phẩm,
  // không tự giả định revoke ACL làm URL mất hiệu lực.
  await fixture.assertCapabilityBehavesWithinApprovedWindow({
    url: response.body.url,
    issuedAt: response.body.issuedAt,
    expiresAt: response.body.expiresAt
  });
});
~~~

Với yêu cầu **immediate revocation**, sản phẩm không thể chỉ dùng một presigned URL bearer thông thường và tự kết luận điều kiện đã đạt; cần một phương án có kiểm tra trạng thái ngay lúc download hoặc một control tương đương.

## 27. Property-based testing và mutation testing

Các ca bảng quyết định có thể bỏ sót kết hợp hiếm. **Property-based testing** giúp sinh nhiều subject, tenant, ACL, action, resource key và version; **mutation testing** kiểm chứng test suite có bắt được lỗi bảo mật đã chủ ý đưa vào môi trường thử.

### Security properties

- User tenant A chỉ được đọc object tenant B khi có **explicit scoped cross-tenant authorization**; nếu generator chỉ sinh tenant-local users, không được có PERMIT xuyên tenant.
- Cùng role nhưng ACL khác nhau không cho phép reused download capability.
- Việc thay client-supplied key/tenant/owner không làm thay đổi trusted target đã được cấp quyền.
- Đổi action document:read thành document:delete không tự giữ PERMIT.
- Nếu policy yêu cầu classification, UNKNOWN không biến thành “public”.
- Khi signed URL hết hạn, nó không được được chấp nhận theo verifier/provider contract.
- Worker không bao giờ sinh object chứa row/field ngoài effective scope.
- Nếu role cloud chỉ cho phép GetObject, các operation Put/Delete/PolicyChange vẫn bị từ chối.
- Reorder list/search pages không được làm object ngoài quyền xuất hiện sau pagination.
- Các operations gắn tenant và documentID namespace không bị collision khi keys giống phần đuôi.

### Mutation candidates

~~~text
1. Bỏ tenant predicate khỏi trusted document query.
2. Dùng request.query.key trực tiếp trong signer.
3. Bỏ object ACL check ở download endpoint.
4. Tăng signed URL TTL lên giá trị quá SLA được duyệt.
5. Đặt upload status=PUBLISHED trước khi scan.
6. Bỏ department filter khi export.
7. Cho download role quyền DeleteObject.
8. Dùng role/action/resource cache key thiếu tenant.
9. Cho phép hoàn tất upload bằng uploadId khác actor.
10. Cho public-read trong policy bucket thử nghiệm.
~~~

Nếu suite vẫn xanh khi một mutation gây leak rõ ràng, hãy bổ sung negative test ở **đúng điểm thực thi**, không chỉ thêm assertion rằng PDP đã được gọi. Mutation phải được chạy trong môi trường kiểm soát, không làm hỏng policy production.

## 28. Tình huống thực hành: Kho tài liệu và export của SaaS đa tenant

Một sản phẩm sử dụng private object storage, metadata database và một số workloads:

| Thành phần | Quyền và phạm vi |
| --- | --- |
| Alice | Analyst tenant A; đọc report R17, chỉ department D1 |
| Bob | Analyst tenant A; không có ACL trên R17 |
| Carol | FinanceExporter tenant A; export R17, D1, yêu cầu step-up |
| Dave | TenantAdmin tenant B; không có quyền trên R17 của A |
| R17 | Report restricted tenant A, original và versions v1/v2 |
| R18 | Report tenant B |
| Download API | Dùng workload role có quyền GetObject trên shared private bucket |
| Upload API | Phát signed PUT URL cho object pending |
| Export worker | Đọc DB bằng service credential và ghi CSV vào object storage |
| CDN | Phục vụ một số assets, có cache |
| Object policy | Per-tenant prefix và private access settings |

Hệ thống gặp những thay đổi đồng thời:

1. API download refactor nhận **storageKey** từ query vì cho rằng bucket đã private.
2. Một PR thêm quyền **s3:DeleteObject** vào role của download API để “tiện dọn file”.
3. Signed GET URL của export có TTL rất dài vì user thường tải file muộn.
4. Export worker quên lọc D2 khi ghi CSV.
5. Upload service chấp nhận **scanStatus=passed** từ metadata do browser gửi.
6. CDN cache key bỏ tenant vì origin object URLs cùng tên file.

### Câu hỏi

1. Tại sao private bucket không đủ để chặn Alice tải key R18 của tenant B thông qua download API?
2. Bob có cùng role với Alice. Những điều kiện nào buộc backend từ chối cấp URL cho Bob?
3. Vì sao không nên thêm DeleteObject vào download role chỉ để dọn file?
4. Nếu role được cấp ListBucket trên prefix A, điều đó có tự cho phép GetObject tất cả key A không?
5. Signed URL của R17 được phát khi Alice còn quyền. Sau khi ACL bị thu hồi, URL cũ có tự vô hiệu không?
6. Một export D1 được tạo từ dữ liệu D1+D2. Policy nào đã bị vi phạm?
7. Vì sao upload client không được tự quyết định scanStatus hoặc classification?
8. Làm sao ngăn ký upload capability cho full key tenant B?
9. Upload PUT xong nhưng pending record được đổi owner trước complete. Cần kiểm tra gì?
10. CDN đang dùng một cache key chung cho report.pdf của tenant A/B. Vì sao nguy hiểm?
11. Người có GetObject của object dùng KMS key nhưng không được quyền Decrypt sẽ gặp gì?
12. Một document đã thay nội dung để bỏ thông tin nhạy cảm, nhưng signed URL trỏ version cũ. Quyền nào cần được đánh giá?
13. Nếu S3 bucket policy của một workload chặn HTTP, nó có tự ngăn BOLA qua API không?
14. Nếu xóa metadata record nhưng object versions vẫn lưu, có thể tuyên bố đã xóa hoàn toàn không?
15. Nêu ít nhất năm negative tests để chặn các lỗi vừa mô tả.
16. Nếu PR sửa IAM policy thành public-read, những cổng kiểm soát nào cần chặn trước deploy?

### Đáp án và lý giải

**1.** API service dùng cloud role có quyền kỹ thuật; nếu app tin key do Alice gửi thì cloud vẫn có thể trả R18. Cần resolve logical document ID trong tenant và object ACL ở backend, không coi storage key là authority.

**2.** User có permission nghiệp vụ đúng action, object ACL/ownership, tenant, classification/context và obligations. Cùng role Analyst chưa chứng minh Bob được xem R17.

**3.** Mở rộng blast radius và vi phạm least privilege; công việc xóa phải dùng role/service riêng có audit và policy, không gắn vào download API.

**4.** **Không.** Quyền ListBucket trên bucket/prefix và GetObject trên object ARN là các permission khác nhau; cần xét policy hiệu lực thực tế.

**5.** **Không mặc định.** Signed URL bearer còn có thể dùng đến expiry/điều kiện key/policy; cần định nghĩa revocation window hoặc download broker với fresh authorization.

**6.** Vi phạm **row-level effective scope/PEP enforcement**, dù worker có PutObject hợp lệ. Phải lọc D1 trước khi tạo file.

**7.** Vì security-critical attributes phải từ nguồn trusted. Nếu browser tự gắn scanStatus=passed, người dùng có thể publish file chưa kiểm tra.

**8.** Server tự tạo pending key sau khi authorize document:upload với tenant/actor; capability ký đúng method/key/expiry; IAM role và complete API chỉ chấp nhận namespace được cấp.

**9.** Kiểm tra actor, tenant, uploadId, object version/ETag hoặc conditional state, expected metadata và quyền publish hiện hành; không “tin” owner hay target được đổi từ client.

**10.** CDN có thể trả bytes đã cache của A cho B dù API đã kiểm tra quyền ban đầu. Cần cache policy tôn trọng content privacy/tenant/scope và negative tests.

**11.** Đối với cấu hình KMS cần decrypt permission, object read có thể thất bại dù GetObject được cấp. Quyền KMS và object authorization phải được kiểm tra đồng thời.

**12.** Quyền **read-history/version-specific resource** và classification của version thực tế; không suy quyền từ bản hiện hành.

**13.** **Không.** TLS guardrail chặn đường truyền không an toàn, không kiểm tra user/tenant ACL của đối tượng.

**14.** **Không.** Phải xét object versions, delete markers, backups, replication, lifecycle, retention/holds và signed capabilities theo quy trình xóa.

**15.** Ví dụ: Bob tải R17; Dave tải R17; API nhận key B; cloud download role DeleteObject; export chứa D2; upload skip scan; signed URL expired; cross-tenant CDN cache; version cũ; IAM public config.

**16.** Static lint/IaC review, public access prevention, effective permission analysis, independent policy approval theo digest, anonymous-access test và controlled rollout với giám sát.

### Bài tập mở rộng theo hành động

Chọn một chức năng (upload chứng từ, tạo export, chia sẻ tài liệu, xóa object, rollback policy) và viết:

~~~text
Business action:
Actor and tenant:
Resource logical ID:
Trusted metadata mapping:
Required app RBAC/ABAC/ACL:
Cloud workload identity and allowed operations:
Bucket/object namespace:
Encryption/KMS requirements:
Signed URL / capability TTL:
Revocation and version semantics:
Audit events:
Negative tests (same-role/no-ACL, cross-tenant, expired):
Failure mode (PDP unavailable, storage unavailable):
Cleanup / retention responsibilities:
~~~

Nếu không thể xác định **object nào chính xác** sẽ được đọc/ghi/xóa hoặc **ai chịu trách nhiệm cho quyền**, thiết kế chưa đủ chặt để cấp capability rộng.

## 29. Các anti-pattern cần tránh

### 29.1. “Bucket private là đủ”

Bucket chỉ private với anonymous user, còn API có role GetObject toàn bucket. API nhận arbitrary key gây BOLA. **Cần PEP nghiệp vụ trên object ID và least privilege role.**

### 29.2. Dùng object key làm permission

Biết key được xem là đủ tải file. Object key có thể đoán được, rò qua logs hoặc request; thậm chí key ngẫu nhiên chỉ làm khó đoán, **không thay authentication/authorization**.

### 29.3. Chặn ListBucket rồi quên GetObject

Không list được nhưng biết key vẫn tải nếu có GetObject. **Kiểm soát từng operation** với bucket/object ARN và action đúng.

### 29.4. Dùng prefix không có ranh giới phân đoạn

tenants/tenant-a match tenants/tenant-ab qua startsWith không chặt. **Canonical key schema** và verified tenant metadata cần đồng nhất.

### 29.5. Gắn admin policy cho mọi SDK client

SDK chạy được nhanh nhưng mọi bug trở thành thay bucket policy, xóa object hoặc truy cập nhiều tenant. **Tách role theo workload, environment và action.**

### 29.6. Cấp public bucket để dễ chia sẻ

Một document share bị biến thành anonymous access trên toàn bucket. **Dùng ACL nghiệp vụ hoặc scoped signed capability**, tách public assets.

### 29.7. Dùng signed GET URL như một one-time permission

URL có thể bị dùng lại cho tới khi hết hạn hoặc bị vô hiệu theo provider semantics. **Không tự coi presigned URL là token một lần hay revoke được ngay**.

### 29.8. Ghi signed URL nguyên văn vào logs

URL bị lộ qua logging/analytics/ticket và có thể cho người khác tải object. **Chỉ ghi capabilityRef và TTL, bảo vệ telemetry.**

### 29.9. Gửi file chứa mọi rows rồi để client lọc

API cấp PERMIT D1 nhưng signed GET trỏ CSV D1+D2. **Phải tạo artifact đã lọc hoặc dùng download broker áp scope thật**.

### 29.10. Tin Content-Type hoặc scanStatus từ browser

Client khai PDF/scanPassed trong khi bytes có thể khác. **Quarantine, server-side validation và trusted scanner** trước publish.

### 29.11. Cho complete upload bằng uploadId bất kỳ

Người dùng có thể chiếm object của tenant khác hoặc thay owner. **Bind uploadId với actor/tenant/key/version và validate trạng thái**.

### 29.12. Dùng ETag như MD5 cho mọi object

Multipart upload và encryption/provider-specific semantics khiến ETag không luôn là MD5 của bytes. **Dùng checksum phù hợp và verify theo API thật**.

### 29.13. Cho tag classification do uploader quyết định

ABAC dựa trên tag do client ghi thành public. **Bảo vệ tag mutation và classification authority**.

### 29.14. Quên quyền đọc version cũ

Object mới đã ẩn dữ liệu nhạy cảm nhưng version cũ còn tải được. **Tách policy read-history và version-scoped authorization**.

### 29.15. Coi encryption như permission

Một principal có quyền đọc object và decrypt key vẫn có thể đọc sai tenant nếu app không check. **KMS, IAM và app ACL bổ sung, không thay thế nhau**.

### 29.16. Chặn network rồi kết luận không thể bị lộ

API/worker trong network được phép có thể là confused deputy. **Private endpoints chỉ giới hạn đường đến storage, không thay user-level PEP.**

### 29.17. Cho export worker toàn quyền và không reauthorize

Worker dùng workload privilege để bỏ scope/approval của initiating actor. **Giữ job provenance, recheck theo policy và row/field filtering**.

### 29.18. Không bật storage data access logging

App biết đã cấp signed URL nhưng không quan sát object được tải thế nào. **Bật/tùy chỉnh cloud data-plane audit nếu cần và kiểm tra bằng sự kiện mẫu**.

### 29.19. Thay IAM policy trực tiếp trên console không review

Không có immutable artifact/digest, không biết ai cho public access. **IaC + policy approval + security gate + audit drift**.

### 29.20. Xóa metadata rồi coi như đã xóa mọi bản sao

Versions/replicas/backups có thể còn. **Deletion lifecycle có reconciliation và retention semantics**, không tuyên bố quá mức.

### 29.21. Fail-open khi policy hoặc storage metadata timeout

Lỗi đọc ACL khiến app cấp URL hoặc chuyển sang bucket public. **UNKNOWN/INDETERMINATE ⇒ không cấp quyền**, trừ cơ chế khẩn cấp độc lập đã tiền phê duyệt cho action cụ thể.

### 29.22. Chỉ kiểm tra HTTP 403

Endpoint trả 403 sau khi object đã bị ghi/xóa, hoặc worker vẫn tạo file. **Kiểm tra bytes/metadata/object versions và side effects thực tế**.

## 30. Quy trình triển khai và xử lý sự cố

Object storage policy cần được kiểm soát từ lúc tạo resource đến khi vận hành, vì misconfiguration có thể xuất hiện qua automation, manual changes, identity assumptions hoặc ứng dụng mới.

### Trước triển khai

1. Vẽ data flow: client → API → PDP/PEP → object broker/storage; riêng upload, export worker và CDN.
2. Inventory buckets/containers, object prefixes, identities, roles, ACL modes, public access, KMS và network paths.
3. Xác định mapping logical resource → storage object/version và source of truth cho tenant/classification.
4. Lập ma trận principal–action–resource–context, đặt default deny và quyền cấp tenant/object.
5. Review IAM/bucket policy, KMS, retention, logging, anonymous exposure và signed URL TTL.
6. Viết negative tests, policy tests, upload/download/export workflow tests và failure/revocation tests.
7. Đưa policy/IaC artifact qua review và publish gate theo đúng environment.

### Trong rollout

1. Dùng test account hoặc canary workload/bucket không chứa dữ liệu thật để xác minh effective access.
2. Kiểm tra principal hợp lệ được phép **đúng operation**, principal không hợp lệ bị từ chối.
3. Kiểm tra application PEP, signed URL issuance, worker và scope của object mới tạo.
4. Theo dõi public access findings, KMS/access denied rates, authz DENY, policy version và workload errors.
5. Có phương án rollback IAM/bucket config **đã được review**, không hồi phục một policy từng có lỗ hổng.

### Khi phát hiện object exposure nghiêm trọng

1. **Contain:** Chặn public exposure hoặc đường signed URL issuer bị lỗi theo incident process, tránh phá khả năng điều tra.
2. **Preserve evidence:** Lưu policy versions/digests, config history, access logs, app decisions, affected object refs, account/role và thời gian.
3. **Determine scope:** Tenants, objects, versions, khả năng khách hàng đã tải và thời hạn capabilities.
4. **Fix root cause:** IAM public/bucket policy, application object mapping, missing ACL, worker scope hoặc CDN cache.
5. **Revoke/rotate carefully:** Credential/capability theo nền tảng; xác định ảnh hưởng tới URL đang dùng hợp lệ.
6. **Test:** Negative object access, cross-tenant, anonymous access, old versions, signed link expiry, job/export.
7. **Controlled rollout và monitor:** Đối chiếu effective access và sự kiện thực tế.
8. **Post-incident review:** Cập nhật threat model, test suite, owners, retention và quyền quản trị policy.

Không đưa credentials, raw signed URLs hoặc dữ liệu khách hàng vào báo cáo sự cố rộng rãi. Nếu dữ liệu đã bị bên khác tải, sửa quyền về sau **không hoàn tác được việc đã đọc**; xử lý ảnh hưởng theo quy trình bảo mật và nghĩa vụ áp dụng.

## 31. Checklist thiết kế Object storage policy an toàn

- [ ] Phân biệt cloud IAM/bucket policy với business RBAC/ABAC/ACL và kiểm tra cả hai lớp.
- [ ] Định nghĩa rõ subject, action, resource (bucket/key/version) và trusted context.
- [ ] Có mapping logical document ID → objectRef từ nguồn dữ liệu đáng tin, không nhận arbitrary key từ client.
- [ ] Scope tenant/object/owner/ACL được thực thi ở server cho mọi download, upload, share, delete, copy và export.
- [ ] Workload roles có least privilege; download role không có Put/Delete/PolicyChange nếu không cần.
- [ ] Bucket List và object Get/Put/Delete có permissions/resource scopes rõ ràng.
- [ ] Public access được ngăn bằng settings/IaC/guardrails; tài sản public và private được tách theo nhu cầu.
- [ ] Prefix/key namespace có ranh giới chuẩn, ID canonical và kiểm thử collision cross-tenant.
- [ ] Cloud object ownership/ACL mode được hiểu đúng, không nhầm với ACL nghiệp vụ.
- [ ] Signed URL/temporary capability có đúng method/object/version/expiry, được cấp sau app authorization.
- [ ] Không tuyên bố signed URL là one-time hoặc revoke tức thời khi không có cơ chế hỗ trợ.
- [ ] Signed URL/secret không bị ghi nguyên vào log, telemetry, error payload hoặc ticket.
- [ ] Quy trình upload có server-generated pending key, binding uploadId, quota, content validation và quarantine.
- [ ] Upload completion/publish kiểm tra tenant/actor/object version và scan từ nguồn trusted.
- [ ] Content-Type/metadata/tags do user khai không tự làm security-critical ABAC attributes.
- [ ] Report export áp row/field scope khi tạo artifact, không chỉ lúc phát signed URL.
- [ ] Background workers giữ initiating actor/tenant/approval và reauthorize theo policy khi chạy.
- [ ] CDN cache được thiết kế để không trả response giữa users/tenants hoặc vượt scope.
- [ ] Encryption/KMS key policies đúng principal/resource; không dùng encryption thay access control.
- [ ] Network/private endpoint restrictions phù hợp kiến trúc direct download, không gây bypass hoặc outage.
- [ ] Object versions, retention/holds, backups và deletion lifecycle có quyền và test riêng.
- [ ] Metadata/ACL/policy revocation cùng signed URL expiry có SLA được công bố và kiểm thử.
- [ ] Cloud control-plane changes được quản lý qua IaC/review và có audit/drift detection.
- [ ] Audit kết nối business actor, workload role, logical object, policy version, capability issuance và cloud outcome.
- [ ] Test có hai tenants, hai users cùng role nhưng ACL khác, một object ngoài quyền và một phiên bản cũ.
- [ ] Test DENY kiểm tra không có bytes/side effects; test PERMIT kiểm tra đúng object, version, scope và obligations.
- [ ] Test anonymous/public exposure, cloud effective permissions, CDN, signed URL expiry và credential misuse.
- [ ] Khi provider/KMS/PDP/metadata lỗi, hệ thống không tự phát capability hoặc thực thi quyền được bảo vệ.
- [ ] Có runbook containment, evidence, rollback và key rotation; không khẳng định đã xóa dữ liệu khi versions/replicas còn.
- [ ] Mọi thay đổi policy/bucket/role/signer đi qua security regression gate và giám sát sau phát hành.

**Ghi nhớ:** **Object storage policy** không chỉ là “bucket private” hoặc “API có quyền GetObject”. Nó là tổng hợp của **cloud identity/resource permissions, tenant/object authorization ở ứng dụng, data scope, signed capabilities, quản trị khóa, lifecycle, logging và kiểm thử đường thực thi thực tế**. Để bảo vệ từng subject, action, resource và context, hãy dùng **default deny, least privilege, trusted object mapping, PEP tại server, capability giới hạn và bằng chứng audit**; khi có lỗi hoặc thuộc tính quyền không xác định, không được đổi an toàn thành một Permit mặc định.
