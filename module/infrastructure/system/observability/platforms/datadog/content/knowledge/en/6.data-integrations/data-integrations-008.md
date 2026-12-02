# Viết custom Agent check khi chưa có integration phù hợp

Một hệ thống nội bộ có thể cung cấp trạng thái hữu ích qua HTTP hoặc một giao diện riêng nhưng chưa có integration Datadog đáp ứng đúng nhu cầu. Custom Agent check cho phép bổ sung logic thu thập trong Agent: đọc nguồn, kiểm tra dữ liệu, phát metrics và ghi nhận khả năng lấy dữ liệu.

Custom check cũng tạo ra mã phải được vận hành. Nó cần hợp đồng dữ liệu, giới hạn thời gian, cách xử lý lỗi, kiểm thử và chủ sở hữu. Mục tiêu là thêm một đường quan sát có thể giải thích, không biến Agent thành nơi chạy mọi công việc nghiệp vụ.

Bài học xây dựng một check nhỏ đọc độ sâu hàng đợi từ HTTP JSON. Dữ liệu mẫu được tạo tổng hợp trong môi trường lab.

## 1. Khi nào cần custom check?

Trước khi viết mã, kiểm tra các lựa chọn đã có:

| Khả năng của nguồn | Lựa chọn cần xem xét |
| --- | --- |
| Đã có integration phù hợp | Dùng và cấu hình integration đó theo khả năng thực tế |
| Có endpoint Prometheus/OpenMetrics | Có thể dùng integration tương ứng thay vì tự parse lại |
| Ứng dụng chủ động phát metric nghiệp vụ | DogStatsD hoặc API tiếp nhận được hỗ trợ có thể phù hợp |
| Có HTTP JSON hoặc giao diện riêng cần chuyển thành metrics | Custom check có thể là lựa chọn |
| Cần theo dõi đường đi của request | Cần tracing/instrumentation, không chỉ một check định kỳ |

Một custom check phù hợp thường có phạm vi nhỏ, dữ liệu nguồn ổn định và công việc thu thập hữu hạn. Không đưa một tác vụ xử lý dữ liệu lớn, thay đổi nghiệp vụ hoặc quét toàn hệ thống không giới hạn vào vòng chạy Agent.

## 2. Luồng dữ liệu của ví dụ

```mermaid
flowchart LR
    S[Endpoint JSON tổng hợp] --> C[Custom Agent check]
    C --> V[Kiểm tra schema và giá trị]
    V --> M[Gauge: số công việc đang chờ]
    V --> H[Service check: có lấy được dữ liệu không]
    M --> A[Đường gửi của Agent]
    H --> A
    A --> D[Datadog]
```

Nguồn mẫu trả:

```json
{
  "depth": 7
}
```

Hợp đồng:

| Mục | Quy định |
| --- | --- |
| Phương thức | HTTP GET |
| Nội dung | JSON object |
| Trường bắt buộc | `depth` |
| Kiểu giá trị | Số nguyên không âm, không chấp nhận boolean |
| Ý nghĩa | Số công việc đang chờ tại thời điểm nguồn đo |
| Đơn vị | Job/công việc |
| Tác động | Chỉ đọc trạng thái, không tạo hoặc xóa job |

Trường `depth` không phải tổng công việc đã hoàn thành, nên được phát như gauge. Nếu nguồn đổi ý nghĩa thành số tích lũy, phải xem lại loại metric và cách chuyển đổi.

## 3. Những thành phần cần chuẩn bị

Một custom check dạng file thường có hai phần:

```text
checks.d/
└─ learning_queue.py

conf.d/
└─ learning_queue.d/
   └─ conf.yaml
```

Với cách cài Agent Linux thông dụng, chúng thường nằm dưới `/etc/datadog-agent`. Trên Windows, thư mục cấu hình thường nằm dưới `%ProgramData%\Datadog`. Container hoặc hệ thống quản lý triển khai có cách cung cấp file riêng.

Tên module check và thư mục cấu hình phải khớp theo cơ chế Agent nạp check. Ví dụ dùng tên `learning_queue` ở cả hai nơi.

### 3.1. Môi trường Python của Agent

Custom check chạy trong môi trường mà Agent sử dụng, với API check và thư viện có sẵn theo bản cài. Không mặc định môi trường Python của terminal giống môi trường đó.

Chạy file trực tiếp bằng một Python hệ thống không tương đương chạy qua Agent. Cũng không cài gói tùy ý vào môi trường hệ thống rồi giả định Agent sẽ import được.

Ví dụ dùng API `AgentCheck` và HTTP wrapper của bộ thư viện Agent. Cần xác nhận khả năng tương thích với phiên bản Agent triển khai. Nếu cần phụ thuộc bổ sung, quản lý chúng theo cơ chế được hỗ trợ và có thể tái tạo.

### 3.2. Quyền và vị trí nguồn

Agent cần đọc file check, file cấu hình và truy cập endpoint từ môi trường mạng của nó. Tài khoản chạy Agent có thể khác tài khoản người học mở terminal.

`127.0.0.1` chỉ đúng khi endpoint có thể tiếp cận qua loopback của chính môi trường Agent. Nếu nguồn ở một container hoặc máy khác, dùng địa chỉ được phép theo thiết kế mạng.

## 4. Tạo một nguồn JSON tổng hợp

Nếu chưa có endpoint thử, có thể tạo nguồn bằng Node.js trong môi trường thực hành. Lưu thành `queue-source.mjs`:

```javascript
import http from 'node:http';

const server = http.createServer((request, response) => {
  if (request.method !== 'GET' || request.url !== '/status') {
    response.writeHead(404);
    response.end();
    return;
  }

  response.writeHead(200, {
    'content-type': 'application/json; charset=utf-8'
  });
  response.end(JSON.stringify({ depth: 7 }));
});

server.listen(9106, '127.0.0.1', () => {
  console.log('Synthetic queue source: http://127.0.0.1:9106/status');
});
```

Khởi động với môi trường Node.js hỗ trợ các API của ví dụ:

```powershell
node .\queue-source.mjs
```

Kiểm tra nguồn từ môi trường phù hợp:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:9106/status'
```

Nguồn chỉ trả một giá trị tổng hợp cố định, chưa phải hệ thống queue thật. Dùng nó để chứng minh check đọc, kiểm tra và phát dữ liệu đúng trước khi kết nối một nguồn phức tạp hơn.

## 5. Viết file learning_queue.py

Nội dung minh họa:

```python
import math

from requests.exceptions import RequestException

from datadog_checks.base import AgentCheck


class LearningQueueCheck(AgentCheck):
    SERVICE_CHECK_NAME = "learning.queue.source.can_collect"
    METRIC_NAME = "learning.queue.depth"

    def check(self, instance):
        url = instance.get("url")
        queue = instance.get("queue")
        timeout = instance.get("timeout", 2)
        configured_tags = instance.get("tags", [])

        if not isinstance(url, str) or not url.strip():
            raise ValueError("A non-empty url is required")

        if not isinstance(queue, str) or not queue.strip():
            raise ValueError("A non-empty queue is required")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a positive finite number")

        if not isinstance(configured_tags, list) or not all(
            isinstance(tag, str) for tag in configured_tags
        ):
            raise ValueError("tags must be a list of strings")

        tags = list(configured_tags)
        tags.append("queue:{}".format(queue))

        try:
            response = self.http.get(url, timeout=timeout)
            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict):
                raise ValueError("Response must be a JSON object")

            depth = payload.get("depth")
            if (
                isinstance(depth, bool)
                or not isinstance(depth, int)
                or depth < 0
            ):
                raise ValueError("depth must be a non-negative integer")

        except (RequestException, ValueError) as error:
            self.service_check(
                self.SERVICE_CHECK_NAME,
                AgentCheck.CRITICAL,
                tags=tags,
                message="Queue status collection failed",
            )
            self.log.warning(
                "Queue status collection failed (%s)",
                type(error).__name__,
            )
            return

        self.gauge(self.METRIC_NAME, depth, tags=tags)
        self.service_check(
            self.SERVICE_CHECK_NAME,
            AgentCheck.OK,
            tags=tags,
        )
```

Đây là một check có phạm vi nhỏ để học cơ chế. Khi đưa vào vận hành, cần đánh giá thêm hợp đồng endpoint, xác thực, kích thước phản hồi, cách retry và khả năng tương thích của môi trường.

### 5.1. Vì sao kế thừa AgentCheck?

`AgentCheck` cung cấp giao diện để Agent chạy check và nhận dữ liệu phát ra. `self.gauge` gửi một phép đo gauge vào đường xử lý metrics của Agent; `self.service_check` phát một trạng thái service check.

Check không cần tự tạo HTTP request đến Datadog intake hoặc tự giữ API key Datadog. Nó dùng đường gửi Agent đã được cấu hình.

### 5.2. Vì sao dùng HTTP wrapper?

`self.http` cung cấp cơ chế HTTP của thư viện check trong Agent. Nó giúp sử dụng các khả năng cấu hình và hành vi được hỗ trợ của môi trường thay vì tự tạo một lớp mạng không có quy ước.

Cần hiểu những tùy chọn thực tế của integration wrapper khi bổ sung auth, proxy, TLS hoặc retry. Không chép một khóa từ thư viện khác rồi giả định wrapper sẽ nhận nó.

### 5.3. Vì sao kiểm tra kiểu boolean riêng?

Trong Python, boolean có quan hệ kiểu với số nguyên. Nếu chỉ kiểm tra `isinstance(depth, int)`, giá trị JSON `true` có thể được chấp nhận như một số.

Hợp đồng queue depth yêu cầu một số nguyên không âm. Loại trừ boolean giúp tránh một nguồn sai schema âm thầm trở thành metric 1 hoặc 0.

### 5.4. Vì sao không gửi 0 khi đọc thất bại?

Lỗi lấy dữ liệu không có nghĩa hàng đợi trống. Gửi 0 khi timeout hoặc JSON lỗi sẽ biến một khoảng mù thành dấu hiệu khỏe giả.

Ví dụ chỉ gửi gauge khi dữ liệu hợp lệ. Khi không lấy được, nó phát service check báo việc thu thập thất bại. Monitor theo queue depth cần có chính sách dữ liệu thiếu phù hợp nếu sau đó không có điểm gauge mới.

### 5.5. Service check này đo khả năng thu thập

Tên `learning.queue.source.can_collect` và trạng thái của nó có nghĩa:

| Trạng thái | Ý nghĩa trong ví dụ |
| --- | --- |
| OK | Đã đọc được phản hồi hợp lệ và phát phép đo |
| CRITICAL | Không lấy được trạng thái theo hợp đồng trong lần chạy đó |

OK không có nghĩa queue depth ở mức chấp nhận được. Queue có thể có 100.000 job nhưng vẫn trả JSON hợp lệ. Điều kiện backlog cần được đánh giá riêng theo công suất và yêu cầu vận hành.

Ngược lại, CRITICAL không chứng minh queue đã hỏng. Có thể đường mạng, xác thực, endpoint hoặc schema đang có vấn đề.

### 5.6. Vì sao thông báo lỗi không chứa toàn bộ response?

Phản hồi hoặc exception có thể chứa URL, dữ liệu hoặc thông tin xác thực ngoài nhu cầu. Ví dụ ghi một thông điệp ổn định và tên loại lỗi, không in toàn bộ body hay cấu hình instance.

Nếu cần thêm chẩn đoán, chọn những trường có mục đích và kiểm tra dữ liệu thực tế. Không bật log toàn bộ môi trường hoặc headers để chữa một lỗi đơn lẻ.

## 6. Cấu hình instance cho check

Tạo cấu hình theo nguồn quản lý Agent thực tế, với nội dung như:

```yaml
init_config: {}

instances:
  - url: http://127.0.0.1:9106/status
    queue: payment
    timeout: 2
    min_collection_interval: 15
    tags:
      - env:lab
      - service:learning-checkout-api
      - team:learning
```

Ý nghĩa:

| Khóa | Vai trò |
| --- | --- |
| `url` | Endpoint nguồn mà custom code đọc |
| `queue` | Tên queue ổn định được thêm làm tag |
| `timeout` | Giá trị thời gian chờ cho lời gọi HTTP trong check |
| `min_collection_interval` | Thiết lập nhịp tối thiểu theo cơ chế check được hỗ trợ |
| `tags` | Ngữ cảnh phát kèm metric và service check |

`url`, `queue` và `timeout` được mã ví dụ đọc. Các thiết lập lịch chạy thuộc khả năng chung của Agent cần được xác nhận trên bản triển khai. Không thêm khóa tùy ý vào YAML rồi kỳ vọng code tự sử dụng.

### 6.1. Mỗi instance là một mục tiêu có ý nghĩa

Có thể thêm instance cho queue khác nếu nguồn và logic phù hợp. Mỗi instance cần target, tag và chủ sở hữu rõ ràng.

Không triển khai cùng một check ở mọi node để cùng đọc một giá trị của queue chung nếu chưa thiết kế việc chống đếm lặp hoặc cách tổng hợp. Hai Agent gửi cùng gauge có thể tạo hai chuỗi nguồn; cộng chúng có thể tăng gấp đôi giá trị quan sát.

### 6.2. Giữ tag ở tập giá trị ổn định

`queue:payment`, `env:lab` và tên service giúp lọc. Request ID hoặc một ID mới mỗi lần chạy không phù hợp cho metric này.

Tên queue được lấy từ cấu hình instance có chủ đích, không từ một giá trị bất kỳ trong response để tự mở rộng tag không giới hạn. Khi cần phát nhiều queue, phải quản lý tập mục tiêu và cardinality.

## 7. Nạp và chạy check qua Agent

Sau khi đưa code cùng cấu hình vào đúng nơi, áp dụng theo phương thức cài đặt Agent. Với Linux thông dụng, các lệnh chẩn đoán có dạng:

```bash
sudo datadog-agent configcheck
sudo datadog-agent check learning_queue
sudo datadog-agent status
```

Cách gọi khác nhau theo Windows, container hoặc công cụ quản lý. Lệnh chạy check thực sự truy cập các endpoint cấu hình, nên dùng trong phạm vi được phép.

### 7.1. Kiểm tra module được tìm thấy

Nếu Agent không nạp được check, xem:

- File `learning_queue.py` ở đúng thư mục check đang được dùng.
- Tên cấu hình khớp module.
- Cú pháp Python phù hợp môi trường Agent.
- File có quyền đọc cho tài khoản chạy Agent.
- Các import có sẵn theo bản cài.
- Tên file không vô tình che khuất một module khác như `json.py`, `http.py` hoặc `requests.py`.

Không cần biến file thành một chương trình shell riêng chỉ để Agent import. Quyền và đường dẫn phải theo cách đóng gói thực tế.

### 7.2. Kiểm tra instance được nạp

Cấu hình có thể hợp lệ YAML nhưng thiếu trường code yêu cầu. Trong ví dụ, thiếu URL hoặc queue tạo lỗi cấu hình của lần chạy thay vì phát một giá trị giả.

Xem cấu hình Agent đã nhận diện, không chỉ bản trong repository. Với container hoặc quản lý cấu hình tập trung, file nguồn có thể chưa được triển khai tới tiến trình.

### 7.3. Kiểm tra đầu ra

Với nguồn mẫu đang chạy, kỳ vọng có:

```text
Metric: learning.queue.depth
Value: 7
Tags: env:lab, service:learning-checkout-api, team:learning, queue:payment

Service check: learning.queue.source.can_collect
Status: OK
```

Agent có thể bổ sung ngữ cảnh nguồn theo cấu hình. Kết quả cụ thể cần được xem trong lần chạy check và sau đó ở Datadog.

Một lần chạy thủ công thành công chưa chứng minh lịch thu thập tự động và đường gửi đều khỏe. Xem trạng thái sau khi check chạy theo lịch, rồi tìm dữ liệu mới ở nơi nhận.

## 8. Tìm dữ liệu trong Datadog

Chọn đúng organization/site và khoảng thời gian sau khi check hoạt động. Tìm metric:

```text
learning.queue.depth
```

Truy vấn minh họa:

```text
avg:learning.queue.depth{env:lab,service:learning-checkout-api} by {queue}
```

Với một nguồn tổng hợp duy nhất, kỳ vọng queue `payment` có giá trị gần 7 theo mức tổng hợp đang xem.

Kiểm tra tag, đơn vị và nguồn. Nếu có nhiều Agent đo cùng queue, cần hiểu số chuỗi và phép tổng hợp trước khi kết luận giá trị toàn hệ thống.

Service check là một dạng tín hiệu trạng thái riêng; không mặc định nó xuất hiện như một metric gauge cùng tên. Dùng khả năng xem hoặc tạo monitor service check được hỗ trợ để kiểm tra trạng thái tương ứng.

### Thử lỗi nguồn

Trong lab, dừng nguồn JSON rồi chờ check có lần chạy mới. Kỳ vọng không có phép đo gauge hợp lệ mới và service check cho biết không thu thập được.

Dữ liệu gauge trước đó vẫn có thể còn trên biểu đồ hoặc được hiển thị theo cách nội suy của truy vấn. Không diễn giải một đường cũ còn nhìn thấy là check vẫn đang đọc được nguồn.

Khởi động lại nguồn và xác nhận cả phép đo mới lẫn trạng thái OK. Đây là kiểm tra phục hồi của đường thu thập, không chỉ kiểm tra khởi động lần đầu.

## 9. Thiết kế timeout, retry và giới hạn công việc

Một check chạy trong Agent nên hoàn thành công việc hữu hạn. Cần xem tổng thời gian của toàn lần chạy, không chỉ một giá trị timeout trong mã.

Tùy thư viện, timeout HTTP có thể áp dụng cho các giai đoạn như kết nối hoặc đọc, không phải một deadline tuyệt đối cho mọi hoạt động cùng retry. Nếu thêm nhiều lời gọi, phân trang hoặc backoff, tổng thời gian có thể dài hơn dự kiến.

Khi mở rộng check, xác định:

- Số mục tiêu tối đa và số request trong một lần chạy.
- Cách xử lý phân trang.
- Kích thước phản hồi theo hợp đồng và cách tránh đọc dữ liệu không giới hạn.
- Hành vi khi một mục tiêu lỗi còn mục tiêu khác khỏe.
- Lịch chạy có phù hợp độ trễ nguồn không.
- Mức CPU, bộ nhớ và mạng khi fleet cùng chạy check.

Không retry vô hạn trong vòng check. Nếu nguồn lỗi kéo dài, cần phát tín hiệu về lỗi thu thập và để quy trình vận hành xử lý thay vì giữ Agent bận vô hạn.

## 10. Kiểm thử logic có ý nghĩa

Trước khi dùng ngoài lab, kiểm tra các tình huống theo hợp đồng. Có thể viết kiểm thử với phản hồi HTTP giả hoặc fixture phù hợp môi trường phát triển check.

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| `{"depth": 7}` | Có gauge 7 và trạng thái thu thập OK |
| `{"depth": 0}` | Có gauge 0; đây là giá trị đo hợp lệ |
| `{"depth": -1}` | Không gửi gauge, báo lỗi thu thập |
| `{"depth": true}` | Không chấp nhận boolean như số lượng |
| Thiếu `depth` | Không tạo giá trị thay thế tùy ý |
| JSON là array hoặc chuỗi | Không chấp nhận sai schema |
| HTTP 503 hoặc timeout | Báo không thu thập được, không gửi 0 |
| URL hoặc queue thiếu | Lỗi cấu hình được nhìn thấy |
| Tags sai kiểu | Lỗi cấu hình, không phát ngữ cảnh khó dự đoán |
| Nguồn hồi phục | Gauge và trạng thái OK trở lại khi có dữ liệu hợp lệ |

Kiểm thử logic cần tập trung vào hành vi phát dữ liệu, loại lỗi và ngữ cảnh. Kiểm thử chạy Agent cùng nguồn lab bổ sung bằng chứng về import, cấu hình, quyền và mạng.

Sau cùng vẫn cần một phép thử đầu cuối để chứng minh dữ liệu đến Datadog đúng tên, tag và thời gian.

## 11. Bảo vệ dữ liệu và thông tin xác thực

Nguồn thật có thể yêu cầu xác thực hoặc HTTPS. Tích hợp những yêu cầu đó bằng cơ chế được hỗ trợ của môi trường và thư viện check, giữ bí mật ngoài code cùng lịch sử mã nguồn.

Không đưa token vào tên metric hoặc tag. Tránh log toàn bộ URL nếu nó có query chứa bí mật, và không in nguyên cấu hình instance khi chẩn đoán.

TLS cần được xác thực đúng theo hostname và chuỗi tin cậy. Một lỗi chứng thư cần được xử lý tại nguyên nhân thay vì bỏ kiểm tra mặc định.

Quyền nguồn nên đủ cho việc đọc trạng thái. Custom check quan sát queue không cần quyền tạo, xóa hoặc xử lý công việc nếu hợp đồng chỉ yêu cầu đọc.

## 12. Đóng gói và vận hành custom check

### 12.1. Quản lý code cùng cấu hình

Lưu code, schema, mô tả metric và kiểm thử trong nguồn quản lý có chủ sở hữu. Triển khai qua quy trình có thể tái tạo, thay vì sửa thủ công trên nhiều máy mà không biết phiên bản nào đang chạy.

Code check và phiên bản Agent có quan hệ tương thích. Khi nâng Agent, đưa custom check vào danh sách kiểm tra sau thay đổi.

### 12.2. Triển khai ở phạm vi nhỏ trước

Chọn một instance hoặc một nhóm Agent thử, xác nhận nguồn, metric, service check và tài nguyên sử dụng. Sau khi có bằng chứng, mới mở rộng.

Nếu có nhiều Agent có thể đọc một nguồn dùng chung, xác định trách nhiệm thu thập và cơ chế dự phòng rõ ràng. Không tạo vô tình nhiều bản đo trùng chỉ vì cùng file cấu hình được phát cho cả fleet.

### 12.3. Theo dõi chính check

Theo dõi lỗi lặp, thời gian chạy nếu có thông tin, khối lượng metric và tác động tài nguyên. Một custom check có thể trở thành nguồn nhiễu nếu endpoint bị bỏ nhưng cấu hình vẫn tiếp tục tồn tại.

Ghi lại người xử lý khi schema nguồn đổi hoặc thư viện không tương thích. Khi workload ngừng, loại bỏ check, monitor và tài liệu liên quan theo kế hoạch.

### 12.4. Cân nhắc chuyển thành tích hợp được đóng gói

Nếu check được dùng rộng, có nhiều phụ thuộc hoặc cần phát hành theo phiên bản riêng, một file đơn lẻ có thể không còn đủ cho quản lý lâu dài. Có thể xem xét cách đóng gói và kiểm thử integration theo hệ sinh thái được hỗ trợ.

Quyết định nên dựa trên phạm vi sử dụng và nhu cầu bảo trì, không cần tăng độ phức tạp ngay từ bài thực hành đầu tiên.

## 13. Những lỗi thường gặp

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Agent báo không có check | Tên module, thư mục, quyền đọc hoặc nguồn triển khai |
| Import lỗi | Phụ thuộc/môi trường Agent, cú pháp hoặc file che module |
| Chạy trong terminal được nhưng Agent lỗi | Khác tài khoản, môi trường, mạng hoặc kho CA |
| Check chạy nhưng metric luôn 0 | Có thể đang dùng giá trị mặc định sai khi nguồn thiếu |
| Check OK nhưng ứng dụng vẫn có vấn đề | OK chỉ đo khả năng thu thập, không phải mọi điều kiện nghiệp vụ |
| Gauge xuất hiện nhiều nguồn | Nhiều Agent/instance cùng đọc một mục tiêu |
| Dữ liệu không có tag mong đợi | Code chưa truyền tag, cấu hình sai hoặc ngữ cảnh mâu thuẫn |
| Agent CPU/bộ nhớ tăng | Công việc quá lớn, phản hồi lớn, vòng lặp hoặc retry không giới hạn |
| Có metric nhưng không tìm được service check như gauge | Hai loại tín hiệu khác nhau cần cách xem phù hợp |
| Nâng Agent xong custom check lỗi | Tương thích code, API hoặc phụ thuộc cần được kiểm tra |

## 14. Bài thực hành hoàn chỉnh

Trong môi trường được phép:

1. Viết hợp đồng JSON cho một nguồn không nhạy cảm.
2. Chạy nguồn tổng hợp và kiểm tra từ vị trí có ý nghĩa với Agent.
3. Đưa file check cùng cấu hình instance vào nguồn quản lý đúng.
4. Chạy qua Agent, xác nhận import, cấu hình và kết quả.
5. Tìm gauge cùng tag trong Datadog.
6. Kiểm tra trạng thái service check theo cách được hỗ trợ.
7. Tạo ít nhất một lỗi schema và một lỗi kết nối trong lab.
8. Xác nhận lỗi không bị biến thành gauge 0.
9. Khôi phục nguồn, kiểm tra dữ liệu mới và trạng thái trở lại OK.
10. Ghi chủ sở hữu, cách triển khai, kiểm thử và giới hạn của check.

Bài học hoàn tất khi người học giải thích được nguồn nào được đọc, giá trị nào đủ hợp lệ để phát metric và tín hiệu nào cho biết việc thu thập thất bại. Một custom Agent check có phạm vi rõ, dữ liệu có hợp đồng và cách vận hành có kiểm chứng giúp lấp khoảng trống quan sát mà vẫn giữ Agent dễ quản lý.