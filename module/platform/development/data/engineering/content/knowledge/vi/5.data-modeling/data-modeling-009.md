# Xây dựng từ điển dữ liệu và quy ước đặt tên

Một cột tên `total` có thể là tổng tiền trước giảm giá, tổng sau giảm giá hoặc tổng số đơn. Một trường `updated_at` có thể là lúc nguồn cập nhật, lúc pipeline chạy hoặc lúc người dùng nhận được kết quả. Nếu không ghi rõ, mỗi người có thể viết một truy vấn hợp lệ nhưng đang trả lời một câu hỏi khác nhau.

Từ điển dữ liệu giúp người sử dụng hiểu dữ liệu ở mức bảng và trường. Quy ước đặt tên giúp họ tìm, nhận diện và sử dụng các đối tượng một cách nhất quán. Hai việc này bổ sung cho nhau: tên ngắn không thể chứa mọi quy tắc; tài liệu đầy đủ vẫn khó dùng nếu tên gọi tùy tiện và không thể tìm kiếm.

Trong chương mô hình dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt từ điển dữ liệu, thuật ngữ nghiệp vụ, catalog và hợp đồng dữ liệu.
- Xác định metadata cần có cho bảng, trường, quan hệ và chỉ số.
- Thiết kế tên thể hiện grain, vai trò, đơn vị và quy ước thời gian.
- Kết nối định nghĩa với mô hình dbt, xử lý Spark và nền tảng kho dữ liệu hoặc lakehouse.
- Duy trì tài liệu qua thay đổi, kiểm tra và quy trình DataOps.

## 1. Phân biệt các loại tài liệu và metadata

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Thuật ngữ nghiệp vụ, hay business glossary | Thống nhất ý nghĩa khái niệm và chỉ số theo ngữ cảnh sử dụng | “Đơn đang thanh toán”, “ngày nghiệp vụ”, “khách hoạt động” |
| Từ điển dữ liệu, hay data dictionary | Mô tả các đối tượng dữ liệu và trường cụ thể | Grain của bảng, khóa, kiểu, đơn vị, quy tắc giá trị thiếu |
| Catalog dữ liệu | Giúp tìm, điều hướng và quản lý metadata | Tìm sản phẩm theo miền, chủ sở hữu, nhãn hoặc nguồn |
| Hợp đồng dữ liệu | Nêu các cam kết mà bên cung cấp và sử dụng dựa vào | Schema, grain, chất lượng, độ mới, quyền, cách thay đổi |
| Lineage | Mô tả quan hệ phụ thuộc và nguồn gốc | Bảng nguồn nào góp vào mô hình và báo cáo nào |

Một catalog có thể hiển thị từ điển, thuật ngữ và hợp đồng trong cùng giao diện. Việc dùng chung công cụ không làm những trách nhiệm này giống nhau.

Từ điển nên liên kết tới định nghĩa nghiệp vụ thay vì sao chép cùng một công thức vào nhiều nơi rồi để chúng lệch nhau. Hợp đồng có thể chọn một phần metadata từ từ điển làm cam kết được kiểm tra.

## 2. Thiết kế từ điển cho những câu hỏi người dùng thực sự có

Người dùng thường cần biết:

- Có thể dùng bảng này để trả lời câu hỏi nào?
- Một dòng đại diện cho điều gì?
- Trường nào là khóa và có thể nối với bảng nào?
- Số tiền hoặc số lượng dùng đơn vị nào?
- Ngày này là ngày phát sinh, tiếp nhận, snapshot hay công bố?
- `NULL`, 0, chuỗi rỗng và không có dòng nghĩa là gì?
- Dữ liệu đã được xử lý hoặc chốt đến đâu?
- Ai chịu trách nhiệm nếu có vấn đề?
- Có lịch sử, dữ liệu đến muộn và giới hạn nào cần biết?

Nếu từ điển chỉ sao chép tên cột và kiểu SQL, nó mới cung cấp một phần thông tin kỹ thuật. Những quyết định ngữ nghĩa quan trọng vẫn chưa được truyền tới người sử dụng.

### 2.1. Mô tả tốt cần cụ thể

| Mô tả yếu | Mô tả có ích hơn |
| --- | --- |
| `order_id`: mã đơn | Định danh đơn do hệ thống nguồn cấp, duy nhất trong phạm vi nguồn và cửa hàng đã quy định |
| `amount`: số tiền | Tổng giá trị đơn theo trường nguồn đã thống nhất, đơn vị VND; chưa bao gồm các khoản nằm ngoài phạm vi định nghĩa |
| `date`: ngày | Ngày tạo đơn theo múi giờ nghiệp vụ, dùng để phân nhóm báo cáo |
| `updated_at`: thời gian cập nhật | Thời điểm phiên bản đầu ra này được công bố ở lớp phục vụ, chuẩn UTC |
| `status`: trạng thái | Mã trạng thái nguồn đã chuẩn hóa; liên kết đến tập giá trị, quy tắc chọn phiên bản và ý nghĩa từng mã |

Một mô tả có ích không nhất thiết dài. Nó phải giúp người đọc sử dụng đúng, đặc biệt ở những điểm không thể suy ra từ tên và kiểu.

## 3. Metadata cấp bảng hoặc sản phẩm

Có thể bắt đầu với tập trường thiết yếu sau:

| Nhóm | Nội dung cần ghi |
| --- | --- |
| Nhận diện | Tên vật lý, tên hiển thị, mã sản phẩm hoặc mô hình, miền |
| Mục đích | Người dùng, câu hỏi hỗ trợ và giới hạn sử dụng |
| Grain | Một dòng đại diện cho gì, phạm vi bao phủ |
| Khóa và quan hệ | Khóa bắt buộc, khóa duy nhất, quan hệ cùng lực lượng kỳ vọng |
| Thời gian | Ngày nghiệp vụ, múi giờ, mốc chốt, lịch sử và cách điều chỉnh |
| Cập nhật | Nhịp cập nhật, độ mới kỳ vọng, điều kiện hoàn tất |
| Chất lượng | Những điều kiện bắt buộc và hành vi khi không đạt |
| Quản trị | Chủ sở hữu, đầu mối hỗ trợ, nhóm được dùng, nhãn theo chính sách nội bộ |
| Vòng đời | Thời hạn lưu, phiên bản, trạng thái công bố, kế hoạch ngừng dùng nếu có |
| Nguồn gốc | Nguồn và mô hình phụ thuộc, phạm vi lineage được biết |

Không cần chép mọi thông tin vận hành thay đổi từng phút vào một trang tài liệu tĩnh. Ví dụ, định nghĩa “độ mới” nằm trong từ điển hoặc hợp đồng; thời điểm cập nhật gần nhất có thể được lấy từ metadata lần chạy và hiển thị bên cạnh.

Cần phân biệt **quy tắc ổn định** với **trạng thái đo được hiện tại** để tài liệu không trở thành bản chụp nhanh lỗi thời.

## 4. Metadata cấp trường

| Thành phần | Câu hỏi được trả lời |
| --- | --- |
| Tên vật lý và nhãn hiển thị | Truy vấn bằng tên nào, giao diện hiển thị thế nào? |
| Định nghĩa | Giá trị mô tả đối tượng hoặc phép đo nào? |
| Kiểu và biểu diễn | Số, chuỗi, ngày, timestamp; độ chính xác hoặc độ dài cần thiết? |
| Đơn vị và hệ quy chiếu | VND, đơn vị hàng, tỷ lệ 0–1 hay phần trăm 0–100? |
| Giá trị thiếu | Có cho phép `NULL` không và từng tình huống thiếu nghĩa là gì? |
| Khóa và quan hệ | Có duy nhất, là khóa nguồn, khóa thay thế hay tham chiếu? |
| Miền giá trị | Tập mã, giới hạn, định dạng hoặc quy tắc hợp lệ? |
| Thời gian | Có hiệu lực lúc nào, thuộc múi giờ nào? |
| Quy tắc tạo | Lấy trực tiếp, chuẩn hóa, chọn phiên bản hay tính từ đâu? |
| Ví dụ | Một giá trị minh họa đúng biểu diễn, không chứa dữ liệu nhạy cảm thực |
| Liên kết | Thuật ngữ, nguồn, kiểm tra và chủ sở hữu liên quan |

### 4.1. Tính rỗng vật lý khác hợp đồng rỗng

Một cột được bộ máy khai báo có thể nhận `NULL`, nhưng sản phẩm có thể cam kết không công bố `NULL` trong cột đó. Ngược lại, khai báo kỹ thuật không được cưỡng chế không chứng minh dữ liệu hiện có đã đạt.

Nên phân biệt khi cần:

- Metadata cấu trúc lấy từ bộ máy.
- Điều kiện hợp đồng được sản phẩm cam kết.
- Kết quả kiểm tra dữ liệu thực tế.

Tài liệu không nên ghi “không rỗng” như một sự thật đã kiểm chứng chỉ vì đó là điều nhóm mong muốn.

### 4.2. Miền giá trị cần ý nghĩa và người quyết định

Một cột trạng thái có ba mã `CREATED`, `PAID`, `CANCELLED` cần mô tả ý nghĩa, nguồn có thẩm quyền và cách xử lý mã mới. Liệt kê mã mà không có nghĩa hoặc vòng đời chưa đủ cho người dùng phân tích.

Nếu mã có lịch sử hoặc ý nghĩa thay đổi, cần phiên bản hoặc thời gian hiệu lực thích hợp. Không nên thay định nghĩa trong glossary rồi để các báo cáo cũ bị diễn giải lại ngoài ý muốn.

## 5. Nguyên tắc đặt tên

Một quy ước tốt cân bằng khả năng đọc, tính ổn định và khả năng áp dụng tự động. Nhóm có thể chọn `snake_case` và tên kỹ thuật bằng tiếng Anh, còn mô tả cùng nhãn hiển thị dùng tiếng Việt. Đây là lựa chọn minh họa, không phải yêu cầu chung cho mọi tổ chức.

Những nguyên tắc nên thống nhất:

- Dùng một cách viết nhất quán về chữ hoa-thường và dấu phân cách.
- Dùng từ vựng đã được định nghĩa, tránh cùng một ý nghĩa có nhiều tên tùy người viết.
- Tránh từ viết tắt khó hiểu hoặc chỉ tồn tại trong một nhóm nhỏ.
- Tránh tên quá chung như `data`, `value`, `type`, `date` khi thiếu ngữ cảnh.
- Tránh các từ có xung đột với cú pháp nếu không có lý do và cách xử lý rõ.
- Giữ tên ổn định; thông tin thay đổi theo môi trường không nhất thiết phải nằm trong tên nghiệp vụ.
- Ghi ngoại lệ khi cần giữ tên nguồn hoặc giao diện đã công bố.

Không nên nhồi toàn bộ công thức vào tên cột. Tên cần đủ nhận diện; mô tả và liên kết định nghĩa mang phần chi tiết còn lại.

## 6. Đặt tên bảng theo vai trò và grain

Một nhóm có thể dùng các tiền tố sau:

| Vai trò | Tên ví dụ | Ý nghĩa cần ghi rõ |
| --- | --- | --- |
| Tiếp nhận hoặc chuẩn hóa nguồn | `stg_order_versions` | Dữ liệu được chuẩn hóa từ một nguồn, grain phiên bản |
| Thực thể hoặc chiều | `dim_customer_history` | Thuộc tính khách có phiên bản hiệu lực |
| Sự kiện hoặc fact phân tích | `fct_order_items` | Một dòng mỗi dòng hàng theo hợp đồng |
| Tổng hợp phục vụ | `mart_daily_paid_orders` | Một dòng mỗi ngày-cửa hàng trong phạm vi công bố |
| Quan hệ nhiều đối nhiều | `bridge_order_campaign` | Một dòng mỗi quan hệ đơn-chiến dịch hợp lệ |

Các tiền tố là quy ước nội bộ minh họa. Chỉ gọi một bảng là `fct_...` vì có cột số không xác định được nó là fact gì; phải có grain và quy tắc đo lường.

Có thể tổ chức vai trò bằng schema hoặc catalog thay cho tiền tố, hoặc kết hợp có mục đích. Tránh lặp nhiều lớp tên mà người dùng vẫn không biết bảng nào là giao diện được công bố.

### 6.1. Tên không nên che lịch sử

`dim_customer` có thể là bảng hiện hành hoặc bảng nhiều phiên bản. Nếu hệ thống có cả hai, tên như `dim_customer_current` và `dim_customer_history` có thể giúp phân biệt, nhưng từ điển vẫn phải ghi khóa và cách nối.

Một bảng snapshot nên nêu mốc snapshot và grain, không chỉ thêm chữ `history`. Nếu có nhiều phiên bản công bố, cần cách nhận diện phiên bản mà người sử dụng có thể tìm và hiểu.

## 7. Đặt tên khóa, mã và trường đo lường

### 7.1. Khóa và mã

| Tên ví dụ | Ý nghĩa theo quy ước minh họa |
| --- | --- |
| `source_order_id` | ID nguồn của đơn, có phạm vi duy nhất cần ghi |
| `order_key` | Khóa thay thế của thực thể đơn trong mô hình |
| `customer_version_key` | Khóa của một phiên bản thuộc tính khách |
| `status_code` | Mã trong tập giá trị trạng thái |
| `status_name` | Nhãn mô tả của mã, không dùng như định danh nếu chưa có quy tắc |
| `ingest_record_id` | Định danh lần tiếp nhận, không tự là định danh sự kiện nghiệp vụ |

Không nên suy ra khóa luôn là số chỉ vì có hậu tố `_id` hoặc `_key`. Mã có số 0 ở đầu hoặc ký tự có thể cần kiểu chuỗi để giữ biểu diễn. Từ điển phải nói rõ phạm vi nguồn, tenant và khả năng thay đổi.

### 7.2. Số lượng, tiền và tỷ lệ

| Tên ví dụ | Điều được gợi ý | Điều vẫn cần định nghĩa |
| --- | --- | --- |
| `paid_order_count` | Số đơn theo một điều kiện | Điều kiện PAID, phiên bản và mốc chốt |
| `quantity` | Số lượng | Đơn vị, có phần thập phân không, có thể âm không |
| `paid_order_value_vnd` | Giá trị đơn, đơn vị VND | Phạm vi tiền, bao gồm hoặc loại khoản nào |
| `conversion_ratio` | Tỷ lệ | Tử số, mẫu số, miền 0–1 hay quy ước khác |
| `conversion_percent` | Phần trăm | Công thức và cách biểu diễn, ví dụ 25 nghĩa là 25% |

Một cột có nhiều loại tiền không nên mang hậu tố `_vnd`. Có thể cần `amount` cùng `currency_code`, hoặc những cột riêng khi thiết kế yêu cầu. Nếu có quy đổi, phải mô tả tiền gốc, tiền đích, tỷ giá và thời điểm áp dụng.

Tương tự, `order_count` đếm dòng hay đếm đơn khác nhau phải được xác định. Tên không chứng minh dữ liệu đã được khử trùng ở đúng grain.

### 7.3. Cờ Boolean

Tên như `is_active` hoặc `has_valid_payment` thường dễ đọc hơn `flag_1`. Nhưng cần định nghĩa điều kiện, thời điểm và giá trị chưa biết.

Nếu cột cho phép `NULL`, người dùng cần biết đó là “chưa xác định” hay “không áp dụng”, không tự coi như `FALSE`. Nếu tên `is_current` chỉ có nghĩa là dòng cuối chưa có ngày kết thúc, cần nói rõ nó có phải đang hiệu lực tại thời điểm truy vấn không.

## 8. Đặt tên trường thời gian

| Tên ví dụ | Ngữ nghĩa dự kiến |
| --- | --- |
| `order_business_date` | Ngày nghiệp vụ dùng để phân nhóm đơn |
| `created_at_utc` | Thời điểm tạo theo nguồn, đã chuẩn hóa UTC theo hợp đồng |
| `source_updated_at_utc` | Thời điểm nguồn cập nhật |
| `ingested_at_utc` | Thời điểm nền tảng tiếp nhận |
| `published_at_utc` | Thời điểm đầu ra được công bố |
| `valid_from_utc`, `valid_to_utc` | Khoảng hiệu lực với quy ước biên phải ghi rõ |
| `snapshot_at_utc` | Mốc trạng thái được snapshot đại diện |
| `source_cutoff_at_utc` | Mốc nguồn hoặc mốc thời gian dùng để chốt, theo định nghĩa sản phẩm |

Hậu tố `_utc` là cam kết cần được thực hiện và kiểm tra, không phải một thao tác chuyển đổi tự động. Cột ngày cũng không tự có múi giờ; phải ghi cách ngày được suy ra từ thời điểm.

Không dùng cùng một tên `updated_at` cho cả nguồn và đầu ra trong một mô hình nếu điều đó khiến người đọc không biết độ mới đang nói về chặng nào. Độ mới theo thời gian tiếp nhận khác độ mới theo sự kiện hoặc nguồn đã phản ánh.

## 9. Ví dụ từ điển cho một bảng tổng hợp

Tình huống dưới đây là giả định học tập. Sản phẩm `mart_daily_paid_orders` phục vụ quản lý cửa hàng xem giá trị đơn theo ngày tạo đơn. Các quy tắc đã được thống nhất:

- Ngày tạo được quy về `Asia/Ho_Chi_Minh`.
- Trạng thái mỗi đơn được chọn tại mốc chốt theo hợp đồng nguồn.
- Chỉ đơn có trạng thái được chọn là `PAID` được tính.
- Đơn đã hủy tại mốc chốt không được tính.
- Mọi số tiền trong sản phẩm dùng VND; số tiền cần thiết phải được xác định trước khi công bố hoàn tất.
- Phạm vi công bố gồm tập ngày và cửa hàng được chỉ định; mỗi cặp trong phạm vi có một dòng, kể cả khi không có đơn PAID.
- Sản phẩm có thể điều chỉnh ngày cũ theo quy tắc dữ liệu đến muộn.

Đây là chỉ số giá trị đơn, không tự là định nghĩa doanh thu kế toán.

### 9.1. Metadata cấp bảng

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Tên | `mart_daily_paid_orders` |
| Mục đích | So sánh số đơn và giá trị đơn PAID theo ngày-cửa hàng |
| Grain | Một dòng mỗi `order_business_date, store_key` trong phạm vi công bố |
| Khóa hợp đồng | Hai trường grain không rỗng và kết hợp duy nhất |
| Nhóm sử dụng | Quản lý cửa hàng và phân tích được cấp quyền |
| Chủ sở hữu | Vai trò chủ sở hữu sản phẩm dữ liệu bán hàng |
| Thời gian | Ngày nghiệp vụ tại Asia/Ho_Chi_Minh; timestamp công bố và chốt dùng UTC |
| Nguồn | Trạng thái đơn tại mốc chốt cùng danh mục cửa hàng phù hợp |
| Điều chỉnh | Những ngày bị ảnh hưởng được tính lại và có metadata công bố mới |
| Giới hạn | Không dùng để xem từng dòng hàng; không suy giá trị chi tiết từ tổng |

Một từ điển thực tế cần liên kết đến hợp đồng đầy đủ về giờ công bố, lịch sử, quyền và xử lý dữ liệu đến muộn. Không nên tự điền những con số chưa được thống nhất chỉ để các ô đều có giá trị.

### 9.2. Metadata cấp trường

| Trường | Kiểu minh họa | Định nghĩa | Rỗng và quy tắc |
| --- | --- | --- | --- |
| `order_business_date` | DATE | Ngày tạo đơn theo múi giờ nghiệp vụ | Không NULL; thuộc phạm vi công bố |
| `store_key` | BIGINT | Khóa cửa hàng dùng trong mô hình phục vụ | Không NULL; tham chiếu danh mục theo quy tắc đã công bố |
| `paid_order_count` | BIGINT | Số đơn có trạng thái PAID tại mốc chốt và ngày tạo tương ứng | Không NULL; nguyên không âm; 0 khi không có đơn đủ điều kiện trong phạm vi đầy đủ |
| `paid_order_value_vnd` | DECIMAL(18,0) | Tổng giá trị theo trường tiền nguồn đã thống nhất của các đơn được đếm | Không NULL; đơn vị VND; 0 khi không có đơn đủ điều kiện trong phạm vi đầy đủ |
| `source_cutoff_at_utc` | TIMESTAMP | Mốc theo hợp đồng để xác định trạng thái nguồn dùng trong lần công bố | Không NULL; không tự là bằng chứng nguồn đã giao đủ |
| `published_at_utc` | TIMESTAMP | Thời điểm phiên bản đầu ra tương ứng được công bố | Không NULL; chuẩn UTC theo hợp đồng |

### 9.3. Không có dòng, 0 và NULL

Trong sản phẩm này, một ngày-cửa hàng thuộc phạm vi công bố đầy đủ phải có dòng, có thể với số đơn và số tiền bằng 0. Nếu dòng bị thiếu, không được tự diễn giải là 0; có thể là ngoài phạm vi hoặc lỗi bao phủ.

Số tiền `NULL` ở một đơn PAID là vấn đề cần xử lý trước khi công bố hoàn tất theo hợp đồng. Không dùng `SUM` bỏ qua giá trị thiếu rồi trình bày tổng một phần như tổng đầy đủ.

Mốc chốt 07:00 cũng không tự chứng minh mọi thay đổi có hiệu lực trước 07:00 đều đã được nhận. Điều kiện đầy đủ phải được xác định trong hợp đồng nguồn và trạng thái công bố liên quan.

## 10. Biểu diễn metadata có cấu trúc

Metadata có cấu trúc giúp sinh tài liệu, tìm kiếm, kiểm tra và liên kết với mô hình. Mẫu YAML dưới đây là định dạng khái niệm của bài, không phải cấu hình có thể chạy trực tiếp trong dbt hoặc một catalog cụ thể:

```yaml
name: mart_daily_paid_orders
owner_role: sales_data_product_owner
purpose: Theo_doi_don_PAID_theo_ngay_tao_va_cua_hang
grain:
  - order_business_date
  - store_key
business_timezone: Asia/Ho_Chi_Minh
amount_currency: VND
rules:
  status_selection: state_at_declared_source_cutoff
  eligible_status: PAID
  zero_rows: include_all_pairs_in_declared_publication_scope
  missing_required_amount: prevent_complete_publication
columns:
  - name: order_business_date
    logical_type: date
    contract_nullable: false
    description: Ngay_tao_don_theo_mui_gio_nghiep_vu
  - name: store_key
    logical_type: integer
    contract_nullable: false
    description: Khoa_cua_hang_cua_mo_hinh_phuc_vu
  - name: paid_order_count
    logical_type: integer
    contract_nullable: false
    unit: order
    minimum: 0
    description: So_don_PAID_theo_moc_chot_da_cong_bo
  - name: paid_order_value_vnd
    logical_type: decimal
    contract_nullable: false
    unit: VND
    minimum: 0
    description: Tong_gia_tri_cac_don_du_dieu_kien
  - name: source_cutoff_at_utc
    logical_type: timestamp
    contract_nullable: false
    timezone_contract: UTC
  - name: published_at_utc
    logical_type: timestamp
    contract_nullable: false
    timezone_contract: UTC
checks:
  - unique_grain
  - not_null_grain
  - declared_scope_coverage
  - accepted_business_examples
```

Một số quy tắc trong mẫu như `declared_scope_coverage` cần được ánh xạ thành kiểm tra thực sự. Việc xuất hiện trong YAML không tự thực thi chúng.

Các giá trị trong `logical_type` mô tả hợp đồng logic. Kiểu vật lý ở từng nền tảng có thể khác, nhưng phải giữ miền giá trị và độ chính xác mà sản phẩm cần.

## 11. Kết hợp metadata tự động và tri thức nghiệp vụ

Có thể thu thập tự động tên bảng, cột, kiểu và một số khai báo từ bộ máy. Một truy vấn minh họa trên `information_schema`:

```sql
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'analytics'
  AND table_name = 'mart_daily_paid_orders'
ORDER BY ordinal_position;
```

Cần điều chỉnh cách truy cập metadata theo nền tảng và quyền hiện có. Kết quả không tự cho biết `paid_order_value_vnd` đã loại đơn hủy hay không, trạng thái được chọn tại mốc nào hoặc số tiền bao gồm những khoản gì.

Một quy trình hợp lý:

1. Thu thập metadata kỹ thuật từ mô hình và nền tảng.
2. Bổ sung ngữ nghĩa, chủ sở hữu và điều kiện sử dụng do người có trách nhiệm cung cấp.
3. Liên kết kiểm tra và kết quả quan sát tương ứng.
4. Phát hiện chênh lệch giữa cấu trúc thực tế, hợp đồng và tài liệu.
5. Cập nhật có kiểm soát, giữ lịch sử thay đổi cần thiết.

Không nên để một lần đồng bộ tự động ghi đè mô tả nghiệp vụ đã được xác nhận bằng một mô tả sinh từ tên cột. Cần biết nguồn có thẩm quyền cho từng loại metadata.

### 11.1. Duy trì một định nghĩa có thẩm quyền

Có thể có nhiều nơi hiển thị cùng metadata: mô hình dbt, catalog, BI và trang tài liệu. Cần xác định nơi sở hữu định nghĩa và cách đồng bộ hoặc liên kết.

Một mô tả chỉ số trong dashboard không nên tự trở thành phiên bản công thức thứ hai. Nếu cần mô tả ngắn cho giao diện, nó vẫn phải dẫn tới định nghĩa đầy đủ và không làm đổi ý nghĩa.

## 12. Kiểm tra tên và nội dung từ điển

Có thể kiểm tra tự động một số điều kiện:

| Điều có thể kiểm tra theo quy tắc | Điều cần xem xét ngữ nghĩa |
| --- | --- |
| Tên đúng mẫu chữ và dấu phân cách | Tên có diễn đạt đúng đối tượng không? |
| Không dùng từ cấm hoặc viết tắt ngoài danh sách | Hai tên có cùng nghĩa hoặc dễ bị hiểu nhầm không? |
| Trường công bố có mô tả và chủ sở hữu | Mô tả có giúp tính đúng chỉ số không? |
| Metadata nêu grain, khóa, đơn vị, quy tắc NULL khi cần | Grain có đúng với dữ liệu thực tế không? |
| Cột được khai báo còn tồn tại | Định nghĩa có khớp biến đổi thực thi không? |
| Liên kết kiểm tra có thể tìm thấy | Kiểm tra có bao phủ quy tắc quan trọng không? |

Một bộ kiểm tra tên đúng không phát hiện được cột `_vnd` đang chứa nghìn VND. Phải có dữ liệu đối chiếu, hợp đồng nguồn và kiểm tra biến đổi phù hợp.

Cũng cần xem ngoại lệ theo bối cảnh. Lớp tiếp nhận có thể cần giữ tên nguồn để truy vết; lớp công bố có thể chuẩn hóa tên. Ánh xạ nguồn-đích phải được giữ rõ để chuẩn hóa không làm mất khả năng điều tra.

## 13. Thay đổi tên và định nghĩa có kiểm soát

Đổi tên có thể làm hỏng truy vấn dù dữ liệu không đổi. Đổi ý nghĩa mà giữ nguyên tên có thể nguy hiểm hơn vì truy vấn vẫn chạy.

Trước thay đổi, cần xác định:

- Những mô hình, báo cáo và ứng dụng nào đang phụ thuộc?
- Chỉ đổi tên hay đổi cả grain, đơn vị, kiểu hoặc quy tắc?
- Có cần giao diện tương thích hoặc phiên bản mới không?
- Người dùng chuyển đổi theo lịch và bằng cách nào?
- Tài liệu, kiểm tra, metadata và quyền nào cần cập nhật?
- Khi nào có thể ngừng hỗ trợ tên cũ?

Lineage có thể hỗ trợ tìm phụ thuộc nhưng cần hiểu phạm vi bao phủ. Những tệp xuất hoặc truy vấn ngoài công cụ chung có thể chưa được quan sát.

### 13.1. Giao diện tương thích cho một thay đổi tên

Giả sử các trường cũ và mới được xác nhận có cùng ý nghĩa, kiểu và đơn vị. Có thể tạo một view tương thích theo khả năng bộ máy:

```sql
CREATE VIEW daily_paid_orders_v1 AS
SELECT
    order_business_date AS order_date,
    store_key,
    paid_order_count AS paid_count,
    paid_order_value_vnd AS paid_value_vnd,
    source_cutoff_at_utc
FROM mart_daily_paid_orders_v2;
```

View chỉ ánh xạ tên, không tự chuyển đổi ngữ nghĩa. Nếu phiên bản mới dùng ngày thanh toán thay cho ngày tạo, hoặc số tiền đã đổi đơn vị, không thể coi alias là đủ để bảo toàn hợp đồng cũ.

Giao diện tương thích cần người sở hữu và kế hoạch vòng đời. Giữ vô thời hạn nhiều tên đồng nghĩa không có tài liệu có thể làm người dùng khó biết phiên bản nào nên dùng.

### 13.2. Lịch sử từ điển cũng cần thiết

Khi sửa một định nghĩa, nên ghi phiên bản, ngày có hiệu lực, lý do và phạm vi ảnh hưởng. Sửa lỗi diễn đạt khác với thay đổi công thức.

Nếu cần giải thích một báo cáo đã công bố, có thể cần biết định nghĩa và mã phiên bản nào được dùng lúc đó. Lưu từ điển hiện tại không tự đáp ứng khả năng tái hiện mọi lần công bố quá khứ.

## 14. Tổ chức trách nhiệm trong dbt, Spark và DataOps

Một cách phân công tham khảo:

- Chủ sở hữu nghiệp vụ chấp nhận mục đích, khái niệm và công thức quan trọng.
- Người xây mô hình ghi grain, khóa, trường và quy tắc biến đổi.
- Nhóm nguồn xác nhận ý nghĩa, phạm vi định danh và đặc điểm thời gian.
- Nhóm nền tảng cung cấp khả năng thu thập, tìm kiếm và liên kết metadata.
- Đầu mối quản trị duy trì quy tắc chung cùng phạm vi quyền theo phân công.
- Người vận hành cung cấp trạng thái cập nhật, chất lượng và thông tin lần chạy.

Một người có thể mang nhiều vai trò. Điều cần có là đầu mối quyết định cho từng phần, tránh yêu cầu “mọi người cập nhật tài liệu” mà không ai chịu trách nhiệm.

Trong dbt, tài liệu và kiểm tra có thể đi cùng mô hình theo khả năng môi trường. Trong Spark, schema và mã biến đổi cung cấp một phần metadata nhưng cần bổ sung định nghĩa nghiệp vụ, đơn vị và nguồn gốc.

DataOps đưa cập nhật tài liệu và hợp đồng vào cùng thay đổi mã, kiểm tra chênh lệch trước triển khai và theo dõi sau công bố. Một thay đổi không nên được coi là hoàn tất chỉ vì mã chạy nếu người dùng vẫn được hướng dẫn bằng định nghĩa cũ.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Từ điển chỉ là danh sách tên cột và kiểu | Cần ngữ nghĩa, grain, đơn vị, thời gian và cách sử dụng |
| Tên rõ thì không cần mô tả | Tên không chứa đủ điều kiện, ngoại lệ và mốc chốt |
| Catalog tự biết mọi định nghĩa | Metadata kỹ thuật cần được bổ sung tri thức nghiệp vụ |
| Tên `_id` bảo đảm duy nhất | Cần phạm vi và kiểm tra khóa |
| Tên `_utc` tự bảo đảm múi giờ | Cần chuẩn hóa và kiểm tra theo hợp đồng |
| Không có dòng nghĩa là giá trị 0 | Phải xác định phạm vi và độ đầy đủ |
| Có YAML mô tả quy tắc nghĩa là đã có kiểm tra | Cần cơ chế thực thi và bằng chứng dữ liệu |
| Đổi tên không ảnh hưởng vì dữ liệu giữ nguyên | Bên sử dụng có thể phụ thuộc tên và cấu trúc |
| Chỉ cập nhật tài liệu khi dự án kết thúc | Metadata cần đi cùng vòng đời thay đổi |

## 16. Bài tập tự đánh giá

Một bảng báo cáo có các cột `id`, `date`, `total`, `rate`, `flag` và `updated`. Nhóm nói rằng bảng “theo dõi đơn hằng ngày”, nhưng chưa thống nhất ngày tạo hay ngày thanh toán. Một số dòng `total` là VND, một số là USD. `rate` có nơi dùng 0,25 và nơi dùng 25 cho cùng ý nghĩa. `flag` có ba giá trị 0, 1 và NULL. Người dùng đang đọc bảng trực tiếp từ nhiều công cụ.

Hãy thực hiện:

1. Liệt kê những câu hỏi phải làm rõ trước khi đổi tên.
2. Đề xuất grain và những nhóm metadata thiết yếu của bảng.
3. Chọn tên trường sau khi nêu rõ giả định của bạn.
4. Viết định nghĩa cho một trường tiền, một tỷ lệ và một trường thời gian.
5. Phân biệt vấn đề nào chỉ là tên, vấn đề nào cần sửa dữ liệu hoặc quy tắc.
6. Đề xuất cách chuyển đổi mà không bỏ quên người đang dùng tên cũ.

**Gợi ý tự đối chiếu:** phải làm rõ định danh và phạm vi duy nhất, ngày nghiệp vụ, chỉ số, đơn vị tiền, cách biểu diễn tỷ lệ, ý nghĩa cờ và vai trò thời điểm cập nhật. Chỉ đổi `total` thành `_vnd` không sửa những dòng USD; cần mô hình tiền tệ hoặc chuyển đổi được chấp nhận. Tỷ lệ cần được chuẩn hóa về một biểu diễn có định nghĩa, còn `NULL` của cờ cần ý nghĩa riêng nếu không tương đương FALSE. Trước chuyển đổi phải tìm phụ thuộc, công bố hợp đồng hoặc phiên bản phù hợp, cập nhật kiểm tra và tài liệu, cùng đường chuyển cho người dùng hiện tại. Tên mới chỉ có ích khi dữ liệu và định nghĩa thực sự phù hợp với tên đó.
