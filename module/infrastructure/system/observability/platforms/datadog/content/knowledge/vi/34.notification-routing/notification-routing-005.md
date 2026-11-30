# Renotify, escalation và giới hạn thông báo lặp

Một cảnh báo có thể tiếp tục ở Alert nhiều giờ sau lần thông báo đầu. Không nhắc lại có thể làm một việc quan trọng bị quên; nhắc quá thường xuyên có thể khiến người trực bỏ qua cả những thông tin cần thiết. Chính sách tốt cần trả lời rõ: trạng thái nào cần được nhắc, sau bao lâu, nhắc bao nhiêu lần và người nhận phải làm gì tiếp theo.

Trong Datadog, renotify là cơ chế nhắc lại của monitor. Escalation message có thể bổ sung nội dung hoặc tuyến nhận ở lần nhắc. Nếu cần chuyển việc theo lịch trực và thời hạn acknowledge, cần phân biệt nó với escalation policy của hệ thống On-Call.

Bài dùng các ví dụ giả định trong môi trường học. Những mốc thời gian và giá trị cấu hình không phải khuyến nghị chung cho mọi dịch vụ. Bài không tạo lịch trực, đổi monitor hay gửi thông báo thật.

## 1. Phân biệt bốn loại thông báo

| Loại | Điều gì tạo ra nó? | Câu hỏi vận hành |
|---|---|---|
| Thông báo ban đầu | Monitor chuyển vào một trạng thái cần thông báo | Ai cần bắt đầu xử lý? |
| Renotify | Monitor còn trong trạng thái được chọn và đến điều kiện nhắc | Việc này còn cần được chú ý hoặc cập nhật không? |
| Recovery hoặc đổi mức | Trạng thái thay đổi theo điều kiện monitor | Điều gì đã phục hồi hoặc giảm mức? |
| Escalation theo quy trình trực | Quy tắc nhận việc, acknowledge và các bước đã thiết lập | Nếu chưa có người tiếp nhận, chuyển cho ai tiếp theo? |

Nhiều tin liên tiếp không tự chứng minh monitor bị flapping. Nếu nhóm giữ Alert và mỗi 30 phút nhận một tin, đó có thể là renotify theo thiết kế. Ngược lại, một nhóm đổi OK/Alert liên tục có thể phát sinh nhiều thông báo ban đầu mới ngay cả khi không bật renotify.

Vì vậy, trước khi giảm tiếng ồn, kiểm tra lịch sử trạng thái của đúng nhóm. Không chỉ đếm số tin trên một kênh rồi kết luận cần tăng khoảng nhắc.

## 2. Mô hình renotify trong Datadog

Datadog cho phép chọn khoảng nhắc, các trạng thái được nhắc trong Alert/No Data/Warn và giới hạn số lần nhắc. Ví dụ tài liệu nêu giới hạn một occurrence tạo một escalation message sau thông báo chính. [Renotify của monitor](https://docs.datadoghq.com/monitors/notify/#renotify)

Ba quyết định độc lập:

```text
Khoảng nhắc:        Bao lâu sau thông báo trước thì xét nhắc lại?
Trạng thái áp dụng: Alert, No Data, Warn nào được chọn?
Giới hạn nhắc:      Cho phép bao nhiêu renotification?
```

Renotify không đổi điều kiện metric, ngưỡng phục hồi hoặc cửa sổ đánh giá. Nếu dữ liệu thật sự không còn vi phạm mà monitor chưa phục hồi, cần xem logic đánh giá và recovery; không dùng giới hạn nhắc để làm trạng thái trông như đã được giải quyết.

### 2.1. Một dòng thời gian đơn giản

Giả sử cùng một phạm vi cảnh báo:

```text
Thông báo ban đầu: 14:00.
Renotify interval: 30 phút.
Renotify statuses: chỉ Alert.
Renotify occurrences: 2.
```

Trong mô hình minh họa, trạng thái liên tục Alert, không có thông báo chuyển trạng thái xen giữa, downtime hoặc vấn đề gửi:

| Mốc dự kiến | Loại thông báo | Diễn giải |
|---|---|---|
| 14:00 | Ban đầu | Nhóm bắt đầu vào trạng thái cần xử lý |
| Khoảng 14:30 | Nhắc 1 | Vẫn Alert và đạt khoảng nhắc |
| Khoảng 15:00 | Nhắc 2 | Vẫn Alert, đây là lần nhắc thứ hai |
| Khoảng 15:30 | Không có nhắc thứ ba theo giới hạn này | Chạm giới hạn nhắc, chưa chứng minh sự cố đã hết |

Bảng minh họa lịch logic, không cam kết timestamp giao nhận chính xác tới từng giây. Lần đánh giá, chuyển trạng thái, cấu hình gửi và hệ thống nhận có thể ảnh hưởng thời gian quan sát được.

Nếu monitor phục hồi sau nhắc 1 và trước mốc nhắc 2, không nên kỳ vọng một renotify Alert tiếp theo chỉ vì đã đặt hai lần. Giới hạn là số lần được phép nhắc, không phải nghĩa vụ gửi đủ N tin bất kể trạng thái.

### 2.2. Occurrences không bao gồm thông báo đầu

Với cùng một diễn tiến liên tục như ví dụ, hai renotification là **hai lần bổ sung** sau thông báo chính. Không đọc giá trị 2 thành “tổng cộng chỉ được hai thông báo trong mọi trường hợp”.

Nếu có thêm recovery, đó là một sự kiện thông báo khác. Nếu một nhóm khác bắt đầu Alert hoặc monitor phục hồi rồi gặp vi phạm mới, đó cũng không được gộp đơn giản vào phép đếm của dòng thời gian một trạng thái ở trên.

Điều này quan trọng khi đặt mục tiêu tải thông báo. Một giới hạn renotify không phải ngân sách trần cho mọi sự kiện, mọi nhóm và mọi người nhận của một monitor trong suốt vòng đời.

## 3. Các trường cấu hình qua API

Các trường thường dùng:

| Trường | Ý nghĩa |
|---|---|
| `renotify_interval` | Số phút sau thông báo trước để nhắc lại nếu chưa được giải quyết |
| `renotify_statuses` | Những trạng thái cho phép nhắc lại |
| `renotify_occurrences` | Số lần renotification theo khoảng đã chọn |
| `escalation_message` | Nội dung đi kèm lần nhắc theo cách cấu hình API |

Tài liệu API nêu khi có interval mà không chọn statuses riêng, mặc định liên quan tới Alert và No Data. Vì vậy, đọc lại danh sách đã lưu; không mặc định bật renotify chỉ áp dụng cho critical. [Renotify options trong Monitors API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Một phần options minh họa:

```json
{
  "options": {
    "renotify_interval": 30,
    "renotify_statuses": ["alert"],
    "renotify_occurrences": 2
  }
}
```

Đây chưa phải payload tạo monitor đầy đủ. Query, threshold, scope, message và người nhận cần được xác định riêng; không có thao tác API nào được thực hiện bởi đoạn JSON trong bài.

Nếu muốn không nhắc lại, dùng lựa chọn tương ứng trong cấu hình thực tế và đọc lại giá trị đã lưu. Đừng chỉ xóa đoạn `is_renotify` trong message rồi cho rằng lịch nhắc đã tắt.

### 3.1. Chọn trạng thái có ý nghĩa hành động

Có thể cân nhắc:

- Alert: cần nhắc khi một ảnh hưởng quan trọng vẫn chưa đạt điều kiện phục hồi.
- No Data: cần nhắc nếu mất telemetry kéo dài là một việc cần xử lý riêng.
- Warn: chỉ nhắc nếu mức này có người phụ trách và hành động rõ ràng.

Chọn Warn để nhắc thường xuyên nhưng không có ai làm gì tiếp theo dễ tạo thêm tải mà không cải thiện phản ứng. Ngược lại, bỏ mọi nhắc No Data có thể làm một đường thu thập quan trọng im lặng lâu mà không ai theo dõi. Quyết định phải dựa trên mục tiêu của monitor.

Nếu trạng thái đổi từ Alert sang Warn và Warn không nằm trong danh sách nhắc, không dùng kỳ vọng của lịch Alert để suy ra các tin tiếp theo. Kiểm tra sự kiện chuyển mức, chính sách người nhận và cấu hình renotify hiện tại.

### 3.2. Đọc cấu hình đã lưu thay vì dựa vào tên monitor

Một monitor có tên “Nhắc mỗi 30 phút” có thể đã đổi interval từ trước. Một message ghi “chỉ nhắc hai lần” cũng không thiết lập `renotify_occurrences`.

Khi kiểm tra, ghi cả ba trường và thời điểm cấu hình. Nếu dùng một công cụ quản lý cấu hình, xác minh kết quả trong monitor thật sau thay đổi; đừng chỉ nhìn một đoạn JSON chưa được áp dụng.

## 4. Renotify khác escalation theo acknowledge

Renotify của monitor dựa vào trạng thái và chính sách nhắc của monitor. Một câu viết trong message như “đã có người xử lý” không tự thay đổi metric hoặc làm monitor đạt recovery. Việc một hệ thống nhận ghi nhận acknowledge cũng cần được hiểu theo tích hợp thực tế.

Datadog On-Call escalation policy có các bước người nhận và thời gian để acknowledge Page trước khi chuyển bước. Nó có thể chọn người hoặc lịch trực tại mỗi bước. Đây là một cơ chế quy trình khác với việc chỉ viết thêm escalation message trong monitor. [On-Call Escalation Policies](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

| Nhu cầu | Cơ chế cần thiết kế |
|---|---|
| Nhắc rằng một nhóm vẫn đang Alert | Monitor renotify |
| Thêm hướng dẫn khi cảnh báo kéo dài | Renotification/escalation message |
| Chọn người đang trực theo thời điểm | Cấu hình On-Call hoặc dịch vụ trực được tích hợp |
| Chuyển cho cấp tiếp theo nếu chưa acknowledge | Escalation policy có quy tắc nhận việc |
| Ngừng thông báo trong bảo trì đã lên kế hoạch | Downtime/mute theo phạm vi phù hợp |
| Làm monitor hết vi phạm | Điều kiện đánh giá và recovery, dựa trên dữ liệu |

Nếu cả monitor và hệ thống On-Call cùng lặp thông báo, người trực có thể nhận hai lớp nhắc. Cần phân công rõ lớp nào chịu trách nhiệm nhắc theo trạng thái và lớp nào chịu trách nhiệm tìm người tiếp nhận.
## 5. Viết escalation message để thêm một việc có ích

Một lần nhắc tốt không chỉ sao chép câu “vẫn đang lỗi”. Nó cần giúp người nhận quyết định bước tiếp theo:

- Xác nhận ai đang phụ trách phạm vi ảnh hưởng.
- Kiểm tra dữ liệu mới và xu hướng thay đổi.
- Ghi lại biện pháp đã thử cùng kết quả.
- Chuyển sang bước khác trong runbook nếu điều kiện được thỏa.
- Liên hệ tuyến tiếp theo khi quy trình đã quy định như vậy.

Không viết một chỉ thị khắc phục tự động như “restart mọi instance” chỉ vì đây là lần nhắc. Tình trạng kéo dài không tự chứng minh một hành động kỹ thuật cụ thể là phù hợp. Hướng dẫn cần dựa vào bằng chứng và quy trình của dịch vụ.

Datadog khuyến nghị dùng block `{{#is_renotify}}` trong message gốc để thêm nội dung nhắc. Khi dùng cách này, message gốc cũng được đưa vào renotification, nên chỉ thêm phần thông tin bổ sung để tránh lặp cả nội dung dài. [Cách cấu hình escalation message](https://docs.datadoghq.com/monitors/notify/#renotify)

### 5.1. Mẫu thêm nội dung nhắc vào ngữ cảnh chung

Giả sử multi alert được cấu hình theo `region,queue` và các biến này có trong ngữ cảnh:

```text
Phạm vi: queue {{queue.name}} tại {{region.name}}.

{{#is_alert}}
ALERT: Backlog đang vi phạm điều kiện của monitor.
Kiểm tra tốc độ consumer, lượng công việc mới và lỗi phụ thuộc.
{{/is_alert}}

{{#is_no_data}}
NO DATA: Kiểm tra nguồn metric, scope và tag của nhóm.
Không coi thiếu dữ liệu là bằng chứng queue đã hết công việc.
{{/is_no_data}}

{{#is_recovery}}
RECOVERY: Phạm vi này đã đạt điều kiện phục hồi của monitor.
Đối chiếu ảnh hưởng dịch vụ và công việc còn tồn đọng.
{{/is_recovery}}

{{#is_renotify}}
NHẮC LẠI:
- Xác nhận người đang phụ trách.
- Cập nhật dữ liệu mới và biện pháp đã thực hiện.
- Dùng bước tiếp theo trong runbook nếu điều kiện phù hợp.
{{/is_renotify}}
```

Mẫu tập trung vào nội dung, chưa có người nhận thật. Trong một renotification Alert, đoạn Alert và đoạn nhắc có thể cùng xuất hiện theo thiết kế; phần nhắc không cần chép lại tên nhóm và toàn bộ bước kiểm tra ban đầu.

### 5.2. Tách nội dung thường và nội dung nhắc

Nếu muốn hai phần khác nhau, dùng cặp điều kiện tương ứng:

```text
Phạm vi: queue {{queue.name}} tại {{region.name}}.

{{^is_renotify}}
Thông báo theo chuyển trạng thái monitor; xem trạng thái và dữ liệu liên quan.
{{/is_renotify}}

{{#is_renotify}}
Nhắc lại theo chính sách của monitor.
Xác minh tiến độ xử lý và điều kiện cần chuyển tuyến.
{{/is_renotify}}
```

Phủ định `is_renotify` không đồng nghĩa “Alert đầu tiên”. Nó có thể bao gồm Recovery hoặc những ngữ cảnh khác không phải nhắc lại. Vì vậy, không dùng đoạn thường để khẳng định chắc chắn một sự cố mới đang bắt đầu.

Nếu cần nội dung riêng theo trạng thái, dùng các block trạng thái rõ ràng ở các phần phù hợp và kiểm thử tổ hợp render. Không lồng Alert và Warning như thể monitor ở cả hai trạng thái cùng lúc. [Conditional variables và is_renotify](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 5.3. Không coi dữ liệu nhắc là bản chụp cố định của lần đầu

Thuộc tính và tag trong lần nhắc được điền theo dữ liệu đang khả dụng cho monitor lúc nhắc. Đừng mặc định một log message hoặc dữ liệu đại diện luôn giống lần Alert đầu. [Dữ liệu của renotification](https://docs.datadoghq.com/monitors/notify/#renotify)

Giữ những thông tin nhận diện cần thiết như monitor, nhóm, đơn vị và lối vào điều tra. Nếu trích dữ liệu sự kiện, mô tả đúng vai trò của nó: ví dụ hỗ trợ điều tra, không phải toàn bộ danh sách request hoặc đối tượng ảnh hưởng.

Các biến thời điểm kích hoạt như `last_triggered_at` phản ánh chuyển trạng thái, không phải thời gian của mọi lần nhắc. Giá trị giống nhau qua nhiều renotification không tự chứng minh hệ thống đã gửi lại nhầm cùng một event. [Triggered variables](https://docs.datadoghq.com/monitors/notify/variables/#triggered-variables)

## 6. Chọn tuyến nhắc và tuyến phục hồi nhất quán

Có ba chính sách thường gặp:

| Chính sách | Khi phù hợp | Điểm phải kiểm tra |
|---|---|---|
| Nhắc lại cùng đội | Cần giữ việc chưa xong trong sự chú ý của đội | Khoảng nhắc có đủ để thực hiện và đánh giá một bước xử lý? |
| Nhắc tới tuyến bổ sung | Quy trình đã nêu khi nào cần thêm người hỗ trợ | Người bổ sung có quyền, dữ liệu và hành động rõ không? |
| Giao cho hệ thống On-Call quản lý các cấp | Cần lịch trực và acknowledge theo bước | Có bị lặp chồng với renotify của monitor không? |

Nếu người nhận đặt ngoài các block điều kiện, họ có thể nhận cả những lần gửi khác với nhánh bạn đang tập trung. Nếu đặt trong `is_renotify`, họ chỉ được đưa vào theo điều kiện đó, không tự trở thành người nhận recovery.

Có thể mô tả vị trí theo marker trong mẫu học tập:

```text
{{^is_renotify}}
Nội dung thông báo thường phù hợp với trạng thái.
[HANDLE_THONG_BAO_THUONG_DA_THONG_NHAT]
{{/is_renotify}}

{{#is_renotify}}
Nội dung nhắc và bước cần thực hiện tiếp theo.
[HANDLE_TUYEN_NHAC_DA_THONG_NHAT]
{{/is_renotify}}
```

Các marker trong ngoặc vuông là chỗ điền người nhận đã xác nhận, không phải cú pháp Datadog hoặc một đích gửi thật. Trong triển khai thật, thay bằng handle từ recipient/integration phù hợp và kiểm tra đường gửi.

### 6.1. Ai cần biết rằng monitor đã phục hồi?

Đội đã nhận cảnh báo cần một cách khép vòng thông tin. Tuy nhiên, không giả định block `is_recovery` tự nhớ chính xác đội nào đã nhận một lần escalation trước đó.

Nếu thêm một đội vào mọi recovery, họ có thể nhận recovery dù trước đó sự cố đã hết trước khi tới mốc nhắc và họ chưa nhận escalation. Nếu yêu cầu là chỉ báo cho người từng nhận việc trong một Page cụ thể, cần dùng cơ chế quản lý vòng đời và người nhận của hệ thống phù hợp.

Viết rõ chính sách:

```text
Đội nhận ban đầu:
Đội nhận các lần nhắc:
Đội nhận Recovery:
Đội nhận Alert xuống Warning hoặc No Data:
Cách theo dõi người đã tiếp nhận:
```

Không coi việc thiếu recovery là giải pháp giảm số tin. Nó có thể làm người xử lý không biết monitor đã đổi trạng thái hoặc tiếp tục điều tra một điều kiện không còn đúng.

### 6.2. Đối chiếu rule tập trung và integration

Notification Rules của tổ chức có thể bổ sung người nhận khi tagset và điều kiện phù hợp; nhiều rule có thể cùng khớp. Cần đọc đường routing thực tế, không chỉ tìm handle trong phần message. [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

Nếu một sự kiện đi tới nhiều kênh, kiểm tra kênh nào dùng để thông tin, kênh nào dùng để nhận trách nhiệm. Tùy integration và cấu hình, sự kiện nhắc có thể được xử lý trong cùng một vòng đời công việc hoặc theo cách khác; đừng đếm số notification rồi mặc định đó là số sự cố mới.

## 7. Giới hạn occurrences không phải giới hạn tổng tải thông báo

Xét mô hình tính tải đơn giản: có G luồng cảnh báo độc lập thực sự gửi thông báo; mỗi luồng có một tin ban đầu và tối đa N lần nhắc trong diễn tiến đang xét.

```text
Số sự kiện ban đầu + nhắc tối đa trong mô hình = G × (1 + N).
```

Nếu 10 luồng cùng kéo dài và mỗi luồng có hai nhắc, đã có 30 sự kiện theo mô hình đó. Nếu mỗi sự kiện được chuyển tới hai đích, có thể có 60 lượt giao tới đích trước khi tính recovery hoặc nhắc từ hệ thống nhận.

Đây là phép ước lượng với giả định đã nêu, không phải một cam kết mọi nhóm Datadog đều tạo đúng số tin đó. Thực tế còn phụ thuộc grouping, chuyển trạng thái, rule, downtime và khả năng gộp ở kênh nhận.

Những thứ giới hạn renotify không tự chặn:

- Những nhóm mới vào Alert.
- Những lần phục hồi rồi vi phạm mới.
- Thông báo Warning, No Data hoặc recovery theo cấu hình.
- Nhiều monitor cùng phản ánh một sự cố dùng chung.
- Nhiều người nhận hoặc nhiều rule cùng phù hợp.
- Lặp thông báo bên trong hệ thống On-Call hay một integration khác.

Vì vậy, đánh giá tải theo nhóm và đường nhận. Một monitor có hàng trăm nhóm không có cùng đặc điểm vận hành với một simple alert, dù cùng `renotify_occurrences=2`.

## 8. Chọn interval và số lần nhắc theo khả năng hành động

Một interval hợp lý cần xét:

1. Mức ảnh hưởng và thời gian cần phản ứng.
2. Thời gian người trực cần để thực hiện bước đầu.
3. Tần suất dữ liệu và độ trễ phát hiện/phục hồi của monitor.
4. Khả năng đã có quy trình acknowledge hoặc escalation khác.
5. Số nhóm có thể cùng Alert khi một phụ thuộc chung hỏng.

Nếu một bước điều tra thường cần 15 phút mới có kết quả, nhắc mỗi phút có thể không đem thêm thông tin. Nếu một luồng rất quan trọng phải được tiếp nhận nhanh, chỉ nhắc sau nhiều giờ cũng có thể không phù hợp. Cần ghi lý do thay vì chọn giá trị do thói quen.

Một bản chính sách minh họa:

```text
Phạm vi: một monitor học tập cho backlog payment.
Nhắc khi: Alert.
Khoảng thử nghiệm: 30 phút.
Số lần thử nghiệm: 2.
Người nhận: tuyến đã thống nhất cho môi trường học.
Khi hết số lần nhắc: việc vẫn có owner và được theo dõi trên hồ sơ xử lý.
Phục hồi: thông báo theo logic recovery đã kiểm tra.
```

Các con số không phải tiêu chuẩn vận hành. Quan trọng là xác định ai tiếp tục giữ trách nhiệm khi hết số lần nhắc. Dừng renotify không tự đóng việc, không sửa dữ liệu và không biến trạng thái Alert thành OK.

Nếu không có người nào có thể làm thêm sau một lần nhắc, xem lại nội dung và quy trình nhận việc. Tăng số lần lặp vô hạn không thay thế được một hành động tiếp theo rõ ràng.
## 9. Giảm tiếng ồn đúng lớp thay vì chỉ tăng interval

Chọn công cụ theo nguyên nhân:

| Nguồn gây nhiều tin | Hướng cần xem |
|---|---|
| Giữ Alert liên tục nhưng nhắc quá dày | Interval, occurrences, nội dung và người nhận renotify |
| Liên tục OK/Alert quanh một ranh giới | Ngưỡng recovery, cửa sổ và chất lượng tín hiệu |
| Nhiều nhóm cùng bị ảnh hưởng | Nhóm thông báo và phạm vi xử lý |
| Nhiều monitor trùng mục tiêu | Vai trò từng monitor và điều kiện kết hợp |
| Nhiều lớp trực cùng lặp | Phân công monitor renotify với On-Call escalation |
| Thiếu dữ liệu gây cảnh báo dài | Nguồn thu thập và chính sách No Data |
| Bảo trì có kế hoạch | Downtime theo phạm vi và thời hạn phù hợp |

Tắt renotify có thể giảm tin nhưng không sửa flapping. Tăng ngưỡng để monitor không Alert có thể làm mất khả năng phát hiện. Gộp mọi nhóm chỉ để ít tin hơn có thể làm mất đơn vị xử lý cần thiết.

Nếu dùng downtime, phân biệt việc mute thông báo với việc dữ liệu đạt recovery hoặc một Page đã được acknowledge. Không giả định một hành động mute đã tự hoàn tất các bước xử lý trong những hệ thống khác.

Với monitor ít báo đúng hoặc luôn giữ Alert, cần điều tra lại ý nghĩa điều kiện, nguồn dữ liệu và khả năng hành động. Công cụ Monitor Quality có thể hỗ trợ tìm các cấu hình tạo nhiều cảnh báo hoặc mắc kẹt ở Alert, nhưng lựa chọn chính sách nhắc vẫn cần hiểu hệ thống. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

## 10. Kiểm thử nội dung và kiểm thử lịch nhắc là hai việc

Một test message có thể xác nhận một phần render và đường gửi. Nó chưa chứng minh rằng monitor thực sự nhắc sau interval, dừng đúng occurrences hoặc ngừng nhắc khi phục hồi.

### 10.1. Kiểm tra cấu hình và message trước

Ghi một bản cấu hình dễ đối chiếu:

```text
Monitor và môi trường:
Nhóm hoặc mức gộp thông báo:
Interval đã lưu:
Statuses đã lưu:
Occurrences đã lưu:
Cách thêm escalation message:
Người nhận thường:
Người nhận nhắc:
Người nhận Recovery:
Rule tập trung hoặc On-Call có liên quan:
```

Nếu có `escalation_message` riêng và block `is_renotify`, xác minh nội dung được dùng trong cấu hình thực tế. Không duy trì hai thông điệp mâu thuẫn rồi dựa vào một bản ghi nhớ cũ để giải thích kết quả.

Đọc phần nội dung chung, từng block trạng thái và block nhắc. Một handle ngoài block có thể được dùng ở nhiều lần gửi; một marker mẫu chưa thay bằng handle thật không phải người nhận hợp lệ.

### 10.2. Test Notifications có thể gửi thật

Datadog có `Test Notifications` để chọn ngữ cảnh được hỗ trợ và gửi thử tới người, dịch vụ trong monitor. `Run Test` là bước gửi, không chỉ xem trước. [Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

Bài học này không thực hiện gửi. Khi thực hành, dùng môi trường và đích nhận đã được thống nhất. Kiểm tra nhóm thật sự được render, tiêu đề, message và người nhận bổ sung từ rule.

Không giả định giao diện test có thể mô phỏng mọi chuỗi thời gian. Nếu một ngữ cảnh nhắc hoặc chuyển trạng thái không được test trực tiếp trong giao diện, ghi giới hạn và kiểm tra bằng một diễn tiến monitor học tập có kiểm soát.

### 10.3. Theo dõi một diễn tiến thực trong môi trường học

Để kiểm chứng interval và giới hạn, cần có một monitor học tập thực sự ở trạng thái phù hợp trong khoảng đủ dài. Chỉ chọn interval mà sản phẩm hỗ trợ và có lý do thử nghiệm; ghi lại giá trị đã lưu.

Theo dõi từng thông báo với:

```text
Thời gian nhận và múi giờ:
Monitor/nhóm:
Loại sự kiện: ban đầu, nhắc, đổi mức, Recovery hay test:
Trạng thái hiện tại:
Người nhận:
Rule hoặc integration liên quan:
Dữ liệu và cấu hình tại thời điểm đó:
```

Nếu chỉ dùng mô phỏng trên giấy, ghi đó là dự đoán lịch logic, không ghi thành kết quả đã đo từ Datadog.

### 10.4. Ma trận tối thiểu

Với ví dụ chỉ renotify Alert, interval 30 phút, giới hạn 2:

| Tình huống | Điều cần xác minh |
|---|---|
| Alert kéo dài liên tục | Có các nhắc dự kiến, không thêm nhắc sau giới hạn cho diễn tiến đó |
| Recovery trước lần nhắc đầu | Không gửi tiếp một nhắc Alert chỉ để đủ occurrences |
| Recovery sau nhắc đầu | Phần còn lại của lịch không được hiểu như một lịch gửi độc lập trạng thái |
| Chuyển sang Warn không được chọn nhắc | Phân biệt notification đổi mức với renotify Warn |
| Chuyển sang No Data không được chọn nhắc | Kiểm tra chính sách No Data riêng và danh sách statuses |
| Một nhóm khác bắt đầu Alert | Phân biệt vòng đời nhóm mới với các nhắc của nhóm trước |
| Dừng vì đã hết occurrences nhưng vẫn Alert | Có owner và đường theo dõi việc chưa hoàn tất |
| Có On-Call liên quan | Không nhầm các nhắc/leo thang của Page với timer monitor |

Một diễn tiến mới hoặc một thay đổi trạng thái có thể làm logic lịch khác bảng đơn giản phần 2. Không kéo nguyên các timestamp dự kiến của một trạng thái liên tục sang mọi chuỗi trạng thái phức tạp.

## 11. Điều tra số tin hoặc thời điểm nhắc khác dự kiến

### Bước 1: Phân loại từng sự kiện

Đừng bắt đầu bằng giả định “mọi tin sau tin đầu đều là renotify”. Kiểm tra tiêu đề/ngữ cảnh, trạng thái, nhóm và thời điểm.

Ví dụ, một tin đầu, hai lần nhắc và một Recovery tạo bốn thông báo trong một mô hình đơn giản. Điều đó không mâu thuẫn với occurrences bằng 2, vì Recovery không phải lần nhắc thứ ba.

Tương tự, hai nhóm khác nhau có thể có hai thông báo ban đầu. Nếu chỉ nhìn nội dung gần giống mà bỏ tên nhóm, rất dễ kết luận hệ thống gửi trùng.

### Bước 2: Kiểm tra ba trường renotify đã lưu

Xác minh interval, statuses và occurrences, cùng thời điểm sửa cấu hình. Đặc biệt kiểm tra No Data nếu trước đó chỉ dự kiến Alert; tài liệu API nêu default có thể bao gồm No Data khi interval được đặt mà statuses không được chọn riêng. [Các trường renotify](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Nếu không có interval phù hợp, thêm một block message không làm nhắc tự xuất hiện. Nếu interval vẫn bật, xóa block nhắc không tự tắt renotify.

### Bước 3: Đối chiếu lịch sử trạng thái và nhóm

Xem cùng một phạm vi: nhóm có phục hồi rồi vi phạm lại không, có chuyển mức hay thiếu dữ liệu không, có đổi group by không? Cửa sổ và ngưỡng recovery có thể làm trạng thái giữ lâu hơn bạn nhìn từ điểm dữ liệu mới nhất.

Nếu monitor đáng lẽ đã phục hồi mà vẫn Alert, kiểm tra dữ liệu đánh giá và điều kiện recovery trước. Vấn đề đó khác với việc renotify gửi sai lịch.

### Bước 4: Kiểm tra các nơi bổ sung hoặc lặp thông báo

Đối chiếu handle trong message, Notification Rules, kênh phụ và quy trình On-Call. Một notification có thể được chuyển tới nhiều nơi; một hệ thống nhận cũng có thể có chính sách nhắc riêng.

Nếu thông báo ở hai kênh có cùng ngữ cảnh, xác định đó là định tuyến có chủ đích hay hai cấu hình cùng mục tiêu. Đừng xóa người nhận hoặc tăng interval hàng loạt khi chưa biết nguồn phát sinh.

### Bước 5: Kiểm tra khả năng gửi và khoảng mute

Nếu thời điểm nhận khác dự kiến, kiểm tra downtime, điều kiện người nhận và lỗi integration. Không coi việc không nhận tin là bằng chứng rằng monitor đã đạt recovery.

Datadog có hướng dẫn kiểm tra missing notifications và các sự kiện lỗi gửi integration trong Events Explorer. Những lỗi này nằm ở đường giao nhận, không nhất thiết ở timer renotify. [Troubleshooting notification issues](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#notification-issues)

## 12. Bài thực hành: thiết kế một chính sách nhắc có giới hạn

Dùng monitor học tập hoặc một mô phỏng. Không cần gây lỗi production, sửa tuyến trực thật hoặc gửi thử tới những người chưa được thống nhất.

### 12.1. Viết mục tiêu hành động

Chọn một tình huống, chẳng hạn backlog của một queue còn cao. Viết rõ:

```text
Ai cần biết lần đầu?
Sau bao lâu cần một thông tin nhắc có ích?
Điều gì người nhận phải làm khác hoặc cập nhật khi được nhắc?
Khi nào cần chuyển tuyến thay vì tiếp tục lặp cùng một tin?
Ai giữ trách nhiệm khi hết giới hạn nhắc?
```

Nếu chưa trả lời được hành động của lần nhắc, cải thiện mục tiêu và nội dung trước khi chọn số phút.

### 12.2. Chọn cấu hình minh họa

Chọn interval, statuses và occurrences, rồi giải thích vì sao. Có thể dùng bộ giá trị 30 phút/chỉ Alert/2 lần để làm bài toán thời gian, nhưng không coi đó là tiêu chuẩn cho hệ thống thật.

Lập một timeline cho trạng thái liên tục. Sau đó đổi tình huống thành phục hồi trước lần nhắc thứ hai và chỉ ra những sự kiện nào còn hợp lệ.

### 12.3. Viết một message có thêm nội dung nhắc

Giữ phần chung ngắn và đặt hành động bổ sung trong `is_renotify`. Tránh chép hai lần cùng toàn bộ runbook.

Nếu dùng biến nhóm, điền kết quả dự kiến cho ít nhất hai nhóm. Nếu dùng biến sự kiện, kiểm tra một lần nhắc không còn cùng dữ liệu đại diện như tin đầu. Có fallback rõ cho ngữ cảnh không đủ để chọn tuyến chuyên biệt.

### 12.4. Lập bảng người nhận và quy trình trực

Ghi người nhận cho thông báo thường, nhắc, No Data và Recovery. Nếu có On-Call, phân biệt timer monitor với thời hạn acknowledge của Page.

Đánh dấu rõ một phần mới chỉ là ý định, chưa được cấu hình hoặc kiểm thử. Một câu “chuyển cho đội trực” trong message không tạo một schedule hoặc escalation policy thật.

### 12.5. Ước lượng tải thông báo

Chọn số luồng/nhóm có thể đồng thời bị ảnh hưởng. Ước lượng thông báo ban đầu, nhắc và số đích, rồi bổ sung những sự kiện ngoài renotify như Recovery hoặc vi phạm mới.

Giải thích điều gì xảy ra nếu một phụ thuộc chung làm số nhóm Alert tăng gấp mười. Xem liệu nhóm thông báo và tuyến nhận có còn phù hợp, thay vì chỉ giữ cùng số lần nhắc cho mọi quy mô.

### 12.6. Ghi kết quả và giới hạn kiểm thử

```text
Mục tiêu của renotify:
Scope và nhóm thông báo:
Interval/statuses/occurrences đã chọn:
Lý do chọn:
Nội dung escalation và người nhận:
Chính sách Recovery:
Quan hệ với On-Call hoặc integration khác:
Timeline dự kiến:
Kết quả render/gửi/thời gian thực, nếu đã kiểm thử:
Kế hoạch giữ trách nhiệm khi hết số lần nhắc:
Tình huống chưa kiểm chứng:
```

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Occurrences bằng 2 là mọi thông báo tối đa hai tin | Nó giới hạn số lần nhắc trong ngữ cảnh áp dụng, không bao gồm mọi loại sự kiện |
| Có is_renotify thì tự có lịch nhắc | Timer và statuses cần cấu hình riêng |
| Xóa escalation message là tắt nhắc | Renotify options vẫn cần được kiểm tra |
| Không nhắc nữa nghĩa là đã phục hồi | Có thể chỉ hết giới hạn hoặc không còn ở status được chọn |
| Người nhận viết đang xử lý thì metric sẽ OK | Trách nhiệm xử lý và điều kiện phục hồi là hai phần khác nhau |
| Escalation message là một lịch trực | Nó không tự tạo schedule, người trực hay bước acknowledge |
| Mỗi lần nhắc là một sự cố mới | Cần xem monitor, nhóm và vòng đời tại hệ thống nhận |
| Tăng interval sửa mọi tiếng ồn | Flapping, nhiều nhóm hoặc nhiều monitor cần được xử lý đúng lớp |
| Nhánh không phải renotify luôn là Alert đầu | Nó có thể gồm các ngữ cảnh gửi thông thường khác như Recovery |

Một chính sách nhắc tốt có giới hạn rõ, nội dung tạo thêm hành động và tuyến nhận hiểu được trách nhiệm. Renotify giữ sự chú ý tới trạng thái chưa giải quyết; escalation theo quy trình tìm người tiếp nhận; recovery khép vòng theo điều kiện monitor. Phân biệt ba vai trò này giúp giảm lặp vô ích mà không để công việc quan trọng rơi khỏi sự theo dõi.