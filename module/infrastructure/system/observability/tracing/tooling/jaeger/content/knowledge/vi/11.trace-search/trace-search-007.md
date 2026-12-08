# Đọc danh sách, biểu đồ phân tán và phân bố thời lượng của kết quả

Trang tìm kiếm của Jaeger giúp người vận hành chuyển từ một tập trace đã lưu sang những request cụ thể cần điều tra. Sau khi chọn service, operation, khoảng thời gian và các điều kiện lọc, Jaeger Query trả về danh sách trace phù hợp. Danh sách cho biết mỗi trace bắt đầu khi nào, kéo dài bao lâu và có bao nhiêu span hoặc service tham gia. Biểu đồ phân tán giúp nhìn nhanh các trace theo thời điểm và thời lượng, từ đó nhận ra nhóm request chậm, ngoại lệ và thay đổi theo thời gian.

Trong Jaeger v2, trace được tiếp nhận qua OTLP, đi qua Collector pipeline và được ghi vào storage. Thành phần Query đọc dữ liệu từ storage để phục vụ giao diện tìm kiếm. Vì vậy, kết quả trên UI phụ thuộc cả điều kiện tìm kiếm, sampling, khả năng lập chỉ mục và giới hạn truy vấn của backend. Đọc đúng bảng kết quả và biểu đồ giúp tránh kết luận sai khi chỉ nhìn một trace đơn lẻ hoặc một nhóm trace đã được lấy mẫu.

## 1. Từ điều kiện tìm kiếm tới tập kết quả

Trước khi đọc biểu đồ, cần hiểu Jaeger đang tìm kiếm tập dữ liệu nào. Một truy vấn thường xác định:

- **Service:** dịch vụ phát ra trace hoặc service được chọn trong giao diện.
- **Operation:** thao tác hoặc endpoint cụ thể thuộc service.
- **Time range / Lookback:** khoảng thời gian cần khảo sát.
- **Tags hoặc điều kiện thuộc tính:** lọc trace theo các trường được storage hỗ trợ tìm kiếm.
- **Duration:** giới hạn thời lượng tối thiểu hoặc tối đa nếu giao diện và backend hỗ trợ.
- **Limit:** số trace tối đa được trả về trong một lần tìm kiếm.

Các bộ lọc này kết hợp để tạo ra tập kết quả. Ví dụ, tìm service `checkout`, operation `POST /orders`, trong 30 phút gần nhất, có thời lượng lớn hơn 1 giây sẽ trả về một nhóm request phù hợp với các điều kiện đó. Biểu đồ và danh sách chỉ mô tả tập kết quả đã lọc; chúng không đại diện mặc định cho toàn bộ traffic của hệ thống.

Một truy vấn nên bắt đầu với phạm vi đủ rộng để xác định xu hướng, sau đó thu hẹp dần. Nếu ngay từ đầu chọn duration tối thiểu quá cao hoặc một tag quá đặc thù, các trace quan trọng có thể bị loại khỏi tập kết quả. Ngược lại, khoảng thời gian quá rộng có thể làm truy vấn chậm hoặc vượt giới hạn số kết quả.

Hãy ghi nhớ các điều kiện đang dùng khi so sánh hai lần tìm kiếm. Nếu một truy vấn dùng 15 phút còn truy vấn kia dùng 24 giờ, hoặc một truy vấn lọc operation trong khi truy vấn kia không lọc, hình dạng phân bố thời lượng không thể so sánh trực tiếp.

## 2. Đọc danh sách kết quả trace

Danh sách kết quả là nơi xác định trace cụ thể để mở và phân tích. Tùy phiên bản Jaeger UI và backend, tên hoặc tập cột có thể khác nhau, nhưng thường có các thông tin sau:

| Trường thường gặp | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Trace ID | Định danh duy nhất của trace | Dùng để mở trace hoặc đối chiếu log |
| Start Time | Thời điểm trace bắt đầu | Xác định trace thuộc giai đoạn nào của sự cố |
| Duration | Khoảng thời gian tổng thể của trace | Tìm request chậm hoặc ngoại lệ |
| Service / Operation | Service và thao tác gắn với kết quả | Nhận diện luồng nghiệp vụ được tìm kiếm |
| Spans | Số span trong trace | Nhận biết trace có ít hay nhiều bước được instrument |
| Services | Số service tham gia trace | Nhận biết mức độ liên dịch vụ của request |

Không phải mọi giao diện đều hiển thị tất cả trường trong cùng một bảng. Một số phiên bản đặt service và operation ở bộ lọc tìm kiếm, trong khi danh sách kết quả tập trung vào trace ID, thời điểm, duration và số span. Hãy đọc nhãn cột thực tế của bản Jaeger đang triển khai.

### Start Time

Start Time cho biết trace bắt đầu lúc nào. Khi điều tra sự cố, đối chiếu thời điểm này với deployment, alert, log ứng dụng và thay đổi hạ tầng. Một cụm trace chậm bắt đầu ngay sau rollout có thể gợi ý tương quan với phiên bản mới; tuy nhiên, thời điểm tương quan chưa chứng minh nguyên nhân.

Cần phân biệt múi giờ hiển thị của trình duyệt với timestamp lưu trong trace. Khi đối chiếu log hoặc hệ thống khác, thống nhất timezone và kiểm tra đồng bộ đồng hồ giữa các node. Clock skew có thể làm thứ tự span hoặc mốc thời gian nhìn thấy khác với thực tế.

### Duration

Duration của trace phản ánh khoảng thời gian từ lúc hoạt động đầu tiên bắt đầu đến lúc hoạt động cuối cùng kết thúc trong trace. Nó không phải tổng cộng thời lượng của mọi span. Các span con thường chạy lồng nhau hoặc song song; cộng duration của chúng sẽ đếm trùng thời gian.

Ví dụ, một request kéo dài 800 ms có thể chứa hai lời gọi downstream chạy song song, mỗi lời gọi 500 ms. Tổng duration của các span con là 1.000 ms, nhưng trace vẫn có thể kết thúc sau khoảng 800 ms nếu hai lời gọi chồng lấp thời gian. Vì vậy, dùng Duration của trace để đánh giá thời gian end-to-end, rồi mở trace để tìm span nào đóng góp vào độ trễ.

### Số span và số service

Trace có nhiều span có thể phản ánh request đi qua nhiều bước hoặc instrumentation chi tiết. Trace có ít span có thể là thao tác đơn giản, nhưng cũng có thể do thiếu instrumentation hoặc sampling ở một số thành phần. Số service cho biết mức độ tham gia liên dịch vụ, nhưng không nói service nào là nguyên nhân chậm. Cần mở trace để xem cây span và thời lượng từng bước.

## 3. Đọc biểu đồ phân tán

Biểu đồ phân tán trong trang kết quả giúp nhìn các trace theo hai chiều: thời điểm bắt đầu và thời lượng. Trong cách trình bày phổ biến, trục ngang biểu diễn Start Time, trục dọc biểu diễn Duration; mỗi điểm đại diện cho một trace trong tập kết quả. Nhãn, thang đo và tương tác có thể thay đổi theo phiên bản UI.

```mermaid
flowchart TB
    A["Trục dọc: Duration"] --> B["Điểm nằm cao hơn thường là trace lâu hơn"]
    C["Trục ngang: Start Time"] --> D["Điểm dịch sang phải là trace bắt đầu muộn hơn"]
    B --> E["Tìm cụm điểm cao hoặc điểm ngoại lệ"]
    D --> E
    E --> F["Chọn trace và mở chi tiết để tìm span gây chậm"]
```

Một số hình dạng thường gặp:

- **Cụm điểm thấp và tương đối đều:** phần lớn trace có thời lượng gần nhau trong khoảng thời gian đang xem.
- **Một vài điểm nằm cao hơn rõ rệt:** có trace chậm bất thường so với phần còn lại.
- **Một dải điểm cao xuất hiện cùng thời điểm:** có thể có một giai đoạn mà nhiều request cùng chậm, cần đối chiếu với deployment, tải hoặc dependency.
- **Các điểm cao xuất hiện rải rác:** có thể là request đặc biệt, dữ liệu đầu vào khác nhau hoặc lỗi không ổn định.
- **Một cụm điểm thay đổi dần theo thời gian:** có thể phản ánh độ trễ tăng từ từ, thay đổi traffic mix hoặc một dependency xuống cấp.

Không kết luận nguyên nhân chỉ từ vị trí điểm. Một trace có duration cao có thể do xử lý nghiệp vụ lâu, chờ database, retry, lock, network hoặc thời gian chờ message. Biểu đồ chỉ giúp tìm trace cần mở; span waterfall và thuộc tính bên trong trace mới cho biết bước nào tiêu tốn thời gian.

Nếu biểu đồ dùng thang log hoặc tự động co giãn, khoảng cách trực quan giữa hai điểm không nhất thiết tương ứng với chênh lệch tuyến tính. Hãy đọc nhãn trục và đơn vị trước khi ước lượng. Khi so sánh nhiều khoảng thời gian, giữ cùng bộ lọc và cùng cách hiển thị để tránh nhầm thay đổi thang đo với thay đổi hiệu năng.

## 4. Hiểu phân bố thời lượng của tập kết quả

Phân bố thời lượng cho biết trace trong tập kết quả tập trung ở vùng nhanh hay chậm, độ phân tán lớn đến đâu và có đuôi dài hay không. Có thể đọc phân bố từ biểu đồ, bộ lọc duration và cột Duration của danh sách; nếu phiên bản UI hoặc công cụ tích hợp có histogram riêng, hãy dùng histogram để nhìn số lượng trace trong từng khoảng thời lượng.

Ví dụ một tập kết quả có phân bố như sau:

| Khoảng duration | Số trace | Diễn giải |
|---|---:|---|
| Dưới 100 ms | 620 | Nhóm request nhanh chiếm đa số |
| 100–300 ms | 270 | Nhóm thời lượng trung bình |
| 300–1.000 ms | 85 | Nhóm chậm hơn cần theo dõi |
| 1–3 giây | 20 | Các trường hợp chậm rõ rệt |
| Trên 3 giây | 5 | Ngoại lệ cần mở trace để điều tra |

Bảng trên chỉ là dữ liệu minh họa, không phải thống kê mặc định của Jaeger. Khi đọc kết quả thực tế, hãy kiểm tra tổng số trace được trả về và giới hạn truy vấn. Nếu UI chỉ hiển thị một số lượng tối đa, phần đuôi phân bố có thể bị cắt hoặc không đại diện đầy đủ.

Một phân bố lệch phải thường gặp trong hệ thống request: nhiều trace ngắn, ít trace rất dài. Khi đó, giá trị trung bình có thể bị kéo lên bởi một số ngoại lệ. Median (p50), p95 và p99 thường hữu ích hơn để mô tả các vùng khác nhau của phân bố, nhưng Jaeger UI không nhất thiết tính hoặc hiển thị mọi percentile cho tập kết quả. Có thể xuất dữ liệu phù hợp hoặc dùng metrics backend để tính percentile trên một tập quan sát đại diện.

Cần phân biệt duration của trace với latency metric của service. Trace là các request được ghi nhận và có thể đã qua sampling; metric latency thường được tổng hợp trên một tập request lớn hơn. Hai nguồn có thể khác nhau về phạm vi, sampling, bucket và thời gian tổng hợp. Không dùng một vài trace trong UI để thay thế SLI hoặc histogram latency của service.

## 5. Kết hợp danh sách và biểu đồ để tìm ngoại lệ

Cách hiệu quả là dùng biểu đồ để xác định vùng đáng chú ý, sau đó dùng danh sách để chọn trace cụ thể:

1. Chạy truy vấn với service, operation và khoảng thời gian phù hợp.
2. Quan sát biểu đồ phân tán để tìm cụm điểm có duration cao hoặc thay đổi theo thời gian.
3. Thu hẹp thời gian quanh vùng bất thường nếu cần.
4. Dùng cột Duration để tìm trace dài nhất hoặc so sánh các kết quả gần nhau.
5. Mở một trace đại diện và một trace bình thường để đối chiếu.
6. So sánh span server, client và dependency để xác định bước làm tăng latency.
7. Kiểm tra Resource attributes như `service.version`, `deployment.environment.name` và metadata Kubernetes nếu có.
8. Đối chiếu với log, metric, deployment và trạng thái hạ tầng tại cùng thời điểm.

Ví dụ, biểu đồ cho thấy một nhóm trace của `checkout` tăng từ khoảng 200 ms lên hơn 2 giây trong một giai đoạn. Mở một trace chậm và thấy span gọi `payment` chiếm phần lớn thời gian; tiếp tục mở span con hoặc trace liên quan để kiểm tra database, retry và network. Nếu trace bình thường có cùng route nhưng span payment ngắn, đây là manh mối để khoanh vùng dependency.

Không chọn duy nhất trace chậm nhất rồi xem đó là đại diện cho toàn bộ sự cố. Trace cực đoan có thể do request đặc biệt hoặc dữ liệu bất thường. Hãy mở một số trace ở vùng phân bố khác nhau, ví dụ gần median, gần p95 và ở đuôi cao, để hiểu sự khác biệt.

## 6. Đọc phân bố theo thời gian và so sánh các giai đoạn

Trục Start Time giúp xác định thời điểm các trace chậm xuất hiện. Hãy chia khoảng thời gian tìm kiếm thành các giai đoạn trước, trong và sau sự cố hoặc rollout. Giữ nguyên service, operation, tag và duration filter khi so sánh.

Ví dụ:

| Giai đoạn | Duration thường thấy | Dấu hiệu cần xem |
|---|---|---|
| Trước rollout | 100–250 ms | Đường nền để so sánh |
| Ngay sau rollout | 200–600 ms | Độ trễ tăng trên nhiều trace |
| Trong lúc tải cao | 300 ms–2 giây | Độ trễ có thể tăng cùng traffic hoặc queue |
| Sau rollback | Trở lại 100–250 ms | Tương quan với thay đổi phiên bản |

Các khoảng thời lượng trong bảng là ví dụ. Khi phân tích thực tế, dùng kết quả và metrics của môi trường đang vận hành. Nếu một vùng có nhiều trace chậm trùng thời điểm pod restart hoặc dependency mất kết nối, kiểm tra log và metric tương ứng.

Nếu số trace kết quả tăng hoặc giảm mạnh giữa các giai đoạn, hãy kiểm tra sampling và lưu lượng trước khi kết luận latency thay đổi. Một chính sách sampling mới có thể làm tỷ lệ trace được lưu thay đổi; một operation có traffic thấp có thể không xuất hiện trong một khoảng ngắn dù service vẫn hoạt động.

Khi so sánh nhiều phiên bản, dùng Resource attribute `service.version` nếu đã được instrument nhất quán. Nếu UI không hỗ trợ lọc trực tiếp theo trường đó, mở trace để kiểm tra thuộc tính hoặc dùng bộ lọc tag mà backend hỗ trợ. Đừng giả định mọi Resource attribute hiển thị trong chi tiết trace đều có thể tìm kiếm như nhau.

## 7. Những yếu tố làm sai lệch cách đọc kết quả

### Sampling

Nếu SDK dùng head sampling, chỉ một phần trace có thể được gửi tới Jaeger. Nếu Collector dùng tail sampling, trace được giữ hoặc loại theo policy. Tập kết quả khi đó không phải mẫu ngẫu nhiên đơn giản nếu policy ưu tiên trace lỗi hoặc chậm. Phân bố duration trong Jaeger có thể có đuôi dài hơn thực tế vì hệ thống cố ý giữ trace chậm; hoặc bỏ sót một số nhóm nếu head sampling loại chúng từ đầu.

### Giới hạn số kết quả

Query có thể giới hạn số trace trả về để bảo vệ storage và UI. Nếu số kết quả vượt limit, danh sách có thể không bao phủ toàn bộ khoảng thời gian. Không suy ra số lượng request hoặc tỷ lệ lỗi từ số hàng đang hiển thị nếu chưa biết giới hạn và sampling.

### Điều kiện tìm kiếm

Duration filter, tag, service hoặc operation có thể loại các trace khỏi tập dữ liệu. Nếu dùng min duration để chỉ xem request chậm, biểu đồ sẽ không còn phần trace nhanh để làm đường nền. Ghi lại điều kiện tìm kiếm khi lưu ảnh hoặc chia sẻ kết quả.

### Khả năng lập chỉ mục của storage

Một số thuộc tính có thể xuất hiện trong chi tiết trace nhưng không được hỗ trợ làm điều kiện tìm kiếm ở backend hoặc chưa được lập chỉ mục. Nếu bộ lọc tag không trả về kết quả, xác minh tên trường, kiểu dữ liệu và khả năng tìm kiếm của storage trước khi kết luận trace không tồn tại.

### Đồng hồ và khoảng thời gian

Clock skew giữa các host có thể làm Start Time và thứ tự span lệch. Chọn khoảng thời gian quá hẹp cũng có thể bỏ sót trace bắt đầu trước cửa sổ nhưng kết thúc trong cửa sổ, tùy cách backend xác định thời gian tìm kiếm. Khi điều tra request dài, mở rộng lookback và đối chiếu timestamp trong trace.

## 8. Mở trace từ kết quả để xác định nguyên nhân

Khi chọn một hàng hoặc điểm trên biểu đồ, mở trace detail để xem toàn bộ span mà Jaeger đã lưu. Trace view thường hiển thị timeline dạng waterfall, cây quan hệ cha-con, service, operation, duration, tags, events và links.

Một cách đọc thực tế:

- Tìm root/server span để hiểu thời lượng end-to-end của request.
- Xem span con nào bắt đầu sớm, kết thúc muộn hoặc chiếm khoảng thời gian lớn.
- Phân biệt thời gian span chồng lấp với thời gian tuần tự; không cộng duration của các span song song.
- Kiểm tra status, exception event, HTTP response code và thuộc tính retry.
- Mở span client để xác định dependency được gọi và đối chiếu với span server ở downstream nếu có.
- Kiểm tra trace ID và parent span ID để xác nhận quan hệ không bị đứt.

Nếu một span client kéo dài nhưng không có span server tương ứng, có thể downstream chưa được instrument, context propagation bị mất, hoặc span server không được sampling/lưu lại. Nếu cả client và server span đều có mặt, so sánh thời gian và thuộc tính để phân biệt chờ mạng với xử lý bên trong dịch vụ.

Trace detail chỉ hiển thị dữ liệu được export và lưu thành công. Span bị sampling loại, filter xóa hoặc exporter drop sẽ không xuất hiện. Vì vậy, một cây span thiếu nhánh không nhất thiết chứng minh request không gọi dependency đó.

## 9. Ví dụ điều tra từ phân bố duration

Giả sử đội vận hành nhận cảnh báo latency của `checkout`. Họ chạy tìm kiếm với service `checkout`, operation `POST /orders`, lookback 1 giờ và nhận được 1.000 trace. Biểu đồ cho thấy phần lớn điểm nằm dưới 300 ms, nhưng một cụm khoảng 40 điểm kéo dài từ 1,5 đến 4 giây trong 10 phút cuối.

Quy trình điều tra:

1. Giữ nguyên bộ lọc và thu hẹp khoảng thời gian vào 10 phút có cụm điểm cao.
2. Mở một trace gần 2 giây và một trace gần 4 giây.
3. So sánh root span và các span downstream để tìm dependency chiếm thời gian.
4. Phát hiện các trace chậm đều có span client gọi `inventory` kéo dài, trong khi `payment` vẫn ở mức bình thường.
5. Kiểm tra span server của `inventory`, tìm thấy thời gian chờ database tăng và retry xuất hiện.
6. Đối chiếu metrics database, connection pool và log của `inventory` tại cùng thời điểm.
7. Kiểm tra phiên bản dịch vụ, số pod và node để xem vấn đề tập trung ở một nhóm workload hay xảy ra trên toàn bộ service.

Kết quả của ví dụ không phải kết luận từ biểu đồ đơn thuần. Biểu đồ giúp phát hiện cụm bất thường; danh sách giúp chọn trace đại diện; trace detail cung cấp bằng chứng về span; metrics và log giúp xác nhận nguyên nhân ở dependency.

## 10. Khi biểu đồ hoặc danh sách không như mong đợi

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có trace trong storage nhưng không thấy trong tìm kiếm | Sai service, operation, lookback hoặc tag filter | Bỏ dần bộ lọc và mở rộng khoảng thời gian |
| Danh sách có kết quả nhưng biểu đồ trống | Lỗi hiển thị, dữ liệu không đủ cho chart hoặc khác biệt phiên bản UI | Thử tải lại, kiểm tra console/UI version và đọc bảng kết quả |
| Biểu đồ có vài điểm rất cao | Trace ngoại lệ, request dài hoặc lỗi dependency | Mở nhiều trace ở vùng cao và so sánh span |
| Không thấy trace chậm dù metrics báo latency cao | Sampling, filter, giới hạn kết quả hoặc backend không lưu đủ trace | Kiểm tra sampling policy, exporter drop và query limit |
| Số span giữa các trace chênh lệch lớn | Khác biệt luồng nghiệp vụ, instrumentation hoặc sampling | So sánh service, operation, phiên bản và cây span |
| Duration nhìn bất thường | Clock skew, span thiếu hoặc cách diễn giải khoảng thời gian | Kiểm tra timestamp, host clock và trace detail |
| Tìm kiếm theo tag không trả kết quả | Backend không index trường hoặc sai kiểu/khóa | Xác minh schema và khả năng tìm kiếm của storage |
| Kết quả thay đổi mạnh sau rollout | Traffic mix, sampling hoặc service version thay đổi | So sánh cùng operation, cùng thời gian và cùng policy |

Nếu Jaeger Query trả về lỗi hoặc timeout, kiểm tra log và metric của Query service, storage latency, index và giới hạn truy vấn. UI không thể hiển thị dữ liệu mà Query không trả về. Nếu Query trả kết quả nhưng trace detail tải lỗi, kiểm tra đường đọc chi tiết trace và backend storage.

## 11. Checklist đọc kết quả tìm kiếm

- Xác nhận service, operation, lookback, duration filter, tag và limit trước khi phân tích.
- Đọc Start Time, Duration, Trace ID và số span/service trong danh sách.
- Kiểm tra đơn vị và thang đo của biểu đồ phân tán.
- Dùng biểu đồ để tìm cụm hoặc điểm ngoại lệ, không dùng nó để kết luận nguyên nhân.
- Đọc phân bố thời lượng theo nhóm nhanh, trung vị và đuôi chậm; lưu ý giới hạn kết quả.
- Mở nhiều trace đại diện ở các vùng duration khác nhau.
- Phân tích waterfall, status, events, links và span attributes.
- Đối chiếu `service.version`, môi trường, pod và node khi có metadata.
- Xem xét ảnh hưởng của head/tail sampling và filter.
- So sánh các khoảng thời gian với cùng điều kiện tìm kiếm.
- Đối chiếu trace với metrics, logs, deployment và trạng thái dependency.
- Ghi lại query filter cùng khoảng thời gian khi chia sẻ kết quả điều tra.

Danh sách kết quả cho biết trace nào cần xem, biểu đồ phân tán cho thấy thời điểm và thời lượng của các trace trong tập tìm kiếm, còn phân bố duration giúp nhận diện nhóm nhanh, nhóm chậm và ngoại lệ. Khi kết hợp ba góc nhìn này với trace detail và metrics, người vận hành có thể đi từ dấu hiệu bất thường đến span hoặc dependency liên quan. Luôn xem xét sampling, query limit và khả năng của storage để hiểu đúng phạm vi dữ liệu Jaeger v2 đang hiển thị.
