# Quản lý sự cố, phân công phản ứng và trao đổi với consumer

## 1. Sự cố dữ liệu là sự cố về độ tin cậy của sản phẩm

Một pipeline Spark hoàn tất với trạng thái **success** nhưng bỏ sót 12% giao dịch; một mô hình dbt chạy đúng lịch nhưng tạo số liệu doanh thu sai do định nghĩa hoàn tiền thay đổi; một luồng streaming vẫn nhận sự kiện nhưng bảng gold chưa cập nhật vì checkpoint bị nghẽn. Cả ba đều có thể là **sự cố dữ liệu (data incident)**, dù hệ thống điều phối không nhất thiết báo lỗi.

Trong Data Engineering, **quản lý sự cố (incident management)** là quá trình phát hiện, đánh giá ảnh hưởng, phân công người xử lý, hạn chế tác động, khôi phục, xác minh dữ liệu và thông tin kịp thời cho các **consumer**: ứng dụng, nhóm phân tích, dashboard, API, nhóm nghiệp vụ hoặc pipeline downstream sử dụng dữ liệu.

Chương **Độ tin cậy vận hành** đặt sự cố trong toàn bộ vòng đời kho dữ liệu/lakehouse, xử lý theo lô và thời gian thực, điều phối công việc, kiểm thử chất lượng, lineage, dbt, Spark và DataOps. Đầu ra của quy trình không chỉ là job xanh trở lại. Consumer phải biết **dữ liệu nào còn đáng tin, dữ liệu nào bị ảnh hưởng, hành động tạm thời là gì và khi nào được dùng lại**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết sự cố về tính đúng, tính đầy đủ, độ mới, khả dụng, bảo mật và thay đổi hợp đồng dữ liệu.
2. Xác định mức ưu tiên theo ảnh hưởng thực tế, phân công vai trò chỉ huy, điều tra, nghiệp vụ và truyền thông.
3. Vận hành quy trình từ phát hiện đến khôi phục, kiểm chứng và tổng kết, có nhật ký quyết định và tiêu chí đóng sự cố.
4. Soạn thông báo cho consumer rõ tác động, trạng thái, giải pháp tạm và thời điểm cập nhật tiếp theo mà không suy đoán nguyên nhân hoặc ETA.
5. Áp dụng runbook, lineage, SLO, quality checks và bằng chứng lần chạy để xử lý sự cố Spark/dbt/streaming có kiểm soát.

## 2. Phân biệt tín hiệu, sự cố và vấn đề gốc

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Metric / signal** | Quan sát về hoạt động hệ thống hoặc dữ liệu | Độ trễ ingestion 18 phút; số bản ghi thấp hơn dự kiến |
| **Alert** | Quy tắc phát hiện điều kiện cần xem xét | Cảnh báo freshness vượt ngưỡng hoặc test uniqueness thất bại |
| **Incident** | Tình huống ảnh hưởng hoặc có khả năng ảnh hưởng đáng kể đến chất lượng/dịch vụ dữ liệu, cần phản ứng có điều phối | Báo cáo doanh thu chưa sẵn sàng khi đã quá SLO |
| **Root cause / contributing factors** | Nguyên nhân kỹ thuật/nghiệp vụ và các yếu tố làm sự cố xảy ra hoặc lan rộng | CDC ngừng đọc, retry không hoạt động; thiếu cảnh báo upstream |
| **Problem / follow-up** | Việc cần khắc phục lâu dài để giảm khả năng tái diễn | Sửa giám sát lag, bổ sung kiểm thử, đổi cơ chế retry hoặc chuẩn hóa hợp đồng |

Không phải mọi alert đều thành incident. Một tác vụ development thất bại có thể chỉ là lỗi thường ngày. Ngược lại, **consumer phát hiện số liệu sai** có thể phải khai báo incident dù hệ thống không có cảnh báo nào.

Các chiều thường gặp của sự cố:

- **Freshness:** dữ liệu chưa có đúng giờ cam kết, độ trễ event-time hoặc bảng chưa được công bố.
- **Completeness:** thiếu sự kiện, partition, khách hàng, vùng dữ liệu hoặc khoảng thời gian.
- **Correctness:** phép tính, quy tắc nghiệp vụ, join hoặc timezone tạo giá trị sai.
- **Uniqueness/consistency:** bản ghi trùng do retry, backfill, CDC replay; dữ liệu mâu thuẫn giữa các lớp.
- **Availability/access:** consumer không đọc được bảng, view, API hoặc bị lỗi phân quyền.
- **Contract/schema:** trường biến mất, đổi kiểu, định nghĩa hoặc mức độ chi tiết không tương thích.
- **Privacy/security:** dữ liệu vượt quyền được truy cập, lộ trường nhạy cảm hoặc dữ liệu được chia sẻ sai mục đích.

Nhóm sự cố cuối có thể kích hoạt quy trình an ninh/quyền riêng tư chuyên trách. Không được dùng quy trình incident dữ liệu thông thường để thay thế nghĩa vụ báo cáo bảo mật của tổ chức.

## 3. Xác định mức độ nghiêm trọng theo tác động tới consumer

Mức độ incident cần dựa trên **ảnh hưởng thực tế hoặc nguy cơ gần xảy ra**, phạm vi lan truyền, mức độ nhạy cảm và khả năng xử lý tạm. Không chỉ dựa trên số job failed, số dòng lỗi hay độ dài stack trace.

| Mức ví dụ | Dấu hiệu | Cách phản ứng |
|---|---|---|
| **SEV1 – Nghiêm trọng** | Chỉ số tài chính/tuân thủ trọng yếu sai hoặc mất trên phạm vi lớn; nhiều consumer production bị chặn; nguy cơ dữ liệu nhạy cảm lộ | Kích hoạt điều phối khẩn và quy trình chuyên trách liên quan; truyền thông và chuyển cấp ngay theo chính sách |
| **SEV2 – Cao** | Data product production quan trọng trễ SLO hoặc số liệu đáng nghi, ảnh hưởng nghiệp vụ rõ và chưa có giải pháp tạm đủ tin cậy | Khai báo incident, phân công người chỉ huy, nhóm kỹ thuật, đầu mối nghiệp vụ và truyền thông |
| **SEV3 – Trung bình** | Ảnh hưởng giới hạn một dataset/consumer, có phương án tạm phù hợp, không ảnh hưởng quyết định trọng yếu tức thời | Ticket theo quy trình, xác nhận người xử lý và cập nhật consumer phù hợp |
| **SEV4 – Thấp** | Vấn đề nhỏ, ít hoặc chưa có ảnh hưởng sản xuất, có thể xử lý kế hoạch | Theo dõi trong backlog và xử lý theo ưu tiên |

Đây là **khung minh họa**, không phải chuẩn chung. Ngưỡng thời gian, quyền khai báo SEV1/SEV2 và lịch trực phải tuân theo chính sách của tổ chức.

### Bốn câu hỏi giúp phân loại đúng

1. **Ai đang bị ảnh hưởng?** Dashboard nào, báo cáo nào, API nào, workflow ML nào và quyết định kinh doanh nào phụ thuộc dữ liệu?
2. **Cái gì sai hoặc chưa biết?** Thiếu kỳ dữ liệu, số liệu sai, không truy cập được, mất khả năng quan sát hay rò rỉ dữ liệu?
3. **Độ rộng và thời gian tác động?** Một partition, một khu vực, nhiều bảng downstream, trễ bao lâu so với cam kết?
4. **Có biện pháp tạm an toàn không?** Consumer có thể dùng snapshot đã xác nhận, tạm dừng báo cáo hay chuyển hướng sang nguồn khác đã được duyệt?

Độ lớn kỹ thuật đôi khi không phản ánh ảnh hưởng nghiệp vụ: sai đúng một cột **net_revenue** có thể nghiêm trọng hơn thất bại ở hàng triệu dòng log không dùng đến. Nếu chưa xác định được phạm vi, ghi rõ **impact under investigation** và áp dụng mức thận trọng theo chính sách; rà soát lại severity khi có bằng chứng.

## 4. Phân công vai trò trước khi xảy ra sự cố

Một sự cố chạy trơn tru khi mỗi người biết **ai quyết định, ai sửa, ai thông báo, ai xác nhận dữ liệu được dùng lại**. Vai trò gắn với chức năng, có người thay thế và kênh liên hệ. Một cá nhân có thể kiêm nhiệm ở nhóm nhỏ, nhưng trách nhiệm phải được tách trong bản ghi.

| Vai trò | Trách nhiệm trong incident | Không được mặc định |
|---|---|---|
| **Incident Commander (IC) / người điều phối** | Công bố severity/trạng thái, xác lập ưu tiên, phân công và nhịp cập nhật, quyết định chuyển cấp theo quy trình | Là người trực tiếp sửa toàn bộ lỗi hoặc có quyền thay định nghĩa nghiệp vụ |
| **Technical Lead / người xử lý kỹ thuật** | Chỉ huy chẩn đoán, đề xuất giảm thiểu, chạy lại/khôi phục có kiểm soát, lưu bằng chứng | Có quyền tự công bố số liệu chưa được nghiệp vụ chấp thuận |
| **Data Owner / chủ sở hữu nghiệp vụ** | Xác nhận mức ảnh hưởng, độ đúng của chỉ số, ưu tiên nghiệp vụ và điều kiện dùng lại dữ liệu | Phải tự thao tác Spark, dbt hoặc hạ tầng |
| **Data Steward / đầu mối chất lượng dữ liệu** | Đối chiếu định nghĩa, phân loại phạm vi dữ liệu sai, kiểm chứng quality/reconciliation | Được tự thay chính sách hoặc chỉ số chưa có phê duyệt |
| **Communications Lead / đầu mối thông tin** | Chuẩn hóa thông báo, quản lý kênh và đối tượng nhận, cập nhật theo lịch, ghi câu hỏi và phản hồi | Tự đưa ra ETA, nguyên nhân, mức ảnh hưởng khi chưa xác nhận |
| **Support Contact / nơi tiếp nhận** | Nhận ticket/alert, kết nối đúng người trực, định tuyến và ghi nhận yêu cầu consumer | Là người trực tiếp có quyền sửa mọi lỗi |
| **Security/Privacy hoặc bộ phận liên quan** | Điều phối theo quy trình riêng khi có dữ liệu nhạy cảm, quyền truy cập hoặc nghĩa vụ thông báo | Chỉ là bên được thông báo sau khi sự cố đã đóng |

**Người điều phối** giữ quyền điều phối sự cố; **Data Owner** giữ thẩm quyền đối với quyết định nghiệp vụ; **Technical Lead** kiểm soát các thao tác kỹ thuật trong phạm vi được ủy quyền. Trong tình huống khẩn, không nên để việc ai “sở hữu” một job làm che khuất ai có trách nhiệm bảo vệ consumer.

### 4.1. Ví dụ ma trận quyết định

| Quyết định | Đề xuất/thực hiện | Quyền xác nhận/điều phối | Cần được thông tin |
|---|---|---|---|
| Khai báo incident, xác định mức ưu tiên | Support/IC | IC theo chính sách severity | Data Owner, kỹ thuật, consumer liên quan |
| Chặn công bố dữ liệu chưa đạt kiểm thử | Technical Lead | Theo guardrail tự động hoặc quyền vận hành được giao; IC điều phối | Steward, Owner, consumer |
| Backfill một khoảng dữ liệu production | Technical Lead | Người có thẩm quyền vận hành theo runbook/change policy | IC, Steward, Owner khi ảnh hưởng số liệu |
| Dùng báo cáo tạm hoặc kỳ dữ liệu cũ | Data Owner/Steward | Data Owner hoặc thẩm quyền nghiệp vụ phù hợp | IC, Communications Lead, consumer |
| Gửi cập nhật phạm vi/ETA | Communications Lead | IC xác nhận trạng thái, Technical Lead/Owner xác nhận bằng chứng liên quan | Các consumer bị ảnh hưởng |
| Đóng incident | IC đề xuất | Theo tiêu chí xác nhận kỹ thuật, chất lượng và phục hồi consumer | Tất cả bên liên quan |

Trên thực tế cần gắn **RACI và danh bạ nhóm** trong catalog/runbook: nhóm sở hữu data product, nhóm vận hành pipeline, kênh on-call, hàng đợi hỗ trợ và người phê duyệt truy cập. Tránh chỉ lưu tên một kỹ sư; người đó có thể nghỉ, chuyển nhóm hoặc không trực ca hiện tại.

## 5. Vòng đời incident có tiêu chí chuyển trạng thái

~~~mermaid
flowchart TD
    A["Alert / consumer report"] --> B["Triage và xác nhận ảnh hưởng"]
    B --> C{"Cần khai báo incident?"}
    C -- "Không" --> D["Ticket thường, theo dõi"]
    C -- "Có" --> E["Declare, severity, IC, bridge, ticket"]
    E --> F["Contain: hạn chế lan truyền và thông báo ban đầu"]
    F --> G["Investigate: logs, lineage, runs, quality"]
    G --> H["Mitigate / repair có phê duyệt"]
    H --> I{"Đã xác minh dữ liệu và consumer?"}
    I -- "Chưa" --> G
    I -- "Đã" --> J["Resolve và gửi xác nhận phục hồi"]
    J --> K["Post-incident review, action items"]
~~~

Một quy trình tham khảo:

1. **Detect / Intake:** tiếp nhận tín hiệu từ monitoring, quality check, người dùng hoặc đối tác; gắn thời điểm phát hiện, asset và bằng chứng.
2. **Triage:** xác định sơ bộ triệu chứng, phạm vi, thời hạn SLO, tính nhạy cảm và khả năng lan truyền qua lineage.
3. **Declare:** tạo **một incident ID**, mức nghiêm trọng, IC, Technical Lead, Communications Lead, kênh điều phối và thời điểm cập nhật tiếp theo.
4. **Contain:** bảo vệ consumer và hạn chế phát tán dữ liệu sai, ví dụ tạm giữ publish, chuyển trạng thái dataset sang cảnh báo hoặc dừng downstream nếu có quy trình được duyệt.
5. **Investigate:** phân tích nguồn, điều phối, Spark/dbt, phiên bản deploy, cấu hình, dữ liệu đầu vào/đầu ra, quality checks, log và danh sách downstream.
6. **Mitigate/Recover:** phục hồi theo runbook, retry/backfill/rollback khi an toàn và được phép; ghi từng thao tác, người thực hiện và kết quả.
7. **Validate:** xác minh tính đúng, đủ, mới, nhất quán và khả năng sử dụng của consumer; xử lý hàng đợi trễ và downstream cần chạy lại.
8. **Resolve:** đóng theo tiêu chí nhất quán, thông báo cho consumer, cập nhật metadata và trạng thái data product.
9. **Review/Improve:** tổng kết nguyên nhân, yếu tố đóng góp, khoảng trống phát hiện/điều phối/truyền thông, phân công hành động ngăn tái diễn.

### 5.1. Một incident, nhiều task và nhiều lần chạy

Incident **INC-20261216-017** có thể liên quan tới nhiều Spark attempt, dbt invocation, bảng nguồn/đích và ticket consumer. Dùng **incident ID** làm điểm quy tụ; mỗi run/attempt có ID riêng và được liên kết thay vì ghi đè. Một lần backfill thành công là bằng chứng tiến triển, **chưa phải** bằng chứng tất cả downstream đã được phục hồi.

### 5.2. Lưu timeline theo bằng chứng

Mỗi mốc quan trọng nên có **thời gian cùng múi giờ**, người/nguồn thông tin, hành động, kết quả và đường dẫn chứng cứ. Phân biệt:

- **Occurred at:** thời điểm bất thường bắt đầu hoặc thời điểm vi phạm SLO.
- **Detected at:** hệ thống hoặc người dùng phát hiện.
- **Acknowledged at:** người trực xác nhận tiếp nhận.
- **Declared at:** incident được khai báo và phân vai.
- **Mitigated at:** tác động đã được giảm nhưng chưa chắc dữ liệu đã hoàn toàn khôi phục.
- **Validated/resolved at:** dữ liệu được xác nhận đạt điều kiện công bố và consumer được thông báo.

Không tự suy thời điểm phát sinh từ thời điểm cảnh báo; nếu chưa có bằng chứng, ghi **unknown** và cập nhật khi xác nhận.

## 6. Nhận diện phạm vi ảnh hưởng bằng lineage và chất lượng

Khi một job thất bại, chỉ kiểm tra chính job đó là chưa đủ. Một nguồn bronze có thể cung cấp nhiều bảng silver, mô hình dbt gold, dashboard, API và mô hình ML. **Lineage** hỗ trợ khoanh vùng nơi có thể bị ảnh hưởng; việc xác nhận tác động cần kết hợp số liệu thực tế và hiểu biết của consumer.

### 6.1. Các câu hỏi điều tra ưu tiên

| Khu vực | Câu hỏi cụ thể | Bằng chứng nên lưu |
|---|---|---|
| **Nguồn** | Nguồn đã phát đủ bản ghi đúng kỳ chưa? Có CDC lag hoặc thay đổi schema không? | Source freshness, offset, timestamp, thông báo nguồn |
| **Ingestion/batch** | Có lỗi kết nối, retry, file thiếu hoặc partition chưa tới không? | Run/attempt ID, log, checksum/số file, row count |
| **Streaming** | Consumer lag/backlog tăng? Checkpoint/offset có nhất quán? Watermark có làm loại sự kiện muộn? | Offset, checkpoint ref, processing/event time, throughput |
| **Spark/transform** | Join, filter, timezone hoặc dependency mới có loại nhầm bản ghi? | Code/config/artifact digest, Spark job ID, DQ metrics |
| **dbt/warehouse** | Model/test nào thay đổi? Dữ liệu incremental có bị trùng hoặc ghi đè? | Manifest/run_results, query history, target snapshot |
| **Data quality** | Freshness, completeness, uniqueness, reconciliation và quy tắc nghiệp vụ nào không đạt? | Test suite/version, kết quả và mẫu số |
| **Downstream/consumer** | Dashboard nào đã đọc dữ liệu? API/report nào đã phát hành số sai? | Lineage, query/access log theo quyền, xác nhận của Owner |

### 6.2. Trạng thái kỹ thuật và trạng thái dữ liệu phải tách rời

Một hệ thống nên theo dõi ít nhất:

| Trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| **execution_status** | succeeded / failed / canceled | Tác vụ kỹ thuật đã hoàn tất hay không |
| **validation_status** | passed / failed / pending | Kiểm thử dữ liệu đã xác nhận chất lượng chưa |
| **publication_status** | published / held / withdrawn | Consumer được phép dùng kết quả hay chưa |
| **incident_status** | investigating / mitigating / resolved | Vấn đề ở mức dịch vụ đã được giải quyết chưa |

**Job succeeded + validation failed** có thể yêu cầu tạm giữ công bố. **Job failed** nhưng dữ liệu từ kỳ trước vẫn dùng được trong phạm vi SLO được duyệt cũng có thể cần thông báo có điều kiện thay vì tuyên bố toàn bộ sản phẩm không khả dụng.

## 7. Truyền thông với consumer: rõ hành động, đủ bằng chứng

Consumer cần ra quyết định sử dụng dữ liệu, không cần đọc toàn bộ stack trace. Một thông báo tốt cho biết:

1. **Dữ liệu/sản phẩm nào bị ảnh hưởng:** asset ID, báo cáo/API, kỳ dữ liệu và phạm vi.
2. **Ảnh hưởng đã xác nhận:** trễ, thiếu, sai, không truy cập được hay chưa chắc chắn.
3. **Thao tác khuyến nghị:** tạm ngừng dùng một chỉ số, tiếp tục dùng kỳ đã xác nhận hay chuyển sang nguồn dự phòng được duyệt.
4. **Trạng thái xử lý:** investigating, mitigating, validating hay resolved.
5. **Mốc thời gian:** lúc phát hiện, SLO bị ảnh hưởng, thời điểm sẽ cập nhật tiếp theo.
6. **Đầu mối liên hệ:** incident ID, hàng đợi hỗ trợ và kênh câu hỏi.

### 7.1. Bốn thời điểm truyền thông

| Thời điểm | Mục đích | Nội dung trọng tâm |
|---|---|---|
| **Initial notice** | Cho consumer biết vấn đề và cách xử lý an toàn ngay | Phạm vi đã biết, điều chưa rõ, điều nên tránh, bản cập nhật kế tiếp |
| **Progress update** | Duy trì niềm tin và giảm hỏi lặp | Điều đã xác minh, bước khắc phục, phạm vi thay đổi, ETA nếu có cơ sở |
| **Mitigation/validation update** | Nêu hệ thống đã chạy lại hay dữ liệu đang được kiểm chứng | Nêu rõ dữ liệu có được phép dùng chưa; chỉ dùng sau khi xác nhận |
| **Resolution notice** | Công bố điều kiện phục hồi và hành động tiếp theo | Kỳ dữ liệu đã phục hồi, kiểm tra đã đạt, ảnh hưởng tồn dư, nơi gửi câu hỏi |

Nhịp cập nhật, ví dụ **mỗi 30 phút cho SEV2**, là chính sách minh họa, phải phù hợp quy trình vận hành. **Dù chưa có tiến triển, vẫn cập nhật đúng nhịp** với trạng thái hiện tại và công việc đang làm. Thời điểm cập nhật tiếp theo khác với **ETA khôi phục**: không được biến “sẽ cập nhật lúc 09:15” thành “sẽ xử lý xong lúc 09:15”.

### 7.2. Mẫu thông báo ban đầu

> **[INC-20261216-017] Dữ liệu doanh thu ngày 15/12 đang trễ**  
> **Trạng thái:** Đang điều tra, mức ảnh hưởng SEV2 (minh họa).  
> **Ảnh hưởng xác nhận:** Bảng gold.revenue_daily chưa có dữ liệu hoàn chỉnh cho ngày 15/12; báo cáo Revenue Overview có thể hiển thị dữ liệu thiếu.  
> **Khuyến nghị:** Tạm dừng dùng kỳ 15/12 để đối soát hoặc ra quyết định tài chính. Các kỳ trước chưa ghi nhận ảnh hưởng, nhưng đang được kiểm tra.  
> **Đang xử lý:** Nhóm Data Engineering kiểm tra nguồn hoàn tiền và các lần chạy dbt/Spark; Finance Data Owner tham gia xác minh dữ liệu.  
> **ETA:** Chưa có thời gian phục hồi đủ tin cậy để công bố.  
> **Cập nhật tiếp theo:** 09:15, ngày 16/12, Asia/Ho_Chi_Minh.  
> **Liên hệ:** Ticket INC-20261216-017 qua hàng đợi hỗ trợ dữ liệu.

Tất cả ID, tên bảng, lịch và giờ nêu ở đây là **dữ liệu minh họa**. Khi dùng thực tế, chỉ công bố điều đã xác nhận, tránh nêu số lượng khách hàng, giá trị giao dịch riêng lẻ hoặc thông tin nhạy cảm trong kênh mở rộng.

### 7.3. Mẫu cập nhật tiến độ

> **[INC-20261216-017] Cập nhật lúc 09:15**  
> Đã xác nhận nguồn hoàn tiền cập nhật trễ; phạm vi ảnh hưởng hiện tại là kỳ doanh thu 15/12 trên Revenue Overview. Nhóm kỹ thuật đang xử lý lại đúng partition theo runbook. Bảng gold vẫn ở trạng thái **chưa được xác nhận để sử dụng**. Chưa có ETA phục hồi có cơ sở. Cập nhật kế tiếp lúc 09:45; có thay đổi nghiêm trọng sẽ thông báo sớm hơn.

Khi phát hiện ảnh hưởng đã lan sang báo cáo khác, cập nhật **phạm vi thay đổi** và người nhận. Không gửi tin “đã khắc phục” chỉ vì tác vụ chạy lại báo xanh nếu kiểm thử đối soát hoặc data consumer chưa xác nhận.

### 7.4. Mẫu thông báo phục hồi

> **[INC-20261216-017] Đã xác nhận phục hồi lúc 09:35**  
> Bảng gold.revenue_daily cho kỳ 15/12 đã được xử lý lại, kiểm tra độ đầy đủ, số đơn và đối soát doanh thu theo quy tắc Finance đã đạt. Revenue Overview đã nhận phiên bản dữ liệu được chấp thuận. Consumer có thể sử dụng lại kỳ 15/12. Các báo cáo đã xuất trước 09:35 từ kỳ này cần làm mới hoặc đối chiếu theo hướng dẫn của nhóm Finance. Báo cáo tổng kết và hành động phòng ngừa sẽ được liên kết trong ticket INC-20261216-017.

Mẫu này chỉ được dùng **sau khi** các điều kiện nêu ra đã thực sự được xác minh. Nếu phục hồi từng phần, phải ghi **phần còn bị ảnh hưởng**, tránh thông báo “mọi thứ ổn” khi consumer khác vẫn đang nhận dữ liệu cũ.

## 8. Tình huống xuyên suốt: doanh thu ngày bị trễ

### 8.1. Bối cảnh và timeline giả định

Một pipeline dùng Spark để chuẩn hóa đơn hàng và hoàn tiền ở silver, sau đó dbt xây dựng **gold.revenue_daily**. Finance sử dụng dashboard **Revenue Overview**. Theo SLO của ví dụ, dữ liệu ngày hôm trước phải hoàn tất trước **08:30 Asia/Ho_Chi_Minh**.

Ngày **16/12/2026**, phân vùng doanh thu ngày **15/12/2026** chưa hoàn tất đúng hạn:

| Thời điểm, giờ Việt Nam | Sự kiện | Vai trò chủ trì | Bằng chứng/kết quả |
|---|---|---|---|
| **08:30** | Vi phạm mốc SLO hoàn tất dữ liệu | Hệ thống giám sát | Chưa có bản công bố đã qua kiểm thử |
| **08:33** | Alert được tạo | Support/on-call | Asset ID, freshness breach, run ID liên quan |
| **08:38** | Người trực xác nhận alert và mở incident | IC | INC-20261216-017, SEV2 minh họa |
| **08:40** | Phân công kỹ thuật, Owner/Steward và truyền thông | IC | Kênh điều phối, lịch cập nhật |
| **08:46** | Thông báo ban đầu đến Finance | Communications Lead | Consumer biết không dùng dữ liệu kỳ 15/12 |
| **09:05** | Xác nhận nguồn hoàn tiền đến trễ, chọn cách backfill | Technical Lead + Steward | Kiểm tra run/offset, phạm vi và quyền thao tác |
| **09:20** | Tác vụ xử lý lại hoàn tất | Technical Lead | Execution succeeded, output mới ở trạng thái held |
| **09:30** | Đối soát và quality checks hoàn tất | Steward + Finance Owner | Xác nhận tính đúng/đủ, cho phép công bố |
| **09:35** | Dashboard làm mới và thông báo phục hồi | IC + Communications Lead | Consumer nhận bản đã chấp thuận |

Đây là **một tình huống minh họa**, không phải thông tin từ hệ thống production thực. Vì SLO bị vi phạm lúc **08:30**, phát hiện lúc **08:33**, phản hồi lúc **08:38** và phục hồi lúc **09:35**, ta có:

- **Độ trễ phát hiện kể từ mốc SLO:** 3 phút.
- **Thời gian xác nhận kể từ alert:** 5 phút.
- **Khoảng ảnh hưởng sau mốc SLO đến phục hồi:** 65 phút.
- **Khoảng phát hiện đến phục hồi:** 62 phút.

Các mốc này phải được định nghĩa nhất quán nếu dùng làm metric; không nên gọi mọi khoảng trên chung là “MTTR” khi tổ chức chưa quy định điểm bắt đầu và kết thúc.

### 8.2. Không tự ý retry/backfill chỉ để đóng cảnh báo

Trước khi chạy lại phần dữ liệu trễ, Technical Lead phải kiểm tra:

1. Có job khác đang chạy hoặc có consumer đang ghi cùng partition không?
2. Input snapshot, khoảng thời gian và cách ghép hoàn tiền đã được xác nhận chưa?
3. Logic dbt incremental, khóa duy nhất, cách ghi/merge và giới hạn late event có đảm bảo **idempotency** không?
4. Backfill có làm thay đổi kỳ dữ liệu khác, kích hoạt downstream hay công bố số liệu chưa được kiểm thử không?
5. Có checkpoint, snapshot hoặc phương án khôi phục được phê duyệt không?
6. Những hành động cần sự đồng ý của Owner hoặc người có quyền vận hành nào?

Với **Spark Structured Streaming**, không tự xóa checkpoint hoặc thay offset để “chạy lại từ đầu”; điều đó có thể gây mất bản ghi hoặc ghi trùng. Với **dbt**, model chạy thành công chưa đủ chứng minh dữ liệu đúng; test, reconciliation và trạng thái publish phải được kiểm tra riêng.

### 8.3. Truy vấn chỉ đọc để hỗ trợ chẩn đoán

Truy vấn sau giả định bảng **gold.revenue_daily** có một dòng cho mỗi ngày và vùng, với các cột **revenue_date**, **merchant_region**, **order_count**, **net_revenue_vnd**:

~~~sql
SELECT
    revenue_date,
    COUNT(*) AS region_rows,
    SUM(order_count) AS order_total,
    SUM(net_revenue_vnd) AS net_revenue_total_vnd
FROM gold.revenue_daily
WHERE revenue_date = DATE '2026-12-15'
GROUP BY revenue_date;
~~~

Truy vấn không làm thay đổi dữ liệu. Cần so sánh kết quả với **nguồn đối soát đáng tin cậy**, cùng định nghĩa đơn hợp lệ, hoàn tiền và múi giờ. Có dòng trả về và số đếm lớn **không tự chứng minh** dữ liệu đã đủ.

Với dự án dbt được cấu hình target tương ứng, người trực có thể xem quan hệ phụ thuộc và trạng thái độ mới nguồn bằng các lệnh tham khảo:

~~~bash
dbt ls --select +fct_revenue_daily --target prod
dbt source freshness --target prod
~~~

Tên target **prod** và nguồn khai báo freshness chỉ tồn tại nếu dự án thực có cấu hình. Lệnh trên là hỗ trợ chẩn đoán; quyền truy cập, log và cách liên hệ orchestrator phải theo runbook tại tổ chức.

## 9. Nhật ký incident và kênh điều phối

Khi nhiều người làm việc song song, mỗi người cần thấy cùng **nguồn thông tin chính**. Một incident record có thể gồm:

~~~yaml
incident_id: INC-20261216-017
title: "Revenue daily chậm so với SLO"
status: validating
severity: SEV2
environment: production
opened_at: "2026-12-16T08:38:00+07:00"
detected_at: "2026-12-16T08:33:00+07:00"
slo_breached_at: "2026-12-16T08:30:00+07:00"
assets:
  - lakehouse.gold.revenue_daily
  - dashboard.revenue_overview
affected_period:
  date: "2026-12-15"
  timezone: Asia/Ho_Chi_Minh
roles:
  incident_commander: data-operations-oncall
  technical_lead: data-engineering
  business_owner: finance-data-owners
  data_steward: finance-data-stewards
  communications_lead: data-support
consumer_guidance: "Chưa sử dụng kỳ 15/12 cho đối soát."
next_update_at: "2026-12-16T09:35:00+07:00"
technical_refs:
  orchestrator_run: revenue-daily-run-20261216
  quality_check: finance-reconciliation-v4
  lineage_asset: lakehouse.gold.revenue_daily
  runbook: revenue-daily-late
~~~

Đây là **schema giả định**, không phải cấu hình được hỗ trợ sẵn bởi một công cụ incident. Các nhóm, mốc thời gian và đường dẫn chỉ để làm ví dụ. Hệ thống thật phải có **ID ổn định**, log thay đổi trạng thái, người phê duyệt, quyền truy cập và liên kết tới các bản ghi gốc. Không lưu mật khẩu, token hoặc dữ liệu giao dịch riêng lẻ trong ticket.

### 9.1. Nhật ký quyết định khác nhật ký chat

Trao đổi trong kênh trực có thể nhanh và hỗn độn. Incident record nên giữ **những điều đã xác nhận**:

| Thời điểm | Ai | Quyết định hoặc phát hiện | Bằng chứng | Hành động tiếp |
|---|---|---|---|---|
| 08:40 | IC | Phân loại SEV2, tạm giữ công bố kỳ 15/12 | SLO breach và chưa có DQ pass | Thông báo consumer |
| 09:05 | Technical Lead | Backfill đúng kỳ sau khi kiểm tra idempotency | Run log, snapshot đầu vào, runbook | Chạy và theo dõi |
| 09:30 | Finance Steward/Owner | Đối soát đạt, chấp thuận công bố | Kết quả quality suite và nguồn đối soát | Mở publish |

Nếu thời điểm phát hiện nguyên nhân thay đổi, ghi rõ **giả thuyết ban đầu** và **kết luận mới**; không xóa đi lịch sử điều tra để làm cho timeline có vẻ chắc chắn từ đầu.

## 10. Điều phối nhiều consumer và phụ thuộc downstream

Consumer không chỉ là người đọc dashboard. Một bảng gold có thể được tải vào ứng dụng, xuất file định kỳ hoặc cung cấp đầu vào cho pipeline ML. Sau khi upstream phục hồi, các bản sao downstream có thể còn cũ.

Quy trình phân tích ảnh hưởng:

1. Tra lineage từ bảng/stream bị lỗi tới **dataset, model, dashboard, API, export và job downstream**.
2. Phân biệt **có phụ thuộc kỹ thuật** với **đã thực sự tiêu thụ dữ liệu sai** bằng lịch sử run/truy vấn hoặc phản hồi của consumer theo khả năng quan sát.
3. Gán Owner của từng sản phẩm downstream và định tuyến thông báo theo mức ảnh hưởng.
4. Xác định consumer cần **refresh, replay, reprocess, xóa bản xuất cũ hoặc điều chỉnh báo cáo** hay không.
5. Kiểm chứng trạng thái từng consumer trọng yếu trước khi tuyên bố phục hồi hoàn toàn.

Nếu consumer đã xuất báo cáo sai ra ngoài, “bảng đã sửa” chưa kết thúc tác động. Cần phối hợp Owner nghiệp vụ để xác định **bản báo cáo nào phải thu hồi hoặc đính chính** và ai có quyền gửi thông báo phù hợp.

### 10.1. Ma trận ảnh hưởng ví dụ

| Consumer | Cách sử dụng | Ảnh hưởng | Hành động và người chịu trách nhiệm |
|---|---|---|---|
| **Revenue Overview** | Dashboard hàng ngày | Hiển thị thiếu kỳ 15/12 | Tạm thông báo dữ liệu chưa đủ; BI refresh sau khi Finance chấp thuận |
| **Finance reconciliation** | Đối soát cuối ngày | Không thể khóa kỳ đúng giờ | Finance Owner quyết định trì hoãn/giải pháp tạm |
| **Daily revenue export** | File gửi hệ thống khác | Có thể xuất bản thiếu | Chủ hệ thống xuất kiểm tra lịch sử và phát lại sau khi xác minh |
| **Demand forecast** | Pipeline dự báo dùng số liệu doanh thu | Có nguy cơ học/tính trên dữ liệu cũ | Owner mô hình kiểm tra phiên bản input và xem xét chạy lại |

Danh sách trên chỉ là minh họa; một incident thật cần xác nhận lại trong catalog và hệ thống thực tế. Không mặc định mọi downstream đã tiêu thụ dữ liệu xấu chỉ vì xuất hiện trên lineage.

## 11. Escalation và quyết định khi thông tin chưa đầy đủ

Trong incident, người trực có thể cần hành động trước khi biết nguyên nhân. Cần phân biệt **biện pháp giảm thiểu rủi ro** với **sửa triệt để**:

- **Containment:** ngăn dữ liệu đáng nghi được công bố, gắn nhãn chưa xác minh, giới hạn dữ liệu tiêu thụ hoặc chặn job downstream theo runbook.
- **Mitigation:** phục hồi tạm hoặc giảm ảnh hưởng, như dùng snapshot đã xác nhận nếu business Owner chấp thuận.
- **Remediation:** sửa lỗi và tạo lại dữ liệu đúng, kiểm thử, công bố lại.
- **Prevention:** xử lý nguyên nhân và cải thiện phát hiện, kiểm thử, hợp đồng, runbook sau incident.

### 11.1. Điều kiện chuyển cấp

Không chỉ chuyển cấp khi hết “thời gian dự kiến sửa”. Cần chuyển cấp khi:

- Mức ảnh hưởng tăng sang consumer hoặc kỳ dữ liệu mới; vi phạm SLO trọng yếu.
- Có dấu hiệu lộ dữ liệu, truy cập ngoài quyền, rủi ro bảo mật hoặc nghĩa vụ báo cáo.
- Nhóm trực thiếu quyền hoặc không thể xác nhận dữ liệu để quyết định khôi phục.
- Một bước sửa có nguy cơ ghi đè, mất dữ liệu, làm sai kết quả nhiều kỳ hoặc không thể rollback.
- Thông báo trước đây đã sai hoặc ETA không còn có cơ sở.
- Nhiều đội cùng xử lý nhưng chưa có người quyết định ưu tiên và thứ tự thao tác.

Khi escalte, gửi **incident ID, severity, tác động, bằng chứng, các thao tác đã làm, quyết định đang chờ và thời điểm cập nhật tới**. Điều này giúp người nhận không phải điều tra lại từ đầu.

### 11.2. Khi chưa có ETA

Thay vì đưa ra thời điểm khôi phục không có bằng chứng, ghi rõ:

> “Chưa thể xác nhận ETA. Nhóm kỹ thuật đang xác định thời điểm nguồn hoàn tất và khả năng backfill an toàn. Cập nhật tiếp theo lúc 10:00 giờ Việt Nam, hoặc sớm hơn nếu có thay đổi về phạm vi ảnh hưởng.”

**Không biết ETA** là trạng thái thông tin hợp lệ; **không biết khi nào sẽ cập nhật tiếp** là thiếu sót trong điều phối. Nếu có ETA, cần nêu điều kiện và độ tin cậy, ví dụ “dự kiến sau khi nhận dữ liệu nguồn và kiểm thử đối soát đạt” thay vì một giờ chắc chắn khi còn phụ thuộc ngoài tầm kiểm soát.

## 12. Đóng incident phải có bằng chứng phục hồi

Trước khi chuyển **resolved**, đối chiếu checklist theo data product:

- [ ] Tác vụ gây lỗi hoặc dependency đã được khôi phục; không còn job trùng hoặc retry âm thầm.
- [ ] **Phạm vi kỳ dữ liệu** bị ảnh hưởng đã được cập nhật và kiểm tra chính xác.
- [ ] **Freshness, completeness, uniqueness, correctness và reconciliation** cần thiết đã đạt theo phiên bản quy tắc hiện hành.
- [ ] **Data Owner/Steward** hoặc đầu mối có thẩm quyền đã xác nhận dữ liệu được phép sử dụng khi ảnh hưởng nghiệp vụ.
- [ ] **Publication status** được chuyển đúng trạng thái; consumer không còn truy cập bản sai qua cache, view hoặc export cần xử lý.
- [ ] Downstream quan trọng đã được xác minh hoặc được ghi nhận là **open residual impact** với Owner chịu trách nhiệm rõ ràng.
- [ ] Consumer nhận thông báo cuối, biết kỳ dữ liệu nào dùng được và có cần làm mới báo cáo trước đó không.
- [ ] Incident record lưu run IDs, snapshot đầu vào/đầu ra, kết quả quality check, thao tác khôi phục và timeline.
- [ ] Hành động phòng ngừa có người phụ trách và hạn thực hiện.

**Resolved** khác **follow-up completed**: incident có thể đóng khi dịch vụ đã phục hồi và ảnh hưởng được kiểm soát, trong khi hành động sửa nguyên nhân dài hạn vẫn mở trong backlog có Owner. Nếu còn nguy cơ tái diễn cao, ghi rõ điều kiện giám sát tạm và quyết định rủi ro của người có thẩm quyền.

## 13. Post-incident review không đổ lỗi

Buổi tổng kết sau sự cố hướng tới cải thiện hệ thống, không quy trách nhiệm cá nhân theo cảm tính. Phân biệt **trigger** trực tiếp, **yếu tố góp phần** và **lỗ hổng phát hiện/quy trình**:

| Câu hỏi | Ví dụ trả lời có giá trị |
|---|---|
| Điều gì xảy ra và ai bị ảnh hưởng? | Pipeline doanh thu trễ SLO 65 phút, chặn công bố kỳ 15/12 cho Finance |
| Vì sao phát hiện lúc đó? | Freshness alert kích hoạt sau 3 phút vi phạm SLO; chưa có cảnh báo lag upstream đủ sớm |
| Điều gì làm khắc phục chậm? | Chưa có runbook backfill hoàn tiền được diễn tập; cần xác minh idempotency |
| Điều gì ngăn lan rộng? | Guardrail không công bố model gold khi reconciliation chưa đạt |
| Consumer nhận được thông tin có ích không? | Ban đầu có cảnh báo không dùng kỳ sai, nhưng chưa nêu rõ export downstream phải refresh |
| Cần thay đổi hệ thống ra sao? | Bổ sung cảnh báo lag nguồn, test late refund, cập nhật runbook, thông báo cho owner export |

Một action item tốt có **người chịu trách nhiệm, thay đổi cụ thể, hạn hoàn thành và cách chứng minh hiệu quả**. Ví dụ: “Bổ sung kiểm thử sự kiện hoàn tiền đến muộn trong CI; kết quả chặn merge khi tổng doanh thu bị đếm sai”, rõ hơn câu “cần kiểm tra tốt hơn”.

### Chỉ số vận hành hữu ích

| Chỉ số | Định nghĩa phải thống nhất | Điều cần tránh |
|---|---|---|
| **Time to detect** | Khoảng từ lúc lỗi/vi phạm SLO bắt đầu đến phát hiện | Dùng lúc tạo ticket thay cho lúc phát sinh mà không ghi rõ |
| **Time to acknowledge** | Khoảng từ alert/được giao đến khi người trực xác nhận | Nhầm phản hồi tự động với có người nhận xử lý |
| **Time to mitigate** | Khoảng đến lúc ảnh hưởng được giảm | Đánh đồng mitigation với dữ liệu đã hoàn toàn đúng |
| **Time to restore/resolve** | Khoảng đến khi consumer được phục hồi theo tiêu chí | Đóng ngay lúc Spark job succeeded |
| **Số incident tái diễn** | Sự cố có cùng yếu tố nguyên nhân qua kỳ | Chỉ đếm theo tên alert thay vì nguyên nhân |
| **Consumer notification timeliness** | Thời gian từ declare đến thông báo ban đầu và tỷ lệ cập nhật đúng lịch | Đo số tin nhắn mà không đánh giá nội dung có đúng |
| **Quality escape rate** | Lần dữ liệu sai lọt tới consumer trước khi được phát hiện/chặn | Đo mỗi incident nội bộ mà bỏ sót lỗi do consumer phát hiện |

Không dùng các chỉ số để thúc ép nhóm trực đóng incident trước khi có bằng chứng. Mục tiêu là rút ngắn **ảnh hưởng thực tế** và giảm lỗi lặp lại.

## 14. Bài thực hành: điều phối sự cố doanh thu nhiều consumer

### Bối cảnh

Một hệ thống giả định gồm:

- **orders_events:** topic ingestion từ nguồn đơn hàng, được Spark xử lý về **silver.orders_clean**.
- **silver.refunds_clean:** nguồn hoàn tiền có thể đến muộn.
- **fct_revenue_daily:** model dbt tính bảng **gold.revenue_daily** theo ngày và vùng.
- **Revenue Overview:** dashboard do BI quản lý; **Finance Close:** quy trình khóa số liệu cuối ngày; **Demand Forecast:** pipeline dự báo nhận số liệu gold.

SLO: dữ liệu ngày trước phải sẵn sàng trước **08:30 Asia/Ho_Chi_Minh**. Lúc **08:35**, gold thiếu một phần khoản hoàn tiền của ngày 15/12; job dbt báo **succeeded**, nhưng reconciliation kiểm tra số liệu với nguồn đáng tin cậy **failed**. Lúc **08:42**, đội BI cho biết Revenue Overview đã hiển thị phiên bản chưa được chấp thuận trong khoảng thời gian ngắn. Đội Finance chưa khóa kỳ, còn Demand Forecast có lịch đọc lúc **09:00**. Nhóm Data Engineering xác nhận có thể phải backfill, nhưng chưa kiểm tra xong idempotency. Không có ETA chắc chắn.

Tổ chức giả định có các nhóm: **data-operations-oncall**, **data-engineering**, **finance-data-owners**, **finance-data-stewards**, **bi-team**, **forecast-owners**, **data-support**.

### Yêu cầu tự làm

1. Đề xuất severity và lý do theo tác động tới consumer, đồng thời nêu thông tin nào còn thiếu để xác nhận mức độ.
2. Phân công **IC, Technical Lead, Data Owner/Steward, Communications Lead** và đầu mối của BI, Forecast; nêu quyết định nào nhóm kỹ thuật không tự đưa ra.
3. Viết thông báo ban đầu cho ba consumer, nêu **kỳ dữ liệu, trạng thái chất lượng, hành động tạm** và thời điểm cập nhật kế tiếp; **không tự tạo ETA**.
4. Đề xuất **ba bước kiểm tra chỉ đọc** và **ba điều kiện phải đạt** trước khi backfill/công bố lại.
5. Nêu cách xử lý trường hợp Revenue Overview đã hiển thị dữ liệu sai và Forecast sắp đọc dữ liệu chưa đạt kiểm thử.
6. Xác định **năm mốc** cần lưu trong incident timeline và ít nhất **ba hành động phòng ngừa** sau khi sự cố khép lại.

Hãy tự xây phương án trước khi xem phần đối chiếu.

### Gợi ý tự đối chiếu

**1. Severity:** có thể tạm phân loại **SEV2** vì data product Finance bị sai và có consumer đã xem số liệu không đạt kiểm thử; cần xác nhận số liệu có được dùng ra quyết định hay phát hành ra ngoài chưa, các kỳ/vùng bị ảnh hưởng và mức độ khẩn của Finance Close. Nâng severity theo chính sách nếu ảnh hưởng tăng.

**2. Vai trò:** **data-operations-oncall** làm IC, **data-engineering** dẫn xử lý, **finance-data-owners** quyết định nghiệp vụ, **finance-data-stewards** đối soát, **data-support** phụ trách thông báo; **bi-team** và **forecast-owners** xác nhận trạng thái consumer. Nhóm kỹ thuật không tự quyết báo cáo sai vẫn được dùng hoặc thay định nghĩa doanh thu.

**3. Thông báo:** ghi rõ **gold.revenue_daily kỳ 15/12** chưa đạt reconciliation; **Revenue Overview** có thể hiển thị số liệu chưa xác minh, đề nghị tạm dừng sử dụng để quyết định; **Finance Close** chưa khóa số liệu; **Demand Forecast** cần tạm giữ run 09:00 hoặc dùng input dự phòng nếu Owner đã phê duyệt. Nêu incident ID, nhóm liên hệ và một mốc cập nhật tiếp theo thực tế, ví dụ 09:15; không hứa xử lý xong lúc 09:15.

**4. Chẩn đoán:** đối chiếu snapshot/cập nhật nguồn hoàn tiền; xem run log/dbt results cùng chất lượng dữ liệu; kiểm tra lịch/job/partition đang chạy và output hiện tại. Trước khi backfill phải biết phạm vi đầu vào và partition, kiểm tra idempotency/trùng lặp, không có run cạnh tranh và có quyền/phê duyệt thao tác. Trước công bố lại cần test chất lượng, đối soát với nguồn hợp lệ và xác nhận của nhóm nghiệp vụ khi liên quan.

**5. Consumer:** BI gắn cảnh báo với dashboard và kiểm tra bản báo cáo từng xuất; Forecast Owner giữ lần chạy 09:00 hoặc chọn input đã được xác nhận theo phương án được duyệt. Sau khôi phục, refresh/reprocess các bản downstream cần thiết và thông báo phạm vi đã được điều chỉnh.

**6. Timeline:** vi phạm SLO/phát sinh lỗi, phát hiện, xác nhận/declare, thời điểm containment/thông báo, thời điểm backfill và kiểm chứng, thời điểm consumer phục hồi. Phòng ngừa gồm kiểm thử late refund, giữ publish gate theo reconciliation, cảnh báo upstream freshness sớm, sửa runbook idempotent backfill và kiểm tra lineage/consumer notification.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Đánh đồng job xanh với dữ liệu đúng | Công bố số liệu không đạt chất lượng | Tách execution, validation và publication status |
| Chỉ định một “người sửa lỗi” nhưng không có IC | Quyết định phân tán, thông báo trễ, thao tác chồng chéo | Phân vai điều phối, kỹ thuật, nghiệp vụ và truyền thông |
| Chọn severity theo số dòng log lỗi | Bỏ qua tác động nhỏ về kỹ thuật nhưng lớn về nghiệp vụ | Đánh giá sản phẩm, consumer và quyết định bị ảnh hưởng |
| Gửi ETA đoán trước | Consumer ra quyết định sai và mất tin tưởng | Công bố lịch cập nhật, chỉ đưa ETA có bằng chứng và điều kiện |
| Mỗi downstream tự gửi alert như incident riêng | Nhiều đội làm trùng và thiếu bức tranh chung | Dùng incident ID tập trung, liên kết lineage và các task |
| Retry/backfill khi chưa kiểm tra idempotency | Trùng dữ liệu, ghi đè partition, nhân rộng ảnh hưởng | Dùng runbook, khóa phạm vi, phê duyệt và kiểm chứng trước thao tác |
| Không thông báo khi chưa biết nguyên nhân | Consumer tiếp tục dùng dữ liệu đáng nghi | Báo điều đã biết, điều chưa biết, hướng dẫn tạm và mốc cập nhật |
| Đóng incident sau khi sửa một job | Dashboard, export hoặc forecast vẫn chứa dữ liệu cũ | Xác nhận đầu ra và consumer trọng yếu trước khi resolve |
| Postmortem chỉ nêu lỗi cá nhân | Không sửa hệ thống và quy trình gây lặp lỗi | Xác định yếu tố góp phần, action item có Owner và bằng chứng |
| Chép payload hoặc PII vào ticket mở rộng | Rủi ro bảo mật và lan truyền dữ liệu | Chỉ lưu ID kỹ thuật, thống kê phù hợp và link có phân quyền |

## 16. Checklist vận hành incident Data Engineering

- [ ] Có **điểm tiếp nhận alert/ticket**, danh bạ trực và người thay thế cập nhật.
- [ ] SLO, loại sự cố và mức severity dựa trên tác động tới **consumer** đã được định nghĩa.
- [ ] Khi khai báo incident có **ID, IC, Technical Lead, Owner/Steward, Communications Lead**.
- [ ] Mọi thay đổi trạng thái và quyết định quan trọng có timestamp, bằng chứng và người chịu trách nhiệm.
- [ ] Từ asset lỗi có thể tra **lineage, run, code/config version, snapshot và downstream** cần điều tra.
- [ ] Có hướng dẫn **containment** để hạn chế dữ liệu sai tiếp tục được công bố.
- [ ] Retry, replay, backfill và rollback có tiền kiểm, phạm vi, quyền phê duyệt và điều kiện dừng.
- [ ] Consumer được thông báo phạm vi, kỳ dữ liệu, rủi ro, hành động tạm và **lịch cập nhật tiếp theo**.
- [ ] Khi chưa chắc nguyên nhân hoặc ETA, nội dung truyền thông ghi rõ **điều chưa xác nhận**.
- [ ] **Execution succeeded** không thay thế bằng chứng quality/reconciliation đạt.
- [ ] Trước khi resolve, xác nhận **dữ liệu, publication status và các consumer trọng yếu** đã phục hồi.
- [ ] Sau incident, review có action item, Owner, hạn xử lý và kiểm tra hiệu quả, không đổ lỗi cá nhân.

**Điểm cần nhớ:** quản lý sự cố dữ liệu là quản lý **ảnh hưởng lên người sử dụng dữ liệu** xuyên suốt các lớp ingestion, biến đổi, công bố và downstream. Phân vai rõ ràng giúp nhóm hành động nhất quán; lineage và kiểm thử cung cấp bằng chứng; truyền thông đúng lúc giúp consumer tránh quyết định trên dữ liệu sai. Một incident chỉ thực sự được giải quyết khi dữ liệu đáng tin được khôi phục và người sử dụng biết chính xác điều gì đã thay đổi.
