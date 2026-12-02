# Theo dõi bản sao ở ngoài phạm vi

## 1. Vấn đề: dữ liệu không chỉ tồn tại ở nơi hệ thống chính đang chạy

Một nền tảng học trực tuyến được triển khai tại vùng cloud mà tổ chức đã phê duyệt. Database chính chứa tài khoản và tiến độ học của người học. Nhóm vận hành tin rằng dữ liệu được xử lý trong vùng đã chọn. Tuy nhiên, khi kiểm tra sâu, nhóm phát hiện:

- Bản **snapshot** phục vụ khôi phục thảm họa được sao sang một vùng khác.
- Công cụ theo dõi lỗi chuyển **request body chứa email** tới một nhà cung cấp có hệ thống lưu trữ riêng.
- Một nhân viên đã tải **CSV học viên** về thiết bị phục vụ hỗ trợ.
- Bộ phận phân tích đồng bộ **raw events** sang một data warehouse ngoài kiến trúc chính.
- Một processor dùng subprocessor mới cho **backup** mà luồng thay đổi chưa qua đánh giá.
- Ứng dụng AI gửi một phần lịch sử trò chuyện tới model API và lưu thêm **prompt logs**.

Không phải mọi hoạt động nêu trên mặc nhiên vi phạm luật hay hợp đồng. Nhưng chúng làm xuất hiện câu hỏi cốt lõi: **Những bản sao nào của dữ liệu cá nhân đang tồn tại, ai quản lý, chúng ở đâu, vì mục đích gì, trong bao lâu, và có nằm trong phạm vi xử lý đã được đánh giá/phê duyệt hay không?**

**Theo dõi bản sao ở ngoài phạm vi** là năng lực phát hiện, phân loại, truy vết, đánh giá và xử lý **những bản thể dữ liệu cá nhân phát sinh hoặc tồn tại ngoài ranh giới đã được xác định** về vị trí, tổ chức nhận, mục đích, loại dữ liệu, chủ thể, quyền truy cập, thời gian lưu hay điều kiện pháp lý. Trong bối cảnh **chuyển dữ liệu xuyên biên giới**, ranh giới địa lý và khả năng truy cập từ nước ngoài là trọng tâm; tuy nhiên việc theo dõi phải bao phủ cả **đường sao chép, bên nhận, dữ liệu dẫn xuất và vòng đời sau khi chuyển**.

Bài thuộc chương **Chuyển dữ liệu xuyên biên giới** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với mục tiêu bảo vệ quyền riêng tư xuyên vòng đời dữ liệu: mục đích, giảm thu thập, minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ/xóa, quyền chủ thể và đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Định nghĩa **phạm vi được duyệt** như một tập điều kiện, không chỉ một vùng cloud.
2. Phân biệt **bản sao vật lý, bản sao logic, cache, bản trích xuất, log, snapshot, dữ liệu suy diễn và truy cập từ xa**.
3. Xác định luồng nào có thể liên quan chuyển dữ liệu quốc tế và vì sao không nên chỉ suy luận theo địa chỉ IP.
4. Thiết kế **data copy inventory** với owner, lineage, location, recipient, mục đích, loại dữ liệu và retention.
5. Phát hiện **copies ngoài phạm vi** bằng telemetry, cloud inventory, database replication, object metadata, network, vendor evidence và kiểm thử.
6. Đối chiếu **approved → expected → observed** để phát hiện drift.
7. Xây cơ chế **preventive gates, continuous monitoring, alert triage và exception management**.
8. Phối hợp **return/delete, DSAR, incident response, backup restore, vendor offboarding và kiểm chứng xóa**.
9. Đánh giá tác động và biện pháp pháp lý/kỹ thuật trước khi tiếp tục sử dụng một bản sao.
10. Chỉ ra giới hạn của các bằng chứng, tránh khẳng định “không có bản sao” khi thực tế chỉ quan sát được một phần.

> **Lưu ý pháp lý:** Tình trạng “nằm ngoài phạm vi nội bộ được duyệt” và “chuyển quốc tế thuộc một nghĩa vụ pháp lý cụ thể” là hai kết luận khác nhau. Quy tắc GDPR, pháp luật Việt Nam và luật các nước có phạm vi, thuật ngữ, ngoại lệ và nghĩa vụ khác nhau. Khi triển khai, cần kiểm tra **quy định hiện hành và quan hệ giữa các bên**; bài không tự đặt một thời hạn, quốc gia cấm hoặc cơ chế chuyển áp dụng chung cho mọi trường hợp.

## 2. Trước hết phải xác định “phạm vi” là gì

Một thiết kế nói “dữ liệu chỉ ở khu vực A” là chưa đủ. Hệ thống có thể lưu dữ liệu trong A nhưng cho nhân viên ở B truy cập; hoặc lưu bản sao mã hóa ở B nhưng khóa ở A; hoặc gửi dữ liệu đến controller độc lập ở C. Mỗi trường hợp có đặc điểm khác nhau.

### 2.1. Các chiều của phạm vi được phép

| Chiều | Câu hỏi cần xác định | Ví dụ |
| --- | --- | --- |
| **Purpose** | Dùng dữ liệu để làm gì? | Lưu tiến độ, gửi thông báo, chống gian lận |
| **Data fields** | Thuộc tính nào được xử lý/chia sẻ? | Mã bài, checkpoint, email; không health_note |
| **Subject scope** | Dữ liệu của những ai? | Chỉ học viên thuộc trường X |
| **Recipient/entity** | Pháp nhân, service và processor nào được nhận? | Email processor đã được đánh giá |
| **Location** | Nơi lưu, sao lưu, xử lý, truy cập/support? | Vùng cloud được xác định và địa điểm khác được đánh giá |
| **Action** | Read, store, replicate, analyze, export, train, share? | Chỉ gửi thông báo, không dùng cho marketing |
| **Retention** | Dữ liệu được giữ bao lâu, ở đâu? | Theo policy của dataset và bản sao |
| **Transfer conditions** | Điều kiện nào phải có khi luồng thuộc phạm vi luật? | Kết luận pháp lý và safeguards phù hợp |
| **Access** | Ai được đọc, có thể giải mã hoặc tải xuống? | Tài khoản dịch vụ giới hạn và JIT support |
| **Lifecycle** | Xóa, thu hồi, backup/restore và quyền chủ thể? | Có adapter hỗ trợ tìm và xử lý bản sao |

Một bản sao có thể **đúng vùng địa lý nhưng sai mục đích**; hoặc **đúng mục đích nhưng đến bên nhận chưa được duyệt**. Do đó, “ngoài phạm vi” cần được xác định bằng **điều kiện cụ thể bị vi phạm**, không gộp thành một cờ yes/no không giải thích.

### 2.2. Ranh giới pháp lý không đồng nhất ranh giới hạ tầng

Công ty có thể chọn một vùng cloud vì hiệu năng nhưng luật không bắt buộc mọi dữ liệu phải ở vùng đó. Ngược lại, một luồng đáp ứng cloud region nội bộ chưa chắc đã đáp ứng **nghĩa vụ chuyển dữ liệu, hợp đồng hoặc minh bạch**. Luôn có hai lớp đánh giá:

1. **Policy/contract scope**: Điều tổ chức hoặc khách hàng đã chấp thuận.
2. **Legal scope**: Điều luật hiện hành yêu cầu cho hoạt động và bên liên quan.

Cần ghi cả hai thay vì xem một location tag là quyết định cuối cùng.

## 3. “Bản sao” nên được hiểu rộng tới đâu?

Một dữ liệu có thể có nhiều dạng hiện diện:

- **Replica:** bản sao đồng bộ để tăng tính sẵn sàng.
- **Backup:** bản sao định kỳ để khôi phục.
- **Snapshot:** trạng thái hệ thống hoặc volume tại một thời điểm.
- **Cache:** nội dung tạm tại ứng dụng, CDN, browser hoặc database.
- **Log/trace:** một phần hoặc toàn bộ request, field, ID, nội dung lỗi.
- **Queue/dead-letter:** bản thông điệp chưa xử lý hoặc phải thử lại.
- **Export/download:** CSV, XLSX, PDF, JSON, database dump.
- **Analytics extract:** bản dữ liệu dùng BI, report, warehouse.
- **Search index:** tài liệu, snippet, embedding hoặc metadata chỉ mục.
- **Model/AI data:** prompt, output, features, conversation records, evaluation data.
- **Third-party copy:** dữ liệu nhận và lưu bởi processor/subprocessor/controller khác.
- **Local copy:** file trên máy nhân viên, thiết bị mobile hoặc trình duyệt.
- **Derived copy:** thông tin được tính từ dữ liệu nguồn nhưng vẫn có thể liên quan cá nhân.
- **Memory-resident copy:** dữ liệu trong bộ nhớ tạm khi đang xử lý, cần đánh giá đường truy cập/ghi dump khi rủi ro phù hợp.

### 3.1. Không phải mọi byte trùng nhau đều là bản sao có ý nghĩa quản trị ngang nhau

Một database replication lag vài giây khác với một export đầy đủ nằm trên máy cá nhân sáu tháng. Mô hình inventory nên tập trung vào **bản thể dữ liệu có khả năng tồn tại, truy cập, chuyển tiếp hoặc phục hồi**, và những đường xử lý tạm có tác động đáng kể, thay vì cố đếm mọi lần CPU tạo byte trong RAM.

### 3.2. “Copy” có thể tồn tại mà không trùng nội dung nguyên bản

Nếu email biến thành **hash ổn định**, lịch học được đổi thành **segment**, hoặc chat thành **embedding**, hệ thống có thể vẫn giữ dữ liệu cá nhân hoặc dữ liệu suy diễn. Không loại khỏi inventory chỉ vì kiểm tra byte-by-byte không trùng bản gốc.

### 3.3. Luồng truy cập mà không tạo bản lưu lâu dài vẫn cần đánh giá

Một nhân viên subprocessor ở quốc gia khác truy cập màn hình chứa dữ liệu nhưng không tải file. Đây có thể là hoạt động **truy cập/xử lý từ xa** quan trọng đối với security, hợp đồng và phân tích chuyển dữ liệu. **Không nên gọi đây là “bản sao lưu ở nước ngoài” khi chưa có bằng chứng lưu**, cũng không bỏ qua vì không thấy database ngoài vùng.

## 4. Ba tập để đối chiếu: Approved, Expected và Observed

| Tập | Nguồn chứng cứ | Ý nghĩa |
| --- | --- | --- |
| **Approved** | Quyết định mục đích, hợp đồng, role assessment, data transfer assessment, location/recipient approval | Phạm vi được phép theo kết luận đang có |
| **Expected** | Architecture, IaC, deployment, SDK config, data contracts, backup policy | Luồng/bản sao đội kỹ thuật dự kiến |
| **Observed** | Cloud resource inventory, network egress, data catalog, storage listing, logs, vendor attestations, test results | Những bản sao/đường truy cập đã quan sát hoặc được xác nhận |

Có bốn kiểu sai lệch:

1. **Observed ngoài Expected:** hệ thống tạo bản sao tự động hoặc không được thiết kế rõ.
2. **Expected ngoài Approved:** thiết kế đã sai ngay từ trước deploy.
3. **Observed khớp Expected nhưng Approved chưa đầy đủ:** tài liệu kỹ thuật đúng với thiết kế nhưng điều kiện pháp lý/hợp đồng chưa đáp ứng.
4. **Approved cho phép nhiều hơn nhu cầu:** có thể chưa sai theo schema nhưng vẫn cần đánh giá **necessity và data minimization**.

Một bài kiểm tra tốt không chỉ hỏi “copy có trong danh sách không?” mà hỏi **“copy này phục vụ mục đích nào, có thật sự cần không và được quản trị ra sao?”**

## 5. Phân biệt vị trí lưu, vị trí xử lý, vị trí truy cập và vị trí quản lý khóa

| Thuộc tính | Định nghĩa vận hành | Vì sao phải theo dõi |
| --- | --- | --- |
| **Storage at rest** | Nơi bản ghi/file được lưu bền vững | Replication, retention, backup |
| **Processing location** | Nơi dữ liệu được tính toán/biến đổi | Mục đích, bên nhận, điều kiện |
| **In-transit route** | Đường truyền giữa hệ thống | Có thể đi qua hạ tầng/trung gian |
| **Remote-access location** | Nơi người hoặc service truy cập dữ liệu từ xa | Đánh giá transfer/access và quyền |
| **Key custody** | Nơi/người kiểm soát khóa giải mã | Rủi ro plaintext access |
| **Support location** | Nơi bộ phận hỗ trợ vận hành | Bảo vệ truy cập và nghĩa vụ |
| **Backup/DR location** | Vùng giữ bản sao phục hồi | Vòng đời và khả năng khôi phục |
| **Vendor legal entity** | Tổ chức quyết định/thực hiện xử lý | Role, hợp đồng, jurisdiction |
| **Subprocessor location** | Nơi tầng phụ tham gia xử lý | Chuỗi trách nhiệm và chuyển tiếp |

### 5.1. Một ví dụ cụ thể

Database ở **region A**, backup ở **region B**, khóa giải mã do hệ thống KMS ở **region A**, nhân viên support tại **country C** có quyền query qua console. Câu “toàn bộ dữ liệu chỉ nằm ở A” không chính xác nếu snapshot ở B. Câu “các bản sao đều có thể đọc ở B” cũng chưa đủ chứng cứ nếu snapshot mã hóa và key access bị giới hạn. Cần ghi đúng **lưu ở đâu, ai có khóa, ai có quyền truy cập, dữ liệu loại nào và bằng chứng nào**.

### 5.2. DNS và IP không đủ xác định quốc gia lưu

Một endpoint gắn tên miền có thể qua CDN, proxy, load balancer hoặc provider đa vùng. IP geolocation là chỉ báo kỹ thuật chứ không tự chứng minh nơi lưu hoặc vai trò pháp nhân. Dùng **cấu hình, tài liệu dịch vụ, hợp đồng, network observations và attestations** để xác minh.

## 6. Khi nào có thể là chuyển dữ liệu quốc tế?

Khái niệm **chuyển dữ liệu quốc tế** khác nhau theo hệ thống pháp luật. Với GDPR, hướng dẫn EDPB về interplay Điều 3 và Chương V đưa ra các tiêu chí để đánh giá hoạt động chuyển theo khung đó, trong đó xét bên xuất chịu sự điều chỉnh của GDPR, việc bên xuất **chuyển/tiết lộ hoặc làm cho dữ liệu có thể truy cập bởi một controller/processor khác**, và bên nhận ở nước thứ ba/tổ chức quốc tế. Cần xem **tư cách pháp lý và bối cảnh** chứ không chỉ vị trí của đĩa.

### 6.1. Các ví dụ cần phân loại, không kết luận máy móc

| Tình huống | Cần đánh giá |
| --- | --- |
| Controller/processor tại EEA gửi dữ liệu cho processor riêng ở nước thứ ba | Có thể là transfer thuộc GDPR Chương V; xác định cơ chế |
| Processor tại EEA gửi cho subprocessor ở nước thứ ba | Có thể là transfer; còn cần Điều 28 và các nghĩa vụ khác |
| Nhân viên của cùng một pháp nhân từ nước khác truy cập nội bộ | Không tự mặc định là transfer giữa hai pháp nhân theo các tiêu chí EDPB; vẫn có security/privacy obligations |
| Đăng tải dữ liệu lên website công khai | Không tự kết luận là export hợp đồng một-một; có thể phát sinh nhiều nghĩa vụ quyền riêng tư khác |
| Hạ tầng của bên xử lý đặt ở nước khác nhưng cùng một service | Cần xác định pháp nhân nhận, hợp đồng, hoạt động lưu/truy cập và cơ chế áp dụng |
| Người dùng ở nước ngoài truy cập dữ liệu của chính mình | Không tự gắn nhãn như việc controller xuất cho processor khác; xem luật và bối cảnh |
| Server giữ dữ liệu ở một vùng nhưng vendor ở nước khác có quyền truy cập | Cần xem bên nhận và hình thức “made available” theo luật liên quan |

### 6.2. Không mặc định mọi remote access đều là bản sao ngoài quốc gia

Remote access có thể làm dữ liệu **được tiếp cận** ở nơi khác nhưng không nhất thiết đã **lưu bền vững một bản sao** ở đó. Chương trình theo dõi nên có hai loại sự kiện: **copy/storage observation** và **cross-border access/availability observation**.

### 6.3. Không mặc định không có transfer khi thiếu file export

Truy cập từ xa, SaaS API, replication, logs, cloud backups hoặc vendor processing có thể làm dữ liệu có thể tiếp cận ở nơi khác dù không có CSV.

### 6.4. Việt Nam và luật khác

Khi xử lý dữ liệu từ Việt Nam hoặc có đối tượng thuộc luật Việt Nam, cần xác minh **quy định hiện hành về bảo vệ dữ liệu cá nhân, chuyển dữ liệu ra nước ngoài, nghĩa vụ đánh giá/tài liệu và ngoại lệ** theo hoàn cảnh. Không dùng GDPR SCC hoặc quyết định adequacy như cơ chế tự động thay thế nghĩa vụ của một quốc gia khác.

## 7. Những cơ chế GDPR hay gặp trong đánh giá chuyển quốc tế

Trong phạm vi GDPR Chương V:

- **Điều 44:** nguyên tắc chung về transfer.
- **Điều 45:** transfer dựa trên quyết định adequacy hợp lệ, trong phạm vi quyết định đó.
- **Điều 46:** các biện pháp bảo đảm thích hợp, ví dụ Standard Contractual Clauses (SCC) áp dụng đúng vai trò/module, cùng các điều kiện liên quan.
- **Điều 47:** Binding Corporate Rules (BCR) khi phù hợp và được phê duyệt theo khuôn khổ.
- **Điều 49:** những ngoại lệ/derogations cho tình huống được điều luật quy định, không nên coi là giải pháp thường xuyên cho chuyển khối lượng lớn chỉ vì tiện.
- **Điều 28:** các nghĩa vụ controller/processor/subprocessor có thể đồng thời cần áp dụng.
- **Điều 5/25/32/35:** nguyên tắc, data protection by design/default, an toàn và DPIA khi có điều kiện.

### 7.1. Không “ký SCC là xong”

Cần xác định **cơ chế đúng, vai trò importer/exporter, phạm vi dữ liệu, khả năng đáp ứng nghĩa vụ, đánh giá bối cảnh quốc gia nhận khi cần và các biện pháp bổ sung phù hợp**. Thực hiện Transfer Impact Assessment (TIA) khi cần theo bối cảnh pháp lý không thể chỉ là tick checkbox.

### 7.2. Data residency không đồng nghĩa mọi nghĩa vụ đã được đáp ứng

Ngay cả khi dữ liệu không chuyển ra ngoài vùng đã chọn, việc thu quá nhiều, dùng sai mục đích, truy cập quá rộng hoặc không đáp ứng quyền/xóa vẫn có thể tạo rủi ro hoặc vi phạm. Theo dõi bản sao **bổ trợ**, không thay một chương trình privacy đầy đủ.

## 8. Sơ đồ dòng bản sao: hơn một mũi tên từ app tới database

~~~mermaid
flowchart TD
    U[Người học] --> A[Ứng dụng web/mobile]
    A --> API[API gateway]
    API --> DB[(Primary DB - region A)]
    DB --> REP[(Replica - region B)]
    DB --> SNAP[(Backup snapshot - region C)]
    API --> LOG[App/APM logs - vendor D]
    API --> Q[Queue/dead-letter - region A]
    Q --> ETL[ETL/warehouse - region E]
    ETL --> BI[BI export/report]
    A --> SDK[Third-party SDK - direct-to-vendor]
    API --> AI[AI provider - prompt/context]
    AI --> MODEL[Prompt logs/features]
    BI --> LOCAL[Local downloaded CSV]
    LOG --> SUB[Monitoring subprocessor]
~~~

Trong một data-flow graph, mỗi đỉnh là **nơi/hoạt động có ý nghĩa**, mỗi cạnh là **luồng tạo/chuyển bản sao hoặc khả năng truy cập**. Không cần ghi tên người thật vào sơ đồ; tập trung vào hệ thống, dữ liệu, bên nhận và điều kiện.

### 8.1. Mỗi cạnh phải có dữ liệu kèm theo

- Source copy/data product.
- Destination service, pháp nhân/role, region.
- Purpose và action.
- Data categories/field paths.
- Subject/tenant scope.
- Frequency/trigger.
- Contract/authorization/transfer assessment ID.
- Encryption/key access.
- Retention, deletion/restore handling.
- Owner, evidence source và version.

### 8.2. Cần nối các đường gián tiếp

Nếu ErrorTracker gửi log cho cloud storage phụ, chỉ vẽ **API → ErrorTracker** sẽ bỏ qua **ErrorTracker → subprocessor**. Bản đồ cần đủ sâu theo thực tế xử lý và nghĩa vụ, trong giới hạn bằng chứng có thể tiếp cận.

## 9. Xây data copy inventory: mỗi bản thể có danh tính quản trị

Không nên dùng một hàng “Student data stored in cloud” để đại diện database, snapshot, index và vendor copies. Mỗi nơi/kiểu bản sao cần có **bản ghi quản trị hoặc nhóm bản ghi có scope rõ**.

| Field của inventory | Nội dung |
| --- | --- |
| copy_id | Định danh logic duy nhất của copy group hoặc instance |
| data_product/source_id | Bản nguồn hoặc tập dữ liệu gốc |
| copy_type | Replica, snapshot, log, export, vendor copy, derived |
| lineage_parent | Bản sao này phát sinh từ đâu |
| owner | Business/data/technical/vendor owner |
| processor/entity | Ai vận hành, vai trò nào trong luồng |
| location_scope | Storage, processing, support, remote access |
| data_categories | Nhóm dữ liệu và mức nhạy cảm |
| field_scope | Trường/metadata có thể xuất hiện |
| subject_scope | Tenant, nhóm cá nhân, khoảng thời gian |
| purpose_id | Mục đích hoặc job liên quan |
| legal/contract reference | Điều kiện chuyển/ủy quyền/hợp đồng liên quan |
| approved_locations | Vùng/điểm truy cập được duyệt |
| observed_location | Vị trí quan sát hoặc được vendor xác nhận |
| access_model | Workload, nhân sự, key custody |
| retention/TTL | Thời gian tồn tại và lifecycle policy |
| rights_adapter | Cách tìm/xóa/hạn chế hoặc trả dữ liệu |
| evidence | Cloud inventory, scan, logs, config, attestation |
| confidence | Observed/verified/attested/inferred/unknown |
| drift_status | Approved, suspected out-of-scope, confirmed, mitigated |
| last_seen/last_review | Độ mới của quan sát |
| incident/case ID | Điều phối khi có sai lệch |

### 9.1. Một copy_id không nên chứa thông tin nhận dạng người thật

Dùng mã kỹ thuật, ví dụ **copy-edu-backup-regionB-001**, không đặt tên “bản sao hồ sơ bệnh của học viên X” trong inventory không có quyền đặc biệt.

### 9.2. Granularity hợp lý

Một kho snapshot tạo hằng ngày có thể dùng **copy group** với từng **snapshot instance** được liên kết. Tất cả snapshot vẫn cần track region/retention/copy state; không làm bảng quá chi tiết đến mức không ai cập nhật.

### 9.3. Phân biệt copy observed với copy attested

- **Observed:** cấu hình, đối tượng hoặc luồng được hệ thống tổ chức trực tiếp quan sát trong phạm vi hợp lệ.
- **Attested:** nhà cung cấp xác nhận bằng văn bản/bằng chứng.
- **Inferred:** suy ra từ kiến trúc/metadata nhưng chưa xác minh.
- **Unknown:** chưa biết.

Không dùng **UNKNOWN** như nghĩa là “không có” và không tự chuyển **ATTESTED** thành **OBSERVED**.

## 10. Mẫu hồ sơ bản sao ngoài phạm vi

~~~yaml
# Ví dụ học tập; không phải một sự cố có thật.
copy_id: copy-progress-backup-b-example
source_data_product: learner_progress
lineage_parent: primary_progress_db_a
copy_type: automated_snapshot
environment: production
data_categories:
  - learner_identifier
  - course_progress
subject_scope:
  tenant_set: approved_education_tenants
  period: depends_on_snapshot_time
purpose: disaster_recovery
processor_chain:
  - platform_processor
  - cloud_subprocessor
observations:
  storage_region: region_b
  processing_location: requires_confirmation
  support_access_locations: requires_confirmation
  encryption: enabled_as_observed_in_configuration
  key_custody: key_policy_review_required
approved_scope:
  storage_regions:
    - region_a
  extra_region_authorization: not_found_in_current_record
  transfer_legal_review: pending_if_applicable
retention:
  snapshot_ttl: current_cloud_policy_under_review
  restore_behavior: must_preserve_deletion_and_restriction_state
state:
  classification: suspected_out_of_scope
  first_seen: observed_timestamp_reference
  confidence: configuration_observed
owner:
  technical: backup_platform_team
  privacy: privacy_review_role
  vendor: cloud_service_owner
required_actions:
  - prevent_new_region_b_snapshots_if_appropriate
  - verify_transfer_and_contract_requirements
  - inventory_existing_snapshots
  - decide_remediate_or_approve_via_valid_process
  - test_restore_and_delete_scope
evidence:
  - sanitized_cloud_resource_inventory
  - configuration_diff_reference
~~~

### 10.1. Mục tiêu của record

Nó cho thấy **điều được duyệt, điều đang quan sát, điểm chưa biết, owner và hành động kế tiếp**. Không kết luận “vi phạm GDPR” chỉ vì biến **region_b** không nằm trong allowlist, nhưng cũng không tự coi đó chỉ là lỗi cấu hình không liên quan tới dữ liệu.

## 11. Data lineage: tìm nguồn và hậu duệ của mỗi bản sao

**Data lineage** mô tả quan hệ nguồn–biến đổi–đích. Nó giúp trả lời:

- Bản sao này được tạo từ nguồn nào?
- Nó chứa bản ghi/field của những chủ thể nào?
- Đã qua các phép lọc/aggregation/pseudonymization nào?
- Có gửi tiếp cho ai hoặc tạo bản sao nữa không?
- Quyền/xóa ở nguồn có cần lan xuống những hậu duệ nào?
- Nếu một copy nằm ngoài scope, những copy nào khác bị ảnh hưởng?

### 11.1. Đồ thị nguồn–hậu duệ

~~~mermaid
flowchart LR
    A[(User profile)] --> B[Approved email DTO]
    A --> C[Full object debug log]
    B --> D[Email processor]
    D --> E[Delivery history]
    D --> F[Subprocessor queue]
    C --> G[APM vendor]
    G --> H[APM backup]
    A --> I[Analytics ETL]
    I --> J[(Warehouse)]
    J --> K[CSV export]
    J --> L[Derived risk model]
~~~

Nếu phát hiện **C chứa ghi chú sức khỏe** ngoài thiết kế, cần xem cả **G, H**. Nếu chỉ sửa log producer nhưng không tìm bản sao đã tồn tại ở APM, rủi ro vẫn còn.

### 11.2. Lineage logic và lineage vật lý

- **Logic:** hệ thống A sản xuất dataset B cho mục đích C.
- **Vật lý:** job J123 lúc T đã tạo snapshot S456 tại region B.

Cả hai hữu ích. Logic giúp thiết kế chính sách, vật lý giúp ứng phó và kiểm chứng cụ thể.

### 11.3. Không có lineage tự động hoàn chỉnh

Các luồng thủ công như tải CSV, gửi file qua email hoặc screenshot thường khó thấy từ data catalog. Cần kết hợp **access reviews, export controls, endpoint management, đào tạo và quy trình hỗ trợ**.

## 12. Data discovery: tìm bản sao ở đâu?

Một chương trình theo dõi nên bắt đầu từ **những hệ thống có khả năng tạo/lưu bản sao**, không chỉ từ database chính.

### 12.1. Nhóm phát hiện

1. Cloud accounts/subscriptions/projects.
2. Object storage buckets/containers và replication rules.
3. Database replicas, backups, read replicas và snapshots.
4. Managed SaaS exports, audit/log retention settings.
5. Data warehouses, lakehouses, ETL/staging layers.
6. Kubernetes volumes, persistent disks, pod logs và crash dumps.
7. Queues, streaming platforms, retry/dead-letter stores.
8. CDN cache, edge workers và browser/mobile caches.
9. Search/vector indexes và feature stores.
10. BI dashboards, scheduled reports và downloaded files.
11. Monitoring/APM/crash reporting/session replay.
12. Email/push/chat/SMS vendors và support systems.
13. AI inference/evaluation/training pipelines và model logs.
14. Backup, DR, cold archives và restore test environments.
15. Developer test fixtures, CI artifacts và debug bundles.
16. Employee workstations và file collaboration theo mức được quản lý.
17. Subprocessors và bên nhận tầng tiếp.
18. Network egress/API/webhook destinations.

### 12.2. Không thu dữ liệu thô để kiểm tra xem có dữ liệu thô không

Khởi đầu từ **resource metadata, schema, classification, tag, field names, object sizes, access logs và test markers tổng hợp**. Chỉ mở nội dung cá nhân khi có thẩm quyền, cần thiết và có kiểm soát phù hợp.

## 13. Cloud storage replication: bản sao tự động khó nhìn thấy

Cloud providers có thể cung cấp **cross-region replication, geo-redundant storage, automatic failover, versioning, backups và lifecycle transitions**. Những tính năng này có thể tạo bản sao ở nơi khác so với vùng chính.

### 13.1. Cần kiểm tra cấu hình

- Resource location và replication target.
- Replication enabled/disabled, rule, filter và thời điểm hiệu lực.
- Object versioning và delete markers.
- Lifecycle policy của từng vùng.
- Cross-account replication/role.
- Encryption, key policy và quyền đọc.
- Backup vault/location và copy jobs.
- Restore tests có tạo bản sao production data trong test environment không?
- Snapshot sharing với account bên ngoài.
- Logs và exported metrics có bao gồm dữ liệu cá nhân không?

### 13.2. Region trong UI không bảo đảm mọi bản sao chỉ ở đó

Một dịch vụ quản lý có thể có **control plane, data plane, support hoặc telemetry** với phạm vi địa lý khác nhau. Cần đọc **điều kiện thực của dịch vụ, cấu hình account, hợp đồng và vendor assurance** theo hoạt động, không tự suy từ một dropdown chọn vùng.

### 13.3. Chặn replication ngoài scope

Khi có policy nội bộ/khách hàng giới hạn vùng, có thể dùng **IaC policy, cloud organization policy, region allowlist, backup policy checks và deployment gates**. Kiểm soát phải xem các ngoại lệ có căn cứ, không âm thầm ép bỏ bản sao DR cần cho an toàn mà không có phương án thay thế.

## 14. Database replicas, snapshots và điểm sao chép ngầm

Ngoài primary database, có thể xuất hiện:

- Read replicas.
- Multi-region active-active deployments.
- Automated backup.
- Point-in-time recovery (PITR).
- Manual snapshots.
- Staging clone từ production.
- Migration dump.
- Search indexes.
- Change Data Capture (CDC).
- Materialized views.
- Disaster-recovery test copy.
- Recovery snapshot sau sự cố.

### 14.1. Một test environment có thể là nguồn rò rỉ lớn

Clone production database sang staging để debug rồi quên xóa, hoặc gửi bản sao đó cho contractor, có thể tạo bản thể ngoài mục đích, quyền và location đã duyệt. Ưu tiên **synthetic data, masking/transform hợp lệ và quyền staging riêng**, thay vì sao nguyên mọi hồ sơ cá nhân.

### 14.2. PITR và quyền xóa

Một bản ghi đã xóa khỏi primary có thể còn trong snapshot/PITR trong thời gian lưu bảo vệ. Cần policy về **backup retention, khả năng sử dụng dữ liệu và quy trình sau khi restore**, không tuyên bố mọi byte biến mất tức thời nếu thiết kế backup không như vậy.

### 14.3. CDC có thể mở rộng scope khi schema thay đổi

Nếu data stream replicate **mọi cột** trong bảng, một field nhạy cảm mới có thể tự chuyển sang warehouse hoặc region khác mà không qua review. Cần **column allowlist, schema diff gate và data contract**.

## 15. Logs, metrics, traces và crash reports cũng tạo bản sao

Những hệ thống observability có thể nhận dữ liệu ngoài dự kiến:

| Nguồn | Ví dụ bị copy | Hướng phòng ngừa |
| --- | --- | --- |
| Access log | Email hoặc token trong URL | Không đưa dữ liệu nhạy cảm vào query, sanitization |
| Application log | Toàn bộ request/response body | Allowlist, không log raw body mặc định |
| Error tracker | Stacktrace kèm form text | Redaction và xử lý tại nguồn |
| Distributed trace | User ID, health_note trong span attributes | Chỉ metadata thực sự cần |
| Metrics | Email trong metric labels | Aggregate theo endpoint/control ID |
| Session replay | Nội dung form hoặc thao tác nhạy cảm | Masking/source opt-out theo điều kiện |
| Audit log | Subject identifier, raw profile | Chỉ reference, action, rule ID tối thiểu |
| Debug dump | Snapshot vùng nhớ/stack | Quyền đặc biệt và TTL ngắn theo chính sách |

### 15.1. Đường copy dễ bị bỏ qua

Một app tạo log ở region A nhưng log collector chuyển đến vendor có nơi lưu ở region B. Nếu inventory chỉ xét **ứng dụng và database**, bản sao ở monitoring provider bị bỏ sót.

### 15.2. Chỉ lọc ở vendor có thể quá muộn

Nếu app gửi raw body sang APM và APM mới drop field trước khi hiển thị dashboard, dữ liệu có thể đã được **tiếp nhận hoặc ghi ở một lớp trước đó**. Ưu tiên source-side limits và kiểm chứng point-of-ingress.

## 16. Queue, event bus và dead-letter storage

Một event có thể đi qua:

~~~mermaid
flowchart LR
    A[Event producer - region A] --> B[Queue - region A]
    B --> C[Consumer - region B]
    C --> D[(Warehouse - region B)]
    B --> E[Dead-letter queue]
    E --> F[Replay worker - region C]
    F --> D
~~~

### 16.1. Những thuộc tính cần theo dõi

- Queue/topic name, region và cloud account.
- Message schema và payload fields.
- Producer và authorized consumers.
- Retry count, dead-letter configuration.
- Message TTL và long-term archive.
- Replay destinations và quyền thực thi.
- Các điều kiện purpose/choice theo thời điểm.
- Dữ liệu lặp do at-least-once delivery.
- Consumer có tạo bản sao ở hệ thống khác không?

### 16.2. “Không còn trong database” không có nghĩa không còn trong queue

Khi thực hiện quyền hoặc offboarding, phải xem **jobs đang chờ, dead-letter và bản lưu replay**. Một queue ở region khác có thể là bản sao ngoài scope dù event chưa đến destination chính.

### 16.3. Retry sau thay đổi trạng thái

Một event đã enqueue khi hợp lệ có thể gửi sau khi thay điều kiện xử lý hoặc dữ liệu không còn thuộc mục đích. Cần **quy tắc tại lúc gửi/nhận theo luật và policy**, không mặc định approval cũ cho phép phát lại vô hạn.

## 17. CDN, edge caching và nội dung trả về từ API

Một CDN có thể giữ bản cache của nội dung nhạy cảm nếu response headers hoặc cache key sai.

### 17.1. Rủi ro

- Nội dung cá nhân bị cache ở edge ngoài vùng dự kiến.
- Cache key không phân biệt người dùng/tenant.
- URL có ID cá nhân được log tại nhiều điểm.
- Browser/service worker lưu file nhạy cảm dài hơn cần.
- CDN logs gửi sang provider khác.
- Invalidation không lan đều đến các edge points.

### 17.2. Những biện pháp cần xem

- Không cache public các response cá nhân khi không phù hợp.
- Thiết kế **Cache-Control** và CDN policy cho từng loại dữ liệu.
- Key tách tenant/subject và kiểm tra authorization.
- Không đưa token hoặc thông tin riêng tư vào URL dùng chung.
- Giới hạn thời hạn cache và purge procedure.
- Xem vendor region/edge/support practices theo nghĩa vụ.
- Test dùng hai tài khoản/tenant giả lập và kiểm chứng nội dung không vượt quyền.

### 17.3. Edge location không tự đồng nghĩa bản sao lưu lâu dài

CDN có nhiều mô hình caching, routing và logging. Phải xác định **dịch vụ thực tế có lưu nội dung hay chỉ truyền**, ở đâu, bao lâu và có thể truy cập thế nào.

## 18. Export thủ công và bản sao trên thiết bị nhân sự

Một file CSV được tải về máy cá nhân có thể vượt khỏi toàn bộ kiểm soát data residency ban đầu.

### 18.1. Những đường xuất thường gặp

- Dashboard export.
- SQL query result download.
- BI scheduled report.
- Email attachment.
- Shared drive/collaboration.
- Support ticket attachments.
- Developer database dump.
- Screenshot hoặc screen recording.
- Copy/paste sang công cụ AI bên ngoài.
- Local browser downloads.
- Print/PDF export.

### 18.2. Điều khiển quyền và giảm bản sao

- Phân biệt read và export/bulk-export.
- Row/field-level restrictions.
- Phê duyệt theo scope và purpose khi rủi ro đòi hỏi.
- Secure delivery, hạn link và recipient binding.
- Endpoint management/DLP trong phạm vi hợp pháp và phù hợp.
- Hạn chế sync thư mục cá nhân ra cloud chưa được duyệt.
- Retention/cleanup đối với file tạm.
- Training về việc không gửi raw hồ sơ vào ticket/chat không được phép.
- Audit số bản ghi, thời gian, loại dữ liệu **không copy lại raw payload**.

### 18.3. Local file location khác nơi người dùng đang đứng

Máy tính một nhân viên ở nước ngoài có thể lưu bản download, nhưng dữ kiện từ hệ thống chỉ cho thấy user agent, download event và một số metadata. Cần **endpoint inventory/kênh quản lý thiết bị** để chứng minh file còn tồn tại, không mặc định mọi download tạo bản lưu bền vững ở một địa điểm xác định.

## 19. Nhà cung cấp SaaS và các bản sao ngoài khả năng quan sát trực tiếp

Một vendor có thể lưu dữ liệu trong operational DB, logs, backup, search, analytics hoặc subprocessor. Chủ sở hữu dữ liệu không luôn có quyền tự xem hạ tầng đó.

### 19.1. Bằng chứng cần phối hợp

| Bằng chứng | Nội dung | Giới hạn |
| --- | --- | --- |
| DPA/hợp đồng | Mục đích, vai trò, nghĩa vụ, quyền và location theo văn bản | Không tự chứng minh thực thi |
| Data-flow questionnaire | Hệ thống, subprocessor, các vùng | Có thể dựa vào khai báo |
| Architecture/retention overview | Bản sao, vòng đời và lưu trữ | Có thể chưa bao gồm thay đổi gần đây |
| Independent assurance | Controls và phạm vi audit | Chỉ phạm vi được kiểm toán |
| Test workspace | Payload/schema thực tế | Có thể khác production config |
| Vendor API/export | Dữ liệu tổ chức có thể truy xuất | Không thấy mọi backup/log |
| Deletion/restore evidence | Kết quả xử lý vòng đời | Cần scope và giới hạn cụ thể |
| Incident/change notice | Thay đổi hoặc sự cố phát sinh | Không thay monitoring liên tục |

### 19.2. Không ghi “vendor: one copy” khi chưa biết

Nếu vendor có ba lớp lưu nhưng inventory chỉ có một ô “data at vendor”, cần ghi **copy group, các tầng đã biết và những tầng chưa xác minh**. Không tự tạo bản sao tưởng tượng, cũng không bỏ qua câu hỏi.

### 19.3. Subprocessor change là trigger quan trọng

Nhà cung cấp có thể thêm một bên chuyên monitoring hoặc data storage khiến dữ liệu có đường mới. Cần quản trị **thông báo, ủy quyền theo luật/hợp đồng, flow-down, transfer assessment và kiểm thử** trước khi luồng được mở.

## 20. AI và dữ liệu dẫn xuất ngoài phạm vi

Khi ứng dụng gọi một model API, dữ liệu có thể tồn tại ở nhiều nơi:

- Prompt/request và context RAG.
- Câu trả lời/output.
- Moderation/safety signals.
- Request/response logs.
- Evaluation datasets.
- Embeddings và vector indexes.
- Feature stores và user segments.
- Fine-tuning/training artifacts khi có hoạt động đó.
- Cache của model gateway.
- Subprocessors hạ tầng/monitoring.

### 20.1. Dữ liệu dẫn xuất không mặc nhiên vô danh

Một vector hoặc nhãn “khả năng bỏ học cao” có thể liên kết với học viên và ảnh hưởng tới cách họ được đối xử. Không nên loại khỏi lineage vì không chứa email dạng rõ.

### 20.2. Phân biệt inference và training

Một provider xử lý prompt để tạo kết quả cho yêu cầu hiện tại **khác với** sử dụng prompt/output để cải thiện model chung. Cần xác định **vai trò pháp lý, mục đích, cấu hình, retention và subprocessor** cho từng hoạt động; không suy từ tên sản phẩm AI.

### 20.3. Kiểm soát trước khi gửi

- Kiểm tra quyền subject/tenant của tài liệu được retrieve.
- Chỉ đưa context cần cho câu trả lời.
- Không gửi toàn bộ hồ sơ sức khỏe hoặc chat support nếu không cần.
- Bỏ secrets và ID không cần.
- Gắn purpose và recipient contract.
- Kiểm tra cấu hình vendor về logs/training/retention.
- Kiểm thử request tới đúng region/endpoint trong phạm vi chứng minh được.

### 20.4. Filter sau model là quá muộn cho việc chuyển dữ liệu

Nếu dữ liệu đã vào prompt ở một bên nhận khác, việc che nội dung khỏi người dùng ở output **không có tác dụng thu hồi hoạt động gửi trước đó**.

## 21. Truy cập từ xa và khả năng có bản sao ngoài quốc gia

Không nên dùng một quy tắc đơn giản “có người truy cập từ nước ngoài = có backup ở nước ngoài”. Nhưng remote access có thể dẫn đến lưu cục bộ qua download, browser cache, clipboard, screen capture hoặc tool hỗ trợ.

### 21.1. Mẫu record riêng cho remote access

~~~yaml
access_observation_id: remote-support-example-041
system: approved_support_portal
principal_role: vendor_support_technician
access_origin: region_c_as_observed
resource_region: region_a
data_categories:
  - selected_ticket_metadata
action: view_case
download_observed: false
local_copy_proven: false
policy_scope:
  approved_support_locations: requires_verification
  case_bound_access: required
  just_in_time: required
legal_review:
  transfer_classification: pending_contextual_assessment
evidence:
  - identity_access_log
  - approved_support_case_reference
uncertainties:
  - browser_cache_and_screen_recording_not_verified
~~~

### 21.2. Nhiều lớp chứng minh

- Audit cho thấy login từ origin C.
- Authorization cho thấy người dùng chỉ xem case X.
- Download logs có hoặc không thấy sự kiện export.
- Endpoint management có thể xác định một số local files.
- Vendor assurance có thể cung cấp retention/browser/screen-control details.

Kết luận trung thực là **“đã quan sát truy cập từ C; chưa có bằng chứng lưu bền vững tại C trong điểm đo đã kiểm”**, không khẳng định “không hề có bản sao”.

## 22. Encryption, key control và vùng lưu bản sao

Mã hóa giúp giảm rủi ro truy cập trái phép, nhưng không thay việc xác định **bản sao tồn tại ở đâu và hoạt động có thuộc phạm vi cho phép hay không**.

### 22.1. Những câu hỏi cần xem

- Mã hóa ở trạng thái nghỉ và khi truyền?
- Khóa do ai giữ, ở hệ thống/vùng nào?
- Ai có thể yêu cầu giải mã?
- Có per-tenant keys hoặc key separation phù hợp?
- Log hoặc backup có lưu plaintext trước khi mã hóa?
- Snapshot được mã hóa bằng khóa nào và share cho account nào?
- Có cơ chế quản trị, xoay/thay, thu hồi khóa?
- Restore có khả năng đọc được dữ liệu theo quyền cũ không?
- Mã hóa có ảnh hưởng tới khả năng trả dữ liệu/xóa/kiểm chứng không?

### 22.2. “Data encrypted outside region” vẫn là bản sao cần quản trị

Nên ghi đúng trạng thái: **bản sao mã hóa đang tồn tại ngoài vùng được duyệt**, với key custody và khả năng plaintext access đã biết/chưa biết. Legal assessment quyết định điều kiện; không tự xóa bản ghi khỏi register chỉ vì mã hóa.

### 22.3. Crypto-erasure có giới hạn

Hủy khóa có thể khiến một số bản mã không còn được giải mã bằng cơ chế đang kiểm soát, nhưng phải xem **bản copy plaintext khác, key backups, key duplication, luồng dẫn xuất và nghĩa vụ chứng minh**. Không tự coi một nút “delete key” bảo đảm xóa mọi dữ liệu khắp chuỗi.

## 23. Phân loại bản sao ngoài phạm vi theo nguyên nhân

| Loại sai lệch | Ví dụ | Hướng xử lý ban đầu |
| --- | --- | --- |
| **Unapproved region** | Snapshot sang region B thay vì A | Chặn copy mới khi thích hợp, review transfer và relocation |
| **Unknown legal entity** | Vendor dùng subprocessor mới | Role/contract/authorization review |
| **Purpose drift** | Analytics raw events đưa sang marketing | Dừng luồng ngoài purpose, đánh giá điều kiện |
| **Over-sharing fields** | Error log chứa health_note | Source-side sanitization và xử lý bản sao |
| **Subject/tenant drift** | Export tenant A chứa hồ sơ B | Chặn, đánh giá disclosure và quyền |
| **Retention drift** | Backup tồn tại lâu hơn lịch | Lifecycle enforcement và ngoại lệ hợp lệ |
| **Access-scope drift** | Support vendor có quyền đọc mọi tenant | IAM/JIT/case binding và audit |
| **Shadow export** | CSV trên drive không được quản lý | Triage, bảo vệ, cleanup và phòng ngừa |
| **Derived-data gap** | AI feature store lưu nhãn người học | Inventory, purpose và rights assessment |
| **Restoration drift** | Restore tạo lại hồ sơ phải xóa | Reconciliation và kiểm chứng |
| **Unknown processing path** | Endpoint lạ từ SDK | Xác minh và tạm ngưng khi rủi ro yêu cầu |
| **Contract-version drift** | Bản build gọi vendor ngoài DPA hiện hành | Release gate, review và remediation |

### 23.1. Không đặt severity chỉ bằng khoảng cách địa lý

Một bản backup mã hóa có hạn trong vùng chưa duyệt có thể cần pháp lý xử lý nhưng mức tổn hại khác một bản **CSV chứa dữ liệu sức khỏe đã được xuất công khai** trong cùng nước. Đánh giá bằng **loại dữ liệu, người có quyền, khả năng giải mã, bên nhận, số lượng, thời gian và hậu quả**.

## 24. Data copy graph: mô hình tuyến tính không đủ

Một dataset có thể tạo nhiều nhánh, nhánh lại tạo nhánh. Vì vậy cần một **đồ thị bản sao**.

~~~mermaid
flowchart TD
    A[(Primary learner records)] --> B[(Read replica)]
    A --> C[(Backup snapshot)]
    A --> D[Progress event bus]
    A --> E[Vendor transactional payload]
    D --> F[(Warehouse raw)]
    F --> G[(Aggregated report)]
    F --> H[BI CSV export]
    D --> I[(Dead-letter queue)]
    E --> J[(Vendor logs)]
    J --> K[(Vendor subprocessor backup)]
    H --> L[Local employee copy]
~~~

### 24.1. Mỗi cạnh cần có transformation

Bản báo cáo G có thể là tổng hợp; F và H có bản ghi cá nhân; J có thể chỉ lưu metadata nhưng cũng có thể có full payload. Đừng thừa nhận hoặc phủ nhận có dữ liệu cá nhân chỉ dựa trên loại node.

### 24.2. Theo dõi đường đi của quyền xóa

Nếu cần xử lý dữ liệu subject X theo luật, bắt đầu tại node nguồn rồi xác định **những hậu duệ có thể chứa dữ liệu X hoặc dẫn xuất liên quan**. Gắn lifecycle state và trách nhiệm ở từng node. Không tự xóa dữ liệu phải giữ hợp lệ hoặc aggregate thực sự không còn liên quan cá nhân mà chưa phân loại.

### 24.3. Theo dõi đường đi của sự cố

Nếu H bị chia sẻ sai, có thể không cần xử lý toàn bộ C nếu không liên quan. Lineage giúp **định phạm vi**, tránh vừa bỏ sót vừa xử lý rộng vô ích.

## 25. Trạng thái bản sao: từ phát hiện đến đóng sai lệch

Một workflow có thể dùng trạng thái:

~~~text
DISCOVERED
  -> CLASSIFICATION_PENDING
  -> IN_SCOPE_APPROVED
  -> SUSPECTED_OUT_OF_SCOPE
  -> CONFIRMED_OUT_OF_SCOPE
  -> CONTAINED
  -> LEGAL_AND_PRIVACY_ASSESSED
  -> REMEDIATION_IN_PROGRESS
  -> REMEDIATED_AND_VERIFIED
  -> CLOSED_WITH_EVIDENCE
~~~

Có thể có nhánh **EXCEPTION_APPROVED_WITH_LIMITS** khi hoạt động có thể được tiếp tục hợp pháp theo cơ chế quản trị, nhưng phải có **phạm vi, owner, thời hạn, điều kiện và review**, không dùng để hợp thức hóa việc bị cấm.

### 25.1. Phát hiện không bằng xác nhận sai lệch

Một tài nguyên có tên **backup-eu** không chứng minh vị trí thật ở EU, và một IP ngoài vùng chưa chứng minh dữ liệu lưu ở đó. Cần phân loại dựa trên **cấu hình và evidence**.

### 25.2. Kiểm chứng khắc phục không chỉ bằng ticket đóng

Nếu đã sửa replication config để không tạo snapshot mới, các snapshot cũ vẫn có thể tồn tại. Chỉ kết luận **remediated** khi đã xác minh **luồng mới bị chặn và bản sao cũ được xử lý theo quyết định hợp lệ**, hoặc ghi rõ tồn đọng/ngoại lệ.

### 25.3. Việc phê duyệt sau khi phát hiện không xóa quá khứ

Một đánh giá mới có thể cho phép một luồng tương lai nếu đầy đủ điều kiện. Nó **không tự làm hợp pháp hóa hồi tố** mọi hoạt động đã xảy ra, cũng không xóa nghĩa vụ xem xét tác động/thông báo/khắc phục.

## 26. Nguồn tín hiệu để phát hiện bản sao ngoài phạm vi

Không có một công cụ duy nhất luôn nhìn được toàn bộ dữ liệu từ thiết bị người dùng, cloud và vendor. Cần kết hợp **tín hiệu cấu hình, tín hiệu dữ liệu, tín hiệu truy cập và bằng chứng từ bên nhận**.

| Nguồn quan sát | Phát hiện được gì? | Không chứng minh được gì nếu đứng riêng |
| --- | --- | --- |
| Cloud resource API | Region, account, storage, backup, replication config | Toàn bộ nội dung hoặc vendor outside cloud |
| Infrastructure-as-Code | Những tài nguyên dự kiến được tạo | Thực trạng do thay đổi thủ công/runtime |
| Database catalog | Replica, snapshot, tables, DB jobs | Local export và client-side SDK |
| Data catalog/lineage | Quan hệ dataset/jobs, fields | Bản sao không đăng ký hoặc do người tải thủ công |
| Egress/network metadata | Endpoint, volume, thời điểm, đường truyền | Dữ liệu có lưu tại đích không và location thật |
| API/event schema tests | Field paths, payload và destination được test | Những tình huống chưa chạy hoặc luồng không đo |
| IAM/access logs | Ai đã truy cập, từ nguồn nào, action gì | Có lưu một bản copy cục bộ hay không |
| Object inventory | Object, version, storage class, location | Diễn giải pháp lý/owner/nguồn nếu không gắn metadata |
| DLP/DSPM scan | Dấu hiệu PII, file ngoài vị trí dự kiến | Mọi loại dữ liệu, suy diễn và quyền pháp lý |
| Vendor reports/attestations | Hệ thống/retention/location bên nhận công bố | Mỗi request thực tế hoặc cấu hình mới nhất |
| Backup policy and restore test | Bản snapshot và hành vi khôi phục | Tất cả exports ngoài hệ backup |
| Endpoint management | Một số file/thư mục trên thiết bị quản lý | Máy ngoài tầm quản lý hoặc bản sao đã gửi tiếp |
| Incident/DSAR workflow | Bản sao phải tìm trong case thực | Những bản sao chưa được inventory |

### 26.1. Kết hợp tín hiệu làm tăng độ tin cậy

Ví dụ cloud API cho thấy một replication rule sang B; object inventory cho thấy các snapshot thật ở B; IAM logs cho thấy ai có quyền đọc; transfer review cho biết B chưa nằm trong approval. Khi các lớp bằng chứng phù hợp, có thể kết luận chính xác hơn so với chỉ thấy tên bucket.

### 26.2. Không biến công cụ discovery thành hệ thống giám sát cá nhân quá mức

Quét mọi tài liệu, màn hình và clipboard của nhân viên có thể tự tạo rủi ro mới. Cần xác định **mục đích, thẩm quyền, giới hạn, minh bạch và biện pháp bảo vệ** cho chính hoạt động monitoring; ưu tiên metadata, cấu hình, schema và bằng chứng tổng hợp khi đủ.

## 27. CSPM, DSPM, DLP và data catalog: vai trò khác nhau

Các thuật ngữ thường dùng:

- **CSPM (Cloud Security Posture Management):** nhận diện sai lệch cấu hình cloud như region, replication, access hoặc public exposure.
- **DSPM (Data Security Posture Management):** tìm các kho dữ liệu, phân loại rủi ro, quyền và vị trí dữ liệu, tùy năng lực sản phẩm.
- **DLP (Data Loss Prevention):** phát hiện/ngăn một số hoạt động đưa thông tin nhạy cảm qua các kênh đã quản lý.
- **Data catalog/lineage:** mô tả dataset, chủ sở hữu, schema, nguồn–đích, transformation và quản trị.

Không công cụ nào mặc nhiên giải quyết toàn bộ **pháp lý, hợp đồng, chuyển quốc tế, DSAR và dữ liệu dẫn xuất**.

### 27.1. CSPM phát hiện gì?

Một policy có thể cảnh báo:

~~~text
resource.type = "backup_vault"
resource.region not_in approved_region_set
resource.contains_or_may_contain_personal_data = true
=> requires_triage
~~~

Điều này giúp tìm vi phạm **policy về vùng**, nhưng còn phải xác minh resource có dữ liệu cá nhân thật và điều kiện pháp lý nào áp dụng.

### 27.2. DSPM có thể phân loại field nhưng cần thận trọng

Một scan phát hiện trường **email** trong bản snapshot ở vùng B. Cần xem scanner đã truy cập dữ liệu bằng cách nào, dữ liệu scan có được lưu tại công cụ khác, có hỗ trợ dữ liệu nhạy cảm/free text không và **false negatives**. Không nên gửi raw dữ liệu tới một vendor discovery mới trước khi kiểm tra chính vendor đó.

### 27.3. DLP không thấy mọi sự kiện

DLP có thể phát hiện CSV chứa email trong kênh quản lý, nhưng bỏ qua encrypted archive, hash ID hoặc ứng dụng nội bộ gửi data dưới JSON không nhận diện. Đánh giá coverage theo **channel, file type, identification method, quyền và trạng thái**.

### 27.4. Data catalog không phản ánh mặc định mọi file

Một CSV tải xuống không đăng ký có thể ngoài catalog. Kết hợp **export gateways, access logs, người chịu trách nhiệm, retention và quản trị endpoint**.

## 28. Egress monitoring: khi dữ liệu đi ra đâu đó

**Egress** là đường truyền ra khỏi một ranh giới hệ thống được xác định. Giám sát đích đến có thể là tín hiệu cho bản sao mới, nhưng không phải mọi kết nối là transfer hoặc lưu trữ.

### 28.1. Theo dõi các thuộc tính

- Service/workload nguồn.
- Destination endpoint/pháp nhân đã nhận diện.
- Hành động: API, webhook, file transfer, SDK, sync.
- Resource/purpose/data contract ID.
- Trường dữ liệu hoặc nhóm dữ liệu từ synthetic tests/schema.
- Timestamp và tần suất.
- Số request/bytes ở mức phù hợp.
- Tenant/subject scope theo reference được bảo vệ.
- Trạng thái authorization và legal/contract review.
- Kết quả success/failure/queued.

### 28.2. Dùng allowlist theo mục đích, không chỉ allowlist domain

Cùng một domain vendor có thể có **email API** và **analytics endpoint**; một bên nhận chỉ được xử lý một tập trường cho một purpose. Policy nên xét **recipient, operation, fields, tenant, purpose và condition**, không chỉ hostname.

### 28.3. HTTPS làm giảm khả năng quan sát nội dung

Có thể kiểm tra payload tại **producer/gateway** hoặc môi trường test đã được ủy quyền, cùng metadata egress và vendor test workspace. Không cố bypass TLS hoặc certificate pinning của hệ thống ngoài phạm vi để lấy dữ liệu.

### 28.4. Không đồng nhất lỗi mạng với không có bản sao

Request có thể đến một proxy hoặc queue trước khi thất bại ở dịch vụ đích. Cần biết **điểm đã tiếp nhận**, log/retry và bản sao trung gian. “HTTP 500” không chứng minh dữ liệu chưa rời hệ thống.

## 29. Vendor attestation và việc tìm bản sao ngoài hạ tầng của mình

Ở processor/subprocessor, người quản lý thường không thể liệt kê trực tiếp mọi object. Cần một cơ chế **evidence yêu cầu cụ thể, được xem lại theo thay đổi và khả năng phản hồi**.

### 29.1. Mẫu câu hỏi bằng chứng

1. Dữ liệu của chúng tôi được xử lý ở những loại hệ thống nào?
2. Những vùng nào có operational storage, backup, log, support và DR?
3. Những pháp nhân/subprocessors nào có thể nhận hoặc truy cập dữ liệu?
4. Vendor tự bổ sung IP, user agent, request metadata hay content logs không?
5. Dữ liệu có thể được dùng cho mục đích phụ, bao gồm training/analytics riêng không?
6. TTL của từng lớp: raw request, delivery history, debug log, backup?
7. Khi nhận delete/restriction request, hệ thống nào được xử lý và khi nào?
8. Restore có tái kích hoạt dữ liệu đã xóa/hạn chế không?
9. Có báo cáo/kiểm toán nào bao phủ chính dịch vụ, khu vực và thời kỳ này?
10. Những thay đổi location/subprocessor được báo trước như thế nào?
11. Incident sẽ được thông báo/hỗ trợ theo cơ chế nào?
12. Có cách giới hạn location hoặc đổi service để không tạo bản copy ngoài scope không?

### 29.2. Không đồng nhất thiếu bằng chứng với chắc chắn có vi phạm

Nếu vendor chưa cung cấp thông tin về backup, trạng thái là **UNKNOWN/UNVERIFIED**. Có thể áp dụng cổng rủi ro dừng triển khai cho dữ liệu nhạy cảm cho tới khi đủ chứng cứ, nhưng không được tự tuyên bố “đã có bản copy trái luật” nếu chưa xác minh.

### 29.3. Khi bên nhận là controller độc lập

Tổ chức có thể không có quyền ra lệnh xóa mọi bản sao của controller khác; nghĩa vụ và dữ liệu được phép chuyển phụ thuộc luật và quan hệ xử lý. Theo dõi cần ghi **giới hạn kiểm soát, mục đích, kênh liên hệ và thông tin hỗ trợ quyền**, không hứa khả năng kiểm soát tuyệt đối.

## 30. Policy-as-code: ngăn tạo bản sao ngoài scope trước deploy

Một kiến trúc có thể đưa điều kiện privacy vào **IaC, deployment policy và data contracts**.

~~~mermaid
flowchart TD
    A[Change: storage/replica/vendor/SDK] --> B[Detect data-flow impact]
    B --> C[Data classification and scope]
    C --> D[Legal/privacy review when triggered]
    D --> E[Approved location/recipient contract]
    E --> F[Policy-as-code and test]
    F --> G{Mandatory gates pass?}
    G -->|No| H[Block, redesign or authorized exception]
    G -->|Yes| I[Deploy matching config/build]
    I --> J[Runtime drift monitoring]
    J --> K[Review change/incidents/rights]
~~~

### 30.1. Bất biến thiết kế

~~~text
for each proposed_copy:
    require source_data_product is known
    require purpose is known_and_reviewed
    require copy_type has owner_and_retention
    require entity_and_role are assessed
    require location satisfies approved_scope_or_valid_exception
    require recipient_and_fields within approved_contract
    require transfer_conditions_satisfied_when_applicable
    require rights_and_deletion_path_defined
    require monitoring_coverage_and_evidence
~~~

### 30.2. Cổng không thay người ra quyết định pháp lý

CI/CD có thể kiểm tra **region_allowlist, DPA ID, TIA approval reference hoặc change ticket**, nhưng một ID approval không bảo đảm kết luận của chuyên gia là đúng. Khi có thay đổi thực chất, phải review **necessity, luật, mục đích và rủi ro**.

### 30.3. Không phá tính sẵn sàng khi khóa replication

Nếu dự định chặn bản sao DR ngoài vùng, đội vận hành phải đánh giá **RPO/RTO, quyền của chủ thể, nghĩa vụ bảo toàn dữ liệu và phương án recovery khác**. Privacy by Design là tối thiểu hóa có đánh giá, không tắt backup tùy tiện làm mất dữ liệu cần bảo vệ.

## 31. Viết guardrails theo phân loại dữ liệu và mục đích

Một policy ví dụ:

~~~yaml
# Ví dụ đào tạo, chưa đủ để dùng như policy production.
policy_id: learner-data-copy-boundaries-v1
owner: data_protection_governance
data_product: learner_progress
classification: personal_learning_records
approved:
  primary_storage_locations:
    - region_a
  backup_storage_locations:
    - region_a
  recipients:
    - first_party_progress_service
  purposes:
    - resume_learning
  allowed_copy_types:
    - controlled_primary
    - managed_backup
  forbidden_exports:
    - unrestricted_personal_drive
    - unapproved_public_bucket
requirements:
  dataset_lineage: recorded
  approval_binding: required_before_new_destination
  retention: approved_per_copy_class
  rights_and_restore_reconciliation: required
  vendor_subprocessors: reviewed_when_applicable
  logging: no_raw_personal_payload
when_unknown:
  sensitive_copy: block_and_review
  ordinary_copy: follow_documented_risk_policy
change_triggers:
  - new_cloud_region
  - new_external_recipient
  - new_backup_mode
  - new_field_or_sensitive_category
  - new_ai_or_analytics_pipeline
  - new_remote_support_location
  - retention_or_restore_change
~~~

Các giá trị **region_a** chỉ là placeholder. Một enterprise có thể phê duyệt nhiều vùng với điều kiện khác nhau, không nên biến ví dụ thành một quy tắc “mọi dữ liệu chỉ được ở một nơi”.

### 31.1. Policy đối với metadata và dữ liệu chưa phân loại

Nếu một resource chưa được phân loại nhưng thuộc service xử lý hồ sơ cá nhân, không nên tự coi là “public”. Có thể dùng **inheritance từ data product/service, scan phù hợp và risk review** để xử lý unknown.

### 31.2. Bảo vệ control plane

Không chỉ chặn deploy mới; cần hạn chế **ai được sửa replication setting, backup destination, bucket policy, SaaS connector hoặc data export**. Một admin có quyền thay config trực tiếp có thể vượt CI nếu không có audit và policy enforcement độc lập.

## 32. Đối chiếu inventory bằng mã: copy reconciliation

Một data copy reconciler định kỳ hoặc theo sự kiện có thể so bản ghi đã duyệt với tài nguyên quan sát được.

### 32.1. Pseudocode mô hình

~~~javascript
// Pseudocode minh họa, không kết nối cloud hay đọc dữ liệu thật.
async function reconcileCopies(approvedScopes, observedResources) {
  const results = [];

  for (const item of observedResources) {
    const classification = classifyCopyFromTrustedMetadata(item);
    const scope = findApprovedScope(approvedScopes, classification.dataProductId);

    if (!scope) {
      results.push({
        copyRef: item.safeResourceRef,
        result: "REVIEW",
        reason: "NO_APPROVED_DATA_PRODUCT_SCOPE"
      });
      continue;
    }

    const reasons = [];
    if (!scope.locations.includes(item.storageRegion)) {
      reasons.push("UNAPPROVED_STORAGE_LOCATION");
    }
    if (!scope.recipients.includes(item.recipientRef)) {
      reasons.push("UNAPPROVED_RECIPIENT");
    }
    if (!scope.copyTypes.includes(item.copyType)) {
      reasons.push("UNAPPROVED_COPY_TYPE");
    }
    if (item.retentionWindowExceeds(scope.retentionPolicy)) {
      reasons.push("RETENTION_SCOPE_DRIFT");
    }

    results.push({
      copyRef: item.safeResourceRef,
      dataProductRef: classification.dataProductId,
      result: reasons.length ? "TRIAGE_REQUIRED" : "PASS_OBSERVED_SCOPE",
      reasons,
      evidence: item.sanitizedEvidenceRef
    });
  }
  return results;
}
~~~

### 32.2. Những gì pseudocode cố tình không làm

Nó **không tự suy** một resource có PII từ tên bucket, không quyết định tính hợp pháp một transfer, không xóa snapshot, không thay đổi legal approval. Cần metadata/classification đáng tin và workflow chuyên môn.

### 32.3. Tránh “rỗng = PASS”

Nếu cloud API không trả resource do thiếu quyền hoặc lỗi mạng, kết quả phải là **COVERAGE_GAP/UNKNOWN**, không được tự coi “không tìm thấy bản sao”.

### 32.4. Giữ tính tái lập

Ghi **thời điểm, region/account scope, IAM quyền quét, catalog version, policy version, logic tool và số resource chưa kiểm được**. Một lượt scan PASS chỉ có nghĩa trong phạm vi quan sát đó.

## 33. Event-driven discovery: thay đổi nào phải phát cảnh báo?

Những sự kiện đáng quan tâm:

- Tạo hoặc sửa backup/replication rule.
- Tạo snapshot hoặc share snapshot sang account khác.
- Đổi bucket replication, ACL hoặc lifecycle.
- Kích hoạt cross-region database replica.
- Thêm storage location hoặc cloud project mới.
- Bật ETL sink hoặc data warehouse export.
- Thêm API egress destination hoặc webhook.
- Cập nhật SDK có direct-to-vendor.
- Thêm subprocessor hoặc đổi khu vực lưu/support.
- Bật session replay hoặc raw payload logging.
- Thay AI model endpoint, lưu prompt hoặc training setting.
- Thêm export user role hoặc cấp quyền bulk download.
- Tạo restore/test clone từ production.
- Thay retention, delete policy hoặc legal hold.
- Phát sinh incident/cross-tenant disclosure.
- DSAR xóa thất bại ở một source/subprocessor.
- Thay key policy làm tăng plaintext access.

### 33.1. Event không thay định kỳ reconciliation

Cấu hình có thể thay qua đường không phát event hoặc người giám sát có thể mất tín hiệu. Cần **scheduled inventory comparison** và **event-driven alerts**, ghi độ bao phủ.

### 33.2. Không làm dashboard ngập cảnh báo

Phân loại theo **bản sao có dữ liệu cá nhân không, tác động, độ nhạy, phạm vi, thời gian, khả năng kiểm soát và hợp đồng**. Resource tạm không chứa PII khác một public snapshot chứa hồ sơ trẻ em.

## 34. Đo “data-copy footprint” thay vì chỉ đếm tài nguyên

Số lượng bản sao là một chỉ số hữu ích nhưng **chưa đủ**. Một copy chứa 10.000 hồ sơ nhạy cảm có thể rủi ro hơn 50 file telemetry không chứa định danh.

### 34.1. Các chỉ số tham khảo

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Số copy groups của một data product | Bề rộng sao chép | Không thể hiện độ nhạy |
| Số vùng/quốc gia lưu được xác nhận | Geographic footprint | Không tự là transfer pháp lý |
| Số pháp nhân và subprocessor có thể nhận | Recipient footprint | Không thể hiện scope fields |
| Số copy groups với unknown location | Blind spot | Không phải chắc chắn vi phạm |
| Tỷ lệ bản sao có owner và purpose | Governance coverage | Owner có thể chưa kiểm thực tế |
| Tỷ lệ có retention/restore plan | Lifecycle coverage | Policy có thể chưa thực thi |
| Tỷ lệ copy với dữ liệu nhạy cảm | Privacy impact | Classification có sai số |
| Tần suất export và event share | Hoạt động tái tạo bản sao | Không cần lưu raw nội dung |
| Thời gian phát hiện location drift | Monitoring performance | Cần tính theo risk |
| Thời gian khắc phục copy ngoài scope | Response efficiency | Đừng ưu tiên nhanh hơn đúng luật |
| Số bản sao có quyền truy cập rộng | Attack/access surface | Xem principal và purpose |
| Số quyền/xóa không được phản ánh ở downstream | Rights debt | Có thể chứa ngoại lệ hợp lệ |

### 34.2. Không dùng footprint để tối ưu mù quáng

Có thể cần backup nhiều vùng để bảo đảm an toàn hệ thống và tránh mất dữ liệu. Mục tiêu không phải **số bản sao bằng một**, mà là **số bản sao và phạm vi vừa đủ, có điều kiện, quyền, retention và bằng chứng**.

## 35. Retention, TTL và backup lifecycle của bản sao

Một bản sao ngoài phạm vi có thể tồn tại vì retention không được cấu hình hoặc được cấu hình khác nơi nguồn.

### 35.1. Phân biệt ba thời gian

- **Collection/creation time:** lúc copy được tạo.
- **Usable processing window:** khoảng nó được phép dùng cho mục đích.
- **Storage retention window:** khoảng dữ liệu được giữ theo policy/nghĩa vụ.

Một bản backup có thể tồn tại để DR trong thời hạn có đánh giá nhưng **không được dùng cho analytics/marketing**. Quyền truy cập backup cần khác truy cập dữ liệu vận hành.

### 35.2. Các dạng retention drift

- Snapshot cũ không được xóa sau migration.
- Object versioning giữ bản trước.
- Log storage tự nâng TTL.
- Vendor giữ email delivery records lâu hơn hợp đồng.
- Backup copy job chuyển data sang bucket khác với retention riêng.
- Data warehouse append-only giữ event vô hạn.
- Debug file được download và không có cleanup.
- Staging clone hết dự án nhưng vẫn mở.
- AI prompt logs còn theo cấu hình mặc định.
- Queue dead-letter không có TTL.

### 35.3. Thiết kế lifecycle theo copy class

~~~yaml
copy_class: learner_progress_managed_backup
purpose: disaster_recovery
retention: from_approved_backup_policy
access:
  interactive_query: prohibited_by_default
  restore: authorized_operation_only
locations:
  allowed: from_approved_scope
recovery:
  deletion_reconciliation: required_before_reexposure
  restriction_reconciliation: required
  audit: minimal_metadata
delete:
  expiration: enforce_and_verify
  exceptions: documented_legal_or_operational_basis_if_valid
owners:
  - backup_platform
  - privacy_governance
~~~

### 35.4. Không xóa bừa dữ liệu cần bảo toàn

Một phát hiện “backup ở vùng sai” cần cân nhắc **an toàn hệ thống, khả năng khôi phục, sự cố đang điều tra hoặc nghĩa vụ giữ hợp lệ**. Khi cần, **ngừng replication mới, hạn chế quyền, cách ly** và lập phương án chuyển/xóa an toàn sau đánh giá.

## 36. Restore: khi bản sao cũ làm sống lại dữ liệu đã xóa

Một trong những vấn đề khó nhất là **khôi phục từ snapshot có trạng thái cũ**. Nếu dữ liệu chủ thể đã được xóa hoặc hạn chế theo quyền, restore có thể tái xuất hiện dữ liệu trước đó.

### 36.1. Luồng cần thiết

~~~mermaid
flowchart TD
    A[Snapshot cũ] --> B[Restore vào môi trường cách ly]
    B --> C[Đồng bộ deletion/restriction ledger]
    C --> D[Áp quy tắc quyền, retention, consent/purpose]
    D --> E[Kiểm tra bản ghi đã xóa/hạn chế]
    E --> F{Được phép đưa vào phục vụ?}
    F -->|Không| G[Remediate/reconcile]
    F -->|Có| H[Reopen dữ liệu đúng scope]
    G --> E
    H --> I[Audit + kiểm tra downstream]
~~~

### 36.2. Trách nhiệm với môi trường restore thử nghiệm

Một bản snapshot được restore vào staging với quyền developer quá rộng có thể là bản sao ngoài scope mới. Cần **kế hoạch test bằng synthetic data khi có thể, cô lập môi trường, hạn thời gian, IAM và cleanup**.

### 36.3. Không có một công thức xóa “mọi backup ngay khi có yêu cầu”

Quyền xóa, ngoại lệ, khả năng khôi phục và nghĩa vụ theo luật cần đánh giá cụ thể. Một chính sách có thể đặt **hạn backup và đảm bảo không tái dùng bản dữ liệu đã bị xóa** trong thời gian chờ, nếu phù hợp luật; không được hứa chính sách phổ quát không có căn cứ.

## 37. Phối hợp DSAR và quyền của chủ thể với đồ thị bản sao

Một yêu cầu truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý theo luật có thể yêu cầu biết dữ liệu đã đi tới đâu.

### 37.1. Những câu hỏi hệ thống phải trả

- Subject được định danh bằng những ID nào trong từng source/copy?
- Bản sao nào chứa dữ liệu hoặc suy diễn liên quan?
- Bản sao nào đang active và bản nào chỉ được giữ cho backup/retention?
- Các processor/subprocessors nào cần hỗ trợ?
- Có dữ liệu về người thứ ba cần bảo vệ không?
- Quyền đang yêu cầu áp dụng những nguồn/hoạt động nào?
- Có ngoại lệ hoặc nghĩa vụ lưu giữ hợp lệ nào?
- Cách chứng minh kết quả và giữ thông tin xác minh tối thiểu?
- Có rủi ro khôi phục dữ liệu đã bị hạn chế không?

### 37.2. Mẫu trạng thái theo copy

~~~text
subject_case: DSAR-SYNTHETIC-041
source_primary: COMPLETED
analytics_warehouse: COMPLETED
email_processor: ACKNOWLEDGED_PENDING_EXECUTION
error_tracker: NEEDS_SCOPE_REVIEW
backup_snapshot: GOVERNED_BY_RESTORE_AND_RETENTION_POLICY
search_index: COMPLETED
AI_feature_store: PENDING_LEGAL_AND_TECHNICAL_REVIEW
overall_status: NOT_YET_CLOSED
~~~

### 37.3. Không đóng case khi chỉ gửi yêu cầu tới vendor

**Requested** khác **executed**, và **executed** khác **verified**. Cần event/state rõ, owner và thời hạn theo nghĩa vụ đang áp dụng.

### 37.4. Tránh đẩy quá nhiều thông tin định danh sang vendor

Không gửi ảnh giấy tờ cá nhân cho tất cả processors để họ tìm hồ sơ. Dùng **subject mapping/ID tối thiểu theo kênh bảo vệ** và chỉ dẫn phù hợp.

## 38. Khi bản sao bị phát hiện ngoài phạm vi: triage và containment

Không phải mọi copy drift đều cần hành động giống nhau. Cần sớm xác định **mức độ xử lý đã xảy ra và khả năng gây hại**.

### 38.1. Quy trình triage

~~~mermaid
flowchart TD
    A[Phát hiện copy/access ngoài scope] --> B[Đóng băng bằng chứng tối thiểu]
    B --> C[Phân loại storage, access, transmission, inferred]
    C --> D[Kiểm chứng dữ liệu, subject, bên nhận, region, thời gian]
    D --> E[Đánh giá approved/expected/observed]
    E --> F[Privacy/legal/security xem điều kiện và tác động]
    F --> G{Cần ngăn rủi ro tức thời?}
    G -->|Có| H[Contain: restrict, revoke, pause, isolate]
    G -->|Không| I[Remediation theo risk priority]
    H --> I
    I --> J[Xử lý copies và hậu duệ, vendor coordination]
    J --> K[Verify + prevent recurrence]
    K --> L[Close hoặc exception có giới hạn]
~~~

### 38.2. Các biện pháp containment có thể gồm

- Tạm ngừng replication/copy job mới.
- Hạn chế IAM hoặc khóa export action.
- Thu hồi signed link/credential.
- Cách ly snapshot/bucket khỏi quyền truy cập không cần.
- Chặn destination chưa được duyệt.
- Dừng SDK/event stream tùy chọn ngoài điều kiện.
- Yêu cầu bên nhận hạn chế sử dụng khi phù hợp.
- Ngăn restore/replay làm phát sinh copy mới.

### 38.3. Không xóa chứng cứ mất kiểm soát

Nếu có sự cố bảo vệ dữ liệu hoặc nghĩa vụ giữ chứng cứ, cần bảo toàn thông tin cần thiết qua kênh bảo vệ. Phân biệt **bằng chứng kỹ thuật an toàn** với **copy dữ liệu cá nhân thừa**; không in toàn bộ raw profile vào incident report.

### 38.4. Chặn cấu hình không thu hồi dữ liệu đã copy

Sửa replication rule chỉ ngăn bản mới. Phải xem **những bản hiện có, quyền truy cập đã xảy ra, bên nhận có giữ dữ liệu hay không, bản sao downstream và khả năng xử lý hợp lệ**.

## 39. Drift, policy violation và personal data breach: ba khái niệm khác nhau

Một copy ngoài phạm vi là dấu hiệu cần đánh giá, nhưng không nên luôn kết luận đã xảy ra vi phạm dữ liệu cá nhân theo nghĩa pháp luật.

| Hiện tượng | Ví dụ | Cần kết luận thêm |
| --- | --- | --- |
| **Policy drift** | Backup ở region chưa nằm trong policy nội bộ | Có dữ liệu cá nhân? Điều kiện pháp lý? Ai có quyền? |
| **Data processing non-compliance** | Chia sẻ cho vendor ngoài mục đích/căn cứ được đánh giá | Nghĩa vụ pháp lý và tác động cụ thể |
| **Personal data breach** | Bị truy cập/tiết lộ bất hợp pháp hoặc các sự kiện an toàn thuộc định nghĩa pháp lý áp dụng | Dữ liệu, người bị ảnh hưởng, rủi ro và nghĩa vụ thông báo |
| **Security misconfiguration without observed data** | Public bucket chưa chứa dataset nào | Khắc phục điểm yếu và xác minh không có dữ liệu |
| **Unknown exposure** | Không biết ai truy cập snapshot ngoài scope | Điều tra quyền, logs và giới hạn bằng chứng |

### 39.1. Không dùng chữ “đã leak” khi chỉ có nghi ngờ region

Một resource tag sai có thể là false positive. Ghi **SUSPECTED** và bằng chứng đang thiếu. Nhưng khi khả năng rủi ro cao, có thể cần containment trước kết luận cuối cùng.

### 39.2. Không dùng “chưa có hacker” để kết luận không có vấn đề

Dữ liệu được gửi cho một vendor ngoài mục đích, tồn tại ở backup không được duyệt hoặc bị nhân viên nội bộ truy cập trái thẩm quyền vẫn có thể ảnh hưởng quyền riêng tư và nghĩa vụ xử lý, dù không có hacker bên ngoài.

## 40. Consent, purpose và dữ liệu đã copy ra ngoài

Một tập dữ liệu ban đầu được xử lý cho mục đích A có thể bị copy sang một service dùng cho mục đích B.

### 40.1. Các điều kiện phải được tách

- Quyền/điều kiện xử lý **dữ liệu nguồn**.
- Quyền/điều kiện **chuyển hoặc làm sẵn có cho bên nhận**.
- Quyền/điều kiện **sử dụng tại bên nhận**.
- Nghĩa vụ **retention, xóa, hạn chế và quyền của chủ thể**.
- Cơ chế chuyển quốc tế khi hoạt động thuộc phạm vi luật.

Một trạng thái **analytics_consent=true** không tự cho phép sao toàn bộ profile sang nhà cung cấp AI để đào tạo model chung.

### 40.2. Rút lựa chọn không làm bản cũ biến mất ngay

Việc rút consent có thể ảnh hưởng các hoạt động phụ thuộc vào consent trong tương lai theo luật, nhưng cần đánh giá **dữ liệu đã xử lý trước, bản sao ở vendor, nghĩa vụ giữ, quyền xóa/hạn chế và trạng thái queue**. Không xây UI hứa mọi bản sao bị xóa tức thời nếu không có hệ thống thực hiện tương ứng.

### 40.3. Purpose tag phải gắn với quyền xử lý thật

Không cho một service tự khai **purpose=security** để copy dữ liệu sang vùng khác trái policy. Purpose cần nguồn authority, workflow và phê duyệt phù hợp, không chỉ một chuỗi do client truyền.

## 41. Transfer Impact Assessment, PIA và DPIA: kết nối thế nào?

**TIA**, **PIA** và **DPIA** không đồng nghĩa:

- **TIA/transfer assessment:** khi cần theo cơ chế chuyển quốc tế đang áp dụng, đánh giá điều kiện tại bên nhận, khuôn khổ chuyển, rủi ro và biện pháp bảo vệ liên quan.
- **PIA:** đánh giá rộng hơn về tác động tới quyền riêng tư, mức cần thiết và tương xứng của hoạt động xử lý.
- **DPIA theo GDPR Điều 35:** cần thực hiện khi hoạt động thuộc trường hợp có khả năng dẫn đến rủi ro cao đối với quyền và tự do cá nhân, theo luật áp dụng.

### 41.1. Một bản copy ngoài vùng có thể cần nhiều đánh giá

Ví dụ snapshot chứa dữ liệu sức khỏe của học viên được đặt tại một bên xử lý mới ở nước thứ ba. Cần xem:

1. Bản copy có cần cho DR không?
2. Bên nhận và vai trò thực tế là gì?
3. Điều kiện transfer và safeguards nào áp dụng?
4. Có subprocessor, remote access hoặc plaintext risk?
5. Có ảnh hưởng người học nhạy cảm/trẻ em không?
6. Có phương án sao lưu ở phạm vi khác hoặc dữ liệu tối thiểu hơn?
7. Có thể xử lý/xóa/khôi phục và thực hiện quyền?
8. Nếu không đáp ứng điều kiện, phải dừng/đổi thiết kế ra sao?

### 41.2. Không coi SCC/DPA như một mảnh ghép tự giải quyết mọi thứ

Một hợp đồng hoặc cơ chế chuyển là phần quan trọng nhưng không thay **purpose limitation, field minimization, khả năng thực thi controls, security, DSAR và bằng chứng về bản sao thực**.

### 41.3. Không tự suy DPIA luôn bắt buộc khi có backup ở nước ngoài

Nghĩa vụ DPIA dựa trên **bản chất hoạt động và ngưỡng rủi ro** trong luật áp dụng, không chỉ vì thấy một chữ “cross-border”. Tuy nhiên, dữ liệu nhạy cảm/giám sát diện rộng/AI và nhiều bên nhận có thể là trigger cần đánh giá kỹ.

## 42. Risk register cho bản sao ngoài phạm vi

| ID | Kịch bản | Hậu quả có thể có | Kiểm soát và owner |
| --- | --- | --- | --- |
| CR-01 | Backup dữ liệu trẻ em sang vùng chưa đánh giá | Không rõ quyền/điều kiện, tiếp cận ngoài kỳ vọng | Cloud region gate + legal review, platform owner |
| CR-02 | Vendor logs raw health_note | Bên phụ thấy thông tin nhạy cảm | Source logging contract, engineering/vendor owner |
| CR-03 | Support nhân viên tải CSV sang máy ngoài quản lý | Rò rỉ hoặc chuyển tiếp khó kiểm soát | JIT/export restrictions, support/security |
| CR-04 | AI provider lưu prompt chứa nhiều hồ sơ | Dùng thứ cấp, suy diễn và khó xóa | Prompt minimization + vendor terms, AI/privacy |
| CR-05 | Restore snapshot khôi phục tài khoản phải xóa | Vi phạm quyền/hạn chế và tái chia sẻ | Restore reconciliation, backup/data owner |
| CR-06 | Object versioning giữ file sau purge | Bản sao tồn tại quá lịch | Version-aware lifecycle, storage owner |
| CR-07 | CDN cache lẫn tenant | Người dùng B thấy hồ sơ A | Cache isolation, web/security |
| CR-08 | CDC sao thêm cột nhạy cảm mới | Mở rộng chia sẻ không chủ đích | Schema allowlist and CI, data engineering |
| CR-09 | Vendor thêm subprocessor/region mới | Chuỗi/transfer vượt review | Change notification/approval, vendor governance |
| CR-10 | DSAR chỉ xử lý primary DB | Bản copy khác không được xử lý | Copy graph rights orchestration, privacy/data |
| CR-11 | Queue replay event sau mục đích thay đổi | Tiếp tục dùng dữ liệu ngoài điều kiện | Consumer purpose gate, event owner |
| CR-12 | Encryption key bị chia sẻ quá rộng | Bản mã có thể bị giải mã trái quyền | Key IAM/JIT/SoD, security |
| CR-13 | Staging clone từ production không có owner | Dữ liệu mở cho dev quá rộng | Synthetic data/gate/TTL, engineering |
| CR-14 | Egress monitoring thiếu direct SDK | Bản sao vendor bị bỏ qua | Client SDK inventory tests, mobile/web |
| CR-15 | Region tag sai gây false positive | Tốn nguồn lực và có thể xóa nhầm dữ liệu cần | Evidence-based triage, platform/privacy |

### 42.1. Severity dựa trên hậu quả với con người

Xem **loại dữ liệu, số chủ thể, trẻ em/nhạy cảm, khả năng truy cập và giải mã, thời gian tồn tại, số bên nhận, khả năng thu hồi, mục đích và hậu quả** như kỳ thị, tiết lộ đời sống riêng tư hoặc mất quyền kiểm soát.

### 42.2. Rủi ro còn lại cần owner

Khi một bản backup ngoại vùng được tiếp tục hợp lệ vì có cơ chế và biện pháp phù hợp, ghi **kết luận, điều kiện, thời hạn review, kiểm soát còn hiệu lực, rủi ro còn lại và người có thẩm quyền quyết định**. Không biến “approved” thành bỏ giám sát.

## 43. RACI và trách nhiệm vận hành

| Hoạt động | Privacy/legal | Data/product owner | Cloud/platform | Security/IAM | Vendor owner | QA/data engineering |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và data scope | C/R theo vai trò | **A/R** | C | C | C | C |
| Chọn vùng/backup cần thiết | C | A | **R** | C | C | C |
| Transfer/legal assessment | **R/C** | A theo thẩm quyền | C | C | C | I |
| Tạo/duy trì copy inventory | C | **A** | **R** | C | R | R |
| Kiểm tra cloud replication | C | I | **R** | R | C | C |
| Xác minh vendor location/subprocessors | C | A | C | C | **R** | I |
| Egress/SDK/ETL tests | C | A | R | R | C | **R** |
| Xử lý DSAR/xóa | **R/C** | A theo scope | R | C | R | R |
| Triage drift/incident | **R/C** | A theo quyết định | R | **R** | R | R |
| Sửa policy/deploy | C | A | **R** | R | C | R |
| Offboarding vendor | C | A | R | R | **R** | C |
| Audit evidence và review | R/C | A | R | R | R | R/C |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Đây là phân vai gợi ý cho một workflow nội bộ, không thay **trách nhiệm pháp lý của controller/processor và cơ quan có thẩm quyền**.

### 43.1. Owner phải bao phủ bản copy bị bỏ sót

Nếu không nhóm nào chịu trách nhiệm **log vendor hoặc staging snapshots**, “ngoài phạm vi” dễ tồn tại mãi. Gán owner cho **data product, destination/copy class, technical control và rights/incident follow-up**.

### 43.2. Không biến DPO thành người phải tự cấu hình mọi bucket

Privacy/legal/DPO phù hợp đưa đánh giá/tư vấn/giám sát theo nhiệm vụ; cloud/platform thực thi kỹ thuật; data/business owner quyết định trong thẩm quyền; independent review quan trọng khi rủi ro cao.

## 44. Evidence package: chứng minh những gì đã kiểm

Một gói bằng chứng cho copy tracking nên có:

- Copy/data-product ID, lineage, loại dữ liệu và mục đích.
- Approved scope và policy/contract version.
- Observed resource/configuration/destination.
- Storage/processing/support location đã xác minh.
- Role/entity/recipient và subprocessor chain.
- Hệ thống và thời điểm quan sát.
- Scan scope, quyền truy cập và data source của scanner.
- Quyết định in-scope/out-of-scope/unknown với lý do.
- Hành động containment và remediation.
- Bằng chứng về copies cũ và downstream.
- Rights/retention/restore checks khi liên quan.
- Kết luận pháp lý/TIA/PIA/DPIA khi cần.
- Người thực hiện, approver và risk owner.
- Giới hạn quan sát và next review trigger.

### 44.1. Không yêu cầu giữ raw hồ sơ để chứng minh tồn tại

Một bản ghi có thể chỉ cần **resource ID, region, snapshot timestamp, số object, classification, field names và sanitized config evidence**. Khi cần mở một bản ghi thật, phải có thẩm quyền và biện pháp bảo vệ thích hợp, không nhân bản ra evidence store.

### 44.2. Cách viết kết luận có trách nhiệm

**Thiếu:** “Không tồn tại dữ liệu ở nước ngoài.”

**Tốt hơn:** “Trong các cloud accounts A/B và vendor records C được kiểm ngày D, không thấy snapshot ở ngoài allowlist; đường local export và sub-subprocessor backup chưa được xác minh đầy đủ.”

**Có chứng cứ mạnh hơn:** “Đối chiếu account, DB, backup vault, egress và vendor assurances cho data product X tại build/config Y không phát hiện copy ngoài scope đã phê duyệt; các khoảng trống quan sát được nêu riêng.”

### 44.3. Báo cáo unknown coverage

Ghi **nơi không có API quan sát, nhà cung cấp chưa trả lời, vùng không thuộc quyền quét, file local không có endpoint manager hoặc dữ liệu dẫn xuất chưa phân loại**. Một dashboard không nêu unknown có thể tạo cảm giác an toàn giả.

## 45. KPI và dashboard giám sát bản sao

Một dashboard tốt hỗ trợ **quyết định khắc phục**, không chỉ hiển thị số đèn xanh.

| Chỉ số | Định nghĩa vận hành | Hành động nếu lệch |
| --- | --- | --- |
| Số confirmed out-of-scope copies | Bản copy đã xác minh ngoài điều kiện duyệt | Ưu tiên containment và legal/privacy triage |
| Số suspected copies | Tín hiệu chưa đủ chứng minh | Điều tra và nâng độ tin cậy |
| Tỷ lệ data products có copy graph | Coverage theo danh mục dữ liệu | Bổ sung owner, lineage |
| Tỷ lệ copies biết location và recipient | Visibility | Xác minh unknown destinations |
| Tuổi của findings chưa khắc phục | Rủi ro tồn đọng | Escalation theo severity |
| Số new replication destinations | Drift detection | Trigger review và gate |
| Số subprocessor/location changes chưa xem | Vendor management | Không tự cho production activation |
| Tỷ lệ backups có retention và restore plan | Lifecycle | Thiết kế/kiểm thử restore |
| Tỷ lệ delete/restriction được phản ánh downstream | Rights effectiveness | Sửa adapter/workflow |
| Thời gian containment | Responsiveness | Diễn tập và sửa quy trình |
| Số field ngoài data contract tới vendor | Data over-sharing | Sửa source/gateway |
| Số tài khoản có export quyền rộng | Copy creation surface | Least privilege/JIT |
| Tỷ lệ scan thất bại/coverage gaps | Confidence | Cải thiện quyền và telemetry |
| Tỷ lệ exception quá hạn | Governance debt | Review hoặc dừng luồng |
| Số vùng copy trong footprint | Geographic footprint | So nhu cầu DR và approvals |

### 45.1. Đặt ngưỡng theo rủi ro chứ không tự gán phổ quát

Có thể coi một **public snapshot dữ liệu nhạy cảm** là cần containment ngay, trong khi một unknown region tag của resource trống có thể điều tra theo quy trình thường. Đừng đưa ra “mọi finding đóng trong 24 giờ” như nghĩa vụ pháp lý chung nếu luật/hợp đồng không quy định.

### 45.2. Giám sát không nên tạo bản sao mới ngoài scope

Một pipeline monitoring xuất tất cả raw data đến SIEM vùng khác để phát hiện out-of-scope copies là **tự tạo vấn đề cần xử lý**. Dùng metadata, control results, classification và evidence tối thiểu trong phạm vi được đánh giá.

## 46. Ma trận kiểm thử theo đường tạo bản sao

| Test ID | Tình huống | Điểm quan sát | Kỳ vọng |
| --- | --- | --- | --- |
| CPY-01 | Deploy DB replica ở region chưa duyệt | IaC/cloud inventory | Block hoặc risk review trước activation |
| CPY-02 | Enable cross-region backup | Backup policy/vault | Detect region và copy lineage |
| CPY-03 | Tạo snapshot thủ công | Cloud API/audit | Record copy_id, owner, TTL, location |
| CPY-04 | Share snapshot cho account ngoài | IAM/snapshot policy | Deny nếu không có scope phê duyệt |
| CPY-05 | Tạo staging clone từ production | Database inventory | Kiểm tra PII, environment, hạn tồn tại |
| CPY-06 | CDC thêm field health_note | Stream schema/warehouse | Không tự replicate trường chưa duyệt |
| CPY-07 | App ghi raw request vào log | APM egress | Phát hiện/loại dữ liệu thừa tại nguồn |
| CPY-08 | Vendor thay log retention | Vendor config/notification | Trigger review và update inventory |
| CPY-09 | Browser SDK gửi direct-to-vendor | Web/mobile network | Detect destination/payload/conditions |
| CPY-10 | Queue consumer chuyển tới region mới | Topic/consumer config | Review destination và data contract |
| CPY-11 | Dead-letter queue không có TTL | Queue inventory | Phát hiện retention gap |
| CPY-12 | CSV tải xuống thiết bị thử được quản lý | Export/endpoints | Detect/control copy theo chính sách |
| CPY-13 | GraphQL trả full nested object | API response | Projection/field policy |
| CPY-14 | CDN cache response cá nhân | CDN/browser test | Không lưu/trả ngoài scope |
| CPY-15 | AI RAG gửi tài liệu tenant B | Retrieval/model payload | Chặn trước prompt |
| CPY-16 | AI provider thay location | Vendor review | Không tự xem là đã được duyệt |
| CPY-17 | Một subprocessor mới được thêm | Vendor contract register | Authorization/notice/flow-down khi áp dụng |
| CPY-18 | Remote support từ địa điểm chưa đánh giá | IAM logs | Classify access, không tự kết luận storage |
| CPY-19 | Vendor key bị dùng để export nhiều tenant | Vendor API/audit | Access/tenant scope enforced |
| CPY-20 | Subject X yêu cầu xóa theo luật | Copy graph/DSAR | Các nguồn liên quan được xử lý đúng trạng thái |
| CPY-21 | Restore snapshot trước khi xóa X | Restore test | Reconcile trước khi phục vụ dữ liệu |
| CPY-22 | Offboard email provider | Egress/credentials/vendor | Không luồng mới, bản cũ được xử lý |
| CPY-23 | Egress scan thiếu quyền với account mới | Coverage monitor | UNKNOWN/FAIL COVERAGE, không PASS |
| CPY-24 | Gia hạn legal hold hợp lệ | Rights/retention policy | Giới hạn use/access, không xóa bừa |
| CPY-25 | Bản copy mã hóa ở region khác | Backup/KMS/contract | Ghi copy, key và transfer review |
| CPY-26 | Error tracker gửi request body qua proxy | Producer/vendor ingress | Không bị che bởi collector downstream |
| CPY-27 | Metrics dùng email làm label | Metrics storage | Chặn dữ liệu định danh thừa |
| CPY-28 | Một bản export chứa hidden sheet | File inspection | Không có dữ liệu ngoài được phép |
| CPY-29 | Drift được sửa nhưng snapshot cũ còn | Cloud inventory | Không đóng finding sai |
| CPY-30 | Controller thay điều kiện vùng theo hợp đồng | Policy/version check | Áp đúng scope từng controller |

### 46.1. Tài khoản và dữ liệu thử

Tạo **hai tenant giả**, vài hồ sơ giả dạng thông tin cá nhân, một marker free-text và một snapshot mẫu không chứa người thật. Không tự tạo/copy hồ sơ sản xuất sang vùng chưa duyệt chỉ để test rằng guardrail có chặn không.

### 46.2. Test một đường không chứng minh mọi đường

Nếu web network sạch nhưng server backup vẫn copy sang region khác, overall PASS là sai. Báo cáo nên ghi **những layers đã chạy, kết quả từng layer, blockers và unknown**.

## 47. Given–When–Then cho điều kiện copy scope

### 47.1. Không tạo bản sao ở vùng chưa duyệt

~~~gherkin
Feature: Personal-data copies follow approved destination scope

Scenario: Infrastructure requests an unapproved backup region
  Given learner_progress is classified as personal data
  And the current approved storage scope contains only region_a
  When an IaC change requests backup replication to region_b
  Then the deployment is blocked or routed to the required review
  And no real learner data is copied to region_b by that change
  And the policy finding contains a sanitized configuration diff
~~~

### 47.2. Khi xóa rồi restore dữ liệu

~~~gherkin
Scenario: Restoring an old snapshot does not reintroduce deleted records
  Given a synthetic learner subject had an approved deletion outcome
  And a backup snapshot predates that outcome
  When the recovery process restores the snapshot to an isolated environment
  Then deletion and restriction state is reconciled before production access
  And the removed subject data is not re-exposed contrary to the rules
  And the recovery evidence records the policy and snapshot versions
~~~

### 47.3. Vendor được thêm vào chuỗi ngoài contract

~~~gherkin
Scenario: A new subprocessor is not silently activated
  Given the processor contract has an approved subprocessor scope
  And the proposed monitoring vendor is not in that scope
  When an integration requests sending personal-data logs to the vendor
  Then the required authorization and legal/contract checks run
  And the egress route remains disabled until mandatory conditions pass
  And the change history identifies the recipient and reason
~~~

### 47.4. Unknown telemetry coverage

~~~gherkin
Scenario: A failed discovery scan cannot be recorded as no copies
  Given the cloud scanner lacks read access to a new backup account
  When the scheduled reconciliation runs
  Then the affected scope is marked UNKNOWN_COVERAGE
  And the report does not assert that no external copies exist
  And an owner receives a remediation task for scan access or alternate evidence
~~~

## 48. Case study: EduOrbit phát hiện bản sao xuyên vùng

### 48.1. Bối cảnh giả định

Nền tảng **EduOrbit** hỗ trợ nhiều trường và doanh nghiệp. Tài khoản, tiến độ, kết quả học, hỗ trợ tiếp cận, ticket và chatbot đều tạo dữ liệu cá nhân. Đội cloud đã chọn **region A** cho hệ thống chính. Hợp đồng với một số trường quy định **phạm vi lưu/điểm nhận và cơ chế thông báo thay đổi** cần được kiểm tra riêng.

Các thành phần:

- Primary relational DB và object storage tại region A.
- Read replica để báo cáo.
- Backup/DR và snapshots.
- Error tracker SaaS.
- Analytics warehouse.
- AI provider cho chatbot.
- Email vendor và subprocessor vận chuyển thư.
- CDN và file export qua cổng quản trị.
- DSAR/retention orchestrator.

### 48.2. Phát hiện trong đợt kiểm tra

| ID | Bản sao/đường | Observed | Vì sao cần đánh giá |
| --- | --- | --- | --- |
| EO-01 | Database snapshots | Có một số snapshot ở region B | Ngoài danh sách region storage đã duyệt cho dataset này |
| EO-02 | Crash tracker | Raw form text trong error payload tới vendor | Nội dung nhạy cảm và bản sao ngoài contract |
| EO-03 | Analytics warehouse | Nhận full clickstream và stable user ID | Mục đích/retention/linkability vượt thiết kế |
| EO-04 | AI prompts | Full chat history được gửi qua model API | Context quá rộng và bên nhận/retention chưa rõ |
| EO-05 | BI exports | CSV được tải vào máy cá nhân chưa quản lý | Khó truy vết bản sao và quyền tải |
| EO-06 | CDN | Cache API response học viên trong một số trường hợp | Có thể lộ chéo subject và edge storage |
| EO-07 | Subprocessor change | Email vendor thêm storage partner | Thay chuỗi nhận và nghĩa vụ review |
| EO-08 | Backup restore | Test restore tạo clone ở project dùng chung | Dữ liệu production sang môi trường sai quyền |
| EO-09 | DSAR | Workflow chỉ xóa primary DB | Dữ liệu còn ở warehouse, index, vendor |
| EO-10 | IAM | Support vendor ở location C có quyền admin | Khả năng truy cập ngoài scope, không tự chứng minh có copy lưu tại C |

### 48.3. Bước 1: lập danh mục và phân loại

Gắn copy_id theo từng loại, owner, dữ liệu có thể chứa, locations, pháp nhân, purpose, quyền, retention, mức tin cậy và evidence. Với EO-10 tách **remote-access observation** khỏi **physical copy**.

### 48.4. Bước 2: nối lineage

~~~mermaid
flowchart TD
    A[(Learner primary - A)] --> B[(Snapshot - B)]
    A --> C[Events]
    C --> D[(Analytics warehouse)]
    D --> E[BI local exports]
    A --> F[App error/log]
    F --> G[Crash tracker vendor]
    A --> H[Chat/RAG]
    H --> I[AI model API]
    A --> J[Transactional email]
    J --> K[Email subprocessor]
    A --> L[Restore into test project]
    A --> M[CDN response]
~~~

### 48.5. Bước 3: xác nhận sự thật và xử lý unknown

- EO-01: lấy backup policy, snapshot object inventory, key policy và region; không dùng tên bucket.
- EO-02: test crash với dữ liệu giả, xem field paths tại producer và vendor test workspace.
- EO-03: so actual event contract với mục đích, sampling, retention.
- EO-04: đo prompt/context trong test, hỏi logs/training/location của vendor.
- EO-05: xem audit export, endpoint quản lý được phép, không tự kết luận mọi file vẫn tồn tại.
- EO-06: test hai tenant giả, cache headers/keys và vị trí lưu được provider xác nhận.
- EO-07: cập nhật subprocessor và authorization/change workflow.
- EO-08: xem restore case, scope, cleanup và quyền truy cập.
- EO-09: kiểm tra rights adapters/backup reconciliation.
- EO-10: review support role, JIT, audit, origin và downloads.

### 48.6. Bước 4: lựa chọn biện pháp

**EO-01:** Dừng tạo bản sao mới ở B nếu phù hợp và an toàn, đánh giá pháp lý/hợp đồng, chuyển hoặc xử lý snapshot cũ bằng cách vẫn giữ khả năng khôi phục hợp lệ.

**EO-02:** Ngắt raw request body logging tại nguồn, đánh giá dữ liệu đã tới vendor/log/backup, xử lý theo điều kiện và kiểm thử crash mới.

**EO-03:** Giới hạn event schema, tần suất, định danh và quyền warehouse, không dùng clickstream rộng chỉ vì đã có.

**EO-04:** Authorization trước retrieval, context tối thiểu, xem model provider terms, retention và mục đích training.

**EO-05:** Giới hạn export permissions, dùng secure portal, field/row projection, TTL và endpoint management phù hợp.

**EO-06:** Cấu hình response caching, subject/tenant isolation và purge theo rủi ro, không public-cache hồ sơ.

**EO-07:** Điều phối vendor legal/privacy, thông báo/ủy quyền theo mô hình áp dụng trước thay đổi.

**EO-08:** Tránh clone production không cần, cô lập restore, TTL và test deletion state.

**EO-09:** Mở rộng data copy graph và xử lý quyền, trạng thái **requested/verified** riêng.

**EO-10:** Chuyển admin support sang JIT/case-scoped access, điều tra logs và phân biệt access với persisted copy.

### 48.7. Go/no-go

Không cho phép một luồng mới có dữ liệu cá nhân hoạt động nếu **điều kiện bắt buộc về bên nhận/chuyển dữ liệu chưa đạt**, hoặc control đang gửi dữ liệu nhạy cảm ngoài contract một cách không kiểm soát. Nhưng không tự “xóa toàn bộ backup” khi chưa có phương án phục hồi và đánh giá nghĩa vụ. Quyết định cần có **owner, bằng chứng, impact, quyền và kế hoạch xử lý**.

### 48.8. Tiêu chí chứng minh khắc phục

1. Không có snapshot mới ngoài vùng chưa được duyệt trong test/config đã kiểm.
2. Các snapshot cũ được inventory và xử lý theo quyết định.
3. Error tracker không tiếp nhận dữ liệu nhạy cảm ngoài contract qua những đường thử.
4. Warehouse/AI không nhận field hoặc subject ngoài scope được duyệt.
5. File export và CDN có authorization/retention phù hợp.
6. Subprocessor change được điều phối theo điều kiện.
7. Restore không làm sống lại dữ liệu phải xóa/hạn chế trái quy tắc.
8. Monitoring có coverage map và alerts.
9. Chủ thể dữ liệu có thể được hỗ trợ theo luật qua các copies liên quan.
10. Phần chưa xác minh được ghi rõ và có người chịu trách nhiệm.

## 49. Case phụ: nhân viên tải bản sao khi đi công tác

Một nhân viên được quyền xem danh sách người học cho một nhiệm vụ, nhưng đã tải toàn bộ CSV về laptop khi đang làm việc từ một nước khác.

### 49.1. Điều cần điều tra

- Nhân viên có quyền **bulk export** hay chỉ quyền xem?
- CSV chứa những trường, người học và tenant nào?
- Thiết bị thuộc quản lý/được mã hóa không?
- File nằm trong thư mục đồng bộ hoặc được chia sẻ tiếp?
- Có bản sao bền vững ở địa điểm khác hay chỉ tạm?
- Dữ liệu có cần xuất để hoàn thành nhiệm vụ không?
- Có vi phạm ranh giới hợp đồng/nội bộ hoặc điều kiện luật không?
- Có cần containment, xử lý sự cố hay thông báo?
- Bản sao đã được xóa/hạn chế đúng và có evidence?
- Control nào cần sửa để tránh tái diễn?

### 49.2. Không kết luận chỉ từ địa chỉ đăng nhập

IP cho biết một tín hiệu về vị trí truy cập, không tự chứng minh file còn lưu ở đó. Dựa trên **download event, endpoint status, quản trị tài khoản, audit và trao đổi hợp lệ** để kết luận đúng.

### 49.3. Giảm nhu cầu download

Có thể cho nhân viên xem trạng thái cần trong **portal có scope, session expiry, JIT và không hỗ trợ export tùy tiện**, hoặc dùng báo cáo tổng hợp không chứa toàn bộ hồ sơ cá nhân.

## 50. Case phụ: AI provider thay vùng lưu prompt logs

Một nhà cung cấp model thông báo prompt logs sẽ được quản lý bởi dịch vụ mới và lưu ở vùng khác. Đội app cho rằng “không có dữ liệu cá nhân trong prompt” vì không gửi email.

### 50.1. Những dữ kiện cần kiểm tra

- Prompt có free text, tài liệu riêng, ID, tên hoặc ngữ cảnh cá nhân?
- Embedding và kết quả suy diễn có liên kết chủ thể không?
- Bên nhận mới là processor/subprocessor hay role khác?
- Region của request, logs, backups và support là gì?
- Dữ liệu đã gửi trước đây còn trong phạm vi nào?
- Cấu hình training và retention có thay?
- Hợp đồng, thông báo, transfer assessment và quyền có cần cập nhật?
- Có thể **không lưu prompt logs** hoặc dùng phương án nội bộ/ít dữ liệu hơn?
- Hệ thống có thể trì hoãn rollout cho tenant chưa đủ điều kiện?

### 50.2. Không chỉ xóa email khỏi prompt

Một câu hỏi tự do như **“Tôi đang học trong lớp hỗ trợ bệnh lý X”** có thể là dữ liệu nhạy cảm dù không có ID rõ. Kiểm tra nội dung, liên kết account và tính cần thiết.

## 51. Checklist triển khai chương trình theo dõi bản sao

### A. Phạm vi và pháp lý

- [ ] Đã định nghĩa dữ liệu/subject/tenant/purpose theo data product.
- [ ] Có danh sách vùng lưu, bên nhận, remote access và điều kiện cho từng luồng.
- [ ] Đã phân biệt approved technical scope và legal transfer scope.
- [ ] Có role assessment controller/processor/subprocessor.
- [ ] Các điều kiện chuyển dữ liệu liên quan được xem theo luật hiện hành.
- [ ] Có data minimization và legal/contract review theo thay đổi.
- [ ] Có PIA/DPIA/TIA khi điều kiện áp dụng.
- [ ] Có trách nhiệm minh bạch và quyền của chủ thể trong scope.

### B. Discovery và inventory

- [ ] Các data products có owner và data classification.
- [ ] Có copy graph với parent–child lineage.
- [ ] Có primary, replica, backup/snapshot và PITR.
- [ ] Có object versions, queues, dead-letter và caches.
- [ ] Có logs, metrics, traces và crash reports.
- [ ] Có CDN, browser/mobile cache khi liên quan.
- [ ] Có exports, local files và BI/warehouse.
- [ ] Có AI prompts, outputs, embeddings, feature stores.
- [ ] Có vendor/subprocessor và các bản copy họ xác nhận.
- [ ] Có lưu, xử lý, support/remote access và key custody locations.
- [ ] Có trạng thái observed/attested/inferred/unknown.
- [ ] Có scan coverage, owner và last verified.

### C. Prevention và monitoring

- [ ] Region/replication guardrails được liên kết với dữ liệu.
- [ ] Egress allowlists có purpose và recipient scope.
- [ ] Field/row-level contracts được thực thi trước chia sẻ.
- [ ] New SDK/vendor/subprocessor/location được trigger review.
- [ ] Có test mạng, queue, restore và vendor ingress theo scope.
- [ ] Có policy-as-code và CI/CD release gates.
- [ ] Runtime cloud/data/egress reconciliation không fail-open.
- [ ] Cảnh báo có severity/owner/triage flow.
- [ ] Monitoring không nhân bản raw PII ngoài mục đích.
- [ ] Có quyền truy cập/JIT, security audit và SoD khi cần.

### D. Lifecycle, quyền và sự cố

- [ ] Mỗi copy class có retention/TTL và quyền truy cập.
- [ ] Có return/delete vendor và backup/restore plan.
- [ ] Có DSAR source-to-copy mapping theo luật.
- [ ] Có deletion/restriction reconciliation khi restore.
- [ ] Có sự khác biệt requested/executed/verified.
- [ ] Có incident triage phân biệt copy drift và breach.
- [ ] Có containment không phá chứng cứ hoặc DR tùy tiện.
- [ ] Có remediation cho bản cũ, bản con và bên nhận.
- [ ] Có ngoại lệ có hạn/owner, không dùng để trái luật.
- [ ] Có closure evidence và ghi rõ unknown/limitations.

## 52. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “DB chính ở vùng A nên mọi dữ liệu đều ở A.” | Snapshot, logs, warehouse, CDN và vendor có thể ở nơi khác. |
| “Không có export CSV nên không có bản sao ngoài biên giới.” | Replication, API, SaaS, remote access và AI vẫn cần đánh giá. |
| “Một kết nối tới IP nước khác chắc chắn là lưu dữ liệu tại đó.” | Network route/IP không tự chứng minh persisted storage. |
| “Remote access luôn là một bản backup ngoài nước.” | Access/availability và physical copy là hai quan sát khác. |
| “Không nhìn thấy file ngoài nước nghĩa là không có.” | Coverage có thể thiếu; ghi UNKNOWN thay vì PASS. |
| “Dữ liệu mã hóa không cần inventory hoặc transfer review.” | Bản mã, key custody và xử lý vẫn cần đánh giá. |
| “Hash ID là dữ liệu vô danh.” | Hash ổn định vẫn có thể liên kết/tái nhận dạng. |
| “Bản aggregate luôn không có dữ liệu cá nhân.” | Nhóm nhỏ hoặc thông tin bổ trợ có thể suy ra người. |
| “Một vendor có SOC 2 thì khỏi xem nơi backup.” | Chứng nhận có scope, không thay data flow và quyền. |
| “Chỉ cần xem cloud region dropdown.” | Có support, backup, subprocessor và service-specific behavior. |
| “Không có request từ browser là không chuyển dữ liệu.” | Server-to-server và background queues có thể xử lý. |
| “HTTP lỗi thì bên nhận chắc chắn chưa thấy payload.” | Proxy/collector có thể đã tiếp nhận và log. |
| “Tắt replication tự xóa mọi snapshot cũ.” | Phải inventory và xử lý những bản đã tạo. |
| “Xóa primary DB là mọi bản sao biến mất.” | Backups, caches, indexes, vendor và exports có vòng đời riêng. |
| “Restore từ backup không liên quan quyền xóa.” | Có thể tái đưa dữ liệu đã xóa/hạn chế vào phục vụ. |
| “Có SCC thì không cần xem transfer impact, dữ liệu hay bảo vệ.” | Phải đánh giá cơ chế và bối cảnh áp dụng. |
| “GDPR Chương V là quy định chung cho mọi quốc gia.” | Mỗi hệ thống pháp luật có điều kiện riêng. |
| “Có policy allowlist nhưng admin vẫn copy được thì đã an toàn.” | Runtime enforcement và quyền sửa policy phải được kiểm. |
| “Mọi copy ngoài policy = breach phải báo ngay mọi người.” | Cần đánh giá sự kiện, tác động và ngưỡng luật áp dụng. |
| “Không có hacker thì bản sao ngoài scope vô hại.” | Sai mục đích, bên nhận và quyền vẫn có thể gây hại. |
| “Bản copy trong môi trường test luôn là dữ liệu giả.” | Có thể là production clone/dump. |
| “Dữ liệu không chứa email thì không còn cá nhân.” | URL, ID, khóa học, hành vi và suy diễn vẫn có thể liên quan cá nhân. |
| “Có ticket xóa là đã xóa.” | Requested, executed và verified khác nhau. |
| “DPO duyệt một lần là đủ cho mọi vùng/vendor mới.” | Cần trigger đánh giá lại theo thay đổi và vai trò. |
| “KPI copy count càng thấp càng tốt.” | Backup/DR hợp lệ có thể cần nhiều bản sao. |
| “Để phát hiện dữ liệu thừa nên copy mọi raw request sang SIEM.” | Monitoring phải có giới hạn và không tạo PII copies mới. |
| “Trang subprocessor list luôn phản ánh mọi cấu hình runtime.” | Cần đối chiếu contract, vendor assurance và đường thực. |
| “Một token của vendor dùng mọi tenant là tiện và ổn.” | Phải xem scope, least privilege và cross-tenant risk. |
| “Dữ liệu ở quốc gia A nhưng kỹ sư nước B chỉ xem, không cần đánh giá.” | Remote access là hoạt động cần phân loại theo luật, quyền và rủi ro. |
| “Đã có copy graph là xong.” | Graph cần đối chiếu với thực tế, ownership, retention và kiểm thử. |

## 53. Câu hỏi tự kiểm tra

**Câu 1.** Database nằm trong region đã duyệt nhưng snapshot ở vùng khác. Có phải dữ liệu chỉ ở primary region?

**Gợi ý:** Không. Inventory phải bao gồm snapshot và điều kiện nơi lưu của nó.

**Câu 2.** Một nhân viên ở nước ngoài truy cập portal nhưng không có dấu hiệu download. Có thể khẳng định đã tạo bản sao file ở nước ngoài không?

**Gợi ý:** Không. Phân biệt remote access/availability và persisted copy, đồng thời đánh giá các nghĩa vụ liên quan.

**Câu 3.** Khi cloud scan thiếu quyền đối với một account, số bản sao phát hiện là 0. Có thể báo PASS không?

**Gợi ý:** Không. Phải ghi UNKNOWN/COVERAGE_GAP.

**Câu 4.** Vì sao một bản encrypted backup vẫn cần được quản lý?

**Gợi ý:** Nó có location, owner, key custody, retention, khả năng restore và nghĩa vụ chuyển/xử lý tiềm năng.

**Câu 5.** Bản sao bên vendor chỉ chứa hashed_email và device_id. Có thể coi ẩn danh chắc chắn không?

**Gợi ý:** Không. Có thể liên kết qua ID, dictionary hoặc dữ liệu bổ trợ.

**Câu 6.** Sửa cấu hình để không tạo snapshot mới ở B có đủ để đóng finding không?

**Gợi ý:** Không nếu bản snapshot cũ còn; cần xử lý và kiểm chứng.

**Câu 7.** Tại sao data lineage quan trọng cho DSAR?

**Gợi ý:** Biết nơi tạo hậu duệ/bản sao để xác định nguồn liên quan theo quyền và điều kiện.

**Câu 8.** Khi restore snapshot từ trước khi một tài khoản được xóa, cần điều gì?

**Gợi ý:** Reconciliation deletion/restriction state trước khi dữ liệu được phục vụ lại.

**Câu 9.** Một IP geolocation cho thấy bên nhận ở nước C. Đã chứng minh storage at rest tại C chưa?

**Gợi ý:** Chưa. Cần vendor/service/config evidence.

**Câu 10.** Dữ liệu đi từ EEA tới processor ở nước thứ ba có thể cần cơ chế nào?

**Gợi ý:** Đánh giá điều kiện Chương V GDPR như adequacy/safeguards phù hợp, không kết luận từ địa lý duy nhất.

**Câu 11.** Vì sao một luật chuyển quốc tế của nước A không tự thay luật nước B?

**Gợi ý:** Mỗi luật có scope, định nghĩa, điều kiện và nghĩa vụ riêng.

**Câu 12.** Error tracker đã loại health_note khỏi dashboard nhưng trước đó raw request được ghi ở proxy. Có phải không có bản sao thừa?

**Gợi ý:** Chưa. Cần kiểm tra điểm ingress, proxy logs và downstream copies.

**Câu 13.** Một vendor thêm subprocessor backup nhưng vẫn dùng cùng hostname. Có cần review không?

**Gợi ý:** Có thể. Pháp nhân, data flow, location và authorization/contract có thể thay đổi dù hostname giữ nguyên.

**Câu 14.** Một snapshot chứa thông tin trẻ em bị public-read. Độ ưu tiên dựa trên những yếu tố nào?

**Gợi ý:** Độ nhạy, số chủ thể, quyền, khả năng đã truy cập, thời lượng, hậu quả, khả năng containment và nghĩa vụ.

**Câu 15.** Monitoring phát hiện 10 bản sao mới nhưng tất cả đều được phê duyệt cho DR. Có phải chỉ số tăng là thất bại privacy?

**Gợi ý:** Không; cần đánh giá necessity, protection, location, retention và quyền.

**Câu 16.** AI vector index có cần trong bản đồ copy dù không chứa email?

**Gợi ý:** Có thể có, nếu embedding/metadata vẫn liên quan hoặc cho phép suy ra cá nhân.

**Câu 17.** Vì sao cổng chặn egress chỉ theo hostname có thể chưa đủ?

**Gợi ý:** Cùng vendor có nhiều mục đích, endpoint/field và tenant scope.

**Câu 18.** Một việc xóa đã được vendor xác nhận “acknowledged”. Đã verified chưa?

**Gợi ý:** Chưa. Phải phân biệt trạng thái xử lý và bằng chứng thực thi.

**Câu 19.** Khi phát hiện bản copy ở vùng ngoài policy nhưng chưa xác định có dữ liệu cá nhân, có thể kết luận ngay vi phạm pháp luật không?

**Gợi ý:** Không. Cần kiểm chứng dữ liệu, hoạt động, bên nhận, cơ chế và luật.

**Câu 20.** Tại sao cần xét máy nhân viên, CDN và file export khi bài tập đặt trong chương chuyển dữ liệu xuyên biên giới?

**Gợi ý:** Những đường đó có thể tạo bản sao hoặc khả năng tiếp cận ngoài ranh giới cloud đã phê duyệt, kể cả khi không có ETL chính thức.

## 54. Bài tập tổng hợp: dựng hệ thống CopyWatch cho nền tảng GlobalLearn

**Bối cảnh giả định:** **GlobalLearn** là nền tảng học trực tuyến nhiều tenant. Dữ liệu gồm hồ sơ học viên, email, tiến độ, bài nộp, điểm, ghi chú hỗ trợ tiếp cận, chat và tương tác AI. Một số controller/khách hàng có điều kiện về nơi lưu và bên nhận trong hợp đồng. Nền tảng dùng:

1. Primary database tại **region A**.
2. Cross-region read replica tùy chọn.
3. Backup vault và disaster recovery service.
4. Cloud object storage cho tài liệu nộp.
5. CDN và web/mobile offline cache.
6. Queue, dead-letter và streaming analytics.
7. Warehouse/BI với scheduled CSV reports.
8. Email/SMS processor và subprocessor.
9. APM/error tracker SaaS.
10. AI model provider và vector store.
11. Support portal, remote access và contractor.
12. CI/testing infrastructure, nơi đôi khi restore snapshot.
13. Endpoint của nhân viên và collaboration drive.
14. DSAR, retention và incident orchestration.

### Hiện trạng đáng nghi

- Cloud inventory cho thấy backup vault ở region B, nhưng policy chỉ ghi region A cho hồ sơ học viên.
- Một nhân viên tạo bản DB dump để debug rồi lưu lên drive cá nhân.
- Error tracker lưu request body chứa free text.
- Một queue trễ replay event analytics vào warehouse sau khi người dùng thay lựa chọn.
- AI provider giữ prompt logs theo cấu hình chưa được xem.
- CDN có cache của response hồ sơ dưới key không phân biệt tenant.
- Vendor email thêm subprocessor và thay vị trí support.
- Warehouse copy thêm field mới sau một cập nhật schema.
- DSAR chỉ xóa primary database.
- Một test restore đã tạo clone sản xuất trong project dùng chung.
- Security chỉ có dashboard egress mạng, không có snapshot inventory.
- Privacy chỉ có DPA danh sách nhà cung cấp, không có lineage/copy IDs.
- Một số khách hàng có scope khác nhau nhưng phần mềm hiện dùng allowlist vùng toàn cục.

### Nhiệm vụ

1. **Định nghĩa “ngoài phạm vi”** theo purpose, fields, subjects, tenants, recipients, locations, retention, actions và legal/contract conditions.
2. **Phân biệt transfer/access/copy:** Liệt kê những luồng chỉ thấy quyền truy cập, những luồng có bản sao vật lý và những luồng chưa đủ bằng chứng.
3. **Lập data products:** Tối thiểu hồ sơ, tiến độ, support, analytics và AI.
4. **Vẽ copy graph:** Gồm source, replicas, snapshots, logs, queue, BI, model provider, vendor và local exports.
5. **Tạo inventory:** Ít nhất 15 copy groups, kèm owner, location, data class, lineage, confidence, retention và trạng thái.
6. **Phân loại pháp lý:** Giải thích vì sao data residency policy và chuyển quốc tế theo luật không đồng nhất.
7. **Review bên nhận:** Phân biệt controller/processor/subprocessor và location/access trong mỗi luồng.
8. **Chọn discovery signals:** Cloud APIs, IaC, DB catalog, egress, field-level tests, vendor assurance, endpoint và IAM logs.
9. **Thiết kế confidence labels:** observed, attested, inferred, unknown; cách xử lý false positive/false negative.
10. **Guardrail:** Viết policy chặn cross-region replica/copy job mới ngoài scope được phê duyệt.
11. **Per-tenant scope:** Một controller A có thể có vùng khác với controller B; không dùng approval toàn cục.
12. **Field minimization:** Với email/APM/AI, tạo schema cho các trường cần và trường cấm.
13. **Lineage trace:** Khi log chứa health_note, truy ra vendor và các bản sao downstream có thể liên quan.
14. **Backup lifecycle:** Xác định retention, versioning, key custody và khả năng khôi phục.
15. **Restore drill:** Chứng minh xóa/hạn chế được áp lại trước khi mở hệ thống từ snapshot cũ.
16. **DSAR:** Lập case với trạng thái từng nguồn requested/executed/verified và ngoại lệ nếu có.
17. **Change review:** Thiết kế trigger khi có vendor/subprocessor/region/SDK/AI thay đổi.
18. **CI/CD:** Lập cổng build/config matching với approved location/recipient/field contracts.
19. **Monitoring:** Chọn tối thiểu mười chỉ số phản ánh rủi ro và độ bao phủ.
20. **Incident triage:** Xử lý public snapshot và một vendor log chứa PII theo mức ảnh hưởng khác nhau.
21. **Data subject impact:** Nêu ít nhất năm kịch bản tổn hại cụ thể.
22. **Legal assessment:** Phác luồng TIA/PIA/DPIA khi điều kiện phát sinh, không tự đặt một cơ chế chung.
23. **RACI:** Phân vai cloud, engineering, data owner, vendor owner, privacy/legal và security.
24. **Testing:** Viết ít nhất 20 ca, bao gồm unknown scanner coverage, stale queue, CDN, SDK, backup và vendor.
25. **Evidence:** Đề xuất report có phiên bản policy, resource IDs, dữ liệu giả, scope, limitations, owner và closure.
26. **Go/no-go:** Nêu rõ điều kiện không được triển khai hoặc phải tạm ngưng luồng.
27. **Exit plan:** Khi thay email/AI vendor, cách thu hồi service token và xử lý bản sao cũ?
28. **Reflection:** Tại sao giảm dữ liệu ở nguồn giúp giảm số copy và nghĩa vụ quản trị?

### Sản phẩm bàn giao gợi ý

- **Một copy graph** bằng Mermaid, bao gồm các cấp sao chép.
- **Một YAML approved scope** có version, owner và điều kiện.
- **Một data copy register** có ít nhất 15 dòng minh họa.
- **Một bảng approved/expected/observed** cho mười tình huống.
- **Một risk register** có severity theo tác động con người.
- **Một checklist CI/CD** và bài test có synthetic accounts.
- **Một mẫu DSAR/deletion reconciliation** qua backup/vendor.
- **Một incident response playbook** và phương án xử lý snapshot cũ.
- **Một bảng coverage gaps** với người chịu trách nhiệm.
- **Một quyết định Go/No-go** được giải thích bằng bằng chứng và phạm vi.

### Tiêu chí đạt

Bài làm cần chỉ rõ **bản sao nào đã xác minh, bản sao nào chỉ suy đoán, data subject nào có thể liên quan, nó được tạo từ đâu, bên nhận nào, vị trí nào, mục đích nào, retention ra sao và khi nào phải xử lý quyền hay sự cố**. Không được kết luận “không có dữ liệu ở nước ngoài” chỉ từ primary database region, không đồng nhất remote access với persisted copy và không tự coi một DPA/SCC/cấu hình mã hóa là toàn bộ bảo đảm. Các phương án phải ưu tiên **không sao chép hoặc giảm dữ liệu ngay tại nguồn**, có khả năng phát hiện drift và kiểm chứng khắc phục bản sao đã tồn tại.

## 55. Ghi nhớ

**Theo dõi bản sao ở ngoài phạm vi** là năng lực kết nối **data discovery, data lineage, privacy scope, transfer assessment, access governance và data lifecycle**. Muốn quản lý được dữ liệu xuyên biên giới, trước hết phải biết **những bản thể dữ liệu nào hiện có và có thể phát sinh** trong database, replica, backup, cache, queue, logs, export, cloud, AI và các vendor/subprocessor.

Hãy xác định **phạm vi được duyệt** theo nhiều chiều: mục đích, nhóm dữ liệu, chủ thể/tenant, bên nhận, vị trí lưu/xử lý/truy cập, hành động, thời hạn và điều kiện luật/hợp đồng. Đối chiếu **approved–expected–observed**; ghi rõ bằng chứng **observed, attested, inferred hay unknown**; kiểm tra cả các đường trực tiếp và gián tiếp. **Không suy rằng mọi truy cập từ nước ngoài tạo bản sao lưu, cũng không suy rằng không có file export là không có chuyển dữ liệu.**

Khi phát hiện bản sao ngoài scope, cần **xác minh, giảm rủi ro kịp thời, đánh giá pháp lý và tác động, xử lý cả bản cũ lẫn các bản hậu duệ, kiểm thử restore/DSAR, cập nhật chính sách và giám sát tái diễn**. Không dùng một cú nhấp “delete”, một hợp đồng hay một dashboard xanh để thay bằng chứng thực tế.

**Đích đến không phải hứa dữ liệu “chỉ ở một nơi”, mà là có khả năng chứng minh dữ liệu cá nhân được lưu, chuyển, truy cập và sao chép trong những phạm vi được phép, cần thiết và có trách nhiệm — ngay cả khi hạ tầng, nhà cung cấp hoặc quyền của chủ thể thay đổi.**


