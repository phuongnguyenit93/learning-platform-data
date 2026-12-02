# Ngăn in dữ liệu: Kiểm soát Data Loss Prevention tại luồng in giấy và in ra tệp

Một nhân viên hỗ trợ được phép xem hồ sơ khách hàng trên ứng dụng nội bộ. Họ nhấn **Print**, hệ điều hành chuyển tài liệu tới print spooler rồi gửi máy in ở khu vực chung. Tài liệu chứa email, mã giao dịch và ghi chú nhạy cảm bị để quên trên khay. Trong một tình huống khác, người dùng chọn **Print to PDF**, lưu một bản không còn kiểm soát được trong thư mục cá nhân, rồi gửi nó qua ứng dụng chat hoặc tài khoản đám mây ngoài tổ chức.

Cả hai đều là **luồng dữ liệu rời khỏi phạm vi quản lý ban đầu**. Chỉ cấp quyền đọc ứng dụng, che một trường trên màn hình hoặc mã hóa database không đủ để ngăn in ra giấy, xuất thành tệp và phát tán bản sao.

**Ngăn in dữ liệu (Print Data Loss Prevention, gọi tắt print DLP)** là tập hợp chính sách và kiểm soát giúp **ngăn, hạn chế, cảnh báo hoặc cho phép có điều kiện** khi một người hoặc workload muốn đưa dữ liệu sang máy in vật lý, máy in ảo, PDF hay luồng in từ xa. Quyết định phải xét **mục đích sử dụng, mức phân loại dữ liệu, tài sản, trường/bản ghi, người thực hiện, thiết bị, đích in và trạng thái công việc**, thay vì chỉ dựa vào nút Print.

Bài thuộc chương **Data loss prevention** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích xử lý và chia sẻ đến masking, giới hạn thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **đọc, tải xuống, export, in giấy, in qua máy in ảo và chụp ảnh màn hình** trong mô hình rủi ro rò rỉ dữ liệu.
- Mô tả đường đi của print job qua **application, browser/desktop, OS, driver, spooler, print server, network, máy in và khay giấy**.
- Lập chính sách **classification–role–purpose–device–destination–action** với kết quả DENY, ALLOW, APPROVAL, SECURE_RELEASE và MONITOR.
- Phối hợp **RBAC/ABAC, endpoint DLP, quản lý thiết bị, print server, VDI và ứng dụng** để tránh kỳ vọng một lớp kiểm soát bao phủ mọi đường.
- Thiết kế **field omission, report projection, redaction, watermark, secure print release, giới hạn số lượng và vòng đời tệp/spool** đúng mục đích.
- Nhận diện giới hạn kiểm soát trước **Print to PDF, remote printing, BYOD, USB printer, ảnh chụp giấy và các luồng đi vòng**.
- Viết policy YAML, pseudocode, ví dụ Java/Spring Boot, sơ đồ Mermaid, event audit, test matrix và runbook sự cố.
- Đánh giá hiệu lực bằng **end-to-end tests, số lần in ngoài phạm vi, bản in bỏ quên, bản sao còn tồn và bằng chứng xử lý**.

> **Phạm vi:** “Ngăn in dữ liệu” ở đây là **DLP cho hành vi in tài liệu ra giấy hoặc ra tệp**; không phải lỗi chương trình ghi dữ liệu vào hàm **print()**, stdout hoặc application logs. Log là một luồng có thể bị ảnh hưởng nhưng có biện pháp bảo vệ riêng. Các chính sách và thời gian lưu là ví dụ kỹ thuật, không phải quy định pháp lý chung.

## 1. Vì sao in tài liệu là một kênh rò rỉ dữ liệu?

Một nhân viên có quyền xem thông tin chưa chắc có lý do để **tạo một bản sao giấy hoặc tệp**:

- Bản giấy bị bỏ quên trên khay hoặc máy in dùng chung.
- Người không có quyền nhận được giấy in do nhầm printer.
- File **Print to PDF** được lưu ngoài kho quản trị, upload hoặc gửi đi.
- Print spool file, driver cache, print-server queue hoặc ổ cứng máy in còn dữ liệu nhạy cảm.
- Người dùng tạo bản in nhiều trang, nhiều bản sao, hoặc cố ý in nhiều lần để thu thập dữ liệu.
- Một workflow xuất tài liệu bị dùng để bỏ qua nút Download vốn đã được kiểm soát.
- Dữ liệu trong tài liệu chưa được phân loại, hoặc label mất đi khi render.
- Watermark/label không xuất hiện trên trang cuối hoặc biến mất khi chuyển định dạng.

**Một bản in là một bản sao mới**, với vị trí, người giữ, mục đích, quyền và vòng đời riêng. Không thể giả định chính sách retention của dữ liệu nguồn tự làm bản giấy biến mất.

### 1.1. Các mục tiêu của print DLP

1. **Ngăn in khi mục đích không cần**, đặc biệt với dữ liệu nhạy cảm hoặc số lượng lớn.
2. **Giảm nội dung trước khi in**: ẩn field, tạo bản tổng hợp hoặc phiếu chỉ chứa dữ liệu cần.
3. **Giới hạn người in và đích nhận**: identity, tenant, case, printer đã quản lý.
4. **Kiểm soát quá trình phát hành giấy**: xác thực người nhận tại máy và tránh để lại tài liệu.
5. **Bảo vệ bản tạm và bản dẫn xuất**: PDF, spool, cache, máy in, print server.
6. **Tạo bằng chứng**: quyết định in, số trang, printer, purpose, policy version và kết quả release.
7. **Duy trì nghiệp vụ hợp lệ**: không chặn mọi trường hợp cần in chứng từ đã được phê duyệt.
8. **Giới hạn tác động của các đường đi vòng** bằng các kiểm soát độc lập.

### 1.2. Không đồng nhất các thao tác

| Hoạt động | Hành vi dữ liệu | Kiểm soát bổ sung |
|---|---|---|
| **View** | Đọc trong ứng dụng | RBAC, tenant, field/record scope |
| **Download** | Nhận một file trên thiết bị | File/export policy, DLP thiết bị |
| **Export** | Tạo dữ liệu có thể chia sẻ | Approval, field allowlist, recipient và retention |
| **Print giấy** | Tạo bản vật lý | Print policy, secure release, khay và hủy giấy |
| **Print to PDF** | Tạo một tệp từ đường render in | Virtual printer control, tệp đầu ra, DLP lưu/chia sẻ |
| **Remote printing** | Chuyển job qua môi trường khác | VDI/remote policy, destination mapping |
| **Capture ảnh** | Dùng screenshot/camera | Giới hạn thiết bị/ứng dụng, môi trường, đào tạo; không hứa chặn tuyệt đối |
| **Copy/paste** | Chuyển dữ liệu qua clipboard | Endpoint/clipboard controls khi phù hợp |

**Nút Print bị vô hiệu hóa** không đảm bảo ngăn Download → mở bằng ứng dụng khác → Print. Chính sách phải xét **toàn tuyến dữ liệu và phương thức tương đương**.

## 2. Vòng đời một print job

Một đường đi tiêu biểu, tùy hệ điều hành và sản phẩm:

~~~mermaid
flowchart TD
    A["Người dùng/workload truy cập dữ liệu"] --> B["Ứng dụng kiểm tra view/print riêng"]
    B --> C["Tạo print view / PDF / document"]
    C --> D["Client/browser/desktop print API"]
    D --> E["OS print subsystem + driver"]
    E --> F["Print spooler / local temp files"]
    F --> G["Print server / queue (nếu có)"]
    G --> H["Mạng / giao thức / thiết bị in"]
    F --> H
    H --> I["Bộ nhớ/ổ đĩa máy in"]
    I --> J["Khay giấy / secure release"]
    D --> K["Virtual printer: Print to PDF / XPS / file"]
    K --> L["File cục bộ / sync / chia sẻ"]
    J --> M["Bản giấy được sử dụng / tiêu hủy"]
~~~

Có hệ thống gửi job trực tiếp từ ứng dụng tới printer hoặc service render, không đi qua tất cả bước trên. Cần **khảo sát đường đi thật**, không tự lấy sơ đồ minh họa thành bằng chứng đang có một print server kiểm soát.

### 2.1. Các thời điểm cần chính sách

- **Trước tạo tài liệu:** có nên tạo bản in không? Tài liệu cần chứa gì?
- **Trước gửi job:** actor, role, purpose, classification, device và destination có hợp lệ?
- **Trong spool/queue:** dữ liệu được lưu ở đâu, ai có thể đọc, có mã hóa/ACL/TTL?
- **Trước khi giấy ra:** có cần PIN/badge/secure release để người nhận đứng tại máy?
- **Sau in:** metadata, bản tạm, output PDF, giấy bỏ quên và quy trình hủy.

Nếu chỉ kiểm soát lúc người dùng bấm nút trong frontend, toàn bộ luồng sau đó có thể nằm ngoài phạm vi giám sát.

### 2.2. Điểm “print completed” nghĩa là gì?

Các trạng thái khác nhau:

| Trạng thái | Ý nghĩa có thể có |
|---|---|
| **REQUESTED** | Người dùng muốn in |
| **AUTHORIZED** | Chính sách cho phép hành vi trong phạm vi |
| **RENDERED** | Đã tạo output in |
| **SPOOLED** | Job đang nằm trong queue hoặc file tạm |
| **SUBMITTED** | Đã gửi sang subsystem/print server |
| **RELEASED** | Người nhận đã xác thực hoặc job đã được nhả tại máy |
| **DEVICE_PRINTED** | Thiết bị báo đã xử lý/in theo khả năng xác minh |
| **PAPER_COLLECTED** | Người phù hợp đã nhận giấy, nếu có quy trình ghi nhận |
| **CANCELED/FAILED** | Job bị hủy/lỗi, có thể còn tệp tạm |
| **UNVERIFIED** | Không đủ telemetry để kết luận |

Một thiết bị báo **PRINTED** không chứng minh bản giấy đã được đúng người lấy khỏi khay.

## 3. Classification không tự quyết định quyền in

Phân loại giúp xác định mức rủi ro, còn quyền in phải xét **đúng purpose và đúng data scope**.

| Nhãn minh họa | Hướng xem xét đối với in | Điều không được suy diễn |
|---|---|---|
| **PUBLIC đã duyệt** | Có thể cho in theo chính sách công bố | Tất cả dữ liệu không có label đều PUBLIC |
| **INTERNAL** | Thiết bị quản lý, scope công việc, giới hạn bản sao | Mọi nhân viên có thể in mọi tài liệu |
| **CONFIDENTIAL** | Default DENY hoặc approval/secure release theo use case | Người có quyền view tự có quyền print |
| **SECRET** | Hạn chế rất mạnh, trường hợp đặc biệt có kiểm soát | Watermark một mình đủ cho phép in |
| **PERSONAL_CONTACT** | Omit/mask khỏi báo cáo không cần email | Che vài ký tự làm dữ liệu vô danh |
| **FREE_TEXT/ATTACHMENT** | Kiểm tra nội dung, OCR, nhãn và provenance | Regex không thấy PII thì an toàn |
| **UNKNOWN/UNSCANNED** | Restrict/quarantine/review theo rủi ro | Mặc định cho in để không gián đoạn |

**Label không thay purpose authorization**. Một chuyên viên phân tích có thể được phép in báo cáo tổng hợp nhưng không được in bảng khách hàng thô, dù hai tài sản ở cùng hệ thống.

### 3.1. Quyền View, Print, Export và Reveal phải tách

Có thể định nghĩa các operation:

~~~text
booking:appointment:read_summary
support:ticket:read_assigned
support:ticket:print_approved_summary
report:aggregate:print
report:raw:export_approved
contact:email:reveal_for_case
data:high_classification:print_exception
print_job:approve
print_job:release
print_job:admin_queue
~~~

Một role được phép đọc ticket trong trình duyệt có thể không được **in attachment**, và một người quản trị máy in có thể được quản lý queue nhưng không có lý do đọc nội dung khách hàng.

### 3.2. Separation of Duties

Với bản in nhiều dữ liệu nhạy cảm, tách **người yêu cầu**, **người phê duyệt** và **người vận hành** khi mức rủi ro đòi hỏi. Không bắt buộc mọi tác vụ in thông thường phải được người khác ký duyệt; lựa chọn phải theo policy và tác động.

## 4. Ma trận quyền in theo mục đích và điểm đến

| Role/purpose | Loại dữ liệu | Hành vi in có thể được duyệt | Kiểm soát cần có |
|---|---|---|---|
| Customer / chứng từ của mình | Chứng từ không chứa trường ngoài phạm vi | In của chính mình | Owner/tenant check, output minimization |
| Support agent / case đang xử lý | Tóm tắt ticket được phân công | In khi workflow có nhu cầu | Field allowlist, approval nếu cần |
| Support lead / escalation | Nội dung case có giới hạn | In có điều kiện | Phạm vi team, record, watermark, secure release |
| Report viewer / phân tích | Số liệu tổng hợp | In report aggregate | Không nhận email/notes thô |
| Report builder / lập báo cáo | Dữ liệu sau projection | In trong phạm vi report đã duyệt | Schema/record scope và reviewer |
| Security analyst / incident | Bằng chứng được cấp trong case | Có thể cần bản in theo thủ tục | Chain-of-custody, hạn chế thiết bị và bản sao |
| Platform operator / vận hành | Health/metrics | In sơ đồ/quy trình phù hợp | Không tự in raw PII từ DB |
| Vendor / chẩn đoán | Dữ liệu trong thỏa thuận | Mặc định không in ngoài điều khoản | Recipient/contract scope, môi trường quản lý |
| Retention executor / xử lý dữ liệu | Manifest đã phê duyệt | Không cần quyền in raw records | Tách execution với export/print |

Đây là **ma trận ví dụ**, không phải quyền đã được cấp. Khi triển khai cần ánh xạ tới asset, field, record, tenant, purpose, classification, expiry, printer class và bằng chứng phê duyệt.

## 5. Điều kiện của một quyết định Print DLP

Một chính sách có thể dùng các biến:

| Biến | Giá trị được xác minh từ đâu? | Rủi ro nếu tin client |
|---|---|---|
| Subject/role | Identity Provider, role assignment | User tự khai là manager |
| Tenant/team/case | Server-side resource/relationship registry | IDOR/BOLA, in hồ sơ tenant khác |
| Purpose | Purpose registry + workflow | Gắn “audit” để mở quyền in |
| Data asset/fields | Data catalog và projection | Tài liệu chứa trường mới chưa review |
| Classification/category | Label registry/scan tin cậy | Tự hạ nhãn thành PUBLIC |
| Destination/printer | Managed inventory + device identity | Chọn máy in cá nhân nhưng đặt tên như máy công ty |
| Endpoint posture | MDM/EDR/DLP agent status có xác minh | Thiết bị không quản lý tự báo “compliant” |
| Location/network | Policy và tín hiệu đáng tin | IP không phải danh tính thiết bị |
| Time/expiry | Approved access window | Quyền tạm vẫn còn trong cache |
| Volume/page count | Render metadata, quota/history | Chia nhỏ job để tránh ngưỡng |
| Approval | Approval registry với người duyệt | Gửi request tự có cờ approved |
| Output transformation | Renderer/redactor có version | PDF chứa lớp text ẩn chưa xóa |

Một điều kiện minh họa:

~~~text
ALLOW_PRINT =
    hasPermission(actor, "support:ticket:print_approved_summary")
    AND ticket.tenant == actor.verifiedTenant
    AND actor.isAssignedTo(ticket)
    AND purpose == "SUPPORT_ASSIGNED_CASE"
    AND content.fields subsetOf approvedSummaryFields
    AND classification within approvedPrintPolicy
    AND device.isManagedAndCompliant
    AND printer.isApprovedForDataClass
    AND printWindowAndApprovalStillValid
~~~

**Không dùng client-supplied request field như bằng chứng về quyền hoặc tình trạng máy in**.

## 6. Các quyết định policy: từ deny đến secure release

| Quyết định | Ý nghĩa | Khi có thể phù hợp |
|---|---|---|
| **DENY** | Không cho chuyển tài liệu sang đường in | Không có purpose/quyền, sai tenant, printer lạ |
| **ALLOW** | Cho in theo phạm vi được duyệt | Tài liệu phù hợp, rủi ro thấp |
| **ALLOW_REDUCED** | Chỉ in bản đã giảm dữ liệu | Báo cáo không cần email/notes |
| **REQUIRE_APPROVAL** | Chờ quyết định của người có thẩm quyền | Batch hoặc thông tin nhạy cảm có lý do |
| **SECURE_RELEASE** | Giữ job đến khi người nhận xác thực tại máy | Máy in dùng chung, tài liệu cần tránh bị bỏ quên |
| **WATERMARKED_PRINT** | Ghi nhận danh tính/mã việc in trên bản in | Răn đe/truy vết, không thay quyền |
| **MONITOR/ALERT** | Giám sát hoặc cảnh báo theo policy | Triển khai thử nghiệm, rủi ro chấp nhận có điều kiện |
| **QUARANTINE_REVIEW** | Dừng khi phân loại/định dạng không rõ | PDF scan không thể kiểm tra, label UNKNOWN |

**Monitor-only không đồng nghĩa ngăn rò rỉ**. Nó có thể hữu ích trong giai đoạn đo tác động nhưng không nên được mô tả là policy đang chặn.

### 6.1. Fail-closed và an toàn vận hành

Khi policy engine không truy cập được classification hoặc approval registry, không tự cho in dữ liệu nhạy cảm. Với quy trình sống còn có thể cần luồng khẩn cấp được phê duyệt, có audit và hậu kiểm, thay vì global fail-open.

## 7. Ngăn in ở ứng dụng: mạnh cho luồng do ứng dụng kiểm soát

Một web app có thể:

- Không tạo endpoint **Print/Export** nếu user không có permission.
- Dùng server-side renderer với **output DTO** theo purpose.
- Trả bản in có watermark, classification label và case reference khi được duyệt.
- Giới hạn số bản, khoảng thời gian, tenant và report scope.
- Gắn short-lived, single-use print authorization khi thật sự cần.
- Ghi metadata quyết định và trạng thái phát hành.

Nhưng **ứng dụng không thể dựa riêng vào việc ẩn nút Print** để kiểm soát mọi thao tác in từ browser hoặc công cụ khác. Khi nội dung đã render đầy đủ trong client, người dùng có thể dùng cơ chế in của hệ điều hành, lưu PDF, chụp ảnh hoặc dùng trình duyệt khác, tùy môi trường.

### 7.1. Cấm in bằng CSS/JavaScript: giới hạn

Có thể tạo CSS print chỉ in một summary hoặc hiển thị thông báo. Điều này hữu ích để **cải thiện trải nghiệm và giảm dữ liệu trong luồng bình thường**, nhưng:

- Không phải kiểm soát bảo mật vững chắc với người dùng chủ động vượt qua.
- Không ngăn screenshot/camera.
- Không bảo vệ raw HTML/JSON đã đến client.
- Không bao phủ ứng dụng khác đã tải file.
- Không nên được dùng làm bằng chứng doanh nghiệp đã chặn in thông tin nhạy cảm.

### 7.2. Thiết kế print view theo field allowlist

Ví dụ bản ticket nguồn có **ticketRef, status, contactEmail, notes, attachment**, nhưng bản in hỗ trợ chỉ cần:

~~~json
{
  "ticketRef": "ticket-demo-204",
  "status": "IN_PROGRESS",
  "issueCategory": "DELIVERY_ERROR",
  "errorCode": "NOTIFICATION_RETRY"
}
~~~

Không nên lấy full entity rồi trông chờ client xóa email. **Truy vấn projection** và render bản in đã giảm trường giúp tránh tạo bản tạm thừa.

## 8. Endpoint DLP: lớp thực thi ngoài ứng dụng

**Endpoint DLP** có thể theo dõi hoặc hạn chế thao tác in từ ứng dụng trên máy được quản lý, dựa trên khả năng của sản phẩm, hệ điều hành, print subsystem và cách nội dung đi qua pipeline.

Những điều cần xác minh:

1. Có kiểm soát được **physical printer** và **virtual printer/Print to PDF** không?
2. Có nhận biết **printer destination identity** đáng tin hay chỉ tên queue?
3. Có nhận diện **classification label** hoặc nội dung được hỗ trợ không?
4. Có giám sát được browser, Office/PDF viewer, desktop app, remote session không?
5. Có kiểm soát **USB printer, network printer, print server, IPP** theo sản phẩm không?
6. Máy **BYOD/unmanaged/offline** có nằm trong phạm vi không?
7. Hành vi khi DLP agent bị dừng, policy service offline, bản driver thay đổi?
8. Có log được **decision và job metadata** mà không giữ raw nội dung không?
9. Có chính sách exception tạm, owner và expiry?
10. Tỷ lệ false positive/negative và sự gián đoạn hoạt động?

**Không thể khẳng định “DLP chặn mọi phương thức in” chỉ vì một agent được cài.** Coverage phải được kiểm thử theo app, thiết bị, OS, driver và đích in cụ thể.

### 8.1. Managed endpoint và BYOD

- **Managed endpoint:** có thể triển khai agent, device posture, print policy và giám sát.
- **Unmanaged/BYOD:** khó bảo đảm kiểm soát đường in cục bộ; có thể cần hạn chế truy cập nội dung gốc, chỉ cấp thin client/VDI, dùng projection hoặc không cho thiết bị chưa quản lý truy cập thông tin cần chặn.
- **Offline endpoint:** cần hiểu cached policy và giới hạn của agent khi mất kết nối.

Không coi một thiết bị có VPN là thiết bị đã được quản lý hoặc tuân thủ.

### 8.2. Không lẫn DLP và EDR/MDM

MDM quản lý cấu hình/thiết bị, EDR tập trung vào an ninh endpoint, còn DLP có thể thực thi chính sách đối với dữ liệu. Sản phẩm thực tế có thể tích hợp nhiều khả năng, nhưng **chính sách của từng cơ chế vẫn phải được kiểm chứng**, không dựa vào tên loại sản phẩm.

## 9. Print server, queue và spooler

Ngay cả khi người dùng được phép in, dữ liệu có thể tồn trong:

- Local spool file.
- Print-server queue.
- Temporary rendered documents.
- Crash dumps hoặc diagnostic logs.
- Device memory/storage.
- Print job history hoặc preview thumbnail.
- Backup/snapshot của server.
- Hệ thống quản lý in của nhà cung cấp.

### 9.1. Kiểm soát đề xuất

| Vị trí | Kiểm soát cần xem |
|---|---|
| Workstation spool | Quyền file, mã hóa khi phù hợp, cleanup, agent policy |
| Print server | RBAC cho queue/admin, logging tối thiểu, patching |
| Mạng truyền job | Transport security theo giao thức/thiết bị hỗ trợ |
| Printer queue | Identity, quota, routing và job expiry |
| Printer device storage | Cấu hình lưu job, quyền quản trị, lifecycle xóa/reset |
| Secure release | PIN/badge/ID, release đúng người đúng máy |
| Paper tray | Giảm bản bỏ quên, vị trí máy in, thời gian chờ |
| Temp files | Có owner, retention, cleanup và verification |
| Print history | Metadata có mục đích/retention, không raw content |

Một máy in có ổ cứng hoặc bộ nhớ nội bộ có thể còn dữ liệu trong job history hoặc quá trình xử lý. Việc printer hiển thị “queue trống” không nhất thiết chứng minh toàn bộ dữ liệu đã biến mất khỏi mọi vùng lưu.

### 9.2. Transport security không thay access control

Dù print traffic được mã hóa trên mạng, nhân viên vẫn có thể in nhầm máy đặt ở sảnh. Mã hóa giúp giảm rủi ro trên đường truyền, không giải quyết **đúng người nhận và đúng bản giấy**.

### 9.3. Quản trị print server không có nghĩa đọc nội dung

Admin máy in cần xử lý queue, driver và sự cố, nhưng không mặc nhiên có quyền xem raw dữ liệu khách hàng. Audit của print server phải hạn chế nội dung lưu và người được xem, nhất là trong quy trình support bên thứ ba.

## 10. Secure print release và khay in

**Secure release / pull printing** giữ job cho đến khi người nhận xác thực tại thiết bị hoặc điểm phát hành. Nó giúp giảm giấy nằm sẵn trên khay nhưng không bảo đảm người đó sẽ bảo vệ bản giấy sau khi nhận.

Một workflow:

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu in"] --> B["Authorization + classification + purpose"]
    B --> C{"Được cho phép?"}
    C -- "Không" --> D["DENY + metadata audit"]
    C -- "Có" --> E["Render tài liệu tối thiểu"]
    E --> F["Giữ trong managed print queue"]
    F --> G["Người nhận đến máy in"]
    G --> H["PIN/badge/định danh được duyệt"]
    H --> I{"Identity và job còn hợp lệ?"}
    I -- "Không" --> J["Không phát hành / hủy theo TTL"]
    I -- "Có" --> K["Release đúng máy và job"]
    K --> L["In + ghi trạng thái và số trang"]
    L --> M["Nhận giấy / quản lý bản vật lý"]
    F --> N["Job hết hạn không nhận"]
    N --> J
~~~

### 10.1. Lưu ý khi thiết kế secure release

- PIN/badge phải chống chia sẻ/hijack theo khả năng sản phẩm.
- Không để job chờ vô hạn.
- Job hết hạn cần dọn theo policy, kể cả spool/temp copies.
- Người đã rời team hoặc bị thu hồi quyền không tự được nhận lại job.
- Nếu print job được release ở máy khác, phải kiểm tra máy đó có phù hợp data class.
- Máy in ở không gian chung có thể cần kiểm soát vật lý và giám sát phù hợp.
- Watermark và trang bìa không thay thế người nhận xác thực.

### 10.2. Người dùng có thể không lấy giấy

Nếu thiết bị có telemetry **job completed** nhưng không biết ai đã lấy giấy, audit phải ghi đúng mức chứng cứ. Có thể áp quy trình vệ sinh khay, secure shred bins và báo cáo giấy bỏ quên, thay vì giả định completed = delivered to authorized person.

## 11. Print to PDF và virtual printers

**Print to PDF** thường chuyển nội dung render thành một file; đây là một kiểu **tạo bản sao điện tử**, không phải bản giấy. Một chính sách cấm in ra máy giấy nhưng cho phép mọi virtual printer có thể khiến dữ liệu rời khỏi kho quản lý dễ dàng.

Rủi ro:

- PDF được lưu vào thư mục cá nhân và tự động sync ra cloud.
- Người dùng dùng virtual printer khác thay cho công cụ PDF mặc định.
- Ứng dụng render file trước khi user chọn điểm đến.
- PDF chứa hidden text layer, metadata, attachments, links hoặc dữ liệu không cần.
- File sau in được upload/email/chat cho người nhận ngoài mục đích.
- Watermark/label của source có thể không còn trong PDF output.

### 11.1. Chiến lược chính sách

- Xem **Print to PDF** như **file export** có chính sách riêng.
- Với dữ liệu nhạy cảm, chỉ tạo PDF qua **server-side export đã được phê duyệt** nếu có thể kiểm soát phạm vi.
- Endpoint policy có thể chặn virtual printers được hỗ trợ; **phải kiểm tra coverage thực tế**, không dựa vào tên printer.
- Output file nên được phân loại, gắn owner, purpose, recipient và retention.
- Không tự tạo tệp PDF trung gian khi không có use case.
- Xem các đường **Save As, Download, screenshot, clipboard và remote print** như những luồng liên quan cần kiểm soát riêng.

**Không thể chặn mọi cách tái tạo thông tin từ màn hình bằng một cấu hình print.** DLP là giảm rủi ro có lớp bảo vệ, không phải lời hứa tuyệt đối.

### 11.2. Watermark không thay redaction

Một PDF chứa email ngoài mục đích kèm chữ **CONFIDENTIAL** vẫn chứa email. Để giảm rò rỉ, nên loại field trước khi render, sau đó mới cân nhắc watermark để truy vết/răn đe.

## 12. VDI, remote desktop và remote printing

Trong môi trường VDI/remote desktop, có thể có:

- In từ ứng dụng remote tới printer của máy local.
- Printer redirection từ session sang endpoint.
- Universal print driver hoặc cloud print service.
- Clipboard và drive redirection.
- Screenshot/recording và upload file qua client.
- Chính sách áp tại server session, client endpoint hoặc cả hai.

Một hệ thống không nên chỉ chặn print trong VDI nhưng cho phép **print redirection** tới máy in cá nhân không được quản lý.

### 12.1. Các câu hỏi thiết kế

1. Actor có quyền truy cập tài liệu theo tenant/case không?
2. VDI session dùng data classification policy nào?
3. Printer redirection có được bật với data class đó?
4. Local endpoint có được quản lý và có DLP không?
5. Job được render/spool ở server hay client?
6. File **Print to PDF** có thể lưu ở local device không?
7. Session kết thúc thì temp/spool files được dọn thế nào?
8. Có khả năng lấy bằng chứng từ remote print server và endpoint không?

Có thể chọn **không cho redirection** ở một số session nhạy cảm và cung cấp managed secure-release print service cho nhu cầu được duyệt. Mọi lựa chọn đều cần test theo nền tảng VDI cụ thể.

## 13. Phân loại và giảm dữ liệu trong bản in

Một bản in chỉ phục vụ **đối soát tình trạng cuộc hẹn** không nhất thiết có:

- Email/điện thoại đầy đủ.
- Ghi chú tự do chứa dữ liệu nhạy cảm.
- Session tokens, API keys, headers hoặc debug details.
- Địa chỉ cá nhân nếu purpose chỉ cần mã đơn.
- Dữ liệu tenant khác.
- Lịch sử chỉnh sửa không liên quan.
- Attachments ngoài phạm vi.

### 13.1. Chọn bản in chuyên dụng

Thay vì in trang chi tiết đầy đủ, thiết kế:

- **Appointment summary:** mã tham chiếu, ngày giờ, trạng thái, tên dịch vụ.
- **Incident technical sheet:** error code, service version, request reference.
- **Monthly report:** số liệu aggregate đã được duyệt.
- **Case-specific evidence:** trường cần cho điều tra, có phê duyệt và chain-of-custody khi cần.

Có thể tạo nhiều template với **field allowlist** và labels rõ ràng. Một template chỉ cần 4 trường thì không nên đọc hàng chục field có PII rồi xóa sau khi tạo PDF.

### 13.2. Free text và attachment

Khi bản in chứa ghi chú tự do hoặc file đính kèm, không thể chỉ kiểm tra tên field. Cần phân loại nội dung, redaction phù hợp, scan và review theo độ nhạy. Với PDF, overlay hình đen trên văn bản không chứng minh đã xóa dữ liệu khỏi text layer của file xuất.

### 13.3. Metadata của bản in

Một bản in có thể cần:

- Classification và purpose.
- Mã tài liệu an toàn, version.
- Người yêu cầu/bộ phận theo chính sách.
- Số trang hoặc số thứ tự copy.
- Thời điểm tạo, trạng thái xử lý.
- Hướng dẫn giữ/bàn giao/hủy bản giấy.

Không gắn email, mã định danh cá nhân hoặc case secret trực tiếp vào watermark chỉ vì tiện truy vết. **Watermark cũng có thể trở thành một nguồn tiết lộ.**

## 14. Giới hạn trang, số bản và chống in số lượng lớn

Không nên chỉ chặn một job có hơn N trang: một actor có thể chia thành nhiều job nhỏ, nếu được hệ thống cho phép.

Một kiểm soát thực tế cần xét:

- Số trang/job và số copies/job.
- Số job trong một cửa sổ được duyệt.
- Volume theo actor, role, tenant, asset và sensitivity.
- Nhiều thao tác in đối với cùng dữ liệu.
- In theo batch hoặc truy cập bất thường liên tục.
- Purpose và approval cho bulk printing.
- Khả năng truy xuất và hủy các job chưa release.

Giới hạn số lượng **không thay thế việc kiểm tra quyền từng record**. Một bản in một trang chứa secret có thể rủi ro hơn hàng chục trang public.

## 15. YAML: chính sách print DLP gắn dữ liệu và mục đích

Mẫu dưới đây là **schema minh họa do bài học đề xuất**, không phải cấu hình nguyên bản của Windows, macOS, Linux, MDM, DLP vendor hoặc print server. Những tham chiếu phải được liên kết với registry và approval thực tế khi triển khai.

~~~yaml
policy_id: BOOKING_PRINT_DLP_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-security-data-owner
policy_version: 1
state: APPROVED_EXAMPLE

inventory:
  asset_catalog_ref: BOOKING_DATA_CATALOG_V3
  classification_registry_ref: BOOKING_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2
  managed_printer_registry_ref: ENTERPRISE_PRINTERS_V2
  managed_endpoint_registry_ref: ENDPOINT_POSTURE_V2

defaults:
  unknown_user_or_role: DENY
  unknown_asset_or_label: RESTRICT_AND_REVIEW
  unknown_purpose: DENY
  unknown_printer: DENY
  unmanaged_endpoint_sensitive_print: DENY
  unknown_virtual_printer: DENY
  unscannable_content: QUARANTINE_AND_REVIEW
  no_implicit_view_to_print_permission: true
  no_client_asserted_approval: true

operations:
  - PRINT_PHYSICAL
  - PRINT_TO_FILE
  - PRINT_REMOTE
  - PRINT_BULK
  - RELEASE_JOB

policies:
  APPOINTMENT_SUMMARY:
    purpose_id: SERVE_APPROVED_APPOINTMENT
    required_permission: appointment:summary:print
    record_scope: VERIFIED_OWN_OR_ASSIGNED_RECORD
    allowed_fields:
      - appointment_ref
      - appointment_time
      - appointment_status
      - service_name
    prohibited_fields:
      - raw_contact_email
      - authentication_tokens
      - unrestricted_notes
    endpoint_posture: MANAGED_AND_COMPLIANT
    destinations:
      physical_printers: APPROVED_OFFICE_PRINTERS
      virtual_printers: DENY
    result: SECURE_RELEASE
    watermark_policy_ref: INTERNAL_DOCUMENT_MARKING_V2
    job_ttl_policy_ref: PRINT_QUEUE_LIFECYCLE_V2

  MONTHLY_BOOKING_REPORT:
    purpose_id: MONTHLY_COUNTS_REPORTING
    required_permission: report:aggregate:print
    source_data_product_ref: BOOKING_MONTHLY_AGGREGATES_V2
    output_classification_ref: AGGREGATE_REPORT_REVIEW_V2
    destinations:
      physical_printers: APPROVED_OFFICE_PRINTERS
      virtual_printers: REQUIRE_SEPARATE_EXPORT_APPROVAL
    result: ALLOW_WITH_OUTPUT_VALIDATION

  HIGH_CLASSIFICATION_CASE:
    purpose_id: APPROVED_CASE_INVESTIGATION
    required_permission: print:classified_case:approved
    case_assignment_required: true
    approval_registry_ref: CASE_PRINT_APPROVALS_V3
    allowed_printer_class: CONTROLLED_SECURE_RELEASE
    virtual_printers: DENY
    result: REQUIRE_APPROVAL_AND_SECURE_RELEASE
    output_validation_required: true
    physical_custody_procedure_ref: CLASSIFIED_PAPER_HANDLING_V2

  PLATFORM_DIAGNOSTICS:
    purpose_id: SYSTEM_PERFORMANCE_TROUBLESHOOTING
    required_permission: platform:diagnostics:print
    fields_allowlist:
      - route_template
      - error_code
      - service_version
      - safe_correlation_ref
    exclude_customer_payloads: true
    result: ALLOW_ONLY_REDUCED_OUTPUT

endpoint_controls:
  print_to_pdf_classification_policy_ref: VIRTUAL_PRINT_RESTRICTIONS_V2
  remote_printer_redirection_policy_ref: VDI_PRINTING_RESTRICTIONS_V2
  agent_unavailable_sensitive_data: DENY_OR_REVIEW
  log_decision_without_document_body: true

print_service:
  release_method_ref: MANAGED_RELEASE_POLICY_V2
  require_job_identity_binding: true
  delete_unreleased_jobs_after_policy_expiry: true
  spool_cleanup_procedure_ref: PRINT_SPOOL_LIFECYCLE_V2
  restrict_queue_admins: true
  default_no_raw_document_audit: true

lifecycle:
  paper_handling_ref: SENSITIVE_PAPER_HANDLING_V2
  print_to_file_retention_ref: EXPORT_FILE_LIFECYCLE_V2
  device_end_of_life_ref: PRINTER_STORAGE_SANITIZATION_V2
  backup_restore_policy_ref: PRINT_SERVER_RESTORE_V2

governance:
  new_printer_requires_review: true
  new_driver_requires_test: true
  new_field_requires_review: true
  new_user_role_requires_review: true
  new_endpoint_or_vdi_path_requires_test: true
  exception_requires_owner_and_expiry: true
  evidence_metadata_only: true
~~~

**APPROVED_EXAMPLE** chỉ nói đây là ví dụ trong bài học, không phải phê duyệt thật. Một YAML ghi **DENY** nhưng print server vẫn nhận job từ đường khác thì policy chưa được thực thi đúng.

### 15.1. Điều kiện không có trong policy

Nếu một tài liệu mang nhãn mới, được in từ ứng dụng mới hoặc dùng printer chưa inventory, engine không được mặc định cho phép để tránh lỗi. Cần DENY/REVIEW có owner và cách xử lý hợp lệ.

### 15.2. Policy version không phải document version

- **Policy version:** quyết định nào được áp khi actor yêu cầu in.
- **Document/source version:** nội dung cụ thể đã được đọc và render.
- **Rendered output version/hash:** bản in thực tế đã tạo.
- **Approval version:** quyết định phê duyệt còn hiệu lực.
- **Printer configuration/version:** destination và capability thực tế.

Khi dữ liệu hoặc classification thay đổi giữa approval và release, phải có cơ chế **recheck** theo phạm vi/rủi ro. Không sử dụng một approval cũ làm quyền in mọi phiên bản tài liệu.

## 16. Pseudocode: quyết định in và tạo bản tài liệu tối thiểu

~~~text
requestPrint(actor, assetRef, purposeId, destinationRef, options):
    identity = authenticate(actor)
    asset = catalog.getVerifiedAsset(assetRef)
    purpose = purposeRegistry.resolveForWorkflow(identity, purposeId)

    if identity is missing or asset is missing or purpose is missing:
        return DENY("UNVERIFIED_CONTEXT")

    rolePermissions = accessRegistry.getEffective(identity)
    destination = printerRegistry.getVerifiedDestination(destinationRef)
    posture = endpointRegistry.getVerifiedPosture(identity.endpointRef)

    if destination is missing or posture is unknown:
        return DENY_OR_REVIEW("UNVERIFIED_DESTINATION_OR_ENDPOINT")

    recordScope = authorization.getCurrentAllowedRecords(
        identity, asset, purpose
    )
    if recordScope is empty:
        return DENY("NO_AUTHORIZED_RECORDS")

    printPolicy = policyRegistry.getEffective(
        identity, rolePermissions, asset.classification,
        purpose, destination.kind, posture
    )
    if printPolicy is missing:
        return DENY_OR_REVIEW("UNKNOWN_PRINT_POLICY")

    if printPolicy.action == DENY:
        auditMetadataOnly(identity, assetRef, purposeId, destinationRef)
        return DENY

    if printPolicy.requiresApproval:
        approval = approvalRegistry.getCurrent(
            identity, assetRef, recordScope, purposeId, destinationRef
        )
        if not approval.isValidForCurrentVersion:
            return PENDING_APPROVAL

    projected = repository.readOnlyApprovedFields(
        asset, recordScope, printPolicy.allowedFields
    )

    rendered = printRenderer.renderMinimumDocument(
        projected,
        printPolicy.printTemplate,
        printPolicy.redactionRules,
        printPolicy.safeWatermark
    )

    if not validateRenderedDocument(rendered, printPolicy):
        return QUARANTINE_AND_REVIEW

    if not authorization.recheckCurrentState(identity, asset, recordScope):
        return DENY("STALE_ACCESS_DECISION")

    if destination.kind == VIRTUAL_PRINTER:
        return requireSeparateExportPolicy(rendered, identity, purpose)

    job = managedPrintService.submitToApprovedQueue(
        rendered,
        destination,
        identity,
        printPolicy.releasePolicy,
        printPolicy.queueTTL
    )

    auditMetadataOnly(
        actorRef = identity.safeRef,
        assetRef = asset.safeRef,
        purposeRef = purpose.safeRef,
        printerRef = destination.safeRef,
        policyVersion = printPolicy.version,
        jobRef = job.safeRef,
        action = "SUBMITTED"
    )
    return job.safeRef
~~~

**Đây là pseudocode**, không phải code production. Luồng thật cần xử lý transaction, concurrency, rendered file deletion, job retry, remote printer policies và nguyên tắc không lưu plaintext tùy tiện.

### 16.1. Không cho client tự quyết định printer an toàn

Một request có **printerName = Secure-Office-Printer** không chứng minh đó là máy in có kiểm soát. Phải xác minh destination với registry, identity/certificate hoặc cơ chế đáng tin của print infrastructure.

### 16.2. Phê duyệt phải có phạm vi

Một approval nên chứa **actor, purpose, asset, record/field scope, classification, destination class, tối đa số trang/copies nếu cần, expiry và reviewer**. Không cho dùng một approval của hồ sơ A để in hồ sơ B.

## 17. Spring Boot: endpoint in có kiểm soát

Ví dụ sau minh họa phương pháp kiểm tra authority ở service, không phải ứng dụng hoàn chỉnh. Các interface **PrintAuthorization**, **PrintProjectionReader**, **ApprovedPrintRenderer** phải được triển khai theo business scope.

~~~java
@Service
public class TicketPrintService {
    private final PrintAuthorization authorization;
    private final PrintProjectionReader reader;
    private final ApprovedPrintRenderer renderer;

    public TicketPrintService(
            PrintAuthorization authorization,
            PrintProjectionReader reader,
            ApprovedPrintRenderer renderer) {
        this.authorization = authorization;
        this.reader = reader;
        this.renderer = renderer;
    }

    @PreAuthorize("hasAuthority('ticket:print_approved_summary')")
    public PrintDocument createApprovedPrint(
            UUID ticketId,
            Authentication actor,
            String approvedPurpose) {

        // Không tin tenant, classification hoặc purpose chỉ do client tự khai.
        PrintScope scope = authorization.resolveCurrentScope(
                actor, ticketId, approvedPurpose);

        if (scope == null || !scope.isCurrentlyApproved()) {
            throw new AccessDeniedException("PRINT_NOT_AUTHORIZED");
        }

        TicketPrintView view = reader.readAuthorizedProjection(
                ticketId,
                scope.verifiedTenantId(),
                scope.verifiedTeamId()
        ).orElseThrow(() ->
                new AccessDeniedException("PRINT_OUT_OF_SCOPE"));

        // Renderer chỉ nhận các field đã được duyệt, không nhận raw entity.
        return renderer.renderSummary(view, scope.policyVersion());
    }
}
~~~

Trong thực tế, cần thêm **endpoint/device/printer policy, approval, watermark, rendered output validation, queue lifecycle và audit**. Annotation ở Spring Security chỉ kiểm tra authority minh họa; **nó không tự chứng minh actor được in đúng ticket hoặc đúng printer**.

### 17.1. Phản ví dụ: API cho in mọi dữ liệu chỉ dựa vào role

~~~java
// KHÔNG NÊN: đọc entity đầy đủ và trả bản render cho mọi ticket ID.
@PreAuthorize("hasRole('SUPPORT')")
public byte[] printTicket(UUID ticketId) {
    TicketEntity ticket = ticketRepository.findById(ticketId).orElseThrow();
    return pdfRenderer.renderFullTicket(ticket);
}
~~~

Rủi ro:

- IDOR/BOLA: đoán ID ticket tenant khác.
- Full entity chứa email/notes/attachment chưa được phân quyền.
- Không có print permission riêng.
- PDF có thể lưu ngoài phạm vi.
- Không có printer/secure-release policy.
- Renderer và temp files có thể tạo thêm bản sao.

**Kết quả đúng:** tách quyền view và print, lọc record tại repository, dùng DTO/projection, xét destination và duy trì DLP ở endpoint.

## 18. SQL: inventory và theo dõi print jobs bằng metadata

Một hệ thống quản lý in có thể lưu metadata để đối soát **ai yêu cầu gì, policy nào quyết định, job tới đâu và bản in có được release hay không**. Tuy nhiên, không nên tự tạo một “kho audit PDF” chứa bản đầy đủ cho mọi job.

Schema minh họa dưới đây chỉ lưu reference, trạng thái và scope:

~~~sql
CREATE TABLE controlled_print_jobs (
    job_id UUID PRIMARY KEY,
    actor_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    purpose_id TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    destination_ref TEXT NOT NULL,
    destination_kind TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    state TEXT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    release_deadline_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ,
    page_count INTEGER,
    copy_count INTEGER,
    verification_state TEXT NOT NULL
);
~~~

**Lưu ý:** dù chỉ chứa ID/ref, bảng này vẫn có thể liên kết với người dùng và hồ sơ nhạy cảm. Nó cần role, retention và quy trình truy xuất riêng.

### 18.1. Theo dõi job chưa release

~~~sql
SELECT
    destination_ref,
    state,
    COUNT(*) AS job_count
FROM controlled_print_jobs
WHERE state IN ('SUBMITTED', 'SPOOLED', 'AWAITING_RELEASE')
GROUP BY destination_ref, state
ORDER BY destination_ref, state;
~~~

Chỉ đếm trạng thái không cho biết nội dung đang nằm ở spool hay thiết bị nào. Phải kết hợp inventory và telemetry của print infrastructure.

### 18.2. Kiểm tra job quá hạn phát hành

~~~sql
SELECT
    job_id,
    destination_ref,
    policy_ref,
    release_deadline_at
FROM controlled_print_jobs
WHERE state = 'AWAITING_RELEASE'
  AND release_deadline_at IS NOT NULL
  AND release_deadline_at < CURRENT_TIMESTAMP;
~~~

Kết quả là **ứng viên để kiểm tra/hủy theo policy**, không phải lệnh xóa tùy tiện. Cần đối soát job thực trên server, thiết bị, temp files và chính sách retention/audit.

### 18.3. Phát hiện khối lượng in bất thường

~~~sql
SELECT
    actor_ref,
    purpose_id,
    COUNT(*) AS job_count,
    COALESCE(SUM(page_count * copy_count), 0) AS requested_page_impressions
FROM controlled_print_jobs
WHERE requested_at >= :approved_window_start
  AND requested_at < :approved_window_end
GROUP BY actor_ref, purpose_id
ORDER BY requested_page_impressions DESC;
~~~

Đây là thống kê metadata minh họa, không phải bằng chứng hành vi sai trái. **Page count/copy count** có thể là yêu cầu dự kiến chứ không phải số giấy in thành công; dữ liệu in thực cần được đối chiếu theo khả năng thiết bị.

### 18.4. Không đưa raw document vào tracking

Không thêm **raw_pdf**, **document_body**, **contact_email** vào bảng chỉ để xem lại job. Với sự cố, nếu cần bảo toàn nội dung theo nghĩa vụ hợp lệ, dùng workflow kiểm soát chứng cứ riêng, có owner, scope, quyền và retention.

## 19. Audit an toàn: chứng minh quyết định nhưng không lặp dữ liệu

Ví dụ event metadata:

~~~json
{
  "event_name": "print_job_policy_decision",
  "event_time": "2026-11-30T09:30:00Z",
  "actor_ref": "support-demo-14",
  "asset_ref": "support/ticket-demo-205",
  "purpose_id": "SUPPORT_ASSIGNED_CASE",
  "operation": "PRINT_PHYSICAL",
  "classification_ref": "CONFIDENTIAL",
  "destination_ref": "managed-printer-demo-7",
  "destination_kind": "MANAGED_PHYSICAL",
  "policy_version": 3,
  "decision": "SECURE_RELEASE_REQUIRED",
  "job_ref": "job-demo-030",
  "verification_state": "PENDING_RELEASE"
}
~~~

Event này là **dữ liệu giả**. Actor ref, asset ref và printer ref có thể tiết lộ quan hệ công việc; không mặc định toàn bộ developer được xem.

### 19.1. Phân biệt các mức chứng cứ

- **POLICY_ALLOWED:** engine cho phép yêu cầu ở thời điểm đánh giá.
- **JOB_SUBMITTED:** job đã gửi tới subsystem.
- **JOB_RELEASED:** người được nhận đã thực hiện release theo cơ chế.
- **DEVICE_REPORTED_PRINTED:** thiết bị báo đã in, không tự xác nhận ai nhận.
- **PAPER_HANDOFF_VERIFIED:** có quy trình bàn giao giấy riêng với bằng chứng phù hợp.
- **JOB_CANCELED:** yêu cầu bị hủy, cần xét bản tạm.
- **PURGE_VERIFIED:** đã kiểm chứng vùng lưu thuộc scope có xử lý theo policy.
- **UNVERIFIED/PARTIAL:** thiếu dữ liệu hoặc một số đích chưa xác minh.

**Không đánh dấu COMPLETED chỉ vì HTTP API nhận request trả 200.**

### 19.2. Privacy của người được giám sát

Báo cáo in theo actor và thiết bị có thể tạo hồ sơ hành vi nhân viên. Việc giám sát cần có purpose, thông báo/pháp lý phù hợp, quyền truy cập hẹp và retention riêng. Không lưu số trang/tên tài liệu vô thời hạn để thuận tiện phân tích cá nhân.

## 20. Watermark, classification banner và chain of custody

Watermark có thể chứa:

- Nhãn phân loại và hướng dẫn bảo vệ.
- Mã job hoặc mã phiên bản tài liệu.
- Thời điểm phát hành.
- Tên đơn vị/case theo mức được phê duyệt.
- Dấu hiệu để truy vết bản in.

Nó hỗ trợ **nhận biết và răn đe**, nhưng không làm giảm nội dung nhạy cảm bên trong và không chặn sao chụp bằng camera.

### 20.1. Không làm watermark trở thành rò rỉ thứ cấp

Một watermark đặt toàn bộ email người in, số điện thoại hoặc ID cá nhân lên mọi trang có thể tạo thêm dữ liệu nhạy cảm. Cân nhắc dùng **job reference pseudonymous**, chỉ nhóm có thẩm quyền được tra cứu mapping trong retention phù hợp.

### 20.2. Print-specific redaction

Nếu tài liệu gốc chứa các trường ngoài purpose, cần tạo **phiên bản print-safe**:

1. Chọn field/record theo policy.
2. Tách nội dung cần loại, gồm free text/attachment khi có.
3. Render output.
4. Kiểm tra text, hidden metadata, links/annotations của PDF nếu xuất file.
5. Gắn marking/watermark theo classification còn lại.
6. Validate output và đưa vào print queue có kiểm soát.
7. Xử lý bản tạm và lưu audit metadata.

**Vẽ hộp đen trong PDF** không chắc đã loại text bên dưới nếu bản PDF còn text layer; phải dùng true redaction được kiểm chứng nếu file có thể rời phạm vi quản lý.

### 20.3. Chain of custody cho bản giấy đặc biệt

Với một số hồ sơ kiểm toán/điều tra có nghĩa vụ cụ thể, có thể cần ghi:

- Định danh tài liệu và version.
- Người in và người nhận.
- Thời điểm, mục đích, thẩm quyền.
- Số lượng bản.
- Chuyển giao/bảo quản/hủy theo quy trình.

Đây không phải yêu cầu chung cho mọi giấy in. Mức kiểm soát phải tương xứng, và **không tạo thêm bản sao nội dung nhạy cảm chỉ để quản lý custody**.

## 21. Retention: vòng đời của bản in và dữ liệu tạm

Không có một TTL chung cho tất cả bản in. Cần xét **mục đích và loại bản sao**.

| Tài sản | Purpose | Câu hỏi vòng đời |
|---|---|---|
| Source record | Giao dịch/hỗ trợ/điều tra | Khi nào còn cần hoặc bắt buộc giữ? |
| Print-ready PDF | Chuẩn bị in được phê duyệt | Có cần giữ sau khi job được submit/release? |
| Local spool file | Phục vụ truyền job | Được cleanup khi nào, ai xác minh? |
| Print-server queue | Chờ thiết bị/secure release | Job hết hạn xử lý ra sao? |
| Printer memory/storage | Render và xử lý job | Có khả năng xóa/khôi phục, policy theo device? |
| Print audit event | Truy vết quyết định | Metadata nào cần và trong điều kiện nào? |
| Paper document | Mục đích nghiệp vụ hoặc nghĩa vụ | Bảo quản, bàn giao, tiêu hủy thế nào? |
| Print-to-PDF file | Export bản điện tử | Classification, nơi lưu, sharing, deletion riêng |
| Backup/snapshot | Phục hồi dịch vụ | Có chứa spool/job metadata, restore safeguards? |
| Vendor managed print | Dịch vụ in thuê ngoài | Thỏa thuận, retention và bằng chứng xử lý ra sao? |

### 21.1. Job hết hạn không phải dữ liệu đã xóa

Một print job có thể biến mất khỏi danh sách UI nhưng vẫn còn:

- Temporary file trên máy người dùng.
- Spool data trên server.
- Printer storage.
- Bản PDF tạo để render.
- Phiên bản trong backup hoặc diagnostic artifact.

Cần hiểu chính sách của từng hệ thống. Đừng ghi **DELETE_VERIFIED** khi chỉ đã xóa hàng trong bảng ứng dụng.

### 21.2. Bản giấy có cách xử lý riêng

Với bản in không còn mục đích, phải xem quy trình tiêu hủy giấy như shredding theo mức phù hợp, thùng tài liệu mật, quyền thu gom và nhà cung cấp xử lý. **Xóa file spool không làm giấy đã in biến mất.**

### 21.3. Legal hold không phải giấy phép in vô hạn

Một hồ sơ phải được giữ vì nghĩa vụ có thể ở trạng thái **RETENTION_ONLY**. Điều đó không mở lại quyền in, export hoặc dùng cho marketing. Bản in phục vụ hold/điều tra cần purpose, scope, quyền và custody riêng.

## 22. Máy in cá nhân, cloud printing, nhà cung cấp bên ngoài

Rủi ro khác nhau nếu destination là:

- Máy in văn phòng có quản lý.
- Máy in mạng chia sẻ trong khu vực công cộng.
- USB printer nối trực tiếp.
- Máy in gia đình của nhân viên làm việc từ xa.
- Cloud print service.
- Tiệm in/print shop bên ngoài.
- Máy in của vendor/subprocessor.

### 22.1. Managed print service

Một nhà cung cấp dịch vụ in có thể tiếp nhận nội dung hoặc metadata nhạy cảm. Cần xác định:

1. Bên nhận có mục đích và quyền gì?
2. Job có được mã hóa/truyền/lưu như thế nào?
3. Ai vận hành print server và có thể đọc spool?
4. Có subprocessor hoặc lưu vùng khác không?
5. Job, audit, storage và backup có retention nào?
6. Khi kết thúc hợp đồng thì return/delete ra sao?
7. Có bằng chứng kiểm tra và sự cố được thông báo theo điều kiện nào?

**NDA hoặc TLS không tự giải quyết toàn bộ phạm vi chia sẻ**. Data schedule/contract và kiểm tra thực thi vẫn cần.

### 22.2. Máy in gia đình và BYOD

Nếu thiết bị không được quản lý, tổ chức có thể không có khả năng ngăn hoặc xác minh dữ liệu in ra. Không nên mô tả một chính sách chỉ kiểm tra máy in tại văn phòng là đã bao phủ mọi nhân viên từ xa. Tùy mức dữ liệu, có thể hạn chế in ngoài môi trường quản lý và cung cấp cách xử lý nghiệp vụ thay thế.

### 22.3. Mobile print

Người dùng có thể mở file qua điện thoại rồi in bằng một dịch vụ in không thuộc mạng doanh nghiệp. Phải xem quyền file, MAM/MDM, ứng dụng, network egress, môi trường di động và các khả năng thực tế của công cụ, không chỉ nghĩ về desktop.

## 23. Những đường đi vòng print policy

Một số tình huống thường khiến tổ chức tưởng đã ngăn in nhưng vẫn có bản sao:

| Đường đi | Vì sao có rủi ro | Kiểm soát bổ sung |
|---|---|---|
| Ẩn nút Print | Browser có menu in riêng | Không cung cấp raw file, endpoint controls |
| Download rồi print từ app khác | Print policy chỉ ở ứng dụng nguồn | File/export DLP, quản lý thiết bị |
| Print to PDF | Trở thành file chia sẻ được | Virtual printer và export controls |
| Remote printer redirection | Job tới máy local ngoài quản lý | VDI/remote policy |
| In từ điện thoại/BYOD | Agent không có mặt | Device access và conditional policies |
| Screenshot rồi in ảnh | Không đi qua print API gốc | Giới hạn dữ liệu hiển thị, workflow bảo mật |
| Chụp màn hình bằng camera | Vượt giới hạn kỹ thuật của thiết bị | Kiểm soát vật lý, đào tạo và giảm hiển thị |
| CSV export rồi tạo report | Bỏ qua template đã reduce | Data product/export gate |
| In hàng loạt qua service account | Backend không kiểm tra per-record | Workload identity + scoped print API |
| Printer có tên giống máy quản lý | Destination spoofing | Verified printer identity/inventory |
| Printer lưu job cũ | Queue UI không hiển thị lịch sử | Device lifecycle và security validation |

**Không có print DLP nào có thể bảo đảm con người không tái tạo thông tin mà họ đã được xem bằng mọi phương tiện**. Thiết kế phải minh bạch về giới hạn và giảm mức dữ liệu được tiếp cận.

## 24. Print DLP và data minimization

Thực hành print DLP hiệu quả nhất không nhất thiết là chặn nhiều job nhất. Nếu một biểu mẫu vốn chứa 20 trường nhưng chỉ 4 trường phục vụ mục đích, giảm xuống 4 trường trước khi có chức năng in giúp bảo vệ cả trường hợp kiểm soát print lỗi.

### 24.1. Dữ liệu nào được đưa vào bản in?

Đặt câu hỏi:

- Người nhận cần thông tin nào để thực hiện nhiệm vụ?
- Có thể thay email bằng mã tham chiếu không?
- Có thể chỉ in số liệu tổng hợp?
- Có cần giữ free text/attachment không?
- Bản in có liên kết được với record qua một lookup có phân quyền?
- Có thể dùng workflow điện tử thay giấy?
- Có cần số bản sao, chữ ký và lưu giấy không?

Một thiết kế cho người vận hành nhận **mã ticket và error code** thường ít rủi ro hơn in full ticket rồi gắn watermark.

### 24.2. Thay đổi purpose cần thay template

Khi use case mới xuất hiện, không tái sử dụng template full-data của support cho analytics hoặc vendor. Mỗi print template phải có **purpose, owner, classification, field allowlist, permitted recipient và retention**.

## 25. Threat modeling: những lỗi print DLP phổ biến

| Tình huống | Lỗ hổng | Hậu quả | Cách xử lý |
|---|---|---|---|
| Support đọc ticket khác tenant và in | Thiếu object-level auth | Rò rỉ hồ sơ | Query tenant/assignment scoped |
| Người dùng in full entity | Render không có projection | Email/notes bị phát tán | DTO/field allowlist |
| Print to PDF cho dữ liệu SECRET | Virtual printer không được kiểm soát | Tệp tồn ngoài phạm vi | Destination policy, endpoint/export DLP |
| Job ra máy in công cộng | Printer mapping sai | Người khác lấy giấy | Verified destination, secure release |
| Job chờ quá lâu | Không có TTL | Queue/spool tồn dư | Cleanup, expiry, verification |
| Admin print server xem spool | Privilege quá rộng | Lộ nội dung | Least privilege và bảo vệ spool |
| BYOD không có agent | Assumed coverage | Không thể xác minh | Conditional access/cấm raw trên unmanaged |
| VDI chuyển job ra local | Printer redirection | Vượt policy server | VDI/client controls |
| Browser in trực tiếp | Chỉ ẩn nút Print | DLP bị vượt | Giảm data ở source và endpoint enforcement |
| Watermark thay redaction | Data vẫn tồn | Rò dữ liệu dù có nhãn | Omit/redact trước render |
| Label bị mất khi chuyển PDF | Metadata không propagate | Policy sai | Classification/output validation |
| Printer disk lưu job | Storage lifecycle thiếu | Rò khi bảo trì/thanh lý | Device sanitization process |
| Monitoring ghi full PDF | Audit thành kho copy | Rủi ro thứ cấp | Metadata-only evidence |
| Service account được in mọi hồ sơ | Permission quá rộng | Bulk exfiltration | Scoped workload permission/quota |
| Người được phép in để giấy trên khay | Không có release control | Người khác lấy | Secure release và quản lý vật lý |
| Restore printer server cũ | Policy/queue lỗi thời | In lại dữ liệu hết quyền | Restore checks và purge decisions |
| Cloud print vendor không giới hạn | DSA/retention thiếu | Sao chép ngoài tổ chức | Third-party review và controls |
| DLP engine offline | Fail open | In tài liệu nhạy cảm | Fail safely, exception workflow |
| OCR không phân loại được scan | Default allow | In dữ liệu UNKNOWN | Quarantine/review |

## 26. Tổ chức thử nghiệm và triển khai từng giai đoạn

### 26.1. Discovery

- Inventory người dùng/role và công việc thật sự cần in.
- Liệt kê ứng dụng, file formats, report templates và data categories.
- Liệt kê printer, print server, endpoints, VDI, cloud print và virtual printers.
- Kiểm tra nơi tạo spool/temp và ai quản trị.
- Xác định tình huống nghiệp vụ cần khả năng in để duy trì dịch vụ.
- Xem các đường đi vòng tương đương như Save As/Download/Export.
- Xác định unsupported OS/app/driver/printer và những khoảng trống chưa kiểm chứng.

### 26.2. Pilot và monitor-only

Có thể chạy monitor-only trên phạm vi thử nghiệm để học hành vi in và false positives trước khi bật chặn trên diện rộng. Tuy nhiên:

- Không gọi monitor-only là đã bảo vệ đầy đủ.
- Không thu thập full content để phân tích nếu metadata đủ.
- Giới hạn người xem dữ liệu giám sát.
- Không giữ dữ liệu thử nghiệm quá thời hạn chính sách.
- Dùng canary synthetic thay hồ sơ khách hàng thật.

### 26.3. Enforcement

Theo mức rủi ro:

1. Bật quyền in riêng tại application.
2. Tạo print-safe output template.
3. Định tuyến tới approved destinations.
4. Bật endpoint/print server policies cho các đường có thể kiểm soát.
5. Áp secure release với nhóm rủi ro phù hợp.
6. Kiểm tra Print to PDF và VDI redirection.
7. Đối soát lifecycle, exception và các đường ngoài coverage.
8. Mở rộng theo pilot evidence, không chỉ theo danh sách máy đã cài agent.

### 26.4. Regression

Mỗi thay đổi driver/OS/browser, print service, template, classification label hoặc policy version phải xem lại tests. **Một lần pilot PASS không chứng minh các bản cập nhật sau luôn an toàn.**

## 27. Bộ kiểm thử Print DLP end-to-end

Các tests cần có **đường được phép** và **đường bị cấm**. Không chỉ kiểm tra nút in bị ẩn.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | User không đăng nhập yêu cầu print | DENY |
| T02 | Role chỉ có view nhưng không có print | DENY |
| T03 | Support được giao đúng ticket | Chỉ print-safe summary khi policy cho phép |
| T04 | Support thử ticket tenant khác | DENY trước khi render |
| T05 | Actor không còn assignment | Không in dù approval cũ tồn |
| T06 | Classification UNKNOWN | RESTRICT/REVIEW, không default allow |
| T07 | Dữ liệu CONFIDENTIAL trên printer chưa quản lý | DENY |
| T08 | Report PUBLIC đã duyệt trên printer phù hợp | ALLOW theo policy |
| T09 | Dữ liệu SECRET với role chung | DENY ngoài exception |
| T10 | Approval đúng nhưng hết hạn | DENY/PENDING_APPROVAL |
| T11 | Approval cho asset A bị dùng với asset B | DENY |
| T12 | Dữ liệu nguồn cập nhật sau approval | Recheck source/policy version |
| T13 | Template thêm field email | Không tự in field mới |
| T14 | Print view trả full entity | Contract test phát hiện field thừa |
| T15 | PDF có hidden text dưới hộp đen | Test FAIL, yêu cầu true redaction |
| T16 | Attachment scan không OCR được | QUARANTINE/REVIEW |
| T17 | Nhãn classification mất khi render PDF | Output validation chặn/hạn chế |
| T18 | In nhầm printer qua tên giả | Registry/identity validation chặn |
| T19 | Printer vật lý công ty đúng scope | Queue chấp nhận sau policy |
| T20 | Secure release bằng actor khác | Không release |
| T21 | Actor đã bị revoke trước release | Không release theo current policy |
| T22 | Job hết hạn trong queue | Cancel/cleanup theo policy |
| T23 | Spool file sau hủy | Xử lý và kiểm chứng theo khả năng nền tảng |
| T24 | Print server offline | Không fail-open với dữ liệu nhạy cảm |
| T25 | Print server admin thử mở raw spool | Least-privilege/access policy kiểm soát |
| T26 | Print to PDF mặc định | Deny hoặc yêu cầu export approval theo data class |
| T27 | Printer ảo bên thứ ba | Coverage thực tế xác minh, không coi tên default là đủ |
| T28 | Save As/download rồi in từ app khác | File/endpoint policy được thử riêng |
| T29 | Browser Ctrl+P với UI ẩn nút in | Không giả định frontend chặn được |
| T30 | USB printer trên managed endpoint | Hành vi theo sản phẩm/policy được xác minh |
| T31 | Unmanaged laptop | Không cho truy cập raw/print ngoài phạm vi được phép |
| T32 | Mobile printing | Đường mobile được quản trị hoặc ghi rõ gap |
| T33 | VDI printer redirection | Chặn đích không phù hợp |
| T34 | Local print sau remote session | Không đi vòng quyền của VDI |
| T35 | Hai job cùng document được gửi liên tục | Volume/anomaly policy phát hiện theo scope |
| T36 | Nhiều job nhỏ vượt ngưỡng tổng | Cửa sổ aggregate/rate checks phát hiện |
| T37 | One-page SECRET | Không cho in chỉ vì số trang ít |
| T38 | Watermark chứa email actor | Test privacy đánh dấu dữ liệu thừa |
| T39 | Paper bỏ quên ở khay | Quy trình vật lý/secure release được đánh giá |
| T40 | Printer có disk và job history | Storage lifecycle/retirement kiểm tra |
| T41 | Cloud print vendor nhận full PDF | Hợp đồng/scope/retention và recipient được xác minh |
| T42 | Service account in raw dataset | Deny nếu không có scoped manifest/permission |
| T43 | Audit event chứa tài liệu thô | Test fail; chỉ metadata cần thiết |
| T44 | Job được in nhưng không xác minh giấy nhận | State không được báo custody verified |
| T45 | Backup print server còn spool | Không tự coi queue trống = data deleted |
| T46 | Restore config cũ | Áp lại policy/revocation trước phục vụ |
| T47 | Data retention-only | Không cấp print vì purpose cũ |
| T48 | Legal hold được tạo | Không tự cho mọi role quyền in |
| T49 | Vùng offline/agent không chạy | Theo restrictive policy; không tự allow |
| T50 | Policy engine timeout | Kết quả an toàn, không phát tài liệu nhạy cảm |
| T51 | Print job bị retry | Không tạo nhiều bản trái chính sách |
| T52 | Đồng thời record đổi tenant/owner | Transaction/version check ngăn in sai |
| T53 | Kết quả print report bị export qua BI | Phân biệt print/export scope |
| T54 | PDF file có đường link/metadata nhạy cảm | Output validation và redaction kiểm tra |
| T55 | Print job log chứa email/phone | Audit allowlist chặn |
| T56 | Printer mới chưa được inventory | Không default approved |
| T57 | Đổi driver hoặc bản OS | Regression tests phát hiện coverage drift |
| T58 | Quyền JIT/break-glass hết thời hạn | Không tiếp tục in/release |
| T59 | Print to PDF file sync lên cloud cá nhân | Endpoint/export DLP hoặc ghi gap và hạn chế nguồn |
| T60 | Monitor-only policy | Không báo “blocked” nếu chỉ ghi alert |

### 27.1. Những lớp test phải có

**Unit tests** kiểm tra policy evaluator, role/field allowlist, watermark và document builder.

**Integration tests** kiểm tra API → renderer → spool/queue → print server/endpoint theo sản phẩm.

**End-to-end tests** dùng dữ liệu giả để xác minh hành vi ở **máy in vật lý/virtual printer, VDI, PDF output và logging/recipient**.

**Negative tests** cố gắng dùng role sai, tenant sai, unknown printer, virtual output, stale approval và unsupported content.

### 27.2. Không dùng hồ sơ khách hàng thật để test rò rỉ

Dùng tài liệu canary giả chứa **TEST_EMAIL@example.test**, ID giả và nhãn giả. Nếu phải kiểm tra printer vật lý, thu hồi bản giấy test và xử lý theo quy trình; không để tài liệu canary ngoài kiểm soát.

### 27.3. Ghi rõ coverage gap

Một DLP agent trên Windows chưa được test với mobile/VDI/driver khác không có nghĩa các đường kia đều được chặn. Báo cáo test nên phân loại **VERIFIED, FAILED, PARTIAL, UNKNOWN và NOT_APPLICABLE**; không gom UNKNOWN vào PASS.

## 28. Runbook: tài liệu mật bị in nhầm máy chung

**Tình huống giả định:** một support agent được phép xem hồ sơ nhưng tạo bản in chứa email, ghi chú và thông tin tài chính trên máy đặt ở khu vực chung.

### 28.1. Containment

1. Dừng/hủy các job liên quan còn trong queue và retry.
2. Kiểm tra máy, thu hồi giấy nếu có thể, giữ chuỗi bàn giao phù hợp.
3. Hạn chế truy cập print job/temp copies đang tồn.
4. Không chuyển thêm bản scan hoặc ảnh giấy vào incident chat không được phép.
5. Bảo vệ metadata audit theo quyền và mục đích điều tra.

### 28.2. Scope assessment

- Actor, role, case, purpose và approval nào?
- Asset, source version, classification, số trang và copies?
- Máy in ở đâu, ai có khả năng tiếp cận khay giấy?
- Máy in/print server có lưu job trên disk không?
- Tài liệu có bị scan/chụp/download/Print to PDF trước đó không?
- Có thể xác minh giấy đã được ai lấy không?
- Bản copy của job có ở vendor/backup/diagnostic bundle không?

### 28.3. Điều phối xử lý

1. Data owner và security đánh giá tác động kỹ thuật.
2. Privacy/legal/compliance xác định nghĩa vụ theo hoàn cảnh; không tự áp một thời hạn thông báo chung.
3. Physical security/facilities hỗ trợ xử lý bản giấy.
4. Platform/print administrator xử lý queue/spool/device state trong phạm vi được duyệt.
5. Vendor manager phối hợp nếu nhà cung cấp vận hành máy/queue.
6. Business owner xác định quy trình thay thế để không làm gián đoạn hoạt động cần thiết.

### 28.4. Khắc phục

- Tách view và print permission.
- Chuyển sang print-safe projection.
- Kiểm tra thiết bị đích và secure release.
- Sửa policy in tệp/remote printing nếu có đường đi vòng.
- Kiểm tra temp/spool lifecycle.
- Thêm regression tests và audit metadata.
- Đối soát ngoại lệ/chứng cứ trước khi đóng.

**Không tuyên bố “không có rò rỉ” chỉ vì printer queue đã được xóa.** Nếu chưa biết ai đã nhặt giấy, phải ghi rõ giới hạn bằng chứng và đánh giá rủi ro còn lại.

## 29. Tình huống xuyên suốt: nền tảng đặt lịch đa tenant

**Kiến trúc giả định:** Spring Boot API, PostgreSQL, Redis, object storage, BI, print service, printer văn phòng, VDI, cloud log platform và vendor hỗ trợ.

Các nhóm dữ liệu:

- **appointments:** mã lịch, tenant, thời gian, trạng thái, email và ghi chú.
- **support_tickets:** mô tả lỗi, assigned team, attachment.
- **monthly_booking_aggregates:** số lượng lịch theo tháng.
- **security_audit:** actor ref, operation, decision.
- **customer_documents:** PDF/ảnh có thể chứa thông tin nhạy cảm.

### 29.1. Thiết kế ban đầu sai

~~~text
SUPPORT role -> đọc full TicketEntity -> nút Print trên UI
REPORT_VIEWER -> SELECT * FROM appointments -> export PDF
PLATFORM_ADMIN -> quản trị queue và xem mọi spool file
VDI session -> print redirection tới local printer mặc định
Printer queue -> không có secure release, job chờ vô hạn
~~~

Rủi ro gồm:

- Support in ticket không được phân công nếu biết ID.
- Email/notes xuất hiện trong bản in không cần thiết.
- Printer chung không phân biệt data class.
- Print to PDF trở thành kênh export không được duyệt.
- Spool files và job history tồn ở các điểm khác nhau.
- Sau restore, quyền in/queue cũ có thể xuất hiện lại.

### 29.2. Thiết kế mới

| Use case | Data scope | Policy | Đường thực thi |
|---|---|---|---|
| Customer in phiếu lịch của mình | Chỉ own appointment, summary | ALLOW_REDUCED | Backend owner check + template |
| Support in tóm tắt ticket | Assigned ticket, allowed fields | SECURE_RELEASE khi cần | RBAC/ABAC + print service |
| Support in attachment nhạy cảm | Scope riêng, review | REQUIRE_APPROVAL | Attachment gate + managed printer |
| Analyst in số liệu tháng | Aggregates đã duyệt | ALLOW | BI data product + managed printer |
| Analyst in danh sách email | Không thuộc purpose | DENY | Export/print authorization |
| SRE in tài liệu kỹ thuật | Error code/service version | ALLOW_REDUCED | Diagnostic projection |
| Incident in chứng cứ | Hồ sơ và duty cụ thể | CONTROLLED_PRINT | Approval + custody |
| Vendor in bản received | Theo agreement và mục đích | Không mặc định cho phép | Third-party controls |
| VDI user in qua redirection | Đích local cần xác minh | RESTRICT/DENY nếu unmanaged | VDI + endpoint DLP |
| User chọn Print to PDF | Phải xét như export | SEPARATE_EXPORT_APPROVAL | Endpoint/file DLP |

### 29.3. Kế hoạch chuyển đổi

**Bước 1:** Inventory tất cả print jobs, templates, endpoints, printer và dữ liệu đang được in.

**Bước 2:** Tạo policy theo classification, purpose, actor, tenant, destination; tách quyền view/print/export.

**Bước 3:** Thiết kế template giảm field và bảng data product aggregate.

**Bước 4:** Tạo managed print workflow, secure release, ngưỡng job và vị trí thiết bị.

**Bước 5:** Thử các đường đi vòng: Ctrl+P, Print to PDF, download rồi in, VDI, BYOD, mobile.

**Bước 6:** Quản lý spool, printer storage, retention và xử lý giấy.

**Bước 7:** Dùng canary để kiểm thử và rollout theo từng nhóm, quan sát false positives/negatives.

**Bước 8:** Định kỳ review quyền, thiết bị, nhà cung cấp, templates và quy trình hủy.

## 30. Chỉ số và trách nhiệm vận hành

| KPI | Điều cần đo |
|---|---|
| Tỷ lệ assets có print policy theo classification/purpose | Bao phủ quản trị |
| Tỷ lệ roles tách quyền view/print/export | Least privilege |
| Số printers không có owner hoặc trạng thái managed | Inventory gap |
| Số print paths chưa được test | Coverage gap |
| Số attempts bị chặn ngoài scope | Tín hiệu chính sách, không phải kết quả duy nhất |
| Số print jobs CONFIDENTIAL không dùng secure release khi policy yêu cầu | Lỗ hổng vận hành |
| Tỷ lệ print jobs có approved destination đã xác minh | Destination control |
| Số virtual print/remote paths không được quản lý | File exfiltration gap |
| Số overdue unreleased print jobs | Queue lifecycle |
| Số bản giấy bỏ quên và thời gian xử lý | Physical risk |
| Tỷ lệ spool/temp cleanup có evidence | Hạn chế bản tạm |
| Số print job admin có quyền đọc content không cần | Privilege risk |
| Tỷ lệ output templates có field allowlist | Data minimization |
| Số print exception không có expiry/reviewer | Privilege drift |
| Số incident liên quan giấy và Print to PDF | Rủi ro thực tế |
| Tỷ lệ backup/restore đã thử áp lại print policy | Recovery validation |
| Tỷ lệ vendor print services có data schedule | Third-party coverage |
| Số job được ghi COMPLETE nhưng thiếu xác minh release | Audit quality |

### 30.1. Không đo thành công chỉ bằng số job bị chặn

Một chính sách chặn tất cả việc in có thể cản trở công việc hợp lệ, thúc đẩy người dùng tìm đường đi vòng. Chất lượng print DLP cần xét **tỷ lệ in đúng phạm vi, bản in tối thiểu, kiểm soát đích, xử lý bản sao và kết quả nghiệp vụ**.

### 30.2. Vai trò quản trị

| Role | Trách nhiệm |
|---|---|
| **Data owner** | Xác định purpose và dữ liệu cần trong bản in |
| **Business owner** | Quy trình in hợp lệ, case, exceptions |
| **Security** | Classification, DLP policy, threat modeling và incident |
| **Privacy/legal** | Nghĩa vụ xử lý, retention, giám sát và thông báo |
| **Platform/IT** | Managed endpoints, printer, spooler, print server, backup |
| **Application engineering** | Authorization, projection, renderer và API |
| **Facilities/physical security** | Vị trí máy, nhận giấy, hủy tài liệu |
| **Vendor manager** | DSA, print vendor, return/delete và subprocessor |
| **QA/test owner** | Canaries, OS/driver coverage và regression |
| **Data steward** | Asset inventory, classification và lineage |

### 30.3. Trigger phải review

- Thêm máy in, địa điểm, driver, OS hoặc print server.
- Mở Print to PDF, virtual printer hoặc cloud print service.
- Triển khai VDI/mobile hoặc mở BYOD.
- Thêm role, purpose, field nhạy cảm, template mới.
- Thay nhãn classification hoặc policy approval.
- Đổi nhà cung cấp hoặc hợp đồng quản lý in.
- Thay retention, backup/restore hoặc device end-of-life.
- Có incident giấy in bỏ quên hoặc file PDF gửi sai người.

## 31. Sai lầm phổ biến

1. **Ẩn nút Print ở frontend và gọi đó là ngăn in triệt để.**
2. **Coi quyền View tự động bao gồm Print và Export.**
3. **Chỉ kiểm tra nhãn mà bỏ purpose, tenant, field và record scope.**
4. **Cho role SUPPORT in full entity của mọi ticket.**
5. **Tin printerName do client gửi mà không xác minh thiết bị.**
6. **Không phân biệt physical printer và virtual printer.**
7. **Chặn máy in công ty nhưng cho Print to PDF lưu ngoài phạm vi.**
8. **Không kiểm thử USB, remote, VDI hoặc mobile printing.**
9. **Coi thiết bị có VPN là đã có DLP agent.**
10. **Cài agent nhưng không kiểm tra driver/app thực tế.**
11. **Cho policy fail-open khi service mất kết nối với dữ liệu nhạy cảm.**
12. **Dùng watermark thay cho loại trường không cần.**
13. **Đặt email người in vào watermark không có căn cứ.**
14. **Không dùng secure release ở khay in dùng chung khi policy yêu cầu.**
15. **Cho print job chờ mãi không có TTL.**
16. **Chỉ xóa queue entry, bỏ qua spool/temp/printer storage.**
17. **Tin printer báo printed là giấy đã được người đúng nhận.**
18. **Không kiểm soát bản in bị bỏ quên hoặc bị chụp ảnh.**
19. **Không quản lý vòng đời Print to PDF file.**
20. **Không kiểm tra PDF hidden text hoặc metadata.**
21. **Không kiểm soát output schema, field mới tự xuất hiện.**
22. **Không quản lý exception/approval theo asset và version.**
23. **Gộp người duyệt và người thực thi quyền đặc biệt không review.**
24. **Ghi full PDF vào audit/log để “làm bằng chứng”.**
25. **Cho print server admin đọc mọi nội dung theo mặc định.**
26. **Bỏ qua cloud print vendor, printer service và subprocessor.**
27. **Cho rằng encryption đường truyền ngăn lộ giấy trên khay.**
28. **Không xử lý printer disk trước khi bán/thanh lý.**
29. **Không quản lý job trong backup/restore.**
30. **Chỉ test happy path, không test Ctrl+P hoặc file export.**
31. **Một OS PASS rồi khẳng định tất cả endpoints được bảo vệ.**
32. **Không phân biệt monitor-only với block thật.**
33. **Chỉ đo số job blocked, bỏ qua business impact và coverage gap.**
34. **Không cập nhật chính sách khi thêm template, device hoặc vendor.**
35. **Giữ bản giấy vô thời hạn vì data source có legal hold.**
36. **Coi in một trang nhạy cảm là rủi ro thấp chỉ vì số lượng nhỏ.**

## 32. Bài tập thực hành: xây print DLP cho hệ thống đặt lịch

**Bối cảnh:** Một ứng dụng có Spring Boot, PostgreSQL, Redis, BI, document store và RAG; nhân viên làm việc tại văn phòng, qua VDI và từ nhà. Văn phòng có máy in dùng chung, một số máy có secure release, và người dùng có thể chọn Print to PDF.

Dữ liệu:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    status,
    appointment_time,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    issue_category,
    status,
    description,
    attachment_ref
)

monthly_booking_aggregate(
    tenant_id,
    report_month,
    completed_count
)
~~~

Các vấn đề đã biết:

- Hầu hết nhân viên support có quyền in full ticket bất kể assignment.
- Printer đặt ở sảnh chung, không có secure release.
- PDF được lưu cục bộ qua Print to PDF và sync ra cloud cá nhân.
- Một số máy nhân viên không có DLP agent.
- Print spooler giữ job sau khi UI đã thông báo hoàn tất.
- Vendor quản lý một máy in nhưng không có data schedule rõ.
- Bản in audit ghi email khách hàng trong watermark.
- Restore print server có thể hồi sinh job hoặc policy cũ.

### Nhiệm vụ 1 — Inventory

Lập bản đồ đầy đủ từ API/DB → rendered print view → browser/OS → driver/spooler → print server/print device → khay giấy hoặc virtual PDF. Ghi owner, classification, copy locations và mức kiểm chứng.

### Nhiệm vụ 2 — Phân loại và mục đích

Tách use case phiếu lịch, tóm tắt ticket, báo cáo BI và bằng chứng điều tra. Ghi field và record scope, purpose và điều kiện in hợp lệ.

### Nhiệm vụ 3 — Role–operation matrix

Thiết kế quyền **view, print_summary, print_attachment, export_pdf, approve_print, release_job và administer_queue**. Giải thích vì sao role SUPPORT không tự được in mọi ticket.

### Nhiệm vụ 4 — YAML policy

Viết cấu hình ví dụ cho CONFIDENTIAL, UNKNOWN và INTERNAL, các đích managed/unmanaged/virtual, secure release và các exception có expiry; không tuyên bố YAML tự thực thi.

### Nhiệm vụ 5 — Spring Boot authorization

Viết service pseudocode hoặc Java kiểm tra identity, tenant, assignment, purpose, current policy, output field allowlist rồi tạo print-safe summary. Xác định chỗ kiểm tra destination và approval.

### Nhiệm vụ 6 — Print server và spool

Liệt kê local spool, queue, print server logs, printer disk, backup; đưa ra lifecycle/cleanup và cách ghi evidence khi chỉ kiểm chứng được một phần.

### Nhiệm vụ 7 — Print to PDF

Thiết kế kiểm soát riêng như file export. Kiểm tra virtual printers, save dialog, local file sync và những luồng PDF có metadata/link/hidden text.

### Nhiệm vụ 8 — VDI/BYOD

Mô tả cách xử lý printer redirection và endpoint không quản lý; nêu giới hạn khi không thể cài agent và phương án giảm dữ liệu từ server.

### Nhiệm vụ 9 — Secure release

Thiết kế điều kiện release, PIN/badge, expiry, người nhận, job state và xử lý giấy bỏ quên. Phân biệt released với paper collected.

### Nhiệm vụ 10 — Incident

Một bản CONFIDENTIAL bị in nhầm máy ở sảnh. Viết runbook containment, thu hồi giấy, xác định copies/print history, phối hợp privacy/legal, kiểm chứng và phòng tái diễn.

### Nhiệm vụ 11 — Test suite

Tạo ít nhất **18 tests** bao phủ cross-tenant, no print permission, label UNKNOWN, unapproved printer, Print to PDF, VDI, BYOD, job expiry, spool, driver update, secure release, malformed PDF, watermark, audit, backup restore.

### Nhiệm vụ 12 — KPI

Xây KPI cho printer inventory, print paths tested, tỷ lệ print-safe outputs, unauthorized print attempts, queue cleanup, incidents, print-to-file coverage, false positives và vendor compliance.

### Gợi ý hướng giải

- **Bắt đầu bằng dữ liệu tối thiểu**, không bắt đầu bằng lệnh chặn Ctrl+P.
- **View permission không phải print permission**; cần kiểm tra actor, tenant, purpose và destination.
- **Print to PDF là một dạng export**, không phải hoạt động vô hại.
- DLP agent chỉ bao phủ **những OS/app/path được kiểm chứng**, không tự chặn camera hoặc unmanaged device.
- **Secure release giảm giấy bỏ quên** nhưng không chứng minh ai đã lấy giấy.
- **Watermark giúp truy vết, không xóa field thừa**.
- Xử lý **spool/queue/device storage/paper/backup** theo vòng đời có căn cứ.
- Những phần chưa xác minh phải mang trạng thái **UNKNOWN/PARTIAL**, không đánh dấu COMPLETE.

## 33. Checklist nghiệm thu ngăn in dữ liệu

- [ ] Asset, owner, purpose và classification được inventory.
- [ ] Quyền View, Print, Download, Export và Reveal được tách khi cần.
- [ ] Có record/tenant/field authorization ở backend.
- [ ] Print templates chỉ chứa dữ liệu tối thiểu cho purpose.
- [ ] Dữ liệu UNKNOWN/UNSCANNED không tự được phép in.
- [ ] Managed printer registry có owner, vị trí và trạng thái tin cậy.
- [ ] Printer destination không chỉ dựa vào tên client tự khai.
- [ ] Endpoint DLP coverage được đo trên OS/app/driver thực tế.
- [ ] BYOD/unmanaged/offline có chính sách hạn chế và gap rõ.
- [ ] Print to PDF/virtual printers được xem như file export.
- [ ] VDI và remote printing được kiểm tra printer redirection.
- [ ] Physical printing có kiểm soát đối với máy ở vị trí dùng chung.
- [ ] Secure release, job expiry và thu hồi quyền được kiểm thử khi cần.
- [ ] Print server, local spool và temp files có quyền/retention phù hợp.
- [ ] Device storage và end-of-life sanitization được quản lý.
- [ ] Paper custody/collection/disposal được xác định theo data class.
- [ ] Watermark không thêm dữ liệu nhạy cảm không cần.
- [ ] PDF output được xác minh khi có redaction/text/metadata.
- [ ] Bulk printing, copies và rate anomaly được đánh giá.
- [ ] Approvals có actor, scope, purpose, expiry và reviewer.
- [ ] Policy/version thay đổi không làm job cũ tự được release.
- [ ] Không log full PDF, email hoặc raw document vào audit.
- [ ] Print jobs có trạng thái SUBMITTED/RELEASED/UNVERIFIED rõ.
- [ ] Vendor/cloud printing có agreement, phạm vi, retention và evidence.
- [ ] Backup/restore áp lại policy, revocation và deletion đúng.
- [ ] Incident runbook xử lý queue, bản giấy và copies ngoài đích.
- [ ] Test tích hợp có Print to PDF, USB, mobile và VDI khi thuộc phạm vi.
- [ ] Những đường chưa được test không bị tính là đã được bảo vệ.
- [ ] KPI phản ánh mức giảm dữ liệu, quyền hợp lệ và coverage thực.
- [ ] Thay OS, driver, printer, template, role hoặc purpose kích hoạt review.
- [ ] QA chuyên môn và tình huống pháp lý sẽ được kiểm tra ở bước riêng.

**Ghi nhớ:** *Ngăn in dữ liệu* là kiểm soát **việc tạo bản sao giấy hoặc file qua đường in** dựa trên **mục đích, phân loại, quyền, nội dung tối thiểu, thiết bị và nơi nhận**. Chặn nút Print trên giao diện không đủ; **Print to PDF cũng là export**, và printer/spool/queue/paper tạo các bản sao cần vòng đời riêng. Một thiết kế print DLP thực tế kết hợp **backend authorization, field projection, endpoint/VDI policies, managed printer, secure release, watermark có cân nhắc và audit metadata**, đồng thời kiểm thử từng con đường thực. Giá trị nằm ở **giữ dữ liệu đúng người, đúng mục đích, đúng mức cần và quản lý được bản sao sau khi in**, không ở lời khẳng định rằng mọi hình thức sao chép đều bị chặn.
