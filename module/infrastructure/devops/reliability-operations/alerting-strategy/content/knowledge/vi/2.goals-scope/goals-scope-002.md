# Chuyển tác động nghiệp vụ thành yêu cầu phát hiện

Một cảnh báo vận hành có giá trị khi nó cho đội trực biết một hành trình quan trọng của người dùng đang bị ảnh hưởng và cần hành động vào lúc nào. Vì vậy, thiết kế cảnh báo nên bắt đầu từ hậu quả nghiệp vụ, sau đó mới chọn chỉ số, ngưỡng và cách thông báo. Nếu bắt đầu bằng một biểu đồ CPU hoặc một dòng log bất thường, đội vận hành có thể nhận được nhiều tín hiệu kỹ thuật nhưng vẫn bỏ lỡ sự cố mà người dùng đang gặp.

Trong chiến lược cảnh báo vận hành, yêu cầu phát hiện là mô tả có thể kiểm chứng về tình huống cần được nhận biết: điều gì đang hỏng hoặc suy giảm, ai bị ảnh hưởng, mức độ ảnh hưởng nào cần chú ý, trong khoảng thời gian bao lâu và đội nào phải phản ứng. Yêu cầu này nối mục tiêu nghiệp vụ với tín hiệu sức khỏe dịch vụ, SLO, định tuyến và runbook.

## 1. Bắt đầu từ hành trình và hậu quả đối với người dùng

Hãy chọn một hành trình người dùng hoặc một năng lực nghiệp vụ mà dịch vụ đang cung cấp, chẳng hạn đăng nhập, tìm kiếm, thanh toán, tạo đơn hàng, đồng bộ dữ liệu hay xử lý một lô công việc. Mô tả hành trình bằng ngôn ngữ người dùng trước khi gọi tên thành phần kỹ thuật.

Với mỗi hành trình, trả lời các câu hỏi sau:

- Người dùng đang cố hoàn thành việc gì?
- Điều gì được xem là hoàn thành thành công, đúng và đủ nhanh?
- Biểu hiện thất bại mà người dùng có thể nhận thấy là gì: không dùng được, bị từ chối, kết quả sai, dữ liệu cũ hay phải chờ quá lâu?
- Những người dùng, giao dịch, khu vực hoặc kênh nào có thể bị ảnh hưởng?
- Hậu quả tăng lên như thế nào nếu tình trạng kéo dài: giao dịch bị bỏ dở, công việc bị tồn đọng, dữ liệu mất tính kịp thời hay một quy trình quan trọng bị dừng?
- Có cách khắc phục tạm thời nào cho người dùng hoặc đội vận hành không?

Không nên đồng nhất tác động với nguyên nhân. “Người dùng không thể hoàn tất thanh toán” là mô tả tác động. “Một pod dùng CPU cao” là một quan sát kỹ thuật có thể liên quan đến nguyên nhân. CPU cao có thể chưa gây ảnh hưởng; ngược lại, thanh toán có thể thất bại vì một nhà cung cấp bên ngoài dù CPU của dịch vụ vẫn bình thường. Cảnh báo chính cần phát hiện triệu chứng có ý nghĩa với người dùng. Tín hiệu nguyên nhân giúp chẩn đoán và có thể được đưa vào cùng thông báo dưới dạng ngữ cảnh.

Một mô tả tác động đủ tốt thường nêu được ba yếu tố: hành trình bị ảnh hưởng, biểu hiện suy giảm và phạm vi hoặc quy mô ảnh hưởng. Ví dụ: “Trong khu vực A, một tỷ lệ đáng kể yêu cầu thanh toán không thể hoàn tất trong nhiều phút” có thể được chuyển thành yêu cầu đo tỷ lệ thanh toán thành công theo khu vực và theo cửa sổ thời gian.

## 2. Chuyển tác động thành chỉ số có thể quan sát

Sau khi xác định tác động, chọn một hoặc nhiều chỉ số mức dịch vụ (SLI) phản ánh trực tiếp kết quả mà người dùng nhận được. Mỗi SLI phải có định nghĩa rõ ràng về sự kiện được tính, tập yêu cầu đủ điều kiện và cách tính kết quả.

Các dạng SLI thường gặp:

| Loại trải nghiệm | Cách đo phù hợp | Điểm cần làm rõ |
|---|---|---|
| Khả dụng hoặc thành công | Số yêu cầu thành công chia cho tổng số yêu cầu đủ điều kiện | Định nghĩa thế nào là thành công; có tính lỗi do đầu vào không hợp lệ hay không |
| Độ trễ | Phân vị độ trễ, ví dụ p95 hoặc p99 | Điểm bắt đầu và kết thúc phép đo; phân vị được tính trên cửa sổ nào |
| Tính kịp thời | Tuổi của dữ liệu hoặc độ trễ từ lúc nhận đến lúc xử lý xong | Mốc thời gian nguồn, múi giờ và giới hạn chấp nhận được |
| Tính đúng đắn | Tỷ lệ kết quả hợp lệ hoặc tỷ lệ đối soát thành công | Quy tắc xác định kết quả sai và thời điểm có thể xác nhận sai lệch |
| Khả năng xử lý công việc | Tuổi của phần tử cũ nhất trong hàng đợi, độ trễ xử lý hoặc số công việc tồn | Tốc độ phát sinh, tốc độ xử lý và mức tồn đọng có thể chấp nhận |

Ví dụ với hành trình thanh toán, “dịch vụ trả HTTP 200” chưa đủ chứng minh giao dịch thành công. Một yêu cầu có thể được tiếp nhận nhưng giao dịch vẫn bị từ chối ở bước xác nhận với nhà cung cấp thanh toán. SLI nên đo kết quả cuối cùng mà nghiệp vụ coi là thành công, đồng thời có các SLI phụ cho từng bước để chẩn đoán.

Khi định nghĩa tỷ lệ, cần thống nhất tử số và mẫu số. Nếu đếm số lần gọi thay vì số giao dịch logic, retry có thể làm một giao dịch bị tính nhiều lần. Nếu loại bỏ một nhóm lỗi khỏi mẫu số, phải có lý do nghiệp vụ rõ ràng và áp dụng nhất quán. Không đưa mã người dùng, mã đơn hàng hoặc dữ liệu có độ phân biệt cao thành nhãn metric; dùng các chiều có giới hạn như khu vực, kênh hoặc loại kết quả để phân tích mà không làm bùng nổ số chuỗi thời gian.

Không phải chỉ số kỹ thuật nào cũng là SLI. CPU, bộ nhớ, số kết nối và độ dài hàng đợi thường là tín hiệu sức khỏe hoặc tín hiệu sớm. Chúng rất hữu ích khi có ngưỡng vận hành rõ ràng, nhưng chỉ nên đại diện cho tác động người dùng khi đã xác minh mối liên hệ đó. Một hệ thống có thể dùng CPU cao trong thời gian ngắn mà vẫn phục vụ tốt; một hệ thống khác có thể trả lỗi dù CPU thấp vì phụ thuộc bên ngoài bị gián đoạn.

## 3. Đặt mức tác động và điều kiện cần phát hiện

Một SLI chỉ trở thành yêu cầu phát hiện khi có điều kiện xác định lúc nào tình trạng đủ nghiêm trọng để cần chú ý. Hãy dùng SLO hiện có làm chuẩn nếu dịch vụ đã có SLO được thống nhất. SLO xác định mục tiêu trải nghiệm trong một khoảng thời gian; ngân sách lỗi cho biết mức suy giảm có thể chấp nhận trong khoảng đó.

Với SLO về tỷ lệ thành công, tỷ lệ yêu cầu lỗi cho phép bằng `1 - SLO`. Tốc độ tiêu thụ ngân sách lỗi (error budget burn rate) là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép. Chẳng hạn, với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát được là 1,44%, burn rate là 14,4 lần. Burn rate cao kéo dài cho thấy dịch vụ đang tiêu thụ ngân sách lỗi nhanh và có thể cần phản ứng ngay cả khi tỷ lệ lỗi tuyệt đối thoạt nhìn có vẻ nhỏ.

Không nên đặt một ngưỡng duy nhất chỉ vì nó dễ cấu hình. Điều kiện phát hiện cần xét đồng thời:

- **Mức suy giảm:** tỷ lệ lỗi, độ trễ hoặc độ trễ xử lý đã vượt mức nào.
- **Thời gian:** tình trạng kéo dài bao lâu; một đỉnh ngắn có cần gọi người trực hay chỉ cần ghi nhận.
- **Phạm vi:** toàn dịch vụ, một khu vực, một nhóm khách hàng hay một luồng giao dịch.
- **Lưu lượng:** có đủ mẫu để kết luận tỷ lệ đang xấu đi hay không.
- **Mức khẩn cấp:** tốc độ tiêu thụ ngân sách lỗi và hậu quả nếu chậm phản ứng.

Với cảnh báo dựa trên SLO, có thể kết hợp cửa sổ ngắn và dài. Cửa sổ ngắn giúp xác nhận tình trạng vẫn đang diễn ra; cửa sổ dài giúp tránh phản ứng quá mức với một dao động tức thời. Ví dụ minh họa cho SLO có cửa sổ 30 ngày: burn rate 14,4 lần duy trì trong khoảng một giờ tương đương tiêu thụ xấp xỉ 2% ngân sách lỗi tháng; burn rate 6 lần trong sáu giờ tương đương khoảng 5%. Các cặp cửa sổ và ngưỡng thực tế phải được chọn theo SLO, mức độ quan trọng của hành trình và thời gian đội trực cần để xử lý.

Nếu chưa có SLO, đừng tự tạo ra một con số rồi coi đó là cam kết. Hãy thống nhất ngưỡng tạm thời với chủ sở hữu nghiệp vụ và dịch vụ dựa trên hợp đồng, kỳ vọng người dùng, dữ liệu nền và hậu quả đã xác định. Ghi rõ đây là ngưỡng tạm thời, ai phê duyệt và khi nào cần xem xét lại để sau này có thể thay bằng SLO chính thức.

Đối với dịch vụ ít lưu lượng, một lỗi đơn lẻ có thể làm tỷ lệ lỗi tăng đột biến. Có thể bổ sung điều kiện số lượng mẫu tối thiểu, theo dõi số lỗi tuyệt đối hoặc dùng tín hiệu tổng hợp trong khoảng thời gian dài hơn. Tuy nhiên, điều kiện mẫu tối thiểu không được che khuất một giao dịch rất quan trọng: nếu một giao dịch duy nhất có hậu quả lớn, hãy thiết kế cảnh báo riêng cho sự kiện đó.

## 4. Viết yêu cầu phát hiện đủ cụ thể để triển khai và kiểm thử

Một yêu cầu phát hiện tốt có thể được một người khác triển khai mà không phải đoán ý người viết. Hãy ghi tối thiểu các thông tin sau:

| Thành phần | Nội dung cần xác định |
|---|---|
| Hành trình và tác động | Người dùng đang làm gì, biểu hiện suy giảm và hậu quả nghiệp vụ |
| SLI và nguồn dữ liệu | Tên hoặc định nghĩa chỉ số, nguồn telemetry, tử số, mẫu số và bộ lọc |
| Phạm vi đánh giá | Dịch vụ, khu vực, kênh hoặc phân đoạn được theo dõi |
| Điều kiện kích hoạt | Ngưỡng, cửa sổ đánh giá, thời gian duy trì và điều kiện số lượng mẫu nếu cần |
| Mức độ nghiêm trọng | Tác động và tốc độ cần phản ứng; tiêu chí phân biệt cảnh báo gọi người trực với cảnh báo cần xử lý trong giờ làm việc |
| Chủ sở hữu và định tuyến | Đội chịu trách nhiệm, kênh nhận và đường chuyển cấp khi không có phản hồi |
| Hành động mong đợi | Việc người nhận cần kiểm tra hoặc thực hiện đầu tiên |
| Bằng chứng chẩn đoán | Dashboard, truy vấn, log, trace, liên kết triển khai hoặc phụ thuộc liên quan |
| Điều kiện phục hồi | Khi nào cảnh báo được coi là đã giải quyết và cách tránh đóng/mở liên tục |
| Kiểm thử | Cách tạo hoặc phát lại tình huống để xác nhận điều kiện và đường truyền cảnh báo |

Phân biệt rõ ba trạng thái: cảnh báo đang hoạt động, cảnh báo đã phục hồi và dữ liệu không đủ để đánh giá. Nếu hệ thống giám sát ngừng thu thập metric, biểu thức cảnh báo có thể không có dữ liệu và bị hiểu nhầm là bình thường. Hãy xác định cách xử lý trạng thái thiếu dữ liệu, đồng thời có tín hiệu giám sát chính đường truyền telemetry.

Ngưỡng tĩnh phù hợp khi có giới hạn kỹ thuật hoặc nghiệp vụ ổn định. Ngưỡng theo đường cơ sở có thể hữu ích với lưu lượng biến động theo giờ hoặc ngày, nhưng cần kiểm soát mùa vụ và tránh để một giai đoạn bất thường kéo đường cơ sở đi theo. Trong cả hai trường hợp, nên kiểm tra ngưỡng bằng dữ liệu lịch sử và tình huống thực tế trước khi bật gửi thông báo đến người trực.

## 5. Xác định mức độ và người cần phản ứng

Mức độ cảnh báo nên phản ánh tác động và thời gian phản ứng cần thiết. Đội dự án có thể dùng tên như Critical, High, Warning hoặc các mức P1/P2, nhưng ý nghĩa phải được định nghĩa thống nhất trong tổ chức. Không gán mức nghiêm trọng chỉ dựa vào tên thành phần hoặc độ lớn của một chỉ số kỹ thuật.

Một cách phân loại thực tế là xem xét phạm vi người dùng bị ảnh hưởng, độ quan trọng của hành trình, mức suy giảm, thời gian kéo dài, tốc độ tiêu thụ ngân sách lỗi và khả năng có giải pháp tạm thời. Sự cố chặn toàn bộ hành trình thanh toán thường cần phản ứng nhanh hơn một mức tăng độ trễ nhỏ ở một chức năng phụ, dù cả hai đều có thể tạo ra metric bất thường.

Mỗi cảnh báo cần có một đội sở hữu rõ ràng. Định tuyến nên dựa trên trách nhiệm vận hành của dịch vụ hoặc hành trình, có quy tắc chuyển cấp nếu người nhận không phản hồi. Nếu nhiều tín hiệu xuất phát từ cùng một sự cố, grouping giúp gộp thông báo có liên quan. Inhibition có thể tạm ngăn cảnh báo phụ khi cảnh báo nguyên nhân hoặc sự cố cấp cao hơn đã hoạt động. Các quy tắc này cần được kiểm thử để tránh che mất một tác động độc lập.

Chỉ gửi page khi cần một người can thiệp ngay. Tình trạng cần theo dõi hoặc xử lý trong giờ làm việc có thể được gửi thành ticket hay thông báo không đánh thức người trực. Một cảnh báo page phải trả lời được: người nhận cần làm gì ngay bây giờ? Nếu không có hành động cụ thể, hãy xem lại ngưỡng, mức độ hoặc loại thông báo.

Runbook cần bắt đầu từ triệu chứng mà cảnh báo mô tả. Nội dung tối thiểu gồm cách xác nhận tác động, dashboard và truy vấn cần mở, các phụ thuộc cần kiểm tra, bước giảm thiểu an toàn, điều kiện chuyển cấp và tiêu chí xác nhận phục hồi. Không nên chỉ đưa một danh sách lệnh mà không giải thích khi nào dùng hoặc kết quả nào cần tìm.

## 6. Ví dụ: phát hiện suy giảm hành trình thanh toán

Giả sử một nền tảng có hành trình thanh toán trực tuyến. Người dùng cần gửi yêu cầu thanh toán và nhận được xác nhận cuối cùng. Chủ sở hữu nghiệp vụ xác định rằng lỗi thanh toán kéo dài làm người dùng bỏ dở giao dịch và có thể tạo yêu cầu hỗ trợ. Dịch vụ đã thống nhất SLO tỷ lệ thanh toán thành công là 99,9% trong cửa sổ 30 ngày.

**Bước 1 — Mô tả tác động.** Người dùng không hoàn tất được thanh toán. Yêu cầu phát hiện tập trung vào tỷ lệ giao dịch logic hoàn tất thành công, có thể phân tích theo khu vực hoặc kênh nếu các chiều này có ý nghĩa vận hành.

**Bước 2 — Định nghĩa SLI.** Tử số là số lượt thanh toán đủ điều kiện đã nhận xác nhận thành công cuối cùng; mẫu số là tổng số lượt thanh toán đủ điều kiện đã bắt đầu. Quy tắc xử lý giao dịch bị hủy bởi người dùng, yêu cầu thử lại và phản hồi không xác định phải được thống nhất trước. Metric chỉ dùng nhãn có số lượng giá trị hữu hạn, chẳng hạn `outcome`, `region` và `channel`.

**Bước 3 — Đặt điều kiện.** Tỷ lệ lỗi được tính từ tỷ lệ giao dịch không thành công. Burn rate được tính bằng tỷ lệ lỗi chia cho 0,1% ngân sách lỗi cho phép. Một ví dụ cảnh báo nhanh có thể yêu cầu burn rate vượt 14,4 lần trên cả cửa sổ 1 giờ và 5 phút. Với cửa sổ SLO 30 ngày, điều kiện này cho thấy ngân sách lỗi đang bị tiêu thụ rất nhanh. Đội dịch vụ cần xác nhận cặp ngưỡng và cửa sổ phù hợp với thời gian phản ứng thực tế trước khi đưa vào production.

**Bước 4 — Định tuyến và hành động.** Cảnh báo mức khẩn cấp cao được gửi đến đội sở hữu dịch vụ thanh toán và người trực hiện tại. Thông báo nêu tỷ lệ thành công, burn rate, khu vực hoặc kênh bị ảnh hưởng, lưu lượng mẫu, thời điểm bắt đầu và liên kết dashboard. Runbook hướng dẫn kiểm tra bước xác nhận cuối cùng, trạng thái nhà cung cấp thanh toán, thay đổi triển khai gần đây và cách giảm thiểu đã được phê duyệt.

**Bước 5 — Kiểm tra phục hồi.** Cảnh báo chỉ đóng khi điều kiện phục hồi được thỏa mãn theo cửa sổ đã định nghĩa và dữ liệu tiếp tục được thu thập. Đội trực xác nhận giao dịch thử nghiệm hoàn tất, tỷ lệ thành công trở lại mức chấp nhận được và không còn tồn đọng cần xử lý. Nếu metric biến mất, trạng thái đó phải được xử lý như vấn đề telemetry thay vì mặc định coi dịch vụ đã khỏe.

Một biểu thức tỷ lệ thành công minh họa trong Prometheus có thể trông như sau; tên metric và nhãn cần thay bằng quy ước thực tế của dịch vụ:

```promql
sum(rate(checkout_attempts_total{outcome="success"}[5m]))
/
sum(rate(checkout_attempts_total[5m]))
```

Biểu thức này chỉ có ý nghĩa nếu mỗi lần tăng counter tương ứng với một lượt thanh toán logic theo định nghĩa SLI. Nếu counter ghi nhận từng lần gọi hoặc retry, cần điều chỉnh instrumentation hoặc phép tính để tránh đếm trùng. Cũng cần có xử lý riêng cho trường hợp mẫu số bằng không và cảnh báo khi telemetry không được cập nhật.

## 7. Kiểm thử yêu cầu trước khi bật cảnh báo

Đừng xem việc biểu thức truy vấn chạy được là bằng chứng cảnh báo đã sẵn sàng. Kiểm thử toàn bộ chuỗi từ dữ liệu đến người nhận:

1. **Kiểm tra định nghĩa:** đối chiếu tử số, mẫu số, bộ lọc và cách tính với nghiệp vụ; xác nhận retry, hủy và lỗi phụ thuộc được xử lý đúng.
2. **Phát lại dữ liệu:** dùng dữ liệu lịch sử hoặc dữ liệu kiểm thử để xác nhận cảnh báo kích hoạt ở tình huống cần phát hiện và không kích hoạt ở dao động bình thường.
3. **Thử tình huống biên:** lưu lượng thấp, không có lưu lượng, metric bị mất, một khu vực lỗi riêng, lỗi ngắn rồi tự phục hồi và lỗi kéo dài.
4. **Kiểm tra thông báo:** xác nhận mức độ, nhãn, liên kết dashboard, đội nhận, grouping, inhibition và đường chuyển cấp.
5. **Diễn tập runbook:** để một người trực có thể dùng thông tin trong cảnh báo để xác nhận tác động, chọn bước xử lý và biết lúc nào cần chuyển cấp.
6. **Kiểm tra đóng cảnh báo:** xác nhận điều kiện phục hồi không quá nhạy gây chập chờn và không giữ cảnh báo mở sau khi sự cố đã kết thúc.

Sau khi triển khai, theo dõi chất lượng cảnh báo qua số lần page, tỷ lệ cảnh báo không cần hành động, cảnh báo bị bỏ qua, thời gian từ khi tác động bắt đầu đến khi được phát hiện và thời gian từ khi phát hiện đến khi có người phản ứng. Khi một cảnh báo thường xuyên không dẫn đến hành động, hãy xem lại định nghĩa tác động, chất lượng dữ liệu, ngưỡng và runbook. Khi một sự cố người dùng đã xảy ra nhưng không có cảnh báo, hãy tìm khoảng trống giữa hành trình, SLI và điều kiện kích hoạt.

## 8. Mẫu mô tả yêu cầu phát hiện

Có thể dùng mẫu sau trong quá trình trao đổi giữa chủ sở hữu nghiệp vụ, đội phát triển và đội vận hành:

```text
Tên yêu cầu phát hiện:
Hành trình nghiệp vụ:
Tác động người dùng cần nhận biết:
Phạm vi người dùng/giao dịch bị ảnh hưởng:
SLI và định nghĩa phép đo:
Nguồn telemetry và các chiều phân tích:
SLO hoặc ngưỡng tạm thời đã được thống nhất:
Điều kiện kích hoạt, cửa sổ và thời gian duy trì:
Điều kiện lưu lượng tối thiểu và xử lý thiếu dữ liệu:
Mức độ nghiêm trọng và thời gian phản ứng:
Đội sở hữu, kênh định tuyến và đường chuyển cấp:
Hành động đầu tiên và runbook:
Dashboard/truy vấn/bằng chứng chẩn đoán:
Điều kiện phục hồi:
Kịch bản và kết quả kiểm thử:
Người phê duyệt và ngày xem xét lại:
```

Trước khi chấp nhận một yêu cầu phát hiện, hãy kiểm tra rằng tác động được mô tả bằng ngôn ngữ nghiệp vụ; SLI đo đúng kết quả người dùng nhận được; ngưỡng và cửa sổ có căn cứ; người nhận có quyền và khả năng hành động; runbook có bước xử lý; và đường truyền cảnh báo đã được kiểm thử. Khi các yếu tố này rõ ràng, cảnh báo trở thành một cơ chế phát hiện sự cố có thể hành động, gắn với sức khỏe dịch vụ và mục tiêu trải nghiệm người dùng.
