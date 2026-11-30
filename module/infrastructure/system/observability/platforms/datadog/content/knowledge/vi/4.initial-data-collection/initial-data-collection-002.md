# Xác minh host và system metrics xuất hiện trên Datadog

Sau khi cài Agent, bước tiếp theo là chứng minh dữ liệu từ đúng máy đã đến đúng nơi. Một host có tên trong giao diện hoặc một metric xuất hiện trong danh sách gợi ý chưa đủ: đó có thể là dữ liệu lịch sử, một host khác có tên gần giống hoặc dữ liệu đang bị tổng hợp từ nhiều nguồn.

Bài học này xây dựng quy trình kiểm chứng host, danh tính nguồn, độ mới và ý nghĩa của một số system metrics. Kết quả mong đợi là bằng chứng có thể tái hiện rằng đường thu thập cơ bản đang hoạt động, trước khi tiếp tục với logs, APM traces và integrations khác.

## 1. Tiêu chí hoàn thành

Một lần kiểm chứng đạt yêu cầu cần xác nhận:

1. Agent trên máy được giao đang hoạt động.
2. Danh tính host được xác định từ chính Agent.
3. Dữ liệu đến đúng site và organization.
4. Host có metadata và tag phù hợp.
5. Có điểm dữ liệu mới sau thời điểm cài hoặc thay đổi.
6. Truy vấn metrics chỉ bao gồm phạm vi mong đợi.
7. Giá trị và đơn vị hợp lý với nguồn.

Đây là tiêu chí thực hành của bài học. Nó giúp tách “có gì đó trên màn hình” khỏi “đúng tuyến dữ liệu đã được xác minh”.

## 2. Chuẩn bị một hồ sơ nguồn

Trước khi mở nhiều trang, ghi lại:

| Trường | Ví dụ minh họa |
|---|---|
| Máy đích | Máy thực hành được cấp |
| Hệ điều hành | Giá trị thực tế |
| Phiên bản Agent | Giá trị từ bản cài |
| Hostname Agent sử dụng | learning-lab-01 |
| Site và organization | Phạm vi được giao |
| Môi trường | staging |
| Chủ sở hữu | learning-platform |
| Thời điểm bắt đầu kiểm chứng | Mốc có múi giờ |
| Thay đổi vừa thực hiện | Cài mới hoặc sửa cấu hình cụ thể |

Tên host và tag trong bài là dữ liệu giả. Khi thực hành, dùng giá trị thực đã xác minh và không ghi khóa hoặc thông tin xác thực vào hồ sơ.

Nếu không có quyền xem organization đích, cần xử lý phạm vi truy cập trước khi kết luận dữ liệu bị mất.

## 3. Lấy danh tính host từ Agent

### 3.1. Không chỉ đoán theo tên máy

Agent có thể nhận diện nhiều tên từ hệ điều hành, cấu hình và môi trường cloud, rồi chọn một tên dùng để nhận diện host với Datadog. Vì thế, tên hiển thị trong công cụ quản lý máy không phải lúc nào cũng là chuỗi bạn nên đoán để lọc dữ liệu. [How Datadog Determines the Agent Hostname](https://docs.datadoghq.com/agent/faq/how-datadog-agent-determines-the-hostname/)

Hãy lấy giá trị từ Agent đang chạy.

Trên Linux:

```bash
sudo datadog-agent hostname
sudo datadog-agent status
```

Trên Windows, với vị trí cài mặc định:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'
& $agentBinary hostname
& $agentBinary status
```

CLI có các subcommand để in hostname, phiên bản và trạng thái. Điều chỉnh cách gọi theo nền tảng và vị trí cài thực tế. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 3.2. Xác nhận đúng tiến trình và thời điểm

Trong status, xem thông tin liên quan đến:

- Agent và thời điểm đang kiểm tra.
- Hostname được báo.
- Collector và các checks hệ thống.
- Lỗi cấu hình hoặc nạp check.
- Chặng xuất dữ liệu và lỗi liên quan.

Không cần mọi thành phần tùy chọn đều được bật để hoàn thành kiểm chứng system metrics. Chỉ đánh giá những tuyến thuộc phạm vi được triển khai.

Nếu Agent vừa khởi động lại, ghi nhận mốc đó khi so sánh các số đếm và dữ liệu ở giao diện.

## 4. Tìm host trong khu vực hạ tầng

Host Map cung cấp góc nhìn hạ tầng với khả năng chọn loại tài nguyên, lọc, nhóm và dùng tín hiệu như CPU để trình bày tài nguyên. Giao diện có thể thay đổi theo phiên bản và quyền. [Host Map](https://docs.datadoghq.com/infrastructure/hostmap/)

Quy trình kiểm chứng đề xuất:

1. Mở đúng site và organization.
2. Vào khu vực hạ tầng để xem host.
3. Tìm bằng danh tính đã lấy từ Agent.
4. Mở chi tiết của đúng host.
5. Đối chiếu metadata và tag.
6. Chuyển sang biểu đồ có điểm dữ liệu mới.

Nếu dùng Host Map có nhiều loại tài nguyên, xác nhận bạn đang xem host. Một container hoặc pod có tên gần giống không thay thế bằng chứng của host cần kiểm tra.

### 4.1. Đối chiếu nhiều dấu hiệu

Không chỉ so sánh tên. Tùy dữ liệu có sẵn, kiểm tra thêm:

| Dấu hiệu | Giá trị kiểm chứng |
|---|---|
| Hệ điều hành | Có phù hợp máy đích không? |
| Thông tin cloud hoặc instance | Có đúng tài nguyên được giao không? |
| Phiên bản Agent | Có phù hợp bản vừa triển khai không? |
| Môi trường | Có phân biệt đúng staging và production không? |
| Chủ sở hữu | Có đúng nhóm cần quản lý không? |
| Dữ liệu gần hiện tại | Host có đang tạo dữ liệu mới không? |

Một phần metadata có thể được cung cấp qua nguồn khác. Nếu host xuất hiện nhưng chưa có system metrics từ Agent, cần tiếp tục kiểm chứng; sự tồn tại của tài nguyên chưa đủ để khẳng định mọi nguồn dữ liệu đã hoạt động.

### 4.2. Tránh nhầm do tên trùng

Nếu hai máy dùng cùng một cấu hình hostname không phù hợp, việc phân biệt nguồn có thể khó khăn. Nếu hostname thay đổi ngoài dự định, lịch sử cũng có thể khó đối chiếu.

Trước khi tự đặt lại hostname, cần xem quy ước và cơ chế nhận diện đang dùng. Không đổi danh tính host chỉ để một truy vấn tìm thấy kết quả, vì điều đó có thể tạo vấn đề mới cho việc theo dõi lâu dài.

## 5. Chọn một nhóm system metrics cơ bản

System check đi kèm Agent và cung cấp dữ liệu hệ thống. Một số metric hữu ích cho kiểm chứng đầu tiên:

| Metric | Ý nghĩa cơ bản | Đơn vị |
|---|---|---|
| system.cpu.user | Thời gian CPU ở user space | Phần trăm |
| system.cpu.system | Thời gian CPU ở kernel | Phần trăm |
| system.cpu.idle | Thời gian CPU nhàn rỗi | Phần trăm |
| system.mem.used | RAM đang được dùng theo cách đo của hệ thống | Byte |
| system.mem.total | Tổng RAM vật lý | Byte |

Không phải mọi metric hệ thống đều có trên mọi hệ điều hành. Hãy kiểm tra mô tả của metric cần dùng. [System Check](https://docs.datadoghq.com/integrations/system/)

Chọn CPU và bộ nhớ giúp kiểm tra hai nhóm tín hiệu khác nhau. Không cần bắt đầu bằng hàng chục biểu đồ khi mục tiêu còn là xác nhận tuyến đầu tiên.

## 6. Xem metrics bằng truy vấn có phạm vi rõ

Metrics Explorer cho phép chọn metric, giới hạn phạm vi theo tag và xác định cách tổng hợp. Nó phù hợp để kiểm tra dữ liệu trước khi tạo một dashboard cố định. [Metrics Explorer](https://docs.datadoghq.com/metrics/explorer/)

### 6.1. Truy vấn một host

Với hostname minh họa `learning-lab-01`:

```text
avg:system.cpu.user{host:learning-lab-01}
```

Sau đó kiểm tra bộ nhớ bằng hai truy vấn riêng:

```text
avg:system.mem.used{host:learning-lab-01}
avg:system.mem.total{host:learning-lab-01}
```

Thay hostname bằng giá trị thật. Đây là truy vấn metrics, không phải cú pháp dùng để tìm mọi loại đối tượng trên giao diện.

Cách đọc:

- Tên sau dấu hai chấm là metric.
- Phần trong ngoặc nhọn giới hạn nguồn dữ liệu.
- `avg` là phép tổng hợp được chọn cho các chuỗi phù hợp.

Ở bước kiểm chứng đầu tiên, giữ truy vấn đơn giản và ghi lại phạm vi.

### 6.2. Không bỏ lọc host quá sớm

Truy vấn sau có phạm vi rộng:

```text
avg:system.cpu.user{*}
```

Nó có thể hiển thị dữ liệu từ nhiều nguồn mà bạn có quyền xem. Biểu đồ có dữ liệu không chứng minh máy mới cài đã đóng góp.

Để xem nhiều host mà vẫn phân biệt từng nguồn:

```text
avg:system.cpu.user{env:staging} by {host}
```

Lọc và nhóm là hai thao tác khác nhau: lọc chọn dữ liệu, còn nhóm quyết định cách tách hoặc tổng hợp các chuỗi kết quả. [Querying](https://docs.datadoghq.com/dashboards/querying/)

### 6.3. Thêm tag từng bước

Một cách kiểm chứng hữu ích:

1. Truy vấn chỉ theo host.
2. Xác nhận có dữ liệu mới.
3. Bổ sung tag môi trường.
4. Kiểm tra kết quả còn đúng.
5. Bổ sung tag chủ sở hữu nếu cần.

Nếu dữ liệu biến mất sau khi thêm một tag, đó là bằng chứng cần xem tag trên metric hoặc cấu hình gắn tag. Không nên ngay lập tức kết luận Agent ngừng thu.

Cú pháp ở Host Map và truy vấn metrics có thể khác nhau. Dùng bộ chọn trường hoặc tài liệu của đúng công cụ thay vì sao chép bộ lọc giữa mọi trang.

## 7. Chứng minh dữ liệu là mới

### 7.1. Chọn đúng khoảng thời gian

Chọn một khoảng gần hiện tại đủ bao quát thời điểm Agent bắt đầu gửi. Ghi múi giờ khi lưu mốc.

Ví dụ:

```text
Bắt đầu kiểm chứng: 2026-11-29 09:00 UTC+07:00
Phạm vi xem: 2026-11-29 08:55–09:20 UTC+07:00
```

Khoảng này cho phép nhìn cả trước và sau mốc kiểm chứng. Nếu trang đang giữ một khoảng lịch sử từ lần điều tra trước, host mới có thể không xuất hiện trong biểu đồ.

### 7.2. Nhìn dấu thời gian, không chỉ hình dạng

Một metric có giá trị không đổi vẫn có thể đang được gửi đều. Tổng RAM là ví dụ dễ thấy: đường biểu đồ phẳng không tự có nghĩa dữ liệu bị đóng băng.

Ngược lại, một đường còn nằm trên màn hình không tự chứng minh nguồn đang gửi. Cần xem điểm dữ liệu, thời gian và cách biểu đồ xử lý phần không có dữ liệu.

Tránh dùng cách hiển thị điền giá trị mặc định để chứng minh độ mới. Giá trị được biểu đồ suy ra không tương đương một phép đo mới từ nguồn.

### 7.3. Quan sát ít nhất hai thời điểm

Một kiểm chứng đơn giản:

1. Ghi thời điểm điểm dữ liệu mới nhất có thể xác định.
2. Cho hệ thống tiếp tục hoạt động bình thường.
3. Cập nhật phạm vi theo thời gian phù hợp.
4. Xác nhận có dữ liệu tiến lên sau mốc trước.

Không cần cố ý làm CPU bão hòa hoặc tiêu thụ nhiều bộ nhớ chỉ để tạo một đỉnh. Hoạt động bình thường của host đủ để kiểm chứng đường gửi khi có dấu thời gian rõ.

### 7.4. Không áp đặt thời gian chờ tuyệt đối

Dữ liệu đi qua thu thập, gửi, xử lý và truy vấn. Thời gian xuất hiện có thể bị ảnh hưởng bởi trạng thái hệ thống và cấu hình.

Nếu chưa thấy dữ liệu, dùng bằng chứng từng chặng để điều tra. Không coi một số giây cố định trong một bài thực hành là cam kết thời gian xuất hiện cho mọi môi trường.

## 8. Kiểm tra giá trị và đơn vị

### 8.1. CPU user là một phần của bức tranh CPU

`system.cpu.user` mô tả phần thời gian user space, nên không đọc riêng nó như mọi hoạt động CPU.

Ở bước kiểm chứng, có thể đặt các metric CPU cạnh nhau để xem ý nghĩa của từng thành phần. Không cộng hoặc biến đổi tùy ý khi chưa hiểu cách metric được đo trên nền tảng.

### 8.2. Byte và đơn vị hiển thị

Metric bộ nhớ có thể được trình bày bằng đơn vị lớn hơn như GiB để dễ đọc. Khi đối chiếu công cụ cục bộ, cần biết hai phía dùng byte, GB hay GiB.

Một giá trị lệch nhẹ hoặc khác cách trình bày chưa đủ để kết luận dữ liệu sai. Hãy kiểm tra:

- Thời điểm đo.
- Khoảng tổng hợp.
- Phạm vi host.
- Cách định nghĩa bộ nhớ dùng, trống hoặc khả dụng.
- Đơn vị quy đổi.

### 8.3. Không yêu cầu số liệu tức thời trùng tuyệt đối

Một công cụ cục bộ có thể hiển thị trạng thái gần thời điểm hiện tại, trong khi biểu đồ là dữ liệu đã được thu và tổng hợp qua một khoảng.

Mục tiêu kiểm chứng ban đầu là giá trị hợp lý và đúng nguồn. Nếu cần đánh giá một sai lệch cụ thể, phải đồng bộ cách đo và phạm vi trước khi so sánh.

## 9. Chẩn đoán khi host hoặc metrics chưa xuất hiện

```mermaid
flowchart TB
    A[Không thấy dữ liệu mong đợi] --> B[Xác nhận site, organization và thời gian]
    B --> C[Xác nhận hostname từ Agent]
    C --> D[Kiểm tra trạng thái Agent]
    D --> E{Collector có dữ liệu?}
    E -->|Chưa| F[Kiểm tra checks, cấu hình và quyền]
    E -->|Có| G[Kiểm tra đường gửi và xác thực]
    G --> H[Truy vấn trực tiếp theo host]
    H --> I[Kiểm tra tag và cách tổng hợp]
```

### 9.1. Không thấy host

Kiểm tra đúng site, organization, quyền xem, khoảng thời gian và danh tính host. Sau đó xem Agent có hoạt động và có lỗi chặn thu hoặc gửi không.

Không cài lại ngay khi chưa biết đang hỏng ở phạm vi xem hay tại máy.

### 9.2. Có host nhưng thiếu system metrics

Host có thể được nhận diện qua một nguồn khác hoặc còn trong lịch sử. Cần tìm bằng chứng mới của collector hệ thống và đường xuất.

Đối chiếu loại metric với hệ điều hành. Một metric không được hỗ trợ trên nền tảng không phải bằng chứng mọi thu thập hệ thống đều lỗi.

### 9.3. Có metric ở phạm vi rộng nhưng không có ở host đích

Kiểm tra giá trị host và những tag thực sự có trên chuỗi dữ liệu. Một biểu đồ chung có thể chỉ đang hiển thị host cũ.

Giảm bộ lọc từng bước có chủ đích, rồi ghi lại điều kiện nào làm dữ liệu biến mất.

### 9.4. Có CPU nhưng không thấy bộ nhớ

Kiểm tra metric, bộ lọc và trạng thái check liên quan. Đừng suy ra rằng một loại tín hiệu có dữ liệu thì mọi check khác chắc chắn đã thành công.

### 9.5. Dữ liệu ngừng sau một khoảng

Đối chiếu với trạng thái máy, restart Agent, thay khóa, thay cấu hình, ngủ máy, mạng hoặc thời điểm tài nguyên bị loại bỏ. Chọn những đầu mối có bằng chứng thay vì mặc định một nguyên nhân.

## 10. Những điều chưa thể kết luận sau bước này

Xác minh host và system metrics là một cột mốc quan trọng, nhưng phạm vi còn giới hạn.

| Đã xác nhận | Chưa tự động xác nhận |
|---|---|
| Agent có thể đưa một số metrics host vào Datadog | Mọi log ứng dụng đã được thu |
| CPU và bộ nhớ có dữ liệu mới | APM đã instrument đúng |
| Tag host đúng | Tất cả traces và logs có cùng tag |
| Dữ liệu của một host xuất hiện | Mọi host khác đều hoạt động |
| Có một biểu đồ tài nguyên | Monitor có ngưỡng và người nhận phù hợp |
| Đường thu thập đang tốt ở thời điểm kiểm tra | Tuyến sẽ không có gián đoạn trong tương lai |

Đây là lý do nên kiểm chứng riêng từng loại tín hiệu và từng phạm vi triển khai.

## 11. Lưu bằng chứng có thể tái hiện

Một báo cáo ngắn nên chứa:

```text
Máy và danh tính Agent:
Phiên bản Agent:
Site và organization:
Môi trường và chủ sở hữu:
Khoảng thời gian, múi giờ:
Metric đã kiểm tra:
Bộ lọc host:
Điểm dữ liệu mới đã xác nhận:
Metadata hoặc tag đã đối chiếu:
Lỗi còn tồn tại:
Giới hạn của kết luận:
```

Nếu dùng liên kết biểu đồ, mở lại để xác nhận thời gian và bộ lọc được giữ đúng. Người nhận vẫn cần quyền tương ứng.

Một ảnh chụp chỉ có đường biểu đồ nhưng thiếu host và thời gian không đủ để người khác xác định nguồn. Nên ghi những thông tin đó cùng bằng chứng.

Không đưa API key hoặc toàn bộ đầu ra chẩn đoán chưa được kiểm tra vào báo cáo.

## 12. Bài tập thực hành

### Bối cảnh

Bạn được giao một host có Agent đã cài, trong organization học tập.

### Yêu cầu 1: Xác định danh tính

Lấy hostname từ Agent và đối chiếu với tài nguyên được giao. Ghi sự khác biệt nếu có giữa tên máy được người dùng gọi và danh tính Agent báo.

### Yêu cầu 2: Xác nhận host

Tìm host trong khu vực hạ tầng, kiểm tra hệ điều hành và những tag mong đợi. Nếu có nhiều kết quả gần giống, dùng thêm metadata để phân biệt.

### Yêu cầu 3: Truy vấn CPU

Dùng metric CPU có hỗ trợ trên nền tảng và lọc đúng host. Xác nhận đơn vị, phạm vi và thời gian.

### Yêu cầu 4: Truy vấn bộ nhớ

Xem bộ nhớ dùng và tổng bộ nhớ. Đánh giá tính hợp lý về đơn vị; không yêu cầu đường tổng RAM phải biến động mới coi là có dữ liệu.

### Yêu cầu 5: Chứng minh độ mới

Quan sát dữ liệu ở hai thời điểm và xác nhận mốc dữ liệu tiến lên. Ghi cách bạn phân biệt điểm đo mới với dữ liệu lịch sử hoặc giá trị được biểu đồ điền.

### Yêu cầu 6: Kiểm tra tag

Thêm bộ lọc môi trường và chủ sở hữu theo từng bước. Nếu một bộ lọc loại dữ liệu ngoài dự định, ghi nguyên nhân cần điều tra.

### Yêu cầu 7: Báo cáo kết quả

Kết luận đạt hoặc chưa đạt theo các tiêu chí ở đầu bài, kèm bằng chứng và giới hạn. Không đổi phạm vi từ một host sang toàn organization chỉ để báo rằng đã có dữ liệu.

## 13. Tự kiểm tra kiến thức

1. Vì sao thấy tên host chưa đủ để xác nhận Agent đang gửi system metrics?
2. Tại sao nên lấy hostname từ Agent thay vì chỉ đoán theo tên máy?
3. Một truy vấn metrics không lọc host có thể gây nhầm lẫn gì?
4. Lọc theo môi trường và nhóm theo host khác nhau ra sao?
5. Vì sao đường tổng RAM phẳng vẫn có thể là dữ liệu mới?
6. Cần xem những gì để chứng minh độ mới?
7. CPU user có đại diện cho toàn bộ hoạt động CPU không?
8. Vì sao công cụ cục bộ và biểu đồ có thể cho giá trị khác nhau?
9. Nếu dữ liệu biến mất khi thêm tag môi trường, cần kiểm tra điều gì?
10. Những phần nào của logs, APM và cảnh báo vẫn cần kiểm chứng riêng?

Một tuyến thu thập đầu tiên được xác minh tốt sẽ có danh tính nguồn rõ, dữ liệu mới, đơn vị hợp lý và truy vấn có thể tái hiện. Đó là nền tảng để mở rộng quan sát mà vẫn biết chính xác mỗi kết luận dựa trên bằng chứng nào.