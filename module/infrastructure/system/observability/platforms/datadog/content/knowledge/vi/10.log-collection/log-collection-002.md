# Bật log collection và cấu hình nguồn tệp

Datadog Agent có thể đang gửi CPU metrics nhưng chưa đọc log ứng dụng. Để thu thập từ tệp, cần bật pipeline logs, khai báo đúng nguồn và bảo đảm tài khoản chạy Agent đọc được tệp trong môi trường của nó.

Bài học giải thích hai lớp cấu hình đó và dựng một lab file log nhỏ. Bạn sẽ tạo một bản ghi có dấu mốc, xác nhận Agent đọc được và tìm dữ liệu trong organization đích. Mục tiêu là kiểm tra đường thu thập trước khi mở rộng parsing, liên kết APM traces, dashboard hoặc cảnh báo.

Các đường dẫn, service và bản ghi là dữ liệu lab. Không dùng log production hoặc thông tin người dùng thật để thử cấu hình lần đầu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bật log collection với khai báo nguồn file.
- Viết cấu hình `type`, `path`, `service`, `source` và `tags` đúng phạm vi.
- Giải thích vì sao Agent phải nhìn thấy và có quyền đọc đường dẫn.
- Dựng nguồn file trong một volume được mount chỉ đọc cho Agent.
- Kiểm tra bằng bản ghi mới thay vì mặc định mọi lịch sử sẽ được gửi.
- Nhận diện vấn đề wildcard, rotation, multiline và nguồn chồng chéo.
- Xác nhận dữ liệu đầu cuối và kiểm soát khối lượng thu thập.

Chuẩn bị môi trường lab riêng, Agent được cấu hình đúng site và API key, quyền xem logs cùng phạm vi sử dụng sản phẩm phù hợp. Thu thập logs có thể phát sinh mức sử dụng theo organization.

## 2. Hai lớp cấu hình cần có

### Lớp 1: bật pipeline logs

Trong cấu hình Agent trên host, bạn có thể gặp:

```yaml
logs_enabled: true
```

Với triển khai dùng biến môi trường được hỗ trợ:

```text
DD_LOGS_ENABLED=true
```

Cần cung cấp giá trị cho đúng tiến trình Agent. Đặt biến trong một terminal không tự sửa môi trường của service hoặc container đã chạy.

Nếu cấu hình được quản lý ở nhiều nơi, kiểm tra nguồn và giá trị có hiệu lực. Không chỉ nhìn file vừa sửa rồi coi Agent đã nhận thay đổi.

### Lớp 2: khai báo nguồn

Ví dụ một nguồn file:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: python
    tags:
      - env:staging
      - team:commerce
```

Bật pipeline không tự xác định mọi file cần đọc. Có nguồn nhưng pipeline chưa bật cũng chưa đủ để dữ liệu đi hết đường.

## 3. Ý nghĩa các trường nguồn file

| Trường | Vai trò | Điều cần kiểm tra |
| --- | --- | --- |
| `type: file` | Chọn cơ chế đọc tệp | Nguồn thực sự là file mà Agent có thể truy cập |
| `path` | Đường dẫn hoặc mẫu được hỗ trợ | Có ý nghĩa trong filesystem của Agent |
| `service` | Danh tính dịch vụ phát log | Thống nhất với quy ước dịch vụ và các tín hiệu liên quan |
| `source` | Kiểu hoặc nguồn công nghệ của log theo thiết kế | Phù hợp với pipeline xử lý nếu có |
| `tags` | Ngữ cảnh bổ sung | Tập giá trị ổn định, không chứa secret hoặc ID từng request |

`source` không phải đường dẫn file và không đồng nghĩa `service`. Một dịch vụ có thể viết log bằng Python, Java hoặc một nguồn định dạng riêng.

Gắn `source` có thể giúp dùng cơ chế xử lý theo integration phù hợp, nhưng không tự bảo đảm mọi trường tùy chỉnh đã được parse đúng. Thu thập thành công và xử lý nội dung là hai bước cần kiểm chứng.

### Ví dụ đường dẫn Windows

```yaml
logs:
  - type: file
    path: 'C:\logs\checkout\app.log'
    service: checkout-api
    source: custom-checkout
    tags:
      - env:staging
```

Dấu nháy đơn trong ví dụ giữ cách biểu diễn backslash của đường dẫn YAML. Cần xác nhận đường dẫn thật và tài khoản service có quyền đọc trên máy đó.

Không lấy đường dẫn trên Windows host rồi dùng nguyên làm path bên trong một container Linux.

## 4. Quyền đọc gồm cả file và đường đi tới file

Agent phải có quyền phù hợp để truy cập thư mục và đọc tệp. Người vận hành mở được file bằng tài khoản quản trị chưa chứng minh tài khoản chạy Agent đọc được.

Cần kiểm tra:

- Agent thực sự chạy dưới danh tính nào?
- Các thư mục cha có cho phép truy cập theo cơ chế hệ điều hành không?
- File có quyền đọc phù hợp không?
- Có chính sách bảo vệ hoặc cơ chế mount nào ảnh hưởng không?
- File mới sau rotation có giữ quyền phù hợp không?

Trên một triển khai Linux có tài khoản Agent tương ứng, một kiểm tra có thể có hình dạng:

```bash
sudo -u dd-agent test -r /var/log/checkout/app.log
```

Tên tài khoản và quyền chạy lệnh phải khớp triển khai thực tế. Một kiểm tra quyền đọc không thay thế việc xác nhận Agent đã cấu hình và tail đúng nguồn.

Không mở quyền cho mọi người hoặc chạy toàn bộ Agent với quyền rộng chỉ để vượt lỗi chưa được hiểu. Cấp đúng phạm vi cần thiết cho nguồn đã chọn.

## 5. Đường dẫn trong container phải nhìn từ Agent

Giả sử ứng dụng viết ở host:

```text
./lab-logs/app.log
```

Agent container nhận thư mục qua mount:

```text
./lab-logs → /var/log/file-log-lab
```

Khi đó nguồn Agent phải dùng:

```text
/var/log/file-log-lab/app.log
```

Đường `./lab-logs/app.log` ở host và đường bên trong container là hai cách nhìn cùng dữ liệu, không phải hai path có thể thay thế tùy ý.

### Mount thư mục giúp quan sát vòng đời file

Ứng dụng có thể tạo file mới khi rotation. Mount một thư mục phù hợp giúp Agent nhìn thấy các file trong phạm vi đó theo cơ chế nền tảng.

Chỉ mount một file cụ thể có thể có hành vi khác khi file được thay thế bằng inode hoặc đối tượng mới. Cần thử rotation theo mô hình thực tế, đặc biệt giữa host và container.

Mount chỉ đọc giới hạn Agent ghi vào nguồn trong lab. Ứng dụng hoặc host vẫn cần quyền tạo và ghi file theo thiết kế.

## 6. Dựng lab nguồn file nhỏ

Tạo thư mục riêng:

```text
file-log-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ lab-logs/
│  └─ app.log
└─ agent-conf/
   └─ file-lab.d/
      └─ conf.yaml
```

`.gitignore`:

```gitignore
.env
.env.*
lab-logs/
```

`.env` mẫu:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=file-log-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

Site EU là ví dụ. Dùng giá trị đúng với organization đã xác nhận. Cấp secret qua cơ chế được phép và không chia sẻ nội dung file có key.

Image tag là ví dụ để dựng lab. Ghi phiên bản hoặc digest đã kiểm tra khi cần tái hiện.

Tạo thư mục cùng một file rỗng nếu file chưa tồn tại, ví dụ PowerShell tại thư mục lab:

```powershell
New-Item -ItemType Directory -Path './lab-logs' -Force | Out-Null
$labFolder = (Get-Location).Path
$labLogPath = Join-Path $labFolder 'lab-logs/app.log'

if (-not (Test-Path -LiteralPath $labLogPath)) {
    [System.IO.File]::WriteAllText(
        $labLogPath,
        '',
        [System.Text.UTF8Encoding]::new($false)
    )
}
```

Điều kiện tránh ghi rỗng lên một file đã có. Chỉ thực hiện trong thư mục lab đã chọn.

## 7. Khai báo nguồn lab

Tạo `agent-conf/file-lab.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/file-log-lab/app.log
    service: file-log-lab
    source: file-lab
    tags:
      - env:lab
      - project:file-log-learning
```

`source: file-lab` là tên nguồn tùy chỉnh của bài học. Nó không tự tạo một pipeline parser riêng cho mọi nội dung file.

Tạo `compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:file-log-learning purpose:training"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_APM_ENABLED: "false"
    volumes:
      - ./agent-conf/file-lab.d:/etc/datadog-agent/conf.d/file-lab.d:ro
      - ./lab-logs:/var/log/file-log-lab:ro
```

Agent chỉ được cung cấp cấu hình và thư mục log lab. Không cần Docker socket hoặc thu toàn bộ log container cho bài này.

Ở triển khai host, nguồn tương tự thường được đặt trong một thư mục cấu hình dưới `conf.d` theo cách cài Agent. Cần dùng đúng vị trí mà tiến trình Agent thực sự đọc.

## 8. Khởi động và xác nhận nguồn đã được nhận

Tại thư mục lab:

```powershell
docker compose -p file-log-learning config --quiet
docker compose -p file-log-learning up -d
docker compose -p file-log-learning ps
docker compose -p file-log-learning exec agent agent status
```

Dùng chế độ kiểm tra không in toàn bộ cấu hình đã nội suy để tránh làm lộ API key.

Trong trạng thái, tìm phần logs và nguồn file theo phiên bản. Cần xác nhận pipeline logs được bật, đường dẫn đúng và không có lỗi đọc hoặc chuyển tiếp liên quan.

Nguồn logs không nhất thiết xuất hiện như một integration metrics trong danh sách Collector checks. Đọc đúng phần trạng thái của pipeline logs thay vì tìm một check metrics tên giống thư mục.

Nếu Agent chưa nhận cấu hình, kiểm tra mount và vị trí file. Nếu đã nhận nguồn nhưng lỗi quyền, kiểm tra từ filesystem cùng danh tính của Agent container.

## 9. Ghi một bản log mới có dấu mốc

Sau khi Agent đã khởi động và nhận nguồn, append một dòng JSON UTF-8 tại host:

```powershell
$labFolder = (Get-Location).Path
$labLogPath = Join-Path $labFolder 'lab-logs/app.log'
$probeRecord = [ordered]@{
    timestamp = (Get-Date).ToUniversalTime().ToString('o')
    level = 'info'
    message = 'file log lab probe'
    lab_event_id = 'file-probe-001'
}
$probeLine = $probeRecord | ConvertTo-Json -Compress

[System.IO.File]::AppendAllText(
    $labLogPath,
    $probeLine + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
```

Một record JSON nằm trên một dòng và có ký tự kết thúc dòng. Dấu mốc giúp tìm bản ghi cụ thể, không phải một tag metric động hoặc trace ID.

Không đặt API key, token, mật khẩu hoặc dữ liệu cá nhân vào bản ghi. Một vài bản ghi đủ để kiểm chứng, không cần sao chép cả file lịch sử lớn.

### Vì sao dùng bản ghi mới?

Agent có thể quản lý vị trí đọc và trạng thái nguồn. Không mặc định khai báo một file đã có dữ liệu sẽ gửi lại toàn bộ lịch sử.

Một bản ghi được thêm sau khi nguồn sẵn sàng giúp kiểm tra đường tail hiện tại rõ hơn. Nếu cần đọc từ đầu cho một mục đích cụ thể, kiểm tra tùy chọn vị trí bắt đầu và trạng thái đã lưu của phiên bản, cùng tác động khối lượng trước khi áp dụng.

Không xóa trạng thái đọc để “thử lại” mà chưa hiểu khả năng gửi trùng hoặc bỏ sót.

## 10. Xác nhận ba chặng

### Chặng 1: file nguồn có bản ghi

Xem file lab bằng công cụ phù hợp và xác nhận có `file-probe-001`, timestamp cùng newline. Đây là bằng chứng dữ liệu đã phát sinh.

Nếu nguồn không có bản ghi, sửa bước ghi hoặc đường dẫn. Chưa có cơ sở kết luận Datadog không nhận dữ liệu.

### Chặng 2: Agent đọc và chuyển tiếp

```powershell
docker compose -p file-log-learning exec agent agent status
docker compose -p file-log-learning logs --tail=100 agent
```

Kiểm tra nguồn có hoạt động, lỗi đọc và lỗi gửi theo cửa sổ thử. Tên field và bộ đếm tùy phiên bản; đừng dựa vào một tổng số đã tích lũy từ trước để xác nhận riêng record mới.

Output có thể chứa metadata nội bộ. Kiểm tra và che thông tin không cần thiết trước khi chia sẻ, không in môi trường container có API key.

### Chặng 3: dữ liệu xuất hiện ở Datadog

Mở đúng site và organization, chọn khoảng thời gian bao phủ lúc ghi log và tìm theo:

```text
service:file-log-lab env:lab
```

Tìm chuỗi dấu mốc `file-probe-001` trong nội dung. Nếu JSON đã được xử lý thành thuộc tính phù hợp, có thể sử dụng thuộc tính đó theo khả năng truy vấn thực tế.

Bản ghi xuất hiện xác nhận một lần đi hết đường. Tiếp tục kiểm tra service, source, tags, timestamp và raw message có đúng không; thu thập được không tự chứng minh mọi trường đã được parse theo ý muốn.

## 11. Tiếp nhận và khả năng tìm kiếm là hai phạm vi

Logs có thể đi qua những chính sách xử lý, lọc, lưu giữ hoặc index khác nhau. Không tìm thấy trong một phép tìm kiếm không tự chứng minh Agent chưa đọc.

Cần phân biệt:

```text
Agent có đọc bản ghi?
Đã chuyển tiếp thành công?
Dữ liệu có được tiếp nhận theo luồng?
Có còn trong tập được phép truy vấn hoặc lưu giữ?
Người xem có đúng quyền, thời gian và bộ lọc?
```

Nếu organization có các góc kiểm tra thời gian thực hoặc trạng thái ingest phù hợp, dùng chúng theo quyền được cấp để thu hẹp chặng. Không coi mọi màn hình logs là cùng một tập dữ liệu.

Giảm dữ liệu được index chưa chắc giảm lượng ingest hoặc chi phí ở mọi phần. Kiểm tra chính sách cùng mô hình sử dụng thực tế trước khi mở rộng.

## 12. Wildcard và loại trừ nguồn không cần thiết

Một path có thể dùng wildcard theo khả năng được hỗ trợ. Ví dụ:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*.log
    exclude_paths:
      - /var/log/checkout/debug.log
      - /var/log/checkout/archived-*.log
    service: checkout-api
    source: custom-checkout
    tags:
      - env:staging
```

Đây là ví dụ lựa chọn nguồn, không phải khuyến nghị đọc mọi file của một thư mục ứng dụng.

Trước khi dùng wildcard, kiểm tra:

- Những file nào thực sự khớp?
- Có file nhạy cảm hoặc file rất lớn không?
- Có khớp cả bản lưu trữ hoặc file được ứng dụng tạo tạm không?
- Có nhiều nguồn khác chồng cùng file không?
- Khi rotation, tên mới có được xử lý theo thiết kế không?

Nguồn chồng chéo hoặc nhiều Agent cùng đọc một file có thể làm thu trùng hoặc tạo ngữ cảnh khó hiểu tùy cơ chế. Mỗi nguồn cần có trách nhiệm thu thập rõ ràng, không trông chờ việc khử trùng tự động trong mọi trường hợp.

## 13. Rotation và trạng thái đọc

Ứng dụng có thể rotation bằng cách đổi tên file rồi tạo file mới, hoặc sao chép nội dung và truncate file đang ghi. Hai cách có vòng đời khác nhau.

Agent cần theo dõi nguồn cùng vị trí đọc theo cơ chế của hệ điều hành và pipeline. Không bảo đảm chỉ từ một path rằng mọi dòng sẽ được đọc đúng một lần qua mọi kiểu rotation.

### Những tình huống cần thử

- File mới có được tạo với quyền đọc phù hợp không?
- Agent có nhìn thấy file thay thế trong container mount không?
- Những dòng được ghi sát thời điểm rotation có tới không?
- Mẫu wildcard có làm file cũ bị chọn lại không?
- Ứng dụng ghi dở một dòng có được kết thúc trước khi đổi file không?

Trong lab, thử với một vài dấu mốc trước và sau rotation thay vì một file lớn. Ghi lại những dòng có thể thiếu hoặc trùng nếu phát hiện.

Không chỉnh hoặc xóa registry vị trí đọc tùy tiện trên production. Nó có thể ảnh hưởng khối lượng đọc lại và tính liên tục dữ liệu.

## 14. Dòng, multiline và encoding

Nguồn file thường cần ranh giới record rõ ràng. Một JSON record trên một dòng giúp việc kiểm tra ban đầu dễ hơn.

Stack trace hoặc thông điệp nhiều dòng có thể cần quy tắc multiline phù hợp. Nếu không, một sự kiện logic có thể thành nhiều record hoặc bị ghép sai theo cấu hình.

Những điều cần giữ:

- Encoding nguồn nhất quán và được hỗ trợ.
- Mỗi record có kết thúc dòng theo cách ứng dụng thiết kế.
- Độ dài record trong giới hạn được pipeline hỗ trợ.
- Không chứa secret hoặc payload nhạy cảm không cần thiết.
- Quy tắc multiline không vô tình gom nhiều sự kiện độc lập.

Bài này xác nhận nguồn file đơn giản. Parsing, multiline và xử lý thông tin nhạy cảm cần được kiểm tra riêng trước khi áp dụng cho log thực tế phức tạp.

## 15. Bảng khoanh vùng lỗi

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Host có file, Agent container không thấy | Mount và path bên trong container |
| Agent thấy file nhưng không đọc được | Danh tính, quyền file, thư mục cha và chính sách nền tảng |
| Đã bật logs nhưng không có nguồn | File cấu hình nguồn có nằm nơi Agent đọc và đúng schema không? |
| Có nguồn nhưng chưa có bản ghi mới | Ứng dụng đã append record sau khi nguồn sẵn sàng chưa? |
| Không thấy lịch sử cũ | Vị trí bắt đầu và trạng thái đọc đã lưu, không mặc định backfill |
| Agent đọc nhưng Datadog không tìm thấy | Chuyển tiếp, site, organization, thời gian, quyền và chính sách dữ liệu |
| Log tới nhưng service hoặc source sai | Cấu hình nguồn và pipeline xử lý có thay đổi trường không? |
| Có nhiều bản ghi tương tự | Nguồn chồng, nhiều collector, đọc lại hoặc rotation |
| Stack trace bị tách | Ranh giới dòng và cấu hình multiline |
| Mức sử dụng tăng mạnh | Wildcard rộng, debug logs, đọc lịch sử hoặc thu trùng |

Đổi API key không sửa quyền đọc file. Đổi source không sửa một mount thiếu. Xác định đúng chặng trước khi thay cấu hình.

## 16. Khối lượng, chi phí và dữ liệu nhạy cảm

Lượng logs phụ thuộc mức log ứng dụng, số nguồn, số record, kích thước và chính sách lưu hoặc xử lý. Thu thập mọi thứ để “phòng khi cần” có thể làm tăng chi phí mà vẫn thiếu ngữ cảnh hữu ích.

Ưu tiên câu hỏi vận hành, bản ghi có cấu trúc và các trường đủ để điều tra. Giảm dữ liệu nhạy cảm ngay tại nguồn khi có thể; không mặc định việc che ở một bước phía sau bảo vệ mọi bản sao đã phát sinh.

Tag như `env`, service và nhóm phụ trách nên có giá trị ổn định. ID từng request, nếu thực sự cần và được phép, nên là thuộc tính sự kiện phù hợp thay vì một tag chung bị nhân rộng lên mọi dữ liệu.

Khi bật debug tạm thời, ghi điều kiện kết thúc và theo dõi khối lượng. Đừng để cấu hình chẩn đoán trở thành mức thu thập lâu dài ngoài dự kiến.

## 17. Hoàn thành và dọn lab

Hoàn thành khi có bằng chứng:

- Pipeline logs bật ở đúng tiến trình Agent.
- Agent nhận đúng nguồn file và đọc được record mới.
- Record xuất hiện ở organization đích với service, source và tag mong muốn.
- Bạn phân biệt được thu thập, parse và khả năng tìm kiếm.
- Không đưa secret hoặc dữ liệu thật vào nguồn lab.

Ghi khoảng thời gian, phiên bản image, đường dẫn trong hai phía và dấu mốc probe. Không lưu API key trong báo cáo.

Dừng project từ đúng thư mục lab:

```powershell
docker compose -p file-log-learning down
```

File log cùng secret trên host vẫn tồn tại và cần được quản lý theo mục đích lab. Dữ liệu đã gửi tới Datadog tiếp tục chịu chính sách lưu giữ của organization.

Không dùng lệnh dọn toàn bộ Docker hoặc xóa thư mục rộng chỉ để kết thúc bài.

## 18. Tự kiểm tra

1. Vì sao `logs_enabled: true` chưa đủ để đọc log ứng dụng?
2. `path`, `service` và `source` giải quyết những vấn đề khác nhau nào?
3. Tài khoản quản trị đọc được file có chứng minh Agent đọc được không?
4. Vì sao path host khác path bên trong container?
5. Bản ghi mới giúp kiểm tra điều gì rõ hơn so với mặc định đọc lại lịch sử?
6. Vị trí đọc và rotation có thể ảnh hưởng thiếu hoặc trùng record như thế nào?
7. Thu thập được khác parse đúng và tìm kiếm được ra sao?
8. Wildcard cần được kiểm tra những phạm vi nào?
9. Những bằng chứng nào xác nhận nguồn file đi hết đường tới Datadog?

Hãy trả lời bằng đường dẫn, danh tính đọc, nguồn cấu hình và một bản ghi có thời điểm rõ ràng. Cách kiểm tra này giúp mở rộng log collection từ lab sang nhiều nguồn mà vẫn giữ quyền truy cập, khối lượng và ngữ cảnh trong phạm vi thiết kế.
