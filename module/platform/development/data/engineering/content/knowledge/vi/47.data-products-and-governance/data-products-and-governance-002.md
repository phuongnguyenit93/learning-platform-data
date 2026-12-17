# Thiết kế sản phẩm dữ liệu theo nhu cầu consumer

## 1. Sản phẩm dữ liệu bắt đầu từ một quyết định

Một bảng dữ liệu có nhiều cột và được cập nhật đều đặn chưa chắc đã là một sản phẩm dữ liệu hữu ích. Nếu người dùng phải hỏi lại cách tính chỉ số, tự loại bản ghi lỗi, đoán thời điểm cập nhật và tìm người chịu trách nhiệm khi số liệu sai, phần lớn công việc vẫn bị đẩy sang phía họ.

Trong bài này, **consumer** là người hoặc hệ thống sử dụng dữ liệu để hoàn thành một công việc. Consumer có thể là chuyên viên phân tích, quản lý vận hành, nhóm tài chính, mô hình học máy hoặc một dịch vụ gọi API. Họ không nhất thiết truy vấn kho dữ liệu trực tiếp.

**Sản phẩm dữ liệu** là một tập hợp đầu ra được quản lý có chủ đích để phục vụ nhu cầu đó, đi kèm ngữ nghĩa, cách truy cập, cam kết chất lượng và trách nhiệm vận hành. Một sản phẩm có thể gồm bảng trong warehouse, bảng trên lakehouse, semantic model, luồng sự kiện hoặc API. Giao diện nào phù hợp phụ thuộc vào cách consumer làm việc, không phụ thuộc duy nhất vào công cụ mà đội dữ liệu đang có.

Thiết kế theo consumer nghĩa là đi theo chuỗi:

> Công việc và quyết định → thông tin cần thiết → ngữ nghĩa → giao diện → mức phục vụ → pipeline và quản trị.

Thứ tự ngược lại thường tạo ra một kho dữ liệu phản chiếu hệ thống nguồn: có rất nhiều bảng nhưng consumer vẫn không biết nên dùng gì.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Tìm ra nhu cầu thực nằm sau một yêu cầu như “cho tôi một dashboard”.
- Xác định consumer ưu tiên, phạm vi sản phẩm, hạt dữ liệu và định nghĩa chỉ số.
- Chọn giao diện batch, streaming hoặc API theo độ trễ mà công việc thật sự cần.
- Viết một bản thiết kế có tiêu chí nghiệm thu, hợp đồng dữ liệu và người chịu trách nhiệm.
- Kết nối thiết kế sản phẩm với dbt, Spark, điều phối tác vụ, kiểm tra chất lượng, lineage và DataOps.
- Đo được việc sử dụng dữ liệu có giúp consumer hoàn thành công việc hay không.

## 2. Phân biệt nhu cầu, yêu cầu đầu ra và giải pháp kỹ thuật

Consumer thường diễn đạt yêu cầu bằng một giải pháp quen thuộc: “xuất CSV”, “thêm cột”, “làm realtime” hoặc “xây dashboard”. Những yêu cầu này là điểm bắt đầu để khám phá, không phải đặc tả cuối cùng.

| Lời yêu cầu ban đầu | Điều cần làm rõ | Khả năng thiết kế sau khi làm rõ |
|---|---|---|
| “Cho tôi doanh thu realtime” | Quyết định nào không thể chờ đến sáng hôm sau? | Có thể chỉ cần báo cáo D-1 trước cuộc họp, hoặc thật sự cần cảnh báo trong vài phút |
| “Thêm toàn bộ thông tin khách hàng” | Thuộc tính nào làm thay đổi hành động? Có cần nhận diện cá nhân không? | Chỉ cung cấp nhóm khách hàng hoặc mã giả danh thay vì dữ liệu định danh |
| “Gộp tất cả vào một bảng” | Những truy vấn nào đang khó thực hiện? | Có thể cần một mart theo hạt rõ ràng thay vì một bảng rộng dễ nhân đôi số liệu |
| “Xuất Excel mỗi ngày” | Ai mở tệp, lúc nào và dùng để làm gì? | Có thể giữ tệp nếu đó là giao diện phù hợp, nhưng bổ sung phiên bản, trạng thái và nguồn chính thức |

Một cách viết nhu cầu hữu ích là:

> Khi **tình huống X** xảy ra, **consumer Y** cần **thông tin Z** trước **thời điểm T**, để thực hiện **hành động A**. Kết quả tốt được nhận biết qua **tiêu chí K**.

Ví dụ: “Trước cuộc họp vận hành lúc 08:00, quản lý vùng cần doanh thu thuần ngày hôm trước của từng cửa hàng để chọn nơi cần điều tra chênh lệch. Báo cáo phải sẵn sàng lúc 06:00 và đối chiếu được với các giao dịch tạo nên con số.”

Nhu cầu này đã cụ thể hơn “xây dashboard doanh thu”, nhưng vẫn còn phải làm rõ doanh thu được tính thế nào, khi nào một ngày được coi là đủ dữ liệu và chênh lệch bao nhiêu thì cần hành động.

### Những câu hỏi nên hỏi consumer

1. Bạn đang cố hoàn thành công việc gì và ai sử dụng kết quả cuối cùng?
2. Một ví dụ gần nhất khiến bạn phải mất thời gian tự xử lý dữ liệu là gì?
3. Bạn ra quyết định vào lúc nào? Dữ liệu chậm bao lâu thì quyết định mất giá trị?
4. Hiện bạn dùng nguồn nào? Bạn không tin nguồn đó ở điểm nào?
5. Bạn cần dữ liệu ở mức chi tiết nào? Có cần truy ngược từ chỉ số về giao dịch không?
6. Khi hai báo cáo không khớp nhau, bạn đang coi định nghĩa nào là chuẩn?
7. Sai thiếu, sai thừa và chậm cập nhật gây hậu quả khác nhau ra sao?
8. Có thuộc tính nào không được phép xuất ra khỏi nhóm hoặc khu vực lưu trữ không?
9. Bạn có thể cùng nghiệm thu bằng một tập ví dụ cụ thể không?

Nên quan sát quy trình và một vài truy vấn hoặc báo cáo thực tế mà consumer được phép chia sẻ. “Dùng dữ liệu mỗi ngày” không cho biết họ đang xem, sao chép, kiểm tra lại hay thật sự ra quyết định dựa trên dữ liệu đó.

## 3. Chọn consumer ưu tiên và ranh giới sản phẩm

### 3.1 Không phải mọi consumer đều có cùng nhu cầu

Các nhóm có thể cùng nói “doanh thu” nhưng sử dụng những khái niệm khác nhau:

| Consumer | Công việc | Mức chi tiết thường cần | Điểm dễ xung đột |
|---|---|---|---|
| Vận hành cửa hàng | Phát hiện biến động theo cửa hàng | Ngày × cửa hàng, có khả năng truy vết | Muốn số liệu sớm, chấp nhận điều chỉnh có đánh dấu |
| Tài chính | Đối soát, khóa kỳ theo quy trình riêng | Giao dịch, chứng từ, kỳ | Cần định nghĩa và quy tắc chốt số khác báo cáo vận hành |
| Marketing | Đánh giá kênh và chiến dịch | Kênh, chiến dịch, nhóm khách hàng | Cần mô hình phân bổ và cửa sổ ghi nhận |
| Nhóm ML | Tạo đặc trưng dự báo | Thực thể × thời điểm | Phải tránh sử dụng dữ liệu chưa tồn tại tại thời điểm dự báo |

Không nên giải quyết xung đột bằng cách thêm tất cả trường và gắn một nhãn “dùng chung”. Trước hết, chọn consumer chính cho phiên bản đầu tiên. Sau đó xác định phần ngữ nghĩa nào thật sự có thể dùng chung, phần nào cần một đầu ra hoặc sản phẩm riêng.

Một sản phẩm có thể phục vụ nhiều consumer nếu các cam kết tương thích. Khi cần các cách tính khác nhau, hãy đặt tên và tài liệu hóa sự khác nhau, không để cùng một cột mang nhiều nghĩa.

### 3.2 Viết rõ phần nằm ngoài phạm vi

Ví dụ sản phẩm `store_daily_net_sales` có thể cam kết:

- Phục vụ báo cáo vận hành D-1 theo cửa hàng.
- Cung cấp tổng thu từ thanh toán thành công và tổng hoàn tiền thành công theo ngày phát sinh nghiệp vụ.
- Hỗ trợ truy vết nội bộ tới các sự kiện được phép xem.
- Chỉ bao gồm VND trong phiên bản đầu.

Phần ngoài phạm vi:

- Không phải báo cáo doanh thu kế toán hoặc căn cứ tự động khóa sổ.
- Không phân bổ doanh thu cho chiến dịch marketing.
- Không cung cấp đặc trưng ML bảo đảm đúng trạng thái tri thức tại một thời điểm quá khứ.
- Không cung cấp số realtime trong ngày hiện tại.

Ranh giới này bảo vệ consumer khỏi dùng dữ liệu sai mục đích và bảo vệ đội dữ liệu khỏi một cam kết không giới hạn.

### 3.3 Ưu tiên bằng giá trị và chi phí phục vụ

Khi có nhiều nhu cầu, so sánh ít nhất bốn yếu tố: giá trị quyết định, tần suất sử dụng, rủi ro khi sai và chi phí đáp ứng. Không cần tạo một điểm số có vẻ chính xác nếu chưa có dữ kiện. Một bảng thảo luận có căn cứ thường tốt hơn việc xếp hạng dựa trên số lượng người yêu cầu.

Ví dụ, xuất báo cáo đúng 06:00 cho cuộc họp mỗi ngày có thể quan trọng hơn việc giảm độ trễ từ năm phút xuống một phút cho một màn hình ít người dùng. Độ trễ thấp hơn không tự động tạo ra giá trị cao hơn.

## 4. Chuyển nhu cầu thành mô hình ngữ nghĩa

### 4.1 Chốt hạt dữ liệu trước khi chốt cột

**Hạt dữ liệu** là ý nghĩa chính xác của một dòng. Với sản phẩm ngày × cửa hàng × tiền tệ, một dòng có thể được mô tả là:

> Tổng hợp các sự kiện thanh toán và hoàn tiền thành công của một cửa hàng, trong một ngày nghiệp vụ theo múi giờ Asia/Ho_Chi_Minh, với cùng một loại tiền tệ.

Khóa logic là `(business_date, store_id, currency)`. Nếu thêm chiều `payment_method`, hạt và khóa đều thay đổi. Nếu nối thêm từng dòng hàng hóa mà không phân bổ tiền ở mức phù hợp, số tiền có thể bị nhân lên.

Hãy kiểm tra hạt bằng câu hỏi: “Có thể có hai dòng hợp lệ mang cùng khóa này không?” Nếu có, hoặc định nghĩa hạt chưa đủ, hoặc dữ liệu đã vi phạm hợp đồng.

### 4.2 Mỗi chỉ số cần một định nghĩa có thể kiểm thử

Định nghĩa “doanh thu thuần = doanh thu trừ hoàn tiền” chưa đủ. Cần trả lời:

- Khi nào thanh toán và hoàn tiền được tính là thành công?
- Dùng thời gian xảy ra nghiệp vụ hay thời gian pipeline nhận bản ghi?
- Hoàn tiền hôm nay cho một giao dịch tháng trước được tính vào ngày nào?
- Số tiền có gồm thuế hoặc phí không? Đơn vị là gì?
- Một sự kiện được gửi lại nhiều lần có bị tính nhiều lần không?
- Nếu có nhiều tiền tệ, có tách dòng hay quy đổi theo tỷ giá nào?

Trong ví dụ xuyên suốt bài, ta quy ước:

| Thuộc tính | Quy tắc của ví dụ |
|---|---|
| Sự kiện hợp lệ | `payment_succeeded` hoặc `refund_succeeded` từ sổ sự kiện nghiệp vụ |
| Mã sự kiện | `event_id` duy nhất; bản gửi lại phải giữ nguyên nội dung nghiệp vụ |
| Số tiền nguồn | `amount_vnd` là số nguyên dương, đơn vị VND, theo số tiền đã thu hoặc đã hoàn; không tách thuế/phí trong sản phẩm này |
| Ngày nghiệp vụ | Ngày của `occurred_at` sau khi chuyển từ UTC sang Asia/Ho_Chi_Minh |
| Thu từ thanh toán | Cộng `amount_vnd` của các thanh toán thành công |
| Hoàn tiền | Cộng `amount_vnd` của các hoàn tiền thành công |
| Doanh thu thuần vận hành | Thu từ thanh toán − hoàn tiền, theo ngày của từng sự kiện |
| Hoàn tiền khác ngày mua | Ghi giảm ở ngày hoàn tiền, không tự động sửa ngày mua gốc |
| Ngoài phạm vi | Thanh toán chờ xử lý, thất bại, yêu cầu hoàn chưa thành công và tiền tệ khác VND |

Một ngày có doanh thu thuần âm không nhất thiết là dữ liệu lỗi. Cửa hàng có thể hoàn tiền nhiều hơn số thu trong ngày. Kiểm tra “doanh thu thuần phải không âm” sẽ sai với chính định nghĩa đã chọn.

### 4.3 Phân biệt thời gian nghiệp vụ và thời gian đến

Giả sử hoàn tiền xảy ra ngày 14 nhưng pipeline nhận được ngày 16. Theo định nghĩa trên, sự kiện thuộc ngày 14. Vì vậy, phải có chính sách dữ liệu đến muộn:

- Tự động tính lại cửa sổ bảy ngày nghiệp vụ gần nhất.
- Bản ghi đến muộn hơn cửa sổ được đưa vào hàng đợi xử lý ngoại lệ và kích hoạt quy trình backfill có kiểm soát.
- Các ngày đã công bố có thể thay đổi; đầu ra phải cho biết phiên bản hoặc thời điểm công bố mới nhất.
- Không được bỏ bản ghi cũ chỉ vì bộ lọc incremental chỉ lấy dữ liệu có ngày nghiệp vụ mới.

Nếu consumer cần một bản số liệu không đổi tại thời điểm họp, cung cấp snapshot theo lần công bố. Bảng “mới nhất” và snapshot lịch sử phục vụ hai nhu cầu khác nhau.

### 4.4 Phân biệt số không và chưa có dữ liệu

Không có giao dịch không đồng nghĩa pipeline chưa nhận dữ liệu. Nếu consumer cần danh sách đầy đủ các cửa hàng đang hoạt động, đầu ra có thể bao gồm cả cửa hàng có tổng tiền bằng 0, nhưng chỉ khi đã xác nhận phạm vi nguồn đủ cho ngày đó.

Khi chưa xác nhận đủ dữ liệu, không điền số 0 để báo cáo trông hoàn chỉnh. Có thể giữ bản công bố đã xác nhận gần nhất và hiển thị rõ ngày dữ liệu cùng trạng thái “chưa sẵn sàng”. Đây là một phần của thiết kế giao diện, không chỉ là chi tiết xử lý lỗi.

## 5. Chọn giao diện theo cách consumer sử dụng

| Giao diện | Phù hợp khi | Điều phải thiết kế thêm |
|---|---|---|
| Bảng hoặc view trong warehouse/lakehouse | BI, phân tích, truy vấn lặp lại trên dữ liệu lớn | Hạt, partition, quyền truy cập, chi phí truy vấn, ngữ nghĩa |
| Semantic model hoặc lớp chỉ số | Nhiều báo cáo cần cùng định nghĩa chỉ số | Công thức, chiều phân tích được phép, quy tắc cộng gộp |
| API | Ứng dụng cần truy cập theo khóa hoặc yêu cầu đồng bộ | Độ trễ phản hồi, lỗi, phân trang, hạn mức, tương thích phiên bản |
| Luồng sự kiện | Hệ thống cần phản ứng gần thời điểm nghiệp vụ | Khóa sự kiện, thứ tự, gửi lại, schema và cách consumer khôi phục |
| Tệp xuất có quản lý | Quy trình nhận tệp hoặc hệ thống đích không có kết nối khác | Đường dẫn, lịch xuất, phiên bản, mã hóa và hạn lưu |

Không nên đưa consumer của một ứng dụng giao dịch vào truy vấn quét toàn bộ lakehouse mỗi lần người dùng mở trang. Ngược lại, xây API chỉ để tải toàn bộ lịch sử phân tích có thể tạo thêm giới hạn và công sức không cần thiết.

### Batch hay streaming?

Hãy suy ngược từ thời điểm hành động:

- Cuộc họp sáng dùng số D-1: một pipeline batch trước 06:00 có thể đáp ứng tốt.
- Cảnh báo sự cố thanh toán cần phản ứng trong vài phút: có thể cần streaming hoặc micro-batch.
- Đối soát có kiểm tra đầy đủ nguồn: có thể cần kết quả chậm hơn nhưng đã xác nhận.

Streaming không loại bỏ việc xử lý bản ghi trùng, sự kiện đến muộn và đối chiếu. Nếu cần cả số nhanh và số đã xác nhận, hãy đặt tên rõ hai trạng thái và giải thích vì sao chúng có thể khác nhau. Không gọi cả hai là “số chính thức” mà không có quy tắc phân biệt.

## 6. Viết hợp đồng dữ liệu và tiêu chí nghiệm thu

Hợp đồng dữ liệu mô tả những gì producer công bố và consumer có thể dựa vào. Nó không chỉ là kiểu dữ liệu của cột. Cần có cả ngữ nghĩa, điều kiện sẵn sàng, thay đổi và trách nhiệm xử lý sự cố.

### 6.1 Bản thiết kế tối thiểu

Ví dụ dưới đây là tài liệu thiết kế minh họa, **không phải cú pháp cấu hình của một công cụ cụ thể**:

```yaml
product_id: store_daily_net_sales
version: 1
primary_consumer: quan_ly_van_hanh_vung
decision: chon_cua_hang_can_dieu_tra_bien_dong_ngay_truoc
grain: business_date x store_id x currency
business_timezone: Asia/Ho_Chi_Minh
currency_scope: VND
outputs:
  - curated.store_daily_net_sales_v1
  - catalog_page_with_examples
publication:
  target: D-1_available_by_06_00_local_time
  rolling_recompute_days: 7
  older_late_events: exception_queue_and_controlled_backfill
  failed_checks: keep_last_valid_publication_and_show_stale_state
ownership:
  business_definition: sales_operations_owner
  technical_operation: data_platform_team
  consumer_acceptance: regional_operations_representative
access:
  aggregate: approved_operations_roles
  event_drilldown: separately_authorized_roles
non_goals:
  - accounting_revenue_recognition
  - campaign_attribution
  - intraday_realtime_monitoring
```

Các vai trò trong ví dụ phải được thay bằng nhóm hoặc người có thể liên hệ thật khi triển khai. Tên đội trên giấy không thay thế lịch trực, kênh báo lỗi và quyền quyết định.

### 6.2 Schema công bố

| Trường | Ý nghĩa | Ràng buộc |
|---|---|---|
| `business_date` | Ngày nghiệp vụ của các sự kiện | Không null; theo múi giờ đã công bố |
| `store_id` | Mã cửa hàng ổn định | Không null; thuộc danh mục hợp lệ theo quy tắc thời gian đã chọn |
| `currency` | Tiền tệ | Chỉ `VND` trong v1 |
| `paid_amount_vnd` | Tổng thanh toán thành công | Số nguyên không âm |
| `refund_amount_vnd` | Tổng hoàn tiền thành công | Số nguyên không âm |
| `net_sales_vnd` | Hiệu của hai tổng trên | Có thể âm |
| `published_at` | Thời điểm công bố đầu ra hiện tại | Timestamp có quy ước múi giờ rõ ràng |
| `publication_id` | Mã lần công bố | Liên kết tới metadata và kết quả kiểm tra |

Một bảng trạng thái công bố riêng nên lưu ngày dữ liệu, phạm vi nguồn đã xác nhận, lần chạy, kết quả kiểm tra và trạng thái sẵn sàng. Chỉ nhìn `max(occurred_at)` không chứng minh rằng đã nhận đủ dữ liệu: phần còn thiếu có thể nằm ở giữa hoặc thuộc một nguồn khác.

### 6.3 Đổi “dữ liệu tốt” thành điều kiện đo được

| Mong muốn | Tiêu chí cụ thể của ví dụ |
|---|---|
| “Không trùng” | Mỗi khóa ngày × cửa hàng × tiền tệ xuất hiện đúng một lần |
| “Tính đúng” | `net_sales_vnd = paid_amount_vnd - refund_amount_vnd` trên từng dòng |
| “Không mất dữ liệu” | Tổng và số lượng sự kiện hợp lệ khớp với manifest nguồn cùng phạm vi và cutoff; mọi ngoại lệ đều có giải thích |
| “Đúng giờ” | Trong các ngày lịch của cửa sổ đo, tỷ lệ ngày D-1 sẵn sàng trước 06:00 đạt SLO đã thỏa thuận |
| “Dễ dùng” | Consumer hoàn thành được các truy vấn nghiệm thu mà không tự làm sạch hoặc giải thích lại chỉ số |
| “Truy vết được” | Từ một lần công bố có thể tìm đến model, run, dữ liệu đầu vào và phép kiểm tra liên quan |

Nếu chưa có manifest hoặc dấu hiệu hoàn tất nguồn đáng tin cậy, ghi rõ chưa chứng minh được tính đầy đủ. Đừng biến một kiểm tra “số lượng gần giống hôm qua” thành bằng chứng đầy đủ tuyệt đối.

### 6.4 Phân biệt SLI, SLO và SLA

- **SLI** là phép đo, ví dụ tỷ lệ ngày đã công bố D-1 trước 06:00.
- **SLO** là mục tiêu nội bộ hoặc mục tiêu phục vụ được thống nhất, ví dụ 99% ngày lịch trong cửa sổ 90 ngày.
- **SLA** là thỏa thuận dịch vụ có nghĩa vụ và cách xử lý khi không đạt. Không phải sản phẩm nội bộ nào cũng cần SLA.

Phải công bố cách tính mẫu số, múi giờ, ngày bảo trì, ngày thiếu dữ liệu nguồn và tình huống ngoại lệ. Trong ví dụ SLO 99% trên 90 ngày, một ngày trễ đã làm tỷ lệ còn 89/90, khoảng 98,89%, tức không đạt. Nếu đây là mức cam kết không thực tế, cần điều chỉnh bằng thảo luận với consumer, không âm thầm đổi mẫu số sau sự cố.

Thời điểm hoàn tất job không đủ để đo sẵn sàng: dữ liệu còn phải qua kiểm tra, được công bố và truy cập được bằng quyền của consumer.

## 7. Từ bản thiết kế tới pipeline Data Engineering

Kiến trúc triển khai có thể dùng warehouse hoặc lakehouse. Những trách nhiệm chính vẫn tương tự:

```text
Nguồn thanh toán + hoàn tiền + danh mục cửa hàng
                     |
          Thu thập, giữ dấu vết nguồn
                     |
       Chuẩn hóa và khử sự kiện trùng
                     |
    Phân loại hợp lệ / cách ly ngoại lệ
                     |
      Model ngày × cửa hàng × tiền tệ
                     |
      Kiểm tra + đối soát + điều kiện đủ
                     |
        Công bố phiên bản hợp lệ
                     |
     BI / SQL / tài liệu / consumer

Xuyên suốt: phân quyền, lineage, quan sát, chi phí và xử lý sự cố
```

### 7.1 Phân công vai trò công cụ

- **Spark** có thể xử lý dữ liệu nguồn lớn, chuẩn hóa sự kiện và ghi các lớp dữ liệu trên lakehouse. Không cần dùng Spark chỉ vì đây là một sản phẩm dữ liệu; quy mô và môi trường hiện có mới là cơ sở chọn.
- **dbt** có thể biểu diễn các bước biến đổi SQL, khai báo kiểm tra, tài liệu hóa model và thể hiện quan hệ phụ thuộc trong phần pipeline do dbt quản lý.
- **Bộ điều phối** quản lý lịch chạy, chờ nguồn, phụ thuộc, retry và backfill. Retry phải an toàn, không cộng thêm tiền mỗi lần chạy lại.
- **DataOps** đưa thay đổi qua kiểm soát phiên bản, kiểm thử, kiểm tra hợp đồng, triển khai và quan sát. Mục tiêu là thay đổi sản phẩm an toàn, không chỉ chạy pipeline tự động.
- **Catalog và lineage** giúp consumer tìm thấy đầu ra đúng và giúp đội vận hành xác định phạm vi ảnh hưởng khi nguồn hoặc model thay đổi.

Lineage ở mức model không tự động cho biết định nghĩa chỉ số hoặc giải thích từng dòng. Nếu cần điều tra chi tiết, phải thiết kế thêm khóa nguồn, metadata lần chạy và quyền truy cập dữ liệu gốc phù hợp.

### 7.2 Ví dụ tổng hợp SQL

Giả sử lớp chuẩn hóa `valid_sales_events` đã có các bảo đảm sau:

- Một dòng cho mỗi `event_id`, không có sự kiện trùng về nghiệp vụ.
- Chỉ chứa hai loại sự kiện hợp lệ đã nêu và tiền tệ VND.
- `business_date` đã được chuyển múi giờ đúng.
- `amount_vnd` là số nguyên dương; mã cửa hàng đã được xác minh.

Phép tổng hợp sau minh họa ngữ nghĩa, chưa phải một pipeline production hoàn chỉnh:

```sql
select
    business_date,
    store_id,
    currency,
    sum(case
        when event_type = 'payment_succeeded' then amount_vnd
        else 0
    end) as paid_amount_vnd,
    sum(case
        when event_type = 'refund_succeeded' then amount_vnd
        else 0
    end) as refund_amount_vnd,
    sum(case
        when event_type = 'payment_succeeded' then amount_vnd
        when event_type = 'refund_succeeded' then -amount_vnd
        else 0
    end) as net_sales_vnd
from valid_sales_events
group by business_date, store_id, currency;
```

Đầu ra truy vấn chỉ chứa nhóm có sự kiện. Nếu hợp đồng yêu cầu cả cửa hàng không phát sinh giao dịch, cần ghép với tập ngày và cửa hàng có hiệu lực rồi điền 0 **sau khi xác nhận đầy đủ nguồn**. Không thể đáp ứng yêu cầu này chỉ bằng `group by`.

Các quyết định không được giấu trong SQL:

- Gửi lại cùng `event_id` với cùng nội dung là trùng có thể loại. Cùng `event_id` nhưng khác số tiền là xung đột phải xử lý, không tùy tiện chọn một bản.
- Nếu nguồn cho phép sửa sự kiện, cần mô hình phiên bản hoặc bút toán điều chỉnh rõ ràng. Giả định “sự kiện bất biến” của ví dụ không còn đủ.
- Mapping cửa hàng theo hiện trạng có thể làm sai lịch sử sau khi cửa hàng đổi vùng. Cần chọn và công bố cách gắn thuộc tính theo thời điểm nghiệp vụ hoặc theo cơ cấu hiện tại.
- Cửa sổ tính lại bảy ngày cần thao tác ghi có khả năng thay thế kết quả của đúng phạm vi đó. Chỉ thêm dòng mới sẽ tạo trùng hoặc giữ số cũ.

### 7.3 Kiểm tra ở nhiều lớp

| Lớp | Kiểm tra minh họa | Hành động khi lỗi |
|---|---|---|
| Tiếp nhận | Đọc được định dạng, schema nguồn tương thích | Dừng hoặc cách ly phần nguồn bị lỗi |
| Sự kiện | `event_id` hợp lệ; số tiền dương; không có bản trùng xung đột | Cách ly, ghi nguyên nhân và báo chủ nguồn |
| Ngữ nghĩa | Loại sự kiện đúng phạm vi; cửa hàng hợp lệ | Điều tra mapping, không tự bỏ qua im lặng |
| Tổng hợp | Khóa duy nhất; công thức thuần đúng | Chặn công bố |
| Đối soát | Số lượng và số tiền khớp theo cùng cutoff | Chặn hoặc gắn trạng thái theo chính sách đã thống nhất |
| Giao diện | Consumer có quyền đọc; truy vấn nghiệm thu hoạt động | Chặn công bố hoặc rollback giao diện |

Các ngưỡng cảnh báo biến động như “doanh thu giảm hơn 30%” hữu ích để phát hiện bất thường nhưng không chứng minh dữ liệu sai. Một ngày doanh số giảm thật vẫn có thể hoàn toàn đúng. Tách kiểm tra ràng buộc chắc chắn khỏi cảnh báo thống kê cần điều tra.

### 7.4 Công bố an toàn và khôi phục

Một lần chạy nên tạo kết quả ứng viên, kiểm tra rồi mới chuyển consumer sang phiên bản hợp lệ. Cơ chế có thể là giao dịch, thay partition, đổi view hoặc cơ chế snapshot của nền tảng. Cần xác minh khả năng của công nghệ cụ thể, không giả định mọi thao tác ghi đều nguyên tử.

Khi thất bại:

1. Giữ đầu ra hợp lệ gần nhất nếu điều này an toàn cho use case.
2. Cho consumer thấy ngày dữ liệu và trạng thái cũ, tránh hiểu là số mới.
3. Báo người trực và người sở hữu nghiệp vụ theo mức ảnh hưởng.
4. Chạy lại hoặc backfill bằng thao tác có tính lặp an toàn.
5. Đối soát trước khi công bố lại và ghi nhận các ngày, chỉ số bị thay đổi.

Với một use case không được phép dùng số cũ, giao diện phải từ chối phục vụ hoặc trả trạng thái chưa sẵn sàng. “Luôn trả một con số” không phải lúc nào cũng là trải nghiệm tốt.

## 8. Quản trị được thiết kế cùng trải nghiệm consumer

### 8.1 Trách nhiệm phải tách được nhưng không đứt đoạn

| Trách nhiệm | Câu hỏi người chịu trách nhiệm phải trả lời |
|---|---|
| Chủ sở hữu nghiệp vụ | Chỉ số này nghĩa là gì và thay đổi định nghĩa có được chấp nhận không? |
| Chủ sở hữu kỹ thuật | Pipeline, hiệu năng, lịch công bố và khôi phục được vận hành thế nào? |
| Người quản lý ngữ nghĩa và metadata | Tài liệu, phân loại, glossary và quy tắc sử dụng có còn đúng không? |
| Đại diện consumer | Đầu ra có giúp hoàn thành công việc và đáp ứng tiêu chí nghiệm thu không? |

Ở một đội nhỏ, một người có thể đảm nhận nhiều vai trò. Điều quan trọng là mỗi quyết định có đầu mối rõ, không phải tạo thêm chức danh.

### 8.2 Cấp quyền theo nhu cầu, không theo sự tiện lợi

Consumer xem doanh thu theo cửa hàng thường không cần email, điện thoại hoặc địa chỉ của khách hàng. Loại dữ liệu không cần thiết ngay từ giao diện sản phẩm giúp giảm rủi ro và đơn giản hóa việc sử dụng.

Các lớp quyền có thể khác nhau:

- Quản lý vùng chỉ xem các cửa hàng thuộc phạm vi được giao.
- Chuyên viên được phép điều tra có quyền xem sự kiện chi tiết, nhưng không mặc nhiên được xem thông tin định danh.
- Tài khoản pipeline có quyền ghi cần thiết; tài khoản BI chỉ có quyền đọc đầu ra công bố.

Tài liệu sản phẩm cần nói rõ cách xin quyền, thời gian xử lý dự kiến, dữ liệu có thể xuất đi đâu và thời hạn lưu theo chính sách của tổ chức. Không đoán các nghĩa vụ pháp lý từ một ví dụ học tập.

### 8.3 Catalog phải giúp người dùng ra quyết định sử dụng

Trang giới thiệu sản phẩm nên có:

- Consumer, công việc được hỗ trợ và phần không được dùng cho.
- Định nghĩa hạt, khóa, chỉ số, múi giờ và đơn vị.
- Giao diện chính thức; truy vấn mẫu đã kiểm tra.
- Ngày dữ liệu hiện tại, trạng thái chất lượng và lịch công bố.
- Cách xin quyền, người liên hệ và kênh báo lỗi.
- Nguồn, lineage, chính sách sửa số lịch sử và thay đổi phiên bản.

Một tập hợp liên kết kỹ thuật không có các thông tin trên chỉ làm tăng số nơi consumer phải tìm kiếm.

## 9. Quản lý thay đổi như thay đổi một giao diện công khai

Một cột có thể giữ nguyên tên và kiểu nhưng đổi ý nghĩa. Ví dụ chuyển từ “hoàn tiền ở ngày hoàn” sang “điều chỉnh ngày mua gốc” là thay đổi ngữ nghĩa lớn, dù schema không đổi.

| Thay đổi | Nguy cơ với consumer | Cách xử lý |
|---|---|---|
| Thêm cột tùy chọn | Có thể ảnh hưởng consumer đọc `select *` hoặc schema cố định | Kiểm tra phụ thuộc, thông báo và kiểm thử tương thích |
| Đổi tên hoặc bỏ cột | Truy vấn, báo cáo có thể hỏng | Phiên bản mới hoặc giai đoạn chuyển đổi có hạn |
| Đổi đơn vị từ VND sang nghìn VND | Số liệu có thể sai mà truy vấn vẫn chạy | Trường hoặc phiên bản mới, không đổi âm thầm |
| Đổi quy tắc ngày hoàn tiền | Lịch sử và chỉ số thay đổi | Thống nhất nghiệp vụ, so sánh ảnh hưởng, di chuyển consumer |
| Sửa lỗi dữ liệu quá khứ | Báo cáo đã tải có thể không khớp bản mới | Ghi phạm vi sửa, lần công bố, cách đối chiếu và thông báo phù hợp |

Một quy trình thay đổi tốt gồm xác định consumer bị ảnh hưởng, kiểm tra truy vấn hoặc hợp đồng của họ, công bố phiên bản mới, hỗ trợ chuyển đổi và chỉ ngừng bản cũ khi đã xử lý phụ thuộc. Đừng duy trì vô hạn mọi phiên bản, nhưng cũng đừng coi “đã gửi thông báo” là bằng chứng mọi consumer đã chuyển xong.

## 10. Nghiệm thu và đo giá trị sau khi ra mắt

### 10.1 Nghiệm thu bằng tác vụ, không chỉ bằng pipeline xanh

Các bài kiểm tra chấp nhận của consumer trong ví dụ có thể là:

1. Lấy doanh thu thuần D-1 của mọi cửa hàng thuộc vùng mình.
2. Phân biệt cửa hàng không có giao dịch với ngày dữ liệu chưa sẵn sàng.
3. Chọn một cửa hàng có biến động và giải thích tổng tiền bằng các sự kiện đã được cấp quyền.
4. Nhận ra báo cáo đang dùng số cũ khi lần công bố mới bị lỗi.
5. Tìm được lý do một ngày quá khứ thay đổi sau backfill.

Nếu consumer phải xuất dữ liệu rồi tự xóa trùng để hoàn thành tác vụ thứ nhất, sản phẩm chưa đạt, ngay cả khi kiểm tra kỹ thuật đang xanh.

### 10.2 Kết hợp ba nhóm chỉ số

| Nhóm | Ví dụ | Cách diễn giải |
|---|---|---|
| Sử dụng | Consumer mục tiêu dùng đầu ra chính thức, tác vụ được hoàn thành | Không chỉ đếm lượt query vì job tự động cũng tạo nhiều query |
| Giá trị | Thời gian chuẩn bị báo cáo, thời gian điều tra chênh lệch, số lần tự sửa dữ liệu | So sánh với mức trước khi ra mắt; không quy mọi cải thiện cho sản phẩm |
| Độ tin cậy và chi phí | Đạt SLO, số lần sửa số, thời gian phục hồi, chi phí mỗi lần công bố | Dùng để cân bằng mức phục vụ và ngân sách |

Ví dụ mục tiêu thử nghiệm là giảm thời gian chuẩn bị báo cáo từ 45 phút xuống 10 phút mỗi buổi. Cần đo cùng loại công việc với consumer đại diện. Chỉ tăng lượt xem dashboard không chứng minh mục tiêu này đã đạt.

Thu phản hồi sau những lần sử dụng thật, đặc biệt là khi có dữ liệu đến muộn, sửa số hoặc sự cố. Những tình huống này thường bộc lộ lỗ hổng hợp đồng rõ hơn buổi demo với dữ liệu sạch.

## 11. Bài thực hành: thiết kế bản đầu cho quản lý vùng

### Đề bài và dữ kiện

Bạn thiết kế sản phẩm cho cuộc họp vận hành lúc 08:00 ngày 16/04. Các thời điểm trong bảng dưới đã được chuyển sang múi giờ Asia/Ho_Chi_Minh. Dữ liệu minh họa không chứa thông tin khách hàng.

Consumer cần số ngày 15/04 theo cửa hàng, sẵn sàng trước 06:00. Phạm vi là VND và định nghĩa doanh thu thuần vận hành đã nêu trong bài. Cửa hàng A, B, C đều hoạt động ngày 15/04. Hợp đồng yêu cầu hiển thị cả cửa hàng không phát sinh giao dịch sau khi xác nhận đủ nguồn.

| Bản ghi nhận | `event_id` | Cửa hàng | Loại sự kiện | Số tiền VND | Ngày xảy ra | Lúc pipeline nhận |
|---|---|---|---|---:|---|---|
| 1 | E01 | A | `payment_succeeded` | 1.200.000 | 15/04 | 15/04 10:01 |
| 2 | E02 | A | `payment_succeeded` | 800.000 | 15/04 | 15/04 15:02 |
| 3 | E02 | A | `payment_succeeded` | 800.000 | 15/04 | 15/04 15:05 |
| 4 | E03 | A | `refund_succeeded` | 300.000 | 15/04 | 16/04 05:10 |
| 5 | E04 | B | `payment_succeeded` | 500.000 | 15/04 | 15/04 12:00 |
| 6 | E05 | B | `refund_succeeded` | 700.000 | 15/04 | 15/04 18:00 |
| 7 | E06 | A | `refund_succeeded` | 100.000 | 14/04 | 16/04 05:15 |

Hai bản ghi E02 có cùng nội dung nghiệp vụ. Trước 05:30 ngày 16/04, các nguồn đã xác nhận đầy đủ dữ liệu của ngày 15/04 bằng manifest theo cửa hàng. Manifest ngày 15/04 xác nhận A có ba sự kiện duy nhất với tổng thanh toán 2.000.000 VND, tổng hoàn tiền 300.000 VND; B có hai sự kiện, tương ứng 500.000 VND và 700.000 VND; C không có sự kiện. Manifest cho ngày 14/04 đã được cập nhật để bao gồm E06. Không có ngoại lệ hoặc sự kiện liên quan nào khác trong phạm vi bài tập.

Các ngày 14/04 và 15/04 đều nằm trong cửa sổ tự động tính lại. Quyền của quản lý vùng chỉ bao gồm bảng tổng hợp, không gồm bảng sự kiện.

### Yêu cầu

1. Viết một câu nhu cầu với consumer, quyết định, thời hạn và tiêu chí thành công.
2. Xác định hạt, khóa, giao diện và phần ngoài phạm vi.
3. Tính đầu ra ngày 15/04 cho A, B, C.
4. Xác định E06 ảnh hưởng ngày nào và phải làm gì với bản công bố trước đó.
5. Đề xuất ít nhất bốn kiểm tra chặn công bố và một cách hiển thị khi quá 06:00 mà chưa công bố thành công.
6. Nêu vì sao không nên đưa bảng sự kiện trực tiếp cho quản lý vùng chỉ để họ tự đối chiếu.

### Tự đối chiếu

**Nhu cầu mẫu:** Trước cuộc họp 08:00, quản lý vùng cần số thuần vận hành D-1 theo từng cửa hàng để chọn nơi cần điều tra, với dữ liệu được xác nhận đầy đủ và truy cập được trước 06:00, không cần tự khử trùng.

Hạt là ngày nghiệp vụ × cửa hàng × tiền tệ, khóa gồm ba trường tương ứng. Một bảng tổng hợp và màn hình BI có trạng thái sẵn sàng đáp ứng use case. Kế toán, marketing và số realtime nằm ngoài phạm vi phiên bản này.

| Ngày | Cửa hàng | Thanh toán VND | Hoàn tiền VND | Thuần VND |
|---|---|---:|---:|---:|
| 15/04 | A | 2.000.000 | 300.000 | 1.700.000 |
| 15/04 | B | 500.000 | 700.000 | -200.000 |
| 15/04 | C | 0 | 0 | 0 |

- E02 chỉ tính một lần; tổng thuần ngày 15/04 là 1.500.000 VND.
- B âm là hợp lệ theo định nghĩa. Không ép thành 0 và không loại dòng B.
- C có thể hiện 0 vì đã có xác nhận đầy đủ nguồn và danh mục cửa hàng hoạt động.
- E06 làm giảm tổng thuần ngày 14/04 thêm 100.000 VND so với khi chưa nhận sự kiện; không thuộc ngày 15/04 hoặc ngày 16/04. Chưa có toàn bộ số ngày 14/04 nên không thể tính tổng cuối cùng của ngày đó từ bảng này.
- Cần tính lại ngày 14/04, đối soát manifest cập nhật và công bố phiên bản mới. Nếu consumer đã sử dụng số cũ, metadata và thông báo sửa số phải chỉ rõ phạm vi ảnh hưởng theo chính sách sản phẩm.

Các kiểm tra chặn công bố có thể gồm khóa tổng hợp duy nhất, không có sự kiện trùng xung đột, công thức thuần đúng, mapping cửa hàng hợp lệ, đối soát số lượng và tổng tiền với manifest cùng phạm vi, cùng kiểm tra quyền đọc thực tế. Kiểm tra tính đầy đủ phải xét mọi nguồn cần thiết, không chỉ nguồn đến sớm nhất.

Nếu lần chạy mới thất bại, giao diện có thể giữ lần công bố hợp lệ trước đó và hiện rõ “Dữ liệu ngày …, chưa có bản ngày 15/04 được xác nhận”. Không đổi nhãn thành ngày 15/04 trong khi vẫn hiển thị số cũ. Nếu chưa có bản hợp lệ nào, hiển thị trạng thái chưa sẵn sàng thay vì số 0.

Không tự mở quyền sự kiện cho quản lý vùng. Nhu cầu điều tra có thể được đáp ứng qua quy trình hỗ trợ hoặc một giao diện chi tiết đã phê duyệt với mức dữ liệu tối thiểu. Sự tiện lợi khi đối chiếu không thay thế quyết định phân quyền.

## 12. Checklist trước khi triển khai

- [ ] Có consumer chính và một công việc cụ thể, không chỉ tên dashboard.
- [ ] Đã thống nhất thời hạn hành động và mức độ trễ thật sự cần thiết.
- [ ] Hạt, khóa, chỉ số, đơn vị và múi giờ đều được mô tả bằng ví dụ.
- [ ] Đã phân biệt dữ liệu đến muộn, dữ liệu thiếu và giá trị bằng 0.
- [ ] Có giao diện phù hợp; consumer không cần đọc lớp dữ liệu thô để sử dụng bình thường.
- [ ] Có tiêu chí nghiệm thu, phép đo mức phục vụ và điều kiện chặn công bố.
- [ ] Có chính sách backfill, sửa số, snapshot và thay đổi phiên bản.
- [ ] Có người sở hữu nghiệp vụ, kỹ thuật và kênh xử lý sự cố thực tế.
- [ ] Quyền truy cập chỉ bao gồm dữ liệu cần thiết; đường truy vết được kiểm soát riêng.
- [ ] Có kế hoạch đo thời gian, công sức hoặc chất lượng quyết định được cải thiện.

Thiết kế tốt không kết thúc ở một bảng chạy đúng. Nó tạo ra một thỏa thuận có thể kiểm chứng giữa người tạo dữ liệu và người sử dụng: dữ liệu dùng để làm gì, khi nào có thể tin, cách sử dụng ra sao và ai xử lý khi thực tế khác với cam kết.
