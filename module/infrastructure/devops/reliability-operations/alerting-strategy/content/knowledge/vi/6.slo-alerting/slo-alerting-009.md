# Xử lý dịch vụ có lưu lượng thấp hoặc không có yêu cầu

Một API có thể không nhận yêu cầu nào trong vài phút vì khách hàng đang ngủ, một vùng ít người dùng hoặc một chức năng chỉ được gọi theo lịch. Trong trường hợp khác, không có yêu cầu vì gateway đã ngừng chuyển tiếp lưu lượng, DNS lỗi hoặc dịch vụ không còn khả năng phục vụ. Hai tình huống đều có thể làm biểu đồ lưu lượng về 0, nhưng ý nghĩa vận hành hoàn toàn khác nhau.

Với dịch vụ có SLO dựa trên yêu cầu, lưu lượng thấp còn tạo ra một vấn đề đo lường: khi không có yêu cầu, không có mẫu số để tính tỷ lệ thành công. Không thể kết luận dịch vụ đạt 100% chỉ vì không quan sát thấy lỗi. Cũng không thể kết luận dịch vụ hỏng chỉ vì không có traffic. Cần kết hợp nhu cầu dự kiến, tín hiệu sức khỏe độc lập, kiểm tra chủ động và trạng thái của pipeline giám sát.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, bài học này giải thích cách thiết kế cảnh báo cho dịch vụ có ít yêu cầu hoặc không có yêu cầu, sao cho đội trực phân biệt được thời gian yên ắng bình thường, gián đoạn thực sự và mất dữ liệu quan sát.

## 1. Vì sao lưu lượng thấp làm cảnh báo khó hơn?

Nhiều SLI về độ sẵn sàng hoặc chất lượng yêu cầu được tính bằng tỷ lệ:

\[
\text{Tỷ lệ thành công} =
\frac{\text{số yêu cầu tốt}}{\text{tổng số yêu cầu hợp lệ}}
\]

\[
\text{Tỷ lệ lỗi} =
\frac{\text{số yêu cầu lỗi}}{\text{tổng số yêu cầu hợp lệ}}
\]

Khi tổng số yêu cầu bằng 0, phép chia không xác định. Không có dữ liệu để khẳng định yêu cầu thành công hay thất bại. Giá trị 0 ở mẫu số không tương đương với tỷ lệ lỗi 0%; nó có nghĩa là không có quan sát trong cửa sổ đó.

Ngay cả khi có một vài yêu cầu, tỷ lệ cũng biến động mạnh. Nếu một yêu cầu trong một yêu cầu bị lỗi, tỷ lệ lỗi là 100%. Nếu một yêu cầu trong 10.000 yêu cầu bị lỗi, tỷ lệ là 0,01%. Tỷ lệ đầu tiên có thể phản ánh một lỗi thật nhưng chưa đủ chứng minh sự cố diện rộng; tỷ lệ thứ hai có thể che khuất một vấn đề nghiêm trọng nếu lỗi tập trung ở một tenant hoặc chức năng quan trọng.

Vì vậy, với lưu lượng thấp, chỉ dùng tỷ lệ phần trăm có thể tạo cả hai loại sai lầm:

- **Báo giả:** một lỗi đơn lẻ làm tỷ lệ vượt ngưỡng dù tác động rất nhỏ và không lặp lại.
- **Bỏ sót:** tổng lưu lượng lớn che khuất việc một phân vùng, tenant hoặc endpoint quan trọng không còn nhận được yêu cầu.

Thiết kế cảnh báo cần xét số lượng mẫu, mức độ ảnh hưởng, nhu cầu dự kiến và bằng chứng độc lập về khả năng phục vụ.

## 2. Phân biệt bốn trạng thái dễ bị nhầm lẫn

Không có traffic, không có lỗi, không có dữ liệu và dịch vụ không khỏe là những trạng thái khác nhau.

| Trạng thái | Ý nghĩa | Bằng chứng cần xem |
|---|---|---|
| Không có nhu cầu thực tế | Người dùng hoặc hệ thống gọi không phát sinh yêu cầu trong khoảng thời gian đó | Mẫu hình theo giờ, lịch nghiệp vụ, nguồn gọi và tín hiệu sức khỏe độc lập |
| Không có traffic ngoài dự kiến | Dịch vụ thường phải nhận yêu cầu nhưng lưu lượng đột ngột biến mất | Traffic ở gateway, upstream, load balancer, DNS và các vùng khác |
| Không có dữ liệu quan sát | Không có mẫu metric hoặc truy vấn không trả được kết quả | Trạng thái scrape, exporter, ingest, freshness và lỗi truy vấn |
| Dịch vụ không thể phục vụ | Một yêu cầu mới hoặc tác vụ kiểm tra không thể hoàn tất | Synthetic probe, health check, lỗi kết nối, log và kết quả giao dịch |

Một hệ thống có thể đồng thời rơi vào nhiều trạng thái. Ví dụ, dịch vụ không nhận traffic vì gateway lỗi, trong khi metric của ứng dụng vẫn được thu thập bình thường. Hoặc dịch vụ thực sự khỏe nhưng exporter bị mất kết nối, khiến dashboard trống. Hãy xác định rõ câu hỏi mà mỗi tín hiệu trả lời.

### Ma trận phân loại nhanh

| Traffic thực tế | Kiểm tra chủ động | Dữ liệu giám sát | Diễn giải ban đầu |
|---|---|---|---|
| Thấp hoặc bằng 0, phù hợp nhu cầu | Thành công | Có và mới | Có thể là thời gian yên ắng bình thường |
| Bằng 0, trái với nhu cầu dự kiến | Thành công | Có và mới | Kiểm tra upstream, định tuyến hoặc thay đổi nhu cầu |
| Bằng 0 | Thất bại | Có và mới | Có khả năng chức năng hoặc đường truy cập bị gián đoạn |
| Không xác định | Không xác định | Thiếu hoặc truy vấn lỗi | Chưa thể kết luận sức khỏe dịch vụ; điều tra pipeline giám sát |
| Có traffic nhưng không xử lý được | Thất bại hoặc lỗi tăng | Có và mới | Đánh giá tác động, SLO và khả năng cần paging |

Ma trận này là bước định hướng. Một probe thành công không chứng minh mọi tenant, vùng hoặc thao tác đều hoạt động. Cần chọn probe đại diện cho đường đi quan trọng và kiểm tra phạm vi khi có dấu hiệu bất thường.

## 3. Xác định khi nào lưu lượng thấp là bình thường

Không có một ngưỡng traffic tối thiểu dùng chung cho mọi dịch vụ. Một endpoint nội bộ có thể chỉ được gọi vài lần mỗi ngày; một API thanh toán công khai có thể cần hoạt động liên tục. Trước khi cảnh báo khi traffic giảm, hãy hiểu mô hình nhu cầu.

### Đặc điểm của nhu cầu

Xem xét:

- **Chu kỳ thời gian:** lưu lượng thay đổi theo giờ, ngày trong tuần, mùa vụ hoặc kỳ nghiệp vụ.
- **Đối tượng sử dụng:** dịch vụ phục vụ toàn bộ khách hàng, một nhóm tenant nhỏ hay một quy trình nội bộ.
- **Nguồn gọi:** frontend, API gateway, cron, queue consumer hoặc một dịch vụ phụ thuộc.
- **Lịch hoạt động:** chức năng chỉ được dùng trong giờ làm việc hoặc chỉ chạy khi có sự kiện.
- **Sự kiện kinh doanh:** đợt phát hành, chiến dịch, kỳ thanh toán hoặc thời điểm chốt dữ liệu có thể làm nhu cầu tăng hoặc giảm.

Đường cơ sở traffic nên được xây theo dịch vụ và phạm vi phù hợp. So sánh với cùng giờ của các ngày tương tự thường hữu ích hơn so với một ngưỡng cố định suốt ngày. Tuy nhiên, không nên phụ thuộc hoàn toàn vào đường cơ sở lịch sử: một lỗi kéo dài có thể khiến mô hình học rằng lưu lượng thấp là bình thường.

### Phân biệt không có nhu cầu và mất đường vào dịch vụ

Nếu traffic giảm về 0, kiểm tra xem các nguồn gọi có còn hoạt động hay không. Gateway có nhận request không? Upstream có gửi request không? Có thay đổi DNS, route, load balancer hoặc cấu hình xác thực gần thời điểm đó không?

Nếu gateway không nhận request nhưng synthetic probe gọi trực tiếp dịch vụ thành công, vấn đề có thể nằm ở đường vào hoặc upstream. Nếu cả probe qua gateway và probe trực tiếp đều thất bại, phạm vi có thể nằm ở dịch vụ hoặc phụ thuộc của nó. Các phép thử nên được thiết kế để xác định đúng đường đi mà người dùng thực sự sử dụng.

## 4. Thiết kế SLI và SLO khi không có yêu cầu

SLI dựa trên yêu cầu chỉ có ý nghĩa khi có yêu cầu hợp lệ trong cửa sổ đo. Khi mẫu số bằng 0, nên ghi nhận trạng thái không có mẫu thay vì tự động gán tỷ lệ thành công là 100%.

### Chọn đơn vị đo phù hợp với dịch vụ

- **API tương tác:** số yêu cầu tốt trên tổng số yêu cầu hợp lệ; có thể bổ sung độ trễ ở phân vị cao.
- **Giao dịch nghiệp vụ:** số giao dịch hoàn tất thành công trên tổng số giao dịch được thử.
- **Worker xử lý hàng đợi:** số tác vụ hoàn tất đúng hạn trên số tác vụ đến hạn hoặc được nhận.
- **Job theo lịch:** số lần chạy hoàn tất đúng hạn trên số lần chạy dự kiến.
- **Dịch vụ cung cấp nội dung:** tỷ lệ yêu cầu hoặc lần kiểm tra chủ động nhận được nội dung hợp lệ.

Đối với worker hoặc job theo lịch, request rate không phải SLI thích hợp nếu không có request đến trong thời gian chờ. Có thể đo heartbeat, tuổi tác vụ cũ nhất, độ trễ xử lý, tỷ lệ hoàn tất và thời điểm hoàn thành dự kiến.

### Tách SLO theo nguồn bằng chứng

Một dịch vụ có thể dùng nhiều SLI bổ sung nhau:

1. SLI dựa trên traffic thực tế phản ánh trải nghiệm của yêu cầu đã phát sinh.
2. Synthetic SLI kiểm tra một hành trình đại diện ngay cả khi không có người dùng thật.
3. SLI của pipeline dữ liệu xác nhận metric được thu thập và truy vấn đúng hạn.

Các SLI này trả lời những câu hỏi khác nhau. Không nên cộng chúng vào cùng một tỷ lệ nếu chúng có mẫu số, tần suất hoặc ý nghĩa khác nhau. Hãy xác định rõ SLO nào bảo vệ trải nghiệm người dùng, SLO nào bảo vệ khả năng quan sát và cách mỗi SLO được báo cáo.

Nếu dùng synthetic check làm nguồn đo SLO, cần xác định tần suất probe, vị trí kiểm tra, tiêu chí thành công và cách loại bỏ lỗi của chính hạ tầng probe. Probe quá thưa có thể bỏ lỡ gián đoạn ngắn; probe quá dày có thể tạo tải hoặc chi phí không cần thiết.

## 5. Sử dụng synthetic checks khi traffic thấp

Synthetic check chủ động tạo yêu cầu thử theo lịch để xác nhận dịch vụ có thể phục vụ một hành trình quan trọng. Nó đặc biệt hữu ích khi:

- Dịch vụ có rất ít người dùng hoặc lưu lượng không đều.
- Một chức năng phải sẵn sàng kể cả ngoài giờ cao điểm.
- Không thể chờ request thật xuất hiện mới biết dịch vụ đang lỗi.
- Cần kiểm tra toàn bộ đường đi gồm DNS, TLS, gateway, xác thực và phụ thuộc.

Một probe tốt nên đại diện cho hành vi thực tế, có timeout hợp lý và kiểm tra kết quả có ý nghĩa. Chỉ kiểm tra HTTP 200 có thể chưa đủ nếu nội dung trả về sai hoặc giao dịch không hoàn tất.

Ví dụ, một probe cho checkout có thể:

1. Gọi endpoint kiểm tra hoặc dùng tài khoản thử nghiệm an toàn.
2. Tạo một phiên giao dịch thử trong môi trường hoặc luồng được thiết kế cho kiểm tra.
3. Xác nhận dịch vụ trả trạng thái đúng và bước nghiệp vụ hoàn tất.
4. Ghi nhận độ trễ, mã kết quả và vùng chạy probe.
5. Dọn dữ liệu thử nếu quy trình có tạo dữ liệu.

Không để giao dịch thử gây tác động tới khách hàng hoặc số liệu kinh doanh. Nếu probe tạo request vào cùng metric với người dùng thật, hãy gắn nhãn hoặc tách luồng để không làm sai SLI nghiệp vụ. Đồng thời, bảo vệ thông tin xác thực của probe và theo dõi sức khỏe của chính hệ thống chạy probe.

### Tránh báo giả từ một probe đơn lẻ

Một probe có thể thất bại vì mạng của điểm chạy probe gặp vấn đề. Với cảnh báo nghiêm trọng, có thể xác nhận qua nhiều lần thử liên tiếp hoặc nhiều vị trí độc lập. Tuy nhiên, yêu cầu nhiều vị trí cùng thất bại có thể làm chậm phát hiện một sự cố chỉ ảnh hưởng một khu vực. Hãy chọn logic theo phạm vi người dùng cần bảo vệ:

- Probe từ một vùng có thể phát hiện vấn đề cục bộ.
- Probe từ nhiều vùng có thể xác nhận sự cố diện rộng.
- Một probe độc lập tới endpoint cốt lõi có thể kích hoạt nhanh nếu chức năng đó không hoạt động.

## 6. Kết hợp tỷ lệ lỗi với số lượng yêu cầu tối thiểu

Với traffic thấp, một tỷ lệ lỗi lớn có thể xuất phát từ rất ít mẫu. Có thể đặt điều kiện số lượng yêu cầu tối thiểu trước khi dùng tỷ lệ để paging.

Ví dụ minh họa:

~~~text
PAGE khi:
  tỷ_lệ_lỗi_trong_5_phút > 2%
  VÀ
  số_yêu_cầu_trong_5_phút >= 100
~~~

Điều kiện này giúp tránh paging do một mẫu đơn lẻ. Nhưng nó cũng có thể bỏ sót một dịch vụ ít traffic mà chỉ một lỗi đã làm chức năng cốt lõi không thể sử dụng. Vì vậy, minimum sample gate chỉ áp dụng cho cảnh báo tỷ lệ; cần có cảnh báo riêng cho synthetic failure, lỗi tuyệt đối nghiêm trọng hoặc mất đường vào dịch vụ.

Ví dụ PromQL dưới đây minh họa một cảnh báo tỷ lệ 5xx khi có ít nhất 100 yêu cầu trong cửa sổ 5 phút:

~~~promql
(
  sum by (service) (
    increase(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
~~~

Đây là ví dụ để minh họa logic. Cần xác nhận metric có đầy đủ chuỗi, nhãn status có đúng semantics, bộ đếm được khởi tạo phù hợp và cửa sổ có đủ mẫu. Nếu mẫu số bằng 0 hoặc truy vấn không trả chuỗi, phép so sánh tỷ lệ không tạo bằng chứng rằng dịch vụ khỏe. Hãy theo dõi trạng thái dữ liệu riêng.

Không nên chỉ dùng ngưỡng minimum sample để xử lý mọi trường hợp ít traffic. Có thể kết hợp:

- Tỷ lệ lỗi khi có đủ mẫu.
- Số lỗi tuyệt đối khi một số lượng lỗi nhất định đã gây tác động.
- Synthetic check cho chức năng quan trọng.
- Cảnh báo không có traffic khi nhu cầu đáng lẽ phải có.
- Cảnh báo mất dữ liệu hoặc lỗi truy vấn để bảo vệ pipeline.

## 7. Phát hiện traffic biến mất khi đáng lẽ phải có

Một cảnh báo không có traffic chỉ có ý nghĩa khi dịch vụ có kỳ vọng nhận traffic trong thời gian đang xét. Kỳ vọng đó có thể đến từ lịch hoạt động, đường cơ sở, số sự kiện đầu vào hoặc một dịch vụ upstream.

Các cách xác định:

- So sánh với mức traffic lịch sử cùng khung giờ và ngày tương tự.
- Dùng lịch vận hành để chỉ bật kiểm tra trong khoảng dịch vụ phải hoạt động.
- So sánh số request gateway nhận được với số request ứng dụng xử lý.
- Theo dõi số sự kiện được phát ra bởi upstream và số sự kiện consumer nhận.
- Dùng heartbeat hoặc tín hiệu định kỳ nếu hệ thống phải luôn phát ra dấu hiệu sống.

Ví dụ truy vấn PromQL đơn giản sau chỉ kiểm tra rằng counter tổng request của checkout không tăng trong 10 phút:

~~~promql
sum(increase(http_requests_total{service="checkout"}[10m])) == 0
~~~

Điều kiện này chỉ có thể phát hiện khi chuỗi metric tồn tại và truy vấn trả kết quả. Nếu metric biến mất hoàn toàn, biểu thức có thể không trả chuỗi nào và không kích hoạt cảnh báo. Cũng không nên paging chỉ vì kết quả bằng 0 nếu checkout có thể không nhận nhu cầu vào thời điểm đó.

Để phát hiện mất dữ liệu, cần một kiểm tra độc lập, ví dụ trạng thái scrape hoặc heartbeat của exporter:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

Biểu thức trên phát hiện không có mẫu phù hợp nào trong cửa sổ 5 phút. Với job có nhiều instance, nó chỉ phát hiện khi toàn bộ tập chuỗi được chọn vắng mặt; cần thêm kiểm tra theo instance hoặc danh sách target kỳ vọng nếu phải phát hiện từng instance bị mất.

## 8. Xử lý dịch vụ không có traffic theo từng kiểu workload

### API hoặc dịch vụ tương tác

Nếu người dùng có thể gọi dịch vụ bất cứ lúc nào, dùng synthetic probe để xác nhận endpoint cốt lõi. Khi traffic thật bằng 0 nhưng probe thành công, kiểm tra upstream hoặc nhu cầu dự kiến. Khi probe thất bại liên tục, đánh giá paging theo mức độ quan trọng của API.

### Worker xử lý hàng đợi

Queue rỗng và không có tác vụ mới có thể là trạng thái bình thường. Không nên báo lỗi chỉ vì worker không có request hoặc không xử lý tác vụ trong vài phút.

Các tín hiệu phù hợp hơn:

- Độ dài hàng đợi.
- Tuổi của tác vụ cũ nhất.
- Số tác vụ được nhận và hoàn tất.
- Thời gian từ lần xử lý thành công gần nhất.
- Heartbeat của consumer và trạng thái kết nối tới broker.

Queue rỗng, heartbeat mới và không có tác vụ đến thường là bình thường. Queue tăng, tuổi tác vụ cũ nhất tăng và throughput bằng 0 là dấu hiệu worker có thể bị kẹt. Nếu queue rỗng nhưng heartbeat mất, cần kiểm tra consumer hoặc pipeline điều khiển.

### Job theo lịch

Job theo lịch không cần phát traffic liên tục. Cần cảnh báo nếu lần chạy dự kiến không bắt đầu, không hoàn tất trước deadline hoặc heartbeat của job bị thiếu. Theo dõi timestamp lần chạy gần nhất, thời gian chạy, trạng thái kết quả và thời điểm lần chạy kế tiếp phải hoàn tất.

### Dịch vụ theo sự kiện

Một consumer có thể im lặng khi upstream không phát sự kiện. Cần đối chiếu số sự kiện upstream phát, số sự kiện broker nhận, số sự kiện consumer xử lý và độ trễ của sự kiện cũ nhất. Nếu upstream không có sự kiện theo đúng kỳ vọng, vấn đề có thể nằm ở nguồn phát thay vì consumer.

## 9. Ví dụ cấu hình cảnh báo theo nhiều tín hiệu

Giả sử checkout cần phục vụ liên tục. Đội muốn phát hiện lỗi chức năng ngay cả trong giờ ít giao dịch, đồng thời tránh cảnh báo tỷ lệ lỗi từ vài mẫu nhỏ. Có thể thiết kế các quy tắc độc lập:

~~~yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatioWithVolume
        expr: |
          (
            sum(increase(http_requests_total{service="checkout",status=~"5.."}[5m]))
            /
            sum(increase(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
          and
          sum(increase(http_requests_total{service="checkout"}[5m])) >= 100
        for: 2m
        labels:
          severity: page
          team: payments

      - alert: CheckoutSyntheticProbeFailed
        expr: probe_success{service="checkout"} == 0
        for: 1m
        labels:
          severity: page
          team: payments

      - alert: CheckoutScrapeMissing
        expr: absent_over_time(up{job="checkout"}[5m])
        for: 1m
        labels:
          severity: warning
          team: platform
~~~

Đây là cấu hình minh họa, cần điều chỉnh theo nhãn và cách triển khai thực tế. Quy tắc đầu chỉ đánh giá tỷ lệ khi có đủ volume. Quy tắc thứ hai kiểm tra khả năng phục vụ chủ động. Quy tắc thứ ba phát hiện một dạng mất dữ liệu scrape. Trong hệ thống có nhiều instance hoặc nhiều vùng, nên phân nhóm và kiểm tra sự vắng mặt theo từng phạm vi để không bỏ sót một vùng bị ảnh hưởng.

Không nên xem ba quy tắc này là thay thế cho nhau. Một probe thất bại có thể là vấn đề mạng tại điểm kiểm tra; mất scrape có thể là vấn đề telemetry; tỷ lệ lỗi cao phản ánh các request thật. Khi nhiều tín hiệu cùng xuất hiện, chúng giúp khoanh vùng nguyên nhân và mức ảnh hưởng.

## 10. Runbook khi traffic thấp hoặc bằng 0

Khi cảnh báo low traffic hoặc no traffic kích hoạt, người trực có thể điều tra theo thứ tự:

1. **Xác nhận phạm vi thời gian.** Đây có phải khung giờ dịch vụ thường ít hoạt động hoặc ngoài lịch chạy không?
2. **Kiểm tra dữ liệu.** Metric có mẫu mới không? Truy vấn trả zero, empty result hay error? Target scrape còn hoạt động không?
3. **So sánh các điểm trên đường đi.** Gateway có nhận request không? Upstream có phát không? Ứng dụng có xử lý không?
4. **Chạy synthetic check.** Endpoint và hành trình quan trọng có hoạt động từ vùng người dùng không?
5. **Kiểm tra workload đặc thù.** Queue có backlog không? Job có đến hạn không? Consumer có heartbeat không?
6. **Đánh giá SLO và tác động.** Có request hoặc tác vụ bị lỗi không? Ngân sách lỗi có đang bị tiêu thụ? Vùng hoặc tenant nào bị ảnh hưởng?
7. **Chọn hành động và định tuyến.** Mở sự cố, chuyển cho đội sở hữu, điều tra upstream hoặc xử lý pipeline quan sát tùy bằng chứng.
8. **Xác nhận phục hồi.** Traffic hoặc tác vụ trở lại, probe thành công, dữ liệu mới được thu thập và SLI có thể đánh giá lại.

Thông báo nên nêu rõ liệu cảnh báo phản ánh không có traffic, probe thất bại hay mất dữ liệu. Runbook cần liên kết tới dashboard traffic, trạng thái target, synthetic checks, queue hoặc lịch job liên quan.

## 11. Kiểm thử và hiệu chỉnh cảnh báo cho low traffic

Trước khi đưa cảnh báo vào paging, hãy kiểm tra các tình huống sau:

- Không có request trong giờ yên ắng và synthetic check vẫn thành công.
- Traffic thấp nhưng có một request lỗi.
- Traffic tăng cao và tỷ lệ lỗi vượt SLO.
- Traffic bằng 0 trong khi upstream vẫn phát request.
- Gateway không nhận request nhưng endpoint trực tiếp vẫn hoạt động.
- Synthetic check thất bại từ một vùng nhưng thành công ở vùng khác.
- Metric request biến mất hoặc scrape bị lỗi.
- Worker có queue rỗng và heartbeat khỏe.
- Worker có backlog tăng nhưng throughput bằng 0.
- Job theo lịch không hoàn tất trước deadline.

Đo cả báo giả lẫn bỏ sót. Nếu minimum sample quá cao, lỗi trong dịch vụ ít traffic có thể không được phát hiện. Nếu minimum sample quá thấp, một yêu cầu thử có thể làm tỷ lệ lỗi vượt ngưỡng. Nếu probe quá thưa, sự cố ngắn có thể bị bỏ lỡ. Nếu probe quá dày hoặc nhiều vùng cùng kiểm tra, cần kiểm soát tải và chi phí.

Sau khi triển khai, theo dõi số lần cảnh báo no traffic, tỷ lệ probe thất bại, thời gian phát hiện, số sự cố được phát hiện qua phản ánh thủ công, và các trường hợp pipeline giám sát mất dữ liệu. Rà soát kỳ vọng traffic khi thay đổi lịch nghiệp vụ, nguồn gọi, kiến trúc hoặc phân bổ vùng.

## 12. Bài tập tự kiểm tra

Một dịch vụ API nội bộ thường nhận 5 đến 20 request mỗi giờ trong giờ làm việc và gần như không có request vào ban đêm. Đội trực có ba tín hiệu:

- Request rate trong 10 phút bằng 0.
- Synthetic probe chạy mỗi phút và trả thành công.
- Target scrape có mẫu mới và trạng thái up bằng 1.

**Câu hỏi 1:** Có cần paging vì request rate bằng 0 lúc 2 giờ sáng không?

**Đáp án:** Không nếu thời điểm đó nằm ngoài lịch nhu cầu và probe vẫn thành công. Đây có thể là thời gian yên ắng bình thường.

**Câu hỏi 2:** Nếu lúc 10 giờ sáng request rate đột ngột bằng 0 nhưng probe vẫn thành công, nên kiểm tra gì?

**Đáp án:** Kiểm tra upstream, gateway, DNS, route và nguồn gọi. Dịch vụ có thể vẫn khỏe nhưng không nhận được traffic từ đường vào thực tế.

**Câu hỏi 3:** Nếu probe thất bại liên tục trong khi metric request vẫn không có mẫu, có nên chờ đủ minimum sample không?

**Đáp án:** Không. Minimum sample chỉ bảo vệ cảnh báo tỷ lệ dựa trên request thật. Probe độc lập đã cung cấp bằng chứng chức năng không hoạt động; cần xử lý theo mức độ quan trọng của API.

**Câu hỏi 4:** Nếu worker có queue rỗng, không có job mới nhưng heartbeat vẫn cập nhật, đó có phải sự cố không?

**Đáp án:** Thường không. Cần kiểm tra xem upstream có dự kiến phát job trong khoảng thời gian đó không. Queue rỗng và heartbeat khỏe có thể là trạng thái bình thường.

## Ghi nhớ

Không có yêu cầu không đồng nghĩa với không có lỗi, và cũng không đồng nghĩa dịch vụ đang khỏe. Với request-based SLI, mẫu số bằng 0 nghĩa là không có quan sát để tính tỷ lệ. Hãy kết hợp traffic thực tế với nhu cầu dự kiến, minimum sample, synthetic checks và tín hiệu sức khỏe độc lập. Với worker và job theo lịch, dùng queue, heartbeat, deadline và trạng thái hoàn tất. Phân biệt rõ không có nhu cầu, mất đường vào dịch vụ và mất dữ liệu giám sát để cảnh báo đúng người, đúng lúc.
