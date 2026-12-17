# So sánh chi phí với giá trị và SLO của sản phẩm dữ liệu

Một pipeline Spark hoàn thành trong 4 phút thay vì 10 phút nghe có vẻ tốt, nhưng nếu phải duy trì cụm máy gấp ba lần chi phí trong khi dashboard chỉ cần làm mới mỗi sáng, đó chưa chắc là lựa chọn đúng. Ngược lại, một pipeline rẻ hơn 25% có thể là quyết định tồi nếu nó làm báo cáo tài chính đến muộn, dữ liệu thiếu bản ghi hoặc consumer phải xử lý sự cố thủ công.

Vì vậy, khi tối ưu **hiệu năng và chi phí**, kỹ sư Data Engineering không chỉ hỏi “chạy nhanh hơn bao nhiêu?” hay “giảm được bao nhiêu tiền máy chủ?”, mà cần so sánh đồng thời:

1. **Giá trị của sản phẩm dữ liệu:** ai sử dụng, quyết định/quy trình nào được cải thiện, tác động có thể đo được là gì?
2. **Chi phí toàn vòng đời:** bao gồm xử lý, lưu trữ, truyền dữ liệu, vận hành, giám sát, thay đổi và khôi phục.
3. **Mức phục vụ đã cam kết:** dữ liệu có đúng hạn, đủ, chính xác, sẵn sàng và an toàn theo **SLO** hay không?

Đây là bài trong chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**. Các tình huống gắn với warehouse/lakehouse, thu thập dữ liệu batch và streaming, Spark, dbt, điều phối, kiểm thử chất lượng và DataOps. Các mức chi phí, giá trị và SLO trong bài đều là **số liệu giả định dùng để học**, không phải báo giá hay ngưỡng áp dụng chung.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định một **data product** cùng consumer, mục đích nghiệp vụ và phạm vi chi phí cần tính.
2. Phân biệt các thước đo chi phí hạ tầng, **TCO**, **unit economics** và giá trị thực tế của dữ liệu.
3. Định nghĩa các **SLI/SLO** về độ mới, chất lượng, tính sẵn sàng và độ trễ đủ chính xác để so sánh phương án.
4. Tính chi phí trên mỗi lần giao dữ liệu đạt cam kết và so sánh **chi phí cận biên** để cải thiện SLO.
5. Thiết kế một phép thử tối ưu có baseline, điều kiện tương đương, bằng chứng và ngưỡng chấp nhận.
6. Đưa ra quyết định có xét rủi ro, độ tin cậy, chi phí vận hành và khả năng tăng trưởng, thay vì chỉ chọn phương án rẻ nhất.

## 2. Đơn vị so sánh phải là sản phẩm dữ liệu, không chỉ một job

Giả sử doanh nghiệp có sản phẩm dữ liệu **Revenue Insights**:

- **Nguồn:** đơn hàng từ ứng dụng, CDC/event stream và dữ liệu thanh toán.
- **Xử lý:** Spark chuẩn hóa và hợp nhất; dbt tạo bảng mart.
- **Đầu ra:** các bảng doanh thu, dashboard và API báo cáo.
- **Consumer:** nhóm Tài chính, vận hành kinh doanh và báo cáo quản trị.
- **Cam kết:** mỗi lần công bố đúng kỳ phải đến hạn, qua kiểm tra chất lượng và có thể truy vấn.

~~~mermaid
flowchart LR
    A["Ứng dụng / CDC / Kafka"] --> B["Spark ingest & transform"]
    B --> C["Lakehouse bronze / silver"]
    C --> D["dbt / warehouse mart"]
    D --> E["Dashboard / API / quyết định"]
    F["Chi phí compute, storage, network, vận hành"] -. "Đo và phân bổ" .-> B
    F -. "Đo và phân bổ" .-> C
    F -. "Đo và phân bổ" .-> D
    G["SLO: đúng hạn, chất lượng, sẵn sàng"] -. "Kiểm chứng" .-> D
    H["Giá trị: tiết kiệm thời gian, giảm lỗi, quyết định tốt"] -. "Đối chiếu" .-> E
~~~

Nếu chỉ nhìn hóa đơn Spark, nhóm có thể bỏ qua chi phí query warehouse, lưu snapshot, backup, egress, lịch chạy điều phối, bảo trì job và nhân sự trực sự cố. Nếu chỉ nhìn chi phí dashboard, cũng có thể bỏ qua các tài sản upstream đang phục vụ nhiều sản phẩm khác.

### 2.1. Các ranh giới cần chốt trước khi so sánh

| Yếu tố | Câu hỏi cần thống nhất | Ví dụ |
| --- | --- | --- |
| **Sản phẩm** | Tài sản/đầu ra nào được coi là cùng một sản phẩm? | Revenue Insights gồm mart doanh thu và API đã công bố. |
| **Thời gian** | So một ngày, tháng hay kỳ 90 ngày? | Một tháng giả định có 1.000 mốc công bố đến hạn. |
| **Khối lượng** | Bao nhiêu event, GB, partition, query, consumer? | Cùng số lần giao và lượng dữ liệu trong phép thử. |
| **Chất lượng** | Tỷ lệ đủ/đúng, dữ liệu được phép loại, quy tắc đối soát? | Một publication chỉ hợp lệ khi kiểm tra bắt buộc PASS. |
| **Phạm vi giá** | Có tính hạ tầng chung, lao động, phí mạng, backup không? | TCO phân bổ theo sản phẩm với nguồn số liệu rõ. |
| **SLO** | Đúng hạn và sẵn sàng nghĩa là gì? | Partition đọc được trước deadline và quality PASS. |
| **Giá trị** | Lợi ích thuộc về ai và được đo bằng cách nào? | Giảm thời gian tổng hợp báo cáo hoặc tránh quyết định dựa trên dữ liệu trễ. |

**Không so sánh một pipeline tạo dữ liệu đầy đủ với pipeline khác chỉ xử lý 70% dữ liệu** rồi kết luận phương án thứ hai hiệu quả hơn vì rẻ. Đầu ra, nghĩa nghiệp vụ và các ràng buộc an toàn phải tương đương hoặc phần khác biệt phải được công khai.

## 3. Hiểu tổng chi phí sở hữu (TCO) của sản phẩm dữ liệu

Chi phí một sản phẩm dữ liệu có thể gồm:

| Nhóm chi phí | Thành phần thường gặp | Trình điều khiển chi phí (cost driver) |
| --- | --- | --- |
| **Thu thập/streaming** | Broker, CDC, API/ingest, message storage, connector. | Số event, bytes, partition, retention, connector run-time. |
| **Compute biến đổi** | Spark clusters/jobs, shuffle, executor, serverless processing. | vCPU/giờ, RAM/giờ, job duration, số lần chạy, retry, backfill. |
| **Warehouse/dbt** | Warehouse credits/slots/query processing; công cụ orchestration của dbt nếu có phí riêng. | Compute-time, bytes scanned, model runs, query concurrency. |
| **Lưu trữ** | Raw/silver/gold, snapshots, backup, phiên bản bảng, archive. | GB-tháng, thời hạn retention, số bản sao/file/phiên bản. |
| **Truyền dữ liệu** | Cross-region/cross-cloud transfer, egress, API responses. | GB truyền, số request, khu vực mạng. |
| **Nền tảng chung** | Orchestrator, monitoring/logging, catalog, secrets, IAM, CI/CD. | Số job, telemetry volume, users, quota hoặc khóa phân bổ được phê duyệt. |
| **Vận hành và thay đổi** | On-call, xử lý sự cố, kiểm thử, nâng cấp, migration, bảo trì. | Giờ công, tần suất sự cố, nợ kỹ thuật. |
| **Rủi ro/khắc phục** | Backfill, tái xử lý, chi phí gián đoạn, phương án dự phòng. | Tần suất/độ dài sự cố và phần việc khôi phục có thể đo. |

Một cách mô hình hóa:

\[
\text{TCO trong kỳ}
= \text{chi phí trực tiếp}
+ \text{chi phí chung được phân bổ}
+ \text{vận hành}
+ \text{chi phí chuyển đổi phân bổ theo kỳ}
\]

Mỗi đơn vị chi phí chỉ tính **một lần**. Ví dụ dbt chạy SQL trên warehouse: tiền xử lý truy vấn thường nằm ở hóa đơn **warehouse compute**; không được cộng thêm một lần “chi phí compute của dbt” cho chính cùng lượng tài nguyên đó. Nếu dùng dịch vụ dbt có phí riêng, chỉ cộng **phần phí dịch vụ riêng biệt**.

### 3.1. Phân biệt chi phí cố định, biến đổi và một lần

- **Cố định hoặc cam kết trước:** phí license, reserved capacity, một phần chi phí vận hành; không giảm ngay khi chạy ít hơn.
- **Biến đổi theo tải:** compute-time, bytes scan, storage và transfer tăng theo khối lượng sử dụng (nhưng không nhất thiết tuyến tính).
- **Chi phí một lần:** viết lại pipeline, di trú bảng, kiểm thử tương thích, backfill ban đầu; phải tách khỏi chi phí vận hành lặp lại.
- **Chi phí tránh được (avoidable cost):** phần tiền thực sự giảm nếu tắt/đổi một workload. Chỉ số “giảm số executor” không đồng nghĩa hóa đơn giảm nếu tài nguyên đã trả theo hợp đồng cố định.

Ví dụ, một cụm warehouse trả theo cam kết cả tháng có thể chưa giảm tiền khi một job chạy nhanh hơn 20%. Nhưng nếu tối ưu cho phép **thu nhỏ cụm hoặc tắt sớm** ở kỳ sau, khoản tiết kiệm mới có thể thực hiện được. Cần phân biệt **ước lượng năng lực tiết kiệm** và **tiền thực sự tiết kiệm**.

### 3.2. Tính chi phí sau khi phân bổ

Một cách phân bổ chi phí nền tảng chung:

\[
\text{shared cost của sản phẩm P}
= \text{shared cost pool}
\times \text{tỷ trọng driver của P}
\]

Giả sử pool giám sát/điều phối chung trong tháng là **2.000 USD**, Revenue Insights chiếm **60% số task-run chuẩn hóa theo trọng số đã thống nhất**. Phần phân bổ là **1.200 USD**. Con số này hỗ trợ báo cáo nội bộ, **không có nghĩa tổ chức tiết kiệm ngay 1.200 USD nếu xóa sản phẩm**. Muốn đánh giá tiết kiệm khi bỏ sản phẩm cần biết khoản nào thực sự tránh được.

Driver phân bổ cần công khai: runtime, tài nguyên tiêu thụ, dung lượng telemetry hay chi phí cố định trên mỗi sản phẩm. Nếu vừa phân bổ pool cho sản phẩm, vừa cộng nguyên pool vào tổng TCO của từng sản phẩm, bạn đã **đếm trùng**.

## 4. Unit economics: chi phí trên một đơn vị hữu ích

Tổng tiền hàng tháng cho biết ngân sách, nhưng chưa đủ để so một sản phẩm đang mở rộng với một sản phẩm có lượng truy cập cố định. **Unit economics** liên kết chi phí với đơn vị đầu ra hoặc mức dịch vụ có ích.

| Thước đo | Công thức gợi ý | Dùng khi nào? |
| --- | --- | --- |
| **Cost per ingested GB** | Chi phí ingest / GB đầu vào hợp lệ. | Đánh giá chi phí thu thập; cần đồng nhất định nghĩa GB. |
| **Cost per million valid events** | Chi phí xử lý / số event hợp lệ × 1.000.000. | So các luồng streaming có tải khác nhau. |
| **Cost per successful publication** | Chi phí sản phẩm / số lần công bố hợp lệ. | Sản phẩm batch theo lịch và bản báo cáo. |
| **Cost per on-time valid publication** | Chi phí sản phẩm / số lần giao đúng hạn **và** đạt quality gate. | So chi phí với SLO giao dữ liệu. |
| **Cost per accepted query** | Chi phí phục vụ truy vấn / số truy vấn hoàn tất đạt điều kiện. | Sản phẩm dữ liệu có workload truy vấn tương đối đồng nhất. |
| **Cost per active consumer** | Chi phí sản phẩm / số consumer thực sự sử dụng theo định nghĩa. | Đánh giá quy mô sử dụng; không tự phản ánh giá trị từng consumer. |

Ví dụ, cùng một chi phí có thể tạo ra một triệu sự kiện nhưng một nửa không hợp lệ; **chi phí trên một triệu sự kiện nhận vào** có thể thấp trong khi **chi phí trên một triệu sự kiện hợp lệ** lại cao. Vì thế cần xác định chính xác *đầu ra hữu ích*.

**Tránh lạm dụng một chỉ số:** cost per query có thể thấp hơn khi gộp query nhưng thời gian chờ tăng; cost per GB có thể giảm khi bỏ bớt data-quality checks; cost per publication có thể “đẹp” hơn bằng cách giảm tần suất công bố trái yêu cầu. Unit cost phải được đánh giá **cùng SLO, tính đúng và khối lượng có giá trị thực**.

## 5. Gắn chi phí với SLI/SLO của sản phẩm

**SLI (Service Level Indicator)** là phép đo về mức phục vụ; **SLO (Service Level Objective)** là mục tiêu áp trên SLI. Không phải mọi chỉ số hiệu năng nội bộ đều là điều consumer thực sự cần.

| Nhu cầu consumer | SLI có thể kiểm tra | SLO minh họa |
| --- | --- | --- |
| Báo cáo có dữ liệu đúng giờ | Tỷ lệ mốc công bố **available trước deadline và quality PASS**. | Ít nhất 99,5% trong tháng. |
| Truy vấn phục vụ phân tích | Phân phối latency truy vấn hợp lệ. | p95 dưới 5 giây với tập truy vấn đã định nghĩa. |
| Dữ liệu không bị thiếu | Tỷ lệ bản ghi/partition đầy đủ so với nguồn có thể đối soát. | Đạt ngưỡng completeness đã được data owner chấp thuận. |
| Streaming đủ mới | Tỷ lệ event hợp lệ có đầu ra trong ngưỡng event-to-availability latency. | Ít nhất 99% trong 2 phút trên cửa sổ được thống nhất. |
| Độ tin cậy khi công bố | Tỷ lệ logical publication đạt quality và sẵn sàng truy vấn. | Ngưỡng tính theo số kỳ bắt buộc, không chỉ task SUCCESS. |

SLO phải mô tả **mẫu số**, mốc giờ, múi giờ, cửa sổ đánh giá, quy tắc dữ liệu đến muộn, ngoại lệ và cách đo. Ví dụ:

> Trong một tháng, có **1.000 mốc công bố bắt buộc** của Revenue Insights. Mỗi mốc được xem là đạt khi dữ liệu tương ứng **có thể truy vấn trước hoặc đúng deadline và vượt quality checks bắt buộc**. SLO là **tỷ lệ đạt ≥ 99,5%**.

Ở mẫu số 1.000, số lần vi phạm tối đa được cho phép bởi mục tiêu là:

\[
1.000\times(1-0,995)=5\ \text{mốc công bố}
\]

Một job được Airflow đánh dấu SUCCESS nhưng dữ liệu chưa commit hoặc vẫn sai chất lượng **không phải** lần giao đạt SLO. Một lần retry làm job thành công sau deadline cũng không được tính là **đúng hạn**. Khi chưa có mốc công bố đến hạn, tỷ lệ phải được biểu diễn **N/A**, không tự coi là 100%.

### 5.1. Đừng tối ưu theo mức mục tiêu mà bỏ rủi ro

SLO là **điều kiện thiết kế và ưu tiên**, không phải lý do để cố ý tiêu hết error budget. Một phương án vừa đạt 99,5% trên dữ liệu tháng trước có thể dễ vi phạm trong tháng cao điểm. Khi so sánh, hãy xem cả:

- Phân phối sự cố và thời gian phục hồi, không chỉ phần trăm trung bình.
- **p95/p99** của độ trễ trên cửa sổ có đủ mẫu; tail latency quan trọng với consumer.
- Biến động tải, nhu cầu backfill, nguồn trễ và hành vi khi retry.
- Dữ liệu chất lượng, quyền riêng tư, phân quyền, lưu giữ và các nghĩa vụ bắt buộc khác.

**Không đánh đổi an toàn hoặc tính chính xác để đạt cost target.** Một phương án rẻ nhưng sai định nghĩa doanh thu không thể được coi là tối ưu chỉ vì runtime nhanh.

## 6. Giá trị của dữ liệu: từ lượt truy cập đến tác động có thể đo

Giá trị của một sản phẩm dữ liệu không đồng nhất với doanh thu từ một sản phẩm thương mại. Nhiều data product là hạ tầng nội bộ; lợi ích của chúng thường là **giảm thời gian làm việc, ra quyết định sớm, giảm rủi ro, cải thiện chất lượng phục vụ hoặc giúp thực hiện nghĩa vụ vận hành**.

| Loại giá trị | Thước đo có thể thử | Cần lưu ý |
| --- | --- | --- |
| **Giảm thao tác thủ công** | Giờ chuẩn bị báo cáo tránh được × chi phí giờ thực tế liên quan. | Giờ được giải phóng không luôn biến thành tiền tiết kiệm ngay; phân biệt tiết kiệm chi phí và tăng năng lực làm việc. |
| **Ra quyết định kịp thời** | Số quyết định/kỳ được đưa ra trước hạn; ảnh hưởng KPI sau thay đổi. | Cần bằng chứng liên hệ/quan hệ nhân quả, không gán toàn bộ doanh thu cho một dashboard. |
| **Giảm sai sót** | Số lỗi báo cáo, đối soát lại hoặc sự cố số liệu đã tránh được. | Không tính một sự cố vừa là chi phí giờ công vừa là khoản “giá trị tránh mất” trùng nhau. |
| **Tăng năng lực phân tích** | Người dùng hoạt động, câu hỏi nghiệp vụ được trả lời, mức tái sử dụng. | Usage là tín hiệu về việc được dùng, **không tự chứng minh giá trị**. |
| **Độ tin cậy và tuân thủ** | Phạm vi quy trình thiết yếu được phục vụ, báo cáo đúng hạn, kết quả kiểm toán. | Một phần yêu cầu là **ràng buộc bắt buộc**, không thể quy đổi giản đơn thành lợi ích tiền tệ. |

Có thể mô hình hóa giá trị kinh tế ròng giả định:

\[
\text{Giá trị ròng ước lượng}
= \text{lợi ích kinh tế có thể quy thuộc}
- \text{TCO}
\]

Tuy nhiên, đây **không phải một phép đo ROI đáng tin nếu lợi ích chỉ được phỏng đoán**. Cần phân biệt:

1. **Giá trị đo được:** đã có baseline, log nghiệp vụ, timesheet/sự kiện, nhóm đối chứng hoặc bằng chứng đáng tin.
2. **Giá trị ước tính:** giả định mô hình, có khoảng bất định và người phê duyệt.
3. **Giá trị chưa quy tiền:** cải thiện trải nghiệm, giảm rủi ro, yêu cầu bắt buộc; ghi riêng thay vì tự gán số USD không có cơ sở.

### 6.1. Đánh giá tác động không được đếm hai lần

Giả sử tự động hóa báo cáo giúp giảm 100 giờ thao tác mỗi tháng. Nếu tính **100 giờ × giá giờ công** thành lợi ích, không nên lại cộng toàn bộ số giờ đó vào một khoản “tránh sai sót” trùng tác động. Cũng không nên cộng toàn bộ mức tăng doanh thu của doanh nghiệp cho pipeline mới nếu còn các thay đổi marketing, giá bán hoặc chính sách vận hành.

Phương pháp tốt có thể là **thử nghiệm trước–sau có kiểm soát**, so sánh nhóm sử dụng và không sử dụng khi phù hợp, hoặc phân tích chuỗi thời gian có ghi biến gây nhiễu. Nếu chưa đủ bằng chứng, nói rõ là **ước lượng** và báo kết quả trong nhiều kịch bản.

## 7. Ví dụ đầy đủ: ba phương án vận hành một data product

Giả sử Revenue Insights có **1.000 mốc công bố đến hạn trong một tháng** từ tập bảng đầu ra đã thống nhất. Tải đầu vào, định nghĩa dữ liệu, nhóm consumer, quyền truy cập, kiểm tra chất lượng và phạm vi kế toán **giữ như nhau** ở ba phương án. Có ba lựa chọn vận hành:

- **A – Tiết kiệm tài nguyên tối đa:** xử lý ít song song, giảm một phần năng lực dự phòng.
- **B – Cân bằng:** tối ưu incremental processing, lịch job, kích thước cluster và giữ năng lực đủ cho SLO.
- **C – Dự phòng mạnh:** dành nhiều compute và năng lực phục vụ hơn để giảm thêm số kỳ trễ.

### 7.1. Chi phí tháng được giả định và phân bổ nhất quán

Đơn vị: **USD/tháng**. Các khoản không phải giá thị trường, chỉ là con số minh họa để tính toán.

| Thành phần TCO | A | B | C |
| --- | ---: | ---: | ---: |
| Thu thập và biến đổi bằng Spark | 1.700 | 1.900 | 2.800 |
| Warehouse/dbt compute và query | 1.100 | 1.200 | 2.300 |
| Storage, snapshot và backup | 500 | 550 | 700 |
| Network/egress | 150 | 150 | 200 |
| Nền tảng chung/monitoring phân bổ | 350 | 500 | 500 |
| Công vận hành, bảo trì phân bổ | 400 | 500 | 500 |
| **Tổng TCO** | **4.200** | **4.800** | **7.000** |

Trong bảng này, warehouse compute đã bao gồm chi phí SQL thực thi từ dbt; không cộng thêm lần nữa. Các khoản lao động và nền tảng chung đã được phân bổ theo **cùng nguyên tắc** ở cả ba phương án. **Chi phí chuyển đổi ban đầu và rủi ro triển khai chưa nằm trong bảng**; muốn quyết định đầu tư thực sự cần cộng chúng vào kỳ hoàn vốn hoặc kế hoạch nhiều tháng.

### 7.2. Kết quả SLO và giá trị giả định

Giả sử các phương án được đo trên workload tương đương và có số mốc công bố đạt điều kiện như sau. **Giá trị kinh tế gộp** là ước lượng giả định đã được nhóm nghiệp vụ đưa ra để thực hành cách tính, chưa phải kết quả nghiên cứu nhân quả:

| Chỉ số tháng | A | B | C |
| --- | ---: | ---: | ---: |
| Mốc công bố đến hạn | 1.000 | 1.000 | 1.000 |
| Mốc công bố đúng hạn và quality PASS | 965 | 995 | 998 |
| Mốc không đạt | 35 | 5 | 2 |
| **On-time valid rate** | **96,5%** | **99,5%** | **99,8%** |
| **Đạt SLO ≥ 99,5%?** | **Không** | **Có, sát ngưỡng** | **Có** |
| Giá trị kinh tế gộp ước tính | 8.000 USD | 11.000 USD | 11.300 USD |
| Giá trị ròng ước tính (gộp − TCO) | 3.800 USD | 6.200 USD | 4.300 USD |

Tính **chi phí mỗi lần giao dữ liệu đúng hạn và hợp lệ**:

\[
\begin{aligned}
\text{A} &= 4.200/965 \approx 4,35\ \text{USD/lần}\\
\text{B} &= 4.800/995 \approx 4,82\ \text{USD/lần}\\
\text{C} &= 7.000/998 \approx 7,01\ \text{USD/lần}
\end{aligned}
\]

**Bài học:** A có chi phí trên một publication đạt cam kết thấp hơn B, nhưng **không đạt SLO**. Chi phí đơn vị thấp **không cứu được** phương án vi phạm yêu cầu tối thiểu. C đạt SLO cao hơn B, nhưng khoản tăng chi phí cần được so với giá trị của mức tin cậy bổ sung.

### 7.3. Tính lợi ích cận biên của từng lần nâng SLO

Chuyển **A → B**:

- Tăng chi phí: **4.800 − 4.200 = 600 USD/tháng**.
- Tăng số lần giao đạt cam kết: **995 − 965 = 30**.
- Chi phí cận biên trên một lần giao đúng hạn bổ sung: **600/30 = 20 USD**.
- Tăng giá trị gộp ước tính: **11.000 − 8.000 = 3.000 USD/tháng**.
- Tăng giá trị ròng ước tính: **3.000 − 600 = 2.400 USD/tháng**.

Chuyển **B → C**:

- Tăng chi phí: **7.000 − 4.800 = 2.200 USD/tháng**.
- Tăng số lần giao đạt cam kết: **998 − 995 = 3**.
- Chi phí cận biên: **2.200/3 ≈ 733,33 USD** trên một lần giao đúng hạn bổ sung.
- Tăng giá trị gộp ước tính: **11.300 − 11.000 = 300 USD/tháng**.
- Thay đổi giá trị ròng ước tính: **300 − 2.200 = −1.900 USD/tháng**.

Với các giả định này, **B là phương án có lợi nhất trong nhóm đáp ứng SLO**, nhưng **chưa thể ra quyết định chỉ từ các bảng**. B vừa chạm ngưỡng nên phải thử biến động tải, sự cố đỉnh và độ chắc chắn của số liệu; C có thể hợp lý nếu vài lần trễ cuối cùng có hậu quả rất lớn mà mô hình giá trị 11.300 USD chưa phản ánh.

Không được diễn giải “C đắt hơn 733,33 USD/lần” như chi phí cho *mọi* publication. Đây là **chi phí cận biên của ba lần giao đạt thêm so với B** trong ví dụ, không phải unit cost trung bình của C.

## 8. Sai lầm khi chỉ tối ưu chi phí mà không đo SLO

Các biện pháp giảm giá có thể có tác dụng phụ:

| Quyết định | Khoản chi có thể giảm | Tác động SLO và chất lượng cần kiểm tra |
| --- | --- | --- |
| Giảm Spark executors / cluster size | vCPU/RAM-hours | Thời gian hoàn tất, backlog, retry, OOM, rủi ro vượt deadline. |
| Giảm tần suất micro-batch / refresh | Compute và overhead mỗi lần chạy | Độ trễ end-to-end, freshness đối với consumer. |
| Tăng kích thước batch | Chi phí cố định mỗi batch, I/O efficiency | Tail latency, thời gian xếp hàng, chi phí backfill và khả năng phục hồi. |
| Giảm partition/compaction | Chi phí job bảo trì | Small-file overhead, thời gian query, số file/object calls. |
| Rút ngắn retention/snapshot | GB-tháng storage | Đáp ứng replay, audit, recovery, privacy/legal hold và dữ liệu đến muộn. |
| Giảm data tests hoặc monitoring | Compute/checks/telemetry | Sai số liệu khó phát hiện, thiếu bằng chứng quality PASS, giảm khả năng phục hồi. |
| Cache/materialized view | Chi phí query lặp lại | Chi phí storage/refresh, stale data, nhất quán khi upstream đính chính. |
| Tăng dbt concurrency | Giảm thời gian chờ của một job trong điều kiện phù hợp | Tranh chấp warehouse, query queuing, tăng tổng chi phí và ảnh hưởng consumer khác. |

**Tối ưu đúng** không phải xóa bừa bước kiểm tra, lưu trữ hoặc giám sát, mà là loại bỏ **công việc không tạo giá trị** và phân bổ nguồn lực theo mức cam kết cần thiết.

### 8.1. Các hướng tối ưu thường đáng kiểm nghiệm

1. **Giảm khối lượng đọc/ghi không cần thiết:** predicate pushdown, column pruning, partition pruning, incremental materialization và giới hạn backfill.
2. **Giảm shuffle/skew:** chọn join phù hợp, cân bằng partition, hạn chế collect dữ liệu lớn, tối ưu state trong Spark.
3. **Quản lý file nhỏ và phiên bản bảng:** compaction theo nhu cầu truy vấn, retention snapshot đúng chính sách, không chạy cleanup quá dày.
4. **Lập lịch phù hợp SLO:** đặt batch sát thời điểm cần nhưng còn thời gian buffer, dùng warehouse auto-suspend khi phù hợp, giảm cạnh tranh giữa job ưu tiên khác nhau.
5. **Tối ưu đường phục vụ:** bảng tổng hợp, materialized view hoặc caching cho truy vấn lặp lại nếu có thể duy trì freshness/nhất quán.
6. **Chi tiêu theo độ quan trọng:** phân tầng dịch vụ, giới hạn tài nguyên cho ad-hoc queries và môi trường dev, dành năng lực dự phòng cho sản phẩm quan trọng.

**Đo sau thay đổi:** một cải tiến Spark giảm runtime nhưng khiến warehouse downstream phải scan thêm TB dữ liệu có thể làm **TCO toàn sản phẩm tăng**. Cần tính cả chuỗi upstream/downstream theo lineage, không chỉ tài nguyên của bước được tối ưu.

## 9. Thiết kế phép thử so sánh A/B có bằng chứng

Muốn kết luận một thay đổi “giảm chi phí mà giữ SLO”, cần có phép thử đủ công bằng.

### 9.1. Chuẩn hóa điều kiện thí nghiệm

| Biến số | Cách kiểm soát |
| --- | --- |
| **Dữ liệu đầu vào** | Dùng cùng snapshot, số partition, phân phối khóa, tỷ lệ bản ghi lỗi và lịch dữ liệu đến muộn; không trộn ca backfill với ngày thường. |
| **Đầu ra và ngữ nghĩa** | Kiểm tra row counts, business keys, aggregate, null/quality rules, data contract và consumer regression. |
| **Tài nguyên và cấu hình** | Ghi kích thước cluster, Spark/warehouse version, dbt threads, giới hạn concurrency và storage format. |
| **Thời gian đo** | Cùng cửa sổ, timezone, thời điểm deadline; thử tải thông thường, cao điểm và khôi phục sau lỗi. |
| **Chi phí** | Dùng cùng nguồn hóa đơn/tariff, cách phân bổ hạ tầng, giờ công và phí network; tách một lần với lặp lại. |
| **Nhiễu từ bên ngoài** | Ghi các job dùng chung warehouse, thay đổi đầu vào, throttling, cache warm/cold và khối lượng truy vấn đồng thời. |
| **Bằng chứng** | Commit SHA, run ID, query/cluster metrics, billing tags, quality results, publication timestamps và consumer impact. |

Với cùng một hệ thống có seasonality, so một ngày giảm tải với ngày sale lớn sẽ dẫn tới kết luận sai. Có thể so nhiều ngày cùng loại, chạy replay cô lập hoặc đối chiếu một nhóm workload đại diện. Nếu dùng A/B production, phải bảo đảm dữ liệu không bị phát hành hai lần hoặc gây sai số liệu downstream.

### 9.2. Cổng chấp nhận một phương án tối ưu

~~~mermaid
flowchart TD
    A["Định nghĩa data product, baseline và SLO"] --> B["Đo cost + usage + quality + consumer impact"]
    B --> C["Đề xuất thay đổi và giả thuyết tiết kiệm"]
    C --> D["Thử trên workload/fixture tương đương"]
    D --> E{"Schema, ngữ nghĩa, quality và an toàn đạt?"}
    E -- "Không" --> F["Loại phương án / sửa thiết kế"]
    E -- "Có" --> G{"SLO đạt kể cả spike và retry?"}
    G -- "Không" --> F
    G -- "Có" --> H["So TCO, unit cost, giá trị và rủi ro"]
    H --> I["Phê duyệt, rollout có kiểm soát"]
    I --> J["Xác nhận hóa đơn thực, freshness, lỗi và drift sau triển khai"]
~~~

Đừng đặt tiêu chí **“giảm 20% chi phí”** cao hơn điều kiện **“không làm sai dữ liệu”**. Cũng đừng chấp nhận một kết quả thử nghiệm chi phí tốt nhưng chưa đo được khoản tiết kiệm **trên hóa đơn thực** hoặc chi phí vận hành phát sinh.

### 9.3. Một ma trận lựa chọn đủ để ra quyết định

Khi đánh giá, phân loại:

- **Điều kiện bắt buộc (gates):** chất lượng, bảo mật, quyền riêng tư, khả năng phục hồi, khả năng tương thích và SLO tối thiểu.
- **Thước đo để tối ưu:** TCO, cost per valid publication, cost/GB hợp lệ, chi phí cận biên để cải thiện SLO.
- **Giá trị:** KPI nghiệp vụ đã được xác nhận, mức sử dụng hữu ích, thời gian tiết kiệm/giảm sự cố có bằng chứng.
- **Bất định và rủi ro:** độ biến động tải, sự cố khó phát hiện, thay đổi giá dịch vụ, chi phí di trú, thời gian khôi phục.

Nếu hai phương án đều đạt các gates, một phương án rẻ hơn nhưng có rủi ro cao hơn cần được đánh giá với owner và consumer; không dùng điểm số tùy ý để che ràng buộc quan trọng.

## 10. Thu thập dữ liệu đo lường trong DataOps

Tối ưu chi phí có trách nhiệm đòi hỏi **cost attribution** gắn với metrics vận hành và metadata của bản dữ liệu được công bố.

### 10.1. Mô hình sự kiện và hóa đơn

Một bản ghi publication minh họa:

~~~json
{
  "product_id": "revenue-insights",
  "publication_slot_id": "slot-2026-12-15-001",
  "pipeline_run_id": "revenue-2026-12-15-r2",
  "code_commit": "f9c71ab",
  "dataset_version": "snapshot-1072",
  "deadline_at": "2026-12-16T07:00:00+07:00",
  "available_at": "2026-12-16T06:54:00+07:00",
  "quality_status": "PASS",
  "rows_written": 1580000,
  "input_gib": 12.5,
  "compute_cost_usd": 3.7,
  "cost_allocation_version": "2026-12-v1"
}
~~~

Đây là dữ liệu **giả định**. **compute_cost_usd** là số đã phân bổ/tính cho run theo mô hình cost; nó không tự đại diện toàn bộ TCO của publication. Snapshot/backup, shared platform cost và labor có thể được ghi ở bảng ledger riêng rồi quy về sản phẩm theo kỳ.

Một tập khóa liên kết quan trọng:

| Khóa/nhãn | Tác dụng |
| --- | --- |
| **product_id** | Tập hợp chi phí, consumer và SLO ở cấp data product. |
| **asset_id / partition / publication_slot_id** | Định danh đầu ra phải được giao theo lịch. |
| **run_id, attempt_id** | Xác định retry và tránh đếm trùng logical publication. |
| **code_commit / contract_version** | Gắn thay đổi với chi phí/chất lượng có thể giải thích. |
| **resource_tag / billing_account** | Gán tài nguyên compute/storage/network vào sản phẩm hoặc shared pool. |
| **cost_allocation_version** | Biết chi phí được phân bổ theo chính sách nào qua các kỳ. |

Một nguyên tắc quan trọng: **không đưa run_id, user ID hoặc các giá trị cardinality cao vào mọi nhãn metrics hệ thống quan sát**. Lưu chúng ở run metadata/logs/trace và dùng nhãn ít giá trị như sản phẩm, môi trường, workload class ở chuỗi thời gian.

### 10.2. SQL tính SLO phải bao gồm lần công bố bị thiếu

Ví dụ SQL sau dùng **hai bảng minh họa**:

- **ops.expected_publications(product_id, slot_id, deadline_at)**: mỗi mốc đến hạn có đúng một dòng, kể cả khi pipeline không chạy.
- **ops.publications(product_id, slot_id, available_at, quality_status)**: có thể có nhiều lần thử/công bố cho một slot.

~~~sql
-- Ví dụ SQL theo cú pháp gần ANSI, cần điều chỉnh theo engine.
-- Khoảng thời gian có dạng [month_start, next_month_start) bằng UTC.
WITH slot_result AS (
    SELECT
        e.product_id,
        e.slot_id,
        MAX(
            CASE
                WHEN p.quality_status = 'PASS'
                 AND p.available_at <= e.deadline_at
                THEN 1 ELSE 0
            END
        ) AS on_time_valid
    FROM ops.expected_publications AS e
    LEFT JOIN ops.publications AS p
      ON e.product_id = p.product_id
     AND e.slot_id = p.slot_id
    WHERE e.product_id = 'revenue-insights'
      AND e.deadline_at >= TIMESTAMP '2026-12-01 00:00:00'
      AND e.deadline_at < TIMESTAMP '2027-01-01 00:00:00'
    GROUP BY e.product_id, e.slot_id
)
SELECT
    COUNT(*) AS due_slots,
    SUM(on_time_valid) AS on_time_valid_slots,
    100.0 * SUM(on_time_valid) / NULLIF(COUNT(*), 0)
      AS on_time_valid_percent
FROM slot_result;
~~~

**Vì sao dùng LEFT JOIN từ lịch đến hạn?** Nếu chỉ đếm publication đã có, những lần **không chạy hoặc không có đầu ra** sẽ biến mất khỏi mẫu số và SLO bị nâng khống. **Vì sao nhóm theo slot?** Để một mốc có nhiều retry không bị đếm thành nhiều lần giao.

Trên hệ thống thật cần quyết định cách tính **timezone, ngày làm việc, ngoại lệ, bản sửa dữ liệu, thời điểm quality PASS và thời điểm có thể truy vấn**. Nếu có publication PASS ban đầu nhưng bị rút lại vì sai số liệu, phải có trạng thái/cách tính theo hợp đồng; query minh họa chưa xử lý mọi quy tắc nghiệp vụ đó.

### 10.3. Báo cáo chi phí

Ví dụ một ledger nội bộ **ops.product_cost_lines(product_id, cost_date, category, allocated_cost_usd, allocation_version)**. Các dòng ở ledger phải được kiểm tra **không đếm trùng** và đã bao gồm phân bổ theo chính sách:

~~~sql
SELECT
    product_id,
    category,
    SUM(allocated_cost_usd) AS cost_usd
FROM ops.product_cost_lines
WHERE product_id = 'revenue-insights'
  AND cost_date >= DATE '2026-12-01'
  AND cost_date < DATE '2027-01-01'
GROUP BY product_id, category
ORDER BY category;
~~~

Không nên trộn **estimated cost ở job runtime** và **actual billed cost ở hóa đơn** rồi cộng tất cả. Hãy ghi nguồn, currency, kỳ kế toán, version đơn giá và thời điểm cập nhật. Billing có thể đến trễ; báo cáo theo ngày có thể là **ước tính**, được đối chiếu lại khi có số chính thức.

## 11. Dự toán theo tăng trưởng và chi phí cận biên

Một pipeline có thể rẻ ở tải nhỏ nhưng đắt khi tăng trưởng: nhiều file nhỏ, skew, shuffle lớn, thêm replica, query queue tăng hoặc ghi qua mạng nhiều vùng.

### 11.1. Phân tích theo mô hình đơn giản

Trong một phạm vi tải gần baseline, có thể dùng:

\[
\text{Cost}(V) \approx F + cV
\]

Trong đó \(F\) là chi phí nền cố định trong kỳ, \(V\) là số đơn vị workload và \(c\) là biến phí trung bình mỗi đơn vị. Đây chỉ là **mô hình gần đúng**, không bảo đảm tuyến tính khi có ngưỡng autoscaling, mức giá bậc thang, reserved capacity, thay đổi cách partition hoặc query plan.

Ví dụ một sản phẩm có chi phí nền và biến phí theo khối lượng sự kiện. Để tránh sai lệch khi dự toán, cần ghi rõ **đơn vị tính của từng biến**:

- Chi phí nền \(F = 1.500\ \text{USD/tháng}\).
- Biến phí \(c = 2\ \text{USD}/1.000.000\ \text{sự kiện hợp lệ}\).
- Khối lượng \(V = 500\ \text{triệu sự kiện hợp lệ/tháng}\).

Khi đó:

\[
\text{Cost} \approx 1.500 + (500\times2) = 2.500\ \text{USD/tháng}
\]

Nếu khối lượng tăng lên 800 triệu sự kiện nhưng vượt giới hạn partition/warehouse, biến phí thực có thể không giữ nguyên 2 USD/triệu. Phải thử tải và cập nhật mô hình thay vì kéo dài tuyến tính vô hạn.

### 11.2. Giá trị biên phải xét cùng tải và rủi ro

Trước khi mua thêm capacity để từ SLO 99,5% lên 99,9%, hãy hỏi:

1. Thêm capacity có thực sự giải quyết **stage nghẽn** hay chỉ đẩy backlog sang sink?
2. Những kỳ trễ cuối cùng có phải kỳ quan trọng với Tài chính/consumer hay phân bố ngẫu nhiên?
3. Có phương án **thay đổi lịch, incremental, caching hoặc tối ưu SQL** đạt cùng mục tiêu với chi phí thấp hơn không?
4. Sau khi tăng tốc, cơ chế restore, data-quality gate, lineage và quyền truy cập có còn hoạt động không?
5. Mức tăng giá trị có dựa trên số liệu đo được hay giả định cần thử thêm?

Một phương án có compute dư thừa có thể hợp lý cho pipeline cực kỳ quan trọng, nhưng **độ tin cậy không chỉ mua bằng CPU**: lỗi chất lượng nguồn, sai logic dbt, secret hết hạn hoặc sai lịch điều phối vẫn có thể làm trễ dữ liệu.

## 12. Vận hành FinOps cho sản phẩm dữ liệu

Việc tối ưu cần một vòng lặp liên tục, không phải một đợt “giảm hóa đơn” rồi thôi.

### 12.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Data product owner** | Xác định giá trị, consumer, SLO tối thiểu, ưu tiên và chấp thuận đánh đổi. |
| **Data engineering team** | Đo và tối ưu Spark/SQL/dbt/pipeline, giữ tính đúng, chất lượng và phục hồi. |
| **Platform/FinOps** | Cung cấp billing tags, cost allocation, ngân sách, quota, tài nguyên dùng chung và báo cáo. |
| **Consumer/business owner** | Xác nhận tác động của freshness, latency, quality lên quyết định hoặc quy trình. |
| **Security/governance** | Bảo đảm thay đổi không vi phạm quyền riêng tư, lưu giữ và chính sách truy cập. |
| **SRE/DataOps** | Theo dõi SLO, sự cố, backlog, chi phí tái xử lý và các cổng triển khai an toàn. |

Nếu chi phí được phân bổ cho một sản phẩm nhưng platform vẫn sở hữu hạ tầng chung, **product owner không tự động có quyền tắt một dịch vụ phục vụ nhiều nhóm**. Mọi biện pháp cần xác định đúng phạm vi quyết định.

### 12.2. Chu trình vận hành hàng tháng

1. **Đo baseline:** TCO, cost drivers, khối lượng, mức sử dụng, SLO, các sự cố và giá trị có bằng chứng.
2. **Phân nhóm chi phí:** sản phẩm/tài sản/stage/query, tách chi phí lặp lại và biến động vì backfill hoặc sự cố.
3. **Tìm giả thuyết:** job chạy quá dày, bảng scan quá rộng, Spark skew, log retention quá dài hoặc warehouse để không quá lâu.
4. **Ước tính tác động:** tiết kiệm có thể thực hiện, chi phí di trú, phạm vi consumer, SLO và độ bất định.
5. **Thử nghiệm và review:** chạy kiểm thử tính đúng/quality/latency/freshness trên workload đại diện.
6. **Rollout có theo dõi:** giám sát actual billed cost và SLO sau triển khai; rollback khi vi phạm điều kiện chấp nhận.
7. **Cập nhật định mức:** budgets, chargeback/showback, runbook, cost dashboard và lịch đánh giá lại.

### 12.3. Dashboard nên cho biết điều gì?

Một dashboard tích hợp có thể hiển thị:

- **Chi phí:** total TCO theo tuần/tháng, tỷ trọng Spark–warehouse–storage–platform, chênh actual so budget.
- **Đơn vị sử dụng:** GB hợp lệ, số mốc công bố đến hạn, số lần đạt quality, số consumer/query có ích.
- **Độ tin cậy:** on-time valid rate, số kỳ vi phạm SLO, p95 latency khi có đủ mẫu, backlog và data-quality failures.
- **Hiệu năng:** duration, bytes scanned, rows processed, query queue time, shuffle spill, cluster idle time.
- **Giá trị:** KPI nghiệp vụ đã chốt, giả định/lý do phân bổ lợi ích, feedback consumer.
- **Hành động:** owner của bất thường, nguyên nhân điều tra, cam kết thử nghiệm, kết quả sau thay đổi.

Cần có **giải thích khi dữ liệu chi phí chưa được quyết toán** và khi số kỳ SLO quá ít để rút kết luận. Dashboard “chi phí giảm” nhưng freshness xấu đi phải thể hiện **cùng một màn hình quyết định**, không tách thành hai báo cáo không liên hệ.

## 13. Bài thực hành: chọn phương án cho Revenue Insights

### Bối cảnh

Nhóm Data Engineering phục vụ một sản phẩm doanh thu với **1.000 mốc công bố bắt buộc mỗi tháng**. Một mốc đạt khi **có thể truy vấn trước hoặc đúng deadline và quality checks bắt buộc PASS**. Owner đã chốt **SLO tối thiểu 99,5% trong tháng**. Khối lượng dữ liệu, phạm vi sản phẩm và chính sách bảo mật giống nhau ở cả ba phương án.

Dữ liệu **giả định cho bài tập**:

| Chỉ số | A | B | C |
| --- | ---: | ---: | ---: |
| TCO tháng | 4.200 USD | 4.800 USD | 7.000 USD |
| Mốc đúng hạn và hợp lệ | 965 | 995 | 998 |
| Giá trị gộp ước tính | 8.000 USD | 11.000 USD | 11.300 USD |

Một thay đổi khác để chuyển từ A sang B yêu cầu **2.400 USD chi phí di trú một lần**. Trong bài tập, giả sử giá trị và chi phí vận hành theo tháng giữ nguyên trong **6 tháng** sau chuyển đổi, chưa xét chiết khấu theo thời gian và chưa cộng lợi ích/rủi ro chưa định lượng. Không cộng dồn A/B/C vì đây là ba **phương án loại trừ lẫn nhau**.

### Yêu cầu

1. Tính tỷ lệ giao đúng hạn và hợp lệ; xác định phương án nào đạt SLO và mỗi phương án có bao nhiêu mốc vi phạm.
2. Tính **cost per on-time valid publication** cho A, B, C. Vì sao không được dùng riêng thước đo này để chọn A?
3. Tính **giá trị ròng ước tính mỗi tháng** (giá trị gộp trừ TCO); so B với A và C.
4. Tính **chi phí cận biên** trên mỗi mốc công bố đạt thêm khi chuyển A → B và B → C.
5. Nếu chuyển từ A sang B với chi phí một lần 2.400 USD, tính **lợi ích ròng tăng thêm trong 6 tháng sau khi trừ chi phí di trú** theo giả định. Nêu tối thiểu hai yếu tố thực tế có thể làm kết quả khác.
6. Đề xuất một phép thử kỹ thuật gồm ít nhất **năm kiểm tra** và **ba nguồn bằng chứng** để xác nhận B duy trì SLO mà không giảm chất lượng dữ liệu.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** A = 965/1.000 = **96,5%**, 35 mốc vi phạm → **không đạt SLO**. B = 995/1.000 = **99,5%**, 5 vi phạm → **đạt đúng ngưỡng**. C = 998/1.000 = **99,8%**, 2 vi phạm → **đạt SLO**.

**Câu 2.** A = 4.200/965 ≈ **4,35 USD/mốc đạt**; B = 4.800/995 ≈ **4,82 USD/mốc đạt**; C = 7.000/998 ≈ **7,01 USD/mốc đạt**. A rẻ nhất theo chỉ số đơn vị nhưng không đáp ứng SLO đã chốt; cần xét đầy đủ điều kiện tối thiểu.

**Câu 3.** A: 8.000 − 4.200 = **3.800 USD/tháng**. B: 11.000 − 4.800 = **6.200 USD/tháng**. C: 11.300 − 7.000 = **4.300 USD/tháng**. B có giá trị ròng giả định cao nhất trong ba phương án; không thể coi giá trị gộp ước tính là kết quả chắc chắn ngoài thực tế.

**Câu 4.** A → B: (4.800 − 4.200)/(995 − 965) = 600/30 = **20 USD/mốc đạt thêm**. B → C: (7.000 − 4.800)/(998 − 995) = 2.200/3 ≈ **733,33 USD/mốc đạt thêm**.

**Câu 5.** Chênh giá trị ròng vận hành B − A = 6.200 − 3.800 = **2.400 USD/tháng**. Trong 6 tháng, lợi ích tăng thêm = 6 × 2.400 − 2.400 (di trú) = **12.000 USD** theo giả định. Thực tế có thể khác do tải cao điểm, thay đổi phí nền tảng, lỗi migration, hóa đơn đến trễ, thời gian chuyển đổi, giá trị nghiệp vụ chưa được đo, thay đổi SLO hoặc sự cố chưa tính.

**Câu 6.** Có thể kiểm tra: (i) cùng snapshot/khối lượng và schema; (ii) đối soát row counts, khóa và aggregate; (iii) data-quality/semantic tests; (iv) replay/backfill và idempotency; (v) đúng hạn trên các kỳ giả lập, giờ cao điểm và trường hợp retry; (vi) tính sẵn sàng của downstream dashboard và tác động consumer. Bằng chứng: run/publication metadata và quality results, logs/metrics Spark–dbt–warehouse, billing tags/ledger, lineage và phản hồi consumer. B chỉ vừa đạt 99,5%, nên cần thử thêm tải đỉnh và biên an toàn.

</details>

## 14. Checklist ra quyết định hiệu năng–chi phí

- [ ] Đã xác định phạm vi sản phẩm dữ liệu, owner, consumer, dữ liệu đầu ra và đơn vị workload chung.
- [ ] TCO bao gồm các khoản trực tiếp, dùng chung, vận hành và chi phí một lần cần thiết; không đếm trùng.
- [ ] Biết phần **chi phí có thể tránh được**, không đồng nhất tài nguyên ít dùng với tiền thực tiết kiệm.
- [ ] Unit cost đo trên đầu ra hợp lệ và số lượng tương đương; có mẫu số, đơn vị, kỳ đo rõ ràng.
- [ ] SLI/SLO định nghĩa đầy đủ deadline, timezone, quality gate, mẫu số và ngoại lệ.
- [ ] Tính đủ các kỳ không chạy, các publication thiếu và các lần retry; không tô xanh tỷ lệ bằng cách bỏ lỗi.
- [ ] Giá trị nghiệp vụ có owner, bằng chứng, giả định và phân biệt đo được với ước tính.
- [ ] Những yêu cầu về tính đúng, bảo mật, lưu giữ, quyền riêng tư và khả năng phục hồi được đặt thành điều kiện bắt buộc.
- [ ] Các phương án được thử trên workload tương đương, gồm cao điểm, backfill, lỗi và phương án rollback.
- [ ] Đã xem chi phí cận biên để cải thiện SLO và biên an toàn trước rủi ro tải/giá.
- [ ] Theo dõi sau rollout cả hóa đơn thực, chất lượng, freshness, lỗi và mức sử dụng hữu ích.
- [ ] Kết luận có thể truy vết tới commit, run ID, publication, dữ liệu cost allocation và owner phê duyệt.

**Kết luận:** một sản phẩm dữ liệu “tốt” không nhất thiết có **chi phí thấp nhất** hay **runtime ngắn nhất**, mà là sản phẩm tạo **giá trị phù hợp với nhu cầu consumer**, đáp ứng **SLO và chất lượng bắt buộc**, đồng thời sử dụng nguồn lực theo cách có thể đo, kiểm chứng và cải thiện. Kết hợp kinh tế đơn vị, TCO, telemetry, kiểm thử dữ liệu, lineage và DataOps sẽ giúp đội Data Engineering ra quyết định dựa trên **tổng giá trị được giao** thay vì chỉ nhìn hóa đơn hạ tầng.
