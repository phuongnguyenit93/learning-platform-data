# Share data trong Data lifecycle: chia sẻ đúng mục đích, đúng phạm vi và kiểm soát bản sao

## 1. Share data là gì trong vòng đời dữ liệu?

**Share data** là giai đoạn một chủ thể hoặc hệ thống **cấp quyền truy cập, chuyển giao, công bố hoặc làm cho dữ liệu sẵn có đối với một chủ thể/hệ thống khác** để đáp ứng một mục đích xác định. Bên nhận có thể là **người dùng cùng tổ chức, một service nội bộ, đối tác xử lý dữ liệu, khách hàng, đơn vị kiểm toán hoặc công chúng**, tùy trường hợp. Một lần chia sẻ có thể tạo **quyền mới, luồng dữ liệu mới, bản sao mới và nghĩa vụ quản lý mới**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, giai đoạn này liên kết trực tiếp với **kiểm kê dữ liệu, phân loại/gắn nhãn nhạy cảm, mục đích xử lý, giới hạn thu thập/lưu/xử lý, masking/redaction, encryption, DLP, retention/deletion và bảo vệ log, backup, dữ liệu kiểm thử**. Một dữ liệu được mã hóa tốt ở nguồn vẫn có thể bị chia sẻ sai nếu ứng dụng **giải mã rồi gửi nhiều trường hơn người nhận cần**.

Ví dụ, nền tảng bán hàng có một đơn chứa **order_ref, trạng thái, tên người nhận, số liên hệ, địa chỉ, lịch sử mua và ghi chú hỗ trợ**. Đối tác giao hàng có thể cần **mã đơn và thông tin giao cần thiết cho những đơn đang được phân công**, nhưng không cần **toàn bộ lịch sử mua hoặc ghi chú nội bộ**. Tương tự, dashboard điều hành chỉ cần **số đơn theo tỉnh**, không cần một file CSV chứa từng địa chỉ.

> **Nguyên tắc cốt lõi:** Chỉ chia sẻ **dữ liệu cần thiết**, tới **người nhận được phép**, vì **mục đích đã xác định**, qua **kênh có kiểm soát**, trong **thời hạn và phạm vi sử dụng hợp lệ**. Quyền xem tại nguồn **không tự tạo quyền xuất, sao chép hoặc chia sẻ tiếp**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Đặt Share data trong chuỗi **Collect → Store → Use/Process → Share → Retain/Archive → Delete**, hiểu luồng có thể lặp và tạo bản sao.
2. Phân biệt **truy cập nội bộ, chia sẻ service-to-service, external transfer, delegated access, public release và onward sharing**.
3. Tạo ma trận **purpose × recipient × field/row × action × channel × retention**.
4. Thiết kế **data contract, recipient registry, grants, policy decision và enforcement** theo nhãn, mục đích và quan hệ với đối tượng.
5. Chọn **projection, aggregation, masking/redaction, encryption, tokenization** để giảm dữ liệu chia sẻ.
6. Xử lý **API, event, file, collaboration, BI và đối tác** mà không phát tán bản gốc không cần.
7. Hiểu giới hạn của **TLS, DLP, revoke link, KMS decrypt, encryption at rest** khi bên nhận đã có plaintext.
8. Thiết kế **audit, retention, deletion propagation, incident response, test và kiểm soát backup/restore**.

## 2. Share không chỉ là gửi một tệp

Một hệ thống có thể chia sẻ dữ liệu bằng nhiều hình thức; mỗi hình thức tạo rủi ro khác nhau.

| Hình thức | Ví dụ | Có tạo bản sao hoặc quyền mới? | Điểm kiểm soát cần xem |
| --- | --- | --- | --- |
| **Read access nội bộ** | Support mở hồ sơ ticket qua UI. | Có thể chỉ tạo quyền đọc, nhưng browser/cache/log vẫn có thể giữ bản sao. | Object/field authorization, masking, session, audit. |
| **API response** | Service trả JSON chứa contact. | Response có thể được lưu bởi client, gateway, tracing. | Schema/DTO, purpose, caller, no-store khi cần, TLS. |
| **Event publication** | Publish order status cho consumer. | Message được copy tới broker, retry, DLQ, downstream. | Event contract tối thiểu, consumer ACL, retention/replay. |
| **Managed file export** | CSV giao hàng trong object storage. | File và versions, link, backup, download copy. | Row/field contract, recipient, TTL, object lifecycle. |
| **External transfer** | Đối tác nhận thông tin giao. | Quyền sử dụng và trách nhiệm vòng đời chuyển sang bên nhận. | Contract/điều kiện xử lý, endpoint identity, onward sharing. |
| **Workspace collaboration** | Chia sẻ tài liệu cho một nhóm. | ACL mới, sync tới máy, link ngoài tổ chức. | Nhãn, member/guest, inherited ACL, link type, expiry. |
| **Analytics/BI sharing** | Dashboard tổng hợp theo vùng. | Kết quả, dataset hoặc hình ảnh có thể bị tải. | Aggregation, nhóm nhỏ, query/export rights. |
| **Public release** | Công bố tài liệu đã redaction. | Bản phát hành có thể tồn tại lâu, khó thu hồi. | Approval, redaction thực, metadata/attachment review. |
| **Delegated operation** | Service gọi khách mà không tiết lộ phone cho agent. | Service dùng plaintext nhưng người yêu cầu chỉ nhận receipt. | Authorization theo nhiệm vụ, không trả raw field. |
| **Backup/migration transfer** | Sao chép encrypted dataset giữa môi trường. | Có bản copy và key/restore dependencies. | Môi trường, retention, key grants, migration scope. |

**Đọc trên màn hình cũng là một kiểu sử dụng/tiết lộ**, nhưng không phải lúc nào cũng có cùng rủi ro với tải xuống 100.000 bản ghi. Cần quản lý **action** riêng, không dùng một cờ **CAN_READ_DATA** cho mọi cách phát tán.

## 3. Share data nằm ở đâu trong Data lifecycle?

Vòng đời không luôn tuyến tính: hệ thống có thể **thu thập, chia sẻ cho đối tác, nhận lại trạng thái, lưu bản sao, xử lý tiếp, chia sẻ nội bộ và cuối cùng xóa**. Mỗi lần chia sẻ có thể tạo một nhánh vòng đời riêng.

~~~mermaid
flowchart LR
    A["Collect: field tối thiểu"] --> B[("Store: classified data")]
    B --> C["Use/Process: purpose-bound"]
    C --> D{"Share necessary?"}
    D -- "No" --> E["No transfer / local result"]
    D -- "Yes" --> F["Minimize + authorize + protect"]
    F --> G["Approved recipient/channel"]
    G --> H[("Recipient copy / access grant")]
    B --> I["Retain/Archive by schedule"]
    H --> J["Recipient use + own lifecycle"]
    I --> K["Delete source and managed copies"]
    J --> L["Expire access + downstream retention/delete"]
    L -. "Ack/reconciliation" .-> K
    C -. "derived results" .-> B
    G -. "response/status" .-> C
~~~

### Ba thay đổi khi đi qua Share

1. **Ranh giới tin cậy thay đổi:** dữ liệu rời vùng mà source owner trực tiếp điều khiển. Bên nhận có thể có policy, thiết bị và nhà thầu khác.
2. **Bề mặt dữ liệu tăng:** một JSON, file, preview, event, dashboard hoặc token ánh xạ trở thành asset mới. Retention của nguồn **không tự áp** sang bản mới.
3. **Khả năng thu hồi giảm:** khi recipient hợp lệ đã tải plaintext, thu hồi token/link chỉ ngăn **truy cập mới** ở kênh được kiểm soát; không xóa bản đã tải.

### Quy tắc thiết kế

Mỗi đường chia sẻ cần biết **data owner**, **purpose**, **approved fields/rows**, **recipient identity**, **channel**, **data copy owner**, **retention/delete obligations**, **audit evidence** và **cơ chế ngừng cấp quyền**. Nếu một đường không thể trả lời các câu hỏi này, không nên tự gắn nhãn “đã được quản trị”.

## 4. Phân biệt Purpose, recipient, channel và action

**Purpose** là lý do sử dụng dữ liệu; **recipient** là chủ thể nhận; **channel** là đường/kỹ thuật chuyển; **action** là loại hành động. Bốn chiều này **không thay thế nhau**.

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Purpose** | Chia sẻ để làm gì? | Giao đơn đang được phân công, thông báo lịch, đối soát có căn cứ. |
| **Recipient** | Ai/chức năng nào thực sự nhận dữ liệu? | Carrier A, notification provider B, nhân viên hỗ trợ ticket X. |
| **Channel** | Dữ liệu đi bằng cách nào? | API mTLS/TLS, secure portal, SFTP được quản trị, topic/event. |
| **Action** | Được làm gì? | Read masked, decrypt for operation, export one batch, print, public release. |
| **Scope** | Phần dữ liệu nào? | Chỉ appointment hôm nay của tenant A, 3 field, tối đa N rows. |
| **Time** | Khi nào được dùng/chia sẻ? | Khi assignment active; grant hết hạn sau workflow. |
| **Conditions** | Điều kiện nào bắt buộc? | Authorization, hợp đồng xử lý, verified recipient, DLP checks. |

### Một recipient không mặc nhiên được phép qua mọi kênh

Carrier A có thể được phê duyệt nhận dữ liệu qua **partner API** nhưng không có nghĩa mọi địa chỉ email mang domain của Carrier A đều được nhận bản CSV, hoặc carrier được quyền sao chép lên kho công khai. Recipient và channel phải được **kiểm tra cùng nhau**.

### Một mục đích không mở mọi trường

Với **assigned_delivery**, việc cần địa chỉ giao không suy ra cần lịch sử mua, hồ sơ thanh toán, ghi chú support hoặc tài khoản người dùng. **Purpose-to-field mapping** là cơ sở cho data contract và giới hạn dữ liệu trước egress.

## 5. Quyết định có nên chia sẻ: necessity test

Trước khi mở API, tạo file hoặc cấp quyền, hãy thực hiện **bài kiểm tra sự cần thiết**.

1. **Mục đích có rõ và hiện còn hợp lệ không?** Nếu purpose đã kết thúc, dừng share.
2. **Recipient có thật sự cần dữ liệu không?** Có thể thực hiện hành động hộ, trả boolean, aggregate hoặc reference không?
3. **Trường nào là Required/Conditional/Derived/Not Needed?** Không chia sẻ field “có thể dùng về sau”.
4. **Có cần độ chi tiết hiện tại không?** Tỉnh thay cho địa chỉ, khoảng tuổi thay cho ngày sinh, code thay cho raw identifier.
5. **Có cần toàn bộ số bản ghi không?** Chỉ records thuộc active assignment, case, khoảng thời gian hợp lệ.
6. **Có thể để dữ liệu ở nguồn không?** Recipient gọi API theo phạm vi thay vì tải toàn bộ dataset.
7. **Dữ liệu có còn quyền xử lý/retention không?** Không phục hồi file đã xóa để chia sẻ.
8. **Bên nhận có thể thực hiện purpose an toàn không?** Hợp đồng, IAM, audit, kênh, downstream copy controls.
9. **Khi kết thúc use case, việc gì phải chấm dứt?** Revoke access, ngừng event, xóa managed export và follow-up.

### Ma trận R/C/D/N minh họa

Ký hiệu: **R = Required**, **C = Conditional**, **D = Derived**, **N = Not Needed** cho một mục đích.

| Field | Khách xem trạng thái | Carrier giao hàng | Analytics theo tỉnh | Support xử lý ticket |
| --- | --- | --- | --- | --- |
| **order_ref** | R | R | N hoặc D theo cách tổng hợp | C |
| **status** | R | R | D | C |
| **recipient_phone** | N | C nếu cần liên hệ | N | C theo case |
| **delivery_address** | N | C/R tùy nghiệp vụ giao | N | C theo case |
| **province_code** | N | D/C | R | N |
| **purchase_history** | N | N | N nếu không thuộc purpose | N |
| **support_note** | N | N | N | C theo ticket và phân loại |
| **payment_secret** | N | N | N | N |

**R không có nghĩa người nhận tự được phép**: còn cần actor/recipient authorization, classification, điều kiện xử lý và phương thức bảo vệ. **C** yêu cầu một điều kiện **thực tế có thể kiểm tra**; **D** phải có quy trình dẫn xuất đúng mục đích và đánh giá rủi ro liên kết dữ liệu.

## 6. Classification và tác động của tập dữ liệu kết hợp

Các nhãn **Public, Internal, Confidential, Restricted** dưới đây là **ví dụ taxonomy**, không phải quy định bắt buộc chung. Tổ chức phải dùng nhãn và impact scale của mình.

| Nhãn minh họa | Ví dụ | Kiểm soát chia sẻ thường cần đánh giá |
| --- | --- | --- |
| **Public** | Nội dung đã được duyệt công bố. | Xác minh đúng phiên bản, integrity, không có hidden metadata/attachment. |
| **Internal** | Báo cáo vận hành không công khai. | Role, mục đích nội bộ, recipient/workspace được duyệt, hạn chế external. |
| **Confidential** | Phone, địa chỉ, hợp đồng hoặc hồ sơ khách. | Field/row minimization, chính sách recipient, encryption và audit, retention cho bản sao. |
| **Restricted** | Secret, khóa riêng, thông tin xác thực hoặc dữ liệu có tác động đặc biệt cao theo policy. | Tránh chia sẻ nếu không cần; dùng service/kênh chuyên dụng, hạn chế decrypt/export, review tăng cường. |
| **Unknown/unlabeled** | File mới chưa kiểm kê hoặc detector chưa scan được. | Không mặc định Public; giữ bảo vệ tạm và yêu cầu phân loại/owner review. |

**Nhãn có thể nâng khi kết hợp:** một dataset chứa location + time + pseudonymous customer ID có thể tiết lộ hành vi cá nhân dù từng trường riêng lẻ trông ít nhạy cảm. Khi chia sẻ **hàng nghìn record**, quy mô và khả năng liên kết có thể làm tăng rủi ro hơn một record.

### Không tự hạ nhãn chỉ vì đã mã hóa

Ciphertext vẫn có thể giải mã bằng key; người nhận có thể có khóa hoặc access đến service decrypt. **Encrypted export không tự thành Public**; phải quản trị key, recipient, mục đích và các bản copy. Tương tự, **hash trực tiếp** một phone ít entropy không tự bảo đảm ẩn danh.

### Chia sẻ tài liệu đã redaction

Một tài liệu phát hành cần **loại thật** dữ liệu không được công bố khỏi text, OCR layer, metadata, annotation và attachments. Vẽ hình chữ nhật đen lên PDF rồi gửi bản gốc có text ẩn là **presentation masking**, không phải redaction an toàn.

## 7. Những chủ thể và vai trò tham gia quyết định Share

| Vai trò | Trách nhiệm | Không tự có quyền |
| --- | --- | --- |
| **Data/business owner** | Xác định purpose, necessity, classification, recipient và chất lượng dữ liệu. | Tự bỏ qua security/hard policy. |
| **Application owner** | Thực thi object/field authorization, projection và API schema. | Tự thay điều kiện xử lý đã được phê duyệt. |
| **Recipient/partner owner** | Xác minh recipient, contract, account và downstream data use. | Cấp grant đối tác cho mọi asset. |
| **Security/DLP owner** | Đánh giá egress controls, encryption, bypass và monitoring. | Biến cảnh báo đã xảy ra thành approval hồi tố. |
| **Privacy/legal reviewer khi cần** | Xác minh điều kiện xử lý, trách nhiệm và hạn chế chia sẻ theo trường hợp. | Quyền mặc nhiên xem plaintext hoặc export mọi hồ sơ. |
| **KMS/secret operator** | Quản lý key lifecycle, key IAM và rotation. | Quyền business đọc mọi customer data. |
| **Recipient processor/consumer** | Chỉ dùng đúng mục đích và scope, bảo vệ, xóa theo yêu cầu áp dụng. | Tự chia sẻ tiếp hoặc giữ vô thời hạn. |
| **Audit/control owner** | Kiểm chứng approval, transfer, expiry, incident và deletion evidence. | Lưu bản raw dataset vào log vô thời hạn. |

**Separation of duties** quan trọng với external/high-impact sharing: người đề nghị không nên tự duyệt ngoại lệ rủi ro cao, và admin vận hành không tự cấp quyền chia sẻ mọi tenant chỉ vì có IAM admin. Không phải mọi API call cần hai reviewer; mức thẩm định phải **theo rủi ro và workflow**.

## 8. Lập Data sharing inventory và data flow map

Một **sharing inventory** là tập bản ghi có cấu trúc về luồng chia sẻ đã được duyệt và đang vận hành; nên cập nhật khi có **recipient mới, field mới, tích hợp mới hoặc thay đổi mục đích**.

### Các trường metadata tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| **sharing_flow_ref** | ID luồng, liên kết inventory/policy/data contract. |
| **source_asset_ref / owner** | Nguồn và trách nhiệm của dữ liệu. |
| **purpose_ref / processing_conditions** | Mục đích và điều kiện xử lý hiện hành. |
| **classifications / field_categories** | Nhãn/tập dữ liệu, including derived/free-text. |
| **row_scope / subjects / tenant** | Đối tượng được chia sẻ và điều kiện lọc. |
| **recipient_ref / relationship** | Ai nhận và vai trò theo hợp đồng/nghiệp vụ. |
| **channel / endpoints** | API, portal, topic, export path, geographic boundary khi áp dụng. |
| **protection_controls** | TLS, tokenization, masking, row auth, DLP, audit. |
| **retention_and_deletion_ref** | Lịch của bản chia sẻ và downstream responsibilities. |
| **grant_or_contract_version** | Version/expiry/review triggers. |
| **evidence_ref / incident_owner** | Cách đối soát và xử lý sai phạm. |

### Data map minh họa

~~~mermaid
flowchart TD
    U["Customer / verified actor"] --> A["Order API"]
    A --> P["Purpose and row/field policy"]
    P --> DB[("Classified order database")]
    DB --> PROJ["Minimal recipient projection"]
    PROJ --> DLP["DLP + egress contract gate"]
    DLP --> API["Partner API via TLS"]
    DLP --> F[("Managed encrypted export")]
    DLP --> EV["Minimal event payload"]
    API --> R["Approved carrier"]
    F --> R
    EV --> C["Approved consumer"]
    DB -. "Backup" .-> B[("Encrypted backup")]
    F -. "Version / archive" .-> O[("Object versions")]
    R --> X["Recipient retention and deletion"]
    C --> X
    O --> X
    P -. "Decision metadata only" .-> AUD[("Minimal audit")]
    DLP -. "Transfer metadata only" .-> AUD
~~~

Đây là **kiến trúc tham khảo**, không khẳng định backup hoặc event tự tuân retention nguồn. Data map phải bao quát **proxy, cache, search, queue/DLQ, export versions, partner backup, test và telemetry** khi những thành phần đó có thể lưu dữ liệu liên quan.

## 9. Ranh giới tin cậy và nguồn thẩm quyền

Một luồng Share băng qua nhiều **trust boundaries**: browser → API, service → DB, service → broker, service → partner, partner → subcontractor. Tại mỗi ranh giới, cần biết:

- **Ai xác thực ai?** Actor/session, workload identity, service credentials, recipient certificate/account.
- **Ai cấp phép cái gì?** Object/tenant/field/action/purpose, key decrypt, recipient contract.
- **Payload thật được chọn ra sao?** Server-side SQL/DTO projection, không lấy full entity rồi che ở UI.
- **Nơi nào có plaintext?** App memory, partner response, log/trace, browser/cache, file/export.
- **Đường quay lại và deletion?** Recipient acknowledgments, time windows, revoke, backup restore.

### Một caller không thể tự tuyên bố quyền

Client có thể gửi **requested_record_ref, requested_action, recipient_ref** như một yêu cầu. Server phải resolve **verified tenant, record owner, assignment, purpose, field contract và key scope** từ các nguồn tin cậy. Không dùng JSON **approved=true**, **tenant=another_company**, **role=admin** do caller tự tạo để mở egress.

### Backend service token không phải quyền của mọi người dùng

Một service-to-service token chứng minh **workload identity** và một số scope, không nhất thiết chứng minh nhân viên cuối được quyền đọc record cụ thể. Khi service thay mặt người dùng, cần **trusted actor delegation/authorization**; không cho backend có quyền cao trở thành **confused deputy** gửi dữ liệu cho caller ít quyền.

## 10. Risk assessment trước khi cấp sharing grant

Không nên chỉ kiểm tra **số lượng field**. Sharing risk còn phụ thuộc khả năng liên kết, người nhận, khả năng thu hồi, kênh và thời gian.

| Chiều rủi ro | Câu hỏi | Ví dụ biến thể |
| --- | --- | --- |
| **Sensitivity** | Nhãn field/asset và tác động lộ thông tin? | Public release khác Restricted secret. |
| **Volume/aggregation** | Bao nhiêu người/record, có lặp theo thời gian không? | Một shipment khác 50.000 hồ sơ. |
| **Linkability** | Kết hợp ID, time, location có tái nhận diện không? | Province summary khác lịch giao chi tiết theo từng ID. |
| **Recipient trust** | Định danh, trách nhiệm, downstream, subcontractor? | Partner registered khác anonymous public link. |
| **Purpose necessity** | Người nhận có cần raw hay chỉ aggregate/reference? | Analytics không cần phone để đếm theo tỉnh. |
| **Channel** | TLS, managed object, email, USB, printing? | API per-row khác CSV gửi email cá nhân. |
| **Reversibility** | Có thể revoke quyền? Có bản sao offline? | Short-lived link khác full downloaded file. |
| **Lifecycle** | Retention/deletion, backup, legal hold, restore? | File tạm tồn tại mãi do backup versioning. |
| **Identity/access** | Kênh có xác thực recipient và kiểm tra row/tenant? | Domain allowlist không xác thực một người nhận. |
| **Observability** | Có bằng chứng fields/rows đã gửi, outcome và owner? | HTTP 200 không chứng minh deletion downstream. |

### Quyết định risk-based không vượt hard prohibition

Một risk score có thể giúp chọn **policy-based approval** hay **human review**, nhưng **không thể hợp thức hóa** recipient không được phép, dữ liệu đã xóa, field ngoài purpose hoặc yêu cầu chia sẻ secret trái policy. Những điều kiện cấm phải được xử lý riêng trước khi tính toán cân bằng tiện ích/rủi ro.

## 11. Recipient registry: xác minh đúng bên nhận

**Recipient registry** là nguồn quản trị danh tính và điều kiện được nhận dữ liệu của các đối tác, workload, nhóm người hoặc workspace. Nó giúp tránh việc một requester **tự nhập URL/email rồi yêu cầu hệ thống tin người nhận**.

### Thuộc tính có thể quản lý

| Thuộc tính | Mục tiêu |
| --- | --- |
| **recipient_ref** | Mã nội bộ ổn định, không chỉ domain email. |
| **legal_or_business_entity_ref** | Bên chịu trách nhiệm theo hợp đồng/tác vụ; các quan hệ phụ thuộc khi cần. |
| **identity_binding** | API client identity, account, chứng chỉ, managed tenant, authenticated user. |
| **allowed_purposes** | Các purpose mà bên nhận được phép tham gia. |
| **allowed_asset_categories** | Nhóm dữ liệu/labels được phép theo contract. |
| **allowed_actions/channels** | Read, managed portal, API, file; không mặc định print/export onward. |
| **onward_transfer_controls** | Điều kiện chia sẻ tiếp, subcontractor hoặc bên nhận tiếp theo. |
| **retention/deletion_commitment** | Giữ bao lâu, phương thức xóa và khả năng xác nhận khi được yêu cầu. |
| **effective/expiry/review** | Trạng thái đối tác, ngày review và ngừng hoạt động. |
| **incident_contact** | Bên chịu trách nhiệm nhận yêu cầu containment/điều tra. |

### Đừng coi domain là identity

Một domain email có thể có hàng trăm tài khoản, aliases và tự động forward. **Cho phép *@partner.example** không tương đương **chỉ cấp quyền cho người xử lý shipment X**. Với partner API, cần xác minh **client identity, token audience/scope, certificate/endpoint** phù hợp. Với portal, kiểm tra **account và object ACL**, không chỉ URL có token.

### Cập nhật recipient đồng thời với giao quyền

Khi partner không còn hợp đồng hoặc carrier bị gỡ assignment, cần **dừng future transfers**, thu hồi token/link, cập nhật IAM/recipient registry và rà queued jobs. Đừng để “đối tác đã từng được duyệt” thành quyền vô thời hạn.

## 12. Điều kiện xử lý và trách nhiệm bên nhận

Trong thực tế, chia sẻ dữ liệu có thể liên quan đến **quy định pháp lý, hợp đồng, mục đích xử lý, quyền của chủ thể dữ liệu và các cam kết an toàn**. Bài này **không mặc định một cơ sở pháp lý áp dụng cho tất cả quốc gia hoặc mọi quan hệ**, mà đưa ra câu hỏi thiết kế cần xác minh với nhóm có thẩm quyền.

### Checklist governance trước external sharing

1. **Purpose/processing condition:** hoạt động chia sẻ có nằm trong mục đích và điều kiện đã được xác lập không?
2. **Vai trò các bên:** bên nhận là đơn vị xử lý theo chỉ dẫn, một đơn vị có mục đích độc lập, nhà cung cấp hạ tầng hay công chúng? Trách nhiệm có khác nhau không?
3. **Chỉ dẫn/contract:** có hạn chế field/row, use, onward sharing, sub-processors, security và retention rõ không?
4. **Thông báo/quyền:** có yêu cầu cung cấp thông tin, đáp ứng quyền hoặc cơ chế rút lại/lựa chọn theo trường hợp không?
5. **Geographic boundary:** dữ liệu hoặc bản sao được xử lý ở đâu; có điều kiện xuyên biên giới/region khi áp dụng không?
6. **Security incident:** kênh liên hệ, thời hạn xử lý, bằng chứng và trách nhiệm thông báo có được xác định không?
7. **Deletion/return:** khi mục đích/hợp đồng kết thúc, bên nhận phải xóa, trả lại hoặc lưu theo nghĩa vụ độc lập nào? Làm sao chứng minh trong khả năng cho phép?
8. **Subcontractor/onward transfer:** bên nhận có được chuyển dữ liệu tiếp không; điều kiện nào phải được áp dụng cho chuỗi bên nhận?

### Không tự tạo điều kiện xử lý bằng UI checkbox

Một user click “Tôi đồng ý chia sẻ” không tự thay thế mọi điều kiện cần thiết trong mọi ngữ cảnh; phải hiểu **người nào đưa ra lựa chọn, dữ liệu nào, purpose nào, khi nào, có quyền rút lại và các mục đích độc lập nào khác**. Tránh hardcode “consent = true là mọi field được share”.

### Hạn giữ dữ liệu có thể khác ở các bên

Source có thể giữ bản ghi đơn hàng theo một schedule, còn đối tác giữ bản giao nhận cho một thời hạn khác có căn cứ. **Chính sách chia sẻ phải ghi rõ trách nhiệm**, không tự suy rằng TTL của link được xem là retention của recipient.

## 13. Quyền đọc, quyền giải mã và quyền chia sẻ là ba quyết định

Một người dùng có thể đọc **masked phone** trong UI, một service có thể gọi KMS decrypt để liên hệ khách, và một đối tác có thể được nhận **phone của các đơn được phân công**. Đây là **ba nhóm quyền khác nhau**.

| Quyền | Hành động | Điều không tự được cho phép |
| --- | --- | --- |
| **VIEW_MASKED** | Xem giá trị giảm độ chi tiết. | Full value hoặc export. |
| **VIEW_FULL / APPROVED_REVEAL** | Xem giá trị đầy đủ của field được phép. | Bulk download/partner share. |
| **DECRYPT_FOR_OPERATION** | Service dùng plaintext để thực hiện một tác vụ. | Trả plaintext cho actor cuối. |
| **EXPORT_SCOPED** | Tạo bản tải/managed file với row/field contract. | Public link hoặc sharing tiếp. |
| **SHARE_WITH_RECIPIENT** | Chuyển tới một recipient/kênh/purpose đã duyệt. | Chia cho bất kỳ người có cùng domain. |
| **ONWARD_SHARE** | Recipient chuyển tiếp theo điều kiện riêng. | Tự có quyền do đã nhận lần đầu. |
| **PUBLIC_RELEASE** | Công bố bản đã duyệt tới phạm vi công khai. | Dùng bản chưa kiểm tra redaction và metadata. |
| **MANAGE_KEYS / MANAGE_GRANTS** | Quản trị khóa hoặc quyền. | Mặc nhiên xem hồ sơ nghiệp vụ. |

### PEP trước và sau khi xử lý plaintext

Nên có **Policy Enforcement Point** ở đầu vào truy cập dữ liệu, lúc **decrypt**, và trước **egress/chuyển recipient** khi cần. **KMS allow** không cho phép một caller tự động xem mọi record; **source SELECT permission** cũng không cho quyền public export.

### Quyền theo actor và workload

Một job vận hành theo service identity có thể được phép gọi partner API, nhưng nó phải bị ràng buộc vào **purpose, asset, tenant và manifest** đã xác minh. Nếu job được kích hoạt thay mặt nhân viên, có thể phải lưu **trusted initiating actor/delegation context**, không tin HTTP header do người dùng tự gửi.

## 14. Authorization matrix: RBAC, ABAC, ReBAC và purpose

Một policy tốt ghép **role, attributes, relationships và current purpose**, thay vì chỉ nhìn một nhãn dữ liệu.

| Phương pháp | Ví dụ | Điểm yếu khi dùng đơn lẻ |
| --- | --- | --- |
| **RBAC** | Role CARRIER_SERVICE được phép gọi delivery API. | Không biết shipment nào đang được phân công. |
| **ABAC** | Tenant của caller và record trùng nhau, nhãn/đích hợp lệ. | Chưa chứng minh quan hệ với từng shipment. |
| **ReBAC** | Carrier A có active assignment đối với shipment X. | Chưa xác định field/recipient/channel/expiry. |
| **Purpose restriction** | Chỉ để giao đơn hoặc báo cáo đã duyệt. | Nếu purpose do caller tự khai thì dễ giả. |
| **Recipient contract** | Carrier chỉ nhận delivery fields. | Không tự xác nhận row assignment hiện tại. |
| **DLP policy** | Chặn upload raw contact ra public domain. | Không thay object authorization trong API. |

### Một quyết định tổng hợp

~~~text
ALLOW_SHARE only if:
    verified_actor_or_workload
    AND current_tenant_and_object_authorization
    AND active_business_relationship_or_assignment
    AND field_set_subset_of_approved_purpose_contract
    AND current_processing_conditions_allow_sharing
    AND verified_recipient_and_approved_channel
    AND classification_and_risk_controls_satisfied
    AND current_grant_or_workflow_authority
    AND object_and_policy_versions_still_compatible
    AND retention_and_deletion_state_allow_use
    AND no_non_overridable_prohibition
ELSE:
    DENY_OR_HOLD_WITHOUT_EGRESS
~~~

**Deny hoặc hold** có nghĩa không trả dữ liệu nhạy cảm cho recipient trong khi chưa đủ bằng chứng, không phải gửi trước rồi chờ reviewer trả lời.

### Chống IDOR/BOLA và cross-tenant

Khi một API nhận **shipment_ref**, phải kiểm tra chính record này thuộc đúng tenant và được phân công, không chỉ rằng service token có role DELIVERY. **ID có vẻ không đoán được không phải authorization**; query thiếu tenant/assignment vẫn có thể đọc dữ liệu của người khác.

## 15. Control plane và data plane: kiến trúc chia sẻ được kiểm soát

Nên tách **control plane** (policy, approval, grant, registry, audit) khỏi **data plane** (query, transform, encrypt, transfer). Điều này giúp reviewer thẩm định scope mà không nhất thiết xem raw data, và cho phép gateway kiểm tra trước khi phát dữ liệu.

~~~mermaid
flowchart TD
    REQ["Verified requester / business job"] --> PDP["Policy Decision Point"]
    REG["Purpose, classification, recipient registry"] --> PDP
    OWN["Current assignment / record policy"] --> PDP
    PDP --> AP{"Approval required by risk?"}
    AP -- "Yes" --> REV["Independent reviewer"]
    AP -- "No" --> GR["Issue bounded grant"]
    REV --> GR
    GR --> PEP["Share Policy Enforcement Point"]
    REQ --> PEP
    PEP --> CK{"Revalidate current authorization?"}
    CK -- "No" --> DENY["Deny / hold"]
    CK -- "Yes" --> DATA["Read minimal row/field projection"]
    DB[("Classified data store")] --> DATA
    DATA --> PROTECT["Mask/aggregate/encrypt as appropriate"]
    PROTECT --> DLP["DLP / recipient contract checks"]
    DLP --> GATE["Managed channel transfer"]
    GATE --> REC["Verified recipient"]
    PEP -. "Decision metadata" .-> AUD[("Minimal audit")]
    GATE -. "Outcome, no payload" .-> AUD
    REC --> COPY["Recipient copy lifecycle"]
    COPY --> DEL["Retention, deletion, follow-up"]
~~~

### Vì sao chỉ có approval chưa đủ?

Một approval được cấp lúc **shipment X thuộc Carrier A** có thể đã stale khi worker chạy. PEP cần **kiểm tra lại current assignment và content version**, dù grant chưa hết hạn. Nếu reviewer duyệt một CSV 100 dòng rồi người dùng sửa thành 150 dòng, **grant cũ không cho phép file mới**.

### Không tạo “sharing oracle”

Một endpoint nhận **arbitrary object_ref, tenant, recipient_url, approved=true**, rồi dùng service account có quyền cao để tải và gửi dữ liệu sẽ trở thành **confused deputy**. Backend phải resolve scope từ **trusted asset/recipient registry**, không để caller tự mở rộng quyền.

## 16. Vòng đời request và sharing grant

Không nên lưu **is_shared=true** ở customer row rồi coi đó là quyền dùng mãi mãi. Một grant nên có **định danh, actor/workload, asset/version, field/row scope, recipient, action, purpose, TTL, usage limit, trạng thái**.

~~~mermaid
stateDiagram-v2
    [*] --> NOT_REQUESTED
    NOT_REQUESTED --> REQUESTED: scoped_share_need
    REQUESTED --> REJECTED: invalid_or_unapproved
    REQUESTED --> PENDING_REVIEW: elevated_risk
    REQUESTED --> APPROVED: policy_approval
    PENDING_REVIEW --> APPROVED: independent_approval
    PENDING_REVIEW --> REJECTED: review_denied_or_timed_out
    APPROVED --> ACTIVE: grant_issued_with_scope
    ACTIVE --> CLAIMED: authorized_use_claimed
    CLAIMED --> COMPLETED: transfer_verified
    CLAIMED --> RECONCILE: outcome_unknown_or_partial
    RECONCILE --> COMPLETED: outcome_confirmed
    RECONCILE --> REVOKED: invalid_or_unrecoverable
    ACTIVE --> EXPIRED: ttl_or_usage_limit
    ACTIVE --> REVOKED: purpose_or_assignment_changed
    ACTIVE --> SUSPENDED: incident_signal
    SUSPENDED --> REVOKED: containment_decision
    COMPLETED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

**Mô hình này là logic**, không khẳng định mọi hệ thống cần mọi trạng thái hoặc có transaction phân tán. Một grant **COMPLETED** chỉ có nghĩa transfer đạt trạng thái được định nghĩa/đối soát, **không chứng minh recipient đã dùng đúng mục đích hoặc xóa bản sao khi hết hạn**.

### Thuộc tính grant nên có

~~~text
grant_ref            unique, opaque, server-generated
actor_ref/workload   verified, not caller-declared
tenant_ref           resolved from trusted object ownership
asset_ref/version    immutable approved source/manifest
field_contract_ref   allowlist of fields/row selection
purpose_ref          current approved business purpose
recipient_ref        identity from registry
channel/action       exact approved transfer path
effective/expiry     server-controlled timestamps
max_uses/volume      bounded and atomically enforced
policy_version       approval and current rules reconciled
status               ACTIVE/CLAIMED/EXPIRED/REVOKED/etc.
correlation_ref      link decision, transfer and audit
~~~

### JIT và step-up

Với dữ liệu nhạy cảm hoặc external transfer hiếm gặp, có thể cấp **just-in-time grant** và yêu cầu **fresh step-up authentication**. Không tự đặt một thời hạn chung cho tất cả; thời lượng phải tương xứng tác vụ, rủi ro và khả năng sử dụng. Grant ngắn nhưng cho mọi asset trong 10 phút vẫn có blast radius lớn hơn grant đúng một object.

## 17. Phê duyệt, break-glass và ngoại lệ có căn cứ

**Policy-based approval** có thể phù hợp cho flow định kỳ đã được data owner, security và recipient owner thẩm định. **Human approval** có thể cần cho recipient mới, dữ liệu tác động cao, volume lớn hoặc tình huống nằm ngoài data contract. Ngoại lệ khẩn cấp cần một **emergency workflow được thiết kế trước**, không phải tự bỏ policy vì “urgent”.

| Trường hợp | Hướng xử lý |
| --- | --- |
| Status API trả 3 field đúng permission. | Standard authorization, không nhất thiết human approval từng request. |
| Carrier đang được phân công cần địa chỉ giao. | Conditional flow theo assignment/contract, audit và thời hạn. |
| Export Confidential data cho đối tác mới. | Thẩm định owner, recipient, purpose, data minimization và approval. |
| Bulk export nhiều tenant hoặc Restricted assets. | Risk review tăng cường; có thể deny hoặc yêu cầu đa phê duyệt. |
| Cần chuyển dữ liệu trong sự cố nghiêm trọng. | Break-glass bounded, monitoring/hậu kiểm, hard prohibitions vẫn áp dụng. |
| Dữ liệu đã được xóa hợp lệ. | Không khôi phục để hoàn thành một sharing grant cũ. |

### Separation of duties

Với high-risk sharing, requester không tự duyệt; policy admin có quyền thay cấu hình không mặc nhiên được **tự phê duyệt một export lớn rồi thực hiện**. Approver thường chỉ cần **metadata, nhãn, row/field count, recipient, purpose, preview đã mask**; không cần raw dataset gửi kèm email duyệt.

### Ngoại lệ không trở thành mặc định

Nếu một team xin cùng exception hằng ngày, cần xem lại **integration, data contract hoặc detector** thay vì gia hạn grant lặp vô hạn. Nếu kênh DLP không thể enforce đúng scope, có thể cần **managed egress service** thực thi policy ở row/field level.

## 18. Data sharing contract: schema, field, mục đích, lifecycle

**Data contract** nên quy định **field nào, kiểu/semantics gì, sử dụng vì purpose nào, phiên bản schema, người nhận/kênh, quyền, retention và cách thay đổi**. Đây là một hợp đồng kỹ thuật bổ sung cho governance/contract pháp lý khi áp dụng.

### YAML governance/technical contract minh họa

~~~yaml
# Ví dụ policy metadata, KHÔNG phải cấu hình Spring/KMS/DLP chạy trực tiếp.
contract_ref: approved_carrier_delivery_share
contract_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  source: order_data_owner
  recipient: carrier_integration_owner
  security: data_protection_security
purpose_ref: assigned_last_mile_delivery
source_asset_ref: orders_and_delivery_contacts
recipient_ref: carrier_A_verified
environment: production
channel:
  type: managed_partner_api
  require_tls: true
  verify_recipient_identity: true
  prohibit_unverified_redirects: true
scope:
  tenant: from_trusted_assignment_registry
  rows: actively_assigned_shipments_only
  time_window: current_delivery_window
  fields:
    - name: shipment_ref
      need: required
      classification: Internal
    - name: recipient_phone
      need: conditional
      condition: contact_method_approved_and_needed
      classification: Confidential
    - name: delivery_address
      need: conditional
      condition: full_address_required_for_delivery
      classification: Confidential
    - name: status
      need: required
      classification: Internal
  explicitly_excluded:
    - purchase_history
    - payment_reference
    - support_note
    - integration_secret
permissions:
  require_current_tenant_and_object_auth: true
  require_active_carrier_assignment: true
  require_current_purpose: true
  forbid_bulk_plaintext_export_without_separate_grant: true
  forbid_unapproved_onward_transfer: true
protection:
  minimize_before_encrypt: true
  managed_transport: true
  dlp_policy_ref: approved_partner_egress_policy
  prohibit_raw_payload_logs: true
  sensitive_field_decrypt_permission: separate_and_scoped
lifecycle:
  source_retention_ref: order_delivery_retention_schedule
  recipient_retention_ref: partner_delivery_copy_schedule
  link_expiry_ref: approved_grant_policy
  deletion_and_reconciliation_required: true
  backup_restore_considered: true
audit:
  record_actor_workload_recipient_outcome: true
  omit_raw_customer_payload: true
  evidence_retention_ref: approved_transfer_audit_schedule
review_triggers:
  - recipient_identity_changed
  - data_field_or_label_changed
  - new_business_purpose
  - tenant_or_assignment_model_changed
  - contract_or_retention_changed
  - new_event_or_export_destination
  - incident_or_anomalous_access
~~~

**Không coi YAML như enforcement.** Các trường cần được áp dụng trong **query/serializer, policy engine, recipient gateway, DLP, KMS, object ACL, audit và deletion process**. Field **recipient_phone** marked conditional phải được bỏ hoàn toàn khi điều kiện không thỏa; không gửi null giả hay field raw bị che bằng CSS.

### Thay đổi contract

Thêm trường mới phải qua **schema review, purpose justification, nhãn, approval và consumer impact**. Không để serializer tự động xuất mọi property mới của entity vì “backward compatible”. Bản ghi schema v4 không tự được chia sẻ bởi grant đã duyệt cho v3.

## 19. API sharing: trả DTO tối thiểu và kiểm tra từng object

**API** là kênh chia sẻ phổ biến vì phản hồi có thể dễ gắn authorization theo request. Tuy nhiên, API cũng dễ trở thành nguồn **IDOR, over-fetching, mass export, log response body và cache sai tenant**.

### Anti-pattern: raw full entity

~~~json
{
  "shipment_ref": "SHIP-DEMO-042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "purchase_history": ["item-demo"],
  "support_note": "no-reason-for-sharing",
  "integration_secret": "DO_NOT_SEND"
}
~~~

Ngay cả khi TLS bảo vệ đường truyền, **người nhận vẫn có mọi field** và có thể lưu lại. Cấm bí mật ở payload dù cho ví dụ minh họa; các chuỗi trên là **giá trị giả**.

### DTO mục đích cụ thể

~~~json
{
  "contract_version": "delivery-status:v2",
  "shipment_ref": "SHIP-DEMO-042",
  "status": "IN_TRANSIT",
  "status_updated_at": "2026-11-30T08:00:00Z"
}
~~~

Với **partner delivery action** cần liên hệ, API khác có thể trả **contact field theo điều kiện** hoặc thực hiện hành động nội bộ. Không nhúng một field nhạy cảm vào mọi status response chỉ vì đôi lúc một consumer cần.

### API controls cần thiết

1. **Authenticate both workload and initiating actor/delegation** nếu có.
2. **Authorize per object/tenant/field/action/purpose**, không chỉ API role.
3. **Query projection** đúng trường từ DB; không load full entity rồi @JsonIgnore ở cuối.
4. **Server-side recipient and contract mapping**, không cho caller chọn arbitrary URL/keyRef.
5. **Avoid sensitive data in URL/query params**, vì access log, analytics và browser history.
6. **Rate/volume limits** chống trích xuất hàng loạt qua nhiều request nhỏ.
7. **Use transport protection and endpoint identity validation**; TLS không bảo vệ plaintext sau khi đã tới recipient.
8. **Cache-control** phù hợp khi phản hồi chứa dữ liệu nhạy cảm; kiểm tra CDN/proxy/browser.
9. **Log metadata, not raw response**, kiểm thử với fixture chứa marker giả.
10. **Idempotency and retries** cho action có egress side effect; không chuyển trùng do timeout.

## 20. Event sharing: publication là hành động phân phối nhiều bản sao

Một event thường được nhiều consumer nhận; mỗi consumer có thể có **topic ACL, retry queue, DLQ, compacted topic, analytics sink, snapshot và replay**. Vì vậy phải **thiết kế event contract theo mức cần thiết thấp nhất** và kiểm soát consumer thật.

### Event quá rộng

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "internal_note": "Khong can cho consumer"
}
~~~

**Lỗi:** notification và analytics có thể đọc full contact dù chỉ cần status. Event broker mã hóa ổ đĩa không thay **consumer-level data authorization**.

### Event tối thiểu theo purpose

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-042",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T08:00:00Z",
  "correlation_ref": "order-flow-demo-042"
}
~~~

### Khi consumer thật sự cần contact

Nên dùng **separate event contract được duyệt**, hoặc event chỉ chứa **reference** để một service có quyền truy vấn contact hiện hành. Chỉ cho consumer/decrypt service được duyệt nhận raw value khi cần. Event ref cũng có thể liên kết dữ liệu cá nhân; cần hạn quyền và retention.

### Replay sau khi quyền hoặc dữ liệu đã đổi

Một message được tạo khi Carrier A còn assignment nhưng replay sau khi chuyển sang Carrier B **không tự được phép gửi contact cho A**. Tránh lưu plaintext trong message chờ; khi worker thực thi lại, phải **reauthorize current recipient/purpose/asset version** hoặc dùng thiết kế event có ngữ nghĩa retention rõ và điều kiện hợp lệ được thẩm định.

### Không ngầm coi topic ACL là đủ

Quyền đọc một topic không nhất thiết xác minh **field/record/tenant** trong từng message. Với event nhiều tenant, cần thiết kế **topic isolation, consumer identity, partitioning, payload minimization hoặc field projection** tùy threat model. Log producer/consumer không nên in toàn bộ event body.

## 21. File export và managed portal: kiểm soát bản sao rõ ràng

**File export** thường tạo một đối tượng dữ liệu mới tách khỏi database: CSV, XLSX, PDF, archive, object storage hoặc file chuyển qua cổng đối tác. Để chia sẻ an toàn, cần biết **file chứa gì, thuộc ai, có bao nhiêu bản, ai có link/khóa, có thể truy cập bao lâu và phải xóa thế nào**.

### Pipeline xuất file theo mục đích

~~~mermaid
flowchart TD
    A["Approved sharing request"] --> B["Current tenant/row/field permission"]
    B --> C["Trusted database projection"]
    C --> D["Validate count, classification, content"]
    D --> E["Transform: omit/mask/redact if needed"]
    E --> F["Encrypt/store managed object"]
    F --> G["DLP and recipient-scoped grant"]
    G --> H["Verified partner access/download"]
    H --> I["Audit receipt and copy accountability"]
    F --> V[("Object versions / backup")]
    H --> R[("Recipient copy")]
    I --> J["Expire access + retention/delete jobs"]
    V --> J
    R -. "Contract/ack if available" .-> J
~~~

### Các kiểm soát quan trọng

| Thành phần | Yêu cầu |
| --- | --- |
| **Manifest** | Snapshot được duyệt của row/field set, tenant, classification, version và count. |
| **Output schema** | Field allowlist, không xuất thêm cột ẩn, internal note, token hay metadata không cần. |
| **File format** | Kiểm tra hidden sheets, comments, formulas, external links và attachments nếu có. |
| **Storage** | Mã hóa, IAM, không public bucket/prefix, object naming không chứa PII. |
| **Recipient grant** | Account/recipient cụ thể, purpose, expiry, action và quantity limits. |
| **Download** | Access log tối thiểu, link/session binding nếu hệ thống hỗ trợ, không chấp nhận redirect tùy ý. |
| **Versions** | Quản lý version trước/sau chỉnh sửa, xóa bản cũ theo lịch. |
| **Cleanup** | Xóa file tạm, job output, cache và indexes theo deletion rule; backup có lifecycle. |

### Pre-signed URL: hỗ trợ phân phối, không tự cấp quyền

Một **pre-signed URL** có thể trao quyền tạm thời để truy cập object, nhưng người có URL có thể chuyển nó cho người khác trong thời gian hiệu lực tùy thiết kế. Hạn link **không ngăn recipient đã tải và giữ bản sao**, và không thay **xác minh recipient, field minimization hoặc chính sách onward sharing**.

### CSV/Spreadsheet còn có rủi ro ngoài PII

Khi xuất CSV nhận dữ liệu free-text, một giá trị bắt đầu bằng dấu đặc biệt có thể bị phần mềm bảng tính diễn giải như **formula**. Cần xem xét **CSV/formula injection** và cách serialize/canonicalize theo môi trường tiêu thụ, đồng thời đảm bảo escaping không phá dữ liệu nghiệp vụ. Không coi “file chỉ là văn bản” nên an toàn. Những field nhạy cảm còn có thể nằm trong **hidden columns, sheet comments, metadata, pivot caches** của một file spreadsheet.

## 22. Analytics, BI và công bố công khai

Đối với **analytics**, dữ liệu gốc ở mức từng người thường không cần được đưa sang dashboard hay gửi đối tác. Một kế hoạch tốt là tạo **phép tổng hợp tại nguồn** hoặc dưới một vùng xử lý có quyền, chỉ chia sẻ output cần thiết.

### Ví dụ report đúng mức

~~~sql
-- Ví dụ SQL minh họa, chỉ đọc dữ liệu thuộc phạm vi được duyệt.
SELECT
    province_code,
    DATE_TRUNC('month', delivered_at) AS delivery_month,
    COUNT(*) AS delivered_count
FROM authorized_deliveries
WHERE tenant_ref = :authorized_tenant
  AND delivered_at >= :period_start
  AND delivered_at < :period_end
GROUP BY
    province_code,
    DATE_TRUNC('month', delivered_at);
~~~

Query trên tạo **số lượng theo tỉnh/tháng** thay vì trả raw address/phone. Tuy nhiên, nhóm có số lượng rất nhỏ hoặc kết hợp nhiều bộ lọc có thể làm lộ thông tin; cần **small-cell/small-group checks, query budget, suppression hoặc coarsening** theo policy. Không mặc định “aggregate = anonymous” trong mọi hoàn cảnh.

### BI dashboard vẫn là một kênh Share

Một dashboard có thể cho phép **drill-through, export underlying data, query detail, download PDF và share external link**. Role được xem biểu đồ **không tự được tải danh sách người**. Cần kiểm tra **row-level security, dataset permissions, export controls, cached query results và guest access**.

### Public release có yêu cầu riêng

Trước khi công bố bản báo cáo/tài liệu ra phạm vi công khai:

1. Chọn **bản đã được duyệt**, không dựa vào tên “final”.
2. Đảm bảo dữ liệu Restricted/Confidential **đã được loại khỏi bản phát hành**, không chỉ bị che bằng lớp hình.
3. Kiểm tra **text/OCR, comments, hidden columns/sheets, metadata, file attachments, revision history và thumbnails**.
4. Xem xét **linkability, nhóm nhỏ, dữ liệu vị trí/thời gian và khả năng suy luận**.
5. Dùng **public release approval** khác với internal viewer permission.
6. Ghi **publication version, owner, thời điểm và correction/withdrawal workflow**.

**Thu hồi một tệp đã công bố trên Internet không thể đảm bảo xóa mọi bản sao** đã được tải hoặc lưu trữ. Vì vậy public release cần mức đánh giá trước khi phát hành phù hợp với rủi ro.

## 23. Chọn cơ chế biến đổi trước khi chia sẻ

Mục tiêu không phải “mã hóa mọi thứ rồi gửi”, mà là **đạt mục đích bằng lượng dữ liệu và mức chi tiết thấp nhất**.

| Cơ chế | Khi hữu ích | Giới hạn |
| --- | --- | --- |
| **Omit/filter** | Field/row không cần cho recipient. | Cần bảo đảm không lọt qua secondary channels. |
| **Projection** | API chỉ lấy trường hợp lệ. | Query/serializer phải enforce thật, không chỉ UI. |
| **Generalize** | Chỉ cần province_code, khoảng thời gian. | Có thể vẫn nhận diện nếu nhóm nhỏ/liên kết. |
| **Aggregate** | Cần đếm/sum thay vì từng người. | Small cell, differencing attacks và query histories. |
| **Masking** | Người nhận chỉ cần xác minh một phần. | Bản gốc có thể vẫn tồn tại ở nguồn; masked suffix vẫn có rủi ro. |
| **Redaction** | Phát hành tài liệu đã loại nội dung cấm. | Phải xóa thật text/OCR/metadata, không dùng overlay. |
| **Tokenization** | Recipient cần tham chiếu thay vì raw identifier. | Mapping có thể đảo ngược; token không tự vô danh. |
| **Encryption** | Cần bí mật khi lưu/truyền qua môi trường có nguy cơ. | Recipient có khóa vẫn đọc mọi field; không thay authorization. |
| **Pseudonymization** | Giảm nhận diện trực tiếp ở một phép xử lý. | Mapping/correlations và metadata vẫn có thể nhận diện. |
| **Server-side action** | Gọi/nhắn cho khách mà không cho operator nhận phone. | Service vẫn phải có purpose, decrypt scope và audit. |

### Cách chọn theo từng tác vụ

- **Chỉ biết đã có kênh liên hệ:** trả **contact_available** thay vì phone.
- **Xác minh một phần:** trả giá trị **masked** theo field policy, không để raw trong DOM mặc định.
- **Carrier thực hiện giao:** cấp thông tin giao cần thiết cho những đơn còn assignment; không chuyển lịch sử mua.
- **Báo cáo số lượng:** query aggregate ở nguồn, xem small-group risk.
- **Tài liệu công bố:** tạo một **bản redacted đã kiểm tra**, không gửi bản gốc rồi yêu cầu recipient tự che.
- **Truyền secret cho service:** dùng **secret manager/kênh chuyên dụng**; không đưa private key vào CSV/email và xin DLP exception.

### Chặn over-sharing trước khi mã hóa

Nếu backend tạo **full customer profile**, sau đó mã hóa file cho recipient, người có khóa recipient vẫn nhận toàn bộ hồ sơ. Thứ tự đúng hướng: **purpose/recipient → field/row projection → data transformation → recipient/channel authorization → encryption/transfer → audit/lifecycle**.

## 24. Encryption, decrypt permission và DLP trong Share data

### 24.1. Encryption in transit

Dùng **TLS hiện đại với xác minh endpoint và trust chain**, gồm browser → API, service → broker, service → partner và storage endpoints. Nếu TLS kết thúc ở gateway, phải xét cả đoạn nội bộ sau gateway. **mTLS** có thể tăng xác thực service-to-service nhưng **không thay** authorization theo record/field.

### 24.2. Encryption at rest

Database, object storage, broker, cache persistence, backup và exported files cần mức encryption phù hợp với threat model. **TDE/volume encryption không ngăn SQL reader đã được cấp quyền**; nếu cần giảm nguy cơ DB operator đọc field, có thể đánh giá **application/field-level AEAD và KMS separation**.

### 24.3. Decrypt permission

Workload có quyền KMS unwrap DEK **không tự được phép export plaintext**. Phải kết hợp **actor, tenant, object, field, purpose và recipient**. Không để một “decrypt proxy” nhận ciphertext/keyRef tùy ý từ caller rồi trả plaintext.

### 24.4. DLP

**DLP** có thể chặn email/endpoint/cloud/API egress chứa dữ liệu được bảo vệ, nhưng detector có thể **false positive, false negative hoặc không scan được định dạng/ảnh/encrypted payload**. Một file encrypted không scan được không nên mặc định an toàn. DLP exception nếu thật sự cần phải **scope hẹp, approval, TTL, recipient/channel, no bypass of hard prohibitions và audit**.

### 24.5. Recipient-specific encryption

Khi dữ liệu đi qua trung gian **không được phép đọc**, có thể cân nhắc mã hóa cho khóa recipient được xác minh; điều này đòi hỏi key distribution, rotation và recovery. Nếu recipient hợp lệ giải mã được, vẫn cần **data minimization, contract, retention và onward sharing controls**.

### Không nhầm key revoke với xóa dữ liệu

Revoke KMS grant có thể ngăn thao tác mới, nhưng **DEK đã unwrap có thể tồn tại trong memory/cache** và recipient có thể đã có plaintext. Xóa key phục vụ crypto-erasure chỉ có ý nghĩa khi **key scope, bản copy, backup và dữ liệu còn phải giữ** được đánh giá; không hủy một key chung khiến dữ liệu hợp lệ khác không thể phục hồi.

## 25. SQL: server-side projection, tenant scope và assignment

Để giảm over-sharing, truy vấn nên **chỉ chọn trường cần thiết từ DB**, không tải full entity rồi che bằng DTO ở cuối nếu không cần.

### 25.1. Ví dụ sai: quyền hàng và field không rõ

~~~sql
-- KHÔNG NÊN: trả toàn bộ dữ liệu khi chỉ cần thông tin giao.
SELECT *
FROM orders
WHERE order_ref = :order_ref;
~~~

### 25.2. Query đúng hướng cho carrier

~~~sql
-- Bảng và schema giả định; verified_carrier/tenant đến từ server.
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.delivery_area,
    CASE
      WHEN :contact_method_is_approved = TRUE
      THEN c.recipient_phone_ciphertext
      ELSE NULL
    END AS recipient_phone_ciphertext,
    CASE
      WHEN :contact_method_is_approved = TRUE
      THEN c.recipient_phone_key_ref
      ELSE NULL
    END AS recipient_phone_key_ref
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
LEFT JOIN delivery_contacts_encrypted AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :verified_tenant
  AND a.carrier_ref = :verified_carrier
  AND a.active = TRUE
  AND s.shipment_ref = :requested_shipment
  AND s.deleted_at IS NULL;
~~~

**Lưu ý:** CASE chỉ minh họa không chọn contact khi không cần; trong triển khai nên có **projection/query riêng** cho use case không cần phone, và **đọc đủ envelope metadata** khi cần AES-GCM decrypt, bao gồm nonce, tag, wrapped DEK/version/AAD tùy schema. **Boolean contact_method_is_approved phải được server xác minh theo purpose/assignment**, không do client tự tuyên bố. Query này không thay field authorization, recipient checks, deletion lifecycle hoặc key policy.

### 25.3. Khi cần xuất theo batch đã phê duyệt

~~~sql
-- Manifest được phê duyệt phải bất biến và thuộc tenant đúng.
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.delivery_area
FROM shipments AS s
JOIN approved_share_manifest_rows AS m
  ON m.tenant_ref = s.tenant_ref
 AND m.shipment_ref = s.shipment_ref
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE m.manifest_ref = :approved_manifest_ref
  AND s.tenant_ref = :verified_tenant
  AND a.carrier_ref = :verified_carrier
  AND a.active = TRUE
  AND s.deleted_at IS NULL;
~~~

Không dùng danh sách row IDs được client gửi để bypass authorization, và không tin manifest cũ khi assignment đã đổi. **Data contract** cần quyết định chính xác field/row trước khi tạo file, và giới hạn **volume/count** có thể kiểm tra.

### Khi nào aggregate và row projection chưa đủ?

Nếu nhiều trường có khả năng liên kết mạnh hoặc giá trị free-text chứa dữ liệu nhạy cảm không cấu trúc, cần đánh giá classification/DLP và retention riêng. Một truy vấn SELECT ít cột hơn **không tự chứng minh** rằng mọi cột được chọn hợp lệ cho recipient.

## 26. Java/Spring Boot: ứng dụng chỉ gửi dữ liệu theo scope đã duyệt

Ví dụ dưới đây dùng mô hình **Share Application Service** thực hiện một tác vụ giao dữ liệu đã được cấp quyền cho recipient. Đây là **mẫu thiết kế**, không phải ứng dụng production đầy đủ. Các lớp **TrustedActor, ApprovedShareScope, SharingPolicy, ShareGrantRegistry, ShareProjectionRepository, RecipientGateway, ShareAudit, TransferReceipt** là abstraction cần được triển khai qua identity, authorization, registry, DB và kênh gửi thực tế.

### 26.1. DTO request chứa reference, không chứa dữ liệu thô

~~~java
package com.example.datasharing;

public record ShareRequestDto(
    String assetRef,
    String purposeRef,
    String recipientRef,
    String channelRef,
    String actionRef,
    String caseRef
) {}

public record TransferReceipt(
    String transferRef,
    String outcomeCode,
    String correlationRef
) {}
~~~

**Không chấp nhận** client tự đưa **approved=true**, **rawKey**, **targetUrl**, **tenant_override** rồi chuyển tiếp. Các giá trị yêu cầu là **gợi ý cần kiểm tra**, còn verified actor/tenant, current recipient identity, data contract và key mapping phải lấy từ nguồn tin cậy.

### 26.2. Service kiểm tra policy trước khi lấy dữ liệu

~~~java
package com.example.datasharing;

import org.springframework.stereotype.Service;

@Service
public class ScopedSharingService {

    private final SharingPolicy policy;
    private final ShareGrantRegistry grants;
    private final ShareProjectionRepository repository;
    private final RecipientGateway gateway;
    private final ShareAudit audit;

    public ScopedSharingService(
        SharingPolicy policy,
        ShareGrantRegistry grants,
        ShareProjectionRepository repository,
        RecipientGateway gateway,
        ShareAudit audit
    ) {
        this.policy = policy;
        this.grants = grants;
        this.repository = repository;
        this.gateway = gateway;
        this.audit = audit;
    }

    public TransferReceipt shareOnce(
        TrustedActor actor,
        String grantRef
    ) {
        // Current actor/workload, tenant/object/field, purpose,
        // recipient, contract, classification and lifecycle.
        ApprovedShareScope scope =
            policy.requireCurrentPermission(
                actor, grantRef, "SHARE_APPROVED_DELIVERY_DATA"
            );

        // Atomic claim for one-time grant; no external call yet.
        if (!grants.claimOnce(scope)) {
            throw new ShareNotAvailableException();
        }

        try {
            // Query only approved rows and columns from the source.
            ApprovedSharePayload payload =
                repository.loadCurrentProjection(scope);

            // Check content version, volume and current destination
            // again before egress; never use caller-supplied URL.
            policy.requireStillAuthorized(scope, payload);

            TransferReceipt result =
                gateway.sendToVerifiedRecipient(scope, payload);

            // Audit metadata only. No raw customer payload.
            audit.recordOutcome(scope, result.outcomeCode());
            grants.finishClaim(scope, result.outcomeCode());
            return result;
        } catch (RuntimeException failure) {
            // A transfer may have succeeded despite timeout.
            // Do not automatically replay raw data.
            grants.markReconciliationRequired(scope);
            audit.recordOutcome(scope, "RECONCILIATION_REQUIRED");
            throw failure;
        }
    }
}
~~~

**Không biên dịch độc lập:** các abstraction đã nêu, **ShareNotAvailableException** và **ApprovedSharePayload** chưa được định nghĩa. Trong hệ thực, cần review **transaction boundaries, concurrent updates, recipient identity, timeout semantics, idempotency, batch limits, decrypt permissions, DLP checks, event outbox và audit reliability**.

### 26.3. Controller không trao quyền theo body

~~~java
package com.example.datasharing;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ShareExecutionControllerExample {

    private final ShareApplicationFacade facade;

    public ShareExecutionControllerExample(ShareApplicationFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/share-grants/{grantRef}/execute")
    public TransferReceipt execute(@PathVariable String grantRef) {
        return facade.executeWithVerifiedCurrentActor(grantRef);
    }
}
~~~

**ShareApplicationFacade** là abstraction giả định phải giải quyết identity/session/workload từ nguồn đáng tin. Endpoint cần **authentication, method/object authorization, CSRF protection nếu dùng cookie session, rate/volume limits và safe error responses**. Ẩn nút Share trên UI **không thay** PEP ở backend.

### 26.4. Không trả payload như receipt

Nếu caller chỉ cần biết export đã được gửi, trả **transfer_ref và outcome** thay vì full file trong response. Nếu user có quyền download một file, hãy dùng một **download action riêng** có policy, object grant, token TTL và no-store khi phù hợp. Tách rõ **SEND_TO_PARTNER** khỏi **DOWNLOAD_FOR_USER**.

### 26.5. Không log customer values khi lỗi

~~~java
// Anti-pattern:
// log.error("Could not send recipient phone: {}", payload);
// throw new RuntimeException("Failed export: " + rawCsv);

// Hướng phù hợp:
// audit.recordOutcome(scope, "TRANSFER_FAILED");
// log.warn("Share transfer failed, correlation_ref={}", safeRef);
~~~

Đừng bỏ qua **HTTP body logging ở gateway, ORM SQL bind-parameter logging, APM, retries và exception serialization**, vì dữ liệu có thể lộ dù service không chủ động gọi logger với raw value.

## 27. SQL: sharing grant một lần và atomic claim

Một grant one-time có thể được lưu trong DB để bảo đảm **hai worker không dùng cùng quyền cho hai lần phát dữ liệu**. Nếu hệ thống cần nhiều lần chia sẻ, phải thiết kế **quota/usage accounting nguyên tử** và policy theo tổng lượng, không chỉ một biến frontend.

### 27.1. Schema minh họa

~~~sql
-- Gần cú pháp PostgreSQL, cần điều chỉnh theo DB thực tế.
CREATE TABLE approved_share_grants (
    grant_ref VARCHAR(100) PRIMARY KEY,
    request_ref VARCHAR(100) NOT NULL,
    actor_ref VARCHAR(100) NOT NULL,
    workload_ref VARCHAR(100) NOT NULL,
    tenant_ref VARCHAR(100) NOT NULL,
    asset_ref VARCHAR(120) NOT NULL,
    asset_version BIGINT NOT NULL,
    field_contract_ref VARCHAR(100) NOT NULL,
    manifest_ref VARCHAR(100) NOT NULL,
    purpose_ref VARCHAR(100) NOT NULL,
    recipient_ref VARCHAR(100) NOT NULL,
    channel_ref VARCHAR(100) NOT NULL,
    action_ref VARCHAR(100) NOT NULL,
    policy_ref VARCHAR(100) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    max_uses INTEGER NOT NULL CHECK (max_uses > 0),
    uses INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0),
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    CHECK (uses <= max_uses),
    CHECK (status IN (
      'ACTIVE', 'CLAIMED', 'CONSUMED',
      'REVOKED', 'EXPIRED', 'SUSPENDED',
      'RECONCILE_REQUIRED'
    ))
);
~~~

**Schema chỉ lưu metadata**, không raw phone, file bytes hoặc key. **field_contract_ref** và **manifest_ref** phải trỏ tới **allowlist và row set/version được quản trị, không thể sửa âm thầm sau approval**. Trạng thái/audit có thể cần bảng riêng, idempotency key, lease và outbox; schema này không phải mô hình hoàn chỉnh cho mọi hệ thống.

### 27.2. Atomic claim

~~~sql
-- Chỉ claim SAU khi current policy và approval đã được kiểm tra.
UPDATE approved_share_grants
SET status = 'CLAIMED',
    uses = uses + 1,
    version = version + 1
WHERE grant_ref = :trusted_grant_ref
  AND actor_ref = :verified_actor_ref
  AND workload_ref = :verified_workload_ref
  AND tenant_ref = :verified_tenant_ref
  AND asset_ref = :current_asset_ref
  AND asset_version = :current_asset_version
  AND recipient_ref = :verified_recipient_ref
  AND channel_ref = :approved_channel_ref
  AND action_ref = :approved_action_ref
  AND policy_ref = :current_compatible_policy_ref
  AND status = 'ACTIVE'
  AND uses = 0
  AND max_uses = 1
  AND expires_at > :trusted_now;
~~~

**Affected rows = 1** chứng minh **claim đã thành công**, không chứng minh file đã chuyển. **0 rows** phải dừng egress và điều tra scope/expiry/race theo reason code an toàn. Với multi-use grant, phải sửa điều kiện uses và giới hạn **cumulative rows/bytes/time** chứ không nhân bản truy vấn one-time.

### 27.3. Transaction và distributed transfer

Không có một transaction ACID chung cho **DB claim → KMS operation → object storage → HTTPS partner → acknowledgment**. Nếu timeout xảy ra sau khi đối tác nhận file, thực hiện lại ngay có thể tạo **hai bản copy**. Các biện pháp:

- **Idempotency key** ổn định cho một transfer operation nếu recipient API hỗ trợ.
- **Operation ledger** phân biệt CLAIMED, TRANSFER_ATTEMPTED, ACCEPTED, FAILED, OUTCOME_UNKNOWN.
- **Reconciliation** với object/partner receipt trước retry.
- **Current reauthorization** trước khi gửi lại, vì assignment, recipient hoặc retention có thể đã đổi.
- **Không lưu raw payload trong retry queue** nếu có thể dùng asset version + approved manifest để tạo lại đúng phạm vi.
- **Không tự reset uses về 0** khi callback bị mất; có thể yêu cầu phê duyệt một attempt mới.

## 28. TOCTOU, queued jobs và replay sau chia sẻ

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi dữ liệu/quyền đúng lúc cấp grant nhưng đã thay đổi lúc thực hiện.

### Kịch bản

~~~text
09:00  Carrier A được phân công shipment X.
09:01  Operator tạo manifest gồm X và được duyệt gửi qua portal.
09:02  Shipment X được chuyển sang Carrier B.
09:03  Worker lấy job cũ và chuẩn bị gửi manifest đã duyệt.
09:04  Nếu chỉ tin approval lúc 09:01, dữ liệu X sẽ tới A sai scope.
~~~

### Phòng ngừa

1. **Version binding:** grant gắn asset/manifest/assignment/policy version, recipient và channel.
2. **Revalidation:** ngay trước egress, truy vấn current assignment/rights và data lifecycle.
3. **Immutable manifest:** nội dung/các row đã duyệt không thể bị thêm field/row sau approval.
4. **Idempotent execution:** retry không tự nhân đôi file hoặc mở rộng phạm vi.
5. **Queue with references:** lưu job_ref, grant_ref, version, purpose; tránh raw contact trong broker/retry/DLQ.
6. **Expired/revoked checks:** grant hết hạn không được sống lại vì worker xử lý chậm.
7. **Reconciliation:** nếu các hệ không nhất quán tức thời, cần ghi nhận kết quả và cách xử lý khi phát hiện chuyển sai.

### Không suy rằng đã revalidate là nguyên tử tuyệt đối

Một assignment vẫn có thể đổi giữa lần kiểm tra cuối và khi partner tiếp nhận. Cần định nghĩa **consistency boundary**, contract về tác vụ đã bắt đầu, khả năng cancel/recall, thời hạn xử lý và khắc phục phù hợp. Tránh tuyên bố “không thể race” nếu hệ phân tán không cung cấp một cơ chế khóa/transaction bao trùm.

### Event replay khác retry delivery

Event được replay để xây lại index/analytics không tự có quyền tạo **thông báo hoặc external share mới**. Phân biệt **replay-for-recovery** với **business side effect**; consumer phải kiểm tra current purpose, idempotency và recipient/grant trước khi gửi.

## 29. Data copy inventory và downstream ownership

Sau khi gửi dữ liệu, hệ thống nguồn không nhất thiết biết mọi bản sao. Dù vậy, mỗi **managed data sharing flow** nên có **copy registry** và trách nhiệm follow-up.

| Loại bản sao | Owner | Nội dung cần quản trị |
| --- | --- | --- |
| **Source record** | Data owner/source service. | Retention, field lifecycle, quyền, xóa. |
| **Temporary export** | Export service owner. | Asset_ref, manifest/version, object key, TTL, encryption, delete status. |
| **Object version/replica** | Storage owner. | Lifecycle rules, legal hold, restore permissions, deletion reconciliation. |
| **API gateway/cache** | Platform/API owner. | Body logging, cache header, TTL, tenant isolation. |
| **Event/DLQ** | Broker/topic owner. | Schema, consumer ACL, replay, TTL/compaction, delete. |
| **Analytics derivative** | BI/data product owner. | Source lineage, aggregation, retention, ability to update/delete. |
| **Partner managed copy** | Recipient/contract owner. | Purpose, receipt, retention, subrecipient, deletion acknowledgment. |
| **Partner offline copy** | Recipient theo điều kiện xử lý. | Có thể không xác minh được đầy đủ; ghi giới hạn và trách nhiệm. |
| **Log/quarantine/test** | Security/test/platform owner. | Không raw data mặc định; nếu có, scope, access, retention riêng. |

### Copy registry mẫu

~~~json
{
  "copy_ref": "copy-demo-091",
  "source_asset_ref": "shipment-contact-demo",
  "source_version": 7,
  "sharing_flow_ref": "carrier-delivery-v3",
  "copy_type": "MANAGED_PARTNER_EXPORT",
  "recipient_ref": "carrier-A-verified",
  "approved_purpose_ref": "assigned_last_mile_delivery",
  "manifest_ref": "manifest-demo-091",
  "classification_ref": "confidential-delivery",
  "retention_ref": "temporary-export-approved-schedule",
  "deletion_status": "NOT_YET_DUE",
  "downstream_owner_ref": "carrier-integration-owner",
  "transfer_outcome_ref": "receipt-demo-091",
  "last_reconciled_at": "2026-11-30T09:00:00Z"
}
~~~

**Mọi ID là dữ liệu giả.** Metadata trong registry có thể liên kết tới người/đơn hàng; cần **phân loại, truy cập, retention và audit** cho chính registry. Không phải lúc nào cũng có thể buộc bên nhận xác minh mọi bản offline; phải ghi **evidence observed vs declared**, không tự đánh dấu “copy deleted” chỉ vì gửi yêu cầu.

### Ranh giới trách nhiệm

Khi đối tác là đơn vị nhận dữ liệu, nguồn có thể **thu hồi link hoặc API grant** nhưng không có quyền kỹ thuật xóa ngay tệp đã tải về. Quy trình cần **liên hệ/điều kiện hợp đồng, yêu cầu xóa, acknowledgment, evidence và incident escalation** theo trường hợp.

## 30. Retention, deletion và backup/restore sau khi Share

**Share tạo ra bản sao, nhưng không tự xác định lịch giữ của bản sao đó.** Mỗi asset/bản xuất cần gắn lịch retention với purpose, yêu cầu xử lý, điều kiện hợp đồng và những nghĩa vụ giữ/xóa có căn cứ.

### Một lịch retention có thể gồm nhiều đồng hồ

| Đối tượng | Mốc bắt đầu/thời hạn | Điều cần quản trị |
| --- | --- | --- |
| **Source order** | Theo sự kiện nghiệp vụ và retention policy của nguồn. | Các field còn purpose hợp lệ, deletion state, legal hold. |
| **Temporary export** | Thời điểm tạo/hoàn thành chuyển hoặc mốc quy định theo policy. | Object, versions, previews, cache, permissions, deletion jobs. |
| **Pre-signed link / grant** | Effective time và expiry. | Chặn future access; **không xóa file đã tải**. |
| **Recipient copy** | Theo điều kiện xử lý/hợp đồng và purpose của recipient. | Bên nhận chịu trách nhiệm, subcopies, acknowledgment khi phù hợp. |
| **Event/DLQ** | Theo TTL/topic retention và use case. | Replay, compaction, consumer snapshots, archival. |
| **Search/analytics derivative** | Theo data product và lý do dẫn xuất. | Lineage và khả năng xóa/sửa khi source thay đổi. |
| **Backup** | Theo backup lifecycle và nghĩa vụ khôi phục. | Encryption/key availability, restore access, deletion reconciliation. |
| **Sharing audit** | Theo lịch evidence được duyệt. | Metadata có quyền, không lưu raw payload vô hạn. |

### Quy trình ngừng chia sẻ và xóa

1. Xác định **triggers**: hết purpose, hết assignment, chấm dứt hợp đồng, yêu cầu hợp lệ, kết thúc thời hạn hoặc incident containment.
2. **Dừng future transfers** và thu hồi grant/token/link ở kênh kiểm soát được.
3. **Chặn jobs đang chờ/retry** và không tiếp tục gửi payload theo approval cũ.
4. Xóa **managed temporary exports**, phiên bản cũ, cache, index/preview và bản sao nằm trong phạm vi source.
5. Thực thi deletion rule với **backup/restore lifecycle**, không khôi phục bản xóa vào hoạt động.
6. Gửi **downstream deletion/return requests** tới recipient khi cần; quản lý acknowledgment hoặc exceptions theo hợp đồng.
7. Ghi **per-target result** và retry/reconciliation; không báo completed khi một nơi còn pending.
8. Giữ **audit metadata cần thiết** theo schedule riêng, không dùng nguyên raw file làm bằng chứng mặc định.

### Legal hold không đồng nghĩa sharing permission

Một hold có thể yêu cầu **giữ dữ liệu** cho nhiệm vụ cụ thể, nhưng không tự cấp quyền **chia sẻ cho đối tác khác hoặc mở full values trên UI**. Quyền xử lý dữ liệu thuộc hold phải được đánh giá theo case/purpose/recipient riêng.

### Backup restore có thể làm dữ liệu sống lại

~~~text
T1  Temporary export được tạo và chia sẻ cho partner.
T2  Kết thúc purpose: export ở source bị xóa, link/grant bị revoke.
T3  Khôi phục backup tạo từ T1.
T4  Nếu không đối soát deletion ledger, file/grant cũ có thể ACTIVE lại.
~~~

Cần **restore reconciliation**: so sánh với current retention/deletion ledger, policy/recipient registry và revoked grants trước khi hệ phục hồi phục vụ. Giữ key phục hồi dữ liệu còn nghĩa vụ hợp lệ, không hủy một KEK dùng chung chỉ để xóa một file; nếu đánh giá **crypto-erasure**, phải xác minh key scope, plaintext copies, backups và quyền khôi phục.

## 31. Quyền, lựa chọn và thay đổi mục đích sau chia sẻ

Một quyết định chia sẻ có thể hết hợp lệ khi **người dùng thay đổi lựa chọn**, **nhiệm vụ kết thúc**, **quan hệ recipient bị chấm dứt** hoặc **nghĩa vụ xử lý thay đổi**. Không nên gói mọi thay đổi dưới một cờ consent hoặc trạng thái hợp đồng duy nhất.

### Các nguyên tắc

- **Dừng sử dụng cho mục đích không còn hợp lệ** trong phạm vi điều kiện áp dụng, nhưng không suy mọi bản ghi bắt buộc xóa ngay nếu có mục đích/nghĩa vụ giữ độc lập.
- **Re-evaluate future sharing** khi purpose, recipient, classification, contract hoặc assignment thay đổi.
- **Không backdate approval** để biến transfer trước đó thành authorized.
- **Không hứa thu hồi mọi bản download** nếu recipient đã lưu local; cần downstream follow-up.
- **Duy trì provenance**: biết dữ liệu đã gửi cho ai, phiên bản nào và trong điều kiện nào.
- **Kiểm soát correction/data quality**: nếu thông tin sai và cần cập nhật bên nhận, xác định contract/flow cho việc gửi bản sửa, không tự spam mọi recipient không liên quan.

### Kịch bản thay đổi phone

Khách sửa số điện thoại sau khi file giao hàng đã được gửi. Nguồn phải xác định:

1. Carrier có **đang cần bản cập nhật** cho assignment hợp lệ không?
2. Có nên gửi **chỉ field sửa** qua API có quyền thay vì xuất cả danh sách lại không?
3. Có cần đánh dấu bản copy cũ **superseded** hoặc yêu cầu recipient xóa/giới hạn sử dụng?
4. Event/broker/cache có lưu giá trị cũ không?
5. Với khoản dữ liệu đã hết purpose hoặc bị delete, có bản nào cần purge/reconcile không?

**Accuracy và data minimization cùng áp dụng:** chia sẻ thông tin sai/không cập nhật có thể gây thiệt hại, nhưng cách sửa không nên tạo nhiều bản copy dữ liệu mới ngoài nhu cầu.

### Ranh giới xuyên khu vực hoặc hệ thống

Nếu dữ liệu chuyển giữa các **region, cloud accounts hoặc tổ chức**, cần xét điều kiện xử lý/contract, recipient identity, key availability, backup replicas và khả năng xóa. Không kết luận một luồng đáp ứng yêu cầu pháp lý cụ thể chỉ vì dữ liệu truyền qua HTTPS hoặc nhà cung cấp có region đặt tại một quốc gia.

## 32. Audit: chứng minh quyết định, chuyển giao và trách nhiệm

Audit tốt phải **tái hiện được chuyện gì đã xảy ra** mà không biến audit thành một bản sao raw PII khác.

### Một sharing event có thể có

~~~json
{
  "event_ref": "share-use-demo-042",
  "occurred_at": "2026-11-30T09:00:00Z",
  "actor_ref": "operations-user-demo-09",
  "workload_ref": "carrier-transfer-service-prod",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "delivery-manifest-demo-042",
  "asset_version": 7,
  "field_contract_ref": "approved_carrier_delivery_share:v3",
  "purpose_ref": "assigned_last_mile_delivery",
  "recipient_ref": "carrier-A-verified",
  "channel_ref": "managed_partner_api",
  "policy_ref": "share-policy:v4",
  "grant_ref": "share-grant-demo-042",
  "operation": "SEND_APPROVED_MANIFEST",
  "authorization_decision": "ALLOW_SCOPED",
  "transfer_outcome": "ACCEPTED_BY_RECIPIENT_GATEWAY",
  "copy_registry_ref": "copy-demo-091",
  "correlation_ref": "share-workflow-demo-042"
}
~~~

**Các ID và thời điểm là dữ liệu giả.** Metadata có thể liên kết với khách hàng/nhân viên, nên vẫn cần classification, access control, integrity protection và retention.

### Tách các mốc sự kiện

| Event | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| **REQUESTED** | Có nhu cầu xin share. | Chia sẻ đã được duyệt. |
| **APPROVED** | Scope được phê duyệt tại thời điểm quyết định. | Nội dung thực tế được gửi đúng scope. |
| **GRANT_ACTIVATED** | Quyền kỹ thuật có thể dùng khi đủ điều kiện. | Transfer đã xảy ra. |
| **CLAIMED** | Một operation đã được claim. | Recipient đã nhận. |
| **TRANSFER_ATTEMPTED** | Gateway thực hiện thao tác gửi. | Đã delivered hoặc read. |
| **TRANSFER_ACCEPTED** | Endpoint quản lý chấp nhận theo semantics của nó. | Người nhận đã xóa, không forward hoặc chỉ dùng đúng purpose. |
| **RECIPIENT_ACKNOWLEDGED** | Có acknowledgment theo contract. | Mọi bản offline đã biến mất. |
| **GRANT_REVOKED/EXPIRED** | Access mới qua grant bị dừng theo policy. | File đã tải xuống được thu hồi. |
| **COPY_DELETED_AT_MANAGED_TARGET** | Một target được ghi nhận đã xóa. | Tất cả backup/partner copies đã xóa. |

### Không đưa raw payload vào audit

Không ghi **phone, address, token, DEK/KEK, full CSV, request/response body** vào log chỉ để chứng minh transfer. Có thể dùng **manifest version, content reference, count/category, policy/grant/recipient IDs**; ngay cả hashes/fingerprints cũng cần được bảo vệ vì có thể giúp liên kết/dò dữ liệu ít entropy.

### Khi audit sink lỗi

Hành vi phải theo risk policy: có thể **hold high-impact sharing**, sử dụng **buffer/outbox bảo vệ và idempotent reconciliation** nếu được phê duyệt, hoặc trả **UNKNOWN** cho tình huống không kiểm chứng. Không tự tắt audit hoặc ghi raw payload vào logger dự phòng.

## 33. Failure modes, ứng cứu sự cố và kiểm soát thực tế

Hệ thống chia sẻ có thể bị lỗi ở policy engine, KMS, DLP, identity, gateway, database, recipient và audit. **Fail-safe** phải được thiết kế theo action và risk tier, không chỉ “mọi lỗi đều trả 500”.

| Sự cố | Phản ứng phù hợp |
| --- | --- |
| **Recipient identity không xác minh được** | Không chuyển; kiểm tra registry/trust material. |
| **Purpose/field contract không có hoặc sai phiên bản** | Deny/hold, không default all fields. |
| **Actor/tenant/object permission sai** | Deny trước đọc/decrypt/transfer, response không lộ metadata dư. |
| **DLP không scan được nội dung** | Trạng thái UNKNOWN/REVIEW theo policy; không coi encrypted = safe. |
| **KMS unavailable hoặc decrypt denied** | Không fallback key hardcode, không bỏ integrity checks. |
| **API gateway timeout sau khi upload** | Outcome unknown, reconcile trước retry, tránh gửi đôi. |
| **Audit sink outage** | Theo safe fallback được duyệt; không bỏ audit âm thầm. |
| **Assignment đổi khi job đang chạy** | Revalidate current scope; ngừng hoặc giảm payload. |
| **File chứa secret/token ngoài contract** | Block và xử lý secret/security, không thêm vào exception chỉ vì gấp. |
| **External recipient đã tải sai file** | Contain future access, xác minh scope/hậu quả, incident response và downstream follow-up. |
| **Grant bị revoke nhưng worker còn cache** | Chặn future operations, invalidation/recheck, đánh giá window còn tồn tại. |
| **Backup restore khôi phục old grants** | Reconcile policy, revocation và deletion ledger trước phục vụ. |

### Quy trình điều tra chuyển giao trái phép

1. **Contain:** dừng future transfers, vô hiệu grants/links trong phạm vi quản lý, cô lập job hoặc recipient endpoint bị nghi sai.
2. **Lập timeline thực tế:** request, approval, policy/grant version, manifest, transfer outcome, người nhận, các bản copy/notifications.
3. **Bảo vệ evidence tối thiểu:** không copy full customer dataset vào issue tracker hoặc chat rộng.
4. **Đánh giá tác động:** loại trường, số record, tính nhận diện, bên nhận, khả năng sử dụng tiếp, nghĩa vụ theo quy trình áp dụng.
5. **Giới hạn downstream:** liên hệ recipient, yêu cầu tạm ngừng/xóa/hoàn trả hoặc xác minh theo contract khi phù hợp.
6. **Sửa root cause:** thiếu row/field scope, trust recipient sai, DLP bypass, serializer/DTO, retries, key grant, stale policy.
7. **Regression tests và monitoring:** chứng minh đường lỗi bị chặn, không chỉ xóa một alert.
8. **Retention của incident evidence:** giữ hợp lý theo lịch, không tạo kho raw data mới vô thời hạn.

### Approval hồi tố không xóa một sự kiện sai

Nếu file đã được gửi **trước approval**, tạo approval mới về sau **không thay đổi tính chất thực tế của transfer đã xảy ra**. Giữ timestamps và outcome nguyên vẹn; đánh giá như một unauthorized transfer/incident theo quy trình thay vì sửa event thành “Approved”.

## 34. Chỉ số chất lượng Sharing và coverage

Một chương trình data sharing có kiểm soát không nên đo **số file được gửi** làm KPI chính. Nên đo **tỷ lệ phù hợp với purpose, scope, quyền và vòng đời**, đồng thời báo rõ những đường chưa instrument.

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Approved sharing flows coverage** | Số luồng có inventory/owner/contract/retention trên tổng luồng đã biết. | Tổng luồng “đã biết” có thể thiếu kênh shadow IT. |
| **Field minimization compliance** | Tỷ lệ payload chỉ chứa field contract. | Phải kiểm tra serialized payload thực, không chỉ YAML. |
| **Row/tenant authorization coverage** | Tỷ lệ egress có current row/tenant checks. | Chưa đủ nếu recipient/channel sai. |
| **Recipient verification coverage** | Tỷ lệ transfer đến verified recipient identity. | Domain allowlist không nhất thiết đủ. |
| **Managed channel adoption** | Tỷ lệ external share qua portal/API được duyệt. | Không tự chứng minh downstream deletion. |
| **Active/expired grants** | Quyền tạm còn hiệu lực, kỳ hạn review, stale grants. | Grant expired không thu hồi offline copy. |
| **Unexpected bulk access** | Nhiều rows/fields/tenants theo actor/recipient. | Cần giám sát cumulative volume và context. |
| **DLP finding/exception trend** | Luồng thường xuyên đụng policy; cần sửa contract hay detector. | False positive và true exposure cần phân biệt. |
| **Transfer outcome reconciliation** | Tỷ lệ attempts/claims có outcome đáng tin. | HTTP 200 chỉ là một loại outcome. |
| **Copy owner/retention coverage** | Tỷ lệ managed copies có owner/schedule/status. | Không tự tuyên bố xóa external offline copies. |
| **Deletion propagation lag** | Chậm từ source deletion trigger đến managed targets. | Phụ thuộc loại target và nghĩa vụ áp dụng. |
| **Audit metadata leakage** | Raw value có xuất hiện trong log/ticket/quarantine không. | Kiểm thử bằng synthetic marker, không log thêm dữ liệu thật. |

### Công thức minh họa

~~~text
field_contract_compliance =
    transfers_verified_with_approved_field_set
    / transfers_examined_under_defined_scope

recipient_verification_rate =
    external_transfers_with_verified_recipient_at_egress
    / examined_external_transfers

managed_copy_retention_coverage =
    managed_copies_with_owner_schedule_and_reconciliation
    / discovered_managed_copies
~~~

Khi mẫu số bằng 0, báo **NO_DATA/NOT_APPLICABLE**, không tự gán 100%. Phải ghi **time window, sources, allowed scope, sample/test coverage và unobserved channels**; nếu biết còn shadow exports hoặc partner copies không đo được, đánh dấu **PARTIAL/UNKNOWN**.

### Review triggers

Cần review khi có **new partner, new field, classification changed, new analytics dataset, external guest, new region/cloud, schema update, changed purpose, incident, repeated DLP exceptions, retention policy change hoặc backup architecture change**. Không nên chỉ review khi có breach.

## 35. Ma trận kiểm thử Share data theo vòng đời

Kiểm thử phải bao quát cả **quyết định** và **side effects tại egress**. Một API trả HTTP 403 nhưng trước đó đã gửi bản export cho đối tác **không đạt kiểm soát**. Với ca DENY, cần quan sát **không có gateway call, raw payload, job/event mới hoặc cache entry trái quyền** theo scope hệ thống.

| Nhóm | Fixture/kịch bản | Kết quả đạt |
| --- | --- | --- |
| **Default deny** | Chưa có recipient/contract/permission. | Không có transfer; có reason code an toàn. |
| **Valid approved share** | Actor/workload/tenant/field/recipient/purpose đúng. | Chỉ dữ liệu được duyệt qua đúng channel. |
| **Wrong actor** | Grant của nhân viên A dùng bởi B. | Không được dùng grant để chia sẻ. |
| **Wrong workload** | Service không thuộc contract cố dùng grant. | Deny trước egress. |
| **Cross-tenant** | Tenant A cố lấy row của tenant B. | Query/PEP deny, không lộ dữ liệu hoặc thông tin tồn tại. |
| **No object relation** | Carrier có role nhưng không được phân công shipment. | Không share contact của shipment đó. |
| **Purpose mismatch** | Job analytics xin raw phone cho thống kê tỉnh. | Deny, đề xuất aggregate/projection. |
| **Unnecessary field** | Serializer thêm purchase_history. | Contract test fail, field không xuất hiện ở recipient. |
| **Unknown/new field** | Schema thêm support_note. | Default deny cho outbound schema tới khi review. |
| **Unlabeled asset** | File không có classification đáng tin. | Hold/review, không tự coi Public. |
| **High-impact aggregate** | Report chia theo nhóm rất nhỏ. | Small-group/linkability checks theo policy. |
| **Wrong recipient** | Grant cho Carrier A, gửi Carrier B. | Deny. |
| **Recipient changed identity** | Account/certificate cũ không còn hợp lệ. | Verify lại, không gửi bằng identity stale. |
| **Wrong channel** | Grant API dùng để gửi email/USB. | Không chuyển permission sang kênh khác. |
| **Expired grant** | Dùng sau expiry. | Egress bị chặn, không tự gia hạn. |
| **Revoked grant** | Revoke trước transfer. | Worker không phát dữ liệu. |
| **Wrong content version** | Manifest v3 được duyệt, file sửa thành v4. | Revalidate/reapprove trước egress. |
| **Concurrent single-use** | Hai worker claim cùng grant. | Chỉ một claim thành công. |
| **Duplicate retry** | Timeout và retry cùng operation. | Idempotency/reconciliation, không tạo bản sao ngoài kế hoạch. |
| **Outcome unknown** | Partner nhận file nhưng không trả ack. | Trạng thái UNKNOWN, không báo FAILED chắc chắn hay gửi lại tùy tiện. |
| **Assignment TOCTOU** | Shipment đổi carrier giữa approval/use. | Check current assignment; không gửi row mất quyền. |
| **Queue replay** | Event/job cũ chạy sau khi purpose kết thúc. | Không gửi raw theo stale grant. |
| **Bulk enumeration** | Caller gửi nhiều request nhỏ. | Enforce cumulative volume/anomaly rules. |
| **DLP detects sensitive content** | Export chứa contact ngoài contract. | Block/hold hoặc quản lý exception hẹp. |
| **DLP unscannable file** | Encrypted/unknown file format. | Không mặc định SAFE; xử lý theo policy. |
| **Tampered masked output** | Browser hiển thị che nhưng API gửi raw full value. | Test fail; backend projection phải tối thiểu. |
| **Wrong decrypt permission** | Analytics service không có KMS key. | Không bypass bằng key dự phòng. |
| **KMS outage** | Key service timeout. | Fail-safe/degrade; không bỏ AEAD validation hoặc IAM. |
| **TLS identity mismatch** | Partner endpoint có certificate không hợp lệ. | Từ chối, không disable hostname verify. |
| **Public link accidentally enabled** | Object có anonymous access. | Hard deny và phát hiện ACL drift. |
| **Partner forwarding** | Recipient cố chia sẻ tiếp ngoài contract. | Ngăn ở kênh quản lý khi có khả năng; follow-up/báo giới hạn ở ngoài vùng kiểm soát. |
| **Log/trace exposure** | Synthetic marker trong raw payload. | Không xuất hiện trong log/trace/exception/ticket ngoài nhu cầu kiểm thử được duyệt. |
| **Temporary export expiry** | File/link hết hạn. | Grant mới bị chặn; file managed được xử lý theo deletion schedule riêng. |
| **Recipient already downloaded** | Link bị revoke sau download. | Không tuyên bố file local đã xóa; downstream status riêng. |
| **Legal hold** | Record giữ vì case có hold. | Hold không tự tạo share permission. |
| **Source deleted** | Field đã được xóa hợp lệ. | Không tạo export mới từ stale cache/backup. |
| **Backup restore** | Restore snapshot có old grant và file. | Reconcile current access/deletion ledger trước phục vụ. |
| **Audit sink failure** | Không ghi được outcome. | Safe handling theo risk tier, không log raw payload để bù. |
| **Public redaction** | PDF/worksheet còn hidden text/metadata. | Không phát hành; xác minh cả cấu trúc và preview. |
| **Test environment** | Staging cố dùng key hoặc data production. | Deny theo env separation, dùng synthetic fixture. |

### Kiểm thử cấp độ nào?

**Unit** cho field mapping, classification/purpose policy, grant expiry; **integration** cho SQL projection, recipient identity, KMS/DLP, cache/log; **system** cho partner transfer, retry/TOCTOU, audit, copy lifecycle và restore. Kiểm thử **dùng dữ liệu giả**; không chép raw customer file vào CI logs hoặc review artifacts.

### Định nghĩa chất lượng bằng outcome tại ranh giới

Nếu test chỉ kiểm tra **policy ALLOW**, nó chưa chứng minh DTO gửi ra là đúng. Nếu chỉ kiểm tra **KMS Decrypt thành công**, chưa chứng minh actor/recipient có quyền. Kiểm tra **serialized payload, actual recipient endpoint, response/receipt, cache, audit và các bản sao liên quan** trong phạm vi có thể quan sát.

## 36. Gherkin: tiêu chí nghiệm thu chia sẻ dữ liệu

~~~gherkin
Feature: Purpose-bound and lifecycle-aware data sharing

  Scenario: A customer sees only an authorized order status
    Given the customer is authenticated and owns an order
    And the order stores confidential contact fields
    When the customer requests only delivery status
    Then the API returns order status fields only
    And no raw contact or purchase history is included

  Scenario: A carrier receives data only for assigned shipments
    Given carrier A has an active assignment to shipment X
    And carrier A is not assigned shipment Y
    And the delivery purpose and recipient contract are valid
    When the carrier service requests approved delivery fields
    Then only shipment X and its necessary fields are returned
    And the service does not expose shipment Y

  Scenario: Sharing requires a verified recipient and channel
    Given an approved transfer grant specifies carrier A through the portal
    When an actor changes the destination to another email or carrier
    Then the original grant cannot authorize the changed destination
    And no protected payload is sent using that grant

  Scenario: Consent or approval claims from the caller are insufficient
    Given a request contains approved and tenant fields supplied by a client
    But the trusted registry has no current permission for that scope
    When the share enforcement point evaluates the request
    Then it denies sharing
    And no protected data is read or transferred for the denied action

  Scenario: An approved manifest cannot silently expand
    Given a manifest version allows three fields and current assigned rows
    And a later file adds purchase history and extra records
    When a worker uses the original transfer grant
    Then the content and manifest versions are revalidated
    And extra rows and fields are not transferred

  Scenario: A single-use grant is not replayed
    Given a one-time share grant is active
    When two workers try to consume the grant concurrently
    Then only one claim is accepted
    And a retry does not create an unapproved duplicate transfer

  Scenario: Data minimization removes the need for bulk export
    Given analytics needs a monthly count by province
    When the report service evaluates the sharing purpose
    Then it produces approved aggregates without raw addresses
    And it checks small-group disclosure risk as required by policy

  Scenario: Queue replay cannot use an expired business permission
    Given a contact share job was queued for carrier A
    And the shipment is later reassigned to carrier B
    When the queued job executes
    Then current assignment and recipient are checked
    And the contact is not sent to the former carrier

  Scenario: KMS access is not a business sharing grant
    Given a backend workload can unwrap a protected data key
    But the requesting actor lacks record and purpose authorization
    When the actor requests an export
    Then the application denies before transferring plaintext
    And KMS permission is not treated as a recipient approval

  Scenario: Revoking a managed link does not erase past downloads
    Given a recipient has downloaded a managed file
    When the link expires or its grant is revoked
    Then new managed access is denied
    And external copy follow-up is tracked separately
    And the system does not claim all downloaded copies disappeared

  Scenario: Restore respects current retention and sharing policy
    Given a shared export was deleted under its retention rule
    And an old backup still contains the export and an active old grant
    When the backup is restored
    Then current deletion and grant revocation decisions are reconciled
    And the export is not silently made available again

  Scenario: A public release is actually redacted
    Given a document contains confidential source content
    When an approved public version is generated
    Then prohibited content is absent from text and hidden structures
    And metadata and embedded content are checked before publication
~~~

Các kịch bản trên là **acceptance criteria mẫu**, không phải kết quả đã chạy trong project thực. Với các nguồn ngoài tầm kiểm soát như offline downloads của recipient, test phải ghi giới hạn quan sát thay vì tự khẳng định xóa thành công.

## 37. Tình huống xuyên suốt: chia sẻ dữ liệu giao vận đa tenant

### 37.1. Bối cảnh

Một nền tảng bán hàng có các thành phần:

- **Order Service:** quản lý đơn, trạng thái và customer references.
- **Delivery Contact Vault:** lưu phone/address đã phân loại và mã hóa theo thiết kế.
- **Carrier Assignment Service:** quan hệ carrier ↔ shipment ↔ tenant và hiệu lực.
- **Partner Portal/API:** điểm nhận dữ liệu cho đối tác.
- **Analytics:** báo cáo số đơn theo địa phương và kỳ.
- **Support:** xử lý case theo người được phân công.
- **DLP, KMS, Audit, Object Storage, Redis, Broker, Backup:** các cơ chế bảo vệ và bản sao trong vòng đời.

Trường dữ liệu:

~~~text
tenant_ref, order_ref, shipment_ref, delivery_status,
recipient_name, recipient_phone, delivery_address,
province_code, purchase_history, support_note,
payment_reference, integration_secret, updated_at
~~~

Các thành phần đang dùng một entity **FullOrder**. Khi carrier cần dữ liệu, một endpoint trả toàn bộ entity qua HTTPS. Dashboard analytics nhận cùng payload để “tái sử dụng API”. Một worker hàng đêm tạo CSV toàn bộ đơn cho đối tác và lưu 90 ngày, dù đội giao vận chỉ cần danh sách đơn của ngày hôm sau. DLP chỉ kiểm tra email, không kiểm tra worker API.

### 37.2. Phân tích khoảng hở

| Khoảng hở | Rủi ro | Biện pháp |
| --- | --- | --- |
| **FullOrder cho mọi consumer** | Over-sharing, tăng plaintext trong memory/log. | DTO/SQL projection theo mục đích. |
| **Không kiểm tra active assignment** | Carrier đọc contact của đơn ngoài phạm vi. | ReBAC/tenant/row authorization hiện hành. |
| **Analytics nhận raw contact** | Dữ liệu không cần chuyển sang kho BI. | Aggregate/province_code từ nguồn được duyệt. |
| **Worker tạo toàn bộ CSV** | Volume lớn, bản sao sống lâu, link có thể bị forward. | Managed export chỉ khi cần, field/row allowlist và expiry. |
| **90 ngày không căn cứ** | Over-retention của export tạm. | Lịch giữ gắn purpose/asset, duyệt với owner. |
| **DLP chỉ ở email** | API/portal/cloud path không được kiểm tra. | Egress PEP và coverage map theo channel. |
| **Dùng HTTPS làm lý do đủ an toàn** | Recipient đã nhận toàn bộ dữ liệu và có thể lưu. | Purpose/contract/minimization/recipient access. |
| **Không copy registry** | Khó biết ai đã nhận, file/versions ở đâu. | Transfer receipt, object lineage, downstream owner. |
| **Không quản lý queue/retry** | Grant stale có thể gửi sau khi carrier đổi. | Idempotency + current policy tại execution. |

### 37.3. Thiết kế mục tiêu

**Customer Status API**

~~~json
{
  "order_ref": "ORD-DEMO-042",
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T08:00:00Z"
}
~~~

**Carrier Contact Workflow** chỉ dùng contact khi active assignment và purpose hợp lệ; có thể trả dữ liệu tối thiểu qua API recipient-scoped hoặc **gọi người nhận qua service** mà không đưa full phone cho nhân viên nếu không cần.

**Analytics Workflow** chỉ xử lý approved aggregate theo province/time, có small-group checks và không có contact decrypt permission.

**Partner Export Workflow** tạo manifest immutable của đơn/fields cần, kiểm tra classification và volume, cấp recipient-scoped grant, dùng managed portal hoặc API, ghi receipt và xử lý copy lifecycle.

### 37.4. Một luồng end-to-end

~~~mermaid
sequenceDiagram
    actor U as Authorized operator
    participant P as Policy/assignment registry
    participant G as Sharing grant registry
    participant S as Minimal export service
    participant D as DLP/recipient gateway
    participant C as Verified carrier
    participant A as Safe audit/copy ledger
    U->>P: Request approved shipment share
    P->>P: Verify tenant, purpose, assignment and fields
    P-->>G: Scoped decision and immutable manifest
    G-->>U: Short-lived operation grant reference
    U->>S: Execute share with verified identity
    S->>G: Atomic claim of the grant
    G-->>S: Claim accepted
    S->>P: Revalidate current rows, purpose and recipient
    P-->>S: Current authorized scope
    S->>S: Build minimum fields; never full entity
    S->>D: Approved recipient/channel transfer
    D->>D: DLP and contract checks
    D->>C: Only approved fields and rows over secure channel
    C-->>D: Managed receipt
    D-->>S: Transfer outcome
    S->>A: Record metadata, recipient and copy lifecycle
    S->>G: Finalize grant and outcome
~~~

**Mô hình logic:** kiểm tra current state và chuyển dữ liệu không tự tạo transaction toàn cục. Cần idempotency/reconciliation; audit chỉ ghi metadata. DLP vendor có thể không biết từng row, nên **export service bắt buộc enforce row/field policy** trước khi gửi.

### 37.5. Các biến thể phải xử lý

| Biến thể | Kết quả |
| --- | --- |
| Carrier đổi từ A sang B ngay trước gửi. | Revalidate; không gửi row cũ cho A. |
| Đối tác đề nghị thêm purchase_history. | New purpose/contract review, không tự mở field. |
| DLP phát hiện contact trong payload đúng purpose. | Kiểm tra managed flow/scope; không tắt DLP toàn kênh. |
| KMS key bị thu hồi. | Không bypass bằng key hardcode; safe fallback. |
| Recipient đã tải file khi link bị revoke. | Ngừng access mới, theo dõi downstream obligations. |
| File tạm đã xóa nhưng còn object version. | Deletion job phải xử lý versions theo schedule. |
| Backup phục hồi file cũ và grant cũ. | Reconcile deletion/policy trước khi mở truy cập. |
| Một support agent muốn xem toàn bộ addresses. | Cần scoped case/purpose và quyền reveal/export riêng; role support không đủ. |

### 37.6. Điểm học chính

Kiến trúc tốt không giải quyết chia sẻ bằng cách **“cho mọi hệ thống đọc FullOrder qua TLS”**. Nó tạo **data products và contracts theo mục đích**, giới hạn row/field ở nguồn, duy trì sự thật về recipient/assignment ở thời điểm egress, và quản lý các bản sao sau khi ra khỏi nguồn.

## 38. Bài tập thực hành: Share data cho nền tảng đặt lịch đa tenant

### 38.1. Đề bài

Một hệ thống đặt lịch lưu:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_status, appointment_time, location_code,
contact_email, contact_phone, free_text_note,
payment_reference, assigned_support_case_ref,
created_at, completed_at, asset_version
~~~

Hệ thống có:

- **Booking API:** trả thông tin lịch cho khách đã xác thực.
- **Notification Service:** nhắc lịch bằng email hoặc SMS theo kênh và điều kiện xử lý được duyệt.
- **Support System:** nhân viên xử lý case được phân công.
- **Analytics:** báo cáo theo location_code/tuần.
- **Venue Partner:** cơ sở có thể cần danh sách lịch ngày hôm sau.
- **Object Export:** tạo bản CSV tạm, có file versioning/backup.
- **DLP, KMS, API Gateway, Redis, Message Broker, Audit:** những lớp hạ tầng liên quan.

**Yêu cầu mới:** một cơ sở B muốn nhận danh sách lịch trước mỗi ca. Đội kỹ thuật đề xuất:

~~~text
1. Trả FullAppointment qua API cho tất cả service vì dễ tái sử dụng.
2. Dùng role PARTNER_READ để đọc mọi appointment cùng tenant.
3. Xuất CSV có email, phone, free_text_note và payment_reference.
4. Gửi email CSV tới toàn domain của cơ sở, link không expiry.
5. Cho DLP allowlist toàn domain để khỏi bị chặn hàng ngày.
6. Dùng mã hóa ở bucket để tuyên bố file export đã an toàn.
7. Đặt job vào queue với toàn bộ plaintext để retry nhanh.
8. Không cần log riêng vì gateway đã ghi HTTP 200.
9. Thu hồi link cuối ca và coi như mọi bản sao đã được xóa.
10. Khi restore backup, bật lại grants cũ cho worker chạy tiếp.
~~~

### 38.2. Yêu cầu người học

1. Xác định những **dữ liệu và luồng** cần đưa vào data map, gồm database, cache, logs, queue/DLQ, file versions, partner và backup.
2. Lập **purpose-to-field matrix** cho Booking, Notification Email, Notification SMS, Support, Analytics và Venue Partner.
3. Nêu **ít nhất mười** rủi ro trong đề xuất, phân biệt **over-sharing, object authorization, DLP bypass, retention, copy lifecycle và incident evidence**.
4. Chọn **data contract** cho venue chỉ gồm trường và appointment thuộc quyền xử lý trong khung thời gian hợp lệ.
5. Đề xuất **API/SQL projection** để không load toàn bộ contact/payment data cho các use case không cần.
6. Thiết kế **recipient registry** cho venue với verified identity, allowed channel, purpose, owner, retention và onward sharing.
7. Giải thích vì sao **role PARTNER_READ** không thể thay relation/assignment theo appointment.
8. Thiết kế **one-time hoặc short-lived grant** gắn actor/workload, tenant, asset/version, field/row manifest, recipient, action, channel, TTL và usage.
9. Vẽ **PDP/PEP data flow**, chỉ rõ nơi kiểm tra trước decrypt, trước export và tại gateway.
10. Đưa ra hai phương án **không cần xuất raw CSV**: partner API scoped theo appointment hoặc portal chỉ xem trạng thái cần thiết.
11. Chọn **masking/aggregation/tokenization** cho ít nhất ba use case không cần plaintext đầy đủ.
12. Mô tả **KMS encrypt/decrypt permission** theo workload và nguy cơ khi cấp full decrypt cho BI.
13. Xác định **DLP policy** và cách xử lý một false positive thật, không dùng domain-wide allowlist.
14. Thiết kế **retry/idempotency** khi portal nhận file nhưng không trả acknowledgment.
15. Lập kế hoạch khi **appointment chuyển venue** giữa thời điểm approval và transfer.
16. Thiết kế **copy registry** cho export, versions, queue, partner download, audit và deletion job.
17. Phân biệt **link expiry, revocation, managed file deletion và recipient deletion acknowledgment**.
18. Đưa ra cách **restore reconciliation** để không hồi sinh dữ liệu đã xóa hoặc quyền hết hạn.
19. Viết **ít nhất mười hai test cases**: wrong tenant, wrong venue, unknown field, recipient change, replay, audit leak, DLP/KMS unavailable, backup restore và unscannable content.
20. Thiết kế dashboard đo **field contract compliance, current assignment checks, recipient verification, active grants, transfer reconciliation, copy retention coverage và unobserved paths**.
21. Đề xuất **quy trình thay đổi schema** khi xuất hiện trường nhạy cảm mới trong AppointmentEntity.
22. Giải thích vì sao **source consent/purpose và bên nhận** cần được đánh giá theo bối cảnh, không mặc định một checkbox là quyền share vô hạn.

### 38.3. Gợi ý mapping

| Use case | Dữ liệu tối thiểu | Cần raw contact? |
| --- | --- | --- |
| **Booking Status** | appointment_ref, time, status của lịch thuộc quyền. | **Không**. |
| **Email Reminder** | appointment_ref, time và email cho kênh đã chọn. | **Có điều kiện** trong service; UI không nhất thiết xem full. |
| **SMS Reminder** | appointment_ref, time và phone khi dùng SMS. | **Có điều kiện** trong service; không cần email. |
| **Support Case** | case_ref, status, masked contact hoặc field phục vụ case. | Có thể cần **scoped reveal**, không bulk. |
| **Analytics** | location_code, week, count. | **Không**, dùng aggregate và kiểm tra nhóm nhỏ. |
| **Venue Schedule** | appointment_ref/time/service và thông tin thực sự cần vận hành theo contract. | **Chỉ khi có justification cụ thể**, không mặc định cả email/phone. |
| **Payment Adapter** | Approved payment_reference/data contract. | Không tự cần free_text_note/contact ngoài mục đích thanh toán. |

### 38.4. Đầu ra kỳ vọng

Người học nên nộp **một policy/data contract YAML**, **một sơ đồ luồng**, **SQL/DTO projection**, **request/receipt JSON**, **state machine grant**, **ma trận test**, **lịch retention cho managed copies** và **một runbook xử lý nếu file bị gửi sai recipient**.

**Một phương án đạt** không chỉ chứng minh file đã được mã hóa hoặc kết nối HTTPS: nó chỉ ra **trường nào bị loại ngay từ nguồn, ai có quyền nhận từng record, grant được sử dụng mấy lần, bản sao ở đâu và khi nào ngừng sử dụng/xóa**.

## 39. Những anti-pattern thường gặp khi Share data

| Anti-pattern | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| “Có quyền SELECT thì được export”. | Nhầm read permission với egress permission. | Separate view/export/share actions và policy. |
| “Có role PARTNER_READ thì đọc mọi đơn”. | Cross-tenant, BOLA và dữ liệu ngoài assignment. | ReBAC/row/tenant/field checks. |
| Dùng **SELECT *** rồi ẩn field sau serialize. | Dữ liệu thừa vào memory, cache, log. | Query/DTO projection tại nguồn. |
| Gửi full customer entity cho event bus. | Nhiều consumer/DLQ nhận PII không cần. | Purpose-specific minimal event contract. |
| Cho tất cả đối tác cùng một export. | Mất recipient/assignment scope. | Per-recipient projection và data contract. |
| Domain allowlist được coi là recipient identity. | Email forwarding/account không được kiểm soát. | Verified recipient and channel. |
| Cho recipient tự truyền arbitrary URL. | Có thể gửi ra endpoint không được duyệt. | Registry, endpoint validation và network policy. |
| Một approval không expiry. | Permanent access/bulk export. | JIT/bounded grant và review triggers. |
| Approval cũ áp mọi version mới. | Trường/record mới bị chia sẻ ngoài scope. | Version binding, immutable manifest, revalidation. |
| Chỉ ẩn nút Share trên frontend. | API/worker vẫn chạy được. | Backend PEP và security tests. |
| Tin **approved=true** do client gửi. | Approval giả, bypass quyền. | Trusted approval registry. |
| Dùng **KMS decrypt permission** làm business permission. | Workload có key gửi data bất kỳ. | Actor/tenant/object/field/purpose policy độc lập. |
| TDE được coi là chặn data export. | DB reader có quyền vẫn lấy plaintext. | Least privilege và egress controls. |
| TLS được coi là kiểm soát bên nhận dùng dữ liệu. | Recipient vẫn lưu/chia sẻ thừa. | Data contract, purpose và retention. |
| “Encrypted export” được hạ thành Public. | Recipient có key vẫn đọc nội dung. | Giữ classification theo impact và khả năng decrypt. |
| Hash thẳng phone rồi coi không nhận diện. | Có thể đoán/khôi phục qua dictionary/links. | Threat assessment, keyed index khi cần, giảm data. |
| DLP chỉ chạy email, API worker được miễn. | Shadow egress không kiểm soát. | PEP inventory theo từng channel. |
| Tắt DLP rule khi có false positive. | False negatives và leak thực. | Tuning có regression, suppression hẹp. |
| File không scan được được coi là safe. | Nội dung ẩn/encrypted/unknown đi qua. | UNKNOWN/hold và trusted scanning. |
| CSV có mọi field vì “để đối tác dự phòng”. | Over-sharing và over-retention. | Purpose-to-field mapping. |
| Chỉ xóa link, không xóa object versions. | Bản file còn trong managed storage. | Deletion rule cho object, versions, index và backup. |
| Revoke link được coi là xóa offline copy. | Báo cáo sai hậu quả. | Downstream ownership/evidence theo contract. |
| Gửi file rồi không ghi recipient/manifest. | Không biết dữ liệu nào đã rời nguồn. | Copy registry, receipt và audit. |
| Audit ghi raw phone hoặc full CSV. | Tạo kho PII thứ hai. | Metadata-only audit, retention riêng. |
| Quarantine/case ticket lưu file nhạy cảm vô hạn. | Lộ qua hệ kiểm soát yếu hơn. | Review link có quyền và deletion schedule. |
| Queue chứa raw contact cho retry. | Replay sau khi purpose/recipient đổi. | Queue reference, runtime reauthorization. |
| Retry ngay khi network timeout. | Duplicate transfer, nhiều bản copy. | Idempotency và outcome reconciliation. |
| Không kiểm tra manifest sau approval. | Extra fields/rows lọt ra ngoài. | Immutable manifest/version + PEP checks. |
| Chỉ có API role, thiếu per-object authorization. | IDOR/BOLA. | Trusted tenant/assignment policy. |
| BI dashboard cho phép export underlying data. | Người xem aggregate tải raw records. | Separate export permission/small-group controls. |
| Chỉ che PDF bằng hình chữ nhật đen. | Text/OCR/metadata có thể còn. | Redaction thật và verify hidden content. |
| Xóa KEK dùng chung để xóa một user. | Phá khả năng giải mã dữ liệu hợp lệ khác. | Key hierarchy và deletion scope review. |
| Restore backup mà không reconcile grants. | Stale access/file/data sống lại. | Current policy/deletion ledger checks. |
| Legal hold được coi là quyền chia sẻ. | Data giữ lại bị dùng sai purpose. | Hold khác authorization. |
| Backup/test dùng plaintext production vì tiện. | Dữ liệu thật lan rộng sang staging. | Synthetic fixtures, test keys riêng. |
| Không kiểm soát region hoặc bên nhận tiếp theo. | Contract/trách nhiệm/lifecycle không rõ. | Recipient registry, onward transfer review. |
| Đo “số file đã gửi” thay security KPI. | Bỏ qua unauthorized scope và copy. | Contract compliance, recipient verification, retention. |
| Tuyên bố không thể có breach vì “100% TLS”. | Nhầm transport security với purpose/recipient security. | Defense-in-depth, data minimization và test. |

## 40. Checklist triển khai Share data theo vòng đời

### A. Purpose, classification và necessity

1. **Mục đích đã xác lập chưa?** Người nhận có cần đúng dữ liệu này cho nhiệm vụ hiện tại?
2. **Asset/data owner đã rõ chưa?** Có inventory và data map cho nguồn/đích?
3. **Nhãn được xác minh chưa?** Unknown/unlabeled không tự thành Public?
4. **Tác động cộng gộp đã xét chưa?** Volume, linkability, small groups và free-text?
5. **Có thể bỏ field/row không?** Không giữ “để tiện sau này”.
6. **Có thể dùng derived/masked/aggregate/token thay raw không?**
7. **Có thể thực hiện hành động ở nguồn không?** Không cần gửi plaintext cho caller?
8. **Purpose/processing conditions còn hiệu lực chưa?** Không dùng approval đã hết căn cứ?

### B. Identity, recipient và quyền

9. **Requester/workload được xác thực tin cậy chưa?** Không tin claim tự khai?
10. **Tenant và từng object được authorize chưa?** Không chỉ dựa vào role hoặc ID?
11. **Field set được duyệt chưa?** Không tự kế thừa field mới từ entity?
12. **Recipient identity được xác minh chưa?** Không chỉ suffix email/domain?
13. **Action được phân biệt chưa?** Read/masked/decrypt/export/share/onward/public release?
14. **Channel có phù hợp contract chưa?** Portal/API/email/USB không tự tương đương?
15. **Đối tác có trách nhiệm onward sharing và retention rõ chưa?**
16. **Có cần reviewer/SoD không?** Nếu high-impact, requester không tự duyệt?
17. **Có hard prohibition/incident đang xử lý không?** Không exception để vượt cấm?

### C. Enforcement và protection

18. **PDP/PEP đặt ở đúng ranh giới chưa?** Quyền được kiểm tra trước query/decrypt/egress?
19. **SQL/DTO có chỉ lấy field/row cần không?** Không SELECT * rồi che ở UI?
20. **Manifest và schema có version bất biến không?** Đổi nội dung phải đánh giá lại?
21. **Grant có TTL, usage/volume cap, actor/recipient/purpose binding không?**
22. **Atomic claim và idempotency có được kiểm chứng không?** Không double transfer?
23. **Có revalidate assignment/policy ngay trước egress không?** TOCTOU/replay được xử lý?
24. **TLS và endpoint identity verification có bật đúng không?** Không skip verify?
25. **At-rest encryption và decrypt permission có scope phù hợp không?**
26. **DLP kiểm soát đúng kênh và loại nội dung không?** Kênh unscannable được ghi coverage gap?
27. **File export/object ACL có bảo vệ không?** Không public link, object versions được quản trị?
28. **CSV/PDF/spreadsheet có loại hidden data/metadata và formula risk chưa?**
29. **Logs/APM/cache/queue có tránh raw payload không?** Test bằng synthetic marker?
30. **Có safe fallback khi KMS/policy/DLP/recipient/audit lỗi không?** Không fail-open?

### D. Lifecycle và bằng chứng

31. **Copy registry có source, recipient, version, owner và copy type không?**
32. **Có retention riêng cho export, event, audit, backup và recipient copy không?**
33. **Grant expiry được phân biệt với file deletion chưa?**
34. **Revoke có ngừng future transfer/retry không?** Không hứa lấy lại offline copy?
35. **Downstream request/ack và giới hạn xác minh đã được định nghĩa chưa?**
36. **Restore có reconcile current deletion/purpose/permissions không?**
37. **Data quality/correction propagation có kiểm soát không?** Không tạo full export mới khi chỉ cần một field sửa?
38. **Audit có phân biệt Requested, Approved, Claimed, Accepted và Deleted không?**
39. **Incident/runbook có xử lý wrong-recipient và evidence tối thiểu không?**
40. **KPI có mẫu số/coverage và trạng thái UNKNOWN không?** Không tự ghi 100% khi không quan sát đủ?
41. **Test có cả deny side effects, replay, cross-tenant, wrong field và backup restore không?**
42. **Thay partner/schema/region/purpose có review triggers không?** Không tự mở rộng contract?

## 41. Tổng kết

Trong **Data lifecycle**, **Share data** không chỉ là thao tác chuyển một file hoặc trả JSON; nó là **quyết định trao quyền truy cập và có thể tạo thêm các bản sao dữ liệu**. Mỗi lần chia sẻ nên bắt đầu bằng **purpose và necessity**, tiếp theo là **classification, scope field/row/tenant, recipient identity, action và channel**, rồi mới đến **authorization, masking/redaction, encryption, DLP, transfer và audit**.

Nguyên tắc có hiệu quả nhất thường là **không chuyển dữ liệu không cần**. Một dashboard chỉ cần count theo tỉnh không nên nhận raw address; một API status không nên load full customer entity; một service liên hệ có thể thực hiện hành động được duyệt mà không trả số điện thoại cho người yêu cầu. Với dữ liệu buộc phải chia sẻ, hãy dùng **data contract có owner, policy thực thi ở backend, grant có phạm vi/expiry, version binding, revalidation và giới hạn số lượng**, không dựa vào quyền đọc nguồn hoặc một cờ phê duyệt chung.

Chia sẻ tạo ra **trách nhiệm sau egress**: bản copy của đối tác, event, file export, cache, log, analytics derivative, object versions và backup đều có **lịch giữ, quyền, đường xóa và mức bằng chứng riêng**. **Thu hồi token/link không tự xóa bản đã tải**, encryption không thay purpose limitation, và một transfer được Approve không có nghĩa đã được Deliver hay Delete.

Vì vậy, trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, một thiết kế Share data đạt yêu cầu khi chứng minh được **đúng dữ liệu tối thiểu đã tới đúng người nhận qua kênh hợp lệ, những yêu cầu khác bị chặn, hành động được ghi nhận trung thực và các bản sao có vòng đời được quản trị** — kể cả lúc thay quyền, retry, xảy ra sự cố, hết retention hoặc khôi phục backup.
