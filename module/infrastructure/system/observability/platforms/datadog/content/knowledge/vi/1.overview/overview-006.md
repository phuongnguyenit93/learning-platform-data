# Luồng dữ liệu từ nguồn phát sinh đến truy vấn và cảnh báo

Một ứng dụng đã ghi log không có nghĩa là log đó đã có thể tìm kiếm. Agent đang chạy không có nghĩa là mọi metric đều đến được Datadog. Một dashboard hiển thị dữ liệu cũng chưa chứng minh rằng monitor đã đánh giá đúng phạm vi và gửi thông báo đến đúng người.

Để vận hành hệ thống bằng dữ liệu, cần hiểu toàn bộ đường đi: dữ liệu được tạo ở đâu, ai thu thập, điều gì bị biến đổi hoặc loại bỏ, dữ liệu xuất hiện trong truy vấn khi nào và điều kiện nào dẫn đến cảnh báo. Mỗi chặng có trách nhiệm, độ trễ và cách kiểm chứng riêng.

Bài học này xây dựng mô hình để đọc luồng dữ liệu trong Datadog, áp dụng cho hạ tầng và ứng dụng có metrics, logs, traces cùng những tín hiệu liên quan. Mục tiêu là có thể lần theo một điểm dữ liệu từ nguồn đến kết quả vận hành, thay vì chỉ kiểm tra một thành phần đơn lẻ.

## 1. Bức tranh tổng thể của đường dữ liệu

Một luồng tổng quát có thể được biểu diễn như sau:

```mermaid
flowchart LR
    S[Nguồn phát sinh] --> C[Thu thập hoặc tiếp nhận cục bộ]
    C --> P[Xử lý và bổ sung ngữ cảnh]
    P --> T[Vận chuyển]
    T --> I[Tiếp nhận tại nền tảng]
    I --> R[Xử lý theo loại tín hiệu]
    R --> D[Lưu giữ và phục vụ truy vấn]
    D --> Q[Truy vấn và dashboard]
    D --> M[Đánh giá monitor]
    M --> N[Định tuyến thông báo]
    N --> A[Con người hoặc quy trình phản ứng]
```

Đây là mô hình chức năng. Một hệ thống thực tế có thể gộp nhiều bước vào một thành phần, có thêm collector trung gian hoặc đi thẳng từ nguồn đến một API tiếp nhận. Thứ tự của một số phép xử lý cũng phụ thuộc loại dữ liệu và đường tích hợp.

Ví dụ:

- Metrics của host có thể được Datadog Agent thu thập rồi gửi đến Datadog.
- Ứng dụng có thể gửi metrics tùy chỉnh qua DogStatsD đến Agent trước khi được chuyển tiếp.
- Thư viện tracing có thể gửi dữ liệu APM qua Agent theo cấu hình hỗ trợ.
- Logs có thể đi từ file, stdout hoặc một nguồn được tích hợp qua bộ thu thập và pipeline xử lý.
- Dữ liệu của dịch vụ cloud có thể đến từ tích hợp với nhà cung cấp, theo cơ chế truy cập hoặc chuyển tiếp được cấu hình.
- Hệ thống dùng OpenTelemetry có thể có SDK hoặc collector trong đường đi, rồi xuất dữ liệu qua phương thức Datadog hỗ trợ.

Không phải tín hiệu nào cũng đi qua Agent trên host. Khi chẩn đoán, phải vẽ đúng tuyến của tín hiệu đang xét, bao gồm từng thành phần trung gian.

## 2. Chặng 1: nguồn tạo ra dữ liệu

### 2.1. Nguồn có thể là gì?

| Nguồn | Dữ liệu thường phát sinh | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Hệ điều hành, host, container | CPU, bộ nhớ, filesystem, mạng, trạng thái tiến trình | Đo trên tài nguyên nào và trong phạm vi nào? |
| Ứng dụng | Metrics nghiệp vụ, logs, spans, profiles | Đo sự kiện nào, tại thời điểm nào và có đủ ngữ cảnh không? |
| Cơ sở dữ liệu, cache, hàng đợi | Kết nối, truy vấn, độ trễ, backlog, lỗi | Có quyền truy cập và bật khả năng quan sát cần thiết chưa? |
| Dịch vụ cloud | Metrics, logs, sự kiện và metadata tài nguyên | Dữ liệu cập nhật theo nhịp nào, thuộc account và region nào? |
| Hệ thống triển khai | Deploy, thay đổi cấu hình, phiên bản | Mốc thay đổi có gắn với đúng service và môi trường không? |

Dữ liệu chỉ tồn tại nếu nguồn thực sự phát nó hoặc một bộ thu thập thực sự đo được nó. Việc cài Agent không tự tạo ra mọi span nghiệp vụ, mọi log lỗi hoặc mọi metric doanh thu mà người dùng muốn xem.

### 2.2. Định nghĩa dữ liệu trước khi gửi

Giả sử một ứng dụng phát metric `shop.checkout.completed`. Cần định nghĩa “completed” là gì:

- Đã bắt đầu xử lý checkout?
- Đã nhận được kết quả thanh toán thành công?
- Đã ghi đơn hàng thành công?
- Đã trả response thành công cho phía khách?

Các định nghĩa khác nhau tạo ra số liệu khác nhau khi có retry, timeout hoặc xử lý bất đồng bộ. Nếu một thao tác có thể được thử lại, cần quyết định mỗi lần thử hay mỗi kết quả nghiệp vụ được tính là một lần.

Đơn vị cũng phải rõ. Một giá trị thời lượng `250` có thể là mili giây hoặc micro giây. Nếu nguồn và dashboard hiểu khác nhau, pipeline vẫn có thể hoạt động hoàn toàn về mặt truyền tải nhưng kết luận vận hành sẽ sai.

### 2.3. Gắn thời gian và định danh từ nguồn

Nguồn nên cung cấp hoặc cho phép xác định:

- Thời điểm sự kiện hoặc phép đo xảy ra.
- Service, môi trường và phiên bản khi thích hợp.
- Tài nguyên liên quan như host, container, cluster hoặc region.
- Định danh tương quan cho một thao tác, nếu cần nối logs và traces.
- Thuộc tính nghiệp vụ đủ để giải thích dữ liệu mà không thu thập thông tin nhạy cảm không cần thiết.

Một định danh được gắn sai từ đầu có thể lan qua mọi dashboard và cảnh báo. Ngược lại, một thuộc tính không được tạo tại nguồn có thể không còn cách khôi phục chính xác ở cuối đường đi.

## 3. Chặng 2: thu thập và tiếp nhận cục bộ

### 3.1. Vai trò của Agent và các bộ thu thập

Datadog Agent là một thành phần thường gặp trong việc thu thập dữ liệu hạ tầng và kết nối dữ liệu ứng dụng đến nền tảng. Tùy cấu hình, các chức năng liên quan có thể gồm chạy integration check, tiếp nhận metrics qua DogStatsD, thu thập logs hoặc tiếp nhận dữ liệu tracing.

Bên cạnh Agent có thể có thư viện trong ứng dụng, collector OpenTelemetry, bộ chuyển tiếp cloud hoặc thành phần khác. Mỗi thành phần cần được xác định bằng vai trò cụ thể:

```text
Ứng dụng tạo span
  → thư viện tracing giữ ngữ cảnh và hoàn tất span
  → đầu nhận tracing được cấu hình
  → vận chuyển đến Datadog
```

Một thư viện tracing hoạt động trong tiến trình không đồng nghĩa đầu nhận đã sẵn sàng. Một Agent khỏe cũng không chứng minh thư viện đã được khởi tạo hoặc request thực tế đã được instrument.

### 3.2. Kiểm tra ba điều riêng biệt

Đối với một bộ thu thập, ba câu hỏi cần kiểm tra độc lập là:

1. **Có chạy không?** Tiến trình hoặc dịch vụ đang hoạt động và không liên tục khởi động lại.
2. **Có đọc được nguồn không?** Đường dẫn, quyền truy cập, socket, endpoint hoặc quyền cloud đúng.
3. **Có phát hiện và gửi đúng dữ liệu không?** Check, cấu hình nguồn, bộ lọc và đầu ra thực sự khớp tín hiệu cần lấy.

Ví dụ, log collector đang chạy nhưng không có quyền đọc file mới sẽ không gửi log của ứng dụng. Agent kết nối được Datadog nhưng không khám phá đúng container sẽ vẫn thiếu dữ liệu từ container đó.

### 3.3. Mô hình kéo và đẩy

Ở mô hình kéo, bộ thu thập chủ động đọc một nguồn hoặc truy vấn một endpoint. Ở mô hình đẩy, nguồn hoặc thành phần trung gian gửi dữ liệu đến nơi tiếp nhận. Một pipeline có thể kết hợp cả hai.

| Mô hình | Điều cần chú ý |
| --- | --- |
| Kéo | Tần suất thu thập, quyền truy cập, timeout của nguồn, trạng thái lần kiểm tra gần nhất |
| Đẩy | Địa chỉ đầu nhận, xác thực, khả năng kết nối, tốc độ gửi và hành vi khi đầu nhận bận |
| Chuyển tiếp qua trung gian | Cấu hình tại từng bước, độ trễ tích lũy, bộ đệm và chính sách thử lại |

Dữ liệu cloud có thể có nhịp công bố riêng. Một tích hợp vừa được bật chưa có dữ liệu ngay không nhất thiết là hỏng; cần phân biệt thời gian khởi tạo hợp lý với lỗi quyền hoặc sai tài nguyên.

### 3.4. Vòng đời tài nguyên ngắn làm việc thu thập khó hơn

Container hoặc job có thể kết thúc trước lần thu thập tiếp theo. File log có thể được xoay vòng hoặc xóa; dữ liệu trong bộ nhớ đệm có thể mất khi tiến trình dừng đột ngột. Cách phát dữ liệu và flush khi kết thúc cần phù hợp với tuổi thọ công việc.

Không giả định mọi tín hiệu đều có thể đọc lại từ nguồn sau khi nguồn đã biến mất. Nếu dữ liệu cần cho điều tra sự cố ở các job ngắn, hãy kiểm chứng riêng trường hợp job hoàn thành bình thường và trường hợp bị dừng bất ngờ.

## 4. Chặng 3: xử lý và làm giàu dữ liệu

Dữ liệu có thể được xử lý tại nguồn, Agent, collector trung gian hoặc trong nền tảng. Cần biết phép biến đổi nào diễn ra ở đâu, vì một thuộc tính đã bị xóa sớm thường không thể dùng để lọc ở chặng sau.

### 4.1. Các phép xử lý thường gặp

| Phép xử lý | Mục đích | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| Parse | Tách trường từ JSON hoặc văn bản | Trường nằm trong message, không được nhận diện như mong muốn |
| Chuẩn hóa thời gian | Xác định timestamp và múi giờ | Dữ liệu xuất hiện ngoài cửa sổ truy vấn |
| Chuẩn hóa service, env, version | Tạo ngữ cảnh nhất quán | Một service bị tách thành nhiều nhóm hoặc gộp sai môi trường |
| Làm giàu metadata | Bổ sung host, container, cloud, team | Tag sai có thể dẫn điều tra đến sai tài nguyên |
| Lọc | Loại dữ liệu không cần thiết | Mất bằng chứng nếu điều kiện quá rộng |
| Lấy mẫu | Giảm khối lượng theo chính sách | Tập được giữ không đại diện cho tổng thể nếu diễn giải sai |
| Che hoặc loại bỏ dữ liệu nhạy cảm | Giảm thông tin không cần thu thập | Có thể còn rò rỉ ở trường khác hoặc làm mất ngữ cảnh cần dùng |
| Tổng hợp | Gom nhiều quan sát thành dữ liệu gọn hơn | Chi tiết bị mất, phép tổng hợp có thể không phù hợp đại lượng |

Không phải đường dữ liệu nào cũng hỗ trợ mọi phép xử lý ở mọi vị trí. Thiết kế thực tế cần dựa trên khả năng của tích hợp và sản phẩm đang sử dụng.

### 4.2. Ví dụ một log qua xử lý

Ứng dụng phát bản ghi minh họa sau:

```json
{
  "time": "2026-11-29T03:15:00.120Z",
  "severity": "ERROR",
  "app": "checkout-api",
  "environment": "prod",
  "release": "2026.11.29.1",
  "message": "Payment authorization timed out",
  "duration_ms": 2000,
  "request_id": "req-pipeline-example-01"
}
```

Quy tắc xử lý có thể diễn giải `time` làm thời điểm sự kiện, `severity` làm mức độ, đồng thời ánh xạ các trường nguồn vào ngữ cảnh service, environment và version phù hợp. Cách ánh xạ này phải được cấu hình hoặc hỗ trợ bởi tích hợp; việc đặt một khóa JSON bất kỳ không bảo đảm nó trở thành thuộc tính chuẩn của Datadog.

Sau xử lý, người vận hành kỳ vọng có thể tìm bản ghi theo service, môi trường, khoảng thời gian và thuộc tính lỗi đã xác định. Nếu log vẫn có mặt nhưng `service` bị gán sai, việc tìm kiếm theo service đúng có thể trả về rỗng.

### 4.3. Tác động của thứ tự xử lý

Giả sử pipeline cần xóa dữ liệu nhạy cảm khỏi một trường, rồi tạo thêm một trường từ bản gốc. Nếu thứ tự hoặc điều kiện không đúng, bản sao mới có thể vẫn chứa thông tin nhạy cảm. Tương tự, bộ lọc dựa trên `env` chỉ có tác dụng đúng nếu `env` đã được nhận diện tại thời điểm áp dụng.

Khi sửa pipeline, cần nghĩ đến cả dữ liệu mới và khả năng dùng dữ liệu cũ. Một thay đổi trong quy tắc tiếp nhận không nên được mặc định là sẽ viết lại toàn bộ lịch sử đã lưu.

### 4.4. Tag có giá trị vận hành và có chi phí

Các khóa như `service`, `env`, `version`, region hoặc cluster giúp phân tách đúng phạm vi truy vấn. Tuy nhiên, thêm định danh riêng của từng request vào tag metric có thể tạo rất nhiều chuỗi thời gian.

Quy tắc hợp lý là chọn thuộc tính theo câu hỏi cần trả lời và loại tín hiệu. Trường chi tiết dùng để tìm một log hoặc một trace không nhất thiết phù hợp để phân nhóm mọi metric. Tên endpoint có tham số riêng cũng nên được chuẩn hóa thành route khi có thể, thay vì tạo tên mới cho từng tài nguyên.

## 5. Chặng 4: vận chuyển đến Datadog

### 5.1. Điểm đến, xác thực và kết nối

Đường vận chuyển cần đúng site hoặc khu vực Datadog của tổ chức, đúng loại đầu nhận và phương thức xác thực tương ứng. Một cấu hình gửi dữ liệu đến nhầm site có thể khiến người dùng không thấy dữ liệu trong tổ chức đang mở dù thành phần gửi có vẻ đã hoạt động.

Các nhóm lỗi phổ biến gồm:

- DNS hoặc kết nối mạng không hoạt động.
- Firewall, proxy hoặc chính sách mạng chặn đường gửi.
- Thông tin xác thực thiếu, sai hoặc bị thu hồi.
- Endpoint, site hoặc cấu hình TLS không phù hợp.
- Giới hạn hoặc khả năng xử lý khiến dữ liệu bị từ chối hay chậm lại.
- Hàng đợi nội bộ đầy hoặc tiến trình kết thúc trước khi gửi xong.

Thông tin xác thực cần được quản lý bằng cơ chế bí mật thích hợp. Tránh đưa khóa vào ví dụ công khai, log chẩn đoán hoặc kho mã nguồn.

### 5.2. Bộ đệm và retry có giới hạn

Bộ đệm giúp hấp thụ dao động ngắn giữa tốc độ tạo dữ liệu và tốc độ gửi. Retry có thể khắc phục lỗi tạm thời. Tuy nhiên, cả hai đều phụ thuộc giới hạn bộ nhớ, dung lượng, thời gian và cách triển khai của từng thành phần.

Không giả định Agent, thư viện hay collector luôn lưu bền vững mọi dữ liệu cho đến khi mạng phục hồi. Cần biết:

1. Dữ liệu được giữ trong bộ nhớ hay trên đĩa?
2. Hàng đợi tối đa bao nhiêu và khi đầy thì bỏ dữ liệu nào?
3. Retry kéo dài đến lúc nào và có backoff không?
4. Khi khởi động lại, dữ liệu chờ gửi có còn không?
5. Thành phần có metric hoặc log về dữ liệu bị bỏ, gửi lỗi và hàng đợi không?

Với đường gửi dùng datagram, việc gửi thành công ở ứng dụng có thể chỉ có nghĩa dữ liệu đã được đưa vào ngăn xếp mạng cục bộ. Nó không bảo đảm nền tảng cuối cùng đã nhận và lưu dữ liệu. Mức bảo đảm phải được đánh giá theo toàn bộ tuyến truyền.

### 5.3. Retry có thể tạo bản sao

Nếu nơi gửi không nhận được phản hồi sau khi nơi nhận đã xử lý dữ liệu, lần gửi lại có thể tạo dữ liệu lặp tùy cơ chế của đường truyền và đầu nhận. Không mặc định rằng mọi dữ liệu telemetry đều có bảo đảm xử lý đúng một lần.

Với chỉ số nghiệp vụ quan trọng, phải hiểu tác động của bản sao, retry và cách đếm. Dữ liệu quan sát hỗ trợ vận hành; việc dùng nó làm sổ cái tài chính hoặc nguồn sự thật giao dịch cần một thiết kế riêng đáp ứng yêu cầu tương ứng.

### 5.4. Độ trễ là tổng của nhiều chặng

```text
Độ trễ thấy được dữ liệu ≈
  thời gian chờ thu thập
  + thời gian chờ gom lô hoặc flush
  + thời gian chờ hàng đợi
  + thời gian mạng và retry
  + thời gian xử lý phía tiếp nhận
  + thời gian để truy vấn nhìn thấy dữ liệu
```

Công thức là mô hình tư duy, không phải cam kết thời gian của Datadog. Các chặng có thể chạy chồng lên nhau, và đặc điểm cụ thể thay đổi theo loại tín hiệu.

Một biểu đồ luôn chậm hơn thời gian thực một khoảng ổn định khác với một đường gửi có độ trễ tăng dần. Trường hợp thứ hai có thể phản ánh backlog hoặc tốc độ xử lý không theo kịp nguồn.

## 6. Chặng 5: tiếp nhận, lưu giữ và khả năng truy vấn

### 6.1. Phân biệt các trạng thái của dữ liệu

Các trạng thái dưới đây giúp tránh những kết luận quá sớm:

| Trạng thái | Điều đã biết | Điều chưa được bảo đảm |
| --- | --- | --- |
| Được tạo | Nguồn đã phát hoặc ghi dữ liệu | Bộ thu thập đã đọc được |
| Được thu thập | Một thành phần đã nhận dữ liệu nguồn | Đã gửi thành công đến Datadog |
| Được gửi | Đã có hành động vận chuyển | Đầu nhận đã chấp nhận và xử lý đầy đủ |
| Được tiếp nhận | Nền tảng nhận dữ liệu theo đường đã cấu hình | Mọi trường đều đúng và mọi truy vấn đều thấy được |
| Được xử lý, lưu giữ | Đã đi qua các chính sách tương ứng | Người dùng hiện tại có quyền và đang truy vấn đúng phạm vi |
| Có thể truy vấn | Dữ liệu xuất hiện trong một truy vấn phù hợp | Dashboard và monitor đang dùng cùng điều kiện |
| Được đánh giá | Monitor đã thực hiện đánh giá theo cấu hình | Thông báo đã được định tuyến và nhận thành công |

Đối với logs, khái niệm tiếp nhận, lập chỉ mục, lưu trữ dài hạn hoặc khả năng tìm kiếm phụ thuộc cấu hình và sản phẩm đang sử dụng. Đối với traces, dữ liệu được thu thập và tập trace được giữ để tìm kiếm cũng có thể khác nhau. Không dùng một trạng thái làm tên gọi chung cho tất cả các trạng thái còn lại.

### 6.2. Loại tín hiệu quyết định hình thức lưu và truy vấn

Metrics thường được phục vụ dưới dạng chuỗi thời gian, với các phép tổng hợp theo thời gian và theo nhóm tag. Logs giữ bản ghi cùng thuộc tính để tìm kiếm và phân tích theo khả năng được cấu hình. Traces giữ thông tin về span và quan hệ thực thi theo chính sách thu thập, xử lý và lưu giữ. Profiles giữ thông tin thực thi được tổng hợp theo loại profile và ngữ cảnh.

Vì vậy, không thể giả định “đã lưu telemetry” đồng nghĩa mọi truy vấn đều có cùng độ phân giải, thời gian lưu giữ và mức chi tiết.

Một biểu đồ dài ngày có thể dùng mức tổng hợp khác với biểu đồ vài phút. Một tập trace được lựa chọn để điều tra có thể ưu tiên trường hợp lỗi hoặc chậm. Cần hiểu nguồn dữ liệu của kết quả trước khi dùng nó để tính tỷ lệ trên toàn bộ request.

### 6.3. Chính sách chi phí đặt ở nhiều vị trí

Quyết định lọc ở nguồn có thể giảm khối lượng tạo ra và vận chuyển. Lọc sau một chặng tiếp nhận chỉ tác động từ chặng đó trở đi. Lựa chọn lập chỉ mục hoặc lưu giữ có thể thay đổi khả năng tìm kiếm và chi phí liên quan, nhưng không nên mặc định sẽ giảm mọi thành phần chi phí trước đó.

Khi đặt mục tiêu giảm chi phí, hãy ghi rõ đang giảm đại lượng nào: số chuỗi metric, khối lượng log được gửi, lượng dữ liệu được xử lý, tập dữ liệu có thể tìm kiếm hay thời gian lưu giữ. Cách tính cụ thể cần đối chiếu cấu hình và điều khoản dịch vụ đang dùng.

## 7. Chặng 6: từ dữ liệu đến truy vấn và dashboard

### 7.1. Truy vấn có thể làm dữ liệu đúng trông như dữ liệu thiếu

Một truy vấn phụ thuộc vào:

- Tên metric hoặc loại dữ liệu đúng.
- Khoảng thời gian và múi giờ.
- Bộ lọc service, môi trường, phiên bản, region hoặc tài nguyên.
- Phạm vi quyền truy cập.
- Phép phân nhóm, tổng hợp và biến đổi.
- Đặc điểm của việc lấy mẫu, lưu giữ hoặc dữ liệu đến muộn.

Giả sử nguồn ghi timestamp sai sang ngày hôm trước. Log vẫn có thể được nhận nhưng không xuất hiện khi người dùng tìm trong “15 phút gần nhất”. Nếu log bị gắn `env:production` trong khi truy vấn dùng `env:prod`, tăng cửa sổ thời gian cũng không sửa được vấn đề.

Bắt đầu chẩn đoán bằng bộ lọc đủ rộng có kiểm soát, rồi thu hẹp từng điều kiện. Tránh thay đổi ngẫu nhiên nhiều điều kiện cùng lúc vì sẽ khó biết điều gì thực sự làm dữ liệu xuất hiện.

### 7.2. Phép tổng hợp ảnh hưởng kết luận

Một tổng lưu lượng và trung bình lưu lượng trên từng instance trả lời hai câu hỏi khác nhau. Tỷ lệ lỗi toàn service cần tính từ tổng số lỗi và tổng số request trong cùng phạm vi; trung bình các tỷ lệ ở các nhóm có tải khác nhau có thể gây lệch.

Tương tự, không lấy trung bình các percentile của các instance để suy ra percentile toàn hệ thống. Cần dùng dữ liệu phân bố và phép tổng hợp hỗ trợ ý nghĩa đó.

Dashboard nên thể hiện rõ đơn vị, khoảng quan sát và phạm vi tag. Một widget mang tên “Latency” nhưng không cho biết đó là trung bình, p95 hay p99 dễ dẫn đến quyết định sai khi xảy ra sự cố.

### 7.3. Dashboard không tự định nghĩa monitor

Dashboard có thể đang dùng bộ lọc hoặc biến số do người xem lựa chọn. Monitor có truy vấn, cửa sổ và phạm vi riêng. Nếu dashboard đang xem `prod` nhưng monitor gồm cả môi trường thử nghiệm, hai kết quả có thể khác dù cùng một metric.

Khi đối chiếu, cần so sánh các thành phần thực tế: truy vấn, phạm vi tag, phép tổng hợp, thời gian đánh giá, cách xử lý dữ liệu thiếu và dữ liệu đến muộn. Tên hiển thị giống nhau không đủ để bảo đảm hai đối tượng tương đương.

## 8. Chặng 7: đánh giá monitor

Monitor biến dữ liệu thành trạng thái theo điều kiện và lịch đánh giá đã cấu hình. Trạng thái có thể phản ánh bình thường, cảnh báo, vi phạm điều kiện hoặc thiếu dữ liệu tùy loại monitor và thiết lập.

### 8.1. Một monitor cần nhiều hơn một ngưỡng

Ví dụ ý định vận hành là: “Phát hiện khi tỷ lệ request checkout thất bại tăng cao trong production.” Để biến ý định này thành cấu hình có ý nghĩa, cần xác định:

1. Request và thất bại được định nghĩa như thế nào.
2. Nguồn dữ liệu và metric nào được dùng.
3. Service, môi trường và các nhóm cần tách riêng.
4. Cửa sổ đánh giá và tần suất dữ liệu về.
5. Ngưỡng cảnh báo, ngưỡng vi phạm và điều kiện phục hồi nếu có.
6. Hành vi khi không có traffic hoặc thiếu dữ liệu.
7. Độ trễ dữ liệu cần tính đến.
8. Người nhận và thông tin điều tra cần có.

Nếu service chỉ có một request trong vài phút, một lỗi có thể tạo tỷ lệ 100% nhưng chưa đủ bối cảnh để hiểu quy mô. Có thể cần xem thêm lưu lượng tối thiểu hoặc một điều kiện phù hợp với mức độ ảnh hưởng thực tế.

### 8.2. Dữ liệu đến muộn và cửa sổ đánh giá

Giả sử sự kiện xảy ra lúc 10:00:00, được gửi lúc 10:00:15 và chỉ có thể truy vấn lúc 10:00:30. Một monitor đánh giá quá sát hiện tại có thể chưa nhìn thấy dữ liệu đó.

Các loại monitor và nguồn dữ liệu có thể hỗ trợ những lựa chọn về cửa sổ hoặc độ trễ đánh giá. Mục tiêu là cân bằng tốc độ phát hiện với tính đầy đủ của dữ liệu. Chờ quá ít có thể tạo kết quả dao động; chờ quá lâu làm chậm phản ứng.

Độ trễ đánh giá không sửa được dữ liệu mất hẳn. Nó chỉ hữu ích khi dữ liệu thực sự đến sau một khoảng thời gian có thể dự kiến.

### 8.3. Dữ liệu thiếu cần một chính sách rõ

Không có dữ liệu có thể có nghĩa:

- Dịch vụ đã dừng.
- Đường thu thập bị lỗi.
- Không có traffic trong khoảng đó.
- Nhóm tag chưa từng tồn tại hoặc đã biến mất.
- Metric chỉ được phát khi có một loại sự kiện cụ thể.

Cần chọn hành vi phù hợp với ý nghĩa metric. Với heartbeat của một thành phần phải hoạt động liên tục, mất dữ liệu có thể là vấn đề cần điều tra. Với bộ đếm chỉ xuất hiện khi có một nghiệp vụ hiếm, không có điểm mới có thể là bình thường.

Nếu cần phân biệt service không có traffic và telemetry bị mất, thường phải có thêm tín hiệu về tình trạng thu thập hoặc hoạt động của thành phần. Một metric đơn lẻ không phải lúc nào cũng đủ.

### 8.4. Nhóm cảnh báo và vòng đời phục hồi

Một monitor có thể đánh giá toàn bộ phạm vi hoặc theo từng nhóm như service, host, region. Quá nhiều nhóm có thể tạo nhiều thông báo; gộp quá rộng có thể che khuất một nhóm nhỏ nhưng quan trọng.

Điều kiện phục hồi cần phản ánh việc hệ thống đã trở lại trạng thái chấp nhận được. Nếu dữ liệu mới không còn đến, không nên tự suy ra “đã hết lỗi” mà chưa hiểu chính sách dữ liệu thiếu. Khi kiểm chứng monitor, cần xem cả đường đi từ bình thường sang vi phạm và từ vi phạm về bình thường.

## 9. Chặng 8: định tuyến thông báo và phản ứng

### 9.1. Cảnh báo và thông báo là hai kết quả khác nhau

Monitor có thể chuyển trạng thái đúng nhưng thông báo chưa đến được người chịu trách nhiệm. Các nguyên nhân gồm định tuyến sai, tích hợp chưa hoàn tất, cấu hình im lặng, thời gian bảo trì, chính sách nhóm hoặc lỗi ở hệ thống nhận.

Một phép thử đầu cuối cần xác nhận:

```text
Dữ liệu đúng
  → truy vấn đúng
  → trạng thái monitor đúng
  → hành động thông báo được tạo
  → đúng nơi nhận nhận được
  → người xử lý hiểu phải làm gì
```

Gửi thử một thông báo kiểm tra có thể xác nhận một phần đường định tuyến, nhưng chưa chứng minh truy vấn và điều kiện monitor sẽ phát hiện đúng sự cố thực tế. Kiểm thử trạng thái bằng dữ liệu thử có kiểm soát mới giúp kiểm tra phần đó.

### 9.2. Thông báo cần đủ ngữ cảnh để hành động

Một thông báo hữu ích thường nêu:

- Service và môi trường bị ảnh hưởng.
- Điều kiện nào đã vi phạm và phạm vi thời gian.
- Nhóm tài nguyên hoặc phiên bản liên quan, nếu có.
- Liên kết đến monitor, dashboard hoặc truy vấn điều tra.
- Hướng kiểm tra đầu tiên và tài liệu vận hành phù hợp.
- Trách nhiệm xử lý hoặc đường liên hệ được quy định.

Thông báo chỉ có “CPU high” chưa cho biết đó là host nào, service nào hay người dùng có bị ảnh hưởng không. Ngược lại, chèn quá nhiều log và dữ liệu nhạy cảm vào thông báo có thể làm khó đọc và mở rộng phạm vi truy cập không cần thiết.

### 9.3. Phản ứng tạo thành vòng lặp

Người vận hành dùng dữ liệu để điều tra, giảm ảnh hưởng, kiểm chứng phục hồi và cải thiện hệ thống. Sau sự cố, những khoảng mù cần được chuyển thành thay đổi cụ thể: thêm thuộc tính còn thiếu, sửa parser, điều chỉnh monitor hoặc ghi nhận deployment đầy đủ hơn.

Điều này làm observability trở thành một vòng lặp học hỏi. Chất lượng pipeline được đánh giá bằng khả năng hỗ trợ quyết định, không chỉ bằng số lượng dữ liệu đã nhận.

## 10. Ví dụ lần theo một điểm dữ liệu từ đầu đến cuối

Giả sử nhóm muốn kiểm tra khả năng phát hiện checkout lỗi trong môi trường thử nghiệm.

### 10.1. Xác định một dấu vết thử có thể nhận diện

Tạo một thao tác được kiểm soát với định danh thử trong log hoặc trace theo chính sách dữ liệu. Với metric, sử dụng tên và các tag có tập giá trị ổn định, tránh tạo tag mới cho từng lần thử.

Kịch bản đặt kỳ vọng rõ ràng:

| Bước | Kỳ vọng |
| --- | --- |
| Nguồn | Một thao tác thử phát sinh đúng một kết quả thất bại theo định nghĩa |
| Instrumentation | Metric, log và trace liên quan được tạo nếu đã cấu hình |
| Thu thập | Bộ thu thập nhận đúng nguồn và không báo lỗi liên quan |
| Vận chuyển | Không có dấu hiệu gửi bị từ chối hoặc backlog tăng bất thường |
| Xử lý | Timestamp, service và môi trường được nhận diện đúng |
| Truy vấn | Tìm được dữ liệu trong khoảng thời gian và bộ lọc dự kiến |
| Monitor | Điều kiện thử đưa monitor sang trạng thái dự kiến |
| Thông báo | Nơi nhận dành cho thử nghiệm nhận được nội dung đúng |
| Phục hồi | Khi thao tác trở lại bình thường, trạng thái thay đổi đúng thiết kế |

Thực hiện trong phạm vi thử nghiệm được phép, dùng nơi nhận phù hợp để tránh tạo báo động vận hành ngoài ý muốn.

### 10.2. Ghi lại các mốc thời gian

Ví dụ một quan sát có thể có dạng:

```text
10:00:00  Thao tác thử xảy ra tại ứng dụng
10:00:01  Ứng dụng ghi log và hoàn tất span
10:00:12  Dữ liệu bắt đầu xuất hiện trong truy vấn phù hợp
10:01:00  Monitor đánh giá cửa sổ có chứa thao tác thử
10:01:05  Nơi nhận thử nghiệm nhận được thông báo
```

Các mốc là minh họa, không phải kỳ vọng thời gian cố định của sản phẩm. Với dữ liệu tổng hợp, có thể không quan sát được từng thời điểm trung gian của một request. Khi đó ghi rõ mốc nào đo trực tiếp được, mốc nào chỉ suy ra từ cửa sổ dữ liệu.

### 10.3. Khi kết quả không xuất hiện, dừng ở ranh giới cuối cùng đã có bằng chứng

Nếu log đã có trong Datadog nhưng metric chưa có, không cần kết luận toàn bộ đường mạng hỏng. Hai loại dữ liệu có thể đi qua cấu hình và đầu nhận khác nhau.

Nếu metric có thể truy vấn nhưng monitor chưa đổi trạng thái, kiểm tra truy vấn và lịch đánh giá trước. Nếu monitor đã đổi trạng thái nhưng không có thông báo, chuyển sang kiểm tra định tuyến, im lặng và hệ thống nhận.

Cách làm này thu hẹp vùng lỗi theo bằng chứng. Mỗi bước cần một câu trả lời cụ thể về dữ liệu đang kiểm tra, thay vì chỉ nhìn trạng thái “running” của một thành phần.

## 11. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Chặng cần ưu tiên kiểm tra | Bằng chứng nên tìm |
| --- | --- | --- |
| Không có dữ liệu nào từ một host | Nguồn, Agent, kết nối và xác thực | Tình trạng Agent, lỗi check, lỗi gửi, đúng site và tổ chức |
| Có metrics nhưng không có logs | Cấu hình và quyền đọc logs, tuyến gửi logs | Nguồn log đã bật, đường dẫn đúng, file có dữ liệu, bộ lọc không loại hết |
| Có log thô nhưng không lọc được theo trường mong muốn | Parse và chuẩn hóa | Trường đã được phân tích, kiểu dữ liệu và tên thuộc tính đúng |
| Dữ liệu nằm ngoài khoảng thời gian dự kiến | Timestamp và độ trễ | Đồng hồ nguồn, múi giờ, parser timestamp, thời gian tiếp nhận |
| Mất liên kết log với trace | Ngữ cảnh và xử lý trường tương quan | ID được chèn đúng, ngữ cảnh truyền qua tiến trình, service/env nhất quán |
| Số liệu tăng đột ngột sau sửa pipeline | Quy tắc xử lý, bản sao, phạm vi nhóm | Bản ghi trùng, bộ lọc thay đổi, tag mới, định nghĩa đếm có thay đổi không |
| Dữ liệu xuất hiện chậm dần | Thu thập, hàng đợi và vận chuyển | Backlog, tốc độ đầu vào/đầu ra, retry và tài nguyên bộ thu thập |
| Dashboard bình thường nhưng monitor báo lỗi | Truy vấn và đánh giá | Phạm vi tag, cửa sổ, phép tổng hợp, ngưỡng và xử lý dữ liệu thiếu |
| Monitor đúng trạng thái nhưng không có thông báo | Định tuyến | Người nhận, tích hợp, im lặng, bảo trì và kết quả gửi |
| Chi phí tăng dù số host ổn định | Khối lượng và cardinality | Metric mới, tổ hợp tag, log lặp, thay đổi sampling hoặc lưu giữ |

Bảng chỉ gợi ý điểm bắt đầu. Cần xác nhận tuyến dữ liệu thực tế trước khi suy ra thành phần nào chịu trách nhiệm.

## 12. Theo dõi chính pipeline quan sát

Đường quan sát cũng là một hệ thống cần được vận hành. Tùy thành phần và khả năng hỗ trợ, các thông tin hữu ích gồm:

- Thành phần thu thập có hoạt động và chạy đúng cấu hình không.
- Số lỗi đọc nguồn, lỗi parse và dữ liệu bị loại.
- Độ đầy hàng đợi, số lần retry và dữ liệu bị bỏ.
- Lỗi xác thực hoặc phản hồi từ đầu nhận.
- Độ trễ từ thời điểm phát sinh đến khi có thể sử dụng.
- Những nguồn đã im lặng ngoài dự kiến.
- Khối lượng dữ liệu và số chuỗi metric theo service hoặc nhóm chịu trách nhiệm.

Cần tránh chỉ dùng một nguồn quan sát duy nhất để xác nhận chính nguồn đó luôn khỏe. Nếu toàn bộ đường gửi bị mất, dữ liệu sức khỏe đi qua cùng đường cũng có thể biến mất. Sự kết hợp giữa kiểm tra tại chỗ, trạng thái nguồn và khả năng nhìn thấy dữ liệu từ phía nhận giúp tăng độ tin cậy.

Một tín hiệu thử định kỳ hoặc một phép kiểm tra đầu cuối có kiểm soát có thể chứng minh rằng dữ liệu vẫn đi qua các chặng quan trọng. Thiết kế phép kiểm tra sao cho không tạo cardinality tăng mãi, không làm nhiễu chỉ số nghiệp vụ và có tiêu chí thành công rõ ràng.

## 13. Bài thực hành: lập bản đồ đường đi của một service

Chọn một service mà người học có quyền quan sát. Dùng một bảng làm bản đồ dữ liệu:

| Cột | Nội dung cần ghi |
| --- | --- |
| Tín hiệu | Một metric, một nguồn log hoặc một đường tracing cụ thể |
| Nguồn tạo | Tiến trình, thư viện, hệ điều hành hoặc dịch vụ cloud |
| Thành phần thu thập | Agent, SDK, collector, forwarder hoặc tích hợp |
| Phép xử lý | Parse, bổ sung tag, lọc, sampling, che dữ liệu hoặc tổng hợp |
| Đường vận chuyển | Các bước trung gian và điểm đến theo site |
| Chính sách dữ liệu | Những lựa chọn ảnh hưởng đến khả năng tìm kiếm và lưu giữ |
| Truy vấn kiểm chứng | Bộ lọc, thời gian và kết quả dự kiến |
| Monitor liên quan | Cửa sổ, điều kiện, nhóm và hành vi dữ liệu thiếu |
| Nơi nhận | Đích thông báo và cách kiểm chứng nhận thành công |
| Điểm chưa biết | Chặng chưa có bằng chứng hoặc chưa xác nhận cấu hình |

Sau đó thực hiện các nhiệm vụ:

1. Chọn một thao tác thử an toàn và mô tả dữ liệu dự kiến tại nguồn.
2. Xác định nơi nào gắn `service`, `env` và `version`, nếu các trường này phù hợp.
3. Tìm bằng chứng dữ liệu đã đi qua từng ranh giới có thể quan sát.
4. So sánh thời điểm sự kiện với thời điểm dữ liệu xuất hiện trong truy vấn.
5. Giải thích một trường hợp dữ liệu có thể mất, đến muộn hoặc xuất hiện trùng.
6. Đối chiếu truy vấn dashboard và monitor liên quan, chỉ ra khác biệt có ý nghĩa.
7. Kiểm tra cách monitor xử lý dữ liệu thiếu và cách thông báo được định tuyến.
8. Đề xuất một cải tiến cụ thể về độ tin cậy, chất lượng ngữ cảnh hoặc chi phí thu thập.

Người học hoàn thành bài khi có thể giải thích một kết quả truy vấn hoặc cảnh báo dựa trên đường đi thực tế của dữ liệu. Khi dữ liệu thiếu, họ biết ranh giới nào đã được chứng minh và ranh giới nào cần kiểm tra tiếp; khi dữ liệu xuất hiện, họ biết điều kiện nào khiến nó đủ tin cậy để hỗ trợ quyết định vận hành.