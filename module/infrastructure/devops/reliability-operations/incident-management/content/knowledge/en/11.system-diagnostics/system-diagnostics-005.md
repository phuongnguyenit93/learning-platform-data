# So sánh nhóm bị ảnh hưởng với nhóm hoạt động bình thường

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định **nhóm bị ảnh hưởng** và **nhóm đối chứng đang hoạt động bình thường** dựa trên một hành trình người dùng, cùng định nghĩa kết quả thành công/thất bại.
- Chọn nhóm so sánh phù hợp theo region, phiên bản, route, tính năng, phương thức thanh toán, tải và thời điểm; nhận diện nguy cơ **khác biệt về cơ cấu người dùng** hoặc hạ tầng.
- So sánh tỷ lệ thành công, số lỗi tuyệt đối, độ trễ, throughput, saturation và trạng thái nghiệp vụ bằng metrics, logs, traces; kiểm tra số mẫu và chất lượng telemetry.
- Sử dụng **chênh lệch giữa nhóm**, **chênh lệch trước–sau** và **chênh lệch của các chênh lệch** như công cụ suy luận có điều kiện, không nhầm tương quan với chứng minh nguyên nhân.
- Đưa kết quả so sánh vào điều phối Incident Command, giảm thiểu an toàn, truyền thông rõ mức chắc chắn, xác nhận khôi phục và cải tiến postmortem/runbook/diễn tập.

## 1. Câu hỏi chẩn đoán: vì sao chỉ một nhóm gặp lỗi?

Trong một sự cố dịch vụ, dashboard tổng có thể báo tỷ lệ lỗi 2%. Nhưng nếu 2% đó đều thuộc nhóm người dùng không thể hoàn tất thanh toán, tác động đối với nhóm này có thể rất lớn. Cùng thời điểm, một nhóm khác vẫn hoàn thành checkout bình thường. **Khác biệt giữa hai nhóm** là cơ hội khoanh vùng nguyên nhân và cũng là cơ sở để chọn biện pháp giảm thiểu có phạm vi phù hợp.

Ví dụ: sau khi bật một phiên bản mới cho một phần lưu lượng, người dùng trong nhóm canary timeout khi thanh toán, còn nhóm stable không thấy lỗi tương tự. Thay vì kết luận ngay “bản mới gây lỗi”, đội cần kiểm tra hai nhóm có thật sự tương đương hay không, khác nhau ở yếu tố nào, và telemetry có phản ánh cùng một bước nghiệp vụ không.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, cách so sánh này phục vụ **chẩn đoán có căn cứ và quản lý tác động**: phát hiện, xác định mức độ nghiêm trọng, phân công người điều tra trong Incident Command, chọn giảm thiểu, đo phục hồi và lưu thông tin cho postmortem không đổ lỗi. Nếu người dùng đang chịu ảnh hưởng lớn, công việc so sánh có thể diễn ra **song song** với biện pháp giảm thiểu đã được đánh giá an toàn.

> **Nguyên tắc:** Chỉ gọi một nhóm là “đối chứng” khi bạn đã kiểm tra nó có điều kiện đủ giống nhóm bị ảnh hưởng để kết quả mang ý nghĩa. “Không có alert” chỉ là tín hiệu ban đầu, chưa chứng minh nhóm đó hoạt động bình thường.

### 1.1. Phân biệt ba loại nhóm

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Nhóm bị ảnh hưởng (affected cohort)** | Tập người dùng/request/giao dịch chịu tác động của sự cố | Checkout đi qua release canary v4.6 tại region A |
| **Nhóm đối chứng (comparison cohort)** | Tập đủ giống nhóm bị ảnh hưởng nhưng **không chịu yếu tố nghi ngờ**, dùng để đối chiếu | Checkout cùng route, vùng và phương thức thanh toán nhưng vẫn ở stable v4.5 |
| **Nhóm kiểm tra âm (negative control)** | Tập hoặc chỉ số được dự đoán **không** chịu tác động nếu giả thuyết đúng | Tỷ lệ xem sản phẩm thành công, không gọi payment-adapter |

Nhóm đối chứng cần có hoạt động và lượng dữ liệu đủ tin cậy. Negative control hữu ích để phát hiện một sự cố rộng hơn dự đoán hoặc lỗi đo lường, nhưng chưa đủ để kết luận nguyên nhân.

Không chọn nhóm bằng chính kết quả cần giải thích theo kiểu “request lỗi” so với “request không lỗi” rồi nói “lỗi chỉ xảy ra ở nhóm lỗi”. Thay vào đó, xác định **đặc điểm phơi nhiễm** (*exposure*) độc lập với outcome: version, rollout bucket, cấu hình, region, cụm phụ thuộc hoặc cờ tính năng.

## 2. Chọn nhóm có thể so sánh được

### 2.1. Bắt đầu từ cùng một hành trình và điều kiện thành công

Ví dụ checkout có các bước: xác nhận giỏ → đặt lệnh thanh toán → xác thực với nhà cung cấp → ghi trạng thái đơn → gửi kết quả. **Thành công** có thể được định nghĩa là đơn hoàn thành trạng thái nghiệp vụ hợp lệ trong thời hạn đã thống nhất.

Nếu nhóm canary chỉ được đo bằng HTTP `200`, còn nhóm stable đo bằng trạng thái order cuối, hai tỷ lệ không thể đặt cạnh nhau. Tương tự, một nhóm chứa nhiều giao dịch thanh toán quốc tế phức tạp hơn nhóm kia thì p95 cao chưa chắc do lỗi release.

Ghi rõ:

- **Đơn vị phân tích:** request, logical operation, checkout attempt, đơn hàng hay người dùng. Một người dùng retry năm lần không nên mặc nhiên được coi là năm người dùng độc lập.
- **Tử số và mẫu số:** thành công/thất bại được đếm như thế nào? Có yêu cầu chưa có trạng thái cuối không?
- **Thời điểm hình thành cohort:** trước khi outcome xảy ra hay sau đó? Có tránh được việc chỉ đếm các request đã hoàn tất không?
- **Thời gian quan sát:** cùng cửa sổ và thời gian đủ dài cho luồng xử lý bất đồng bộ.
- **Phạm vi kỹ thuật:** route, region, version, service, kênh, phương thức thanh toán và tài nguyên chia sẻ.

### 2.2. Bảng kiểm tra độ tương đương

| Yếu tố | Câu hỏi đối chiếu | Rủi ro nếu khác nhau |
| --- | --- | --- |
| **Route và mục tiêu nghiệp vụ** | Cả hai nhóm có cùng thao tác và điều kiện hoàn thành không? | So hai quy trình khác nhau, kết luận sai về lỗi |
| **Kênh và client** | Web/mobile, phiên bản SDK, timeout phía client tương tự không? | Client cũ timeout trước khi server trả lời |
| **Khu vực và mạng** | Có cùng vùng, đường mạng, CDN hoặc ISP không? | Khác biệt mạng bị gán nhầm cho release |
| **Phương thức hoặc phân khúc** | Loại thanh toán, kích thước đơn, người dùng mới/cũ tương đương không? | Tỷ lệ lỗi nền và phân bố độ trễ vốn khác nhau |
| **Phiên bản và feature flag** | Biến cần kiểm tra có được ghi nhãn chính xác theo request không? | Nút canary/stable lẫn nhau do routing hoặc cache |
| **Tải và mức bão hòa** | RPS, concurrency, dữ liệu nóng, resource limit và autoscaling có khác không? | Cùng code nhưng tải/capacity khác |
| **Hạ tầng chia sẻ** | Hai nhóm có dùng chung DB, queue, provider, cache hoặc connection pool không? | Lỗi của nhóm A lan sang B, làm nhóm B không còn “bình thường” |
| **Chất lượng telemetry** | Cùng instrumentation, sampling, đơn vị, timestamp và pipeline không? | So sự khác biệt trong cách đo thay vì hành vi hệ thống |
| **Số lượng mẫu** | Đủ mẫu để đánh giá tỷ lệ và p95/p99 không? | Số ít request tạo dao động lớn |

Cố gắng **giữ các yếu tố giống nhau, chỉ thay đổi yếu tố đang điều tra**. Không phải lúc nào có thể chọn đối chứng hoàn hảo: khi chỉ region A bị lỗi và region B là ứng viên đối chứng, hai vùng có thể khác traffic, phụ thuộc hoặc cấu hình. Ghi rõ khác biệt còn tồn tại thay vì xóa khỏi báo cáo.

### 2.3. Nhóm đối chứng cũng có thể bị “nhiễm”

Nếu canary làm DB chung bão hòa, stable cũng chậm. Khi đó dùng stable làm “nhóm bình thường” có thể **đánh giá thấp** tác động thực của canary. Một provider chung chậm có thể làm cả hai nhóm lỗi, khiến so sánh theo version không phân biệt được provider incident.

Đây là hiện tượng **spillover/interference**. Hãy hỏi:

- Hai nhóm có dùng chung tài nguyên nào dễ bão hòa?
- Canary làm tăng retry, fan-out hoặc queueing tác động lên nhóm stable không?
- Có traffic shifting hoặc autoscaling trong lúc incident làm phân bố hai nhóm thay đổi không?
- Nhóm stable thật sự không bị phơi nhiễm thay đổi nghi ngờ, hay có request bị route nhầm?

Nếu đối chứng bị ảnh hưởng, cần chọn nguồn so sánh khác, mô tả tác động theo tài nguyên chia sẻ hoặc chỉ báo kết quả chưa kết luận. Không tuyên bố “không có vấn đề” vì cả hai nhóm tương đương nhau khi **cả hai cùng xấu đi**.

## 3. Đọc sự khác biệt bằng số liệu: tỷ lệ, quy mô và thời gian

### 3.1. Bảng số liệu phải có tử số và mẫu số

Giả sử cùng một cửa sổ 10 phút có:

| Cohort | Thành công trong cửa sổ | Tổng hành trình đủ điều kiện đánh giá | Tỷ lệ thành công |
| --- | ---: | ---: | ---: |
| Canary A | 840 | 1.000 | **84,0%** |
| Stable B | 3.948 | 4.000 | **98,7%** |

Chênh lệch tỷ lệ thành công:

```text
84,0% - 98,7% = -14,7 điểm phần trăm
```

Canary thấp hơn stable **14,7 điểm phần trăm**, không phải “thấp hơn 14,7% tương đối”. Nếu nói giảm tương đối, phải dùng mẫu số 98,7% và nêu công thức riêng. Nên trình bày cả **số thất bại**: A có 160 trường hợp không thành công, B có 52 trường hợp không thành công, dù B có số hành trình lớn gấp bốn lần.

Chú ý định nghĩa “đủ điều kiện đánh giá”: với checkout xử lý bất đồng bộ, cần lấy cohort đã bắt đầu đủ lâu để quan sát đến hạn hoàn thành, hoặc dùng chỉ số SLI đã chuẩn hóa theo start-time. Các giao dịch còn pending không được tự động biến thành “thành công”; trong một số SLI, quá hạn chính là thất bại.

### 3.2. So theo thời gian để tránh nhầm khác biệt nền

Hai nhóm có thể khác sẵn từ trước. Ví dụ nhóm mobile cấu hình cũ vốn có tỷ lệ thành công thấp hơn web một chút; khi không có thông tin trước sự cố, khác biệt quan sát được dễ bị nhầm là do sự cố.

Một cách đơn giản là so **thay đổi trước–sau của từng nhóm**, rồi lấy hiệu hai thay đổi. Ví dụ số liệu giả định:

| Cohort | Trước rollout | Sau rollout | Thay đổi |
| --- | ---: | ---: | ---: |
| Canary-eligible A | 99,2% (992/1.000) | 84,0% (840/1.000) | **−15,2 điểm %** |
| Stable B | 99,0% (3.960/4.000) | 98,7% (3.948/4.000) | **−0,3 điểm %** |

Chênh lệch của các chênh lệch (*difference-in-differences*, DiD) là:

```text
DiD = (84,0 - 99,2) - (98,7 - 99,0)
    = -15,2 - (-0,3)
    = -14,9 điểm phần trăm
```

Đây là **ước lượng chênh lệch thay đổi của A so với B**. Nó hữu ích để loại bớt biến động chung, nhưng **không tự động là hiệu ứng nhân quả**. Muốn diễn giải nhân quả cần các giả định mạnh, đặc biệt rằng nếu không có thay đổi nghi ngờ, xu hướng của hai nhóm sẽ tương tự nhau (*parallel trends*), không có tác động lan giữa nhóm, không có yếu tố khác chỉ tác động A cùng thời điểm và phân bổ cohort không đổi bất thường.

Trong ví dụ, **A là nhóm được đánh dấu canary-eligible từ trước rollout**. Trước rollout, cả A và B chạy bản stable; sau rollout chỉ A nhận bản mới. Nếu chọn A bằng cách “những request đã chạy v4.6”, nhóm A sẽ không tồn tại đúng nghĩa trong khoảng trước rollout, khiến phép so trước–sau kém nhất quán. Vì vậy, nên dùng một assignment ID ổn định hoặc cohort được xác định từ trước.

### 3.3. Khi nào không nên dùng DiD?

Không áp dụng một công thức như bằng chứng đủ mạnh khi:

- Không có dữ liệu nền hoặc các đường xu hướng trước sự cố đi khác nhau.
- Release rollout cùng lúc với việc chuyển region, thay đổi traffic source hay phương thức thanh toán.
- Nhóm stable cùng chịu lỗi vì chung DB/provider nên không còn là đối chứng không bị tác động.
- Kích thước mẫu nhỏ, phân đoạn được chọn sau khi nhìn thấy lỗi, hoặc instrumentation thay đổi cùng release.
- Tín hiệu đo là một tỷ lệ trên các request hoàn tất, còn request timeout/pending bị thiếu khỏi mẫu.

Trong trường hợp đó, hãy mô tả **khác biệt quan sát được**, kiểm tra các yếu tố gây nhiễu và sử dụng thêm trace, log, configuration diff, hướng thay đổi sau giảm thiểu. Không bắt buộc phải có kết luận nhân quả định lượng trong giai đoạn khẩn cấp.

### 3.4. Đừng bỏ qua độ tin cậy thống kê

Tỷ lệ lỗi 50% trên hai request khác với tỷ lệ 5% trên 20.000 request. Khi các nhóm có kích thước rất khác nhau hoặc tỷ lệ lỗi nhỏ, luôn hiển thị **count và rate**, chọn khoảng đủ mẫu và xem độ biến thiên trước đó.

Có thể dùng khoảng tin cậy hoặc kiểm định thống kê khi điều kiện lấy mẫu phù hợp. Tuy nhiên, trong distributed systems request không luôn độc lập (nhiều retry từ một người dùng hoặc nhiều request trên cùng instance). Bất kỳ khoảng tin cậy nào cũng cần gắn với **đơn vị phân tích**, cách lấy mẫu và khả năng tương quan giữa các quan sát. Không đặt kết luận “đã chắc chắn” chỉ vì đồ thị của một nhóm đẹp hơn.

## 4. Phân tích cùng vấn đề ở các lớp quan sát

Chỉ số thành công chỉ cho thấy **ai bị ảnh hưởng**. Muốn hiểu **vì sao**, cần tìm chỗ hành vi hai nhóm bắt đầu khác nhau.

| Lớp | So sánh A/B cần làm | Dấu hiệu hỗ trợ |
| --- | --- | --- |
| **Hành trình người dùng** | Tỷ lệ hoàn thành cuối, bỏ cuộc, timeout, retry từ client | Lỗi tập trung ở bước xác nhận thanh toán, không phải chọn hàng |
| **API entrypoint** | Route, status code, p95/p99, RPS, concurrency | A chậm ở `POST /checkout`; B ổn định |
| **Traces** | Span nào dài hơn, số lần gọi, critical path, lỗi ở cạnh nào | A chờ lấy kết nối payment-adapter nhiều hơn B |
| **Service/resource** | Connection pool, queue, CPU, GC, lock, saturation | Pool wait A tăng trong khi provider RTT không tăng |
| **Downstream** | Latency và lỗi của DB, broker, third-party provider | Provider phản hồi nhanh khi request được gửi đi |
| **Thay đổi** | Release/config/flag/routing chỉ có ở A | Bản mới có giới hạn pool thấp hơn, thời điểm khớp |
| **Negative control** | Hành trình không đi qua phụ thuộc nghi ngờ | Xem sản phẩm bình thường ở cả A và B |

### 4.1. So request tương đương thay vì chọn trace thuận ý

Một trace lỗi của A và một trace tốt của B chưa đủ đại diện. Hãy lấy **một tập** request theo cùng route, payment method, region, loại client và khoảng thời gian; có cả thành công lẫn lỗi trong từng nhóm nếu có.

Khi đọc trace, lưu ý:

- Span cha chậm có thể chỉ đang **chờ downstream**; nhìn span con và thời gian chờ trước khi quy nguyên nhân.
- Các span song song chồng lấp, không thể cộng tất cả thời gian span con thành latency tổng.
- Traces có thể lấy mẫu theo quy tắc khác nhau giữa version; không có span không chứng minh không có lời gọi.
- Retry có thể nhân số span mà không nhân số hành trình; cần đo **attempts trên logical operation**.
- Một request thất bại trước khi có server log có thể chỉ xuất hiện trong client telemetry.

Nếu cả A và B cùng có p95 cao nhưng user-success giảm mạnh hơn ở A, vấn đề có thể nằm ở timeout threshold/client hoặc một nhánh phụ thuộc chỉ A sử dụng. Ngược lại, nếu p95 giống nhau nhưng A lỗi nghiệp vụ nhiều hơn, cần xem kết quả nghiệp vụ và error types thay vì chỉ tối ưu latency.

### 4.2. Chọn metric theo cohort một cách nhất quán

Ví dụ Prometheus dưới đây chỉ minh họa. Tên metric/label cần điều chỉnh theo hệ thống thật; chỉ dùng khi mỗi request đã được gắn đúng `region` và `cohort` từ thời điểm nhận vào.

```promql
# Tỷ lệ HTTP 5xx theo cohort trong 5 phút
sum by (region, cohort) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, cohort) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Ở đây hai vế cùng giữ label `region` và `cohort` nên phép chia ghép đúng các tập nhãn. Nếu một cohort không có chuỗi 5xx, kết quả có thể **không xuất hiện** thay vì hiển thị 0; cần dựng zero-fill có kiểm soát hoặc kiểm tra số đếm thô, không đánh đồng missing với zero. Metric 5xx không đo được toàn bộ thất bại nghiệp vụ, client abandon hoặc trạng thái pending.

```promql
# p95 latency theo cohort, giả định classic histogram đơn vị giây
histogram_quantile(
  0.95,
  sum by (le, region, cohort) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api",
      route="/checkout"
    }[5m])
  )
)
```

Cần xem số lượng request cùng p95. Không lấy trung bình p95 của A và B thành p95 chung; muốn gộp thì tổng hợp các bucket đúng cách và tính lại quantile. Nếu số mẫu nhỏ, độ ổn định của p95 có thể rất thấp.

```promql
# Số request mỗi phút theo cohort để đọc mẫu số và biến động traffic
60 * sum by (region, cohort) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout"
  }[5m])
)
```

Lưu ý: thống kê HTTP dùng **request** làm đơn vị. Nếu người dùng retry hoặc client timeout, request count không bằng số checkout logic. Để đo hành trình, thiết kế riêng metric hoàn tất/trễ theo cohort bắt đầu và định nghĩa success; không suy success nghiệp vụ chỉ từ mã HTTP.

### 4.3. Kết hợp business SLI với kỹ thuật

Với những luồng bất đồng bộ, số đơn hàng bắt đầu, hoàn tất, thất bại, chờ xử lý và đã quá hạn cần được đọc theo cùng cohort. Ví dụ dashboard có thể cho thấy HTTP 202 của cả A và B giống nhau, trong khi A có nhiều order ở trạng thái pending quá SLA. Khi đó biểu đồ API sẽ làm mất triệu chứng chính.

Định nghĩa một phép đo theo **cohort start-time**: những checkout bắt đầu trong cửa sổ T, quan sát đến hạn kết thúc; số đủ điều kiện làm mẫu số, số hoàn thành đúng hạn làm tử số. Điều này tránh thiên lệch khi chỉ đếm “giao dịch đã hoàn thành” và bỏ sót phần còn pending.

Cần tránh đưa order ID, PAN, token thanh toán, email hoặc dữ liệu cá nhân lên dashboard có quyền xem rộng. Dùng định danh tương quan đã được bảo vệ và phân quyền thích hợp.

## 5. Quy trình chẩn đoán A/B trong một incident

```mermaid
flowchart TD
    A[Phát hiện hành trình lỗi] --> B[Đo impact và severity theo user SLI]
    B --> C[Định nghĩa exposure và cohort A]
    C --> D[Chọn cohort B đủ tương đương]
    D --> E{B có thật sự bình thường và không bị spillover?}
    E -- Không/chưa rõ --> F[Chọn đối chứng khác hoặc ghi giới hạn]
    F --> D
    E -- Có --> G[So user outcome, count, error, latency]
    G --> H[So trước/sau, kiểm tra workload và telemetry]
    H --> I[Traces, logs, config diff để tìm điểm phân kỳ]
    I --> J[Giả thuyết có dự đoán và phản chứng]
    J --> K[Giảm thiểu an toàn theo IC/runbook]
    K --> L[Theo dõi cả A, B và tác động chung]
    L --> M[Đối soát trạng thái cuối và xác nhận phục hồi]
```

Quy trình này có thể lặp lại hoặc rút ngắn tùy severity; **giảm thiểu không nhất thiết phải đợi tất cả bước chẩn đoán hoàn thành**. Với sự cố lan rộng, IC có thể kích hoạt rollback đã được đánh giá an toàn, đồng thời giao người khác theo dõi cohort và lưu bằng chứng.

### Bước 1. Viết mô tả tác động có định danh nhóm

Ví dụ: “Từ khoảng 15:03, checkout hoàn tất đúng hạn giảm trong nhóm canary-eligible A ở region A, trong khi nhóm stable B cùng route và payment method chưa có suy giảm tương tự. Chưa xác định ảnh hưởng ở vùng khác.”

Đánh dấu các phần **đã xác minh**, **ước tính** và **chưa biết**. Không tự gán mức SEV từ một ngưỡng chung; áp dụng quy định severity của tổ chức.

### Bước 2. Chọn exposure và tập so sánh

Nếu nghi release v4.6, phân nhóm theo assignment được tạo trước khi phục vụ request, không theo lỗi thành công/thất bại. Ghi rõ phần trăm rollout, sticky routing, cờ tính năng và khả năng request đổi đường phục vụ. So đặc tính đầu vào; nếu A chứa người dùng đơn hàng lớn còn B chứa đơn nhỏ, tách tiếp các nhóm tương ứng hoặc ghi giới hạn của so sánh.

### Bước 3. Xác nhận B thật sự khỏe

Đo success nghiệp vụ, error, p95, backlog và các vấn đề xuất hiện trong khoảng trước–sau T0. B bình thường theo HTTP nhưng có queue pending là **đối chứng không đáng tin cho business success**. Kiểm tra phụ thuộc chia sẻ và tác động gián tiếp từ A.

### Bước 4. So cùng khoảng và làm rõ biến gây nhiễu

Kiểm tra rate/count từng cohort, chọn cửa sổ tương đương. Đặt event time và deploy effective time lên cùng timeline, xem log ingest lag, trace sampling, resource limits và autoscaling. Giữ cả các chỉ số không đổi như một dạng bằng chứng, nhưng không biến “không thấy log” thành “không có lỗi” khi nguồn thiếu dữ liệu.

### Bước 5. Tìm điểm phân kỳ rồi viết giả thuyết

Ví dụ:

> Nếu bản v4.6 khiến connection pool của `payment-adapter` chờ lâu ở nhóm A, thì nhóm A có acquire time và pending wait cao hơn B, trong khi thời gian xử lý thực của provider sau khi lấy được kết nối không tăng tương ứng. Nếu pool metric không đổi trong A, nhưng RTT provider tăng đồng thời ở A/B có cùng phương thức, giả thuyết này yếu đi.

Điều quan trọng là giả thuyết phải có **dự đoán phân biệt** và **điều kiện làm yếu**. Sự khác biệt giữa A và B chỉ khoanh vùng cơ chế, chưa tự động chứng minh release là nguyên nhân.

### Bước 6. Chọn giảm thiểu và đo ảnh hưởng sau hành động

Nếu đủ bằng chứng và runbook cho phép, IC có thể quyết định tạm dừng rollout, rollback canary hoặc tắt feature flag. Đánh giá khả năng tương thích schema, tác động đến giao dịch đang xử lý, idempotency, giới hạn tỷ lệ và khả năng chuyển lưu lượng vào stable. Không đổ toàn bộ traffic A sang B nếu B không đủ capacity.

Sau giảm thiểu, đo cả hai nhóm: A có hồi phục không, B có bị tăng tải/lỗi do chuyển traffic không, trạng thái pending có được xử lý không? Nếu cần, so xu hướng của một negative control để phát hiện vấn đề rộng hơn.

## 6. Case study giả định: chỉ nhóm canary checkout bị timeout

> **Tất cả tên phiên bản, thời gian và số liệu bên dưới là giả định**, dùng làm bài luyện cách so nhóm. Không lấy làm baseline/chuẩn vận hành thực tế.

### 6.1. Kiến trúc và rollout

Một nền tảng có luồng checkout: web → API gateway → `checkout-api` → `payment-adapter` → payment provider; đơn hàng được ghi trạng thái và thông báo sau khi xác nhận thành công.

```mermaid
flowchart LR
    U[Web checkout] --> R{Routing assignment}
    R -- A: canary --> CA[checkout-api v4.6]
    R -- B: stable --> CB[checkout-api v4.5]
    CA --> PA[payment-adapter canary pool]
    CB --> PB[payment-adapter stable pool]
    PA --> P[Nhà cung cấp thanh toán chung]
    PB --> P
    CA --> O[(order state)]
    CB --> O
```

Bộ định tuyến chia lưu lượng bằng **assignment ổn định**, nhóm A chiếm khoảng 20% và nhóm B khoảng 80% với cùng route, region, client và loại phương thức thanh toán. Trước rollout, **cả hai nhóm đều chạy v4.5**; sau rollout lúc **15:00**, A chuyển sang v4.6, B ở v4.5.

Khoảng **15:03**, tỷ lệ checkout hoàn tất đúng hạn của A giảm; cảnh báo tổng chỉ xuất hiện lúc **15:08** vì traffic của A là phần nhỏ tổng. T0 được ghi tạm thời là 15:02–15:04 theo SLI từng cohort. Incident Commander được kích hoạt theo mức ảnh hưởng thực tế và quy định tổ chức.

### 6.2. Bảng đo outcome và chênh lệch

Giả sử các tập checkout đã trưởng thành đủ thời gian để biết kết quả nghiệp vụ:

| Giai đoạn | Nhóm | Checkout đủ điều kiện | Hoàn tất đúng hạn | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| **Trước** | A canary-eligible (đang v4.5) | 1.000 | 992 | 99,2% |
| **Trước** | B stable (v4.5) | 4.000 | 3.960 | 99,0% |
| **Sau** | A canary (v4.6) | 1.000 | 840 | 84,0% |
| **Sau** | B stable (v4.5) | 4.000 | 3.948 | 98,7% |

Ở giai đoạn sau, tỷ lệ A thấp hơn B **14,7 điểm phần trăm**. Xét thay đổi trước–sau, A giảm **15,2 điểm phần trăm**, B giảm **0,3 điểm phần trăm**; chênh lệch của hai thay đổi là **−14,9 điểm phần trăm**. Đây là tín hiệu mạnh để **tập trung vào những gì khác giữa hai nhóm**, với điều kiện assignment và đặc tính traffic đủ ổn định.

Đội còn so:

| Telemetry giả định | Nhóm A sau rollout | Nhóm B sau rollout |
| --- | ---: | ---: |
| API checkout p95 | 6,2 giây | 0,9 giây |
| Tỷ lệ HTTP 5xx | 10,0% | 0,5% |
| p95 chờ lấy kết nối payment-adapter | 4,8 giây | 0,06 giây |
| p95 provider RTT sau khi có kết nối | 0,24 giây | 0,23 giây |
| Số checkout/giây đã chuẩn hóa theo capacity | Trong giới hạn dự kiến | Trong giới hạn dự kiến |

Tuy nhiên, phần lỗi HTTP 5xx **không bằng** phần không hoàn tất nghiệp vụ: có thể có client timeout và giao dịch pending không ghi thành 5xx. Chỉ số hoàn tất đầu-cuối vẫn là phép đo tác động quan trọng nhất.

### 6.3. Ba giả thuyết cạnh tranh

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng làm yếu |
| --- | --- | --- |
| **H1: lỗi cấu hình pool ở canary** | A chờ connection pool lâu; B không; provider RTT khi gọi được vẫn ổn | Pool acquire A bình thường, lỗi xảy ra trước bước payment |
| **H2: nhà cung cấp thanh toán suy giảm** | Cùng phương thức thanh toán, cả A và B đều thấy provider latency hoặc lỗi tăng | Provider RTT B ổn, A chủ yếu chờ pool nội bộ trước khi gửi |
| **H3: nhóm A nhiều giao dịch khó hơn** | A có cơ cấu payment method/order size/client khác B, khác biệt đã tồn tại trước rollout | Assignment cố định, phân bố đầu vào tương tự và A trước rollout gần B |

Các phép kiểm tra đầu tiên là dashboard pool theo version, trace mẫu cùng loại request và diff cấu hình release. Không tạo thêm thanh toán thật, không tăng retry/timeout vô điều kiện để “thử nghiệm”.

### 6.4. Kết luận ở mức bằng chứng cho phép

Đến **15:13**, các trace cho thấy A chờ connection pool kéo dài, trong khi lời gọi provider sau khi có kết nối vẫn nhanh tương tự B. Diff cấu hình xác nhận giới hạn kết nối của `payment-adapter` canary giảm từ **80 xuống 8** trên mỗi instance trong bản mới; traffic trên mỗi instance tương tự trước rollout. Metrics pending acquire requests cũng tăng ở A, phù hợp với cơ chế nghẽn tại pool.

Đội có cơ sở **ưu tiên H1**: khác biệt tồn tại đúng ở phần thay đổi, có cơ chế kỹ thuật, nhóm stable đối chứng tốt, không thấy provider RTT tăng chung. H2 và H3 yếu đi với các dữ liệu hiện có, nhưng không tuyên bố “chắc chắn 100%” hoặc gán lỗi cho cá nhân đã triển khai.

### 6.5. Giảm thiểu an toàn, quan sát cả hai nhóm

Lúc **15:16**, Incident Commander chọn **rollback riêng canary** về cấu hình/phiên bản đã biết an toàn theo runbook. Operations lead xác minh compatibility của thay đổi, ghi mốc hiệu lực và kiểm tra capacity B nếu routing chuyển lưu lượng. Communications lead cập nhật tình hình người dùng và mức chắc chắn của giả thuyết.

Từ **15:20–15:30**, giả định tỷ lệ thành công A trở lại khoảng **99,0%**, latency pool giảm, B vẫn gần baseline và không có dấu hiệu tăng tải bất thường. Đội tiếp tục kiểm tra backlog, giao dịch chưa rõ trạng thái, idempotency và thời gian hoàn tất nghiệp vụ. Chỉ xác nhận khôi phục khi **cả A và B** đáp ứng tiêu chí kết quả người dùng và không còn tác động tồn đọng vượt ngưỡng đã thống nhất.

Phục hồi sau rollback **ủng hộ liên hệ với thay đổi canary**, không chứng minh được toàn bộ câu chuyện nhân quả nếu còn yếu tố khác cùng xảy ra. Những câu hỏi sau incident có thể là: vì sao cấu hình pool giảm đến mức đó, tại sao kiểm tra capacity/canary guardrails không phát hiện sớm, và làm thế nào để rollback không dồn tải bất ngờ lên stable.

## 7. Cách truyền thông phát hiện theo nhóm

Khi chỉ một cohort bị lỗi, cần nói rõ **ai bị ảnh hưởng** để tránh các thông điệp kiểu “toàn bộ hệ thống thanh toán ngừng hoạt động”. Đồng thời, không kết luận quá sớm từ dashboard tổng rằng “chỉ 2% lỗi nên không nghiêm trọng” nếu nhóm chịu tác động có tỷ lệ thất bại cao.

**Bản cập nhật giả định lúc 15:11:**

> Từ khoảng 15:03, một phần người dùng web được phục vụ bởi nhóm checkout canary tại region A gặp timeout hoặc chưa hoàn tất thanh toán. Nhóm stable cùng hành trình chưa ghi nhận sự suy giảm tương tự ở thời điểm quan sát. Đội đang đối chiếu trace, tài nguyên kết nối và thay đổi release để khoanh vùng nguyên nhân; chưa có kết luận cuối. Incident Commander đang điều phối biện pháp giảm thiểu và tiếp tục cập nhật ảnh hưởng.

**Bản cập nhật giả định lúc 15:31:**

> Sau khi đưa nhóm canary về cấu hình đã biết an toàn, tỷ lệ hoàn tất checkout trong nhóm này trở gần baseline; nhóm stable vẫn hoạt động bình thường. Đội tiếp tục đối soát các giao dịch pending và theo dõi tính ổn định trước khi xác nhận phục hồi hoàn toàn. Dữ liệu hiện ủng hộ việc giới hạn connection pool ở canary là yếu tố góp phần trực tiếp.

Các bản cập nhật phải phân biệt **đã thấy**, **đang suy luận**, **đã làm** và **còn phải xác nhận**. Không chia sẻ định danh người dùng hoặc thông tin thanh toán trong kênh incident chung.

## 8. Các bẫy chẩn đoán theo cohort

| Bẫy | Vì sao làm sai kết luận | Cách khắc phục |
| --- | --- | --- |
| Chọn đối chứng chỉ vì “không có alert” | Alert có thể thiếu coverage hoặc ngưỡng khác | Kiểm tra business SLI, số mẫu, backlog và telemetry của B |
| Chia nhóm theo lỗi rồi giải thích lỗi bằng nhóm | Định nghĩa nhóm phụ thuộc outcome, kết luận vòng tròn | Chia theo exposure độc lập: assignment, version, region, flag |
| So request với logical operation | Retry làm tăng request count nhưng không tăng người dùng/đơn | Định nghĩa đơn vị và đo attempts trên mỗi operation |
| Chỉ nhìn tổng | Nhóm nhỏ lỗi nặng bị nhóm lớn khỏe che | Xem tổng lẫn phân đoạn có ý nghĩa |
| Coi A/B khác nhau là do release | A và B có thể khác client, traffic, provider, cấu hình | Kiểm tra độ tương đương, so trước–sau và bằng chứng cơ chế |
| Stable cũng dùng DB/provider chung | Spillover làm B chậm theo A, giảm tương phản | Kiểm tra shared dependencies và dùng thêm nguồn đối chứng khác |
| Lấy một trace lỗi của A và một trace tốt của B | Chọn mẫu có chủ đích tạo bias | Lấy tập request cùng loại, gồm thành công/thất bại; đối chiếu metric |
| Cửa sổ quá ngắn hoặc chưa “matured” | Pending chưa có trạng thái cuối, p95 dao động | Dùng cửa sổ/SLI đủ trưởng thành, count và baseline |
| Metric đổi nhãn hoặc sampling theo version | Sự khác biệt chỉ là instrumentation | Kiểm tra nguồn và nhãn, so thêm log, trace, outcome nghiệp vụ |
| Gộp p95 của nhiều nhóm bằng trung bình | Phép tính percentile không hợp lệ | Gộp histogram bucket rồi tính quantile nếu cần |
| Chuyển A sang B mà không tính capacity | Biện pháp giảm thiểu gây bão hòa stable | Phân tích tải, routing, guardrails và giới hạn chuyển lưu lượng |
| Tuyên bố root cause sau rollback | Có thể có biến đồng thời hoặc yếu tố khởi phát khác | Ghi mức tin cậy, cơ chế và việc cần xác minh trong postmortem |

## 9. Vai trò trong Incident Command và cải tiến sau sự cố

Khi điều tra nhiều cohort, mỗi vai trò cần biết cách dùng dữ liệu so sánh:

| Vai trò | Đầu ra quan trọng |
| --- | --- |
| **Incident Commander** | Mức ảnh hưởng theo cohort và tổng, ưu tiên giảm thiểu, người phụ trách thay đổi, quyết định khôi phục |
| **Investigator** | Định nghĩa A/B, độ tương đương, metrics/traces/logs, giả thuyết có dự đoán và yếu tố gây nhiễu |
| **Operations/Remediation lead** | Kiểm tra rollout/rollback, shared capacity, compatibility, guardrails và an toàn giao dịch |
| **Communications lead** | Mô tả nhóm bị tác động chính xác, dữ kiện đã xác minh, hành động và mức chắc chắn |
| **Scribe** | Timeline, assignment rule, cửa sổ dữ liệu, số mẫu/tỷ lệ, các nhóm được kiểm tra và kết quả sau hành động |

Đội nhỏ có thể kiêm vai trò; vẫn cần rõ người được thay đổi production và kênh ghi quyết định. Quan sát cohort có thể làm song song, còn các thao tác chuyển traffic hoặc rollback cần được điều phối để tránh thay đổi xung đột.

Postmortem không đổ lỗi nên ghi nhận điều kiện kỹ thuật khiến nhóm A chịu ảnh hưởng, quá trình phát hiện và giới hạn quan sát. Các cải tiến phù hợp với case study gồm: metric theo cohort, synthetic checkout có khả năng so kết quả, ngưỡng canary trên business SLI và pool waiting, kiểm tra giới hạn kết nối trong release, rollback playbook và diễn tập tình huống stable chịu áp lực do chuyển traffic.

Không nên ghi “cá nhân cấu hình sai” là lời giải thích cuối cùng. Cần tìm tại sao hệ thống cho phép cấu hình không phù hợp đi tới production mà guardrails không phát hiện đủ sớm.

## 10. Checklist dùng ngay khi trực on-call

- [ ] Đã xác định hành trình hỏng, kết quả nghiệp vụ, phạm vi và severity theo quy định.
- [ ] Đã định nghĩa cohort A theo **exposure độc lập với outcome** và ghi cách phân nhóm/assignment.
- [ ] Đã chọn B cùng route, region hoặc điều kiện tương đương; ghi các khác biệt chưa kiểm soát.
- [ ] Đã kiểm tra B thật sự khỏe qua business SLI, latency, lỗi, backlog và số mẫu.
- [ ] Đã kiểm tra tài nguyên/phụ thuộc dùng chung và nguy cơ spillover giữa A và B.
- [ ] Đã ghi tử số, mẫu số, thời điểm hình thành cohort và cửa sổ đủ để biết kết quả cuối.
- [ ] Đã so A/B trong cùng thời gian, đồng thời xem xu hướng trước–sau và traffic/capacity.
- [ ] Đã kiểm tra instrumentation, labels, clock skew, missing data, sampling và trace representativeness.
- [ ] Đã tìm điểm phân kỳ bằng metrics, traces, logs, config diff và nêu dấu hiệu bác bỏ giả thuyết.
- [ ] Trước giảm thiểu đã có owner, quyền hạn, guardrails, đường rollback và đánh giá sức chứa của nhóm còn lại.
- [ ] Sau hành động đã xác nhận **cả A và B** theo kết quả đầu-cuối, backlog và các giao dịch chưa rõ trạng thái.
- [ ] Đã ghi giới hạn suy luận, quyết định, timeline và việc cải tiến vào postmortem/runbook/diễn tập.

## 11. Bài tập tự kiểm tra

**Bài 1 — Nhóm đối chứng có thật sự tương đương?** Web checkout ở region A có lỗi 15%, mobile ở region B lỗi 1%. Có thể kết luận “web client gây lỗi” không?

**Gợi ý:** Chưa. Hai nhóm khác cả kênh lẫn region, có thể khác payment provider, latency mạng và người dùng. Nên đối chiếu web/mobile trong cùng region hoặc cùng một kênh giữa hai vùng, thêm phân đoạn phương thức thanh toán và version nếu có.

**Bài 2 — Nhóm stable bắt đầu chậm theo canary.** Sau rollout, A p95 tăng lên 7 giây, B tăng từ 0,9 lên 2,1 giây. Vì sao không nên xem B là “nhóm khỏe tuyệt đối”?

**Gợi ý:** Có thể cả hai cùng chịu tải từ DB/queue/provider; retry của A cũng có thể làm B chậm. Cần xem saturation/phụ thuộc chia sẻ, baseline B, negative control và nguồn đối chứng khác.

**Bài 3 — So sánh trước–sau.** A có success 99% trước rollout và 90% sau rollout. B có 98% trước và 96% sau. Chênh lệch thay đổi A so với B là bao nhiêu?

**Gợi ý:** A giảm 9 điểm %, B giảm 2 điểm %, nên chênh lệch của các chênh lệch bằng **−7 điểm phần trăm**. Kết quả chỉ mang ý nghĩa nhân quả nếu các giả định về xu hướng, độ tương đương và spillover đủ hợp lý.

**Bài 4 — Lỗi do đếm request.** Một người dùng retry checkout bốn lần, hệ thống ghi bốn HTTP 5xx. Nên đếm bốn người dùng thất bại hay một hành trình chưa hoàn tất?

**Gợi ý:** Tùy mục tiêu metric: HTTP request failure đếm bốn phản hồi, còn user journey failure nên gắn các attempts với một logical operation/người dùng hợp lệ. Cần định nghĩa rõ tử số/mẫu số và kiểm tra trạng thái nghiệp vụ cuối.

**Bài 5 — Giảm thiểu theo cohort.** A canary bị lỗi và nhóm B stable đang phục vụ 80% lưu lượng. Đội muốn lập tức chuyển toàn bộ A sang B. Cần xác minh gì?

**Gợi ý:** Capacity và saturation của B khi thêm tải, ảnh hưởng đến request đang xử lý, tính tương thích schema/message, idempotency, guardrails và quyền hạn thao tác. Theo dõi SLI của **cả A lẫn B** sau thay đổi.

**Bài 6 — Đã khôi phục chưa?** Sau rollback, cả A và B có HTTP 5xx gần bằng 0 nhưng vài trăm giao dịch A vẫn `pending`. Có thể đóng incident?

**Gợi ý:** Chưa đủ. Kiểm tra worker/queue, thời hạn nghiệp vụ, trạng thái giao dịch cuối, nguy cơ thanh toán trùng hoặc mất thông báo; xác nhận kết quả người dùng và các trường hợp tồn theo runbook trước khi công bố phục hồi hoàn toàn.

---

**Ghi nhớ:** So sánh nhóm bị ảnh hưởng với nhóm hoạt động bình thường là một công cụ chẩn đoán mạnh khi **nhóm được định nghĩa độc lập với outcome, đủ tương đương và được đo cùng cách**. Hãy xem cả quy mô tác động, khác biệt trước–sau, điểm phân kỳ kỹ thuật và nguy cơ phụ thuộc dùng chung. Dùng kết quả để ưu tiên giảm thiểu an toàn trong Incident Command, xác nhận khôi phục theo hành trình người dùng và cải tiến hệ thống qua postmortem không đổ lỗi.

