# Phân biệt sự cố dịch vụ với sự cố thu thập dữ liệu

Một dashboard không còn hiển thị request mới có thể khiến đội trực nghĩ rằng dịch vụ đã ngừng hoạt động. Nhưng có ít nhất hai khả năng khác nhau: ứng dụng thực sự không nhận hoặc không xử lý được request, hoặc đường thu thập telemetry đã hỏng trong khi ứng dụng vẫn phục vụ bình thường. Cũng có trường hợp cả hai xảy ra cùng lúc. Nếu không phân biệt được các tình huống này, đội vận hành có thể paging nhầm đội, bỏ lỡ sự cố thật hoặc đưa ra quyết định dựa trên dữ liệu thiếu.

Thiết kế cảnh báo vận hành có thể hành động phải quan sát cả **sức khỏe dịch vụ** lẫn **sức khỏe của đường dữ liệu quan sát**. Dữ liệu metric, log, trace và event chỉ là bằng chứng về hoạt động của hệ thống; chúng cũng được tạo ra, truyền tải, xử lý và lưu trữ bởi những thành phần có thể gặp lỗi. Khi nguồn bằng chứng bị gián đoạn, trạng thái dịch vụ có thể trở thành *chưa xác định*. Không có dữ liệu không đồng nghĩa với việc dịch vụ chắc chắn đang hỏng hoặc chắc chắn đang khỏe.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sự cố làm suy giảm chức năng dịch vụ với sự cố làm mất, trễ hoặc sai lệch dữ liệu quan sát.
- Mô tả các lớp trong đường thu thập metric, log, trace và event, cùng những lỗi có thể xảy ra ở mỗi lớp.
- Dùng tín hiệu độc lập để xác minh trạng thái dịch vụ khi telemetry chính bị thiếu.
- Thiết kế kiểm tra freshness, completeness, volume, validity, uniqueness và consistency cho dữ liệu quan sát.
- Định tuyến cảnh báo tới đúng đội, thể hiện rõ mức độ tin cậy của bằng chứng và hướng dẫn điều tra trong runbook.

## 1. Hai loại sức khỏe cần theo dõi

### Sức khỏe dịch vụ

Sức khỏe dịch vụ cho biết người dùng có thể sử dụng chức năng đã cam kết với chất lượng mong muốn hay không. Các câu hỏi thường gặp gồm:

- Request có đến được endpoint không?
- Người dùng có hoàn tất tác vụ như đăng nhập, tìm kiếm, thanh toán hoặc đặt lịch không?
- Tỷ lệ lỗi, latency và mức độ sẵn sàng có đáp ứng SLI/SLO không?
- Một phụ thuộc quan trọng như cơ sở dữ liệu, hàng đợi hoặc nhà cung cấp bên ngoài có làm chức năng suy giảm không?

Tín hiệu có thể gồm kết quả request ở lớp ứng dụng, tỷ lệ tác vụ thành công, synthetic probe từ bên ngoài, phản hồi của load balancer và các metric kỹ thuật gắn với request thực.

### Sức khỏe thu thập dữ liệu

Sức khỏe thu thập dữ liệu cho biết hệ thống quan sát có nhận được bằng chứng đầy đủ, đúng hạn và đúng định dạng hay không. Các câu hỏi gồm:

- Target có được phát hiện và scrape thành công không?
- Exporter, agent hoặc OpenTelemetry Collector có hoạt động không?
- Metric, log và trace có bị mất, trễ, lặp hoặc loại bỏ không?
- Hàng đợi truyền dữ liệu có bị tắc hoặc vượt giới hạn không?
- Dữ liệu có đúng schema, timestamp, nhãn và phạm vi cần thiết không?

Một collector bị dừng có thể làm dashboard trống dù ứng dụng vẫn xử lý request. Ngược lại, collector có thể hoạt động bình thường nhưng ứng dụng trả lỗi cho mọi request. Hai loại sức khỏe cần có tín hiệu và quy tắc cảnh báo riêng.

## 2. Hiểu đường đi của telemetry

Một đường thu thập điển hình có thể gồm các bước sau:

```text
Ứng dụng / hạ tầng
       |
       v
Instrumentation / Exporter / Agent
       |
       v
Thu thập (scrape hoặc nhận push)
       |
       v
Collector / Gateway / Message Queue
       |
       v
Xử lý, lọc, chuẩn hóa, gắn nhãn
       |
       v
Truyền tới backend lưu trữ
       |
       v
Query / Dashboard / Alert Evaluation
       |
       v
Thông báo tới đội trực
```

Mỗi bước có một kiểu lỗi khác nhau:

| Lớp | Lỗi có thể gặp | Biểu hiện |
|---|---|---|
| Ứng dụng/instrumentation | Không phát metric, log hoặc trace; đổi tên metric; thay đổi schema | Thiếu một nhóm tín hiệu hoặc nhãn quan trọng |
| Exporter/agent | Tiến trình dừng, hết tài nguyên, không truy cập được endpoint | Target scrape thất bại hoặc không còn được phát hiện |
| Scrape/receiver | Timeout, xác thực lỗi, cấu hình sai, receiver không lắng nghe | Dữ liệu không vào collector |
| Collector/gateway | Queue đầy, backpressure, processor lỗi, bộ nhớ vượt giới hạn | Dữ liệu bị trễ, drop hoặc retry liên tục |
| Mạng/transport | DNS, TLS, kết nối hoặc giới hạn tốc độ có vấn đề | Gửi thất bại, tăng retry và độ trễ |
| Backend lưu trữ | Ghi dữ liệu lỗi, hết dung lượng, từ chối ingestion | Dữ liệu không xuất hiện hoặc truy vấn không đọc được |
| Query/dashboard/rule | Sai selector, đổi label, lỗi truy vấn, rule không được đánh giá | Dashboard hoặc cảnh báo không phản ánh dữ liệu đã lưu |
| Notification | Receiver lỗi, route sai, tích hợp gửi tin hỏng | Có alert nhưng đội trực không nhận được |

Vì vậy, kiểm tra “dashboard có dữ liệu không?” chưa đủ để xác định lỗi nằm ở đâu. Cần biết dữ liệu dừng ở bước nào và có bằng chứng độc lập nào về dịch vụ.

## 3. Ma trận phân biệt sự cố

Hãy đối chiếu bằng chứng dịch vụ và bằng chứng thu thập dữ liệu thay vì dựa vào một biểu đồ đơn lẻ.

| Bằng chứng về dịch vụ | Bằng chứng về thu thập | Nhận định ban đầu | Hành động |
|---|---|---|---|
| Synthetic probe và request thực đều lỗi | Collector và backend vẫn nhận dữ liệu bình thường | Có khả năng là sự cố dịch vụ | Paging đội sở hữu dịch vụ; dùng telemetry để điều tra |
| Synthetic probe và request thực bình thường | Scrape/ingestion lỗi hoặc dữ liệu bị stale | Sự cố thu thập dữ liệu | Định tuyến đội observability/data pipeline; đánh dấu suy giảm độ tin cậy của dashboard |
| Probe lỗi và telemetry cũng mất hoặc trễ | Đường thu thập có vấn đề | Có thể đồng thời xảy ra hai sự cố hoặc một sự cố chung | Xử lý các tín hiệu độc lập; thông báo cả hai đội nếu có bằng chứng tác động dịch vụ |
| Không có probe độc lập, metric dịch vụ biến mất | Không rõ trạng thái collector/backend | Trạng thái dịch vụ chưa xác định | Điều tra đường dữ liệu và kiểm tra độc lập trước khi kết luận dịch vụ down |

Ma trận này là điểm bắt đầu. Một probe độc lập cũng có thể lỗi do mạng của chính probe, DNS, chứng chỉ hoặc vị trí chạy. Hãy kiểm tra từ nhiều góc nhìn và so sánh với các nguồn bằng chứng khác khi mức độ ảnh hưởng cao.

## 4. Không đồng nhất dữ liệu vắng mặt với dịch vụ ngừng hoạt động

Khi metric biến mất, có nhiều giả thuyết cần xem xét:

1. Ứng dụng đã dừng hoặc không còn tạo dữ liệu.
2. Exporter hoặc agent không thể đọc metric từ ứng dụng.
3. Target bị loại khỏi service discovery hoặc thay đổi label khiến query không còn khớp.
4. Collector không nhận hoặc không chuyển tiếp dữ liệu.
5. Backend không ghi nhận hoặc truy vấn không trả kết quả.
6. Metric chỉ được tạo khi có sự kiện, và trong khoảng thời gian đó thực sự không có sự kiện.

Giả thuyết cuối đặc biệt quan trọng. Một counter chỉ xuất hiện sau request đầu tiên có thể không tồn tại khi dịch vụ nhàn rỗi. Không thể dùng việc metric đó vắng mặt làm bằng chứng dịch vụ down nếu chưa hiểu quy tắc khởi tạo metric. Với metric quan trọng, nên khởi tạo chuỗi thời gian với giá trị 0 khi phù hợp hoặc dùng heartbeat/target-health metric riêng.

Trong Prometheus, `up` thường cho biết lần scrape gần nhất của target có thành công hay không. `up == 0` cho biết scrape thất bại, nhưng chưa chứng minh ứng dụng không phục vụ người dùng: exporter có thể lỗi trong khi API vẫn hoạt động. Ngược lại, nếu target biến mất khỏi service discovery, có thể không còn chuỗi `up` để kiểm tra. Cần kiểm tra danh sách target kỳ vọng và dùng phép kiểm tra sự vắng mặt phù hợp với mô hình triển khai.

Nguyên tắc vận hành: khi nguồn đo chính không còn đáng tin, hãy thể hiện trạng thái là **telemetry unavailable / health unknown** cho tới khi có bằng chứng khác. Không tự động đổi trạng thái thành “service down” hoặc “service healthy”.

## 5. Các chiều chất lượng dữ liệu quan sát

Chất lượng dữ liệu không chỉ là có hoặc không có dữ liệu. Một pipeline có thể tiếp tục gửi dữ liệu nhưng gửi sai, thiếu một phần hoặc gửi quá muộn.

### Freshness — tính mới

Đo khoảng thời gian từ lúc sự kiện xảy ra hoặc mẫu được tạo tới lúc dữ liệu có thể truy vấn. Có thể theo dõi tuổi của mẫu mới nhất, ingestion lag, watermark hoặc thời gian từ lần heartbeat gần nhất.

Ví dụ: metric được scrape mỗi 30 giây nhưng backend chỉ nhận được dữ liệu sau 8 phút. Dashboard vẫn có điểm dữ liệu, song không còn phù hợp để đánh giá sự cố cần phản ứng trong vài phút.

### Completeness — tính đầy đủ

Đo phần dữ liệu nhận được so với phần dự kiến. Có thể so sánh số target kỳ vọng với số target được scrape, số event nguồn với số event đến đích hoặc số partition đã xử lý với tổng số partition cần xử lý.

Một pipeline nhận 9 trên 10 partition có thể trông vẫn hoạt động nhưng đã mất dữ liệu của một khu vực. Tỷ lệ toàn cục có thể che khuất khoảng trống đó, vì vậy cần kiểm tra theo phạm vi quan trọng.

### Volume — khối lượng

Theo dõi số mẫu, log, span hoặc event theo thời gian. Khối lượng giảm đột ngột có thể là ứng dụng ít hoạt động, instrumentation ngừng phát, collector bị tắc hoặc một nguồn dữ liệu bị loại. Khối lượng tăng đột biến có thể đến từ vòng lặp log, retry hoặc cardinality tăng.

So sánh với mức nền cần xét tới mùa vụ, giờ hoạt động và lưu lượng người dùng. Không nên cảnh báo chỉ vì traffic thấp vào thời điểm bình thường ít người dùng.

### Validity — tính hợp lệ

Kiểm tra schema, kiểu dữ liệu, đơn vị, miền giá trị và các trường bắt buộc. Ví dụ, latency âm, timestamp sai định dạng hoặc nhãn `environment` đột nhiên nhận giá trị ngoài danh mục đều là dấu hiệu dữ liệu không hợp lệ.

### Uniqueness — tính duy nhất

Kiểm tra event hoặc record bị gửi lặp. Retry ở phía producer và consumer có thể tạo duplicate nếu hệ thống không có khóa idempotency hoặc quy tắc loại trùng phù hợp. Đếm một giao dịch hai lần sẽ làm sai số lượng giao dịch, tỷ lệ chuyển đổi hoặc giá trị nghiệp vụ.

### Consistency — tính nhất quán

Đối chiếu các trường và nguồn liên quan. Ví dụ, tổng số kết quả `success`, `failed` và `cancelled` nên phù hợp với tổng số lần thử theo cùng định nghĩa; tổng theo vùng cần tương thích với tổng toàn hệ thống trong phạm vi đã chọn. Chênh lệch có thể do sự kiện đến trễ, bộ lọc khác nhau hoặc lỗi instrumentation.

### Timestamp và thứ tự sự kiện

Kiểm tra đồng hồ lệch, múi giờ, timestamp tương lai/quá khứ và sự kiện đến sai thứ tự. Log có thể được ghi tại máy chủ ở một múi giờ, xử lý ở collector khác múi giờ. Nên lưu timestamp sự kiện và timestamp tiếp nhận khi cần phân tích độ trễ.

## 6. Xây dựng tín hiệu độc lập để xác minh dịch vụ

Khi có thể, đừng để một thành phần duy nhất vừa tạo tín hiệu sức khỏe vừa thu thập tín hiệu đó. Nếu ứng dụng, exporter, collector và dashboard cùng phụ thuộc vào một đường mạng hoặc một backend, một lỗi chung có thể làm mất tất cả bằng chứng cùng lúc.

Một số nguồn kiểm tra độc lập:

- **Synthetic probe từ bên ngoài:** gửi request kiểm tra tới endpoint qua đường truy cập gần với người dùng. Kiểm tra mã phản hồi, nội dung tối thiểu và thời gian hoàn tất.
- **Kiểm tra hành trình quan trọng:** thực hiện tác vụ tổng hợp an toàn như đăng nhập thử, truy vấn tìm kiếm hoặc đặt lịch trong môi trường được kiểm soát. Tránh tạo giao dịch thật hoặc tác động dữ liệu khách hàng.
- **Phản hồi ở load balancer/API gateway:** đối chiếu số request vào, mã phản hồi và latency ở lớp biên với metric trong ứng dụng.
- **Tín hiệu từ khách hàng hoặc hệ thống nghiệp vụ:** xem tỷ lệ tác vụ thành công và số lượng giao dịch bị ảnh hưởng từ nguồn có đường thu thập độc lập.
- **Kiểm tra hạ tầng ngoài pipeline chính:** health endpoint của collector, queue depth, lỗi gửi dữ liệu và dung lượng backend qua hệ thống quản lý riêng nếu có.

Các nguồn độc lập cần được chọn theo failure domain. Một synthetic probe chạy trong cùng cluster, cùng DNS và cùng network path với ứng dụng có thể cùng chịu ảnh hưởng khi cluster hoặc mạng gặp sự cố. Với dịch vụ trọng yếu, cân nhắc nhiều vị trí kiểm tra hoặc một nguồn ở lớp biên.

## 7. Mẫu cảnh báo cho Prometheus và pipeline telemetry

Các ví dụ dưới đây minh họa cách diễn đạt điều kiện. Tên job, metric và nhãn cần được điều chỉnh theo cấu hình thực tế.

### Scrape target lỗi

```promql
up{job="checkout"} == 0
```

Điều kiện này cho biết lần scrape của target thất bại. Nó nên được định tuyến như cảnh báo thu thập dữ liệu hoặc exporter, trừ khi có thêm bằng chứng độc lập cho thấy dịch vụ cũng không phục vụ request. Có thể dùng `for` để tránh paging do một lần scrape lỗi ngắn.

### Không còn chuỗi target như kỳ vọng

```promql
absent(up{job="checkout"})
```

Biểu thức minh họa này phát hiện trường hợp không có chuỗi `up` nào khớp selector. Nó chỉ phát hiện sự vắng mặt ở phạm vi selector đó; nếu chỉ một target trong nhiều target biến mất, cần đối chiếu với danh sách target kỳ vọng hoặc metric inventory riêng.

### Queue gửi telemetry đang tăng

```promql
prometheus_remote_storage_samples_pending > 100000
```

Đây là ví dụ cho queue mẫu đang chờ gửi của một cấu hình Prometheus remote write. Tên metric và ngưỡng phụ thuộc phiên bản, cấu hình và quy mô. Hãy kết hợp với tốc độ gửi thành công, lỗi gửi, thời gian backlog tồn tại và giới hạn queue. Một queue lớn nhưng đang giảm nhanh có ý nghĩa khác với queue tiếp tục tăng và tiến tới đầy.

### Kiểm tra freshness của một luồng event

Với pipeline event, có thể phát heartbeat định kỳ kèm timestamp và theo dõi tuổi của heartbeat mới nhất ở backend. Ví dụ về logic:

```text
freshness_seconds = now - timestamp_of_latest_heartbeat

Nếu freshness_seconds > freshness_limit trong thời gian duy trì:
    phát cảnh báo telemetry_stale
```

Heartbeat phải đi qua cùng đường thu thập cần giám sát để kiểm tra pipeline end-to-end. Tuy nhiên, nên có thêm health check của chính nguồn phát heartbeat; nếu producer chết, heartbeat mất không tự cho biết lỗi nằm ở producer hay collector.

## 8. Kết hợp điều kiện để tránh kết luận sai

Một chiến lược thực tế nên phân tách ít nhất ba nhóm cảnh báo:

1. **Service impact:** tín hiệu độc lập cho thấy người dùng không thể sử dụng chức năng hoặc SLO bị đe dọa. Định tuyến tới đội sở hữu dịch vụ.
2. **Telemetry degradation:** target, collector, transport hoặc backend không thu thập/hiển thị dữ liệu đúng hạn. Định tuyến tới đội observability hoặc data pipeline.
3. **Unknown health:** mất bằng chứng chính và chưa có nguồn độc lập đủ tin cậy. Thông báo rõ khoảng trống quan sát, yêu cầu xác minh theo runbook và nâng mức ưu tiên theo độ quan trọng của dịch vụ.

Không nên dùng một điều kiện AND bắt buộc kiểu “metric ứng dụng mất và synthetic probe thất bại” cho mọi cảnh báo dịch vụ. Nếu metric ứng dụng mất do collector hỏng, probe thành công sẽ giúp phân loại thành telemetry degradation. Nếu probe cũng thất bại, có thể là service impact hoặc lỗi mạng/probe; cần kiểm tra thêm. Mỗi tín hiệu nên giữ ý nghĩa riêng để không che mất một tình huống khi nguồn khác không hoạt động.

Có thể mô tả logic điều tra như sau:

```text
Metric dịch vụ thiếu hoặc stale
              |
              v
Kiểm tra đường thu thập
       /             \
     Lỗi              Bình thường
      |                   |
      v                   v
Kiểm tra probe        Kiểm tra app / probe
độc lập               độc lập
      |                   |
      v                   v
Probe bình thường?   Probe lỗi?
  /       \            /      \
Có       Không       Có       Không
 |          |          |          |
Telemetry   Kiểm tra   Service    Health chưa
degradation cả hai     impact     xác định
```

Đây là sơ đồ định hướng, không phải bộ phân loại tự động tuyệt đối. Nếu probe lỗi do chính hạ tầng probe, kết quả có thể không đáng tin. Hãy xem số vị trí probe, lỗi DNS/TLS, phản hồi từ lớp biên và dữ liệu khách hàng trước khi kết luận.

## 9. Ví dụ thực tế: dashboard checkout trống

Giả sử dashboard checkout không có request mới trong 7 phút. Alert `NoTraffic` bắt đầu firing. Đội trực cần kiểm tra theo thứ tự:

**Bước 1 — xác minh phạm vi và thời gian.** Kiểm tra dashboard có đang lọc sai `environment`, `region`, `service` hoặc `release` không. Xác nhận khoảng thời gian truy vấn và thời điểm dữ liệu cuối cùng được ghi nhận.

**Bước 2 — kiểm tra đường thu thập.** Xem target discovery, trạng thái scrape, exporter, collector receiver, queue và lỗi ghi vào backend. So sánh timestamp mẫu mới nhất với thời gian hiện tại. Nếu nhiều dịch vụ không liên quan cùng mất metric, khả năng lỗi pipeline dùng chung tăng lên.

**Bước 3 — xác minh dịch vụ độc lập.** Gửi synthetic request tới endpoint checkout từ một vị trí bên ngoài. Kiểm tra phản hồi ở API gateway/load balancer và xem có request từ khách hàng hay không qua nguồn khác. Nếu probe thành công và lớp biên vẫn ghi nhận request bình thường, dashboard trống nhiều khả năng là sự cố telemetry.

**Bước 4 — xử lý theo bằng chứng.** Nếu telemetry hỏng, định tuyến đội observability và đánh dấu dashboard/SLI liên quan đang suy giảm độ tin cậy. Nếu probe và lớp biên cho thấy request thất bại, định tuyến đội checkout. Nếu cả hai cùng có vấn đề, mở hai luồng xử lý có liên kết và phối hợp để không bỏ sót tác động.

**Bước 5 — xác nhận phục hồi.** Không chỉ xác nhận dashboard có điểm dữ liệu mới. Kiểm tra dữ liệu đến liên tục, backlog giảm, target đầy đủ và probe vẫn thành công. Sau đó xác định khoảng thời gian không quan sát được để đánh giá SLO và báo cáo sự cố chính xác.

## 10. Định tuyến, mức độ và nội dung cảnh báo

Đội nhận cảnh báo nên là đội có thể khắc phục lớp đang lỗi. Ví dụ:

| Cảnh báo | Đội nhận chính | Hành động đầu tiên |
|---|---|---|
| API checkout trả lỗi, probe thất bại | Đội checkout | Xác minh tác động, phụ thuộc và thay đổi gần đây |
| Exporter hoặc scrape target lỗi, probe vẫn thành công | Đội observability/platform | Kiểm tra agent, target discovery và scrape path |
| Collector queue tăng, export lỗi | Đội telemetry/data pipeline | Kiểm tra backpressure, retry, dung lượng và backend |
| Schema event thay đổi, record bị loại | Đội sở hữu producer và đội data pipeline | Kiểm tra hợp đồng schema và quy tắc validation |
| Không đủ bằng chứng để xác định dịch vụ có khỏe không | Đội trực dịch vụ phối hợp observability theo mức trọng yếu | Chạy kiểm tra độc lập và khôi phục khả năng quan sát |

Nội dung cảnh báo nên nói rõ:

- Đang có sự cố dịch vụ, sự cố telemetry hay trạng thái sức khỏe chưa xác định.
- Nguồn dữ liệu nào mất, stale, thiếu hoặc sai; thời điểm cuối cùng còn dữ liệu tốt.
- Phạm vi bị ảnh hưởng: dịch vụ, môi trường, khu vực, target hoặc pipeline.
- Bằng chứng độc lập hiện có và mức độ tin cậy của bằng chứng.
- Tác động tới khả năng giám sát SLO và khoảng thời gian có thể không quan sát được.
- Owner, dashboard, runbook, hành động đầu tiên và điều kiện phục hồi.

Không dùng một nhãn severity duy nhất cho mọi loại sự cố. Một lỗi telemetry có thể không làm người dùng bị ảnh hưởng ngay nhưng vẫn nghiêm trọng nếu nó làm mất khả năng phát hiện sự cố của dịch vụ trọng yếu. Mức độ nên phản ánh cả tác động hiện tại lẫn rủi ro do mất quan sát, theo quy ước nội bộ.

## 11. Runbook cho sự cố thu thập dữ liệu

Runbook nên giúp người trực xác định điểm dữ liệu dừng lại và khôi phục theo từng lớp:

1. Ghi nhận thời điểm cuối cùng có dữ liệu hợp lệ và phạm vi metric/log/trace bị ảnh hưởng.
2. Kiểm tra producer, instrumentation và exporter có tiếp tục phát dữ liệu không.
3. Kiểm tra service discovery, scrape/receiver, xác thực, DNS, TLS và kết nối mạng.
4. Kiểm tra collector/gateway: CPU, bộ nhớ, restart, queue depth, retry, dropped records và lỗi processor.
5. Kiểm tra backend: trạng thái ingestion, giới hạn tốc độ, dung lượng, lỗi ghi và khả năng truy vấn.
6. Xác định dữ liệu bị mất vĩnh viễn, chỉ bị trễ hay đang nằm trong backlog; tránh replay không kiểm soát gây duplicate hoặc quá tải.
7. Khôi phục pipeline theo thứ tự an toàn, theo dõi backlog và xác minh dữ liệu đến đúng phạm vi.
8. Chạy lại kiểm tra freshness, completeness và probe dịch vụ; cập nhật khoảng thời gian thiếu quan sát cho người sở hữu SLO.
9. Ghi lại nguyên nhân, lượng dữ liệu bị mất/trễ, thời gian phục hồi và biện pháp phòng ngừa.

Nếu dữ liệu đã mất vĩnh viễn, không nội suy thành dữ liệu quan sát thật để làm đẹp dashboard hoặc tính SLO. Hãy đánh dấu khoảng trống, áp dụng chính sách SLO đã thống nhất cho dữ liệu không đủ và ghi rõ giới hạn của báo cáo.

## 12. Kiểm thử cảnh báo và chất lượng dữ liệu

Kiểm thử nên bao gồm cả tình huống dịch vụ hỏng và tình huống đường telemetry hỏng. Có thể dùng staging, dữ liệu tổng hợp hoặc fault injection được phê duyệt.

- **Service failure:** làm endpoint kiểm thử trả lỗi có kiểm soát trong khi pipeline vẫn hoạt động. Xác nhận cảnh báo service impact được tạo và định tuyến đúng.
- **Exporter failure:** dừng exporter hoặc chặn scrape trong môi trường thử nghiệm trong khi synthetic probe vẫn thành công. Xác nhận cảnh báo telemetry degradation được tạo.
- **Collector backpressure:** tạo tải kiểm thử để queue tăng hoặc exporter gửi lỗi. Xác nhận cảnh báo phát hiện backlog trước khi dữ liệu quá cũ.
- **Backend ingestion failure:** mô phỏng từ chối ghi hoặc giới hạn tốc độ. Xác nhận lỗi được quan sát từ nguồn health độc lập.
- **Schema/data error:** gửi record thiếu trường bắt buộc, sai kiểu hoặc timestamp không hợp lệ. Xác nhận validation phát hiện và đưa record vào luồng xử lý phù hợp.
- **Partial outage:** làm mất dữ liệu của một khu vực hoặc partition để xác nhận kiểm tra completeness không bị tỷ lệ toàn cục che lấp.
- **Recovery:** khôi phục điều kiện, xác nhận backlog được xử lý, dữ liệu mới liên tục và alert resolve đúng lúc.

Không thử nghiệm bằng cách làm gián đoạn production hoặc tạo dữ liệu giả tác động tới khách hàng khi chưa có quy trình được phê duyệt. Mỗi phép thử cần có bằng chứng về điều kiện kích hoạt, người nhận, nội dung cảnh báo và điều kiện phục hồi.

## 13. Những lỗi thường gặp

- **Coi dashboard trống là dịch vụ down:** có thể chỉ là query sai, target biến mất hoặc collector lỗi. Xác minh bằng probe và nguồn độc lập.
- **Coi không có alert là dịch vụ khỏe:** rule evaluator hoặc notification pipeline cũng có thể hỏng. Cần giám sát chính đường truyền cảnh báo.
- **Chỉ giám sát collector bằng chính collector đó:** một lỗi chung có thể làm mất cả dữ liệu ứng dụng lẫn metric sức khỏe collector. Dùng health check độc lập hoặc giám sát ngoài failure domain.
- **Chỉ kiểm tra tổng khối lượng:** dữ liệu của một khu vực có thể mất trong khi tổng toàn hệ thống vẫn bình thường. Theo dõi completeness theo phạm vi quan trọng.
- **Không phân biệt scrape failure và application failure:** exporter có thể lỗi trong khi ứng dụng vẫn phục vụ. Dùng nhãn và route thể hiện đúng loại sự cố.
- **Không theo dõi độ trễ:** dữ liệu đến muộn vẫn xuất hiện trên dashboard nhưng không còn hữu ích cho paging. Đo freshness và ingestion lag.
- **Replay dữ liệu không kiểm soát:** có thể tạo duplicate, tăng tải backend hoặc làm sai số liệu nghiệp vụ. Cần idempotency, giới hạn tốc độ và đối soát.
- **Không ghi nhận khoảng trống quan sát:** báo cáo SLO có thể bị hiểu sai khi một khoảng thời gian không có dữ liệu. Gắn cờ thiếu dữ liệu và công bố giới hạn đo lường.

## 14. Checklist trước khi đưa vào vận hành

- [ ] Đã phân biệt SLI sức khỏe dịch vụ với SLI sức khỏe thu thập dữ liệu.
- [ ] Đã lập bản đồ đường đi của metric, log, trace và event cùng owner từng lớp.
- [ ] Có kiểm tra freshness, completeness, volume và lỗi ingestion.
- [ ] Có cách phát hiện target hoặc partition biến mất so với danh sách kỳ vọng.
- [ ] Có probe hoặc nguồn xác minh độc lập cho các hành trình quan trọng.
- [ ] Khi mất telemetry, trạng thái được biểu diễn là chưa xác định cho tới khi có bằng chứng đủ tin cậy.
- [ ] Cảnh báo service impact và telemetry degradation được định tuyến tới owner phù hợp.
- [ ] Nội dung cảnh báo nêu rõ thời điểm cuối cùng có dữ liệu tốt và phạm vi bị ảnh hưởng.
- [ ] Runbook hướng dẫn kiểm tra từng lớp, xử lý backlog và xác nhận phục hồi.
- [ ] Đã thử service failure, collection failure, partial outage, dữ liệu sai và recovery.
- [ ] Khoảng thời gian mất dữ liệu được ghi nhận trong đánh giá SLO và báo cáo sự cố.

### Bài tập phân loại

Một dịch vụ tìm kiếm có các dấu hiệu trong cùng khoảng thời gian:

- Dashboard metric ứng dụng không có mẫu mới trong 6 phút.
- Synthetic probe từ hai vị trí bên ngoài trả HTTP 200 và hoàn tất tìm kiếm trong SLO.
- Load balancer vẫn ghi nhận request thật với tỷ lệ 5xx bình thường.
- Scrape target của exporter báo lỗi và collector ghi nhận số lần gửi thất bại tăng.

Hãy trả lời:

1. Bằng chứng hiện tại nghiêng về sự cố dịch vụ hay sự cố thu thập dữ liệu?
2. Đội nào nên nhận cảnh báo chính và cần kiểm tra thành phần nào trước?
3. Có thể kết luận dashboard phản ánh đầy đủ sức khỏe dịch vụ trong khoảng thời gian này không?
4. Cần những điều kiện nào để xác nhận đã phục hồi?

**Gợi ý đáp án:** Bằng chứng nghiêng về sự cố thu thập dữ liệu vì hai probe độc lập và load balancer cho thấy dịch vụ vẫn phục vụ bình thường, trong khi scrape và gửi dữ liệu gặp lỗi. Định tuyến đội observability/platform để kiểm tra exporter, scrape path, collector và backend. Không thể coi dashboard là nguồn đầy đủ trong khoảng thiếu metric; cần ghi nhận khoảng trống quan sát. Chỉ xác nhận phục hồi khi scrape thành công, dữ liệu mới đến liên tục, backlog/lỗi gửi trở về mức bình thường và probe dịch vụ vẫn đáp ứng SLO.

## Kết luận

Sự cố dịch vụ làm suy giảm chức năng người dùng; sự cố thu thập dữ liệu làm suy giảm khả năng quan sát và có thể che khuất trạng thái thật của dịch vụ. Hai sự cố có thể xảy ra riêng rẽ hoặc đồng thời. Hãy giám sát cả hai đường, kiểm tra chất lượng dữ liệu theo nhiều chiều, dùng bằng chứng độc lập để xác minh và biểu diễn rõ trạng thái chưa xác định khi thiếu dữ liệu. Cảnh báo cần định tuyến tới đúng owner, đồng thời ghi nhận khoảng trống quan sát để quyết định vận hành và đánh giá SLO không dựa trên bằng chứng thiếu tin cậy.
