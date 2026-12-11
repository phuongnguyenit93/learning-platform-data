# Phân biệt tương quan thời điểm với bằng chứng về nguyên nhân

Khi một test thất bại, nhóm thường nhìn thấy nhiều sự kiện xảy ra gần nhau: service vừa deploy, database vừa tăng latency, container vừa restart hoặc một worker vừa bắt đầu retry. Những sự kiện này đáng được điều tra, nhưng việc chúng xuất hiện cùng thời điểm chưa chứng minh sự kiện này gây ra sự kiện kia.

Tương quan thời điểm là dấu hiệu cho thấy hai sự kiện có thể liên quan. Bằng chứng về nguyên nhân cần chỉ ra cơ chế tác động: sự kiện nghi vấn đã ảnh hưởng đến thành phần nào, qua đường đi nào, trong khoảng thời gian nào và bằng cách nào dẫn đến kết quả quan sát được. Phân tích nguyên nhân tốt kết hợp timeline, log có correlation ID, trace, trạng thái hệ thống, giả thuyết cạnh tranh và các phép kiểm tra có kiểm soát.

Bài học này giúp người phân tích tránh kết luận vội từ một biểu đồ hoặc timestamp, xây dựng giả thuyết có thể kiểm chứng và đưa ra kết luận đúng mức bằng chứng. Cách tiếp cận áp dụng cho test API, UI, integration, hệ thống bất đồng bộ, CI/CD, flaky test và điều tra defect.

## Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt tương quan, trình tự thời gian và quan hệ nhân quả.
- Giải thích vì sao hai sự kiện đồng thời chưa đủ chứng minh nguyên nhân.
- Xây dựng timeline thống nhất từ test runner, application, container và dependency.
- Nhận diện nguyên nhân chung, yếu tố gây nhiễu, quan hệ ngược và trùng hợp.
- Dùng trace, correlation ID, request ID và trạng thái hệ thống để kiểm tra cơ chế tác động.
- Viết giả thuyết nguyên nhân có thể bị bác bỏ.
- Chọn phép thử hoặc can thiệp giúp phân biệt các giả thuyết cạnh tranh.
- Sử dụng counterfactual và so sánh có kiểm soát mà không diễn giải quá mức.
- Phân biệt bằng chứng trực tiếp, gián tiếp và chỉ báo tương quan.
- Ghi kết luận, mức độ tin cậy và phần chưa xác định trong báo cáo failure analysis.

## 1. Tương quan thời điểm và quan hệ nhân quả

Hai sự kiện có thể xuất hiện cùng lúc hoặc gần nhau mà không có quan hệ nhân quả. Một service deploy lúc 10:02 và test bắt đầu fail lúc 10:03 là một mối liên hệ đáng kiểm tra, nhưng chưa đủ để kết luận deploy gây lỗi.

Có thể có nhiều cách giải thích:

- Deploy thực sự đưa vào thay đổi gây lỗi.
- Một thay đổi cấu hình khác được áp dụng cùng thời điểm.
- Database hoặc network đang suy giảm và ảnh hưởng cả deploy lẫn test.
- Test suite bắt đầu chạy đúng lúc tải hệ thống tăng.
- Đồng hồ giữa runner và service lệch nhau.
- Sự kiện deploy chỉ trùng hợp với lỗi vốn đã tồn tại.

### 1.1. Tương quan là gì?

Tương quan mô tả việc hai biến hoặc hai sự kiện thay đổi cùng nhau theo một cách có thể quan sát. Ví dụ, số lượng retry tăng khi CPU tăng. Điều đó cho thấy hai chỉ số có liên hệ trong dữ liệu, nhưng chưa chỉ ra CPU tăng làm retry tăng, retry làm CPU tăng hay một yếu tố thứ ba làm cả hai tăng.

Tương quan thời điểm là dạng quan sát đơn giản hơn: hai sự kiện xảy ra gần nhau trên timeline. Khoảng cách thời gian càng nhỏ có thể khiến giả thuyết đáng chú ý hơn, nhưng độ gần nhau không tự tạo ra bằng chứng về cơ chế.

### 1.2. Quan hệ nhân quả là gì?

Một yếu tố có quan hệ nhân quả với kết quả khi thay đổi yếu tố đó, trong những điều kiện phù hợp, làm thay đổi khả năng hoặc giá trị của kết quả. Trong failure analysis, câu hỏi thực tế là: nếu sự kiện nghi vấn không xảy ra nhưng các điều kiện liên quan khác giữ nguyên, lỗi có còn xảy ra không?

Không phải lúc nào cũng có thể quan sát trực tiếp tình huống đối chứng này. Vì vậy, nhóm cần kết hợp:

- Bằng chứng về thứ tự: nguyên nhân giả định phải xảy ra trước tác động theo cơ chế hợp lý.
- Bằng chứng về đường truyền: có một đường đi từ sự kiện đến thành phần bị ảnh hưởng.
- Bằng chứng trạng thái: thành phần trung gian thực sự chuyển sang trạng thái có thể gây lỗi.
- Bằng chứng phản thực tế hoặc can thiệp: khi loại bỏ/thay đổi yếu tố nghi vấn, kết quả thay đổi theo dự đoán.
- Loại trừ hợp lý các giả thuyết cạnh tranh.

### 1.3. Trình tự thời gian là điều kiện cần, không phải điều kiện đủ

Nếu một test timeout lúc 10:05, một container restart lúc 10:06 không thể là nguyên nhân của timeout đã hoàn tất lúc 10:05, trừ khi timestamp hoặc định nghĩa thời điểm sự kiện không chính xác. Ngược lại, container restart lúc 10:04 có thể là nguyên nhân, nhưng vẫn cần chứng minh test đã phụ thuộc vào container đó và mất kết nối trong khoảng tương ứng.

Hãy phân biệt:

- Thời điểm sự kiện bắt đầu.
- Thời điểm sự kiện được phát hiện.
- Thời điểm log được ghi.
- Thời điểm log đến collector.
- Thời điểm dashboard hiển thị.

Các thời điểm này có thể khác nhau. Ví dụ, container có thể chết trước nhưng alert chỉ được phát sau đó; không dùng thời điểm alert làm thời điểm process thực sự chết.

## 2. Một số kiểu suy luận sai thường gặp

### 2.1. Post hoc: xảy ra sau nên tưởng là nguyên nhân

Lỗi suy luận post hoc xảy ra khi kết luận rằng B do A gây ra chỉ vì B xuất hiện sau A.

Ví dụ: nhóm nâng version browser, sau đó UI test fail. Có thể browser mới gây thay đổi hành vi, nhưng cũng có thể test data, feature flag hoặc service vừa thay đổi. Cần kiểm tra test fail có liên quan đến thay đổi browser hay không và tái hiện bằng cách thay riêng version browser.

### 2.2. Nguyên nhân chung

Một yếu tố thứ ba có thể làm cả hai sự kiện cùng xảy ra. Ví dụ:

- Tải runner tăng làm test chậm và làm container service phụ thuộc bị quá tải.
- Một đợt traffic lớn làm database latency tăng và số test timeout tăng.
- Một cấu hình môi trường sai vừa khiến deploy mất thời gian vừa khiến test không kết nối được service.

Nếu chỉ nhìn hai đường biểu đồ CPU và timeout cùng tăng, có thể bỏ qua tải công việc hoặc giới hạn tài nguyên là nguyên nhân chung.

### 2.3. Quan hệ ngược

Đôi khi kết quả tưởng là nguyên nhân thực ra là hậu quả. Ví dụ, số lần retry tăng cùng lúc CPU tăng. Có thể retry làm tăng CPU, nhưng cũng có thể service chậm vì CPU đã cao nên client mới retry. Cần xác định thứ tự từng attempt và request, không chỉ so sánh tổng số theo phút.

### 2.4. Yếu tố gây nhiễu

Yếu tố gây nhiễu là biến ảnh hưởng cả yếu tố được xem là nguyên nhân lẫn kết quả, khiến mối liên hệ quan sát bị sai lệch. Ví dụ, một job CI lớn có thể đồng thời làm runner CPU tăng và thời gian test tăng. Nếu không kiểm soát loại job hoặc tải nền, nhóm có thể quy timeout cho một thay đổi code không liên quan.

### 2.5. Chọn lọc dữ liệu sau khi biết kết quả

Nếu chỉ xem log của những test fail, nhóm có thể tìm thấy một sự kiện xuất hiện ở hầu hết các failure rồi cho rằng đó là nguyên nhân. Nhưng sự kiện ấy có thể cũng xuất hiện ở hàng nghìn lần pass. Cần so sánh failure với các lần chạy thành công có điều kiện tương tự.

### 2.6. Nhầm chỉ báo với cơ chế

CPU cao, memory cao, queue depth tăng hoặc số connection gần giới hạn là chỉ báo. Chúng có thể giúp tìm nơi cần điều tra nhưng chưa tự giải thích test fail. Cần chứng minh chỉ báo đó tác động lên request/test cụ thể như thế nào.

## 3. Xây dựng timeline đáng tin cậy

Timeline là nền tảng để kiểm tra thứ tự và khoảng cách giữa các sự kiện. Tuy nhiên, timeline chỉ hữu ích khi timestamp và identity được chuẩn hóa.

### 3.1. Thu nguồn dữ liệu liên quan

Với một test failure, có thể cần:

| Nguồn | Sự kiện cần lấy |
|---|---|
| Test runner | Test start/end, timeout, assertion, retry, worker ID |
| Application log | Request nhận được, state transition, exception, downstream call |
| Container runtime | Container start/stop/restart, exit code, OOM, health status |
| Orchestrator | Pod scheduling, readiness/liveness failure, eviction, rollout |
| Database | Connection failure, deadlock, slow query, transaction rollback |
| Message broker | Publish, delivery, retry, ack, dead-letter |
| CI platform | Job start/end, cancellation, runner allocation, resource limits |
| Deploy/config system | Version, image digest, config revision, feature flag change |

Không cần thu mọi nguồn cho mọi failure. Bắt đầu từ đường đi thực tế của test và mở rộng khi giả thuyết cần thêm dữ liệu.

### 3.2. Chuẩn hóa timestamp

Nên lưu timestamp theo UTC, định dạng nhất quán như ISO 8601/RFC 3339. Ghi timezone/host khi cần và đồng bộ đồng hồ của runner, service và dependency bằng cơ chế thời gian của hạ tầng.

Đối với duration trong cùng process, dùng monotonic clock. Wall clock có thể nhảy khi đồng bộ NTP hoặc thay đổi cấu hình hệ thống; monotonic clock phù hợp để đo khoảng thời gian nhưng không dùng để so sánh trực tiếp giữa hai máy.

### 3.3. Ghi nhận clock skew

Nếu runner và service lệch đồng hồ, một request có thể trông như xảy ra sau response. Dùng correlation ID, trace parent-child, sequence number và log của cùng process để xác định quan hệ. Ghi nhận sai số thời gian ước tính nếu nó ảnh hưởng kết luận.

### 3.4. Ví dụ timeline

Giả sử một test API timeout:

| Thời điểm UTC | Nguồn | Sự kiện |
|---|---|---|
| 10:00:00.000 | Test runner | Test bắt đầu |
| 10:00:01.120 | Test runner | Gửi request req-42 |
| 10:00:01.135 | API gateway | Nhận req-42 |
| 10:00:01.160 | Orders service | Bắt đầu gọi database |
| 10:00:03.000 | Database | Connection pool hết slot khả dụng |
| 10:00:06.120 | Test runner | Client timeout |
| 10:00:06.140 | Orders service | Request kết thúc với lỗi downstream |

Timeline cho thấy request đã đến service trước khi client timeout và service bị chặn ở database. Đây là bằng chứng mạnh hơn việc chỉ biết database latency và test duration cùng tăng, nhưng vẫn cần kiểm tra pool exhaustion có thực sự ảnh hưởng request req-42 hay không.

## 4. Dựng chuỗi nguyên nhân và cơ chế tác động

Một giả thuyết nguyên nhân cần mô tả chuỗi bước có thể kiểm tra, từ sự kiện đầu vào đến failure quan sát được.

Ví dụ:

~~~text
Database connection pool bị giới hạn
    -> request không lấy được connection
    -> Orders service chờ đến hết timeout downstream
    -> API response không về trước deadline
    -> test runner đánh dấu test timeout
~~~

Mỗi mũi tên là một mệnh đề cần bằng chứng. Nếu chỉ có log test timeout và metric pool usage = 100%, chưa chứng minh request cụ thể đã chờ pool. Cần trace hoặc log cho biết request bị chặn ở bước lấy connection, hoặc phép thử có kiểm soát cho thấy thay đổi pool capacity làm thay đổi kết quả.

### 4.1. Xác định điểm bắt đầu và điểm kết thúc

Định nghĩa rõ:

- Sự kiện nghi vấn: thay đổi hoặc điều kiện được cho là nguyên nhân.
- Thành phần trung gian: service, queue, pool, filesystem, browser hoặc runner bị ảnh hưởng.
- Kết quả gần: lỗi trực tiếp quan sát được ở thành phần trung gian.
- Kết quả cuối: test fail, timeout hoặc report sai.

Tránh mô tả nguyên nhân quá rộng như “CI không ổn định”. Thay bằng mô tả có thể kiểm tra như “worker bị CPU throttling trong khoảng request X đang chờ response, khiến thời gian hoàn tất vượt deadline 5 giây”.

### 4.2. Dùng correlation ID và trace

Correlation ID nối request qua log nhiều service. Distributed trace cho thấy span nào bắt đầu, kết thúc, lỗi hoặc chờ lâu. Chúng giúp kiểm tra đường đi của một request cụ thể thay vì so sánh hai metric tổng hợp.

Với test bất đồng bộ, cần liên kết message ID, operation ID và trace context qua producer/consumer. Một test có thể kết thúc sau khi publish thành công trong khi consumer còn xử lý; chỉ log producer không đủ chứng minh consumer đã hoàn tất.

### 4.3. Kiểm tra trạng thái trung gian

Nếu giả thuyết nói database restart gây lỗi, cần kiểm tra:

- Database process thực sự restart hay chỉ health check thất bại?
- Request đang chạy có mất connection không?
- Connection pool có đánh dấu connection lỗi và phục hồi không?
- Test có dùng đúng database instance đó không?
- Failure xảy ra trước hay sau restart?

Nếu giả thuyết nói browser upgrade gây lỗi UI, cần kiểm tra browser version thực tế của worker, console error, network event, DOM snapshot và test locator. Không suy ra browser version từ cấu hình repository nếu runner có thể dùng cache hoặc image khác.

## 5. Sử dụng sơ đồ nhân quả

Sơ đồ nhân quả giúp diễn đạt các giả thuyết về yếu tố tác động và yếu tố gây nhiễu. Nó không tự chứng minh quan hệ; sơ đồ là cách làm rõ điều cần kiểm tra.

### 5.1. Ví dụ nguyên nhân chung

~~~mermaid
flowchart TD
    L["Tải nền trên runner"] --> C["CPU contention"]
    L --> D["Số job đồng thời"]
    C --> T["Test duration tăng"]
    D --> R["Tải lên service phụ thuộc"]
    R --> Q["Queue/DB latency tăng"]
    Q --> T
    T --> F["Test timeout"]
~~~

Nếu chỉ thấy CPU và timeout tăng, có thể kết luận nhầm CPU là nguyên nhân duy nhất. Sơ đồ cho thấy tải nền có thể tác động qua nhiều đường và cần đo thêm service dependency.

### 5.2. Ví dụ deploy có thể là nguyên nhân

~~~mermaid
flowchart TD
    V["Deploy version mới"] --> C["Thay đổi connection pool"]
    C --> P["Pool capacity giảm"]
    P --> W["Request chờ connection"]
    W --> T["API response chậm"]
    T --> F["Test timeout"]
    X["Tải test tăng"] --> W
~~~

Sơ đồ cũng đưa vào tải test như một yếu tố khác có thể góp phần. Để xác nhận deploy là nguyên nhân, cần kiểm tra cấu hình trước/sau deploy và đánh giá liệu failure có xuất hiện khi chỉ thay đổi version/config tương ứng.

### 5.3. Confounder, mediator và collider

Ở mức thực hành:

- Confounder: yếu tố gây nhiễu ảnh hưởng cả nghi vấn nguyên nhân và kết quả.
- Mediator: biến trung gian trên đường tác động từ nguyên nhân đến kết quả.
- Collider: biến là kết quả chung của hai yếu tố; lọc dữ liệu theo collider có thể tạo ra mối liên hệ giả giữa hai yếu tố vốn độc lập.

Không cần vẽ sơ đồ phức tạp cho mọi lỗi. Dùng khái niệm này khi dữ liệu quan sát có nhiều yếu tố đồng thời hoặc khi nhóm đang chọn lọc một tập failure/pass có thể gây sai lệch.

## 6. So sánh failure với lần chạy thành công

Một sự kiện xuất hiện trước failure có thể cũng xuất hiện trước các lần pass. So sánh các trường hợp giúp đánh giá sự kiện đó có phân biệt được failure hay không.

### 6.1. Chọn nhóm so sánh phù hợp

So sánh nên giữ các điều kiện quan trọng càng giống nhau càng tốt:

- Cùng test case hoặc cùng nhóm test.
- Cùng version ứng dụng và dependency.
- Cùng runner image/JDK/browser nếu đang điều tra môi trường.
- Cùng cấu hình, feature flag và test data.
- Tải nền tương đương hoặc được ghi nhận.
- Cùng loại worker/shard và mức song song.

Nếu một lần pass chạy trên runner khác, version khác và tải khác, không thể quy toàn bộ khác biệt kết quả cho một biến.

### 6.2. Bảng so sánh

| Điều kiện | Lần pass | Lần fail | Ý nghĩa cần kiểm tra |
|---|---|---|---|
| Application version | 4.8.1 | 4.8.1 | Không khác ở version |
| JDK | 21 | 21 | Không khác ở JDK |
| Runner CPU throttling | Thấp | Cao | Có thể góp phần làm chậm |
| DB pool wait | 2 ms | 4.8 s | Liên quan trực tiếp hơn đến request |
| Test duration | 1.2 s | 6.1 s | Kết quả quan sát |

Trong ví dụ, DB pool wait là chỉ báo gần với đường gây timeout hơn CPU throttling. Tuy nhiên, cần xác nhận số liệu thuộc đúng request/test attempt và xác định vì sao pool bị chờ.

### 6.3. Không chỉ so sánh trung bình

Giá trị trung bình có thể che giấu tail latency và một số ít lần lỗi. Xem phân phối, percentile, outlier và từng attempt. Với flaky test hiếm, một lần pass không bác bỏ được giả thuyết; cần đủ số lần lặp và điều kiện tương đương.

### 6.4. Dùng baseline

Giữ baseline cho test duration, failure rate, resource usage và dependency latency. Baseline giúp phát hiện thay đổi, nhưng một metric lệch baseline vẫn là tín hiệu điều tra chứ chưa phải kết luận nguyên nhân.

## 7. Viết giả thuyết nguyên nhân có thể kiểm chứng

Một giả thuyết tốt nêu rõ điều kiện, cơ chế và kết quả có thể quan sát. Nó cũng phải có khả năng bị bác bỏ.

Mẫu:

~~~text
Khi [điều kiện/sự kiện X] xảy ra,
[thành phần Y] chuyển sang [trạng thái Z]
do [cơ chế M],
khiến [test/request cụ thể] gặp [failure F].
Nếu loại bỏ hoặc thay đổi X trong khi giữ các điều kiện khác ổn định,
thì [chỉ báo/kết quả dự đoán] sẽ thay đổi.
~~~

Ví dụ:

~~~text
Khi test chạy với hơn 8 worker,
database connection pool bị cạn vì mỗi worker giữ connection lâu hơn dự kiến,
khiến request tạo đơn hàng chờ connection vượt 5 giây
và test timeout.
Nếu giảm số worker xuống 4 hoặc tăng pool capacity trong môi trường thử nghiệm,
thời gian chờ connection của request phải giảm.
~~~

Giả thuyết này có thể kiểm tra bằng connection pool metrics, request trace và thử nghiệm thay đổi một biến. Nếu pool wait không tăng ở các failure, giả thuyết bị suy yếu hoặc bị bác bỏ.

### 7.1. Phân biệt quan sát và diễn giải

| Phát biểu | Loại |
|---|---|
| Test timeout sau 5.000 ms | Quan sát |
| Database pool wait ghi nhận 4.8 giây | Quan sát |
| Pool wait khiến test timeout | Giả thuyết nhân quả |
| Giảm worker làm pool wait giảm trong điều kiện tương đương | Kết quả can thiệp hỗ trợ giả thuyết |

Trong báo cáo, đánh dấu rõ đâu là dữ kiện, đâu là diễn giải. Không viết giả thuyết như một sự thật đã xác nhận.

### 7.2. Xếp hạng giả thuyết

Có thể đánh giá mỗi giả thuyết theo:

- Mức phù hợp với timeline.
- Có bằng chứng về cơ chế hay chưa.
- Có log/trace thuộc đúng request và attempt không.
- Có giải thích được cả failure lẫn pass không.
- Có giả thuyết cạnh tranh nào phù hợp hơn không.
- Có phép thử phân biệt được các giả thuyết không.

Không cần gán điểm số chính xác nếu dữ liệu không đủ. Một bảng định tính như mạnh/vừa/yếu và lý do thường trung thực hơn một con số phần trăm tùy ý.

## 8. Kiểm tra giả thuyết bằng can thiệp có kiểm soát

Quan sát cho biết điều gì đã xảy ra. Can thiệp giúp kiểm tra liệu thay đổi một yếu tố có làm thay đổi kết quả theo dự đoán không.

### 8.1. Thay đổi một biến tại một thời điểm

Nếu nghi ngờ số worker gây cạn connection pool:

1. Giữ nguyên code, JDK, browser, test data và dependency version.
2. Chạy ở mức song song hiện tại và ghi pool wait.
3. Giảm worker count, giữ các điều kiện còn lại ổn định.
4. Lặp đủ số lần để quan sát failure rate và phân phối latency.
5. Khôi phục worker count ban đầu để kiểm tra kết quả có quay lại không.

Nếu giảm worker làm failure giảm và tăng worker làm failure quay lại, giả thuyết được hỗ trợ. Nhưng cần xem liệu thay đổi worker có đồng thời thay đổi tải service, scheduling hoặc dữ liệu dùng chung không.

### 8.2. Reproduction và rollback

Với giả thuyết deploy gây lỗi:

- Dùng cùng test data và môi trường để chạy version nghi vấn.
- Chạy version trước đó trong điều kiện tương đương.
- Giữ các dependency/config khác không đổi.
- So sánh request trace, error rate và trạng thái trung gian.
- Nếu an toàn, lặp lại chuyển version để kiểm tra kết quả.

Rollback làm lỗi biến mất là bằng chứng hỗ trợ, nhưng không tự chứng minh bản deploy là nguyên nhân duy nhất nếu rollback đồng thời thay đổi config, cache hoặc dữ liệu.

### 8.3. Negative control

Negative control là test hoặc chỉ báo không nên bị ảnh hưởng nếu giả thuyết đúng. Ví dụ, nếu nghi ngờ một endpoint checkout thay đổi, kiểm tra một endpoint không dùng cùng code path. Nếu cả hai cùng fail, cần xem lại giả thuyết riêng cho checkout và tìm nguyên nhân chung như network hoặc database.

Chọn control có điều kiện tương đồng. Một endpoint không dùng cùng dependency không phải lúc nào cũng là control phù hợp.

### 8.4. Không thay nhiều yếu tố cùng lúc

Nếu vừa đổi JDK, tăng timeout, giảm worker, đổi database image và sửa test data rồi lỗi biến mất, nhóm chưa biết yếu tố nào đã tạo khác biệt. Hãy tách các thay đổi thành những phép thử riêng hoặc thiết kế ma trận thử nghiệm có kiểm soát.

### 8.5. An toàn khi can thiệp

Thực hiện can thiệp trên môi trường test cô lập. Không gây tải, kill service hoặc thay đổi production để chứng minh giả thuyết nếu chưa có quy trình cho phép. Khi không thể can thiệp trực tiếp, dùng replay, staging hoặc dữ liệu lịch sử phù hợp và nêu rõ giới hạn suy luận.

## 9. Counterfactual: điều gì sẽ xảy ra nếu nguyên nhân không xuất hiện?

Counterfactual là câu hỏi về kết quả trong tình huống đối chứng: nếu yếu tố X không xảy ra, liệu test có vẫn fail không?

Không thể quan sát cùng một test attempt vừa có vừa không có deploy hoặc restart. Vì vậy, counterfactual được ước lượng bằng:

- Chạy lại trong môi trường tương đương nhưng bỏ yếu tố nghi vấn.
- So sánh các attempt gần nhau có điều kiện giống nhau.
- Replay request hoặc test data trong môi trường cô lập.
- Dùng feature flag để bật/tắt một thay đổi trong cùng phiên bản.
- Khôi phục version/config trước đó và kiểm tra kết quả.

### 9.1. Counterfactual không phải tưởng tượng tùy ý

Không nên viết “nếu không deploy thì test chắc chắn pass” chỉ vì test fail ngay sau deploy. Cần có dữ liệu từ lần chạy version cũ, thử nghiệm rollback hoặc một nhóm control đủ tương đồng.

### 9.2. Giới hạn của so sánh trước/sau

So sánh trước và sau deploy có thể bị ảnh hưởng bởi traffic, thời gian trong ngày, cache warm-up, dữ liệu test, runner image hoặc các thay đổi đồng thời. Ghi nhận các khác biệt này và tránh khẳng định nhân quả mạnh hơn dữ liệu hỗ trợ.

## 10. Phân tích flaky test bằng tư duy nhân quả

Flaky test có thể pass hoặc fail khi code và điều kiện có vẻ không đổi. Điều đó không có nghĩa lỗi ngẫu nhiên không có nguyên nhân; thường có yếu tố biến thiên chưa được kiểm soát hoặc quan sát.

### 10.1. Các yếu tố biến thiên thường gặp

- Scheduling và mức song song.
- Race condition giữa thread hoặc process.
- Test data dùng chung.
- Thứ tự test và state còn sót.
- Timing, sleep cố định và eventual consistency.
- Network latency hoặc service dependency.
- Browser rendering, animation và font loading.
- Clock, timezone, locale và random seed.
- Retry hoặc cleanup không hoàn chỉnh.

### 10.2. Ghi lại điều kiện của từng attempt

Với mỗi attempt, giữ:

- Run ID, test ID, worker ID và attempt ID.
- Test order và shard.
- Random seed nếu có.
- Số worker và mức song song.
- JDK, browser, OS, container image.
- Locale, timezone và clock source.
- Test data namespace.
- Dependency version và feature flag.
- Log, trace và failure timestamp.

Nếu không lưu các điều kiện này, hai lần chạy có vẻ giống nhau nhưng thực tế có thể khác môi trường.

### 10.3. Lặp lại có mục tiêu

Lặp test trong cùng điều kiện giúp ước lượng failure rate. Sau đó thay đổi một yếu tố nghi vấn như worker count, seed hoặc thứ tự test để kiểm tra cơ chế. Không dùng retry tự động để che failure; giữ lại kết quả từng attempt.

### 10.4. Đừng kết luận chỉ vì retry pass

Nếu attempt đầu fail và attempt sau pass, điều đó chứng minh kết quả không ổn định trong các lần thực thi đã quan sát. Nó chưa chỉ ra nguyên nhân là network, race condition hay test data. Cần so sánh log và điều kiện giữa hai attempt.

## 11. Ví dụ phân tích các tình huống thường gặp

### 11.1. Test fail ngay sau deploy

**Quan sát:** sau khi deploy version 4.8.2, test checkout bắt đầu timeout.

**Giả thuyết cạnh tranh:**

1. Code mới làm request chậm.
2. Cấu hình connection pool thay đổi cùng deploy.
3. Traffic tăng trùng thời điểm.
4. Test runner được chuyển sang image mới.

**Bằng chứng cần lấy:** image digest, config revision, request trace, pool wait, runner image và kết quả test trên version trước.

**Phép thử:** giữ runner và tải tương đương, chạy cùng test với version trước và version mới; so sánh config hiệu lực và trace. Nếu version mới làm pool wait tăng trong cùng điều kiện, cơ chế được hỗ trợ.

### 11.2. Test timeout cùng lúc container restart

**Quan sát:** test timeout lúc 14:02:10; container restart count tăng trong cùng phút.

**Không đủ để kết luận:** dashboard chỉ hiển thị metric theo phút nên không biết restart xảy ra trước hay sau request.

**Bằng chứng cần lấy:** container event timestamp, pod/container ID, request correlation ID, test start/end và service log.

**Phép kiểm tra:** xác định request đang chạy trên instance nào; kiểm tra connection reset hoặc request failure có đúng lúc container dừng không. Nếu container restart sau khi test timeout, nó không giải thích được timeout đó.

### 11.3. CPU cao và test duration tăng

**Quan sát:** CPU runner tăng đồng thời với test duration.

**Giả thuyết:** CPU contention làm test chậm.

**Bằng chứng:** CPU throttling, run queue, process CPU, GC pause, worker count và thời gian các đoạn test.

**Phép thử:** chạy cùng suite trên runner có tài nguyên đủ và cùng image; giữ service dependency cố định. Nếu duration giảm cùng CPU throttling và các thành phần khác không đổi, giả thuyết được hỗ trợ.

### 11.4. Một test fail sau khi test khác chạy

**Quan sát:** test B fail thường xuyên khi chạy sau test A, nhưng pass khi chạy riêng.

**Giả thuyết:** test A để lại state hoặc dữ liệu khiến test B fail.

**Bằng chứng:** thứ tự test, namespace dữ liệu, transaction cleanup, static state, cache và log setup/teardown.

**Phép thử:** chạy B sau A, chạy B riêng, rồi chạy A với cleanup được xác minh trước B. Nếu chỉ tổ hợp A→B gây lỗi và cleanup đúng làm lỗi biến mất, có bằng chứng hỗ trợ quan hệ giữa state của A và failure của B.

### 11.5. Retry pass sau một network error

**Quan sát:** attempt đầu gặp connection reset, attempt sau pass.

**Giả thuyết:** network transient gây failure.

**Bằng chứng:** request ID, connection event, retry timing, service health, DNS/TLS log và network metrics.

**Phép thử:** kiểm tra tỷ lệ lỗi theo thời điểm và node; thử cùng request trên môi trường cô lập hoặc kiểm tra service/network trong khoảng xảy ra lỗi. Retry pass một lần chưa đủ để kết luận network là nguyên nhân gốc.

## 12. Phân biệt bằng chứng mạnh và yếu

Không phải mọi dữ liệu có giá trị như nhau. Bằng chứng càng gắn trực tiếp với request/test cụ thể và cơ chế càng rõ thì càng hữu ích.

| Bằng chứng | Giá trị thường có | Giới hạn |
|---|---|---|
| Hai metric cùng tăng theo phút | Tín hiệu tương quan | Không xác định request hay chiều tác động |
| Event deploy xuất hiện trước failure | Trình tự thời gian | Có thể có thay đổi đồng thời |
| Log cùng correlation ID cho thấy request bị từ chối bởi dependency | Liên kết trực tiếp hơn | Cần xác minh log đầy đủ và đúng nguồn |
| Trace thể hiện span downstream chờ đến timeout | Bằng chứng về đường tác động | Có thể thiếu span hoặc sampling |
| Reproduction chỉ khi bật thay đổi nghi vấn | Bằng chứng can thiệp hỗ trợ | Cần kiểm soát biến khác |
| Rollback làm lỗi biến mất và reapply làm lỗi quay lại trong điều kiện tương đương | Bằng chứng nhân quả mạnh hơn | Vẫn cần kiểm tra thay đổi đồng thời |

### 12.1. Bằng chứng trực tiếp không đồng nghĩa bằng chứng tuyệt đối

Log có thể sai, thiếu hoặc được ghi ở tầng không đại diện cho sự kiện thực. Trace có thể bị sample; metric có thể được aggregate; event collector có thể nhận trễ. Kiểm tra nguồn, độ đầy đủ, clock và cách instrument trước khi dựa vào chúng.

### 12.2. Nhiều nguồn độc lập

Một giả thuyết được hỗ trợ tốt hơn khi các nguồn độc lập cùng chỉ về một cơ chế: test report, application trace, container event và phép thử có kiểm soát. Tuy nhiên, nhiều dashboard có thể cùng đọc từ một collector hoặc cùng một nguồn log; không coi chúng là nhiều bằng chứng độc lập chỉ vì xuất hiện trên nhiều màn hình.

## 13. Quy trình phân tích nguyên nhân có thể lặp lại

Một quy trình thực tế:

1. **Mô tả failure:** test nào, attempt nào, expected và actual là gì?
2. **Đóng băng bằng chứng:** lưu report, log, trace, artifact và metadata trước cleanup.
3. **Dựng timeline:** chuẩn hóa UTC, xác định clock skew và phân biệt event time với ingest time.
4. **Xác định đường đi:** request, service, container, database hoặc message nào tham gia?
5. **Liệt kê giả thuyết:** bao gồm nguyên nhân chung, yếu tố gây nhiễu và quan hệ ngược.
6. **Viết cơ chế:** mô tả từng bước từ yếu tố nghi vấn đến failure.
7. **Tìm dữ liệu phân biệt:** xác định bằng chứng nào sẽ ủng hộ hoặc bác bỏ mỗi giả thuyết.
8. **So sánh control:** tìm lần pass hoặc môi trường tương đương.
9. **Can thiệp an toàn:** thay đổi một biến, replay hoặc rollback trong môi trường phù hợp.
10. **Đánh giá kết quả:** xem dự đoán có xảy ra và có giải thích được failure không.
11. **Ghi mức độ chắc chắn:** xác nhận, khả năng cao, chưa đủ bằng chứng hoặc bị bác bỏ.
12. **Theo dõi sau sửa:** chạy regression và quan sát xem failure có quay lại trong điều kiện tương tự không.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Test failure được ghi nhận"] --> B["Bảo toàn log, trace và metadata"]
    B --> C["Dựng timeline và đường đi request"]
    C --> D["Liệt kê giả thuyết cạnh tranh"]
    D --> E["Xác định cơ chế và dự đoán"]
    E --> F["So sánh pass/fail và control"]
    F --> G["Thử nghiệm hoặc can thiệp có kiểm soát"]
    G --> H{"Bằng chứng có hỗ trợ giả thuyết?"}
    H -->|Có| I["Ghi nguyên nhân với mức tin cậy"]
    H -->|Không| J["Bác bỏ hoặc điều chỉnh giả thuyết"]
    J --> D
    I --> K["Sửa, regression và theo dõi"]
~~~

Không phải failure nào cũng cần thực hiện mọi bước. Với lỗi assertion đơn giản và tái lập ổn định, có thể đủ bằng chứng từ test report và code path. Với lỗi phân tán hoặc flaky hiếm, cần nhiều bước hơn.

## 14. Ghi kết luận và mức độ tin cậy

Báo cáo failure analysis cần phân biệt dữ kiện, giả thuyết, phép kiểm tra và kết luận. Tránh viết “nguyên nhân là X” nếu mới có hai timestamp gần nhau.

### 14.1. Mẫu báo cáo

~~~text
Failure:
  Test:
  Run ID / Attempt ID:
  Expected:
  Actual:

Observed facts:
  - ...

Timeline:
  - UTC time / source / event

Hypotheses:
  - H1:
  - H2:

Evidence:
  - Supporting:
  - Contradicting:
  - Missing:

Validation:
  - Controlled change or reproduction:
  - Result:

Conclusion:
  - Confirmed / likely / inconclusive / rejected
  - Causal mechanism:
  - Confidence and limitations:

Follow-up:
  - Fix:
  - Regression coverage:
  - Monitoring:
~~~

### 14.2. Mức độ kết luận

- **Đã xác nhận:** có bằng chứng trực tiếp về cơ chế và phép kiểm tra có kiểm soát phù hợp.
- **Khả năng cao:** nhiều nguồn bằng chứng nhất quán, cơ chế hợp lý nhưng chưa thể can thiệp hoặc còn một số yếu tố chưa loại trừ.
- **Chưa đủ bằng chứng:** chỉ có tương quan, timeline chưa rõ hoặc giả thuyết cạnh tranh chưa được phân biệt.
- **Bị bác bỏ:** dự đoán của giả thuyết không xảy ra hoặc bằng chứng mâu thuẫn với cơ chế đề xuất.

Không cần gán xác suất phần trăm nếu không có mô hình dữ liệu hỗ trợ. Ghi rõ giới hạn giúp người đọc không hiểu mức tin cậy thành chắc chắn tuyệt đối.

### 14.3. Ghi cả bằng chứng phản bác

Một báo cáo tốt ghi lại dữ liệu không phù hợp với giả thuyết chính. Ví dụ, nếu deploy được cho là nguyên nhân nhưng cùng version vẫn pass trên runner tương đương, cần nêu rõ và điều tra yếu tố khác. Chỉ lưu bằng chứng ủng hộ dễ tạo thiên kiến xác nhận.

## 15. Những sai lầm thường gặp

- **Hai sự kiện xảy ra gần nhau nên kết luận có quan hệ nhân quả:** tương quan thời điểm chỉ là tín hiệu ban đầu.
- **Không kiểm tra thứ tự thực tế:** event time, log time và ingest time có thể khác nhau.
- **Dùng timestamp từ nhiều máy như một đồng hồ tuyệt đối:** clock skew làm sai timeline.
- **Chỉ xem metric aggregate:** không biết request/test cụ thể nào bị ảnh hưởng.
- **Bỏ qua nguyên nhân chung:** tải nền có thể ảnh hưởng cả metric và test.
- **Nhầm hậu quả thành nguyên nhân:** retry có thể là phản ứng với latency chứ không phải nguồn gây latency.
- **Chỉ đọc log của failure:** không biết sự kiện đó cũng xuất hiện ở lần pass hay không.
- **Viết giả thuyết không thể bác bỏ:** không có dự đoán thì không thể kiểm tra.
- **Thay nhiều biến cùng lúc:** không biết thay đổi nào làm kết quả khác đi.
- **Coi retry pass là bằng chứng nguyên nhân:** chỉ chứng minh kết quả không ổn định qua các attempt.
- **Dùng rollback đơn lẻ làm kết luận cuối:** rollback có thể thay đổi nhiều yếu tố cùng lúc.
- **Bỏ qua trace sampling và log loss:** thiếu dữ liệu không chứng minh sự kiện không xảy ra.
- **Không ghi bằng chứng phản bác:** dễ rơi vào thiên kiến xác nhận.
- **Khẳng định quá mức:** báo cáo không thể hiện giới hạn và mức tin cậy.
- **Không theo dõi sau sửa:** chưa biết nguyên nhân đã được loại bỏ hay chỉ tạm thời biến mất.

## Checklist phân biệt tương quan và nguyên nhân

- [ ] Failure được định danh bằng run, test, worker và attempt.
- [ ] Log/report/trace được bảo toàn trước cleanup.
- [ ] Timestamp UTC, event time và ingest time được phân biệt.
- [ ] Clock skew giữa runner và service đã được xem xét.
- [ ] Timeline có nguồn và correlation ID cho từng sự kiện quan trọng.
- [ ] Đường đi request hoặc luồng bất đồng bộ đã được xác định.
- [ ] Giả thuyết mô tả cơ chế từ sự kiện đến failure.
- [ ] Nguyên nhân chung, confounder và quan hệ ngược đã được cân nhắc.
- [ ] Có so sánh với lần pass hoặc control tương đương.
- [ ] Có dự đoán cụ thể có thể kiểm tra và bác bỏ.
- [ ] Can thiệp chỉ thay đổi biến cần kiểm tra trong môi trường phù hợp.
- [ ] Kết quả thử nghiệm được lặp lại đủ để đánh giá.
- [ ] Bằng chứng ủng hộ và phản bác đều được ghi nhận.
- [ ] Kết luận có mức tin cậy và giới hạn rõ ràng.
- [ ] Regression test và theo dõi sau sửa đã được xác định.

## Kết luận

Sự kiện xảy ra cùng thời điểm với test failure chỉ cho biết nơi nên bắt đầu điều tra. Để kết luận nguyên nhân, cần dựng timeline đáng tin cậy, nối sự kiện bằng request/test identity, chỉ ra cơ chế tác động và kiểm tra các giả thuyết cạnh tranh. So sánh với lần pass, dùng control và can thiệp có kiểm soát giúp đánh giá điều gì thực sự làm thay đổi kết quả. Khi bằng chứng chưa đủ, hãy ghi rõ “chưa đủ bằng chứng” thay vì biến tương quan thành nguyên nhân. Cách làm này giúp báo cáo failure analysis có thể kiểm tra, tái lập và hữu ích cho việc sửa lỗi cũng như ngăn lỗi quay lại.
