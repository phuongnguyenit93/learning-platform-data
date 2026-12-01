# Kiểm thử tác động của thay đổi khóa nhóm trước khi áp dụng

Thay đổi `group_by` trong Alertmanager có thể làm một thông báo đang gọn thành nhiều thông báo riêng, hoặc gộp các sự cố ở nhiều vùng vào cùng một thông báo. Cấu hình chỉ thay đổi vài label nhưng tác động có thể lan tới số lần page, độ trễ gửi, nội dung notification, cách người trực nhận diện phạm vi và khả năng xử lý từng sự cố.

Trong `DEVOPS_ALERTING_STRATEGY`, grouping và deduplication cần giảm nhiễu mà vẫn giữ đủ thông tin để hành động. Vì vậy, trước khi thay đổi khóa nhóm, cần mô phỏng dữ liệu alert đại diện, so sánh cách nhóm cũ và mới, đo số nhóm và notification dự kiến, kiểm tra routing/inhibition/silence, rồi thử trong môi trường staging hoặc canary. Không nên đánh giá thay đổi chỉ bằng việc YAML hợp lệ hay route match đúng.

## 1. Phân biệt alert identity và group key

Hai khái niệm này thường bị nhầm lẫn:

| Khái niệm | Được xác định bởi | Tác dụng | Ví dụ |
| --- | --- | --- | --- |
| Alert identity / fingerprint | Tập labels đầy đủ của một alert | Nhận diện một alert cụ thể qua các lần cập nhật | `CheckoutHighErrorRate` của service checkout ở một region và instance |
| Group key | Các label được chọn trong `group_by`, trong phạm vi route/receiver tương ứng | Quyết định alert nào xuất hiện chung trong một notification group | `alertname`, `service`, `environment`, `region` |
| Notification | Một lần gửi nội dung của group tới receiver | Đưa các alert trong group tới kênh hoặc người nhận | Một message chứa nhiều alert checkout cùng region |

Fingerprint được tạo từ label set của alert. Thay đổi `group_by` không tự thay đổi label set hay fingerprint của từng alert. Thay đổi label của alert, ví dụ thêm `pod` hoặc đổi `severity`, có thể làm fingerprint thay đổi.

Group key là khóa dùng để gom các alert thành notification group. Thay đổi `group_by` có thể chia một group thành nhiều group hoặc gộp nhiều group thành một. Điều này làm thay đổi luồng notification và trạng thái gửi/nhắc lại của group, dù từng alert vẫn giữ nguyên fingerprint. Vì thế, không nên nói rằng đổi `group_by` làm đổi alert identity; cần kiểm thử riêng tác động lên group và notification.

Deduplication cũng có nhiều lớp. Prometheus/Alertmanager nhận diện các alert cùng label set như cùng một alert qua các lần cập nhật; Alertmanager còn quản lý việc gửi notification cho group để tránh gửi lặp không cần thiết. Khi group membership hoặc group key thay đổi, notification có thể được tạo lại theo group mới. Do đó, một thay đổi grouping có thể làm người trực nhận thêm thông báo dù không có alert mới.

## 2. `group_by` quyết định ranh giới của notification

`group_by` chọn các label có giá trị cần giống nhau để các alert được gom chung. Ví dụ:

```yaml
route:
  receiver: platform-default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Với cấu hình này, các alert có cùng `alertname`, `service`, `environment` và `region` có thể nằm trong cùng một group nếu chúng đi qua cùng nhánh route/receiver. Các alert khác region được tách group. Các label không nằm trong `group_by`, chẳng hạn `pod`, `instance` hoặc `version`, không tạo ranh giới group; chúng vẫn có thể khác nhau giữa các alert bên trong cùng notification.

Chọn khóa nhóm là một quyết định về cách con người xử lý sự cố:

- Nếu người trực xử lý cả service như một sự cố chung, group theo `alertname`, `service` và `environment` có thể phù hợp.
- Nếu mỗi region có người trực hoặc biện pháp giảm thiểu riêng, giữ `region` trong khóa nhóm.
- Nếu mỗi cluster có thể gặp lỗi độc lập và cần hành động riêng, cân nhắc thêm `cluster`.
- Nếu thêm `pod` hoặc `instance`, notification có thể bị phân mảnh theo từng replica và làm tăng số lần page.
- Nếu bỏ `alertname`, các loại cảnh báo khác nhau có thể xuất hiện trong cùng group; chỉ nên làm vậy khi receiver và người trực có thể xử lý nội dung hỗn hợp.

Một khóa nhóm tốt không nhất thiết chứa càng nhiều label càng tốt. Nó cần phân biệt đúng các đơn vị sự cố mà người nhận phải xử lý độc lập.

## 3. Ví dụ thay đổi khóa nhóm và tác động merge/split

Giả sử có sáu alert đang firing:

| Alert | Service | Region | Pod | Alert name |
| --- | --- | --- | --- | --- |
| A1 | checkout | ap-southeast-1 | checkout-1 | HighErrorRate |
| A2 | checkout | ap-southeast-1 | checkout-2 | HighErrorRate |
| A3 | checkout | ap-northeast-1 | checkout-3 | HighErrorRate |
| A4 | checkout | ap-northeast-1 | checkout-4 | HighLatency |
| A5 | identity | ap-southeast-1 | identity-1 | HighErrorRate |
| A6 | identity | ap-southeast-1 | identity-2 | HighErrorRate |

Với `group_by: [alertname, service, region]`, các nhóm dự kiến là:

| Group | Các alert | Số alert |
| --- | --- | ---: |
| HighErrorRate / checkout / ap-southeast-1 | A1, A2 | 2 |
| HighErrorRate / checkout / ap-northeast-1 | A3 | 1 |
| HighLatency / checkout / ap-northeast-1 | A4 | 1 |
| HighErrorRate / identity / ap-southeast-1 | A5, A6 | 2 |

Nếu bỏ `region`, A1 và A2 vẫn ở một group, A3 sẽ được gộp với nhóm checkout HighErrorRate ở region còn lại; A4 vẫn tách vì `alertname` khác; A5 và A6 vẫn là group identity. Số group giảm từ bốn xuống ba. Notification ít hơn, nhưng người trực phải phân biệt hai region trong cùng một message và không thể giả định một biện pháp xử lý áp dụng cho cả hai.

Nếu thêm `pod` vào `group_by`, A1 và A2 bị tách thành hai group, A5 và A6 cũng bị tách. Số group tăng từ bốn lên sáu trong ví dụ. Điều này hữu ích nếu mỗi pod cần hành động độc lập, nhưng thường tạo nhiễu khi sự cố service-wide làm nhiều pod đồng thời lỗi.

Trước khi đổi cấu hình, hãy lập bảng merge/split tương tự trên dữ liệu thực tế hoặc tập alert mẫu. Cần kiểm tra cả số lượng group lẫn ý nghĩa vận hành của từng group mới.

## 4. Chọn label theo hành động của người nhận

Một label nên nằm trong `group_by` khi sự khác biệt của nó khiến người trực cần nhận một notification riêng hoặc thực hiện hành động khác. Có thể dùng các câu hỏi sau:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xem xét |
| --- | --- | --- |
| Hai region cần đội trực hoặc quy trình giảm thiểu khác nhau không? | Có | Giữ `region` trong `group_by` |
| Hai service có owner hoặc runbook khác nhau không? | Có | Giữ `service` |
| Hai môi trường có chính sách paging khác nhau không? | Có | Giữ `environment` hoặc bảo đảm route tách chúng trước grouping |
| Mỗi pod cần một người xử lý riêng không? | Thường không | Không thêm `pod` vào group key service-level |
| Hai alert name có cùng ý nghĩa và hành động không? | Không | Giữ `alertname` để tách loại cảnh báo |
| Version khác nhau có làm thay đổi hành động không? | Chỉ khi cần rollback/điều tra theo phiên bản | Cân nhắc annotation hoặc dashboard; thêm vào group key chỉ khi cần tách notification |

Không đưa label vào group key chỉ vì label có sẵn trong metric. Mỗi chiều thêm vào có thể tăng số nhóm; mỗi chiều bỏ đi có thể làm mất ranh giới giữa các sự cố độc lập.

## 5. Dự đoán số nhóm trước và sau thay đổi

Với một tập alert đang hoạt động, có thể ước lượng số group bằng cách đếm số tổ hợp giá trị khác nhau của các label trong `group_by`, trong từng route/receiver. Đây là phép kiểm tra hữu ích trước triển khai:

\[
N_{groups}=\left|\operatorname{distinct}(L_1,L_2,\ldots,L_k)\right|
\]

Trong đó `L1...Lk` là các label của khóa nhóm. Khi thêm label, số nhóm không giảm; khi bỏ label, số nhóm không tăng đối với cùng tập alert và cùng route. Tuy nhiên, số notification thực tế còn phụ thuộc thời điểm alert đến, trạng thái group, `group_wait`, `group_interval`, repeat policy và receiver.

Nên tính ít nhất các chỉ số sau trên cùng một tập alert:

- Số group đang có theo cấu hình cũ và cấu hình mới.
- Số alert trung bình và lớn nhất trong mỗi group.
- Số group singleton (chỉ có một alert).
- Số alert hoặc group thuộc critical/production.
- Số region/service được gộp chung trong một notification.
- Số notification dự kiến trong một khoảng thời gian đại diện.

Đừng chỉ nhìn tổng số group. Một cấu hình có ít group hơn có thể tạo ra một group khổng lồ chứa nhiều service và nhiều hành động không liên quan. Ngược lại, cấu hình có nhiều group hơn có thể đúng nếu mỗi nhóm tương ứng một vùng cần xử lý riêng.

## 6. Hiểu tác động của `group_wait`, `group_interval` và `repeat_interval`

Khóa nhóm và thời gian gửi có quan hệ chặt chẽ:

| Tham số | Vai trò | Rủi ro khi thay đổi |
| --- | --- | --- |
| `group_wait` | Chờ trước notification đầu tiên của một group để các alert liên quan có thời gian xuất hiện và được gom | Quá dài làm chậm page đầu tiên; quá ngắn có thể gửi nhiều thông báo trước khi alert liên quan tới |
| `group_interval` | Khoảng chờ giữa các notification cập nhật cho group khi group thay đổi | Quá ngắn làm tăng notification update; quá dài khiến alert mới trong group chậm được thông báo |
| `repeat_interval` | Khoảng thời gian nhắc lại notification khi group vẫn còn alert firing | Quá ngắn gây nhắc quá nhiều; quá dài có thể làm người nhận quên sự cố chưa được xử lý |

Khi đổi `group_by`, một tập alert trước đây ở cùng group có thể tách thành group mới. Mỗi group mới có thể trải qua thời gian chờ gửi đầu tiên theo cấu hình. Ngược lại, khi nhiều group được gộp, notification có thể chứa thêm alert và những cập nhật tiếp theo tuân theo chu kỳ của group mới. Vì vậy, cần đo độ trễ từ lúc alert firing tới lúc receiver nhận được notification, không chỉ đo số lượng message.

Một thay đổi group key không tự động giải quyết notification quá nhiều nếu `repeat_interval` quá ngắn hoặc alert liên tục thay đổi trạng thái. Cần phân tích riêng nguyên nhân do group membership, do alert flapping và do chính sách nhắc lại.

## 7. Kiểm tra routing trước khi đánh giá grouping

Alertmanager áp dụng routing để xác định receiver và các nhánh con. Grouping được thực hiện trong ngữ cảnh route/receiver, vì vậy hai alert có cùng các giá trị `group_by` nhưng được gửi tới receiver khác nhau không nên được coi là một notification chung.

Ví dụ:

```yaml
route:
  receiver: platform-default
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - severity="critical"
        - environment="production"
      receiver: primary-oncall

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Trong ví dụ, alert critical production và alert warning có thể có cùng `alertname`, `service`, `environment`, `region` nhưng đi tới receiver khác nhau. Khi thử thay đổi `group_by`, phải giữ nguyên và kiểm tra route matching để không quy kết sai việc tách notification cho group key trong khi nguyên nhân thực sự là receiver khác nhau.

Hãy kiểm tra các trường hợp:

- Alert có đủ `team`, `environment` và `severity`.
- Alert thiếu label bắt buộc sẽ đi vào route mặc định nào.
- `continue` có làm một alert khớp nhiều nhánh và gửi tới nhiều receiver không.
- Thứ tự route có khiến alert bị bắt bởi nhánh rộng trước nhánh cụ thể không.
- Thay đổi khóa nhóm có vô tình gom alert của các đội khác nhau vào một notification không.

## 8. Kiểm tra tác động tới inhibition và silence

Inhibition và silence áp dụng trên alert labels/matchers, không phải trên group key. Tuy vậy, thay đổi grouping có thể làm notification chứa các alert với trạng thái inhibition hoặc silence khác nhau, khiến nội dung người nhận nhìn thấy thay đổi.

Trước khi áp dụng, kiểm tra:

- **Inhibition:** source và target matcher có còn khớp đúng alert sau thay đổi label hoặc rule không? Các điều kiện `equal` có đủ để giới hạn cùng service/region/cluster không?
- **Silence:** matcher của silence có nhắm đúng alert labels không? Một silence theo region có thể tác động tới alert thuộc region đó dù notification group còn chứa alert ở vùng khác.
- **Notification template:** template có hiển thị rõ từng alert và label riêng không, nhất là khi group mới chứa nhiều region hoặc nhiều severity?
- **Resolved notification:** khi một phần alert trong group resolved nhưng phần khác vẫn firing, receiver có thể phân biệt trạng thái từng alert không?

Không nên dùng `group_by` để thay thế inhibition. Grouping gom nhiều alert vào cùng notification nhưng không có nghĩa một alert đã được ức chế. Inhibition quyết định alert phụ thuộc có bị suppress hay không; grouping chỉ quyết định cách các alert được trình bày cùng nhau.

## 9. Thiết kế bộ dữ liệu kiểm thử đại diện

Một phép thử tốt cần có dữ liệu bao phủ các trường hợp có khả năng xảy ra trong production. Không nên chỉ tạo hai alert giống nhau rồi kết luận grouping đúng.

Tập dữ liệu thử nên bao gồm:

1. Nhiều instance của cùng service, cùng region và cùng alert name.
2. Cùng service nhưng khác region.
3. Khác service nhưng cùng region.
4. Khác alert name nhưng cùng service và region.
5. Khác severity hoặc team và có thể đi qua receiver khác.
6. Alert thiếu một label trong `group_by`.
7. Alert có label biến động như pod/version nhưng không nằm trong group key.
8. Alert critical cùng tồn tại với warning phụ thuộc có inhibition.
9. Một phần alert trong group resolved trong khi phần khác vẫn firing.
10. Alert mới xuất hiện trong lúc `group_wait` hoặc sau notification đầu tiên.

Nên lấy một snapshot alert đã ẩn thông tin nhạy cảm từ các khoảng thời gian có đặc điểm khác nhau: ngày bình thường, giờ cao điểm và một sự cố có nhiều alert. Nếu không có dữ liệu lịch sử, tạo bộ fixture có kiểm soát và ghi rõ các giá trị giả định.

## 10. Quy trình so sánh trước và sau

Thực hiện kiểm thử theo cùng một dữ liệu đầu vào và chỉ thay đổi khóa nhóm để có thể quy kết kết quả:

1. **Ghi lại cấu hình baseline:** lưu `group_by`, route tree, receiver, `group_wait`, `group_interval`, `repeat_interval`, inhibition và template hiện tại.
2. **Chụp tập alert đại diện:** gồm label set, trạng thái, thời điểm bắt đầu, receiver dự kiến và trạng thái silence/inhibition liên quan.
3. **Tính group hiện tại:** phân loại từng alert theo group key và route/receiver hiện tại.
4. **Tính group dự kiến:** áp dụng `group_by` mới lên chính tập alert đó, không thay đổi label hoặc route trong phép so sánh.
5. **So sánh merge/split:** lập danh sách alert chuyển group, group mới, group biến mất và group có số alert tăng/giảm đáng kể.
6. **Kiểm tra notification:** xem nội dung template, liên kết dashboard/runbook, common labels và danh sách từng alert.
7. **Đo thời gian:** mô phỏng alert đến theo thời gian để đánh giá `group_wait`, `group_interval`, repeat và độ trễ page.
8. **Kiểm tra ngoại lệ:** route khác receiver, inhibition, silence, missing labels và resolved alerts.
9. **Ghi tiêu chí chấp nhận:** xác định mức tăng notification, độ trễ và số alert gộp chung có thể chấp nhận trước khi thử.

Kết quả cần có bảng trước/sau, không chỉ một nhận xét như “ít notification hơn”. Mỗi thay đổi group cần chỉ ra notification nào được gộp, notification nào bị tách và hành động vận hành tương ứng.

## 11. Thử trong staging hoặc canary

Sau mô phỏng tĩnh, thử cấu hình trên một Alertmanager staging hoặc một luồng canary tách biệt với production:

- Kiểm tra cú pháp và route tree trước khi nạp cấu hình.
- Gửi alert thử với label set đại diện qua API hoặc cơ chế test của môi trường staging.
- Xác nhận alert cùng group key xuất hiện trong một notification, alert khác key được tách như dự kiến.
- Kiểm tra receiver thật của môi trường thử nghiệm, nội dung template và các liên kết.
- Đo thời điểm alert firing, thời điểm notification đầu tiên và các lần cập nhật/nhắc lại.
- Tạo tình huống alert mới vào group đang tồn tại và tình huống một phần group resolved.
- Kiểm tra route fallback, silence và inhibition với các matcher đại diện.

`amtool config routes test` hữu ích để kiểm tra một tập labels khớp route nào và receiver dự kiến. Nó không thay thế việc quan sát grouping và notification thực tế. Để kiểm thử group membership, cần gửi tập alert thử vào môi trường Alertmanager riêng hoặc dùng harness kiểm thử tương đương có thể mô phỏng thời điểm gửi.

Không gửi alert thử vào receiver production đang gọi người trực. Dùng receiver test hoặc endpoint giả lập để tránh page thật và tạo sự cố vận hành ngoài ý muốn.

## 12. Ví dụ: thay đổi khóa nhóm từ service-level sang region-level

Giả sử cấu hình hiện tại:

```yaml
route:
  receiver: payments-oncall
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Đội muốn thêm `region` vào `group_by` vì mỗi region có thể được chuyển traffic và xử lý độc lập:

```yaml
route:
  receiver: payments-oncall
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Trước khi áp dụng, nhóm kiểm thử dùng snapshot có ba alert HighErrorRate của checkout: hai alert ở `ap-southeast-1`, một alert ở `ap-northeast-1`. Với cấu hình cũ, cả ba có thể nằm trong một group. Với cấu hình mới, hai alert cùng `ap-southeast-1` vẫn ở một group và alert ở `ap-northeast-1` được tách thành group riêng.

Nhóm xác nhận các điều sau:

1. Hai region có runbook và hành động giảm thiểu riêng, nên tách notification có ích.
2. Template hiển thị region của từng alert; không phụ thuộc vào một common label khi group chứa nhiều region.
3. Route vẫn gửi cả hai group tới đúng payments on-call.
4. Notification đầu tiên của group mới không bị chậm quá mục tiêu page do `group_wait`.
5. Silence theo một region chỉ áp dụng cho alert phù hợp; alert ở region còn lại vẫn được gửi.
6. Khi một region resolved, group còn lại tiếp tục firing và không bị đóng nhầm.

Sau khi staging đạt tiêu chí, có thể triển khai canary cho một service hoặc receiver ít rủi ro, quan sát số group và notification trong một khoảng thời gian đại diện, rồi mới mở rộng. Nếu notification tăng ngoài dự kiến hoặc alert ở các region bị gộp sai, rollback về khóa nhóm cũ và điều tra trước khi thử lại.

## 13. Tiêu chí chấp nhận và rollback

Trước khi thay đổi, đội sở hữu cần ghi rõ điều kiện chấp nhận. Ví dụ:

| Chỉ số | Câu hỏi chấp nhận |
| --- | --- |
| Số group | Số group tăng/giảm có phù hợp với số đơn vị sự cố cần xử lý độc lập không? |
| Notification fan-out | Có phát sinh thêm page hoặc message không cần thiết không? |
| Độ trễ page | Alert critical có tới người trực trong mục tiêu thời gian không? |
| Nội dung | Người nhận có phân biệt được service, region, severity và trạng thái từng alert không? |
| Routing | Mỗi group có tới đúng receiver và owner không? |
| Inhibition/silence | Alert phụ thuộc được suppress đúng và alert độc lập vẫn được gửi không? |
| Resolved | Một alert resolved không làm người nhận hiểu nhầm cả group đã phục hồi không? |
| Cardinality | Group key mới có tạo quá nhiều group singleton hoặc group rất lớn không? |

Rollback khi có một trong các tình huống: critical bị trễ vượt mục tiêu; alert của service/region độc lập bị gộp khiến người trực không nhận ra phạm vi; notification fan-out tăng vượt ngưỡng chấp nhận; route hoặc template gửi sai receiver/nội dung; silence hoặc inhibition che mất cảnh báo cần hành động.

Khi rollback, khôi phục `group_by` và các tham số liên quan về cấu hình baseline đã lưu. Sau đó xác nhận các group đang tồn tại, notification và trạng thái alert đã ổn định. Không nên liên tục đổi qua lại group key trong lúc sự cố đang diễn ra vì mỗi lần thay đổi có thể tạo thêm group và notification mới.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Thêm `pod` vào group key service-level | Mỗi replica tạo group riêng, tăng page | Chỉ thêm instance label khi cần hành động riêng ở cấp instance |
| Bỏ `region` mà không xem xét ownership | Sự cố nhiều vùng bị gộp, mất ranh giới xử lý | Giữ region nếu người trực hoặc hành động khác nhau theo vùng |
| Nhầm group key với fingerprint | Dự đoán sai về deduplication | Theo dõi riêng alert label set và `group_by` |
| Chỉ kiểm tra route bằng amtool | Route đúng nhưng group/notification vẫn sai | Thử alert thực tế trong staging và quan sát notification |
| Chỉ đo số notification | Bỏ qua độ trễ và nội dung group | Đo fan-out, time-to-notify, group size và khả năng đọc hiểu |
| Đổi `group_by` cùng lúc với label schema | Không xác định được thay đổi nào gây ra kết quả | Tách thay đổi và kiểm thử từng bước |
| Không thử alert thiếu label | Một số alert rơi vào group/route mặc định ngoài dự kiến | Thêm fixture missing-label và kiểm tra fallback |
| Dùng grouping để thay inhibition | Alert phụ thuộc vẫn có thể xuất hiện trong group | Kiểm thử inhibition bằng matcher riêng |

## 15. Nguyên tắc cần ghi nhớ

- Alert fingerprint dựa trên toàn bộ label set; group key dựa trên các label được chọn trong `group_by`.
- Đổi `group_by` thay đổi cách tổ chức notification group, không tự đổi fingerprint của từng alert.
- Chọn khóa nhóm theo đơn vị sự cố và hành động của người nhận; không thêm mọi label sẵn có.
- Mô phỏng cùng một tập alert với cấu hình cũ và mới để xác định merge, split và số group.
- Đo notification fan-out, group size, độ trễ page và nội dung từng alert trong notification.
- Kiểm tra routing/receiver trước khi quy kết thay đổi cho grouping; kiểm tra riêng inhibition và silence.
- Thử cả alert firing, alert mới vào group, partial resolved, missing label và alert nhiều region.
- Dùng staging hoặc canary với receiver thử nghiệm; `amtool config routes test` chỉ kiểm tra route matching.
- Ghi tiêu chí chấp nhận và rollback trước khi áp dụng production.
- Tránh đổi group key nhiều lần trong sự cố; giữ cấu hình ổn định để người trực hiểu và xử lý notification.
