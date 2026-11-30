# Hành vi khi đích chậm, buffer đầy hoặc Worker khởi động lại

Một pipeline hoạt động tốt khi mọi đích đều phản hồi nhanh chưa đủ để chứng minh nó chịu được sự cố. Khi đích chậm, dữ liệu có thể tích lại. Khi buffer đạt giới hạn, luồng có thể chặn, từ chối hoặc loại dữ liệu theo khả năng và cấu hình. Khi Worker khởi động lại, phần dữ liệu còn sử dụng được phụ thuộc nơi nó đã được giữ và trạng thái nào đã được xác nhận.

Trong Datadog Observability Pipelines, cần kiểm tra hành vi theo đúng phiên bản Worker, source, processor, destination và mô hình triển khai. Không suy ra từ chữ “buffer” rằng dữ liệu được giữ vô hạn, hoặc từ chữ “retry” rằng mọi sự kiện sẽ tới đúng một lần.

Bài học dùng logs để minh họa các điều kiện lỗi, cách ước lượng năng lực và phương pháp diễn tập trong lab. Nội dung mô tả những câu hỏi phải xác nhận; nó không công bố một cấu hình mặc định chung cho mọi connector hoặc mọi loại telemetry.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đích chậm, đích từ chối và mất kết nối.
- Theo dõi dữ liệu từ nguồn qua buffer tới đích, gồm cả thời điểm ACK.
- Ước lượng thời gian buffer đầy và thời gian xả backlog.
- Phân biệt backpressure với loại dữ liệu khi quá tải.
- Giải thích khả năng giữ dữ liệu qua graceful restart, crash và mất volume.
- Nhận diện nguy cơ trùng, thiếu hoặc thay thứ tự sau retry và replay.
- Thiết kế phép thử lỗi nhỏ có bằng chứng đầu cuối.
- Xác nhận phục hồi bằng độ mới và độ bao phủ dữ liệu, thay vì chỉ trạng thái tiến trình.

Bạn nên hiểu Worker nhận telemetry, xử lý và chuyển tới một hoặc nhiều destination. Bài học không yêu cầu gây lỗi trên hệ thống production.

## 2. Định nghĩa thành công ở từng chặng

Trước khi thử lỗi, làm rõ các mốc của một record:

```text
Nguồn tạo record.
Nguồn gửi hoặc đưa record vào queue cục bộ.
Worker nhận record.
Record đi qua những bước xử lý cần thiết.
Record được giữ trong buffer theo cơ chế được cấu hình.
Destination chấp nhận hoặc lưu theo ngữ nghĩa giao thức.
Người sử dụng có thể tìm record ở đích.
```

Một tín hiệu ở đầu chuỗi không tự chứng minh mọi bước cuối đã hoàn tất.

| Bằng chứng | Điều đã biết | Điều chưa được bảo đảm |
| --- | --- | --- |
| Lệnh gửi của client không báo lỗi | Client hoàn thành thao tác cục bộ theo API | Worker đã nhận và giữ record |
| Worker báo nhận dữ liệu | Dữ liệu tới phạm vi bộ đếm tương ứng | Processor và mọi destination đều thành công |
| Source nhận ACK | Điều kiện ACK của connector đã được đáp ứng | Mọi đích đã lưu bền, nếu giao thức không quy định điều đó |
| Destination trả thành công | Đích đáp ứng mốc chấp nhận của API hoặc protocol | Record đã được index hoặc tìm kiếm được ngay |
| Record có dấu mốc tìm được | Record đó đi hết đường tới phép xem | Toàn bộ lịch sử không thiếu hoặc trùng |

Khi dùng từ “đã giao”, phải nói rõ đang nói tới mốc nào.

## 3. ACK và độ bền là hai câu hỏi liên quan

ACK là một thông điệp hoặc trạng thái xác nhận theo giao thức. Ý nghĩa của nó phụ thuộc source, Worker và destination.

Cần xác nhận:

- Source được ACK sau khi Worker nhận vào bộ nhớ hay sau một điều kiện khác?
- Buffer được dùng có yêu cầu ghi xuống nơi lưu bền trước ACK không?
- Một topology nhiều đích tính điều kiện hoàn thành thế nào?
- Destination trả thành công khi chấp nhận request hay khi hoàn tất bước lưu nào?
- Khi kết nối mất trước khi nhận phản hồi, bên gửi có thể biết kết quả không?

Không mặc định ACK đồng nghĩa dữ liệu đã được ghi bền ở mọi nơi. Cũng không mặc định mọi source có end-to-end acknowledgement.

### Protocol nguồn ảnh hưởng khả năng chờ

Một nguồn dùng giao thức có cơ chế phản hồi và retry có thể phản ứng khác nguồn UDP. TCP cung cấp đặc tính truyền dữ liệu theo kết nối, nhưng một lần ghi socket thành công vẫn không tự là xác nhận xử lý nghiệp vụ ở đích.

Với UDP, Worker không thể tạo lại datagram mà nó chưa từng nhận. Một buffer lớn phía Worker cũng không bảo vệ được dữ liệu mất trước đầu vào đó.

Muốn phát biểu về độ bền, phải xác định dữ liệu đã tới đâu, được giữ bằng cơ chế gì và những loại lỗi nào đã được thử.

## 4. Đích chậm khác đích lỗi

| Tình huống | Biểu hiện có thể quan sát | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Đích phản hồi chậm | Thời gian gửi tăng, tốc độ hoàn thành giảm | Worker còn bao nhiêu request đang chờ? |
| Đích giới hạn lưu lượng | Phản hồi giới hạn hoặc throughput bị giảm | Connector có xử lý hướng dẫn chờ và retry thế nào? |
| Đích không kết nối được | Lỗi DNS, TCP, TLS hoặc timeout | Lỗi ở mạng, xác minh đích hay địa chỉ? |
| Đích từ chối credential | Lỗi xác thực hoặc quyền | Secret, tài khoản và phạm vi destination có đúng không? |
| Đích từ chối payload | Lỗi schema, kích thước hoặc giá trị | Batch hoặc record nào không hợp lệ? |

Không xem mọi lỗi như tạm thời và có thể giải quyết bằng retry. Một payload sai schema có thể tiếp tục sai trong mọi lần thử. Một credential bị thu hồi cần sửa cấu hình, không chỉ kéo dài thời gian chờ.

Cách phân loại phản hồi, thời gian retry, giới hạn và hành vi với record lỗi phụ thuộc connector. Kiểm tra chúng trên phiên bản được triển khai.

## 5. Đích chậm làm backlog hình thành thế nào?

Một mô hình đơn giản dùng cùng đơn vị record:

```text
λ: tốc độ record đến chặng đệm, record/giây.
μ: tốc độ record hoàn thành khỏi chặng đó, record/giây.
Q: số record đang chờ.
B: dung lượng hữu dụng của buffer theo đơn vị record.
```

Nếu `λ > μ` kéo dài và chưa có drop hoặc chặn:

```text
Tốc độ tăng backlog ≈ λ - μ.
Thời gian tới đầy ≈ (B - Q ban đầu) / (λ - μ).
```

Ví dụ:

```text
Dữ liệu tới: 2.000 record/giây.
Đích xử lý xong: 1.500 record/giây.
Buffer hữu dụng: 20.000 record.
Đang chờ: 5.000 record.

Thời gian tới đầy ≈ (20.000 - 5.000) / 500 = 30 giây.
```

Tăng buffer tạo thêm thời gian chịu đựng chênh lệch, không tự làm đích xử lý nhanh hơn.

### Mô hình phải đúng đơn vị

Một buffer đo bằng byte không thể đưa trực tiếp vào công thức record. Kích thước record thay đổi, overhead, nén và batching còn ảnh hưởng dung lượng thực tế.

Không dùng toàn bộ dung lượng đĩa làm `B` nếu hệ thống còn cần phần dự phòng hoặc cơ chế buffer có overhead. Hãy xác định dung lượng hữu dụng theo cấu hình và đo thực tế.

### Trung bình có thể che burst

Trong một phút, tốc độ trung bình có thể chấp nhận được nhưng vài giây cao điểm vẫn làm queue chạm giới hạn. Đánh giá cả biến thiên, kích thước batch và số request đồng thời.

## 6. Buffer đầy: cần biết chính sách của đúng chặng

Một pipeline có thể có nhiều buffer: ở client nguồn, đầu vào Worker, chặng xử lý, destination và hệ thống phía sau. Chúng không có cùng đơn vị hoặc chính sách.

Những hành vi cần xác nhận theo khả năng được hỗ trợ:

| Hành vi | Hệ quả cần đánh giá |
| --- | --- |
| Chặn hoặc trì hoãn đầu vào | Backpressure có thể truyền về nguồn |
| Từ chối request mới | Nguồn có retry, giữ dữ liệu hay bỏ không? |
| Loại dữ liệu theo chính sách | Có mất bằng chứng và cần số liệu drop rõ |
| Giữ tạm ở chặng khác | Giới hạn và độ bền của chặng đó là gì? |
| Lỗi tiến trình do hết tài nguyên | Dữ liệu đang xử lý và các nguồn khác bị ảnh hưởng ra sao? |

Không coi đây là danh sách tùy chọn chắc chắn có trong mọi phiên bản Worker. Nhiệm vụ của người triển khai là xác nhận những lựa chọn thật sự tồn tại và hành vi được cấu hình.

### Queue đầy ở đâu thì sửa ở đó

Buffer destination đầy do mạng ra ngoài không được giải quyết bằng cách tăng receive buffer UDP một cách tùy ý. Client drop trước khi gửi cũng không được sửa chỉ bằng thêm đĩa cho Worker.

Ghi rõ thành phần, đơn vị, mức giới hạn và chính sách khi đầy trước khi thay giá trị.

## 7. Backpressure có thể chuyển áp lực về phía nguồn

Nếu Worker chờ đầu ra và ngừng nhận nhanh như trước, một nguồn có khả năng chờ có thể tích queue hoặc gửi chậm lại.

Chuỗi tác động có thể là:

```text
Destination chậm
→ Worker tích backlog
→ Worker không nhận thêm theo tốc độ cũ
→ collector nguồn tích dữ liệu
→ nguồn chạm giới hạn hoặc xử lý theo chính sách riêng.
```

Cần kiểm tra toàn chuỗi. Việc Worker không drop chưa chứng minh dữ liệu không bị bỏ ở collector phía trước.

### Đường telemetry có thể ảnh hưởng ứng dụng

Nếu ứng dụng gửi đồng bộ và chờ lâu trên đường telemetry, độ trễ nghiệp vụ có thể tăng. Nếu client bất đồng bộ, áp lực có thể hiện ở bộ nhớ, queue hoặc drop.

Thiết kế ngân sách tài nguyên và cách quan sát lỗi client. Không giả định một lựa chọn “không chặn ứng dụng” vừa luôn giữ đủ dữ liệu vừa không cần buffer.

### UDP không có cùng cơ chế truyền ngược

Khi bên gửi UDP tiếp tục gửi, Worker không thể dùng ACK ứng dụng để yêu cầu nó chờ nếu giao thức nguồn không có cơ chế đó. Khi quá tải, mất gói có thể xảy ra ở các lớp trước khi Worker đếm được record.

Đây là một điều kiện thiết kế, không phải lỗi có thể loại bỏ chỉ bằng một cờ retry trong destination.

## 8. Retry, timeout và nguy cơ trùng

Xét chuỗi sự kiện:

```text
Worker gửi một batch.
Destination ghi batch.
Phản hồi bị mất trước khi Worker nhận được.
Worker không biết chắc kết quả và thử lại theo chính sách.
```

Destination có thể nhận hai lần. Khả năng xử lý trùng phụ thuộc protocol, định danh, cơ chế idempotency và cấu hình được hỗ trợ.

Không gọi đường dữ liệu là exactly-once nếu chưa có bằng chứng cho cả những tình huống kết quả không rõ như trên.

### Timeout không luôn hủy công việc phía đích

Worker dừng chờ không có nghĩa destination chắc chắn đã dừng xử lý. Một request retry có thể chồng lên việc phía đích còn làm.

Timeout quá ngắn có thể tạo nhiều lần thử. Timeout quá dài có thể giữ tài nguyên chờ lâu. Chọn theo hành vi đích, ngân sách độ trễ và khả năng connector.

### Retry không giữ vô hạn

Cần biết dữ liệu đang retry nằm ở đâu, giới hạn nào áp dụng, có tuổi tối đa hoặc điều kiện kết thúc không và khi vượt giới hạn xảy ra gì.

Backoff có thể giảm áp lực trong sự cố; cơ chế phân tán nhịp nếu được hỗ trợ có thể tránh nhiều Worker cùng thử lại. Cấu hình thực tế phải được kiểm tra, không tự suy ra từ tên destination.

## 9. Nhiều destination: một nhánh lỗi có làm nhánh khác chậm?

Fan-out có thể tạo buffer riêng hoặc các ràng buộc khác theo topology. Dù tách logic, những nhánh vẫn có thể dùng chung CPU, RAM, đĩa và mạng.

Cần thử:

- Nhánh Datadog chậm, nhánh lưu trữ còn hoàn thành theo thiết kế không?
- Nhánh storage lỗi, ACK cho nguồn được quyết định thế nào?
- Queue một nhánh đầy có làm source hoặc nhánh khác dừng không?
- Một nhánh chỉ có nhu cầu tùy chọn có bị xem như bắt buộc không?
- Retry có tạo trùng ở đúng nhánh hay ở nhiều nhánh?

Không mặc định thành công ở một destination tương đương thành công của record trên toàn pipeline.

### Fallback phải giữ chính sách dữ liệu

Nếu Worker thực hiện masking bắt buộc, đường fallback gửi raw trực tiếp không thể được xem là thay thế tương đương khi nó bỏ qua masking.

Nếu cần một đích dự phòng hoặc đường giữ lỗi, xác nhận connector, quyền, hợp đồng field và lifecycle. Không mặc định có sẵn dead-letter destination cho mọi luồng.

## 10. Worker khởi động lại: dữ liệu có thể nằm ở nhiều trạng thái

Tại thời điểm dừng, record có thể:

```text
Chưa tới Worker và còn ở nguồn.
Đã nhận vào bộ nhớ.
Đang ở processor.
Đã được đưa vào buffer theo cấu hình.
Đang gửi tới destination.
Đích đã nhận nhưng Worker chưa ghi nhận phản hồi.
Đã được xem là hoàn thành.
```

Các trạng thái có rủi ro khác nhau. Việc có buffer đĩa không tự bảo vệ mọi record từng đi qua bộ nhớ hoặc đang chờ kết quả.

Cần xác nhận những mốc checkpoint hoặc độ bền mà phiên bản cùng topology cung cấp. Không tự đặt giả định về việc từng record được ghi đồng bộ xuống đĩa.

### Dữ liệu bền cần cả phương tiện lưu còn tồn tại

Nếu cơ chế dùng lưu trữ đĩa, phải biết đường dữ liệu có nằm trên volume được giữ đúng vòng đời không. Một đường trong filesystem tạm của container có thể không còn khi container bị tạo lại.

Persistent volume còn tồn tại cũng chưa đủ nếu Worker không được gắn lại đúng đường, quyền hoặc định dạng không còn tương thích với phiên bản mới.

## 11. Graceful shutdown, crash và mất node cần thử riêng

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Dừng có kiểm soát | Worker xử lý đầu vào, flush hoặc giữ buffer theo cơ chế nào? |
| Hết thời gian dừng rồi bị cưỡng bức | Record đang xử lý và trạng thái đã ghi còn gì? |
| Tiến trình crash | Dữ liệu bộ nhớ mất hay được nguồn retry theo giao thức? |
| Container được tạo lại, cùng volume | Buffer còn được nhận diện và replay đúng không? |
| Mất volume hoặc node chứa dữ liệu | Có bản sao nào khác cùng cơ chế phục hồi không? |
| Nâng cấp phiên bản | Format buffer và trạng thái có tương thích theo đường nâng cấp được hỗ trợ không? |

Một lần restart nhanh thành công không chứng minh chịu được mất đĩa. Một pod mới ở node khác cũng không tự mang theo dữ liệu local của node cũ.

### Cho thời gian dừng phù hợp nhưng không giả định vô hạn

Thời gian grace của nền tảng cần phù hợp với cách Worker dừng. Tuy nhiên, nếu đích vẫn lỗi hoặc backlog quá lớn, không thể giả định tăng grace luôn giúp xả hết.

Mục tiêu có thể là giữ an toàn phần đã được buffer theo cơ chế hỗ trợ, thay vì buộc mọi record tới đích trước khi tiến trình dừng. Phải xác định và kiểm tra mục tiêu đó.

## 12. Sau khi chạy lại: replay có thể đổi thứ tự

Dữ liệu cũ trong buffer có thể được gửi trong lúc dữ liệu mới vẫn đến. Nhiều nguồn, batch, kết nối hoặc retry có thể ảnh hưởng thứ tự ở đích.

Không dùng thứ tự xuất hiện trong tìm kiếm như bằng chứng chắc chắn về thứ tự nghiệp vụ. Giữ timestamp sự kiện, nguồn và định danh phù hợp để điều tra.

### Trùng cần được đối chiếu theo tập record

Trong lab, mỗi event có thể mang một ID giả trong thuộc tính log để đối chiếu. Không đưa ID đó vào tag custom metrics cho từng sự kiện.

Số record bằng nhau trước và sau chưa chứng minh không thiếu: một record mất và một record khác trùng có thể bù tổng số.

Nếu so theo ID, vẫn phải biết ID có thực sự duy nhất trong phạm vi nguồn và lần thử không. Cần giữ schema cùng timestamp để tránh trộn nhiều lần chạy.

### Dữ liệu xuất hiện muộn có thể nằm ở khoảng cũ

Record replay thường cần được tìm theo timestamp mà pipeline áp dụng. Nếu timestamp là thời điểm sự kiện trước restart, cửa sổ “vài phút gần nhất” có thể không thấy nó.

Kiểm tra khả năng tiếp nhận dữ liệu muộn cùng giới hạn của destination, không mặc định mọi replay đều được chấp nhận.

## 13. Khôi phục kết nối chưa có nghĩa backlog đã hết

Khi destination trở lại, cần năng lực xử lý lớn hơn tốc độ dữ liệu mới nếu muốn xả backlog.

Mô hình đơn giản:

```text
Q: backlog cần xả.
λ: tốc độ dữ liệu mới.
μ: tốc độ hoàn thành sau phục hồi.

Nếu μ > λ:
Thời gian xả gần đúng ≈ Q / (μ - λ).
```

Ví dụ backlog 20.000 record, dữ liệu mới 2.000 record/giây, đích hoàn thành 3.000 record/giây:

```text
20.000 / (3.000 - 2.000) = 20 giây.
```

Nếu `μ = λ`, backlog không giảm trong mô hình ổn định. Nếu `μ < λ`, nó vẫn tăng dù kết nối không còn báo lỗi.

### Xả nhanh có thể gặp giới hạn đích

Một đợt replay mạnh có thể làm destination giới hạn lưu lượng hoặc tăng tải xử lý. Kiểm tra rate limit, mức song song và khả năng hệ thống theo connector.

Không tăng mọi retry hoặc concurrency ngay khi thấy đích phục hồi. Cần giữ nguồn và đích trong ngân sách vận hành đã được đo.

## 14. Tín hiệu cần quan sát theo thời gian

| Nhóm | Câu hỏi |
| --- | --- |
| Input | Record và byte đến, nguồn còn đủ độ bao phủ không? |
| Processing | Lỗi parse, biến đổi, record bị loại có thay đổi không? |
| Buffer | Dung lượng, tuổi dữ liệu chờ và mức tăng/giảm ra sao? |
| Destination | Latency, throughput, lỗi, retry và kết quả theo nhánh? |
| Tài nguyên | CPU, RAM, đĩa, I/O và mạng có áp lực không? |
| Output | Record có tới, đúng field và còn đủ để truy vấn không? |
| Freshness | Độ trễ sự kiện tới điểm quan sát đã trở lại mức phù hợp chưa? |

Tên metric nội bộ và đơn vị cụ thể cần theo phiên bản triển khai. Không tạo một dashboard dựa trên tên đoán từ những khái niệm trong bảng.

### Tuổi dữ liệu khác mức đầy

Một queue ít record vẫn có thể chứa những record rất cũ. Một queue nhiều record có thể chỉ là burst ngắn vừa đến.

Theo dõi cả lượng chờ và độ mới theo khả năng hỗ trợ. Không dùng một tỷ lệ đầy thấp làm bằng chứng duy nhất rằng pipeline đang đáp ứng thời gian cần thiết.

### Telemetry của pipeline có thể dùng chính đường đang lỗi

Nếu số liệu cảnh báo đi qua cùng destination đang ngừng nhận, khả năng quan sát sự cố có thể bị ảnh hưởng. Cần hiểu đường giám sát và có điểm kiểm tra độc lập phù hợp với yêu cầu vận hành.

## 15. Diễn tập lỗi nhỏ trong môi trường lab

Dùng một nguồn lab, destination thử và lượng dữ liệu có giới hạn. Không chặn endpoint dùng chung hoặc làm đầy đĩa production để thử hành vi.

Một record giả để đối chiếu có thể có dạng:

```json
{
  "message": "Worker recovery lab event",
  "test_run": "worker-recovery-lab",
  "lab_event_id": "event-0001",
  "sequence": 1,
  "env": "lab"
}
```

Thêm timestamp theo hợp đồng nguồn và sử dụng ID khác cho từng event trong tập thử. ID là thuộc tính log, không phải tag của mọi metric.

### Ma trận thử

| Phép thử | Điều kiện tạo lỗi trong lab | Bằng chứng cần có |
| --- | --- | --- |
| Baseline | Đích phản hồi bình thường | Tập record và field đúng |
| Đích chậm | Endpoint thử có độ trễ được kiểm soát | Queue, latency và độ mới thay đổi |
| Đích không khả dụng | Tạm dừng đúng đích thử theo phạm vi đã chọn | Retry cùng hành vi nguồn |
| Buffer đạt giới hạn | Giới hạn nhỏ được hỗ trợ trên nhánh lab, tải hữu hạn | Drop hoặc backpressure đúng cấu hình |
| Graceful restart | Dừng bằng cơ chế bình thường | Record còn và hành vi nhận lại |
| Crash hoặc cưỡng bức dừng | Chỉ trên Worker lab đã tách riêng | Phần dữ liệu còn, thiếu, trùng |
| Mất lưu trữ | Phép thử riêng với tài nguyên lab có thể bỏ | Giới hạn bảo vệ dữ liệu được xác nhận |
| Một nhánh lỗi | Destination khác vẫn hoạt động | Tác động chéo theo topology |

Không phải mọi phép thử đều cần làm ngay. Chọn những tình huống thuộc yêu cầu độ bền của hệ thống, bảo đảm môi trường và cách thu hồi lỗi rõ ràng.

Không ép buffer đầy bằng cách tạo lượng dữ liệu vô hạn. Một giới hạn thử phù hợp và số lượng biết trước giúp đối chiếu tốt hơn.

## 16. Đối soát sau mỗi phép thử

Ghi tập event kỳ vọng cùng những biến đổi có chủ đích. Sau khi hệ thống ổn định, phân biệt:

```text
Event đã tới destination.
Event tới nhiều lần.
Event chưa tới nhưng còn bằng chứng trong buffer.
Event bị loại theo chính sách đã xác nhận.
Event chưa rõ trạng thái vì thiếu bằng chứng.
```

Nếu pipeline có filtering, không gọi mọi ID không có ở đích là mất ngoài dự kiến. Nếu destination chỉ cho thấy một tập index được giữ, cần đối chiếu chính sách index hoặc đường kiểm chứng phù hợp.

Đếm cả ID cùng số lần xuất hiện. So field quan trọng để biết replay không làm hỏng timestamp, unit, ID hoặc dữ liệu cần điều tra.

### Chưa thấy không đồng nghĩa mất vĩnh viễn

Có thể dữ liệu còn chờ, nằm ở cửa sổ sự kiện cũ hoặc bị query loại. Ngược lại, “sẽ tới sau” cũng cần bằng chứng buffer hoặc retry, không chỉ hy vọng.

Khi không xác định được, báo rõ chặng cuối đã xác nhận và giới hạn của phép đo.

## 17. Chọn hành động theo nguyên nhân

| Bằng chứng | Hướng xử lý cần xem xét |
| --- | --- |
| Đích giới hạn lưu lượng | Điều chỉnh tốc độ và song song theo khả năng hỗ trợ, xem năng lực đích |
| Credential hoặc TLS lỗi | Sửa đúng danh tính, quyền hoặc trust; giữ xác minh đích |
| Payload không hợp lệ | Sửa hợp đồng dữ liệu, giới hạn record hoặc mapping |
| Buffer chỉ chịu burst ngắn | Đánh giá dung lượng cùng tài nguyên trong ngân sách |
| Quá tải kéo dài | Giảm dữ liệu không cần thiết hoặc sửa năng lực điểm nghẽn |
| Cardinality tăng mạnh | Sửa chiều động tại nguồn hoặc bước xử lý phù hợp |
| Restart mất phần buffer dự kiến phải bền | Kiểm tra loại buffer, volume, path, quyền và cơ chế restart |
| Replay tạo trùng | Kiểm tra retry, ACK và khả năng idempotency của đích |

Không vô hiệu TLS, gửi sang đích chưa được phép hoặc bỏ qua masking để nhanh chóng hết lỗi. Những thay đổi đó làm khác hợp đồng dữ liệu, không đơn thuần sửa năng lực.

Nếu cần thay cấu hình, thử phạm vi nhỏ và ghi mốc. Giữ phương án trở về cấu hình trước theo quy trình, đồng thời không mặc định buffer của hai phiên bản có thể dùng thay thế tùy ý.

## 18. Xác nhận phục hồi theo mục tiêu dịch vụ dữ liệu

Một Worker có health check tốt chỉ xác nhận những điều health check đó đo. Phục hồi cần thêm bằng chứng:

- Destination hoàn thành dữ liệu mới theo thiết kế.
- Backlog giảm hoặc trở về mức nền phù hợp.
- Freshness của nguồn quan trọng đạt kỳ vọng.
- Không còn drop hoặc lỗi mới ngoài chính sách.
- Record có field và phạm vi đúng ở từng đích.
- Tập nguồn không bị giảm âm thầm.
- Tài nguyên không tiếp tục tăng bất thường.

Ghi khoảng dữ liệu có thể thiếu hoặc trùng. Dữ liệu mới tốt không tự chứng minh mọi dữ liệu trước sự cố đã được gửi bù.

Mức sử dụng thấp hơn sau sự cố cũng không tự là tối ưu. Nó có thể phản ánh drop, mất nguồn hoặc một nhánh vẫn chưa nhận dữ liệu.

## 19. Mẫu hồ sơ hành vi lỗi

```text
Worker / phiên bản / topology:
Nguồn và protocol:
Destination cùng cơ chế phản hồi:
Hợp đồng ACK đã xác nhận:

Buffer: vị trí, đơn vị và giới hạn:
Độ bền và volume theo vòng đời triển khai:
Hành vi khi đầy:
Retry / timeout / điều kiện kết thúc:
Ảnh hưởng giữa các nhánh:

Tốc độ tới và hoàn thành theo đơn vị thống nhất:
Freshness cần đạt:
Hành vi graceful shutdown:
Hành vi crash / tạo lại / mất volume:
Đường nâng cấp được hỗ trợ:

Tập event lab:
Bằng chứng trước, trong và sau lỗi:
ID tới / trùng / còn chờ / bị loại / chưa rõ:
Field và timestamp đã kiểm tra:
Giới hạn độ bền chưa được bảo đảm:
Hành động vận hành và người phụ trách:
```

Mẫu là tài liệu kiểm chứng, không phải schema cấu hình Worker. Không điền secret, token hoặc payload nhạy cảm vào hồ sơ.

## 20. Bài tập thực hành tư duy

Một Worker nhận 2.000 record/giây nhưng đích chỉ hoàn thành 1.500. Buffer hữu dụng có 20.000 chỗ và đang chứa 5.000 record. Người vận hành tăng gấp đôi buffer, restart container với filesystem tạm, rồi thấy health check xanh. Họ kết luận mọi dữ liệu đã được giữ và gửi đúng một lần.

Hãy trả lời:

1. Theo mô hình đơn giản, trước thay đổi còn khoảng bao lâu tới đầy?
2. Tăng buffer có sửa chênh lệch năng lực kéo dài không?
3. Cần biết gì về nơi giữ dữ liệu trước khi tạo lại container?
4. Health check xanh chưa xác nhận những điều kiện phục hồi nào?
5. Một batch được đích ghi nhưng phản hồi mất có thể gây rủi ro gì khi retry?
6. Nếu throughput sau phục hồi là 3.000 record/giây và backlog 20.000, thời gian xả gần đúng là bao lâu trong cùng giả định?
7. Những ID và field nào cần đối soát để biết thiếu hoặc trùng?
8. Một nhánh còn hoạt động có đủ chứng minh toàn pipeline hoàn tất không?

Bài làm đạt yêu cầu khi tách ACK, buffer, độ bền và kết quả ở đích, đồng thời giữ rõ giả định của các phép tính.

## 21. Tự kiểm tra

1. Đích chậm, từ chối xác thực và từ chối payload cần được xử lý khác nhau ra sao?
2. ACK cần được gắn với mốc nào trước khi nói dữ liệu đã bền?
3. Buffer đầy có thể truyền áp lực về nguồn bằng những cơ chế nào?
4. Vì sao một nguồn UDP không có cùng mô hình backpressure với nguồn có phản hồi?
5. Timeout hoặc retry có thể tạo dữ liệu trùng trong tình huống kết quả không rõ nào?
6. Graceful restart, crash và mất volume khác nhau về bằng chứng cần có ra sao?
7. Khi nào kết nối đã phục hồi nhưng backlog chưa thể giảm?
8. Số record trước và sau bằng nhau có chứng minh không thiếu hoặc trùng không?
9. Bằng chứng nào xác nhận cả độ mới, độ bao phủ và field sau phục hồi?

Hãy trả lời bằng trạng thái của một record và chặng đã được xác nhận. Một pipeline có thể vận hành đáng tin cậy khi hành vi lúc chậm, đầy và khởi động lại được hiểu rõ, được thử trong phạm vi phù hợp và được ghi nhận cùng những giới hạn thật sự của nó.
