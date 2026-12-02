# Cấu hình API key, DD_SITE và biến môi trường

Một cấu hình Agent có thể trông đúng trong file nhưng tiến trình đang chạy lại sử dụng giá trị khác. Bạn đặt `DD_SITE` trong PowerShell, nhưng Agent là một Windows service không nhận môi trường của phiên đó. Bạn đổi secret trong hệ thống triển khai, nhưng container cũ vẫn giữ giá trị khi được tạo. Những khác biệt này khiến việc kết nối Datadog khó hiểu nếu chỉ kiểm tra một dòng cấu hình.

Bài học tập trung vào ba câu hỏi: **Agent dùng API key nào, gửi tới site nào và nhận các giá trị đó từ đâu?** Đây là nền tảng để thu thập metrics, logs và APM traces vào đúng organization trước khi xây dashboard, cảnh báo hoặc điều tra sự cố.

Mọi key và tên secret trong ví dụ đều là placeholder. Không đưa key thật vào repository, tài liệu, log hoặc đoạn lệnh được chia sẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giá trị cấu hình với nguồn cung cấp cấu hình.
- Ánh xạ các trường Agent thường gặp sang biến môi trường tương ứng.
- Cấu hình API key và `DD_SITE` đúng mục đích.
- Giải thích phạm vi của biến môi trường trong shell, service và container.
- Nhận diện trường hợp biến môi trường ghi đè file cấu hình.
- Kiểm tra cấu hình có hiệu lực mà không làm lộ secret.
- Thay key hoặc site theo một quy trình có kiểm chứng.

Bạn nên biết biến môi trường là dữ liệu được cung cấp cho tiến trình và có thể được tiến trình con kế thừa. Bài học không yêu cầu chạy Agent hoặc gửi dữ liệu thật.

## 2. Ba nhóm giá trị cần phân biệt

| Nhóm | Ví dụ | Vai trò |
| --- | --- | --- |
| Xác thực | API key | Cho phép Agent sử dụng luồng gửi dữ liệu tương ứng của organization |
| Đích kết nối | Site hoặc endpoint được cấu hình | Chọn nơi dữ liệu được chuyển tới |
| Ngữ cảnh dữ liệu | Môi trường, tag, tên host theo thiết kế | Mô tả và phân nhóm dữ liệu sau khi thu thập |

Ba nhóm cần nhất quán nhưng không thay thế nhau. `env:production` không chuyển dữ liệu sang organization production. `DD_SITE` không cấp quyền sử dụng organization. API key đúng cũng không khắc phục một endpoint sai hoặc một proxy không cho kết nối.

### API key khác application key

API key gắn với organization và thường được dùng trong luồng Agent gửi telemetry. Application key phục vụ các thao tác API yêu cầu loại key đó; không điền application key vào `DD_API_KEY` chỉ vì cả hai đều là chuỗi bí mật.

Client token cho các luồng client được hỗ trợ cũng không phải API key của Agent.

## 3. Các nguồn cấu hình thường gặp

Agent có thể nhận cấu hình từ file, biến môi trường và cơ chế triển khai hoặc quản lý cấu hình liên quan. Với các tùy chọn Agent hỗ trợ ánh xạ qua biến môi trường, biến môi trường được dùng để ghi đè giá trị file theo cơ chế cấu hình tương ứng.

Điều cần kiểm tra là **cấu hình có hiệu lực của đúng tiến trình**, không phải chỉ là file mà bạn vừa sửa.

```text
Giá trị mong muốn trong thiết kế
        ↓
Nguồn cấu hình: file / secret / biến triển khai
        ↓
Cơ chế cung cấp cho service hoặc container
        ↓
Môi trường và file mà tiến trình thực sự đọc
        ↓
Cấu hình có hiệu lực
        ↓
Luồng gửi dữ liệu thực tế
```

### Ví dụ về ghi đè

File đang có:

```yaml
site: datadoghq.com
```

Nhưng tiến trình nhận:

```text
DD_SITE=datadoghq.eu
```

Nếu tiến trình Agent sử dụng biến môi trường này theo cấu hình được hỗ trợ, giá trị site có hiệu lực sẽ theo biến môi trường, không theo dòng file mà bạn đang nhìn.

Ví dụ chỉ minh họa cơ chế ưu tiên, không đề xuất cấu hình mâu thuẫn. Trong vận hành, nên có nguồn cấu hình chính rõ ràng và tránh để giá trị dư thừa khiến người xử lý khó xác định đích.

Không suy ra rằng mọi tham số ở mọi thành phần đều có một biến môi trường bằng cách đổi tên máy móc. Kiểm tra ánh xạ của đúng tham số và thành phần.

## 4. Ánh xạ một số giá trị thường gặp

| Trường trong cấu hình Agent | Biến môi trường thường dùng | Ý nghĩa |
| --- | --- | --- |
| `api_key` | `DD_API_KEY` | API key của organization cho luồng Agent |
| `site` | `DD_SITE` | Site Datadog đích |
| `env` | `DD_ENV` | Ngữ cảnh môi trường theo cấu hình Agent |
| `tags` | `DD_TAGS` | Các tag chung được cấu hình cho Agent |
| `apm_config.enabled` | `DD_APM_ENABLED` | Bật hoặc tắt phần APM theo cấu hình hỗ trợ |
| `logs_enabled` | `DD_LOGS_ENABLED` | Bật hoặc tắt pipeline logs theo cấu hình hỗ trợ |

Đây là một tập ví dụ, không phải danh sách đầy đủ. Cách cấu hình các giá trị lồng nhau, danh sách hoặc tùy chọn sản phẩm có thể khác; hãy theo định dạng mà tùy chọn đó hỗ trợ.

Bật APM không tự instrument ứng dụng. Bật logs không tự xác định mọi nguồn log. Các biến trên chỉ giải quyết một phần cấu hình tương ứng.

### `DD_ENV`, `DD_SERVICE`, `DD_VERSION` không nên được hiểu là một lần đặt cho mọi nơi

Bộ ngữ cảnh `env`, `service`, `version` rất hữu ích khi kết nối tín hiệu. Tuy nhiên, ứng dụng có instrumentation, Agent và SDK client có thể nhận cấu hình ở các tiến trình khác nhau.

Đặt biến cho Agent không tự chèn biến đó vào mọi ứng dụng đang chạy trên máy. Cần cấu hình các thành phần liên quan theo cơ chế hỗ trợ của chúng để có ngữ cảnh nhất quán.

## 5. Cấu hình API key

API key phải thuộc organization đích. Khi có nhiều organization, ghi nhận nguồn secret và người phụ trách để tránh dùng nhầm một key vẫn hợp lệ nhưng thuộc phạm vi khác.

Một đoạn YAML thể hiện tên trường:

```yaml
# Chỉ minh họa cú pháp; không thay placeholder bằng key thật trong mã nguồn.
api_key: '<api-key-cua-organization-dich>'
```

Trong triển khai, giá trị cần được cung cấp qua cơ chế quản lý secret được phê duyệt. Có thể dùng `DD_API_KEY` để truyền giá trị cho tiến trình hoặc sử dụng cơ chế quản lý bí mật mà Agent và môi trường triển khai hỗ trợ.

### Không mặc định YAML tự nội suy biến shell

Đoạn sau không phải một quy tắc nội suy chung của YAML:

```yaml
api_key: '${DD_API_KEY}'
```

Nếu không có cơ chế triển khai hoặc cơ chế cấu hình hỗ trợ việc thay thế, giá trị có thể vẫn là chuỗi ký tự `${DD_API_KEY}`. Việc đặt biến trong shell không tự làm mọi file YAML tham chiếu biến đó.

Cần biết công cụ nào chịu trách nhiệm nội suy và nội suy diễn ra vào lúc nào. Nội suy của Docker Compose, template triển khai và cách Agent đọc cấu hình là các bước khác nhau.

### Nhận diện secret bằng tham chiếu

Thay vì sao chép key vào báo cáo, ghi tên tham chiếu, chẳng hạn:

```text
observability/staging/datadog/agent-api-key
```

Tên này giúp xác định nguồn quản trị. Nó không phải giá trị key và không đủ để chứng minh tiến trình đã nhận secret đúng; vẫn cần kiểm tra luồng cung cấp và kết quả sử dụng.

## 6. Cấu hình DD_SITE

`DD_SITE` nhận tên site, không phải URL giao diện đầy đủ.

```text
Ví dụ site US1: datadoghq.com
Ví dụ site EU:  datadoghq.eu
```

Các ví dụ trên không liệt kê toàn bộ site. Chọn giá trị theo site của organization thực tế và hướng dẫn cho triển khai tương ứng.

Không dùng những dạng sau để thay thế tên site trong một tùy chọn yêu cầu `DD_SITE`:

```text
https://app.datadoghq.eu
https://api.datadoghq.eu
production
```

URL giao diện, API base URL và tên môi trường đều có mục đích khác.

### Đừng chọn site theo vị trí của máy ứng dụng

Ứng dụng chạy ở một vùng cloud không tự suy ra organization Datadog thuộc site nào. Cần xác nhận organization và site đã được tổ chức lựa chọn.

### Kiểm tra endpoint ghi đè

Một số luồng có tùy chọn URL hoặc endpoint riêng. Nếu một endpoint đã được ghi đè trực tiếp, đổi `DD_SITE` chưa chắc thay đổi đích của mọi luồng.

Khi metrics đi đúng nơi nhưng logs hoặc traces không đi đúng nơi, kiểm tra cấu hình riêng của từng pipeline. Không coi một giá trị `DD_SITE` đúng trong một file là bằng chứng đủ cho toàn bộ triển khai.

## 7. Ví dụ file cấu hình không chứa key thật

Đoạn dưới minh họa các giá trị không phải secret; giả định API key sẽ được cung cấp riêng cho tiến trình qua cơ chế triển khai.

```yaml
# Đoạn minh họa, không phải toàn bộ cấu hình triển khai.
site: datadoghq.eu
env: staging

tags:
  - team:commerce
  - application:store
```

Nếu tiến trình cũng nhận `DD_SITE`, `DD_ENV` hoặc `DD_TAGS`, cần biết chúng có ghi đè cấu hình file hay không và giá trị cuối cùng là gì. Không để cùng một thông tin được quản lý ở nhiều nơi mà không có quy ước.

Tag nên có giá trị ổn định và phục vụ phân nhóm. Không gắn mật khẩu, token, dữ liệu cá nhân hoặc định danh từng request vào tag chung của Agent. Tag chung có thể được gắn rộng lên dữ liệu và làm tăng số tổ hợp nếu lựa chọn không phù hợp.

## 8. Biến môi trường trong một phiên shell

### PowerShell

Ví dụ đặt các giá trị không bí mật cho phiên hiện tại:

```powershell
$env:DD_SITE = 'datadoghq.eu'
$env:DD_ENV = 'staging'
$env:DD_TAGS = 'team:commerce application:store'
```

Ví dụ chỉ kiểm tra sự hiện diện của API key mà không in giá trị:

```powershell
[pscustomobject]@{
    ApiKeyProvided = -not [string]::IsNullOrWhiteSpace($env:DD_API_KEY)
    Site = $env:DD_SITE
    Environment = $env:DD_ENV
}
```

Kết quả chỉ mô tả môi trường của tiến trình PowerShell hiện tại. Nó không chứng minh Windows service, container hoặc ứng dụng ở nơi khác nhận cùng giá trị.

### Shell trên Linux

Ví dụ tương tự:

```bash
export DD_SITE='datadoghq.eu'
export DD_ENV='staging'
export DD_TAGS='team:commerce application:store'
```

Một tiến trình được tạo từ shell này có thể kế thừa môi trường theo cơ chế hệ điều hành và cách khởi chạy. Công cụ chuyển quyền hoặc quản lý service có thể xử lý môi trường khác. Không giả định chạy một lệnh qua `sudo` sẽ giữ mọi biến, cũng không mở rộng việc truyền toàn bộ môi trường chỉ để tránh tìm nguồn cấu hình đúng.

### Điều cần tránh khi debug

Không chia sẻ toàn bộ kết quả liệt kê biến môi trường nếu trong đó có secret. Các lệnh in toàn bộ môi trường hoặc cấu hình container có thể làm lộ API key.

Ưu tiên kiểm tra từng trường an toàn, kiểm tra có giá trị hay không và tham chiếu nguồn secret. Việc chỉ biết một biến tồn tại vẫn chưa xác nhận đó là key đúng.

## 9. Service không nhận biến từ mọi shell

Agent chạy dưới dạng service thường được quản lý bởi hệ thống quản lý dịch vụ. Nó không nhận lại môi trường từ một cửa sổ shell tùy ý sau khi đã chạy.

### Trên Linux

Nếu Agent do service manager khởi chạy, biến cần được cung cấp bằng cơ chế cấu hình service hoặc triển khai phù hợp. Sau khi thay cấu hình, có thể cần các bước đọc lại và khởi động theo cơ chế quản lý dịch vụ.

Không chỉ `export DD_API_KEY` trong terminal rồi kết luận service đã dùng key đó. Cần kiểm tra nguồn cấu hình mà service manager thực sự cung cấp cho tiến trình.

### Trên Windows

Đặt `$env:DD_SITE` trong PowerShell không tự sửa môi trường của Windows service đang chạy. Việc restart service cũng không có nghĩa service sẽ lấy biến riêng của cửa sổ PowerShell đó.

Cần cấu hình qua cơ chế mà triển khai service hỗ trợ, rồi kiểm tra tiến trình sau khi thay đổi. Không mặc định đưa secret vào phạm vi môi trường toàn máy khi chưa đánh giá quyền đọc và cơ chế quản lý phù hợp.

### Thay đổi cần kiểm tra sau khi áp dụng

Một tiến trình có thể tiếp tục dùng cấu hình đã đọc khi khởi động. Khi thay API key hoặc site, xác định rõ có cần reload, restart hoặc triển khai lại không. Thao tác đó có thể tạo khoảng gián đoạn thu thập, nên cần được quản lý theo quy trình vận hành.

## 10. Truyền biến cho container

Container nhận cấu hình môi trường tại thời điểm được tạo theo cách triển khai. Môi trường của host không tự trở thành môi trường của container.

Ví dụ đoạn Docker Compose minh họa cách cung cấp biến:

```yaml
services:
  datadog-agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_image_da_duoc_phe_duyet}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key_qua_co_che_secret}'
      DD_SITE: 'datadoghq.eu'
      DD_ENV: 'staging'
      DD_TAGS: 'team:commerce application:store'
```

Đây chỉ là ví dụ truyền cấu hình, chưa phải triển khai thu thập host hoàn chỉnh. Những phần như quyền, volume, mạng và tính năng cần dùng phải được thiết kế theo môi trường.

Trong ví dụ, Docker Compose chịu trách nhiệm xử lý biểu thức `${...}` trước khi tạo container. Điều đó khác với việc Agent tự nội suy một file YAML tùy ý.

### Container cũ có thể giữ giá trị cũ

Sửa biến của shell host hoặc nguồn cấu hình không tự làm container đang chạy đổi môi trường. Một thao tác restart container cũng có thể vẫn dùng cấu hình môi trường đã gắn với container cũ.

Cần dùng quy trình cập nhật hoặc tạo lại workload phù hợp, rồi xác nhận cấu hình mới và kết quả dữ liệu. Không chỉ nhìn file Compose đã sửa.

### Ví dụ fragment Kubernetes

```yaml
env:
  - name: DD_API_KEY
    valueFrom:
      secretKeyRef:
        name: datadog-agent-credentials
        key: api-key
  - name: DD_SITE
    value: datadoghq.eu
  - name: DD_ENV
    value: staging
```

Đây là fragment minh họa cho phần môi trường của container, không phải manifest Agent hoàn chỉnh. Secret phải tồn tại và được quản trị quyền phù hợp; tham chiếu một Secret không tự chứng minh toàn bộ vòng đời bí mật đã an toàn.

Khi giá trị secret thay đổi, biến môi trường của một tiến trình đã chạy không tự cập nhật. Cần hiểu cách workload nhận thay đổi và triển khai lại khi cơ chế sử dụng yêu cầu.

## 11. Kiểm tra cấu hình có hiệu lực

Một kiểm tra đầy đủ đi qua ba tầng:

| Tầng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Nguồn | File, secret hoặc biến triển khai có đúng không? | Tham chiếu cấu hình, giá trị không bí mật và lịch sử thay đổi |
| Tiến trình | Agent đang chạy có nhận cấu hình đó không? | Trạng thái, cấu hình có hiệu lực và log đã che secret |
| Kết quả | Dữ liệu có vào đúng nơi không? | Dữ liệu mẫu đúng organization, site, thời gian và tag |

Một số triển khai Linux hỗ trợ các lệnh xem trạng thái và cấu hình integration như:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

Cách gọi lệnh và nơi xem kết quả khác theo nền tảng hoặc mô hình container. Không chia sẻ nguyên output trước khi kiểm tra thông tin nhạy cảm.

Các lệnh này không phải phép kiểm tra tự động cho mọi khía cạnh cấu hình. Cần đọc kết quả theo câu hỏi đang đặt: Agent có dùng đích mong muốn không, check có chạy không, pipeline có lỗi gửi không và dữ liệu có xuất hiện ở organization đích không?

### Xác thực thành công chưa đủ

Một key hợp lệ nhưng thuộc organization khác có thể vẫn không đáp ứng mục tiêu của dự án. Một kiểm tra HTTP từ shell cũng không chứng minh service Agent có cùng mạng, proxy hoặc môi trường.

Bằng chứng cuối cùng cần gắn với chính thành phần đang vận hành và dữ liệu của nguồn cần thu thập.

## 12. Quy trình thay API key hoặc site

### Khi thay API key

1. Xác định nguồn secret và những thành phần đang dùng key cũ.
2. Chuẩn bị key thay thế ở đúng organization theo quyền được giao.
3. Cập nhật cơ chế cấp secret và áp dụng tới các workload liên quan.
4. Xác nhận tiến trình nhận cấu hình mới, gửi được dữ liệu và không tạo khoảng trống bất thường.
5. Thu hồi key cũ theo điều kiện chuyển đổi hoặc quy trình ứng phó nếu key bị lộ.
6. Cập nhật thông tin quản trị và xử lý các nơi còn tham chiếu cũ.

Không ghi key cũ hoặc mới vào log để so sánh. Nếu cần nhận diện, dùng tham chiếu quản trị an toàn và bằng chứng về nguồn cấp.

### Khi thay site

Thay site có thể đồng nghĩa thay đích organization và các điều kiện liên quan, không chỉ là sửa một chuỗi. Cần kiểm tra API key, endpoint ghi đè, luồng logs, traces, quyền truy cập và cấu hình ở đích.

Dữ liệu lịch sử không tự chuyển chỉ vì Agent gửi dữ liệu mới sang site khác. Dashboard, monitor và tự động hóa cũng cần được đánh giá theo kế hoạch chuyển đổi.

Không dùng việc đổi site để thử sửa lỗi chưa được khoanh vùng. Trước hết, xác nhận tổ chức muốn dữ liệu đi đâu.

## 13. Bảng khoanh vùng lỗi

| Hiện tượng | Nguyên nhân cần xem xét | Bước kiểm tra tiếp |
| --- | --- | --- |
| Sửa file nhưng đích không đổi | Biến môi trường hoặc endpoint riêng đang ghi đè | Nguồn cấu hình và giá trị có hiệu lực |
| Shell có `DD_API_KEY` nhưng service báo thiếu | Service không nhận môi trường shell | Cơ chế cấp biến cho service |
| Secret đã đổi nhưng Agent vẫn lỗi | Tiến trình chưa nhận thay đổi hoặc secret tham chiếu sai | Workload đã cập nhật chưa, tham chiếu và cấu hình thực tế |
| Giá trị site có `https://app...` | Nhầm URL giao diện với tên site | Giá trị `DD_SITE` theo site của organization |
| Metrics tới nơi nhưng logs không có | Pipeline logs có cấu hình riêng hoặc chưa được bật đúng | Nguồn log, quyền đọc, endpoint và bộ lọc |
| Key được chấp nhận nhưng dữ liệu không ở organization mong muốn | Dùng nhầm secret của organization khác | Nguồn cấp key và nơi dữ liệu thực sự xuất hiện |
| Container vẫn dùng giá trị cũ sau restart | Container giữ môi trường lúc được tạo | Cách cập nhật hoặc tạo lại workload |
| Có lỗi mạng dù cấu hình key đúng | Proxy, DNS, TLS, firewall hoặc endpoint | Đường kết nối của chính tiến trình Agent |

Giữ xác thực TLS và tránh gửi secret tới hostname chưa được xác nhận. Không giải quyết lỗi cấu hình bằng cách in toàn bộ môi trường hoặc thử key trên nhiều site tùy ý.

## 14. Bài tập thực hành tư duy

Một Agent chạy trong container có file cấu hình ghi site US1. Cấu hình container truyền `DD_SITE=datadoghq.eu`. Người vận hành đổi biến trong PowerShell trên host sang US1 rồi restart container cũ. Dữ liệu vẫn không xuất hiện ở organization US1 đang xem.

Hãy trả lời:

1. Trước thay đổi, site nào có khả năng là giá trị có hiệu lực và vì sao?
2. Biến trong PowerShell có tự đi vào container cũ không?
3. Vì sao restart container chưa chắc lấy giá trị mới từ host?
4. Ngoài site, cần kiểm tra gì về API key và organization?
5. Cần cập nhật cấu hình ở đâu để có một nguồn rõ ràng?
6. Bạn sẽ thu thập bằng chứng gì mà không in API key?
7. Khi triển khai sửa, dấu hiệu nào xác nhận dữ liệu đã đi vào đúng nơi?

Bài làm đạt yêu cầu khi tách được file, môi trường host, môi trường container và cấu hình tiến trình; đồng thời xác nhận organization của key thay vì chỉ thay `DD_SITE`.

## 15. Tự kiểm tra

1. API key, site và tag môi trường giải quyết ba vấn đề khác nhau nào?
2. Khi nào biến môi trường có thể làm việc sửa file không có tác dụng mong muốn?
3. Vì sao `${DD_API_KEY}` trong một file YAML không tự đảm bảo nội suy?
4. `DD_SITE` cần tên site hay URL giao diện?
5. Khác biệt giữa đặt biến trong shell và cấu hình biến cho service là gì?
6. Thay secret có tự cập nhật mọi tiến trình hoặc container đang chạy không?
7. Vì sao cần kiểm tra cả nguồn, tiến trình và dữ liệu thực nhận?
8. Những thông tin nào có thể dùng để debug mà không làm lộ key?

Hãy mô tả cấu hình có hiệu lực của một tiến trình cụ thể. Cách lập luận này giúp tìm đúng nơi cần sửa và giữ đường thu thập Datadog nhất quán qua các môi trường.
