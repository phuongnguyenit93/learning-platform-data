# Xử lý đồng hồ lệch và dữ liệu đến muộn

Một cảnh báo chỉ đáng tin cậy khi thời gian gắn với dữ liệu phản ánh đúng thời điểm sự việc xảy ra và hệ thống đã nhận đủ dữ liệu để đánh giá. Đồng hồ giữa các máy có thể lệch nhau; một sự kiện có thể được gửi qua hàng đợi hoặc mạng với độ trễ; một bản ghi cũ có thể đến sau bản ghi mới. Nếu không phân biệt các tình huống này, hệ thống có thể sắp xếp sai thứ tự sự kiện, tính sai cửa sổ SLI, phát hiện sự cố quá muộn hoặc kết luận dịch vụ đã phục hồi khi dữ liệu vẫn chưa đầy đủ.

Trong DEVOPS_ALERTING_STRATEGY, chất lượng thời gian là một phần của chất lượng tín hiệu vận hành. Cần xác định timestamp nào biểu diễn thời điểm nghiệp vụ, timestamp nào biểu diễn thời điểm hệ thống quan sát hoặc tiếp nhận; đồng bộ đồng hồ của các thành phần; đo độ trễ dữ liệu; và quy định cách xử lý sự kiện đến muộn hoặc sai thứ tự. Những quy tắc này giúp cảnh báo dựa trên SLO phản ánh đúng tác động tới người dùng và giúp đội trực điều tra được diễn biến thực tế.

## 1. Phân biệt đồng hồ lệch, dữ liệu đến muộn và dữ liệu sai thứ tự

Ba hiện tượng thường xuất hiện cùng lúc nhưng có nguyên nhân và cách xử lý khác nhau:

| Hiện tượng | Biểu hiện | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|---|
| Đồng hồ lệch (clock skew) | Timestamp của hai máy không khớp với thời gian thực hoặc chênh nhau bất thường | Đồng bộ NTP/PTP lỗi, máy ngủ hoặc mất kết nối, cấu hình sai, đồng hồ ảo hóa bị trôi | Đồng bộ và giám sát độ lệch; kiểm tra nguồn thời gian và timestamp tại nơi phát |
| Dữ liệu đến muộn (late arrival) | Sự kiện xảy ra trước nhưng hệ thống nhận được sau thời điểm xử lý dự kiến | Mạng chậm, retry, hàng đợi tồn, batch, collector hoặc backend quá tải | Đo ingestion lag; đặt watermark và giới hạn độ trễ chấp nhận; cập nhật kết quả khi dữ liệu muộn được phép |
| Dữ liệu sai thứ tự (out of order) | Bản ghi có thời điểm xảy ra cũ hơn được nhận sau bản ghi mới hơn | Nhiều producer, phân vùng hàng đợi, retry, xử lý song song, đồng hồ lệch | Sắp xếp theo event time trong phạm vi có thể; dùng khóa, phiên bản và quy tắc cập nhật xác định |

Ví dụ: dịch vụ thanh toán ghi nhận giao dịch A lúc 10:00:01 và giao dịch B lúc 10:00:03. Do A bị retry khi gửi qua mạng, backend nhận B lúc 10:00:04 nhưng chỉ nhận A lúc 10:00:12. Đây là dữ liệu đến muộn và sai thứ tự nhận. Nếu máy phát sự kiện còn nhanh hơn máy nhận 40 giây, timestamp A có thể nằm trong tương lai so với máy nhận; đó là dấu hiệu clock skew. Cần phân tích cả timestamp sự kiện và thời điểm quan sát để không nhầm một lỗi đồng hồ với một đường truyền chậm.

Không thể suy ra đồng hồ lệch chỉ từ việc bản ghi đến muộn. Tương tự, không thể kết luận pipeline chậm chỉ vì hai timestamp khác nhau nếu chúng mô tả hai mốc thời gian khác nhau. Trước khi đặt ngưỡng, phải định nghĩa chính xác từng mốc và cách đo.

## 2. Chọn và ghi nhận timestamp có ý nghĩa

Một bản ghi có thể có nhiều timestamp. Ít nhất nên phân biệt:

- **Event time:** thời điểm sự việc xảy ra tại nguồn nghiệp vụ hoặc nơi phát sinh dữ liệu.
- **Observed time:** thời điểm một collector hoặc thành phần quan sát nhìn thấy sự kiện.
- **Ingestion time:** thời điểm dữ liệu được tiếp nhận vào pipeline hoặc backend lưu trữ.
- **Processing time:** thời điểm một tác vụ xử lý bản ghi.
- **Emission time:** thời điểm producer phát bản ghi ra khỏi tiến trình, nếu hệ thống cần theo dõi riêng.

Các tên trường cụ thể phụ thuộc schema. Điều quan trọng là không ghi nhiều mốc khác nhau vào một trường `timestamp` mà không quy định ý nghĩa. Khi cần tính độ trễ, phải chọn đúng hai mốc có quan hệ rõ ràng, ví dụ `observed_time - event_time` để ước lượng tuổi dữ liệu tại collector hoặc `ingestion_time - observed_time` để đo thời gian vận chuyển từ collector tới backend.

Ví dụ một event có cấu trúc:

```json
{
  "event_id": "payment-evt-8421",
  "event_type": "payment.authorized",
  "event_time": "2026-12-01T03:00:01.250Z",
  "observed_time": "2026-12-01T03:00:02.010Z",
  "ingestion_time": "2026-12-01T03:00:02.430Z",
  "producer": "payment-service",
  "service_version": "2.8.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Các thời điểm trong ví dụ dùng UTC. Chênh lệch giữa `observed_time` và `event_time` khoảng 760 ms; chênh lệch giữa `ingestion_time` và `observed_time` khoảng 420 ms. Hai con số đo hai đoạn khác nhau của pipeline. Nếu `event_time` được tạo bởi đồng hồ không đáng tin cậy, phép trừ đầu tiên bao gồm cả clock skew và độ trễ thực tế; không nên gọi toàn bộ kết quả đó là network latency.

### Chuẩn hóa múi giờ và định dạng

Lưu timestamp theo một quy ước thống nhất, thường là UTC với định dạng có múi giờ rõ ràng, chẳng hạn RFC 3339. Không lưu giờ địa phương mà bỏ thông tin múi giờ. Khi hiển thị cho con người, có thể chuyển sang múi giờ địa phương ở lớp giao diện; phép tính và lưu trữ nên dùng mốc thời gian chuẩn.

Tránh dùng chuỗi thời gian không có offset như `2026-12-01 10:00:00`, vì cùng chuỗi đó có thể đại diện cho các thời điểm khác nhau. Xử lý daylight saving time (DST) ở lớp hiển thị hoặc lịch nghiệp vụ, không tự cộng trừ giờ thủ công trong pipeline. Kiểm tra độ chính xác timestamp: một nguồn chỉ có độ chính xác đến giây không nên bị diễn giải như có độ chính xác mili giây.

### Đồng hồ tường và đồng hồ đơn điệu

Đồng hồ tường (wall clock) biểu diễn thời điểm lịch, phù hợp để ghi event time và đối chiếu với các hệ thống khác. Đồng hồ đơn điệu (monotonic clock) chỉ dùng để đo khoảng thời gian trôi qua trong cùng môi trường tiến trình; nó không bị điều chỉnh lùi hoặc tiến theo đồng bộ giờ như đồng hồ tường. Khi đo thời lượng một request, timeout hoặc khoảng chạy tác vụ, hãy ưu tiên monotonic clock. Khi ghi thời điểm sự kiện để tương quan liên hệ thống, dùng wall clock đã được đồng bộ.

Không lấy hiệu của hai timestamp wall clock từ hai máy khác nhau làm phép đo latency chính xác nếu chưa biết độ lệch đồng hồ. Với thời lượng nội bộ của một tiến trình, đo bằng monotonic clock sẽ tránh việc đồng hồ hệ thống được điều chỉnh giữa lúc bắt đầu và kết thúc làm kết quả âm hoặc bất thường.

## 3. Đồng bộ và giám sát đồng hồ của hệ thống

Network Time Protocol (NTP) thường được dùng để đồng bộ thời gian giữa máy chủ. Chrony là một triển khai phổ biến trên Linux để đồng bộ với các nguồn NTP và theo dõi trạng thái nguồn thời gian. Precision Time Protocol (PTP) có thể cần thiết trong môi trường yêu cầu độ chính xác cao và có hạ tầng hỗ trợ. Chọn giải pháp theo yêu cầu chính xác, độ trễ mạng và khả năng vận hành; không mặc định mọi workload đều cần PTP.

Các nguyên tắc vận hành quan trọng:

1. Dùng nguồn thời gian đáng tin cậy và cấu hình nhất quán cho các node, container host, máy ảo và thiết bị liên quan.
2. Theo dõi trạng thái đồng bộ, nguồn đang được chọn, độ lệch ước lượng, tần suất điều chỉnh và tình trạng mất kết nối nguồn thời gian.
3. Cảnh báo khi độ lệch vượt ngưỡng có ý nghĩa với nghiệp vụ hoặc khi máy không còn đồng bộ trong khoảng thời gian quy định.
4. Kiểm tra timezone và cấu hình đồng hồ của hệ điều hành; tránh để từng ứng dụng tự đặt múi giờ hoặc tự sửa timestamp theo cách khác nhau.
5. Xác định cách xử lý khi đồng hồ nhảy tiến hoặc lùi, đặc biệt với job định kỳ, token có thời hạn, cache, khóa phân tán và dữ liệu có thứ tự.

Ví dụ trên Linux với Chrony, lệnh `chronyc tracking` và `chronyc sources -v` giúp người vận hành kiểm tra trạng thái đồng bộ và nguồn thời gian. Tên lệnh và quyền truy cập phụ thuộc bản phân phối và cấu hình. Không dùng một lần chạy lệnh thành công làm bằng chứng đồng hồ luôn đúng; cần thu thập trạng thái liên tục và cảnh báo khi mất đồng bộ.

Một ngưỡng clock skew phải dựa trên độ chính xác mà hệ thống cần. Nếu quy trình thanh toán yêu cầu đối chiếu thứ tự trong vài giây, ngưỡng vài phút là quá rộng. Nếu hệ thống batch chỉ cần báo cáo theo ngày, mức lệch mili giây có thể không có ý nghĩa. Ghi rõ đơn vị, nguồn đo, thời gian duy trì và hành động khi vi phạm.

## 4. Event time, processing time và cửa sổ xử lý

Trong xử lý luồng dữ liệu, event time mô tả lúc sự kiện xảy ra; processing time mô tả lúc hệ thống đang xử lý nó. Hai mốc có thể khác nhau đáng kể. Ví dụ, một giao dịch được phát sinh lúc 10:00 nhưng bị giữ trong hàng đợi và chỉ được xử lý lúc 10:07. Nếu tính tỷ lệ giao dịch theo processing time, sự kiện sẽ bị xếp vào cửa sổ 10:07 dù về nghiệp vụ nó thuộc cửa sổ 10:00.

Lựa chọn thời gian phụ thuộc câu hỏi:

| Nhu cầu | Mốc thời gian nên dùng | Lý do |
|---|---|---|
| Đo lúc người dùng thực hiện giao dịch | Event time từ nguồn nghiệp vụ đáng tin cậy | Phản ánh thời điểm hành động xảy ra |
| Đo độ trễ xử lý nội bộ | Thời lượng bằng monotonic clock hoặc cặp mốc trong cùng một clock domain | Không bị nhầm với độ lệch đồng hồ giữa máy |
| Đo độ tươi của dữ liệu trong pipeline | Event time so với observed/ingestion time, có xét clock skew | Cho biết dữ liệu cũ đến hệ thống muộn đến đâu |
| Đo tải của worker hoặc tốc độ tiêu thụ hàng đợi | Processing time và thời gian chờ trong queue | Phản ánh năng lực xử lý hiện tại |
| Đối chiếu sự cố giữa nhiều dịch vụ | Timestamp UTC đã đồng bộ và trace context | Giúp dựng dòng thời gian liên hệ thống |

### Tumbling, sliding và session windows

Window là khoảng thời gian dùng để nhóm sự kiện khi tính toán. Tumbling window chia thời gian thành các khoảng cố định, không chồng lấp; sliding window trượt theo bước nhỏ và có thể chồng lấp; session window nhóm hoạt động dựa trên khoảng thời gian không có sự kiện. Ví dụ, tính tỷ lệ thanh toán thành công theo mỗi phút có thể dùng tumbling window; theo dõi tỷ lệ lỗi trong 5 phút gần nhất cập nhật mỗi 30 giây có thể dùng sliding window.

Với cảnh báo SLO, cửa sổ phải phù hợp với mục tiêu và lượng lưu lượng. Cửa sổ quá ngắn dễ dao động khi ít mẫu; cửa sổ quá dài làm chậm phát hiện. Nếu dữ liệu đến muộn, phép tính trên event time có thể cần chờ thêm trước khi coi cửa sổ đã hoàn tất.

## 5. Watermark và allowed lateness

Watermark là ước lượng tiến độ event time của một luồng: nó cho biết hệ thống tin rằng phần lớn sự kiện có thời điểm nhỏ hơn một mốc đã có thể đến. Watermark không phải cam kết tuyệt đối rằng sẽ không còn sự kiện cũ hơn. Một producer mất kết nối, phân vùng hàng đợi bị kẹt hoặc retry kéo dài vẫn có thể đưa dữ liệu cũ tới sau watermark.

Allowed lateness là khoảng thời gian bổ sung mà hệ thống chấp nhận cập nhật kết quả của một window sau khi watermark đã đi qua mốc kết thúc của window đó. Cách triển khai cụ thể phụ thuộc engine xử lý luồng. Khi chọn giá trị, cần cân bằng giữa độ trễ của kết quả, khả năng chấp nhận dữ liệu muộn và chi phí giữ trạng thái.

Ví dụ: hệ thống tính số giao dịch theo event time trong cửa sổ 1 phút. Watermark hiện tại là 10:05:00 và cấu hình cho phép dữ liệu muộn thêm 2 phút. Một event có event time 10:04:40 đến lúc 10:06:10 vẫn có thể cập nhật kết quả của cửa sổ 10:04–10:05. Sau khi hết thời gian cho phép, event đó có thể bị loại, đưa vào luồng xử lý muộn riêng hoặc được xử lý bằng quy trình backfill tùy chính sách.

Không chọn allowed lateness chỉ theo cảm tính. Hãy đo phân bố ingestion lag trong điều kiện bình thường và khi có sự cố, xem xét mục tiêu thời gian phát cảnh báo, dung lượng trạng thái, thời gian lưu dữ liệu và mức độ cần sửa lại kết quả. Với cảnh báo cần page nhanh, chờ quá lâu để cửa sổ hoàn tất có thể làm tăng thời gian phát hiện; có thể cần cảnh báo tạm thời theo processing time hoặc theo dữ liệu hiện có, sau đó cập nhật khi dữ liệu event time đầy đủ hơn.

### Chọn chính sách cho dữ liệu muộn

- **Chấp nhận và cập nhật window:** phù hợp khi kết quả có thể được sửa trong một khoảng thời gian xác định và người tiêu thụ chấp nhận kết quả cập nhật.
- **Đưa vào luồng late-data riêng:** phù hợp khi cần kiểm tra, đối soát hoặc xử lý các bản ghi vượt giới hạn trễ.
- **Backfill hoặc recompute:** phù hợp khi dữ liệu muộn có thể làm thay đổi báo cáo hoặc kết quả quan trọng và cần tính lại có kiểm soát.
- **Loại bỏ có ghi nhận:** chỉ phù hợp khi nghiệp vụ cho phép bỏ qua dữ liệu quá hạn; phải đo số lượng và giá trị bị loại để không che giấu mất mát.

Mỗi chính sách cần quy định ai sở hữu, cách thông báo, cách sửa kết quả đã phát hành và cách kiểm toán dữ liệu bị bỏ qua. Không âm thầm loại bản ghi chỉ vì nó đến sau watermark.

## 6. Xử lý bản ghi sai thứ tự, trùng lặp và cập nhật muộn

Thứ tự nhận không nhất thiết là thứ tự xảy ra. Một queue có nhiều partition chỉ đảm bảo thứ tự trong phạm vi được quy định, không đảm bảo thứ tự toàn cục. Các consumer xử lý song song và retry có thể khiến event cũ hoàn tất sau event mới. Vì vậy, cần định nghĩa thứ tự có ý nghĩa ở cấp nghiệp vụ.

Các biện pháp phổ biến:

- Gắn ID duy nhất cho sự kiện hoặc khóa idempotency cho thao tác nghiệp vụ để nhận biết bản ghi trùng.
- Gắn sequence number hoặc version tăng đơn điệu theo từng thực thể khi nguồn có thể cung cấp; chỉ áp dụng thứ tự trong phạm vi khóa đó.
- Dùng event time để nhóm và phân tích, nhưng không dùng timestamp đơn lẻ làm khóa duy nhất vì nhiều event có thể cùng thời điểm hoặc đồng hồ có thể lệch.
- Khi cập nhật trạng thái, xác định quy tắc xung đột rõ ràng: version mới hơn, sequence lớn hơn hoặc quy tắc nghiệp vụ có thể kiểm chứng.
- Thiết kế consumer idempotent để retry không tạo thêm giao dịch, thông báo hoặc tác động phụ.
- Lưu bản ghi gốc và lịch sử điều chỉnh khi cần kiểm toán; không ghi đè không dấu vết dữ liệu đã được xác nhận.

Ví dụ, trạng thái đơn hàng có hai event: `payment.authorized` với sequence 12 và `payment.failed` với sequence 11. Nếu event 11 đến sau event 12, consumer không nên đổi trạng thái đơn hàng từ đã thanh toán thành thất bại chỉ vì bản ghi vừa nhận mới hơn theo processing time. Nó cần dùng sequence hoặc quy tắc trạng thái để từ chối cập nhật cũ, đồng thời ghi nhận event đến muộn để điều tra.

Nếu nguồn không cung cấp sequence, có thể dùng tổ hợp entity ID, event ID, event time và quy tắc nghiệp vụ để phát hiện xung đột. Tuy nhiên, timestamp không đủ để phân định mọi trường hợp. Khi hai cập nhật cùng thời điểm hoặc đồng hồ không đáng tin cậy, cần cơ chế versioning hoặc giải quyết xung đột ở cấp nghiệp vụ.

## 7. Đo freshness và ingestion lag để cảnh báo dữ liệu

Đội vận hành nên đo ít nhất hai đại lượng riêng:

- **Event age / data freshness:** tuổi của dữ liệu mới nhất so với thời điểm hiện tại hoặc thời điểm quan sát. Chỉ số này trả lời dữ liệu đang phản ánh quá khứ bao xa.
- **Ingestion lag:** khoảng cách giữa thời điểm sự kiện được tạo/quan sát và thời điểm backend tiếp nhận. Chỉ số này giúp xác định chậm trễ ở pipeline.

Ngoài ra, theo dõi queue lag, số bản ghi đang chờ, tốc độ xử lý, số event đến muộn, số event bị loại và tiến độ watermark. Một pipeline có ingestion lag thấp nhưng event age cao có thể do producer ngừng phát dữ liệu; một pipeline có producer phát đều nhưng ingestion lag tăng có thể do hàng đợi hoặc collector bị nghẽn.

Ví dụ Prometheus minh họa cho độ trễ tiếp nhận nếu ứng dụng xuất timestamp của event gần nhất dưới dạng Unix seconds:

```promql
time() - payment_pipeline_last_event_timestamp_seconds
```

Biểu thức này đo tuổi của event mới nhất theo đồng hồ Prometheus tại thời điểm truy vấn. Nó không tách riêng thời gian producer im lặng với độ trễ vận chuyển, và kết quả có thể âm nếu timestamp producer nằm trong tương lai do clock skew. Vì vậy, cần thêm metric cho thời điểm producer phát, thời điểm collector quan sát và thời điểm backend nhận; đồng thời cảnh báo riêng khi timestamp tương lai vượt dung sai.

Ví dụ tính ingestion lag tại collector có thể được thể hiện bằng histogram:

```text
telemetry_event_ingestion_lag_seconds
  observe(collector_observed_time - producer_event_time)
```

Đây là mô tả instrumentation, không phải mã chạy độc lập. Nếu producer clock chưa đáng tin cậy, histogram này bao gồm cả clock skew. Nên có metric riêng về offset đồng hồ hoặc so sánh timestamp tại nhiều điểm có cùng clock domain để tách nguyên nhân.

Các cảnh báo dữ liệu có thể gồm:

| Điều kiện | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| Tuổi event mới nhất vượt mục tiêu | Dữ liệu không còn đủ mới cho quyết định vận hành | Kiểm tra producer, lưu lượng đầu vào và pipeline |
| p95/p99 ingestion lag tăng | Một phần dữ liệu đang bị chậm | Kiểm tra queue, partition, retry và collector |
| Clock offset vượt dung sai | Timestamp có thể sai hoặc không thể so sánh | Kiểm tra NTP/Chrony/PTP và node phát |
| Tỷ lệ late event tăng | Window hoặc báo cáo có thể bị cập nhật trễ | Kiểm tra watermark, partition nóng, retry và chính sách allowed lateness |
| Watermark đứng yên | Một phần luồng có thể bị kẹt hoặc không tiến triển | Tìm partition/producer không phát hoặc event time bất thường |
| Số bản ghi bị loại tăng | Có nguy cơ mất dữ liệu có ý nghĩa | Kiểm tra giới hạn lateness, schema và quy trình backfill |

Không đặt một ngưỡng chung cho mọi luồng. Dữ liệu phục vụ page vận hành giao dịch có yêu cầu freshness khác dữ liệu báo cáo ngày. Đặt ngưỡng theo mục đích tiêu thụ, SLO dữ liệu, mức độ ảnh hưởng và thời gian đội trực cần để khắc phục.

## 8. Tác động của thời gian không chính xác tới cảnh báo SLO

Một cảnh báo dựa trên event time có thể không kích hoạt đúng lúc nếu sự kiện đến muộn hơn thời gian cho phép. Một cảnh báo dựa trên processing time có thể phản ánh thời điểm worker xử lý chứ không phải lúc người dùng gặp vấn đề. Một clock skew có thể làm sự kiện bị đưa vào cửa sổ tương lai hoặc quá khứ, gây tỷ lệ lỗi, latency và burn rate sai.

Khi thiết kế cảnh báo, hãy trả lời:

1. SLI đo hành động người dùng ở nguồn hay kết quả sau xử lý?
2. Timestamp nào quyết định cửa sổ SLO và timestamp đó được tạo ở đâu?
3. Dữ liệu thường đến trễ bao lâu ở p50, p95 và p99? Khi có sự cố thì phân bố thay đổi ra sao?
4. Cần chờ watermark hoặc allowed lateness bao lâu trước khi coi kết quả là đủ ổn định?
5. Nếu dữ liệu đến muộn sau khi cảnh báo đã đóng, có cần mở lại incident, sửa báo cáo hoặc phát thông báo hiệu chỉnh không?
6. Nếu không có dữ liệu mới, hệ thống có phân biệt được dịch vụ không có lưu lượng với pipeline bị lỗi không?

Với cảnh báo cần phản ứng nhanh, có thể dùng hai lớp tín hiệu: cảnh báo sớm theo processing time hoặc tín hiệu sức khỏe pipeline để phát hiện nguy cơ; đánh giá SLI chính thức theo event time khi dữ liệu đủ ổn định. Hai lớp phải được ghi rõ trong thông báo để người trực hiểu kết quả nào là tạm thời và kết quả nào đã được cập nhật.

Khi event muộn làm thay đổi kết quả đã công bố, cần giữ lịch sử thay đổi và thông báo hiệu chỉnh nếu quyết định vận hành hoặc báo cáo SLO đã dựa trên số liệu cũ. Không xóa lịch sử cảnh báo hoặc thay đổi âm thầm số liệu đã báo cáo. Việc này giúp hậu kiểm hiểu được tại sao hệ thống phát hiện muộn và cải thiện ngân sách thời gian của pipeline.

## 9. Ví dụ thực tế: giao dịch thanh toán đến muộn

Giả sử dịch vụ thanh toán phát event `payment.completed` khi nhận xác nhận cuối cùng từ nhà cung cấp. Hệ thống phân tích tính tỷ lệ thành công theo cửa sổ event time một phút và dùng kết quả đó để đánh giá SLO. Các event được chuyển qua message broker tới stream processor.

**Bước 1 — Xác định mốc thời gian.** `event_time` là thời điểm dịch vụ ghi nhận xác nhận cuối cùng; `observed_time` là lúc collector nhận event; `ingestion_time` là lúc stream processor đọc được event. Thời gian xử lý bên trong từng tiến trình được đo bằng monotonic clock.

**Bước 2 — Đo baseline.** Theo dõi phân bố `observed_time - event_time`, `ingestion_time - observed_time`, queue lag và watermark. Xác định p95/p99 trong giờ cao điểm và khi có retry hoặc mất kết nối. Tách metric clock offset để không quy toàn bộ độ trễ cho pipeline.

**Bước 3 — Đặt chính sách lateness.** Nếu phần lớn event đến trong vài giây và một tỷ lệ nhỏ cần tới 90 giây, nhóm vận hành có thể cân nhắc một khoảng allowed lateness phù hợp với SLO và khả năng giữ trạng thái. Giá trị cụ thể phải dựa trên dữ liệu đo và thời gian cần phát page. Event vượt giới hạn được đưa vào luồng late-event để kiểm tra hoặc backfill, không bị loại bỏ âm thầm.

**Bước 4 — Bảo vệ tính đúng đắn.** Mỗi event có `event_id` và `payment_id`; consumer xử lý idempotent. Nếu event đến trùng do retry, không tăng số giao dịch thành công hai lần. Nếu event cũ đến sau event mới, dùng sequence hoặc trạng thái nghiệp vụ để tránh quay lùi trạng thái thanh toán.

**Bước 5 — Cảnh báo và điều tra.** Cảnh báo SLI cho biết tỷ lệ thanh toán thành công đang giảm. Cảnh báo pipeline cho biết p99 ingestion lag và queue lag tăng; watermark không tiến triển. Đội trực xem dashboard, kiểm tra collector, broker và partition; đối chiếu event ID và trace ID để xác định giao dịch bị chậm ở đâu. Nếu producer có clock offset cao, xử lý đồng hồ trước khi tin vào phép tính tuổi dữ liệu.

**Bước 6 — Xác nhận phục hồi.** Xác nhận producer phát event đều, queue lag giảm, watermark tiến triển, dữ liệu muộn được xử lý theo chính sách và SLI được tính lại đúng. Đóng cảnh báo pipeline theo điều kiện phục hồi. Nếu kết quả SLO đã thay đổi do backfill, ghi nhận thời điểm hiệu chỉnh và phạm vi số liệu bị ảnh hưởng.

## 10. Kiểm thử và vận hành chính sách thời gian

Kiểm thử phải bao gồm cả dữ liệu bình thường và các tình huống thời gian bất thường. Có thể thực hiện trong môi trường thử nghiệm hoặc bằng dữ liệu mô phỏng:

1. **Clock skew tiến và lùi:** tạo producer có đồng hồ lệch trong phạm vi kiểm soát; xác nhận phát hiện offset, timestamp tương lai/quá khứ và cảnh báo tới đúng đội.
2. **Mất đồng bộ thời gian:** ngắt nguồn NTP trong môi trường thử nghiệm; xác nhận node được đánh dấu mất đồng bộ và hệ thống không tiếp tục coi timestamp là đáng tin cậy.
3. **Event đến trễ:** giữ một nhóm event trong queue rồi phát sau; xác nhận ingestion lag, watermark, allowed lateness và kết quả window hoạt động đúng.
4. **Event sai thứ tự:** phát event có sequence 12 trước sequence 11; xác nhận trạng thái nghiệp vụ không bị quay lùi.
5. **Event trùng:** gửi lại cùng event ID nhiều lần; xác nhận consumer idempotent và không nhân đôi giao dịch hoặc cảnh báo.
6. **Event vượt giới hạn lateness:** gửi event cũ hơn ngưỡng cho phép; xác nhận dữ liệu được đưa vào quy trình late-data, backfill hoặc loại bỏ có ghi nhận theo chính sách.
7. **Không có dữ liệu:** dừng producer hoặc làm nghẽn pipeline; xác nhận hệ thống phân biệt producer không phát với collector/backend không nhận dữ liệu.
8. **Hiệu chỉnh sau backfill:** tính lại một window đã hoàn tất; xác nhận kết quả được phiên bản hóa hoặc lưu lịch sử thay đổi và thông báo hiệu chỉnh được tạo khi cần.

Sau kiểm thử, ghi nhận độ trễ đo được, tỷ lệ late event, số bản ghi bị loại, thời gian watermark dừng, độ lệch đồng hồ lớn nhất và thời gian từ khi sự cố bắt đầu đến khi cảnh báo tới đội trực. Dùng các kết quả này để điều chỉnh SLO dữ liệu, ngưỡng cảnh báo và runbook. Không thay đổi allowed lateness hoặc ngưỡng clock skew trong production mà không đánh giá tác động đến độ trễ phát hiện, độ chính xác báo cáo và chi phí xử lý.

## 11. Mẫu quy định chất lượng thời gian và dữ liệu

Có thể dùng mẫu sau khi thống nhất hợp đồng dữ liệu giữa producer, pipeline và đội vận hành:

```text
Tên luồng dữ liệu / dịch vụ:
Hành trình nghiệp vụ và tác động nếu dữ liệu trễ:
Định nghĩa event_time:
Định nghĩa observed_time:
Định nghĩa ingestion_time / processing_time:
Định dạng timestamp và timezone:
Nguồn đồng hồ và cách đồng bộ:
Ngưỡng clock offset và thời gian duy trì:
Độ trễ dữ liệu p50 / p95 / p99:
Mục tiêu freshness và ingestion lag:
Loại window và mốc thời gian dùng để tính SLI:
Watermark và allowed lateness:
Chính sách dữ liệu vượt giới hạn lateness:
Quy tắc ordering, sequence và idempotency:
Quy tắc xử lý event trùng và event xung đột:
Chính sách backfill và hiệu chỉnh kết quả:
Metric cảnh báo pipeline và đội sở hữu:
Runbook, dashboard và kịch bản kiểm thử:
Người phê duyệt và ngày xem xét lại:
```

Trước khi đưa luồng dữ liệu vào vận hành, cần xác nhận timestamp có ý nghĩa rõ ràng, đồng hồ được giám sát, độ trễ được đo ở từng đoạn, watermark và allowed lateness phù hợp với mục tiêu, dữ liệu trùng hoặc sai thứ tự không làm sai trạng thái, và dữ liệu vượt giới hạn được xử lý có dấu vết. Khi các điều kiện đó được đáp ứng, cảnh báo SLI và báo cáo vận hành sẽ phản ánh đúng hơn thời điểm người dùng chịu tác động, đồng thời giúp đội trực nhận biết khi chính dữ liệu quan sát đang không đáng tin cậy.
