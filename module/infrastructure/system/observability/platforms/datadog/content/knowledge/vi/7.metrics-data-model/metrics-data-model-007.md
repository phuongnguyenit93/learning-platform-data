# Metrics hạ tầng, integration metrics và custom metrics

Một dashboard Datadog có thể hiển thị CPU của host, số kết nối Redis và số checkout thành công trong cùng một khoảng thời gian. Tất cả đều là metrics, nhưng chúng xuất phát từ các nguồn khác nhau, có chủ sở hữu khác nhau và trả lời những câu hỏi khác nhau.

Metrics hạ tầng giúp hiểu tài nguyên và nền chạy. Integration metrics thể hiện dữ liệu được một tích hợp thu thập hoặc chuyển đổi từ công nghệ nguồn. Custom metrics bổ sung những đại lượng do ứng dụng hoặc tổ chức định nghĩa cho nhu cầu riêng.

Ba nhóm này có thể giao nhau. “Hạ tầng” mô tả phạm vi đại lượng; “integration” mô tả đường hoặc gói thu thập; “custom” có thể mô tả dữ liệu tự định nghĩa và còn có nghĩa riêng trong quản lý sử dụng dịch vụ. Cần giữ rõ các góc nhìn để chọn đúng dữ liệu và tránh suy luận sai về chi phí.

## 1. So sánh vai trò của ba nhóm

| Nhóm | Câu hỏi điển hình | Nguồn thường gặp | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Metrics hạ tầng | Tài nguyên có đủ không, có dấu hiệu bão hòa hoặc lỗi nền không? | Hệ điều hành, host, container, nền tảng cloud | Không tự mô tả đầy đủ tác động lên người dùng |
| Integration metrics | Công nghệ hoặc phụ thuộc đang hoạt động thế nào? | Database, cache, queue, web server, API dịch vụ | Chỉ có dữ liệu mà nguồn, quyền và integration hỗ trợ |
| Custom metrics | Hoạt động ứng dụng/nghiệp vụ cần theo dõi có đạt kỳ vọng không? | Mã ứng dụng, custom check, API, DogStatsD hoặc cơ chế tạo metric phù hợp | Cần tự chịu trách nhiệm về định nghĩa, chất lượng và cardinality |

Không có nhóm nào đủ cho mọi cuộc điều tra. CPU bình thường không loại trừ checkout lỗi. Số checkout thành công giảm không tự chỉ ra database hay mạng là nguyên nhân.

```mermaid
flowchart TD
    U[Câu hỏi vận hành] --> I[Hạ tầng: tài nguyên và giới hạn]
    U --> D[Integration: trạng thái thành phần/phụ thuộc]
    U --> C[Custom: hành vi ứng dụng/nghiệp vụ]
    I --> R[Đối chiếu với logs, traces và thay đổi]
    D --> R
    C --> R
```

## 2. Metrics hạ tầng: hiểu tài nguyên và nền chạy

### 2.1. Những nhóm đại lượng thường gặp

| Nhóm | Ví dụ đại lượng | Hướng điều tra |
| --- | --- | --- |
| CPU | Mức sử dụng, thời gian hệ thống, giới hạn/throttling khi có dữ liệu | Công việc dùng CPU hay đang bị giới hạn? |
| Bộ nhớ | Bộ nhớ tiến trình/container/host, áp lực hoặc lỗi cấp phát | Phạm vi nào gần giới hạn và phần bộ nhớ nào tăng? |
| Đĩa/filesystem | Dung lượng, inode, độ trễ hoặc thông lượng I/O | Hết chỗ hay chờ I/O? |
| Mạng | Lưu lượng, lỗi, kết nối theo khả năng nguồn | Có thay đổi giao tiếp hoặc giới hạn tài nguyên mạng không? |
| Container/nền tảng | Tài nguyên được cấp, số workload, restart và trạng thái | Có thay đổi vòng đời hoặc công suất không? |

Một tên metric hạ tầng thường gặp là `system.cpu.user`. Khi dùng bất kỳ metric cụ thể nào, kiểm tra định nghĩa, đơn vị và phạm vi được cung cấp bởi nguồn thực tế.

### 2.2. Phạm vi đo quyết định cách đọc

CPU của host có thể gồm nhiều ứng dụng. Bộ nhớ container chịu giới hạn khác tổng RAM của host. RSS của tiến trình không đồng nhất với Java heap.

Vì vậy, một câu nói như “bộ nhớ đang 80%” cần bổ sung:

- 80% của phạm vi nào?
- Mẫu số là RAM host, giới hạn container hay heap tối đa?
- Giá trị đo ở thời điểm hay tổng hợp qua khoảng nào?
- Những tiến trình hoặc workload nào nằm trong phạm vi?

Không gán một metric host dùng chung cho một service duy nhất nếu quan hệ đó không có cơ sở. Có thể cần dữ liệu tiến trình/container hoặc metric ứng dụng để thu hẹp.

### 2.3. Mức sử dụng cao chưa đủ kết luận sự cố

Một CPU bận có thể đang xử lý hiệu quả lượng việc tăng. Một bộ nhớ dùng nhiều có thể bao gồm cache có ích. Ngược lại, ứng dụng có thể chậm trong khi CPU thấp vì đang chờ pool, khóa hoặc dịch vụ bên ngoài.

Metrics hạ tầng cần được đối chiếu với lưu lượng, lỗi, độ trễ và giới hạn. Điều đáng quan tâm là tài nguyên có gây hoặc phản ánh suy giảm khả năng phục vụ hay không.

### 2.4. Dữ liệu Agent và dữ liệu cloud có thể khác nhau

Cùng một VM có thể có số liệu từ Agent và từ nhà cung cấp cloud. Chúng có thể khác nhịp đo, độ trễ, cách chuẩn hóa và tập tài nguyên được bao gồm.

Tên gần giống không chứng minh hai metric phải khớp từng điểm. Cần đọc định nghĩa nguồn trước khi dùng chúng để đối chiếu hoặc thay thế nhau.

## 3. Integration metrics: hiểu thành phần và phụ thuộc

### 3.1. Integration làm gì?

Một integration có thể đọc API, chạy truy vấn quan sát, đọc endpoint thống kê hoặc dùng cơ chế khác để chuyển dữ liệu nguồn thành metrics cùng ngữ cảnh trong Datadog.

Ví dụ:

```text
Redis/database/web server/cloud service
  → giao diện dữ liệu được hỗ trợ
  → integration hoặc thành phần thu thập
  → metric có tên, loại, đơn vị và tag tương ứng
```

Một số integration chạy qua Agent; một số dùng API hoặc cơ chế cloud. “Integration metrics” không có nghĩa tất cả được thu từ cùng nơi hoặc theo cùng lịch.

### 3.2. Những câu hỏi integration metrics hỗ trợ

- Database đang có bao nhiêu kết nối hoặc công việc chờ?
- Cache có dấu hiệu thay đổi hit/miss hay bộ nhớ không?
- Queue có backlog, tốc độ xử lý hoặc consumer hoạt động thế nào?
- Load balancer có backend khỏe và phản hồi lỗi không?
- Dịch vụ managed có tiến gần một giới hạn được công bố không?

Ví dụ tên metric có thể gặp ở một tích hợp Redis là `redis.net.clients`. Cần xác nhận metric và định nghĩa thực sự được phiên bản/cấu hình integration đang dùng cung cấp.

### 3.3. Integration không tự kích hoạt mọi dữ liệu

Sự hiện diện của một integration trong giao diện hoặc một thư mục cấu hình chưa chứng minh đang có dữ liệu. Nguồn có thể cần bật endpoint, quyền đọc, thông tin xác thực hoặc cấu hình loại dữ liệu riêng.

Một integration hoạt động ở mức cơ bản cũng chưa chắc có mọi metric nâng cao. Một số đại lượng cần quyền, cấu hình hoặc tính năng bổ sung của nguồn và đường thu thập.

### 3.4. Đọc định nghĩa nguồn thay vì đoán từ tên

Một metric “connections” có thể là đang mở, đang hoạt động, tổng đã tạo hoặc giới hạn cho phép. Một metric “requests” có thể là count theo khoảng, rate hoặc counter tích lũy trước chuyển đổi.

Trước khi tạo dashboard, ghi rõ:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Định nghĩa | Điều gì được tính và điều gì bị loại? |
| Đơn vị | Số lượng, phần trăm, byte, giây hay một đơn vị khác? |
| Kiểu | Gauge, count/rate hoặc dữ liệu phân bố? |
| Phạm vi | Một instance, một cluster hay toàn dịch vụ? |
| Nhịp | Bao lâu có dữ liệu mới và có độ trễ nguồn không? |
| Tag | Có thể phân nhóm theo những chiều nào? |

Không dùng tên metric làm nguồn duy nhất để hiểu đại lượng.

## 4. Custom metrics: định nghĩa điều hệ thống riêng cần biết

### 4.1. Những đại lượng cần tự phát

Ví dụ trong một hệ thống checkout:

```text
shop.checkout.started
shop.checkout.completed
shop.checkout.failed
shop.queue.depth
shop.checkout.duration
```

Các tên là minh họa, chưa tự xác định kiểu hoặc đơn vị. Mỗi metric cần hợp đồng riêng.

Custom metrics có thể phản ánh kết quả nghiệp vụ hoặc chi tiết kỹ thuật mà integration chưa cung cấp. Chẳng hạn, “đã thanh toán và ghi đơn thành công” là một mốc mà hệ điều hành không biết.

### 4.2. Chọn điểm đo chính xác

Với `shop.checkout.completed`, cần thống nhất thành công là gì:

- Đã gọi xong dịch vụ thanh toán?
- Đã ghi đơn hàng bền vững?
- Đã gửi response thành công?
- Đã hoàn tất một bước bất đồng bộ sau đó?

Nếu mỗi nhóm chọn một nghĩa, tổng metric sẽ không còn là một chỉ tiêu thống nhất. Retry cũng cần được xem xét: một thao tác người dùng có thể có nhiều lần thử bên trong.

Có thể cần tách “số lần thử thanh toán” và “số checkout hoàn tất” thành hai đại lượng. Không dùng một metric cho cả hai chỉ vì chúng cùng liên quan checkout.

### 4.3. Hợp đồng custom metric

Ví dụ tài liệu thiết kế:

```yaml
metric_contract:
  name: shop.checkout.completed
  meaning: checkout_completed_after_required_persistence
  type: event_count
  unit: checkout
  owner: checkout-team
  source: application
  context:
    - service
    - env
    - region_when_known
  retry_rule: count_the_defined_business_completion
```

Đây không phải payload Datadog hay một bảo đảm xử lý đúng một lần. Nó mô tả ý định để người triển khai chọn cơ chế và kiểm chứng hành vi phù hợp.

### 4.4. Những đường phát custom metrics

| Đường | Đặc điểm cần hiểu |
| --- | --- |
| DogStatsD tới Agent | Đầu nhận cục bộ/nội bộ, kiểu metric, gom dữ liệu và khả năng mất gói theo phương thức truyền |
| API tiếp nhận phù hợp | Xác thực, schema, timestamp, batch và retry |
| Custom Agent check | Lịch đọc nguồn, xử lý lỗi, kiểu dữ liệu và chủ sở hữu mã |
| Metric tạo từ dữ liệu khác khi được hỗ trợ | Điều kiện chọn, tổng hợp, tính đầy đủ và chính sách dữ liệu nguồn |

Một đường thu khác không tự làm hợp đồng metric đúng. Logic đếm, đơn vị và ngữ cảnh vẫn cần nhất quán.

### 4.5. Metrics quan sát không tự là sổ cái giao dịch

Telemetry có thể đi qua buffer, retry, lấy mẫu hoặc đường truyền có giới hạn. Dữ liệu tổng hợp không giữ đầy đủ từng giao dịch.

Với nhu cầu đối chiếu từng checkout hoặc số liệu cần độ chính xác giao dịch, phải có nguồn dữ liệu và thiết kế đáp ứng yêu cầu đó. Custom metric có thể giúp phát hiện bất thường nhanh, nhưng không mặc định thay nguồn dữ liệu giao dịch.

## 5. Các nhóm giao nhau như thế nào?

### 5.1. Metric hạ tầng có thể được integration thu

CPU hoặc filesystem được thu bằng một thành phần tích hợp vẫn là dữ liệu hạ tầng về mặt câu hỏi vận hành. Vì vậy, phân loại theo phạm vi và theo đường thu không loại trừ nhau.

### 5.2. Integration có thể thu dữ liệu tự định nghĩa

Một integration tổng quát như OpenMetrics có thể thu metrics do ứng dụng tự đặt. Custom check cũng có thể đọc nguồn riêng và phát metric.

Có từ integration trong đường đi không tự biến mọi metric thành một nhóm sử dụng hoặc tính phí cố định. Phải xem metric nào được thu và cấu hình nào đang áp dụng.

### 5.3. Custom metric không phải một kiểu số liệu riêng

Custom metric có thể là gauge, count/rate hoặc phân bố. Hạ tầng và integration metrics cũng có các loại tương ứng.

| Góc phân loại | Ví dụ |
| --- | --- |
| Phạm vi | Hạ tầng, ứng dụng, nghiệp vụ |
| Nguồn/đường thu | Agent, integration cloud, API, DogStatsD, custom check |
| Kiểu dữ liệu | Gauge, count/rate, histogram/distribution theo cơ chế hỗ trợ |
| Quản lý sử dụng | Cách sản phẩm và tài khoản ghi nhận metric thực tế |

Tách các góc này giúp nói chính xác hơn. Ví dụ, một queue depth do custom check đọc là gauge về trạng thái kỹ thuật, được thu qua Agent và có cách ghi nhận sử dụng cần kiểm tra theo tài khoản.

## 6. Không suy chi phí chỉ từ tên nhóm

Trong thiết kế kỹ thuật, custom metrics thường chỉ dữ liệu tổ chức tự định nghĩa. Trong quản lý dịch vụ, phạm vi custom metrics hoặc loại sử dụng còn phụ thuộc định nghĩa của sản phẩm, nguồn, cấu hình và tài khoản.

Các điểm cần nhớ:

- Không mặc định mọi metric do integration thu đều không tính vào custom metrics.
- Không mặc định một tên metric tương đương một đơn vị sử dụng duy nhất.
- Tổ hợp tag và nguồn có thể tạo nhiều chuỗi dưới cùng một tên.
- Metric được tạo từ logs, traces hoặc nguồn khác có thể có cách ghi nhận sử dụng riêng theo tính năng.
- Việc thu, lập chỉ mục hoặc cho phép truy vấn theo chiều tag có thể chịu các cấu hình khác nhau.

Khi cần quản lý chi phí, dùng thông tin sử dụng thực tế và cấu hình đang áp dụng. Các ví dụ kỹ thuật trong bài không thay cho định nghĩa thương mại của tài khoản.

### Cardinality có giá trị thiết kế riêng

Một custom metric chỉ có tên `shop.checkout.completed` nhưng gắn customer ID hoặc request ID mới liên tục có thể tạo nhiều ngữ cảnh. Một metric cùng tên với tag ổn định như service/env/region thường dễ quản lý hơn.

Định danh chi tiết có thể cần trong logs/traces. Không thêm vào metric chỉ vì dữ liệu nguồn đã có sẵn trường đó.

## 7. Xây một bộ metrics đầu tiên có mục đích

Thay vì thu mọi metric có thể lấy, chọn theo một chuỗi câu hỏi.

### 7.1. Lớp tác động ứng dụng

Cần biết lưu lượng, lỗi, độ trễ và kết quả quan trọng của service. Dữ liệu có thể đến từ instrumentation, integration hoặc custom metrics tùy hệ thống.

### 7.2. Lớp phụ thuộc

Chọn các đại lượng có thể giải thích hành vi: kết nối, queue, độ trễ nguồn, giới hạn hoặc lỗi của database/cache/dịch vụ phụ thuộc.

### 7.3. Lớp hạ tầng

Xem tài nguyên cùng giới hạn của tiến trình, container hoặc host liên quan. Không cần mọi chỉ số trên mọi máy nếu chưa có câu hỏi hay trách nhiệm sử dụng rõ.

Một bảng đầu tiên có thể là:

| Mục tiêu | Metric hoặc nhóm đại lượng | Chủ sở hữu |
| --- | --- | --- |
| Biết checkout còn phục vụ tốt | Lưu lượng, lỗi, độ trễ, kết quả hoàn tất | Nhóm checkout |
| Biết có chờ phụ thuộc | Queue, kết nối, thời gian phản hồi nguồn | Nhóm service cùng nhóm phụ thuộc |
| Biết tài nguyên có hạn chế | CPU, bộ nhớ, I/O, giới hạn container | Nhóm ứng dụng/hạ tầng theo phạm vi |
| Biết đường quan sát còn hoạt động | Lỗi collector, nguồn im lặng, độ trễ dữ liệu | Nhóm nền tảng quan sát |

## 8. Truy vấn ví dụ theo từng nguồn

### 8.1. Metric hạ tầng

Với nguồn đã có metric và tag tương ứng:

```text
avg:system.cpu.user{env:prod} by {host}
```

Truy vấn giúp so sánh các host. Cần đọc đơn vị, cách chuẩn hóa và nguồn host trước khi kết luận CPU của ứng dụng nào đang cao.

### 8.2. Metric integration

Nếu integration Redis đang phát metric này và ngữ cảnh phù hợp:

```text
avg:redis.net.clients{env:prod}
```

Trung bình trên toàn phạm vi chỉ là một lựa chọn truy vấn. Nếu cần số kết nối của từng instance hoặc tổng của các nguồn độc lập, chọn phân nhóm và phép gộp tương ứng. Một host có thể chứa nhiều instance, nên host không phải lúc nào cũng đủ để phân biệt.

### 8.3. Custom metric đếm kết quả

Giả sử `shop.checkout.completed` được phát theo loại đếm phù hợp, chẳng hạn counter qua DogStatsD:

```text
sum:shop.checkout.completed{env:prod,service:checkout-api}.as_count()
```

Truy vấn minh họa xem số lượng theo khoảng phù hợp với ngữ nghĩa count/rate của nguồn. Không áp dụng `.as_count()` máy móc cho một gauge snapshot không cùng ý nghĩa.

### 8.4. Giữ cùng phạm vi khi đối chiếu

Nếu metric checkout lọc một region nhưng metric Redis lấy mọi region, mối liên hệ có thể bị làm mờ. Nếu hạ tầng dùng cửa sổ rộng còn ứng dụng dùng cửa sổ ngắn, các đỉnh có thể không trùng.

Đối chiếu service, môi trường, tài nguyên, thời gian và phiên bản khi phù hợp. Chỉ gán những chiều có cơ sở với nguồn; dữ liệu dùng chung có thể cần một cách liên hệ khác.

## 9. Ví dụ điều tra: checkout hoàn tất giảm

Giả sử trong cùng khoảng thời gian:

| Quan sát | Nguồn | Điều có thể suy ra ban đầu |
| --- | --- | --- |
| Request đến gần như không đổi | Metrics lưu lượng ứng dụng | Kết quả giảm chưa được giải thích chỉ bằng ít traffic hơn |
| Checkout hoàn tất giảm, lỗi tăng | Custom/application metrics | Có tác động lên kết quả phục vụ |
| Kết nối hoặc queue ở phụ thuộc tăng | Integration metrics | Phụ thuộc hoặc khả năng phục vụ cần được kiểm tra |
| CPU host chưa tăng đáng kể | Metrics hạ tầng | Chưa có bằng chứng CPU host là điểm bão hòa chính |

Các quan sát tạo giả thuyết về chờ phụ thuộc hoặc giới hạn pool. Chưa đủ để kết luận nguyên nhân.

Dùng traces xem request mất thời gian ở đâu, logs xác nhận timeout/retry và sự kiện thay đổi để xem có cấu hình mới. Nếu request chờ pool trước khi gửi đến phụ thuộc, chỉ nhìn thời gian xử lý phía phụ thuộc có thể bỏ sót phần chờ.

Sau khi điều chỉnh trong phạm vi được phép, kiểm tra traffic, kết quả, lỗi và độ trễ cùng phục hồi. Một metric queue giảm khi traffic đã dừng không tự chứng minh vấn đề được sửa.

Ví dụ cho thấy mỗi nhóm metric bổ sung một phần câu chuyện: tác động, thành phần và tài nguyên.

## 10. Lập danh mục metric tối thiểu

Một danh mục giúp người viết dashboard và người trực không phải đoán:

| Trường | Nội dung cần ghi |
| --- | --- |
| Tên metric | Tên thực tế được truy vấn |
| Ý nghĩa | Đại lượng và các trường hợp được tính |
| Loại/đơn vị | Gauge, count/rate, phân bố; đơn vị thống nhất |
| Nguồn | Agent, integration, ứng dụng, API hoặc tuyến cụ thể |
| Phạm vi | Host, instance, service, queue hoặc tập tài nguyên |
| Tag cần thiết | Service/env và các chiều đúng với nguồn |
| Nhịp/độ trễ | Tần suất nguồn và đặc điểm cập nhật |
| Chủ sở hữu | Người/nhóm quyết định định nghĩa và xử lý lỗi |
| Đối tượng sử dụng | Dashboard, monitor, báo cáo liên quan |
| Giới hạn | Sampling, thiếu dữ liệu, đếm lặp hoặc độ chính xác |

Với integration metric, dựa trên định nghĩa nguồn và cấu hình. Với custom metric, nhóm phát dữ liệu phải viết và duy trì hợp đồng.

### Vòng đời metric

Khi đổi tên, đơn vị, tag hoặc logic phát, kiểm tra các đối tượng phụ thuộc. Dữ liệu cũ có thể giữ nghĩa trước đó; không làm cùng một tên chứa hai đơn vị hoặc hai định nghĩa mâu thuẫn mà không có kế hoạch.

Khi một service ngừng, xem lại collector, custom check và monitor để tránh giữ nguồn lỗi hoặc metric không còn người dùng.

## 11. Chất lượng dữ liệu cần được kiểm chứng

Một metric hữu ích cần qua bốn lớp:

```text
Nguồn đo đúng
  → thu thập đúng
  → ngữ cảnh đúng
  → truy vấn đúng
```

### Nguồn đo đúng

Định nghĩa, đơn vị, điểm đo và logic retry phù hợp.

### Thu thập đúng

Nguồn được đọc/gửi, quyền và mạng hoạt động, giới hạn không làm mất dữ liệu ngoài dự kiến.

### Ngữ cảnh đúng

Service, env, nguồn tài nguyên và các tag không mâu thuẫn. Một metric chung không bị gán sai thành dữ liệu riêng của một ứng dụng.

### Truy vấn đúng

Phép tổng hợp theo nguồn và thời gian có nghĩa. Không lấy trung bình các p95 cục bộ làm p95 toàn hệ thống; không trung bình tỷ lệ lỗi không trọng số khi lưu lượng giữa các nhóm khác nhau.

Mỗi lớp đều có thể làm dashboard sai dù các lớp còn lại vẫn hoạt động.

## 12. Những lỗi phân loại thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Metrics hạ tầng và integration là hai nhóm tách biệt | Một metric hạ tầng có thể được integration thu |
| Integration luôn cung cấp mọi dữ liệu của công nghệ | Phụ thuộc khả năng, quyền và cấu hình nguồn |
| Custom metric là một kiểu như gauge | Custom mô tả nguồn/định nghĩa, còn gauge là kiểu dữ liệu |
| CPU thấp nghĩa ứng dụng khỏe | Ứng dụng có thể lỗi hoặc chờ tài nguyên khác |
| Có nhiều metric thì quan sát tốt | Cần đúng câu hỏi, ngữ cảnh và khả năng hành động |
| Một tên metric là một đơn vị sử dụng | Có nhiều tổ hợp nguồn/tag và cách ghi nhận cụ thể |
| Mọi metric qua integration đều có cùng cách tính phí | Cần xem định nghĩa cùng cấu hình sử dụng thực tế |
| Không có dữ liệu là giá trị 0 | Có thể là lỗi nguồn, thu thập hoặc truy vấn |
| Hai tuyến cùng nguồn nên có thể cộng | Cần kiểm tra chồng lấn, đơn vị và ngữ nghĩa |

## 13. Bài thực hành chọn và giải thích metrics

Chọn một service thử nghiệm cùng một phụ thuộc được phép quan sát.

1. Liệt kê một metric hạ tầng, một metric do integration cung cấp và một metric tự định nghĩa hoặc cần bổ sung.
2. Với mỗi metric, ghi tên, nguồn, kiểu, đơn vị, phạm vi và chủ sở hữu.
3. Giải thích các nhóm có giao nhau ở đâu.
4. Viết một câu hỏi vận hành mà từng metric giúp trả lời.
5. Nêu một câu hỏi mà từng metric không thể tự trả lời.
6. Truy vấn các nguồn trong cùng môi trường và khoảng thời gian phù hợp.
7. Kiểm tra tag cùng phép tổng hợp giữa các nguồn.
8. Chọn một tình huống lỗi tổng hợp và mô tả cách dùng ba lớp để điều tra.
9. Xác định một nguy cơ cardinality hoặc đếm lặp.
10. Kiểm tra cách sử dụng của các metric trong tài khoản thay vì suy từ tên nhóm.

Bài học hoàn tất khi người học biết chọn metric theo vai trò, hiểu hợp đồng và nguồn của nó, rồi kết hợp các lớp để kiểm tra giả thuyết. Metrics hạ tầng, integration metrics và custom metrics bổ sung cho nhau để Datadog phản ánh cả điều kiện chạy, trạng thái thành phần và kết quả phục vụ của hệ thống.