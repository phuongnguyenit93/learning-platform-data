# Thu thập JMX bằng JMXFetch

Một ứng dụng Java có CPU bình thường nhưng số thread tăng dần hoặc thời gian xử lý xấu đi cùng áp lực bộ nhớ. Metrics hạ tầng giúp thấy trạng thái máy, còn dữ liệu JVM và các thành phần Java có thể cần được đọc qua JMX.

**JMXFetch** là thành phần được Datadog sử dụng trong các luồng thu thập JMX được hỗ trợ để đọc dữ liệu MBean và chuyển thành metrics. Nó giúp đưa các chỉ số như thread, bộ nhớ, garbage collection hoặc trạng thái của hệ thống Java có MBean vào cùng ngữ cảnh quan sát.

Bài học giải thích đường thu thập, cấu hình chọn attribute, các điều kiện JMX/RMI và cách kiểm tra. Các ví dụ chỉ là phần cấu hình có phạm vi; yêu cầu bảo mật và tùy chọn kết nối phải được đối chiếu với JVM, integration và phiên bản Agent thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt JMX, MBean, attribute và JMXFetch.
- Mô tả đường dữ liệu từ JVM tới metrics Datadog.
- Nhận diện nhu cầu Java runtime ở nơi chạy bộ thu thập.
- Viết một cấu hình chọn attribute số có tập giá trị hữu hạn.
- Phân biệt cổng RMI registry với địa chỉ kết nối mà registry quảng bá.
- Kiểm tra xác thực, TLS, quyền đọc và dữ liệu thu được.
- Kiểm soát số metric, cardinality và tải thu thập.

Bạn nên hiểu Java chạy trong JVM, Agent check có `init_config` và `instances`, và metric có thể mang tag. Bài học không yêu cầu mở JMX của dịch vụ production.

## 2. JMX cung cấp loại dữ liệu nào?

JMX, Java Management Extensions, là cơ chế quản lý và quan sát trong hệ sinh thái Java. JVM hoặc ứng dụng có thể đăng ký các MBean trong MBean server.

### MBean

MBean là đối tượng quản lý có tên và các thành phần được công bố. Tên đối tượng thường gồm domain và những cặp thuộc tính.

Ví dụ:

```text
java.lang:type=Threading
```

Ở đây:

- `java.lang` là domain.
- `type=Threading` mô tả đối tượng quản lý thread của JVM.

### Attribute

Attribute là một thuộc tính có thể được đọc từ MBean theo quyền và khả năng của nguồn. Ví dụ `ThreadCount` là số thread sống trong JVM tại thời điểm đọc theo ngữ nghĩa của chỉ số đó.

Một attribute số có thể được chuyển thành metric khi được cấu hình phù hợp.

### Operation

MBean cũng có thể công bố operation. Một số operation có tác động thay đổi trạng thái. Việc quan sát metrics không có nghĩa cần cho phép thực hiện mọi operation quản trị.

Thiết kế quyền thu thập phải dựa trên nhu cầu đọc thực tế. Không cấp quyền điều khiển rộng chỉ vì có một MBean không đọc được.

## 3. JMXFetch nằm ở đâu trong đường dữ liệu?

Có thể hình dung một mô hình Agent thu thập JMX như sau:

```mermaid
flowchart LR
    A[JVM ứng dụng: MBean server] -->|Kết nối JMX được cấu hình| B[JMXFetch trong môi trường Agent]
    C[Cấu hình instance và bộ chọn attribute] --> B
    B --> D[Pipeline metrics của Agent]
    D --> E[Datadog site và organization đích]
```

Cách giao tiếp nội bộ và đóng gói phụ thuộc triển khai. Điểm cần nhớ là có một thành phần đọc MBean, một cấu hình chuyển dữ liệu sang metric và một đường gửi tiếp tới Datadog.

### JVM nguồn khác runtime của bộ thu thập

Ứng dụng Java có JVM riêng. JMXFetch cũng cần môi trường Java phù hợp tại nơi nó chạy theo cách đóng gói được hỗ trợ.

Java đã có trong container ứng dụng không chứng minh container Agent có runtime mà JMXFetch cần. Với Agent container, chọn image hoặc cách cung cấp runtime hỗ trợ JMX theo triển khai. Không giả định mọi biến thể image có cùng thành phần.

Kiểm tra tương thích của runtime thu thập, phiên bản Agent và integration; không chỉ kiểm tra phiên bản Java của ứng dụng.

### JMX metrics khác APM traces

JMXFetch đọc trạng thái hoặc bộ đếm được MBean công bố. Nó không tự mô tả đường đi từng request, mọi method call hoặc toàn bộ lỗi nghiệp vụ.

APM tracing cần instrumentation phù hợp cho ứng dụng. Dữ liệu JMX bổ sung ngữ cảnh JVM để đối chiếu với độ trễ và lỗi quan sát qua APM.

## 4. Chọn integration có sẵn hay cấu hình JMX tùy chỉnh

Nếu công nghệ Java đã có integration phù hợp, ưu tiên kiểm tra cấu hình và danh sách metrics của integration đó. Nó có thể đã định nghĩa các MBean và attribute cần thu thập.

Cấu hình tùy chỉnh có ích khi ứng dụng công bố MBean riêng hoặc bạn có một nhu cầu chưa được bộ metric hiện có đáp ứng.

Trước khi thêm metric, xác định:

```text
Câu hỏi vận hành:
MBean chứa thông tin:
Attribute cần đọc:
Kiểu và đơn vị:
Alias metric:
Tag cần giữ:
Chu kỳ cần thiết:
```

Không đọc mọi MBean chỉ vì có thể liệt kê được. Một hệ thống Java có thể công bố rất nhiều đối tượng và thuộc tính không phục vụ mục tiêu vận hành hiện tại.

## 5. Cấu hình JMX tùy chỉnh tối thiểu về mặt ngữ nghĩa

Ví dụ sau chọn hai attribute số từ MBean quản lý thread:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: false
  conf:
    - include:
        domain: java.lang
        type: Threading
        attribute:
          ThreadCount:
            alias: lab.jvm.thread_count
            metric_type: gauge
          DaemonThreadCount:
            alias: lab.jvm.daemon_thread_count
            metric_type: gauge

instances:
  - host: jvm-lab.internal
    port: 9010
    user: jmx_monitor
    password: ENC[jmx_monitor_password]
    tags:
      - env:lab
      - service:java-jmx-lab
      - project:jmx-learning
```

Đây là đoạn minh họa cho cấu hình JMXFetch kiểu Agent check. Vị trí file, các tùy chọn TLS và cách khai báo nguồn phải theo integration cùng phiên bản đang dùng.

`ENC[jmx_monitor_password]` chỉ có tác dụng khi cơ chế secret backend đã được cấu hình phù hợp. Nó không tự tạo mật khẩu hoặc làm cho kết nối được mã hóa.

### Vai trò từng phần

| Phần | Ý nghĩa trong ví dụ |
| --- | --- |
| `is_jmx: true` | Xác định cấu hình sử dụng đường thu thập JMX tương ứng |
| `collect_default_metrics: false` | Ví dụ tập trung vào bộ chọn tùy chỉnh thay vì thêm bộ mặc định |
| `conf` | Danh sách quy tắc chọn MBean và attribute |
| `domain`, `type` | Chọn đối tượng thuộc phạm vi cần đọc |
| `attribute` | Chọn thuộc tính và cách chuyển thành metric |
| `alias` | Tên metric dùng để nhận diện dữ liệu gửi đi |
| `metric_type: gauge` | Biểu diễn giá trị tức thời theo ngữ nghĩa hai chỉ số thread |
| `instances` | Các nguồn JMX và thông tin kết nối riêng |

Không chuyển tùy tiện các tùy chọn giữa `init_config` và `instances`. Vị trí được hỗ trợ phụ thuộc schema và ý nghĩa cấu hình.

### Chọn loại metric theo ngữ nghĩa

Số thread sống là một giá trị có thể tăng hoặc giảm, nên gauge phù hợp với câu hỏi trong ví dụ. Một bộ đếm tích lũy từ khi JVM khởi động có ngữ nghĩa khác và cần được xử lý đúng, kể cả khi JVM restart.

Không chọn loại metric chỉ vì attribute là số. Cần biết đó là giá trị tức thời, tổng tích lũy, thời lượng hay một đại lượng khác.

## 6. Attribute đơn giản khác dữ liệu phức hợp

Không phải mọi attribute đều là một số đơn giản. JMX có thể trả về chuỗi, dữ liệu phức hợp, bảng hoặc kiểu đặc thù.

Ví dụ thông tin bộ nhớ có thể gồm nhiều trường như used, committed và max. Cách chọn trường con và tạo metric cần theo khả năng cấu hình của JMXFetch.

Trước khi cấu hình:

1. Xác định MBean và attribute thực sự tồn tại.
2. Kiểm tra kiểu dữ liệu và đơn vị.
3. Xác định trường con cần dùng nếu dữ liệu phức hợp.
4. Chọn alias và metric type phù hợp.
5. Xác nhận output bằng dữ liệu mẫu.

Không ép một chuỗi trạng thái thành gauge hoặc coi một đối tượng phức hợp là một giá trị duy nhất khi chưa hiểu schema.

## 7. Kết nối JMX từ xa thường liên quan RMI

Một kết nối JMX/RMI có thể gồm nhiều bước hơn việc mở một cổng:

```text
Bộ thu thập kết nối tới RMI registry
        ↓
Nhận thông tin đích của JMX connector
        ↓
Kết nối tới địa chỉ và cổng được quảng bá
        ↓
Thực hiện xác thực, thiết lập bảo vệ phù hợp và đọc MBean
```

Bạn có thể kết nối được registry nhưng vẫn không đọc được dữ liệu nếu địa chỉ được quảng bá không truy cập được từ nơi JMXFetch chạy.

### Những cấu hình định tuyến thường phải hiểu

Các JVM có cơ chế quản lý JMX từ xa có thể dùng những thuộc tính như:

```text
com.sun.management.jmxremote.port
com.sun.management.jmxremote.rmi.port
java.rmi.server.hostname
```

Các tên trên chỉ minh họa phần định tuyến; chúng không tạo một cấu hình bảo mật hoàn chỉnh. Cần bổ sung và kiểm tra xác thực, TLS, file quyền hoặc cơ chế quản trị phù hợp với JVM cùng môi trường.

`java.rmi.server.hostname` liên quan địa chỉ được quảng bá cho bên kết nối. Không coi nó là một quy tắc firewall hoặc mặc định là địa chỉ bind của mọi socket.

### Vấn đề thường gặp trong container

JVM có thể quảng bá tên hoặc địa chỉ chỉ có ý nghĩa bên trong container, trong khi JMXFetch chạy bên ngoài mạng đó. Một cổng được ánh xạ thành công chưa đủ nếu chặng tiếp theo dùng địa chỉ khác.

Cần kiểm tra:

- Hostname trong cấu hình instance được phân giải từ đâu?
- Registry nằm ở đâu?
- Connector quảng bá địa chỉ và cổng nào?
- Cả hai chặng có truy cập được từ JMXFetch không?
- Có NAT, proxy hoặc network policy nào ảnh hưởng không?

Không mở rộng bừa phạm vi truy cập để tránh hiểu RMI. Chọn cổng và địa chỉ có thể kiểm soát, rồi cấp đường mạng đúng nhu cầu.

## 8. Xác thực, TLS và quyền đọc là các điều kiện riêng

| Lớp | Cần xác nhận |
| --- | --- |
| Đường mạng | Nơi chạy JMXFetch tới được các địa chỉ và cổng cần thiết |
| Xác minh đích | Cấu hình TLS và chứng chỉ phù hợp với kết nối |
| Danh tính | Tài khoản hoặc cơ chế xác thực được JVM chấp nhận |
| Quyền | Danh tính được đọc các thuộc tính cần thiết |
| Cấu hình thu thập | Bộ chọn khớp MBean và chuyển dữ liệu đúng |

### Quyền quan sát không nên mở mọi operation

JMX là giao diện quản lý có thể bao gồm thao tác thay đổi trạng thái. Tài khoản thu thập cần quyền quan sát phù hợp, không phải quyền điều khiển rộng mặc định.

Một chế độ đọc cũng có thể cho thấy nhiều thông tin JVM. Cần đánh giá dữ liệu được công bố và ai được truy cập, thay vì coi “chỉ đọc” là không có rủi ro dữ liệu.

### TLS liên quan JVM của JMXFetch

Khi nguồn yêu cầu TLS, runtime thực hiện kết nối cần tin cậy chứng chỉ phù hợp và có cấu hình xác thực theo yêu cầu. Thêm chứng chỉ vào một container khác không tự sửa trust của JMXFetch.

Tên tùy chọn trust store, xác thực connector hoặc registry và cách cung cấp chúng phải theo integration cùng phiên bản. Không bỏ xác minh chứng chỉ để che lỗi chưa được khoanh vùng.

### Thông tin xác thực nguồn khác API key Datadog

Tài khoản JMX dùng để đọc JVM nguồn. API key Datadog dùng cho luồng gửi dữ liệu tới organization. Sai mật khẩu JMX không được giải quyết bằng cách thay API key Datadog.

Không in mật khẩu hoặc tham số secret vào log chẩn đoán. Dùng tên tham chiếu secret và nội dung lỗi đã che thông tin nhạy cảm.

## 9. Kiểm tra trạng thái JMXFetch

Trên triển khai phù hợp, bắt đầu với trạng thái Agent:

```bash
sudo datadog-agent status
```

Tìm phần liên quan JMXFetch hoặc các instance JMX theo output của phiên bản. Cần trả lời:

- Thành phần thu thập có khởi tạo được runtime không?
- Instance có được nhận diện và kết nối không?
- Có lỗi xác thực, TLS hoặc RMI không?
- Số metric và dữ liệu thu được có phù hợp với bộ chọn không?
- Có giới hạn hoặc warning ảnh hưởng dữ liệu không?

Không dùng việc CPU metrics của host còn xuất hiện làm bằng chứng JMXFetch hoạt động. Đó có thể là một pipeline khác.

### Các lệnh liệt kê hỗ trợ chẩn đoán

Một số phiên bản Agent cung cấp nhóm lệnh JMX để xem các bean hoặc attribute được chọn. Có thể kiểm tra các tùy chọn được hỗ trợ trước:

```bash
sudo datadog-agent jmx --help
```

Ví dụ các thao tác thường gặp trong nhóm lệnh:

```bash
sudo datadog-agent jmx list matching
sudo datadog-agent jmx list collected
```

Cú pháp và lựa chọn phạm vi check cần theo phiên bản đang sử dụng. Những lệnh này có thể thực hiện kết nối và đọc dữ liệu nguồn; không xem chúng như thao tác chỉ đọc một file trạng thái cục bộ.

Danh sách MBean hoặc attribute có thể chứa thông tin nội bộ. Chỉ thu thập phạm vi cần thiết và kiểm tra nội dung trước khi chia sẻ.

### Matching khác collected

Một bộ chọn khớp đối tượng chưa chắc mọi attribute đã được đọc và chuyển thành metric thành công. Cần phân biệt:

```text
Đối tượng có tồn tại?
→ Bộ chọn có khớp?
→ Attribute có đọc được?
→ Kiểu dữ liệu có được xử lý?
→ Metric có được tạo và gửi?
```

Nếu không có metric, hãy xác định chặng cuối đã có bằng chứng thay vì đổi nhiều tùy chọn cùng lúc.

## 10. Xác nhận dữ liệu ở Datadog

Với ví dụ cấu hình, tìm các metric:

```text
lab.jvm.thread_count
lab.jvm.daemon_thread_count
```

Chọn đúng organization, site và khoảng thời gian. Đối chiếu tag như:

```text
env:lab
service:java-jmx-lab
project:jmx-learning
```

Không kỳ vọng số thread có một giá trị cố định. Nó phụ thuộc JVM, thư viện, thread pool và hoạt động lab.

Để kiểm tra độ mới, quan sát mẫu dữ liệu trong cửa sổ phù hợp với chu kỳ thu thập. Một biểu đồ còn giá trị cũ hoặc có nội suy chưa đủ để xác nhận lần đọc mới thành công.

Nếu instance đã đọc được dữ liệu nhưng không thấy metric, kiểm tra chuyển tiếp, tên alias, tag, quyền xem và bộ lọc. Nếu alias mới được triển khai, dữ liệu cũ có thể vẫn mang tên trước đó.

## 11. Cardinality và giới hạn số metric

MBean có thể được tạo theo từng cache, queue, tenant hoặc đối tượng ứng dụng. Wildcard quá rộng có thể thu rất nhiều attribute và đưa các giá trị động thành tag hoặc ngữ cảnh metric.

Trước khi mở rộng bộ chọn:

- Có bao nhiêu MBean khớp trong điều kiện bình thường?
- Số đối tượng có tăng theo người dùng hoặc request không?
- Mỗi đối tượng tạo bao nhiêu metric?
- Những thuộc tính nào trở thành chiều dữ liệu?
- Integration hoặc cấu hình có giới hạn số metric nào cần biết không?

Giới hạn và cách xử lý tùy integration cùng phiên bản. Kiểm tra trạng thái và tài liệu của cấu hình đang dùng, không dựa vào một con số chung cho mọi nguồn.

### Ví dụ một lựa chọn cần cân nhắc

Một MBean riêng cho mỗi request có tên chứa `request_id`. Thu mọi thuộc tính từ mọi bean đó có thể tạo danh mục thay đổi liên tục. Với metrics vận hành, thường nên công bố số lượng, thời lượng hoặc trạng thái đã tổng hợp theo tập chiều hữu hạn.

Chi tiết từng request thích hợp hơn với tracing hoặc logs được thiết kế cho mục đích đó, theo quyền và chính sách dữ liệu tương ứng.

## 12. Tải thu thập và ý nghĩa các chỉ số JVM

Đọc JMX sử dụng tài nguyên ở cả nguồn và bộ thu thập. Chu kỳ ngắn, nhiều MBean hoặc attribute có cách tính đắt có thể làm tăng tải.

Chọn chu kỳ theo freshness cần thiết và khả năng nguồn. Đo tác động trong điều kiện đại diện thay vì bật toàn bộ bộ chọn trên hệ thống thật ngay từ đầu.

### Một số cách đọc cần giữ bối cảnh

| Quan sát | Điều nên kiểm tra thêm |
| --- | --- |
| Thread count tăng | Lưu lượng, thread pool, loại thread và xu hướng theo thời gian |
| Heap used cao | Cách JVM dùng bộ nhớ, GC và mức sử dụng sau các chu kỳ phù hợp |
| Bộ đếm GC tăng | Đơn vị, loại bộ đếm, thời gian JVM chạy và tác động tới request |
| Metric đột ngột giảm về giá trị ban đầu | JVM có restart hoặc nguồn thu thập có thay đổi không? |

Một giá trị heap cao không tự chứng minh memory leak. Số thread lớn không tự chứng minh deadlock. JMX cung cấp bằng chứng để đặt và kiểm tra giả thuyết, cần đối chiếu với logs, traces và điều kiện ứng dụng.

## 13. Bảng khoanh vùng lỗi

| Hiện tượng | Chặng cần xem xét |
| --- | --- |
| JMXFetch không khởi tạo | Java runtime ở môi trường Agent, cấu hình và tương thích |
| Không kết nối được registry | Host, port, DNS và đường mạng từ JMXFetch |
| Kết nối registry rồi lỗi chặng sau | Địa chỉ hoặc cổng RMI được quảng bá và khả năng truy cập |
| Bị từ chối xác thực | Tài khoản JMX, secret có hiệu lực và cơ chế xác thực |
| Lỗi chứng chỉ | Trust và cấu hình TLS của runtime kết nối |
| Kết nối được nhưng không có attribute cần đọc | MBean tồn tại, bộ chọn, quyền và phiên bản nguồn |
| Attribute khớp nhưng không tạo metric | Kiểu dữ liệu, quy tắc chuyển đổi, giới hạn và warning |
| Có dữ liệu cục bộ nhưng Datadog trống | Pipeline gửi, alias, site, organization, thời gian và tag |
| Số metric tăng bất ngờ | Wildcard, MBean động và các chiều phát sinh |

Mỗi dòng là hướng kiểm tra, không phải kết luận tự động. Một lỗi có thể liên quan nhiều yếu tố, chẳng hạn vừa quảng bá địa chỉ sai vừa thiếu trust chứng chỉ.

## 14. Bài tập thực hành tư duy

Một ứng dụng có MBean `java.lang:type=Threading`. Agent ở container riêng. Người học cấu hình host bằng `localhost`, Agent có CPU metrics nhưng JMXFetch không có metric. Sau khi đổi host, kết nối registry được nhưng connector trả địa chỉ nội bộ không truy cập được.

Hãy trả lời:

1. Vì sao CPU metrics không xác nhận JMXFetch hoạt động?
2. `localhost` có ý nghĩa gì ở container Agent?
3. RMI có những chặng kết nối nào cần kiểm tra?
4. Cần xác định địa chỉ quảng bá ở đâu và từ góc nhìn nào?
5. Những điều kiện xác thực, TLS và quyền đọc nào còn phải kiểm tra?
6. Làm sao xác nhận `ThreadCount` được chọn và chuyển thành đúng metric?
7. Bằng chứng nào xác nhận dữ liệu đã tới đúng organization?

Tiếp theo, giả sử người học thay bộ chọn hẹp bằng wildcard toàn bộ MBean. Nêu ba điều cần đánh giá trước khi áp dụng: số metric, cardinality và tải nguồn.

Bài làm đạt yêu cầu khi không mở quyền hoặc mạng rộng chỉ để vượt lỗi, kiểm tra runtime ở nơi thu thập và phân biệt từng chặng trước khi kết luận.

## 15. Mẫu ghi nhận cấu hình JMX

```text
Ứng dụng / JVM / môi trường:
Agent và integration:
Runtime chạy JMXFetch:

Nguồn JMX:
Registry và connector:
Địa chỉ quảng bá:
Cơ chế TLS / xác thực:
Danh tính quan sát và tham chiếu secret:

MBean / attribute được chọn:
Kiểu và đơn vị:
Alias và metric type:
Tag cần giữ:
Chu kỳ và số metric dự kiến:

Bằng chứng kết nối:
Bằng chứng attribute được thu thập:
Bằng chứng metric tại Datadog:
Giới hạn hoặc khoảng trống còn tồn tại:
```

Không ghi password, API key hoặc thông tin nhạy cảm của MBean vào biểu mẫu. Dùng mã tham chiếu và mô tả đủ để người có quyền tái hiện phép kiểm tra.

## 16. Tự kiểm tra

1. JMX, MBean, attribute và JMXFetch có vai trò gì trong đường thu thập?
2. Vì sao Java trong container ứng dụng chưa đủ để xác nhận môi trường JMXFetch sẵn sàng?
3. JMX metrics khác tracing từng request như thế nào?
4. Vì sao mở một cổng registry chưa chắc đủ cho kết nối JMX/RMI?
5. `java.rmi.server.hostname` cần được hiểu theo vai trò nào?
6. Matching attribute khác đọc và tạo metric thành công ra sao?
7. Vì sao phải chọn metric type theo ngữ nghĩa thay vì chỉ theo kiểu số?
8. Wildcard MBean có thể tác động đến cardinality và tải như thế nào?
9. Cần dữ liệu gì thêm trước khi kết luận heap cao là memory leak?

Hãy trả lời theo chuỗi: MBean nguồn, kết nối JMX, cấu hình chọn attribute, metric được tạo và dữ liệu mới tại Datadog. Cách nhìn này giúp bổ sung góc quan sát JVM mà vẫn kiểm soát quyền, khối lượng và ý nghĩa dữ liệu.
