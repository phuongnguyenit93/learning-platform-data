# Chọn Agent, cloud forwarder, HTTP API hoặc collector trung gian

Ứng dụng có thể ghi logs vào file, stdout container, dịch vụ logs của cloud hoặc tự gửi qua mạng. Datadog cần một đường thu phù hợp với nơi bản ghi thực sự xuất hiện. Lựa chọn đường thu ảnh hưởng metadata, độ trễ, khả năng phục hồi, quyền và lượng dữ liệu phải vận hành.

Không có một tuyến phù hợp cho mọi nguồn. Agent thường thuận tiện gần host hoặc container; cloud forwarder kết nối với nguồn logs của nền tảng; HTTP API cho phép hệ thống chủ động gửi; collector trung gian giúp tập trung và xử lý nhiều nguồn. Các lựa chọn có thể kết hợp, nhưng cần tránh vô tình thu cùng một bản ghi nhiều lần.

Mục tiêu của bài là chọn tuyến dựa trên hợp đồng nguồn và yêu cầu vận hành, rồi chứng minh bản ghi mới đi đến đúng organization, thời gian và service.

## 1. Bắt đầu từ nơi log được tạo và lưu

Trước khi chọn công cụ, mô tả nguồn:

| Câu hỏi | Ví dụ cần xác định |
| --- | --- |
| Log xuất hiện ở đâu? | File trên host, stdout container, cloud log stream, bộ đệm trong ứng dụng |
| Ai quản lý nơi đó? | Nhóm ứng dụng, nhóm nền tảng hoặc nhà cung cấp cloud |
| Nguồn tồn tại bao lâu? | Máy dài hạn, container bị thay thế, job rất ngắn |
| Có thể đọc lại không? | Có file/stream lưu giữ hay chỉ có bộ nhớ tạm |
| Dữ liệu có cấu trúc gì? | JSON một dòng, văn bản, stack trace nhiều dòng |
| Cần metadata nào? | Service, môi trường, host, container, cluster, region |
| Yêu cầu thời gian là gì? | Gần thời gian thực hay chấp nhận đến theo đợt |
| Ai xử lý khi mất dữ liệu? | Chủ nguồn, chủ collector và người vận hành đường gửi |

Ứng dụng đã gọi hàm logging chưa chứng minh collector đã đọc được. File có dữ liệu chưa chứng minh nguồn có quyền truy cập hoặc còn tồn tại đủ lâu.

## 2. Bốn tuyến thu điển hình

```mermaid
flowchart LR
    F[File hoặc stdout workload] --> A[Datadog Agent]
    C[Dịch vụ logs cloud] --> W[Cloud forwarder hoặc cơ chế chuyển tiếp]
    P[Ứng dụng/hệ thống chủ động gửi] --> H[HTTP API tiếp nhận]
    S[Nhiều nguồn cần xử lý tập trung] --> K[Collector trung gian]
    A --> D[Datadog]
    W --> D
    H --> D
    K --> D
```

Sơ đồ chỉ mô tả vai trò. Agent, forwarder hoặc collector cũng có thể dùng HTTP để gửi ra ngoài. “HTTP API” trong lựa chọn này nhấn mạnh bên gửi trực tiếp chịu trách nhiệm tạo và chuyển payload, không phải một loại dữ liệu khác.

## 3. Thu qua Datadog Agent

### 3.1. Vai trò

Agent có thể thu các nguồn logs được hỗ trợ trong môi trường triển khai, như file hoặc nguồn container, rồi gửi tới Datadog. Nó cũng có thể dùng metadata của nền tảng để bổ sung ngữ cảnh theo cấu hình và khả năng nhận diện nguồn.

```text
Ứng dụng → file/stdout → Agent → Datadog
```

Đây là lựa chọn cần xem xét khi nguồn nằm gần một Agent đã được quản lý hoặc khi cần quan sát host/container cùng với logs.

### 3.2. Điều kiện cần xác nhận

- Khả năng logs của Agent đã được bật theo cách triển khai.
- Có cấu hình chọn đúng nguồn hoặc cơ chế phát hiện được hỗ trợ.
- Tài khoản Agent đọc được file, thư mục hoặc nguồn container cần thiết.
- Đường gửi logs đến đúng site/organization hoạt động.
- Service, source và các tag được cấp đúng.
- Cách xử lý log rotation, dòng nhiều phần và vòng đời nguồn phù hợp.

Bật logs ở cấp Agent không tự có nghĩa mọi file ứng dụng được đọc.

### 3.3. Ví dụ nguồn file

Một phần cấu hình chung có thể bật logs:

```yaml
logs_enabled: true
```

Một nguồn file minh họa trong cấu hình nguồn phù hợp:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
```

Đường dẫn và source phải phù hợp nguồn thực. `source` hỗ trợ nhận diện loại dữ liệu cùng cách xử lý được cấu hình; không bảo đảm mọi định dạng tùy chỉnh tự được parse đúng.

Đoạn cấu hình cần được đặt tại nguồn quản lý Agent thực tế, không chỉ lưu một file ở vị trí bất kỳ.

### 3.4. Điểm cần cân nhắc

Agent là một thành phần phải vận hành: phiên bản, cấu hình, quyền, tài nguyên và tình trạng gửi. Với file, cần hiểu trạng thái đọc, cách xoay vòng và hành vi khi file biến mất.

Container hoặc job ngắn có thể kết thúc trước khi dữ liệu được đọc/gửi. Không giả định mọi bộ đệm đều lưu bền vững toàn bộ logs khi tiến trình hoặc máy bị dừng bất ngờ.

## 4. Thu qua cloud forwarder

### 4.1. Vai trò

Một nguồn cloud có thể đưa logs vào dịch vụ logs hoặc lưu trữ của nhà cung cấp. Forwarder, subscription hoặc cơ chế chuyển tiếp được hỗ trợ nhận dữ liệu từ đó và đưa đến Datadog.

```text
Nguồn cloud
  → dịch vụ logs/luồng/lưu trữ của cloud
  → cơ chế chuyển tiếp
  → Datadog
```

Đường này phù hợp khi logs đã tồn tại trong nền tảng cloud hoặc không có quyền cài Agent tại nguồn managed.

### 4.2. Không chỉ có một mô hình forwarder

Từng nhà cung cấp và từng nguồn có phương thức khác nhau: gọi hàm chuyển tiếp, luồng sự kiện, subscription, đọc đối tượng lưu trữ hoặc thành phần khác. Cần xác định đường cụ thể và điều kiện hỗ trợ.

Kết nối cloud account để lấy metrics/metadata không tự bảo đảm logs của mọi dịch vụ đã được chuyển tiếp. Logs thường có nguồn, quyền và cấu hình riêng.

### 4.3. Những điểm phải ghi rõ

| Thành phần | Nội dung |
| --- | --- |
| Nguồn | Dịch vụ hoặc log stream nào phát dữ liệu |
| Phạm vi | Account/project/subscription, region và tài nguyên |
| Kích hoạt chuyển tiếp | Subscription, trigger hoặc cơ chế tương ứng |
| Quyền | Đọc nguồn, gọi thành phần chuyển tiếp và lấy bí mật cần dùng |
| Điểm đến | Organization/site và endpoint phù hợp |
| Xử lý lỗi | Retry, hàng đợi, dữ liệu không chuyển được nếu có hỗ trợ |
| Ngữ cảnh | Service/env và định danh tài nguyên được giữ ra sao |

Một forwarder đang chạy chưa chứng minh có trigger đúng nguồn. Một quyền đọc metadata chưa chắc đủ để đọc nội dung logs.

### 4.4. Độ trễ và khả năng đọc lại

Độ trễ có thể đến từ nguồn cloud công bố theo đợt, hàng đợi, lịch kích hoạt, tốc độ forwarder và tuyến ra ngoài. Cần quan sát thực tế thay vì đặt kỳ vọng như một file đang được đọc cục bộ.

Khả năng đọc lại phụ thuộc nguồn lưu giữ, checkpoint và công cụ. Không mặc định có thể replay mọi lịch sử sau khi bật forwarder; cần xác nhận phạm vi dữ liệu cũ và giới hạn tiếp nhận liên quan.

## 5. Gửi trực tiếp qua HTTP API

### 5.1. Vai trò

Ứng dụng hoặc một hệ thống đã có logs tạo payload rồi gọi API tiếp nhận được Datadog hỗ trợ.

```text
Ứng dụng/collector có bản ghi → HTTP API → Datadog
```

Nó có thể hữu ích khi môi trường không dùng Agent hoặc nguồn có khả năng gửi trực tiếp. Đổi lại, bên gửi phải chịu trách nhiệm cho nhiều cơ chế vận hành.

### 5.2. Trách nhiệm của bên gửi

- Endpoint đúng site và schema payload phù hợp.
- Xác thực cùng bảo vệ thông tin bí mật.
- Timestamp, service/source và tag.
- Chia batch theo giới hạn được API hỗ trợ.
- Timeout, retry, backoff và xử lý rate limit.
- Buffer cùng hành vi khi đầy hoặc khi tiến trình dừng.
- Khả năng nhìn thấy dữ liệu bị từ chối hoặc bị bỏ.
- Tác động của bản ghi lặp khi kết quả gửi không rõ.

Một API response thành công chỉ xác nhận một chặng theo cơ chế endpoint. Sau đó vẫn cần truy vấn dữ liệu mới và kiểm tra ngữ cảnh/parse.

### 5.3. Tách telemetry khỏi luồng nghiệp vụ phù hợp

Nếu một request người dùng phải chờ đường gửi log từ xa cho từng bản ghi, logging có thể trở thành nguồn độ trễ hoặc lỗi. Thư viện/bộ đệm bất đồng bộ có thể giảm tác động nhưng cũng có nguy cơ mất dữ liệu khi kết thúc.

Cần chọn sự cân bằng theo yêu cầu, dùng giới hạn rõ và đo overhead. Không retry vô hạn trong luồng phục vụ chính.

### 5.4. Giữ thông tin xác thực ở đúng nơi

Một tiến trình backend hoặc collector được kiểm soát có cơ chế quản lý bí mật khác với một client không đáng tin cậy. Không đưa khóa ingest có quyền vào mã được phân phối công khai chỉ để mọi nguồn có thể gọi endpoint tùy ý.

Chọn phương thức thu phù hợp với môi trường nguồn và khả năng sản phẩm, không dùng cùng một khóa cho mọi đối tượng theo suy đoán.

## 6. Thu qua collector trung gian

### 6.1. Vai trò

Collector trung gian đứng giữa nhiều nguồn và nền tảng nhận. Nó có thể nhận những giao thức được hỗ trợ, parse, chuẩn hóa, lọc, che dữ liệu, buffer và định tuyến theo cấu hình.

```text
Nguồn A ─┐
Nguồn B ─┼→ collector trung gian → Datadog
Nguồn C ─┘
```

Một collector không tự có đủ mọi khả năng trong danh sách. Cần chọn sản phẩm, phiên bản, receiver, processor và output tương thích với tuyến dự kiến.

### 6.2. Khi lớp trung gian có ích

- Có nhiều nguồn hoặc giao thức cần chuẩn hóa.
- Cần xử lý dữ liệu trước khi rời một phạm vi hạ tầng.
- Cần kiểm soát tuyến, buffer hoặc chuyển tiếp tập trung.
- Nhiều nhóm dùng một hợp đồng metadata chung.
- Muốn tách ứng dụng khỏi chi tiết của endpoint đầu ra.

### 6.3. Chi phí vận hành bổ sung

Collector là một hệ thống cần công suất, khả năng chịu lỗi, nâng cấp và giám sát. Nếu nhiều nguồn phụ thuộc cùng một điểm trung gian, điểm đó có thể trở thành nơi nghẽn hoặc mất dữ liệu diện rộng.

Cần thiết kế:

- Số lượng instance và phân phối tải theo khả năng hỗ trợ.
- Giới hạn hàng đợi, bộ nhớ hoặc đĩa.
- Hành vi khi output chậm và khi nguồn không thể bị chặn.
- Thứ tự xử lý cùng cách giữ timestamp/metadata.
- Kênh chẩn đoán khi collector không gửi được.

Thêm một lớp không tự làm đường thu đáng tin cậy hơn. Nó có giá trị khi giải quyết nhu cầu cụ thể và được vận hành đúng.

## 7. Bảng lựa chọn theo tình huống

| Nguồn/tình huống | Tuyến cần xem xét | Điều kiện quyết định |
| --- | --- | --- |
| File log trên host đã có Agent | Agent | Quyền đọc, rotation và cấu hình nguồn |
| Stdout container | Agent hoặc cơ chế thu container được hỗ trợ | Nhận diện container, metadata và vòng đời workload |
| Logs của dịch vụ cloud managed | Cloud forwarding theo nguồn | Subscription/trigger, quyền, nhịp dữ liệu |
| Hệ thống chỉ xuất logs qua API/gửi HTTP | HTTP API hoặc collector phù hợp | Trách nhiệm buffer/retry và quản lý bí mật |
| Nhiều nguồn cần xử lý trước intake | Collector trung gian | Nhu cầu xử lý, công suất và chủ sở hữu |
| Job rất ngắn | Tuyến phù hợp nền tảng và vòng đời job | Flush, nguồn lưu giữ và khả năng mất khi kết thúc |
| Nguồn cũ dùng giao thức mạng riêng | Collector/receiver hỗ trợ | Giao thức, bảo mật, độ tin cậy và cách map trường |

Một hệ thống có thể dùng nhiều tuyến cho các nguồn khác nhau. Nên có một tuyến chính được xác định cho mỗi nguồn hoặc tập bản ghi, trừ khi cố ý chạy chồng trong một phép thử có kiểm soát.

## 8. Hợp đồng log dùng chung cho mọi tuyến

Bất kể thu bằng gì, bản ghi cần giữ đủ ngữ cảnh để tìm và điều tra.

Ví dụ dữ liệu tổng hợp tại nguồn:

```json
{
  "timestamp": "2026-11-29T03:30:00.100Z",
  "level": "INFO",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "event_name": "log_route_test",
  "sequence": 1,
  "message": "Synthetic log collection test"
}
```

Đây là một log ứng dụng minh họa, không khẳng định nguyên JSON đó là schema request của mọi API hoặc collector.

### 8.1. Thời gian

Phân biệt thời điểm sự kiện, thời điểm collector nhận và thời điểm Datadog có thể truy vấn. Pipeline cần hiểu timestamp nguồn theo định dạng/múi giờ đã chọn.

Khi buffer xả dữ liệu cũ, đừng tự thay mọi timestamp bằng giờ chuyển tiếp nếu điều đó làm sai mối liên hệ với sự cố. Khả năng dữ liệu đến muộn được tiếp nhận và tìm kiếm cần được xác nhận theo tuyến.

### 8.2. Service, môi trường và source

Service/env giúp tìm workload. Source thường giúp nhận diện loại dữ liệu và pipeline tương ứng theo thiết kế. Host, container hoặc cloud resource có thể bổ sung ngữ cảnh đúng nguồn.

Không gán host của collector làm host ứng dụng nếu nó làm sai danh tính. Một collector nhận logs từ nhiều máy cần giữ nguồn gốc theo cơ chế được hỗ trợ.

### 8.3. Cấu trúc, encoding và nhiều dòng

JSON một dòng với schema ổn định thường dễ thử hơn chuỗi văn bản tự do. Với stack trace nhiều dòng, cần quy tắc gom phù hợp để không biến một lỗi thành nhiều bản ghi ngoài ý định.

Kiểm tra encoding và ranh giới bản ghi. Một tuyến split, truncate hoặc nối dòng sai có thể giữ dữ liệu nhưng làm mất khả năng parse.

### 8.4. Dữ liệu nhạy cảm

Chỉ phát các trường cần cho quan sát. Không log toàn bộ headers, body, token hoặc môi trường tiến trình như một cách chẩn đoán mặc định.

Nếu có bước che/lọc, xác định nó chạy trước hay sau khi dữ liệu đi qua từng ranh giới. Một bản sao đã được tạo trước bước che có thể vẫn giữ nội dung gốc nếu cấu hình không đúng.

## 9. Buffer, retry và mức bảo đảm truyền tải

### 9.1. Hỏi ACK bảo đảm điều gì

Một phản hồi có thể chỉ xác nhận collector nhận vào bộ nhớ, nhận vào hàng đợi hoặc endpoint chấp nhận xử lý. Nó chưa chắc chứng minh dữ liệu đã được lưu và có thể truy vấn ở cuối tuyến.

Cần biết ranh giới mà mỗi thành phần xác nhận. Không mặc định mọi đường thu logs có xử lý đúng một lần.

### 9.2. Retry có thể tạo bản sao

Nếu nơi nhận đã xử lý nhưng phản hồi bị mất, nơi gửi có thể gửi lại. Bản ghi lặp có thể đến từ giao thức hoặc từ việc hai collector cùng đọc một nguồn.

Một request ID giúp tìm log liên quan nhưng không tự làm nền tảng khử trùng mọi bản ghi. Nếu cần khả năng dedup, phải thiết kế và xác nhận cơ chế được hỗ trợ theo mục đích.

### 9.3. Bộ đệm có giới hạn

| Câu hỏi | Lý do |
| --- | --- |
| Giữ ở RAM hay đĩa? | Khả năng tồn tại sau restart khác nhau |
| Tối đa bao nhiêu? | Không thể giữ dữ liệu vô hạn khi output lỗi |
| Khi đầy thì chặn hay bỏ? | Ảnh hưởng tới nguồn và khả năng mất logs |
| Retry trong bao lâu? | Liên quan độ trễ và lượng dữ liệu cũ |
| Có nơi chứa dữ liệu lỗi không? | Hỗ trợ điều tra/phục hồi nếu sản phẩm có khả năng đó |
| Có metric/log về dữ liệu bị bỏ không? | Tránh mất âm thầm |

Với nguồn dùng UDP hoặc cơ chế không có ACK tương ứng, mức bảo đảm khác với giao thức có xác nhận. Cần hiểu phương tiện truyền của từng chặng, không chỉ chặng cuối đi HTTPS.

### 9.4. Thứ tự không luôn được giữ toàn cục

Nhiều nguồn, batch, retry và xử lý song song có thể làm dữ liệu đến không theo một thứ tự duy nhất. Dùng timestamp và ngữ cảnh để dựng lại tình huống, đồng thời hiểu giới hạn đồng hồ.

Không suy một thao tác chắc chắn xảy ra trước chỉ vì log của nó xuất hiện sớm hơn trong thời gian tiếp nhận.

## 10. Kiểm chứng đầu cuối cho tuyến đã chọn

### Bước 1: tạo dấu vết tổng hợp

Dùng một sự kiện có tên ổn định như `log_route_test` và một sequence trong nội dung. Dữ liệu này không cần thông tin thật của người dùng.

### Bước 2: xác nhận tại nguồn

File/stdout/cloud stream hoặc hệ thống gửi có bản ghi mới. Ghi thời gian, số bản ghi kỳ vọng và nguồn cụ thể.

### Bước 3: kiểm tra chặng thu

- Agent: nguồn được phát hiện, có quyền đọc và không lỗi liên quan.
- Cloud forwarding: trigger/subscription đúng, thành phần chuyển tiếp có xử lý dữ liệu.
- HTTP sender: payload và kết quả request được xử lý đúng.
- Collector: receiver nhận, processor không loại ngoài ý định và output hoạt động.

### Bước 4: tìm tại Datadog

Mở đúng organization/site, cùng khoảng thời gian và service/env. Nếu bản ghi đã được parse phù hợp, tìm theo sự kiện hoặc thuộc tính thử.

Xác nhận timestamp, mức độ, service, source và metadata. Một bản ghi đã đến nhưng bị gắn sai service vẫn là lỗi chất lượng đường thu.

### Bước 5: đối chiếu chính sách dữ liệu

Nếu dữ liệu bị loại khỏi tập tìm kiếm bởi một chính sách sau intake, không kết luận ngay đường vận chuyển hỏng. Cần xác định điểm tiếp nhận, xử lý và khả năng tìm kiếm của tuyến.

Trong một phép thử cần tìm bản ghi, chọn chính sách thử phù hợp để có thể kiểm chứng mà không mở rộng lưu giữ toàn bộ nguồn ngoài nhu cầu.

### Bước 6: thử phục hồi trong lab

Tạo một lỗi có kiểm soát khi được phép, chẳng hạn ngừng nguồn thử hoặc làm output tạm không sẵn có bằng cách an toàn của môi trường. Quan sát buffer/retry cùng trạng thái và xác nhận dữ liệu mới sau khi phục hồi.

Ghi mức nào đã được chứng minh. Một số khả năng mất đột ngột hoặc khôi phục dữ liệu cũ cần thiết kế thử riêng, không suy ra từ một lần gửi bình thường.

## 11. Chuyển tuyến mà tránh thu trùng hoặc bỏ sót

Chuyển từ Agent sang collector hoặc thay cloud forwarder cần một kế hoạch theo nguồn.

1. Lập danh mục nguồn, tuyến cũ, tuyến mới và chủ sở hữu.
2. Xác nhận mapping service/env/source/timestamp ở tuyến mới.
3. Kiểm tra trạng thái đọc/checkpoint cùng khả năng đọc lại.
4. Chọn một phạm vi thử nhỏ và mốc chuyển rõ.
5. Nếu có chạy chồng để so sánh, giới hạn nguồn và thời gian, biết tác động bản ghi trùng.
6. Xác nhận dữ liệu mới cùng metadata, lỗi và độ trễ.
7. Ngừng tuyến cũ theo kế hoạch, kiểm tra không còn forwarder hoặc cấu hình đọc lặp.
8. Ghi cách khôi phục và phạm vi lịch sử ở từng nơi.

Không chỉ tắt một tiến trình rồi giả định toàn bộ subscription hoặc cấu hình tự phát hiện đã biến mất. Cũng không xóa trạng thái đọc tùy ý để “bắt đầu lại” vì có thể làm đọc lại hoặc bỏ sót logs.

## 12. Theo dõi sức khỏe và chi phí đường thu

Các thông tin hữu ích gồm:

- Nguồn nào còn phát dữ liệu ngoài dự kiến.
- Số lỗi đọc/parse/gửi.
- Hàng đợi và tuổi dữ liệu đang chờ.
- Số retry, rate limit hoặc phản hồi từ đích.
- Dữ liệu bị bỏ/truncate theo thông tin được hỗ trợ.
- Khối lượng theo service, môi trường và tuyến.
- Mức CPU, RAM, đĩa hoặc công suất forwarder/collector.

Có thể có chi phí ở nguồn cloud, chuyển tiếp, mạng, collector và Datadog. Cách ghi nhận thực tế phụ thuộc dịch vụ cùng cấu hình sử dụng.

Lọc trước một chặng làm giảm dữ liệu từ chặng đó trở đi; thay chính sách lập chỉ mục ở cuối không tự giảm mọi lượng đã tạo và vận chuyển trước đó. Cần đặt mục tiêu cụ thể: giảm log lặp, giảm trường không cần, kiểm soát nguồn hoặc điều chỉnh lưu giữ/tìm kiếm theo nhu cầu.

Đường quan sát cũng có thể mất dữ liệu sức khỏe khi chính output lỗi. Giữ khả năng kiểm tra tại chỗ hoặc cơ chế vận hành khác phù hợp để không phụ thuộc duy nhất vào cùng một tuyến đang hỏng.

## 13. Những lỗi chọn tuyến thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn công cụ trước khi biết log nằm ở đâu | Cấu hình không đọc được nguồn | Mô tả vị trí, vòng đời và quyền nguồn |
| Có cloud integration nên kỳ vọng mọi logs đã đến | Thiếu tuyến chuyển tiếp riêng | Xác nhận nguồn/trigger/quyền logs |
| HTTP sender không có buffer hoặc retry rõ | Mất dữ liệu hoặc retry dồn | Thiết kế giới hạn và trạng thái gửi |
| Thêm collector nhưng không có chủ vận hành | Tạo điểm nghẽn mới | Có công suất, sức khỏe và trách nhiệm |
| Thu file và stdout cùng một nội dung | Dữ liệu lặp và khối lượng tăng | Chọn tuyến chính cho tập bản ghi |
| Gán collector host thành nguồn ứng dụng | Điều tra sai tài nguyên | Giữ metadata nguồn đúng nghĩa |
| Bỏ timestamp nguồn khi forward | Sai tương quan thời gian | Chuẩn hóa timestamp có hợp đồng |
| Đọc được log được coi là parse đúng | Fields/level/service vẫn có thể sai | Kiểm tra bản ghi ở Datadog |
| Giảm chi phí chỉ bằng chính sách cuối tuyến | Không giảm khối lượng trước đó như kỳ vọng | Nhìn toàn tuyến và điểm giảm cụ thể |

## 14. Bài thực hành chọn và chứng minh tuyến thu

Chọn một nguồn lab hoặc thiết kế cho ba nguồn khác nhau:

1. Mô tả vị trí, format và vòng đời logs.
2. Chọn Agent, cloud forwarding, HTTP API hoặc collector; nêu nhu cầu mà lựa chọn giải quyết.
3. Vẽ từng chặng cùng nơi chạy thành phần.
4. Ghi quyền nguồn, kết nối đích và cách cấp bí mật.
5. Định nghĩa service/env/source/timestamp cùng các trường cần giữ.
6. Mô tả buffer, retry, bản sao và khả năng đọc lại.
7. Tạo hoặc thiết kế một bản ghi tổng hợp có thể tìm.
8. Chứng minh bản ghi xuất hiện đúng ngữ cảnh trong Datadog hoặc ghi rõ ranh giới chưa xác nhận.
9. Nêu cách theo dõi sức khỏe/khối lượng và chủ sở hữu.
10. Viết kế hoạch dừng hoặc chuyển tuyến mà không vô tình thu trùng.

Kết quả đạt yêu cầu khi người học chỉ ra được log phát sinh ở đâu, đi qua thành phần nào và bằng chứng nào xác nhận nó đã đến đúng nơi. Khi lựa chọn tuyến gắn với nguồn, ngữ nghĩa và cơ chế phục hồi, Datadog có nền thu logs đủ rõ để tiếp tục parsing, tương quan và điều tra sự cố.