# Cân bằng phát hiện nhanh với khả năng chịu dao động ngắn

Một dịch vụ có thể xuất hiện một đợt tăng lỗi trong 20 giây rồi tự phục hồi. Nếu cảnh báo kích hoạt ngay khi chạm ngưỡng, đội trực có thể nhận nhiều thông báo do những dao động ngắn không cần can thiệp. Nhưng nếu yêu cầu tín hiệu phải bất thường trong 10 phút mới báo, một sự cố thật có thể gây ảnh hưởng lớn trước khi người trực biết.

Thiết kế ngưỡng và thời gian là bài toán cân bằng giữa **độ trễ phát hiện** và **khả năng chịu nhiễu**. Cảnh báo cần phát hiện đủ sớm để giảm tác động tới người dùng và bảo vệ SLO, đồng thời tránh đánh thức đội trực vì biến động ngắn không cần hành động. Không có một ngưỡng hoặc khoảng chờ phù hợp cho mọi dịch vụ; quyết định phải dựa trên mức độ nghiêm trọng, tốc độ suy giảm, lưu lượng, ngân sách lỗi và thời gian cần để khắc phục.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, bài học này tập trung vào cách phối hợp ngưỡng, cửa sổ tính toán, chu kỳ đánh giá và thời gian duy trì điều kiện để cảnh báo vừa nhanh vừa đáng tin.

## 1. Hai mục tiêu có thể xung đột

Khi giảm ngưỡng hoặc rút ngắn thời gian chờ, hệ thống thường phát hiện biến động sớm hơn. Tuy nhiên, những dao động bình thường cũng dễ vượt ngưỡng và tạo cảnh báo. Khi tăng ngưỡng hoặc kéo dài thời gian duy trì, cảnh báo ổn định hơn nhưng có thể phát ra muộn.

| Cách cấu hình | Lợi ích | Rủi ro |
|---|---|---|
| Ngưỡng thấp, kích hoạt nhanh | Phát hiện sớm những suy giảm nhỏ | Dễ báo động do dao động ngắn hoặc nhiễu |
| Ngưỡng cao, thời gian duy trì dài | Ít cảnh báo do biến động nhất thời | Phát hiện muộn khi sự cố tăng nhanh |
| Cửa sổ ngắn | Phản ánh thay đổi gần thời điểm hiện tại | Nhạy với biến động và số mẫu nhỏ |
| Cửa sổ dài | Làm mượt tín hiệu, thấy xu hướng bền vững | Có thể làm loãng một đợt lỗi ngắn nhưng nghiêm trọng |

Mục tiêu không phải làm cho mọi biểu đồ ổn định. Mục tiêu là để cảnh báo khẩn cấp xuất hiện khi người trực còn có thể giảm thiệt hại, còn những biến động không cần phản ứng tức thời được ghi nhận qua dashboard, ticket hoặc cảnh báo mức thấp hơn.

## 2. Phân biệt các loại thời gian trong một quy tắc

Một quy tắc cảnh báo có nhiều tham số thời gian. Chúng tác động ở các giai đoạn khác nhau và không thể thay thế cho nhau.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Chu kỳ scrape / thu thập | Khoảng cách giữa các lần lấy mẫu từ nguồn | Thu thập metric mỗi 15 giây |
| Chu kỳ đánh giá (evaluation interval) | Khoảng cách giữa các lần chạy quy tắc | Đánh giá rule mỗi 30 giây |
| Cửa sổ truy vấn (lookback / range window) | Khoảng dữ liệu dùng để tính tỷ lệ, tốc độ hoặc thống kê | Tính rate trên 5 phút gần nhất |
| Thời gian duy trì (pending / for) | Điều kiện phải tiếp tục đúng trong bao lâu trước khi cảnh báo firing | Vượt ngưỡng liên tục 2 phút |
| Thời gian giữ trạng thái (recovery / keep-firing) | Khoảng giữ cảnh báo sau khi điều kiện vừa hết, nếu nền tảng hỗ trợ | Giữ firing thêm 1 phút để tránh bật tắt liên tục |
| Độ trễ thông báo | Thời gian từ lúc rule phát cảnh báo tới khi người nhận được thông tin | Bộ định tuyến gửi page trong vài giây |

Ví dụ: metric được scrape mỗi 15 giây, rule được đánh giá mỗi 30 giây, truy vấn dùng cửa sổ 5 phút và có thời gian duy trì 2 phút. Chu kỳ scrape quyết định tốc độ dữ liệu mới đi vào hệ thống. Chu kỳ đánh giá quyết định thời điểm rule có cơ hội thấy kết quả mới. Cửa sổ 5 phút quyết định cách tổng hợp dữ liệu. Thời gian duy trì 2 phút yêu cầu biểu thức tiếp tục đúng qua các lần đánh giá trong khoảng chờ trước khi cảnh báo chuyển sang firing.

Không nên cộng máy móc toàn bộ các khoảng thời gian để suy ra độ trễ. Cửa sổ truy vấn ảnh hưởng tới thời điểm biểu thức vượt ngưỡng và giảm xuống dưới ngưỡng; nó không nhất thiết phải trôi qua trọn vẹn trước khi có kết quả. Với một sự cố bắt đầu giữa hai lần scrape hoặc hai lần đánh giá, thời điểm phát hiện còn phụ thuộc vị trí của sự cố trong chu kỳ, độ trễ ingest và cách truy vấn xử lý mẫu.

Một mô hình gần đúng để lập ngân sách độ trễ là:

\[
\text{Độ trễ phát hiện và báo}
\approx \text{độ trễ thu thập}
+ \text{đợi lần đánh giá kế tiếp}
+ \text{thời gian pending}
+ \text{độ trễ định tuyến}
\]

Đây là mô hình để xác định các thành phần cần đo, không phải giới hạn trên chính xác cho mọi nền tảng. Cửa sổ truy vấn ảnh hưởng đến lúc điều kiện trở thành đúng; thời gian xử lý backend và gửi thông báo cũng có thể biến động.

## 3. Chọn ngưỡng theo ý nghĩa của tín hiệu

Ngưỡng là ranh giới mà tại đó một tín hiệu cần được chú ý. Cần xác định rõ đại lượng được so sánh, phạm vi dịch vụ, đơn vị, hướng bất thường và hành động mong đợi.

### Ngưỡng tuyệt đối

Ngưỡng tuyệt đối dùng một giá trị cố định, chẳng hạn:

- Độ trễ p95 vượt 800 ms.
- Độ dài hàng đợi vượt 5.000 tác vụ.
- Tỷ lệ HTTP 5xx vượt 2%.
- Số lần kiểm tra sức khỏe thất bại liên tiếp đạt 3.

Ngưỡng tuyệt đối dễ giải thích và phù hợp khi có giới hạn kỹ thuật hoặc cam kết rõ. Nhưng một giá trị có thể bình thường trong giờ cao điểm và bất thường vào ban đêm; vì vậy cần đặt theo dịch vụ và tải thực tế.

### Ngưỡng tương đối theo đường cơ sở

Ngưỡng tương đối so sánh tín hiệu hiện tại với mức nền, ví dụ độ trễ tăng gấp ba lần so với cùng khung giờ trong các tuần gần đây. Cách này hữu ích khi tải có mùa vụ hoặc thay đổi theo giờ. Tuy nhiên, đường cơ sở có thể học theo một tình trạng suy giảm kéo dài và coi nó là bình thường. Nên kết hợp giới hạn tuyệt đối hoặc SLO để không bình thường hóa một mức chất lượng kém.

### Ngưỡng gắn với SLO và ngân sách lỗi

Với dịch vụ có SLO, có thể dùng tốc độ tiêu thụ ngân sách lỗi (error budget burn rate). Burn rate là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép theo SLO.

Ví dụ, SLO thành công 99,9% cho phép tỷ lệ lỗi 0,1%. Nếu tỷ lệ lỗi quan sát được là 1,44%, burn rate bằng 1,44% / 0,1% = 14,4 lần. Tốc độ này cho biết ngân sách lỗi đang bị tiêu thụ nhanh hơn mức trung bình cho phép 14,4 lần.

Burn rate giúp nối tín hiệu với nguy cơ không đạt SLO. Một cảnh báo burn rate cao trong cửa sổ ngắn có thể cần paging nhanh; burn rate thấp hơn nhưng kéo dài có thể cần ticket hoặc theo dõi. Ngưỡng và cửa sổ cụ thể cần được tính theo kỳ SLO, mức ngân sách còn lại và thời gian đội trực cần để phản ứng.

## 4. Chọn cửa sổ tính toán để chịu nhiễu

Cửa sổ truy vấn xác định dữ liệu gần đây được đưa vào phép tính. Cửa sổ ngắn và dài có hành vi khác nhau:

- **Cửa sổ ngắn** phản ứng nhanh với sự cố mới, nhưng dễ bị ảnh hưởng bởi một vài mẫu lỗi.
- **Cửa sổ dài** làm mượt các dao động, cho thấy xu hướng ổn định hơn, nhưng có thể làm loãng một đợt lỗi nghiêm trọng xảy ra trong thời gian ngắn.

Không nên chọn cửa sổ chỉ theo thói quen. Hãy xét chu kỳ thu thập, lượng mẫu cần thiết, tốc độ tăng của tác động và thời gian tối đa chấp nhận trước khi đội trực nhận cảnh báo.

### Ví dụ với tỷ lệ lỗi

Giả sử trong 1 phút có 100 yêu cầu, trong đó 5 yêu cầu lỗi. Tỷ lệ lỗi của phút đó là 5%. Nếu nhìn cửa sổ 10 phút có 1.000 yêu cầu và chỉ 5 yêu cầu lỗi, tỷ lệ tổng hợp là 0,5%. Cửa sổ dài thể hiện mức trung bình thấp hơn nhưng có thể che đi một đợt suy giảm cục bộ.

Ngược lại, nếu lưu lượng chỉ có 2 yêu cầu trong một phút và 1 yêu cầu lỗi, tỷ lệ là 50%. Đây là một tín hiệu cần xem xét, nhưng chưa đủ để kết luận một vấn đề diện rộng. Cần xem số lượng yêu cầu tuyệt đối, synthetic check hoặc tín hiệu trải nghiệm khác.

### Kết hợp cửa sổ ngắn và dài

Một mẫu thường dùng cho cảnh báo SLO là yêu cầu burn rate vượt ngưỡng trên cả cửa sổ ngắn và cửa sổ dài. Cửa sổ ngắn nhận ra suy giảm vừa bắt đầu; cửa sổ dài xác nhận rằng đây không chỉ là một nhịp nhiễu rất ngắn.

Ví dụ về logic minh họa:

~~~text
PAGE nếu:
  burn_rate_trong_5_phut > nguong_cao
  VÀ
  burn_rate_trong_1_gio > nguong_xac_nhan
~~~

Các ngưỡng phải được tính theo SLO và chính sách phản ứng. Điều kiện kết hợp bằng AND giảm cảnh báo do một spike rất ngắn, nhưng có thể bỏ sót một sự cố nghiêm trọng chỉ kéo dài vài phút. Với chức năng cốt lõi hoặc lỗi có hậu quả tức thì, nên có một quy tắc riêng để phát hiện nhanh mà không phải chờ cửa sổ dài xác nhận.

## 5. Dùng thời gian duy trì (pending / for) đúng chỗ

Thời gian duy trì yêu cầu điều kiện cảnh báo tiếp tục đúng qua một khoảng thời gian trước khi chuyển sang firing. Ví dụ, cấu hình thời gian duy trì 2 phút có nghĩa biểu thức phải duy trì trạng thái đúng trong 2 phút theo các lần đánh giá của rule.

Điều này giúp loại bỏ nhiều spike ngắn. Nếu tỷ lệ lỗi chỉ vượt ngưỡng trong 20 giây rồi hồi phục, quy tắc có thời gian duy trì 2 phút thường không chuyển sang firing. Nếu tỷ lệ lỗi tiếp tục vượt ngưỡng, cảnh báo sẽ kích hoạt sau thời gian chờ cộng với độ trễ lấy mẫu và đánh giá.

### Khi nào nên dùng thời gian duy trì?

- Metric dao động nhanh do tải hoặc batch nhưng các dao động ngắn không gây tác động đáng kể.
- Sự cố cần được xác nhận qua nhiều lần lấy mẫu để tránh phản ứng với một điểm dữ liệu bất thường.
- Hành động có thể chờ một khoảng ngắn mà không làm tăng đáng kể thiệt hại.

### Khi nào không nên kéo dài thời gian duy trì?

- Một lần lỗi đã gây tác động trực tiếp, như giao dịch không thể hoàn tất hoặc dữ liệu có nguy cơ mất.
- Sự cố tăng nhanh và mỗi phút chậm trễ làm tăng đáng kể số người dùng bị ảnh hưởng.
- Tín hiệu đã được làm mượt qua cửa sổ dài; thêm thời gian pending dài có thể khiến phát hiện quá muộn.
- Synthetic check hoặc health check độc lập đã xác nhận chức năng cốt lõi không hoạt động.

Không nên đặt thời gian duy trì dài chỉ để giảm số lượng cảnh báo. Trước tiên hãy kiểm tra chất lượng tín hiệu, nhãn, lưu lượng, cửa sổ tính toán và mức độ ưu tiên. Một cảnh báo có ngưỡng sai sẽ vẫn sai dù chờ lâu hơn.

## 6. Hysteresis và thời gian phục hồi

Nếu một tín hiệu dao động quanh ngưỡng, cảnh báo có thể liên tục bật rồi tắt. Hiện tượng này gây nhiễu cho người trực và làm lịch sử cảnh báo khó đọc. Hysteresis giảm hiện tượng đó bằng cách dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau.

Ví dụ:

- Kích hoạt khi tỷ lệ lỗi vượt 3%.
- Chỉ phục hồi khi tỷ lệ lỗi giảm xuống dưới 1,5% và duy trì ổn định trong 2 phút.

Khoảng cách giữa ngưỡng kích hoạt và phục hồi tạo vùng đệm. Một số nền tảng hỗ trợ ngưỡng phục hồi hoặc thời gian giữ trạng thái riêng; nền tảng khác cần biểu thức hoặc logic trạng thái bổ sung. Hãy xác minh hành vi thực tế trước khi áp dụng.

Thời gian giữ firing sau khi điều kiện vừa hết có thể hữu ích khi cảnh báo cần được người trực nhìn thấy và xác nhận. Tuy nhiên, không nên giữ trạng thái quá lâu nếu nó làm người vận hành tưởng rằng sự cố vẫn đang tiếp diễn. Thông báo phục hồi cần thể hiện rõ thời điểm và bằng chứng điều kiện đã trở lại bình thường.

## 7. Điều chỉnh theo lưu lượng và mức độ ảnh hưởng

Tỷ lệ phần trăm có thể gây hiểu nhầm khi lưu lượng thấp. Một yêu cầu lỗi trên một yêu cầu tổng tạo tỷ lệ 100%; trong khi 100 yêu cầu lỗi trên 10.000 yêu cầu chỉ là 1%, dù số người dùng bị ảnh hưởng có thể lớn hơn nhiều.

Để đánh giá đúng, kết hợp:

- **Tỷ lệ lỗi:** cho biết phần nào của lưu lượng bị ảnh hưởng.
- **Số lỗi tuyệt đối:** cho biết khối lượng lỗi thực tế.
- **Lưu lượng tổng:** giúp biết tỷ lệ được tính trên mẫu lớn hay nhỏ.
- **Phạm vi và phân vùng:** một vùng hoặc tenant có thể gặp lỗi dù tổng toàn hệ thống vẫn bình thường.
- **Tín hiệu trải nghiệm:** giao dịch thành công, độ trễ, synthetic check hoặc tác vụ cốt lõi.

Với lưu lượng thấp, có thể dùng ngưỡng số lỗi tối thiểu, kiểm tra chủ động hoặc cửa sổ dài hơn. Nhưng nếu một yêu cầu lỗi có thể đại diện cho chức năng quan trọng không hoạt động, không nên chờ đủ lưu lượng mới phát hiện. Hãy dùng quy tắc riêng theo mức độ tác động.

Khi mẫu số bằng 0, tỷ lệ lỗi không có ý nghĩa số học. Không tự động coi tỷ lệ đó là 0 nếu chưa xác minh rằng dịch vụ thực sự không có nhu cầu và pipeline đang khỏe. Cần phân biệt không có lưu lượng, mất dữ liệu và lỗi truy vấn.

## 8. Ví dụ Prometheus: ngưỡng, cửa sổ và thời gian duy trì

Giả sử đội vận hành muốn cảnh báo khi tỷ lệ HTTP 5xx của checkout vượt 2% trong một khoảng thời gian đủ dài. Ví dụ sau chỉ minh họa cách viết; ngưỡng, cửa sổ và thời gian phải được hiệu chỉnh theo SLO và tải thực tế.

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
        for: 2m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout vượt 2%"
          description: "Kiểm tra dashboard và runbook checkout."
~~~

Trong ví dụ:

- **interval: 30s** là chu kỳ đánh giá nhóm rule.
- **[5m]** là cửa sổ dữ liệu dùng để tính tốc độ yêu cầu và tỷ lệ lỗi.
- **> 0.02** là ngưỡng tỷ lệ 2%.
- **for: 2m** là thời gian biểu thức cần duy trì đúng trước khi firing.
- **severity** và **team** là nhãn phục vụ định tuyến và chính sách phản ứng.

Biểu thức trên cần được kiểm tra thêm với trường hợp mẫu số bằng 0 hoặc chuỗi không xuất hiện. Trong vận hành thực tế, nên có rule riêng phát hiện mất dữ liệu hoặc target không được scrape; không nên để một biểu thức tỷ lệ rỗng được hiểu như tỷ lệ lỗi bằng 0.

## 9. Xây dựng nhiều mức phản ứng thay vì một ngưỡng duy nhất

Một dịch vụ thường cần nhiều mức cảnh báo để phản ứng theo tốc độ và mức độ tác động:

| Mức | Ví dụ điều kiện | Phản ứng |
|---|---|---|
| Theo dõi | Độ trễ tăng nhẹ trong một cửa sổ ngắn nhưng SLO vẫn ổn định | Dashboard, không paging |
| Điều tra | Độ trễ vượt đường cơ sở trong 10 phút hoặc burn rate tăng vừa phải | Ticket hoặc thông báo tới kênh đội |
| Paging | Tỷ lệ lỗi hoặc burn rate cao trong cửa sổ ngắn, có đủ lưu lượng hoặc tín hiệu chức năng xác nhận | Gửi tới lịch trực, kèm runbook |
| Ứng phó sự cố | Chức năng cốt lõi gián đoạn, nhiều vùng hoặc nhiều khách hàng bị ảnh hưởng | Khai báo sự cố và điều phối nhiều vai trò |

Các điều kiện trên là ví dụ định hướng, không phải ngưỡng dùng chung. Mỗi mức phải gắn với hành động rõ ràng và người sở hữu. Nếu cảnh báo chỉ tạo thêm một thông điệp mà không có quyết định hoặc hành động nào cần thực hiện, có thể nó chỉ nên là chỉ số quan sát.

Grouping có thể gom nhiều alert instance cùng nguyên nhân để tránh gửi một loạt thông báo trong cùng một đợt suy giảm. Inhibition có thể tạm ngăn cảnh báo phụ khi cảnh báo nguyên nhân đã hoạt động. Tuy nhiên, không để cơ chế giảm nhiễu trì hoãn cảnh báo chức năng cốt lõi hoặc che mất một lỗi độc lập có mức độ nghiêm trọng cao.

## 10. Hiệu chỉnh bằng dữ liệu lịch sử và kiểm thử

Không nên chọn ngưỡng chỉ bằng cảm giác. Hãy dùng dữ liệu lịch sử để xem quy tắc phản ứng với các tình huống đã biết:

1. Chọn một khoảng dữ liệu có cả thời gian bình thường, tải cao điểm và các sự cố đã xác nhận.
2. Thử nhiều ngưỡng, cửa sổ và thời gian pending khác nhau.
3. Ghi lại thời điểm biểu thức vượt ngưỡng, thời điểm firing và thời điểm thông báo tới người nhận.
4. Đếm các lần cảnh báo không cần hành động và các sự cố bị phát hiện muộn.
5. So sánh với tác động người dùng, ngân sách lỗi và thời gian cần để khắc phục.
6. Chọn cấu hình đạt thời gian phát hiện phù hợp mà không tạo nhiễu quá mức.

Sau khi chọn cấu hình, kiểm thử toàn tuyến trong môi trường phù hợp:

- Tạo spike ngắn dưới thời gian pending và xác nhận không tạo page ngoài mong đợi.
- Tạo suy giảm kéo dài và xác nhận cảnh báo chuyển sang firing đúng thời hạn.
- Tạo lỗi đột ngột nghiêm trọng và xác nhận quy tắc nhanh có thể phát hiện mà không chờ cửa sổ dài.
- Tạo tình huống lưu lượng thấp hoặc bằng 0 và xác nhận quy tắc không diễn giải sai tỷ lệ.
- Kiểm tra trạng thái phục hồi, hysteresis và thông báo resolved.
- Kiểm tra grouping, inhibition, routing, acknowledgement và escalation.

Theo dõi sau triển khai bằng các chỉ số như thời gian từ lúc tác động bắt đầu tới lúc firing, thời gian từ firing tới khi người trực nhận tin, số page không dẫn tới hành động, số sự cố bị phát hiện qua kênh khác và tỷ lệ cảnh báo được xác nhận hữu ích. Rà soát lại sau mỗi sự cố lớn hoặc khi mô hình lưu lượng thay đổi.

## 11. Bài tập tự kiểm tra

Một API có tỷ lệ lỗi thường dao động trong khoảng 0,2% đến 0,8%. Đội đang thử quy tắc paging khi tỷ lệ lỗi vượt 2%. Trong một ngày, có hai tình huống:

- **Tình huống A:** tỷ lệ lỗi tăng lên 3% trong 25 giây rồi trở lại 0,5%; không có dấu hiệu giảm tỷ lệ giao dịch thành công.
- **Tình huống B:** tỷ lệ lỗi tăng lên 4% và duy trì 6 phút; số yêu cầu thất bại tăng nhanh, tỷ lệ giao dịch thành công giảm.

**Câu hỏi 1:** Nếu dùng thời gian duy trì 2 phút, tình huống nào có khả năng kích hoạt cảnh báo?

**Đáp án:** B có khả năng kích hoạt vì điều kiện duy trì vượt ngưỡng lâu hơn 2 phút. A chỉ vượt ngưỡng 25 giây nên thường sẽ hết pending trước khi firing, tùy chu kỳ scrape và đánh giá.

**Câu hỏi 2:** Có nên tăng thời gian duy trì lên 5 phút để loại bỏ mọi spike không?

**Đáp án:** Không nên quyết định chỉ dựa vào tình huống A. Với B, chờ 5 phút sẽ làm thông báo muộn hơn dù tác động đang tăng. Có thể giữ thời gian pending ngắn hơn cho cảnh báo paging, đồng thời dùng cửa sổ dài hoặc mức cảnh báo thấp hơn cho các biến động cần theo dõi.

**Câu hỏi 3:** Nếu một lần kiểm tra synthetic xác nhận API không thể phục vụ yêu cầu, có nên chờ đủ 2 phút không?

**Đáp án:** Nếu chức năng cốt lõi đã được xác nhận gián đoạn và chi phí chậm trễ cao, nên có quy tắc độc lập kích hoạt nhanh. Quy tắc tỷ lệ lỗi vẫn hữu ích để theo dõi phạm vi và xu hướng, nhưng không nên là đường phát hiện duy nhất.

**Câu hỏi 4:** Khi tỷ lệ lỗi giảm xuống 1,8%, cảnh báo có nên phục hồi ngay không?

**Đáp án:** Tùy độ dao động và nền tảng. Có thể đặt ngưỡng phục hồi thấp hơn ngưỡng kích hoạt, chẳng hạn 1,5%, hoặc yêu cầu tín hiệu ổn định thêm một khoảng ngắn để tránh bật tắt liên tục. Cần bảo đảm thông báo phục hồi phản ánh trạng thái thực tế.

## Ghi nhớ

Ngưỡng quyết định mức tín hiệu cần chú ý; cửa sổ truy vấn quyết định dữ liệu được tổng hợp ra sao; chu kỳ đánh giá quyết định lúc rule được chạy; thời gian pending quyết định điều kiện phải duy trì bao lâu trước khi firing. Cửa sổ dài và pending dài giúp chịu nhiễu nhưng làm tăng độ trễ. Cửa sổ ngắn và ngưỡng nhạy phát hiện nhanh hơn nhưng dễ báo giả. Hãy cân bằng chúng theo tác động người dùng, SLO, lưu lượng và thời gian cần để hành động; dùng hysteresis, nhiều mức phản ứng và kiểm thử lịch sử để xác nhận lựa chọn.
