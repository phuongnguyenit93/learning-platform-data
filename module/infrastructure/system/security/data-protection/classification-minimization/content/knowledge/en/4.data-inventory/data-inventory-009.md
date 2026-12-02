# Data flow

## 1. Data flow là gì và tại sao phải lập bản đồ?

Một ứng dụng học trực tuyến nhận email khi người học đăng ký. Email ban đầu xuất hiện trong request API, sau đó có thể đi vào bảng tài khoản, hệ thống gửi thư, hàng đợi sự kiện, công cụ chăm sóc khách hàng, dịch vụ thống kê và cả log. Nếu nhóm phát triển chỉ kiểm kê cột `users.email` trong cơ sở dữ liệu, họ sẽ bỏ sót các bản sao và đường truyền thực tế. Khi người dùng yêu cầu xóa dữ liệu hoặc khi chính sách chia sẻ thay đổi, nhóm không biết cần xử lý ở đâu.

**Data flow (luồng dữ liệu)** mô tả cách dữ liệu được tạo hoặc tiếp nhận, di chuyển, biến đổi, lưu trữ, sử dụng, chia sẻ và kết thúc vòng đời giữa các thành phần. **Data flow mapping** là hoạt động nhận diện và ghi lại những đường đi ấy để một tổ chức trả lời được:

- Dữ liệu nào đang đi qua hệ thống, ở mức trường, bản ghi, tệp hay tập dữ liệu?
- Dữ liệu đến từ đâu; đi đến thành phần, kho lưu trữ hoặc bên thứ ba nào?
- Ai hoặc dịch vụ nào xử lý dữ liệu; vì mục đích nào và bằng cách nào?
- Dữ liệu bị biến đổi, rút gọn, gắn nhãn, sao chép, cache, log hoặc xuất ra ở bước nào?
- Đường truyền nào vượt qua ranh giới tin cậy, tổ chức, vùng mạng hoặc vùng pháp lý?
- Dữ liệu được giữ bao lâu, được xóa ở đâu và có thể tái xuất hiện từ bản sao nào?

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, data flow là một phần quan trọng của **kiểm kê dữ liệu (data inventory)**. Bản đồ luồng là cơ sở để thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ, triển khai masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt danh mục tài sản dữ liệu, sơ đồ luồng dữ liệu, data lineage và sơ đồ kiến trúc triển khai.
2. Biểu diễn một hệ thống thành nguồn/đích, tiến trình xử lý, kho dữ liệu, luồng và ranh giới tin cậy.
3. Ghi lại metadata đủ để trả lời **dữ liệu nào – từ đâu – tới đâu – vì sao – ai được nhận – bao lâu – bảo vệ thế nào**.
4. Lần theo dữ liệu cá nhân qua API, service, database, event, analytics, log, cache, backup và bên thứ ba.
5. Phát hiện luồng thừa, nhãn bị mất, trường truyền quá mức và bản sao khó xóa.
6. Dùng bản đồ luồng làm đầu vào cho kiểm soát truy cập, masking, retention, xóa và rà soát thay đổi.

## 2. Ba lớp thông tin không nên nhầm lẫn

| Khái niệm | Mục tiêu chính | Ví dụ |
| --- | --- | --- |
| **Data inventory / data catalog** | Biết những tài sản dữ liệu nào tồn tại, ở đâu, ai phụ trách, nhạy cảm ra sao | Bảng `users`, bucket tài liệu, topic `registration-events`, dashboard thống kê |
| **Data flow diagram / flow map** | Biết dữ liệu dịch chuyển qua những thành phần nào và dưới điều kiện nào | Trình duyệt → API đăng ký → DB; API → email provider |
| **Data lineage** | Truy vết nguồn gốc, phép biến đổi và quan hệ phụ thuộc của dữ liệu dẫn xuất | Cột `monthly_active_learners` được tổng hợp từ các sự kiện phiên học |

Một sơ đồ kiến trúc thường trả lời “ứng dụng nào gọi ứng dụng nào”. Bản đồ data flow cần đi xa hơn: **trong lời gọi đó có loại dữ liệu gì, trường nào, phục vụ mục đích gì và hệ quả lưu giữ/chia sẻ ra sao**.

Ví dụ:

```text
Architecture: Learning API  -->  Notification Service
Data flow:    Learning API  --[email, template_id, request_id]--> Notification Service
              Purpose: gửi email xác minh tài khoản
              Storage: hàng đợi + log kỹ thuật theo chính sách riêng
              Restriction: không gửi password, ngày sinh hoặc bài làm
```

Nếu chỉ ghi một mũi tên `Learning API --> Notification Service`, người rà soát không thể biết mũi tên đó có mang dữ liệu cá nhân hay nội dung bí mật không.

### 2.1. Mỗi luồng là một “hợp đồng dữ liệu”

Một luồng có thể được mô tả bằng bộ thành phần:

```text
Flow = {
  source,
  destination,
  data_categories / fields,
  action / transformation,
  business_purpose,
  owner,
  identity / access conditions,
  classification,
  retention / deletion,
  protection,
  evidence
}
```

Đây là mô hình khái niệm, không phải tiêu chuẩn schema bắt buộc. Một trường có thể chưa biết ở giai đoạn khám phá; khi đó cần đánh dấu `UNKNOWN` và người chịu trách nhiệm điều tra thay vì giả định dữ liệu an toàn.

### 2.2. Node và edge

Để biểu diễn rõ ràng, có thể xem bản đồ như một **đồ thị có hướng**:

- **Node (nút):** điểm sinh dữ liệu, thành phần xử lý, kho dữ liệu, người nhận hoặc tác nhân bên ngoài.
- **Edge (cạnh/luồng):** hoạt động truyền hoặc trao quyền truy cập dữ liệu từ một node sang node khác.
- **Transformation (biến đổi):** thao tác làm dữ liệu thay đổi như lọc trường, mã hóa, giải mã, tổng hợp, masking hoặc tokenization.
- **Trust boundary (ranh giới tin cậy):** ranh giới thay đổi mức độ kiểm soát hoặc danh tính quản trị, ví dụ browser ↔ API, ứng dụng ↔ đối tác, production ↔ development.

Tương tác đọc dữ liệu cũng là một flow, ngay cả khi không tạo bản sao lâu dài. Đường đọc từ database sang service và phản hồi trả về browser có thể bộc lộ thông tin cá nhân nên cần được thể hiện.

## 3. Các thành phần của sơ đồ luồng dữ liệu

### 3.1. Nguồn dữ liệu (source)

Nguồn có thể là:

- Người dùng nhập biểu mẫu, tải tài liệu, cung cấp vị trí hoặc chọn tùy chọn.
- Thiết bị hoặc trình duyệt tạo telemetry, cookie, định danh phiên.
- Hệ thống nội bộ tạo log, sự kiện nghiệp vụ hoặc dữ liệu dẫn xuất.
- Đối tác cung cấp thông tin giao dịch, kết quả xác minh hoặc tệp dữ liệu.
- Bản nhập thủ công, batch job, import từ dữ liệu cũ.

Khi kiểm kê cần ghi rõ **nguồn gốc và căn cứ tiếp nhận**, nhất là khi dữ liệu được nhập từ nguồn thứ ba. Một dữ liệu không do người dùng nhập trực tiếp vẫn có thể là dữ liệu cá nhân và cần kiểm soát.

### 3.2. Tiến trình xử lý (process)

Process là thành phần đọc, quyết định hoặc biến đổi dữ liệu: API, nghiệp vụ đăng ký, dịch vụ thanh toán, bộ xử lý sự kiện, ETL/ELT, tác vụ phân tích, job đồng bộ, cơ chế tìm kiếm.

Đừng chỉ đặt tên chung chung như “backend”. Nếu một backend thực hiện ba mục đích với ba tập dữ liệu khác nhau, tách thành ba process logic có thể giúp thấy nơi cần hạn chế trường, quyền và thời hạn. Không nhất thiết mỗi process trên sơ đồ là một microservice triển khai riêng.

### 3.3. Kho lưu trữ (data store)

Data store không chỉ là bảng quan hệ. Cần kiểm kê các nơi dữ liệu có thể tồn tại:

| Nơi lưu | Ví dụ | Rủi ro dễ bỏ sót |
| --- | --- | --- |
| Cơ sở dữ liệu chính | SQL/NoSQL, kho nghiệp vụ | Quyền truy vấn rộng, giữ dữ liệu lâu |
| Cache và session | Redis, cache ứng dụng, session store | TTL không đúng, dữ liệu sống sau khi logout |
| Object/file storage | Ảnh giấy tờ, bản xuất CSV, tệp đính kèm | URL chia sẻ, bản sao tệp và quyền tải |
| Event bus/queue/DLQ | Kafka topic, broker queue, dead-letter queue | Payload giữ lại dài, consumer không được kiểm soát |
| Analytics/search | Data warehouse, BI, chỉ mục tìm kiếm | Truy vấn lại và ghép nối nhiều nguồn |
| Logs/traces/APM | Access log, exception, request trace | Dính token, số điện thoại, payload không dự kiến |
| Backup/snapshot | DB snapshot, object version, backup | Khó xác minh xóa, phục hồi bản cũ |
| Development/test | Bản chụp môi trường, fixture, dump | Sao chép dữ liệu sản xuất sang nơi ít kiểm soát |
| Thiết bị/client | Browser local storage, file tải xuống | Dữ liệu rời khỏi vùng kiểm soát server |

Không phải mọi luồng đều có kho lưu trữ trung gian: dữ liệu có thể được xử lý trong bộ nhớ rồi chỉ giữ kết quả. Tuy nhiên, middleware, proxy hoặc công cụ giám sát vẫn có thể lưu payload; phải kiểm tra thực tế.

### 3.4. Bên nhận và hệ thống bên ngoài

Đối tượng nhận có thể là người dùng khác, bộ phận nội bộ, nhà cung cấp hạ tầng, đối tác vận chuyển, hệ thống gửi thư, nhà cung cấp thanh toán hoặc tổ chức kiểm toán. Ghi rõ **đơn vị kiểm soát và vai trò nhận dữ liệu**, không gom tất cả thành một node “third party”.

Với mỗi bên ngoài, kiểm tra hợp đồng dữ liệu, mục đích, trường được truyền, lưu giữ, khả năng chuyển tiếp tới nhà thầu phụ và cơ chế xóa khi kết thúc quan hệ. Các nghĩa vụ cụ thể phụ thuộc thỏa thuận và quy định đang áp dụng.

### 3.5. Ranh giới tin cậy

Sơ đồ cần đánh dấu điểm dữ liệu rời khỏi vùng kiểm soát hiện tại:

- Browser/mobile ↔ API: client có thể bị thao túng và có thể giữ dữ liệu cục bộ.
- Public API gateway ↔ dịch vụ nội bộ: cần xác thực, phân quyền và giới hạn dữ liệu.
- Dịch vụ ↔ database: tài khoản workload và quyền truy cập cấp bảng/trường.
- Hệ thống nội bộ ↔ đối tác: thay đổi tổ chức quản trị và mục đích sử dụng.
- Production ↔ test/analytics: thay đổi nhóm truy cập và mức bảo vệ.
- Vùng/quốc gia triển khai khác nhau: có thể phát sinh yêu cầu pháp lý hoặc chuyển dữ liệu riêng.

**Mã hóa đường truyền** là kiểm soát quan trọng, nhưng không tự chứng minh rằng dữ liệu đi qua ranh giới đó là cần thiết hoặc bên nhận được phép sử dụng nó cho mọi mục đích.

## 4. Mẫu sơ đồ Data Flow Diagram (DFD)

Một cách tiếp cận phổ biến là mô hình hóa DFD ở hai mức:

1. **Mức bối cảnh (context):** hệ thống cần kiểm kê và các tác nhân/hệ thống bên ngoài; phù hợp để xác định phạm vi.
2. **Mức chi tiết:** tách luồng thu thập, xử lý, lưu trữ, phân tích, chia sẻ, xóa và các ranh giới quan trọng. Có thể tiếp tục đi sâu vào những luồng rủi ro cao.

### 4.1. Ví dụ mức bối cảnh

```mermaid
flowchart LR
  LEARNER["Người học"] -->|"Đăng ký, tiến độ học"| LMS["Nền tảng học tập"]
  LMS -->|"Xác minh email"| MAIL["Nhà cung cấp email"]
  LMS -->|"Thanh toán có kiểm soát"| PAY["Nhà cung cấp thanh toán"]
  LMS -->|"Chỉ số học tập đã tổng hợp"| BI["Báo cáo nội bộ"]
  ADMIN["Nhân viên hỗ trợ"] <-->|"Yêu cầu hỗ trợ được phân quyền"| LMS
```

Sơ đồ trên hữu ích để thảo luận phạm vi, nhưng chưa cho biết trường dữ liệu cụ thể đi qua từng đường. Cần phân rã khi đưa ra quyết định classification và minimization.

### 4.2. Ví dụ mức chi tiết có điểm kiểm soát

```mermaid
flowchart LR
  subgraph CLIENT["Vùng người học / thiết bị"]
    B["Browser hoặc ứng dụng di động"]
  end
  subgraph PROD["Vùng sản xuất do tổ chức kiểm soát"]
    API["API Gateway / Auth"]
    REG["Dịch vụ đăng ký"]
    DB[("CSDL người học")]
    OUTBOX[("Outbox / hàng đợi")]
    MIN["Bộ tổng hợp tiến độ"]
    AUDIT[("Audit / log đã lọc")]
  end
  subgraph EXT["Vùng nhà cung cấp bên ngoài"]
    EMAIL["Email provider"]
  end
  subgraph REPORT["Vùng báo cáo"]
    DASH["Dashboard tổng hợp"]
  end
  B -->|"email, tên hiển thị"| API
  API -->|"trường hợp lệ, danh tính/ngữ cảnh"| REG
  REG -->|"dữ liệu tài khoản cần lưu"| DB
  REG -->|"email, mã xác minh cần thiết"| OUTBOX
  OUTBOX -->|"nội dung xác minh"| EMAIL
  DB -->|"tiến độ phục vụ phép tính"| MIN
  MIN -->|"course_id, tháng, số đếm"| DASH
  API -->|"request_id, kết quả, mã lỗi"| AUDIT
  REG -->|"sự kiện kỹ thuật đã lọc"| AUDIT
```

Các khung chỉ là trust boundary khái niệm. Sơ đồ không có nghĩa toàn bộ nhà cung cấp bên ngoài đều ở cùng một mạng hoặc sở hữu cùng một chính sách. Cần mô tả rõ hợp đồng xử lý cho từng bên.

**Điểm phân tích:** báo cáo học tập không nhận email và nội dung bài làm; dịch vụ thư không nhận toàn bộ hồ sơ; audit nhận metadata kỹ thuật đã lọc; dữ liệu trước khi ra khỏi vùng kiểm soát được chọn trường theo mục đích.

### 4.3. Đọc một cạnh trên sơ đồ

Xét cạnh `Outbox → Email provider`. Mô tả đầy đủ nên trả lời:

| Thuộc tính của luồng | Giá trị minh họa |
| --- | --- |
| Flow ID | `FLOW-EMAIL-01` |
| Từ → đến | `registration-outbox` → `email-provider` |
| Mục đích | Gửi email xác minh tài khoản |
| Dữ liệu | Email, mẫu nội dung, mã/liên kết xác minh có hiệu lực giới hạn |
| Không truyền | Password hash, số giấy tờ, lịch sử học |
| Nhãn | Ví dụ `CONFIDENTIAL` vì có dữ liệu liên hệ; điều chỉnh theo taxonomy tổ chức |
| Cơ chế | API qua HTTPS, danh tính workload được kiểm soát |
| Lưu giữ | Payload trong hàng đợi/nhà cung cấp theo chính sách và thỏa thuận |
| Người chịu trách nhiệm | Owner chức năng đăng ký và owner tích hợp |
| Xóa/thu hồi | Hết hạn mã xác minh; cơ chế xóa dữ liệu ở bên nhận theo yêu cầu hợp lệ |
| Bằng chứng | API schema, cấu hình queue, hợp đồng provider, kiểm tra luồng thực tế |

Không nên ghi “lưu giữ 0 ngày” khi chưa xác minh provider có lưu metadata giao email hoặc bản sao kỹ thuật. Nếu chưa có bằng chứng, đánh dấu cần xác minh.

## 5. Thu thập thông tin để lập bản đồ luồng

### 5.1. Bước 1 — Chốt phạm vi và mục tiêu kiểm kê

Phạm vi nên đủ rõ để có thể kiểm chứng. Ví dụ: “mọi đường xử lý dữ liệu cá nhân của tính năng đăng ký và học khóa miễn phí trong production, gồm bên gửi email và dashboard sản phẩm”.

Nêu những gì nằm trong phạm vi: ứng dụng, API, hệ thống dữ liệu, môi trường và các bên thứ ba. Cũng ghi các giới hạn cần điều tra sau, tránh kết luận toàn bộ hệ thống đã được lập bản đồ khi mới khảo sát một chức năng.

Đầu ra mong đợi: danh sách các process, các data store và tập flow ID ban đầu.

### 5.2. Bước 2 — Kiểm kê nguồn, đích và dữ liệu ở mỗi cạnh

Kết hợp phỏng vấn data owner, nhóm phát triển, vận hành và đội phụ trách các hệ thống nhận. Tham chiếu API schema, cấu hình tích hợp, truy vấn, pipeline và quan sát telemetry ở mức an toàn.

Với mỗi cạnh, ghi:

1. **Định danh luồng** để truy vết và quản lý phiên bản.
2. **Nguồn và đích** kèm owner của hai bên.
3. **Loại dữ liệu/trường** (schema, tính nhạy cảm, trường có thể nhận diện).
4. **Mục đích** và hành động: đọc, ghi, đồng bộ, tổng hợp, xuất, phục hồi.
5. **Kích hoạt/tần suất:** theo yêu cầu, lịch chạy, sự kiện, đồng bộ gần thời gian thực.
6. **Biến đổi:** lọc, masking, chuẩn hóa, kết hợp, mã hóa, tổng hợp.
7. **Kiểm soát:** xác thực, quyền, giới hạn số lượng, ranh giới, mã hóa, giám sát.
8. **Retention và xóa** tại nguồn, đích, queue, backup, cache.
9. **Bằng chứng và mức tin cậy:** tài liệu, cấu hình, kiểm thử hoặc lời xác nhận.

**Độ chính xác của bản đồ** phụ thuộc bằng chứng. Mũi tên dựa hoàn toàn trên suy đoán cần được đánh dấu chưa xác minh, không mặc định thành sự thật vận hành.

### 5.3. Bước 3 — Tìm những luồng “vô hình”

Những luồng dễ bị bỏ sót thường nằm ngoài code nghiệp vụ chính:

- Access log, error log, distributed tracing và công cụ giám sát hiệu năng.
- SDK phân tích ứng dụng, crash reporting, session replay, email tracking.
- CDC, ETL/ELT, lịch đồng bộ dữ liệu, BI connector, notebook và truy vấn ad hoc.
- Dead-letter queue, retry queue, cache, chỉ mục tìm kiếm và hệ thống chống gian lận.
- Snapshot, backup, object versioning, bản xuất CSV, file đính kèm email.
- Dữ liệu được copy để debug, nội dung ticket hỗ trợ, ảnh chụp màn hình và dữ liệu test.
- Công cụ quản trị với đường truy cập trực tiếp database.
- Hệ thống downstream của đối tác và nhà thầu phụ trong phạm vi có thể kiểm kê.

Luồng kết thúc ở “analytics” vẫn chưa đầy đủ nếu trong analytics có một job xuất lại hồ sơ sang bảng tính chia sẻ rộng. Cần lần theo đến **người nhận, mục đích và vòng đời đủ để kiểm soát**.

### 5.4. Bước 4 — Đánh dấu vùng rủi ro và chỗ thiếu dữ liệu

Ưu tiên rà soát:

- Các cạnh mang trường có nhãn nhạy cảm cao hoặc danh tính/bí mật xác thực.
- Các cạnh vượt ranh giới tổ chức, production hoặc pháp lý.
- Các luồng tổng hợp nhiều nguồn làm tăng khả năng tái nhận diện.
- Các đường xuất hàng loạt, chia sẻ tệp, quyền đọc trực tiếp, debug và hỗ trợ.
- Những node không rõ owner, thiếu TTL hoặc không hỗ trợ quy trình xóa.
- Các cạnh mang tất cả trường (`SELECT *`, full payload event, object serialization).

Đánh dấu `UNKNOWN_CLASSIFICATION`, `UNKNOWN_PURPOSE` hoặc `RETENTION_UNVERIFIED` như **trạng thái cần xử lý**; không chuyển chúng thành nhãn thấp nhất để tiếp tục cho phép chia sẻ.

## 6. Metadata và cấu trúc lưu Data Flow Inventory

Bản đồ trực quan giúp trao đổi, nhưng tổ chức thường cần một **bảng inventory có thể tìm kiếm và cập nhật**. Có thể ghi hai loại bản ghi: *asset* (node) và *flow* (edge).

### 6.1. Bảng tài sản dữ liệu (node inventory)

| Trường | Nội dung | Ví dụ |
| --- | --- | --- |
| `asset_id` | ID ổn định | `asset-learner-db` |
| `name`, `type` | Tên và loại tài sản | `learner-db`, database |
| `owner` | Nhóm chịu trách nhiệm | `learning-platform` |
| `environment` | Production/test/analytics | `production` |
| `classification` | Nhãn dữ liệu đã đánh giá | `CONFIDENTIAL` |
| `categories` | Loại dữ liệu/ nghĩa vụ | `personal_data`, `contact_information` |
| `region` | Vùng xử lý/lưu trữ nếu cần | `VN` |
| `retention_policy` | Quy tắc retention | `learner-account-policy` |
| `deletion_method` | Cách xử lý khi hết hạn | Xóa bản chính và điều phối các bản sao |
| `evidence` | Nguồn xác minh | DDL/schema, cấu hình, owner review |

### 6.2. Bảng luồng dữ liệu (edge inventory)

| Trường | Nội dung | Ví dụ |
| --- | --- | --- |
| `flow_id` | Định danh không đổi khi chỉnh sơ đồ | `flow-register-01` |
| `source_asset_id` | Node nguồn | `browser` |
| `destination_asset_id` | Node đích | `registration-api` |
| `data_elements` | Trường/loại dữ liệu được truyền | `email`, `display_name` |
| `purpose` | Mục đích nghiệp vụ | `create_learner_account` |
| `trigger` | Sự kiện/tần suất | Người dùng gửi biểu mẫu |
| `transformation` | Quy tắc biến đổi | Xác thực, chuẩn hóa |
| `classification` | Độ nhạy cảm của payload | `CONFIDENTIAL` minh họa |
| `trust_boundary` | Có vượt ranh giới không | `internet_to_production` |
| `recipients` | Nhóm/dịch vụ được nhận | `registration-service` |
| `controls` | Kiểm soát được thực thi | TLS, rate limit, auth theo quy trình |
| `retention_destination` | Có lưu ở đích không, bao lâu | Chuyển sang kho tài khoản theo policy |
| `evidence` | Bằng chứng | API contract, config, integration test |
| `review_status` | Xác minh tới đâu | `verified`, `needs_review` |

Nhãn ở cấp payload không nhất thiết giống tất cả trường bên trong; bảng còn có thể cần metadata ở cấp trường. Nếu một tệp chứa nhiều trường và không có kiểm soát tách rời, chính sách bảo vệ toàn tệp thường phải xét thành phần có mức nhạy cảm cao nhất.

### 6.3. Ví dụ YAML minh họa

```yaml
assets:
  - id: learner-app
    type: application
    owner: learning-team
    environment: production
  - id: learner-db
    type: database
    owner: data-platform
    environment: production
    classification: CONFIDENTIAL
    categories: [personal_data, contact_information]
    retention_policy: account-lifecycle-policy

flows:
  - id: FLOW-001
    source: learner-app
    destination: learner-db
    purpose: create_learner_account
    trigger: registration_completed
    data_elements: [learner_id, email, display_name]
    classification: CONFIDENTIAL
    transformation: validated_fields_only
    trust_boundary: application_to_database
    controls: [service_identity, least_privilege, encrypted_transport]
    retention_destination: account-lifecycle-policy
    evidence: [registration-api-schema, db-schema]
    review_status: verified
```

Schema này phục vụ **mô tả tư duy**, không phải định dạng chuẩn chính thức. Những giá trị như `classification`, `retention_policy`, `controls` cần ánh xạ sang taxonomy và chính sách thực tế của tổ chức. Tránh ghi giá trị email, token hoặc giấy tờ thật trong file inventory; inventory cũng cần phân quyền vì tiết lộ cấu trúc hệ thống và dữ liệu nhạy cảm.

## 7. Từ Data Flow sang classification và minimization

Một lợi ích trực tiếp của sơ đồ luồng là nhìn thấy các điểm nên **ngừng truyền**, **giảm dữ liệu**, **đổi cách xử lý** hoặc **giảm thời hạn lưu**.

### 7.1. Đánh giá mục đích trên từng cạnh

Xét một sự kiện phát sau khi người học hoàn thành bài. Nếu mục đích của consumer là thống kê số lượt hoàn thành theo khóa, việc gửi nguyên đối tượng `Learner` có email, ngày sinh và địa chỉ thường vượt nhu cầu.

**Payload truyền quá mức:**

```json
{
  "eventType": "lesson_completed",
  "learner": {
    "id": "L-481",
    "email": "example@example.test",
    "dateOfBirth": "1997-05-02",
    "homeAddress": "example"
  },
  "courseId": "C-17",
  "completedAt": "2026-11-30T10:35:00Z"
}
```

**Nếu chỉ cần báo cáo theo ngày**, một upstream processor có quyền có thể tổng hợp để gửi:

```json
{
  "metric": "course_lessons_completed",
  "courseId": "C-17",
  "date": "2026-11-30",
  "count": 48
}
```

Đây là ví dụ minh họa. Nếu mục đích là đếm **người học duy nhất**, upstream có thể cần xử lý định danh để loại trùng trước khi phát số đếm; nếu mục đích là chứng nhận tiến độ cá nhân, kho nghiệp vụ còn cần dữ liệu theo người học. Data minimization nhằm hạn chế dữ liệu **theo từng mục đích và từng cạnh**, không ép mọi nghiệp vụ chỉ dùng thống kê tổng hợp.

### 7.2. Gắn nhãn trên dữ liệu đã biến đổi

Các quy tắc cần có:

1. Sao chép nguyên trạng thì nhãn và nghĩa vụ bảo vệ của nguồn phải tiếp tục được áp dụng.
2. Ghép dữ liệu từ nhiều nguồn có thể làm tăng khả năng suy luận hoặc tái nhận diện.
3. Masking, băm và pseudonymization không mặc nhiên tạo dữ liệu `PUBLIC`.
4. Chỉ xem xét hạ nhãn sau khi đánh giá kết quả biến đổi, nguy cơ liên kết và quy trình phê duyệt.
5. Dữ liệu dẫn xuất cần có owner, mục đích, thời hạn và lịch sử nguồn (`lineage`).

Ví dụ, dashboard chỉ có số đếm vẫn có thể lộ thông tin một cá nhân nếu một nhóm được lọc xuống đúng một người. Vì vậy, việc chuyển từ “dữ liệu từng người” sang “báo cáo tổng hợp” là thay đổi cần đánh giá; không bảo đảm đã ẩn danh chỉ vì bỏ tên.

### 7.3. Kiểm tra kiểm soát tại ranh giới tin cậy

Một cạnh mang dữ liệu cá nhân qua ranh giới thường cần xem đồng thời:

- **Ai gọi?** Xác thực người dùng hoặc workload, quyền hạn và tình trạng phiên.
- **Đi để làm gì?** Mục đích xử lý, loại thao tác và phạm vi người nhận.
- **Gửi trường nào?** Projection, lọc bản ghi, masking hoặc mã tham chiếu.
- **Truyền thế nào?** Bảo vệ khi truyền, chống phát lại hoặc truy cập sai theo nhu cầu.
- **Bên nhận giữ gì?** Cache, queue, metadata, log, bản sao, retention.
- **Có thể thu hồi/xóa ra sao?** Truy vết ID, chính sách hết hạn, liên hệ bên nhận khi cần.

Một kết nối HTTPS bảo vệ dữ liệu trên đường truyền nhưng vẫn có thể chuyển quá nhiều thông tin tới bên nhận. Kiểm soát truyền và giảm lượng truyền phải được thiết kế song song.

### 7.4. Ánh xạ luồng tới Zero Trust

Trong triển khai Zero Trust, quyết định truy cập dựa vào danh tính, thuộc tính tài nguyên, hành động và ngữ cảnh. Data flow inventory giúp cung cấp **nhãn của tài nguyên, mục đích dự kiến, đường truy cập và điểm thực thi**. Ví dụ một báo cáo có dữ liệu cá nhân không nên được truy cập chỉ vì nhân viên đang ở VPN nội bộ.

Nếu mỗi cạnh có owner, danh sách trường và ranh giới rõ ràng, nhóm kỹ thuật dễ xác định nơi đặt kiểm soát như API gateway, service authorization, row/column filtering, hạn chế export và audit. Chính sách phải được thực thi thực tế, không chỉ tồn tại trong sơ đồ.

## 8. Liên hệ flow với retention, xóa và bản sao

Lập bản đồ để tìm dữ liệu rồi xóa không phải chỉ duyệt qua database chính. Cùng một giá trị có thể hiện diện ở nhiều node và cạnh với vòng đời khác nhau.

### 8.1. Ba câu hỏi của mỗi data store

Đối với mỗi nơi lưu:

1. **Vì sao lưu?** Bản chính, cache, hàng đợi, log, bản sao phục hồi, bản phân tích hay bản tạm.
2. **Lưu bao lâu?** Thời hạn, sự kiện khởi đầu, ngoại lệ, cơ chế hết hạn và người chịu trách nhiệm.
3. **Khi phải xóa thì làm gì?** Xóa vật lý, xóa logic kèm chính sách xử lý tiếp theo, ẩn danh hóa đã đánh giá, hoặc hết hạn bản sao lưu theo quy trình.

Thời hạn cụ thể phụ thuộc mục đích, yêu cầu pháp lý và khả năng kỹ thuật, không được suy ra chỉ từ nhãn `RESTRICTED` hay `CONFIDENTIAL`.

### 8.2. Luồng xóa cũng là một data flow

Để xử lý một yêu cầu xóa hợp lệ, có thể cần:

```mermaid
flowchart TD
  REQ["Yêu cầu xóa đã xác minh"] --> ORCH["Điều phối theo asset ID / lineage"]
  ORCH --> DB["Bản ghi nghiệp vụ"]
  ORCH --> CACHE["Cache và search index"]
  ORCH --> EXPORT["Bản xuất và dữ liệu dẫn xuất có liên quan"]
  ORCH --> EXT["Đối tác nhận dữ liệu trong phạm vi nghĩa vụ"]
  ORCH --> BACKUP["Chính sách backup, hết hạn và phục hồi"]
  DB --> VERIFY["Bằng chứng và trạng thái xử lý"]
  CACHE --> VERIFY
  EXPORT --> VERIFY
  EXT --> VERIFY
  BACKUP --> VERIFY
```

Sơ đồ trên không có nghĩa mọi yêu cầu xóa đều phải xóa lập tức tất cả bản sao, bởi có thể tồn tại ngoại lệ lưu giữ hợp lệ và những giới hạn kỹ thuật của backup. Điều cần thiết là **biết từng nơi dữ liệu tồn tại, áp dụng chính sách đúng và báo cáo trạng thái trung thực**. Khi phục hồi từ backup, phải ngăn dữ liệu hết hạn hoặc đã xóa tái xuất hiện ngoài chính sách hiện hành.

### 8.3. Data flow cho log, bản sao và test

Đặc biệt xem:

- **Log:** nếu request body chứa số điện thoại, một dòng `log.info(request)` có thể tạo bản sao trong hệ thống giám sát. Chỉ ghi thuộc tính được cho phép, tránh payload, token và bí mật.
- **Cache:** TTL của key và dữ liệu trong cache; cơ chế vô hiệu hóa khi hồ sơ bị sửa hoặc xóa.
- **Dead-letter queue:** payload lỗi có thể được giữ lâu hơn luồng thành công; cần quyền và retention.
- **Backup:** vị trí, chu kỳ tạo, lưu giữ, mã hóa, kiểm soát phục hồi và điều kiện xử lý khi hết hạn.
- **Test/dev:** tránh nhân bản dữ liệu sản xuất; ưu tiên dữ liệu tổng hợp giả lập, nếu dùng dữ liệu đã biến đổi phải đánh giá nguy cơ tái nhận diện.
- **File export:** CSV, PDF, bảng tính, tệp tạm trên máy nhân viên; có owner, mục đích, nơi nhận, thời hạn và cơ chế thu hồi.

Một luồng thực tế có thể **không chủ động gửi dữ liệu** tới một kho ngoài phạm vi, nhưng cơ chế logging hoặc snapshot vẫn tạo ra nơi lưu mới. Bởi vậy inventory cần được đối chiếu với cấu hình chạy thực tế, không chỉ sơ đồ thiết kế ban đầu.

## 9. Tình huống thực hành: đăng ký và hoàn thành khóa học

### 9.1. Bối cảnh

Nền tảng học trực tuyến có các thành phần:

- Ứng dụng web và API đăng ký/đăng nhập.
- Cơ sở dữ liệu tài khoản và tiến độ.
- Email provider để xác minh tài khoản và gửi thông báo đã chọn.
- Event bus phân phối sự kiện học tập.
- Dashboard thống kê.
- Helpdesk giải quyết yêu cầu.
- Hệ thống log, backup, test.

Nhóm cần trả lời: **email, tiến độ học và dữ liệu xác minh đi đâu, vì sao và khi nào nên xóa?**

### 9.2. Bảng luồng ban đầu

| Flow ID | Nguồn → Đích | Dữ liệu | Mục đích | Câu hỏi cần kiểm chứng |
| --- | --- | --- | --- | --- |
| F01 | Browser → Registration API | Email, tên hiển thị | Tạo tài khoản | Có thu trường dư? Có SDK nào ghi biểu mẫu? |
| F02 | Registration API → Account DB | ID, email, tên hiển thị và metadata cần thiết | Duy trì tài khoản | Nhãn, quyền cột, retention, xóa |
| F03 | Registration → Email provider | Email, liên kết/mã xác minh | Xác minh tài khoản | Provider lưu payload/log bao lâu? |
| F04 | Learning service → Progress DB | ID người học, khóa, trạng thái | Theo dõi học tập/cấp chứng chỉ | Mục đích và thời hạn giữ tiến độ |
| F05 | Learning service → Event bus | Sự kiện hoàn thành | Đồng bộ/tính số liệu | Có truyền thừa toàn bộ profile? DLQ/retention? |
| F06 | Aggregator → BI | Khóa học, tháng, chỉ số | Dashboard tổng hợp | Có còn định danh cá nhân? Rủi ro nhóm nhỏ? |
| F07 | API → Log/APM | Request ID, mã lỗi, metadata kỹ thuật | Vận hành, phát hiện sự cố | Có payload nhạy cảm hoặc token? |
| F08 | Production DB → Backup | Bản sao dữ liệu sản xuất | Khôi phục | Ai quản lý, thời hạn, cách xử lý khi phục hồi? |
| F09 | Helpdesk UI → Nhân viên hỗ trợ | Tài khoản/yêu cầu được phân quyền | Hỗ trợ đúng phiếu | Có lọc bản ghi và trường không? |
| F10 | Production → Test (nếu có) | Bản trích dữ liệu | Kiểm thử | Có thể thay bằng dữ liệu tổng hợp? |

**F10 là một luồng cần xác minh**, không phải giả định mọi hệ thống đều đưa production vào test. Nếu không tồn tại, ghi nhận kết quả khảo sát và không tạo mũi tên giả.

### 9.3. Phân tích một thay đổi

Giả sử consumer của F05 chỉ cần số lượt hoàn thành theo khóa, nhưng sự kiện hiện tại có:

```json
{
  "type": "course_completed",
  "learnerId": "L-481",
  "email": "example@example.test",
  "courseId": "C-17",
  "completedAt": "2026-11-30T10:35:00Z",
  "profile": {
    "phone": "example",
    "homeAddress": "example"
  }
}
```

Cách xử lý:

1. Kiểm tra **các consumer thật sự** trước khi sửa schema: một consumer cấp chứng chỉ có thể cần ID người học; dashboard không cần email hay địa chỉ.
2. Tách hợp đồng luồng theo mục đích: event nghiệp vụ cho consumer có quyền và một luồng aggregate cho BI; loại các trường không cần khỏi mỗi cạnh.
3. Kiểm tra nơi lưu payload cũ: event retention, dead-letter queue, log, connector, snapshot và dữ liệu downstream.
4. Phối hợp thay đổi schema có version với consumer; cập nhật inventory, nhãn, quyền truy cập và retention.
5. Xác minh bằng dữ liệu thử nghiệm không chứa thông tin thật: dashboard vẫn đếm đúng, certificate vẫn xử lý đúng, payload mới không có trường bị loại.

Sửa cấu trúc event mà không xử lý nơi lưu payload cũ sẽ không giải quyết toàn bộ dữ liệu đã phân tán. Cần quản lý cả **luồng hiện tại** và **dấu vết dữ liệu quá khứ**.

### 9.4. Thử thay đổi mục đích

Sau ba tháng, nhóm marketing muốn lấy email của mọi người đã hoàn thành khóa từ dashboard để gửi quảng cáo.

Trên bản đồ data flow, đây là một **mục đích và người nhận mới**, không phải quyền ngầm có được vì email từng tồn tại ở cơ sở dữ liệu. Cần đánh giá căn cứ xử lý, phạm vi dữ liệu và chính sách truyền thông áp dụng; có thể dùng một hệ thống quản lý lựa chọn liên hệ riêng thay vì mở rộng quyền đọc kho tiến độ hoặc data warehouse.

## 10. Quản lý chất lượng và thay đổi của bản đồ

### 10.1. Bản đồ phải phản ánh hệ thống đang chạy

Tài liệu thiết kế có thể sai lệch khi ứng dụng đổi phiên bản, thêm provider, bật SDK mới hoặc thay pipeline. Để hạn chế sai lệch:

- Gắn `flow_id` và `asset_id` ổn định; ghi owner, ngày rà soát và nguồn bằng chứng.
- Kiểm tra schema API/event cùng thời điểm thay đổi phiên bản.
- Rà soát tích hợp ngoài, job batch, connector và đường xuất dữ liệu định kỳ theo mức rủi ro.
- Đối chiếu danh sách consumer và data store thực tế với inventory, xử lý những điểm chưa rõ.
- Đưa việc cập nhật flow vào checklist phát hành chức năng dùng dữ liệu mới.
- Khi xảy ra sự cố hoặc phát hiện log chứa dữ liệu nhạy cảm, cập nhật sơ đồ để thể hiện đường đi thực tế và biện pháp xử lý.

**Tự động hóa khám phá** qua catalog, metadata, schema registry hoặc công cụ quan sát có thể hỗ trợ, nhưng không tự biết mục đích nghiệp vụ và căn cứ chia sẻ. Chủ sở hữu dữ liệu vẫn phải xác nhận những thuộc tính đó.

### 10.2. Gắn nhãn mức độ xác minh

Có thể dùng:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `proposed` | Dự kiến theo thiết kế, chưa triển khai | Xác nhận trước phát hành |
| `observed` | Đã nhìn thấy luồng kỹ thuật | Gắn owner, mục đích, nhãn và retention |
| `verified` | Đã đối chiếu owner và bằng chứng phù hợp | Rà soát lại khi đổi hệ thống/mục đích |
| `needs_review` | Thiếu thông tin hoặc phát hiện mâu thuẫn | Điều tra và áp dụng kiểm soát an toàn |
| `retired` | Luồng đã dừng | Xác minh dữ liệu còn lưu và nhu cầu xóa/retention |

`retired` không tự đồng nghĩa mọi bản sao đã bị xóa. Cần kiểm kê và xác minh trạng thái dữ liệu tồn dư.

### 10.3. Đo hiệu quả của Data Flow Inventory

| Chỉ số gợi ý | Điều cần hiểu |
| --- | --- |
| Tỷ lệ luồng có owner, mục đích và nhãn | Phạm vi quản trị đã được mô tả |
| Tỷ lệ luồng qua ranh giới tin cậy đã xác minh | Mức hiểu biết về đường chia sẻ rủi ro |
| Số luồng không có retention hoặc thông tin bên nhận | Các khoảng trống cần ưu tiên giải quyết |
| Số API/event chứa trường ngoài nhu cầu | Cơ hội tối thiểu hóa dữ liệu |
| Số nơi chứa bản sao dữ liệu thô | Độ phân tán và chi phí quản lý xóa |
| Tỷ lệ thay đổi schema/consumer có cập nhật inventory | Khả năng duy trì bản đồ theo phiên bản |
| Thời gian xác định nơi dữ liệu tồn tại khi có yêu cầu hợp lệ | Mức hữu ích thực tế của inventory |

Không nên chỉ đặt mục tiêu tăng số mũi tên được ghi. Một bản đồ nhiều luồng nhưng thiếu mục đích, owner và đường xóa vẫn khó hỗ trợ quyết định.

## 11. Các lỗi phổ biến khi lập bản đồ Data Flow

| Sai sót | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ vẽ kiến trúc service, không ghi payload | Không biết trường nhạy cảm đi qua cạnh nào | Ghi data category, schema và mẫu trường |
| Chỉ kiểm kê database chính | Bỏ sót cache, event, log, BI, backup và file export | Theo dõi mọi nơi phát sinh hoặc tồn tại bản sao |
| Coi truy cập đọc là không có flow | Bỏ qua dữ liệu được hiển thị/tải về | Vẽ phản hồi API, export, các quyền đọc |
| “Mọi thứ trong VPC đều tin cậy” | Không kiểm soát truy cập workload và mục đích | Xác định trust boundary và chính sách cho từng đường |
| Gắn nhãn nguồn nhưng mất nhãn ở dữ liệu dẫn xuất | Bản sao giảm mức bảo vệ không có căn cứ | Ghi lineage, quy tắc kế thừa và quy trình đánh giá lại |
| Mọi event mang nguyên đối tượng người dùng | Truyền quá nhiều PII cho các consumer | Dùng hợp đồng event theo mục đích, projection và aggregate |
| Bỏ qua retry/DLQ/trace | Payload có thể tồn tại lâu ở kênh lỗi | Kiểm kê đường xử lý lỗi và retention riêng |
| Đánh dấu “đã xóa” khi chỉ xóa bản chính | Dữ liệu còn trong cache, bản xuất, backup | Truy vết node, kiểm tra trạng thái xóa và phục hồi |
| Không quản lý owner hoặc trạng thái bằng chứng | Bản đồ lỗi thời và không ai chịu trách nhiệm | Có người xác nhận, ngày rà soát và review trigger |
| Tự nhận mọi kết quả tổng hợp là công khai | Có thể lộ dữ liệu qua nhóm nhỏ hoặc ghép nối | Đánh giá lại nhãn và rủi ro suy luận |

## 12. Bài tập vận dụng

Một hệ thống đặt lịch tư vấn thu email, tên hiển thị, thời gian hẹn và ghi chú tự do. Nó gửi thông báo qua email provider, cho phép chuyên viên xem lịch, có dashboard số lịch theo tuần và lưu error log. Một bản sao cơ sở dữ liệu đôi khi được dùng để kiểm thử lỗi.

**Yêu cầu:**

1. Vẽ DFD mức bối cảnh với người đặt lịch, hệ thống đặt lịch, chuyên viên, email provider và dashboard.
2. Vẽ DFD mức chi tiết có ít nhất các node: browser, API, DB, queue, mail provider, dashboard, log, backup và test.
3. Gán cho mỗi cạnh một `flow_id`, mục đích, danh sách trường, owner, trust boundary và quy tắc retention cần xác minh.
4. Chỉ ra các cạnh có thể loại `ghi_chu_tu_do` hoặc thay bằng giá trị ít chi tiết hơn.
5. Chỉ ra nơi cần đánh giá masking, phân quyền theo lịch được giao và khả năng dữ liệu nhạy cảm rơi vào log.
6. Xây dựng kịch bản xóa lịch hẹn đã hết mục đích, tính cả cache, file xuất, backup và đối tác trong phạm vi nghĩa vụ.

**Gợi ý kiểm tra:** email provider chỉ cần dữ liệu gửi thông báo; dashboard đếm lịch theo tuần thường không cần email và ghi chú; chuyên viên chỉ cần lịch được phân công và thông tin phục vụ buổi tư vấn; ghi chú tự do có thể chứa thông tin cá nhân nhạy cảm, cần nhãn, quyền và chính sách lưu giữ phù hợp. Môi trường test nên ưu tiên dữ liệu tổng hợp giả lập; không mặc nhiên sao chép production. Mỗi giả định chưa kiểm chứng cần được ghi rõ.

### Checklist hoàn thành Data Flow Inventory

- [ ] Đã xác định phạm vi hệ thống, nguồn dữ liệu và owner.
- [ ] Đã có danh sách node: actor, process, data store, đối tác.
- [ ] Đã gắn ID và mô tả trường/loại dữ liệu cho từng edge.
- [ ] Mỗi edge có mục đích cụ thể, hành động, tần suất và bên nhận.
- [ ] Đã đánh dấu các ranh giới tin cậy và điều kiện bảo vệ.
- [ ] Đã gắn nhãn phân loại và lưu lineage khi dữ liệu biến đổi.
- [ ] Đã kiểm tra khả năng giảm trường, lọc hàng, masking và tổng hợp.
- [ ] Đã kiểm kê log, queue, DLQ, cache, analytics, export, backup và môi trường test.
- [ ] Đã có retention, cách xóa/thu hồi và người phụ trách ở từng nơi lưu.
- [ ] Đã đánh dấu bằng chứng, trạng thái xác minh và điểm còn chưa biết.
- [ ] Đã xác định điều kiện kích hoạt rà soát lại khi có thay đổi schema, provider, mục đích hoặc người nhận.

## 13. Ghi nhớ

**Data flow là bản đồ chuyển động và vòng đời của dữ liệu**, không chỉ là sơ đồ lời gọi giữa các dịch vụ. Một inventory có giá trị khi giúp chỉ đúng **dữ liệu nào đi qua đâu, vì mục đích gì, ai nhận, nhãn và biện pháp bảo vệ nào áp dụng, dữ liệu tồn tại ở đâu và được xóa như thế nào**.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy dùng bản đồ này làm đường nối giữa **kiểm kê tài sản → phân loại nhạy cảm → mục đích sử dụng → minimization trên từng luồng → kiểm soát truy cập và chia sẻ → masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử**. Luồng chưa rõ mục đích hoặc chưa có bằng chứng nên được coi là việc phải điều tra, không phải mặc nhiên an toàn.

**Tham khảo định hướng:** Các kỹ thuật Data Flow Diagram và data lineage trong quản trị dữ liệu; nguyên tắc quản trị rủi ro của NIST Privacy Framework; hướng dẫn về data minimization và giới hạn mục đích trong các khung quyền riêng tư phù hợp; OWASP Logging Cheat Sheet để hạn chế dữ liệu nhạy cảm đi vào log. Khi triển khai thực tế, cần đối chiếu chính sách tổ chức và các quy định áp dụng.
