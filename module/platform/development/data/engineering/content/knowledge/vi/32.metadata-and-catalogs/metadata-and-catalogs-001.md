# Phân biệt metadata kỹ thuật, nghiệp vụ và vận hành

Khi nhìn thấy một bảng tên daily_paid_order_value, người dùng thường cần trả lời ba câu hỏi: bảng được tổ chức thế nào, các con số có nghĩa gì và phiên bản đang đọc có đủ điều kiện sử dụng không.

Ba câu hỏi đó tương ứng với metadata kỹ thuật, nghiệp vụ và vận hành. Chỉ có schema sẽ chưa giải thích được “paid” nghĩa là gì. Chỉ có mô tả nghiệp vụ sẽ chưa cho biết cột tiền đang lưu bằng cent hay dollar. Chỉ thấy tác vụ thành công sẽ chưa chứng minh dữ liệu đã đầy đủ và được công bố.

Bài học giới thiệu cách phân biệt, liên kết và cập nhật ba nhóm metadata trong kho dữ liệu, lakehouse và pipeline DataOps. Các tình huống, số liệu và định danh dưới đây đều là ví dụ giáo dục tự tạo. SQL minh họa dùng PostgreSQL 16 và chưa được thực thi.

Sau bài học, bạn có thể:

- Xác định một thông tin đang mô tả cấu trúc, ý nghĩa hay trạng thái thực thi.
- Phân biệt định nghĩa được cam kết với kết quả quan sát.
- Đọc một hồ sơ catalog đủ để chọn và sử dụng dữ liệu.
- Nhận ra metadata thiếu phạm vi, phiên bản hoặc thời điểm.
- Gắn nguồn thu thập và người chịu trách nhiệm phù hợp với từng thông tin.

## 1. Metadata là thông tin mô tả một đối tượng dữ liệu

Metadata có thể mô tả bảng, cột, tệp, sự kiện, model, job, metric hoặc sản phẩm dữ liệu. Nó giúp xác định đối tượng, diễn giải nội dung và đánh giá cách sử dụng.

Ví dụ:

~~~text
Dữ liệu:
    order_day=2024-01-10, currency=USD,
    paid_order_count=2, paid_amount_minor=5500

Metadata:
    Một dòng tương ứng một ngày UTC và một đồng tiền.
    paid_amount_minor là giá trị đơn đã thanh toán, tính bằng cent.
    Phiên bản này do run R17 tạo và được công bố lúc 06:00 UTC.
~~~

Một giá trị trở thành metadata hay dữ liệu phụ thuộc ngữ cảnh. row_count là metadata quan sát về một bảng; trong bảng lịch sử giám sát, row_count lại là một cột dữ liệu để phân tích xu hướng. Điều quan trọng là nó đang mô tả đối tượng nào và có grain gì.

### 1.1. Ba góc nhìn chính

| Nhóm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Metadata kỹ thuật | Dữ liệu có cấu trúc và được triển khai ra sao? | Tên cột, kiểu, schema, vị trí, khóa, partition, biểu thức SQL |
| Metadata nghiệp vụ | Dữ liệu có nghĩa gì và được dùng thế nào? | Định nghĩa chỉ tiêu, grain nghiệp vụ, đơn vị, phạm vi, owner, giới hạn dùng |
| Metadata vận hành | Điều gì đã xảy ra khi dữ liệu được tạo, kiểm tra và phục vụ? | Run, thời gian xử lý, lượng ghi, cutoff nguồn, kết quả chất lượng, phiên bản công bố |

Đây là cách tổ chức phục vụ hiểu và quản lý dữ liệu, không phải ba kho thông tin bắt buộc tách biệt. Một đối tượng catalog thường cần cả ba.

Không nên phân loại chỉ theo nơi thông tin nằm. Một comment trong cơ sở dữ liệu có thể chứa định nghĩa nghiệp vụ. Một file YAML trong repository có thể đồng thời khai báo kiểu cột, ý nghĩa chỉ tiêu và lịch cập nhật mong đợi.

### 1.2. Định nghĩa, quan sát và kết luận cần được tách

Xét một cột khóa:

~~~text
Định nghĩa kỹ thuật:
    order_id được khai báo là khóa duy nhất.

Cam kết nghiệp vụ:
    Mỗi đơn chỉ được biểu diễn một lần trong bảng hiện tại.

Quan sát vận hành:
    Lần kiểm tra R18 phát hiện hai nhóm order_id trùng.

Quyết định sử dụng:
    Phiên bản ứng viên V18 bị giữ, chưa công bố.
~~~

Không thay kết quả quan sát bằng câu “cột có tag primary_key”. Ràng buộc có thể được thực thi trong một hệ nhưng chỉ là khai báo hoặc giả định trong hệ khác.

Tương tự, metadata “cập nhật hằng ngày trước 06:00” là một cam kết. “Công bố lúc 06:10” là sự kiện quan sát. “Trễ mười phút” là kết luận suy ra khi hai thông tin cùng phạm vi và cùng quy ước thời gian.

## 2. Metadata kỹ thuật: mô tả cấu trúc và cách triển khai

### 2.1. Những thông tin thường gặp

| Cấp đối tượng | Ví dụ metadata kỹ thuật |
|---|---|
| Nguồn/hệ thống | Engine, endpoint định danh, database, environment |
| Dataset | Tên đầy đủ, loại table/view/file/topic, format, vị trí |
| Cột/trường | Tên, kiểu, độ dài, precision/scale, nullable, cấu trúc lồng |
| Khóa và quan hệ | Primary/unique key, foreign key, quan hệ join đã khai báo |
| Tổ chức lưu | Partition, clustering, index, cách định danh phiên bản |
| Biến đổi | Model, mã nguồn, biểu thức cột, tham số và phụ thuộc |
| Hợp đồng giao tiếp | Writer schema, schema version, định dạng serialization |

Kỹ sư dùng nhóm này để viết truy vấn, kiểm tra tương thích, tối ưu xử lý và đánh giá tác động khi thay đổi cấu trúc.

Tuy nhiên, kiểu bigint không cho biết một con số là cent, giây, số lượng hay mã định danh. Tên amount có vẻ dễ hiểu nhưng không nói gồm thuế, giảm giá hoặc hoàn tiền hay chưa. Những phần đó cần metadata nghiệp vụ.

### 2.2. Schema không chỉ là danh sách tên cột

Với một cột tiền, cần xem:

~~~text
column: paid_amount_minor
type: bigint
nullable: false
grain of containing table: one row per (order_day, currency)
~~~

Với decimal, precision và scale có thể ảnh hưởng khả năng lưu và phép tính. Với thời gian, timestamp có timezone, timestamp không timezone và chuỗi văn bản không có cùng ngữ nghĩa. Với JSON hoặc cấu trúc lồng nhau, chỉ biết kiểu ngoài cùng là JSON chưa mô tả hợp đồng trường con.

Cần phân biệt ba lớp:

1. Schema được thiết kế trong code hoặc hợp đồng.
2. Schema thực tế được quan sát trong hệ lưu trữ.
3. Schema mà một consumer cụ thể được phép nhìn thấy.

Chúng có thể khác nhau trong quá trình triển khai, do lỗi đồng bộ hoặc do quyền truy cập. Catalog nên ghi nguồn và thời điểm quan sát thay vì trộn chúng thành một sự thật không có phiên bản.

### 2.3. Ví dụ lấy metadata cấu trúc

PostgreSQL 16 cung cấp information_schema.columns để xem thông tin cột. View này chỉ hiển thị các cột người truy vấn có quyền truy cập; không thấy một cột chưa chứng minh cột đó không tồn tại. [PostgreSQL 16 — columns](https://www.postgresql.org/docs/16/infoschema-columns.html).

~~~sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    udt_name,
    is_nullable,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    datetime_precision
FROM information_schema.columns
WHERE table_schema = 'mart'
  AND table_name = 'daily_paid_order_value'
ORDER BY ordinal_position;
~~~

Đây là truy vấn đọc metadata, không đọc các giá trị đơn hàng. Kết quả có thể giúp xác nhận kiểu và nullable, nhưng không tự cung cấp đầy đủ định nghĩa paid hoặc chất lượng phiên bản hiện tại.

Information schema có phạm vi chuẩn hóa; các tính năng riêng của hệ có thể cần system catalog hoặc API riêng. Một collector cần biết nó đang quan sát được phần nào, không gán trạng thái “không có” cho mọi thuộc tính API không trả về. [PostgreSQL 16 — Information Schema](https://www.postgresql.org/docs/16/information-schema.html).

### 2.4. Vị trí vật lý khác danh tính tài sản

Một bảng có thể đổi tên, chuyển database hoặc được tạo lại. Nếu catalog chỉ dùng display_name = orders làm định danh, nó dễ gộp nhầm bảng dev với prod hoặc mất lịch sử khi đổi tên.

Một định danh nên có phạm vi đủ rõ:

~~~text
asset_id: commerce.daily_paid_order_value
environment: prod
physical_location: warehouse.analytics.mart.daily_paid_order_value
asset_version: V17
~~~

Đây là định dạng minh họa, không phải chuẩn của một công cụ. asset_id có thể do hệ quản lý ổn định; tên vật lý là một thuộc tính có lịch sử.

Không loại environment khỏi các quan hệ. Cùng tên bảng ở dev và prod không đồng nghĩa cùng dữ liệu, quyền hoặc trạng thái chất lượng.

### 2.5. Metadata truy cập có hai phần khác nhau

Quyền được cấp trong engine, owner của object và policy đang thực thi là các thông tin kỹ thuật quan trọng. Nhưng “đội nào chịu trách nhiệm giải thích số liệu” hoặc “được phép dùng cho mục đích nào” là thông tin quản trị/nghiệp vụ.

Một service account tạo bảng không tự trở thành data owner. Một tag nhạy cảm trong catalog không tự thực thi masking hoặc chặn đọc ở engine. Cần biết quan hệ giữa khai báo policy và cơ chế thực thi, rồi quan sát việc áp dụng trong môi trường thật.

## 3. Metadata nghiệp vụ: mô tả ý nghĩa và giới hạn sử dụng

### 3.1. Định nghĩa cần đủ để tái hiện phép tính

Một mô tả như “doanh số hằng ngày” thường thiếu:

- Đối tượng được đếm là đơn, dòng hàng hay thanh toán?
- Chọn đơn theo thời điểm đặt, thanh toán hay hoàn tất?
- Trạng thái nào được tính?
- Số tiền trước hay sau giảm giá, thuế và hoàn tiền?
- Dùng đơn vị tiền nào, có quy đổi hay không?
- Ngày theo múi giờ nào?
- Kết quả có thể được sửa khi dữ liệu đến muộn không?

Metadata nghiệp vụ hữu ích trả lời các câu này theo mục đích sử dụng. Nó không cần chép toàn bộ code, nhưng phải đủ rõ để hai người không tự tính ra hai chỉ tiêu khác nhau từ cùng tên.

### 3.2. Ví dụ định nghĩa cho bảng trong bài

~~~text
Tên hiển thị:
    Giá trị đơn hàng đã thanh toán theo ngày

Mục đích:
    Theo dõi giá trị đơn được xác nhận thanh toán trong vận hành.

Grain:
    Một dòng cho mỗi (ngày thanh toán UTC, đồng tiền gốc).

Phạm vi:
    Đơn thuộc hệ commerce đã có trạng thái paid theo nguồn có thẩm quyền.
    Không bao gồm cancelled.
    Hoàn tiền được theo dõi ở sản phẩm dữ liệu riêng.

paid_order_count:
    Số order_id phân biệt thuộc phạm vi.

paid_amount_minor:
    Tổng giá trị đơn sau giảm giá, trước thuế và phí giao hàng,
    theo đơn vị nhỏ nhất của đồng tiền trong phạm vi hỗ trợ.

Currency:
    USD và EUR trong phiên bản hợp đồng này; không quy đổi hoặc cộng chéo.

Giới hạn:
    Không dùng trực tiếp như chỉ tiêu doanh thu kế toán.
~~~

Các lựa chọn trên là hợp đồng của ví dụ, không phải định nghĩa chung của mọi doanh nghiệp. Một sản phẩm khác có thể dùng nghĩa khác, nhưng cần tên và mô tả giúp phân biệt.

Từ schema chỉ thấy một cột paid_amount_minor. Định nghĩa trên mới cho biết người dùng có được cộng USD với EUR hay dùng nó thay doanh thu hay không.

### 3.3. Grain và đơn vị là phần cần ưu tiên

Grain là đơn vị mà một dòng đại diện. Nếu không biết grain, người dùng có thể join một dòng tổng hợp ngày vào nhiều dòng đơn rồi nhân giá trị lên.

Đơn vị cần ghi riêng cho các trường liên quan:

~~~text
paid_order_count: số đơn
paid_amount_minor: cent cho USD/EUR trong hợp đồng này
order_day: ngày UTC suy từ thời điểm thanh toán
~~~

Một trường tên amount_minor không chứng minh mọi đồng tiền đều có hai chữ số thập phân. Ví dụ chỉ hỗ trợ USD/EUR; khi mở rộng đồng tiền, cần cập nhật metadata đơn vị và logic liên quan.

Không dùng kiểu dữ liệu thay cho đơn vị. bigint có thể lưu cent chính xác trong phạm vi kiểu, nhưng không ngăn người đọc hiểu nó thành USD.

### 3.4. Glossary và liên kết với triển khai

Business glossary quản lý thuật ngữ như “đơn đã thanh toán”, “giá trị đơn” hoặc “khách đang hoạt động”. Nó giúp thống nhất nghĩa và chủ thể chịu trách nhiệm.

Một thuật ngữ có thể được triển khai bởi nhiều bảng hoặc cột; một bảng có thể dùng nhiều thuật ngữ. Cần liên kết rõ:

~~~text
Thuật ngữ BIZ_PAID_ORDER
    -> điều kiện nghiệp vụ
    -> model/biểu thức kỹ thuật triển khai
    -> cột và sản phẩm dữ liệu dùng kết quả
    -> quy tắc kiểm tra tương ứng
~~~

Gắn tag “revenue” vào một cột không chứng minh công thức đúng hoặc đã được bên nghiệp vụ xác nhận. Cần có mô tả, phiên bản và thẩm quyền cho định nghĩa khi tác động quan trọng.

### 3.5. Vai trò trách nhiệm

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Data owner | Chịu trách nhiệm về mục đích, phạm vi và quyết định sử dụng |
| Data steward | Duy trì định nghĩa, thuật ngữ và chất lượng hồ sơ |
| Technical owner | Vận hành triển khai, xử lý lỗi kỹ thuật và thay đổi pipeline |
| Consumer owner | Xác nhận nhu cầu và tác động ở sản phẩm sử dụng |

Một nhóm có thể kiêm nhiệm nhiều vai trò. Điều cần rõ là ai giải thích ý nghĩa, ai xử lý sự cố và ai quyết định thay đổi hợp đồng. “Owner = svc_etl” chỉ là tài khoản kỹ thuật, không đủ để biết ai cần liên hệ.

## 4. Metadata vận hành: mô tả điều đã xảy ra

### 4.1. Gắn sự kiện quan sát với đúng đối tượng

Metadata vận hành thường thay đổi sau mỗi lần xử lý:

| Nhóm thông tin | Ví dụ |
|---|---|
| Thực thi | Job, run, attempt, thời điểm bắt đầu/kết thúc, kết quả |
| Đầu vào | Snapshot, danh sách tệp, partition, offset hoặc cutoff nguồn |
| Đầu ra | Phiên bản ứng viên, số dòng/byte ghi, phạm vi dữ liệu |
| Chất lượng | Quy tắc, phiên bản quy tắc, số đạt/lỗi/chưa đánh giá, bằng chứng |
| Công bố | Phiên bản được công bố, thời điểm, trạng thái giữ hoặc thu hồi |
| Tài nguyên | Thời gian xử lý, lượng quét, tài nguyên hoặc chi phí quan sát |
| Sự cố | Mã lỗi, tác vụ lỗi, owner xử lý, liên kết hồ sơ khắc phục |

Mỗi thông tin cần có phạm vi. “row_count = 1000” có thể là số dòng đọc, dòng biến đổi, dòng ghi, số bản ghi lỗi hoặc số dòng của cả bảng sau ghi. Không đặt chúng cùng tên rồi so như một chỉ số.

### 4.2. Job, run và attempt khác nhau

~~~text
Job:
    Định nghĩa công việc build_daily_paid_order_value.

Run:
    Một lần thực hiện công việc cho phạm vi ngày 2024-01-10.

Attempt:
    Một lần thử trong run, có thể phát sinh do retry.
~~~

Một retry có thể giữ cùng logical run nhưng có attempt khác, hoặc được hệ quản lý biểu diễn thành run mới có quan hệ cha/con. Cần theo mô hình thực tế và giữ liên kết, không đếm mọi attempt thành một phiên bản dữ liệu nghiệp vụ độc lập.

Cần phân biệt code của job với code thật đã chạy trong run. Job hiện tại có thể ở commit mới, nhưng một phiên bản dữ liệu cũ được tạo bởi commit trước.

OpenLineage tổ chức quan sát quanh Job, Run và Dataset, đồng thời phân biệt thông tin thiết kế với sự kiện thực thi. Mô hình này giúp liên kết định nghĩa công việc với các lần chạy và dữ liệu đầu vào/đầu ra cụ thể. [OpenLineage — Object Model](https://openlineage.io/docs/spec/object-model/).

### 4.3. Trạng thái thành công của tác vụ chưa phải trạng thái sử dụng

Có thể có chuỗi trạng thái:

~~~text
Job thực thi COMPLETE
    -> ứng viên được tạo
    -> kiểm tra chất lượng FAIL
    -> công bố HELD
    -> người dùng vẫn đọc phiên bản trước
~~~

COMPLETE có thể chỉ có nghĩa engine đã tạo output theo logic job. Nó không thay thế kết quả kiểm tra hoặc quyết định công bố.

Tương tự:

- Test PASS của một bộ quy tắc không chứng minh mọi thuộc tính chưa được kiểm tra.
- Không tìm thấy kết quả test không tương đương 0 lỗi.
- ERROR khi chạy kiểm tra không tương đương dữ liệu đạt.
- Một version có ngoại lệ được chấp thuận vẫn cần giữ kết quả quy tắc và phạm vi ngoại lệ.

Catalog cần thể hiện trạng thái của đúng phiên bản đang phục vụ, không lấy trạng thái của run mới nhất gắn lên toàn bộ tài sản.

### 4.4. “Cập nhật lúc nào?” có nhiều nghĩa

| Timestamp | Điều nó mô tả |
|---|---|
| source_event_time_max | Thời điểm nghiệp vụ lớn nhất quan sát được |
| source_change_cutoff | Mốc thay đổi nguồn đã được xác nhận xử lý đầy đủ |
| ingested_at | Khi dữ liệu được nhận tại ranh giới tiếp nhận |
| run_completed_at | Khi một lần thực thi kết thúc |
| published_at | Khi phiên bản được đưa vào phục vụ |
| metadata_observed_at | Khi collector quan sát thông tin |
| catalog_indexed_at | Khi catalog đưa metadata vào chỉ mục |

Một collector quét bảng lúc 06:12 không chứng minh dữ liệu đã cập nhật tới 06:12. MAX(event_time) cũng không chứng minh không thiếu các bản ghi có event_time nhỏ hơn: có thể đã nhận một sự kiện mới nhưng còn mất một phân vùng cũ.

Thay trường last_updated chung chung bằng tên có nghĩa hoặc hiển thị rõ nhãn. Nếu hệ chỉ có một timestamp, người dùng cần biết nó đang nói về sự kiện nào.

### 4.5. Metadata chất lượng cần tử số và mẫu số

Một kết quả “độ đầy đủ 95%” cần thêm:

~~~text
Đối tượng: tập partition kỳ vọng của ngày D.
Tử số: 23 partition có mặt và đã chốt.
Mẫu số: 24 partition theo manifest nguồn.
Kết quả: 23/24, khoảng 95,83%.
Thời điểm đánh giá: ...
Phiên bản dữ liệu và manifest: ...
~~~

Nếu chỉ giữ tỷ lệ, người đọc không biết đó là đầy đủ trường, đủ bản ghi hay đủ tệp. Không cộng kết quả của nhiều quy tắc để suy ra số dòng lỗi nếu chúng có thể chồng lấn.

Các kết quả profile như tỷ lệ NULL, min, max hoặc phân vị là quan sát theo tập dữ liệu. Chúng có thể được dùng để mô tả kỹ thuật, nhưng cần giữ nguồn và thời điểm như một phép đo vận hành. Một con số quan sát không nên tự biến thành giới hạn nghiệp vụ.

## 5. Tình huống: run mới thành công nhưng dữ liệu chưa dùng được

### 5.1. Những điều đã được cam kết

Sản phẩm daily_paid_order_value cần công bố kết quả ngày D trước **06:00 UTC ngày D+1**.

Đối với ngày D = 2024-01-10:

- Phạm vi nghiệp vụ là các đơn thanh toán trong [2024-01-10 00:00, 2024-01-11 00:00) UTC.
- Phải nhận đủ 24 partition giờ theo manifest của nguồn.
- Phải xử lý đủ thay đổi nguồn được xác nhận tới 2024-01-11 04:00 UTC, để bao gồm các cập nhật muộn trong phạm vi hợp đồng.
- Các kiểm tra bắt buộc phải đạt trước công bố.
- Nếu ứng viên chưa đủ điều kiện, giữ phiên bản đã công bố trước và thể hiện trạng thái thiếu ngày mới.

Những yêu cầu về hạn, phạm vi và ngưỡng là metadata cam kết; kết quả mỗi run là metadata quan sát.

### 5.2. Quan sát tại 2024-01-11 06:15 UTC

| Đối tượng | Quan sát |
|---|---|
| Schema triển khai | Không đổi so với schema kỹ thuật T5 |
| Định nghĩa nghiệp vụ | Hợp đồng B3 vẫn có hiệu lực |
| Run R18 | Bắt đầu 05:50, kết thúc 06:08, execution_state = COMPLETE |
| Ứng viên V18 | Được R18 tạo cho ngày 2024-01-10 |
| Độ phủ partition V18 | Có 23/24 partition đã chốt; thiếu giờ 07:00–08:00 UTC |
| Cutoff thay đổi nguồn V18 | Chỉ xác nhận đủ tới 03:00 UTC, chưa tới 04:00 yêu cầu |
| Kiểm tra NULL/khóa V18 | Đã chạy và đạt trong phạm vi các dòng nhận được |
| Công bố V18 | HELD vì thiếu đầu vào bắt buộc |
| Phiên bản đang phục vụ | V17, bao phủ tới ngày 2024-01-09 |
| Công bố V17 | 2024-01-10 06:00 UTC |
| Collector metadata | Quan sát trạng thái hệ thống lúc 06:12 ngày 11 |

Kết luận hợp lý:

1. Cấu trúc bảng không có vấn đề được nêu trong tình huống.
2. Ngày 10 chưa đủ điều kiện công bố theo hợp đồng B3.
3. Hạn 06:00 đã qua 15 phút tại mốc quan sát, nhưng chưa có phiên bản ngày 10 được công bố.
4. Người dùng đang đọc V17, nên không được hiểu kết quả đó bao gồm ngày 10.
5. Lần quét metadata lúc 06:12 không làm dữ liệu V17 trở nên mới hơn.

Không thể kết luận lô đầy đủ chỉ vì NULL và uniqueness đạt. Các quy tắc đó chỉ đánh giá phần đã nhận. Cũng không nên gắn execution_state = COMPLETE của R18 lên V17 như bằng chứng V17 mới được cập nhật.

### 5.3. Cần đọc cả ba nhóm metadata để ra quyết định

| Câu hỏi | Thông tin cần dùng |
|---|---|
| Có thể query các cột tiền và ngày thế nào? | Metadata kỹ thuật |
| Giá trị này có phải doanh thu kế toán không? | Metadata nghiệp vụ: không được suy như vậy |
| Có số liệu ngày 10 để báo cáo chưa? | Phiên bản đang phục vụ, phạm vi và kết quả vận hành |
| Vì sao chưa có ngày 10? | Partition thiếu, cutoff nguồn và trạng thái công bố |
| Ai giải thích định nghĩa? | Data owner/steward |
| Ai xử lý nguồn thiếu hoặc job? | Technical owner và đầu mối nguồn |
| Có thể dùng tạm V18 không? | Cần quyết định theo chính sách; COMPLETE không tự cấp quyền |

Tình huống không cho phép tự công bố V18 vì “hầu hết partition đã có”. Thay đổi đó sẽ là một quyết định sử dụng khác với hợp đồng hiện tại.

## 6. Catalog nối các thông tin đó như thế nào?

### 6.1. Data catalog, system catalog và glossary

| Thành phần | Vai trò điển hình |
|---|---|
| System catalog của engine | Mô tả object, kiểu, quyền và cấu trúc trong một hệ |
| Data catalog | Lập chỉ mục, tìm kiếm và nối metadata của tài sản trên nhiều hệ/phạm vi |
| Business glossary | Quản lý thuật ngữ, định nghĩa và quan hệ ý nghĩa |
| Công cụ quan sát vận hành | Thu thập sự kiện, trạng thái, chất lượng và hiệu năng |
| Hệ quản lý quyền | Quyết định hoặc thực thi quyền truy cập theo mô hình của nền tảng |

Một sản phẩm có thể gộp nhiều vai trò, nhưng chúng không tương đương về mặt khái niệm. Có hồ sơ trong catalog không mặc nhiên có quyền đọc dữ liệu; có quyền đọc bảng cũng không có nghĩa hiểu đúng chỉ tiêu.

Catalog nên giúp người dùng tìm câu trả lời và bằng chứng, không chỉ là danh sách tên bảng.

### 6.2. Hồ sơ minh họa cho tài sản

Cấu trúc sau là ví dụ giáo dục tự thiết kế, không phải cấu hình dùng trực tiếp cho một catalog cụ thể:

~~~yaml
asset:
  id: commerce.daily_paid_order_value
  environment: prod
  physical_name: analytics.mart.daily_paid_order_value

technical:
  schema_version: T5
  object_type: table
  key:
    - order_day
    - currency
  columns:
    order_day: date
    currency: text
    paid_order_count: bigint
    paid_amount_minor: bigint

business:
  contract_version: B3
  grain: một ngày thanh toán UTC và một đồng tiền gốc
  purpose: theo dõi vận hành giá trị đơn đã thanh toán
  amount_unit: cent cho USD và EUR
  exclusions:
    - đơn cancelled
    - hoàn tiền theo sản phẩm riêng
  limitation: không dùng trực tiếp làm doanh thu kế toán
  owner_team: commerce_data_owner
  technical_owner_team: commerce_pipeline

operational:
  observed_at: "2024-01-11T06:15:00Z"
  active_version:
    id: V17
    published_at: "2024-01-10T06:00:00Z"
    latest_complete_order_day: "2024-01-09"
  latest_candidate:
    id: V18
    target_order_day: "2024-01-10"
    produced_by_run: R18
    execution_state: COMPLETE
    publication_state: HELD
    finalized_partitions: 23
    expected_partitions: 24
    confirmed_source_cutoff: "2024-01-11T03:00:00Z"
    required_source_cutoff: "2024-01-11T04:00:00Z"
~~~

Cấu trúc giữ riêng active_version và latest_candidate để không làm trạng thái một phía che phía kia. Hệ thật còn cần bằng chứng, nguồn metadata và định danh thích hợp cho mỗi quan sát.

Không nhất thiết đưa mọi trường vào một tài liệu duy nhất. Một hồ sơ catalog có thể liên kết tới glossary, schema registry và lịch sử run; điều cần bảo đảm là liên kết đúng và đủ rõ cho quyết định sử dụng.

### 6.3. Lineage nối ý nghĩa thiết kế với bằng chứng thực thi

Lineage có thể trả lời:

- Cột đầu ra được tính từ những cột nào?
- Job nào tạo dataset?
- Run nào đã đọc snapshot hoặc partition cụ thể?
- Sản phẩm nào phụ thuộc phiên bản hoặc tài sản đang thay đổi?

Quan hệ khai báo trong code là metadata thiết kế. Quan hệ được ghi khi một run đọc/ghi dữ liệu là bằng chứng vận hành. Hai loại bổ sung cho nhau.

Một cạnh lineage ở cấp bảng không tự chứng minh quan hệ cấp cột hoặc mọi nhánh đã được chạy. Một cạnh runtime cho biết có quan sát đọc/ghi cũng chưa chứng minh công thức nghiệp vụ đúng. Khi thu thập thiếu, “không có cạnh” có thể nghĩa chưa quan sát được, không phải không có phụ thuộc.

Ghi rõ cạnh được khai báo, phân tích từ code hay quan sát khi chạy; gắn phạm vi phiên bản và thời gian khi có. Không dùng một đồ thị tĩnh không cập nhật để kết luận mọi ảnh hưởng của một thay đổi production.

## 7. Thu thập từ đâu và ai duy trì?

### 7.1. Nguồn phù hợp với từng loại thông tin

| Thông tin | Nguồn có thể cung cấp | Phần cần bổ sung |
|---|---|---|
| Schema thực tế | Engine, schema registry, file metadata | Thời điểm, quyền quan sát và phạm vi |
| Cấu hình model và phụ thuộc | Repository, compiler, artifact triển khai | Phiên bản code đã áp dụng |
| Định nghĩa chỉ tiêu | Glossary, hợp đồng dữ liệu, người có trách nhiệm | Phê duyệt, thời điểm hiệu lực, liên kết triển khai |
| Run và tài nguyên | Engine, bộ điều phối, query history | Định danh thống nhất và liên kết dataset |
| Chất lượng | Công cụ kiểm tra hoặc kết quả pipeline | Rule version, mẫu số, phạm vi và bằng chứng |
| Trạng thái công bố | Giao thức hoặc registry công bố | Phiên bản đang active và lịch sử |
| Owner và mục đích dùng | Quy trình quản trị và nhóm sở hữu | Người/nhóm còn hiệu lực và cách liên hệ |

Tự động hóa phù hợp với thông tin hệ thống có thể quan sát. Nó không tự suy ra đầy đủ ý nghĩa nghiệp vụ từ tên cột. Một mô tả được sinh từ SQL có thể hỗ trợ biên soạn nhưng vẫn cần xác nhận cho những khái niệm ảnh hưởng quyết định.

Ngược lại, không nên nhập tay thời gian run hoặc số dòng nếu hệ đã phát bằng chứng có thể thu thập. Nhập tay thường nhanh lỗi thời và khó truy nguyên.

### 7.2. Ví dụ artifact của dbt

Các artifact có phạm vi khác nhau:

| Artifact | Thông tin điển hình | Không nên suy ra |
|---|---|---|
| manifest.json | Tài nguyên, cấu hình, mô tả và phụ thuộc của project | Mọi tài nguyên đã được build thành công |
| catalog.json | Thông tin object/cột từ warehouse theo lần thu thập | Định nghĩa nghiệp vụ đầy đủ hoặc trạng thái mọi run |
| run_results.json | Kết quả, thời gian và node của invocation liên quan | Toàn project đã chạy; bảng chắc chắn được công bố |

manifest chứa biểu diễn tài nguyên project; việc một node xuất hiện không chứng minh node đã được thực thi. Khi đọc artifact cần dùng đúng schema version, không coi phiên bản manifest bằng phiên bản dbt. [dbt — Manifest JSON](https://docs.getdbt.com/reference/artifacts/manifest-json).

run_results gắn kết quả với unique_id của node và chỉ chứa các node được thực hiện trong invocation tương ứng. Cần đọc lệnh đã tạo artifact: kết quả compile thành công không tương đương build bảng dữ liệu thành công. [dbt — Run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json).

catalog.json cung cấp metadata từ warehouse cho object của project, gồm thông tin bảng/cột và thống kê tùy hệ. Cách tạo và schema artifact phụ thuộc phiên bản, nên bộ thu thập cần đọc tài liệu và metadata của đúng phiên bản sử dụng. [dbt — Catalog JSON](https://docs.getdbt.com/reference/artifacts/catalog-json).

Một cách nối đáng tin cần kiểm tra project, environment, code version, invocation và artifact version khi tương ứng. Không lấy manifest mới nhất của dev ghép với run_results cũ ở prod chỉ vì tên model giống nhau.

Nếu có nhiều lệnh liên tiếp tạo artifact, lưu theo invocation thay vì để file mới ghi đè toàn bộ bằng chứng lịch sử. Một file tên latest.json không đủ để giải thích dữ liệu một tháng trước được tạo như thế nào.

### 7.3. Thu thập trong pipeline Spark hoặc hệ tương tự

Có thể thu:

- Schema input/output được engine biết.
- Định danh job/run và phiên bản code.
- Dataset, partition hoặc snapshot đã đọc/ghi.
- Số dòng/byte khi được đo theo ngữ nghĩa xác định.
- Kết quả kiểm tra và phiên bản output.
- Mã lỗi hoặc thông tin thực thi cần chẩn đoán.

Giữ rõ số liệu nào là ước lượng, số liệu nào đo chính xác và phép đo có làm phát sinh đọc thêm dữ liệu hay không. Không suy “rows affected” của một câu lệnh bằng số dòng hiện có của toàn bộ bảng.

Một file output đã được tạo chưa chứng minh đã công bố. Sự kiện công bố cần được lấy từ đúng bước hoặc registry điều khiển việc phục vụ.

### 7.4. Metadata có nguồn gốc của chính nó

Mỗi thuộc tính quan trọng nên có khả năng trả lời:

~~~text
Nó mô tả đối tượng và phiên bản nào?
Giá trị do ai hoặc hệ nào cung cấp?
Được khai báo hay được quan sát?
Quan sát lúc nào, có hiệu lực từ khi nào?
Có lỗi hoặc giới hạn trong quá trình thu thập không?
~~~

Ví dụ:

~~~text
attribute: columns.paid_amount_minor.type
value: bigint
asset_id: commerce.daily_paid_order_value
environment: prod
source: warehouse_schema_collector
observed_at: 2024-01-11T06:12:00Z
collection_state: COMPLETE_FOR_VISIBLE_COLUMNS
~~~

Tên trạng thái trên là minh họa. Nó nhắc rằng collector có thể chỉ nhìn được phạm vi theo quyền của mình.

Không cần biến mọi thuộc tính đơn giản thành một quy trình nặng nề. Nhưng các thông tin dùng để quyết định tương thích, công bố hoặc xử lý sự cố cần có bằng chứng đủ để kiểm tra.

## 8. Những trường hợp giao nhau giữa ba nhóm

### 8.1. Phân loại theo vai trò của thông tin

| Thông tin | Góc nhìn chính | Góc nhìn bổ sung |
|---|---|---|
| “Mỗi dòng là một đơn” | Nghiệp vụ: grain | Kỹ thuật: khóa triển khai |
| PRIMARY KEY(order_id) | Kỹ thuật | Cần đối chiếu ý nghĩa grain |
| “Không chấp nhận khóa trùng” | Hợp đồng/chính sách chất lượng | Kỹ thuật có thể thực thi bằng constraint |
| “Run R18 có 2 nhóm khóa trùng” | Vận hành | Bằng chứng kiểm tra định nghĩa và triển khai |
| “Cập nhật trước 06:00 UTC” | Cam kết nghiệp vụ/dịch vụ | Kỹ thuật có lịch chạy để đáp ứng |
| “Cron chạy lúc 05:00 UTC” | Cấu hình kỹ thuật | Không tự bảo đảm cam kết công bố |
| “Công bố lúc 06:10 UTC” | Vận hành | Dùng để đánh giá đúng hạn theo hợp đồng |
| “Email khách là dữ liệu nhạy cảm” | Phân loại quản trị/nghiệp vụ | Kỹ thuật triển khai quyền/masking |
| “Masking policy P2 được gắn vào cột” | Kỹ thuật | Cần kiểm tra thực thi trong môi trường |
| “Tỷ lệ NULL là 1% tại V18” | Quan sát vận hành/profile | Có thể hiển thị trong hồ sơ kỹ thuật |
| “NULL được phép tối đa 0%” | Quy tắc/cam kết | Cần mã kiểm tra và kết quả quan sát |

Một thông tin có thể phục vụ nhiều góc nhìn. Mục đích phân loại là biết cần nguồn, trách nhiệm và cách cập nhật nào, không cố tìm đúng một nhãn cho mọi trường hợp.

### 8.2. Lịch chạy khác cam kết dữ liệu

Lịch 05:00 nói hệ sẽ cố bắt đầu một công việc theo cấu hình. Cam kết 06:00 nói người dùng cần kết quả đủ điều kiện tại mốc đó.

Giữa hai mốc còn có:

~~~text
Đầu vào sẵn sàng
    -> xử lý
    -> kiểm tra
    -> công bố
    -> người dùng đọc được
~~~

Nếu chỉ theo dõi task start đúng giờ, vẫn có thể vi phạm hạn công bố. Nếu dữ liệu được công bố lúc 05:50 nhưng chưa đủ nguồn, chỉ kiểm tra published_at cũng chưa đủ.

Cần kết hợp yêu cầu, phạm vi nguồn và bằng chứng thực thi.

### 8.3. Thống kê quan sát khác ràng buộc hợp lệ

Quan sát 30 ngày có amount tối đa 1000 không có nghĩa amount > 1000 là sai nghiệp vụ. Đó có thể là một tín hiệu bất thường cần điều tra.

Muốn đặt ràng buộc, cần biết căn cứ nghiệp vụ hoặc hợp đồng. Muốn cảnh báo theo lịch sử, cần baseline, phạm vi và phiên bản phép đo. Hai cách có thể dùng đồng thời nhưng không nên ghi chung một thuộc tính max_amount.

### 8.4. Chứng nhận và độ tin cậy cần phạm vi

Một nhãn “được chứng nhận” hoặc “trusted” cần nói:

- Được chứng nhận cho mục đích nào?
- Dựa trên hợp đồng và bộ kiểm tra nào?
- Áp dụng cho tài sản nói chung hay phiên bản cụ thể?
- Ai xác nhận, khi nào và có cần xem xét lại không?
- Khi chất lượng hoặc định nghĩa thay đổi thì nhãn được xử lý thế nào?

Một asset có mô tả được xác nhận không có nghĩa mọi run tương lai đều đạt chất lượng. Một phiên bản dữ liệu đạt bộ kiểm tra ngày hôm qua cũng không chứng minh bản hiện tại đạt.

Catalog nên cho người dùng thấy căn cứ, không chỉ màu xanh không có thời gian hoặc phạm vi.

## 9. Quản lý thay đổi để metadata không lỗi thời

### 9.1. Cấu trúc không đổi nhưng ý nghĩa đổi

Giả sử paid_amount_minor vẫn có kiểu bigint, nhưng logic mới bắt đầu bao gồm thuế. Schema collector có thể không thấy thay đổi nào.

Metadata nghiệp vụ, contract version và biểu thức triển khai cần được cập nhật. Consumer đang dùng nó như giá trị trước thuế có thể bị ảnh hưởng dù truy vấn vẫn chạy được.

Một ca khác đổi cent thành đơn vị tiền chính nhưng vẫn lưu số nguyên. Kiểu và tên cột có thể giữ nguyên; người dùng lại hiểu sai hệ số 100. Đây là lý do kiểm tra schema không thay cho quản lý ý nghĩa.

### 9.2. Ý nghĩa không đổi nhưng cấu trúc đổi

Đổi tên cột, chuyển từ một bảng sang view hoặc tăng precision có thể giữ ý nghĩa chỉ tiêu nhưng ảnh hưởng consumer kỹ thuật.

Cần ghi nhận mapping, thời gian hiệu lực, phiên bản triển khai và đối tượng phụ thuộc. Không cập nhật tên hiển thị trong catalog rồi coi mọi truy vấn cũ đã được sửa.

Lineage hỗ trợ tìm nơi cần xem xét, nhưng thiếu quan hệ quan sát được không chứng minh không có consumer ngoài catalog.

### 9.3. Một vòng cập nhật phù hợp

~~~mermaid
flowchart LR
    A["Đề xuất thay đổi dữ liệu hoặc logic"] --> B["Đối chiếu hợp đồng và ảnh hưởng"]
    B --> C["Cập nhật định nghĩa và triển khai có phiên bản"]
    C --> D["Triển khai và thu schema/run thực tế"]
    D --> E["Kiểm tra lệch khai báo với quan sát"]
    E --> F["Công bố metadata gắn đúng phiên bản dữ liệu"]
    F --> G["Theo dõi và sửa thông tin lỗi thời"]
~~~

Khi thay đổi mục đích dùng hoặc định nghĩa, người có trách nhiệm nghiệp vụ cần tham gia. Khi chỉ thay hạ tầng không đổi ý nghĩa, vẫn cần cập nhật vị trí, phiên bản hoặc nguồn quan sát tương ứng.

Không phải mọi mô tả cần sửa sau mỗi run. Metadata nghiệp vụ thường đổi theo quyết định; metadata vận hành thay theo lần chạy; schema thực tế đổi khi triển khai. Lịch cập nhật phải phù hợp từng thuộc tính.

### 9.4. Xử lý xung đột nguồn metadata

Ví dụ repository khai báo paid_amount_minor là bigint, còn collector thấy numeric. Catalog không nên âm thầm chọn một giá trị mà không có quy tắc.

Có thể giữ:

~~~text
declared_type: bigint
declared_by: model_contract_T5
observed_type: numeric
observed_at: ...
reconciliation_state: MISMATCH
~~~

Sau đó điều tra môi trường, phiên bản triển khai, quyền và cách engine biểu diễn kiểu. Không vội sửa hợp đồng cho khớp nếu bảng được quan sát là nhầm environment.

Tương tự, khi catalog owner khác owner trong tài liệu nghiệp vụ, cần quy định thuộc tính nào do nguồn nào quản lý. Không cho một collector cấu trúc ghi đè data owner bằng tài khoản tạo bảng.

### 9.5. Lỗi thu thập không phải đối tượng bị xóa

Collector mất quyền hoặc kết nối có thể trả không có bảng. Nếu lập tức xóa hồ sơ catalog, nhóm có thể mất lineage và lịch sử đúng.

Phân biệt:

- Quét thành công và xác nhận đối tượng bị xóa trong phạm vi được phép.
- Quét thất bại.
- Quét thành công nhưng chỉ có phạm vi nhìn thấy giới hạn.
- Chưa thu thập đối tượng.
- Đối tượng không còn được quản lý bởi nguồn hiện tại.

Giữ trạng thái UNKNOWN hoặc STALE khi phù hợp. Thời điểm metadata được quan sát cũng cần hiển thị để người đọc biết giới hạn.

## 10. Bộ metadata tối thiểu để bắt đầu

Không cần thu thập mọi thông tin có thể có ngay từ đầu. Với một sản phẩm dữ liệu quan trọng, một hồ sơ hữu ích thường trả lời được:

| Câu hỏi | Metadata tối thiểu tương ứng |
|---|---|
| Tôi đang nhìn tài sản nào? | ID, environment, vị trí và loại đối tượng |
| Một dòng có nghĩa gì? | Grain, khóa, định nghĩa và phạm vi |
| Cột có nghĩa và đơn vị gì? | Tên/kiểu cùng mô tả nghiệp vụ, NULL và đơn vị |
| Ai chịu trách nhiệm? | Data owner/steward và technical owner |
| Dữ liệu tới từ đâu? | Phụ thuộc, code/model và mức lineage có bằng chứng |
| Phiên bản nào đang được phục vụ? | Active version, phạm vi và thời điểm công bố |
| Phiên bản đó được kiểm tra thế nào? | Rule suite/version, kết quả, phạm vi và bằng chứng |
| Có đủ mới và đủ nguồn không? | Cam kết, cutoff/coverage thực tế và thời điểm đánh giá |
| Hồ sơ này còn cập nhật không? | Nguồn metadata, thời điểm quan sát và trạng thái thu thập |
| Tôi được dùng thế nào? | Mục đích, giới hạn và đường yêu cầu quyền phù hợp |

Chọn mức chi tiết theo tác động và nhu cầu. Tên bảng, một đoạn mô tả và owner có thể là bước đầu, nhưng chưa đủ cho sản phẩm có yêu cầu công bố và chất lượng chặt.

Metadata cũng có thể chứa thông tin cần bảo vệ: sample giá trị, SQL literal, đường dẫn, cấu hình hoặc thông báo lỗi. Tránh đưa credential vào catalog; quản lý quyền của metadata và bằng chứng theo nội dung thực tế. Một catalog cho phép tìm kiếm rộng không có nghĩa mọi payload mẫu hoặc log được phép hiển thị rộng.

## 11. Bài tập tự kiểm tra

Các câu dùng tình huống minh họa trong bài, trừ khi có dữ kiện riêng. Mỗi thay đổi giả định là độc lập; không cộng dồn giữa các câu.

### Câu 1 — Phân loại và xác định nguồn

Với mỗi thông tin, nêu góc nhìn chính, nguồn phù hợp và điều nó chưa chứng minh:

1. paid_amount_minor có kiểu bigint.
2. paid_amount_minor lưu giá trị đơn sau giảm giá, trước thuế.
3. Mỗi dòng ứng với một ngày UTC và một đồng tiền.
4. Job build_daily_paid_order_value chạy theo lịch 05:00 UTC.
5. Run R18 kết thúc lúc 06:08 UTC với execution_state = COMPLETE.
6. Phiên bản V18 có 23/24 partition theo manifest.
7. commerce_data_owner chịu trách nhiệm giải thích định nghĩa.
8. Collector đọc schema lúc 06:12 UTC.
9. Cột email được gắn tag nhạy cảm.
10. Engine báo policy masking P2 đang được gắn vào cột email.

Một thông tin có thể cần nhiều góc nhìn. Không cần ép nó vào một nhãn duy nhất nếu phần giải thích chỉ rõ vai trò.

### Câu 2 — Có thể dùng dữ liệu ngày 10 chưa?

Tại 2024-01-11 06:15 UTC, dùng dữ kiện mục 5:

1. Người dùng đang đọc phiên bản nào và phiên bản đó bao phủ tới ngày nào?
2. Vì sao R18 COMPLETE không đủ để công bố V18?
3. Độ phủ partition V18 là bao nhiêu?
4. Cutoff thay đổi nguồn còn thiếu bao lâu so với yêu cầu?
5. Tại mốc quan sát, hạn công bố ngày 10 đã qua bao lâu?
6. Thời điểm collector 06:12 có thể được hiển thị như thời điểm dữ liệu mới nhất không?
7. Các kiểm tra NULL/khóa PASS có chứng minh đủ 24 partition không?

### Câu 3 — Schema đúng nhưng ý nghĩa sai

Một phiên bản mới vẫn dùng cột paid_amount_minor kiểu bigint, nhưng đổi từ cent sang đơn vị tiền chính mà không đổi tên. Schema collector báo không thay đổi.

1. Nhóm metadata nào cần phản ánh thay đổi?
2. Vì sao chỉ kiểm tra tên và kiểu không đủ?
3. Cần gắn thông tin nào để người dùng biết phiên bản đang đọc dùng đơn vị gì?
4. Nếu chỉ sửa mô tả trong catalog sau khi triển khai, lịch sử phiên bản cũ có được giải thích đúng không?

### Câu 4 — Đọc artifact và trạng thái

Một nhóm lấy manifest.json mới nhất của môi trường dev, nối với run_results.json của một lệnh compile cũ ở prod. Họ thấy node model có status success và đánh dấu bảng production “đã cập nhật, đạt chất lượng”.

Hãy nêu:

- Những giả định sai trong cách ghép thông tin.
- Những định danh hoặc phiên bản cần đối chiếu.
- Bằng chứng còn thiếu để nói dữ liệu đã được build, kiểm tra và công bố.
- Cách phân biệt node có trong project với node đã thực thi.

### Câu 5 — Collector không thấy bảng

Lần quét hôm qua thấy bảng T. Hôm nay collector mất một số quyền và không còn thấy T trong kết quả metadata.

1. Có thể kết luận bảng bị xóa không?
2. Catalog nên giữ trạng thái gì hoặc bằng chứng gì?
3. Vì sao xóa ngay hồ sơ T có thể làm sai lineage và điều tra sự cố?
4. Nếu sau đó có bằng chứng xóa thật, cần xử lý lịch sử thế nào?

### Câu 6 — Viết hồ sơ tối thiểu

Bạn cần giới thiệu một bảng customer_daily_activity cho người phân tích. Bảng có một dòng cho mỗi khách và ngày, nhưng hiện chưa có mô tả về múi giờ, định nghĩa “hoạt động”, owner và ngày dữ liệu gần nhất đã công bố.

Hãy viết danh sách thông tin cần bổ sung theo ba nhóm metadata. Nêu rõ thông tin nào nên thu tự động, thông tin nào cần nhóm có trách nhiệm xác nhận, và cách nối kết quả quan sát với đúng phiên bản.

## 12. Gợi ý tự đối chiếu

### Câu 1

| Thông tin | Góc nhìn chính và nguồn | Điều chưa chứng minh |
|---|---|---|
| Kiểu bigint | Kỹ thuật; engine hoặc hợp đồng schema | Không cho biết đơn vị hay công thức |
| Sau giảm giá, trước thuế | Nghiệp vụ; định nghĩa có owner xác nhận | Không chứng minh code đã triển khai đúng |
| Một ngày và đồng tiền | Nghiệp vụ về grain, liên kết khóa kỹ thuật | Không chứng minh dữ liệu thực không trùng |
| Lịch 05:00 | Cấu hình kỹ thuật của workflow | Không bảo đảm công bố trước hạn |
| R18 COMPLETE | Vận hành; sự kiện thực thi | Không bảo đảm kiểm tra và công bố đạt |
| 23/24 partition | Vận hành; phép đối soát với manifest | Không tự giải thích được phạm vi nếu thiếu manifest/version |
| Data owner | Trách nhiệm nghiệp vụ/quản trị | Không đồng nghĩa tài khoản tạo bảng |
| Quét schema 06:12 | Vận hành của collector | Không phải độ mới dữ liệu |
| Tag nhạy cảm | Phân loại quản trị/nghiệp vụ | Không tự thực thi hạn chế truy cập |
| Policy masking gắn trên cột | Cấu hình kỹ thuật quan sát | Cần kiểm chứng đúng phạm vi và quyền thực thi |

Để có một kết luận sử dụng, thường phải ghép nhiều hàng. Ví dụ đơn vị đến từ định nghĩa, kiểu đến từ engine và phiên bản thật được phục vụ đến từ cơ chế công bố.

### Câu 2

Người dùng đang đọc V17, bao phủ tới ngày 2024-01-09. V18 mới là ứng viên cho ngày 10 và đang HELD.

R18 COMPLETE chỉ nói lần thực thi hoàn tất. V18 còn thiếu một partition và chỉ xác nhận thay đổi nguồn tới 03:00 thay vì 04:00 UTC. Những điều kiện đầu vào bắt buộc chưa đạt.

~~~text
Độ phủ partition = 23/24 × 100 ≈ 95,83%.

Khoảng cutoff còn thiếu = 04:00 - 03:00 = 1 giờ.

Tại 06:15, hạn công bố 06:00 đã qua 15 phút.
~~~

Đó là ba đại lượng khác nhau. Khoảng cutoff một giờ không nên bị gọi là độ trễ chạy job một giờ; chậm công bố 15 phút cũng chưa mô tả toàn bộ phần dữ liệu thiếu.

Timestamp 06:12 của collector chỉ nói metadata đã được quan sát khi nào. Nó không biến V17 thành dữ liệu ngày 10.

NULL/khóa PASS chỉ áp dụng cho tập dòng đã được kiểm tra. Chúng không tạo bằng chứng về partition chưa nhận.

### Câu 3

Metadata nghiệp vụ cần ghi đơn vị mới và phiên bản hợp đồng có hiệu lực. Metadata kỹ thuật cần liên kết đúng biểu thức hoặc code triển khai; metadata vận hành cần cho biết phiên bản dữ liệu nào được tạo theo logic đó.

Tên và kiểu có thể giữ nguyên trong khi giá trị đổi hệ số. Schema collector không có đủ thông tin để tự suy ra thay đổi ngữ nghĩa.

Người đọc cần biết asset/data version, contract version, đơn vị và thời gian hiệu lực tương ứng. Một mô tả “hiện tại” bị ghi đè không đủ giải thích bảng lịch sử hoặc snapshot cũ. Giữ lịch sử định nghĩa hoặc liên kết phiên bản để không diễn giải dữ liệu cũ theo đơn vị mới.

Nếu việc đổi đơn vị không thuộc hợp đồng đã được xác nhận, không chỉ sửa metadata cho khớp rồi coi sự cố đã được giải quyết; cần đánh giá dữ liệu và consumer bị ảnh hưởng.

### Câu 4

Manifest dev và run_results prod có thể thuộc code, môi trường và project khác nhau. unique_id giống nhau chưa chứng minh hai artifact phù hợp.

Cần đối chiếu environment, project/package, code version, invocation, thời gian và schema artifact khi liên quan. Manifest mô tả tài nguyên project, không chứng minh tất cả đã được thực thi.

status success của compile không chứng minh bảng đã được build. Còn thiếu bằng chứng thao tác build/ghi đích, kết quả kiểm tra của đúng phiên bản, cutoff nguồn và quyết định công bố. Muốn nói “đang phục vụ” còn cần xác định active version.

Một node có trong manifest và một node có kết quả trong invocation là hai quan sát khác nhau. Cũng cần đọc command để hiểu kết quả của invocation đó là gì.

### Câu 5

Không đủ căn cứ kết luận bảng đã bị xóa. Việc không thấy có thể do quyền hoặc phạm vi collector.

Catalog nên giữ quan sát trước cùng thời điểm, ghi lỗi/giới hạn thu thập và trạng thái chưa xác nhận hoặc lỗi thời. Không biến một lần quét thiếu quyền thành bằng chứng lifecycle DROP.

Xóa ngay hồ sơ có thể làm mất mối liên hệ phụ thuộc và khiến người điều tra hiểu sai thời điểm bảng biến mất. Khi có bằng chứng xóa thật, cần ghi nhận sự kiện và thời gian phù hợp, giữ lịch sử cho các phiên bản và run trước đó theo chính sách, thay vì làm như tài sản chưa từng tồn tại.

### Câu 6

Một câu trả lời hữu ích cần gồm:

| Nhóm | Thông tin nên bổ sung |
|---|---|
| Kỹ thuật | ID và environment, vị trí, loại object, tên/kiểu cột, khóa (customer_id, activity_day), schema/version và model tạo bảng |
| Nghiệp vụ | Định nghĩa “hoạt động”, múi giờ, loại khách/phạm vi được tính, grain, đơn vị các chỉ số, cách xử lý muộn, mục đích và giới hạn dùng, owner/steward |
| Vận hành | Run tạo phiên bản, snapshot/cutoff nguồn, phạm vi ngày đã đủ, kiểm tra chất lượng, active version và thời điểm công bố, trạng thái collector |

Schema và run thường có thể thu tự động từ engine, code và bộ điều phối. Định nghĩa hoạt động, phạm vi và trách nhiệm cần nhóm có thẩm quyền xác nhận.

Các kết quả quan sát cần nối bằng định danh tài sản, environment, data version và run tương ứng. Không gắn “lần chạy mới nhất” lên mọi dữ liệu nếu phiên bản đó chưa được công bố.

## 13. Tài liệu tham khảo

- [PostgreSQL 16 — columns](https://www.postgresql.org/docs/16/infoschema-columns.html): metadata cột và giới hạn theo quyền quan sát.
- [PostgreSQL 16 — Information Schema](https://www.postgresql.org/docs/16/information-schema.html): phạm vi information schema.
- [OpenLineage — Object Model](https://openlineage.io/docs/spec/object-model/): Job, Run, Dataset và thông tin thiết kế/thực thi.
- [dbt — Manifest JSON](https://docs.getdbt.com/reference/artifacts/manifest-json): tài nguyên project và schema artifact.
- [dbt — Run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json): kết quả invocation và node.
- [dbt — Catalog JSON](https://docs.getdbt.com/reference/artifacts/catalog-json): metadata object từ warehouse.
