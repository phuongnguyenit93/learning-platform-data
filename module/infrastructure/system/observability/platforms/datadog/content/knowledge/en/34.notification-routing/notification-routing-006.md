# Downtime, maintenance window và phạm vi mute

Một đợt nâng cấp cơ sở dữ liệu có thể khiến ứng dụng trả lỗi trong vài phút dù nhóm vận hành đã chuẩn bị trước. Nếu mọi monitor đều gửi thông báo như một sự cố bất ngờ, người trực sẽ nhận nhiều cảnh báo đã biết. Tuy nhiên, mute quá rộng có thể khiến một lỗi thanh toán ở region khác trôi qua trong im lặng.

Trong Datadog, thiết kế downtime bắt đầu từ câu hỏi: **trong khoảng thời gian nào, những cảnh báo nào đã được dự kiến và ai chịu trách nhiệm theo dõi phần ảnh hưởng đó?** Bài học này thuộc nội dung định tuyến thông báo: quyết định thông báo nào được tạm ngưng là một phần của việc đưa tín hiệu đến đúng người, đúng lúc.

Sau bài học, bạn có thể:

- Phân biệt downtime, maintenance window và thao tác mute.
- Chọn riêng monitor và nhóm cảnh báo cần tác động.
- Lập lịch một lần hoặc lặp lại có múi giờ rõ ràng.
- Dự kiến thông báo tại thời điểm bắt đầu, kết thúc và phục hồi.
- Kiểm tra hệ thống và khả năng cảnh báo sau bảo trì bằng bằng chứng.

Các tên dịch vụ, tag, metric, monitor ID, lịch và mã yêu cầu thay đổi trong bài đều là ví dụ tự xây dựng. Những cấu hình minh họa cần được thay bằng dữ liệu của môi trường thực hành.

## 1. Xác định đúng thứ đang được tạm ngưng

### 1.1. Maintenance window là thỏa thuận vận hành

Maintenance window là khoảng thời gian nhóm dự định thực hiện thay đổi: vá hệ điều hành, thay instance, nâng phiên bản ứng dụng hoặc chuyển vai trò database. Cửa sổ này mô tả công việc và tác động dự kiến.

Ví dụ:

> Từ 22:00 đến 22:45 theo giờ Việt Nam, nhóm Checkout nâng cấp database phục vụ checkout-api tại region ap-southeast-1. Một số yêu cầu có thể chậm hoặc thất bại trong giai đoạn chuyển đổi. Nhóm trực theo dõi dashboard và có phương án rollback.

Một maintenance window có thể bao gồm nhiều bước: chuẩn bị, chuyển traffic, thay đổi, xác minh và phục hồi. Không phải bước nào cũng cần mute, và không phải monitor nào của dịch vụ cũng cần bị mute.

### 1.2. Downtime là cấu hình tác động đến thông báo

Downtime ngăn thông báo của phần nằm trong phạm vi; monitor vẫn đánh giá và chuyển trạng thái. Mute không làm điều kiện lỗi biến mất. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Điều này tạo ra hai câu hỏi độc lập:

| Câu hỏi | Bằng chứng nên xem |
| --- | --- |
| Dịch vụ có đang lỗi hoặc chậm không? | Metrics, logs, traces, kết quả kiểm tra và trạng thái monitor |
| Nhóm vận hành có được thông báo tự động không? | Downtime đang hiệu lực, phạm vi mute và cấu hình thông báo |

Trong ví dụ, ứng dụng có thể đang trả lỗi thật trong lúc nâng cấp. Downtime chỉ phản ánh quyết định rằng nhóm đã biết tác động này và đang trực tiếp theo dõi.

### 1.3. Mute là hành động, cần một lý do và thời hạn

Khi nói “mute cảnh báo”, hãy ghi rõ đối tượng:

- Mute một monitor cụ thể.
- Mute một nhóm của monitor có nhiều nhóm.
- Mute một tập monitor được chọn bằng monitor tags.
- Mute đến một thời điểm hoặc theo lịch lặp đã xác định.

Câu “đã mute hệ thống” không đủ để bàn giao. Người ca sau cần biết phạm vi nào đang im lặng và ai sẽ kiểm tra khi cửa sổ kết thúc.

Một hồ sơ bảo trì hữu ích có thể viết như sau:

```text
Change: CHG-DEMO-042
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Work: nâng cấp database phục vụ checkout
Window: 22:00–22:45 Asia/Ho_Chi_Minh
Expected symptom: tăng latency và lỗi kết nối trong giai đoạn chuyển đổi
Mute intent: chỉ các cảnh báo kỹ thuật đã dự kiến cho phạm vi trên
Owner: nhóm Checkout, kỹ sư trực của đợt thay đổi
Validation: API kiểm thử thành công, traffic trở lại, không còn lỗi kết nối
Rollback decision: đánh giá tại 22:25 nếu lỗi vượt thời gian dự kiến
```

Đây là mẫu ghi nhận cho con người, không phải schema cấu hình Datadog.

## 2. Thiết kế phạm vi theo hai lớp

### 2.1. Lớp chọn monitor và lớp chọn nhóm

Datadog áp dụng lựa chọn monitor trước, rồi lọc group scope. Monitor tags là metadata gắn lên monitor; chúng độc lập với tag của dữ liệu. Các monitor tags được chọn cùng nhau dùng quan hệ AND. [Scoping Downtime](https://docs.datadoghq.com/monitors/guide/scoping_downtimes/).

Có thể mô hình hóa quyết định này bằng:

```text
Phạm vi mute dự kiến
    = monitor được chọn
      giao với nhóm cảnh báo phù hợp
      trong thời gian downtime có hiệu lực
```

Mô hình trên dùng để lập kế hoạch. Khi thao tác thật, còn phải xác nhận quyền tác động và kết quả preview của tài khoản thực hiện.

```mermaid
flowchart TD
    A[Danh sách monitor] --> B[Chọn monitor cụ thể hoặc monitor tags]
    B --> C[Các monitor thuộc đợt bảo trì]
    C --> D[Lọc group scope]
    D --> E[Những nhóm được tạm ngưng thông báo]
    F[Lịch và múi giờ] --> E
    G[Quyền của chủ thể tạo downtime] --> E
```

Nếu chỉ đúng lớp thứ nhất, bạn có thể mute cả những region không bảo trì. Nếu chỉ nghĩ về lớp thứ hai nhưng chọn sai monitor tags, monitor cần mute có thể bị bỏ sót.

### 2.2. Tình huống mẫu với bốn monitor

Giả sử hệ thống có những monitor sau:

| Monitor minh họa | Monitor tags | Cách phân nhóm trong ví dụ |
| --- | --- | --- |
| M1: latency Checkout | `team:checkout`, `maintenance:db-upgrade` | `service,region` |
| M2: lỗi kết nối database | `team:checkout`, `maintenance:db-upgrade` | `service,region` |
| M3: lỗi xử lý Payment | `team:payments` | `service,region` |
| M4: kiểm tra luồng mua hàng tổng thể | `team:checkout`, `coverage:customer-journey` | Theo thiết kế bài kiểm tra |

Trong bài thực hành, nhóm muốn mute M1 và M2 tại `ap-southeast-1`. M3 phải giữ khả năng thông báo. M4 được giữ làm tín hiệu giám sát tác động ngoài dự kiến của cả luồng mua hàng.

Một lựa chọn hợp lý cho tình huống này là:

```text
Monitor selector:
  team:checkout
  maintenance:db-upgrade

Group scope:
  service:checkout-api AND region:ap-southeast-1
```

Hai monitor tags trong ví dụ được gắn trực tiếp lên M1 và M2. Tag `region` trong group scope được đối chiếu với nhóm mà monitor thực tế đánh giá. Không thể kết luận chỉ bằng việc một host ở region đó đã có tag đúng.

### 2.3. Bảng đối chiếu phạm vi dự kiến

| Monitor / nhóm giả định | Kết quả mong muốn | Lý do thiết kế |
| --- | --- | --- |
| M1, checkout-api, ap-southeast-1 | Mute | Latency dự kiến trong đợt nâng cấp |
| M2, checkout-api, ap-southeast-1 | Mute | Lỗi kết nối đã có người theo dõi |
| M1, checkout-api, eu-west-1 | Giữ thông báo | Region này không bảo trì |
| M3, payment-api, ap-southeast-1 | Giữ thông báo | Dịch vụ khác cần tiếp tục được bảo vệ |
| M4, luồng mua hàng tổng thể | Giữ thông báo theo kế hoạch | Cần nhận biết tác động vượt dự kiến |

Bảng này là tiêu chí chấp nhận do nhóm tự đặt ra. Khi preview khác bảng, hãy giải thích chênh lệch trước khi bắt đầu thay đổi.

### 2.4. Phân nhóm quyết định độ chi tiết có thể kiểm soát

Giả sử M1 theo dõi metric thực hành:

```text
avg(last_5m):avg:lab.checkout.latency_ms{env:prod} by {service,region} > 800
```

Trong ví dụ này, mỗi cặp `service,region` có thể được xem xét riêng. Metric `lab.checkout.latency_ms` là metric tự đặt, không phải metric Datadog có sẵn.

Nếu một monitor chỉ tính một giá trị chung cho mọi region, đợt bảo trì có thể làm thay đổi giá trị chung đó. Khi ấy, yêu cầu “mute đúng một region” cần được xem lại cùng cách monitor tổng hợp dữ liệu. Đừng coi một chuỗi group scope là cách tạo ra các nhóm mà monitor chưa có.

Cách xử lý khi thiết kế chưa phù hợp:

1. Xác định monitor đang cảnh báo cho đối tượng nào.
2. Xem group thực tế và các tag hiện diện.
3. Quyết định mute cả monitor có chấp nhận được trong cửa sổ này không.
4. Nếu cần phân tách lâu dài, lập thay đổi cấu hình monitor riêng.
5. Giữ một tín hiệu độc lập để phát hiện ảnh hưởng ngoài dự kiến trong lúc bảo trì.

Việc điều chỉnh monitor là quyết định thiết kế giám sát, nên có lý do rõ ràng; không sửa vội chỉ để làm preview trông đúng.

## 3. Viết group scope đủ rõ để kiểm tra

### 3.1. Các mẫu phạm vi thường dùng

Trong group scope, Datadog hỗ trợ AND, tập giá trị OR cùng key, wildcard `*` và phép loại trừ phù hợp cú pháp. OR giữa hai key khác nhau cần tách downtime. [Scoping Downtime](https://docs.datadoghq.com/monitors/guide/scoping_downtimes/).

| Group scope minh họa | Ý định trong bài thực hành |
| --- | --- |
| `service:checkout-api AND region:ap-southeast-1` | Một dịch vụ tại một region |
| `env:(dev OR staging)` | Hai môi trường ngoài production |
| `host:checkout-worker-*` | Các host theo tiền tố đã thống nhất |
| `env:* -env:prod` | Có tag môi trường, đồng thời loại production |
| `*` | Mọi group thuộc tập monitor đã chọn |

Không dùng ký tự `*` chỉ vì chưa xác định được tag. Dấu sao thể hiện một quyết định mở rộng phạm vi, cần được diễn giải bằng danh sách đối tượng mong muốn.

Ví dụ, `host:checkout-worker-*` có thể phù hợp với một đợt thay toàn bộ worker của Checkout. Nhưng nếu nhóm chỉ thay một worker, scope đó rộng hơn công việc. Chọn host cụ thể sẽ giúp người kiểm tra hiểu đúng tác động.

### 3.2. Khi nào nên tách thành nhiều downtime

Yêu cầu sau có hai nhánh khác bản chất:

```text
Mute các group service:checkout-api
HOẶC các group host:legacy-db-01
```

Thay vì cố tạo biểu thức khó kiểm tra, lập hai downtime với cùng mã thay đổi:

- Downtime A cho tập monitor và group của Checkout.
- Downtime B cho monitor và host database liên quan.

Cách tách này còn giúp kết thúc phần database sớm hơn nếu database phục hồi trước ứng dụng. Mỗi downtime cần giữ cùng thông tin owner và đường dẫn hồ sơ bảo trì để dễ đối chiếu.

### 3.3. Tránh những suy luận thiếu bằng chứng

Một monitor có tag `team:checkout` chưa chứng minh mọi group của nó đều là Checkout. Tương tự, một dịch vụ có dữ liệu chứa `env:prod` chưa chứng minh monitor đã được gắn monitor tag `env:prod`.

Hãy tách rõ ba dòng trong hồ sơ:

```text
Monitor tags: dùng để chọn đối tượng monitor.
Query/filter: xác định dữ liệu được đánh giá.
Alert groups: xác định đối tượng nhận trạng thái cảnh báo.
```

Trong một đợt bảo trì, những dòng này có thể dùng các key giống nhau nhưng đảm nhiệm vai trò khác nhau.

## 4. Lập lịch theo thời gian thực tế của công việc

### 4.1. Bắt đầu và kết thúc cần phục vụ kế hoạch thay đổi

Một cửa sổ 22:00–22:45 không có nghĩa bạn phải mute từ sáng để “chắc chắn không quên”. Ngược lại, nếu đợt thay đổi có bước drain traffic gây lỗi từ 21:55, bắt đầu mute lúc 22:00 có thể không bao trùm tác động đã dự kiến.

Mẫu phân bổ cho tình huống Checkout:

| Mốc giờ Việt Nam | Hoạt động dự kiến | Quyết định vận hành |
| --- | --- | --- |
| 21:50 | Chụp tình trạng ban đầu, kiểm tra owner và phạm vi | Chưa bắt đầu thao tác ảnh hưởng |
| 22:00 | Bắt đầu chuyển đổi | Downtime bắt đầu theo lịch |
| 22:05–22:20 | Nâng cấp và khởi động lại thành phần | Theo dõi lỗi, latency, kết nối |
| 22:25 | Mốc quyết định tiếp tục hoặc rollback | Không chờ đến hết cửa sổ mới quyết định |
| 22:30–22:40 | Kiểm tra traffic và luồng nghiệp vụ | Thu thập bằng chứng phục hồi |
| 22:45 | Kết thúc cửa sổ | Xác nhận khả năng cảnh báo và bàn giao |

Đây là ví dụ phân chia trách nhiệm. Thời lượng phải dựa trên đặc điểm triển khai và khả năng phục hồi của hệ thống cụ thể.

### 4.2. Phân biệt giờ hiển thị và giờ dùng để lập lịch

Với API v2, lịch một lần dùng timestamp UTC có offset bằng zero. Lịch lặp dùng `schedule.timezone` và `start` không kèm UTC offset; `display_timezone` là múi giờ hiển thị. [Schedule a downtime](https://docs.datadoghq.com/api/latest/downtimes/schedule-a-downtime.md).

Ví dụ quy đổi cho Việt Nam:

```text
22:00 Asia/Ho_Chi_Minh  <=> 15:00Z cùng ngày
22:45 Asia/Ho_Chi_Minh  <=> 15:45Z cùng ngày
```

Khi bàn giao giữa nhiều quốc gia, ghi cả tên múi giờ và thời điểm UTC. Một dòng chỉ có “10 PM” dễ bị hiểu nhầm là giờ của người đọc.

Với lịch ở vùng có chuyển giờ mùa hè, cần xem các lần xuất hiện quanh ngày đổi giờ. Đừng quy đổi một lần sang UTC rồi mặc định giờ địa phương luôn giống nhau trong cả năm.

### 4.3. Lịch lặp cần có phạm vi công việc ổn định

Downtime lặp phù hợp khi công việc và phạm vi thực sự lặp: chẳng hạn một tác vụ dọn dữ liệu trong môi trường staging vào tối Chủ nhật. RRULE mô tả nhịp lặp; thời điểm bắt đầu và duration được khai báo riêng. [Downtime Examples](https://docs.datadoghq.com/monitors/downtimes/examples/).

Ví dụ thiết kế lịch cho staging:

```json
{
  "timezone": "Asia/Ho_Chi_Minh",
  "recurrences": [
    {
      "start": "2027-01-03T22:00",
      "duration": "45m",
      "rrule": "FREQ=WEEKLY;BYDAY=SU;COUNT=4"
    }
  ]
}
```

Đây chỉ là phần `schedule` của một cấu hình minh họa. Hãy kiểm tra các lần xuất hiện mà UI hiển thị thay vì chỉ đọc chuỗi RRULE.

Bốn lần bảo trì có thể là một lựa chọn tốt hơn lịch vô thời hạn khi nhóm đang thử quy trình mới. Sau bốn lần, owner xem lại tác động trước khi gia hạn.

Mute ngoài giờ làm việc là một chính sách vận hành riêng. Nếu dịch vụ vẫn phục vụ khách hàng ban đêm, việc người sở hữu nghỉ không tự biến các lỗi ngoài giờ thành lỗi có thể bỏ qua.

## 5. Hiểu chính xác điều gì xảy ra khi cửa sổ kết thúc

### 5.1. Kết thúc đúng lịch và hủy thủ công là hai tình huống khác nhau

Mặc định, downtime hết hạn khi monitor còn ALERT, WARNING hoặc NO DATA sẽ phát thông báo mới; hủy thủ công mặc định không phát thông báo tức thời đó. Các lựa chọn kết thúc có thể thay đổi hành vi này. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Trong hồ sơ bảo trì, nên quyết định trước:

```text
Nếu hết cửa sổ mà monitor còn lỗi:
  Nhóm trực phải nhận được tín hiệu để tiếp tục xử lý.

Nếu công việc xong sớm và hủy downtime:
  Người kết thúc phải kiểm tra trạng thái và bàn giao trực tiếp.
```

Không dùng “đã hủy mute” làm bằng chứng rằng một thông báo đã được gửi.

### 5.2. Recovery có thể xuất hiện trong lúc downtime còn hiệu lực

Với một alert đã bắt đầu trước downtime, recovery đầu tiên trong downtime mặc định vẫn được gửi. Tùy chọn `mute_first_recovery_notification` có thể tắt thông báo đó. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Đây là điểm cần xét khi hệ thống ngoài Datadog dùng recovery để đóng một việc đang mở. Nhóm nên xác định cơ chế đóng việc của tích hợp đang dùng trước khi chọn tắt recovery.

Ví dụ tự xây dựng:

```text
21:50  Monitor phát ALERT, người trực đã nhận thông báo.
22:00  Downtime bắt đầu để thực hiện sửa chữa.
22:15  Điều kiện lỗi biến mất, monitor chuyển về OK.
22:45  Downtime kết thúc.
```

Ở đây, người trực cần hiểu recovery 22:15 là kết quả đánh giá monitor. Họ vẫn cần kiểm tra điều kiện hoàn tất đợt thay đổi, chẳng hạn truy vấn nghiệp vụ và traffic đã trở lại.

### 5.3. Sau khi bỏ mute, các thông báo trong tương lai vẫn cần được xét

Hết hoặc hủy downtime cho phép recovery và renotify theo cấu hình tiếp tục được gửi. Ép trạng thái về resolved không sửa dữ liệu nguồn; nhóm có thể quay lại trạng thái lỗi. [Prevent alerts from Monitors that were in downtime](https://docs.datadoghq.com/monitors/guide/prevent-alerts-from-monitors-that-were-in-downtime/).

Vì vậy, quy trình kết thúc nên kiểm tra dữ liệu thay vì tìm cách làm monitor trông xanh:

- Metric đã có điểm mới sau thay đổi chưa?
- Số lượng yêu cầu đã trở lại mức có ý nghĩa chưa?
- Logs còn lỗi kết nối hoặc timeout không?
- Trace của giao dịch kiểm thử có đi qua đúng dependency không?
- Nếu group từng thiếu dữ liệu, nguyên nhân thiếu dữ liệu đã được xử lý chưa?

Nếu dữ liệu vẫn thể hiện lỗi, tạo quyết định tiếp tục điều tra hoặc rollback. Một monitor còn ALERT sau bảo trì là thông tin cần xử lý, không phải trở ngại cần che đi.

### 5.4. Lập bảng kỳ vọng trước khi bảo trì

Bảng sau là kịch bản kiểm tra cho ví dụ; kết quả gửi cuối cùng còn tùy lựa chọn downtime và cấu hình monitor:

| Tình huống | Điều cần quan sát | Quyết định của người thực hiện |
| --- | --- | --- |
| OK trước cửa sổ, lỗi xuất hiện trong cửa sổ | Trạng thái thay đổi nhưng thông báo trong phạm vi được mute | Theo dõi tác động so với kế hoạch |
| Lỗi tồn tại đến hết hạn | Hành vi thông báo khi hết hạn | Chuyển tiếp trách nhiệm xử lý |
| Lỗi đã tồn tại trước cửa sổ rồi phục hồi | Recovery đầu tiên và cấu hình mute recovery | Kiểm tra tích hợp đóng việc |
| Kết thúc sớm bằng hủy thủ công | Trạng thái hiện tại và lựa chọn thông báo khi hủy | Bàn giao trực tiếp nếu cần |
| Một group ngoài phạm vi lỗi | Khả năng thông báo của group đối chứng | Xử lý như sự cố ngoài dự kiến |

Bảng kỳ vọng giúp phân biệt “không nhận được tin vì đúng kế hoạch” với “không nhận được tin vì cấu hình sai”.

## 6. Tạo downtime qua giao diện theo hồ sơ đã chuẩn bị

### 6.1. Chuẩn bị danh sách đích trước khi mở form

Với tình huống Checkout, cần có:

```text
Phải mute:
  M1 / checkout-api / ap-southeast-1
  M2 / checkout-api / ap-southeast-1

Phải giữ thông báo:
  M1 / checkout-api / eu-west-1
  M3 / payment-api / ap-southeast-1
  M4 / kiểm tra luồng mua hàng tổng thể

Thời gian:
  22:00–22:45 Asia/Ho_Chi_Minh

Owner và bằng chứng:
  CHG-DEMO-042
  dashboard Checkout
  logs và traces của giao dịch kiểm thử
```

Danh sách đối chứng quan trọng ngang danh sách cần mute. Nếu mọi thứ đều im lặng, bạn cần bằng chứng cho thấy sự im lặng là đúng phạm vi.

### 6.2. Điền form và kiểm tra preview

Luồng thực hành có thể thực hiện như sau:

1. Mở trang quản lý Downtimes và chọn tạo lịch.
2. Chọn monitor cụ thể hoặc monitor tags đã chuẩn bị.
3. Điền group scope tương ứng đợt thay đổi.
4. Dùng **Preview affected monitors** và đối chiếu danh sách đích.
5. Chọn lịch, giờ bắt đầu, giờ kết thúc và múi giờ.
6. Viết thông điệp có owner, lý do, phạm vi và mã thay đổi.
7. Kiểm tra lựa chọn recovery và thông báo khi kết thúc.
8. Xem lại tổng thể rồi mới lưu trong môi trường được phép thực hành.

Preview có thể giới hạn theo quyền mute. Monitor mới hoặc được chỉnh sửa để khớp scope có thể tham gia downtime đã lên lịch. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Do đó, một lịch tạo trước đợt triển khai nhiều ngày cần được xem lại gần giờ bắt đầu. Đợt triển khai có thể bổ sung monitor hoặc thay tag khiến tập đối tượng khác lúc lập lịch.

Khi chỉ có một monitor bị ảnh hưởng, chọn monitor đó thường dễ kiểm tra. Khi có nhiều monitor theo một quy ước tag ổn định, chọn bằng monitor tags giúp quản lý cả tập. Đây là lựa chọn thiết kế theo tình huống, không có yêu cầu mọi downtime đều phải dùng cùng một kiểu selector.

### 6.3. Viết thông điệp đủ để bàn giao

```markdown
Bảo trì Checkout database — CHG-DEMO-042

Phạm vi: checkout-api / prod / ap-southeast-1.
Cửa sổ: 22:00–22:45 Asia/Ho_Chi_Minh.
Tác động dự kiến: tăng latency và lỗi kết nối trong lúc chuyển đổi.
Owner: kỹ sư trực của nhóm Checkout.
Mốc quyết định rollback: 22:25.
Kiểm tra hoàn tất: API nghiệp vụ thành công, traffic trở lại,
không còn lỗi kết nối mới và monitor được đánh giá trên dữ liệu mới.
Tra cứu: đường dẫn change, dashboard và runbook của môi trường thực hành.
```

Thông điệp cho downtime nên giải thích việc tạm ngưng cảnh báo. Runbook xử lý lỗi chi tiết có thể được dẫn qua liên kết phù hợp.

Datadog có thông báo vòng đời downtime cho các đích đã cấu hình. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Vì vậy, một thao tác tạo thử có thể tạo thông báo thật; trong bài thực hành, dùng đích thử nghiệm phù hợp và chỉ gửi khi người tham gia biết mục đích.

### 6.4. Không suy rộng từ một nút mute

Sau khi thao tác ở trang monitor, hãy kiểm tra lại các downtime liên quan thay vì chỉ nhìn biểu tượng. Một thao tác unmute tại monitor không xóa các lịch downtime đã tồn tại. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Ví dụ, bạn có thể đã tắt một mute ngắn do chính mình tạo, trong khi lịch bảo trì hằng tuần vẫn đang tác động. Khi cần kết thúc tác động cụ thể, xác định đúng downtime và lịch của nó.

## 7. Đọc cấu hình API mà không bỏ sót phạm vi

### 7.1. Payload một lần cho một monitor

Payload dưới đây minh họa một cửa sổ tương lai từ 22:00 đến 22:45 giờ Việt Nam. `123456789` là ID giả định, không được dùng làm ID thật.

```json
{
  "data": {
    "type": "downtime",
    "attributes": {
      "monitor_identifier": {
        "monitor_id": 123456789
      },
      "scope": "service:checkout-api AND region:ap-southeast-1",
      "display_timezone": "Asia/Ho_Chi_Minh",
      "schedule": {
        "start": "2027-01-17T15:00:00Z",
        "end": "2027-01-17T15:45:00Z"
      },
      "message": "CHG-DEMO-042: nang cap Checkout DB; owner nhom Checkout; kiem tra phuc hoi truoc khi ket thuc.",
      "mute_first_recovery_notification": false,
      "notify_end_types": [
        "expired"
      ],
      "notify_end_states": [
        "alert",
        "warn",
        "no data"
      ]
    }
  }
}
```

Ở đây, thông báo khi kết thúc được khai báo chủ động. Đừng đọc `notify_end_states` như ngưỡng đánh giá monitor: nó chọn trạng thái liên quan đến hành vi cuối downtime.

Những phần quan trọng để người đọc đối chiếu là:

| Phần | Câu hỏi khi đọc payload |
| --- | --- |
| `monitor_identifier` | Monitor nào thuộc đợt thay đổi? |
| `scope` | Group nào của monitor cần mute? |
| `schedule` | Có bắt đầu và kết thúc rõ ràng chưa? |
| `display_timezone` | Người vận hành thấy lịch theo múi giờ nào? |
| `message` | Có tìm được owner và hồ sơ thay đổi không? |
| `notify_end_types`, `notify_end_states` | Kỳ vọng thông báo khi hết cửa sổ là gì? |

Schema và các trường lựa chọn nằm trong tài liệu [Schedule a downtime](https://docs.datadoghq.com/api/latest/downtimes/schedule-a-downtime.md). Bài này chỉ đưa payload để học cách đọc và thiết kế; không thực hiện yêu cầu tạo downtime.

### 7.2. Khi chọn tập monitor bằng tags

Thay phần nhận diện monitor bằng:

```json
{
  "monitor_tags": [
    "team:checkout",
    "maintenance:db-upgrade"
  ]
}
```

Hãy so sánh phần này với bảng M1–M4 trước đó. Câu hỏi cần trả lời không phải “JSON có hợp lệ không?” mà là “những monitor nào đang có đồng thời hai tag này?”.

Một automation triển khai cũng cần có cùng hồ sơ và tiêu chí kiểm tra như thao tác tay. Tạo downtime thành công về mặt API chưa chứng minh tập monitor đúng với đợt bảo trì.

### 7.3. Tra cứu downtime theo ID để đối chiếu

API v2 có các thao tác liệt kê, đọc, cập nhật, hủy downtime và xem downtime đang khớp một monitor. [Downtimes API](https://docs.datadoghq.com/api/latest/downtimes/).

Ví dụ tra cứu chỉ đọc, với host và ID cần được thay theo tài khoản thực hành:

```bash
curl --request GET \
  "https://<DATADOG_API_HOST>/api/v2/downtime/<DOWNTIME_ID>" \
  --header "DD-API-KEY: $DD_API_KEY" \
  --header "DD-APPLICATION-KEY: $DD_APP_KEY"
```

Đọc kết quả để đối chiếu selector, scope, lịch và nội dung. Khi có automation, lưu ID downtime vào hồ sơ của đợt thay đổi để thao tác kết thúc nhắm đúng đối tượng.

Dùng hostname API đúng Datadog site. Đừng thay hostname ứng dụng vào URL rồi mặc định đó cũng là hostname API.

Không cần tạo thêm downtime để kiểm tra một downtime đã có. Bắt đầu bằng thông tin đang tồn tại, người tạo và lịch của nó.

## 8. Xử lý phạm vi chồng lấn và quyền tác động

### 8.1. Một group có thể liên quan đến nhiều lịch

Giả sử có hai kế hoạch:

```text
D1:
  công việc nâng cấp database Checkout
  22:00–22:45
  checkout-api / ap-southeast-1

D2:
  công việc bảo trì network của cùng region
  22:30–23:00
  một tập monitor network và ứng dụng có liên quan
```

Tại 22:45, người phụ trách database kết thúc D1. Nếu D2 cũng tác động group đang xem, cần xem D2 trước khi kết luận group đã có thể gửi thông báo bình thường.

Trong bàn giao, ghi tên và ID từng downtime thay vì chỉ ghi “đã unmute”. Việc theo dõi từng lịch giúp hai nhóm không kết thúc nhầm phần bảo trì của nhau.

Đối với recovery đầu tiên, tùy chọn tắt recovery được cộng dồn: nếu một downtime chồng lấn bật tùy chọn đó, recovery đầu tiên bị mute. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Đây là lý do lựa chọn recovery nên được ghi vào hồ sơ khi nhiều nhóm cùng thao tác.

### 8.2. Phân biệt scope khớp và tài khoản được phép mute

Với downtime access controls đang ở Preview, tác động phụ thuộc quyền của người tạo; preview cũng phản ánh quyền đó. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Trong ví dụ, nhóm Checkout có thể hiểu đúng scope nhưng không có quyền mute monitor Network do nhóm khác sở hữu. Lúc ấy, mở rộng biểu thức scope sẽ không giải quyết được phần quyền.

Một cách bàn giao rõ ràng là:

```text
Checkout chịu trách nhiệm:
  xác nhận M1 và M2, group Checkout, lịch D1.

Network chịu trách nhiệm:
  xác nhận các monitor Network, lịch D2.

Người điều phối thay đổi:
  đối chiếu thời gian, tín hiệu bảo vệ còn hoạt động,
  và kết quả kiểm tra cuối cửa sổ.
```

Nếu preview không có monitor mong muốn, kiểm tra quyền cùng với tag và cách phân nhóm. Đừng giả định preview rỗng luôn có nghĩa không có monitor nào liên quan.

## 9. Giữ tín hiệu quan sát trong lúc thông báo bị mute

### 9.1. Dùng metrics, logs và traces để theo dõi tác động

Đối với Checkout, có thể chuẩn bị một dashboard có:

- Lượng request để biết hệ thống đã nhận traffic trở lại chưa.
- Tỷ lệ lỗi và latency theo region để tách nơi bảo trì khỏi nơi đối chứng.
- Số kết nối hoặc tình trạng tài nguyên database phù hợp hệ thống.
- Logs lỗi kết nối, timeout và retry của dịch vụ.
- Trace của giao dịch kiểm thử để xác định dependency còn chậm.

Những tín hiệu này phục vụ quyết định tiếp tục, rollback hoặc kết thúc. Việc chọn ngưỡng và thời lượng cần dựa trên đặc điểm dịch vụ; bảng mẫu không thay thế tiêu chí vận hành đã thống nhất.

Một giao dịch kiểm thử thành công là bằng chứng hữu ích nhưng có giới hạn. Nó chưa chứng minh toàn bộ traffic, mọi phương thức thanh toán và mọi nhóm người dùng đã ổn định.

### 9.2. Mute Synthetic monitor và pause test có tác dụng khác nhau

Mute Synthetic monitor chỉ tạm ngưng thông báo; test vẫn chạy. Pause test dừng thực thi, làm thay đổi dữ liệu quan sát được. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Trong tình huống Checkout, nhóm có thể muốn tiếp tục chạy bài kiểm tra luồng mua hàng để quan sát quá trình phục hồi. Khi đó, quyết định về thông báo phải được tách khỏi quyết định có tiếp tục thực thi test hay không.

Nếu một test bị pause để tránh tác động lên hệ thống đang nâng cấp, hồ sơ cần ghi người bật lại và bằng chứng lần chạy đầu sau khi bật. Một khoảng trống kết quả không thể được đọc như tất cả giao dịch đều thành công.

### 9.3. Downtime và SLO correction là hai quyết định cần kiểm tra riêng

SLO status correction điều chỉnh cách tính SLO trong cửa sổ đã chọn. Datadog có thể gợi ý tạo correction từ downtime theo monitor tags; người cấu hình vẫn cần xem phạm vi và áp dụng. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections).

Vì vậy, đừng coi việc đã mute cảnh báo là bằng chứng rằng khoảng bảo trì đã được loại khỏi báo cáo SLO.

Trong hồ sơ Checkout, có thể ghi:

```text
Thông báo:
  tạm mute nhóm kỹ thuật đã dự kiến.

Đo lường tác động:
  vẫn giữ dữ liệu lỗi, latency và giao dịch trong khoảng thay đổi.

SLO:
  xử lý theo chính sách đã thống nhất với bên sử dụng dịch vụ;
  nếu có correction, ghi riêng phạm vi và lý do.
```

Điều này giúp nhóm sau đợt thay đổi trả lời được cả hai câu hỏi: đã tạm ngưng thông báo nào và khách hàng đã trải qua chất lượng dịch vụ ra sao.

### 9.4. Không dùng mute làm biện pháp kiểm soát chi phí thu thập

Một cửa sổ im lặng không phải bằng chứng dữ liệu metrics, logs hoặc traces đã ngừng được gửi. Nếu mục tiêu là giảm chi phí, cần phân tích riêng khối lượng telemetry và cấu hình thu thập.

Trong bảo trì, dữ liệu thường là bằng chứng quan trọng để điều tra lỗi phát sinh. Quyết định giảm dữ liệu phải cân nhắc khả năng xác minh phục hồi, thay vì chỉ dựa vào số thông báo đã giảm.

## 10. Bài thực hành: thiết kế một cửa sổ bảo trì có đối chứng

Bài thực hành dưới đây có thể thực hiện trên giấy hoặc trong một tổ chức thử nghiệm. Không cần gây lỗi trên production.

### 10.1. Chuẩn bị tình huống

Dùng mô hình M1–M4 và hồ sơ CHG-DEMO-042. Ghi rõ:

```text
Đối tượng thay đổi:
  checkout-api / prod / ap-southeast-1

Hiện tượng được dự kiến:
  latency tăng và lỗi kết nối trong giai đoạn chuyển đổi

Hiện tượng phải tiếp tục được phát hiện:
  lỗi Payment
  lỗi Checkout tại region khác
  lỗi luồng mua hàng vượt phạm vi đã dự kiến

Thời gian:
  22:00–22:45 Asia/Ho_Chi_Minh
```

Lập bảng nhóm cần mute và nhóm đối chứng. Nếu bạn chưa biết monitor có những group nào, ghi đó là thông tin còn thiếu; chưa chuyển sang kết luận scope đã đúng.

### 10.2. Thiết kế hai cấu hình để so sánh

**Phương án A**:

```text
Chọn M1 và M2 theo monitor cụ thể.
Group scope: service:checkout-api AND region:ap-southeast-1
```

**Phương án B**:

```text
Chọn monitor tags:
  team:checkout
  maintenance:db-upgrade
Group scope: service:checkout-api AND region:ap-southeast-1
```

Câu hỏi thảo luận:

- Phương án nào dễ kiểm tra cho một thay đổi nhỏ chỉ có hai monitor?
- Nếu thêm monitor M5 sau khi lên lịch, ai kiểm tra nó có nên thuộc cửa sổ?
- Nếu M2 mất tag `maintenance:db-upgrade`, phương án nào có thể thay đổi tập đích?
- Nếu người tạo không có quyền với M2, bằng chứng nào giúp phát hiện phần còn thiếu?

Không cần chọn một phương án đúng cho mọi trường hợp. Cần chỉ ra điều kiện khiến phương án được chọn phù hợp với đợt thay đổi này.

### 10.3. Dự kiến ba diễn biến theo thời gian

| Diễn biến giả định | Câu trả lời cần có |
| --- | --- |
| Checkout phục hồi lúc 22:20, mọi kiểm tra tốt | Có kết thúc sớm không, ai bàn giao và kiểm tra downtime khác? |
| Đến 22:40 vẫn lỗi kết nối | Gia hạn có lý do hay rollback; ai quyết định trước 22:45? |
| 22:10 Payment ở region khác lỗi | Cảnh báo đối chứng có còn hoạt động và ai xử lý? |

Với mỗi diễn biến, viết một dòng về dữ liệu cần xem và một dòng về người chịu trách nhiệm. Mục tiêu là làm rõ hành động sau tín hiệu, không chỉ ghi trạng thái monitor.

### 10.4. Kiểm tra khôi phục khả năng thông báo

Sau một lần thực hành được phép trong môi trường thử nghiệm:

1. Xem downtime nào còn tác động monitor hoặc group.
2. Xem dữ liệu mới và trạng thái hiện tại của các monitor liên quan.
3. Đối chiếu lựa chọn thông báo khi kết thúc với diễn biến thực tế.
4. Kiểm tra một tình huống cảnh báo thử có kiểm soát nếu kế hoạch yêu cầu.
5. Ghi kết quả và đóng hồ sơ khi đủ bằng chứng.

Nếu gửi test notification, hãy coi đó là kiểm tra đích nhận. Nó không tự chứng minh scope downtime và điều kiện đánh giá đã hoạt động đúng trong diễn biến bảo trì.

## 11. Điều tra khi hành vi mute khác kỳ vọng

### 11.1. Vẫn nhận cảnh báo trong cửa sổ

Bắt đầu từ thông báo cụ thể: monitor nào, group nào, thời điểm nào và trạng thái gì?

| Điểm cần đối chiếu | Giả thuyết cần kiểm tra |
| --- | --- |
| Monitor ID | Một monitor tương tự chưa thuộc selector |
| Monitor tags | Thiếu một tag trong tổ hợp chọn |
| Group thực tế | `region` hoặc `service` không giống hồ sơ |
| Lịch và múi giờ | Thông báo nằm ngoài cửa sổ đang hiệu lực |
| Quyền tác động | Monitor khớp scope nhưng người tạo không được mute |
| Loại thông báo | Recovery hoặc thông báo vòng đời được hiểu nhầm là alert mới |

Không mở rộng scope ngay sau thông báo đầu tiên. Trước hết xác định nó có thuộc tập đã dự kiến mute hay không. Có thể đó chính là tín hiệu bảo vệ mà kế hoạch muốn giữ.

### 11.2. Không nhận cảnh báo sau bảo trì

Chia điều tra thành các lớp:

```text
1. Có dữ liệu mới để đánh giá không?
2. Điều kiện monitor có thật sự đạt ngưỡng không?
3. Group đang xem có đúng với thông báo mong đợi không?
4. Có downtime khác còn tác động không?
5. Cấu hình thông báo và đích nhận có phù hợp không?
6. Hành vi kết thúc đang xét là hết hạn hay hủy thủ công?
```

Ví dụ, nếu ứng dụng chưa nhận traffic trở lại, tỷ lệ lỗi thấp có thể đi kèm rất ít request. Nếu downtime đã hết nhưng một lịch lặp khác đang bắt đầu, việc chỉ xem lịch vừa kết thúc sẽ thiếu thông tin.

### 11.3. Preview khác với danh sách trong hồ sơ

Một chênh lệch hữu ích cần được ghi cụ thể:

```text
Kỳ vọng: M1 và M2.
Preview: chỉ M1.
Chưa kết luận phạm vi hoàn chỉnh.
Cần kiểm tra: tags của M2, group của M2, quyền với M2.
```

Nếu preview có thêm M4, xem M4 có vô tình được gắn monitor tag của nhóm bảo trì hay không. Sau khi tìm nguyên nhân, chọn cách sửa phù hợp với ý nghĩa lâu dài của tag; đừng gắn hoặc gỡ tag tùy tiện mà không hiểu những cấu hình khác đang dùng nó.

### 11.4. Công việc hoàn tất nhưng monitor chưa OK

Đối chiếu thời điểm có dữ liệu mới, cửa sổ đánh giá và biểu hiện thực tế. Một thay đổi vừa hoàn tất có thể chưa được phản ánh đủ trong dữ liệu mà monitor đang dùng.

Người kết thúc bảo trì nên ghi mức chắc chắn của bằng chứng:

```text
22:34: ứng dụng đã lên, request kiểm thử thành công.
22:36: traffic thực đã quay lại.
22:40: lỗi kết nối mới không còn xuất hiện trong phạm vi đang kiểm tra.
22:43: các monitor liên quan được xem lại trên dữ liệu mới.
```

Các mốc này là ví dụ cách ghi nhật ký, không phải thời gian chờ bắt buộc cho mọi monitor.

## 12. Quản lý downtime như một phần của vòng đời vận hành

### 12.1. Tránh để ngoại lệ trở thành trạng thái thường trực

Một downtime dài hạn có thể che giấu monitor không còn phù hợp, một sự cố chưa xử lý hoặc thiếu người sở hữu. Monitor Quality có thể chỉ ra monitor bị mute hoặc mute một phần hơn 60 ngày. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/).

Mốc sản phẩm này không phải mục tiêu chờ đến mới xem lại. Nhóm có thể rà soát sớm hơn theo nhịp triển khai của mình, nhất là các lịch không có thời điểm kết thúc.

Với mỗi lịch lặp, hãy giữ:

- Owner còn đang chịu trách nhiệm.
- Lý do công việc vẫn lặp.
- Phạm vi dịch vụ và môi trường còn đúng.
- Tiêu chí kết thúc hoặc ngày xem lại.
- Tín hiệu bảo vệ vẫn có người theo dõi trong cửa sổ.

Nếu lý do mute là monitor quá nhiễu, tạo công việc sửa thiết kế cảnh báo và gắn người xử lý. Gia hạn mute nhiều lần mà không có hướng giải quyết sẽ làm giảm giá trị giám sát.

### 12.2. Ghi nhận đủ để điều tra sau này

Một bản ghi kết thúc tốt có thể là:

```text
CHG-DEMO-042 — hoàn tất

Cửa sổ thực tế: 22:00–22:43 Asia/Ho_Chi_Minh.
Đối tượng: checkout-api / prod / ap-southeast-1.
Downtime: ID của lịch đã dùng.
Kết thúc: hủy sớm sau kiểm tra, ghi rõ lựa chọn thông báo.
Bằng chứng: dashboard, logs và trace giao dịch kiểm thử.
Monitor còn lỗi: không có trong phạm vi đã kiểm tra.
Group ngoài phạm vi: Payment và Checkout region đối chứng được kiểm tra.
Lịch khác: đã đối chiếu, ghi riêng lịch còn hiệu lực nếu có.
Owner bàn giao: kỹ sư trực của nhóm Checkout.
```

Nếu còn điều chưa xác minh, ghi thẳng điều đó cùng người tiếp tục xử lý. “Hết giờ bảo trì” và “mọi kiểm tra đã hoàn tất” là hai mốc có thể khác nhau.

### 12.3. Tiêu chí chấp nhận cho thiết kế downtime

Một thiết kế có thể được đem vào thực hành khi người thực hiện trả lời được những câu hỏi sau:

1. Công việc nào tạo ra tác động đã biết?
2. Monitor nào và group nào phải mute?
3. Những cảnh báo ngoài phạm vi nào phải tiếp tục hoạt động?
4. Lịch, múi giờ và thời điểm kết thúc có rõ không?
5. Recovery và thông báo cuối cửa sổ được dự kiến như thế nào?
6. Ai theo dõi dữ liệu trong lúc thông báo bị mute?
7. Nếu công việc kéo dài hoặc có lỗi ngoài dự kiến, ai quyết định?
8. Bằng chứng nào xác nhận dịch vụ và khả năng cảnh báo đã trở lại?

Những câu trả lời này làm cho downtime trở thành một quyết định vận hành có thể kiểm tra. Metrics, logs, traces và trạng thái monitor tiếp tục cung cấp bằng chứng; phạm vi mute xác định phần thông báo nào được tạm ngưng trong lúc nhóm chủ động thực hiện thay đổi.
