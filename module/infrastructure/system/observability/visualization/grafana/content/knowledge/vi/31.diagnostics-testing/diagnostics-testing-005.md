# Chẩn đoán thiếu chuỗi hoặc nhân số hàng sau phép ghép

## 1. Vì sao panel sau phép ghép có thể sai?

Trong chương **Chẩn đoán và kiểm thử** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học sử dụng Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Dashboard ứng dụng thường kết hợp nhiều query: request rate từ Prometheus, metadata service từ SQL/Infinity datasource, logs từ Loki, hoặc dữ liệu trạng thái từ một bảng inventory. Khi các kết quả được ghép trong Grafana, hai lỗi dễ gây hiểu nhầm là:

- **Thiếu chuỗi/hàng:** dữ liệu có ở một query nhưng biến mất sau phép ghép hoặc chỉ còn một phần thời gian.
- **Nhân số hàng:** một dòng từ query A xuất hiện nhiều lần sau khi ghép với query B, làm người xem tưởng có nhiều service/request/sự kiện hơn thực tế.

Một phép ghép có thể chạy không báo lỗi nhưng vẫn sai về mặt nghiệp vụ. Inner join có thể âm thầm loại những service chưa có metadata. Join theo `service` nhưng bỏ `environment` có thể ghép staging với production. Join một dòng metrics với hai bản ghi owner có thể nhân dòng đó thành hai. Ngược lại, join theo timestamp chính xác khi hai nguồn lấy mẫu lệch nhau vài giây có thể làm mọi dòng biến mất.

**Mục tiêu của bài học:** xác định lỗi xuất hiện ở dữ liệu nguồn, PromQL/LogQL/SQL, kiểu data frame, join keys hay cấu hình transformation; sau đó sửa ở đúng tầng và chứng minh số dòng/series sau sửa khớp kết quả đã biết.

Sau bài, người học có thể:

1. Phân biệt time series, data frame, row, field, label và join key trong Grafana.
2. Nhận biết No Data, null, zero, stale sample và series bị lọc mất.
3. Giải thích vì sao one-to-many hoặc many-to-many join nhân số hàng.
4. Chọn join keys đầy đủ, duy nhất và đúng kiểu dữ liệu.
5. Kiểm tra inner/outer join và thứ tự transformations.
6. Dùng PromQL aggregation/vector matching để giữ đúng cardinality.
7. Dùng SQL hoặc upstream data model để chuẩn hóa dimension records.
8. Đối chiếu raw query, output sau từng transformation và kết quả cuối.
9. Thiết kế test cases cho missing keys, duplicate keys, time mismatch và multi-environment.
10. Ghi nhận bằng chứng trước khi chấp nhận dashboard.

## 2. Những khái niệm cần thống nhất

### 2.1. Time series không phải là một hàng tùy ý

Trong Prometheus, một time series được xác định bởi metric name và toàn bộ label set. Ví dụ:

~~~text
http_requests_total{
  service="checkout",
  environment="staging",
  instance="checkout-7d8c",
  code="500"
}
~~~

Series này khác series có `environment="production"`, khác `instance` hoặc khác `code`. Nếu query aggregate bỏ một label, nhiều series đầu vào được gộp thành một nhóm theo các label còn lại.

Grafana nhận kết quả query dưới dạng **data frames** gồm fields, values và metadata. Một frame có thể chứa cột `Time`, `service`, `environment`, `Value`; hoặc có thể biểu diễn time series theo dạng wide/long tùy datasource, query mode và phiên bản. Vì vậy cần xem output thực tế trong panel inspector/Explore thay vì giả định mỗi query luôn trả một bảng giống nhau.

### 2.2. Phân biệt series, row và datapoint

| Khái niệm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Time series | `service="checkout", env="staging"` | Một chuỗi được nhận diện bởi label set nào? |
| Data frame | Frame có fields `Time`, `service`, `Value` | Grafana đang nhận cấu trúc dữ liệu nào? |
| Row | Một record tại một timestamp/service | Có bao nhiêu bản ghi sau join? |
| Field | `service`, `error_ratio`, `owner` | Cột/thuộc tính nào được dùng? |
| Join key | `service` + `environment` | Hai nguồn được ghép dựa trên khóa nào? |
| Datapoint | Giá trị tại một evaluation time | Một series có bao nhiêu điểm trên khoảng thời gian? |

Khi người dùng nói “mất một series”, hãy xác định đang nói tới một label set Prometheus, một row trong table, một line trên Time series panel hay một frame sau transformation. Các tầng này có thể cho kết quả khác nhau.

### 2.3. No Data, null, zero và stale là bốn trạng thái khác nhau

- **Zero:** query trả một giá trị số 0 hợp lệ. Ví dụ có request traffic nhưng không có 5xx.
- **No Data/empty vector:** query không trả series/hàng nào phù hợp.
- **Null/missing field:** một row vẫn tồn tại nhưng field từ phía join còn lại không có giá trị.
- **Stale/old value:** panel đang hiển thị sample cũ hoặc reducer như Last not null lấy giá trị cuối có sẵn dù nguồn không còn cập nhật.

Không chuyển mọi trạng thái trên thành 0 để dashboard “đẹp”. Nếu scrape target down, query No Data bị đổi thành 0 có thể làm người trực hiểu nhầm service đang khỏe.

### 2.4. Vì sao phép ghép có thể nhân hàng?

Một join theo khóa `k` kết hợp mọi dòng có khóa khớp ở hai phía. Nếu A có `nA(k)` dòng và B có `nB(k)` dòng cho cùng khóa, join có thể tạo:

\[
n_{\text{output}}(k)=n_A(k)\times n_B(k)
\]

Nếu A có 1 dòng checkout và B có 2 dòng checkout, output có 2 dòng checkout. Nếu mỗi bên có 3 dòng cùng khóa, join có thể tạo 9 dòng. Đây là hành vi quan hệ bình thường của join, không phải Grafana tự nhân dữ liệu ngẫu nhiên.

## 3. Nhận diện triệu chứng trước khi sửa

| Triệu chứng | Dấu hiệu thường thấy | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| Một service biến mất sau join | Có trong query A, không còn trong output | Join type, key values và query B |
| Chỉ còn những service có metadata | Inner join loại các key không khớp | Thử outer join và kiểm tra metadata coverage |
| Số dòng tăng gấp đôi/gấp nhiều lần | Một key xuất hiện nhiều dòng ở output | Đếm duplicate keys ở cả A và B |
| Giá trị metrics bị lặp | Một số `Value` giống nhau trên nhiều owner/team | Kiểm tra one-to-many join |
| Staging ghép với production | Service cùng tên nhưng environment khác | Thêm environment vào join key |
| Đường time series đứt đoạn sau join | Timestamp không trùng hoặc thiếu sample | Kiểu join time series, step và alignment |
| Chỉ còn một thời điểm | Instant query bị ghép với range query hoặc reducer | Kiểm tra query mode và frame shape |
| Join trả null ở cột metadata | Key không có match ở B | Whitespace, case, type, missing dimension |
| Tổng sau join lớn hơn tổng trước | Nhiều bản ghi B cho một key A | Cardinality và uniqueness |
| Panel đúng ở Explore nhưng sai trong dashboard | Variables, transformations hoặc query options khác | Query Inspector và transformation order |

Không bắt đầu bằng cách đổi màu, threshold hoặc reducer. Trước tiên xác định output nào thay đổi: raw query, frame đầu vào hay frame cuối.

## 4. Quy trình khoanh vùng: từ nguồn tới output cuối

### 4.1. Chạy từng query độc lập

Trong panel đang lỗi:

1. Mở **Edit** và ghi lại query/refId, datasource UID, query mode.
2. Chạy riêng Query A; xem series/rows, labels, fields, timestamps và số lượng.
3. Chạy riêng Query B; kiểm tra key có tồn tại, có duplicate và có đúng environment không.
4. Tạm tắt transformations hoặc dùng panel thử nghiệm để quan sát frame thô.
5. Ghi số dòng/series của từng nguồn trước khi ghép.
6. Chỉ bật lại từng transformation một và ghi số lượng sau mỗi bước.

Nếu Query A đã thiếu series trước join, nguyên nhân nằm ở selector, instrumentation, scrape hoặc time range; không phải join. Nếu A và B đều đúng riêng nhưng kết quả cuối sai, tập trung vào join keys, join type, frame shape và transformation order.

### 4.2. Dùng Query Inspector và panel inspector

Trong Grafana, Query Inspector/Inspect data (tên menu có thể thay đổi theo version) giúp xem query cuối sau khi nội suy variables/macros, datasource, thời gian, step, response và lỗi. Panel inspector có thể cho xem data frames sau query hoặc sau transformations tùy phiên bản.

Lưu ý:

- Query Inspector xác minh request/response của datasource; không phải mọi phiên bản đều hiển thị đầy đủ output của từng transformation.
- Data frame inspector/Inspect data giúp xem fields và rows; nếu UI không cho xem từng bước, tạm tạo panel copy và chỉ bật một transformation mỗi lần.
- Chụp hoặc ghi lại raw query và output frame trước/sau khi ghép, tránh chỉ dựa trên hình vẽ.

### 4.3. Tạo bảng kiểm chứng nhỏ

Trước khi sửa dashboard, ghi một bảng như sau:

| Bước | Số rows/series | Key fields | Có duplicate key? | Ghi chú |
| --- | ---: | --- | --- | --- |
| Query A raw | 3 | service, environment | Không | Đúng kỳ vọng |
| Query B raw | 4 | service, environment | Có | checkout lặp hai lần |
| Join output | 4 | service, environment, owner | Có | checkout bị nhân |
| Sau filter | 3 | service, environment, owner | Không | Chỉ đúng nếu filter có quy tắc hợp lệ |

Đừng xóa duplicate bằng “Remove duplicates” nếu chưa biết bản ghi nào đúng. Một thao tác loại dòng có thể che lỗi upstream hoặc bỏ metadata hợp lệ.

## 5. Chọn join keys đúng

### 5.1. Khóa phải đủ định danh

Giả sử hai nguồn có các trường:

- Query A: `service`, `environment`, `region`, `time`, `error_ratio`.
- Query B: `service`, `environment`, `owner`, `team`.

Nếu service `checkout` tồn tại ở staging và production, join chỉ theo `service` có thể gắn metadata/owner sai môi trường. Khóa tối thiểu nên là `service + environment`; nếu metadata khác theo region thì thêm `region`.

| Key được dùng | Rủi ro |
| --- | --- |
| `service` | Có thể trộn environment/tenant/region |
| `service + environment` | Phù hợp nếu metadata duy nhất theo hai trường này |
| `service + environment + region` | Cần khi ownership/config khác theo vùng |
| `service + environment + time` | Chỉ dùng nếu cả hai nguồn có timestamp tương thích; exact timestamp có thể làm mất match |
| `service + owner` | Sai nếu owner là metadata cần tra cứu chứ không phải định danh của metrics |

### 5.2. Kiểm tra type, case và whitespace

Hai key nhìn giống nhau vẫn có thể không khớp:

- `"checkout"` khác `"Checkout"` nếu phép so khớp phân biệt hoa/thường.
- `"staging"` khác `"staging "` do trailing whitespace.
- Numeric `42` khác string `"42"` tùy datasource/frame conversion.
- `service_name` khác `service`; cần alias/rename có chủ đích.
- Null/empty string không tự động tương đương với key hợp lệ.

Chuẩn hóa key ở datasource/query khi có thể, ví dụ SQL `TRIM(LOWER(service)) AS service`. Không sửa dữ liệu tùy tiện nếu case/space là một phần hợp lệ của định danh.

### 5.3. Mỗi key phải có uniqueness phù hợp với join

Nếu ý định là mỗi service/environment chỉ có một owner record, Query B phải thỏa:

\[
\forall k,\quad n_B(k)\leq1
\]

Nếu Query B có nhiều bản ghi hợp lệ theo thời gian hoặc theo team, mô hình dữ liệu thực tế có thể là one-to-many. Khi đó cần chọn mục tiêu rõ: một owner chính, một dòng mỗi team, hay một record cho mỗi khoảng hiệu lực. Không thể ép thành one-to-one bằng cách ẩn các dòng mà không định nghĩa quy tắc nghiệp vụ.

### 5.4. Đếm duplicate keys trong SQL

Với dimension table:

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS rows_per_key
FROM service_catalog
GROUP BY service, environment
HAVING COUNT(*) > 1
ORDER BY rows_per_key DESC;
~~~

Query này giúp tìm khóa trùng. Nếu bảng có version/effective date, duplicate có thể có chủ đích; cần lọc record hiện hành hoặc áp dụng temporal logic thay vì xóa tùy tiện.

## 6. Hiểu join type và thứ tự transformations

### 6.1. Inner join

Inner join chỉ giữ các key có match ở cả hai phía. Nếu Query A có checkout, inventory, payment nhưng Query B chỉ có checkout và payment, inventory biến mất. Đây là kết quả đúng theo semantics của inner join, nhưng có thể sai với mục tiêu dashboard nếu muốn giữ tất cả metrics.

Dùng inner join khi chỉ muốn hiển thị entities đã có đủ dữ liệu ở mọi nguồn và việc loại entities chưa match là chủ đích.

### 6.2. Outer join

Outer join giữ các hàng không có match ở một phía và điền null cho field thiếu, tùy loại join/frame và Grafana version. Một số lựa chọn UI có thể phân biệt outer join cho tabular và time series. Hãy đọc tên/semantics trong phiên bản Grafana thực tế.

Outer join giúp phát hiện coverage gap, nhưng **không tự tạo giá trị 0**. Row inventory có thể vẫn tồn tại với `owner=null`. Nếu business rule nói không có lỗi phải là 0%, cần tạo giá trị zero một cách rõ ràng từ query/metric, không thay mọi null.

### 6.3. Join by field và time-series alignment

Transformation **Join by field** ghép data frames dựa trên field chọn. Với dữ liệu dạng bảng, join theo khóa định danh thường dễ kiểm soát. Với time series, cần xác định có ghép theo `Time` hay không và các điểm thời gian có cùng evaluation timestamps hay không.

Một số phiên bản/biến thể UI chỉ cho chọn **một field** làm join field. Nếu khóa nghiệp vụ gồm nhiều thành phần như service + environment, không được chỉ chọn service rồi hy vọng Grafana tự hiểu environment. Hãy tạo cùng một composite key ở cả hai nguồn (ví dụ service_env_key từ giá trị đã chuẩn hóa, có delimiter/encoding tránh collision), hoặc thực hiện phép ghép ở SQL/upstream nơi hỗ trợ nhiều cột. Nếu UI phiên bản đang dùng hỗ trợ nhiều join fields, chọn đầy đủ từng field và xác minh output.

Hai query có cùng khoảng 1 giờ nhưng step khác nhau có thể tạo timestamps không trùng. Join theo `Time` exact-match sẽ bỏ các điểm không có khóa thời gian trùng. Nếu mục tiêu là ghép metrics theo service tại cùng một evaluation grid, cấu hình cùng range/step hoặc xử lý resampling/alignment có chủ đích.

Không join theo timestamp chỉ vì hai bảng đều có cột `Time`; xem độ phân giải và ý nghĩa timestamp của từng nguồn.

### 6.4. Join, Merge và các transformation khác

Grafana có nhiều transformation liên quan như Join by field, Merge series/tables, Labels to fields, Organize fields, Filter fields by name, Reduce, Group by. Tên và chi tiết UI có thể thay đổi theo version.

- **Join by field:** kết hợp frames dựa trên field được chọn.
- **Merge series/tables:** hợp nhất các frame/series tương thích theo semantics của transformation; không thay thế một phép join quan hệ tùy ý.
- **Labels to fields:** chuyển labels thành fields, có thể làm thay đổi cấu trúc và cardinality của frame.
- **Group by/Reduce:** gom hoặc rút gọn rows/series; dùng đúng chiều cần giữ.
- **Organize fields:** đổi tên/ẩn/sắp xếp fields; không giải quyết duplicate keys ở nguồn.

Đọc output sau từng transformation; đừng giả định hai thao tác có tên gần nhau cho kết quả giống nhau.

### 6.5. Thứ tự transformations là một phần của logic

Ví dụ thứ tự có thể là:

1. Labels to fields để đưa service/environment ra thành fields.
2. Filter fields để giữ join keys và giá trị cần thiết.
3. Join by field theo composite key service_env_key nếu UI chỉ hỗ trợ một field; nếu hỗ trợ nhiều fields, dùng service + environment.
4. Organize fields để đổi tên và sắp xếp cột.
5. Calculate field để tính tỷ lệ nếu chưa tính ở query.

Nếu Join chạy trước khi `service` được tạo thành field, key không tồn tại. Nếu Filter fields xóa `environment` trước Join, join có thể trộn hai môi trường. Nếu Reduce chạy quá sớm, timestamp/series có thể bị rút thành một row và làm sai mục đích.

## 7. Ví dụ nhân số hàng: một service có hai bản ghi owner

### 7.1. Dữ liệu đầu vào

Query A trả metrics đã tổng hợp theo service/environment tại cùng thời điểm:

| time | service | environment | error_ratio |
| --- | --- | --- | ---: |
| 10:00 | checkout | staging | 0,05 |
| 10:00 | inventory | staging | 0,01 |
| 10:00 | payment | production | 0,02 |

Query B trả metadata service:

| service | environment | owner | team |
| --- | --- | --- | --- |
| checkout | staging | Alice | payments |
| checkout | staging | Bob | platform |
| inventory | staging | Carol | platform |
| payment | production | Dave | commerce |

Query A có 3 rows. Query B có 4 rows. Khi join theo `service + environment`, checkout khớp với hai rows ở B; inventory và payment mỗi service khớp một row.

### 7.2. Output sau join

| service | environment | error_ratio | owner | team |
| --- | --- | ---: | --- | --- |
| checkout | staging | 0,05 | Alice | payments |
| checkout | staging | 0,05 | Bob | platform |
| inventory | staging | 0,01 | Carol | platform |
| payment | production | 0,02 | Dave | commerce |

Output có **4 rows**, không phải 3. Giá trị `error_ratio=0,05` của checkout được lặp lại hai lần vì có hai metadata matches. Nếu một transformation tiếp theo sum `error_ratio` theo environment, kết quả checkout có thể bị tính hai lần. Nếu hiển thị table, người xem có thể tưởng hai service checkout riêng biệt.

### 7.3. Chọn đúng mô hình nghiệp vụ

Trước khi sửa, trả lời câu hỏi: service checkout có thực sự có hai owners cùng hiệu lực hay dữ liệu dimension bị duplicate?

- Nếu mỗi service/environment chỉ có một owner chính, chuẩn hóa Query B để trả một row duy nhất theo quy tắc ownership đã thống nhất.
- Nếu service có nhiều owners hợp lệ, output hai rows có thể là đúng. Nhưng không được cộng lại metric service-level như thể hai rows là hai service; cần hiển thị rõ một metric được liên kết với nhiều owners hoặc phân bổ theo tỷ trọng có quy tắc.
- Nếu owner thay đổi theo thời gian, cần dùng effective dates và chọn record có hiệu lực tại thời điểm metric; không chỉ join theo service/environment.

### 7.4. Chuẩn hóa dimension bằng SQL có quy tắc rõ

Ví dụ chọn record mới nhất theo `updated_at`, với `owner_id` là tie-breaker ổn định:

~~~sql
WITH ranked_owner AS (
  SELECT
    service,
    environment,
    owner,
    team,
    ROW_NUMBER() OVER (
      PARTITION BY service, environment
      ORDER BY updated_at DESC, owner_id ASC
    ) AS rn
  FROM service_catalog
  WHERE is_active = TRUE
)
SELECT
  service,
  environment,
  owner,
  team
FROM ranked_owner
WHERE rn = 1;
~~~

Chỉ dùng cách này nếu quy tắc nghiệp vụ thực sự là “bản ghi active mới nhất là owner chính”. `ROW_NUMBER()` không tự tìm ra record đúng; nó chỉ thực thi quy tắc sắp xếp đã chọn. Nếu dữ liệu có validity period, dùng điều kiện thời gian tương ứng và xử lý trường hợp không có record hiệu lực.

### 7.5. Kiểm tra uniqueness sau chuẩn hóa

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS rows_per_key
FROM (
  SELECT service, environment, owner, team
  FROM service_catalog_current_owner
) AS dimension
GROUP BY service, environment
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là **0 rows** nếu mục tiêu là one-to-one theo service/environment. Nếu còn rows, đừng chuyển sang dashboard chính thức trước khi hiểu duplicate đó có hợp lệ hay không.

## 8. Ví dụ thiếu hàng: inner join loại service không có metadata

### 8.1. Dữ liệu nguồn

Query A có ba metrics rows:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout | staging | 2,0 |
| inventory | staging | 1,2 |
| payment | staging | 0,8 |

Query B có metadata của checkout và payment, nhưng inventory chưa được khai báo:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| payment | staging | Dave |

### 8.2. Kết quả theo join type

| Join type | Số rows | Kết quả |
| --- | ---: | --- |
| Inner | 2 | inventory biến mất |
| Outer join giữ các keys không match theo mode | 3 | inventory còn lại với owner = null |
| Left join A → B trong SQL | 3 | inventory còn lại với owner = null |
| Right join (A RIGHT JOIN B) trong SQL | 2 | Giữ phía metadata B; trong fixture cả hai metadata rows đều có metric match |

Nếu mục tiêu là dashboard health metrics, **giữ tất cả metrics rows** thường hợp lý hơn: metadata thiếu phải được hiển thị như một vấn đề dữ liệu. Nếu mục tiêu là “chỉ service đã được catalog phê duyệt”, inner join có thể là chủ đích. Loại join phải theo câu hỏi dashboard, không chọn chỉ vì output trông gọn.

### 8.3. Không thay null thành chuỗi giả để che coverage gap

Có thể hiển thị `owner = "Unknown"` để người dùng đọc dễ hơn, nhưng cần giữ một dấu hiệu metadata missing hoặc panel coverage riêng. Nếu mọi giá trị null được thay bằng một owner giả rồi không còn cách phát hiện, quy trình catalog sẽ không bao giờ được sửa.

Ví dụ table có thể có field `metadata_status` được tính là `missing` khi owner null. Không dùng `Unknown` như một owner thực trong nguồn dữ liệu.

### 8.4. Missing series của 5xx không nhất thiết là zero

Prometheus chỉ tạo series label set khi instrumentation/exporter đã phát sample. Nếu một service chưa từng có HTTP 5xx, series `code="500"` có thể chưa tồn tại. Query chỉ lọc 5xx sẽ không trả service đó, dù service có traffic bình thường.

Ví dụ query tạo zero 5xx rate cho mọi service có traffic:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      code=~"5.."
    }[5m]
  )
)
or on (environment, service)
(
  0 *
  sum by (environment, service) (
    rate(http_requests_total[5m])
  )
)
~~~

Vế phải tạo giá trị 0 cho các service có traffic mà không có series 5xx; toán tử `or on` giữ các giá trị bên trái khi đã có match. Cách này không tạo service không có traffic và không thay thế kiểm tra scrape health. Điều kiện là hai biểu thức phải mô tả cùng population và label keys đúng với instrumentation.

## 9. PromQL vector matching cũng có thể nhân hoặc loại series

### 9.1. Join toán học giữa vectors

PromQL arithmetic binary operators ghép các samples giữa hai instant vectors theo label matching rules. Mặc định, label sets phải phù hợp theo quy tắc vector matching. Dùng `on(...)` để chỉ định labels so khớp hoặc `ignoring(...)` để bỏ qua một số labels.

Ví dụ tính error ratio:

~~~promql
sum by (environment, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on (environment, service)
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

Cả hai vế aggregate về cùng bộ labels `environment, service`; kết quả là ratio theo từng service/environment. Nếu hai vế aggregate khác keys, phép chia có thể không match hoặc match không như ý.

### 9.2. One-to-many vector matching

Ví dụ gắn owner metadata từ info metric:

~~~promql
sum by (environment, service, instance) (
  rate(http_requests_total[5m])
)
* on (environment, service) group_left(owner)
service_owner_info
~~~

Giả định `service_owner_info` có value 1 và mỗi cặp environment/service chỉ có **một** series metadata. Phía trái giữ label instance nên có thể có nhiều series/pod cho một service; `group_left(owner)` cho phép nhiều series phía trái match với một series phía phải theo khóa, đồng thời mang label owner từ phía phải vào output.

Nếu phía phải có hai `service_owner_info` series cho cùng service/environment (ví dụ owner Alice và Bob), phép toán không còn là many-to-one hợp lệ; Prometheus có thể báo lỗi many-to-many/duplicate matching labels. `group_left` không phải cách khử duplicate. Phải sửa dimension data hoặc thay đổi mô hình biểu diễn.

### 9.3. Các modifier on, ignoring, group_left và group_right

- `on(service, environment)`: chỉ các labels này quyết định match.
- `ignoring(instance)`: bỏ qua label instance khi matching, nhưng các labels còn lại vẫn ảnh hưởng.
- `group_left(...)`: cho phép nhiều series phía trái match với một series phía phải theo khóa.
- `group_right(...)`: cho phép nhiều series phía phải match với một series phía trái theo khóa.

Các group modifiers không cho phép many-to-many arithmetic tùy ý. Thiết kế phải có một phía unique trên join keys. Đọc lỗi PromQL và kiểm tra series counts/labels hai phía khi gặp `many-to-many matching not allowed` hoặc duplicate series.

### 9.4. Đừng aggregate mất key trước khi matching

Nếu muốn so canary/stable, đừng aggregate cả hai thành `sum by(service)` trước khi dùng version label. Nếu muốn tách region, giữ region. Nếu muốn đảm bảo tenant boundary, giữ tenant/cluster theo thiết kế. Một query có ít series hơn nhưng mất dimension điều tra không phải lúc nào cũng tốt hơn.

## 10. Đọc data frames và transformations theo từng bước

### 10.1. Kiểm tra frame shape

Trước khi Join by field, mở inspect data và xác nhận:

- Query A/B trả bao nhiêu frames?
- Tên fields chính xác là gì?
- Join key là field hay chỉ là label metadata?
- Kiểu dữ liệu của key là string, number hay time?
- Một frame có nhiều rows theo timestamp không?
- Có field name trùng nhau ngoài join key không?
- Datasource trả long format hay wide format?

Nếu service vẫn là label trong metadata chứ chưa thành field, dùng transformation phù hợp như Labels to fields hoặc sửa query output. Sau đó xác minh field `service` thực sự tồn tại trước khi chọn làm join key.

### 10.2. Trình tự debug

1. Chạy A, inspect frame A.
2. Chạy B, inspect frame B.
3. Chuyển A/B sang Table view nếu cần nhìn rõ rows/fields.
4. Xác nhận key names, types và uniqueness.
5. Thêm Join by field chỉ với một key trước để quan sát output; sau đó bổ sung environment/region.
6. Ghi số rows và duplicate keys sau join.
7. Thêm Organize fields/Filter fields sau khi logic join đã đúng.
8. Chỉ thêm Reduce/Group by/Calculate field sau khi biết rõ output grain.

Không dùng một transformation khác để “sửa” output join chưa hiểu nguyên nhân. Ví dụ Reduce có thể làm số rows giảm nhưng cũng có thể làm mất timestamp hoặc các nhóm service cần giữ.

### 10.3. Time series có grain khác table metadata

Query A có thể trả nhiều samples mỗi service theo từng evaluation time; Query B chỉ có một row metadata cho service. Nếu join theo service, mỗi timestamp của metrics sẽ nhận metadata tương ứng — đây là one-to-one ở **mỗi time point**, nhưng tổng output rows vẫn nhiều hơn số service. Đừng so số rows của range query với số rows của bảng dimension rồi kết luận nhân dữ liệu.

Nếu metadata thay đổi theo thời gian, cần biết owner/team nào hiệu lực tại timestamp của metrics. Một join đơn giản theo service có thể gắn owner hiện tại cho dữ liệu lịch sử, tạo lịch sử sai. Dùng source hỗ trợ temporal join hoặc đưa logic effective-time vào SQL/query trước khi Grafana nhận frame.

### 10.4. Khi nào nên join ở datasource thay vì Grafana?

Ưu tiên xử lý ở SQL/database hoặc upstream pipeline khi:

- Dimension có version/effective dates và cần temporal join.
- Cần uniqueness constraints hoặc canonical owner.
- Có nhiều bảng lớn, join tốn tài nguyên trong browser.
- Join cần logic nghiệp vụ phức tạp, phân bổ tỷ trọng hoặc xử lý null.
- Kết quả phải tái sử dụng ở nhiều dashboard.

Grafana transformations phù hợp cho ghép nhẹ, có phạm vi và cardinality nhỏ, chủ yếu phục vụ hiển thị. Không dùng browser transformation như một thay thế cho data warehouse/modeling layer.

## 11. Chẩn đoán thiếu chuỗi theo từng nguyên nhân

### 11.1. Label selector không khớp

Kiểm tra các khác biệt thường gặp:

- service so với service_name.
- environment so với env.
- status_code so với code.
- pod so với instance.
- Label có giá trị viết hoa/thường hoặc khoảng trắng.
- Regex variable không match multi-value/All như mong đợi.

Trong Prometheus Explore, chạy query rộng trước rồi thu hẹp dần. Ví dụ:

~~~promql
count by (service, environment) (
  http_requests_total
)
~~~

Sau đó kiểm tra selector chính xác:

~~~promql
count by (service, environment) (
  http_requests_total{
    service="checkout",
    environment="staging"
  }
)
~~~

Nếu query rộng có series nhưng selector cụ thể không có, vấn đề nằm ở tên/giá trị labels hoặc data population. Đừng thêm or vector(0) để che lỗi selector.

### 11.2. Scrape target down hoặc metric chưa được export

Kiểm tra health:

~~~promql
up{job="checkout"}
~~~

- up=1: target scrape thành công ở sample đó.
- up=0: target đã được scrape nhưng scrape thất bại.
- Không có series up: target có thể không được discovery/configure, series đã stale hoặc selector sai.

Có thể dùng:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

để kiểm tra không có sample up trong 5 phút. Cần hiểu scope selector và tenant; kết quả vắng mặt không tự cho biết lý do. So sánh target discovery, Prometheus Targets page, scrape logs và instrumentation.

### 11.3. Range query và instant query khác nhau

Range query trả nhiều evaluation points trong time range; instant query trả kết quả tại một thời điểm đánh giá. Nếu Query A là range nhưng Query B là instant, join có thể không có grain tương thích. Kiểm tra query type/mode trong editor và output frames.

Nếu cần một bảng metadata hiện tại ghép vào nhiều điểm metrics lịch sử, nên giữ metadata ở grain một row mỗi key và xác định cách Grafana transformation broadcast/joins frame theo version; nếu behavior không rõ, thực hiện join ở datasource có semantics xác định.

### 11.4. Step, scrape interval và lookback

Hai Prometheus queries có cùng start/end nhưng step khác nhau có thể tạo timestamps khác nhau. Ví dụ A có điểm mỗi 15s, B có điểm mỗi 30s; join exact theo Time có thể chỉ match một phần. Scrape interval 15s cũng không bảo đảm mọi target luôn có sample ở cùng timestamp vì scrape scheduling và ingestion jitter.

Kiểm tra:

- Start/end tuyệt đối của query.
- Step/min interval/max data points.
- Scrape interval và scrape gaps.
- Range selector như [5m].
- Lookback/staleness behavior của Prometheus.
- Timestamp fields được Grafana nhận và chuyển đổi.

Đừng sửa bằng cách bỏ Time khỏi join nếu mục tiêu là ghép theo từng thời điểm; việc đó có thể tạo many-to-many rows giữa mọi timestamps của cùng service.

### 11.5. Variables và filters có thể loại series

Một biến dashboard service có thể ở trạng thái All, multi-value hoặc không có lựa chọn. Kiểm tra query cuối sau nội suy trong Query Inspector; so sánh với query chạy thủ công. Xác minh :regex, escaping và selector có tương thích datasource không.

Filter transformation cũng có thể loại rows sau join: Filter by value, Filter fields, Organize fields hoặc Reduce. Tạm tắt từng filter và ghi row counts. Nếu raw data đủ nhưng sau filter mất hàng, điều chỉnh predicate/field mapping thay vì sửa query nguồn.

## 12. Kiểm tra cardinality và số hàng bằng số liệu

### 12.1. Tính số hàng dự kiến trước khi join

Với join theo key K, số rows dự kiến là:

\[
N_{\text{join}} =
\sum_{k\in K_{\text{matched}}}
n_A(k)\times n_B(k)
\]

Với left outer join giữ tất cả A, số rows là:

\[
N_{\text{left}} =
\sum_{k\in K_A}
n_A(k)\times
\begin{cases}
n_B(k), & n_B(k)>0\\
1, & n_B(k)=0
\end{cases}
\]

Công thức giả định join equality theo key đã chuẩn hóa, không xét thêm temporal range condition. Nếu mỗi key phía B duy nhất, số rows left join bằng số rows A. Nếu B duplicate, A có thể bị nhân.

### 12.2. Đếm series metadata trùng trong Prometheus

Với info metric service_owner_info, kiểm tra:

~~~promql
count by (environment, service) (
  service_owner_info
) > 1
~~~

Mọi output series có giá trị lớn hơn 1 chỉ ra nhiều info series cho cùng environment/service. Xem label sets chi tiết để biết duplicate đến từ owner, team, source hoặc version nào. Nếu info metric được scrape từ nhiều replicas, duplicate có thể do label instance khác nhau; cần xác định replica labels có cần loại trước khi dùng làm dimension.

### 12.3. Đếm key trùng trong SQL

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS matches
FROM service_catalog
WHERE is_active = TRUE
GROUP BY service, environment
ORDER BY matches DESC;
~~~

Đối chiếu với ý định dữ liệu:

- One-to-one: mọi key cần match có matches = 1.
- Optional metadata: có thể không có row cho một số key, nhưng không được có duplicate ngoài ý muốn.
- One-to-many hợp lệ: giữ nhiều rows và định nghĩa cách hiển thị/aggregate; không sum metrics bị lặp.

### 12.4. Kiểm tra row multiplication ở Grafana

Trước join, ghi counts:

- A rows = 3.
- B rows = 4.
- Distinct keys A = 3.
- Distinct keys B = 3.
- B duplicate keys = 1 (checkout/staging).
- Output rows = 4.

Sau khi chuẩn hóa B thành một row cho mỗi key, output dự kiến = 3. Nếu output vẫn lớn hơn 3, xem thêm duplicate ở A, key bị thiếu, frame có nhiều timestamps hoặc transformation khác tạo thêm rows.

## 13. Bài thực hành A — tìm nguyên nhân nhân số hàng

### 13.1. Fixture đầu vào

Query A:

| service | environment | error_ratio |
| --- | --- | ---: |
| checkout | staging | 0,05 |
| inventory | staging | 0,01 |
| payment | production | 0,02 |

Query B:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| checkout | staging | Bob |
| inventory | staging | Carol |
| payment | production | Dave |

Join theo service + environment.

### 13.2. Câu hỏi

1. Query A có bao nhiêu rows? Query B có bao nhiêu rows?
2. Key nào bị duplicate ở B?
3. Output join có bao nhiêu rows?
4. Vì sao error ratio checkout xuất hiện hai lần?
5. Nếu dùng sum(error_ratio) sau join, kết quả checkout có thể sai thế nào?
6. Cách nào đúng nếu business chỉ có một owner chính?
7. Cách nào đúng nếu cả Alice và Bob đều là owner hợp lệ?
8. Vì sao join chỉ theo service có thể gắn sai environment?

### 13.3. Đáp án gợi ý

- A có 3 rows; B có 4 rows.
- checkout/staging có 2 matches ở B.
- Output có 4 rows: checkout xuất hiện 2 lần, inventory 1, payment 1.
- Metric checkout bị lặp vì một row A khớp hai rows B.
- Nếu sum metric sau join, checkout có thể bị tính gấp đôi.
- Nếu một owner chính, chuẩn hóa dimension bằng quy tắc nghiệp vụ và đảm bảo uniqueness trước join.
- Nếu nhiều owner hợp lệ, giữ hai liên kết nhưng không cộng metric service-level như hai service; có thể dùng related view hoặc phân bổ theo tỷ trọng được định nghĩa.
- Join chỉ theo service có thể ghép staging với production khi cùng tên service tồn tại ở cả hai môi trường.

**Tiêu chí đạt:** tính đúng số rows, xác định duplicate key và đề xuất sửa đúng tầng mà không xóa dữ liệu hợp lệ.

## 14. Bài thực hành B — tìm nguyên nhân thiếu chuỗi sau join

### 14.1. Fixture đầu vào

Query A metrics:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout | staging | 2,0 |
| inventory | staging | 1,2 |
| payment | staging | 0,8 |

Query B metadata:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| payment | staging | Dave |

Grafana transformation đang dùng Inner join theo service + environment.

### 14.2. Câu hỏi

1. Vì sao inventory biến mất?
2. Inner join trả bao nhiêu rows?
3. Outer/left join giữ tất cả metrics sẽ trả bao nhiêu rows?
4. Giá trị owner của inventory sẽ là gì sau outer join?
5. Có nên đổi null thành 0 không?
6. Nếu inventory có traffic nhưng không có series 5xx, nên tạo 0 error ratio thế nào?
7. Nếu Query A và B có Time fields với step khác nhau, cần kiểm tra gì?

### 14.3. Đáp án gợi ý

- Inventory không có metadata match ở B nên bị Inner join loại.
- Inner join trả 2 rows.
- Left/outer giữ tất cả A trả 3 rows.
- Inventory có owner=null hoặc missing field tùy frame/join behavior.
- Không đổi owner null thành số 0; đó là hai kiểu dữ liệu và hai ý nghĩa khác nhau. Có thể hiển thị Unknown kèm metadata status missing.
- Với 5xx, dùng numerator-or-zero vector chỉ cho service có traffic như ví dụ phần 8.4; không tạo series cho service không có traffic.
- So query range, step, timestamp type, scrape interval và alignment; không bỏ Time khỏi join nếu cần match theo từng evaluation point.

**Tiêu chí đạt:** giải thích đúng semantics inner/outer, phân biệt null với zero và không che mất lỗi metadata.

## 15. Ma trận test cases và tiêu chí nghiệm thu

| ID | Test | Kết quả mong đợi | PASS khi |
| --- | --- | --- | --- |
| JOIN-01 | Chạy Query A độc lập | Đúng số series/rows và keys | Có raw evidence |
| JOIN-02 | Chạy Query B độc lập | Đúng số rows và keys | Có raw evidence |
| JOIN-03 | Inner join với một key thiếu | Key không match bị loại | Hành vi được hiểu và chủ đích |
| JOIN-04 | Outer join với một key thiếu | Row còn lại, field không match null | Không biến null thành zero |
| JOIN-05 | One-to-many join | Row count khớp công thức cardinality | Không cộng metric bị lặp |
| JOIN-06 | Duplicate dimension key | Phát hiện key có count > 1 | Có quy tắc canonical/one-to-many |
| JOIN-07 | Thiếu environment trong join key | Test phát hiện cross-environment match | Thêm key đầy đủ |
| JOIN-08 | Key type mismatch | String/number được nhận diện | Chuẩn hóa type có chủ đích |
| JOIN-09 | Case/whitespace mismatch | Không match sai | Có canonical key |
| JOIN-10 | Time step khác nhau | Mismatch timestamp được phát hiện | Cùng grid hoặc temporal logic rõ |
| JOIN-11 | Range vs instant | Frame grain khác được phát hiện | Query modes tương thích |
| JOIN-12 | Prometheus 5xx series absent | Phân biệt no series và 0 error | Zero chỉ tạo khi có traffic |
| JOIN-13 | Scrape target down | up=0 hoặc missing được phát hiện | Không hiển thị như zero khỏe mạnh |
| JOIN-14 | Transformation order | Output mỗi bước được xác minh | Key còn tồn tại tới Join |
| JOIN-15 | Variables/All/multi-value | Query cuối đúng selector | Query Inspector evidence |
| JOIN-16 | PromQL vector matching | Không có duplicate many-to-many | Labels/uniqueness đúng |
| JOIN-17 | Multi-tenant/region | Không ghép chéo scope | Giữ boundary keys |
| JOIN-18 | Final table/series count | Số rows/series khớp expected | Không nhân hoặc thiếu ngoài ý muốn |

**PASS** khi raw queries đúng, join keys đủ và đúng kiểu, uniqueness phù hợp cardinality, row count khớp expected, missing/null/zero được diễn giải rõ và output cuối có thể tái hiện.

**FAIL** nếu dashboard chỉ đúng về hình thức nhưng mất service, nhân metric, ghép nhầm environment hoặc biến dữ liệu thiếu thành zero mà không có kiểm soát.

**NOT TESTED** nếu chỉ xem cấu hình mà chưa chạy query/fixture hoặc không có datasource runtime.

## 16. Bảng khắc phục nhanh

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Service biến mất | Inner join hoặc key không khớp | Inspect A/B; thử outer để xác nhận missing key |
| Hàng nhân gấp đôi | Một key B có hai matches | Đếm duplicate keys, chuẩn hóa dimension |
| Ghép staging với production | Join chỉ theo service | Thêm environment/tenant/region |
| Field owner null | Không có metadata match | Kiểm tra catalog coverage, giữ missing status |
| Time series đứt đoạn | Timestamp/step khác nhau | So time grid, range và alignment |
| Join không thấy key | Label chưa thành field | Labels to fields hoặc sửa query output |
| Join ra số rows rất lớn | Many-to-many/cardinality cao | Ước lượng nA×nB, xử lý ở datasource |
| PromQL báo many-to-many | Vector matching không có phía unique | Chuẩn hóa info series và grouping |
| 5xx panel thiếu service không lỗi | Series 5xx chưa từng được tạo | Dùng zero fallback có điều kiện theo traffic |
| Panel hiển thị 0 khi scrape down | No Data bị thay bằng zero | Tách up/telemetry health và missing behavior |
| Metadata lịch sử sai | Join owner hiện tại vào metrics quá khứ | Dùng effective time/temporal join |
| Kết quả sai sau Filter/Reduce | Transformation order/fields bị mất | Tắt từng bước, inspect output |
| Chỉ lỗi khi All selected | Regex interpolation/selector quá rộng | Query Inspector và kiểm tra formatter |
| Explore đúng, panel sai | Dashboard có transformations khác | So panel query/options và frame output |

## 17. Checklist trước khi phát hành panel có phép ghép

- [ ] Đã chạy từng query độc lập và lưu raw evidence.
- [ ] Đã xác định grain của mỗi nguồn: một row mỗi service, mỗi timestamp, mỗi pod hay mỗi owner.
- [ ] Join keys đủ phân biệt service, environment, region/tenant khi cần.
- [ ] Key fields cùng tên/kiểu/canonical format.
- [ ] Uniqueness phía one-side được kiểm tra bằng count/grouping.
- [ ] One-to-many được coi là chủ đích hoặc đã chuẩn hóa bằng quy tắc nghiệp vụ.
- [ ] Đã tính trước row count bằng cardinality của hai phía.
- [ ] Join type inner/outer được chọn theo câu hỏi dashboard.
- [ ] Missing field/null/zero/No Data/stale được phân biệt.
- [ ] Time range, query mode, step và timestamp alignment phù hợp.
- [ ] Transformation order giữ join keys tới bước Join.
- [ ] Không dùng Reduce/Group by để che duplicate trước khi hiểu nguyên nhân.
- [ ] PromQL vector matching giữ đúng labels và có phía unique khi dùng group modifiers.
- [ ] Counter rate được tính per series trước khi aggregate.
- [ ] Missing 5xx series chỉ được zero-fill khi denominator/traffic có tồn tại.
- [ ] Environment/tenant boundaries không bị trộn.
- [ ] Loki/Tempo links và correlation IDs không bị mất khi thay đổi frame.
- [ ] Query Inspector/panel inspector đã xác minh query và frame output.
- [ ] Test cases JOIN-01 đến JOIN-18 có kết quả và evidence.
- [ ] Dashboard có thông báo rõ khi metadata coverage hoặc telemetry thiếu.

**Kết luận:** Khi Grafana thiếu chuỗi hoặc nhân số hàng sau phép ghép, hãy kiểm tra từng nguồn trước, xác định grain và uniqueness của join keys, rồi xem output sau từng transformation. **Inner join loại key không match; one-to-many join nhân rows theo số matches; time-series join có thể mất điểm khi timestamp không trùng.** Chỉ chấp nhận dashboard khi số rows/series, labels, thời gian và giá trị cuối cùng khớp với kết quả đã biết.

## 18. Tài liệu tham khảo chính thức

- Grafana — Transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Join by field transformation: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/
- Grafana — Data frames: https://grafana.com/developers/plugin-tools/key-concepts/data-frames
- Grafana — Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-inspector/
- Prometheus — Querying basics and data model: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Operators and vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Instrumentation and metric naming: https://prometheus.io/docs/practices/naming/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/

Tên transformation, data-frame shape và inspector UI có thể thay đổi theo Grafana version và datasource plugin. Kiểm tra tài liệu của đúng phiên bản đang triển khai và xác minh output thực tế. Các bảng/giá trị trong bài là fixture minh họa; bài STEP 4 chưa chứng minh dashboard runtime đã PASS và chưa thực hiện vòng Content QA chuyên môn của STEP 6 NEW.
