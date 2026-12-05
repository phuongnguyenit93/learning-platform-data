# Phân biệt tổng hợp theo instance với tổng hợp theo service

Một replica bị chậm không đồng nghĩa toàn bộ dịch vụ có cùng độ trễ. Ngược lại, biểu đồ tổng của dịch vụ trông ổn có thể che khuất một replica đang nhận quá nhiều lỗi. Khi vận hành ứng dụng Spring Boot bằng Actuator và Prometheus, cần cả góc nhìn instance để chẩn đoán và góc nhìn service để đánh giá tác động tới người dùng.

Việc chuyển giữa hai góc nhìn không chỉ là bỏ label `instance`. Phép tổng hợp phải phù hợp với kiểu metric: counter cần tính phần tăng, trung bình cần trọng số, percentile cần phân phối có thể gộp, còn gauge phải có ý nghĩa nghiệp vụ khi cộng. Bài này trình bày cách chọn phạm vi và công thức để các biểu đồ trả lời đúng câu hỏi.

## 1. Instance và service là hai phạm vi khác nhau

**Instance** là một đơn vị ứng dụng đang được thu thập, thường tương ứng một tiến trình, container hoặc pod. Label `instance` của Prometheus thường nhận giá trị từ target và có thể được thay đổi bằng relabeling. Nó không tự bảo đảm bằng tên pod hoặc một ID nghiệp vụ cố định.

**Service** là tập instance cùng thực hiện một chức năng mà bạn muốn đánh giá chung. Phạm vi này phải được xác định bằng label và quy ước triển khai. Không có một phép `sum` nào tự biết những target nào thực sự thuộc cùng dịch vụ.

Ví dụ:

```text
Service orders-api, môi trường prod, cluster cluster-a
    |
    +--> instance 10.0.1.11:8080
    +--> instance 10.0.1.12:8080
    +--> instance 10.0.1.13:8080
```

Hai câu hỏi điển hình:

- **Theo instance:** replica nào có tốc độ lỗi cao, queue lớn hoặc thời gian xử lý khác biệt?
- **Theo service:** người dùng đang gặp tỷ lệ lỗi và phân phối độ trễ như thế nào qua mọi replica trong phạm vi được chọn?

Nếu có `orders-api` ở cả prod và staging, cộng hai môi trường chỉ vì chung tên service thường không trả lời đúng câu hỏi vận hành. Tương tự, nhiều cluster hoặc vùng có thể cần được tách riêng hoặc gộp có chủ đích.

## 2. Xác định hợp đồng label trước khi viết truy vấn

Một hợp đồng label có thể gồm:

| Label | Ý nghĩa mong muốn |
|---|---|
| `service` | Tên dịch vụ logic, chẳng hạn `orders-api`. |
| `environment` | Môi trường như `prod` hoặc `staging`. |
| `cluster` | Cluster triển khai. |
| `instance` | Target ứng dụng cụ thể được scrape. |
| `uri` | Route mẫu của request. |
| `method` | Phương thức HTTP. |
| `status` | Mã trạng thái HTTP. |

Các tên trên là quy ước minh họa. Hệ thống thực tế có thể dùng `application`, `namespace`, `pod` hoặc một schema khác. Cần kiểm tra series thật trên Prometheus thay vì đoán từ tên ứng dụng.

Spring Boot có thể bổ sung common tag cho các meter, ví dụ:

```yaml
spring:
  application:
    name: orders-api

management:
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Label cluster hoặc namespace cũng có thể được thêm ở hệ thống thu thập. Chọn một nguồn có trách nhiệm rõ ràng cho từng label, tránh để ứng dụng và discovery cung cấp hai ý nghĩa khác nhau dưới cùng một tên.

`job` là nhóm cấu hình scrape của Prometheus, không tự động là tên service. Một job có thể thu thập nhiều service, hoặc cùng một service có thể xuất hiện trong nhiều job. Đối chiếu thiết kế thu thập để không chọn thiếu hoặc đếm trùng dữ liệu.

Các truy vấn dưới đây giả định service có các label `service`, `environment`, `cluster`, và chọn phạm vi `orders-api`, `prod`, `cluster-a`.

## 3. `by` và `without` quyết định chiều nào được giữ

Ví dụ một counter timer HTTP có nhiều nhãn:

```text
http_server_requests_seconds_count{
  service="orders-api",
  environment="prod",
  cluster="cluster-a",
  instance="10.0.1.11:8080",
  uri="/orders/{id}",
  method="GET",
  status="200"
}
```

### Dùng `by` để nêu rõ kết quả mong muốn

```promql
sum by (service, environment, cluster, instance) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Kết quả có một chuỗi cho mỗi instance trong phạm vi được chọn. Những label như URI, method và status được gộp đi.

Bỏ `instance` khỏi danh sách giữ sẽ tạo góc nhìn dịch vụ:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Kết quả là lưu lượng request/giây của toàn bộ instance thuộc cùng bộ ba service, environment và cluster.

### Dùng `without` khi muốn giữ mọi chiều còn lại

```promql
sum without (instance) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Truy vấn này chỉ gộp theo chiều instance. Nếu dữ liệu còn `pod`, `uri`, `method`, `status` hoặc label triển khai khác, những label đó vẫn được giữ. Nó có thể không tạo một chuỗi duy nhất cho service.

Đặc biệt, nếu `pod` cũng phân biệt replica thì chỉ bỏ `instance` chưa thật sự gộp các replica. Khi xây dashboard ổn định, `by` thường giúp thể hiện rõ tập chiều cần giữ. `without` phù hợp khi bạn chủ động muốn bảo toàn những chiều còn lại và hiểu schema label đang có.

## 4. Counter: tính rate từng chuỗi rồi mới gộp

### 4.1. Vì sao không cộng các snapshot tích lũy để đọc lưu lượng?

Một instance chạy ba ngày có thể có count rất lớn, trong khi replica mới tạo có count nhỏ. Tổng các counter hiện tại mô tả giá trị tích lũy của các chuỗi đang được chọn, không trực tiếp mô tả request mỗi giây hiện tại.

Để đánh giá lưu lượng trong năm phút, dùng `rate(...[5m])`. Để ước lượng số request trong một khoảng, dùng `increase(...)` phù hợp.

### 4.2. Vì sao thứ tự quan trọng?

Mỗi instance có thể restart riêng. Counter của instance A có thể reset trong khi B tiếp tục tăng. Prometheus cần nhìn từng chuỗi để nhận diện reset trước khi gộp.

Mẫu đúng cho lưu lượng dịch vụ:

```text
Counter từng chuỗi
       |
       v
rate theo cửa sổ của từng chuỗi
       |
       v
sum theo phạm vi dịch vụ
```

Không nên tạo một chuỗi tổng snapshot bằng recording rule rồi mới tính rate trên tổng đó với kỳ vọng luôn xử lý đúng restart của từng instance. Việc cộng trước có thể che mất hoặc làm sai dấu hiệu reset riêng lẻ.

### 4.3. Số request theo route trên toàn service

```promql
sum by (service, environment, cluster, uri, method) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Truy vấn giữ route và method nhưng gộp instance cùng status. Nếu cần tách thành công và lỗi, giữ hoặc lọc chiều trạng thái có chủ đích. Một thay đổi nhỏ của danh sách label có thể làm câu hỏi dashboard thay đổi đáng kể.

## 5. Trung bình theo service phải có trọng số

Xét cùng một khoảng thời gian:

| Instance | Số request | Độ trễ trung bình |
|---|---:|---:|
| A | 1.000 | 100 ms |
| B | 10 | 2.000 ms |

Trung bình của hai số trung bình là:

```text
(100 + 2.000) / 2 = 1.050 ms
```

Nhưng cách này cho instance chỉ phục vụ 10 request trọng số ngang instance phục vụ 1.000 request. Trung bình trên tập request của dịch vụ phải là:

```text
(1.000 × 100 + 10 × 2.000) / (1.000 + 10)
≈ 118,8 ms
```

Với timer Prometheus tích lũy, dùng tổng tốc độ tăng của thời gian chia tổng tốc độ tăng của số quan sát:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_sum{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
/
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Kết quả có đơn vị giây với họ timer này. Cần nhân 1.000 hoặc cấu hình hiển thị phù hợp nếu muốn mili giây.

Hai vế phải có cùng phạm vi và cùng các chiều giữ lại. Nếu cần trung bình theo route, thêm `uri`, `method` vào cả hai phép `sum by`. Nếu chỉ xét request thành công, bộ lọc thành công phải xuất hiện ở cả tử số và mẫu số.

Trung bình các trung bình vẫn có thể trả lời một câu hỏi khác, chẳng hạn “trung bình số học của các giá trị latency trung bình theo replica”. Nhưng phải đặt tên đúng câu hỏi đó; không gọi nó là độ trễ trung bình của toàn bộ request.

## 6. Tỷ lệ lỗi cũng cần gộp tử số và mẫu số

Ví dụ:

| Instance | Tổng request | Request lỗi | Tỷ lệ lỗi |
|---|---:|---:|---:|
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Trung bình hai tỷ lệ là 25,5%, nhưng tỷ lệ lỗi của toàn dịch vụ là:

```text
(10 + 5) / (1.000 + 10)
= 15 / 1.010
≈ 1,49%
```

Truy vấn minh họa:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a",
    status=~"5.."
  }[5m])
)
/
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Kết quả là tỷ lệ trong `[0,1]` khi có các chuỗi và mẫu số hợp lệ. Nhân 100 hoặc chọn đơn vị phần trăm phù hợp cho dashboard.

Có hai trường hợp cần xử lý có chủ đích:

- Không có request trong cửa sổ: mẫu số bằng 0 hoặc không có dữ liệu, nên tỷ lệ không còn đại diện cho lưu lượng thực tế.
- Chưa từng có series lỗi tương ứng: tử số có thể không tồn tại, thay vì có sample bằng 0.

Đừng thay mọi trường hợp thiếu dữ liệu bằng 0 một cách mù quáng. Nếu muốn hiển thị lỗi bằng 0 khi vẫn có lưu lượng thành công, phải xây quy tắc điền giá trị theo các label của mẫu số và đồng thời có kiểm tra tình trạng thu thập. “Không có lỗi được ghi” khác với “không thu thập được metrics”.

Góc nhìn dịch vụ 1,49% vẫn chưa kể hết câu chuyện: replica B có 50% lỗi và có thể cần được chẩn đoán riêng. Vì vậy, giữ dashboard theo instance bên cạnh tổng dịch vụ.

## 7. Percentile: không lấy trung bình p95 của các instance

P95 của mỗi replica là ngưỡng của một phân phối riêng. Các ngưỡng đó không chứa đủ thông tin để tính p95 của tập request gộp, kể cả khi biết số request của từng replica.

Những phép tính sau không tạo p95 dịch vụ:

```text
avg(p95 của các instance)
trung bình có trọng số của p95 theo số request
sum(p95 của các instance)
```

`max(p95 của các instance)` có thể hữu ích để phát hiện replica có p95 tệ nhất, nhưng nó vẫn không phải p95 toàn dịch vụ.

### Gộp histogram rồi tính percentile

Nếu ứng dụng xuất classic histogram với cùng đại lượng, đơn vị và ranh giới tương thích, có thể cộng bucket theo `le` trước:

```promql
histogram_quantile(
  0.95,
  sum by (service, environment, cluster, le) (
    rate(http_server_requests_seconds_bucket{
      service="orders-api",
      environment="prod",
      cluster="cluster-a"
    }[5m])
  )
)
```

Muốn p95 theo route trên toàn service:

```promql
histogram_quantile(
  0.95,
  sum by (service, environment, cluster, uri, method, le) (
    rate(http_server_requests_seconds_bucket{
      service="orders-api",
      environment="prod",
      cluster="cluster-a"
    }[5m])
  )
)
```

Giữ `le` là bắt buộc với classic histogram. Các ví dụ này không phải mẫu truy vấn cho mọi dạng histogram; native histogram hoặc distribution riêng của backend cần cách xử lý tương ứng.

Trong đợt rollout, cần tránh thay ranh giới bucket không tương thích giữa những replica đang được gộp. Các bucket phải đại diện cho cùng ngưỡng trên cùng kiểu quan sát thì tổng mới có ý nghĩa.

## 8. Gauge: cộng được hay không phụ thuộc đại lượng

Không có quy tắc “gauge thì lấy trung bình” đúng cho mọi metric.

### 8.1. Gauge có thể cộng khi mỗi instance giữ một phần riêng

Nếu mỗi worker có một queue cục bộ độc lập, tổng `worker_queue_depth` trên các worker có thể biểu diễn tổng tác vụ đang đợi:

```promql
sum by (service, environment, cluster) (
  worker_queue_depth{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

Điều kiện ở đây là mỗi queue được đếm đúng một lần và các gauge có cùng đơn vị. Nếu mọi replica đều đọc cùng một queue chung bên ngoài, cộng các bản sao của cùng giá trị sẽ đếm trùng. Quyền sở hữu dữ liệu quan trọng không kém loại metric.

### 8.2. Gauge tỷ lệ thường không được cộng tùy tiện

Tỷ lệ sử dụng CPU hoặc phần trăm bộ nhớ không tự có ý nghĩa khi cộng giữa các instance. Hai replica đều dùng 50% không có nghĩa service đang dùng 100% công suất theo một thước đo thống nhất.

Nếu cần tỷ lệ sử dụng chung, thường phải gộp lượng tài nguyên đã dùng và tổng năng lực trên cùng cơ sở, rồi chia. Trung bình các tỷ lệ chỉ phù hợp với một số giả định, chẳng hạn năng lực bằng nhau và cách đo thống nhất. Khi các instance có quota hoặc kích thước khác nhau, cần trọng số đúng.

Tương tự, một pool báo giá trị dung lượng chưa xác định hoặc không giới hạn không nên được cộng như một dung lượng hữu hạn bình thường. Kiểm tra hợp đồng của metric trước khi xây tỷ lệ service.

### 8.3. Max giữa instance là góc nhìn cực trị

```promql
max by (service, environment, cluster) (
  worker_queue_depth{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

Truy vấn này trả queue cục bộ lớn nhất, hữu ích để phát hiện phân tải lệch. Nó không phải tổng queue của service.

Đối với gauge max do timer xuất, `max` giữa các instance chọn cực đại trong các sample max hiện có. Cần hiểu thời hạn cửa sổ ở từng instance; nó không tự tạo một cực đại chính xác của mọi request trong một cửa sổ lịch sử chung.

## 9. Bảng chọn phép tổng hợp theo mục tiêu

| Câu hỏi | Dữ liệu cần | Cách gộp điển hình |
|---|---|---|
| Service xử lý bao nhiêu request/giây? | Counter đếm hoặc timer count | `sum(rate(...))`. |
| Replica nào nhận nhiều lưu lượng nhất? | Rate theo instance | Giữ `instance`, có thể xếp hạng. |
| Độ trễ trung bình của mọi request? | Timer sum và count | Tổng phần tăng sum chia tổng phần tăng count. |
| Tỷ lệ lỗi toàn service? | Count lỗi và tổng count | Gộp hai lượng rồi chia. |
| P95 toàn service? | Phân phối có thể gộp | Gộp bucket tương ứng rồi tính quantile. |
| Replica có p95 cao nhất? | Percentile theo instance | Chọn max của p95 và đặt tên rõ. |
| Tổng tác vụ chờ trong các queue riêng? | Gauge queue theo quyền sở hữu | Cộng gauge nếu không đếm trùng. |
| Instance có queue lớn nhất? | Gauge queue theo instance | Chọn max hoặc giữ từng instance. |
| Tổng dung lượng đã dùng? | Gauge cùng đơn vị, các phần riêng biệt | Cộng theo phạm vi có chủ đích. |
| Tỷ lệ sử dụng tài nguyên chung? | Lượng dùng và năng lực tương ứng | Gộp lượng dùng và năng lực rồi chia. |

Luôn giữ những label xác định biên an toàn như môi trường và cluster nếu chưa chủ động muốn gộp chúng. Tránh dùng `sum(...)` không có `by` trên một nguồn dữ liệu toàn tổ chức rồi gắn nhãn kết quả là một service cụ thể.

## 10. Replica thay đổi theo thời gian

### 10.1. Scale out và scale in

Khi tăng từ ba lên sáu replica, lưu lượng trên từng instance có thể giảm dù lưu lượng toàn service không đổi. Nếu chỉ nhìn panel instance, bạn có thể nhầm hệ thống đang ít người dùng hơn. Góc nhìn service giúp phân biệt thay đổi tải tổng với thay đổi phân tải.

Khi scale in, các chuỗi cũ dần không còn sample hiện tại. Truy vấn theo cửa sổ lịch sử vẫn có thể sử dụng phần dữ liệu hợp lệ của những chuỗi đó trong khoảng đang xét. Vì vậy, số replica hiện tại và tập instance có đóng góp trong một cửa sổ năm phút không nhất thiết trùng nhau.

### 10.2. Restart và danh tính target

Nếu cùng một `instance` được dùng lại sau restart, counter có thể giảm và `rate` cần nhận diện reset. Nếu mỗi pod mới có danh tính mới, backend thấy chuỗi mới. Cả hai tình huống đều cần được diễn giải theo vòng đời target.

Không tạo label phiên bản hoặc ID ngẫu nhiên thay đổi theo từng request để giải quyết vấn đề này. Danh tính instance phải phản ánh đơn vị thu thập, còn label triển khai cần có mục đích và kiểm soát số lượng giá trị.

### 10.3. Rollout có thể trộn hai hành vi

Một service đang rollout có thể đồng thời chứa phiên bản cũ và mới. Biểu đồ tổng phản ánh trải nghiệm chung, nhưng có thể che khác biệt của phiên bản mới. Giữ góc nhìn drill-down theo instance hoặc phiên bản khi cần chẩn đoán, đồng thời tránh để label phiên bản làm mất sự nhất quán của phạm vi service.

## 11. Dữ liệu bị thiếu và dữ liệu bị đếm trùng

### 11.1. Instance mất scrape không có nghĩa lưu lượng bằng 0

Một replica có thể vẫn nhận request nhưng Prometheus không truy cập được endpoint metrics. Tổng service lúc này có thể thiếu phần quan sát từ replica đó. Biểu đồ request/giây giảm không tự chứng minh lưu lượng người dùng giảm.

Đặt chỉ số tình trạng thu thập cạnh metrics nghiệp vụ. Nếu các target đã được gắn cùng label phạm vi, có thể xem số target scrape thành công:

```promql
sum by (service, environment, cluster) (
  up{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

`up` do Prometheus sinh ra. Common tag do ứng dụng xuất không tự bảo đảm các label `service`, `environment`, `cluster` cũng tồn tại trên `up`; các label này cần được gắn ở target hoặc cơ chế thu thập phù hợp nếu muốn dùng truy vấn trên.

Số target đang có trong discovery cũng không phải số replica mong muốn của hệ thống triển khai. Một target biến mất khỏi discovery có thể không còn chuỗi `up=0` hiện tại. Muốn biết thiếu replica, cần đối chiếu nguồn thông tin về số replica mong muốn hoặc inventory thích hợp.

### 11.2. Cùng một dữ liệu bị thu thập nhiều lần

Nếu một ứng dụng được scrape qua hai job, hoặc dữ liệu từ hai Prometheus HA được đưa tới cùng backend, phép `sum` đơn giản có thể cộng hai bản sao của cùng quan sát. Một số hệ thống có cơ chế deduplication, nhưng phải được cấu hình và xác nhận; không tự giả định nó đã có.

Khi thấy lưu lượng service tăng gần gấp đôi mà nghiệp vụ không đổi, hãy kiểm tra:

- Cùng instance có xuất hiện dưới nhiều job hoặc target khác nhau không?
- Có gộp cả đường scrape trực tiếp và dữ liệu đã federation hoặc chuyển tiếp không?
- Backend xử lý label replica của Prometheus HA thế nào?
- Bộ lọc service có chọn nhầm hai nguồn cùng đại lượng không?

Không dùng `avg` như một cách sửa đếm trùng mặc định. Nó có thể che lỗi khi các bản sao không đủ hoặc không đồng bộ, và làm sai dữ liệu hợp lệ của các instance khác.

## 12. Recording rule cho góc nhìn service

Khi nhiều dashboard dùng cùng một phép tổng hợp, recording rule giúp thống nhất công thức và giảm lặp lại truy vấn. Ví dụ dưới đây giả định job `spring-apps` chỉ đại diện một đường thu thập được chọn và có đầy đủ các label phạm vi:

```yaml
groups:
  - name: service-http-traffic
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_server_requests_seconds_count{
              job="spring-apps",
              service!="",
              environment!="",
              cluster!=""
            }[5m])
          )
```

Series mới đã là một rate theo giây. Không áp dụng `rate()` thêm lần nữa chỉ vì nguồn ban đầu là counter. Đặt tên recording rule phải thể hiện phép toán và cửa sổ theo quy ước của đội vận hành.

Rule đã gộp mất label instance trong kết quả ghi lại, nên không thể dùng chính series tổng hợp đó để khôi phục replica nào gây bất thường. Giữ nguồn gốc theo chính sách lưu trữ và có dashboard instance cho quá trình drill-down.

Không chỉ lưu một giá trị trung bình rồi kỳ vọng sau này có thể gộp chính xác qua các phạm vi khác. Nếu cần tiếp tục tổng hợp trung bình, hãy giữ các thành phần cộng được như tốc độ tăng của sum và count. Với histogram, giữ cấu trúc bucket cùng các label cần thiết để tính percentile ở phạm vi mong muốn.

## 13. Thiết kế hai lớp dashboard liên kết

Một dashboard service nên trả lời về trải nghiệm tổng thể và mức độ ảnh hưởng:

- Lưu lượng request.
- Tỷ lệ lỗi.
- Độ trễ trung bình và percentile theo tập request đã xác định.
- Tỷ lệ đạt các ngưỡng SLO nếu có bucket thích hợp.
- Tình trạng thu thập và thông tin số replica từ nguồn phù hợp.

Dashboard instance giúp giải thích nguyên nhân:

- Phân tải giữa replica.
- Lỗi và độ trễ riêng của từng replica.
- Queue, connection pool hoặc tài nguyên cục bộ.
- Thời điểm restart, phiên bản triển khai và những khác biệt cấu hình có liên quan.

Dùng cùng bộ lọc service, môi trường, cluster và cửa sổ khi chuyển giữa hai dashboard. Nếu cửa sổ hoặc bộ lọc outcome thay đổi âm thầm, việc so sánh dễ dẫn tới kết luận sai.

Ví dụ, panel service đang gộp mọi request trong năm phút nhưng panel instance chỉ hiển thị request thành công trong một phút thì hai giá trị không có cùng tập quan sát. Tên panel và các biến điều khiển phải giúp người xem nhận ra sự khác nhau đó.

## 14. Tình huống thực hành

Service `orders-api` có ba replica. Sau một rollout, tổng lưu lượng không đổi nhưng một replica bắt đầu có tỷ lệ lỗi cao.

Một cách điều tra có hệ thống:

1. Chọn rõ service, prod và cluster cần điều tra; xác nhận không có nguồn scrape trùng.
2. Xem tổng request/giây bằng `sum(rate(count))` để biết tải chung.
3. Giữ `instance` trong truy vấn rate để kiểm tra phân tải có lệch không.
4. Tính tỷ lệ lỗi theo service, sau đó giữ `instance` ở cả tử số và mẫu số để xem khác biệt giữa replica.
5. So sánh độ trễ bằng tổng sum chia tổng count tại từng phạm vi; không trung bình các panel instance.
6. Nếu có histogram, so sánh p95 service với p95 theo replica bằng cách gộp đúng các bucket ở từng phạm vi.
7. Đối chiếu queue, tài nguyên, phiên bản và log hoặc trace của replica bất thường.
8. Kiểm tra `up` cùng target discovery để tránh nhầm dữ liệu thiếu với replica đã hết lỗi.

Kết quả có thể là “service lỗi 1,5%, tập trung ở replica B có 50% lỗi nhưng chỉ nhận một phần nhỏ lưu lượng”. Câu mô tả này giữ cả mức ảnh hưởng tổng và nơi cần sửa, thay vì chỉ báo một số lỗi trung bình giữa các máy.

## 15. Tự kiểm tra cách hiểu

**Chỉ bỏ label `instance` bằng `sum without(instance)` có chắc tạo một chuỗi duy nhất cho service không?**

Không. Những label như pod, route, method, status, version hoặc cluster vẫn có thể chia dữ liệu thành nhiều chuỗi. Cần xác định các chiều muốn giữ và chọn phép tổng hợp phù hợp.

**Có thể lấy trung bình độ trễ trung bình của hai replica để suy ra trung bình service không?**

Chỉ trong các điều kiện đặc biệt như số quan sát bằng nhau và cùng tập thời gian. Cách tổng quát là cộng tổng thời gian và số quan sát tương ứng, rồi chia.

**Tại sao p95 service có thể thấp dù một replica có p95 rất cao?**

Replica đó có thể phục vụ ít request hoặc chỉ một phần nhỏ tập quan sát. P95 service là quantile của phân phối gộp, không phải trung bình hoặc cực đại của các p95 cục bộ.

**Khi tổng queue của service gấp ba giá trị queue thật, nên kiểm tra gì?**

Kiểm tra các replica có cùng đọc một queue dùng chung hay không. Nếu mỗi replica xuất cùng một giá trị nguồn, cộng chúng sẽ đếm trùng. Cần xác định quyền sở hữu phép đo.

**Nếu một replica mất scrape, tỷ lệ lỗi service giảm, có thể kết luận đã phục hồi không?**

Không. Phần dữ liệu lỗi có thể đang bị thiếu. Phải kiểm tra tình trạng thu thập, target và các nguồn quan sát khác trước khi kết luận.

Một góc nhìn service đáng tin cậy bắt đầu từ những metric theo instance có cùng hợp đồng, cùng đơn vị và cùng phạm vi nghiệp vụ. Hãy gộp những thành phần có thể cộng được trước khi tính tỷ lệ, trung bình hoặc percentile, đồng thời giữ khả năng quay lại từng replica để giải thích điều gì đang xảy ra.