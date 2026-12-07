# Tính tốc độ thay đổi với bộ đếm, khoảng lấy mẫu và giá trị đặt lại

> **Chương:** SQL thời gian (3.x). **Phạm vi:** Tính lượng tăng và tốc độ tăng từ counter tích lũy trong InfluxDB 3 SQL. Bài tập trung vào so sánh hai lần đọc liên tiếp bằng LAG(), tính thời gian thực giữa các mẫu, xử lý lần đọc đầu tiên, counter reset và rollover, cộng dồn lượng tăng, gom theo cửa sổ thời gian và xử lý dữ liệu lấy mẫu không đều. Đây là bài về semantics của counter và rate; cú pháp SQL cơ bản và cách lọc time range được xem là kiến thức nền.

## 1. Counter khác gauge như thế nào?

Một metric có thể biểu diễn **giá trị tại thời điểm đo** hoặc **tổng tích lũy kể từ một mốc**. Hai loại này không được xử lý giống nhau.

| Loại metric | Ý nghĩa | Ví dụ | Khi giá trị giảm |
|---|---|---|---|
| Gauge | Giá trị hiện tại của một đại lượng | CPU utilization, nhiệt độ, số kết nối đang mở | Có thể là biến động bình thường |
| Counter | Tổng số lần/số lượng tích lũy kể từ khi khởi tạo | Tổng request, tổng byte, tổng lỗi, tổng xung encoder | Thường là reset/restart hoặc rollover; cần xác định nguyên nhân |

Ví dụ counter request của một dịch vụ:

| time | host | requests |
|---|---|---:|
| 00:00 | api-01 | 1000 |
| 01:00 | api-01 | 1250 |
| 02:00 | api-01 | 1600 |
| 03:00 | api-01 | 50 |
| 04:00 | api-01 | 300 |

Counter tăng từ 1000 lên 1250, rồi 1600. Tại 03:00, giá trị giảm xuống 50; tình huống thường gặp là tiến trình khởi động lại và bộ đếm bắt đầu lại từ 0. Đến 04:00, counter tăng từ 50 lên 300.

Nếu chỉ nhìn giá trị requests = 300, không thể biết trong một giờ vừa qua có bao nhiêu request. Muốn tính lượng tăng, cần so sánh giá trị hiện tại với giá trị trước đó. Muốn tính tốc độ, còn phải biết **hai lần đọc cách nhau bao lâu**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt counter tích lũy với gauge tức thời.
- Dùng LAG() để lấy mẫu trước trong cùng một chuỗi.
- Chọn PARTITION BY đủ chiều để không so sánh nhầm hai counter khác nhau.
- Tính delta và rate theo thời gian trôi qua thực tế.
- Xử lý mẫu đầu tiên, khoảng lấy mẫu bị trễ và khoảng dữ liệu bị mất.
- Chọn chính sách khi counter giảm: bỏ delta âm, tính lại từ giá trị reset đã biết hoặc hiệu chỉnh rollover.
- Tính tổng lượng tăng theo giờ/ngày bằng CTE, window function và DATE_BIN().
- Nhận biết khi nào LAG() không tương đương với so sánh tại một mốc thời gian chính xác.

## 2. Mô hình toán học của counter

### 2.1. Delta giữa hai lần đọc

Với counter không reset:

\[
\Delta C_i = C_i - C_{i-1}
\]

Trong đó:

- \(C_i\): giá trị counter ở lần đọc hiện tại.
- \(C_{i-1}\): giá trị counter ở lần đọc trước.
- \(\Delta C_i\): lượng tăng trong khoảng từ lần đọc trước đến lần đọc hiện tại.

Với ví dụ trên:

| Khoảng đọc | Counter trước | Counter hiện tại | Delta |
|---|---:|---:|---:|
| 00:00 → 01:00 | 1000 | 1250 | 250 |
| 01:00 → 02:00 | 1250 | 1600 | 350 |
| 02:00 → 03:00 | 1600 | 50 | -1550 |
| 03:00 → 04:00 | 50 | 300 | 250 |

Delta âm không có nghĩa dịch vụ xử lý số request âm. Nó là dấu hiệu counter đã thay đổi epoch, reset hoặc rollover. Không được cộng delta âm như một lượng tăng bình thường.

### 2.2. Rate phải chia cho thời gian thực

Tốc độ trung bình giữa hai mẫu:

\[
Rate_i = \frac{\Delta C_i}{t_i - t_{i-1}}
\]

Nếu counter là số request và thời gian tính bằng giây, đơn vị kết quả là requests/second. Nếu counter là byte, đơn vị là bytes/second.

Không mặc định khoảng lấy mẫu luôn đúng 60 giây chỉ vì Telegraf được cấu hình interval = "1m". Scheduler có thể trễ, mạng có thể gián đoạn và một số mẫu có thể bị mất. Khi đó, chia delta cho 60 sẽ làm sai tốc độ. Hãy tính elapsed time từ hai timestamp thực tế.

### 2.3. Counter không phải gauge

Với gauge, delta âm có thể mang ý nghĩa thật. Ví dụ nhiệt độ từ 31 °C xuống 29 °C là biến động bình thường; tốc độ thay đổi có thể âm:

\[
Rate_{temp} = \frac{29 - 31}{\Delta t}
\]

Với counter, delta âm thường cần một chính sách reset/rollover. Không dùng GREATEST(delta, 0) cho mọi field số; chỉ áp dụng cho metric đã xác định là counter.

InfluxDB 3 SQL hiện không có hàm dựng sẵn tương đương Flux increase() hoặc InfluxQL NON_NEGATIVE_DIFFERENCE(). Hãy kết hợp window function, phép trừ và CASE/GREATEST theo semantics của counter. Query tự xây phải thể hiện rõ cách xử lý mẫu đầu tiên, reset và thời gian giữa hai lần đọc.

## 3. Dùng LAG() để lấy lần đọc trước

### 3.1. Cú pháp và ý nghĩa

LAG() là window function trả về giá trị của một hàng đứng trước hàng hiện tại trong cùng partition:

```sql
LAG(expression, offset, default)
OVER (
    PARTITION BY ...
    ORDER BY ...
)
```

- expression: cột cần lấy ở hàng trước, ví dụ requests.
- offset: lùi bao nhiêu hàng; thường dùng 1.
- default: giá trị thay thế nếu không có hàng trước; nếu bỏ qua, kết quả là NULL.
- PARTITION BY: chia dữ liệu thành các chuỗi độc lập.
- ORDER BY: xác định thứ tự thời gian trong mỗi chuỗi.

Ví dụ tính chênh lệch counter giữa các lần đọc:

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests, 1) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    requests - LAG(requests, 1) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS raw_delta
FROM metrics
WHERE
    time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY host, time
```

Hàng đầu tiên của mỗi host không có mẫu trước trong tập kết quả nên previous_requests và raw_delta là NULL. Đây là thông tin có ý nghĩa: query chưa có đủ hai lần đọc để tính delta.

### 3.2. PARTITION BY phải nhận diện đúng một counter

Nếu table chứa nhiều host, chỉ dùng ORDER BY time mà không PARTITION BY có thể lấy giá trị của host khác làm mẫu trước. Mỗi chuỗi counter phải được tách riêng:

```sql
LAG(requests) OVER (
    PARTITION BY host, service, endpoint
    ORDER BY time
)
```

Chọn toàn bộ chiều định danh counter, ví dụ host, service, endpoint, interface, device hoặc sensor_id. Nếu một host có nhiều counter độc lập, PARTITION BY host vẫn chưa đủ.

Nếu counter được reset khi tiến trình khởi động và dữ liệu có tag/field boot_id hoặc process_epoch, có thể thêm chiều này vào partition:

```sql
LAG(requests) OVER (
    PARTITION BY host, service, boot_id
    ORDER BY time
)
```

Khi boot_id đổi, lần đọc đầu tiên của epoch mới sẽ không so sánh với counter của tiến trình cũ. Đây là cách rõ ràng để tách hai vòng đời counter khi nguồn dữ liệu cung cấp định danh khởi động đáng tin cậy.

### 3.3. ORDER BY cần thứ tự ổn định

ORDER BY time phù hợp khi mỗi counter chỉ có một hàng tại mỗi timestamp. Nếu một partition có nhiều hàng cùng timestamp, thứ tự giữa chúng không xác định đầy đủ; LAG() có thể ghép sai cặp.

Nếu schema có sequence hoặc event ID tăng dần, bổ sung làm khóa phụ:

```sql
LAG(requests) OVER (
    PARTITION BY host
    ORDER BY time, sequence_id
)
```

Nếu không có khóa phụ, hãy kiểm tra và xử lý duplicate theo đúng semantics trước khi tính rate. Không dựa vào thứ tự tình cờ của storage engine.

## 4. Xử lý counter reset và rollover

### 4.1. Chính sách bảo thủ: delta âm được tính là 0

Tài liệu InfluxDB 3 Core minh họa cách dùng GREATEST() với LAG() để không cộng delta âm:

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    GREATEST(
        requests - LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ),
        0
    ) AS requests_increase
FROM metrics
WHERE host = 'api-01'
ORDER BY time
```

Với ví dụ 1000 → 1250 → 1600 → 50 → 300, kết quả:

| time | requests | previous_requests | requests_increase |
|---|---:|---:|---:|
| 00:00 | 1000 | NULL | 0 |
| 01:00 | 1250 | 1000 | 250 |
| 02:00 | 1600 | 1250 | 350 |
| 03:00 | 50 | 1600 | 0 |
| 04:00 | 300 | 50 | 250 |

Chính sách này phù hợp khi không biết chính xác counter đã reset ở thời điểm nào hoặc có bao nhiêu sự kiện xảy ra trong khoảng reset. Nó tránh ghi nhận delta âm như một mức giảm request.

**Giới hạn quan trọng:** đặt delta bằng 0 ở khoảng có reset là cách ước lượng bảo thủ, không khôi phục được số request thực sự đã phát sinh giữa hai lần đọc. Ví dụ 1600 → 50 có thể đã có 50 request sau khi tiến trình khởi động lại; quy tắc trên bỏ phần đó vì không có đủ thông tin về thời điểm reset.

### 4.2. Reset về 0 đã biết

Nếu hợp đồng metric xác nhận counter khởi động lại từ 0, và ta giả định chỉ có một lần reset giữa hai mẫu, có thể lấy giá trị hiện tại làm phần tăng quan sát được sau reset:

```sql
CASE
    WHEN previous_requests IS NULL THEN NULL
    WHEN requests >= previous_requests
        THEN requests - previous_requests
    ELSE requests
END AS requests_increase_after_reset
```

Với 1600 → 50, kết quả là 50 thay vì 0. Nhưng đây chỉ là lượng đếm được từ lúc reset đến lần đọc hiện tại; nó không bao gồm các request trước reset trong cùng khoảng lấy mẫu. Nếu cần tổng chính xác cho toàn khoảng, phải có timestamp reset hoặc dữ liệu bổ sung về counter trước/sau restart.

Không dùng nhánh ELSE requests nếu counter có thể reset về một giá trị khác 0 hoặc có thể rollover. Khi reset baseline là B, phần sau reset được tính bằng requests - B, nhưng vẫn không khôi phục phần trước reset nếu không có thông tin thời điểm reset.

### 4.3. Reset có định danh epoch

Thiết kế tốt hơn là nguồn gửi thêm boot_id, process_start_id hoặc một counter epoch tăng sau mỗi lần khởi động. Khi đó:

- Partition theo host và epoch.
- Mẫu đầu tiên của mỗi epoch có delta NULL.
- Các mẫu tiếp theo trong cùng epoch được so sánh bình thường.
- Có thể đo rate trong một vòng đời tiến trình mà không so sánh hai counter thuộc hai lần khởi động khác nhau.

Ví dụ:

```sql
SELECT
    time,
    host,
    boot_id,
    requests,
    requests - LAG(requests) OVER (
        PARTITION BY host, boot_id
        ORDER BY time
    ) AS requests_delta
FROM metrics
WHERE
    time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-02T00:00:00Z'
ORDER BY host, boot_id, time
```

Nếu boot_id là field thay vì tag, SQL vẫn có thể dùng nó trong PARTITION BY. Điều quan trọng là giá trị phải ổn định cho toàn bộ vòng đời counter và đổi khi reset.

### 4.4. Counter rollover theo modulus đã biết

Một số bộ đếm phần cứng có độ rộng hữu hạn. Ví dụ bộ đếm 32-bit không dấu có giá trị từ 0 đến \(2^{32}-1\), sau đó quay về 0. Nếu biết chắc đây là rollover và chỉ có một lần wrap giữa hai mẫu, delta là:

\[
\Delta C = (M - C_{previous}) + 1 + C_{current}
\]

Trong đó M là giá trị lớn nhất của counter. Với counter 32-bit, M = 4,294,967,295.

Ví dụ counter chuyển từ 4,294,967,290 sang 15:

\[
\Delta C = (4,294,967,295 - 4,294,967,290) + 1 + 15 = 21
\]

Không được tự động áp dụng công thức rollover cho mọi delta âm. Một lần restart cũng làm counter giảm, nhưng cách tính khác. Nếu không có metadata xác định nguyên nhân, đánh dấu khoảng đó là reset/unknown theo chính sách vận hành.

Ví dụ hiệu chỉnh cho một counter 32-bit đã xác nhận:

```sql
CASE
    WHEN previous_requests IS NULL THEN NULL
    WHEN requests >= previous_requests
        THEN requests - previous_requests
    WHEN previous_requests > 4000000000
         AND requests < 1000000
        THEN (4294967295 - previous_requests) + 1 + requests
    ELSE NULL
END AS requests_increase
```

Các ngưỡng 4000000000 và 1000000 chỉ là điều kiện nhận diện minh họa cho thiết bị đã xác nhận có counter 32-bit. Thay bằng ngưỡng phù hợp với thiết bị; nếu không thể phân biệt rollover với restart, trả NULL để yêu cầu kiểm tra thay vì tạo số liệu sai.

## 5. Tính tốc độ theo thời gian thực giữa hai mẫu

### 5.1. Vì sao không nên chia cứng cho khoảng lấy mẫu cấu hình?

Giả sử Telegraf được cấu hình thu thập mỗi 60 giây, nhưng các timestamp thực tế là:

| Mẫu | time | Counter |
|---|---|---:|
| A | 10:00:00 | 10000 |
| B | 10:01:02 | 10060 |
| C | 10:03:10 | 10200 |

Khoảng A→B là 62 giây; B→C là 128 giây. Nếu chia cả hai delta cho 60:

- A→B: 60 / 60 = 1 request/s, trong khi thực tế 60 / 62 ≈ 0.968 request/s.
- B→C: 140 / 60 ≈ 2.333 request/s, trong khi thực tế 140 / 128 ≈ 1.094 request/s.

Sai số lớn hơn khi có missing sample hoặc collector bị chậm. Hãy dùng to_unixtime() để đổi timestamp thành số giây kể từ Unix epoch rồi trừ hai giá trị.

### 5.2. Query tính delta, elapsed seconds và requests/second

Query dưới đây sử dụng hai CTE để tách ba bước: lấy mẫu trước, tính delta có xử lý reset, rồi chia cho thời gian thực:

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests, 1) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time, 1) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
),
deltas AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests
                THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests,
    previous_requests,
    requests_increase,
    elapsed_seconds,
    CASE
        WHEN requests_increase IS NULL
             OR elapsed_seconds IS NULL
             OR elapsed_seconds <= 0
            THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM deltas
ORDER BY host, time
```

Giải thích:

1. ordered lấy giá trị counter và timestamp của hàng trước trong cùng host.
2. deltas tạo requests_increase; nếu counter giảm thì áp dụng chính sách bảo thủ delta bằng 0.
3. elapsed_seconds là chênh lệch thời gian thực, tính bằng giây.
4. Truy vấn cuối tính requests_per_second = increase / elapsed_seconds.
5. CAST(... AS DOUBLE) giúp phép chia cho ra tốc độ dạng số thực.

Với dữ liệu mỗi giờ và delta 250, tốc độ trung bình là 250 / 3600 ≈ 0.06944 request/s. Đây là tốc độ trung bình trong khoảng giữa hai lần đọc, không phải tốc độ tức thời tại timestamp cuối.

### 5.3. Đơn vị rate

| Công thức | Đơn vị đầu ra |
|---|---|
| delta / elapsed_seconds | Đơn vị counter mỗi giây |
| delta / elapsed_seconds * 60 | Đơn vị counter mỗi phút |
| delta / elapsed_seconds * 3600 | Đơn vị counter mỗi giờ |
| delta_bytes / elapsed_seconds | Bytes/s |
| delta_bytes / elapsed_seconds / 125000 | Mbit/s (decimal) |

Ghi đơn vị rõ trong alias và dashboard. Ví dụ bytes/s khác bits/s theo hệ số 8; MB/s và MiB/s cũng không giống nhau.

## 6. Khoảng lấy mẫu, missing sample và ranh giới truy vấn

### 6.1. LAG lấy hàng trước, không lấy thời điểm trước chính xác

LAG(requests, 1) trả về hàng trước theo thứ tự ORDER BY time. Nếu dữ liệu đến không đều, hàng trước có thể cách hiện tại 10 giây, 3 phút hoặc 2 giờ. Vì vậy:

- Dùng LAG() khi cần so sánh với lần quan sát liền trước.
- Dùng elapsed time thực tế để chuẩn hóa delta thành rate.
- Không gọi LAG(..., 1) là “giá trị đúng một phút trước” trừ khi dữ liệu đã được xác minh có nhịp đều một phút.

Nếu yêu cầu là đúng một giờ trước, bất kể có hàng nào ở giữa hay không, dùng self-join với điều kiện timestamp chính xác:

```sql
SELECT
    current.time,
    current.host,
    current.requests AS current_requests,
    previous.requests AS requests_one_hour_ago,
    current.requests - previous.requests AS delta_one_hour
FROM metrics AS current
LEFT JOIN metrics AS previous
    ON current.host = previous.host
    AND previous.time = current.time - INTERVAL '1 hour'
WHERE
    current.time >= '2024-01-01T00:00:00Z'
    AND current.time < '2024-01-01T05:00:00Z'
ORDER BY current.host, current.time
```

Self-join chỉ tìm được hàng có timestamp đúng bằng mốc yêu cầu. Nếu muốn ghép mẫu gần nhất trong một tolerance, cần quy tắc chọn mẫu gần nhất rõ ràng; equality join không tự làm phép nearest-neighbor.

### 6.2. Mẫu đầu tiên trong time range thường có delta NULL

Window function được tính trên các hàng còn lại sau điều kiện WHERE. Nếu query bắt đầu lúc 10:00, mẫu trước lúc 09:59 có thể đã bị loại trước khi LAG() chạy. Vì vậy, mẫu đầu tiên của mỗi partition thường không có previous_requests.

Nếu cần tính rate ngay từ đầu cửa sổ báo cáo, hãy đọc thêm một khoảng lookback đủ để chứa ít nhất một mẫu trước mốc bắt đầu, tính LAG(), rồi lọc output về cửa sổ báo cáo:

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        time >= '2023-12-31T23:50:00Z'
        AND time < '2024-01-01T02:00:00Z'
),
rates AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests,
    requests_increase,
    CASE
        WHEN requests_increase IS NULL OR elapsed_seconds <= 0 THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM rates
WHERE time >= '2024-01-01T00:00:00Z'
ORDER BY host, time
```

Ví dụ dùng lookback 10 phút vì giả định chu kỳ thu thập bình thường không vượt quá 10 phút. Trong production, chọn lookback theo giới hạn trễ/mất mẫu thực tế. Nếu khoảng cách giữa các mẫu có thể dài hơn lookback, mẫu đầu tiên vẫn có thể không có giá trị trước.

### 6.3. Không nội suy rate qua khoảng mất dữ liệu một cách mù quáng

Nếu hai mẫu cách nhau 30 phút thay vì 1 phút, delta / 1800 vẫn là tốc độ trung bình trong 30 phút. Nó không cho biết request đến đều hay dồn vào vài giây cuối. Khi khoảng lấy mẫu vượt ngưỡng SLA:

- Đánh dấu khoảng đó là stale hoặc low-confidence.
- Không hiển thị rate như một phép đo tức thời.
- Có thể loại bỏ khoảng quá dài bằng điều kiện elapsed_seconds <= max_gap.
- Theo dõi riêng collector delay và missing sample.

Ví dụ chỉ chấp nhận rate nếu hai mẫu cách nhau tối đa 5 phút:

```sql
CASE
    WHEN elapsed_seconds > 0 AND elapsed_seconds <= 300
        THEN CAST(requests_increase AS DOUBLE) / elapsed_seconds
    ELSE NULL
END AS requests_per_second
```

Không tự điền counter bị thiếu bằng 0. Counter không được gửi khác với counter thực sự có giá trị bằng 0.

## 7. Cộng dồn lượng tăng và gom theo cửa sổ thời gian

### 7.1. Tổng tăng lũy kế trong một khoảng

Sau khi tính delta cho mỗi mẫu, có thể dùng SUM() OVER để tạo tổng tăng chạy:

```sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        requests,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
)
SELECT
    time,
    host,
    requests,
    requests_increase,
    SUM(COALESCE(requests_increase, 0)) OVER (
        PARTITION BY host
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_increase
FROM counter_diffs
ORDER BY host, time
```

COALESCE(..., 0) ở đây chỉ dùng để khởi tạo tổng cộng dồn tại hàng đầu tiên. Nó không có nghĩa dữ liệu counter đầu tiên là một phép đo rate bằng 0. Với ví dụ, tổng tăng lũy kế lần lượt là 0, 250, 600, 600, 850 theo chính sách bỏ delta âm.

### 7.2. Tổng lượng tăng theo giờ bằng DATE_BIN()

DATE_BIN() gán timestamp vào đầu cửa sổ thời gian. Sau khi tính delta, cộng các delta theo bucket:

```sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-02T00:00:00Z'
)
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS time_bucket,
    host,
    SUM(requests_increase) AS total_requests
FROM counter_diffs
WHERE requests_increase > 0
GROUP BY time_bucket, host
ORDER BY host, time_bucket
```

Trong query này, delta được gán vào bucket chứa timestamp của **mẫu hiện tại**. Với chu kỳ lấy mẫu ngắn so với bucket một giờ, cách này thường đủ cho biểu đồ tổng hợp. Nếu một khoảng lấy mẫu đi qua ranh giới hai giờ, toàn bộ delta vẫn được gán vào bucket của mẫu cuối; nó không phân bổ chính xác sự kiện theo từng giây qua hai bucket.

Nếu nghiệp vụ cần phân bổ chính xác theo thời gian, cần dữ liệu event hoặc sampling đủ dày, hoặc một thuật toán phân bổ có giả định rõ ràng. Không coi DATE_BIN() là phép chia delta theo tỷ lệ thời gian.

### 7.3. Chọn phép tổng hợp đúng

| Kết quả cần có | Cách tính |
|---|---|
| Lượng tăng giữa hai mẫu | current - previous sau xử lý reset |
| Tốc độ trung bình giữa hai mẫu | delta / elapsed_seconds |
| Tổng lượng tăng trong giờ | SUM(delta) theo DATE_BIN(INTERVAL '1 hour', time) |
| Tốc độ trung bình theo giờ | SUM(delta) / tổng thời gian hợp lệ hoặc tính theo từng khoảng rồi tổng hợp có trọng số |
| Tổng counter tại cuối giờ | Chọn mẫu cuối trong bucket theo thứ tự thời gian; không cộng counter tích lũy |

Không dùng SUM(requests) để tính tổng request theo giờ. requests đã là tổng tích lũy; cộng các snapshot sẽ đếm lặp cùng một request nhiều lần. Phải tính delta trước, rồi mới cộng delta.

## 8. Lab: tính rate cho request counter có reset

**Điều kiện:** Có InfluxDB 3 Core và table metrics chứa cột time, host, requests. Các mẫu dưới đây tương ứng với ví dụ counter; nếu chưa có dữ liệu, hãy ghi các point vào database lab bằng line protocol hoặc write API trước khi chạy query. Không dùng table production.

### 8.1. Dữ liệu mẫu cần có

| time UTC | host | requests |
|---|---|---:|
| 2024-01-01 00:00:00 | api-01 | 1000 |
| 2024-01-01 01:00:00 | api-01 | 1250 |
| 2024-01-01 02:00:00 | api-01 | 1600 |
| 2024-01-01 03:00:00 | api-01 | 50 |
| 2024-01-01 04:00:00 | api-01 | 300 |

Các mẫu cách nhau một giờ; mẫu tại 03:00 minh họa counter reset về giá trị thấp.

### 8.2. Quan sát giá trị trước đó và raw delta

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    requests - LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS raw_delta
FROM metrics
WHERE
    host = 'api-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY time
```

Kết quả mong đợi:

| time | requests | previous_requests | raw_delta |
|---|---:|---:|---:|
| 00:00 | 1000 | NULL | NULL |
| 01:00 | 1250 | 1000 | 250 |
| 02:00 | 1600 | 1250 | 350 |
| 03:00 | 50 | 1600 | -1550 |
| 04:00 | 300 | 50 | 250 |

### 8.3. Áp dụng reset policy bảo thủ

```sql
SELECT
    time,
    host,
    requests,
    GREATEST(
        requests - LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ),
        0
    ) AS requests_increase
FROM metrics
WHERE
    host = 'api-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY time
```

Kết quả delta hợp lệ là 0, 250, 350, 0, 250. Hãy giải thích tại sao 03:00 bằng 0 và phần request sau reset có thể bị bỏ qua trong khoảng đó.

### 8.4. Tính requests/second theo elapsed time

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
),
deltas AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests_increase,
    elapsed_seconds,
    CASE
        WHEN requests_increase IS NULL OR elapsed_seconds <= 0 THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM deltas
ORDER BY time
```

Với các khoảng một giờ:

| time | requests_increase | elapsed_seconds | requests_per_second |
|---|---:|---:|---:|
| 00:00 | NULL | NULL | NULL |
| 01:00 | 250 | 3600 | 0.06944 |
| 02:00 | 350 | 3600 | 0.09722 |
| 03:00 | 0 | 3600 | 0 |
| 04:00 | 250 | 3600 | 0.06944 |

### 8.5. Tính tổng lượng tăng theo giờ

```sql
WITH counter_diffs AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS time_bucket,
        host,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
)
SELECT
    time_bucket,
    host,
    SUM(requests_increase) AS total_requests
FROM counter_diffs
WHERE requests_increase > 0
GROUP BY time_bucket, host
ORDER BY time_bucket
```

Kết quả mỗi bucket chứa delta được gán theo timestamp mẫu hiện tại. Lưu ý bucket đầu tiên không có delta nếu không đọc thêm mẫu trước 00:00.

## 9. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Delta âm rất lớn | Counter reset hoặc rollover | Chọn reset policy; không cộng delta âm trực tiếp |
| Rate cao bất thường sau missing sample | Chia delta cho chu kỳ cấu hình thay vì thời gian thực | Dùng to_unixtime(time) - to_unixtime(previous_time) |
| Mẫu đầu tiên có delta NULL | Không có hàng trước trong partition/query range | Giữ NULL hoặc mở rộng lookback để lấy mẫu trước |
| Hai host tạo delta sai | Thiếu PARTITION BY host | Partition theo toàn bộ định danh counter |
| Hai service trên cùng host bị trộn | Partition chỉ theo host | Thêm service, endpoint, interface hoặc sensor ID |
| Kết quả thay đổi giữa các lần chạy | Nhiều hàng cùng timestamp và thứ tự không ổn định | Bổ sung tie-breaker hoặc xử lý duplicate trước window |
| Reset interval bị tính 0 nhưng tổng thực tế thiếu | Chính sách bảo thủ bỏ phần tăng sau reset trong khoảng đó | Thu thập reset timestamp/epoch hoặc chọn chính sách known-zero có điều kiện |
| Rollover bị coi là restart | Chưa biết modulus và dải giá trị counter | Lấy metadata độ rộng counter, kiểm tra ngưỡng và chỉ hiệu chỉnh khi chắc chắn |
| Tổng theo giờ quá lớn | Cộng snapshot counter thay vì delta | Tính delta trước, rồi SUM delta |
| Bucket biên có tổng lệch | Delta được gán theo timestamp mẫu cuối | Tăng tần suất lấy mẫu hoặc thiết kế phân bổ theo thời gian có giả định rõ |
| LAG được hiểu là đúng một phút trước | LAG lấy hàng trước, không lấy timestamp cố định | Dùng elapsed time hoặc self-join theo timestamp offset chính xác |
| Rate hiển thị như tức thời dù khoảng đọc dài | Hai mẫu cách nhau quá lâu | Đặt max gap và trả NULL/đánh dấu stale khi vượt ngưỡng |

## 10. Bài tập củng cố

### Bài 1 — Tính delta

Counter bytes_total của một interface lần lượt là 5000, 6200, 7000 tại ba lần đọc. Tính delta giữa từng cặp.

**Đáp án:** Lần đầu không có delta nếu không có mẫu trước; các delta tiếp theo là 1200 và 800 byte.

### Bài 2 — Tính rate khi khoảng lấy mẫu không đều

Counter tăng 9000 byte trong 90 giây. Tốc độ trung bình là bao nhiêu?

**Đáp án:** 9000 / 90 = 100 bytes/s. Nếu chia cho 60 giây sẽ ra 150 bytes/s và sai với thời gian thực.

### Bài 3 — Xử lý reset

Counter chuyển 800 → 920 → 30 → 75. Dùng chính sách bảo thủ delta âm bằng 0. Dãy delta là gì?

**Đáp án:** NULL/0 cho mẫu đầu tùy cách trình bày tổng; sau đó 120, 0, 45. Khoảng 920 → 30 có reset nên lượng tăng trong khoảng đó không xác định.

### Bài 4 — Reset về 0 đã biết

Nếu biết chắc counter reset về 0 và chỉ có một lần reset trong khoảng 920 → 30, lượng tăng quan sát được sau reset là bao nhiêu?

**Đáp án:** 30 đơn vị kể từ reset đến mẫu hiện tại. Không thể khôi phục lượng tăng trước thời điểm reset nếu không biết chính xác thời điểm reset và counter cuối trước reset.

### Bài 5 — Counter 8-bit rollover

Counter có dải 0–255. Nó chuyển từ 250 sang 7 do rollover đúng một lần. Delta là bao nhiêu?

**Đáp án:** (255 - 250) + 1 + 7 = 13.

### Bài 6 — Chọn partition

Table có host, service, endpoint, time, requests. Một host chạy hai service. Nên partition theo cột nào?

**Đáp án:** PARTITION BY host, service, endpoint nếu mỗi endpoint có counter riêng. Chỉ dùng host sẽ trộn hai chuỗi counter.

### Bài 7 — LAG hay self-join?

Dữ liệu lấy mẫu không đều. Bạn cần tốc độ trung bình từ lần đọc gần nhất. Cần so sánh với đúng giá trị cách đây một giờ. Chọn công cụ nào?

**Đáp án:** Dùng LAG() rồi chia cho elapsed seconds cho yêu cầu lần đọc liền trước; dùng self-join với previous.time = current.time - INTERVAL '1 hour' cho yêu cầu đúng một giờ trước.

### Bài 8 — Tại sao không SUM counter?

Counter lần lượt là 100, 150, 190. Vì sao tổng request trong khoảng không phải 440?

**Đáp án:** Đây là snapshot tích lũy; cộng chúng đếm lặp. Lượng tăng là 50 + 40 = 90, với điều kiện counter không reset và đã có baseline trước khoảng cần tính.

## 11. Checklist đưa counter rate vào production

- [ ] Đã xác định metric là counter hay gauge.
- [ ] Đã xác định đầy đủ định danh counter cho PARTITION BY.
- [ ] Dữ liệu có timestamp đáng tin cậy và thứ tự trong partition ổn định.
- [ ] Đã quyết định chính sách reset: bỏ delta âm, dùng reset baseline đã biết hay tách theo epoch.
- [ ] Nếu có rollover, đã biết modulus và xác minh điều kiện nhận diện wrap.
- [ ] Rate chia cho elapsed seconds thực tế, không mặc định bằng interval cấu hình.
- [ ] Đã xử lý mẫu đầu tiên, lookback và missing sample.
- [ ] Có ngưỡng max gap để tránh diễn giải khoảng trống dài thành rate tức thời.
- [ ] Đã kiểm tra timestamp trùng và tie-breaker.
- [ ] Tính delta trước khi cộng theo bucket; không SUM snapshot counter.
- [ ] Đã hiểu delta được gán vào bucket theo timestamp mẫu hiện tại.
- [ ] Dashboard hiển thị đúng đơn vị, ví dụ requests/s hoặc bytes/s.

## 12. Ghi nhớ và tài liệu tham khảo

- Counter là giá trị tích lũy; gauge là giá trị tức thời. Delta của counter thường không âm nếu chưa reset/rollover; delta gauge có thể âm hợp lệ.
- LAG() lấy hàng trước trong partition, không đảm bảo một khoảng thời gian cố định. Dùng PARTITION BY theo đầy đủ định danh và ORDER BY time.
- Rate phải bằng delta chia cho elapsed time thực tế. InfluxDB 3 SQL có to_unixtime() để chuyển timestamp thành giây Unix.
- Lần đọc đầu tiên trong partition không có baseline nên delta/rate là NULL; không tự coi là một phép đo tốc độ bằng 0.
- GREATEST(delta, 0) là chính sách bảo thủ theo ví dụ InfluxData cho counter reset; nó không phục hồi số sự kiện trong khoảng reset.
- Nếu biết reset về 0, có thể lấy giá trị hiện tại làm lượng tăng sau reset trong các giả định phù hợp; nếu biết modulus, có thể hiệu chỉnh rollover. Hai trường hợp không được đánh đồng.
- Dùng SUM(delta) hoặc SUM(increase) để tính tổng theo bucket; không cộng trực tiếp các snapshot counter.
- Với mẫu không đều, dùng LAG() và elapsed seconds; nếu cần đúng một mốc thời gian cố định, dùng self-join theo timestamp offset.

Tài liệu chính thức:

1. [InfluxDB 3 Core — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/) — LAG, counter delta, reset, cumulative increase và tổng theo time interval.
2. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — OVER, PARTITION BY, ORDER BY, LAG và window frame.
3. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — to_unixtime(), DATE_BIN() và hàm thời gian.
4. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — các hàm SQL và window function được hỗ trợ.
5. [InfluxDB 3 Enterprise — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/compare-values/) — ví dụ đối chiếu giá trị và counter trong Enterprise.
