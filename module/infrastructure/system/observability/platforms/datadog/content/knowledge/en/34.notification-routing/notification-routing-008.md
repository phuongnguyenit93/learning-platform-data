# Xác minh đường thông báo trong môi trường thử nghiệm

Một monitor hiển thị Alert chưa chứng minh người xử lý đã nhận được thông tin. Một test message tới được Slack cũng chưa chứng minh query sẽ phát hiện đúng sự cố. Để xác minh đường thông báo, cần theo dõi từng mắt xích: dữ liệu, đánh giá, trạng thái, nội dung, người nhận và kết quả tại hệ thống đích.

Môi trường thử nghiệm giúp thực hiện việc này bằng dữ liệu có kiểm soát và đích nhận đã được thống nhất. Bài hướng dẫn cách thiết kế và ghi bằng chứng cho một lần thử; không thực hiện việc tạo monitor, đổi rule hoặc gửi thông báo thật. Các tên metric, dịch vụ, nhóm và giá trị đều là minh họa.

## 1. Xác định điều mà mỗi mức thử có thể chứng minh

Có thể chia quá trình xác minh thành ba mức:

| Mức thử | Kiểm tra chính | Chưa đủ để chứng minh |
|---|---|---|
| Xem trước cấu hình và nội dung | Query, nhánh message, người nhận dự kiến theo tính năng hỗ trợ | Integration đã giao thành công tới đích |
| Test Notifications | Render và gửi theo ngữ cảnh test được hỗ trợ | Metric thật sẽ tạo đúng chuyển trạng thái hoặc lịch renotify |
| Chuyển trạng thái bằng dữ liệu lab | Chuỗi dữ liệu → monitor → routing → đích nhận | Mọi nguồn, nhóm và tình huống production đều được bao phủ |

Không cần thực hiện mọi mức ngay từ đầu. Đi từ cấu hình có thể đọc được tới gửi thử, rồi tới một diễn tiến monitor thật trong lab sẽ giúp khoanh lỗi nhanh hơn.

Một kết luận có phạm vi rõ có thể là:

```text
Đã xác minh Test Notification của nhóm lab-a/path-a được render đúng
và tới kênh lab đã chọn. Chưa thử chuyển trạng thái từ metric thật,
No Data hoặc renotify theo thời gian.
```

Kết luận đó hữu ích hơn “thông báo đã hoạt động” vì nói rõ bằng chứng hiện có và phần còn thiếu.

## 2. Nhìn đường thông báo như một chuỗi có thể quan sát

```mermaid
flowchart LR
    D[Dữ liệu lab có tag rõ] --> Q[Query và đánh giá]
    Q --> S[Trạng thái đúng nhóm]
    S --> M[Render message theo trạng thái]
    M --> R[Handle và Notification Rules]
    R --> I[Integration hoặc người nhận]
    I --> A[Kết quả tại đích và cách tiếp nhận]
```

Mỗi mắt xích cần một loại bằng chứng khác:

| Mắt xích | Bằng chứng cần có |
|---|---|
| Dữ liệu | Có điểm/bản ghi lab đúng tên, tag và thời gian |
| Đánh giá | Giá trị sau tổng hợp khớp với ý định và ngưỡng |
| Trạng thái | Đúng nhóm chuyển trạng thái như dự kiến |
| Nội dung | Đúng block, tên nhóm, đơn vị, link và hướng xử lý |
| Routing | Đúng tập người nhận, kể cả rule bổ sung và fallback |
| Giao nhận | Có thông báo tại đích hoặc lỗi gửi có thể quan sát |
| Tiếp nhận | Người/đội thử nghiệm hiểu phải làm gì; nếu có Page thì vòng đời phù hợp |

Một thông báo có thể gửi thành công về mặt kỹ thuật nhưng vô ích vì sai nhóm, thiếu link hoặc ghi sai đơn vị. Ngược lại, một message rõ ràng vẫn không có tác dụng nếu đi tới kênh không được đội phụ trách theo dõi.

## 3. Viết hợp đồng thử nghiệm trước khi thay đổi cấu hình

Một hồ sơ ngắn nên có:

```text
Mã lần thử: LAB-NOTIFY-001.
Môi trường: lab.
Mục tiêu: xác minh Alert và Recovery theo từng nhóm.
Monitor thử nghiệm:
Nguồn dữ liệu có kiểm soát:
Nhóm cần thử:
Đích nhận lab và người theo dõi:
Routing hoặc Notification Rules liên quan:
Tình huống phải nhận:
Tình huống không được nhận ở tuyến ngoài phạm vi:
Thời gian dự kiến và múi giờ:
Cách đưa dữ liệu/cấu hình về trạng thái ổn định sau thử:
```

Mã lần thử dùng để đối chiếu tiêu đề và bằng chứng. Nó không phải một tính năng bảo vệ hoặc một scope tự động của Datadog.

Nếu chỉ thử render, ghi rõ chưa có giao nhận. Nếu sẽ gửi thật trong môi trường học, xác định người nhận và những integration/workflow có thể bị kích hoạt. Không coi nhãn `[LAB]` hoặc `[TEST]` là cơ chế tự chuyển mọi thông báo sang một nơi an toàn.

### 3.1. Chọn đích thử có chủ đích

Đích có thể là một kênh, hộp thư hoặc dịch vụ tiếp nhận dành cho lab đã được cấu hình. Cần biết ai quan sát kết quả, có giữ được thời gian nhận và có thể đối chiếu đúng monitor/nhóm không.

Một chuỗi handle trông giống tên kênh không chứng minh integration đó tồn tại hoặc được phép gửi vào kênh. Chọn recipient từ cấu hình được xác nhận, rồi kiểm tra tại đích.

Nếu đường thật đi qua On-Call, webhook hoặc workflow, xác định rõ đang thử tới bước nào. Gửi vào một webhook test chỉ xác minh phần đường tới webhook test, chưa xác minh toàn bộ quy trình trực phía sau.

### 3.2. Giữ bản thử tách biệt về dữ liệu và routing

Một bản clone có thể giúp giữ nguyên hình thức query/message, nhưng cần kiểm tra lại các phần được mang sang:

- Query và môi trường dữ liệu.
- Tag quản lý monitor, team và service.
- Người nhận trong message cùng các điều kiện theo nhóm/trạng thái.
- Notification Rules phù hợp.
- Workflow, incident hoặc các hành động gắn với notification.
- Renotify và cơ chế ở hệ thống nhận.

Mục đích là biết chính xác đường thử, không sao chép một cấu hình rồi giả định chữ “lab” trong tên đã thay mọi mối liên hệ còn lại.

## 4. Kiểm tra Notification Rules cùng monitor tags

Notification Rules có thể thêm người nhận dựa trên tagset của notification. Datadog mô tả tagset này gồm monitor tags và tag của nhóm đang kích hoạt; nếu cùng một key có nhiều giá trị, các giá trị đều được xét. Nhiều rule phù hợp có thể đóng góp người nhận. [Notification Rules và cách matching](https://docs.datadoghq.com/monitors/notify/notification_rules/#how-matching-works)

Vì vậy, chỉ đổi query sang `env:lab` chưa đủ để khẳng định notification không còn khớp rule production. Ví dụ giả định:

```text
Query đã lọc dữ liệu env:lab.
Monitor clone vẫn giữ metadata env:prod.
Rule dựa trên env:prod vẫn cần được kiểm tra ở tập tag notification.
```

Đây là một tình huống cần xác minh bằng cấu hình thực tế, không phải lý do mặc định rằng mọi bản clone đều sai. Đối chiếu cả dữ liệu lẫn metadata và người nhận cuối cùng.

Trong monitor, xem Recipient Summary và những rule đang khớp. Trang Edit có thể cho biết rule có thể khớp khi nhóm mới xuất hiện; trang trạng thái cho biết các rule khớp theo ngữ cảnh hiện có. [Kiểm tra rule trên từng monitor](https://docs.datadoghq.com/monitors/notify/notification_rules/#from-an-individual-monitor)

Nếu một rule tập trung làm tuyến thử ra ngoài phạm vi dự kiến, điều chỉnh bản thử hoặc dùng phạm vi lab phù hợp theo cách quản lý của tổ chức. Không sửa một rule đang dùng cho nhiều monitor chỉ để vượt qua một bài kiểm tra đơn lẻ mà chưa hiểu ảnh hưởng.

## 5. Tạo dữ liệu lab đơn giản, dễ làm cho Alert và Recovery

Một fixture dễ giải thích là gauge có giá trị bình thường và giá trị vi phạm do bạn kiểm soát, không phụ thuộc sự cố thật của ứng dụng.

Ví dụ hợp đồng nguồn:

```text
Metric minh họa: learning.notification.probe.
Loại: gauge, đơn vị tín hiệu thử nghiệm.
Giá trị bình thường: 0.
Giá trị vi phạm: 2.
Tag cố định: env:lab, service:notification-lab.
Nhóm: region,probe.
Hai nhóm hữu hạn: lab-a/path-a và lab-b/path-b.
Mỗi nhóm có một nguồn gửi có thẩm quyền.
```

Metric này không tự tồn tại khi nhập tên vào editor. Cần một nguồn thực hành đã được chuẩn bị và đang gửi dữ liệu. Không cần làm hỏng một phụ thuộc production hoặc tăng tải thật để tạo tình huống.

Truy vấn monitor minh họa:

```text
avg(last_1m):avg:learning.notification.probe{env:lab,service:notification-lab} by {region,probe} > 1
```

Có thể đặt recovery riêng phù hợp, chẳng hạn 0,5 hoặc thấp hơn trong thiết kế học tập. Phải đọc lại toán tử và ngưỡng thật đã lưu. Giá trị 0/2 và window 1 phút chỉ giúp minh họa, không phải mẫu ngưỡng cho ứng dụng sản xuất.

Vì monitor dùng average của cửa sổ, một điểm 2 không bảo đảm lập tức có y > 1. Giữ dữ liệu có kiểm soát đủ để quan sát kết quả đánh giá; ghi thời điểm gửi, timestamp metric và lúc nhóm chuyển trạng thái thay vì hứa một thời gian kích hoạt cố định.

Sau khi gửi nền 0, xác minh các nhóm đã xuất hiện đúng. Dữ liệu không có tag cần thiết hoặc chưa từng gửi không tự trở thành một nhóm OK có thể dùng cho mọi bài thử.
## 6. Chuẩn bị message có thể đối chiếu ở đích

Dùng một mã lần thử cố định trong tiêu đề hoặc nội dung. Không cần tạo hàng loạt giá trị tag metric mới để đánh dấu từng tin.

Tiêu đề minh họa:

```text
[LAB][LAB-NOTIFY-001] Probe {{probe.name}} tại {{region.name}}
```

Nội dung minh họa, giả định nhóm và biến được hỗ trợ:

```text
Mã lần thử: LAB-NOTIFY-001.
Phạm vi: region {{region.name}}, probe {{probe.name}}.

{{#is_alert}}
ALERT từ tín hiệu thử nghiệm.
Giá trị đánh giá: {{value}} đơn vị tín hiệu lab.
Đối chiếu với bước tạo giá trị vi phạm trong hồ sơ thử.
{{/is_alert}}

{{#is_warning}}
WARNING từ cấu hình thử nghiệm nếu mức này được bật.
Kiểm tra tuyến nhận dành cho Warning.
{{/is_warning}}

{{#is_no_data}}
NO DATA theo logic monitor lab.
Kiểm tra thời điểm nguồn thử ngừng gửi và phạm vi ảnh hưởng.
{{/is_no_data}}

{{#is_recovery}}
RECOVERY theo điều kiện monitor lab.
Đối chiếu dữ liệu nền và xác nhận kết quả tại đích.
{{/is_recovery}}

{{#is_renotify}}
Đây là phần bổ sung cho lần nhắc theo cấu hình lab.
Đối chiếu interval, statuses và số lần nhắc đã lưu.
{{/is_renotify}}
```

Mẫu chưa chứa người nhận thật. Chọn đích lab đã xác nhận trong cấu hình gửi và kiểm tra các rule bổ sung. Các block không tự bật Warning, No Data hoặc renotify; chúng chỉ chọn nội dung khi ngữ cảnh tương ứng được tạo. [Notification variables](https://docs.datadoghq.com/monitors/notify/variables/)

Nội dung lab nên là dữ liệu thử đơn giản, không cần payload khách hàng hoặc thông tin xác thực. Điều cần chứng minh là ngữ cảnh và đường đi, không phải việc sao chép toàn bộ dữ liệu ứng dụng thật vào một kênh thử.

## 7. Mức 1: đọc cấu hình, preview và người nhận dự kiến

Trước khi gửi, đối chiếu:

1. Query chỉ lấy nguồn lab và các nhóm dự kiến.
2. Monitor metadata không còn mang ý nghĩa production ngoài chủ đích của bài thử.
3. Nhóm thông báo đúng với đơn vị muốn kiểm tra.
4. Các nhánh message có cặp mở/đóng và biến được hỗ trợ.
5. Đích trực tiếp, rule phù hợp và fallback đã được đọc.
6. Renotify, downtime và hành động tự động có trạng thái đã biết.

Nếu editor có preview, xem cả dữ liệu nguồn và dữ liệu đánh giá theo cấu hình hiện tại. Datadog mô tả Source Data và Evaluated Data Preview như những góc nhìn khác nhau, giúp hiểu query và hành vi dự kiến. [Preview khi cấu hình monitor](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Đừng chỉ xem đường source vượt ngưỡng rồi kết luận y đã vượt. Cửa sổ, average/min/max, delay và độ đầy đủ dữ liệu vẫn có thể làm giá trị đánh giá khác điểm raw mới nhất.

Mức thử này có thể kết luận “cấu hình và người nhận dự kiến khớp hợp đồng”. Nó chưa chứng minh integration đã giao nhận hoặc người trực đã hiểu thông điệp.

## 8. Mức 2: dùng Test Notifications

Datadog hỗ trợ nút `Test Notifications` trên nhiều loại monitor. Trong hộp thoại, chọn chuyển trạng thái được hỗ trợ và group khi giao diện cho phép, rồi dùng `Run Test` để gửi tới người và dịch vụ đã cấu hình. [Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

Điểm cần giữ rõ: `Run Test` có thể tạo thông báo thật ở đích. Nhãn test giúp nhận diện mục đích, không tự thay đổi toàn bộ routing. Bài viết này không bấm nút đó hoặc gửi thay người học.

Quy trình thực hành trong lab:

1. Chọn đúng monitor thử và ghi cấu hình đang được dùng.
2. Kiểm tra lại recipient summary, rule và đích nhận.
3. Chọn một chuyển trạng thái, chẳng hạn Alert, phù hợp cấu hình.
4. Kiểm tra group/ngữ cảnh được chọn hoặc được điền thực tế.
5. Gửi một lần, rồi đối chiếu kết quả ở Datadog và đích nhận.
6. Chỉ chuyển sang trường hợp tiếp theo khi đã phân loại kết quả của lần này.

Không bấm gửi lặp nhiều lần chỉ vì chưa nhìn thấy tin trong vài giây. Kiểm tra trạng thái gửi, kênh đúng và thời gian trước; nếu cứ gửi tiếp, bạn sẽ khó phân biệt tin đến trễ với các lần thử mới.

### 8.1. Bằng chứng của Test Notification

Tài liệu Datadog cho biết test notifications tạo sự kiện có thể tìm trong Events Explorer, có dấu `[TEST]` trong tiêu đề và thông tin người khởi tạo trong nội dung. Biến tag nằm ở sự kiện chi tiết theo nhóm; sự kiện tổng hợp không hiển thị cùng toàn bộ nội dung đó. [Test events và variables](https://docs.datadoghq.com/monitors/notify/#events)

Đối chiếu tối thiểu:

```text
Mã lần thử và monitor:
Chuyển trạng thái được chọn:
Nhóm thực sự được render:
Thời điểm gửi test, múi giờ:
Sự kiện test trong Datadog:
Thời điểm nhận tại đích:
Đích nhận thực tế:
Nội dung/link/biến có đúng không:
Kết luận và giới hạn:
```

Nếu một biến không có giá trị, trước hết kiểm tra loại sự kiện và group thực tế. Không lấy phần tổng hợp làm bằng chứng rằng mọi thông báo chi tiết đều thiếu biến.

### 8.2. Những gì mức này chưa kiểm chứng

Test message thành công chưa xác minh:

- Metric hoặc log thật sẽ khớp query.
- Window và threshold tạo đúng thời điểm Alert.
- Nguồn trở về bình thường làm monitor phục hồi.
- No Data phát sinh đúng theo hợp đồng dữ liệu.
- Renotify chạy đúng interval và dừng đúng giới hạn.
- Mọi nhóm hoặc mọi nhánh fallback đều đã được thử.

Ghi kết quả theo phạm vi này thay vì đánh dấu toàn bộ đường quan sát đã hoàn tất.

## 9. Mức 3: tạo một chuyển trạng thái thật bằng dữ liệu lab

Mục tiêu là có bằng chứng từ nguồn đến đích, sử dụng monitor và dữ liệu thử đã chuẩn bị. Không cần tạo lỗi thực trong một ứng dụng phục vụ người dùng.

### 9.1. Xác minh nền

Với fixture phần 5, giữ cả hai nhóm ở giá trị 0 và xác nhận:

- Điểm có đúng `env`, `service`, `region`, `probe`.
- Query thấy đúng những nhóm dự kiến.
- Giá trị đánh giá y nằm ở vùng bình thường.
- Trạng thái và lịch sử có thể được đối chiếu theo nhóm.
- Đích và route vẫn đúng với lần thử hiện tại.

Nếu monitor chưa có dữ liệu hoặc báo không tìm thấy group, xử lý nguồn và tag trước. Không coi trạng thái chưa được đánh giá là nền OK đã xác minh.

### 9.2. Tạo vi phạm cho đúng một nhóm

Đưa `lab-a/path-a` sang giá trị 2 theo nguồn lab; giữ `lab-b/path-b` ở 0. Ghi timestamp dữ liệu và thời điểm thao tác.

Theo dõi cho tới khi dữ liệu thực sự làm y vi phạm và monitor tạo chuyển trạng thái theo cấu hình. Không cố đoán một mốc cố định bằng “window 1 phút thì đúng 60 giây sẽ có tin”; lịch đánh giá, rollup, delay và nhóm mới có thể tác động.

Trên trang trạng thái monitor, dùng dữ liệu nguồn, dữ liệu đánh giá và chuyển trạng thái để xem đúng nhóm. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/status_page/)

Sau khi có Alert, xác nhận:

```text
Đúng nhóm lab-a/path-a ở trạng thái dự kiến.
Nhóm lab-b/path-b không bị mô tả nhầm là cùng đang vi phạm.
Nội dung đích có đúng biến nhóm và mã lần thử.
Đích nhận khớp tập người nhận dự kiến.
Không có tác động bổ sung ngoài hợp đồng thử trong các đích đã quan sát.
```

Nếu không có khả năng quan sát mọi hệ thống đích, ghi giới hạn đó. Việc không thấy ở một màn hình không chứng minh không có một route khác đã nhận.

### 9.3. Phục hồi bằng dữ liệu

Đưa nhóm lab-a/path-a về 0 và tiếp tục gửi nguồn nền. Đối chiếu khi y đạt điều kiện recovery và nhóm thực sự chuyển trạng thái, rồi kiểm tra notification phục hồi.

Không dùng việc ngừng gửi metric để thay cho phục hồi nếu mục tiêu là “giá trị về bình thường”. Ngừng gửi có thể dẫn tới No Data hoặc giữ trạng thái, tùy cấu hình.

Cũng không dùng nút Resolve như bằng chứng rằng dữ liệu đã đạt recovery. Datadog mô tả manual resolve là thay đổi trạng thái tạm thời; lần đánh giá tiếp theo vẫn theo dữ liệu hiện tại. [Manual resolve và lần đánh giá tiếp theo](https://docs.datadoghq.com/monitors/status/status_page/)

Trong bài thử từ dữ liệu đến đích, phần cần chứng minh là dữ liệu nền làm y đạt điều kiện và recovery đi đúng đường.

### 9.4. Phân biệt giao nhận và xử lý công việc

Nếu đích là kênh chat, ghi đã nhận thông báo tại kênh; đừng tự kết luận đã có người nhận trách nhiệm.

Nếu đích có Page, ticket hoặc workflow, đối chiếu kết quả trong hệ thống đó theo phạm vi thử. Xác nhận nó gộp hay tạo đối tượng thế nào, và Alert/Recovery liên hệ ra sao. Không mặc định hai notification luôn tạo hai sự cố hoặc recovery luôn đóng công việc giống nhau ở mọi integration.

## 10. Mở rộng sang Warning, No Data, renotify và fallback

Chỉ thêm các trường hợp có trong mục tiêu và cấu hình. Đánh dấu phần chưa được hỗ trợ hoặc chưa có dữ liệu đại diện.

### 10.1. Warning và đổi mức

Nếu monitor có Warning, thử ngữ cảnh đó riêng. Người nhận Warning có thể khác Alert; nội dung cũng cần diễn đạt mức cần chú ý thay vì khẩn cấp tuyệt đối.

Nếu cần kiểm tra `Alert → Warning`, xác nhận cả nội dung lẫn đường nhận. Ra khỏi critical chưa có nghĩa nhóm đã hoàn toàn OK. Một test Alert và một test Recovery không tự bao phủ đường chuyển mức này.

### 10.2. No Data

Trước hết cho nhóm báo dữ liệu nền; sau đó dừng đúng nguồn lab đã chọn nếu tình huống này nằm trong kế hoạch. Giữ nguồn khác hoạt động để đối chiếu phạm vi.

Đọc missing-data policy và thời gian áp dụng thực tế. Một nguồn chưa từng gửi không tương đương nguồn đã báo rồi ngừng. Không giả định thêm block `is_no_data` trong message đã bật khả năng thông báo mất dữ liệu.

Khi nguồn trở lại, kiểm tra No Data recovery. Nội dung có thể không có cùng dữ liệu sự kiện như lúc Alert, nên cần xác minh biến và link thật sự được render.

### 10.3. Renotify

Giữ một trạng thái được chọn đủ lâu trong lab, với interval và occurrences đã ghi. Theo dõi các lần nhắc thực tế cùng thời gian nhận.

Một Test Notification không thay thế việc quan sát timer. Phân biệt tin đầu, nhắc, đổi mức và recovery; occurrences không phải tổng mọi loại notification trong suốt vòng đời monitor.

Nếu đường nhận có một cơ chế lặp hoặc escalation khác, ghi rõ nguồn của mỗi tin để tránh kết luận nhầm timer monitor bị lỗi.

### 10.4. Fallback và nhóm mới

Dùng một nhóm thử hữu hạn chưa có nhánh chuyên biệt để xác minh fallback. Chỉ dùng phạm vi đã chuẩn bị; không cần tạo hàng nghìn tag mới để thử routing.

Kiểm tra cả giá trị chưa biết và biến rỗng nếu chúng có thể xuất hiện trong loại monitor. Không cố tình làm mất tag bắt buộc rồi mặc định đó chỉ là lỗi template; nó còn có thể làm nguồn biến mất khỏi query hoặc group.
## 11. Ma trận nghiệm thu đường thông báo

Lập tiêu chí trước khi thử giúp tránh việc thấy một tin ở đích rồi bỏ qua các nhánh chưa hoạt động.

| Trường hợp | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Test Alert cho nhóm A | Đúng nội dung và đích lab A | Sự kiện test, nhóm render, thông báo tại đích |
| Test Recovery cho nhóm A | Lời phục hồi đúng, đội đang theo dõi nhận được | Nội dung recovery và người nhận |
| Alert thật do dữ liệu lab | Đúng nhóm chuyển trạng thái và gửi theo tuyến | Source/evaluated data, transition, kết quả ở đích |
| Recovery thật do giá trị về nền | Trạng thái phục hồi từ dữ liệu và gửi đúng | Dữ liệu nền, điều kiện recovery, notification |
| Nhóm B không bị thay đổi | Không bị mô tả sai là nhóm đang Alert | Trạng thái B và ngữ cảnh message |
| Nhánh Warning được cấu hình | Đúng nội dung/tuyến Warning | Test hoặc transition đại diện |
| No Data được cấu hình | Phản ánh mất nguồn lab, không báo khỏe giả | Chính sách, thời điểm ngừng nguồn, trạng thái và message |
| Renotify | Khoảng và số lần khớp chính sách trong diễn tiến thử | Dòng thời gian phân loại từng sự kiện |
| Nhóm chưa có route chuyên biệt | Có fallback theo thiết kế | Người nhận dự kiến và kết quả thực tế |
| Người nhận ngoài phạm vi | Không có đích ngoài kế hoạch trong phạm vi có thể quan sát | Recipient Summary, rule, xác nhận tại các đích liên quan |

Không gắn PASS cho dòng không được thực hiện. Dùng những mô tả như `chưa thử`, `không thuộc phạm vi`, hoặc `bị chặn do thiếu nguồn lab` cùng lý do rõ ràng.

Một kiểm tra âm cũng cần có khả năng quan sát phù hợp. Ví dụ “không thấy thông báo trong kênh A” chỉ xác nhận quan sát ở kênh A, không đủ chứng minh mọi kênh khác đều không nhận.

## 12. Ghi thời gian để phân biệt phát hiện và giao nhận

Các mốc nên tách riêng:

| Mốc | Ý nghĩa |
|---|---|
| Tạo dữ liệu vi phạm | Nguồn lab bắt đầu gửi hoặc ghi giá trị đã chọn |
| Dữ liệu khả dụng | Có thể nhìn thấy dữ liệu qua truy vấn phù hợp |
| Chuyển trạng thái | Monitor/nhóm thực sự chuyển theo đánh giá |
| Sự kiện/thông báo ở Datadog | Có thông tin notification hoặc lỗi giao nhận tương ứng |
| Nhận tại đích | Kênh, hộp thư hoặc hệ thống nhận có thông báo |
| Tiếp nhận công việc | Người nhận hoặc hệ thống ghi nhận bước xử lý, nếu thuộc phạm vi |

Khoảng từ tạo dữ liệu đến Alert bao gồm thu thập, window và đánh giá. Khoảng từ sự kiện gửi tới lúc nhận liên quan nhiều hơn đến đường giao nhận. Không gộp chúng thành một con số rồi kết luận integration chậm.

Ghi cùng múi giờ hoặc quy đổi về cùng cơ sở thời gian. Nếu timestamp do những hệ thống khác nhau cung cấp, kiểm tra sai lệch đồng hồ và ghi rõ độ chính xác quan sát. Một mốc ghi tay khi mở màn hình không nhất thiết là thời điểm sự kiện thực sự diễn ra.

Định nghĩa mục tiêu thời gian của bài thử trước khi nghiệm thu. Nếu chưa có mục tiêu, chỉ báo cáo các mốc đo được; đừng tự tuyên bố “đủ nhanh” cho mọi tình huống sản xuất.

## 13. Hồ sơ bằng chứng ngắn nhưng lần theo được

Một bảng kết quả có thể dùng cấu trúc:

```text
Mã lần thử:
Người thực hiện và thời gian:
Mục tiêu/phạm vi:
Monitor và phiên bản cấu hình đang kiểm tra:
Query/scope/group by:
Notification grouping:
Recipient Summary và rule liên quan:
Đích thử đã thống nhất:

Mã tình huống:
Đầu vào và trạng thái ban đầu:
Kết quả dự kiến:
Thao tác hoặc dữ liệu đã tạo:
Thời điểm và múi giờ:
Trạng thái thực tế của nhóm:
Sự kiện tại Datadog:
Kết quả tại đích:
Nội dung, link và biến đã đối chiếu:
Tác động bổ sung đã quan sát:
PASS/FAIL/chưa thử cùng lý do:

Phần đã chứng minh:
Phần chưa chứng minh:
Việc cần sửa và người phụ trách:
Trạng thái cuối của tài nguyên lab:
```

Có thể giữ liên kết đến monitor, event và thông báo ở đích nếu được hệ thống cho phép. Chỉ lưu phần cần thiết để đối chiếu; không đưa API key, token, webhook secret hoặc payload nhạy cảm vào hồ sơ thử.

Một ảnh chụp message có thể chứng minh nội dung đã xuất hiện, nhưng không tự chứng minh query nào tạo ra nó. Vì thế, giữ cả mã lần thử, monitor, nhóm và các mốc. Bằng chứng cần nối được hai phía thay vì là các ảnh rời không có ngữ cảnh.

Nếu kết quả là FAIL, viết cụ thể mắt xích đầu tiên không khớp. Ví dụ:

```text
Dữ liệu lab và transition Alert đúng. Message được render đúng nhóm.
Recipient Summary có thêm một rule ngoài dự kiến. Chưa gửi tiếp cho
đến khi bản thử có tuyến phù hợp; phần giao nhận chưa được nghiệm thu.
```

Hoặc:

```text
Test Notification tới được kênh lab. Chuyển trạng thái thật chưa tạo ra
vì query không thấy tag probe trên nguồn. Chưa kết luận đường dữ liệu
đến monitor đã đạt.
```

Đây là các mẫu ghi kết quả, không phải sự kiện đã được thực hiện trong tài khoản bởi bài viết.

## 14. Khoanh lỗi theo mắt xích đầu tiên bị đứt

### 14.1. Không có dữ liệu hoặc không có nhóm

Kiểm tra tên metric/nguồn, tag, scope, timestamp và việc nguồn lab đã thực sự gửi. Một giá trị hiển thị ở một dashboard với bộ lọc rộng hơn chưa chứng minh query monitor thấy đúng nhóm.

Nếu thêm group by rồi nhóm biến mất, kiểm tra tag bắt buộc có trên dữ liệu không. Đừng bắt đầu bằng việc thay người nhận khi monitor chưa có đầu vào để đánh giá.

### 14.2. Có dữ liệu nhưng không chuyển Alert

Xem y đã tổng hợp, window, toán tử, ngưỡng, evaluation delay, new group delay và yêu cầu full window. Một điểm raw 2 trong ví dụ không tự chứng minh average của cửa sổ đã lớn hơn 1.

Nếu lần đánh giá bị bỏ qua do dữ liệu thưa, trạng thái có thể được giữ lại. Datadog phân biệt lần đánh giá với trạng thái monitor và theo dõi theo nhóm. [Trạng thái và dữ liệu đánh giá](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Không giảm ngưỡng hoặc bỏ delay ngẫu nhiên chỉ để có tin gửi nhanh, vì như vậy có thể làm bài thử không còn phản ánh cấu hình muốn xác minh.

### 14.3. Đã Alert nhưng không tạo nội dung/người nhận mong đợi

Kiểm tra block điều kiện, tên biến, vị trí handle, route theo trạng thái và tagset. Một `is_exact_match` không thỏa có thể làm nhánh người nhận không xuất hiện; một handle ở phần chung có thể gây gửi nhiều hơn dự kiến.

Đối chiếu cả Notification Rules. Một rule đang khớp có thể bổ sung đích mà phần message không viết trực tiếp. Nếu dùng fallback động, kiểm tra điều kiện nào dẫn tới fallback và người nhận có thật sự được cấu hình không.

### 14.4. Có sự kiện gửi nhưng đích không nhận

Đối với lỗi gửi integration, tài liệu Datadog hướng dẫn tìm trong Events Explorer:

```text
@evt.type:integration_sync_failure
```

Thu hẹp theo thời gian thử và xem tiêu đề/nội dung để xác định đích bị lỗi. Các lỗi email không tạo cùng loại sự kiện này; kiểm tra riêng tùy chọn nhận email và đường hộp thư khi thử qua email. [Missing notifications](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#missing-notifications)

Không thấy sự kiện lỗi cũng chưa phải xác nhận giao nhận thành công ở mọi kênh. Cần bằng chứng tại đích hoặc thông tin tiếp nhận của integration trong phạm vi có thể quan sát.

### 14.5. Đích nhận nhưng nội dung sai

Kiểm tra group thực tế, dữ liệu có sẵn trong loại event và cách escape/format. Một thông báo Recovery có thể không có cùng log message hoặc span đại diện như lúc Alert.

Nếu kênh hiển thị Markdown khác editor, chuyển phần quan trọng sang cấu trúc đơn giản. Đừng coi việc bảng bị vỡ cột là một lỗi của query monitor; đó là vấn đề render cần kiểm tra ở đích.

### 14.6. Nhận nhiều tin gần giống nhau

Phân loại theo monitor, nhóm, loại chuyển trạng thái và renotify. Kiểm tra route đa đích, nhiều rule phù hợp và hệ thống nhận có lớp nhắc riêng không.

Một event tới hai kênh có thể là thiết kế đúng. Hai monitor cùng nhận dữ liệu lab cũng có thể cùng gửi. Ghi cấu hình nguồn trước khi kết luận có lỗi gửi trùng và sửa một phần không liên quan.

## 15. Kết thúc lần thử trong trạng thái được hiểu rõ

Một lần thử chưa trọn vẹn nếu nguồn bị bỏ lại ở giá trị vi phạm, renotify tiếp tục chạy hoặc bản thử giữ một route tạm mà không ai quản lý.

Khi kết thúc:

1. Đưa dữ liệu lab về trạng thái nền theo kế hoạch và xác nhận recovery nếu đó là mục tiêu.
2. Quyết định bản monitor thử sẽ được giữ làm tài nguyên học hay ngừng sử dụng theo quy trình của môi trường.
3. Kiểm tra nguồn dữ liệu, renotify, rule hoặc đích tạm không còn tạo tác động ngoài kế hoạch.
4. Ghi những đối tượng thử còn được giữ, người phụ trách và cách dùng cho lần sau.
5. Lưu kết quả cùng các trường hợp chưa thử và việc cần sửa.

Ngừng gửi gauge ngay sau bài thử có thể tạo No Data nếu monitor vẫn hoạt động và mong đợi nguồn đều. Vì vậy, cách kết thúc phải nhất quán với cách monitor được giữ hoặc ngừng dùng; không chỉ đóng tab rồi coi bài thử đã hết.

Nếu một cấu hình dùng chung với các bài thử khác, không tự xóa hay đổi rộng để dọn cho tiện. Phần kết thúc cần giữ rõ phạm vi sở hữu và những quan hệ đang được dùng.

## 16. Bài thực hành hoàn chỉnh theo phạm vi nhỏ

Thực hiện hoặc mô phỏng một hồ sơ có ba phần:

### Phần A: Xác định đường đi

Chọn một monitor lab, hai nhóm hữu hạn và một đích nhận lab. Viết query, metadata, message, nhóm thông báo, rule và tập người nhận dự kiến. Chỉ ra những nơi có thể bổ sung hành động hoặc người nhận.

Kết quả cần có: một sơ đồ hoặc bảng đủ để người khác giải thích dữ liệu đi qua đâu và thông báo dự kiến tới nơi nào.

### Phần B: Xác minh hai mức gửi

Đầu tiên thử nội dung và Test Notifications ở ngữ cảnh được hỗ trợ. Sau đó, nếu có nguồn lab được kiểm soát, tạo Alert và Recovery bằng dữ liệu như phần 9.

Ghi riêng kết quả từng mức. Nếu chỉ hoàn thành Test Notification, kết luận dừng ở render/giao nhận của ngữ cảnh đó; không đánh dấu chuỗi dữ liệu đến monitor đã được thử.

### Phần C: Thêm một tình huống dễ bị bỏ sót

Chọn một trường hợp phù hợp: nhóm mới đi fallback, Recovery thiếu dữ liệu sự kiện, No Data, một lần nhắc có giới hạn hoặc một rule bổ sung người nhận.

Viết kết quả mong đợi trước, kiểm tra theo khả năng môi trường và lưu giới hạn quan sát. Không cần gửi hàng loạt hoặc tạo sự cố production để bao phủ tình huống.

Một đường thông báo được xác minh bằng những bằng chứng nối được nguồn dữ liệu, trạng thái, ngữ cảnh nhóm và kết quả tại đích. Khi mỗi kết luận nói rõ mức thử và phần chưa bao phủ, nhóm vận hành có thể tin vào những gì đã kiểm chứng và biết chính xác việc nào cần tiếp tục.