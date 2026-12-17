# Dùng ROW_NUMBER để chọn bản ghi mới nhất khi một khách có nhiều bản cập nhật

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **grain** của bảng lịch sử cập nhật và giải thích vì sao một khách hàng có thể xuất hiện nhiều dòng hợp lệ.
2. Dùng **ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)** để chọn đúng một bản ghi mới nhất cho mỗi khách hàng.
3. Thiết kế thứ tự sắp xếp **có quy tắc phá hòa (tie-breaker)**, tránh lựa chọn không ổn định khi các bản ghi cùng thời điểm cập nhật.
4. Phân biệt chọn **trạng thái mới nhất**, **bản cập nhật mới nhất thỏa điều kiện**, **trạng thái tại một thời điểm trong quá khứ** và **trạng thái đã biết tại thời điểm báo cáo**.
5. Kiểm tra tính duy nhất sau khi chọn bản ghi, tránh nhân bản KPI khi JOIN và nhận diện các giới hạn về dữ liệu đến muộn, thiếu timestamp hoặc sai phiên bản.

Trong module **DATA_ANALYTICS**, việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích thường đòi hỏi xác định chính xác trạng thái khách hàng: ai đang hoạt động, thuộc phân khúc nào, đã nâng hạng khi nào, hoặc đang có thuộc tính gì tại kỳ báo cáo. Python hoặc R có thể dùng để khám phá, kiểm định giả thuyết, phân khúc và dự báo; tuy nhiên, nếu dữ liệu SQL đầu vào có **nhiều bản cập nhật cho cùng một khách** mà không xử lý đúng grain, một khách có thể bị đếm nhiều lần hoặc mang nhầm trạng thái cũ. Bài thuộc phần **SQL cho phân tích** tập trung vào kỹ thuật ROW_NUMBER và cách áp dụng có kiểm soát.

## 1. Vì sao một khách hàng có nhiều dòng?

Giả sử hệ thống ghi một dòng mỗi khi hồ sơ khách thay đổi:

- Ngày 01, khách C01 đăng ký với hạng silver.
- Ngày 03, khách được nâng lên gold.
- Cũng ngày 03, khách chuyển từ active sang inactive.

Nếu hệ thống giữ lịch sử, bảng có **ba bản ghi của C01**, và điều đó **không có nghĩa là dữ liệu bị trùng sai**. Một dòng ở đây đại diện cho **một bản cập nhật**, không phải **một khách hàng hiện tại**.

| Tập dữ liệu | Grain: một dòng là gì? | Khóa logic ví dụ |
| --- | --- | --- |
| customer_updates | Một bản cập nhật của một khách | update_id hoặc (customer_id, version) theo hợp đồng nguồn |
| customers_latest | Trạng thái mới nhất được chọn của một khách | customer_id |
| customer_daily_updates | Một bản cập nhật của một khách trong một ngày | update_id, kèm ngày báo cáo |
| customer_daily_latest | Bản cập nhật cuối cùng của khách **trong ngày có cập nhật** | (customer_id, update_date) |

Với câu hỏi **“Có bao nhiêu khách đang active?”**, chúng ta thường cần một dòng đại diện cho **trạng thái mới nhất của mỗi khách** rồi mới đếm. Trái lại, với câu hỏi **“Có bao nhiêu lượt đổi trạng thái?”**, cần giữ tất cả sự kiện cập nhật.

Hai mục đích sử dụng tạo hai grain khác nhau; không nên xóa lịch sử chỉ vì một customer_id xuất hiện nhiều lần.

## 2. Bộ dữ liệu giả định xuyên suốt

Giả sử bảng **customer_updates** lưu các bản cập nhật hồ sơ từ một nguồn có quy tắc:

- **update_id** duy nhất cho mỗi bản cập nhật.
- **customer_id** xác định khách.
- **updated_at** là thời điểm cập nhật có hiệu lực theo nguồn, kiểu timestamp có múi giờ.
- **version** tăng theo các lần cập nhật của **từng khách**. Trong trường hợp cùng updated_at, version lớn hơn được xem là bản mới hơn.
- **ingested_at** là thời điểm kho phân tích nhận bản ghi.
- **status** và **tier** là trạng thái/hạng khách **sau** bản cập nhật.

Trong ví dụ, mọi thời gian hiển thị theo giờ Việt Nam (+07:00), dữ liệu hoàn toàn **giả định phục vụ học tập**:

| update_id | customer_id | updated_at (+07) | version | status | tier | ingested_at (+07) |
| --- | --- | --- | ---: | --- | --- | --- |
| U101 | C01 | 01/11/2026 09:00 | 1 | active | silver | 01/11 09:01 |
| U102 | C01 | 03/11/2026 10:00 | 2 | active | gold | 03/11 10:01 |
| U103 | C01 | 03/11/2026 10:00 | 3 | inactive | gold | 03/11 10:04 |
| U201 | C02 | 02/11/2026 08:00 | 1 | active | bronze | 02/11 08:02 |
| U202 | C02 | 04/11/2026 11:00 | 2 | inactive | bronze | 04/11 11:05 |
| U301 | C03 | 02/11/2026 13:00 | 1 | active | silver | 02/11 13:01 |
| U302 | C03 | 05/11/2026 08:00 | 2 | active | gold | **06/11 09:00** |
| U401 | C04 | 04/11/2026 12:00 | 1 | active | bronze | 04/11 12:01 |

Trong bảng:

1. **C01** có hai bản ghi **cùng updated_at** nhưng version khác nhau. Chỉ sắp xếp theo updated_at sẽ không chọn được một bản ghi mới nhất **một cách xác định**.
2. **C02** đã chuyển từ active sang inactive. Chọn bản active mới nhất sẽ **không** phản ánh trạng thái hiện tại.
3. **C03** có bản cập nhật U302 phát sinh ngày 05 nhưng đến kho **ngày 06**. Bản mới nhất theo thời gian nghiệp vụ khác với bản đã có sẵn trong kho ở cuối ngày 05.
4. **C04** chỉ có một bản cập nhật, nhưng vẫn phải có mặt trong kết quả chọn mới nhất.

### 2.1. Tạo bảng mẫu trong PostgreSQL

Các truy vấn của bài sử dụng **PostgreSQL**. Có thể chạy riêng đoạn dưới trong một phiên làm việc để tạo bảng tạm và chèn dữ liệu giả định. Nếu đang dùng một bảng có thật, chỉ cần đối chiếu các tên cột và hợp đồng nguồn, không cần tạo bảng.

~~~sql
CREATE TEMP TABLE customer_updates (
    update_id   TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL,
    version     INTEGER NOT NULL,
    status      TEXT NOT NULL,
    tier        TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    CHECK (version > 0)
);

INSERT INTO customer_updates
    (update_id, customer_id, updated_at, version,
     status, tier, ingested_at)
VALUES
    ('U101', 'C01', '2026-11-01 09:00:00+07', 1,
     'active', 'silver', '2026-11-01 09:01:00+07'),
    ('U102', 'C01', '2026-11-03 10:00:00+07', 2,
     'active', 'gold', '2026-11-03 10:01:00+07'),
    ('U103', 'C01', '2026-11-03 10:00:00+07', 3,
     'inactive', 'gold', '2026-11-03 10:04:00+07'),
    ('U201', 'C02', '2026-11-02 08:00:00+07', 1,
     'active', 'bronze', '2026-11-02 08:02:00+07'),
    ('U202', 'C02', '2026-11-04 11:00:00+07', 2,
     'inactive', 'bronze', '2026-11-04 11:05:00+07'),
    ('U301', 'C03', '2026-11-02 13:00:00+07', 1,
     'active', 'silver', '2026-11-02 13:01:00+07'),
    ('U302', 'C03', '2026-11-05 08:00:00+07', 2,
     'active', 'gold', '2026-11-06 09:00:00+07'),
    ('U401', 'C04', '2026-11-04 12:00:00+07', 1,
     'active', 'bronze', '2026-11-04 12:01:00+07');
~~~

Đây là bảng **lịch sử cập nhật**. Không nên tạo ràng buộc UNIQUE(customer_id) trên bảng này vì một khách có thể có nhiều bản cập nhật hợp lệ. Với hợp đồng cụ thể của ví dụ, có thể kiểm tra thêm tính duy nhất của **(customer_id, version)**.

## 3. ROW_NUMBER hoạt động như thế nào?

**ROW_NUMBER()** là một **window function (hàm cửa sổ)** đánh số 1, 2, 3, ... cho từng dòng trong một nhóm theo thứ tự đã chỉ định:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY updated_at DESC, version DESC
)
~~~

- **PARTITION BY customer_id**: chia các dòng thành các nhóm độc lập, mỗi nhóm ứng với một khách.
- **ORDER BY updated_at DESC**: ưu tiên cập nhật có thời điểm mới hơn.
- **version DESC**: khi thời điểm bằng nhau, dùng version lớn hơn làm bản mới hơn, **nếu nguồn bảo đảm** ý nghĩa của version.
- **ROW_NUMBER()**: đánh số bắt đầu từ 1 trong mỗi nhóm.

Để tăng tính xác định khi có trường trùng, ta dùng thứ tự đầy đủ hơn:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY
        updated_at DESC NULLS LAST,
        version DESC NULLS LAST,
        ingested_at DESC NULLS LAST,
        update_id DESC
)
~~~

**update_id** là khóa duy nhất, dùng làm tie-breaker **kỹ thuật cuối cùng** để thứ tự ổn định khi tất cả tiêu chí trước vẫn bằng nhau. Không được giả định chuỗi update_id lớn hơn chắc chắn là cập nhật **đúng nghiệp vụ** nếu nguồn không quy định như vậy. Nếu hai bản ghi mâu thuẫn mà không có cột đủ căn cứ để phân định, phải **đánh dấu dữ liệu mơ hồ**, điều tra nguồn hoặc sửa hợp đồng cập nhật, không che giấu bằng một phép sắp xếp tùy ý.

Thứ tự ưu tiên giữa **updated_at**, **version** và **ingested_at** phải phù hợp với nguồn. Ví dụ trên giả định **updated_at** quyết định thời gian hiệu lực và **version** giải quyết cập nhật đồng thời. Nếu nguồn có **version là trình tự tuyệt đối đáng tin** nhưng đồng hồ phát sự kiện bị lệch, có thể ưu tiên version trước updated_at — đây là **một quy tắc nghiệp vụ khác** cần được công bố rõ.

### 3.1. Xem số thứ tự của từng bản cập nhật

~~~sql
SELECT
    customer_id,
    update_id,
    updated_at,
    version,
    status,
    tier,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY
            updated_at DESC NULLS LAST,
            version DESC NULLS LAST,
            ingested_at DESC NULLS LAST,
            update_id DESC
    ) AS rn
FROM customer_updates
ORDER BY customer_id, rn;
~~~

Đối với dữ liệu ví dụ:

| customer_id | update_id | status | tier | rn |
| --- | --- | --- | --- | ---: |
| C01 | U103 | inactive | gold | 1 |
| C01 | U102 | active | gold | 2 |
| C01 | U101 | active | silver | 3 |
| C02 | U202 | inactive | bronze | 1 |
| C02 | U201 | active | bronze | 2 |
| C03 | U302 | active | gold | 1 |
| C03 | U301 | active | silver | 2 |
| C04 | U401 | active | bronze | 1 |

Chú ý rằng **rn = 1** luôn được tạo **cho mỗi customer_id** khi nhóm đó có ít nhất một dòng. Với C01, U103 đứng trước U102 mặc dù cùng updated_at, nhờ version = 3 lớn hơn version = 2.

## 4. Lấy một bản ghi mới nhất cho mỗi khách

Trong PostgreSQL, không thể dùng trực tiếp alias rn trong WHERE của **cùng cấp SELECT**, bởi lọc WHERE diễn ra về mặt logic trước khi tính window function. Cách phổ biến là đặt hàm cửa sổ trong **CTE** hoặc truy vấn con rồi lọc ở cấp ngoài:

~~~sql
WITH ranked AS (
    SELECT
        u.*,
        ROW_NUMBER() OVER (
            PARTITION BY u.customer_id
            ORDER BY
                u.updated_at DESC NULLS LAST,
                u.version DESC NULLS LAST,
                u.ingested_at DESC NULLS LAST,
                u.update_id DESC
        ) AS rn
    FROM customer_updates AS u
)
SELECT
    customer_id,
    update_id,
    updated_at,
    version,
    status,
    tier
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
~~~

Kết quả có **đúng một dòng trên mỗi khách có bản cập nhật**:

| customer_id | update_id mới nhất | version | status hiện tại theo quy tắc | tier |
| --- | --- | ---: | --- | --- |
| C01 | U103 | 3 | inactive | gold |
| C02 | U202 | 2 | inactive | bronze |
| C03 | U302 | 2 | active | gold |
| C04 | U401 | 1 | active | bronze |

Trong ví dụ, có **4 khách** với lịch sử cập nhật và **2 khách active**, nên tỷ lệ active trong tập khách được quan sát là **2/4 = 50%**. Đây không tự động là tỷ lệ khách active của toàn doanh nghiệp nếu còn khách **không xuất hiện trong bảng lịch sử** hoặc các khách bị loại khỏi nguồn.

### 4.1. Kiểm tra số dòng và khóa sau khi lấy bản mới nhất

~~~sql
WITH ranked AS (
    SELECT
        u.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                updated_at DESC NULLS LAST,
                version DESC NULLS LAST,
                ingested_at DESC NULLS LAST,
                update_id DESC
        ) AS rn
    FROM customer_updates AS u
),
latest AS (
    SELECT * FROM ranked WHERE rn = 1
)
SELECT
    COUNT(*) AS latest_rows,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    COUNT(*) FILTER (WHERE status = 'active') AS active_customers
FROM latest;
~~~

Kết quả minh họa: **latest_rows = 4**, **distinct_customers = 4**, **active_customers = 2**. Điều kiện COUNT(*) = COUNT(DISTINCT customer_id) cho thấy kết quả hiện tại không trùng customer_id (khi khóa không null), nhưng **không chứng minh** đủ mọi khách hàng kỳ vọng. Muốn kiểm tra **coverage**, cần đối chiếu tập khách với danh sách khách gốc có độ tin cậy phù hợp.

## 5. Lọc trạng thái trước hay sau ROW_NUMBER làm thay đổi câu hỏi

Đây là một trong những lỗi phổ biến nhất.

### 5.1. Sai nếu mục tiêu là “khách hiện đang active”

~~~sql
-- CÂU HỎI TRỞ THÀNH "bản active mới nhất của mỗi khách",
-- không phải "bản mới nhất của khách rồi kiểm tra active".
WITH ranked_active AS (
    SELECT
        u.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC, version DESC,
                     ingested_at DESC, update_id DESC
        ) AS rn
    FROM customer_updates AS u
    WHERE status = 'active'
)
SELECT customer_id, update_id, status
FROM ranked_active
WHERE rn = 1;
~~~

Truy vấn trên **loại bỏ bản inactive trước khi xếp hạng**. Vì vậy:

- C01 bị coi là active theo U102, mặc dù bản mới nhất U103 là inactive.
- C02 bị coi là active theo U201, mặc dù bản mới nhất U202 là inactive.
- C03 và C04 cũng có bản active.

Kết quả là **4 khách có một bản active trong lịch sử**, nhưng **không phải 4 khách đang active**.

### 5.2. Đúng cho câu hỏi “khách có trạng thái mới nhất là active”

~~~sql
WITH ranked AS (
    SELECT
        u.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC NULLS LAST,
                     version DESC NULLS LAST,
                     ingested_at DESC NULLS LAST,
                     update_id DESC
        ) AS rn
    FROM customer_updates AS u
)
SELECT customer_id, update_id, status, tier
FROM ranked
WHERE rn = 1
  AND status = 'active'
ORDER BY customer_id;
~~~

Kết quả đúng trong ví dụ: **C03 (U302)** và **C04 (U401)**. Đầu tiên chọn **trạng thái cuối cùng**, sau đó mới lọc **điều kiện của trạng thái cuối**.

**Lưu ý quan trọng:** Truy vấn ở mục 5.1 không sai cú pháp, và cũng không sai về logic **nếu** câu hỏi thực sự là “lần gần nhất mỗi khách từng active là khi nào?”. Nó chỉ sai khi dùng để đại diện cho **trạng thái hiện tại**. Vì vậy, vị trí của WHERE phải xuất phát từ định nghĩa KPI.

## 6. “Mới nhất” tính đến thời điểm nào?

Trong phân tích thời gian, có ít nhất ba câu hỏi khác nhau:

1. **Hiện tại theo tất cả dữ liệu đã nhận:** bản có thời điểm hiệu lực mới nhất trong dữ liệu có sẵn.
2. **Trạng thái tại thời điểm nghiệp vụ T:** chọn bản cập nhật có hiệu lực **trước hoặc tại T** theo nguồn, kể cả dữ liệu đến trễ mà về sau mới biết.
3. **Trạng thái đã biết tại thời điểm báo cáo T:** chỉ dùng những cập nhật đã **được nạp vào kho đến T**, đồng thời có hiệu lực trước T.

Không phân biệt ba câu hỏi có thể gây **rò rỉ thông tin tương lai (look-ahead bias)** khi nghiên cứu lịch sử, đánh giá chiến dịch hoặc tạo đặc trưng cho mô hình dự báo.

### 6.1. Chọn trạng thái nghiệp vụ tại cuối ngày 05/11/2026

Quy tắc: chỉ xét bản cập nhật có **updated_at trước 00:00 ngày 06/11 (+07)**; sau đó xếp hạng trong từng khách.

~~~sql
WITH eligible AS (
    SELECT *
    FROM customer_updates
    WHERE updated_at < TIMESTAMPTZ '2026-11-06 00:00:00+07'
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC, version DESC,
                     ingested_at DESC, update_id DESC
        ) AS rn
    FROM eligible AS e
)
SELECT customer_id, update_id, status, tier
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
~~~

Nếu chạy **sau khi** đã nhận đầy đủ dữ liệu lịch sử ở ví dụ, kết quả cho C03 là **U302 (gold)** vì bản cập nhật có hiệu lực từ sáng ngày 05, dù kho chỉ nhận bản ghi ngày 06. Đây là **góc nhìn nghiệp vụ hồi tố**.

### 6.2. Chọn trạng thái đã được biết tại cuối ngày 05/11/2026

Nếu phải tái tạo chính xác **báo cáo đã có thể xuất ra lúc cuối ngày 05**, cần thêm điều kiện **ingested_at trước ngày 06**:

~~~sql
WITH eligible AS (
    SELECT *
    FROM customer_updates
    WHERE updated_at <  TIMESTAMPTZ '2026-11-06 00:00:00+07'
      AND ingested_at < TIMESTAMPTZ '2026-11-06 00:00:00+07'
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC, version DESC,
                     ingested_at DESC, update_id DESC
        ) AS rn
    FROM eligible AS e
)
SELECT customer_id, update_id, status, tier
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
~~~

Khác biệt nằm ở **C03**:

| Góc nhìn tại cuối 05/11 | Bản C03 được chọn | Tier |
| --- | --- | --- |
| Theo thời gian nghiệp vụ, sử dụng dữ liệu đã biết sau khi backfill | U302 | gold |
| Theo những gì kho đã thực sự nhận trước cuối 05/11 | U301 | silver |

Vì U302 có **updated_at 05/11 08:00** nhưng **ingested_at 06/11 09:00**, truy vấn “đã biết tại T” không được phép nhìn thấy U302.

Điều này đặc biệt quan trọng khi tạo dữ liệu để **dự báo tại thời điểm T**: dùng một trường mà tại T hệ thống chưa nhận được có thể làm đánh giá mô hình trở nên quá lạc quan.

**Giới hạn của mô hình ví dụ:** updated_at được giả định là thời điểm bản cập nhật **có hiệu lực**. Nếu hệ thống lưu thời gian **ghi sửa bản ghi** chứ không phải thời điểm hiệu lực của trạng thái, cần thêm các trường như **effective_from/effective_to** và lịch sử bất biến mới có thể tái tạo trạng thái “tại T”. Với một bảng chỉ chứa snapshot hiện tại, không thể tự suy ra mọi trạng thái quá khứ.

## 7. Các trường hợp biên khi chọn bản ghi mới nhất

### 7.1. Trùng timestamp không có nghĩa hai dòng tương đương

C01 có U102 và U103 cùng updated_at. Nếu chỉ dùng:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY updated_at DESC
)
~~~

thì máy chủ có thể chọn một trong hai bản cho rn = 1 mà **không có bảo đảm ổn định về mặt nghiệp vụ**. Việc thứ tự hiển thị trông ổn định ở một lần chạy không biến kết quả thành có tính xác định. Phải kiểm tra nguồn nào giữ **version**, sequence hoặc event_id có thứ tự nghiệp vụ tin cậy.

Có thể tìm các nhóm trùng thời gian bằng:

~~~sql
SELECT
    customer_id,
    updated_at,
    COUNT(*) AS rows_at_same_time
FROM customer_updates
GROUP BY customer_id, updated_at
HAVING COUNT(*) > 1
ORDER BY customer_id, updated_at;
~~~

Trong dữ liệu mẫu, truy vấn phát hiện C01 tại 03/11 10:00 với **2 bản ghi**. Điều này **không tự là lỗi** nếu version phân định thứ tự và nguồn cho phép nhiều cập nhật cùng timestamp.

### 7.2. Timestamp thiếu hoặc sai múi giờ

Nếu **updated_at** null, mặc định thứ tự null khi ORDER BY DESC **khác nhau giữa các hệ quản trị**, nên phải nêu rõ **NULLS LAST** khi dùng PostgreSQL. Tuy nhiên, đặt null cuối **không giải quyết** câu hỏi nguồn cập nhật nào thực sự mới nhất. Với khách chỉ có bản ghi thiếu updated_at, rn = 1 vẫn được chọn theo tie-breaker; nên **gắn cờ chất lượng hoặc cách ly**, không xem là một trạng thái mới nhất đã được xác minh.

Thời gian dạng chuỗi chưa chuẩn hóa, ngày thiếu múi giờ, giờ thiết bị lệch hoặc timestamp cập nhật lại trong quá trình backfill cũng có thể làm kết quả sai. Nên dùng kiểu **TIMESTAMPTZ**, thống nhất múi giờ và đối soát với **version/sequence** nếu nguồn cung cấp.

### 7.3. Bản ghi đến muộn và thứ tự ingest

**ingested_at** nói **bản nào tới kho sau**, không chắc bản nào là **trạng thái nghiệp vụ mới nhất**. Một cập nhật cũ được nạp lại có thể có ingested_at mới hơn bản cập nhật thật sự mới. Vì vậy **ORDER BY ingested_at DESC** đơn thuần có thể chọn nhầm **bản cũ được backfill**.

Nếu câu hỏi là “bản mà kho nhận gần nhất” thì ingested_at là trục phù hợp. Nếu câu hỏi là “trạng thái hiện tại của khách”, cần dựa vào updated_at, version, sequence hoặc thời gian hiệu lực theo hợp đồng nguồn.

### 7.4. Nhiều nguồn cùng cập nhật một khách

Nếu cùng customer_id xuất hiện trong CRM, ứng dụng và hệ thống hỗ trợ, phải xác định **quy tắc ưu tiên nguồn** và cách đối chiếu định danh. Cùng update_id từ hai nguồn có thể không phải cùng một sự kiện; version từ nguồn A không tự so sánh được với version từ nguồn B.

Trong tình huống nhiều nguồn xung đột, có thể cần khóa **(source_system, source_record_id)**, cơ chế hợp nhất khách và mức độ ưu tiên nguồn, chứ không chỉ ROW_NUMBER theo customer_id.

### 7.5. Dữ liệu bị sửa hoặc xóa

Nếu bản cập nhật mới nhất đánh dấu **deleted** hoặc inactive, loại các trạng thái này **trước** ROW_NUMBER có thể “hồi sinh” một hồ sơ cũ. Nếu doanh nghiệp dùng **tombstone** để báo xóa, cần giữ sự kiện xóa trong lịch sử và quyết định cách trình bày ở tập latest **sau khi** chọn bản cuối. Với yêu cầu xóa dữ liệu vì quyền riêng tư, vẫn phải tuân thủ chính sách lưu giữ và xóa; kỹ thuật chọn bản mới nhất không thay thế chính sách đó.

## 8. Dùng kết quả latest để JOIN và tính KPI

Giả sử bảng đơn hàng có **một dòng mỗi order_id** và customer_id là khóa ngoại. Nếu JOIN thẳng với bảng lịch sử customer_updates, đơn của C01 có thể được **lặp ba lần**, đơn của C02 lặp hai lần. SUM(doanh thu) khi đó có thể bị phình chỉ vì khách có nhiều lần cập nhật.

Trước khi JOIN vào dữ liệu giao dịch, hãy tạo tập **một dòng trên mỗi khách**:

~~~sql
WITH ranked_customers AS (
    SELECT
        u.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC NULLS LAST,
                     version DESC NULLS LAST,
                     ingested_at DESC NULLS LAST,
                     update_id DESC
        ) AS rn
    FROM customer_updates AS u
),
latest_customers AS (
    SELECT customer_id, status, tier
    FROM ranked_customers
    WHERE rn = 1
)
SELECT
    c.tier,
    COUNT(*) AS order_count,
    SUM(o.order_total_vnd) AS order_revenue_vnd
FROM orders AS o
LEFT JOIN latest_customers AS c
    ON c.customer_id = o.customer_id
GROUP BY c.tier
ORDER BY c.tier;
~~~

Đây là **mẫu minh họa** giả định có thêm bảng orders với một dòng trên mỗi đơn và cột order_total_vnd; bảng orders **không được tạo** trong dữ liệu ví dụ mục 2. Truy vấn gán doanh thu đơn hàng theo **hạng khách mới nhất tại thời điểm chạy**, không phải hạng khách **lúc đặt từng đơn**.

Nếu câu hỏi là **“doanh thu theo hạng khách tại thời điểm giao dịch”**, không thể chỉ dùng latest của hiện tại. Cần tìm trạng thái có hiệu lực **tại thời điểm từng đơn** thông qua lịch sử thời gian hợp lệ, hoặc bảng trạng thái đã được snapshot theo kỳ. Đây là một bài toán **point-in-time join** khác.

Khi dùng kết quả latest làm chiều khách hàng, phải kiểm tra:

- **Một customer_id tối đa một dòng** trong latest_customers.
- **Không thiếu khóa** khách cần thiết (hoặc có quy tắc xử lý khách không tìm được).
- **KPI sau JOIN** có bảo toàn số đơn/tổng doanh thu nếu chỉ thêm thuộc tính khách.
- **Thời điểm tham chiếu** của thuộc tính (hiện tại, cuối kỳ, hay lúc giao dịch) được ghi rõ trên báo cáo.

## 9. So sánh ROW_NUMBER với các lựa chọn khác

| Công cụ | Hành vi | Khi nào dùng? |
| --- | --- | --- |
| **ROW_NUMBER()** | Đánh số thứ tự duy nhất trong từng partition, kể cả khi giá trị sắp xếp trùng. | Chọn đúng **một** bản ghi mỗi khách theo thứ tự đã công bố. |
| **RANK()** | Các dòng đồng hạng nhận cùng rank, có thể bỏ số tiếp theo. | Khi cần **giữ tất cả bản ghi đồng hạng** theo các tiêu chí được xét. |
| **DENSE_RANK()** | Các dòng đồng hạng nhận cùng rank, không bỏ số tiếp theo. | Khi cần các nhóm đồng hạng mà không muốn khoảng trống số hạng. |
| **MAX(updated_at)** | Chỉ trả thời điểm lớn nhất mỗi khách. | Khi chỉ cần mốc thời gian; không tự mang theo status/tier của bản ghi tương ứng. |
| **DISTINCT ON** (PostgreSQL) | Giữ dòng đầu tiên trong mỗi nhóm theo ORDER BY. | Cách ngắn gọn riêng PostgreSQL nếu có thứ tự rõ ràng. |
| **QUALIFY** (một số hệ quản trị) | Lọc trực tiếp theo kết quả window function trong cùng SELECT. | Cách viết gọn khi engine hỗ trợ; không phải cú pháp PostgreSQL thông thường. |

Ví dụ PostgreSQL dùng **DISTINCT ON**:

~~~sql
SELECT DISTINCT ON (customer_id)
    customer_id, update_id, updated_at, version, status, tier
FROM customer_updates
ORDER BY
    customer_id,
    updated_at DESC NULLS LAST,
    version DESC NULLS LAST,
    ingested_at DESC NULLS LAST,
    update_id DESC;
~~~

Kết quả phải trùng với ROW_NUMBER nếu các điều kiện tương đương. **DISTINCT ON** là cú pháp của PostgreSQL, không nên sao chép nguyên văn sang mọi hệ SQL.

Với các hệ quản trị hỗ trợ **QUALIFY** (ví dụ BigQuery hoặc Snowflake), có thể viết theo ý tưởng:

~~~sql
-- Ví dụ khái niệm; điều chỉnh cú pháp/tên cột theo hệ quản trị.
SELECT customer_id, update_id, updated_at, version, status, tier
FROM customer_updates
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY updated_at DESC, version DESC,
             ingested_at DESC, update_id DESC
) = 1;
~~~

**Không dùng WHERE ROW_NUMBER() = 1** trực tiếp ở cùng cấp SELECT nếu engine không hỗ trợ lọc window function tại giai đoạn đó; với PostgreSQL, cách CTE ở mục 4 là rõ ràng và dễ kiểm tra.

### Vì sao MAX(updated_at) rồi JOIN ngược có thể sai?

Một cách viết phổ biến là tìm **MAX(updated_at)** theo customer_id rồi JOIN về bảng gốc để lấy status:

~~~sql
WITH last_time AS (
    SELECT customer_id, MAX(updated_at) AS max_updated_at
    FROM customer_updates
    GROUP BY customer_id
)
SELECT u.*
FROM customer_updates AS u
JOIN last_time AS t
    ON t.customer_id = u.customer_id
   AND t.max_updated_at = u.updated_at;
~~~

C01 có **hai bản cùng max_updated_at**, nên kết quả sẽ có **U102 và U103**. Truy vấn không đảm bảo một dòng trên một khách. Nếu cần bản duy nhất, phải bổ sung quy tắc xác định bản nào thắng — ROW_NUMBER với tie-breaker là cách trực tiếp hơn.

## 10. Checklist triển khai với dữ liệu thật

Một truy vấn chọn latest đáng tin nên kiểm tra các điều kiện sau:

1. **Câu hỏi:** chọn trạng thái hiện tại, cập nhật mới nhất thuộc loại nào, hay snapshot tại thời điểm T?
2. **Grain nguồn:** mỗi dòng là cập nhật, phiên bản, sự kiện hay snapshot? Khóa nguồn là gì?
3. **Khóa nhóm:** partition theo customer_id có đủ không, hay cần thêm tenant_id/source_system?
4. **Thứ tự nghiệp vụ:** updated_at, effective_at, version hay sequence nào quyết định bản mới?
5. **Tie-breaker:** có thể xác định đúng thứ tự khi timestamp trùng không? Nếu không, có xử lý dữ liệu mơ hồ không?
6. **Null và thời gian:** timestamp null, múi giờ, bản ghi sửa hồi tố và sự kiện đến trễ được xử lý ra sao?
7. **Vị trí bộ lọc:** điều kiện cần áp dụng **trước** hay **sau** khi chọn bản cuối?
8. **As-of:** có yêu cầu chỉ dùng thông tin thực sự tồn tại trước thời điểm báo cáo không?
9. **Dữ liệu đầu ra:** số dòng có bằng số khách trong phạm vi, customer_id có duy nhất, có khách mất do INNER JOIN không?
10. **Tác động KPI:** JOIN dữ liệu latest vào bảng đơn/phiên có làm thay đổi số dòng hoặc tổng số đo vốn phải được bảo toàn không?

### Một số lưu ý về hiệu năng

- Khi bảng lịch sử rất lớn, phép ROW_NUMBER phải đọc và sắp xếp nhiều bản ghi. Lọc **phạm vi khách/kỳ được phép** trước khi xếp hạng nếu việc lọc **không thay đổi câu hỏi**.
- Chỉ mục phù hợp với **customer_id** và các cột sắp xếp có thể giúp một số kế hoạch thực thi trong PostgreSQL, nhưng hiệu quả thực tế phụ thuộc phân bố dữ liệu, bộ lọc, engine và thống kê truy vấn. Không giả định mọi chỉ mục đều giải quyết hoàn toàn bước sắp xếp.
- Nếu dashboard cần latest thường xuyên, có thể duy trì bảng trạng thái mới nhất bằng pipeline **idempotent** có quy tắc so sánh version và xử lý cập nhật đến muộn. Cần kiểm tra sự tương thích với bảng lịch sử, không chỉ ghi đè theo ingested_at.
- Cần lưu tập lịch sử đủ để truy vết và tái tạo kết quả, phù hợp chính sách lưu giữ và quyền riêng tư. Một bảng latest không thay thế hoàn toàn nhu cầu lịch sử.

## 11. Bài tập thực hành

Sử dụng đúng **8 bản cập nhật giả định** đã cung cấp ở mục 2.

### Bài A — Chọn trạng thái hiện tại

1. Xác định grain của customer_updates và khóa của bảng latest mong muốn.
2. Viết SQL bằng ROW_NUMBER để chọn bản mới nhất của mỗi khách, phá hòa bằng version.
3. Kể tên bản ghi được chọn cho C01, C02, C03 và C04. Có bao nhiêu khách active?
4. Nếu lọc status = 'active' **trước khi xếp hạng**, có bao nhiêu khách xuất hiện? Vì sao kết quả khác?

### Bài B — Tái tạo ảnh chụp cuối ngày 05/11

Giả sử bạn có toàn bộ bảng lịch sử vào ngày 07/11 và cần trả lời hai câu hỏi:

1. “Theo dữ liệu đã được bổ sung đầy đủ về sau, trạng thái C03 **có hiệu lực tại cuối ngày 05/11** là gì?”
2. “Trong **báo cáo có thể lập ngay cuối ngày 05/11**, kho dữ liệu biết được trạng thái C03 nào?”

Hãy viết điều kiện lọc timestamp cần thiết **trước khi** tính ROW_NUMBER cho mỗi câu hỏi. Giải thích vì sao hai câu trả lời khác nhau.

### Bài C — Sửa truy vấn có vấn đề

Một người viết:

~~~sql
SELECT customer_id, MAX(updated_at), status
FROM customer_updates
GROUP BY customer_id;
~~~

1. Vì sao truy vấn này không hợp lệ trong PostgreSQL theo quy tắc GROUP BY thông thường?
2. Nếu chỉ lấy MAX(updated_at) rồi JOIN ngược theo thời điểm, khách nào vẫn có nhiều hơn một dòng?
3. Hãy sửa yêu cầu “một trạng thái mới nhất cho mỗi khách” bằng CTE và ROW_NUMBER, có thứ tự xác định.

### Tự đối chiếu

<details>
<summary>Gợi ý lời giải</summary>

**Bài A:** Grain nguồn là một bản cập nhật; bảng latest có một dòng trên customer_id. Với thứ tự updated_at DESC rồi version DESC, kết quả là **C01–U103 (inactive, gold)**, **C02–U202 (inactive, bronze)**, **C03–U302 (active, gold)** và **C04–U401 (active, bronze)**. Có **2 khách active** trong bốn khách của nguồn. Lọc active trước khi xếp hạng sẽ chọn các bản active cũ của C01 và C02 nên có **4 khách có lịch sử từng active**, không phải 4 khách hiện đang active.

**Bài B:** Với câu hỏi trạng thái **có hiệu lực tại cuối 05/11**, lọc **updated_at trước 06/11 00:00+07**, xếp hạng rồi chọn rn = 1; C03 là **U302, gold**. Với báo cáo **đã biết tại thời điểm đó**, thêm **ingested_at trước 06/11 00:00+07**; U302 đến ngày 06 nên không được dùng, C03 được chọn **U301, silver**. Bản đến muộn không được phép “đi xuyên thời gian” khi đánh giá năng lực dự báo hoặc báo cáo thực tế của ngày 05.

**Bài C:** Trong PostgreSQL, status không được nhóm hoặc tổng hợp nên không thể SELECT trực tiếp cùng GROUP BY customer_id. MAX(updated_at) chỉ cho thời gian lớn nhất, không xác định duy nhất dòng mang trạng thái tương ứng; JOIN ngược khiến **C01** có cả U102 và U103. Dùng CTE với **ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC, version DESC, ingested_at DESC, update_id DESC)**, rồi chọn **rn = 1**.

</details>

## Ghi nhớ

- **ROW_NUMBER** đánh số bản ghi trong từng nhóm; với **PARTITION BY customer_id** và **ORDER BY theo thứ tự nghiệp vụ**, **rn = 1** chọn một cập nhật đại diện cho mỗi khách.
- **Tie-breaker phải có ý nghĩa và cho kết quả xác định**. Timestamp trùng hoặc dữ liệu nguồn mơ hồ không thể được giải quyết chính xác chỉ bằng một thứ tự kỹ thuật tùy ý.
- **Chọn bản mới nhất trước rồi lọc status** khi KPI nói về trạng thái hiện tại; lọc status trước trả lời câu hỏi khác.
- **Thời gian có hiệu lực** và **thời gian kho nhận dữ liệu** không giống nhau; khi phân tích tại thời điểm T phải xác định liệu chỉ được dùng dữ liệu đã biết vào T hay không.
- **Đảm bảo một dòng trên mỗi customer_id trước khi JOIN** vào dữ liệu đơn hàng hoặc thử nghiệm nếu mục tiêu là gắn một trạng thái khách cho mỗi quan sát.

Trước khi dùng kết quả ROW_NUMBER cho báo cáo, hãy hỏi: **“Mới nhất theo đồng hồ nào, được xác định bằng khóa và thứ tự nào, và dữ liệu đó đã thật sự có sẵn tại thời điểm quyết định chưa?”**
