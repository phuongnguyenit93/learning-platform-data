# Phân lớp unit test, integration test và end to end test

Một pipeline dữ liệu có thể hỏng ở nhiều vị trí: phép tính sai, trình đọc làm mất độ chính xác, quyền ghi đích không đúng hoặc bộ điều phối công bố kết quả trước khi kiểm tra hoàn tất. Một kiểu kiểm thử duy nhất khó phát hiện và giải thích được tất cả các lỗi đó.

Phân lớp kiểm thử giúp đặt câu hỏi đúng ở đúng phạm vi:

- **Unit test:** logic biến đổi có cho kết quả mong đợi với đầu vào đã biết không?
- **Integration test:** các thành phần thực tế có trao đổi, lưu và đọc dữ liệu đúng hợp đồng không?
- **End to end test:** một hành trình dữ liệu hoàn chỉnh có đưa đầu vào tới sản phẩm được công bố đúng cách không?

Bài học tập trung vào cách phân ranh giới, thiết kế ca kiểm thử và phối hợp ba lớp cho kho dữ liệu, lakehouse và pipeline theo lô hoặc thời gian thực. Các ví dụ là dữ liệu giáo dục tự tạo. Mã SQL dùng PostgreSQL 16 và chỉ được trình bày để học, chưa được thực thi.

Sau bài học, bạn có thể chọn lớp kiểm thử cho một rủi ro, chuẩn bị dữ liệu nhỏ có kết quả kỳ vọng, so sánh đầu ra đủ chính xác và hiểu giới hạn của kết quả kiểm thử.

## 1. Phân loại theo phạm vi, không theo tên công cụ

Một bài kiểm thử gồm ba phần:

~~~text
Given: đầu vào, trạng thái ban đầu và cấu hình đã biết
When: thực hiện hành vi cần kiểm tra
Then: quan sát kết quả và so sánh với điều kiện mong đợi
~~~

Điều kiện mong đợi được gọi là oracle của kiểm thử. Trong pipeline dữ liệu, nó có thể là tập bản ghi cụ thể, schema, bất biến nghiệp vụ hoặc trạng thái công bố. “Không phát sinh exception” chỉ là một phần nhỏ của oracle.

### 1.1. Ba lớp cơ bản

| Lớp | Phạm vi được kiểm tra | Phụ thuộc thường dùng | Điều chứng minh tốt |
|---|---|---|---|
| Unit | Một đơn vị logic có ranh giới rõ, như hàm biến đổi hoặc model SQL | Dữ liệu nhỏ, cố định; phụ thuộc nghiệp vụ được cung cấp trực tiếp | Nhánh tính toán, lọc, NULL, biên thời gian, quy tắc khóa |
| Integration | Một hoặc vài ranh giới giữa các thành phần | Engine, hệ lưu trữ, connector hoặc dịch vụ thật trong môi trường thử | Kiểu dữ liệu, định dạng, quyền, transaction, đọc/ghi, tương thích |
| End to end | Luồng đã xác định từ đầu vào đến kết quả phục vụ | Chuỗi triển khai có bộ điều phối, cấu hình và các thành phần cần thiết | Cách các bước ghép lại để tạo sản phẩm dữ liệu đúng |

“Unit” không bắt buộc là một dòng code hoặc một phương thức riêng tư. Một phép biến đổi DataFrame hay một model SQL có thể là đơn vị logic phù hợp. Nó vẫn có thể chạy qua engine tính toán để thực thi đúng ngữ nghĩa; điều cần kiểm soát là phạm vi hành vi và các phụ thuộc được đưa vào.

Ngược lại, một test chỉ có vài dòng code nhưng kết nối cơ sở dữ liệu thật, đọc file thật và kiểm tra quá trình ghi có thể là integration test.

Bài viết [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html) mô tả cách tổ chức kiểm thử theo độ rộng và chi phí, đồng thời lưu ý sự khác nhau trong thuật ngữ. Trong nhóm, nên ghi rõ phạm vi và phụ thuộc của test, thay vì tranh luận chỉ dựa trên nhãn.

### 1.2. Integration và end to end là một phổ về độ rộng

Một test “đọc Parquet rồi ghi bảng đích” là integration test cho hai đầu đọc/ghi. Nếu hành trình sản phẩm còn gồm manifest, lịch chạy, kiểm tra chất lượng và công bố, test đó chưa bao phủ toàn bộ hành trình.

Một test từ lúc đưa tệp vào vùng tiếp nhận đến khi truy vấn view phục vụ được cập nhật có thể là end to end **trong ranh giới pipeline đó**. Nó chưa chứng minh hệ thống nghiệp vụ tạo tệp nguồn đúng, nếu phần đó nằm ngoài phạm vi.

Hãy mô tả ranh giới bằng câu cụ thể:

> Test bắt đầu từ một tệp đã chốt trong vùng thử, kích hoạt đúng workflow, kết thúc bằng việc truy vấn phiên bản bảng phục vụ được công bố và bằng chứng chất lượng.

Nếu thay nguồn thật bằng stub, ghi rõ phần đã được thay thế. Một luồng có thể end to end trong phạm vi đội sở hữu nhưng vẫn có thành phần ngoài phạm vi cần contract test hoặc integration test khác.

### 1.3. Các câu hỏi không thuộc riêng một lớp

Kiểm tra schema, chất lượng dữ liệu, retry hoặc hiệu năng không tự xác định lớp:

- Schema kỳ vọng của một hàm biến đổi có thể được kiểm tra ở unit.
- Khả năng lưu decimal đúng scale qua connector cần integration.
- Schema nhìn thấy qua view phục vụ sau một lần chạy hoàn chỉnh có thể thuộc end to end.
- Hiệu năng và độ chịu tải cần điều kiện đo riêng; một end to end test nhỏ chạy nhanh không chứng minh pipeline xử lý được sản lượng thật.

Tương tự, kiểm tra dữ liệu thực trong vận hành và kiểm thử code có quan hệ bổ sung. Một unit test tĩnh chứng minh hành vi ở các đầu vào đã chọn; data quality check trên lô hiện tại xem giả định còn đúng với dữ liệu mới hay không.

## 2. Một pipeline và hợp đồng làm ví dụ

### 2.1. Hành trình cần kiểm thử

Giả sử pipeline nhận các tệp đơn hàng đã chốt theo ngày UTC, chuẩn hóa và tổng hợp giá trị đơn được thanh toán:

~~~mermaid
flowchart LR
    A["Tệp và manifest đã chốt"] --> B["Tiếp nhận raw"]
    B --> C["Chuẩn hóa và nhận diện phát lại"]
    C --> D["Phân loại hợp lệ, loại nghiệp vụ, cách ly"]
    D --> E["Tổng hợp theo ngày và đồng tiền"]
    E --> F["Kiểm tra và công bố phiên bản"]
    F --> G["Bảng hoặc view phục vụ"]
    D --> Q["Bằng chứng và dữ liệu cách ly"]
~~~

Trong triển khai thực, các bước có thể do dbt, Spark hoặc các công cụ khác đảm nhận, được bộ điều phối gọi và công cụ DataOps theo dõi. Phân lớp kiểm thử vẫn dựa trên ranh giới hành vi.

### 2.2. Hợp đồng tối thiểu

Đối với ngày D, pipeline xử lý thời gian phát sinh trong khoảng:

~~~text
D 00:00:00 UTC <= occurred_at < D+1 00:00:00 UTC
~~~

Các quy định của ví dụ:

1. Một event_id biểu diễn một đơn; mỗi đơn trong fixture chỉ có một mặt hàng và không có phiên bản cập nhật.
2. Nguồn có thể phát lại cùng event_id với cùng payload nghiệp vụ. Bản phát lại giống hệt không được làm tăng số đơn.
3. Nếu cùng event_id có hai payload khác nhau, không được chọn tùy ý; phạm vi liên quan phải bị giữ để điều tra.
4. Các trường event_id, occurred_at, status, quantity, unit_price_minor và currency đều bắt buộc.
5. status chỉ là paid hoặc cancelled; currency chỉ là USD hoặc EUR.
6. quantity là số nguyên dương; unit_price_minor là số nguyên không âm.
7. Sự kiện cancelled hợp lệ được giữ dấu vết nhưng không tham gia tổng giá trị đơn paid.
8. amount_minor = quantity × unit_price_minor; đơn vị là cent cho cả USD và EUR trong ví dụ.
9. Đầu ra có grain một dòng cho mỗi (order_day, currency), gồm paid_order_count và paid_amount_minor.
10. Không trộn các đồng tiền. Không tự diễn giải tổng giá trị đơn paid thành doanh thu kế toán.
11. Lô này được phép công bố một phần hợp lệ nếu dữ liệu lỗi có bằng chứng cách ly và sản phẩm nêu rõ độ phủ. Lỗi hạ tầng hoặc kiểm tra chưa hoàn tất không được coi là một bản ghi dữ liệu không hợp lệ rồi bỏ qua.
12. Một lần chạy lại cùng đầu vào phải tạo cùng trạng thái dữ liệu phục vụ, không cộng thêm tổng hoặc bản ghi.

Một trường hợp không có đơn paid hợp lệ sẽ tạo **không có dòng tổng hợp** trong hợp đồng này, cùng metadata cho biết cửa sổ đã hoàn tất. Nó khác trường hợp chưa chạy hoặc bị mất dữ liệu. Nếu sản phẩm cần dòng số 0 cho mọi đồng tiền, phải viết hợp đồng và test khác tương ứng.

### 2.3. Fixture nhỏ có các ranh giới quan trọng

Kiểm tra ngày **2024-01-10 UTC** với tám dòng nguồn:

| Dòng nguồn | event_id | occurred_at UTC | status | quantity | unit_price_minor | currency |
|---:|---|---|---|---:|---:|---|
| 1 | E1 | 2024-01-10 00:00:00 | paid | 2 | 1500 | USD |
| 2 | E1 | 2024-01-10 00:00:00 | paid | 2 | 1500 | USD |
| 3 | E2 | 2024-01-10 23:59:59 | paid | 1 | 2500 | USD |
| 4 | E3 | 2024-01-10 12:00:00 | cancelled | 1 | 900 | USD |
| 5 | E4 | 2024-01-11 00:00:00 | paid | 1 | 700 | USD |
| 6 | E5 | 2024-01-10 08:00:00 | paid | 0 | 1000 | USD |
| 7 | E6 | 2024-01-10 09:00:00 | paid | 1 | NULL | USD |
| 8 | E7 | 2024-01-10 10:00:00 | paid | 3 | 500 | EUR |

Dòng 2 là bản phát lại giống hệt E1, không phải một đơn thứ hai. E4 nằm đúng biên kết thúc nên không thuộc ngày đang xử lý. E5 và E6 không đạt dữ liệu bắt buộc. E3 hợp lệ nhưng bị loại khỏi tổng paid theo nghiệp vụ.

Đầu ra kỳ vọng:

| order_day | currency | paid_order_count | paid_amount_minor |
|---|---|---:|---:|
| 2024-01-10 | EUR | 1 | 1500 |
| 2024-01-10 | USD | 2 | 5500 |

Giải thích độc lập từ hợp đồng:

~~~text
USD = E1: 2 × 1500 + E2: 1 × 2500 = 5500 cent
EUR = E7: 3 × 500 = 1500 cent
~~~

Đối soát định tuyến trong fixture:

~~~text
8 dòng nhận
= 1 dòng phát lại
+ 1 sự kiện ngoài ngày
+ 1 sự kiện cancelled hợp lệ
+ 2 sự kiện cách ly
+ 3 sự kiện paid được tổng hợp
~~~

Đẳng thức này phù hợp vì mỗi dòng của fixture được phân loại theo một nhánh rời nhau. Khi có nhiều vi phạm trên cùng bản ghi, đếm số vi phạm không còn dùng được để cộng vào số bản ghi nhận.

## 3. Unit test: kiểm chứng logic bằng dữ liệu đã biết

### 3.1. Chọn đơn vị có hành vi ổn định

Có thể tách đơn vị cần kiểm tra thành:

~~~text
transform(
    input_records,
    target_day,
    reference_inputs,
    evaluation_time
) -> accepted, quarantined, excluded, aggregate
~~~

Không phải mọi tham số đều cần trong ví dụ, nhưng cấu trúc cho thấy các yếu tố ảnh hưởng kết quả nên được cung cấp tường minh. Tránh để logic tự lấy ngày hiện tại, đọc ngầm một bảng dùng chung hoặc phụ thuộc thứ tự tệp.

Nên tách việc đọc/ghi khỏi phần biến đổi khi kiến trúc cho phép. Khi đó unit test có thể cấp tập nhỏ trực tiếp, còn integration test kiểm tra adapter đọc/ghi thật.

Với SQL, một model hoặc tập truy vấn biến đổi được gọi bằng đầu vào thử. Với DataFrame, một hàm nhận DataFrame và trả DataFrame là ranh giới thường hữu ích. Unit test không nhất thiết giả lập mọi lời gọi của engine.

### 3.2. Chọn ca từ hợp đồng, không chỉ từ dữ liệu đang có

| Hành vi | Ca unit cần có |
|---|---|
| Tính tiền | quantity > 1 để bắt lỗi quên nhân |
| Lọc trạng thái | cancelled không góp vào tổng paid |
| Khoảng thời gian | Đúng S được nhận; đúng E bị loại |
| Dữ liệu thiếu | NULL không thành 0 hoặc bị âm thầm bỏ |
| Miền số lượng | 0 và giá trị âm đi nhánh không hợp lệ |
| Đồng tiền | USD và EUR tạo các nhóm riêng |
| Phát lại | Hai bản sao cùng sự kiện không tăng count/tổng |
| Xung đột sự kiện | Cùng event_id khác payload không được chọn ngẫu nhiên |
| Tập rỗng | Đầu ra rỗng có schema đúng và kết quả hoàn tất rõ |
| Không có paid | cancelled-only tạo hành vi đã quy định |

Fixture chính gom vài ranh giới để theo dõi xuyên suốt. Khi xây suite thực, nên có các ca nhỏ riêng cho hành vi cần chẩn đoán, thay vì chỉ một fixture lớn có hàng trăm dòng.

Một test nên có tên thể hiện hành vi như “sự kiện đúng biên kết thúc thuộc cửa sổ sau”, không chỉ “test_transform_3”. Kết quả thất bại cần giúp người đọc hiểu hợp đồng nào bị vi phạm.

### 3.3. Kết quả kỳ vọng phải độc lập với code đang kiểm tra

Không gọi chính hàm tính tổng của sản phẩm để tạo expected. Nếu hàm đó sai, actual và expected có thể sai giống nhau.

Với fixture nhỏ, viết expected từ bảng và phép tính tay như 5500 USD-cent và 1500 EUR-cent. Với trường hợp lớn hơn, kết hợp các bất biến có căn cứ, nhưng không thay toàn bộ kiểm thử bằng một checksum không giải thích được.

Cũng không chép nguyên logic triển khai vào test rồi so hai bản. Test cần kiểm chứng hành vi công khai; cấu trúc câu SQL hoặc tên hàm nội bộ có thể thay đổi mà hành vi vẫn đúng.

### 3.4. Một bộ khung SQL so sánh đầu ra

Đoạn sau minh họa test harness tự chứa. Phần actual biểu diễn phép biến đổi đang được thử. Khi đưa vào dự án, harness phải **gọi logic sản phẩm thật** hoặc nạp model thật với fixture, thay vì duy trì một bản sao riêng chỉ dành cho test.

Trong fixture này, bản phát lại có payload giống nhau hoàn toàn. SELECT DISTINCT chỉ được dùng theo giả định đó; ca cùng event_id khác payload cần kiểm tra riêng và không được giải quyết bằng cách chọn tùy ý.

~~~sql
WITH input_records(
    event_id, occurred_at, status,
    quantity, unit_price_minor, currency
) AS (
    VALUES
        ('E1', TIMESTAMPTZ '2024-01-10 00:00:00+00',
         'paid',      2::bigint, 1500::bigint, 'USD'),
        ('E1', TIMESTAMPTZ '2024-01-10 00:00:00+00',
         'paid',      2::bigint, 1500::bigint, 'USD'),
        ('E2', TIMESTAMPTZ '2024-01-10 23:59:59+00',
         'paid',      1::bigint, 2500::bigint, 'USD'),
        ('E3', TIMESTAMPTZ '2024-01-10 12:00:00+00',
         'cancelled', 1::bigint,  900::bigint, 'USD'),
        ('E4', TIMESTAMPTZ '2024-01-11 00:00:00+00',
         'paid',      1::bigint,  700::bigint, 'USD'),
        ('E5', TIMESTAMPTZ '2024-01-10 08:00:00+00',
         'paid',      0::bigint, 1000::bigint, 'USD'),
        ('E6', TIMESTAMPTZ '2024-01-10 09:00:00+00',
         'paid',      1::bigint, NULL::bigint, 'USD'),
        ('E7', TIMESTAMPTZ '2024-01-10 10:00:00+00',
         'paid',      3::bigint,  500::bigint, 'EUR')
),
distinct_payloads AS (
    SELECT DISTINCT
        event_id, occurred_at, status,
        quantity, unit_price_minor, currency
    FROM input_records
),
in_window AS (
    SELECT *
    FROM distinct_payloads
    WHERE occurred_at >=
          TIMESTAMPTZ '2024-01-10 00:00:00+00'
      AND occurred_at <
          TIMESTAMPTZ '2024-01-11 00:00:00+00'
),
classified AS (
    SELECT
        *,
        CASE
            WHEN event_id IS NULL
              OR BTRIM(event_id) = ''
              OR status IS NULL
              OR status NOT IN ('paid', 'cancelled')
              OR quantity IS NULL
              OR quantity <= 0
              OR unit_price_minor IS NULL
              OR unit_price_minor < 0
              OR currency IS NULL
              OR currency NOT IN ('USD', 'EUR')
                THEN 'quarantine'
            WHEN status = 'cancelled'
                THEN 'business_excluded'
            ELSE 'accepted'
        END AS route
    FROM in_window
),
actual AS (
    SELECT
        DATE '2024-01-10' AS order_day,
        currency,
        COUNT(*) AS paid_order_count,
        SUM(quantity::numeric * unit_price_minor)
            AS paid_amount_minor
    FROM classified
    WHERE route = 'accepted'
    GROUP BY currency
),
expected(
    order_day, currency,
    paid_order_count, paid_amount_minor
) AS (
    VALUES
        (DATE '2024-01-10', 'EUR', 1::bigint, 1500::numeric),
        (DATE '2024-01-10', 'USD', 2::bigint, 5500::numeric)
),
unexpected AS (
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM actual
    EXCEPT ALL
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM expected
),
missing AS (
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM expected
    EXCEPT ALL
    SELECT
        order_day, currency,
        paid_order_count, paid_amount_minor
    FROM actual
)
SELECT 'unexpected' AS difference_type, *
FROM unexpected
UNION ALL
SELECT 'missing' AS difference_type, *
FROM missing;
~~~

Kết quả mong đợi là **0 dòng khác biệt**. Test runner cần chuyển việc có dòng khác biệt thành kiểm thử thất bại; chạy SELECT xong không lỗi cú pháp chưa có nghĩa test đã PASS.

So sánh hai chiều bắt cả giá trị không mong đợi lẫn giá trị bị thiếu. EXCEPT ALL giữ ý nghĩa số lần xuất hiện; EXCEPT thông thường loại trùng nên có thể che việc đầu ra bị nhân bản. Hai truy vấn cần có cột tương ứng và kiểu tương thích. [PostgreSQL 16 — Combining Queries](https://www.postgresql.org/docs/16/queries-union.html).

Harness này chỉ minh họa phép tổng hợp và một phần định tuyến. Nó chưa kiểm tra lỗi occurred_at thiếu hoặc sai định dạng ở bước tiếp nhận, chưa kiểm tra event_id xung đột và chưa kiểm tra side effect ghi đích. Cần có ca riêng cho các phần đó.

Đối với đường cách ly, thêm kiểm tra rằng tập khóa và lý do là:

| event_id | Lý do |
|---|---|
| E5 | quantity_positive |
| E6 | unit_price_required |

Không chỉ kiểm tra có đúng hai dòng cách ly; hai khóa sai bị cách ly vẫn có thể cho đúng số lượng. Tương tự, kiểm tra E3 bị loại theo nghiệp vụ và E4 không được đưa vào ngày đang xử lý.

### 3.5. So sánh phải có ngữ nghĩa dữ liệu rõ

Một phép assert nên trả lời các câu hỏi:

- **Thứ tự dòng:** có phải phần hợp đồng không? Bảng hoặc DataFrame thường không có thứ tự ổn định nếu chưa quy định.
- **Số lần xuất hiện:** đang so đa tập hay tập không trùng? Khử trùng trước assert có thể che lỗi.
- **Schema:** tên cột, kiểu, precision/scale và thuộc tính bắt buộc nào cần khớp?
- **NULL:** NULL phải ở vị trí nào; có được coi bằng chuỗi rỗng hoặc 0 không?
- **Số thực:** cần bằng chính xác hay trong sai số có căn cứ?
- **Thời gian:** đang so thời điểm UTC hay chuỗi hiển thị phụ thuộc session timezone?

Với số tiền integer hoặc decimal theo hợp đồng, ưu tiên so chính xác. Đừng dùng sai số số thực rộng đến mức một khoản lệch tiền nhỏ được bỏ qua mà chưa có căn cứ nghiệp vụ.

Tài liệu PySpark 4.0.0 cung cấp assertDataFrameEqual với lựa chọn về thứ tự, sai số và cách xét schema. Cần đọc các tham số và mặc định của đúng phiên bản đang dùng; việc gọi hàm assert không tự bảo đảm tất cả thuộc tính hợp đồng đều được kiểm tra. [PySpark — assertDataFrameEqual](https://spark.apache.org/docs/4.0.0/api/python/reference/api/pyspark.testing.assertDataFrameEqual.html).

Để kiểm tra đầy đủ, có thể cần assert schema riêng bên cạnh assert dữ liệu. Đầu ra rỗng càng cần schema tường minh, vì không có dòng để giúp nhận ra kiểu suy luận sai.

### 3.6. Mock và stub dùng để giới hạn phạm vi

Stub trả đầu vào đã biết; mock có thể giúp kiểm tra tương tác với một phụ thuộc. Chúng hữu ích khi muốn thử logic điều khiển mà không gọi dịch vụ thật.

Ví dụ, unit test cho điều phối có thể giả lập bộ đọc manifest trả “chưa chốt”, rồi khẳng định hàm công bố không được gọi. Test này chứng minh hành vi nhánh điều khiển, chưa chứng minh manifest thật được đọc hoặc quyền thật ngăn ghi.

Không mock chính hàm tính tiền rồi khẳng định đầu ra đúng. Nếu mọi lời gọi đọc, biến đổi, ghi và kiểm tra đều trả thành công giả lập, bài test chủ yếu kiểm chứng chuỗi gọi theo giả định đã đặt, không kiểm chứng hành trình dữ liệu.

## 4. Integration test: kiểm chứng ranh giới thật

### 4.1. Chọn ranh giới từ rủi ro

Các thành phần riêng lẻ đúng vẫn có thể không làm việc đúng với nhau:

| Ranh giới | Lỗi có thể chỉ lộ khi tích hợp |
|---|---|
| Tệp → engine | Schema suy luận sai, NULL bị đọc thành chuỗi, timezone sai |
| Engine → bảng đích | Decimal mất scale, timestamp đổi cách biểu diễn, cột bị đảo |
| Connector → dịch vụ | Phân trang thiếu, timeout, retry sai, mapping tên trường |
| Bảng ứng viên → công bố | Giao dịch chưa hoàn tất, view trỏ sai phiên bản |
| Bộ điều phối → job | Tham số ngày sai, cấu hình hoặc quyền khác |
| Engine thử → engine mục tiêu | Hàm SQL, ngữ nghĩa cast hoặc NULL khác |

Integration test nên dùng thành phần thật tại ranh giới đang được thử. Với phần nằm ngoài mục tiêu, vẫn có thể dùng stub có mô tả rõ để giữ test nhỏ.

Ví dụ kiểm tra đọc Parquet có thể dùng tệp nhỏ được tạo sẵn trong vùng thử và engine thật, không cần chạy toàn bộ workflow. Test kiểm tra ghi bảng cần ghi và đọc lại từ hệ đích, không chỉ assert rằng writer được gọi.

### 4.2. Ca đọc/ghi cho pipeline đơn hàng

Một integration test có thể gồm:

~~~text
Given:
    Một tệp Parquet nhỏ có schema được kiểm soát trong namespace thử.
    Một bảng đích riêng chưa có dữ liệu.
    Cấu hình engine, timezone và connector giống điều kiện cần kiểm tra.

When:
    Dùng reader và writer của sản phẩm để đọc, biến đổi và ghi.
    Đọc lại kết quả bằng đường truy cập đích thực tế.

Then:
    Tập dữ liệu đọc lại khớp expected.
    Schema, đơn vị và thời gian không bị đổi.
    Partition và khóa đích đúng.
    Các bản ghi lỗi được lưu đúng nơi với lý do.
~~~

Nếu đầu vào thật là CSV hoặc JSON, cần ca cho chính định dạng đó. Chuyển mọi fixture sang một DataFrame đã có kiểu trước khi test reader sẽ bỏ qua phần rủi ro chuyển kiểu.

Fixture về số tiền nên có giá trị thể hiện precision/scale cần thiết và gần các ranh giới kiểu dữ liệu trong hợp đồng. Fixture về thời gian cần có biên ngày và offset có chủ đích. Không chỉ dùng “2024-01-10 12:00” không có múi giờ rồi trông chờ mọi engine hiểu giống nhau.

### 4.3. Kiểm tra retry và tính nguyên tử ở nơi có side effect

Một test đơn vị có thể chứng minh hàm biến đổi cho cùng đầu ra khi nhận cùng đầu vào. Nó không chứng minh việc **ghi lại** cùng đầu ra không tạo trùng.

Để kiểm tra điều này, cần integration test với trạng thái đích:

1. Ghi fixture lần đầu và đọc trạng thái đích.
2. Thực hiện lại đúng thao tác hoặc mô phỏng retry.
3. Đọc đích và so sánh với trạng thái mong đợi.
4. Kiểm tra số khóa, giá trị và phiên bản, không chỉ số tác vụ thành công.

Với đầu ra tổng hợp, nếu lần đầu có USD 5500 và EUR 1500, retry cùng lô không được làm thành USD 11000 và EUR 3000.

Một ca khác có thể tạo lỗi sau khi ghi ứng viên nhưng trước công bố. Điều cần kiểm tra là người dùng vẫn nhìn thấy phiên bản cũ hoàn chỉnh, hoặc trạng thái chưa có phiên bản được công bố theo hợp đồng; không nhìn thấy một nửa kết quả mới.

Nếu hệ có nhiều hệ lưu trữ và không có giao dịch chung, kiểm tra giao thức phục hồi thực tế. Đừng coi một transaction ở cơ sở dữ liệu metadata là bằng chứng mọi tệp đã được ghi nguyên tử.

### 4.4. Sự giống nhau của môi trường phải có mục đích

Môi trường integration không nhất thiết giống production về sản lượng, nhưng cần tương đồng ở các yếu tố mà test muốn kiểm tra:

- Phiên bản engine và connector.
- Định dạng, kiểu dữ liệu và cấu hình liên quan.
- Mô hình quyền, schema và cách định danh đối tượng.
- Cơ chế ghi, commit và đọc lại.
- Timezone và các thiết lập ảnh hưởng biểu thức.

Một cơ sở dữ liệu in-memory khác dialect có thể hữu ích cho một số logic, nhưng không chứng minh SQL hoặc hành vi ghi sẽ giống warehouse mục tiêu. Nếu cố ý dùng hệ thay thế, ghi rõ giới hạn và giữ test trên hệ mục tiêu cho ranh giới quan trọng.

Không cần mang mọi phụ thuộc production vào mỗi integration test. Làm vậy tăng chi phí và làm khó xác định lỗi; hãy dùng vài thành phần thật cần thiết cho câu hỏi đang kiểm tra.

### 4.5. Cô lập dữ liệu thử và dọn đúng phạm vi

Mỗi lần chạy nên có namespace hoặc run_id riêng cho đối tượng thử. Nó giúp:

- Chạy song song không ghi đè dữ liệu của nhau.
- Không đọc nhầm dữ liệu còn sót từ lần trước.
- Truy vết fixture, phiên bản code và kết quả.
- Dọn đúng tài nguyên do test tạo.

Dọn dữ liệu là một phần của fixture lifecycle, nhưng nên giữ bằng chứng cần thiết khi test thất bại theo chính sách. Một test thất bại rồi xóa hết log, bảng diff và input khiến việc điều tra khó hơn.

Không dùng đầu vào “lấy vài dòng mới nhất ở production” cho test quyết định hành vi nếu không chốt phiên bản và expected. Dữ liệu thay đổi có thể làm test thất bại mà code không đổi, hoặc làm một nhánh từng được bao phủ biến mất.

## 5. End to end test: kiểm chứng hành trình đã triển khai

### 5.1. Bắt đầu và kết thúc ở ranh giới sản phẩm

Với pipeline ví dụ, một end to end test có thể bắt đầu khi tệp và manifest được đặt vào vùng tiếp nhận thử, kích hoạt đúng workflow đang được triển khai, rồi kết thúc khi người dùng có thể truy vấn kết quả qua view phục vụ.

Không gọi trực tiếp hàm tổng hợp rồi đặt tên test là end to end nếu hành trình thực tế còn phụ thuộc reader, tham số ngày, ghi ứng viên, chất lượng và công bố.

Một test đi qua nhiều thành phần nhưng bỏ qua cổng kiểm tra chất lượng chưa bao phủ hành trình công bố. Tương tự, chạy hết DAG nhưng không kiểm tra dữ liệu ở đích mới chứng minh các tác vụ kết thúc theo tiêu chí kỹ thuật của chúng.

### 5.2. Kịch bản đầu ra đúng cho fixture chính

~~~text
Given:
    Một namespace thử riêng.
    Tám dòng nguồn như fixture, trong tệp có schema đã định.
    Manifest xác nhận tệp đã chốt, số dòng và phạm vi.
    Bảng phục vụ chưa có phiên bản của ngày 2024-01-10.
    Đồng hồ, timezone và tham số ngày được cố định.

When:
    Kích hoạt workflow theo đường triển khai được hỗ trợ.
    Chờ kết quả hoàn tất trong thời hạn hữu hạn.

Then:
    Phiên bản công bố thuộc đúng ngày và đúng run.
    Bảng phục vụ có đúng hai dòng EUR/USD với expected.
    E5 và E6 có bằng chứng cách ly đúng lý do.
    E3 không góp vào paid; E4 không lọt sang ngày 10.
    E1 không bị đếm hai lần.
    Metadata nêu đúng phần dữ liệu đã nhận và định tuyến.
    Không có dữ liệu của test bị ghi ra ngoài namespace thử.
~~~

Expected của test vẫn đến từ hợp đồng, không lấy “kết quả query hiện tại rồi chụp lại” làm chuẩn mà chưa xác nhận.

Cần xác định metadata từng bước có grain gì. Ví dụ raw_row_count = 8, replay_rows = 1 và accepted_events = 3 không cùng tên với số dòng aggregate = 2. Một báo cáo “processed = 8” không tự giải thích tám dòng đã đi đâu.

### 5.3. Kịch bản từ chối và phục hồi

End to end không chỉ có đường thành công. Chọn một số ca lỗi có tác động lớn và khó chứng minh ở lớp hẹp hơn:

| Kịch bản độc lập | Điều cần quan sát |
|---|---|
| Manifest chưa chốt | Không công bố phiên bản mới; trạng thái chờ thể hiện đúng |
| Không đọc được đối tượng bắt buộc | Workflow không báo thành công hoàn chỉnh; không công bố phần thiếu ngoài hợp đồng |
| Bộ kiểm tra chất lượng không chạy được | Không biến ERROR thành “0 vi phạm” rồi công bố |
| Writer lỗi trước commit | Không có kết quả phục vụ dở dang |
| Mất phản hồi sau commit | Retry hoặc phục hồi không tạo thêm dòng/tổng |
| Công bố thất bại | Phiên bản ứng viên không tự được coi đã phục vụ |
| Chạy lại cùng lô | Trạng thái dữ liệu cuối cùng giữ nguyên theo hợp đồng |

Không cần lặp tất cả lỗi giả lập ở end to end. Nhiều biến thể lỗi dữ liệu đã có thể được kiểm tra nhanh và rõ hơn ở unit hoặc integration. Giữ ở end to end những hành trình và cam kết xuyên thành phần thực sự cần kiểm chứng.

Mọi fault injection phải có vị trí và kết quả mong đợi rõ ràng. “Làm job thất bại ngẫu nhiên” không giúp biết pipeline phải phục hồi ở trạng thái nào.

### 5.4. Chờ hoàn tất bằng điều kiện, không ngủ một khoảng tùy ý

Một pipeline bất đồng bộ có thể hoàn tất chậm hơn lúc khác. Cách “đợi 30 giây rồi assert” có thể thất bại do môi trường chậm hoặc pass bằng dữ liệu cũ.

Nên theo dõi trạng thái đúng run_id hoặc phiên bản, với:

- Điều kiện hoàn tất rõ.
- Timeout hữu hạn và thông tin lỗi khi hết thời gian.
- Khoảng truy vấn trạng thái phù hợp.
- Phân biệt workflow kết thúc với dữ liệu đã được công bố.
- Kiểm tra dữ liệu thuộc lần chạy thử, không chỉ dữ liệu nào đó đã có ở đích.

Nếu timeout, thu thập trạng thái các bước, vị trí tệp, phiên bản đích và mã lỗi. Không tự đánh dấu thành công vì có thể job sẽ xong sau đó.

### 5.5. Điều end to end nhỏ chưa chứng minh

Một lần chạy fixture nhỏ không chứng minh:

- Sản lượng production đáp ứng thời hạn.
- Hành vi khi dữ liệu bị lệch phân vùng hoặc rất nhiều khóa.
- Hệ thống ngoài ranh giới test luôn cung cấp dữ liệu đúng.
- Mọi nhánh logic đã được kiểm tra.
- Dữ liệu ngày mai vẫn thỏa giả định.

Các câu hỏi đó cần kiểm thử hiệu năng, độ chịu lỗi, contract test, kiểm tra dữ liệu vận hành hoặc các lớp khác. Giữ giới hạn trong mô tả test để kết quả được dùng đúng ý nghĩa.

## 6. Ghép ba lớp thành một bộ kiểm thử

### 6.1. Chọn lớp hẹp nhất đủ chứng minh rủi ro

Một nguyên tắc hữu ích là bắt đầu từ hành vi cần bảo vệ rồi chọn phạm vi nhỏ nhất có đủ thành phần thật để kiểm chứng nó.

| Rủi ro | Lớp chính nên kiểm tra | Bổ sung có ích |
|---|---|---|
| Quên nhân quantity | Unit | Một đường end to end xác nhận đầu ra phục vụ |
| Dùng <= E thay vì < E | Unit | Integration nếu reader chuyển timezone |
| Quên nhóm theo currency | Unit | End to end quan sát hai đồng tiền |
| Decimal bị đổi qua connector | Integration | Unit kiểm tra schema đầu ra biến đổi |
| Tham số ngày truyền sai từ workflow | Integration với bộ điều phối, hoặc end to end | Unit kiểm tra hàm dựng tham số nếu có logic |
| Bảng đích bị cộng thêm khi retry | Integration có trạng thái đích | End to end cho một hành trình retry quan trọng |
| Cổng chất lượng bị bỏ qua | End to end | Unit/integration kiểm tra nhánh điều khiển |
| Nguồn thực tế có mã mới | Data quality/contract check | Unit thêm ca cho hành vi khi gặp mã mới |
| Xử lý không kịp lượng dữ liệu lớn | Kiểm thử hiệu năng riêng | Dùng cùng cam kết dữ liệu để đối soát kết quả |

Một rủi ro có thể được quan sát ở nhiều lớp, nhưng mục đích khác nhau. Unit bắt công thức sai nhanh và chỉ ra nhánh cụ thể; end to end xác nhận công thức đúng đã được ghép và công bố qua đường triển khai.

### 6.2. Không dùng kim tự tháp như một tỷ lệ bắt buộc

Thường có thể kiểm tra nhiều tổ hợp logic bằng unit vì dữ liệu nhỏ và dễ định vị lỗi. Integration ít hơn nhưng tập trung ranh giới quan trọng. End to end chọn những hành trình và thất bại có giá trị bảo vệ cao.

Không có tỷ lệ như 70/20/10 phù hợp cho mọi pipeline. Một nền tảng chủ yếu nối nhiều hệ có thể cần nhiều integration test; một bộ biến đổi nghiệp vụ phức tạp có thể cần nhiều unit test. Quyết định dựa trên rủi ro, chi phí chạy, thời gian phản hồi và khả năng chẩn đoán.

Đừng viết một end to end test cho mỗi nhánh CASE nếu nhánh đó có thể được chứng minh rõ bằng unit. Cũng đừng dùng toàn bộ mock để giảm chi phí rồi bỏ trống việc kiểm tra ranh giới thật.

### 6.3. Chạy ở các giai đoạn phù hợp

Một cách bố trí CI/CD có thể là:

~~~mermaid
flowchart LR
    A["Thay đổi code và hợp đồng"] --> B["Kiểm tra tĩnh và unit"]
    B --> C["Integration trong namespace thử"]
    C --> D["End to end của hành trình trọng yếu"]
    D --> E["Triển khai theo chính sách"]
    E --> F["Kiểm tra chất lượng và quan sát vận hành"]
~~~

Thời điểm chạy cần theo dự án:

- Unit cung cấp phản hồi nhanh khi phát triển và trong CI.
- Integration chạy khi thay đổi logic hoặc thành phần ảnh hưởng ranh giới, với engine/cấu hình cần thiết.
- End to end chạy trên bản triển khai thử có thể truy vết trước bước phát hành thích hợp.
- Sau triển khai, smoke test và quan sát dữ liệu thực hỗ trợ phát hiện cấu hình hoặc đầu vào khác môi trường thử.

Không mặc định mọi integration hoặc end to end phải chạy theo lịch đêm; nếu chúng bảo vệ rủi ro quan trọng của một thay đổi, cần kết quả ở thời điểm ra quyết định tương ứng.

Một test bị bỏ qua phải được ghi là skipped hoặc tương đương, không nhập chung vào PASS. Lỗi thiết lập môi trường cần tách với lỗi assertion dữ liệu nhưng vẫn phải được xử lý trước khi dựa vào bộ kiểm thử để quyết định.

### 6.4. Lưu dấu vết đủ để giải thích thất bại

Kết quả nên liên kết được:

~~~text
test_id và loại/phạm vi
hành vi hoặc hợp đồng đang bảo vệ
phiên bản code và cấu hình
phiên bản engine/adapter quan trọng
fixture_version
run_id hoặc namespace
expected và actual diff
kết quả schema, dữ liệu và side effect
thời điểm bắt đầu/kết thúc
log hoặc bằng chứng lỗi
~~~

Không chỉ lưu một ảnh chụp dashboard xanh. Khi sai dữ liệu, hiển thị các khóa thiếu, thừa hoặc giá trị lệch. Khi lỗi hạ tầng, hiển thị component và thao tác thất bại.

Không đưa dữ liệu nhạy cảm hoặc khóa bí mật vào fixture/log chung. Dữ liệu tổng hợp nhỏ thường đủ cho kiểm tra hành vi; nếu cần mẫu thực tế, cần cơ chế sử dụng và bảo vệ phù hợp với dự án.

## 7. Áp dụng trong dbt, Spark và bộ điều phối

### 7.1. dbt: unit test khác data test

dbt mô tả unit test là kiểm tra logic model SQL trên đầu vào tĩnh nhỏ trước khi vật hóa toàn bộ model. Khả năng hỗ trợ và cấu hình phụ thuộc phiên bản, adapter và loại model; cần kiểm tra đúng môi trường dự án. [Unit tests của dbt](https://docs.getdbt.com/docs/build/unit-tests).

Ví dụ về ý nghĩa:

~~~text
Given:
    ref đầu vào có E1 paid quantity=2 unit_price=1500.
When:
    Chạy model đang được thử với đầu vào fixture.
Then:
    Model tạo amount=3000.
~~~

Trong khi đó, các data test như not_null hoặc unique kiểm tra khẳng định trên dữ liệu của tài nguyên. dbt cũng cho phép truy vấn riêng tìm các dòng vi phạm. [Data tests của dbt](https://docs.getdbt.com/docs/build/data-tests).

Một model tính sai toàn bộ số tiền nhưng vẫn có khóa duy nhất và không NULL sẽ vượt các data test đó. Unit test có expected cụ thể sẽ bắt lỗi công thức. Ngược lại, unit test tĩnh đã pass không phát hiện một trạng thái mới vừa xuất hiện ở nguồn; cần kiểm tra dữ liệu đầu vào thực tế.

Không gọi mọi lệnh dbt test là unit test. Xem loại test, đầu vào và điều kiện khẳng định. Một integration test có thể dựng schema thử, chạy model thật với dữ liệu và đọc lại kết quả; end to end còn kiểm tra nó được gọi, kiểm tra và công bố đúng trong workflow rộng hơn.

### 7.2. Spark: logic DataFrame và ranh giới I/O

Một hàm DataFrame nhận input cố định, thực hiện biến đổi và được assert đầu ra có thể nằm trong lớp unit theo ranh giới nhóm đã chọn. Nó vẫn cần Spark để đánh giá biểu thức, schema và phép biến đổi.

Nếu chỉ dựng DataFrame mà không kích hoạt hành vi cần quan sát, một số lỗi thực thi có thể chưa lộ. Phép assert phải buộc đọc kết quả đủ cho điều kiện đang kiểm tra.

Integration test kiểm tra reader/writer, format, catalog, quyền và các hành vi lưu trữ thật. Local mode giúp kiểm tra logic và một số tích hợp, nhưng không chứng minh hành vi ở tải lớn hoặc mọi vấn đề phân tán của cụm production.

Nên cố định schema fixture và cấu hình ảnh hưởng kết quả, nhất là timezone và xử lý giá trị không hợp lệ. Không phụ thuộc thứ tự collect ngẫu nhiên khi thứ tự không thuộc hợp đồng.

### 7.3. Bộ điều phối: cấu trúc DAG khác kết quả dữ liệu

Kiểm tra DAG load được, có đủ task và đúng quan hệ phụ thuộc là có ích, nhưng chưa chứng minh dữ liệu đi qua đúng các bước hoặc kết quả cuối đúng.

Tài liệu Airflow phân biệt các kiểm tra cấu trúc/hành vi nhỏ với việc chạy cả DAG, và đề cập self-check cho kết quả tác vụ. Test chạy DAG có thể cần metadata database và các thành phần thực tế; phạm vi cần được ghi rõ. [Airflow — Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html).

Một cấu trúc đúng vẫn có thể truyền nhầm ngày, trỏ sai schema hoặc bỏ qua lỗi dữ liệu do điều kiện điều phối. Cần integration/end to end để quan sát các ranh giới đó.

Tên API và khả năng chạy thử thay đổi theo phiên bản Airflow. Bài học không đưa một lệnh chạy DAG dùng chung cho mọi dự án; điều cần giữ là sử dụng đúng đường thực thi và biết phần nào được thay thế khi kiểm tra.

## 8. Dấu hiệu bộ kiểm thử tạo cảm giác an toàn sai

| Dấu hiệu | Điều bị bỏ qua | Cách cải thiện |
|---|---|---|
| Chỉ assert job thành công | Dữ liệu có thể sai | Assert đầu ra, metadata và công bố |
| Chỉ so COUNT(*) | Đúng số dòng nhưng sai khóa/giá trị | So schema và đa tập dữ liệu |
| DISTINCT trước mọi assert | Trùng bị che | Giữ số lần xuất hiện |
| Expected dùng lại hàm sản phẩm | Sai giống nhau | Tính expected độc lập |
| Chỉ dùng dữ liệu mới nhất | Test không ổn định và mất ca biên | Fixture có phiên bản |
| Mock cả reader và writer trong test “integration” | Không thử ranh giới thật | Chạy component thật tại ranh giới cần chứng minh |
| Test gọi code copy riêng | Sản phẩm có thể không được thử | Gọi module/model sản phẩm |
| Chạy SQL trên engine khác mà không bổ sung | Bỏ qua dialect và ngữ nghĩa mục tiêu | Integration trên engine liên quan |
| Chờ thời gian cố định | Chậm thì flaky, nhanh có thể đọc dữ liệu cũ | Chờ đúng run/phiên bản với timeout |
| Retry test tới khi xanh | Thất bại không được giải thích | Ghi nhận và xử lý nguyên nhân không ổn định |
| Bỏ ca rỗng | Không phân biệt không có dữ liệu với chưa chạy | Assert schema và metadata hoàn tất |
| Dùng chung bảng thử | Các test tác động lẫn nhau | Namespace và cleanup riêng |

Một cách đánh giá giá trị test là đặt câu hỏi: “Nếu cố ý đổi phép nhân thành cộng, đổi < E thành <= E hoặc bỏ cổng chất lượng, test nào sẽ thất bại?” Không cần thực hiện thay đổi đó trong mọi lần chạy, nhưng câu trả lời giúp thấy một test đang bảo vệ hành vi gì.

## 9. Bài tập tự kiểm tra

Các câu dùng hợp đồng và fixture ở mục 2, trừ khi có dữ kiện riêng. Các lỗi giả định trong từng câu là độc lập, không cộng dồn thay đổi.

### Câu 1 — Phân loại theo ranh giới

Với mỗi test, nêu lớp phù hợp và điều nó chưa chứng minh:

1. Cấp tám dòng fixture trực tiếp vào hàm biến đổi, không đọc/ghi bên ngoài; so aggregate và tập khóa cách ly.
2. Ghi một tệp Parquet thử, dùng reader sản phẩm đọc bằng engine mục tiêu và so schema cùng giá trị timestamp.
3. Dùng một mock writer luôn trả thành công, rồi kiểm tra hàm điều khiển có gọi writer khi kiểm tra đạt.
4. Đặt tệp và manifest thử, kích hoạt workflow đã triển khai, chờ đúng run và truy vấn view phục vụ.
5. Nạp DAG và kiểm tra quan hệ task kiểm tra chất lượng → task công bố.
6. Chạy cùng thao tác ghi hai lần lên bảng thử thật và khẳng định trạng thái đích không bị cộng thêm.

### Câu 2 — Tính expected và tìm test có khả năng bắt lỗi

Tính lại đầu ra của ngày 2024-01-10 UTC. Sau đó cho biết lớp hẹp nào nên bắt từng lỗi:

- Dùng unit_price_minor làm amount_minor, quên nhân quantity.
- Dùng biên cuối <= 2024-01-11 00:00:00 UTC.
- Không nhận diện bản phát lại E1.
- Ghi đúng aggregate nhưng retry dùng phép cộng vào tổng đang có.
- Workflow truyền ngày 2024-01-11 thay vì 2024-01-10.

### Câu 3 — Assertion có đủ mạnh không?

Một test chỉ kiểm tra:

~~~text
Số dòng aggregate = 2
Tổng paid_order_count = 3
Job kết thúc success
~~~

Xét actual sau:

| order_day | currency | paid_order_count | paid_amount_minor |
|---|---|---:|---:|
| 2024-01-10 | USD | 2 | 1500 |
| 2024-01-10 | EUR | 1 | 5500 |

1. Bộ assertion trên có phát hiện lỗi không?
2. Những giá trị nào sai?
3. Cần bổ sung phép so sánh nào?
4. Vì sao chỉ so tổng amount của cả hai đồng tiền vừa không đủ vừa không đúng nghĩa nghiệp vụ?

### Câu 4 — Tập hay đa tập?

Dữ liệu riêng:

~~~text
Expected:
    (A, 10)

Actual:
    (A, 10)
    (A, 10)
~~~

1. So hai chiều bằng EXCEPT thông thường có thể bỏ sót gì?
2. EXCEPT ALL theo hai chiều giúp thể hiện khác biệt thế nào?
3. Nếu hợp đồng yêu cầu khóa A duy nhất, ngoài phép so dữ liệu còn nên có assertion nào?

### Câu 5 — Một end to end test bị gọi tên quá rộng

Một test tên “test_pipeline_e2e” thực hiện:

- Mock bộ đọc luôn trả fixture đã có kiểu.
- Gọi hàm tổng hợp thật.
- Mock bước kiểm tra luôn trả PASS.
- Mock writer luôn trả success.
- Assert workflow không phát sinh lỗi.

Hãy mô tả chính xác phạm vi test đó và nêu ít nhất ba rủi ro chưa được kiểm chứng. Đề xuất một test integration và một test end to end bổ sung có oracle rõ ràng.

### Câu 6 — Thiết kế ca rỗng và retry

Viết Given/When/Then cho hai tình huống độc lập:

1. Manifest xác nhận lô đã chốt không có sự kiện nào trong ngày. Theo hợp đồng, aggregate không có dòng nhưng metadata phải cho biết đã hoàn tất.
2. Bước ghi đích đã commit nhưng mất phản hồi trước khi workflow ghi nhận thành công. Retry cùng đầu vào không được làm tăng dữ liệu.

Nêu thành phần cần chạy thật và bằng chứng phải đọc lại cho mỗi tình huống.

## 10. Gợi ý tự đối chiếu

### Câu 1

| Test | Phân loại hợp lý | Giới hạn chính |
|---|---|---|
| Hàm biến đổi với fixture trực tiếp | Unit theo ranh giới logic đã chọn | Chưa thử reader, writer hoặc workflow thật |
| Parquet → reader thật → engine | Integration | Chưa thử công bố hoặc toàn hành trình |
| Mock writer, kiểm tra nhánh gọi | Unit cho logic điều khiển | Chưa chứng minh ghi dữ liệu thật |
| Tệp/manifest → workflow → view | End to end trong ranh giới mô tả | Chưa chứng minh hệ nguồn ngoài ranh giới hoặc tải production |
| Kiểm tra cấu trúc DAG | Unit hoặc kiểm tra cấu trúc theo cách nhóm quy định | Chưa chứng minh dữ liệu, tham số runtime và quyền |
| Ghi thật hai lần, đọc đích | Integration cho hành vi ghi/retry | Chưa chứng minh toàn bộ workflow phục hồi đúng |

Tên lớp có thể được nhóm quy ước khác một phần. Câu trả lời tốt phải chỉ rõ phụ thuộc thật, phần thay thế và kết luận được phép rút ra.

### Câu 2

Expected là EUR count 1, amount 1500 cent và USD count 2, amount 5500 cent.

Nếu quên nhân quantity, USD thành 1500 + 2500 = 4000, EUR thành 500; unit test có expected cụ thể sẽ bắt.

Nếu nhận cả biên kết thúc, E4 cộng thêm một đơn USD 700 cent, đưa USD thành count 3 và amount 6200. Unit test về khoảng thời gian sẽ bắt; integration bổ sung có thể phát hiện cách reader hoặc timezone làm đổi mốc.

Nếu không loại phát lại E1, USD thành count 3 và amount 8500. Unit test về nhận diện phát lại phải phát hiện. Tuy nhiên việc ghi lại cùng đầu ra vào đích có bị nhân thêm hay không là câu hỏi riêng cần integration.

Nếu writer cộng aggregate hiện có khi retry, kiểm tra hàm biến đổi đơn thuần không đủ. Integration phải ghi, chạy lại và đọc trạng thái đích; end to end có thể giữ một hành trình retry trọng yếu.

Nếu workflow truyền sai ngày, unit của model với target_day đúng vẫn có thể pass. Cần kiểm tra ranh giới truyền tham số từ bộ điều phối hoặc end to end với ngày và expected rõ ràng.

### Câu 3

Bộ assertion đã nêu không phát hiện: actual vẫn có hai dòng, tổng count bằng 3 và job vẫn có thể success.

Hai amount bị gán sang sai currency: USD phải là 5500, EUR phải là 1500. Cần so các cột theo đúng khóa (order_day, currency), bắt cả thiếu, thừa và giá trị sai; đồng thời assert schema và grain khi thuộc hợp đồng.

Tổng số học 1500 + 5500 vẫn bằng nhau nên ngay cả phép so tổng cũng bỏ sót đảo giá trị. Ngoài ra USD-cent và EUR-cent là hai đơn vị khác nhau; cộng thành một số tiền chung không có ý nghĩa nếu chưa có quy tắc quy đổi rõ.

### Câu 4

EXCEPT thông thường loại trùng khi thực hiện phép tập, nên cả hai phía đều biểu diễn cùng một phần tử và có thể không trả khác biệt.

Với EXCEPT ALL, actual trừ expected còn một dòng (A, 10) không mong đợi; expected trừ actual không còn dòng thiếu. Phép so đa tập phát hiện số lần xuất hiện tăng.

Nếu khóa A phải duy nhất, thêm assertion tính duy nhất của khóa để lỗi được báo rõ nguyên nhân. Không dùng DISTINCT trước assert vì nó loại mất bằng chứng trùng.

### Câu 5

Test kiểm tra một phần logic tổng hợp và luồng điều khiển dưới các giả định mock. Nó chưa kiểm chứng end to end của pipeline triển khai.

Các rủi ro chưa được chứng minh gồm reader làm sai kiểu hoặc timezone, kiểm tra chất lượng thật bị lỗi hoặc bị bỏ qua, writer ghi sai đích, thiếu quyền, ghi trùng khi retry và view phục vụ không trỏ đúng phiên bản.

Một integration test bổ sung có thể ghi fixture đúng định dạng vào vùng thử, đọc bằng reader thật và ghi qua writer thật, rồi đọc lại schema và dữ liệu từ đích.

Một end to end test bổ sung đặt fixture cùng manifest vào nguồn thử, gọi workflow thật bằng target_day cố định, chờ đúng run và kiểm tra aggregate, cách ly, metadata cùng phiên bản phục vụ. Thêm một kịch bản riêng kiểm tra cổng chất lượng không cho công bố khi đánh giá bị ERROR.

### Câu 6

Với lô rỗng:

~~~text
Given:
    Manifest đã chốt, số sự kiện của ngày bằng 0,
    namespace thử sạch và schema đầu vào đã biết.

When:
    Chạy workflow theo đường triển khai cần kiểm tra.

Then:
    Không có dòng aggregate của ngày.
    Schema đích đúng.
    Metadata của đúng run xác nhận cửa sổ hoàn tất với số 0.
    Không có công bố giả từ dữ liệu cũ hoặc trạng thái lỗi bị bỏ qua.
~~~

Nếu mục tiêu là logic tập rỗng, có thể unit test đầu ra và schema. Để chứng minh reader, manifest và công bố kết hợp đúng, cần integration/end to end với những phần đó chạy thật.

Với mất phản hồi sau commit:

~~~text
Given:
    Một run thử và thao tác ghi có định danh ổn định.
    Đích đã nhận đúng phiên bản nhưng phản hồi bị mất
    ở vị trí lỗi được kiểm soát.

When:
    Workflow retry hoặc phục hồi theo cơ chế sản phẩm.

Then:
    Đích vẫn có đúng aggregate, không tăng count hoặc amount.
    Phiên bản và khóa đúng, không có bản sao ngoài mong đợi.
    Trạng thái workflow và metadata được hoàn thiện từ bằng chứng thật.
~~~

Cần writer, trạng thái đích và cơ chế commit/đối soát thật tại ranh giới được kiểm tra. Mock trả success không chứng minh được điều này. Nếu mất phản hồi xảy ra ở một hệ ngoài phạm vi test, ghi rõ giới hạn thay vì suy ra toàn bộ hành trình đã được thử.

## 11. Tài liệu tham khảo

- [The Practical Test Pyramid — Ham Vocke](https://martinfowler.com/articles/practical-test-pyramid.html): tổ chức bộ kiểm thử theo phạm vi và chi phí.
- [dbt — Unit tests](https://docs.getdbt.com/docs/build/unit-tests): kiểm tra logic SQL model với đầu vào tĩnh.
- [dbt — Data tests](https://docs.getdbt.com/docs/build/data-tests): khẳng định trên dữ liệu của tài nguyên.
- [PySpark 4.0.0 — assertDataFrameEqual](https://spark.apache.org/docs/4.0.0/api/python/reference/api/pyspark.testing.assertDataFrameEqual.html): so sánh DataFrame và các lựa chọn liên quan.
- [Airflow — Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html): kiểm tra DAG, tác vụ và kết quả.
- [PostgreSQL 16 — Combining Queries](https://www.postgresql.org/docs/16/queries-union.html): phép so tập và đa tập bằng EXCEPT/EXCEPT ALL.
