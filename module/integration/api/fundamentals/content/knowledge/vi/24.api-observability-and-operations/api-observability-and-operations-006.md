# Kiểm soát số lượng nhãn metric khi dùng định danh tài nguyên và người gọi

Khi vận hành một API, nhóm phát triển thường muốn biết endpoint nào chậm, tỷ lệ lỗi của từng loại người gọi là bao nhiêu và một đối tác tích hợp có đang gặp sự cố hay không. Metric trả lời tốt các câu hỏi tổng hợp như số request mỗi giây, tỷ lệ lỗi và độ trễ. Tuy nhiên, nếu đưa trực tiếp `order_id`, `user_id`, `client_id`, API key hoặc URL thực tế vào nhãn (label/attribute) của metric, mỗi giá trị mới có thể tạo thêm một chuỗi thời gian. Hệ thống quan sát khi đó có thể tiêu tốn nhiều bộ nhớ, dung lượng lưu trữ và tài nguyên xử lý hơn chính tín hiệu vận hành cần theo dõi.

Bài học này tập trung vào cách thiết kế nhãn metric **có số giá trị hữu hạn, dự đoán được** khi API giao tiếp với nhiều tài nguyên và người gọi. Mục tiêu là vẫn đo được mức độ tin cậy, hiệu năng và chất lượng hợp đồng API mà không biến nền tảng metric thành nơi lưu dấu từng request hoặc từng thực thể nghiệp vụ.

## 1. Số lượng nhãn khác với số lượng chuỗi thời gian

Trong Prometheus, một *time series* được xác định bởi tên metric và một tập cặp `label_name="label_value"` duy nhất. Các hệ thống metric khác cũng có khái niệm tương tự là tập thuộc tính xác định một chuỗi. Số **tên nhãn** có thể ít, nhưng số **giá trị khác nhau** trên mỗi nhãn lại rất lớn; hiện tượng này gọi là *high cardinality*.

Ví dụ, hai request sau chỉ khác mã đơn hàng:

```http
GET /orders/80142
GET /orders/80143
```

Nếu ghi metric theo URL thật, chúng tạo ra hai tổ hợp nhãn khác nhau:

```text
api_requests_total{method="GET",path="/orders/80142",status_class="2xx"} 1
api_requests_total{method="GET",path="/orders/80143",status_class="2xx"} 1
```

Trong khi đó, cả hai request đều đang thực thi cùng một **hợp đồng endpoint** `GET /orders/{orderId}`. Dùng mẫu route từ router sẽ gom chúng vào cùng nhóm:

```text
api_requests_total{method="GET",route="/orders/{orderId}",status_class="2xx"} 2
```

Tương tự, nếu một API được hàng chục nghìn ứng dụng hoặc tài khoản gọi đến, nhãn `client_id` có thể mở rộng theo số người gọi. Thêm `resource_id` cùng lúc còn tạo nhiều tổ hợp hơn nữa. Ngay cả khi mỗi ID chỉ xuất hiện một lần, các chuỗi thời gian mới vẫn phải được tiếp nhận, lập chỉ mục, quản lý vòng đời và có thể gây *series churn* (chuỗi mới liên tục được tạo rồi hết hoạt động).

Với các nhãn có số giá trị lần lượt là \(n_1,n_2,\ldots,n_k\), số tổ hợp **tối đa về mặt lý thuyết** của một metric là:

\[
N_{\text{tổ hợp}} \leq \prod_{i=1}^{k} n_i
\]

Số chuỗi thực tế phụ thuộc những tổ hợp đã xuất hiện, loại metric, cách triển khai và khoảng thời gian quan sát. Công thức nhân giúp dự tính mức độ rủi ro trước khi một nhãn được bổ sung; không nên coi tích này là số chuỗi chắc chắn đã được sinh ra.

## 2. Phân loại nhãn theo mục đích vận hành

Một nhãn metric hợp lý phải giúp trả lời câu hỏi vận hành có thể tổng hợp được và phải có giới hạn giá trị kiểm soát được.

| Dữ liệu có sẵn khi xử lý request | Có nên dùng làm nhãn? | Cách biểu diễn phù hợp |
| --- | --- | --- |
| Tên service, môi trường triển khai | Có, nếu danh sách được quản lý | `service="order-api"`, `environment="prod"` |
| HTTP method | Có, theo tập nhỏ đã chuẩn hóa | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OTHER` |
| Route đã khớp trong router | Có, sau khi chuẩn hóa | `/orders/{orderId}` thay vì `/orders/80142` |
| Mã trạng thái HTTP | Thường có thể dùng nếu cần chi tiết; cân nhắc gom nhóm | `status_class="2xx"`, `"4xx"`, `"5xx"` |
| Loại người gọi hoặc gói dịch vụ | Có, nếu giá trị thuộc danh sách cố định | `caller_tier="free|standard|enterprise|unknown"` (mỗi request chọn **một** giá trị) |
| ID đơn hàng, tài liệu, giao dịch, tenant, user, client | Không dùng trực tiếp | Truy vấn log/trace hoặc kho phân tích theo ID khi có quyền |
| URL thật, query string, chuỗi tìm kiếm | Không | Lấy route template; không dùng URL do người gọi cung cấp |
| `request_id`, `trace_id`, token, API key, email, IP | Không | ID tương quan ở trace/log nếu được phép; bí mật không được đưa vào nhãn |
| Thông báo lỗi chứa dữ liệu biến đổi | Không | Dùng `error_category` từ enum đã định nghĩa, ví dụ `validation`, `timeout`, `dependency`, `internal` |

Các nhãn như `service`, `environment`, `route`, `method`, `status_class`, `caller_tier` cũng cần xem xét **khi kết hợp**, vì mỗi chiều bổ sung đều nhân số tổ hợp có thể xuất hiện. Không phải metric nào cũng cần mang mọi nhãn. Ví dụ, metric tình trạng kết nối đến dependency có thể chỉ cần `dependency` và `outcome`, không cần `route`.

**Hai nguyên tắc quan trọng:**

1. Nhãn phản ánh **nhóm hành vi ổn định**, không phản ánh **danh tính thực thể có thể tăng vô hạn**.
2. Giá trị nhãn phải được kiểm tra theo tập cho phép; giá trị ngoài tập chuyển thành `other` hoặc `unknown` thay vì tự động tạo một nhãn mới.

Việc băm (`hash`) ID, rút gọn ID hoặc thay ID bằng số thứ tự không tự giải quyết vấn đề: nếu mỗi thực thể vẫn có một giá trị khác nhau, số chuỗi thời gian vẫn lớn. Băm cũng không mặc nhiên làm dữ liệu trở nên phù hợp để công khai.

## 3. Chuẩn hóa định danh tài nguyên bằng route template

API thường có cấu trúc URI chứa tham số động. Để đo chất lượng của hợp đồng API, nên nhóm request theo **mẫu tuyến được hệ thống định tuyến nhận diện**:

| Request thật | Nhãn `route` |
| --- | --- |
| `GET /orders/80142` | `/orders/{orderId}` |
| `GET /orders/80143?include=items` | `/orders/{orderId}` |
| `POST /orders` | `/orders` |
| `GET /customers/72/orders/80142` | `/customers/{customerId}/orders/{orderId}` |
| `GET /random/path/never-seen` (không khớp route) | `unmatched` |

Nhận route template **sau bước định tuyến**, từ metadata của framework hoặc một bảng route được khai báo trong ứng dụng. Không tự thay các đoạn URL có dạng số bằng `{id}` vì tài nguyên có thể dùng UUID, slug, mã hỗn hợp hoặc cấu trúc route phức tạp. Việc tự phân tích chuỗi URL vừa dễ sai vừa có thể để lọt dữ liệu do người gọi điều khiển.

Với `404`, nếu router không nhận diện endpoint, hãy dùng một nhãn cố định như `unmatched`. Nếu ứng dụng có quá nhiều route tự sinh hoặc plugin tạo route động, cần giới hạn danh mục route được xuất sang metric; route lạ thành `other`, đồng thời ghi log phù hợp để điều tra. Cách này giữ số chuỗi hữu hạn nhưng cũng cần theo dõi tỷ lệ `other`/`unmatched`, vì tỷ lệ tăng có thể báo hiệu lỗi cấu hình hoặc thay đổi API chưa được cập nhật.

Đối với API có phiên bản, dùng route chuẩn và một nhãn `api_version` **chỉ khi** phiên bản có danh mục nhỏ, được quản lý (ví dụ `v1`, `v2`). Tránh biến toàn bộ URI thành nhãn chỉ để phân biệt phiên bản.

## 4. Phân nhóm người gọi thay vì gắn định danh người gọi

Trong hệ thống tích hợp, người gọi có thể là ứng dụng nội bộ, đối tác, khách hàng dùng SDK hoặc một dịch vụ thứ ba. Những người gọi này thường được xác thực bằng API key, OAuth client hoặc token; các định danh liên quan có thể có số lượng lớn và còn thay đổi theo thời gian.

Thay vì dùng:

```text
api_requests_total{client_id="client-49813",tenant_id="tenant-9135",route="/orders"}
```

hãy chọn **một hoặc vài đặc tính phân loại có ý nghĩa rõ ràng**:

```text
api_requests_total{caller_type="partner",caller_tier="enterprise",route="/orders"}
```

Chẳng hạn, `caller_type` thuộc tập `{internal, partner, public, unknown}`; `caller_tier` thuộc `{free, standard, enterprise, unknown}`. Ứng dụng cần ánh xạ từ thông tin xác thực sang nhóm đã được quản trị, kiểm tra giá trị sau ánh xạ và áp dụng fallback. Không đặt nguyên tên công ty đối tác, hostname, tên ứng dụng do người dùng tự nhập hoặc JWT claim tùy ý vào nhãn.

Nếu cần một bảng theo dõi **từng đối tác chiến lược**, có thể xem xét nhóm `partner_group` với danh sách cho phép rất nhỏ, có chủ sở hữu và hạn mức cụ thể; mọi đối tác không nằm trong danh sách vào `other`. Cần đánh giá lại khi danh sách tăng hoặc thay đổi. Đây là ngoại lệ có kiểm soát, không phải lý do để thêm nhãn `client_id` cho mọi người gọi.

Khi cần trả lời “request của khách hàng X thất bại lúc nào?”, hãy truy vấn **log có cấu trúc hoặc trace** theo định danh tương quan, trong phạm vi quyền truy cập và thời hạn lưu phù hợp. Khi cần báo cáo theo hàng nghìn khách hàng, hãy dùng hệ thống phân tích sự kiện hoặc kho dữ liệu với cơ chế truy vấn theo ID. Metric dùng cho các chiều tổng hợp có số lượng nhỏ, còn log/trace và kho phân tích phục vụ việc đi sâu vào thực thể cụ thể. API key, access token và secret không được ghi vào các kênh này.

## 5. Ví dụ triển khai bộ nhãn an toàn

Giả sử dịch vụ Order API cần đo tổng số request và thời gian xử lý. Ví dụ Python dưới đây dùng thư viện `prometheus_client`; thuộc tính `matched_route_template` đại diện cho adapter do ứng dụng lấy từ framework **sau khi router đã khớp**, không phải trường có sẵn trong mọi framework.

```python
from prometheus_client import Counter, Histogram

ALLOWED_ROUTES = {
    "/orders",
    "/orders/{orderId}",
    "/customers/{customerId}/orders/{orderId}",
}
ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_TIERS = {"free", "standard", "enterprise"}

LABELS = ("route", "method", "status_class", "caller_tier")

REQUESTS = Counter(
    "api_requests_total",
    "So luong HTTP request cua API",
    LABELS,
)

DURATION = Histogram(
    "api_request_duration_seconds",
    "Thoi gian xu ly HTTP request, tinh bang giay",
    LABELS,
    buckets=(0.05, 0.1, 0.2, 0.5, 1, 2, 5),
)


def metric_labels(request, response):
    # Giá trị lấy từ router, không đọc request.path hay query string.
    matched = request.matched_route_template
    route = matched if matched in ALLOWED_ROUTES else "unmatched"

    method = request.method.upper()
    method = method if method in ALLOWED_METHODS else "OTHER"

    # HTTP response hợp lệ thuộc lớp 1xx đến 5xx.
    status_class = f"{response.status_code // 100}xx"

    # Tier đã được hệ thống xác thực/ủy quyền ánh xạ trước đó.
    tier = request.authenticated_caller_tier
    tier = tier if tier in ALLOWED_TIERS else "unknown"

    return {
        "route": route,
        "method": method,
        "status_class": status_class,
        "caller_tier": tier,
    }


def record_response(request, response, duration_seconds):
    labels = metric_labels(request, response)
    REQUESTS.labels(**labels).inc()
    DURATION.labels(**labels).observe(duration_seconds)
```

Phần tích hợp thực tế phải bao lấy vòng đời request bằng middleware/interceptor, đo thời gian bằng đồng hồ đơn điệu, lấy route đúng từ framework, xử lý cả request thất bại và đảm bảo mỗi request được ghi một lần. Nếu API dùng `HEAD`, `OPTIONS` hoặc method khác, có thể bổ sung vào danh sách đã thống nhất, hoặc gom vào `OTHER` theo nhu cầu phân tích. Đối với request không xác thực, `authenticated_caller_tier` cần trả giá trị rỗng để ánh xạ về `unknown`.

**Điểm quyết định** nằm ở việc dữ liệu biến đổi được chuẩn hóa *trước khi gọi* `labels(...)`. Không đưa nhãn có cardinality cao vào thư viện metric rồi hy vọng truy vấn tổng hợp phía sau sẽ loại bỏ chi phí đã phát sinh.

## 6. Dự toán ngân sách chuỗi trước khi triển khai

Giả sử một dịch vụ có 20 route đã chuẩn hóa, 4 method thường dùng, 5 nhóm HTTP status (`1xx` đến `5xx`) và 3 hạng người gọi. Với các tập nhãn này, số tổ hợp lý thuyết của một counter là:

\[
20 \times 4 \times 5 \times 3 = 1{,}200
\]

Giả sử cùng nhãn đó được dùng cho **classic histogram** với 7 ngưỡng bucket hữu hạn. Mỗi tổ hợp nhãn có 8 chuỗi `_bucket` (7 ngưỡng và `+Inf`) cùng `_sum`, `_count`, tức 10 chuỗi. Do vậy:

| Metric | Số chuỗi tiềm năng theo giả định |
| --- | ---: |
| Counter `api_requests_total` | `1.200` |
| Classic histogram `api_request_duration_seconds` | `1.200 × 10 = 12.000` |
| **Tổng** | **13.200** |

Nếu thêm nhãn `client_id` có 10.000 giá trị vào **cả hai metric**, trần tổ hợp lý thuyết tăng thành **132 triệu chuỗi** (13.200 × 10.000). Thực tế thường không phải mọi client đều gọi mọi route hoặc tạo mọi status; con số này minh họa mức độ tăng theo phép nhân, không phải dự báo dung lượng thực tế. Dù số chuỗi hoạt động thấp hơn nhiều, sự thay đổi liên tục của `client_id` hoặc `resource_id` vẫn có thể tạo tải lớn do chuỗi mới sinh ra.

Khi lập ngân sách, cần tính cho từng metric: tập nhãn, số giá trị tối đa, số tổ hợp có khả năng xuất hiện, số chuỗi thực đo trong tải thử, tốc độ tạo chuỗi mới và chi phí của histogram. Histogram dạng native (nếu hệ thống hỗ trợ) có cách lưu khác classic histogram; không áp dụng nguyên phép đếm bucket ở trên cho mọi loại histogram.

Không có một ngưỡng cardinality chung phù hợp cho mọi tổ chức. Giới hạn phải dựa vào khả năng của collector, TSDB/backend, khoảng lấy mẫu, thời gian lưu và ngân sách tài nguyên. Số đo thực tế trong hệ thống quan sát là căn cứ để điều chỉnh.

## 7. Vẫn theo dõi được API bằng metric có nhãn hữu hạn

Sau khi bỏ ID ra khỏi metric, nhóm vận hành vẫn có thể đo throughput, tỷ lệ lỗi và độ trễ theo hợp đồng endpoint.

**Lưu lượng request theo route và nhóm status:**

```promql
sum by (route, status_class) (
  rate(api_requests_total[5m])
)
```

**Tỷ lệ lỗi 5xx trên toàn dịch vụ** (khi có request trong cửa sổ đo):

```promql
sum(rate(api_requests_total{status_class="5xx"}[5m]))
/
sum(rate(api_requests_total[5m]))
```

**P95 thời gian xử lý theo route** với classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_request_duration_seconds_bucket[5m])
  )
)
```

Các truy vấn được phép tổng hợp các chuỗi có nhãn hữu hạn thành tín hiệu cấp dịch vụ, route hoặc loại người gọi. Có thể bổ sung điều kiện `caller_tier="enterprise"` cho phân tích theo hạng. Với metric latency, nên bảo đảm kích thước cửa sổ đủ số mẫu để percentile có ý nghĩa, đồng thời nhớ rằng kết quả histogram là ước lượng theo bucket.

## 8. Chặn cardinality cao ở đúng nơi và theo dõi trong vận hành

Kiểm soát hiệu quả nhất bắt đầu từ **thiết kế instrumentation**: code chỉ tạo nhãn từ route template, enum và danh sách cho phép. Một số SDK/OpenTelemetry hỗ trợ View hoặc cơ chế lọc thuộc tính, giới hạn cardinality tại bước tổng hợp; có thể sử dụng như một lớp bảo vệ bổ sung, tùy khả năng cụ thể của phiên bản triển khai.

Các biện pháp xử lý muộn có giới hạn rõ ràng:

- **Query `sum by` hay recording rule** chỉ tổng hợp kết quả truy vấn hoặc tạo chuỗi dẫn xuất; nếu chuỗi gốc đã được ghi vào backend, chi phí tiếp nhận và lưu trữ chúng vẫn tồn tại.
- **Loại nhãn ở bước scrape/export** có thể giúp giảm dữ liệu đi tiếp, nhưng không nhất thiết giảm chi phí tạo chuỗi tại SDK/ứng dụng. Nếu nhiều chuỗi gốc bị xóa nhãn để có cùng tên và tập nhãn, có thể phát sinh dữ liệu trùng lặp hoặc giá trị không được tổng hợp đúng. Việc bỏ nhãn đơn thuần không thay thế cho phép cộng/ghép chuỗi có ngữ nghĩa.
- **Hạn mức ingestion ở backend** có thể bảo vệ hạ tầng khi gặp tăng đột biến nhưng có nguy cơ làm mất metric. Đây là biện pháp cuối cùng, đi cùng cảnh báo và cơ chế phục hồi.

Quy trình quản trị hữu ích gồm các bước sau:

1. **Duyệt nhãn trước khi thêm:** ghi câu hỏi vận hành cần trả lời, danh sách giá trị cho phép, trần số giá trị và người chịu trách nhiệm. Kiểm tra cả phép nhân với những nhãn hiện có.
2. **Thử tải với ID đa dạng:** gửi nhiều request tới cùng route nhưng thay đổi hàng nghìn `order_id`/`client_id` giả lập. Số chuỗi của metric request phải gần như không tăng theo số ID, ngoài những tổ hợp nhãn hữu hạn mới xuất hiện.
3. **Theo dõi dữ liệu tiếp nhận:** quan sát active series, tốc độ tạo series, mẫu trên mỗi lần scrape, tài nguyên collector/TSDB và chi phí lưu. Ví dụ, Prometheus có `prometheus_tsdb_head_series` cho số chuỗi trong head block toàn máy chủ; để quy về từng service cần thêm thống kê phù hợp từ target hoặc backend. Tên metric nội bộ phụ thuộc hệ thống triển khai.
4. **Cảnh báo khi vượt ngân sách:** đặt ngưỡng tăng bất thường hoặc số series vượt giới hạn đã thống nhất; liên hệ với thay đổi instrumentation, route mới, loại client mới và bản phát hành tương ứng.
5. **Ứng phó khi có bùng nổ:** xác định metric/nhãn gây tăng, loại giá trị động tại nguồn, triển khai sửa lỗi; khi cần bảo vệ dịch vụ có thể tạm dừng xuất metric gây sự cố. Kiểm tra lại dashboard, alert và mức mất dữ liệu sau khắc phục.

Nếu nhóm cần thêm khả năng phân tích chi tiết cho một tình huống khẩn cấp, nên dùng trace exemplar hoặc đường dẫn từ metric sang log/trace (khi backend và chính sách dữ liệu cho phép). Không vì một ca điều tra mà mở rộng nhãn `request_id` trên metric chung.

## 9. Tình huống thực tế: một đợt tích hợp đối tác mới

Đội Order API phát hành `GET /orders/{orderId}` cho các đối tác. Ban đầu dashboard hiển thị tỷ lệ lỗi theo route và `caller_tier`. Trong đợt tích hợp, một kỹ sư muốn biết đối tác nào gọi lỗi nhiều nên bổ sung `api_key_id` vào `api_requests_total` và histogram latency. Khi lượng API key và đơn hàng tăng, số chuỗi và tốc độ tạo chuỗi mới tăng theo; dashboard có nguy cơ chậm và backend metric tốn tài nguyên.

Cách sửa gồm ba phần:

1. Bỏ `api_key_id` khỏi metric; giữ `route`, `status_class` và `caller_tier` trong danh sách giá trị được quản lý.
2. Ghi `client_id` nội bộ hoặc mã tương quan đã được phê duyệt trong log/trace có kiểm soát truy cập để truy tìm đối tác cụ thể; tuyệt đối không ghi giá trị API key bí mật.
3. Khi cần báo cáo lỗi theo từng đối tác trên quy mô lớn, phân tích dữ liệu sự kiện theo `client_id` trong kho dữ liệu phù hợp, rồi dùng kết quả tổng hợp làm báo cáo thay vì tạo một time series cho mỗi client trên hệ thống metric realtime.

Sau khi sửa, đội vận hành vẫn xem được “route nào đang lỗi?”, “gói enterprise có đang chậm không?” bằng metric. Câu hỏi “request nào của đối tác A lỗi?” được chuyển sang log/trace có khả năng tra cứu theo định danh tương quan.

## 10. Tự kiểm tra thiết kế

Trước khi phát hành một metric mới cho API, hãy tự trả lời:

- Mỗi nhãn có tập giá trị tối đa rõ ràng không? Có nhãn nào chứa URL, ID thực thể, dữ liệu đầu vào tự do hay bí mật không?
- Nhãn `route` được lấy từ router sau khi khớp tuyến và có fallback cho request không khớp không?
- Nhãn phân loại người gọi có đến từ enum hoặc allowlist được quản lý không? Có cách truy vết một người gọi cụ thể qua log/trace khi thực sự cần không?
- Đã dự toán số tổ hợp nhãn và số chuỗi tăng thêm của histogram chưa?
- Đã thử tải với nhiều ID khác nhau, theo dõi active series/series churn và có ngưỡng cảnh báo chưa?

**Ghi nhớ:** Với API, metric nên mô tả *loại endpoint, loại kết quả và nhóm người gọi*. Định danh tài nguyên, tài khoản hay từng request phù hợp hơn với công cụ truy vết và phân tích chi tiết có kiểm soát. Sự phân tách này giúp tín hiệu quan sát ổn định khi số lượng tài nguyên và khách hàng tăng trưởng.
