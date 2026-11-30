# Namespace, tags, sample rate và cơ chế gom dữ liệu tại client

Khi ứng dụng phát custom metrics, thư viện client có thể thêm prefix tên, gắn tags, lấy mẫu, giữ bộ đệm và gom dữ liệu trước khi gửi. Những cơ chế này giúp tổ chức dữ liệu và kiểm soát overhead, nhưng chúng cũng thay đổi thời điểm gửi, lượng quan sát và thông tin còn giữ lại.

Để đọc đúng kết quả trong Datadog, cần phân biệt ba việc thường bị gọi chung là “gom dữ liệu”: đóng nhiều thông điệp vào một gói, tổng hợp các giá trị cùng ngữ cảnh và lấy mẫu bỏ bớt quan sát. Chúng giải quyết các bài toán khác nhau và không có cùng ảnh hưởng lên độ chính xác.

Bài học dùng các ví dụ DogStatsD và custom metrics. Khả năng, tên tùy chọn cùng giá trị mặc định phụ thuộc thư viện, phiên bản và phương thức truyền. Các đoạn mã giả mô tả ý nghĩa, không thay cho API của một thư viện cụ thể.

## 1. Đường đi có thể đã xử lý dữ liệu ở client

```mermaid
flowchart LR
    O[Phép đo trong ứng dụng] --> N[Thêm namespace và tags]
    N --> S[Lấy mẫu nếu được cấu hình]
    S --> A[Tổng hợp ở client nếu được hỗ trợ]
    A --> B[Buffer và đóng gói]
    B --> G[DogStatsD của Agent]
    G --> D[Datadog]
```

Thứ tự thực tế và những bước được hỗ trợ có thể khác theo thư viện. Sơ đồ giúp đặt câu hỏi: dữ liệu đã bị đổi hoặc loại ở bước nào trước khi Agent nhìn thấy?

Một lần gọi hàm metric không nhất thiết tạo ngay một gói mạng. Nó có thể được giữ lại cho đến thời điểm flush hoặc được loại theo chính sách lấy mẫu.

## 2. Namespace: tổ chức tên metric

### 2.1. Namespace thường là prefix tên

Giả sử client có namespace `commerce`, còn lời gọi phát metric dùng tên `checkout.completed`. Tên cuối có thể là:

```text
commerce.checkout.completed
```

Cách nối chính xác phụ thuộc client. Cần kiểm tra tên thực tế để tránh gắn prefix hai lần:

```text
commerce.commerce.checkout.completed
```

Namespace tạo một vùng tên ổn định theo sản phẩm hoặc miền chức năng. Nó không tạo một ranh giới tài khoản hoặc quyền truy cập trong Datadog.

### 2.2. Namespace metric khác Kubernetes namespace

Trong bài, namespace mô tả tổ chức tên metric. Kubernetes namespace là phạm vi tài nguyên của cluster, thường xuất hiện qua metadata/tag tương ứng khi được thu thập.

Đặt prefix metric là `commerce` không đưa ứng dụng vào namespace Kubernetes `commerce`, cũng không tự thêm tag namespace triển khai.

### 2.3. Giữ các giá trị biến động ở ngữ cảnh phù hợp

Một thiết kế có thể là:

```text
Metric name: commerce.checkout.completed
Tags:
  env:prod
  service:checkout-api
  region:ap-southeast-1
```

Nếu mỗi môi trường có một tên khác như `prod.commerce...` và `test.commerce...`, việc tái sử dụng truy vấn có thể khó hơn. Tổ chức có thể có lý do riêng cho prefix, nhưng phải chọn một quy ước rõ.

Không đưa request ID, customer ID hoặc timestamp vào namespace. Những giá trị đó làm danh tính metric tăng liên tục và không phù hợp mục đích phân nhóm thông thường.

### 2.4. Ghi rõ tên đầu vào và tên cuối

Trong hợp đồng metric, nên ghi cả tên mà mã ứng dụng gọi và tên mà người dùng truy vấn nếu client thêm prefix. Điều này giúp tránh tìm sai tên hoặc tạo hai chuẩn ở các service khác nhau.

## 3. Tags: ngữ cảnh nền và ngữ cảnh từng phép đo

Client có thể hỗ trợ tags dùng chung và tags truyền ở từng lần gọi.

Ví dụ:

```text
Tags nền:
  env:prod
  service:checkout-api

Tags của phép đo:
  outcome:success
```

Kết quả mong muốn có đủ ba chiều. Cần biết client ghép, thay thế hoặc xử lý trùng tag như thế nào, thay vì đoán từ chữ “default”.

### 3.1. Chọn nguồn chuẩn cho danh tính

Các chiều service, môi trường và phiên bản nên thống nhất với instrumentation cùng đường thu thập khác. Nếu Agent nói `env:prod` nhưng client gắn `env:lab`, dữ liệu có thể có ngữ cảnh mâu thuẫn theo cách tuyến xử lý.

Không dùng nhiều lớp gán tag khác nhau để che một nguồn sai. Xác định nơi có trách nhiệm cấp giá trị chuẩn và kiểm tra dữ liệu cuối cùng.

### 3.2. Tránh sửa một danh sách tag dùng chung ngoài ý muốn

Trong ứng dụng đa luồng hoặc bất đồng bộ, một danh sách tag mutable dùng chung có thể bị thêm giá trị của request trước rồi dùng lại cho request sau.

Ý tưởng an toàn hơn ở mức thiết kế:

```text
base_tags = ngữ cảnh ổn định, không sửa trong quá trình xử lý
measurement_tags = bản sao hoặc cấu trúc riêng cho phép đo
measurement_tags += những chiều hữu hạn cần cho phép đo
```

Cách thực hiện tùy ngôn ngữ và thư viện. Mục tiêu là mỗi phép đo có ngữ cảnh đúng, không bị rò giữa các công việc.

### 3.3. Thứ tự và chuẩn hóa tags

Tags về mặt ý nghĩa là các chiều phân loại, không phải một chuỗi có thứ tự nghiệp vụ. Một client có thể chuẩn hóa hoặc dùng một khóa nội bộ để gom các phép đo cùng ngữ cảnh.

Giữ cách cung cấp nhất quán và dùng khả năng thư viện thay vì tự tạo nhiều cách biểu diễn cho cùng một tập. Điều này giúp giảm những nhóm buffer không cần thiết và dễ kiểm chứng hơn.

### 3.4. Cardinality còn ảnh hưởng bộ nhớ client

Nếu client giữ trạng thái tổng hợp theo tên/loại/tags, mỗi tổ hợp mới có thể cần một mục riêng trong bộ nhớ. Request ID mới mỗi lần gọi có thể làm tăng cả số chuỗi ở cuối lẫn số nhóm phải quản lý ở đầu.

Không chỉ xem lượng byte mạng. Theo dõi tài nguyên ứng dụng, hàng đợi và dữ liệu bị bỏ nếu thư viện cung cấp thông tin đó.

## 4. Ba cơ chế tối ưu cần tách riêng

| Cơ chế | Làm gì? | Điều giữ nguyên hoặc thay đổi |
| --- | --- | --- |
| Buffer/đóng gói | Giữ rồi ghép nhiều thông điệp vào một lần gửi | Có thể giữ mọi giá trị nhưng làm trễ thời điểm gửi |
| Tổng hợp ở client | Gộp nhiều phép đo cùng ngữ cảnh theo kiểu metric | Giảm chi tiết tùy phép tổng hợp |
| Lấy mẫu | Chọn chỉ một phần quan sát để gửi | Làm tập quan sát không còn đầy đủ; cần ngữ nghĩa bù phù hợp |

Một client có thể dùng cả ba. “Bật buffering” không có nghĩa tự bật sampling, và “gửi ít gói hơn” không có nghĩa số chuỗi metric đã giảm.

## 5. Buffer và đóng nhiều thông điệp vào gói

### 5.1. Mục đích

Một ứng dụng có thể phát nhiều metric trong thời gian ngắn. Gửi riêng từng thông điệp tạo nhiều thao tác mạng. Buffering giữ dữ liệu trong một khoảng hoặc đến một giới hạn rồi flush.

Với giao thức và client hỗ trợ, một gói có thể chứa nhiều thông điệp riêng. Từng thông điệp vẫn giữ tên, giá trị và tag của nó; đây chưa phải phép tính trung bình hay lấy mẫu.

### 5.2. Các giới hạn cần biết

- Buffer tối đa bao nhiêu và khi đầy làm gì?
- Có background thread hoặc vòng sự kiện gửi không?
- Flush theo thời gian, kích thước hay cả hai?
- Kích thước gói tối đa được client, Agent và phương tiện truyền hỗ trợ là gì?
- Lỗi gửi có được phản ánh hoặc retry không?
- Khi tiến trình kết thúc, dữ liệu đang chờ được xử lý thế nào?

Với UDP, gói quá lớn có thể liên quan đến giới hạn datagram hoặc phân mảnh trên đường truyền. Không lấy kích thước lý thuyết tối đa làm mục tiêu đóng gói. Dùng cấu hình phù hợp với client, Agent và môi trường mạng.

Unix domain socket hoặc phương thức khác có đặc điểm riêng về giới hạn và backpressure. Cùng từ buffer không bảo đảm cùng hành vi ở mọi phương tiện.

### 5.3. Buffering tạo độ trễ

Độ trễ dữ liệu có thể gồm:

```text
Chờ flush ở client
  + chờ xử lý/gom ở Agent
  + chờ gửi và xử lý phía nền tảng
```

Nếu monitor cần phát hiện nhanh, cần tính cả độ trễ này. Giảm flush interval có thể làm dữ liệu đi sớm hơn nhưng tăng số lần gửi; không tối ưu một phía mà bỏ qua overhead.

### 5.4. Flush khi kết thúc không phải xác nhận đầu cuối

Với job ngắn, cần dùng cơ chế flush/close đúng của thư viện trước khi thoát trong giới hạn phù hợp. Nếu không, ứng dụng có thể kết thúc khi bộ đệm chưa được gửi.

Ngay cả khi flush trả về, mức bảo đảm phụ thuộc thư viện và giao thức. Nó không tự chứng minh Datadog đã lưu và truy vấn được mọi metric.

## 6. Tổng hợp dữ liệu ở client

### 6.1. Counter: gộp các phần tăng thêm

Nếu cùng một counter và cùng ngữ cảnh có các phần tăng:

```text
1 + 1 + 2 = 4
```

Một client hỗ trợ tổng hợp có thể gửi phần tăng tổng là 4 trong khoảng tương ứng thay vì ba thông điệp riêng. Điều này cần giữ đúng ngữ nghĩa counter, không gửi nhầm tổng tích lũy từ lúc khởi động như một phần tăng mới.

Agent còn có chu kỳ xử lý và cách chuẩn hóa count/rate. Một điểm trên biểu đồ có thể khác con số gói vừa gửi do những bước phía sau.

### 6.2. Gauge: nhiều lần cập nhật có thể còn giá trị cuối

Giả sử gauge được cập nhật:

```text
5 → 8 → 3
```

Nếu client tổng hợp gauge theo giá trị cuối trong khoảng, dữ liệu gửi có thể chỉ là 3. Đỉnh 8 không còn là một quan sát riêng để nền tảng khôi phục.

Điều này phù hợp nếu câu hỏi là trạng thái cuối của khoảng theo thiết kế. Nếu cần thấy đỉnh hoặc phân bố của các trạng thái, phải chọn nguồn/loại/phép tổng hợp phù hợp, không tự coi giá trị cuối là max.

### 6.3. Histogram/distribution không thể thay bằng một mean tùy ý

Với các giá trị 10, 10 và 1000 ms, gửi duy nhất trung bình 340 ms làm mất hình dạng phân bố. Một p95 tính từ một điểm 340 ms không đại diện ba quan sát gốc.

Nếu client hỗ trợ đóng gói nhiều giá trị hoặc tổng hợp bằng cấu trúc phân bố tương thích, dùng đúng cơ chế đó. Không tự thay mọi quan sát bằng mean rồi gửi như thể vẫn giữ được percentile.

### 6.4. Tổng hợp cần cùng ngữ cảnh

Không gộp success và error nếu tag outcome là chiều cần phân tích. Không gộp giây và mili giây hoặc hai đại lượng khác nghĩa chỉ vì dùng cùng kiểu dữ liệu.

Khóa nhóm của client thường liên quan đến tên, kiểu và tags theo cách thư viện triển khai. Cần hiểu tác động trước khi thay cấu hình tổng hợp.

## 7. Sample rate: chỉ gửi một phần quan sát

### 7.1. Ý nghĩa xác suất

Sample rate `p = 0,1` có thể có nghĩa mỗi quan sát được giữ với xác suất 10% trong một cơ chế lấy mẫu được hỗ trợ.

Với counter DogStatsD, thông điệp được giữ có thể khai báo tỷ lệ:

```text
commerce.checkout.completed:1|c|@0.1|#env:lab,service:checkout-api
```

Thông điệp này chỉ hợp lý khi nguồn/client thực sự đã áp dụng cơ chế lấy mẫu tương ứng. Agent dùng thông tin tỷ lệ theo ngữ nghĩa được hỗ trợ để bù cho phần counter được giữ.

**Không gửi mọi sự kiện với `@0.1` rồi kỳ vọng Agent tự chọn chỉ 10%.** Làm vậy có thể khiến số đếm bị bù sai và tăng cao hơn thực tế.

### 7.2. Mã giả cho lấy mẫu counter

```text
p = 0.1

for each completed_checkout:
    if random_number_in_0_to_1 < p:
        send counter increment 1
        declare sample rate p in the supported protocol
```

Một thư viện có thể tự thực hiện cả quyết định giữ và việc khai báo tỷ lệ khi truyền tham số sample rate. Nếu vậy, không lấy mẫu hoặc nhân bù thêm lần nữa ở mã ứng dụng nếu chưa có thiết kế rõ.

### 7.3. Không bù hai lần

Với `p = 0,1`, một phần tăng 1 được giữ có trọng số ước lượng tương ứng với nhiều sự kiện. Nếu ứng dụng đã tự nhân thành 10 rồi còn khai báo `@0.1`, đường xử lý có thể tiếp tục bù và tạo kết quả sai.

Chọn một cơ chế nhất quán, hiểu ai bỏ mẫu và ai áp dụng trọng số. Kiểm tra cấu hình mặc định của client cùng tham số của từng lời gọi.

### 7.4. Không mặc định áp dụng cho mọi loại metric

Ví dụ trên dùng counter. Khả năng lấy mẫu, khai báo sample rate và cách xử lý của histogram, timer, gauge hoặc distribution phụ thuộc client/Agent và loại dữ liệu.

Không suy rằng bỏ 90% gauge rồi nhân giá trị còn lại lên 10 sẽ khôi phục trạng thái thật. Gauge không phải số sự kiện độc lập theo cùng nghĩa đó.

Với phân bố, việc chọn quan sát và trọng số ảnh hưởng percentile cùng count. Chỉ dùng cơ chế được hỗ trợ, không tự áp công thức counter cho mọi loại.

## 8. Lấy mẫu tạo sai số và khoảng mù

### 8.1. Đúng theo kỳ vọng khác đúng tuyệt đối từng khoảng

Nếu có `N = 1000` sự kiện và giữ độc lập với `p = 0,1`, số được giữ kỳ vọng là 100. Lần thử thực tế có thể là 91, 104 hoặc giá trị khác.

Ước lượng đơn giản cho counter là:

```text
estimated_count = retained_count / p
```

Giữ 91 sự kiện cho ước lượng 910, không tự bằng 1000. Trong mô hình lấy mẫu độc lập này, ước lượng có thể không lệch về kỳ vọng nhưng vẫn có dao động ở mỗi khoảng.

Đường truyền mất gói ngoài cơ chế lấy mẫu không tự được giải thích bằng sample rate đã khai báo. Đó là một nguồn mất dữ liệu khác cần được theo dõi.

### 8.2. Sự kiện hiếm rất dễ không có mẫu

Nếu chỉ có một lỗi và `p = 0,1`, xác suất không giữ lỗi đó là 90% trong mô hình lấy mẫu độc lập. Một biểu đồ không có lỗi ở khoảng này không chứng minh không có lỗi thực.

Cân nhắc nhu cầu phát hiện lỗi hiếm trước khi giảm mẫu. Một metric khối lượng lớn và một metric sự cố hiếm có thể cần chính sách khác nhau, nếu thư viện và thiết kế hỗ trợ.

### 8.3. Tỷ lệ cũng cần xem cách lấy mẫu

Nếu success và error có sample rate khác nhau, phải hiểu việc bù có được thực hiện đúng ở cả hai nhóm không. Tử số và mẫu số từ hai tập lựa chọn khác nhau có thể tạo tỷ lệ sai nếu xử lý như số đếm thô.

Lấy mẫu có chủ đích ưu tiên lỗi, một nhóm người dùng hoặc một loại request không tự là mẫu đại diện cho toàn traffic. Quy tắc chọn và ngữ nghĩa trọng số cần được ghi rõ.

### 8.4. Cửa sổ nhỏ có thể dao động mạnh

Một tỷ lệ lấy mẫu chấp nhận được cho báo cáo dài có thể tạo dữ liệu rất thưa ở cửa sổ cảnh báo ngắn. Cần thử bằng traffic đại diện và xem cả lưu lượng cùng độ ổn định, không chỉ một trung bình dài ngày.

## 9. Khi sampling và tổng hợp cùng hoạt động

Hai thứ tự sau không nhất thiết có cùng đặc điểm:

```text
Lấy mẫu từng sự kiện → gộp phần được giữ → gửi
```

```text
Gộp tất cả sự kiện → chọn giữ/bỏ cả nhóm → gửi
```

Chọn cả một nhóm lớn hoặc bỏ cả nhóm tạo kiểu dao động khác chọn độc lập từng sự kiện. Một lỗi ở gói cũng có thể làm mất nhiều thông điệp cùng lúc.

Nếu nhiều phần tăng được gộp nhưng có sample rate khác nhau, không đặt tùy ý một tỷ lệ duy nhất cho tổng mà chưa tính đúng trọng số. Dùng cơ chế của thư viện được thiết kế cho việc đó và kiểm chứng hành vi.

Cần ghi lại:

- Sampling diễn ra ở cấp sự kiện, lời gọi hay nhóm nào.
- Client có tự bù hoặc chỉ khai báo tỷ lệ.
- Tổng hợp theo khóa nào.
- Flush interval và giới hạn buffer.
- Những loại metric được áp dụng.

## 10. Một hợp đồng cấu hình client có thể xem xét

Ví dụ sau mô tả ý định, không phải schema của một thư viện cụ thể:

```yaml
client_intent:
  namespace: commerce
  base_tags:
    - env:lab
    - service:checkout-api
  transport: approved_dogstatsd_transport
  batching:
    enabled: true
    bounded_buffer: true
  aggregation:
    counters: use_supported_increment_aggregation
    gauges: document_last_value_behavior
  sampling:
    completed_checkout_counter: 1.0
  lifecycle:
    flush_before_short_job_exit: true
    bounded_shutdown_wait: true
```

Ở lần instrument đầu, giữ tập dữ liệu nhỏ và sampling đầy đủ giúp kiểm tra hợp đồng dễ hơn. Khi đã có baseline overhead và dữ liệu, mới đánh giá thay đổi từng cơ chế theo mục tiêu cụ thể.

Không chép các tên khóa khái niệm này vào file Agent hoặc ứng dụng mà chưa chuyển sang tùy chọn thật của thư viện đang dùng.

## 11. Kiểm chứng bằng một phép thử hữu hạn

### Lượt A: không sampling

Tạo một số sự kiện đã biết với cùng metric và tags. Kiểm tra logic nguồn, client flush, Agent và dữ liệu mới trong Datadog.

Với counter qua DogStatsD, metric có thể được biểu diễn ở dạng rate; dùng count/rate và cửa sổ phù hợp khi so số lượng. Không so một điểm mỗi giây trực tiếp với tổng sự kiện của cả phút.

### Lượt B: bật đóng gói

Giữ nguyên dữ liệu logic, thay một cấu hình batching nếu hỗ trợ. Kỳ vọng số thao tác/gói gửi có thể giảm, nhưng ý nghĩa và tag của metric không đổi. Xác nhận độ trễ, lỗi và dữ liệu bị bỏ.

### Lượt C: bật tổng hợp phù hợp

Với counter, so phần tăng tổng theo khoảng. Với gauge, tạo chuỗi 5, 8, 3 và kiểm tra hành vi được client mô tả. Không kỳ vọng mọi lần cập nhật còn nguyên nếu tổng hợp chỉ giữ cuối.

### Lượt D: thử sampling counter

Tạo một tập sự kiện đủ cho việc quan sát sai số, dùng cơ chế sampling được hỗ trợ và biết tỷ lệ. Lặp một số lượt hữu hạn nếu cần để thấy dao động, không coi một lần khác kỳ vọng là bằng chứng duy nhất của lỗi.

### Lượt E: thử vòng đời ngắn

Phát một nhóm nhỏ rồi kết thúc bằng cơ chế flush/close được hỗ trợ. Đối chiếu với trường hợp thoát không đúng vòng đời trong lab nếu được phép. Ghi rõ phần nào là bằng chứng gửi cục bộ và phần nào đã thấy ở Datadog.

### Bảng ghi kết quả

| Mục | Cần ghi |
| --- | --- |
| Tên cuối | Namespace đã được nối ra sao |
| Tags | Ngữ cảnh nền và từng lời gọi |
| Kiểu metric | Counter/gauge/phân bố và hợp đồng |
| Cấu hình client | Sampling, aggregation, batching, flush |
| Đầu vào | Số sự kiện hoặc giá trị nguồn đã biết |
| Kết quả | Giá trị truy vấn, cửa sổ và phép tổng hợp |
| Giới hạn | Mất gói, dữ liệu muộn, buffer hoặc thông tin chưa xác nhận |

## 12. Hiệu năng, chi phí và độ tin cậy

### 12.1. Gửi ít gói không tự giảm số chuỗi

Batching có thể giảm syscall và overhead mạng, nhưng nếu vẫn có cùng tên cùng tổ hợp tag, số chuỗi nguồn không tự giảm.

Sampling giảm số quan sát được gửi, nhưng không chắc giảm cardinality nếu mỗi quan sát được giữ vẫn mang một định danh mới. Tối ưu chi phí cần nhìn số chuỗi, loại dữ liệu và cách ghi nhận sử dụng thực tế.

### 12.2. Bộ đệm lớn không phải luôn tốt hơn

Nó có thể giữ nhiều dữ liệu khi đầu ra chậm, nhưng dùng thêm bộ nhớ và tăng lượng có thể mất khi tiến trình dừng. Cần giới hạn cùng hành vi khi đầy.

Theo dõi thông tin lỗi gửi, hàng đợi, dữ liệu bị bỏ và tài nguyên ứng dụng nếu client hỗ trợ. Đừng để instrumentation trở thành nguồn áp lực không được quan sát.

### 12.3. Vòng đời tiến trình quan trọng

Ứng dụng đa tiến trình, fork hoặc worker ngắn có thể có yêu cầu khởi tạo client riêng theo thư viện. Thread gửi và socket không nên được chia sẻ ngoài mô hình được hỗ trợ chỉ vì một biến global dễ dùng.

Tài liệu vận hành cần ghi khi nào khởi tạo, khi nào flush và ai đóng client. Có giới hạn chờ khi shutdown để telemetry không giữ ứng dụng vô hạn.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Prefix được thêm ở cả client lẫn tên lời gọi | Tên metric lặp hoặc khó tìm | Ghi tên đầu vào và tên cuối |
| Base tags bị sửa theo request | Ngữ cảnh rò giữa các phép đo | Dùng cấu trúc riêng/không sửa dữ liệu nền theo thiết kế |
| Gọi buffering là sampling | Đánh giá sai mất dữ liệu | Tách ba cơ chế và kiểm tra cấu hình |
| Gửi mọi counter với sample rate nhỏ | Số đếm có thể bị bù quá mức | Thực sự lấy mẫu bằng cơ chế hỗ trợ |
| Tự nhân giá trị rồi còn khai báo sample rate | Bù hai lần | Xác định một nơi chịu trách nhiệm trọng số |
| Áp công thức counter cho gauge | Giá trị trạng thái bị phóng đại | Hiểu ngữ nghĩa từng loại |
| Gửi mean thay toàn bộ phân bố | Mất phần đuôi và percentile | Dùng cấu trúc phân bố/packing được hỗ trợ |
| Job thoát trước flush | Dữ liệu trong bộ đệm bị mất | Quản lý vòng đời client |
| Buffer hoặc nhóm tổng hợp không giới hạn | Tăng bộ nhớ hoặc dữ liệu bị bỏ | Giới hạn và theo dõi overhead |
| Tag mới cho từng quan sát | Tăng cardinality ở client và nền tảng | Giữ chiều ổn định, chi tiết ở logs/traces |

## 14. Bài thực hành thiết kế cấu hình client

Chọn một metric đếm và một gauge trong môi trường học:

1. Xác định tên metric cuối cùng sau namespace.
2. Phân loại tags nền và tags của từng phép đo.
3. Đọc khả năng thực tế của thư viện về batching, aggregation và sampling.
4. Viết hợp đồng cho từng cơ chế sẽ dùng.
5. Thực hiện một lượt không sampling để xác nhận đường đi.
6. Bật từng thay đổi riêng và ghi kết quả.
7. Giải thích sai số khi lấy mẫu counter, gồm tình huống sự kiện hiếm.
8. Mô tả dữ liệu có thể mất khi giữ giá trị cuối của gauge.
9. Kiểm tra vòng đời flush/close của một job ngắn.
10. Đánh giá số chuỗi và overhead thay vì chỉ đếm gói mạng.

Người học hoàn thành bài khi giải thích được dữ liệu thay đổi ở đâu từ lời gọi ứng dụng đến metric truy vấn trong Datadog. Namespace và tags tạo ngữ cảnh; batching giảm số thao tác gửi; aggregation rút gọn theo loại; sampling chọn bớt quan sát với giới hạn thống kê. Chọn đúng từng cơ chế giúp custom metrics giữ được nghĩa trong khi overhead được kiểm soát.