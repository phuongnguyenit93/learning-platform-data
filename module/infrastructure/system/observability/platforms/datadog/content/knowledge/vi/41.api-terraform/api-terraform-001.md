# Chọn Datadog API v1/v2 và endpoint đúng site

Một lời gọi API có thể dùng đúng JSON nhưng vẫn thất bại vì gửi tới nhầm site, nhầm host hoặc nhầm thao tác. Ngược lại, nhận được HTTP 200 chưa đủ chứng minh đang làm việc với đúng organization và đúng tập dữ liệu.

Trong Datadog, cần quyết định riêng hai việc:

- Chọn **operation và phiên bản API** theo công việc cần thực hiện.
- Chọn **endpoint của site đích** theo organization và sản phẩm liên quan.

Bài này hướng dẫn cách đọc tài liệu, ghép một request đúng và xác minh kết quả trước khi đưa vào script, SDK hoặc Terraform. Các tên service, organization và số liệu trong ví dụ là dữ liệu học tập; các đoạn mã chỉ minh họa lời gọi đọc hoặc kiểm tra khi người dùng đã có quyền phù hợp.

## 1. Phiên bản API và site trả lời hai câu hỏi khác nhau

| Thành phần | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| API operation | Muốn làm gì? | Kiểm tra key, tìm logs, liệt kê monitors |
| API version | Hợp đồng nào cho thao tác đó? | `/api/v1/...` hoặc `/api/v2/...` |
| Datadog site | Organization và dữ liệu ở đâu? | EU1, US3, AP1 |
| Host | Loại dịch vụ HTTP nào nhận request? | API host hoặc logs intake |
| Credentials | Danh tính và quyền nào được dùng? | Phương thức được endpoint hỗ trợ |
| Request schema | Tham số có cấu trúc gì? | Query string, JSON body, thời gian |

Không dùng số phiên bản để suy ra site. `v2` không có nghĩa là một vùng mới; EU1 cũng không phải một phiên bản API.

Một tích hợp có thể gọi operation v1 và v2 trên cùng site. Một operation v2 cũng có thể có endpoint ở nhiều site. Từng lựa chọn phải dựa trên tài liệu operation và môi trường đích.

Ví dụ:

```text
Mục đích: Kiểm tra API key
Site: EU1
Method: GET
Host: api.datadoghq.eu
Path: /api/v1/validate
```

Thay `v1` thành `v2` không phải cách chuyển tích hợp từ US1 sang EU1. Đổi site là thay đúng endpoint và dùng đúng ngữ cảnh organization, trong khi hợp đồng operation vẫn phải giữ đúng.

## 2. Đọc một URL theo từng thành phần

Xét URL minh họa:

```text
https://api.datadoghq.eu/api/v2/logs/events/search
└─ TLS ─┘└── API host ──┘└──── operation path ────┘
```

Một request còn có method, headers và body:

```text
POST /api/v2/logs/events/search
Host: api.datadoghq.eu
Accept: application/json
Content-Type: application/json
<authentication headers according to the selected method>

<request body according to this operation>
```

Datadog API sử dụng HTTP, các resource URLs, JSON và status codes. API Reference mô tả phương thức xác thực bằng `DD-API-KEY` và, đối với những endpoint yêu cầu, `DD-APPLICATION-KEY`. [Datadog API Reference](https://docs.datadoghq.com/api/latest/).

Bốn lỗi cấu trúc thường gặp:

| Sai sót | Ví dụ không nên tự suy ra |
| --- | --- |
| Dùng host giao diện | Gửi API tới `app.datadoghq.eu` chỉ vì đó là nơi đăng nhập |
| Lặp đường dẫn | Base URL đã có `/api` rồi lại nối thêm `/api/v1/...` |
| Đổi version đơn thuần | Sửa `/api/v1/query` thành `/api/v2/query` |
| Dùng sai dịch vụ | Gửi logs vào API search host/path |

Đừng xử lý một URL như chuỗi có thể thay từng từ để đoán endpoint. Method và path là một phần của hợp đồng đã được công bố.

## 3. Nhận diện site trước khi cấu hình công cụ

Datadog có các site độc lập. Không xem việc đổi host là cách truy cập cùng dữ liệu ở một site khác. Với custom domain, có thể xác định site tại My Preferences; tài liệu cũng có site selector để xem thông tin phù hợp. [Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Bảng đối chiếu dưới đây dùng các site và API base được tài liệu hiện hành liệt kê:

| Site | URL giao diện | Site parameter | API base cho các operation API thông thường |
| --- | --- | --- | --- |
| US1 | `https://app.datadoghq.com` | `datadoghq.com` | `https://api.datadoghq.com` |
| US3 | `https://us3.datadoghq.com` | `us3.datadoghq.com` | `https://api.us3.datadoghq.com` |
| US5 | `https://us5.datadoghq.com` | `us5.datadoghq.com` | `https://api.us5.datadoghq.com` |
| EU1 | `https://app.datadoghq.eu` | `datadoghq.eu` | `https://api.datadoghq.eu` |
| AP1 | `https://ap1.datadoghq.com` | `ap1.datadoghq.com` | `https://api.ap1.datadoghq.com` |
| AP2 | `https://ap2.datadoghq.com` | `ap2.datadoghq.com` | `https://api.ap2.datadoghq.com` |
| UK1 | `https://uk1.datadoghq.com` | `uk1.datadoghq.com` | `https://api.uk1.datadoghq.com` |
| US1-FED | `https://app.ddog-gov.com` | `ddog-gov.com` | `https://api.ddog-gov.com` |
| US2-FED | `https://us2.ddog-gov.com` | `us2.ddog-gov.com` | `https://api.us2.ddog-gov.com` |

Site parameter lấy từ [Datadog Sites](https://docs.datadoghq.com/getting_started/site/#access-the-datadog-site); API base được đối chiếu với bảng endpoint của [Authentication API](https://docs.datadoghq.com/api/latest/authentication/).

Bảng này giúp định hướng; khi triển khai, kiểm tra endpoint của chính operation. Intake endpoints hoặc API chuyên biệt có thể dùng host khác.

Không chọn site theo nơi laptop đang đặt, múi giờ cá nhân hoặc cloud region của runner. Câu hỏi cần trả lời là organization đích đang sử dụng Datadog site nào.

## 4. Organization đúng vẫn cần được xác minh

Site là một phần của ngữ cảnh, không phải toàn bộ danh tính đích.

Ví dụ giả định một công ty có:

```text
Organization A:
EU1, phục vụ hệ thống thanh toán.

Organization B:
EU1, phục vụ môi trường học tập.

Organization C:
US3, phục vụ một đơn vị khác.
```

Cả A và B có thể dùng cùng API base EU1. Một response hợp lệ ở EU1 không tự chứng minh đang truy vấn A.

Trước khi gắn credentials vào một công việc, ghi rõ:

```text
Tên/định danh organization đích:
Datadog site:
Mục đích automation:
Danh tính thực thi:
Nguồn credentials đã được cấu hình:
Phạm vi tài nguyên mong đợi:
```

Không ghi giá trị secret vào phiếu này.

Khi có nhiều organization, giữ cấu hình đích và credentials thành một bộ rõ ràng. Tránh chọn site ở một biến còn chọn credentials từ một nguồn không có quan hệ với đích.

Đối với thao tác đọc, có thể đối chiếu một tài nguyên hoặc dữ liệu học tập đã biết thuộc organization đích. Không dùng việc “API có trả một danh sách” làm kiểm chứng duy nhất.

## 5. Chọn v1/v2 theo operation, không theo cảm giác mới hơn

API Reference được tổ chức theo nhóm tài nguyên và từng thao tác. Một số operation hiện vẫn được tài liệu đánh dấu v1 latest; một số khác là v2 latest.

Ví dụ tại thời điểm tra cứu:

| Nhu cầu | Method và path được tài liệu liệt kê |
| --- | --- |
| Kiểm tra API key | `GET /api/v1/validate` |
| Liệt kê monitors | `GET /api/v1/monitor` |
| Tìm logs bằng POST v2 | `POST /api/v2/logs/events/search` |
| Truy vấn timeseries v2 | `POST /api/v2/query/timeseries` |

Nguồn operation: [Validate API Key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/), [Get All Monitors](https://docs.datadoghq.com/api/latest/monitors/get-all-monitors/), [Search Logs](https://docs.datadoghq.com/api/latest/logs/search-logs-post/) và [Timeseries Query](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

Từ bảng này không thể kết luận:

- Mọi API v1 đã bị ngừng.
- Mọi resource đều có một API v2 tương đương.
- Cùng tên resource thì request/response giống nhau.
- Chỉ thay số version là migration hoàn tất.
- Một endpoint có trên một site thì chắc chắn khả dụng giống hệt ở mọi site.

Chọn operation giải quyết đúng công việc và đọc trạng thái, yêu cầu cùng khuyến nghị hiện hành của operation đó.

Nếu tài liệu khuyến nghị endpoint mới cho một nhu cầu cụ thể, xem đó là tín hiệu để đánh giá migration. Không mở rộng thành quy tắc thay toàn bộ URL trong repository.

## 6. Quy trình chọn endpoint có thể lặp lại

Một quy trình ngắn:

```text
Mô tả công việc
→ tìm nhóm API
→ chọn đúng operation
→ chọn site đích trong tài liệu
→ đọc method, URL và schema
→ đọc yêu cầu quyền/xác thực
→ gửi request nhỏ phù hợp
→ xác minh nội dung và ngữ cảnh
```

Ví dụ công việc:

> Lấy một trang logs của service mẫu checkout trong 15 phút gần đây để kiểm tra việc thu thập.

Không bắt đầu bằng câu “dùng API v2”. Bắt đầu bằng thao tác tìm logs, rồi tìm operation tương ứng.

Phiếu operation:

| Trường | Giá trị ví dụ |
| --- | --- |
| Nhu cầu | Tìm logs |
| Tài liệu | Search logs (POST) |
| Version | v2 |
| Method | POST |
| Site | EU1 |
| Host | `api.datadoghq.eu` |
| Path | `/api/v2/logs/events/search` |
| Request | JSON body của operation |
| Quyền | Đối chiếu yêu cầu đọc logs |
| Đầu ra | Một trang kết quả và thông tin liên quan |

Phiếu giúp người review thấy cùng lúc cả site và hợp đồng request. Một ảnh chụp màn hình chỉ có path thường chưa đủ để phát hiện sai đích.

## 7. API host và intake host không thay thế cho nhau

Với logs, tài liệu phân biệt:

| Công việc ở EU1 | Endpoint |
| --- | --- |
| Gửi logs | `POST https://http-intake.logs.datadoghq.eu/api/v2/logs` |
| Tìm logs | `POST https://api.datadoghq.eu/api/v2/logs/events/search` |

Đó là hai operation khác nhau dù đều có `v2` và từ `logs`. [Logs API](https://docs.datadoghq.com/api/latest/logs/).

Gửi telemetry, tìm telemetry và quản lý cấu hình là ba loại nhu cầu cần nhận diện:

```text
Ingest:
Đưa dữ liệu mới vào hệ thống.

Query:
Đọc hoặc tổng hợp dữ liệu đã có.

Manage:
Tạo/sửa/xóa cấu hình hoặc tài nguyên.
```

Cùng HTTP POST không có nghĩa cùng loại tác động. POST có thể là thao tác tìm kiếm vì query phức tạp nằm trong body; một POST intake lại đưa dữ liệu mới vào hệ thống.

Khi copy một ví dụ, đọc cả tên operation. Một URL hợp lệ về hình thức nhưng thuộc công việc khác vẫn là lựa chọn sai.

Tương tự, không lấy địa chỉ Agent nhận traces trên máy nội bộ để thay cho API host của Datadog. Cần theo đúng đường dữ liệu hoặc API đang được thiết lập.

## 8. Đọc trang tài liệu theo một danh sách cố định

Trước khi viết mã, lấy các thông tin sau từ trang operation:

| Mục cần đọc | Tác dụng |
| --- | --- |
| Tên và mô tả | Phân biệt các thao tác gần giống nhau |
| Version/trạng thái | Chọn hợp đồng được hỗ trợ cho nhu cầu |
| Endpoint theo site | Chọn đúng host và path |
| Method | Tránh suy ra từ tên resource |
| Permissions/scopes | Chuẩn bị đúng danh tính và quyền |
| Request fields | Biết bắt buộc/tùy chọn và vị trí tham số |
| Response | Viết parser và kiểm chứng kết quả |
| Pagination | Biết một response có phải toàn bộ kết quả không |
| Error responses | Lập hướng chẩn đoán |
| Notes/deprecation | Không giữ một giả định đã lỗi thời |

Đường dẫn tài liệu `/api/latest/...` là nơi tra cứu tài liệu hiện hành. Nó không có nghĩa HTTP request phải gọi `/api/latest/...`.

Ví dụ, trang tài liệu có `latest` vẫn có thể mô tả operation `/api/v1/validate`.

Cũng không dùng một đoạn mã cũ trong ticket làm nguồn duy nhất. Nó có thể được viết cho site khác, dùng schema cũ hoặc chỉ phù hợp với quyền của người tạo.

Khi chuẩn bị một tích hợp duy trì lâu dài, ghi nguồn operation và ngày đối chiếu trong tài liệu vận hành hoặc mô tả thay đổi. Không cần chép toàn bộ API Reference vào mã nguồn.

## 9. Credentials phải khớp đích và phương thức

API key và application key gắn với organization; application key còn gắn với người tạo và có thể được giới hạn scopes. Một người thuộc nhiều organization cần credentials tương ứng theo cơ chế này. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Vì vậy, có ba câu hỏi riêng:

```text
Authentication:
Credentials có hợp lệ cho đích không?

Authorization:
Danh tính có quyền thực hiện operation không?

Data scope:
Kết quả được phép đọc gồm những dữ liệu nào?
```

Không sửa lỗi quyền bằng cách thử ngẫu nhiên mọi key hoặc mọi site. Xác định đúng organization, site và yêu cầu endpoint trước.

Tài liệu Datadog hiện khuyến nghị Personal Access Token hoặc Service Access Token cho tích hợp mới thay cho application key; các token này dùng scopes và không cần API key đi kèm. Việc chọn phải phù hợp endpoint và công cụ đang dùng. [Hướng dẫn về credentials](https://docs.datadoghq.com/account_management/api-app-keys/#application-keys).

Các ví dụ key-based dưới đây giúp nhận diện request và phân biệt loại kiểm tra; chúng không có nghĩa mọi tích hợp mới bắt buộc dùng cặp key.

Một số nguyên tắc thực dụng:

- Nhận credentials từ cơ chế secret đã được cấp cho công việc.
- Không đưa giá trị thật vào URL, mã ví dụ, commit hoặc ảnh chụp.
- Không in toàn bộ request headers để debug.
- Giữ đích site rõ ràng trước khi gắn secret.
- Đọc yêu cầu quyền của operation thay vì suy ra từ việc dùng GET hay POST.

Một API key dùng được cho gửi telemetry không tự chứng minh một thao tác đọc logs hoặc sửa monitor đã được cấp quyền.

## 10. Lời gọi nhỏ đầu tiên: kiểm tra API key đúng site

Endpoint `GET /api/v1/validate` kiểm tra **API key**, không kiểm tra application key. Kết quả thành công có trường `valid`; key không hợp lệ có thể nhận 403 theo hợp đồng operation. [Validate API Key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Ví dụ Bash/cURL, giả định `DD_API_KEY` đã có trong môi trường của phiên làm việc được phép:

```bash
# Chọn theo organization đích; EU1 chỉ là ví dụ.
DD_API_BASE="https://api.datadoghq.eu"

if [ -z "${DD_API_KEY:-}" ]; then
  printf '%s\n' 'Missing DD_API_KEY' >&2
  exit 1
fi

curl --silent --show-error \
  --request GET \
  --url "${DD_API_BASE}/api/v1/validate" \
  --header "Accept: application/json" \
  --header "DD-API-KEY: ${DD_API_KEY}" \
  --write-out '\nHTTP_STATUS=%{http_code}\n'
```

Trong ví dụ này, HTTP status được hiển thị riêng để không chỉ nhìn body. Script sản xuất cần kiểm tra status và xử lý lỗi theo công cụ sử dụng; đoạn minh họa chưa triển khai retry hoặc parser.

Không thêm `-v` vào một log CI có thể làm lộ headers. Khi cần chẩn đoán, ghi metadata đã loại secret như host, method, path, status và thời gian gọi.

Một response như:

```json
{
  "valid": true
}
```

chỉ xác nhận API key trong phép kiểm tra đó. Nó chưa xác nhận:

| Chưa được xác nhận | Vì sao |
| --- | --- |
| Application key/token cho thao tác khác | Chưa được operation này kiểm tra |
| Quyền đọc logs | Là yêu cầu authorization riêng |
| Đúng organization nghiệp vụ | Cần đối chiếu ngữ cảnh credentials |
| Query có dữ liệu | Chưa thực hiện query |
| SDK/Terraform cùng cấu hình host | Mỗi công cụ có cấu hình riêng |

Nếu dùng phương thức xác thực khác, chọn phép kiểm tra được tài liệu của phương thức/công cụ hỗ trợ. Không gửi access token vào header API key để ép dùng ví dụ này.

## 11. Ví dụ tìm logs bằng v2 mà không in raw logs

Operation Search logs (POST) dùng JSON body, yêu cầu quyền `logs_read_data` và có phân trang. Các trường như `filter`, `sort` và `page` phải theo schema của operation. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

Ví dụ PowerShell cho phương thức cặp key. Giả định `DD_API_KEY` và `DD_APP_KEY` đã được cung cấp qua cơ chế secret của môi trường:

```powershell
$ddApiBase = 'https://api.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY) -or
    [string]::IsNullOrWhiteSpace($env:DD_APP_KEY)) {
    throw 'Missing credentials for this key-based example'
}

$ddHeaders = @{
    Accept = 'application/json'
    'DD-API-KEY' = $env:DD_API_KEY
    'DD-APPLICATION-KEY' = $env:DD_APP_KEY
}

$ddRequest = @{
    filter = @{
        query = 'service:checkout env:learning'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddInvoke = @{
    Method = 'Post'
    Uri = "$ddApiBase/api/v2/logs/events/search"
    Headers = $ddHeaders
    ContentType = 'application/json'
    Body = ($ddRequest | ConvertTo-Json -Depth 6)
}

$ddResult = Invoke-RestMethod @ddInvoke

[pscustomobject]@{
    ApiBase = $ddApiBase
    Operation = 'POST /api/v2/logs/events/search'
    ReturnedInThisPage = @($ddResult.data).Count
}
```

Kết quả ví dụ chỉ in metadata và số phần tử trang hiện tại. Không tự động in toàn bộ log message vào console CI.

Nếu không có service hoặc environment mẫu này, response rỗng có thể hoàn toàn hợp lệ. Chọn phạm vi học tập đã biết có dữ liệu để kiểm chứng, thay vì mở query thành `*` chỉ để làm số đếm tăng.

POST ở đây thực hiện tìm kiếm. Nó không có cùng ý nghĩa với POST gửi logs vào intake.


## 12. Request và response phải theo đúng schema

Hai operation đều trả JSON không có nghĩa JSON có cùng hình dạng.

Parser cần biết:

```text
Kết quả nằm ở field nào?
Là object, array hay cấu trúc có data/attributes?
Thông tin phân trang nằm ở đâu?
Có giá trị null hoặc dữ liệu thiếu không?
Thời gian được biểu diễn thế nào?
Lỗi được báo bằng HTTP status và body nào?
```

Đừng dùng một parser chung với giả định mọi endpoint v2 đều có cùng dữ liệu con, hoặc mọi response v1 đều là array.

Đối với logs search trong ví dụ, số phần tử của một trang không phải tổng số logs phù hợp trong cửa sổ. Tài liệu operation mô tả kết quả có phân trang; muốn tiếp tục cần dùng thông tin phân trang mà endpoint trả về. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

Phân biệt:

| Giá trị | Ý nghĩa |
| --- | --- |
| Số phần tử trang hiện tại | Lượng dữ liệu request vừa nhận |
| Tổng số khớp | Chỉ có nếu operation cung cấp theo hợp đồng |
| Số trang đã đọc | Trạng thái của vòng lặp client |
| Điều kiện dừng | Theo cơ chế phân trang và giới hạn công việc |

Không mặc định “nhận ít hơn limit” hoặc “không có field total” là bằng chứng đủ cho mọi API. Dùng cơ chế được operation mô tả.

Một công việc chỉ cần kiểm tra kết nối có thể cố ý đọc một trang nhỏ. Một công việc xuất toàn bộ dữ liệu cần thiết kế phân trang, phạm vi, giới hạn tài nguyên và nơi lưu riêng.

## 13. Thời gian là một phần của hợp đồng API

Tên field `from` hoặc `to` xuất hiện ở nhiều API, nhưng không bảo đảm cùng kiểu hoặc đơn vị.

Ví dụ metrics timeseries:

| Operation | Vị trí và đơn vị đầu vào được tài liệu mô tả |
| --- | --- |
| `GET /api/v1/query` | Query parameters `from`, `to`: Unix epoch seconds |
| `POST /api/v2/query/timeseries` | Body attributes `from`, `to`: Unix epoch milliseconds |

Datadog khuyến nghị endpoint timeseries v2 cho nhu cầu truy vấn timeseries thay cho endpoint v1 tương ứng. Đây là khuyến nghị cụ thể của nhóm operation đó. [Query Timeseries Points v1](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-points/), [Query Timeseries v2](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

Đừng biến bảng thành quy tắc “mọi v1 dùng seconds, mọi v2 dùng milliseconds”. Đọc field của từng operation.

Một cách đặt tên trong mã giúp giảm nhầm:

```text
from_epoch_seconds
to_epoch_seconds

from_epoch_milliseconds
to_epoch_milliseconds

from_iso8601
to_iso8601
```

Khi chuyển operation, kiểm tra cả input và output. Một endpoint có thể nhận đơn vị này nhưng trả timestamps ở đơn vị khác theo response schema.

Nếu query rỗng, đối chiếu:

1. Khoảng bắt đầu/kết thúc có đúng không?
2. Múi giờ được thể hiện rõ chưa?
3. Có truyền nhầm milliseconds vào field seconds không?
4. Cửa sổ có nằm trong dữ liệu khả dụng không?
5. Filter và scope của danh tính có phù hợp không?

Một lỗi đơn vị thời gian không được giải quyết bằng đổi site hoặc tăng quyền.

Đối với điều tra cần tái hiện, ghi lại cửa sổ cố định đã dùng. `now-15m` thuận tiện để kiểm tra gần hiện tại nhưng mỗi lần gọi có thể nhìn một khoảng khác.

## 14. Phân biệt phiên bản HTTP API, SDK và provider

Có ít nhất ba lớp version:

| Lớp | Ví dụ khái niệm | Điều nó không tự quyết định |
| --- | --- | --- |
| HTTP API | `/api/v1/...`, `/api/v2/...` | Phiên bản package được cài |
| SDK | Phiên bản phát hành của API client | Mọi operation đều cùng HTTP version |
| Terraform provider | Phiên bản provider Datadog | Đường dẫn API do người dùng tự thay số |

API Reference có các ví dụ client chọn namespace v1 hoặc v2 theo endpoint. Chẳng hạn thư viện Go có module path chứa `datadog-api-client-go/v2` nhưng ví dụ Validate API key vẫn sử dụng package `datadogV1`. [Client Libraries](https://docs.datadoghq.com/api/latest/), [Validate API Key — Go](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Vì vậy, ký tự `/v2` trong tên module Go không đủ để kết luận request sẽ đi tới `/api/v2/...`.

Khi dùng SDK, kiểm tra:

```text
Package và phiên bản đang dùng:
API class/method:
Model request:
Model response:
Cấu hình server/site:
Phương thức xác thực:
Operation HTTP tương ứng:
```

Nếu SDK chưa cung cấp operation cần dùng, tìm hiểu hỗ trợ của phiên bản SDK hoặc khả năng gọi HTTP có kiểm soát. Không đổi tên class/model bằng cách suy đoán.

Nâng SDK có thể thay đổi model hoặc hành vi cấu hình. Chọn phiên bản theo dự án và xem tài liệu/changelog liên quan; không dùng một con số “latest” cố định trong bài học làm cam kết cho mọi lần triển khai sau.

## 15. Mỗi công cụ có cách cấu hình site riêng

Một biến tên `DD_SITE` trong shell không bảo đảm mọi công cụ trên máy đều dùng nó.

| Công cụ/lớp | Cần xác định |
| --- | --- |
| cURL trực tiếp | URL thực tế được truyền cho lệnh |
| HTTP client tự viết | Base URL và cách nối path |
| SDK Datadog | Cấu hình site/server của đúng thư viện và phiên bản |
| Terraform provider | `api_url` và cấu hình tương ứng |
| Agent hoặc collector | Intake/site theo cơ chế thu thập, khác công việc API quản lý |

Đừng sao chép tên biến giữa các lớp chỉ vì cùng mang thương hiệu Datadog.

Ví dụ đối với Terraform, provider có thuộc tính `api_url`; tài liệu provider mô tả base API URL và không đưa `/api/` vào cuối giá trị này. Mặc định được tài liệu nêu là US1. [Datadog Terraform Provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs).

Đoạn cấu hình chỉ minh họa lựa chọn host EU1:

```hcl
provider "datadog" {
  api_url = "https://api.datadoghq.eu/"
}
```

Đây là phần cấu hình site; phương thức xác thực và các phần Terraform khác phải được thiết lập theo dự án cùng phiên bản provider.

Không viết:

```text
api_url = https://api.datadoghq.eu/api/v2
```

để cố buộc mọi resource Terraform dùng API v2. Provider tự sử dụng các operation mà nó hỗ trợ; `api_url` phục vụ lựa chọn base endpoint.

Khi một SDK hoặc provider có nhiều nguồn cấu hình, đọc quy tắc của chính công cụ đó. Một giá trị ghi trực tiếp có thể làm bạn tưởng biến môi trường không có tác dụng; một biến CI khác cũng có thể khiến runtime khác máy cá nhân.

Cần kiểm tra cấu hình hiệu lực, không chỉ file mà người vận hành vừa sửa.

## 16. Ghép site và credentials rõ ràng trong automation

Một mẫu cấu hình tốt giúp người review đọc được đích trước khi chạy.

Ví dụ khái niệm:

```text
Target: learning-eu
Organization: tổ chức học tập được xác định
Site: EU1
API base: https://api.datadoghq.eu
Credential source: secret được cấp cho target này
Operation: POST /api/v2/logs/events/search
Scope: service mẫu và cửa sổ nhỏ
```

Không đưa secret vào tên target hoặc cấu hình công khai.

Nếu script nhận site từ đầu vào, có thể ánh xạ qua danh sách đích được cho phép thay vì nhận một URL bất kỳ. Đây là ví dụ PowerShell chỉ chọn host, chưa gọi API:

```powershell
$ddApiBases = @{
    EU1 = 'https://api.datadoghq.eu'
    US3 = 'https://api.us3.datadoghq.com'
    AP1 = 'https://api.ap1.datadoghq.com'
}

$ddSiteId = $env:OBS_TARGET_SITE

if ([string]::IsNullOrWhiteSpace($ddSiteId) -or
    -not $ddApiBases.ContainsKey($ddSiteId)) {
    throw 'Unsupported Datadog target site for this automation'
}

$ddApiBase = $ddApiBases[$ddSiteId]

[pscustomobject]@{
    TargetSite = $ddSiteId
    ApiBase = $ddApiBase
}
```

Danh sách chỉ gồm các đích minh họa; dự án chọn đúng các site nó được phép dùng.

Nguồn cấu hình target và quyền lấy credentials cũng cần được kiểm soát theo công việc. Một danh sách host đúng không tự giải quyết việc chọn nhầm organization hoặc nhầm môi trường.

Tránh cho một thay đổi không được tin cậy tùy ý thay URL nhận request có secret. Xác định đích trước, rồi mới gắn phương thức xác thực vào request.

Đặc biệt, không viết vòng lặp gửi cùng credentials tới mọi site “đến khi có host trả 200”. Cách đó vừa che nguyên nhân cấu hình vừa tạo các lần gửi không cần thiết.

## 17. Chẩn đoán theo lớp thay vì đổi nhiều thứ cùng lúc

Khi request thất bại, tách các lớp:

```text
Cấu hình đích
→ DNS/kết nối/TLS
→ HTTP host, method và path
→ authentication
→ authorization
→ schema/query
→ dữ liệu và phân trang
```

Bảng định hướng:

| Dấu hiệu | Nên kiểm tra | Không nên kết luận ngay |
| --- | --- | --- |
| Không có HTTP response | DNS, proxy, egress, TLS, timeout | API version không được hỗ trợ |
| 400 hoặc lỗi validation | Body, field, kiểu dữ liệu, thời gian | Key chắc chắn sai |
| 401/403 theo endpoint | Phương thức xác thực, key/token, quyền, đích | Chỉ cần cấp admin |
| 404 | Method/path, ID, site/org và khả năng hiển thị tài nguyên | Tài nguyên đã bị xóa |
| 405 | Method có đúng operation không | Site bị lỗi |
| 429 | Rate limit và lịch gọi | Cần chuyển request sang site khác |
| 5xx | Lỗi dịch vụ hoặc đường trung gian, khả năng retry | Request chưa bao giờ tới server |
| 2xx nhưng rỗng | Scope, time range, quyền dữ liệu, dữ liệu có tồn tại không | Site chắc chắn sai |
| 2xx nhưng HTML | Host, redirect, proxy hoặc trang đăng nhập | JSON parser là vấn đề duy nhất |

Không phải mọi operation đều trả mọi status trên. Đối chiếu phần response/error của operation đang gọi.

Nếu key validation thành công nhưng logs search trả 403, đó là bằng chứng để tiếp tục kiểm tra quyền và phương thức của logs search. Không thể suy ra cả hệ thống xác thực đã hỏng.

Nếu server trả lỗi field bắt buộc, giữ nguyên host đã kiểm chứng rồi sửa body theo schema. Đổi host, key, method và body trong cùng một lần khiến khó biết điều gì đã sửa lỗi.

## 18. Rate limit không phải lý do đổi site

Datadog mô tả 429 cho rate limiting và các headers như `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; hạn mức thay đổi theo API. [API Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/).

Một request đúng đích vẫn có thể bị giới hạn tần suất. Cách xử lý cần theo endpoint:

- Đọc headers và lỗi thực tế.
- Giảm tần suất hoặc concurrency.
- Dùng phân trang và phạm vi hợp lý.
- Đợi theo thông tin reset khi thích hợp.
- Giới hạn số lần retry và tổng thời gian.

Đổi sang site khác không phải biện pháp mở rộng quota cho cùng organization. Nó thay đích của lời gọi.

Với timeout hoặc 5xx, cân nhắc ngữ nghĩa operation trước khi retry. Tìm kiếm đọc dữ liệu và tạo tài nguyên có rủi ro lặp khác nhau. Không coi “POST nào cũng không được retry” hoặc “lỗi nào cũng retry được” là quy tắc đủ dùng.

Bài này không xây một thư viện retry hoàn chỉnh. Khi đưa vào automation, cơ chế retry phải phù hợp tác động của chính operation, có giới hạn và có thông tin quan sát được.

## 19. Ghi đủ metadata để điều tra mà không ghi secret

Một log vận hành hữu ích:

```text
target=learning-eu
site=EU1
host=api.datadoghq.eu
method=POST
path=/api/v2/logs/events/search
http_status=200
duration_ms=<measured>
returned_in_page=<measured>
time_window=<non-sensitive description>
```

Đây là cấu trúc minh họa, không phải kết quả đo thật.

Không ghi:

```text
DD-API-KEY: <actual secret>
DD-APPLICATION-KEY: <actual secret>
Authorization: Bearer <actual token>
Full raw log response copied into public CI output
```

Một response đọc logs có thể chứa payload, customer identifiers hoặc thông tin hạ tầng. Gọi API để quan sát hệ thống không có nghĩa mọi output được phép đưa vào mọi nơi lưu log.

Trong lỗi hỗ trợ kỹ thuật, ưu tiên metadata đã chọn và loại secret. Nếu cần body mẫu, chuẩn bị một bản phù hợp với người nhận và mục đích.

Ghi cả tên operation giúp phân biệt hai request cùng POST nhưng có tác động khác nhau. Ghi host giúp phát hiện cấu hình runtime vẫn dùng default site.

## 20. Chuyển từ operation v1 sang v2 là thay hợp đồng

Một ví dụ cụ thể là timeseries query: endpoint v1 và v2 có method, request structure cùng đơn vị đầu vào khác nhau như đã trình bày. Vì vậy, không thay một chuỗi `v1` bằng `v2` trên toàn bộ mã.

Một phiếu chuyển đổi:

| Mặt cần đối chiếu | Câu hỏi |
| --- | --- |
| Nhu cầu | Operation mới có đáp ứng đúng kết quả cần không? |
| Site | Có endpoint phù hợp site đích không? |
| Method/path | Thay đổi chính xác thế nào? |
| Credentials/quyền | Có yêu cầu hoặc scope khác không? |
| Request | Query parameters hay JSON body? |
| Thời gian | Kiểu, đơn vị, biên cửa sổ là gì? |
| Query semantics | Aggregation, grouping và formulas có tương đương không? |
| Response | Parser cần đọc fields nào? |
| Pagination | Cách tiếp tục và dừng có thay đổi không? |
| Errors/limits | Có cần đổi xử lý lỗi hoặc tần suất không? |
| Công cụ | SDK/provider đang dùng có hỗ trợ không? |

Đánh giá kết quả theo ngữ nghĩa, không chỉ HTTP status.

Với dữ liệu quan sát, hai response đều 200 vẫn có thể khác vì:

- Dùng cửa sổ khác.
- Grouping hoặc aggregation khác.
- Một request chỉ lấy một trang.
- Khoảng trống dữ liệu được biểu diễn khác.
- Đầu ra mới được parser đọc sai.

Nếu thử đối chiếu, chọn cửa sổ cố định và một bộ dữ liệu được phép. Ghi rõ phần nào phải tương đương và phần nào chủ động thay đổi.

Chỉ giữ các request cần cho công việc; không cần gọi song song vô hạn để chứng minh cả hai “vẫn chạy”.

## 21. Tình huống: script ở EU1 nhưng đang gọi default US1

Một đội muốn đọc logs của service mẫu checkout. Organization đích ở EU1, nhưng script cũ có:

```text
API base:
https://api.datadoghq.com

Path:
 /api/v2/logs/events/search

Credentials:
Được cấp cho target EU1
```

Dấu hiệu đầu tiên là lỗi xác thực hoặc quyền theo response thực tế. Không thể chỉ từ một status xác định chắc chắn sai site.

### Bước 1 — Xác định đích bằng thông tin có thẩm quyền

Đội đối chiếu organization đang dùng và site trong Datadog, rồi đọc endpoint EU1 của operation. Ghi rõ target thay vì suy từ vị trí runner.

Kết quả cần có:

```text
Organization đích: tổ chức đã xác định
Site: EU1
API base: https://api.datadoghq.eu
Operation: POST /api/v2/logs/events/search
```

### Bước 2 — Sửa đúng lớp cấu hình

Đội đổi API base của HTTP client; không thay path sang v1 vì lỗi đang được điều tra là đích.

Nếu script dùng SDK, họ kiểm tra cấu hình server/site của SDK. Nếu một Terraform workflow cũng có mặt, họ kiểm tra `api_url` riêng; không giả định biến của script đã cấu hình provider.

### Bước 3 — Kiểm tra theo phương thức credentials

Trong tình huống key-based, phép validate API key ở EU1 giúp kiểm tra một phần authentication. Nó chưa xác nhận application key hoặc quyền đọc logs.

Nếu request logs tiếp tục trả 403, đội đối chiếu quyền yêu cầu và scope của danh tính, thay vì đổi sang public endpoint hoặc tìm một key quyền rộng bất kỳ.

### Bước 4 — Kiểm chứng dữ liệu

Khi request thành công, đội dùng service/environment mẫu và cửa sổ đã biết có dữ liệu.

Kết quả rỗng được kiểm tra theo query và thời gian. Họ không coi 200 rỗng là hoàn tất nếu nhiệm vụ cần chứng minh dữ liệu mẫu đã thu thập đúng.

### Bước 5 — Giữ cấu hình hiệu lực có thể đọc được

Thông tin runtime được ghi dưới dạng metadata không có secret: target, host, method, path và status. Cấu hình mẫu bỏ các giá trị key thật.

Đội không đổi tất cả operation thành v2. Mỗi operation giữ phiên bản phù hợp tài liệu, cùng site đích đã được xác định.

## 22. Các lựa chọn sai thường gặp

| Lựa chọn sai | Cách quyết định phù hợp |
| --- | --- |
| Dùng v2 cho mọi resource vì số lớn hơn | Chọn operation theo tài liệu hiện hành |
| Dùng URL trang đăng nhập làm API base | Đối chiếu API endpoint của site |
| Sửa host theo quốc gia của người chạy | Xác định site của organization đích |
| Xem mọi API host là cùng một tổ chức | Ghép đích và credentials rõ ràng |
| Dùng logs intake để tìm logs | Phân biệt ingest và query |
| Xem POST là luôn tạo mới | Đọc ngữ nghĩa operation |
| Validate API key thành công là đủ quyền | Kiểm tra yêu cầu authorization riêng |
| Đưa `/api/v2` vào Terraform `api_url` | Dùng base URL theo schema provider |
| Có `DD_SITE` là mọi công cụ đã đúng | Kiểm tra cấu hình hiệu lực từng công cụ |
| Package SDK v2 nghĩa là HTTP API v2 | Đọc API class và operation tương ứng |
| Thấy 403 là đổi key ngẫu nhiên | Kiểm tra site, phương thức và quyền bằng bằng chứng |
| Nhận một trang là đã đọc toàn bộ | Theo phân trang của operation |
| Dùng số thời gian mà không ghi đơn vị | Đối chiếu field và đặt tên biến rõ |
| Gặp 429 thì chuyển site | Điều chỉnh tần suất theo endpoint |
| Debug bằng in toàn bộ headers/response | Chọn metadata và bảo vệ nội dung |

Một quyết định đúng cần có bằng chứng về cả đích và hợp đồng. “Lệnh chạy không báo lỗi” mới là một phần của kiểm chứng.

## 23. Bài thực hành: lập bản đồ operation và xác minh đúng đích

Thực hiện trong môi trường học tập hoặc phạm vi đã được cấp. Không cần tạo tài nguyên hay gửi telemetry mới để hoàn thành phần cốt lõi.

### Phần A — Xác định site

Ghi:

```text
Organization đích:
Site:
URL giao diện:
Site parameter:
API base:
Nguồn xác nhận:
```

Nếu dùng custom domain, xác định site bằng thông tin của tài khoản thay vì tự cắt domain.

### Phần B — Chọn hai operation

Chọn một operation v1 và một operation v2 từ tài liệu phù hợp với nhu cầu học tập.

Với mỗi operation, điền:

```text
Nhu cầu:
Tên operation:
Trang tài liệu:
API version:
Method:
Endpoint cho site:
Request schema:
Quyền/phương thức xác thực:
Response và phân trang:
```

Không cần tạo một operation v2 giả cho resource chỉ vì muốn hai URL trông giống nhau.

### Phần C — Kiểm tra nhỏ

Nếu đã có credentials phù hợp:

1. Kiểm tra host trước khi gửi request.
2. Thực hiện lời gọi nhỏ đúng nhu cầu.
3. Ghi status và metadata không có secret.
4. Xác minh nội dung mong đợi theo phạm vi học tập.
5. Ghi phần chưa được kiểm chứng.

Nếu chưa được cấp credentials, hoàn thành phần lập bản đồ và mô tả phép kiểm tra dự kiến. Không dùng credentials của organization khác để lấp chỗ trống.

### Phần D — Giải thích kết quả

Trả lời các câu hỏi bằng bằng chứng của bài thực hành:

- Vì sao operation này dùng v1 hoặc v2?
- Site được xác định từ đâu?
- Host này là API hay intake?
- Kiểm tra key đã xác nhận và chưa xác nhận điều gì?
- Response có phải toàn bộ kết quả không?
- Nếu chuyển sang SDK hoặc Terraform, cấu hình đích nào cần xem lại?

Bài thực hành đạt mục tiêu khi có operation đúng, endpoint đúng site và kết quả được diễn giải theo hợp đồng của chính API đã gọi.
