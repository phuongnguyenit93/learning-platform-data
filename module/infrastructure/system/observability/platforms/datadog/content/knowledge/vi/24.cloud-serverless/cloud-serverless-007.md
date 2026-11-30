# Điều tra cold start, timeout, lỗi và thời gian thực thi

Một yêu cầu tới ứng dụng serverless có thể chậm trước khi handler chạy, trong lúc gọi dịch vụ phụ thuộc, hoặc sau khi handler đã trả kết quả. Một lần gọi cũng có thể bị phía khách coi là thất bại trong khi thao tác ghi dữ liệu đã thành công. Điều tra hiệu quả cần đặt metrics, logs và traces lên cùng một dòng thời gian, xác định giới hạn nào đã bị chạm và kiểm tra kết quả nghiệp vụ cuối cùng.

Bài học thuộc chương **Cloud và serverless**, sử dụng Datadog để phân biệt cold start, timeout, lỗi thực thi và biến động duration. Ví dụ chính là AWS Lambda với lời gọi sự kiện thông thường ở chế độ on-demand. Với Azure Functions, Google Cloud hoặc các chế độ Lambda khác, giữ phương pháp điều tra nhưng tra lại vòng đời, đơn vị metric, chính sách retry và phạm vi timeout tương ứng. Các con số trong tình huống thực hành là dữ liệu minh họa.

## 1. Kết quả cần đạt

Sau bài học, người học có thể thực hiện một cuộc điều tra có bằng chứng:

- Khoanh đúng function, môi trường, account, region và phiên bản thực sự xử lý yêu cầu.
- Tách thời gian khởi tạo, thực thi, chờ dịch vụ phụ thuộc và độ trễ mà người dùng nhận thấy.
- Kiểm tra cold start có giải thích được nhóm yêu cầu chậm hay chỉ xuất hiện cùng thời điểm.
- Phân biệt timeout của client, tầng trung gian, function và lời gọi downstream.
- Liên kết lỗi, tài nguyên, retry và kết quả nghiệp vụ thay vì chỉ dựa vào một biểu đồ duration.
- Đề xuất thay đổi có thể kiểm chứng bằng cùng loại tải và chỉ số trước/sau.

Không cần bật mọi nguồn telemetry để bắt đầu. Cần biết mỗi nguồn hiện có quan sát được đoạn nào, bị trễ bao lâu và thiếu nhóm yêu cầu nào.

## 2. Bắt đầu bằng dòng thời gian của một yêu cầu

Hãy vẽ đường đi thực tế của yêu cầu trước khi đọc percentile. Với API đồng bộ, phía gọi thường quan tâm thời điểm nhận đủ phản hồi. Với xử lý bất đồng bộ, thời điểm API chấp nhận sự kiện và thời điểm nghiệp vụ hoàn tất có thể cách nhau đáng kể.

```mermaid
flowchart LR
    A[Client hoặc nguồn sự kiện] --> B[Gateway hoặc hàng đợi]
    B --> C[Chuẩn bị môi trường nếu cần]
    C --> D[Khởi tạo runtime và mã ứng dụng]
    D --> E[Handler xử lý]
    E --> F[Dịch vụ phụ thuộc]
    F --> E
    E --> G[Trả phản hồi hoặc xác nhận kết quả]
    G --> H[Công việc sau runtime nếu có]
```

Sơ đồ biểu diễn các vùng cần kiểm tra, không khẳng định mọi vùng luôn chạy tuần tự. Khởi tạo extension, runtime và ứng dụng có thể tương tác; telemetry có thể được gửi trong khi xử lý. Nhiều lời gọi downstream có thể chạy song song. Đừng cộng tổng thời lượng các span con để suy ra độ trễ toàn yêu cầu.

Lập ba mốc quan sát riêng: **client bắt đầu/nhận phản hồi**, **function nhận/trả lời**, **nghiệp vụ được xác nhận hoàn tất**. Một HTTP 202 nhanh không chứng minh công việc trong hàng đợi đã chạy nhanh. Một client timeout cũng chưa chứng minh dữ liệu chưa được ghi.

## 3. Định danh phạm vi trước khi so sánh

Một tên function giống nhau có thể tồn tại ở nhiều account và region. Alias có thể chuyển sang phiên bản mới hoặc chia tải; tag `version` của ứng dụng cũng chưa chắc trùng số phiên bản do nền tảng cấp. Ghi cả hai khi điều tra triển khai.

| Chiều định danh | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| Môi trường | `env:staging` | Tránh trộn dữ liệu production |
| Dịch vụ logic | `service:order-enricher` | Nối metrics, logs và APM |
| Phiên bản ứng dụng | `version:2026.11.29.1` | So sánh bản phát hành |
| Function thực | `order-enricher-handler` | Khoanh tài nguyên thực thi |
| Account và region | account thử nghiệm, region đã chọn | Phân biệt tài nguyên cùng tên |
| Phiên bản đã thực thi | giá trị lấy từ telemetry nền tảng | Xác nhận alias đi tới bản nào |
| Nguồn gọi | API, queue hoặc lịch chạy | Tách workload và retry |

Tên tag có thể khác giữa metric từ cloud integration, enhanced metrics, logs và spans. Mở một điểm dữ liệu mẫu của từng nguồn, xác nhận tag thực tế rồi mới tạo bộ lọc. Nếu bộ lọc trả về rỗng, kiểm tra tag và khoảng thời gian trước khi kết luận function không được gọi.

Request ID, event ID và trace ID hữu ích cho việc mở đúng sự kiện trong logs/traces. Không đưa các định danh gần như duy nhất này thành tag của custom metric vì chúng tạo số lượng chuỗi thời gian rất lớn.

## 4. Đọc tên metric cùng định nghĩa và đơn vị

Datadog có thể nhận metric Lambda từ cloud integration và enhanced metrics. Hai nguồn có độ chi tiết và thời điểm đến khác nhau; một đường biểu đồ không thay thế mọi thông tin ở đường còn lại. Với metric enhanced, tài liệu hiện hành mô tả:

| Metric | Ý nghĩa ngắn | Đơn vị trong tài liệu |
| --- | --- | --- |
| `aws.lambda.enhanced.init_duration` | Khởi tạo khi cold start | giây |
| `aws.lambda.enhanced.duration` | Thời gian thực thi được ghi nhận | giây |
| `aws.lambda.enhanced.runtime_duration` | Đến khi trả phản hồi, loại phần sau runtime | mili giây |
| `aws.lambda.enhanced.post_runtime_duration` | Phần sau phản hồi do extension | mili giây |
| `aws.lambda.enhanced.timeouts` | Số timeout | số lần |

Luôn kiểm tra metadata và tính sẵn có trên chính dữ liệu thu được. [Datadog: AWS Lambda metrics](https://docs.datadoghq.com/serverless/aws_lambda/metrics/).

Một biểu đồ hiển thị `2` giây và biểu đồ khác hiển thị `2000` mili giây có thể mô tả cùng cỡ thời gian. Chuẩn hóa đơn vị trước khi đặt chúng cạnh nhau. Chú thích widget bằng đơn vị; kiểm tra cả phép tổng hợp và loại metric, không chỉ nhãn trục.

Không dùng duration làm hóa đơn ước tính bằng một phép nhân tùy ý. Thời gian tính phí, chi phí tài nguyên bổ sung, kiểu triển khai và chính sách nền tảng cần được đối chiếu riêng. Mục tiêu đầu tiên ở đây là giải thích hành vi thực thi.

## 5. Thiết lập cửa sổ điều tra trong Datadog

Chọn một cửa sổ bao gồm thời gian bình thường trước sự cố, thời điểm thay đổi và một phần sau sự cố. Ghi múi giờ, thời điểm triển khai và thời điểm nguồn telemetry được nhìn thấy. Metric đến chậm không nhất thiết có nghĩa sự cố bắt đầu muộn.

Trong giao diện Serverless hoặc nơi liệt kê function tương ứng, lọc tài nguyên đã xác định. Mở đồng thời số lượt gọi, duration, lỗi, timeout, throttling và concurrency nếu đã thu thập. Sau đó chuyển sang logs và APM với cùng phạm vi. Tên mục và đường dẫn giao diện có thể thay đổi theo cấu hình tài khoản; giữ nguyên tiêu chí lọc khi chuyển màn hình.

Tạo ba nhóm so sánh khi đủ dữ liệu:

1. Cùng function, cùng version, trước và sau sự cố.
2. Cùng version và loại yêu cầu, cold so với warm.
3. Cùng khoảng thời gian và workload, version mới so với bản đối chứng.

Nếu lượng tải hoặc kích thước payload thay đổi mạnh, so sánh trung bình toàn bộ trước/sau dễ dẫn tới kết luận sai. Ghi rõ số mẫu mỗi nhóm và phần workload chưa có telemetry.

## 6. Cold start là một giả thuyết cần kiểm tra

Cold start liên quan việc chuẩn bị môi trường và khởi tạo trước khi xử lý. Lambda mô tả các pha Init, Invoke và Shutdown; lỗi sau một lần Invoke có thể dẫn tới khởi tạo lại được gọi là suppressed init. Lần khởi tạo này có thể không xuất hiện thành một dòng INIT riêng trong log thông thường. [AWS: vòng đời môi trường thực thi](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html).

Khi thấy nhóm yêu cầu chậm, tìm bằng chứng cho cả ba điều kiện:

- Những invocation chậm có được đánh dấu cold start hoặc có thông tin init đáng tin cậy không?
- Init chiếm phần đáng kể trong độ trễ của chính các invocation ấy không?
- Nhóm warm tương đương có còn chậm không?

Nếu warm cũng chậm và span gọi cơ sở dữ liệu tăng cùng mức, tối ưu package khởi tạo sẽ không giải quyết phần lớn sự cố. Nếu chỉ một số yêu cầu cold vi phạm mục tiêu độ trễ, cần đo tác động của chúng trên người dùng thay vì chỉ theo dõi tỷ lệ cold start toàn hệ thống.

Đừng tự đặt quy tắc “không có traffic trong đúng N phút thì lần sau chắc chắn cold”. Tuổi thọ môi trường và khả năng tái sử dụng không phải hợp đồng mà ứng dụng kiểm soát được. Việc tái sử dụng tài nguyên đã khởi tạo cần có phương án khi môi trường mới hoặc kết nối cũ mất hiệu lực.

## 7. Phân tích nguyên nhân thời gian khởi tạo tăng

Tách thay đổi trong bản phát hành thành các nhóm có thể kiểm chứng: package/layer lớn hơn, import thư viện mới, tải cấu hình, tạo SDK client, dựng dependency container, kết nối database, hoặc tải mô hình. “Init tăng sau deploy” là dấu hiệu định hướng; chưa xác định bước nào gây tăng.

Dùng log có mốc thời gian cho các giai đoạn khởi tạo quan trọng hoặc tính năng quan sát init được runtime và instrumentation hỗ trợ. Ghi tên bước, thời lượng và kết quả. Tránh ghi toàn bộ cấu hình, secret hoặc payload để tìm một vài mili giây.

Ví dụ dữ liệu tự thiết kế trong môi trường thử nghiệm:

```text
version=A: import=70ms, config=40ms, client_setup=25ms
version=B: import=75ms, config=610ms, client_setup=28ms
```

Giả thuyết tiếp theo là đường tải cấu hình ở B, cần đối chiếu lỗi mạng, retry và cache. Nếu dời bước tải ấy từ init vào handler, `init_duration` có thể giảm trong khi người dùng vẫn chờ cùng lượng thời gian. Đo cả tổng thời gian phản hồi và chi phí thực thi để xác định có cải thiện thực sự.

Khởi tạo client dùng lại ngoài handler có thể giảm công việc lặp lại; trạng thái riêng từng yêu cầu phải được giữ trong phạm vi yêu cầu. AWS cũng khuyến nghị xử lý lặp an toàn và cẩn trọng với dữ liệu tồn tại giữa các lần gọi. [AWS: thực hành tốt cho Lambda](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html).

## 8. Phân biệt các loại timeout bằng bên đặt deadline

| Vị trí | Dấu hiệu cần tìm | Bằng chứng bổ sung |
| --- | --- | --- |
| Client hoặc SDK phía gọi | Client ngừng chờ, hủy hoặc thử lại | Timeout cấu hình và số attempt |
| Gateway/proxy | Phản hồi lỗi tại tầng trung gian | Access log, integration latency |
| Function | Báo cáo runtime/platform ghi timeout | Request ID và trạng thái kết thúc |
| HTTP/database phía downstream | Lời gọi con vượt giới hạn của client thư viện | Span, exception và deadline con |
| Hàng đợi/sự kiện | Công việc quá hạn trước khi hoàn tất | Tuổi sự kiện, backlog, retry |

Câu “request timeout” cần được thay bằng “bên nào ngừng chờ, tại thời điểm nào, với giới hạn nào”. Nếu gateway hết thời gian chờ trước function, tăng timeout của function không làm gateway chờ lâu hơn. Nếu dependency không đáp ứng, tăng mọi timeout có thể chỉ giữ thêm nhiều invocation đang chờ.

Giới hạn timeout và hành vi sau deadline phụ thuộc loại function, runtime và chế độ triển khai. Đọc cấu hình thực tế cùng tài liệu hiện hành; bên gọi đồng bộ có thể hết thời gian chờ trước function. [AWS: cấu hình timeout](https://docs.aws.amazon.com/lambda/latest/dg/configuration-timeout.html).

Không mặc định mọi chế độ Lambda đều có cùng mô hình xử lý một invocation trong một môi trường. Khi đổi chế độ triển khai, xác nhận lại cách chia sẻ tài nguyên, kết thúc tác vụ và cách đo duration.

## 9. Xây ngân sách thời gian có khoảng dự phòng

Xét một API thử nghiệm với mục tiêu phản hồi trong 2.5 giây. Một kế hoạch ngân sách có thể dành thời gian cho giao tiếp gateway, xử lý cục bộ, các dependency và trả lỗi có kiểm soát. Đây là kế hoạch của ứng dụng, không phải giá trị cấu hình mẫu áp dụng cho mọi hệ thống.

```text
Ngân sách còn lại khi chuẩn bị gọi dependency: 1400ms
Giữ lại để đóng tác vụ và tạo phản hồi:          250ms
Giới hạn cho bước tiếp theo:                 <=1150ms
```

Nếu cần retry, mọi attempt và thời gian backoff phải nằm trong ngân sách còn lại. Không đặt mỗi attempt được dùng toàn bộ timeout của function. Với các lời gọi song song, lập ngân sách theo đường găng và điểm phải đợi, không cộng cơ học mọi lời gọi.

Trong code thực tế, truyền deadline hoặc giới hạn thời gian đến các thư viện hỗ trợ. Kiểm tra việc hủy có thực sự ngừng I/O hay chỉ ngừng chờ kết quả. Tác vụ ghi đã gửi tới dependency vẫn có thể hoàn tất sau khi caller bỏ cuộc.

Timeout cấu hình sát thời gian trung bình dễ thất bại ở phần đuôi phân phối. Chọn ngân sách theo yêu cầu nghiệp vụ, dữ liệu thực tế và biên độ cần thiết; song song giảm nguyên nhân chậm. Một timeout dài hơn chỉ là thay đổi giới hạn, chưa phải bằng chứng hiệu năng được cải thiện.

## 10. Phân loại lỗi trước khi tính tỷ lệ

Một function có thể trả một phản hồi HTTP lỗi theo hợp đồng ứng dụng nhưng vẫn kết thúc thực thi bình thường. Ngược lại, exception không được xử lý, runtime lỗi hoặc timeout có thể làm invocation thất bại ở tầng nền tảng. Vì vậy cần các chỉ số cho cả **kết quả invocation** lẫn **kết quả nghiệp vụ**.

Với metric AWS Lambda, `Invocations` không gồm request bị throttle; `Errors` đếm invocation có lỗi function/runtime. `Throttles` là nhóm riêng. Không dùng `Errors / Invocations` để suy ra mọi yêu cầu người dùng thất bại. [AWS: các loại metric Lambda](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-types.html).

Lập bảng phân loại cục bộ cho dịch vụ:

| Loại | Ví dụ | Hướng điều tra |
| --- | --- | --- |
| Validation/nghiệp vụ | Dữ liệu không hợp lệ | Hợp đồng API và loại người gọi |
| Dependency | Database từ chối kết nối | Pool, quota, mạng, latency |
| Runtime/cấu hình | Không nạp được thư viện | Runtime, kiến trúc, package, quyền |
| Tài nguyên | Thiếu bộ nhớ hoặc giới hạn khác | Dữ liệu tài nguyên, log kết thúc |
| Timeout | Vượt deadline đã xác định | Bước đang chạy và ngân sách |
| Chấp nhận yêu cầu | Throttle hoặc bị từ chối trước handler | Concurrency, quota, tốc độ nguồn gọi |

Một batch có thể có nhiều bản ghi thành công và một số thất bại. Xác nhận cơ chế phản hồi từng phần và retry của nguồn sự kiện trước khi dùng “một invocation = một giao dịch” trong báo cáo.

## 11. Đọc phân phối duration thay vì chỉ xem trung bình

Trung bình thấp có thể che nhóm yêu cầu rất chậm. Mở phân phối hoặc các percentile được nguồn metric hỗ trợ, đi kèm số lượng mẫu và giá trị lớn nhất. Với lưu lượng thấp, p99 có thể gần với một quan sát đơn lẻ; cần đọc các invocation cụ thể thay vì suy diễn thành xu hướng ổn định.

Tách dữ liệu theo version, nguồn gọi và loại workload có số giá trị hữu hạn. Nếu cold start tag tồn tại ở nguồn tương ứng, có thể dùng nó để so sánh nhóm. Tránh chia quá nhiều chiều khiến mỗi nhóm còn rất ít mẫu.

Không tính p95 chung bằng cách lấy trung bình p95 của nhiều function hoặc nhiều phút. Không lấy percentile của các điểm metric trung bình rồi gọi là percentile của invocation. Chọn loại dữ liệu và phép tổng hợp phù hợp; khi không có phân phối đầy đủ, ghi rõ giới hạn của con số.

Những invocation bị timeout thường bị chặn ở một giới hạn. Duration ghi nhận của chúng không nói công việc thực sự cần bao lâu để hoàn tất. Nếu chỉ thống kê request thành công, có thể vô tình loại bỏ phần chậm nhất và làm biểu đồ đẹp hơn trong lúc lỗi tăng.

## 12. Dùng traces để tìm đường găng

Trong APM, mở một trace đại diện cho từng nhóm: thành công bình thường, thành công chậm, cold chậm và lỗi/timeout nếu có. Kiểm tra root/span function, downstream và các khoảng không có span giải thích. Trace cần được nối đúng service và version để tránh xem một yêu cầu khác tình cờ cùng thời điểm.

Ví dụ handler mất khoảng 1.2 giây: hai lời gọi HTTP chạy song song, mỗi lời khoảng 900ms, sau đó chuyển đổi dữ liệu 200ms. Tổng span con có thể gần 2 giây nhưng đường găng của handler vẫn gần 1.2 giây. Tối ưu dependency không nằm trên đường găng có thể không giảm phản hồi.

Khoảng trống trên trace chỉ cho biết chưa có span giải thích khoảng đó. Nó có thể là CPU, chờ I/O chưa instrument, hàng đợi trong ứng dụng hoặc giới hạn thu thập. Dùng log mốc thời gian và dữ liệu tài nguyên để phân biệt.

Khi runtime bị dừng hoặc tác vụ bị hủy, span cuối có thể chưa được đóng hay gửi. Trace không có span báo lỗi không chứng minh request thành công. Đối chiếu log nền tảng, mã phản hồi và kết quả nghiệp vụ. Trace được giữ lại cũng có thể chỉ là tập con do sampling; số lỗi từ các trace đang thấy không mặc nhiên là số lỗi toàn bộ hệ thống.

## 13. Dùng logs để ghép một invocation

Tìm log theo request ID của nền tảng, rồi nối thêm event ID hoặc trace ID nếu có. Giữ định danh ở dạng chuỗi và tránh chuyển đổi làm mất độ chính xác. Với xử lý bất đồng bộ, một event nghiệp vụ có thể liên quan nhiều request ID do nhiều attempt.

Ví dụ một log ứng dụng có cấu trúc do nhóm phát triển tự định nghĩa:

```json
{
  "message": "dependency_call_finished",
  "service": "order-enricher",
  "env": "staging",
  "version": "2026.11.29.1",
  "platform_request_id": "demo-invocation-42",
  "operation": "inventory_lookup",
  "elapsed_ms": 840,
  "attempt": 1,
  "outcome": "dependency_timeout"
}
```

Các field trong ví dụ không phải schema bắt buộc của Datadog. Cấu hình pipeline và correlation theo dữ liệu thật. Nếu cần trace ID, để thư viện tương thích chèn context theo định dạng được hỗ trợ; đừng tự tạo một ID giả rồi kỳ vọng Datadog nối được trace.

Đọc log khởi tạo, log kết thúc/báo cáo và log ứng dụng theo cả timestamp lẫn request ID. Một dòng `handler_started` không chứng minh handler hoàn tất. Một dòng `write_requested` cũng không chứng minh giao dịch đã commit. Không bật log toàn bộ payload, token hoặc dữ liệu cá nhân để thay thế việc ghi mốc và mã kết quả.

## 14. Kiểm tra tài nguyên và downstream bằng giả thuyết cụ thể

| Quan sát | Giả thuyết hợp lý | Bằng chứng cần thêm |
| --- | --- | --- |
| Duration tăng theo kích thước dữ liệu | CPU hoặc thuật toán | Thời gian xử lý cục bộ, profile nếu hỗ trợ |
| Bộ nhớ tăng dần qua nhiều lần gọi | Cache không chặn hoặc giữ đối tượng | Xu hướng theo môi trường, heap/runtime phù hợp |
| Nhiều thời gian trong connect | Thiết lập kết nối, pool hoặc mạng | DNS, TCP/TLS, pool wait, lỗi dependency |
| Concurrency tăng, DB chậm theo | Quá nhiều kết nối hoặc tải downstream | Kết nối đang dùng, quota, DB latency |
| Duration ổn, backlog tăng | Tốc độ xử lý tổng không theo kịp nguồn vào | Tuổi sự kiện, throughput, retry và throttle |

Đo bộ nhớ function cùng phạm vi báo cáo của metric. Một giá trị cực đại không đủ chứng minh memory leak; một invocation có payload lớn có thể tạo đỉnh hợp lệ. Log/runtime về thiếu bộ nhớ giúp củng cố giả thuyết, nhưng không nên chỉ dựa vào một bộ phát hiện tự động.

Tăng memory có thể làm thay đổi cả năng lực tính toán tùy nền tảng. Nếu thử, giữ workload tương đương và đo latency, lỗi, throughput cùng chi phí. Nếu database đã quá tải, mở thêm concurrency có thể làm thời gian chờ tệ hơn.

## 15. Đánh giá overhead của quan sát một cách công bằng

Thêm instrumentation hoặc extension có thể thay đổi thời gian khởi tạo và tài nguyên sử dụng. Trong chế độ Lambda thông thường, phần gửi telemetry sau phản hồi có thể tăng duration được báo cáo mà không tăng tương ứng thời gian client chờ. Cách flush còn phụ thuộc chế độ triển khai. [Datadog: Lambda Extension và overhead](https://docs.datadoghq.com/serverless/libraries_integrations/extension/).

Khi nghi overhead, so sánh các bản có cùng runtime, memory, package, input và traffic. Ghi phiên bản thư viện/extension. Quan sát riêng client latency, runtime duration, phần sau runtime, init và mức tài nguyên. Một lần gọi đơn lẻ có thể chưa đại diện cho cơ chế gửi dữ liệu ở tải ổn định.

Không tắt quan sát trên toàn bộ production chỉ vì một biểu đồ duration tăng. Thử thay đổi nhỏ trong môi trường kiểm soát hoặc nhóm canary, giữ một đường thu thập đủ để đánh giá kết quả. Nếu giảm tần suất gửi telemetry, ghi lại hệ quả với độ trễ dữ liệu và khả năng mất phần cuối khi môi trường kết thúc.

Nếu thiếu metric/log/trace, điều tra đường thu thập như một vấn đề riêng. Trùng log qua hai tuyến gửi có thể làm số dòng lỗi tăng mà số invocation không tăng. Ngược lại, telemetry bị rơi không làm các invocation thực tế biến mất.

## 16. Theo dõi retry và kết quả nghiệp vụ

Một yêu cầu nghiệp vụ có thể sinh nhiều invocation thực sự. Phân biệt điều này với một invocation có nhiều bản sao telemetry. Cặp **event ID nghiệp vụ + request ID thực thi + attempt** giúp nhìn rõ hai tình huống khi các định danh ấy được thiết kế và ghi nhận phù hợp.

Retry phụ thuộc bên gọi và nguồn sự kiện; lời gọi trực tiếp, bất đồng bộ và event source mapping có cơ chế khác nhau. Không áp một số lần retry cố định cho mọi nguồn. [AWS: hành vi retry của Lambda](https://docs.aws.amazon.com/lambda/latest/dg/invocation-retries.html).

Tình huống cần đặc biệt chú ý: function gửi yêu cầu thanh toán, downstream đã ghi thành công, nhưng phản hồi về bị chậm. Function hoặc client timeout, lần retry có thể lặp thao tác. Điều tra cả trạng thái ở downstream và cơ chế idempotency; một metric timeout không cho biết giao dịch đã xảy ra hay chưa.

Với queue hoặc stream, thêm backlog, tuổi sự kiện, số lần nhận lại, lỗi bản ghi và đường xử lý thất bại được cấu hình. Một invocation thành công sau nhiều lần thử vẫn có thể vi phạm mục tiêu thời gian hoàn tất nghiệp vụ. Số invocation tăng cũng có thể là chi phí retry, không phải lượng công việc mới tăng.

## 17. Tình huống: sau deploy, cả cold start và timeout cùng tăng

Giả sử function `order-enricher` có bản B mới. Quan sát trong cửa sổ tải tương đương:

| Nhóm | Init quan sát được | Runtime tiêu biểu | Kết quả |
| --- | --- | --- | --- |
| A, warm | Không cần khởi tạo mới | 180ms | Bình thường |
| B, warm | Không cần khởi tạo mới | 210ms hoặc gần deadline | Một nhóm timeout |
| B, cold | Khoảng 700ms | 220ms hoặc gần deadline | Có request chậm và timeout |

Một số trace B có span database khoảng 180ms, một số chờ connect rất lâu. Log init cho thấy tải cấu hình tốn hơn A. Đồng thời số kết nối database tăng theo concurrency sau deploy.

Có ít nhất hai hướng điều tra độc lập: init chậm giải thích nhóm cold thành công nhưng phản hồi trễ; kết nối database giải thích cả warm timeout. Không gộp mọi triệu chứng thành “cold start gây lỗi”.

Bước kiểm chứng đề xuất là giới hạn tải trong môi trường thử nghiệm, so sánh đường tải cấu hình và cách tạo/kết thúc kết nối giữa A/B, rồi thay đổi từng yếu tố. Nếu giảm init mà warm timeout vẫn còn, giữ kết luận giới hạn ở phần init. Nếu điều chỉnh kết nối làm timeout giảm, đo lại concurrency, DB latency và tỷ lệ hoàn tất để xem có chuyển nút thắt sang nơi khác không.

## 18. Dashboard và cảnh báo phục vụ quyết định

Một dashboard điều tra gọn có thể bố trí theo bốn câu chuyện:

1. **Tác động:** latency ở client/gateway, lỗi API và tỷ lệ hoàn tất nghiệp vụ.
2. **Function:** lượt gọi, lỗi thực thi, timeout, throttle, duration và concurrency.
3. **Giải thích:** init/cold nếu có, runtime, phần sau runtime, tài nguyên và dependency.
4. **Ngữ cảnh:** version, triển khai, thay đổi cấu hình, backlog và retry.

Các nguồn phải có cùng phạm vi lọc hoặc chú thích rõ phạm vi khác nhau. Không đặt một widget tổng mọi account cạnh widget một version rồi diễn giải chúng là cùng tập request.

Chọn monitor theo ảnh hưởng và loại tải. Với API quan trọng, theo dõi lỗi và latency cùng điều kiện đủ lưu lượng. Với công việc bất đồng bộ, tuổi công việc và tỷ lệ hoàn tất có thể thiết thực hơn p95 handler. Với function chạy theo lịch ít lần, một thất bại có thể cần điều tra ngay, còn cảnh báo tỷ lệ trên mẫu nhỏ cần diễn giải riêng.

Datadog có các cảnh báo gợi ý về duration cao, cold start và tài nguyên. Xem chúng như điểm bắt đầu kiểm tra, rồi đặt ngưỡng theo dịch vụ và mục tiêu nghiệp vụ của mình. [Datadog: Serverless Warnings](https://docs.datadoghq.com/serverless/guide/serverless_warnings/).

## 19. Thực hành có kiểm soát

Thực hành trên function thử nghiệm, dữ liệu giả và một dependency do mình kiểm soát. Chuẩn bị khả năng trở về cấu hình ban đầu, hạn mức số invocation và thời điểm kết thúc. Không tạo timeout, thiếu bộ nhớ hoặc đột biến concurrency trên tài nguyên đang phục vụ người dùng để lấy dữ liệu mẫu.

### Bước 1: Ghi đường cơ sở

Gửi một nhóm yêu cầu có kích thước cố định. Lưu version, memory, timeout, nguồn gọi, mức tải, số mẫu và thời gian. Xác định đơn vị từng metric. Chọn một invocation bình thường để đối chiếu log và trace.

### Bước 2: Quan sát khởi tạo

Dùng một bản thử nghiệm mới có bước init nhỏ được đo bằng mốc log. Gửi nhóm yêu cầu đầu và nhóm tiếp theo, rồi kiểm tra dữ liệu có thực sự cho thấy cold/warm không. Việc chờ một thời gian tùy ý không bảo đảm có cold start; không ghi nhãn chỉ bằng suy đoán.

### Bước 3: Làm chậm dependency

Cho dependency giả lập trả phản hồi trễ trong giới hạn đã đặt. Theo dõi span con và runtime. Sau đó đặt timeout con ngắn hơn ngân sách còn lại để quan sát lỗi có kiểm soát. Ghi bên nào đặt deadline và bên nào vẫn tiếp tục công việc.

### Bước 4: Quan sát timeout thực thi

Trong bài thử riêng có hạn mức chặt, tạo một tác vụ vượt giới hạn function đã chọn. Kiểm tra trạng thái nền tảng, log cuối và phần trace còn nhìn thấy. Không kỳ vọng mọi span luôn được gửi trước khi runtime kết thúc.

### Bước 5: Quan sát retry nghiệp vụ

Dùng một sự kiện giả có định danh ổn định và đường ghi idempotent. Thực hiện thử lại theo cơ chế của nguồn gọi đã chọn. Đếm số sự kiện logic, số invocation và số kết quả ghi riêng biệt; không dùng số dòng log làm đại diện cho tất cả.

### Bước 6: Kết thúc và thu hồi

Trở về cấu hình thử nghiệm ban đầu, dừng nguồn tạo tải, tắt debug bổ sung và kiểm tra tài nguyên không tiếp tục phát sinh yêu cầu. Kết quả bài thực hành là bảng bằng chứng cho từng triệu chứng cùng giới hạn quan sát, không chỉ ảnh một dashboard.

## 20. Mẫu ghi nhận điều tra

```text
Phạm vi:
  service / env / account / region / function:
  app version / phiên bản thực thi / nguồn gọi:
  cửa sổ thời gian và múi giờ:

Tác động:
  yêu cầu hoặc sự kiện bị ảnh hưởng:
  lỗi ở client, platform hay nghiệp vụ:
  số mẫu và phần dữ liệu còn thiếu:

Bằng chứng:
  metric, đơn vị, aggregation và bộ lọc:
  request ID / event ID / trace liên quan:
  bước init hoặc downstream đang chậm:
  deadline của từng bên:

Giả thuyết và phép kiểm chứng:
  quan sát nào ủng hộ, quan sát nào chưa giải thích:
  một thay đổi dự kiến, phạm vi thử và điều kiện dừng:

Kết quả:
  latency / lỗi / hoàn tất / retry / tài nguyên trước và sau:
  tác động chi phí, độ đầy đủ telemetry và việc thu hồi thử nghiệm:
```

Một báo cáo tốt có thể nói “đã xác nhận chờ database ở các mẫu timeout, chưa đủ dữ liệu quy mọi request chậm cho cold start”. Mức chắc chắn của kết luận phải theo bằng chứng thu được.

## 21. Các bẫy làm lệch kết luận

- **Dùng thời gian handler làm thời gian người dùng chờ:** bỏ sót gateway, queue, init hoặc truyền phản hồi.
- **Quy mọi spike sau deploy cho cold start:** không kiểm tra nhóm warm và thay đổi dependency.
- **Tăng timeout rồi gọi là sửa hiệu năng:** chưa đo lại phản hồi, concurrency và kết quả nghiệp vụ.
- **Xem HTTP lỗi bằng lỗi invocation:** trộn hợp đồng ứng dụng với kết quả thực thi nền tảng.
- **Cộng duration khác đơn vị hoặc cộng span chạy song song:** tạo một thời gian không tồn tại trên đường găng.
- **Chỉ xem trace có đủ span:** bỏ sót timeout, sự kiện không được giữ và vấn đề xuất telemetry.
- **Đếm retry như nhu cầu mới:** bỏ qua một sự kiện logic có nhiều lần thực thi.
- **Đưa ID sự kiện vào metric tag:** tăng cardinality trong khi log/trace phù hợp hơn cho tra cứu chi tiết.
- **Soi một mẫu rồi khẳng định toàn hệ thống:** thiếu so sánh tải, version, số lượng và phần dữ liệu vắng mặt.

## 22. Tiêu chí kết thúc cuộc điều tra

Cuộc điều tra có thể khép lại khi xác định được phạm vi ảnh hưởng, tầng gây chậm/lỗi, deadline liên quan và trạng thái nghiệp vụ của các trường hợp quan trọng. Thay đổi xử lý cần có phép so sánh trước/sau phù hợp, theo dõi cả phần đuôi latency, lỗi, retry và tài nguyên.

Nếu vẫn thiếu telemetry cho một nhóm invocation, ghi giới hạn đó và bổ sung phép đo tối thiểu cần thiết. Giữ các định danh, đơn vị, bộ lọc và mốc thời gian trong báo cáo để người khác có thể dựng lại cùng cách đọc dữ liệu. Sau khi lấy đủ bằng chứng, thu hồi debug và cấu hình thử nghiệm để chi phí thu thập quay về mức đã thống nhất.
