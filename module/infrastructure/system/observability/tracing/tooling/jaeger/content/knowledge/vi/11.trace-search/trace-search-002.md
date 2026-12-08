# Khoảng thời gian tương đối, tuyệt đối và múi giờ khi tra cứu

Khi tìm một trace trong Jaeger v2, điều kiện thời gian quyết định tập dữ liệu mà Query service cần tìm. Một trace có thể đã được ingest và lưu thành công nhưng không xuất hiện vì khoảng tìm kiếm quá hẹp, người vận hành chọn nhầm ngày, trình duyệt hiển thị theo múi giờ khác hoặc đồng hồ của dịch vụ tạo span bị lệch. Đọc đúng khoảng thời gian giúp thu hẹp kết quả, so sánh nhiều lần chạy và tránh kết luận nhầm rằng trace đã bị mất.

Jaeger hỗ trợ tra cứu trace theo khoảng thời gian. Người dùng thường chọn khoảng tương đối như “15 phút gần nhất” hoặc khoảng tuyệt đối với thời điểm bắt đầu và kết thúc cụ thể. Khoảng tương đối thuận tiện cho điều tra đang diễn ra; khoảng tuyệt đối phù hợp khi tái hiện một sự cố đã xảy ra hoặc đối chiếu log, metric và sự kiện triển khai. Dù dùng cách nào, cần xác định rõ múi giờ, độ chính xác của timestamp và thời điểm dữ liệu thực sự đến storage.

## 1. Thời gian trong trace được biểu diễn như thế nào?

Một span có thời điểm bắt đầu và kết thúc. OpenTelemetry biểu diễn thời gian span theo Unix epoch nanoseconds trong mô hình dữ liệu OTLP. Unix epoch là mốc `1970-01-01T00:00:00Z`; hậu tố `Z` biểu thị UTC. Mỗi span cũng có duration, thường được tính từ end time trừ start time.

Ví dụ một span bắt đầu tại `2026-12-08T09:15:20+07:00` và kết thúc tại `2026-12-08T09:15:21.250+07:00`:

- Thời điểm bắt đầu tương ứng `2026-12-08T02:15:20Z`.
- Thời điểm kết thúc tương ứng `2026-12-08T02:15:21.250Z`.
- Duration là 1.250 ms.

Hai cách biểu diễn đầu tiên là cùng một thời điểm tuyệt đối. `+07:00` chỉ độ lệch so với UTC; `Z` là UTC. Múi giờ không làm thay đổi thời điểm thực tế, nhưng làm thay đổi giờ trên đồng hồ mà người đọc nhìn thấy.

Trace có thể chứa span được tạo trên nhiều máy, container hoặc khu vực địa lý. Mỗi tiến trình lấy thời gian từ đồng hồ hệ thống của nó. Nếu đồng hồ chưa được đồng bộ, timestamp giữa các span có thể lệch nhau, làm timeline trông như child span bắt đầu trước parent hoặc duration không hợp lý. Vì vậy, tra cứu theo thời gian cần xem cả múi giờ và chất lượng đồng hồ.

## 2. Khoảng thời gian tương đối

Khoảng tương đối được tính dựa trên thời điểm hiện tại lúc thực hiện truy vấn. Ví dụ:

| Khoảng chọn | Ý nghĩa |
|---|---|
| 5 phút gần nhất | Từ thời điểm hiện tại trừ 5 phút đến hiện tại |
| 15 phút gần nhất | Từ hiện tại trừ 15 phút đến hiện tại |
| 1 giờ gần nhất | Từ hiện tại trừ 1 giờ đến hiện tại |
| 6 giờ gần nhất | Từ hiện tại trừ 6 giờ đến hiện tại |
| 24 giờ gần nhất | Từ hiện tại trừ 24 giờ đến hiện tại |

Tên preset và lựa chọn có thể khác theo phiên bản giao diện Jaeger. Điểm quan trọng là mốc kết thúc tiếp tục thay đổi theo thời gian. Nếu chạy cùng một truy vấn “15 phút gần nhất” ở hai thời điểm khác nhau, hai lần truy vấn không dùng cùng khoảng dữ liệu.

### Khi nào nên dùng khoảng tương đối?

- Điều tra lỗi vừa xảy ra hoặc đang tiếp diễn.
- Kiểm tra một lần deploy vừa hoàn tất.
- Xác minh ứng dụng vừa gửi trace mẫu.
- Theo dõi một dịch vụ đang có latency hoặc error tăng.
- Mở rộng dần cửa sổ tìm kiếm khi chưa biết chính xác thời điểm sự cố.

Ví dụ, sau khi gửi một request thử nghiệm, chọn 15 phút gần nhất, lọc theo service name rồi tìm trace. Nếu không có kết quả, mở rộng lên 1 giờ và xác minh đồng hồ máy phát trace. Không nên lập tức kết luận OTLP ingest lỗi khi cửa sổ tìm kiếm có thể đã bỏ qua thời điểm request.

### Giới hạn của khoảng tương đối

Khoảng tương đối thay đổi theo thời điểm truy vấn và không tự lưu lại mốc thời gian cố định. Khi chia sẻ kết quả điều tra, hãy ghi lại thời điểm thực hiện truy vấn và khoảng tuyệt đối tương ứng. Ví dụ, thay vì chỉ ghi “tìm trong 30 phút gần nhất”, hãy ghi “truy vấn lúc 10:30 UTC+07, từ 10:00 đến 10:30 UTC+07 ngày 08/12/2026”.

Khoảng tương đối cũng không bảo đảm dữ liệu đã sẵn sàng. Ứng dụng có thể tạo span ở thời điểm T, nhưng exporter, Collector, Kafka hoặc storage chỉ ghi xong sau T vài giây hoặc vài phút. Nếu truy vấn ngay lập tức chưa thấy trace, hãy chờ trong giới hạn hợp lý rồi thử lại và kiểm tra exporter/storage errors.

## 3. Khoảng thời gian tuyệt đối

Khoảng tuyệt đối dùng hai mốc cố định: start và end. Ví dụ:

~~~text
Start: 2026-12-08 09:00:00 +07:00
End:   2026-12-08 09:30:00 +07:00
Timezone: Asia/Ho_Chi_Minh
~~~

Khoảng này tương đương:

~~~text
Start: 2026-12-08T02:00:00Z
End:   2026-12-08T02:30:00Z
~~~

Nên dùng khoảng tuyệt đối khi:

- Điều tra sự cố có thời điểm bắt đầu và kết thúc được ghi trong incident timeline.
- Đối chiếu trace với log, metric, audit event hoặc lịch triển khai.
- So sánh cùng một khoảng giữa hai phiên bản ứng dụng.
- Lưu lại truy vấn trong báo cáo sự cố để người khác chạy lại.
- Phân tích dữ liệu của một ngày hoặc một ca trực cụ thể.

Khi nhập thời điểm, luôn xác định múi giờ. Chuỗi `2026-12-08 09:00:00` không chứa thông tin timezone nên có thể bị hiểu khác nhau giữa máy người dùng, trình duyệt, server và công cụ chuyển đổi. Dùng timestamp có offset như `2026-12-08T09:00:00+07:00` hoặc UTC `2026-12-08T02:00:00Z` để tránh mơ hồ.

### Chọn biên thời gian có chủ đích

Nếu sự cố được ghi nhận xảy ra từ 09:12 đến 09:18, có thể bắt đầu bằng cửa sổ rộng hơn, chẳng hạn 09:07 đến 09:23. Sau khi tìm thấy trace, thu hẹp dần để xem các span liên quan. Khoảng đệm giúp bù cho sai số đồng hồ, thời gian request kéo dài, ingest delay và khác biệt về cách các công cụ làm tròn timestamp.

Đừng đặt start và end trùng nhau hoặc quá sát nhau khi chưa biết độ chính xác của timestamp và cách Query service xử lý biên. Nếu không thấy trace ở cửa sổ hẹp, hãy mở rộng trước khi điều chỉnh sampling hoặc storage.

## 4. Múi giờ: UTC, giờ địa phương và offset

UTC là chuẩn thuận tiện để trao đổi thời gian giữa nhiều hệ thống. Múi giờ địa phương là cách hiển thị thời gian theo quy tắc của một khu vực. Offset như `+07:00` thể hiện chênh lệch so với UTC tại thời điểm cụ thể.

| Cách ghi | Ví dụ | Ý nghĩa |
|---|---|---|
| UTC với Z | `2026-12-08T02:00:00Z` | Mốc thời gian UTC |
| Offset cố định | `2026-12-08T09:00:00+07:00` | Cùng mốc trên, hiển thị với offset +07:00 |
| Tên múi giờ IANA | `Asia/Ho_Chi_Minh` | Khu vực và quy tắc timezone theo cơ sở dữ liệu múi giờ |
| Local time không offset | `2026-12-08 09:00:00` | Mơ hồ nếu không biết timezone của nguồn |

Tên múi giờ IANA hữu ích khi xử lý lịch sử hoặc tương lai có quy tắc daylight saving time (DST). Offset cố định `+01:00` không thay thế được tên khu vực như `Europe/Paris`, vì offset của khu vực có thể đổi theo mùa. Việt Nam hiện dùng UTC+07:00 và không áp dụng DST, nhưng trace có thể đến từ dịch vụ ở khu vực khác.

### Giao diện Jaeger hiển thị theo múi giờ nào?

Giao diện web có thể hiển thị thời gian theo múi giờ của trình duyệt hoặc theo cách định dạng của phiên bản UI. Không giả định mọi người xem đều thấy cùng một giờ trên màn hình. Khi đối chiếu ảnh chụp hoặc chia sẻ kết quả:

1. Ghi timezone của máy/trình duyệt đang dùng.
2. Ghi timestamp có offset hoặc UTC trong incident note.
3. Nếu UI có lựa chọn timezone, ghi rõ lựa chọn đó.
4. So sánh thời điểm tuyệt đối thay vì chỉ so chuỗi giờ hiển thị.

Hai người ở hai múi giờ khác nhau có thể nhìn thấy giờ khác nhau nhưng vẫn đang xem cùng một trace. Hãy đối chiếu trace ID và mốc UTC để xác nhận.

## 5. Daylight saving time và giờ bị lặp hoặc không tồn tại

Một số khu vực đổi đồng hồ theo DST. Khi chuyển sang giờ mùa hè, một khoảng giờ địa phương có thể không tồn tại; khi quay lại giờ chuẩn, một khoảng giờ có thể xuất hiện hai lần. Ví dụ ở một số khu vực châu Âu, `02:30` trong ngày chuyển đổi có thể không tồn tại hoặc có hai thời điểm tuyệt đối khác nhau tùy chiều chuyển đổi.

Nếu chỉ ghi `2026-10-25 02:30`, người đọc có thể không xác định được mốc nào. Cần lưu:

- Ngày giờ địa phương.
- Tên timezone IANA.
- Offset tại thời điểm đó.
- UTC timestamp tương ứng nếu cần đối chiếu nhiều hệ thống.

Với sự cố ở khu vực có DST, không tự cộng/trừ một giờ để đổi múi giờ. Dùng thư viện timezone có dữ liệu IANA cập nhật để chuyển đổi. Nếu một nguồn log ghi local time không offset, cần tìm cấu hình timezone của host hoặc ứng dụng trước khi đối chiếu với trace.

## 6. Chuyển đổi thời gian để đối chiếu

### Ví dụ JavaScript

JavaScript `Date` biểu diễn một thời điểm tuyệt đối. `toISOString()` trả về chuỗi UTC:

~~~javascript
const localWithOffset = "2026-12-08T09:00:00+07:00";
const instant = new Date(localWithOffset);

console.log(instant.toISOString());
// 2026-12-08T02:00:00.000Z
~~~

Không tạo Date từ chuỗi local time không có offset nếu cần tái lập giữa máy. Cách parse chuỗi không timezone có thể phụ thuộc môi trường thực thi.

### Ví dụ PowerShell

~~~powershell
$local = [DateTimeOffset]::Parse("2026-12-08T09:00:00+07:00")
$local.UtcDateTime.ToString("o")
~~~

`DateTimeOffset` giữ offset cùng thời điểm, phù hợp để chuyển đổi giữa giờ địa phương và UTC. Tránh dùng `DateTime` không có Kind rõ ràng khi xử lý dữ liệu từ nhiều timezone.

### Ví dụ Java

~~~java
OffsetDateTime local = OffsetDateTime.parse("2026-12-08T09:00:00+07:00");
Instant utc = local.toInstant();

System.out.println(utc);
// 2026-12-08T02:00:00Z
~~~

Nếu cần áp dụng quy tắc DST theo khu vực, dùng `ZonedDateTime` cùng `ZoneId` như `ZoneId.of("Europe/Paris")`, thay vì tự gắn một offset cố định.

## 7. Khoảng thời gian trên Jaeger UI

Quy trình tra cứu cơ bản:

1. Mở Jaeger UI của môi trường cần điều tra.
2. Chọn service cần tìm.
3. Chọn operation nếu đã biết endpoint hoặc thao tác.
4. Chọn khoảng tương đối hoặc nhập khoảng tuyệt đối.
5. Đặt các điều kiện bổ sung như duration, tags hoặc trạng thái nếu giao diện hỗ trợ.
6. Chạy tìm kiếm và xem danh sách trace.
7. Mở trace, kiểm tra timestamp của span gốc và span con.
8. Ghi trace ID cùng khoảng thời gian đã dùng.

Nếu chưa biết thời điểm chính xác, bắt đầu với một khoảng tương đối rộng. Sau khi tìm được trace phù hợp, ghi lại timestamp của span gốc và chuyển thành khoảng tuyệt đối có offset để tái lập.

Khi một trace đi qua nhiều dịch vụ, thời gian bắt đầu của root span thường là điểm tham chiếu hữu ích. Tuy nhiên, không phải mọi trace đều có một root span quan sát được: một phần có thể bị sampling, propagation bị đứt hoặc trace bắt đầu ở hệ thống bên ngoài. Hãy tìm thêm theo service con và mở rộng cửa sổ nếu cần.

## 8. Query API và đơn vị timestamp

Jaeger Query API có các tham số thời gian để giới hạn kết quả. Ở API tìm trace truyền thống, `start` và `end` thường được biểu diễn bằng Unix timestamp microseconds; `lookback` là khoảng thời gian tương đối. Cách dùng, đơn vị và endpoint cần được xác minh theo API version của Jaeger v2 đang triển khai.

Ví dụ minh họa dạng truy vấn:

~~~text
GET /api/traces?service=orders-java&start=<start-unix-microseconds>&end=<end-unix-microseconds>&limit=20
~~~

Không truyền Unix milliseconds hoặc nanoseconds vào tham số yêu cầu microseconds. Sai đơn vị có thể làm mốc thời gian lệch hàng nghìn hoặc hàng triệu lần và trả về rỗng. Đừng suy luận đơn vị chỉ từ số chữ số; đọc tài liệu API đúng release hoặc kiểm tra request mà UI gửi.

Một số endpoint hỗ trợ `lookback` hoặc các bộ lọc duration/tags; cú pháp có thể khác giữa phiên bản. Nếu UI tìm thấy trace nhưng truy vấn API tùy chỉnh không thấy, so sánh:

- Endpoint và API version.
- service/operation filter.
- start/end hoặc lookback.
- Đơn vị timestamp.
- URL encoding của tham số.
- Authentication, tenant header hoặc query limit.

### Tính Unix timestamp microseconds

Ví dụ Java:

~~~java
Instant instant = Instant.parse("2026-12-08T02:00:00Z");
long epochMicros = instant.getEpochSecond() * 1_000_000L
        + instant.getNano() / 1_000L;
~~~

Ví dụ JavaScript:

~~~javascript
const epochMicros = BigInt(Date.parse("2026-12-08T02:00:00Z")) * 1000n;
console.log(epochMicros.toString());
~~~

`Date` trong JavaScript có độ chính xác milliseconds; phép nhân lên microseconds không tạo ra độ chính xác microseconds thật. Dùng cách này để chuyển mốc millisecond-resolution, không dùng để khôi phục phần microseconds đã mất.

## 9. Độ chính xác timestamp và duration

Các hệ thống có thể ghi thời gian với độ chính xác khác nhau:

- Ứng dụng có thể tạo timestamp nanoseconds.
- Log có thể chỉ ghi milliseconds.
- UI có thể hiển thị milliseconds hoặc ít chữ số hơn.
- Query API có thể nhận tham số microseconds.
- Storage có thể lập chỉ mục hoặc so sánh theo độ chính xác riêng.

Khi so sánh, hãy giữ độ chính xác cao nhất có sẵn trong nguồn gốc và chỉ làm tròn khi hiển thị. Nếu log ghi `09:15:20.123` còn trace ghi `09:15:20.123456789`, hai mốc có thể cùng một sự kiện; phần khác biệt có thể do độ phân giải của log.

Duration được tính từ timestamp của cùng span. Nếu start/end đến từ đồng hồ khác nhau hoặc timestamp bị chuyển đổi sai đơn vị, duration có thể âm hoặc lớn bất thường. Không dùng duration bất thường làm bằng chứng duy nhất cho lỗi hệ thống; kiểm tra clock synchronization, instrumentation và timestamp source.

## 10. Đồng bộ đồng hồ và clock skew

Trace phân tán phụ thuộc đồng hồ trên nhiều máy. Hãy dùng NTP hoặc dịch vụ đồng bộ thời gian được tổ chức hỗ trợ và theo dõi trạng thái đồng bộ trên node, VM và host. Container thường dùng clock của kernel host, nhưng các môi trường ảo hóa hoặc node gặp sự cố vẫn có thể lệch.

Dấu hiệu clock skew:

- Span con có start time sớm hơn parent một khoảng bất hợp lý.
- Timeline của trace đảo thứ tự dù quan hệ parent-child vẫn đúng.
- Duration của span âm hoặc không khớp log ứng dụng.
- Trace của cùng request xuất hiện ngoài cửa sổ sự cố dự kiến.
- Nhiều pod trên cùng node có sai lệch thời gian tương tự.

Khi gặp dấu hiệu này:

1. Ghi lại timestamp và trace ID cụ thể.
2. Kiểm tra giờ UTC và trạng thái NTP của các host liên quan.
3. So sánh log ứng dụng, metric và trace bằng mốc UTC.
4. Kiểm tra timezone của process/container và cách ứng dụng tạo timestamp.
5. Sửa đồng hồ hoặc instrumentation trước khi diễn giải lại latency.

Không cộng một độ lệch thủ công vào mọi span để “sửa” trace trong lúc điều tra nếu chưa xác định nguồn sai lệch. Việc đó có thể che giấu lỗi gốc và làm sai dữ liệu lịch sử.

## 11. Ingest delay, retention và khoảng tìm kiếm

Thời điểm span được tạo không nhất thiết là thời điểm trace có thể truy vấn. Dữ liệu có thể đi qua SDK queue, OTLP receiver, processor, Kafka, ingester, storage write và index. Độ trễ ở một tầng khiến trace xuất hiện muộn so với timestamp của span.

Khi điều tra:

- Nếu request vừa xảy ra, đợi một khoảng ngắn rồi truy vấn lại.
- Nếu có Kafka, kiểm tra consumer lag và thời điểm ingester ghi storage.
- Nếu exporter retry, kiểm tra lỗi và hàng đợi.
- Nếu storage có indexing delay, phân biệt write thành công với query đã thấy dữ liệu.
- Nếu dữ liệu đã quá retention, truy vấn đúng thời gian vẫn không trả kết quả.

Retention giới hạn thời gian trace còn khả dụng trong backend. Một khoảng tuyệt đối cũ hơn retention có thể trả về rỗng dù ingest trước đó thành công. Khoảng tương đối quá rộng cũng có thể tăng tải truy vấn và làm kết quả khó phân tích. Chọn cửa sổ phù hợp với retention và mục tiêu điều tra.

Không nhầm time range của truy vấn với retention. Thu hẹp khoảng tìm kiếm chỉ giới hạn kết quả trả về; nó không xóa dữ liệu. Thay đổi retention là cấu hình lưu trữ riêng và có thể ảnh hưởng dữ liệu đã lưu.

## 12. Quy trình điều tra khi không tìm thấy trace

Khi một trace không xuất hiện, làm theo trình tự:

1. **Xác định thời điểm sự kiện:** lấy timestamp từ log hoặc incident timeline và ghi rõ timezone.
2. **Chuyển sang UTC:** giữ lại cả giờ địa phương có offset và UTC tương ứng.
3. **Mở rộng cửa sổ:** dùng khoảng tương đối rộng hoặc absolute range có buffer trước/sau sự kiện.
4. **Xác nhận bộ lọc:** chọn đúng service.name, operation và tags; thử bỏ bớt điều kiện.
5. **Kiểm tra trace ID:** nếu ứng dụng hoặc log có trace ID, tìm trực tiếp theo ID khi API/UI hỗ trợ.
6. **Kiểm tra sampling:** xác định SDK head sampler hoặc Collector tail sampler có thể đã loại trace không.
7. **Kiểm tra ingest:** xem receiver accepted/refused, exporter failures, Kafka lag và storage write.
8. **Kiểm tra clock:** đối chiếu timestamp của các service và node.
9. **Kiểm tra retention/index:** xác nhận dữ liệu còn được lưu và đã sẵn sàng truy vấn.
10. **Lưu truy vấn tái lập:** ghi start/end UTC, timezone hiển thị, filter, trace ID và thời điểm chạy.

Một trace có thể bắt đầu trước khoảng tìm kiếm nhưng có span nằm trong khoảng đó. Cách Query service lọc theo thời gian phụ thuộc implementation và điều kiện truy vấn; khi không chắc, hãy mở rộng khoảng để bao phủ toàn bộ request thay vì giả định mọi truy vấn chỉ xét start time của root span.

## 13. Ví dụ thực tế: đối chiếu sự cố theo giờ địa phương

Giả sử đội vận hành nhận báo cáo “checkout lỗi khoảng 09:10 sáng ngày 08/12/2026” từ một người dùng ở Việt Nam. Người điều tra cần:

1. Xác nhận báo cáo dùng giờ Việt Nam (UTC+07:00).
2. Chọn khoảng ban đầu 09:00–09:20 UTC+07:00.
3. Ghi khoảng UTC tương ứng 02:00–02:20Z.
4. Chọn service `checkout-api`, tìm operation liên quan tới checkout và lọc status/error nếu giao diện hỗ trợ.
5. Nếu không có kết quả, mở rộng lên 08:50–09:30 UTC+07:00.
6. Đối chiếu log của checkout, payment và database theo UTC.
7. Khi tìm được trace, lưu trace ID, root span timestamp và khoảng tuyệt đối dùng để tìm.

Nếu payment chạy ở một khu vực có DST hoặc log từ hệ thống khác ghi local time không offset, phải xác định timezone của nguồn đó trước khi đối chiếu. Không mặc định mọi timestamp trong log đều theo giờ Việt Nam chỉ vì người báo cáo ở Việt Nam.

## 14. Checklist khi ghi lại một truy vấn

Một bản ghi truy vấn có thể tái lập nên chứa:

| Trường | Ví dụ |
|---|---|
| Jaeger environment | `production-eu` |
| Service | `checkout-api` |
| Operation | `POST /checkout` |
| Time range type | Absolute |
| Start | `2026-12-08T02:00:00Z` |
| End | `2026-12-08T02:20:00Z` |
| Display timezone | `Asia/Ho_Chi_Minh` |
| Filters | `status=ERROR`, duration nếu có |
| Trace ID | ID lấy từ kết quả |
| Query time | Thời điểm thực hiện truy vấn |
| Retention context | Backend còn giữ dữ liệu của khoảng này |

Trước khi chia sẻ ảnh UI, ghi rõ timezone hiển thị và khoảng UTC. Nếu chỉ gửi ảnh có giờ địa phương mà không có offset, người khác có thể tìm sai cửa sổ dữ liệu.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy trace vừa gửi | Khoảng tìm kiếm kết thúc trước khi ingest/index hoàn tất | Chờ một chút, mở rộng time range và kiểm tra exporter/storage |
| Trace chỉ xuất hiện khi mở cửa sổ rộng | Khoảng ban đầu quá hẹp hoặc timestamp lệch | Dùng absolute range có buffer, kiểm tra clock |
| Hai người thấy giờ khác nhau | UI hiển thị theo timezone khác nhau | Đối chiếu UTC và timezone trình duyệt |
| Truy vấn API trả rỗng nhưng UI có dữ liệu | Sai đơn vị start/end hoặc khác filter | Kiểm tra API version, đơn vị microseconds và request UI |
| Sự cố qua nửa đêm bị chia sai ngày | Nhầm timezone hoặc dùng local time không offset | Chuyển đổi bằng timezone IANA và ghi UTC |
| Trace có timeline đảo thứ tự | Clock skew hoặc timestamp instrumentation sai | Kiểm tra NTP và timestamp source |
| Trace cũ không còn tìm thấy | Dữ liệu đã hết retention | Kiểm tra retention và backend |
| Truy vấn quá rộng chậm | Quá nhiều dữ liệu phải tìm hoặc index/backend quá tải | Thu hẹp thời gian và thêm service/operation filter |
| Kết quả khác giữa hai lần dùng “last 15m” | Khoảng tương đối đã dịch chuyển | Lưu start/end tuyệt đối của lần đầu |

## 16. Checklist vận hành

Trước khi kết luận trace không tồn tại:

- Xác định rõ truy vấn dùng khoảng tương đối hay tuyệt đối.
- Ghi start/end kèm offset hoặc UTC.
- Xác nhận timezone của trình duyệt và nguồn log.
- Kiểm tra DST nếu dữ liệu đến từ khu vực có thay đổi giờ mùa.
- Xác nhận đơn vị timestamp khi dùng Query API.
- Mở rộng cửa sổ để bù ingest delay, clock skew và duration request.
- Kiểm tra service, operation, tags và trace ID.
- Xác nhận sampling không loại trace trước storage.
- Kiểm tra retention và indexing của backend.
- Lưu truy vấn và trace ID để người khác tái lập.

## 17. Kết luận

Khoảng tương đối giúp điều tra nhanh sự cố đang diễn ra; khoảng tuyệt đối giúp lưu và tái lập truy vấn. Cả hai chỉ chính xác khi người vận hành hiểu mốc thời gian, offset và timezone. Dùng UTC để trao đổi giữa hệ thống, lưu timezone IANA hoặc offset khi cần diễn giải giờ địa phương, và kiểm tra DST đối với dữ liệu từ khu vực có đổi giờ.

Khi trace không xuất hiện, hãy mở rộng cửa sổ trước, xác minh bộ lọc và đơn vị timestamp, sau đó lần theo sampling, ingest, storage và retention. Ghi lại start/end UTC, timezone hiển thị, trace ID và thời điểm truy vấn sẽ giúp nhóm khác tái hiện đúng kết quả mà không phụ thuộc vào đồng hồ hoặc múi giờ của người thực hiện lần đầu.
