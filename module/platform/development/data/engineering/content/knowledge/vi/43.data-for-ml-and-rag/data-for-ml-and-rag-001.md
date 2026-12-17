# Lập bảng sự kiện với thời điểm phát sinh và thời điểm dữ liệu thực sự có thể sử dụng

Một mô hình dự báo lúc **09:00** không thể biết một đặc trưng chỉ được đưa vào hệ thống lúc **09:20**, dù sự kiện tạo ra đặc trưng ấy đã xảy ra lúc **08:50**. Nếu khi huấn luyện ta chọn đặc trưng chỉ theo thời điểm sự kiện, mô hình có thể vô tình nhìn thấy dữ liệu của tương lai. Đây là một dạng **rò rỉ thông tin theo thời gian (temporal data leakage)**: kết quả kiểm thử offline đẹp hơn khả năng thực sự của hệ thống khi dự báo.

Trong Data Engineering, dữ liệu cần lưu ít nhất hai chiều thời gian:

- **Thời điểm phát sinh (event_at):** sự kiện/giá trị phản ánh tình trạng ở thời điểm nào trong nghiệp vụ.
- **Thời điểm thực sự có thể sử dụng (available_at):** từ thời điểm nào hệ thống dự báo hoặc người tiêu thụ mới có quyền truy cập và dùng được giá trị đó.

Hai thời điểm khác nhau khi có ingest trễ, kiểm thử chất lượng, pipeline Spark/dbt, cập nhật theo lô, vật lý hóa feature hoặc độ trễ đồng bộ từ kho dữ liệu sang online store.

Bài học thuộc chương **Dữ liệu cho ML và RAG** trong module **DATA_ENGINEERING**, gắn với kho dữ liệu/lakehouse, pipeline batch/streaming, feature engineering, kiểm soát chất lượng, lineage và DataOps. Trọng tâm là **dựng dữ liệu đúng với tri thức có sẵn tại từng thời điểm dự báo**, làm nền cho huấn luyện và kiểm thử feature store (ví dụ **Feast**); không thay đổi giá trị bị thiếu thành số 0.

## 1. Mục tiêu và các câu hỏi cốt lõi

Sau bài này, bạn có thể:

1. Giải thích tại sao **event_at ≤ prediction_at** là cần thiết nhưng **chưa đủ** để phòng tránh leakage.
2. Thiết kế một bảng đặc trưng/sự kiện chứa cả thời gian phát sinh và thời gian sẵn sàng có thể truy vết.
3. Viết truy vấn **point-in-time/as-of join** để lấy giá trị hợp lệ mới nhất tại từng mốc dự báo.
4. Chuẩn bị lịch sử **trạng thái feature thực sự có thể phục vụ** cho một bài toán Feast, không giả định Feast tự giải quyết mọi điều kiện về độ trễ.
5. Đối chiếu dữ liệu tái dựng offline với **nhật ký đã phục vụ trực tuyến** bằng phiên bản dữ liệu, thời điểm chốt và khóa lệch.
6. Thiết kế kiểm thử hồi quy khi có dữ liệu đến muộn, backfill, chỉnh sửa lịch sử và phiên bản nguồn.

| Khái niệm | Ý nghĩa | Mục đích trong kiểm soát thời gian |
| --- | --- | --- |
| **event_at** | Lúc giá trị được phát sinh hoặc có hiệu lực theo nghiệp vụ. | Chọn thông tin **mới nhất về sự kiện**. |
| **ingested_at** | Lúc hệ thống nhận sự kiện. | Đo độ trễ ingest; có thể chưa đồng nghĩa sử dụng được. |
| **transformed_at** | Lúc dữ liệu qua bước xử lý hoặc tính feature. | Truy vết thời gian xử lý, chưa chắc đã publish. |
| **available_at** | Mốc sớm nhất feature đã được xác thực/công bố và có thể đọc theo giao diện được cam kết. | Chặn sử dụng thông tin chưa sẵn sàng tại thời điểm dự báo. |
| **prediction_at** | Thời điểm tri thức được phép dùng cho lần dự báo đang dựng lại. | **Mốc chặn** để lọc cả hai chiều thời gian. |
| **served_at** | Thời điểm hệ thống thực sự trả giá trị online, ghi trong nhật ký phục vụ. | Đối chiếu thực tế với dữ liệu huấn luyện offline. |
| **cutoff_at** | Thời điểm chốt dữ liệu/ảnh chụp cho một lần tái dựng hoặc kiểm thử. | Truy vết bộ dữ liệu và quy tắc khi làm lại thí nghiệm. |

**Không đánh đồng** event time, ingest time, available time và thời gian đọc log. Một giá trị có thể cũ theo nghiệp vụ nhưng chỉ mới được phát hiện/công bố; nó **không được phép xuất hiện trong dữ liệu huấn luyện cho một dự báo diễn ra trước thời điểm sẵn sàng**.

## 2. Điều kiện đúng của một bản ghi feature tại thời điểm dự báo

Với một dự báo cho khách hàng \(c\) tại thời điểm \(t\), một dòng đặc trưng \(f\) chỉ hợp lệ khi:

\[
f.customer=c
\quad\land\quad
f.event\_at \le t
\quad\land\quad
f.available\_at \le t
\]

Trong tập hợp hợp lệ, chọn dòng có **event_at lớn nhất**:

\[
f^*(c,t) =
\underset{f\ \text{hợp lệ}}{\operatorname{argmax}}\; f.event\_at
\]

Nếu không có dòng hợp lệ, kết quả là **chưa có dữ liệu / NULL**, không phải giá trị 0. Quy tắc này dùng **so sánh không lớn hơn**, nghĩa là một giá trị sẵn sàng **đúng tại mốc dự báo** vẫn đủ điều kiện.

**Thứ tự ưu tiên đặc biệt quan trọng:** trước tiên lọc **cả hai mốc thời gian**, sau đó xếp hạng **event_at mới nhất**. Không được chọn bản ghi có available_at mới nhất thay cho event_at mới nhất nếu đề bài yêu cầu ưu tiên sự kiện mới nhất.

### 2.1. Ví dụ trực quan

Giả sử khách hàng C1 có sự kiện lúc **08:00**, được dùng từ **08:05**. C1 có thêm sự kiện lúc **08:50** nhưng chỉ đến hệ thống lúc **09:20**. Ở mốc dự báo **09:00**:

- Sự kiện **08:00** hợp lệ vì cả **08:00 ≤ 09:00** và **08:05 ≤ 09:00**.
- Sự kiện **08:50** **không hợp lệ** vì **09:20 > 09:00**.

Nếu chỉ lọc **event_at ≤ 09:00**, truy vấn offline sẽ chọn sai sự kiện lúc 08:50 và biết trước điều mà dịch vụ thật chưa thể biết.

### 2.2. Quy ước đồng hồ

Trong bài thực hành này, **mọi mốc giờ đều dùng UTC trong cùng một ngày**. Không cần tự giả định sự kiện thuộc các ngày khác nhau. Trong production, nên lưu **TIMESTAMP có quy ước UTC rõ ràng**, bảo đảm timestamp từ nhiều dịch vụ được đồng bộ và nhất quán timezone.

Nếu chính sách nghiệp vụ dùng ngày địa phương, hãy chuyển đổi sang UTC theo quy tắc đã phê duyệt trước khi so sánh; tránh dùng timestamp không có timezone từ hai hệ thống có session timezone khác nhau.

## 3. Thiết kế bảng sự kiện và bảng mốc dự báo

### 3.1. Grain và khóa dữ liệu

Bảng sự kiện/feature được thiết kế với **một dòng cho mỗi phiên bản quan sát có thể sử dụng được**. Các trường tối thiểu:

| Trường | Vai trò | Kiểm tra |
| --- | --- | --- |
| **customer** | Khóa entity dùng để nối với yêu cầu dự báo. | Không null trong tập có thể nối; chuẩn hóa định danh theo chính sách. |
| **event_at** | Thời điểm phát sinh của giá trị. | Timestamp UTC, hợp lệ, không có sự thay đổi nghĩa giữa các phiên bản pipeline. |
| **available_at** | Thời điểm giá trị thật sự có thể phục vụ. | Lấy từ lịch sử công bố/serving, không backdate để làm đẹp kết quả. |
| **value** | Giá trị đặc trưng; cho phép thiếu nếu không có dòng hợp lệ. | Kiểu và miền giá trị theo data contract. |
| **event_id / revision_id** | Định danh bản ghi/phiên bản nếu có nhiều bản cho cùng event_at. | Dùng để deduplicate và sắp xếp ổn định khi có hòa. |
| **feature_version / data_version** | Phiên bản định nghĩa feature và nguồn vật lý. | Ghi vào manifest của từng lần tái dựng. |
| **source_run_id / lineage_ref** | Dấu vết pipeline tạo ra giá trị. | Dùng điều tra độ trễ, chỉnh sửa và nguồn không hợp lệ. |

Bảng yêu cầu dự báo cần ít nhất **request_id**, **customer**, **prediction_at** và thông tin bộ dữ liệu/nhãn dự báo phù hợp. **request_id** giúp phân biệt hai yêu cầu có cùng khách hàng và mốc giờ; không nên group cả hai thành một dòng chỉ vì trùng timestamp.

### 3.2. Ba bất biến cần bảo đảm

1. **Không giả mạo thời gian sẵn sàng:** available_at phải phản ánh lịch sử giá trị đã có thể đọc, sau khi các bước cần thiết (ingest, transform, validate, materialize/publish) thành công; không chỉ sao chép event_at.
2. **Không sửa quá khứ bằng dữ liệu đến sau:** nếu event đến lúc 09:20, backfill vào lakehouse vào ngày hôm sau không được khiến một dự báo lúc 09:00 bất ngờ được phép dùng event đó.
3. **Có thể tái dựng phiên bản:** cùng manifest gồm tập nguồn, quy tắc, code commit và thời điểm chốt phải cho kết quả lặp lại được; nếu dữ liệu nguồn có correction, lưu phiên bản trước/sau thay vì ghi đè không còn dấu vết.

Không nhất thiết mọi dòng phải có **available_at ≥ event_at** trên mọi hệ thống thực tế: clock lỗi, sự kiện được phát trước khi hoàn thiện metadata hoặc thiết kế nguồn khác có thể tạo ra quan hệ bất thường. Tuy nhiên, giá trị bất thường phải được kiểm tra và điều tra; **không âm thầm dùng nó để vượt qua cổng thời gian**.

## 4. Tình huống thực hành xuyên suốt: bốn sự kiện và sáu dự báo

**Practice context:** `du-lieu-cho-ml-va-rag` — nhánh **“Dựng lại dữ liệu có thể dùng tại thời điểm dự báo”**.

Các dòng đặc trưng thực tế sau dùng chung một ngày UTC:

| customer | event_at | available_at | value |
| --- | --- | --- | ---: |
| C1 | 08:00 | 08:05 | 10 |
| C1 | 08:50 | 09:20 | 25 |
| C1 | 09:10 | 09:15 | 30 |
| C2 | 08:30 | 09:10 | 60 |

Nhóm ML cần dựng đầu vào cho **sáu yêu cầu dự báo**: C1 lúc **08:04**, **09:00**, **09:15**, **09:25**; C2 lúc **09:00**, **09:10**. Chỉ dùng giá trị mà cả **event_at** và **available_at** đều không sau prediction_at; trong các dòng hợp lệ, chọn **event_at mới nhất**.

~~~mermaid
flowchart LR
    E["Nguồn sự kiện: event_at"] --> I["Ingest + biến đổi + quality checks"]
    I --> P["Feature đã công bố: available_at"]
    P --> R["Bảng lịch sử feature có phiên bản"]
    Q["Yêu cầu dự báo: customer, prediction_at"] --> J{"Hai timestamp đều <= prediction_at?"}
    R --> J
    J -- "Có" --> S["Chọn event_at mới nhất"]
    J -- "Không" --> X["Loại ứng viên"]
    S --> T["Giá trị feature hoặc NULL"]
    T --> V["So với lịch sử online đã phục vụ"]
~~~

Sơ đồ thể hiện **quy tắc chọn và kiểm chứng**, không có nghĩa mọi hệ thống tự có sẵn những bước này. Bản ghi C1 lúc **08:50** là ca kiểm tra đặc biệt: tuy phát sinh trước **09:00**, nó mới dùng được từ **09:20**. Bản ghi C1 lúc **09:10** được dùng từ **09:15** và vẫn có event_at mới hơn 08:50 tại mốc **09:25**.

## 5. Truy vấn SQL point-in-time với cả event_at và available_at

Ví dụ dưới đây **chạy theo cú pháp PostgreSQL/DuckDB** cho kiểu `TIME` trên **cùng một ngày UTC**. Trong dữ liệu production cần dùng timestamp UTC thực, khóa request duy nhất và điều chỉnh dialect/index theo engine.

~~~sql
WITH
feature_events (customer, event_at, available_at, value) AS (
    VALUES
        ('C1', TIME '08:00:00', TIME '08:05:00', 10),
        ('C1', TIME '08:50:00', TIME '09:20:00', 25),
        ('C1', TIME '09:10:00', TIME '09:15:00', 30),
        ('C2', TIME '08:30:00', TIME '09:10:00', 60)
),
prediction_requests (request_id, customer, prediction_at) AS (
    VALUES
        ('P01', 'C1', TIME '08:04:00'),
        ('P02', 'C1', TIME '09:00:00'),
        ('P03', 'C1', TIME '09:15:00'),
        ('P04', 'C1', TIME '09:25:00'),
        ('P05', 'C2', TIME '09:00:00'),
        ('P06', 'C2', TIME '09:10:00')
),
ranked AS (
    SELECT
        p.request_id,
        p.customer,
        p.prediction_at,
        f.event_at,
        f.available_at,
        f.value,
        ROW_NUMBER() OVER (
            PARTITION BY p.request_id
            ORDER BY
                f.event_at DESC NULLS LAST,
                f.available_at DESC NULLS LAST
        ) AS rank_at_prediction
    FROM prediction_requests AS p
    LEFT JOIN feature_events AS f
      ON f.customer = p.customer
     AND f.event_at <= p.prediction_at
     AND f.available_at <= p.prediction_at
)
SELECT
    request_id,
    customer,
    prediction_at,
    event_at AS selected_event_at,
    available_at AS selected_available_at,
    value AS selected_value,
    CASE WHEN event_at IS NULL THEN 'MISSING' ELSE 'AVAILABLE' END
        AS feature_status
FROM ranked
WHERE rank_at_prediction = 1
ORDER BY request_id;
~~~

**Tại sao phải LEFT JOIN?** Nó giữ cả dự báo **không có giá trị hợp lệ**, nhờ đó P01 và P05 vẫn có dòng trong tập đầu vào với **selected_value = NULL**. Nếu dùng INNER JOIN, hai dự báo này bị mất khỏi dataset huấn luyện/đối soát mà không có cảnh báo.

**Tại sao xếp hạng sau khi lọc?** C1 lúc 09:25 có hai dòng đã sẵn sàng (08:50 và 09:10), nhưng dòng **09:10** mới hơn theo thời điểm sự kiện nên phải được chọn. Nếu ORDER BY available_at DESC, truy vấn có thể chọn sai dòng **08:50, available 09:20, value 25**.

**Nếu có hai dòng cùng event_at:** ví dụ trên không có tie. Trong production, thêm quy tắc deterministic theo revision/commit sequence hoặc source record ID **đã được định nghĩa trong contract**; không tùy tiện chọn giá trị lớn nhất hoặc một bản ghi bất kỳ. Nếu một revision chỉ có thể dùng từ thời điểm cập nhật, phải lưu **available_at của revision** và xét lại điều kiện thời gian.

### 5.1. Kết quả điểm-trong-thời-gian mong đợi

| request_id | customer | prediction_at | selected_event_at | selected_available_at | selected_value |
| --- | --- | --- | --- | --- | ---: |
| P01 | C1 | 08:04 | NULL | NULL | **NULL (chưa có dữ liệu)** |
| P02 | C1 | 09:00 | 08:00 | 08:05 | **10** |
| P03 | C1 | 09:15 | 09:10 | 09:15 | **30** |
| P04 | C1 | 09:25 | 09:10 | 09:15 | **30** |
| P05 | C2 | 09:00 | NULL | NULL | **NULL (chưa có dữ liệu)** |
| P06 | C2 | 09:10 | 08:30 | 09:10 | **60** |

Ở P03 và P06, dòng có **available_at bằng đúng prediction_at** vẫn hợp lệ. Ở P04, sự kiện đến muộn **08:50/09:20** không làm “trẻ hóa” dữ liệu: dòng **09:10/09:15** vẫn có event_at mới nhất.

## 6. Test âm tính: chỉ lọc thời điểm phát sinh sẽ sai ra sao?

Để kiểm chứng vì sao cần điều kiện thứ hai, xét riêng **C1 tại 09:00**.

~~~sql
-- Truy vấn cố tình SAI để làm negative test.
-- Giả định feature_events có 4 dòng đúng như bảng ở mục 4.
SELECT customer, event_at, available_at, value
FROM feature_events
WHERE customer = 'C1'
  AND event_at <= TIME '09:00:00'
ORDER BY event_at DESC
LIMIT 1;
~~~

**Kết quả sai:** dòng **event_at = 08:50, available_at = 09:20, value = 25**. Tại 09:00, dịch vụ chưa có quyền dùng giá trị 25. **Kết quả đúng là 10**, từ dòng **08:00/08:05**.

Nếu một hệ thống feature retrieval chỉ có phép lọc theo event_timestamp, hoặc lấy snapshot hiện tại rồi join với mốc quá khứ, nó có thể lặp lại lỗi này. Một test phát hiện leakage nên **chủ động bao gồm giá trị đến muộn với event_at cũ**, thay vì chỉ thử các dòng event_at và available_at trùng nhau.

### 6.1. Các assertion tối thiểu

| Test | Ý nghĩa | Kỳ vọng |
| --- | --- | --- |
| **PIT-01** | Chưa có feature sẵn sàng tại C1/08:04. | NULL, không phải 0 hoặc 10. |
| **PIT-02** | C1/09:00 có sự kiện 08:50 chưa sẵn sàng. | 10, không phải 25. |
| **PIT-03** | C1/09:15 cho phép available_at bằng mốc. | 30. |
| **PIT-04** | C1/09:25 có một sự kiện được công bố muộn hơn nhưng event_at cũ hơn. | 30, không phải 25. |
| **PIT-05** | C2/09:00: event_at 08:30 nhưng available_at 09:10. | NULL. |
| **PIT-06** | C2/09:10: data vừa đủ điều kiện. | 60. |
| **PIT-07** | Không có dòng nào chọn có event_at/available_at sau prediction_at. | 0 vi phạm. |
| **PIT-08** | Một request có đúng một hàng kết quả. | 6 hàng cho 6 request ID. |

Các ca thêm khi triển khai thật: event_at hoặc available_at NULL, timezone lệch, nhiều revision cùng event_at, tính năng TTL, các bản ghi bị thu hồi quyền, snapshot nguồn bị sửa và giá trị chỉ xuất hiện trong log sau prediction_at.

## 7. Dựng lịch sử trạng thái có thể phục vụ cho bài Feast

**Feast** là feature store hỗ trợ truy xuất feature lịch sử theo **entity và event timestamp**, cũng như cung cấp feature cho phục vụ trực tuyến. Tuy vậy, **chỉ dựa vào event_timestamp của sự kiện nguồn không tự bảo đảm điều kiện available_at ≤ prediction_at**.

Để dựng tập đầu vào an toàn cho bài toán này, một cách có thể kiểm chứng là tạo **lịch sử trạng thái feature quan sát được (servable-state history)**:

1. Đọc từng sự kiện từ bảng có cả **event_at** và **available_at**.
2. Tại mỗi mốc một dòng mới **thực sự có thể dùng**, xét tất cả dòng cùng khách hàng thỏa **event_at ≤ mốc** và **available_at ≤ mốc**.
3. Chọn **event_at mới nhất** trong tập hợp đó.
4. Ghi trạng thái mới kèm **state_available_at**, **selected_event_at**, **latest_value** và version. Với Feast, thời điểm của **trạng thái đã có thể phục vụ** mới là timestamp dùng cho point-in-time retrieval của bảng trạng thái dẫn xuất; **event_at gốc vẫn được giữ riêng**.
5. Khi tạo training input, dùng chính mốc dự báo **prediction_at** và kiểm tra kết quả Feast với SQL tham chiếu ở mục 5.

### 7.1. Bảng trạng thái theo mốc sẵn sàng

Với dữ kiện gốc ở mục 4, có thể dựng bảng sau (tất cả cùng ngày UTC):

| customer | state_available_at (đưa vào FeatureView làm event timestamp) | selected_event_at | latest_value | Diễn giải |
| --- | --- | --- | ---: | --- |
| C1 | 08:05 | 08:00 | 10 | Lần đầu C1 có feature dùng được. |
| C1 | 09:15 | 09:10 | 30 | Sự kiện 09:10 vừa sẵn sàng, mới hơn 08:00. |
| C1 | 09:20 | 09:10 | 30 | Sự kiện 08:50 đến muộn; không được ghi đè giá trị 30. |
| C2 | 09:10 | 08:30 | 60 | Lần đầu C2 có feature dùng được. |

Hàng C1 lúc **09:20** là một **snapshot trạng thái sau khi đánh giá sự kiện đến muộn**; giá trị không đổi so với 09:15. Một thiết kế tối ưu có thể chỉ ghi **các lần trạng thái thay đổi**, nhưng phải bảo đảm truy xuất lịch sử vẫn trả đúng và có log chứng minh rằng sự kiện đến muộn đã được xử lý.

Với cách dựng bảng này, **Feast point-in-time lookup theo state_available_at** sẽ trả 10 tại C1/09:00, 30 tại C1/09:15 và 09:25, NULL tại C2/09:00, 60 tại C2/09:10 — **nếu** feature source/FeatureView, TTL và phép join đã được cấu hình đúng. Đây là dữ liệu **dẫn xuất phục vụ truy xuất**, **không thay thế timestamp phát sinh thật** của sự kiện nguồn.

### 7.2. SQL xây các snapshot trạng thái từ sự kiện

Ví dụ sau giả định bảng `feature_events` chứa bốn dòng ở mục 4. Mỗi mốc **available_at** kích hoạt một lần đánh giá giá trị có thể nhìn thấy, không được xét toàn bộ snapshot mà bỏ qua điều kiện availability.

~~~sql
WITH state_times AS (
    SELECT DISTINCT
        customer,
        available_at AS state_available_at
    FROM feature_events
    WHERE available_at IS NOT NULL
),
ranked_state AS (
    SELECT
        s.customer,
        s.state_available_at,
        e.event_at AS selected_event_at,
        e.available_at AS selected_available_at,
        e.value AS latest_value,
        ROW_NUMBER() OVER (
            PARTITION BY s.customer, s.state_available_at
            ORDER BY e.event_at DESC, e.available_at DESC
        ) AS state_rank
    FROM state_times AS s
    JOIN feature_events AS e
      ON e.customer = s.customer
     AND e.event_at <= s.state_available_at
     AND e.available_at <= s.state_available_at
)
SELECT
    customer,
    state_available_at AS event_timestamp,
    selected_event_at,
    selected_available_at,
    latest_value
FROM ranked_state
WHERE state_rank = 1
ORDER BY customer, event_timestamp;
~~~

Trong production, thêm **row/revision ID để phá hòa ổn định**, chính sách update/delete và version hóa; không chạy full-history recomputation rồi gắn thời gian quá khứ tùy tiện cho một feature chỉ mới được công bố hôm nay.

### 7.3. Tập entity input cho Feast

Một bảng entity gồm **sáu yêu cầu dự báo**, có `request_id`, `customer` và `event_timestamp` bằng **prediction_at**. Feast thường yêu cầu datetime thực thay cho chuỗi giờ; ngày dùng trong ví dụ phải đến từ **manifest của bài chạy**, vì dữ kiện chỉ quy định **cùng một ngày UTC**:

~~~python
import pandas as pd
from feast import FeatureStore

# utc_day: chuỗi ngày được chọn cho bộ dữ liệu thử, ví dụ "YYYY-MM-DD".
# Phải giống ngày được dùng khi xây offline feature source.
def make_entity_df(utc_day: str) -> pd.DataFrame:
    requests = [
        ("P01", "C1", "08:04"),
        ("P02", "C1", "09:00"),
        ("P03", "C1", "09:15"),
        ("P04", "C1", "09:25"),
        ("P05", "C2", "09:00"),
        ("P06", "C2", "09:10"),
    ]
    return pd.DataFrame({
        "request_id": [r[0] for r in requests],
        "customer": [r[1] for r in requests],
        "event_timestamp": pd.to_datetime(
            [f"{utc_day}T{r[2]}:00Z" for r in requests],
            utc=True,
        ),
    })

# utc_day_from_manifest phải được lấy từ manifest đã chốt.
store = FeatureStore(repo_path="feature_repo")
entity_df = make_entity_df(utc_day_from_manifest)
historical = store.get_historical_features(
    entity_df=entity_df,
    features=[
        "customer_observable_state:latest_value",
        "customer_observable_state:selected_event_at",
    ],
).to_df()
~~~

**Điều kiện tiên quyết:** `customer_observable_state` phải là FeatureView đã được khai báo trong một Feast repository, có khóa entity `customer`, offline source từ **bảng trạng thái dẫn xuất** và **event timestamp = state_available_at**; `utc_day_from_manifest` phải được ứng dụng cung cấp. Mẫu code minh họa cách tạo entity input và gọi historical retrieval, **không phải chương trình có thể chạy độc lập khi chưa cấu hình Feast/adapter và dữ liệu nguồn**.

Trong các phiên bản và offline store khác nhau, cơ chế TTL, deduplication, created timestamp và kiểu dữ liệu có thể khác. Đừng dùng **created_timestamp** như một “lá chắn” thay cho điều kiện sẵn sàng nếu chưa xác minh semantics của cấu hình thực tế. Kiểm tra kết quả của Feast bằng **SQL reference và test ca đến muộn**, thay vì mặc nhiên tin rằng point-in-time join theo event timestamp đã đủ.

## 8. Đối chiếu với lịch sử đã phục vụ trực tuyến

Một bộ feature offline được tái dựng “đúng theo công thức” vẫn có thể khác **giá trị đã được hệ thống online phục vụ thực sự** vì cache, độ trễ materialization, lỗi publish, thay đổi quyền hoặc phiên bản code. Vì thế cần lưu **serving history tại thời điểm trả kết quả**, không truy vấn lại *online store hiện tại* rồi tuyên bố đó là giá trị lịch sử.

### 8.1. Mẫu nhật ký online bất biến

Mỗi yêu cầu có ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| **request_id / customer / prediction_at** | Khóa và mốc dùng để tái dựng; trong production dùng ID có phân quyền phù hợp. |
| **served_at** | Thời điểm response thực tế được phục vụ; tách khỏi prediction_at. |
| **feature_present** | Có feature hợp lệ được phục vụ hay không; tách **missing** khỏi giá trị bằng 0. |
| **served_value** | Giá trị đã trả nếu có; NULL khi không có. |
| **served_selected_event_at** | Event time thực sự được chọn ở đường online, khi hệ thống có khả năng log. |
| **served_feature_available_at** | Lần công bố/feature-state version thực tế được đọc. |
| **feature_view_version / data_version** | Phiên bản định nghĩa feature và snapshot/nguồn đang phục vụ. |
| **serving_artifact_version / request_trace_id** | Phiên bản dịch vụ và trace phục vụ điều tra. |

Không có các giá trị observed online thực trong đề bài, vì vậy **không được tự khẳng định sáu yêu cầu đã MATCH**. Cần so **sáu kết quả offline kỳ vọng** ở mục 5.1 với nhật ký online thực của đúng sáu request ID, đúng mốc dự báo và cùng phiên bản hoặc có giải thích về version.

### 8.2. Mẫu truy vấn phát hiện khóa lệch

Giả sử pipeline đã lưu `audit.offline_expected` (một dòng cho mỗi request) và `audit.online_serving_history` (một dòng đã chọn theo request thực tế), với cột như sau:

- `offline_expected(request_id, customer, prediction_at, feature_present, selected_value, selected_event_at, data_version, cutoff_at)`
- `online_serving_history(request_id, feature_present, served_value, served_selected_event_at, data_version, served_at)`

~~~sql
-- Ví dụ PostgreSQL/DuckDB: IS DISTINCT FROM so sánh NULL an toàn.
SELECT
    e.request_id,
    e.customer,
    e.prediction_at,
    e.selected_value AS offline_value,
    h.served_value AS online_value,
    e.selected_event_at AS offline_event_at,
    h.served_selected_event_at AS online_event_at,
    e.data_version AS offline_data_version,
    h.data_version AS online_data_version,
    e.cutoff_at,
    CASE
        WHEN h.request_id IS NULL
            THEN 'MISSING_SERVING_LOG'
        WHEN e.feature_present IS DISTINCT FROM h.feature_present
            THEN 'PRESENCE_MISMATCH'
        WHEN e.feature_present = FALSE AND h.feature_present = FALSE
            THEN 'MATCH_MISSING'
        WHEN e.selected_value IS DISTINCT FROM h.served_value
          OR e.selected_event_at IS DISTINCT FROM h.served_selected_event_at
            THEN 'VALUE_OR_EVENT_MISMATCH'
        WHEN e.data_version IS DISTINCT FROM h.data_version
            THEN 'VERSION_DIFFERENCE_REVIEW'
        ELSE 'MATCH'
    END AS comparison_status
FROM audit.offline_expected AS e
LEFT JOIN audit.online_serving_history AS h
  ON e.request_id = h.request_id
ORDER BY e.request_id;
~~~

**Lưu ý:** truy vấn giả định log đã được chuẩn hóa **một dòng/ID**, còn nguyên bản không bị sửa và các trường `feature_present` không NULL. Trường hợp online có nhiều lần phục vụ cùng request (retry), cần chính sách **attempt_id/response_id** rõ ràng; không dùng một `DISTINCT` tùy tiện làm mất sự khác biệt. Trong môi trường thực, phiên bản của **dataset offline được tái dựng** có thể khác phiên bản của **online deployment**; khi đó phải kiểm tra lineage/ánh xạ phiên bản trước khi coi sự khác nhau là lỗi giá trị.

### 8.3. Lưu phiên bản, cutoff và các khóa lệch

Một manifest đối chiếu có thể theo mẫu:

~~~yaml
reconstruction_id: pit-replay-001
practice_context_id: du-lieu-cho-ml-va-rag
time_basis: UTC
feature_definition_version: "feature-v1"
source_data_version: "snapshot-example-001"
code_commit: "<commit-cua-pipeline>"
cutoff_at: "<thoi-diem-chot-UTC>"
input_request_ids: [P01, P02, P03, P04, P05, P06]
expected_request_count: 6
online_history_reference: "<duong-dan-hoac-ID-log-online-thuc>"
observed_online_status: "NOT_YET_COMPARED"
mismatch_request_ids: []
notes: "Danh sách mismatch chỉ được cập nhật sau khi có log thật."
~~~

Giá trị trong dấu `<...>` là **placeholder bắt buộc thay bằng dữ liệu từ quá trình chạy thực tế**; không được dùng như bằng chứng đã triển khai. Nếu có key lệch, lưu `request_id`, nguyên nhân (missing, value, event, version), `prediction_at`, phiên bản liên quan và run ID. Nếu chưa có log online, để trạng thái **NOT_YET_COMPARED**, không ghi “0 mismatches” như đã đạt kiểm thử; một mảng rỗng ở trạng thái chưa kiểm tra không chứng minh hai hệ thống khớp nhau.

## 9. Lateness, backfill và correction: dữ liệu mới đến không được sửa trái phép quá khứ

Trong kho dữ liệu/lakehouse, backfill có thể tạo lại bảng lịch sử từ nguồn đã đầy đủ dữ liệu. Với ML, thao tác ấy có thể làm **training set trông hoàn hảo hơn online serving từng có**, trừ khi có logic “biết được từ lúc nào”.

| Tình huống | Rủi ro | Quy tắc xử lý |
| --- | --- | --- |
| Sự kiện đến muộn | event_at cũ hơn prediction nhưng available_at mới hơn. | Lọc đồng thời hai thời điểm trước khi xếp hạng. |
| Chỉnh sửa một giá trị đã công bố | Giá trị correction hôm nay bị gán về mốc event_at cũ. | Giữ lịch sử revision và first-servable time; query as-of theo tri thức thực. |
| Pipeline batch chạy lại | Bảng tái tạo mới có thể chứa dữ liệu không tồn tại ở lần dự báo cũ. | Dùng nguồn có version, cutoff và metadata publication gốc. |
| Caching/online materialization trễ | Offline thấy giá trị đã publish ở lake nhưng online chưa nhìn thấy. | available_at phải phản ánh đường phục vụ đang được đối chiếu; ghi lag. |
| Source timestamp sai | Event time tương lai/âm latency làm sai join. | Kiểm tra clock skew, nguồn gốc timestamp và quarantine khi cần. |
| Dữ liệu bị xóa hoặc hạn chế truy cập | Offline replay truy xuất feature không còn được phép dùng. | Áp chính sách riêng tư/truy cập tương ứng; retention và audit chỉ giữ theo phạm vi cho phép. |

**Một giá trị mới nhận không mặc nhiên nên trở thành trạng thái mới nhất**. Với C1, sự kiện **08:50** đến lúc **09:20** nhưng vẫn **cũ hơn sự kiện 09:10 đã sẵn sàng từ 09:15**; bảng current feature không được thay 30 thành 25.

### 9.1. Bitemporal thinking

Có thể xem:

- **Valid/event time:** mốc nghiệp vụ của một sự kiện hoặc giá trị.
- **Transaction/knowledge time:** mốc hệ thống biết và có thể sử dụng giá trị đó.

Bảng cần giữ dấu vết cả hai để trả lời câu hỏi: **“Tại lúc T, hệ thống đã biết điều gì về một sự kiện xảy ra lúc E?”**. Với các giá trị sửa nhiều lần, đôi khi cần thêm `valid_from/valid_to`, `known_from/known_to`, bản revision và chính sách supersede. Không nên xem một snapshot hiện hành chứa toàn bộ lịch sử là đủ để tái tạo tri thức trong quá khứ.

## 10. Triển khai pipeline có thể kiểm toán trong DataOps

Một quy trình vận hành có thể tách thành:

~~~mermaid
flowchart TD
    A["Nguồn / CDC: event_at và source ID"] --> B["Ingest: ingested_at, source snapshot"]
    B --> C["Spark/dbt transform + data quality"]
    C --> D["Commit và xác định available_at theo đường phục vụ"]
    D --> E["Feature event history + source/version"]
    E --> F["Tạo servable-state history cho Feast"]
    G["Prediction requests + prediction_at"] --> H["Historical PIT retrieval"]
    F --> H
    H --> I["Training/evaluation dataset có NULL đúng nghĩa"]
    J["Immutable online serving logs"] --> K["Offline/online parity checks"]
    I --> K
    K --> L["Mismatch keys + cutoff + lineage + run ID"]
~~~

**Điểm quan trọng ở bước D:** nếu feature phải qua cả quality gate, materialization và đồng bộ vào online store mới có thể phục vụ, `available_at` cần lấy mốc phản ánh **nơi thực sự sử dụng**. Có thể cần hai trường riêng **offline_available_at** và **online_available_at** nếu hai đường truy cập có độ trễ khác nhau; không lấy mốc offline sớm hơn để biện minh rằng model online cũng đã có dữ liệu.

### 10.1. Dữ liệu cần bất biến hoặc có version rõ ràng

- **Raw event log:** event ID, event_at, nguồn, phiên bản, thời điểm ingest.
- **Feature computation log:** feature version, source snapshot, code commit, transform result.
- **Publish/availability log:** khi nào giá trị đạt điều kiện và được phục vụ ở đích, trạng thái kiểm thử, quyền truy cập.
- **Training requests:** request_id, entity, prediction_at, label window (nếu có) và cutoff.
- **Serving audit:** response của online service tại lúc phục vụ, có `feature_present`, giá trị thực, ID phiên bản.
- **Lineage:** liên kết các ID giữa nguồn, transformation, feature source, Feast repo và model/training artifact.

Kiểm tra **uniqueness, nullability, thứ tự revision, timezone, monotonic availability** theo chính sách. `available_at` trễ lâu bất thường nên tạo metric để điều tra; **không thay thế bằng event_at** để các kiểm thử trở nên dễ đạt.

### 10.2. Metrics và SLO

| Metric | Ý nghĩa |
| --- | --- |
| **Availability lag** | `available_at - event_at` khi đồng hồ hợp lệ; phân phối p50/p95 và outliers. |
| **Feature missing rate at prediction** | Số request không có feature hợp lệ / số request phải có theo định nghĩa. |
| **Late-arrival rate** | Tỷ lệ event có mốc sẵn sàng đến sau ngưỡng nghiệp vụ. |
| **Offline/online parity rate** | Số request khớp/đã so sánh với log online thực; tách MISSING_SERVING_LOG. |
| **Incorrect future-use count** | Số feature được chọn có event_at hoặc available_at sau prediction_at; phải là 0. |
| **Rebuild reproducibility** | Cùng snapshot, code và cutoff cho cùng một tập kết quả/khóa. |

Khi đo parity, cần có đủ mẫu, phân biệt lỗi do **hai phiên bản khác nhau** và lỗi do **thật sự chọn sai giá trị**. Một pipeline thành công về mặt hạ tầng nhưng vẫn có leakage nếu chọn sai thời gian.

## 11. Bài thực hành: tái dựng dữ liệu theo thời điểm dự báo

Sử dụng **đúng bốn dòng feature và sáu yêu cầu** ở mục 4, dưới mã thực hành **`du-lieu-cho-ml-va-rag`**. Tất cả mốc giờ là **UTC trong cùng một ngày**, không có dữ liệu nào khác.

**Yêu cầu:**

1. Viết một truy vấn SQL trả **đúng một dòng/request_id**, giữ lại cả hai request không có feature. Áp điều kiện đồng thời `event_at <= prediction_at` và `available_at <= prediction_at`, chọn `event_at` mới nhất và không biến NULL thành 0.
2. Tính bằng tay giá trị tại từng mốc **C1/08:04**, **C1/09:00**, **C1/09:15**, **C1/09:25**, **C2/09:00** và **C2/09:10**, đồng thời ghi event_at/available_at đã chọn.
3. Cố ý bỏ điều kiện `available_at <= prediction_at`. Riêng **C1/09:00** sẽ chọn dòng nào, giá trị bao nhiêu và vì sao đó là leakage?
4. Dựng bảng **servable-state history** cho một FeatureView Feast: giữ `selected_event_at` và lấy `state_available_at` làm event timestamp của trạng thái dẫn xuất. Vì sao không đăng ký thẳng `event_at` gốc nếu historical retrieval chỉ dựa vào event timestamp?
5. Thiết kế kiểm tra với **lịch sử giá trị đã phục vụ online**. Nêu tối thiểu những khóa, timestamp, version và trạng thái missing cần log; cách lưu **mismatch_request_ids**, **cutoff_at** và **source data version**. Nếu thiếu log online thực, được kết luận parity đã PASS không?
6. Nêu ít nhất hai kiểm thử thêm cho **backfill/correction/available_at bị ghi sai** và cách đảm bảo dữ liệu đến muộn không đổi lịch sử hợp lệ.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Truy vấn ở mục 5 dùng `LEFT JOIN` để giữ mọi request, lọc cả hai mốc thời gian, rồi `ROW_NUMBER()` theo `event_at DESC`. Hai request không có feature giữ **NULL**.

**Câu 2.** Kết quả:

| Request | Giá trị | Event đã chọn | Sẵn sàng từ |
| --- | ---: | --- | --- |
| C1 lúc 08:04 | **NULL (chưa có dữ liệu)** | NULL | NULL |
| C1 lúc 09:00 | **10** | 08:00 | 08:05 |
| C1 lúc 09:15 | **30** | 09:10 | 09:15 |
| C1 lúc 09:25 | **30** | 09:10 | 09:15 |
| C2 lúc 09:00 | **NULL (chưa có dữ liệu)** | NULL | NULL |
| C2 lúc 09:10 | **60** | 08:30 | 09:10 |

**Câu 3.** Chỉ lọc event_at sẽ chọn **C1/08:50/09:20/value 25** cho mốc 09:00, trong khi giá trị ấy chưa sẵn sàng; đúng phải là **10**. Đây là dữ liệu từ tương lai theo **availability/knowledge time**.

**Câu 4.** Lịch sử trạng thái: C1 lúc **08:05 → 10** (event 08:00), **09:15 → 30** (event 09:10), **09:20 → vẫn 30** (event mới nhất được phép vẫn 09:10); C2 lúc **09:10 → 60** (event 08:30). Feast historical join trên trạng thái có event timestamp = **thời điểm trạng thái có thể phục vụ**; nếu dùng event_at của sự kiện 08:50, tại 09:00 có thể lấy nhầm 25. Cần kiểm chứng TTL và cấu hình offline source/FeatureView thực.

**Câu 5.** Cần `request_id`, customer, prediction_at, served_at, feature_present, served_value, selected_event_at, timestamp availability/state, feature version, source/data version, cutoff_at và run/trace IDs. So từng request offline–online, phân biệt **MATCH**, **MISSING**, **VALUE/STATE MISMATCH**, **VERSION DIFFERENCE**, **MISSING_SERVING_LOG**. Lưu các request ID lệch. **Không** được kết luận parity PASS khi chưa có nhật ký online thực; dùng trạng thái **NOT_YET_COMPARED**.

**Câu 6.** Thử backfill cùng snapshot/manifest phải ra cùng tập kết quả; thêm event có event_at cũ nhưng available_at sau prediction không được làm thay kết quả lịch sử; sửa giá trị nguồn phải tạo revision với thời điểm có thể phục vụ thật; phát hiện `available_at` bị backdate hoặc tương lai vô lý; test timezone/NULL/tie-break có kết quả ổn định.

</details>

## 12. Checklist áp dụng cho feature engineering và ML DataOps

- [ ] Mỗi feature có định nghĩa **event_at**, **available_at**, entity key, version và nguồn đo rõ ràng.
- [ ] **available_at** phản ánh lúc dữ liệu thật sự dùng được trên đường phục vụ cần đối chiếu, không sao chép tùy tiện `event_at`.
- [ ] Historical feature join áp dụng **cả hai điều kiện thời gian** và chọn **event_at mới nhất** trong số bản ghi hợp lệ.
- [ ] Giá trị thiếu giữ dạng **NULL/feature_present=false**; chỉ impute nếu có chính sách ML rõ và ghi riêng phép biến đổi.
- [ ] Các bản ghi late arrival/correction có revision và first-servable time, không backdate để thay tri thức quá khứ.
- [ ] Dữ liệu huấn luyện lưu **snapshot/data_version, feature definition version, code commit, cutoff_at, source lineage**.
- [ ] Tập entity input cho Feast dùng **prediction_at** và lịch sử trạng thái feature có event timestamp phản ánh availability nếu đó là cách đảm bảo semantics PIT.
- [ ] Có bộ kiểm thử âm tính **C1/09:00** và ca **C1/09:25** để phát hiện chọn nhầm theo available_at.
- [ ] Đối chiếu với log online **đã được ghi ngay khi phục vụ**, không lấy online store hiện tại làm quá khứ.
- [ ] Log thiếu hoặc lệch phiên bản không được tự động đánh dấu MATCH; lưu **mismatch keys** và người xử lý.
- [ ] CI/DataOps kiểm tra timezone, NULL, duplicates, TTL, completeness, parity và tái dựng sau backfill.
- [ ] Audit/serving logs và ID khách hàng được bảo vệ theo chính sách truy cập và lưu giữ; không xuất dữ liệu nhạy cảm ra test công khai.

**Kết luận:** xây feature cho ML không chỉ là chọn giá trị có `event_at` gần thời điểm dự báo nhất. Bài toán thực là **khôi phục đúng những gì hệ thống đã có thể biết và sử dụng tại thời điểm đó**. Ghi đồng thời **event_at** và **available_at**, dựng point-in-time join có kiểm chứng, chuẩn bị trạng thái khả dụng cho Feast và đối chiếu với serving history giúp tránh leakage, duy trì tính tái lập và bảo đảm dữ liệu huấn luyện phản ánh điều kiện triển khai thật.
