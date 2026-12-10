# Quan sát thành phần và toàn hệ thống để tìm hiệu ứng lan truyền

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), quan sát hệ thống giúp trả lời hai câu hỏi: một thành phần đang gặp vấn đề gì và vấn đề đó ảnh hưởng đến hành trình người dùng đến mức nào? Chỉ theo dõi trạng thái từng dịch vụ sẽ bỏ sót những sự cố mà mọi thành phần vẫn báo hoạt động nhưng toàn bộ giao dịch bị chậm, dữ liệu không hoàn tất hoặc hàng đợi tăng liên tục.

Bài học này trình bày cách kết hợp metric, log, trace và sự kiện để quan sát ở cả cấp thành phần lẫn cấp toàn hệ thống. Trọng tâm là phát hiện hiệu ứng lan truyền (cascading failure), tức một lỗi hoặc tình trạng quá tải ban đầu khiến các thành phần phụ thuộc lần lượt suy giảm, làm phạm vi và mức độ sự cố tăng lên. Những kỹ thuật này hỗ trợ chạy kiểm thử dài hạn, fault injection, failover và xác minh khôi phục theo RTO/RPO.

Sau bài học, bạn có thể:

- Chọn tín hiệu quan sát phù hợp cho từng dịch vụ và hành trình đầu cuối.
- Lần theo quan hệ nhân quả giữa độ trễ, lỗi, quá tải và sự tích tụ công việc.
- Kết hợp metric, log, trace và sự kiện bằng mã tương quan.
- Nhận biết dấu hiệu retry amplification, queue backlog, resource exhaustion và lỗi lan qua phụ thuộc.
- Thiết kế phép thử có kiểm soát và thu thập bằng chứng trước, trong và sau sự cố.
- Đánh giá failover, phục hồi và SLO bằng kết quả nghiệp vụ cùng dữ liệu quan sát.

## 1. Quan sát ở hai cấp độ

Quan sát độ tin cậy cần có hai góc nhìn bổ sung cho nhau.

**Cấp thành phần** cho biết một dịch vụ hoặc tài nguyên đang hoạt động ra sao. Ví dụ: API đặt hàng có tỷ lệ lỗi bao nhiêu, thời gian truy vấn cơ sở dữ liệu tăng thế nào, worker xử lý được bao nhiêu thông điệp mỗi phút, hay pool kết nối còn bao nhiêu chỗ trống.

**Cấp toàn hệ thống** cho biết người dùng có hoàn tất được mục tiêu hay không. Ví dụ: tỷ lệ đơn hàng được tạo và tra cứu thành công, thời gian từ lúc xác nhận giỏ đến khi có mã đơn, số giao dịch bị thiếu hoặc trùng, và độ trễ từ lúc phát sinh sự kiện đến khi kết quả có thể sử dụng.

Hai cấp này phải được liên kết. Một API có thể trả mã thành công nhưng công việc nền bị kẹt; dashboard thành phần vẫn xanh trong khi hành trình người dùng chưa hoàn tất. Ngược lại, một dịch vụ hỗ trợ có thể báo lỗi nhưng hệ thống vẫn bảo vệ được chức năng cốt lõi nhờ chế độ suy giảm có kiểm soát.

| Góc nhìn | Câu hỏi chính | Ví dụ tín hiệu |
|---|---|---|
| Thành phần | Thành phần có đang xử lý đúng tải và đúng thời hạn không? | Tỷ lệ lỗi API, p95 latency, CPU, bộ nhớ, kết nối, số worker bận |
| Phụ thuộc | Thành phần đang chờ hoặc bị ảnh hưởng bởi dịch vụ nào? | Timeout theo đích gọi, lỗi kết nối, thời gian chờ, trạng thái circuit breaker |
| Luồng dữ liệu | Công việc và dữ liệu có đi đến đích đầy đủ không? | Queue lag, tuổi thông điệp lâu nhất, số lần thử lại, bản ghi sai lệch |
| Toàn hệ thống | Người dùng có hoàn tất mục tiêu không? | Tỷ lệ hoàn tất hành trình, thời gian đầu cuối, giao dịch thiếu hoặc trùng |
| Phục hồi | Dịch vụ và dữ liệu đã trở lại trạng thái chấp nhận được chưa? | Thời gian khôi phục, replica lag, dữ liệu mất, backlog còn lại |

Khi thiết kế dashboard, hãy đặt chỉ số hành trình ở vị trí dễ thấy và cung cấp đường đi để mở rộng sang các dịch vụ liên quan. Điều này giúp người trực vận hành phát hiện tác động trước, sau đó lần theo nguyên nhân mà không phải tự ghép nhiều bảng số liệu rời rạc.

## 2. Chọn tín hiệu: metric, log, trace và sự kiện

Không một loại dữ liệu quan sát nào trả lời được mọi câu hỏi. Hãy kết hợp các loại sau.

### 2.1 Metric — xu hướng và mức độ

Metric là số liệu được thu thập theo thời gian, thích hợp để theo dõi xu hướng, so sánh với ngưỡng và phát hiện bất thường. Với mỗi thành phần, có thể bắt đầu từ bốn nhóm tín hiệu:

- **Traffic (lưu lượng):** số yêu cầu, giao dịch hoặc thông điệp trong một đơn vị thời gian.
- **Errors (lỗi):** số lượng và tỷ lệ yêu cầu thất bại, timeout, retry hoặc kết quả không hợp lệ.
- **Duration (thời gian xử lý):** độ trễ trung vị và các phân vị như p95, p99.
- **Saturation (mức bão hòa):** mức sử dụng hoặc phần tài nguyên còn lại như CPU, bộ nhớ, thread, connection pool, dung lượng đĩa và hàng đợi.

Với tài nguyên hạ tầng, cách nhìn USE cũng hữu ích: mức sử dụng (Utilization), mức bão hòa (Saturation) và lỗi (Errors). Với API, có thể dùng RED: tốc độ yêu cầu (Rate), tỷ lệ lỗi (Errors) và thời lượng (Duration). Đây là các khung gợi ý để không bỏ sót tín hiệu; cần chọn chỉ số theo bản chất của từng thành phần.

| Thành phần | Metric nên quan sát | Dấu hiệu cần chú ý |
|---|---|---|
| API hoặc gateway | request rate, error rate, p95/p99, số request đang chạy | Độ trễ tăng dù lưu lượng không đổi; lỗi tập trung ở một route |
| Cơ sở dữ liệu | query latency, connection usage, lock wait, replication lag, disk I/O | Kết nối gần cạn, lock wait tăng, replica tụt xa |
| Worker | số worker hoạt động, thời gian xử lý, retry, số tác vụ hoàn tất | Worker bận tối đa nhưng throughput giảm |
| Message broker | queue depth, oldest message age, publish/consume rate, redelivery | Hàng đợi tăng liên tục hoặc thông điệp cũ không được xử lý |
| Dịch vụ bên ngoài | latency, timeout, mã lỗi theo nhà cung cấp | Một nhà cung cấp chậm kéo dài hoặc lỗi theo từng vùng |
| Hệ thống tổng thể | tỷ lệ hoàn tất hành trình, độ trễ đầu cuối, giao dịch chưa đối soát | Thành phần riêng lẻ có vẻ bình thường nhưng kết quả người dùng suy giảm |

Không chỉ nhìn giá trị trung bình. Trung bình có thể che khuất một nhóm yêu cầu rất chậm. Dùng phân vị để hiểu phần đuôi độ trễ, đồng thời xem số lượng mẫu để tránh kết luận từ một nhóm dữ liệu quá nhỏ.

### 2.2 Log — sự kiện và ngữ cảnh

Log ghi lại điều đã xảy ra tại một thời điểm. Log hữu ích khi cần biết một yêu cầu bị từ chối vì lý do gì, retry ở lần thứ mấy, hay worker chuyển trạng thái như thế nào.

Log vận hành nên có cấu trúc nhất quán, tối thiểu gồm:

- thời điểm và mức độ nghiêm trọng;
- tên dịch vụ, môi trường và phiên bản;
- tên thao tác hoặc loại sự kiện;
- trace ID, span ID hoặc request ID để nối các bản ghi liên quan;
- kết quả, loại lỗi, thời gian xử lý và số lần thử lại;
- thông tin phụ thuộc liên quan khi lỗi xảy ra.

Ví dụ log có cấu trúc đã lược bỏ dữ liệu nhạy cảm:

```json
{
  "timestamp": "2026-12-10T02:15:30Z",
  "level": "error",
  "service": "order-api",
  "operation": "authorize-payment",
  "trace_id": "trace-example-81",
  "request_id": "request-example-24",
  "dependency": "payment-provider",
  "duration_ms": 2400,
  "error_type": "timeout",
  "retry_attempt": 2
}
```

Không ghi mật khẩu, token, thông tin thanh toán đầy đủ hoặc dữ liệu cá nhân không cần thiết vào log. Dùng mã định danh giả lập hoặc đã được che khi tạo dữ liệu kiểm thử. Log cần đủ ngữ cảnh để điều tra nhưng không làm phát sinh rủi ro bảo mật hay chi phí lưu trữ không kiểm soát.

### 2.3 Trace — đường đi của một giao dịch

Trace cho thấy một yêu cầu đi qua những thành phần nào và mỗi bước mất bao lâu. Mỗi đoạn xử lý (span) có thể biểu diễn một lời gọi API, truy vấn cơ sở dữ liệu, thao tác hàng đợi hoặc lời gọi dịch vụ ngoài.

Ví dụ, một trace đặt hàng có thể cho thấy:

1. Gateway nhận yêu cầu trong 20 ms.
2. Order API xử lý trong 80 ms.
3. Dịch vụ tồn kho trả kết quả trong 40 ms.
4. Lời gọi cổng thanh toán mất 2.300 ms và timeout.
5. Order API thử lại, khiến tổng thời gian hành trình vượt giới hạn.

Trace giúp xác định thời gian bị tiêu tốn ở đâu và liệu các lời gọi chậm có cùng một phụ thuộc hay không. Khi điều tra lỗi lan truyền, hãy xem cả thời gian chờ lẫn thời gian xử lý thực tế; một dịch vụ có thể tiêu tốn tài nguyên chỉ vì phải giữ request đang chờ phản hồi.

### 2.4 Sự kiện — thay đổi trạng thái và mốc phục hồi

Sự kiện biểu diễn một thay đổi có ý nghĩa: bắt đầu failover, replica được nâng cấp thành primary, circuit breaker chuyển sang trạng thái mở, worker khởi động lại, hoặc quá trình khôi phục hoàn tất. Ghi lại mốc thời gian và mã tương quan để đối chiếu với metric, log và trace.

Sự kiện giúp phân biệt nguyên nhân với kết quả. Chẳng hạn, độ trễ cơ sở dữ liệu tăng trước khi failover có thể là dấu hiệu sự cố ban đầu; độ trễ tăng sau failover có thể là hệ quả của việc chuyển tải hoặc đồng bộ dữ liệu.

## 3. Liên kết tín hiệu để theo dõi một hành trình

Để nối dữ liệu quan sát qua nhiều dịch vụ, hãy truyền mã tương quan xuyên suốt các bước. Trace ID nhận diện một lần thực thi xuyên thành phần; request ID hoặc business transaction ID giúp liên hệ với bản ghi nghiệp vụ. Với xử lý bất đồng bộ, đưa mã tương quan vào metadata của thông điệp để worker tiếp tục ghi log và trace theo cùng hành trình.

Một luồng đặt hàng minh họa:

```mermaid
flowchart LR
    U[Người dùng] --> G[Gateway]
    G --> O[Order API]
    O --> I[Inventory]
    O --> P[Payment provider]
    O --> D[(Order database)]
    D --> Q[Message queue]
    Q --> W[Background worker]
    W --> N[Notification service]
    O --> R[Order status]
```

Ở mỗi cạnh, xác định tín hiệu cần thu: thời gian gọi, kết quả, timeout, retry và số yêu cầu đang chờ. Ở mỗi nút, thu metric tài nguyên và trạng thái xử lý. Ở đầu và cuối hành trình, ghi nhận kết quả nghiệp vụ để biết yêu cầu đã thực sự hoàn tất hay chưa.

Cần thống nhất tên và ý nghĩa của metric. Ví dụ, “request success” ở một dịch vụ có thể chỉ có nghĩa là đã nhận yêu cầu, còn ở cấp nghiệp vụ có thể có nghĩa là giao dịch đã được ghi nhận và tra cứu được. Nếu hai khái niệm dùng cùng tên hoặc cùng công thức, dashboard dễ đưa ra kết luận sai.

Khi dùng nhãn (label) cho metric, chỉ dùng các giá trị có số lượng giới hạn như service, route, region, result hoặc dependency. Tránh dùng user ID, request ID, email hay giá trị tự do làm nhãn vì mỗi giá trị mới có thể tạo một chuỗi thời gian riêng, khiến chi phí lưu trữ và truy vấn tăng mạnh. Mã tương quan chi tiết phù hợp với trace hoặc log hơn.

## 4. Nhận biết hiệu ứng lan truyền

Hiệu ứng lan truyền xảy ra khi sự cố ở một điểm làm các thành phần phụ thuộc suy giảm theo chuỗi. Lỗi ban đầu có thể nhỏ, nhưng cơ chế chờ, retry và dùng chung tài nguyên khiến nhiều dịch vụ cùng bị ảnh hưởng.

Một chuỗi thường gặp:

```mermaid
flowchart TD
    A[Nhà cung cấp phản hồi chậm] --> B[Request giữ kết nối lâu hơn]
    B --> C[Thread hoặc connection pool cạn]
    C --> D[Request mới phải chờ hoặc timeout]
    D --> E[Client retry làm tăng lưu lượng]
    E --> F[Hàng đợi và tải cơ sở dữ liệu tăng]
    F --> G[Nhiều dịch vụ khác suy giảm]
    G --> H[Hành trình người dùng thất bại]
```

Hãy tìm các dấu hiệu theo trình tự thời gian:

- Độ trễ của một phụ thuộc tăng trước khi độ trễ của dịch vụ gọi nó tăng.
- Số request đang chạy hoặc số kết nối chờ tăng trong khi throughput không tăng tương ứng.
- Retry, timeout hoặc redelivery tăng, làm lưu lượng thực tế lớn hơn lưu lượng người dùng tạo ra.
- Hàng đợi tăng cả về số lượng lẫn tuổi của thông điệp cũ nhất.
- CPU, bộ nhớ, thread, connection pool hoặc I/O tiến gần giới hạn.
- Một dịch vụ hỗ trợ bắt đầu chiếm tài nguyên của luồng thiết yếu.
- Tỷ lệ hoàn tất hành trình giảm sau khi các tín hiệu thành phần đã suy giảm.

Không kết luận nguyên nhân chỉ từ việc hai metric cùng tăng. Hãy dùng timestamp, trace và sự kiện để xác định tín hiệu nào xuất hiện trước, thành phần nào gọi thành phần nào, và liệu có thay đổi cấu hình hoặc tải nào trùng thời điểm hay không.

### 4.1 Các cơ chế làm lỗi lan rộng

**Retry amplification:** nhiều client cùng thử lại một lời gọi chậm hoặc thất bại, làm dịch vụ phụ thuộc nhận thêm tải đúng lúc năng lực của nó đang giảm. Quan sát retry rate, số lần thử trung bình trên một giao dịch và tổng request đến phụ thuộc so với request gốc.

**Timeout không phù hợp:** timeout ở lớp ngoài dài hơn thời gian chờ mà tài nguyên có thể chịu đựng, khiến request và kết nối bị giữ quá lâu. So sánh timeout theo từng tầng, thời gian xử lý thực tế và số request đang chờ.

**Queue backlog:** tốc độ đưa thông điệp vào cao hơn tốc độ xử lý trong thời gian dài. Theo dõi cả queue depth và oldest message age; queue có thể có số lượng không quá lớn nhưng vẫn chứa các thông điệp đã chờ quá lâu.

**Resource contention:** chức năng hỗ trợ dùng chung CPU, thread, connection pool hoặc I/O với chức năng thiết yếu. Quan sát tài nguyên theo workload và xác minh liệu việc tắt hoặc giới hạn chức năng hỗ trợ có giúp hành trình chính phục hồi hay không.

**Data contention và lock:** các giao dịch cạnh tranh cùng bản ghi hoặc tài nguyên, khiến lock wait tăng và throughput giảm. Quan sát thời gian chờ lock, truy vấn chậm, deadlock và tỷ lệ giao dịch rollback.

**Failure của một vùng hoặc nút:** chuyển tải sang các nút còn lại làm chúng vượt năng lực dự phòng. Theo dõi mức sử dụng từng nút trước và sau failover, số kết nối được phân phối và độ trễ đồng bộ.

### 4.2 Dấu hiệu suy giảm có kiểm soát

Không phải mọi lỗi thành phần đều phải làm toàn bộ hệ thống dừng. Một thiết kế có độ tin cậy tốt có thể cô lập chức năng lỗi, giới hạn retry, áp dụng backpressure, từ chối có kiểm soát hoặc chuyển sang chế độ suy giảm.

Khi kiểm thử, quan sát xem:

- chức năng thiết yếu có tiếp tục đáp ứng trong giới hạn đã định không;
- chức năng hỗ trợ có bị giới hạn hoặc tạm dừng đúng chính sách không;
- người dùng có nhận trạng thái rõ ràng và có thể thử lại an toàn không;
- hệ thống có tránh tạo thêm tải lên phụ thuộc đang lỗi không;
- dữ liệu có được lưu hoặc đánh dấu để xử lý bù mà không nhân đôi không.

## 5. Thiết lập baseline trước khi tạo lỗi

Muốn biết một thử nghiệm làm hệ thống suy giảm ra sao, cần có baseline trong điều kiện bình thường. Baseline nên đại diện cho tải và hành vi thực tế, bao gồm chu kỳ cao điểm nếu có.

Trước khi fault injection hoặc failover, hãy ghi lại:

- lưu lượng đầu vào và phân bố theo hành trình;
- tỷ lệ hoàn tất, tỷ lệ lỗi và phân vị độ trễ đầu cuối;
- metric của các thành phần và phụ thuộc chính;
- mức sử dụng tài nguyên, pool kết nối và hàng đợi;
- độ trễ đồng bộ dữ liệu, replica lag và số giao dịch chờ đối soát;
- trạng thái cảnh báo và sự kiện vận hành đang diễn ra.

Dùng cùng khoảng thời gian và cùng cách tính khi so sánh baseline với thời gian thử nghiệm. Nếu tải thử khác hẳn tải nền, cần ghi rõ để không quy nhầm ảnh hưởng của tải cho lỗi được tiêm vào.

Baseline cũng giúp xác định ngưỡng cảnh báo có ý nghĩa. Không nên đặt ngưỡng chỉ theo giá trị tùy ý; hãy kết hợp SLO, năng lực tài nguyên, xu hướng lịch sử và thời gian còn lại trước khi hành trình bị ảnh hưởng.

## 6. Dùng quan sát để thiết kế kiểm thử độ tin cậy

Mỗi phép thử nên có giả thuyết, phạm vi, tín hiệu cần theo dõi, kết quả mong đợi và điều kiện dừng. Thực hiện theo từng bước để có thể xác định thay đổi nào tạo ra tác động.

| Loại thử nghiệm | Điều kiện tạo ra | Tín hiệu cần quan sát | Kết quả mong đợi |
|---|---|---|---|
| Lỗi phụ thuộc | Timeout, mất kết nối hoặc phản hồi lỗi từ một dịch vụ ngoài | Latency và error rate theo dependency, retry, pool usage, SLI hành trình | Lỗi được cô lập; hành trình có trạng thái xác định; retry trong giới hạn |
| Độ trễ tăng | Thêm độ trễ có kiểm soát vào một lời gọi | In-flight request, thread, connection, p95/p99, timeout | Không tạo hàng chờ vô hạn; dịch vụ suy giảm theo chính sách |
| Quá tải | Tăng lưu lượng theo bậc hoặc giữ tải cao | Traffic, saturation, queue age, error rate, throughput | Xác định ngưỡng bão hòa và hành vi từ chối có kiểm soát |
| Queue backlog | Giảm tốc độ consumer hoặc tạm dừng worker | Queue depth, oldest age, consume rate, retry/redelivery | Phát hiện backlog sớm; xử lý bù sau khi worker phục hồi |
| Lỗi dữ liệu | Gửi trùng, đảo thứ tự sự kiện hoặc ngắt giữa các bước ghi | Trace ID, business transaction ID, trạng thái bản ghi, kết quả đối soát | Không mất hoặc nhân đôi giao dịch ngoài chính sách |
| Failover | Làm nút chính mất khả năng phục vụ trong điều kiện được kiểm soát | Sự kiện chuyển vai trò, lỗi kết nối, replica lag, SLI hành trình | Chuyển dịch vụ trong RTO; dữ liệu nằm trong giới hạn RPO |
| Soak test | Duy trì tải đại diện trong thời gian dài | Xu hướng bộ nhớ, CPU, kết nối, queue age, latency và error rate | Không có suy giảm tích lũy vượt giới hạn chấp nhận |

### 6.1 Fault injection theo phạm vi nhỏ

Bắt đầu với một phụ thuộc hoặc một dạng lỗi đã xác định. Ghi rõ thành phần bị tác động, tỷ lệ request chịu lỗi, thời lượng, tải nền và điều kiện dừng. Sau khi có bằng chứng về tác động, mới mở rộng phạm vi nếu mục tiêu thử nghiệm yêu cầu.

Trước khi chạy, cần biết cách dừng fault injection và xác nhận trạng thái hệ thống trở lại bình thường. Theo dõi cả tín hiệu bảo vệ như tỷ lệ lỗi hành trình, độ sâu hàng đợi, tài nguyên và số giao dịch chưa đối soát. Nếu một giới hạn an toàn bị vượt, dừng thử nghiệm và chuyển sang quy trình phục hồi đã chuẩn bị.

### 6.2 Soak test và suy giảm tích lũy

Soak test giữ tải ổn định hoặc theo chu kỳ trong thời gian đủ dài để bộc lộ vấn đề không xuất hiện trong bài thử ngắn. Quan sát xu hướng thay vì chỉ nhìn điểm cuối:

- bộ nhớ sau mỗi chu kỳ có trở về mức ổn định không;
- số kết nối mở có tăng dần không;
- hàng đợi có được xử lý hết sau giờ cao điểm không;
- độ trễ có tăng dù lưu lượng không đổi không;
- log lỗi, retry hoặc tác vụ thất bại có tích tụ không;
- dung lượng đĩa và tốc độ ghi log có nằm trong giới hạn không.

Nếu metric tăng đều, hãy đối chiếu với số request hoặc số tác vụ đã xử lý. Ví dụ, bộ nhớ tăng theo thời gian nhưng giảm sau mỗi đợt dọn dẹp có ý nghĩa khác với bộ nhớ tăng liên tục qua nhiều chu kỳ tải.

## 7. Quan sát failover và quá trình phục hồi

Failover chỉ chứng minh khả năng chuyển sang thành phần dự phòng. Nó chưa chứng minh hệ thống đã phục hồi hoàn chỉnh. Cần quan sát riêng ba giai đoạn: trước chuyển đổi, trong chuyển đổi và sau chuyển đổi.

**Trước chuyển đổi**, ghi nhận trạng thái primary/replica, replication lag, tải trên từng nút, số giao dịch đang chạy và baseline của hành trình.

**Trong chuyển đổi**, ghi lại sự kiện bắt đầu, thời điểm phát hiện lỗi, thời điểm nút dự phòng nhận vai trò, lỗi kết nối, request bị gián đoạn và hành vi retry. Kiểm tra xem client có kết nối lại đúng cách hay tiếp tục gửi vào nút cũ.

**Sau chuyển đổi**, xác minh hành trình mới hoạt động, giao dịch đang chạy có trạng thái xác định, dữ liệu được đối soát và backlog được xử lý. Theo dõi replica lag, số bản ghi bị thiếu hoặc trùng, lỗi ghi và độ trễ cho đến khi hệ thống ổn định.

RTO được đo từ mốc bắt đầu gián đoạn theo định nghĩa đã thống nhất đến thời điểm dịch vụ đạt lại điều kiện phục vụ chấp nhận được. Không chỉ lấy thời điểm tiến trình khởi động thành công. RPO được xác minh bằng cách so sánh dữ liệu thực tế sau khôi phục với các giao dịch đã xác nhận trước sự cố, từ đó xác định điểm dữ liệu gần nhất được khôi phục đầy đủ.

| Mốc | Bằng chứng nên lưu |
|---|---|
| Phát hiện sự cố | Alert, metric vượt ngưỡng, log hoặc sự kiện health check |
| Bắt đầu phục hồi | Sự kiện kích hoạt failover/restore và người hoặc hệ thống thực hiện |
| Dịch vụ nhận vai trò mới | Trạng thái primary/replica, thời điểm chấp nhận kết nối |
| Hành trình hoạt động lại | Giao dịch thử thành công và SLI đầu cuối trở về giới hạn |
| Dữ liệu được xác minh | Kết quả đối soát, điểm dữ liệu mới nhất và sai lệch |
| Phục hồi hoàn tất | Backlog trong giới hạn, lỗi ổn định, SLO và RTO/RPO được đánh giá |

Một dashboard failover nên hiển thị đồng thời trạng thái thành phần và kết quả hành trình. Nếu nút dự phòng đã nhận vai trò nhưng người dùng vẫn không thể hoàn tất giao dịch, phép thử chưa đạt.

## 8. Đánh giá SLI/SLO và cảnh báo

SLI ở cấp hành trình cần phản ánh kết quả mà người dùng quan tâm. Một số ví dụ:

- **Tỷ lệ hoàn tất:** số hành trình hợp lệ đạt kết quả cuối chia cho tổng số hành trình hợp lệ đã bắt đầu.
- **Độ trễ đầu cuối:** thời gian từ điểm bắt đầu đến khi kết quả cuối có thể sử dụng; theo dõi p95/p99 hoặc tỷ lệ hoàn tất trong ngưỡng.
- **Độ mới dữ liệu:** thời gian từ khi sự kiện được tạo đến khi dữ liệu sẵn sàng ở nơi tiêu thụ.
- **Tính toàn vẹn:** số giao dịch thiếu, trùng hoặc sai trạng thái sau đối soát.

Ví dụ SLO minh họa: trong cửa sổ 30 ngày, ít nhất 99,9% hành trình đặt hàng hợp lệ phải tạo được đơn có thể tra cứu; 95% hành trình hoàn tất trong không quá 3 giây. Các con số này chỉ là ví dụ. Chủ sở hữu sản phẩm và vận hành cần thống nhất mục tiêu dựa trên nhu cầu và năng lực thực tế.

Ngân sách lỗi (error budget) là phần lỗi còn có thể xảy ra trong cửa sổ SLO. Với SLO về tỷ lệ thành công, ngân sách lỗi xấp xỉ bằng tỷ lệ không thành công cho phép nhân với tổng số cơ hội hợp lệ. Khi tốc độ tiêu thụ ngân sách tăng nhanh, nhóm cần điều tra trước khi lỗi tích lũy thành vi phạm SLO.

Cảnh báo nên ưu tiên tác động người dùng và tốc độ suy giảm. Có thể kết hợp:

- cảnh báo SLI hành trình đang vượt ngưỡng;
- cảnh báo mức tiêu thụ ngân sách lỗi tăng nhanh;
- cảnh báo tín hiệu thành phần có khả năng dẫn đến vi phạm, như queue age tăng hoặc connection pool gần cạn;
- cảnh báo dữ liệu không nhất quán hoặc giao dịch chưa đối soát quá thời hạn.

Một cảnh báo chỉ hữu ích khi có hành động tiếp theo rõ ràng. Gắn dashboard, trace mẫu, runbook và hướng dẫn xác định phạm vi vào cảnh báo. Tránh tạo quá nhiều cảnh báo chỉ vì một metric dao động ngắn hạn; cần xét cửa sổ đo và mức ảnh hưởng.

## 9. Ví dụ thực tế: lần theo sự cố đặt hàng chậm

Giả sử trong một bài thử tải, tỷ lệ hoàn tất đơn giảm và p95 của hành trình tăng. Dashboard ban đầu cho thấy Order API vẫn nhận đủ request, nhưng thời gian xử lý tăng. Nhóm kiểm thử điều tra theo các bước:

1. **Xác nhận tác động:** so sánh số hành trình bắt đầu với số đơn có thể tra cứu. Kiểm tra tỷ lệ hoàn tất và độ trễ đầu cuối để xác định vấn đề có ảnh hưởng đến người dùng hay chỉ là cảnh báo nội bộ.
2. **Tìm bước chậm:** mở trace của một số giao dịch chậm. Các span cho thấy lời gọi cổng thanh toán chiếm phần lớn thời gian.
3. **Kiểm tra phụ thuộc:** metric của cổng thanh toán cho thấy latency và timeout tăng. Order API giữ nhiều request đang chờ; số kết nối và thread bận tăng.
4. **Tìm hiệu ứng lan truyền:** retry rate tăng, làm số lời gọi đến cổng thanh toán cao hơn số giao dịch gốc. Worker xử lý đơn và connection pool cơ sở dữ liệu cũng bắt đầu chờ.
5. **Xác minh cơ chế bảo vệ:** quan sát circuit breaker, giới hạn retry và hành vi từ chối. Nếu các cơ chế này hoạt động, tải mới cần được giới hạn và trạng thái giao dịch chưa rõ phải được giữ để đối soát.
6. **Theo dõi phục hồi:** khi phụ thuộc hoạt động lại, kiểm tra retry giảm, queue age đi xuống, worker xử lý hết tác vụ và các đơn có thể tra cứu với trạng thái thanh toán chính xác.

Bằng chứng cần có gồm trace đại diện, metric theo thời gian, log retry, sự kiện circuit breaker, queue depth/oldest age và kết quả đối soát giao dịch. Chỉ nhìn biểu đồ latency của Order API sẽ không đủ để giải thích nguyên nhân cũng như chứng minh hệ thống đã phục hồi.

## 10. Hồ sơ bằng chứng cho mỗi lần chạy

Một lần chạy kiểm thử có thể được đánh giá và tái hiện khi hồ sơ ghi lại cả điều kiện thử lẫn kết quả quan sát. Hãy lưu:

| Nhóm | Nội dung |
|---|---|
| Nhận diện lần chạy | Mã thử nghiệm, phiên bản ứng dụng, cấu hình, môi trường, thời điểm |
| Phạm vi | Hành trình, thành phần, phụ thuộc và vùng được đưa vào thử nghiệm |
| Điều kiện | Tải nền, dữ liệu thử, dạng fault injection, tỷ lệ và thời lượng |
| Baseline | SLI/SLO, latency, error rate, saturation, queue và trạng thái dữ liệu trước thử |
| Diễn biến | Timeline sự kiện, metric, log, trace ID và thay đổi cấu hình |
| Tác động | Hành trình thất bại/chậm, giao dịch chưa hoàn tất, dữ liệu thiếu hoặc trùng |
| Phục hồi | Thời điểm phát hiện, failover/restore, hành trình hoạt động lại, RTO/RPO |
| Kết luận | Tiêu chí đạt/trượt, giới hạn phép thử, lỗi còn lại và hành động tiếp theo |

Khi chọn trace và log làm bằng chứng, hãy lưu các mẫu đại diện cho thành công, lỗi và độ trễ cao. Nếu hệ thống lấy mẫu trace, cấu hình để giữ lại trace lỗi hoặc trace chậm trong thời gian thử nghiệm. Đảm bảo đồng hồ giữa các thành phần được đồng bộ đủ tốt để dựng timeline.

## 11. Sai lầm thường gặp khi quan sát

- **Chỉ có dashboard từng dịch vụ:** không thấy được hành trình thất bại hoặc dữ liệu không hoàn tất. Hãy đặt SLI đầu cuối bên cạnh metric thành phần.
- **Chỉ nhìn trung bình:** các yêu cầu chậm ở phần đuôi bị che khuất. Hãy dùng p95/p99 và xem số lượng mẫu.
- **Thiếu mã tương quan:** log và trace của cùng một giao dịch không nối được với nhau. Hãy truyền trace ID hoặc mã giao dịch qua cả xử lý đồng bộ và bất đồng bộ.
- **Nhầm tương quan với nguyên nhân:** hai metric cùng tăng không chứng minh metric này gây ra metric kia. Hãy dựng timeline và kiểm tra quan hệ phụ thuộc.
- **Bỏ qua tuổi hàng đợi:** queue depth có thể ổn định nhưng thông điệp cũ vẫn bị kẹt. Theo dõi oldest message age và tốc độ tiêu thụ.
- **Chỉ quan sát khi có lỗi:** thiếu baseline khiến không biết mức suy giảm bắt đầu từ đâu. Hãy thu tín hiệu trước, trong và sau thử nghiệm.
- **Coi failover là phục hồi hoàn tất:** nút dự phòng hoạt động không chứng minh dữ liệu và giao dịch đã đúng. Hãy kiểm tra SLI hành trình, đối soát và backlog.
- **Gắn nhãn metric bằng dữ liệu có độ đa dạng cao:** số chuỗi thời gian tăng không kiểm soát làm hệ thống quan sát quá tải. Để mã tương quan trong trace/log và dùng label có miền giá trị giới hạn.
- **Không xác định điều kiện dừng:** fault injection có thể vượt phạm vi dự kiến. Hãy đặt giới hạn an toàn và chuẩn bị thao tác dừng, phục hồi trước khi bắt đầu.

## 12. Checklist hoàn tất

Trước khi kết luận một bài kiểm thử độ tin cậy, hãy xác nhận:

- [ ] Có metric ở cấp thành phần và SLI ở cấp hành trình.
- [ ] Metric bao gồm lưu lượng, lỗi, độ trễ và mức bão hòa phù hợp với từng thành phần.
- [ ] Log, trace và sự kiện có mã tương quan để dựng lại hành trình.
- [ ] Có baseline trước thử nghiệm và cùng cách tính khi so sánh sau thử nghiệm.
- [ ] Có thể xác định phụ thuộc khởi phát sự cố và các bước bị ảnh hưởng tiếp theo.
- [ ] Đã quan sát retry, timeout, queue age, connection pool, lock wait và tài nguyên dùng chung khi phù hợp.
- [ ] Fault injection và soak test có phạm vi, giả thuyết, tín hiệu, tiêu chí dừng rõ ràng.
- [ ] Failover được xác minh bằng kết quả hành trình, tính toàn vẹn dữ liệu và RTO/RPO.
- [ ] Bằng chứng đủ để người khác kiểm tra lại kết luận và tái hiện điều kiện thử nghiệm.
- [ ] Các giới hạn, sai lệch và hành động khắc phục được ghi lại.

## Kết luận

Quan sát ở cấp thành phần giúp xác định nơi phát sinh lỗi; quan sát toàn hệ thống cho biết lỗi đó có làm người dùng mất khả năng hoàn thành mục tiêu hay không. Khi metric, log, trace và sự kiện được liên kết theo hành trình và thời gian, nhóm kiểm thử có thể lần theo hiệu ứng lan truyền, phát hiện sớm quá tải và retry amplification, đồng thời đánh giá chính xác failover và phục hồi. Bằng chứng tốt phải cho thấy cả nguyên nhân kỹ thuật lẫn kết quả nghiệp vụ, bao gồm tính toàn vẹn dữ liệu và việc đáp ứng SLI/SLO, RTO/RPO.

