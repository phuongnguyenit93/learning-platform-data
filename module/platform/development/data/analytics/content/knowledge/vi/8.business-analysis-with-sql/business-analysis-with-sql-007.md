# Tách phiên bằng khoảng cách giữa các sự kiện liên tiếp của mỗi người dùng

Một nền tảng cho thuê ghi nhận hàng triệu sự kiện: người dùng mở ứng dụng, tìm tài sản, xem chi tiết, gửi yêu cầu thuê và quay lại sau đó. Nhóm kinh doanh muốn biết **mỗi lần truy cập người dùng thực hiện bao nhiêu hành động**, **bao nhiêu phiên dẫn tới tạo yêu cầu**, và **phiên nào có dấu hiệu gián đoạn**. Tuy nhiên, bảng sự kiện thường không có sẵn mã phiên đáng tin cậy. Nhà phân tích phải tự xác định ranh giới phiên từ chuỗi sự kiện theo thời gian.

Trong **Data Analytics**, việc tách phiên (*sessionization*) là một bước xử lý dữ liệu có ảnh hưởng trực tiếp đến các chỉ số như số phiên, lượt xem trên phiên, thời lượng phiên, tỷ lệ chuyển đổi theo phiên và phân tích phễu. Một cách thực hiện phổ biến bằng SQL là **so sánh thời điểm của mỗi sự kiện với sự kiện ngay trước đó của cùng người dùng**, tạo cờ bắt đầu phiên, rồi cộng dồn cờ thành mã thứ tự phiên. Từ kết quả SQL đã kiểm chứng, nhóm có thể tiếp tục dùng **Python hoặc R** để khám phá phân phối phiên, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm hoặc xây dựng dự báo nhằm hỗ trợ quyết định kinh doanh.

Sau bài học, người học có thể:

- Phân biệt **sự kiện**, **người dùng**, **phiên** và **lần chuyển đổi**.
- Viết quy tắc tách phiên theo ngưỡng không hoạt động, xác định trường hợp đúng bằng ngưỡng và các quy tắc đi kèm.
- Dùng **LAG()**, **PARTITION BY**, **ORDER BY** và **SUM() OVER (...)** để gán phiên cho từng sự kiện trong PostgreSQL.
- Tính số phiên, thời lượng quan sát, số sự kiện và tỷ lệ chuyển đổi theo phiên.
- Kiểm tra những tình huống dễ làm sai kết quả: sự kiện trùng, thứ tự thời gian, đổi ngày, dữ liệu đến muộn, thay đổi định danh và cắt dữ liệu tại ranh giới kỳ.
- Giải thích giới hạn của phương pháp và lựa chọn ngưỡng sao cho phù hợp câu hỏi kinh doanh.

## 1. Phiên là gì và vì sao phải tự định nghĩa?

**Sự kiện (event)** là một bản ghi hành động hoặc trạng thái tại một thời điểm, chẳng hạn tìm kiếm, xem tài sản, nhấn nút gửi hoặc tạo yêu cầu thuê thành công.

**Phiên (session)** là một nhóm sự kiện được xem như một lần tương tác liên tục theo **quy tắc phân nhóm đã thống nhất**. Phiên không phải một thực thể vật lý tự nhiên: hai hệ phân tích có thể tạo số phiên khác nhau nếu quy tắc định nghĩa khác nhau.

Ví dụ, một người dùng:

- 09:00: mở trang chủ.
- 09:10: tìm kiếm.
- 09:40: gửi yêu cầu thuê.
- 10:15: mở lại ứng dụng.

Nếu ngưỡng không hoạt động là **30 phút** và chỉ tạo phiên mới khi khoảng cách giữa hai sự kiện **lớn hơn 30 phút**, ba sự kiện đầu cùng phiên; sự kiện 10:15 bắt đầu phiên mới.

Cần phân biệt:

| Khái niệm | Đơn vị đếm | Câu hỏi điển hình |
| --- | --- | --- |
| Người dùng | Một định danh người dùng theo quy tắc đã chốt | Bao nhiêu người tương tác trong tuần? |
| Sự kiện | Một hành động được ghi nhận hợp lệ | Có bao nhiêu lần xem chi tiết tài sản? |
| Phiên | Một nhóm sự kiện của cùng người dùng theo quy tắc tách phiên | Có bao nhiêu lần tương tác liên tục? |
| Chuyển đổi | Kết quả nghiệp vụ được định nghĩa, chẳng hạn yêu cầu thuê tạo thành công | Bao nhiêu phiên có ít nhất một chuyển đổi? |

**Số sự kiện không phải số phiên.** Một người có thể có nhiều phiên, mỗi phiên có nhiều sự kiện, và một phiên có thể chứa nhiều lần nhấn gửi nhưng chỉ tạo một yêu cầu thuê hợp lệ.

### Vì sao điều này quan trọng với doanh nghiệp?

Một báo cáo nói “tỷ lệ chuyển đổi theo phiên là 40%” cần xác định **mẫu số là những phiên nào**. Nếu thay ngưỡng tách phiên từ 15 thành 60 phút, số phiên có thể giảm dù người dùng không thay đổi bất kỳ hành vi nào. Tỷ lệ chuyển đổi theo phiên có thể tăng chỉ vì **mẫu số được định nghĩa khác**.

Vì vậy, sessionization là một **quyết định đo lường** nằm trước bước khám phá dữ liệu, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm hoặc dự báo.

## 2. Chốt quy tắc nghiệp vụ trước khi viết SQL

Trong bài này, ta sử dụng quy tắc minh họa:

> Với mỗi người dùng, sắp xếp tất cả sự kiện hợp lệ theo thời điểm xảy ra. Sự kiện đầu tiên bắt đầu phiên thứ nhất. Mỗi sự kiện tiếp theo bắt đầu phiên mới **nếu khoảng cách tới sự kiện liền trước lớn hơn 30 phút**. Nếu khoảng cách nhỏ hơn hoặc bằng 30 phút, sự kiện thuộc cùng phiên.

Một quy tắc đầy đủ cần trả lời:

| Thành phần | Quy tắc trong bài | Vì sao phải chốt? |
| --- | --- | --- |
| Định danh | user_id đã được xác thực theo quy tắc nguồn | Không trộn hành vi của các người dùng khác nhau |
| Đơn vị đầu vào | Một sự kiện hợp lệ với event_id duy nhất | Tránh ghi nhận lại cùng hành động nhiều lần |
| Trường thời gian | event_time là thời điểm sự kiện thực sự xảy ra | Không dùng thời điểm nạp để thay thế hành vi |
| Thứ tự | event_time tăng dần, event_id làm khóa phụ ổn định | LAG() phải nhìn thấy một thứ tự xác định |
| Ngưỡng | 30 phút | Thể hiện giả định về một lần tương tác liên tục |
| Điều kiện bắt đầu mới | gap **> 30 phút**, không phải gap **>= 30 phút** | Tránh mâu thuẫn ở đúng ngưỡng |
| Đổi ngày | Không tự ngắt phiên lúc 00:00 | Phiên có thể vượt nửa đêm |
| Thiết bị | Các sự kiện cùng user_id được xét chung | Có thể khác nếu bài toán yêu cầu phiên theo thiết bị |
| Kết quả | Mã phiên theo cặp user_id và session_number | Không gán một số phiên chung cho mọi người |

**Không có ngưỡng 30 phút đúng cho mọi sản phẩm.** Ngưỡng này được dùng phổ biến như một ví dụ về khoảng không hoạt động, nhưng nhóm phải kiểm tra mục đích sản phẩm, hành vi thực và tính nhất quán qua các kỳ.

Một quy tắc thay thế có thể là tạo phiên mới khi **gap >= 30 phút**. Khi ấy hai sự kiện cách nhau đúng 30 phút thuộc **hai phiên** thay vì một. Quy tắc nào cũng thực hiện được bằng SQL; quan trọng là không dùng lẫn trong một báo cáo.

## 3. Phân biệt khoảng không hoạt động và thời lượng phiên

Đây là hai đại lượng khác nhau:

- **Khoảng cách giữa hai sự kiện liên tiếp (inactivity gap):** event_time của sự kiện hiện tại trừ event_time của sự kiện trước cùng người dùng.
- **Thời lượng quan sát của phiên (observed span):** thời điểm sự kiện cuối trừ thời điểm sự kiện đầu trong phiên.

Giả sử một người có sự kiện lúc 09:00, 09:25, 09:50 và 10:15. Với ngưỡng 30 phút, toàn bộ bốn sự kiện nằm trong một phiên vì các khoảng liên tiếp đều bằng 25 phút. Nhưng **thời lượng quan sát của phiên là 75 phút**, lớn hơn ngưỡng 30 phút.

Không được diễn giải “ngưỡng phiên 30 phút” thành “mỗi phiên dài tối đa 30 phút”. Nó chỉ giới hạn **khoảng trống giữa hai sự kiện liên tiếp** khi dùng phương pháp này.

Ngoài ra:

- Phiên chỉ có **một sự kiện** có thời lượng quan sát bằng **0 phút** khi tính MAX(event_time) − MIN(event_time). Điều đó không chứng minh người dùng thực tế rời trang ngay lập tức.
- Phiên có hai sự kiện cách 20 phút không chứng minh người dùng **hoạt động liên tục suốt 20 phút**.
- Nếu muốn đo thời gian tập trung, thời gian đọc, thời gian phát video hay hoạt động tiền cảnh, cần nguồn và định nghĩa bổ sung thay vì coi observed span là **active time**.

## 4. Dữ liệu minh họa: 11 sự kiện của 3 người dùng

Bộ dữ liệu sau **hoàn toàn giả định** cho bài học và được chọn để kiểm tra nhiều trường hợp ranh giới. Thời điểm hiển thị theo **Asia/Ho_Chi_Minh (UTC+07)**.

| user_id | event_id | event_name | Thời điểm sự kiện |
| --- | --- | --- | --- |
| u01 | e01 | home_open | 2027-05-01 09:00 |
| u01 | e02 | search | 2027-05-01 09:10 |
| u01 | e03 | request_created | 2027-05-01 09:40 |
| u01 | e04 | home_open | 2027-05-01 10:15 |
| u01 | e05 | item_view | 2027-05-01 10:20 |
| u02 | f01 | home_open | 2027-05-01 23:50 |
| u02 | f02 | request_created | 2027-05-02 00:05 |
| u02 | f03 | home_open | 2027-05-02 00:36 |
| u03 | g01 | home_open | 2027-05-01 08:00 |
| u03 | g02 | search | 2027-05-01 08:00 |
| u03 | g03 | home_open | 2027-05-01 08:31 |

Đặc điểm cần lưu ý:

1. **u01:** Khoảng từ 09:10 đến 09:40 đúng 30 phút; theo quy tắc **gap > 30**, vẫn cùng phiên. Khoảng 09:40 đến 10:15 là 35 phút, tạo phiên mới.
2. **u02:** Hai sự kiện 23:50 và 00:05 cách nhau 15 phút nên **không bị ngắt tại nửa đêm**. Từ 00:05 đến 00:36 cách 31 phút, tạo phiên mới.
3. **u03:** Hai sự kiện 08:00 có timestamp bằng nhau, được sắp ổn định theo event_id và vẫn cùng phiên. Khoảng 08:00 đến 08:31 là 31 phút, tạo phiên mới.

Giả định **event_id không trùng**, user_id hợp lệ, event_time đáng tin và danh sách đã có đủ sự kiện cần thiết trong phạm vi quan sát.

### Bài toán đầu ra

Cần tạo ít nhất bốn trường ở mức sự kiện:

- **previous_event_time:** Thời điểm của sự kiện liền trước trong cùng user_id.
- **gap_minutes:** Số phút từ sự kiện trước, NULL cho sự kiện đầu tiên của người dùng.
- **new_session_flag:** 1 khi một phiên bắt đầu tại dòng này; 0 nếu nối vào phiên trước.
- **session_number:** Số thứ tự phiên tăng dần **trong từng người dùng**.

Sau đó có thể nhóm theo **(user_id, session_number)** để tính các chỉ số theo phiên.

## 5. Tính bằng tay trước khi viết truy vấn

Áp dụng quy tắc **gap > 30 phút** cho từng người dùng:

| Người dùng | Sự kiện | Gap với sự kiện trước (phút) | Bắt đầu phiên mới? | Phiên của người dùng |
| --- | --- | ---: | ---: | ---: |
| u01 | e01 | — | 1 | 1 |
| u01 | e02 | 10 | 0 | 1 |
| u01 | e03 | 30 | 0 | 1 |
| u01 | e04 | 35 | 1 | 2 |
| u01 | e05 | 5 | 0 | 2 |
| u02 | f01 | — | 1 | 1 |
| u02 | f02 | 15 | 0 | 1 |
| u02 | f03 | 31 | 1 | 2 |
| u03 | g01 | — | 1 | 1 |
| u03 | g02 | 0 | 0 | 1 |
| u03 | g03 | 31 | 1 | 2 |

Với mỗi người dùng, **session_number** chính là tổng lũy kế của new_session_flag theo thứ tự sự kiện.

Ví dụ với u01:

- e01: tổng 1 → phiên 1.
- e02: tổng 1 + 0 = 1 → phiên 1.
- e03: tổng 1 + 0 + 0 = 1 → phiên 1.
- e04: tổng 1 + 0 + 0 + 1 = 2 → phiên 2.
- e05: tổng 2 + 0 = 2 → phiên 2.

Tổng cộng có **6 phiên**, phân bố **2 phiên cho mỗi người dùng**.

Quan trọng: số **session_number = 1** xuất hiện cho u01, u02 và u03 nhưng đó là **ba phiên khác nhau**. Không được chỉ GROUP BY session_number trên toàn bộ dữ liệu; luôn cần ghép với user_id hoặc tạo một mã phiên duy nhất dựa trên khóa đầy đủ.

## 6. SQL PostgreSQL đầy đủ: LAG → cờ phiên → SUM cộng dồn

Đoạn mã dưới đây là **một truy vấn độc lập** trong PostgreSQL. CTE đầu tiên tạo 11 sự kiện giả định; các CTE tiếp theo thực hiện toàn bộ quy trình tách phiên.

~~~sql
WITH events AS (
    SELECT *
    FROM (
        VALUES
            ('u01', 'e01', 'home_open',
                TIMESTAMPTZ '2027-05-01 09:00:00+07'),
            ('u01', 'e02', 'search',
                TIMESTAMPTZ '2027-05-01 09:10:00+07'),
            ('u01', 'e03', 'request_created',
                TIMESTAMPTZ '2027-05-01 09:40:00+07'),
            ('u01', 'e04', 'home_open',
                TIMESTAMPTZ '2027-05-01 10:15:00+07'),
            ('u01', 'e05', 'item_view',
                TIMESTAMPTZ '2027-05-01 10:20:00+07'),
            ('u02', 'f01', 'home_open',
                TIMESTAMPTZ '2027-05-01 23:50:00+07'),
            ('u02', 'f02', 'request_created',
                TIMESTAMPTZ '2027-05-02 00:05:00+07'),
            ('u02', 'f03', 'home_open',
                TIMESTAMPTZ '2027-05-02 00:36:00+07'),
            ('u03', 'g01', 'home_open',
                TIMESTAMPTZ '2027-05-01 08:00:00+07'),
            ('u03', 'g02', 'search',
                TIMESTAMPTZ '2027-05-01 08:00:00+07'),
            ('u03', 'g03', 'home_open',
                TIMESTAMPTZ '2027-05-01 08:31:00+07')
    ) AS v(user_id, event_id, event_name, event_time)
),
ordered_events AS (
    SELECT
        user_id,
        event_id,
        event_name,
        event_time,
        LAG(event_time) OVER (
            PARTITION BY user_id
            ORDER BY event_time, event_id
        ) AS previous_event_time
    FROM events
),
session_flags AS (
    SELECT
        *,
        CASE
            WHEN previous_event_time IS NULL THEN 1
            WHEN event_time >
                previous_event_time + INTERVAL '30 minutes'
                THEN 1
            ELSE 0
        END AS new_session_flag
    FROM ordered_events
),
sessionized_events AS (
    SELECT
        *,
        SUM(new_session_flag) OVER (
            PARTITION BY user_id
            ORDER BY event_time, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS session_number
    FROM session_flags
),
sessions AS (
    SELECT
        user_id,
        session_number,
        MIN(event_time) AS session_start_at,
        MAX(event_time) AS session_end_at,
        COUNT(*) AS event_count,
        BOOL_OR(event_name = 'request_created') AS converted
    FROM sessionized_events
    GROUP BY user_id, session_number
)
SELECT
    user_id,
    session_number,
    TO_CHAR(
        session_start_at AT TIME ZONE 'Asia/Ho_Chi_Minh',
        'YYYY-MM-DD HH24:MI'
    ) AS start_vn,
    TO_CHAR(
        session_end_at AT TIME ZONE 'Asia/Ho_Chi_Minh',
        'YYYY-MM-DD HH24:MI'
    ) AS end_vn,
    event_count,
    ROUND(
        (EXTRACT(EPOCH FROM (session_end_at - session_start_at))
            / 60)::numeric,
        1
    ) AS observed_minutes,
    converted
FROM sessions
ORDER BY user_id, session_number;
~~~

### Giải thích từng CTE

**events:** Nguồn sự kiện ban đầu. Mẫu dùng TIMESTAMPTZ với offset +07 để tránh diễn giải nhầm thời điểm khi chạy ở môi trường có cấu hình múi giờ khác nhau.

**ordered_events:** LAG(event_time) lấy thời điểm của dòng **ngay trước đó trong cùng user_id**, sau khi sắp xếp theo event_time và event_id. Dòng đầu tiên của mỗi user_id nhận NULL.

**session_flags:** Nếu không có sự kiện trước, hoặc sự kiện hiện tại cách sự kiện trước **lớn hơn 30 phút**, gán new_session_flag = 1; ngược lại bằng 0.

**sessionized_events:** SUM(new_session_flag) cộng dồn **trong từng user_id**, theo thứ tự sự kiện, để gán session_number = 1, 2, 3, ...

**sessions:** GROUP BY user_id, session_number để lấy thời điểm đầu/cuối, số sự kiện và đánh dấu phiên có ít nhất một sự kiện request_created.

**SELECT cuối:** Hiển thị thời điểm theo múi giờ Việt Nam, tính khoảng từ sự kiện đầu đến cuối và sắp xếp kết quả cho người đọc.

### Vì sao dùng hai lớp window function?

Trong PostgreSQL, không nên viết một phép LAG() bên trong biểu thức của SUM() OVER(...) cùng cấp SELECT để cố làm hết trong một bước. Việc tách thành ordered_events → session_flags → sessionized_events giúp:

- Giữ SQL hợp lệ và dễ kiểm tra.
- Quan sát từng đầu ra trung gian.
- Tránh nhầm lẫn giữa **so sánh hai sự kiện** và **cộng dồn các ranh giới phiên**.
- Dễ thay ngưỡng mà không thay đổi phần tổng hợp.

### Vì sao cần ROWS BETWEEN ...?

Phép cộng dồn cần diễn ra theo **từng dòng sự kiện**, không theo một khung các dòng có cùng giá trị ORDER BY. Khung:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

diễn đạt rõ: cộng các cờ từ đầu lịch sử người dùng đến **dòng hiện tại**. Dù trong ví dụ event_id là khóa phụ duy nhất giúp thứ tự xác định, việc nêu rõ ROWS vẫn tốt khi biểu diễn tổng lũy kế theo sự kiện. Cần giữ **cùng quy tắc sắp xếp** trong LAG và SUM để không tạo ranh giới trên một thứ tự rồi gán phiên theo thứ tự khác.

## 7. Kiểm tra đầu ra: sáu phiên mong đợi

Khi truy vấn PostgreSQL ở phần trên chạy với đúng 11 dòng giả định, bảng phiên mong đợi là:

| user_id | Phiên | Bắt đầu (giờ VN) | Kết thúc (giờ VN) | Số sự kiện | Thời lượng quan sát (phút) | Có yêu cầu thuê? |
| --- | ---: | --- | --- | ---: | ---: | --- |
| u01 | 1 | 2027-05-01 09:00 | 2027-05-01 09:40 | 3 | 40,0 | Có |
| u01 | 2 | 2027-05-01 10:15 | 2027-05-01 10:20 | 2 | 5,0 | Không |
| u02 | 1 | 2027-05-01 23:50 | 2027-05-02 00:05 | 2 | 15,0 | Có |
| u02 | 2 | 2027-05-02 00:36 | 2027-05-02 00:36 | 1 | 0,0 | Không |
| u03 | 1 | 2027-05-01 08:00 | 2027-05-01 08:00 | 2 | 0,0 | Không |
| u03 | 2 | 2027-05-01 08:31 | 2027-05-01 08:31 | 1 | 0,0 | Không |
| **Tổng** | **6** | — | — | **11** | — | **2 phiên** |

Đối chiếu quan trọng:

- Số sự kiện theo phiên: **3 + 2 + 2 + 1 + 2 + 1 = 11**, bằng nguồn đầu vào.
- Số phiên: **2 + 2 + 2 = 6**.
- Hai phiên có request_created: **u01 phiên 1** và **u02 phiên 1**.
- Phiên **u02 phiên 1 vượt qua nửa đêm** nhưng không bị tách vì gap = 15 phút.
- Phiên có một sự kiện hoặc nhiều sự kiện cùng timestamp có thể có observed_minutes = 0.

Không nên lấy **tổng thời lượng quan sát** để khẳng định thời gian người dùng chủ động sử dụng ứng dụng. Đây chỉ là độ trải dài giữa sự kiện đầu và cuối.

## 8. Tính KPI từ dữ liệu phiên

Sau khi sessionized_events hoặc sessions đã được tạo, nhóm có thể tính:

1. **Số phiên:** COUNT(*) trên bảng sessions, không phải COUNT(*) trên bảng sự kiện.
2. **Số người dùng có phiên:** COUNT(DISTINCT user_id) trên bảng sessions.
3. **Số sự kiện trên phiên:** Tổng sự kiện / số phiên, hoặc phân phối event_count.
4. **Tỷ lệ phiên có chuyển đổi:** Số phiên có ít nhất một sự kiện thành công / tổng số phiên đủ điều kiện.
5. **Thời lượng quan sát:** MIN–MAX theo phiên; có thể báo trung vị và phân phối thay vì chỉ trung bình.
6. **Phân tích phễu theo phiên:** Có sự kiện tìm kiếm, xem chi tiết và tạo yêu cầu theo thứ tự hợp lệ trong cùng phiên hay không.

### 8.1. SQL tính tỷ lệ chuyển đổi theo phiên

Dùng **CTE sessions** đã tạo trong truy vấn đầy đủ ở phần 6, thay **SELECT cuối** bằng:

~~~sql
SELECT
    COUNT(*) AS total_sessions,
    COUNT(*) FILTER (WHERE converted) AS converting_sessions,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE converted)
        / NULLIF(COUNT(*), 0),
        2
    ) AS session_conversion_pct
FROM sessions;
~~~

Với ví dụ:

\[
\text{Tỷ lệ chuyển đổi theo phiên}
= \frac{2}{6}\times100\%
\approx 33,33\%.
\]

KPI này đo **tỷ lệ phiên có ít nhất một request_created** trong tập đã sessionize. Nó **không phải** tỷ lệ người dùng chuyển đổi (2/3 người dùng = 66,67%) và cũng không phải số yêu cầu tạo trên mỗi phiên. Nếu một phiên có ba yêu cầu được tạo, cờ converted vẫn chỉ là **TRUE một lần** cho phiên.

Nếu dùng đơn hàng đã xác nhận từ nguồn giao dịch làm kết quả kinh doanh, cần nối đúng khóa nghiệp vụ với sự kiện hoặc phiên. Không nên mặc định một lần nhấn nút là một yêu cầu thuê đã được tạo thành công.

### 8.2. Gắn ngày báo cáo cho phiên

Giả sử doanh nghiệp báo **số phiên bắt đầu mỗi ngày**. Với bản ghi session_start_at có kiểu TIMESTAMPTZ:

~~~sql
SELECT
    (session_start_at
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS session_start_date_vn,
    COUNT(*) AS started_sessions
FROM sessions
GROUP BY 1
ORDER BY 1;
~~~

**Lưu ý:** Đây là số phiên **bắt đầu** theo ngày địa phương, không phải số phiên **có hoạt động** trong ngày. Phiên u02 bắt đầu ngày 01/05 dù có sự kiện sang ngày 02/05, vì vậy phiên đó được tính vào **ngày 01/05** theo định nghĩa này.

Nếu kinh doanh cần số phiên có hoạt động trong một ngày, đó là phép đo khác: phải xem giao cắt thời gian của phiên với các ngày hoặc hoạt động thực sự xảy ra trong ngày, và có thể tính một phiên ở nhiều ngày. Không được đổi cách tính mà giữ nguyên nhãn KPI.

### 8.3. Phân khúc theo thời điểm nào?

Ví dụ, so sánh tỷ lệ chuyển đổi theo thiết bị hoặc nhóm khách:

- Theo **thiết bị của sự kiện đầu phiên** nếu mục đích là trải nghiệm khi bắt đầu tương tác.
- Theo **thiết bị xuất hiện trong phiên** nếu muốn biết hoạt động đa thiết bị, nhưng một phiên có thể thuộc nhiều nhóm.
- Theo **phân khúc khách tại thời điểm bắt đầu phiên** khi phân tích hành vi lịch sử.

Không dùng thông tin được cập nhật sau khi chuyển đổi để gán nhãn “tại đầu phiên” nếu mục đích là đánh giá yếu tố có trước kết quả. Cần xác định grain của dữ liệu bổ sung để không nhân số phiên khi JOIN.

## 9. Thử thay ngưỡng: KPI có thể thay đổi dù hành vi giữ nguyên

Ngưỡng không hoạt động là một **giả định đo lường**. Với cùng 11 sự kiện, cùng quy tắc “tạo phiên mới khi gap > ngưỡng”:

| Ngưỡng | Số phiên u01 | u02 | u03 | Tổng phiên | Phiên có chuyển đổi | Tỷ lệ phiên chuyển đổi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **15 phút** | 3 | 2 | 2 | **7** | 2 | **28,57%** |
| **30 phút** | 2 | 2 | 2 | **6** | 2 | **33,33%** |
| **60 phút** | 1 | 1 | 1 | **3** | 2 | **66,67%** |

Giải thích:

- Với **15 phút**, gap của u01 từ 09:10 tới 09:40 (30 phút) cũng tạo phiên mới; gap 35 phút cũng vậy. u02 có gap đúng 15 phút ở nửa đêm nên vẫn cùng phiên. Tổng là 7.
- Với **30 phút**, gap đúng 30 phút không tạo phiên mới, nhưng 31 và 35 phút có. Tổng là 6.
- Với **60 phút**, mọi gap liên tiếp của từng người dùng đều không vượt quá ngưỡng, nên mỗi người dùng chỉ còn một phiên, tổng là 3.

Hai phiên có chuyển đổi vẫn là hai nhóm tương tác chứa request_created, nhưng **mẫu số biến đổi mạnh**. Tỷ lệ chuyển đổi theo phiên tăng từ khoảng 28,57% lên 66,67% khi đổi ngưỡng từ 15 lên 60 phút, **không có bằng chứng rằng sản phẩm tốt lên**.

### Chọn ngưỡng như thế nào?

Cân nhắc:

- Chu kỳ sử dụng sản phẩm: đọc nội dung, xem video, đặt thuê, giao dịch tài chính hay làm việc dài.
- Phân bố các khoảng giữa sự kiện liên tiếp, kể cả sự khác nhau theo nhóm người dùng và thiết bị.
- Các chỉ số đầu ra thay đổi ra sao dưới các ngưỡng hợp lý.
- Mức độ tương thích với công cụ đo đã dùng và định nghĩa lịch sử.
- Khả năng so sánh giữa kỳ, phân khúc và nhánh thử nghiệm.

Khi so sánh A/B, nên dùng **cùng một quy tắc sessionization được chốt trước** cho cả hai nhánh. Nếu tính năng mới làm phát sinh nhiều event hơn, ngưỡng dựa trên sự kiện cũng có thể làm thay đổi số phiên được quan sát; cần chú ý tới **tác động lên cơ chế đo lường**, không chỉ thay đổi hành vi thực.

## 10. Chuẩn bị dữ liệu: khử trùng và xác định event hợp lệ

Một bảng event thực thường có retry, trùng ID, thiếu timestamp, dữ liệu client bị sai đồng hồ và các event tự động không đại diện cho tương tác của người dùng.

### 10.1. Xác định chính xác một “event” hợp lệ

Cần ghi rõ:

- **event_id** có duy nhất trên toàn nguồn không? Nếu chỉ duy nhất trong từng hệ thống, cần thêm source_id.
- **user_id** được cấp khi nào, có đại diện cho một cá nhân hay một tài khoản dùng chung?
- **event_time** có phải thời điểm hành vi thực hay thời gian server nhận được?
- Các event nào được phép kéo dài phiên: click, page_view, heartbeat, auto_refresh, background_sync hay push_notification?
- Hệ thống có nhiều phiên bản tracking với ý nghĩa event khác nhau không?
- Có cần lọc hoạt động bot, tự động kiểm thử và lưu lượng nội bộ theo quy tắc đã định nghĩa không?

Một event **heartbeat** chạy nền cứ 10 phút có thể khiến phiên kéo dài hàng giờ dù người dùng đã rời ứng dụng. Nếu mục đích là đo tương tác chủ động, phải xác định những event có được tính là hoạt động làm mới phiên không.

Không nên đưa cả log tự động vào rồi kết luận người dùng tương tác liên tục mà chưa kiểm tra hành vi chúng biểu diễn.

### 10.2. Khử trùng đúng grain trước LAG

Nếu cùng event_id được nạp hai lần với cùng nội dung, việc giữ cả hai có thể tăng event_count. Trong trường hợp trùng timestamp, nó thường không thêm ranh giới phiên, nhưng vẫn làm méo số sự kiện trên phiên và phễu.

Nếu hai dòng cùng event_id có timestamp hoặc event_name khác nhau, **không chọn tùy tiện** một dòng. Cần điều tra chính sách ghi nhận và quy tắc chọn phiên bản đúng từ nguồn.

Có thể tạo một bước chuẩn hóa trước CTE ordered_events:

~~~sql
-- Mẫu ý tưởng: khi đã xác nhận event_id là duy nhất
-- và bản ghi retry là những dòng giống hệt nhau.
WITH clean_events AS (
    SELECT DISTINCT
        user_id,
        event_id,
        event_name,
        event_time
    FROM raw_event_log
    WHERE user_id IS NOT NULL
      AND event_time IS NOT NULL
      AND event_id IS NOT NULL
)
SELECT *
FROM clean_events;
~~~

**SELECT DISTINCT toàn bộ cột không đảm bảo một dòng trên mỗi event_id** nếu các bản sao của cùng ID có trường khác nhau. Khi đó phải đối chiếu bản ghi xung đột và dùng quy tắc chọn nguồn chuẩn; không tự gọi dữ liệu đã sạch.

### 10.3. Không gộp tất cả user_id NULL vào một “người dùng”

Trong SQL, PARTITION BY user_id có thể tạo một partition chứa các dòng user_id NULL. Nếu chúng thuộc nhiều người dùng ẩn danh khác nhau, sessionization sẽ nối sự kiện **không liên quan thành phiên giả**.

Các lựa chọn hợp lệ phụ thuộc sản phẩm và quyền dữ liệu:

- Dùng anonymous_id ổn định trong phạm vi được phép và quy tắc đã công bố.
- Áp dụng sessionization riêng cho nhóm chưa xác định danh tính, nếu có định danh phiên thiết bị tin cậy.
- Loại khỏi chỉ số có yêu cầu định danh, đồng thời báo tỷ lệ bị loại và khả năng thiên lệch.

**Không mặc định COALESCE(user_id, 'unknown') rồi tính một chuỗi phiên cho tất cả khách ẩn danh.**

## 11. Thứ tự sự kiện: LAG phụ thuộc vào cách sắp xếp

LAG() không biết thời gian thực của sự kiện nếu nhà phân tích đưa vào sai trường hoặc không sắp xếp ổn định.

### 11.1. Event time khác ingestion time

Một hành động xảy ra lúc 09:10 có thể được hệ thống nạp lúc 09:15; một hành động khác xảy ra lúc 09:12 nhưng nạp lúc 09:20. Nếu dùng ingestion time, thứ tự và gap có thể khác thứ tự hành vi.

Để tách phiên theo tương tác, thường cần **event time** đáng tin. Ingestion time vẫn cần để kiểm tra độ trễ và lập chính sách chốt dữ liệu.

### 11.2. Sự kiện cùng timestamp

Hai sự kiện của u03 có cùng thời điểm 08:00. Nếu chỉ dùng ORDER BY event_time, thứ tự của chúng có thể không ổn định vì chúng hòa nhau. Thêm **event_id** làm khóa phụ xác định giúp kết quả tái lập.

Tuy vậy, **event_id không nhất thiết phản ánh thứ tự nghiệp vụ** khi các timestamp bằng nhau. Với sessionization theo gap, hai sự kiện cùng thời điểm đều ở cùng phiên nên điều này ít ảnh hưởng ranh giới. Nhưng với phân tích phễu yêu cầu “search trước request_created”, cần thêm nguồn thứ tự đáng tin (chẳng hạn sequence_number từ server) hoặc ghi rõ rằng không đủ độ phân giải thời gian để xác định thứ tự.

### 11.3. Đồng hồ client bị sai

Nếu client gửi event_time trong tương lai, quá khứ hoặc sai múi giờ, chuỗi thời gian có thể vỡ. Các dấu hiệu cần kiểm tra:

- event_time lớn hơn received_at một khoảng không hợp lý.
- Một thiết bị liên tục ghi mốc thời gian thay đổi đột ngột.
- Timestamp dùng đơn vị giây trong một bảng và mili giây trong bảng khác.
- Chuỗi có thời gian trước ngày phát hành phiên bản app hoặc ngoài kỳ hoạt động dự kiến.

Không nên chỉ sắp theo received_at để che giấu lỗi mà vẫn gọi kết quả là “phiên theo thời điểm hành vi”. Nếu phải dùng timestamp thay thế, hãy nêu quy tắc và đánh giá ảnh hưởng đến số phiên.

## 12. Dữ liệu đến muộn có thể ghép lại các phiên đã chia

Một sự kiện được nạp muộn có thể thay đổi cả ranh giới phiên lẫn session_number đã gán trước đó.

Ví dụ, với ngưỡng **30 phút**:

- Hệ thống ban đầu biết sự kiện lúc **09:00** và **09:45**. Khoảng 45 phút làm thành **hai phiên**.
- Sau đó một sự kiện xảy ra lúc **09:25** mới được nạp. Bây giờ hai gap là 25 và 20 phút, nên **cả ba sự kiện thuộc một phiên**.

Điều này cho thấy sessionization tính trên chuỗi sự kiện đã biết tại thời điểm chốt. Nếu có backfill hoặc late event:

- Một phiên có thể bị **ghép** vào phiên trước.
- session_number của các phiên phía sau có thể **thay đổi**.
- Tổng số phiên, thời lượng, chuyển đổi theo phiên và thời điểm bắt đầu/kết thúc có thể thay đổi.

### Vì sao không nên coi user_id + session_number là ID bất biến?

Cặp này xác định phiên **trong một lần tính với một tập dữ liệu cụ thể**. Khi bổ sung sự kiện quá khứ, thứ tự phiên có thể thay đổi. Nếu cần lưu session_id lâu dài để liên kết bảng khác, phải có chính sách quản lý phiên bản dữ liệu, mốc chốt, ánh xạ phiên khi tính lại hoặc cơ chế cấp ID ổn định phù hợp với pipeline.

Một dashboard tái tính hằng ngày có thể thay đổi kết quả kỳ cũ khi log đến muộn; điều này cần được giải thích bằng **thời điểm dữ liệu (as-of)** và chính sách **chốt/điều chỉnh lại**.

### Có thể giải quyết bằng watermark không?

Watermark hoặc khoảng trễ chốt giúp hệ thống xác định thời điểm **phần lớn sự kiện được coi là đã đến**, nhưng không tự đảm bảo không còn sự kiện quá muộn hoặc mất hẳn. Chính sách cần nêu:

- Sự kiện có thể đến muộn tới mức nào được xử lý lại?
- Chấp nhận thay đổi KPI lịch sử tới thời điểm nào?
- Khi late event vượt ngưỡng, báo lỗi, ghi vào vùng cách ly hay tính lại lịch sử?
- Người dùng báo cáo có biết số liệu đang tạm thời hay đã chốt không?

## 13. Ranh giới kỳ báo cáo: không được cắt lịch sử tùy tiện

Giả sử cần đếm phiên **bắt đầu ngày 01/05**. Nếu lọc event_time >= 01/05 00:00 **trước khi LAG()**, một người có sự kiện lúc 30/04 23:50 và 01/05 00:05 sẽ bị xem là bắt đầu phiên mới lúc 00:05, dù thực tế chỉ cách 15 phút.

Đó là **left-censoring ở đầu cửa sổ**: không có thông tin về sự kiện trước điểm bắt đầu.

### Cách lập kế hoạch

1. Xác định trước **đại lượng cần báo cáo**: phiên **bắt đầu trong kỳ**, phiên **có hoạt động trong kỳ** hay **sự kiện thuộc phiên liên quan tới kỳ**.
2. Chọn đủ lịch sử trước kỳ để xác định các ranh giới phiên gần thời điểm bắt đầu.
3. Nếu cần **thời điểm bắt đầu thực của phiên**, việc nhìn lại đúng 30 phút có thể **chưa đủ** vì phiên có thể kéo dài qua nhiều sự kiện, mỗi gap đều nhỏ hơn ngưỡng. Cần đủ lịch sử để truy ngược tới ranh giới đầu phiên hoặc sử dụng trạng thái phiên đã lưu đáng tin.
4. Giữ dữ liệu sau ranh giới cuối kỳ đủ lâu nếu cần biết sự kiện cuối, thời lượng hoặc tính hoàn chỉnh của các phiên bắt đầu gần cuối kỳ.
5. Chỉ sau khi tạo và kiểm tra phiên mới lọc theo **session_start_at** hoặc quy tắc quy kỳ đã chọn.

**Không được mặc định rằng lọc sự kiện của ngày rồi sessionize sẽ cho đúng số phiên bắt đầu trong ngày.** Vấn đề này đặc biệt quan trọng với người dùng hoạt động sát nửa đêm hoặc phiên dài.

### Tại sao không được tách theo DATE(event_time)?

Một truy vấn kiểu PARTITION BY user_id, DATE(event_time) sẽ khởi động lại phiên theo ngày, bất kể khoảng cách giữa hai sự kiện là bao nhiêu. Đây là **phiên theo ngày** (một định nghĩa khác), không phải **phiên theo khoảng không hoạt động liên tiếp**.

Nếu nhu cầu nghiệp vụ thật sự muốn phiên không vượt ngày, có thể định nghĩa thêm ranh giới nửa đêm, nhưng phải nêu rõ vì kết quả sẽ khác quy tắc inactivity.

## 14. Định danh và đa thiết bị: “mỗi người dùng” là ai?

Sự kiện trong app thường có nhiều định danh:

- **user_id:** Tài khoản đã đăng nhập.
- **anonymous_id:** Định danh ẩn danh hoặc phiên thiết bị trước khi đăng nhập.
- **device_id:** Thiết bị, có thể thay đổi hoặc bị giới hạn bởi chính sách.
- **session_id nguồn:** Mã phiên do SDK cung cấp, có định nghĩa và độ tin cậy riêng.

Nếu người dùng tìm kiếm khi chưa đăng nhập rồi đăng nhập để tạo yêu cầu, việc coi hai định danh khác nhau là hai người sẽ tách hành trình. Ngược lại, nếu nhiều người dùng chung thiết bị, gộp tất cả theo device_id có thể trộn hành vi của những người khác nhau.

Trước khi sessionize, cần xác định:

1. Có quy tắc hợp nhất danh tính được phê duyệt không?
2. Có dữ liệu ánh xạ với thời điểm hiệu lực để không dùng thông tin tương lai sai cách không?
3. Quy tắc có phù hợp quyền sử dụng và chính sách riêng tư không?
4. Phân tích cần **phiên theo tài khoản**, **theo thiết bị**, **theo trình duyệt** hay **theo định danh ẩn danh**?
5. Khi một người dùng hai thiết bị đồng thời, phiên có được gộp trên cùng user_id không?

Ví dụ bài này **gộp mọi sự kiện có cùng user_id bất kể thiết bị**. Đây là lựa chọn để minh họa logic SQL, không phải mặc định đúng cho mọi ứng dụng.

Nếu quyết định cần phân tích trải nghiệm **trên từng thiết bị**, có thể thay partition bằng cặp **(user_id, device_id)**. Khi đó, khái niệm phiên đã đổi; tên KPI và định nghĩa cần được cập nhật tương ứng.

## 15. Các trường hợp biên cần kiểm thử

Trước khi đưa SQL vào pipeline, nên tạo bảng nhỏ có kết quả mong đợi và kiểm tra:

| Tình huống | Kết quả với quy tắc gap > 30 phút |
| --- | --- |
| Người dùng chỉ có một sự kiện hợp lệ | Một phiên, event_count = 1, observed span = 0 |
| Hai sự kiện cách nhau **29 phút** | Cùng phiên |
| Hai sự kiện cách nhau **đúng 30 phút** | Cùng phiên |
| Hai sự kiện cách nhau **30 phút 1 giây** | Hai phiên |
| Hai sự kiện cùng timestamp nhưng khác ID hợp lệ | Cùng phiên; dùng khóa phụ để sắp ổn định |
| Hai sự kiện cách nhau 15 phút qua nửa đêm | Cùng phiên |
| Người dùng khác có sự kiện cùng thời điểm | Không được nối với phiên của người kia |
| Có nhiều sự kiện tự động chạy nền | Chỉ làm mới phiên nếu quy tắc event hợp lệ cho phép |
| Event đến muộn nằm giữa hai sự kiện cũ | Có thể ghép hai phiên; cần cơ chế tính lại |
| ID người dùng NULL | Không gộp tất cả vào một partition NULL nếu thực tế là nhiều người |
| Cắt kỳ ngay trước sự kiện đầu tiên quan sát | Phải xét lịch sử trước kỳ để tránh tạo phiên giả |
| Sự kiện trùng ID nhưng khác timestamp | Cần đối chiếu nguồn trước khi khử trùng |
| Thay ngưỡng 15, 30, 60 phút | Số phiên và KPI theo phiên có thể đổi mà hành vi không đổi |

### Các bất biến để tự kiểm tra

Với tập sự kiện đã lọc hợp lệ, mỗi dòng gán chính xác một phiên:

- Tổng event_count của mọi phiên phải bằng số dòng sự kiện hợp lệ **sau khử trùng theo chính sách**.
- Với mỗi user_id có ít nhất một sự kiện, phiên đầu tiên phải có session_number = 1.
- session_number không giảm khi đi theo thứ tự event_time, event_id của cùng người dùng.
- Mỗi sự kiện có new_session_flag = 1 phải là **dòng đầu tiên của một phiên**.
- Nếu gap > ngưỡng thì sự kiện phải bắt đầu phiên mới; nếu gap <= ngưỡng thì cùng phiên với sự kiện liền trước.
- Trong phiên, session_start_at không được sau session_end_at.
- Không được GROUP BY session_number đơn lẻ khi nhiều user_id cùng có phiên 1, 2, 3...
- Khi lọc phiên để báo cáo, phải mô tả chính xác phiên **bắt đầu**, **kết thúc** hay **có hoạt động** trong kỳ.

Nếu một kiểm tra thất bại, cần tìm lỗi ở **định danh**, **sắp xếp**, **cửa sổ thời gian**, **điều kiện event hợp lệ** hoặc **logic cộng dồn**, không chỉ sửa con số tổng cho khớp mong đợi.

## 16. Tối ưu hiệu năng mà không thay đổi nghĩa nghiệp vụ

Với lượng event lớn, các phép LAG và SUM cửa sổ có thể tốn chi phí sắp xếp. Có thể cải thiện bằng cách:

1. **Lọc sự kiện theo điều kiện hợp lệ** trước khi tính phiên, nhưng không cắt mất lịch sử cần xác định ranh giới.
2. **Chỉ lấy cột cần thiết**: user_id, event_id, event_time và các thuộc tính phục vụ KPI.
3. **Có khóa sắp xếp ổn định** và kiểm tra phân bố dữ liệu theo user_id, tránh một người hoặc tài khoản bot có lượng event quá lớn.
4. **Tổ chức phân vùng/đánh chỉ mục** theo khả năng của hệ quản trị và dạng truy vấn thực tế, đo kế hoạch thực thi thay vì suy đoán.
5. **Tính gia tăng có kiểm soát**, lưu trạng thái phiên trước đó nếu cần, nhưng vẫn xử lý được sự kiện đến muộn và tính lại vùng bị ảnh hưởng.
6. **Giữ đầu ra theo grain rõ ràng**: bảng event có session_number, bảng sessions một dòng mỗi cặp user_id–session_number.
7. **Đối chiếu số học** với một tập nhỏ đã được kiểm chứng trước khi chạy trên toàn bộ dữ liệu.

Không nên thay gap tính theo **sự kiện liền trước** thành gap tính theo **sự kiện đầu phiên** chỉ để dùng truy vấn đơn giản hơn: hai định nghĩa có thể cho số phiên rất khác nhau. Cũng không nên chia sẵn dữ liệu thành các khối 30 phút cố định theo đồng hồ, vì đó là *fixed time bucketing*, không phải sessionization theo inactivity.

## 17. Lỗi thường gặp khi triển khai

| Cách làm sai hoặc chưa rõ | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng LAG không có PARTITION BY user_id | So sánh sự kiện của hai người dùng khác nhau | Phân hoạch theo định danh đã chọn |
| Dùng received_at thay event_time nhưng không nêu rõ | Khoảng gap dựa trên độ trễ nạp, không phải hành vi | Chọn thời gian đúng mục tiêu và kiểm tra độ trễ |
| Không có ORDER BY ổn định | Kết quả có thể thay đổi khi có sự kiện cùng timestamp | Thêm khóa phụ được xác minh |
| Đổi **> 30** thành **>= 30** mà không cập nhật định nghĩa | Các gap đúng 30 phút bị xử lý khác | Chốt quy tắc biên, đưa vào kiểm thử |
| PARTITION BY user_id, DATE(event_time) | Tự ngắt phiên qua nửa đêm | Chỉ dùng user_id nếu phiên được phép vượt ngày |
| GROUP BY session_number | Gộp phiên 1 của nhiều người thành một phiên | GROUP BY user_id, session_number |
| Lọc ngày trước LAG mà không có lịch sử | Tạo phiên giả tại đầu kỳ | Sessionize với lịch sử và trạng thái cần thiết rồi lọc phiên |
| Đếm dòng sự kiện để báo số phiên | Mẫu số KPI bị thổi phồng | Tổng hợp một dòng mỗi phiên |
| Xóa trùng event_id tùy tiện khi dữ liệu xung đột | Mất thông tin hoặc giữ timestamp sai | Điều tra nguồn và áp dụng quy tắc giải quyết xung đột |
| Coi NULL user_id là một người dùng | Nối sai nhiều người ẩn danh | Có định danh phù hợp hoặc báo giới hạn |
| Coi observed span là active time | Đánh giá quá mức hoặc quá thấp mức tương tác thực | Dùng nhãn đúng và nguồn đo hoạt động phù hợp |
| Thay ngưỡng giữa hai kỳ hoặc hai nhánh A/B | KPI không còn so sánh cùng định nghĩa | Cố định quy tắc, ghi phiên bản và phân tích độ nhạy |
| Tạo session_id bất biến từ số thứ tự mỗi lần tính | ID thay đổi sau khi backfill | Có chính sách versioning/ánh xạ nếu cần sử dụng lâu dài |
| Tính request_created từ sự kiện nhấn nút | Đồng nhất thao tác với kết quả giao dịch thành công | Đối chiếu sự kiện nghiệp vụ hoặc nguồn giao dịch |

## 18. Bài tập áp dụng

*Tình huống dưới đây độc lập với bộ dữ liệu 11 sự kiện ở phần 4; không cộng dồn các ca.*

Một ứng dụng ghi nhận dữ liệu theo giờ Việt Nam (UTC+07). Mỗi dòng có event_id duy nhất và event_time đáng tin cậy. Không có sự kiện nào khác ngoài bảng, và đã đủ lịch sử để xác định ranh giới của các phiên dưới đây.

| user_id | event_id | event_name | event_time |
| --- | --- | --- | --- |
| A | a1 | home_open | 2027-06-03 10:00 |
| A | a2 | request_created | 2027-06-03 10:30 |
| A | a3 | item_view | 2027-06-03 11:01 |
| A | a4 | search | 2027-06-03 11:15 |
| B | b1 | home_open | 2027-06-03 23:55 |
| B | b2 | request_created | 2027-06-04 00:24 |
| B | b3 | home_open | 2027-06-04 01:00 |
| C | c1 | home_open | 2027-06-03 08:00 |
| C | c2 | search | 2027-06-03 08:00 |
| C | c3 | home_open | 2027-06-03 08:31 |

**Quy tắc chính:** Tạo phiên mới nếu gap giữa hai sự kiện liên tiếp của cùng user_id **lớn hơn 30 phút**; khi timestamp bằng nhau, sắp theo event_id.

Hãy làm lần lượt:

1. Với từng sự kiện, tính gap so với sự kiện liền trước và gán new_session_flag.
2. Gán session_number bằng tổng cộng dồn cờ bắt đầu phiên theo từng user_id.
3. Có bao nhiêu phiên của A, B, C và tổng cộng? Mỗi phiên có bao nhiêu sự kiện?
4. Phiên của B có bị ngắt ở nửa đêm không? Vì sao?
5. Nếu request_created đại diện cho một chuyển đổi, có bao nhiêu phiên chuyển đổi và tỷ lệ phiên chuyển đổi là bao nhiêu?
6. Nếu đổi quy tắc thành **gap >= 30 phút**, tổng số phiên thay đổi thế nào?
7. Nếu chuyển từ 30 phút sang 60 phút với điều kiện gap > ngưỡng, tổng số phiên là bao nhiêu?
8. Viết khung SQL dùng LAG(), CASE và SUM() OVER(...) để tái hiện kết quả, nêu rõ PARTITION BY và ORDER BY.
9. Tại sao không thể kết luận rằng một phiên chỉ có một sự kiện đã kéo dài chính xác 0 giây về mặt trải nghiệm thực?

### Gợi ý tự đối chiếu

Với quy tắc **gap > 30 phút**:

| Người dùng | Sự kiện | Gap (phút) | new_session_flag | session_number |
| --- | --- | ---: | ---: | ---: |
| A | a1 | — | 1 | 1 |
| A | a2 | 30 | 0 | 1 |
| A | a3 | 31 | 1 | 2 |
| A | a4 | 14 | 0 | 2 |
| B | b1 | — | 1 | 1 |
| B | b2 | 29 | 0 | 1 |
| B | b3 | 36 | 1 | 2 |
| C | c1 | — | 1 | 1 |
| C | c2 | 0 | 0 | 1 |
| C | c3 | 31 | 1 | 2 |

Kết quả:

- **A:** 2 phiên (a1–a2 và a3–a4), lần lượt 2 và 2 sự kiện.
- **B:** 2 phiên (b1–b2 và b3), lần lượt 2 và 1 sự kiện. b1–b2 cách nhau 29 phút dù khác ngày, nên **không tách ở nửa đêm**.
- **C:** 2 phiên (c1–c2 và c3), lần lượt 2 và 1 sự kiện.
- **Tổng:** **6 phiên**, **10 sự kiện**.
- Hai phiên chứa request_created là **A phiên 1** và **B phiên 1**. Tỷ lệ chuyển đổi theo phiên = **2/6 ≈ 33,33%**.

Nếu đổi thành **gap >= 30 phút**, khoảng đúng 30 phút giữa a1 và a2 giờ cũng mở phiên mới, nên A có **3 phiên**, B và C vẫn 2 phiên; **tổng = 7 phiên**.

Nếu giữ quy tắc **gap > ngưỡng** nhưng tăng ngưỡng lên **60 phút**, mọi gap của từng người đều không quá 60 phút; A, B, C mỗi người có 1 phiên; **tổng = 3 phiên**.

Khung SQL cần dùng:

~~~sql
WITH ordered AS (
    SELECT
        user_id,
        event_id,
        event_time,
        LAG(event_time) OVER (
            PARTITION BY user_id
            ORDER BY event_time, event_id
        ) AS prev_time
    FROM input_events
),
flagged AS (
    SELECT
        *,
        CASE
            WHEN prev_time IS NULL
              OR event_time > prev_time + INTERVAL '30 minutes'
                THEN 1
            ELSE 0
        END AS is_new_session
    FROM ordered
)
SELECT
    *,
    SUM(is_new_session) OVER (
        PARTITION BY user_id
        ORDER BY event_time, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS session_number
FROM flagged
ORDER BY user_id, event_time, event_id;
~~~

**input_events** trong bài tập là tên bảng giả định chứa đúng dữ liệu đã cho. Phiên có một sự kiện có **observed span = 0** vì không thấy thêm mốc thời gian trong cùng phiên; không đủ bằng chứng để nói người dùng chỉ ở lại đúng 0 giây.

## 19. Checklist trước khi công bố chỉ số theo phiên

- [ ] Đã xác định câu hỏi kinh doanh: đếm phiên bắt đầu, phiên có hoạt động hay phiên chuyển đổi?
- [ ] Định danh người dùng, cách xử lý người ẩn danh và quy tắc đa thiết bị đã rõ.
- [ ] Event hợp lệ, event_id, timestamp và nguồn ghi nhận đã được kiểm chứng.
- [ ] Đã loại hoặc đối soát retry, event trùng và log tự động không phù hợp mục tiêu.
- [ ] Ngưỡng không hoạt động và dấu so sánh **>** hay **>=** đã được thống nhất.
- [ ] LAG() phân hoạch theo đúng đơn vị và sắp xếp theo thời điểm, khóa phụ ổn định.
- [ ] Sự kiện đầu tiên của mỗi người dùng có new_session_flag = 1.
- [ ] SUM() OVER(...) cộng cờ theo từng dòng và đúng thứ tự như LAG().
- [ ] Session được nhận diện bằng cặp khóa đầy đủ, không chỉ bằng số thứ tự phiên.
- [ ] Có kiểm thử đúng ngưỡng, vượt ngưỡng, cùng timestamp, một sự kiện và qua nửa đêm.
- [ ] Đã kiểm soát dữ liệu đến muộn, mốc chốt và khả năng tính lại phiên.
- [ ] Không cắt sự kiện theo ngày trước khi biết phiên thực nếu điều đó phá vỡ lịch sử.
- [ ] Event_count, số phiên, thời lượng và chuyển đổi đã được kiểm tra trên dữ liệu mẫu.
- [ ] Thời lượng quan sát không bị gọi nhầm là thời gian tương tác chủ động.
- [ ] Quy tắc chuyển đổi và mẫu số phiên đủ điều kiện được định nghĩa rõ.
- [ ] Có đánh giá độ nhạy KPI theo ngưỡng và tính nhất quán giữa kỳ hoặc nhánh A/B.
- [ ] Báo cáo ghi phiên bản định nghĩa, múi giờ, kỳ dữ liệu, giới hạn và cách tái lập.

**Ghi nhớ:** Muốn tách phiên bằng SQL, hãy **sắp xếp sự kiện đúng trong từng người dùng → lấy thời điểm liền trước bằng LAG() → đánh dấu khoảng trống vượt ngưỡng → cộng dồn cờ để gán phiên**. Logic này đơn giản nhưng tác động trực tiếp đến số phiên và KPI kinh doanh. Định nghĩa phiên, dữ liệu đầu vào và cách xử lý ranh giới phải nhất quán trước khi dùng kết quả để phân khúc, kiểm định, dự báo hay khuyến nghị hành động.
