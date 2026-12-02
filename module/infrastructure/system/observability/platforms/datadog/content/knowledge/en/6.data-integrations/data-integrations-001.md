# Phân biệt Agent-based, API-based và cloud integration

Một hệ thống dùng Datadog có thể nhận metrics từ Agent trên máy, dữ liệu từ API của một dịch vụ bên ngoài và metadata từ nhà cung cấp cloud. Những đường tích hợp này khác nhau về vị trí bộ thu thập, quyền truy cập, nhịp cập nhật và loại bằng chứng có thể cung cấp.

Ba tên gọi Agent-based, API-based và cloud integration không tạo thành ba nhóm hoàn toàn tách biệt. Agent-based nhấn mạnh nơi thành phần thu thập chạy; API-based nhấn mạnh cơ chế giao tiếp; cloud integration nhấn mạnh miền nguồn dữ liệu. Một Agent check có thể gọi API, và một tích hợp cloud thường dùng API hoặc cơ chế chuyển tiếp của cloud.

Hiểu các góc phân loại giúp chọn đường thu thập phù hợp, không kỳ vọng một tích hợp tự cung cấp mọi tín hiệu và không bỏ sót một chặng khi chẩn đoán dữ liệu thiếu.

## 1. Bắt đầu từ ba câu hỏi

Trước khi chọn tên loại tích hợp, hãy hỏi:

1. **Dữ liệu cần lấy nằm ở đâu?** Bên trong host, trong ứng dụng, ở một API quản lý hay trong luồng sự kiện/log của nền tảng?
2. **Thành phần nào đọc hoặc nhận dữ liệu?** Agent, collector riêng, thành phần tích hợp của Datadog hay dịch vụ chuyển tiếp?
3. **Đường dữ liệu đi theo hướng nào?** Được kéo theo lịch, được đẩy khi phát sinh hay qua nhiều bước kết hợp?

Ví dụ:

```text
CPU của tiến trình Java
  → nguồn nằm trong môi trường chạy tiến trình
  → cần thành phần có khả năng đo ở phạm vi đó

Trạng thái một tài nguyên cloud
  → nguồn có thể là API/metrics của nhà cung cấp
  → cần tích hợp và quyền cloud phù hợp

Một span của request checkout
  → nguồn là quá trình thực thi ứng dụng
  → cần instrumentation hoặc cơ chế tracing tương ứng
```

Có tên một integration trong giao diện không tự chứng minh nguồn đã phát dữ liệu, quyền đã được cấp hoặc mọi loại tín hiệu đã được bật.

## 2. Agent-based integration

### 2.1. Cơ chế chính

Trong tích hợp dựa trên Agent, Datadog Agent hoặc thành phần thuộc triển khai Agent thực hiện việc thu thập/tiếp nhận và gửi dữ liệu đến Datadog.

```mermaid
flowchart LR
    S[Nguồn: OS, ứng dụng, database, file log] --> A[Datadog Agent và integration/check]
    A --> D[Datadog]
```

Nguồn có thể ở cùng máy hoặc được Agent truy cập qua mạng. Agent-based không có nghĩa mọi mục tiêu phải nằm trên chính host cài Agent.

Các ví dụ chức năng gồm:

- Đo dữ liệu host hoặc container.
- Chạy check đến database, cache, hàng đợi hoặc HTTP endpoint được hỗ trợ.
- Đọc file hoặc nguồn logs được cấu hình.
- Nhận custom metrics qua DogStatsD.
- Nhận dữ liệu tracing từ instrumentation theo cách triển khai được hỗ trợ.

### 2.2. Điều phải chuẩn bị

| Thành phần | Cần xác nhận |
| --- | --- |
| Agent | Được cài, chạy và quản lý phiên bản/cấu hình đúng |
| Integration/check | Có trong môi trường hoặc được cài theo yêu cầu |
| Nguồn | Đã bật endpoint/chức năng cần thu thập |
| Quyền cục bộ hoặc từ xa | Agent đọc được file, socket, endpoint hoặc dữ liệu cần thiết |
| Mạng đến nguồn | Địa chỉ và cổng đúng từ vị trí Agent |
| Mạng đi Datadog | Site, xác thực, proxy/TLS và endpoint tương ứng hoạt động |
| Ngữ cảnh | Host/container/service/env hoặc tag phù hợp |

Một Agent đang chạy không chứng minh check database đã kết nối được. Một check chạy được cũng chưa chứng minh dữ liệu đã đến đúng organization.

### 2.3. Điểm mạnh và giới hạn

Agent có thể quan sát gần workload, cung cấp dữ liệu mà API quản lý bên ngoài không có và dùng metadata của môi trường để làm giàu ngữ cảnh. Nó phù hợp với những nguồn cần đọc cục bộ hoặc giao tiếp từ mạng nội bộ.

Đổi lại, Agent là một thành phần phải vận hành: cài đặt, quyền, tài nguyên, mạng, cấu hình và nâng cấp. Trong môi trường tài nguyên ngắn hạn, cần thiết kế để nguồn kịp phát dữ liệu trước khi kết thúc.

Agent cũng không tự tạo mọi dữ liệu nghiệp vụ. Muốn có metric “đơn hàng đã thanh toán” hoặc span cho một đoạn nghiệp vụ tùy chỉnh, nguồn ứng dụng cần phát thông tin hoặc được instrument phù hợp.

## 3. API-based integration

### 3.1. API là phương thức giao tiếp

API-based có thể xuất hiện theo nhiều hướng. Hai mô hình quan trọng là kéo dữ liệu từ API nguồn và đẩy dữ liệu vào API tiếp nhận.

**Kéo từ API nguồn:**

```text
Thành phần tích hợp/collector
  → gọi API của dịch vụ nguồn
  → đọc, chuyển đổi dữ liệu
  → gửi hoặc đưa dữ liệu vào Datadog
```

**Đẩy vào API tiếp nhận:**

```text
Ứng dụng hoặc hệ thống ngoài
  → tạo payload
  → gọi API tiếp nhận được hỗ trợ
  → Datadog xử lý dữ liệu
```

Thành phần collector có thể chạy trong nền tảng Datadog, trong Agent hoặc trong hạ tầng của tổ chức tùy tích hợp. Vì vậy, cần đọc đường đi thực tế thay vì dùng từ API-based để kết luận “không có thành phần nào phải vận hành”.

### 3.2. Quyền tại hai phía khác nhau

Một đường API có thể liên quan đến:

- Quyền đọc dữ liệu của hệ thống nguồn.
- Quyền gửi hoặc thực hiện hành động ở Datadog.

API key Datadog không tự cấp quyền đọc dữ liệu cloud hay một dịch vụ SaaS. Token nguồn cũng không tự là thông tin xác thực hợp lệ để gửi dữ liệu vào mọi endpoint Datadog.

Cần xác định đúng loại thông tin xác thực theo API và thao tác. Quản lý chúng bằng cơ chế bí mật phù hợp, không đặt giá trị thật trong ví dụ, logs hoặc repository.

### 3.3. Những đặc điểm cần hiểu

| Đặc điểm | Câu hỏi cần trả lời |
| --- | --- |
| Lịch kéo dữ liệu | Bao lâu gọi API, dữ liệu nguồn được cập nhật khi nào? |
| Phân trang | Có đọc hết những trang cần thiết không? |
| Rate limit | Khi bị giới hạn thì chờ, retry hay bỏ dữ liệu thế nào? |
| Timestamp | Dùng thời điểm sự kiện nguồn hay thời điểm API được gọi? |
| Khoảng truy vấn | Có chồng lấn hoặc bỏ sót giữa các lần lấy không? |
| Retry | Có thể tạo bản sao không, cơ chế xử lý là gì? |
| Schema và đơn vị | Giá trị được chuyển đổi đúng kiểu và ý nghĩa không? |
| Phạm vi quyền | Tài nguyên hoặc dữ liệu nào thực sự được phép đọc? |

Một API trả thành công có thể chỉ chứa một phần tài nguyên do quyền hoặc bộ lọc. Không dùng HTTP thành công làm bằng chứng đã thu đủ toàn bộ phạm vi mong muốn.

### 3.4. Khi nào API-based hữu ích?

Các tình huống điển hình gồm dịch vụ được quản lý bên ngoài, hệ thống có API thống kê chính thức hoặc ứng dụng cần gửi dữ liệu theo API được hỗ trợ. Nó cũng phù hợp khi không thể hoặc không cần cài Agent tại nguồn.

Giới hạn nằm ở dữ liệu API cung cấp. Nếu API chỉ có số liệu tổng hợp theo khoảng, tích hợp không thể tái tạo chi tiết bên trong từng request chưa từng được nguồn cung cấp.

## 4. Cloud integration

### 4.1. Tích hợp theo miền nhà cung cấp cloud

Cloud integration kết nối Datadog với tài nguyên và dữ liệu của nền tảng cloud. Nó có thể giúp nhận metrics, sự kiện, metadata hoặc các loại dữ liệu khác theo khả năng và cấu hình của tích hợp.

```mermaid
flowchart LR
    C[Nền tảng cloud] --> M[API metrics và metadata]
    C --> L[Luồng logs hoặc sự kiện]
    M --> I[Tích hợp cloud/collector được cấu hình]
    L --> F[Cơ chế chuyển tiếp phù hợp]
    I --> D[Datadog]
    F --> D
```

Không phải mọi dữ liệu cloud đi qua một API duy nhất hoặc tự được thu ngay khi kết nối account. Logs có thể cần cấu hình chuyển tiếp riêng; các loại dữ liệu bổ sung có thể cần quyền, nguồn hoặc tính năng riêng.

### 4.2. Cloud integration thường dùng API, nhưng không chỉ có API

Quyền cloud, API metrics, cơ chế subscription, streaming hoặc forwarder có thể cùng tham gia. Từng nhà cung cấp và từng loại nguồn có cách triển khai khác nhau.

Vì vậy, phân loại cloud integration giúp biết nguồn thuộc cloud, còn bản đồ dữ liệu vẫn cần cho biết ai kéo/đẩy, chạy ở đâu và đi qua những chặng nào.

### 4.3. Ranh giới tài khoản và tài nguyên

Cần xác định:

- Cloud account, project hoặc subscription nào được kết nối.
- Region và loại tài nguyên nào thuộc phạm vi.
- Vai trò hoặc thông tin xác thực được sử dụng.
- Quyền đọc metrics, metadata, logs hoặc sự kiện cần thiết.
- Những bộ lọc chọn hoặc loại tài nguyên.
- Organization/site Datadog nhận dữ liệu.

Một tích hợp có quyền đọc một loại tài nguyên chưa chắc có quyền đọc loại khác. Có metadata của VM cũng chưa chứng minh đã nhận mọi metric của hệ điều hành trong VM đó.

### 4.4. Độ trễ dữ liệu cloud

Dữ liệu cloud có thể có nhịp công bố và độ phân giải riêng. Một metric được nhà cung cấp tổng hợp theo khoảng không nên được kỳ vọng có cùng độ chi tiết với một phép đo cục bộ có nhịp khác.

Khi tạo dashboard hoặc monitor, kiểm tra đơn vị, kiểu thống kê, cửa sổ và độ trễ quan sát thực tế. Một cửa sổ đánh giá quá sát hiện tại có thể chưa có dữ liệu đầy đủ dù tích hợp không bị lỗi.

### 4.5. Agent trên cloud và cloud integration bổ sung cho nhau

Một VM cloud có thể được quan sát bằng cả Agent và tích hợp cloud:

```text
VM cloud
├─ Dữ liệu hệ điều hành/tiến trình → Agent
└─ Dữ liệu/metadata từ nhà cung cấp → cloud integration
```

Hai nguồn có thể cùng mô tả CPU nhưng khác phạm vi, đơn vị hoặc cách tổng hợp. Bộ nhớ bên trong guest OS không nên được mặc định có sẵn trong mọi bộ metrics cloud mặc định.

Cần hiểu điểm giao nhau và khoảng trống để tránh coi một nguồn là thay thế hoàn toàn nguồn còn lại.

## 5. So sánh ba góc nhìn

| Tiêu chí | Agent-based | API-based | Cloud integration |
| --- | --- | --- | --- |
| Nhấn mạnh điều gì? | Thành phần Agent thu thập/tiếp nhận | Cách giao tiếp qua API | Nguồn và hệ sinh thái cloud |
| Bộ thu thập ở đâu? | Trong phạm vi triển khai Agent | Tùy tích hợp: Datadog, Agent hoặc collector riêng | Tùy loại dữ liệu và nhà cung cấp |
| Quyền thường cần | Đọc nguồn cục bộ/từ xa và gửi dữ liệu | Quyền API nguồn hoặc API tiếp nhận | Quyền cloud theo tài khoản/tài nguyên và loại dữ liệu |
| Nhịp dữ liệu | Theo check, nguồn phát hoặc cấu hình | Theo poll/push và giới hạn API | Theo nhịp nguồn cloud cùng đường thu thập |
| Dữ liệu gần runtime | Có thể có khi nguồn và tích hợp hỗ trợ | Chỉ khi API cung cấp hoặc nguồn chủ động gửi | Không tự có mọi chi tiết trong tiến trình |
| Thành phần phải vận hành | Agent và cấu hình liên quan | Tùy nơi collector chạy | Tích hợp, quyền và có thể cả thành phần chuyển tiếp |
| Có thể giao nhau không? | Có, check có thể gọi API | Có, API có thể là của cloud | Có, thường dùng API và có thể kết hợp Agent |

Mục đích của bảng là giúp hỏi đúng câu hỏi, không dùng để gắn mỗi nguồn vào duy nhất một ô.

## 6. Chọn đường tích hợp theo tín hiệu cần trả lời

### 6.1. Muốn biết sức khỏe của host hoặc tiến trình

Nếu câu hỏi là CPU, bộ nhớ tiến trình, filesystem hoặc dữ liệu từ môi trường chạy, Agent thường là một thành phần phù hợp khi nền tảng cho phép và tích hợp hỗ trợ.

Nếu chỉ cần thông tin tài nguyên do nhà cung cấp công bố, cloud integration có thể cung cấp một phần đáp án. Hãy kiểm tra nguồn có đại lượng cần thiết và độ phân giải phù hợp không.

### 6.2. Muốn biết hành vi của ứng dụng

Request đi qua đâu, đoạn nào chậm và lỗi nào xảy ra thường cần instrumentation, application logs hoặc custom metrics. Tích hợp cloud nhận diện VM không tự tạo spans cho một đoạn xử lý nghiệp vụ bên trong ứng dụng.

Đường tracing có thể dùng Agent hoặc một đường xuất được hỗ trợ khác. Cần xem cả nguồn tạo span và nơi tiếp nhận.

### 6.3. Muốn quan sát dịch vụ managed

Với database, load balancer, queue hoặc storage managed, cloud integration có thể cung cấp dữ liệu do nhà cung cấp phát. Nếu cần độ sâu khác, có thể cần integration chuyên biệt, quyền bổ sung hoặc một sản phẩm quan sát tương ứng.

Không cài Agent “vào bên trong” một dịch vụ managed khi nhà cung cấp không cung cấp phạm vi đó. Một check từ xa có thể kết nối tới dịch vụ được hỗ trợ, nhưng khả năng và quyền phải được xác định riêng.

### 6.4. Muốn quan sát một dịch vụ ngoài hạ tầng của mình

Nếu dịch vụ cung cấp API hoặc cơ chế sự kiện phù hợp, integration API/webhook hoặc collector tương ứng có thể là đường cần dùng. Dữ liệu chỉ sâu đến mức nguồn công bố và quyền cho phép.

Nếu cần kiểm tra trải nghiệm gọi dịch vụ từ một vị trí cụ thể, đó là một câu hỏi khác với đọc trạng thái do dịch vụ báo qua API. Có thể cần thêm một phương pháp kiểm tra phù hợp.

## 7. Các tình huống triển khai điển hình

### 7.1. Ứng dụng Java trên VM cloud

Một thiết kế có thể gồm:

| Câu hỏi | Nguồn phù hợp có thể dùng |
| --- | --- |
| VM có tồn tại và thuộc region nào? | Metadata/integration cloud |
| OS đang dùng bao nhiêu CPU và RAM? | Agent trên VM cùng dữ liệu được hỗ trợ |
| JVM có áp lực heap hoặc GC không? | Integration/runtime metrics phù hợp |
| Request chậm ở lời gọi nào? | APM instrumentation và đường tracing |
| Lỗi nghiệp vụ cụ thể là gì? | Application logs |

Các đường này cần chung danh tính đủ để liên hệ VM và service. Tên host tự đặt khác với định danh cloud có thể làm việc ghép ngữ cảnh khó hơn nếu không có metadata phù hợp.

### 7.2. Database managed

Cloud integration có thể cung cấp metrics tài nguyên và trạng thái mà nhà cung cấp hỗ trợ. Integration database từ xa có thể cung cấp thêm dữ liệu theo quyền và khả năng cụ thể.

Cần lập danh sách đại lượng cần quan sát trước khi cấp quyền. Một quyền đọc metrics cloud không đồng nghĩa có quyền chạy truy vấn quan sát trong database.

Các metrics có tên gần nhau cũng có thể đo khác phạm vi. Không cộng hoặc lấy trung bình dữ liệu từ hai tuyến chỉ vì đều ghi “connections” hoặc “CPU”.

### 7.3. Kubernetes trên cloud

Có thể tồn tại đồng thời:

- Agent ở phạm vi node/workload theo cách triển khai.
- Thành phần cấp cluster khi được dùng.
- Tích hợp cloud cho tài nguyên hạ tầng.
- Instrumentation trong ứng dụng cho traces và runtime data.
- Đường chuyển tiếp logs hoặc sự kiện của nền tảng.

Một sự cố có thể cần dữ liệu từ nhiều tuyến. Cloud integration khỏe chưa chứng minh log container được thu; Agent node khỏe chưa chứng minh quyền cloud đang đọc đúng account.

### 7.4. Custom metric nghiệp vụ

Có thể gửi qua DogStatsD đến Agent hoặc qua một API tiếp nhận được hỗ trợ. Khi chọn đường, xem vòng đời ứng dụng, khả năng tiếp cận Agent, quản lý bí mật, cách buffer/retry và yêu cầu độ chính xác.

Hai đường có thể biểu diễn dữ liệu khác nhau nếu không giữ cùng hợp đồng: tên, kiểu, đơn vị, timestamp và tag. Không gửi trùng cùng một phép đo theo hai tuyến mà chưa có mục đích kiểm chứng cùng kế hoạch kết thúc.

## 8. Quy trình cấu hình một tích hợp mới

### Bước 1: viết câu hỏi quan sát

Ví dụ: “Cần biết queue có đang tích tụ công việc và liệu request của checkout có bị chậm vì phải chờ queue không.”

Câu hỏi này có thể cần metric queue cùng traces hoặc logs ứng dụng. Một tile tích hợp queue chưa chắc đủ để chứng minh quan hệ với request.

### Bước 2: xác định tín hiệu và nguồn

Liệt kê đại lượng, đơn vị, tần suất cần, mức chi tiết và nguồn thực sự cung cấp nó. Ghi dữ liệu nào chưa có hoặc không thể lấy bằng nguồn hiện tại.

### Bước 3: chọn tuyến và thành phần

Vẽ từng chặng: nguồn → Agent/collector/API/forwarder → Datadog. Ghi ai vận hành mỗi thành phần.

### Bước 4: cấp quyền và kết nối

Dùng quyền phù hợp với loại dữ liệu cần đọc hoặc gửi. Xác nhận mạng từ vị trí thành phần thu thập, không chỉ từ laptop của người cấu hình.

### Bước 5: cấu hình danh tính

Đặt hoặc giữ các chiều service/env/version khi có nghĩa; bổ sung định danh tài nguyên, region, cluster hoặc chủ sở hữu theo nguồn.

Một metric tài nguyên cloud dùng chung không nên bị gắn một service ứng dụng không có cơ sở chỉ để xuất hiện cùng dashboard.

### Bước 6: tạo dữ liệu mới và kiểm chứng

Kiểm tra cấu hình được nạp, nguồn có dữ liệu và dữ liệu mới xuất hiện đúng organization/site. Xác nhận đơn vị, timestamp và tag.

### Bước 7: chuyển sang vận hành

Ghi chủ sở hữu, cách kiểm tra sức khỏe tích hợp, phạm vi quyền, chính sách dữ liệu và quy trình khi nguồn ngừng. Chỉ tạo cảnh báo khi đã hiểu nhịp dữ liệu cùng hành vi thiếu dữ liệu.

## 9. Kiểm chứng theo từng kiểu tích hợp

| Kiểu đường đi | Bằng chứng gần nguồn | Bằng chứng gần nơi nhận |
| --- | --- | --- |
| Agent check | Check chạy, đọc được nguồn, không có lỗi liên quan | Metric/check mới với tag và thời gian đúng |
| Agent logs | Nguồn có log, collector đọc được | Bản ghi mới có service/timestamp/parse phù hợp |
| API pull | Lần gọi, phạm vi quyền, phân trang và xử lý giới hạn | Dữ liệu cập nhật theo nhịp kỳ vọng, không bỏ nhóm tài nguyên |
| API push | Payload hợp lệ, phản hồi và hành vi retry | Điểm dữ liệu tương ứng có thể truy vấn theo chính sách |
| Cloud metrics/metadata | Kết nối tài khoản và quyền theo loại tài nguyên | Tài nguyên/metric đúng account, region và phạm vi |
| Cloud logs/sự kiện qua chuyển tiếp | Nguồn/subscription/forwarder hoạt động | Bản ghi mới đi hết tuyến với timestamp đúng |

Không dùng bằng chứng của một dòng để kết luận mọi tuyến khác đều khỏe. Một tích hợp cloud có metrics không bảo đảm forwarder logs cũng đang hoạt động.

## 10. Những khác biệt dễ làm số liệu không khớp

### 10.1. Nguồn đo và mẫu số

CPU do cloud và CPU do OS có thể dùng phạm vi hoặc cách chuẩn hóa khác nhau. Metric load balancer và metric ứng dụng có thể đếm những tập request khác nhau.

Trước khi đối chiếu, xác định mỗi số liệu bao gồm và loại trừ trường hợp nào. Tên gần giống chưa đủ chứng minh cùng ngữ nghĩa.

### 10.2. Cửa sổ và độ trễ

Một nguồn cập nhật thưa hơn có thể làm biểu đồ trông chậm hoặc ít biến động hơn. So sánh cùng khoảng thời gian và phép tổng hợp phù hợp; đừng dùng sự khác nhau về nhịp để kết luận một bên sai.

### 10.3. Counter tích lũy và số lượng theo khoảng

API có thể trả tổng tăng dần từ lúc khởi động hoặc số lượng trong một khoảng. Agent hoặc collector có thể cần xử lý delta, rate và reset theo loại metric được hỗ trợ.

Nếu dùng sai loại, một tổng tích lũy có thể bị diễn giải thành lượng mới ở mỗi lần lấy. Hợp đồng dữ liệu phải nói rõ ý nghĩa giá trị trước khi chuyển thành metric.

### 10.4. Thu thập lặp

Hai tuyến có thể cùng lấy một nguồn. Điều đó đôi khi có chủ đích để so sánh, nhưng cần biết tên metric, tag và phép tổng hợp có làm đếm trùng không.

Không cộng mọi dữ liệu tìm được để “đủ tổng”. Hãy chọn nguồn phù hợp cho từng mục tiêu và giữ các tuyến đối chiếu rõ ràng nếu cần.

## 11. Quyền, bí mật và chi phí theo từng tuyến

### 11.1. Quyền cần gắn với hành động

Agent cần quyền đọc file khác với quyền gọi API cloud. Quyền tạo cấu hình tích hợp trong Datadog cũng khác quyền truy cập dữ liệu nguồn.

Danh tính tự động hóa và bí mật nên có chủ sở hữu, phạm vi phù hợp và quy trình thay đổi. Khi nguồn mất quyền, telemetry có thể ngừng dù tài nguyên vẫn đang chạy bình thường.

### 11.2. Chi phí phát sinh ở nhiều nơi

Ngoài sử dụng Datadog, một tuyến có thể sử dụng tài nguyên collector, API nguồn, dịch vụ chuyển tiếp, mạng hoặc lưu trữ trung gian. Cách ghi nhận cụ thể phụ thuộc nền tảng và cấu hình thực tế.

Tối ưu cần nhìn toàn tuyến. Giảm lập chỉ mục ở cuối không tự giảm lượng dữ liệu đã tạo và vận chuyển ở đầu. Tắt một Agent cũng không tự giảm dữ liệu từ cloud integration nếu tuyến đó vẫn hoạt động.

### 11.3. Dữ liệu cần vừa đủ để hành động

Chọn metric, logs hoặc traces theo câu hỏi. Dữ liệu quá ít tạo khoảng mù; thu mọi thứ không có mục đích có thể tăng nhiễu, cardinality và chi phí.

Sau một cuộc điều tra, xem lại tín hiệu nào hữu ích và tín hiệu nào còn thiếu. Đây là cơ sở để điều chỉnh tích hợp thay vì chỉ tăng khối lượng.

## 12. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Agent-based chỉ thu nguồn cùng host | Agent có thể truy cập nguồn từ xa khi integration và mạng cho phép |
| API-based luôn do Datadog tự chạy | Collector có thể nằm ở nhiều nơi, cần xác định cụ thể |
| Cloud integration thay mọi Agent | Dữ liệu cloud và dữ liệu bên trong runtime có phạm vi khác nhau |
| Kết nối account cloud là có mọi logs và traces | Các tuyến thường cần nguồn, quyền và cấu hình riêng |
| API trả 200 nghĩa là đã lấy đủ tài nguyên | Phân trang, quyền và bộ lọc có thể giới hạn dữ liệu |
| Có tile integration nghĩa là dữ liệu đã đến | Cần cấu hình, kích hoạt nguồn và kiểm chứng dữ liệu mới |
| Hai metrics cùng tên gần giống có thể cộng | Phải kiểm tra đơn vị, tập đo và cách tổng hợp |
| Một khóa dùng cho mọi phía | Xác thực nguồn và Datadog là các quan hệ riêng |
| Tất cả dữ liệu thiếu đều do mạng | Nguồn, quyền, parsing, sampling, thời gian và truy vấn cũng có thể gây thiếu |

## 13. Bài thực hành chọn đường tích hợp

Chọn ba nguồn trong một hệ thống học hoặc thiết kế: một ứng dụng trên máy/container, một dịch vụ managed và một dịch vụ có API.

Với mỗi nguồn:

1. Viết câu hỏi cần trả lời và loại tín hiệu cần có.
2. Xác định dữ liệu phát sinh ở đâu.
3. Phân loại theo các góc Agent-based, API-based và cloud; chấp nhận một nguồn thuộc nhiều góc.
4. Vẽ đường dữ liệu cùng thành phần chạy ở từng chặng.
5. Liệt kê quyền nguồn, quyền nơi nhận và cách cấp bí mật.
6. Ghi nhịp dữ liệu, độ trễ có thể gặp cùng cách xử lý lỗi.
7. Xác định tag và định danh để liên hệ với service/tài nguyên.
8. Đề xuất phép thử không nhạy cảm để xác nhận đầu cuối.
9. Nêu một khoảng mù mà tuyến đã chọn không thể trả lời.
10. Kiểm tra nguy cơ thu thập trùng với một tuyến khác.

Kết quả đạt yêu cầu khi người học giải thích được dữ liệu đến Datadog bằng cách nào và giới hạn của từng nguồn. Việc chọn tích hợp lúc đó dựa trên tín hiệu cần để quan sát cùng quyết định vận hành, thay vì chỉ dựa vào tên công nghệ hoặc sự hiện diện của một mục trong giao diện.