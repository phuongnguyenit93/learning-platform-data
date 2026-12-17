# Kiểm thử null, dữ liệu trùng, sự kiện trễ và thay đổi schema

Nhiều pipeline chạy đúng với đầu vào sạch nhưng hỏng khi gặp một trường bị thiếu, một sự kiện được phát lại, dữ liệu đến sau khi cửa sổ đã chốt hoặc một phiên bản schema mới. Các ca này không chỉ yêu cầu pipeline “không bị crash”. Cần biết bản ghi đi đâu, có được tính vào kết quả không, trạng thái có thay đổi đúng không và việc chạy lại có tạo tác động thêm không.

Bài học xây dựng cách kiểm thử bốn nhóm đầu vào đó trong pipeline kho dữ liệu hoặc lakehouse. Các fixture là **ví dụ giáo dục tự tạo**, độc lập với nhau trừ khi có mô tả một chuỗi sự kiện có thứ tự. SQL dùng PostgreSQL 16; các đoạn mã và kịch bản chỉ để minh họa, chưa được thực thi.

Sau bài học, bạn có thể:

- Tạo ca null theo ngữ nghĩa trường bắt buộc và tùy chọn.
- Phân biệt bản phát lại, sự kiện nghiệp vụ khác nhau và xung đột cùng mã.
- Kiểm thử sự kiện trễ bằng thời gian và trạng thái được kiểm soát.
- Kiểm tra schema theo cả hướng tương thích lẫn ý nghĩa dữ liệu.
- Xác định kết quả kỳ vọng ở đầu ra chính, vùng lỗi, metadata và trạng thái lưu.

## 1. Viết hợp đồng trước khi sinh ca biên

“Pipeline xử lý được null” hoặc “có deduplication” chưa đủ để tạo một phép assert. Phải quy định null có được phép không, dùng khóa nào để nhận diện phát lại và trạng thái được giữ trong bao lâu.

Bài học dùng một luồng sự kiện thanh toán đơn giản. Một đơn có thể có nhiều khoản thanh toán hợp lệ, nên nhiều sự kiện khác nhau cùng order_id không tự động là trùng.

### 1.1. Hợp đồng dữ liệu chuẩn hóa

| Trường | Ý nghĩa và điều kiện |
|---|---|
| source_system | Nguồn phát sinh; bắt buộc, không rỗng |
| event_id | Định danh sự kiện trong một nguồn; bắt buộc, không rỗng |
| order_id | Đơn liên quan; bắt buộc, không rỗng |
| event_time | Thời điểm nghiệp vụ, chuẩn hóa thành thời điểm UTC; bắt buộc |
| received_at | Thời điểm được ghi nhận tại ranh giới tiếp nhận đáng tin cậy |
| amount_minor | Số nguyên không âm, bắt buộc; cent trong ví dụ |
| currency | USD hoặc EUR, bắt buộc |
| promo_code | Trường tùy chọn; có thể NULL và không ảnh hưởng phép cộng tiền |
| schema_version | Phiên bản hợp đồng nguồn để chọn reader/adapter |
| delivery_locator | Vị trí lần giao như file/row hoặc partition/offset, phục vụ truy vết |

Khóa sự kiện là **(source_system, event_id)**. Nó khác khóa đơn hàng và khác định danh lần giao.

Mỗi event_id trong cùng nguồn biểu diễn một sự kiện bất biến. Nếu nguồn cần sửa nghiệp vụ, nó phải dùng cơ chế điều chỉnh có định danh hoặc phiên bản được quy định; trong bài, không tự hiểu payload khác cùng event_id là một bản cập nhật hợp lệ.

Các bản phát lại giống nhau sau chuẩn hóa chỉ được tính một lần. Nếu cùng khóa sự kiện có payload nghiệp vụ khác nhau, pipeline phải phát hiện xung đột và giữ phạm vi liên quan theo chính sách, không chọn một bản ngẫu nhiên.

Payload nghiệp vụ để đối chiếu gồm order_id, event_time, amount_minor, currency và promo_code sau chuẩn hóa theo đúng phiên bản hợp đồng. received_at, delivery_locator và mã lần chạy không nằm trong phép so payload, vì chúng có thể đổi khi cùng một sự kiện được giao lại.

### 1.2. Những câu hỏi một test cần trả lời

Mỗi ca nên có Given/When/Then:

~~~text
Given:
    Payload hoặc tệp cụ thể.
    Phiên bản schema, đồng hồ và trạng thái ban đầu đã biết.

When:
    Reader, biến đổi hoặc workflow thật trong phạm vi test được gọi.

Then:
    Đầu ra chính có đúng khóa, giá trị và số lần xuất hiện.
    Bản ghi không được dùng có đúng nơi lưu và lý do.
    Trạng thái, metadata và quyền công bố thay đổi đúng.
    Chạy lại không tạo tác động ngoài hợp đồng.
~~~

Expected phải được tính từ hợp đồng, không gọi lại chính hàm đang kiểm tra để tạo kết quả kỳ vọng. Dữ liệu tổng hợp đủ nhỏ giúp tự đối chiếu bằng tay.

Không chỉ assert số dòng đầu ra. Có đúng hai dòng nhưng giữ sai hai event_id vẫn là lỗi. Cũng không dùng DISTINCT trước mọi assert, vì nó có thể xóa bằng chứng đầu ra bị nhân bản.

### 1.3. Chọn lớp kiểm thử theo rủi ro

| Hành vi | Kiểm thử hẹp có ích | Kiểm tra bổ sung |
|---|---|---|
| Null được phân loại đúng | Unit với fixture | Integration reader để xem missing/parse error có bị đổi thành NULL không |
| Bản phát lại không tăng tổng | Unit hoặc stateful test | Integration với trạng thái đích và retry |
| Sự kiện trễ cập nhật đúng cửa sổ | Test chuỗi trạng thái có thời gian kiểm soát | Integration với engine, checkpoint và sink |
| Schema mới đọc được đúng nghĩa | Test adapter và hợp đồng | Integration writer-reader trên format thật |
| Không công bố lô chưa kiểm tra xong | Test điều khiển | End to end qua workflow và sản phẩm phục vụ |

Mã gọi test có thể ngắn nhưng phạm vi vẫn rộng nếu nó dùng hệ lưu trữ hoặc engine thật. Ghi rõ điều gì được chạy thật và điều gì bị thay bằng stub.

## 2. Kiểm thử null và các dạng thiếu giá trị

### 2.1. Null, trường vắng mặt và lỗi phân tích không giống nhau

Ở payload thô có thể gặp:

~~~json
{"amount_minor": null}
~~~

~~~json
{}
~~~

~~~json
{"amount_minor": "abc"}
~~~

Trường hợp đầu có trường với giá trị null. Trường hợp thứ hai không có trường. Trường hợp thứ ba có giá trị không chuyển được sang kiểu số theo hợp đồng.

Sau reader, cả ba có thể bị biểu diễn thành SQL NULL nếu cấu hình quá dễ dãi. Một unit test chỉ cấp DataFrame đã có kiểu không phát hiện được việc reader làm mất sự khác biệt đó.

Khi sự khác biệt ảnh hưởng xử lý, giữ metadata về sự hiện diện, phiên bản schema, lỗi parse và payload gốc hoặc vị trí nguồn. Test ở ranh giới tiếp nhận phải assert lý do đúng, không chỉ thấy một giá trị NULL.

Các dạng thiếu khác cũng cần chính sách riêng:

| Đầu vào | Có tự động là NULL không? | Điều cần quy định |
|---|---|---|
| Chuỗi rỗng | Không | Cột text nào coi rỗng là thiếu |
| Khoảng trắng | Không | Có trim không; loại khoảng trắng nào |
| Chuỗi "null" | Không | Có phải mã thay thế được nguồn quy định không |
| Số 0 | Không | Có hợp lệ theo nghiệp vụ không |
| NaN hoặc vô cực | Không tương đương SQL NULL | Kiểu số và miền giá trị có cho phép không |
| Mảng rỗng | Không | Khác mảng NULL và phần tử NULL như thế nào |

Không chuẩn hóa mọi giá trị “trông rỗng” thành NULL mà chưa có hợp đồng. Ví dụ event_id có thể phân biệt hoa/thường; tự upper-case hoặc trim quá mức có thể làm hai mã khác nhau bị gộp.

### 2.2. Ma trận ca null độc lập

Dùng một sự kiện hợp lệ cơ sở:

~~~text
source_system = S1
event_id = N1
order_id = O1
event_time = 2024-01-10 10:01:00 UTC
amount_minor = 1000
currency = USD
promo_code = NULL
~~~

Mỗi dòng dưới đây là một biến thể **bắt đầu lại từ sự kiện cơ sở**, không cộng dồn:

| Biến thể | Kết quả kỳ vọng |
|---|---|
| promo_code = NULL | Hợp lệ, amount vẫn 1000 |
| amount_minor = NULL | Không được đưa vào tổng; lỗi amount_required |
| event_id = NULL | Không đủ khóa nhận diện; lỗi event_id_required |
| event_id = '' | Lỗi theo chính sách khóa không rỗng |
| event_time = NULL | Không được tự thay bằng thời gian hiện tại; giữ lỗi |
| currency = NULL | Không tự mặc định USD; giữ lỗi currency_required |
| amount_minor = 0 | Hợp lệ theo hợp đồng không âm, khác với thiếu |
| amount_minor = -1 | Không hợp lệ theo miền, lỗi amount_nonnegative |
| amount_minor thô = "abc" | Lỗi parse ở reader, không gọi là một số âm hoặc số 0 |

Nếu trường tùy chọn có default, test cả trường vắng mặt và explicit null theo quy tắc của format/adapter. Default không tự áp dụng giống nhau cho mọi trường hợp.

Thêm ca mọi bản ghi đều không hợp lệ và ca đầu vào rỗng. Hai ca đều có thể không có đầu ra chính, nhưng metadata khác nhau: một ca có dữ liệu lỗi cần giữ, ca kia có thể là lô rỗng đã được nguồn xác nhận.

### 2.3. Bẫy logic ba giá trị trong SQL

Trong PostgreSQL, so sánh thông thường với NULL cho kết quả UNKNOWN; WHERE chỉ giữ TRUE. IS NULL dùng để kiểm tra thiếu; IS NOT TRUE bắt cả FALSE và UNKNOWN. IS DISTINCT FROM hỗ trợ so sánh có xét NULL. [PostgreSQL 16 — Comparison Functions and Operators](https://www.postgresql.org/docs/16/functions-comparison.html).

Ví dụ này cố ý chỉ kiểm tra miền amount, không diễn tả toàn bộ hợp đồng:

~~~sql
WITH input(record_id, amount_minor) AS (
    VALUES
        ('N1', 1000::bigint),
        ('N2', NULL::bigint),
        ('N3', -1::bigint),
        ('N4', 0::bigint)
)
SELECT record_id, amount_minor
FROM input
WHERE amount_minor < 0;
~~~

Kết quả chỉ có N3. Nếu dùng truy vấn này để tìm mọi dòng vi phạm “bắt buộc và không âm”, N2 sẽ bị bỏ sót.

Có thể tách lý do:

~~~sql
WITH input(record_id, amount_minor) AS (
    VALUES
        ('N1', 1000::bigint),
        ('N2', NULL::bigint),
        ('N3', -1::bigint),
        ('N4', 0::bigint)
)
SELECT
    record_id,
    amount_minor,
    CASE
        WHEN amount_minor IS NULL THEN 'amount_required'
        WHEN amount_minor < 0 THEN 'amount_nonnegative'
        ELSE 'accepted'
    END AS route_reason
FROM input
ORDER BY record_id;
~~~

Expected là N1 và N4 được chấp nhận, N2 thiếu, N3 âm. Test nên so cả định danh và lý do.

Nếu chỉ cần tìm các dòng không thỏa điều kiện kết hợp, có thể dùng:

~~~sql
WHERE (amount_minor >= 0) IS NOT TRUE
~~~

Không dùng COALESCE(amount_minor, 0) để làm test chuyển xanh nếu hợp đồng chưa cho phép thay giá trị thiếu thành 0. Điều đó đổi nghĩa dữ liệu.

### 2.4. Kiểm thử tổng hợp và phép nối có NULL

COUNT(*) đếm dòng; COUNT(cột) đếm giá trị không NULL. SUM bỏ qua NULL; trên tập không có dòng, SUM trả NULL. [PostgreSQL 16 — Aggregate Functions](https://www.postgresql.org/docs/16/functions-aggregate.html).

Với 1000 và NULL, SUM có thể vẫn cho 1000. Tổng có số không chứng minh hai bản ghi đều có amount. Hãy assert cả số đầu vào, số đủ điều kiện, tập lỗi và tổng của tập đã được phép sử dụng.

Đối với phép nối:

- Mã bắt buộc bị NULL phải có test để không bị INNER JOIN làm mất dấu.
- Hai khóa thiếu không tự đại diện cùng một thực thể để nối với nhau.
- Nếu nghiệp vụ cho phép so NULL bằng NULL ở một phép so cụ thể, viết quy tắc đó tường minh.
- NOT IN với tập tham chiếu chứa NULL có thể cho UNKNOWN; test cả danh mục có giá trị thiếu và dùng cấu trúc phù hợp như NOT EXISTS khi cần.

Trong dữ liệu lồng nhau, kiểm tra riêng object vắng mặt, object NULL, trường con NULL, mảng NULL, mảng rỗng và phần tử NULL. Một test ở lớp reader quan trọng khi flatten/explode có thể làm mất hoặc nhân dòng.

## 3. Kiểm thử dữ liệu trùng và phát lại

### 3.1. Xác định đang gọi điều gì là trùng

| Hiện tượng | Có phải phát lại cùng sự kiện? | Cách kiểm thử |
|---|---|---|
| Cùng nguồn, cùng event_id, cùng payload chuẩn hóa | Có theo hợp đồng bài học | Không tăng số sự kiện hoặc tổng |
| Cùng order_id, khác event_id | Không tự động | Cả hai có thể được tính nếu đều hợp lệ |
| Khác nguồn, cùng event_id | Không theo khóa (source, event_id) | Không gộp nhầm |
| Cùng khóa sự kiện, payload khác | Xung đột | Phát hiện, giữ phạm vi; không chọn ngẫu nhiên |
| Cùng bản ghi được ghi đích lại do retry | Tác động lặp ở sink | Đọc trạng thái đích sau retry |
| Hai dòng giống mọi giá trị nhưng event_id khác | Hai sự kiện theo hợp đồng hiện tại | Không tự xóa bằng DISTINCT trên thiếu cột khóa |

Nếu nguồn không có định danh sự kiện ổn định, cần một quy tắc nhận diện khác với giới hạn rõ ràng. Ghép order_id và amount có thể gộp nhầm hai lần thanh toán thật cùng số tiền.

### 3.2. Fixture D: phát lại và trùng tên mã giữa nguồn

Tất cả sự kiện sau là USD, có event_time hợp lệ và trong cùng phạm vi đang xử lý. promo_code đều NULL.

| delivery | source | event_id | order_id | amount_minor | Ý nghĩa |
|---|---|---|---|---:|---|
| R1 | S1 | D1 | O1 | 1000 | Sự kiện đầu |
| R2 | S1 | D1 | O1 | 1000 | Phát lại của R1; metadata giao khác |
| R3 | S1 | D2 | O1 | 2000 | Thanh toán khác của cùng đơn |
| R4 | S2 | D1 | O9 | 500 | Sự kiện khác từ nguồn khác |

Expected sau chuẩn hóa và nhận diện phát lại:

~~~text
Số lần giao:         4
Số sự kiện được tính: 3
Số bản phát lại:      1
Tổng USD-cent:     3500
~~~

Tập khóa được tính phải đúng là (S1,D1), (S1,D2), (S2,D1). Chỉ kiểm tra số 3 không đủ nếu hệ thống giữ nhầm một bản phát lại và bỏ một sự kiện thật.

Nếu khử trùng bằng order_id, O1 có thể bị gộp sai. Nếu chỉ dùng event_id, hai nguồn có D1 có thể bị gộp sai. Nếu dùng toàn bộ dòng gồm received_at hoặc delivery, R1 và R2 không còn giống nhau nên bản phát lại có thể lọt qua.

### 3.3. Fixture xung đột là một ca độc lập

Bắt đầu lại từ fixture D và thêm:

~~~text
R5: source=S1, event_id=D1, order_id=O1, amount_minor=1200
~~~

Giả sử cả năm lần giao được đánh giá **trước lần công bố đầu tiên**. Hai payload khác nhau cho (S1,D1) phải làm cả nhóm đó bị giữ, gồm R1, R2 và R5. R3 và R4 vẫn độc lập theo chính sách cho phép xử lý phần không bị ảnh hưởng của ví dụ.

Expected:

~~~text
Số khóa xung đột:                 1
Các lần giao thuộc nhóm xung đột: 3
Sự kiện không xung đột được tính: 2
Tổng của phần được phép:       2500 USD-cent
~~~

Không gộp 1000 + 1200, cũng không tùy chọn bản nhận đầu hoặc cuối. Chọn “mới nhất theo ingestion_time” chỉ là đúng nếu hợp đồng nguồn thật sự định nghĩa đó là thứ tự phiên bản; trong bài không có quy định ấy.

Nếu xung đột tới sau khi phiên bản cũ đã được công bố, cần một test chuỗi riêng: phát hiện tác động tới kết quả đã dùng, giữ hoặc đánh dấu phiên bản theo chính sách, rồi khôi phục có căn cứ. Không coi việc giữ riêng R5 là bằng chứng tổng chứa R1 trước đó vẫn đúng.

### 3.4. SQL phân biệt một payload với nhiều payload

Đoạn SQL chỉ minh họa fixture đã có kiểu và đã đạt các điều kiện trường bắt buộc. Nó không thay toàn bộ reader hoặc quy trình kiểm tra dữ liệu.

~~~sql
WITH deliveries(
    delivery_id, source_system, event_id,
    order_id, amount_minor, currency
) AS (
    VALUES
        ('R1', 'S1', 'D1', 'O1', 1000::bigint, 'USD'),
        ('R2', 'S1', 'D1', 'O1', 1000::bigint, 'USD'),
        ('R3', 'S1', 'D2', 'O1', 2000::bigint, 'USD'),
        ('R4', 'S2', 'D1', 'O9',  500::bigint, 'USD'),
        ('R5', 'S1', 'D1', 'O1', 1200::bigint, 'USD')
),
canonical AS (
    SELECT DISTINCT
        source_system,
        event_id,
        order_id,
        TIMESTAMPTZ '2024-01-10 10:01:00+00'
            AS event_time,
        amount_minor,
        currency,
        NULL::text AS promo_code
    FROM deliveries
),
payload_counts AS (
    SELECT
        source_system,
        event_id,
        COUNT(*) AS payload_versions
    FROM canonical
    GROUP BY source_system, event_id
),
accepted AS (
    SELECT c.*
    FROM canonical AS c
    JOIN payload_counts AS p
      ON p.source_system = c.source_system
     AND p.event_id = c.event_id
    WHERE p.payload_versions = 1
)
SELECT
    currency,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS amount_minor
FROM accepted
GROUP BY currency;
~~~

Expected là một dòng USD, count = 2, amount = 2500. Nếu bỏ R5 và đánh giá fixture D ban đầu, expected là count = 3, amount = 3500.

Cần truy vấn bằng chứng riêng cho payload_versions > 1 và nối lại các delivery thuộc nhóm đó. Tổng hợp đúng phần còn lại không chứng minh các bản bị giữ đã được lưu đủ.

Trong triển khai, canonical phải bao gồm đầy đủ trường nghiệp vụ cần phân biệt. SELECT DISTINCT chỉ trên event_id và amount có thể che xung đột ở currency hoặc event_time.

Nếu dùng hash để hỗ trợ so payload, quy định cách chuẩn hóa, thứ tự trường, NULL, kiểu số và phiên bản hàm băm. Hai chuỗi JSON khác thứ tự key không nhất thiết khác payload nghiệp vụ. Ngược lại, khác đơn vị hoặc khác nghĩa không được làm thành giống nhau chỉ vì tên trường giữ nguyên.

### 3.5. Các ca trùng cần trải qua ranh giới trạng thái

Một test trên một DataFrame chỉ chứng minh khử trùng bên trong tập đó. Thêm các ca:

- Bản sao nằm ở hai tệp hoặc hai micro-batch khác nhau.
- Bản sao tới sau restart với checkpoint hoặc ledger đã lưu.
- Bản sao được giao lại sau khi tác vụ đã ghi đích nhưng mất phản hồi.
- Bản sao tới sau khoảng lưu trạng thái khử trùng.
- Cùng mã hợp lệ xuất hiện ở nguồn khác.
- Khóa thiếu hoặc lỗi parse không được coi là một nhóm sự kiện hợp lệ.
- Cùng sự kiện được đọc từ schema cũ và mới nhưng chuẩn hóa về cùng payload.

Với trạng thái có TTL, phải biết phạm vi bảo đảm. Nếu khóa đã bị quên, khử trùng trong bộ nhớ không thể chứng minh sự kiện cũ chưa từng được dùng. Cần cơ chế ở đích, ledger bền vững hoặc chính sách xử lý phát lại ngoài khoảng bảo đảm.

Không viết test kỳ vọng “mọi bản sao mãi mãi đều bị loại” nếu hệ thống chỉ giữ khóa trong một khoảng hữu hạn.

Cũng cần phân biệt lịch sử lần giao với trạng thái sự kiện đã được chấp nhận. Một bản ghi lỗi được ghi trong bảng tiếp nhận không có nghĩa nó đã được tính vào tổng; nhưng việc nhận một payload mới cùng mã sau đó có được coi là bản sửa hay xung đột phải theo hợp đồng, không suy ra từ việc bảng đích chưa có mã đó.

### 3.6. Kiểm tra tính lặp lại của sink

Kịch bản integration:

~~~text
Given:
    Fixture D và namespace thử sạch.
When:
    Chạy xử lý, xác minh đích, rồi chạy lại cùng dữ liệu.
Then:
    Tập sự kiện đích vẫn là ba khóa.
    Tổng vẫn 3500 USD-cent.
    Không có thêm dòng aggregate hoặc lần cộng tiền thứ hai.
    Lịch sử xử lý có thể thêm lần thử nhưng không thêm sự kiện nghiệp vụ.
~~~

Đừng chỉ assert rằng kết quả transform của hai lần giống nhau. Writer có thể cộng cùng kết quả vào đích hai lần.

Test nên đọc lại đích qua đường truy cập được sử dụng thật. Nếu dùng upsert, kiểm tra khóa, thứ tự phiên bản và biểu thức update; tên thao tác “merge” không tự bảo đảm retry an toàn.

Một số thuộc tính kiểm thử hữu ích trong phạm vi dữ liệu hợp lệ và trạng thái đã định:

~~~text
Nhân thêm bản phát lại giống nhau -> tập sự kiện và tổng không đổi.

Đổi thứ tự các lần giao trước công bố,
với cùng tập xung đột -> kết luận về nhóm xung đột không đổi.

Chia dữ liệu thành nhiều batch, giữ đúng trạng thái cần thiết
và không đổi điều kiện tiếp nhận -> kết quả cuối khớp tập tương đương.
~~~

Không áp dụng thuộc tính đổi thứ tự một cách vô điều kiện cho dữ liệu trễ: nếu đổi thời điểm nhận hoặc đẩy bản ghi qua hạn chốt, đối tượng kiểm thử đã thay đổi.

## 4. Kiểm thử sự kiện trễ bằng thời gian và trạng thái

### 4.1. Phân biệt ba thời điểm

| Khái niệm | Ý nghĩa |
|---|---|
| Event time | Khi nghiệp vụ xảy ra theo nguồn |
| Received/ingestion time | Khi dữ liệu đến ranh giới tiếp nhận |
| Processing time | Khi một tác vụ hoặc engine xử lý dữ liệu |

Một sự kiện phát sinh lúc 10:04 nhưng nhận lúc 10:12 có thể thuộc cửa sổ 10:00–10:10. Nếu pipeline dùng thời điểm xử lý để chia cửa sổ, nó có thể bị đặt sang cửa sổ khác mà không có lỗi kiểu dữ liệu.

Kiểm thử cần cố định các thời điểm, múi giờ và thứ tự nhận. Không dùng now thực trong expected hoặc sleep để giả lập mười phút nếu có thể điều khiển đồng hồ hay tiến độ nguồn.

### 4.2. Một chính sách ứng dụng có hạn nhận cụ thể

Để có kỳ vọng tính tay rõ, ví dụ này quy định:

1. Cửa sổ event time dài 10 phút, theo UTC, dùng khoảng [start, end).
2. Hạn nhận của mỗi cửa sổ là end + 5 phút.
3. Một sự kiện mới chỉ được đưa vào kết quả online nếu received_at < hạn nhận.
4. Tại đúng hạn nhận, cửa sổ có thể được chốt; sự kiện mới từ thời điểm đó đi đường too_late và được giữ bằng chứng.
5. Sự kiện nhận muộn trong khoảng chờ vẫn cập nhật cửa sổ event time gốc.
6. Sự kiện phát lại đã được chấp nhận được nhận diện trước khi xét hạn nhận; ledger còn đầy đủ trong toàn bộ chuỗi test.
7. Các trường bắt buộc và schema phải hợp lệ trước khi một sự kiện được xét dùng vào tổng.

received_at ở đây được đóng dấu đáng tin cậy tại ranh giới đã định, không phải timestamp tùy ý từ payload. Việc một worker chậm xử lý không được tự đổi timestamp này để làm sự kiện thành nhận đúng hạn hoặc quá hạn.

Đây là **chính sách ứng dụng của ví dụ**, không phải công thức watermark mặc định của Spark hoặc mọi engine streaming.

### 4.3. Fixture L là một chuỗi có thứ tự

Tất cả amount tính bằng USD-cent; mọi payload hợp lệ. Các dòng được đưa vào theo received_at tăng dần:

| Lần giao | event_id | event_time UTC | received_at UTC | amount_minor | Ý nghĩa kỳ vọng |
|---:|---|---|---|---:|---|
| 1 | L1 | 10:01 | 10:01 | 1000 | Nhận vào cửa sổ 10:00–10:10 |
| 2 | L2 | 10:08 | 10:09 | 2000 | Nhận cùng cửa sổ |
| 3 | L3 | 10:04 | 10:12 | 500 | Đến sau end nhưng trước hạn, vẫn nhận |
| 4 | L4 | 10:11 | 10:13 | 3000 | Thuộc cửa sổ 10:10–10:20 |
| 5 | L2 | 10:08 | 10:14 | 2000 | Phát lại giống lần 2, không cộng |
| 6 | L5 | 10:07 | 10:15 | 700 | Đúng hạn nhận, chuyển too_late |
| 7 | L2 | 10:08 | 10:16 | 2000 | Phát lại đã biết, vẫn không cộng |

Tất cả mốc nằm trong ngày 2024-01-10 UTC. Hai cửa sổ có hạn nhận lần lượt là 10:15 và 10:25.

Kết quả cửa sổ thứ nhất:

| Mốc quan sát | Số sự kiện được tính | Tổng | Trạng thái |
|---|---:|---:|---|
| Sau lần 2, trước L3 | 2 | 3000 | Chưa chốt |
| Sau L3 | 3 | 3500 | Chưa chốt |
| Khi chốt tại 10:15 | 3 | 3500 | Chốt theo chính sách |
| Sau lần 7 | 3 | 3500 | Không đổi |

L5 được giữ ở đường quá hạn và không làm tổng online thành 4200. L2 ở lần 5 và 7 không làm tổng tăng; lý do định tuyến là phát lại theo thứ tự kiểm tra đã quy định.

L4 tạo cửa sổ thứ hai count = 1, amount = 3000, chỉ chốt theo hạn riêng. Không đặt L3 vào cửa sổ thứ hai chỉ vì nó được nhận sau 10:10.

### 4.4. Ca biên và điều khiển thời gian

Ngoài fixture L, tạo các ca nhỏ độc lập:

| Ca | Điều cần khẳng định |
|---|---|
| event_time đúng start | Thuộc cửa sổ hiện tại |
| event_time đúng end | Thuộc cửa sổ tiếp theo |
| received_at ngay trước hạn nhận | Được nhận nếu các điều kiện khác đạt |
| received_at đúng hạn nhận | Đi too_late theo chính sách bài |
| received_at sau hạn nhận | Giữ bằng chứng, không sửa tổng online |
| event_time thiếu hoặc không parse được | Không dùng processing time để bù ngầm |
| event_time rất xa tương lai | Theo chính sách kiểm tra timestamp, không tùy ý đẩy tiến độ |
| Cửa sổ không có sự kiện | Phân biệt chưa thấy dữ liệu với cửa sổ rỗng đã hoàn tất |
| Hai nguồn tiến độ khác nhau | Không kết luận đủ chỉ từ một nguồn |
| Restart trước và sau chốt | Kết quả và quyền cập nhật vẫn đúng |

Chọn độ chính xác thời gian phù hợp kiểu dữ liệu và reader. Nếu engine chỉ giữ mili giây, một fixture “trước hạn 1 microsecond” có thể bị làm tròn sang đúng hạn. Integration test cần phát hiện việc mất độ chính xác ảnh hưởng nhánh quyết định.

Cố định timezone và kiểm tra offset. Hai chuỗi có offset khác có thể biểu diễn cùng một thời điểm. Ngược lại, một timestamp không có timezone chưa đủ dữ kiện để suy ra UTC nếu hợp đồng nguồn không nói rõ.

### 4.5. Watermark không phải một đồng hồ đếm phút thực

Watermark là cơ chế tiến độ và quản lý trạng thái theo ngữ nghĩa của engine. Nó không mặc nhiên là “sau end năm phút trên đồng hồ máy thì loại mọi sự kiện cũ”.

Tài liệu Spark 3.5.6 nêu bảo đảm một chiều cho aggregation có watermark: dữ liệu trễ ít hơn độ trễ đã cấu hình so với event time mới nhất đã xử lý sẽ không bị bỏ vì lý do quá trễ. Dữ liệu cũ hơn mức đó có thể được xử lý hoặc bị bỏ, không có bảo đảm ngược lại. [Spark 3.5.6 — Watermarking](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#semantic-guarantees-of-aggregation-with-watermarking).

Vì vậy, không lấy fixture L với hạn received_at cố định rồi giả định withWatermark("event_time", "5 minutes") tự triển khai đúng chính sách đó. Muốn dùng engine, phải thiết kế cách ánh xạ hợp đồng ứng dụng sang các toán tử, điều kiện nhận và đường dữ liệu muộn.

Integration test cho watermark cần ghi rõ:

- Phiên bản engine và truy vấn đang chạy.
- Cột event time, loại cửa sổ và điều kiện giữ trạng thái.
- Thứ tự các batch/sự kiện và tiến độ được quan sát.
- Output mode và cách sink diễn giải cập nhật.
- Trạng thái checkpoint ban đầu.
- Tiêu chí quan sát được bảo đảm, thay vì suy đoán từ thời gian sleep.

Nếu nguồn không tiến thêm, watermark có thể không tiến theo kỳ vọng đồng hồ thực. Test chỉ sleep một lúc rồi chờ đầu ra cuối có thể treo hoặc trở nên không ổn định. Cần điều khiển tiến độ đầu vào theo framework đang dùng và chờ đúng điều kiện với timeout.

Đừng ép một test dữ liệu “quá trễ” phải bị bỏ trong mọi lần chạy khi API không bảo đảm điều đó. Nếu hợp đồng sản phẩm bắt buộc từ chối tại một biên cụ thể, triển khai điều kiện ứng dụng rõ ràng và kiểm thử điều kiện ấy.

### 4.6. Kiểm tra đầu ra cập nhật và đầu ra cuối

Một cửa sổ có thể phát ra nhiều bản cập nhật:

~~~text
Sau L1: count=1, amount=1000
Sau L2: count=2, amount=3000
Sau L3: count=3, amount=3500
~~~

Ba dòng cập nhật không phải ba khoản tiền mới để cộng thành 7500. Sink cần biết đang nhận snapshot cửa sổ, delta hay kết quả cuối.

Test nên assert:

1. Khóa cửa sổ, đồng tiền và phiên bản đúng.
2. Cập nhật thay thế hoặc cộng theo đúng ngữ nghĩa.
3. Đích cuối phản ánh count = 3, amount = 3500.
4. Retry một bản cập nhật không làm tổng tăng.
5. Dữ liệu quá hạn có đường xử lý riêng và có bằng chứng.

Nếu dùng foreachBatch trong Spark, tài liệu mô tả mặc định có bảo đảm ghi at-least-once; muốn tránh tác động lặp cần thiết kế theo batchId và sink phù hợp. Không suy từ tên framework rằng mọi thao tác ghi tùy biến đều chỉ tác động một lần. [Spark 3.5.6 — ForeachBatch](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#foreachbatch).

### 4.7. Dữ liệu quá hạn, backfill và sửa kết quả lịch sử

Chuyển L5 sang too_late không có nghĩa sự kiện nghiệp vụ vô giá trị hoặc phải bị xóa. Nó chỉ không tham gia kết quả online đã chốt theo chính sách này.

Nếu có quy trình sửa lịch sử, cần test riêng:

~~~text
Given:
    Phiên bản online của cửa sổ là 3500,
    L5=700 được lưu ở vùng quá hạn.

When:
    Một quy trình backfill đã được cho phép đọc tập đầy đủ,
    nhận diện phát lại và tạo phiên bản sửa.

Then:
    Phiên bản sửa có ba sự kiện cũ cộng L5:
    count=4, amount=4200.
    Phiên bản online ban đầu và lý do sửa còn truy vết được.
    Chạy lại backfill không cộng thêm 700 lần nữa.
~~~

Đây là một quy trình khác với tự mở lại mọi cửa sổ online. Cần xác định sản phẩm nào dùng phiên bản nào và cách cập nhật bảng phụ thuộc.

Nếu dữ liệu quá hạn đã bị bỏ mà không giữ dấu vết, không thể viết backfill đáng tin chỉ từ phần còn lại. Test cần kiểm tra khả năng tìm lại raw hoặc vị trí nguồn, không chỉ bộ đếm “late_count tăng”.

## 5. Kiểm thử thay đổi schema

### 5.1. Schema gồm cấu trúc, ràng buộc và ý nghĩa

| Lớp | Ví dụ thay đổi | Vì sao cần test |
|---|---|---|
| Cấu trúc | Thêm/bỏ/đổi tên trường, object lồng nhau | Reader có thể không đọc được hoặc tạo NULL |
| Kiểu | integer thành string; tăng precision | Có thể lỗi parse, tràn hoặc mất độ chính xác |
| Ràng buộc | Trường tùy chọn thành bắt buộc | Dữ liệu cũ có thể không đủ điều kiện |
| Miền giá trị | Thêm currency hoặc trạng thái | CASE/ánh xạ có thể xử lý sai |
| Ý nghĩa | amount vẫn integer nhưng đổi cent thành USD | Đọc thành công nhưng số tiền sai hệ số |
| Trạng thái tính toán | Đổi khóa hoặc cấu trúc state | Restart có thể không khôi phục đúng |
| Sản phẩm phục vụ | Đổi grain hoặc tên cột đầu ra | Consumer có thể dùng sai hoặc không truy vấn được |

“Không crash khi thêm cột” chỉ kiểm chứng một phần. Cần biết dữ liệu chuẩn hóa và đầu ra nghiệp vụ có giữ đúng ý nghĩa không.

### 5.2. Fixture phiên bản nguồn

Xét một sự kiện thô v1:

~~~json
{
  "schema_version": 1,
  "source_system": "S1",
  "event_id": "S-01",
  "order_id": "O-01",
  "event_time": "2024-01-10T10:01:00Z",
  "amount_minor": 1250,
  "currency": "USD"
}
~~~

v2 bổ sung promo_code tùy chọn nhưng giữ nguyên đơn vị và nghĩa các trường khác:

~~~json
{
  "schema_version": 2,
  "source_system": "S1",
  "event_id": "S-02",
  "order_id": "O-02",
  "event_time": "2024-01-10T10:02:00Z",
  "amount_minor": 1800,
  "currency": "USD",
  "promo_code": "P10"
}
~~~

Adapter canonical được thiết kế để:

- Đọc v1 với promo_code = NULL.
- Đọc v2 và giữ promo_code nếu có.
- Giữ amount_minor của hai sự kiện lần lượt 1250 và 1800.
- Không tự nhân hoặc chia số tiền chỉ vì schema_version khác.
- Giữ thông tin phiên bản nguồn để giải thích và phát lại.

Nếu hai sự kiện đều hợp lệ, expected tổng là 3050 USD-cent. Đây là expected của hai event_id khác nhau, không phải một ca phát lại.

Một ca riêng dùng cùng event_id và cùng nghiệp vụ dưới hai biểu diễn được phép của v1/v2; nếu cả hai chuẩn hóa về cùng payload, chúng phải được nhận diện là một sự kiện. Phải nêu rõ cách giá trị tùy chọn thiếu ở v1 được so với NULL ở v2.

### 5.3. Kiểm tra tương thích theo hướng

Gọi W1/W2 là writer cũ/mới và R1/R2 là reader cũ/mới. Cần một ma trận:

| Writer dữ liệu | Reader chạy | Câu hỏi |
|---|---|---|
| W1 | R1 | Đường cơ sở còn đúng không? |
| W1 | R2 | Reader mới có đọc lịch sử cũ đúng không? |
| W2 | R1 | Reader cũ còn hoạt động trong giai đoạn triển khai chồng lấn không? |
| W2 | R2 | Luồng mới có cho kết quả đúng không? |

Thông thường, backward compatibility nói đến reader mới đọc dữ liệu cũ; forward compatibility nói đến reader cũ đọc dữ liệu mới. Dù dùng thuật ngữ nào, hãy ghi hẳn cặp writer-reader và các phiên bản được bảo đảm. Tương thích với bản liền trước chưa chứng minh đọc được toàn bộ lịch sử.

Không gọi một thay đổi là “thêm cột nên chắc chắn an toàn”. Nó còn tùy format, reader, default, query projection, schema đích và consumer.

### 5.4. Ví dụ có quy tắc cụ thể: Avro

Để minh họa writer-reader, xét **projection rút gọn**, không phải toàn bộ hợp đồng sự kiện. Avro record Payment v1 có event_id kiểu string và amount_minor kiểu long. Reader v2 thêm promo_code như sau:

~~~json
{
  "type": "record",
  "name": "Payment",
  "fields": [
    {"name": "event_id", "type": "string"},
    {"name": "amount_minor", "type": "long"},
    {"name": "promo_code", "type": ["null", "string"], "default": null}
  ]
}
~~~

Theo quy tắc resolution của Avro 1.11.4, trường writer có nhưng reader không có được bỏ qua; trường reader cần mà writer không có dùng default của reader nếu được khai báo, nếu không sẽ lỗi. Trường được ghép theo tên, không theo vị trí. [Apache Avro 1.11.4 — Schema Resolution](https://avro.apache.org/docs/1.11.4/specification/#schema-resolution).

Với projection này, test reader v2 đọc dữ liệu v1 phải nhận promo_code = NULL. Test reader v1 đọc dữ liệu v2 phải giữ đúng hai trường nó biết. Nullable và default là hai thuộc tính khác nhau; cần kiểm tra cả thiếu trường theo writer schema lẫn giá trị NULL được mã hóa.

Không suy các quy tắc Avro trên sang JSON, Parquet hoặc một reader tùy biến. Integration test phải tạo dữ liệu bằng writer/schema tương ứng, đọc bằng đúng reader/adapter và so expected.

### 5.5. Ma trận thay đổi và kết quả cần chỉ định

| Thay đổi độc lập so với v1 | Expected cần xác định trước |
|---|---|
| Thêm promo_code tùy chọn | Có thể được hỗ trợ như adapter v2 đã nêu |
| Bỏ amount_minor | Không tự sinh tiền bằng 0; từ chối/cách ly theo chính sách |
| amount_minor thành chuỗi "1250" | Chấp nhận chỉ khi có adapter chuyển kiểu được định nghĩa; không mặc định |
| amount_minor thành chuỗi "12.50" | Không ép thành 12 cent; cần hợp đồng mới về đơn vị/kiểu |
| Đổi tên amount_minor thành amount | Cần mapping/phiên bản cụ thể; không tự suy từ tên gần giống |
| Thêm trường bắt buộc không có giá trị cho dữ liệu cũ | Có thể phá reader mới; kiểm tra cặp writer-reader và miền |
| Thêm currency mới | Reader có thể đọc được string nhưng quy tắc miền phải xử lý rõ |
| Giữ nguyên kiểu nhưng đổi cent thành USD | Kiểm tra ngữ nghĩa phải bắt; schema structural có thể không đổi |
| Đổi object lồng nhau hoặc kiểu phần tử mảng | Assert schema lồng và số dòng sau flatten |
| Đổi thứ tự cột trong nguồn | Đọc/ghi theo vị trí có thể sai; kiểm tra mapping |

Không chỉ assert danh sách tên cột. Cần đọc giá trị, kiểu, scale, timezone và grain qua ranh giới thật. Nếu reader “cứu” trường lỗi vào một cột riêng, assert đường đó; không để lỗi được biến thành NULL rồi lọt qua nhánh tùy chọn.

### 5.6. Cũ, mới và lịch sử cùng tồn tại

Một triển khai có thể gặp dữ liệu v1, v2 và một phiên bản cũ hơn trong cùng lô backfill. Test cần:

1. Xác định các phiên bản được hỗ trợ.
2. Giữ định danh writer schema hoặc metadata đủ để chọn adapter.
3. Kiểm tra bản ghi trộn phiên bản trong phạm vi hệ thống cho phép.
4. Từ chối hoặc giữ phiên bản không biết với lý do rõ, không đoán schema từ vài dòng.
5. Kiểm tra đầu ra canonical và schema đích.
6. Kiểm tra consumer đọc phiên bản phục vụ theo hợp đồng.

Suy luận schema từ mẫu đầu tiên có thể bỏ qua một trường chỉ có ở tệp sau. Thay đổi thứ tự tệp hoặc tỷ lệ phiên bản trong fixture giúp phát hiện sự phụ thuộc vào mẫu tình cờ.

Đừng chỉ test dữ liệu mới. Một reader mới có thể chạy tốt hôm nay nhưng hỏng khi phát lại lịch sử. Nếu rollback reader là một khả năng vận hành, phải biết nó có đọc được dữ liệu writer mới đã ghi hay không.

### 5.7. Schema nguồn khác schema trạng thái và schema đích

Thêm một trường nguồn có thể không đổi canonical state. Nhưng thay khóa khử trùng, nhóm tổng hợp hoặc kiểu state có thể ảnh hưởng khả năng restart.

Tài liệu Spark 3.5.6 nêu giới hạn thay đổi truy vấn khi khởi động lại từ checkpoint, gồm thay đổi schema của các toán tử có trạng thái. Vì vậy test schema nguồn chưa đủ để chứng minh checkpoint cũ còn dùng được. [Spark 3.5.6 — Recovery after query changes](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#recovery-semantics-after-changes-in-a-streaming-query).

Cần một kế hoạch và test migration phù hợp: khởi tạo trạng thái cũ bằng phiên bản cũ, dừng theo điểm đã biết, triển khai thay đổi được hỗ trợ, rồi xác minh khôi phục và kết quả. Nếu cần tạo lại state từ raw, kiểm tra việc phát lại không tạo tác động lặp ở đích.

Không xóa checkpoint để làm test xanh rồi coi đó là một ca nâng cấp thành công. Tạo checkpoint mới có thể là một chiến lược hợp lệ, nhưng cần kiểm tra toàn bộ cách khởi tạo lại và bảo vệ đích theo chiến lược đó.

## 6. Kết hợp các ca mà không làm mất nguyên nhân

Bốn nhóm vấn đề thường giao nhau. Một thứ tự xử lý có thể là:

~~~mermaid
flowchart TD
    A["Payload và định danh lần giao"] --> B["Đọc theo phiên bản schema"]
    B -->|Không đọc được| P["Lưu lỗi parse hoặc schema"]
    B --> C["Chuẩn hóa và kiểm tra trường bắt buộc"]
    C -->|Không đủ điều kiện| Q["Cách ly có lý do"]
    C --> D["Nhận diện phát lại hoặc xung đột"]
    D -->|Phát lại đã biết| R["Ghi nhận lần giao, không tính lại"]
    D -->|Xung đột| X["Giữ phạm vi và đánh giá tác động"]
    D -->|Sự kiện mới| E["Xét cửa sổ và chính sách trễ"]
    E -->|Quá hạn| L["Đường dữ liệu muộn"]
    E -->|Được nhận| F["Cập nhật kết quả và ghi đích"]
    F --> G["Kiểm tra và công bố phiên bản"]
~~~

Đây là thứ tự của mô hình minh họa, không phải cấu trúc bắt buộc cho mọi engine. Khi nhóm chọn thứ tự khác, phải xác định việc đó ảnh hưởng lý do định tuyến, trạng thái và kết quả ra sao.

### 6.1. Các ca kết hợp có giá trị cao

| Ca kết hợp | Rủi ro cần bắt | Kỳ vọng cần định nghĩa |
|---|---|---|
| Bản phát lại v1 được giao lại dưới v2 | Hash theo raw bytes coi thành hai sự kiện | Canonical payload tương đương không tăng tổng |
| Schema mới bỏ trường bắt buộc | Reader tạo NULL rồi lọc mất | Có lỗi schema/thiếu theo hợp đồng, không mất dấu |
| Sự kiện quá hạn có amount NULL | Chỉ ghi late rồi mất lỗi trường | Lý do theo thứ tự kiểm tra; dữ liệu không lọt vào tổng |
| Phát lại sau chốt cửa sổ | Cộng lại vào kết quả đã chốt | Không thêm tác động; state/ledger và sink bảo đảm phạm vi |
| Xung đột event_id đến muộn | Bị bỏ như bản sao hoặc late thông thường | Ghi nhận xung đột và đánh giá kết quả đã dùng |
| Restart sau khi đã ghi đích | Đọc lại nguồn và tăng tổng | Retry giữ đúng trạng thái đích |
| Đổi đơn vị nhưng giữ tên/kiểu | Tương thích schema nhưng sai giá trị | Expected nghiệp vụ bắt được hệ số sai |
| Khóa NULL trên nhiều bản ghi | Gộp tất cả thành một “sự kiện” | Giữ từng lần giao lỗi; không tạo khóa hợp lệ giả |

Một ca nhiều lỗi có thể có một lý do định tuyến chính và nhiều kết quả quy tắc. Hãy mô tả cách lưu cả hai nếu cần. Ví dụ bản ghi chưa parse được amount không thể được đánh giá phép so không âm theo cùng cách với một số âm đã parse.

Đừng kiểm tra mọi tổ hợp bằng tích Descartes của toàn bộ biến thể nếu không có giá trị. Bắt đầu bằng từng cơ chế độc lập, sau đó chọn giao điểm nơi thứ tự xử lý, state hoặc thông tin bị mất có thể làm thay đổi kết quả.

### 6.2. Giữ fixture và expected có thể tái hiện

Một cấu trúc mô tả test nên gồm:

~~~text
test_id
contract_version
fixture_version
input_payloads hoặc tệp có schema cụ thể
writer_schema và reader/adapter_version
trạng thái ban đầu, ledger và checkpoint cần thiết
timeline: event_time, received_at và các bước điều khiển
expected_output
expected_routes và lý do
expected_state hoặc điều kiện trạng thái
expected_publication
engine/config_version khi liên quan
~~~

Các thuộc tính thời gian không nên bị thay bằng “hôm nay” nếu mục tiêu là một ca biên cụ thể. Các định danh test cũng không nên va chạm với namespace khác khi chạy song song.

Với fixture tuần tự, lưu cả thứ tự và ranh giới batch khi chúng ảnh hưởng ngữ nghĩa. Với fixture không có thứ tự theo hợp đồng, test không nên phụ thuộc thứ tự trả dòng.

### 6.3. Assertion cho bốn lớp kết quả

**Đầu ra chính:** so khóa, giá trị, số lần xuất hiện và schema. Nếu không có yêu cầu thứ tự, so đa tập hoặc sắp xếp theo khóa ổn định trước khi đối chiếu.

**Đường dữ liệu không dùng:** assert tập định danh, payload/vị trí nguồn và lý do. “Quarantine có 2 dòng” chưa đủ khi hai dòng bị cách ly có thể sai.

**Metadata và đối soát:** số lần giao, số sự kiện được tính, số phát lại, số xung đột, số lỗi đọc và số quá hạn. Tránh cộng các bộ đếm chồng lấn mà không có định nghĩa.

**Trạng thái và công bố:** có đủ điều kiện sử dụng hay chưa, phiên bản nào được đọc, ledger/checkpoint có khôi phục được, retry có giữ đúng kết quả đích không.

Một test pass ở đầu ra chính nhưng không giữ được dữ liệu lỗi chưa chứng minh khả năng điều tra hay backfill. Một test có log đúng nhưng công bố sai phiên bản cũng chưa đạt hành vi sản phẩm.

### 6.4. Không đánh đồng thất bại dữ liệu với thất bại kiểm tra

Nếu không đọc được schema registry, danh mục hoặc snapshot cần thiết, đó có thể là ERROR của quy trình kiểm tra. Nó không tự có nghĩa từng bản ghi sai và cũng không có nghĩa “0 dòng lỗi”.

Định nghĩa trạng thái chờ, lỗi và chưa đánh giá. Khi một bước bắt buộc không hoàn tất, test end to end cần xác nhận cổng công bố xử lý đúng, thay vì để pipeline báo thành công vì tập lỗi chưa được tạo.

### 6.5. Quan sát lỗi rõ ràng và bảo vệ dữ liệu thử

Khi assertion thất bại, bằng chứng nên nêu được:

- Bản ghi thiếu, thừa hoặc khác giá trị.
- Route/lý do thực tế so với kỳ vọng.
- Writer-reader và phiên bản hợp đồng liên quan.
- Event time, received_at, cửa sổ và tiến độ quan sát.
- Mã run, phiên bản đầu ra và trạng thái lưu.
- Lỗi thực thi nếu chưa tạo được actual.

Dùng namespace thử riêng và dữ liệu tổng hợp khi có thể. Cleanup chỉ dọn đối tượng test đã tạo, giữ bằng chứng cần thiết theo chính sách. Không chạy lại đến khi xanh rồi bỏ qua các lần thất bại không giải thích được; ca thời gian hoặc state không ổn định thường báo một giả định kiểm thử còn thiếu.

## 7. Bài tập tự kiểm tra

Các câu là các tình huống độc lập. Không cộng dồn biến thể giữa câu, trừ timeline được nêu rõ.

### Câu 1 — Null có bị bỏ sót không?

Dữ liệu:

| record_id | amount_minor |
|---|---:|
| A | 1200 |
| B | NULL |
| C | -200 |
| D | 0 |

Hợp đồng yêu cầu số tiền bắt buộc và không âm.

1. WHERE amount_minor < 0 trả những khóa nào?
2. Tập vi phạm hợp đồng thực sự gồm những khóa nào?
3. Tập được phép đưa vào tổng gồm những khóa nào, tổng bao nhiêu?
4. Nếu dùng COALESCE(amount_minor, 0) trước kiểm tra, điều gì bị che?
5. Cần thêm integration test nào nếu dữ liệu B có thể đến từ trường vắng mặt hoặc chuỗi không chuyển được?

### Câu 2 — Khử trùng theo khóa nào?

Dùng fixture D:

1. Tính số sự kiện và tổng sau xử lý đúng.
2. Vì sao khử trùng theo order_id là sai?
3. Vì sao khử trùng chỉ theo event_id là sai?
4. Khi thêm R5 xung đột trước công bố, tập khóa nào được tính và tổng là bao nhiêu?
5. Vì sao ROW_NUMBER() theo thời điểm nhận rồi giữ dòng cuối chưa đủ căn cứ để giải quyết xung đột?

### Câu 3 — Theo dõi timeline sự kiện trễ

Dùng fixture L và chính sách received_at < end + 5 phút:

1. L3 thuộc cửa sổ nào và có được tính không?
2. L5 đúng 10:15 có được cập nhật kết quả online không?
3. Tổng cửa sổ đầu sau tất cả các lần giao là bao nhiêu?
4. L2 nhận lại lúc 10:16 có làm tăng tổng không, dựa trên giả định trạng thái nào?
5. Quy trình backfill nhận thêm L5 phải tạo count và amount nào?
6. Nếu dùng Spark watermark 5 phút mà không thêm logic khác, có thể tự suy rằng mọi sự kiện chậm quá 5 phút theo đồng hồ máy sẽ bị loại không?

### Câu 4 — Hướng tương thích và ý nghĩa

Xét một writer v2 thêm promo_code tùy chọn và một reader v2 được thiết kế đọc được v1:

1. Cặp W1–R2 kiểm tra hướng nào?
2. Cặp W2–R1 kiểm tra điều gì?
3. Vì sao phải thử actual payload qua writer-reader thật thay vì chỉ so tên cột?
4. Một nguồn vẫn ghi amount_minor kiểu integer nhưng từ nay số 12 nghĩa là 12 USD thay vì 12 cent. Kiểm tra schema structural có chắc phát hiện không?
5. Expected nghiệp vụ nào giúp phát hiện sai lệch đơn vị?

### Câu 5 — Phát lại xuyên phiên bản schema

Một sự kiện gốc v1 có event_id = X1, amount_minor = 1250 và không có promo_code. Bản giao lại v2 vẫn là X1, giữ cùng các trường nghiệp vụ khác và promo_code = NULL.

Adapter đã được định nghĩa để hai payload chuẩn hóa tương đương.

1. Có bao nhiêu sự kiện được tính và tổng bao nhiêu?
2. Vì sao hash trực tiếp toàn bộ raw JSON có thể cho kết quả sai?
3. Nếu promo_code ở bản v2 lại là "P10" và hợp đồng coi nó là một trường trong payload bất biến, cần xử lý thế nào?
4. Nếu hai bản nằm ở hai lần chạy cách nhau bởi restart, test cần thêm thành phần nào?

### Câu 6 — Lỗi bị giấu sau reader

Một reader nhận ba payload amount: null, trường vắng mặt và "abc". Cấu hình hiện tại biến cả ba thành amount_minor = NULL. Pipeline sau đó loại NULL bằng WHERE amount_minor IS NOT NULL, không giữ dữ liệu lỗi.

Một test chỉ assert rằng bảng phục vụ không có NULL và job success.

Hãy nêu:

- Vì sao test có thể pass dù pipeline mất dữ liệu.
- Các assertion về reader và đường lỗi cần bổ sung.
- Khi nào có thể chấp nhận gộp nhiều dạng thiếu thành cùng một cách biểu diễn.
- Thông tin phải giữ để vẫn điều tra và tái xử lý được.

## 8. Gợi ý tự đối chiếu

### Câu 1

WHERE amount_minor < 0 chỉ trả C. Vi phạm hợp đồng là B và C. A và D được tính, tổng 1200.

Thay NULL bằng 0 làm B trông hợp lệ và tăng số bản ghi được coi là đủ số tiền dù thực tế chưa biết giá trị. D = 0 là một giá trị thật hợp lệ, khác B.

Cần test reader bằng payload thô có trường explicit null, trường vắng mặt và chuỗi sai kiểu. So route và metadata để bảo đảm các trường hợp được diễn giải đúng theo hợp đồng; không chỉ cấp bảng đã có kiểu với NULL.

### Câu 2

Fixture D có ba khóa (S1,D1), (S1,D2), (S2,D1), tổng 3500 USD-cent.

order_id không phải khóa sự kiện: D1 và D2 của S1 là hai khoản thanh toán cùng O1. event_id không đủ khi mã chỉ duy nhất trong từng nguồn: D1 của S2 không phải D1 của S1.

Khi R5 xung đột được phát hiện trước công bố, nhóm (S1,D1) bị giữ. Hai khóa được tính là (S1,D2) và (S2,D1), tổng 2000 + 500 = 2500.

Giữ dòng nhận cuối chỉ dựa trên thứ tự vận chuyển. Nó không chứng minh payload 1200 là bản sửa có thẩm quyền; hợp đồng trong bài không cho phép sửa bằng cách đó.

### Câu 3

L3 có event_time 10:04 nên thuộc [10:00,10:10). Nó được nhận lúc 10:12, trước hạn 10:15, nên được tính.

L5 nhận đúng 10:15 không thỏa điều kiện nhỏ hơn hạn. Nó đi đường too_late, không đổi kết quả online.

Cửa sổ đầu có L1 + L2 + L3: count = 3, amount = 1000 + 2000 + 500 = 3500. Hai bản phát lại L2 không làm tăng tổng vì ledger đã chấp nhận sự kiện còn đầy đủ trong chuỗi test, và sink không ghi tác động lặp.

Backfill độc lập có L5 sẽ cho count = 4, amount = 4200 nếu nó được phép sửa lịch sử và nhận diện phát lại đúng.

Watermark không phải phép kiểm tra độ trễ theo đồng hồ máy như chính sách của bài. Phải xét ngữ nghĩa engine, tiến độ event time, state và truy vấn; không tự suy một biên loại bỏ mà engine không bảo đảm.

### Câu 4

W1–R2 kiểm tra reader mới đọc dữ liệu cũ; W2–R1 kiểm tra reader cũ đọc dữ liệu mới trong giai đoạn tồn tại đồng thời hoặc rollback.

Reader có thể bỏ trường, áp default, cast sai hoặc mất độ chính xác dù tên cột nhìn đúng. Test phải so schema và giá trị qua format thật, cùng đầu ra canonical.

Nếu kiểu và tên giữ nguyên nhưng đơn vị đổi, kiểm tra cấu trúc có thể hoàn toàn pass. Cần expected theo hợp đồng đơn vị. Ví dụ một khoản 12,50 USD phải chuẩn hóa thành 1250 cent; nếu thực tế cho 12 hoặc 125000, assertion giá trị sẽ phát hiện.

Không sửa expected để khớp dữ liệu mới trước khi xác nhận nguồn đã thay hợp đồng và adapter cần cập nhật thế nào.

### Câu 5

Có một sự kiện X1, tổng 1250 USD-cent. Khác schema_version, trường thiếu so với explicit null, thứ tự key hoặc metadata giao có thể làm raw JSON khác nhau mà canonical nghiệp vụ vẫn tương đương.

Nếu promo_code = "P10" làm payload khác theo hợp đồng bất biến, đây là xung đột cùng event_id. Không tự coi đó là một sự kiện mới hoặc chọn bản mới hơn chỉ vì v2 có số phiên bản schema lớn hơn. Phiên bản schema không phải phiên bản nghiệp vụ.

Qua restart, cần state/ledger và đích thật hoặc cơ chế khôi phục tương ứng trong integration test. Unit test trên một tập hợp hai dòng chưa chứng minh sự kiện đã được tính ở lần trước vẫn được nhận diện.

### Câu 6

Sau khi reader tạo NULL, WHERE loại cả ba dòng nên bảng phục vụ không có NULL và job vẫn success. Assertion không phát hiện dữ liệu biến mất, cũng không biết vì sao nó biến mất.

Cần kiểm tra số và định danh lần giao đã nhận, kết quả parse, dấu vết trường vắng mặt nếu có ý nghĩa, tập bản ghi bị giữ và lý do. Cần đối soát đầu vào với các nhánh rời nhau theo thiết kế; số vi phạm có thể lớn hơn số bản ghi nếu một bản ghi có nhiều lỗi.

Có thể gộp các dạng thiếu khi hợp đồng đã quyết định chúng có cùng ý nghĩa cho bước sau. Tuy vậy, lỗi chuyển kiểu không nên bị xóa dấu vết nếu nhóm còn cần điều tra hoặc sửa nguồn.

Giữ payload gốc hoặc vị trí nguồn có phiên bản, delivery_locator, schema/adapter version, mã lỗi và mã lần chạy. Khi có bản sửa hay adapter mới, tái xử lý cần tránh ghi tác động lặp và cần kiểm tra lại đầu ra.

## 9. Tài liệu tham khảo

- [PostgreSQL 16 — Comparison Functions and Operators](https://www.postgresql.org/docs/16/functions-comparison.html): NULL và các phép so sánh.
- [PostgreSQL 16 — Aggregate Functions](https://www.postgresql.org/docs/16/functions-aggregate.html): COUNT, SUM và cách xử lý giá trị thiếu.
- [Spark 3.5.6 — Structured Streaming Programming Guide](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html): watermark, trạng thái, đầu ra và khôi phục.
- [Apache Avro 1.11.4 — Specification](https://avro.apache.org/docs/1.11.4/specification/): writer-reader schema resolution.
