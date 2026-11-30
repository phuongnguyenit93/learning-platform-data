# Phân biệt monitor alert, case và incident

Một monitor báo đỏ có thể dẫn đến một cuộc điều tra nhỏ, một công việc xử lý trong ngày hoặc một sự cố cần nhiều người phối hợp ngay. Nếu coi tất cả là incident, đội vận hành dễ bị quá tải bởi những cuộc ứng phó không cần thiết. Nếu chỉ để mọi việc ở thông báo monitor, những vấn đề cần người chịu trách nhiệm và những ảnh hưởng khẩn cấp lại có thể bị bỏ sót.

Cách phân biệt hữu ích là theo câu hỏi mà mỗi đối tượng trả lời:

- **Monitor alert:** điều kiện quan sát nào vừa hoặc đang bị vi phạm?
- **Case/work item:** ai đang điều tra hoặc xử lý vấn đề này, và công việc tiến triển đến đâu?
- **Incident:** tác động hoặc nguy cơ nào cần phối hợp ứng phó, ai điều phối và tình trạng ảnh hưởng hiện tại là gì?

Trong tài liệu Datadog hiện tại, **Work Management** là tên mới của **Case Management**; API và quyền vẫn dùng một số thuật ngữ `case`. Bài này dùng “case/work item” để người đọc nhận ra cùng bối cảnh sản phẩm khi gặp tài liệu hoặc giao diện khác nhau. [Work Management](https://docs.datadoghq.com/incident_response/work_management/)

Ví dụ xuyên suốt là service `checkout-api` ở `env:prod`. Ngưỡng, thời gian và tên công việc trong bài là dữ liệu minh họa, không phải chính sách mức độ nghiêm trọng mặc định của mọi tổ chức.

## 1. So sánh theo mục đích, vòng đời và trách nhiệm

| Khía cạnh | Monitor alert | Case/work item | Incident |
|---|---|---|---|
| Điểm xuất phát | Monitor đánh giá dữ liệu theo điều kiện cấu hình | Một vấn đề hoặc công việc cần triage, điều tra, theo dõi | Ảnh hưởng hoặc tình huống cần quy trình ứng phó khẩn cấp |
| Phạm vi | Query, nhóm và cửa sổ đánh giá của monitor | Nội dung công việc, tín hiệu và người xử lý được chọn | Phạm vi ảnh hưởng, dịch vụ, người tham gia và hành động ứng phó |
| Trạng thái trả lời | Điều kiện kỹ thuật đang được đánh giá ra sao? | Công việc đang mở, đang làm hay đã đóng? | Ảnh hưởng và quá trình ứng phó đang ở giai đoạn nào? |
| Người chịu trách nhiệm | Theo cấu hình sở hữu và thông báo của monitor | Assignee hoặc nhóm xử lý theo quy trình | Incident commander và các responder theo vai trò |
| Dữ liệu quan trọng | Giá trị, threshold, query, group, time range | Mô tả, ưu tiên, owner, bằng chứng và bước tiếp theo | Tác động, severity, timeline, điều phối, thông báo và khắc phục |
| Điều không được suy ra | Có alert chưa chứng minh có người đang xử lý | Đã tạo case chưa chứng minh cần khẩn cấp | Đã khai báo incident chưa chứng minh biết nguyên nhân gốc |

Một issue của ứng dụng hoặc một báo cáo từ người dùng có thể tạo case mà không đi qua monitor. Một tình huống ảnh hưởng rõ cũng có thể được khai báo incident trực tiếp, không cần tạo case trước. Mô hình ba lớp không phải quy trình bắt buộc đi qua từng ô.

```mermaid
flowchart LR
    A[Monitor alert hoặc tín hiệu khác] --> B[Triage: kiểm tra và đánh giá tác động]
    B --> C[Case: theo dõi điều tra hoặc công việc]
    B --> D[Incident: phối hợp ứng phó]
    C -->|Nếu cần ứng phó khẩn cấp| D
    D --> E[Việc khắc phục và cải tiến còn lại]
```

Các đường trong sơ đồ là quyết định vận hành. Tự động hóa có thể hỗ trợ tạo và liên kết đối tượng, nhưng phải được cấu hình; một monitor alert không tự mang toàn bộ ngữ cảnh công việc hoặc incident.

## 2. Monitor alert là kết quả đánh giá một điều kiện

Monitor là cấu hình đánh giá. Alert là tín hiệu từ việc điều kiện của monitor hoặc một nhóm của nó đạt trạng thái cần chú ý. Cần phân biệt cấu hình monitor, trạng thái hiện tại, sự kiện chuyển trạng thái và thông báo gửi tới người nhận.

Ví dụ một monitor theo dõi độ trễ checkout:

```text
Phạm vi: service checkout-api, môi trường prod
Dữ liệu: thống kê latency theo hợp đồng query
Điều kiện: vượt ngưỡng đã chọn trong cửa sổ đánh giá
Nhóm: từng region nếu cấu hình group theo region
```

Đây là mô tả logic, không phải query có thể chạy trực tiếp. Khi monitor báo, kết luận ban đầu là điều kiện này bị vi phạm trên dữ liệu được tính. Nó chưa tự kết luận mọi người dùng không đặt được hàng hoặc database là nguyên nhân.

### Đọc đúng nhóm và cửa sổ

Monitor có thể có nhiều nhóm với trạng thái khác nhau. Datadog hiển thị lịch sử và dữ liệu theo group, với các trạng thái thường gặp như `ALERT`, `WARN`, `NO DATA`, `OK`. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/)

Nếu chỉ vùng A báo alert, đừng dùng tên monitor chung để nói toàn bộ service đã ngừng hoạt động. Ngược lại, vùng A có thể chứa một nhóm người dùng quan trọng nên không được bỏ qua chỉ vì tổng lưu lượng toàn hệ thống vẫn tốt.

Một thông báo nhắc lại không tự là một sự cố mới. Khi nhận nhiều tin, kiểm tra monitor ID, group, thời điểm chuyển trạng thái và phạm vi ảnh hưởng để biết chúng là cùng một tín hiệu đang kéo dài hay các tín hiệu khác nhau.

### `NO DATA` không có một ý nghĩa tác động duy nhất

Mất dữ liệu có thể đến từ service ngừng chạy, Agent ngừng gửi, tag đổi hoặc nguồn metric chỉ phát khi có sự kiện. Cách monitor phản ứng còn phụ thuộc cấu hình missing data: có thể giữ trạng thái, đánh giá zero, hiển thị no data hoặc trạng thái khác theo lựa chọn được hỗ trợ. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

Vì vậy, cần đọc dữ liệu nguồn và biết tín hiệu này có được kỳ vọng phát liên tục không. Một monitor `OK` do chính sách xử lý dữ liệu thiếu cũng chưa tự chứng minh trải nghiệm người dùng đã bình thường.

### Alert, thông báo và việc tiếp nhận không phải một

Có thể có alert nhưng không có thông báo đến một kênh cụ thể do downtime hoặc cấu hình notification. Có thông báo không chứng minh đã có người tiếp nhận. Việc tiếp nhận cũng chưa chứng minh ảnh hưởng đã hết.

Đọc trạng thái monitor để hiểu điều kiện dữ liệu; dùng cơ chế phân công hoặc quy trình trực để biết ai đang xử lý. Không dùng thao tác ép monitor về `OK` để thay cho việc ghi nhận “tôi đã nhận”.

## 3. Case/work item giữ công việc và người chịu trách nhiệm

Một case/work item phù hợp khi cần điều tra, đánh giá hoặc xử lý có người phụ trách và có lịch sử. Nó giúp vấn đề không biến mất sau khi tin nhắn monitor trôi khỏi kênh.

Work Management cho phép tập hợp telemetry, gán người xử lý và duy trì activity timeline cho công việc. Case vì thế có thể tồn tại qua nhiều lần monitor đổi trạng thái. [Work Management](https://docs.datadoghq.com/incident_response/work_management/)

Ví dụ case:

> Điều tra độ trễ checkout tăng theo đợt ở vùng A, chưa xác nhận ảnh hưởng vượt tiêu chí incident.

Nội dung cần có:

| Thành phần | Giá trị cần làm rõ |
|---|---|
| Vấn đề | Hiện tượng nào cần giải thích hoặc khắc phục? |
| Phạm vi | Service, environment, nhóm và khoảng thời gian nào? |
| Assignee | Ai sẽ thực hiện bước tiếp theo? |
| Priority | Thứ tự xử lý theo quy tắc của team |
| Bằng chứng | Monitor/group, graph, logs, traces và các phát hiện đã biết |
| Bước tiếp theo | Việc cụ thể và thời điểm xem lại |
| Điều kiện đóng | Kết quả nào cho biết công việc đã được xử lý đủ? |

Theo tài liệu hiện tại, work item mặc định mở và chưa được gán người; priority cũng cần được đặt khi cần. Có thể chuyển sang đang xử lý và đóng theo tiến trình. [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

Tạo một case rồi để unassigned không giải quyết được khoảng trống trách nhiệm. Một case nên có người hoặc cơ chế tiếp nhận rõ ràng, cùng bước tiếp theo để người khác hiểu tiến triển.

## 4. Incident tổ chức việc ứng phó với ảnh hưởng khẩn cấp

Incident phù hợp khi vấn đề đang hoặc có thể ảnh hưởng người dùng, hoặc một vấn đề nội bộ cần được xử lý như tình huống khẩn cấp. Không cần đợi xác định nguyên nhân gốc rồi mới khai báo. Datadog nêu rõ khả năng ảnh hưởng khách hàng và tính khẩn cấp là cơ sở để mở incident. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Incident tạo một ngữ cảnh chung cho điều tra, giảm ảnh hưởng và cập nhật thông tin. Nội dung thường cần:

- Điều gì đang xảy ra và ai có thể bị ảnh hưởng.
- Service, environment, khu vực hoặc hành trình liên quan.
- Mức nghiêm trọng theo chính sách tổ chức.
- Người điều phối và các responder cần tham gia.
- Timeline bằng chứng, hành động và kết quả.
- Tình trạng ảnh hưởng hiện tại, mốc bắt đầu/kết thúc và công việc còn lại.

Trang Incident Details của Datadog tập hợp properties, signals, tasks, tài liệu, responder và thông báo. Đây là không gian phối hợp, không chỉ là một bản sao nội dung monitor. [Incident Investigation](https://docs.datadoghq.com/incident_response/incident_management/investigate/)

### Assignee của case khác vai trò incident commander

Một case có thể được giao cho một kỹ sư điều tra. Incident commander chịu trách nhiệm giữ hướng ứng phó chung: xác định ưu tiên, phân vai, theo dõi tác động, tổ chức cập nhật và tránh các hành động xung đột. Người điều phối không nhất thiết trực tiếp thực hiện mọi thay đổi kỹ thuật.

Trong một team nhỏ, một người có thể kiêm nhiều vai trò. Dù vậy, vẫn cần biết đang ai điều phối, ai thực hiện biện pháp giảm ảnh hưởng và ai cập nhật thông tin. Thêm nhiều người vào danh sách không tự tạo ra sự phối hợp.

### Severity của incident không phải bản dịch màu monitor

Monitor `ALERT` nói rằng điều kiện kỹ thuật đã đạt ngưỡng. Severity của incident nói về mức nghiêm trọng của tình huống theo tác động và chính sách tổ chức. Một monitor cảnh báo tài nguyên ở ngưỡng cao chưa chắc là incident nghiêm trọng; một vấn đề người dùng báo chưa có monitor lại có thể cần phản ứng ngay.

Datadog cho phép tùy chỉnh mức severity và mô tả. Khi khai báo, dùng định nghĩa của tổ chức, ghi những gì đã biết và cập nhật khi có bằng chứng mới. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Không đặt một quy tắc chung như “mọi `WARN` là SEV-3” hoặc “case P1 bằng incident SEV-1” nếu tổ chức chưa định nghĩa ánh xạ đó. Priority của công việc, severity của incident và trạng thái monitor có mục đích khác nhau.

### Dịch vụ bị ảnh hưởng và nguyên nhân là hai thông tin riêng

Ví dụ, người dùng không xác nhận được đơn ở checkout, nhưng dependency nào gây lỗi vẫn đang được kiểm tra. Có thể ghi service checkout bị ảnh hưởng và root cause chưa xác định. Đừng điền tên một dependency thành nguyên nhân chỉ vì thấy nó chậm trong một trace.

Incident có các field mặc định như Services, Teams, Summary, Detection Method và Root Cause. Khi APM được cấu hình, field Services dùng tên APM service; Teams dùng team của tổ chức. [Property Fields](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

Giữ môi trường và phạm vi ảnh hưởng rõ trong các field hoặc mô tả phù hợp. Tên `checkout-api` có thể dùng ở cả staging và prod, nên chỉ có service name chưa mô tả đầy đủ tình huống.

## 5. Quyết định tạo case hay khai báo incident dựa trên tác động

Triage là bước đọc tín hiệu, kiểm tra phạm vi và chọn cách phản ứng. Mục tiêu của triage không phải giải thích xong nguyên nhân; đó là xác định việc nào cần theo dõi và việc nào cần tổ chức ứng phó ngay.

Có thể đặt năm câu hỏi theo thứ tự:

1. **Tín hiệu đang nói về cái gì?** Xác định monitor/group, service, env, time range và độ mới dữ liệu.
2. **Có bằng chứng về ảnh hưởng hoặc nguy cơ khẩn cấp nào?** Xem tỷ lệ lỗi, độ trễ, dữ liệu người dùng, SLI và hoạt động quan trọng bị gián đoạn.
3. **Vấn đề có cần nhiều người phối hợp hoặc ra quyết định nhanh không?** Xem dependency, ranh giới team và mức rủi ro khi tiếp tục trì hoãn.
4. **Đã có đối tượng theo dõi hoặc incident cho cùng tình huống chưa?** Nối bằng chứng vào đúng ngữ cảnh thay vì tạo các bản ghi rời.
5. **Ai chịu trách nhiệm bước tiếp theo và khi nào xem lại?** Dù chọn case hay incident, vẫn phải có tiếp nhận rõ ràng.

| Tình huống minh họa | Cách xử lý có thể phù hợp | Lý do cần giữ trong quyết định |
|---|---|---|
| CPU tăng ngắn, request vẫn ổn, chưa có nguy cơ khẩn cấp | Kiểm tra tín hiệu; tạo case nếu cần điều tra tiếp | Chưa có bằng chứng đủ để coi là tình huống cần ứng phó chung |
| Queue tăng dần, job chưa trễ hạn nhưng có nguy cơ | Case có owner và thời điểm xem lại; đánh giá escalation | Có việc cần xử lý trước khi thành ảnh hưởng rõ |
| Nhiều người dùng không gửi được đơn production | Incident theo chính sách team | Cần giảm ảnh hưởng và phối hợp ngay |
| Người dùng báo lỗi giao dịch quan trọng nhưng monitor còn OK | Điều tra và có thể khai báo incident ngay | Không đợi monitor đổi màu nếu tác động đã đáng kể |
| Mất telemetry của service quan trọng, không biết còn phục vụ không | Điều tra khẩn theo nguy cơ; có thể cần incident | Chưa biết tác động không đồng nghĩa không có tác động |
| Monitor báo trùng tình huống đang có incident | Thêm signal vào incident hiện có nếu cùng phạm vi | Giữ điều phối tập trung thay vì tạo cuộc ứng phó song song |

Bảng là khung thảo luận, không phải quy định sản phẩm về severity. Ví dụ CPU thấp nhưng dữ liệu trả sai vẫn có thể là incident nghiêm trọng. Ngược lại, một lỗi nhỏ đã được giải thích đúng và không cần công việc tiếp theo có thể chỉ cần ghi kết quả triage theo quy trình team.

### Không bắt buộc đi qua case rồi mới mở incident

Nếu ảnh hưởng đang diễn ra và cần phối hợp, khai báo incident trực tiếp từ monitor hoặc nguồn bằng chứng phù hợp. Không để việc hoàn thành biểu mẫu case làm chậm tiếp nhận tình huống khẩn cấp.

Nếu ban đầu chưa cần khẩn cấp, case giúp giữ người phụ trách và lịch sử. Khi phát hiện tác động lớn hơn, có thể escalate case thành incident và mang theo các liên kết, kết quả đã có. Ngược lại, sau khi incident ổn định, những việc cải tiến còn lại có thể được theo dõi bằng work item hoặc công cụ công việc của tổ chức.

## 6. Quan hệ giữa alert, case và incident không phải một-một

Một sự cố mạng chung có thể làm nhiều monitor cùng báo: checkout error, payment latency, queue backlog và Synthetic thất bại. Bốn tín hiệu không mặc nhiên là bốn incident. Chúng có thể là bằng chứng của một tình huống cần cùng một người điều phối.

Một case cũng có thể chứa nhiều lần xuất hiện của một vấn đề cần tìm mẫu lặp lại. Ví dụ monitor độ trễ báo mỗi ngày trong giờ cao điểm có thể tạo công việc điều tra capacity. Nếu mỗi lần nhắc lại mở một công việc mới không liên kết, kết quả điều tra sẽ bị phân tán.

Tuy nhiên, cùng một monitor không đảm bảo mọi lần báo đều thuộc một incident. Một sự cố mới hôm sau có thể có nguyên nhân, người dùng và hành động khác hẳn. Cần giữ cả định danh monitor lẫn group, thời gian và ngữ cảnh tác động.

Một bảng quan hệ thực hành có thể dùng:

| Đối tượng | Định danh cần giữ | Quan hệ cần giải thích |
|---|---|---|
| Tín hiệu monitor | Monitor ID, group, timestamp của sự kiện | Tín hiệu này hỗ trợ kết luận nào? |
| Case/work item | ID, project và URL | Công việc nào đang được theo dõi, ai làm? |
| Incident | Incident ID và URL | Tình huống ứng phó nào, phạm vi và người điều phối là gì? |
| Bằng chứng | URL/ảnh chụp phù hợp, query, time range | Dữ liệu nào được dùng ở thời điểm quyết định? |

Đừng chỉ sao chép tiêu đề giống nhau. Tên có thể đổi hoặc trùng; ID, phạm vi và time range giúp người đọc quay đúng bản ghi và hiểu vì sao chúng được nối.

## 7. Ba vòng đời phải được đọc riêng

Một tình huống có thể đồng thời có monitor `OK`, case đang xử lý và incident đã hết ảnh hưởng nhưng còn điều tra. Không cần ép các trạng thái phải đổi cùng lúc để nhìn nhất quán.

| Thay đổi | Điều nó xác nhận | Điều còn cần kiểm tra |
|---|---|---|
| Monitor recover về `OK` | Điều kiện được đánh giá không còn ở trạng thái báo theo cấu hình | Người dùng có thực sự phục hồi, dữ liệu có đầy đủ và vấn đề còn tái diễn không? |
| Case chuyển đang xử lý | Có công việc đang được thực hiện theo quy trình | Bước tiếp theo, owner và bằng chứng mới là gì? |
| Case đóng | Công việc được xem là kết thúc theo lý do/chính sách đóng | Có cần việc khác hoặc incident còn mở không? |
| Incident đổi giai đoạn | Trạng thái ứng phó và ảnh hưởng được cập nhật | Các signal, phần điều tra và công việc còn lại có phù hợp không? |

### Đóng case không sửa dữ liệu monitor

Nếu monitor vẫn nhận dữ liệu vượt ngưỡng, đóng case không khiến điều kiện kỹ thuật trở nên tốt. Ngược lại, monitor recover có thể xảy ra trước khi công việc tìm nguyên nhân hoặc ngăn tái phát hoàn tất.

Work Management có các tùy chọn tự động đóng trong những quy trình cụ thể. Chẳng hạn có thể đóng theo thời gian không có tương tác con người trong project, hoặc cấu hình đóng khi monitor group phục hồi với tích hợp tương ứng. Đó là chính sách vòng đời công việc, không phải chứng nhận mọi nguyên nhân đã được khắc phục. [Work Management Settings](https://docs.datadoghq.com/incident_response/work_management/settings/), [Create a Work Item](https://docs.datadoghq.com/incident_response/work_management/create_work_item/)

Trước khi dùng auto-close, xác định case đại diện cho điều gì. Nếu case chỉ ghi nhận một đợt alert để xác minh phục hồi, đóng theo group có thể phù hợp. Nếu nó đại diện công việc sửa instrumentation hoặc cải thiện capacity, việc monitor tạm recover chưa đáp ứng tiêu chí đóng.

### Mute và Resolve không thay việc tiếp nhận hoặc sửa lỗi

Mute dùng downtime để điều chỉnh việc thông báo theo scope được chọn. Resolve trên trang monitor tạm chuyển trạng thái về `OK` đến lần đánh giá tiếp theo; nếu dữ liệu vẫn thỏa điều kiện alert, monitor có thể báo trở lại. Datadog nêu rõ thao tác Resolve không dùng để xác nhận đã nhận alert. [Status Events](https://docs.datadoghq.com/monitors/status/events/)

Vì vậy, khi muốn thể hiện “đã có người xử lý”, dùng thông tin assignee hoặc quy trình tiếp nhận phù hợp. Khi muốn ngừng thông báo cho hoạt động bảo trì có kế hoạch, dùng cấu hình thông báo/downtime đúng phạm vi. Khi muốn chứng minh sự cố đã hết, kiểm tra dữ liệu và ảnh hưởng.

### Trạng thái incident theo ý nghĩa ảnh hưởng và điều tra

Tài liệu Datadog hiện mô tả các trạng thái mặc định:

- **Active:** còn ảnh hưởng tới bên khác.
- **Stable:** không còn ảnh hưởng nhưng điều tra chưa hoàn tất.
- **Resolved:** không còn ảnh hưởng và điều tra hoàn tất.
- **Completed:** tùy chọn có thể thêm cho giai đoạn mọi việc khắc phục đã hoàn tất.

Tổ chức có thể tùy chỉnh mô tả và quy trình; đọc định nghĩa đang dùng tại tài khoản của mình khi chuyển trạng thái. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

Đừng đổi incident sang Resolved chỉ vì một monitor có màu xanh. Cần xem cả tín hiệu khác, kết quả người dùng và việc điều tra theo tiêu chí team. Cũng không cần giữ tác động người dùng là đang diễn ra chỉ vì vẫn còn một việc cải tiến dài hạn; ghi đúng mốc kết thúc ảnh hưởng và theo dõi việc còn lại bằng cơ chế thích hợp.

## 8. Tạo và liên kết đối tượng trong Datadog

Trên monitor status page, các action hỗ trợ tạo work item hoặc khai báo incident từ ngữ cảnh alert. Tài liệu tạo work item cho phép chọn time frame và group trước khi tạo. [Create a Work Item](https://docs.datadoghq.com/incident_response/work_management/create_work_item/)

Một luồng thao tác thực tế nên theo ý nghĩa sau, dù vị trí nút có thể thay đổi theo phiên bản giao diện:

1. Mở monitor và đúng group đang điều tra.
2. Chọn khoảng thời gian gồm trước và trong đợt bất thường.
3. Đọc query, evaluated data và source data để hiểu tín hiệu.
4. Tìm case hoặc incident hiện có cho cùng phạm vi.
5. Nếu cần công việc theo dõi, tạo work item với mô tả, assignee và bước tiếp theo.
6. Nếu cần ứng phó khẩn cấp, khai báo incident hoặc thêm signal vào incident đang xử lý cùng tình huống.

Khai báo incident từ monitor sẽ đưa monitor vào incident như một signal. Datadog cũng cho phép mở incident từ work item hoặc những nguồn khác. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Sau khi tạo, đọc lại bản ghi đích. Kiểm tra service, env, title, ảnh hưởng, người phụ trách và liên kết về tín hiệu. Không mặc định việc tạo từ monitor đã cung cấp đủ mọi field về tác động hoặc đã chọn đúng owner.

### Tự động tạo work item cần chỉ rõ loại chuyển trạng thái

Project có thể bật tích hợp Monitors để lấy handle dạng `@case-<project_handle>`; tên này được giữ từ Case Management. Đưa handle vào notification của monitor cho phép tự động tạo work item theo tích hợp. Có thể dùng conditional variable để chỉ áp dụng cho chuyển trạng thái cần thiết. [Work Management Settings](https://docs.datadoghq.com/incident_response/work_management/settings/)

Mẫu nội dung minh họa chỉ thêm handle khi điều kiện `is_alert` áp dụng:

```text
{{#is_alert}}
Cần triage tín hiệu checkout theo runbook và kiểm tra phạm vi ảnh hưởng.
@case-learning-triage
{{/is_alert}}
```

`learning-triage` là tên project minh họa; khi cấu hình thật cần dùng handle do project của tổ chức cung cấp. Mẫu này không tự gán severity incident, không chứng minh người đã tiếp nhận và không tạo incident chỉ vì có từ “triage”.

Kiểm tra hành vi với group, recovery và các lần chuyển trạng thái; đừng giả định mỗi thông báo, renotification hay lần gửi lại tích hợp luôn tạo đúng một case theo ý định. Ghi rõ chính sách xử lý công việc trùng và điều kiện đóng để người trực hiểu bản ghi đang đại diện cho đợt tín hiệu nào.

### Tự động tạo incident là một cấu hình khác

Datadog có cấu hình tạo incident từ monitor thông qua phần Add Incident và các lựa chọn `@incident-` do tổ chức thiết lập. Đây là luồng khác với handle `@case-`. Chọn điều kiện và ngữ cảnh theo chính sách ứng phó, không đổi một tiền tố trong message rồi giả định mọi trường sẽ tương đương. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Khi dùng tự động hóa, quyết định trước:

| Vấn đề thiết kế | Điều cần làm rõ |
|---|---|
| Chọn tín hiệu | Monitor/group nào thực sự xứng đáng tạo công việc hoặc mở quy trình khẩn cấp? |
| Phạm vi | Service, env và thời điểm nào được đưa sang bản ghi đích? |
| Chống phân tán | Nhiều tín hiệu của cùng tình huống được nhận diện và liên kết ra sao? |
| Tiếp nhận | Ai được thông báo và ai sẽ chịu trách nhiệm kiểm tra bản ghi mới? |
| Kết thúc | Recovery của signal có tác động gì đến work item hoặc incident? |
| Lỗi tích hợp | Cách phát hiện tạo bản ghi thất bại hoặc thiếu field là gì? |

Tạo tự động giúp giữ ngữ cảnh và giảm bước nhập, nhưng không thay bước đánh giá tác động hay quản lý trách nhiệm. Một hàng đợi đầy case unassigned và nhiều incident trùng vẫn là vấn đề vận hành dù mọi API call đều thành công.

## 9. Ví dụ: một tín hiệu trở thành công việc rồi thành incident

Tình huống minh họa dưới đây dùng cùng một đợt suy giảm của checkout. Các mốc được chọn để thấy rõ vòng đời của từng đối tượng, không phải thời gian phản ứng bắt buộc.

| Mốc | Bằng chứng hoặc hành động | Đối tượng cần cập nhật |
|---|---|---|
| 09:02 | Monitor latency vùng A báo, chưa xác nhận được phạm vi người dùng | Đọc monitor/group, tạo case triage nếu chưa có ngữ cảnh xử lý |
| 09:04 | Kỹ sư nhận case, ghi dữ liệu đã biết và bước kiểm tra tiếp | Assignee, trạng thái và bằng chứng của case |
| 09:06 | Có báo cáo người dùng không nhận được kết quả đơn; traces hỗ trợ hiện tượng chậm | Khai báo incident theo chính sách, liên kết case và signal |
| 09:08 | Một monitor error rate và Synthetic test cùng báo | Thêm bằng chứng vào incident nếu cùng tình huống, không tự tạo ba incident |
| 09:15 | Team áp dụng biện pháp giảm ảnh hưởng và ghi thời điểm | Timeline incident và kết quả kiểm tra sau hành động |
| 09:18 | Monitor latency recover, nhưng một số công việc tồn đọng còn ảnh hưởng | Monitor về OK; tiếp tục đánh giá tác động trong incident |
| 09:25 | Xác nhận người dùng nhận được kết quả, backlog liên quan đã xử lý | Ghi kết thúc ảnh hưởng và cập nhật trạng thái incident phù hợp |
| Sau điều tra | Còn công việc sửa giới hạn tài nguyên để ngăn tái phát | Theo dõi bằng case/work item có owner, không ghi ảnh hưởng còn kéo dài nếu đã hết |

Tại 09:18, monitor xanh không khiến mốc kết thúc ảnh hưởng phải là 09:18. Tại 09:25, tác động đã hết cũng không tự đóng mọi việc kỹ thuật còn lại. Các dữ liệu phản ánh những câu hỏi khác nhau nên cần được cập nhật theo bằng chứng riêng.

Nếu sau kiểm tra ở 09:04 phát hiện query lọc sai tag và không có ảnh hưởng, hướng xử lý có thể là case sửa monitor. Ghi lý do và bằng chứng triage, rồi đóng công việc khi đã hoàn tất theo tiêu chí. Không cần mở incident chỉ để hợp thức hóa việc monitor từng có màu đỏ.

Ngược lại, nếu ngay từ 09:02 đã có bằng chứng nhiều người dùng không đặt được hàng, có thể mở incident trực tiếp. Case không phải một cổng xét duyệt bắt buộc trước ứng phó.

## 10. Ghi bằng chứng đủ để người khác tiếp tục xử lý

Bất kể chọn case hay incident, cần giữ ranh giới giữa dữ kiện, giả thuyết và hành động.

| Loại thông tin | Ví dụ đúng mức khẳng định |
|---|---|
| Dữ kiện | Trong khoảng 09:00–09:10, query của monitor vùng A vượt ngưỡng; request count vẫn có |
| Dữ kiện về người dùng | Có lần gửi đơn không nhận được kết quả trước deadline theo phép đo đang dùng |
| Giả thuyết | Connection pool hoặc một dependency có thể đang làm tăng thời gian chờ |
| Hành động | Đã thực hiện bước giảm ảnh hưởng theo runbook lúc 09:15 |
| Kết quả kiểm tra | Sau hành động, độ trễ giảm; vẫn cần xác minh phần công việc tồn đọng |

Một graph không có service, env, time range và query đủ rõ có thể gây nhầm khi người khác mở lại. Thêm bối cảnh và liên kết tới dữ liệu phù hợp, thay vì chỉ sao chép một con số. Với trace hoặc log, ghi vì sao mẫu được chọn liên quan đến hiện tượng; một request lỗi riêng lẻ chưa đại diện cho toàn bộ quần thể.

Mẫu case triage có thể là:

```text
Vấn đề: checkout-api chậm theo đợt ở prod, vùng A.
Nguồn: monitor <MONITOR_ID>, group <GROUP>, khoảng <TIME_RANGE>.
Đã biết: <bằng chứng đo được>.
Chưa biết: <phạm vi hoặc nguyên nhân chưa xác định>.
Người xử lý: <ASSIGNEE>.
Bước tiếp theo: <hành động cụ thể>.
Thời điểm xem lại: <MỐC_THỜI_GIAN>.
Escalation: <dấu hiệu cần mở hoặc cập nhật incident theo chính sách>.
Liên kết: <dashboard, log, trace, incident nếu đã có>.
```

Mẫu thông tin ban đầu của incident có thể là:

```text
Tình huống: <hành trình hoặc chức năng đang bị ảnh hưởng>.
Phạm vi: <service, env, nhóm người dùng hoặc vùng đã xác nhận>.
Severity: <theo định nghĩa của tổ chức>.
Incident commander: <NGƯỜI_ĐIỀU_PHỐI>.
Bắt đầu ảnh hưởng: <mốc đã biết hoặc ước tính kèm căn cứ>.
Trạng thái: <giai đoạn ứng phó hiện tại>.
Dữ kiện: <những gì đã quan sát>.
Giả thuyết: <đang kiểm tra, chưa phải kết luận>.
Hành động đang làm: <ai làm gì>.
Cập nhật tiếp theo: <khi nào hoặc sau sự kiện nào>.
Signals: <monitor, graph và các nguồn liên quan>.
```

Hai mẫu là tài liệu nội dung, không phải payload API hoặc biểu mẫu bắt buộc của Datadog. Chọn các trường tương ứng với cấu hình tổ chức và khả năng truy cập của người tham gia.

## 11. Dùng đúng mốc thời gian và tiêu chí bàn giao

Một đợt alert có thể bắt đầu sau khi tác động đã xuất hiện. Case được tạo sau khi người trực đọc thông báo. Incident có thể được khai báo sau một bước triage, còn thời điểm kết thúc ảnh hưởng có thể khác thời điểm đóng incident.

Do đó, giữ riêng:

```text
Thời điểm tín hiệu quan sát được
Thời điểm monitor chuyển trạng thái
Thời điểm con người phát hiện hoặc tiếp nhận
Thời điểm tạo case hoặc khai báo incident
Thời điểm bắt đầu và kết thúc ảnh hưởng
Thời điểm hoàn tất điều tra hoặc công việc khắc phục
```

Không dùng số lần thông báo làm số incident. Không dùng thời gian tồn tại của case làm thời gian downtime nếu case còn theo dõi việc ngăn tái phát. Khi làm báo cáo, định nghĩa chỉ số theo đúng đối tượng và mốc mà tổ chức muốn đánh giá.

Bàn giao một tình huống đang mở cần nói rõ hiện đang theo dõi ở đâu, ai chịu trách nhiệm và quyết định tiếp theo là gì. Người nhận phải trả lời được: monitor nào còn báo, case nào chứa công việc chưa xong, incident nào đang điều phối và bằng chứng nào xác định ảnh hưởng. Khi ba lớp được giữ đúng vai trò, dữ liệu quan sát mới chuyển thành công việc có owner và hành động ứng phó phù hợp.