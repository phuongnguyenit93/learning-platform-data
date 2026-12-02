# Xác minh phục hồi bằng dữ liệu và kết quả người dùng

Một thay đổi đã triển khai thành công, một tiến trình đã khởi động lại hoặc một monitor đã trở về OK đều là thông tin cần thiết. Chúng chưa đủ để khẳng định người dùng đã sử dụng được dịch vụ như mong đợi.

Xác minh phục hồi là quá trình đối chiếu hành vi sau can thiệp với các tiêu chí đã xác định: yêu cầu được xử lý, tác vụ nghiệp vụ hoàn tất, nhóm người dùng chịu ảnh hưởng có thể tiếp tục công việc và ảnh hưởng còn lại đã được hiểu rõ.

Trong Datadog, có thể kết hợp metrics, logs, APM traces, RUM, Synthetic Monitoring và thông tin incident để làm việc này. Bài học sử dụng một tình huống giả định: hệ thống checkout đã giảm lỗi API sau can thiệp, nhưng đơn hàng cũ còn chờ xử lý trong hàng đợi. Các số liệu và ngưỡng dưới đây là ví dụ học tập, không phải giá trị mặc định của Datadog.

## 1. Định nghĩa phục hồi theo điều người dùng cần đạt được

Bắt đầu từ câu hỏi: “Người dùng cần hoàn tất điều gì mà sự cố đã ngăn cản?”

Với hệ thống checkout, kết quả có thể là:

```text
Người dùng gửi yêu cầu đặt hàng
→ hệ thống chấp nhận yêu cầu hợp lệ
→ đơn được xử lý trong thời gian cam kết
→ người dùng nhìn thấy kết quả đúng
→ không tạo thêm đơn hoặc giao dịch ngoài ý muốn
```

CPU giảm hoặc HTTP 200 trở lại chỉ mô tả một phần chuỗi. Nếu API trả 200 nhưng đơn hàng vẫn bị kẹt, kết quả người dùng chưa được xác minh.

Một cách chia câu hỏi:

| Lớp xác minh | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Hệ thống nhận yêu cầu | Người dùng có tiếp cận và gửi được tác vụ? | Traffic, lỗi kết nối, kiểm thử từ bên ngoài |
| Hệ thống xử lý | Yêu cầu có được xử lý đúng và đủ nhanh? | Error rate, latency, trace, dependency |
| Kết quả nghiệp vụ | Tác vụ có đạt trạng thái cuối mong đợi? | Số đơn hoàn tất, thời gian hoàn tất, dữ liệu đối chiếu |
| Trải nghiệm người dùng | Người dùng có thấy và dùng được kết quả? | RUM, hành trình kiểm thử, xác nhận phù hợp từ người dùng |
| Ảnh hưởng còn lại | Công việc cũ, dữ liệu sai hoặc tác dụng phụ đã xử lý đến đâu? | Backlog, đối soát, tác vụ khắc phục |

Không phải dịch vụ nào cũng có đủ mọi nguồn. Khi thiếu, ghi rõ chưa xác minh được phần nào và nguồn thay thế nào được dùng.

## 2. Phân biệt giảm tác động, phục hồi và xử lý dứt điểm

Một hành động có thể giảm tác động mà chưa phục hồi toàn bộ. Ví dụ:

- Chuyển traffic khỏi một region giúp người dùng mới đặt hàng được.
- Đơn đã vào hàng đợi ở region cũ vẫn chưa hoàn tất.
- Hệ thống đã ổn định về tải nhưng nhóm người dùng cũ còn bị ảnh hưởng.
- Bản sửa lâu dài và việc phòng ngừa tái diễn vẫn cần thực hiện sau đó.

Trong ghi chú vận hành, nên mô tả trạng thái quan sát được:

> Yêu cầu mới ở region-a đã trở về mức lỗi gần baseline. Đơn tồn đọng từ cửa sổ sự cố vẫn đang xử lý; chưa xác nhận kết thúc ảnh hưởng đối với nhóm này.

Câu này rõ hơn “đã fix” vì nó cho biết phạm vi đã và chưa đạt.

Datadog có các trạng thái mặc định Active, Stable và Resolved. Theo định nghĩa mặc định, Stable là không còn ảnh hưởng tới người khác nhưng điều tra chưa hoàn tất; Resolved là không còn ảnh hưởng và điều tra hoàn tất. Completed có thể được thêm cho trạng thái mọi remediation đã hoàn tất; tổ chức có thể tùy chỉnh mô tả. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/).

Vì vậy, không dùng Stable như một cách nói chung cho “đỡ hơn nhưng người dùng vẫn bị ảnh hưởng” nếu đội đang áp dụng định nghĩa mặc định. Đánh giá theo trạng thái và quy trình thực tế của tổ chức, cùng bằng chứng về ảnh hưởng.

## 3. Xác định tiêu chí trước khi đọc kết quả sau can thiệp

Nếu chỉ chọn tiêu chí sau khi thấy một biểu đồ đẹp, đội dễ kết luận theo điều thuận lợi cho giả thuyết của mình.

Một bộ tiêu chí phục hồi nên gồm:

1. Phạm vi cần đạt: service, môi trường, region, hành trình, cohort.
2. Chỉ số kết quả và định nghĩa đếm.
3. Ngưỡng hoặc phạm vi kỳ vọng.
4. Cửa sổ và lượng dữ liệu cần quan sát.
5. Nguồn xác nhận độc lập hoặc bổ sung.
6. Điều kiện ảnh hưởng còn lại được coi là đã xử lý.
7. Điều kiện phải tiếp tục ứng phó hoặc mở lại điều tra.

Ví dụ học tập:

| Tiêu chí | Điều kiện minh họa | Lý do |
| --- | --- | --- |
| Yêu cầu mới | Error rate không quá 0,3% trong phạm vi đã chọn | So với baseline khoảng 0,2% |
| Độ trễ | p95 tạo đơn không quá 800 ms | Phản ánh thời gian chờ người dùng |
| Lượng traffic | Có lượng yêu cầu đủ đại diện, cơ cấu không đổi bất thường | Tránh kết luận khi gần như không có người dùng |
| Kết quả đơn mới | Tác vụ hợp lệ hoàn tất trong thời gian đã thỏa thuận | Kiểm tra kết quả sau lớp API |
| Đơn cũ | Không còn đơn bị giữ quá thời gian cần xử lý trong nhóm ảnh hưởng | Phân biệt phục hồi mới với tồn đọng |
| Trải nghiệm | Hành trình phù hợp chạy thành công và có dữ liệu người dùng thật để đối chiếu | Kiểm tra từ phía sử dụng |
| Độ ổn định | Duy trì qua nhiều cửa sổ phù hợp cơ chế lỗi | Tránh kết luận từ một điểm |

Các số 0,3% và 800 ms không thay thế SLO hay tiêu chuẩn của một sản phẩm thật. Chọn tiêu chí từ yêu cầu dịch vụ, baseline, tác động và runbook đã được đội thống nhất.

Nếu cơ chế lỗi chỉ xuất hiện khi cache hết hạn sau 20 phút, quan sát hai phút chưa đủ. Nếu tác vụ mất tối đa ba phút để hoàn tất, cohort bắt đầu cách đây 30 giây chưa đủ trưởng thành để đánh giá tỷ lệ hoàn tất.

## 4. Chốt phạm vi trước và sau can thiệp

So sánh có ý nghĩa cần giữ cùng định nghĩa:

```text
Service: checkout-api
Môi trường: prod
Region: region-a
Hành trình: đặt hàng
Thao tác API: POST /orders
Cửa sổ trước can thiệp: có baseline và triệu chứng
Mốc can thiệp: thời điểm hoàn tất áp dụng đã được xác nhận
Cửa sổ sau: đủ thời gian dữ liệu về và tác vụ hoàn tất
```

Đây là ngữ cảnh ví dụ. Tên tag hoặc trường endpoint phải dùng theo schema thực tế của hệ thống.

Các sai lệch thường gặp:

| Trước can thiệp | Sau can thiệp | Vì sao khó kết luận |
| --- | --- | --- |
| Riêng endpoint tạo đơn | Toàn service | Lỗi endpoint có thể bị pha loãng |
| Region bị ảnh hưởng | Mọi region | Lưu lượng khỏe che khuất nhóm lỗi |
| Traffic người dùng thật | Chủ yếu traffic kiểm thử | Cơ cấu công việc khác nhau |
| Version cũ có tải cao | Version mới gần như không có tải | Mẫu sau chưa đại diện |
| Cùng một cohort đủ thời gian | Cohort mới chưa đến hạn hoàn tất | Nhầm tác vụ đang chạy với thất bại |
| Error rate dựa trên request | Số log error | Khác đơn vị đếm |

Nếu cần đổi phạm vi, nêu rõ và không gọi đó là phép so sánh trực tiếp. Ví dụ, khi chuyển traffic sang region khác, cần xác minh cả region nhận tải và nhóm người dùng bị chuyển.

## 5. Xác minh dữ liệu đang sống và đúng nghĩa

Trước khi đọc “không còn lỗi”, kiểm tra xem nguồn dữ liệu còn hoạt động không.

Một kiểm tra tối thiểu:

- Có dữ liệu mới sau thời điểm can thiệp.
- Agent hoặc nguồn telemetry không ngừng gửi.
- Bộ lọc vẫn khớp tên service, env và version thực tế.
- Có mẫu số hoặc lượng hoạt động để đánh giá.
- Không có thay đổi instrumentation làm đổi nghĩa chỉ số.
- Khoảng thời gian đang xem không bị trượt khỏi mốc cần kiểm tra.

Nếu error count về 0 nhưng request count cũng về 0, có thể người dùng không đến được ứng dụng. Nếu RUM không còn báo lỗi nhưng SDK không được tải trên bản frontend mới, biểu đồ đó chưa chứng minh cải thiện.

Nếu đổi tên service hoặc metric trong lúc triển khai, cần theo dõi cả đường định danh cũ và mới theo ánh xạ đã xác nhận. Dữ liệu biến mất khỏi query cũ không tự chứng minh service đã khỏe.

Đối với dữ liệu đến trễ, đợi đủ thời gian để cửa sổ được quan sát có ý nghĩa. Không so một bucket đã đầy ở giai đoạn trước với bucket mới có một phần dữ liệu ở giai đoạn sau mà không ghi giới hạn.

Tách hai phát biểu:

```text
Không quan sát thấy lỗi trong dữ liệu hiện có.
Đã có đủ dữ liệu đại diện để đạt tiêu chí phục hồi.
```

Phát biểu thứ hai đòi hỏi nhiều bằng chứng hơn.

## 6. Đọc monitor recovery theo cấu hình thực tế

Monitor đánh giá một truy vấn theo cửa sổ, phép tổng hợp và điều kiện đã cấu hình. Recovery threshold có thể khác alert threshold; nếu không đặt recovery threshold, monitor phục hồi khi điều kiện cảnh báo không còn thỏa. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/), [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Khi monitor trở về OK, hỏi:

1. Group nào đã phục hồi?
2. Query đang đo kết quả nào?
3. Cửa sổ đánh giá chứa dữ liệu trước hay sau can thiệp?
4. Có còn traffic đủ để diễn giải không?
5. Cách xử lý missing data có ảnh hưởng đến trạng thái không?
6. Monitor có bao phủ phần nghiệp vụ còn tồn đọng không?

Datadog phân biệt tình huống group không còn active entity để đánh giá với metric không có dữ liệu; hành vi còn phụ thuộc thiết lập missing data và monitor type. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Từ đó, một trạng thái recovery cần được đọc cùng dữ liệu nguồn. Mute hoặc downtime thay đổi luồng thông báo theo cấu hình; việc không nhận thêm thông báo không phải phép đo phục hồi.

Cũng có thể dữ liệu mới đã tốt lên nhưng monitor chưa hồi phục vì cửa sổ vẫn chứa giai đoạn xấu. Khi đó, ghi rõ “dữ liệu sau can thiệp cải thiện; monitor đang tiếp tục đánh giá”, thay vì thay ngưỡng chỉ để trạng thái đổi màu.

## 7. Xác minh bằng metrics với mẫu số rõ ràng

Các nhóm chỉ số thường cần đặt cạnh nhau:

| Nhóm | Ví dụ | Vai trò |
| --- | --- | --- |
| Khối lượng | Request, tác vụ hợp lệ, đơn bắt đầu | Xác định hoạt động thực tế |
| Lỗi | Request thất bại, timeout | Đo phần xử lý không đạt |
| Độ trễ | p50, p95, p99 phù hợp | Đo thời gian chờ |
| Tài nguyên | CPU, memory, connection pool | Xem khả năng duy trì tải |
| Dependency | Lỗi và độ trễ DB hoặc API ngoài | Xác minh điểm nghẽn |
| Kết quả nghiệp vụ | Đơn hoàn tất, độ tuổi backlog | Kiểm tra tác vụ cuối |

Công thức đơn giản:

```text
Tỷ lệ lỗi = request lỗi / tổng request × 100%
```

Giả sử có ba cửa sổ cùng độ dài:

| Giai đoạn | Request | Request lỗi | Tỷ lệ lỗi | p95 |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 6.000 | 12 | 0,20% | 450 ms |
| Sự cố | 6.300 | 315 | 5,00% | 4.600 ms |
| Sau can thiệp | 6.100 | 11 | Khoảng 0,18% | 510 ms |

Số liệu minh họa hỗ trợ kết luận rằng đường request mới đã cải thiện, với lượng yêu cầu gần baseline. Nó chưa nói gì về đơn đã bị kẹt trong thời gian sự cố.

Khi gộp nhiều nhóm, cộng tử số và mẫu số rồi tính tỷ lệ. Không lấy trung bình các tỷ lệ có mẫu số khác nhau. Không lấy trung bình p95 của các nhóm để tạo p95 tổng thể; dùng nguồn phân bố thích hợp của phạm vi cần đo.

Nếu số request sau can thiệp chỉ còn 100 thay vì khoảng 6.000, cần kiểm tra liệu người dùng đã rời bỏ, traffic bị chuyển hoặc một tuyến truy cập còn hỏng hay không.

## 8. Kiểm tra nhóm người dùng từng bị ảnh hưởng

Phục hồi tổng thể có thể che khuất ảnh hưởng cục bộ. Chọn các chiều phân nhóm có ý nghĩa với sự cố:

- Region hoặc availability zone.
- Version frontend, backend hoặc ứng dụng di động.
- Trình duyệt, hệ điều hành hay thiết bị.
- Nhóm tenant hoặc loại khách hàng phù hợp chính sách dữ liệu.
- Phương thức thanh toán.
- Đường xử lý có feature flag.
- Người dùng đã có tác vụ trong cửa sổ sự cố và người dùng bắt đầu sau đó.

Ví dụ giả định:

| Nhóm | Sau can thiệp | Đánh giá |
| --- | --- | --- |
| Đơn mới ở region-a | Lỗi gần baseline | Đường mới có dấu hiệu phục hồi |
| Đơn cũ ở region-a | Một phần còn pending quá lâu | Nhóm này còn ảnh hưởng |
| Region-b nhận traffic chuyển sang | Latency vẫn tốt dưới tải mới | Cần tiếp tục theo dõi năng lực |
| Trình duyệt cũ | Chưa có đủ session trong mẫu | Chưa đủ cơ sở kết luận cho nhóm |

Không cần phân nhóm theo mọi thuộc tính. Ưu tiên chiều giải thích được phạm vi ảnh hưởng đã biết và cơ chế lỗi. Một bảng có quá nhiều nhóm nhỏ có thể tạo nhiễu và khiến kết luận dựa trên vài quan sát.

Nếu một nhóm quan trọng có lưu lượng thấp, kết hợp kiểm thử có mục tiêu và xác nhận từ nguồn phù hợp. Ghi giới hạn của từng nguồn thay vì gộp chúng thành một tỷ lệ giả.

## 9. Xác minh kết quả nghiệp vụ thay vì chỉ phản hồi API

HTTP 200 có thể chỉ có nghĩa yêu cầu đã được chấp nhận. Với xử lý bất đồng bộ, kết quả cuối đến sau.

Định nghĩa rõ đơn vị đo:

```text
Tác vụ bắt đầu:
Một yêu cầu hợp lệ được chấp nhận, đã loại trừ retry trùng theo định nghĩa hệ thống.

Tác vụ thành công:
Tác vụ đạt trạng thái cuối đúng trong thời gian yêu cầu.

Tác vụ chưa kết thúc:
Đang trong thời gian xử lý hợp lệ.

Tác vụ quá hạn:
Chưa đạt trạng thái cuối khi đã vượt thời gian cho phép.
```

Một tỷ lệ có thể dùng:

```text
Tỷ lệ hoàn tất đúng hạn
= số tác vụ đủ điều kiện đạt trạng thái đúng trong hạn
  / tổng tác vụ đủ điều kiện đã có đủ thời gian theo dõi
```

“Đủ điều kiện” phải được định nghĩa cụ thể. Một quyết định từ chối hợp lệ theo nghiệp vụ có thể là kết quả xử lý đúng, khác với lỗi kỹ thuật. Không tự loại mọi kết quả không thuận lợi khỏi mẫu số chỉ để tỷ lệ tăng.

Với checkout, cần phân biệt:

- Người dùng nhấn nút đặt hàng.
- Request tạo đơn được nhận.
- Đơn được lưu.
- Thanh toán hoặc giữ hàng hoàn tất theo thiết kế.
- Người dùng nhận và nhìn thấy kết quả.

Chọn điểm thành công phù hợp sản phẩm và cam kết. Việc đếm click không thể thay thế việc xác nhận đơn hoàn tất.

Nếu dùng custom metric, đặt tên, đơn vị và tag theo quy ước của đội. Không thêm order ID hoặc user ID làm tag metric chỉ để theo từng tác vụ; chi tiết định danh có thể được giữ ở nguồn sự kiện hoặc log thích hợp.

## 10. Đợi cohort đủ thời gian để đánh giá

Giả sử yêu cầu nghiệp vụ là hoàn tất tác vụ trong ba phút. Lúc 10:12, các tác vụ bắt đầu từ 10:11:30 chưa có đủ thời gian để đánh giá theo tiêu chí ba phút.

Nếu coi tất cả tác vụ chưa hoàn tất là lỗi ngay, tỷ lệ thành công sau phục hồi có thể bị đánh giá thấp một cách sai lệch.

Nên chia:

| Cohort theo thời điểm bắt đầu | Trạng thái lúc quan sát | Cách diễn giải |
| --- | --- | --- |
| Đã quá ba phút | Có thể đánh giá đúng hạn hay quá hạn | Dùng cho tiêu chí ba phút |
| Chưa đủ ba phút | Một số còn đang chạy hợp lệ | Chưa kết luận thất bại do quá hạn |
| Từ cửa sổ sự cố | Có thể có backlog riêng | Theo dõi ảnh hưởng tồn đọng |
| Bắt đầu sau can thiệp | Phản ánh đường xử lý mới | Đánh giá khi cohort đủ trưởng thành |

Giữ cùng định nghĩa cho baseline, sự cố và sau can thiệp. Nếu baseline đếm theo lúc hoàn tất còn sau can thiệp đếm theo lúc bắt đầu, hai tỷ lệ có thể không so trực tiếp được.

Đối với tác vụ dài, không nhất thiết chờ mọi công việc dài nhất mới có nhận định ban đầu. Có thể dùng tín hiệu tiến độ đã được hiểu rõ, nhưng phải ghi đó là bằng chứng trung gian và chưa thay thế xác nhận kết quả cuối.

## 11. Dùng RUM để đối chiếu trải nghiệm thực tế

RUM giúp nhìn từ phía trình duyệt hoặc ứng dụng người dùng. Khi có nguồn này, chọn các tín hiệu gắn với hành trình đã bị ảnh hưởng:

- Lỗi tại bước gửi hoặc hiển thị kết quả.
- Thời gian chờ ở trang hoặc thao tác liên quan.
- Tỷ lệ đi tiếp giữa các bước của hành trình.
- Nhóm trình duyệt, thiết bị hoặc phiên bản gặp vấn đề.
- Mẫu session có hành vi phù hợp triệu chứng.

Datadog hỗ trợ phân tích funnel để xem conversion và drop-off giữa các bước, cùng dữ liệu hiệu năng và hành vi liên quan. [RUM Explorer Visualize](https://docs.datadoghq.com/real_user_monitoring/explorer/visualize/).

Ví dụ hành trình đặt hàng:

```text
Mở checkout
→ nhập thông tin hợp lệ
→ gửi đơn
→ nhận kết quả
→ mở được chi tiết đơn
```

Nếu người dùng vào checkout nhưng không thể bấm gửi, backend có thể thấy ít request và ít lỗi. RUM hoặc kiểm thử hành trình có thể cho thấy phần ảnh hưởng mà API metric chưa bao phủ.

Tuy nhiên, funnel tốt lên chưa tự xác nhận dữ liệu nghiệp vụ đúng. Trang “đặt hàng thành công” có thể hiển thị trong khi tác vụ nền chưa hoàn tất. Kết hợp kết quả phía người dùng với trạng thái tác vụ có thẩm quyền.

Các frustration signals như rage click, error click và dead click là những gợi ý về điểm người dùng bị cản trở. Chúng không trực tiếp đếm số tác vụ nghiệp vụ thất bại. [RUM Usage Dashboard](https://docs.datadoghq.com/real_user_monitoring/platform/dashboards/usage/).

Khi đọc RUM, ghi rõ phạm vi quan sát. Browser RUM có cấu hình `sessionSampleRate`; phần Session Replay có tỷ lệ lấy mẫu áp dụng trên số session đã được thu thập. Vì vậy, số replay hoặc session tìm thấy không mặc nhiên bằng tổng người dùng thực tế. [Browser RUM và Session Replay sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Nếu phiên bản mới thay đổi sampling hoặc tracking, kiểm tra tính so sánh trước/sau. Không thấy replay lỗi trong một mẫu nhỏ chưa đủ để tuyên bố không còn người dùng bị ảnh hưởng.

## 12. Dùng Synthetics để kiểm tra hành trình có mục tiêu

Synthetic Monitoring kiểm tra một kịch bản đã định nghĩa. Nó bổ sung nguồn chủ động khi traffic thật ít hoặc cần xác minh một tuyến truy cập cụ thể.

Với browser test, assertions dùng để xác nhận trạng thái mong đợi trong hành trình; Datadog yêu cầu kết thúc browser test bằng một assertion. Có thể kiểm tra nội dung hoặc sự hiện diện của phần tử phù hợp. [Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/).

Một hành trình kiểm thử phục hồi có thể là:

```text
Mở trang với tài khoản thử nghiệm
→ đi tới checkout
→ gửi dữ liệu thử nghiệm hợp lệ
→ xác nhận giao diện báo kết quả đúng
→ kiểm tra tác vụ thử nghiệm đạt trạng thái cuối theo thiết kế
```

Điểm cuối cần có ý nghĩa nghiệp vụ. Chỉ kiểm tra trang chủ tải thành công không bao phủ lỗi ở bước đặt hàng. Chỉ kiểm tra status code 200 chưa xác minh nội dung hoặc kết quả tác vụ.

Khi đọc kết quả browser test, có thể lọc theo trạng thái, loại chạy, location hoặc device và mở chi tiết từng run. [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

Do đó, ghi lại:

| Nội dung | Ví dụ ghi nhận |
| --- | --- |
| Kịch bản | Đặt đơn thử nghiệm hoàn chỉnh |
| Phạm vi | Location và thiết bị tương ứng với nhóm cần xác minh |
| Thời gian | Các run sau lúc áp dụng can thiệp |
| Assertion cuối | Kết quả phù hợp theo thiết kế test |
| Số lần | Số run thực sự đã quan sát, không chỉ trạng thái gần nhất |
| Giới hạn | Chỉ dùng tài khoản, dữ liệu và tuyến của test |

Một run thành công chứng minh kịch bản đó đã chạy thành công ở điều kiện đó. Nó không chứng minh mọi tenant, phương thức thanh toán và trình duyệt đều đã phục hồi.

Chỉ dùng test đã được thiết kế cho môi trường và quyền vận hành tương ứng, với cơ chế dữ liệu thử nghiệm phù hợp. Không tạo giao dịch thật hay xử lý bù hàng loạt chỉ để có một kết quả “passed”.

## 13. Kết hợp RUM, Synthetics và kết quả nghiệp vụ

Ba nguồn này trả lời các câu hỏi khác nhau:

| Nguồn | Điểm mạnh | Điều cần bổ sung |
| --- | --- | --- |
| RUM | Trải nghiệm của session thật được thu thập | Độ bao phủ, sampling và kết quả cuối phía backend |
| Synthetics | Kịch bản chủ động, có điều kiện và assertion rõ | Traffic và cơ cấu người dùng thật |
| Kết quả nghiệp vụ | Trạng thái có ý nghĩa với tác vụ | Trải nghiệm truy cập và khả năng người dùng nhìn thấy kết quả |

Một kết luận cân bằng:

> Các run đặt đơn thử nghiệm sau can thiệp đã thành công ở những location được chọn. RUM cho thấy bước nhận kết quả không còn nhóm lỗi đã quan sát trong mẫu hiện có. Dữ liệu nghiệp vụ của cohort đủ thời gian theo dõi cho thấy tác vụ hoàn tất trong hạn. Nhóm đơn từ cửa sổ sự cố vẫn đang được đối soát riêng.

Một kết luận quá mức:

> Synthetic xanh nên toàn bộ người dùng đã bình thường.

Nếu ba nguồn không thống nhất, xem đó là điều cần điều tra:

- Synthetic dùng tuyến cache trong khi người dùng thật đi tuyến khác.
- Tài khoản test không chịu feature flag như nhóm bị ảnh hưởng.
- RUM chỉ thu được một phần session.
- Hệ thống nghiệp vụ báo hoàn tất nhưng frontend vẫn hiển thị pending.
- Request mới thành công nhưng tác vụ cũ bị giữ ở một trạng thái trung gian.

Không lấy một nguồn thuận lợi để bỏ qua nguồn đang chỉ ra ảnh hưởng còn tiếp diễn.

## 14. Xử lý hàng đợi và công việc tồn đọng như một phạm vi riêng

Trong tình huống của bài, lỗi API giảm lúc 10:12. Hàng đợi vẫn có 48.000 tác vụ. Nhóm người dùng đã gửi đơn trong cửa sổ sự cố chưa nhận kết quả đầy đủ.

Cần theo dõi ít nhất:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Queue depth | Bao nhiêu công việc còn chờ theo định nghĩa của queue |
| Tuổi tác vụ lâu nhất | Có nhóm đang đợi quá lâu không? |
| Tốc độ nhận vào | Công việc mới đang đến nhanh đến đâu? |
| Tốc độ hoàn tất thực | Hệ thống xử lý ra được bao nhiêu công việc hợp lệ? |
| Retry | Có đang tạo thêm tải hoặc vòng lặp? |
| Dead-letter hoặc nhóm lỗi | Công việc nào không thể hoàn tất theo luồng thường? |
| Kết quả cuối | Người dùng có thực sự nhận kết quả đúng không? |

Ước lượng đơn giản cho tổng backlog:

```text
Tốc độ giảm backlog
≈ tốc độ hoàn tất thực − tốc độ công việc mới đến

Thời gian dự kiến để backlog về mức mục tiêu
≈ lượng backlog cần giảm / tốc độ giảm backlog
```

Ví dụ, nếu backlog cần giảm là 48.000 tác vụ, công việc mới đến 120 tác vụ/giây và hệ thống hoàn tất 200 tác vụ/giây:

```text
Tốc độ giảm ước lượng = 200 − 120 = 80 tác vụ/giây
Thời gian ước lượng = 48.000 / 80 = 600 giây ≈ 10 phút
```

Đây là ước lượng dưới giả định tải và năng lực tương đối ổn định, các đơn vị đếm nhất quán và không có nguồn retry bổ sung chưa tính. Nó không bảo đảm mọi tác vụ sẽ hoàn tất sau đúng mười phút.

Queue depth giảm có thể do chuyển sang dead-letter hoặc hết hạn tác vụ. Vì vậy, đối chiếu với số tác vụ hoàn tất và trạng thái người dùng, không chỉ nhìn độ dài queue.

Nếu backlog hết nhưng một số đơn đã rơi vào trạng thái sai, vẫn cần xử lý nhóm đó. Việc bù dữ liệu hoặc phát lại tác vụ phải theo thiết kế idempotency và quy trình được phép của hệ thống để tránh tạo thêm tác dụng phụ.

## 15. Xác minh tính đúng đắn của kết quả sau sự cố

Phục hồi về availability không tự chứng minh dữ liệu đúng. Các cơ chế retry, timeout hoặc thao tác giảm tác động có thể để lại trạng thái cần đối soát.

Với checkout, câu hỏi có thể là:

- Một yêu cầu hợp lệ có tạo đúng số đơn dự kiến không?
- Có thanh toán thành công nhưng đơn chưa được xác nhận không?
- Có đơn hoàn tất nhưng giao diện vẫn hiện lỗi không?
- Có yêu cầu retry tạo tác vụ trùng không?
- Có tác vụ hết hạn nhưng người dùng chưa nhận kết quả rõ ràng không?

Một bảng đối soát theo phạm vi:

| Nhóm tác vụ | Trạng thái sau xử lý | Kết luận |
| --- | --- | --- |
| Hoàn tất đúng trong hạn | Có kết quả nhất quán | Đạt tiêu chí của nhóm |
| Hoàn tất muộn | Kết quả đúng nhưng vượt hạn | Đã có kết quả, vẫn ghi nhận ảnh hưởng đã xảy ra |
| Pending quá hạn | Chưa có kết quả cuối | Còn ảnh hưởng cần xử lý |
| Lỗi cuối có thể khắc phục | Cần quy trình xử lý riêng | Chưa coi là hoàn tất |
| Kết quả mâu thuẫn hoặc trùng | Cần đối soát chuyên biệt | Không chỉ dựa vào API health |

Không nhất thiết mọi loại vấn đề dữ liệu phải được giải quyết bằng cùng một thao tác khôi phục hạ tầng. Phân công theo chủ sở hữu nghiệp vụ và giữ trạng thái rõ ràng cho phần còn lại.

Nếu tác vụ đã hoàn tất muộn, không ghi lại lịch sử như thể nó đã hoàn tất đúng hạn. Phục hồi hiện tại và tác động đã xảy ra là hai thông tin cùng cần được giữ.

## 16. Chọn thời gian quan sát theo cơ chế lỗi

Không có một khoảng “chờ thêm năm phút” đúng cho mọi incident.

Cửa sổ quan sát cần xét:

| Cơ chế liên quan | Điều cần chờ hoặc quan sát |
| --- | --- |
| Monitor cửa sổ dài | Dữ liệu sau can thiệp đủ để đánh giá |
| Cache hoặc token refresh | Điều kiện làm lỗi xuất hiện lại |
| Job theo lịch | Lần chạy có liên quan tiếp theo |
| Tác vụ bất đồng bộ | Cohort đủ thời gian hoàn tất |
| Retry có backoff | Những lần retry chưa diễn ra |
| Chuyển traffic | Region nhận tải duy trì được năng lực |
| Memory tăng dần | Xu hướng khi chạy đủ lâu dưới tải phù hợp |

Với lưu lượng thấp, thời gian trôi qua không thay thế số quan sát. Mười phút không có request chưa tạo bằng chứng rằng đường xử lý đã tốt.

Một minh họa: nếu xác suất lỗi thật giả định là 5% và 20 request độc lập, xác suất không thấy lỗi nào là:

```text
(1 − 0,05)^20 ≈ 35,8%
```

Ví dụ toán học này cho thấy 0 lỗi trong 20 request vẫn có thể xuất hiện dù xác suất lỗi không nhỏ. Nó không phải ước lượng xác suất lỗi thực tế của một service, cũng không đặt ra cỡ mẫu chung cho mọi sự cố.

Khi chưa đủ dữ liệu, ghi:

> Chưa quan sát thấy lỗi trong 20 request sau can thiệp. Mẫu hiện tại còn nhỏ; bổ sung kiểm thử có mục tiêu và tiếp tục theo dõi traffic thật.

Không kéo dài ứng phó vô thời hạn chỉ để chờ một con số tùy ý. Chọn mức bằng chứng phù hợp tác động, nguồn chủ động có sẵn và quy trình quyết định của đội; ghi rõ giới hạn còn lại.

## 17. Giữ SLO và error budget tách khỏi trạng thái hiện tại

SLO xác định mục tiêu cho một SLI trong một khoảng thời gian. Datadog trình bày SLI history và error budget còn lại theo mục tiêu của SLO. Metric-based SLO có thể dùng tỷ lệ good events trên total events; monitor-based SLO dựa trên uptime của monitor. [Service Level Objectives](https://docs.datadoghq.com/service_management/service_level_objectives/).

Từ định nghĩa cửa sổ, có thể suy ra:

- Dịch vụ hiện tại đã tốt lên nhưng SLO của cửa sổ dài vẫn phản ánh giai đoạn sự cố.
- Error budget đã tiêu thụ không tự được xóa vì incident chuyển trạng thái.
- Tỷ lệ của cửa sổ có thể thay đổi khi dữ liệu mới được bổ sung hoặc khi cửa sổ trượt.
- Một SLO tổng thể đạt mục tiêu vẫn có thể che ảnh hưởng ngắn hạn hoặc một nhóm nhỏ.

Không dùng “SLO 30 ngày vẫn xanh” để phủ nhận triệu chứng người dùng đang gặp. Cũng không giữ incident ở trạng thái ảnh hưởng chỉ vì SLO dài hạn chưa trở lại mục tiêu khi đã có bằng chứng hiện tại phù hợp và đã xử lý ảnh hưởng theo tiêu chí.

Hai câu hỏi khác nhau cần ghi riêng:

```text
Hiện tại:
Người dùng còn gặp ảnh hưởng nào và ở phạm vi nào?

Lịch sử cửa sổ SLO:
Sự cố đã làm chất lượng và error budget thay đổi đến đâu?
```

Không sửa ngưỡng, loại dữ liệu hoặc thay đổi cách tính chỉ để đồ thị lịch sử trông phục hồi. Nếu phát hiện sai cấu hình đo lường, xử lý minh bạch theo quy trình của đội và giữ mô tả về ảnh hưởng thực tế.

## 18. Tình huống đầy đủ: phục hồi hai giai đoạn

Giả sử sự cố gây timeout khi đặt hàng và làm tích tụ công việc xử lý nền.

| Thời gian UTC | Quan sát | Ý nghĩa với phục hồi |
| --- | --- | --- |
| 10:00 | Lỗi tạo đơn bắt đầu tăng | Bắt đầu cửa sổ triệu chứng cần xác minh |
| 10:08 | Áp dụng biện pháp giảm tác động | Chưa có kết quả sau hành động |
| 10:12 | API error rate và p95 gần baseline | Đường request mới có dấu hiệu phục hồi |
| 10:12 | Backlog còn 48.000 tác vụ | Nhóm tác vụ cũ còn cần xử lý |
| 10:16 | Kiểm thử hành trình mới thành công | Bằng chứng chủ động cho kịch bản được chọn |
| 10:18 | Cohort đơn mới đủ thời gian đạt tiêu chí | Có bằng chứng kết quả cuối cho đường mới |
| 10:22 | Backlog giảm mạnh theo dữ liệu thực tế | Chưa tự chứng minh mọi đơn cũ có kết quả đúng |
| 10:27 | Đối soát nhóm ảnh hưởng đã đạt điều kiện xác định | Có cơ sở đánh giá kết thúc ảnh hưởng của nhóm |
| 10:30 | Tổng hợp dữ liệu và quyết định theo quy trình incident | Ghi kết luận cùng giới hạn và việc còn lại |

Các mốc chỉ minh họa cách diễn giải. Thời điểm kết thúc ảnh hưởng phải dựa trên bằng chứng thực tế, không tự chọn bằng thời điểm một cuộc họp hoặc một monitor đổi trạng thái.

Ở 10:12, thông báo phù hợp là:

> Dữ liệu request mới đã cải thiện. Đơn từ cửa sổ sự cố vẫn đang được xử lý; đội chưa xác nhận phục hồi cho toàn bộ nhóm ảnh hưởng.

Ở 10:27, nếu có đủ bằng chứng, có thể ghi:

> Nhóm đơn từ cửa sổ sự cố đã được đối soát theo tiêu chí xác định. Tác vụ mới tiếp tục đạt yêu cầu trong cửa sổ quan sát. Không còn ảnh hưởng đang mở trong các phạm vi đã kiểm tra; ghi rõ phần chưa đủ dữ liệu nếu có.

Nếu vẫn còn một nhóm pending quá hạn, giữ nhóm đó trong mô tả ảnh hưởng thay vì gộp vào “vài việc follow-up” mà không nói người dùng còn bị ảnh hưởng.

## 19. Lập bảng bằng chứng phục hồi trong incident

Một bảng ngắn giúp người quyết định đánh giá đủ dữ liệu hay chưa.

| Tiêu chí | Kết quả quan sát | Nguồn | Phạm vi và cửa sổ | Đánh giá |
| --- | --- | --- | --- | --- |
| Lỗi request mới | Khoảng 0,18%, có mẫu số | Graph API | Endpoint và region bị ảnh hưởng | Đạt trong cửa sổ |
| p95 | 510 ms | APM hoặc nguồn latency phù hợp | Cùng phạm vi | Đạt trong cửa sổ |
| Traffic | Gần baseline | Request metric | Cùng khoảng đo | Có hoạt động để đánh giá |
| Hành trình | Các run được chọn thành công | Synthetics | Location và device đã nêu | Đạt cho phạm vi test |
| Người dùng thật | Mẫu RUM phù hợp kết quả cải thiện | RUM | Cohort đủ dữ liệu | Ghi rõ độ bao phủ |
| Đơn mới | Hoàn tất đúng hạn | Nguồn nghiệp vụ | Cohort đủ trưởng thành | Đạt nếu dữ liệu xác nhận |
| Đơn cũ | Đã đối soát theo điều kiện | Nguồn nghiệp vụ và backlog | Nhóm cửa sổ sự cố | Ghi kết quả thực tế |
| Tái diễn | Chưa thấy trong cơ chế/cửa sổ đã chọn | Nhiều nguồn | Sau can thiệp | Nêu giới hạn quan sát |

Không điền “đạt” cho nguồn chưa xem. Nếu nguồn không có, dùng “chưa xác minh” và mô tả bằng chứng thay thế.

Mỗi liên kết nên có time range cố định, bộ lọc và một câu tóm tắt phát hiện. Tránh chỉ đính kèm dashboard tổng hợp mà không cho biết widget hoặc nhóm nào đang hỗ trợ quyết định.

Một trace đại diện có thể giải thích đường thực thi sau sửa, nhưng không thay thế mẫu số của metric hoặc kết quả của toàn bộ cohort.

## 20. Ghi thời điểm kết thúc ảnh hưởng theo bằng chứng

Datadog cho phép ghi customer impact cùng thời điểm bắt đầu và kết thúc trong phần impact của incident; thông tin này được dùng trong incident analytics. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/).

Vì vậy, giữ tách biệt:

- Thời điểm can thiệp được áp dụng.
- Thời điểm dữ liệu request mới đạt tiêu chí.
- Thời điểm nhóm người dùng còn tồn đọng hết ảnh hưởng.
- Thời điểm người phụ trách xác nhận kết luận.
- Thời điểm trạng thái incident được cập nhật.

Một xác nhận hồi cứu có thể đến sau thời điểm ảnh hưởng thực sự kết thúc. Khi đó, ghi rõ nguồn và độ chính xác của mốc được xác định lại.

Mẫu note:

```text
Xác minh phục hồi lúc 10:30 UTC

Phạm vi:
checkout-api / prod / hành trình đặt hàng.
Các region, version và cohort đã kiểm tra được ghi trong bảng bằng chứng.

Yêu cầu mới:
Error rate và latency đạt tiêu chí trong các cửa sổ sau can thiệp.
Có traffic đủ để diễn giải, không có khoảng trống telemetry đã biết
làm thay đổi kết luận trong phạm vi đang xét.

Kết quả người dùng:
Hành trình thử nghiệm được chọn đạt.
Dữ liệu người dùng thật và nguồn nghiệp vụ được đối chiếu theo độ bao phủ.

Ảnh hưởng cũ:
Nêu rõ kết quả backlog, tác vụ quá hạn và đối soát dữ liệu.

Mốc kết thúc ảnh hưởng:
Theo bằng chứng của từng nhóm, kèm phần chưa xác định chính xác.

Còn lại:
Việc phòng ngừa và điều tra chi tiết không bị ghi thành ảnh hưởng đã kết thúc
nếu người dùng thực tế vẫn còn bị cản trở.

Quyết định:
Người phụ trách cập nhật trạng thái theo tiêu chí và quy trình của đội.
```

Đừng dùng mốc monitor recovery làm mốc kết thúc ảnh hưởng một cách tự động khi tác vụ cũ còn bị kẹt. Đồng thời, đừng dùng thời điểm nhập note muộn để vô tình kéo dài ảnh hưởng đã được xác định kết thúc sớm hơn.

## 21. Xác định điều kiện tiếp tục theo dõi hoặc tái ứng phó

Sau khi dữ liệu đạt tiêu chí, đội cần biết dấu hiệu nào yêu cầu hành động tiếp.

Ví dụ điều kiện cho tình huống học tập:

- Tỷ lệ lỗi hoặc độ trễ tăng lại trong cùng nhóm quan trọng.
- Backlog không còn giảm hoặc tuổi tác vụ quá hạn tăng.
- Hành trình đặt hàng thất bại lặp lại từ tuyến đã xác định.
- Dữ liệu nghiệp vụ xuất hiện kết quả mâu thuẫn hoặc trùng.
- Một nhóm người dùng chưa được kiểm tra báo lại cùng triệu chứng.
- Telemetry mất, khiến tiêu chí hiện tại không còn đánh giá được.

Ghi người hoặc nhóm chịu trách nhiệm theo dõi, nguồn cần xem và cách chuyển tiếp theo quy trình. Không cần tạo ra hàng loạt monitor mới giữa ca chỉ để có cảm giác bao phủ đầy đủ.

Nếu tín hiệu tái diễn, kiểm tra có cùng triệu chứng và phạm vi hay không. Một lỗi mới ở nhóm khác cần được mô tả chính xác; việc liên kết hoặc mở lại incident phải theo quy trình của tổ chức.

Một khoảng theo dõi có mục tiêu giúp phân biệt “đã có bằng chứng đủ để chuyển trạng thái” với “không còn cần quan sát hệ thống”.

## 22. Thực hành xác minh trên một tình huống đã biết

Chọn dữ liệu từ môi trường học tập hoặc một sự cố đã được phép phân tích. Không cần tạo tác động thật để làm bài.

### Bước 1: Viết kết quả người dùng

Mô tả tác vụ cần hoàn tất và thời gian kỳ vọng. Phân biệt phản hồi API với kết quả cuối.

### Bước 2: Chọn phạm vi và nhóm ảnh hưởng

Ghi service, môi trường, hành trình, region hoặc version liên quan. Tách nhóm bắt đầu trước và sau can thiệp nếu có xử lý bất đồng bộ.

### Bước 3: Đặt tiêu chí phục hồi

Chọn error rate, latency, lượng hoạt động, kết quả nghiệp vụ và ảnh hưởng tồn đọng. Giải thích vì sao cửa sổ quan sát phù hợp cơ chế lỗi.

### Bước 4: Thu bằng chứng từ nhiều lớp

Dùng graph và APM cho xử lý; log hoặc trace để giải thích chi tiết; RUM hoặc Synthetic test cho phía sử dụng; nguồn nghiệp vụ cho kết quả cuối. Nguồn không có phải được ghi nhận.

### Bước 5: Kiểm tra dữ liệu và mẫu số

Xác nhận dữ liệu mới, traffic, định nghĩa đếm và độ trưởng thành của cohort. Chỉ ra một tình huống “0 lỗi” chưa đủ kết luận.

### Bước 6: Đánh giá từng nhóm

Không dùng tỷ lệ toàn hệ thống để bỏ qua một nhóm còn ảnh hưởng. Với nhóm ít dữ liệu, nêu giới hạn và nguồn bổ sung.

### Bước 7: Viết kết luận

Kết luận cần nói rõ:

```text
Đã phục hồi phần nào?
Bằng chứng nào hỗ trợ?
Nhóm nào còn ảnh hưởng hoặc chưa đủ dữ liệu?
Mốc thời gian nào đã xác định?
Điều kiện nào cần tiếp tục ứng phó?
Việc còn lại thuộc ai theo quy trình?
```

Sản phẩm bài thực hành là bảng tiêu chí, bảng bằng chứng và một note xác minh phục hồi. Một graph xanh đứng riêng chưa thay thế ba phần này.

## 23. Những kết luận cần diễn đạt lại

| Kết luận quá sớm | Cách diễn đạt có căn cứ hơn |
| --- | --- |
| “Rollback xong nên đã phục hồi” | “Rollback đã áp dụng; đang đo request và kết quả sau hành động” |
| “Không còn alert nên không còn lỗi” | “Monitor đã hồi phục theo cấu hình; cần đối chiếu dữ liệu và phạm vi” |
| “CPU bình thường nên người dùng bình thường” | “Tài nguyên đã giảm; kết quả hành trình còn cần xác minh” |
| “HTTP 200 là đơn thành công” | “API đã nhận hoặc xử lý theo định nghĩa; xác minh trạng thái cuối của đơn” |
| “Queue trống nghĩa là mọi tác vụ thành công” | “Queue đã giảm; cần kiểm tra hoàn tất, hết hạn và dead-letter” |
| “Synthetic passed nên mọi khách hàng đã dùng được” | “Kịch bản đã đạt ở điều kiện test; đối chiếu thêm traffic và cohort thật” |
| “Không thấy session lỗi nên không có ảnh hưởng” | “Chưa thấy lỗi trong mẫu RUM hiện có; cần xét sampling và độ bao phủ” |
| “SLO chưa xanh nên service chưa phục hồi” | “SLO còn phản ánh lịch sử; đánh giá trạng thái hiện tại bằng tiêu chí phù hợp” |
| “Tác vụ cũ là follow-up nên có thể bỏ khỏi impact” | “Xác định người dùng còn bị ảnh hưởng hay chỉ còn việc phòng ngừa” |

Xác minh phục hồi đạt mục đích khi đội có thể chỉ ra kết quả người dùng đã trở lại trong phạm vi nào, trên dữ liệu nào và với giới hạn gì. Điều đó giúp quyết định trạng thái incident có căn cứ, đồng thời giữ nguyên thông tin về ảnh hưởng đã xảy ra và phần công việc còn cần hoàn tất.
