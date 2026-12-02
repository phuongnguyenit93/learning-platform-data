# Host name, host alias và tránh nhận diện trùng máy chủ

Trong Datadog, một máy có thể được quan sát từ Agent, tích hợp cloud và những nguồn khác. Nếu các nguồn không cùng nhận diện được máy, một tài nguyên có thể xuất hiện dưới nhiều danh tính. Ngược lại, nếu nhiều máy dùng chung một danh tính cố định, dữ liệu có nguy cơ bị gắn vào cùng một phạm vi và làm việc điều tra sai lệch.

Bài học này phân biệt hostname, host alias và các tên liên quan, sau đó xây dựng quy trình xác minh để tránh cả hai loại lỗi: **một máy bị tách thành nhiều danh tính** và **nhiều máy bị nhận diện như một máy**.

## 1. Phân biệt các loại tên

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Tên máy của hệ điều hành | Tên được cấu hình hoặc phát hiện trong hệ điều hành | node-01 |
| FQDN | Tên đầy đủ theo không gian DNS | node-01.prod.example.internal |
| Danh tính tài nguyên cloud | Định danh do nhà cung cấp cấp cho instance | ID của một instance |
| Hostname Agent sử dụng | Tên mà Agent báo để nhận diện host | Giá trị từ lệnh Agent hostname |
| Host alias trong Datadog | Tên bổ sung mô tả cùng host | Một định danh khác của cùng instance |
| Service | Danh tính ứng dụng chạy trên tài nguyên | learning-api |

Không cần tất cả các chuỗi trên giống nhau. Điều quan trọng là chúng phải mô tả đúng quan hệ giữa tài nguyên, và các nguồn cần có ngữ cảnh phù hợp để liên hệ với cùng host.

Một service chạy trên nhiều máy không thể dùng tên service làm định danh duy nhất cho từng máy.

## 2. Agent chọn hostname như thế nào?

Agent có thể nhận nhiều tên từ cấu hình, hệ điều hành và môi trường cloud, rồi chọn một tên chính để báo với Datadog. Các tên khác có thể được dùng như ứng viên alias. Có thể đọc những thông tin này từ status của Agent. [How Datadog Determines the Agent Hostname](https://docs.datadoghq.com/agent/faq/how-datadog-agent-determines-the-hostname/)

Không nên ghi nhớ một thứ tự phát hiện cứng cho mọi nền tảng và phiên bản. Khi xử lý một host cụ thể, hãy xác nhận kết quả thực tế.

Trên Linux:

```bash
sudo datadog-agent hostname
sudo datadog-agent status
```

Trên Windows với vị trí cài mặc định:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'
& $agentBinary hostname
& $agentBinary status
```

CLI hỗ trợ xem hostname và trạng thái; dùng cách gọi phù hợp nền tảng và đường dẫn thực tế. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 2.1. Tên nhìn thấy trong cloud chưa chắc là hostname cuối cùng

Một instance có thể có tên thân thiện do người dùng đặt, tên DNS và một ID tài nguyên. Agent cùng tích hợp cloud có thể bắt đầu từ các định danh khác nhau.

Vì vậy, tìm theo một tên người vận hành quen dùng mà không thấy kết quả chưa đủ để kết luận host chưa gửi dữ liệu.

### 2.2. Nhận diện từ Agent đang chạy

Chạy lệnh trên đúng host hoặc đúng container Agent cần điều tra. Một terminal trong container ứng dụng không tự cung cấp kết quả nhận diện của Agent ở node.

Ghi lại thời điểm, phiên bản, hostname được báo và những định danh tài nguyên liên quan. Đây là cơ sở cho các bước đối chiếu sau.

## 3. Host alias có ý nghĩa gì?

Một host có thể có nhiều tên nhưng vẫn là cùng một tài nguyên.

```mermaid
flowchart LR
    A[Tên DNS của máy] --> H[Một host thực tế]
    B[ID tài nguyên cloud] --> H
    C[Tên quản lý nội bộ] --> H
    H --> D[Danh tính host được nhận diện trong Datadog]
```

Host alias hỗ trợ mô tả những định danh bổ sung của cùng host. Nó không phải cách gom mọi máy thuộc cùng nhóm thành một máy.

Trong cấu hình Agent có tùy chọn host_aliases để khai báo thêm alias bên cạnh những alias được thu tự động. [Agent Configuration Example](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example)

Ví dụ dành cho đúng một host đã được xác minh:

```yaml
hostname: node-01.prod.example.internal
host_aliases:
  - asset-learning-001
```

Đây chỉ là phần cấu hình danh tính. Không dùng nguyên mẫu này cho nhiều máy.

### 3.1. Alias phải nói về cùng một tài nguyên

Trước khi thêm alias, cần có bằng chứng nó thuộc cùng host:

- Cùng instance ID hoặc mã tài sản được quản lý.
- Cùng host được xác nhận từ nền tảng.
- Cùng quan hệ tên được kiểm chứng.
- Có nguồn cấu hình và người chịu trách nhiệm.

Một IP trùng ở hai thời điểm hoặc một tên ngắn phổ biến chưa chắc là bằng chứng đủ. IP có thể được cấp lại, còn tên ngắn có thể lặp ở các miền khác nhau.

### 3.2. Alias không phải tag phân nhóm

Nếu có ba host cùng chạy learning-api, dùng service hoặc những tag phù hợp để nhóm. Không thêm learning-api làm một alias chung cho cả ba chỉ để dễ tìm.

| Nhu cầu | Cơ chế phù hợp về ý nghĩa |
|---|---|
| Liên hệ nhiều tên của cùng máy | Host alias theo cấu hình và nguồn được hỗ trợ |
| Xem nhiều máy cùng nhóm | Tag team hoặc thuộc tính sở hữu |
| Xem nhiều máy cùng môi trường | Tag env |
| Xem nhiều replica cùng ứng dụng | Service và ngữ cảnh workload |
| Phân biệt từng tài nguyên | Danh tính host hoặc instance duy nhất |

## 4. Hai loại lỗi nhận diện cần tách biệt

### 4.1. Một máy, nhiều danh tính

```text
Một instance thực tế
  -> Agent báo node-01
  -> Tích hợp cloud báo instance-id-A
  -> Giao diện có thể xuất hiện hai đối tượng chưa được liên hệ đúng
```

Hậu quả có thể là metrics bị tách, metadata khó đối chiếu và người vận hành tưởng có thêm tài nguyên.

### 4.2. Nhiều máy, một danh tính

```text
Máy thứ nhất -> hostname cố định learning-host
Máy thứ hai  -> hostname cố định learning-host
Máy thứ ba  -> hostname cố định learning-host
```

Đây thường là một lỗi trong template hoặc image. Dữ liệu từ những nguồn khác nhau có thể không còn phân biệt đúng theo host như dự định.

Hậu quả có thể nghiêm trọng hơn việc nhìn thấy hai dòng: một biểu đồ hoặc monitor gắn với tên chung không còn đại diện rõ cho một máy cụ thể.

### 4.3. Cách sửa khác nhau

| Loại lỗi | Mục tiêu sửa |
|---|---|
| Một tài nguyên bị tách | Khôi phục bằng chứng định danh chung và đường thu metadata |
| Nhiều tài nguyên bị gộp | Loại cấu hình danh tính trùng, tạo nhận diện đúng cho từng tài nguyên |
| Host cũ và mới cùng hiện sau thay đổi | Phân biệt lịch sử với nguồn đang phát dữ liệu mới |
| Hai nguồn độc lập thực sự | Giữ tách biệt, không thêm alias chỉ vì tên gần giống |

Không dùng cùng một thao tác “thêm alias” cho mọi trường hợp.

## 5. Nguyên nhân phổ biến

### 5.1. Ghi hostname cố định trong image dùng chung

Một image hoặc template có thể chứa:

```yaml
hostname: learning-node
```

Nếu mọi máy clone giữ nguyên giá trị, chúng sẽ cùng báo một tên ngoài dự định.

Thông tin định danh riêng cần được lấy từ tài nguyên thực tế hoặc được tạo theo quy tắc duy nhất ở lúc triển khai. Cấu hình chung nên chứa quy ước, không chứa một danh tính cố định áp dụng cho cả fleet.

### 5.2. Đổi giữa tên ngắn và FQDN

node-01 và node-01.prod.example.internal có thể chỉ cùng một máy, nhưng tên ngắn node-01 cũng có thể tồn tại ở nhiều miền.

Trước khi chuẩn hóa, xác định phạm vi duy nhất và quan hệ tên. Không cắt hậu tố trên mọi máy chỉ để tên biểu đồ ngắn hơn.

### 5.3. Agent không tiếp cận được metadata cloud

Trong Kubernetes trên AWS, Agent có thể báo một hostname trong khi tích hợp AWS nhận diện instance bằng ID. Agent thu instance ID từ metadata và báo alias để Datadog liên hệ các nguồn; khi không truy cập được metadata, có thể xuất hiện duplicate hosts. [Duplicate Hosts with Kubernetes on AWS](https://docs.datadoghq.com/containers/troubleshooting/duplicate_hosts/)

Cách điều tra cần tập trung vào tuyến lấy metadata, cấu hình triển khai và quyền hoặc kết nối thực sự cần thiết. Không đơn giản đổi cả fleet sang một tên chung.

### 5.4. Agent trong container nhận tên của container

Tên container hoặc pod thường có vòng đời khác host. Nếu Agent cần mô tả node nhưng chỉ thấy tên runtime của chính container, danh tính có thể không đúng mục tiêu.

Tài liệu xử lý hostname container hướng dẫn kiểm tra Kubelet, metadata cloud và runtime API theo môi trường; trong một số trường hợp có thể cấu hình theo node name. [Hostname Detection in Containers](https://docs.datadoghq.com/agent/troubleshooting/hostname_containers/)

Không bật mọi quyền hoặc tắt mọi kiểm tra mạng chỉ để bỏ một lỗi nhận diện. Chọn cơ chế phù hợp với mô hình triển khai.

### 5.5. Thay hostname mà không cập nhật tài nguyên vận hành

Dashboard hoặc monitor lọc host cũ có thể không thấy dữ liệu mới. Trong khi đó, lịch sử với tên cũ vẫn có thể còn được xem theo phạm vi dữ liệu.

Cần quản lý thay đổi danh tính như một thay đổi ảnh hưởng truy vấn, không coi nó chỉ là chỉnh một nhãn hiển thị.

## 6. Phân biệt các tùy chọn dễ nhầm

| Tên hoặc cơ chế | Ý nghĩa cần phân biệt |
|---|---|
| hostname trong cấu hình Agent | Đặt danh tính hostname của Agent theo cấu hình |
| DD_HOSTNAME | Dạng biến môi trường của thiết lập tương ứng ở Agent |
| host_aliases | Danh sách định danh bổ sung của cùng host |
| DD_AGENT_HOST trong cấu hình tracer | Địa chỉ để tracer kết nối đến Agent |
| DNS alias hoặc CNAME | Cơ chế phân giải tên mạng |
| hostAliases trong Pod Kubernetes | Khai báo tên vào cơ chế hosts của Pod, không phải tùy chọn host_aliases của Datadog |

Biến môi trường của Agent có thể ánh xạ từ tên cấu hình, như hostname thành DD_HOSTNAME. Với dịch vụ systemd, biến export trong một shell không mặc định đến tiến trình dịch vụ. [Agent Environment Variables](https://docs.datadoghq.com/agent/guide/environment-variables/)

Do đó, đặt DD_AGENT_HOST không phải cách đổi hostname của máy được quan sát. Nó chủ yếu thay nơi ứng dụng gửi traces theo cấu hình tracer tương ứng.

## 7. Quy trình chẩn đoán duplicate hosts

### Bước 1: Xác định hai mục có thực sự cùng tài nguyên không

Lập bảng đối chiếu:

| Dấu hiệu | Mục A | Mục B |
|---|---|---|
| Tên đang hiển thị | Cần ghi | Cần ghi |
| Nguồn dữ liệu | Agent, cloud hoặc nguồn khác | Cần ghi |
| Instance hoặc asset ID | Cần ghi | Cần ghi |
| Hệ điều hành | Cần ghi | Cần ghi |
| Địa chỉ và vùng | Cần ghi | Cần ghi |
| Thời điểm có dữ liệu mới | Cần ghi | Cần ghi |
| Hostname từ Agent | Cần ghi | Cần ghi |
| Alias được báo | Cần ghi | Cần ghi |

Không dùng tên tương tự làm bằng chứng duy nhất. Hai máy có thể được đặt tên theo cùng một mẫu.

### Bước 2: Đọc cấu hình đang có hiệu lực

Xem nguồn quản lý cấu hình và những giá trị liên quan:

- Có hostname cố định không?
- Có biến môi trường ghi đè không?
- Có alias thủ công không?
- Template có phát cùng một giá trị cho nhiều máy không?
- Agent có nhìn thấy metadata cần thiết không?

Không chỉ đọc một tệp trên đĩa rồi bỏ qua biến của tiến trình hoặc cấu hình triển khai.

### Bước 3: Phân biệt dữ liệu cũ và dữ liệu mới

Hai mục cùng có trong giao diện có thể phản ánh một giai đoạn chuyển tiếp. Kiểm tra mục nào còn phát telemetry mới và thời điểm bắt đầu khác biệt.

Tài liệu AWS ghi nhận có trường hợp host hiển thị trùng tạm thời sau khi cài Agent với hostname cấu hình thủ công. Không nên coi mọi hiện tượng trùng tạm thời là cùng một lỗi kéo dài. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/)

### Bước 4: Chọn nguyên nhân có bằng chứng

Ví dụ:

- Cùng instance ID nhưng thiếu liên kết giữa Agent và cloud: xem metadata và alias.
- Hai instance ID khác nhau dùng cùng hostname: xem template trùng.
- Host cũ ngừng gửi đúng lúc đổi tên: xem kế hoạch đổi danh tính.
- Metadata cho thấy hai tài nguyên độc lập: không gộp.

### Bước 5: Sửa tại nguồn quản lý

Áp dụng thay đổi ở template, công cụ cấu hình hoặc cấu hình triển khai thực sự được dùng. Một bản sửa thủ công có thể bị ghi đè ở lần triển khai sau.

Nếu cần restart, ghi thời điểm và xác nhận hostname sau khi Agent trở lại hoạt động.

### Bước 6: Kiểm chứng ở Datadog

Xác nhận:

1. Hostname mới từ Agent đúng thiết kế.
2. Các alias chỉ mô tả cùng tài nguyên.
3. Mỗi tài nguyên có dữ liệu mới ở phạm vi đúng.
4. Không còn nguồn khác tiếp tục dùng danh tính sai.
5. Dashboard và monitor quan trọng còn truy vấn đúng.
6. Lịch sử và giai đoạn chuyển tiếp được giải thích rõ.

Không xóa hoặc gộp thông tin chỉ để giảm số mục nhìn thấy trước khi hiểu quan hệ tài nguyên.

## 8. Truy vấn để kiểm tra phạm vi

Với một hostname đã xác minh:

```text
avg:system.cpu.user{host:node-01.prod.example.internal}
```

Để xem nhiều host theo cùng môi trường mà vẫn tách nguồn:

```text
avg:system.cpu.user{env:staging} by {host}
```

Dùng metric phù hợp với nền tảng và kiểm tra điểm dữ liệu mới. Chọn bộ lọc host dựa trên danh tính thực tế trên dữ liệu, không mặc định mọi alias đều dùng được giống hệt hostname trong mọi giao diện.

Nếu hai mục có cùng giá trị CPU, đó chưa phải bằng chứng chúng là cùng máy. Hai máy có thể cùng nhàn rỗi, và biểu đồ có thể đã tổng hợp theo khoảng.

Bằng chứng nhận diện cần đến từ quan hệ tài nguyên cùng thông tin nguồn, không chỉ hình dạng biểu đồ.

## 9. Thiết kế tránh trùng ngay từ đầu

### 9.1. Một quy tắc cho mỗi mô hình tài nguyên

- Với máy quản lý thủ công, có quy ước tên hoặc mã tài sản duy nhất.
- Với máy cloud, giữ khả năng nhận diện instance theo cơ chế triển khai phù hợp.
- Với node Kubernetes, dùng danh tính node đúng mục tiêu quan sát.
- Với workload ngắn hạn, phân biệt danh tính workload và host nền.
- Với image dùng chung, tránh đóng gói giá trị riêng của một máy.

Không cần một chuỗi tên duy nhất áp dụng mọi nơi, nhưng cần quy tắc có thể giải thích và kiểm chứng.

### 9.2. Tách tên dễ đọc và định danh tài nguyên

Tên thân thiện phục vụ con người có thể thay đổi theo vai trò. Định danh tài nguyên cần giúp xác định đúng đối tượng trong vòng đời của nó.

Khi một instance bị thay thế, tài nguyên mới có thể có cùng vai trò nhưng vẫn là một tài nguyên khác. Giữ lịch sử quan sát theo service hoặc tag vai trò thay vì cố biến mọi instance thay thế thành cùng một máy.

### 9.3. Không tái sử dụng alias thiếu kiểm soát

Một alias từng mô tả host A không nên được đưa sang host B chỉ vì A đã dừng mà chưa xem xét quan hệ lịch sử và cơ chế nhận diện.

Alias là thông tin về danh tính, nên cần có vòng đời và chủ sở hữu giống những cấu hình vận hành khác.

## 10. Ảnh hưởng đến logs, traces và cảnh báo

Host identity giúp đặt telemetry vào ngữ cảnh hạ tầng. Nhận diện sai có thể làm:

- Logs liên hệ với host không đúng.
- Điều tra từ ứng dụng sang tài nguyên bị lệch.
- Monitor group theo host thiếu hoặc trộn nguồn.
- Dashboard đếm hoặc trình bày tài nguyên sai kỳ vọng.
- Việc phân công theo host khó chính xác.

Tuy nhiên, service identity vẫn là một lớp riêng. Sửa hostname không tự chuẩn hóa env, service và version của SDK hoặc logs.

Nếu JSON log tự phát một trường host, cần kiểm tra cách tuyến xử lý dùng trường đó. Dữ liệu payload có thể ảnh hưởng ngữ cảnh cuối cùng và cần được đối chiếu với Agent.

## 11. Bài tập đối chiếu hai tình huống

### Tình huống A: một instance có hai mục

Bạn thấy một mục theo tên node và một mục theo instance ID.

Yêu cầu:

1. Thu thông tin từ Agent và cloud.
2. Chứng minh cùng hoặc khác tài nguyên.
3. Kiểm tra đường nhận metadata.
4. Mô tả thay đổi phù hợp nếu xác định thiếu liên kết.
5. Chỉ ra bằng chứng dữ liệu mới sau sửa.

Không bắt đầu bằng việc thêm alias thủ công khi chưa xác nhận quan hệ.

### Tình huống B: ba máy dùng cùng một hostname

Một template đặt hostname giống nhau trên mọi máy.

Yêu cầu:

1. Xác định nguồn template.
2. Chọn cách nhận diện duy nhất theo mô hình triển khai.
3. Lập kế hoạch áp dụng và kiểm chứng từng máy.
4. Xem lại monitor và dashboard lọc tên cũ.
5. Giải thích dữ liệu lịch sử và giới hạn khi đối chiếu.

Không đổi một máy rồi kết luận toàn bộ fleet đã được sửa.

### Báo cáo thực hành

```text
Tài nguyên thực tế:
Danh tính trước thay đổi:
Nguồn xác nhận tài nguyên:
Hostname Agent báo:
Alias đã xác minh:
Nguyên nhân:
Nguồn cấu hình đã sửa:
Thời điểm áp dụng:
Bằng chứng dữ liệu mới:
Dashboard hoặc monitor đã kiểm tra:
Giới hạn còn lại:
```

Giữ thông tin xác thực và dữ liệu nhạy cảm ngoài báo cáo.

## 12. Tự kiểm tra kiến thức

1. Hostname hệ điều hành, hostname Agent và instance ID khác nhau như thế nào?
2. Host alias nên biểu diễn quan hệ gì?
3. Vì sao tên service không phù hợp làm alias chung cho mọi replica?
4. Một host bị tách và nhiều host bị gộp cần hai cách xử lý nào khác nhau?
5. Template có hostname cố định gây nguy cơ gì?
6. Metadata cloud có vai trò gì trong việc nối nguồn Agent và tích hợp cloud?
7. DD_HOSTNAME khác DD_AGENT_HOST ở mục đích nào?
8. Vì sao biểu đồ giống nhau chưa đủ chứng minh hai mục là cùng tài nguyên?
9. Đổi hostname có thể ảnh hưởng truy vấn và cảnh báo ra sao?
10. Cần những bằng chứng nào trước và sau khi sửa lỗi nhận diện?

Danh tính host đáng tin cậy cần mô tả đúng tài nguyên và vòng đời của nó. Khi hostname, alias và metadata được đối chiếu bằng bằng chứng, bạn có thể kết nối dữ liệu hạ tầng mà vẫn giữ rõ ranh giới giữa từng máy và từng dịch vụ.