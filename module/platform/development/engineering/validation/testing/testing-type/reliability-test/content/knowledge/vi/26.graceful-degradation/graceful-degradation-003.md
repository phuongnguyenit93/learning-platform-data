# Fallback, dữ liệu cũ và giới hạn sử dụng theo nghiệp vụ

Fallback giúp dịch vụ tiếp tục cung cấp một kết quả thay thế khi thành phần chính bị lỗi, quá chậm hoặc tạm thời không thể đáp ứng. Phương án thay thế có thể là dữ liệu cache, snapshot, nhà cung cấp dự phòng, kết quả mặc định, chế độ chỉ đọc hoặc tiếp nhận công việc bất đồng bộ. Tuy nhiên, một phản hồi thay thế chỉ hữu ích khi nó vẫn đúng với mục đích nghiệp vụ và giới hạn dữ liệu được phép sử dụng.

Dữ liệu cũ có thể phù hợp để hiển thị mô tả sản phẩm, ảnh hoặc nội dung tham khảo, nhưng không nhất thiết phù hợp để xác nhận tồn kho, giá cuối cùng, quyền truy cập, số dư hay trạng thái thanh toán. Cùng một bản ghi cache có thể chấp nhận được trong hành trình xem thông tin nhưng trở thành rủi ro nếu được dùng để quyết định một giao dịch. Vì vậy, chính sách fallback phải được định nghĩa theo loại dữ liệu, hành trình và hậu quả khi thông tin sai.

Bài học này trình bày cách phân loại fallback, đặt giới hạn tuổi dữ liệu, xác định nguồn có thẩm quyền, thiết kế chuỗi dự phòng và kiểm thử các điều kiện chuyển đổi. Mục tiêu là duy trì chức năng an toàn trong thời gian suy giảm, ngăn dữ liệu cũ vượt giới hạn nghiệp vụ và chứng minh hệ thống trở lại trạng thái nhất quán sau khi phụ thuộc phục hồi.

## 1. Fallback là một hợp đồng nghiệp vụ

Fallback là hành vi được chọn khi đường xử lý chính không thể hoàn tất theo cách bình thường. Nó có thể giữ lại một phần trải nghiệm hoặc đưa yêu cầu sang một trạng thái khác, nhưng không tự động biến một thao tác thất bại thành thành công.

Một hợp đồng fallback cần trả lời:

1. Điều kiện nào kích hoạt fallback: timeout, lỗi kết nối, lỗi máy chủ, circuit breaker OPEN, quota hay dữ liệu quá cũ?
2. Kết quả thay thế lấy từ đâu và nguồn đó có đủ tin cậy không?
3. Người dùng có thể thực hiện hành động nào với kết quả thay thế?
4. Dữ liệu được phép cũ tối đa bao lâu?
5. Những trường hợp nào bắt buộc từ chối thay vì dùng fallback?
6. API và giao diện cho biết trạng thái thay thế như thế nào?
7. Điều kiện nào cho phép quay lại đường xử lý chính?
8. Sau phục hồi cần đồng bộ, đối soát hoặc xử lý lại những gì?

Ví dụ, khi recommendation service lỗi, trang sản phẩm có thể bỏ khu vực gợi ý hoặc hiển thị danh sách phổ biến đã chuẩn bị trước. Đây là fallback phù hợp nếu gợi ý chỉ là chức năng phụ. Nhưng nếu identity provider không thể xác minh quyền, dùng một kết quả cache cũ để cho phép truy cập tài nguyên nhạy cảm có thể vi phạm bảo mật. Trong trường hợp này, hành vi an toàn là từ chối hoặc yêu cầu xác thực lại.

Fallback cần được xem như một nhánh thực thi có thiết kế, quan sát và tiêu chí chấp nhận riêng. Không nên coi đó là một khối catch lỗi trả về dữ liệu mặc định cho mọi tình huống.

## 2. Phân loại các kiểu fallback

Các kiểu fallback phổ biến có đặc điểm và rủi ro khác nhau:

| Kiểu fallback | Ví dụ | Điều kiện phù hợp | Rủi ro chính |
|---|---|---|---|
| Cached response | Dùng kết quả đọc gần nhất | Dữ liệu có giới hạn tuổi được chấp nhận | Dữ liệu stale hoặc đã bị thu hồi |
| Snapshot/read replica | Đọc từ bản sao hoặc snapshot | Có thể chấp nhận replication lag đã định | Bản sao chậm hoặc không đầy đủ |
| Static/default response | Danh sách phổ biến, nội dung mặc định | Kết quả không mang tính giao dịch hoặc cá nhân hóa | Gây hiểu nhầm là dữ liệu cá nhân hoặc hiện thời |
| Alternate provider | Chuyển sang nhà cung cấp thứ hai | Hợp đồng, dữ liệu và năng lực tương thích | Sai khác kết quả, quota hoặc chi phí |
| Read-only mode | Cho phép đọc, tạm từ chối ghi | Đọc vẫn đáng tin, ghi không bảo đảm an toàn | Người dùng hiểu nhầm thao tác ghi đã được nhận |
| Asynchronous acceptance | Lưu công việc vào queue và trả mã theo dõi | Queue bền vững và nghiệp vụ cho phép xử lý sau | Nhầm ACCEPTED với COMPLETED, backlog tăng |
| Feature shedding | Tắt chức năng phụ thuộc phụ trợ | Chức năng đó không bắt buộc cho hành trình cốt lõi | Mất trải nghiệm hoặc phụ thuộc ẩn |
| Explicit rejection | Trả lỗi có kiểm soát | Không có phương án thay thế an toàn | Tác động availability nhưng bảo vệ tính đúng đắn |

Không có kiểu fallback nào luôn tốt nhất. Chọn theo ý nghĩa của dữ liệu và hành động. Một trang tin có thể hiển thị bản cache gần nhất; một lệnh chuyển tiền không nên được báo thành công chỉ vì yêu cầu đã được đưa vào bộ nhớ đệm hoặc hàng đợi không bền vững.

## 3. Xác định nguồn có thẩm quyền và nguồn thay thế

Mỗi loại dữ liệu cần xác định nguồn có thẩm quyền (source of truth). Đây là nơi chịu trách nhiệm xác nhận giá trị chính thức hoặc trạng thái giao dịch. Cache, replica, snapshot và nhà cung cấp dự phòng là các nguồn thay thế với mức bảo đảm khác nhau.

Ví dụ:

| Dữ liệu | Nguồn có thẩm quyền | Nguồn thay thế có thể cân nhắc |
|---|---|---|
| Mô tả và hình ảnh sản phẩm | Catalog database/CMS | Cache hoặc static asset |
| Giá được niêm yết | Pricing service hoặc catalog có phiên bản | Cache trong TTL ngắn, nhưng xác minh lại khi chốt đơn |
| Tồn kho có thể bán | Inventory ledger/service | Replica có watermark rõ; không tự suy diễn từ cache cũ |
| Quyền truy cập | Identity/authorization service hoặc policy engine | Token/claim còn hiệu lực theo chính sách đã định |
| Số dư tài khoản | Ledger hoặc hệ thống sổ cái | Replica chỉ đọc với watermark và giới hạn được phê duyệt |
| Trạng thái thanh toán | Payment ledger/provider xác nhận | Trạng thái giao dịch đã lưu bền vững, có thể đối soát |
| Gợi ý sản phẩm | Recommendation service | Danh sách phổ biến hoặc kết quả cache |
| Báo cáo phân tích | Data warehouse hoặc pipeline báo cáo | Snapshot đã ghi rõ thời điểm cập nhật |

Cần phân biệt nguồn thay thế với bản sao có thể ghi. Nếu hai nguồn cùng nhận ghi độc lập, hệ thống có thể tạo xung đột hoặc split-brain. Trong nhiều trường hợp, fallback chỉ nên phục vụ đọc; mọi thao tác ghi vẫn đi qua một nguồn có thẩm quyền duy nhất hoặc bị từ chối an toàn.

Với alternate provider, cần kiểm tra tính tương thích của semantics. Hai nhà cung cấp có thể dùng đơn vị tiền tệ, cách làm tròn, trạng thái, mã lỗi hoặc quy tắc xác nhận khác nhau. Chuyển provider không chỉ là đổi URL; cần xác định cách chuẩn hóa kết quả và đối soát giao dịch đã bắt đầu ở provider cũ.

## 4. Tuổi dữ liệu, freshness và staleness

Freshness mô tả mức độ mới của dữ liệu so với nguồn có thẩm quyền. Staleness là độ cũ của dữ liệu tại thời điểm sử dụng. Một cache có TTL 5 phút không có nghĩa mọi bản ghi luôn mới tối đa 5 phút: có thể cache được tạo trước khi mất kết nối, không được refresh hoặc không nhận invalidation.

Nên phân biệt các mốc:

- **Source update time:** thời điểm dữ liệu được cập nhật tại nguồn.
- **Cache write time:** thời điểm bản sao được ghi vào cache.
- **Last successful refresh:** thời điểm gần nhất refresh thành công từ nguồn.
- **Observed time:** thời điểm hệ thống đọc hoặc trả dữ liệu.
- **Version/sequence:** phiên bản hoặc số thứ tự của dữ liệu, nếu có.

Tuổi dữ liệu có thể được tính từ thời điểm cập nhật nguồn đến thời điểm sử dụng:

\[
\text{Data age} = \text{Observed time} - \text{Source update time}
\]

Nếu không biết source update time, không thể khẳng định dữ liệu mới chỉ vì cache vừa được đọc. Cần giữ timestamp hoặc version của bản ghi nguồn khi ghi cache, thay vì chỉ dựa vào thời điểm cache được tạo.

Một phản hồi stale nên mang metadata phù hợp, ví dụ:

~~~json
{
  "data_mode": "STALE_CACHE",
  "source_version": 1842,
  "source_updated_at": "2026-12-10T03:00:00Z",
  "served_at": "2026-12-10T03:04:30Z",
  "age_seconds": 270,
  "max_age_seconds": 600
}
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. API thực tế có thể dùng header, field hoặc mã trạng thái riêng. Quan trọng là client có thể phân biệt dữ liệu hiện thời với dữ liệu thay thế.

## 5. Đặt giới hạn sử dụng theo nghiệp vụ

Không nên đặt một TTL chung cho toàn bộ dữ liệu. Giới hạn tuổi phải phản ánh tác động của việc dùng giá trị cũ.

| Loại dữ liệu/hành động | Giới hạn stale có thể chấp nhận | Quy tắc sử dụng |
|---|---|---|
| Nội dung tĩnh, ảnh, bài hướng dẫn | Có thể dài nếu không có yêu cầu cập nhật tức thời | Hiển thị cache, trừ nội dung đã bị thu hồi |
| Mô tả sản phẩm | Theo chính sách catalog | Có thể đọc kèm thời điểm cập nhật |
| Giá tham khảo | Ngắn và có điều kiện | Phải xác minh giá chính thức trước khi chốt |
| Giá cuối cùng/khuyến mại có hạn | Rất ngắn hoặc không dùng stale | Từ chối xác nhận nếu không thể kiểm tra |
| Tồn kho | Phụ thuộc mô hình reservation | Không xác nhận có hàng chỉ từ cache cũ |
| Quyền truy cập | Theo thời hạn credential và policy | Không mở quyền khi không xác minh được |
| Số dư và trạng thái tài chính | Theo semantics của ledger | Không dùng giá trị stale để quyết định ghi hoặc thanh toán |
| Trạng thái thanh toán | Không suy đoán từ cache | Đối soát với nguồn có thẩm quyền |
| Gợi ý, xếp hạng | Có thể chấp nhận stale ngắn | Ghi rõ là kết quả thay thế nếu cần |

Các giới hạn trên chỉ là hướng dẫn phân loại. Mỗi sản phẩm phải xác định ngưỡng cụ thể với chủ sở hữu nghiệp vụ. Một giá trị stale 10 phút có thể chấp nhận với mô tả sản phẩm nhưng không chấp nhận với tỷ giá chuyển đổi hoặc hạn mức tín dụng.

Hãy xác định ba mức cho từng trường dữ liệu:

1. **Freshness target:** độ mới mong muốn trong vận hành bình thường.
2. **Maximum stale age:** tuổi tối đa có thể chấp nhận trong degraded mode.
3. **Hard rejection boundary:** tuổi hoặc điều kiện vượt quá đó phải từ chối sử dụng dữ liệu.

Ví dụ, mô tả sản phẩm có freshness target 1 phút, maximum stale age 30 phút và sau 30 phút thì ẩn phần thông tin cần cập nhật. Giá chốt đơn có freshness target vài giây và không có stale fallback cho thao tác commit. Ngưỡng cụ thể cần được quy định theo nghiệp vụ, không lấy ví dụ làm mặc định.

## 6. Freshness không chỉ là TTL

TTL thường giới hạn thời gian một entry được giữ trong cache, nhưng chưa đủ để bảo đảm freshness:

- TTL có thể bắt đầu từ lúc cache write thay vì source update.
- Refresh có thể thất bại nhưng entry cũ vẫn tồn tại.
- Invalidation event có thể bị mất hoặc đến trễ.
- Replica lag có thể lớn hơn TTL dự kiến.
- Đồng hồ giữa các máy có thể lệch.
- Một bản ghi có thể bị thu hồi hoặc xóa trước khi TTL hết.
- Cache key sai có thể trả dữ liệu của tenant hoặc người dùng khác.
- Cache stampede có thể khiến nhiều request cùng refresh và làm nguồn quá tải.

Cần kết hợp TTL với version, timestamp nguồn, invalidation, watermark và kiểm tra tính toàn vẹn. Với dữ liệu nhạy cảm, một event thu hồi quyền hoặc xóa dữ liệu có thể phải vô hiệu hóa cache ngay cả khi TTL còn hiệu lực.

Nếu dùng replica, hãy theo dõi replication lag hoặc applied sequence. Một replica có thể trả lời nhanh nhưng chưa nhận cập nhật mới nhất. Khi dùng nó làm fallback, cần xác định điểm dữ liệu đã áp dụng đến đâu và liệu luồng nghiệp vụ có thể chấp nhận độ trễ đó hay không.

## 7. Các chiến lược cache và điều kiện áp dụng

### Cache-aside

Ứng dụng đọc cache trước; nếu không có entry, nó đọc nguồn chính rồi ghi cache. Khi nguồn chính lỗi và cache không có dữ liệu, fallback không tồn tại. Nếu cache có dữ liệu, cần kiểm tra age và version trước khi trả.

### Stale-while-revalidate

Hệ thống có thể trả dữ liệu cũ trong giới hạn cho phép trong khi refresh nền. Cách này giảm latency và duy trì đọc, nhưng phải giới hạn số lần refresh đồng thời và công bố dữ liệu stale khi hợp đồng yêu cầu.

### Stale-if-error

Khi nguồn chính lỗi, hệ thống có thể trả cache cũ trong một khoảng thời gian tối đa đã định. Điều kiện lỗi cần rõ: timeout, 5xx, connection failure hay chỉ một số lỗi nhất định. Không dùng stale-if-error cho các lỗi nghiệp vụ như quyền truy cập bị thu hồi hoặc dữ liệu đã bị xóa.

### Snapshot hoặc materialized view

Snapshot hữu ích cho báo cáo, tra cứu và các luồng đọc có thể chấp nhận độ trễ. Cần lưu thời điểm tạo, watermark, phiên bản schema và trạng thái hoàn tất snapshot. Một snapshot đang tạo dở không nên được xem là bản thay thế đầy đủ.

### Cache negative result

Cache kết quả “không tìm thấy” cũng có thể gây sai nếu tài nguyên vừa được tạo. Negative caching cần TTL phù hợp và invalidation khi có create event. Với quyền truy cập, không cache một kết quả từ chối hoặc cho phép vượt quá thời hạn policy.

## 8. Fallback cho dữ liệu đọc và thao tác ghi

Đọc và ghi có yêu cầu khác nhau. Đọc thường có thể dùng bản sao nếu độ cũ nằm trong giới hạn. Ghi cần xác định tính bền vững, thứ tự, idempotency và nguồn có quyền xác nhận.

**Đối với đọc:**
- Xác định trường nào được phép stale và age tối đa.
- Đánh dấu nguồn và thời điểm cập nhật.
- Không dùng cache vượt hard boundary.
- Kiểm tra quyền truy cập theo policy hiện hành.
- Không trả bản ghi đã bị xóa hoặc thu hồi nếu có tín hiệu thu hồi đáng tin cậy.

**Đối với ghi:**
- Không báo COMPLETED khi chỉ mới xếp yêu cầu vào queue.
- Chỉ trả ACCEPTED nếu yêu cầu đã được lưu bền vững theo hợp đồng.
- Dùng idempotency key để retry không tạo tác động trùng.
- Lưu transaction ID và trạng thái có thể truy vấn.
- Đối soát kết quả không rõ trước khi gửi lại thao tác không idempotent.
- Nếu không thể bảo đảm durability hoặc tính nhất quán, từ chối an toàn.

Ví dụ, khi database chính mất kết nối, trang đọc có thể dùng read replica nếu lag nằm trong giới hạn. Nhưng tạo đơn hoặc cập nhật số dư không nên ghi vào một cache cục bộ rồi báo thành công. Nếu có hàng đợi bền vững được thiết kế cho mục đích tiếp nhận, API có thể trả ACCEPTED và job ID; kết quả hoàn tất phải được công bố sau khi worker xử lý thành công.

## 9. Fallback cho giá, tồn kho và giao dịch tài chính

Các trường dữ liệu tác động trực tiếp đến giao dịch cần giới hạn nghiêm ngặt.

### Giá

Giá hiển thị có thể là giá tham khảo, nhưng giá chốt cần được xác nhận theo quy tắc định giá hiện hành. Khuyến mại, thuế, phí vận chuyển, khu vực, tiền tệ và thời hạn hiệu lực có thể thay đổi. Nếu không xác minh được giá cuối, hệ thống nên giữ giỏ hàng hoặc từ chối bước chốt đơn thay vì xác nhận một giá cũ.

### Tồn kho

Số lượng tồn kho trong cache có thể không phản ánh reservation, đơn hàng vừa được tạo hoặc điều chỉnh kho. Hiển thị số lượng gần đúng có thể chấp nhận trong một số sản phẩm, nhưng xác nhận bán cần đi qua cơ chế reservation hoặc nguồn có thẩm quyền. Không dùng stale inventory để bảo đảm hàng chắc chắn còn.

### Thanh toán và số dư

Trạng thái thanh toán có thể không rõ khi timeout xảy ra sau khi nhà cung cấp đã xử lý nhưng trước khi phản hồi tới client. Không được suy ra thất bại chỉ từ timeout rồi gửi một giao dịch mới không có idempotency. Cần tra cứu bằng payment ID/idempotency key hoặc đối soát với ledger. Tương tự, số dư stale không được dùng để quyết định cho phép ghi nợ nếu nghiệp vụ yêu cầu số dư hiện thời.

### Quyền và danh tính

Fallback xác thực phải theo chính sách bảo mật. Có thể chấp nhận credential đã ký còn hiệu lực và kiểm tra được cục bộ nếu kiến trúc cho phép; không được biến lỗi identity provider thành mặc định cho phép. Khi không thể xác minh quyền, nguyên tắc an toàn thường là từ chối chức năng nhạy cảm.

## 10. Alternate provider và fallback chain

Chuyển sang nhà cung cấp dự phòng có thể tăng khả năng phục vụ, nhưng chuỗi fallback dài làm tăng độ phức tạp và nguy cơ khuếch đại tải.

Ví dụ:

~~~text
Request
  |
  v
Primary provider
  | timeout / eligible error
  v
Fallback policy
  |
  +--> Cached response (age within limit)
  |
  +--> Secondary provider (contract compatible)
  |
  +--> Safe default / reduced feature
  |
  +--> Explicit rejection
~~~

Thứ tự phải được chọn theo nghiệp vụ. Không phải lúc nào cache cũng đứng trước alternate provider; với dữ liệu cần mới, provider thứ hai có thể tốt hơn. Với chức năng tùy chọn, safe default có thể đơn giản và ít rủi ro hơn việc gọi thêm nhà cung cấp.

Một fallback chain nên có:
- Số tầng tối đa.
- Timeout riêng cho từng tầng và deadline tổng.
- Retry budget tổng, không để mỗi tầng retry vô hạn.
- Circuit breaker và bulkhead cho từng provider.
- Quy tắc chuẩn hóa dữ liệu và lỗi.
- Idempotency hoặc transaction mapping xuyên provider.
- Chính sách dừng khi không còn phương án an toàn.

Tránh fallback đệ quy: provider A lỗi gọi provider B, provider B lại gọi ngược A hoặc gọi lại cùng đường đi qua một client khác. Cũng tránh nhiều tầng cùng retry khiến một request ban đầu tạo ra hàng chục lời gọi.

Khi chuyển provider giữa một giao dịch đang diễn ra, phải giữ định danh giao dịch và xác định provider nào là nguồn xác nhận. Nếu provider chính có thể đã xử lý request trước khi timeout, gửi lại sang provider phụ có thể tạo charge trùng. Trước khi failover một thao tác không idempotent, cần xác định kết quả của lần gọi trước.

## 11. Giới hạn fallback theo deadline và tài nguyên

Fallback cũng tiêu tốn thời gian và tài nguyên. Nếu primary timeout sau 2 giây rồi fallback gọi secondary thêm 2 giây, caller có thể đã hết deadline 3 giây. Một chuỗi fallback không giới hạn có thể làm hệ thống chậm hơn cả việc trả lỗi sớm.

Thiết kế nên xác định:
- Deadline đầu cuối của request.
- Ngân sách thời gian dành cho primary.
- Thời gian dành cho từng fallback.
- Số lần thử tối đa và retry budget.
- Concurrency limit cho mỗi provider.
- Queue limit nếu dùng async.
- Hành vi khi không còn đủ thời gian cho fallback.

Ví dụ minh họa: deadline 1.500 ms; primary được phép dùng tối đa 700 ms; secondary tối đa 500 ms; còn lại dành cho xử lý và trả response. Nếu primary trả timeout sau 1.200 ms, không còn đủ ngân sách gọi secondary; hệ thống nên trả phương án an toàn hoặc lỗi có kiểm soát.

Fallback không nên giữ thread chờ một nguồn đã biết đang lỗi. Dùng timeout, circuit breaker, bulkhead và cancellation để giải phóng tài nguyên. Khi caller hủy request, cần xác định có nên hủy tác vụ fallback hay tiếp tục vì nó đã được lưu bền vững.

## 12. Tránh fallback tạo ra dữ liệu sai hoặc tác động trùng

Một số lỗi thường gặp:
- Trả default value như 0 hoặc empty list nhưng client hiểu đó là dữ liệu thật.
- Dùng cache cũ cho quyền truy cập hoặc trạng thái tài chính.
- Chuyển provider sau timeout mà không tra cứu kết quả của provider trước.
- Retry thao tác ghi không idempotent.
- Ghi fallback vào nguồn chính sau khi phục hồi mà không kiểm tra version.
- Gộp dữ liệu từ hai nguồn có timestamp hoặc semantics khác nhau.
- Trả dữ liệu của tenant khác do cache key thiếu phạm vi tenant.
- Giữ cache sau khi bản ghi đã bị thu hồi hoặc xóa.

Mọi fallback response nên giữ metadata nguồn, thời điểm, version và mode nếu client cần biết. Với thao tác ghi, lưu idempotency key, transaction ID và trạng thái rõ. Khi dữ liệu fallback được hợp nhất với nguồn chính, dùng version hoặc sequence để tránh bản cũ ghi đè bản mới.

Không dùng giá trị mặc định để che lỗi khi default mang ý nghĩa nghiệp vụ. Ví dụ, số dư bằng 0 khác với “không thể truy vấn số dư”; tồn kho bằng 0 khác với “chưa xác định tồn kho”. API cần biểu diễn trạng thái không xác định riêng.

## 13. Kiểm thử ranh giới tuổi dữ liệu

Không chỉ kiểm tra cache hit và cache miss. Cần thử ở các mốc ngay dưới, đúng bằng và ngay trên giới hạn stale.

Giả sử chính sách minh họa:
- Freshness target: 60 giây.
- Maximum stale age: 10 phút.
- Hard rejection boundary: trên 10 phút.

Bộ ca thử:

| Tuổi dữ liệu | Điều kiện | Kết quả mong đợi |
|---|---|---|
| 30 giây | Nguồn chính đang lỗi | Có thể phục vụ cache; đánh dấu stale nếu đã vượt freshness target |
| 59 giây | Ngay dưới freshness target | Phục vụ theo mode bình thường nếu các điều kiện khác đạt |
| 60 giây | Đúng freshness target | Xác minh toán tử biên và metadata |
| 5 phút | Nguồn chính vẫn lỗi | Chỉ dùng nếu nghiệp vụ cho phép stale đến mức này |
| 9 phút 59 giây | Ngay dưới hard boundary | Được phục vụ nếu policy cho phép, phải thể hiện tuổi |
| 10 phút | Đúng hard boundary | Xác minh dùng <= hay < theo hợp đồng |
| 10 phút 1 giây | Vượt hard boundary | Từ chối hoặc chuyển mode an toàn |
| Không có timestamp nguồn | Không thể tính age đáng tin cậy | Không tự xem là dữ liệu mới; áp dụng chính sách không xác định |

Ví dụ trên không phải TTL khuyến nghị. Mỗi loại dữ liệu cần ngưỡng riêng. Bài test phải dùng clock có thể điều khiển hoặc timestamp cố định để kiểm tra biên chính xác, tránh phụ thuộc vào sleep thực tế.

Cũng cần kiểm tra clock skew: nếu cache node và source lệch giờ, phép tính age có thể âm hoặc thấp hơn thực tế. Có thể dùng timestamp nguồn đáng tin cậy, monotonic elapsed time trong cùng tiến trình hoặc watermark theo sequence để hỗ trợ kiểm tra.

## 14. Kiểm thử invalidation, refresh và cache stampede

Khi nguồn chính phục hồi hoặc dữ liệu bị thay đổi, cache phải hội tụ đúng. Các tình huống nên thử:

- Invalidation event đến trước khi refresh hoàn tất.
- Invalidation event bị mất hoặc đến trễ.
- Hai refresh đồng thời trả về version khác nhau.
- Refresh cũ hoàn tất sau refresh mới và ghi đè dữ liệu mới.
- Cache hết TTL trong khi nguồn chính vẫn lỗi.
- Nhiều request cùng phát hiện cache miss và tạo stampede.
- Cache node restart làm mất metadata freshness.
- Một tenant cập nhật dữ liệu nhưng cache của tenant khác bị ảnh hưởng.

Các biện pháp thường dùng gồm single-flight refresh, request coalescing, jitter cho TTL, version check, write fencing và stale-while-revalidate có giới hạn. Cần kiểm tra các biện pháp này bằng concurrency và fault injection.

Ví dụ, khi refresh version 12 bắt đầu nhưng chậm, refresh version 13 hoàn tất trước. Nếu version 12 ghi sau cùng mà không có kiểm tra version, cache sẽ lùi về dữ liệu cũ. Điều kiện đạt là version cache không giảm và bản ghi stale không ghi đè bản mới.

## 15. Kiểm thử fallback khi nguồn chính và nguồn phụ cùng lỗi

Một fallback chỉ có giá trị nếu hành vi khi fallback cũng thất bại được xác định. Không nên giả định cache, secondary provider hoặc queue luôn sẵn sàng.

Kịch bản có thể gồm:
1. Làm primary provider timeout.
2. Xác minh fallback được kích hoạt đúng điều kiện.
3. Làm cache miss hoặc cache vượt stale limit.
4. Xác minh hệ thống chuyển sang safe default hoặc explicit rejection.
5. Làm secondary provider lỗi hoặc hết quota.
6. Xác minh fallback chain dừng đúng giới hạn, không retry vòng lặp.
7. Khôi phục từng nguồn theo thứ tự và xác minh mode thay đổi đúng.

Điều kiện đạt:
- Không trả dữ liệu vượt stale limit.
- Không trả default gây hiểu nhầm.
- Không gửi thao tác ghi trùng sang nhiều provider.
- Không tạo retry storm.
- Caller nhận mã trạng thái và hướng dẫn đúng.
- Các nguồn phục hồi không bị dồn tải đồng thời.

Nếu tất cả nguồn thay thế đều không đáng tin, explicit rejection là kết quả đúng. Availability thấp hơn trong một thời gian có thể là lựa chọn cần thiết để bảo vệ dữ liệu và người dùng.

## 16. Kiểm thử giới hạn theo tenant, người dùng và phạm vi dữ liệu

Cache và fallback có thể làm rò rỉ dữ liệu nếu phạm vi key hoặc quyền không được giữ nguyên. Với multi-tenant, cần kiểm tra:
- Cache key có tenant ID và phạm vi quyền cần thiết.
- Fallback provider không trả dữ liệu từ tenant khác.
- Token hoặc quyền bị thu hồi có hiệu lực theo policy.
- Dữ liệu cá nhân không được đưa vào fallback công khai.
- Negative cache không che mất tài nguyên vừa được cấp quyền.
- Một tenant có tải cao không chiếm hết quota fallback của tenant khác.

Fallback cũng có thể khác nhau theo phân khúc. Ví dụ, người dùng trả phí có thể được ưu tiên truy cập secondary provider, trong khi người dùng khác nhận safe default. Chính sách này cần được công bố, kiểm tra công bằng và không làm vi phạm cam kết dịch vụ.

Khi dùng dữ liệu snapshot, cần ghi rõ phạm vi snapshot: tenant nào, thời điểm nào, schema/version nào và dữ liệu nào bị loại. Không dùng snapshot toàn cục để phục vụ yêu cầu tenant-specific nếu không thể bảo đảm lọc quyền.

## 17. Quan sát và bằng chứng cho fallback

Để kết luận fallback hoạt động đúng, cần biết vì sao nó được kích hoạt, dữ liệu nào được trả và tuổi dữ liệu tại thời điểm sử dụng.

Metric hữu ích:
- Số request đi qua primary, cache, secondary và safe default.
- Tỷ lệ fallback theo lý do kích hoạt.
- Cache hit/miss và stale hit.
- Data age histogram và số lần vượt freshness target.
- Số lần hard stale rejection.
- Secondary provider latency, error rate và quota.
- Fallback chain depth và thời gian từng tầng.
- Queue depth, oldest item age và completion rate.
- Số lần chuyển mode và thời gian ở từng mode.

Log/event nên có:
- Run ID và correlation ID.
- Dependency hoặc data domain.
- Fallback mode và reason code.
- Source identifier, source version và source timestamp.
- Served timestamp và calculated age.
- Policy version hoặc ngưỡng áp dụng.
- Kết quả cuối: completed, accepted, rejected, failed hoặc unknown.

Không nên dùng user ID hoặc correlation ID có cardinality cao làm nhãn metric. Giữ định danh chi tiết trong log/trace có kiểm soát quyền truy cập; metric dùng nhãn giới hạn như dependency, data domain, fallback mode và environment.

Bằng chứng cần đối chiếu với góc nhìn caller. Nếu server log ghi fallback thành công nhưng client không nhận phản hồi hoặc hiểu nhầm trạng thái, hành trình người dùng vẫn có thể thất bại.

## 18. Ví dụ đầu cuối: trang sản phẩm khi catalog service suy giảm

Giả sử trang sản phẩm phụ thuộc vào catalog service để lấy mô tả, giá và tồn kho; recommendation service cung cấp gợi ý. Chính sách thử nghiệm minh họa:

- Mô tả và ảnh: có thể dùng cache tối đa 30 phút.
- Gợi ý: có thể dùng danh sách phổ biến tĩnh.
- Giá chốt: phải xác minh từ nguồn có thẩm quyền trước khi tạo đơn.
- Tồn kho: phải có reservation hoặc xác nhận mới trước khi cam kết bán.

### Chuẩn bị

1. Tạo sản phẩm thử với version và timestamp nguồn rõ ràng.
2. Làm ấm cache và ghi lại source version.
3. Xác minh giá và tồn kho ban đầu từ nguồn có thẩm quyền.
4. Bật metric data age, fallback mode, catalog errors và order outcome.
5. Chuẩn bị idempotency key cho thao tác tạo đơn.

### Khi catalog lỗi

1. Tiêm timeout vào catalog service.
2. Xác minh trang dùng mô tả cache nếu age dưới giới hạn.
3. Hiển thị timestamp cập nhật hoặc chỉ báo dữ liệu dự phòng theo thiết kế.
4. Gợi ý chuyển sang danh sách phổ biến nếu recommendation cũng không khả dụng.
5. Khi người dùng chốt đơn, xác minh giá và tồn kho qua nguồn có thẩm quyền.
6. Nếu không thể xác minh giá hoặc tồn kho, giữ giỏ hoặc từ chối chốt đơn rõ ràng.
7. Không tạo đơn đã xác nhận với giá hoặc tồn kho suy đoán.

### Khi catalog phục hồi

1. Xác minh source version mới.
2. Refresh cache và kiểm tra version không lùi.
3. Đối chiếu các request đã dùng stale response.
4. Xác minh đơn pending hoặc thao tác chưa rõ kết quả.
5. Bật lại chức năng bình thường sau khi freshness và SLI đạt.
6. Theo dõi cache stampede và tải refresh.

### Điều kiện đạt

- Nội dung đọc được phục vụ trong giới hạn tuổi.
- Dữ liệu stale được đánh dấu đúng.
- Giá chốt và tồn kho không được xác nhận từ cache vượt giới hạn.
- Không có giao dịch trùng do retry.
- Fallback không gây quá tải nguồn phụ.
- Cache hội tụ về version mới sau phục hồi.
- API và giao diện thể hiện đúng kết quả pending, rejected hoặc completed.

## 19. Ma trận kiểm thử fallback

| Tình huống | Fallback mong đợi | Bằng chứng và tiêu chí |
|---|---|---|
| Primary timeout, cache còn mới | Trả cache theo policy | Age, version, source timestamp đúng |
| Primary timeout, cache stale trong giới hạn | Trả stale có đánh dấu | Metadata và hành vi client đúng |
| Cache vượt hard limit | Từ chối hoặc safe default | Không có dữ liệu stale vượt giới hạn |
| Cache không có entry | Secondary hoặc rejection | Không gọi nguồn không giới hạn |
| Secondary provider lỗi | Chuyển tầng tiếp theo hoặc dừng chain | Không retry loop, không vượt deadline |
| Giá thay đổi khi primary lỗi | Không chốt bằng giá cũ | Không tạo order với giá sai |
| Tồn kho thay đổi | Yêu cầu reservation mới | Không oversell theo cache |
| Quyền bị thu hồi | Từ chối theo policy | Không bypass authorization |
| Payment timeout sau khi provider xử lý | Tra cứu bằng idempotency/transaction ID | Không charge trùng |
| Invalidation event bị trễ | Phát hiện version cũ | Cache không vượt policy hoặc được invalidated |
| Tenant khác nhau | Fallback giữ đúng phạm vi | Không rò dữ liệu chéo tenant |
| Nguồn chính và phụ cùng lỗi | Explicit rejection an toàn | Caller hiểu trạng thái, dữ liệu không sai |

Với mỗi ca, ghi rõ workload, trạng thái nguồn, tuổi dữ liệu, fault, fallback được chọn, giới hạn nghiệp vụ, kết quả client và trạng thái sau phục hồi.

## 20. Tiêu chí hoàn tất một chu kỳ kiểm thử

- [ ] Đã xác định nguồn có thẩm quyền cho từng miền dữ liệu.
- [ ] Đã phân loại fallback theo cache, snapshot, alternate provider, default, async và rejection.
- [ ] Đã định nghĩa freshness target, maximum stale age và hard rejection boundary.
- [ ] Đã giữ source timestamp, version hoặc watermark để tính tuổi dữ liệu.
- [ ] Đã xác minh dữ liệu stale được đánh dấu và client hiểu đúng.
- [ ] Đã kiểm tra các ranh giới ngay dưới, bằng và vượt stale limit.
- [ ] Đã xác minh cache invalidation, refresh, version ordering và stampede protection.
- [ ] Đã kiểm tra riêng đọc và ghi, bao gồm durability và idempotency.
- [ ] Đã bảo vệ giá, tồn kho, số dư, thanh toán và quyền truy cập theo policy.
- [ ] Đã giới hạn fallback chain theo deadline, retry budget và concurrency.
- [ ] Đã kiểm tra trường hợp primary và secondary cùng lỗi.
- [ ] Đã kiểm tra tenant isolation và quyền dữ liệu.
- [ ] Đã thu thập metric, event, source version, data age và kết quả caller.
- [ ] Đã đối soát dữ liệu và giao dịch sau khi nguồn phục hồi.
- [ ] Kết luận chỉ áp dụng cho các loại dữ liệu, tuổi dữ liệu và hành trình đã kiểm chứng.

Fallback có ý nghĩa khi nó giữ được kết quả nghiệp vụ trong một giới hạn được xác định trước. Cache mới có thể giúp duy trì đọc; dữ liệu cũ có thể phù hợp với nội dung tham khảo nhưng không phù hợp với giao dịch; nhà cung cấp thay thế có thể tăng khả năng phục vụ nhưng cần tương thích và chống trùng; còn từ chối an toàn là cần thiết khi không còn nguồn đáng tin. Khi chính sách được đặt theo từng miền dữ liệu và được kiểm thử ở các ranh giới tuổi, lỗi và phục hồi, hệ thống có thể suy giảm mà vẫn bảo vệ tính đúng đắn và niềm tin của người dùng.
