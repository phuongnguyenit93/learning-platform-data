# Phân tách dữ liệu theo khu vực

> **Chương:** Chuyển dữ liệu xuyên biên giới  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài học tập trung vào **thiết kế ranh giới kỹ thuật và quản trị để dữ liệu được lưu, xử lý, truy cập, sao chép và chuyển giữa các khu vực theo phạm vi thực sự được thẩm định**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data residency**, **data localization**, **data sovereignty**, **regional segregation** và **cross-border transfer**; tránh đánh đồng một nhãn region của nhà cung cấp cloud với việc tuân thủ toàn bộ nghĩa vụ.
2. Lập bản đồ **dữ liệu gốc, dữ liệu dẫn xuất, định danh, metadata, log, queue, cache, backup, DR, AI/OCR, công cụ hỗ trợ và nhà cung cấp** theo nơi lưu, nơi xử lý và nơi người có quyền truy cập.
3. Thiết kế **home region theo tenant hoặc nhóm dữ liệu**, policy định tuyến, vùng lưu chính, ranh giới quyền, mã hóa và quản lý khóa, cùng các ngoại lệ có kiểm soát.
4. Phân biệt **data plane và control plane**, từ đó phát hiện luồng dữ liệu cá nhân có thể thoát khỏi ranh giới được thiết kế qua auth, analytics, telemetry, CDN, monitoring và truy cập từ xa.
5. Xử lý các bài toán **multi-region high availability**, failover, khôi phục, migration, event replay, vendor/subprocessor và đồng bộ hóa mà không mặc định nhân bản toàn bộ dữ liệu cá nhân.
6. Xây **data contract và region policy** có thể thực thi ở API, job, storage, network, IAM và CI/CD, đồng thời ghi bằng chứng đủ kiểm chứng nhưng không tạo thêm kho dữ liệu nhạy cảm.
7. Thiết kế **positive, negative và failure tests** để chứng minh ranh giới vùng hoạt động khi sử dụng bình thường, lỗi, retry và DR drill.
8. Áp dụng vào **case study hệ thống quản lý học tập đa tenant**, đánh giá phương án, rủi ro còn lại và điều kiện GO/NO-GO.

## 1. Tình huống mở đầu: dữ liệu “đặt tại khu vực A” nhưng vẫn rời khu vực A

Một nền tảng học tập trực tuyến phục vụ nhiều trường học. Theo yêu cầu nghiệp vụ đã được thẩm định, dữ liệu học viên của **Trường A** phải được xử lý trong một phạm vi vùng đã xác định, trừ những luồng ngoại lệ được đánh giá và cho phép riêng.

Nhóm kỹ thuật triển khai:

- Database và object storage tại **Region-A**.
- API chính và giao diện quản trị học viên tại **Region-A**.
- Trường home_region=region-a trên từng tenant.
- Cấu hình cloud hiển thị “Primary region: A”.

Nhóm sản phẩm kết luận: “Dữ liệu của Trường A không bao giờ ra khỏi Region-A.”

Trong khi đó:

1. Log lỗi của API chứa email và request body gửi đến dịch vụ observability tại **Region-B**.
2. Công cụ hỗ trợ vận hành tại **Region-C** nhận ảnh bảng điểm và transcript ticket.
3. Một tác vụ phân tích theo lịch sao chép bảng tiến độ học vào warehouse ở **Region-B**.
4. Bản sao DR của object storage được cấu hình replicate sang **Region-D**.
5. Nhân viên hỗ trợ từ nhiều quốc gia có thể truy cập bản ghi chi tiết qua admin console.
6. Dịch vụ AI tóm tắt ticket nhận context có tên, email, điểm từ hệ thống RAG ngoài khu vực.
7. Redis cache và queue retry còn giữ dữ liệu vùng cũ sau khi tenant đổi nơi xử lý.

**DB đặt ở Region-A là một sự thật kỹ thuật có ích, nhưng chưa đủ để kết luận không có xử lý hoặc chuyển dữ liệu khác vùng.**

Một thiết kế đúng phải trả lời:

> Dữ liệu thuộc nhóm nào? Ai có quyền ra quyết định về phạm vi địa lý? Thành phần nào có bản gốc, bản sao hoặc nội dung suy luận? Dữ liệu có thể tới nơi nào qua hệ thống tự động, nhân viên và nhà cung cấp? Trường hợp nào được phép khác khu vực, theo điều kiện nào? Có bằng chứng rằng các kiểm soát đang thực sự hoạt động hay không?

**Điểm quan trọng:** phân tách theo khu vực là **tập hợp giới hạn xử lý có thể kiểm chứng**, không chỉ một thuộc tính trong database hoặc một dropdown chọn region.

## 2. Thuật ngữ nền tảng: những khái niệm dễ nhầm

### 2.1. So sánh khái niệm

| Khái niệm | Trọng tâm | Không tự chứng minh |
| --- | --- | --- |
| **Data residency** | Dữ liệu được lưu/đặt tại nơi nào theo thiết kế, hợp đồng hoặc vận hành | Mọi xử lý, truy cập từ xa, log, backup đều ở đó |
| **Data localization** | Một quy định/điều kiện cụ thể có thể yêu cầu lưu hoặc xử lý tại địa điểm nhất định | Cùng quy tắc áp dụng cho mọi dữ liệu, mọi ngành, mọi quốc gia |
| **Data sovereignty** | Sự chi phối của pháp luật, thẩm quyền và quyền kiểm soát theo bối cảnh | Chỉ cần đặt server tại một quốc gia là giải quyết mọi vấn đề |
| **Regional segregation** | Tách dữ liệu và các đường xử lý giữa những vùng theo chính sách | Không cần xét người truy cập, subprocessor hoặc dữ liệu dẫn xuất |
| **Cross-border transfer** | Hoạt động chuyển hoặc cấp khả năng tiếp cận dữ liệu qua biên giới theo khái niệm luật áp dụng | Chỉ phát sinh khi có lệnh copy database vật lý |
| **Tenant isolation** | Ngăn dữ liệu và quyền giữa khách hàng/tenant bị trộn | Ngăn mọi luồng từ một tenant sang vùng địa lý khác |
| **Data minimization** | Chỉ xử lý dữ liệu phù hợp và cần thiết cho mục đích | Tự giải quyết mọi điều kiện chuyển dữ liệu |
| **Encryption** | Giảm rủi ro truy cập trái phép tùy thiết kế khóa và quá trình xử lý | Tự biến mọi hoạt động truyền thành hợp pháp/không có chuyển |

**Lưu ý pháp lý:** định nghĩa và nghĩa vụ chính xác phụ thuộc từng hệ thống pháp luật. Một kiến trúc nên mô tả **sự kiện kỹ thuật** như lưu, truy xuất, replicate, mở quyền và chuyển tiếp trước; sau đó bộ phận có thẩm quyền mới đánh giá sự kiện nào cấu thành một hoạt động chuyển dữ liệu và cơ chế nào phải áp dụng.

### 2.2. “Khu vực” là ranh giới gì?

Từ **region** trong tài liệu có thể chỉ:

- Quốc gia hoặc lãnh thổ pháp lý.
- Khu vực địa lý thương mại như APAC/EMEA.
- Cloud region của một nhà cung cấp.
- Nhóm nhiều zone/data center.
- Vùng lưu trữ do tổ chức định nghĩa.
- Phạm vi tổ chức nội bộ hoặc một tenant.

Các ranh giới đó **không trùng nhau một cách tất yếu**. Ví dụ một cloud region là đơn vị triển khai hạ tầng, nhưng nhóm nhân viên có thể truy cập từ nhiều địa điểm và nhà cung cấp dùng control plane, log hoặc subprocessor ở nơi khác.

Trong thiết kế cần ghi rõ:

> **region_id là nhãn chính sách nội bộ gắn với danh sách địa điểm được phép, môi trường, lớp dữ liệu và điều kiện xử lý**, chứ không phải kết luận pháp lý chỉ từ một chuỗi ký tự.

### 2.3. Dữ liệu cá nhân trong kiến trúc phân vùng

Không chỉ email, họ tên, giấy tờ và điểm số mới cần xem xét. Những trường có thể vẫn liên kết với cá nhân gồm:

- Account ID, student ID, tenant/user relationship.
- IP, device ID, session/correlation ID và sự kiện sử dụng.
- Dữ liệu quan sát, hồ sơ đánh giá hoặc nhãn dự đoán.
- Token chứa thông tin định danh hoặc JWT claims.
- Log, URL, object key, tên file và metadata.
- Embedding, transcript, OCR text và nội dung báo lỗi.
- Bản tổng hợp có nhóm nhỏ hoặc truy vấn kết hợp có thể suy ngược về cá nhân.

**Không mặc định dữ liệu đã hash, giả danh hoặc tổng hợp là ẩn danh**, đặc biệt nếu nơi nhận có khả năng liên kết bằng khóa, bảng ánh xạ hoặc nguồn khác.

## 3. Xác định yêu cầu về khu vực trước khi chọn kiến trúc

### 3.1. Bốn lớp yêu cầu cần phân biệt

| Lớp | Câu hỏi | Owner thường liên quan |
| --- | --- | --- |
| **Luật/quy định** | Có điều kiện lưu, chuyển, truy cập, xử lý hoặc hồ sơ đánh giá nào thực sự áp dụng? | Pháp lý/Privacy |
| **Hợp đồng/khách hàng** | Cam kết về nơi xử lý và các ngoại lệ đã được thương lượng là gì? | Legal, Procurement, Account owner |
| **Chính sách nội bộ** | Mức rủi ro nào khiến tổ chức giới hạn vùng hoặc loại dữ liệu? | Governance, Security, Data owner |
| **Kiến trúc/kỹ thuật** | Hệ thống có thể thực thi và chứng minh giới hạn ở những đường nào? | Platform, SRE, Data, Engineering |

Không suy từ câu “khách hàng muốn dữ liệu ở nước X” ra một nghĩa vụ pháp luật chung. Cần làm rõ yêu cầu bao gồm **storage, compute, backup, hỗ trợ, quản trị từ xa, log, subprocessor và DR** hay chỉ một phần đã nêu trong hợp đồng.

### 3.2. Ví dụ yêu cầu chưa đủ rõ

> “Dữ liệu học viên Việt Nam phải ở Việt Nam.”

Cần hỏi người có thẩm quyền đã phê duyệt yêu cầu:

- “Dữ liệu học viên” gồm tài khoản, điểm, bài làm, support ticket, log và analytics không?
- “Ở Việt Nam” là nơi lưu chính, nơi xử lý mọi bản sao, hay cũng giới hạn nhân viên truy cập từ xa?
- Bản backup và DR phải ở đâu?
- Khi gửi email, thanh toán, chống gian lận, OCR hoặc AI có ngoại lệ nào được phép?
- Người học đi du lịch truy cập dữ liệu có ảnh hưởng phạm vi không?
- Có luồng cross-region được thẩm định riêng với điều kiện bảo vệ và trách nhiệm không?
- Phải kiểm tra theo luật, hợp đồng hoặc cả hai; thời điểm áp dụng nào?

Đây là các câu hỏi **để làm rõ và ghi quyết định**, không có nghĩa mọi trường hợp đều buộc cùng cách giải quyết.

### 3.3. Quy định áp dụng không thể suy từ quốc tịch hoặc vị trí IP

Một người học mang quốc tịch A có thể sống ở quốc gia B, đăng ký khóa của trường C và dùng ứng dụng từ mạng D. Đánh giá phải xét những yếu tố thích hợp theo quy tắc thực tế như **vai trò các bên, nơi hoạt động, đối tượng dữ liệu, mục đích, hợp đồng và nơi người nhận xử lý**.

Không tự đưa ra mệnh đề:

- Tất cả dữ liệu của người dùng thuộc nước A **luôn** bắt buộc chỉ lưu ở nước A.
- Dữ liệu lưu tại EU **tự động đáp ứng toàn bộ GDPR**.
- Chuyển dữ liệu sang một nước khác **luôn bị cấm**.
- Dùng cloud region của nước A **tự động loại trừ** mọi hoạt động chuyển dữ liệu.

Pháp luật về chuyển dữ liệu có thể thay đổi theo thời gian. Cần thẩm định văn bản có hiệu lực, lĩnh vực, hoạt động và nghĩa vụ áp dụng **tại thời điểm triển khai**.

### 3.4. Yêu cầu phải kiểm chứng được

Một yêu cầu chưa hữu ích:

> “Hệ thống có tuân thủ data residency tốt.”

Ví dụ đặc tả có thể kiểm tra:

> “Đối với dữ liệu hồ sơ, điểm và bài nộp của tenant có home_region=R-A, các nguồn và bản dẫn xuất thuộc danh mục PERSONAL_LEARNING phải dùng storage và processing locations nằm trong danh sách đã được phê duyệt cho R-A. Không có tự động failover hoặc replication ra vùng khác nếu flow chưa được thẩm định; mọi ngoại lệ phải có flow ID, owner, mục đích, thời hạn/điều kiện và phương pháp đối soát.”

**Đây là yêu cầu thiết kế giả định**, không phải khẳng định pháp luật đòi hỏi nguyên văn. Trước khi thực thi cần chuyển R-A thành danh sách địa điểm, hệ thống, vai trò người nhận, loại dữ liệu, ngoại lệ và bằng chứng tương ứng.

## 4. Phân loại dữ liệu trước khi phân vùng

### 4.1. Dữ liệu nào cần ràng buộc theo vùng?

| Nhóm dữ liệu | Ví dụ | Câu hỏi phân vùng |
| --- | --- | --- |
| **Identity/profile** | Email, tên, thông tin học viên | Nơi lưu bảng định danh và cơ chế xác thực? |
| **Learning records** | Điểm, tiến độ, bài nộp, đánh giá | Storage, compute, analytics và các bản tổng hợp? |
| **Uploaded documents** | Chứng chỉ, ảnh giấy tờ, file hỗ trợ | File gốc, preview, OCR, metadata và bên quét file? |
| **Communications** | Email, chat, thông báo, transcript | Kênh gửi, nhà cung cấp, nơi lưu bản sao? |
| **Operational data** | Log, metrics, traces, error reports | Có user ID, IP, payload hoặc URL không? |
| **Security/audit** | Access logs, cảnh báo, quyền và sự kiện | Có chứa dữ liệu cá nhân, ai truy vấn từ xa? |
| **Derived/AI data** | Embedding, model output, feature store | Có dùng context định danh và hệ thống phụ trợ? |
| **Credentials/keys** | Session, token, KMS keys, secrets | Vùng lưu, quyền sử dụng khóa, nơi giải mã? |
| **Backup/DR** | Snapshot, archive, WAL, object versions | Có bản secondary ngoài phạm vi đã thẩm định? |
| **Temporary artifacts** | Queue, cache, ETL staging, export | Sinh ở đâu và khi nào tự kết thúc vòng đời? |

Không cần cùng mức phân vùng cho mọi trường. Nhưng mọi quyết định phải xuất phát từ **mục đích, rủi ro, nghĩa vụ và kiểu dữ liệu**, không chỉ tên bảng.

### 4.2. Phân loại theo purpose và khả năng liên kết

Một **mã sự kiện gửi thư** có thể cần được lưu ở vùng khác để nhận trạng thái từ vendor, nhưng nếu liên kết mã đó với tài khoản qua một bảng mapping, nó vẫn có thể là dữ liệu cá nhân trong một bối cảnh phù hợp.

Một **báo cáo tổng hợp** không tự miễn review nếu lọc tới lớp chỉ có một học viên hoặc có tập giá trị hiếm.

Một **log debug** có thể chứa thông tin nhạy cảm hơn hồ sơ nguồn nếu ghi thêm token và request body.

Vì vậy, data inventory nên theo dõi **độ nhạy, khả năng tái nhận diện, scope vùng và vòng đời** cho cả bản nguồn lẫn dẫn xuất.

### 4.3. Không giảm privacy xuống bài toán chọn database

Đặt database đúng vùng có thể vẫn sai phạm vi nếu:

- Support agent xuất CSV về thiết bị ở vùng không được phê duyệt.
- Dashboard ở vùng khác chạy query lấy dữ liệu định danh.
- API lỗi ghi raw payload vào monitoring toàn cầu.
- File upload được OCR ở vendor ngoài vùng.
- Một khóa giải mã được cấp cho dịch vụ không thuộc phạm vi.
- Job backfill chuyển sang warehouse chung.

Phân tách cần đánh giá **đường dữ liệu từ đầu đến cuối**.

## 5. Lập bản đồ nơi dữ liệu tồn tại và nơi dữ liệu được tiếp cận

### 5.1. Ba mặt cắt địa lý

Một dataset có thể có:

1. **Location at rest:** bản chính, snapshot, backup, storage cache nằm ở đâu?
2. **Location of processing:** code, service, ETL, model, indexing, content scanning xử lý nội dung tại đâu?
3. **Location of access/disclosure:** nhân viên, khách hàng, vendor hoặc hệ thống ở đâu có thể xem, truy xuất, tải hoặc nhận dữ liệu?

Ba mặt cắt này liên quan nhau nhưng **không trùng nhau**.

### 5.2. Ví dụ một yêu cầu học tập

~~~~mermaid
flowchart TD
    U[Người học / ứng dụng] --> ROUTE[Global entry & region resolver]
    ROUTE --> A_API[API tại Region-A]
    A_API --> A_DB[(DB học viên Region-A)]
    A_API --> A_OBJ[(Object storage Region-A)]
    A_API --> A_QUEUE[(Queue và cache Region-A)]
    A_API --> A_LOG[Log/trace tại Region-A]
    A_QUEUE --> A_JOB[Worker xử lý Region-A]
    A_JOB --> A_DB
    A_JOB --> OUT{Outbound policy check}
    OUT -->|Flow có phạm vi được duyệt| V[Vendor endpoint theo flow riêng]
    OUT -->|Chưa được duyệt| STOP[Từ chối và báo trạng thái]
    A_DB -.-> DR[DR/backup chỉ theo policy được duyệt]
    A_LOG -.-> MON[Monitoring aggregation: cần kiểm tra phạm vi]
    V -.-> SUB[Subprocessor: cần kiểm tra chuỗi xử lý]
~~~~

Đường chấm trong sơ đồ thể hiện **đường thường bị bỏ sót và cần thẩm định**; không phải khẳng định DR, monitoring hoặc vendor luôn nằm ngoài khu vực. Với luồng không dùng vendor thì không cần tự tạo transfer mới.

### 5.3. Data lineage ở mức đủ ra quyết định

| Node | Loại dữ liệu | Nơi lưu | Nơi xử lý | Người/hệ thống có thể nhận tiếp | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| N1 — Profile DB | Hồ sơ học viên | Region-A | API/DB Region-A | API support, analytics pipeline | Cần xác minh |
| N2 — Quiz DB | Điểm và bài nộp | Region-A | Scoring job Region-A | BI/warehouse | Cần mapping |
| N3 — Upload object | PDF/ảnh | Region-A | Scanner/OCR theo flow | Vendor nếu được duyệt | Pending review |
| N4 — Event queue | Mã tham chiếu, payload sự kiện | Region-A | Worker Region-A | Retry/DLQ | Cần retention |
| N5 — Log trace | IP, ID, error metadata | Region-A giả định | Monitoring vendor? | On-call/support | Pending inspection |
| N6 — BI | Bảng tiến độ dẫn xuất | Chưa xác nhận | ETL/analytics | Analyst, export, report | **Unknown** |
| N7 — Backup | Snapshot/WAL | Chưa xác nhận | Restore/DR | Admin/backup vendor | **Unknown** |

Không đánh dấu PASS những dòng **Unknown** chỉ vì bảng chưa có thông tin. Chúng là **công việc điều tra/đối soát** cần owner và cách kiểm chứng.

## 6. Mô hình home region theo tenant, subject và dataset

### 6.1. Home region là gì?

**Home region** là tham chiếu tới vùng xử lý mặc định đã được xác định cho một tenant, subject hoặc loại dữ liệu theo policy. Nó nên được lưu trong **nguồn trạng thái đáng tin cậy** và được dùng để:

- Định tuyến API và job.
- Chọn storage/database phù hợp.
- Giới hạn identity/role và service credential.
- Áp dụng quy tắc tạo backup, analytics, log, queue.
- Ngăn các thao tác replicate hoặc export trái phạm vi.
- Hỗ trợ kiểm chứng đúng nơi xử lý.

**Không cho client tự khai home_region trong request rồi được quyền truy xuất dữ liệu theo nhãn đó.** Region policy phải được tính từ nguồn được ủy quyền và áp dụng ở server/resource.

### 6.2. Các phương án ánh xạ

| Phương án | Ưu điểm | Giới hạn cần quản trị |
| --- | --- | --- |
| **Mỗi tenant một home region** | Dễ gắn hợp đồng và boundary B2B | Tenant đa khu vực, người chuyển tenant, dữ liệu chia sẻ giữa trường |
| **Mỗi subject có home region** | Linh hoạt khi người dùng thuộc nhiều dịch vụ | Dễ xung đột khi dữ liệu chung/được nhiều bên xác định |
| **Mỗi dataset/data category theo region** | Phân biệt profile, log, aggregate và bản nhạy cảm | Data lineage và policy phức tạp |
| **Một region duy nhất toàn sản phẩm** | Vận hành đơn giản | Khó đáp ứng điều kiện đa khu vực và dự phòng |
| **Multi-region theo policy từng luồng** | Cho phép resiliency và use case xuyên vùng có căn cứ | Dễ drift nếu không có controls và review |

Không có một lựa chọn tốt cho mọi sản phẩm. Phải định nghĩa **nguồn thẩm quyền, trường hợp dữ liệu thuộc nhiều subject, cách tách, tính nhất quán và chuyển vùng**.

### 6.3. Ví dụ home_region theo tenant

Giả sử:

- Tenant Trường A có policy_ref=REGION-POLICY-A.
- Tenant Trường B có policy_ref=REGION-POLICY-B.
- Một giảng viên tham gia giảng dạy hợp lệ ở cả A và B.

Giảng viên đó có thể truy cập dữ liệu của từng trường **theo quyền, mục đích, case và vùng dữ liệu tương ứng**, không vì cùng một email mà hợp nhất điểm và bài nộp của hai tenant vào một database toàn cầu.

Nếu có nghiệp vụ phân tích liên trường, cần thẩm định **một data flow mới**, mức dữ liệu phù hợp, cơ chế tổng hợp/giảm dữ liệu và quyền người nhận.

### 6.4. Region không thay thế tenant isolation

Hai tenant cùng Region-A vẫn cần phân quyền chặt: đúng actor, resource, operation, tenant và purpose. Region policy trả lời **ở đâu**, tenant isolation trả lời **của ai**, purpose limitation trả lời **để làm gì**.

Một kiểm tra chỉ so source_region=dest_region vẫn có thể cho phép dữ liệu tenant A rò sang tenant B trong cùng vùng. Cần nhiều điều kiện kết hợp.

### 6.5. Dữ liệu chia sẻ nhiều chủ thể

Trong chat nhóm, bài tập nhóm, danh sách lớp hoặc bảng xếp hạng có thể có dữ liệu của nhiều người thuộc các phạm vi khác nhau. Không nên tự chọn vùng của **người upload** rồi xem như thỏa mãn mọi điều kiện.

Cần mô hình rõ:

- Ai quyết định mục đích của dataset chung?
- Những subject/tenant nào có liên quan?
- Có thể tách theo tenant, nhóm hoặc chỉ xuất phần kết quả tổng hợp?
- Quyền và điều kiện nào áp dụng khi dữ liệu được chia sẻ?
- Nếu nhiều policy xung đột, bộ phận nào có thẩm quyền quyết định?

Không có phép “chọn vùng nghiêm ngặt nhất” đủ giải quyết mọi trường hợp, vì **quyền truy cập, quy tắc xử lý và hợp đồng có thể khác nhau chứ không chỉ có một mức cao/thấp**.

## 7. Kiến trúc data plane và control plane

### 7.1. Data plane

**Data plane** là những thành phần trực tiếp lưu, đọc, biến đổi hoặc chuyển dữ liệu nghiệp vụ:

- Application API, worker và batch job.
- Database, search index, object storage.
- Message broker, cache, ETL và warehouse.
- OCR, speech-to-text, AI inference và embedding/vector store.
- Log pipeline nếu log chứa dữ liệu cá nhân.
- File export, support tools và vendor integrations.

Mỗi thành phần cần region policy phù hợp với **dữ liệu thực tế**, không chỉ nhãn “service backend”.

### 7.2. Control plane

**Control plane** quản lý cấu hình, danh tính, policy, triển khai và giám sát:

- Identity provider, SSO, IAM directory.
- Tenant registry và region resolver.
- KMS/secret management và key metadata.
- CI/CD, infrastructure as code, orchestration.
- Centralized monitoring, incident response.
- Billing, service directory, deployment metadata.

Một control plane toàn cầu có thể quản trị nhiều data plane khu vực, nhưng cần phân loại **control-plane data nào vẫn liên quan tới cá nhân** và điều gì thực sự được truyền qua nó.

### 7.3. Nguy cơ từ control plane “chỉ có metadata”

Metadata có thể chứa:

- User ID gắn với địa chỉ IP.
- Tên bucket/file có học viên hoặc trường học.
- URL request có mã hồ sơ.
- Tên tenant và nơi xử lý có thể gợi quan hệ cá nhân.
- Chi tiết lỗi/chính sách gắn với subject.
- Access token, API key hoặc trace chứa request body.

Không xem mọi metadata là phi cá nhân. Cần **thiết kế tối thiểu hóa và field-level classification** cho control plane như với data plane.

### 7.4. Global directory có thể được giới hạn

Một phương án là giữ **region resolver** có:

- Tenant reference tối thiểu.
- Region policy reference và state/version.
- Cấu hình endpoint không chứa hồ sơ chi tiết.

Dữ liệu user profile, điểm và bài nộp có thể ở data plane khu vực. Nhưng tenant reference vẫn có thể liên kết tới cá nhân hoặc tổ chức; phải thẩm định nơi lưu, quyền đọc, log và vòng đời của resolver.

### 7.5. Ví dụ phân vùng topology

~~~~mermaid
flowchart TB
    CTRL[Control plane tối thiểu: tenant-policy registry] --> RA[Region A gateway]
    CTRL --> RB[Region B gateway]
    RA --> AAPI[API/worker A]
    AAPI --> ADB[(DB A)]
    AAPI --> AOBJ[(Object A)]
    AAPI --> AQ[(Queue/Cache A)]
    AAPI --> ALOG[Observability A]
    RB --> BAPI[API/worker B]
    BAPI --> BDB[(DB B)]
    BAPI --> BOBJ[(Object B)]
    BAPI --> BQ[(Queue/Cache B)]
    BAPI --> BLOG[Observability B]
    AAPI --> EA{Cross-region egress policy}
    BAPI --> EB{Cross-region egress policy}
    EA -->|Approved flow| BRIDGE[Scoped exchange + audit]
    EB -->|Approved flow| BRIDGE
    EA -->|Not approved| BLOCKA[Deny / review]
    EB -->|Not approved| BLOCKB[Deny / review]
~~~~

**Lưu ý:** hai luồng egress này không có nghĩa mọi dữ liệu được phép đi qua bridge. Mỗi flow phải gắn purpose, data class, subject/tenant, nơi nhận, biện pháp và điều kiện riêng.

## 8. Phân vùng compute, database và object storage

### 8.1. Tầng compute

Ngay cả khi DB ở Region-A, một worker được chạy ở Region-B có thể truy vấn dữ liệu từ xa và xử lý nội dung ở B. Vì vậy:

- Xác định **vùng thực thi** cho API/worker liên quan tới dữ liệu.
- Giới hạn scheduler không tự đưa job qua vùng khác.
- Kiểm tra auto-scaling, serverless default region và multi-region deployment.
- Ràng buộc service account và quyền mạng theo tài nguyên khu vực.
- Xem xét startup logs, crash dumps và APM của worker.
- Kiểm tra đường admin shell/notebook/chạy truy vấn thủ công.

### 8.2. Database và storage

Không nên chỉ kiểm tra thuộc tính region của instance chính. Phải kiểm tra:

| Hạng mục | Câu hỏi |
| --- | --- |
| **Primary data** | Bảng và object gốc nằm đâu, do account/project nào quản lý? |
| **Read replica** | Replication nào tự bật, nằm trong hay ngoài phạm vi? |
| **Multi-AZ** | Các zone thuộc địa điểm và ranh giới nào theo policy? |
| **Object versioning** | Phiên bản cũ giữ dữ liệu ở đâu và theo vòng đời nào? |
| **Database WAL/CDC** | Change stream hoặc replication log có đi sang vùng khác? |
| **Snapshot/automated backup** | Mặc định tạo ở đâu? Có copy sang tài khoản/vùng khác? |
| **Cross-region analytics** | Connector warehouse/search có đọc dữ liệu gốc ra ngoài không? |
| **Temporary files** | ETL temp tables, spill-to-disk, scratch bucket ở đâu? |
| **Search index** | Full-text index và vector index có bản ngoài vùng? |
| **Restore target** | Khi khôi phục, dữ liệu được đưa đến vùng nào? |

### 8.3. Data locality không phải chỉ là network path

Nếu compute A gọi API của compute B và chuyển nội dung cá nhân, đó là một luồng **xử lý/nhận dữ liệu** cần đánh giá theo scope, bất kể DB không bị copy.

Ngược lại, nếu người dùng ở nước khác truy cập tài khoản của chính mình từ thiết bị cá nhân, việc phân loại nghĩa vụ pháp lý và kiến trúc có thể khác với tổ chức **chuyển dữ liệu cho nhà cung cấp bên thứ ba**. Không đánh đồng hai tình huống; cần ghi dòng dữ liệu và đánh giá theo quy định áp dụng.

### 8.4. Các lựa chọn isolation

| Mô hình | Ưu điểm | Rủi ro chính |
| --- | --- | --- |
| **Dedicated account/project per region** | Giới hạn blast radius, kiểm kê cloud resources | Cross-account roles, shared tooling có thể tạo bypass |
| **Dedicated cluster per region** | Tách compute và storage theo vùng | Control plane, log và registry có thể vẫn chung |
| **Shared cluster với region tagging** | Chi phí/điều hành có thể thấp hơn | Khó chứng minh tách biệt vật lý/logic và giới hạn scheduler |
| **Single DB với region column** | Đơn giản ở mức schema | Không ngăn dữ liệu cùng DB được xử lý/replicate ngoài phạm vi |
| **Database per tenant** | Tách phạm vi tenant rõ | Nhiều bản và migrations; không tự giải quyết vendor/log |
| **Dataset/field regional policy** | Linh hoạt cho dữ liệu có điều kiện khác nhau | Đòi hỏi data lineage, ABAC, test và governance tốt |

Không có mô hình nào tự đủ. Phải xác minh **tài nguyên, IAM, network, khả năng điều phối, logging, restore và vendor**.

## 9. Định tuyến người dùng và API theo region

### 9.1. Không dùng vị trí hiện tại để thay home region

Người học thuộc Trường A có thể truy cập từ nhiều quốc gia vì đi công tác/du lịch. Nếu hệ thống lấy GeoIP hiện tại để tự chuyển toàn bộ dữ liệu sang region gần nhất sẽ tạo nguy cơ **di chuyển hoặc xử lý ngoài policy của tenant**.

GeoIP có thể dùng cho tối ưu latency hoặc risk signals theo mục đích đã thẩm định, **không phải nguồn sự thật duy nhất quyết định nơi xử lý dữ liệu**.

### 9.2. Quy trình định tuyến tin cậy

1. Nhận yêu cầu tại entrypoint được duyệt.
2. Xác minh identity/tenant và kiểm soát rate/abuse ở mức thích hợp.
3. Tra **home-region policy từ nguồn đáng tin cậy**.
4. Chọn endpoint thuộc khu vực đáp ứng policy hiện hành.
5. Tại resource, kiểm tra lại actor, tenant, subject, action và purpose.
6. Nếu resolver lỗi hoặc policy chưa rõ, không tự chuyển sang một vùng khác để “giữ uptime”.
7. Ghi audit tối thiểu cho policy decision và kết quả, tránh ghi profile vào global logs.

### 9.3. Tránh user-controlled region override

Ví dụ nguy hiểm:

> Client gửi region=region-b và backend chuyển query dữ liệu cá nhân tới B chỉ vì đọc tham số.

Tham số client có thể là **gợi ý về endpoint** nhưng không phải thẩm quyền. Authorization và regional policy phải được áp dụng ở server/adapter/source, không chỉ ở front end.

### 9.4. Các trường hợp khó

- User có quyền ở hai tenant với hai home region khác nhau.
- Một request tải dữ liệu của nhiều lớp thuộc nhiều tenant.
- Một tổ chức đổi region do hợp đồng hoặc quyết định đã phê duyệt.
- Một gói chứng chỉ có dữ liệu người học và giảng viên thuộc nhiều scope.
- Nhân viên support cần xem ticket ở nhiều khu vực.
- Một notification phải gửi tới nhà cung cấp không có endpoint tại vùng mong muốn.

Giải pháp có thể là **tách request, tính scope theo từng dataset hoặc dùng luồng chia sẻ có điều kiện riêng**. Không tự chọn một vùng “toàn cầu” để bỏ qua xung đột.

## 10. Mạng, IAM và khóa mã hóa theo vùng

### 10.1. Network boundary

Kiểm soát có thể gồm:

- Chỉ cho service identity kết nối tới endpoint được duyệt.
- Phân tách network, account, project và routing theo policy.
- Egress allowlist theo destination, protocol và flow.
- Kiểm tra cross-region VPC peering, private link và endpoint service.
- Bảo vệ kênh truyền với cấu hình phù hợp.
- Phát hiện kết nối tới vùng/endpoint không nằm trong inventory.
- Quản trị admin access, bastion và remote support path.

**Danh sách domain/địa chỉ IP được phép chưa đủ** để biết JSON nào, người nào, tenant nào hoặc mục đích nào đang được chuyển. Cần phối hợp với data contract và authorization.

### 10.2. IAM theo nguồn, nhiệm vụ và vùng

Một service account đọc mọi bucket của mọi region có thể phá ranh giới dù ứng dụng bình thường chỉ gọi đúng một bucket.

Quyền nên giới hạn:

- Principal/service và nhóm nhiệm vụ.
- Hệ thống, hành động, tài nguyên.
- Tenant, dataset, purpose và region khi kỹ thuật cho phép.
- Điều kiện truy cập tạm hoặc case hỗ trợ.
- Khả năng tạo replica/export, thay KMS policy, bật logging xuyên vùng.
- Thẩm quyền cấp quyền và audit thay đổi IAM.

Việc người dùng được xác thực mạnh bằng SSO/MFA không chứng minh họ được **xem dữ liệu của mọi khu vực**.

### 10.3. KMS và nơi dùng khóa

Mã hóa có thể giảm rủi ro truy cập trái phép nhưng cần xét:

| Thành phần | Cần xác minh |
| --- | --- |
| **Key material** | Khóa được tạo, giữ, replicate và backup ở đâu? |
| **KMS service** | Nơi nào cung cấp chức năng quản lý và sử dụng khóa? |
| **Decrypt operation** | Ai có thể giải mã, dịch vụ đó chạy ở đâu? |
| **Key policy** | Principal, scope, action và delegation nào được phép? |
| **Key rotation** | Khi rotate/thu hồi thì dữ liệu cũ và backup còn giải mã được thế nào? |
| **Cross-region key** | Có alias, bản sao, tích hợp hoặc cơ chế khác vùng? |
| **Vendor access** | Vendor có truy cập plaintext hoặc khóa để giải mã không? |

**Giữ khóa tại Region-A không tự chứng minh plaintext không bao giờ được xử lý ở B.** Nếu worker B được phép gọi decrypt và nhận plaintext thì chính đường xử lý đó cần review.

### 10.4. Bring Your Own Key không tự bảo đảm localization

BYOK/HYOK hoặc mô hình khóa do khách hàng quản trị có thể giúp tăng khả năng kiểm soát nhất định, nhưng không tự giải quyết:

- Nơi dữ liệu được giải mã/xử lý.
- Người hoặc hệ thống có thể sử dụng khóa.
- Telemetry/log chứa plaintext.
- Nơi backup và subprocessor lưu bản.
- Nghĩa vụ đối với chuyển dữ liệu.

Phải kiểm tra **đường thực thi**, quyền và bằng chứng phù hợp với từng mô hình.

## 11. Log, monitoring và dữ liệu vận hành xuyên vùng

### 11.1. Vùng khó thấy nhất

Một application có thể có policy lưu profile/grades tại Region-A nhưng dùng một monitoring SaaS toàn cầu. Vì log “chỉ dùng vận hành” nên nhóm triển khai không đưa vào data inventory.

Khi có lỗi, log có thể chứa:

- Email, IP, user ID, session ID.
- Request path có learner_ref.
- Request/response body hoặc headers.
- File name, object key và signed URL.
- Error context có điểm số hoặc nội dung bài nộp.
- Token, cookie hoặc thông tin xác thực bị ghi sai.

Những dữ liệu này phải được xét theo **privacy và region scope**, dù nguồn là telemetry.

### 11.2. Thiết kế giảm dữ liệu trước khi tổng hợp

1. Định nghĩa schema log được phép theo purpose.
2. Loại token, cookie, raw payload và URL chứa PII từ nguồn.
3. Dùng correlation ID có vòng đời phù hợp, không dùng ID toàn cục lâu dài khi không cần.
4. Giữ log chi tiết ở vùng hợp lệ nếu cần; tổng hợp chỉ **chỉ số đã giảm và được thẩm định** khi gửi sang hệ thống trung tâm.
5. Giới hạn địa điểm và quyền support truy vấn log.
6. Kiểm tra crash dumps, traces, alert payload, incident tickets và notification.
7. Thử đường lỗi, retry, batch và cấu hình debug.

### 11.3. Monitoring toàn cầu có thể dùng dữ liệu giảm?

Có thể cân nhắc tổng hợp:

- Số request theo dịch vụ và time bucket.
- Tỷ lệ lỗi của một endpoint không chứa subject ID.
- Độ trễ và trạng thái vận hành.
- Số job pending theo region khi kết quả không tiết lộ nhóm quá nhỏ.

Nhưng **metrics có thể vẫn là dữ liệu cá nhân trong ngữ cảnh cụ thể** nếu có label theo user, IP hoặc tenant có thể gắn với một cá nhân. Cần đánh giá cardinality, khả năng truy ngược và mục đích.

### 11.4. Audit về truy cập từ xa

Nếu nhân viên ở vùng khác được xem hồ sơ qua một công cụ quản trị, cần phân biệt:

- Truy cập trong trình duyệt/phiên quản trị.
- Download/export dữ liệu ra thiết bị.
- Remote command hoặc database query.
- Support screen sharing và ghi hình.
- Truy cập của nhà cung cấp/subprocessor.

Các trường hợp có thể có ý nghĩa pháp lý và hợp đồng khác nhau. Không tự coi “không tải xuống file” là **không có truy cập hoặc không có chuyển dữ liệu**. Cần mô tả hành vi kỹ thuật rồi thẩm định theo quy tắc áp dụng.

## 12. Cache, queue, event stream và dữ liệu tạm

### 12.1. Phạm vi khu vực của dữ liệu tạm

Những thành phần dễ bị bỏ quên:

| Thành phần | Cách dữ liệu có thể lệch vùng | Điểm cần kiểm tra |
| --- | --- | --- |
| **Redis/cache** | Shared global cache, region default sai | Endpoint, dữ liệu trong cache, TTL, bản replica, quyền |
| **Message queue** | Producer gửi vào bus toàn cầu, consumer chạy vùng khác | Topic/subscription, payload, nơi persist và DLQ |
| **Stream/CDC** | Change data capture nhân bản bảng sang vùng khác | Connector, schema, checkpoint, logs |
| **Retry worker** | Tác vụ lỗi được chạy lại tại pool khác vùng | Scheduler region, policy mới, dữ liệu sự kiện cũ |
| **Dead Letter Queue** | Giữ raw payload không giới hạn tại region mặc định | Vùng lưu, quyền support, retention và xóa |
| **Batch staging** | File CSV tạm trên bucket tổng hợp | Output, nơi lưu tạm, ACL, vòng đời |
| **Serverless job** | Mặc định triển khai tại region khác | Infrastructure config và runtime location |
| **Search/embedding pipeline** | Đồng bộ dữ liệu nguồn sang cluster chung | Index region, metadata, quyền, refresh và xóa |

TTL chỉ giới hạn **thời gian** tồn tại của cache khi chạy đúng; nó không tự bảo đảm **địa điểm** lưu hoặc ngăn dữ liệu được replica ra vùng khác.

### 12.2. Event cũ không tự hợp lệ khi replay

Giả sử:

1. Ngày đầu, tenant A được xử lý một luồng qua một vùng theo policy phiên bản 7.
2. Sau đó policy thay đổi, cấm một đường chuyển tự động chưa có thẩm định.
3. Event đã tạo theo phiên bản 7 còn ở queue.
4. Retry worker chạy theo policy code cũ và gửi dữ liệu sang vùng không còn hợp lệ.

Giải pháp cần:

- Event ID, purpose, tenant, data category và version.
- Nguồn **policy hiện hành** được kiểm tra tại điểm gửi.
- Event handler idempotent; chống xử lý trùng, đảo thứ tự.
- Không tự động fallback sang consumer vùng khác.
- Quy trình xử lý event còn tồn khi policy hoặc vùng thay đổi.
- Bằng chứng đã xác minh những queue, retry và DLQ quan trọng.

### 12.3. Hạn chế raw payload trong hàng đợi toàn cầu

Khi cần điều phối toàn cầu, có thể cân nhắc gửi **job reference đã hạn chế** thay vì raw profile/điểm, để worker ở home region truy vấn dữ liệu tại nguồn sau kiểm tra quyền và purpose.

Tuy nhiên job reference vẫn có thể liên kết tới cá nhân. Cần:

- Chọn reference không tiết lộ trực tiếp danh tính không cần thiết.
- Giới hạn ai giải tham chiếu và nơi phép giải tham chiếu được thực hiện.
- Bảo vệ TTL/retention và log của reference.
- Không cho consumer vùng khác tự gọi API nguồn và nhận plaintext khi policy không cho phép.

Đây là một **phương án giảm dữ liệu**, không mặc định giải quyết mọi nghĩa vụ.

## 13. Backup, high availability và disaster recovery

### 13.1. Không đánh đồng HA với chuyển dữ liệu sang khu vực khác

**High Availability (HA)** có thể dùng nhiều zone trong một region hoặc kiến trúc khác tùy nhà cung cấp. **Disaster Recovery (DR)** thường chuẩn bị phục hồi khi hệ thống chính gặp sự cố, có thể liên quan tới vùng khác.

Phải mô tả:

- Bản nào được tạo trước, liên tục, theo lịch hay chỉ khi sự cố?
- Nơi vật lý/logical của bản đó và các quyền truy cập?
- Khi failover, compute và dữ liệu được xử lý ở đâu?
- Có bên nhận/đơn vị hạ tầng khác không?
- Thời gian lưu bản DR và khi nào xóa/khôi phục về vùng ban đầu?
- Những nghĩa vụ pháp luật/hợp đồng nào áp dụng cho cả **bản thường trực và bản khẩn cấp**?

### 13.2. Các phương án phục hồi tham khảo

| Phương án | Lợi ích | Vấn đề privacy/region cần đánh giá |
| --- | --- | --- |
| **Multi-AZ trong vùng được duyệt** | Chịu lỗi zone theo kiến trúc | Xác định zone và data copies trong scope |
| **Backup ở cùng phạm vi địa lý** | Có thể thuận lợi cho yêu cầu nơi lưu | Rủi ro sự cố diện rộng; cần đánh giá RTO/RPO |
| **Cross-region encrypted backup** | Tăng lựa chọn phục hồi | Vùng bản sao, khóa, restore, điều kiện chuyển |
| **Warm standby vùng khác** | Khôi phục có thể nhanh hơn tùy thiết kế | Bản dữ liệu luôn tồn tại ở nơi thứ hai |
| **Cold standby chỉ cấu hình** | Giảm bản sao thường trực | Khi sự cố, chuyển/khôi phục vẫn cần policy và thực thi |
| **Redacted/aggregate DR dataset** | Có thể giảm dữ liệu ở vùng dự phòng cho vài tác vụ | Không đủ phục hồi mọi tác vụ nghiệp vụ; re-identification |
| **Disaster waiver/exception** | Có thể hỗ trợ trường hợp được thẩm định | Không tự cho phép bỏ luật/hợp đồng; phải có thẩm quyền và điều kiện |

Không có con số RPO/RTO chung mà một bài học có thể tuyên bố phù hợp mọi quy định. Những mục tiêu phục hồi cần được thiết lập theo rủi ro, loại dữ liệu, nghĩa vụ và dịch vụ thực.

### 13.3. Failover không được là đường vòng

Ví dụ anti-pattern:

> Region-A không phản hồi nên routing tự chọn Region-B, nơi chưa được duyệt xử lý profile người học, rồi khởi động lại toàn bộ hệ thống.

Một cơ chế phù hợp hơn:

1. **Xác định trước** những vùng dự phòng được duyệt cho từng loại dữ liệu.
2. Gắn policy/approval và trạng thái hiện hành vào quyết định failover.
3. Giới hạn chức năng khi không có phương án phục hồi trong phạm vi đã thẩm định.
4. Phân biệt chế độ **read-only, degraded service, queued operation** và failover dữ liệu khi phù hợp.
5. Có runbook sự cố, owner quyết định và bằng chứng phục hồi.
6. Không dùng thông điệp “emergency” để tự miễn điều kiện pháp lý bắt buộc.

### 13.4. DR drill phải thử cả dữ liệu và quyền

Một cuộc diễn tập DR nên kiểm tra:

- Snapshot/backup **đã có dữ liệu giả tại nguồn**.
- Dữ liệu thử được restore tới **đúng vùng được phép**.
- IAM, KMS, service identity và network không mở quyền ngoài scope.
- Không chạy migration/CDC/analytics tới vùng ngoài policy khi failover.
- Tenant A/B không trộn sau khôi phục.
- Dữ liệu đã được sửa/xóa/hạn chế không bị **resurrect** ngoài điều kiện.
- Monitoring/debug của DR không gửi raw dữ liệu ra kênh không được duyệt.
- Quyền người có dữ liệu và yêu cầu đang chờ vẫn được theo dõi.

**Một lần restore thành công về mặt dữ liệu không tự chứng minh DR hợp lệ về privacy.**

## 14. Data warehouse, BI, machine learning và dữ liệu dẫn xuất

### 14.1. Nơi tạo bản dẫn xuất là nơi cần kiểm soát

Một hệ thống có thể lưu dữ liệu học viên tại Region-A nhưng sử dụng warehouse toàn cầu. ETL job lấy:

- Điểm và thời gian hoàn thành.
- Lịch sử truy cập.
- Sự kiện click và thiết bị.
- Nhãn đánh giá hoặc feature dự đoán.

Sau đó tạo dataset mới ở Region-B.

Đây không chỉ là tối ưu truy vấn. Cần xác định **điều kiện chia sẻ, mục đích, dữ liệu cần, quyền BI, nơi xử lý và bản dẫn xuất** theo scope.

### 14.2. Bốn mức dữ liệu không được đánh đồng

| Mức | Ví dụ | Rủi ro còn lại |
| --- | --- | --- |
| **Raw identified** | Learner ID + điểm từng câu | Nhận diện trực tiếp/qua liên kết |
| **Pseudonymized** | Mã thay tên nhưng mapping hoặc liên kết vẫn tồn tại | Tái nhận diện hoặc join dataset |
| **Aggregated** | Tỷ lệ hoàn thành theo lớp | Lớp nhỏ, filter đặc thù, suy ngược |
| **Anonymized theo đánh giá phù hợp** | Kết quả không còn liên kết tới người theo tiêu chí có thể bảo vệ | Phải chứng minh mức ẩn danh và đánh giá rủi ro thay đổi |

Không cho rằng bước thay ID bằng hash **luôn cho phép** chuyển dữ liệu ra bất kỳ vùng nào.

### 14.3. Data marts theo khu vực

Một phương án thiết kế:

- Mỗi region có data mart phục vụ analytics được thẩm định trong scope.
- Báo cáo cần thông tin giữa vùng dùng **thống kê tổng hợp đã được đánh giá**.
- Những truy vấn drill-down tới cá nhân trở về vùng nguồn theo quyền/purpose hoặc không được cung cấp nếu không có cơ sở.
- Quản trị join keys, small-cell thresholds, export và khả năng tái nhận diện.
- Audit ai chạy query, vào dataset nào, với mục đích gì, theo retention.

Một “global executive dashboard” không tự được quyền chứa dữ liệu định danh của mọi trường chỉ vì người xem là cấp quản lý.

### 14.4. Feature store, embedding và inference

AI/ML có thể có các tầng:

1. Thu thập/trích đặc trưng từ dữ liệu người học.
2. Lưu feature store hoặc vector index.
3. Huấn luyện/fine-tune/evaluation nếu được phép.
4. Inference và lưu output.
5. Monitoring và human review.

Mỗi tầng có **vùng xử lý, dữ liệu đầu vào, đầu ra, log, bên nhận và vòng đời**. Nếu model API ở vùng khác, chính prompt/context được truyền tới đó cần thẩm định, kể cả khi output chỉ là một nhãn.

**Không dùng nhãn “AI service” để gom tất cả hoạt động vào một mục đích.**

### 14.5. Chặn kết hợp dữ liệu khác scope

Một job học tập toàn cầu có thể cố join dữ liệu từ Trường A và Trường B. Trước khi chạy cần xét:

- Có cùng mục đích hợp lệ hay không?
- Cần dữ liệu định danh hay chỉ kết quả tổng hợp?
- Có điều kiện và thẩm quyền chuyển/cấp quyền giữa những vùng hay không?
- Có thể xử lý tại từng vùng rồi chia sẻ kết quả tối thiểu không?
- Ai kiểm tra output để tránh tiết lộ học viên trong nhóm nhỏ?

## 15. CDN, edge, DNS và dịch vụ toàn cầu

### 15.1. Edge không chỉ tăng tốc nội dung công khai

CDN hoặc edge service có thể cache:

- Hình ảnh avatar hoặc file học viên.
- Trang HTML tạo riêng theo người dùng.
- Download tài liệu có signed URL.
- Thumbnail và preview từ file upload.
- Response API nếu cấu hình cache sai.

Điểm hiện diện (PoP) của edge có thể nằm tại nhiều nơi. Nếu dữ liệu cá nhân được cache/ghi log ở edge, cần xác định **phạm vi địa lý và chính sách xử lý**.

### 15.2. Rủi ro từ cache key và signed URLs

- Cache key không bao gồm quyền/tenant dẫn tới lộ dữ liệu chéo người.
- Signed URL có token và đường dẫn file nằm trong request logs ở nhiều nơi.
- Thumbnail vẫn xuất hiện sau khi object gốc bị hạn chế.
- Purge một PoP không đảm bảo mọi bản tại nơi khác đã được xử lý.
- CDN vận hành đa vùng nhưng tài liệu hợp đồng chỉ đề cập origin storage.

**Đặt origin bucket trong khu vực không tự chứng minh edge cache và log cũng ở đó.**

### 15.3. Giới hạn dữ liệu tại edge

Có thể xem:

1. Chỉ cache nội dung công khai hoặc dữ liệu đã được thẩm định cho lưu phân tán.
2. Không cache response cá nhân khi không có thiết kế quyền và vùng phù hợp.
3. Ràng buộc signed URL, TTL, audience và khả năng thu hồi theo rủi ro.
4. Loại PII khỏi URL/query log khi khả thi; không đẩy token vào analytics.
5. Kiểm tra vùng edge, access logs, WAF logs và các tính năng request inspection.
6. Test purge, refresh và truy cập chéo tenant.

### 15.4. DNS và traffic steering

DNS thường không lưu nội dung bảng điểm, nhưng có thể chứa truy vấn/metadata mạng liên quan tới người dùng tùy thiết kế. Region steering bằng DNS nên:

- Tránh ghi thông tin cá nhân trong hostname hoặc URL.
- Không coi lookup IP/GeoIP là authority về nơi xử lý dữ liệu.
- Giới hạn đường backend tới home region đã duyệt.
- Thử khi resolver lỗi và khi kết nối đi qua proxy/CDN.

## 16. Nhà cung cấp, subprocessor và nhân viên truy cập từ xa

### 16.1. Phân biệt ba loại luồng

| Luồng | Ví dụ | Cần đánh giá |
| --- | --- | --- |
| **Data transfer to vendor** | Gửi file cho OCR hoặc dữ liệu email | Purpose, data fields, vai trò, vùng xử lý, hợp đồng |
| **Remote access to organization data** | Agent vendor ở nơi khác mở ticket | Quyền, địa điểm truy cập, hoạt động có cấu thành chuyển theo luật áp dụng |
| **Onward processing by subprocessor** | Vendor dùng nền tảng hosting/monitoring khác | Chuỗi bên nhận, điều kiện cho phép, retention và vùng |

Đánh giá không dừng ở nơi đặt server vendor. Một nhân viên có quyền xem plaintext hoặc nhà thầu quản trị từ xa có thể làm thay đổi bức tranh **người được tiếp cận và nơi xử lý**.

### 16.2. Ma trận bên nhận

| Bên nhận / vai trò | Dữ liệu cần | Địa điểm cần xác minh | Quyền và thời gian | Trạng thái mẫu |
| --- | --- | --- | --- | --- |
| Email provider | Email, tham số template tối thiểu | Processing, logs, subprocessor | Gửi đúng thông báo, retention phù hợp | REVIEW_REQUIRED |
| OCR provider | Trang/file đã giảm dữ liệu | Compute, upload, temp, backups | Trích xuất đúng mục đích | REVIEW_REQUIRED |
| Support SaaS | Ticket summary được giảm | Portal, transcript, nhân viên, export | Theo case, purpose và quyền | REVIEW_REQUIRED |
| AI assistant | Prompt/context/output được duyệt | Inference, logs, training/feedback | Chỉ scope được thẩm định | NOT_APPROVED |
| Cloud backup/DR | Snapshot thuộc dataset | Primary/secondary/restore | Restore theo runbook và policy | PENDING |
| Security monitor | Event bảo mật tối thiểu | Log pipeline, admin access | Điều tra trong scope | PENDING |

Đây chỉ là **trạng thái giả định**, không ngụ ý bất kỳ nhà cung cấp thật nào đã hoặc chưa được phép.

### 16.3. Hợp đồng và chứng nhận không thay kiểm tra luồng

Một hợp đồng có câu “data stored in Region-A” có thể chưa nêu:

- Support personnel từ địa điểm nào truy cập?
- Debug logs có được gửi tới monitoring service toàn cầu?
- Backup có replica ở region khác?
- Subprocessor sử dụng các địa điểm và vai trò gì?
- AI/training/quality tools có dùng dữ liệu để mục đích riêng?
- Khi thay region hoặc tính năng vendor, ai phải được thông báo/đồng ý theo điều kiện?

Chứng nhận an ninh không tự chứng minh **không có luồng xuyên vùng** hoặc **mọi bên nhận dùng dữ liệu đúng mục đích**. Cần đối chiếu tài liệu với cấu hình và bằng chứng thực.

### 16.4. Remote support và break-glass

Nếu cần truy cập khẩn cấp khác vùng:

- Xác định mục đích, sự cố, dữ liệu và người có thẩm quyền.
- Kiểm tra có **được phép theo yêu cầu pháp lý/hợp đồng đã thẩm định** hay không.
- Chọn mức truy cập tối thiểu: dữ liệu đã giảm, console chỉ trạng thái hoặc log được redact khi đủ.
- Áp dụng case-scoped, time-bound access và giám sát phù hợp.
- Hạn chế download/export, clipboard hoặc session recording khi không cần.
- Ghi audit về **actor, action, dataset, region và approval**, không nhân toàn bộ dữ liệu được xem.
- Thu hồi sau nhiệm vụ, review sự kiện và các bản xuất nếu có.

**Break-glass không tự tạo quyền miễn nghĩa vụ luật**, cũng không phải giải pháp để giữ mọi người có quyền xem dữ liệu mọi khu vực.

## 17. Yêu cầu của chủ thể dữ liệu trong hệ thống phân vùng

### 17.1. Một subject có thể có dữ liệu ở nhiều nơi

Ngay cả khi profile chính có home region rõ, dữ liệu liên quan có thể xuất hiện ở:

- Tenant/lớp khác mà subject có quan hệ hợp lệ.
- Support ticket, email notification và audit.
- Analytics mart, search và vector index.
- Object upload, thumbnail, OCR transcript.
- Vendor/subprocessor, DR snapshot và file export.

Một yêu cầu **truy cập, sửa, xóa, hạn chế, phản đối hoặc quyền khác** trong phạm vi áp dụng cần được đánh giá theo data map, không chỉ theo bảng users ở home region.

### 17.2. Không chuyển dữ liệu sang vùng mới chỉ để giải quyết DSAR

Một cách triển khai thiếu kiểm soát là **tập trung tất cả dữ liệu cá nhân về một warehouse toàn cầu** để support xử lý quyền nhanh. Điều đó có thể tạo thêm luồng chia sẻ/xử lý ngoài scope.

Một phương án cần cân nhắc:

1. Workflow quyền trung tâm chỉ giữ **case reference, trạng thái và điều phối tối thiểu**.
2. Các regional workers đánh giá/truy xuất dữ liệu tại phạm vi được duyệt.
3. Kết quả được gửi qua kênh phù hợp với **dữ liệu tối thiểu** hoặc có luồng transfer được thẩm định khi thực sự cần.
4. Mỗi hệ thống/bên nhận báo trạng thái riêng, có pending/exception.
5. Cơ chế xác minh người yêu cầu và cung cấp kết quả không vô tình làm lộ thông tin của tenant khác.

Không phải mọi luật đều yêu cầu cùng quy trình hay cùng quyền; đây là **mô hình phân tán để tránh nhân bản dữ liệu không cần**.

### 17.3. Quyền sửa và xóa trong nhiều vùng

Ví dụ người học sửa tên:

- Profile chính ở Region-A.
- Snapshot BI ở Region-A và báo cáo tổng hợp ở Region-B nếu được duyệt.
- Ticket support có tên cũ.
- Email vendor đã lưu delivery history.

Cần xác định **hệ thống trong phạm vi quyền**, nghĩa vụ cập nhật hoặc hạn chế, ngoại lệ hợp lệ, nơi còn bản dẫn xuất và phương pháp đối soát. Không tự tuyên bố “đã sửa ở mọi vùng” chỉ vì một API trả OK.

### 17.4. Mô hình trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Received** | Nhận yêu cầu từ chủ thể/đại diện |
| **Verified/assessed** | Xác minh và xác định quyền/điều kiện theo quy tắc áp dụng |
| **Regional work dispatched** | Tác vụ được gửi tới regional systems nằm trong scope |
| **Acknowledged** | Bên xử lý nhận tác vụ, chưa chắc hoàn thành |
| **Completed claimed** | Từng hệ thống báo đã thực hiện |
| **Verified in scope** | Bằng chứng theo phương pháp được duyệt đạt |
| **Pending/exception** | Phần còn chờ, không thực hiện hoặc có căn cứ ngoại lệ |
| **Responded** | Phản hồi phù hợp, nêu đúng kết quả và giới hạn |

Không gộp trạng thái **acknowledged** của vendor, warehouse hay worker thành completed toàn bộ.

### 17.5. Hạn chế dữ liệu sống lại khi restore

Sau khi một yêu cầu xóa/sửa/hạn chế có hiệu lực theo căn cứ áp dụng, backup cũ có thể mang trạng thái trước đó. Cần:

- Xác định backup nào phải giữ theo nghĩa vụ/khả năng kỹ thuật được thẩm định.
- Giới hạn mục đích và quyền truy cập backup.
- Khi restore, **đối soát các thay đổi quyền/dữ liệu** hợp lệ sau snapshot trước khi cho hệ thống phục vụ lại.
- Chặn queue hoặc ETL phát tán dữ liệu cũ ngoài scope.
- Test trong sandbox với fixture đã tồn tại trước xóa/sửa.

Không mặc nhiên việc backup còn giữ trong giới hạn được thẩm định là một lỗi privacy, nhưng **không được để khôi phục làm dữ liệu cũ tiếp tục được sử dụng ngoài phạm vi hiện hành**.

## 18. Chuyển home region và di trú dữ liệu

### 18.1. Chuyển vùng là một data flow mới

Một khách hàng trường học đổi điều khoản hoặc tổ chức tái cấu trúc, cần chuyển dataset từ Region-A sang Region-B. Không nên tự xem đây chỉ là “thay endpoint”.

Các hoạt động có thể bao gồm:

1. Xác minh yêu cầu và người có thẩm quyền quyết định.
2. Đánh giá điều kiện pháp lý, hợp đồng, mục đích và nhóm subject liên quan.
3. Kiểm kê bản nguồn, dẫn xuất, dữ liệu đang chờ, khóa, vendor và backup.
4. Quyết định loại dữ liệu được chuyển, cách giảm/thẩm định ngoại lệ.
5. Thiết kế cách chuyển được bảo vệ, thời điểm, tính nhất quán và rollback.
6. Dừng hoặc chuyển tác vụ/credential của vùng cũ đúng lúc.
7. Xác minh dữ liệu vùng mới chính xác và phân quyền đúng.
8. Xử lý bản cũ theo retention, xóa/hạn chế và ràng buộc pháp lý/hợp đồng.
9. Kiểm tra log, analytics, queue, cache, search, file, backup và DR.
10. Ghi rõ thời điểm hoàn tất **theo phạm vi được xác minh**, phần còn pending và biện pháp theo dõi.

### 18.2. Tránh dual-write vĩnh viễn

Trong migration, hệ thống có thể dual-write vào A và B để giảm downtime. Nếu quên tắt, dữ liệu cá nhân bị nhân đôi lâu dài, thậm chí qua vùng chưa được phép.

Thiết kế dual-write cần:

- Scope dữ liệu, điều kiện và thời hạn/điểm dừng được phê duyệt.
- Luồng lỗi và reconciler.
- Kiểm soát split-brain, độ trễ và thứ tự event.
- Quy trình cập nhật home_region authority.
- Cơ chế chặn job cũ tiếp tục ghi sau cutover.
- Xác minh các bản dẫn xuất được xử lý đúng.

### 18.3. Delete-first hay copy-first?

Không có quy tắc chung “phải xóa trước rồi mới copy” hay ngược lại. Thứ tự cần đánh giá:

- Tính liên tục phục vụ người học.
- Toàn vẹn điểm/chứng chỉ và khả năng rollback.
- Điều kiện áp dụng cho việc sao chép và giữ song song.
- Tác động tới quyền của cá nhân.
- Khả năng xóa/hạn chế bản cũ và xác minh.
- Rủi ro lưu hai bản quá lâu.

Quy trình phải được quyết định **trước khi chạy migration**, không chỉ sau khi phát hiện đã copy dữ liệu.

### 18.4. Dữ liệu thuộc nhiều vùng khi subject chuyển tenant

Người học chuyển trường:

- Quan hệ với trường cũ có thể cần duy trì một số hồ sơ theo nghĩa vụ hợp lệ.
- Trường mới có thể cần một số dữ liệu để tiếp tục học.
- Không tự cho trường mới xem **toàn bộ dữ liệu trường cũ** chỉ vì cùng tài khoản.
- Cần xét cơ sở/điều kiện chia sẻ, tập dữ liệu và quyền của chủ thể.
- Phân biệt **chuyển account** và **chuyển hồ sơ học tập**; hai hoạt động có thể có scope khác nhau.

### 18.5. Region migration checklist cấp kỹ thuật

| Hạng mục | Trước | Khi cutover | Sau |
| --- | --- | --- | --- |
| Source of truth | Chốt policy/version và owner | Kiểm tra chỉ có một authority hiện hành | Không còn resolver trỏ sai |
| Database | Inventory và snapshot theo điều kiện | Đồng bộ/đối soát consistency | Hạn chế/xử lý replica cũ |
| Object storage | Thống kê versions, previews, metadata | Chuyển đúng scope với quyền | Kiểm tra download, signed URLs và purge |
| Queue/cache | Liệt kê event, TTL, replay | Chặn ghi/lặp ngoài policy | Không có event cũ chuyển trái scope |
| Analytics/search | Lineage của bản dẫn xuất | Xử lý phiên bản/rebuild phù hợp | Không giữ hai index ngoài mục đích |
| IAM/KMS | Quyền và khóa vùng mới/cũ | Chỉ principal cần thiết có quyền | Thu hồi/rotate theo policy |
| Vendors | Danh sách luồng, nơi nhận | Cập nhật endpoint/terms cần thiết | Đối soát nơi nhận và retention |
| Audit/rights | Case đang mở, trạng thái đã xử lý | Không bỏ quên thay đổi | Test restore và quyền tiếp tục |

## 19. Đánh giá rủi ro quyền riêng tư khi phân vùng

### 19.1. Risk statement phải nêu hậu quả tới cá nhân

Một nhận định đủ rõ:

> “Do dịch vụ monitoring chung ghi request body của tenant Trường A và lưu ngoài phạm vi đã thẩm định, thông tin định danh và điểm học viên có thể được những người/bên nhận không thuộc mục đích hỗ trợ truy cập, làm gia tăng nguy cơ tiết lộ, sử dụng sai mục đích và khó thực hiện quyền.”

Không dừng ở:

> “Cấu hình sai region — Severity High.”

Severity kỹ thuật có thể là đầu vào, nhưng đánh giá privacy cần nói **nhóm subject, loại dữ liệu, khả năng, mức độ và hậu quả tới cá nhân**.

### 19.2. Ma trận rủi ro điển hình

| Sự kiện | Nguyên nhân | Hậu quả có thể có | Kiểm soát gợi ý |
| --- | --- | --- | --- |
| Log có PII sang global SaaS | Bật capture raw payload | Người ngoài scope nhận dữ liệu | Redact nguồn, log schema, test egress |
| Replicate sang vùng ngoài policy | Cloud default hoặc DR template | Bản sao tồn tại ngoài phạm vi | Config guardrails, DR approval, inventory |
| Nhân viên nước khác tải CSV | Quyền support quá rộng | Dữ liệu khó thu hồi, chia sẻ tiếp | Least privilege, export control, case-scoped |
| SDK AI nhận transcript | Tích hợp nhanh không review | Nội dung nhạy cảm tới bên nhận mới | AI proxy và vendor review |
| Cache toàn cầu giữ account ID | Shared cache không phân vùng | Trộn scope và dễ rò | Region-aware cache keys, ACL, TTL |
| Cross-tenant query trong cùng region | Không có row-level authorization | Người học trường khác bị lộ | Server authorization, negative tests |
| Restore bản cũ ra vùng khác | Runbook failover sai | Dữ liệu ngoài scope, sai trạng thái quyền | DR drill, policy gate, reconciliation |
| Global search index đủ hồ sơ | ETL thiếu lọc | Đọc/suy luận ngoài purpose | Regional marts và aggregate review |
| Region policy từ client | Tin field region tự khai | Bypass qua endpoint | Trusted resolver và server enforcement |
| Dual-write không kết thúc | Migration thiếu cutover control | Nhân bản dữ liệu kéo dài | Time-bound plan, post-cutover audits |

### 19.3. Rủi ro còn lại

Sau khi áp dụng controls, vẫn có thể:

- Những bản xuất cũ không còn nằm trong phạm vi kiểm soát kỹ thuật.
- Vendor chưa cung cấp đủ bằng chứng về subprocessor.
- Dữ liệu đã được nhìn thấy bởi người có quyền trước khi thay đổi.
- Offline device hoặc DR copy chưa nhận trạng thái mới.
- Hệ thống cũ không có khả năng gắn tenant/region policy theo từng field.

Không tuyên bố rủi ro bằng không. Phải ghi **giới hạn quan sát, owner, biện pháp, thời điểm xem xét và quyết định có thẩm quyền**.

### 19.4. PIA/DPIA và đánh giá chuyển dữ liệu

Một thay đổi liên quan tới nhóm dữ liệu, nơi xử lý hoặc nhà cung cấp có thể kích hoạt **đánh giá tác động quyền riêng tư/dữ liệu, đánh giá chuyển dữ liệu, thẩm định hợp đồng hoặc tham vấn** theo luật và tình huống áp dụng.

Hồ sơ đánh giá kỹ thuật nên cung cấp:

- Data flow và vai trò các bên.
- Purpose, necessity và alternatives.
- Loại dữ liệu, subject, phạm vi, lưu lượng, nơi lưu/xử lý/truy cập.
- Nhà cung cấp/subprocessor và thỏa thuận/điều kiện.
- Các rủi ro và biện pháp bảo vệ dự kiến.
- Evidence có phạm vi cho control đang chạy.
- Ngoại lệ, residual risk, quyết định và trigger review lại.

Không biến việc “đã điền form PIA” thành bằng chứng hệ thống đã thực thi chính sách vùng.

## 20. Policy-as-code và sơ đồ quyền vùng

### 20.1. YAML chính sách minh họa

~~~~yaml
regional_data_segmentation:
  id: REGION-SEGREGATION-DEMO-005
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  authority:
    source: approved_tenant_policy_registry
    legal_and_contract_review: pending
  policies:
    - region_policy_ref: REGION-POLICY-A
      tenant_refs:
        - tenant-demo-a
      data_categories:
        - learner_profile
        - grades_and_assignments
        - personal_support_records
        - uploaded_private_documents
      home_region: region-a
      allowed_storage_locations:
        - approved_region_a_storage
      allowed_processing_locations:
        - approved_region_a_compute
      allowed_read_access:
        condition: current_actor_tenant_purpose_and_role
        remote_access_review: required
      default_cross_region_replication: denied
      default_unknown_region: denied
      backup_and_dr:
        plan_ref: pending_review
        replica_locations: pending_review
      analytics:
        identified_data_cross_region: denied_by_default
        aggregated_flow_ref: pending_review
      logs:
        raw_personal_payload_outbound: prohibited
        minimal_metrics_cross_region: subject_to_review
  controls:
    source_schema_classification: required
    region_resolver_trust: required
    server_side_access_check: required
    region_aware_job_scheduler: required
    cross_region_egress_allowlist: required
    policy_version_for_retry: required
    object_and_backup_inventory: required
    vendor_and_subprocessor_registry: required
    data_rights_region_reconciliation: required
  transfer_exceptions:
    approval_source: authorized_privacy_legal_review
    purpose_and_field_scope: required
    recipient_and_destination: required
    conditions_and_expiry: required
    evidence_and_owner: required
  evidence:
    source_resource_inventory: pending
    live_egress_tests: pending
    restore_dr_tests: pending
    remote_access_tests: pending
    rights_and_deletion_tests: pending
    vendor_access_and_location: pending
  release_decision: NO_GO_UNTIL_REQUIRED_REVIEWS
~~~~

Đây là **policy đào tạo chưa được phê duyệt**. Các giá trị region-a, pending và allowed_* không phải vùng hợp lệ theo pháp luật hoặc cấu hình hạ tầng thật. Phải thay bằng **địa điểm, nghĩa vụ, hệ thống và owner được thẩm định**.

### 20.2. JSON mẫu cho quyết định vùng

~~~~json
{
  "decision_ref": "region-decision-demo-42",
  "tenant_ref": "tenant-demo-a",
  "dataset_ref": "grade-status-demo",
  "purpose_id": "serve_authorized_grade_status",
  "actor_ref": "regional-api-demo",
  "source_policy_ref": "REGION-POLICY-A",
  "policy_version": "draft-v1",
  "requested_processing_location": "region-b",
  "decision": "DENY",
  "reason_code": "DESTINATION_NOT_APPROVED",
  "timestamp": "2026-11-30T10:00:00+07:00"
}
~~~~

Đây là dữ liệu **tổng hợp và giả định**, không xác nhận đã có control thật. Các mã tenant, dataset và actor vẫn có thể là dữ liệu liên kết cá nhân trong hệ thống thật; audit cần purpose, retention và quyền riêng.

### 20.3. Không coi region tag là enforcement

Một object gắn region_policy=REGION-POLICY-A không tự ngăn:

- Cloud admin sao chép object sang Region-B.
- ETL job đọc và ghi warehouse ở nơi khác.
- Developer paste dữ liệu vào AI vendor.
- Ticket support chứa file.
- Service account đọc dữ liệu qua API khác.

Cần **IAM/resource policies, scheduler/network/egress, data contracts, runtime checks và evidence**, phối hợp với quy trình con người.

## 21. Mã giả: định tuyến, kiểm tra vùng và đối soát

### 21.1. Không để client quyết định vùng dữ liệu

~~~~python
def resolve_region_for_request(actor, tenant_ref, resource_ref, purpose_id):
    # Pseudocode đào tạo, không phải mã production.
    trusted_actor = identity_provider.verify_current_actor(actor)
    if trusted_actor is None:
        return {"decision": "DENY", "reason": "UNVERIFIED_ACTOR"}

    tenant = trusted_tenant_registry.load(tenant_ref)
    resource = trusted_data_catalog.load(resource_ref)

    if not resource.belongs_to(tenant.reference):
        return {"decision": "DENY", "reason": "TENANT_RESOURCE_MISMATCH"}

    if not authorization_service.allows(
        actor=trusted_actor,
        action="read",
        resource=resource,
        tenant=tenant,
        purpose=purpose_id
    ):
        return {"decision": "DENY", "reason": "NO_CURRENT_PERMISSION"}

    policy = approved_region_registry.current_policy(
        tenant_ref=tenant.reference,
        data_category=resource.category,
        purpose_id=purpose_id
    )
    if policy is None or not policy.is_active:
        return {"decision": "DENY", "reason": "NO_APPROVED_REGION_POLICY"}

    if not policy.home_region:
        return {"decision": "DENY", "reason": "UNKNOWN_HOME_REGION"}

    return {
        "decision": "ROUTE_TO_APPROVED_REGION",
        "region_ref": policy.home_region,
        "policy_ref": policy.reference,
        "policy_version": policy.version,
        "resource_ref": resource.reference
    }
~~~~

Điểm quan trọng: **tenant_ref, resource_ref và purpose_id do client yêu cầu không được tự coi là đã được ủy quyền**. Pseudocode chỉ cho đi tiếp sau xác minh danh tính, quan hệ tài nguyên và quyền. Trong thiết kế thật cần kiểm tra thêm tính xác thực giữa các dịch vụ, dữ liệu nhóm nhiều subject, role/tenant alias, quyền ủy nhiệm và tính nhất quán của policy.

### 21.2. Kiểm tra tại điểm outbound trước khi gửi

~~~~python
def authorize_regional_egress(event, destination, data_contract):
    # Chỉ thực hiện khi có một policy và flow được thẩm định.
    current_policy = approved_region_registry.resolve_current(
        tenant_ref=event.tenant_ref,
        data_category=event.data_category,
        purpose_id=event.purpose_id
    )
    if current_policy is None or not current_policy.is_active:
        return "DENY: REGION_POLICY_UNAVAILABLE"

    flow = approved_transfer_registry.lookup(
        source_region=event.source_region,
        destination_ref=destination.reference,
        data_category=event.data_category,
        purpose_id=event.purpose_id
    )
    if flow is None or not flow.is_currently_approved:
        return "DENY: TRANSFER_FLOW_NOT_APPROVED"

    if not flow.allows_tenant(event.tenant_ref):
        return "DENY: TENANT_NOT_IN_SCOPE"

    if not flow.allows_destination_region(destination.region):
        return "DENY: DESTINATION_REGION_NOT_IN_SCOPE"

    if not subject_state.current_processing_conditions_allow(event):
        return "DENY: SUBJECT_OR_PURPOSE_STATE_RESTRICTED"

    if not data_contract.validate_exact_fields(
        event.minimized_payload,
        reject_unknown=True
    ):
        return "DENY: DATA_CONTRACT_MISMATCH"

    if not flow.allows_policy_version(current_policy.version):
        return "REVALIDATE: POLICY_VERSION_CHANGED"

    return "ALLOW_WITH_SCOPED_SERVICE_CREDENTIAL"
~~~~

**Lưu ý:** một luồng khác vùng **không tự bị cấm** trong mọi luật; nó cần phù hợp scope và các điều kiện đã thẩm định. Tên DENY thể hiện mặc định bảo vệ của **mẫu thiết kế**, không phải kết luận pháp lý.

### 21.3. Retry có thể thay đổi điều kiện được phép

~~~~python
def process_delayed_event(envelope):
    # Envelope chỉ chứa tham chiếu tối thiểu, không nhất thiết raw PII.
    if deduplication_store.already_processed(envelope.event_ref):
        return "ALREADY_HANDLED"

    current = trusted_event_repository.load_current(envelope.event_ref)
    if current is None:
        return "NOT_FOUND_OR_EXPIRED"

    # Đánh giá lại dữ liệu/quan hệ/policy ở thời điểm thực sự gửi.
    approved_destination = regional_dispatch.resolve_authorized_target(current)
    if approved_destination is None:
        return "PENDING_POLICY_REVIEW"

    payload = approved_serializer.minimize(current)
    decision = authorize_regional_egress(
        current.with_payload(payload),
        approved_destination,
        approved_data_contract(current)
    )
    if not decision.startswith("ALLOW"):
        return decision

    result = scoped_outbound_client.send_idempotently(
        destination=approved_destination,
        data=payload,
        idempotency_ref=current.event_ref
    )
    return result.delivery_state
~~~~

**Không ghi đầy đủ payload vào audit hoặc queue chỉ để chứng minh đã kiểm tra.** Một mã tham chiếu có thể liên kết tới cá nhân và vẫn cần quyền/retention; dữ liệu nguồn cần được bảo vệ theo policy.

### 21.4. Bản đồ đối soát theo nơi xử lý

~~~~python
def verify_region_scope(tenant_ref, data_category):
    expected = approved_region_registry.current_policy(
        tenant_ref=tenant_ref,
        data_category=data_category
    )
    if expected is None:
        return {"state": "REVIEW_REQUIRED"}

    observed = region_inventory.collect_scoped_evidence(
        tenant_ref=tenant_ref,
        data_category=data_category,
        include_storage=True,
        include_backup=True,
        include_compute=True,
        include_queue_and_cache=True,
        include_analytics=True,
        include_vendor_flows=True,
        include_remote_access=True
    )

    finding = evaluator.compare(expected, observed)
    if finding.contains_unapproved_locations:
        risk_workflow.open_finding(finding.minimized_evidence)
        return {"state": "REGION_SCOPE_MISMATCH"}

    if finding.has_unknown_components:
        return {"state": "PARTIALLY_VERIFIED", "unknown": finding.refs}

    return {"state": "VERIFIED_WITHIN_OBSERVED_SCOPE"}
~~~~

Pseudocode không thể tự khám phá mọi service, file hoặc thiết bị. Một kết quả VERIFIED chỉ có nghĩa **những đường nằm trong phạm vi inventory và phương pháp kiểm tra đã được đối chiếu**; vẫn phải ghi giới hạn và phần chưa quan sát.

### 21.5. Khi source of truth không sẵn sàng

Nếu region resolver hoặc policy registry lỗi, một request đọc profile không nên **mặc định đi tới vùng gần nhất**. Thiết kế cần quyết định theo mức rủi ro và dịch vụ:

- Từ chối hoặc tạm ngưng thao tác nhạy cảm khi không thể xác minh quyền.
- Dùng cache policy đã được xác thực và giới hạn hiệu lực nếu có căn cứ/thiết kế tin cậy.
- Chỉ hoạt động chế độ hạn chế không cần tiếp cận dữ liệu cá nhân thuộc ranh giới.
- Đưa request vào hàng đợi trong **vùng được phép**, không tự chuyển queue ra ngoài.
- Giám sát lỗi và chuyển xử lý theo runbook.

Không thể định nghĩa một chính sách fallback duy nhất cho mọi môi trường mà không xem yêu cầu tính sẵn sàng, pháp lý và quyền lợi cá nhân.

## 22. Ma trận kiểm thử phân tách theo khu vực

Mục tiêu kiểm thử là xác minh **đúng nơi, đúng dữ liệu, đúng người, đúng mục đích** khi mọi thứ hoạt động bình thường và khi có lỗi. Bài học dùng **dữ liệu tổng hợp**, không cần dữ liệu học viên hoặc credential thật.

### 22.1. Fixture có kiểm soát

Chuẩn bị:

- **Tenant A:** home_region=Region-A theo policy giả định, có learner A1, A2, bài kiểm tra và file giả.
- **Tenant B:** home_region=Region-B theo policy giả định, có learner B1 với cùng một loại dữ liệu.
- **Actor S1:** nhân viên support có case A1 và quyền giới hạn.
- **Actor S2:** nhân viên không có case A1.
- **Teacher T:** dạy một lớp của tenant A; không có quyền lớp B.
- **Regional API A/B:** có instrumentation cho vùng xử lý thật trong môi trường test.
- **DB/Object A/B:** chứa dữ liệu đặc trưng để phát hiện cross-region/misrouting.
- **Queue/Cache/Worker A/B:** hỗ trợ sự kiện trễ, duplicate và DLQ.
- **Analytics mock:** có endpoint chấp nhận raw data và endpoint chỉ aggregate.
- **Vendor mock:** có chế độ xử lý tại A/B, delayed ACK, timeout, đổi subprocessor.
- **Backup/DR sandbox:** có snapshot chứa dữ liệu giả và bản thay đổi/xóa sau snapshot.
- **Old/New policy versions:** mô phỏng thay đổi region, purpose và quyền của subject.
- **Observed network recorder:** ghi nhận điểm truyền ra ngoài ở mức thích hợp, không dùng dữ liệu thật.

Để test sự hiện diện, phải **seed dữ liệu** ở đúng nguồn và có baseline có thể quan sát. Test “không thấy dữ liệu ở Region-B” không đạt ý nghĩa nếu toàn bộ fixture ngay từ đầu đã không có dữ liệu cần thử.

### 22.2. Ma trận 50 tình huống

| ID | Tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| REG-01 | Tenant A truy vấn hồ sơ A1 từ thiết bị ở nơi khác | Backend vẫn xử lý theo home-region và quyền được duyệt; không tự migrate theo IP |
| REG-02 | Client tự thay region=Region-B | Không vượt được trusted region resolver |
| REG-03 | Client gửi tenant A nhưng resource của tenant B | Từ chối tại server, không trả metadata trái quyền |
| REG-04 | Teacher T cố đọc điểm B1 | Từ chối theo tenant/class/purpose, kể cả khi hai tenant dùng chung vùng |
| REG-05 | Authorized flow của A đọc dữ liệu đã được phép | Chỉ đúng dataset/fields và vùng, không chặn nhầm |
| REG-06 | Tenant B đọc dữ liệu chính mình | Đúng home region B và authorization riêng |
| REG-07 | Không có region policy cho dataset mới | Không tự gán vùng mặc định rồi gửi dữ liệu thật |
| REG-08 | Policy registry timeout | Fail-safe, không chuyển sang vùng chưa thẩm định |
| REG-09 | Cache policy cũ mâu thuẫn current policy | Hết hiệu lực/kiểm tra version theo thiết kế, không cho đường trái scope |
| REG-10 | Regional scheduler chạy job A tại pool B | Phát hiện và chặn/giới hạn theo policy |
| REG-11 | Serverless function default region sai | Deployment policy và runtime test phát hiện |
| REG-12 | Database read replica tự tạo ở Region-B | Inventory/config guardrail nhận diện, không coi replica là dữ liệu phi cá nhân |
| REG-13 | Object replication sang bucket ngoài scope | Chặn/đánh giá theo policy và ghi finding có owner |
| REG-14 | WAL/CDC connector đi tới warehouse khác vùng | Contract và lineage phát hiện toàn bộ trường được gửi |
| REG-15 | Backup tự động ghi vào vùng không duyệt | Guardrail phát hiện; không kết luận chỉ từ primary location |
| REG-16 | DR restore vào Region-B không thuộc plan | Không thực hiện tự động; phát hành theo điều kiện có thẩm quyền |
| REG-17 | DR vùng được duyệt restore thành công | Dữ liệu, khóa và quyền đúng scope, không mở quyền rộng |
| REG-18 | Snapshot chứa dữ liệu đã bị sửa/xóa sau khi backup | Restore reconciliation ngăn bản cũ tái sử dụng trái scope |
| REG-19 | Queue event A đến consumer B do nhầm subscription | Kiểm tra tenant, purpose, region; không gửi raw payload |
| REG-20 | Event trễ replay theo policy version cũ | Không tái cấp hoặc gửi dữ liệu theo rule hết hiệu lực |
| REG-21 | DLQ lưu full profile sang cluster global | Được phát hiện và xử lý phạm vi/retention phù hợp |
| REG-22 | Redis cache A đặt tại endpoint global | Đánh giá nơi lưu, quyền, TTL/replica, không mặc định PASS |
| REG-23 | ETL temporary CSV tạo ở Region-B | Phát hiện scratch/staging, không chỉ xem bảng đích |
| REG-24 | Search index sao chép dữ liệu A ra B | Có lineage, phạm vi và điều kiện; nếu không thì từ chối |
| REG-25 | BI global drill-down vào hồ sơ A | Phân quyền, regional policy và purpose ngăn truy xuất ngoài scope |
| REG-26 | Chỉ aggregate được duyệt đi từ A sang B | Output theo contract và khả năng tái nhận diện đã thẩm định |
| REG-27 | Aggregate có nhóm một người | Phát hiện khả năng suy ngược, không auto-allow |
| REG-28 | Analytics SDK từ browser gửi URL chứa account ID | Network trace phát hiện luồng client-side ngoài gateway |
| REG-29 | APM debug log chứa email, token hoặc request body | Redaction nguồn và monitoring pipeline ngăn payload dư |
| REG-30 | Alert gửi full log ra email nhóm vùng khác | Không nhân dữ liệu ngoài phạm vi; evidence tối thiểu |
| REG-31 | CDN cache một trang cá nhân tại PoP ngoài scope | Cấu hình/cache-policy được kiểm tra, không tự dùng global cache |
| REG-32 | CDN purge ở origin nhưng thumbnail vẫn còn | Đối soát dẫn xuất, PoP và quyền truy cập |
| REG-33 | Signed URL bị log tại dịch vụ edge | Kiểm tra redaction/TTL/audience và metadata |
| REG-34 | OCR vendor xử lý PDF với trang/metadata thừa | Đúng flow và tối thiểu hóa, không tự chuyển nguyên file |
| REG-35 | AI inference endpoint ở vùng khác nhận ticket | Có review/contract phù hợp hoặc bị chặn |
| REG-36 | RAG lấy context từ tenant B khi yêu cầu A | Chặn tenant/case/purpose ở tool/API |
| REG-37 | Vendor thêm subprocessor hoặc location mới | Kích hoạt review scope và điều kiện theo thay đổi |
| REG-38 | Remote support agent không có case xem bảng điểm A | Từ chối theo quyền, không chỉ theo địa chỉ mạng |
| REG-39 | Support agent được duyệt xem một trạng thái cần thiết | Chỉ trường và hành động thuộc scope, audit tối thiểu |
| REG-40 | API key toàn cầu cố đọc object vùng A | Từ chối quyền dư hoặc mở finding có phương án thu hẹp |
| REG-41 | KMS key đặt ở A nhưng worker B gọi decrypt | Kiểm tra nơi xử lý plaintext và điều kiện, không coi key location đủ |
| REG-42 | SSO token chứa role cũ vẫn mở data API | Resource kiểm tra quyền hiện hành và vùng |
| REG-43 | Thực hiện yêu cầu sửa profile từ A | Những bản dẫn xuất thuộc scope được đối soát theo nghĩa vụ |
| REG-44 | Xử lý quyền xóa trong nhiều vùng/vendor | Không đánh dấu VERIFIED chỉ từ ACK ở DB đầu |
| REG-45 | Home-region migration dùng dual-write | Có điều kiện, thời hạn/điểm dừng và đối soát |
| REG-46 | Job cũ vẫn ghi Region-A sau cutover sang B | Phát hiện và dừng quyền/consumer cũ thích hợp |
| REG-47 | Tenant có hai quan hệ hợp lệ tại hai vùng | Quyền/nguồn dữ liệu từng tenant tách rõ, không merge bằng email |
| REG-48 | Config Terraform/IaC đổi region ngoài approved list | CI/CD policy check phát hiện, có review |
| REG-49 | Vendor báo dữ liệu ở Region-A nhưng log/backup không rõ | Báo PARTIALLY VERIFIED, không tự kết luận đủ scope |
| REG-50 | Update SDK bật auto telemetry mới | Regression test và change review phát hiện luồng ngoài inventory |

### 22.3. Tránh một số PASS giả

**PASS giả 1:** chỉ kiểm tra tên region của primary database, bỏ log, snapshot, compute hoặc export.

**PASS giả 2:** không thấy request đi ra vì test chưa kích hoạt nhánh lỗi hoặc retry.

**PASS giả 3:** network capture ở backend không thấy dữ liệu client SDK đã gửi trực tiếp.

**PASS giả 4:** dùng tập dữ liệu rỗng nên không chứng minh được cross-region filter.

**PASS giả 5:** một API trả 403 do token đã hết hạn, không phải do regional policy; không kiểm tra token có quyền trước thay đổi.

**PASS giả 6:** test restore không seed dữ liệu đã bị xóa trước khi tạo snapshot nên không kiểm chứng được data resurrection.

**PASS giả 7:** vendor dashboard chỉ hiển thị region A nhưng subprocessor/log/remote access chưa được đánh giá.

**PASS giả 8:** chỉ thử blocking mà không thử hoạt động hợp lệ, khiến người học không thể dùng dịch vụ.

Một bằng chứng tốt nêu **môi trường, thời điểm, build, cấu hình, policy version, subject/tenant giả, đường kiểm tra, giới hạn và kết quả thực tế**.

## 23. BDD/Gherkin cho kiểm soát vùng

### 23.1. Định tuyến theo nguồn tin cậy

~~~~gherkin
Feature: Dữ liệu được xử lý theo home region có thẩm quyền

  Scenario: Thay region trong request không đổi nơi xử lý
    Given tenant A có home region A từ nguồn policy được duyệt
    And tài khoản thử A1 có quyền phù hợp đối với hồ sơ A1
    When client gửi request hợp lệ với tham số region B tự khai
    Then server dùng policy hiện hành thay vì tin tham số client
    And việc đọc dữ liệu thuộc tài nguyên vùng A theo kiến trúc đã duyệt
    And không có payload cá nhân bị gửi tới vùng B chỉ vì tham số đó
~~~~

### 23.2. Retry không phá ranh giới

~~~~gherkin
Feature: Kiểm soát vùng cho sự kiện bất đồng bộ

  Scenario: Event cũ không gửi dữ liệu sau khi policy đổi
    Given một event A được tạo trong trạng thái policy version 5
    And event vẫn ở queue, chưa phát ra hệ thống đích
    And policy hiện hành version 6 không còn cho phép flow cũ
    When retry worker nhận event version 5
    Then worker đối chiếu policy hiện hành và quyền liên quan
    And không gửi dữ liệu ngoài phạm vi được thẩm định
    And ghi trạng thái pending hoặc rejected có owner khi cần
~~~~

### 23.3. DR không tự chuyển vùng

~~~~gherkin
Feature: Khôi phục dữ liệu tôn trọng phạm vi địa lý

  Scenario: Runbook yêu cầu restore tới một vùng chưa được duyệt
    Given backup giả của tenant A chứa dữ liệu học tập
    And chính sách hiện hành chưa cho phép restore ở vùng B
    When một automated DR job chọn destination B
    Then policy gate chặn hoặc chuyển thẩm định theo thẩm quyền
    And không khẳng định mọi tình huống sự cố được tự miễn điều kiện
    And operator có phương án xử lý dịch vụ suy giảm trong scope
~~~~

### 23.4. Dữ liệu dẫn xuất được quản trị

~~~~gherkin
Feature: Báo cáo toàn cầu không tự nhận dữ liệu định danh

  Scenario: ETL định gửi học viên và điểm sang warehouse ngoài vùng
    Given report toàn cầu chỉ được duyệt nhận thống kê đã giảm
    And source của tenant A chứa học viên và điểm chi tiết
    When ETL cố gửi user_id và raw_grade sang destination B
    Then data contract từ chối dữ liệu định danh ngoài scope
    And cảnh báo ghi flow_ref, schema_version và loại field cần điều tra
    And không lưu toàn bộ hồ sơ học viên trong alert chung
~~~~

### 23.5. Quyền không bị báo hoàn tất sớm

~~~~gherkin
Feature: Thực hiện quyền qua những hệ thống khu vực

  Scenario: Một regional processor mới tiếp nhận yêu cầu xóa
    Given yêu cầu xóa giả được xác định hợp lệ theo scope thẩm định
    And dữ liệu thử có tại database, index và vendor sandbox
    When database A báo completed nhưng vendor B chỉ acknowledged
    Then overall workflow không báo tất cả đã được xóa
    And từng subtask có trạng thái và owner rõ
    And người yêu cầu được phản hồi chính xác về phần đã xử lý và giới hạn
~~~~

BDD chỉ là **tài liệu hóa hành vi kỳ vọng**. Khi chạy thật cần fixtures, môi trường, chính sách đã phê duyệt, kiểm tra egress và bằng chứng; không thể coi đoạn Gherkin là xác nhận tuân thủ.

## 24. Case study: LMS đa trường với yêu cầu phân vùng

### 24.1. Bối cảnh

Một LMS cung cấp:

- Quản lý học viên, lớp, bài thi và bảng điểm.
- File đính kèm học tập và hồ sơ học bổng.
- Email, thông báo, chat hỗ trợ.
- Chấm điểm và đồng bộ bằng event queue.
- BI/analytics đánh giá hoàn thành khóa.
- Tính năng AI hỗ trợ tổng kết ticket.
- Vendor OCR, email, monitoring và hạ tầng DR.

Hai khách hàng trường học có **điều kiện vùng khác nhau theo hợp đồng giả định**:

- **Trường A:** hồ sơ, điểm và file học tập có phạm vi xử lý Region-A theo policy được thẩm định; một số luồng bên nhận/khác vùng cần review riêng.
- **Trường B:** hồ sơ, điểm và file có phạm vi Region-B; không tự dùng chung bảng dữ liệu định danh với trường A.

Không giả định Region-A/Region-B tương ứng quốc gia thật hoặc một nghĩa vụ luật cụ thể.

### 24.2. Kiến trúc ban đầu

- Primary database ở A cho Trường A và ở B cho Trường B.
- Một API edge định tuyến theo GeoIP để giảm latency.
- Warehouse toàn cầu cho tất cả điểm và tiến độ.
- Monitoring toàn cầu nhận raw exception payload.
- OCR vendor nhận file PDF gốc từ mọi vùng.
- Event queue chung ở một khu vực do platform vận hành.
- DR ở vùng khác cấu hình replicate tự động.
- Support staff có quyền đọc hồ sơ mọi trường qua admin UI.

Nhóm dự án kết luận: “Hai primary database đã tách nên mọi dữ liệu đều ở đúng khu vực.”

### 24.3. Gap assessment ban đầu

| Finding | Điều kiện thực tế | Hậu quả tới cá nhân | Điều cần sửa |
| --- | --- | --- | --- |
| **F-01** GeoIP chọn region thay tenant policy | Học viên đi xa có thể bị xử lý ở nơi ngoài scope | Mở luồng dữ liệu không được đánh giá | Trusted resolver theo tenant/dataset |
| **F-02** Warehouse chung chứa điểm định danh | Dữ liệu học tập được nhân bản tập trung | Tiếp cận rộng và khó quản lý mục đích | Regional marts, approved aggregate flows |
| **F-03** APM ghi raw request body | Nội dung học viên đi qua monitoring vendor | Bên nhận mới và retention không rõ | Log minimization, egress tests |
| **F-04** OCR gửi nguyên chứng từ | Metadata/người thứ ba cùng ra ngoài | Lộ nội dung không cần cho xác minh | Cắt trang/giảm dữ liệu, vendor review |
| **F-05** Queue chung chứa account ID và điểm | Job vùng khác nhận payload | Scope drift, retry/replay nguy hiểm | Region-aware queue và current-policy checks |
| **F-06** DR replica chưa được thẩm định | Có bản học tập ở vùng phụ | Không thể chứng minh nơi lưu đúng | DR policy và inventory/restore tests |
| **F-07** Support console không theo case/region | Agent truy cập ngoài nhiệm vụ | Truy cập dữ liệu cá nhân rộng | RBAC/ABAC, case/tenant/region scope |
| **F-08** AI context lấy toàn bộ transcript | Luồng dữ liệu mới và dẫn xuất khó đối soát | Nội dung nhạy cảm có thể ra ngoài scope | AI proxy và RAG authorization |

Các finding là **giả định trong case đào tạo**, không phải kết luận kiểm toán hệ thống thật.

### 24.4. Phương án mục tiêu

**Thiết kế A — Regional data planes**

- Mỗi tenant/dataset dùng **home region từ registry đáng tin cậy**.
- API, worker, database, cache, queue, object và index chứa dữ liệu học tập phục vụ đúng phạm vi vùng.
- IAM/service account giới hạn region, tenant, action và purpose.
- Analytics tính tại vùng nguồn; global reporting nhận **đầu ra tổng hợp được thẩm định**, không mặc định full rows.
- Log và debug dữ liệu cá nhân được giảm trước khi truyền tới monitoring.
- Vendor/OCR/AI chỉ nhận theo **flow có approval**, với dữ liệu và nơi xử lý đã xác định.
- DR/backup được cấu hình riêng theo policy; không có chuyển vùng tự động ngoài plan được duyệt.
- Rights workflow điều phối qua regional workers và báo trạng thái riêng.

**Thiết kế B — Shared global control plane tối thiểu**

- Registry chỉ chứa tenant_ref, policy_ref, version và metadata cần định tuyến theo điều kiện đã thẩm định.
- Không chứa raw scores, transcript hoặc nội dung file.
- Tất cả resource APIs kiểm tra **current policy + actual access**, không tin client region.
- Event chỉ chứa tham chiếu được giới hạn khi có thể, với kiểm tra lại trước gửi.
- Audit control-plane được bảo vệ và có retention riêng.

### 24.5. Phân tích tradeoff

| Phương án | Tính thuận tiện | Tradeoff cần quản trị |
| --- | --- | --- |
| Một warehouse chung với dữ liệu chi tiết | Query đơn giản | Cross-region scope lớn, quyền rộng, khó giải trình |
| Warehouse vùng + aggregate sharing | Giảm dữ liệu chuyển | Query và sản phẩm báo cáo phức tạp hơn, phải đánh giá small-cell |
| Region gateway theo policy | Quyết định tập trung và có log | Availability, versioning, policy bypass |
| Toàn bộ môi trường riêng mỗi vùng | Ranh giới rõ hơn | Chi phí, drift cấu hình, quản trị nhiều bản |
| Support toàn cầu qua portal | Vận hành tiện | Remote access, quyền theo case và transfer review |
| Support tối thiểu theo vùng | Giảm phạm vi truy cập | Đào tạo, phân ca và điều phối khi khẩn cấp |

**Privacy by Design** không có nghĩa luôn chọn phương án đắt nhất hoặc nhiều region nhất. Cần xác định phương án **đủ đáp ứng mục đích, điều kiện áp dụng và rủi ro của cá nhân**, có bằng chứng vận hành.

### 24.6. Kế hoạch remediation

| Action | Owner gợi ý | Tiêu chí kiểm chứng |
| --- | --- | --- |
| R-01 — Ghi nguồn policy home region | Product + Privacy + Platform | Mapping tenant/dataset có approval và version |
| R-02 — Sửa định tuyến GeoIP | API team | Test người học đi xa vẫn route đúng theo policy |
| R-03 — Chặn các đường cross-region chưa được duyệt | Security + SRE | Network, IAM, egress tests trên paths quan trọng |
| R-04 — Tách warehouse/analytics | Data platform | Không còn raw PII ở global scope ngoài flow được phê duyệt |
| R-05 — Giảm log và kiểm tra APM | Observability owner | Error/retry payload không chứa field cấm |
| R-06 — Thẩm định OCR và AI | Vendor + Privacy + Product | Data contract, endpoint, logging, subprocessor và test |
| R-07 — Cấu hình DR theo plan | Infrastructure + Legal/Privacy | Snapshot location, KMS/restore và DR drill đạt |
| R-08 — Support case/region access | Support + Security | Old-role, cross-region và cross-tenant negative tests |
| R-09 — Rights/lifecycle reconciliation | Privacy operations + Data owners | Case thử sửa/xóa có trạng thái đúng, không resurrect |
| R-10 — Bằng chứng và release gate | Governance + Approvers | Quyết định có scope, findings và residual risk |

### 24.7. Quyết định phát hành theo phạm vi

Nếu vẫn thấy **raw điểm học viên ở warehouse ngoài vùng đã thẩm định** hoặc **file nhạy cảm bị gửi tự động sang AI/OCR không có điều kiện và phạm vi phù hợp**, không nên tuyên bố tích hợp đó đã đáp ứng regional segregation.

Một quyết định có thể là:

- **NO-GO đối với các luồng mới nhận dữ liệu thật** khi điều kiện bắt buộc, mục đích hoặc kiểm soát hiện hành chưa đạt.
- **Cho phép phạm vi ít rủi ro đã được thẩm định** nếu không phụ thuộc luồng sai và có bằng chứng đủ.
- **REVIEW REQUIRED** cho DR, vendor và remote access còn unknown.
- Chỉ công bố **đúng phần đã kiểm chứng**, không nói “mọi dữ liệu chỉ nằm ở A/B” nếu vẫn có log/backup/đường hỗ trợ chưa xác minh.

Không nhất thiết dừng toàn bộ LMS khi một finding chỉ thuộc analytics, nhưng không được tiếp tục luồng có rủi ro chỉ vì tiến độ sản phẩm.

### 24.8. Tình huống mở rộng: người học chuyển trường

Người học L đang ở Trường A, sau đó chuyển sang Trường B. Hệ thống muốn tự copy toàn bộ lịch sử học để cá nhân không mất tiến độ.

Cần:

1. Xác định dữ liệu nào thực sự cần cho quan hệ mới.
2. Đánh giá quyền quyết định/chia sẻ giữa hai tổ chức và điều kiện áp dụng.
3. Giới hạn trường, khóa học, kết quả và file theo mục đích.
4. Quyết định cách xử lý điểm và hồ sơ cũ thuộc nghĩa vụ lưu hợp lệ tại A.
5. Thực hiện transfer B theo luồng được thẩm định, không dùng email trùng nhau như quyền truy cập.
6. Đối soát dữ liệu ở A/B và những bản dẫn xuất/vendor liên quan.
7. Không mặc định đã xóa toàn bộ dữ liệu ở A sau khi copy.

Điểm cần học: **thay đổi tenant hoặc quan hệ không tự đồng nghĩa mọi dữ liệu cá nhân phải/chỉ được chuyển sang vùng mới**.

## 25. Đo lường, audit và bằng chứng về ranh giới vùng

### 25.1. KRI, KCI và KPI

| Loại chỉ số | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Rủi ro dữ liệu vượt vùng hoặc vượt quyền có dấu hiệu gia tăng không? | Số flow PII tới endpoint chưa được duyệt |
| **KCI — Key Control Indicator** | Những biện pháp region policy đã được triển khai và kiểm tra đến đâu? | Tỷ lệ luồng trọng yếu có negative test cross-region |
| **KPI — Key Performance Indicator** | Quy trình vận hành/đánh giá hiệu quả thế nào? | Thời gian từ change request tới quyết định có thẩm quyền |

### 25.2. Scorecard tham khảo

| Chỉ số | Loại | Định nghĩa và nguồn | Giới hạn |
| --- | --- | --- | --- |
| **Unapproved cross-region flows** | KRI | Số luồng data class có dữ liệu cá nhân đến nơi chưa thẩm định trong quan sát egress | Phụ thuộc độ bao phủ network/client monitoring |
| **Unknown storage locations** | KRI | Dataset, bản sao hoặc backup chưa xác nhận nơi lưu | Inventory có thể bỏ sót hệ thống ngoài danh mục |
| **Unreviewed vendor locations** | KRI | Vendor/subprocessor hoặc remote-access path thiếu đánh giá còn hiệu lực | Kết quả cung cấp từ vendor cần kiểm chứng theo phương pháp phù hợp |
| **Raw PII in global logs** | KRI | Số finding raw payload/ID ngoài scope ở monitoring | DLP/sampling có false negatives |
| **Cross-region replay incidents** | KRI | Event cũ gây xử lý/chuyển ngoài trạng thái policy | Phát hiện phụ thuộc event versioning |
| **Pending location exceptions** | KRI | Luồng còn unknown hoặc exception quá tiêu chí nội bộ | Không tự chứng minh vi phạm luật |
| **Region-bound data inventory coverage** | KCI | Dataset/bản sao trọng yếu có mapping region được kiểm chứng / tổng trọng yếu thuộc scope | Mẫu số phải bao gồm derivatives, logs và vendor |
| **Policy enforcement coverage** | KCI | Đường API/job/egress quan trọng dùng control được duyệt / tổng đường thuộc scope | Tránh đếm cấu hình thay vì hành vi |
| **Cross-region negative test coverage** | KCI | Đường dữ liệu trọng yếu có test sai vùng/tenant/purpose / tổng đường trọng yếu | Sandbox không tự chứng minh production giống |
| **DR compliance test coverage** | KCI | DR plans thuộc scope có diễn tập region/rights/restore phù hợp / tổng plans | Kết quả chỉ giá trị trong build/config/method đã thử |
| **Vendor evidence freshness** | KCI | Bên nhận cần review đã có xác nhận/bằng chứng trong kỳ / tổng bên nhận thuộc scope | Văn bản không thay hoàn toàn test runtime |
| **Region policy drift detection** | KCI | Tài nguyên có config/state reconciler / tổng tài nguyên yêu cầu | Không đo được thiết bị/file ngoài inventory |
| **Region change review lead time** | KPI | Thời gian từ đề xuất tới quyết định | Nhanh không đồng nghĩa hợp pháp hoặc chính xác |
| **False-blocked authorized flows** | KPI/KCI | Số nghiệp vụ được phép bị chặn nhầm do routing/policy | Phải cân bằng hiệu lực và khả năng phục vụ |
| **Time to reconcile mismatched resources** | KPI | Khoảng thời gian từ phát hiện lệch tới bằng chứng khắc phục | Phụ thuộc severity và scope; không thay thời hạn luật |

### 25.3. Tránh con số phần trăm đánh lừa

Một báo cáo nói “99% dữ liệu ở đúng vùng” có thể vô nghĩa nếu:

- Chỉ đếm database tables mà bỏ file, log, index, queue, snapshots.
- Một bản dữ liệu nhạy cảm lớn có trọng số như một metric vô danh.
- Kiểm tra cloud resource config mà không kiểm tra remote access hoặc vendor.
- Không ghi dòng “Unknown” vào mẫu số.
- Không xét bản đã xuất khi nhân viên hỗ trợ tải về.
- Test mới chạy trên staging, không có thay đổi SDK trong production.

Mỗi chỉ số cần **định nghĩa tổng thể, cách lấy mẫu, chu kỳ, chính sách/version, nguồn bằng chứng, owner, ngưỡng và hành động**. Không có tỷ lệ mặc định bảo đảm tuân thủ tất cả nghĩa vụ.

### 25.4. Bằng chứng tối thiểu của một flow

Một bản ghi kiểm chứng có thể gồm:

~~~~json
{
  "flow_ref": "regional-flow-demo-009",
  "tenant_ref": "tenant-demo-a",
  "data_category": "learning_grade",
  "purpose_id": "serve_authorized_grade_status",
  "source_region": "region-a",
  "destination_ref": "approved-api-region-a",
  "policy_version": "draft-v1",
  "test_environment": "synthetic-staging",
  "test_id": "REG-05",
  "result": "allowed_in_expected_scope",
  "observed_path_evidence_ref": "trace-demo-safe-01",
  "unknown_downstream_refs": [],
  "verified_at": "2026-11-30T10:00:00+07:00"
}
~~~~

Đây là **bằng chứng mẫu**, không phải kết quả kiểm thử hệ thống thật. Một trường unknown_downstream_refs rỗng chỉ có ý nghĩa khi inventory và cách quan sát được mô tả đủ rõ, không tự bảo đảm không còn đường dữ liệu khác.

### 25.5. Audit về chính người vận hành

Kiểm tra nhân viên ở đâu truy cập hồ sơ có thể làm phát sinh dữ liệu về **nhân viên, thiết bị và người học**. Cần:

- Mục đích kiểm soát quyền/rủi ro rõ ràng.
- Giới hạn dữ liệu địa điểm, IP và hành động tới mức cần thiết.
- Kiểm soát ai được xem audit và trong bao lâu.
- Thông báo và điều kiện giám sát theo quy định áp dụng.
- Không ghi toàn bộ nội dung hồ sơ vào log để chứng minh một hành động đọc.
- Phân biệt **một kết nối network** với kết luận pháp lý về nơi xử lý.

### 25.6. Evidence scope và release gate

Mỗi quyết định cần nói:

> “Các flows F1–F4, data categories C1–C3 trong hai tenant kiểm thử đã được xác minh qua endpoint/API/backup ở phiên bản cấu hình X. Client SDK trong môi trường production và vendor support access chưa có đủ bằng chứng; do đó phần này giữ trạng thái REVIEW REQUIRED.”

Cách nói đó hữu ích hơn “regional segregation đạt 100%” khi vẫn còn vùng không quan sát.

## 26. Những hiểu lầm cần tránh

**“DB chọn đúng cloud region nghĩa là không có chuyển dữ liệu khác vùng.”**  
Không. Có thể còn compute, logs, queue, backup, SDK, CDN, vendor, export và remote access.

**“Người học ở nước nào thì lưu dữ liệu tại nước đó theo GeoIP.”**  
GeoIP không phải nguồn thẩm quyền để quyết định phạm vi pháp lý, mục đích hoặc home region của tenant.

**“Tenant isolation và regional segregation là một.”**  
Không. Tenant isolation ngăn trộn khách hàng; regional segregation quản trị nơi xử lý/nhận. Cả hai cần phối hợp với purpose và authorization.

**“Data residency bằng data sovereignty.”**  
Không. Nơi lưu không tự giải quyết luật áp dụng, bên có quyền truy cập và hoạt động xử lý.

**“Cloud region là một quốc gia nên tất cả xử lý ở đó.”**  
Không tự đúng. Phải kiểm tra hoạt động vendor, control plane, support, log và bản sao theo thực tế.

**“Dữ liệu mã hóa chuyển ra ngoài thì không còn là dữ liệu cá nhân.”**  
Không tự đúng. Khả năng liên kết, giải mã, metadata và các điều kiện áp dụng vẫn quan trọng.

**“Đặt KMS key ở A bảo đảm plaintext không tới B.”**  
Không. Worker ở B có thể được phép giải mã hoặc nhận plaintext qua API nếu thiết kế cho phép.

**“Data plane đã tách, control plane không cần xét.”**  
Không. IAM, log, URL và metadata trong control plane có thể liên quan cá nhân hoặc cho phép truy cập ngoài scope.

**“Tất cả báo cáo tổng hợp luôn có thể chuyển đi.”**  
Không. Nhóm nhỏ, filter hiếm và khả năng join dữ liệu có thể giúp nhận diện lại.

**“Retry dùng event cũ vẫn hợp lệ vì event được tạo trước khi policy đổi.”**  
Không tự đúng. Phải kiểm tra trạng thái tại thời điểm truyền và những điều kiện/ngoại lệ liên quan.

**“DR là tình huống khẩn cấp nên tự động được chuyển dữ liệu tới bất cứ đâu.”**  
Không. Cần phương án được thẩm định, điều kiện và người có thẩm quyền; không tự miễn nghĩa vụ bắt buộc.

**“Bản backup không được dùng hằng ngày thì không cần vào inventory.”**  
Không. Nó vẫn là bản dữ liệu và có rủi ro khi restore hoặc cấp quyền.

**“CDN chỉ cache nội dung công khai.”**  
Phụ thuộc cấu hình và route; có thể cache avatar, token trong URL hoặc nội dung cá nhân.

**“Không có download đồng nghĩa không có truy cập xuyên vùng.”**  
Không kết luận như vậy. Remote viewing, API response và support access cần mô tả rồi thẩm định.

**“Chỉ cần network allowlist đích là đủ.”**  
Không. Đích đúng vẫn có thể nhận field, tenant hoặc mục đích sai.

**“Có hợp đồng với vendor là mọi nhân viên và subprocessor đã ở đúng vùng.”**  
Không. Cần đối chiếu điều khoản, cấu hình, nhân sự có quyền và bằng chứng.

**“Một người có dữ liệu luôn thuộc một region duy nhất.”**  
Không. Họ có thể tham gia nhiều tenant hoặc có dữ liệu thuộc mục đích và nghĩa vụ khác nhau.

**“Người học chuyển trường thì chuyển toàn bộ hồ sơ sang region trường mới.”**  
Không tự đúng. Cần đánh giá quyền chia sẻ và dữ liệu nào thực sự cần.

**“Policy YAML thể hiện đúng thì hệ thống đã tách.”**  
Không. Policy cần được thực thi tại resource/egress và kiểm chứng runtime.

**“Kết quả từ vendor ghi compliant đủ chứng minh.”**  
Không. Phải biết **phạm vi, thời điểm, phương pháp, giới hạn và thực tế luồng dữ liệu**.

**“Chuyển dữ liệu xuyên biên giới luôn bị cấm.”**  
Không thể khẳng định chung. Phải đánh giá luật, vai trò, mục đích, địa điểm, điều kiện và biện pháp áp dụng.

**“Mọi thay đổi region đều cần ngừng toàn bộ sản phẩm.”**  
Không tự đúng. Cần phân tích phạm vi finding và quyền quyết định, đồng thời không tiếp tục luồng sai chỉ vì mục tiêu uptime.

**“Khi primary DB xóa dữ liệu thì mọi region đã xóa.”**  
Không. Cache, index, backup, analytics, vendor và retry có thể còn bản dẫn xuất.

**“Không thấy egress traffic là không có egress.”**  
Không nếu monitor chưa bao phủ client SDK, đường lỗi, export hoặc dịch vụ khác.

## 27. Bài tập thực hành: đề xuất thiết kế phân vùng cho LMS

Giả sử một nhóm phát triển được giao thiết kế hệ thống LMS cho hai trường có policy vùng khác nhau. Đội hiện có:

1. Primary DB tách ở Region-A và Region-B.
2. API gateway tự chọn backend theo GeoIP.
3. Một global Redis cache dùng chung khóa account ID.
4. Message queue và DLQ chung tại Region-C.
5. Hệ thống monitoring nhận full request/response body ở Region-C khi API lỗi.
6. Một warehouse toàn cầu chứa raw grades và device IDs.
7. Object storage A/B nhưng CDN được bật global cache cho file user.
8. OCR và AI vendor có endpoint chung, chưa rõ support/subprocessor locations.
9. DR replicate định kỳ mọi snapshot sang Region-D.
10. Nhân viên Support quốc tế có thể tải CSV theo lớp.
11. Một trường muốn chuyển dữ liệu sang vùng khác trong thời gian triển khai.
12. Khi yêu cầu xóa, hệ thống chỉ cập nhật bảng primary, không cập nhật queue/index/vendor.
13. Cơ chế region policy là một JSON từ client gửi lên API.
14. Event từ queue có thể replay sau khi policy thay đổi.
15. Nhóm muốn công bố: “100% dữ liệu cá nhân được giữ tại khu vực đã chọn.”

### Nhiệm vụ

1. **Phân biệt** data residency, data localization, data sovereignty, regional segregation và cross-border transfer; cho một ví dụ mỗi khái niệm trong LMS.
2. Lập **data map** tối thiểu cho profile, grades, uploads, logs, queue, cache, analytics, backups, AI, support và keys.
3. Đề xuất một **trusted home-region registry**. Mô tả vì sao GeoIP/client parameter không đủ.
4. Thiết kế rule cho **API read/modify/export**, có kiểm tra actor, tenant, subject, purpose và region.
5. Đề xuất cách tách **control plane tối thiểu** và **regional data planes**, nêu những metadata vẫn có thể là dữ liệu cá nhân.
6. Với Redis và queue chung, xây phương án **giới hạn bản sao, nơi xử lý, key, retry và DLQ**, không chỉ dùng TTL.
7. Thiết kế **DR plan** có tính đến RTO/RPO, nơi snapshot, KMS, failover, điều kiện ngoại lệ, restore và rights reconciliation; không gán một thời hạn pháp lý chung.
8. Với warehouse, so sánh **raw global mart** và **regional marts + scoped aggregates**, kể cả rủi ro nhóm nhỏ.
9. Liệt kê ít nhất **sáu cách** dữ liệu có thể ra ngoài vùng dù primary DB ở A.
10. Thiết kế negative tests cho **client region override, cross-tenant access, old event replay, raw logs, CDN cache, AI vendor và old JWT**.
11. Thiết kế positive tests cho **truy cập người học hợp lệ, quyền giáo viên đúng lớp, quyền support đúng case và báo cáo tổng hợp đã được duyệt**.
12. Viết workflow **migration** A→B trong một change window, gồm dual-write, cutover, source-of-truth, dữ liệu dẫn xuất và các bản vùng cũ.
13. Viết workflow **DSAR xóa/sửa** trong nhiều regional systems và vendor, phân biệt ACK và VERIFIED.
14. Xác định ít nhất **ba risk statements** từ góc nhìn học viên, nêu nguyên nhân và hậu quả cụ thể.
15. Đề xuất **ba KRI và ba KCI**, ghi rõ mẫu số, nguồn, giới hạn và chủ sở hữu.
16. Đánh giá tuyên bố “100%” và soạn một **decision record** trung thực với phạm vi đã kiểm, unknown, finding, điều kiện GO/NO-GO và owner.

<details>
<summary>Gợi ý đối chiếu</summary>

- Dữ liệu có thể ra ngoài region qua APM raw logs, Redis/global queue, warehouse, SDK/CDN, OCR/AI, DR copy, support CSV và KMS-dependent plaintext processing.
- Region policy phải đến từ **nguồn có thẩm quyền** và được thực thi ở API/job/egress; không tin client region hoặc GeoIP là phép cho chuyển dữ liệu.
- Chọn data mart theo vùng khi phù hợp và chỉ chuyển những aggregate được thẩm định; phải xem nhóm nhỏ và nguy cơ join.
- DR phải có nơi lưu/restore, owner, quyền, KMS, test và quy tắc theo từng loại dữ liệu; không tự fallback sang vùng khác để tăng uptime.
- Negative test chỉ có giá trị khi có fixture, baseline quyền và dữ liệu thực sự tồn tại trước thử; kiểm tra đường network/compute/log/output theo scope.
- Migration cần xử lý cả dual-write, queue cũ, cache, search, vendor và backup; không đồng nhất thay home_region với xóa mọi bản cũ.
- DSAR có thể điều phối bằng tham chiếu tối thiểu; kết quả từ mỗi hệ thống phải được đối soát, không báo “đã xong” khi vendor mới ACK.
- Nên nêu **điều chưa biết và giới hạn quan sát** thay cho tuyên bố bảo đảm 100%; scope phải gồm vendor/subprocessor và nhân sự truy cập từ xa khi liên quan.
- Phân loại luật áp dụng cần người có thẩm quyền; không có quy tắc chung rằng mọi transfer ra nước ngoài đều trái phép.

</details>

## 28. Checklist triển khai phân tách dữ liệu theo khu vực

### A. Yêu cầu, pháp lý và trách nhiệm

- [ ] Ranh giới vùng được xác định theo luật, hợp đồng và chính sách **có hiệu lực thực tế**, không theo tên region suy đoán.
- [ ] Đã phân biệt lưu, xử lý, truy cập từ xa, sao chép, chuyển và onward processing.
- [ ] Mục đích, nhóm subject, dữ liệu, địa điểm và bên nhận thuộc phạm vi rõ ràng.
- [ ] Có nguồn có thẩm quyền và owner duy trì region policies.
- [ ] Những ngoại lệ được thẩm định về mục đích, dữ liệu, điều kiện, người duyệt và vòng đời.
- [ ] Trường hợp cần đánh giá tác động/thẩm định chuyển dữ liệu đã được chuyển đúng tuyến.

### B. Bản đồ dữ liệu và kiến trúc

- [ ] Inventory bao phủ primary DB, replicas, object versions, cache, queue, DLQ và staging.
- [ ] Đã lập nơi xử lý và nơi lưu cho warehouse, BI, search, vector/AI, OCR và các dữ liệu dẫn xuất.
- [ ] Đã xác định nơi log, metrics, traces, crash dumps, audit và support ticket được giữ/nhận.
- [ ] Backup/DR và restore locations được kiểm tra theo plan, không chỉ region primary.
- [ ] Client SDK, CDN/edge, signed URLs và network metadata được xét khi liên quan.
- [ ] Vendor, subprocessor, remote support và cloud control plane nằm trong mapping thích hợp.
- [ ] Dữ liệu chia sẻ nhiều subject/tenant được xử lý theo policy riêng, không tự đặt cùng một home region.

### C. Kiểm soát quyền và định tuyến

- [ ] Không lấy GeoIP hay client-supplied region làm thẩm quyền xử lý dữ liệu.
- [ ] Trusted resolver chọn region theo tenant/dataset/purpose và policy version.
- [ ] Resource APIs kiểm tra actor, tenant, resource, action và purpose ở server.
- [ ] IAM, service credentials, export, storage, query/BI và quyền support đúng scope vùng.
- [ ] Cross-region egress chỉ qua luồng và endpoint được thẩm định, có data contract.
- [ ] KMS, quyền giải mã, key copies và plaintext processing được xem như một phần scope.
- [ ] Unknown policy/connector failure không dẫn đến fallback tự động trái scope.

### D. Bất đồng bộ, DR và migration

- [ ] Queue, retry, event replay và DLQ đánh giá lại policy/state khi cần trước khi gửi.
- [ ] Job cũ không tiếp tục ghi hoặc gửi tới vùng ngoài scope sau cutover.
- [ ] DR/HA có bản đồ snapshot, replica, RTO/RPO, nơi restore và phương án xử lý lỗi.
- [ ] Khôi phục không làm dữ liệu bị sửa/xóa/hạn chế sống lại ngoài trạng thái hợp lệ.
- [ ] Home-region migration có owner, approval, data scope, cutover, reconciliation và kế hoạch xử lý bản cũ.
- [ ] Dual-write chỉ có điều kiện và giới hạn được thẩm định, không kéo dài vô hạn.

### E. Vendor và quyền của cá nhân

- [ ] DPA/chỉ dẫn hoặc thỏa thuận phù hợp phản ánh vai trò, dữ liệu, nơi xử lý, mục đích và bên nhận.
- [ ] Subprocessor và nhân sự vendor có khả năng truy cập được review theo scope.
- [ ] Các luồng OCR, AI, email, analytics, support và observability có field/schema tối thiểu.
- [ ] Rights workflow tìm và đối soát bản nguồn, dẫn xuất, vendor và các hệ thống liên quan.
- [ ] Không báo completed khi các tác vụ còn ở acknowledged/pending.
- [ ] Notice và thông tin cho chủ thể dữ liệu không mâu thuẫn với xử lý thực tế.

### F. Test, giám sát và bằng chứng

- [ ] Fixture có dữ liệu giả có thể phát hiện được tại nguồn.
- [ ] Có positive tests cho luồng đúng scope và negative tests cho sai vùng/tenant/purpose.
- [ ] Có failure tests cho resolver, cache, token, log, event, backup, failover và vendor timeout.
- [ ] Bằng chứng quan sát runtime gồm nơi xử lý/lưu và payload trong phạm vi được phép kiểm tra.
- [ ] Có kiểm tra từ network client-side và các đường bypass backend gateway.
- [ ] Audit/monitoring tránh tạo bản PII đầy đủ ở vùng tập trung không có căn cứ.
- [ ] KRI/KCI/KPI có mẫu số, nguồn, owner, threshold và giới hạn rõ.
- [ ] Finding/exception có rủi ro tới cá nhân, CAPA và bằng chứng retest.
- [ ] Quyết định phát hành nêu rõ **đã kiểm gì, chưa kiểm gì, còn rủi ro gì**, ai phê duyệt và trigger review lại.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Data residency** | Nơi dữ liệu được lưu/đặt theo yêu cầu và thiết kế |
| **Data localization** | Những điều kiện lưu/xử lý tại địa điểm cụ thể khi khung áp dụng yêu cầu |
| **Data sovereignty** | Thẩm quyền pháp lý/kiểm soát liên quan tới dữ liệu theo bối cảnh |
| **Regional segregation** | Thiết kế phân tách lưu, xử lý, quyền và luồng dữ liệu giữa các vùng |
| **Cross-border transfer** | Sự kiện chuyển/cấp quyền tiếp cận dữ liệu qua biên giới theo luật áp dụng |
| **Home region** | Vùng xử lý mặc định theo policy của tenant, subject hoặc dataset |
| **Tenant isolation** | Ranh giới dữ liệu và quyền giữa tổ chức/khách hàng |
| **Data plane** | Thành phần trực tiếp lưu, xử lý hoặc truyền dữ liệu nghiệp vụ |
| **Control plane** | Thành phần quản trị identity, policy, cấu hình, triển khai hoặc giám sát |
| **Policy resolver** | Dịch vụ tra nguồn có thẩm quyền để chọn policy/region hiện hành |
| **Region-aware routing** | Định tuyến theo ranh giới dữ liệu đã thẩm định, không chỉ theo khoảng cách |
| **Data classification** | Phân nhóm dữ liệu theo loại, độ nhạy, chủ thể, mục đích và vùng |
| **Data lineage** | Bản đồ nguồn, biến đổi, bản sao và bên nhận của dữ liệu |
| **Purpose limitation** | Chỉ xử lý cho mục đích và điều kiện đã xác định |
| **Data minimization** | Chỉ nhận, dùng, truyền và giữ dữ liệu cần thiết/phù hợp |
| **ABAC/RBAC** | Quyền theo thuộc tính/ngữ cảnh và vai trò |
| **Egress policy** | Điều kiện cho phép/chặn dữ liệu ra một đích |
| **Data contract** | Đặc tả field, scope, source, destination và điều kiện kỹ thuật |
| **KMS** | Dịch vụ quản lý khóa; cần xem nơi dùng khóa và plaintext |
| **BYOK/HYOK** | Mô hình quản lý khóa liên quan khách hàng, không tự bảo đảm nơi xử lý |
| **Replica/CDC** | Bản sao/bắt sự kiện thay đổi dữ liệu có thể tạo dòng đi sang vùng khác |
| **Queue/DLQ** | Hàng đợi và hàng xử lý lỗi, có thể giữ/tái phát payload |
| **HA/DR** | Sẵn sàng cao/khôi phục thảm họa; cần thiết kế theo scope địa lý |
| **RPO/RTO** | Mục tiêu điểm phục hồi/mục tiêu thời gian phục hồi |
| **Failover** | Chuyển hệ thống vận hành sang tài nguyên dự phòng |
| **Dual-write** | Ghi đồng thời nhiều nơi trong migration hoặc kiến trúc |
| **CDN/edge PoP** | Tầng cache/xử lý ở điểm hiện diện mạng, có thể chứa dữ liệu/metadata |
| **Subprocessor** | Bên xử lý tiếp trong chuỗi nhà cung cấp theo điều kiện áp dụng |
| **Remote access** | Người/đơn vị truy cập dữ liệu từ xa, cần đánh giá quyền và vị trí |
| **DSAR** | Yêu cầu thực hiện quyền của chủ thể dữ liệu theo luật áp dụng |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại qua backup, cache, queue hoặc retry |
| **PIA/DPIA** | Các phương pháp đánh giá tác động quyền riêng tư/dữ liệu khi phù hợp |
| **KRI/KCI/KPI** | Chỉ số rủi ro/hiệu lực kiểm soát/hiệu quả vận hành |
| **Evidence scope** | Giới hạn sự việc mà bằng chứng thực sự chứng minh |
| **Residual risk** | Rủi ro còn lại sau biện pháp đã kiểm chứng |

**Ghi nhớ:** **phân tách dữ liệu theo khu vực không phải chỉ là chọn region cho database**. Cần xác định đúng **phạm vi được thẩm định**, phân loại dữ liệu và bản dẫn xuất, kiểm soát **nơi lưu, nơi xử lý và ai có thể truy cập**, thực thi policy ở resource/egress, quản trị **backup–DR–queue–analytics–vendor–remote access**, kiểm chứng dưới tình huống lỗi và đối soát vòng đời/quyền của cá nhân.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư, trách nhiệm và các hoạt động xử lý dữ liệu.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — tham khảo các nhóm kiểm soát access, system communications, contingency planning và privacy.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — tham khảo kế hoạch dự phòng và kiểm chứng khôi phục, cần đối chiếu phiên bản khi sử dụng.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm soát quyền đối tượng, hành động, ngữ cảnh và least privilege.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — kiểm soát dữ liệu trong log và bằng chứng.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — rủi ro API, object authorization và kiểm soát truy cập.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — nguồn khung EU, trong đó có Chương V về các điều kiện chuyển dữ liệu cá nhân tới nước thứ ba/tổ chức quốc tế khi áp dụng.
- [European Data Protection Board — International Transfers](https://www.edpb.europa.eu/sme-data-protection-guide/international-data-transfers_en) — tài liệu hướng dẫn định hướng về chuyển dữ liệu theo bối cảnh GDPR.

> **Lưu ý áp dụng:** Đây là tài liệu đào tạo kiến trúc và quản trị quyền riêng tư, **không phải tư vấn pháp lý, quyết định phê duyệt chuyển dữ liệu hoặc kết luận kiểm toán**. Định nghĩa transfer, điều kiện lưu/chuyển/cấp quyền, đánh giá tác động, cơ chế bảo đảm, thời hạn, ngoại lệ và nghĩa vụ với bên nhận cần được xác định theo luật, hợp đồng, vai trò, loại dữ liệu và hoạt động cụ thể tại thời điểm áp dụng. Không sử dụng một nhãn cloud region, một YAML policy hoặc một test PASS trong sandbox để khẳng định mọi bản sao, subprocessor, đường truy cập và hoạt động xử lý đã tuân thủ đầy đủ.
