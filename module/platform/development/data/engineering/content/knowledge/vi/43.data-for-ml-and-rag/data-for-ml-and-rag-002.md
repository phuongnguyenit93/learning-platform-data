# Ghép đặc trưng theo thời điểm dự báo và phát hiện rò rỉ khi dùng bản cập nhật đến sau

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **point-in-time correct join**: mỗi mẫu huấn luyện chỉ được sử dụng đặc trưng mà hệ thống **đã có thể biết tại thời điểm dự báo**, không dùng giá trị được ghi nhận hoặc sửa về sau.
2. Phân biệt **event time**, **effective/valid time**, **ingestion time**, **feature publication/availability time**, **prediction time** và **label observation time**.
3. Chỉ ra các dạng rò rỉ (*data leakage*) do cập nhật muộn, backfill, snapshot hiện tại, sửa giá trị trong quá khứ, aggregate tính lại và sự lệch nhau giữa dữ liệu huấn luyện–suy luận.
4. Thiết kế bảng lịch sử đặc trưng có phiên bản, ghi nhận cả **điều gì đúng về mặt nghiệp vụ** và **hệ thống biết điều đó từ khi nào**.
5. Viết phép ghép theo thời điểm bằng SQL/Spark, đặt giới hạn tuổi đặc trưng và xử lý khi không tồn tại bản ghi hợp lệ.
6. Xây dựng kiểm thử chống rò rỉ, đánh giá ảnh hưởng đến feature coverage, offline/online parity, chất lượng và lineage trong DataOps.
7. Áp dụng tư duy “chỉ dùng thông tin đã biết” cho dữ liệu cung cấp cho ML và các tài liệu được truy xuất trong RAG.

Trong module **DATA_ENGINEERING**, một pipeline batch/stream trên lakehouse có thể sử dụng Spark, dbt, catalog, lineage và các công cụ DataOps để tạo đặc trưng cho machine learning. Khó khăn không nằm ở việc **join đúng khóa**: cần join **đúng phiên bản đã tồn tại trước thời điểm mô hình đưa ra quyết định**. Nếu dùng một bảng đã được cập nhật, sửa hoặc backfill sau đó để tái tạo dữ liệu quá khứ, tập huấn luyện có thể chứa thông tin mà phiên bản chạy thật chưa bao giờ nhìn thấy. Kết quả là chỉ số đánh giá offline đẹp bất thường nhưng mô hình suy luận thực tế kém hơn.

> **Quy tắc cốt lõi:** Với một mẫu có thời điểm dự báo \(t_p\), chỉ dùng phiên bản đặc trưng có **thời điểm hiệu lực phù hợp** và **thời điểm khả dụng không muộn hơn \(t_p\)**. Các thời điểm, ngữ nghĩa và điều kiện bổ sung phải được định nghĩa trong data contract; không thể tự cho rằng timestamp nào cũng có cùng ý nghĩa.

## 1. Bài toán: rủi ro đặt thuê tại lúc người dùng gửi yêu cầu

Giả sử một ứng dụng đặt thuê muốn dự đoán **nguy cơ yêu cầu đặt thuê bị hủy hoặc có vấn đề** ngay tại lúc người dùng tạo yêu cầu. Mỗi dòng dự báo có:

| Trường | Ý nghĩa |
| --- | --- |
| prediction_id | Khóa duy nhất của lần cần dự báo |
| customer_id | Chủ thể dùng để tìm đặc trưng |
| prediction_at | Thời điểm mô hình cần đưa ra quyết định, theo UTC |
| model_version | Phiên bản mô hình được gọi |
| outcome_label | Nhãn chỉ xác định sau một cửa sổ quan sát tiếp theo |

Một đặc trưng hữu ích có thể là **số lần đặt thuê của khách trong bảy ngày gần nhất**. Đội dữ liệu tính đặc trưng bằng Spark từ sự kiện đặt thuê rồi đẩy vào feature store hoặc bảng Silver/Gold để phục vụ ML.

Tại 10:00, hệ thống dự báo cho khách U-A. Đến 10:10, một bản ghi đặt thuê xảy ra trước đó mới đến do nguồn bị trễ. Đến 10:30, pipeline sửa lại số lần đặt thuê tính cho 09:50. Nếu xây bộ dữ liệu huấn luyện vào ngày hôm sau bằng **giá trị hiện tại** của khách, mô hình đang được “cho biết” điều không có ở lúc 10:00.

Đây là **rò rỉ do tính khả dụng theo thời gian (availability leakage)**, ngay cả khi bản ghi nguồn có event timestamp nhỏ hơn thời điểm dự báo.

### 1.1. Vì sao join theo khóa đơn thuần sai?

~~~sql
-- SAI cho historical training nếu bảng chỉ giữ giá trị mới nhất.
SELECT
    p.prediction_id,
    p.customer_id,
    p.prediction_at,
    f.bookings_7d
FROM training.predictions AS p
LEFT JOIN features.customer_current AS f
  ON p.customer_id = f.customer_id;
~~~

Nếu bảng **customer_current** chỉ có một dòng mới nhất cho mỗi khách, **mọi thời điểm dự báo trong lịch sử** có thể nhận cùng một giá trị vừa cập nhật hôm nay. Join trả đúng customer_id và không gây lỗi SQL, nhưng gây **look-ahead bias**.

### 1.2. Vì sao chỉ lọc event_time vẫn chưa đủ?

~~~sql
-- VẪN CÓ THỂ SAI: chọn dữ liệu xảy ra trước prediction_at
-- nhưng đã được thu nhận hoặc cập nhật SAU prediction_at.
SELECT ...
FROM training.predictions AS p
JOIN features.customer_history AS f
  ON p.customer_id = f.customer_id
 AND f.feature_event_at <= p.prediction_at;
~~~

Một cập nhật có `feature_event_at = 09:50` nhưng `available_at = 10:10` **không thể có mặt** trong dự báo tại 10:00. Event time mô tả lúc sự kiện xảy ra; nó không trả lời lúc pipeline hoặc online feature store đã phục vụ được giá trị.

## 2. Sáu đồng hồ cần phân biệt

| Mốc thời gian | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Event time** | Sự kiện gốc xảy ra khi nào? | Khách đặt thuê lúc 09:50 |
| **Effective/valid time** | Giá trị có hiệu lực nghiệp vụ trong khoảng nào? | Trạng thái tài khoản được ghi có hiệu lực từ 09:00 |
| **Ingestion time** | Pipeline bắt đầu nhận dữ liệu khi nào? | CDC tới Bronze lúc 10:06 |
| **Computation/publication time** | Feature pipeline tính xong, commit và **phục vụ được** phiên bản này khi nào? | Giá trị 7-day count sẵn sàng lúc 10:10 |
| **Prediction time** | Mô hình phải dự báo ở mốc nào? | API chấm điểm lúc 10:00 |
| **Label time** | Kết quả mục tiêu xuất hiện hoặc đủ thời gian quan sát khi nào? | Sau 30 ngày xác nhận nhãn hủy/không hủy |

Các mốc đều cần chuẩn hóa về **timestamp UTC**, có định nghĩa clock source, timezone, độ chính xác và tính đến sự sai lệch đồng hồ (clock skew). Một ngày theo Asia/Ho_Chi_Minh vẫn có thể được lưu bằng UTC nhưng quy tắc phân vùng/cohort phải được định nghĩa riêng.

### 2.1. Availability không đơn giản là ingestion time

Một sự kiện có thể được nạp vào Bronze lúc 10:02, nhưng job Spark tạo `bookings_7d` hoàn tất lúc 10:15 và online feature store nhận bản mới lúc 10:17. Đối với mô hình online, đặc trưng mới **chỉ có thể được dùng từ 10:17** theo hợp đồng phục vụ, dù raw event đã nằm trong hệ thống trước đó.

Nên định nghĩa:

> `available_at` = thời điểm mà **giá trị đặc trưng ở phiên bản cụ thể** đã được công bố và có thể được sử dụng qua đường phục vụ tương ứng.

Với một số pipeline, cần hai cột riêng: `offline_published_at` và `online_available_at`. Nếu huấn luyện nhằm mô phỏng **online inference**, phải sử dụng mốc khả dụng của **đường online** hoặc một quy tắc bảo thủ có bằng chứng, không thay bằng mốc ghi vào kho offline.

Một cách tính lý thuyết cho feature phụ thuộc nhiều đầu vào:

\[
t_{\mathrm{available}} \ge
\max\bigl(t_{\mathrm{inputs\ available}},t_{\mathrm{feature\ committed}},
t_{\mathrm{serving\ published}}\bigr).
\]

Ký hiệu này diễn giải **nguyên tắc nhân quả**, không phải công thức bắt buộc để cộng các timestamp. Trong production cần dựa vào commit/acknowledgment và quan sát thực tế, không suy mốc khả dụng từ lịch chạy dự kiến.

### 2.2. Sơ đồ một cập nhật đến trễ

~~~mermaid
sequenceDiagram
    participant APP as Ứng dụng nguồn
    participant PRED as Dịch vụ dự báo
    participant CDC as CDC/Bronze
    participant FEAT as Feature pipeline/store
    APP->>APP: 09:50 - Sự kiện đặt thuê
    Note over APP,FEAT: Event time = 09:50
    PRED->>PRED: 10:00 - Dự báo bằng giá trị đã biết
    APP->>CDC: 10:06 - Sự kiện đến muộn
    CDC->>FEAT: 10:08 - Tính lại aggregate
    FEAT->>FEAT: 10:10 - Publish feature mới
    Note over PRED,FEAT: Huấn luyện lại mẫu 10:00 không được dùng feature mới 10:10
~~~

Nếu lấy feature mới 10:10 cho dự báo 10:00, hệ thống đã học từ thông tin tương lai về mặt **khả dụng**, dù event time là 09:50.

## 3. Định nghĩa point-in-time correct join

Với mỗi prediction \(p\) có entity \(e_p\) và thời điểm \(t_p\), xét từng phiên bản feature \(f\) của cùng entity.

Điều kiện cơ bản:

\[
\mathrm{entity}(f)=e_p,\qquad
t_{\mathrm{event}}(f)\le t_p,\qquad
t_{\mathrm{available}}(f)\le t_p.
\]

Nếu giá trị chỉ áp dụng trong một **valid-time interval** \([t_{\mathrm{valid\_from}},t_{\mathrm{valid\_to}})\), cần thêm:

\[
t_{\mathrm{valid\_from}}(f)\le t_p<
t_{\mathrm{valid\_to}}(f).
\]

Với feature cho phép dùng dữ liệu tối đa \(L\) phút/ngày tuổi, còn cần:

\[
0\le t_p-t_{\mathrm{event}}(f)\le L.
\]

**Lưu ý quan trọng:** Feature event time thường là `window_end`, `effective_at`, hoặc thời điểm mà giá trị bắt đầu có nghĩa. Nên định nghĩa tên thời gian đúng với **loại feature**. Với feature là profile hợp lệ theo khoảng, chỉ chọn “event gần nhất” chưa chắc đúng: cần **valid-time và system-time** như mục 5.

### 3.1. Ví dụ kiểm chứng bằng bảng thời gian

Tất cả mốc trong bảng sau là **UTC cùng ngày 01/12/2026**, tính theo giờ:phút.

| feature_id | Khách | feature_event_at | available_at | revision | bookings_7d |
| --- | --- | --- | --- | ---: | ---: |
| A1 | U-A | 09:00 | 09:05 | 1 | 3 |
| A2 | U-A | 09:50 | 10:10 | 1 | 5 |
| A3 | U-A | 09:50 | 10:30 | 2 | 7 |
| A4 | U-A | 10:25 | 10:40 | 1 | 8 |
| B1 | U-B | 09:55 | 10:05 | 1 | 1 |
| B2 | U-B | 10:05 | 10:45 | 1 | 4 |
| B3 | U-B | 10:40 | 10:41 | 1 | 2 |

Giả định `bookings_7d` là **một giá trị snapshot mới khi feature_event_at thay đổi**; các revision cùng feature_event_at là sửa lại cùng snapshot. Nếu nhiều snapshot đã khả dụng, chọn **feature_event_at gần nhất**, rồi **revision khả dụng mới nhất** của snapshot đó.

| prediction_id | Khách | prediction_at | Feature đúng | bookings_7d | Lý do |
| --- | --- | --- | --- | ---: | --- |
| P1 | U-A | 10:00 | A1 | **3** | A2/A3/A4 chưa available |
| P2 | U-A | 10:20 | A2 | **5** | A3 chưa available |
| P3 | U-A | 10:35 | A3 | **7** | A4 có event time phù hợp nhưng chưa available |
| P4 | U-B | 10:15 | B1 | **1** | B2 mới được phục vụ lúc 10:45 |
| P5 | U-B | 10:50 | B3 | **2** | B3 có feature time gần hơn B2 và đã available |

**Đối chiếu lỗi:** Nếu lấy bản cập nhật cuối cùng A4 cho tất cả các mẫu U-A, P1/P2/P3 có thể đều nhận giá trị **8**; đó là dữ liệu nhìn về tương lai. Nếu lọc `feature_event_at <= prediction_at` nhưng không lọc `available_at`, P3 có thể chọn A4 (event 10:25, available 10:40), cũng sai.

### 3.2. Không có phiên bản hợp lệ thì làm gì?

Nếu không có feature nào thỏa mốc thời gian:

- Giữ **NULL/missing** có chủ đích và sử dụng cơ chế imputation đã học từ training data hoặc inference contract.
- Hoặc dùng một **fallback/baseline** được thiết kế trước, có cờ `feature_missing`.
- Hoặc từ chối dự báo/chuyển sang đường xử lý khác nếu feature là điều kiện bắt buộc của model.

**Không** lấy bản feature đầu tiên *sau* `prediction_at` để “điền cho đủ”. Biến thiên của **feature coverage** là một metric quan trọng; việc thiếu feature có thể phản ánh trễ pipeline và phải được theo dõi.

## 4. Thiết kế bảng feature versioned

Một bảng lịch sử có thể lưu:

| Trường | Vai trò |
| --- | --- |
| `customer_id` | Entity key để join |
| `feature_name` | Tên hoặc feature group |
| `feature_event_at` | Thời điểm giá trị feature mô tả |
| `available_at` | Khi giá trị này sẵn sàng cho đường phục vụ đang mô phỏng |
| `source_revision` | Revision từ nguồn hoặc sequence có ý nghĩa |
| `feature_value` | Giá trị đặc trưng |
| `feature_row_id` | Khóa duy nhất, ổn định để tie-break |
| `is_tombstone` | Phiên bản ghi nhận xóa/không còn hợp lệ nếu có |
| `input_versions` | Snapshot/offset của các bảng nguồn |
| `transform_revision` | Commit/artifact và phiên bản logic tính feature |
| `run_id` | Lần chạy tạo/đẩy feature |

Nên viết **append-only version history** hoặc dùng bảng lịch sử có system-time để giữ các giá trị đã từng khả dụng. Nếu chỉ MERGE ghi đè giá trị mới vào hàng cũ, thông tin cũ có thể mất, khiến không thể tái dựng chính xác feature đã phục vụ khi dự báo.

### 4.1. Mô hình quan hệ minh họa

~~~text
training.prediction_events
  prediction_id PK
  customer_id
  prediction_at_utc
  model_version
  label_observed_at_utc

features.customer_bookings_7d_versions
  feature_row_id PK
  customer_id
  feature_event_at_utc
  available_at_utc
  source_revision
  bookings_7d
  input_manifest_ref
  transform_run_id

training.feature_snapshot_manifest
  dataset_id
  dataset_version
  feature_definition_version
  serving_store
  extraction_run_id
  source_watermarks
~~~

Các tên bảng và cấu trúc trên **chỉ để minh họa**, không phải schema mặc định của Delta Lake, dbt hay một feature store cụ thể.

### 4.2. SQL/Spark point-in-time join

Giả sử feature chỉ dùng snapshot gần nhất **không quá 30 ngày** và các timestamp đều ở UTC. Cú pháp dưới đây theo hướng Spark SQL, có thể phải điều chỉnh theo engine và phiên bản.

~~~sql
WITH feature_candidates AS (
    SELECT
        p.prediction_id,
        p.customer_id,
        p.prediction_at_utc,
        f.feature_row_id,
        f.feature_event_at_utc,
        f.available_at_utc,
        f.source_revision,
        f.bookings_7d,
        ROW_NUMBER() OVER (
            PARTITION BY p.prediction_id
            ORDER BY
                f.feature_event_at_utc DESC NULLS LAST,
                f.available_at_utc DESC NULLS LAST,
                f.source_revision DESC NULLS LAST,
                f.feature_row_id DESC NULLS LAST
        ) AS feature_rank
    FROM training.prediction_events AS p
    LEFT JOIN features.customer_bookings_7d_versions AS f
      ON f.customer_id = p.customer_id
     AND f.feature_event_at_utc <= p.prediction_at_utc
     AND f.available_at_utc <= p.prediction_at_utc
     AND f.feature_event_at_utc >=
         p.prediction_at_utc - INTERVAL 30 DAYS
)
SELECT
    prediction_id,
    customer_id,
    prediction_at_utc,
    feature_row_id,
    feature_event_at_utc,
    available_at_utc,
    bookings_7d
FROM feature_candidates
WHERE feature_rank = 1;
~~~

Trong join này:

1. `customer_id` giới hạn đúng entity.
2. `feature_event_at_utc <= prediction_at_utc` tránh sử dụng snapshot mô tả tương lai.
3. `available_at_utc <= prediction_at_utc` loại cập nhật, sửa lỗi hoặc backfill chỉ được công bố sau lúc dự báo.
4. Giới hạn **30 ngày** không bắt buộc cho mọi đặc trưng; đây là ví dụ về TTL/lookback được model contract chấp nhận.
5. `ROW_NUMBER` chọn snapshot gần nhất, và chọn revision khả dụng mới nhất nếu snapshot có nhiều revision.
6. `LEFT JOIN` giữ cả prediction không có feature; giá trị sẽ NULL, cần xử lý theo model contract.
7. Khóa `prediction_id` phải duy nhất; nếu một event tạo nhiều bản dự báo khác thời điểm, mỗi lần cần một ID hoặc khóa tổng hợp duy nhất.

**Điều kiện tiên quyết:** bảng `features.customer_bookings_7d_versions` phải giữ lại **mọi phiên bản từng khả dụng** (không chỉ giá trị hiện tại), với timestamp có ý nghĩa thực. SQL không thể sửa một lịch sử đã bị ghi đè mất. Đồng thời, nếu có bản ghi xóa/tombstone hay feature valid interval, phải thêm logic **không hồi sinh bản cũ**, xem mục 5.

### 4.3. Hạn chế khi join dữ liệu lớn

Phép range join nhiều prediction × nhiều feature versions có thể tốn shuffle/scan:

- Lọc entity, partition ngày, thời gian train trước khi join; tránh partition pruning làm **bỏ mất feature hợp lệ ở ngày trước**.
- Dùng bucket/cluster/Z-order theo khả năng của engine và số liệu thực tế, không tự giả định hiệu năng.
- Nếu có feature store hỗ trợ **point-in-time retrieval**, xác minh đúng semantics của `event timestamp`, `created timestamp` và `TTL`, không coi API như bằng chứng mặc định tránh leakage.
- Tạo intermediate feature snapshots đã được version hóa, ghi code/config, source watermarks và đối chiếu với truy vấn tham chiếu.
- Benchmark trên dữ liệu tương đương production, đo cả độ đúng, chi phí Spark, skew và thời gian hoàn tất.

Tối ưu bằng cách dùng bảng current-only có thể nhanh hơn nhưng đánh đổi **tính đúng lịch sử**; không phải lựa chọn chấp nhận được cho một tập huấn luyện cần phản ánh thực tế online.

## 5. Cập nhật hồi tố và bitemporal modeling

Trong nhiều nghiệp vụ, một giá trị có **hai lịch sử**:

1. **Valid time:** giá trị được coi là đúng vào khoảng thời gian nào trong thế giới nghiệp vụ?
2. **System/knowledge time:** hệ thống đã biết hoặc đã lưu phiên bản đó từ khi nào đến khi nào?

Một bản sửa được nhận ngày 12/12 có thể nói rằng trạng thái khách hàng **đã phải là VERIFIED từ 08/12**. Điều đó không có nghĩa mô hình chấm điểm ngày 10/12 đã biết thông tin sửa này.

### 5.1. Ví dụ hai trục thời gian

| Version | valid_from | valid_to | known_from | known_to | customer_status |
| --- | --- | --- | --- | --- | --- |
| V1 | 08/12 00:00 | ∞ | 08/12 01:00 | 12/12 09:00 | PENDING |
| V2 | 08/12 00:00 | ∞ | 12/12 09:00 | ∞ | VERIFIED |

Giả định hai dòng biểu diễn **hai phiên bản kiến thức của cùng một thuộc tính**, không phải hai trạng thái đồng thời độc lập. Với prediction ngày **10/12 12:00**, giá trị thấy được là **PENDING**, vì V2 chỉ được biết ngày 12/12. Với prediction ngày **13/12 12:00**, có thể dùng **VERIFIED**.

Một bảng SCD Type 2 **chỉ có valid_from/valid_to** không đủ để giải quyết trường hợp này nếu bản sửa đã thay lại toàn bộ khoảng valid time. Cần system-time `known_from/known_to` hoặc immutable revision history có khả năng tái dựng.

### 5.2. Point-in-time join hai chiều

~~~sql
-- Ví dụ logic bitemporal cho một thuộc tính profile;
-- các khoảng thời gian sử dụng quy ước [from, to).
SELECT
    p.prediction_id,
    p.prediction_at_utc,
    s.customer_status
FROM training.prediction_events AS p
LEFT JOIN features.customer_status_bitemporal AS s
  ON s.customer_id = p.customer_id
 AND s.valid_from_utc <= p.prediction_at_utc
 AND (s.valid_to_utc > p.prediction_at_utc
      OR s.valid_to_utc IS NULL)
 AND s.known_from_utc <= p.prediction_at_utc
 AND (s.known_to_utc > p.prediction_at_utc
      OR s.known_to_utc IS NULL);
~~~

**Quan trọng:** Mô hình dữ liệu phải bảo đảm tại một prediction time chỉ có **tối đa một** phiên bản phù hợp cho entity/feature; nếu không, cần ràng buộc loại trừ overlapping intervals hoặc quy tắc chọn có version/priority được quản trị. Không dùng `LIMIT 1` ngẫu nhiên để che lỗi overlapping versions.

Nếu business time của đặc trưng là thời điểm khác với `prediction_at` (ví dụ đánh giá trạng thái tại thời điểm tạo đơn dù dự báo sau đó), cần **hai tham số riêng** `as_of_valid_at` và `as_of_known_at` theo hợp đồng. Không mặc định luôn dùng cùng một mốc cho mọi bài toán.

### 5.3. Tombstone và việc “hồi sinh” giá trị

Giả sử feature store nhận thông báo xóa giá trị lúc 10:20. Nếu ta loại các bản tombstone **trước** khi chọn phiên bản gần nhất, phép join có thể quay về bản giá trị 10:00 và **hồi sinh** thông tin không còn hợp lệ.

Quy tắc an toàn:

1. Xác định phiên bản/state **đã khả dụng gần nhất trước \(t_p\)**, **bao gồm cả tombstone**.
2. Nếu phiên bản được chọn là tombstone, trả về **missing/denied** theo contract; không rơi ngược về giá trị cũ.
3. Nếu có yêu cầu riêng tư, đánh giá cả quyền sử dụng data subject và các bản snapshot/lịch sử; PIT correctness không thay thế chính sách bảo mật.

Cách thực thi phụ thuộc vào semantics của feature: event stream có thể chứa state transitions, còn snapshot value chỉ có revision. Cần mô hình lịch sử rõ ràng mới viết được logic xóa đúng.

## 6. Những con đường leakage thường gặp

| Nguồn rò rỉ | Ví dụ | Vì sao sai | Cách ngăn và phát hiện |
| --- | --- | --- | --- |
| **Join current snapshot** | Đưa trạng thái khách hàng hiện tại vào dự báo của tháng trước | Dùng giá trị đã biết sau prediction | Immutable feature versions và PIT join |
| **Late arrival** | Event 09:50 nạp 10:06 nhưng dùng cho prediction 10:00 | Event time cũ, availability muộn | So đồng thời feature_event_at và available_at |
| **Backdated correction** | Ngày 12 sửa trạng thái có hiệu lực từ ngày 08 | Valid time trong quá khứ nhưng system time trong tương lai | Bitemporal history/known_from |
| **Recomputed aggregate** | Tính lại bookings_7d cho mốc 10:00 bằng dữ liệu nạp 10:30 | Aggregate đã thấy các sự kiện đến sau | Version output và feature publication time |
| **Offline/online skew** | Offline feature ngay sau Spark commit nhưng online được publish muộn | Training có thông tin trước lúc online thật sự có | Log `online_available_at`, parity tests |
| **Label leakage** | Feature “đã bị hủy” được lấy sau khi nhãn hủy xuất hiện | Tín hiệu mục tiêu tương lai | Feature catalog phân loại nguồn/ thời điểm, test causal timeline |
| **Future-based imputation** | Điền NULL bằng trung bình tính trên cả validation/test | Thống kê fitted từ tương lai | Fit imputer/encoder trên train rồi apply |
| **Temporal split sai** | Train có ngày sau validation hoặc user/entity trùng gây ghi nhớ nhãn | Đánh giá cao hơn khả năng triển khai | Time split có thời gian quan sát nhãn, group policy |
| **Mutable history** | MERGE ghi đè bản feature cũ | Không thể tái tạo giá trị lúc dự báo | Append version, audit và retention |
| **Timezone/clock skew** | So giờ địa phương với UTC mà không chuyển đổi | Feature “tương lai” lọt qua do so sai | UTC chuẩn, kiểm thử biên timestamp và clock |
| **Cache/reindex muộn** | Feature online hoặc tài liệu RAG chỉ có bản mới sau thời điểm truy vấn | Offline backtest nhìn nội dung tương lai | Theo dõi version và thời điểm serving publish |
| **Quyền và mục đích sử dụng** | Feature nhạy cảm vốn không được phép có ở đường online | Sai phạm vi truy cập dù timestamp hợp lệ | Data classification, entitlement và contract |

**Dấu hiệu cần điều tra, không phải bằng chứng tự động:** AUC offline quá cao, đặc trưng tương quan rất mạnh với outcome, giá trị feature xuất hiện “đầy đủ” ở những thời điểm trước khi pipeline được xây, hoặc mô hình giảm hiệu năng đột ngột khi chuyển từ offline sang online. Những dấu hiệu này cũng có thể đến từ thay đổi phân phối thật, nên cần truy vết.

## 7. Phát hiện leakage bằng các kiểm thử có thể tự động hóa

### 7.1. Kiểm tra bằng timestamp và manifest

Sau khi tạo training set, luôn lưu `selected_feature_row_id`, `selected_feature_event_at`, `selected_available_at` để kiểm tra:

~~~sql
-- Phải trả 0 dòng đối với feature được chọn.
SELECT *
FROM training.pit_features_joined
WHERE selected_feature_event_at > prediction_at_utc
   OR selected_available_at > prediction_at_utc;
~~~

Đây là **kiểm tra cần thiết nhưng chưa đủ**: nếu `selected_available_at` bị gán nhầm bằng event time hoặc hệ thống đã mất version history, truy vấn vẫn có thể trả 0 dù training đã rò rỉ. Cần thêm các kiểm thử thực nghiệm dưới đây.

### 7.2. Freeze-and-replay test

Chọn một thời điểm \(t_0\) trong quá khứ:

1. Tạo một tập prediction cố định và các feature version **chỉ khả dụng trước \(t_0\)**.
2. Chạy pipeline PIT, lưu bảng kết quả và hash/manifest.
3. Đưa thêm cập nhật **available_at > t_0** nhưng **feature_event_at < t_0**.
4. Chạy lại cùng prediction và cùng logic; kết quả tại \(t_0\) **không được thay đổi**.
5. Nếu kết quả đổi, pipeline có thể đã dùng bản hồi tố đến muộn hoặc bảng đã mất khả năng tái dựng lịch sử.

Đây là negative test trực tiếp nhất cho tình huống **“bản cập nhật đến sau”**.

### 7.3. Boundary tests

| Ca kiểm thử | Dữ liệu | Kết quả mong đợi |
| --- | --- | --- |
| **Đúng mốc** | feature_event_at = prediction_at và available_at = prediction_at | Được dùng **nếu** contract xác định dữ liệu đã commit/visible trước request tại cùng độ chính xác |
| **Available sau 1 giây** | feature_event_at trước, available_at = prediction_at + 1s | **Không** được dùng |
| **Event sau 1 giây** | available_at trước (lỗi clock/metadata), feature_event_at = prediction_at + 1s | Không dùng; cảnh báo timestamp bất hợp lý |
| **Correction sau ngày dự báo** | valid_from cũ, known_from sau prediction | Chọn phiên bản đã biết cũ |
| **Duplicate revision** | Hai record cùng ID/version nhưng giá trị khác | Test fail hoặc quarantine, không chọn ngẫu nhiên |
| **Missing history** | Không có feature trước prediction | Trả NULL/fallback theo hợp đồng, không lấy bản tương lai |
| **TTL hết hạn** | Feature quá tuổi cho phép | Trả missing/đường xử lý tương ứng |
| **Tombstone** | Xóa đã khả dụng trước prediction | Không lấy giá trị cũ đã bị vô hiệu hóa |
| **Đến muộn + backfill** | Pipeline tính lại feature quá khứ hôm nay | Prediction cũ vẫn chỉ dùng giá trị đã publish lúc đó |
| **Day boundary** | Event 23:59:59 UTC và timezone địa phương | Thời điểm và partition nhất quán sau chuyển đổi |

Nếu timestamp chỉ có độ chính xác đến giây, hai sự kiện mang cùng mốc giây chưa chắc có thứ tự thực tế xác định. Để xử lý trường hợp “đúng mốc”, có thể cần commit sequence, transaction ID hoặc quy tắc dùng dấu **<** thay vì **<=**. Không ngầm giả định clock của producer, warehouse và online store hoàn toàn đồng bộ.

### 7.4. So sánh offline với log inference online

Trong một môi trường có giám sát phù hợp và quyền truy cập được duyệt, có thể ghi:

~~~text
prediction_id
prediction_at_utc
online_feature_value_or_digest
online_feature_version
online_feature_available_at
offline_reconstructed_value_or_digest
offline_feature_version
pipeline_run_id
contract_version
~~~

Sau đó kiểm tra **feature parity**:

\[
\text{Mismatch rate} =
\frac{\text{Số prediction có offline feature khác online}}
{\text{Số prediction đối chiếu được}}\times100\%.
\]

Một mismatch có thể do leakage, nhưng cũng có thể do timestamp độ chính xác khác, default/TTL, transform khác nhau, caching, online serving delay, mất log hoặc tính không xác định của một phép biến đổi. Cần phân loại nguyên nhân. Nếu dùng digest/hash, lưu ý cách canonicalize kiểu dữ liệu/NULL để tránh false positive và bảo vệ dữ liệu cá nhân.

**Không ghi raw PII hoặc secret tùy tiện** vào log để chứng minh parity; dùng ID đã kiểm soát, phiên bản và digest khi đủ.

### 7.5. Kiểm thử chất lượng dữ liệu liên quan

- `prediction_id` duy nhất, entity key và prediction_at hợp lệ.
- `feature_row_id` duy nhất; revision/available_at không đi lùi sai contract.
- `available_at >= feature_event_at` thường hợp lý với feature đo sự kiện, **nhưng không dùng như luật tuyệt đối** cho bản ghi đã biết trước khi có hiệu lực tương lai, ví dụ lịch giá có hiệu lực tuần tới. Kiểm thử phải theo feature semantics.
- Không có feature version bị ghi đè khiến mất lịch sử; snapshot retention đủ cho khoảng cần tái lập training.
- Tỷ lệ missing/feature age theo thời gian, tenant, nguồn và phiên bản pipeline có ngưỡng cảnh báo.
- Lineage từ prediction → feature row → source snapshot, code revision, run ID và commit được lưu.
- Dataset training được tái lập bằng manifest: cùng input, version, logic, output hash và chính sách xử lý late data.

## 8. Pipeline DataOps cho feature lịch sử

### 8.1. Kiến trúc vận hành

~~~mermaid
flowchart LR
    S["Nguồn Booking / CDC"] --> B[("Bronze events<br/>event + ingest time")]
    B --> T["Spark feature transform"]
    T --> H[("Feature version history<br/>event + available time")]
    T --> ON["Online feature serving"]
    ON -. "publish ack / version" .-> H
    P[("Prediction events<br/>prediction time")] --> PIT["PIT training join"]
    H --> PIT
    PIT --> TR[("Versioned training dataset")]
    TR --> V["Train / evaluate ML"]
    L["Run lineage + contract"] -. "evidence" .-> H
    L -. "evidence" .-> TR
~~~

Một luồng chuẩn:

1. **Ingest:** giữ raw event, event_id, event time, source revision, ingestion/commit time và version nguồn.
2. **Transform:** tạo feature từ một input window xác định; ghi feature definition version, code/artifact, input snapshot và run ID.
3. **Publish:** xác nhận lúc feature có thể được truy vấn bằng đường inference, lưu publish acknowledgment/version thay vì suy từ thời gian batch bắt đầu.
4. **Version:** thêm phiên bản feature và timestamp liên quan, không xóa mất lịch sử đã từng phục vụ.
5. **Assemble training:** chốt prediction population và prediction_at, ghép PIT trên lịch sử đã version hóa, ghi feature row/version được chọn.
6. **Test:** kiểm tra feature availability, valid time, backdated corrections, offline/online parity, coverage và model target leakage.
7. **Evaluate:** chia train/validation/test theo chính sách thời gian và entity, xem xét thời gian chờ nhãn, không fit preprocessing bằng dữ liệu tương lai.
8. **Operate:** theo dõi source lag, feature publication lag, missing rate và bất thường drift; điều tra các lần reprocessing làm kết quả lịch sử biến đổi.

### 8.2. Run-level lineage dành cho feature

Một manifest ví dụ:

~~~yaml
# Metadata minh họa, không phải schema chuẩn của công cụ.
feature_group: customer_bookings_7d
definition_version: "v3"
transform:
  git_commit: "<actual-git-sha>"
  artifact_digest: "<actual-image-digest>"
run:
  run_id: "feature-build-20261201-003"
inputs:
  - dataset_id: bronze.booking_events
    version: "delta:218"
  - dataset_id: silver.customer_identity_mapping
    version: "delta:102"
output:
  dataset_id: features.customer_bookings_7d_versions
  committed_version: "delta:42"
  feature_event_window_end: "2026-12-01T09:50:00Z"
  online_published_at: "2026-12-01T10:10:00Z"
contract:
  entity_key: customer_id
  timezone: UTC
  max_feature_age_days: 30
  availability_semantics: first_visible_to_inference
quality:
  pit_boundary_tests: PASSED
  feature_row_uniqueness: PASSED
~~~

Ký hiệu `<actual-*>` là placeholder, không được báo thành commit/digest thật khi chưa có bằng chứng. Feature output cần đủ quan hệ với input versions và đường publish; nếu online store không cung cấp acknowledgment theo record, cần ghi giới hạn khả năng chứng minh và thiết kế timestamp bảo thủ.

### 8.3. Đừng dùng backfill để viết lại điều mô hình đã biết

Có hai mục đích khác nhau:

**Recompute theo tri thức hiện tại** để biết **lịch sử nghiệp vụ đúng nhất hiện nay** (ví dụ báo cáo kế toán được restate). Đây có thể là yêu cầu đúng của data warehouse.

**Reconstruct theo tri thức tại thời điểm dự báo** để đánh giá mô hình đã có thể làm gì. Đây là yêu cầu của historical ML training/backtesting.

Hai tập dữ liệu có thể khác nhau mà **đều đúng trong ngữ cảnh của mình**. Cần định danh rõ `as_known_at` và `business_as_of`, quản lý version của output, không âm thầm thay “historical training” bằng bản gold đã restate.

Với dữ liệu cá nhân đã có yêu cầu chỉnh sửa/xóa hợp lệ, chính sách quyền riêng tư có thể hạn chế hoặc yêu cầu xử lý lại những feature/history được giữ. **PIT correctness không cấp quyền giữ hoặc sử dụng dữ liệu bị cấm**; cần phối hợp privacy owner trước khi phục dựng lịch sử nhạy cảm.

## 9. Liên hệ đến RAG: truy xuất đúng phiên bản đã sẵn sàng

Mặc dù đề bài tập trung vào **feature join cho ML**, tư duy cùng loại xuất hiện khi đánh giá một hệ thống **Retrieval-Augmented Generation (RAG)** trong quá khứ.

Một tài liệu có:

| Metadata | Ví dụ ý nghĩa |
| --- | --- |
| `document_effective_at` | Khi chính sách/kiến thức có hiệu lực nghiệp vụ |
| `source_updated_at` | Khi nội dung gốc đã được sửa |
| `ingested_at` | Khi pipeline nạp tài liệu |
| `indexed_at`/`searchable_at` | Khi bản chunk/embedding có thể tìm được trong index |
| `superseded_at` | Khi bản index cũ không còn được dùng |
| `entitlement_version` | Quyền truy xuất của người dùng/tenant |

Ví dụ: tài liệu chính sách có hiệu lực từ 01/12 nhưng chỉ được index lúc 03/12. Khi đánh giá câu hỏi đã được hỏi ngày 02/12, không được để retrieval lấy bản index 03/12 rồi kết luận mô hình ngày 02/12 **đã có thể** trả lời chính xác. Tương tự, không dùng một tài liệu được sửa sau khi biết đáp án để đánh giá chất lượng quá khứ.

**Ràng buộc cho phép truy xuất:** bản document/chunk phải vừa **đã có hiệu lực đối với mục đích câu hỏi**, vừa **searchable trước thời điểm truy vấn**, và **người dùng có quyền truy cập ở thời điểm đó**. Một RAG online còn có cache, embedding model version, chunker version và index refresh delay; các yếu tố này cần có trong lineage.

Không coi `source_updated_at` hay `document_effective_at` là đủ để khôi phục index cũ. Nếu hệ thống chỉ giữ vector index hiện tại, backtest lịch sử không có bằng chứng về những tài liệu thật sự có thể tìm được ngày đó. Cách khắc phục là version hóa document, chunk, embedding, index snapshot, publish time và quyền theo kỳ.

## 10. Bài thực hành: xây tập training không nhìn thấy cập nhật đến sau

### 10.1. Dữ kiện

Một mô hình giả định chấm điểm rủi ro **ngay khi khách gửi yêu cầu đặt thuê**. Đặc trưng duy nhất đang xét là `bookings_7d`. Tất cả timestamp dưới đây đều dùng **UTC ngày 01/12/2026**, không có khác biệt timezone hoặc clock skew. Mỗi `prediction_id` là duy nhất; dữ liệu feature không có duplicate ID. Feature được định nghĩa là **snapshot gần nhất theo feature_event_at** của từng khách; revision cùng snapshot sửa giá trị, chọn revision mới nhất **đã khả dụng**. Không có TTL hạn chế trong khoảng dữ kiện.

**Prediction events:**

| prediction_id | customer_id | prediction_at |
| --- | --- | --- |
| P1 | U-A | 10:00 |
| P2 | U-A | 10:20 |
| P3 | U-A | 10:35 |
| P4 | U-B | 10:15 |
| P5 | U-B | 10:50 |
| P6 | U-C | 10:30 |

**Feature version history:**

| feature_row_id | customer_id | feature_event_at | available_at | source_revision | bookings_7d |
| --- | --- | --- | --- | ---: | ---: |
| A1 | U-A | 09:00 | 09:05 | 1 | 3 |
| A2 | U-A | 09:50 | 10:10 | 1 | 5 |
| A3 | U-A | 09:50 | 10:30 | 2 | 7 |
| A4 | U-A | 10:25 | 10:40 | 1 | 8 |
| B1 | U-B | 09:55 | 10:05 | 1 | 1 |
| B2 | U-B | 10:05 | 10:45 | 1 | 4 |
| B3 | U-B | 10:40 | 10:41 | 1 | 2 |
| C1 | U-C | 10:00 | 10:45 | 1 | 6 |

Giả định mọi bản ghi đã được công bố lên feature serving ở thời điểm `available_at`; không có tombstone hoặc ngoại lệ giữ dữ liệu, chưa cần tính nhãn outcome.

**Yêu cầu người học:**

1. Với P1–P6, xác định `feature_row_id` hợp lệ và `bookings_7d`, hoặc NULL nếu không có bản có thể dùng.
2. Với P3, giải thích vì sao **A4** không hợp lệ dù feature_event_at = 10:25 nhỏ hơn prediction_at = 10:35.
3. Với P2, giải thích vì sao không được dùng A3 (revision 2) dù nó sửa lại snapshot có event time 09:50.
4. Nếu chạy `LEFT JOIN` chỉ theo customer_id với **bảng current value** và mỗi khách nhận giá trị mới nhất (U-A = 8; U-B = 2; U-C = 6), hãy nêu hai prediction có nguy cơ leakage và loại sai sót.
5. Viết **ít nhất ba negative test** chứng minh phép join không dùng dữ liệu đến sau; mô tả kiểm tra freeze-and-replay cho P1.
6. Giả sử A3 thực chất là sửa một thuộc tính `customer_status` có valid_from = 09:50 nhưng known_from = 10:30. Với dự báo P2 lúc 10:20, có thể dùng giá trị sửa đó không? Nêu mô hình thời gian cần bổ sung.
7. Trong một thử nghiệm RAG, tài liệu có hiệu lực 01/12 lúc 08:00 nhưng chỉ trở nên searchable lúc 10:45. Người dùng hỏi lúc 10:30. Có được dùng tài liệu đó khi **backtest truy xuất** tại 10:30 không? Vì sao?

### 10.2. Đáp án tự đối chiếu

**Câu 1 – kết quả PIT:**

| prediction_id | Feature đúng | bookings_7d | Giải thích |
| --- | --- | ---: | --- |
| **P1** | A1 | **3** | A2/A3/A4 chưa available lúc 10:00 |
| **P2** | A2 | **5** | A2 available 10:10; A3 available 10:30 |
| **P3** | A3 | **7** | A3 được biết từ 10:30; A4 chưa available |
| **P4** | B1 | **1** | B2 available 10:45, B3 event time 10:40 |
| **P5** | B3 | **2** | B3 là snapshot mới nhất đã available; B2 cũ hơn về event time |
| **P6** | NULL | **NULL** | C1 available 10:45, sau prediction 10:30 |

**Câu 2.** A4 có event time 10:25 nhưng **available_at = 10:40**, lớn hơn prediction_at 10:35. Dùng A4 sẽ rò rỉ một giá trị chưa thể phục vụ ở thời điểm P3.

**Câu 3.** A3 có event time 09:50 nhưng **chỉ được sửa/công bố lúc 10:30**. P2 xảy ra lúc 10:20, nên phiên bản đang biết là A2 (revision 1), giá trị 5. Không dùng source_revision lớn hơn khi nó chưa available.

**Câu 4.** Ví dụ P1 của U-A sẽ nhận 8 thay vì 3; P4 của U-B nhận 2 thay vì 1; P6 của U-C còn nhận 6 thay vì NULL. Tất cả là dấu hiệu **look-ahead/availability leakage** do join current snapshot. Chỉ lấy ví dụ P1 và P6 đã đủ yêu cầu, nhưng lỗi có thể xuất hiện ở nhiều prediction.

**Câu 5.** Negative tests có thể gồm:

- Không feature được chọn nào có `available_at > prediction_at` hoặc `feature_event_at > prediction_at`.
- Thêm bản feature mới **A5 có feature_event_at 09:40, available_at 11:00**, chạy lại PIT cho P1; kết quả P1 phải vẫn là A1 = 3.
- Thêm bản revision hồi tố của A2 chỉ available lúc 11:30; P2 phải vẫn chọn A2 = 5.
- Với P6 phải trả NULL, không được dùng C1 vì available sau prediction.
- Kiểm thử input duplicate/overlapping revision và kiểm tra tie-break có tính xác định; không chọn ngẫu nhiên.

Freeze-and-replay cho P1: lưu input prediction P1, feature history khả dụng đến 10:00 và output A1=3; sau đó đưa các bản update available sau 10:00, chạy lại với cùng `prediction_at`. Output phải **không đổi**, dù phép tính current snapshot đã khác.

**Câu 6.** Không. Giá trị status sửa có `valid_from=09:50` nhưng `known_from=10:30`; vào 10:20 nó chưa được hệ thống biết. Cần **bitemporal**: `valid_from/valid_to` mô tả thời gian nghiệp vụ và `known_from/known_to` mô tả thời gian hệ thống từng biết mỗi phiên bản.

**Câu 7.** Không. Tài liệu có hiệu lực nghiệp vụ từ 08:00 nhưng tới 10:45 mới có thể được retrieval sử dụng. Backtest lúc 10:30 chỉ được dùng nội dung/index **đã searchable trước thời điểm hỏi**, đồng thời thỏa quyền và phạm vi truy cập.

## 11. Checklist trước khi dùng dữ liệu lịch sử cho ML

- [ ] Có `prediction_id`, `entity_id` và **prediction time thực** của mỗi mẫu, không thay bằng nhãn thời gian tạo training set?
- [ ] Có định nghĩa **event time / valid time / available time**, nguồn clock, timezone, độ chính xác và semantics của feature?
- [ ] Có **feature version history bất biến** đủ để tái dựng giá trị đã phục vụ, bao gồm revision hồi tố và tombstone khi cần?
- [ ] Join yêu cầu cả **business time phù hợp** lẫn **availability trước prediction**, không chỉ join entity hoặc lọc theo event timestamp?
- [ ] Có giới hạn TTL/feature age và chính sách missing value theo hợp đồng inference?
- [ ] Có kiểm thử **future timestamp**, **late correction**, **freeze-and-replay**, duplicate, boundary và một bộ fixture có đáp án?
- [ ] Có so sánh offline reconstructed features với inference log hoặc bằng chứng serving tương ứng?
- [ ] Có theo dõi feature coverage, freshness, publication lag và data quality khi thay đổi pipeline?
- [ ] Có tính đến label observation window, cách chia train/validation/test theo thời gian và preprocessing không dùng dữ liệu tương lai?
- [ ] Có lineage nối prediction → feature version → input snapshot/offset → code/run → serving publication?
- [ ] Có kiểm soát PII/retention/quyền và đường phục hồi khi source bị chỉnh sửa hoặc dữ liệu phải xóa?
- [ ] Với RAG, có version tài liệu/chunk/index và `searchable_at` để không đưa kiến thức tương lai vào backtest?

**Kết luận:** Ghép đặc trưng theo thời điểm dự báo không chỉ là chọn bản ghi có timestamp gần nhất. Đó là một **hợp đồng về tri thức tại thời điểm ra quyết định**: dữ liệu phải đúng entity, đúng hiệu lực nghiệp vụ, **đã khả dụng cho đường suy luận**, được version hóa và có thể truy vết. Khi kết hợp lịch sử bitemporal, point-in-time join, kiểm thử late-update và DataOps lineage, tập huấn luyện và backtest ML/RAG mới có cơ sở phản ánh những gì hệ thống thực sự có thể biết trong quá khứ.
