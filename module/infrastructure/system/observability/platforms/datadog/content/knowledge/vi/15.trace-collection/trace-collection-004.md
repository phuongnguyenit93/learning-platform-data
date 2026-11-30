# Kết nối ứng dụng với Trace Agent

Để có trace trong Datadog APM, ứng dụng phải tạo spans và chuyển dữ liệu đến đường tiếp nhận tracing được cấu hình. Trong mô hình thông dụng của bài học, tracer trong ứng dụng gửi đến thành phần Trace Agent thuộc triển khai Datadog Agent; Agent tiếp tục chuyển dữ liệu đến Datadog.

Một Agent đang chạy chưa chứng minh tracer đã khởi tạo. Một kết nối TCP tới cổng nhận được mở cũng chưa chứng minh request đã tạo span. Ngược lại, tracer báo tạo span chưa đủ nếu nó đang gửi đến loopback của sai container.

Bài học hướng dẫn xác định đúng địa chỉ, cấu hình hai phía và kiểm chứng từng ranh giới bằng một thao tác thử. Các ví dụ tập trung vào đường qua Agent, không phải mô hình gửi agentless hoặc mọi cách xuất OpenTelemetry có thể có.

## 1. Tách hai đường kết nối

```mermaid
flowchart LR
    R[Request hoặc tác vụ trong ứng dụng] --> T[Tracer tạo và hoàn tất spans]
    T -->|Giao thức tracing phù hợp| A[Trace Agent]
    A -->|Đường gửi đi Datadog| D[Datadog APM]
    D --> Q[Truy vấn trace theo quyền và chính sách dữ liệu]
```

| Đường | Cấu hình chính cần xác định |
| --- | --- |
| Ứng dụng → Trace Agent | Tracer, địa chỉ/cổng hoặc socket, giao thức, khả năng kết nối |
| Agent → Datadog | Site, thông tin xác thực Agent, endpoint, proxy/TLS và mạng |

Thông thường tracer không cần API key Datadog chỉ để gửi đến Trace Agent cục bộ/nội bộ trong mô hình này. Khóa và site thuộc đường gửi của Agent. Không đưa khóa vào log, trace tag hoặc URL ứng dụng để chữa một lỗi địa chỉ.

### 1.1. Trace Agent khác DogStatsD

DogStatsD thường dùng đầu nhận UDP 8125 cho metric theo cấu hình tương ứng. Trace Agent thường nhận dữ liệu tracer qua TCP/HTTP ở cổng 8126 hoặc một cơ chế socket được hỗ trợ.

Gửi tracer đến cổng DogStatsD hoặc gửi thông điệp DogStatsD đến đầu nhận APM không tạo ra cùng loại dữ liệu. Cổng cụ thể có thể đổi, nên xác nhận trên triển khai thực tế.

### 1.2. Cổng nội bộ không phải cổng intake của Datadog

Cổng 8126 trong ví dụ là đầu nhận giữa ứng dụng và Agent. Nó không có nghĩa Agent gửi trace ra Internet ở cổng đó. Các endpoint gửi lên Datadog có tuyến và cấu hình riêng theo site/tính năng.

Không chỉ mở một đường rồi kết luận cả pipeline đã kết nối.

## 2. Điều kiện đầu vào

Cần có:

- Một ứng dụng lab có thao tác được phép tạo và quan sát.
- Tracer hoặc phương pháp instrumentation hỗ trợ runtime/framework đang dùng.
- Một Datadog Agent với khả năng APM phù hợp.
- Địa chỉ đầu nhận mà ứng dụng thực sự có thể tiếp cận.
- Agent gửi được tới đúng organization/site Datadog.
- Quyền xem APM và một khoảng thời gian thử rõ ràng.

Dùng ngữ cảnh ví dụ:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

Giữ giá trị ổn định để tìm dữ liệu. Không tạo tên service mới cho mỗi request hoặc container ID.

### Ứng dụng phải thực sự được instrument

Một HTTP app tự chạy không tự tạo spans chỉ vì Agent đã có APM. Tùy ngôn ngữ, cần nạp thư viện trước ứng dụng, thêm startup option hoặc dùng cơ chế injection được hỗ trợ.

Có tracer trong dependency manifest cũng chưa chứng minh nó đã được khởi tạo đúng lúc. Kiểm tra tiến trình thực tế, startup và một thao tác mà tracer có thể quan sát.

## 3. Cấu hình đầu nhận tại Agent

Một phần `datadog.yaml` minh họa:

```yaml
apm_config:
  enabled: true
```

Trong cách triển khai Agent bằng biến môi trường hỗ trợ, thiết lập tương ứng có thể là:

```text
DD_APM_ENABLED=true
```

Đây không phải cấu hình cài Agent đầy đủ. Agent vẫn cần site, xác thực, quyền và đường mạng phù hợp.

### 3.1. Local traffic và non-local traffic

Nếu ứng dụng ở cùng phạm vi mạng với Agent, loopback có thể đủ. Nếu tracer ở container/máy khác, đầu nhận cần lắng nghe theo phạm vi được thiết kế.

Một phần cấu hình cho trường hợp nhận ngoài loopback:

```yaml
apm_config:
  enabled: true
  apm_non_local_traffic: true
```

Dạng biến môi trường thường dùng ở triển khai hỗ trợ:

```text
DD_APM_ENABLED=true
DD_APM_NON_LOCAL_TRAFFIC=true
```

Bật non-local không tự tạo route, publish port hoặc vượt firewall. Nó cũng có thể mở phạm vi tiếp cận rộng hơn, nên kết hợp với mạng nội bộ và chính sách chỉ cho những nguồn cần thiết kết nối.

Không cần công bố cổng nhận tracing ra Internet để thực hiện bài học.

### 3.2. Thay đổi phải vào đúng môi trường Agent

Biến đặt trong terminal của người học không tự áp dụng cho Agent chạy như service hoặc trong container khác. Cập nhật tại nguồn quản lý Agent, rồi áp dụng theo cơ chế triển khai hỗ trợ.

Sau thay đổi, kiểm tra trạng thái runtime. Một bản YAML trong repository chưa chứng minh Agent đã nạp giá trị đó.

### 3.3. Cổng hoặc socket có thể khác ví dụ

Nếu tổ chức đã đổi cổng hoặc sử dụng Unix domain socket, tracer phải nhận đúng thông số tương ứng. Đừng thêm một Agent thứ hai ở cổng mặc định chỉ vì chưa kiểm tra cấu hình hiện có.

## 4. Cấu hình tracer phía ứng dụng

Nhiều thư viện Datadog hỗ trợ các thiết lập ngữ cảnh và địa chỉ Agent, nhưng phạm vi cùng độ ưu tiên cần được xác nhận theo ngôn ngữ/phiên bản.

Ví dụ cho một tracer hỗ trợ URL endpoint:

```text
DD_SERVICE=learning-checkout-api
DD_ENV=lab
DD_VERSION=lab-v1
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

Địa chỉ trên chỉ đúng khi `127.0.0.1` từ ứng dụng trỏ tới đầu nhận Agent mong muốn. Không dùng nó nguyên vẹn cho hai container ở các network namespace khác nhau.

### 4.1. URL là địa chỉ Agent, không phải site Datadog

`DD_TRACE_AGENT_URL` trong ví dụ chỉ đầu nhận tracer. Không thay bằng URL giao diện web Datadog hoặc tự nối đường dẫn intake theo suy đoán.

Site của Agent giải quyết điểm đến phía sau. Hai cấu hình thuộc hai chặng khác nhau.

### 4.2. Host và port là một cách biểu diễn khác

Một số tracer hỗ trợ `DD_AGENT_HOST` và biến cổng tracing tương ứng. Nếu sử dụng cách này, xác nhận thư viện đọc biến nào, cổng mặc định và cách giải quyết khi đồng thời có URL đầy đủ.

Tránh đặt nhiều cách khai báo mâu thuẫn rồi đoán biến nào thắng. Chọn một nguồn cấu hình rõ và đọc startup diagnostics khi được hỗ trợ.

### 4.3. Biến môi trường không thay bước nạp tracer

Ví dụ với Java, một cách nạp tracer là JVM startup option:

```bash
java -javaagent:/opt/tracing/dd-java-agent.jar -jar /opt/app/application.jar
```

Đường dẫn là ví dụ, phải trỏ tới artifact đã được cấp và phiên bản phù hợp. Các biến service/env/version/Agent URL cần được đưa vào môi trường của tiến trình Java theo cơ chế tracer hỗ trợ.

Không tải một artifact không xác định trong mỗi lần khởi động rồi coi môi trường đã có phiên bản tái tạo được. Việc quản lý thư viện tracing là một phần riêng của triển khai ứng dụng.

Các runtime khác có cách khởi tạo khác. Không dùng option Java cho Node.js, Python hoặc .NET chỉ vì cùng gửi tới Agent.

## 5. Trường hợp ứng dụng và Agent cùng host

Mô hình đơn giản:

```text
Ứng dụng trên host
  → http://127.0.0.1:8126
  → Trace Agent trên cùng host
```

Điều cần kiểm tra:

1. Agent có APM được bật.
2. Đầu nhận đang lắng nghe đúng cổng/địa chỉ.
3. Tracer được nạp trong tiến trình ứng dụng.
4. Ứng dụng không chạy trong môi trường mạng khác với giả định.
5. Không có proxy hoặc cấu hình endpoint làm đổi đường cục bộ ngoài ý định.

Một máy có VM, container hoặc môi trường cô lập vẫn có nhiều phạm vi loopback. “Cùng máy vật lý” không đủ để kết luận `localhost` là cùng điểm đến.

### Phép kiểm tra endpoint nếu được hỗ trợ

Với Trace Agent có endpoint thông tin tương ứng và curl trong môi trường được phép:

```bash
curl --fail --max-time 3 http://127.0.0.1:8126/info
```

Kết quả giúp kiểm tra đường tới đầu nhận và thông tin nó cung cấp. Nó không tạo trace và chưa chứng minh ứng dụng gửi đúng payload hoặc Agent gửi lên Datadog thành công.

Nếu endpoint không được bản triển khai cung cấp, dùng công cụ trạng thái/chẩn đoán phù hợp. Không coi một đường dẫn không có là bằng chứng mọi tracing đều hỏng.

## 6. Trường hợp Docker: dùng địa chỉ từ container ứng dụng

Giả sử ứng dụng và Agent là hai container trên mạng cho phép giao tiếp:

```text
app container
  → tên DNS nội bộ của Agent:8126
  → Agent container
```

Ví dụ phần cấu hình ứng dụng:

```yaml
environment:
  DD_SERVICE: learning-checkout-api
  DD_ENV: lab
  DD_VERSION: lab-v1
  DD_TRACE_AGENT_URL: http://datadog-agent:8126
```

`datadog-agent` phải là tên có thể phân giải trên mạng mà ứng dụng tham gia. Đây chỉ là phần môi trường ứng dụng, chưa phải file Compose đầy đủ.

### 6.1. Agent cần nhận kết nối từ container khác

Đầu nhận, mạng và chính sách cần phù hợp. Nếu chỉ lắng nghe loopback trong container Agent, tên DNS đúng vẫn chưa đủ.

Không mặc định `ports` publish ra host là yêu cầu bắt buộc cho hai container cùng mạng. Phân biệt đường giao tiếp nội bộ với công bố cổng trên host.

### 6.2. Ứng dụng trên host, Agent trong container

Đường đi khác với hai container cùng mạng. Nếu dùng cổng được publish, xác nhận host port, địa chỉ bind và cổng trong container đúng theo thiết kế.

Tránh dùng một hostname đặc biệt của một nền tảng Docker như giả định phổ quát cho mọi OS/môi trường. Xác định địa chỉ có thể truy cập từ chính nơi ứng dụng chạy.

### 6.3. Agent trên host, ứng dụng trong container

`127.0.0.1` trong ứng dụng thường là container đó. Cần cách tiếp cận host được nền tảng/mạng hỗ trợ và đầu nhận Agent phù hợp.

Kiểm tra từ container ứng dụng hoặc một vị trí có cùng ngữ cảnh mạng, không chỉ từ terminal host.

## 7. Trường hợp Kubernetes: chọn mô hình tiếp cận Agent

Các triển khai có thể dùng địa chỉ node, socket hoặc cơ chế service/injection được hỗ trợ. Không trộn những phần của nhiều mô hình mà chưa có bản đồ mạng.

### 7.1. Tracer gửi tới Agent trên node

Một phương án cung cấp IP node cho container ứng dụng qua Downward API:

```yaml
env:
  - name: DD_AGENT_HOST
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: DD_SERVICE
    value: learning-checkout-api
  - name: DD_ENV
    value: lab
  - name: DD_VERSION
    value: lab-v1
```

Ví dụ giả định tracer hỗ trợ host này và cổng tracing phù hợp đã được xác định. Agent phải thực sự tiếp cận được qua node IP theo cấu hình mạng/port và phạm vi nhận tương ứng.

`status.hostIP` không tự mở cổng Agent. Cần kiểm tra cách Agent được cài, chính sách mạng và đường traffic từ Pod.

### 7.2. Dùng service nội bộ

Nếu thiết kế dùng Kubernetes Service làm đích, cần biết service chọn Workers/Agents nào, cổng nào và mô hình đó có được cấu hình hỗ trợ không.

Một tên DNS phân giải được chưa chứng minh backend Agent sẵn sàng nhận. Không tự đưa một service cân bằng tải vào hệ thống chỉ để thay mọi node-local route nếu chưa hiểu thiết kế thu thập.

### 7.3. Admission/injection

Một cơ chế admission hoặc injection được triển khai có thể hỗ trợ đưa cấu hình/instrumentation vào workload. Cần kiểm tra Pod thực tế được tạo, biến môi trường, mount và startup, không chỉ annotation/template nguồn.

Thư viện đã được inject vẫn cần request hoặc tác vụ được instrument để tạo spans. Kiểm tra từng chặng như mô hình thủ công.

## 8. Dùng Unix domain socket khi phù hợp

Một số tracer và triển khai Agent hỗ trợ Unix domain socket cho tracing. URL phía ứng dụng có thể có dạng:

```text
unix:///var/run/datadog/apm.socket
```

Chỉ sử dụng khi tracer, Agent và môi trường hỗ trợ cơ chế đó. Đường dẫn trong ví dụ không tự tồn tại.

Cần xác nhận:

- Agent tạo socket tại vị trí được cấu hình.
- Ứng dụng nhìn thấy đúng socket qua filesystem/mount.
- Quyền của tiến trình ứng dụng cho phép kết nối.
- Hai phía có cùng cách hiểu đường dẫn trong môi trường riêng.
- Cấu hình socket được đưa vào nguồn triển khai chuẩn.

Không truyền một URL `unix://` cho thư viện chỉ hỗ trợ TCP rồi kỳ vọng nó tự chuyển giao thức. Kiểm tra chẩn đoán endpoint thực tế của tracer.

Socket cũng không tự bảo đảm dữ liệu cuối cùng đã được giữ ở Datadog. Chặng Agent→Datadog vẫn cần kiểm chứng.

## 9. Kiểm tra từ nguồn tới trace có thể tìm

```mermaid
flowchart TD
    A[Ứng dụng có thao tác được instrument] --> B[Tracer khởi tạo đúng]
    B --> C[Địa chỉ nhận đúng và kết nối được]
    C --> D[Trace Agent nhận dữ liệu]
    D --> E[Agent chuyển tiếp tới Datadog]
    E --> F[Trace phù hợp còn khả dụng để query]
```

### Bước 1: tạo một thao tác hữu hạn

Ghi thời gian, service/env/version và endpoint hoặc job được thử. Tạo vài request tổng hợp thay vì tải vô hạn.

Không phải endpoint nào cũng được tracer quan sát hoặc giữ theo cùng cách. Chọn thao tác có instrumentation được hỗ trợ và không bị loại theo cấu hình đã biết.

### Bước 2: kiểm tra tracer đã hoạt động

Đọc startup hoặc chẩn đoán theo khả năng thư viện: phiên bản, service, endpoint Agent và lỗi gửi nếu có. Hạn chế bật chi tiết trong phạm vi và thời gian cần thiết.

Không in toàn bộ environment hoặc headers chứa bí mật để chẩn đoán một biến endpoint.

### Bước 3: kiểm tra mạng/giao thức

Xác định hostname có phân giải, cổng có kết nối và endpoint đúng loại. Một TCP handshake chỉ chứng minh một lớp, không xác nhận payload tracing được xử lý.

Với UDS, kiểm tra socket, mount và quyền. Với container/Kubernetes, kiểm tra từ đúng network/filesystem context.

### Bước 4: kiểm tra Trace Agent

Với Agent Linux thông dụng:

```bash
sudo datadog-agent status
```

Xem phần APM/trace receiver cùng các lỗi gửi liên quan theo thông tin bản triển khai cung cấp. Cách gọi khác ở Windows/container.

Nếu môi trường có nhiều ứng dụng, bộ đếm tổng tăng không đủ chứng minh spans của lượt thử đã được nhận. Kết hợp service, thời gian và trace cụ thể khi khả năng chẩn đoán cho phép.

### Bước 5: tìm trong Datadog APM

Chọn đúng organization và môi trường, tìm service `learning-checkout-api`, khoảng thời gian thử và resource phù hợp.

Mở trace mới và xác nhận phiên bản, thao tác và thời gian. Dữ liệu cũ trong cửa sổ dài không chứng minh đường mới vẫn khỏe.

### Bước 6: ghi giới hạn

Trace có thể chịu lấy mẫu, lựa chọn lưu giữ, độ trễ và quyền. Không tìm thấy một request riêng chưa đủ chứng minh Agent không kết nối.

Ngược lại, một trace xuất hiện chỉ chứng minh trường hợp đó đi qua, không tự xác nhận mọi request hoặc mọi instance đều hoạt động.

## 10. Phân loại lỗi theo ranh giới

| Triệu chứng | Hướng kiểm tra ưu tiên |
| --- | --- |
| Không có dấu hiệu tracer khởi tạo | Thư viện, startup, thứ tự nạp và runtime hỗ trợ |
| Tracer báo connection refused | Địa chỉ/cổng, Agent lắng nghe và phạm vi nhận |
| Tracer timeout | DNS, route, network policy, proxy hoặc đầu nhận bận |
| Socket không tồn tại/permission denied | Agent socket config, mount và quyền ứng dụng |
| Có metrics host nhưng không có traces | Khả năng APM và đường tracer riêng |
| Agent nhận traces nhưng UI không thấy | Đường gửi lên Datadog, service/env, thời gian, sampling/lưu giữ và quyền |
| Một Pod có traces, Pod khác không | Cấu hình rollout, node/Agent, tracer và đường mạng từng nhóm |
| Service có tên sai | Cấu hình tracer hiệu lực và các lớp cấp danh tính |
| Traces của hai service rời nhau | Context propagation, không chỉ kết nối tới Agent |
| Log có request ID nhưng không liên kết trace | Log injection/parse; request ID không tự là trace ID |

Không sửa API key Agent để chữa lỗi tracer tới loopback sai, và không mở non-local traffic để chữa lỗi tracer chưa được nạp.

## 11. Proxy, TLS và chính sách kết nối

### 11.1. Đường cục bộ không nên vô tình qua proxy không phù hợp

Một ứng dụng có proxy môi trường hoặc thư viện HTTP có thể ảnh hưởng một số kết nối. Cần hiểu tracer xử lý proxy/ngoại lệ thế nào theo hỗ trợ.

Không suy mọi tracer đọc cùng biến proxy hoặc cùng kho CA. Kiểm tra đúng thành phần.

### 11.2. Tuyến Agent ra Datadog cần đúng endpoint

Metrics, logs và tracing có các thành phần/đường gửi liên quan riêng. Cho phép một endpoint web hoặc metrics không tự chứng minh traces được gửi.

Kiểm tra site, endpoint theo cấu hình và lỗi output tương ứng khi Trace Agent đã nhận dữ liệu.

### 11.3. Giữ phạm vi tiếp nhận cần thiết

Một đầu nhận mạng nội bộ cần được bảo vệ theo thiết kế môi trường. Không công bố rộng chỉ để bỏ qua một lỗi network policy chưa hiểu.

Nếu sử dụng các lớp TLS hoặc proxy bổ sung được hỗ trợ, xác nhận danh tính đích và chuỗi tin cậy; không bỏ xác thực làm cách sửa mặc định.

## 12. Buffer, flush và vòng đời ứng dụng

Tracer có thể gom spans và gửi bất đồng bộ. Một span được tạo chưa chắc đã hoàn tất hoặc được flush tại thời điểm người dùng kiểm tra.

Với job ngắn hoặc shutdown, cần tuân theo cơ chế vòng đời được thư viện hỗ trợ. Chọn thời gian chờ hữu hạn phù hợp, không để telemetry giữ ứng dụng vô hạn.

Không giả định mọi tracer lưu bền vững toàn bộ dữ liệu khi Agent mất kết nối. Buffer, retry và dữ liệu bị bỏ phụ thuộc thư viện, Agent cùng cấu hình.

Một thời gian chậm trước khi trace xuất hiện có thể gồm chờ hoàn tất span, flush, Agent xử lý, vận chuyển và khả năng query. Ghi thời điểm từng bằng chứng quan sát được thay vì hứa một độ trễ cố định.

## 13. Kết nối trace khác truyền ngữ cảnh phân tán

Hai ứng dụng cùng gửi được đến Agent có thể vẫn tạo hai traces riêng nếu ngữ cảnh không được truyền qua request/message.

```text
App A tạo spans và gửi Agent: hoạt động
App B tạo spans và gửi Agent: hoạt động
A gọi B nhưng context không nối: trace phân tán chưa hoàn chỉnh
```

Khi bài kết nối đã đạt, tiếp tục kiểm tra propagation và quan hệ parent ở các bài tracing phân tán. Không đổi mọi service về cùng một tên để làm hai traces có vẻ chung.

Tương quan logs cũng là một lớp riêng: cần chèn trace/span context vào logging và nhận diện đúng field. Không yêu cầu logs phải hoạt động mới có thể gửi trace, nhưng kết hợp chúng giúp điều tra tốt hơn.

## 14. Hồ sơ kết nối có thể bàn giao

| Mục | Nội dung cần ghi |
| --- | --- |
| Ứng dụng | Runtime, tracer version và cách nạp |
| Danh tính | Service/env/version |
| Vị trí tracer | Host/container/Pod và phạm vi mạng |
| Endpoint Agent | TCP URL hoặc socket thực tế, không chứa bí mật |
| Đầu nhận | Cấu hình APM và phạm vi lắng nghe |
| Đường gửi lên Datadog | Agent/site và chủ sở hữu cấu hình |
| Kiểm chứng | Thời gian, thao tác thử, dữ liệu mới và bằng chứng từng chặng |
| Giới hạn | Sampling, lưu giữ, các nhóm chưa được xác nhận |
| Vòng đời | Flush/shutdown và quy trình thay đổi |

Sau khi thay tracer, image, Agent hoặc mô hình mạng, chạy lại phép thử. Một kết nối đã được kiểm chứng trước đó có thể thay đổi theo rollout.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cài Agent rồi kỳ vọng app tự có traces | Không có nguồn spans | Nạp instrumentation đúng runtime |
| Dùng localhost giữa hai container | Gửi tới sai nơi | Địa chỉ theo network context ứng dụng |
| Nhầm 8125 và 8126 | Sai tín hiệu/giao thức | Phân biệt DogStatsD và Trace Agent |
| Bật non-local nhưng không có route | Kết nối vẫn lỗi | Xem đầu nhận cùng mạng/port/policy |
| Đặt biến ở shell khác tiến trình | Cấu hình không có hiệu lực | Cấp tại nguồn triển khai thực |
| Dùng site URL làm Agent URL | Gửi sai endpoint | Tách hai chặng kết nối |
| Metrics Agent khỏe được coi là APM khỏe | Bỏ sót đường tracing riêng | Xác nhận receiver và output traces |
| Một trace cũ được coi là bằng chứng mới | Không phát hiện đường đã ngừng | Tạo thao tác sau mốc thay đổi |
| Không có trace riêng được coi là mất toàn bộ | Bỏ qua sampling/lưu giữ/filter | Kết hợp bằng chứng từng chặng |

## 16. Bài thực hành kết nối ứng dụng

Trong môi trường được phép:

1. Vẽ tracer→Trace Agent→Datadog cùng vị trí từng tiến trình.
2. Xác nhận tracer hỗ trợ runtime và cách nạp thực tế.
3. Bật/xác nhận đầu nhận APM theo phạm vi đã chọn.
4. Chọn TCP hoặc UDS có hỗ trợ, cấp đúng cấu hình cho tiến trình ứng dụng.
5. Đặt service/env/version ổn định.
6. Kiểm tra kết nối từ context ứng dụng và trạng thái Agent.
7. Tạo một nhóm request/job tổng hợp hữu hạn.
8. Tìm trace mới trong Datadog và đối chiếu thao tác/thời gian.
9. Nêu một lỗi ở mỗi chặng và bằng chứng phân biệt nó.
10. Ghi giới hạn sampling/lưu giữ cùng các instance chưa xác nhận.

Bài học hoàn tất khi người học chứng minh spans được tạo trong ứng dụng, chuyển tới đúng Trace Agent và xuất hiện đúng ngữ cảnh trong Datadog. Tách hai đường kết nối và kiểm tra theo ranh giới giúp xử lý lỗi địa chỉ, instrumentation hoặc vận chuyển có căn cứ, trước khi mở rộng sang tương quan và tracing phân tán.