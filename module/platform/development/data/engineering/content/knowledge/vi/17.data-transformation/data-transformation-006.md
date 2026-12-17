# Tổng hợp, pivot, unpivot và biến đổi cấu trúc

Một bảng được đưa từ dạng dài sang dạng rộng có thể dễ đọc hơn, nhưng không tự giữ nguyên mọi thông tin. Nếu pivot dùng SUM, các dòng chi tiết đã bị gộp. Nếu unpivot bỏ giá trị 0, một mặt hàng khuyến mại có thể biến mất mà tổng tiền vẫn không đổi. Nếu flatten hai mảng độc lập trong cùng một dòng, số row có thể tăng theo tích và nhân các metric.

Thiết kế biến đổi cấu trúc cần bắt đầu từ grain, key và nghĩa của measure. Bài này trình bày cách tổng hợp, pivot/unpivot, xử lý null và dữ liệu lồng nhau để đầu ra warehouse/lakehouse vẫn có thể đối soát, dùng được trong Spark, SQL, dbt và quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả grain/key trước và sau một phép biến đổi.
- Chọn aggregate phù hợp với metric cộng được, tỷ lệ hoặc distinct.
- Thiết kế pivot/unpivot có điều kiện membership và schema rõ.
- Phân biệt zero, NULL và tổ hợp dimension không có record.
- Giải thích điều kiện đảo ngược và thông tin đã mất khi tổng hợp.
- Flatten nested data mà không nhân measure hoặc mất parent không có child.
- Đối soát count, sum, key và presence ở từng giai đoạn.

Các bảng và con số là giả định học tập tự chứa. SQL dùng để diễn tả logic; các cú pháp PIVOT/UNPIVOT/nested cụ thể cần ánh xạ theo dialect và engine triển khai.

## 2. Grain và key quyết định nghĩa của bảng

### 2.1. Một dòng đại diện điều gì

Ở bảng chi tiết, một dòng có thể là một sale line. Sau GROUP BY, nó có thể đại diện một ngày–cửa hàng–kênh. Sau pivot, một dòng có thể là một ngày–cửa hàng với nhiều measure columns theo kênh.

Nếu không ghi lại sự đổi grain, downstream có thể COUNT số dòng rộng rồi gọi đó là số giao dịch, hoặc join một aggregate vào detail rồi SUM lặp lại aggregate.

### 2.2. Key đầu ra cần rõ

Ví dụ:

```text
Detail key: source/tenant/line_id
Long aggregate key: business_date/store/channel
Wide aggregate key: business_date/store
Unpivot observed aggregate key: business_date/store/channel
```

Unpivot bảng aggregate chỉ trả lại grain aggregate nếu dữ kiện còn đủ. Nó không tự tạo lại line_id đã bị GROUP BY bỏ đi.

### 2.3. Dimensions khác measures

Dimensions xác định nhóm, như ngày, cửa hàng, kênh. Measures là đại lượng được tính, như amount, quantity, source line count.

Một mã cửa hàng đọc được thành số vẫn là dimension/identity, không nên SUM. Một business version cũng không tự là metric để lấy MAX thay cho toàn bộ quy tắc chọn trạng thái.

### 2.4. Hợp đồng phải nói phần không có dữ liệu

Với một tổ hợp ngày/cửa hàng/kênh, không có dòng có thể là không có hoạt động trong input, kênh không áp dụng, nguồn chưa đủ hoặc một phạm vi không được thu thập. Không tự chọn một nghĩa chỉ vì pivot tạo NULL.

Nếu sản phẩm muốn hiển thị 0 cho không có hoạt động sau khi đủ nguồn, cần điều kiện completeness tương ứng và vẫn nên giữ metadata presence khi cần đối soát.

## 3. Tổng hợp đúng theo loại metric

### 3.1. Metric cộng được

SUM amount của các giao dịch độc lập cùng currency/đơn vị có thể cộng qua những nhóm không chồng. Quantity và count line cũng có thể cộng trong phạm vi disjoint phù hợp.

Nếu input là ảnh trạng thái cập nhật, SUM mọi ảnh không tự là tổng hiện hành. Nếu nhóm chồng như sliding windows, cùng event có thể đóng góp nhiều lần theo định nghĩa; không cộng các nhóm như các kỳ độc lập.

### 3.2. Trung bình cần numerator và denominator

Để gộp average của các nhóm có số record khác nhau, giữ SUM và COUNT. Trung bình của hai giá trị average không tự là average của tập hợp.

Tỷ lệ cũng cần numerator/denominator thích hợp. Ví dụ conversion rate của nhiều nhóm không tự bằng trung bình không trọng số của từng rate.

### 3.3. Distinct và các phép không cộng trực tiếp

COUNT DISTINCT cửa hàng trên toàn kỳ không bằng tổng distinct cửa hàng mỗi ngày nếu cùng cửa hàng xuất hiện nhiều ngày. Median/quantile hoặc một số trạng thái tổng hợp khác cũng cần raw/state hoặc thuật toán hợp nhất đúng semantics.

Không suy một aggregate có cùng tên hàm là có thể cộng scalar để migrate hoặc roll up. Cần biết tính chất của metric và dữ kiện đã giữ.

### 3.4. COUNT có nhiều nghĩa

COUNT(*) ở bảng chi tiết có thể là số line, ở bảng aggregate là số nhóm, sau unpivot là số cell. COUNT(field) có thể loại NULL, còn SUM source_line_count giữ một nghĩa khác.

Đặt tên rõ như line_count, group_count, observed_cell_count. Không dùng một nhãn count chung qua nhiều grain rồi kỳ vọng người dùng tự hiểu.

## 4. Bộ dữ liệu bán hàng tự chứa

### 4.1. Hợp đồng nguồn

Có nguồn SHOP_A, tenant T01, tám sale line duy nhất ở hai ngày và hai cửa hàng HN/HCM. Channel thuộc ONLINE hoặc STORE. Business date đã được xác định theo hợp đồng của nguồn, không phải timestamp cần đoán múi giờ trong bài.

Amount là VND nguyên của từng dòng bán độc lập; quantity là số đơn vị trên line. Không có duplicate, refund, update/delete, currency khác hoặc dữ liệu lỗi trong bộ chuẩn. Một line khuyến mại có amount 0 và quantity 1 là hợp lệ.

### 4.2. Bảng chi tiết

| Line ID | Business date | Store | Channel | Quantity | Amount, VND |
|---|---|---|---|---:|---:|
| L1 | 2026-06-15 | HN | ONLINE | 2 | 100000 |
| L2 | 2026-06-15 | HN | STORE | 1 | 90000 |
| L3 | 2026-06-15 | HN | ONLINE | 1 | 60000 |
| L4 | 2026-06-15 | HCM | ONLINE | 3 | 150000 |
| L5 | 2026-06-15 | HCM | STORE | 2 | 120000 |
| L6 | 2026-06-16 | HN | ONLINE | 1 | 70000 |
| L7 | 2026-06-16 | HCM | STORE | 1 | 90000 |
| L8 | 2026-06-16 | HN | STORE | 1 | 0 |

L1/L3 cùng ngày–store–channel nhưng là hai line hợp lệ. Không dùng một giá trị MAX để che sự tồn tại của nhiều line trong một cell; phải chọn aggregate đúng nghĩa.

### 4.3. Tổng kiểm tra

```text
Detail rows/line duy nhất: 8
Tổng quantity: 12
Tổng amount: 680000 VND

2026-06-15: count 5, quantity 9, amount 520000
2026-06-16: count 3, quantity 3, amount 160000
```

Không có record HCM/ONLINE ngày 16 trong input này. Có record HN/STORE ngày 16 với amount 0. Hai tình huống đó phải được phân biệt qua phép pivot/unpivot.

## 5. Tổng hợp về dạng dài theo ngày–store–channel

### 5.1. Query logic

```sql
SELECT
    business_date,
    store,
    channel,
    SUM(amount_vnd) AS channel_amount_vnd,
    SUM(quantity) AS units,
    COUNT(*) AS source_line_count
FROM sales_lines
GROUP BY business_date, store, channel;
```

`sales_lines` là input chi tiết theo hợp đồng trên. Nếu có nhiều source/tenant trong triển khai thật, giữ đủ scope trong key/GROUP BY để không trộn mã trùng namespace.

Query không tự dedup một nguồn có duplicate. Bộ chuẩn đã xác định tám line duy nhất; nguồn khác cần quyết định identity trước khi tổng hợp.

### 5.2. Kết quả long aggregate

| Business date | Store | Channel | Amount, VND | Units | Source line count |
|---|---|---|---:|---:|---:|
| 2026-06-15 | HN | ONLINE | 160000 | 3 | 2 |
| 2026-06-15 | HN | STORE | 90000 | 1 | 1 |
| 2026-06-15 | HCM | ONLINE | 150000 | 3 | 1 |
| 2026-06-15 | HCM | STORE | 120000 | 2 | 1 |
| 2026-06-16 | HN | ONLINE | 70000 | 1 | 1 |
| 2026-06-16 | HN | STORE | 0 | 1 | 1 |
| 2026-06-16 | HCM | STORE | 90000 | 1 | 1 |

Có bảy nhóm observed, trong khi detail có tám line. SUM source_line_count vẫn là tám; SUM units là 12; SUM amount là 680000.

### 5.3. Ví dụ average có trọng số

Ngày 15 tại HN, ONLINE có average line amount 160000/2 = 80000; STORE là 90000/1 = 90000.

Average đúng toàn HN ngày đó là `250000/3`, khoảng 83333,33 VND/line khi hiển thị hai chữ số thập phân. Trung bình không trọng số `(80000 + 90000)/2 = 85000` là sai cho câu hỏi này.

Giữ numerator/denominator và chỉ làm tròn ở lớp được hợp đồng cho phép. Average là metric phân tích, không phải phép tự sửa amount của từng giao dịch.

## 6. Pivot theo channel

### 6.1. Mục đích và grain

Pivot chuyển các giá trị channel thành một tập cột, để mỗi row là ngày–store. Với định nghĩa cố định ONLINE/STORE, có thể dùng conditional aggregation thay vì dựa vào cú pháp PIVOT riêng của engine.

Mỗi cell cần có một giá trị được xác định. Nếu nhiều row nguồn cùng cell, lựa chọn SUM/COUNT/MAX hoặc báo conflict phải theo semantics, không theo cách tránh lỗi cú pháp.

### 6.2. SQL minh họa

Giả sử `channel_daily` là long aggregate ở phần trước:

```sql
SELECT
    business_date,
    store,
    SUM(CASE
        WHEN channel = 'ONLINE' THEN channel_amount_vnd
    END) AS online_amount_vnd,
    SUM(CASE
        WHEN channel = 'STORE' THEN channel_amount_vnd
    END) AS store_amount_vnd,
    SUM(CASE
        WHEN channel = 'ONLINE' THEN source_line_count
        ELSE 0
    END) AS online_source_line_count,
    SUM(CASE
        WHEN channel = 'STORE' THEN source_line_count
        ELSE 0
    END) AS store_source_line_count
FROM channel_daily
GROUP BY business_date, store;
```

Không có ELSE cho amount giữ NULL khi không có channel match trong nhóm theo semantics query này. Count cột bằng 0 cho không có line match; nó giúp giữ presence.

Định nghĩa category chỉ gồm hai channel đã được hợp đồng chấp nhận. Nếu input có channel mới/unknown, cần rule phát hiện trước khi publish; query không tự tạo một cột mới hoặc bảo đảm không mất đóng góp ngoài hai điều kiện.
## 7. Kết quả wide và ý nghĩa của ô trống

### 7.1. Bảng pivot amount và source count

| Business date | Store | Online amount | Store amount | Online line count | Store line count |
|---|---|---:|---:|---:|---:|
| 2026-06-15 | HN | 160000 | 90000 | 2 | 1 |
| 2026-06-15 | HCM | 150000 | 120000 | 1 | 1 |
| 2026-06-16 | HN | 70000 | 0 | 1 | 1 |
| 2026-06-16 | HCM | NULL | 90000 | 0 | 1 |

Amount dùng VND. Bảng có bốn row ngày–store. Count của mỗi cột measure vẫn nói về line nguồn, không phải count bốn row wide.

Bản pivot này giữ amount và source_line_count; nó chưa giữ units. Nếu cần round-trip toàn bộ các measure của long aggregate, phải bổ sung cột units tương ứng như phần nhiều measure bên dưới.

### 7.2. Giá trị 0 có record khác NULL do không có record

HN/STORE ngày 16 có L8 amount 0 và source_line_count = 1. Đây là một cell observed, không được xóa chỉ vì measure bằng 0.

HCM/ONLINE ngày 16 không có line trong bộ input; amount NULL và source_line_count = 0. Nó không có cùng bằng chứng với một giao dịch amount 0.

Trong một sản phẩm có completeness được xác nhận, người dùng có thể chọn hiển thị absence như 0 theo hợp đồng. Cần giữ presence/coverage nếu muốn giải thích hoặc đảo ngược, không thay mọi NULL bằng 0 rồi quên nguồn gốc.

### 7.3. NULL trong phép cộng row

Ở HCM ngày 16, biểu thức `online_amount + store_amount` có thể cho NULL theo semantics SQL vì một thành phần NULL. Nếu SUM biểu thức row này trên bốn row, bộ ví dụ có thể chỉ cho 590000, mất đóng góp 90000 của row đó.

Trong bộ chuẩn, amount của mọi cell observed đều biết và không NULL. Có thể tính tổng các amount observed hoặc dùng COALESCE theo hợp đồng absence đã xác định để được 680000. Không coi đó là phép sửa mọi unknown amount của dữ liệu khác thành 0.

Giữ rõ phép đối soát và semantics của NULL trong dialect triển khai. Đừng chỉ thêm COALESCE tới khi số cuối giống kỳ vọng mà bỏ kiểm tra presence.

### 7.4. Tổng theo channel

```text
ONLINE: 160000 + 150000 + 70000 = 380000 VND
STORE:  90000 + 120000 + 0 + 90000 = 300000 VND
Tổng observed amount = 680000 VND
```

Hai tập channel loại trừ nhau ở grain line của bộ này, nên được cộng theo scope đã nêu. Nếu một record cố ý thuộc nhiều category, cần hợp đồng allocation/membership khác; pivot không tự loại double counting đó.

## 8. Unpivot trở lại dạng dài

### 8.1. Unpivot chuyển cột thành category rows

Với wide table trên, mỗi row có hai channel slots. Nếu giữ cả slot NULL, bốn row wide tạo tám row ngày–store–channel, trong đó một row là absence HCM/ONLINE ngày 16.

Nếu mục tiêu là long aggregate chỉ gồm cell observed, dùng presence/source count thay vì loại theo amount khác 0.

### 8.2. SQL logic bằng UNION ALL

```sql
WITH unpivoted AS (
    SELECT
        business_date,
        store,
        'ONLINE' AS channel,
        online_amount_vnd AS channel_amount_vnd,
        online_source_line_count AS source_line_count
    FROM daily_wide

    UNION ALL

    SELECT
        business_date,
        store,
        'STORE' AS channel,
        store_amount_vnd AS channel_amount_vnd,
        store_source_line_count AS source_line_count
    FROM daily_wide
)
SELECT
    business_date,
    store,
    channel,
    channel_amount_vnd,
    source_line_count
FROM unpivoted
WHERE source_line_count > 0;
```

Query trả bảy observed cells của bộ, gồm HN/STORE ngày 16 amount 0/count 1. Source counts cộng lại là tám; amount cộng lại là 680000.

UNION ALL giữ các row được tạo theo mapping. Không dùng UNION hoặc DISTINCT như cách che một cấu hình unpivot đã nhân hoặc trùng category; phải kiểm tra grain/key đầu ra.

### 8.3. Vì sao không lọc `amount <> 0`

Điều kiện đó loại L8 ở mức cell aggregate. Kết quả còn sáu observed cells, source line counts cộng lại thành bảy, nhưng tổng tiền vẫn 680000 vì đã bỏ một đóng góp bằng 0.

Nếu giữ units trong schema đầy đủ, tổng units cũng giảm từ 12 xuống 11. Một phép kiểm tra chỉ SUM amount sẽ không thấy mất dữ liệu này.

### 8.4. NULL handling phải là lựa chọn có chủ đích

Một cú pháp UNPIVOT của engine có thể có hành vi include/exclude NULL riêng. Kiểm chứng bằng ví dụ có presence để biết schema/input nào đang được bảo toàn.

Trong bộ này, lọc amount IS NOT NULL cũng tình cờ giữ bảy observed cells vì observed amounts đều biết. Trong một nguồn khác, cell có source count > 0 nhưng amount unknown/NULL vẫn là dữ kiện đã quan sát; loại NULL có thể xóa nó ngoài ý muốn.

### 8.5. Bảy row không là tám line gốc

Unpivot ở đây trả grain ngày–store–channel. Nó không tạo lại L1 100000 và L3 60000 riêng biệt từ cell 160000/count 2.

COUNT(*) sau unpivot là bảy cell observed; SUM source_line_count là tám line được đóng góp. Cần đặt tên metric đúng grain.

## 9. Khi nào pivot/unpivot có thể đảo ngược

### 9.1. Điều kiện cần xem xét

Một round-trip giữ được dữ liệu cần khi:

- Grain/key và tập category được xác định đầy đủ.
- Mỗi cell ban đầu có mapping duy nhất hoặc có cách giữ toàn bộ giá trị cần.
- Không có aggregate mất thông tin ngoài ý muốn.
- Kiểu, precision, unit, null/presence và tên category được bảo toàn.
- Mọi attribute cần khôi phục được giữ trong index/measure hoặc lineage phù hợp.
- Nếu thứ tự phần tử có ý nghĩa, ordinal/order metadata cần được giữ.

Không có một lời hứa chung rằng pivot rồi unpivot luôn trả lại bảng gốc.

### 9.2. Aggregation làm mất chi tiết

SUM 160000 và count 2 không xác định duy nhất hai amount nguồn là 100000/60000. Có nhiều cặp khác cùng sum/count. Line IDs và các thuộc tính không nằm trong GROUP BY cũng đã mất khỏi bảng aggregate.

Nếu cần drill-down hoặc rebuild, giữ detail/raw ở nơi có hợp đồng và retention phù hợp. Không gọi một bảng tổng hợp là bản sao đầy đủ của nguồn.

### 9.3. Giữ thêm count chưa giữ mọi thứ

Source count giúp biết cell có dữ liệu và số line, nhưng không phục hồi mọi phân bố, customer, product hay order của các line đó. SUM units cũng chưa tự phục hồi quantity từng line.

Có thể thiết kế một cột nested chứa chi tiết để giữ nhiều thông tin hơn, nhưng đó là một cấu trúc và chi phí khác. Reader/engine cần hiểu nó, không thể suy từ một pivot scalar đơn giản.

### 9.4. Round-trip cần đối chiếu đúng cấp

Với bộ này, có thể yêu cầu:

```text
Long aggregate amount/count
  → pivot amount/count
  → unpivot observed amount/count
```

trả cùng bảy key/cell với values tương ứng. Không yêu cầu kết quả đó tự trở thành tám line chi tiết.

Nếu giữ đủ units ở wide extension, kiểm tra units tương ứng ở cùng bảy cell. Nếu không giữ, việc mất units là giới hạn schema đã chọn, không phải một con số có thể tự suy lại từ amount.

## 10. Presence, dense grid và dữ liệu không áp dụng

### 10.1. Tạo lưới đầy đủ là một phép biến đổi riêng

Hai ngày × hai store × hai channel tạo tám tổ hợp tiềm năng. Input chỉ có bảy tổ hợp observed. Một bước calendar/dimension grid rồi left join có thể tạo row cho tổ hợp còn lại.

Cần đánh dấu row được sinh từ grid và row có source facts. Không gọi mọi row grid là một giao dịch hoặc một bằng chứng store/channel đang hoạt động.

### 10.2. Absence không tự là dữ liệu nguồn đã đầy đủ

Trong bộ giả định, ta biết input dùng để tính là toàn bộ scope đã được cung cấp. Nhưng từ việc không thấy HCM/ONLINE ngày 16, không tự suy hệ thống ngoài đời không có giao dịch, kênh bị tắt hay feed bị thiếu.

Sản phẩm thực cần điều kiện completeness/availability theo nguồn và kỳ. Pivot tạo NULL không tự trả lời các câu hỏi đó.

### 10.3. Unknown value và unknown category

Một category có record nhưng measure NULL khác một category không có record. Một record có channel NULL/không hỗ trợ lại là vấn đề phân loại, không nên tự biến thành absence của mọi channel được pivot.

Nếu dùng nhãn UNKNOWN, phải có nghĩa và owner rõ. Không để category NULL tạo một cột tên mơ hồ rồi consumer tưởng là một channel hợp lệ.

### 10.4. Hiển thị 0 có thể là một projection

Có thể cung cấp một view báo cáo điền 0 cho absence đã được sản phẩm cho phép, cùng một bảng chuẩn giữ amount NULL/presence. Như vậy người xem có giao diện phù hợp và người đối soát còn biết dữ liệu đã quan sát tới đâu.

Đừng overwrite canonical table để mọi ô đều bằng 0/non-null nếu điều đó làm mất khả năng phân biệt điều kiện dữ liệu.

## 11. Nhiều measure và dạng metric-long

### 11.1. Giữ bộ measure cùng channel

Nếu wide cần đủ amount, units và source count, thêm `online_units`, `store_units` bằng cùng conditional mapping. Khi unpivot, tạo một tuple cho mỗi channel:

```text
ONLINE → online_amount, online_units, online_source_line_count
STORE  → store_amount,  store_units,  store_source_line_count
```

Không unpivot amount và units riêng rồi join chỉ theo ngày–store. Mỗi bên có hai row channel, join thiếu channel có thể tạo bốn tổ hợp và ghép amount ONLINE với units STORE.

Join key phải gồm ngày, store và channel, hoặc dùng một phép tạo row có đủ bộ measure ngay từ đầu.

### 11.2. Các tuple của bộ chuẩn

| Ngày/store/channel | Amount | Units | Source line count |
|---|---:|---:|---:|
| 15/HN/ONLINE | 160000 | 3 | 2 |
| 15/HN/STORE | 90000 | 1 | 1 |
| 15/HCM/ONLINE | 150000 | 3 | 1 |
| 15/HCM/STORE | 120000 | 2 | 1 |
| 16/HN/ONLINE | 70000 | 1 | 1 |
| 16/HN/STORE | 0 | 1 | 1 |
| 16/HCM/STORE | 90000 | 1 | 1 |

Ngày 15/16 ở đây viết tắt hai business dates đã cho. Extension giữ đủ các tuple sẽ bảo toàn sum amount 680000, units 12 và source line count 8 ở grain aggregate.

### 11.3. Chuyển tiếp sang một cột metric_name/value

Có thể tạo dạng:

```text
business_date, store, channel, metric_name, metric_value, metric_unit
```

Mỗi observed cell có ba metric có thể tạo 21 metric rows trong bộ chuẩn. COUNT(*) lúc này là số metric observations, không còn là số cell hoặc số line.

Không SUM mọi metric_value: amount VND, units và line count khác đơn vị/nghĩa. Cần metric catalog, kiểu/precision, unit và quy tắc aggregate của từng metric.

### 11.4. Type promotion cần được kiểm soát

Unpivot nhiều cột có thể yêu cầu một kiểu chung. Ép ID, date, amount và count vào một cột string làm mất kiểm tra kiểu; ép mọi số vào kiểu gần đúng có thể làm mất precision.

Chọn schema long phù hợp hoặc giữ measure typed riêng. Không chỉ cast tất cả để engine không báo lỗi rồi bỏ hợp đồng unit/type.

## 12. Flatten nested data và nguy cơ tích Descartes

### 12.1. Một ví dụ độc lập

Ví dụ sau tách biệt với tổng bán hàng 680000. Có một order O10 với:

```text
items:
  I1 amount 60000
  I2 amount 40000

payments:
  P1 amount 20000
  P2 amount 30000
  P3 amount 50000
```

Trong ví dụ giả định, tổng item amount là 100000 và tổng payment amount là 100000, cùng đơn vị VND. Hai tập có grain khác nhau; đề không cung cấp allocation payment cho từng item.

### 12.2. Explode hai mảng độc lập tạo sáu row

Nếu tạo mọi kết hợp item × payment trong một rowset, có 2 × 3 = 6 row. Mỗi item lặp ba lần, mỗi payment lặp hai lần.

SUM item amount trên rowset đó thành 300000; SUM payment amount thành 200000. Không có thêm giao dịch nào, chỉ có cấu trúc join làm nhân dữ kiện.

COUNT DISTINCT order_id vẫn có thể là một và che việc measures bị nhân. Cần kiểm tra child grain và cardinality, không chỉ parent count.

### 12.3. Tách parent và child theo grain

Có thể mô hình hóa:

```text
orders: 1 row cho O10
order_items: 2 row, key parent + item identity/ordinal theo hợp đồng
order_payments: 3 row, key parent + payment identity/ordinal theo hợp đồng
```

Để so tổng item với tổng payment của order, aggregate từng child lên order trước rồi join một–một. Nếu cần phân bổ payment xuống item, phải có rule/bridge allocation thực sự, không tự dùng tích hoặc ghép theo vị trí mảng.

### 12.4. Ordinal chỉ có nghĩa khi hợp đồng nói có thứ tự

Giữ vị trí phần tử nếu cần tái dựng array. Nhưng ordinal không tự là business ID ổn định khi nguồn reorder array hoặc sửa document.

Nếu hai array được định nghĩa là các cặp theo vị trí, có thể cần zip/positional mapping cùng kiểm tra độ dài. Chỉ cùng độ dài chưa chứng minh chúng có quan hệ; cần source contract.

### 12.5. Empty/null array và parent không có child

Một phép explode dạng inner có thể làm mất parent có array rỗng. Một dạng outer có thể giữ parent nhưng tạo child fields NULL; COUNT(*) khi đó chưa tự là số child thật.

Giữ bảng parent nếu cần bảo toàn entity, count child theo identity/presence thích hợp. Null array có thể là chưa biết, còn empty array là đã biết không có phần tử; không gộp hai nghĩa mà không có hợp đồng.

### 12.6. Flatten field path không làm va chạm tên

`order.id` và `customer.id` không nên cùng trở thành cột `id` rồi một giá trị ghi đè giá trị kia. Giữ mapping path → column, kiểu và schema version.

Map/dynamic keys cũng cần chiến lược schema. Không tạo vô hạn cột từ mọi key lạ hoặc normalize tên khiến hai category khác nhau trùng một identifier mà không phát hiện.
## 13. Join trước/sau tổng hợp và thay đổi grain

### 13.1. Join dimension cần đúng cardinality

Nếu detail join một dimension có nhiều dòng khớp mỗi key, amount có thể bị nhân trước GROUP BY. Một kết quả pivot lớn hơn không nhất thiết là nguồn có thêm giao dịch.

Xác định join key/namespace và điều kiện thời gian nếu dimension có lịch sử. Bảng tham chiếu có hai dòng cùng mã không tự cho phép chọn dòng đầu hoặc DISTINCT sau join để che vấn đề.

### 13.2. Aggregate gắn vào detail có thể bị SUM lại

Ngày 15 ở HN có group amount 250000 và ba source line. Nếu join group ngày–store đó trở lại ba line rồi SUM group_amount, sẽ ra 750000 cho cùng nhóm.

Metric aggregate có thể được lặp như một thuộc tính để hiển thị ở detail, nhưng consumer không được coi mỗi bản lặp là một đóng góp độc lập. Có thể cần giữ bảng riêng theo grain hoặc một cách tính không nhân aggregate.

### 13.3. Fact–fact join cần câu hỏi và phân bổ rõ

Hai fact table ở grain khác nhau không tự join an toàn chỉ vì cùng order/store/date. Ví dụ item và payment ở phần trước cần aggregate về cùng grain hoặc một bridge allocation được định nghĩa.

Nếu có allocation, cần kiểm tra tổng trọng số và cách xử lý missing/zero/rounding. Không tự chia đều chỉ vì thiếu quan hệ nghiệp vụ.

### 13.4. Resampling và calendar join

Tạo các kỳ ngày/giờ còn thiếu rồi left join aggregate là một phép sinh cấu trúc. Nó hữu ích cho đồ thị liên tục nhưng phải giữ rõ cell nào observed, cell nào sinh từ grid và phạm vi nguồn đã đủ.

Một row calendar không chứng minh có giao dịch. Một ngày không có input trong nguồn chưa đủ cũng không nên được báo như doanh số bằng 0 đã xác nhận.

## 14. Đối soát theo bất biến và giới hạn

### 14.1. Các bất biến của bộ chuẩn

| Giai đoạn | Grain/row count | Bằng chứng giá trị |
|---|---|---|
| Detail | 8 line | Amount 680000; quantity 12 |
| Long aggregate | 7 ngày–store–channel observed | Sum amount 680000; units 12; source count 8 |
| Wide amount/count | 4 ngày–store | Amount observed 680000; source count 8; units chưa ở schema này |
| Dense unpivot amount/count | 8 slots | Có một slot absent, không là source line mới |
| Observed unpivot amount/count | 7 cells | Amount 680000; source count 8; giữ cell amount 0 |
| Full-measure extension | Cùng grain/cell đã định | Units được giữ và cộng lại 12 |

Không yêu cầu COUNT(*) bằng nhau qua mọi bước. Mỗi bước có một grain mới; cần đối soát số count có nghĩa tương ứng.

### 14.2. Unique key ở output

Long aggregate cần unique ngày–store–channel trong scope. Wide cần unique ngày–store. Unpivot observed phải trả đúng các key/cell theo mapping.

Một row count đúng không tự loại duplicate key và thiếu key bù nhau. Kiểm tra tập key cùng giá trị và presence, không chỉ count tổng.

### 14.3. Amount không đủ để phát hiện mọi mất mát

Bỏ cell 0 vẫn giữ 680000 nhưng làm mất L8/count/units. Nhân một bảng nhiều measure có thể làm sai unit count trong khi một metric khác vô tình khớp.

Giữ count nguồn, quantity, presence và lineage thích hợp. Không chọn một invariant duy nhất rồi gọi toàn phép biến đổi lossless.

### 14.4. Đối chiếu round-trip ở grain được hứa

So long aggregate ban đầu với observed unpivot bằng ngày–store–channel và amount/source count; với extension thì thêm units. NULL cần được so theo semantics, không dùng phép bằng thông thường nếu engine coi NULL là unknown.

Đối chiếu không bắt buộc thứ tự row giống nhau nếu output là quan hệ không có order. Nếu order là yêu cầu của một array/report, phải giữ và kiểm tra ordinal/sort key riêng.

### 14.5. Theo dõi coverage của category

Đối chiếu tập channel input với danh mục cột pivot. Nếu có category ngoài mapping, cần báo/route theo hợp đồng và không công bố một bảng đã âm thầm bỏ nó.

Một NULL amount ở category đã biết khác một record chưa phân loại channel. Kiểm tra category coverage trước khi diễn giải NULL của bảng wide.

## 15. Schema evolution và hiệu năng

### 15.1. Category mới có thể làm schema thay đổi

Static pivot tạo schema ổn định nhưng cần quy trình khi có channel mới. Dynamic pivot có thể sinh cột mới theo dữ liệu, khiến model/report downstream không còn biết schema trước.

Có thể giữ bảng chuẩn ở dạng long và chỉ pivot ở lớp phục vụ nếu phù hợp nhu cầu. Đây là một lựa chọn kiến trúc, không phải quy tắc rằng wide luôn sai.

### 15.2. Một biến thể category riêng

Giả sử trong một ca mở rộng độc lập có L9 ngày 16/06/2026, HN, channel APP, quantity 1, amount 50000. Nó không thuộc bộ chuẩn tám line.

Input ca mới tổng 730000, nhưng query static chỉ ONLINE/STORE có thể vẫn xuất 680000 nếu không có kiểm tra coverage. Chênh 50000 là dữ liệu bị bỏ khỏi mapping, không tự là absence/zero ở một cột đã biết.

Cần cập nhật contract/definition/schema có kiểm soát hoặc xử lý APP theo một chính sách đã công bố. Không sửa số expected bộ chuẩn để che một schema mới chưa được hỗ trợ.

### 15.3. Category là dữ liệu, identifier cần quy tắc

Khi sinh tên cột/query động, cần mapping tên hợp lệ và không va chạm, cùng cách quote/kiểm soát identifier theo dialect. Hai mã khác nhau không được bị normalize thành một cột rồi mất khác biệt.

Không đưa raw category vào chuỗi SQL tùy ý. Danh mục và mapping version giúp kiểm tra cột nào đại diện giá trị nào, kể cả mã có dấu/khoảng trắng/ký tự đặc biệt.

### 15.4. Số cột và số row có thể tăng rất lớn

Pivot nhiều category làm bảng rộng, ảnh hưởng metadata, scan, storage, compile và consumer. Unpivot/metric-long có thể làm row tăng theo số slot/measure.

Trong bộ nhỏ, bốn row wide × hai category là tám slots; với ba metric là 24 slots metric nếu giữ toàn bộ dense structure. Lọc observed scope thích hợp tạo bảy cell hoặc 21 metric rows, không phải tám line nguồn.

Với cardinality lớn, cần đo dữ liệu/tài nguyên thực và chọn cấu trúc phù hợp, không pivot mọi ID cá nhân/thực thể thành cột chỉ để thử.

### 15.5. Pre-aggregate giúp nhưng không thay tính đúng

Có thể giảm data shuffle/volume bằng tổng hợp sớm ở grain cần, nếu phép tính và join cho phép. Nhưng pre-aggregate trước một phép phân loại/tham chiếu có thể làm mất thông tin cần để xử lý đúng.

Giữ raw/detail hoặc intermediate cần thiết theo mục tiêu drill-down/rebuild. Một bảng nhỏ hơn không tự là một representation đủ cho mọi câu hỏi.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. SQL và Spark theo semantics thực tế

Các engine có cú pháp pivot/unpivot/explode, NULL handling, type coercion và schema discovery khác nhau. Ánh xạ các bảng oracle và quy tắc grain của bài vào đúng dialect/chế độ dùng.

Không suy một hàm chạy được là round-trip giữ đủ thông tin. Kiểm chứng category mới, cell 0/NULL, nhiều line mỗi cell và nhiều measure cùng lúc.

Bài dùng conditional aggregation/UNION ALL để diễn tả logic, không báo rằng một API hay code Spark cụ thể đã được chạy thử.

### 16.2. dbt và các lớp mô hình

Có thể giữ detail/staging ở grain nguồn, long aggregate ở grain metric và pivot ở lớp mart/report. Mỗi model cần key, unit, source coverage và semantics cập nhật rõ.

Một incremental model theo ngày cần nhận correction ở kỳ cũ, không chỉ ngày lớn hơn lần chạy trước. Pivot output cũ có thể phải được thay/merge đúng key thay vì append thêm một row ngày–store mới.

Nếu schema wide đổi do category mới, dependency và consumer cần được xử lý theo kế hoạch. Một model compile được với cột cũ không tự chứng minh dữ liệu APP đã có trong báo cáo.

### 16.3. Lakehouse và representation có thể truy vết

Ghi qua engine/giao thức bảng/catalog tương thích. Giữ definition/mapping version và raw/detail lineage để biết một cell tổng hợp được tạo từ scope nào.

Bảng long, wide và nested có thể cùng tồn tại cho nhu cầu khác nhau. Không cộng chúng như các nguồn giao dịch độc lập; chúng có thể là nhiều representation của cùng input.

Nếu nhiều bảng phải công bố cùng cutoff, cần commit/publication mechanism phù hợp. Một bảng pivot mới commit không tự làm bảng long/drill-down/cache đồng bộ cùng phiên bản.

### 16.4. DataOps quản lý hợp đồng cấu trúc

Lưu grain/key, category mapping, measure catalog/unit/aggregate, NULL/presence policy, source cutoff và transform version. Đây là phần hợp đồng dữ liệu để reviewer/consumer hiểu các con số.

Theo dõi key uniqueness, row/cardinality change, coverage category, sum/source count và output freshness. Metric thiếu/không mới phải khác zero mismatch.

Khi đổi schema, replay hoặc dựng lại aggregate, phối hợp live/backfill writers và quyền ghi. Retry output cần identity/revision phù hợp để không append nhiều ảnh cùng một cell rồi bị SUM như fact mới.

## 17. Tình huống nghiệm thu

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần input, scope, schema/mapping version, expected output và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Nhiều detail line cùng cell | Aggregate đúng metric; L1/L3 thành 160000/count 2 |
| Pivot bằng MAX trực tiếp trên detail khi cần SUM | Phát hiện mất đóng góp, không dùng MAX để che grain |
| Cell observed amount 0 | HN/STORE ngày 16 còn tồn tại với source count 1 |
| Category không có record | HCM/ONLINE ngày 16 được phân biệt với observed zero |
| Unpivot include/exclude NULL | Row/presence semantics đúng contract, không tùy default engine |
| Lọc amount khác 0 | Invariant count/units phát hiện mất cell dù sum amount khớp |
| Nhiều measure cùng category | Tuple amount/units/count đúng, không tạo cross join theo metric |
| Category APP mới | Coverage check/policy xử lý trước publication, không âm thầm bỏ |
| Tên category va chạm sau normalize | Mapping phát hiện, không ghi đè cột |
| Metric-long có nhiều unit | Query không SUM mọi metric_value thành một số vô nghĩa |
| Hai array độc lập | Không nhân item/payment amounts theo tích phần tử |
| Null/empty array | Parent/child count và absence khác nhau đúng contract |
| Aggregate join trở lại detail | Không SUM lặp group value theo số line |
| Retry/correction output cũ | Key/revision/cutoff giữ đúng ảnh aggregate hiện hành |
| Round-trip | So đúng grain/fields được hứa, không tuyên bố khôi phục detail đã mất |

Bộ chuẩn phải giữ amount 680000, source line count 8 và quantity 12 khi representation có giữ metric đó. Wide có bốn row; observed long có bảy cells; detail có tám line. Count khác nhau đúng grain, không phải lỗi cần ép bằng nhau.

Ví dụ nested O10 là ca độc lập có hai items/ba payments. Không cộng tổng 100000 của nó vào bộ bán hàng 680000 hoặc trộn các expected của những ca khác.

Kiểm thử hữu hạn không thay bảo đảm engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Grain và count

Nêu grain/key của detail, long aggregate, wide và observed unpivot của bộ dữ liệu. COUNT(*) ở mỗi lớp lần lượt có thể là bao nhiêu?

Vì sao SUM source_line_count sau unpivot có thể bằng tám trong khi COUNT(*) chỉ bảy?

### Bài 2: Tổng hợp và average

Tính amount/units/source count của HN/ONLINE ngày 15. Tính tổng/count của toàn HN ngày đó.

Average line amount đúng của HN ngày 15 là bao nhiêu? Vì sao trung bình hai channel averages cho 85000 không là đáp án đúng?

### Bài 3: Pivot và NULL

Điền amount/source count cho HN/STORE ngày 16 và HCM/ONLINE ngày 16. Hai cell khác nhau thế nào?

Nếu SUM `online_amount + store_amount` và row có NULL bị bỏ qua theo semantics SQL, tổng của bốn row có thể là bao nhiêu? Cần giữ điều kiện gì khi dùng COALESCE để tính observed total 680000?

### Bài 4: Unpivot và mất thông tin

Dense unpivot có bao nhiêu slots, observed unpivot có bao nhiêu cells? Nếu lọc `amount <> 0`, source count và units ở extension sẽ đổi thế nào, dù tổng amount vẫn giữ?

Có thể phục hồi L1 100000 và L3 60000 riêng biệt chỉ từ SUM 160000/count 2 không? Vì sao?

### Bài 5: Nhiều measure và distinct

Nếu unpivot amount và units riêng rồi join chỉ theo ngày–store, điều gì có thể xảy ra? Key nào cần để ghép đúng hoặc nên tạo tuple thế nào?

Mỗi ngày có hai store; tổng distinct store của cả hai ngày có phải bốn không? Một metric-long có 21 rows có nghĩa có 21 line bán không?

### Bài 6: Nested arrays

Order O10 có hai items tổng 100000 và ba payments tổng 100000. Explode độc lập cả hai tạo bao nhiêu rows? SUM item amount và SUM payment amount trên tích đó là bao nhiêu?

Cần tách/aggregate theo grain nào để so tổng mà không nhân? Array cùng độ dài có tự chứng minh ghép theo vị trí đúng không?

### Bài 7: Schema mới và downstream

Trong biến thể có L9 APP 50000, input total là bao nhiêu và static pivot chỉ ONLINE/STORE có thể bỏ bao nhiêu? Cần kiểm tra gì trước khi công bố?

Vì sao một model incremental chỉ đọc business dates mới có thể bỏ correction ở kỳ cũ, và output append mọi ảnh aggregate có thể nhân metric?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Detail là line key trong source/tenant, tám row. Long aggregate ngày–store–channel có bảy observed cells; wide ngày–store có bốn row; unpivot observed amount/count trở lại bảy cells. Source_line_count giữ số line đóng góp nên SUM bằng tám; COUNT(*) ở grain cell chỉ bằng bảy. Không đổi tên cell count thành giao dịch count.

**Bài 2:** HN/ONLINE ngày 15 có L1/L3, amount 160000, units 3, count 2. Toàn HN ngày đó amount 250000/count 3, units 4. Average đúng 250000/3 ≈ 83333,33 VND/line. ONLINE average 80000 dựa hai line còn STORE average 90000 dựa một line; trung bình không trọng số 85000 không giữ mẫu số.

**Bài 3:** HN/STORE có amount 0/count 1 do L8; HCM/ONLINE có amount NULL/count 0 vì không có line trong input. Phép SUM row expression có thể ra 590000 vì HCM ngày 16 đóng góp NULL thay vì 90000. Trong bộ chuẩn mọi observed amount đều biết, nên có thể tính tổng observed/absence theo hợp đồng; không coi COALESCE là phép chữa unknown amount của mọi nguồn.

**Bài 4:** Dense có tám slots, observed có bảy cells. Lọc amount khác 0 làm mất HN/STORE ngày 16, còn sáu cells, source count sum 7 và units extension 11; amount vẫn 680000. SUM/count không xác định duy nhất các amount/IDs nguồn, nên không phục hồi L1/L3 chỉ bằng bảng aggregate; giữ detail/raw nếu cần drill-down.

**Bài 5:** Hai row amount và hai row units có thể join thành bốn tổ hợp cho một ngày–store, ghép sai channel và nhân values. Giữ channel trong key hoặc unpivot tuple cùng category ngay từ đầu. Distinct store toàn hai ngày vẫn là hai, không là tổng hai distinct counts bằng bốn. 21 metric rows là bảy observed cells × ba metrics, không phải 21 line nguồn và không được SUM các unit khác nghĩa.

**Bài 6:** Tích tạo sáu rows; item amounts lặp ba lần thành 300000, payment amounts lặp hai lần thành 200000. Giữ parent, item và payment child grains riêng; aggregate mỗi child về order rồi join một–một nếu câu hỏi là tổng theo order. Allocation xuống item cần rule thật; cùng độ dài array cũng chưa chứng minh quan hệ positional.

**Bài 7:** Biến thể input thành 730000, static pivot có thể vẫn 680000 nên bỏ 50000. Cần category coverage, contract/mapping/schema version và chính sách category mới. Correction có thể sửa ngày/window đã tồn tại nên cần affected scope/commit/revision; chỉ lọc date mới sẽ bỏ nó. Append mọi ảnh aggregate mà consumer SUM như facts sẽ cộng cùng đóng góp qua nhiều revision.

## 20. Ghi nhớ

Tổng hợp và reshape phải bắt đầu từ grain/key và nghĩa của measure. Pivot/unpivot đổi representation nhưng không tự đảo ngược aggregation hoặc khôi phục chi tiết đã bỏ.

Giữ presence, unit, category mapping và source counts phù hợp; kiểm tra cả key/count/units lẫn amount. Với nested data, tách đúng child grain để cấu trúc mới không biến một bộ dữ liệu đúng thành các tổng bị nhân.