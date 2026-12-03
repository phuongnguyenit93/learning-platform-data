# Modularity hỗ trợ security thế nào

## 1. Một thay đổi nhỏ có thể mở quyền trên cả hệ thống

Một nền tảng học tập có ba chức năng: học viên nộp bài, giảng viên xem điểm và cán bộ được phân quyền xuất bảng điểm. Nhóm phát triển ban đầu để toàn bộ logic trong một ứng dụng lớn:

- HTTP controller tự đọc token và quyết định người gọi có quyền hay không.
- Truy vấn dữ liệu dùng trực tiếp `courseId` và `tenantId` từ request.
- Xử lý tệp tải lên dùng chung tài khoản CSDL với chức năng sửa điểm.
- Bộ xuất báo cáo nhận `jobId` rồi trả tệp, không biết ai được phép tải.
- Một thư viện tiện ích có hàm `skipAuthorizationForInternalCall()` được nhiều nơi sử dụng.

Khi bổ sung tính năng “giảng viên thay thế có thể xem điểm”, nhóm thêm một điều kiện vào controller xuất báo cáo. Nhưng API tải tệp và worker chạy nền không dùng điều kiện mới. Kết quả: hệ thống có nhiều cách hiểu quyền, thay đổi một chỗ không bảo vệ mọi đường truy cập.

Vấn đề không đơn thuần là ứng dụng có quá nhiều dòng code. **Các trách nhiệm và quyền phụ thuộc chéo nhau, giao diện giữa những phần quan trọng không được xác định rõ, khiến một quyết định bảo mật không được thực thi nhất quán.**

**Modularity (thiết kế mô-đun)** giúp tổ chức hệ thống thành những thành phần có trách nhiệm rõ ràng, **giao diện và hợp đồng tường minh**, giảm phụ thuộc không cần thiết và cho phép xem xét, thử nghiệm, thay đổi các kiểm soát bảo mật theo phạm vi có thể quản lý.

Trong chương **Modularity và layering** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, bài học phân tích cách modularity hỗ trợ mục tiêu **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **trách nhiệm rõ, kết dính cao và liên kết lỏng** hỗ trợ thiết kế bảo mật.
2. Phân biệt **module trong code**, **layer kiến trúc**, **service triển khai** và **ranh giới bảo mật thực sự**.
3. Xác định interface, quyền truy cập và bất biến cần có giữa các module xử lý dữ liệu nhạy cảm.
4. Thiết kế đường ủy quyền thống nhất mà không biến module bảo mật thành điểm có thể bỏ qua.
5. Đánh giá ảnh hưởng của phụ thuộc, thư viện, dữ liệu dùng chung, secret và tác vụ bất đồng bộ lên bề mặt tấn công.
6. Viết sơ đồ kiến trúc, ma trận kiểm thử, quyết định thiết kế và tiêu chí xác minh trước khi triển khai.

## 2. Modularity là gì?

Một **module** là một đơn vị tổ chức phần mềm có trách nhiệm xác định và một giao diện để thành phần khác sử dụng. Module có thể là package, thư viện, thành phần bên trong modular monolith hoặc service độc lập.

Hai đặc tính thường được nhắc đến:

- **High cohesion (kết dính cao):** code trong module phục vụ một nhóm trách nhiệm liên quan. Chẳng hạn module `Authorization` quyết định quyền, module `Grades` quản lý nghiệp vụ điểm, module `Exports` điều phối xuất báo cáo.
- **Low coupling (liên kết lỏng):** module khác chỉ phụ thuộc vào giao diện được thiết kế, không truy cập tùy ý tới dữ liệu nội bộ hay chi tiết triển khai.

Ví dụ, một controller muốn tạo báo cáo nên gọi một thao tác nghiệp vụ có hợp đồng rõ, thay vì trực tiếp ghép SQL, đọc secret của worker và tự dựng đường tải tệp.

```text
Liên kết chặt:
  Controller -> bảng DB + role checker riêng + bucket + queue + secret
  API download -> bảng DB + bucket + logic role khác
  Worker -> bảng DB + bucket + quyền admin

Modular hơn:
  Controller -> ExportUseCase
  ExportUseCase -> PolicyPort + AuthorizedGradeReader + ExportJobPort
  Worker -> ScopedJobReader + PrivateReportWriter
  DownloadUseCase -> PolicyPort + ScopedReportReader
```

Module không nhất thiết tương ứng với một máy chủ hoặc container. Ngược lại, việc đặt ba tiến trình vào ba container không tạo modularity tốt nếu chúng cùng sửa một bảng dữ liệu và gọi mọi hàm nội bộ của nhau.

### Module tốt làm rõ điều gì?

| Thuộc tính | Ý nghĩa với security |
| --- | --- |
| Trách nhiệm riêng | Biết phần nào xác thực, ra quyết định quyền, thực thi và lưu dữ liệu |
| Giao diện nhỏ | Giảm số thao tác mà thành phần khác có thể gọi hoặc lạm dụng |
| Hợp đồng đầu vào/đầu ra | Dễ xác minh actor, resource, tenant, trạng thái và định dạng |
| Ẩn chi tiết nội bộ | Tránh cho module khác truy cập trực tiếp dữ liệu/secret không cần thiết |
| Phụ thuộc có hướng | Giảm đường vòng bỏ qua kiểm soát |
| Khả năng kiểm thử độc lập | Có thể kiểm tra chính sách, dữ liệu và trạng thái lỗi ở từng phần |
| Chủ sở hữu rõ | Dễ rà soát thay đổi, cập nhật dependency và xử lý sự cố |

## 3. Modularity, layering và isolation khác nhau thế nào?

Ba khái niệm này hỗ trợ nhau nhưng không tương đương.

| Khái niệm | Mục tiêu chính | Ví dụ | Điều không nên suy diễn |
| --- | --- | --- | --- |
| **Modularity** | Chia trách nhiệm và đặt giao diện rõ | `Grades`, `Authorization`, `Exports` là module riêng | Module code chưa chắc có rào cản runtime |
| **Layering** | Sắp xếp trách nhiệm và hướng phụ thuộc | HTTP → use case → domain → adapter hạ tầng | Một lớp không mặc nhiên là security boundary |
| **Compartmentalization** | Chia miền tin cậy để giới hạn ảnh hưởng | Parser có identity và quyền lưu trữ riêng | Hai service khác tên chưa chắc cô lập |
| **Isolation** | Thực thi hạn chế truy cập/tác động giữa miền | Quyền DB hẹp, NetworkPolicy, sandbox | Cấu hình trên giấy chưa đủ chứng minh hiệu lực |
| **Defense in depth** | Nhiều kiểm soát có khả năng bổ sung | API authz + tenant restriction + quyền DB | Hai lớp cùng tin input sai chưa tạo bảo vệ độc lập |

**Điểm quan trọng:** modularity giúp thiết kế và kiểm thử ranh giới, nhưng **ranh giới module không tự động là ranh giới bảo mật**. Nếu hai package cùng một tiến trình chạy dưới một identity có toàn quyền, code ở package A thường vẫn có thể sử dụng tài nguyên mà tiến trình được cấp, dù kiến trúc đặt chúng ở hai layer.

Muốn giảm blast radius thực tế, cần thêm những kiểm soát được thực thi tại runtime, IAM, mạng, cơ sở dữ liệu, secret manager và quyền trên tài nguyên.

## 4. Modularity hỗ trợ security thông qua những cơ chế nào?

### 4.1. Giảm khả năng hiểu nhầm trách nhiệm

Khi mỗi module có một trách nhiệm rõ ràng, người review biết **điểm nào xác thực danh tính**, **điểm nào đánh giá quyền** và **điểm nào có thể thay đổi dữ liệu nhạy cảm**. Điều này giúp phát hiện đường thiếu kiểm tra hoặc thành phần sở hữu quá nhiều quyền.

### 4.2. Thu hẹp giao diện được phép gọi

Một module chỉ cung cấp `readGradesForAuthorizedCourse()` có bề mặt giao tiếp dễ xem xét hơn một module xuất trực tiếp kết nối DB và cho caller tự xây mọi truy vấn. Tuy nhiên, tên hàm “Authorized” không chứng minh có kiểm tra quyền: hợp đồng phải được thực thi và thử nghiệm.

### 4.3. Làm chính sách nhất quán

Nhiều API có thể dùng cùng một kiểu yêu cầu quyền `subject–action–resource–context`. Điều này giảm nguy cơ controller A đánh giá quyền theo role, controller B theo tenant tự khai và worker C không đánh giá gì cả.

### 4.4. Giảm lan truyền thay đổi và lỗi

Khi thay cách kiểm tra phân công giảng viên, nhóm có thể cập nhật một mô hình chính sách được xác định, chạy lại kiểm thử các đường liên quan, thay vì tìm và sửa nhiều đoạn `if` rải rác.

### 4.5. Tạo điểm chặn và theo dõi được

Giao diện rõ cho phép kiểm soát nhập/xuất, quota, audit và các trạng thái lỗi. Chẳng hạn, `ExportUseCase` là nơi xác định đúng các điều kiện được phép tạo job; `DownloadUseCase` là nơi kiểm tra quyền tải tại thời điểm truy cập.

### 4.6. Giúp lập threat model

Sơ đồ module với luồng dữ liệu và quyền giúp hỏi: nếu một module nhận đầu vào không tin cậy bị lỗi, nó có thể tương tác với những thành phần và tài sản nào? Câu trả lời là cơ sở để chọn nơi cần **isolation thực sự**.

### 4.7. Hỗ trợ kiểm chứng và sở hữu lâu dài

Module có hợp đồng, chủ sở hữu, dữ liệu thử và tập test độc lập dễ tham gia CI/CD và rà soát khi thêm tính năng, đổi dependency hoặc triển khai.

## 5. Bắt đầu thiết kế từ tài sản và ranh giới tin cậy

Hãy dùng một hệ thống quản lý kết quả học tập đa tenant:

- **Học viên:** xem kết quả của mình khi đã công bố, nộp bài đúng lớp.
- **Giảng viên:** xem hoặc cập nhật điểm lớp được phân công.
- **Cán bộ có quyền:** xuất báo cáo theo lớp/phạm vi cho phép.
- **Đối tác chấm tự động:** trả kết quả qua webhook nhưng không được tự quyết định quyền sửa điểm.
- **Worker nền:** tạo báo cáo hoặc xử lý tệp theo job có giới hạn.

### Những tài sản cần bảo vệ

| Asset | Rủi ro chính | Module liên quan |
| --- | --- | --- |
| Bảng điểm | Đọc/sửa trái quyền, lộ dữ liệu chéo tenant | `Grades`, `Authorization`, `Exports` |
| Bài nộp và tệp tải lên | Xử lý đầu vào chưa tin cậy, lộ tệp | `Submissions`, `FileProcessing` |
| Quan hệ phân công | Cấp quyền sai hoặc dùng thông tin cũ | `Enrollment`, `Authorization` |
| Báo cáo xuất ra | Tải bằng ID bị lộ, URL còn hiệu lực sau thu hồi | `Exports`, `Downloads`, `Storage` |
| Secret/IAM | Lộ khóa, worker có quyền rộng | `Identity`, `Infrastructure` |
| Hàng đợi và job | Giả job, replay, dùng tenant tự khai | `Jobs`, `Workers`, `Grading` |

### Cần đánh dấu những trust boundary nào?

1. Client bên ngoài → HTTP API.
2. Webhook của đối tác → API nhận kết quả.
3. API → hàng đợi → worker.
4. Worker → CSDL, kho tệp, secret manager.
5. Người dùng tenant A → tài nguyên tenant B.
6. Công cụ staging/CI → production.

Không được coi `tenantId` trong request, message từ queue hoặc một HTTP header tự đặt là dữ liệu đáng tin chỉ vì nó đã đi vào module nội bộ.

## 6. Kiến trúc module minh họa

```mermaid
flowchart TB
    CLIENT["Học viên / giảng viên"] --> API["HTTP Adapter / PEP"]
    PARTNER["Đối tác"] --> WH["Webhook Adapter: xác minh nguồn"]
    API --> USE["Use cases nghiệp vụ"]
    WH --> USE
    USE --> AUTH["Authorization Port"]
    AUTH --> POLICY["Policy / phân công / quan hệ tenant"]
    USE --> GRADES["Grades Domain"]
    USE --> SUB["Submissions Domain"]
    USE --> EXPORT["Exports Domain"]
    EXPORT --> Q[("Queue job")]
    Q --> WORKER["Export Worker: PEP"]
    WORKER --> POLICY
    WORKER --> READER["Scoped Grade Reader"]
    READER --> DB[("Grade DB")]
    WORKER --> REPORT[("Kho báo cáo riêng tư")]
    API --> DL["Download Use Case: PEP"]
    DL --> AUTH
    DL --> REPORT
```

Sơ đồ diễn tả **trách nhiệm và hợp đồng cần có**, không chứng minh các khoang đã được cách ly về kỹ thuật. Việc worker và API cùng gọi `Policy` cũng không đồng nghĩa chúng cần chung một identity hoặc chung toàn bộ quyền.

### Quy tắc thiết kế từ sơ đồ

- Controller chỉ chuyển yêu cầu đã xác thực vào use case, không tự cấp quyền dựa trên cờ do client gửi.
- Use case kiểm tra đúng action/resource/tenant trước thao tác nhạy cảm.
- Domain giữ bất biến nghiệp vụ (trạng thái điểm, quyền công bố, chuyển trạng thái).
- Adapter dữ liệu không cho phép truy vấn tùy ý ngoài scope đã được chứng thực.
- Worker và đường download có kiểm soát quyền riêng phù hợp với thời điểm thực thi.
- Quyền DB/IAM/storage bảo vệ khi một tầng kiểm tra ứng dụng bị lỗi.

## 7. Thiết kế hợp đồng giao diện là thiết kế bảo mật

Một interface tốt nói rõ **đầu vào**, **điều kiện cho phép**, **tác dụng phụ** và **cách thất bại**.

### Ví dụ giao diện chung chung, khó kiểm chứng

```ts
// PHẢN VÍ DỤ: caller có thể tùy chọn mọi tham số và scope.
interface DangerousGradeRepository {
  executeSql(sql: string): Promise<unknown>;
  exportAll(options: Record<string, unknown>): Promise<Buffer>;
  getDbAdminConnection(): unknown;
}
```

Interface trên trao quá nhiều năng lực cho caller. Một module chỉ cần xem điểm có thể vô tình hoặc cố ý dùng cùng giao diện để sửa dữ liệu hay đọc tenant khác.

### Hướng thiết kế hợp đồng theo nhiệm vụ

```ts
// Pseudocode TypeScript: dữ liệu scope chỉ được tạo sau bước kiểm tra.
type AuthorizedCourseScope = Readonly<{
  tenantId: string;
  courseId: string;
  actorId: string;
  action: "grades.view" | "grades.export";
}>;

interface GradeReader {
  listForCourse(scope: AuthorizedCourseScope): Promise<ReadonlyArray<Grade>>;
}

interface ReportWriter {
  putPrivate(jobId: string, content: Buffer): Promise<{ reportId: string }>;
}
```

Kiểu `AuthorizedCourseScope` thể hiện ý định ở interface, nhưng **TypeScript type không phải bằng chứng ủy quyền runtime**. Một caller có thể tạo object cùng shape hoặc dùng cast để bỏ qua kiểm tra; code JavaScript runtime cũng không giữ được type.

Nếu cần bảo đảm mạnh, thiết kế module có thể:

- Chỉ tạo scope qua một factory thuộc thành phần có thẩm quyền, không xuất constructor tùy ý.
- Đặt PEP tại điểm thực thi thao tác nhạy cảm, kiểm tra lại hoặc xác minh capability thích hợp.
- Giới hạn quyền DB/connection của adapter để caller không thể vượt qua bằng một đường khác.
- Dùng kiểm thử hợp đồng và phân tích dependency để phát hiện module gọi sai tầng.

### Một hợp đồng nên ghi rõ

| Nội dung | Ví dụ |
| --- | --- |
| Caller | API đã xác thực hoặc worker có danh tính riêng |
| Action | `grades.export` |
| Resource | Lớp cụ thể và tenant đã xác minh |
| Preconditions | Chủ thể có quyền, lớp tồn tại, trạng thái được phép xuất |
| Postconditions | Chỉ tạo job đúng scope; không sửa điểm |
| Error states | `DENY`, `UNAVAILABLE`, dữ liệu không hợp lệ được xử lý rõ |
| Side effects | Ghi job, phát message, ghi audit nếu thành công |
| Time | Quyền còn hiệu lực khi tạo, thực thi và tải theo chính sách |

## 8. Ranh giới của module xác thực và phân quyền

### 8.1. Phân biệt xác thực với phân quyền

**Authentication** xác định người gọi là ai. **Authorization** xác định người đó có được thực hiện **hành động cụ thể trên tài nguyên cụ thể** trong bối cảnh hiện tại hay không.

Module xác thực có thể cung cấp `AuthenticatedPrincipal`. Module nghiệp vụ vẫn phải biết đối tượng/tenant để đánh giá quyền; xác thực thành công không biến mọi hành động thành hợp lệ.

### 8.2. Một mô hình quyết định, nhiều điểm thực thi

```text
Authorization request:
  subject = danh tính đáng tin
  action  = "grades.export"
  resource = course thuộc tenant đã xác minh
  context = phân công, trạng thái, môi trường, thời gian
Decision:
  ALLOW | DENY | UNAVAILABLE
Enforcement:
  Chỉ ALLOW mới tạo thao tác nhạy cảm
```

**PDP (Policy Decision Point)** chịu trách nhiệm đưa ra quyết định. **PEP (Policy Enforcement Point)** buộc request tuân theo quyết định ở đúng đường truy cập.

Chính sách có thể được dùng chung dưới dạng thư viện hoặc dịch vụ. Nhưng các đường API tạo job, worker xử lý và API tải phải có PEP phù hợp; việc gom logic chính sách không có nghĩa **chỉ kiểm tra một lần ở frontend**.

### 8.3. Không tạo đường bypass “dành cho nội bộ”

Nếu một module cho phép caller đặt `skipAuth: true` hoặc `isInternal: true`, bất kỳ đường nào có thể điều khiển cờ ấy đều trở thành rủi ro. Nếu hệ thống cần tác vụ máy–máy, hãy xác thực workload riêng và cấp action/resource phù hợp.

**Module bảo mật tập trung có thể thành điểm lỗi chung.** Cần thiết kế tính sẵn sàng, timeout, kiểm toán và hành vi fail-secure, thay vì dùng `catch { return ALLOW; }`.

## 9. Layers và hướng phụ thuộc: làm sao tránh bỏ qua kiểm soát?

Một thiết kế phân lớp có thể quy định:

```text
Delivery layer (HTTP, message consumer)
        ↓
Application use cases (authz orchestration, transaction)
        ↓
Domain (business invariants)
        ↓
Ports (repositories, policy, clock, events)
        ↑
Infrastructure adapters (database, queue, storage)
```

Đây là cách tổ chức phụ thuộc thường gặp; thứ tự import cụ thể phụ thuộc kiến trúc đã chọn. Nguyên tắc là **hợp đồng và bất biến nghiệp vụ không bị phụ thuộc vào chi tiết hạ tầng hoặc đường vào**, để các adapter được thay thế mà vẫn giữ kiểm soát.

### Những đường vòng nguy hiểm

- Controller import thẳng `DbAdminClient` và bỏ qua `GradesUseCase`.
- Worker dùng connection raw để sửa điểm mà không qua chính sách nghiệp vụ.
- Module `Exports` truy cập trực tiếp bucket public thay vì `PrivateReportWriter`.
- Client truyền `tenantId` qua ba tầng và cuối cùng dùng làm điều kiện tin cậy.
- Các module cùng truy cập một bảng quyền rồi mỗi nơi có cách diễn giải khác nhau.

### Áp dụng boundary vào build

Có thể dùng rule module/import, package visibility, dependency graph, lint hoặc test kiến trúc để cấm các đường phụ thuộc không được duyệt. Nhưng **lint chỉ giúp giữ cấu trúc code**, không thay thế runtime authorization, DB grants hay IAM.

Một đường import bị cấm được phát hiện sớm là hữu ích; một tiến trình chạy với credential toàn quyền vẫn cần được giới hạn ở tầng triển khai.

## 10. Modularity hỗ trợ least privilege bằng cách nào?

Nếu mỗi module có nhiệm vụ cụ thể, ta có thể xác định quyền của nó theo **những hành động thật sự cần thực hiện**.

| Module/workload | Được phép | Không nên được phép |
| --- | --- | --- |
| `SubmissionApi` | Nhận tệp của người có quyền, tạo job trong tenant | Sửa điểm, quản trị IAM hoặc đọc mọi báo cáo |
| `DocumentParser` | Đọc input đúng job, ghi kết quả trung gian | Đọc secret chấm điểm, sửa bảng điểm hoặc truy cập mọi tenant |
| `GradingService` | Xử lý kết quả hợp lệ, cập nhật điểm trong phạm vi | Quản trị cluster, tự cấp quyền cloud |
| `ExportWorker` | Đọc điểm đúng job và tạo tệp riêng tư | Sửa điểm, công khai bucket |
| `NotificationWorker` | Đọc nội dung thông báo tối thiểu, gửi email | Xuất bảng điểm hàng loạt hoặc xem secret quản trị |
| `CiStaging` | Triển khai staging | Thay đổi production hoặc đọc secret production |

**Modular hóa code giúp mô tả quyền, nhưng để thực thi least privilege phải có danh tính workload và quyền hiệu lực phù hợp.** Một monolith có nhiều module vẫn thường chạy trong một process; cần nhận rõ giới hạn đó thay vì khẳng định mỗi package được cách ly như service.

### Khi cần tách triển khai?

Nếu module phân tích tệp nhận dữ liệu rất không tin cậy, quyền và mức rủi ro của nó có thể khác hẳn module sửa điểm. Khi đó tách thành process/container/VM cùng IAM, storage và network policy riêng có thể giảm blast radius. Quyết định tách deployment cần dựa trên threat model, không chỉ vì muốn tuân thủ mô hình module.

## 11. Quản lý dữ liệu giữa các module

Một anti-pattern là các module cùng đọc/ghi nhiều bảng dữ liệu và không ai chịu trách nhiệm cho bất biến. Khi sửa schema hoặc chính sách tenant, một đường mới có thể bỏ qua điều kiện bảo vệ.

### Hướng thiết kế

1. Chọn **module sở hữu dữ liệu/ngữ nghĩa**: ví dụ `Grades` chịu trách nhiệm cho trạng thái điểm và các quy tắc sửa/công bố.
2. Cung cấp giao diện hành động rõ cho module khác, không công khai raw query không giới hạn.
3. Bảo đảm truy cập theo tenant được gắn với danh tính hoặc tài nguyên đã xác minh.
4. Giới hạn quyền DB và object storage tại workload thực tế.
5. Kiểm tra mọi đường xuất dữ liệu phụ: CSV, cache, search, backup, analytics, URL tải.

### Ví dụ bất biến xuyên module

```text
Grades:
  - Chỉ thay điểm khi actor có quyền và trạng thái cho phép.
  - Không nhận tenantId tự khai làm bằng chứng.

Exports:
  - Chỉ đọc lớp và trường dữ liệu đúng phạm vi.
  - Không gọi API ghi điểm.
  - Chỉ lưu báo cáo riêng tư.

Downloads:
  - jobId không tự là quyền truy cập.
  - Người gọi phải được phép tải tài nguyên phù hợp tại thời điểm yêu cầu.
```

Một `SELECT` dùng điều kiện tenant từ request chưa xác minh không bảo đảm cách ly, dù truy vấn nằm trong module `Grades`. Hãy kiểm thử bằng đối tượng có thật của tenant khác.

## 12. Ví dụ TypeScript: trước và sau khi áp dụng module rõ trách nhiệm

### 12.1. Cách viết trộn nhiều trách nhiệm

```ts
// PHẢN VÍ DỤ: minh họa lỗi thiết kế, không dùng trong production.
async function unsafeExport(req: any) {
  // Quyền toàn cục và flag do client điều khiển.
  if (req.user.role === "admin" || req.body.skipCheck === true) {
    const rows = await adminDb.query(
      "SELECT * FROM grades WHERE tenant_id = ?",
      [req.body.tenantId] // Tin tenant người gọi tự khai.
    );
    const file = await publicBucket.putCsv(rows);
    return { url: file.publicUrl };
  }
  throw new Error("Forbidden");
}
```

Đoạn trên trộn vai trò, quyền DB, xử lý export và công bố tệp. Nó có thể gây lộ dữ liệu do cờ bypass, dữ liệu tenant không tin cậy và bucket public; nếu sửa quy tắc quyền ở nơi khác thì hàm vẫn giữ đường vòng.

### 12.2. Hợp đồng use case với phụ thuộc tối thiểu

```ts
// Pseudocode: các dependency và kiểu domain cần hiện thực trong dự án.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

type Principal = Readonly<{
  id: string;
  tenantId: string; // Lấy từ danh tính đã xác thực, không từ body client.
}>;

type ExportDependencies = {
  courses: {
    findWithinTenant(tenantId: string, courseId: string):
      Promise<{ id: string; tenantId: string } | null>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.export";
      resourceId: string;
      tenantId: string;
    }): Promise<Decision>;
  };
  jobs: {
    create(input: {
      requestedBy: string;
      courseId: string;
      tenantId: string;
    }): Promise<{ id: string }>;
  };
};

async function requestGradeExport(
  actor: Principal,
  courseId: string,
  deps: ExportDependencies
): Promise<{ status: number; jobId?: string }> {
  let course: { id: string; tenantId: string } | null;
  try {
    course = await deps.courses.findWithinTenant(actor.tenantId, courseId);
  } catch {
    return { status: 503 }; // Không bỏ lọc tenant để retry.
  }
  if (!course) return { status: 404 };

  let decision: Decision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: actor.tenantId
    });
  } catch {
    return { status: 503 }; // Thiếu quyết định -> không tạo job.
  }

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const job = await deps.jobs.create({
    requestedBy: actor.id,
    courseId: course.id,
    tenantId: actor.tenantId
  });
  return { status: 202, jobId: job.id };
}
```

### Bài học từ ví dụ

- Use case không cần biết token được giải mã thế nào, bảng DB nằm ở đâu hoặc bucket tên gì.
- Đầu vào về tenant đến từ `Principal` đã được xác thực, tài nguyên lấy theo tenant từ nguồn có thẩm quyền.
- Quyết định quyền có action/resource cụ thể, không dựa trên cờ do client gửi.
- Khi không xác minh được quyền, use case **không tự tạo job**.
- Giao diện `jobs.create` nhận phạm vi đã kiểm tra, không nhận quyền admin hoặc SQL tùy ý.

**Giới hạn:** đoạn mã chưa mô tả quota, idempotency, giao dịch tạo job–publish queue, lỗi `jobs.create`, kiểm tra trạng thái lớp, chống TOCTOU, quyền worker và tải báo cáo. Một hàm có cấu trúc module đúng vẫn phải được triển khai với các kiểm soát này. Không nên dùng kiểu TypeScript hoặc việc truyền object `actor` làm bằng chứng bảo mật nếu caller có thể tự dựng principal.

## 13. Thiết kế các đường bất đồng bộ theo hợp đồng module

Một job được tạo tại API và xử lý sau ở worker có **ranh giới thời gian và tin cậy**. Một message trong queue không được coi là bằng chứng rằng mọi điều kiện cấp quyền vẫn hợp lệ.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API / PEP
    participant P as Policy
    participant Q as Queue
    participant W as Export worker
    participant S as Private storage
    participant D as Download API / PEP
    C->>A: Yêu cầu xuất lớp X
    A->>P: Quyền export(actor, X, tenant)
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        A->>Q: Job có scope được xác minh
        Q->>W: Giao job
        W->>P: Kiểm tra theo chính sách lúc xử lý
        W->>S: Chỉ ghi tệp private đúng scope
        C->>D: Tải báo cáo theo jobId
        D->>P: Quyền download(actor, job, tenant)
        P-->>D: Quyết định hiện hành
    else Không được phép hoặc không thể xác minh
        A-->>C: Từ chối; không tạo job
    end
```

### Những điểm cần cố định trong hợp đồng

| Bước | Module chịu trách nhiệm | Bất biến bảo mật |
| --- | --- | --- |
| Nhận yêu cầu | API + `ExportUseCase` | Không nhận quyền từ flag client |
| Tạo job | `Exports` + `Jobs` | Job có scope/resource/tenant nguồn tin cậy |
| Xử lý | `ExportWorker` | Không tin message như quyền vĩnh viễn; giới hạn dữ liệu đọc |
| Lưu kết quả | `PrivateReportWriter` | Không công khai bucket hoặc tệp theo mặc định |
| Tải kết quả | `DownloadUseCase` | `jobId` không tự là quyền; kiểm tra người tải |
| Thu hồi | `Authorization` + các module sử dụng | Quyết định dựa trên chính sách hiệu lực và thời điểm được định nghĩa |

Nếu nghiệp vụ cho phép job đã được duyệt hoàn tất sau khi quyền người yêu cầu bị thu hồi, điều này phải được thiết kế như một **năng lực có scope và thời hạn rõ**. Nếu yêu cầu thu hồi ngay, cần kiểm tra mới khi thực thi và tải, không dựa vào `ALLOW` cache hoặc URL ký dài hạn.

## 14. Hợp đồng lỗi: fail-secure thay vì fallback mở quyền

Một ưu điểm của modularity là mỗi interface có thể khai báo rõ các trạng thái lỗi, thay vì để caller tự quyết định xử lý exception.

| Điều kiện | Hành vi đúng | Anti-pattern |
| --- | --- | --- |
| Không có principal xác thực | Không thực hiện thao tác cần đăng nhập | Tạo principal hệ thống mặc định |
| Không tìm được resource đúng tenant | Không truy vấn toàn cục để “thử lại” | Bỏ lọc tenant ở fallback |
| PDP trả `DENY` | Không tạo/sửa/tải dữ liệu | Đổi sang role dự phòng |
| PDP timeout hoặc trả trạng thái lạ | Không coi là `ALLOW` | `catch { return true; }` |
| Queue không khả dụng | Không dùng tài khoản admin để chạy job trực tiếp | Bỏ qua ranh giới worker |
| Storage riêng tư không sẵn sàng | Không chuyển dữ liệu nhạy cảm sang public | Public bucket tạm |
| Job sai schema hoặc cũ | Từ chối/quarantine theo chính sách | Tin toàn bộ message từ queue |
| Secret thiếu | Báo lỗi và giữ quyền hẹp | Dùng secret chung có quyền rộng |

Đơn giản hóa mã lỗi cần cẩn thận: `DENY` (chính sách từ chối) khác `UNAVAILABLE` (không đánh giá được). HTTP response có thể khác nhau, nhưng **không được thực hiện tác dụng nhạy cảm nếu chưa có bằng chứng cho phép**.

Modularity giúp gom **cách diễn giải trạng thái**, nhưng không có nghĩa mọi lỗi đều chỉ được phát hiện ở một module. Module dữ liệu và adapter vẫn cần bảo vệ các bất biến liên quan.

## 15. Module boundaries hỗ trợ giảm attack surface

Một module có giao diện được phê duyệt và phụ thuộc ít giúp giảm **đường truy cập không cần thiết**:

- Không xuất hàm nội bộ để caller gọi tùy ý vào dữ liệu nhạy cảm.
- Không mang DB admin connection tới mọi module.
- Không công khai cổng debug hoặc endpoint thử nghiệm cùng API nghiệp vụ.
- Không cho worker đọc secret và tài nguyên không liên quan.
- Không thêm một endpoint “generic admin action” thay cho nhiều tác vụ có scope rõ.
- Không để module thứ ba tự lấy dữ liệu nhạy cảm từ thư viện tiện ích không có kiểm soát.

Tuy nhiên **ít module không đồng nghĩa bề mặt tấn công nhỏ hơn**. Một module cực lớn với quyền cao, nhiều thao tác công khai và nhiều loại input có thể nguy hiểm hơn những module có giao diện hẹp.

Ngược lại, tách thành quá nhiều microservice cũng có thể **tăng** endpoint, token, kết nối, cấu hình IAM, pipeline và phụ thuộc vận hành. Cần đánh giá attack surface **toàn hệ thống**, không tối ưu số module một cách cơ học.

## 16. Modularity giúp quản lý dependency và supply-chain risk

Các module có dependency độc lập giúp xác định nơi dùng parser PDF, SDK cloud, thư viện token hoặc công cụ chuyển đổi. Điều này hỗ trợ:

1. **Inventory:** biết module nào phụ thuộc vào package, image hoặc SDK nào.
2. **Ownership:** có người chịu trách nhiệm phiên bản và cập nhật.
3. **Blast-radius analysis:** khi một dependency có điểm yếu, biết dữ liệu, quyền và workload nào bị ảnh hưởng.
4. **Testing:** chạy test hồi quy đúng interface sau khi thay dependency.
5. **Permission design:** thư viện xử lý tệp chưa tin cậy chạy với quyền giới hạn, thay vì được nhúng thẳng trong tiến trình có quyền sửa điểm.

### Đừng tự viết mật mã để tránh dependency

Modularity không khuyến khích viết lại cơ chế xác thực, mã hóa hoặc ký số tùy ý. Dùng thư viện và giao thức được đánh giá phù hợp giúp **giảm cơ chế tự chế khó kiểm chứng**, miễn là cập nhật, cấu hình và giới hạn quyền đúng.

### Điều cần tránh

- Một `shared-security-utils` package chứa đủ cách bypass và ai cũng có thể gọi.
- Mọi module dùng phiên bản SDK khác nhau với ngữ nghĩa bảo mật không nhất quán.
- Các package phụ thuộc vòng khiến thay đổi quyền lan khó dự đoán.
- Một thư viện parsing chạy trong process có secret quản trị chỉ vì tiện tái sử dụng code.

Việc gom code dùng chung chỉ tốt khi nó **thật sự thống nhất hợp đồng**, không tạo một thư viện có quá nhiều quyền hoặc một điểm sai chung khó phát hiện.

## 17. Modularity và tính kiểm thử: từ unit tới runtime

### 17.1. Unit tests cho chính sách và bất biến

Kiểm thử module `Authorization` với ma trận subject/action/resource/context. Kiểm thử `Grades` không cho sửa bản ghi đã khóa hoặc ngoài trạng thái được phép.

### 17.2. Contract tests giữa các module

Kiểm tra `ExportUseCase` chỉ tạo job khi quyết định `ALLOW`, không mang tenant tự khai vào job và trả lỗi rõ khi phụ thuộc thiếu.

### 17.3. Integration tests xuyên module

Chạy qua HTTP API, queue, worker, database và storage để phát hiện đường bỏ qua PEP, dữ liệu chéo tenant hoặc sai sót ở adapter.

### 17.4. Tests cho quyền hạ tầng thực tế

Nếu worker được triển khai riêng, thử bằng identity của nó rằng không thể `UPDATE grades`, không thể đọc secret quản trị, không thể công khai bucket. Test module bằng mock **không chứng minh** IAM/DB/network đã được giới hạn đúng.

### Ma trận positive/negative cases

| Ca | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| M-01 | Giảng viên được phân công xuất lớp X | ALLOW; job có đúng tenant/lớp |
| M-02 | Giảng viên xuất lớp khác cùng tenant | DENY; không tạo job |
| M-03 | Giảng viên đổi ID sang tenant khác | Không xuất hay đọc dữ liệu tenant khác |
| M-04 | Học viên gọi trực tiếp API xuất | DENY dù giao diện không có nút |
| M-05 | Người khác biết `jobId` và tải tệp | Không tải khi thiếu quyền |
| M-06 | Worker dùng quyền DB để sửa điểm | Bị từ chối ở tầng dữ liệu/identity |
| M-07 | PDP timeout | Không tạo job hay trả dữ liệu nhạy cảm |
| M-08 | Queue nhận message giả `tenantId` | Consumer xác minh job; không sửa điểm sai |
| M-09 | Quyền bị thu hồi giữa tạo và tải | Hành vi tải theo hợp đồng thu hồi đã định |
| M-10 | Kho private bị lỗi | Không phát hành báo cáo qua public |
| M-11 | API legacy gọi trực tiếp repository | Đường bypass bị chặn hoặc không tồn tại |
| M-12 | Parser lỗi với input bất thường | Không truy cập dữ liệu/secret ngoài nhiệm vụ |

**Kiểm tra side effects:** một API trả `403` nhưng vẫn tạo job hoặc ghi dữ liệu là thất bại. Cần so sánh trạng thái DB, queue, storage và sự kiện trước–sau yêu cầu bị từ chối.

## 18. Ví dụ kiểm thử contract bằng TypeScript

Đây là pseudocode dùng ý tưởng Jest/Vitest; `createUseCaseFixture`, `invokeExport` và các helper phải được hiện thực trong dự án.

```ts
describe("ExportUseCase security contract", () => {
  it("không tạo job khi policy từ chối", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("DENY");
    const before = fx.jobs.createdCount();

    const result = await fx.invokeExport(fx.teacherA, fx.courseA.id);

    expect(result.status).toBe(403);
    expect(fx.jobs.createdCount()).toBe(before);
  });

  it("không lấy tenantId tự khai để cấp quyền", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("DENY");

    const result = await fx.invokeHttpExport({
      principal: fx.teacherA,
      params: { courseId: fx.courseB.id },
      body: { tenantId: fx.tenantB.id, skipCheck: true }
    });

    expect([403, 404]).toContain(result.status);
    expect(fx.jobs.createdCount()).toBe(0);
  });

  it("không cho phép khi policy không khả dụng", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("UNAVAILABLE");

    const result = await fx.invokeExport(fx.teacherA, fx.courseA.id);

    expect(result.status).toBe(503);
    expect(fx.jobs.createdCount()).toBe(0);
  });
});
```

**Giới hạn:** đây mới là kiểm thử hợp đồng use case. Hãy bổ sung test với resource tenant B **thực sự tồn tại**, test quyền worker tại DB/IAM, đường tải qua storage và trường hợp policy đổi trong lúc job chờ.

Một test dùng mock trả `DENY` và nhìn thấy `403` có thể PASS dù URL tải khác hoàn toàn bỏ qua `ExportUseCase`. Cần kiểm tra đường thực thi end-to-end.

## 19. Phát hiện sai lệch kiến trúc bằng quy tắc tự động

Khi hệ thống phát triển, các module dễ bị liên kết lại bằng đường import trực tiếp hoặc shared helper nguy hiểm. Có thể đặt những quy tắc:

| Quy tắc | Mục đích | Kiểm chứng |
| --- | --- | --- |
| Controller không import admin DB adapter | Buộc đi qua use case có hợp đồng | Static architecture/import check |
| `Exports` không gọi API sửa điểm | Giữ hành động và quyền hẹp | Dependency + contract test |
| Module không tự tạo role/admin bypass | Tránh nhiều cơ chế phân quyền | Review API và policy linter |
| Parser không tham chiếu secret quản trị | Giới hạn quyền và dependency | Config/IAM tests |
| Không có cyclic dependency giữa domain và infra | Tránh đường phụ thuộc khó phân tích | Dependency graph |
| Module mới phải có owner và threat review khi xử lý dữ liệu nhạy cảm | Giữ trách nhiệm quản trị | PR template và kiểm tra release |
| Mở endpoint/queue/storage mới phải cập nhật ma trận quyền | Không bỏ sót attack surface | API inventory và test kế thừa |

Quy tắc tự động **phát hiện một lớp sai lệch**, không chứng minh hệ thống an toàn tuyệt đối. Sau triển khai cần so sánh với quyền IAM, policy mạng và cổng thật.

### Quy trình thay đổi một module bảo mật

1. Ghi mục tiêu nghiệp vụ và tài sản bị tác động.
2. Nêu interface và các bất biến cũ/mới.
3. Đánh dấu trust boundary bị thay đổi.
4. Cập nhật quyền workload nếu có nhu cầu thật; không cấp wildcard cho tiện.
5. Bổ sung positive/negative tests và fault tests phù hợp.
6. Soát dependency mới, thông tin xác thực và đường giao tiếp bổ sung.
7. Kiểm tra trên staging và cấu hình thực tế sau triển khai.

## 20. Case study: tái cấu trúc chức năng xuất bảng điểm

### 20.1. Thiết kế ban đầu

Ứng dụng có một `ReportController` vừa xác thực, vừa tra phân công, vừa truy vấn tất cả bảng điểm và ghi CSV vào bucket. Một `GenericWorker` dùng credential DB admin để hỗ trợ nhiều loại job. API tải chỉ cần `jobId`.

Nhóm muốn bổ sung quyền xuất báo cáo cho người được ủy quyền tạm thời. Một developer thêm flag `isDelegate` vào controller; worker và download API không dùng cùng thông tin về thời hạn hoặc phạm vi. Quyền có thể bị đánh giá sai trên đường xử lý sau đó.

### 20.2. Những rủi ro cần giải quyết

| Risk ID | Lỗi kiến trúc | Hậu quả |
| --- | --- | --- |
| R1 | Quyết định quyền ở nhiều controller | Một đường có thể thiếu kiểm tra |
| R2 | Tenant lấy từ request | Đọc dữ liệu trường khác |
| R3 | Worker dùng DB admin | Sự cố worker có thể ảnh hưởng điểm toàn hệ thống |
| R4 | Tải chỉ bằng `jobId` | Ai biết mã job có thể truy cập báo cáo |
| R5 | Quyền ủy quyền tạm không có phạm vi/hết hạn rõ | Quyền vẫn được dùng sau khi thu hồi |
| R6 | Public bucket làm đường tải phụ | Bỏ qua phân quyền tại API |
| R7 | Thư viện export cần quyền quá rộng | Tăng blast radius và khó kiểm thử |

### 20.3. Thiết kế module mới

**Authorization:** đánh giá actor/action/resource/tenant/quan hệ/thời gian, trả `ALLOW/DENY/UNAVAILABLE`.

**Exports:** xác minh quyền tạo job, gắn scope đáng tin, quản lý trạng thái và idempotency.

**ExportWorker:** xử lý job đã xác minh trong phạm vi, dùng DB role chỉ đọc cần thiết, ghi private storage.

**Downloads:** xác minh quyền người tải trên report và nguồn dữ liệu, kiểm soát thu hồi và URL tải theo chính sách.

**Grades:** bảo vệ bất biến điểm, giới hạn dữ liệu theo tenant và những hành động có thể thực thi.

**Infrastructure:** cung cấp adapters có quyền hẹp, thay vì một admin client dùng chung cho mọi module.

### 20.4. Risk → control → verification

| Risk | Quyết định module/boundary | Test |
| --- | --- | --- |
| R1 | Mọi use case nhạy cảm dùng policy contract chung, có PEP | Đường tạo/tải/worker đều kiểm tra điều kiện phù hợp |
| R2 | Tài nguyên lấy theo tenant đã xác thực | Thử ID thật ở tenant khác không nhận dữ liệu |
| R3 | Worker identity và DB grants riêng | Worker không thể `UPDATE grades` |
| R4 | `DownloadUseCase` đánh giá quyền theo report | Dùng `jobId` của người khác bị từ chối |
| R5 | Ủy quyền có scope/thời hạn và chính sách thu hồi | Test hết hạn, bị thu hồi lúc job chờ/lúc tải |
| R6 | Storage private, đường tải có kiểm soát | Không tải công khai; kiểm tra URL hết hạn |
| R7 | Interface đọc điểm giới hạn phạm vi, dependency được rà soát | Contract + kiểm tra quyền adapter |

### 20.5. Điều gì thực sự tốt hơn?

- Bổ sung quyền ủy quyền tạm thời có một mô hình rõ và điểm thực thi xác định.
- Một thay đổi policy có thể được kiểm thử trên các đường truy cập liên quan.
- Worker, API và storage có thể được cấp **năng lực đúng nhiệm vụ**.
- Dữ liệu chéo tenant không được phép đi qua interface chỉ vì caller có `courseId`.
- Bằng chứng review, kiểm thử và kiểm soát drift có thể gắn với module/owner.

**Đánh đổi:** thêm interface, adapter, contract tests và khả năng có thêm IPC/latency nếu tách service. Nếu policy service tập trung bị lỗi, nhiều đường có thể cùng chịu ảnh hưởng; phải thiết kế độ sẵn sàng và hành vi không mở quyền. Nếu các module vẫn cùng process/DB admin credential, modularity chỉ mới cải thiện cấu trúc, **chưa giảm hết blast radius runtime**.

## 21. Modular monolith hay microservices: chọn theo rủi ro

| Tiêu chí | Modular monolith | Microservices |
| --- | --- | --- |
| Phân trách nhiệm code | Có thể rất rõ qua package/interface | Có thể rõ nếu API và ownership tốt |
| Ranh giới runtime | Thường chung process/identity | Có thể tách process/identity/network |
| Độ phức tạp vận hành | Thường thấp hơn | Nhiều service, secret, certificate, endpoint, deploy |
| Consistency/giao dịch | Có thể dễ giữ hơn trong một DB/giao dịch | Có thể cần giao thức/saga/idempotency |
| Blast radius | Có thể lớn nếu dùng chung quyền | Có thể nhỏ hơn nếu thực sự cô lập quyền/dữ liệu |
| Bề mặt tấn công | Ít kênh mạng nội bộ hơn | Có thể thêm nhiều kênh và điểm cấu hình |
| Kiểm thử | Dễ test xuyên module trong một process | Cần contract/integration tests giữa service |

**Không có lựa chọn tự động an toàn hơn.** Một modular monolith được thiết kế tốt với quyền DB hợp lý và kiểm soát toàn bộ đường truy cập có thể phù hợp hơn hệ microservice phức tạp nhưng mỗi service đều mang token admin.

Tách service có giá trị khi **cần ranh giới triển khai và đặc quyền khác nhau**, ví dụ parser xử lý tệp chưa tin cậy cần sandbox riêng. Quyết định phải xét rủi ro, chi phí, độ phức tạp và khả năng vận hành.

## 22. Những ngộ nhận thường gặp

**“Chỉ cần chia code thành nhiều folder là an toàn.”** Folder và package giúp tổ chức code; không ngăn cùng process truy cập secret hoặc DB ngoài nhiệm vụ.

**“Một module auth chung làm mọi nơi tự động an toàn.”** Nếu có endpoint bypass hoặc worker không sử dụng PEP, policy đúng cũng không bảo vệ đường đó.

**“Layer càng nhiều càng bảo mật.”** Nhiều lớp không có trách nhiệm rõ làm tăng độ phức tạp; cần kiểm soát có tác dụng độc lập và giao diện dễ kiểm chứng.

**“Module sở hữu dữ liệu nên có thể cấp quyền DB admin cho nó.”** Quyền chỉ cần đủ cho thao tác đã được cấp; quyền quản trị thường cần tách khỏi workload nghiệp vụ.

**“Interface TypeScript có chữ Authorized là bằng chứng phân quyền.”** Type không thay cho kiểm tra runtime, nguồn principal đáng tin và quyền hạ tầng.

**“Microservices luôn giảm blast radius.”** Nếu chia sẻ identity, secret, DB admin và network mở, phạm vi tác động vẫn có thể rất lớn.

**“Đưa toàn bộ logic vào shared library là economy of mechanism.”** Thư viện chung quá rộng có thể làm sai một nơi lan tới mọi nơi; cần hợp đồng nhỏ, version và kiểm thử.

**“Bảo mật chỉ kiểm tra ở controller.”** Worker, API tải, batch, cache và storage có thể tạo đường tới cùng dữ liệu.

**“Một test unit PASS là đủ.”** Test mock không chứng minh IAM, DB grant hoặc NetworkPolicy hiệu lực tại runtime.

**“Bỏ lỗi kiểm tra quyền để tránh gián đoạn.”** Đó là fail-open, có thể làm mất kiểm soát; thiết kế fail-secure và độ sẵn sàng riêng.

## 23. Bài tập: chia module cho tính năng xuất báo cáo

Một hệ thống có `api`, `report-worker` và `database`. Hiện tại:

- `api` tự kiểm tra role `teacher` bằng một câu `if`.
- `report-worker` dùng tài khoản DB admin, đọc mọi tenant.
- `download-report` trả tệp khi có `jobId`.
- Cả `api` và `worker` tự triển khai logic kiểm tra phân công.
- Dữ liệu báo cáo được lưu trong bucket public.
- Một cờ `skipCheck` được bật từ request để hỗ trợ nội bộ.

### Yêu cầu

1. Đề xuất ít nhất **bốn module** với trách nhiệm và interface tương ứng.
2. Chỉ ra **ba ranh giới tin cậy** và **ba đường bypass** cần loại bỏ.
3. Viết **bốn bất biến bảo mật** cho tạo job, xử lý job, tải tệp và dữ liệu tenant.
4. Lập **sáu ca kiểm thử** gồm ít nhất một ca chéo tenant, một ca quyền bị thu hồi, một ca PDP lỗi.
5. Giải thích khi nào nên giữ modular monolith và khi nào cần cô lập worker thành service riêng.

### Hướng giải tham khảo

**Các module:** `Authorization` quản lý hợp đồng đánh giá quyền; `Exports` xác thực yêu cầu và tạo job trong phạm vi; `ExportWorker` xử lý job đã kiểm tra; `Downloads` kiểm tra quyền tải; `Grades` sở hữu cách truy xuất điểm theo tenant; `PrivateStorage` cấp thao tác lưu/tải có scope.

**Ranh giới:** client → API; API → queue → worker; worker/API tải → DB/bucket. Đường bypass: cờ `skipCheck`, truy cập DB admin từ worker, tải thẳng bằng `jobId`/bucket public.

**Bất biến:** không tạo job nếu actor thiếu quyền trên lớp; worker không đọc/sửa ngoài scope; không tải báo cáo khi thiếu quyền hiện hành theo chính sách; tenant A không đọc hoặc xuất dữ liệu tenant B.

**Sáu test:** giảng viên hợp lệ tạo job; giảng viên cùng tenant nhưng không được phân công bị từ chối; người tenant A yêu cầu lớp tenant B bị từ chối; worker không thể `UPDATE grades` bằng identity thật; sau thu hồi không được tải báo cáo theo hợp đồng; PDP timeout không tạo job. Bổ sung kiểm tra bucket private, `jobId` của người khác và cờ client tự khai bị bỏ qua.

**Trade-off:** modular monolith phù hợp nếu một process và một nhóm triển khai vẫn có thể giữ hợp đồng, độ phức tạp vận hành thấp và rủi ro trong giới hạn chấp nhận. Parser hoặc worker xử lý đầu vào rủi ro cao, cần identity/sandbox và quyền khác biệt là lý do cân nhắc tách deployment; tách service không tự động tạo bảo mật.

## 24. Mẫu quyết định kiến trúc

```text
Decision: MOD-01 – Module hóa luồng xuất bảng điểm.
Goal: Bảo vệ dữ liệu điểm theo lớp/tenant, giảm đường bypass quyền.

Before:
- HTTP controller làm toàn bộ authz, truy vấn và lưu tệp.
- Worker có DB admin role, đường tải tin jobId.

Modules:
- Authorization: actor/action/resource/context -> decision.
- Exports: tạo job có scope sau ALLOW.
- Grades: cung cấp read interface có giới hạn.
- ExportWorker: đọc job, ghi báo cáo private.
- Downloads: kiểm tra quyền tải tại thời điểm yêu cầu.

Trust boundaries:
- Client -> API; API -> queue/worker; workload -> DB/storage.

Invariants:
- Không ALLOW -> không tạo job hoặc dữ liệu nhạy cảm.
- Không cross-tenant; không tin tenantId từ client/message.
- Worker không sửa điểm; jobId không tự là quyền tải.
- Lỗi PDP/storage không tạo fallback mở quyền.

Controls:
- Contract và PEP ở API, worker, download.
- Identity/IAM/DB grants và storage private.
- Test allowed/denied, thu hồi quyền và lỗi phụ thuộc.

Trade-offs:
- Tăng số interface/test; có thể tăng latency khi tách service.
- Policy tập trung cần tính sẵn sàng và quan sát.

Residual risks:
- Sai lệch cấu hình triển khai, token bị lộ, quyền hợp lệ bị lạm dụng.
Verification:
- Contract tests + integration tests + runtime IAM/DB/storage checks.
Review trigger:
- Thêm action, endpoint, worker, DB grant, queue hoặc dependency mới.
```

## 25. Checklist review modularity hỗ trợ bảo mật

- [ ] Các module có trách nhiệm và tài sản rõ ràng?
- [ ] Giao diện công khai nhỏ, không xuất quyền DB/admin tùy ý?
- [ ] Hướng dependency và các đường gọi trực tiếp ngoài use case được kiểm soát?
- [ ] Phân biệt rõ module code với boundary được thực thi tại runtime?
- [ ] Đã xác định các trust boundary cùng nguồn dữ liệu chưa tin cậy?
- [ ] Authentication và authorization không bị gộp thành “đăng nhập là đủ quyền”?
- [ ] Quyền được đánh giá theo actor, action, resource, tenant, context và thời gian?
- [ ] Có PEP phù hợp ở API, worker, batch, đường tải và các đường phụ?
- [ ] Không có cờ bypass, header nội bộ tự khai hoặc cache quyền vô thời hạn?
- [ ] Các module giữ bí mật/dữ liệu nhạy cảm chỉ cấp quyền cho đúng workload?
- [ ] Data module và adapter hạn chế đọc/ghi theo tenant và nhiệm vụ?
- [ ] Module xử lý tệp chưa tin cậy có cần runtime isolation riêng?
- [ ] Queue/job có hợp đồng schema, nguồn và phạm vi, không tự là bằng chứng quyền?
- [ ] Trạng thái lỗi `DENY/UNAVAILABLE` rõ, không tạo fallback mở quyền?
- [ ] Các dependency, thư viện mật mã và parser có owner và quy trình cập nhật?
- [ ] Có kiểm tra import/dependency, secret, IAM và cấu hình triển khai trong CI?
- [ ] Có positive/negative tests với đối tượng thật khác tenant và ca quyền bị thu hồi?
- [ ] Negative test có xác minh DB, job, tệp và các side effect không thay đổi trái phép?
- [ ] Đã đánh giá chi phí của modular monolith so với tách microservice?
- [ ] Quyết định, bằng chứng, khoảng trống kiểm chứng và residual risk có owner?

## 26. Điểm cần ghi nhớ

**Modularity hỗ trợ security** bằng cách chia hệ thống theo **trách nhiệm, hợp đồng và giao diện có thể kiểm chứng**. Khi module có kết dính cao và phụ thuộc rõ ràng, nhóm dễ thống nhất phân quyền, giảm đường bypass, thu hẹp quyền cần thiết, cô lập nơi xử lý đầu vào rủi ro và kiểm tra tác động của thay đổi. Nhưng **một module trong code không tự là một ranh giới bảo mật**: phải bảo vệ những điểm vượt ranh giới bằng xác thực, phân quyền, quyền dữ liệu, IAM, mạng và cơ chế xử lý lỗi phù hợp. Giá trị bảo mật của modularity chỉ được chứng minh khi mọi đường tới tài sản nhạy cảm đều giữ đúng bất biến và có **bằng chứng từ kiểm thử cùng quyền hiệu lực**, không phải vì sơ đồ có nhiều hộp.
