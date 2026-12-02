# Giám sát mất kết nối Agent và host ngừng gửi dữ liệu

Một hệ thống có thể tiếp tục phục vụ request trong khi Agent không gửi được telemetry. Tình huống ngược lại cũng xảy ra: Agent còn gửi heartbeat nhưng ứng dụng trả lỗi. Vì vậy, cảnh báo host ngừng báo dữ liệu cần mô tả đúng điều được quan sát, có phạm vi host rõ và một đường kiểm chứng sức khỏe độc lập.

Bài này hướng dẫn thiết kế cảnh báo cho tính liên tục của dữ liệu Agent trong Datadog, phân biệt Host monitor với missing-data của metric và xây dựng một bài thử có cả mất tín hiệu lẫn khôi phục. Các thời gian dùng trong ví dụ là cấu hình lab để học, cần điều chỉnh theo nhịp thu, độ trễ và yêu cầu vận hành thật.

## 1. Phân biệt bốn loại sức khỏe

| Lớp | Câu hỏi | Bằng chứng ví dụ |
| --- | --- | --- |
| Agent process | Tiến trình/bộ thu còn chạy trên máy không? | Service manager, container state, Agent status |
| Đường gửi telemetry | Dữ liệu có tới Datadog đúng nơi và đúng hạn không? | Heartbeat, metric mới, submission errors |
| Host | Hệ điều hành và tài nguyên máy có hoạt động không? | Cloud control plane, console, OS diagnostics |
| Ứng dụng | Người dùng có thực hiện được thao tác không? | HTTP test, request metrics, errors và traces |

Một cảnh báo Agent ngừng reporting trực tiếp nói rằng tính liên tục của quan sát đang mất. Nguyên nhân có thể là Agent dừng, host tắt, lỗi mạng outbound, DNS/proxy/TLS, credential sai, gửi sang site khác hoặc identity thay đổi.

Không tự viết thông điệp “server đã chết” nếu chỉ có bằng chứng heartbeat mất. Cách diễn đạt phù hợp hơn là “không nhận heartbeat Agent của host trong khoảng cấu hình; cần xác minh host và đường thu thập”.

Cũng không kết luận “ứng dụng ổn” chỉ vì `datadog.agent.up` còn OK. Một integration có thể lỗi, một log source có thể ngừng đọc hoặc ứng dụng có lỗi nghiệp vụ trong khi Agent vẫn hoạt động bình thường.

## 2. Những tín hiệu liên quan không có cùng ý nghĩa

Datadog mô tả service check `datadog.agent.up` là heartbeat Agent báo OK khi kết nối được tới Datadog. Metric `datadog.agent.running` báo giá trị 1 khi Agent hoạt động và reporting; `datadog.agent.started` giúp nhận biết lần khởi động. [Tài liệu Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

| Tín hiệu | Cách dùng trong điều tra | Giới hạn |
| --- | --- | --- |
| `datadog.agent.up` | Cơ sở cho Host monitor theo dõi reporting | Không phải HTTP health check ứng dụng |
| `datadog.agent.running` | Xem metric reporting theo host/thời gian | Khi Agent chết thường là mất điểm, không phải tự phát số 0 |
| `datadog.agent.started` | Đối chiếu restart với thời điểm mất dữ liệu | Không chứng minh nguyên nhân restart |
| System metrics | Xem các check hệ thống còn gửi không | Một metric riêng thiếu có thể là lỗi check/phạm vi |
| Cloud metrics/state | Đối chiếu bằng nguồn khác | Có nhịp/độ trễ riêng, không thay heartbeat Agent |
| Logs/traces | Kiểm tra phần pipeline/tín hiệu tương ứng | Có thể có sampling, buffering hoặc phạm vi khác |

Đừng kỳ vọng Agent đã dừng vẫn gửi một trạng thái CRITICAL cuối cùng đáng tin cậy. Thiết kế cần nhận ra sự vắng mặt của tín hiệu từng được kỳ vọng xuất hiện.

Đó là khác biệt giữa “giá trị được đo là 0” và “không có phép đo”. Hai trạng thái phải được giữ riêng trong cách đọc graph, query và alert policy.

## 3. Chọn Host monitor cho bài toán reporting của Agent

Host monitor được thiết kế để kiểm tra host có tiếp tục gửi `datadog.agent.up` hay không. Trong giao diện hiện hành, có thể tạo tại Monitors → New Monitor → Host, chọn host/tags và dùng Check Alert cho host ngừng reporting hoặc Cluster Alert cho tỷ lệ host ngừng reporting. [Tài liệu Host Monitor](https://docs.datadoghq.com/monitors/types/host/).

Một thiết kế lab đơn giản:

```text
Mục tiêu: một host thử từng gửi heartbeat hợp lệ
Loại: Host monitor, Check Alert
Scope: host lab đã xác minh và tag lab nếu phù hợp
Thời gian mất heartbeat: 3 phút, chỉ là giá trị thử
Tên: [LAB] Agent ngừng reporting trên host thử
Thông báo: kênh thử đã được nhóm cho phép
```

Giữ scope hẹp ở lần đầu để giải thích được mỗi lần chuyển trạng thái. Sau khi test thành công, mới mở rộng bằng tags cho một nhóm host có cùng chính sách tồn tại và cùng người chịu trách nhiệm.

Đọc preview của monitor trước khi lưu. Một filter không trả đúng host có thể tạo cảm giác monitor đã được thiết lập, nhưng thực tế không theo dõi đối tượng định thử.

Đừng sao chép query/service-check options của một loại monitor khác rồi giả định chúng có cùng hành vi với Host monitor. Kiểm tra các trường được UI/API của loại đang chọn hỗ trợ và xác nhận hiệu lực qua một lần mất tín hiệu có kiểm soát.

## 4. Scope phải khớp tập host bạn kỳ vọng

Độ phủ cảnh báo bắt đầu từ một câu hỏi ngoài telemetry: những host nào phải luôn tồn tại và gửi dữ liệu?

Ví dụ quy ước tags của một tổ chức:

| Nhóm | Tags minh họa | Ý định |
| --- | --- | --- |
| Máy production chạy liên tục | `env:prod`, `telemetry_policy:continuous` | Mất reporting cần được điều tra |
| Máy thử tắt sau giờ làm | `env:lab`, `telemetry_policy:scheduled` | Theo lịch, không mặc định page cả đêm |
| Worker co giãn ngắn hạn | `workload_class:ephemeral` | Theo dõi capacity/replica thay vì từng identity mãi mãi |
| Máy đã decommission | Trạng thái quản lý hạ tầng đã đổi | Rút khỏi tập kỳ vọng theo quy trình |

Tên tags trên chỉ là ví dụ do nhóm tự quản lý, không phải tag mặc định Datadog tự cấp.

Với Host monitor, include dùng logic AND giữa các điều kiện; exclude dùng OR. Xác minh trên các host thực tế, nhất là khi thêm nhiều tag hoặc ngoại lệ. [Tài liệu phạm vi Host Monitor](https://docs.datadoghq.com/monitors/types/host/#pick-hosts-by-name-or-tag).

Các lỗi phổ biến:

```text
Host cần báo động chưa được gắn tag nên nằm ngoài monitor
Tag environment sai làm monitor theo dõi nhầm môi trường
Exclusion quá rộng loại mất host quan trọng
Một tag lifecycle đổi mà monitor không còn khớp đối tượng cũ
Hostname thay sau triển khai làm mất liên kết với kỳ vọng ban đầu
```

Dùng một bảng inventory kỳ vọng do IaC/cloud/CMDB hoặc quy trình triển khai quản lý để đối chiếu. Không lấy đúng tập “host đang gửi dữ liệu” làm bằng chứng rằng không thiếu máy nào, vì máy chưa bao giờ gửi sẽ không tự xuất hiện trong tập đó.

## 5. Host chưa từng reporting là một khoảng trống khác

Một monitor trên dữ liệu động cần biết nhóm/series để đánh giá. Datadog lưu ý monitor phải từng có dữ liệu có thể đánh giá trước khi thông báo missing data; tạo scope cho một service chưa hề báo dữ liệu không tự bảo đảm phát hiện nó. [Tài liệu Configure Monitors](https://docs.datadoghq.com/monitors/configuration/#no-data).

Ví dụ nhóm dự kiến triển khai ba máy A, B, C. A và B đã báo heartbeat; C cài Agent sai từ đầu và chưa gửi điểm nào. Một test dừng Agent A thành công chỉ chứng minh cảnh báo cho nhóm A đã được nhận diện. Nó chưa chứng minh sẽ có cảnh báo “C thiếu” nếu C chưa từng được thấy.

Vì vậy cần hai yêu cầu:

| Yêu cầu | Cách xác minh |
| --- | --- |
| Host đã onboard không được biến mất im lặng | Kiểm tra mất reporting của host đã có heartbeat |
| Host mới phải onboard thành công | Đối chiếu inventory/deployment expected với dữ liệu nhận được |

Một tiêu chí rollout có thể là “mỗi máy phải có identity và dữ liệu mới trong thời gian đã quy định sau provision”. Khi không đạt, pipeline/provisioning báo onboarding lỗi, thay vì chờ một monitor có thể chưa có group để đánh giá.

Không coi một trang monitor trống là màu xanh cho toàn bộ fleet. Cần phân biệt không có nhóm được tìm thấy với nhóm đã được đánh giá là OK.

## 6. Chọn thời gian mất tín hiệu theo yêu cầu vận hành

Ngưỡng ngắn phát hiện nhanh hơn nhưng nhạy hơn với độ trễ/jitter. Ngưỡng dài giảm nhiễu nhưng kéo dài khoảng không nhìn thấy hệ thống.

Để chọn thời gian, ghi:

```text
Nhịp phát heartbeat/metric thực tế
Độ trễ bình thường trên đường ingest
Khoảng gián đoạn ngắn thường gặp khi restart/update
Thời gian phát hiện tối đa mà nhóm chấp nhận
Tần suất đánh giá và các delay áp dụng cho monitor
Thời gian đưa thông báo tới người trực
```

Ví dụ một lab có ngưỡng mất heartbeat 3 phút. Dừng Agent lúc 10:00 không có nghĩa thông báo chắc chắn đến đúng 10:03:00. Điểm OK cuối có thể đến trước/sau thao tác dừng do nhịp thu và đường gửi; monitor đánh giá theo lịch; notification cũng có đường xử lý riêng.

Cách đo tốt là:

```text
t_last_ok: thời điểm heartbeat hợp lệ cuối được dùng
 t_stop: thời điểm thao tác dừng Agent
 t_state: thời điểm monitor đổi trạng thái
 t_notify: thời điểm kênh thử nhận thông báo
```

So sánh `t_state - t_last_ok` với cấu hình và `t_notify - t_stop` với nhu cầu phát hiện đầu cuối. Ghi timezone để không so hai dấu thời gian khác múi giờ.

Không rút ngưỡng sát một lần report chỉ vì muốn bài test chạy nhanh. Một ngưỡng chỉ có ý nghĩa sau khi bạn hiểu độ mới và khoảng trống tự nhiên của dữ liệu.

## 7. Theo từng host và theo tỷ lệ fleet giải quyết hai nhu cầu

Check Alert phù hợp khi mỗi host cụ thể quan trọng. Cluster Alert giúp nhận ra nhiều host cùng mất reporting theo tỷ lệ và nhóm đã chọn.

Ví dụ toán học để hiểu ý nghĩa tỷ lệ:

| Tập đang so sánh | Host mất reporting | Tỷ lệ |
| --- | --- | --- |
| 20 host | 1 | 5% |
| 20 host | 3 | 15% |
| Một nhóm 3 host | 1 | khoảng 33,3% |

Một sự cố mất một host có thể nhỏ khi nhìn toàn fleet nhưng lớn với nhóm chỉ có ba máy. Vì vậy, nhóm theo cluster, zone hoặc vai trò có thể phù hợp nếu metadata đủ tin cậy và nhóm đó thực sự có cùng chính sách.

Đừng chọn một tỷ lệ mà không hiểu mẫu số monitor đang dùng: host nào được include, loại trừ, nhóm ra sao và vòng đời có thay đổi không. Mẫu số của một tập động không tự bằng số replica mong muốn của hệ thống.

Một thiết kế thực tế có thể kết hợp cảnh báo cho host đặc biệt quan trọng và cảnh báo fleet để nhận ra lỗi chung. Cần route/correlation phù hợp để một lỗi proxy chung không tạo hàng trăm hành động xử lý độc lập giống nhau.

Nếu nhiều host mất tín hiệu cùng thời điểm, ưu tiên kiểm tra nguyên nhân chia sẻ như egress, DNS, proxy, rollout Agent hoặc cấu hình credential trước khi restart từng máy.

## 8. Metric monitor với missing data dùng cho một câu hỏi cụ thể

Host monitor là lựa chọn trực tiếp cho heartbeat Agent; metric monitor hữu ích khi muốn theo dõi sự liên tục của một metric cụ thể hoặc một bộ thu khác không có heartbeat tương đương.

Một query để quan sát, chưa phải cấu hình cảnh báo hoàn chỉnh:

```text
avg:datadog.agent.running{env:lab} by {host}
```

Khi Agent dừng, series có thể không còn điểm mới. Điều kiện “giá trị thấp hơn 1” không tự thay thế missing-data policy. Query phải trả lời cả trường hợp có giá trị và trường hợp không có kết quả.

Với metric monitor, chọn rõ hành vi khi thiếu dữ liệu, chẳng hạn hiển thị NO DATA và gửi thông báo nếu mục tiêu là nhận biết khoảng trống. Một đường giữ trạng thái cũ hoặc tự resolve không có cùng ý nghĩa. Dùng các tùy chọn được loại monitor và UI hiện tại hỗ trợ. [Tài liệu Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/).

Tách hai câu hỏi:

```text
Giá trị metric có vượt ngưỡng không?
Metric vốn phải có liên tục có còn được gửi không?
```

Ví dụ CPU monitor phát hiện CPU cao không tự bảo vệ bạn khi toàn bộ CPU metrics ngừng đến. Ngược lại, traffic metric bằng 0 có thể hợp lệ ở service không có request; dùng nó làm heartbeat dễ gây kết luận sai.

Nếu mục tiêu là mất một integration riêng, chọn tín hiệu/check thuộc integration đó, không chỉ dùng heartbeat của Core Agent rồi kết luận tất cả checks đều khỏe.

## 9. Tránh che missing data bằng công thức query

Một công thức làm graph dễ nhìn có thể làm cảnh báo khó hiểu. Ví dụ lấp mọi khoảng trống bằng 0 thay đổi vấn đề từ “dữ liệu mất” sang “giá trị bằng 0 được tính”.

| Thao tác | Cần đánh giá |
| --- | --- |
| `default_zero()` | Missing-data policy có còn phản ánh sự vắng mặt dữ liệu không? |
| Giữ giá trị cuối/interpolation | Một giá trị cũ có đang tạo cảm giác còn reporting không? |
| Gộp mọi host thành một series | Host còn hoạt động có che host đã mất không? |
| Công thức nhiều metric | Một thành phần thiếu có làm kết quả không đánh giá được không? |
| Rollup lớn | Bucket có phù hợp evaluation window và độ mới cần phát hiện không? |

Nếu mười Agent gửi giá trị 1 mà query lấy average trên các điểm còn tồn tại, một Agent biến mất không nhất thiết kéo average xuống 0,9. Những host không còn điểm có thể không tham gia phép tính như bạn tưởng.

Datadog có hướng dẫn chẩn đoán missing data theo evaluation window, delay, full-window requirement, tags và rollup. Đối chiếu query nguồn ở cùng khoảng thời gian trước khi sửa ngưỡng. [Tài liệu Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Với mục tiêu heartbeat, ưu tiên biểu thức đơn giản, group/identity rõ và policy missing data được kiểm chứng. Không dùng nhiều phép biến đổi chỉ để biểu đồ trông liên tục.

## 10. Các delay và lifecycle có thể làm kết quả khác dự đoán

Cần đọc các tùy chọn đang áp dụng cho monitor:

| Tùy chọn | Câu hỏi cần trả lời |
| --- | --- |
| Evaluation window | Dữ liệu trong khoảng nào được đánh giá? |
| Evaluation delay | Monitor có nhìn lùi lại quá khứ để đợi dữ liệu đến không? |
| New group delay | Group mới có được chờ khởi động trước khi đánh giá không? |
| Full-window requirement | Cửa sổ thiếu điểm có làm evaluation bị bỏ qua không? |
| Auto-resolve | Trạng thái có thể resolve mà chưa có dữ liệu mới không? |
| Group retention | Group ngừng reporting được giữ trong status bao lâu? |

Không phải mọi tùy chọn đều có ở mọi monitor type. Đọc cấu hình của monitor đang kiểm tra, không áp cả bộ cài đặt từ một ví dụ khác.

Dữ liệu cloud thường có độ trễ khác Agent; hướng dẫn Datadog khuyến nghị đánh giá delay và full-window settings phù hợp dữ liệu thưa/backfilled. Không sao chép delay dài của cloud metrics sang heartbeat Agent mà không xem ảnh hưởng thời gian phát hiện. [Hướng dẫn Adjusting No Data Alerts](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Một group biến mất khỏi trang status sau thời gian giữ không phải bằng chứng host đã phục hồi. Tương tự, auto-resolve là hành vi cấu hình; recovery cần được xác minh bằng tín hiệu mới nếu mục tiêu là khôi phục visibility.

Theo tài liệu, monitor groups có thể còn hiển thị sau khi ngừng gửi, và hành vi retention phụ thuộc loại/cấu hình. [Hướng dẫn monitor groups và thay đổi settings](https://docs.datadoghq.com/monitors/guide/why-did-my-monitor-settings-change-not-take-effect/).

## 11. Thông báo phải dẫn tới một hành động kiểm chứng

Một alert hữu ích cần nêu host/group, scope, thời gian mất tín hiệu và bước đầu tiên. Không gửi một câu “No data” không có đối tượng hoặc một khẳng định nguyên nhân chưa được xác minh.

Mẫu nội dung để điều chỉnh trong UI:

```text
Mục tiêu monitor: tính liên tục heartbeat Agent.
Đối tượng: host/group của lần chuyển trạng thái này.
Scope: môi trường và nhóm host đã cấu hình.

Khi mất heartbeat:
- Đối chiếu host còn phải tồn tại hay đang bảo trì/decommission.
- Kiểm tra process/container Agent và đường gửi tới Datadog.
- Đối chiếu cloud state hoặc kiểm tra ứng dụng độc lập.

Khi reporting trở lại:
- Xác nhận có heartbeat và metric mới đúng identity.
- Ghi khoảng mất visibility và nguyên nhân nếu đã biết.

Runbook: đường dẫn tài liệu nội bộ được nhóm quản lý.
Owner: nhóm chịu trách nhiệm môi trường này.
```

Dùng biến host/group mà editor hỗ trợ và preview với dữ liệu thật trước khi lưu. Nếu dùng conditional blocks, cần xử lý đúng trạng thái alert/no-data/recovery có thể xảy ra; đừng đặt mọi recipient trong một nhánh không khớp trạng thái cần gửi. [Tài liệu notification variables](https://docs.datadoghq.com/monitors/notify/variables/).

Phân biệt monitor đổi trạng thái với notification được gửi. Routing sai, downtime, conditional block hoặc kênh tích hợp lỗi có thể làm người trực không nhận tin dù monitor có transition.

Trong lab, chọn kênh thử được cho phép, ghi người chịu trách nhiệm và kỳ vọng cho cả alert lẫn recovery. Nút test notification giúp kiểm tra một phần đường gửi; nó không thay thế bài thử mất heartbeat thực tế.

## 12. Lab: dừng riêng Agent, giữ ứng dụng hoạt động

Dùng một host lab đang reporting và đã được monitor nhìn thấy. Không thử trên host production hoặc bộ thu dùng chung khi chưa có một kế hoạch thử thích hợp.

Chuẩn bị:

```text
Một Agent đúng identity và có dữ liệu mới
Host monitor scope đúng host lab
Thời gian missing heartbeat đã ghi
Kênh thử nhận thông báo và không bị downtime ngoài ý định
Một cách khởi động lại Agent đã được xác định trước
Một ứng dụng/test độc lập nếu muốn chứng minh khác biệt với downtime
```

Đầu tiên ghi Agent version, hostname và thời gian gần nhất có dữ liệu. Với Agent Docker có tên `dd-agent` trong lab:

```bash
docker context show
docker ps --filter name=dd-agent
docker exec dd-agent agent status
```

Lệnh status cung cấp trạng thái Agent và các checks; dùng đúng lệnh cho kiểu cài đặt thực tế. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Sau khi đã xác minh đúng container, dừng riêng Agent:

```bash
docker stop dd-agent
```

Không dừng Docker daemon hoặc toàn bộ Compose application nếu mục tiêu chỉ là kiểm tra mất reporting của Agent. Một supervisor/orchestrator có thể tạo lại Agent; nếu nó phục hồi trước ngưỡng, không có alert có thể là kết quả đúng cho bài thử đó.

Ghi thời điểm thao tác, heartbeat cuối, monitor transition và notification. Kiểm tra ứng dụng độc lập trong cùng khoảng nếu đã chuẩn bị. Một kết quả đáng học là ứng dụng vẫn phản hồi trong khi monitor báo mất Agent telemetry.

## 13. Khôi phục và chứng minh dữ liệu thực sự trở lại

Với container lab bị dừng ở trên:

```bash
docker start dd-agent
docker exec dd-agent agent status
```

Đợi các chu kỳ thu/gửi và evaluation cần thiết, rồi kiểm tra:

| Mốc | Bằng chứng cần có |
| --- | --- |
| Agent chạy lại | Process/container cùng status phù hợp |
| Identity đúng | Hostname/alias không vô tình đổi sang host khác |
| Heartbeat trở lại | Điểm/check mới sau thời điểm start |
| Dữ liệu phục hồi | Một metric host mới, đúng timestamp và scope |
| Monitor phục hồi | Transition phù hợp với policy đã cấu hình |
| Notification recovery | Kênh thử nhận nếu cấu hình yêu cầu |

Một ô xanh do auto-resolve chưa đủ. Một metric cũ trên graph cũng chưa đủ. Cần điểm mới sau thời điểm khôi phục với identity đúng.

Mẫu timeline giả để tập ghi nhận, không phải SLA cố định:

```text
10:00:00  Dừng Agent lab
10:00:xx  Xác định heartbeat OK cuối từ dữ liệu
10:03:xx  Monitor chuyển trạng thái theo ngưỡng đã chọn
10:04:00  Khởi động Agent lại
10:04:xx  Có heartbeat và metric mới
10:05:xx  Monitor/notification recovery được xác nhận
```

Sau thử nghiệm, xác minh không còn container lab bị dừng, monitor test không route nhầm tới production và các thay đổi tạm đã được xử lý. Nếu bài test không ra như dự đoán, giữ timeline và điều tra cấu hình trước khi lặp lại thao tác dừng nhiều lần.

## 14. Điều tra khi Agent còn chạy nhưng dữ liệu mất

Dùng một cây quyết định dựa trên bằng chứng:

```text
Host còn phải tồn tại không?
  Nếu không: đối chiếu quy trình lifecycle.
  Nếu có: còn truy cập được host qua kênh quản lý phù hợp không?
    Agent process/container còn chạy?
      Không: xem lỗi startup, restart, OOM, service manager.
      Có: đọc Agent status/logs và trạng thái submission.
        Tất cả tín hiệu mất: kiểm tra đường gửi/site/key/identity.
        Chỉ một integration mất: xem check và endpoint riêng.
        Chỉ logs/traces mất: kiểm tra pipeline tương ứng.
```

Những nhóm nguyên nhân cần xem:

| Nhóm | Ví dụ bằng chứng |
| --- | --- |
| Lifecycle host | Cloud instance đã terminate, autoscaling event, maintenance |
| Agent lifecycle | Container Exited, restart tăng, startup error |
| Resource pressure | OOM hoặc disk gây Agent không vận hành bình thường |
| Egress | DNS failure, timeout, proxy lỗi, TLS trust issue |
| Authentication/config | Key bị thu hồi, site/org sai, cấu hình mới chưa áp dụng |
| Identity/tag | Hostname hoặc scope đổi, dữ liệu đến một group khác |
| Một check riêng | Check có lỗi dù Core Agent vẫn reporting |
| Backend/view | Sai timeframe, filter, dữ liệu đến trễ hoặc status chưa phản ánh |

Datadog hướng dẫn đối chiếu internet/proxy, API key, site, số Agent và status/logs khi xử lý lỗi. Dùng output đã loại secret khi cần trao đổi chẩn đoán. [Tài liệu Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/).

Không restart Agent trước khi ghi lỗi cần thiết nếu thao tác đó sẽ làm mất bằng chứng. Restart có thể phục hồi tạm, nhưng không xác định tại sao lỗi lặp lại hoặc liệu dữ liệu còn đang bị gửi nhầm nơi.

## 15. Đối chiếu bằng nguồn độc lập

Một quan sát thứ hai giúp tránh quy nhầm mọi khoảng trống telemetry thành downtime. Nguồn độc lập cần có đường thu khác với Agent đang mất tín hiệu.

| Agent telemetry | Kiểm tra ứng dụng/cloud | Hướng suy luận |
| --- | --- | --- |
| Mất | Ứng dụng vẫn phản hồi đúng | Ưu tiên lỗi Agent/đường thu; vẫn đánh giá phần coverage đã mất |
| Mất | Ứng dụng cũng không phản hồi | Có thể là host/network/workload; cần thêm bằng chứng |
| Còn | Ứng dụng lỗi | Điều tra ứng dụng/dependency, không đóng sự cố vì Agent khỏe |
| Mất trên nhiều host | Cloud resources còn running | Kiểm tra đường chung như proxy/egress/rollout |

Datadog HTTP tests có thể kiểm tra response, status hoặc latency từ managed/private locations. Chọn vị trí theo đường người dùng và mục tiêu cần đo. [Tài liệu Synthetic HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Tuy vậy, một probe đặt cùng host với Agent không còn độc lập trước lỗi mất host. Một probe nằm sau cùng proxy lỗi cũng chia sẻ rủi ro đường mạng. Ghi rõ sự phụ thuộc thay vì chỉ đếm số công cụ theo dõi.

ICMP/SSH/cloud state cũng có giới hạn: host reachable không chứng minh request nghiệp vụ thành công; cloud state running không chứng minh Agent đang gửi dữ liệu. Dùng từng tín hiệu để thu hẹp giả thuyết, không dùng nó thay mọi lớp sức khỏe.

## 16. Bảo trì, autoscaling và decommission

Các host ngắn hạn cần chính sách lifecycle rõ. Không nên page mãi cho từng hostname đã được autoscaler thay thế đúng thiết kế; cũng không nên exclude cả nhóm động khiến hệ thống thiếu capacity mà không ai biết.

Phân biệt:

| Tình huống | Thiết kế cần xem |
| --- | --- |
| Nâng Agent có gián đoạn ngắn | Ngưỡng và rollout window phù hợp |
| Bảo trì có lịch | Downtime đúng monitor/group và có thời điểm kết thúc |
| Autoscaling bình thường | Theo dõi desired/available capacity cùng sức khỏe workload |
| Host bị xóa ngoài ý định | Đối chiếu inventory/lifecycle và capacity mong muốn |
| Decommission được phê duyệt | Cập nhật tập kỳ vọng, giữ dấu vết thay đổi |

Downtime của Datadog làm im alerts/notifications trong scope; monitor vẫn có thể chuyển trạng thái. Chọn đúng monitor targets và group scope, preview tác động, giới hạn thời gian. [Tài liệu Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Monitor tags để chọn monitor và host/group tags để giới hạn đối tượng là hai phạm vi khác nhau. Đừng gắn một tag lên host rồi mặc định nó sẽ chọn đúng mọi monitor trong lịch mute.

Sau maintenance, xác minh reporting mới và downtime đã kết thúc. “Không có tin nhắn trong cửa sổ bảo trì” là hành vi mong đợi của notification, không phải bằng chứng monitoring đã khỏe.

## 17. Tiêu chí đánh giá cảnh báo có ích

Một monitor mất Agent reporting có ích khi trả lời được:

```text
Đối tượng nào phải tiếp tục gửi dữ liệu?
Đối tượng đã từng có dữ liệu hợp lệ chưa?
Tín hiệu nào chứng minh reporting?
Khoảng vắng mặt nào được chấp nhận?
Có thể mất nhóm nào mà query vẫn trông bình thường?
Thông báo tới ai và người đó làm gì đầu tiên?
Recovery được chứng minh bằng dữ liệu mới hay chỉ bằng cấu hình?
Host mới/chưa onboard và host đã decommission được xử lý ở đâu?
```

Bộ ca thử nên bao gồm:

| Ca | Kết quả mong muốn về ý nghĩa |
| --- | --- |
| Agent hoạt động bình thường | Dữ liệu mới, monitor đánh giá đúng scope |
| Dừng riêng Agent lab | Phát hiện mất reporting theo policy |
| Khởi động lại Agent | Dữ liệu mới đúng identity và recovery được xác nhận |
| Scope sai hoặc thiếu tag | Nhìn ra lỗ hổng coverage trước khi rollout |
| Host chưa từng báo dữ liệu | Quy trình onboarding phát hiện thiếu, không trông chờ group chưa tồn tại |
| Bảo trì có downtime | State vẫn quan sát được, thông báo được mute đúng phạm vi |
| Nhiều host mất cùng lúc | Có cách điều tra nguyên nhân chung và điều phối thông báo |

Không cần thử chặn egress bằng firewall để hoàn thành bài đầu tiên. Dừng Agent trong lab đã đủ kiểm tra một đường mất heartbeat; các failure mode mạng có thể được thử riêng trong môi trường có khả năng khôi phục rõ.

Ghi kết quả thực tế thay vì chỉ đánh dấu “test passed”: timestamp cuối, transition, notification, dữ liệu hồi phục và phần chưa thử. Điều này cho phép người khác đánh giá đúng phạm vi chứng minh.

## 18. Những sai lầm cần tránh

| Sai lầm | Cách hiểu đúng |
| --- | --- |
| Agent mất heartbeat nghĩa server chắc chắn tắt | Chỉ khẳng định mất reporting, rồi kiểm tra nguồn độc lập |
| Agent reporting nghĩa mọi service khỏe | Kiểm tra từng lớp ứng dụng và integration |
| Chờ `datadog.agent.running` tự về 0 | Phân biệt mất điểm với giá trị được đo |
| CPU monitor tự cảnh báo khi Agent chết | Cấu hình missing-data/heartbeat riêng phù hợp |
| Lấy average toàn fleet để tìm một host mất | Giữ group/identity và hiểu aggregation |
| Có monitor là bao phủ host chưa từng gửi | Kiểm tra onboarding và inventory kỳ vọng |
| Dùng ngưỡng cloud delay cho mọi heartbeat | Chọn thời gian theo nguồn dữ liệu và yêu cầu phát hiện |
| Recovery nghĩa nguyên nhân đã hết | Xác nhận dữ liệu mới và điều tra nguyên nhân khi cần |
| Group rời trang status nghĩa host phục hồi | Xem retention và timeline |
| Test notification thay được test missing data | Kiểm tra cả evaluation lẫn đường notification |
| Mute toàn fleet cho một máy bảo trì | Giới hạn monitor/group và thời gian |
| Restart hàng loạt khi nhiều Agent mất | Điều tra nguyên nhân chung trước |

Bài thực hành cuối: tạo một Host monitor cho một host lab đã reporting, ghi scope và ngưỡng, dừng riêng Agent rồi ghi timeline cảnh báo. Khởi động lại, chứng minh heartbeat cùng metric mới đã về đúng host và xác minh recovery. Sau đó giải thích một tình huống mà cảnh báo này không đủ để kết luận downtime và một cách bạn sẽ đối chiếu bằng dữ liệu độc lập.