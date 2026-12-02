# Quản lý API key, scoped application key và client token

Một Datadog Agent gửi metrics, một script đọc dashboard và một trình duyệt gửi RUM events cần những loại credential khác nhau. Dùng chung một khóa cho tất cả làm khó xác định nơi sử dụng, cấp quyền và thay thế khi cần. Đưa khóa backend vào bundle JavaScript còn làm credential xuất hiện trong môi trường người dùng có thể đọc.

Quản lý khóa bao gồm chọn đúng loại, xác định owner, cấp quyền phù hợp, lưu và phân phối đúng chỗ, kiểm tra tác vụ rồi xoay/thu hồi có theo dõi. Mục tiêu là giữ đường thu thập và điều tra hoạt động, đồng thời giới hạn tác động khi một credential bị dùng ngoài dự kiến.

Bài học dùng ba thành phần minh họa: Agent của `checkout-api`, job `dashboard-auditor` chỉ đọc một dashboard và ứng dụng `shop-web` gửi RUM. Tên khóa và đường secret bên dưới là thiết kế ví dụ, không chứa giá trị khóa thật và không yêu cầu tạo khóa trong tài khoản để đọc bài.

## 1. Chọn đúng loại credential theo công việc

| Loại | Công việc điển hình trong bài | Nơi sử dụng phù hợp |
| --- | --- | --- |
| API key | Agent hoặc công cụ gửi telemetry theo API yêu cầu | Backend, Agent, CI hoặc môi trường được kiểm soát |
| Application key có scope | Job gọi API đọc/quản lý tài nguyên theo quyền được cấp | Backend hoặc automation được kiểm soát |
| Client token | Browser/mobile gửi dữ liệu qua SDK hỗ trợ | Ứng dụng phía người dùng |

Datadog dùng API key cho reporting access; nhiều API truy cập dữ liệu còn cần application key theo cơ chế cặp khóa. Cần xem yêu cầu của endpoint cụ thể, không suy ra mọi API chỉ cần một khóa chỉ vì Agent gửi được dữ liệu. [API Authentication](https://docs.datadoghq.com/api/latest/authentication/).

API key thuộc organization. Tách credential và hồ sơ theo organization/site thực tế; một tên khóa có chữ `prod` không phải bằng chứng nó thuộc đúng organization production. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

### Lưu ý về lựa chọn cho integration mới

Tài liệu Datadog hiện có Personal Access Token và Service Access Token cho API access: chúng dùng độc lập, có scopes và có các lựa chọn thời hạn khác application key. Khi thiết kế integration mới, kiểm tra khuyến nghị và khả năng của công cụ hiện dùng; bài này tập trung quản lý API key, application key và client token trong những luồng cần chúng. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/), [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/).

Không đổi một deployment đang hoạt động sang loại token mới bằng cách thay chuỗi bất kỳ vào mọi trường cấu hình. Cần xác nhận client/endpoint hỗ trợ cơ chế đó và có phép kiểm tra riêng trước khi chuyển.

## 2. Phân biệt xác thực và quyền thao tác

Hai câu hỏi cần kiểm tra độc lập:

- **Credential có hợp lệ không?** Nó có được hệ thống nhận diện trong organization/site đích không?
- **Tác vụ có được phép không?** Danh tính và scope có cho phép endpoint, hành động cùng tài nguyên cần dùng không?

Một API key hợp lệ không chứng minh application key có quyền đọc logs hoặc sửa monitor. Một application key có scope đọc dashboard cũng không chứng minh nó đọc được mọi loại dữ liệu khác mà dashboard sử dụng.

```mermaid
flowchart LR
    A["Consumer: Agent / job / SDK"] --> B["Đúng loại credential"]
    B --> C["Đúng organization và site"]
    C --> D["Credential hợp lệ"]
    D --> E["Đủ quyền cho endpoint/tài nguyên"]
    E --> F["Tác vụ thực tế hoạt động"]
```

Sơ đồ là trình tự xác minh, không mô tả một cơ chế phân quyền mới. Cần đọc response và yêu cầu API cụ thể ở mỗi bước.

### Không đồng nhất ingestion với quyền quản trị

Agent thường cần credential cho gửi telemetry, không cần nhận thêm application key chỉ để có cảm giác cấu hình đầy đủ. Ngược lại, một job quản lý dashboard/monitor có thể cần quyền API tương ứng; API key dùng cho ingestion không tự cấp quyền đó.

Khi ghi hồ sơ, tránh nhãn “Datadog token” chung chung. Dùng loại credential, mục đích và consumer rõ ràng để người vận hành không đặt nhầm client token vào vị trí API key hoặc để khóa quản trị vào browser.

## 3. Thiết kế scopes cho application key

Bắt đầu từ danh sách thao tác công cụ thực sự cần làm, không bắt đầu từ quyền của người tạo khóa. Với `dashboard-auditor`, yêu cầu minh họa là đọc định nghĩa một dashboard đã biết, đối chiếu nó với cấu hình kỳ vọng và xuất một báo cáo nội bộ.

| Yêu cầu của job | Quyền cần xem xét | Không phát sinh từ yêu cầu này |
| --- | --- | --- |
| Đọc định nghĩa dashboard | Quyền đọc dashboard của endpoint | Sửa/xóa dashboard |
| Ghi báo cáo về kết quả kiểm tra | Quyền với nơi lưu báo cáo tương ứng | Quản trị user Datadog |
| Chạy theo lịch | Danh tính automation ổn định | Dùng application key cá nhân của quản trị viên |

Endpoint `GET /api/v1/dashboard/{dashboard_id}` yêu cầu `dashboards_read`. Dùng tài liệu endpoint để lập danh sách quyền thay vì đoán từ tên sản phẩm. [Get a dashboard](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

Với application key theo scope, Datadog chỉ cấp các scopes được chọn; owner cũng phải có quyền cần thiết để ủy quyền. Các scope names phân biệt hoa/thường. Đổi role của owner không tự đổi danh sách scopes đã cấu hình, nên cần rà soát khóa riêng khi thay quyền. [Application key scopes](https://docs.datadoghq.com/account_management/api-app-keys/#scopes).

### 3.1. Kiểm tra scope đã được lưu, không chỉ màn hình lựa chọn

Quy trình thiết kế có thể là:

1. Liệt kê endpoint và hành động mà công cụ dùng.
2. Chọn đúng owner và xác nhận quyền của owner.
3. Tạo hoặc chỉnh application key với tập scopes có chủ đích.
4. Đọc lại cấu hình đã lưu và đối chiếu danh sách dự kiến.
5. Chạy một tác vụ đọc có phạm vi kiểm soát được.
6. Ghi quyền không cần thiết đã loại khỏi thiết kế.

Không mặc định application key mới là read-only. Nếu chưa chọn scoping rõ ràng, phải kiểm tra quyền hiệu lực trước khi đưa cho job. Cũng không dùng danh sách scopes trống như một cách tự suy ra “deny all”; cần xác minh hành vi của cơ chế tạo khóa đang sử dụng.

### 3.2. Scope không thay cho mọi ranh giới dữ liệu

`dashboards_read` mô tả khả năng thao tác, không phải một điều kiện như `service:checkout-api` trong query. Không coi đặt tên khóa `checkout-prod-read` hoặc thêm filter trong code là rào phân quyền độc lập.

Nếu có yêu cầu giới hạn tài nguyên hoặc dữ liệu, cần kiểm tra RBAC và cơ chế hạn chế của sản phẩm/tài nguyên tương ứng. Lưu scope cùng owner và các giới hạn đã xác minh; đừng hứa “khóa chỉ đọc một service” khi bằng chứng chỉ là job đang chủ động query một service.

### 3.3. Khi công cụ báo thiếu quyền

Trước khi thêm nhiều scopes, kiểm tra endpoint thật, HTTP method, organization/site và danh tính sở hữu. Một client có thể gọi thêm endpoint để khám phá tài nguyên hoặc kiểm tra cấu hình; cần biết đó là yêu cầu thật hay phần tính năng không dùng.

Nếu cần thêm một quyền, ghi endpoint tạo ra nhu cầu và kiểm tra lại tác vụ. Không chuyển sang khóa của Admin chỉ để hết 403 rồi để cấu hình đó tồn tại lâu dài. Kết quả “job chạy” chưa chứng minh quyền đã vừa đủ.

## 4. Chọn owner phù hợp cho automation

Application key gắn với một user hoặc service account. Với job chạy lâu dài của nhóm, danh tính service account giúp tách vòng đời automation khỏi một cá nhân.

Datadog mô tả service account là tài khoản không tương tác có thể sở hữu application keys. Khóa cá nhân ngừng hoạt động khi tài khoản đó bị vô hiệu hóa; service account tránh phụ thuộc trực tiếp vào việc một nhân viên rời nhóm. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

Một cấu trúc minh họa:

```text
Service account: svc-dashboard-auditor
Mục đích: đọc cấu hình dashboard để kiểm tra nội bộ
Owner vận hành: platform-observability
Application key: dashboard-auditor-read
Scope dự kiến: dashboards_read
Consumer: một scheduled job đã xác định
Secret reference: đường tham chiếu trong secret manager của tổ chức
```

Tên và owner trong ví dụ là hồ sơ quản lý, không phải câu lệnh tạo tài khoản. Service account vẫn cần role/quyền được chọn; tạo tài khoản không đồng nghĩa mọi khóa của nó tự được giới hạn đúng.

Nếu dùng personal application key cho một thử nghiệm ngắn, ghi rõ consumer, mục đích và điều kiện thu hồi. Không biến thử nghiệm đó thành hệ thống dùng chung mà không cập nhật owner, hồ sơ và đường phân phối.

## 5. Lập hồ sơ khóa mà không sao chép secret

Hồ sơ quản lý dùng để trả lời ai chịu trách nhiệm, nơi nào đang dùng và có thể thu hồi lúc nào. Nó không phải kho lưu giá trị khóa.

| Trường hồ sơ | Ví dụ minh họa | Tác dụng vận hành |
| --- | --- | --- |
| Loại và tên | Application key / `dashboard-auditor-read` | Chọn đúng cách kiểm tra |
| ID hoặc định danh quản lý | ID lấy từ giao diện quản lý được phép xem | Đối chiếu mà không đưa secret vào ticket |
| Organization và site | Organization đã xác nhận, site thực tế | Tránh gửi nhầm đích |
| Owner danh tính | `svc-dashboard-auditor` | Biết vòng đời và quyền liên quan |
| Owner vận hành | Nhóm platform-observability | Có người xử lý khi job lỗi |
| Consumer | Job, namespace hoặc nhóm Agent đã biết | Đánh giá tác động khi thay khóa |
| Scopes đã lưu | `dashboards_read` | Đối chiếu với yêu cầu endpoint |
| Tham chiếu secret | Đường dẫn và version trong secret manager | Tìm đúng bản được phân phối |
| Lần xác minh | Thời điểm, loại phép thử, kết quả | Có bằng chứng sử dụng thực tế |
| Kế hoạch thay thế | Lịch, người phụ trách, điều kiện kết thúc | Tránh giữ khóa không còn mục đích |

Không ghi toàn bộ key vào mô tả dashboard, log triển khai, ticket hay bảng này. Nếu cần trao đổi về một credential, dùng ID, tên quản lý và version của secret. Tham chiếu secret cũng cần được phân phối phù hợp với cách tổ chức quản lý hạ tầng.

### Tách theo ranh giới có thể quản lý

Chọn nhóm consumer sao cho có thể biết ai bị ảnh hưởng khi thu hồi: chẳng hạn Agent của một nhóm hạ tầng và job kiểm tra dashboard dùng các hồ sơ khác nhau. Không nhất thiết tạo khóa cho mọi tiến trình; cũng không gom tất cả vào một khóa vì thao tác ban đầu nhanh hơn.

Tách khóa là một quyết định về truy vết và vòng đời. Đặt tên theo `env` không tự tạo ranh giới quyền trong Datadog. Hãy xác minh organization và cơ chế quyền thay vì dùng quy ước tên như bằng chứng cô lập.

Một trường “lần dùng cuối” nếu có chỉ là một tín hiệu. Job chạy hàng tháng, máy dự phòng hoặc pipeline ít được kích hoạt có thể chưa xuất hiện trong cửa sổ quan sát. Trước khi thu hồi, đối chiếu cấu hình đã triển khai và danh sách consumer, không chỉ nhìn lưu lượng gần đây.

## 6. Lưu và phân phối khóa backend

API key và application key phải đi qua cơ chế quản lý secret của hệ thống. Luồng nên có danh tính workload lấy secret được cấp, đường truyền phù hợp và giới hạn quyền đọc secret theo consumer.

```mermaid
flowchart LR
    A["Secret manager"] -->|"Workload được cấp quyền lấy"| B["Agent / job backend"]
    B -->|"Request phù hợp loại credential"| C["Datadog site đã xác nhận"]
    D["Hồ sơ quản lý: ID, owner, consumer"] -. "Tham chiếu version" .-> A
```

Hồ sơ không chứa giá trị secret. Một người đọc hồ sơ không vì thế được quyền lấy khóa từ secret manager.

### 6.1. Secret cần được lưu ngay trong quy trình tạo

Với application key của service account, Datadog chỉ cho thấy giá trị tại thời điểm tạo. Nếu làm mất, phải tạo khóa thay thế theo quy trình phù hợp. Chuẩn bị sẵn nơi lưu và quyền truy cập trước khi bấm tạo, rồi xác nhận secret đã được lưu thành công. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

Không dùng clipboard hoặc chat nhóm như kho trung chuyển lâu dài. Người tạo khóa cần kết thúc thao tác với một hồ sơ có owner, secret reference và consumer dự kiến; tạo xong nhưng chưa biết nơi lưu không phải một bước triển khai hoàn tất.

### 6.2. Tham chiếu secret trong cấu hình Agent

Datadog Agent hỗ trợ lấy secret qua backend đã cấu hình, với cú pháp tham chiếu `ENC[<secret_id>]`. Ví dụ dưới đây chỉ minh họa trường tham chiếu; nó chưa phải một cấu hình Agent có thể chạy độc lập. Cần chọn backend, quyền workload và cách viết secret ID đúng với backend/phiên bản Agent đang dùng. [Agent Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

```yaml
# Trích đoạn minh họa; phải cấu hình secret backend tương ứng trước.
api_key: ENC[<secret_id_theo_backend_da_chon>]
```

Chuỗi `ENC[...]` không có nghĩa tự mã hóa một API key đã gõ vào file. Nó yêu cầu cơ chế giải quyết secret hoạt động; consumer không có quyền lấy secret vẫn sẽ thất bại.

Với job CI, secret store của CI là một lựa chọn phân phối, nhưng cần giới hạn workflow/job nào được đọc. Thay giá trị trong secret store cũng chưa chứng minh tiến trình đang chạy đã nạp bản mới; hãy kiểm tra cách inject, thời điểm khởi động và hành vi reload của consumer.

### 6.3. Tránh làm lộ khi chẩn đoán

Các ví dụ kiểm tra trong bài đọc secret từ biến môi trường đã được cấp sẵn. Đây là giao diện cho đoạn script minh họa, không phải lời khuyên lưu khóa cố định trong profile shell.

- Không hardcode khóa vào repository, image container hoặc file cấu hình được chia sẻ.
- Không truyền khóa trong URL; dùng header theo tài liệu API.
- Không in toàn bộ môi trường, request headers hay đối tượng cấu hình HTTP để tìm lỗi.
- Không bật HTTP tracing rồi đưa nguyên output vào ticket có nhiều người đọc.
- Không dựa hoàn toàn vào tính năng che secret của CI: giá trị biến đổi hoặc công cụ khác có thể xuất theo cách cơ chế che không nhận diện.

Nếu cần gửi bằng chứng, chỉ giữ loại phép thử, mã HTTP, thời điểm, consumer, site và định danh quản lý đã được phép chia sẻ. Kiểm tra nội dung lỗi trước khi đính kèm vì log của client có thể kèm thông tin ngoài dự kiến.

## 7. Kiểm tra hợp lệ rồi kiểm tra tác vụ thật

Một quy trình triển khai nên có hai tầng: xác thực credential và chạy tác vụ tối thiểu cần thiết. Kết quả tầng trước không thay được tầng sau.

### 7.1. Kiểm tra riêng API key

`GET /api/v1/validate` kiểm tra API key. Khi thành công, response có `valid: true`; đây không phải phép kiểm tra application key hoặc các scopes của nó. [Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Ví dụ PowerShell dưới đây dành cho một môi trường đã được cấp secret an toàn. Nó không tạo hoặc sửa tài nguyên Datadog. `DD_SITE` phải là site đúng của organization, chẳng hạn `datadoghq.com` hoặc `datadoghq.eu`, không phải URL trang dashboard.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_SITE) -or
    [string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'Thiếu site hoặc API key trong môi trường được cấp.'
}

# DD_SITE do cấu hình triển khai đáng tin cậy cung cấp.
$baseUri = 'https://api.' + $env:DD_SITE
$validation = Invoke-RestMethod `
    -Method Get `
    -Uri ($baseUri + '/api/v1/validate') `
    -Headers @{ 'DD-API-KEY' = $env:DD_API_KEY } `
    -ErrorAction Stop

if ($validation.valid -ne $true) {
    throw 'API key chưa được xác minh hợp lệ.'
}
'API_KEY_VALIDATION=PASS'
```

Chỉ chạy script với site đã xác nhận trong cấu hình kiểm soát được: script đang gửi credential tới host xây từ giá trị đó. Không nhận tùy ý `DD_SITE` từ input bên ngoài hoặc thay host để thử kết nối.

Không suy từ một lần validate thành công rằng Agent đã gửi metrics. Sau xác thực còn có cấu hình thu thập, mạng, queue và đường ingestion cần kiểm tra bằng dữ liệu thực tế.

### 7.2. Kiểm tra cặp API key và application key

Datadog có `GET /api/v2/validate_keys` để kiểm tra hai khóa được dùng cho request. Với cơ chế cặp khóa, gửi đúng các headers theo tài liệu xác thực; response thành công là `status: ok`. Đó là phép thử xác thực nhẹ, không chứng minh quyền thực hiện mọi API. [Validate API and application keys](https://docs.datadoghq.com/api/latest/key-management/validate-api-and-application-keys/), [API Authentication](https://docs.datadoghq.com/api/latest/authentication/).

Nếu đang chuyển sang PAT hoặc SAT, kiểm tra riêng cơ chế bearer token tương ứng; không trộn lẫn kết quả của các loại credential trong hồ sơ kiểm tra.

### 7.3. Thực hiện phép đọc cần thiết cho job

Với `dashboard-auditor`, bằng chứng quan trọng là đọc đúng dashboard dự kiến. Đoạn sau sử dụng cơ chế cặp khóa và giả định `DD_SITE`, `DD_API_KEY`, `DD_APP_KEY`, `DD_DASHBOARD_ID` đã được cấp trong môi trường chạy. `DD_APP_KEY` là tên biến trong ví dụ này.

```powershell
foreach ($value in @(
    $env:DD_SITE, $env:DD_API_KEY,
    $env:DD_APP_KEY, $env:DD_DASHBOARD_ID
)) {
    if ([string]::IsNullOrWhiteSpace($value)) {
        throw 'Thiếu cấu hình cho phép thử đọc dashboard.'
    }
}

$baseUri = 'https://api.' + $env:DD_SITE
$dashboardId = [uri]::EscapeDataString($env:DD_DASHBOARD_ID)
$dashboard = Invoke-RestMethod `
    -Method Get `
    -Uri ($baseUri + '/api/v1/dashboard/' + $dashboardId) `
    -Headers @{
        'DD-API-KEY' = $env:DD_API_KEY
        'DD-APPLICATION-KEY' = $env:DD_APP_KEY
    } `
    -ErrorAction Stop

if ($dashboard.id -ne $env:DD_DASHBOARD_ID) {
    throw 'Kết quả không khớp dashboard cần kiểm tra.'
}
'DASHBOARD_READ=PASS'
```

Đoạn code chỉ xuất kết quả phép thử. Không xuất cả response chứa cấu hình dashboard lên log CI khi báo cáo chỉ cần biết phép đọc thành công.

Phép đọc thành công cùng danh sách scopes đã lưu là hai bằng chứng bổ sung cho nhau. Nếu cần xác minh một hành động bị chặn, chọn bài thử trong môi trường riêng, trên tài nguyên dùng cho thử nghiệm và theo quy trình được phép. Không gọi DELETE trên dashboard production để chứng minh khóa không có quyền xóa.

## 8. Quản lý client token trong ứng dụng phía người dùng

Client token phục vụ đường gửi dữ liệu của SDK hỗ trợ. Với Browser RUM, token xuất hiện ở phía client và người dùng có thể đọc được. Nó không cấp khả năng đọc dữ liệu Datadog như khóa backend; vẫn phải quản lý để tránh bị dùng gửi dữ liệu ngoài dự kiến. Datadog khuyến nghị xoay token và có các lựa chọn lọc bot hoặc authenticated proxy theo nhu cầu. [RUM Data Security — Client token](https://docs.datadoghq.com/data_security/real_user_monitoring/#client-token).

Đừng giải quyết việc token xuất hiện trong bundle bằng cách thay nó bằng API key hoặc application key. Hai loại khóa backend cần được giữ trong môi trường kiểm soát; SDK phải nhận loại credential mà sản phẩm hỗ trợ.

### 8.1. Gắn token với hồ sơ ứng dụng và bản phát hành

Với `shop-web`, hồ sơ có thể ghi:

```text
Consumer: Browser RUM của shop-web
Loại credential: client token
Organization/site: giá trị đã xác nhận
Owner vận hành: nhóm web-platform
Cấu hình sử dụng: cấu hình SDK của bản phát hành web
Bằng chứng nhận dữ liệu: phiên thử nghiệm được đánh dấu trong môi trường thử
Kế hoạch thay thế: cập nhật cấu hình, triển khai, xác minh, thu hồi bản cũ
```

Hồ sơ cần biết token đã đi vào những bản phát hành nào và còn những thiết bị/bản bundle nào có thể dùng bản cũ. Mục đích là tránh thu hồi xong mới phát hiện một client chưa được cập nhật.

Token chỉ là một phần của cấu hình SDK. Nếu RUM không hiện dữ liệu, cần kiểm tra cả cấu hình ứng dụng, site, SDK đã khởi tạo, kết nối và cách tìm đúng phiên/time range. Đừng kết luận ngay token sai khi dữ liệu đang ở một filter hoặc khoảng thời gian khác.

### 8.2. Công khai không có nghĩa bỏ vòng đời

Một token gửi dữ liệu bị dùng ngoài dự kiến có thể tạo dữ liệu nhiễu và tăng khối lượng thu thập. Theo dõi những biến động như nguồn phát bất thường, lượng sự kiện tăng, dịch vụ/ứng dụng lạ hoặc phiên không khớp với lưu lượng sản phẩm. Đây là tín hiệu để điều tra, không đủ một mình để quy kết token bị lạm dụng.

Không giả định client token tự khóa theo domain chỉ vì nó được đặt trong một ứng dụng. Nếu cần kiểm soát nguồn gửi chặt hơn, đánh giá cơ chế sản phẩm hỗ trợ và kiến trúc proxy phù hợp; phải kiểm tra bằng request thực tế trong môi trường thử.

Token mới trong một bản deploy web không làm mọi tab đang mở chuyển sang bản mới. Cache, CDN, phiên kéo dài và ứng dụng mobile chưa nâng cấp có thể tiếp tục dùng cấu hình trước đó. Kế hoạch chuyển đổi phải xác định cách xử lý những consumer này, cửa sổ quan sát và thời điểm kết thúc hỗ trợ bản cũ.

## 9. Xoay khóa theo một cuộc chuyển đổi có bằng chứng

Xoay khóa là chuyển consumer sang credential mới và kết thúc quyền sử dụng credential cũ. Nếu chỉ tạo thêm một khóa rồi để cả hai tồn tại vô thời hạn, số credential cần quản lý tăng lên mà vòng đời cũ chưa kết thúc.

Dưới đây là quy trình vận hành đề xuất cho thay định kỳ hoặc thay theo thay đổi owner. Nó cần được điều chỉnh theo cách phân phối secret và đặc điểm consumer của hệ thống.

| Giai đoạn | Hành động | Bằng chứng để chuyển bước |
| --- | --- | --- |
| Chuẩn bị | Kiểm kê consumer, owner, quyền và cách reload | Biết nơi cần cập nhật và người xử lý |
| Tạo bản mới | Chọn loại, owner và scopes cần thiết | Cấu hình mới khớp thiết kế |
| Lưu và kiểm tra | Lưu secret/version, validate và thử tác vụ | Credential mới được nhận và tác vụ chạy |
| Triển khai thử | Chuyển một consumer có thể quan sát được | Consumer thực sự nạp bản mới |
| Chuyển toàn bộ | Cập nhật các consumer còn lại | Danh sách triển khai có kết quả từng nơi |
| Thu hồi bản cũ | Kết thúc quyền của credential cũ | Trạng thái thu hồi được xác nhận |
| Quan sát sau thu hồi | Theo dõi job lỗi hoặc telemetry gián đoạn | Phát hiện và xử lý phụ thuộc còn sót |

### 9.1. Ví dụ với dashboard-auditor

Giả sử job chạy mỗi ngày. Tạo một application key mới có owner và scope đã xác định, lưu thành secret version mới, rồi chạy phép đọc dashboard bằng credential mới trong môi trường kiểm soát được.

Tiếp theo chuyển cấu hình job sang version mới và quan sát một lần chạy có bằng chứng của chính job đó. Ghi tên deployment/job, thời điểm, version secret và kết quả. Không ghi secret vào output để chứng minh đã đổi.

Một phép thử thủ công thành công trên máy người vận hành không chứng minh scheduler đã nhận bản mới. Kiểm tra tiến trình thực sự chạy, cấu hình được resolve và lịch chạy; chờ phù hợp với chu kỳ consumer thay vì chọn một thời gian chờ tùy ý.

Chỉ thu hồi khóa cũ sau khi hoàn tất điều kiện chuyển đổi đã đặt ra. Sau đó theo dõi lỗi xác thực ở consumer dự kiến và các job khác có thể còn tham chiếu cũ. Nếu phát hiện consumer bỏ sót, cấp bản mới đúng quy trình và cập nhật lại danh sách phụ thuộc.

### 9.2. Ví dụ với nhóm Agent

Với một nhóm Agent, tạo API key mới và đưa vào đường phân phối secret đã chọn. Chuyển một nhóm nhỏ trước, xác nhận nó nạp cấu hình mới và vẫn gửi dữ liệu mong đợi. Sau đó triển khai tiếp theo phạm vi được kiểm soát.

Bằng chứng bao gồm cả rollout và tín hiệu ở Datadog: host/consumer dự kiến, khoảng thời gian sau thay đổi và các metrics/logs cần thiết. Không xem biểu đồ tổng toàn hệ thống còn dữ liệu là đủ, vì một phần Agent ngừng gửi có thể bị che bởi phần còn lại.

Nếu consumer cache secret hoặc chỉ đọc lúc khởi động, phải dùng cách reload/restart được hỗ trợ. Đổi version trong kho secret mà không đổi trạng thái consumer chưa hoàn tất chuyển đổi.

### 9.3. Không dùng khóa cũ bị lộ làm phương án khôi phục

Trong thay định kỳ, phương án khôi phục có thể là sửa cách phân phối bản mới hoặc đưa consumer về cấu hình hoạt động theo kế hoạch đã thống nhất. Khi nghi bị lộ, ưu tiên chặn việc tiếp tục sử dụng credential đó và triển khai credential sạch; đưa lại khóa đã lộ vào sử dụng không giải quyết sự cố.

Trước khi thu hồi cần hiểu hành vi của đúng loại credential và công cụ đang dùng. Đừng xem thao tác thu hồi là thử nghiệm có thể undo tùy ý; nhất là với application key, cần có đường cấp và phân phối khóa thay thế. [Revoke keys](https://docs.datadoghq.com/account_management/api-app-keys/#revoke-keys).

## 10. Thu hồi khi thay người, đổi nhiệm vụ hoặc có sự cố

Offboarding không kết thúc bằng việc vô hiệu hóa user. Datadog nêu API keys và client tokens có thể tiếp tục tồn tại sau khi người tạo bị vô hiệu hóa; cần kiểm kê và xử lý chúng theo vòng đời riêng. [Remove keys or client tokens](https://docs.datadoghq.com/account_management/api-app-keys/#remove-api-keys-or-client-tokens).

Khi một người rời nhóm hoặc đổi vai trò, đối chiếu những credential họ tạo/quản lý, automation đang sử dụng và owner mới. Với application key của automation, xác minh cả danh tính owner, quyền/scopes và đường secret; chuyển trách nhiệm trong tài liệu thôi chưa làm consumer đổi danh tính.

### Khi nghi secret backend đã lộ

Một trình tự xử lý đề xuất:

1. Xác định loại credential, ID, organization/site và các consumer liên quan. Không dán giá trị khóa vào kênh xử lý sự cố.
2. Đánh giá khả năng lạm dụng và tác động của việc thu hồi tới các đường thu thập/job đang chạy.
3. Cấp và phân phối credential thay thế theo điều kiện xử lý sự cố; thu hồi credential bị ảnh hưởng theo mức khẩn cấp đã xác định.
4. Tìm nơi làm lộ: repository, lịch sử build, artifact, log, cấu hình máy hoặc hệ thống chia sẻ. Xóa một chuỗi ở vị trí hiện tại không tự thu hồi những bản đã bị sao chép.
5. Kiểm tra những hành động hoặc dữ liệu bất thường trong phạm vi credential có thể tác động. Giữ bằng chứng dưới dạng ID, thời gian và sự kiện đã được xử lý phù hợp.
6. Xác nhận consumer hoạt động bằng credential mới và kết thúc hồ sơ cũ trong inventory.

Với client token xuất hiện trong JavaScript theo thiết kế, chỉ nhìn thấy token chưa phải bằng chứng rò rỉ khóa backend. Xử lý theo dấu hiệu lạm dụng đường gửi dữ liệu và vòng đời token, đồng thời xác minh không có API key/application key bị đưa nhầm vào client.

### Giảm quyền quản lý credential

Quyền dùng một credential và quyền tạo/xem/quản lý credential là hai nhu cầu khác nhau. Hãy kiểm tra role của người quản lý khóa, service account và quyền đọc secret store. Không cấp quyền quản lý tất cả khóa chỉ vì một job cần gọi một endpoint đọc.

Tài liệu RBAC của Datadog liệt kê quyền quản lý keys/tokens và các quyền sản phẩm. Dùng chúng để thiết kế vai trò thực tế thay vì xem mọi thao tác quản lý khóa là mặc định cho mọi người. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/).

## 11. Chẩn đoán lỗi theo lớp

| Hiện tượng | Kiểm tra tiếp | Hành động chưa có đủ cơ sở |
| --- | --- | --- |
| API key validate thất bại | Site, organization, secret/version được nạp, trạng thái khóa, response | Tạo application key quyền rộng |
| Cặp khóa validate được nhưng GET dashboard bị 403 | Scope endpoint, owner, quyền/tài nguyên liên quan, method thật | Kết luận tất cả credential đều hỏng |
| Một job chạy được, scheduler lỗi | Danh tính workload, secret injection, môi trường và version | Sao chép khóa của người chạy thủ công |
| Job đọc dashboard được nhưng phép đọc logs lỗi | Endpoint logs cần quyền nào và job có thực sự cần gọi không | Thêm mọi scope đọc dữ liệu |
| Agent không còn gửi sau chuyển khóa | Rollout, nạp secret, mạng và tín hiệu của từng nhóm host | Khẳng định khóa đúng vì dashboard tổng vẫn có dữ liệu |
| RUM giảm sau đổi client token | Bản SDK/cấu hình, site, bản phát hành, client cũ và bộ lọc tìm kiếm | Đặt API key vào SDK browser |
| Credential cũ vẫn thấy trong cấu hình | Consumer đã nạp bản mới chưa, hồ sơ chuyển đổi còn nơi nào | Thu hồi tiếp hàng loạt khi chưa biết tác động |
| Request trả 429 | Giới hạn request, lịch gọi và chính sách retry | Đổi sang khóa quyền cao hơn |

401/403 là dấu hiệu cần đọc thêm ngữ cảnh, không phải quy tắc một-một “401 luôn do API key, 403 luôn do scope”. Phân biệt request validate với request thao tác tài nguyên và giữ response đã được làm sạch nếu cần điều tra.

Khi một thay đổi vừa được thực hiện, dùng retry có giới hạn theo cơ chế client và tài liệu API, ghi thời điểm cùng kết quả. Không lặp vô hạn, không liên tục tạo thêm khóa và không bỏ qua lỗi chỉ vì một phép thử khác đã thành công.

## 12. Bài thực hành trong môi trường riêng

Bài thực hành dùng một dashboard thử nghiệm, một consumer thử và credential do người có quyền cấp. Không cần thử quyền ghi/xóa trên tài nguyên đang vận hành.

### Bước 1 — Lập yêu cầu

Ghi rõ: job chỉ đọc định nghĩa dashboard đã biết, không cần sửa dashboard, quản trị user hay truy vấn mọi sản phẩm. Chọn owner automation và lập inventory cho cặp credential cần dùng theo cơ chế API của công cụ.

### Bước 2 — Cấu hình và kiểm tra

Xác nhận organization/site, lưu secret trong cơ chế phân phối của môi trường thử và đọc lại scopes đã lưu. Chạy phép validate phù hợp, sau đó chạy phép đọc dashboard cần thiết.

Bằng chứng đạt là đúng consumer đọc được đúng tài nguyên và có hồ sơ quyền phù hợp. Chỉ có response validate thành công thì chưa đạt yêu cầu tác vụ.

### Bước 3 — Thực hiện một lần chuyển đổi

Tạo credential thay thế cho consumer thử, lưu version mới, chạy phép thử rồi chuyển consumer. Ghi nhận lần chạy thực tế dùng cấu hình mới. Thu hồi bản cũ theo kế hoạch và xác minh consumer vẫn hoạt động.

Nếu một lần chạy còn dùng version cũ, xử lý cấu hình/reload rồi thử lại; không đánh dấu hoàn tất chỉ vì đã cập nhật giao diện secret store.

### Bước 4 — Diễn tập với client token

Vẽ đường từ cấu hình Browser RUM tới bản bundle và trình duyệt đang mở. Liệt kê nơi cấu hình token mới phải đi qua và client nào có thể còn dùng bản cũ. Đặt điều kiện xác minh dữ liệu và thu hồi cho tình huống này, không áp dụng nguyên lịch chuyển đổi của scheduled job backend.

### Bước 5 — Bàn giao hồ sơ

Hồ sơ cuối bài gồm loại credential, owner, site/organization, consumer, scopes đã xác nhận, secret reference, bằng chứng tác vụ và trạng thái khóa cũ. Không chứa giá trị khóa.

Người tiếp nhận cần trả lời được bốn câu hỏi: consumer nào còn phụ thuộc vào credential này, ai được quyền thay nó, làm sao xác minh bản mới hoạt động và khi nào có thể thu hồi bản cũ. Khi những câu hỏi đó có bằng chứng cụ thể, nhóm vận hành mới có thể thay khóa mà không dựa vào trí nhớ của người đã tạo.