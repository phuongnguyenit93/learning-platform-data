# Phát hiện lỗi chỉ xảy ra tại một tuyến, vùng hoặc nhóm khách hàng

Trong module **DEVOPS_ALERTING_STRATEGY**, cảnh báo vận hành cần phản ánh sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Một dịch vụ có thể vẫn đạt chỉ số tổng thể trong khi một tuyến API, một vùng triển khai hoặc một nhóm khách hàng đang gặp lỗi nghiêm trọng. Bài học này trình bày cách phân đoạn tín hiệu, đặt điều kiện cảnh báo đủ tin cậy và đưa cảnh báo khu trú đến đúng đội trực.

## 1. Vì sao cần phát hiện lỗi theo từng lát cắt

Chỉ số tổng hợp thường là trung bình hoặc tỷ lệ trên toàn bộ lưu lượng. Khi phần lớn lưu lượng vẫn hoạt động bình thường, một lỗi tập trung ở một phần nhỏ hệ thống có thể bị che khuất. Người dùng bị ảnh hưởng vẫn thấy timeout, lỗi 5xx hoặc thao tác nghiệp vụ thất bại dù dashboard tổng thể còn xanh.

Các lát cắt thường cần theo dõi gồm:

- **Tuyến API:** method và route template như `POST /checkout`, `GET /orders/{orderId}` hoặc `PUT /profiles/{profileId}`.
- **Vùng triển khai:** region, availability zone, cell, cluster hoặc cụm backend phục vụ yêu cầu.
- **Nhóm khách hàng:** gói dịch vụ, cohort triển khai, phiên bản ứng dụng, nền tảng client hoặc nhóm tính năng được bật.
- **Đường đi phụ thuộc:** tuyến gọi tới một database, cache, payment provider hoặc dịch vụ nội bộ cụ thể.

Không nên tạo mọi tổ hợp lát cắt có thể có. Hãy bắt đầu từ các chiều có ý nghĩa vận hành và có thể dẫn tới một hành động cụ thể.

## 2. Một ví dụ cho thấy lỗi bị che trong số liệu tổng

Giả sử API thanh toán nhận 50.000 yêu cầu trong 5 phút:

| Phạm vi | Số yêu cầu | Tỷ lệ 5xx | Số lỗi ước tính |
|---|---:|---:|---:|
| `POST /checkout` tại `ap-southeast-1` | 3.000 | 12% | 360 |
| Các tuyến và vùng còn lại | 47.000 | 0,1% | 47 |
| Toàn dịch vụ | 50.000 | 0,814% | 407 |

Nhóm checkout ở vùng `ap-southeast-1` chỉ chiếm 6% lưu lượng nhưng có tỷ lệ lỗi 12%. Tỷ lệ toàn dịch vụ khoảng 0,814%, vì vậy một cảnh báo tổng thể chỉ kích hoạt khi tỷ lệ vượt 1% sẽ bỏ sót sự cố này. Người dùng trong lát cắt bị lỗi vẫn chịu tác động lớn.

Đây là lý do cần duy trì cả hai góc nhìn: sức khỏe toàn dịch vụ để nhận biết sự cố diện rộng và sức khỏe theo lát cắt để nhận biết sự cố cục bộ.

## 3. Chọn chiều phân đoạn và thiết kế nhãn

### Tuyến API

Gắn nhãn bằng route template đã chuẩn hóa, HTTP method và service. Không dùng URL thô chứa ID tài nguyên. Ví dụ, `/orders/8347291` phải được chuẩn hóa thành `/orders/{orderId}`. Nếu dùng từng URL cụ thể, số lượng chuỗi nhãn tăng theo lưu lượng và làm hệ thống metrics tốn bộ nhớ, truy vấn chậm, cảnh báo khó nhóm.

### Vùng và đơn vị triển khai

Gắn nhãn `region`, và chỉ thêm `zone`, `cell` hoặc `cluster` khi đội vận hành có thể điều tra hay chuyển lưu lượng theo chiều đó. Kiểm tra nhãn được gắn nhất quán ở mọi instance; một instance thiếu `region` có thể làm tín hiệu bị tách thành chuỗi không đầy đủ.

### Nhóm khách hàng

Ưu tiên nhóm có số lượng hữu hạn và ý nghĩa sản phẩm, chẳng hạn `plan_tier`, `platform`, `client_version` hoặc `rollout_cohort`. Chỉ theo dõi một `tenant_id` cụ thể khi có yêu cầu vận hành rõ ràng, số tenant được giới hạn và chính sách dữ liệu cho phép. Không đưa email, tên, số điện thoại, user ID hay dữ liệu cá nhân vào nhãn metrics.

### Bộ nhãn thực dụng

Một bộ nhãn có thể bắt đầu với `service`, `environment`, `route`, `method`, `region`, `status_class` và một vài chiều khách hàng có tập giá trị hữu hạn. Không phải metric nào cũng cần tất cả nhãn. Chỉ gắn các chiều cần cho phép tổng hợp hoặc định tuyến cảnh báo.

## 4. Xây SLI theo từng lát cắt

Với mỗi lát cắt quan trọng, xác định rõ tử số, mẫu số và cửa sổ thời gian. Ví dụ, tỷ lệ lỗi 5xx của một tuyến trong một vùng là:

\[
\text{Tỷ lệ lỗi}_{route,region} =
\frac{\text{số yêu cầu 5xx của tuyến trong vùng}}{\text{tổng yêu cầu của tuyến trong vùng}}
\]

Các tín hiệu hữu ích thường gồm:

- **Tỷ lệ lỗi:** số yêu cầu thất bại chia cho tổng yêu cầu hợp lệ trong cùng lát cắt.
- **Độ trễ:** histogram để tính p50, p95 hoặc p99; không lấy trung bình độ trễ làm đại diện cho đuôi phân phối.
- **Lưu lượng:** số yêu cầu hoặc số sự kiện nghiệp vụ để biết tỷ lệ được tính từ bao nhiêu mẫu.
- **Saturation:** mức sử dụng connection pool, worker, CPU, bộ nhớ hoặc hàng đợi theo vùng hay backend.
- **Kết quả nghiệp vụ:** tỷ lệ tạo đơn, thanh toán hoặc đăng nhập thành công; một request trả 200 chưa chắc thao tác của người dùng đã thành công.
- **Synthetic check:** phép kiểm tra chủ động từ các vị trí hoặc vùng đại diện, hữu ích khi tuyến có lưu lượng thấp.

Giữ mẫu số nhất quán. Nếu loại bỏ một số loại request khỏi tử số, phải xác định rõ chúng có bị loại khỏi mẫu số hay không. Cũng cần phân biệt lỗi do client, lỗi xác thực dự kiến và lỗi phía dịch vụ để tránh cảnh báo sai mục tiêu.

### Ví dụ truy vấn Prometheus

Truy vấn sau tính tỷ lệ phản hồi 5xx theo route và region trong 5 phút. Tên metric và nhãn cần được điều chỉnh theo instrumentation thực tế của dịch vụ:

```promql
sum by (route, region) (
  rate(http_requests_total{service="checkout-api", status=~"5.."}[5m])
)
/
sum by (route, region) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

Không nên cảnh báo chỉ dựa trên tỷ lệ khi mẫu số quá nhỏ. Có thể kết hợp điều kiện lưu lượng tối thiểu:

```promql
(
  sum by (route, region) (
    rate(http_requests_total{service="checkout-api", status=~"5.."}[5m])
  )
  /
  sum by (route, region) (
    rate(http_requests_total{service="checkout-api"}[5m])
  )
) > 0.05
and on (route, region)
sum by (route, region) (
  increase(http_requests_total{service="checkout-api"}[5m])
) >= 200
```

Điều kiện trên chỉ là điểm khởi đầu: tỷ lệ 5xx vượt 5% và có ít nhất 200 request trong cửa sổ 5 phút. Một alert rule có thể yêu cầu điều kiện duy trì thêm một khoảng `for` trước khi page. Với tuyến ít lưu lượng, hãy dùng synthetic check, cửa sổ dài hơn hoặc ngưỡng dựa trên số lỗi tuyệt đối; không hạ mẫu số tối thiểu đến mức một lỗi đơn lẻ liên tục tạo page.

## 5. Đặt ngưỡng theo mức ảnh hưởng

Không có một ngưỡng phù hợp cho mọi tuyến, vùng và nhóm khách hàng. Một endpoint đọc ít quan trọng có thể chấp nhận độ trễ cao hơn endpoint thanh toán. Một vùng có lưu lượng thấp có thể cần tín hiệu synthetic thay vì tỷ lệ request đơn thuần.

Khi thiết kế điều kiện, cân nhắc đồng thời:

1. **Mức độ sai lệch:** tỷ lệ lỗi, độ trễ hoặc tỷ lệ thất bại nghiệp vụ đã vượt ngưỡng bao nhiêu.
2. **Quy mô mẫu:** có đủ request hoặc sự kiện để kết luận đây là xu hướng hay chưa.
3. **Mức độ ảnh hưởng:** bao nhiêu người dùng, giao dịch hoặc vùng đang bị ảnh hưởng; tuyến đó có phải luồng nghiệp vụ trọng yếu không.
4. **Thời gian kéo dài:** lỗi có tồn tại qua nhiều lần đánh giá hay chỉ là một đột biến ngắn.
5. **Ngân sách lỗi SLO:** tốc độ tiêu thụ error budget có cho thấy mục tiêu SLO đang gặp nguy hiểm không.

Với dịch vụ có SLO, nên kết hợp cảnh báo burn rate trên cửa sổ ngắn và dài. Cửa sổ ngắn giúp phát hiện sự cố đột ngột; cửa sổ dài xác nhận mức tiêu thụ ngân sách lỗi có đủ đáng kể. SLO toàn dịch vụ vẫn cần thiết, nhưng có thể bổ sung guardrail cho một số tuyến, vùng hoặc hành trình khách hàng quan trọng. Chỉ tạo SLO riêng khi có mục tiêu và người chịu trách nhiệm rõ ràng.

Để giảm cảnh báo giả, so sánh lát cắt với baseline lịch sử và các lát cắt tương đương. Tuy vậy, không dùng baseline làm điều kiện duy nhất: một tuyến có thể vốn đã có tỷ lệ lỗi cao nhưng vẫn vi phạm cam kết với người dùng. Kết hợp ngưỡng tuyệt đối, thay đổi tương đối và SLO sẽ đáng tin cậy hơn.

## 6. Nhóm, ức chế và định tuyến cảnh báo

Khi một lát cắt vi phạm điều kiện, cảnh báo nên mang đủ nhãn để người trực nhận biết phạm vi: `service`, `environment`, `route`, `region`, `severity` và `alert_scope`. Phần mô tả nên có tỷ lệ hiện tại, lưu lượng mẫu, cửa sổ đo, liên kết dashboard và runbook.

### Grouping

Grouping gom các cảnh báo cùng sự cố thành một thông báo dễ xử lý. Có thể nhóm theo `alertname`, `service`, `region` và `route`. Nếu chỉ nhóm theo service, lỗi ở hai vùng hoặc hai tuyến khác nhau có thể bị nhập chung và che mất phạm vi. Nếu nhóm theo mọi nhãn có độ biến thiên cao, người trực sẽ nhận quá nhiều thông báo. Chọn các chiều giúp phân biệt sự cố mà đội trực thực sự cần hành động riêng.

### Inhibition

Inhibition có thể tạm ức chế cảnh báo con khi đã có cảnh báo cha giải thích cùng nguyên nhân. Ví dụ, khi toàn bộ một region của một service mất khả năng phục vụ và cảnh báo region-level đã kích hoạt, các cảnh báo route-level trong chính region đó có thể được ức chế để tránh gửi hàng loạt page trùng lặp.

Chỉ thiết lập inhibition khi phạm vi nguồn bao phủ đúng phạm vi đích và các nhãn dùng để đối chiếu đủ chặt, chẳng hạn cùng `service` và `region`. Không ức chế cảnh báo của một nhóm khách hàng chỉ vì chỉ số toàn cục bình thường; đó có thể chính là sự cố cần phát hiện. Cũng không để cảnh báo tổng hợp chung chung che mất lỗi độc lập ở một tuyến hoặc cohort khác.

### Định tuyến

Định tuyến theo quyền sở hữu và khả năng hành động. Lỗi một tuyến thuộc service có thể gửi đội sở hữu API; lỗi đồng loạt trong một region có thể gửi đội nền tảng hoặc hạ tầng vùng; lỗi chỉ ở một phiên bản client có thể cần phối hợp đội ứng dụng. Cảnh báo chỉ nên page khi có người trực cần phản ứng ngay. Tín hiệu mức thấp có thể tạo ticket hoặc hiển thị trên dashboard theo quy trình của đội.

## 7. Quy trình điều tra khi nhận cảnh báo khu trú

1. **Xác nhận tín hiệu:** kiểm tra thời điểm bắt đầu, cửa sổ đo, mẫu số, số lỗi tuyệt đối và tình trạng cập nhật của metrics.
2. **Xác định lát cắt:** đọc route, region, cohort hoặc phiên bản bị ảnh hưởng; xác định tỷ trọng lưu lượng và hành trình người dùng liên quan.
3. **So sánh phạm vi:** đối chiếu cùng route ở vùng khác, route khác trong cùng vùng và nhóm khách hàng ngoài cohort bị ảnh hưởng.
4. **Tìm thay đổi gần nhất:** kiểm tra rollout, cấu hình, feature flag, thay đổi định tuyến, chứng thư, DNS và thay đổi phụ thuộc.
5. **Đi theo trace và log:** lọc theo route, region, phiên bản và khoảng thời gian; dùng trace ID hoặc request ID trong công cụ log/tracing để lần theo request. Không biến các ID này thành nhãn metrics.
6. **Kiểm tra phụ thuộc:** xem database, cache, queue, gateway hoặc nhà cung cấp bên ngoài có chỉ suy giảm ở một vùng hay một nhóm request không.
7. **Giảm tác động:** cân nhắc rollback cohort, tắt feature flag, chuyển lưu lượng khỏi vùng lỗi, giảm tải hoặc áp dụng biện pháp đã được runbook phê duyệt.
8. **Xác nhận phục hồi:** theo dõi lại SLI của chính lát cắt bị lỗi và kiểm tra trải nghiệm nghiệp vụ; không đóng sự cố chỉ vì chỉ số toàn cục đã trở lại bình thường.

| Dấu hiệu | Hướng điều tra đầu tiên |
|---|---|
| Một route lỗi ở mọi region | Bản phát hành, logic route, cấu hình hoặc phụ thuộc riêng của endpoint |
| Nhiều route lỗi trong một region | Gateway, DNS, mạng, cell, tài nguyên hoặc phụ thuộc theo vùng |
| Chỉ một cohort hoặc phiên bản client lỗi | Rollout, feature flag, tương thích API, cấu hình hoặc dữ liệu riêng của cohort |
| Tỷ lệ lỗi cao nhưng số request rất thấp | Kiểm tra mẫu số, synthetic check và cửa sổ dài hơn trước khi page |
| Request thành công nhưng giao dịch nghiệp vụ thất bại | Đối chiếu sự kiện nghiệp vụ, callback và trạng thái bất đồng bộ |

## 8. Kiểm thử toàn bộ đường truyền cảnh báo

Kiểm thử cần chứng minh lỗi khu trú có thể đi từ tín hiệu đến đúng người trực và runbook. Trong staging hoặc môi trường thử nghiệm được kiểm soát:

- Tạo lỗi có chủ đích trên một route ở một region, hoặc trên một cohort thử nghiệm; giữ các lát cắt khác bình thường.
- Tạo đủ lưu lượng để vượt điều kiện mẫu tối thiểu và xác nhận cảnh báo chỉ mang đúng nhãn route/region/cohort.
- Kiểm tra trường hợp lưu lượng thấp để bảo đảm tỷ lệ bất thường không tạo page giả.
- Tạo tình huống region-level cùng route-level để xác nhận grouping và inhibition hoạt động đúng phạm vi.
- Kiểm tra cảnh báo đến đúng notification policy, đội trực, mức ưu tiên và runbook.
- Khôi phục môi trường thử nghiệm, xác nhận alert resolve và ghi lại thời gian phát hiện, thời gian thông báo cùng kết quả kiểm thử.

Bổ sung kiểm thử cho việc thiếu nhãn, route template không chuẩn hóa, metric ngừng cập nhật và thay đổi cấu hình alert. Một cảnh báo không kích hoạt do dữ liệu biến mất có thể nguy hiểm như một cảnh báo kích hoạt sai; cần có tín hiệu riêng cho telemetry bị gián đoạn.

## 9. Các lỗi thiết kế thường gặp

- **Chỉ nhìn tỷ lệ toàn dịch vụ:** lỗi tập trung ở một route hoặc region bị trung bình hóa.
- **Không kiểm tra mẫu số:** vài request lỗi tạo tỷ lệ 100% và gây page không cần thiết.
- **Dùng nhãn có cardinality cao:** ID người dùng, ID request hoặc URL chứa ID làm metrics phình to.
- **Dùng một ngưỡng cho mọi chiều:** bỏ qua mức quan trọng khác nhau giữa tuyến và nhóm khách hàng.
- **Chỉ dùng anomaly detection:** biến động bình thường có thể bị coi là sự cố, trong khi vi phạm SLO kéo dài vẫn cần cảnh báo rõ ràng.
- **Grouping quá rộng hoặc quá hẹp:** thông báo che mất phạm vi hoặc tạo quá nhiều page.
- **Inhibition thiếu điều kiện:** cảnh báo cha không liên quan lại che cảnh báo con.
- **Thiếu hành động và runbook:** người trực biết có lỗi nhưng không biết xác minh hoặc giảm tác động thế nào.

## 10. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] Lát cắt được chọn đại diện cho một hành trình hoặc phạm vi người dùng có ý nghĩa.
- [ ] Route được chuẩn hóa; region và cohort có tập giá trị được kiểm soát.
- [ ] Tử số, mẫu số, cửa sổ thời gian và nguồn telemetry được định nghĩa rõ.
- [ ] Có điều kiện lưu lượng tối thiểu hoặc tín hiệu thay thế cho lát cắt ít lưu lượng.
- [ ] Ngưỡng phản ánh mức độ ảnh hưởng và mục tiêu SLO của lát cắt.
- [ ] Cảnh báo chứa nhãn phạm vi, mức độ, dashboard và runbook.
- [ ] Grouping giữ riêng các sự cố cần hành động độc lập.
- [ ] Inhibition chỉ áp dụng khi cảnh báo cha thực sự bao phủ cảnh báo con.
- [ ] Notification route trỏ tới đúng đội sở hữu và lịch trực.
- [ ] Đã kiểm thử cả tình huống kích hoạt, không kích hoạt, resolve và telemetry bị gián đoạn.

## Kết luận

Phát hiện lỗi khu trú đòi hỏi đo sức khỏe dịch vụ ở đúng phạm vi mà người dùng trải nghiệm. Hãy kết hợp SLI theo route, region và cohort có ý nghĩa; kiểm tra lưu lượng mẫu; đối chiếu với SLO và mức độ ảnh hưởng; sau đó nhóm, ức chế và định tuyến cảnh báo theo nguyên nhân cùng quyền sở hữu. Một cảnh báo tốt giúp đội trực xác định nhanh ai bị ảnh hưởng, phần nào đang lỗi và hành động nào có thể khôi phục dịch vụ.
