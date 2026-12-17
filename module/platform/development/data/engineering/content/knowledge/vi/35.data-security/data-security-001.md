# Xác định ranh giới tin cậy và mô hình đe dọa của nền tảng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **tài sản cần bảo vệ**, tác nhân, luồng dữ liệu và các **ranh giới tin cậy (trust boundaries)** trong một nền tảng dữ liệu.
2. Phân biệt ranh giới mạng, định danh, quyền hạn, vùng dữ liệu, môi trường chạy, tenant và vùng quản trị; giải thích vì sao một kết nối nội bộ vẫn có thể là đường vượt ranh giới tin cậy.
3. Vẽ **data-flow diagram (DFD)** cho pipeline batch/stream từ ingestion đến lakehouse, dbt/Spark và BI; đánh dấu rõ điểm dữ liệu hoặc quyền điều khiển đi qua các miền tin cậy khác nhau.
4. Xây dựng mô hình đe dọa theo phương pháp **STRIDE**, mô tả đường tấn công, điều kiện tiên quyết, tác động và biện pháp phòng ngừa/phát hiện.
5. Ưu tiên rủi ro, giao chủ sở hữu, xác định bằng chứng kiểm soát và tích hợp việc rà soát mô hình đe dọa vào quy trình DataOps.
6. Áp dụng phương pháp cho một tình huống giả định, lập bảng ranh giới, kịch bản đe dọa và kế hoạch xác minh.

Trong module **DATA_ENGINEERING**, người học thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng pipeline theo lô hoặc thời gian thực, điều phối tác vụ, bảo đảm chất lượng, theo dõi lineage và vận hành với **dbt, Spark** cùng các công cụ **DataOps**. Bảo mật không chỉ nằm ở nơi lưu dữ liệu: một pipeline an toàn cần xem xét **ai tạo ra dữ liệu, ai có thể thay đổi mã chạy, danh tính nào đọc/ghi từng vùng, dữ liệu đi qua đâu và bằng chứng nào cho thấy kiểm soát thật sự được áp dụng**.

## 1. Khái niệm nền tảng

### 1.1. Tin cậy có điều kiện, không đồng nghĩa “ở trong mạng nội bộ”

**Ranh giới tin cậy (trust boundary)** là nơi một yêu cầu, danh tính, dữ liệu hoặc quyền điều khiển đi từ một miền có giả định an toàn này sang miền có giả định an toàn khác. Khi vượt ranh giới, hệ thống nhận cần **xác minh lại những điều không được phép mặc định tin tưởng**: danh tính, quyền, nguồn gốc, định dạng, tính toàn vẹn, phạm vi và độ nhạy cảm.

Ví dụ, tệp CSV do đối tác gửi vào vùng landing chưa đáng tin như bảng Gold đã được kiểm thử. Một notebook của nhà phân tích dù nằm cùng mạng công ty cũng không mặc nhiên có quyền truy cập khóa mã hóa hoặc dữ liệu cá nhân gốc. Tương tự, request gửi qua HTTPS đã được mã hóa trên đường truyền nhưng **không vì thế được phép ghi vào bất kỳ bảng nào**.

Các khái niệm cần tách:

| Khái niệm | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Asset** | Dữ liệu, mã, credential, tài nguyên hay khả năng vận hành cần bảo vệ | Mất hoặc bị sửa tài sản này gây thiệt hại gì? |
| **Threat actor** | Tác nhân có thể gây sự cố, cố ý hoặc vô tình | Đối tác bị chiếm tài khoản, người dùng nội bộ, workload lỗi? |
| **Entry point** | Điểm tác nhân có thể đưa dữ liệu/lệnh/yêu cầu vào | API, bucket upload, Kafka topic, CI/CD, notebook? |
| **Trust zone** | Nhóm thành phần cùng giả định và chính sách tin cậy | Internet, landing, compute, curated, BI, control plane |
| **Trust boundary** | Điểm vượt giữa các zone hoặc mức đặc quyền | Từ tài khoản đối tác sang dịch vụ ingestion |
| **Attack surface** | Những điểm có thể bị tác động trái phép | Endpoint, thư viện, IAM role, object path, query engine |
| **Threat** | Khả năng một thuộc tính an toàn bị xâm hại | Đọc trái phép PII, sửa số liệu, làm gián đoạn pipeline |
| **Control** | Cơ chế giảm xác suất/tác động hoặc tăng khả năng phát hiện | Xác thực, least privilege, kiểm chứng chữ ký, audit log |
| **Residual risk** | Rủi ro còn lại sau kiểm soát | Đối tác hợp lệ vẫn có thể gửi dữ liệu sai có chủ ý |

**Trust zone không tự động sinh bảo mật**. Cần gắn zone với chính sách có thể thực thi: cơ chế xác thực, quyền trên tài nguyên, chính sách mạng, mã hóa, kiểm tra dữ liệu và ghi log. Vẽ một đường ranh trên sơ đồ mà không chỉ ra kiểm soát tại điểm vượt là chưa hoàn thành mô hình đe dọa.

### 1.2. Những thuộc tính cần bảo vệ

| Thuộc tính | Trong nền tảng dữ liệu | Ví dụ thất bại |
| --- | --- | --- |
| **Confidentiality – bí mật** | Chỉ chủ thể được phép mới đọc dữ liệu, bí mật, metadata nhạy cảm | Notebook đọc được PII của tenant khác |
| **Integrity – toàn vẹn** | Dữ liệu, mã và kết quả không bị sửa trái phép hoặc ngoài ý muốn | File landing bị thay sau khi được kiểm chứng |
| **Availability – sẵn sàng** | Ingestion, tính toán và truy vấn hoạt động trong giới hạn đã cam kết | Job Spark chiếm hết tài nguyên, làm nghẽn pipeline |
| **Authenticity – xác thực nguồn** | Biết nguồn gửi dữ liệu và nguồn tạo yêu cầu | Credential đối tác bị lạm dụng để gửi bản ghi giả |
| **Accountability – truy cứu** | Có thể gắn hành động với danh tính/lần chạy và bằng chứng phù hợp | Job ghi đè bảng nhưng không tìm được run ID |
| **Privacy – quyền riêng tư** | Thu thập, dùng, giữ và chia sẻ dữ liệu phù hợp mục đích đã duyệt | Dữ liệu cá nhân từ Bronze bị đưa vào BI rộng rãi |

Mô hình đe dọa phải xét cả **data plane** (dữ liệu đi vào, được xử lý và được phục vụ) lẫn **control plane** (IAM, cấu hình, CI/CD, orchestrator, secrets, policy, catalog). Nếu quyền điều khiển bị chiếm, kẻ tấn công có thể sửa logic dbt/Spark hoặc lịch chạy mà không cần khai thác trực tiếp bảng dữ liệu.

## 2. Bước đầu tiên: xác định phạm vi và tài sản

Trước khi vẽ sơ đồ, ghi rõ hệ thống nào đang phân tích, bao gồm cả những phụ thuộc do nhóm khác quản lý. Một mẫu phạm vi ngắn:

> Phân tích luồng nạp dữ liệu yêu cầu đặt thuê từ đối tác và sự kiện nội bộ vào lakehouse, biến đổi Bronze → Silver → Gold bằng Spark/dbt, điều phối bằng scheduler, phân phối cho dashboard. Bao gồm IAM, CI/CD, object storage, catalog và logs liên quan. Không đánh giá bảo mật hệ thống ERP của đối tác; chỉ đánh giá hợp đồng giao tiếp và giả định về dữ liệu đến từ ERP đó.

Đối với hệ thống ví dụ, lập **asset inventory**:

| Asset | Giá trị/mức nhạy cảm | Rủi ro đáng chú ý | Chủ sở hữu giả định |
| --- | --- | --- | --- |
| Thông tin người thuê và định danh khách hàng | PII, mức cao | Rò rỉ, kết hợp lại danh tính | Domain Customer + Security |
| Dữ liệu sự kiện đặt thuê | Nhạy cảm nghiệp vụ | Bị sửa trạng thái, tạo bản ghi giả | Domain Booking |
| Bảng Gold / chỉ số BI | Ảnh hưởng ra quyết định | Sai lệch số liệu, sửa định nghĩa | Data Product Owner |
| Secret, token, service-account identity | Đặc quyền hệ thống | Mở rộng quyền đọc/ghi nhiều dataset | Platform/Security |
| Code dbt/Spark, artifact và dependency | Điều khiển phép biến đổi | Mã độc trong build hoặc sửa logic | Data Engineering |
| Catalog, lineage, audit log | Bằng chứng quản trị | Xóa dấu vết, suy lộ cấu trúc dữ liệu | Platform/Security |
| Compute, quota và lịch chạy | Tính sẵn sàng/SLA | Nghẽn tài nguyên, dừng pipeline | Platform Operations |

Phân loại dữ liệu nên theo **mức độ nhạy cảm và mục đích sử dụng**, không chỉ theo nhãn Bronze/Silver/Gold. “Gold” không có nghĩa dữ liệu công khai: bảng Gold vẫn có thể chứa thông tin cá nhân hoặc chỉ số kinh doanh mật.

### 2.1. Xác định tác nhân và mục tiêu hợp lệ

Một hệ thống có thể có:

- **Đối tác bên ngoài**: được phép tải lên dữ liệu thuộc phạm vi hợp đồng của chính mình.
- **Workload ingestion**: chỉ được nhận dữ liệu, ghi staging/landing và gửi trạng thái nạp.
- **Workload transformation**: đọc nguồn đã chấp nhận, ghi đầu ra Silver/Gold theo phạm vi được cấp.
- **Data steward**: xem chất lượng, schema và metadata; không tự động đọc mọi cột PII.
- **Nhà phân tích**: truy vấn dữ liệu đã cấp quyền theo miền/tenant/mục đích.
- **Quản trị nền tảng**: vận hành hạ tầng nhưng hành động nhạy cảm phải được ghi nhận, phê duyệt và phân tách trách nhiệm.
- **Tác nhân đe dọa**: người ngoài không có tài khoản, tài khoản bị lộ, insider sử dụng sai quyền, dependency bị xâm nhập hoặc workload bị chiếm.

Luôn mô tả cả **mục tiêu hợp lệ**. Threat modeling nhằm giữ cho luồng công việc được thực hiện đúng quyền, không phải cấm mọi kết nối.

## 3. Vẽ data-flow diagram và đánh dấu trust boundary

Sử dụng mô hình với bốn loại đối tượng cơ bản: **external entity**, **process**, **data store**, **data flow**. Thêm nhãn cho đường vượt ranh giới. Đừng chỉ vẽ các hộp sản phẩm như “Kafka”, “Spark” và “S3” mà quên danh tính đang dùng và các quyền thực thi.

### 3.1. Kiến trúc tham chiếu: pipeline dữ liệu đặt thuê

Đây là ví dụ **giả định dùng cho học tập**, không mô tả hệ thống nội bộ của bất kỳ doanh nghiệp nào.

~~~mermaid
flowchart LR
    subgraph EXT["Z0: Đối tác / nguồn bên ngoài"]
      P["Đối tác gửi CSV"]
    end
    subgraph ING["Z1: Cổng ingestion / landing"]
      U["Upload API"]
      L[("Landing / Quarantine")]
    end
    subgraph WORK["Z2: Workloads xử lý"]
      S["Spark ingestion / validation"]
      D["dbt / Spark transformation"]
    end
    subgraph STORE["Z3: Lakehouse được quản trị"]
      B[("Bronze")]
      V[("Silver")]
      G[("Gold")]
    end
    subgraph CONS["Z4: Tiêu thụ dữ liệu"]
      BI["BI / SQL endpoint"]
      A["Analyst / ứng dụng"]
    end
    subgraph CTRL["Z5: Control plane"]
      CI["CI/CD và artifact"]
      ORCH["Orchestrator"]
      SEC["IAM / Secrets / Audit"]
    end
    P -->|"B1: upload xác thực"| U
    U -->|"B2: quarantine"| L
    L -->|"B3: đọc nguồn không tin cậy"| S
    S -->|"B4: ghi đã kiểm chứng"| B
    B --> D
    D --> V
    V --> G
    G -->|"B5: truy vấn theo quyền"| BI
    A -->|"B5: danh tính người dùng"| BI
    CI -. "B6: mã được triển khai" .-> D
    ORCH -. "B6: kích hoạt job" .-> S
    ORCH -. "B6: kích hoạt job" .-> D
    SEC -. "B7: cấp quyền / kiểm toán" .-> ORCH
    SEC -. "B7: workload identity" .-> S
    SEC -. "B7: workload identity" .-> D
~~~

**Chú ý:** Các mũi tên B1–B7 là những **điểm cần xác minh niềm tin** trong mô hình tham chiếu. Chúng không khẳng định tất cả các thành phần luôn thuộc những mạng độc lập. Cùng một cluster vẫn có nhiều boundary vì danh tính, đặc quyền hoặc độ tin cậy của dữ liệu khác nhau.

### 3.2. Đọc sơ đồ thành bảng ranh giới

| Mã | Bên gửi → bên nhận | Giả định không được tin mặc định | Kiểm soát tối thiểu cần thiết |
| --- | --- | --- | --- |
| **B1** | Đối tác → Upload API | Nguồn gửi tự nhận danh tính và nội dung đúng chuẩn | Xác thực danh tính, authorization theo partner/tenant, giới hạn payload, chống lạm dụng, lưu dấu vết |
| **B2** | API → Landing/Quarantine | Tệp được tải lên không đồng nghĩa đã an toàn | Khu vực cách ly, key/path riêng theo tenant, checksum, mã hóa, policy cấm đọc rộng |
| **B3** | Landing → Spark ingestion | Dữ liệu thô có thể lỗi, độc hại hoặc cố ý gây tiêu tốn tài nguyên | Parser an toàn, schema contract, giới hạn kích thước/số dòng, kiểm thử và cô lập workload |
| **B4** | Job xử lý → Bronze/Silver/Gold | Workload chỉ được ghi đúng dataset thuộc trách nhiệm | Workload identity riêng, quyền tối thiểu, kiểm thử trước publish, audit/lineage của commit |
| **B5** | Gold → BI/người dùng | Người dùng hợp lệ chưa chắc được đọc mọi dòng/cột | Xác thực, phân quyền theo role/tenant, row/column policy, masking, query audit |
| **B6** | CI/CD/Orchestrator → Spark/dbt | Mã, lịch chạy, tham số hoặc dependency có thể bị sửa | Review/phê duyệt, signed/verified artifact khi phù hợp, giới hạn quyền deploy, cấu hình bảo vệ |
| **B7** | IAM/Secrets → workloads | Token/role có thể bị rò rỉ, cấp quá quyền hoặc dùng sai ngữ cảnh | Workload identity, credential ngắn hạn, secret manager, phân tách nhiệm vụ, audit và rotation |

Ranh giới có thể nằm **trên một đường mạng**, nhưng cũng có thể nằm ngay **bên trong một database**: chuyển từ dữ liệu của tenant A sang tenant B; chuyển từ role chỉ đọc sang role có quyền sửa; chuyển từ dữ liệu đã khử định danh sang bảng khóa ánh xạ danh tính.

### 3.3. Các ranh giới thường bị bỏ sót

1. **Developer laptop / notebook → production:** notebook có thể chạy code tùy ý hoặc phát sinh credential. Cần phân quyền môi trường, quyền truy cập dữ liệu và chính sách egress.
2. **Dev/staging → production:** bản sao dữ liệu production vào môi trường thử nghiệm là một luồng dữ liệu nhạy cảm; cần khử nhạy cảm, giới hạn quyền và retention.
3. **Metadata/catalog → người xem:** tên bảng, schema, lineage, chủ thể sở hữu có thể tiết lộ thông tin quan trọng dù nội dung bảng bị khóa.
4. **Log/trace/đường lỗi → công cụ giám sát:** stack trace, SQL literal, sample row hoặc token có thể bị lộ nếu thu log không kiểm soát.
5. **Compute → Internet/dependency registry:** quyền outbound cho phép tải gói hoặc đẩy dữ liệu ra ngoài; cần giới hạn theo nhu cầu.
6. **Một tenant → tenant khác:** dùng chung engine, bucket hoặc catalog không được dẫn tới truy vấn chéo, cache nhầm hoặc truy xuất object path khác tenant.
7. **Scheduler → secret store:** scheduler không nên có quyền đọc toàn bộ secret; từng workload chỉ nhận secret cần thiết.
8. **Data quality tool → dataset:** công cụ kiểm thử thường được cấp quyền đọc rộng; nếu có quyền ghi/execute bổ sung, bề mặt tấn công tăng lên.

## 4. Xây dựng threat model theo STRIDE

**STRIDE** là phương pháp gợi câu hỏi đe dọa, hữu ích khi đi qua từng process, data store và data flow. Không phải mọi nhóm đe dọa đều áp dụng cho mọi thành phần; cần nêu kịch bản cụ thể, không chỉ đánh dấu một chữ cái.

| Nhóm | Câu hỏi đối với nền tảng dữ liệu | Ví dụ kịch bản |
| --- | --- | --- |
| **S – Spoofing** (giả mạo) | Có thể giả danh actor hoặc workload không? | Token upload bị lộ, tệp giả được chấp nhận như từ đối tác hợp lệ |
| **T – Tampering** (sửa trái phép) | Có thể thay dữ liệu, mã, cấu hình, snapshot hoặc log không? | Người có quyền ghi landing thay nội dung sau bước kiểm tra |
| **R – Repudiation** (phủ nhận hành động) | Có bằng chứng để biết ai làm gì, vào lúc nào không? | Job ghi đè partition nhưng không có run ID, commit actor và audit |
| **I – Information disclosure** (rò rỉ) | Có thể đọc dữ liệu/metadata vượt phạm vi không? | Analyst nhìn thấy cột số định danh khách hàng ở Gold |
| **D – Denial of service** (từ chối dịch vụ) | Có thể làm cạn tài nguyên hoặc gây trì hoãn SLA không? | File quá lớn làm parser Spark dùng hết bộ nhớ |
| **E – Elevation of privilege** (leo thang đặc quyền) | Có thể lấy quyền cao hơn quyền ban đầu không? | Job ingestion dùng chung admin role của toàn lakehouse |

### 4.1. Cách viết một threat scenario đủ chi tiết

Một kịch bản tốt có cấu trúc:

**[Tác nhân] → [điểm vào và điều kiện] → [hành vi vượt ranh giới] → [asset/thuộc tính bị ảnh hưởng] → [tác động].**

Ví dụ:

> Tài khoản upload của một đối tác bị chiếm; kẻ tấn công dùng credential hợp lệ gửi tệp có kích thước vượt mức dự kiến vào API (B1). Nếu hệ thống không có quota theo đối tác và giới hạn xử lý (B3), Spark ingestion tiêu thụ quá nhiều tài nguyên, làm các lần chạy khác trễ SLA và gây mất tính sẵn sàng.

Điểm quan trọng là **credential hợp lệ không phủ nhận khả năng bị tấn công**: xác thực trả lời “ai”, còn authorization, quota, content validation và giới hạn tài nguyên trả lời “được làm gì và trong phạm vi nào”.

### 4.2. Threat register thực hành

| ID | Boundary và kịch bản | STRIDE | Tác động | Kiểm soát dự kiến | Bằng chứng xác minh |
| --- | --- | --- | --- | --- | --- |
| T01 | B1: dùng credential đối tác A ghi vào prefix của B | S/E | Trộn hoặc sửa dữ liệu chéo tenant | Authorization theo resource/tenant ở API và storage, không tin tenant_id trong payload | Test chéo tenant phải bị từ chối; audit log có actor và target |
| T02 | B2–B3: tệp bị thay sau khi validator đánh dấu pass | T | Dữ liệu sai đi vào Silver | Tạo phiên bản object bất biến, liên kết checksum với phiên bản được đọc | Kiểm tra checksum/version input trong run manifest |
| T03 | B3: tệp quá lớn hoặc schema bất thường gây cạn tài nguyên | D | Pipeline trễ hoặc dừng | Quota, timeouts, giới hạn parser, cô lập compute, circuit breaker | Load test và metric tài nguyên cảnh báo |
| T04 | B4: ingestion role có quyền ghi Gold hoặc xóa audit | E/T | Sửa sản phẩm dữ liệu, mất chứng cứ | Tách role theo workload và vùng, policy deny, kiểm soát thay đổi | Permission matrix và negative permission tests |
| T05 | B5: truy vấn BI trả PII của tenant khác | I | Lộ dữ liệu cá nhân | Row/column access policy theo danh tính tin cậy; masking | Test truy vấn dưới nhiều role/tenant và audit query |
| T06 | B6: sửa pipeline/dbt qua nhánh không được review | T/E | Sai công thức hoặc bị truy xuất trái phép | Protected branch, review, artifact provenance, quyền deploy giới hạn | CI policy, revision/commit gắn run, lịch sử phê duyệt |
| T07 | B7: token Spark xuất hiện trong log truy cập rộng | I/E | Truy cập trái phép dữ liệu nguồn | Không log secret, short-lived identity, phân quyền log, phát hiện secret | Secret scan, quyền log, kiểm tra runtime |
| T08 | B4/B6: job ghi đè partition không ghi actor/run ID | R | Khó điều tra sự cố và thay đổi số liệu | Audit bất biến tương đối, lineage và commit metadata | Từ output version truy về producer run/code/input |

“Kiểm soát dự kiến” chưa phải kiểm soát đã được triển khai. Trong dự án thực, mỗi dòng cần có **owner, trạng thái, ưu tiên, bằng chứng kiểm thử và residual risk**.

## 5. Phân tích sâu ba đường vượt ranh giới điển hình

### 5.1. Dữ liệu từ ngoài vào nền tảng: B1–B3

Vấn đề: một tệp đến từ kênh đã xác thực vẫn có thể chứa dữ liệu sai, payload nguy hiểm hoặc dữ liệu thuộc sai tenant.

Thiết kế phòng thủ theo nhiều lớp:

1. **Tại endpoint:** xác thực actor, xác định quyền thao tác trên đúng đối tác/tenant, hạn mức request và kích thước; không để client tự quyết định bucket/prefix hoặc cấp quyền.
2. **Tại landing:** dùng vùng cách ly, quyền chỉ ghi cho upload identity nếu phù hợp; đọc bằng workload riêng; lưu object version/checksum, thời điểm nhận và người gửi.
3. **Tại parser:** áp schema và cấu trúc dự kiến; giới hạn kích thước, độ sâu, số trường, độ phức tạp; từ chối hoặc cách ly dữ liệu không đạt. Không thực thi nội dung tệp như mã hoặc câu lệnh.
4. **Tại publish:** phân biệt “đã nạp” với “đã xác nhận chất lượng”; không cho downstream tin rằng mọi bản ghi Bronze đều đã an toàn để phục vụ nghiệp vụ.
5. **Tại audit:** lưu correlation/run ID liên kết nguồn gửi, object version, bản ghi bị cách ly và phiên bản đầu ra.

**Rủi ro đặc trưng:** kiểm tra trên file A nhưng xử lý file B do object bị thay trong khoảng thời gian giữa kiểm tra và đọc (**time-of-check/time-of-use**). Cách phòng ngừa là pin version/checksum và bảo đảm xử lý chính xác đối tượng đã kiểm chứng, không chỉ kiểm tra một path có thể bị ghi đè.

### 5.2. Control plane triển khai logic biến đổi: B6–B7

Pipeline có thể an toàn ở mạng và storage nhưng vẫn bị sai lệch nếu logic transformation bị thay trong CI/CD.

Các câu hỏi cần có lời giải:

- Ai có quyền sửa repository, macro dbt, job Spark và cấu hình orchestrator?
- Có cơ chế review đối với thay đổi ảnh hưởng đến production, artifact/dependency có được cố định phiên bản?
- Deploy identity có quyền gì? Có thể tự cấp thêm quyền IAM hoặc đọc mọi secret không?
- Runner build có đáng tin cậy? Có dùng credential dài hạn hoặc biến môi trường chứa token nhạy cảm?
- Có liên kết run ID với Git commit, image digest, cấu hình thực thi và input/output version?

Biện pháp cốt lõi: **separation of duties**, review mã, kiểm soát artifact/dependency, workload identity ngắn hạn và quyền hạn đủ dùng. Mô hình quyền điển hình là:

~~~text
partner_upload_role:
    được tạo đối tượng dưới landing/partner_A/*
    không được đọc Silver hoặc Gold

ingestion_job_role:
    được đọc landing/partner_A/*
    được ghi Bronze/partner_A/*
    không được quản trị IAM

transformation_job_role:
    được đọc tập Bronze/Silver đã duyệt
    được ghi đúng dataset Silver/Gold do job sở hữu
    không được sửa audit log hoặc secret của job khác

analyst_role:
    được truy vấn Gold theo role/tenant policy
    không được tự đọc landing chứa dữ liệu gốc
~~~

Đây là **pseudocode chính sách**, không phải JSON/YAML IAM có thể đem áp trực tiếp. Quyền còn cần giới hạn tài nguyên, thao tác và điều kiện môi trường cụ thể của nhà cung cấp cloud hoặc engine.

### 5.3. Truy vấn và chia sẻ dữ liệu: B5

Rủi ro lớn thường đến từ việc lẫn hai phạm vi: **ai có thể truy cập nền tảng** và **ai có thể thấy từng tập dữ liệu**. Một nhóm analyst được quyền vào SQL endpoint nhưng chỉ được xem Gold đã cấp quyền; họ không có quyền tự suy ra PII bằng cách join với bảng ánh xạ danh tính.

Kiểm soát cần xem xét:

- **Dataset/table permissions:** read/write/admin tách bạch.
- **Row-level security:** xác định tenant/miền từ danh tính đáng tin cậy, không tin điều kiện do người dùng tự truyền.
- **Column-level security và masking:** che hoặc từ chối cột nhạy cảm theo mục đích sử dụng.
- **Quyền trên object storage:** engine quyền SQL có thể bị vô hiệu hóa nếu người dùng được đọc file lake trực tiếp; phải bảo vệ cả đường truy cập storage.
- **Quản trị extract/export:** giới hạn khả năng xuất dữ liệu, chia sẻ link và chuyển dữ liệu sang môi trường khác.
- **Metadata access:** catalog, query history, sample value, log và lineage có thể tiết lộ dữ liệu nhạy cảm.

Mã hóa khi truyền và khi lưu giữ có ích để bảo vệ dữ liệu trên đường truyền và phương tiện lưu trữ, nhưng **không thay thế phân quyền truy vấn**. Một workload có khóa giải mã vẫn cần được giới hạn dataset và hành động.

## 6. Đánh giá và ưu tiên rủi ro

Sau khi liệt kê threat, đánh giá rủi ro còn lại **trong phạm vi hệ thống cụ thể**. Có thể sử dụng thang điểm đơn giản, miễn là định nghĩa rõ và áp dụng nhất quán.

### 6.1. Thang đánh giá minh họa

| Điểm | Likelihood (khả năng xảy ra trong điều kiện thực tế) | Impact (tác động nếu xảy ra) |
| --- | --- | --- |
| **1** | Hiếm, cần nhiều điều kiện khó đạt | Ảnh hưởng nhỏ, phục hồi dễ |
| **2** | Khó nhưng có đường khả thi | Tác động giới hạn một job/dataset |
| **3** | Có thể xảy ra khi kiểm soát bị thiếu | Ngừng hoạt động hoặc sai lệch một miền |
| **4** | Dễ xảy ra dưới điều kiện có thể xuất hiện | Lộ/sửa nhiều dữ liệu hoặc gián đoạn kéo dài |
| **5** | Có khả năng cao, nhiều đường khai thác | Ảnh hưởng nghiêm trọng đa miền, rất khó khắc phục |

Mô hình ưu tiên ví dụ: **Risk score = Likelihood × Impact** (1–25). Các ngưỡng dưới đây do nhóm học giả định để luyện tập, **không phải tiêu chuẩn bắt buộc**:

- 1–5: thấp; theo dõi định kỳ.
- 6–10: trung bình; có kế hoạch giảm rủi ro.
- 11–15: cao; cần owner và thời hạn xử lý rõ.
- 16–25: rất cao; đánh giá trước khi mở rộng/phát hành luồng dữ liệu.

Ví dụ T05 (lộ PII chéo tenant) được chấm likelihood = 3, impact = 5 nên điểm **15**. Nếu đã có row policy được kiểm chứng, khóa đường đọc storage trực tiếp và kiểm thử phân quyền tự động, likelihood còn 1 thì residual score = **5** theo cùng cách chấm. Đây là **ước lượng phục vụ ưu tiên**, không phải xác suất định lượng hay chứng minh hệ thống an toàn tuyệt đối.

Không nên chỉ dựa vào tích điểm: các tình huống có hậu quả pháp lý/nghiệp vụ đặc biệt nghiêm trọng có thể cần xử lý bắt buộc theo chính sách dù điểm số thấp. Owner chịu trách nhiệm **chấp nhận rủi ro còn lại**, không phải chỉ đổi cột trạng thái thành “Done”.

### 6.2. Mẫu bản ghi threat model để theo dõi

~~~yaml
# Hồ sơ minh họa, không phải schema của công cụ threat modeling cụ thể.
threat_id: T05
system: booking-analytics-platform
boundary: B5
asset: customer_personal_data
actor: analyst_or_compromised_analyst_account
scenario: Query BI trả bản ghi của tenant khác
stride: Information_Disclosure
preconditions:
  - SQL endpoint có thể truy vấn dataset đa tenant
  - Thiếu hoặc thực thi sai row policy
initial_risk:
  likelihood: 3
  impact: 5
  score: 15
controls:
  - Quyền đọc theo role và tenant từ danh tính đáng tin
  - Kiểm soát truy cập trực tiếp ở storage
  - Kiểm thử phân quyền chéo tenant tự động
  - Audit truy vấn và cảnh báo truy cập bất thường
verification:
  - account_tenant_A_cannot_read_tenant_B_rows
  - raw_storage_access_is_denied
residual_risk:
  likelihood: 1
  impact: 5
  score: 5
owner_role: Data Platform Security Owner
status: proposed
~~~

Chỉ giảm điểm residual **sau khi** kiểm soát có bằng chứng được triển khai. Trường status: proposed trong ví dụ có nghĩa hồ sơ đang đề xuất xử lý, không thể dùng điểm residual 5 để tuyên bố kiểm soát đã hoạt động.

## 7. Kiểm chứng kiểm soát: từ sơ đồ đến bằng chứng kỹ thuật

Mỗi boundary quan trọng nên có ít nhất một **negative test**: thử một hành động **không được phép** và xác nhận nó bị chặn. Positive test chỉ xác nhận nghiệp vụ hoạt động; nó không chứng minh người dùng ngoài phạm vi bị từ chối.

| Boundary | Positive test | Negative test / bằng chứng cần lưu |
| --- | --- | --- |
| B1 | Partner A tải file đúng prefix được chấp nhận | Partner A cố ghi prefix B bị từ chối; audit actor/resource |
| B2 | Object hợp lệ vào đúng quarantine | Upload role không đọc Gold, không đổi version đã xác nhận |
| B3 | Schema hợp lệ được parse/kiểm thử | File quá lớn, sai schema hoặc chứa giá trị bất thường bị cách ly/giới hạn |
| B4 | Job được phép ghi đúng bảng | Ingestion role không ghi Gold; job không xóa audit log |
| B5 | Analyst A xem đúng hàng/cột đã cấp | Analyst A không thấy hàng tenant B hoặc raw PII; truy cập storage trực tiếp bị chặn |
| B6 | Deploy từ artifact được duyệt thành công | Commit/runner không được duyệt không thể phát hành production |
| B7 | Workload lấy đúng secret trong phiên làm việc | Workload không lấy secret khác job; log không chứa token |

Các bằng chứng có ích trong DataOps:

1. **IAM/policy review:** ảnh chụp hoặc bản xuất policy theo phiên bản, phân biệt quyền tổ chức, quyền cloud, quyền SQL engine và quyền storage.
2. **Integration/permission tests:** chạy với principal thật trong môi trường an toàn; xác nhận từ chối từ đúng lớp bảo vệ, không dựa vào việc truy vấn lỗi ngẫu nhiên.
3. **Audit/trace:** lưu actor, workload identity, run ID, source dataset version, output version, quyết định allow/deny và thời điểm.
4. **Data quality checks:** schema, uniqueness, constraint và kiểm tra chống trộn tenant; kiểm tra chất lượng dữ liệu **bổ sung** chứ không thay thế authorization.
5. **CI/CD policies:** yêu cầu code review, kiểm tra dependency, artifact provenance, kiểm tra cấu hình và phát hiện secret trong repository/log.
6. **Observability:** cảnh báo quyền truy cập bất thường, spike xuất dữ liệu, job resource exhaustion, thay đổi policy, schema drift và thay đổi quyền deploy.
7. **Drill xử lý sự cố:** mô phỏng khóa credential, cô lập job, dừng publish, thu hồi quyền và truy vết dữ liệu đã bị ảnh hưởng.

**Log phải đáng tin và được bảo vệ:** người có quyền chạy pipeline không nên mặc nhiên có quyền xóa hoặc sửa audit log. Đồng thời tránh ghi raw PII, password, token và truy vấn chứa dữ liệu bí mật vào log.

### 7.1. Data lineage giúp xác định phạm vi tác động

Khi nghi vấn dữ liệu bị thay trái phép:

~~~mermaid
flowchart LR
    E["Object đầu vào / offset"] --> R["Run ID + code revision"]
    R --> O["Output dataset version"]
    O --> M["Model / metric"]
    M --> B["Dashboard / ứng dụng"]
    I["Workload identity + audit"] -. "đối chiếu" .-> R
    Q["Data quality / approval"] -. "bằng chứng" .-> O
~~~

Hãy gắn **bằng chứng bảo mật** với **run-level lineage**:

- **Ai:** đối tác, service account hoặc người dùng kích hoạt.
- **Chạy gì:** job, code commit, artifact digest, cấu hình và quyền thực thi.
- **Dùng dữ liệu nào:** object version, snapshot/offset, tenant, partition, schema và phân loại nhạy cảm.
- **Tạo ra gì:** output dataset version, commit, phạm vi đã xuất bản.
- **Ai sử dụng:** downstream run, dashboard, export hoặc ứng dụng có liên quan nếu quan sát được.

Nhờ vậy khi một nguồn bị phát hiện không đáng tin, nhóm vận hành có thể xác định chính xác run nào tiêu thụ nó và những đầu ra nào cần cách ly hoặc tính lại. Lineage không thay thế điều tra bảo mật, vì đường truy xuất ngoài hệ thống quan sát có thể không được ghi đầy đủ; phải thể hiện khoảng trống bằng chứng.

## 8. Cách tích hợp threat modeling vào vòng đời nền tảng

Threat model nên được cập nhật khi **ranh giới thay đổi**, chẳng hạn thêm đối tác, nguồn stream, region, tenant, notebook, cơ chế chia sẻ Gold hoặc quyền mới cho service account.

Một quy trình khả thi:

1. **Design:** data engineer và security/platform owner lập sơ đồ DFD, tài sản, threat register; thống nhất giả định và ranh giới đánh giá.
2. **Plan:** chọn threat rủi ro cao, xác định control và owner, ghi tiêu chí nghiệm thu theo boundary.
3. **Build:** triển khai policy, identity, validation, audit, lineage; kiểm tra cấu hình và dependency trong CI.
4. **Verify:** chạy positive/negative tests, đối chiếu quyền thực tế, kiểm thử dữ liệu đầu vào, quy trình rollback và bảo vệ secret.
5. **Operate:** theo dõi access pattern, schema drift, quota, thất bại xác thực, truy cập chéo tenant, thay đổi quyền và dữ liệu rò rỉ qua logs.
6. **Review changes:** khi schema, nguồn, thiết kế quyền hoặc kiến trúc thay đổi, phân tích delta của DFD và threat register; phê duyệt residual risk.
7. **Incident learning:** sau sự cố, cập nhật attack path, control thất bại, bài kiểm thử và owner. Không coi bản threat model cũ là tài liệu bất biến.

### 8.1. Phân quyền trách nhiệm

| Vai trò | Trách nhiệm trong threat model |
| --- | --- |
| **Domain/data owner** | Phân loại dữ liệu, xác định người được dùng dữ liệu và mục đích hợp lệ |
| **Data engineer** | Mô tả pipeline, luồng dữ liệu, danh tính job, hành vi đọc/ghi, kiểm thử và lineage |
| **Platform engineer** | Kiến trúc mạng, compute, storage, IAM, secret, audit, quota và triển khai |
| **Security engineer** | Hỗ trợ xác định đe dọa, rà soát kiểm soát, đánh giá rủi ro và kiểm thử |
| **BI/analytics owner** | Mô tả đường truy vấn, export, phân quyền row/column, dashboard downstream |
| **Risk owner** | Quyết định và ghi nhận chấp nhận rủi ro còn lại theo chính sách của tổ chức |

Trong mô hình shared responsibility với cloud hoặc dịch vụ quản lý, nhà cung cấp có thể bảo vệ một phần hạ tầng, trong khi đội nền tảng vẫn phải cấu hình identity, dataset permissions, network policy, retention và logging. Cần kiểm tra tài liệu phân chia trách nhiệm của **dịch vụ cụ thể**; không tự suy luận rằng “managed” nghĩa là không còn trách nhiệm về bảo mật dữ liệu.

## 9. Bài thực hành: đánh dấu boundary và ưu tiên threat

### Đề bài

Một nền tảng đặt thuê **giả định** vận hành như sau:

1. Đối tác A và B đăng nhập vào **upload API** để đưa CSV đặt thuê vào object storage. Mỗi đối tác được cấp một credential riêng và dự kiến chỉ ghi đường dẫn landing dành cho chính mình.
2. Spark ingestion đọc landing và chuẩn hóa thành Bronze/Silver. Một job dbt sau đó xây dựng bảng Gold đa tenant cho dashboard.
3. Các pipeline được kích hoạt qua orchestrator; mã triển khai qua CI/CD; secret được cấp cho workload khi chạy.
4. Nhà phân tích A và B cùng sử dụng SQL endpoint, nhưng mỗi người chỉ được xem các dòng thuộc tenant của mình và các cột được phép.
5. Nhóm vận hành phát hiện **hai giả định chưa được kiểm chứng**:
   - Upload API nhận tenant_id từ request body và dùng nó để tạo storage path.
   - SQL endpoint có row filter trên dashboard, nhưng vai trò analyst cũng đang có quyền đọc trực tiếp object storage chứa Gold.
6. Một kiểm tra sơ bộ khác cho thấy Spark ingestion chạy cùng service account với job Gold, và account này có quyền ghi mọi bảng trong lakehouse.

Cho thang điểm likelihood/impact 1–5 như mục 6. Để thống nhất bài tập, giả sử:

| Threat | Likelihood ban đầu | Impact |
| --- | --- | --- |
| **A:** Đối tác A ghi vào đường dẫn B qua tenant_id do client tự chọn | 4 | 4 |
| **B:** Analyst bỏ qua row filter qua đường đọc object storage trực tiếp | 3 | 5 |
| **C:** Spark ingestion bị chiếm rồi dùng quyền account để sửa bảng Gold | 3 | 5 |

**Yêu cầu:**

1. Chỉ ra boundary bị vượt trong mỗi threat A/B/C và thuộc nhóm STRIDE nào.
2. Tính điểm rủi ro ban đầu, xếp thứ tự ưu tiên theo điểm; nếu bằng điểm, nêu thông tin còn thiếu để chọn thứ tự xử lý.
3. Đề xuất **ít nhất hai kiểm soát cụ thể và một negative test** cho từng threat.
4. Nêu các trường lineage/audit cần lưu để phát hiện và khoanh vùng hậu quả nếu một job đã ghi dữ liệu sai.
5. Chỉ ra vì sao việc thêm mã hóa at-rest hoặc bật TLS không tự giải quyết ba threat trên.

### Tự đối chiếu

| Threat | Boundary | STRIDE chính | Điểm | Một cách giải quyết kiểm chứng được |
| --- | --- | --- | --- | --- |
| **A** | **B1/B2**: đối tác → API/landing theo tenant | Spoofing/Elevation of Privilege hoặc Tampering theo đường cụ thể | **4 × 4 = 16** | Xác định tenant từ principal đáng tin; đối chiếu quyền trên prefix; từ credential A gửi tenant_id B phải bị từ chối và ghi audit |
| **B** | **B5**: BI/analyst → Gold và đường storage trực tiếp | Information Disclosure | **3 × 5 = 15** | Thu hồi quyền storage trực tiếp không cần thiết; bảo vệ ở layer storage, SQL row/column policy; analyst A không đọc được dữ liệu B qua cả SQL lẫn object path |
| **C** | **B4/B7**: ingestion job → quyền ghi lakehouse | Elevation of Privilege/Tampering | **3 × 5 = 15** | Tách workload identity cho ingestion và Gold; role ingestion chỉ ghi Bronze/đúng vùng; giả lập lệnh ghi Gold từ ingestion role phải bị từ chối |

Thứ tự theo điểm: **A (16) > B (15) = C (15)**. Đối với B và C, cân nhắc độ nhạy cảm dữ liệu, số tenant bị ảnh hưởng, độ dễ khai thác, khả năng phát hiện, mức lan truyền và thời gian khắc phục trước khi chọn thứ tự. Đây là xếp hạng học tập theo dữ kiện cho trước; hệ thống thật còn áp dụng chính sách bắt buộc theo mức độ tác động.

Với mỗi threat:

- **A:** kiểm soát số 1 lấy tenant từ credential đã xác thực, không từ body; kiểm soát số 2 khóa prefix theo principal ở tầng storage; negative test gửi yêu cầu của A tới path của B, kỳ vọng HTTP từ chối và không tạo object.
- **B:** kiểm soát số 1 bỏ quyền đọc Gold object trực tiếp cho analyst; kiểm soát số 2 thực thi row/column policy trên mọi đường truy vấn được cấp và rà soát quyền export; negative test dùng đúng analyst A đọc object/SQL của B, kỳ vọng bị chặn.
- **C:** kiểm soát số 1 tách identity và quyền theo job; kiểm soát số 2 giới hạn quyền ghi theo dataset, theo dõi và cảnh báo các policy change; negative test chạy dưới ingestion identity thử ghi/xóa Gold, kỳ vọng permission denied.

Bằng chứng điều tra nên gồm **actor/service account, tenant, request ID, run ID, thời gian, mã triển khai, input dataset version/object version, output commit/version, target partition, allow/deny decision, job status và data-quality result**. Các thông tin này giúp truy ra những bảng/partition và dashboard có thể bị ảnh hưởng.

**Mã hóa at-rest và TLS** bảo vệ dữ liệu trong quá trình lưu trữ/truyền tải, nhưng không ngăn **principal hợp lệ làm hành động vượt quyền**. Ba threat chủ yếu nằm ở xác minh danh tính–quyền, ràng buộc tenant và tách đặc quyền của workload.

## 10. Checklist khi chốt threat model

Một nhóm có thể dùng bảng kiểm sau ở bước review thiết kế:

- [ ] Có phạm vi, giả định, asset inventory, phân loại dữ liệu và các actor hợp lệ?
- [ ] Có DFD với nguồn ngoài, ingestion, Bronze/Silver/Gold, pipeline batch/stream, BI, CI/CD, IAM, secret, audit?
- [ ] Mỗi luồng vượt ranh giới có nhãn, danh tính gửi/nhận, mức đặc quyền và giả định cần xác minh?
- [ ] Đã xem xét **S/T/R/I/D/E** trên các điểm quan trọng và viết kịch bản cụ thể thay vì chỉ đánh dấu chữ?
- [ ] Có kiểm soát phòng ngừa, phát hiện, ứng phó và **negative test** cho những threat trọng yếu?
- [ ] Có chủ sở hữu, mức ưu tiên, trạng thái triển khai, bằng chứng và quyết định residual risk?
- [ ] Có run-level lineage để lần từ nguồn dữ liệu/phiên bản mã đến output và downstream?
- [ ] Có rà soát đường vượt policy: object storage trực tiếp, notebook, export, logs, metadata, CI/CD, môi trường dev/staging?
- [ ] Có trigger cập nhật mô hình khi thay schema, kết nối đối tác, quyền, tenant, công cụ xử lý hoặc đường chia sẻ?

**Kết quả của threat modeling không chỉ là một sơ đồ đẹp.** Đó là danh sách ranh giới tin cậy đã xác định, các kịch bản có thể xảy ra, người chịu trách nhiệm và **bằng chứng kiểm thử được** rằng dữ liệu, mã và quyền truy cập chỉ đi qua những ranh giới được phép. Khi gắn vào thiết kế lakehouse, pipeline dbt/Spark, lineage và DataOps, mô hình đe dọa trở thành công cụ vận hành và cải tiến bảo mật trong suốt vòng đời nền tảng.
