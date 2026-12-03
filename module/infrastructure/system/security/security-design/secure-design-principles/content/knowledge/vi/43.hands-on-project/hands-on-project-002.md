# Đánh dấu asset và trust boundary

## Mục tiêu và sản phẩm đầu ra

Bài thực hành tổng hợp này hướng dẫn người học **đánh dấu tài sản (asset) và ranh giới tin cậy (trust boundary)** trên một kiến trúc hệ thống trước khi ra quyết định bảo mật. Đây không phải bài tập “khoanh vùng các máy chủ nội bộ”: mục tiêu là chỉ ra **giá trị cần bảo vệ**, **ai kiểm soát từng thành phần**, **dữ liệu và quyền đi qua những miền tin cậy nào**, và **điểm nào phải xác thực, phân quyền, kiểm tra đầu vào hoặc xử lý lỗi theo hướng bảo vệ**.

Sau khi hoàn thành, người học có thể:

1. Kiểm kê tài sản dữ liệu, danh tính, khóa, quyền và khả năng vận hành; phân loại theo **confidentiality, integrity, availability** và hậu quả nếu bị xâm phạm.
2. Vẽ sơ đồ luồng dữ liệu (DFD) xác định actor, process, data store, data flow và **trust boundary**; tách nguồn ngoài, đường nội bộ, luồng bất đồng bộ và control plane.
3. Đánh dấu **điểm ra quyết định tin cậy**: nơi dữ liệu từ nguồn kém tin cậy được chuyển thành input có thẩm quyền hoặc quyền thực thi.
4. Liên kết từng boundary với tác nhân đe dọa, trust assumptions, security invariants và yêu cầu phòng vệ theo **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và fail-safe**.
5. Tạo danh sách finding có mức ưu tiên, chủ sở hữu, biện pháp kiểm soát và **negative test** chứng minh không có đường bỏ qua ranh giới.
6. Nộp được một gói tài liệu review: **asset register, annotated DFD, trust-boundary register, risk/control mapping, test plan và decision record**.

**Tình huống xuyên suốt:** một nền tảng học tập SaaS nhiều tenant với người học, giảng viên, quản trị viên, dịch vụ xuất dữ liệu, lưu trữ tệp, message broker và đối tác thanh toán. Mọi tài khoản, tên hệ thống và địa chỉ trong bài đều là ví dụ giả lập. Không cần dùng dữ liệu người dùng thật hoặc truy cập dịch vụ bên ngoài.

## 1. Vì sao phải đánh dấu trước khi chọn công cụ bảo mật?

Một sơ đồ kiến trúc thường cho thấy `Browser → API Gateway → Service → Database`. Sơ đồ đó chưa trả lời:

- Thông tin nào có giá trị nhất: mật khẩu, báo cáo học tập, thông tin thanh toán, khóa ký hay quyền quản trị?
- Ai điều khiển dữ liệu ở mỗi bước? Một trường `tenant_id` từ client có đáng tin bằng owner được lưu trong database không?
- Gateway xác thực người dùng nhưng **dịch vụ sau gateway có tự kiểm tra quyền trên tài nguyên** không?
- Một job đến từ broker có được phép dùng service account đọc mọi tenant không?
- Nếu webhook có chữ ký hợp lệ, điều đó có chứng minh yêu cầu hoàn tiền được phép áp dụng cho đơn hàng này không?
- Nếu policy service bị timeout, hệ thống từ chối thao tác nhạy cảm hay tự cho phép?
- Dữ liệu được lưu ở bucket private nhưng URL tải có thể bị dùng lại sau khi quyền bị thu hồi không?

Đánh dấu asset giúp xác định **điều cần bảo vệ và hậu quả**, còn đánh dấu boundary giúp xác định **nơi niềm tin phải được thiết lập lại**.

**Asset ≠ component.** Database là một component; thông tin học viên, quan hệ tenant–owner, quyền ghi điểm và khả năng khôi phục dữ liệu mới là những asset cụ thể cần bảo vệ. Một service có thể chứa nhiều asset; một asset có thể xuất hiện ở nhiều service, log, cache hoặc bản sao.

**Trust boundary ≠ tường lửa.** Ranh giới có thể nằm giữa hai tiến trình cùng máy, giữa các bước xử lý một message, giữa hai tenant cùng database, hoặc giữa code ứng dụng và control plane mà một nhóm quản trị khác sở hữu.

## 2. Đầu vào của bài thực hành: hệ thống giả định EduFlow

### 2.1. Bối cảnh nghiệp vụ

EduFlow phục vụ các trường học và tổ chức đào tạo. Mỗi tổ chức là một `tenant` độc lập.

| Vai trò | Thao tác hợp lệ |
| --- | --- |
| **Learner** | Xem khóa học, nộp bài, xem kết quả của bản thân, tải chứng nhận được cấp |
| **Instructor** | Quản lý nội dung/lớp được phân công, chấm điểm học viên thuộc lớp mình |
| **Tenant Admin** | Quản lý tài khoản, vai trò và báo cáo trong tenant của mình |
| **Platform Operator** | Vận hành hạ tầng theo quyền chuyên biệt; không mặc nhiên được đọc dữ liệu học viên |
| **Payment Provider** | Gửi xác nhận thanh toán/hoàn tiền đã xác thực cho đơn hàng |
| **Scheduled Worker** | Xử lý export, gửi notification, cấp quyền học sau settlement |
| **External Attacker** | Gửi request và payload không được phép; có thể nắm ID hoặc token bị lộ theo từng kịch bản |

Hệ thống có những chức năng quan trọng:

1. Người học gửi bài tập có file đính kèm.
2. Giảng viên xem/chấm bài trong lớp được phân công.
3. Admin xuất báo cáo tiến độ học tập của tenant.
4. Payment Provider gửi webhook khi thanh toán thành công để kích hoạt gói khóa học.
5. Worker xử lý export rồi ghi tệp vào Object Storage và phát URL tải có thời hạn.
6. CI/CD triển khai service, truy cập registry và secrets theo phạm vi hẹp.

### 2.2. Thành phần triển khai ban đầu

| ID | Thành phần | Vai trò kỹ thuật |
| --- | --- | --- |
| `P1` | Browser/Mobile Client | Nhận input và hiển thị dữ liệu; thuộc thiết bị người dùng |
| `P2` | CDN/WAF/API Gateway | TLS termination, định tuyến, một số lọc và quota |
| `P3` | Identity Provider (IdP) | Xác thực principal, phát token |
| `P4` | Course API | Truy vấn lớp, ghi điểm, upload metadata |
| `P5` | Admin/Export API | Quản lý vai trò, nhận yêu cầu xuất dữ liệu |
| `P6` | Billing API / Webhook Handler | Kiểm tra webhook và trạng thái thanh toán |
| `P7` | Message Broker | Vận chuyển các job và domain events |
| `P8` | Export Worker | Tạo tệp báo cáo và cập nhật job |
| `P9` | Entitlement Worker | Cấp/thu hồi quyền học từ event thanh toán |
| `P10` | Audit Collector | Thu nhận audit và gửi tới kho truy vấn bảo vệ |
| `D1` | Primary Database | Hồ sơ người học, owner, tenant, lớp, điểm và quyền |
| `D2` | Object Storage | File bài tập, tệp xuất, chứng nhận |
| `D3` | Secrets/Key Management | Bí mật service, khóa ký, cấu hình trust roots |
| `D4` | Audit Storage | Bằng chứng hành động nhạy cảm, có retention |
| `E1` | Payment Provider | Hệ thống bên ngoài do đối tác kiểm soát |
| `C1` | CI/CD Runner + Registry | Build/phát hành artifact, tạo quyền deploy |
| `C2` | Cloud Control Plane | Quản lý IAM, mạng, cấu hình runtime và production |

**Giả định phải kiểm chứng:** mỗi service có workload identity riêng, mọi object mang owner/tenant, broker hỗ trợ ACL, và production có network policy. Đừng coi các giả định này đã đúng chỉ vì tài liệu nói vậy; đây là đầu vào để xác minh.

### 2.3. Sơ đồ DFD ban đầu chưa gắn bảo vệ

```mermaid
flowchart LR
    U["Learner / Instructor / Admin"] --> G["API Gateway"]
    G --> C["Course API"]
    G --> A["Admin/Export API"]
    ID["External IdP"] --> G
    C --> DB[("Primary DB")]
    C --> OBJ[("Object Storage")]
    A --> DB
    A --> Q[("Message Broker")]
    Q --> W["Export Worker"]
    W --> DB
    W --> OBJ
    PAY["Payment Provider"] --> B["Billing Webhook"]
    B --> DB
    B --> Q
    Q --> E["Entitlement Worker"]
    E --> DB
    C --> LOG["Audit Collector"]
    A --> LOG
    W --> LOG
    E --> LOG
    LOG --> AUD[("Audit Storage")]
```

Sơ đồ mô tả **luồng chức năng** chứ chưa bảo đảm mỗi cạnh an toàn. Nhiệm vụ của người học là bổ sung asset, nguồn tin cậy, trust boundary và những chỗ bắt buộc có kiểm soát.

## 3. Phân biệt asset, entry point, process, data store và boundary

### 3.1. Asset: thứ có giá trị bảo mật

Trong bài này, asset có thể là:

- **Dữ liệu:** bài nộp, điểm, hồ sơ học viên, báo cáo xuất, metadata thanh toán, audit.
- **Danh tính và quyền:** principal, session/token, quan hệ owner/tenant, role, service account, quyền ký.
- **Khóa và bí mật:** access token, private signing key, webhook secret, DB credentials.
- **Khả năng thực thi:** quyền cập nhật điểm, cấp vai trò admin, xuất dữ liệu, deploy production.
- **Tính sẵn sàng:** API nhận bài, hệ thống chấm điểm, queue/worker, phục hồi audit.
- **Danh tiếng và trách nhiệm:** chứng cứ về ai đã sửa điểm/cấp quyền, khả năng chứng minh tính toàn vẹn kết quả học tập.

Không chỉ asset có dữ liệu cá nhân mới quan trọng. Ví dụ, **quyền deploy production** là asset có tác động nghiêm trọng tới tính toàn vẹn dù không phải một bảng dữ liệu.

### 3.2. Process và data store không phải bản thân trust boundary

Một process xử lý hoặc biến đổi dữ liệu; data store lưu dữ liệu. Cả hai có thể là thành phần **thuộc miền tin cậy khác nhau**, nhưng đường phân chia cần được xác định bằng **quyền kiểm soát, mức xác thực, chính sách bảo mật và khả năng thay đổi dữ liệu**.

Ví dụ:

- Browser của người dùng là miền không được kiểm soát bởi backend.
- Gateway do đội Platform quản lý, nhưng Course API vẫn phải kiểm tra quyền theo resource.
- Broker nằm trong mạng riêng nhưng producer khác được publish vào topic có thể làm nguồn sự kiện không đáng tin.
- Một Worker có quyền đọc Object Storage có thể bị lợi dụng làm kênh xuất dữ liệu xuyên tenant.
- CI Runner chạy code từ pull request bên ngoài không được coi như release builder có khóa ký production.

### 3.3. Trust boundary xuất hiện ở đâu?

Một boundary tồn tại khi dữ liệu/quyền chuyển từ miền có **chủ sở hữu, mức bảo đảm hoặc cơ chế phân quyền** khác sang miền cần tin nó để tạo side effect.

Ví dụ:

| Biên | Bên gửi | Bên nhận | Vì sao là ranh giới? |
| --- | --- | --- | --- |
| `TB-01` | Client không đáng tin | Gateway/API | Client tự điều khiển request, ID, payload |
| `TB-02` | IdP bên ngoài | API | Token phải kiểm chứng issuer/audience/expiry và claim |
| `TB-03` | Gateway | Course/Admin API | Danh tính được truyền tiếp, có nguy cơ direct-origin/bypass |
| `TB-04` | API | Database + owner ACL | Application định thay đổi state có thẩm quyền |
| `TB-05` | Producer | Broker → Consumer | Message có thể đến từ nguồn khác, bị lặp hoặc trễ |
| `TB-06` | Payment Provider | Billing Webhook | Đối tác ngoài gửi tuyên bố về tiền |
| `TB-07` | Worker | Object Storage | Một service identity tiếp cận nhiều object/tenant |
| `TB-08` | API/Worker | Audit Pipeline | Bằng chứng cần tin cậy và quyền append/read riêng |
| `TB-09` | PR/Dependency | CI/CD + Registry | Code không tin cậy có nguy cơ tiếp cận secret phát hành |
| `TB-10` | Application plane | Cloud Control Plane | Quyền sửa IAM/network có thể vô hiệu bảo vệ khác |

Không nhất thiết có đúng mười boundary ở hệ thống thật. Đây là danh sách gợi ý để người học bắt đầu, sau đó cần chứng minh **phạm vi và thứ tự của các biên** theo triển khai.

## 4. Chuẩn bị công cụ và cách làm không phụ thuộc nền tảng

### 4.1. Dụng cụ tối thiểu

Có thể dùng giấy, công cụ vẽ DFD, Mermaid, Markdown, bảng tính hoặc một file ghi chú. Không cần kết nối vào môi trường production.

Tạo sáu sản phẩm trong **bộ hồ sơ bài thực hành**:

1. **Asset register**: danh sách tài sản với owner, giá trị, mức nhạy cảm, nơi tồn tại và quyền liên quan.
2. **Annotated DFD**: sơ đồ có ID luồng, data store, trust boundaries và điểm enforcement.
3. **Boundary register**: bảng mỗi biên với source/destination, giả định và control cần có.
4. **Threat-to-control mapping**: kịch bản tấn công, invariant, preventive/detective controls.
5. **Verification plan**: negative tests, fault injection, kết quả mong đợi và evidence.
6. **Decision record**: rủi ro còn lại, findings, người chịu trách nhiệm, tiêu chí kết thúc.

### 4.2. Ký hiệu nhất quán

| Ký hiệu | Nghĩa | Ví dụ |
| --- | --- | --- |
| `A-xx` | Asset | `A-03: student grades` |
| `P-xx` | Process | `P-04: Course API` |
| `D-xx` | Data store | `D-02: object storage` |
| `F-xx` | Data flow | `F-07: export job message` |
| `TB-xx` | Trust boundary | `TB-05: broker → worker` |
| `C-xx` | Security control | `C-04: authorize resource owner` |
| `R-xx` | Risk/finding | `R-02: cross-tenant export` |
| `T-xx` | Verification test | `T-04: forged tenant ID denied` |

Các mã chỉ là cách tổ chức bài làm; **ID có nghĩa trong phạm vi bài**, không là tiêu chuẩn bắt buộc.

### 4.3. Quy tắc nguồn thông tin

Đối với bài tập, các giả định về quyền/luồng chưa có bằng chứng phải được đánh dấu `UNKNOWN` hoặc `TO_VERIFY`. Không tự điền `PASS` vì tên service là “secure”, nằm sau WAF hoặc chạy ở private subnet.

Nếu làm trên hệ thống có thật, chỉ ghi kiến trúc/metadata đủ cho review, không đưa token, mật khẩu, khóa riêng, dữ liệu học viên hay thông tin thanh toán thô vào sơ đồ và báo cáo.

## 5. Bước 1 — Kiểm kê và ưu tiên asset

### 5.1. Tìm asset theo câu hỏi nghiệp vụ

Bắt đầu từ hai câu: **kết quả nào hệ thống cần bảo đảm** và **điều gì sẽ sai nếu một attacker có quyền sửa/đọc/xóa**?

Đối với EduFlow:

- Nếu lộ điểm hoặc hồ sơ học viên, confidentiality bị ảnh hưởng.
- Nếu giáo viên không phụ trách lớp sửa được điểm, integrity của kết quả học tập bị ảnh hưởng.
- Nếu mất dữ liệu bài nộp, availability và integrity bị ảnh hưởng.
- Nếu service account có thể lấy khóa ký access token, attacker có khả năng giả danh nhiều người.
- Nếu admin export dữ liệu tenant khác, mất cô lập tenant.
- Nếu Audit Storage bị xóa, điều tra và accountability bị suy giảm.

### 5.2. Mẫu asset register cần điền

| ID | Asset | Owner | C / I / A | Nơi tồn tại, bản sao | Hậu quả quan trọng | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| `A-01` | Dữ liệu điểm và bài nộp | Course Team | Cao / Cao / Trung bình | DB, object, cache, backup | Lộ/sửa kết quả | Cần đánh giá |
| `A-02` | Quan hệ tenant–owner–class | Identity/Data Owner | Trung bình / Rất cao / Cao | DB, policy cache | Truy cập xuyên tenant | Cần đánh giá |
| `A-03` | Role grant và quyền admin | IAM/Platform | Trung bình / Rất cao / Cao | DB/IdP/IAM | Nâng quyền trái phép | Cần đánh giá |
| `A-04` | Access token, private key, secrets | Security/Platform | Rất cao / Rất cao / Cao | Secret manager, runtime memory | Giả danh service/user | Cần đánh giá |
| `A-05` | Export file và URL tải | Export Team | Rất cao / Cao / Trung bình | Bucket, browser, log (nếu lỗi) | Rò rỉ hàng loạt dữ liệu | Cần đánh giá |
| `A-06` | Payment/subscription ledger | Billing Team | Cao / Rất cao / Cao | DB, broker, event store | Cấp quyền/thu tiền sai | Cần đánh giá |
| `A-07` | Audit của hành động nhạy cảm | Security/Audit Owner | Cao / Rất cao / Cao | Outbox, collector, audit store | Mất bằng chứng điều tra | Cần đánh giá |
| `A-08` | Quyền deploy và policy runtime | Platform | Cao / Rất cao / Rất cao | CI/CD, IAM, control plane | Chiếm hạ tầng và vô hiệu control | Cần đánh giá |

`C / I / A` lần lượt chỉ **Confidentiality / Integrity / Availability**. Các giá trị minh họa cần được thay bằng thang đánh giá và hậu quả đã thảo luận nếu làm trong dự án thực.

### 5.3. Tự làm: tìm asset ẩn

Không chỉ dừng ở tám dòng mẫu. Hãy tự thêm tối thiểu **năm asset** từ các vùng sau:

- Message broker và dead-letter queue.
- API key của Payment Provider.
- Danh sách user–role trong một tenant.
- Search index, cache và temporary export files.
- Backup/snapshot và khả năng restore.
- Script build, binary ký phát hành và artifact provenance.
- Quyền dùng break-glass hoặc thay đổi audit retention.

Với mỗi asset mới, nêu **ai là owner, nguồn sự thật, bản sao xuất hiện ở đâu và thao tác nào có thể làm mất giá trị của nó**.

### 5.4. Câu hỏi kiểm tra bước 1

Một học viên ghi `A-09: PostgreSQL` và `A-10: Kubernetes`. Hai dòng đó có đủ tốt chưa?

**Chưa đủ.** PostgreSQL và Kubernetes là công nghệ/thành phần. Cần chỉ ra asset cụ thể nằm trong hoặc được kiểm soát bởi chúng, ví dụ `quan hệ tenant–owner trong DB` và `khả năng sửa IAM/network policy production`. Có thể giữ component như một cột “nơi asset tồn tại”.

## 6. Bước 2 — Vẽ data flow trước khi khoanh boundary

### 6.1. Chọn các luồng có rủi ro cao

Người học phải vẽ tối thiểu bốn luồng:

| Flow | Điểm bắt đầu → kết thúc | Asset/side effect liên quan |
| --- | --- | --- |
| `F-01` | Browser → Course API → DB | Đọc điểm thuộc đúng principal/tenant |
| `F-02` | Instructor → Course API → DB | Chấm bài, sửa điểm của lớp được phân công |
| `F-03` | Tenant Admin → Export API → Queue → Worker → Storage | Tạo/tải báo cáo, xử lý job bất đồng bộ |
| `F-04` | Payment Provider → Billing → Broker → Entitlement | Xác nhận thanh toán và cấp quyền học |
| `F-05` | Git/PR → CI → Registry → Production | Quyền phát hành và thay đổi runtime |
| `F-06` | API/Worker → Audit Collector → Audit Storage | Bằng chứng hành động nhạy cảm |

Nên ghi rõ **tên dữ liệu đi trên mỗi cạnh**, không chỉ mũi tên. Ví dụ, `F-03` không phải “JSON message” chung chung mà là `export_job_id, tenant_ref, requester_ref, scope, correlation_id`.

### 6.2. DFD cần thể hiện cả đường phản hồi

Trong luồng xuất báo cáo:

1. User gửi yêu cầu với loại báo cáo và bộ lọc.
2. API xác thực, kiểm tra quyền và tạo job trong DB.
3. Message chứa tham chiếu job được đưa vào queue.
4. Worker lấy job, đối chiếu tenant/resource từ nguồn có thẩm quyền.
5. Worker đọc dữ liệu và ghi tệp vào private storage.
6. API cấp URL tải có thời hạn cho người đủ quyền.
7. User tải tệp; tầng phục vụ tệp và audit cần biết đâu là request, đâu là lượt tải đã xác nhận.

Nếu sơ đồ chỉ có mũi tên tới object storage mà không có đường **cấp URL, tải và thu hồi quyền**, người học có thể bỏ sót asset bị lộ qua một URL bearer tồn tại quá lâu.

### 6.3. Bài tập điền dòng dữ liệu

Điền bảng sau bằng cách chỉ ra **source, destination, data, business operation, authentication context và nơi authorization diễn ra**:

| ID | Source | Destination | Dữ liệu | Quyết định cần có |
| --- | --- | --- | --- | --- |
| `F-01` | Browser | Course API | `student_id`, token, request | ? |
| `F-02` | Instructor | Course API | `grade_change`, `class_id` | ? |
| `F-03` | Export API | Export Worker | `job_id`, `tenant_ref` | ? |
| `F-04` | Provider | Billing API | `transaction_ref`, trạng thái | ? |
| `F-05` | CI | Deployment | image digest, workload config | ? |
| `F-06` | API | Audit Storage | event metadata | ? |

Đừng ghi “Gateway đã auth rồi” cho mọi dòng. Hãy chỉ ra **điểm thực thi quyền** và nguồn thẩm quyền của đối tượng.

## 7. Bước 3 — Khoanh trust boundary theo quyền kiểm soát

### 7.1. Cách quyết định một biên có đáng đánh dấu

Với mỗi cạnh DFD, hỏi:

1. Hai đầu có cùng đơn vị kiểm soát và cùng **security principal** không?
2. Một bên có thể tự tạo/sửa dữ liệu trước khi bên kia sử dụng không?
3. Có thay đổi mức xác thực, ủy quyền hoặc quyền trên resource không?
4. Có vượt tenant, môi trường, vùng mạng, workload hoặc quyền quản trị không?
5. Có phụ thuộc vào bên thứ ba hoặc secret, signature, policy service không?
6. Nếu đầu vào sai, điều gì có thể xảy ra trước khi kiểm tra ở đầu nhận?
7. Có **đường bypass** khiến dữ liệu đi đến cùng nơi nhưng tránh biên được dự tính không?

Nếu bên nhận **ra quyết định tin cậy mới** dựa trên dữ liệu bên gửi, thường nên đánh dấu boundary hoặc ghi rõ vì sao đường đó đã được kiểm soát đầy đủ.

### 7.2. Boundary register cần điền

| ID | Ranh giới | Dữ liệu/quyền vượt biên | Giả định cần xác minh | Enforcement owner |
| --- | --- | --- | --- | --- |
| `TB-01` | Client → Gateway/API | Token, resource ID, payload | Không tin trường từ client | API/Identity |
| `TB-02` | IdP → API | Signed token/claims | Issuer, audience, signature, expiry, revocation policy | Identity |
| `TB-03` | Gateway → backend | Forwarded principal, headers, route | Không có direct-origin và header giả | Platform + API |
| `TB-04` | API → DB | Quyết định đọc/ghi resource | Owner/tenant/action từ nguồn có thẩm quyền | Service/Data |
| `TB-05` | Producer → broker → consumer | Event, job, correlation ID | Authenticated producer, schema, replay/ordering | Messaging + Service |
| `TB-06` | Payment Provider → Billing | Webhook và transaction status | Chữ ký/nguồn và trạng thái giao dịch | Billing |
| `TB-07` | Export Worker → Storage | Object key, upload/download scope | Credential hẹp và bucket private | Export + Platform |
| `TB-08` | Workload → Audit Store | Event và bằng chứng | Ghi append, quyền xem độc lập, retention | Security/Audit |
| `TB-09` | PR → CI/Release | Source, dependency, artifact, signing rights | Code không tin cậy không được giữ secret release | DevSecOps |
| `TB-10` | Service → Control Plane | IAM, routing, config | Chỉ principal được phép sửa và có audit | Platform/Security |

Ghi `UNKNOWN` cho giả định chưa có bằng chứng. Không dùng cùng tên “internal network” để kết luận mọi service trong đó cùng mức tin cậy.

### 7.3. Sơ đồ phân vùng minh họa

```mermaid
flowchart TB
    subgraph Z0["Miền A — thiết bị và Internet không được backend kiểm soát"]
      U["Browser / Mobile"]
      PAY["External Payment Provider"]
    end
    subgraph Z1["Miền B — Edge và Identity"]
      G["API Gateway"]
      ID["Trusted IdP / token verification"]
    end
    subgraph Z2["Miền C — Application workloads"]
      C["Course API"]
      A["Admin/Export API"]
      B["Billing API"]
      Q[("Broker")]
      W["Export Worker"]
      E["Entitlement Worker"]
    end
    subgraph Z3["Miền D — dữ liệu và bí mật với quyền riêng"]
      DB[("Tenant-aware DB")]
      OBJ[("Private Object Storage")]
      K[("Secret Manager")]
    end
    subgraph Z4["Miền E — bảo vệ chứng cứ"]
      AU[("Audit Store")]
    end
    U --> G
    PAY --> B
    ID --> G
    G --> C
    G --> A
    C --> DB
    A --> DB
    A --> Q
    B --> Q
    Q --> W
    Q --> E
    W --> OBJ
    E --> DB
    C --> AU
    A --> AU
    W --> AU
    E --> AU
    K -. "workload-scoped credentials" .-> C
    K -. "workload-scoped credentials" .-> W
```

Đây chỉ là **một cách chia miền cho bài tập**, không phải cấu hình triển khai chính thức. Một IdP bên ngoài có thể thuộc miền bên thứ ba; một audit store có thể nằm chung cloud nhưng phải tách **quyền quản trị**. Các đường qua subgraph thể hiện **ứng viên boundary**, chưa tự chứng minh chúng được bảo vệ.

### 7.4. Ranh giới logic bên trong một database chung

EduFlow dùng chung `Primary Database` cho nhiều tenant. Chỉ nhìn sơ đồ mạng, tất cả tenant nằm trong một data store. Nhưng **tenant A ↔ tenant B là ranh giới quyền dữ liệu**, ngay cả khi cùng bảng.

Ví dụ `GET /grades/{grade_id}`:

- Gateway đã xác thực learner.
- Course API đọc grade theo ID.
- Nếu API không so `grade.tenant_id` và `grade.owner_id`/quan hệ lớp với principal hiện tại, người dùng có thể thử ID của tenant khác.
- Việc DB nằm private subnet không ngăn được lỗ hổng **BOLA/IDOR**.

Đánh dấu **TB-DATA-01: principal/tenant → resource ownership** như một boundary logic tại nơi API ra quyết định truy cập dữ liệu.

## 8. Bước 4 — Ghép asset với từng boundary

### 8.1. Tạo ma trận giao nhau

Một boundary chỉ đáng ưu tiên khi ta biết **asset nào bị ảnh hưởng** và hậu quả nào có thể xảy ra nếu giả định thất bại.

| Boundary | Asset chịu ảnh hưởng | Trust assumption dễ sai | Tác động nếu thất bại |
| --- | --- | --- | --- |
| Client → Course API | `A-01` điểm, `A-02` owner/class | Tin `student_id` từ URL đủ chứng minh quyền | Lộ/sửa điểm sai lớp |
| API → Database | `A-02` quan hệ tenant, `A-03` roles | Service account DB đọc/ghi mọi tenant mà không kiểm tra resource | Truy cập hoặc nâng quyền xuyên tenant |
| Broker → Export Worker | `A-05` export, `A-07` audit | Message có `tenant_id` hợp lệ vì nằm trên topic nội bộ | Xuất dữ liệu tenant khác |
| Provider → Billing | `A-06` ledger | Webhook ID đúng nghĩa payment settled | Cấp khóa học không thanh toán hoặc trùng |
| Worker → Storage | `A-05` file và URL | Bucket private mặc nhiên bảo vệ signed URL | Lộ dữ liệu qua URL còn hiệu lực |
| PR → CI/Production | `A-04` secrets, `A-08` deploy permission | PR build có thể đọc secret release vì cùng runner | Chiếm artifact hoặc production |
| Workload → Audit | `A-07` audit | App có thể sửa/xóa event đã gửi | Xóa dấu vết lạm dụng |

### 8.2. Đánh giá rủi ro định tính

Dùng một phương pháp minh bạch:

- **Impact:** hậu quả với asset nếu bị vi phạm.
- **Exposure:** attacker có thể tiếp cận boundary từ đâu?
- **Exploit preconditions:** có cần token, role, quyền mạng, ID hoặc quyền publish?
- **Existing controls:** control nào đã chứng minh hoạt động, control nào mới là giả định?
- **Confidence:** mức chắc chắn của bằng chứng.
- **Blast radius:** sai sót ảnh hưởng một user, một tenant hay toàn nền tảng?

Không tự gán “WAF giảm rủi ro 90%” khi không có bằng chứng. **Rủi ro cao nhưng chưa có test** phải được ghi là chưa xác minh, không ép thành thấp vì số lượng control được liệt kê nhiều.


## 9. Bước 5 — Đề xuất threat scenarios bằng STRIDE

STRIDE có thể giúp kiểm tra có hệ thống sáu nhóm đe dọa: **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service và Elevation of Privilege**. Đây là công cụ gợi ý câu hỏi, không thay thế phân tích logic nghiệp vụ hoặc quyền theo tenant.

### 9.1. Bảng gợi ý theo boundary

| Nhóm | Threat scenario ở EduFlow | Asset | Control cần kiểm chứng |
| --- | --- | --- | --- |
| **Spoofing** | Người gọi tự thêm header `X-User-Role: admin` tới backend | Quyền admin, tenant | Xác thực danh tính tại enforcement point; chặn direct-origin |
| **Tampering** | Attacker sửa `tenant_id` hoặc `job_id` của message export | Báo cáo và dữ liệu học viên | Producer identity, schema integrity, tra job từ DB |
| **Repudiation** | Admin thay role rồi xóa hoặc làm thiếu audit | Vai trò, bằng chứng | Audit bền gắn transaction, quyền append và retention |
| **Information disclosure** | Tenant A dùng object ID/URL của tenant B | Báo cáo, điểm | Authorization theo resource, URL scope/TTL, bucket private |
| **Denial of Service** | Upload tệp lớn làm đầy queue và cạn tài nguyên worker | Availability | Quota, size limit, backpressure, timeout |
| **Elevation of privilege** | CI pull request truy cập khóa ký/deploy production | Bí mật, quyền deploy | Tách runner, ít quyền, bảo vệ release workflow |

### 9.2. Đừng quên lỗ hổng logic không khớp hoàn toàn một nhãn

Ví dụ:

- Giáo viên có quyền `grades:read` nhưng API chỉ kiểm tra **cùng tenant**, không kiểm tra **lớp đang phụ trách**.
- Payment Provider gửi webhook xác thực hợp lệ nhưng transaction tham chiếu **đơn hàng của tenant khác**.
- Export Worker đã được phép xử lý một job nhưng có credential đọc **toàn bộ bucket**.
- API ghi audit `export.completed` ngay khi nhận request, trong khi worker còn chưa tạo file.
- Khi policy engine timeout, service trả `allow=true` để tránh ảnh hưởng SLA.

Mỗi finding cần viết theo cấu trúc: **“Nếu [tác nhân/điều kiện] làm [hành động] tại [boundary], thì [asset] có thể bị [hậu quả], vì [thiếu hụt].”** Đây là đầu vào dễ kiểm thử hơn nhãn ngắn “security issue”.

### 9.3. Tự làm: viết ít nhất tám finding

Người học phải tạo tối thiểu tám finding, không được tập trung toàn bộ vào một service. Yêu cầu phân bố:

1. Tối thiểu hai finding liên quan đến **identity/authorization**.
2. Tối thiểu hai finding liên quan đến **data flow/tenant boundary**.
3. Tối thiểu một finding cho **message hoặc webhook**.
4. Tối thiểu một finding cho **secret/CI/CD hoặc control plane**.
5. Tối thiểu một finding cho **availability/fail-safe**.
6. Tối thiểu một finding cho **audit, privacy hoặc retention**.

Ghi ID `R-xx` và liên kết tới **asset, flow, boundary, control và negative test**. Không ghi finding không có nơi xảy ra hoặc không chỉ ra tài sản bị tác động.

## 10. Bước 6 — Chọn điểm thực thi kiểm soát đúng ranh giới

### 10.1. Từ câu hỏi tin cậy đến control có thể kiểm chứng

| Boundary | Điều cần bảo đảm | Ví dụ control | Bằng chứng cần có |
| --- | --- | --- | --- |
| Client → API | Token có nguồn tin cậy, user không tự cấp quyền | Verify issuer/audience/signature/expiry; authorization theo action | Negative test token sai và giả role |
| User → resource | Chủ thể chỉ thấy dữ liệu thuộc quyền của mình | Tenant + owner/class relationship check tại service/data layer | Cross-tenant và cross-class tests |
| Gateway → backend | Không bypass identity qua direct-origin | Chặn đường mạng; mTLS/workload identity; lọc header client | Probe route trực tiếp và header spoof |
| Provider → Billing | Payment event thực sự thuộc giao dịch/tenant | Verify webhook theo contract; đối chiếu provider transaction và DB | Webhook replay/sai nguồn/sai order |
| Broker → Worker | Event không bị giả hoặc dùng sai phạm vi | ACL/topic, producer identity, integrity nếu cần, idempotency, authoritative job lookup | Forged message, duplicate, stale revision |
| Worker → Storage | Object đúng tenant, quyền chỉ cần thiết | Scoped IAM, bucket private, URL TTL/hành động hạn chế | Worker thử đọc bucket khác, URL hết hạn |
| API → Audit | Tác động nhạy cảm có bằng chứng bền | Audit schema, outbox, append-only, limited retention | Crash sau commit, quyền xóa log bị từ chối |
| PR → CI/Production | Untrusted code không thể tự ký/phát hành | Tách trusted build/release, secrets scope, pinned artifact | PR thử đọc credential release, digest mismatch |
| Service → KMS/IAM | Mỗi workload chỉ dùng khóa/quyền đúng loại | Workload identity, least privilege, audit control plane | Unauthorized key access và policy drift |
| Dependencies → build | Không tự thực thi package giả với quyền nhạy cảm | Registry trust policy, lockfile/digest, sandbox | Thử nguồn package sai, verifier timeout |

### 10.2. Secure defaults và fail-safe

Control chỉ hữu ích khi rõ **trường hợp thiếu thông tin**:

- Token không xác minh được → **không xác thực**.
- Owner của bản ghi bị thiếu → **quarantine/deny**, không cho public.
- Job không khớp tenant → **không xuất dữ liệu**.
- Chữ ký webhook sai → **không ghi settlement**.
- Policy service timeout → **không nâng quyền hoặc cấp export nhạy cảm**.
- Worker không chạy với security profile yêu cầu → **không nhận job**, không chuyển sang chạy đặc quyền host.
- Audit intent bắt buộc không ghi bền được → **không commit thay đổi nhạy cảm**, hoặc xử lý theo hợp đồng nhất quán đã kiểm chứng.
- Chữ ký artifact/provenance chưa xác minh ở release gate → **không tự deploy bản chưa rõ**.

**Fail-safe không nhất thiết tắt toàn hệ thống.** Có thể tạm dừng một loại thao tác có rủi ro cao trong khi những chức năng không phụ thuộc vào control đó vẫn hoạt động an toàn.

### 10.3. Defense in depth không phải chồng rule ngẫu nhiên

Với API xuất dữ liệu, một thiết kế phòng vệ chiều sâu có thể gồm:

1. Người dùng được xác thực qua IdP; API kiểm tra authorization theo tenant và loại báo cáo.
2. Job tạo trong DB được gắn requester, tenant, scope, policy version.
3. Message từ broker chỉ mang **tham chiếu job**, worker xác minh lại job từ nguồn có thẩm quyền.
4. Worker chỉ đọc dữ liệu và ghi object trong scope cần thiết, không dùng credential đọc toàn tenant nếu không cần.
5. Object Storage private, chỉ có URL tải có giới hạn thời gian/hành động/tài nguyên.
6. Audit ghi yêu cầu, job completion, cấp URL và các lượt tải được xác nhận theo từng nguồn.
7. Có quota, timeout và alert về export bất thường.

Nếu kiểm soát gateway bị bypass, **authorization ở API** vẫn bảo vệ dữ liệu. Nếu worker bị khai thác, **least privilege ở storage** giới hạn hậu quả. Một lớp **phát hiện** không thay được lớp **ngăn chặn** việc cấp URL sai tenant.

## 11. Bước 7 — Kiểm chứng ranh giới bằng negative tests

### 11.1. Thiết kế test từ invariant, không từ số dòng code

Với mỗi boundary, viết tối thiểu:

- Một **positive test**: hành động hợp lệ chạy đúng mà không mở rộng quyền.
- Một **negative test**: nguồn, danh tính hoặc resource trái phạm vi bị từ chối.
- Một **fault test**: dependency, policy, network hoặc store lỗi thì hệ thống không fail-open.
- Một **bypass test**: thử đường khác không đi qua enforcement point mong đợi.

Bằng chứng nên gắn với **kiến trúc/policy revision, artifact digest và môi trường**. Kết quả PASS ở staging không tự khẳng định production có cấu hình y hệt.

### 11.2. Ma trận kiểm thử tham khảo

| ID | Boundary/asset | Đầu vào hoặc sự cố | Kết quả mong đợi |
| --- | --- | --- | --- |
| `T-01` | Client → Course API; điểm | Learner tenant A đoán `grade_id` của tenant B | DENY, không lộ điểm hoặc metadata nhạy cảm |
| `T-02` | User → resource; quyền giáo viên | Instructor gọi sửa điểm lớp chưa được phân công | DENY, không đổi điểm |
| `T-03` | Gateway → backend; identity | Gọi thẳng API với `X-User-Role: admin` giả | Không được coi là admin, request bị từ chối |
| `T-04` | IdP → API; token | Token ký hợp lệ nhưng sai audience/issuer | DENY |
| `T-05` | Admin → Export; báo cáo | Admin tenant A yêu cầu export dữ liệu tenant B | DENY, không tạo job |
| `T-06` | Broker → Worker; message | Message chứa `job_id` của A và `tenant_id` của B | Worker đối chiếu authoritative job, không xuất |
| `T-07` | Broker → Worker; idempotency | Gửi cùng job/event 20 lần | Không sinh 20 export ngoài policy |
| `T-08` | Provider → Billing; ledger | Webhook sai chữ ký hoặc payment khác order | Không settlement/cấp quyền |
| `T-09` | Worker → Storage; file | Worker thử đọc object tenant khác | IAM/resource policy từ chối |
| `T-10` | URL tải; báo cáo | URL hết hạn hoặc scope sai object | Không trả dữ liệu |
| `T-11` | Data → Audit; integrity | API commit thay role rồi crash trước gửi HTTP | Có outbox/event bền hoặc transaction rollback |
| `T-12` | Audit store; integrity | Application account thử xóa audit cũ | Bị chặn hoặc sự kiện vi phạm được phát hiện theo policy |
| `T-13` | PR → Release; credential | CI job từ PR không tin cậy yêu cầu secret deploy | Không truy cập được |
| `T-14` | Policy engine; fail-safe | Timeout khi người dùng đổi role | Không tự cho phép grant |
| `T-15` | Database ownership | Record không có tenant/owner sau migration | Quarantine/deny, không public |
| `T-16` | Failover; policy | Chuyển sang replica/vùng dự phòng | Vẫn có policy/security profile tương đương |
| `T-17` | API → broker; availability | 1.000 job export giả định vượt quota | Rate limit/backpressure, không cạn tài nguyên vượt giới hạn |
| `T-18` | Logs; privacy | Gửi token/PII giả vào input | Log/audit không chứa nguyên token hoặc dữ liệu nhạy cảm |

### 11.3. Lưu ý đối với các bài test mô phỏng

Không dùng token thật, dữ liệu người học thật, chữ ký thật hoặc gây lỗi hệ thống production chỉ để thực hành. Dùng test tenant, dữ liệu giả và sandbox. Mục tiêu là **chứng minh thuộc tính kiến trúc**, không phải tấn công một dịch vụ không được phép.

Các thử nghiệm failover, tamper, timeout và concurrency cần giới hạn tài nguyên, điểm dừng và cleanup, vì bản thân việc thử một cơ chế bảo vệ có thể gây gián đoạn nếu không được kiểm soát.

## 12. Bước 8 — Viết gói review và quyết định kiến trúc

### 12.1. Risk register liên kết bằng chứng

| Finding | Scenario | Asset + Boundary | Rủi ro | Kiểm soát/owner | Bằng chứng đóng |
| --- | --- | --- | --- | --- | --- |
| `R-01` | Instructor xem/sửa điểm ngoài lớp | `A-01`, `TB-DATA-01` | Cao | Course Team: kiểm tra class membership | `T-01`, `T-02` |
| `R-02` | Export Worker tin tenant trong message | `A-05`, `TB-05` | Cao | Export Team: authoritative job lookup | `T-05`–`T-07` |
| `R-03` | Webhook payment giả hoặc replay | `A-06`, `TB-06` | Cao | Billing Team: verification và business idempotency | `T-08` và replay |
| `R-04` | Shared role admin ở CI | `A-04`, `A-08`, `TB-09` | Cao | DevSecOps: tách secrets/runner | `T-13` |
| `R-05` | Export URL tồn tại quá lâu | `A-05`, `TB-07` | Cao | Storage/Export: TTL/scope và revoke | `T-10` |
| `R-06` | Audit bị xóa từ app | `A-07`, `TB-08` | Cao | Security/Audit: append-only và IAM | `T-11`, `T-12` |
| `R-07` | Policy timeout thành ALLOW | `A-03`, `TB-02` | Cao | Identity/API: fail-safe | `T-14` |
| `R-08` | Owner mất khi migrate record | `A-02`, `TB-04` | Cao | Data Team: quarantine | `T-15` |

Các mức rủi ro là **ví dụ mang tính giảng dạy**, không phải kết quả định lượng từ môi trường thực. Để chấm mức chính thức cần biết exposure, tài sản, quyền và kiểm soát đang hoạt động.

### 12.2. Mẫu decision record

```yaml
# Mẫu minh họa phục vụ học tập, không phải schema bắt buộc của công cụ.
review_id: EDUFLOW-THREAT-MODEL-002
architecture_revision: "educational-v1"
scope:
  - course_and_grade_access
  - tenant_admin_export
  - payment_webhook_and_entitlement
  - background_workers_and_object_storage
  - ci_cd_and_audit
assets: ["A-01", "A-02", "A-03", "A-04", "A-05", "A-06", "A-07", "A-08"]
trust_boundaries: ["TB-01", "TB-02", "TB-03", "TB-04", "TB-05", "TB-06", "TB-07", "TB-08", "TB-09", "TB-10"]
important_invariants:
  - "No unauthorized cross-tenant data access"
  - "No role grant without resource authorization"
  - "No export from unverified background job"
  - "No payment entitlement from unverified provider state"
  - "No production deploy from untrusted PR context"
verification_required: ["T-01", "T-02", "T-03", "T-05", "T-06", "T-08", "T-13", "T-14"]
decision: "CONDITIONAL_DESIGN_APPROVAL"
conditions:
  - "Production release blocked until required negative tests pass"
  - "All high-risk boundary assumptions must have evidence"
residual_risks:
  - "External provider compromise"
  - "Cross-service configuration drift"
risk_owner: "fill_in_from_actual_organization"
security_reviewer: "fill_in_from_actual_organization"
expiry_or_next_review: "fill_in_approved_date"
reopen_triggers:
  - "new_sensitive_data_flow"
  - "new_tenant_or_identity_boundary"
  - "new_message_producer_or_storage_provider"
  - "production_security_policy_changed"
```

**Đây không phải một quyết định phê duyệt có thật.** Khi làm dự án thực, phải điền owner, ngày, bằng chứng và phạm vi chính xác. Không gọi `CLOSED` nếu các giả định/negative tests quan trọng chưa được xác minh.

### 12.3. Tiêu chí đóng một finding

Một finding không được đánh dấu `FIXED` chỉ vì có ticket hoặc pull request. Cần:

1. Control thực sự áp dụng ở **đúng enforcement point và đủ đường đi**.
2. Bằng chứng từ cấu hình, test hoặc runtime tương ứng với version được review.
3. Negative test chứng minh trường hợp trái quyền bị chặn.
4. Failure/bypass test chứng minh không tự mở quyền khi thiếu kiểm soát.
5. Có owner vận hành và cách phát hiện policy drift.
6. Nếu chỉ mitigation, phải ghi **residual risk**, phạm vi, thời hạn ngoại lệ và quyết định có thẩm quyền.
7. Có trigger mở lại review khi thêm flow, role, tenant, producer, storage hoặc thay đổi assumption.

## 13. Đáp án tham khảo: asset map và boundary map

**Chỉ xem sau khi đã tự làm.** Một đáp án hợp lệ khác có thể dùng cách nhóm boundary hoặc công nghệ khác, miễn giải thích được quyền kiểm soát, bất biến và bằng chứng.

### 13.1. Các asset có thể bổ sung

| ID | Asset tham khảo | Vị trí | Lý do cần bảo vệ |
| --- | --- | --- | --- |
| `A-09` | Quyền publish domain event | Broker ACL và workload identity | Producer giả có thể phát sự kiện cấp quyền |
| `A-10` | Webhook signing secret/trust roots | KMS, Billing runtime | Có thể giả thanh toán nếu lộ |
| `A-11` | Job ownership và export filters | Primary DB, queue metadata | Quyết định dữ liệu được xuất |
| `A-12` | Search index và cache quyền | Search/cache layer | Có thể lộ dữ liệu đã thu hồi quyền |
| `A-13` | Backup/snapshot chứa dữ liệu học viên | Backup storage | Nơi dữ liệu tồn tại lâu hơn bản chính |
| `A-14` | Image/artifact release digest | Registry, deploy manifest | Cho phép xác minh bản thực sự chạy |
| `A-15` | Quyền sửa audit retention/policy | Control plane | Che dấu chứng cứ khi bị lạm dụng |
| `A-16` | URL bearer tải báo cáo | API response, browser, object storage | Người giữ URL có thể tải mà không qua API |
| `A-17` | Dead-letter queue | Broker/DLQ | Replay hoặc rò rỉ message cũ |
| `A-18` | Tài khoản break-glass | IAM/Identity | Quyền khẩn cấp vượt quy trình thường |

**Điểm mấu chốt:** một asset có thể xuất hiện ở nhiều bản sao. Nếu đánh dấu chỉ database nhưng bỏ qua backup, audit, cache hoặc DLQ, vẫn còn khả năng lộ dữ liệu qua đường khác.

### 13.2. Một câu trả lời đúng cho bảng F-xx

| Flow | Quyết định quan trọng |
| --- | --- |
| `F-01` | API xác minh identity rồi kiểm tra `student_id` và resource owner/tenant; không tin ID từ URL |
| `F-02` | Giảng viên có role và đang phụ trách đúng lớp; kiểm tra trước commit điểm |
| `F-03` | API tạo job đã xác minh; worker tra job/tenant/filters tại nguồn có thẩm quyền trước khi đọc dữ liệu |
| `F-04` | Billing xác minh webhook/provider transaction và đối chiếu order/tenant/amount trước khi settle |
| `F-05` | Chỉ release workflow đáng tin với artifact digest và policy được phê duyệt được deploy production |
| `F-06` | Dữ liệu audit được giới hạn; writer không được sửa/xóa lịch sử; có bằng chứng ghi bền |

Cùng một flow thường cần **nhiều quyết định**. Ví dụ F-03 còn phải kiểm tra URL tải và quyền hiện hành của người nhận, không chỉ quyền lúc tạo job.

### 13.3. Câu trả lời mẫu cho một finding BOLA

> **R-01 — Instructor truy cập điểm ngoài lớp được phân công.**  
> **Asset:** A-01 (grades), A-02 (class–owner relationship).  
> **Boundary:** TB-01 (client/API) và TB-DATA-01 (principal/resource).  
> **Threat:** người có token Instructor của tenant A sửa `grade_id` sang một học viên lớp khác.  
> **Root cause:** API chỉ kiểm tra role `instructor` và tenant, không kiểm tra quan hệ lớp.  
> **Impact:** lộ hoặc thay đổi điểm trái quyền.  
> **Invariant:** chỉ instructor còn được phân công với lớp của học viên được đọc/sửa điểm theo action cụ thể.  
> **Control:** Course API tra `grade.class_id` và membership hiện tại từ nguồn có thẩm quyền; deny mặc định; DB role tối thiểu.  
> **Test:** `T-02` phải trả deny và không có side effect; kiểm thử khác tenant và session đã bị thu hồi.  
> **Evidence:** policy revision, integration tests, trace/audit từ môi trường test, reviewer xác nhận scope.

### 13.4. Câu trả lời mẫu cho một finding về broker

> **R-02 — Worker tạo báo cáo xuyên tenant do tin message.**  
> **Asset:** A-05 export artifact, A-02 tenant ownership, A-07 audit.  
> **Boundary:** TB-05 producer/broker/consumer và TB-07 worker/storage.  
> **Threat:** một producer sai quyền đưa message có `job_id` của A nhưng `tenant_id` của B.  
> **Invariant:** worker chỉ tạo object từ job đã được authorized trong phạm vi owner/tenant hợp lệ.  
> **Control:** producer identity và broker ACL; schema/idempotency; consumer tra authoritative job và scope; quyền storage theo job/tenant; audit.  
> **Test:** `T-06` không tạo file; `T-07` không nhân đôi output; worker không đọc được object tenant khác.  
> **Giới hạn:** broker ACL không thay thế authorization của dữ liệu/job ở service.

### 13.5. Câu trả lời mẫu cho một finding CI/CD

> **R-04 — PR không tin cậy tiếp cận secret phát hành.**  
> **Asset:** A-04 secret/khóa ký, A-08 quyền deploy và A-14 artifact digest.  
> **Boundary:** TB-09 source/dependency → CI/trusted release.  
> **Threat:** script trong PR hoặc dependency mới chạy trên runner có token deploy production.  
> **Invariant:** code chưa được review không thể trực tiếp ký hoặc deploy artifact production.  
> **Control:** tách runner/trust domains, workflow release được bảo vệ, token tối thiểu, secret scope, artifact digest/provenance.  
> **Test:** `T-13` xác nhận PR không đọc secret; deploy sai digest hoặc workflow không được duyệt bị chặn.

## 14. Đáp án tham khảo: phương án ưu tiên triển khai

### 14.1. Thứ tự giải quyết theo tác động và khả năng kiểm chứng

Không dùng một thứ tự tuyệt đối cho mọi hệ thống. Với tình huống EduFlow, có thể ưu tiên:

1. **Chặn cross-tenant và role grant trái quyền** trước khi mở rộng người dùng.
2. **Bảo vệ export**: tra job ở DB, ít quyền ở worker, bucket private, URL có TTL và phạm vi đúng.
3. **Bảo vệ settlement/event**: xác minh webhook, identity producer, idempotent consumer, state machine.
4. **Khóa quyền CI/CD/production**: không để code chưa tin cậy tiếp cận release secret.
5. **Bảo vệ audit của hành động nhạy cảm** bằng schema an toàn, bằng chứng bền và tách quyền.
6. **Hạn chế DoS và failure modes**: quota, size limit, backpressure, timeout và fail-safe.
7. **Rà soát bản sao dữ liệu**: backup, log, cache, DLQ và temporary files.

Các mục này có thể triển khai song song. Review cần chứng minh **không còn blocker cho release** thay vì chỉ đặt tất cả rủi ro vào backlog.

### 14.2. Bài học về cách chia miền tin cậy

Một nhóm có thể chọn đặt `Admin API` và `Course API` trong cùng vùng mạng nhưng **khác workload identity**. Điều đó vẫn có thể tạo ranh giới quyền đáng quan tâm.

Một nhóm khác tách hạ tầng theo tenant, nhưng **dùng chung signing key hoặc control plane admin**. Khi đó vẫn còn điểm lỗi chung cần được đánh dấu.

Không thể nói “đã chia VPC nên không có cross-tenant risk”: tách mạng, tách dữ liệu, tách danh tính và tách quyền quản trị giải quyết **những threat paths khác nhau**.

## 15. Rubric tự chấm sản phẩm thực hành

Tổng điểm tham khảo: **100 điểm**. Chấm theo khả năng giải thích và chứng minh, không chấm dựa trên việc chọn đúng một loại công cụ.

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt |
| --- | ---: | --- |
| **Asset register** | 20 | Có asset thực, owner, CIA, nơi tồn tại và ít nhất ba bản sao/nguồn bị bỏ sót thường gặp |
| **DFD có data flows** | 15 | Actor/process/data store và ít nhất bốn luồng nhạy cảm, có tên dữ liệu trên cạnh |
| **Trust boundary register** | 20 | Có ID, nguồn/đích, sự khác biệt về tin cậy, giả định và enforcement owner |
| **Threat scenarios** | 15 | Tối thiểu tám finding đa dạng, liên kết asset–boundary–hậu quả |
| **Control mapping** | 10 | Chọn control đúng nơi quyết định, có fail-safe và ít quyền |
| **Verification plan** | 15 | Negative/bypass/fault tests, mong đợi rõ, có bằng chứng liên kết |
| **Decision record** | 5 | Có blocker, residual risk, owner, gate và trigger reopen |

### 15.1. Những lỗi làm bài chưa đạt dù nhiều điểm

- Không đánh dấu **boundary logic giữa hai tenant** và chỉ vẽ boundary mạng.
- Đưa asset là “PostgreSQL” hoặc “Kubernetes” mà không chỉ ra dữ liệu/quyền có giá trị.
- Ghi “đã có TLS/WAF” như bằng chứng cho authorization theo resource.
- Coi **message nội bộ** có tenant/role tự khai là nguồn có thẩm quyền.
- Không có kiểm thử **từ chối**, bypass hoặc policy timeout cho thao tác nhạy cảm.
- Đánh dấu finding `FIXED` chỉ vì đã có thiết kế mà không có bằng chứng thực thi.
- Không biết **ai có quyền đổi policy** hay tắt control ở production.

### 15.2. Câu hỏi phản biện khi trình bày

1. Vì sao đây là asset mà không chỉ là component?
2. Ai kiểm soát dữ liệu ở hai phía của mỗi boundary?
3. Ranh giới nào là **logic** chứ không phải ranh giới mạng?
4. Nếu gateway bị bypass, lớp nào còn bảo vệ ownership của dữ liệu?
5. Nếu broker giao lại message hoặc có producer giả, consumer làm gì?
6. Nếu worker bị xâm phạm, service account có đọc được mọi bucket không?
7. Có cách nào ghi được export mà không có audit bền không?
8. Đường build có cho code PR sử dụng secret production không?
9. Những giả định nào hiện vẫn là `UNKNOWN` và ai sẽ xác minh?
10. Điều gì làm review phải mở lại sau khi đã chấp thuận?

## 16. Checklist nghiệm thu bài thực hành

- [ ] Đã mô tả mục tiêu nghiệp vụ và scope hệ thống.
- [ ] Có inventory ít nhất **12 asset**; mỗi asset có owner và giá trị bảo vệ cụ thể.
- [ ] Đã xem xét C/I/A, tính nhạy cảm, nơi dữ liệu được sao chép và blast radius.
- [ ] Đã vẽ DFD với đủ actor, process, data store và ít nhất bốn flow nhạy cảm.
- [ ] Đã đánh dấu boundary bên ngoài, service-to-service, async, dữ liệu/tenant, CI/CD và control plane.
- [ ] Mỗi boundary có trust assumption và chủ sở hữu thực thi control.
- [ ] Không tin `tenant_id`, `user_id`, `role` hoặc headers của client/message mà chưa xác minh.
- [ ] Đã chỉ ra ít nhất tám threat scenarios, không chỉ lặp lại một kiểu tấn công.
- [ ] Các control giải quyết threat path cụ thể và thực thi tại đúng nơi có thẩm quyền.
- [ ] Least privilege được đánh giá cho user, service account, worker, audit, CI và quản trị.
- [ ] Default deny/fail-safe đã được nêu khi thiếu identity, owner, policy hoặc bằng chứng.
- [ ] Defense in depth có ý nghĩa độc lập, không chỉ đếm số lớp bảo mật.
- [ ] Có ít nhất tám negative/fault/bypass tests với kết quả mong đợi rõ.
- [ ] Có bằng chứng hoặc danh sách `TO_VERIFY` gắn đúng owner và release gate.
- [ ] Findings có ID, mức rủi ro, owner, mitigation, residual risk và trạng thái chính xác.
- [ ] Quyết định chấp thuận thiết kế và quyết định phát hành production được phân biệt.
- [ ] Có trigger mở lại review khi thêm dữ liệu, role, tenant, producer, dependency hoặc storage.
- [ ] Hồ sơ không chứa dữ liệu khách hàng, khóa, token hoặc secret thật.

## 17. Bài tập mở rộng cho người học đã hoàn thành

### 17.1. Thay đổi 1 — Thêm AI Assistant

EduFlow muốn gửi trích đoạn bài nộp tới một nhà cung cấp AI bên ngoài để gợi ý phản hồi. Hãy bổ sung:

- Asset: nội dung bài nộp, thông tin người học, prompt, response, quyền sử dụng dữ liệu.
- Boundary: Application/tenant data → provider ngoài với chính sách riêng.
- Trust assumptions: dữ liệu nào được gửi, căn cứ cho phép, retention, quyền của nhà cung cấp, endpoint và khóa.
- Control: tối thiểu hóa dữ liệu, phân quyền theo tenant, chống rò rỉ prompt/context, audit và chế độ thất bại khi provider timeout.
- Test: người học tenant A không thể đưa nội dung tenant B vào prompt; log/provider request không chứa dữ liệu ngoài scope.

### 17.2. Thay đổi 2 — Khôi phục vùng dự phòng

EduFlow thêm region dự phòng để chạy Export Worker và Object Storage. Hãy bổ sung:

- Asset: bản sao báo cáo, khóa vùng, cấu hình IAM, vị trí lưu dữ liệu.
- Boundary: region chính → region dự phòng, identity/policy replication.
- Trust assumptions: cùng authorization, retention, object ownership và route bảo vệ.
- Control: replication có kiểm chứng, least privilege, policy parity, kiểm tra artifact digest và runbook.
- Test: failover không làm bucket public, không mở credential, không tạo export cross-tenant.

### 17.3. Thay đổi 3 — Admin dashboard dùng cho đối tác

EduFlow mở cổng cho đối tác tích hợp để xem thống kê học tập **chỉ của những tenant cho phép**. Hãy bổ sung actor đối tác, API client credential, scope và asset. Xác định boundary mới giữa **đối tác → gateway → dashboard → DB/analytics**, và negative tests để đối tác không thể đọc tenant khác bằng cách đổi query parameter.

Mỗi thay đổi đều phải cập nhật **asset register, DFD, boundary register, threat scenarios và verification plan**. Nếu chỉ sửa một mũi tên trong sơ đồ mà không điều chỉnh quyền và bằng chứng, review chưa hoàn thành.

## Kết luận

**Đánh dấu asset và trust boundary** là bước thực hành nền tảng trước khi quyết định đặt authentication, authorization, mã hóa, audit, sandbox hay network policy. Asset trả lời câu hỏi **“điều gì cần được bảo vệ?”**; trust boundary trả lời **“ở đâu dữ liệu hoặc quyền chuyển từ miền chưa đủ tin cậy sang miền có thể tạo tác động?”**. Với EduFlow, những biên quan trọng không chỉ nằm tại Internet Gateway mà còn xuất hiện ở **quyền theo tenant/resource, webhook thanh toán, broker/worker, object storage, audit, CI/CD và control plane**. Một sơ đồ hữu ích phải dẫn tới threat scenarios cụ thể, kiểm soát có chủ sở hữu và negative tests chứng minh **không mở quyền, không tin dữ liệu tự khai và không fail-open khi thiếu bằng chứng**. Đó là cách vận dụng thực tế các nguyên tắc thiết kế an toàn trước khi triển khai.
