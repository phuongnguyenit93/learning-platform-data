# Cấu trúc truy vấn metrics và bộ lọc theo tags

Một truy vấn metric tốt phải trả lời được: đang đo đại lượng nào, lấy dữ liệu của những nguồn nào và gộp chúng theo cách nào. Cú pháp hợp lệ mới là bước đầu; một biểu đồ có đường dữ liệu vẫn có thể trả lời sai câu hỏi nếu chọn nhầm phạm vi hoặc phép tổng hợp.

Bài này hướng dẫn đọc cấu trúc truy vấn metric của Datadog, lọc bằng tag, sử dụng điều kiện Boolean và wildcard, rồi kiểm chứng kết quả bằng một bộ dữ liệu nhỏ. Các metric bắt đầu bằng `learning.` là tên giả định để học; chúng chỉ có dữ liệu khi bạn đã tạo nguồn tương ứng trong môi trường thử nghiệm.

## 1. Bắt đầu từ một câu hỏi cụ thể

Giả sử đội vận hành cần biết: “Mỗi region đang có bao nhiêu tác vụ chờ xử lý của checkout trong production?”. Câu hỏi đã chứa các quyết định cần thiết:

| Thành phần của câu hỏi | Quyết định truy vấn |
|---|---|
| Số tác vụ đang chờ | Metric về độ dài hàng đợi |
| Checkout | Lọc `service:checkout-api` |
| Production | Lọc `env:prod` |
| Mỗi region | Chia nhóm theo `region` |
| Tổng các hàng đợi riêng của worker | Dùng tổng theo các nguồn trong nhóm |

Một truy vấn tương ứng:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

Ví dụ giả định mỗi worker đo một hàng đợi riêng. Nếu các worker cùng báo lại độ dài của **một hàng đợi dùng chung**, cộng các số đó sẽ đếm lặp. Muốn chọn đúng phép tổng hợp, phải hiểu metric do nguồn nào tạo và các nguồn có chồng lấn hay không.

Cùng tên `queue.depth` chưa đủ để quyết định nên dùng `sum`, `avg` hay `max`. Ý nghĩa dữ liệu và câu hỏi vận hành mới quyết định lựa chọn.

## 2. Đọc bộ khung truy vấn

Một bộ khung thường gặp là:

```text
<space_aggregator>:<metric_name>{<tag_filter>} by {<group_keys>}<optional_functions>
```

Đây là khung giải thích cho các truy vấn timeseries thông thường; không phải mọi loại metric hoặc mọi sản phẩm đều có cùng tập phép toán.

Ví dụ đầy đủ hơn:

```text
avg:system.cpu.user{env:prod,service:checkout-api} by {host}.rollup(avg,60)
```

| Phần | Ý nghĩa trong ví dụ |
|---|---|
| `avg:` | Phép gộp các chuỗi nguồn trong từng nhóm |
| `system.cpu.user` | Tên metric cần lấy |
| `{env:prod,service:checkout-api}` | Phạm vi nguồn dữ liệu |
| `by {host}` | Một nhóm kết quả cho từng giá trị host phù hợp |
| `.rollup(avg,60)` | Yêu cầu tổng hợp theo thời gian bằng trung bình trong bucket 60 giây, theo giới hạn truy vấn |
| Khoảng thời gian của giao diện | Quyết định giai đoạn cần xem; không nằm trong bộ lọc tag ở ví dụ |

Trong Metrics Explorer hoặc trình chỉnh sửa biểu đồ, bạn có thể chọn metric, phạm vi, phép gộp và nhóm bằng giao diện. Chế độ code giúp đọc lại biểu thức cuối cùng. [Querying trong Datadog](https://docs.datadoghq.com/dashboards/querying/).

Hai dấu ngoặc nhọn có trách nhiệm khác nhau. Ngoặc ngay sau tên metric chứa điều kiện chọn dữ liệu; ngoặc sau `by` chứa tên các khóa dùng chia nhóm. Trong phần chia nhóm, viết `region`, không viết `region:us-east-1`.

## 3. Tên metric và phạm vi tag

Một metric có thể có nhiều chuỗi thời gian từ các host, container hoặc bộ tag khác nhau. Tên metric chọn đại lượng, còn tag giúp chọn phần dữ liệu liên quan.

```text
avg:system.cpu.user{*}
```

`{*}` là phạm vi không giới hạn bằng tag trong biểu thức này. Nó không chứng minh rằng mọi host của tổ chức đều đang báo metric hoặc bạn đang xem đúng organization.

Thu hẹp theo một tag:

```text
avg:system.cpu.user{env:prod}
```

Thêm tag thứ hai:

```text
avg:system.cpu.user{env:prod,service:checkout-api}
```

Hai điều kiện dương phân cách bằng dấu phẩy yêu cầu nguồn phù hợp với cả hai. Đây là phạm vi production của checkout, không phải hợp của toàn bộ production với toàn bộ checkout.

Cần xác minh metric thực tế có các tag đó. Một service được biết trong APM không tự bảo đảm mọi host metric có tag `service` tương ứng. Một tag gắn trên dashboard hoặc monitor như metadata của tài sản cũng không tự gắn vào các điểm metric mà tài sản đang truy vấn.

Trước khi thêm một bộ lọc, hãy xem tên metric, nguồn, loại dữ liệu, đơn vị và các tag hiện có trong Metrics Catalog hoặc phần chọn metric. Không suy ra tag chỉ từ cấu trúc tên máy.

## 4. Bộ dữ liệu để tự kiểm tra kết quả

Giả sử tại một bucket thời gian, mỗi host dưới đây có đúng một giá trị gauge hợp lệ cho `learning.work.queue.depth`:

| Host | env | service | region | queue depth |
|---|---|---|---|---:|
| worker-a | prod | checkout-api | us-east-1 | 4 |
| worker-b | prod | checkout-api | us-east-1 | 8 |
| worker-c | prod | checkout-api | eu-west-1 | 2 |
| worker-d | staging | checkout-api | us-east-1 | 10 |
| worker-e | prod | payment-api | us-east-1 | 6 |

Các hàng đợi là độc lập trong ví dụ này. Không có dữ liệu thiếu, nội suy hoặc nhiều mẫu trong bucket để làm phức tạp phép tính.

Truy vấn thứ nhất:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api}
```

Phạm vi còn worker-a, worker-b và worker-c. Kết quả là `4 + 8 + 2 = 14`.

Truy vấn thứ hai:

```text
avg:learning.work.queue.depth{env:prod,service:checkout-api}
```

Cùng phạm vi nhưng lấy trung bình các nguồn, kết quả là `14 / 3`, xấp xỉ `4,67`. Đây là độ dài hàng đợi trung bình của các worker được chọn.

Truy vấn thứ ba:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

Kết quả có hai nhóm: `us-east-1 = 12` và `eu-west-1 = 2`.

Truy vấn thứ tư:

```text
sum:learning.work.queue.depth{env:prod} by {service}
```

Kết quả có `checkout-api = 14` và `payment-api = 6`. Worker staging không được chọn.

Những phép tính nhỏ này là cách kiểm tra ý nghĩa truy vấn. Khi làm với dữ liệu thật, cần xét thêm bucket thời gian, nguồn vắng mặt và cách metric được thu thập.

## 5. Lọc và chia nhóm là hai thao tác khác nhau

So sánh:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api}
```

với:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

Hai truy vấn chọn cùng tập nguồn. Truy vấn đầu gộp chúng thành một kết quả; truy vấn sau giữ kết quả riêng theo region.

Nếu thêm bộ lọc region:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api,region:us-east-1} by {region}
```

Phạm vi chỉ còn region đã chọn. `by {region}` không kéo region khác trở lại; nó chỉ chia nhóm các dữ liệu còn trong phạm vi.

Có thể chia nhóm bằng nhiều khóa:

```text
sum:learning.work.queue.depth{env:prod} by {service,region}
```

Mỗi tổ hợp service và region có dữ liệu tạo thành một nhóm. Với bảng giả định, có ba nhóm: checkout/us-east-1, checkout/eu-west-1 và payment/us-east-1.

Đây không phải yêu cầu tạo mọi tổ hợp có thể có của hai tag. Không có dữ liệu cho payment/eu-west-1 thì không nên tự hiểu rằng hệ thống đã xác nhận hàng đợi ở tổ hợp đó bằng 0.

Datadog gọi việc gộp và nhóm theo các nguồn là space aggregation. Các phép thông thường gồm `avg`, `sum`, `min` và `max`; tùy loại metric, lựa chọn có thể khác. [Metrics Explorer](https://docs.datadoghq.com/metrics/explorer/).

## 6. Điều kiện Boolean: AND, OR, NOT và IN

Với bộ lọc dài, dùng từ khóa Boolean và dấu ngoặc để ý định dễ đọc. Các ví dụ sau dùng một cách viết nhất quán trong mỗi bộ lọc.

### Kết hợp bằng AND

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api}
```

Bộ lọc này có cùng ý định với hai điều kiện dương phân cách bằng dấu phẩy ở các ví dụ trước.

### Chọn một trong nhiều giá trị bằng OR

```text
sum:learning.work.queue.depth{env:prod AND (service:checkout-api OR service:payment-api)}
```

Dấu ngoặc cho biết điều kiện production áp dụng cho cả hai service. Khi bộ lọc chứa nhiều toán tử, viết dấu ngoặc thay vì dựa vào việc người đọc nhớ thứ tự ưu tiên.

Một biểu thức khác:

```text
sum:learning.work.queue.depth{(env:prod AND service:checkout-api) OR (env:staging AND service:payment-api)}
```

Biểu thức chọn checkout trong production hoặc payment trong staging. Nó không tương đương với việc lấy cả hai service trong cả hai môi trường.

### Chọn nhiều giá trị cùng khóa bằng IN

```text
sum:learning.work.queue.depth{env:prod AND service IN (checkout-api,payment-api)}
```

`IN` giúp diễn đạt một tập giá trị của cùng khóa mà không lặp lại nhiều điều kiện OR.

### Loại trừ bằng NOT hoặc NOT IN

```text
sum:learning.work.queue.depth{env:prod AND NOT service:payment-api}
```

Hoặc loại nhiều region:

```text
sum:learning.work.queue.depth{env:prod AND region NOT IN (eu-west-1,ap-southeast-1)}
```

Datadog hỗ trợ các toán tử Boolean này cho bộ lọc metric. Với cách viết ký hiệu, `!` dùng loại trừ và dấu phẩy kết hợp điều kiện. Giữ biểu thức rõ ràng và kiểm tra truy vấn mà trình soạn thảo tạo ra. [Advanced Filtering](https://docs.datadoghq.com/metrics/advanced-filtering/).

Một lỗi quan trọng là viết:

```text
sum:learning.work.queue.depth{env:prod,env:staging}
```

với mong muốn lấy production hoặc staging. Với nguồn có một giá trị env, hai điều kiện dương đó đòi cùng lúc cả hai giá trị. Dùng `env IN (prod,staging)` để diễn đạt ý định chọn một trong hai.

Tag có thể tồn tại với nhiều giá trị trong một số luồng thu thập. Vì vậy, đừng dùng kết quả lạ để kết luận rằng dấu phẩy tự biến thành OR; hãy kiểm tra tập tag thực tế của nguồn.

## 7. Wildcard lọc theo mẫu giá trị

Wildcard `*` hữu ích khi các giá trị tag tuân theo quy ước đặt tên.

| Bộ lọc giá trị | Ý định |
|---|---|
| `service:checkout-*` | Giá trị service bắt đầu bằng checkout- |
| `service:*-canary` | Giá trị kết thúc bằng -canary |
| `region:*east*` | Giá trị chứa east |

Ví dụ:

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-*} by {service}
```

Nếu sau này xuất hiện `service:checkout-batch`, truy vấn này có thể bao gồm service mới. Wildcard giảm công bảo trì nhưng đồng thời làm phạm vi có thể thay đổi theo cách đặt tag.

Muốn so sánh đúng hai service đã xác định, chọn `IN` với tập giá trị rõ ràng. Muốn theo dõi toàn bộ một họ service được quản trị bằng quy ước tên, wildcard có thể phù hợp.

Không dùng wildcard như một cách che lỗi tag. Nếu có cả `checkout-api`, `checkout_api` và `checkoutapi` do cấu hình không nhất quán, một biểu thức quá rộng có thể làm dashboard trông ổn nhưng khiến phạm vi khó giải thích. Sửa quy ước tại nguồn khi cần.

Giá trị wildcard của metric tag không đồng nghĩa với biểu thức chính quy tùy ý. Kiểm tra các giá trị thực tế được chọn trong giao diện, đặc biệt trước khi đưa truy vấn vào cảnh báo.

## 8. Chọn phép gộp theo ý nghĩa dữ liệu

Vẫn dùng phạm vi ba worker checkout production:

| Phép gộp | Giá trị giả định | Câu hỏi phù hợp |
|---|---:|---|
| `sum` | 14 | Tổng bao nhiêu tác vụ đang chờ trong các hàng đợi riêng? |
| `avg` | 4,67 | Mỗi worker có trung bình bao nhiêu tác vụ chờ? |
| `max` | 8 | Worker đông tác vụ nhất có bao nhiêu? |
| `min` | 2 | Worker ít tác vụ nhất có bao nhiêu? |

Một đường trung bình có thể che một nguồn bất thường. Nếu nhiều worker có hàng đợi bằng 0 và một worker có hàng đợi rất lớn, trung bình không thay thế việc nhìn max hoặc tách theo host.

Ngược lại, cộng các phần trăm sử dụng CPU của nhiều host thường không trả lời câu hỏi “đội máy sử dụng trung bình bao nhiêu phần trăm CPU?”. Ngay cả trung bình đơn giản cũng có thể không phản ánh tỷ lệ theo năng lực khi các host khác số CPU. Cần biết đơn vị và trọng số trước khi diễn giải.

Với count hoặc rate, phép `sum:` đầu biểu thức gộp các nguồn trong nhóm. Nó không tự có nghĩa là “tổng mọi sự kiện trong khoảng thời gian đang xem”. Việc muốn tốc độ hay tổng theo cửa sổ còn liên quan loại metric, modifier và tổng hợp thời gian.

Với latency, trung bình các giá trị trung bình của instance không mặc định bằng latency trung bình theo mọi request. Instance xử lý 10 request và instance xử lý 10.000 request có trọng số khác nhau. Bộ lọc tag đúng là điều kiện cần; mô hình thống kê vẫn phải đúng.

## 9. Phân biệt gộp theo thời gian và gộp theo nguồn

Trong biểu thức:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}.rollup(avg,60)
```

`sum:` mô tả cách gộp các nguồn theo nhóm region. `.rollup(avg,60)` mô tả cách gộp các điểm theo thời gian. Hai phép này không thay thế nhau.

Datadog thực hiện tổng hợp thời gian trong truy vấn, sau đó tổng hợp theo nguồn và nhóm theo cấu trúc truy vấn. Một đường trên biểu đồ không có nghĩa mỗi điểm là một mẫu thô gửi từ ứng dụng. [Cấu trúc truy vấn metric](https://docs.datadoghq.com/metrics/).

Ví dụ một host báo 2, 10 và 3 trong một bucket. Trung bình bucket và cực đại bucket trả lời hai câu hỏi khác nhau:

- Trung bình mô tả mức điển hình trong bucket theo các mẫu có mặt.
- Cực đại giữ giá trị lớn nhất được quan sát trong bucket.

Khi chọn khoảng thời gian dài hơn, Datadog có thể dùng rollup thô hơn để hiển thị. Yêu cầu 60 giây không ép hệ thống vượt giới hạn rollup của truy vấn. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Trong bài thực hành đầu tiên, giữ nguyên time range, loại biểu đồ và rollup khi so sánh bộ lọc. Nếu đồng thời thay khoảng thời gian từ 15 phút sang một tháng, rất khó phân biệt thay đổi do scope hay do độ phân giải.

## 10. Lọc tag không phải lọc giá trị số

Điều kiện trong `{...}` chọn chuỗi theo tag. Nó không phải nơi viết một phép so sánh tùy ý với số đo:

```text
sum:learning.work.queue.depth{env:prod} by {host}
```

Biểu thức này có thể dùng để xem hàng đợi theo host. Để tìm nguồn có giá trị lớn hoặc đặt ngưỡng cảnh báo, dùng khả năng hiển thị, hàm hoặc cấu hình monitor phù hợp sau khi đã chọn đúng metric và scope.

Không đặt một điều kiện như `queue_depth>100` vào ngoặc tag rồi mong Datadog hiểu đó là giá trị hiện tại của metric. Tag `queue_depth:100`, nếu có, cũng chỉ là một nhãn đã được gửi, không phải phép so sánh với điểm đo.

Bộ lọc trong biểu đồ chỉ ảnh hưởng dữ liệu được truy vấn và hiển thị. Nó không gỡ tag tại nguồn, không dừng Agent thu thập và không tự giảm dữ liệu đã được ingest.

## 11. Biến dashboard và phạm vi được chọn

Dashboard có thể khai báo biến template, chẳng hạn biến `env` gắn với khóa tag env và biến `service` gắn với khóa service. Khi các biến đó đã tồn tại, một truy vấn thường có dạng:

```text
sum:learning.work.queue.depth{$env,$service} by {region}
```

Các tên `$env` và `$service` tham chiếu biến dashboard, không phải tên biến môi trường của hệ điều hành. Chúng không hoạt động như một bộ lọc đã được định nghĩa ở mọi nơi chỉ vì bạn gõ dấu `$`.

Template variables có thể áp dụng cho các widget được chọn và có giá trị mặc định. Khi xem hoặc chia sẻ dashboard, kiểm tra các lựa chọn hiện tại cùng time range; hai người nhìn cùng dashboard nhưng chọn scope khác nhau có thể thấy kết quả khác. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Thử cả giá trị cụ thể và lựa chọn rộng như `*`. Tên widget “Production queue” không đủ bảo đảm nó chỉ lấy production nếu biến env hiện đang chọn mọi môi trường.

Khi sao chép truy vấn vào một nơi không có các biến đó, thay chúng bằng bộ lọc tường minh hoặc tạo cấu hình tương ứng. Đọc lại biểu thức hiệu lực thay vì chỉ dựa vào nhãn hiển thị.

## 12. Cùng nền tảng nhưng khác ngữ cảnh truy vấn

Ba thao tác dưới đây không cùng cú pháp hoàn chỉnh:

| Ngữ cảnh | Đầu vào chính |
|---|---|
| Truy vấn timeseries metric | Tên metric, scope, phép gộp, nhóm và hàm |
| Tìm log hoặc trace | Cú pháp tìm kiếm sự kiện và thuộc tính tương ứng |
| Metric monitor | Biểu thức metric kèm cửa sổ đánh giá, phép đánh giá và ngưỡng theo loại monitor |

Ví dụ, bộ lọc log dạng `@http.status_code:500` không tự trở thành tag metric có cùng tên. Muốn lọc metric theo mã trạng thái, phải có tag thích hợp trên metric và dùng tên khóa thực tế của nó.

Datadog có các nhóm cú pháp khác nhau cho metrics và các sản phẩm dựa trên sự kiện. Tra đúng tài liệu cho nơi đang thao tác. [Product-Specific Search](https://docs.datadoghq.com/getting_started/search/product_specific_reference/).

Một biểu đồ hoạt động cũng chưa phải monitor hoàn chỉnh. Khi chuyển sang cảnh báo, còn phải chọn cửa sổ đánh giá, cách tổng hợp trong cửa sổ, nhóm cảnh báo và xử lý dữ liệu thiếu. Giữ bài truy vấn cơ bản tập trung vào dữ liệu đúng trước khi thêm các quyết định đó.

## 13. Điều tra khi truy vấn không có dữ liệu

Bắt đầu bằng một biểu thức đơn giản:

```text
avg:learning.work.queue.depth{*}
```

Sau đó thêm từng điều kiện. Mỗi bước nên trả lời rõ điều gì đã thay đổi.

| Kết quả quan sát | Điều cần xác minh |
|---|---|
| Không có dữ liệu ngay từ scope rộng | Đúng tên metric, organization, time range và nguồn có gửi không |
| Có dữ liệu khi rộng nhưng mất sau `env:prod` | Metric có env không, giá trị là prod hay production |
| Mất sau `service:checkout-api` | Service tag của metric có đúng và có trên giai đoạn đang xem không |
| Có khi dùng tag riêng, mất khi kết hợp | Các tag có cùng tồn tại trên một nguồn không |
| Group theo tag không ra nhóm kỳ vọng | Tag đó có trên metric, có được giữ để truy vấn và có dữ liệu trong scope không |
| Wildcard lấy quá nhiều nguồn | Mẫu giá trị rộng hơn ý định hoặc có service mới |
| Hai widget khác nhau | Query, biến template, time range, rollup, đơn vị và loại hiển thị |
| Biểu đồ trống sau thay đổi quản trị tag | Kiểm tra cấu hình tag queryable của metric |

Một tag đã được gửi vào hệ thống chưa chắc vẫn là tag có thể truy vấn nếu metric có cấu hình Metrics without Limits loại bỏ chiều đó khỏi indexing. Phân biệt tag được ingest với tag được giữ để query; không chỉ sửa biểu thức tìm kiếm. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Không xem No Data là giá trị 0 nếu chưa xác định ý nghĩa của việc thiếu dữ liệu. Nguồn có thể đã dừng gửi, tag có thể thay đổi hoặc bộ lọc có thể loại hết dữ liệu. Mỗi trường hợp dẫn đến quyết định vận hành khác nhau.

Khi cần đối chiếu, ghi một bộ thông tin nhỏ: biểu thức đầy đủ, thời điểm tuyệt đối, organization, các giá trị biến dashboard và một nguồn mẫu đã biết. Thông tin này hữu ích hơn ảnh chụp một đường biểu đồ mà không có scope.

## 14. Bài thực hành đọc và sửa truy vấn

Dùng bộ dữ liệu giả định ở mục 4 hoặc một metric lab có cấu trúc tag tương tự.

### Bài 1: Chọn đúng môi trường

Viết truy vấn lấy tổng độ dài hàng đợi checkout trong production.

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api}
```

Kết quả theo bảng là 14.

### Bài 2: So sánh region

Giữ scope trên, tách theo region.

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api} by {region}
```

Kết quả là us-east-1 bằng 12 và eu-west-1 bằng 2.

### Bài 3: Chọn hai môi trường đúng ý định

Sửa ý định “production hoặc staging” bằng `IN`:

```text
sum:learning.work.queue.depth{env IN (prod,staging) AND service:checkout-api} by {env}
```

Kết quả là prod bằng 14 và staging bằng 10.

### Bài 4: Bỏ một region

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api AND NOT region:eu-west-1}
```

Kết quả còn 12.

### Bài 5: Tìm nguồn lớn nhất

```text
max:learning.work.queue.depth{env:prod AND service:checkout-api}
```

Kết quả bằng 8, nhưng không giữ tên host trong đầu ra. Để biết nguồn nào có giá trị đó, chia theo host và so sánh các nhóm hoặc dùng cách hiển thị phù hợp.

Sau mỗi bài, diễn giải bằng một câu gồm đại lượng, scope, phép gộp và nhóm. Nếu không diễn giải được, chưa nên dùng biểu thức làm nền tảng cho monitor quan trọng.

## 15. Câu hỏi tự kiểm tra

- `sum:` và `.rollup(sum,60)` khác nhau ở chiều tổng hợp nào?
- Dấu phẩy giữa hai điều kiện tag dương diễn đạt AND hay OR?
- Vì sao `by {region}` không thay thế `region:us-east-1`?
- Một truy vấn có tag env và service riêng lẻ đều ra dữ liệu nhưng kết hợp lại trống có thể có nguyên nhân gì?
- Vì sao tổng độ dài các hàng đợi độc lập có ý nghĩa, còn tổng nhiều bản sao cùng báo một hàng đợi có thể sai?
- Wildcard có thể làm scope tự mở rộng khi hệ thống thêm service mới như thế nào?
- Vì sao No Data không tự chứng minh hệ thống không có tác vụ chờ?
- Khi một tag tồn tại trong log nhưng không lọc được metric, cần kiểm tra điều gì?
- Trước khi chia sẻ một dashboard, cần ghi lại những lựa chọn nào để người khác thấy cùng phạm vi?

Một truy vấn có thể tin cậy cần được đọc thành câu hỏi vận hành rõ ràng và được kiểm chứng bằng một phạm vi nhỏ đã biết trước. Sau đó mới mở rộng scope, thêm nhóm và đưa kết quả vào dashboard hoặc cảnh báo.