# Chiến lược cảnh báo là gì và giải quyết vấn đề nào

Chiến lược cảnh báo vận hành (alerting strategy) là cách một đội ngũ biến tín hiệu sức khỏe dịch vụ thành thông báo đúng người, đúng lúc và có đủ thông tin để hành động. Chiến lược này xác định cần theo dõi tín hiệu nào, điều kiện nào đáng phát cảnh báo, mức độ khẩn cấp ra sao, các cảnh báo liên quan được gom hoặc ức chế như thế nào, thông báo đi tới đội trực nào và người nhận cần làm gì tiếp theo.

Mục tiêu không phải là phát hiện mọi thay đổi của hệ thống. Mục tiêu là phát hiện đủ sớm những vấn đề đang ảnh hưởng hoặc sắp ảnh hưởng tới người dùng, đặc biệt khi chúng đe dọa mục tiêu mức dịch vụ (SLO), đồng thời giữ số lượng thông báo ở mức mà đội trực có thể xử lý. Một cảnh báo tốt cho người nhận biết điều gì đang xảy ra, phạm vi ảnh hưởng, mức độ khẩn cấp, nơi xem bằng chứng và bước điều tra đầu tiên.

## 1. Vì sao cần một chiến lược cảnh báo

Một hệ thống có thể thu thập rất nhiều metrics, logs và traces nhưng vẫn phản ứng chậm khi xảy ra sự cố. Nếu không có quy tắc rõ ràng, tín hiệu quan trọng có thể bị chìm trong hàng trăm thông báo nhỏ; ngược lại, một chỉ số hạ tầng bất thường nhưng chưa ảnh hưởng người dùng có thể đánh thức cả đội trực.

Các vấn đề thường gặp gồm:

| Vấn đề | Biểu hiện | Hậu quả |
| --- | --- | --- |
| Phát hiện muộn | Chỉ biết dịch vụ lỗi sau khi khách hàng báo, hoặc khi dashboard đã xấu trong thời gian dài | Tăng thời gian gián đoạn và thời gian khắc phục |
| Quá nhiều cảnh báo | Mỗi pod, mỗi lần retry hoặc mỗi chỉ số đều gửi một thông báo riêng | Đội trực mệt mỏi, dễ bỏ qua cảnh báo thật sự quan trọng |
| Cảnh báo thiếu ngữ cảnh | Chỉ có tên metric hoặc giá trị vượt ngưỡng, không có service, môi trường hay liên kết điều tra | Người nhận mất thời gian tìm chủ sở hữu và dữ liệu liên quan |
| Sai mức độ khẩn cấp | Cảnh báo không cần phản ứng ngay vẫn gọi điện; lỗi nghiêm trọng chỉ tạo ticket | Gián đoạn cuộc sống của người trực hoặc bỏ lỡ thời điểm cần can thiệp |
| Không rõ trách nhiệm | Không biết đội nào nhận, ai dự phòng hoặc khi nào cần chuyển cấp | Cảnh báo bị treo dù hệ thống đã phát hiện đúng |
| Không có hướng xử lý | Thông báo không dẫn tới runbook hoặc các bước kiểm tra an toàn | Người xử lý phải tự tìm cách ứng phó trong lúc sự cố diễn ra |
| Đường truyền chưa được thử | Quy tắc đã tạo nhưng receiver, lịch trực hoặc tích hợp gửi tin bị lỗi | Cảnh báo tồn tại trên cấu hình nhưng không tới được người xử lý |

Giám sát (monitoring) thu thập và trình bày trạng thái hệ thống. Dashboard giúp con người quan sát xu hướng; logs và traces giúp điều tra. Cảnh báo (alert) là tín hiệu cho biết một điều kiện cần được xem xét hoặc xử lý trong một khoảng thời gian xác định. Vì vậy, không phải mọi metric đều cần trở thành cảnh báo và không phải mọi cảnh báo đều cần đánh thức người trực.

## 2. Bắt đầu từ sức khỏe dịch vụ và tác động tới người dùng

Nên bắt đầu bằng các hành trình người dùng và chức năng quan trọng của dịch vụ, sau đó xác định tín hiệu thể hiện chúng đang hoạt động tốt hay không. Ví dụ, với dịch vụ thanh toán, những câu hỏi có ý nghĩa là: người dùng có hoàn tất thanh toán được không, yêu cầu mất bao lâu, tỷ lệ giao dịch thất bại có tăng không và hàng đợi có đang tích tụ tới mức làm chậm xử lý không.

Các chỉ số mức dịch vụ (Service Level Indicators, SLI) thường gồm:

- **Tính sẵn sàng:** tỷ lệ yêu cầu hợp lệ được xử lý thành công.
- **Độ trễ:** thời gian xử lý, thường theo dõi các phân vị như p95 hoặc p99 để thấy trải nghiệm của nhóm yêu cầu chậm.
- **Tỷ lệ lỗi:** tỷ lệ yêu cầu thất bại, lỗi nghiệp vụ hoặc phản hồi không đúng hợp đồng.
- **Tính đúng đắn và độ mới của dữ liệu:** dữ liệu có chính xác và được cập nhật trong thời gian cam kết không.
- **Thông lượng và mức bão hòa:** lưu lượng xử lý, độ dài hàng đợi, số kết nối đang dùng hoặc tài nguyên còn lại.

SLI nên phản ánh kết quả mà người dùng nhận được. CPU, bộ nhớ, số lần khởi động lại pod hay kết nối cơ sở dữ liệu vẫn hữu ích, nhưng thường là tín hiệu chẩn đoán hoặc cảnh báo sớm. Chúng chỉ nên tạo page khi có bằng chứng cho thấy dịch vụ đang mất khả năng đáp ứng, hoặc một giới hạn sắp bị chạm tới và cần con người can thiệp ngay.

Mục tiêu mức dịch vụ (Service Level Objective, SLO) đặt mục tiêu cho SLI trong một khoảng thời gian. Ví dụ, SLO có thể yêu cầu 99,9% yêu cầu thanh toán hợp lệ thành công trong cửa sổ 30 ngày. Ngân sách lỗi (error budget) là phần sai lệch được phép trước khi vi phạm SLO. Với SLO availability 99,9% đo theo thời gian, 30 ngày tương đương khoảng 43,2 phút không khả dụng; nếu SLI đo theo số yêu cầu thì ngân sách lỗi được tính theo số yêu cầu lỗi được phép, không phải số phút.

Một cách hữu ích để đặt cảnh báo theo SLO là theo dõi **tốc độ tiêu thụ ngân sách lỗi** (error-budget burn rate). Burn rate cho biết tỷ lệ lỗi hiện tại đang tiêu thụ ngân sách nhanh gấp bao nhiêu lần tốc độ cho phép. Chẳng hạn, với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%; nếu tỷ lệ lỗi quan sát được là 1% trong cùng cách đo thì burn rate xấp xỉ 10 lần. Burn rate cao kéo dài có thể cần page vì dịch vụ đang tiến nhanh tới vi phạm SLO, kể cả khi một ngưỡng lỗi tuyệt đối chưa có vẻ quá lớn.

## 3. Thiết kế điều kiện và ngưỡng cảnh báo

Một điều kiện cảnh báo cần được thiết kế như một tổ hợp, không chỉ là một con số:

1. **Tín hiệu:** metric hoặc SLI nào đại diện cho vấn đề cần phát hiện.
2. **Ngưỡng:** giá trị nào cho thấy tình trạng đã vượt mức chấp nhận được.
3. **Cửa sổ đánh giá:** đo trong bao lâu để phân biệt sự cố thật với một đợt tăng ngắn.
4. **Thời gian duy trì:** điều kiện phải đúng liên tục bao lâu trước khi chuyển sang trạng thái firing.
5. **Điều kiện lưu lượng hoặc mẫu tối thiểu:** tránh kết luận từ một vài yêu cầu khi lưu lượng quá thấp.
6. **Mức độ và người nhận:** hậu quả có cần người trực phản ứng ngay hay chỉ cần được theo dõi và xử lý trong giờ làm việc.

Ngưỡng tĩnh phù hợp với giới hạn đã biết, chẳng hạn dung lượng đĩa còn dưới mức an toàn hoặc chứng chỉ sắp hết hạn. Ngưỡng dựa trên SLO và burn rate phù hợp để phát hiện suy giảm trải nghiệm người dùng. Ngưỡng động hoặc phát hiện bất thường có thể giúp nhận ra thay đổi theo mùa vụ, nhưng cần được hiệu chỉnh bằng dữ liệu thực tế; một bất thường thống kê chưa chắc là sự cố cần đánh thức người trực.

Ưu tiên cảnh báo theo triệu chứng người dùng như tỷ lệ lỗi, độ trễ hoặc availability. Dùng tín hiệu nguyên nhân như CPU, bộ nhớ, hàng đợi và connection pool để bổ sung chẩn đoán, hoặc phát cảnh báo sớm khi có nguy cơ rõ ràng. Cách này giúp đội trực biết tác động trước, rồi lần theo nguyên nhân.

Ví dụ dưới đây minh họa một rule Prometheus cho dịch vụ checkout. Rule phát cảnh báo khi tỷ lệ phản hồi 5xx vượt 5% trong cửa sổ đo 5 phút, lưu lượng lớn hơn 1 yêu cầu mỗi giây và điều kiện duy trì trong 10 phút. Tên metric và label là giả định; ngưỡng 5% chỉ để minh họa, cần được thay bằng ngưỡng phù hợp với SLO, lưu lượng và đặc tính dịch vụ thực tế.

```yaml
groups:
  - name: checkout-service
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.05
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 10m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout đang cao"
          description: "Tỷ lệ phản hồi 5xx vượt 5% và duy trì ít nhất 10 phút."
          runbook_url: "https://runbooks.example/checkout-errors"
```

`for: 10m` giúp bỏ qua một đợt tăng ngắn. Điều kiện lưu lượng tối thiểu hạn chế cảnh báo dựa trên mẫu quá nhỏ. `clamp_min` bảo vệ phép chia khi tổng lưu lượng gần bằng không; điều kiện lưu lượng ở vế sau vẫn yêu cầu có đủ traffic trước khi rule kích hoạt. Trong hệ thống thực tế, cần xác nhận metric có cùng phạm vi label và cách đếm, đồng thời kiểm thử biểu thức với dữ liệu đại diện.

Không có một ngưỡng đúng cho mọi dịch vụ. Một API giao dịch, một tác vụ batch chạy mỗi đêm và một hàng đợi xử lý nền có hành vi bình thường khác nhau. Hãy chọn cửa sổ, ngưỡng và thời gian duy trì dựa trên SLO, lưu lượng, độ trễ chấp nhận được và thời gian đội trực cần để can thiệp. Theo dõi cả điều kiện kích hoạt lẫn điều kiện hồi phục để cảnh báo không liên tục bật tắt khi metric dao động sát ngưỡng.

## 4. Giảm nhiễu bằng deduplication, grouping và inhibition

Giảm nhiễu không có nghĩa là che giấu sự cố. Mục đích là biến nhiều tín hiệu cùng nguyên nhân thành một thông báo có ích, đồng thời vẫn giữ khả năng nhận biết các vấn đề độc lập.

- **Deduplication (loại thông báo trùng):** hệ thống nhận diện các bản tin có cùng dấu vân tay cảnh báo (fingerprint) và tránh gửi lặp lại cùng một trạng thái. Label được chọn để tạo fingerprint cần ổn định; thêm label thay đổi liên tục như request ID có thể làm một sự cố thành hàng nghìn cảnh báo khác nhau.
- **Grouping (gom nhóm):** nhiều alert cùng một sự kiện được gửi chung trong một nhóm. Ví dụ, các instance checkout cùng lỗi trong một cluster có thể được gom theo `alertname`, `service` và `cluster`. Không nên group quá rộng nếu các service hoặc vùng triển khai cần được xử lý độc lập.
- **Inhibition (ức chế cảnh báo phụ thuộc):** khi một cảnh báo mức cao đã chỉ ra sự cố gốc, có thể tạm ngừng gửi các cảnh báo mức thấp hơn vốn là hệ quả của cùng sự cố. Ví dụ, khi checkout hoàn toàn không khả dụng, các cảnh báo warning về từng pod checkout có thể không cần gửi riêng. Quy tắc inhibition phải so khớp đúng các label như service và cluster để không vô tình che cảnh báo của hệ thống khác.
- **Silence (tạm im lặng):** tắt thông báo trong một phạm vi và khoảng thời gian xác định, chẳng hạn cửa sổ bảo trì đã lên lịch. Silence cần có lý do, người sở hữu và thời điểm hết hạn; không nên dùng silence dài hạn để xử lý một rule gây nhiễu.

Grouping quyết định các alert nào được trình bày cùng nhau; inhibition quyết định alert nào không cần tạo thêm thông báo khi một điều kiện khác đang firing; silence là ngoại lệ có chủ đích theo thời gian. Ba cơ chế này giải quyết các vấn đề khác nhau. Cần kiểm tra rằng cảnh báo gốc vẫn tới đúng người và các cảnh báo độc lập vẫn được gửi.

Ví dụ cấu hình Alertmanager dưới đây gom thông báo theo tên cảnh báo, service và cluster, gửi mức `page` tới đội trực, đồng thời ức chế cảnh báo warning về pod khi đã có cảnh báo checkout không khả dụng ở cùng service và cluster:

```yaml
route:
  receiver: platform-ticket
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: checkout-primary-oncall

inhibit_rules:
  - source_matchers:
      - alertname="CheckoutUnavailable"
      - severity="page"
    target_matchers:
      - alertname="CheckoutPodUnhealthy"
      - severity="warning"
    equal: [service, cluster]
```

Đây là cấu hình minh họa: receiver phải tồn tại trong cấu hình thực tế, các alert phải mang đúng label và cú pháp cần tương thích với phiên bản Alertmanager đang dùng. `group_wait` cho phép một khoảng ngắn để các alert liên quan xuất hiện trước khi gửi nhóm đầu tiên; `group_interval` điều khiển thời điểm gửi cập nhật cho nhóm; `repeat_interval` điều khiển thời gian nhắc lại khi nhóm vẫn còn firing.

## 5. Định tuyến cảnh báo tới đội trực

Định tuyến (routing) quyết định thông báo được gửi tới đâu dựa trên metadata của alert. Tối thiểu nên có các label nhất quán như `service`, `team`, `environment`, `cluster` và `severity`. Từ đó có thể định tuyến theo đội sở hữu dịch vụ, môi trường production, mức độ ảnh hưởng hoặc khu vực triển khai.

Một chính sách đơn giản có thể chia thành ba mức:

| Mức | Khi nào dùng | Kênh xử lý thường phù hợp |
| --- | --- | --- |
| `page` / critical | Tác động người dùng lớn, vi phạm SLO nhanh hoặc cần con người can thiệp ngay | Pager hoặc cuộc gọi tới người trực chính; có người trực dự phòng và quy tắc chuyển cấp |
| `warning` | Có suy giảm hoặc nguy cơ cần điều tra sớm nhưng chưa cần đánh thức người trực | Chat của đội, ticket có thời hạn xử lý hoặc hàng đợi vận hành |
| `info` | Thay đổi trạng thái hữu ích để tham khảo, không yêu cầu hành động ngay | Dashboard, log sự kiện hoặc kênh thông tin ít gây gián đoạn |

Tên mức chỉ là quy ước; điều quan trọng là định nghĩa rõ mỗi mức yêu cầu phản ứng trong bao lâu. Severity mô tả mức độ nghiêm trọng của tình trạng. Priority thường mô tả thứ tự xử lý công việc. Hai khái niệm có liên quan nhưng không nên dùng thay thế tùy tiện.

Mỗi route cần có chủ sở hữu và đường dự phòng. Nếu người trực chính không xác nhận trong thời hạn quy định, thông báo cần được chuyển tới người trực tiếp theo hoặc đội chịu trách nhiệm. Cần xác định cách xác nhận đã nhận, cách chuyển cấp, điều kiện kết thúc cảnh báo và ai chịu trách nhiệm khi service chưa có đội sở hữu rõ ràng. Cảnh báo production và cảnh báo môi trường thử nghiệm cũng nên có chính sách khác nhau để tránh page nhầm.

## 6. Gắn cảnh báo với runbook có thể thực hiện

Runbook là hướng dẫn xử lý một loại cảnh báo hoặc sự cố. Nó giúp người trực bắt đầu điều tra có hệ thống, kể cả khi họ không phải người xây dựng dịch vụ. Một cảnh báo hữu ích nên liên kết tới runbook đúng với service và tình huống.

Thông báo nên có các thông tin sau:

- Tên cảnh báo và mô tả ngắn về điều kiện đã kích hoạt.
- Service, môi trường, cluster hoặc vùng bị ảnh hưởng.
- Mức độ, thời điểm bắt đầu, giá trị hiện tại và ngưỡng so sánh.
- Ước lượng tác động tới người dùng hoặc SLO liên quan, nếu có dữ liệu.
- Liên kết tới dashboard, truy vấn logs/traces và runbook.
- Đội sở hữu, kênh liên hệ và thông tin cần thiết để chuyển cấp.

Runbook nên nêu cách xác nhận tác động, dashboard hoặc truy vấn cần mở, các nguyên nhân thường gặp, bước giảm thiểu an toàn, điều kiện cần chuyển cấp và cách xác minh phục hồi. Ví dụ, với lỗi checkout tăng, người trực có thể kiểm tra tỷ lệ lỗi theo phiên bản triển khai, tình trạng cổng thanh toán phụ thuộc và thay đổi gần đây; nếu có bằng chứng lỗi bắt đầu ngay sau một lần phát hành, runbook có thể hướng dẫn cách phối hợp rollback theo quy trình đã được phê duyệt. Mọi thao tác có rủi ro cần nêu điều kiện và người có thẩm quyền thực hiện.

Runbook phải được kiểm tra định kỳ cùng với rule. Một liên kết còn tồn tại nhưng trỏ tới trang lỗi thời hoặc hướng dẫn thao tác không còn đúng vẫn làm chậm xử lý sự cố.

## 7. Kiểm thử toàn bộ đường truyền cảnh báo

Một rule chuyển sang firing chưa chứng minh rằng cảnh báo đã tới người trực. Cần kiểm thử toàn bộ đường đi từ tín hiệu đến hành động:

1. **Kiểm thử điều kiện:** dùng dữ liệu mẫu hoặc dữ liệu lịch sử để xác nhận rule kích hoạt đúng khi có sự cố, không kích hoạt với nhiễu ngắn hoặc traffic không đủ.
2. **Kiểm tra cấu hình:** xác nhận rule, label, route, receiver và inhibition hợp lệ; kiểm tra các nhánh route mặc định và nhánh dự phòng.
3. **Phát cảnh báo thử có kiểm soát:** tạo một alert thử trong môi trường phù hợp để xác nhận thông báo được gửi tới đúng kênh và đúng đội.
4. **Kiểm tra nội dung:** mở các liên kết dashboard và runbook, xác nhận service, mức độ, giá trị và hướng dẫn hiển thị chính xác.
5. **Kiểm tra grouping và inhibition:** tạo nhiều alert liên quan để xác nhận chúng được gom như dự kiến; xác nhận cảnh báo phụ thuộc bị ức chế đúng phạm vi và alert độc lập vẫn được gửi.
6. **Kiểm tra xác nhận và chuyển cấp:** mô phỏng không có người nhận xác nhận, kiểm tra thông báo có chuyển tới người dự phòng theo chính sách.
7. **Kiểm tra hồi phục:** làm cho điều kiện hết đúng và xác nhận trạng thái resolved được gửi hoặc ghi nhận đúng, không để cảnh báo treo.

Với Prometheus, có thể dùng `promtool check rules` để kiểm tra rule và `promtool test rules` để kiểm thử rule bằng chuỗi dữ liệu mẫu. Với Alertmanager, dùng công cụ kiểm tra cấu hình tương ứng phiên bản và thử route trong môi trường an toàn. Ngoài kiểm thử tự động, cần định kỳ diễn tập việc nhận page, mở runbook, xác nhận và chuyển cấp. Kiểm thử nên bao gồm cả trường hợp receiver hoặc tích hợp gửi tin gặp lỗi để biết đường dự phòng có hoạt động không.

## 8. Đo chất lượng và cải tiến cảnh báo

Sau khi triển khai, hãy đánh giá chất lượng bằng kết quả vận hành chứ không chỉ bằng số lượng rule. Một số chỉ số hữu ích gồm:

- **Thời gian phát hiện (MTTD):** từ lúc sự cố bắt đầu tới lúc cảnh báo có thể hành động được phát ra.
- **Thời gian xác nhận và giảm thiểu:** người trực mất bao lâu để nhận cảnh báo và khôi phục dịch vụ.
- **Tỷ lệ cảnh báo có hành động:** bao nhiêu cảnh báo thực sự dẫn tới điều tra, giảm thiểu hoặc quyết định vận hành.
- **Tỷ lệ cảnh báo sai hoặc không cần hành động:** giúp tìm ngưỡng quá nhạy, cửa sổ quá ngắn hoặc rule không gắn với tác động.
- **Số page theo ca trực và số lần lặp:** giúp nhận ra grouping, deduplication hoặc repeat interval chưa hợp lý.
- **Khả năng phát hiện vi phạm SLO:** cảnh báo có báo đủ sớm khi ngân sách lỗi bị tiêu thụ nhanh không.

Khi một cảnh báo bị bỏ qua nhiều lần, hãy xem lại điều kiện, mức độ, nội dung và route. Khi có sự cố mà không có cảnh báo, hãy tìm SLI còn thiếu hoặc ngưỡng phát hiện quá muộn. Sau mỗi sự cố lớn, cập nhật rule và runbook từ bằng chứng thực tế. Mọi thay đổi ngưỡng hoặc inhibition nên được kiểm thử lại vì chúng có thể làm thay đổi thời điểm phát hiện hoặc người nhận.

## 9. Ví dụ tổng hợp: cảnh báo tỷ lệ lỗi checkout

Giả sử checkout có SLO yêu cầu tỷ lệ yêu cầu thanh toán thành công đạt 99,9% trong 30 ngày. Đội vận hành thiết kế cảnh báo theo luồng sau:

1. Theo dõi tỷ lệ phản hồi 5xx và độ trễ của yêu cầu checkout như tín hiệu triệu chứng; theo dõi thêm hàng đợi, connection pool và trạng thái cổng thanh toán để hỗ trợ chẩn đoán.
2. Tạo page khi tỷ lệ lỗi vượt ngưỡng đã hiệu chỉnh theo SLO trong một cửa sổ đủ dài và có lưu lượng tối thiểu. Tạo warning riêng khi hàng đợi hoặc tài nguyên tăng nhưng người dùng chưa bị ảnh hưởng đáng kể.
3. Gom các alert theo tên cảnh báo, service và cluster để một sự cố trên nhiều pod không tạo ra nhiều page riêng.
4. Khi `CheckoutUnavailable` ở mức page đang firing, ức chế các warning `CheckoutPodUnhealthy` cùng service và cluster để đội trực tập trung vào sự cố chính.
5. Định tuyến page tới người trực checkout, warning tới kênh vận hành của đội và dùng người trực dự phòng nếu không có xác nhận.
6. Đính kèm dashboard tỷ lệ lỗi, thông tin phiên bản triển khai và runbook. Người trực xác nhận tác động, kiểm tra thay đổi gần đây và dependency, thực hiện biện pháp giảm thiểu phù hợp, rồi theo dõi tỷ lệ lỗi và ngân sách SLO để xác nhận dịch vụ đã phục hồi.
7. Kiểm thử bằng alert thử: xác nhận page tới đúng người, grouping và inhibition đúng phạm vi, liên kết runbook hoạt động, có chuyển cấp và thông báo resolved khi điều kiện được khôi phục.

Ví dụ này cho thấy chiến lược cảnh báo là một chuỗi quyết định liên kết với nhau. Một ngưỡng đúng vẫn không đủ nếu cảnh báo không có chủ sở hữu; một route đúng vẫn không đủ nếu thông báo thiếu hướng xử lý; grouping tốt vẫn nguy hiểm nếu inhibition che mất một tác động độc lập. Chất lượng đến từ việc thiết kế, vận hành và kiểm thử cả chuỗi dựa trên sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng.

## 10. Nguyên tắc cần ghi nhớ

- Bắt đầu từ hành trình người dùng, SLI và SLO; dùng tín hiệu hạ tầng để giải thích hoặc cảnh báo sớm có căn cứ.
- Chỉ page khi cần phản ứng của con người trong thời gian ngắn; đặt warning và ticket cho vấn đề có thể xử lý theo nhịp khác.
- Kết hợp ngưỡng, cửa sổ đánh giá, thời gian duy trì và lưu lượng tối thiểu; hiệu chỉnh bằng dữ liệu thật.
- Dùng deduplication, grouping, inhibition và silence đúng mục đích, với phạm vi rõ ràng.
- Mọi cảnh báo cần có chủ sở hữu, route dự phòng, thông tin tác động và runbook có thể thực hiện.
- Kiểm thử từ lúc rule firing tới khi người trực nhận, xác nhận, xử lý và thấy trạng thái resolved.
- Định kỳ xem lại cảnh báo bị bỏ qua, sự cố bị phát hiện muộn và thay đổi SLO để giữ hệ thống cảnh báo hữu ích.
