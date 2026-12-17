# Thiết lập cảnh báo và quy trình điều tra khi chỉ số thay đổi bất thường

> **Trọng tâm bài học:** Chuyển biến động chỉ số thành quy tắc cảnh báo có người nhận, điều kiện dữ liệu và hành động điều tra rõ ràng. **Nguyên tắc cốt lõi:** Chỉ so sánh các cohort đủ chín và có thể đối chiếu; cảnh báo là tín hiệu cần kiểm chứng, không phải bằng chứng về nguyên nhân hay quyền tự động thay đổi sản phẩm.

## Mục tiêu học tập

- Viết một quy tắc cảnh báo có định nghĩa, đường cơ sở, ngưỡng, điều kiện dữ liệu và người xử lý rõ ràng.
- Phân biệt biến động ngẫu nhiên, thay đổi cơ cấu người dùng, lỗi đo lường và suy giảm trải nghiệm thật.
- Tính chênh lệch điểm phần trăm, chênh lệch tương đối và phân rã đóng góp của lưu lượng, tỷ lệ, cơ cấu nhóm.
- Điều tra theo trình tự, giảm tác động trước khi truy tìm đầy đủ nguyên nhân gốc.
- Khép lại sự cố bằng kiểm chứng phục hồi và thay đổi có thể theo dõi, thay vì chỉ tắt thông báo.

Một biểu đồ giảm mạnh chưa đủ để kết luận sản phẩm đang gặp sự cố. Lượng người dùng có thể đổi vì lịch nghỉ; tỷ lệ có thể giảm vì kênh thu hút mới; hệ thống ghi nhận có thể chậm; một bản phát hành cũng có thể thực sự chặn người dùng hoàn thành công việc. Người quản lý sản phẩm cần biết khi nào phải phản ứng, ai chịu trách nhiệm và bằng chứng nào đủ để quyết định.

Trong chương **Đo lường sản phẩm**, bài học này nối việc định nghĩa chỉ số với hành động vận hành. Mục tiêu là phát hiện sớm rủi ro đối với giá trị người dùng, kiểm chứng giả thuyết về nguyên nhân, điều chỉnh ra mắt hoặc lộ trình khi có căn cứ. Cảnh báo không thay thế nghiên cứu người dùng, phân tích định kỳ hay thử nghiệm sản phẩm.

## 1. Cảnh báo phải dẫn đến một quyết định

Cảnh báo là cơ chế chuyển một tín hiệu vượt điều kiện đã thống nhất thành việc cần người hoặc hệ thống xử lý. Một dashboard để quan sát có thể chứa nhiều chỉ số; danh mục cảnh báo cần ít hơn và có chọn lọc.

Trước khi thêm một cảnh báo, hãy trả lời bốn câu hỏi:

1. Người dùng hoặc mục tiêu sản phẩm nào bị ảnh hưởng nếu chỉ số đổi theo hướng này?
2. Cần biết sớm đến mức nào để còn can thiệp hữu ích?
3. Ai có trách nhiệm đọc và hành động trong khoảng thời gian đó?
4. Người đó sẽ làm gì khác đi khi nhận cảnh báo?

Nếu không có câu trả lời cho câu cuối, tín hiệu có thể phù hợp với bản tổng hợp hằng ngày hơn là thông báo khẩn. Ví dụ, retention sau 30 ngày hữu ích cho định hướng sản phẩm, nhưng không thể dùng cohort vừa đăng ký hôm nay để phát hiện suy giảm retention 30 ngày ngay lập tức.

### Chọn các lớp tín hiệu bổ sung cho nhau

| Lớp tín hiệu | Ví dụ | Mục đích | Điều cần tránh |
|---|---|---|---|
| Kết quả giá trị người dùng | Tỷ lệ đặt lịch thành công, số nhóm hoàn thành công việc cốt lõi | Phát hiện giá trị thực nhận suy giảm | Chỉ nhìn số lượt mở ứng dụng |
| Tín hiệu sớm | Tỷ lệ lỗi ở bước xác nhận, thời gian chờ ở bước quan trọng | Phát hiện nhanh trước khi kết quả cuối đủ dữ liệu | Coi mọi lỗi kỹ thuật đều có tác động như nhau |
| Chỉ số bảo vệ | Hủy lịch, hoàn tiền, yêu cầu hỗ trợ sau khi ra mắt | Phát hiện việc tăng một chỉ số nhưng gây hại ở nơi khác | Tối ưu chuyển đổi và bỏ qua chất lượng đầu ra |
| Sức khỏe dữ liệu | Độ trễ sự kiện, tỷ lệ thiếu mã phiên, mức đối soát với hệ thống nghiệp vụ | Xác định có thể tin phép đo hay không | Thay dữ liệu chưa đến bằng số 0 |

Một chỉ số tổng thể không bảo vệ được mọi nhóm. Chẳng hạn, tỷ lệ thành công chung có thể ổn trong khi người dùng dùng công nghệ hỗ trợ không thể hoàn tất biểu mẫu. Chọn thêm các phân khúc quan trọng theo rủi ro và khả năng xử lý, không tự động tạo cảnh báo cho mọi tổ hợp thuộc tính.

## 2. Chốt hợp đồng chỉ số trước khi đặt ngưỡng

Cùng tên “tỷ lệ thành công” có thể chỉ những phép đo khác nhau. Mỗi cảnh báo cần tham chiếu tới một định nghĩa duy nhất, có phiên bản và chủ sở hữu.

Một hợp đồng chỉ số tối thiểu gồm:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Chỉ số phản ánh phần giá trị nào của sản phẩm? |
| Đơn vị phân tích | Người dùng, tài khoản, phiên, yêu cầu hay giao dịch? |
| Tử số và mẫu số | Thế nào là đủ điều kiện? Thế nào là thành công? |
| Quy tắc nhận diện | Ghép người dùng trước và sau đăng nhập ra sao? Khử trùng thế nào? |
| Cửa sổ kết quả | Thành công cần xảy ra trong bao lâu sau khi bắt đầu? |
| Thời gian | Dùng thời điểm hành vi hay thời điểm nhận dữ liệu? Múi giờ nào? |
| Độ hoàn chỉnh | Khi nào cohort đủ chín? Chấp nhận sự kiện đến muộn đến mức nào? |
| Bộ lọc | Loại tài khoản kiểm thử, nội bộ, bot theo quy tắc nào? |
| Nguồn đối soát | Nguồn nào xác nhận hành vi nghiệp vụ thực sự xảy ra? |
| Chủ sở hữu | Ai chịu trách nhiệm định nghĩa, dữ liệu và phản ứng khi có cảnh báo? |

### Ví dụ định nghĩa có thể kiểm tra

Với sản phẩm đặt lịch giả định, định nghĩa:

> Tỷ lệ xác nhận lịch trong 30 phút là số người dùng duy nhất bắt đầu xác nhận lịch trong cửa sổ và có ít nhất một lịch được hệ thống nghiệp vụ xác nhận trong 30 phút kể từ lần bắt đầu đầu tiên của họ trong cửa sổ đó, chia cho số người dùng duy nhất bắt đầu xác nhận lịch hợp lệ trong cùng cửa sổ.

Các quy tắc kèm theo:

- Mỗi người dùng chỉ đóng góp tối đa một đơn vị vào tử số và mẫu số của mỗi cửa sổ; nhiều lần thử trong cửa sổ không làm tăng mẫu số.
- Tử số luôn là tập con của mẫu số. Không lấy mọi lịch được xác nhận hôm nay chia cho mọi người bắt đầu hôm nay nếu hai nhóm không được ghép đúng.
- Lần thử thất bại vẫn nằm trong mẫu số. Không loại lỗi sau khi chúng xảy ra vì việc đó sẽ che giấu suy giảm.
- Loại tài khoản kiểm thử theo danh sách đã xác định trước, không theo kết quả tốt hay xấu.
- Dùng thời điểm hành vi để xếp cohort; thời điểm nhận dữ liệu dùng để theo dõi độ trễ.
- Chỉ đánh giá cửa sổ khi người bắt đầu cuối cùng đã có đủ 30 phút quan sát và dữ liệu đã qua khoảng chờ đến muộn được cấu hình.

Nếu cho phép một người xuất hiện ở nhiều cửa sổ, tổng số người theo ngày phải được khử trùng lại theo định nghĩa ngày. Không cộng cơ học số người duy nhất của từng cửa sổ rồi gọi đó là số người duy nhất cả ngày.

Mẫu số bằng 0 có nghĩa là tỷ lệ không xác định. Mẫu số chưa đủ lớn có nghĩa là chưa đủ bằng chứng theo quy tắc hiện tại. Cả hai đều khác với tỷ lệ thành công bằng 0%.

## 3. Chọn đường cơ sở phù hợp

Đường cơ sở là mức tham chiếu để đánh giá hiện tại, không nhất thiết là con số hôm qua. Chọn sai mức tham chiếu sẽ tạo ra nhiều báo động giả dù phép tính đúng.

### Các cách so sánh thường dùng

| Cách tham chiếu | Khi có ích | Hạn chế |
|---|---|---|
| Cửa sổ ngay trước đó | Phát hiện thay đổi nhanh khi lưu lượng khá ổn định | Dễ nhầm chu kỳ ngày đêm thành sự cố |
| Cùng khung giờ, cùng thứ ở các tuần trước | Sản phẩm có mùa vụ theo tuần | Cần xử lý ngày nghỉ, chiến dịch, thay đổi sản phẩm |
| Trung vị của các kỳ tương đồng | Muốn giảm ảnh hưởng của một vài kỳ quá cao hoặc thấp | Có thể phản ứng chậm khi sản phẩm chuyển sang trạng thái mới |
| Mức mục tiêu hoặc giới hạn kinh doanh | Có mức tối thiểu cần bảo vệ bất kể lịch sử | Mục tiêu không tự phản ánh độ dao động tự nhiên |
| Dự báo có khoảng biến động | Có đủ lịch sử và nguồn lực duy trì mô hình | Phải kiểm tra chất lượng dự báo, đặc biệt khi cơ cấu hoặc mùa vụ đổi |

Với tỷ lệ, phân biệt hai cách tổng hợp:

- **Gộp số đếm:** tổng thành công chia tổng đủ điều kiện. Kỳ có nhiều người dùng đóng góp trọng số lớn hơn.
- **Trung vị tỷ lệ từng kỳ:** thể hiện kỳ điển hình trong nhóm kỳ tham chiếu, không bằng tỷ lệ gộp trong mọi trường hợp.

Không thay đổi qua lại hai cách mà vẫn giữ nguyên tên và ngưỡng cảnh báo. Khi dùng trung bình tỷ lệ, cần nêu rõ trọng số, nếu không một kỳ chỉ có vài người dùng có thể ảnh hưởng ngang với một kỳ có hàng nghìn người.

### Xử lý mùa vụ và thay đổi cấu trúc

Trước khi đưa một kỳ vào đường cơ sở, ghi nhận:

- Ngày nghỉ, đợt khuyến mại hoặc lịch đóng cửa của đối tác.
- Sự cố dữ liệu và sự cố sản phẩm đã biết.
- Thay đổi định nghĩa chỉ số hoặc phiên bản theo dõi sự kiện.
- Thay đổi lớn về thị trường, kênh thu hút, gói sản phẩm hoặc chính sách.

Không tự động xóa mọi kỳ “xấu” để có đường cơ sở đẹp. Việc loại kỳ cần lý do và dấu vết. Ngược lại, một sự cố kéo dài không được âm thầm trở thành mức bình thường mới chỉ vì bộ tính đường cơ sở liên tục học từ dữ liệu gần nhất.

Với sản phẩm mới chưa có lịch sử, có thể bắt đầu bằng giới hạn rủi ro nghiệp vụ và các lỗi trực tiếp ở hành trình cốt lõi. Gắn nhãn ngưỡng là tạm thời, nêu ai sẽ hiệu chỉnh và vào thời điểm nào. Không giả vờ có mức “bình thường” đáng tin cậy khi dữ liệu còn thiếu.

## 4. Thiết kế điều kiện kích hoạt

Một cảnh báo hữu ích thường kết hợp **độ lệch**, **quy mô**, **độ bền** và **độ tin cậy dữ liệu**.

### 4.1. Độ lệch tuyệt đối và tương đối

Với tỷ lệ tham chiếu \(r_0\) và tỷ lệ hiện tại \(r_1\):

\[
\Delta_{pp} = 100(r_1-r_0)
\]

\[
\Delta_{rel} = \frac{r_1-r_0}{r_0}\times 100\%, \quad r_0>0
\]

Nếu tỷ lệ giảm từ 35% xuống 25%:

- Thay đổi tuyệt đối là **giảm 10 điểm phần trăm**.
- Thay đổi tương đối là **giảm khoảng 28,6%** so với mức tham chiếu.

Hai cách nói không thay thế cho nhau. Với tỷ lệ rất thấp, thay đổi tương đối lớn có thể vẫn chỉ liên quan đến vài trường hợp. Nếu mức tham chiếu bằng 0, không tính phần trăm thay đổi bằng cách chia cho 0; dùng số lượng hoặc ngưỡng tuyệt đối thích hợp.

### 4.2. Quy mô và mẫu số tối thiểu

Tỷ lệ giảm từ 50% xuống 0% có thể là chuyện của một vài người hoặc hàng nghìn người. Thông báo cần luôn đi cùng tử số, mẫu số và ước lượng phạm vi tác động.

Mẫu số tối thiểu giúp giảm nhiễu nhưng không phải giấy chứng nhận có ý nghĩa thống kê. Chọn nó dựa trên tỷ lệ nền, độ biến động, mức suy giảm đáng quan tâm và chi phí bỏ sót. Với phân khúc ít người dùng, có thể gom cửa sổ dài hơn hoặc dùng quy tắc phù hợp khác thay vì hạ tùy tiện mẫu số.

Một lỗi nghiêm trọng có tác động rõ ràng, như người dùng bị mất dữ liệu, có thể cần xử lý ngay cả khi mẫu nhỏ. Không dùng quy tắc mẫu số của cảnh báo tỷ lệ để trì hoãn mọi loại sự cố.

### 4.3. Độ bền theo thời gian

Các cách giảm cảnh báo vì một điểm dữ liệu ngẫu nhiên:

- Yêu cầu vi phạm ở hai cửa sổ liên tiếp.
- Yêu cầu vi phạm ở một số kỳ trong vài kỳ gần nhất.
- Dùng cửa sổ dài hơn nếu hành trình vốn ít lưu lượng.
- Kết hợp độ lệch chỉ số với tín hiệu độc lập như lỗi xác nhận tăng.

Cửa sổ cuốn chồng lấn có thể chứa phần lớn cùng một dữ liệu. Ba lần kiểm tra liên tiếp của cửa sổ 60 phút, cách nhau 5 phút, không phải ba lần xác nhận độc lập. Khi diễn giải độ bền và độ chắc chắn, phải tính đến sự chồng lấn đó.

### 4.4. Dải biến động thống kê

Có thể dùng độ lệch so với mức điển hình hoặc khoảng dự báo thay vì một ngưỡng cố định. Với dữ liệu ít bị chi phối bởi ngoại lệ, trung bình và độ lệch chuẩn có thể hữu ích. Với dữ liệu có các điểm đột biến, trung vị và độ lệch tuyệt đối trung vị là những lựa chọn để cân nhắc.

Tuy nhiên:

- Một dải dựa trên độ lệch chuẩn không tự bảo đảm xác suất báo động giả nếu phân phối, mùa vụ hoặc tương quan thời gian không phù hợp với giả định.
- Dải ước lượng từ lịch sử quá ngắn có thể không ổn định.
- Khi mức dao động lịch sử bằng 0 hoặc gần 0, cần quy tắc dự phòng thay vì phép chia không xác định.
- Kiểm tra nhiều chỉ số và nhiều phân khúc làm tăng khả năng thấy ít nhất một điểm bất thường chỉ do ngẫu nhiên.

Vì vậy, dùng tín hiệu thống kê cùng mức tác động thực tế và khả năng hành động. Nếu cần kết luận nhân quả hoặc đánh giá một thử nghiệm, dùng thiết kế phân tích phù hợp riêng; cảnh báo không phải kết quả thử nghiệm.

### 4.5. Điều kiện đóng và chống lặp

Ngưỡng đóng nên khác ngưỡng mở khi cần tránh trạng thái bật rồi tắt liên tục. Ví dụ minh họa: mở khi giảm ít nhất 5 điểm phần trăm; chỉ phục hồi khi mức giảm dưới 2 điểm phần trăm trong hai cửa sổ đủ dữ liệu.

Đây là cơ chế trễ trạng thái, thường gọi là **hysteresis**. Ngoài ra, cần:

- Gộp các lần kích hoạt của cùng một sự cố vào một hồ sơ thay vì gửi như sự cố mới.
- Giới hạn việc gửi lại, nhưng vẫn chuyển cấp nếu chưa có người nhận trách nhiệm.
- Cho phép cảnh báo mới nếu tác động tăng mạnh hoặc mở rộng, dù đang trong thời gian hạn chế gửi lặp.
- Khi tạm tắt, ghi lý do, người chịu trách nhiệm và thời điểm hết hạn.

## 5. Đặc tả một quy tắc có thể triển khai

Ví dụ dưới đây là cấu hình mô tả cho sản phẩm giả định, không phải cú pháp của một công cụ cụ thể. Các con số và thời gian phản ứng chỉ để học cách thiết kế, không phải ngưỡng áp dụng chung.

```yaml
id: booking_confirmation_rate_drop
metric: confirmation_within_30_minutes
metric_definition_version: 1
entity: unique_user_per_window
direction: decrease
cohort_window: 30_minutes_non_overlapping
timezone: Asia/Ho_Chi_Minh
outcome_observation: 30_minutes_after_first_start
accepted_event_lateness: 10_minutes
baseline:
  periods: same_weekday_same_half_hour_previous_4_weeks
  aggregation: pooled_successes_divided_by_pooled_eligible_users
  exclusions: documented_invalid_or_incomparable_periods
trigger:
  minimum_current_denominator_per_window: 300
  minimum_baseline_denominator_per_window: 1200
  minimum_drop_percentage_points: 5
  minimum_relative_drop_percent: 20
  persistence: 2_consecutive_eligible_windows
  require_data_health_pass: true
recovery:
  maximum_drop_percentage_points_exclusive: 2
  persistence: 2_consecutive_eligible_windows
routing:
  first_owner: product_operations_on_call
  backup: engineering_on_call
  data_owner: analytics_owner
  runbook: booking_confirmation_investigation
```

**Cách hiểu:** Hai điều kiện độ lệch phải cùng đúng trong từng cửa sổ. Hai cửa sổ phải liên tiếp và đều đủ điều kiện. Một cửa sổ thiếu dữ liệu không được coi là “bình thường” để tự đóng cảnh báo, cũng không được âm thầm bỏ qua rồi nối hai cửa sổ xa nhau thành liên tiếp.

Một cohort bắt đầu trong khoảng 09:00 đến trước 09:30 chỉ hoàn tất quan sát kết quả lúc 10:00; với khoảng chờ đến muộn 10 phút, lần đánh giá đủ điều kiện sớm nhất là 10:10. Hai cửa sổ bắt đầu 09:00–09:30 và 09:30–10:00 có thể cùng đủ điều kiện lúc 10:40. Độ trễ này là cái giá của định nghĩa “thành công trong 30 phút”, không phải phản hồi thời gian thực.

Nếu cần phát hiện nhanh hơn, bổ sung cảnh báo lỗi xác nhận hoặc thời gian chờ. Đừng bỏ cửa sổ quan sát rồi so một cohort chưa chín với lịch sử đã hoàn tất.

Khi dữ liệu không đạt điều kiện sức khỏe, phát cảnh báo chất lượng dữ liệu và ghi trạng thái chỉ số kinh doanh là chưa xác định. Đồng thời kiểm tra tín hiệu nghiệp vụ độc lập nếu có rủi ro người dùng đang bị ảnh hưởng. “Dữ liệu chưa đáng tin” không có nghĩa là “sản phẩm chắc chắn ổn”.

## 6. Quy định người xử lý và mức độ ảnh hưởng

Phân loại mức độ dựa trên ảnh hưởng đến người dùng, tốc độ lan rộng, khả năng tiếp tục hành trình và tính đảo ngược. Không chỉ dựa vào phần trăm giảm.

| Mức minh họa | Dấu hiệu | Cách xử lý dự kiến |
|---|---|---|
| Khẩn cấp | Hành trình cốt lõi bị chặn diện rộng; nguy cơ mất dữ liệu hoặc sai giao dịch | Gọi người trực, chỉ định người điều phối, ưu tiên giảm tác động |
| Cao | Một phân khúc đáng kể bị giảm chất lượng; có phương án thay thế hạn chế | Nhận trách nhiệm theo thời gian phản ứng đã thống nhất, điều tra và cân nhắc dừng mở rộng phát hành |
| Theo dõi | Độ lệch nhỏ, chưa xác nhận tác động hoặc mẫu còn ít | Xác minh trong hàng đợi phân tích, tránh đánh thức cả nhóm |

Thời gian phản ứng phải phù hợp với giờ hoạt động và năng lực trực thực tế. Một thông báo phát ban đêm không có người nhận trách nhiệm không tạo thành cơ chế bảo vệ chỉ vì nó được gắn nhãn khẩn cấp.

### Trách nhiệm cần tách rõ

- **Người nhận đầu tiên:** xác nhận đã tiếp nhận, mở hồ sơ và xác định có cần chuyển cấp hay không.
- **Người điều phối:** giữ bức tranh chung, phân công, ghi quyết định, tránh các nhóm cùng thay đổi hệ thống mà không biết nhau.
- **Người phụ trách dữ liệu:** kiểm tra định nghĩa, pipeline, độ trễ và đối soát phép đo.
- **Người phụ trách kỹ thuật:** kiểm tra bản phát hành, lỗi dịch vụ và tính an toàn của biện pháp giảm tác động.
- **Người phụ trách sản phẩm:** làm rõ hành trình, phân khúc, quy mô giá trị bị ảnh hưởng và đánh đổi khi dừng hoặc tiếp tục ra mắt.
- **Người phụ trách cập nhật:** giữ thông tin nhất quán cho các bên liên quan theo quy trình được phép.

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng không được để vai trò quan trọng vô chủ. Ghi rõ ai có quyền tạm dừng rollout, tắt tính năng hoặc hoàn tác. Với thay đổi khó đảo ngược, cần điều kiện phê duyệt riêng; cảnh báo tự nó không trao quyền thực hiện mọi hành động.

## 7. Nội dung thông báo phải đủ để bắt đầu điều tra

Một cảnh báo hữu ích nên có:

- Tên chỉ số, hướng biến động và mức độ dự kiến.
- Khoảng thời gian hành vi, múi giờ, thời điểm dữ liệu được xác nhận đủ.
- Giá trị hiện tại, tham chiếu, chênh lệch điểm phần trăm và tương đối nếu phù hợp.
- Tử số, mẫu số, quy tắc nào bị vi phạm và đã kéo dài bao lâu.
- Tình trạng dữ liệu, định nghĩa chỉ số và phân khúc nổi bật nếu đã biết.
- Liên kết tới biểu đồ hoặc truy vấn có sẵn bộ lọc đúng, hồ sơ sự cố và hướng dẫn xử lý.
- Người nhận trách nhiệm, đường chuyển cấp và thời điểm cập nhật tiếp theo.

Không đưa email, số điện thoại, nội dung giao dịch hoặc định danh cá nhân thô vào kênh cảnh báo chung. Dùng số liệu tổng hợp; hồ sơ chi tiết chỉ mở cho người có quyền và khi thật sự cần điều tra.

Ví dụ thông báo nội bộ cho tình huống sẽ phân tích ở phần sau:

```text
[CẦN ĐIỀU TRA] Tỷ lệ xác nhận lịch giảm
Cohort: 09:00–10:00, Asia/Ho_Chi_Minh
Kết quả quan sát trong 30 phút; dữ liệu kiểm tra lúc 10:40.
Hiện tại: 285/1.140 = 25,0%.
Tham chiếu cùng khung giờ/thứ: 35,0%.
Thay đổi: -10 điểm phần trăm; -28,6% tương đối.
Hai cửa sổ 30 phút liên tiếp đều vượt ngưỡng đã cấu hình.
Dữ liệu: đủ điều kiện; đối soát nghiệp vụ cần xác nhận trong điều tra.
Phân khúc đáng kiểm tra: Android, đặc biệt phiên bản mới.
Người nhận đầu tiên: người trực vận hành sản phẩm.
Bước đầu: nhận trách nhiệm, xác minh tác động, kiểm tra rollout và dữ liệu.
Mở hồ sơ sự cố và dùng hướng dẫn điều tra xác nhận lịch.
```

Nếu chưa kiểm tra phân khúc hoặc chưa xác nhận hai cửa sổ, bỏ các kết luận đó khỏi thông báo. Không dùng văn bản mẫu để biến điều chưa biết thành sự thật.

## 8. Quy trình điều tra theo giả thuyết

Sơ đồ sau phân biệt đường đánh giá chỉ số với đường kiểm tra dữ liệu. Tín hiệu trực tiếp về mất dữ liệu hoặc giao dịch sai vẫn phải đi theo quy trình khẩn đã được phê duyệt, không chờ đường cảnh báo tỷ lệ hoàn tất.

```mermaid
flowchart TD
    A["Cohort và hợp đồng chỉ số đã chốt"] --> B{"Đủ chín, đủ mẫu và dữ liệu hợp lệ?"}
    B -->|Không| C["Ghi chưa xác định hoặc chưa đủ mẫu"]
    C --> D["Chuyển chủ dữ liệu nếu lỗi; kiểm tra nguồn nghiệp vụ"]
    D --> A
    B -->|Có| E{"Đủ độ lệch và số cửa sổ liên tiếp?"}
    E -->|Không| F["Tiếp tục theo dõi; không tự đóng hồ sơ đang mở"]
    F --> A
    E -->|Có| G["Gộp hồ sơ và giao người nhận trách nhiệm"]
    G --> H["Xác minh tác động, phân khúc và giả thuyết"]
    H --> I["Người có thẩm quyền giảm tác động an toàn"]
    I --> J{"Cohort mới và chỉ số bảo vệ đã phục hồi?"}
    J -->|Chưa| H
    J -->|Đạt| K["Ghi bằng chứng, đóng hồ sơ và giao việc ngăn tái diễn"]
```

### Bước 1: Tiếp nhận và đánh giá tác động ban đầu

Ghi thời điểm cảnh báo, khoảng thời gian bị ảnh hưởng, ai đang điều phối và thông tin đã biết. Kiểm tra xem đã có sự cố cùng nguyên nhân hay chưa để tránh điều tra song song không cần thiết.

Trả lời nhanh:

- Người dùng không làm được việc gì?
- Có còn cách thay thế không?
- Phạm vi ảnh hưởng đang tăng hay đã ổn định?
- Có rủi ro mất dữ liệu, xác nhận trùng hoặc tác động khó đảo ngược không?

Nếu bằng chứng hiện có cho thấy tác động nghiêm trọng, triển khai biện pháp giảm tác động đã được cho phép song song với điều tra. Không đợi phân tích nguyên nhân gốc hoàn chỉnh mới bảo vệ người dùng.

### Bước 2: Xác minh phép đo

Kiểm tra theo thứ tự giúp loại nhanh lỗi đo lường:

1. Cửa sổ đã đủ thời gian quan sát chưa? Có dùng đúng múi giờ không?
2. Sự kiện có đến muộn, bị mất, bị lặp hoặc đổi tên không?
3. Định danh người dùng và phép ghép tử số với mẫu số có thay đổi không?
4. Bộ lọc bot, nội bộ, nền tảng hoặc thị trường có bị sửa không?
5. Truy vấn, mô hình dữ liệu hoặc dashboard có vừa đổi phiên bản không?
6. Có thể đối soát với nguồn nghiệp vụ độc lập hoặc một mẫu hồ sơ được phép truy cập không?

Hai dashboard dùng cùng một bảng lỗi không phải hai nguồn xác nhận độc lập. Khi phát hiện lỗi dữ liệu, ghi rõ phần nào chưa biết về trải nghiệm thật; tiếp tục xác minh bằng nguồn thích hợp nếu rủi ro vẫn còn.

### Bước 3: Tách số lượng và tỷ lệ

Với số lượt thành công \(S=N\times r\), trong đó \(N\) là số đơn vị đủ điều kiện và \(r\) là tỷ lệ thành công, số thành công có thể giảm vì lưu lượng giảm, vì tỷ lệ giảm hoặc vì cả hai.

Một cách phân rã chính xác là:

\[
S_1-S_0=(N_1-N_0)r_0+N_1(r_1-r_0)
\]

- Hạng thứ nhất mô tả thay đổi do quy mô tại tỷ lệ tham chiếu.
- Hạng thứ hai mô tả thay đổi do tỷ lệ tại quy mô hiện tại.

Đây là phân rã mô tả, không chứng minh các yếu tố là nguyên nhân độc lập. Với số liệu tham chiếu tổng hợp nhiều kỳ, phải chuẩn hóa về cùng độ dài cửa sổ trước khi so số đếm.

### Bước 4: Khoanh vùng thời điểm và phân khúc

Tìm cửa sổ đầu tiên có dấu hiệu thay đổi, rồi chia theo các chiều gắn với giả thuyết:

- Nền tảng, phiên bản ứng dụng, trình duyệt.
- Thị trường, múi giờ, ngôn ngữ.
- Người mới và người quay lại.
- Kênh thu hút, chiến dịch, loại tài khoản.
- Nhóm thử nghiệm, cấu hình tính năng, đối tác cung cấp dịch vụ.
- Từng bước của hành trình thay vì chỉ kết quả cuối.

Luôn xem cả tỷ lệ và số người bị ảnh hưởng. Một phân khúc giảm rất sâu nhưng chỉ có vài quan sát cần cách diễn giải khác với một phân khúc lớn giảm vừa phải. Việc chia nhiều chiều để tìm điểm xấu dễ tạo kết quả ngẫu nhiên; ghi rõ phân tích nào được định trước, phân tích nào là thăm dò và cần xác nhận thêm.

### Bước 5: Đối chiếu thay đổi và kiểm chứng giả thuyết

Đặt biểu đồ bên cạnh lịch phát hành, thay đổi cấu hình, chiến dịch, sự cố đối tác và thay đổi dữ liệu. Hai việc xảy ra gần nhau là đầu mối, chưa phải quan hệ nhân quả.

Dùng bảng giả thuyết để chống việc cả nhóm bám vào lời giải đầu tiên:

| Giả thuyết | Bằng chứng cần tìm | Bằng chứng làm giả thuyết yếu đi |
|---|---|---|
| Pipeline chậm | Độ trễ tăng, nguồn nghiệp vụ vẫn bình thường | Nguồn nghiệp vụ cũng ghi nhận giảm ở cùng nhóm |
| Lưu lượng mới ít phù hợp | Tỷ trọng kênh mới tăng, tỷ lệ trong từng kênh ổn định | Cùng một kênh và cohort vẫn giảm mạnh |
| Bản phát hành gây lỗi | Giảm ở phiên bản mới, có lỗi tương ứng và tái hiện được | Nhóm chưa nhận bản mới giảm tương tự, thời điểm không khớp |
| Đối tác gián đoạn | Lỗi tập trung ở đối tác, tín hiệu đối soát phù hợp | Các đối tác khác và nhóm không dùng đối tác cũng giảm giống nhau |

Ưu tiên phép kiểm tra có giá trị phân biệt cao và ít rủi ro. Không thay đổi nhiều yếu tố cùng lúc nếu không cần cho việc giảm tác động, vì sẽ khó biết yếu tố nào liên quan đến phục hồi.

### Bước 6: Giảm tác động và theo dõi

Tùy quyền hạn và tính an toàn, các lựa chọn có thể gồm dừng mở rộng rollout, hoàn tác thay đổi, tắt nhánh tính năng hoặc chuyển sang luồng thay thế. Cân nhắc việc hoàn tác có tương thích dữ liệu hiện tại và có gây xác nhận trùng hay không.

Ghi lại:

- Hành động, thời điểm, người quyết định và nhóm bị tác động.
- Kết quả mong đợi nếu giả thuyết đúng.
- Chỉ số bảo vệ cần theo dõi sau can thiệp.
- Điều kiện đảo ngược biện pháp giảm tác động hoặc chuyển sang phương án khác.

Không xem “đồ thị xanh trở lại” là đủ. Kiểm tra người dùng thực sự hoàn thành công việc, dữ liệu đã theo kịp và các chỉ số bảo vệ không xấu đi.

## 9. Sản phẩm mẫu: tỷ lệ xác nhận lịch giảm sau phát hành

Toàn bộ dữ liệu trong phần này là giả định dùng cho học tập. Không có dữ liệu thực hành bên ngoài cần tải thêm.

### 9.1. Dữ kiện và kiểm tra kích hoạt

Sản phẩm dùng định nghĩa ở phần 2 và quy tắc ở phần 5. Các kỳ tham chiếu tương đồng có tỷ lệ 35%. Giả sử bốn tuần tham chiếu hợp lệ đều có 600 người bắt đầu trong mỗi cửa sổ 30 phút, với 210 người thành công. Như vậy, mẫu số tham chiếu gộp của mỗi khung nửa giờ là 2.400, đạt mức tối thiểu 1.200.

Trong mỗi ngày tham chiếu và ngày đang xét, giả sử mỗi người chỉ xuất hiện ở một trong hai cửa sổ và được gán đúng một nền tảng. Vì vậy, riêng ca này có thể cộng số người giữa hai cửa sổ để phân tích tổng 60 phút. Khi gộp nhiều tuần, số đếm thể hiện các quan sát người dùng theo cửa sổ, không khẳng định đó là số người duy nhất xuyên suốt bốn tuần.

Trong ngày đang xét, sau khi đủ thời gian quan sát và chờ dữ liệu:

| Cửa sổ bắt đầu | Người đủ điều kiện | Thành công | Tỷ lệ hiện tại | Tham chiếu | Mức giảm |
|---|---:|---:|---:|---:|---:|
| 09:00–09:30 | 570 | 142 | 24,91% | 35,00% | 10,09 điểm phần trăm |
| 09:30–10:00 | 570 | 143 | 25,09% | 35,00% | 9,91 điểm phần trăm |
| Tổng 60 phút | 1.140 | 285 | 25,00% | 35,00% | 10,00 điểm phần trăm |

Mỗi cửa sổ có mẫu số trên 300, mức giảm trên 5 điểm phần trăm và mức giảm tương đối trên 20%. Hai cửa sổ liên tiếp đáp ứng điều kiện; kiểm tra độ hoàn chỉnh dữ liệu đạt. Cảnh báo đủ điều kiện lúc 10:40 theo giả định độ trễ đã nêu.

Số 1.200 người và 420 thành công là **mức tương đương một giờ tham chiếu**, không phải tổng số đếm của cả bốn tuần. Tổng bốn giờ tham chiếu tương ứng là 4.800 quan sát người dùng theo cửa sổ và 1.680 quan sát thành công. Tỷ lệ gộp vẫn bằng 35%.

### 9.2. Tách tác động lưu lượng và tỷ lệ

So với mức tương đương một giờ tham chiếu:

- Thành công giảm từ 420 xuống 285, tức giảm 135.
- Quy mô giảm từ 1.200 xuống 1.140, tức giảm 60 người.
- Nếu tỷ lệ vẫn là 35%, 1.140 người tương ứng 399 thành công.
- Phần thay đổi gắn với quy mô là \((1.140-1.200)\times35\%=-21\).
- Phần thay đổi gắn với tỷ lệ là \(1.140\times(25\%-35\%)=-114\).
- Tổng: \(-21-114=-135\), khớp số thành công giảm.

Con số 114 là phần thiếu hụt so với kịch bản tỷ lệ giữ ở 35% tại quy mô hiện tại. Nó chưa chứng minh có đúng 114 người thất bại vì một lỗi cụ thể, và chưa thể quy đổi thành thiệt hại doanh thu nếu chưa có mô hình và dữ kiện thích hợp.

### 9.3. Phân khúc để khoanh vùng

Sau khi xác nhận phép đo khớp với hệ thống nghiệp vụ, nhóm có bảng sau:

| Nền tảng | Đủ điều kiện tham chiếu, tương đương một giờ | Thành công tham chiếu | Đủ điều kiện hiện tại | Thành công hiện tại | Tỷ lệ hiện tại |
|---|---:|---:|---:|---:|---:|
| Android | 600 | 210 | 600 | 96 | 16,00% |
| iOS | 400 | 140 | 360 | 126 | 35,00% |
| Web | 200 | 70 | 180 | 63 | 35,00% |
| Tổng | 1.200 | 420 | 1.140 | 285 | 25,00% |

Tỷ lệ tham chiếu của từng nền tảng đều là 35%. Tại quy mô Android hiện tại, mức tham chiếu tương ứng 210 thành công, nhưng thực tế chỉ có 96, chênh 114. iOS và Web giữ tỷ lệ tham chiếu; phần giảm số thành công ở hai nền tảng đó đến từ lưu lượng giảm.

Chia Android theo phiên bản hiện tại:

| Nhóm Android | Đủ điều kiện | Thành công | Tỷ lệ |
|---|---:|---:|---:|
| Phiên bản mới | 500 | 60 | 12,00% |
| Phiên bản cũ | 100 | 36 | 36,00% |
| Tổng Android | 600 | 96 | 16,00% |

Bảng này giúp ưu tiên kiểm tra bản mới. Tuy nhiên, người nhận bản mới có thể khác người còn dùng bản cũ. Không được lấy chênh lệch 12% và 36% làm ước lượng nhân quả của bản phát hành nếu không kiểm soát được cách phân nhóm.

### 9.4. Diễn giải và hành động hợp lý

Giả sử nhóm tiếp tục tìm thấy lỗi xác nhận tập trung ở phiên bản mới, tái hiện được lỗi và đối soát cho thấy không có lịch được xác nhận ngầm. Quy trình cho phép tạm dừng rollout và tắt thay đổi liên quan; người có thẩm quyền thực hiện biện pháp đó.

Cần theo dõi các cohort mới sau can thiệp, đủ thời gian quan sát, cùng chỉ số lỗi và xác nhận trùng. Với ứng dụng đã cài trên thiết bị, dừng rollout chỉ ngăn thêm người nhận phiên bản, không tự sửa thiết bị đã nhận. Nếu chỉ nhóm bị ảnh hưởng tiếp tục lỗi, phải có biện pháp khắc phục phù hợp cho chính nhóm đó.

Việc tỷ lệ phục hồi sau khi tắt thay đổi là bằng chứng bổ sung cho giả thuyết, nhưng hồ sơ nguyên nhân vẫn cần giải thích cơ chế, phạm vi và điều kiện xảy ra lỗi. Không kết luận “nguyên nhân là bản phát hành” rồi bỏ qua vì sao kiểm thử và canh gác ra mắt đã không phát hiện.

### 9.5. Đầu ra hoàn chỉnh: quyết định vận hành và tiêu chí nghiệm thu

Kết hợp cấu hình ở phần 5, thông báo ở phần 7 và bảng số liệu của ca này thành hồ sơ quyết định sau. Đây là sản phẩm bàn giao cho nhóm vận hành, không phải lệnh tự động hoàn tác.

| Trạng thái / bằng chứng đầu vào | Quyết định và trách nhiệm | Bằng chứng cần lưu / điều kiện bước tiếp |
|---|---|---|
| Lúc 10:40, hai cohort đã chín; 142/570 và 143/570; tham chiếu 35%; sức khỏe dữ liệu đạt | Người trực vận hành mở một hồ sơ cho hai cửa sổ, xác nhận tiếp nhận; người phụ trách dữ liệu đối soát nghiệp vụ | Lưu phiên bản định nghĩa, thời gian cohort, tử/mẫu số và phép kiểm ngưỡng của từng cửa sổ; chưa ghi nguyên nhân là bản mới |
| Đối soát khớp; Android 96/600; bản mới 60/500; lỗi được tái hiện và không có xác nhận ngầm | Người phụ trách kỹ thuật đề nghị biện pháp an toàn; người có thẩm quyền tạm dừng rollout và tắt thay đổi theo quy trình đã cho phép | Ghi phạm vi, thời điểm can thiệp và cách bảo vệ thiết bị đã nhận bản mới; theo dõi lỗi và xác nhận trùng |
| Sau can thiệp, chưa có đủ hai cohort mới đủ chín hoặc phân khúc bản mới vẫn lỗi | Giữ hồ sơ mở; tiếp tục giảm tác động cho chính nhóm bị ảnh hưởng | Không dùng số tổng hồi phục hoặc việc dừng rollout làm bằng chứng mọi người dùng đã được sửa |
| Hai cohort mới hợp lệ đều giảm dưới 2 điểm phần trăm so với tham chiếu; nhóm từng lỗi được xác minh phục hồi; chỉ số bảo vệ đạt | Người điều phối ghi phục hồi, chốt hồ sơ tác động và giao việc phòng ngừa có chủ sở hữu | Lưu kết quả từng cohort, đối soát và tiêu chí bảo vệ; nếu nguyên nhân chưa đủ bằng chứng, giữ việc điều tra nguyên nhân riêng |
| **Ngoại lệ:** nguồn sự kiện trễ, không còn đối soát được sau khi hồ sơ đã mở | Gắn trạng thái phép đo chưa xác định, chuyển chủ dữ liệu; tiếp tục kiểm tra tác động bằng nguồn nghiệp vụ được phép | Không điền 0 và không đóng hồ sơ; chỉ đánh giá lại sau khi dữ liệu đủ, không nối hai cửa sổ xa nhau thành liên tiếp |

Ba quyết định thiết kế đáng chú ý:

1. **Dùng từng cohort để kích hoạt, dùng tổng giờ để mô tả tác động.** Tổng 285/1.140 giúp giao tiếp, nhưng không được thay hai phép kiểm ngưỡng bằng một trung bình có thể che một cửa sổ bình thường.
2. **Tách quan sát, giả thuyết và quyền can thiệp.** Nhóm Android bản mới là ưu tiên điều tra; chỉ sau đối soát và tái hiện mới có thêm bằng chứng về cơ chế. Người sở hữu cảnh báo không mặc nhiên có quyền hoàn tác.
3. **Đóng bằng dữ liệu mới và phân khúc cũ bị lỗi.** Cách này tránh để cohort trước can thiệp hoặc người dùng chưa được khắc phục làm sai kết luận phục hồi. Chỉ số bảo vệ phát hiện việc sửa chuyển đổi nhưng gây xác nhận trùng.

Các tiêu chí Given–When–Then để kiểm thử hồ sơ và quy tắc:

- **Cho trước** hai cửa sổ của ca này đã đủ dữ liệu và chưa có hồ sơ, **khi** bộ đánh giá chạy lúc 10:40, **thì** tạo đúng một hồ sơ với hai cửa sổ vi phạm, người nhận đầu tiên và mức giảm tương đối khoảng 28,6% của tổng giờ.
- **Cho trước** hồ sơ đang mở và cohort kế tiếp bị trễ dữ liệu, **khi** chạy đánh giá, **thì** ghi chưa xác định và yêu cầu kiểm tra dữ liệu, không tự ghi phục hồi và không tạo hồ sơ kinh doanh trùng.
- **Cho trước** sau can thiệp có một cohort hợp lệ giảm 1 điểm phần trăm, **khi** kiểm tra điều kiện đóng, **thì** hồ sơ vẫn mở vì chưa đủ hai cohort liên tiếp; chỉ đóng sau khi đủ điều kiện phục hồi và kiểm tra nhóm từng bị ảnh hưởng.

## 10. Đừng nhầm thay đổi cơ cấu với suy giảm trong từng nhóm

Một sản phẩm có thể giảm tỷ lệ tổng dù tỷ lệ của từng nhóm không đổi, chỉ vì tỷ trọng nhóm có tỷ lệ thấp tăng. Cũng có thể tỷ lệ tổng ổn định nhờ một nhóm tốt hơn che mất sự suy giảm của nhóm khác.

Với các phân khúc loại trừ nhau và bao phủ toàn bộ tập quan sát, gọi \(w_{s,t}\) là tỷ trọng mẫu số của nhóm \(s\) tại kỳ \(t\), \(r_{s,t}\) là tỷ lệ của nhóm đó:

\[
r_t=\sum_s w_{s,t}r_{s,t}
\]

Có thể phân rã:

\[
r_1-r_0=
\sum_s w_{s,1}(r_{s,1}-r_{s,0})
+
\sum_s (w_{s,1}-w_{s,0})r_{s,0}
\]

- Thành phần đầu mô tả thay đổi tỷ lệ trong từng nhóm, với trọng số hiện tại.
- Thành phần sau mô tả thay đổi cơ cấu, giữ tỷ lệ của từng nhóm ở mức tham chiếu.

Đây là một cách quy ước phân rã; cách chọn trọng số khác có thể phân bổ phần đóng góp khác. Nó không tự chứng minh nguyên nhân.

Trong ca đặt lịch, mọi nhóm tham chiếu đều có tỷ lệ 35%, nên phần thay đổi cơ cấu bằng 0. Android giảm từ 35% xuống 16%, chiếm \(600/1.140\) mẫu số hiện tại. Đóng góp mô tả của thay đổi tỷ lệ Android là:

\[
\frac{600}{1.140}\times(16\%-35\%)=-10\text{ điểm phần trăm}
\]

Kết quả khớp với tỷ lệ tổng giảm từ 35% xuống 25%. Nếu có nhóm mới không có tỷ lệ tham chiếu, không điền tùy tiện bằng 0; cần báo riêng hoặc chọn cách so sánh có giả định được nêu rõ.

## 11. Khép lại sự cố và cải tiến hệ thống cảnh báo

### Điều kiện đóng hồ sơ

Chỉ đóng khi có bằng chứng phù hợp với mức độ sự cố:

- Các cohort đủ chín sau can thiệp đạt điều kiện phục hồi đã thống nhất.
- Nguồn nghiệp vụ và phép đo đã được đối soát; phần dữ liệu thiếu hoặc sửa lại được ghi rõ.
- Tín hiệu lỗi và chỉ số bảo vệ không cho thấy tác động vẫn tiếp diễn.
- Phân khúc từng bị ảnh hưởng đã được kiểm tra riêng, không chỉ nhìn số tổng.
- Phần việc còn lại có người phụ trách và mốc theo dõi, không bị mất khi cảnh báo tự hết.

Dữ liệu bị mất trong quá khứ có thể không khôi phục được. Khi đó, giữ chú thích chất lượng dữ liệu và phạm vi không thể kết luận; không sửa đồ thị thành số ước đoán mà không ghi nhãn.

### Mẫu hồ sơ điều tra ngắn

```text
Tên sự cố:
Người điều phối / người nhận đầu tiên:
Chỉ số và phiên bản định nghĩa:
Khoảng thời gian ảnh hưởng / múi giờ:
Nhóm người dùng và hành trình bị ảnh hưởng:

Điều đã xác nhận:
Điều còn chưa biết:
Dữ liệu / truy vấn / phiên bản phân tích dùng để kiểm tra:
Giả thuyết đã kiểm tra và kết quả:

Dòng thời gian phát hiện, tiếp nhận, can thiệp, phục hồi:
Hành động giảm tác động, người quyết định, rủi ro đã cân nhắc:
Bằng chứng phục hồi và chỉ số bảo vệ:
Nguyên nhân gốc và yếu tố góp phần, nếu đã xác minh:

Việc ngăn tái diễn / người phụ trách / thời hạn / cách nghiệm thu:
Thay đổi cảnh báo hoặc quy trình ra mắt:
Giới hạn dữ liệu và điều không thể kết luận:
```

Tách việc khôi phục dịch vụ khỏi việc hoàn thành phân tích nguyên nhân. Có thể hết tác động trước khi hiểu đầy đủ nguyên nhân, nhưng phần điều tra còn lại phải có chủ sở hữu.

### Đánh giá chất lượng cảnh báo

Định kỳ xem lại:

- **Thời gian phát hiện:** từ lúc tác động có thể quan sát được đến lúc cảnh báo. Ghi riêng độ trễ chờ cohort chín, độ trễ dữ liệu và độ trễ chạy quy tắc.
- **Thời gian tiếp nhận:** từ lúc gửi đến khi có người chịu trách nhiệm.
- **Thời gian giảm tác động:** từ lúc xác nhận vấn đề đến khi hành động làm giảm ảnh hưởng.
- **Tỷ lệ tín hiệu hữu ích:** trong các hồ sơ cảnh báo đã rà soát, bao nhiêu hồ sơ cần hành động có ý nghĩa. Quy định rõ “hữu ích” trước khi tính.
- **Sự cố bị bỏ sót:** các sự cố tìm thấy qua hỗ trợ, người dùng hoặc kiểm tra thủ công mà cảnh báo không phát hiện. Không thể biết đầy đủ mọi sự cố bị bỏ sót chỉ bằng nhật ký cảnh báo.
- **Khối lượng nhiễu:** số lần gửi lặp, cảnh báo không có người nhận, thời gian tạm tắt và thời gian điều tra không tạo quyết định.

Gộp các thông báo của cùng một sự cố trước khi đánh giá, nếu không một sự cố gửi lại hàng chục lần có thể làm sai cách hiểu về chất lượng cảnh báo.

Trước khi bật quy tắc mới, phát lại trên lịch sử có đánh dấu các sự cố đã biết. Dùng giai đoạn theo dõi im lặng để xem nó sẽ báo gì, rồi kiểm tra trên kỳ dữ liệu chưa dùng để chỉnh ngưỡng. Lịch sử đã biết không bảo đảm bắt được mọi kiểu lỗi tương lai, nhưng giúp tránh nhiều quy tắc rõ ràng quá nhạy hoặc quá chậm.

Đừng nâng ngưỡng chỉ để bớt phiền. Trước hết kiểm tra định nghĩa, mùa vụ, phân khúc, gộp sự cố và đường gửi. Ngược lại, nếu một lỗi quan trọng chỉ được phát hiện qua phản ánh người dùng, xem lại chỗ trống của tín hiệu hoặc quy trình nhận trách nhiệm, không chỉ thêm một đường biểu đồ nữa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo động vì số lịch giảm nhưng không xem tử số, mẫu số | Lưu lượng giảm có thể bị hiểu nhầm là chất lượng hành trình giảm | Hiển thị cả số đếm và tỷ lệ; phân rã thay đổi theo quy mô và tỷ lệ như phần 9.2 trước khi nhận định |
| So cohort mới quan sát 12 giờ với kết quả 24 giờ của lịch sử | Kết quả chưa kịp xuất hiện tạo suy giảm giả | Chờ người vào cohort cuối cùng đủ 24 giờ và qua điều kiện dữ liệu; dùng tín hiệu lỗi riêng nếu cần biết sớm |
| Coi dữ liệu thiếu hoặc mẫu số 0 là tỷ lệ 0% | Mất dữ liệu bị diễn giải thành thất bại người dùng, hoặc bị dùng sai để đóng cảnh báo | Hiển thị chưa xác định, báo chủ dữ liệu khi nguồn trễ; chỉ ghi 0% khi mẫu số dương hợp lệ và tử số thật sự bằng 0 |
| Chỉ dùng phần trăm thay đổi tương đối ở nhóm rất nhỏ | Vài trường hợp có thể tạo thông báo lớn nhưng không đủ căn cứ | Kết hợp điểm phần trăm, tử/mẫu số, quy mô tác động và đường xử lý riêng cho lỗi nghiêm trọng ít mẫu |
| Chia hàng trăm phân khúc rồi tin điểm xấu nhất | Nhiễu khi thăm dò nhiều nhóm dễ bị coi là nguyên nhân | Ưu tiên phân khúc theo rủi ro, ghi nhãn thăm dò, đối soát và xác nhận bằng dữ liệu hoặc cơ chế độc lập |
| Gán nguyên nhân cho lần phát hành gần nhất chỉ vì trùng thời điểm | Nhóm dễ sửa sai chỗ hoặc bỏ qua đối tác và lỗi phép đo | Ghi giả thuyết có thể bác bỏ; so nhóm chưa nhận thay đổi, đối chiếu lỗi và tái hiện trước khi chốt cơ chế |
| Đóng cảnh báo khi số tổng hồi phục | Cơ cấu thay đổi có thể che nhóm nhỏ vẫn lỗi | Kiểm tra cohort mới đủ chín, đúng phân khúc từng lỗi và chỉ số bảo vệ, không chỉ biểu đồ tổng |
| Bật cảnh báo mà không có chủ sở hữu và quyền xử lý | Tín hiệu bị bỏ quên hoặc nhiều người can thiệp xung đột | Chỉ định người nhận, dự phòng, người điều phối, quyền can thiệp và diễn tập đường chuyển cấp trước khi bật |
| Tắt vĩnh viễn cảnh báo ồn mà không có việc sửa | Mất lớp bảo vệ âm thầm, sự cố sau đó dễ bị bỏ sót | Tạm tắt có hạn, ghi lý do, giao người sửa quy tắc và kiểm thử lại trước khi bật |

## Bài thực hành

Các bài dưới đây dùng dữ liệu giả định độc lập; không cộng các cohort hoặc áp dụng ngưỡng của bài này cho bài khác. Trình tự đi từ tính toán cơ bản đến xử lý dữ liệu biên, thiết kế nghiệm thu và điều tra tổng hợp.

### Bài 1 — Tính độ lệch và quyết định kích hoạt

Một luồng tạo hồ sơ có tham chiếu 1.000/4.000 người thành công. Cửa sổ hiện tại đã chín, đủ dữ liệu, có 60/400 người thành công. Quy tắc yêu cầu mẫu số hiện tại ít nhất 300, tham chiếu ít nhất 1.200, giảm ít nhất 5 điểm phần trăm **và** ít nhất 20% tương đối trong **hai cửa sổ liền nhau**. Đây là cửa sổ hợp lệ đầu tiên; chưa có sự cố đang mở và chưa có tín hiệu nghiêm trọng khác.

**Đầu ra:** Tính hai tỷ lệ, hai mức thay đổi; lập kết quả đạt/không đạt của từng điều kiện; kết luận mở cảnh báo hay chỉ ghi một cửa sổ vi phạm, kèm lý do.

### Bài 2 — Không biến khoảng trống dữ liệu thành sự phục hồi

Một quy tắc yêu cầu hai cửa sổ liền kề, mỗi cửa sổ đủ chín, dữ liệu đạt, mẫu số ít nhất 300; tham chiếu hợp lệ luôn là 35% với mẫu số 2.400 mỗi khung tương ứng. Mỗi cửa sổ phải giảm ít nhất 5 điểm phần trăm và 20% tương đối. Chưa có hồ sơ đang mở.

| Cửa sổ liên tiếp | Tử số / mẫu số quan sát | Trạng thái |
|---|---:|---|
| W1 | 100/400 | Đủ chín, dữ liệu đạt |
| W2 | 0/0 | Đủ chín, đối soát xác nhận không có người bắt đầu |
| W3 | 96/400 | Đủ chín nhưng nguồn sự kiện trễ, chưa đối soát được kết quả |
| W4 | 104/400 | Đủ chín, dữ liệu đạt |

**Đầu ra:** Gán nhãn đánh giá cho từng cửa sổ, nêu có được nối W1 với W4 để mở cảnh báo không, và viết cách xử lý W2/W3. Nêu thêm phải làm gì nếu một hồ sơ đã mở từ trước W1 mà W3 trở nên chưa xác định.

### Bài 3 — Thiết kế nghiệm thu mở, gộp và đóng cảnh báo

Chỉ số kích hoạt ngày có tham chiếu hợp lệ 40%, mẫu số tham chiếu 800 cho từng ngày tương ứng. Định nghĩa yêu cầu đủ 24 giờ quan sát cho mọi đơn vị trong cohort và dữ liệu đã được xác nhận đủ. Ngưỡng mở: mẫu số hiện tại ít nhất 100, tham chiếu ít nhất 800, giảm ít nhất 8 điểm phần trăm và 20% tương đối trong hai ngày liền kề. Ngưỡng phục hồi: giảm **dưới** 2 điểm phần trăm trong hai ngày liền kề hợp lệ; phân khúc từng lỗi và các chỉ số bảo vệ phải được xác nhận ổn.

Mỗi lần đánh giá dưới đây diễn ra sau khi cohort ngày tương ứng đủ chín, dữ liệu đạt; chưa có hồ sơ trước D1. Không có hồ sơ đóng xen giữa các lần đánh giá. Kết quả là D1: 60/200, D2: 64/200, D3: 74/200, D4: 78/200, D5: 80/200. Đến D5 đã xác minh nhóm từng lỗi và chỉ số bảo vệ đều đạt. Người trực sản phẩm nhận trước, người trực kỹ thuật dự phòng; quyền can thiệp thuộc người điều phối theo quy trình đã duyệt.

**Đầu ra:** Lập bảng tỷ lệ, mức giảm và trạng thái hồ sơ D1–D5; chỉ ra lúc mở, lúc đủ điều kiện đóng. Viết ít nhất ba tiêu chí Given–When–Then cho trường hợp bằng ngưỡng mở, chạy đánh giá lặp của cùng sự cố và dữ liệu bị thiếu trong khi hồ sơ đang mở. Nêu người nhận và giới hạn quyền của bộ cảnh báo.

### Bài 4 — Điều tra tổng hợp và ảnh hưởng của cơ cấu nhóm

Bạn phụ trách một sản phẩm cộng tác nhóm. Chỉ số cần bảo vệ là tỷ lệ nhóm mới tạo dự án đầu tiên và mời thành công ít nhất một đồng đội trong 24 giờ kể từ lúc tạo nhóm. Mỗi nhóm được tính một lần theo thời điểm tạo nhóm. Đây là dữ liệu giả định độc lập với ca đặt lịch ở trên.

Dữ kiện:

- Cohort gồm các nhóm được tạo vào thứ Hai, theo cùng múi giờ đã thống nhất.
- Tham chiếu cùng thứ của bốn tuần trước: 800 nhóm, 320 nhóm hoàn thành đủ hai hành động trong 24 giờ.
- Cohort thứ Hai tuần này: 200 nhóm mới tạo. Sau 12 giờ kể từ lúc nhóm cuối cùng của cohort được tạo, có 50 nhóm đã hoàn thành.
- Lần kiểm tra tiếp theo diễn ra khi nhóm cuối cùng đã qua đủ 24 giờ và nguồn dữ liệu được xác nhận đầy đủ: có 60/200 nhóm hoàn thành.
- Nhóm miễn phí hiện tại: 160 nhóm, 40 hoàn thành. Nhóm trả phí hiện tại: 40 nhóm, 20 hoàn thành.
- Trong tham chiếu: miễn phí 400 nhóm, 120 hoàn thành; trả phí 400 nhóm, 200 hoàn thành.
- Chưa có bằng chứng về thay đổi phát hành hoặc lỗi dữ liệu.

Hãy làm bốn việc:

1. Viết định nghĩa chỉ số và chỉ ra lần kiểm tra nào chưa đủ điều kiện so sánh.
2. Tính mức thay đổi sau khi cohort chín, đồng thời kiểm tra vai trò của cơ cấu nhóm.
3. Đề xuất một quy tắc cảnh báo sơ bộ và cách xử lý khi mẫu ít. Nêu rõ thông số nào cần hiệu chỉnh thay vì coi là chuẩn chung.
4. Viết ba bước điều tra đầu tiên, tách bằng chứng khỏi giả thuyết và không kết luận nguyên nhân chỉ từ bảng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Tham chiếu 25%; hiện tại 15%; thay đổi -10 điểm phần trăm và -40% tương đối. Mẫu hiện tại 400 ≥ 300, tham chiếu 4.000 ≥ 1.200; cả hai độ lệch đều đạt, dữ liệu đủ. Chưa mở cảnh báo theo quy tắc vì chỉ có một cửa sổ vi phạm; cần ghi nhận và chờ cửa sổ liền kề đủ điều kiện. Không được coi việc qua ngưỡng độ lệch là đã qua ngưỡng độ bền.

**Bài 2.** W1 = 25%, giảm 10 điểm phần trăm, tương đối khoảng 28,6%: vi phạm một cửa sổ. W2 không có tỷ lệ vì mẫu số 0, đồng thời không đạt mẫu tối thiểu: ghi không có lưu lượng, không điền 0%. W3 chưa xác định dù tỷ số sơ bộ là 24%: giao chủ dữ liệu kiểm tra độ trễ và nguồn nghiệp vụ, không dùng số đó làm kết quả cảnh báo. W4 = 26%, giảm 9 điểm phần trăm, tương đối khoảng 25,7%: vi phạm một cửa sổ. Không mở cảnh báo từ W1 và W4 vì chúng không liền kề. Nếu hồ sơ đã mở, W3 không phải bằng chứng phục hồi; giữ hồ sơ, gắn trạng thái phép đo chưa xác định và kiểm tra tác động thực bằng nguồn độc lập được phép truy cập. W2 có thể cần đường theo dõi lưu lượng riêng nếu việc không có người bắt đầu là bất thường, chứ không được sửa nghĩa của tỷ lệ.

**Bài 3.** Tất cả mẫu số hợp lệ; diễn tiến hồ sơ là:

| Ngày | Tỷ lệ | Mức giảm điểm phần trăm | Mức giảm tương đối | Trạng thái sau đánh giá |
|---|---:|---:|---:|---|
| D1 | 30% | 10 | 25% | Vi phạm lần 1, chưa mở |
| D2 | 32% | 8 | 20% | Vi phạm lần 2 liên tiếp, mở hồ sơ |
| D3 | 37% | 3 | 7,5% | Không còn qua ngưỡng mở nhưng chưa đạt phục hồi, hồ sơ vẫn mở |
| D4 | 39% | 1 | 2,5% | Đạt phục hồi lần 1, hồ sơ vẫn mở |
| D5 | 40% | 0 | 0% | Đạt phục hồi lần 2, kiểm tra bổ sung đạt nên đóng |

- **Cho trước** D1 đã vi phạm, D2 đủ dữ liệu và giảm đúng 8 điểm phần trăm, đúng 20%, **khi** đánh giá D2, **thì** mở hồ sơ vì hai ngưỡng mở đều bao gồm dấu bằng. Đây là kiểm tra biên tránh triển khai sai thành lớn hơn nghiêm ngặt.
- **Cho trước** hồ sơ D2 đang mở, **khi** cùng kết quả D2 được đánh giá lại, **thì** cập nhật đúng hồ sơ, không tạo hồ sơ trùng hoặc tính lần chạy lặp là cohort thứ ba; chuyển cấp nếu chưa có người nhận theo quy trình, không im lặng chỉ vì chống gửi lặp.
- **Cho trước** hồ sơ đang mở và một ngày tiếp theo bị thiếu dữ liệu, **khi** đánh giá, **thì** ghi chưa xác định, chuyển người phụ trách dữ liệu và không đóng; chuỗi hai ngày phục hồi phải là hai ngày liền kề hợp lệ. Trường hợp giảm đúng 2 điểm phần trăm cũng chưa đạt ngưỡng đóng vì yêu cầu là dưới 2.

Người trực sản phẩm nhận đầu tiên, kỹ thuật dự phòng. Bộ cảnh báo chỉ tạo/gộp hồ sơ và định tuyến; không tự tắt tính năng hay hoàn tác nếu chưa có quyền tương ứng. Tách các quyền này giúp một ngưỡng sai không tự tạo thay đổi ngoài ý muốn.

**Bài 4.** Có thể đối chiếu bốn phần như sau.

**Định nghĩa chỉ số:** Tử số là số nhóm trong cohort đã tạo dự án đầu tiên và mời thành công ít nhất một đồng đội trong 24 giờ từ lúc tạo nhóm; mẫu số là mọi nhóm mới hợp lệ của cùng cohort thứ Hai. Ghép hai hành động theo cùng mã nhóm, khử trùng một nhóm một lần, loại nhóm thử nghiệm theo quy tắc định trước và ghi rõ múi giờ/nguồn xác nhận lời mời thành công. Cách định nghĩa này tránh lấy hành động của nhóm khác vào tử số.

**Thời gian quan sát:** Kiểm tra sau 12 giờ kể từ khi nhóm cuối cùng được tạo chưa bảo đảm mọi nhóm có đủ 24 giờ. Không được so trực tiếp 50/200 với tỷ lệ tham chiếu đã chín. Cần thời điểm đủ 24 giờ cho toàn cohort cộng điều kiện dữ liệu hoàn chỉnh.

**Tỷ lệ tổng:** Tham chiếu \(320/800=40\%\). Hiện tại đủ dữ liệu \(60/200=30\%\), giảm 10 điểm phần trăm, tương đối giảm 25%.

**Cơ cấu:** Tham chiếu có 50% nhóm miễn phí và 50% trả phí; hiện tại là 80% và 20%. Tỷ lệ từng nhóm tham chiếu là 30% và 50%; hiện tại là 25% và 50%.

Nếu giữ tỷ lệ tham chiếu nhưng dùng cơ cấu hiện tại, tỷ lệ sẽ là:

\[
80\%\times30\%+20\%\times50\%=34\%
\]

Theo cách phân rã dùng trọng số hiện tại, thay đổi cơ cấu đóng góp -6 điểm phần trăm và thay đổi tỷ lệ trong nhóm đóng góp -4 điểm phần trăm. Tổng là -10 điểm phần trăm. Đây là mô tả số liệu; chưa giải thích vì sao cơ cấu hoặc tỷ lệ nhóm miễn phí thay đổi.

**Quy tắc sơ bộ:** Có thể theo dõi cohort ngày đã chín, so cùng thứ, yêu cầu cả mức giảm tuyệt đối lẫn tương đối, kiểm tra độ đầy đủ và mẫu số trước khi mở hồ sơ. Các ngưỡng cụ thể, số kỳ kéo dài và mức phản ứng phải được thử lại trên lịch sử. Với chỉ một cohort đã chín, có thể mở việc xác minh theo mức rủi ro; không tuyên bố đã đáp ứng điều kiện “hai cohort liên tiếp” nếu chưa có cohort thứ hai. Lỗi nghiêm trọng trực tiếp ở luồng mời đồng đội cần đường cảnh báo sớm riêng.

Một phương án cụ thể để đem thử trên lịch sử: mỗi cohort ngày so với tỷ lệ gộp của cùng thứ trong bốn tuần hợp lệ trước đó; yêu cầu mẫu số hiện tại ≥ 100, tham chiếu ≥ 600, giảm ≥ 8 điểm phần trăm và ≥ 20% tương đối trong hai cohort ngày liền kề đủ chín. Ngày chưa đủ mẫu được ghi chưa đủ bằng chứng, không nối qua khoảng trống; có thể thiết kế quy tắc tuần riêng khi lưu lượng thấp và thử lại ngưỡng của chính quy tắc tuần. Người trực sản phẩm nhận, chủ dữ liệu xác minh, chuyển kỹ thuật khi có bằng chứng lỗi. Với dữ kiện hiện có, cohort thứ Hai chỉ là lần vi phạm đầu tiên. Các giá trị 100, 600, 8, 20 và hai ngày đều là tham số tạm thời cần hiệu chỉnh theo rủi ro, nhiễu và độ trễ chấp nhận được, không phải kết quả suy ra tất yếu từ một bảng dữ liệu.

**Điều tra:** Trước tiên xác nhận cohort, cách khử trùng và hai sự kiện có được ghép đúng nhóm không; sau đó kiểm tra nguồn nghiệp vụ của dự án và lời mời; tiếp theo phân tích lưu lượng, kênh thu hút và từng bước tạo dự án, gửi lời mời, ghi nhận mời thành công trong nhóm miễn phí. Việc nhóm miễn phí giảm không tự chứng minh do chất lượng người dùng hay thiết kế sản phẩm.

</details>

## Câu hỏi tự kiểm tra

1. Một dashboard nhiều chỉ số và một danh mục cảnh báo khác nhau ở quyết định nào của người sử dụng?
2. Vì sao hai dashboard cùng đọc một bảng không phải hai bằng chứng độc lập khi xác minh suy giảm?
3. Một ngưỡng mẫu số tối thiểu có tự bảo đảm ý nghĩa thống kê hoặc tính nhân quả không? Vì sao?
4. Điều gì có thể xảy ra nếu dùng cửa sổ 60 phút cuốn mỗi 5 phút như các quan sát độc lập để xác nhận độ bền?
5. Vì sao tỷ lệ tổng có thể ổn định trong khi một nhóm người dùng đang gặp sự cố? Cần kiểm tra thêm gì trước khi đóng hồ sơ?
6. Phục hồi trải nghiệm người dùng và hoàn tất phân tích nguyên nhân gốc khác nhau thế nào về bằng chứng và việc còn mở?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Dashboard hỗ trợ quan sát và khám phá; cảnh báo phải chỉ ra tình huống cần hành động, ai nhận và cần phản ứng sớm đến mức nào. Không có hành động khác đi thì tín hiệu có thể chỉ cần vào bản tổng hợp, tránh ngắt quãng không cần thiết.
2. Hai dashboard có thể lặp lại cùng lỗi pipeline hoặc phép ghép. Cần đối soát nguồn nghiệp vụ hoặc bằng chứng có đường tạo dữ liệu phù hợp, không xem số lượng màn hình là độ độc lập.
3. Không. Mẫu số tối thiểu chỉ là điều kiện giảm một phần nhiễu; tỷ lệ nền, mùa vụ, tương quan, thăm dò nhiều nhóm và thiết kế so sánh vẫn ảnh hưởng kết luận. Nhân quả cần thiết kế hoặc bằng chứng về cơ chế riêng.
4. Phần lớn dữ liệu bị lặp giữa các lần chạy, nên cùng một điểm xấu có thể trông như nhiều lần xác nhận. Phải ghi rõ độ chồng lấn, phân biệt lần chạy quy tắc với cửa sổ cohort, và không suy diễn mức chắc chắn như các mẫu độc lập.
5. Nhóm khác cải thiện hoặc thay đổi tỷ trọng có thể bù vào nhóm đang lỗi. Kiểm tra đúng phân khúc và hành trình từng bị ảnh hưởng, cohort mới đủ chín, đối soát dữ liệu và chỉ số bảo vệ thay vì chỉ nhìn số tổng.
6. Phục hồi cần bằng chứng người dùng lại hoàn thành công việc và biện pháp giảm tác động không gây hại mới. Nguyên nhân gốc cần giải thích cơ chế, phạm vi và yếu tố góp phần; nếu chưa đủ, giữ việc điều tra có chủ sở hữu, thời hạn và cách nghiệm thu dù hồ sơ tác động đã đóng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ số có phiên bản, đơn vị phân tích, tử số là tập con của mẫu số và quy tắc khử trùng kiểm thử được.
- [ ] Thời điểm xếp cohort, múi giờ, thời lượng quan sát và khoảng chờ dữ liệu được ghi rõ; không so cohort chưa chín với lịch sử hoàn chỉnh.
- [ ] Đường cơ sở dùng kỳ tương đồng; phép tổng hợp, kỳ bị loại và lý do loại có dấu vết.
- [ ] Quy tắc phân biệt giảm điểm phần trăm với giảm tương đối; có xử lý tham chiếu 0, mẫu số 0 và mẫu ít.
- [ ] Điều kiện mở nêu đủ mẫu, độ lệch, số cửa sổ liền kề và sức khỏe dữ liệu; đã kiểm thử cả giá trị đúng ngưỡng.
- [ ] Điều kiện phục hồi riêng đã kiểm thử; dữ liệu thiếu không được tính là khỏe, không tự nối các cửa sổ cách quãng.
- [ ] Đánh giá lặp gộp đúng hồ sơ, có quy tắc chuyển cấp khi chưa ai nhận và tạm tắt có thời hạn.
- [ ] Thông báo chứa thời gian, tử/mẫu số, tham chiếu, điều kiện vi phạm và người nhận; không lộ định danh cá nhân trong kênh chung.
- [ ] Người trực, người dự phòng, chủ dữ liệu, người điều phối và quyền giảm tác động đã được chỉ định và diễn tập.
- [ ] Hướng dẫn điều tra tách bằng chứng khỏi giả thuyết, có đối soát nghiệp vụ và kiểm tra đúng phân khúc từng lỗi trước khi đóng.
- [ ] Quy tắc được phát lại trên lịch sử và thử trên kỳ chưa dùng để chỉnh ngưỡng; có việc theo dõi nhiễu, độ trễ phát hiện và sự cố bỏ sót đã biết.
- [ ] Hồ sơ đóng có bằng chứng phục hồi, chỉ số bảo vệ và việc ngăn tái diễn với người phụ trách, thời hạn, tiêu chí nghiệm thu.

## Kết luận

Một hệ thống cảnh báo sản phẩm tốt nối liền **định nghĩa chỉ số, dữ liệu đủ tin cậy, mức tham chiếu phù hợp, ngưỡng có thể hành động và trách nhiệm xử lý rõ ràng**. Khi tín hiệu xuất hiện, hãy xác minh tác động, kiểm tra phép đo, tách quy mô khỏi tỷ lệ, khoanh vùng bằng giả thuyết và giảm ảnh hưởng theo quyền hạn.

Giá trị của cảnh báo không nằm ở số thông báo gửi đi. Nó nằm ở việc nhóm phát hiện sớm một vấn đề quan trọng, giúp người dùng tiếp tục hoàn thành công việc và dùng điều đã học để ra mắt, ưu tiên và phát triển sản phẩm tốt hơn.

## Tài liệu tham khảo

- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): Tra cứu sự khác nhau giữa dashboard, cảnh báo và tín hiệu có thể hành động; dùng để rà soát việc đánh thức người trực có thực sự cần thiết không.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): Tra cứu đánh đổi giữa độ chính xác cảnh báo, phát hiện bỏ sót, thời gian phát hiện và đặt lại, cùng vấn đề lưu lượng thấp. Đây là tài liệu về độ tin cậy dịch vụ; ngưỡng chuyển đổi sản phẩm trong bài là giả định giảng dạy, không phải ngưỡng được nguồn này quy định.
- [Google SRE Workbook — Incident Response](https://sre.google/workbook/incident-response/): Tra cứu cách phân vai điều phối, vận hành, truyền thông và giữ hồ sơ trong khi giảm tác động; hữu ích khi chuyển cảnh báo sản phẩm thành một quy trình ứng phó có trách nhiệm.
