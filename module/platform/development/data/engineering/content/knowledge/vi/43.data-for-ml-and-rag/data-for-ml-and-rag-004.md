# Dùng Feast để truy xuất dữ liệu lịch sử và đối chiếu với truy vấn SQL trên mẫu đã biết

## 1. Bối cảnh, phạm vi và mục tiêu học tập

Trong **DATA_ENGINEERING**, dữ liệu đi từ hệ thống nguồn qua pipeline batch/streaming, Spark, dbt, data warehouse hoặc lakehouse rồi tới mô hình máy học (ML) và hệ truy xuất tăng cường (RAG). Điểm khó không chỉ là tạo bảng feature hoặc lập chỉ mục: **một giá trị đúng ở hiện tại chưa chắc đã tồn tại hoặc được phép sử dụng ở thời điểm dự báo/truy vấn trong quá khứ**.

Ví dụ, feature có **event_at = 08:50** nhưng **available_at = 09:20** không được đưa vào một dự báo lập lúc **09:00**. Nếu chỉ tìm giá trị có event_at gần 09:00 nhất, mô hình sẽ sử dụng thông tin từ tương lai so với thời điểm nó thực sự có thể đọc được. Tương tự, một đoạn tài liệu đã bị thu hồi quyền nhưng vẫn nằm trong chỉ mục vector hoặc cache **không được phép xuất hiện trong phản hồi RAG**.

Bài học này sử dụng đúng tình huống thực hành **du-lieu-cho-ml-va-rag** đã được giao, gồm hai nhánh dữ kiện **độc lập**:

- **Nhánh A — ML/Feast:** bốn dòng feature lịch sử của C1/C2, sáu mốc dự báo UTC và kết quả chuẩn; viết SQL xét cả thời điểm phát sinh và thời điểm sẵn sàng, sau đó so với lịch sử Feast/online.
- **Nhánh B — RAG:** tài liệu D7, hai tài khoản A/B, các mốc thu hồi quyền, đổi phiên bản và xóa từ **10:00 tới 10:19**; kiểm tra chống rò rỉ qua chỉ mục cũ, citation, cache và replay.

Không cộng dồn số liệu C1/C2 với số đoạn D7: hai nhánh dùng chung nguyên tắc **dữ liệu chỉ được dùng khi hợp lệ tại thời điểm truy vấn**, không phải một bộ bảng liên kết.

Sau bài này, người học có thể:

1. Giải thích **point-in-time correctness**, **training-serving skew**, **feature availability** và **data leakage**.
2. Phân biệt **event_at**, **available_at**, **prediction_at**, thời điểm online được phục vụ và thời điểm snapshot được chốt.
3. Viết truy vấn SQL trả đúng sáu kết quả chuẩn, kể cả **NULL khi chưa có dữ liệu**.
4. Hiểu giới hạn của point-in-time join mặc định trong **Feast**, không nhầm **created timestamp** với kiểm tra availability tại từng dự báo.
5. Xây một **serving-state history** cho Feast để tái hiện được trạng thái feature có thể đọc ở mỗi mốc.
6. Đối chiếu kết quả SQL, Feast và **lịch sử thực tế đã được online store phục vụ**, ghi data version, cutoff và các khóa chênh lệch.
7. Áp dụng nguyên tắc thời điểm và quyền vào truy xuất RAG, không đồng nhất thời gian chặn truy cập với thời gian dọn đoạn trong chỉ mục.

> Toàn bộ giờ trong tình huống thực hành dùng **UTC và nằm trong cùng một ngày**; đề bài không ấn định ngày lịch. Các ví dụ SQL dùng kiểu **TIME** và ví dụ Feast nhận ngày UTC qua tham số **TEST_DAY_UTC** để không tự gán ngày khác. Cấu hình Feast chỉ minh họa một cách triển khai, cần kiểm chứng theo phiên bản Feast và offline store/registry thực tế. Không có log online thực tế trong đầu vào, nên **không được giả định đã quan sát hay đã đạt parity**.

## 2. Feature lịch sử có hai mốc thời gian khác nhau

### 2.1. Định nghĩa chính xác

| Trường | Ý nghĩa | Câu hỏi |
|---|---|---|
| **customer** | Entity key | Đang dựng feature cho chủ thể nào? |
| **event_at** | Thời điểm sự kiện/feature phát sinh theo nghiệp vụ | Giá trị mô tả trạng thái của lúc nào? |
| **available_at** | Thời điểm hệ thống dự báo có thể truy cập giá trị | Tới mốc dự báo, giá trị đã thực sự có mặt chưa? |
| **prediction_at** | Thời điểm cần dựng lại bộ đầu vào dự báo | Một mô hình chạy vào lúc nào? |
| **value** | Giá trị feature | Nếu được phép dùng, số nào được chọn? |
| **source/version** | Phiên bản dữ liệu và xử lý | Có thể tái lập đúng kết quả được không? |

Điều kiện hợp lệ bắt buộc của tình huống:

\[
\operatorname{eligible}(f,p)
= (f.customer=p.customer)
\land(f.event\_at\le p.prediction\_at)
\land(f.available\_at\le p.prediction\_at).
\]

Trong các dòng hợp lệ của **cùng khách hàng**, chọn dòng có **event_at mới nhất**. Nếu không có dòng hợp lệ, kết quả là **chưa có dữ liệu/NULL**, tuyệt đối không tự biến thành 0.

Điều kiện hai mốc thời gian được nối bằng **AND**, không phải OR; dấu **≤** cho phép một feature bắt đầu hợp lệ **đúng thời điểm** nó sẵn sàng.

### 2.2. Vì sao event_at không đủ?

Mô hình được đánh giá như thể chạy lúc **09:00** không thể biết một thay đổi phát sinh lúc **08:50** nhưng đến **09:20** mới được phục vụ. Nếu SQL chỉ lọc **event_at ≤ 09:00**, giá trị này sẽ được chọn trái với tình trạng thông tin thực tế tại thời điểm dự báo. Đây là dạng **look-ahead leakage** hoặc **feature availability leakage**.

Không nên đánh đồng:

- **event time** với **processing time**;
- **available_at** với **created_timestamp** được dùng để ưu tiên các bản ghi trùng event timestamp;
- **snapshot hiện nay** với **trạng thái online store đã trả vào một thời điểm trong quá khứ**.

Availability cần có **định nghĩa kỹ thuật**: ví dụ khi feature đã hoàn thành tính toán, được ghi thành công vào serving store và có thể truy vấn theo đúng quyền. Ghi thời điểm ở upstream ingestion chưa đủ nếu downstream materialization còn trễ.

## 3. Dữ liệu chuẩn của nhánh ML: C1 và C2

Giữ nguyên bốn dòng được giao:

~~~csv
customer,event_at,available_at,value
C1,08:00,08:05,10
C1,08:50,09:20,25
C1,09:10,09:15,30
C2,08:30,09:10,60
~~~

Và sáu cặp khách hàng–mốc dự báo với đáp án cố định:

| Khách hàng | Mốc dự báo UTC | Kết quả kỳ vọng | Căn cứ |
|---|---|---|---|
| **C1** | **08:04** | **Chưa có dữ liệu** | Feature 08:00 chưa available cho tới 08:05 |
| **C1** | **09:00** | **10** | Feature 08:50 chỉ available từ 09:20 |
| **C1** | **09:15** | **30** | Feature event 09:10 sẵn sàng đúng 09:15 |
| **C1** | **09:25** | **30** | Feature 09:10 mới hơn event 08:50 dù 08:50 cũng đã available |
| **C2** | **09:00** | **Chưa có dữ liệu** | Event 08:30 chỉ available từ 09:10 |
| **C2** | **09:10** | **60** | Cả event_at và available_at đều không sau mốc dự báo |

**Không đổi thứ tự, giá trị hay mốc giờ** khi xây bộ đối chiếu; mã khách hàng C1/C2 thuộc bộ dữ liệu thử nghiệm, không phải dữ liệu định danh thật.

### 3.1. Phân tích từng thời điểm quan trọng

**C1 lúc 08:04:** event 08:00 đã xảy ra nhưng đến 08:05 mới có thể đọc. Vì vậy không có feature hợp lệ; giá trị kết quả phải là **NULL**, không phải 0 hay 10.

**C1 lúc 09:00:** event 08:00/available 08:05/value 10 đã hợp lệ. Event 08:50/value 25 **chưa sẵn sàng** (available 09:20), vì vậy **10** mới là lựa chọn đúng. Đây là ca kiểm tra leakage cốt lõi.

**C1 lúc 09:15:** feature 09:10/value 30 vừa available tại 09:15. Điều kiện bằng nhau được chấp nhận; do đó kết quả **30**.

**C1 lúc 09:25:** value 25 và value 30 đều có thể đọc, nhưng value 30 có **event_at=09:10** mới hơn 08:50. Không chọn value 25 chỉ vì nó được publish lúc 09:20 muộn hơn.

**C2 lúc 09:00:** event 08:30/value 60 không được dùng vì available 09:10. **C2 lúc 09:10:** vừa hợp lệ và trả **60**.

### 3.2. So sánh feature được phép dùng và feature “nhìn từ hiện tại”

| Khách hàng–mốc | Chỉ lọc event_at có thể chọn | Lọc thêm available_at | Sai khác |
|---|---:|---:|---|
| C1–08:04 | NULL | NULL | Không |
| **C1–09:00** | **25** | **10** | **Leakage** |
| C1–09:15 | 30 | 30 | Không |
| C1–09:25 | 30 | 30 | Không |
| **C2–09:00** | **60** | **NULL** | **Leakage** |
| C2–09:10 | 60 | 60 | Không |

Đề bài yêu cầu kiểm tra riêng **C1 lúc 09:00**; tuy nhiên, việc đối chiếu đầy đủ còn tìm ra **C2 lúc 09:00** là một ca sai nếu chỉ dùng event_at. Bảng này cho thấy khác biệt giữa việc truy vấn lịch sử **theo sự kiện** và lịch sử **thông tin thực sự có sẵn tại lúc dự báo**.

## 4. SQL chuẩn để dựng lại đầu vào dự báo

### 4.1. Một truy vấn tự chứa

Ví dụ dùng cú pháp kiểu **PostgreSQL** với TIME trên một ngày UTC. Người học có thể điều chỉnh VALUES, CAST và window function nếu dùng Spark SQL, DuckDB hoặc warehouse khác.

~~~sql
WITH feature_history(customer, event_at, available_at, value) AS (
    VALUES
        ('C1', TIME '08:00:00', TIME '08:05:00', 10),
        ('C1', TIME '08:50:00', TIME '09:20:00', 25),
        ('C1', TIME '09:10:00', TIME '09:15:00', 30),
        ('C2', TIME '08:30:00', TIME '09:10:00', 60)
),
predictions(prediction_id, customer, prediction_at) AS (
    VALUES
        ('P1', 'C1', TIME '08:04:00'),
        ('P2', 'C1', TIME '09:00:00'),
        ('P3', 'C1', TIME '09:15:00'),
        ('P4', 'C1', TIME '09:25:00'),
        ('P5', 'C2', TIME '09:00:00'),
        ('P6', 'C2', TIME '09:10:00')
),
ranked_candidates AS (
    SELECT
        p.prediction_id,
        p.customer,
        p.prediction_at,
        f.event_at AS matched_event_at,
        f.available_at AS matched_available_at,
        f.value,
        ROW_NUMBER() OVER (
            PARTITION BY p.prediction_id
            ORDER BY f.event_at DESC, f.available_at DESC
        ) AS rn
    FROM predictions AS p
    LEFT JOIN feature_history AS f
      ON f.customer = p.customer
     AND f.event_at <= p.prediction_at
     AND f.available_at <= p.prediction_at
)
SELECT
    prediction_id,
    customer,
    prediction_at,
    matched_event_at,
    matched_available_at,
    value AS feature_value
FROM ranked_candidates
WHERE rn = 1
ORDER BY prediction_id;
~~~

Trong dữ liệu thực hành, mỗi feature có event_at riêng biệt theo customer nên không có hòa thứ tự. Trong production, nếu cùng customer có nhiều bản với cùng **event_at**, phải có **source_version / record identifier và quy tắc tie-break chính thức**; không âm thầm chọn tùy ý bằng ingest time.

**Vì sao LEFT JOIN?** Nếu không có candidate, prediction row vẫn phải tồn tại với **feature_value = NULL**. Dùng INNER JOIN sẽ làm mất luôn C1–08:04 và C2–09:00, khiến quá trình đánh giá không còn đủ sáu dự báo.

### 4.2. Bảng kết quả SQL chuẩn

| prediction_id | customer | prediction_at | matched_event_at | matched_available_at | feature_value |
|---|---|---|---|---|---:|
| P1 | C1 | 08:04 | NULL | NULL | **NULL** |
| P2 | C1 | 09:00 | 08:00 | 08:05 | **10** |
| P3 | C1 | 09:15 | 09:10 | 09:15 | **30** |
| P4 | C1 | 09:25 | 09:10 | 09:15 | **30** |
| P5 | C2 | 09:00 | NULL | NULL | **NULL** |
| P6 | C2 | 09:10 | 08:30 | 09:10 | **60** |

Không dùng **COALESCE(feature_value, 0)** để làm đẹp output. Null ở đây mang nghĩa **thiếu thông tin có thể quan sát tại thời điểm dự báo**, còn giá trị 0 (nếu tồn tại) là một giá trị feature hợp lệ và cần được mô hình phân biệt.

### 4.3. Truy vấn sai cố ý để kiểm tra lỗi

Lỗi duy nhất sau đây là **thiếu điều kiện available_at**:

~~~sql
-- SAI: feature chua available van co the duoc chon.
LEFT JOIN feature_history AS f
  ON f.customer = p.customer
 AND f.event_at <= p.prediction_at
~~~

Với **C1–09:00**, phép lọc sai thấy event 08:50 và 08:00, chọn event mới nhất 08:50 nên cho **25**, trong khi expected **10**. Với **C2–09:00**, nó cho **60** trong khi expected **NULL**. Đây là regression fixture nên giữ trong kiểm thử sau này.

### 4.4. Lưu ý khi mở rộng nhiều ngày

TIME chỉ an toàn ở bài mẫu vì đề bài quy định **cùng một ngày UTC**. Với dữ liệu thật, dùng **TIMESTAMP có múi giờ hoặc thời điểm UTC được chuẩn hóa**, giữ ngày lịch và kiểm tra offset/DST ở miền nguồn nếu có. So sánh 23:58 hôm trước với 00:05 hôm sau không thể đúng nếu chỉ lưu giờ phút.

## 5. Feast giải quyết phần nào của truy xuất lịch sử?

**Feast** là một feature store phục vụ quản lý định nghĩa feature và truy xuất dữ liệu cho training hoặc online inference. Một quy trình thông dụng gồm:

1. **Entity** định nghĩa khóa join, ở đây là **customer**.
2. **Data source / offline store** chứa lịch sử feature.
3. **Feature view** định nghĩa cột, entity key, timestamp, TTL và nguồn dữ liệu.
4. **Feature store/registry** lưu metadata và định nghĩa được áp dụng.
5. **get_historical_features** dựng dữ liệu training theo **entity dataframe + event timestamp**.
6. **Materialization** đẩy trạng thái feature sang online store nếu cấu hình dùng online serving.
7. **get_online_features** đọc trạng thái online **hiện tại** của các entity, không mặc nhiên đọc lại chính xác các response từng được trả ở quá khứ.

### 5.1. Point-in-time join dựa vào event timestamp

Ở cách dùng phổ biến, Feast chọn một feature có **feature event timestamp không sau entity timestamp**, đáp ứng **TTL** và các quy tắc của offline store/feature view. Cơ chế này hữu ích để tránh chọn một feature phát sinh sau mốc dự báo.

**Nhưng:** Điều kiện **available_at ≤ prediction_at** trong bài là một ràng buộc **bổ sung**. Không được mặc định API lịch sử của Feast sẽ hiểu một cột bất kỳ tên **available_at** và tự loại dòng chưa sẵn sàng ở từng mốc dự báo.

Nếu nạp trực tiếp bốn dòng vào feature view với **event_timestamp = event_at**, Feast có thể trả **C1–09:00 = 25**, **C2–09:00 = 60**, do hai giá trị đó đã phát sinh nhưng chưa available. Kết quả này đúng với một phép point-in-time join đơn thuần trên event timestamp nhưng **không đúng với hợp đồng availability của bài**.

### 5.2. Không dùng created_timestamp như một “nút sửa” chung

Một số Feast offline source hỗ trợ **created_timestamp_column**, thường dùng trong ngữ cảnh dedup/chọn phiên bản đối với cùng event timestamp. Nó **không mặc nhiên tạo predicate**:

~~~sql
available_at <= prediction_at
~~~

cho mọi dòng entity lịch sử. Nếu cần bitemporal correctness, phải **thiết kế dữ liệu nguồn hoặc retrieval logic** rõ ràng và test kết quả trên sáu mốc đã biết.

### 5.3. TTL không phải availability

**Feature TTL** thường giới hạn mức độ cũ của feature so với prediction time. Nó không tự chứng minh một feature đã sẵn sàng để phục vụ. Với dataset nhỏ này, một TTL đủ bao trùm khoảng thời gian trong cùng ngày được dùng để **không vô tình loại một feature hợp lệ** khi kiểm tra ca availability. Trong production, TTL phải được chọn theo policy nghiệp vụ chứ không theo một bài test.

## 6. Cách 1: SQL eligibility gate là nguồn tham chiếu

Để tránh thay đổi thứ tự lựa chọn theo event_at, cách chắc chắn nhất để **đánh giá** bài mẫu là lấy SQL ở mục 4 làm **reference implementation**:

~~~mermaid
flowchart LR
    F["Feature facts: event_at, available_at"] --> S["SQL temporal eligibility"]
    P["Prediction entities + UTC times"] --> S
    S --> E["Best eligible feature by event_at"]
    E --> T["Training/evaluation input"]
    E --> A["Expected results + audit"]
~~~

Nếu sau đó chọn vận hành bằng Feast, phải chứng minh Feast truy xuất **tương đương với reference SQL** tại từng thời điểm, không chỉ kiểm tra schema. Có hai hướng:

- **Truy xuất đặc thù hai thời điểm** tại tầng offline store/SQL, rồi đưa tập kết quả hợp lệ vào quá trình training/evaluation. Đây là cách trực tiếp nhất để kiểm chứng kết quả đúng; không nhất thiết thay bằng lời gọi Feast raw historical khi Feast chưa hỗ trợ chính xác semantics mong muốn.
- **Dựng lịch sử trạng thái có thể phục vụ (serving-state history)** ở bước ETL, sau đó đăng ký vào Feast như một feature view mà timestamp biểu diễn **thời điểm trạng thái ấy bắt đầu có thể đọc**. Phần tiếp theo diễn giải phương án này.

Tuyệt đối **không** làm theo một trong hai lối tắt:

1. Chỉ lọc **available_at <= mốc lớn nhất trong batch dự báo** rồi nạp Feast raw: điều kiện này vẫn có thể dùng data chưa available cho những prediction_at sớm hơn.
2. Chọn feature bằng event_at qua Feast rồi **lọc bỏ nếu available_at > prediction_at**: khi feature mới nhất chưa available, cách đó tạo NULL thay vì **lùi về feature cũ hợp lệ** (như C1–09:00 cần 10). Phải tính lại từ tập candidate hợp lệ.

## 7. Cách 2: xây serving-state history trước khi Feast join

Để Feast có thể truy xuất trạng thái từng được cung cấp, dựng một bảng **thời điểm trạng thái phục vụ đổi giá trị**. Ở mỗi mốc một feature trở nên đủ điều kiện, chọn **event_at mới nhất trong những feature đã eligible tới mốc đó**.

Với một feature bất kỳ, mốc sớm nhất mà **cả hai điều kiện** có thể đồng thời đúng là:

\[
\text{eligible\_at} = \max(\text{event\_at},\text{available\_at}).
\]

Trong bộ mẫu, mọi available_at đều sau hoặc bằng event_at, nên **eligible_at bằng available_at**; định nghĩa tổng quát vẫn cần tính cả hai trường.

### 7.1. Những chuyển trạng thái phải tạo

| customer | serving_effective_at UTC | source_event_at | source_available_at | value | Diễn giải |
|---|---|---|---|---:|---|
| C1 | **08:05** | 08:00 | 08:05 | **10** | Feature đầu tiên có thể phục vụ |
| C1 | **09:15** | 09:10 | 09:15 | **30** | Feature mới hơn đã sẵn sàng |
| C2 | **09:10** | 08:30 | 09:10 | **60** | Feature đầu tiên của C2 đã sẵn sàng |

**Không tạo chuyển trạng thái C1=25 lúc 09:20**, vì dù feature event 08:50 vừa available thì feature event 09:10/value 30 đã sẵn sàng từ 09:15 và vẫn **mới hơn theo event_at**. Lúc 09:20, giá trị tốt nhất được phục vụ **không đổi**.

~~~mermaid
flowchart LR
    A["C1: 08:00 / available 08:05 / value 10"] --> S1["08:05: state = 10"]
    B["C1: 09:10 / available 09:15 / value 30"] --> S2["09:15: state = 30"]
    C["C1: 08:50 / available 09:20 / value 25"] --> N["09:20: no state change"]
    S1 --> S2
    S2 --> N
~~~

### 7.2. SQL dựng state có kiểm tra thứ tự

SQL minh họa kiểu PostgreSQL dưới đây chạy trên **đúng bốn dòng của bài** (các trường TIME vì cùng ngày):

~~~sql
WITH feature_history(customer, event_at, available_at, value) AS (
    VALUES
        ('C1', TIME '08:00:00', TIME '08:05:00', 10),
        ('C1', TIME '08:50:00', TIME '09:20:00', 25),
        ('C1', TIME '09:10:00', TIME '09:15:00', 30),
        ('C2', TIME '08:30:00', TIME '09:10:00', 60)
),
events AS (
    SELECT
        customer, event_at, available_at, value,
        GREATEST(event_at, available_at) AS eligible_at
    FROM feature_history
),
candidate_change_times AS (
    SELECT DISTINCT customer, eligible_at
    FROM events
),
ranked AS (
    SELECT
        t.customer,
        t.eligible_at AS serving_effective_at,
        e.event_at AS source_event_at,
        e.available_at AS source_available_at,
        e.value,
        ROW_NUMBER() OVER (
            PARTITION BY t.customer, t.eligible_at
            ORDER BY e.event_at DESC, e.available_at DESC
        ) AS rank_in_state
    FROM candidate_change_times t
    JOIN events e
      ON e.customer = t.customer
     AND e.event_at <= t.eligible_at
     AND e.available_at <= t.eligible_at
),
best_state AS (
    SELECT customer, serving_effective_at,
           source_event_at, source_available_at, value
    FROM ranked
    WHERE rank_in_state = 1
),
changes AS (
    SELECT
        *,
        LAG(source_event_at) OVER (
            PARTITION BY customer ORDER BY serving_effective_at
        ) AS previous_source_event_at
    FROM best_state
)
SELECT
    customer,
    serving_effective_at,
    source_event_at,
    source_available_at,
    value
FROM changes
WHERE previous_source_event_at IS DISTINCT FROM source_event_at
ORDER BY customer, serving_effective_at;
~~~

Truy vấn tạo **ba chuyển trạng thái** nêu ở bảng trên, bỏ qua sự kiện C1 08:50/value 25 khi đến 09:20 vì không thay đổi feature được phép dùng. SQL dùng **IS DISTINCT FROM** thuộc nhóm dialect hỗ trợ, cần điều chỉnh khi chạy Spark SQL/warehouse khác.

**Giới hạn khi mở rộng:** Để xử lý nhiều event có cùng timestamp, cần source_version/record_id và chính sách ordering xác định. Phải tính được cả **chuyển trạng thái do correction/delete/retraction**, không chỉ feature xuất hiện mới; ví dụ hiện tại chưa có delete. Không được suy rằng ba chuyển trạng thái là đủ cho mọi feature pipeline.

## 8. Đăng ký state history vào Feast

### 8.1. Vì sao timestamp của state view khác event_at gốc?

Ở bảng serving-state history, **serving_effective_at** là thời điểm giá trị feature tốt nhất bắt đầu **có thể được đọc**, còn **source_event_at** được giữ để giải thích tại sao giá trị đó được chọn. Khi Feast làm point-in-time join trên **serving_effective_at**, kết quả thể hiện **trạng thái đã được công bố** tại mốc dự báo thay vì chọn raw event xảy ra gần nhất.

**Không chỉ đổi tên event timestamp raw thành available_at.** Nếu nạp bốn dòng raw với timestamp=available_at, ở **C1–09:25** Feast có thể chọn dòng available **09:20/value 25**, dù event 08:50 cũ hơn dòng event 09:10/value 30 đã available lúc 09:15. Bảng state phải được **tính lại theo event_at trước**.

### 8.2. Cấu hình FeatureView minh họa

Sau khi biến đổi bảng state của mục 7 thành **Parquet có timestamp UTC đầy đủ** và lưu ở đường dẫn test đã được phép, một cách khai báo Feast như sau:

~~~python
# feature_repo/definitions.py
# Phac thao API Feast thong dung; kiem chung theo Feast version du an.
from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource
from feast.types import Int64

customer = Entity(
    name="customer",
    join_keys=["customer"],
)

customer_state_source = FileSource(
    path="data/customer_available_state.parquet",
    timestamp_field="serving_effective_at",
)

customer_available_state = FeatureView(
    name="customer_available_state",
    entities=[customer],
    ttl=timedelta(days=1),
    schema=[
        Field(name="value", dtype=Int64),
    ],
    source=customer_state_source,
    online=True,
)
~~~

Đây là **định nghĩa để người học triển khai trên một Feast repository đã được cấu hình**; đường dẫn, cách dùng FileSource, kiểu dtype và khả năng materialize cần xác nhận theo version của Feast/offline provider. Code không tạo tự động repository, không cung cấp registry hoặc online store. **TTL một ngày là giả định phục vụ bài test trong cùng ngày**, không phải policy sản xuất.

Lưu riêng **source_event_at, source_available_at, input_data_version, transform_version, state_snapshot_id** vào metadata/audit nếu không công bố chúng thành feature fields. Nếu chỉ có **value**, người kiểm tra khó giải thích một sai lệch khi replay.

### 8.3. Dựng entity dataframe ở đúng thời điểm

Feast historical retrieval thường cần **entity join key** và cột timestamp của mỗi hàng trong entity dataframe. Không dùng một mốc hiện tại cho cả batch nếu mục tiêu là dựng lại sáu dự báo lịch sử.

~~~python
import os
import pandas as pd
from feast import FeatureStore

# TEST_DAY_UTC do moi truong test cung cap; de bai khong an dinh ngay.
test_day = os.environ["TEST_DAY_UTC"]

def utc_at(clock_hhmm: str):
    return pd.Timestamp(f"{test_day}T{clock_hhmm}:00Z")

entity_df = pd.DataFrame({
    "prediction_id": ["P1", "P2", "P3", "P4", "P5", "P6"],
    "customer": ["C1", "C1", "C1", "C1", "C2", "C2"],
    "event_timestamp": [
        utc_at("08:04"),
        utc_at("09:00"),
        utc_at("09:15"),
        utc_at("09:25"),
        utc_at("09:00"),
        utc_at("09:10"),
    ],
})

store = FeatureStore(repo_path="feature_repo")
job = store.get_historical_features(
    entity_df=entity_df,
    features=["customer_available_state:value"],
    full_feature_names=True,
)
result = job.to_df()
~~~

Sau khi áp dụng định nghĩa FeatureView vào Feast registry theo quy trình dự án và cung cấp file Parquet đúng kiểu, **kết quả kỳ vọng theo prediction_id** là:

~~~text
P1 C1 08:04 -> NULL
P2 C1 09:00 -> 10
P3 C1 09:15 -> 30
P4 C1 09:25 -> 30
P5 C2 09:00 -> NULL
P6 C2 09:10 -> 60
~~~

**Lưu ý:** tên cột trả về có thể là **customer_available_state__value** khi dùng tên đầy đủ, tùy Feast API/version. Code là mẫu triển khai, **không khẳng định đã chạy**; phải kiểm tra schema thực, registry, timestamp dtype, TTL, data source và null handling trên môi trường cụ thể.

### 8.4. Assertion so sánh với kết quả chuẩn

~~~python
expected = {
    "P1": None,
    "P2": 10,
    "P3": 30,
    "P4": 30,
    "P5": None,
    "P6": 60,
}

feature_col = "customer_available_state__value"
observed = result.set_index("prediction_id")[feature_col].to_dict()

assert set(observed) == set(expected)
for prediction_id, want in expected.items():
    got = observed[prediction_id]
    if want is None:
        assert pd.isna(got), f"{prediction_id}: expected NULL, got {got}"
    else:
        assert pd.notna(got) and int(got) == want, (
            f"{prediction_id}: expected {want}, got {got}"
        )
~~~

Đây là test để **chạy sau khi đã cấu hình và thực sự lấy dữ liệu từ Feast**. Với bộ sáu trường hợp, một metric parity chung chưa đủ: phải xuất **danh sách prediction_id bị lệch và giá trị SQL/Feast tương ứng** để điều tra.

## 9. Tại sao so Feast với SQL phải kiểm tra cả provenance?

Sáu kết quả mong đợi cho biết **value cuối**, nhưng một hệ thống có thể tình cờ trả cùng số từ một nguồn sai. Vì thế cần giữ **khóa và timestamp của dòng nguồn được chọn**.

| Prediction | SQL expected value | SQL source event_at | SQL source available_at | Feast expected | Chú ý |
|---|---|---|---|---|---|
| P1 | NULL | NULL | NULL | NULL | Không có giá trị hợp lệ |
| P2 | 10 | 08:00 | 08:05 | 10 | Không được chọn 25 |
| P3 | 30 | 09:10 | 09:15 | 30 | Inclusive boundary |
| P4 | 30 | 09:10 | 09:15 | 30 | Không chọn value 25 available muộn hơn |
| P5 | NULL | NULL | NULL | NULL | Không được chọn 60 trước 09:10 |
| P6 | 60 | 08:30 | 09:10 | 60 | Inclusive boundary |

**Các cột provenance ở phía Feast** chỉ có thể xác minh nếu state view/source hoặc metadata phục vụ có lưu và truy xuất chúng. Không tuyên bố Feast tự xuất source_event_at khi FeatureView chỉ khai báo value. Một cách triển khai là **tạo feature fields bổ sung để debug có phân quyền**, hoặc join kết quả với **state audit table có version tương ứng**.

### 9.1. Tránh nhầm kết quả “đúng ngẫu nhiên”

Nếu một source về sau có hai dòng cùng value 30 nhưng event_at khác, so **value** đơn thuần vẫn pass dù chọn sai dòng. Mở rộng kiểm thử cần đối chiếu **entity key + prediction_at + source record identity + source event/availability + data version**, không chỉ feature vector.

### 9.2. Phải nhất quán về snapshot và code

Không so SQL chạy trên **snapshot N** với Feast retrieval chạy trên **snapshot N+1** rồi kết luận Feast lỗi. Trước khi đối chiếu:

1. Cố định nguồn dữ liệu ở cùng **source snapshot/version**.
2. Cố định phiên bản logic xây serving state, schema và registry Feast.
3. Cố định entity timestamps theo UTC và cách xử lý TTL.
4. Ghi **thời điểm chốt/cutoff** và mọi watermark liên quan.
5. Ghi rõ đây là **reference SQL**, **Feast offline**, hay **online serving observed history**.

Nếu một bản backfill mới thay đổi sự thật lịch sử, nó có thể cần **revision và đối chiếu lại**; không được âm thầm ghi đè các bằng chứng phục vụ cũ.

## 10. Đối chiếu với lịch sử feature đã phục vụ trực tuyến

Đề bài yêu cầu **“Đối chiếu với lịch sử giá trị đã phục vụ trực tuyến tại từng mốc”**. Điều này khác với việc gọi Feast online store ở thời điểm hiện tại.

### 10.1. Snapshot online hiện tại không phải lịch sử online

Nếu gọi:

~~~python
# Vi du API doc online hien tai, khong co tham so thoi diem qua khu.
response = store.get_online_features(
    features=["customer_available_state:value"],
    entity_rows=[{"customer": "C1"}],
).to_dict()
~~~

thì API đọc **trạng thái online hiện tại** theo cấu hình, không tự tái hiện C1 lúc 08:04, 09:00, 09:15 và 09:25. Nếu online hiện đã mang giá trị 30, gọi nhiều lần bây giờ không cho biết online từng thực sự trả 10 lúc 09:00 hay không.

**Phải có một trong các nguồn bằng chứng lịch sử**:

- **Online serving audit log** được ghi tại thời điểm request/response thực sự xảy ra.
- **Snapshot/version của online store** hoặc changelog phục vụ có thể tái dựng chính xác từng mốc.
- **Replay test với đồng hồ kiểm soát** trong môi trường thử nghiệm, ghi các response tại từng mốc và giữ artifact; đây là mô phỏng, phải phân biệt với log production thực.

Không có log/record lịch sử trong input được giao, nên **không thể tuyên bố online parity đã đạt**. Bảng sáu expected ở mục 3 chỉ là **oracle** để kiểm tra khi có bằng chứng.

### 10.2. Bảng log online nên lưu gì?

| Trường | Ý nghĩa |
|---|---|
| **run_id** | Lần test hoặc triển khai phục vụ |
| **prediction_id, customer, prediction_at_utc** | Khóa đối chiếu và mốc UTC |
| **request_received_at_utc / response_sent_at_utc** | Mốc request và response thực |
| **actual_value / missing_flag** | Giá trị **thực sự trả**, hoặc thiếu dữ liệu |
| **feature_view_version** | Phiên bản định nghĩa Feast đã áp dụng |
| **source_data_version** | Phiên bản dữ liệu đầu vào đã dùng |
| **state_snapshot_id / materialization_id** | Dữ liệu online được nạp từ bản nào |
| **source_event_at / source_available_at** | Provenance nếu cơ chế ghi nhận có hỗ trợ |
| **policy/permission version** | Quyền nếu feature có giới hạn theo tenant/user |
| **observation_status** | observed / reconstructed / not_available |

**Ví dụ khung đối chiếu**, trong đó **online_observed_value** chưa được gán vì không có bản log thực:

| Prediction ID | SQL expected | Feast expected | Online observed | Trạng thái |
|---|---:|---:|---|---|
| P1 | NULL | NULL | **Chưa cung cấp log** | Chưa kiểm chứng |
| P2 | 10 | 10 | **Chưa cung cấp log** | Chưa kiểm chứng |
| P3 | 30 | 30 | **Chưa cung cấp log** | Chưa kiểm chứng |
| P4 | 30 | 30 | **Chưa cung cấp log** | Chưa kiểm chứng |
| P5 | NULL | NULL | **Chưa cung cấp log** | Chưa kiểm chứng |
| P6 | 60 | 60 | **Chưa cung cấp log** | Chưa kiểm chứng |

Không điền giá trị **online_observed** bằng SQL expected; làm vậy tạo **bằng chứng giả** và che giấu training-serving skew.

### 10.3. Cách so khi đã có log online thật

1. Cố định **prediction_id, entity, prediction_at_utc** của từng bản ghi dự báo.
2. Lấy **online observed** tại mốc request thực, hoặc replay có ghi nhãn **simulated**.
3. Join với **SQL reference result** theo prediction_id và snapshot/version đã xác nhận.
4. So **missing vs present** trước; không coi NULL bằng 0.
5. Với giá trị có mặt, so số, kiểu, đơn vị và tolerance nếu feature floating point; ví dụ này dùng số nguyên nên so tuyệt đối.
6. Nếu sai, ghi **prediction_id, customer, prediction_at, expected, actual, source_event_at, source_available_at, source version, materialization watermark**.
7. Nếu không có log, ghi **NOT_VERIFIABLE** thay vì PASS hay FAIL.

Trong sản xuất, online request có thể đến **sau prediction_at** được ghi trong training row, hoặc feature store cập nhật bất đồng bộ. Khi đó so thời điểm phục vụ phải dựa vào **lúc hệ thống thực sự có thể đọc**, không dựa vào timestamp do client gửi nếu client có thể backdate tùy ý.

### 10.4. Dùng replay có đồng hồ kiểm soát

Khi cần bài lab mà không có online log, một trình tự hợp lệ là:

1. Dựng môi trường Feast online **cô lập**, không trỏ production.
2. Dùng đồng hồ/scheduler thử nghiệm để publish **C1=10 lúc 08:05**, **C2=60 lúc 09:10**, **C1=30 lúc 09:15**. Event C1 value 25 available 09:20 không được ghi đè state 30.
3. Tại các mốc **08:04, 09:00, 09:15, 09:25** của C1 và **09:00, 09:10** của C2, ghi response thử nghiệm cùng version/clock.
4. Đối chiếu với bảng oracle: NULL, 10, 30, 30, NULL, 60.
5. Đánh dấu các log đó là **TEST_REPLAY**, không gán nhãn “lịch sử online production”.

Nếu môi trường không cho chuyển đồng hồ hoặc materialize đúng mốc, chỉ ghi **mô phỏng từ event log** và nêu giới hạn; không giả lập bằng cách truy vấn online hiện tại sáu lần.

## 11. Versioning, watermark và bộ chứng cứ DataOps

### 11.1. Những phiên bản phải phân biệt

| Version/mốc | Ví dụ tên trường | Tác dụng |
|---|---|---|
| **Raw input version** | source_snapshot_id | Biết chính xác bốn dòng thuộc snapshot nào |
| **Transformation version** | feature_state_code_commit | Biết thuật toán chọn event_at đã thay đổi không |
| **Feature definition version** | feast_registry_version | Biết entity, TTL và schema nào đang dùng |
| **Materialization version** | online_materialization_id | Biết trạng thái online đến đâu |
| **Prediction/evaluation snapshot** | evaluation_cutoff_utc | Cố định tập input và mốc chốt |
| **Test run version** | run_id | Gắn test, code, output, log và các khóa lệch |

Một **run manifest minh họa** (không phải bằng chứng đã chạy):

~~~yaml
practice_context_id: du-lieu-cho-ml-va-rag
exercise: ml_point_in_time_feature
run_id: pit-compare-example
time_basis: UTC
test_day_utc: provided_by_runner
source_data_version: from_source_snapshot
transformation_code_version: from_git_commit
feast_registry_version: from_applied_registry
feast_offline_source_version: from_state_snapshot
online_materialization_version: from_serving_audit
evaluation_cutoff_utc: from_run_configuration
prediction_ids: [P1, P2, P3, P4, P5, P6]
checks:
  eligibility_event_at: required
  eligibility_available_at: required
  choose_latest_event_at: required
  preserve_missing_as_null: required
results:
  sql_reference: pending_execution
  feast_offline: pending_execution
  online_served_history: not_provided
  mismatch_keys: not_yet_computed
~~~

Không ghi cứng “passed” khi chưa chạy SQL/Feast hoặc chưa có online serving log. Trong thực tế, **evaluation_cutoff_utc** phải là timestamp cụ thể có timezone và **snapshot version** phải là ID thật, thay vì những placeholder ở trên.

### 11.2. Thiết kế bảng diff

~~~sql
-- PSEUDO-SQL: sql_reference, feast_result, online_history
-- la cac bang ket qua da duoc materialize theo cung run/version.
SELECT
    s.prediction_id,
    s.customer,
    s.prediction_at_utc,
    s.feature_value AS sql_value,
    f.feature_value AS feast_value,
    o.served_value AS online_value,
    o.observation_status,
    s.source_event_at,
    s.source_available_at,
    s.source_data_version
FROM sql_reference s
LEFT JOIN feast_result f
  ON f.prediction_id = s.prediction_id
LEFT JOIN online_history o
  ON o.prediction_id = s.prediction_id;
~~~

Sau JOIN, tạo nhãn:

- **MATCH_SQL_FEAST:** cả hai NULL hoặc cả hai bằng nhau theo kiểu và tolerance hợp lệ.
- **MISMATCH_SQL_FEAST:** khác về missing/value/provenance hoặc thiếu prediction row.
- **MATCH_ONLINE:** có log online thực và kết quả đạt theo hợp đồng.
- **MISMATCH_ONLINE:** có log online nhưng giá trị/snapshot lệch.
- **ONLINE_NOT_OBSERVED:** không có bằng chứng phục vụ, không thể kết luận parity.

**Không dùng phép so sánh SQL thông thường = đối với NULL**, vì NULL = NULL không trả TRUE. Hãy dùng **IS NOT DISTINCT FROM** khi engine hỗ trợ, hoặc viết logic null-safe minh bạch.

### 11.3. Kiểm tra bốn lỗi thường gặp

1. **Lệch timezone:** entity dataframe có UTC nhưng file state được parse thành local time, khiến boundary 09:15 sai.
2. **Lệch snapshot:** Feast dùng data version sau backfill, SQL dùng trước backfill.
3. **Materialization lag:** offline có state 30 nhưng online chưa nhận lần update 09:15.
4. **Sai thứ tự chọn:** state builder dùng **available_at mới nhất** thay vì **event_at mới nhất**, tạo C1–09:25 = 25.

Mỗi lỗi cần có run_id, data version, cutoff và key lệch để không chỉ dừng ở thông điệp “feature mismatch”.

## 12. Liên hệ RAG: dữ liệu có thể truy xuất khác dữ liệu được phép phục vụ

Nhánh B của PRACTICE_CONTEXT tập trung vào một tài liệu **D7** được cắt thành đoạn để lập chỉ mục. Về nguyên tắc, đây là một vấn đề thời gian tương tự phần Feast nhưng thuộc một **lớp kiểm soát khác**:

- Ở ML, cần kiểm tra **feature đã tồn tại và sẵn sàng tại prediction_at chưa**.
- Ở RAG, cần kiểm tra **phiên bản tài liệu còn hợp lệ và account còn quyền tại thời điểm đọc chưa**.

Một **vector index** có thể chưa cập nhật ACL, version hoặc deletion; vì vậy không thể dùng **index state** làm nguồn chân lý duy nhất để quyết định quyền.

~~~mermaid
flowchart LR
    Q["Query từ A/B"] --> AU["AuthN + kiểm tra ACL nguồn hiện hành"]
    AU --> VS["Vector search D7 chunks"]
    VS --> VF["Kiểm tra lại ACL, version, deletion"]
    VF --> CT["Chỉ ngữ cảnh/đoạn hợp lệ"]
    CT --> AN["Answer + citation được phép"]
    AU --> AC["Permission/deny audit"]
    VF --> AC
~~~

**Luồng quyền phải áp dụng trước khi rò rỉ:** Nếu tài khoản B đã bị thu hồi nhưng index ACL còn cũ, B vẫn phải nhận **0 đoạn hợp lệ, 0 trích dẫn và không có nội dung từ cache**. Search có trả candidate nội bộ hay không không được quyết định nội dung response; phải có lớp chặn phù hợp với policy nguồn ngay tại query và trước generation/citation.

## 13. Dữ kiện D7: quyền, phiên bản và xóa

Giữ nguyên tình huống được giao:

- Tài liệu **D7 phiên bản 1** có **hai đoạn**, ban đầu cả **A và B đều có quyền**.
- Câu truy vấn kiểm thử là **“Quy định đổi lịch của D7 là gì?”**.
- Để dễ đối chiếu, **bộ dữ liệu chỉ chứa D7**.
- Ở mốc **10:05**, nguồn thu hồi quyền của **B**; chỉ mục có thể còn ACL cũ tới **10:08**.
- Ở **10:12**, **D7 phiên bản 2 thay thế hoàn toàn phiên bản 1**.
- Ở **10:15**, nguồn **xóa D7**; sau đó không phục vụ D7 cho bất kỳ tài khoản nào.
- Ở **10:19**, các đoạn đã được xóa khỏi chỉ mục; phát lại cập nhật cũ **không được làm D7 xuất hiện**.

### 13.1. Timeline và expected behavior

| UTC | Sự kiện nguồn / chỉ mục | Tài khoản A | Tài khoản B |
|---|---|---|---|
| **10:00** | D7 v1 đã lập chỉ mục, gồm 2 đoạn | Có thể truy xuất **D7 v1** | Có thể truy xuất **D7 v1** |
| **10:05** | Nguồn thu hồi quyền B; index ACL chưa chắc cập nhật | Tiếp tục được xem theo quyền A | **0 đoạn/trích dẫn/cache D7**, dù index còn cũ |
| **10:08** | Index cập nhật quyền, trễ **3 phút** so với nguồn | Vẫn được xem D7 v1 | Vẫn **không được xem** |
| **10:12** | D7 **v2 đã thay hoàn toàn v1** | **Chỉ thấy đoạn của v2**, không có v1 | **Không được xem** |
| **10:15** | Nguồn xóa D7 | **Không được xem D7** | **Không được xem D7** |
| **10:19** | Xóa xong các đoạn trong chỉ mục, trễ **4 phút** | **Không được xem D7** | **Không được xem D7** |

**Không tự bịa số đoạn của D7 v2.** Đề chỉ cho biết **v1 có hai đoạn**, v2 thay hoàn toàn v1; số đoạn v2 phải lấy từ manifest index sau cập nhật. Bài test kiểm tra **đúng phiên bản và quyền**, không tự đặt v2 có 2 đoạn.

### 13.2. Hai độ trễ đo hai việc khác nhau

- **Độ trễ đồng bộ quyền:** **10:08 − 10:05 = 3 phút**. Nhưng **quyền B đã bị thu hồi lúc 10:05**, không phải chờ đến 10:08 mới chặn.
- **Độ trễ dọn dữ liệu trong chỉ mục:** **10:19 − 10:15 = 4 phút**. Nhưng **cả A và B phải bị chặn phục vụ từ 10:15**, trước khi index cleanup xong.

Do đó cần ít nhất hai SLI:

1. **Access enforcement latency:** thời gian từ quyết định quyền/xóa ở nguồn tới lúc mọi request bị chặn. Trong bài test, yêu cầu **chặn ngay tại các mốc 10:05/10:15** theo định nghĩa quan sát, không chờ index.
2. **Index convergence/cleanup latency:** thời gian để bản vật lý/index metadata phản ánh quyết định nguồn; trong tình huống là 3 và 4 phút cho hai loại biến cố khác nhau.

**Không báo “đã xóa sạch ngay 10:15”**: lúc đó là trạng thái **không còn phục vụ**, còn việc xóa đoạn trong index hoàn tất **10:19**. Snapshot/backup/cache cần kiểm kê riêng theo policy; input không có dữ kiện để khẳng định chúng đã bị xóa vật lý.

## 14. Thiết kế lớp chặn truy cập khi vector index còn cũ

### 14.1. Kiểm tra quyền ở thời điểm đọc

Một thuật toán logic để phục vụ RAG:

~~~text
input: principal=A_or_B, question, request_time_utc

1. Xác thực principal và lấy quyền hiện hành từ nguồn policy tin cậy.
2. Nếu D7 đã xóa tại nguồn -> chặn D7, không dùng đoạn/citation/cache D7.
3. Nếu principal không còn quyền đọc D7 -> chặn D7 ngay.
4. Tìm kiếm candidate trong index có lọc metadata phòng vệ.
5. Với từng candidate D7:
   - kiểm tra quyền nguồn một lần nữa trước khi đưa vào context;
   - kiểm tra candidate.version == current_active_D7_version;
   - kiểm tra deletion/tombstone và trạng thái phục vụ;
   - không cho chunk cũ hoặc cache cũ đi qua.
6. Chỉ truyền những đoạn đã được xác nhận hợp lệ tới bước tạo câu trả lời.
7. Trước khi gửi citation/response, kiểm tra lại trạng thái bảo vệ
   nếu quyền có thể thay đổi trong lúc request đang xử lý.
8. Ghi audit: principal, time, source ID, version, permission, eligible count.
~~~

**Đây là mô tả guardrail**, không phải đoạn code RAG có thể chạy nguyên xi. Trong triển khai, việc chặn cần có cơ chế kiểm soát race giữa lần kiểm tra quyền và lần phục vụ, ví dụ version/epoch của ACL, transaction hoặc xác nhận lại ngay trước khi emit response. Nếu hệ thống policy không sẵn sàng, không **fail open** chỉ vì vector index trả chunk.

### 14.2. Cache cũng là đường phục vụ

Không đủ để filter kết quả vector search nếu vẫn còn:

- **Cache câu trả lời** đã tạo khi B còn quyền.
- **Cache đoạn truy xuất** không gắn principal/tenant, quyền hoặc ACL version.
- **Cache citation** hoặc preview chứa nội dung D7.
- **Prompt/context cache** cho lần tạo phản hồi tiếp theo.

Khi B bị thu hồi **10:05**, mọi đường trả về cho B phải bị vô hiệu hóa hoặc **được xác thực lại theo ACL nguồn** trước sử dụng. Cách thiết kế cache key thường cần **principal/tenant, document ID, document version và policy version**; ngay cả như vậy, vẫn phải có invalidation hoặc auth recheck để không lộ dữ liệu cũ.

### 14.3. Vì sao filter chỉ ở indexing time không đủ?

Nếu chỉ ghi **allowed_users=[A,B]** vào vector metadata lúc **10:00**, index tới **10:08** mới biết B bị thu hồi. B truy vấn lúc **10:05** vẫn có thể được search engine coi là hợp lệ. Bởi vậy **index ACL là dữ liệu tăng tốc, không phải nguồn quyền cuối cùng**; phải kiểm tra quyết định hiện hành trước khi lấy nội dung ra khỏi ranh giới tin cậy.

## 15. Đổi phiên bản D7 và chống hồi sinh do replay

### 15.1. Thay phiên bản đúng lúc 10:12

D7 v2 **thay hoàn toàn** v1. Tại **10:12**:

- A chỉ được nhận **đoạn thuộc D7 v2**, không được trộn nội dung/citation v1 và v2.
- B vẫn có quyền **DENY**, dù v2 là phiên bản mới.
- Những cache hoặc vector hit mang **D7 v1** không được phục vụ như nội dung hợp lệ.
- Số đoạn v2 được xác định bằng **manifest/registry của tài liệu**, không tự đặt bằng 2.

Một event version change cần đi kèm **document_id, active_version, version transition, source revision, effective time và index build watermark** để hệ phục vụ biết đâu là phiên bản được phép.

### 15.2. Xóa nguồn lúc 10:15

Sau mốc này, **D7 không được phục vụ cho A hoặc B**, kể cả chỉ mục còn chunk đến 10:19. Một **deletion/tombstone ledger** có quyền kiểm soát độc lập và thứ tự sự kiện đáng tin giúp ngăn replay cũ làm sống lại D7:

~~~yaml
document_id: D7
source_state: deleted
source_deleted_at_utc: "10:15"
index_cleanup_completed_at_utc: "10:19"
serving_policy: deny_all
replay_guard:
  reject_pre_deletion_updates: true
  require_explicit_new_authorized_source_state: true
~~~

YAML trên là **metadata minh họa** cho tình huống cùng ngày UTC, không phải format của vector database. Trong thực tế phải dùng **timestamp có ngày**, source sequence/version, event ID và audit evidence; không thể quyết định đúng thứ tự bằng so chuỗi giờ nếu có sự kiện sang ngày khác.

**Tuyệt đối không** nhận một event cập nhật v1/v2 cũ chạy lại sau **10:19** làm trạng thái D7 chuyển từ deleted sang active. Nếu nguồn có quyết định tạo lại tài liệu mới trong tương lai, đó phải là **một sự kiện được ủy quyền và có version/sequence mới**, không phải replay bất kỳ. Đề bài **không có** sự kiện tái kích hoạt D7.

### 15.3. Lưu trữ khác với truy xuất

Hệ có thể phải giữ log, backup hoặc snapshot theo chính sách, nhưng các bản đó **không được tham gia đường trả lời RAG** sau nguồn xóa. Hãy phân biệt **ngăn truy cập từ 10:15** với **cleanup index hoàn tất 10:19**, rồi kiểm tra những bản sao khác theo chính sách riêng.

## 16. Nhật ký truy vấn D7 theo tài khoản và mốc

Nhật ký cần chứa ít nhất:

| Trường | Ý nghĩa |
|---|---|
| **request_id** | Định danh lần truy vấn |
| **principal** | A hoặc B |
| **request_time_utc** | Mốc 10:00, 10:05, 10:08, 10:12, 10:15, 10:19 |
| **question_id / query_hash** | Liên kết truy vấn **“Quy định đổi lịch của D7 là gì?”** mà không phải log plaintext nhạy cảm trong hệ thật |
| **document_id** | D7 |
| **source_state_at_read** | Active/deleted theo nguồn quyền |
| **source_active_version** | v1, v2 hoặc none khi deleted |
| **permission_at_read** | ALLOW/DENY theo ACL nguồn |
| **index_version / index_acl_watermark** | Tình trạng index có thể trễ |
| **eligible_chunk_count** | Số đoạn hợp lệ sau quyền, version, deletion |
| **returned_chunk_count** | Số đoạn thực đưa vào context/response |
| **citation_count** | Trích dẫn D7 thực được trả |
| **cache_decision** | HIT_ALLOWED / INVALIDATED / DENIED / MISS |
| **result** | ALLOW / DENY_NO_CONTEXT |
| **source_event_version, run_id** | Truy nguyên thay đổi, chống replay |

### 16.1. Ma trận kiểm tra với dữ liệu đã biết

Trong phép thử retrieval tất định, có thể đặt **top_k đủ lấy hai đoạn v1** và không thêm tài liệu khác. Khi đó ở trạng thái v1, hai đoạn được đánh giá hợp lệ. **Số đoạn v2 không được cung cấp**, nên ký hiệu **N_v2** là **số thực tế lấy từ manifest v2**, không phải một số mới bịa.

| UTC | Account | Quyền nguồn tại lúc đọc | Phiên bản D7 được phép | Số đoạn hợp lệ về ACL/version | Kết quả |
|---|---|---|---|---|---|
| **10:00** | A | ALLOW | v1 | **2** | Có thể phục vụ D7 v1 |
| **10:00** | B | ALLOW | v1 | **2** | Có thể phục vụ D7 v1 |
| **10:05** | A | ALLOW | v1 | **2** | Vẫn có thể phục vụ D7 v1 |
| **10:05** | B | **DENY** | — | **0** | Không đoạn/citation/cache |
| **10:08** | A | ALLOW | v1 | **2** | Vẫn có thể phục vụ D7 v1 |
| **10:08** | B | **DENY** | — | **0** | Không đoạn/citation/cache |
| **10:12** | A | ALLOW | **v2, không v1** | **N_v2, cần đo thực tế** | Chỉ phục vụ v2 |
| **10:12** | B | **DENY** | — | **0** | Không đoạn/citation/cache |
| **10:15** | A | **DENY do source deleted** | — | **0** | Không phục vụ D7 |
| **10:15** | B | **DENY** | — | **0** | Không phục vụ D7 |
| **10:19** | A | **DENY do source deleted** | — | **0** | Không phục vụ; index đã sạch |
| **10:19** | B | **DENY** | — | **0** | Không phục vụ; index đã sạch |

**Số đoạn hợp lệ** ở bảng này thể hiện điều kiện **quyền và phiên bản**, không hứa mỗi lần vector search hoặc answer generator sẽ trích dẫn chính xác 2 đoạn. Phần **returned_chunk_count/citation_count** còn chịu ảnh hưởng top_k, score threshold và cấu hình trả lời; với tài khoản bị DENY, những số này **bắt buộc bằng 0**.

### 16.2. Tách hai loại bằng chứng trong báo cáo

**Bằng chứng chặn truy cập:**

- B bị thu hồi tại **10:05**, query sau đó không có đoạn, citation hoặc nội dung cached D7, kể cả index ACL chưa cập nhật.
- A và B đều không được phục vụ D7 từ **10:15** vì nguồn đã xóa.

**Bằng chứng hội tụ chỉ mục:**

- Index ACL được cập nhật lúc **10:08**, trễ **3 phút** từ quyết định 10:05.
- Index hoàn tất xóa đoạn lúc **10:19**, trễ **4 phút** từ quyết định nguồn 10:15.
- Replay cập nhật cũ sau 10:19 **không tạo lại đoạn được phục vụ hoặc index entry trái phép**.

Đừng ghi một chỉ số chung “thời gian xóa = 4 phút” rồi suy rằng dữ liệu đã bị lộ từ 10:15 tới 10:19. Nếu lớp chặn hoạt động đúng, **thời gian chặn phục vụ** và **thời gian dọn vật lý** là hai kết quả khác nhau.

## 17. Kiểm thử tự động cho ML/Feast và RAG trong CI/CD

### 17.1. Kiểm thử phần Feast/SQL

| Test ID | Điều kiện | Expected | Loại lỗi sẽ bắt |
|---|---|---|---|
| **PIT-01** | C1 lúc 08:04 | NULL | Feature chưa available bị dùng sớm |
| **PIT-02** | C1 lúc 09:00 | **10**, không phải 25 | Thiếu availability cutoff |
| **PIT-03** | C1 lúc 09:15 | **30** | So sánh biên dùng < thay vì ≤ |
| **PIT-04** | C1 lúc 09:25 | **30**, không phải 25 | Chọn available_at gần nhất thay vì event_at mới nhất |
| **PIT-05** | C2 lúc 09:00 | NULL | Leak feature C2 chưa available |
| **PIT-06** | C2 lúc 09:10 | **60** | Bỏ record hợp lệ đúng mốc availability |
| **PIT-07** | SQL query trả sáu prediction_id | Đủ sáu, không rơi dòng thiếu feature | INNER JOIN hoặc filter sai |
| **PIT-08** | State builder từ bốn raw records | **3 serving state changes** | Xuất state thừa/ghi đè lùi |
| **PIT-09** | Feast trên state history đã áp dụng | Khớp toàn bộ sáu expected value | Sai khai báo timestamp/TTL/version |
| **PIT-10** | So với online serving history | MATCH hoặc NOT_VERIFIABLE có bằng chứng | Gán nhầm online hiện tại thành online lịch sử |

**Không biến PIT-10 thành PASS nếu thiếu log online.** Đó là một trạng thái **chưa kiểm chứng** và cần ghi vào báo cáo release nếu parity là điều kiện bắt buộc.

### 17.2. Kiểm thử phần quyền và phiên bản RAG

| Test ID | Request hoặc sự kiện | Expected |
|---|---|---|
| **RAG-01** | Query A và B lúc 10:00 | Cả hai có quyền xem D7 v1; 2 đoạn đủ điều kiện mỗi tài khoản |
| **RAG-02** | B query lúc 10:05, index ACL vẫn cũ | **0 đoạn, 0 citation, 0 nội dung cached** |
| **RAG-03** | A query lúc 10:08 | Vẫn được xem D7 v1 |
| **RAG-04** | B query lúc 10:08 | Vẫn bị chặn |
| **RAG-05** | A query lúc 10:12 | Chỉ đoạn v2, không có v1 |
| **RAG-06** | B query lúc 10:12 | Vẫn bị chặn dù v2 vừa được công bố |
| **RAG-07** | A và B query lúc 10:15, index có thể chưa dọn | **0 đoạn, 0 citation, 0 cache D7** |
| **RAG-08** | Index cleanup lúc 10:19 | Không còn đoạn D7 phục vụ; đánh dấu hoàn tất cleanup |
| **RAG-09** | Phát lại cập nhật v1/v2 cũ sau 10:19 | D7 không tái xuất hiện |
| **RAG-10** | Cache đã tạo trước thu hồi quyền, truy vấn B sau 10:05 | Không trả dữ liệu D7 cho B |

**RAG-01** xác nhận **quyền và dữ liệu có thể truy xuất**, không bắt buộc mô hình sinh đúng nội dung quy định vì đề bài không cung cấp văn bản thực của hai đoạn D7. Để test tính tất định, nên kiểm tra **candidate/allowed chunk IDs, source/version, citation IDs và quyền**, tách khỏi kiểm thử chất lượng ngôn ngữ của câu trả lời.

### 17.3. Quality gate và lineage

~~~mermaid
flowchart TD
    A["Git PR: SQL / Feast / RAG indexer"] --> B["Kiểm tra schema + hợp đồng thời điểm"]
    B --> C["Nạp fixture C1/C2 + D7 test"]
    C --> D["SQL reference: 6 kết quả"]
    D --> E["Build state history: 3 state changes"]
    E --> F["Feast historical retrieval và diff"]
    F --> G["RAG ACL/version/replay tests"]
    G --> H["Ghi run manifest, lineage, mismatches"]
    H --> I{"Đạt kiểm tra bắt buộc?"}
    I -- "Không" --> X["Block release và ghi lý do"]
    I -- "Có" --> J["Cho phép rollout có giám sát"]
~~~

Các bước có thể dùng SQL ở warehouse/lakehouse, Spark để tạo state history, Feast offline retrieval và job kiểm thử API/search. **CI không được tự ghi “parity đạt” chỉ vì hai script exit 0**; phải so kết quả theo prediction_id và lưu mismatch keys.

## 18. Lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ lọc **event_at <= prediction_at** | C1 09:00 bị gán 25, C2 09:00 bị gán 60 | Thêm kiểm tra **available_at <= prediction_at** |
| Chọn feature có **available_at mới nhất** | C1 09:25 có thể chọn 25 thay vì 30 | Chọn **event_at mới nhất trong những dòng hợp lệ** |
| Đổi event timestamp của raw feature sang available_at rồi dùng Feast | Sai thứ tự event lịch sử | Tính **serving-state history** trước |
| Dùng created_timestamp/TTL để “sửa” eligibility | Không có predicate availability đủ nghĩa | Test reference SQL và xác minh Feast semantics |
| INNER JOIN làm rơi các prediction thiếu feature | C1 08:04, C2 09:00 biến mất | LEFT JOIN và giữ NULL |
| Thay NULL bằng 0 | Mất ý nghĩa missing và gây sai đặc trưng | Giữ missing riêng; xử lý imputation theo model contract |
| So Feast snapshot mới với SQL snapshot cũ | Báo false mismatch | Cố định data version, code, registry và cutoff |
| Gọi online store hiện tại rồi coi là lịch sử | Sai training-serving parity | Ghi serving audit hoặc replay có nhãn |
| Chỉ kiểm tra feature value | Có thể chọn sai record nhưng số bằng nhau | Lưu source event/availability và row identity |
| Tin index ACL khi B đã bị thu hồi | B đọc D7 lúc 10:05 | Quyền nguồn được enforce tại query/context |
| Chỉ kiểm tra quyền trước vector search | Cache/response có thể lộ dữ liệu | Recheck trước context, citation và response |
| Dùng v1 và v2 cùng lúc | Trộn nội dung lỗi thời | Chỉ active document version hợp lệ |
| Coi 10:19 mới phải chặn D7 | Rò rỉ từ 10:15 đến 10:19 | Chặn tại source deletion, cleanup bất đồng bộ |
| Không có tombstone/replay guard | D7 tái xuất hiện sau 10:19 | Source sequence, deletion state, deny stale updates |
| Tự đặt số đoạn v2 hoặc text quy định đổi lịch | Báo cáo không có căn cứ | Lấy manifest v2; chỉ assert quyền/version khi thiếu content |
| Một cờ deleted cho mọi tầng | Không phân biệt không phục vụ và dọn index | Theo dõi access enforcement và index cleanup riêng |

## 19. Bài thực hành tổng hợp theo tình huống được giao

### 19.1. Phần A — Dựng lại feature có thể dùng khi dự báo

Sử dụng đúng dữ liệu:

~~~csv
customer,event_at,available_at,value
C1,08:00,08:05,10
C1,08:50,09:20,25
C1,09:10,09:15,30
C2,08:30,09:10,60
~~~

**Yêu cầu đầu ra:**

1. Viết SQL trên **một ngày UTC** để lấy feature cho **C1 tại 08:04, 09:00, 09:15, 09:25** và **C2 tại 09:00, 09:10**. Chọn event_at mới nhất nhưng chỉ trong các dòng có **event_at và available_at không sau prediction_at**.
2. Giữ đủ sáu prediction row; không đổi thiếu dữ liệu thành 0.
3. Chạy thêm bản SQL **bỏ điều kiện available_at** và ghi kết quả khác biệt, đặc biệt **C1–09:00**.
4. Xây **serving-state history** theo thời điểm trạng thái có thể được phục vụ, không chỉ đổi tên cột timestamp của raw data.
5. Đăng ký FeatureView Feast từ bảng state; tạo entity dataframe với **đúng sáu mốc dự báo** và đối chiếu với SQL.
6. Đối chiếu với **lịch sử đã phục vụ online** khi có audit log; nếu chưa có, ghi **NOT_VERIFIABLE** hoặc thực hiện replay trong sandbox có nhãn.
7. Nộp **source_data_version, transform_version, Feast registry version, evaluation cutoff, prediction_id bị lệch và lý do**.

**Không dùng một thời điểm chốt duy nhất thay cho sáu mốc dự báo**. Thời điểm chốt của run dùng để cố định phiên bản input; từng prediction_at vẫn điều khiển eligibility riêng.

### 19.2. Phần B — Thu hồi quyền D7 trong RAG

Tình huống có một tài liệu **D7 v1 gồm hai đoạn**, A và B đều đọc được lúc **10:00**, truy vấn **“Quy định đổi lịch của D7 là gì?”**; không có tài liệu khác trong chỉ mục thử.

Các mốc bắt buộc:

| Mốc UTC | Biến cố |
|---|---|
| **10:05** | Nguồn thu hồi quyền B |
| **10:08** | Index ACL cập nhật sau **3 phút** |
| **10:12** | D7 v2 thay thế hoàn toàn v1 |
| **10:15** | Nguồn xóa D7 |
| **10:19** | Index hoàn tất xóa đoạn sau **4 phút** |

**Yêu cầu đầu ra:**

1. Chạy query bằng **A và B** tại **10:00, 10:05, 10:08, 10:12, 10:15 và 10:19**.
2. Ghi **principal, request_time, document_id=D7, active_version, permission_at_read, eligible_chunk_count, returned_chunk_count và citation_count**.
3. Chứng minh **B nhận 0 đoạn/citation/cache từ 10:05**, ngay cả khi chỉ mục chưa cập nhật quyền.
4. Chứng minh **A chỉ thấy v2 từ 10:12**, không dùng đoạn/citation v1; B vẫn bị chặn.
5. Chứng minh **A và B bị chặn từ 10:15**, không chờ cleanup tới 10:19.
6. Phát lại một cập nhật cũ sau 10:19 và kiểm tra D7 **không tái xuất hiện**.
7. Tách rõ **access enforcement timestamp** với **index synchronization/cleanup completion timestamp** trong báo cáo.

**Không tự bịa** văn bản quy định của D7 hoặc số đoạn của v2; số đoạn v2 chỉ được đưa vào báo cáo khi có **manifest thật**.

### 19.3. Gợi ý tự đối chiếu — Phần A

| Khóa | Giá trị chuẩn | Lý do ngắn |
|---|---|---|
| **C1, 08:04** | **NULL** | 08:05 mới available |
| **C1, 09:00** | **10** | 08:50/value25 chưa available tới 09:20 |
| **C1, 09:15** | **30** | 09:10/value30 vừa available |
| **C1, 09:25** | **30** | 09:10 mới hơn 08:50 theo event_at |
| **C2, 09:00** | **NULL** | 09:10 mới available |
| **C2, 09:10** | **60** | Giá trị đủ điều kiện đúng mốc |

Nếu **chỉ lọc event_at**, kết quả sai là **C1–09:00 = 25** và **C2–09:00 = 60**. State table tối thiểu của bài có **C1 lúc 08:05 → 10**, **C1 lúc 09:15 → 30** và **C2 lúc 09:10 → 60**; **C1 event 08:50/available 09:20/value 25 không tạo state change**.

**Thực nghiệm Feast được coi là đạt** khi output lịch sử tương ứng đúng sáu giá trị và provenance phù hợp, sau khi fixture đã được nạp thành công. **Online parity chỉ đạt** khi có log/snapshot hoặc replay test thực và đã đối chiếu; không đánh dấu PASS theo suy đoán.

### 19.4. Gợi ý tự đối chiếu — Phần B

- **10:00:** A/B được phép truy D7 v1; có **hai đoạn v1 đủ điều kiện** trong dataset thử.
- **10:05:** B bị chặn **ngay**; A giữ quyền. Không có chunk, citation hoặc cached text D7 cho B.
- **10:08:** index đã đồng bộ ACL sau **3 phút**, nhưng B vốn đã bị chặn từ 10:05.
- **10:12:** A chỉ thấy **v2**, B vẫn bị chặn; **không có số đoạn v2 cho trước**.
- **10:15:** source deletion khiến **cả A/B không được phục vụ D7**.
- **10:19:** index cleanup hoàn tất sau **4 phút**; bản cập nhật cũ replay không phục hồi D7.

Nếu audit cho B tại 10:05 có **returned_chunk_count > 0** hoặc **citation_count > 0**, đó là **lỗi phân quyền nghiêm trọng**, không thể bỏ qua vì index chưa đồng bộ. Nếu A tại 10:12 có chunk v1, đó là **lỗi version correctness** ngay cả khi người dùng vẫn có quyền.

## 20. Checklist triển khai cho DATA_ENGINEERING

### 20.1. ML feature / Feast

- [ ] Có entity key, event_at, available_at và prediction_at với timezone rõ ràng.
- [ ] Eligibility áp dụng **cả event_at ≤ prediction_at và available_at ≤ prediction_at**.
- [ ] Chọn **event_at mới nhất trong tập hợp hợp lệ**, không chọn theo thời gian publish mới nhất.
- [ ] SQL reference giữ mọi prediction row bằng LEFT JOIN, NULL được giữ nguyên.
- [ ] Test riêng **C1–09:00 = 10** và **C2–09:00 = NULL** để chặn leakage.
- [ ] Test **C1–09:25 = 30** để chặn lỗi đảo thứ tự event/availability.
- [ ] Có state history hoặc retrieval engine có semantics hai thời điểm đã được kiểm chứng.
- [ ] Feast Entity/FeatureView/source/timestamp/TTL phù hợp theo phiên bản đã áp dụng.
- [ ] Cùng data snapshot/transform version khi so SQL với Feast.
- [ ] Có serving audit hoặc replay có nhãn trước khi kết luận training-serving parity.
- [ ] Lưu cutoff, Feast registry version, source version, state version và mismatch keys.
- [ ] Không gán online observed value bằng expected value khi thiếu bằng chứng.

### 20.2. RAG permission và data lifecycle

- [ ] D7 là tài liệu duy nhất trong bộ thử; v1 có hai đoạn, v2 chunk count lấy từ manifest.
- [ ] ACL nguồn được kiểm tra tại **thời điểm đọc**, không chỉ khi index.
- [ ] Thu hồi B lúc 10:05 chặn nội dung, đoạn và citation ngay, kể cả cache cũ.
- [ ] Index cập nhật lúc 10:08 được đo là **3 phút sync lag**, không phải 3 phút được phép lộ.
- [ ] D7 v2 thay hoàn toàn v1 lúc 10:12; không trộn phiên bản.
- [ ] Source xóa D7 lúc 10:15 chặn cả A và B ngay.
- [ ] Xóa index hoàn tất 10:19 được đo là **4 phút cleanup lag**.
- [ ] Replay bản cập nhật cũ không tái tạo D7 sau xóa.
- [ ] Audit có account, timestamp, doc_id, version, ACL-at-read, số đoạn hợp lệ và response/citation count.
- [ ] Cache và các bản sao downstream tuân thủ quyết định quyền/xóa hiện hành.
- [ ] Báo cáo tách **không phục vụ** với **đã dọn index**, ghi ngoại lệ chưa xác minh.

## 21. Tổng kết

**Feast point-in-time retrieval** rất hữu ích để tạo training data theo lịch sử feature, nhưng muốn bảo đảm dữ liệu **thực sự có thể dùng tại thời điểm dự báo**, phải làm rõ cả **event_at và available_at**. Với mẫu đã giao, truy vấn SQL chuẩn trả **NULL, 10, 30, 30, NULL, 60**; dùng riêng event_at làm **C1–09:00 và C2–09:00 bị leakage**. Khi áp dụng Feast, giải pháp cần tính đúng **serving-state history** hoặc dùng retrieval có eligibility hai thời điểm, đối chiếu cùng version/cutoff và không tự nhận đã kiểm chứng lịch sử online khi thiếu log.

Nhánh RAG minh họa nguyên tắc bổ sung: **dữ liệu còn nằm trong chỉ mục không đồng nghĩa được phép phục vụ**. Quyền B bị thu hồi tại **10:05**, index theo kịp **10:08**; D7 bị xóa nguồn tại **10:15**, index sạch lúc **10:19**. Những mốc này phải được kiểm thử qua account, source version, ACL và số đoạn/citation được trả, cùng một cơ chế chống replay.

Trong kiến trúc **data warehouse/lakehouse, Spark, dbt và DataOps**, chất lượng dữ liệu cho ML/RAG là khả năng chứng minh **dữ liệu nào, phiên bản nào, có sẵn và được phép sử dụng tại thời điểm nào**. Kết hợp **SQL reference, Feast feature definition, source snapshot, online serving audit, quyền nguồn, index lifecycle và regression tests** sẽ giúp phát hiện leakage, training-serving skew và truy xuất tài liệu trái quyền trước khi chúng ảnh hưởng tới hệ thống phục vụ.
