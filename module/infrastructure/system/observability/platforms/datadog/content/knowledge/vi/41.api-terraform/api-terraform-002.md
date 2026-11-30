# Xác thực, scopes và quyền tài khoản gọi API

Một script đọc dashboard được, nhưng Terraform lại bị 403 khi làm việc với monitor. Điều đó không nhất thiết do secret sai: công cụ có thể đang dùng danh tính khác, endpoint khác hoặc thiếu quyền cho chính tác vụ đó. Để xử lý đúng, cần phân biệt credential dùng xác thực với quyền mà danh tính và công cụ thực sự được cấp.

Bài học tập trung vào cách thiết kế và kiểm chứng một luồng gọi Datadog API: xác định organization/site, chọn cơ chế xác thực, lập danh sách endpoint, cấp scopes và quyền phù hợp rồi thử bằng tác vụ có phạm vi rõ ràng. Ví dụ dùng job `dashboard-auditor` chỉ đọc cấu hình dashboard và automation quản lý monitor thử; không chứa secret thật hoặc yêu cầu thay tài khoản đang vận hành.

## 1. Ba câu hỏi phải trả lời trước khi viết request

1. Request gửi tới organization/site nào?
2. Request xác thực bằng danh tính và loại credential nào?
3. Danh tính đó có được phép thực hiện thao tác trên tài nguyên đích không?

```mermaid
flowchart LR
    A["Công việc cần thực hiện"] --> B["Endpoint + method + tài nguyên"]
    B --> C["Organization / API host"]
    C --> D["Credential và owner"]
    D --> E["Scopes + quyền + giới hạn tài nguyên"]
    E --> F["Kiểm tra hợp lệ"]
    F --> G["Kiểm tra tác vụ thực tế"]
```

Đây là trình tự thiết kế và xác minh, không phải sơ đồ mô tả toàn bộ cơ chế phân quyền nội bộ của Datadog. Mỗi lớp có lỗi riêng và cần bằng chứng riêng.

### Xác thực khác với được phép thao tác

Xác thực cho biết hệ thống nhận diện credential. Kiểm tra quyền cho biết request cụ thể có được phép thực hiện hay không. Một lần validate thành công không chứng minh script được sửa monitor; một lần GET dashboard thành công không chứng minh job được đọc logs hoặc quản lý users.

Cũng cần phân biệt gửi telemetry với quản lý cấu hình qua API. Agent gửi metrics và một automation tạo monitor có thể đều gửi HTTP requests, nhưng không vì cùng dùng POST mà chúng cần cùng loại credential hay cùng quyền.

## 2. Chọn cơ chế xác thực theo công cụ và công việc

Datadog hiện khuyến nghị Personal Access Token hoặc Service Access Token cho integration mới. Với những công cụ còn dùng application key, cần hiểu cơ chế cặp API key/application key thay vì thay ngẫu nhiên các chuỗi cấu hình. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

| Cơ chế | Danh tính/vai trò điển hình | Điều cần xác minh |
| --- | --- | --- |
| API key cho luồng gửi telemetry yêu cầu nó | Credential thuộc organization | Đúng tổ chức/site và endpoint ingestion |
| API key + application key | API access theo owner của application key | Cặp khóa, scopes, quyền owner và yêu cầu endpoint |
| Personal Access Token, PAT | Công việc của người dùng cá nhân | Scopes, thời hạn và client hỗ trợ |
| Service Access Token, SAT | Automation của service account | Owner, scopes, thời hạn được chọn và client hỗ trợ |

API keys là riêng cho organization; application key cũng thuộc organization nơi nó được tạo. Một người có mặt trong nhiều organization không có nghĩa một application key dùng được cho mọi organization đó. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

### 2.1. PAT cho công việc gắn với cá nhân

PAT xác thực độc lập, không cần API key đi kèm, có scopes bắt buộc và TTL bắt buộc. Nó phù hợp khi công việc cần được quy về người dùng sở hữu, với thời hạn đã chọn. Datadog khuyến nghị dùng `Authorization: Bearer <PAT>` cho request. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/).

Không để một thử nghiệm cá nhân trở thành scheduled job của cả nhóm mà không đổi thiết kế owner và vòng đời. Người dùng đổi vai trò, nghỉ việc hoặc token hết hạn đều là các tình huống công cụ phải được quản lý.

### 2.2. SAT cho automation của nhóm

SAT thuộc service account, dùng độc lập và yêu cầu scopes; thời hạn có thể được chọn theo nhu cầu hỗ trợ của sản phẩm, gồm lựa chọn không hết hạn. Đây là danh tính automation, giúp tránh gắn một job chạy lâu dài với tài khoản cá nhân. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/).

Không hết hạn không có nghĩa không cần người chịu trách nhiệm. Job vẫn cần inventory, kiểm tra quyền, đường phân phối secret và cách thay/thu hồi khi mục đích sử dụng kết thúc.

### 2.3. Cặp API key và application key

Với cơ chế cặp khóa, API Reference mô tả các headers `DD-API-KEY` và `DD-APPLICATION-KEY`. Chỉ gửi các credential cần cho cơ chế/endpoint đang dùng. [Datadog API Reference](https://docs.datadoghq.com/api/latest/).

```http
DD-API-KEY: <API_KEY_CUA_ORGANIZATION>
DD-APPLICATION-KEY: <APPLICATION_KEY_DA_CAP_QUYEN>
```

Với bearer token, request có dạng:

```http
Authorization: Bearer <PAT_HOAC_SAT>
```

Đây là mẫu hình thức header, không phải secret có thể sử dụng. Đừng điền những giá trị thật vào tài liệu, repository hoặc ví dụ được chia sẻ.

Client token dùng cho SDK gửi dữ liệu phía người dùng không thay thế credential quản lý dashboard, monitor hoặc tài khoản. Cần chọn đúng cơ chế mà endpoint và công cụ hỗ trợ.

## 3. Bắt đầu từ endpoint, không bắt đầu từ role Admin

Liệt kê thao tác công cụ thực sự làm. “Đọc cấu hình dashboard” khác với “query dữ liệu mà các widget sử dụng”; “quản lý monitor” còn có bước đọc hiện trạng, validate và cập nhật.

| Công việc | Endpoint minh họa | Quyền trong tài liệu endpoint |
| --- | --- | --- |
| Đọc một dashboard đã biết | `GET /api/v1/dashboard/{dashboard_id}` | `dashboards_read` |
| Đọc một monitor đã biết | `GET /api/v1/monitor/{monitor_id}` | `monitors_read` |
| Tạo monitor | `POST /api/v1/monitor` | Có các lựa chọn quyền như `monitors_write` hoặc `monitors_draft_write`; phải chọn phù hợp hành vi cần thực hiện |

Đối chiếu với từng tài liệu: [Get a dashboard](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/), [Get a monitor's details](https://docs.datadoghq.com/api/latest/monitors/get-a-monitors-details/), [Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/).

Bảng không phải tập quyền đầy đủ cho mọi loại monitor hoặc mọi resource Terraform. Mục đích là chỉ ra cách đọc yêu cầu của endpoint, rồi bổ sung các request thực tế mà công cụ sử dụng.

### 3.1. Hồ sơ quyền cho dashboard-auditor

```text
Mục đích: đọc định nghĩa dashboard để đối chiếu cấu hình.
Endpoint: GET /api/v1/dashboard/{dashboard_id}.
Danh tính: service account của automation được chỉ định.
Credential: SAT hoặc cơ chế cặp khóa mà client đang hỗ trợ.
Quyền/scopes cần xem xét: dashboards_read.
Không phát sinh từ mục đích: sửa dashboard, quản trị user, query mọi logs.
Tài nguyên kiểm tra: dashboard ID đã xác nhận trong organization đích.
Bằng chứng: credential hợp lệ và job đọc được đúng dashboard.
```

Tên job có chữ `auditor` không làm nó tự thành read-only. Danh sách scopes/quyền thực được lưu và tác vụ kiểm tra mới là bằng chứng.

### 3.2. Quyền đọc và ghi phải có lý do riêng

Một công cụ triển khai có thể cần đọc tài nguyên trước khi thay đổi. Không suy ra chỉ cần quyền ghi vì mục tiêu cuối là tạo/sửa. Ngược lại, một job chỉ đọc không cần quyền ghi chỉ để “dự phòng”.

Khi thêm resource mới vào automation, cập nhật danh sách endpoint và quyền. Nếu công cụ tự gọi endpoint khám phá hoặc validate, xác định request đó từ tài liệu hoặc log đã làm sạch; không mở toàn bộ quyền chỉ để tránh tìm hiểu.

### 3.3. Kiểm tra ghi chú đặc biệt của endpoint

Tài liệu validate monitor có ghi chú riêng cho log monitors về unscoped application key và `logs_read_data`. Không lấy yêu cầu của một metric monitor rồi suy ra mọi loại monitor giống nhau. [Validate a monitor](https://docs.datadoghq.com/api/latest/monitors/validate-a-monitor/).

Với trường hợp đặc biệt, xác minh cơ chế credential được hỗ trợ và tách automation theo phạm vi cần thiết nếu phù hợp. Một endpoint có điều kiện riêng không phải lý do biến credential của mọi job thành quyền rộng.

## 4. Scopes, quyền owner và giới hạn tài nguyên

Với scoped application key, chỉ scopes được chỉ định được cấp; owner phải có các quyền cần thiết để ủy quyền. Nếu role/quyền của owner thay đổi, danh sách scopes đã đặt cho application key không tự đổi theo. Cần rà soát credential riêng khi thay quyền owner. [Application key scopes](https://docs.datadoghq.com/account_management/api-app-keys/#scopes).

Không mặc định application key mới được tạo là read-only hoặc đã được scope. Đọc lại cấu hình đã lưu trước khi đưa vào job.

### 4.1. Không dùng một công thức chung thay cho kiểm chứng

Khi chẩn đoán, kiểm tra danh tính owner, scopes của credential, quyền cho endpoint và giới hạn của tài nguyên. Không giả định thay role của owner sẽ tự thu hồi mọi phạm vi trước đây của mọi loại token/key; các cơ chế có vòng đời và quy tắc khác nhau.

Nếu cần giảm quyền, cập nhật đúng cấu hình được yêu cầu, đọc lại và thử từ consumer. Khi cần thu hồi, thực hiện theo đúng loại credential và xác minh consumer không còn dùng bản cũ.

### 4.2. Scope thao tác không phải filter theo service/env

`dashboards_read` là quyền thao tác, không phải điều kiện `service:checkout-api`. Đặt tên credential `checkout-prod` hoặc thêm tag filter trong script không tự tạo ranh giới phân quyền độc lập.

Datadog có cơ chế giới hạn từng tài nguyên cho một số loại resource theo các principals được hỗ trợ, chẳng hạn role, team hoặc user/service account. Xem khả năng của tài nguyên thực tế và kiểm tra bằng danh tính gọi API. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/).

Một user mở được tài nguyên trên UI không chứng minh token của job được phép làm cùng việc. Phiên UI, credential automation và các scopes/restrictions liên quan phải được xác minh riêng.

## 5. Xác nhận site, host và cấu hình client

Credential phải đi tới API host đúng của organization. Tài liệu xác thực liệt kê các endpoint theo site; chẳng hạn US1 dùng `https://api.datadoghq.com`, EU dùng `https://api.datadoghq.eu`. URL trang dashboard trên browser không phải API base URL để ghép tùy ý với endpoint. [Authentication](https://docs.datadoghq.com/api/latest/authentication/).

Ghi các thông tin sau trong hồ sơ tích hợp, không chứa secret:

```text
Organization: ID/tên đã được xác nhận trong tài khoản đích
Datadog site: site thực tế
API base URL: host theo tài liệu site
Client: HTTP script / SDK / Terraform provider và phiên bản được chọn
Cơ chế: bearer token hoặc cặp API key/application key
Owner: user hoặc service account tương ứng
Consumer: job/runner/workspace thực sự sẽ gọi API
```

### 5.1. Biến môi trường không giống nhau ở mọi client

Một ví dụ API có thể dùng `DD_SITE` để dựng host. Một SDK có trường cấu hình server hoặc base URL; Terraform provider có `api_url`. Không giả định một tên biến tự được mọi công cụ đọc.

Khi script chạy được trên máy người vận hành nhưng CI lỗi, so sánh cấu hình đã resolve của đúng client: host, loại credential, nguồn secret, phiên bản thư viện/provider và danh tính workload. Chỉ xuất metadata cần thiết; không in toàn bộ environment hoặc cấu hình headers.

### 5.2. Sai organization và sai quyền có thể trông giống nhau

Một ID dashboard lấy từ organization A có thể không dùng được khi client gọi organization B. Nếu thấy 403/404, kiểm tra host, org, ID và danh tính trước khi tăng quyền.

Không thử credential trên các host ngẫu nhiên để tìm nơi nó hoạt động. Chỉ dùng endpoint đã xác nhận của organization; gửi credential tới host lấy từ input không tin cậy tạo thêm đường lộ secret.

## 6. Kiểm tra theo hai tầng: credential và tác vụ

### 6.1. Kiểm tra API key riêng khi dùng cơ chế đó

`GET /api/v1/validate` chỉ kiểm tra API key, không kiểm tra application key. Response thành công có `valid: true`; tài liệu mô tả 403 cho API key không hợp lệ. [Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Vì vậy, một job có API key hợp lệ nhưng application key sai hoặc thiếu quyền vẫn có thể thất bại ở request quản lý tài nguyên. Không dùng kết quả endpoint này làm tiêu chí duy nhất cho toàn bộ integration.

### 6.2. Probe xác thực và phép đọc có phạm vi rõ ràng

`GET /api/v2/validate_keys` là probe nhẹ cho credential dùng gọi API; tài liệu hiện có ví dụ bearer token và response `status: ok`. Probe xác thực không thay thế kiểm tra quyền trên endpoint đích. [Validate API and application keys](https://docs.datadoghq.com/api/latest/key-management/validate-api-and-application-keys/).

Ví dụ PowerShell dưới đây dùng bearer token đã được cấp vào môi trường. Nó chỉ thực hiện GET, không tạo/sửa/xóa tài nguyên. API base URL minh họa là EU; thay bằng host đúng đã xác nhận trước khi dùng.

```powershell
$apiBase = 'https://api.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_BEARER_TOKEN) -or
    [string]::IsNullOrWhiteSpace($env:DD_DASHBOARD_ID)) {
    throw 'Thiếu token hoặc dashboard ID trong môi trường được cấp.'
}

$headers = @{
    Authorization = 'Bearer ' + $env:DD_BEARER_TOKEN
    Accept = 'application/json'
}

$probe = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v2/validate_keys') `
    -Headers $headers `
    -ErrorAction Stop

if ($probe.status -ne 'ok') {
    throw 'Credential chưa được xác minh hợp lệ.'
}

$dashboardId = [uri]::EscapeDataString($env:DD_DASHBOARD_ID)
$dashboard = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v1/dashboard/' + $dashboardId) `
    -Headers $headers `
    -ErrorAction Stop

if ($dashboard.id -ne $env:DD_DASHBOARD_ID) {
    throw 'Response không khớp dashboard dự kiến.'
}

'AUTHENTICATION=PASS'
'DASHBOARD_READ=PASS'
```

Đoạn script không hiển thị token hoặc toàn bộ dashboard definition. Không thêm dump headers, HTTP tracing hoặc in environment vào log chỉ để chứng minh đã nạp secret.

Bằng chứng tốt là chính consumer đọc được đúng tài nguyên bằng credential dự kiến. Kết quả trên máy cá nhân chưa chứng minh scheduled job đã nhận cùng token/version secret.

### 6.3. Thử cơ chế cặp khóa một cách tách biệt

Nếu client dùng API key/application key, dùng đúng hai headers của cơ chế đó. Trong script tương ứng, dictionary headers có thể là:

```powershell
$headers = @{
    'DD-API-KEY' = $env:DD_API_KEY
    'DD-APPLICATION-KEY' = $env:DD_APP_KEY
    Accept = 'application/json'
}
```

Cần kiểm tra biến đã được cấp trước request. `DD_APP_KEY` là tên biến môi trường của ví dụ/công cụ, còn `DD-APPLICATION-KEY` là tên HTTP header; đừng nhầm hai lớp cấu hình.

PAT/SAT cũng có chế độ đưa vào application-key header để hỗ trợ tích hợp tương ứng. Khi một PAT hoặc SAT hợp lệ được gửi trong header đó, Datadog xác thực bằng token và không đánh giá API key đi kèm. Do đó, request thành công trong cấu hình như vậy không chứng minh API key đã được dùng hay hợp lệ. [PAT application key header](https://docs.datadoghq.com/account_management/personal-access-tokens/#application-key-header), [SAT application key header](https://docs.datadoghq.com/account_management/service-access-tokens/#application-key-header).

Khi kiểm tra hoặc chuyển đổi cơ chế, ghi rõ loại credential đang thực sự được dùng. Đừng trộn các biến cũ/mới rồi suy ra quyền từ một lần gọi thành công không rõ danh tính.

### 6.4. Kiểm tra hành động bị giới hạn trong môi trường thử

Phép đọc thành công không chứng minh quyền ghi đã bị chặn. Nếu cần xác minh giới hạn, xây bài thử trên tài nguyên dùng riêng cho thử nghiệm và thao tác được phép, đồng thời đọc lại scope/restriction đã lưu.

Không gọi DELETE một dashboard đang vận hành để thử khóa read-only. Một lỗi schema hoặc ID không tồn tại cũng không phải bằng chứng API đã chặn vì quyền. Bài thử phải có kết quả phân biệt được nguyên nhân.

## 7. Cấu hình Terraform theo cơ chế đã chọn

Terraform provider là API client. Nó cần host, credential và quyền tương ứng với toàn bộ resources/data sources trong cấu hình, không chỉ tài nguyên người viết đang chú ý.

Tài liệu hiện tại của provider Datadog có `bearer_token`, nhận PAT/SAT, cùng biến môi trường `DD_BEARER_TOKEN` hoặc `DATADOG_BEARER_TOKEN`. Cơ chế cặp khóa dùng `api_key`/`app_key` hoặc `DD_API_KEY`/`DD_APP_KEY`; API URL dùng `api_url` hoặc `DD_HOST`. Kiểm tra tài liệu của phiên bản đã khóa trong dự án, vì hỗ trợ ở tài liệu hiện tại không chứng minh một bản provider cũ có cùng schema. [Datadog Terraform provider](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/index.md).

Trích đoạn cấu hình host, với credential được workload inject từ cơ chế secret đã chọn:

```hcl
provider "datadog" {
  api_url = "https://api.datadoghq.eu/"
}
```

Đoạn này chỉ minh họa cấu hình provider; dự án còn cần khai báo nguồn `DataDog/datadog`, phiên bản đã kiểm nghiệm và tài nguyên/data source muốn quản lý. Không hardcode token vào HCL để ví dụ dễ chạy.

### 7.1. Plan cần đọc trạng thái từ xa

Theo hành vi mặc định, `terraform plan` đọc trạng thái hiện tại của remote objects trước khi so sánh và đề xuất thay đổi. Bản thân plan không áp dụng các thay đổi được đề xuất. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Vì vậy, automation quản lý monitor cần xem xét quyền đọc cho refresh/kiểm tra, cùng quyền ghi phù hợp nếu sau đó thực hiện thay đổi. Một phép GET thủ công thành công hoặc một plan thành công không chứng minh mọi request của apply sẽ được phép.

Công cụ có thể dùng thêm endpoint validate. Liệt kê những request liên quan theo resource/provider thực tế, không suy ra method POST luôn là tạo dữ liệu hay mọi bước plan chỉ dùng một endpoint GET.

### 7.2. Tách lỗi cấu hình cục bộ khỏi lỗi API

`terraform validate` kiểm tra cấu hình theo vai trò của lệnh; nó không phải bằng chứng đầy đủ cho quyền của tất cả tài nguyên trên Datadog. Nếu provider không nhận trường `bearer_token`, kiểm tra phiên bản/schema. Nếu request thật nhận 403, kiểm tra endpoint, loại credential và quyền.

Tắt bước validation của provider không cấp thêm quyền ở Datadog và không sửa một API credential sai. Chỉ bỏ kiểm tra làm mất một tín hiệu chẩn đoán; tác vụ thật vẫn cần được hệ thống cho phép.

### 7.3. Cùng tên biến chưa chắc cùng consumer

Runner cho plan và runner cho apply có thể nhận secret khác, chạy ở workspace khác hoặc có các biến ưu tiên khác. Kiểm tra cả hai đường: organization/site, danh tính owner, token ID/secret version theo hồ sơ và scopes được cấp.

Một thiết kế có thể dùng danh tính kiểm tra chỉ đọc và danh tính triển khai có quyền thay đổi, nếu quy trình hỗ trợ. Khi đó, báo cáo phải nêu mỗi danh tính được dùng ở bước nào; không mô tả quyền read-only của bước kiểm tra như quyền của cả pipeline.

## 8. Chẩn đoán 401/403 mà không mở rộng quyền tùy tiện

Mã HTTP là điểm bắt đầu. Đọc endpoint và response trong ngữ cảnh, rồi phân loại lỗi: host/organization, secret được nạp, cơ chế xác thực, quyền, giới hạn resource hoặc điều kiện đặc biệt của API.

| Triệu chứng | Kiểm tra tiếp | Hành động chưa có cơ sở |
| --- | --- | --- |
| API key validate lỗi | Đúng site/org chưa, secret/version đã nạp, khóa còn hiệu lực không? | Thêm quyền quản trị user |
| Probe được nhưng GET dashboard bị 403 | `dashboards_read`, owner, tài nguyên và cơ chế đang dùng | Kết luận probe sai vì quyền khác nhau |
| GET được nhưng thao tác ghi bị 403 | Endpoint ghi, quyền/scopes, restriction trên tài nguyên | Đổi sang credential Admin dùng chung |
| Chỉ Terraform lỗi | Phiên bản/schema, host, credential được provider chọn, các endpoint phụ | Tắt validation rồi coi API đã được cấp quyền |
| Máy cá nhân được, CI lỗi | Danh tính workload, secret injection, thời hạn và cấu hình client | Sao chép session/credential cá nhân vào CI |
| 403 khi cấp/quản lý credential | Điều kiện của loại token và quyền quản lý credential | Thêm mọi scope sản phẩm |
| 404 cho ID đã biết | Org/site, ID, endpoint và khả năng truy cập của caller | Khẳng định tài nguyên đã bị xóa |
| 400 khi validate payload | Schema, kiểu dữ liệu, điều kiện của endpoint | Thu hồi khóa vì cho rằng nó hỏng |
| 429 | Tần suất, giới hạn request và chính sách retry của API | Cấp quyền cao hơn để hết rate limit |

Không xây quy tắc “401 luôn do API key, 403 luôn do scopes”. Ngay endpoint validate API key cũng có thể trả 403 cho khóa không hợp lệ; các API có yêu cầu riêng.

### 8.1. Những giới hạn không giải quyết bằng role Admin

PAT/SAT bị giới hạn với một số thao tác quản lý credential: không thể tạo hoặc cập nhật application keys. Việc cấp token mới còn bị ràng buộc bởi scopes và thời hạn của credential dùng gọi, theo quy tắc từng loại token. Request vi phạm có thể trả 403 dù người vận hành đang tìm cách tăng role. [PAT restrictions](https://docs.datadoghq.com/account_management/personal-access-tokens/#restrictions-on-pat-authenticated-api-calls), [SAT restrictions](https://docs.datadoghq.com/account_management/service-access-tokens/#restrictions-on-sat-authenticated-api-calls).

Khi thiết kế automation cấp credential, kiểm tra riêng endpoint và cơ chế được phép. Đừng coi khả năng đọc dashboard hoặc tạo monitor là bằng chứng credential cũng được quản lý mọi loại khóa.

### 8.2. Lập một hồ sơ lỗi có thể tái hiện

Giữ các thông tin đủ để người khác chẩn đoán:

```text
Consumer và phiên bản client/provider:
Organization/site và API host đã xác nhận:
HTTP method + path, không chứa credential:
Tài nguyên/ID thử:
Cơ chế xác thực, owner và token/key ID theo inventory:
Scopes/quyền dự kiến:
HTTP status, thời điểm và thông báo lỗi đã làm sạch:
Probe xác thực có chạy không, kết quả nào:
Tác vụ tối thiểu cần thực hiện:
```

Không đính kèm toàn bộ request, environment dump hoặc file cấu hình secret. Với lỗi chỉ xảy ra ở CI, lấy bằng chứng từ chính runner đó; kết quả thử từ máy cá nhân chỉ là dữ kiện so sánh.

### 8.3. Tăng quyền theo yêu cầu có thể giải thích được

Nếu đã xác nhận thiếu một quyền, ghi request nào cần nó và vì sao công cụ phải gọi request đó. Cập nhật quyền/scopes có chủ đích, đọc lại rồi thử lại tác vụ. Nếu quyền vẫn không giải quyết lỗi, quay lại mô hình chẩn đoán thay vì giữ cộng dồn các quyền thử nghiệm.

Đồng thời kiểm tra phần quyền không cần thiết đã cấp trước đó. Một integration chạy được với quyền rộng chưa đạt mục tiêu quyền tối thiểu.

## 9. Vòng đời credential là một phần của độ tin cậy API

Một job đúng quyền hôm nay vẫn có thể ngừng chạy khi token hết hạn, credential bị thu hồi, owner thay đổi hoặc runner không nạp được secret mới. Thiết kế vận hành cần bao gồm những tình huống đó.

### 9.1. Lưu và phân phối theo consumer

Dùng secret manager hoặc cơ chế secret của CI được tổ chức quản lý. Workload chỉ nên nhận credential cho công việc cần thực hiện. Một file mẫu hoặc HCL trong repository chỉ giữ thông tin không bí mật như host và tên biến/tham chiếu.

Hồ sơ credential nên có owner, consumer, org/site, cơ chế, scopes đã lưu, thời hạn nếu có, secret reference/version và phép thử gần nhất. Không lưu secret trong inventory. Dùng ID của token/key để đối chiếu khi cần trao đổi.

Credential dùng trong shell nên được nạp từ cơ chế đã chọn, không điền literal vào command history. Tránh truyền credential trong URL. Nếu dùng công cụ có tracing, đánh giá output trước khi lưu hoặc chia sẻ.

### 9.2. Thay credential bằng một lần chuyển đổi có kiểm chứng

Một quy trình đề xuất:

1. Liệt kê các consumer còn dùng bản cũ và quyền thực sự cần.
2. Cấp bản mới với owner/scopes/thời hạn phù hợp cơ chế được chọn.
3. Lưu secret/version mới vào đường phân phối đã quản lý.
4. Chạy probe và tác vụ tối thiểu bằng bản mới.
5. Chuyển consumer thực tế, xác nhận nó đã nạp bản mới.
6. Thu hồi bản cũ theo điều kiện chuyển đổi đã thống nhất.
7. Theo dõi lỗi ở các consumer để phát hiện phụ thuộc bị bỏ sót.

Đổi giá trị trong secret store chưa chứng minh tiến trình chạy lâu đã reload. Tùy client và cách triển khai, consumer có thể chỉ nạp credential khi bắt đầu. Kiểm tra hành vi thực tế thay vì chờ một khoảng thời gian tùy ý rồi đánh dấu xong.

Khi nghi secret bị lộ, việc khôi phục không nên đưa lại secret đã lộ vào sử dụng. Cần xử lý đường phát tán và chuyển sang credential sạch theo quy trình sự cố, đồng thời theo dõi ảnh hưởng tới thu thập và automation.

### 9.3. Giữ khả năng truy vết

Trong hồ sơ lần chạy, lưu tên job, phiên bản client/provider, thời điểm, org/site và ID/version credential được quản lý, cùng kết quả. Nếu dùng Audit Trail, đối chiếu request với danh tính đã thiết kế thay vì chỉ biết “pipeline chạy thành công”.

Một consumer dùng credential của đúng service account với phạm vi đã xác minh dễ quản lý hơn một nhóm job dùng chung khóa cá nhân mà không ai biết đầy đủ nơi sử dụng.

## 10. Ba tình huống thực hành

### Tình huống A — Job chỉ đọc dashboard

Yêu cầu: `dashboard-auditor` đọc định nghĩa một dashboard thử đã biết. Chọn owner automation, cơ chế client hỗ trợ và quyền `dashboards_read`; xác nhận org/site và ID.

Chạy probe rồi phép GET trong môi trường riêng. Ghi kết quả từ chính consumer, đọc lại scopes và đảm bảo không có quyền quản trị không phát sinh từ yêu cầu. Giải thích vì sao kết quả không cho phép kết luận job đọc được dữ liệu của mọi widget hoặc sửa dashboard.

Sản phẩm của bài tập là hồ sơ endpoint/quyền/owner và bằng chứng tác vụ, không phải một bản sao secret.

### Tình huống B — Terraform quản lý monitor thử

Yêu cầu: cấu hình một monitor thử trong dự án có provider đã được khóa phiên bản. Liệt kê các bước đọc, validate và thay đổi mà resource sử dụng. Đối chiếu yêu cầu endpoint, loại monitor và restrictions của tài nguyên.

Thiết kế credential cho runner thật, cấu hình API host và chọn cơ chế được phiên bản provider hỗ trợ. Đọc plan để đánh giá thay đổi dự kiến; khi triển khai trong môi trường thực hành theo quyền đã có, kiểm tra thêm trạng thái tài nguyên sau thao tác.

Ghi rõ bằng chứng nào đến từ validation cục bộ, phép gọi API, plan và kết quả triển khai. Không dùng một bước thành công để thay cho mọi bước còn lại.

### Tình huống C — Gỡ lỗi 403 sau thay credential

Giả sử request vẫn thành công trên máy cá nhân, nhưng CI vừa chuyển sang token mới và thất bại. Kiểm tra theo thứ tự: client có hỗ trợ cơ chế mới không; host/org đúng không; runner có nạp đúng secret không; token còn hiệu lực không; scopes/owner và endpoint có khớp không.

Nếu token được đặt trong application-key header, xác minh cơ chế token đang có hiệu lực thay vì suy từ API key đi kèm. Nếu lỗi ở thao tác quản lý credential, kiểm tra thêm các hạn chế của PAT/SAT.

Kết thúc bằng một thay đổi có thể giải thích được và phép thử tái hiện thành công từ CI. Không kết thúc ở việc đổi sang một credential Admin rồi bỏ qua nguyên nhân.

## 11. Hồ sơ bàn giao cho một integration

| Nội dung | Câu hỏi người tiếp nhận cần trả lời |
| --- | --- |
| Công việc và endpoints | Consumer phải làm gì, trên tài nguyên nào? |
| Host và organization | Request thực sự đi tới đâu? |
| Danh tính và cơ chế | User/service account nào, loại credential nào được client dùng? |
| Scopes/quyền/restrictions | Quyền nào có lý do, giới hạn nào đã được kiểm chứng? |
| Phân phối secret | Ai quản lý, consumer lấy ở đâu và nạp khi nào? |
| Bằng chứng | Probe nào và tác vụ nào đã chạy bằng đúng consumer? |
| Vòng đời | Hết hạn, đổi owner, thu hồi hoặc thay secret được xử lý thế nào? |
| Giới hạn kiểm chứng | Endpoint, loại resource hoặc consumer nào chưa được thử? |

Một luồng API sẵn sàng vận hành cần nhiều hơn một credential hợp lệ. Nhóm phải biết request tới đúng nơi, danh tính có quyền phù hợp và tác vụ thực tế chạy được trong môi trường sử dụng. Khi lỗi xảy ra, hồ sơ đó giúp phân biệt vấn đề xác thực, quyền và cấu hình client mà vẫn giữ được phạm vi truy cập có chủ đích.