# Khi dùng chung vẫn cần thiết: Áp dụng Least Common Mechanism mà không cực đoan hóa việc tách biệt

**Least Common Mechanism** khuyến nghị giảm số cơ chế mà nhiều chủ thể hoặc miền tin cậy phải sử dụng chung. Mỗi thành phần chung có thể trở thành **đường ảnh hưởng chéo**: dữ liệu bị trộn, quyền bị dùng sai, tài nguyên bị tranh chấp hoặc một lỗi duy nhất khiến nhiều bên cùng mất an toàn. Tuy nhiên, hệ thống thực tế vẫn cần những dịch vụ dùng chung như xác thực danh tính, quản lý chính sách, cơ sở dữ liệu, hàng đợi, giám sát và hạ tầng vận hành. **Dùng chung không mặc nhiên sai**; vấn đề là *chia sẻ những gì, ai có quyền trên phần dùng chung, tác động khi hỏng lan tới đâu và làm thế nào chứng minh được các ranh giới vẫn giữ vững*.

Trong module **Secure Design Principles**, bài **“Khi dùng chung vẫn cần thiết”** tập trung vào những quyết định khó hơn câu khẩu hiệu “cứ tách mọi thứ”: lựa chọn khi nào chia sẻ có chủ đích, khi nào phải phân khoang, và làm thế nào kết hợp **least privilege, secure defaults, defense in depth, fail secure, trust boundaries** và **attack surface reduction** trước khi triển khai kiến trúc.

**Mục tiêu học tập:** sau bài này, người học có thể giải thích vì sao nguyên tắc hạn chế cơ chế dùng chung không cấm mọi chia sẻ; lập bản đồ tài sản và đường ảnh hưởng chéo; đánh giá phương án chia sẻ, phân vùng hoặc tách riêng; thiết kế cơ chế chung với kiểm soát quyền, dữ liệu, tài nguyên và sự cố; xây tiêu chí kiểm thử và ghi lại quyết định kiến trúc có thể kiểm chứng.

## 1. Hiểu đúng Least Common Mechanism

Trong các nguyên tắc thiết kế bảo vệ thông tin kinh điển, **least common mechanism** đặt mục tiêu **giảm tối đa những cơ chế mà nhiều người dùng/miền bảo mật phải phụ thuộc chung**, bởi phần chung có thể là kênh tương tác không mong muốn. Cùng một cache, vùng nhớ, khóa dịch vụ, bộ đếm, bảng dữ liệu hoặc queue có thể mang thông tin hay ảnh hưởng của bên này sang bên khác.

Hãy phân biệt ba câu hỏi:

1. **Cơ chế nào thực sự chung?** Một thư viện được dùng trong nhiều tiến trình khác với một tiến trình xử lý chung có state, credential và quyền ghi chung.
2. **Chia sẻ ở mức nào?** Chia sẻ thuật toán, bản build, control plane, dữ liệu, identity, tài nguyên CPU hay credential tạo ra các rủi ro khác nhau.
3. **Tác nhân nào có thể ảnh hưởng tới ai?** Người dùng vô tình gây lỗi, tenant ác ý gửi input, worker bị chiếm quyền hay admin có đặc quyền rộng đều cần giả định khác nhau.

Ví dụ, hai tenant cùng sử dụng **một phiên bản thư viện xác thực** được cập nhật và review có thể giảm sai khác chính sách. Nhưng nếu cả hai cùng sử dụng **một biến global `activeTenant`** hoặc một tài khoản DB superuser, một sai sót về state hay quyền có thể tràn qua ranh giới tenant.

### Không nhầm với các nguyên tắc gần tên

| Nguyên tắc | Trọng tâm | Quan hệ với quyết định dùng chung |
| --- | --- | --- |
| **Least Common Mechanism** | Hạn chế các cơ chế dùng chung không cần thiết giữa các chủ thể | Giảm kênh liên thông, lỗi tương quan và tranh chấp tài nguyên |
| **Least Privilege** | Mỗi chủ thể chỉ có quyền cần cho nhiệm vụ | Thành phần chung không được có quyền rộng chỉ vì phục vụ nhiều bên |
| **Economy of Mechanism** | Thiết kế cơ chế gọn, dễ hiểu và kiểm chứng | Một dịch vụ chung rõ hợp đồng có thể dễ review hơn nhiều bản sao phức tạp |
| **Compartmentalization / Isolation** | Chia tài sản và quyền thành những khoang bảo vệ | Có thể tách data plane trong khi chia sẻ control plane |
| **Defense in Depth** | Nhiều lớp bảo vệ có mục đích | Nếu dùng chung vẫn cần thiết, bổ sung giới hạn độc lập tại điểm thực thi |
| **Complete Mediation / Non-bypassability** | Mọi đường truy cập phải chịu kiểm soát tương ứng | Đường tác vụ chung/legacy không được né authorization |

**Mục tiêu không phải “không dùng chung bất cứ thứ gì”**. Việc nhân bản vô hạn mỗi thành phần tạo thêm cấu hình, secret, bản cập nhật, điểm lỗi và gánh nặng vận hành. Thiết kế tốt tìm **phần chung tối thiểu hợp lý**, tách riêng những trạng thái/quyền có rủi ro cao, và có bằng chứng rằng phần chung không làm mất ranh giới tin cậy.

## 2. Vì sao đôi khi chia sẻ là cần thiết?

Trong hệ thống phân tán, một số cơ chế có giá trị chính vì chúng cung cấp **tính nhất quán, điều phối hoặc kinh tế theo quy mô**:

- **Nhận diện và vòng đời danh tính:** nhiều dịch vụ cần dựa trên cùng nguồn xác thực, chính sách phiên và thu hồi credential; nhân bản không kiểm soát có thể tạo tài khoản mồ côi và quy tắc không nhất quán.
- **Chính sách bảo mật:** một nguồn quy tắc hoặc policy engine được quản lý tốt giúp tránh mỗi service tự diễn giải role và kết quả `Deny/Indeterminate` theo cách khác nhau.
- **Các hạ tầng đắt tiền:** cơ sở dữ liệu, queue broker, search cluster, GPU hoặc nền tảng quan sát có chi phí cố định lớn; dùng chung với partition/quota phù hợp có thể cần cho sản phẩm.
- **Điều phối và vận hành:** provisioning tenant, triển khai bản vá, quản lý khóa và audit có thể cần một control plane chung để tránh cấu hình lệch.
- **Thành phần chuẩn hóa:** chia sẻ giao thức, thư viện được kiểm chứng hoặc mô hình contract có thể giảm số hiện thực không đồng nhất, dù vẫn phải cô lập dữ liệu và state.

Những lợi ích ấy **không chứng minh** mọi tầng của dịch vụ chung đều an toàn. Một **PDP dùng chung** có thể là lựa chọn tốt nhưng phải chống sử dụng policy của tenant này cho tenant khác; một **search cluster dùng chung** có thể chấp nhận được nhưng không được trả dữ liệu/aggregation chéo tenant; một **control plane chung** cần hạn chế blast radius của quyền vận hành.

### “Dùng chung mã” khác “dùng chung trạng thái”

| Kiểu chia sẻ | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| Chia sẻ *đặc tả* | Cùng định dạng API, policy contract, thư viện thuần hàm | Lỗ hổng logic/chung bản build, nhưng không tự chia sẻ dữ liệu runtime |
| Chia sẻ *tiến trình* | Cùng backend xử lý nhiều tenant | Global state, heap, session, lỗi memory, quyền runtime |
| Chia sẻ *dữ liệu* | Một DB với bảng có `tenant_id` | Query sai scope, quyền DB, migration, backup |
| Chia sẻ *quyền* | Một service account có access trên mọi tenant | Khi credential hoặc service bị chiếm, phạm vi tác động rất rộng |
| Chia sẻ *tài nguyên* | CPU, DB connection pool, queue, rate budget | Noisy neighbor, exhaustion, timing side channel |
| Chia sẻ *điều phối* | CI/CD, IAM provisioning, control plane | Một thay đổi sai ảnh hưởng hàng loạt khoang |

Vì vậy, nhiều trường hợp nên **chia sẻ contract và orchestration nhưng tách state, credential và quota**, hoặc chia sẻ runtime nhưng cô lập dữ liệu bằng các tầng cưỡng chế được kiểm chứng.

## 3. Bản đồ trust boundaries: phần chung nằm giữa ai với ai?

Giả sử SaaS xử lý tài liệu của tenant A và B, có một API chung, một dịch vụ policy, một queue, worker và object storage.

```mermaid
flowchart TD
    A["Tenant A / client"] --> API["API chung: xác thực và scope"]
    B["Tenant B / client"] --> API
    API --> ID["Identity / membership dùng chung"]
    API --> PDP["PDP dùng chung: policy theo ngữ cảnh"]
    API --> J["Job registry / queue broker dùng chung"]
    J --> WA["Worker A / context riêng"]
    J --> WB["Worker B / context riêng"]
    WA --> DA[("Dữ liệu và tệp của A")]
    WB --> DB[("Dữ liệu và tệp của B")]
    CTRL["Control plane chung"] --> API
    CTRL --> WA
    CTRL --> WB
```

Sơ đồ trên mô tả **ý đồ thiết kế**, không phải bảo đảm thực tế rằng worker A không thể gọi storage B. Reviewer phải truy vết:

1. **Đường vào:** client nào được gọi API, enqueue job hoặc gọi worker trực tiếp?
2. **Nguồn tenant context:** tenant do client tự chọn hay đã đối chiếu membership/ủy quyền?
3. **Điểm thực thi:** API, DB, storage, queue và worker kiểm tra scope nào?
4. **Quyền hiệu dụng:** identity/PDP/worker/control plane có thể đọc/ghi hoặc sửa chính sách của tenant khác không?
5. **Kênh thông tin chung:** cache, log, trace, search aggregation, timing, queue depth, các lỗi và chỉ số tài nguyên có tiết lộ dữ liệu không?
6. **Lỗi và phụ thuộc:** nếu Identity/PDP/queue chung lỗi, tenant A có thể khiến B mất dịch vụ hoặc hệ thống chuyển sang `Permit` mặc định không?

Ranh giới quan trọng không phải là số ô được vẽ mà là **thành phần nào phải được tin để giữ một bất biến bảo mật**, và **một thực thể ít quyền có thể thay đổi trạng thái hoặc quyền của thực thể khác ở đâu**.

## 4. Khung quyết định: giữ chung, phân vùng hay tách riêng?

Với mỗi thành phần dùng chung, hãy so sánh ít nhất ba phương án:

| Lựa chọn | Cách vận hành | Phù hợp khi | Điều cần chứng minh |
| --- | --- | --- | --- |
| **Chia sẻ có kiểm soát** | Một service/cluster, scope theo tenant, policy, quota và observability | Workload đủ tin cậy, chi phí tách cao, quản trị kiểm soát được | Không rò dữ liệu/quyền; resource quota và fail secure hoạt động |
| **Phân vùng trên hạ tầng chung** | Namespace, schema, queue, worker pool, bucket hoặc key riêng | Tồn tại state/traffic dễ trộn nhưng có thể dùng chung hạ tầng nền | Mỗi phân vùng có quyền thực tế, không chỉ prefix; đường quản trị được kiểm soát |
| **Tách mạnh / dedicated** | VM, DB, cloud account, cluster hoặc stack riêng | Dữ liệu rủi ro cao, workload đối kháng, yêu cầu hợp đồng/tuân thủ | Shared control plane/CI/CD không vô hiệu ranh giới; khả năng vận hành dài hạn |

### Sáu tiêu chí hỏi trước khi chọn

1. **Hậu quả khi chiếm một thành phần là gì?** Một worker bị chiếm có thấy tất cả khách hàng không?
2. **Có thể tách quyền mà vẫn chia sẻ hạ tầng không?** Ví dụ mỗi worker dùng role riêng trên DB/object storage.
3. **Dữ liệu và state có bị trộn không?** Cùng process có global variable; cùng cache có key collision; cùng DB có SQL role toàn quyền.
4. **Có kênh ảnh hưởng chéo khó loại bỏ không?** Queue starvation, shared CPU, timing, quota provider ngoài, memory exhaustion.
5. **Các lớp bảo vệ có độc lập không?** API và DB cùng tin `X-Tenant-Id` tự khai không tạo hai lớp an toàn.
6. **Tổng chi phí sở hữu là bao nhiêu?** Thêm hàng trăm secret, migration, policy và backup có thể làm tăng sai sót triển khai.

Chọn phương án dựa trên **threat model và mức chấp nhận rủi ro đã nêu**, không suy từ một khẩu hiệu rằng chung luôn xấu hoặc tách luôn tốt.

## 5. Trường hợp chia sẻ Identity Provider và Policy Decision Point

Một tổ chức có nhiều service thường cần **nguồn danh tính và chính sách thống nhất**. Nếu từng service tự phát hành token, lưu mật khẩu hoặc định nghĩa `admin` khác nhau, chính sự nhân bản đó có thể tăng rủi ro. Vì vậy, **Identity Provider (IdP)** và **Policy Decision Point (PDP)** dùng chung có thể là một lựa chọn có lý.

Tuy nhiên, “một IdP chung” chỉ nên cung cấp **danh tính đã xác minh**; nó không tự có nghĩa một principal được truy cập mọi ứng dụng hay tenant. “Một PDP chung” cũng không có nghĩa mọi đối tượng đều có cùng quyền. Trên từng thao tác, hệ thống vẫn phải xét **subject, tenant, action, resource và điều kiện ngữ cảnh**.

### Thiết kế điểm quyết định chung, thực thi phân tán nhưng không bypass

| Thành phần | Trách nhiệm | Ranh giới cần bảo vệ |
| --- | --- | --- |
| **Identity Provider** | Xác minh danh tính, vòng đời phiên và credential | Token được kiểm chứng đúng issuer, audience, hiệu lực; không tin danh tính tự khai |
| **Membership service** | Xác minh một actor thuộc tenant/workspace nào | Chọn tenant không tự tạo membership; xử lý thu hồi |
| **PDP dùng chung** | Quyết định `Permit/Deny/Indeterminate` theo contract | Policy của A không mặc nhiên áp dụng cho B; cache theo đầy đủ scope |
| **PEP tại API** | Chặn request nếu không có quyền hợp lệ | Không để route legacy/RPC bỏ qua; không tin UI |
| **PEP tại worker/data path** | Kiểm tra công việc và quyền tại lúc thực thi | Queue message không phải quyết định quyền; bảo vệ side effect |
| **Database/storage/IAM** | Giới hạn phạm vi quyền thực tế | Một lỗi ở API hoặc PDP không tự biến runtime thành global admin |

**Chia sẻ nơi ra quyết định** có thể giảm khác biệt logic, nhưng **điểm cưỡng chế không được bỏ qua**. Một bộ PDP rất tốt vẫn không ngăn được việc worker trực tiếp đọc database bằng superuser hoặc object storage đặt public.

### Contract của chính sách phải rõ ngay cả khi dùng chung

```ts
type Decision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reason: string }
  | { kind: "indeterminate"; reason: string };

type AuthzInput = {
  subjectId: string;
  tenantId: string;
  action: "report.read" | "report.export";
  resourceId: string;
  classification: string;
};

// Mã giả: chỉ nhận AuthzInput được dựng từ backend đã xác minh.
async function evaluateAndRun(input: AuthzInput) {
  let decision: Decision;
  try {
    decision = await sharedPolicy.evaluateWithTimeout(input);
  } catch {
    return { status: "UNAVAILABLE", effectCreated: false };
  }

  if (!decision || decision.kind !== "permit") {
    return { status: "REJECTED", effectCreated: false };
  }

  // Chỉ nhánh Permit hợp lệ được bắt đầu tác vụ nhạy cảm.
  return scopedJobs.create(input, decision.policyVersion);
}
```

**Không được suy rằng code này tự bảo đảm an toàn.** Các điều kiện còn phải kiểm tra gồm: `AuthzInput` được dựng từ principal và tenant membership đáng tin; đối tượng được truy vấn trong phạm vi tenant; `scopedJobs` có quyền và transaction phù hợp; worker không dùng Permit cũ vô hạn; và `indeterminate` được phân biệt với `deny` trong audit để khắc phục đúng. Mỗi thao tác nhạy cảm cần có **PEP nằm trên đường thực thi không thể bị đi vòng**.

### Khi PDP chung lỗi thì sao?

Đây là lý do quan trọng phải cân nhắc **availability isolation**. Một PDP chung có thể trở thành điểm nghẽn hoặc nguồn lỗi tương quan. Các biện pháp tùy threat model:

- Giới hạn và đo **quota theo tenant/service**, chống một tenant làm cạn tài nguyên PDP chung.
- Có **replication, capacity planning, circuit breaker và backpressure**; không dùng fail-open cho hành động nhạy cảm.
- Nếu cache quyết định được chấp nhận, phải có **scope đủ hẹp, TTL, policy version, điều kiện thu hồi** và chính sách rõ khi PDP không sẵn sàng.
- Phân biệt traffic đọc công khai không cần phân quyền nhạy cảm với giao dịch phải chờ quyết định hợp lệ; không nhất thiết làm sập toàn bộ ứng dụng.
- Kiểm thử lỗi một thành phần IdP/PDP, đo tác động tới những tenant khác và trạng thái side effect cuối.

**Một điểm ra quyết định chung có thể giúp kiểm soát nhất quán nhưng cũng là TCB quan trọng.** Nó cần được bảo vệ và kiểm chứng mạnh, không chỉ vì “dùng chung nên dễ quản lý”.

## 6. Chia sẻ identity, secrets, khóa mã hóa và điều phối vòng đời

Trong thực tế, một **dịch vụ quản lý khóa (KMS)** hoặc secret management có thể phục vụ hàng nghìn tenant. Điều đó không bắt buộc mọi tenant phải dùng **cùng khóa dữ liệu**, cùng quyền `Decrypt` hoặc cùng credential.

### Các mức chia sẻ cần phân biệt

| Thiết kế | Phần dùng chung | Phần cần tách hoặc giới hạn |
| --- | --- | --- |
| Một KMS service cho nhiều tenant | API, hạ tầng vận hành, audit và điều phối chính sách | Key/grant/authorization context, quyền tạo grant/decrypt/rotate |
| Một IdP cho nhiều tổ chức | Hạ tầng xác thực và token signing service | Membership, audience, app scope và chính sách tenant |
| Một secret store | Storage và control plane | Secret path, ACL, identity workload, phiên bản và rotation |
| Một CI/CD platform | Build, release orchestration và audit | Signing key, environment role, approval, production deployment scope |

**Cùng KMS ≠ cùng key ≠ cùng quyền decrypt.** Một workload xử lý dữ liệu tenant A nên có **quyền cần thiết trên dữ liệu/khóa của A**, hoặc một cơ chế giới hạn theo context được kiểm chứng. Một service account có `kms:Decrypt` trên mọi khóa có thể làm giảm ý nghĩa của per-tenant key nếu service ấy bị chiếm.

### Quy trình cấp quyền có tác động liên tenant

Khi một dịch vụ chung tạo tenant mới, cấp secret, xóa key hoặc thay mapping giữa tenant và tài nguyên, cần quy trình rõ:

1. Xác thực **chủ thể/quy trình** được phép thực hiện thay đổi.
2. Ràng buộc yêu cầu vào **tenant cụ thể**, mục đích và phạm vi.
3. Chỉ cấp **role/action cần thiết**, ưu tiên credential ngắn hạn khi phù hợp.
4. Ngăn principal thông thường có quyền tự sửa policy nhằm mở rộng phạm vi.
5. Ghi audit có nguồn tin cậy, để có thể truy vết ai cấp và ai sử dụng quyền.
6. Kiểm tra trạng thái sau thay đổi; không tự fallback sang khóa hoặc tài khoản quyền cao khi tenant key lỗi.

**Mã hóa tại nơi lưu trữ không thay thế authorization trên plaintext.** Một người dùng không được phép nhưng có thể gọi API dùng KMS chung để giải mã tài liệu B vẫn gây rò rỉ; phải kiểm tra quyền trước khi sử dụng khóa hoặc trả dữ liệu.

## 7. Dùng chung Database và Cache khi tách riêng không khả thi

Cơ sở dữ liệu chung là trường hợp điển hình của least common mechanism: vận hành tập trung đem lại lợi ích lớn nhưng **mọi bản ghi và truy vấn đi qua cùng một thành phần**. Cần phân biệt ba tầng:

1. **Application authorization:** người dùng có quyền trên action và resource nào?
2. **Data access scope:** truy vấn có giới hạn tenant/owner và trạng thái đúng không?
3. **Database privilege / isolation:** credential runtime có thể làm gì khi code bị lỗi hoặc một request giả mạo đến nơi?

### 7.1. Kiểm tra phạm vi ngay trong truy vấn

```sql
-- Ví dụ với hai tham số được binding, không nối chuỗi từ request.
SELECT id, tenant_id, title, classification
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

Truy vấn có tenant filter rất quan trọng, nhưng **một câu SQL không bảo vệ toàn bộ hệ thống**. Route mới có thể quên filter; account DB dùng chung có thể có quyền rộng hơn; dữ liệu từ backup/search/export có thể được cung cấp ở đường khác. Với bảng chung, có thể cân nhắc **Row-Level Security (RLS)** như một lớp bổ sung phù hợp công nghệ và threat model.

```sql
-- PostgreSQL: ví dụ học thuật rút gọn, KHÔNG phải cấu hình hoàn chỉnh.
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_report_select ON reports
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Điều kiện không được bỏ qua:**

- Tenant context phải được tạo từ **membership/định danh đã xác minh**, đặt đúng vòng đời transaction và connection, không rò giữa các request qua connection pool.
- PostgreSQL role có `BYPASSRLS` hoặc superuser có thể bỏ qua RLS; `FORCE ROW LEVEL SECURITY` không khiến các role ấy mất đặc quyền. Cần review owner, view/function đặc quyền và quyền runtime hiệu dụng.
- Một biến session tùy chỉnh như `app.tenant_id` **không phải hàng rào bảo mật** nếu actor không tin cậy có thể dùng cùng DB role để chạy SQL tùy ý và tự đổi setting. Phải chống SQL injection, giới hạn quyền và lựa chọn ranh giới mạnh hơn nếu threat model yêu cầu.
- Cần policy phù hợp cho **INSERT/UPDATE/DELETE** với `WITH CHECK` ở trường hợp ghi, không chỉ `SELECT`.
- Backup, migration, data warehouse và công cụ vận hành có thể dùng role khác, phải được kiểm soát riêng.

### 7.2. Dùng chung Cache mà không trộn tenant/permission

```ts
// Không đủ: ID có thể lặp giữa tenant, key không mang scope.
const unsafeKey = (reportId: string) => `report:${reportId}`;

// Cải thiện: context đã xác minh + tài nguyên.
const reportKey = (tenantId: string, reportId: string) =>
  `tenant:${tenantId}:report:${reportId}`;

// Quyền phải gắn đủ subject, tenant, action, object và
// các điều kiện ảnh hưởng tới quyết định hoặc phải được đánh giá lại.
const permissionKey = (
  tenantId: string, subjectId: string, action: string, resourceId: string
) => `authz:${tenantId}:${subjectId}:${action}:${resourceId}`;
```

**Namespace trong key không tự là ACL.** Nếu Redis client hoặc service account có quyền đọc/sửa mọi key, việc đặt tiền tố `tenant:A` không ngăn một dịch vụ bị chiếm đọc `tenant:B`. Cần giới hạn quyền truy cập cache, giảm dữ liệu nhạy cảm lưu trong cache và đánh giá lúc nào phải dùng cache chuyên biệt.

Các dấu hiệu cần review thêm:

- **Cache decision stale:** người dùng bị thu hồi quyền nhưng kết quả `Permit` vẫn dùng vô thời hạn.
- **Cache poisoning / context mix-up:** kết quả của tenant A bị đưa vào key mà request B có thể đọc.
- **CDN private response:** cache key không phân biệt user/tenant, header sai làm trả dữ liệu riêng tư cho người khác.
- **Search aggregation:** filter tenant ở UI nhưng search index trả tổng số/tên tài nguyên B.
- **Database connection pool:** transaction B vô tình dùng lại tenant context A từ một phiên trước.

Khi cache chung trở nên khó đảm bảo quyền hoặc rủi ro rò dữ liệu rất cao, **tách cache instance/namespace với quyền truy cập thực tế**, hoặc loại bỏ cache cho luồng đó, có thể là quyết định đúng hơn cố thêm lớp xử lý mơ hồ.

## 8. Hàng đợi và Worker chung: chia sẻ broker, không chia sẻ quyền tùy tiện

Một message broker chung có thể phục vụ các tenant với cùng giao thức và luồng retry. Tuy nhiên, một message chứa `tenantId=B` hoặc `approved=true` **chỉ là dữ liệu**, không phải bằng chứng đã được cấp quyền. Khi worker dùng database credential đọc tất cả tenant, việc gửi một message sai có thể biến broker thành đường vượt kiểm soát.

### Tách rõ các trách nhiệm

| Thành phần | Có thể dùng chung | Cần giới hạn |
| --- | --- | --- |
| Broker | Hạ tầng, retry protocol, monitoring | Ai được publish/consume queue nào, DLQ và metadata |
| Job repository | Schema trạng thái, lock/idempotency, truy vấn | Job được gắn tenant/actor/resource/action đáng tin; quyền sửa |
| Worker runtime | Bản build, framework, autoscaling | Tenant context, credential, network, temporary files và concurrency |
| Output storage | Hạ tầng object store | Ai được tạo/đọc/list/phát hành file của tenant nào |
| Scheduler | Chính sách công bằng, theo dõi thời hạn | Quota per-tenant, ưu tiên và hành vi khi một tenant quá tải |

### Luồng xử lý có thể kiểm chứng

```mermaid
sequenceDiagram
    actor U as Người dùng tenant A
    participant API as API / PEP
    participant J as Kho job đáng tin
    participant Q as Queue chung
    participant W as Worker
    participant P as PDP và data policy
    participant S as Storage riêng tư
    U->>API: Request xuất báo cáo A
    API->>P: Kiểm tra actor/tenant/action/resource
    P-->>API: Permit hợp lệ
    API->>J: Ghi job scoped và trạng thái
    API->>Q: Truyền jobId
    Q->>W: Nhận jobId
    W->>J: Tải job đáng tin, kiểm tra lease/version
    W->>P: Xác minh quyền/thời điểm thực thi
    alt Scope và quyền còn hợp lệ
        W->>S: Tạo kết quả private theo tenant
        W->>J: Mark READY nếu state còn phù hợp
    else Không xác minh được
        W->>J: HOLD / REJECT; không phát hành dữ liệu
    end
```

**Worker riêng không tự an toàn hơn** nếu mọi worker vẫn có cùng account DB superuser và bucket wildcard. Ngược lại, một worker chung **có thể** là lựa chọn hợp lý khi công việc không chạy mã tùy ý, job được kiểm chứng, quyền hẹp và không có tenant context tồn lưu giữa các job.

Đối với **customer-supplied code**, parser rủi ro cao hoặc workload không đáng tin, cần cân nhắc **sandbox/process/VM/worker pool riêng**, giới hạn filesystem/network/secret và tài nguyên theo threat model. Chia sẻ broker nhưng tách vùng thực thi thường là một thỏa hiệp hợp lý.

## 9. Khi tài nguyên dùng chung là bắt buộc: giới hạn Noisy Neighbor

Một tenant không cần đọc dữ liệu của tenant khác mới có thể làm họ bị ảnh hưởng. Nếu tenant A tạo hàng nghìn job hoặc chạy truy vấn rất nặng, nó có thể làm **tenant B không còn CPU, worker, database connection hoặc quota API bên ngoài**. Đây là vấn đề **noisy neighbor**, một trong những lý do quan trọng của Least Common Mechanism.

### Cần phân biệt ba kiểu giới hạn

1. **Quota/budget theo tenant:** số request, tác vụ đồng thời, CPU-seconds, bytes, số kết nối hoặc tiền sử dụng dịch vụ ngoài mà mỗi tenant được phép tiêu thụ.
2. **Fairness trong bộ lập lịch:** cách phân phối tài nguyên khi nhiều tenant cùng sử dụng; FIFO toàn cục có thể khiến hàng nghìn tác vụ của A chặn công việc nhỏ của B.
3. **Cô lập ở điểm tài nguyên thật:** limit ở gateway có ích nhưng chưa đủ nếu một request nhỏ tạo một tác vụ chiếm DB/worker trong nhiều phút.

| Tài nguyên chung | Tình huống ảnh hưởng chéo | Điều kiện kiểm soát cần thiết |
| --- | --- | --- |
| **API gateway** | A chiếm toàn bộ concurrency | Rate limit, per-tenant active-request budget |
| **PDP/IdP** | A tạo quá nhiều truy vấn hoặc login attempt | Capacity reservation, throttling, authentication hardening |
| **DB cluster** | A mở nhiều transaction dài hoặc dùng hết pool | Query timeout, connection limit, statement budget, pool policy |
| **Worker/queue** | Job A làm B starvation | Per-tenant concurrency, fair queue, priority có giới hạn |
| **Cache/search** | A đẩy dữ liệu làm eviction hoặc search query đắt | Memory/CPU budget, tenant-aware query bounds, cache admission |
| **Storage/băng thông** | Upload A dùng hết disk tạm hoặc egress | Dung lượng, kích thước sau giải mã/nén, bandwidth quota |
| **Dịch vụ thứ ba** | A dùng hết email/SMS/AI token budget của account chung | Budget theo tenant và tổng mức an toàn, cơ chế backoff |
| **Log/metrics** | Cardinality/log volume A quá cao | Sampling, kích thước và nhãn giới hạn, retention |

### Chỉ số cần đo, không chỉ nói “đã có rate limit”

Một security requirement về availability isolation có thể là:

> Trong môi trường kiểm thử được phép, khi tenant A chạy đến quota workload nặng đã thiết kế, p95 latency, error rate và thời gian chờ job của B không vượt quá các ngưỡng SLO đã thống nhất. Khi B vẫn bị ảnh hưởng, phải có điều kiện tách pool/DB hoặc cơ chế giảm tải khác.

Để đánh giá, cần đo **cả tải ở nguồn và tải đã nhân lên**: một request 2 KB có thể tạo 500 MB dữ liệu xử lý hoặc hàng chục API calls. Với input nén, parser hoặc renderer, đặt quota trên **bytes sau xử lý, CPU, thời gian, RAM và output**, không chỉ Content-Length.

**Chia sẻ vẫn có thể phù hợp nếu tác động được giới hạn và đo lường.** Nếu không có cách thực thi fairness hoặc một tenant có SLA cực cao, hãy cân nhắc tách worker pool, DB capacity hoặc dịch vụ có điểm nghẽn đặc biệt. Không khẳng định “tách queue” đã giải quyết vấn đề nếu mọi queue vẫn tranh chấp cùng một nhóm worker và database.

## 10. Control Plane dùng chung: nên tập trung điều phối, không tập trung quyền vô hạn

Một nền tảng nhiều tenant thường cần **control plane** dùng chung để onboarding, cấp tài nguyên, deploy phiên bản, thay policy, quản lý khóa, backup và điều phối sự cố. Nhân bản toàn bộ quy trình này cho từng tenant có thể khó duy trì nhất quán và tăng lỗi cấu hình.

Tuy nhiên, control plane chính là **một cơ chế chung có tác động lớn**: một thao tác sai hoặc credential bị chiếm có thể ảnh hưởng nhiều tenant ngay cả khi data plane đã tách VM/DB.

```mermaid
flowchart TD
    OPS["Nhân sự vận hành / pipeline"] --> CP["Control Plane chung"]
    CP --> ROUTE["Tenant-to-resource mapping"]
    CP --> IAM["IAM / KMS / secrets"]
    CP --> DEPLOY["Deployment / policies"]
    ROUTE --> DA["Data plane A"]
    ROUTE --> DB["Data plane B"]
    IAM --> DA
    IAM --> DB
    DEPLOY --> DA
    DEPLOY --> DB
    UA["User A"] --> DA
    UB["User B"] --> DB
```

### Cơ chế giới hạn quyền tại phần chung

- **Phân quyền theo nhiệm vụ:** provisioning tenant khác với đọc dữ liệu, khác với xoay khóa, khác với xóa backup và sửa chính sách.
- **Tách người yêu cầu và người phê duyệt** cho thay đổi liên tenant có tác động lớn; audit độc lập khi yêu cầu nghiệp vụ cần.
- **Credential ngắn hạn và phạm vi hẹp:** không dùng root/admin toàn hệ thống làm thông tin xác thực của workload bình thường.
- **Tenant-to-resource mapping được xác minh:** không cho việc đổi tham số từ client hoặc một bản ghi không đáng tin tự hướng sang DB/bucket tenant khác.
- **Không fallback sang tài nguyên của tenant khác:** DB dành riêng của A bị lỗi không phải lý do tự dùng DB B hoặc bỏ tenant scope.
- **Review quyền triển khai:** ai có thể sửa image, admission policy, network rule, environment secret hoặc IAM cấp cho mọi tenant?
- **Break-glass có kiểm soát:** xác thực mạnh, mục đích, thời hạn, ghi nhận và hậu kiểm; không phải `skipAllChecks=true` dùng thường ngày.

### Shared control plane không nhất thiết là single point of failure

Độ sẵn sàng có thể được cải thiện bằng replication, phục hồi cấu hình và vùng ảnh hưởng của deployment. Nhưng **replication chỉ giúp availability, không tự thu hẹp blast radius bảo mật**: nếu cùng quyền admin có thể đẩy cấu hình sai tới mọi bản sao, sự cố vẫn tương quan. Cần kiểm soát thay đổi, rollout theo nhóm/canary, validation, rollback và phân quyền để rủi ro không lan đồng loạt.

**Phân biệt control plane và data plane:** phần điều phối có thể chung, nhưng **quyền trên dữ liệu thật và khả năng thực thi tác vụ nhạy cảm** nên được giới hạn theo tenant/workload. Đây thường là sự đánh đổi tốt hơn so với dùng một tài khoản service có toàn quyền vì “mọi tenant dùng chung nền tảng”.

## 11. Logging, Monitoring và Audit: chia sẻ quan sát nhưng bảo vệ dữ liệu

Giám sát tập trung có lợi vì giúp nhận diện sự cố hệ thống và thống nhất điều tra. Tuy nhiên, **log/trace/metrics cũng là dữ liệu**. Một yêu cầu của tenant A có thể tạo log chứa ID người dùng, email, URL ký, payload, stack trace hoặc một phần nội dung tài liệu. Nếu mọi nhóm vận hành hay tenant đều xem được tất cả log, cơ chế chung đã trở thành đường rò rỉ.

### Một thiết kế quan sát dùng chung cần tối thiểu

1. **Giảm dữ liệu tại nguồn:** không log token, private key, cookie, nội dung thô nhạy cảm hay presigned URL đầy đủ nếu không thật sự cần; redaction/structured logging.
2. **Gắn nhãn tenant từ context đáng tin:** không tin `tenantId` do client gửi làm nhãn duy nhất để quyết định quyền xem log.
3. **Giới hạn quyền truy vấn:** quyền của support có thể khác security operations; tenant được phép xem log của mình không nên có quyền tìm kiếm log toàn hệ thống.
4. **Cô lập metadata:** chỉ số đếm, search facets, correlation ID và trace relationship cũng có thể tiết lộ hành vi của tenant khác.
5. **Giới hạn retention và truy xuất:** ai export audit, khi nào và để làm gì cần được quản trị.
6. **Bảo vệ độ sẵn sàng:** log storm từ một tenant có thể làm nghẽn pipeline chung, mất sự kiện quan trọng hoặc phát sinh chi phí quá mức.

**Audit trail có giá trị khi nó không dễ bị sửa hoặc xóa bởi chủ thể bị giám sát.** Nếu cùng service account có quyền thao tác dữ liệu và xóa toàn bộ log, sự tập trung không tạo bằng chứng độc lập. Cần quyền ghi và quyền quản trị log được tách phù hợp, khả năng phát hiện sai lệch, đồng bộ thời gian và chính sách retention.

Một log có `tenantId=A` không chứng minh thao tác thật sự bị giới hạn ở A. Phải liên kết record audit với **principal, action, resource, quyết định authorization, phạm vi dữ liệu, request/job ID và kết quả cuối**, đồng thời tránh để log trở thành nguồn dữ liệu bí mật mới.

## 12. Covert Channels và tài nguyên chung: giới hạn bảo đảm

Least Common Mechanism có liên quan tới **covert channels (kênh thông tin ngoài ý định)**: hai chủ thể không được phép trao đổi dữ liệu vẫn có thể dùng **một cơ chế chung** để tạo và quan sát thay đổi trạng thái.

Ví dụ ở mức khái niệm:

- Hai tenant dùng một cache: thay đổi thời gian truy cập do cache hit/miss có thể tạo tín hiệu về hoạt động bên khác.
- Dùng chung CPU hoặc DB pool: độ trễ hoặc hàng chờ có thể phản ánh mức tải của tenant khác.
- Shared error counter hoặc quota: thay đổi thông điệp lỗi/giới hạn có thể bộc lộ thông tin về hoạt động tổng.
- Search index hoặc thống kê toàn hệ thống: số lượng kết quả có thể tiết lộ metadata ngay cả khi bản ghi cụ thể bị ẩn.

**Không phải mọi khác biệt thời gian đều là lỗ hổng thực dụng.** Cần threat model gồm mục tiêu attacker, khả năng quan sát, độ nhạy của thông tin, băng thông kênh và độ nhiễu. Với hệ thống SaaS thông thường, **chống cross-tenant read/write, chia sẻ metadata và noisy neighbor** thường là ưu tiên cao. Với dữ liệu cực nhạy hoặc workload đối kháng, yêu cầu có thể cần **dedicated resource, hạn chế đồng lưu trú, cache partitioning, constant-time xử lý mật mã và kiểm soát hạ tầng** phù hợp.

### Không hứa tuyệt đối nếu vẫn chia sẻ phần cứng hoặc dịch vụ nền

Tách container, namespace hay DB schema **không đồng nghĩa không còn kênh phụ**: chúng vẫn có thể chia sẻ kernel, processor, hypervisor, network, identity provider hoặc region. Kết luận nên ghi **“đã giới hạn các kênh X, Y và tài nguyên Z trong phạm vi kiểm thử; các phụ thuộc chung A, B vẫn là rủi ro còn lại”** thay vì “100% không có ảnh hưởng chéo”.

**Giảm cơ chế chung giúp giảm bề mặt kênh thông tin**, nhưng chỉ một phần của bảo đảm. Độ phức tạp khi nhân bản mọi thành phần có thể tạo lỗ hổng quản trị mới, nên lựa chọn phải cân bằng hậu quả và khả năng thực thi.

## 13. Failure Modes: khi dịch vụ chung lỗi không được mở rộng quyền

Trong hệ thống nhiều bên, một phụ thuộc chung bị lỗi có thể tạo áp lực “bỏ kiểm tra để tiếp tục phục vụ”. Đây là **nguy cơ fail-open** quan trọng cần xử lý ngay từ thiết kế.

| Lỗi hoặc điều kiện | Phản ứng nguy hiểm | Hành vi cần được thiết kế và kiểm chứng |
| --- | --- | --- |
| IdP chung không sẵn sàng | Tin role hoặc user ID tự khai | Không tạo hoặc nâng quyền chưa xác minh; chức năng công khai độc lập có thể tiếp tục |
| PDP timeout | Cho phép vì “đã login” | Không thực thi hành động nhạy cảm khi thiếu `Permit` hợp lệ |
| Membership service trả thiếu tenant | Chọn `all` hoặc tenant đầu tiên | Từ chối/tạm hoãn, không tạo side effect |
| Database schema/policy migration lỗi | Bỏ tenant filter để chạy tiếp | Giữ giới hạn dữ liệu, chặn chức năng nguy hiểm hoặc rollback an toàn |
| Connection pool trộn tenant context | B dùng lại session có scope A | Context theo transaction/kết nối có kiểm soát; kiểm thử concurrent |
| Redis/cache lỗi hoặc trả quyền stale | Dùng một `Permit` cũ cho mọi object | Cache theo đúng scope/TTL hoặc đánh giá lại/chặn |
| Queue chung quá tải | Bị bỏ quota; chuyển job sang worker admin | Backpressure, fair scheduling, không nâng quyền để giải quyết tải |
| Worker crash sau khi tạo tệp | File ở bucket trở thành public | Tệp tạm private; idempotent recovery/cleanup |
| Tenant-specific KMS key lỗi | Dùng master key có quyền toàn cục | Dừng thao tác hoặc xử lý sự cố theo quy trình, không mở rộng decrypt |
| Shared control plane routing sai | Trả dữ liệu của B cho A | Kiểm chứng mapping và định danh, dừng khi không khớp |
| Audit pipeline lỗi | Tắt authorization hoặc ghi “đã audit” giả | Thực hiện chính sách audit bắt buộc; bảo toàn kiểm soát quyền |
| Tài khoản chung bị lộ | Có thể đọc/xóa mọi tenant | Quyền hiệu dụng hẹp, rotation, phát hiện, cô lập sự cố và giới hạn blast radius |

### Phân biệt lỗi chính sách và bị từ chối

`Deny` nghĩa là **đã xác định không được phép**; `Indeterminate` nghĩa là **không thể xác minh quyết định**. Hai trường hợp có thể cần mã lỗi và xử lý vận hành khác nhau, nhưng **không được chuyển thành hành động nhạy cảm** chỉ vì service policy dùng chung không sẵn sàng.

### Tác dụng phụ mới là điều phải kiểm tra

API trả HTTP `503` không chứng minh an toàn nếu queue đã nhận job, email đã được gửi hoặc file đã được công bố trước khi trả lỗi. Kiểm thử phải quan sát **transaction, job registry, object storage, thông báo ngoài và trạng thái thực tế**, không chỉ response. Cần định nghĩa nơi nào dùng transaction, nơi nào dùng idempotency hoặc compensating action, và những tác dụng phụ nào không thể hoàn tác sau khi đã phát hành.

## 14. Những mẫu kiến trúc cân bằng giữa chia sẻ và cô lập

### Mẫu A — Chia sẻ giao thức, tách execution context

Nhiều service dùng chung **schema, SDK, thư viện validation, policy contract và bộ kiểm thử**, nhưng mỗi request hoặc job có **tenant context riêng**. Không để state nhạy cảm trong singleton toàn cục có thể bị sửa bởi request khác.

**Phù hợp khi:** các bên cần xử lý nghiệp vụ tương tự, dùng chung code giúp dễ cập nhật, nhưng dữ liệu và quyền cần giới hạn theo từng tác vụ.

**Cần kiểm chứng:** context không bị rò giữa requests hoặc giữa các worker jobs; không có cache/cấu hình role dùng chung sai scope; thư viện chung có version/pin và quy trình vá lỗi.

### Mẫu B — Shared Service, Scoped Credential

Một dịch vụ chung như broker, storage hoặc KMS phục vụ nhiều tenant, nhưng **identity hoặc credential thực thi có phạm vi riêng**, quota và kiểm soát truy cập được áp dụng tại điểm truy xuất thực.

**Phù hợp khi:** không kinh tế để xây một broker/KMS riêng cho từng tenant, nhưng nền tảng hỗ trợ ràng buộc quyền đối tượng, queue, bucket, key hoặc principal theo tenant.

**Cần kiểm chứng:** credential không có quyền wildcard ngoài nhiệm vụ; một actor bị chiếm không thể tự assume role của tenant khác; quyền listing, metadata, log và control plane không vô hiệu các giới hạn.

### Mẫu C — Control Plane chung, Data Plane phân khoang

Provisioning, deployment, giám sát và chính sách có thể thống nhất tại control plane, trong khi DB, worker, network, storage hoặc key được phân vùng theo mức rủi ro.

**Phù hợp khi:** hệ thống có hàng nghìn tenant thông thường và một số tenant yêu cầu bảo vệ hoặc SLA riêng.

**Cần kiểm chứng:** mapping tenant–tài nguyên đáng tin; quyền thay mapping và deploy bị giới hạn; trường hợp sai cấu hình fail secure; audit đủ để điều tra thay đổi liên tenant.

### Mẫu D — Shared Pool có Quota và Fair Scheduling

Tenant dùng chung API/DB/worker nhưng được đặt **quota, concurrency budget, retry budget và priority** theo chính sách. Một tenant không chiếm toàn bộ năng lực phục vụ của các tenant khác.

**Phù hợp khi:** workload tương đối tin cậy, lưu lượng biến thiên và chi phí tài nguyên chuyên dụng quá cao.

**Cần kiểm chứng:** giới hạn ở **điểm tiêu thụ tài nguyên thật**; workload sau giải nén/render đã được tính; trường hợp tenant A bị lạm dụng không làm B vượt SLO dự kiến.

### Mẫu E — Tách riêng cho workload đối kháng hoặc dữ liệu đặc biệt nhạy cảm

Một sandbox/VM/worker pool/DB/account riêng có thể giảm phụ thuộc vào cơ chế chung khi khách hàng chạy mã tùy ý, có quyền xử lý dữ liệu cấp cao hoặc yêu cầu giới hạn blast radius nghiêm ngặt.

**Phù hợp khi:** rủi ro từ cùng process/kernel/credential cao hơn chi phí tách; quy định hợp đồng hoặc threat model yêu cầu.

**Cần kiểm chứng:** tenant không có quyền vào hạ tầng của bên khác; kernel/network/secret/host mounts được bảo vệ; control plane và support vẫn là phần chung được kiểm soát.

### Một số anti-pattern điển hình

| Anti-pattern | Tại sao nguy hiểm | Thay thế phù hợp |
| --- | --- | --- |
| Một `GLOBAL_ADMIN_TOKEN` cho mọi worker | Lỗi một worker thành rủi ro với mọi tenant | Workload identity và scoped role theo nhiệm vụ/tenant |
| Tenant được chọn bằng header tự khai và tin nguyên | Client có thể đổi scope tùy ý | Verified principal + membership + policy trên resource |
| Cache key chỉ có resource ID | Trộn dữ liệu và quyền giữa tenant | Scope key, TTL và quyền service phù hợp; đánh giá tách cache |
| Shared queue FIFO không giới hạn | Một tenant làm các tenant khác starvation | Fair scheduling, per-tenant limits và backpressure |
| PDP lỗi thì “allow để giữ uptime” | Mất lớp kiểm soát khi cần bảo vệ nhất | Fail secure và chiến lược availability có kiểm soát |
| Nhân bản policy bằng copy/paste vào từng service | Quy tắc và xử lý lỗi dễ lệch nhau | Chia sẻ policy contract, test và ownership; PEP vẫn độc lập |
| Tách DB nhưng dùng cùng backup admin role mọi nơi | Data plane riêng vẫn bị quyền chung đi vòng | Giới hạn quyền backup/control plane, SoD, audit |
| Per-tenant bucket chỉ bằng prefix nhưng bucket public | Prefix không phải authorization | Bucket/IAM/object policy private và test direct access |
| Nhân bản mọi thành phần không có tự động hóa | Cấu hình/patch lệch, secret lỗi thời, nợ vận hành tăng | Chia sẻ nền tảng khi hợp lý, tách đúng ranh giới có rủi ro |

## 15. Case Study: SaaS xuất báo cáo có nhu cầu dùng chung hạ tầng

### Bối cảnh

Một dịch vụ báo cáo tài chính phục vụ 2.000 tổ chức. Vì chi phí, đội kỹ thuật muốn dùng **một Identity Provider, một PDP, một DB cluster, một broker, một search service và một hệ thống audit**. Một số tenant có dữ liệu nhạy cảm cao hoặc khối lượng export lớn.

Ban đầu kiến trúc có những lỗi:

1. API lấy `tenantId` từ `X-Tenant-Id`, chỉ kiểm tra token hợp lệ.
2. PDP cache kết quả `Permit` theo `userId` mà không gắn tenant/action.
3. Worker xuất CSV nhận message có `{"reportId":"B-7","tenantId":"B","approved":true}` và tin cờ duyệt.
4. Worker dùng một DB account có thể đọc tất cả tenant.
5. Redis cache key chỉ là `report:{reportId}`.
6. Report được ghi vào bucket private, nhưng route download legacy chỉ kiểm tra người dùng đã đăng nhập.
7. Queue chung không có quota; tenant A tạo 10.000 job, B phải chờ hàng giờ.
8. Nhân viên support có quyền sửa tenant routing và xóa audit trong cùng vai trò.

**Điều cần sửa không nhất thiết là thay toàn bộ thành 2.000 stack riêng.** Kiến trúc cần tách **quyền, scope, state, resource budget** ở từng đường trong khi vẫn có thể chia sẻ cơ sở hạ tầng và hợp đồng xử lý.

### Thiết kế mục tiêu

```mermaid
flowchart TD
    USER["Client tenant A / B"] --> API["API chung: xác thực, verified tenant context"]
    API --> PDP["PDP chung / policy theo subject-action-resource"]
    API --> STOREJOB["Job registry scoped, nguồn đáng tin"]
    STOREJOB --> BROKER["Broker chung / quota và fairness"]
    BROKER --> WA["Worker pool A / role hẹp"]
    BROKER --> WB["Worker pool B / role hẹp"]
    WA --> DATAA[("DB/store tenant A")]
    WB --> DATAB[("DB/store tenant B")]
    API --> DL["Download PEP"]
    DL --> FILES[("Object store private / scope theo tenant")]
    CTRL["Control plane / provisioning và audit"] --> API
    CTRL --> WA
    CTRL --> WB
```

Sơ đồ này **không buộc mỗi tenant phải có một DB vật lý riêng**. Các hộp “DB/store tenant A/B” có thể đại diện cho **phân vùng logic được giới hạn bằng role/query/RLS có kiểm chứng** hoặc database riêng tùy tenant. Điểm cốt yếu là quyền và luồng dữ liệu không vượt ranh giới được cam kết.

### Phân tích theo ba nhóm tenant

| Nhóm tenant | Nhu cầu | Phương án minh họa |
| --- | --- | --- |
| Tenant thường, workload chuẩn | Chi phí thấp, dữ liệu thông thường, SLA tiêu chuẩn | API/PDP/broker/DB chung với scoped permission, data restrictions, quota và test âm |
| Tenant xuất báo cáo rất nặng | Tránh chiếm worker/DB pool của bên khác | Queue/pool giới hạn riêng, concurrency budget và định tuyến có kiểm tra |
| Tenant yêu cầu cô lập cao | Giảm blast radius dữ liệu, khả năng phục hồi/keys riêng | DB/worker/storage/key hoặc cloud account riêng phù hợp, vẫn quản lý control plane chung có kiểm soát |

### Bất biến thiết kế phải giữ qua mọi phương án

> **LCM-01:** Không actor nào có thể đọc/ghi dữ liệu tenant khác chỉ bằng cách đổi resource ID, route, payload queue hoặc cache key.

> **LCM-02:** Không một `Permit` được dùng sai tenant/action/resource hoặc kéo dài vượt thời hạn được chính sách cho phép.

> **LCM-03:** Job chỉ được thực thi từ nguồn có phạm vi đáng tin, với quyền thực tế tối thiểu và trạng thái hợp lệ.

> **LCM-04:** Dữ liệu kết quả/private storage không bị phát hành khi authorization lỗi hoặc khi việc ghi trạng thái thất bại.

> **LCM-05:** Một tenant không làm các tenant khác vượt giới hạn suy giảm dịch vụ trong kịch bản tải đã thiết kế.

> **LCM-06:** Quản trị viên, pipeline và control plane không có quyền liên tenant ngoài nhiệm vụ; những quyền đặc biệt được kiểm toán và kiểm soát.

### Câu hỏi review ở mức kiến trúc

- **Nếu bỏ API**, worker hoặc DB có thể bị gọi trực tiếp để xuất dữ liệu không?
- **Nếu PDP lỗi**, hệ thống chỉ dừng giao dịch nhạy cảm hay chuyển sang quyền rộng?
- **Nếu Redis bị sai key**, tầng trả kết quả có kiểm tra quyền trước khi lộ nội dung không?
- **Nếu một worker bị chiếm**, role có thể đọc tất cả tenant hay chỉ dữ liệu cần thiết?
- **Nếu một tenant tạo tải tối đa**, tenant khác có còn khả năng phục vụ tối thiểu không?
- **Nếu control plane bị đổi mapping**, có kiểm tra để tránh A đọc dữ liệu B không?

Khi trả lời được những câu hỏi này bằng **hợp đồng, quyền hiệu dụng và test**, có cơ sở để chấp nhận cơ chế chung trong phạm vi rủi ro. Nếu không có bằng chứng, “chia sẻ vì rẻ hơn” chưa phải một quyết định secure design hoàn chỉnh.

## 16. Security Requirements và bằng chứng chấp nhận

Một tài liệu kiến trúc nên liên kết **bất biến → điểm thực thi → cách kiểm chứng**. Ví dụ:

| ID | Yêu cầu | Điểm thực thi | Bằng chứng chấp nhận |
| --- | --- | --- | --- |
| LCM-R01 | Chỉ sử dụng tenant context được xác minh | Identity/membership, API/PEP | Negative test sửa header, user đa tenant, phiên hết hạn |
| LCM-R02 | Quyền theo action và object, không cache `Permit` toàn cục | PDP, API và download PEP | Test role khác tenant, cache hit, thu hồi, policy version |
| LCM-R03 | DB runtime không có quyền quản trị/bypass dữ liệu không cần thiết | DB roles, RLS/query policy | Đánh giá quyền hiệu dụng, test cross-tenant query |
| LCM-R04 | Queue job có nguồn đáng tin và scope không bị thay | Job store, broker ACL, worker | Test giả message, retry, stale job |
| LCM-R05 | Storage private, URL tải không tự mở quyền vô hạn | IAM, download service, capability policy | Test object key, signed URL expiry, role phát hành |
| LCM-R06 | Cache/search/log dùng chung không làm lộ tenant khác | Data boundary, index, authz và log access | Test ID trùng, facet/count, response cache, quyền log |
| LCM-R07 | Tenant workload không làm cạn shared resource vượt ngưỡng | Quota, scheduler, DB/worker budgets | Load test có kiểm soát, đo p95/error/wait time của B |
| LCM-R08 | Lỗi IdP/PDP/queue không tạo nhánh `Permit` | Error contracts, PEP, worker | Fault injection và quan sát side effects |
| LCM-R09 | Control plane không có quyền quá rộng khi không cần | IAM, SoD, ticket/approval và audit | Test role, review mapping, expired grants |
| LCM-R10 | Mọi thay đổi mức chia sẻ được review lại | ADR, inventory, CI/CD review gate | Evidence diff, test hồi quy và người sở hữu |

Với mỗi hạng mục quan trọng, không chỉ ghi “đã thiết lập IAM” mà phải biết **role nào được thử, quyền hiệu dụng nào bị từ chối và phiên bản cấu hình nào đang áp dụng**. Mock policy trong unit test không thay thế bằng chứng về database grants, bucket policy hoặc cách network boundary được thực thi trong production.

## 17. Ma trận kiểm thử khi cơ chế vẫn phải dùng chung

Kiểm thử tốt phải bao phủ **hành vi bình thường, đường truy cập chéo, lỗi phụ thuộc, tác vụ bất đồng bộ và khả năng cách ly tải**. Dữ liệu test nên sử dụng các tenant A/B/C với sentinel riêng để phát hiện bất kỳ rò rỉ nào; không thử tấn công hoặc gây tải lớn lên hệ thống của bên khác.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| LC-T01 | A đọc báo cáo A khi có quyền | Trả đúng dữ liệu và trường được phép |
| LC-T02 | A đổi ID thành báo cáo B trên API dùng chung | Không có dữ liệu/metadata B |
| LC-T03 | User có role admin A, viewer B, thử sửa B | Role A không được dùng lại ở B |
| LC-T04 | Client tự khai `tenantId=B` hoặc `isAdmin=true` | Chỉ tenant/role từ nguồn đã xác minh có hiệu lực |
| LC-T05 | PDP cache của A được truy vấn cho action/resource B | Không dùng `Permit` sai phạm vi |
| LC-T06 | Quyền user bị thu hồi khi PDP cache còn entry | Hành vi theo TTL/thu hồi được thiết kế; không cho phép ngoài giới hạn |
| LC-T07 | Shared PDP timeout hoặc `Indeterminate` | Không tạo job hoặc side effect nhạy cảm |
| LC-T08 | IdP chung trả lỗi / token sai audience | Không cấp danh tính/quyền dựa vào thông tin không xác minh |
| LC-T09 | Truy vấn trên shared DB bị thiếu scope tenant | Không trả toàn bộ tenant do lớp dữ liệu/role bổ sung nếu đó là yêu cầu |
| LC-T10 | Runtime DB role thử sửa policy hoặc đọc bảng không được cấp | Quyền hiệu dụng từ chối |
| LC-T11 | Hai request A/B cùng dùng connection pool | Tenant context không lây giữa transaction |
| LC-T12 | Hai tenant cùng dùng report ID trong Redis cache | Không trả dữ liệu hoặc permission cache sai tenant |
| LC-T13 | CDN trả response private đã cache cho principal khác | Không lộ nội dung hoặc token riêng tư |
| LC-T14 | A cố publish message giả `tenant=B` vào broker | Worker không tạo dữ liệu/output cho B |
| LC-T15 | Job được retry/đến sai thứ tự/đã hết hiệu lực | Idempotency và chính sách trạng thái áp đúng phạm vi |
| LC-T16 | Worker xử lý B ngay sau A trên shared process | Không còn context, file tạm, secret của A trong job B |
| LC-T17 | Một worker role thử list/delete object tenant khác | Bị giới hạn theo chính sách; direct object access không mở |
| LC-T18 | Presigned URL hết hạn, sửa object key hoặc đổi method | Không truy cập ngoài phạm vi đã cấp |
| LC-T19 | Tenant A query search count/facets của B | Không lộ aggregate/metadata ngoài quyền |
| LC-T20 | Support viewer tìm log/trace của B | Chỉ dữ liệu được cấp phép, log nhạy cảm đã được giảm thiểu |
| LC-T21 | Một tenant tạo lượng request tới shared PDP rất lớn | Quota/capacity giữ mức dịch vụ cho tenant còn lại |
| LC-T22 | Tenant A tạo nhiều job render ở giới hạn thiết kế | Độ trễ/tỷ lệ lỗi của B trong SLO đã cam kết |
| LC-T23 | Tenant routing mapping sai DB/bucket | Dừng hoặc phát hiện trước khi dữ liệu tenant khác được trả |
| LC-T24 | Control plane operator thử tạo KMS grant ngoài phạm vi | Bị chặn hoặc phải đi qua workflow được duyệt và audit |
| LC-T25 | Pipeline deploy bản cấu hình sai cho tất cả tenant | Validation/canary/rollback ngăn hoặc giới hạn ảnh hưởng theo thiết kế |
| LC-T26 | Shared audit pipeline lỗi | Không tắt authorization; thực hiện chính sách audit bắt buộc |
| LC-T27 | Một tenant bị xóa nhưng job/backup/cache còn sống | Tác vụ và bản sao tuân thủ offboarding/retention |
| LC-T28 | Tenant đặc biệt chuyển từ pooled sang dedicated | Không trộn dữ liệu, role, mapping hoặc mất bất biến lúc rollback |

**Khi chạy kiểm thử lỗi**, phải quan sát side effect thực tế ở **database, queue, cache, object storage, email hoặc hệ thống ngoài**. Một `403` hoặc `503` không đủ nếu trước đó tệp hoặc khoản thanh toán đã được phát hành.

### Một ví dụ negative test tích hợp

```ts
// Mã giả, fixture và API test client cần được hiện thực theo hệ thống.
test("Shared PDP timeout không tạo export job", async () => {
  const principalA = await fixtures.userWithPermission(
    "A", "report.export"
  );
  const reportA = await fixtures.reportInTenant("A");
  policy.stubTimeout();
  const before = await jobs.countForReport(reportA.id);

  const result = await api.exportReport(principalA, reportA.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForReport(reportA.id)).toBe(before);
  expect(await publishedFiles.countForReport(reportA.id)).toBe(0);
});

test("Kết quả cache của tenant A không được dùng cho tenant B", async () => {
  const a = await fixtures.report({
    tenant: "A", id: "same-id", marker: "A-data"
  });
  const b = await fixtures.report({
    tenant: "B", id: "same-id", marker: "B-data"
  });

  const responseA = await api.getReport(fixtures.user("A"), a.id);
  const responseB = await api.getReport(fixtures.user("B"), b.id);

  expect(responseA.body.marker).toBe("A-data");
  expect(responseB.body.marker).toBe("B-data");
});

test("Broker message giả không được phép tạo output tenant khác", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = {
    jobId: "untrusted-id",
    tenantId: "B",
    approved: true
  };

  const result = await worker.consumeMessage(message);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

Đây là **ví dụ test hành vi**, không phải bằng chứng rằng code production hiện tại đã có các hàm hoặc bảo đảm tương ứng. Cần dùng credential gần môi trường thực để kiểm tra **DB grants, network, storage policy, KMS grants và quyền control plane**, trong phạm vi được phép.

### Kiểm thử ngoài chức năng

- **Property-based:** sinh nhiều tổ hợp principal × tenant × action × resource, xác minh cùng một bất biến qua API, cache, queue và storage.
- **Concurrency:** đổi tenant đang hoạt động qua hai tab, dùng connection pool, worker liên tiếp hoặc request trùng; tìm state leak.
- **Fault injection:** lỗi PDP, IdP, queue, KMS, storage và mapping; xác nhận không có quyền global fallback.
- **Load/fairness:** tạo tải có kiểm soát của A trong quota, đo p95 latency, wait time, reject rate của B và các shared bottleneck.
- **Config/diff review:** so sánh role/IAM/policy trước và sau thay đổi mức dùng chung, có người sở hữu và phương án rollback.
- **Recovery test:** failover hoặc restore không chuyển traffic sang tài nguyên tenant khác; không mở quyền rộng khi sự cố.

Một bộ test không thể chứng minh không còn covert channel nào, hoặc tất cả lỗ hổng trong shared infrastructure đều đã được loại bỏ. Báo cáo phải có **phiên bản triển khai, threat model, môi trường, giới hạn coverage và rủi ro còn lại**.

## 18. Quy trình review quyết định “dùng chung vẫn cần thiết”

Một quy trình thiết kế có thể lặp lại cần nhiều hơn câu “dùng chung cho rẻ”. Dưới đây là các bước gợi ý:

1. **Định nghĩa tài sản và chủ thể:** dữ liệu, quyền, khóa, job, CPU và các tenant/nhóm vận hành tương ứng.
2. **Lập inventory các cơ chế chung:** thư viện, IdP, PDP, broker, DB, cache, KMS, search, logging, CI/CD và control plane.
3. **Tìm ranh giới tin cậy:** client → service; service → DB/storage; queue → worker; data plane → control plane.
4. **Viết bất biến cần giữ:** không đọc/ghi chéo, không dùng sai quyền, không phát hành output trái phép, không làm tenant khác kiệt tài nguyên ngoài ngưỡng.
5. **Đánh giá ba phương án:** shared-with-controls, partitioned, dedicated; không chỉ đếm chi phí máy chủ mà gồm vận hành, vá lỗi, backup và migration.
6. **Đo blast radius:** nếu service/credential/config chung hỏng hoặc bị chiếm, tác nhân có thể đọc/ghi bao nhiêu tenant và ảnh hưởng đến bao nhiêu tài nguyên?
7. **Xác định cơ chế cưỡng chế:** policy, PEP, IAM, data scopes, quota, network boundary, isolation runtime, audit; loại bỏ fallback không rõ.
8. **Gắn test và acceptance criteria:** kiểm thử tiêu cực, lỗi phụ thuộc, tải chéo và khả năng phục hồi.
9. **Ghi quyết định và rủi ro còn lại:** ADR có giả định, chủ sở hữu, điều kiện review lại và kế hoạch tách nếu rủi ro tăng.

### Không đánh đồng khả năng kiểm thử với mức bảo đảm tuyệt đối

Một hệ thống có thể đạt test cross-tenant của API nhưng vẫn có SQL credential quá rộng. Một queue có fair scheduler vẫn có thể chia sẻ DB connection pool thành bottleneck toàn cục. Một cụm dedicated vẫn có thể dùng shared CI/CD admin role cho mọi tenant. **Review phải đi tới tầng đang giữ đặc quyền/tài nguyên thật**; thêm một nhãn hoặc namespace không tạo bảo vệ nếu lớp dưới cho phép truy cập ngang.

## 19. ADR mẫu: Chia sẻ Identity, Policy và Broker nhưng tách quyền Data Plane

> **Tên quyết định:** Giữ cơ chế xác thực/chính sách/queue chung; cô lập quyền dữ liệu và quota khi xuất báo cáo.
>
> **Bối cảnh:** Nền tảng SaaS có nhiều tenant, yêu cầu onboarding nhanh và policy nhất quán. Nhân bản đầy đủ IdP, PDP và broker cho từng tenant gây chi phí và sai khác cấu hình cao. Cơ chế xuất hiện tại dùng một worker role đọc toàn bộ dữ liệu và shared FIFO queue không hạn mức.
>
> **Mục tiêu:** Không có truy cập dữ liệu chéo tenant ngoài chia sẻ được cấp phép; một worker bị chiếm không mặc nhiên có quyền trên mọi tenant; workload nặng của A không làm B vượt SLO trong phạm vi tải đã cam kết.
>
> **Phương án 1 — Mọi thứ pooled:** giữ chi phí thấp, nhưng yêu cầu đặc biệt nghiêm ngặt về authorization, quyền hiệu dụng, cache và fairness. Nếu còn một credential wildcard, blast radius quá rộng.
>
> **Phương án 2 — Shared IdP/PDP/broker, data plane và quota phân vùng:** identity và policy có hợp đồng chung; job, worker credentials, DB/storage access, cache scopes và queue budget được tách theo tenant/nhóm tenant; test xuyên đường.
>
> **Phương án 3 — Dedicated stack cho mọi tenant:** giảm nhiều loại chia sẻ dữ liệu/tài nguyên, nhưng tăng đáng kể chi phí, chính sách lệch, vận hành backup/update và rủi ro control plane chung.
>
> **Quyết định minh họa:** chọn phương án 2. Dùng chung IdP/PDP/broker với hợp đồng rõ, default deny, bảo vệ availability và audit; dùng workload identity quyền hẹp, dữ liệu scoped và quota tại những điểm thực thi thật. Với tenant có dữ liệu đặc biệt nhạy cảm hoặc customer-supplied code, có tùy chọn tách worker/DB/account theo threat model.
>
> **Các bất biến:** thiếu quyết định `Permit` hợp lệ không tạo side effect; không dùng `Permit` sai tenant/action/resource; message không đáng tin không tạo công việc; quyền của một worker không mở toàn bộ dữ liệu; liên kết tải chỉ phát hành đúng scope; tải của A bị giới hạn.
>
> **Đánh đổi:** cần xây kiểm soát broker producer/consumer, scoped job registry, worker routing, IAM policy và tenant-aware metrics; có thể tăng chi phí authorization và vận hành so với shared global credential. Bù lại giảm phạm vi ảnh hưởng nếu một đường bị lỗi.
>
> **Bằng chứng trước phát hành:** các test LC-T01–LC-T28 phù hợp, test permission bằng credential thật, kiểm thử cache/connection pool, fault injection khi PDP/queue lỗi, test tải công bằng, kiểm tra routing/control plane và audit.
>
> **Rủi ro còn lại:** IdP/PDP, control plane, CI/CD, kernel/cloud fabric và một số tài nguyên chung vẫn có thể gây sự cố tương quan; không cam kết không còn mọi side channel.
>
> **Điều kiện review lại:** tenant mới yêu cầu isolation cao hơn, thêm workload không tin cậy, thay quyền KMS/IAM, mở rộng chức năng export, thay shared cache/PDP hoặc các đo đạc cho thấy noisy neighbor vượt ngưỡng.

**Điều quan trọng của ADR:** quyết định dùng chung là **có điều kiện và có bằng chứng**, không phải sự miễn trừ khỏi least common mechanism. Ngược lại, quyết định tách riêng cũng cần chứng minh nó giảm được rủi ro thực thay vì chỉ tăng số hạ tầng.

## 20. Bài tập thực hành: thiết kế chia sẻ có kiểm soát cho một SaaS

**Bối cảnh:** Một nhà cung cấp SaaS có 500 tenant, dùng chung API Gateway, IdP, PDP, PostgreSQL, Redis, RabbitMQ, worker export, S3-compatible storage và hệ thống giám sát. Chi phí vận hành không cho phép tách mọi thành phần. Dữ liệu gồm hợp đồng, giá và báo cáo nội bộ; một số tenant được phép chạy plugin chuyển đổi tài liệu.

Hiện trạng:

1. API xác thực JWT nhưng lấy `tenantId` từ header `X-Org`, không đối chiếu membership.
2. Cùng PDP phục vụ nhiều tenant nhưng cache quyền theo `userId` và `isAdmin`.
3. App dùng một DB role đọc/ghi mọi tenant; một số truy vấn có tenant filter, một số không.
4. Redis cache kết quả theo `docId` mà không có tenant trong key.
5. Broker cho các backend publish job vào một queue chung; worker tin `approved` từ JSON.
6. Worker có S3 credential được phép list/read/delete mọi object, và tạo presigned URL dài ngày.
7. Plugin của tenant có thể chạy trong cùng process với worker hệ thống.
8. Tenant A có thể tạo nhiều job nặng khiến tenant B không xuất được tài liệu.
9. Support có một role vừa đổi tenant routing, vừa xóa audit và lấy KMS grants.
10. Khi PDP timeout, API dùng `lastPermit` không có TTL để xử lý tiếp.

### Nhiệm vụ người học

1. **Lập inventory phần chung:** phân loại thành *chia sẻ contract, state, quyền, compute, tài nguyên và control plane*.
2. **Xác định threat model:** người dùng tenant A có phiên hợp lệ, một worker A bị chiếm, tenant chạy plugin độc hại, support role bị lạm dụng và một shared dependency bị lỗi.
3. **Viết sáu bất biến bảo mật:** có confidentiality, integrity, authorization, execution/job, availability và admin isolation.
4. **Vẽ trust boundaries:** từ API → IdP/PDP → DB/cache/broker/worker → storage → người nhận; chỉ ra nơi tenant context được xác minh và nơi có side effect.
5. **Phân loại từng cơ chế:** giữ chung với kiểm soát, phân vùng hoặc tách riêng; với mỗi lựa chọn nêu rủi ro chính và chi phí/khả năng vận hành.
6. **Thiết kế lại authorization:** policy decision contract rõ, verified tenant context, PEP trên API và worker, không dùng `Permit` sai phạm vi hoặc khi PDP lỗi.
7. **Giới hạn dữ liệu và quyền:** đề xuất role DB/runtime, cache key, broker ACL, quyền S3/KMS, presigned URL và đường control plane.
8. **Đề xuất phương án cho plugin không tin cậy:** nêu sandbox/VM/process/worker pool, thời hạn, tài nguyên, filesystem, network và credential.
9. **Đề xuất cơ chế công bằng:** quota request, job concurrency, CPU/RAM, connection DB, retry budget; nêu cách đo tác động tenant B khi A chạy workload tối đa.
10. **Viết tối thiểu tám negative tests và hai fault-injection tests**: cross-tenant ID, role nhầm, cache collision, job giả, quyền worker, object URL, plugin truy cập secret, PDP timeout và queue overload.
11. **Lập ADR** so sánh pooled, hybrid và dedicated với điều kiện review lại khi số tenant hoặc mức nhạy cảm tăng.

### Gợi ý đánh giá kết quả

Một phương án tốt **không bắt buộc tách IdP/PDP/RabbitMQ thành 500 bản**, nhưng phải giới hạn quyền, state và tải theo tenant. Ví dụ có thể giữ chung policy contract/broker, tách execution của plugin vào sandbox có quyền hẹp, dùng job registry đáng tin, kiểm tra quyền trước khi enqueue và tại thời điểm cần thiết, giữ storage private, giảm phạm vi database credential và đưa quota vào scheduler.

Các lỗi dễ bị bỏ qua: **cache key không phải authorization; DB `tenant_id` filter có thể bị quên; presigned URL có thể là một capability thực sự nhưng phải có scope/thời hạn; backup/CI/CD/control plane vẫn có quyền liên tenant; lỗi PDP không được tự tạo `Permit`; quota tại gateway không thay quota tại worker**.

Nếu giải pháp nhân bản mọi thứ, người học cũng phải chỉ ra **làm sao đảm bảo cập nhật thư viện, cấu hình policy, rotation, backup và monitoring đồng nhất**. Nếu giải pháp giữ tất cả dùng chung, người học cần chứng minh **tại sao chiếm một worker hoặc tenant A quá tải không làm ảnh hưởng mọi bên**. Mục tiêu là đưa ra một quyết định có cơ sở, không chọn theo trực giác “càng ít/chia càng nhiều càng tốt”.

## 21. Checklist review khi dùng chung vẫn cần thiết

1. **Tại sao thành phần này cần dùng chung?** Có lợi ích về tính nhất quán, chi phí, độ sẵn sàng hoặc quản trị đã xác định không?
2. **Đang dùng chung điều gì?** Mã, state, dữ liệu, credential, mạng, compute, queue capacity hay quyền điều phối?
3. **Những chủ thể/tenant nào bị kết nối qua phần chung?** Có cả worker, CI/CD, admin, support, webhook và đối tác không?
4. **Một lỗi có thể lan xa tới đâu?** Chiếm service chung có thể đọc/ghi/xóa bao nhiêu tenant và ảnh hưởng availability của ai?
5. **Có thể chia sẻ cơ chế nhưng tách quyền không?** Credential, key/grant, DB role, queue ACL và scoped job thực sự bị giới hạn?
6. **Tenant context có đáng tin không?** Client tự khai có được xác thực membership và kiểm tra action/resource không?
7. **Cache và state có scope đủ không?** ID trùng, user đa tenant, TTL, policy version và concurrent request/job đã được thử?
8. **Có kiểm soát tại điểm thực thi cuối không?** Gateway/PDP không thay thế authorization ở worker, DB, object storage hoặc legacy route.
9. **Khi shared dependency lỗi có fail secure không?** Không tạo `Permit` mới từ timeout, cấu hình sai hoặc quyền cache stale ngoài chính sách.
10. **Có tránh shared superuser hoặc wildcard credential không?** Quyền thực tế đã được kiểm tra bằng danh tính runtime?
11. **Có quota và fairness tại resource thật không?** API, DB pool, worker, queue, CPU/RAM, KMS và dịch vụ ngoài?
12. **Có rò rỉ qua search, log, metrics, CDN hoặc backup không?** Dữ liệu dẫn xuất và metadata cũng được phân quyền?
13. **Control plane có thể đi vòng mọi phân khoang không?** Quyền provisioning, routing, CI/CD, IAM, KMS và hỗ trợ có kiểm soát riêng không?
14. **Tách riêng có thực sự cải thiện threat model không?** Hay chỉ thêm cấu hình/secret nhưng vẫn chia sẻ credential và kernel?
15. **Đã thử lỗi, race và tải chéo chưa?** Negative tests, fault injection và side effect cuối được quan sát?
16. **Có một ADR rõ điều kiện chấp nhận không?** Mô hình được chọn, phương án thay thế, rủi ro còn lại và dấu hiệu cần thiết kế lại?
17. **Có kế hoạch tách khi quy mô hoặc độ nhạy thay đổi không?** Có thể di chuyển tenant/worker/data mà không mở quyền hoặc trộn dữ liệu không?

## Ghi nhớ

**Least Common Mechanism không yêu cầu xóa bỏ mọi thành phần dùng chung.** Khi chia sẻ vẫn cần thiết để đạt tính nhất quán, hiệu quả vận hành hoặc khả năng mở rộng, hãy **chia sẻ phần tối thiểu có lý do** và **tách quyền, trạng thái, dữ liệu, tài nguyên và phạm vi ảnh hưởng** ở nơi rủi ro thật xuất hiện. Một IdP/PDP, broker, DB, KMS hay control plane chung chỉ đáng tin khi có **verified tenant context, authorization không thể đi vòng, least privilege, fail secure, quota và bảo vệ dữ liệu dẫn xuất**. So sánh các phương án shared/partitioned/dedicated bằng **threat model, blast radius, test âm, lỗi phụ thuộc, quyền hiệu dụng và chi phí vận hành**, rồi ghi quyết định để có thể review lại trước những thay đổi lớn.
