# Giới hạn download

## 1. Giới hạn download trong minimization truy cập là gì?

**Giới hạn download (download restriction/minimization)** là thiết kế chính sách và biện pháp kỹ thuật để **chỉ cho phép tải đúng dữ liệu, đúng người hoặc dịch vụ, đúng mục đích, đúng phạm vi và đúng thời gian cần thiết**. Mục tiêu không đơn thuần giảm băng thông; đó là giảm khả năng dữ liệu nhạy cảm trở thành **bản sao nằm ngoài quyền kiểm soát trực tiếp** của hệ thống nguồn. Tùy trường hợp, quyết định phù hợp có thể là: không cho tải; chỉ cho xem có kiểm soát; cung cấp bản đã giảm dữ liệu; cho tải một đối tượng cụ thể trong thời gian ngắn; hoặc cho export hàng loạt qua quy trình phê duyệt riêng.

Ví dụ, nhân viên chăm sóc khách hàng được phân công có thể cần **xem ảnh chứng từ trong một ticket** để giải quyết khiếu nại. Điều đó **không tự tạo nhu cầu** tải toàn bộ ảnh của mọi ticket trong tenant, xuất lịch sử khách hàng ra CSV hoặc gửi file sang email cá nhân. Cũng không nên coi “ẩn nút Download” trên giao diện là biện pháp bảo mật đủ: nếu API hoặc đường dẫn object storage vẫn trả file, dữ liệu vẫn có thể bị tải.

Bài **“Giới hạn download”** thuộc chương **Minimization truy cập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Giới hạn download là một biện pháp **tiếp cận tối thiểu (least privilege/need-to-know)**, đồng thời là công cụ hạn chế sự lan rộng của dữ liệu đã được phân loại.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt quyền **view, preview, print, download, export, sync, share** và các giới hạn của từng biện pháp.
2. Xây dựng ma trận download theo **label, category, purpose, principal, tenant, record scope và người nhận**.
3. Thiết kế các cơ chế tải an toàn bằng **application proxy** hoặc **URL có chữ ký thời hạn ngắn**, hiểu rõ điểm mạnh và giới hạn của mỗi cách.
4. Kiểm soát export hàng loạt, lọc trường/bản ghi, quota, rate limit, quyền thiết bị và bản sao phát sinh.
5. Liên kết quyền download với phân loại, masking/redaction, vòng đời, log/audit và quy trình xóa/thu hồi.
6. Kiểm thử các tình huống IDOR, link bị chuyển tiếp, thu hồi quyền, lỗi cache, Range request, thay version, dữ liệu test và restore.
7. Đo bằng chứng thực thi và vận hành mà **không ghi thêm nội dung nhạy cảm vào log**.

## 2. “Xem được” và “tải được” không giống nhau

Trong một hệ thống, một tài liệu có thể được đưa đến người dùng theo nhiều phương thức. Việc **cấp quyền xem** cần được phân biệt với **quyền lưu bản sao hoặc phân phối tiếp**, mặc dù về mặt kỹ thuật trình duyệt có thể tải byte để hiển thị.

| Hành động | Ý nghĩa nghiệp vụ | Rủi ro cần xem xét |
| --- | --- | --- |
| **View** | Đọc một bản ghi hoặc nội dung được phép trong ứng dụng | Nội dung có thể bị sao chép thủ công hoặc qua công cụ phát triển |
| **Preview** | Xem bản rút gọn, thumbnail, ảnh/video hiển thị | Preview vẫn là dữ liệu; có thể bị tải/capture hoặc cache |
| **Download file** | Nhận bản dữ liệu/tệp để lưu ngoài ứng dụng | Khó thu hồi sau khi byte đến thiết bị hoặc môi trường nhận |
| **Print** | Tạo bản giấy/PDF hoặc đường xuất khác | Có thể vượt hệ thống kiểm soát số và lưu bản vật lý |
| **Copy/share** | Sao chép nội dung, tạo liên kết hoặc chuyển cho người khác | Mở rộng người nhận và mục đích xử lý |
| **Export** | Trích nhiều hàng, trường, file hoặc dataset | Nguy cơ lộ ở quy mô lớn dù từng bản ghi riêng có thể xem |
| **Sync/offline cache** | Giữ bản sao để sử dụng khi mất kết nối | Tồn tại lâu trên thiết bị, khó áp dụng thu hồi ngay |
| **API retrieval** | Dịch vụ khác nhận nội dung dưới dạng response | Có thể là một hình thức download tự động và tạo bản downstream |

**Không tồn tại cơ chế “chỉ xem mà tuyệt đối không lấy được byte”** đối với dữ liệu cần hiển thị rõ cho một người dùng không đáng tin hoàn toàn. Chặn nút tải, vô hiệu hóa chuột phải, đặt watermark hoặc chặn phím tắt có thể tăng rào cản hay tính truy vết, **không bảo đảm ngăn screenshot, chụp ảnh màn hình hoặc truy xuất nội dung đã được gửi tới client**.

Do đó, bảo vệ chính là **cấp quyền đúng đối tượng, giảm thông tin được hiển thị, giới hạn thao tác, kênh và thời hạn**, đồng thời quản lý những bản sao có thể phát sinh. Với dữ liệu có yêu cầu rất cao, có thể dùng môi trường làm việc được quản lý, cơ chế xem qua phiên từ xa và kiểm soát thiết bị, nhưng vẫn phải thừa nhận rủi ro còn lại.

### 2.1. Download minimization khác hạn chế băng thông

Một user có thể tải một file 20 KB chứa private key, trong khi một file 200 MB chứa tài liệu công khai. Giới hạn 10 MB/request **không phải** kiểm soát đủ để bảo vệ secret. Quota, giới hạn số file hoặc size là công cụ bổ trợ; trọng tâm của minimization là **loại dữ liệu, hành động, mức nhạy cảm, phạm vi bản ghi và mục đích**.

## 3. Tại sao việc tải xuống làm tăng rủi ro?

Khi dữ liệu nằm trong kho được quản lý, tổ chức có thể áp IAM, kiểm tra truy cập, retention và xóa. Khi tệp được tải xuống, nó có thể tồn tại trong thư mục Downloads, bộ nhớ đệm, ứng dụng đồng bộ, công cụ xem, email, trình duyệt, thiết bị cá nhân hoặc môi trường đối tác.

| Hệ quả | Kịch bản |
| --- | --- |
| **Bản sao mất khả năng thu hồi trực tiếp** | Quyền trong ứng dụng bị thu hồi nhưng nhân viên đã tải CSV về máy |
| **Mở rộng người nhận** | Link tải có thể được chuyển tiếp trước khi hết hạn |
| **Tăng quy mô sự cố** | Một tài khoản đọc được từng hồ sơ thực hiện hàng nghìn request để gom dataset |
| **Lộ qua metadata** | Tên file, đường dẫn, EXIF, tracked changes hoặc PDF text layer chứa PII |
| **Tái sử dụng ngoài mục đích** | File được gửi từ quy trình hỗ trợ sang hoạt động marketing hoặc AI chưa duyệt |
| **Độ trễ thực thi thu hồi/xóa** | CDN, signed URL, file export tạm và bản lưu thiết bị còn tồn tại |
| **Ảnh hưởng toàn vẹn** | Tải bản lỗi thời, sửa rồi phát tán như tài liệu chính thức |
| **Gánh nặng retention** | Nhiều điểm lưu mới không có owner, thời hạn hoặc cơ chế xóa |

Đánh giá rủi ro cần xét **Confidentiality, Integrity và Availability**, không chỉ nguy cơ lộ. Chẳng hạn ngăn mọi download chứng từ có thể làm gián đoạn một quy trình kiểm toán hoặc vận hành offline hợp lệ. Chính sách tốt cần **đưa ra con đường có kiểm soát cho nhu cầu chính đáng**, thay vì mặc định chặn toàn bộ và khiến người dùng tìm cách vòng qua hệ thống.

## 4. Từ nhãn dữ liệu tới quyết định download

Nhãn phân loại là đầu vào quan trọng nhưng **không đủ để ra quyết định độc lập**. Một tài liệu CONFIDENTIAL có thể được tải bởi người thực hiện công việc được duyệt; một file INTERNAL có thể không được phép tải sang thiết bị cá nhân; một dữ liệu PUBLIC đã phát hành có thể cho tải rộng nhưng quyền **đăng phiên bản mới hoặc chỉnh sửa nguồn** vẫn phải giới hạn.

Một thang minh họa:

| Label mẫu | Quy tắc download khởi đầu | Điều kiện bổ sung |
| --- | --- | --- |
| **PUBLIC** | Có thể tải đúng bản đã duyệt phát hành | Giữ nguồn đáng tin, phiên bản và quyền xuất bản |
| **INTERNAL** | Chỉ principal nội bộ có nhu cầu và quyền tương ứng | Không mặc định cho forward ra ngoài hoặc bulk export |
| **CONFIDENTIAL** | Tải theo nhiệm vụ, tài sản, mục đích và phạm vi được duyệt | Hạn số file/record, điều kiện thiết bị/kênh và audit khi phù hợp |
| **RESTRICTED** | Ưu tiên xem hoặc bản giảm dữ liệu; tải gốc chỉ qua luồng hạn chế | Review/approval theo thẩm quyền, TTL, kiểm soát thiết bị và lý do |
| **UNKNOWN/REVIEW_REQUIRED** | Không tự cho tải hoặc chia sẻ theo mặc định rộng | Giữ mức bảo vệ tạm và yêu cầu phân loại theo quy trình |

Đây là **mẫu chính sách tổ chức**, không phải thang mức bắt buộc theo một quy định pháp lý. Category tags như **personal_data, health_context, payment_data, secret** có thể yêu cầu kiểm soát riêng. Đặc biệt, không nên cho tải hoặc chuyển **credential còn hiệu lực** vào kênh thông thường chỉ vì tài sản bị gắn nhãn thấp nhầm.

### 4.1. Tách các loại download

| Quyền | Ví dụ |
| --- | --- |
| `view_case` | Xem ticket được phân công |
| `preview_attachment` | Xem preview thuộc ticket và phù hợp với người xem |
| `download_attachment` | Tải file gốc của đúng ticket |
| `download_redacted_copy` | Tải bản đã loại trường nhạy cảm cho mục đích cụ thể |
| `export_case_list` | Xuất danh sách ticket đã lọc các cột được duyệt |
| `bulk_export_raw` | Xuất hàng loạt nội dung thô; cần quyết định riêng |
| `share_download_link` | Tạo link cho người nhận xác định và thời hạn |

Một quyền `view_case` **không tự bao hàm** `download_attachment` hoặc `bulk_export_raw`. Quyền cũng phải gắn **đối tượng hoặc tập bản ghi**: được tải file trong ticket A không đồng nghĩa được tải file cùng loại trong ticket B.

## 5. Ma trận quyết định cần những chiều nào?

Thiết kế chính sách download nên trả lời đồng thời:

| Chiều | Thuộc tính cần đánh giá | Câu hỏi |
| --- | --- | --- |
| **Principal** | User/service identity, role, employment status, assurance level | Ai đang yêu cầu? Có xác thực thật không? |
| **Resource** | Asset ID, version, classification, category, owner, tenant | File nào và đang mang nhãn có hiệu lực nào? |
| **Purpose** | Công việc, case/order đang xử lý, điều kiện nghiệp vụ | Vì sao cần file thay vì xem hoặc tham chiếu? |
| **Action** | Preview, download original, redacted download, bulk export, print | Thao tác nào thực sự cần? |
| **Record/field scope** | Ticket được phân công, hàng được phép, cột đã duyệt | Có đang gom dữ liệu ngoài phạm vi không? |
| **Recipient/destination** | Người nhận, thiết bị, ứng dụng, domain, tenant | Dữ liệu sẽ tới đâu và được giữ ở đâu? |
| **Channel** | Proxy có xác thực, URL ký số, API, email, transfer job | Kênh có thực thi quyền và thu hồi phù hợp không? |
| **Time** | Thời hạn phân công, hiệu lực approval, TTL của URL/file tạm | Quyền còn hiệu lực đúng lúc tải không? |
| **Volume** | Số file, kích thước, số row, tần suất, tổng theo phiên | Có hành vi export hàng loạt không phù hợp không? |
| **Obligations** | DLP, watermark, mã hóa, audit, retention, cấm forward | Điều kiện bắt buộc đã thật sự được thực thi chưa? |

Nhãn, purpose ID, tenant ID hoặc recipient ID **do client gửi chỉ là yêu cầu**, không phải bằng chứng. Hệ thống phải đối chiếu bằng nguồn đáng tin như IAM, data catalog, policy registry, hệ thống phân công nghiệp vụ và record ACL.

### 5.1. ABAC/RBAC và phân quyền theo đối tượng

**RBAC** kiểm tra vai trò, ví dụ `support-agent`; **ABAC** có thể kết hợp label, purpose, vị trí truy cập, thiết bị quản lý và trạng thái công việc. Cả hai đều không thay thế **object-level authorization**. Nhân viên Support phải được kiểm tra đúng **ticket, tenant, attachment và mối quan hệ phân công**, không chỉ có role.

Một nhân viên đang xử lý ticket được xem tài liệu không có nghĩa **mọi attachment của tổ chức** thuộc phạm vi đó. Nếu tệp được lưu dưới đường dẫn có ID dễ đoán, kiểm tra quyền ở server vẫn bắt buộc; ID khó đoán giúp giảm khả năng dò nhưng không thay authorization.

### 5.2. Điều kiện xử lý và quyền của cá nhân

Hạn chế tải là một biện pháp bảo vệ, **không thay cho đánh giá mục đích và căn cứ/điều kiện xử lý** theo quy định áp dụng. Đồng thời, một yêu cầu xuất dữ liệu hợp lệ của cá nhân hoặc yêu cầu nghiệp vụ có nghĩa vụ cung cấp tài liệu cần có **luồng đáp ứng đúng thẩm quyền, an toàn và thời hạn áp dụng**; không dùng quy tắc nội bộ “cấm tải” để mặc nhiên từ chối mọi quyền hợp pháp.

## 6. Kiến trúc kiểm soát download end-to-end

~~~mermaid
flowchart TD
    U[Người hoặc dịch vụ yêu cầu tải] --> AUTH[Xác thực danh tính và ngữ cảnh]
    AUTH --> PEP[Download API / PEP]
    CAT[Catalog: approved label, owner, version] --> PDP[Policy decision point]
    IAM[IAM và hệ thống phân công, tenant] --> PDP
    RULE[Purpose, recipient, approval, retention policy] --> PDP
    PEP --> PDP
    PDP -->|DENY hoặc REVIEW| HOLD[Trả trạng thái an toàn, audit tối thiểu]
    PDP -->|ALLOW có điều kiện| SCOPE[Lọc asset, field, record và chọn bản]
    SCOPE --> GUARD[Kiểm tra nghĩa vụ, DLP, version, malware]
    GUARD --> DELIVERY{Cách giao file}
    DELIVERY -->|Proxy| PROXY[Stream có kiểm tra quyền]
    DELIVERY -->|Signed URL| SIGN[Link ngắn hạn, quyền và phạm vi cụ thể]
    PROXY --> CLIENT[Người nhận được duyệt]
    SIGN --> CLIENT
    PEP --> AUDIT[Audit metadata không chứa payload]
    SCOPE --> TEMP[File export tạm có TTL và owner]
    TEMP --> LIFE[Cleanup, retention và xóa]
    CLIENT --> EXTERNAL[Bản sao phía nhận: nghĩa vụ và rủi ro còn lại]
~~~

Sơ đồ mô tả kiến trúc mục tiêu, không có nghĩa signed URL và proxy được dùng đồng thời trong mọi hệ thống. **PEP** (policy enforcement point) thực hiện kiểm soát, **PDP** (policy decision point) đánh giá điều kiện. Với hệ thống nhỏ, hai chức năng có thể nằm trong một ứng dụng nhưng vẫn cần xác minh đầy đủ.

### Bước 1 – Định danh đúng file và nguồn

Tra metadata đáng tin gồm **asset ID, object ID, version, data owner, nhãn, category, tenant, trạng thái xóa/quarantine và quan hệ với case/order**. Không dùng trực tiếp đường dẫn do client cung cấp để mở bất kỳ file nào trong object store. Phải kiểm tra **object có đúng là tài nguyên được yêu cầu và đang thuộc phạm vi xử lý**.

### Bước 2 – Kiểm tra quyền tại thời điểm cấp dữ liệu

Xác minh user/service, MFA hoặc step-up nếu chính sách yêu cầu, role, tenant, assignment, purpose, action và điều kiện cho người nhận/kênh. Nếu nhãn chưa rõ, policy không truy xuất được hoặc approval hết hiệu lực, **không mặc nhiên cho download**. Có thể phản hồi DENY hoặc REVIEW_REQUIRED kèm mã lỗi không chứa dữ liệu nhạy cảm.

### Bước 3 – Chọn bản ít thông tin nhất

Trước khi phát file gốc, hỏi liệu bản **preview, trích đoạn, field projection, báo cáo tổng hợp hoặc tài liệu redacted** có đáp ứng nhu cầu không. Nếu cần file gốc để giám định hoặc kiểm toán, chính sách ghi rõ mục đích, giới hạn người nhận và những nghĩa vụ bảo vệ tương ứng.

### Bước 4 – Phát hành qua kênh được duyệt

Có thể stream qua ứng dụng để kiểm tra quyền tại thời điểm tải, hoặc cấp link có chữ ký ngắn hạn để giảm tải ứng dụng. Hai cách **khác nhau về khả năng thu hồi**, quản lý phiên và cách log. Không dùng một URL công khai dài hạn cho dữ liệu cần kiểm soát truy cập từng người.

### Bước 5 – Audit, thời hạn và dọn bản tạm

Ghi ai đã yêu cầu, tài sản/version, hành động, policy, quyết định, kết quả phát hành và dung lượng ở mức phù hợp. Một sự kiện “URL đã được cấp” **chưa chứng minh người nhận đã tải thành công**; cần tách sự kiện cấp link, bắt đầu truyền, hoàn thành/hủy/timeout khi hệ thống có khả năng quan sát và nghĩa vụ yêu cầu.

## 7. Các cấp độ hạn chế download

| Chế độ | Trường hợp phù hợp | Hạn chế thực tế |
| --- | --- | --- |
| **No download, view có kiểm soát** | Người dùng chỉ cần đọc nhanh một phần thông tin | Không chống hoàn toàn capture/copy |
| **Preview đã giảm dữ liệu** | Cần xác minh hình dạng hoặc kết luận, không cần bản gốc | Phải kiểm tra preview thực tế không còn thông tin thừa |
| **Redacted export** | Chia sẻ nội bộ/đối tác cần phần đã loại thông tin nhạy cảm | Kiểm tra text layer, metadata, comment, ảnh, tệp nhúng |
| **Download theo bản ghi** | Nhân viên xử lý file của hồ sơ được phân công | Phải ngăn lặp hàng nghìn lần để gom tập lớn |
| **Download có thời hạn/điều kiện** | File cần trong phiên công việc hoặc tác vụ ngắn | Quyền đã cấp có thể tồn tại tới khi TTL hết |
| **Download qua proxy** | Cần kiểm tra phiên và quyền tại mỗi request/đoạn truyền | Tăng chi phí hạ tầng; không thu hồi byte đã gửi |
| **Bulk export được duyệt** | Nhu cầu kiểm toán, báo cáo hoặc quyền dữ liệu hợp lệ | Cần hạn cột/hàng, hạn thời gian, quản lý file tạm |
| **Managed device/offline package** | Làm việc offline có nhu cầu chứng minh | Phụ thuộc quản lý thiết bị, thời hạn, mã hóa và đồng bộ quyền |

**Không coi cấu hình tắt Download là biện pháp DLP đủ cho dữ liệu đã hiển thị rõ.** Các cơ chế điều khiển UX chỉ là lớp hỗ trợ; thực thi quyền ở server và tối thiểu hóa nội dung là trọng tâm.

## 8. Presigned URL: tiện lợi nhưng cần hiểu giới hạn

**Presigned URL** là liên kết mang bằng chứng cho phép một thao tác cụ thể với object trong một khoảng thời gian. Nó có ích khi download file lớn từ object storage mà không đưa toàn bộ byte qua ứng dụng, nhưng một URL có quyền tải thường hoạt động giống **bearer capability**: người có URL có thể dùng nó trong thời hạn và điều kiện hệ thống lưu trữ kiểm tra.

### 8.1. Mẫu cấp URL an toàn

1. User xác thực và gửi **asset ID** tới ứng dụng, không gửi tùy ý storage key để được ký.
2. Backend kiểm tra **tenant, object ownership, quyền download, purpose, label, trạng thái và version** từ nguồn tin cậy.
3. Backend chỉ ký **object/version và HTTP method cụ thể**, trong thời hạn ngắn phù hợp với nghiệp vụ; tránh quyền ghi hoặc list không cần thiết.
4. Hệ thống áp quyền bucket/object và giới hạn phạm vi; bảo đảm object không công khai theo cách khác.
5. Trả URL qua kênh bảo vệ; **không ghi toàn bộ URL có chữ ký** vào log, analytics, referer hoặc ticket.
6. Ghi audit sự kiện cấp link với mã tham chiếu, policy và thời điểm, không chứa secret trong query string.
7. Nếu cần hủy quyền tức thời hoặc ràng buộc người nhận tại **mỗi request**, cân nhắc download proxy hoặc cơ chế token/identity binding được hạ tầng thực sự hỗ trợ.

**TTL ngắn không đồng nghĩa có thể thu hồi ngay.** Người đã nhận link có thể chuyển tiếp nó trong thời gian còn hiệu lực; có thể có request đã được chấp nhận trước khi quyền người dùng bị thu hồi. Một số hệ thống có cơ chế vô hiệu hóa object, thay key, khóa chính sách hoặc thu hồi credential, nhưng tác dụng phụ, khả năng cache và độ trễ phải được kiểm chứng. Không tuyên bố mọi presigned URL có khả năng “revoke” tức thời.

### 8.2. Trường hợp cần kênh proxy

Nếu RESTRICTED đòi xác minh user còn phân công mỗi lần tải, ứng dụng có thể **stream file qua service** và kiểm tra ở đầu request; với tệp rất lớn hoặc tải theo từng đoạn, cân nhắc kiểm tra lại quyền khi mở phiên, khi tái tiếp tục hoặc với từng Range request tùy thiết kế. Proxy cũng không thu hồi byte đã tới client, nhưng có thể chặn **những lần truy cập mới** sau khi quyền thay đổi.

### 8.3. Không biến URL thành danh tính

Một URL như `/files/customer-123/passport.pdf` vừa lộ metadata nhạy cảm trong log, vừa có thể bị đoán. Dùng object key không mang nội dung và check quyền server. **Obfuscation không phải authorization**: ngay cả UUID ngẫu nhiên vẫn cần policy xác minh người yêu cầu.

## 9. Export hàng loạt là một quyền riêng

Nguy cơ nghiêm trọng không chỉ đến từ một file mà từ việc **lặp hàng nghìn yêu cầu hợp lệ ở cấp từng đối tượng** để tạo dataset. Vì vậy, quyền tải một hồ sơ **không nên tự động cấp quyền bulk export**, và hạn mức phải tính trên tổng hành vi chứ không chỉ một HTTP request.

### 9.1. Các lớp giới hạn

| Biện pháp | Áp dụng cho | Lưu ý |
| --- | --- | --- |
| **Export entitlement riêng** | Role và phạm vi người được xuất hàng loạt | Không dựa vào quyền `view` thông thường |
| **Field allowlist** | Chỉ cột phục vụ báo cáo hoặc yêu cầu dữ liệu | Tránh `SELECT *`, kể cả trường mới |
| **Record filter** | Chỉ tenant, case, thời kỳ, nhóm được phép | Lọc tại nguồn trước khi tạo file |
| **Row/byte/file count budget** | Hạn số dòng và kích thước theo use case | Không thay kiểm tra nhãn/category |
| **Rate/velocity limit** | Số lần tải theo user, service, tenant hoặc thời gian | Ngăn chia nhỏ export thành nhiều request |
| **Step-up/MFA hoặc approval** | Export có hậu quả lớn, bulk RESTRICTED | Xem thẩm quyền và yêu cầu pháp lý thực tế |
| **Job bất đồng bộ có TTL** | Export nhiều dữ liệu cần tính toán | File tạm có owner, label, quyền và cleanup |
| **Recipient-bound delivery** | Đưa file cho người nhận được duyệt | Chống link công khai/chuyển tiếp ở mức hạ tầng |
| **Audit và alert** | Phát hiện xuất bất thường | Chỉ ghi metadata tối thiểu, không lưu toàn CSV |

Quota là **công cụ phát hiện/giới hạn hành vi**, không phải thay thế phân quyền. Nếu actor không có quyền xem record, 1 request cũng phải bị từ chối. Nếu actor có quyền xem 100 record, quota thấp không tự chứng minh mục đích export hợp lệ.

### 9.2. Ngăn “chia nhỏ để vượt hạn mức”

Người dùng có thể tải 100 file, mỗi lần 10 record thay vì một lần 1.000. Policy nên xem **cửa sổ thời gian, tổng số record khác nhau, loại dữ liệu, recipient, thiết bị và pattern truy cập**. Cần tránh đặt ngưỡng cứng vô căn cứ gây chặn công việc hợp lệ; ngưỡng dựa trên hành vi, tác động, nghiệp vụ và khả năng giám sát thật.

### 9.3. File export phải có vòng đời riêng

File CSV/ZIP được tạo từ database có thể còn trong object storage sau khi job kết thúc, bị gửi qua email hoặc được cache ở CDN. Gắn **asset ID, nhãn, owner, purpose, phiên bản dữ liệu, người nhận, thời điểm tạo, TTL và deletion workflow** cho file export; dọn cả đường thành công, lỗi, timeout và job bị hủy.

## 10. Download ở mức trường và bản ghi

Một API cho phép tải một file vẫn có thể làm lộ **dữ liệu vượt nhu cầu** nếu file được tạo từ toàn bộ entity. Trước khi serialize hoặc xuất, cần lọc **field scope** và **record scope** ở phía server.

### 10.1. Ví dụ: nhân viên Support xuất báo cáo

Nhân viên được phân công muốn báo cáo hiệu suất giải quyết ticket. Kết quả cần có thể chỉ gồm **ticket reference, category, ngày mở/đóng, trạng thái và thời gian xử lý**. Không tự xuất message body, ảnh giấy tờ, số điện thoại hoặc secret xuất hiện trong ticket.

| Trường | Có cần cho báo cáo hiệu suất? | Quyết định |
| --- | --- | --- |
| Ticket reference | Có | Giữ mã tham chiếu phù hợp |
| Category/trạng thái | Có | Giữ nếu không tiết lộ thông tin riêng quá mức |
| Thời gian mở/đóng | Có | Giữ độ chính xác cần cho chỉ số |
| Họ tên, điện thoại khách | Không | Loại khỏi export |
| Tin nhắn gốc | Không | Không đưa vào CSV |
| Ảnh đính kèm | Không | Không đưa vào ZIP |
| Credential dán nhầm | Không bao giờ dùng cho báo cáo này | Chặn và xử lý theo quy trình secret |

**Lọc tại backend**, không chỉ ẩn cột UI. Nên kiểm tra nested object, tệp đính kèm, sheet ẩn, metadata và những trường mới khi schema thay đổi.

### 10.2. Nếu cần bản gốc

Có những trường hợp được phép tải nguyên tài liệu, ví dụ một người có trách nhiệm cần bằng chứng giải quyết tranh chấp hoặc cơ quan có thẩm quyền yêu cầu theo quy trình hợp lệ. Khi đó cần **mục đích cụ thể, authority, đúng asset/version, kênh và retention**, không tùy tiện thay bằng bản thiếu nội dung đến mức không đáp ứng nghĩa vụ.

## 11. Tài liệu và tệp phi cấu trúc: không chỉ che tên file

PDF, DOCX, XLSX, ảnh, video, bản ghi âm và file nén có thể chứa **metadata nhúng, comment, revision, text layer, EXIF, GPS, speaker information, attachment và nội dung ẩn**. Khi tạo bản tải ít nhạy cảm hơn, cần kiểm tra nội dung thật của **bản phát hành**.

| Loại file | Điểm cần kiểm tra trước khi cấp download bản giảm dữ liệu |
| --- | --- |
| **PDF** | Text layer, metadata Author/XMP, annotation, attachment, trang ẩn, vùng redaction |
| **DOCX/PPTX** | Comment, tracked changes, author, phần nhúng, nội dung ở revision cũ |
| **XLSX** | Worksheet ẩn, named ranges, công thức, external link, custom properties |
| **Ảnh** | EXIF/GPS, thumbnail nhúng, metadata tác giả, độ phân giải |
| **Audio/video** | Track phụ, subtitle, transcript, metadata thời gian/vị trí |
| **ZIP/archive** | File bên trong, đường dẫn, dung lượng giải nén, tệp không hỗ trợ hoặc có secret |

**Masking giao diện không đồng nghĩa redaction file.** Vẽ hình chữ nhật đen lên đoạn số định danh trong PDF có thể để text layer đọc được. Việc loại metadata khỏi **bản phát hành** không nhất thiết có nghĩa phải xóa metadata chứng cứ ở **bản gốc**; hai bản cần nhãn, quyền, retention và lý do tồn tại riêng.

### 11.1. Kiểm tra tệp tải như đầu vào không tin cậy

Upload và file từ đối tác có thể chứa nội dung độc hại; hệ thống preview/chuyển định dạng cần hạn CPU, thời gian, kích thước, độ sâu nén và quyền. Không thực thi macro/script hoặc tải tài nguyên ngoài chỉ để tạo bản preview. Khi file chưa được quét hoặc đang quarantine, policy có thể **chặn download thường** cho tới khi có quyết định đúng.

### 11.2. File mang chữ ký/chứng cứ

Việc redaction hoặc chuyển định dạng có thể ảnh hưởng chữ ký số và tính toàn vẹn chứng cứ. Nếu cần phát hành bản đã giảm dữ liệu, hãy lưu và xác thực **bản gốc** đúng quyền, tạo **bản dẫn xuất** có quyết định riêng; không sửa trực tiếp bản gốc rồi tuyên bố nó còn nguyên giá trị chứng cứ.

## 12. Mã hóa, DLP, watermark và thiết bị nhận

Download minimization hoạt động tốt nhất khi phối hợp các lớp kiểm soát:

| Lớp | Công dụng | Không nên kỳ vọng |
| --- | --- | --- |
| **Encryption in transit/at rest** | Bảo vệ trên đường truyền và nơi lưu | Không ngăn người nhận hợp lệ tự lưu bản đã giải mã |
| **DLP** | Phát hiện/chặn nội dung, loại tệp hoặc kênh vượt policy | Không chính xác 100%; cần theo dõi false positive/negative |
| **Watermark** | Tăng truy vết, cảnh báo và răn đe trong trường hợp phù hợp | Không đảm bảo chặn ảnh chụp, crop hoặc chuyển đổi |
| **Device posture/MDM** | Giới hạn tài liệu xuống thiết bị quản lý, hỗ trợ kiểm soát bản local | Không bao trùm mọi sao chép hoặc ảnh chụp |
| **Step-up authentication** | Tăng bảo đảm danh tính trước thao tác nhạy cảm | Không xác minh tự động mục đích hay quyền record |
| **Download proxy** | Áp xác thực/quyền trên các request tải | Không lấy lại byte đã giao cho client |
| **Short-lived URL** | Hạn thời gian khả năng truy cập | Không đảm bảo chỉ người nhận ban đầu dùng URL |
| **Rate limit/quota** | Giảm gom dữ liệu quy mô lớn | Không thay kiểm tra quyền từng tài nguyên |
| **Audit/alert** | Phát hiện, điều tra và chứng minh hoạt động | Không thay việc giới hạn dữ liệu trước khi gửi |

### 12.1. BYOD và làm việc ngoại tuyến

Nếu nhân viên dùng thiết bị cá nhân hoặc cần offline, rủi ro phụ thuộc vào quản lý thiết bị, encryption, khả năng remote wipe, thời gian làm việc, quyền sao chép và đồng bộ. Có thể chọn **phiên remote có kiểm soát, file giảm dữ liệu, gói dữ liệu có thời hạn hoặc thiết bị được quản lý**. Không tự khẳng định có thể xóa mọi bản local khi thiết bị đã rời khỏi quyền điều khiển của tổ chức.

### 12.2. Đối tác và bên nhận

Một đối tác có thể cần file để hoàn thành nghiệp vụ nhưng không được chia sẻ tiếp cho mọi hệ thống của mình. Chính sách nên quy định **nhóm dữ liệu, trường, người nhận, kênh, vùng lưu, subprocessor, quyền tải, retention và yêu cầu xóa/hoàn trả** theo điều kiện đã được rà soát. Audit nội bộ không tự chứng minh đối tác đã xóa bản sao; cần cơ chế xác nhận hoặc bằng chứng phù hợp với khả năng kiểm tra và thỏa thuận.

## 13. Download API: mã giả kiểm soát

Thiết kế nên dùng **mã asset thay vì storage path tự khai**, kiểm tra quyền tại server và tạo bản dẫn xuất tối thiểu. Ví dụ sau dùng Python-like pseudocode:

~~~python
def evaluate_download(actor, asset_id, action, purpose, services):
    actor_ctx = services.identity.require_authenticated_actor(actor)
    asset = services.catalog.get_current_asset(asset_id)

    if asset is None or asset.deleted or asset.quarantined:
        return "DENY", None, "resource_unavailable"
    if not asset.classification_is_verified():
        return "REVIEW_REQUIRED", None, "classification_pending"
    if not services.policy.is_active_for(asset, purpose):
        return "DENY", None, "purpose_or_policy_denied"
    if not services.permissions.actor_can_access_asset(
        actor_ctx, asset, purpose, action
    ):
        return "DENY", None, "asset_permission_denied"
    if not services.permissions.tenant_and_record_scope_valid(
        actor_ctx, asset
    ):
        return "DENY", None, "scope_denied"
    if not services.policy.download_channel_allowed(
        actor_ctx, asset, action
    ):
        return "DENY", None, "channel_or_device_denied"
    if not services.quota.reserve_for_download(actor_ctx, asset, action):
        return "DENY", None, "download_budget_exceeded"

    variant = services.policy.select_minimal_variant(asset, action, purpose)
    if variant is None:
        return "REVIEW_REQUIRED", None, "no_approved_variant"
    return "ALLOW", variant, "approved"

def download_asset(actor, asset_id, action, purpose, services):
    decision, variant, reason = evaluate_download(
        actor, asset_id, action, purpose, services
    )
    services.audit.record_metadata_only(
        actor, asset_id, action, decision, reason
    )
    if decision != "ALLOW":
        raise PermissionError("Download not permitted")

    # Không nhận storage_key tùy ý từ client.
    # Đối chiếu version, quyền và trạng thái ngay trước khi truyền.
    services.policy.revalidate_before_delivery(actor, variant, purpose)
    response = services.delivery.stream_approved_variant(variant)
    return services.delivery.apply_safe_response_policy(response, variant)
~~~

Đoạn trên **không phải thư viện triển khai production**: còn cần xử lý race condition giữa lần check và lúc stream, reservation/quota khi request lỗi, status code, HTTP Range, idempotency, timeout, audit kết quả, storage authorization, encryption, cache, loại nội dung và quản lý phiên. Nếu dùng link ký số, hàm cấp link phải xét riêng **TTL, phạm vi method/object/version, logging và hạn chế chuyển tiếp**.

### 13.1. Không tin filename, nhãn hoặc tenant do client cung cấp

Client có thể gửi `asset_id`, `purpose` và đề nghị action. Server phải lấy nhãn, chủ sở hữu, storage key, tenant thật và record relationship từ **nguồn đáng tin**. Nếu API nhận `/download?path=...` rồi mở tệp chỉ dựa trên đường dẫn, việc duyệt thư mục hoặc IDOR có thể gây lộ dữ liệu.

### 13.2. Xử lý đúng khi policy không sẵn sàng

Nếu PDP hoặc catalog lỗi, một luồng nhạy cảm không được mặc định chuyển thành ALLOW. Có thể dùng cache policy còn hiệu lực trong những điều kiện đã được duyệt hoặc đặt REVIEW_REQUIRED/đưa vào hàng đợi, nhưng cần xem **độ tươi của quyền, trạng thái thu hồi và hành động sắp thực hiện**. Một approval hết hạn không trở nên hợp lệ chỉ vì dịch vụ kiểm tra đang ngừng.

## 14. Policy-as-code cho giới hạn download

Mẫu YAML dưới đây là **cấu hình giả định**, nhằm thể hiện cách kết nối nhãn và quyền hành động với phạm vi nghiệp vụ; không phải chuẩn của một sản phẩm cụ thể.

~~~yaml
policy_id: support-attachment-download-v3
status: APPROVED_POLICY
data_asset: support.ticket_attachment
data_owner: support-data-owner
classification:
  default_label: CONFIDENTIAL
  category_tags:
    - personal_data_possible
    - unstructured_content
  source_label_ref: trusted-support-catalog
purposes:
  - resolve_assigned_support_ticket
actions:
  preview:
    allowed_roles:
      - assigned-support-agent
    variant: approved_preview
    record_scope: assigned_tickets_only
  download_redacted:
    allowed_roles:
      - authorized-support-reviewer
    variant: validated_redacted_copy
    record_scope: approved_tickets_only
  download_original:
    allowed_roles:
      - explicitly_authorized-evidence-reviewer
    requires:
      - active_case_assignment
      - current_asset_version
      - valid_approval_when_required
      - managed_delivery_channel
      - metadata_only_audit
    record_scope: approved_case_only
  bulk_export_original:
    default_decision: DENY
    exception_policy_ref: approved-case-export-exception
delivery:
  allowed_channels:
    - authenticated-download-proxy
  public_link: false
  default_cache_policy: private_no_store
  signed_url_if_exception:
    permitted: true
    requires_separate_review: true
    ttl_seconds: 120
    method_scope: GET
  export_file_ttl_ref: controlled-export-lifecycle
guards:
  - enforce_tenant_and_record_authorization
  - enforce_field_and_file_variant_scope
  - deny_deleted_or_quarantined_assets
  - prevent_unapproved_forwarding
  - reject_untrusted_storage_paths
  - limit_request_velocity_and_volume
  - check_label_and_approval_version
  - redact_sensitive_download_logs
retention_rule_ref: approved-support-content-retention
deletion_workflow_ref: support-attachment-deletion
review_triggers:
  - changed_classification
  - new_download_action
  - new_recipient_or_device_group
  - bulk_export_requirement
  - changed_file_contents_or_metadata
  - changed_retention_or_backup_policy
~~~

Những tham chiếu `approved-...` chỉ là ví dụ học tập, **không chứng minh phê duyệt thật**. `ttl_seconds: 120` là **con số minh họa**, không phải thời hạn tối ưu phổ quát; chọn TTL phải cân bằng kích thước file, độ ổn định mạng, nguy cơ link bị rò rỉ và yêu cầu tải lại. Thuộc tính `prevent_unapproved_forwarding` chỉ có tác dụng nếu hệ thống triển khai được cơ chế ràng buộc danh tính hoặc kênh phù hợp; không được giả định signed URL bearer tự ngăn chuyển tiếp.

## 15. HTTP, CDN và những điểm dễ làm mất kiểm soát

Ngay cả khi policy ở tầng ứng dụng đúng, hạ tầng tải file có thể để lộ dữ liệu qua cache, redirect, log hoặc cách trình duyệt xử lý nội dung.

| Điểm | Rủi ro | Biện pháp kiểm tra |
| --- | --- | --- |
| **Response cache** | File riêng tư được cache dùng chung | Chọn chính sách cache phù hợp, ví dụ `Cache-Control: private, no-store` khi cần |
| **CDN/proxy cache** | CDN phục vụ byte sau khi quyền bị thu hồi | Cấu hình key/quyền/TTL, vô hiệu hóa cache và thử đường thực |
| **Content-Disposition** | File độc hại hoặc tên file không an toàn | Làm sạch filename; chọn attachment/inline phù hợp |
| **Content-Type/sniffing** | File HTML/script được hiển thị như nội dung đáng tin | Kiểm tra MIME, đặt loại phản hồi đúng và cơ chế chống sniffing phù hợp |
| **Redirect** | Chuyển tới URL có token dài hạn hoặc ngoài domain được duyệt | Kiểm tra đích, thời hạn và không log query có chữ ký |
| **Range/partial request** | Vượt quota hoặc tải tiếp sau đổi quyền | Xác thực mỗi request/đoạn tải theo policy, quản lý phần đã tải |
| **HEAD/metadata endpoint** | Lộ tên file, kích thước, owner hoặc existence | Phân quyền metadata tương ứng, không trả thông tin quá mức |
| **Error response** | Lộ storage key, internal path hoặc thông tin người khác | Thông báo lỗi trung tính, log mã tham chiếu |
| **Download history** | URL/file name lộ trong browser hoặc endpoint agent | Không đưa PII vào tên file/link; hạn chế log và telemetry |

**No-store không phải cơ chế xóa mọi bản trên thiết bị.** Nó hướng dẫn các thành phần cache tuân thủ HTTP, nhưng người nhận vẫn có thể lưu file sau khi tải. Đối với hệ thống có yêu cầu kiểm soát cao, cần thử trên browser/CDN/thiết bị thực thay vì chỉ nhìn header response.

### 15.1. File lớn và tải tiếp

Khi tải file nhiều GB, TTL quá ngắn có thể khiến người dùng hợp lệ không hoàn thành; TTL quá dài tăng rủi ro lộ link. Một phương án là **session download qua proxy, phân đoạn với URL ngắn hạn hoặc token ràng buộc phiên**, kiểm tra lại quyền ở mỗi lần tiếp tục khi phù hợp. Cần xác định **quyền hết hạn giữa lúc stream có dừng ngay không**, tác động tới trải nghiệm và yêu cầu toàn vẹn file.

## 16. Audit download đủ để truy vết nhưng không sao chép dữ liệu

Một log tốt phục vụ điều tra ai truy cập dữ liệu nào và theo policy nào, nhưng không tạo bản sao raw payload hoặc presigned URL.

| Thông tin audit | Giá trị |
| --- | --- |
| Request/download event reference | Liên kết quá trình cấp quyền, truyền file và xử lý sự cố |
| Subject/service reference | Ai yêu cầu theo danh tính đã xác thực |
| Asset ID + version | Tải đúng phiên bản nào, không ghi nội dung |
| Action/variant | Preview, bản redacted hay bản gốc |
| Purpose và policy version | Lý do và quy tắc được áp |
| Recipient/channel/device posture khi cần | Xác định nơi dữ liệu được cấp |
| Decision + reason code | ALLOW, DENY, REVIEW_REQUIRED hoặc điều kiện |
| Issued/download started/completed/failed | Phân biệt cấp link với truyền byte thực tế |
| Bytes sent/count bucket theo nhu cầu | Theo dõi quy mô không log payload |
| Time và TTL | Truy vết quyền và đường tải |

**Không nên ghi nguyên query string của signed URL, token, cookie, số điện thoại, tên file nhạy cảm hoặc cả tài liệu** vào hệ thống quan sát. Các mã tham chiếu và category cũng có thể liên kết tới cá nhân, vì vậy audit cần **quyền, purpose và retention riêng**.

### 16.1. Diễn giải kết quả tải cho chính xác

- **Signed URL issued:** đã cấp khả năng truy cập trong phạm vi/thời hạn.
- **HTTP request received:** có yêu cầu tải, chưa chứng minh dữ liệu đến người nhận.
- **Response delivered:** phía server báo hoàn tất truyền theo cách nó quan sát; vẫn có thể không chứng minh người dùng đã lưu/đọc.
- **File opened/used:** thường không thể xác minh chắc chắn chỉ từ log server.

Khi điều tra hoặc thống kê export, không dùng sự kiện cấp URL như bằng chứng chắc chắn đã tải thành công, cũng không dùng absence of download log để kết luận không có bản sao ở một kênh không được giám sát.

## 17. Retention và xóa dữ liệu sau download

Hạn chế download chỉ giảm nguy cơ phát tán, **không thay thế retention hoặc xóa dữ liệu ở nơi nhận**. Mỗi bản sao có thể có vòng đời khác nhau:

| Vị trí | Câu hỏi | Kiểm soát |
| --- | --- | --- |
| **File gốc** | Tại sao còn giữ, ai được tải, khi nào hết purpose? | Data owner, label, quyền, retention và deletion |
| **Preview/redacted copy** | Có chứa thông tin riêng và được tạo từ version nào? | Nhãn dẫn xuất, TTL, quyền và xóa theo lineage |
| **Export job/output** | File tạm còn sau thành công/lỗi/hủy? | Cleanup, hạn link, owner và thời gian tồn tại |
| **Cache/CDN** | Có bản sao riêng tư được phục vụ sau thu hồi? | Cache policy, invalidation, kiểm tra đường tải thực |
| **Downloads trên thiết bị** | Đơn vị còn kiểm soát máy, đồng bộ và file local không? | Managed device, hướng dẫn và nghĩa vụ xóa nếu khả thi |
| **Email/đối tác** | Bên nhận có được lưu/chia sẻ tiếp không? | Thỏa thuận, phạm vi, thời hạn và xác nhận xử lý |
| **Log/DLP/quarantine** | Có bản copy hoặc trích đoạn chứa PII? | Metadata tối thiểu, quyền hẹp, lifecycle |
| **Backup/DR** | Có file nguồn hoặc bản export cũ trong bản sao? | Lịch hết hạn và quy trình áp lại xóa/thu hồi sau restore |
| **Staging/test** | Có bản production được đưa sang môi trường ít bảo vệ? | Synthetic data mặc định, ngoại lệ có owner và TTL |

### 17.1. Thu hồi quyền khác xóa file đã giao

Nếu một người đã tải file gốc và lưu vào thiết bị cá nhân, **thu hồi quyền ở server không thể bảo đảm xóa file đó**. Khi cấp download cho nhóm nhạy cảm, cần xem **khả năng quản lý nơi nhận, điều kiện sử dụng, giới hạn retention và rủi ro còn lại** ngay từ trước khi phát file. Tùy môi trường, tổ chức có thể triển khai endpoint management hoặc điều khoản xử lý với đối tác, nhưng vẫn không nên hứa thu hồi tuyệt đối.

### 17.2. Xóa tại nguồn và bản dẫn xuất

Khi một yêu cầu xóa hợp lệ hoặc hết thời gian giữ:

1. Xác định asset/version, mục đích và ngoại lệ giữ nếu có.
2. Dừng cấp link/download mới không còn được phép; hủy quyền hoặc đối tượng còn hiệu lực nếu kỹ thuật hỗ trợ.
3. Xử lý kho nguồn, preview, redacted copy, export tạm, cache, search/index, queue và bên nhận theo data map.
4. Xác minh file do job download tạo trên server đã được dọn, kể cả job lỗi, timeout và hủy.
5. Quản lý backup còn trong thời hạn và áp lại sự kiện xóa sau restore.
6. Ghi rõ những nơi không thể xác nhận xóa, nghĩa vụ xử lý, rủi ro và bằng chứng; **không tuyên bố đã xóa ở mọi nơi** khi thiếu cơ sở.

Không xóa hồ sơ đang có nghĩa vụ giữ hợp lệ chỉ để đạt KPI. **Retention và erasure phải theo mục đích, quy định và quyết định có thẩm quyền**.

## 18. Các tình huống bảo mật phải kiểm thử

### 18.1. Các kiểu tấn công/lỗi thường gặp

| Tình huống | Điều có thể xảy ra | Kiểm soát |
| --- | --- | --- |
| **IDOR/BOLA** | User thay `asset_id` để tải file của tenant khác | Authorization cấp đối tượng ở server |
| **Broken function-level authorization** | Người chỉ có quyền xem gọi trực tiếp endpoint export | Quyền action riêng cho download/export |
| **Mass scraping** | Nhiều request nhỏ gom toàn bộ hồ sơ | Scope, rate/volume budget, giám sát và phát hiện bất thường |
| **Presigned URL forwarding** | Link bị gửi cho người ngoài | TTL, thiết kế ràng buộc người nhận hoặc proxy khi cần |
| **TOCTOU** | Quyền bị thu hồi sau check trước khi tải | Revalidate tại điểm giao, TTL, phiên bản/assignment |
| **Stale cache** | CDN tiếp tục phục vụ file khi nhãn đã tăng | Cache policy, purge và kiểm thử trên đường CDN |
| **Filename/metadata leak** | URL/log/HEAD lộ người, dự án hoặc hồ sơ | Mã opaque, phân quyền metadata, log tối thiểu |
| **Nested file/excessive export** | Trường ẩn, sheet, image EXIF còn trong bản xuất | Kiểm tra redaction file thực tế |
| **Range request abuse** | Chia nhỏ request hoặc tải tiếp ngoài quota | Quyền và quota theo phiên/đối tượng, kiểm tra lại |
| **CSV/formula injection** | File xuất có giá trị bắt đầu bằng công thức bị phần mềm bảng tính diễn giải | Encode/escape dữ liệu xuất theo ngữ cảnh phù hợp |
| **Sensitive error logging** | Lỗi tải ghi signed URL/body/token | Sanitization, kiểm tra đường lỗi và APM |
| **Export job reuse** | Người khác đoán được link file tạm còn tồn tại | Object ID khó đoán, kiểm tra owner, TTL, không public |
| **Backup restore** | File đã xóa hoặc nhãn cũ xuất hiện lại | Reapply deletion, ACL, nhãn sau restore |

### 18.2. Cần kiểm thử qua cả đường quản trị và API

Không chỉ thử nút “Download” trên giao diện. Phải kiểm tra **REST/GraphQL API, endpoint preview, export job, object storage, signed URL, file link trong email, batch, công cụ admin, app mobile và tích hợp SaaS**. Một đường truy cập được bỏ quên có thể làm vô hiệu toàn bộ policy.

## 19. Bộ negative tests end-to-end

| Test | Kết quả mong đợi |
| --- | --- |
| User A thử download attachment của ticket B không thuộc quyền | DENY; không lộ file, metadata nhạy cảm hay storage key |
| User cùng tenant nhưng không được phân công | DENY khi record scope không phù hợp |
| User có quyền view nhưng không có quyền download | Endpoint trả DENY dù UI đã bị can thiệp |
| User tự gửi label=PUBLIC hoặc role=admin | Server dùng nhãn/danh tính từ nguồn tin cậy |
| Export thêm cột `phone` ngoài allowlist | Không đưa cột vào file, báo lỗi hoặc yêu cầu review theo policy |
| User chia nhiều lần export để vượt hạn | Budget/giám sát phát hiện hoặc chặn theo giới hạn đã duyệt |
| User đổi filename/object key trong yêu cầu | Không thể truy cập tệp ngoài asset được cấp quyền |
| Tài liệu RESTRICTED chưa có approval | Không cấp link/bản gốc, có luồng review |
| URL ký số bị chuyển cho người khác | Thể hiện đúng rủi ro bearer; nếu yêu cầu ràng buộc identity, thiết kế phải chặn |
| Quyền bị thu hồi trước khi cấp URL | Không có URL mới được cấp |
| Quyền bị thu hồi khi URL cũ còn hiệu lực | Test độ trễ/khả năng thu hồi thật, không giả định tức thời |
| Truy cập lại bằng Range sau khi quyền hết hạn | Policy/TTL được thực thi theo kiến trúc |
| File riêng tư được yêu cầu qua CDN không có quyền | Không cache/phục vụ công khai |
| Header của response có cache policy sai | Test bắt lỗi và sửa trước triển khai |
| Link tới PDF redacted vẫn có text layer chứa PII | Không phát hành; kiểm tra lại bản dẫn xuất |
| Export XLSX chứa worksheet ẩn | Không cho tải như bản đã giảm dữ liệu nếu chưa xử lý |
| File CSV có giá trị được diễn giải như công thức | File được tạo với cơ chế bảo vệ phù hợp |
| Export job timeout hoặc bị hủy | File tạm được dọn, không giữ link vô thời hạn |
| Log lỗi download chứa URL có chữ ký | Test thất bại; log phải được sửa/loại thông tin dư |
| Test/staging thử tải snapshot production | Có kiểm soát/phê duyệt; synthetic data là mặc định |
| Khôi phục backup trước lệnh xóa | Không mở lại quyền/tải file cũ trước khi áp xóa/nhãn mới |
| Người có quyền yêu cầu xuất dữ liệu hợp lệ | Có luồng xử lý đúng thẩm quyền và thời hạn, không bị chặn vô căn cứ |

### 19.1. Kiểm thử vận hành

Ngoài test DENY, cần đo **thời gian tạo export, latency stream, tỷ lệ lỗi, tốc độ tải file lớn, timeout, retry, Range, hiệu quả CDN, throughput, bước step-up và khả năng hỗ trợ công việc offline hợp lệ**. Một biện pháp giảm rủi ro làm gián đoạn nghiệp vụ không có phương án thay thế cần được đánh giá, không mặc định là triển khai tốt.

## 20. Chỉ số đánh giá download minimization

| Chỉ số | Phương pháp | Giới hạn diễn giải |
| --- | --- | --- |
| **Download entitlement coverage** | Điểm tải có policy cụ thể / tổng điểm tải phát hiện | Các endpoint ẩn/shadow có thể ngoài mẫu số |
| **Object-level authorization pass** | Test sai tenant/record được từ chối / tổng test phủ định | Cần test version, preview, Range và link trực tiếp |
| **Raw vs redacted download ratio** | Tỷ lệ dùng bản gốc so với bản ít dữ liệu | Không tối ưu mù quáng; có nhu cầu gốc hợp lệ |
| **Bulk export scope** | Số field/row/recipient trong export so với mục đích đã duyệt | File nhỏ vẫn có thể chứa secret |
| **Download velocity** | Request/asset/byte theo actor và kỳ | Phải xem mùa vụ và hành vi nghiệp vụ hợp lệ |
| **Expired link access** | Link quá hạn/đã thu hồi còn dùng được | Phân biệt token bearer và kênh proxy |
| **Export file TTL compliance** | File tạm được dọn đúng hạn / số file tạo | Cần kiểm tra cả lỗi/hủy và bản backup |
| **Policy propagation latency** | Từ đổi nhãn/thu hồi tới khi các đường tải áp policy mới | Độ trễ tạo cửa sổ phơi lộ |
| **Sensitive audit spill** | Sự kiện log có payload/token/PII ngoài phạm vi | Cần scan có kiểm soát và xử lý sự cố |
| **Deletion evidence coverage** | Bản nguồn/dẫn xuất được xác minh xử lý / số bản cần xử lý | Không cộng bừa backup hợp lệ vào “đã xóa” |
| **Authorized task completion** | Tác vụ hợp lệ hoàn thành khi hạn chế download | Chặn mọi người có thể tạo “100% deny” nhưng thất bại nghiệp vụ |

Một KPI “số lượt download giảm 80%” không tự chứng minh minimization đúng: người dùng có thể chuyển sang copy text, screenshot hoặc kênh ngoài kiểm soát. Chỉ số phải đối chiếu **mức dữ liệu thực được chia sẻ, khả năng đáp ứng công việc, rủi ro còn lại và những đường xuất khác**.

## 21. Ai có quyền thiết kế và phê duyệt?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Xác định dữ liệu, nhãn và phạm vi download/export trong thẩm quyền |
| **Data steward** | Duy trì inventory, lineage, classification, loại bản dẫn xuất và bằng chứng |
| **Business/Product owner** | Giải thích nhiệm vụ nào cần xem hoặc tải file gốc, tác động nếu không tải |
| **Security** | Đánh giá IDOR, DLP, link, thiết bị, bulk export và sự cố |
| **Privacy/Legal/Compliance** | Xác minh nghĩa vụ, quyền cung cấp dữ liệu và điều kiện xử lý liên quan |
| **Engineering/API team** | Thực thi object/field/record scope, download endpoint, audit và quota |
| **Storage/Platform team** | IAM, bucket/CDN, link ký số, cache, lifecycle, quyền restore |
| **SRE/Operations** | Theo dõi độ trễ, tệp lớn, timeout, phương án khôi phục và cảnh báo |
| **Reviewer được ủy quyền** | Phê duyệt tải gốc hoặc bulk export khi quy trình yêu cầu |
| **Đối tác/recipient** | Sử dụng, giữ, xóa và chia sẻ tiếp theo phạm vi được duyệt |

### 21.1. Rà soát lại khi nào?

- Asset được đổi nhãn, thêm category nhạy cảm hoặc được bổ sung attachment/version mới.
- Xuất hiện endpoint download/export mới, mobile offline hoặc link share ngoài tổ chức.
- Thêm consumer/partner, thiết bị, vùng lưu hoặc nhà cung cấp AI.
- Vai trò người dùng đổi, kết thúc phân công hoặc thay mục đích sử dụng.
- Chuyển từ proxy sang signed URL, thay TTL, chính sách CDN hoặc cơ chế thu hồi.
- Tăng giới hạn bulk export, thêm trường/nested object hoặc quyền chia sẻ tiếp.
- Thay retention, backup/restore, cơ chế redaction hoặc hệ thống log.
- Phát hiện truy cập sai tenant, lộ URL, download bất thường hoặc bản sao ngoài data map.

Ngoại lệ hợp lệ cần **mục đích, phạm vi, người phê duyệt đủ thẩm quyền, biện pháp bảo vệ, thời hạn và hậu kiểm**. Không coi việc không có phản hồi là phê duyệt, và không dùng ngoại lệ nội bộ để bỏ qua nghĩa vụ bắt buộc.

## 22. Bài tập tình huống: cổng hỗ trợ và kho tài liệu doanh nghiệp

**Bối cảnh.** Một công ty có cổng Support. Mỗi ticket chứa thông tin liên hệ, nội dung chat, ảnh chụp màn hình và đôi khi có giấy tờ cá nhân. Hệ thống dùng object storage để giữ attachment, cấp URL ký số có hiệu lực 24 giờ sau khi người dùng bấm Preview. Một nhân viên chỉ cần xem ticket được phân công nhưng endpoint `/api/files/{fileId}/download` kiểm tra mỗi `role=support-agent`, không kiểm tra tenant hay quyền với ticket. Người dùng có thể export CSV tất cả ticket trong một tháng, mặc định gồm tin nhắn gốc và số điện thoại. Link tải file export không hết hạn và được ghi vào log; CDN cache file theo URL; staging dùng snapshot production. Data owner đã gắn nhãn CONFIDENTIAL cho ticket nhưng chưa có policy download riêng.

### 22.1. Câu hỏi thực hành

1. Liệt kê những đường **download thật sự**, không chỉ nút Download trên UI.
2. Phân biệt quyền `preview_attachment`, `download_original` và `bulk_export`; ai có nhu cầu chính đáng ở từng quyền?
3. Chỉ ra lỗ hổng phân quyền theo object/tenant và đề xuất kiểm soát ở server.
4. Vì sao URL ký số 24 giờ và CDN cache có thể nguy hiểm? Khi nào proxy phù hợp hơn?
5. Thiết kế **CSV tối thiểu** cho báo cáo hiệu suất hỗ trợ.
6. Nêu cách bảo vệ log, export tạm, thiết bị nhận, backup và staging.
7. Nếu một ticket bị nâng lên RESTRICTED hoặc có yêu cầu xóa hợp lệ, những nơi nào phải cập nhật?
8. Đề xuất ít nhất tám negative tests và bốn KPI cân bằng bảo mật với khả năng làm việc.

### 22.2. Đáp án định hướng

**Đường download:** endpoint file gốc, preview/thumbnail, URL ký số, CDN, CSV export, API tra cứu attachment, job tạo file, link email, backup/restore và truy cập quản trị. Phải xác minh cả mobile và đường gọi trực tiếp bằng client khác trình duyệt.

**Quyền:** Support được phân công thường cần xem nội dung ticket; quyền tải nguyên attachment cần nhu cầu rõ hơn, người hoặc quy trình được ủy quyền và kênh phù hợp. Bulk export không được kế thừa từ role có quyền xem từng ticket. Một bộ phận báo cáo có thể chỉ cần category, trạng thái, thời gian xử lý và mã ticket theo phạm vi.

**Phân quyền:** endpoint phải lấy asset từ catalog, xác minh user/role, **tenant, ticket assignment, label, version, action và purpose** trước khi cấp byte hoặc URL. File ID ngẫu nhiên không thay kiểm tra quyền. Nếu file thuộc tenant khác hoặc ticket không được phân công, từ chối cả metadata nhạy cảm.

**Link/CDN:** signed URL bearer 24 giờ có thể được chuyển tiếp và còn hiệu lực sau khi quyền ứng dụng bị thu hồi; CDN có thể tiếp tục phục vụ bản cũ nếu cache sai. Chọn TTL theo nhu cầu, chính sách cache riêng tư và cơ chế revoke thực tế; dùng proxy khi cần xác minh danh tính ở mỗi lần truy cập. Test đường CDN thật.

**CSV:** chọn field allowlist gồm ticket_ref, category phù hợp, thời gian mở/đóng và trạng thái; loại message body, liên hệ, attachment và các thuộc tính dư. Lọc phạm vi bản ghi ở server, giới hạn số row và lưu export có TTL.

**Vòng đời:** log chỉ sự kiện và mã tham chiếu, không lưu URL có chữ ký; preview/export tạm có owner và lịch dọn; thiết bị nhận phải được xem xét theo nhãn; backup có lịch hết hạn/quyền khôi phục; staging dùng synthetic data.

**Đổi nhãn/xóa:** đồng bộ ACL của source, endpoint, preview, search/index, CDN, cache, export jobs, link còn hiệu lực, đối tác và bản dẫn xuất. Với backup bất biến, xử lý theo lịch và áp lại yêu cầu xóa khi restore; ghi bằng chứng, không khẳng định xóa hoàn toàn bản đã tải xuống thiết bị không được quản lý.

**Kiểm thử và KPI:** thử IDOR giữa tenant, không được phân công, role view gọi bulk export, giả nhãn, link forward, quyền bị thu hồi, CDN stale, Range sau hết hạn, CSV có cột thừa, log signed URL, export job hủy, restore và staging. Theo dõi object-level deny, raw/redacted ratio, link còn tải sau thu hồi, file tạm quá TTL, propagation latency và tỷ lệ công việc hợp lệ hoàn thành.

## 23. Checklist triển khai giới hạn download

- [ ] Có inventory tất cả **đường xem/tải/preview/export/print/sync/API** và owner.
- [ ] Phân biệt quyền **view, download original, redacted download, share link, bulk export**.
- [ ] Quyết định tải dựa trên approved label, category, purpose, principal, tenant, record và field scope.
- [ ] Không tin nhãn/role/tenant/storage path do client tự khai; quyền được kiểm tra ở server.
- [ ] Thiếu nhãn, policy, approval hoặc danh tính không thành ALLOW mặc định.
- [ ] Đã xác định khi nào **chỉ preview**, khi nào cần bản gốc và khi nào cần bản giảm dữ liệu.
- [ ] Có kiểm tra đúng asset/version và trạng thái deleted/quarantine trước khi giao byte.
- [ ] URL ký số có phạm vi object/method/thời hạn thích hợp; hiểu giới hạn chuyển tiếp và thu hồi.
- [ ] Có phương án proxy hoặc identity-bound download khi yêu cầu kiểm tra quyền mỗi lần tải.
- [ ] Có field/record allowlist, không export nguyên entity hoặc dữ liệu thừa.
- [ ] Bulk export có quyền riêng, budget, giới hạn số file/row và kiểm tra tái sử dụng.
- [ ] File download/export tạm có TTL, quyền riêng, cleanup khi thành công/lỗi/hủy.
- [ ] Header, cache, CDN, Range, redirect, tên file và metadata không mở đường lộ dữ liệu.
- [ ] Redacted file đã được kiểm tra text layer, metadata, revision, tệp nhúng và khả năng suy luận.
- [ ] DLP, watermark, quản lý thiết bị và step-up được dùng đúng vai trò, không quảng bá như bảo đảm tuyệt đối.
- [ ] Log/audit ghi quyết định, ID, policy và kết quả tối thiểu, không raw payload/signed URL.
- [ ] Có data map cho preview, CDN, file export, downloads, email, đối tác, backup, log và test.
- [ ] Retention và xóa được kiểm soát ở nguồn và bản dẫn xuất; hiểu giới hạn thu hồi bản đã nhận.
- [ ] Backup/restore không làm hồi sinh quyền hoặc dữ liệu đã xóa ngoài phạm vi hợp lệ.
- [ ] Staging/test dùng dữ liệu giả; ngoại lệ production có đánh giá, quyền và thời hạn.
- [ ] Đã chạy negative tests cho IDOR, bulk scraping, URL forwarding, stale cache và policy revocation.
- [ ] Đã đo quyền thực tế, lượng dữ liệu giao, hạn link/file tạm và khả năng đáp ứng công việc hợp lệ.
- [ ] Mọi thay đổi về nhãn, người nhận, kênh, phiên bản, retention và export đều kích hoạt rà soát.

**Ghi nhớ:** giới hạn download không phải chỉ là **ẩn một nút hoặc đặt kích thước file tối đa**. Đó là quyết định **có thực sự cần giao bản sao hay không**, nếu cần thì chọn đúng phiên bản, đúng phần dữ liệu và đúng người nhận với quyền, mục đích, thời hạn, kênh và hậu kiểm phù hợp. Bảo vệ hiệu quả kết hợp **authorization cấp đối tượng, field/record minimization, download proxy hoặc signed URL được thiết kế đúng, kiểm soát bulk export, cache/log/backup, retention và xóa**. Một khi dữ liệu đã tới nơi nhận, khả năng thu hồi có giới hạn — vì vậy **giảm bản sao trước khi phát hành luôn quan trọng hơn cố lấy lại dữ liệu đã tải**.
