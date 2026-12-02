# Xác định nơi dữ liệu được lưu và xử lý

> **Chương:** Chuyển dữ liệu xuyên biên giới  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ mục đích, giảm thu thập, minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.  
> **Trọng tâm:** Xác định và kiểm chứng **địa điểm thực tế** nơi dữ liệu cá nhân được lưu, đọc, tính toán, chuyển tiếp, nhân bản, sao lưu hoặc truy cập, bao gồm hoạt động của nhà cung cấp cloud, SDK, nhà xử lý phụ và đội hỗ trợ từ xa. Kết quả là bản đồ luồng dữ liệu và hồ sơ địa điểm có thể kiểm tra, không chỉ một dòng “host tại region X” trên hợp đồng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **nơi dữ liệu được lưu (storage location)**, **nơi được xử lý (processing location)**, **nơi được truy cập (access location)** và **các tuyến truyền dữ liệu (transit path)**.
2. Giải thích vì sao **cloud region**, trụ sở nhà cung cấp, địa chỉ IP, miền DNS và nơi đặt khóa mã hóa **không tự trả lời đầy đủ** dữ liệu đang được lưu/xử lý ở đâu.
3. Phân biệt các khái niệm **data residency**, **data localization**, **data sovereignty** và **international/cross-border transfer** trong bối cảnh kỹ thuật và pháp lý.
4. Lập danh mục vị trí theo **mục đích xử lý, loại dữ liệu, hệ thống, bên nhận, subprocessor, loại hoạt động, quốc gia/khu vực, thời hạn và nguồn bằng chứng**.
5. Khảo sát đường dữ liệu từ browser/mobile đến API, database, queue, search, warehouse, CDN, logs/APM, backup/disaster recovery và vendor.
6. Hiểu rủi ro của **replication, failover, managed service, remote administration, SDK auto-collection, support access và export file** đối với ranh giới quốc gia.
7. Dùng cấu hình hạ tầng, audit, network observation, data contract, hợp đồng và xác nhận nhà cung cấp để **đối soát lời cam kết với hoạt động thực tế**.
8. Thiết kế ràng buộc vị trí bằng policy-as-code, change control, egress control và kiểm thử, nhưng nhận biết giới hạn của từng biện pháp.
9. Đánh giá nghĩa vụ chuyển dữ liệu theo **pháp luật áp dụng**, lấy GDPR Chương V và bối cảnh Việt Nam làm ví dụ, không suy kết luận pháp lý chỉ từ bản đồ kỹ thuật.
10. Áp dụng bản đồ vị trí vào privacy notice, DPIA/PIA, quyền của chủ thể dữ liệu, retention/xóa, incident response và chuyển đổi vendor.

## 1. Tình huống mở đầu: chọn region Singapore có nghĩa dữ liệu chỉ ở Singapore?

Nền tảng học trực tuyến giả định **LearningHub** cung cấp dịch vụ cho các trường tại Việt Nam. Nhóm hạ tầng cấu hình cơ sở dữ liệu chính ở **Singapore** và ghi vào tài liệu: “Mọi dữ liệu học viên được lưu trữ và xử lý tại Singapore”.

Sau đó, nhóm Privacy rà soát kiến trúc và thấy:

- Database chính ở Singapore, nhưng **bản sao disaster recovery** được đề xuất tại khu vực khác.
- Một công cụ **crash monitoring** nhận email hoặc đường dẫn cá nhân từ lỗi ứng dụng.
- SDK analytics trên web gửi event đến endpoint quốc tế do vendor vận hành.
- **CDN** có thể cache một số response chứa thông tin cá nhân nếu cấu hình sai.
- Backup/snapshot, search index và data warehouse có thể sử dụng vị trí riêng.
- Nhân viên hỗ trợ của vendor có khả năng **truy cập từ xa** vào môi trường production.
- File CSV xuất báo cáo được tải về laptop của nhân viên và chia sẻ cho khách hàng khác qua portal.
- Logs của gateway có IP, token hoặc dữ liệu URL và được chuyển sang một dịch vụ observability riêng.

Tuyên bố “tất cả chỉ ở Singapore” giờ không còn đủ cơ sở, dù database chính thực sự ở đó.

> **Nguyên tắc:** Để trả lời “dữ liệu ở đâu?”, cần xác định **dữ liệu nào**, **ở trạng thái nào**, **được thực hiện thao tác gì**, **bởi ai**, **tại nguồn/đích/đường trung gian nào**, **trong khoảng thời gian nào**, và **bằng chứng từ đâu**.

Bản đồ địa điểm dữ liệu là đầu vào cho quyết định privacy, an ninh, hợp đồng và pháp lý. Nó **không tự xác định hoạt động chuyển dữ liệu có hợp pháp hay không**.

## 2. “Nơi lưu” và “nơi xử lý” không đồng nghĩa

| Thuật ngữ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Storage at rest** | Byte/bản ghi/file nằm trên hạ tầng nào? | Database chính, object storage, snapshot, backup. |
| **Processing in use** | Dữ liệu được đọc, tính toán, biến đổi hoặc suy luận tại đâu? | Job analytics, AI inference, search worker, ETL. |
| **Data in transit** | Dữ liệu đi qua hệ thống/mạng và tới endpoint nào? | Mobile → API → vendor. |
| **Administrative/remote access** | Người hoặc dịch vụ nào có thể xem, giải mã hay thao tác từ vị trí nào? | Nhân viên support tại khu vực khác đọc hồ sơ. |
| **Replication and recovery** | Có bản sao/khả năng khôi phục ở đâu? | Read replica, cross-region backup, disaster recovery. |
| **Recipient or downstream processing** | Bên nào nhận, lưu hoặc tạo dữ liệu dẫn xuất? | Analytics processor, email provider, data warehouse. |
| **Temporary or transient data** | Dữ liệu tồn tại tạm trên disk, cache, RAM, queue ở đâu? | Worker temp file, message broker, edge cache. |
| **Control plane** | Thành phần điều khiển có xử lý metadata gì và ở đâu? | Cloud console, support ticket, diagnostic telemetry. |

Một tác vụ có thể xử lý ở nơi **khác nơi lưu**. Ví dụ dữ liệu từ DB ở Singapore được stream tới worker phân tích tại EU rồi kết quả về lại Singapore. Bản ghi nguồn vẫn nằm ở Singapore nhưng **quá trình xử lý và việc tiết lộ** không chỉ diễn ra tại đó.

### 2.1. Nơi đặt pháp nhân khác nơi xử lý

Vendor có trụ sở tại Hoa Kỳ không chứng minh mọi dữ liệu nằm ở Hoa Kỳ; ngược lại, vendor có pháp nhân tại Singapore không chứng minh nhân viên và subprocessors chỉ truy cập ở Singapore. Cần điều tra **pháp nhân thực hiện, dịch vụ cụ thể, data center và quyền truy cập thực tế**.

### 2.2. Các lớp vị trí thường khác nhau

- **Địa điểm người dùng:** người học truy cập từ Việt Nam, Nhật Bản hoặc quốc gia khác.
- **Địa điểm thiết bị:** thông tin được lưu trong app/browser cache.
- **Điểm nhận đầu tiên:** CDN edge, gateway, API endpoint.
- **Vị trí xử lý nghiệp vụ:** ứng dụng, worker và compute job.
- **Vị trí lưu chính:** DB/object storage.
- **Vị trí dự phòng:** replica, snapshot và backup.
- **Vị trí xử lý của bên nhận:** vendor và subprocessor.
- **Vị trí quản trị:** nhân sự hỗ trợ, quản trị cloud và hệ thống điều khiển.

Vì vậy, cần mô tả các lớp trên **thay vì chỉ một trường `country`**.

## 3. Residency, localization, sovereignty và cross-border transfer

Bốn khái niệm có liên quan nhưng **không thể dùng thay thế cho nhau**.

| Khái niệm | Ý nghĩa thực hành | Điểm dễ nhầm |
| --- | --- | --- |
| **Data residency** | Địa điểm/khu vực dữ liệu được lưu, hoặc phạm vi lưu/xử lý theo dịch vụ và cam kết cụ thể | Chọn region cho DB chưa bao phủ backup, support, telemetry. |
| **Data localization** | Yêu cầu đặt/lưu/xử lý một số dữ liệu tại địa điểm nhất định khi pháp luật hay hợp đồng quy định | Không mặc định mọi loại dữ liệu ở mọi nước phải localize. |
| **Data sovereignty** | Các quyền và nghĩa vụ pháp lý, quyền tài phán hoặc kiểm soát liên quan dữ liệu | Có server tại một nước không tự loại mọi luật/vai trò của nước khác. |
| **Cross-border/international transfer** | Hoạt động chuyển hoặc làm sẵn dữ liệu qua ranh giới pháp lý theo điều kiện pháp luật áp dụng | Không thể xác định chỉ bằng việc packet có đi qua router ở nước khác. |

### 3.1. Luật không phải là sơ đồ mạng

Một luồng request đi qua hạ tầng mạng quốc tế **không tự xác định** có một hoạt động “transfer” theo định nghĩa cụ thể của mọi đạo luật. Ngược lại, **truy cập từ xa** hoặc tiết lộ cho tổ chức ở nước ngoài có thể phát sinh nghĩa vụ dù không tạo file copy mới, tùy khuôn khổ.

### 3.2. “Tất cả ở một region” có thể là cam kết phạm vi hẹp

Một nhà cung cấp có thể cam kết chỉ **customer content at rest** ở region được chọn, trong khi hỗ trợ kỹ thuật, metadata điều khiển, logs hoặc subprocessors chịu quy định/phạm vi khác. Cần đọc **định nghĩa chính xác của cam kết**, không suy rộng.

### 3.3. Đừng dùng từ “local” khi chưa xác định phạm vi

Tuyên bố “dữ liệu tại Việt Nam” cần nói rõ: **raw learner records**, backups, analytics, metadata, xử lý AI, admin access hay chỉ database chính? Nếu không, người học và đối tác có thể hiểu sai.

## 4. Xác định đơn vị cần lập bản đồ: dữ liệu và hoạt động xử lý

Lập danh sách “AWS, email provider, analytics vendor” không đủ. Cần gắn mỗi vị trí với **loại dữ liệu, mục đích và thao tác**.

### 4.1. Mẫu đơn vị dữ liệu

| Hoạt động | Nhóm dữ liệu | Mục đích | Các dạng tồn tại |
| --- | --- | --- | --- |
| `course_progress` | ID học viên, lớp, bài hoàn thành, điểm | Tiếp tục học, báo cáo tiến độ | DB, replica, cache, warehouse, report. |
| `authentication` | Tài khoản, session metadata, IP khi phù hợp | Đăng nhập và bảo vệ truy cập | IAM, auth logs, security pipeline. |
| `optional_analytics` | Event sử dụng, device metadata | Phân tích tính năng tùy chọn | SDK buffer, collector, broker, vendor, warehouse. |
| `learning_recommendation` | Tiến độ, sở thích, feature suy luận | Gợi ý học tập theo điều kiện | Feature store, AI service, inference logs. |
| `support_case` | Nội dung ticket, tài liệu đính kèm | Hỗ trợ giải quyết vấn đề | Helpdesk, email, support console, attachments. |
| `certificate_export` | Tên, chứng chỉ, thời điểm | Cung cấp chứng chỉ/hồ sơ được chia sẻ | PDF, object storage, CDN, thiết bị người nhận. |
| `backup_restore` | Bản sao từ nhiều nguồn | Phục hồi dịch vụ | Snapshot, archive, DR environment. |

### 4.2. Bản đồ phải gồm cả dữ liệu dẫn xuất

Warehouse có thể tạo chỉ số `risk_of_dropout` từ lịch sử học; embeddings hoặc vector từ bài nộp vẫn có thể liên kết tới học viên. Khi dữ liệu được **biến đổi**, cần ghi nguồn và khả năng liên kết lại, không mặc định mất tính cá nhân.

### 4.3. Dữ liệu cá nhân của nhân viên cũng thuộc phạm vi

Access logs, support recordings và DLP telemetry có thể chứa dữ liệu của **nhân viên và nhà thầu**, không chỉ học viên. Nếu đưa chúng sang công cụ giám sát ở quốc gia khác, cần đánh giá riêng mục đích và tác động.

## 5. Bản đồ end-to-end từ thiết bị đến nơi lưu và xử lý

~~~mermaid
flowchart LR
    U["Học viên tại quốc gia A<br/>Web / Mobile"] --> EDGE["CDN / Edge / Gateway<br/>vị trí có thể biến đổi"]
    EDGE --> API["Learning API<br/>region ứng dụng"]
    API --> DB[("Primary DB<br/>region lưu chính")]
    DB --> REP[("Read Replica / DR<br/>region phụ")]
    DB --> BAK[("Backup / Snapshot<br/>đích retention")]
    API --> BROKER["Message Broker"]
    BROKER --> WH[("Warehouse / ETL<br/>region phân tích")]
    BROKER --> V["Analytics / AI Vendor<br/>vùng xử lý riêng"]
    API --> LOG["APM / Security Logs<br/>dịch vụ giám sát"]
    U --> SDK["SDK / Crash Reporter"]
    SDK --> V
    API --> OBJ[("Object Storage / Files")]
    OBJ --> CDN["Download Edge / CDN"]
    V --> SUB["Subprocessor / Remote Support"]
    WH --> BI["BI / Export"]
    BI --> REC["Người nhận / thiết bị khác"]
~~~

Sơ đồ chỉ minh họa. **Mỗi nút có thể có nhiều quốc gia/vùng**, và trạng thái phải được điều tra: có nơi chắc chắn, nơi được phép theo cấu hình, nơi chỉ có thể truy cập, nơi đã quan sát, nơi chưa xác minh.

### 5.1. Thêm lớp “ai có thể truy cập?”

Bên cạnh vị trí vật lý, hãy vẽ **vòng quyền truy cập** cho:

- Người dùng cuối.
- Nhân viên vận hành thuộc tổ chức.
- Nhân viên hỗ trợ vendor.
- Nhà xử lý phụ hoặc nhà cung cấp dịch vụ điều khiển.
- API/service account.
- Cơ quan có thẩm quyền trong tình huống có yêu cầu được đánh giá.

Khả năng truy cập không tự chứng minh truy cập đã xảy ra; cần phân biệt **potential access** và **observed access**.

## 6. Cloud region, availability zone và ranh giới của dịch vụ managed

Một region cloud thường là vùng địa lý được nhà cung cấp định nghĩa. **Availability zone (AZ)** là đơn vị phân vùng khả dụng trong region theo cách provider triển khai. Tuy nhiên, vùng của **mỗi dịch vụ** có thể được cấu hình khác nhau.

### 6.1. Những câu hỏi với từng dịch vụ

| Dịch vụ | Những vị trí phải kiểm tra |
| --- | --- |
| Managed database | Primary, read replicas, automated backups, snapshots, PITR logs. |
| Object storage | Bucket location, versioned objects, replication, lifecycle destinations. |
| Compute/container | Region cluster/nodes, worker jobs, image build logs, temp disks. |
| Serverless functions | Region thực thi, triggers, event destinations, logs. |
| Queues/streaming | Broker region, retention, DLQ, cross-region mirror. |
| Search | Index region, replicas, ingest pipelines, snapshots. |
| Warehouse | Compute region, storage region, data shares, exports, connected notebooks. |
| Secret manager/KMS | Nơi giữ secrets/key material và các dịch vụ thực sự đọc/giải mã. |
| Observability | Logs/metrics/traces ingest, lưu, truy vấn và người có quyền. |
| Identity/control plane | Metadata tài khoản, auth logs, support data và phạm vi xử lý của provider. |

### 6.2. “Project region” không nhất thiết bao phủ mọi tài nguyên

Một ứng dụng có thể deploy backend ở region X nhưng object bucket, telemetry exporter hoặc kho backup ở region Y. **Kiểm tra từng tài nguyên**, đặc biệt dịch vụ có cấu hình mặc định/quy tắc region riêng.

### 6.3. Kiểm tra tài nguyên không có vị trí rõ

Có dịch vụ global, multi-region hoặc edge. Không ép một giá trị country duy nhất cho chúng. Lưu:

- Phạm vi vị trí **được nhà cung cấp công bố**.
- Vị trí **cấu hình cho dữ liệu khách hàng**.
- Những nhóm metadata/operations **ngoài cam kết**.
- Phần chưa thể chứng minh và phương án quản trị.

## 7. Primary, replicas, snapshots, backups và disaster recovery

Chọn DB chính tại một region không quyết định vị trí các bản sao.

### 7.1. Một bảng có thể tồn tại ở nhiều dạng

| Bản sao | Khi nào phát sinh | Vị trí cần ghi |
| --- | --- | --- |
| Primary database | Giao dịch bình thường | Region của cluster chính. |
| Read replica | Tăng hiệu năng/availability | Có thể khác AZ hoặc region. |
| Logical replication/CDC | Streaming tới hệ khác | Nguồn, connector, broker, sink. |
| Automated backup | Sao lưu định kỳ | Backup storage/retention region theo chính sách dịch vụ. |
| Manual snapshot | Backup ad hoc trước migration | Bucket/account và region được chọn. |
| Disaster recovery copy | Chuyển đổi khi sự cố | Vị trí secondary hoặc failover site. |
| PITR/WAL logs | Khôi phục tại thời điểm | Kho transaction logs, TTL và khả năng restore. |
| Export/migration dump | Thử nghiệm/đổi nhà cung cấp | Worker temp, file, đích import. |

### 7.2. Sao lưu qua region là một luồng riêng

Một tùy chọn “cross-region backup” có thể tạo **bản sao dữ liệu cá nhân** mới. Nó cần được xem trong data map, hợp đồng, điều kiện chuyển dữ liệu và retention; không chỉ tài liệu DR.

### 7.3. Failover thay đổi nơi xử lý thực tế

Nếu sự cố kích hoạt failover sang region phụ, dữ liệu và workload có thể **được xử lý** ở vị trí khác với ngày thường. Lập bản đồ nên ghi:

- `normal_location` và `failover_location`.
- Điều kiện trigger.
- Những service nào chuyển theo.
- Quyền truy cập và encryption.
- Bằng chứng diễn tập.
- Quy trình chuyển lại và cleanup.

### 7.4. Restore có thể tái xuất hiện dữ liệu đã xóa

Một snapshot cũ có thể chứa dữ liệu đã được xóa hoặc consent đã rút. Ngoài yếu tố vị trí, cần **replay/đối soát trạng thái quyền mới hơn** trước khi phục hồi phục vụ xử lý thông thường.

## 8. CDN, edge caching và nội dung trả về trình duyệt

CDN phân phối dữ liệu qua điểm mạng gần người dùng. Với nội dung tĩnh công khai, điều này thường ít nhạy cảm hơn. Nhưng response có dữ liệu cá nhân có thể bị cache hoặc log tại edge.

### 8.1. Các lớp cần kiểm tra

- Edge nhận request và có thể nhìn thấy **IP, URL, headers**.
- Cache có thể giữ file hoặc response.
- CDN có thể log request metadata.
- Edge functions có thể thực thi logic.
- Response có thể đi qua hệ thống bảo vệ bot/WAF và phân tích.
- Những tính năng hình ảnh/video có thể chuyển đổi nội dung ở edge.
- Link tải file có thể bị preview/scan bởi bên thứ ba.

### 8.2. Ví dụ lỗi cache

API `GET /me/progress` trả dữ liệu cá nhân nhưng CDN được cấu hình cache public theo URL. Người dùng sau có thể nhận nội dung người trước hoặc bản sao được phục vụ ở nhiều quốc gia.

Khắc phục cần **authorization, cache key/scope, cache-control, cấu hình không cache dữ liệu riêng tư khi không có cơ chế an toàn**, và kiểm thử thực tế. Không dựa duy nhất vào việc đổi hostname.

### 8.3. “Không lưu lâu” vẫn có thể là xử lý

Dữ liệu tạm tại edge hoặc RAM có thể vẫn là một phần hoạt động xử lý. Phải đánh giá theo mục đích, điều kiện và phạm vi pháp lý, chứ không chỉ hỏi dữ liệu được lưu trên disk hơn một ngày hay không.

## 9. Telemetry, analytics SDK, crash reporting và logs

Đây là những đường xuất dữ liệu xuyên biên giới thường bị bỏ sót vì không xuất hiện trong sơ đồ database.

### 9.1. SDK trên thiết bị

Một SDK có thể:

- Gửi event ngay khi ứng dụng mở.
- Tự thu installation ID, thiết bị, URL, referrer hoặc IP qua request.
- Ghi vào local buffer khi offline rồi gửi sau.
- Dùng endpoint của vendor do chính vendor định tuyến.
- Gửi tới các subprocessor khác cho phân tích/quản lý logs.

Cần kiểm tra **payload và metadata thực tế**, cả khi người dùng từ chối lựa chọn analytics tùy chọn, và phân biệt mục đích **bảo mật/vận hành** với **phân tích sản phẩm**.

### 9.2. Crash và error logs

Một stack trace có thể vô tình chứa token, email, tên bài học, full URL hoặc nội dung nhập. Nếu được gửi tới dịch vụ giám sát ở quốc gia khác, đường này có thể tạo vị trí xử lý mới. Nên **sanitize tại nguồn**, giới hạn trường và retention.

### 9.3. Log hạ tầng

Gateway/CDN/WAF/APM có thể sinh dữ liệu cá nhân từ IP, user-agent, trace IDs và request paths dù app không chủ động đưa những trường ấy vào JSON. Hãy kiểm kê **server-observed metadata**, không chỉ schema nghiệp vụ.

### 9.4. Không coi “đã anonymize” là kết luận từ tên nhãn

Hash email, installation ID ngẫu nhiên hoặc aggregate nhóm nhỏ có thể vẫn liên kết tới một người. Cần đánh giá khả năng liên kết với dữ liệu khác và bối cảnh của vendor.

## 10. Data warehouse, ETL, BI và dịch vụ AI

Một pipeline phân tích có thể nhân bản dữ liệu từ nơi lưu chính sang nhiều khu vực:

~~~text
Primary learning database (region A)
  -> change data capture connector (region A/B)
  -> event broker (region B)
  -> ETL compute (region C)
  -> analytical warehouse (region C)
  -> dashboard cache (global/edge)
  -> scheduled CSV report (object storage region D)
  -> authorized recipient (country E)
~~~

**Cần ghi cả compute lẫn storage**. Một warehouse có kho lưu ở khu vực này nhưng job hoặc notebook có thể được đặt ở khu vực khác tùy dịch vụ và cấu hình.

### 10.1. AI inference và training

Với một dịch vụ AI, cần phân biệt:

- Input prompt, tài liệu hoặc feature được gửi.
- Nơi mô hình xử lý inference.
- Nơi giữ logs/telemetry hoặc dữ liệu tạm.
- Dữ liệu có được dùng để training/fine-tuning hay không theo điều kiện dịch vụ.
- Embeddings, vector store, model outputs và các bản export.
- Nhân viên/vendor support có thể truy cập.
- Nhà xử lý phụ/GPU provider và vùng xử lý.

Một tuyên bố “model được cung cấp từ region X” không tự chứng minh **prompt logs, support, embeddings và subprocessors** đều chỉ ở X.

### 10.2. Dữ liệu dẫn xuất cần có vị trí và retention

Nếu hệ thống tạo `learner_risk_score` từ hành vi học, nó có thể vẫn là dữ liệu cá nhân hoặc dữ liệu có tác động lớn. Đừng chỉ lập vị trí cho raw events mà bỏ feature store, notebook output hoặc model evaluation datasets.

## 11. Truy cập từ xa và nơi nhân viên/vendor làm việc

Một database vẫn lưu tại Việt Nam, nhưng admin ở quốc gia khác có thể đăng nhập và đọc nội dung. Về kỹ thuật, dữ liệu được **sẵn có để truy cập** ở phạm vi khác. Phân tích pháp lý cụ thể phải xét vai trò bên truy cập, luồng cung cấp dữ liệu và định nghĩa chuyển dữ liệu trong luật áp dụng.

### 11.1. Những tình huống thường gặp

| Tình huống | Vị trí cần xem | Phân biệt cần giữ |
| --- | --- | --- |
| Nhân viên cùng pháp nhân đi công tác và truy cập VPN | Vị trí truy cập, thiết bị, dữ liệu hiển thị hoặc cache | Không tự kết luận đây là transfer theo mọi luật. |
| Bên xử lý độc lập ở nước khác được cấp console | Tổ chức nhận, nơi thao tác và dữ liệu có thể xem | Có thể liên quan transfer/disclosure và điều kiện pháp lý. |
| Support vendor xử lý ticket chứa ảnh hồ sơ | Helpdesk, tài liệu, vùng truy cập | Data copied vào ticket khác với chỉ quyền xem DB. |
| Nhà thầu phụ điều tra sự cố từ xa | Vùng truy cập, logs, hình chụp, file download | Có nguy cơ bản sao mới. |
| On-call dùng thiết bị cá nhân | Endpoint, local cache, logs | Cần chính sách thiết bị và quyền. |

### 11.2. Access location không thay location của bản ghi

Nên lưu riêng:

- `physical_storage_location`.
- `compute_execution_location`.
- `authorized_access_locations`.
- `observed_access_locations`.
- `recipient_legal_entity`.

Một người có thể có quyền truy cập nhưng **chưa từng đọc** dữ liệu. Ghi **khả năng** và **sự kiện đã xảy ra** thành các lớp khác nhau.

### 11.3. Kiểm soát phù hợp

IAM/least privilege, just-in-time access, session management, export limits, logging giảm dữ liệu, thiết bị quản lý, kiểm tra approved countries trong bối cảnh và điều kiện hợp lệ. Geo-blocking theo IP có thể hỗ trợ nhưng **không phải bằng chứng pháp lý tuyệt đối** và có thể sai do VPN/proxy/định tuyến.

## 12. Control plane, support metadata và dữ liệu hệ thống

Một số dịch vụ cam kết về **customer data** nhưng metadata vận hành được xử lý ở nơi khác.

### 12.1. Cần phân biệt

- **Data plane:** DB records, object content, runtime request payload.
- **Control plane:** metadata cấu hình dịch vụ, resource names, support console, billing/usage data.
- **Security/observability plane:** audit events, access logs, error traces, threat signals.
- **Support channels:** ticket, email, screenshot, diagnostic dump.
- **Identity plane:** tài khoản quản trị, nhóm/quyền và thông tin người dùng dịch vụ.

Không phải mọi metadata đều là dữ liệu cá nhân, nhưng tên tài nguyên, email admin, IP, tenant ID hoặc identifiers có thể liên quan cá nhân.

### 12.2. Đọc tài liệu dịch vụ theo đúng loại dữ liệu

Một cloud provider có thể có chính sách region cho **customer content at rest** khác với chính sách support/operations. Cần yêu cầu tài liệu có version, service-specific scope và điều khoản về metadata; không suy rộng từ một trang marketing chung.

### 12.3. Tránh đặt dữ liệu cá nhân trong tên tài nguyên

Ví dụ bucket tên `reports-email-person@example.test` hoặc queue chứa tên học viên có thể làm dữ liệu cá nhân xuất hiện trong control plane/log. Dùng ID không mang nghĩa cá nhân và giữ mapping ở nguồn có quyền.

## 13. Nhà xử lý, subprocessor và các bên nhận theo địa điểm

Bản đồ quốc gia phải đi cùng **bản đồ pháp nhân và vai trò**.

| Thông tin | Cần lưu |
| --- | --- |
| Bên nhận | Tên pháp nhân và dịch vụ cụ thể. |
| Vai trò | Processor, independent controller, joint controller hoặc loại khác sau khi đánh giá. |
| Hoạt động | Mục đích, loại dữ liệu, nhóm chủ thể, action. |
| Vị trí | Storage, compute, support, backup, subprocessor và vùng chuyển. |
| Điều kiện | Hợp đồng/DPA, chỉ dẫn, cơ chế chuyển dữ liệu khi áp dụng. |
| Retention | Raw, derived, logs, backup và thời hạn. |
| Quyền | Hỗ trợ DSAR, deletion, stop processing và audit evidence. |
| Thay đổi | Thông báo subprocessor/region, owner, thời điểm hiệu lực. |
| Bằng chứng | Contract annex, vendor docs, config, traffic/inventory test. |

### 13.1. Đừng chỉ hỏi vendor “Data center ở đâu?”

Hãy hỏi:

- Khách hàng có thể cấu hình region nào cho **data at rest**?
- Dịch vụ có xử lý dữ liệu ở vùng khác không?
- Logs, metadata, telemetry, backup, DR ở đâu?
- Ai có thể truy cập từ xa và từ đâu?
- Subprocessors nào xử lý từng nhóm dữ liệu?
- Điều gì thay đổi khi region failover?
- Có khả năng giới hạn quốc gia xử lý/hỗ trợ không?
- Thay đổi được thông báo và có cần phê duyệt/phản đối không?
- Có evidence cho cấu hình hiện hành và các thay đổi không?

### 13.2. Không coi DPA đã ký là bằng chứng vận hành

DPA mô tả nghĩa vụ nhưng không chứng minh SDK, replication hoặc backup đúng giới hạn. Cần **kết hợp điều khoản, data map, cấu hình và kiểm tra thực tế**.

## 14. Lập “Location and Transfer Register” có thể kiểm toán

Một bảng “Region: Singapore” không đủ. Nên có **register cho từng hoạt động và bản sao**.

### 14.1. Trường gợi ý

| Trường | Công dụng |
| --- | --- |
| `record_id` | ID vị trí/luồng ổn định. |
| `processing_activity_id` / `purpose_id` | Hoạt động và mục đích xử lý. |
| `data_categories` | Loại dữ liệu và mức nhạy cảm. |
| `source_system` / `destination_system` | Bước đi của dữ liệu. |
| `recipient_legal_entity` / `role` | Ai xử lý và vai trò được đánh giá. |
| `action` | Thu, đọc, lưu, truyền, phân tích, backup, export, xóa. |
| `storage_locations` | Vị trí lưu chính, replica, snapshot. |
| `processing_locations` | Compute/inference/ETL region. |
| `support_access_locations` | Những vùng được phép truy cập; tách observed nếu có. |
| `transit_and_edge_scope` | Endpoint/edge nếu xác định được. |
| `subprocessors` | Bên phụ và phạm vi. |
| `legal_review_ref` | Đánh giá yêu cầu chuyển/localization khi cần. |
| `contract_and_instruction_refs` | DPA, transfer terms, approved instructions. |
| `retention_and_deletion_ref` | Vòng đời và quyền dữ liệu. |
| `evidence_refs` | Tài liệu/cấu hình/test/monitor. |
| `confidence` / `unknowns` | Độ tin cậy, phần chưa rõ. |
| `owner` / `last_reviewed_at` | Trách nhiệm và tính thời sự. |

### 14.2. Ví dụ YAML

~~~yaml
record_id: LOCATION-EXAMPLE-042
processing_activity_id: course_progress_reporting
purpose_id: course_management

data:
  categories:
    - learner_reference
    - course_progress
    - released_scores
  classification: PERSONAL_DATA
  subject_groups:
    - registered_learners

flow:
  source_service: learning_api
  destination_service: reporting_warehouse
  operation:
    - replicate
    - aggregate
  recipient_legal_entity_ref: approved_reporting_processor
  recipient_role_assessment_ref: ROLE_REVIEW_REQUIRED

location:
  primary_storage:
    jurisdiction: Singapore
    cloud_region_ref: configured_region_example
    confidence: CONFIG_VERIFIED
  compute_processing:
    jurisdictions:
      - Singapore
    confidence: CONFIG_VERIFIED
  backup_locations:
    - jurisdiction: UNKNOWN_PENDING_VERIFICATION
      confidence: UNCONFIRMED
  authorized_remote_support:
    - jurisdiction: REGION_SET_REQUIRES_VENDOR_EVIDENCE
      confidence: CONTRACT_ONLY
  transient_edge_locations:
    status: GLOBAL_OR_VARIABLE_SCOPE_REQUIRES_REVIEW

governance:
  contract_ref: EFFECTIVE_DPA_REQUIRED
  transfer_assessment_ref: APPLICABLE_LEGAL_REVIEW_REQUIRED
  approved_instruction_ref: APPROVED_WORK_ORDER_REQUIRED
  retention_policy_ref: APPROVED_RETENTION_REQUIRED
  rights_workflow_ref: COURSE_PROGRESS_RIGHTS_FLOW
  accountable_owner: reporting_data_owner

evidence:
  configuration_ref: restricted-cloud-config-snapshot
  vendor_document_ref: latest-verified-service-description
  runtime_observation_ref: restricted-network-test
  evidence_reviewed_at: "2026-11-30T03:00:00Z"

status: INCOMPLETE_REVIEW
open_questions:
  - "Xác định vị trí backup và vùng hỗ trợ truy cập từ xa"
  - "Đối chiếu yêu cầu chuyển dữ liệu theo hoạt động và pháp luật áp dụng"
~~~

Dữ liệu ví dụ **không phải thông tin cấu hình có thật của nhà cung cấp**. Không được đổi `UNKNOWN_PENDING_VERIFICATION` thành Singapore theo giả định.

### 14.3. Một activity có thể có nhiều bản ghi địa điểm

Có thể dùng **một record cho mỗi cạnh luồng** hoặc mỗi datastore/copy quan trọng. Tránh ép toàn bộ pipeline vào một ô `location` để rồi không thể biểu diễn backup và vendor.

## 15. Mức độ tin cậy và cách nêu điều chưa biết

Một bản đồ tốt không giấu khoảng trống. Dùng trạng thái thể hiện **đã biết bằng cách nào**.

| Trạng thái gợi ý | Ý nghĩa |
| --- | --- |
| `CONFIG_VERIFIED` | Cấu hình dịch vụ/tài nguyên được đọc từ nguồn có quyền và đủ version. |
| `RUNTIME_OBSERVED` | Một lần hoặc giai đoạn giám sát quan sát được đích/luồng. |
| `VENDOR_ATTESTED` | Vendor xác nhận theo nội dung, phạm vi và thời điểm xác định. |
| `CONTRACT_ONLY` | Có cam kết hợp đồng, chưa có chứng cứ kỹ thuật đầy đủ. |
| `DOCUMENTATION_ONLY` | Tài liệu chung nói về khả năng, chưa xác nhận config của tenant. |
| `INFERRED` | Suy luận dựa trên hạ tầng/metadata, chưa kiểm chứng trực tiếp. |
| `UNKNOWN` | Thiếu dữ liệu, không được tự giả định. |
| `CONTRADICTORY` | Cấu hình, hợp đồng và quan sát không nhất quán. |
| `STALE` | Bằng chứng trước thay đổi hoặc hết hạn review. |

### 15.1. “Observed” không có nghĩa thấy mọi nơi

Một network test trong 10 phút trên Web không chứng minh mobile offline, backup job ban đêm, disaster recovery hoặc console vendor không tạo luồng khác. Cần ghi **phạm vi và thời gian**.

### 15.2. Địa chỉ IP không phải chứng cứ địa lý tuyệt đối

Một IP có thể được gán theo đăng ký, anycast, proxy, CDN hoặc routing khác vị trí tính toán/lưu dữ liệu. GeoIP, traceroute và DNS là **tín hiệu để điều tra**, không đủ kết luận quốc gia xử lý của mọi dịch vụ hoặc nghĩa vụ chuyển dữ liệu.

### 15.3. Hợp đồng cũng có thể lỗi thời

Điều khoản cũ nêu region A; vendor chuyển workload hoặc subprocessor sau một lần nâng cấp. Cần **version, effective date, change notice và test lại**.

## 16. Phương pháp thu bằng chứng về nơi lưu/xử lý

Không có một phương pháp nào bao phủ tất cả. Kết hợp nhiều nguồn:

### 16.1. Cấu hình hạ tầng

- Danh mục tài nguyên cloud theo account/project/subscription.
- Region/zone của DB, buckets, clusters, serverless, queues.
- Replication, snapshots, backup destination, DR failover.
- KMS/secret manager, logs, telemetry exporters.
- Kết nối peering, endpoints và data sharing.
- IaC state/policy và lịch sử triển khai.

### 16.2. Bằng chứng network và ứng dụng

- Endpoint SDK/API thực sự gọi.
- DNS và hostname của bên nhận.
- Egress logs/flow logs trong phạm vi phù hợp.
- Test payload được giảm dữ liệu; không cần dùng hồ sơ thật.
- Sự kiện retry/offline/batch ngoài thời điểm quan sát trực tuyến.
- Headers, redirects hoặc API calls phụ do SDK tự sinh.

### 16.3. Hồ sơ nhà cung cấp

- Service-specific data residency docs.
- DPA/processing schedule, subprocessor list.
- Hợp đồng về region, remote support, backup, incident.
- Vendor attestation/assurance report có phạm vi cụ thể.
- Cơ chế yêu cầu thông tin/thông báo thay đổi.

### 16.4. Evidence từ vận hành

- Runbook backup/restore và kết quả diễn tập.
- Job execution region trong logs được giới hạn.
- Data lineage từ catalog, warehouse ETL.
- Audit access từ nhân viên/vendor với quyền hẹp.
- Review của Data/Privacy/Security/Legal có kết luận và giới hạn.

**Không nên xuất full logs hoặc hồ sơ cá nhân chỉ để minh họa “dữ liệu đã đi đâu”.** Có thể dùng resource IDs, sample giả, cấu hình và metadata đủ cho kiểm chứng.

## 17. Policy-as-code để giới hạn region

Một lớp phòng ngừa hữu ích là xác định **region allowlist và điều kiện tạo tài nguyên** cho hoạt động dữ liệu có phạm vi đã được phê duyệt.

### 17.1. Ví dụ policy minh họa

~~~yaml
data_location_policy:
  policy_id: learner_data_region_policy
  version: "2026.11"
  processing_activity_id: course_progress

  allowed_storage_regions:
    - approved_primary_region
    - approved_dr_region

  allowed_compute_regions:
    - approved_primary_region

  backups:
    cross_region_copy: approval_required
    destination_registry_required: true

  third_party_transfer:
    require_recipient_registry: true
    require_purpose_approval: true
    require_legal_review_when_applicable: true

  observability:
    raw_personal_payloads: prohibited_by_default
    destination_approval: required

  deployment:
    block_unapproved_resource_region: true
    require_evidence_on_region_change: true

  governance:
    owner: platform_data_owner
    review_on:
      - new_region
      - new_subprocessor
      - new_sdk
      - new_recovery_target
      - new_sensitive_field
~~~

Đây là **YAML khái niệm**, không phải cấu hình trực tiếp của cloud provider. Các `approved_*` là những quyết định phải được ban hành trước khi triển khai.

### 17.2. Vì sao policy-as-code chưa đủ?

Nó có thể chặn IaC tạo DB ở region sai nhưng không tự thấy:

- Vendor SDK tự gửi dữ liệu.
- Nhân viên export CSV sang nơi khác.
- Managed service xử lý metadata theo quy tắc riêng.
- Remote support được quyền xem dữ liệu.
- DNS/CDN global hoặc failover.
- Bản sao phát sinh ngoài hạ tầng IaC quản lý.

Cần **monitoring, contract governance, data loss controls và kiểm toán** đi cùng.

### 17.3. Không biến “allow region” thành đánh giá pháp lý tự động

Một region nằm trong allowlist kỹ thuật không có nghĩa mọi chuyển dữ liệu tới đó đáp ứng luật. Có thể còn yêu cầu về **vai trò, mục đích, điều kiện chia sẻ, cơ chế chuyển, thông báo và quyền cá nhân**.

## 18. Bảo vệ đường truyền, endpoint và quyền egress

Nếu đã xác định những bên nhận được duyệt, cần hạn chế việc truyền tới nơi khác trong phạm vi khả thi.

| Biện pháp | Giá trị | Giới hạn |
| --- | --- | --- |
| **Egress allowlist** | Giảm kết nối tới endpoint không được duyệt | Endpoint đổi/IP chia sẻ/CDN làm kiểm soát phức tạp; không chứng minh nơi lưu. |
| **Private connectivity/endpoints** | Giảm đường truyền công cộng trong một số kiến trúc | Không tự xác định toàn bộ nơi xử lý của managed service. |
| **TLS/mã hóa khi truyền** | Giảm nguy cơ đọc/sửa nội dung trên đường | Không loại bỏ khả năng bên nhận xử lý ở region khác. |
| **Schema allowlist** | Chặn trường cá nhân ngoài mục đích | Không tự kiểm soát metadata mạng hoặc vendor secondary use. |
| **Recipient registry** | Biết bên nhận hợp lệ và owner | Cần kiểm tra SDK, network và change events. |
| **DLP** | Hỗ trợ phát hiện/chặn file/payload nhạy cảm theo kênh | Không bao phủ mọi luồng và có false positives. |
| **Access control/JIT** | Hạn quyền remote support và export | Không ngăn hoàn toàn hành vi người có quyền nếu thiếu kiểm soát mục đích. |
| **Audit** | Giải trình luồng hoặc sự kiện | Log thiếu độ phủ không chứng minh không có chuyển dữ liệu. |

### 18.1. Phân biệt transit với endpoint thực sự

Packet đi qua router trong một nước không có nghĩa nội dung được lưu hoặc xử lý ở đó. Một hostname đặt tên theo quốc gia cũng không chứng minh máy chủ hoạt động ở nước ấy. **Tập trung vào người nhận, dịch vụ, lưu/compute và quyền truy cập**, dùng network route như bằng chứng hỗ trợ.

### 18.2. Giới hạn cần được kiểm thử khi lỗi

Nếu destination policy service không trả lời, ứng dụng có thể **fail-open** và gửi tới fallback endpoint ngoài phạm vi. Phải xác định hành vi an toàn khi dịch vụ region/recipient validation lỗi, không tự cho phép truyền dữ liệu nhạy cảm để “giữ tính năng chạy”.

## 19. Mã hóa, KMS và vị trí khóa không giải quyết một mình vấn đề

Mã hóa giúp giảm rủi ro truy cập trái phép, nhưng **không biến dữ liệu thành vô danh** và không tự xác định nơi xử lý.

### 19.1. Cần xem riêng ba nơi

1. **Nơi ciphertext được lưu:** bucket/database region.
2. **Nơi khóa và hệ thống quản lý khóa hoạt động:** key management location và người có quyền.
3. **Nơi dữ liệu được giải mã/xử lý:** compute, admin console, vendor job hoặc endpoint người nhận.

Một database ở region A với KMS ở region A vẫn có thể được **dịch vụ xử lý ở region B giải mã và dùng**, nếu kiến trúc và quyền cho phép.

### 19.2. Dùng BYOK/CMEK không tự chứng minh localization

Bring Your Own Key và Customer-Managed Encryption Keys có thể cải thiện quyền quản trị nhưng không thay phân tích **địa điểm lưu, tính toán, nhân bản và quyền của processor**. Không tuyên bố “khóa ở Việt Nam nên dữ liệu không ra ngoài Việt Nam” nếu luồng thực tế khác.

### 19.3. Khi đánh giá biện pháp bảo vệ bổ sung

Tùy loại chuyển dữ liệu và luật áp dụng, mã hóa, pseudonymization, tách khóa, hạn truy cập hoặc kỹ thuật khác có thể là biện pháp cần cân nhắc. Hiệu quả phụ thuộc **ai có thể giải mã, dữ liệu có cần xử lý ở dạng rõ, mục đích và mô hình đe dọa**.

## 20. Chương V GDPR và khái niệm “transfer” cần xác định đúng

Đối với những hoạt động chịu **GDPR**, Chương V (Điều 44–49) điều chỉnh việc chuyển dữ liệu cá nhân tới nước thứ ba hoặc tổ chức quốc tế khi thỏa điều kiện phạm vi tương ứng. Có các cơ chế được quy định như quyết định bảo đảm mức độ bảo vệ đầy đủ (`adequacy`), các biện pháp bảo đảm thích hợp (ví dụ các loại điều khoản hợp đồng chuẩn phù hợp) và những ngoại lệ được quy định cho tình huống cụ thể.

### 20.1. Không đánh giá chuyển dữ liệu chỉ theo vị trí server

Để xác định có một **GDPR Chapter V transfer**, cần xét quy tắc và hướng dẫn hiện hành về **bên xuất dữ liệu, bên nhập dữ liệu, việc tiết lộ/làm sẵn dữ liệu, vai trò pháp lý và nơi đặt bên nhận**. Những yếu tố như “nhân viên cùng pháp nhân làm việc từ nước khác” có thể có cách phân loại khác với việc trao dữ liệu cho một pháp nhân processor riêng ở nước thứ ba, dù vẫn có rủi ro an ninh/privacy.

### 20.2. Adequacy, công cụ bảo đảm và đánh giá điều kiện thực tế

Không thể áp một nhãn “SCC signed” rồi suy mọi chuyển dữ liệu đều hợp lệ. Cần kiểm tra:

- Dòng chuyển và pháp nhân/role đúng phạm vi.
- Cơ chế pháp lý phù hợp và văn bản đang có hiệu lực.
- Đánh giá yêu cầu bổ sung khi cần theo luật/hướng dẫn.
- Các biện pháp kỹ thuật/tổ chức và khả năng thực thi.
- Subprocessors và các lần chuyển tiếp.
- Thay đổi pháp luật hoặc đường dữ liệu.

### 20.3. Không đồng nhất DPA với cơ chế chuyển

DPA theo quan hệ controller–processor và thỏa thuận/biện pháp liên quan chuyển dữ liệu có thể cùng cần, nhưng **không thay thế lẫn nhau**.

### 20.4. Tránh khẳng định “mọi remote access đều là transfer”

Một số hoạt động remote access có thể thuộc tiêu chí chuyển dữ liệu theo quy định và vai trò thực tế; một số khác không thỏa cùng tiêu chí. Trong mọi trường hợp, **khả năng truy cập và mức bảo vệ dữ liệu** vẫn phải được quản trị.

## 21. Bối cảnh Việt Nam và nhiều thị trường: không suy đoán quy định localization

Khi xử lý dữ liệu cá nhân liên quan Việt Nam, cần đối chiếu **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, các văn bản hướng dẫn có hiệu lực tại thời điểm thực hiện và các quy định khác có liên quan theo ngành/ngữ cảnh.

Những câu hỏi cần được Legal/Privacy làm rõ:

- Tổ chức và hoạt động nào thuộc phạm vi điều chỉnh?
- Định nghĩa/điều kiện nào áp dụng đối với **chuyển dữ liệu ra nước ngoài**?
- Có yêu cầu đánh giá, hồ sơ, thông báo, phê duyệt hoặc ngoại lệ nào không?
- Có yêu cầu **lưu trữ nội địa** nào áp dụng cho loại dịch vụ/dữ liệu/tổ chức này không?
- Quy định về các hoạt động riêng như viễn thông, an ninh mạng, tài chính hoặc trẻ em có liên quan không?
- Cần đánh giá cách xử lý dữ liệu **tại nước ngoài, bởi processor, hoặc qua remote access** thế nào?
- DPA, hợp đồng khách hàng và notice đã phản ánh đúng thực tế chưa?
- Khi nhiều luật cùng áp dụng, có giới hạn xung đột, cơ chế chuyển và trách nhiệm nào cần xử lý?

### 21.1. Không dùng một câu “Việt Nam yêu cầu mọi dữ liệu phải ở Việt Nam”

Đó là một khẳng định quá rộng nếu chưa xác định **loại dữ liệu, chủ thể, pháp nhân, ngành, phạm vi và quy định hiệu lực**. Có những nghĩa vụ khác nhau giữa quản lý chuyển dữ liệu, lưu trữ nội địa, an ninh hệ thống và hồ sơ đánh giá. Không suy từ một yêu cầu cụ thể thành yêu cầu chung cho toàn bộ dữ liệu.

### 21.2. Khác biệt giữa cam kết thương mại và yêu cầu luật

Khách hàng có thể yêu cầu “toàn bộ dữ liệu của chúng tôi chỉ được xử lý ở nước X” theo hợp đồng, **ngay cả khi luật không đặt điều kiện tương tự cho mọi hoạt động**. Khi đó vẫn cần thực hiện đúng cam kết; nếu không đáp ứng thì không được mô tả sai.

### 21.3. Đây không phải bài tư vấn pháp lý

Bản đồ kỹ thuật giúp luật sư/Privacy đưa ra quyết định có căn cứ. Nó **không thay** việc kiểm tra quy định hiện hành và hồ sơ có tính pháp lý cho một giao dịch cụ thể.

## 22. Transfer Impact Assessment và đánh giá tác động quyền riêng tư

Tùy luật, rủi ro và cơ chế chuyển, có thể cần **Transfer Impact Assessment (TIA)**, DPIA/PIA hoặc đánh giá tương ứng. Các loại đánh giá này có mục đích khác nhau:

| Đánh giá | Câu hỏi chủ yếu |
| --- | --- |
| **Data location review** | Dữ liệu ở đâu, ai có thể xử lý/truy cập? |
| **Transfer legal assessment** | Việc chuyển/làm sẵn dữ liệu qua biên giới thuộc điều kiện pháp lý nào? |
| **TIA (trong bối cảnh áp dụng)** | Rủi ro và biện pháp bảo vệ cho một chuyển dữ liệu theo cơ chế pháp luật liên quan. |
| **PIA/DPIA** | Rủi ro quyền riêng tư từ mục đích, dữ liệu, công nghệ, chủ thể và các biện pháp giảm. |
| **Vendor risk assessment** | Khả năng nhà cung cấp đáp ứng hợp đồng, an ninh, quyền và vận hành. |
| **Security architecture review** | Nguy cơ truy cập, mã hóa, luồng mạng, backup/DR, IAM. |

### 22.1. Các yếu tố rủi ro cần xem

- Dữ liệu định danh, điểm học tập, dữ liệu trẻ em hoặc dữ liệu nhạy cảm.
- Khả năng vendor/subprocessor giải mã và truy cập.
- Quy mô, thời hạn, mức chi tiết và dữ liệu dẫn xuất.
- Nơi lưu/xử lý, vùng hỗ trợ, số lượng bên nhận và khả năng chuyển tiếp.
- Điều kiện của từng cơ chế pháp lý, mức bảo vệ và biện pháp bổ sung khi cần.
- Khả năng thực thi quyền, ngừng xử lý và xóa xuyên hệ thống.
- Trách nhiệm khi xảy ra sự cố hoặc chính sách region thay đổi.

### 22.2. Đánh giá phải dẫn đến kiểm soát

Một file TIA/DPIA được ký nhưng ứng dụng vẫn gửi full GPS qua SDK ngoài scope là khoảng trống. Kết nối **risk → mitigation → owner → triển khai → test/evidence → review**, không chỉ giữ một PDF.

## 23. Thông báo minh bạch: đừng nói quá điều đã xác minh

Privacy notice, DPA hoặc trang bảo vệ dữ liệu có thể mô tả vị trí lưu/chia sẻ. Những câu khẳng định cần khớp với **bản đồ thực tế và phạm vi cam kết**.

### 23.1. Ví dụ diễn đạt

**Quá rộng nếu chưa có chứng cứ:**

> “Toàn bộ dữ liệu cá nhân của người dùng không bao giờ rời khỏi Việt Nam.”

**Có cấu trúc kiểm chứng hơn (minh họa):**

> “Hồ sơ học tập được lưu ở vùng hạ tầng đã được chỉ định trong hồ sơ dịch vụ. Một số chức năng hỗ trợ, thông báo và phân tích có thể sử dụng nhà cung cấp hoặc vị trí xử lý khác theo phạm vi, điều kiện và thông tin được công bố áp dụng.”

Câu thứ hai **không phải thông báo pháp lý hoàn chỉnh**, và cũng không thay nghĩa vụ nêu thông tin cụ thể khi luật yêu cầu. Mọi địa điểm/bên nhận thực tế phải được xác minh và diễn đạt phù hợp.

### 23.2. Tránh ẩn các luồng phụ

Nếu thông báo nói “chỉ dữ liệu tiến độ” nhưng SDK còn gửi device identifiers hoặc crash logs tới nơi khác, phải đánh giá và sửa **luồng dữ liệu thực tế**; không chỉ sửa câu chữ để hợp thức hóa dữ liệu thu thừa.

### 23.3. Thông tin về bên nhận cần đủ hữu ích

Tùy luật áp dụng, có thể cần nêu các bên nhận hoặc nhóm bên nhận, mục đích, điều kiện chuyển và quyền của chủ thể. Một danh mục chỉ ghi “trusted partners” có thể không cung cấp đủ ngữ cảnh thực tế.

## 24. Quyền của chủ thể dữ liệu trên bản sao xuyên biên giới

Khi dữ liệu cá nhân đã tới nhiều service và quốc gia, một yêu cầu **truy cập, sửa, xóa, rút consent, phản đối hoặc hạn chế** có thể liên quan nhiều đích.

### 24.1. Xác định scope trên bản đồ

Ví dụ một yêu cầu xóa dữ liệu học viên có thể bao gồm:

1. Learning DB và read replicas.
2. Search index.
3. Data warehouse và feature store.
4. SDK/vendor analytics trong phạm vi.
5. Export files và báo cáo chứa dữ liệu thuộc quyền xử lý.
6. Logs theo điều kiện áp dụng và ngoại lệ được đánh giá.
7. Backup/restore mechanisms.
8. Nhà xử lý phụ nhận dữ liệu từ processor.

### 24.2. Chỉ dẫn xuyên vendor cần trạng thái rõ

`REQUEST_SENT` → `ACCEPTED` → `APPLIED_AT_TARGET` → `VERIFIED_IN_SCOPE`, kèm ngoại lệ/đích mở. Một phản hồi HTTP 202 **không chứng minh xóa hoàn tất** ở mọi bản sao, nhất là nơi khác quốc gia.

### 24.3. Tránh thu thêm định danh để xử lý quyền

Nếu một event analytics chỉ có ID giả danh, việc tạo fingerprint mới để nối tất cả event về học viên có thể làm tăng rủi ro. Thiết kế workflow cần cân bằng khả năng thực hiện quyền với **data minimization, xác minh hợp lý và giới hạn liên kết**.

### 24.4. Retention của bản sao không tự theo nguồn

Xóa một bản ghi ở DB chính không mặc nhiên xóa snapshot, vendor event hoặc file đã export. Phải có **lifecycle policy và cơ chế đối soát** theo từng hệ thống.

## 25. Thay đổi region, failover và subprocessor phải kích hoạt review

Bản đồ không nên là ảnh chụp một lần cho hồ sơ kiểm toán rồi bỏ quên.

### 25.1. Các sự kiện cần review

- Tạo tài nguyên cloud mới.
- Bật cross-region replica/backup/DR.
- Di chuyển compute hoặc database sang region khác.
- Bật CDN edge caching hoặc edge functions.
- Thêm SDK, analytics, crash reporter hoặc AI provider.
- Vendor bổ sung/chuyển subprocessor hoặc remote support location.
- Thêm exporter/SFTP/report/email delivery.
- Data warehouse mở data share hoặc notebook ở vùng khác.
- Thay chính sách retention/backup.
- Chạy thử migration hoặc test bằng dữ liệu thật ở region mới.
- Có incident hoặc audit finding về egress.
- Thay luật/điều khoản hợp đồng/điều kiện chuyển áp dụng.

### 25.2. Phát hiện drift

Có thể dùng:

- Cloud inventory định kỳ.
- IaC/config drift detection.
- Network egress alerts.
- Schema registry và endpoint inventory.
- Vendor change notices.
- Contract review và Privacy release gate.
- Audit logs cho việc cấp quyền remote support.
- Restore/DR exercise và kiểm tra destination.

**Không dùng một cờ `compliant=true` làm thay kiểm chứng**.

### 25.3. Bản đồ cần thời hạn review

Mỗi location record nên có `reviewed_at`, `next_review_trigger` và evidence refs. Nếu vendor thay kiến trúc, record cũ cần chuyển `STALE` đến khi được xác minh, không tự tiếp tục hiển thị là đúng.

## 26. Incident: phát hiện dữ liệu tới region/bên nhận ngoài dự kiến

Một security monitor phát hiện SDK gửi event của học viên đến endpoint không nằm trong recipient registry. Phản ứng nên phân biệt **dấu hiệu**, **thực tế đã gửi dữ liệu**, **mức độ ảnh hưởng** và **nghĩa vụ pháp lý**.

### 26.1. Quy trình điều tra

1. **Ghi nhận:** thời điểm, endpoint, ứng dụng/SDK, loại dữ liệu nghi ngờ.
2. **Ngăn tiếp diễn phù hợp:** tạm chặn/dừng luồng vượt phạm vi khi an toàn và có thẩm quyền.
3. **Xác minh dữ liệu thực:** payload, metadata server-observed, số sự kiện, thời gian, người bị ảnh hưởng.
4. **Xác định người nhận:** pháp nhân, dịch vụ, region, subprocessors và loại xử lý.
5. **Đối chiếu bản đồ:** mục đích, contract/instruction, data contract và cam kết.
6. **Đánh giá nghĩa vụ:** Privacy/Legal xem điều kiện chuyển, sự cố, thông báo/báo cáo theo luật/hợp đồng.
7. **Xử lý bản sao:** liên hệ vendor khi cần, dừng dùng, xóa/trả và chứng cứ với giới hạn thực tế.
8. **Khắc phục:** sửa SDK config, egress policy, field allowlist và change control.
9. **Retest:** kiểm tra cả Web/Mobile, offline buffer, batch retry và backup.
10. **Cập nhật register:** trạng thái, evidence, vùng chưa rõ và kết luận có giới hạn.

### 26.2. Không suy diễn từ GeoIP duy nhất

Một IP được geo-locate ở quốc gia X chưa chắc compute/data storage của vendor đặt tại X. Nên coi là **tín hiệu cần xác minh** cùng bằng chứng khác, tránh lập báo cáo sự cố khẳng định sai.

### 26.3. Đừng nhầm ngăn truy cập với xóa bản đã nhận

Chặn endpoint ngăn gửi mới nhưng dữ liệu đã đến vendor có thể vẫn tồn tại ở raw logs hoặc backups. Phải xem vòng đời và quyền phù hợp để xử lý phần lịch sử.

## 27. RACI xác định vị trí và chuyển dữ liệu

| Công việc | A gợi ý | R gợi ý | C/I |
| --- | --- | --- | --- |
| Xác định mục đích và dữ liệu cần xử lý | Processing Owner | Product + Data Owner | Privacy, Legal |
| Inventory tài nguyên và region thực | Platform/Infrastructure Owner | SRE/Cloud Engineering | Security, Data Owner |
| Data lineage, replica và warehouse | Data Platform Owner | Data Engineering | Processing Owner, Privacy |
| Phân tích vai trò và bên nhận | Processing/Privacy Owner | Privacy + Vendor Management | Legal, Security |
| Đánh giá điều kiện chuyển/localization | Legal/Privacy Owner | Legal + Privacy | Processing Owner, Vendor Ops |
| Thiết kế policy region/IaC/egress | Security/Platform Owner | Platform + Security Engineering | Privacy, Data Team |
| Xác minh vendor/subprocessor/support location | Vendor Relationship Owner | Vendor Ops + Procurement | Privacy, Legal |
| Retention, xóa, backup/restore | Data/Service Owner | Operations + Engineering | Privacy |
| Privacy notice và hồ sơ minh bạch | Processing Owner | Product + Privacy | Legal, Communications |
| Giải quyết phát hiện/incident | Incident Owner | Security + Privacy + Service Owners | Legal, Vendor Ops |
| Review bằng chứng và kết luận có giới hạn | Control/Compliance Owner | Reviewer + Data/Platform Owners | Privacy, Legal |

RACI là **điều phối công việc**, không thay vai trò pháp lý của từng tổ chức hoặc bên xử lý dữ liệu.

### 27.1. Data Owner cần biết nhiều hơn DB chính

Người quản lý dữ liệu nghiệp vụ phải phối hợp với hạ tầng, analytics, logs, vendor và backup. Một Cloud Engineer biết region của DB nhưng có thể không biết nơi SDK gửi crash data.

### 27.2. Có một điểm chịu trách nhiệm tổng hợp

Không để mỗi đội đều nói “đó là trách nhiệm vendor khác”. Cần owner của **bản đồ hoạt động xử lý end-to-end**, đồng thời có người chịu trách nhiệm từng cạnh và từng hệ thống.

## 28. Ma trận kiểm thử và bằng chứng định vị

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Database được chọn region A | Config/instance thực tế ở A, không chỉ tên dự án. |
| Bật read replica | Region đích ghi trong data map và policy. |
| Backup tự động | Nơi lưu/retention backup được xác minh theo dịch vụ. |
| DR failover | Compute và bản sao chuyển tới vùng đã đánh giá; có evidence diễn tập. |
| Tạo object bucket mới | Region và replication đúng allowlist. |
| Deploy worker/serverless | Execution region đúng phạm vi, logs riêng được kiểm tra. |
| Thêm queue/DLQ | Message retention và vùng lưu đúng policy. |
| CDC sang warehouse | Nơi connector, broker, ETL và storage được ghi. |
| Search index mới | Vùng index/snapshot và quyền truy cập được kiểm tra. |
| CDN phục vụ dữ liệu cá nhân | Không cache public ngoài chủ đích; log/edge scope được rà. |
| SDK analytics khi người dùng chưa chọn | Không gửi event tùy chọn nếu điều kiện xử lý chưa đủ. |
| SDK offline rồi reconnect | Endpoint và dữ liệu buffer được kiểm tra lại. |
| Crash reporter | Không gửi token/PII thừa; vendor/location được đánh giá. |
| Vendor đổi subprocessor | Register và legal review kích hoạt trước thay đổi áp dụng khi cần. |
| Vendor support truy cập từ xa | Actor, phạm vi, khả năng/observed location và audit. |
| Export CSV sang đối tác | Bên nhận, scope, vị trí nhận/lưu, retention và quyền được kiểm tra. |
| KMS ở region A, compute ở B | Không suy rằng plaintext chỉ xử lý ở A. |
| IP endpoint geo-location ở X | Không tự kết luận dữ liệu được lưu ở X. |
| Cloud IaC chặn region ngoài allowlist | Policy test và hiệu lực tại deploy được xác nhận. |
| Resource được tạo thủ công ngoài IaC | Inventory/drift detect phát hiện. |
| Authz/PDP hoặc region policy service lỗi | Không fail-open với đường xử lý ngoài phạm vi. |
| AI inference mới | Input/output/logs, compute, embeddings và subprocessor có scope. |
| Vendor API trả 202 cho deletion | Không đánh dấu Verified khi thiếu outcome. |
| Restore snapshot cũ | Không hồi sinh trạng thái quyền/consent đã thay đổi. |
| Thay hợp đồng hoặc luật | Kích hoạt reassessment và cập nhật notice khi cần. |
| Người học đổi quốc gia truy cập | Không tự suy kết luận legal transfer chỉ từ vị trí người dùng. |
| Một audit record là `STALE` | Không dùng nó làm bằng chứng cho release hiện tại. |
| Thư mục temp export trên worker | File tạm, quốc gia thực thi, TTL và cleanup được rà. |
| Truy cập hỗ trợ ở nước ngoài | Vai trò bên nhận và điều kiện áp dụng được đánh giá, không chỉ IP. |
| Dữ liệu được nhân bản sang môi trường test | Region, dữ liệu giả/đã giảm và quyền được kiểm soát. |

### 28.1. Test “không thấy chuyển” phải có độ phủ

Không quan sát event ở một proxy không chứng minh không có đường khác như Mobile SDK, worker batch, serverless, direct vendor API hoặc backup copy. Cần xác định **tập đường ra**, công cụ quan sát và khoảng thời gian.

### 28.2. Lưu evidence tối thiểu

Đối với bằng chứng kỹ thuật, thường cần resource ID, config version, service, region, network endpoint class, thời gian test, expected/actual, reviewer và giới hạn. Không cần copy dữ liệu học viên thật vào mọi log kiểm toán.

## 29. Tình huống xuyên suốt: LearningHub mở rộng dịch vụ ra nhiều quốc gia

### 29.1. Kiến trúc ban đầu

LearningHub phục vụ khách hàng tại Việt Nam, chọn:

- Web app và API ở Singapore.
- Database tiến độ ở Singapore.
- Object storage chứa chứng chỉ ở Singapore.
- Email delivery và crash reporting của vendor ngoài hạ tầng chính.
- Event analytics cho tính năng tùy chọn.
- Backup định kỳ, với vùng đích chưa được xác minh.

Trong tài liệu sản phẩm, nhóm Marketing muốn ghi: “Mọi dữ liệu ở Singapore”.

### 29.2. Bước 1 — Tạo inventory theo activity

| Hoạt động | Nhóm dữ liệu | Nguồn | Đích | Trạng thái địa điểm |
| --- | --- | --- | --- | --- |
| Học tập cơ bản | Tiến độ, điểm | Mobile/Web | API + Primary DB | Singapore theo cấu hình đã kiểm tra |
| Chứng chỉ | Tên và chứng chỉ | Certificate Service | Object storage | Singapore theo cấu hình; CDN chưa rà |
| Analytics tùy chọn | Event, ID thiết bị có thể có | SDK | Vendor collector | Chưa xác minh đầy đủ |
| Email | Địa chỉ và nội dung | Notification Service | Email vendor | Chưa xác minh vùng xử lý |
| Crash logs | Stack, metadata | Client/API | Error monitoring vendor | Chưa xác minh |
| Reporting | Dataset, aggregate | CDC/ETL | Warehouse | Đang xem cấu hình |
| Backup | Snapshot | DB/storage | Backup/DR | Chưa xác minh |

**Quan trọng:** ghi `UNKNOWN` thay vì tự chọn quốc gia theo suy luận từ tên vendor.

### 29.3. Bước 2 — Rà payload và bên nhận

Kết quả kiểm thử giả định:

- DB chính đúng Singapore.
- SDK analytics gửi thêm device metadata chưa có trong field allowlist.
- Crash reporter ghi một phần URL có email trong query.
- CDN có thể phục vụ chứng chỉ qua nhiều edge.
- Warehouse được đặt ở region khác so với DB trong cấu hình thử nghiệm.
- Backup destination không được nêu trong tài liệu kiến trúc.
- Vendor chưa đưa ra danh sách đầy đủ vùng hỗ trợ truy cập từ xa.

Đây là **khoảng trống thực tế**, không nên phát biểu “tất cả chỉ ở Singapore”.

### 29.4. Bước 3 — Phân tích các câu hỏi pháp lý

Privacy/Legal cần làm rõ:

1. Vai trò LearningHub với từng khách hàng và hoạt động.
2. Quốc gia/khu vực của chủ thể và các luật liên quan.
3. Việc chia sẻ dữ liệu cho vendor nào đủ điều kiện để được xem là transfer theo khuôn khổ áp dụng.
4. Cơ chế/đánh giá/chỉ dẫn nào cần trước khi cho phép bên nhận hoặc region mới.
5. Yêu cầu localization hoặc cam kết hợp đồng cụ thể có áp dụng không.
6. Nội dung privacy notice, DPA, subprocessor list và risk assessment cần sửa gì.

### 29.5. Bước 4 — Sửa thiết kế và cam kết

| Khoảng trống | Hành động |
| --- | --- |
| SDK thu field không được duyệt | Tắt autocapture không cần, allowlist tại client/collector, test outbound |
| Crash log chứa email | Sanitization trước khi gửi, giới hạn stack/URL |
| CDN certificate chưa có policy | Thiết kế public/private đúng mục đích, cache tests và truy cập |
| Warehouse ở nơi khác | Xem mục đích, điều kiện, thay region nếu cần và hợp lệ |
| Backup chưa rõ | Thu service-specific evidence và cấu hình retention/DR |
| Vendor support location chưa rõ | Yêu cầu thông tin, phân quyền/JIT và đánh giá điều kiện |
| Notice ghi “tất cả Singapore” | Không publish tuyên bố quá rộng; mô tả đúng phạm vi đã xác minh |
| Data map chưa bao gồm subprocessors | Bổ sung registry, change notification và owner |

### 29.6. Bước 5 — Release gate

Không cho release một luồng mới chỉ vì đã tạo resource ở region allowlist. Cần:

- Data contract/recipient register được duyệt.
- Privacy/Legal review theo luật áp dụng.
- IaC/config và actual resource inventory phù hợp.
- Outbound tests trên Web/Mobile và backend.
- Subprocessor/remote access/backup được đánh giá.
- Retention và quyền dữ liệu có đường thực thi.
- Evidence về scope, phiên bản và giới hạn.
- Finding nghiêm trọng được xử lý trước khi nhận định đã đạt.

### 29.7. Bước 6 — Giải thích trung thực với khách hàng

Một kết luận có thể kiểm tra:

> “Database tiến độ và kho chứng chỉ chính hiện được cấu hình ở Singapore theo các tài nguyên đã kiểm tra ngày X. Các hoạt động phân tích, email, crash monitoring, CDN, backup và quyền hỗ trợ có phạm vi riêng; vị trí và điều kiện tương ứng được quản trị theo hồ sơ xử lý, hợp đồng và kết quả đánh giá hiện hành.”

Đây **không phải privacy notice cuối cùng** và không nên dùng nếu các thông tin trong đó chưa được xác minh. Nó minh họa cách **nêu rõ phạm vi** thay cho cam kết tuyệt đối sai.

## 30. Bài tập thực hành

### Bài tập A — Chọn những vị trí cần rà

Ứng dụng có:

- Database chính ở quốc gia A.
- Read replica ở quốc gia B.
- Cloud monitoring ở một vendor khác.
- CDN global.
- Nhân viên support ở quốc gia C.
- AI inference service ở quốc gia D, không rõ nơi lưu logs.
- Mobile SDK gửi crash report tự động.
- Data warehouse chưa có owner.

Hãy trả lời:

1. Những điểm nào có thể lưu dữ liệu?
2. Những điểm nào có thể **xử lý mà không giữ bản sao lâu**?
3. Những bên nào có thể truy cập từ xa?
4. Cần dữ liệu/evidence gì để xác minh từng điểm?
5. Cần đánh dấu những gì là `UNKNOWN` hoặc `CONTRACT_ONLY`?
6. Đâu là thay đổi có thể cần legal transfer assessment?
7. Việc lưu khóa mã hóa ở A có đủ chứng minh dữ liệu không được xử lý ở D không?
8. Nếu CDN chỉ phục vụ tài nguyên công khai, cần kiểm tra metadata gì?
9. Ai chịu trách nhiệm hoàn thành data map?
10. Những test phải lặp lại khi vendor thay subprocessor?

### Bài tập B — Hoàn thiện Location Register

Cho một hoạt động `support_case_resolution` có dữ liệu email, nhật ký lỗi và ảnh chụp của học viên. Hệ thống helpdesk thuộc vendor, dữ liệu có thể được xem bởi đội trực nhiều quốc gia.

Thiết kế một record gồm:

- Processing activity và purpose.
- Dữ liệu cá nhân và mức nhạy cảm.
- Recipient legal entity và vai trò.
- Data at rest, data in use, access location và backups.
- Subprocessor và nơi lưu attachments.
- Cơ sở evidence/config/contract.
- Retention, DSAR và deletion.
- Legal review reference khi cần.
- Owner, reviewed-at, confidence và open gaps.

### Bài tập C — Đánh giá một tuyên bố

Một giám đốc kỹ thuật nói:

> “Dữ liệu của chúng ta không bao giờ rời Việt Nam vì DB ở Hà Nội, DNS trả IP Việt Nam và khóa KMS cũng đặt tại Hà Nội.”

Hãy viết phản biện ngắn bằng cách kiểm tra:

- Backend/worker/AI compute.
- Backup/replica/DR.
- SDK, crash logs, analytics vendor.
- CDN/edge và logs.
- File export và thiết bị người nhận.
- Remote admin/support.
- Dịch vụ control plane/metadata.
- Khả năng định vị qua IP và giới hạn kết luận.
- Phân tích điều kiện pháp lý theo hoạt động.

### Bài tập D — Kịch bản thay đổi

Vendor thông báo chuyển một nhóm subprocessor sang quốc gia khác. Hợp đồng có cơ chế thông báo thay đổi nhưng nhóm Product muốn bỏ qua vì “dữ liệu đã mã hóa”.

Nêu các câu hỏi cần xác minh về vai trò, luồng dữ liệu, khả năng giải mã, dữ liệu thô/dẫn xuất, điều kiện chuyển, subprocessor flow-down, hỗ trợ quyền và sự cố. Đề xuất release gate và evidence cần thu.

## 31. Checklist triển khai bản đồ lưu trữ và xử lý xuyên biên giới

### Phạm vi và mục đích

- [ ] Có inventory hoạt động xử lý, purpose ID, nhóm dữ liệu và chủ thể.
- [ ] Phân biệt data at rest, in use, in transit và remote access.
- [ ] Không dùng một trường region duy nhất để đại diện toàn hệ thống.
- [ ] Đã kiểm kê dữ liệu dẫn xuất, logs, metadata và bản sao export.
- [ ] Đã phân tích vai trò của các pháp nhân/vendor/subprocessors theo hoạt động.

### Hạ tầng và kỹ thuật

- [ ] Vị trí primary DB, read replica, snapshots, backups và DR đã được kiểm tra.
- [ ] Compute, serverless, ETL, warehouse, search, broker/DLQ, object storage có region record.
- [ ] CDN/edge, cache, WAF và observability có phạm vi riêng.
- [ ] SDK client, crash reporter và telemetry không bị bỏ sót.
- [ ] Kiểm tra vùng xử lý của AI inference, logs, embeddings và training theo điều kiện dịch vụ.
- [ ] Phân biệt nơi lưu khóa KMS với nơi dữ liệu được xử lý/giải mã.
- [ ] Có IaC/policy-as-code hoặc kiểm soát tương đương và drift detection.
- [ ] Có egress/recipient controls và thử cả failure/offline/batch scenarios.
- [ ] Không coi DNS/GeoIP là bằng chứng duy nhất về vị trí.

### Hợp đồng, minh bạch và pháp lý

- [ ] Vendor cung cấp scope region theo dịch vụ, không chỉ tài liệu marketing.
- [ ] Đã rà DPA, documented instructions, subprocessor register và quyền remote support.
- [ ] Legal/Privacy xác định luật và điều kiện chuyển dữ liệu theo thực tế, không suy chỉ từ region.
- [ ] Đã xem yêu cầu localization nếu thực sự áp dụng theo pháp luật/hợp đồng.
- [ ] Khi áp dụng GDPR, phân biệt Chương V với nghĩa vụ controller–processor/DPA.
- [ ] Transfer assessment/TIA/PIA/DPIA có owner, biện pháp và bằng chứng khi cần.
- [ ] Privacy notice không tuyên bố quá mức hoặc bỏ qua luồng phụ.
- [ ] Có cơ chế review khi thay vendor, subprocessor, region, backup hoặc mục đích.

### Bằng chứng và vận hành

- [ ] Location Register có source, destination, action, purpose, location và owner.
- [ ] Có status `VERIFIED`, `CONTRACT_ONLY`, `UNKNOWN`, `STALE` và open gaps phù hợp.
- [ ] Evidence có version, thời điểm, môi trường, nguồn và phạm vi; không dựa vào screenshot mơ hồ.
- [ ] Có thể đối soát network/config/vendor docs và xử lý mâu thuẫn.
- [ ] Quyền DSAR, xóa, retention và restore bao gồm bản sao ở các địa điểm liên quan.
- [ ] Incident workflow biết xác định đích không được duyệt và các bên cần phối hợp.
- [ ] Có owner/nhịp review và trigger thay đổi.
- [ ] Không sử dụng dữ liệu cá nhân thật vượt nhu cầu chỉ để thử vị trí.
- [ ] Các kết luận được giới hạn theo dữ liệu đã biết; không che giấu vùng chưa xác minh.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Chương V (Điều 44–49) về chuyển dữ liệu theo phạm vi áp dụng, các nguyên tắc Điều 5, trách nhiệm bên xử lý Điều 28 và an ninh xử lý Điều 32.
- **European Data Protection Board (EDPB):** [Hướng dẫn và quyết định](https://www.edpb.europa.eu/), tham khảo hướng dẫn về sự tương tác giữa Điều 3 và Chương V, tiêu chí transfer, và biện pháp bổ sung trong bối cảnh phù hợp.
- **European Commission:** [Data protection](https://commission.europa.eu/law/law-topic/data-protection_en), tham khảo các công cụ chuyển dữ liệu, adequacy và điều khoản hợp đồng chuẩn đang có hiệu lực khi áp dụng.
- **NIST Privacy Framework:** [Tài liệu NIST](https://www.nist.gov/privacy-framework) về nhận diện hoạt động dữ liệu, đánh giá rủi ro và quản trị bên nhận.
- **Cloud provider documentation:** Tài liệu **service-specific** về regions, data residency, backup, support access và subprocessors của nhà cung cấp thực tế; luôn kiểm tra phiên bản và phạm vi cam kết.
- **ISO/IEC 27701 và ISO/IEC 27001:** Tham khảo quản trị quyền riêng tư, nhà xử lý, tài sản dữ liệu, an toàn truy cập và đánh giá kiểm soát; kiểm tra phiên bản tiêu chuẩn phù hợp.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các quy định chi tiết và quy định chuyên ngành theo hiệu lực tại thời điểm xử lý, không suy đoán mọi hoạt động có cùng yêu cầu nội địa hóa hoặc chuyển dữ liệu.

Các nguồn này là định hướng học tập. **Địa điểm kỹ thuật không tự quyết định tính hợp pháp của một hoạt động chuyển dữ liệu**; kết luận phải dựa trên vai trò, dòng dữ liệu, mục đích, pháp luật và hồ sơ áp dụng.

## Ghi nhớ

**“Dữ liệu ở đâu?” phải được trả lời theo toàn bộ vòng đời và mọi bản sao, không chỉ primary database.** Hãy phân biệt **lưu trữ, tính toán, truyền, sao lưu, truy cập từ xa và xử lý bởi bên nhận**; lập bản đồ cả **SDK, CDN, logs, ETL, warehouse, AI, export, backups, DR và subprocessors**. Mọi vị trí cần có **nguồn bằng chứng, thời điểm, phiên bản, owner và mức độ chắc chắn**, kể cả `UNKNOWN` khi chưa xác minh. Một region cloud, địa chỉ IP, hợp đồng hoặc nơi giữ khóa mã hóa **không tự chứng minh** mọi dữ liệu chỉ ở một quốc gia. Dùng policy-as-code, kiểm soát egress, phân quyền, data contract, change review và test để giảm lệch so với thiết kế; nối kết quả kỹ thuật với đánh giá pháp luật, minh bạch, quyền, retention và sự cố. **Chỉ khẳng định điều đã chứng minh trong phạm vi cụ thể**, và tiếp tục rà soát khi luồng dữ liệu hoặc nhà cung cấp thay đổi.
