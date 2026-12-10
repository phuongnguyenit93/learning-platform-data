# Lỗi xác định, lỗi theo xác suất và cách giữ khả năng tái hiện

Fault injection là cách chủ động đưa một lỗi có kiểm soát vào hệ thống để kiểm tra phản ứng của dịch vụ, cơ chế phát hiện, cô lập lỗi, failover và phục hồi. Một thử nghiệm chỉ có giá trị khi nhóm biết chính xác lỗi nào đã được đưa vào, tác động đến phạm vi nào, xảy ra trong điều kiện nào và kết quả được đo ra sao. Hai cách tạo lỗi thường dùng là **lỗi xác định (deterministic fault)** và **lỗi theo xác suất (probabilistic fault)**. Lỗi xác định giúp tái tạo một tình huống cụ thể; lỗi theo xác suất giúp khám phá hành vi trong nhiều lần thử và điều kiện biến thiên gần với vận hành thực tế hơn.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là chọn đúng mô hình tiêm lỗi, mô tả đầy đủ tham số, kiểm soát tính ngẫu nhiên và lưu bằng chứng để một lần thử có thể được tái hiện, so sánh và điều tra khi phát hiện lỗi.

## 1. Fault injection và các khái niệm liên quan

Trong kỹ thuật độ tin cậy, cần phân biệt ba khái niệm:

- **Fault (lỗi tiềm ẩn hoặc nguyên nhân lỗi):** nguyên nhân có thể dẫn đến hành vi sai, ví dụ packet loss, cấu hình sai, process bị dừng hoặc dependency phản hồi chậm.
- **Error (trạng thái sai bên trong):** trạng thái hệ thống bị lệch khỏi trạng thái đúng, ví dụ dữ liệu trong bộ nhớ không nhất quán hoặc giao dịch bị đánh dấu sai.
- **Failure (hỏng chức năng quan sát được):** dịch vụ không thực hiện đúng chức năng đã cam kết, ví dụ request timeout, trả kết quả sai hoặc không thể hoàn tất giao dịch.

Fault injection chủ động tạo hoặc mô phỏng một fault để xem nó có lan thành error và failure hay không, cách hệ thống phát hiện và giới hạn tác động, cũng như cách hệ thống trở lại trạng thái đúng. Một fault có thể được tiêm mà không gây failure nếu cơ chế dự phòng hoạt động. Ngược lại, failure có thể xảy ra do nhiều fault kết hợp hoặc do một lỗi tiềm ẩn không được tiêm trực tiếp.

Ví dụ, nhóm làm một dependency phản hồi chậm hơn bình thường. Nếu timeout, circuit breaker và fallback hoạt động đúng, người dùng vẫn có thể hoàn tất chức năng cốt lõi. Mục tiêu không phải chỉ xác nhận dependency đã chậm, mà là kiểm tra hệ thống có giữ SLI/SLO và dữ liệu đúng trong điều kiện đó không.

## 2. Lỗi xác định (deterministic fault)

Lỗi xác định là lỗi được kích hoạt theo một điều kiện, thời điểm, mục tiêu và cường độ đã định trước. Khi môi trường và trạng thái ban đầu tương đương, cùng một cấu hình thử nghiệm sẽ đưa lỗi vào cùng vị trí theo quy tắc đã mô tả.

Ví dụ:

- Dừng một application instance được chỉ định sau khi baseline hoàn tất 5 phút.
- Làm một dependency trả độ trễ cố định 800 ms trong 60 giây.
- Từ chối kết nối tới một endpoint thử nghiệm trong một cửa sổ thời gian xác định.
- Làm một consumer tạm dừng xử lý để kiểm tra queue backlog và khả năng drain.
- Chuyển một node database sang trạng thái không sẵn sàng theo kịch bản đã định.

### 2.1. Khi nào nên dùng lỗi xác định?

Lỗi xác định phù hợp khi cần kiểm chứng một giả thuyết cụ thể hoặc tái hiện một lỗi đã quan sát. Ví dụ: “Nếu primary database mất kết nối, replica được promote và luồng tạo đơn phục hồi trong RTO; không có giao dịch đã xác nhận bị mất.”

Ưu điểm:

- Dễ biết lỗi được tiêm vào lúc nào, ở đâu và với cường độ nào.
- Dễ so sánh trước/sau một thay đổi cấu hình hoặc bản phát hành.
- Thuận lợi khi debug vì điều kiện thử có thể được lặp lại.
- Phù hợp để xác minh kill switch, timeout, circuit breaker, failover và runbook.

Giới hạn:

- Có thể bỏ qua các tổ hợp lỗi hiếm hoặc thứ tự sự kiện bất ngờ.
- Một lịch tiêm lỗi cố định có thể không phản ánh biến thiên về tải và thời điểm trong vận hành.
- Kết quả đạt ở một kịch bản không chứng minh hệ thống chịu được mọi lỗi tương tự với mọi cường độ.

### 2.2. Mô tả một deterministic fault

Một định nghĩa đủ rõ cần có:

| Thành phần | Nội dung cần chốt | Ví dụ |
|---|---|---|
| Target | Thành phần, instance, dependency hoặc luồng bị tác động | `payment-adapter-test-2` |
| Fault type | Loại lỗi | Tăng latency |
| Trigger | Điều kiện bắt đầu | Sau khi baseline đạt ổn định và có marker `RUN-42` |
| Start time | Mốc bắt đầu hoặc sự kiện kích hoạt | 300 giây sau khi bắt đầu tải |
| Duration | Thời lượng lỗi | 60 giây |
| Intensity | Mức độ tác động | Thêm 800 ms vào mỗi response trong phạm vi |
| Scope | Request, tenant, instance hay vùng nào bị ảnh hưởng | Chỉ traffic test của tenant riêng |
| Recovery | Cách kết thúc và hoàn nguyên | Tự gỡ fault sau 60 giây, xác minh latency trở về baseline |

Không mô tả kịch bản bằng câu chung chung như “làm mạng chậm”. Cần nêu latency tăng bao nhiêu, có jitter hay không, tỷ lệ request bị ảnh hưởng, phạm vi và thời gian. Với lỗi dừng tiến trình, cần nêu rõ tiến trình nào, điều kiện dừng, cách khởi động lại và cách xác minh trạng thái sau khi quay lại.

## 3. Lỗi theo xác suất (probabilistic fault)

Lỗi theo xác suất được kích hoạt theo một xác suất hoặc phân bố đã định. Mỗi lần chạy có thể tạo ra chuỗi sự kiện khác nhau, ngay cả khi dùng cùng một cấu hình tổng thể. Cách này hữu ích để kiểm tra hệ thống trong nhiều tổ hợp và thứ tự lỗi, đặc biệt khi lỗi hiếm hoặc tải có tính biến thiên.

Ví dụ:

- 1% request trong nhóm thử nghiệm bị timeout ngẫu nhiên.
- Mỗi lần gửi message có xác suất 0,5% bị giao trễ hoặc cần retry.
- Mỗi phút có xác suất 0,02 xảy ra một lần ngắt kết nối ngắn.
- Độ trễ dependency được lấy từ phân bố uniform trong khoảng 100–500 ms.
- Trong một lần chạy dài, xác suất một instance bị dừng tại mỗi cửa sổ 10 phút được đặt theo mô hình thử nghiệm.

Một cấu hình xác suất phải chỉ rõ đơn vị áp dụng, xác suất hoặc phân bố, giới hạn cường độ, thời gian hoạt động và quy tắc lấy mẫu. Chỉ ghi “random packet loss” hoặc “random latency” là chưa đủ để tái hiện hay giải thích kết quả.

### 3.1. Bernoulli fault theo từng request

Nếu mỗi request có xác suất độc lập `p` bị fault, mô hình Bernoulli có thể dùng để chọn request bị ảnh hưởng. Với `N` request, số request bị fault kỳ vọng là:

\[
E[F] = Np
\]

Xác suất không có request nào bị fault là:

\[
P(F=0) = (1-p)^N
\]

Do đó, xác suất có ít nhất một request bị fault là:

\[
P(F\geq 1) = 1-(1-p)^N
\]

Ví dụ, nếu `p = 0.01` và thử 100 request độc lập, số lỗi kỳ vọng là 1; nhưng xác suất thực tế không có lỗi nào vẫn khoảng 36,6%. Vì vậy, một lần chạy ngắn có thể không kích hoạt lỗi dù xác suất được cấu hình khác 0. Khi tăng số request, xác suất quan sát ít nhất một lỗi tăng lên.

Mô hình Bernoulli chỉ phù hợp nếu giả định độc lập hợp lý. Trong thực tế, packet loss hoặc dependency outage có thể xảy ra theo cụm, khiến nhiều request liên tiếp cùng bị ảnh hưởng. Khi cần mô phỏng lỗi theo burst, phải dùng mô hình có tương quan hoặc các khoảng outage, không giả định mỗi request là một phép thử độc lập.

### 3.2. Lỗi theo xác suất trên đơn vị thời gian

Một số lỗi được mô tả theo tần suất sự kiện trong thời gian, chẳng hạn số lần gián đoạn ngắn trong một giờ. Nếu giả định sự kiện đến theo quá trình Poisson với tốc độ trung bình \(\lambda\) sự kiện trên một đơn vị thời gian, xác suất có ít nhất một sự kiện trong khoảng \(t\) là:

\[
P(F\geq 1\text{ trong }t) = 1-e^{-\lambda t}
\]

Ví dụ, mô hình thử có tốc độ trung bình 2 lần gián đoạn mỗi giờ. Trong 30 phút, xác suất có ít nhất một sự kiện là \(1-e^{-1}\), xấp xỉ 63,2%. Đây là mô hình thống kê minh họa, không phải dự báo tự nhiên nếu dữ liệu thực tế có burst, chu kỳ hoặc nguyên nhân chung.

### 3.3. Chọn phân bố cho cường độ fault

Với các biến liên tục như latency hoặc thời gian outage, cần chọn phân bố phù hợp với mục tiêu. Ví dụ:

- **Uniform:** mọi giá trị trong một khoảng có xác suất như nhau; phù hợp khi muốn phủ đều một dải thử nghiệm đã chọn.
- **Normal:** giá trị tập trung quanh trung bình; cần giới hạn hoặc xử lý giá trị âm nếu đại lượng không thể âm.
- **Log-normal:** phù hợp với một số đại lượng dương có đuôi phải dài, như thời gian xử lý hoặc độ trễ có một số trường hợp rất lớn.
- **Exponential:** có thể mô hình hóa thời gian giữa các sự kiện trong một số quá trình có tỷ lệ xảy ra không đổi.

Không chọn phân bố chỉ vì công cụ hỗ trợ. Hãy dựa trên dữ liệu vận hành, cơ chế lỗi cần mô phỏng hoặc giả thuyết thử nghiệm. Nếu chưa có dữ liệu, ghi rõ phân bố là giả định và dùng nó để khám phá độ nhạy, không tuyên bố rằng nó đại diện chính xác cho sản xuất.

## 4. So sánh deterministic và probabilistic fault

| Tiêu chí | Lỗi xác định | Lỗi theo xác suất |
|---|---|---|
| Cách kích hoạt | Theo trigger, thời điểm và tham số cố định | Theo xác suất, phân bố hoặc lịch ngẫu nhiên có kiểm soát |
| Chuỗi sự kiện | Lặp lại được nếu điều kiện tương đương | Có thể khác giữa các lần chạy |
| Mục tiêu phù hợp | Xác minh một hành vi hoặc tái hiện một lỗi cụ thể | Khám phá nhiều tổ hợp và hành vi trong biến thiên |
| Khả năng debug | Thường dễ cô lập nguyên nhân | Cần lưu seed và quyết định tiêm lỗi để giải thích |
| Phân tích kết quả | So sánh trực tiếp với tiêu chí dự kiến | Cần nhiều lần chạy hoặc phân tích phân bố |
| Rủi ro diễn giải | Khái quát quá mức từ một tình huống | Nhầm một lần chạy không kích hoạt lỗi với bằng chứng hệ thống chịu lỗi |

Hai cách không loại trừ nhau. Một chương trình thử nghiệm thường dùng lỗi xác định trước để xác minh cơ chế và sau đó dùng lỗi xác suất để khám phá những lịch sự kiện rộng hơn. Khi probabilistic test phát hiện một lỗi, nhóm nên chuyển chuỗi sự kiện gây lỗi thành một deterministic replay để điều tra và xác nhận bản sửa.

## 5. Khả năng tái hiện (reproducibility), lặp lại (repeatability) và độ ổn định

Các thuật ngữ này liên quan nhưng cần phân biệt:

- **Repeatability:** cùng nhóm, cùng thiết bị và điều kiện gần như giống nhau có thể lặp lại phép thử và thu kết quả tương tự.
- **Reproducibility:** một người hoặc môi trường khác có thể sử dụng mô tả, cấu hình và dữ liệu đã lưu để tái tạo thử nghiệm và kiểm tra kết quả.
- **Reliability của hệ thống:** khả năng hệ thống thực hiện đúng chức năng trong điều kiện và khoảng thời gian xác định; đây là thuộc tính đang được kiểm thử.

Một bài test có thể repeatable nhưng chưa reproducible nếu chỉ người viết test biết một cấu hình thủ công không được lưu. Một lỗi probabilistic có thể không tạo ra chuỗi giống hệt mỗi lần, nhưng vẫn reproducible ở mức phân bố nếu cùng mô hình, seed và quy trình sinh sự kiện được sử dụng. Cần nói rõ mục tiêu là tái tạo chính xác một lần chạy hay tái tạo đặc tính thống kê của nhiều lần chạy.

## 6. Seed ngẫu nhiên và giới hạn của việc dùng seed

Một bộ sinh số giả ngẫu nhiên (PRNG) tạo ra chuỗi số dựa trên trạng thái ban đầu gọi là **seed**. Nếu cùng thuật toán, cùng phiên bản và cùng seed, chuỗi số có thể được tái tạo. Đây là cách phổ biến để làm một bài probabilistic test có thể lặp lại.

Ví dụ cấu hình khái niệm:

```yaml
fault_profile:
  mode: probabilistic
  algorithm: seeded-prng
  seed: 481516
  target: payment-dependency-test
  fault:
    type: request-timeout
    probability: 0.01
  duration: 15m
  scope: test-tenant-only
```

Đây là cấu trúc minh họa, không phải cú pháp của một công cụ cụ thể. Báo cáo cần ghi thuật toán PRNG và phiên bản thư viện nếu chúng ảnh hưởng đến chuỗi kết quả.

### 6.1. Cùng seed chưa chắc tạo cùng hành vi hệ thống

Trong hệ thống concurrent hoặc phân tán, cùng seed không luôn bảo đảm cùng request bị ảnh hưởng. Thứ tự gọi PRNG có thể thay đổi do:

- Thứ tự thread hoặc coroutine chạy khác nhau.
- Request đến theo lịch khác do network hoặc load generator.
- Một nhánh code gọi thêm số ngẫu nhiên làm lệch chuỗi sau đó.
- Số lượng worker hoặc partition thay đổi.
- Phiên bản PRNG hoặc thư viện được nâng cấp.
- Scheduler, clock hoặc thứ tự message thay đổi.

Vì vậy, seed là một phần của bằng chứng tái hiện, không phải bằng chứng đầy đủ. Với lỗi cần debug chính xác, hãy lưu cả **fault decision log**: request/operation ID nào được chọn, loại lỗi, tham số, thời điểm bắt đầu/kết thúc và kết quả áp dụng. Có thể dùng log này để replay cùng quyết định tiêm lỗi mà không cần phụ thuộc vào thứ tự PRNG.

### 6.2. Phân biệt seed với dữ liệu đầu vào

Seed điều khiển chuỗi số ngẫu nhiên, nhưng không tái tạo toàn bộ môi trường. Muốn tái hiện, cần lưu thêm dataset version, workload profile, thứ tự operation, cấu hình, phiên bản phần mềm, topology và trạng thái ban đầu. Nếu một lần chạy dùng dữ liệu khác hoặc cache khác, cùng seed có thể tạo kết quả khác.

Không ghi seed hoặc token có thể dùng để truy cập môi trường thật vào nơi công khai nếu công cụ dùng seed kết hợp với dữ liệu bí mật. Seed thử nghiệm nên không chứa hoặc mã hóa thông tin xác thực.

## 7. Hồ sơ cần lưu để tái hiện một lần tiêm lỗi

Một hồ sơ thử nghiệm tốt cần đủ thông tin để người khác trả lời: điều gì được thử, hệ thống ở trạng thái nào, lỗi được áp dụng ra sao, kết quả được đo ở đâu và làm thế nào để chạy lại.

| Nhóm thông tin | Trường cần lưu |
|---|---|
| Nhận diện lần chạy | Run ID, người thực hiện, thời gian bắt đầu/kết thúc, mục tiêu và giả thuyết |
| Phần mềm | Commit/build, image digest, runtime, phiên bản dependency và test harness |
| Môi trường | Topology, region/zone, tài nguyên, network, quota và trạng thái dịch vụ nền |
| Cấu hình | Timeout, retry, pool, circuit breaker, autoscaling, replication và feature flag |
| Workload | Profile, tốc độ đến, độ đồng thời, thời lượng, seed dữ liệu và các ID cohort |
| Dữ liệu | Dataset version, manifest, số lượng, checksum, trạng thái và snapshot ban đầu |
| Fault | Loại, target, trigger, xác suất/phân bố, cường độ, scope, duration và cách cleanup |
| Randomness | Seed, thuật toán PRNG, phiên bản, fault decision log và thứ tự sự kiện nếu có |
| Quan sát | SLI/SLO, metric, log, trace, probe, đồng hồ và correlation ID |
| Kết quả | Failure observed, thời điểm, tác động, RTO/RPO, dữ liệu sai lệch và giới hạn |

Đối với thử nghiệm probabilistic, lưu cả cấu hình phân bố lẫn các sự kiện thực tế được sinh ra. Chỉ lưu `p=0.01` không cho biết request nào đã bị timeout trong lần chạy cụ thể.

## 8. Thiết lập baseline trước khi tiêm lỗi

Baseline là kết quả đo khi hệ thống vận hành trong điều kiện bình thường đã định nghĩa. Nó cung cấp mốc so sánh để xác định tác động do fault injection.

Trước khi tiêm lỗi:

1. Khởi tạo môi trường, phiên bản, cấu hình và dữ liệu theo manifest.
2. Xác minh health check, dependency và luồng nghiệp vụ quan trọng đang hoạt động.
3. Chạy workload nền trong thời gian warm-up đã định.
4. Ghi throughput, tỷ lệ thành công, latency p50/p95/p99, CPU, memory, pool, queue, replica lag và các chỉ số nghiệp vụ.
5. Xác minh số operation gửi, accepted, completed, failed và pending được đối chiếu hợp lý.
6. Chụp snapshot trạng thái ban đầu, lưu run ID và kiểm tra điều kiện dừng/cleanup.

Không nên bắt đầu tiêm lỗi khi baseline đã suy giảm hoặc có backlog chưa giải thích được. Nếu baseline không ổn định, kết quả sau injection sẽ khó quy nguyên nhân. Hãy khắc phục hoặc ghi rõ giới hạn trước khi tiếp tục.

### 8.1. Xác nhận trạng thái ban đầu

Trạng thái ban đầu cần bao gồm cả ứng dụng lẫn dữ liệu:

- Các instance và dependency cần thiết ở trạng thái sẵn sàng.
- Replica, quorum, quyền ghi và replication lag ở mức được chấp nhận.
- Queue depth, oldest message age và consumer lag đã được ghi lại.
- Không có migration, backup, deploy hoặc batch job ngoài kế hoạch đang chạy.
- Dữ liệu test đã qua kiểm tra bất biến; transaction marker và oracle đã được lưu.
- Probe, dashboard, log và trace hoạt động; đồng hồ được đồng bộ.

Đối với một số thử nghiệm, trạng thái không hoàn toàn rỗng là điều có chủ đích, chẳng hạn cần có backlog nền để kiểm tra drain. Khi đó, ghi chính xác giá trị ban đầu và bảo đảm nó được tái tạo trong lần chạy so sánh.

## 9. Thiết kế thử nghiệm kết hợp hai loại fault

Một trình tự hiệu quả là dùng deterministic fault để xác nhận hành vi cơ bản, rồi dùng probabilistic fault để kiểm tra biến thiên và tương tác.

### Bước 1: Nêu giả thuyết và tiêu chí

Ví dụ: “Khi payment dependency tăng latency, dịch vụ phải timeout trong giới hạn, không retry vô hạn, không tạo payment trùng và vẫn đáp ứng SLO của chức năng không phụ thuộc thanh toán.”

Nêu rõ SLI/SLO, phạm vi chức năng, điều kiện đạt/không đạt và các bất biến dữ liệu cần kiểm tra.

### Bước 2: Đo baseline

Chạy workload với dữ liệu và môi trường đã cố định. Xác minh các chỉ số và phép cân đối request. Lưu snapshot để so sánh.

### Bước 3: Tiêm lỗi xác định

Đưa một fault với target, trigger, intensity và duration cố định. Ví dụ thêm 800 ms latency cho dependency trong 60 giây. Quan sát timeout, retry, circuit breaker, latency người dùng, error rate và dữ liệu.

### Bước 4: Khôi phục và xác minh

Gỡ fault, xác minh dependency và dịch vụ trở về trạng thái bình thường, queue được drain, giao dịch được đối soát và không còn tác dụng phụ trùng. Lưu thời gian phục hồi và mọi sai lệch.

### Bước 5: Chạy fault theo xác suất

Sau khi cơ chế cơ bản đã rõ, dùng xác suất hoặc phân bố có kiểm soát để tạo nhiều lịch lỗi khác nhau. Chọn seed, số lần chạy và thời lượng dựa trên mục tiêu khám phá. Lưu seed và fault decision log cho từng lần.

### Bước 6: Tái hiện trường hợp bất thường

Nếu một lần chạy phát hiện failure, trích xuất chuỗi quyết định fault, workload, operation ID và trạng thái dữ liệu. Tạo một deterministic replay với cùng các sự kiện quan trọng để tái hiện lỗi và kiểm chứng bản sửa.

## 10. Ví dụ: tiêm lỗi cho dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng gọi payment dependency, database và message broker. Nhóm muốn kiểm tra timeout, retry, idempotency và khả năng duy trì chức năng tra cứu khi thanh toán suy giảm.

### 10.1. Baseline

Nhóm chuẩn bị dataset có đơn ở trạng thái `PENDING_PAYMENT`, `PAID` và các giao dịch đang đối soát. Mỗi logical operation có operation ID và idempotency key; oracle độc lập lưu kết quả mong đợi. Chạy workload bình thường và ghi:

- Tỷ lệ hoàn tất đúng và latency p95/p99 của luồng tạo đơn.
- Tỷ lệ thành công của chức năng tra cứu không phụ thuộc payment.
- Số attempt trên mỗi operation và retry rate.
- Connection pool, queue depth, consumer lag và database latency.
- Số đơn, payment reference và ledger entry sau khi đối soát.

Chỉ bắt đầu khi baseline ổn định và không còn operation unresolved từ lần chạy trước.

### 10.2. Deterministic fault

Thêm 800 ms vào mọi phản hồi của payment dependency trong 60 giây, chỉ với traffic của tenant kiểm thử. Fault bắt đầu sau khi run marker được ghi. Mục tiêu là kiểm tra timeout và circuit breaker.

Kết quả cần quan sát:

- Request tạo đơn có timeout theo cấu hình không?
- Retry có backoff và giới hạn không?
- Luồng tra cứu có tiếp tục đáp ứng SLO không?
- Một idempotency key có tạo nhiều payment reference không?
- Khi dependency hồi phục, operation pending có được xử lý đúng và queue có drain không?

### 10.3. Probabilistic fault

Trong một lần chạy riêng, chọn xác suất 1% request gọi payment bị timeout, với seed được lưu. Lặp lại qua nhiều seed để quan sát các vị trí lỗi khác nhau trong chuỗi thao tác. Nếu lỗi chỉ xuất hiện khi timeout xảy ra sau khi provider đã ghi nhận giao dịch nhưng trước khi client nhận response, cần giữ event log và operation ID để tái hiện đúng ranh giới đó.

Nhóm không kết luận hệ thống an toàn chỉ vì một seed không tạo ra duplicate payment. Cần kiểm tra số lần fault thực sự được kích hoạt, số operation đã đi qua tình huống rủi ro và kết quả sau nhiều lần chạy.

### 10.4. Tái hiện lỗi

Giả sử một seed tạo ra một trường hợp payment được provider xác nhận nhưng order service timeout trước khi ghi trạng thái. Nhóm lưu attempt ID, idempotency key, thời điểm, provider reference, thứ tự message và fault decision log. Sau đó dựng lại chuỗi sự kiện bằng deterministic fault để xác nhận lỗi và kiểm tra bản sửa deduplication.

## 11. Phân tích kết quả của probabilistic test

Một lần chạy không đủ để mô tả đầy đủ hành vi của một thử nghiệm xác suất. Cần báo số lần chạy, số request hoặc thời gian phơi nhiễm, số fault thực tế được kích hoạt, số failure quan sát được và khoảng biến thiên giữa các lần.

Ví dụ, nếu cấu hình xác suất fault là 1% trên mỗi request nhưng chỉ có 50 request, việc không thấy fault không phải bằng chứng mạnh rằng hệ thống không gặp lỗi. Theo mô hình Bernoulli độc lập, xác suất không có fault trong 50 request là:

\[
(1-0.01)^{50} \approx 60.5\%
\]

Như vậy, hơn một nửa số lần chạy với 50 request có thể không kích hoạt fault nào. Muốn đánh giá phản ứng, cần bảo đảm có đủ exposure hoặc dùng deterministic test để xác minh cơ chế trước.

### 11.1. Báo cáo xác suất và số lần thực tế

Luôn báo cả xác suất cấu hình và số lượng thực tế. Ví dụ:

| Chỉ số | Kết quả minh họa |
|---|---:|
| Số logical operation | 20.000 |
| Xác suất timeout cấu hình | 1% mỗi attempt |
| Số attempt thực tế | 20.450 |
| Số fault được kích hoạt | 207 |
| Số logical operation bị ảnh hưởng | 203 |
| Số operation unresolved sau deadline | 0 |
| Số tác dụng phụ trùng | 0 |

Các con số trên chỉ minh họa cách báo cáo. Số fault được kích hoạt có thể lệch quanh giá trị kỳ vọng do ngẫu nhiên. Cần phân biệt số attempt bị ảnh hưởng với số logical operation bị ảnh hưởng vì một operation có thể retry nhiều lần.

### 11.2. Nhiều lần chạy và độ tin cậy của kết luận

Chạy nhiều seed giúp khám phá các chuỗi khác nhau, nhưng số lần chạy phải phù hợp với rủi ro và chi phí. Ghi lại mọi lần chạy, kể cả lần không kích hoạt fault. Nếu chỉ chọn các lần có lỗi để báo cáo, nhóm sẽ tạo ra thiên lệch lựa chọn.

Khi báo tỷ lệ failure, nêu số lần thử và số failure, chẳng hạn 3 failure trên 10.000 operation có fault exposure. Có thể dùng khoảng tin cậy nhị thức để mô tả độ bất định; không báo một tỷ lệ phần trăm mà không kèm mẫu số. Với sự kiện hiếm, mẫu nhỏ thường tạo khoảng tin cậy rộng.

Nếu thử nghiệm có lỗi tương quan theo burst, không dùng công thức nhị thức độc lập để diễn giải. Hãy ghi mô hình burst hoặc cửa sổ outage và phân tích theo đơn vị sự kiện tương ứng.

## 12. Guardrail và kiểm soát phạm vi

Fault injection cần có giới hạn rõ để thử nghiệm không vượt khỏi phạm vi được phép. Trước khi chạy, xác định:

- Môi trường, tenant, instance hoặc nhóm request được phép tác động.
- Người sở hữu dịch vụ và người chịu trách nhiệm dừng thử nghiệm.
- Ngưỡng dừng theo error rate, latency, data integrity hoặc tác động ngoài phạm vi.
- Cơ chế kill switch để gỡ fault ngay lập tức.
- Thời hạn fault tối đa và hành vi tự hết hạn nếu bộ điều khiển bị mất kết nối.
- Quy trình cleanup, khôi phục dữ liệu và xác minh trạng thái sau thử nghiệm.
- Điều kiện để thử nghiệm trên môi trường sản xuất nếu có, bao gồm phê duyệt và kiểm soát tác động.

Không để fault controller trở thành dependency không thể dừng. Cơ chế hết hạn nên hoạt động an toàn nếu agent điều khiển bị mất kết nối. Tránh tạo lỗi trên một phạm vi rộng hơn mục tiêu, và không chạy fault đồng thời với deploy, migration hoặc maintenance không thuộc kịch bản đã định.

## 13. Checklist tái hiện và bằng chứng

Trước khi đánh dấu một thử nghiệm có thể tái hiện, xác minh các nhóm thông tin sau:

### Cấu hình và môi trường

- Build/commit, image, dependency và test harness version đã được lưu.
- Topology, replica, region/zone, tài nguyên và cấu hình quan trọng đã được ghi.
- Dataset version, manifest, seed và trạng thái ban đầu có thể khôi phục.
- Workload profile, tốc độ đến, độ đồng thời và thời lượng được cố định hoặc lưu rõ.

### Fault profile

- Loại fault, target, trigger, scope, intensity và duration được mô tả.
- Với probabilistic fault: xác suất/phân bố, đơn vị lấy mẫu, seed và thuật toán PRNG được lưu.
- Fault decision log ghi sự kiện thực tế đã được kích hoạt.
- Có timestamp, thứ tự sự kiện và operation/attempt ID liên quan.

### Quan sát và kết quả

- Baseline được xác nhận trước khi tiêm lỗi.
- SLI/SLO, metric, log, trace và probe có thể liên kết bằng run/correlation ID.
- Số fault được kích hoạt, số operation bị ảnh hưởng và trạng thái cuối được đối chiếu.
- RTO/RPO, queue drain, dữ liệu mất/trùng và tác dụng phụ được kiểm tra nếu thuộc phạm vi.
- Điều kiện dừng, cleanup và trạng thái sau thử nghiệm được ghi nhận.

## 14. Những sai lầm thường gặp

- **Gọi một lỗi là xác định nhưng không chốt target và thời điểm:** không thể biết lỗi đã được áp dụng ở đâu hoặc khi nào.
- **Chỉ ghi “random” mà không ghi xác suất/phân bố:** không thể giải thích mức exposure hoặc tái tạo phép thử.
- **Cho rằng cùng seed luôn tạo cùng chuỗi sự kiện:** concurrency, thứ tự gọi PRNG và phiên bản thư viện có thể làm chuỗi thay đổi.
- **Chỉ lưu seed, không lưu fault decision log:** khó replay đúng request và thứ tự gây lỗi.
- **Dùng xác suất thấp trong một lần chạy ngắn rồi kết luận đạt:** thử nghiệm có thể không kích hoạt fault nào.
- **Nhầm xác suất fault với tỷ lệ failure:** fault có thể được kích hoạt nhưng hệ thống vẫn xử lý đúng; cần đo failure riêng.
- **Không phân biệt request attempt với logical operation:** retry làm sai số lượng affected operation và duplicate side effect.
- **Không thiết lập baseline:** không biết trạng thái suy giảm có từ trước hay do injection.
- **Thay đổi môi trường giữa các lần chạy mà không ghi lại:** kết quả không còn so sánh được.
- **Không dừng hoặc cleanup fault đúng cách:** trạng thái sau thử nghiệm có thể ảnh hưởng lần chạy tiếp theo.
- **Khái quát quá mức từ một kịch bản:** một deterministic fault đạt không chứng minh mọi dạng lỗi tương tự đều an toàn.

## 15. Quy trình thực hiện một bài fault injection có thể tái hiện

1. **Chọn câu hỏi và phạm vi:** xác định luồng nghiệp vụ, SLI/SLO, dependency và loại failure cần khám phá.
2. **Chọn mô hình fault:** dùng deterministic để kiểm chứng hành vi cụ thể hoặc probabilistic để khám phá biến thiên; ghi lý do lựa chọn.
3. **Chốt profile:** target, trigger, intensity, duration, probability/distribution, seed, scope và cleanup.
4. **Chuẩn bị trạng thái ban đầu:** phiên bản, cấu hình, workload, dataset, dependency, queue và replica ở trạng thái đã định.
5. **Đo baseline:** xác minh health, SLI, latency, throughput, dữ liệu và phép đối chiếu request.
6. **Kích hoạt fault:** ghi thời điểm, fault decision, operation ID và phạm vi thực tế.
7. **Quan sát phản ứng:** đo phát hiện, cô lập, fallback, retry, failover, error rate, backlog và correctness.
8. **Gỡ lỗi và phục hồi:** xác minh fault đã hết, dependency bình thường, queue drain và dữ liệu nhất quán.
9. **Tái hiện nếu phát hiện lỗi:** dùng decision log hoặc chuỗi sự kiện đã lưu để dựng deterministic replay.
10. **Báo cáo:** ghi kết quả, số lần chạy, exposure, seed, giới hạn và hành động tiếp theo.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn giả thuyết và SLI/SLO] --> B[Chọn deterministic hoặc probabilistic]
    B --> C[Chốt fault profile và seed]
    C --> D[Khởi tạo môi trường, dữ liệu và workload]
    D --> E[Đo baseline và xác nhận trạng thái]
    E --> F[Tiêm lỗi có kiểm soát]
    F --> G[Thu decision log và quan sát phản ứng]
    G --> H[Cleanup, phục hồi và đối soát]
    H --> I{Có failure cần tái hiện?}
    I -->|Có| J[Replay chuỗi lỗi theo cách xác định]
    I -->|Không| K[Báo cáo kết quả và giới hạn]
    J --> K
```

## 16. Tiêu chí hoàn tất và báo cáo

Một báo cáo fault injection có thể kiểm tra lại cần có:

- Giả thuyết, luồng nghiệp vụ và SLI/SLO cần bảo vệ.
- Loại fault và lý do chọn deterministic hoặc probabilistic.
- Target, trigger, scope, intensity, duration và cách cleanup.
- Với lỗi xác suất: xác suất/phân bố, đơn vị lấy mẫu, seed, PRNG version và số fault thực tế.
- Baseline, trạng thái ban đầu, phiên bản, cấu hình, workload và dataset.
- Run ID, timestamp, operation/attempt ID, fault decision log và telemetry liên quan.
- Số request/operation được gửi, tiếp nhận, hoàn thành, thất bại, pending và unresolved.
- Tác động đến SLI/SLO, dữ liệu, retry, failover, RTO/RPO và thời gian phục hồi.
- Số lần chạy, số fault exposure, failure quan sát được và giới hạn thống kê.
- Kết quả cleanup, trạng thái cuối và cách tái hiện lỗi nếu có.

Kết luận phải phân biệt rõ “fault đã được kích hoạt”, “failure đã quan sát” và “dịch vụ vẫn đáp ứng mục tiêu”. Nếu xác suất fault là 1% nhưng lần chạy không kích hoạt fault, không thể dùng kết quả đó để kết luận cơ chế chịu lỗi đã được kiểm tra. Nếu fault đã kích hoạt nhưng không có failure, hãy ghi bằng chứng cho thấy cơ chế bảo vệ nào đã hoạt động.

Lỗi xác định và lỗi theo xác suất bổ sung cho nhau. Deterministic fault giúp xác minh một tình huống rõ ràng và tạo đường tái hiện để debug; probabilistic fault giúp khám phá biến thiên và các tổ hợp sự kiện khó dự đoán. Khi lưu đầy đủ môi trường, trạng thái ban đầu, workload, seed, quyết định tiêm lỗi và telemetry, nhóm có thể tái tạo trường hợp bất thường, so sánh bản sửa và đưa ra kết luận có căn cứ về độ tin cậy của hệ thống.
