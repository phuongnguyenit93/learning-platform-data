# Bắt đầu từ hành trình người dùng và lần theo chuỗi phụ thuộc

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả một sự cố theo **hành trình và kết quả mà người dùng mong đợi**, thay vì chỉ theo tên máy chủ hoặc cảnh báo kỹ thuật.
- Từ một bước bị lỗi trong hành trình, dựng và kiểm chứng **chuỗi phụ thuộc thực tế** giữa trình duyệt, API, dịch vụ nội bộ, cơ sở dữ liệu, hàng đợi và nhà cung cấp bên ngoài.
- Kết hợp **metrics, logs và distributed traces** để thu hẹp phạm vi, phân biệt triệu chứng lan truyền với điểm phát sinh bất thường, và kiểm định giả thuyết có bằng chứng.
- Chuyển kết quả chẩn đoán thành hành động quản lý sự cố: phân cấp ảnh hưởng, phối hợp Incident Command, giảm thiểu an toàn, xác nhận khôi phục và ghi nhận cho postmortem không đổ lỗi.

## 1. Vì sao phải bắt đầu từ hành trình người dùng?

Trong quản lý sự cố dịch vụ (*incident management*), một cảnh báo như “CPU của `checkout-api` vượt 90%” là tín hiệu kỹ thuật, nhưng chưa trả lời được câu hỏi quan trọng nhất: **người dùng có hoàn thành được việc họ cần làm hay không?** CPU cao có thể chỉ là tác dụng phụ của lưu lượng hợp lệ; ngược lại, một lỗi thanh toán nghiêm trọng có thể xảy ra khi CPU trên tất cả máy chủ vẫn bình thường.

**Hành trình người dùng** (*user journey*) là chuỗi thao tác nhằm đạt một kết quả có ý nghĩa, chẳng hạn: mở ứng dụng → tìm sản phẩm → thêm vào giỏ → thanh toán → nhận xác nhận đơn hàng. Một hành trình có thể vượt qua nhiều dịch vụ, mạng và hệ thống bên thứ ba. Vì vậy, **phạm vi chẩn đoán** nên bắt đầu tại bước không đạt kết quả mong đợi, rồi đi ngược vào các thành phần hỗ trợ bước đó.

Đối với một sự cố thực tế, cần phân biệt ba lớp thông tin:

| Lớp quan sát | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Tác động đến người dùng** | Ai không làm được việc gì, từ lúc nào, trên kênh nào? | Một nhóm khách hàng không nhận được xác nhận thanh toán. |
| **Triệu chứng tại ranh giới dịch vụ** | Thao tác nào chậm, thất bại hay trả kết quả sai? | `POST /checkout` tăng thời gian phản hồi và lỗi timeout. |
| **Bất thường trong phụ thuộc** | Lời gọi nào, tài nguyên nào hoặc thay đổi nào giải thích được triệu chứng? | `payment-adapter` chờ lấy kết nối từ connection pool. |

Đi từ lớp thứ nhất đến lớp thứ ba giúp đội ứng cứu ưu tiên đúng **mức độ ảnh hưởng** (*impact*), đồng thời tránh kết luận rằng dịch vụ phát cảnh báo đầu tiên chính là nguyên nhân gốc.

> **Nguyên tắc vận hành:** Bắt đầu bằng câu “Người dùng đang không hoàn thành được bước nào?”, tiếp theo là “Bước đó phụ thuộc vào những thành phần nào?”, rồi mới đến “Bằng chứng nào chỉ ra điểm bất thường?”. Khi ảnh hưởng nghiêm trọng, công việc chẩn đoán diễn ra song song với giảm thiểu; không cần chờ xác định nguyên nhân gốc mới bắt đầu bảo vệ người dùng.

## 2. Xác định hành trình hỏng và phạm vi ảnh hưởng

### 2.1. Viết một phát biểu sự cố có thể kiểm chứng

Thay vì ghi “hệ thống thanh toán lỗi”, hãy mô tả theo mẫu:

> **[Đối tượng]** thực hiện **[hành trình/bước]**, mong đợi **[kết quả]**, nhưng quan sát thấy **[sai lệch]** từ **[thời điểm]**; ảnh hưởng ước tính **[phạm vi]** dựa trên **[nguồn bằng chứng]**.

Ví dụ giả định:

> Từ khoảng 09:05, người dùng web bấm “Thanh toán” thường phải chờ nhiều giây rồi nhận thông báo hết thời gian chờ; tỷ lệ lỗi của `POST /checkout` tăng so với mức bình thường. Dữ liệu bước đầu cho thấy tìm kiếm và xem giỏ hàng vẫn hoạt động. Chưa xác nhận tác động đối với ứng dụng di động.

Một phát biểu tốt luôn đánh dấu phần **đã xác minh**, **ước tính** và **chưa biết**. Đừng diễn giải một số ít ticket hỗ trợ thành “mọi người dùng đều bị ảnh hưởng”, hoặc dùng trạng thái HTTP `200` để khẳng định một đơn hàng đã hoàn tất nếu xử lý thực tế còn nằm trong hàng đợi.

### 2.2. Chọn phép đo gần với kết quả người dùng

Với mỗi hành trình trọng yếu, xác định **điểm bắt đầu**, **điểm kết thúc thành công** và **điểm lỗi có ý nghĩa**. Ví dụ với checkout:

- **Bắt đầu:** người dùng xác nhận thanh toán.
- **Thành công:** hệ thống xác nhận thanh toán và đơn hàng ở trạng thái nghiệp vụ hợp lệ; nếu thiết kế có xử lý bất đồng bộ, cần kiểm tra trạng thái cuối cùng thay vì chỉ phản hồi HTTP.
- **Thất bại:** timeout, lỗi được trả về, giao dịch bị từ chối sai, hoặc đơn hàng không chuyển sang trạng thái mong đợi.
- **Phân đoạn:** web/mobile, phiên bản ứng dụng, khu vực, loại phương thức thanh toán, nhóm khách hàng và thời điểm xảy ra — chỉ dùng phân đoạn có số mẫu đủ tin cậy và không lộ dữ liệu cá nhân.

Các chỉ số hữu ích gồm tỷ lệ hoàn thành hành trình, tỷ lệ lỗi, p95/p99 độ trễ, số giao dịch chờ xử lý và phản hồi từ synthetic monitoring. **SLI** đo kết quả thực tế; **SLO** là mục tiêu đã định để đánh giá mức độ lệch so với kỳ vọng. Mức độ nghiêm trọng (*severity*) của incident phải theo quy định của tổ chức và tác động kinh doanh, không tự suy từ một ngưỡng CPU chung.

## 3. Dựng chuỗi phụ thuộc từ bước người dùng đang gặp lỗi

### 3.1. Một hành trình đi qua nhiều ranh giới

Ví dụ kiến trúc giả định cho thao tác thanh toán:

```mermaid
flowchart LR
    U[Người dùng web] --> E[DNS / CDN / API gateway]
    E --> C[checkout-api]
    C --> A[auth-service]
    C --> K[cart-service]
    C --> I[inventory-service]
    C --> P[payment-adapter]
    P --> X[Nhà cung cấp thanh toán]
    C --> D[(order-db)]
    C --> Q[[message broker]]
    Q --> W[order-worker]
    W --> N[Thông báo / đồng bộ trạng thái]
```

Sơ đồ là **giả thuyết ban đầu về kiến trúc**, không phải bằng chứng rằng mọi request thực tế đều đi qua tất cả nút. Luồng có thể rẽ nhánh theo phương thức thanh toán; các lời gọi có thể chạy song song; bước gửi thông báo có thể xảy ra sau khi API đã trả lời. Không nên cố suy nguyên nhân từ sơ đồ tĩnh khi lưu lượng đang chạy theo cấu hình khác.

**Phụ thuộc đồng bộ** ảnh hưởng trực tiếp đến độ trễ hoặc lỗi phản hồi của bước hiện tại (ví dụ checkout chờ `payment-adapter`). **Phụ thuộc bất đồng bộ** có thể làm mất kết quả sau đó (ví dụ API nhận đơn nhưng `order-worker` không xử lý được). Khi lần theo hành trình, cả hai đều cần được kiểm tra tại đúng điểm chuyển giao.

### 3.2. Tạo bản đồ phụ thuộc dựa trên bằng chứng

1. **Định vị điểm vào:** màn hình và thao tác bị lỗi, route/API, request mẫu, thời gian, vùng triển khai và phiên bản ứng dụng.
2. **Lần theo một request:** dùng `trace_id` được truyền qua các dịch vụ bằng context propagation để thấy span cha–con, thời gian chờ và trạng thái của từng lời gọi.
3. **Đối chiếu số lượng:** kiểm tra metrics ở mỗi cạnh: request rate, error rate, độ trễ, timeout, retry, số kết nối và tài nguyên đang chờ.
4. **Kiểm chứng với cấu hình hiện hành:** route thực tế, service discovery, service mesh, cờ tính năng, deployment, phiên bản và đường gọi đến nhà cung cấp ngoài.
5. **Nối tiếp xử lý bất đồng bộ:** dùng `order_id`/`correlation_id` được bảo vệ phù hợp để liên kết enqueue, consume, retry, dead-letter queue và trạng thái cuối; trace phân tán có thể không nối liền tự động qua mọi hệ thống.

Nếu không có trace end-to-end, vẫn có thể dựng chuỗi phụ thuộc bằng access log, dependency map, log với correlation ID, metric theo route và các bản ghi ở điểm giao tiếp. Ghi rõ **khoảng trống quan sát**; việc không thấy span của một dịch vụ chưa đủ chứng minh rằng dịch vụ đó không được gọi.

### 3.3. Phân biệt ba hướng khi đọc bản đồ

Với một nút có độ trễ tăng:

- **Upstream:** ai đang gọi nút này, tần suất và mẫu retry/fan-out có thay đổi không?
- **Ngay tại nút:** request chờ trong hàng đợi, chờ khóa, chờ kết nối, chạy CPU, GC hay thực thi ứng dụng?
- **Downstream:** lời gọi ra cơ sở dữ liệu, cache, mạng hoặc API khác có chậm/lỗi không?

Một dịch vụ có p95 cao có thể là **nạn nhân** của downstream chậm, hoặc chính nó đang tạo độ trễ trước khi thực hiện downstream. Đặc biệt với những lời gọi song song, không cộng tổng thời gian các span con để suy ra độ trễ request; hãy quan sát **đường găng** (*critical path*), các khoảng chờ và các span chồng lấp.

## 4. Lần theo điểm phân kỳ bằng metrics, traces và logs

Mỗi loại telemetry giải quyết một câu hỏi khác nhau:

| Nguồn | Câu hỏi mạnh nhất | Cần chú ý |
| --- | --- | --- |
| **Metrics** | Sự cố bắt đầu khi nào, mức độ và phạm vi ra sao, xu hướng đang thay đổi thế nào? | Dữ liệu tổng hợp có thể che một nhóm người dùng nhỏ; kiểm tra chiều phân đoạn. |
| **Distributed traces** | Với một request cụ thể, thời gian nằm ở span hoặc cạnh phụ thuộc nào? | Lấy mẫu, thiếu propagation và lời gọi bất đồng bộ có thể tạo khoảng trống. |
| **Logs có cấu trúc** | Có lỗi, timeout, lý do từ chối hoặc trạng thái chuyển tiếp cụ thể nào? | Phải gắn thời gian, service, version và correlation ID; tránh ghi token, thông tin thẻ hay dữ liệu nhạy cảm. |
| **Change events** | Có triển khai, đổi cấu hình, tăng lưu lượng hoặc thay đổi nhà cung cấp gần thời điểm lỗi không? | Trùng thời điểm chỉ tạo **giả thuyết**, chưa chứng minh quan hệ nhân quả. |

Quy trình phân tích nên là **đo tác động → so sánh thành công/thất bại → tìm điểm phân kỳ sớm nhất có bằng chứng → kiểm tra giả thuyết ở hai phía của điểm đó**. “Điểm phân kỳ” là nơi trace, độ trễ hoặc lỗi bắt đầu khác giữa yêu cầu tốt và xấu; nó giúp thu hẹp phạm vi, nhưng chưa chắc là nguyên nhân gốc.

### 4.1. So sánh request tốt và xấu có điều kiện tương đương

Chọn hai request có route, phiên bản, phương thức thanh toán và thời gian gần nhau; một request thành công và một request thất bại. Xem:

1. Độ trễ tổng tại ranh giới người dùng: DNS/TLS, tải trang, API, quá trình xác nhận nghiệp vụ.
2. Span nào xuất hiện thêm, biến mất, lặp lại do retry hoặc kéo dài bất thường.
3. Thời gian là **thực thi**, **chờ tài nguyên**, **chờ downstream** hay **chờ mạng**.
4. Lỗi xuất phát từ span nào và được dịch vụ upstream biến đổi thành mã/trạng thái gì.
5. Cùng một mẫu có xuất hiện trên nhiều request và nhiều instance không.

Đừng chỉ đọc một trace “đẹp” hoặc một trace lỗi hiếm gặp. Với sự cố ảnh hưởng rộng, hãy dùng metrics để xác nhận rằng mẫu tìm thấy thực sự giải thích phần lớn ảnh hưởng.

### 4.2. Một số truy vấn quan sát mẫu

Giả sử hệ thống xuất Prometheus metrics với tên và nhãn như bên dưới. Các câu lệnh là **ví dụ**: khi dùng thực tế phải đối chiếu tên metric, kiểu histogram, đơn vị và nhãn của hệ thống.

```promql
# Tỷ lệ HTTP 5xx tại ranh giới checkout trong cửa sổ 5 phút
sum(rate(http_server_requests_total{
  service="checkout-api", route="/checkout", status_code=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[5m])),
  1e-6
)
```

```promql
# p95 độ trễ HTTP của route (đơn vị giây, theo classic histogram)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api", route="/checkout"
    }[5m])
  )
)
```

Hai truy vấn trên chỉ nhìn thấy request HTTP và lỗi `5xx`. Các lỗi nghiệp vụ, timeout tại client, request bỏ cuộc, hay đơn hàng xử lý bất đồng bộ không nhất thiết xuất hiện dưới dạng `5xx`; cần bổ sung chỉ số về **tỷ lệ hoàn thành hành trình** và trạng thái cuối của giao dịch. Đồng thời kiểm tra lưu lượng tuyệt đối: tỷ lệ lỗi 50% trên hai request cần cách diễn giải khác tỷ lệ lỗi 20% trên hàng chục nghìn request.

Một log có cấu trúc hỗ trợ lần theo request có thể trông như sau (dữ liệu minh họa):

```json
{
  "time": "2026-11-30T02:09:14Z",
  "service": "payment-adapter",
  "version": "v2.8.0",
  "trace_id": "f2c4b9e1...",
  "operation": "authorize-payment",
  "error_type": "connection_acquire_timeout",
  "pool_wait_ms": 7100
}
```

Giữ correlation ID trong telemetry với chính sách truy cập, che dữ liệu nhạy cảm và thời hạn lưu trữ phù hợp. Không đưa token truy cập, thông tin thẻ hoặc dữ liệu cá nhân vào kênh incident chung.

## 5. Tình huống thực hành: checkout timeout nhưng nhà cung cấp thanh toán vẫn nhanh

> **Tất cả số liệu và thời điểm trong tình huống này đều giả định**, nhằm minh họa phương pháp chẩn đoán và ứng cứu.

### 5.1. Tín hiệu ban đầu

Lúc **09:05**, tỷ lệ lỗi của `POST /checkout` tăng từ khoảng **0,3% lên 12%**, p95 độ trễ tăng từ **0,9 giây lên 8,2 giây**. Gần như cùng lúc, bộ phận hỗ trợ nhận phản ánh “bấm thanh toán nhưng chờ mãi”. Các luồng xem sản phẩm và giỏ hàng vẫn bình thường. Bản phát hành `payment-adapter` phiên bản mới bắt đầu lúc **09:00**.

Lúc này có ít nhất ba giả thuyết hợp lý:

| Giả thuyết | Bằng chứng cần tìm | Điều có thể bác bỏ |
| --- | --- | --- |
| Nhà cung cấp thanh toán chậm | Span lời gọi HTTP ra nhà cung cấp chậm; timeout từ phía bên ngoài | Nhà cung cấp phản hồi nhanh và ổn định khi lời gọi thực sự được gửi đi. |
| `checkout-api` quá tải | Queue/thread pool tại `checkout-api` bão hòa, thời gian xử lý nội bộ tăng | `checkout-api` chủ yếu chờ span `payment-adapter`, các nhánh khác vẫn nhanh. |
| `payment-adapter` bị nghẽn tài nguyên cục bộ | Thời gian chờ lấy kết nối cao, pool đầy, có liên hệ với bản phát hành | Thời gian chờ kết nối bình thường hoặc bất thường có trước bản phát hành. |

### 5.2. Đi ngược từ trace lỗi

Trace mẫu của request chậm được rút gọn như sau:

```text
POST /checkout                         8040 ms   DEADLINE_EXCEEDED
  ├─ auth-service                        42 ms   OK
  ├─ cart-service                        67 ms   OK
  ├─ inventory-service                  120 ms   OK
  └─ payment-adapter                   7410 ms   ERROR
       ├─ wait_for_connection          7100 ms   HIGH_WAIT / SATURATION
       └─ POST provider /authorize      180 ms   OK (ở request lấy được kết nối)
```

Các span không nhất thiết tuần tự hoặc cộng đúng vào thời gian gốc; đoạn trên chỉ nhấn mạnh độ trễ chi phối. Một số request có thể timeout ngay khi chờ lấy kết nối, nên **không phải mọi trace đều chứa lời gọi thành công ra nhà cung cấp**.

Ở bước này, kết luận được hỗ trợ là: *độ trễ checkout đang tập trung tại `payment-adapter`, đặc biệt ở giai đoạn chờ kết nối*. Chưa đủ dữ kiện để kết luận vì sao pool đầy.

Tiếp tục kiểm tra metric về kết nối đang dùng, yêu cầu chờ kết nối, thời gian chờ và số lượng request theo instance. Đối chiếu cấu hình trước/sau phát hành cho thấy giới hạn outbound connection pool đã thay đổi từ **100 xuống 10** trên mỗi instance, trong khi lưu lượng tương đương trước đó. Điều này giải thích vì sao nhiều request xếp hàng trước khi có thể gọi nhà cung cấp; việc tăng đồng thời ở bản phát hành chỉ trở thành bằng chứng thuyết phục khi đi kèm độ trễ pool, cấu hình thực tế và xu hướng sau khi giảm thiểu.

### 5.3. Từ phát hiện đến giảm thiểu

Trong kịch bản này, đội ứng cứu có thể chọn **rollback cấu hình/bản phát hành** theo quy trình triển khai an toàn nếu đó là cách nhanh, có thể đảo ngược và được xác nhận là phù hợp với trạng thái hiện tại. Incident Commander giữ ưu tiên theo tác động người dùng; người vận hành thực hiện thay đổi; người phụ trách truyền thông cập nhật tình hình, ngay cả khi nguyên nhân cuối cùng chưa được xác nhận.

Sau rollback giả định lúc **09:12**, theo dõi cho đến **09:18** thấy p95 checkout về khoảng **1,0 giây**, lỗi còn **0,4%**, thời gian chờ connection pool giảm và tỷ lệ hoàn thành thanh toán phục hồi. Đội vẫn cần **đối soát những giao dịch đang chờ hoặc có trạng thái chưa xác định** để tránh thu tiền lặp hoặc báo thành công khi chưa có xác nhận. Sự phục hồi của một chỉ số HTTP không thay thế việc kiểm tra kết quả nghiệp vụ.

### 5.4. Bài học rút ra từ ca này

Nếu chỉ nhìn dashboard `checkout-api`, đội có thể tăng số replica hoặc điều chỉnh timeout mà chưa giải quyết điểm nghẽn thực. Nếu chỉ thấy span `payment-adapter` chậm, đội có thể đổ lỗi cho nhà cung cấp thanh toán. Việc đi từ hành trình → route lỗi → span chi phối → pha **chờ tài nguyên nội bộ** → thay đổi cấu hình đã thu hẹp nguyên nhân có cơ sở và dẫn đến hành động giảm thiểu kiểm chứng được.

## 6. Quy trình chẩn đoán và phối hợp trong một incident đang diễn ra

Chẩn đoán hệ thống là một **luồng công việc trong Incident Command**. Các mốc dưới đây là ví dụ tổ chức phản ứng, không phải thời hạn bắt buộc; phải thích ứng với mức độ nghiêm trọng và runbook của đơn vị.

| Giai đoạn | Câu hỏi trọng tâm | Hành động và đầu ra |
| --- | --- | --- |
| **Xác nhận tác động** | Người dùng không làm được việc gì? Sự cố bắt đầu khi nào? | Ghi hành trình hỏng, tập khách hàng bị ảnh hưởng, chỉ số so với baseline; phân loại severity theo quy định. |
| **Thiết lập điều phối** | Ai ra quyết định, ai thao tác, ai thông báo? | Với sự cố đủ nghiêm trọng, xác định Incident Commander, người điều tra/vận hành, phụ trách truyền thông và người ghi timeline; một kênh incident chính. |
| **Dựng chuỗi phụ thuộc** | Request đi qua những ranh giới nào? | Trace hoặc correlation ID, danh sách upstream/downstream, biểu đồ lỗi và độ trễ theo từng cạnh. |
| **Kiểm định giả thuyết** | Độ trễ/lỗi bắt đầu từ đâu và bằng chứng nào ủng hộ? | So sánh request khỏe/lỗi, kiểm tra saturation, logs, change events; ghi giả thuyết cùng kết quả bác bỏ hoặc xác nhận. |
| **Giảm thiểu** | Hành động nào giảm tác động nhanh và có rủi ro chấp nhận được? | Rollback, chuyển lưu lượng, cô lập tính năng, giảm tải hoặc áp dụng chế độ suy giảm có kiểm soát; theo dõi biến động sau hành động. |
| **Xác nhận khôi phục** | Người dùng đã hoàn thành hành trình trở lại chưa? | Đo SLI của hành trình, tỷ lệ lỗi, độ trễ, backlog, trạng thái giao dịch; xác minh qua kênh liên quan và thông báo cập nhật. |
| **Học từ sự cố** | Điều gì giúp hoặc cản trở phát hiện và phục hồi? | Timeline, các giả thuyết đã xét, tác động, yếu tố góp phần, lỗ hổng quan sát; postmortem không đổ lỗi và cải tiến runbook. |

Một đội nhỏ có thể kiêm nhiệm vai trò, nhưng phải rõ **ai quyết định** và **ai đang thay đổi hệ thống**. Tránh nhiều người đồng thời thử các biện pháp độc lập trên production, vì điều đó làm tăng rủi ro và khiến khó biết hành động nào thực sự có tác dụng.

### 6.1. Cây quyết định chẩn đoán ngắn

```mermaid
flowchart TD
    A[Người dùng không hoàn thành hành trình] --> B{Có định vị được bước hỏng?}
    B -- Chưa --> C[Thu thập phản hồi, synthetic test, frontend và API telemetry]
    C --> B
    B -- Có --> D[Đo impact theo bước, route, thời gian và nhóm người dùng]
    D --> E{Có trace/correlation ID?}
    E -- Có --> F[So sánh request tốt/xấu và tìm điểm phân kỳ]
    E -- Chưa --> G[Đối chiếu access logs, metrics theo cạnh và cấu hình route]
    F --> H{Bất thường nằm ở đâu?}
    G --> H
    H -- Tại dịch vụ --> I[Kiểm tra queue, pool, CPU, GC, lock, deploy]
    H -- Ở downstream --> J[Kiểm tra timeout, lỗi, latency và trạng thái downstream]
    H -- Chưa rõ --> K[Mở rộng mẫu và ghi giới hạn quan sát]
    I --> L[Kiểm định giả thuyết và giảm thiểu an toàn]
    J --> L
    K --> D
    L --> M[Đo phục hồi hành trình và kiểm tra giao dịch tồn]
```

### 6.2. Cách truyền thông trong lúc đang tìm nguyên nhân

Một bản cập nhật hữu ích cho stakeholder nên tách **sự thật**, **hành động** và **mức độ chắc chắn**:

> **09:10 — Đang điều tra:** Một phần yêu cầu thanh toán trên web bị chậm hoặc timeout từ khoảng 09:05. Xem sản phẩm và giỏ hàng hiện chưa thấy ảnh hưởng tương tự. Đội đang kiểm tra đường gọi từ checkout sang hệ thống xử lý thanh toán và chuẩn bị biện pháp giảm thiểu. Chưa xác nhận nguyên nhân gốc. Bản cập nhật tiếp theo theo nhịp truyền thông của incident.

Không đưa giả thuyết chưa được kiểm chứng thành nguyên nhân chính thức, cũng không hứa thời gian phục hồi khi chưa có cơ sở. Cập nhật khi phạm vi tác động, biện pháp, rủi ro hoặc mức độ phục hồi thay đổi.

## 7. Các bẫy thường gặp khi lần theo phụ thuộc

| Bẫy | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Bắt đầu từ máy chủ báo động | Cảnh báo có thể phản ánh hậu quả, không phải chỗ phát sinh lỗi. | Gắn cảnh báo với hành trình và route bị ảnh hưởng. |
| Đồng nhất `5xx` với toàn bộ lỗi người dùng | Lỗi client-side, timeout trước khi có phản hồi, nghiệp vụ sai và xử lý bất đồng bộ có thể bị bỏ sót. | Theo dõi kết quả hoàn thành hành trình và trạng thái cuối. |
| Coi span chậm nhất là nguyên nhân gốc | Span cha có thể chỉ đang chờ downstream hoặc chờ pool, lock, queue. | Phân tích cấu trúc cha–con, vùng chờ và bằng chứng ở cả hai phía. |
| Quy nguyên nhân cho thay đổi gần nhất | Trùng thời gian có thể ngẫu nhiên; thay đổi khác, tải hoặc nhà cung cấp vẫn là ứng viên. | Kiểm tra cơ chế kỹ thuật, phân bố lỗi và hiệu quả sau giảm thiểu. |
| Tổng thời gian của tất cả span | Các span song song chồng nhau; tổng độ dài không tương đương latency người dùng. | Xác định critical path và thời gian chờ thực. |
| Chỉ đo dịch vụ đồng bộ | Hàng đợi có thể tích backlog hoặc worker lỗi sau khi API trả thành công. | Theo dõi enqueue → consume → trạng thái nghiệp vụ cuối. |
| Tăng retry hoặc timeout vô điều kiện | Retry có thể nhân tải, làm sập pool; timeout dài hơn có thể làm người dùng chờ lâu hơn. | Xét retry budget, backoff, idempotency, circuit breaker và giới hạn đồng thời. |
| Đóng incident ngay khi dashboard xanh | Giao dịch treo, backlog và dữ liệu cần đối soát có thể còn tồn tại. | Xác nhận hồi phục end-to-end qua một khoảng quan sát phù hợp với tải thực. |

## 8. Checklist sử dụng trực tiếp khi trực on-call

Trước và trong lúc điều tra, đánh dấu từng mục dựa trên bằng chứng có thể dẫn lại:

- [ ] Đã nêu được **hành trình, bước hỏng và kết quả mong đợi** theo góc nhìn người dùng.
- [ ] Đã ghi thời điểm bắt đầu, phạm vi tác động, nguồn số liệu, phần chưa biết và mức độ nghiêm trọng theo runbook.
- [ ] Đã xác định route hoặc điểm vào; có `trace_id`/correlation ID hay phương án thay thế khi thiếu trace.
- [ ] Đã dựng các **cạnh phụ thuộc được xác minh**, gồm xử lý đồng bộ và bất đồng bộ nếu liên quan.
- [ ] Đã đối chiếu request lỗi với request khỏe tương đương, chú ý critical path, retry và chờ tài nguyên.
- [ ] Đã kiểm tra metrics, logs, deploy/configuration changes ở điểm phân kỳ; ghi giả thuyết và bằng chứng ủng hộ/bác bỏ.
- [ ] Đã thống nhất người điều phối, người thao tác và nhịp cập nhật khi sự cố cần Incident Command.
- [ ] Đã chọn giảm thiểu có thể đo hiệu quả; cân nhắc idempotency, tính nhất quán và rủi ro với dữ liệu giao dịch.
- [ ] Đã xác nhận **người dùng thực sự hoàn thành hành trình trở lại**, cùng backlog và các giao dịch chưa rõ trạng thái.
- [ ] Đã lưu timeline, quyết định, khoảng trống telemetry và ý tưởng cải tiến alert, dashboard, runbook, diễn tập cho postmortem không đổ lỗi.

## 9. Câu hỏi tự kiểm tra

**1.** Dashboard cho thấy `checkout-api` có độ trễ cao và `payment-adapter` cũng chậm. Vì sao chưa thể kết luận `payment-adapter` là nguyên nhân gốc?

**Gợi ý trả lời:** `payment-adapter` có thể chờ provider, connection pool, lock hoặc tài nguyên khác; cũng có thể bị upstream tăng tải đột biến. Cần kiểm tra các span con, thời gian chờ, metrics tài nguyên, thay đổi gần đây và phân bố ảnh hưởng.

**2.** API tạo đơn trả HTTP `202 Accepted`, nhưng người dùng không nhận xác nhận sau 30 phút. Điều gì phải bổ sung vào chuỗi phụ thuộc?

**Gợi ý trả lời:** Cần theo dõi message broker, consumer, retry, dead-letter queue, cập nhật order state và kênh thông báo; phép đo thành công phải dựa trên trạng thái nghiệp vụ cuối, không dừng ở HTTP `202`.

**3.** Sau rollback, lỗi HTTP giảm nhưng vẫn còn hàng trăm thanh toán “pending”. Có nên tuyên bố khôi phục hoàn toàn?

**Gợi ý trả lời:** Chưa. Cần phân loại và đối soát các giao dịch tồn, xác minh không có thanh toán hoặc đơn hàng trùng, theo dõi tỷ lệ hoàn tất hành trình, rồi mới xác nhận phạm vi và thời điểm khôi phục theo quy trình incident.

---

**Ghi nhớ:** Đối tượng cần bảo vệ của quản lý sự cố là **kết quả người dùng nhận được**. Hãy bắt đầu ở bước thất bại trong hành trình, lần qua từng ranh giới phụ thuộc bằng bằng chứng, tìm điểm phân kỳ rồi kiểm định giả thuyết. Dùng kết quả đó để ưu tiên giảm thiểu, phối hợp Incident Command, xác nhận khôi phục end-to-end và cải tiến hệ thống qua postmortem không đổ lỗi.
