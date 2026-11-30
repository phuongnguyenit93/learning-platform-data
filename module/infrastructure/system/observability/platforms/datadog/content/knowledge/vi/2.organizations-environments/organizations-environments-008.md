# Chuẩn bị môi trường thực hành và dữ liệu không nhạy cảm

Một môi trường học Datadog tốt cần đủ dữ liệu để quan sát nhưng đủ đơn giản để giải thích. Người học nên có thể tạo một request, tìm log của nó, xem dấu vết thực thi nếu đã bật APM và hiểu vì sao một biểu đồ thay đổi. Dữ liệu trong bài thực hành cần được tạo riêng cho mục đích học, tránh mang theo thông tin khách hàng, bí mật ứng dụng hoặc cấu hình production không cần thiết.

Mục tiêu của bài là xây dựng một nền thực hành có phạm vi rõ: workload dành cho học tập, nhận diện môi trường nhất quán, dữ liệu tổng hợp, lưu lượng giới hạn và cách xác nhận đường thu thập. Từ nền này có thể tiếp tục học metrics, logs, APM, dashboard và cảnh báo trong Datadog.

## 1. Đầu ra cần có trước khi bắt đầu các bài học

Môi trường được xem là sẵn sàng khi có thể chứng minh các điều sau:

1. Có một ứng dụng thử nghiệm mà người học được phép khởi động, dừng và tạo tình huống lỗi.
2. Workload được nhận diện rõ là môi trường học, ví dụ `env:lab`.
3. Datadog organization và site đích đã được xác định.
4. Thành phần thu thập hoặc tích hợp được chọn có thể nhận dữ liệu từ workload.
5. Dữ liệu mẫu được tạo có chủ đích và không chứa bí mật hay dữ liệu cá nhân không cần thiết.
6. Có một phép thử lưu lượng nhỏ với điểm kết thúc rõ ràng.
7. Có thể tìm được ít nhất một tín hiệu của workload trong Datadog.
8. Biết cách dừng bài thử và ngừng các tài nguyên hoặc đường thu thập chỉ phục vụ bài học.

Không cần bật mọi sản phẩm ngay từ đầu. Có thể bắt đầu bằng metrics hạ tầng và logs, sau đó bổ sung APM hoặc profiler khi runtime và môi trường hỗ trợ.

## 2. Chọn phạm vi tài khoản và tài nguyên

### 2.1. Đặt bài thực hành ở đâu?

Các lựa chọn thường gặp:

| Lựa chọn | Điểm thuận tiện | Điều cần chuẩn bị |
| --- | --- | --- |
| Máy phát triển hoặc máy ảo dành cho học | Dễ khởi động và kiểm tra tại chỗ | Quyền cài/chạy thành phần cần dùng, nguồn log và kết nối gửi dữ liệu |
| Container hoặc namespace dành riêng | Dễ tái tạo và tách cấu hình workload | Cách thu thập container logs, tag và giới hạn tài nguyên |
| Cloud account/project dùng cho thử nghiệm | Có thể học thêm tích hợp cloud | Quyền đọc dữ liệu, tài nguyên có giới hạn và người chịu trách nhiệm |
| Môi trường thử nghiệm dùng chung của nhóm | Có thể tận dụng đường thu thập sẵn có | Quy ước service/env, nơi nhận thông báo và phạm vi được phép thay đổi |

Chọn phạm vi người học có thể giải thích và khôi phục. Môi trường nhỏ với một service dễ dùng để học quan hệ giữa hành vi ứng dụng và dữ liệu hơn một hệ thống nhiều thành phần chưa được hiểu rõ.

### 2.2. Xác định ranh giới trong Datadog

Ghi lại organization, site, người hoặc nhóm chịu trách nhiệm và nơi xem dữ liệu. Nếu bài học dùng chung organization với workload khác, tag `env:lab` và `service` giúp phân loại dữ liệu.

Tag phục vụ lọc và tương quan; khả năng hạn chế quyền truy cập phải được thực hiện bằng cơ chế quyền phù hợp. Một dashboard lọc `env:lab` không tự giới hạn người xem chỉ được truy cập dữ liệu lab.

Thông báo thử nghiệm cần có nơi nhận dành cho thử hoặc phạm vi phù hợp. Nếu chưa có nơi nhận được phép, có thể chuẩn bị truy vấn và monitor trong trạng thái phù hợp với quy trình của tổ chức trước khi thực hiện phép thử gửi thông báo.

### 2.3. Ghi lại một hợp đồng cấu hình

Ví dụ sau là bản mô tả thiết kế, không phải file cấu hình Datadog dùng trực tiếp:

```yaml
lab:
  owner: learning-team
  service: learning-checkout-api
  env: lab
  version: lab-v1
  organization_alias: approved-learning-organization
  site_alias: approved-datadog-site

limits:
  request_count_per_exercise: 20
  concurrent_clients: 1
  stop_after_exercise: true

telemetry:
  logs: structured-json
  metrics: selected-host-or-container-metrics
  apm: enable-in-a-later-exercise
  data_source: synthetic-only
```

Các con số là mức giới hạn minh họa, có thể thay đổi theo môi trường. Quan trọng là giới hạn có chủ đích và người học biết khi nào bài thử đã kết thúc.

## 3. Thiết kế bộ dữ liệu tổng hợp

### 3.1. Ưu tiên tạo dữ liệu từ đầu

Dữ liệu tổng hợp được tạo riêng giúp kiểm soát schema, giá trị và hành vi. Chẳng hạn, bài học về checkout có thể dùng một danh mục sản phẩm và khách hàng giả:

```json
{
  "dataset": "observability-lab-v1",
  "customers": [
    { "customer_ref": "demo_customer_001", "segment": "standard" },
    { "customer_ref": "demo_customer_002", "segment": "premium" }
  ],
  "products": [
    { "sku": "DEMO-BOOK-01", "price_units": 120 },
    { "sku": "DEMO-BOOK-02", "price_units": 180 }
  ]
}
```

Không cần tên thật, email thật, địa chỉ, số điện thoại hay thông tin thanh toán để học cách lọc log hoặc đọc độ trễ. Các mã `demo_customer_001` và `DEMO-BOOK-01` chỉ mang ý nghĩa trong bộ dữ liệu học.

Việc đổi tên khách hàng nhưng giữ nguyên nội dung giao dịch thật chưa bảo đảm dữ liệu không nhạy cảm. Một trường chi tiết, thông điệp lỗi hoặc chuỗi tự do vẫn có thể mang thông tin nguồn. Tạo bộ dữ liệu nhỏ từ đầu thường dễ kiểm chứng hơn sao chép dữ liệu thật rồi cố loại bỏ từng phần.

### 3.2. Giữ tính thực tế ở cấu trúc và quan hệ

Dữ liệu học vẫn cần đủ cấu trúc để luyện tập:

- Có một số loại thao tác ổn định, ví dụ `checkout` và `health`.
- Có một số kết quả hữu hạn, ví dụ `success` và `dependency_error`.
- Có timestamp thật của lần thử để tìm đúng cửa sổ thời gian.
- Có định danh riêng cho thao tác trong logs hoặc traces khi cần nối dữ liệu.
- Có service, môi trường và phiên bản nhất quán.
- Có thời lượng và trạng thái phản hồi với đơn vị rõ ràng.

Tính thực tế nằm ở cách dữ liệu mô tả hành vi hệ thống, không cần đến danh tính thật của con người.

### 3.3. Phân loại trường được thu thập

| Nhóm trường | Ví dụ dùng trong lab | Cách sử dụng |
| --- | --- | --- |
| Ngữ cảnh ổn định | `service`, `env`, `version`, `scenario` | Lọc và phân nhóm theo nhu cầu từng loại tín hiệu |
| Kết quả thao tác | `status_code`, `outcome`, `duration_ms` | Đọc hành vi và đối chiếu độ trễ/lỗi |
| Định danh chi tiết | `request_id`, `order_ref` giả | Tìm một thao tác trong log hoặc trace; cân nhắc trước khi dùng làm tag metric |
| Dữ liệu không cần cho bài học | Nội dung request body, toàn bộ headers | Không thu thập mặc định |
| Bí mật hoạt động | API key, token, mật khẩu | Quản lý bằng cơ chế bí mật, không đưa vào log hay fixture |

Các giá trị chi tiết có thể có cardinality cao dù được tạo giả. Vì vậy, “không nhạy cảm” và “phù hợp để làm tag metric” là hai tiêu chí riêng.

## 4. Một ứng dụng HTTP tối giản cho bài học

Ứng dụng dưới đây dùng các mô-đun chuẩn của Node.js, tạo dữ liệu tổng hợp và chỉ lắng nghe trên loopback. Nó có ba kịch bản:

| Kịch bản | HTTP status | Hành vi |
| --- | --- | --- |
| `ok` | 200 | Trả kết quả tổng hợp bình thường |
| `slow` | 200 | Chờ có chủ đích trước khi trả kết quả |
| `error` | 503 | Trả lỗi phụ thuộc được mô phỏng |

Đoạn mã cung cấp nguồn HTTP và JSON logs. Nó chưa tự gửi metrics ứng dụng hoặc traces đến Datadog. Các phần đó được nối bằng cách thu thập và instrumentation phù hợp trong các bài học tiếp theo.

Lưu nội dung thành `demo-server.mjs` trong thư mục thực hành riêng:

```javascript
import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { setTimeout as wait } from 'node:timers/promises';

const context = {
  service: 'learning-checkout-api',
  env: 'lab',
  version: 'lab-v1'
};

const allowedScenarios = new Set(['ok', 'slow', 'error']);

function sendJson(response, statusCode, body) {
  response.writeHead(statusCode, {
    'content-type': 'application/json; charset=utf-8'
  });
  response.end(JSON.stringify(body));
}

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url ?? '/', 'http://localhost');

  if (request.method === 'GET' && url.pathname === '/health') {
    sendJson(response, 200, { status: 'ok', env: context.env });
    return;
  }

  if (request.method !== 'GET' || url.pathname !== '/demo/checkout') {
    sendJson(response, 404, { error: 'route_not_found' });
    return;
  }

  const candidate = url.searchParams.get('scenario') ?? 'ok';
  if (!allowedScenarios.has(candidate)) {
    sendJson(response, 400, { error: 'unsupported_scenario' });
    return;
  }

  const scenario = candidate;
  const requestId = `lab-${randomUUID()}`;
  const started = performance.now();

  if (scenario === 'slow') {
    await wait(250);
  }

  const failed = scenario === 'error';
  const statusCode = failed ? 503 : 200;
  const durationMs = Number((performance.now() - started).toFixed(2));

  const record = {
    timestamp: new Date().toISOString(),
    level: failed ? 'ERROR' : 'INFO',
    ...context,
    event: 'checkout_completed',
    route: '/demo/checkout',
    scenario,
    outcome: failed ? 'dependency_error' : 'success',
    status_code: statusCode,
    duration_ms: durationMs,
    request_id: requestId,
    customer_ref: 'demo_customer_001',
    sku: 'DEMO-BOOK-01',
    message: failed
      ? 'Synthetic dependency failure'
      : 'Synthetic checkout completed'
  };

  console.log(JSON.stringify(record));

  sendJson(response, statusCode, {
    synthetic: true,
    request_id: requestId,
    outcome: record.outcome,
    scenario
  });
});

server.listen(8080, '127.0.0.1', () => {
  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: 'INFO',
    ...context,
    event: 'lab_started',
    message: 'Synthetic lab listening on loopback port 8080'
  }));
});
```

Khởi động bằng một phiên bản Node.js hỗ trợ các API dùng trong ví dụ:

```powershell
node .\demo-server.mjs
```

Giữ cửa sổ tiến trình mở để quan sát stdout và dừng sau bài thử theo cách vận hành môi trường. Nếu dùng container hoặc máy ảo, cách lắng nghe và truy cập phải được điều chỉnh theo thiết kế mạng được phép; địa chỉ loopback chỉ cho phép truy cập trong phạm vi mạng tương ứng của tiến trình.

### 4.1. Vì sao ứng dụng chỉ ghi một tập trường cố định?

Đoạn mã không ghi toàn bộ URL, body hoặc headers. Giá trị `scenario` được giới hạn trong một tập cho phép. Log dùng một route chuẩn hóa thay vì chuỗi đường dẫn tùy ý do máy khách gửi vào.

Thiết kế này tạo đủ ngữ cảnh để học mà không vô tình đưa nội dung ngoài dự kiến vào dữ liệu quan sát. Khi cần thêm trường cho một bài cụ thể, thêm có chủ đích rồi kiểm tra đầu ra.

### 4.2. Hiểu đúng thời lượng mẫu

`duration_ms` trong ví dụ đo phần xử lý trong handler được chỉ định, đến trước thời điểm gửi response. Nó không đo toàn bộ thời gian người dùng nhận dữ liệu qua mạng.

Kịch bản `slow` tạo thời gian chờ bằng timer, không chủ đích tạo tải CPU cao. Vì vậy, request chậm hơn trong khi CPU gần như không tăng là kết quả có thể giải thích được. Đây là bài tập tốt để phân biệt thời gian thực trôi qua với thời gian CPU.

`request_id` là định danh ứng dụng trong log và response. Nó chưa phải trace ID. Khi bật APM, cơ chế tương quan log với trace cần được thiết lập bằng instrumentation và định dạng phù hợp.

## 5. Tạo lưu lượng nhỏ và có điểm kết thúc

Kiểm tra trước endpoint sức khỏe:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8080/health'
```

Sau đó tạo một request bình thường:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8080/demo/checkout?scenario=ok'
```

Có thể tạo một chuỗi thử hữu hạn, tuần tự:

```powershell
for ($labRequestIndex = 1; $labRequestIndex -le 20; $labRequestIndex++) {
    Invoke-RestMethod -Uri 'http://127.0.0.1:8080/demo/checkout?scenario=ok'
    Start-Sleep -Seconds 1
}
```

Vòng lặp chỉ có một máy khách tuần tự và 20 request. Nó dùng để tạo dữ liệu quan sát, không phải phép đo tải cực đại hay benchmark.

Để quan sát tình huống chậm, gọi vài lần với `scenario=slow`. Để tạo lỗi mô phỏng, gọi với `scenario=error`; các công cụ HTTP có thể báo lỗi ở phía lệnh vì response có status 503. Đây là kết quả được thiết kế cho kịch bản đó, cần đối chiếu với JSON log của ứng dụng.

Trước khi phát nhiều lượt thử, ghi lại thời điểm bắt đầu và kịch bản. Một danh sách nhỏ giúp tìm đúng cửa sổ trong Datadog:

| Lượt thử | Kịch bản | Số request dự kiến | Kỳ vọng |
| --- | --- | --- | --- |
| A | `ok` | 20 | Log kết quả thành công, response 200 |
| B | `slow` | 5 | Thời lượng handler tăng quanh khoảng chờ được tạo |
| C | `error` | 3 | Log lỗi tổng hợp, response 503 |

Thời gian thực tế có thể cao hơn do lập lịch và môi trường chạy. Số lượng dữ liệu tìm thấy ở cuối pipeline còn phụ thuộc chính sách thu thập, lấy mẫu và lưu giữ; cần kiểm tra trước khi coi số bản ghi là số request đầy đủ.

## 6. Nối ứng dụng với đường thu thập Datadog

### 6.1. Chọn tuyến cho từng tín hiệu

```mermaid
flowchart LR
    A[Ứng dụng tổng hợp] --> L[JSON logs trên stdout hoặc nguồn log đã chọn]
    L --> C[Bộ thu thập logs]
    H[Host hoặc container] --> G[Agent hoặc tích hợp hạ tầng]
    A --> T[Instrumentation APM khi được bật]
    T --> R[Đầu nhận tracing được cấu hình]
    C --> D[Datadog organization và site đã chọn]
    G --> D
    R --> D
```

Ứng dụng chạy trên máy, container hoặc nền tảng khác có cách thu log riêng. Cần chọn một nguồn mà bộ thu thập đọc được: stdout container, file có đường dẫn và quyền phù hợp hoặc cơ chế được nền tảng hỗ trợ.

Không mặc định rằng một ứng dụng in log ra terminal đã tự trở thành nguồn log trong Datadog. Bộ thu thập phải được cấu hình theo đúng tuyến.

### 6.2. Thống nhất service, môi trường và phiên bản

Với ví dụ trong bài, kỳ vọng dữ liệu ứng dụng được nhận diện là:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

Các tag này cần được cung cấp qua cơ chế phù hợp với Agent, integration hoặc instrumentation. Trường JSON do ứng dụng phát và tag chuẩn ở nền tảng cần được kiểm chứng sau xử lý; tên trường giống nhau chưa tự bảo đảm mọi loại tín hiệu đã liên kết đúng.

Tránh cấu hình nguồn là `env:lab` nhưng một lớp triển khai khác lại bổ sung `env:prod`. Nếu thấy giá trị mâu thuẫn, kiểm tra nơi cấp tag và quy tắc ưu tiên của đường tích hợp.

### 6.3. Quản lý bí mật cho đường gửi

API key hoặc thông tin xác thực thực sự cần cho việc kết nối phải được cấp qua cơ chế bí mật phù hợp. Không đưa chúng vào JSON log mẫu, response HTTP, screenshot học tập hoặc repository.

Tài liệu thực hành có thể dùng tên tham chiếu như `lab-datadog-api-key`, không cần chứa giá trị thật. Một giá trị giả không thể thay thế khóa hợp lệ khi kiểm chứng kết nối; việc quản lý bí mật hoạt động và việc tạo dữ liệu tổng hợp là hai phần riêng.

Nếu dùng chung organization, đặt tên khóa theo mục đích giúp quản lý và luân chuyển. Tên khóa không tự tạo giới hạn rằng nó chỉ được gửi dữ liệu mang `env:lab`; cần hiểu phạm vi của cơ chế xác thực đang dùng.

### 6.4. Bổ sung APM và profiles theo câu hỏi học

Sau khi HTTP và logs đã ổn định, có thể thêm thư viện hoặc phương thức instrumentation Datadog hỗ trợ cho runtime. Kiểm tra cách khởi tạo, đầu nhận, service/env/version và khả năng tương quan log.

Với profiles, xác nhận runtime, loại profile và điều kiện hỗ trợ. Bài thử chờ timer có thể ít làm nổi bật profile CPU; khi học CPU hoặc allocation, cần một tình huống riêng có hành vi tương ứng và giới hạn rõ ràng.

Không thêm dữ liệu ngẫu nhiên hoặc tải không giới hạn chỉ để biểu đồ trông lớn hơn. Mỗi bài thử cần một câu hỏi quan sát cụ thể.

## 7. Kiểm tra dữ liệu trước khi gửi và sau khi tiếp nhận

### 7.1. Kiểm tra tại nguồn

Tạo một request rồi đọc log tương ứng tại nơi ứng dụng phát. Xác nhận:

- Có đúng một bản ghi kết quả theo thiết kế handler cho request hợp lệ.
- JSON hợp lệ và mỗi bản ghi ở một dòng nếu tuyến thu thập yêu cầu như vậy.
- Timestamp có thể diễn giải rõ.
- `service`, `env`, `version` đúng.
- `scenario`, `outcome` và `status_code` nhất quán.
- Không có headers, body, khóa hoặc dữ liệu ngoài schema đã chọn.

Ứng dụng có thể tạo thêm log từ thư viện, runtime hoặc nền tảng triển khai. Vì vậy, kiểm tra cả nguồn thực tế đã cấu hình, không chỉ dòng log được viết trong đoạn mã mẫu.

### 7.2. Kiểm tra trong Datadog

Tìm dữ liệu trong đúng organization, khoảng thời gian và môi trường. Bắt đầu từ service đã đặt, sau đó dùng `request_id` trong response để tìm log của request khi trường đã được phân tích và có thể tìm kiếm theo cấu hình.

Xác nhận timestamp của sự kiện, mức độ log, các trường đã parse và tag. Nếu không thấy dữ liệu, lần lượt kiểm tra nguồn, quyền đọc, cấu hình thu thập, kết nối gửi, pipeline và bộ lọc truy vấn.

Không thấy một bản ghi không đủ để kết luận request không xảy ra. Có thể có lấy mẫu, lọc, độ trễ tiếp nhận, sai timestamp hoặc dữ liệu nằm ngoài phạm vi tìm kiếm.

### 7.3. Nhận diện khác biệt giữa tạo và giữ dữ liệu

Đối với bài thử 20 request:

```text
20 request đã gửi
  → số request được ứng dụng thực sự xử lý
  → số log ứng dụng phát
  → số log bộ thu thập nhận
  → số log được gửi và tiếp nhận
  → số log có thể tìm kiếm theo chính sách đang áp dụng
```

Nếu các con số khác nhau, tìm ranh giới bắt đầu khác. Tập dữ liệu đã được lấy mẫu hoặc lựa chọn để lưu không nên được diễn giải như bản ghi đầy đủ của mọi request nếu chưa có cơ sở.

## 8. Dữ liệu không nhạy cảm cần được bảo vệ ở cả đường đi

### 8.1. Các nguồn dễ đưa thông tin ngoài dự kiến vào telemetry

| Nguồn | Rủi ro trong thực hành | Cách chuẩn bị |
| --- | --- | --- |
| Request headers | Token hoặc cookie từ công cụ gọi HTTP | Gọi endpoint thử bằng dữ liệu tối thiểu, không log toàn bộ headers |
| Request body | Nội dung thật được sao chép để thử | Dùng fixture tổng hợp với schema rõ |
| Chuỗi URL | Định danh hoặc tham số ngoài dự kiến | Dùng route ổn định và tập tham số cho phép |
| Exception message | Có thể chứa câu truy vấn, đường dẫn hoặc dữ liệu đầu vào | Xem log thực tế, chỉ giữ thông tin cần học |
| Biến môi trường | Có thể chứa thông tin xác thực | Không in toàn bộ môi trường khi chẩn đoán |
| Tên host hoặc nhãn tài nguyên | Có thể tiết lộ ngữ cảnh nội bộ không cần chia sẻ | Chọn phạm vi hiển thị và xuất dữ liệu phù hợp |
| Ảnh chụp và bản xuất | Có thể mang theo khóa, danh tính hoặc dữ liệu nguồn khác | Chọn đúng phạm vi trước khi chia sẻ kết quả bài học |

Trong bài lab, cách giảm rủi ro hiệu quả là giới hạn dữ liệu từ nguồn và chỉ thu những trường có mục đích rõ. Các cơ chế lọc hoặc che dữ liệu hỗ trợ lớp xử lý bổ sung theo khả năng hệ thống, nhưng cần được kiểm chứng bằng đầu ra thực tế.

### 8.2. Không coi hashing là cách biến mọi dữ liệu thành không nhạy cảm

Một định danh thật được băm vẫn có thể có tính liên kết hoặc bị suy đoán trong một số điều kiện. Thay tên trường hoặc mã hóa cách biểu diễn không tự thay đổi bản chất nguồn dữ liệu.

Đối với mục tiêu học trong bài, không cần giữ quan hệ với dữ liệu production. Dùng một bộ định danh tổng hợp mới giúp giảm phụ thuộc đó và làm bài thử dễ tái tạo.

### 8.3. Dữ liệu phụ trợ cũng cần được xem xét

Dù ứng dụng dùng fixture tổng hợp, Agent hoặc tích hợp có thể thu metadata của host, container hoặc tài khoản cloud. Cần biết loại dữ liệu nào đang được bật và giới hạn nguồn thu theo môi trường thực hành.

Khi cần chia sẻ bài học, chọn các kết quả của service lab. Không xuất một góc nhìn rộng chứa workload không thuộc bài thử chỉ vì nó ở cùng organization.

## 9. Quản lý tài nguyên và chi phí của bài thực hành

Một lab nhỏ vẫn có thể tạo nhiều dữ liệu nếu chạy lặp vô hạn, log ở mức quá chi tiết hoặc gắn định danh duy nhất vào tag metric.

Thiết kế nên có:

- Số request và mức đồng thời hữu hạn.
- Thời điểm bắt đầu/kết thúc bài thử.
- Một danh sách service và nguồn thu dành cho lab.
- Tập tag ổn định, có lý do cho từng chiều phân nhóm.
- Chính sách dữ liệu phù hợp mục đích học và cấu hình tài khoản.
- Chủ sở hữu cho những tài nguyên còn chạy sau buổi học.

Theo dõi lượng dữ liệu thực tế trước khi tăng số lượt thử. Các giai đoạn thu thập, tiếp nhận, lập chỉ mục và lưu giữ có thể có cách quản lý cùng tác động sử dụng khác nhau; giảm dữ liệu ở một chặng không nhất thiết giảm mọi thành phần trước đó.

Với bài mẫu, `scenario` chỉ có ba giá trị nên dễ phân nhóm. `request_id` khác nhau cho mỗi thao tác, phù hợp cho tìm một log hoặc liên kết chi tiết theo thiết kế, cần tránh tự động thêm vào mọi metric.

## 10. Kịch bản xác nhận môi trường sẵn sàng

Thực hiện các lượt sau theo thứ tự, ghi lại thời gian và bằng chứng.

### Lượt 1: kết nối cơ bản

- Gọi `/health` và xác nhận ứng dụng phản hồi.
- Kiểm tra thành phần thu thập đang hoạt động.
- Xem một metric hạ tầng hoặc container phù hợp trong Datadog nếu tuyến đó đã bật.

Lượt này xác nhận từng lớp cơ bản. Phản hồi HTTP thành công không tự chứng minh đường telemetry hoạt động.

### Lượt 2: log có thể tìm

- Gọi một request `scenario=ok`.
- Lấy `request_id` từ response.
- Tìm JSON log tại nguồn và sau đó trong Datadog.
- Xác nhận service, môi trường, phiên bản, timestamp và kết quả.

Nếu chưa thể tìm theo trường riêng, kiểm tra việc parse và khả năng truy vấn của đường logs đang dùng. Ghi rõ phần nào đã hoạt động, phần nào còn thiếu.

### Lượt 3: thay đổi độ trễ có thể giải thích

- Gọi một nhóm nhỏ `scenario=ok`, sau đó `scenario=slow`.
- Đối chiếu `duration_ms` của log với thời gian phía máy khách.
- Nếu APM đã bật, xem span của những request đó.
- Giải thích vì sao hai cách đo thời lượng không bắt buộc có giá trị bằng nhau.

### Lượt 4: lỗi tổng hợp có thể nhận diện

- Gọi vài request `scenario=error`.
- Xác nhận response 503 và log mức `ERROR` của ứng dụng.
- Nếu APM đã bật, kiểm tra cách instrumentation ghi nhận response và lỗi theo cấu hình.
- Xác nhận dữ liệu lỗi không chứa dữ liệu thật và không dẫn tới thông báo ngoài phạm vi thử.

### Lượt 5: trạng thái sau bài thử

- Dừng việc phát request.
- Xác nhận không có vòng lặp hoặc tài nguyên phát tải còn chạy ngoài dự kiến.
- Ghi lại đối tượng Datadog đã tạo cho bài thử và chủ sở hữu.
- Dừng ứng dụng hoặc giữ nó theo kế hoạch cho bài tiếp theo.

Một dashboard không còn dữ liệu mới sau khi dừng ứng dụng có thể là trạng thái dự kiến. Cách monitor xử lý dữ liệu thiếu phải được thiết kế riêng, tránh coi việc dừng lab là sự cố production.

## 11. Xử lý một số tình huống thường gặp

| Tình huống | Hướng kiểm tra |
| --- | --- |
| Không gọi được ứng dụng | Tiến trình đang chạy, port có khả dụng, phạm vi loopback/container/VM và địa chỉ máy khách |
| Có response nhưng không có log | Đúng route/kịch bản, nơi stdout được đưa đến, nguồn log thực tế |
| Có log tại nguồn nhưng không thấy trong Datadog | Quyền đọc, nguồn thu, lỗi gửi, đúng site/organization, pipeline và bộ lọc thời gian |
| Log xuất hiện nhưng sai service hoặc env | Các lớp cấp tag, ánh xạ trường và quy tắc ưu tiên của tích hợp |
| `slow` chậm nhưng CPU không tăng | Timer tạo chờ; đây không phải kịch bản tạo CPU load |
| Không có trace dù có log | APM chưa bật hoặc cấu hình instrumentation/đầu nhận chưa đúng; ứng dụng mẫu không tự tạo trace |
| Không nối log với trace | Ngữ cảnh trace chưa được chèn hoặc chưa được phân tích đúng; `request_id` không tự là trace ID |
| Chi phí hoặc khối lượng tăng bất thường | Vòng lặp chưa dừng, thu log lặp, nguồn quá rộng hoặc tag cardinality cao |
| Dữ liệu ngoài lab xuất hiện trong kết quả chia sẻ | Bộ lọc hoặc phạm vi xuất quá rộng; chọn lại nguồn và đối tượng phù hợp |

## 12. Hồ sơ bàn giao môi trường học

Sau khi chuẩn bị, tạo một bản ghi ngắn cho người học hoặc người tiếp quản:

```text
Mục đích: học quan sát HTTP service bằng dữ liệu tổng hợp
Service: learning-checkout-api
Environment: lab
Version: lab-v1
Nguồn dữ liệu: ứng dụng thử, không sao chép dữ liệu production
Organization/site: phạm vi đã được chọn và xác nhận
Chủ sở hữu: người hoặc nhóm chịu trách nhiệm
Cách chạy/dừng: đường dẫn và quy trình trong môi trường thực tế
Tuyến metrics: thành phần thu thập và phạm vi đã bật
Tuyến logs: nguồn, bộ thu thập và cách tìm dữ liệu
Tuyến APM: đã bật hoặc chưa bật, cách kiểm chứng nếu có
Phép thử: số request, kịch bản và thời gian thử
Nơi nhận thông báo: phạm vi dành cho bài học nếu được dùng
Điểm còn thiếu: những khả năng chưa được cấu hình hoặc xác nhận
```

Không ghi giá trị bí mật vào hồ sơ. Có thể ghi tham chiếu đến nơi quản lý bí mật hoặc người chịu trách nhiệm cấp quyền.

Môi trường học sẵn sàng khi người học tạo được một hành vi nhỏ, nhận diện đúng dữ liệu của nó và giải thích được đường đi tới Datadog. Bộ dữ liệu tổng hợp, giới hạn thử rõ ràng và ngữ cảnh `service`/`env`/`version` nhất quán giúp các bài học tiếp theo tập trung vào quan sát và điều tra, đồng thời giữ phạm vi dữ liệu dễ kiểm soát.