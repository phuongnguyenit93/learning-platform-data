# Gửi metrics qua DogStatsD bằng UDP

Một ứng dụng có thể gửi counter, gauge hoặc quan sát độ trễ tới DogStatsD của Datadog Agent bằng những datagram nhỏ. Agent nhận, tổng hợp và chuyển tiếp dữ liệu tới Datadog. Ứng dụng không cần gọi API Datadog cho từng metric trong mô hình này.

UDP có chi phí giao tiếp thấp và không cần thiết lập một kết nối tin cậy cho mỗi lần gửi. Đổi lại, ứng dụng không nhận được xác nhận rằng metric đã đến Agent hoặc đã xuất hiện ở Datadog. Vì vậy, gửi thành công ở cấp socket chỉ là bước đầu của kiểm tra.

Bài học dựng một đích DogStatsD lab, gửi payload bằng PowerShell và xác nhận từng chặng. Trọng tâm là cú pháp đúng, địa chỉ đúng, tag hữu hạn và hiểu rõ giới hạn của UDP.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả đường ứng dụng tới DogStatsD và Agent tới Datadog.
- Đọc cấu trúc payload counter, gauge và histogram.
- Gửi một hoặc vài metric qua `UdpClient` trong PowerShell.
- Chọn host và port theo mô hình host hoặc container.
- Giải thích vì sao UDP send thành công chưa chứng minh tiếp nhận.
- Nhận diện lỗi protocol, parser, batching và sampling.
- Kiểm tra metric ở đúng organization, thời gian và tag.

Chuẩn bị một môi trường lab riêng, Docker Compose nếu dùng ví dụ container, organization cùng site đã xác định, API key được cấp và quyền xem metrics. Lab có thể phát sinh mức sử dụng custom metrics hoặc Agent theo phạm vi tổ chức.

Các giá trị trong ví dụ là dữ liệu thử. Không dùng key, thông tin người dùng hoặc tải production.

## 2. Đường dữ liệu gồm hai chặng khác nhau

```mermaid
flowchart LR
    A[Ứng dụng hoặc script lab] -->|UDP payload DogStatsD| B[DogStatsD trong Agent]
    B --> C[Tổng hợp và pipeline metrics]
    C -->|Chuyển tiếp theo cấu hình Agent| D[Datadog site / organization]
```

### Chặng ứng dụng tới Agent

Ứng dụng cần biết địa chỉ cùng cổng DogStatsD và gửi payload đúng định dạng. Trong mô hình này, ứng dụng không gửi API key trong datagram.

### Chặng Agent tới Datadog

Agent sử dụng site, API key và cấu hình chuyển tiếp tương ứng. Lỗi ở chặng này vẫn có thể xảy ra dù DogStatsD đã nhận gói UDP.

Không gửi DogStatsD UDP trực tiếp tới hostname API Datadog rồi kỳ vọng đó là cùng một endpoint. API và đầu vào DogStatsD của Agent có giao thức cùng mục đích khác nhau.

## 3. UDP cung cấp gì và không xác nhận điều gì?

Với UDP, mỗi lần gửi tạo một datagram. Không có xác nhận tiếp nhận ở cấp ứng dụng theo cơ chế DogStatsD UDP cơ bản.

Nếu `Send` trả số byte đã gửi, bạn biết dữ liệu đã được chuyển cho ngăn xếp mạng theo thao tác đó. Chưa biết:

- Agent có lắng nghe tại đích không.
- Datagram có bị mất hoặc bị chặn không.
- Payload có parse được không.
- Bộ thu nhận có vượt giới hạn hoặc bỏ dữ liệu không.
- Dữ liệu có tới Datadog không.

UDP cũng không cung cấp thứ tự và tính duy nhất như một luồng tin cậy. Dữ liệu có thể mất, đến khác thứ tự hoặc được lặp trong những điều kiện mạng liên quan.

### Chọn phạm vi sử dụng phù hợp

Metrics vận hành thường ưu tiên đường gửi nhẹ và chấp nhận những đặc tính của cơ chế thu thập đã chọn. Nếu nhu cầu đòi hỏi sổ ghi giao dịch đầy đủ, chính xác từng sự kiện, cần hệ thống ghi nhận có đảm bảo phù hợp thay vì mặc định UDP telemetry đáp ứng.

Đặt Agent gần ứng dụng và kiểm soát đường mạng giúp giảm các rủi ro vận hành, nhưng không biến UDP thành giao thức có ACK.

## 4. Cú pháp payload DogStatsD

Hình dạng thường gặp:

```text
<metric_name>:<value>|<type>|#<tag_1>,<tag_2>
```

Ví dụ:

```text
lab.udp.requests:1|c|#env:lab,service:udp-demo,route:checkout
lab.udp.queue_depth:7|g|#env:lab,service:udp-demo
lab.udp.duration_ms:150|h|#env:lab,service:udp-demo,route:checkout
```

| Phần | Ý nghĩa |
| --- | --- |
| `lab.udp.requests` | Tên metric |
| `1` | Giá trị, theo ngữ nghĩa của kiểu gửi |
| `c` | Counter: số lượng tăng thêm |
| `g` | Gauge: giá trị đo |
| `h` | Histogram: một quan sát để tổng hợp |
| `#env:lab,...` | Các tag của metric |

Một giá trị histogram 150 là một quan sát, không phải 150 request. Counter 1 nghĩa là tăng số sự kiện thêm một theo hợp đồng dữ liệu đang dùng.

### Chọn tag phục vụ câu hỏi vận hành

`env`, `service` và route chuẩn hóa giúp lọc hoặc phân nhóm. Tránh request ID, user ID, timestamp hoặc URL chứa mã giao dịch trong tag của mọi metric.

Số lượng tổ hợp tag ảnh hưởng tới danh mục chuỗi dữ liệu và mức sử dụng. Không thêm tag chỉ vì thông tin đang có sẵn trong đối tượng request.

## 5. Dựng DogStatsD lab chỉ truy cập từ host loopback

Tạo một thư mục lab riêng có `.env`, `.gitignore` và `compose.yaml`.

`.gitignore`:

```gitignore
.env
.env.*
```

`.env` mẫu:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=dogstatsd-udp-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

`DD_SITE` phải khớp organization thực tế. EU chỉ là ví dụ; với site khác, lấy giá trị được xác nhận tương ứng. Không đưa URL giao diện vào giá trị site.

API key cần được cấp qua cơ chế quản lý secret phù hợp. File `.env` cục bộ là dữ liệu nhạy cảm, không phải giải pháp quản lý bí mật hoàn chỉnh; bảo vệ quyền đọc và không chia sẻ nội dung.

`compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:dogstatsd-udp-lab purpose:training"
      DD_DOGSTATSD_PORT: "8125"
      DD_DOGSTATSD_NON_LOCAL_TRAFFIC: "true"
      DD_APM_ENABLED: "false"
      DD_LOGS_ENABLED: "false"
    ports:
      - "127.0.0.1:18125:8125/udp"
```

Cổng 18125 trên loopback host được ánh xạ tới UDP 8125 trong container. Chọn cổng host riêng giúp lab dễ nhận diện và giảm khả năng trùng một Agent đã có.

`/udp` là phần quan trọng của khai báo port. Publish một cổng TCP cùng số không tự tạo đường UDP.

`DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` cho phép DogStatsD nhận dữ liệu đi vào container qua mạng tương ứng. Phạm vi publish trên host trong ví dụ được giới hạn ở `127.0.0.1`.

Không cần Docker socket, filesystem host hoặc quyền `privileged` cho đường metrics lab này. Image tag là ví dụ; ghi lại phiên bản hoặc digest đã kiểm tra nếu cần tái hiện.

## 6. Khởi động và ghi nhận trạng thái trước khi gửi

Tại thư mục lab:

```powershell
docker compose -p dogstatsd-udp-lab config --quiet
docker compose -p dogstatsd-udp-lab up -d
docker compose -p dogstatsd-udp-lab ps
docker compose -p dogstatsd-udp-lab exec agent agent status
```

Dùng kiểm tra cấu hình ở chế độ không in nội dung đã nội suy để tránh làm lộ API key.

Xác nhận container không khởi động lại liên tục, đầu vào DogStatsD được bật và chưa có lỗi chuyển tiếp đang tiếp diễn. Section và tên trường trong status tùy phiên bản; tập trung vào ý nghĩa nhận gói, parse và chuyển tiếp.

Đừng dùng trạng thái container `running` làm bằng chứng toàn bộ đường metrics hoạt động. Đây chỉ là bước kiểm tra tiến trình và cấu hình ban đầu.

## 7. Gửi một counter bằng PowerShell

Ví dụ dùng `UdpClient` có sẵn trong .NET:

```powershell
$dogstatsdHost = '127.0.0.1'
$dogstatsdPort = 18125
$metricLine = 'lab.udp.requests:1|c|#env:lab,service:udp-demo,route:checkout'
$metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    $sentBytes = $udpClient.Send(
        $metricBytes,
        $metricBytes.Length,
        $dogstatsdHost,
        $dogstatsdPort
    )
    Write-Output ('Accepted by local UDP send: ' + $sentBytes + ' bytes')
}
finally {
    $udpClient.Dispose()
}
```

Thông báo chủ ý ghi “local UDP send”, không khẳng định Datadog đã nhận. Tiếp tục kiểm tra Agent và metric tại Datadog.

Script không chứa API key. Agent nhận key qua môi trường của chính nó để gửi dữ liệu ra ngoài.

### Vì sao không dùng Test-NetConnection để chứng minh UDP nhận?

Một phép thử TCP tới cùng số cổng không xác nhận đầu vào UDP. Tương tự, gửi bằng `curl` theo HTTP không kiểm tra đúng giao thức DogStatsD UDP.

Với UDP không có ACK, kiểm tra đáng tin cậy cần kết hợp trạng thái bộ thu nhận và kết quả dữ liệu đầu cuối.

## 8. Gửi một batch nhỏ bằng nhiều dòng

DogStatsD hỗ trợ nhiều dòng metric trong một datagram theo cú pháp phù hợp. Ví dụ:

```powershell
$metricLines = @(
    'lab.udp.requests:2|c|#env:lab,service:udp-demo,route:checkout'
    'lab.udp.queue_depth:7|g|#env:lab,service:udp-demo'
    'lab.udp.duration_ms:150|h|#env:lab,service:udp-demo,route:checkout'
)

$payload = $metricLines -join "`n"
$payloadBytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    [void]$udpClient.Send(
        $payloadBytes,
        $payloadBytes.Length,
        '127.0.0.1',
        18125
    )
}
finally {
    $udpClient.Dispose()
}
```

Trong ví dụ, mỗi dòng có tên, giá trị, kiểu và tag riêng. Dùng ký tự xuống dòng thật, không ghép chuỗi ký tự `\n` rồi mặc định parser sẽ hiểu như dấu phân cách.

Batching có thể giảm số datagram và chi phí gọi gửi. Tuy nhiên, một gói bị mất cũng có thể làm mất nhiều metric nằm trong gói đó.

### Giữ datagram nhỏ

Giới hạn payload chịu ảnh hưởng bởi bộ thu nhận, cấu hình và đường mạng. Gói quá lớn có thể bị bỏ hoặc cần phân mảnh, làm vận hành khó hơn.

Không đóng hàng chục nghìn dòng vào một gói chỉ vì UDP có một giới hạn lý thuyết lớn. Dùng batching có giới hạn của client được hỗ trợ và đo hành vi thực tế.

## 9. Chọn địa chỉ theo topology

| Nơi ứng dụng gửi | Đích phù hợp với mô hình ví dụ | Điều cần hiểu |
| --- | --- | --- |
| Script trên host lab | `127.0.0.1:18125` | Đi qua port UDP publish trên host |
| Container cùng mạng Compose với Agent | Tên service Agent và cổng trong container, như `agent:8125` | Không dùng cổng host như thể đó là cổng nội bộ bắt buộc |
| Ứng dụng và Agent cùng network namespace | Địa chỉ loopback cùng cổng được cấu hình | Cần xác nhận thật sự cùng phạm vi mạng |
| Agent ở node hoặc máy khác | Địa chỉ được triển khai cho trường hợp đó | Cần chính sách mạng và bảo vệ đường gửi phù hợp |

`agent` là tên service có thể được phân giải trong mạng Compose tương ứng, không phải một hostname có nghĩa trên mọi máy.

`localhost` trong container ứng dụng riêng thường trỏ về chính container đó. Nếu Agent ở container khác, cần dùng địa chỉ phù hợp với mạng chung hoặc cơ chế triển khai đã chọn.

Một số thư viện client đọc các biến như host hoặc port từ môi trường; cách hỗ trợ phụ thuộc thư viện. Script PowerShell ở bài này dùng các giá trị được gán tường minh trong script, không tự đọc biến của một client khác.

## 10. Xác nhận Agent nhận và parse dữ liệu

Sau khi gửi, xem lại:

```powershell
docker compose -p dogstatsd-udp-lab exec agent agent status
```

Cần phân biệt các dấu hiệu:

- Có hoạt động nhận datagram.
- Payload được parse thành metric.
- Không có lỗi hoặc giới hạn ảnh hưởng tới tập gửi thử.
- Pipeline chuyển tiếp không có lỗi đang tiếp diễn.

Nếu có bộ đếm, so sánh trong cùng tiến trình trước và sau. Tên trường và phạm vi bộ đếm phụ thuộc phiên bản. Một tổng số từ lúc Agent khởi động không tự cho biết đúng metric lab vừa gửi đã được nhận.

Nếu cần log Agent:

```powershell
docker compose -p dogstatsd-udp-lab logs --tail=100 agent
```

Kiểm tra và che thông tin nhạy cảm trước khi chia sẻ. Không in toàn bộ môi trường hoặc cấu hình đã render vì có secret.

Một datagram có thể tới nhưng payload sai kiểu hoặc sai định dạng. Tách câu hỏi nhận gói với câu hỏi tạo metric thành công.

## 11. Xác nhận metric tại Datadog

Mở đúng site và organization. Chọn khoảng thời gian bao phủ lúc gửi và tìm:

```text
lab.udp.requests
lab.udp.queue_depth
```

Với histogram, tìm các metric dẫn xuất từ:

```text
lab.udp.duration_ms
```

Tên và danh sách hậu tố thực tế phụ thuộc cấu hình histogram. Bạn có thể gặp các kết quả như `.avg`, `.max` hoặc `.count`.

Lọc theo:

```text
env:lab
service:udp-demo
```

Đối chiếu tag project nếu pipeline đã gắn theo cấu hình Agent. Không giả định mọi metadata của container tự xuất hiện trên metric tùy chỉnh; enrichment cần đúng cơ chế nhận diện nguồn.

### Đọc kiểu metric đúng

Counter DogStatsD có thể được chuẩn hóa thành rate tại Datadog. Một giá trị nhỏ hơn 1 trên biểu đồ không nhất thiết là mất sự kiện; nó có thể là số sự kiện mỗi giây trong cửa sổ.

Gauge queue depth biểu diễn giá trị được thu thập theo cơ chế gauge, không phải số phần tử mới trong cả khoảng.

Histogram duration nhận các quan sát. `.count` liên quan số quan sát theo mapping, không phải tổng mili giây.

Nếu cần đối chiếu tổng counter của phép thử, phải tính đúng khoảng, rollup, cách biểu diễn và những payload thực sự được nhận. Không kỳ vọng các gói luôn rơi vào cùng một cửa sổ flush.

## 12. Sampling không phải một cờ giảm giá trị tùy ý

Một payload counter có thể biểu diễn sample rate theo cú pháp được hỗ trợ:

```text
lab.udp.requests:1|c|@0.1|#env:lab,service:udp-demo
```

Trong luồng counter này, sample rate cho biết quá trình chọn mẫu đã được thực hiện ở phía gửi theo tỷ lệ tương ứng, để bộ thu nhận diễn giải và điều chỉnh số lượng theo cơ chế hỗ trợ.

Nếu bạn vẫn gửi mọi sự kiện nhưng gắn `@0.1`, dữ liệu có thể bị nhân lên theo giả định chọn mẫu và trở thành sai.

### Những điều cần giữ rõ

- Loại metric và client có hỗ trợ cách sampling đang dùng không?
- Ai thực hiện chọn mẫu?
- Kết quả là ước lượng hay số đầy đủ?
- Độ biến thiên ở lưu lượng thấp có ảnh hưởng cảnh báo không?

Sampling có thể giảm số lần gửi, nhưng không tự làm giảm số tổ hợp tag nếu bạn vẫn tạo các tag có giá trị không giới hạn. Không dùng request ID rồi kỳ vọng sample rate giải quyết toàn bộ cardinality.

Với lần thu thập đầu tiên, dùng một tập nhỏ không sampling thường dễ kiểm chứng hơn.

## 13. Tích hợp vào ứng dụng thật

Script raw UDP giúp hiểu giao thức. Khi tích hợp lâu dài, client được hỗ trợ có thể cung cấp batching, quản lý socket và các lựa chọn vận hành phù hợp.

Cần thiết kế sao cho đường telemetry có ngân sách tài nguyên rõ ràng. Việc gửi quan sát không nên vô tình giữ request nghiệp vụ quá lâu vì DNS, hàng đợi nội bộ hoặc cách xử lý lỗi.

Đồng thời, không được bỏ mọi lỗi telemetry mà không có cách nhận biết. Theo dõi tình trạng client hoặc Agent phù hợp với mô hình để biết khi nào khả năng quan sát bị suy giảm.

Giữ ổn định:

```text
Tên metric và đơn vị.
Ngữ nghĩa kiểu gửi.
Danh sách tag được phép.
Đích Agent theo môi trường.
Giới hạn batching và sampling nếu có.
```

Nếu nhiều client cùng gửi một tên metric nhưng khác ngữ nghĩa hoặc kiểu, dữ liệu sẽ khó diễn giải. Quản lý hợp đồng metric cùng mã ứng dụng.

## 14. Khoanh vùng lỗi thường gặp

| Hiện tượng | Kiểm tra tiếp theo |
| --- | --- |
| Send không báo lỗi nhưng không có metric | Đầu vào UDP, địa chỉ, port, parse và pipeline gửi |
| Agent ở container không nhận gói | Có publish `/udp`, cổng host đúng và đầu vào nhận non-local đúng không? |
| Container ứng dụng gửi tới localhost | Có đang trỏ về chính container ứng dụng thay vì Agent không? |
| Có gói nhận nhưng parser lỗi | Dấu `:`, `|`, type, số và ký tự xuống dòng đúng không? |
| Metrics bình thường nhưng thiếu một histogram | Tìm metric dẫn xuất và kiểm tra cấu hình tổng hợp |
| Counter có giá trị khác số request mong đợi | Đơn vị rate/count, cửa sổ, sampling và độ đầy đủ của UDP |
| Đổi biến host không có tác dụng | Client hoặc tiến trình thực tế đọc cấu hình nào? |
| Agent nhận nhưng Datadog trống | Site, API key, chuyển tiếp, organization, thời gian và tag |
| Mức sử dụng tăng nhanh | Tag động, nhiều metric dẫn xuất hoặc nguồn gửi trùng |

Không gửi secret tới hostname chưa xác nhận, không mở cổng DogStatsD rộng để thử và không dùng một phép kiểm tra TCP thay bằng chứng UDP đầu cuối.

## 15. Tiêu chí hoàn thành và dọn lab

Hoàn thành khi có đủ:

- Một payload counter và batch nhỏ đã được gửi với địa chỉ đúng.
- Có bằng chứng Agent nhận và xử lý trong khoảng kiểm tra.
- Tìm được metric tại organization đích với tag lab.
- Giải thích được counter/rate, gauge và histogram dẫn xuất.
- Chỉ ra được giới hạn không có ACK và nguy cơ mất dữ liệu của UDP.

Ghi phiên bản Agent image, khoảng thời gian cùng truy vấn dùng để xác nhận; không ghi API key.

Dừng project từ đúng thư mục lab:

```powershell
docker compose -p dogstatsd-udp-lab down
```

Dữ liệu đã gửi lên Datadog tiếp tục chịu chính sách lưu giữ của organization. Quản lý key lab và file secret theo quy trình khi không còn sử dụng.

## 16. Bài tập thực hành tư duy

Một ứng dụng trong container gửi tới `127.0.0.1:18125`. Agent ở container khác cùng mạng, có cổng host publish `127.0.0.1:18125:8125/udp`. Lệnh gửi không báo lỗi nhưng Datadog không có metric.

Hãy trả lời:

1. Vì sao địa chỉ dùng cho script host chưa chắc đúng cho container ứng dụng?
2. Đích nào cần được xem xét khi hai container cùng mạng?
3. Cần bằng chứng gì ở Agent để phân biệt gói chưa tới và payload sai?
4. Vì sao một lệnh test TCP cùng cổng không giải quyết câu hỏi?
5. Nếu Agent đã nhận nhưng không có dữ liệu tại Datadog, cần kiểm tra chặng nào?

Tiếp theo, ứng dụng gửi mọi request nhưng thêm `@0.1` để giảm tải:

6. Giả định nào của sample rate đang bị vi phạm?
7. Vì sao tag request ID vẫn có thể tạo cardinality cao?
8. Bạn sẽ sửa phép thử để kiểm chứng số liệu bằng một tập nhỏ ra sao?

Bài làm đạt yêu cầu khi tách topology, protocol, parse, chuyển tiếp và ngữ nghĩa số liệu; không coi `Send` thành công là kiểm tra hoàn tất.

## 17. Tự kiểm tra

1. Hai chặng chính trong đường DogStatsD qua Agent là gì?
2. Vì sao ứng dụng không cần API key trong payload UDP của mô hình này?
3. Kết quả số byte gửi xác nhận được điều gì và chưa xác nhận được điều gì?
4. Counter, gauge và histogram hiểu trường value khác nhau như thế nào?
5. Vì sao phải khai báo `/udp` khi publish cổng Docker?
6. Batching giúp và đánh đổi điều gì?
7. Sample rate cần khớp hoạt động chọn mẫu nào?
8. Vì sao counter trong giao diện có thể mang đơn vị mỗi giây?
9. Những bằng chứng nào giúp xác nhận metric đi hết đường tới Datadog?

Hãy trả lời bằng một payload cụ thể và từng chặng dữ liệu. Cách tiếp cận này giúp bạn gửi custom metrics nhẹ, có kiểm chứng và giữ rõ những giới hạn của phương thức truyền UDP.
