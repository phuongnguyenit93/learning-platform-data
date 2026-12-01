# Phân biệt SLO nội bộ với cam kết mức dịch vụ (SLA)

Khi chuẩn bị đưa một dịch vụ vào production, nhóm cần xác định mức chất lượng mà dịch vụ phải duy trì và mức cam kết đã đưa ra với khách hàng hoặc bên sử dụng. Hai khái niệm thường được nhắc đến là **SLO (Service Level Objective)** và **SLA (Service Level Agreement)**. Chúng có liên quan nhưng phục vụ những mục đích khác nhau.

Trong bài này, **SLO nội bộ** là mục tiêu chất lượng mà nhóm dịch vụ đặt ra để điều hành, theo dõi và cải thiện độ tin cậy. **SLA** là thỏa thuận mức dịch vụ có tính cam kết giữa bên cung cấp và bên nhận dịch vụ, quy định chỉ số, cách đo, phạm vi, trách nhiệm và hệ quả khi không đạt cam kết. SLO giúp nhóm chủ động giữ chất lượng trong giới hạn mong muốn; SLA xác định điều mà các bên đã thống nhất và có thể viện dẫn khi đánh giá việc thực hiện cam kết.

SLO thường được đặt nghiêm ngặt hơn SLA để tạo khoảng đệm cho nhóm phát hiện và xử lý suy giảm trước khi vi phạm cam kết. Đây là cách thiết kế phổ biến, không phải quy luật bắt buộc: mục tiêu phải dựa trên nhu cầu người dùng, năng lực kỹ thuật, chi phí và điều khoản thực tế.

## 1. SLI, SLO và SLA liên hệ với nhau như thế nào?

Ba thuật ngữ thường đi cùng nhau:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh của chất lượng dịch vụ mà người dùng quan tâm, ví dụ tỷ lệ request thành công, độ trễ, tính sẵn sàng hoặc độ mới của dữ liệu.
- **SLO (Service Level Objective):** mục tiêu cần đạt của một SLI trong một cửa sổ thời gian hoặc phạm vi đo xác định, ví dụ 99,9% request hợp lệ hoàn thành thành công trong 30 ngày.
- **SLA (Service Level Agreement):** thỏa thuận giữa các bên về mức dịch vụ, cách đo, phạm vi áp dụng, trách nhiệm, ngoại lệ và biện pháp xử lý nếu cam kết không được đáp ứng.

SLI trả lời câu hỏi “đang đo điều gì và đo như thế nào?”. SLO trả lời “mức nào là mục tiêu?”. SLA trả lời “các bên đã cam kết điều gì và điều gì xảy ra nếu không đạt?”.

Ví dụ, một API có thể đo SLI là tỷ lệ request hợp lệ trả về kết quả thành công trong giới hạn độ trễ đã định. Nhóm đặt SLO nội bộ 99,9% trong cửa sổ 30 ngày. Hợp đồng với khách hàng quy định SLA 99,5% theo phương pháp đo và các ngoại lệ được ghi trong hợp đồng. Cùng một SLI có thể hỗ trợ cả SLO và SLA, nhưng định nghĩa, cửa sổ đo hoặc cách loại trừ sự kiện có thể khác nhau; không được mặc định hai con số có cùng mẫu số.

## 2. SLO nội bộ là mục tiêu điều hành dịch vụ

SLO nội bộ là mục tiêu mà service owner và nhóm vận hành sử dụng để biết dịch vụ đang đáp ứng kỳ vọng chất lượng đến đâu. SLO có thể được áp dụng cho toàn bộ dịch vụ, một luồng nghiệp vụ quan trọng, một API hoặc một nhóm người dùng. Nó giúp nhóm ra quyết định về phát hành, ưu tiên độ tin cậy, năng lực và đầu tư kỹ thuật.

Một SLO hữu ích cần có các thành phần sau:

1. **SLI được định nghĩa rõ:** sự kiện nào được tính, sự kiện nào bị loại, nguồn dữ liệu nào được dùng và cách tính ra sao.
2. **Mục tiêu định lượng:** ngưỡng cụ thể, chẳng hạn tỷ lệ thành công ít nhất 99,9%.
3. **Cửa sổ đánh giá:** theo ngày, 7 ngày, 28 ngày hoặc 30 ngày; cửa sổ cần phù hợp với cách vận hành và nhu cầu người dùng.
4. **Phạm vi:** dịch vụ, endpoint, vùng, tenant hoặc giao dịch nào được bao gồm.
5. **Owner:** người chịu trách nhiệm theo dõi, giải thích biến động và đề xuất hành động.
6. **Hành động khi lệch mục tiêu:** cảnh báo, điều tra, giảm tốc độ phát hành hoặc ưu tiên công việc độ tin cậy.

SLO không chỉ là con số đưa vào dashboard. Nếu nhóm không thống nhất cách tính hoặc không có dữ liệu đáng tin cậy, con số đó không thể dẫn dắt quyết định. Nếu SLO được đặt quá thấp, nhóm có thể bỏ qua trải nghiệm kém; nếu đặt quá cao so với nhu cầu và chi phí, nhóm có thể đầu tư quá mức vào độ tin cậy mà người dùng không cần.

### Ví dụ về các SLI và SLO

| Khía cạnh | SLI có thể đo | Ví dụ SLO nội bộ |
|---|---|---|
| Availability | Tỷ lệ request hợp lệ hoàn thành thành công | Ít nhất 99,9% trong 30 ngày |
| Latency | Tỷ lệ request hoàn thành dưới ngưỡng thời gian | Ít nhất 95% request dưới 300 ms trong 30 ngày |
| Freshness | Tỷ lệ bản ghi hoặc sự kiện đến trước giới hạn tuổi dữ liệu | Ít nhất 99% sự kiện đến trong vòng 2 phút |
| Durability | Tỷ lệ thao tác ghi được xác nhận và giữ bền vững theo định nghĩa | Mục tiêu theo yêu cầu dữ liệu và bằng chứng kiểm chứng |
| Correctness | Tỷ lệ kết quả đáp ứng quy tắc nghiệp vụ đã xác định | Mục tiêu theo luồng nghiệp vụ và cách lấy mẫu/đối soát |

Các giá trị trong bảng chỉ là ví dụ. Nhóm phải chọn ngưỡng dựa trên hành vi người dùng, phân bố tải, mức độ quan trọng và khả năng đo. Một SLI latency nên nêu rõ percentile hoặc tỷ lệ request dưới ngưỡng; chỉ ghi “latency dưới 300 ms” là chưa đủ vì không rõ đang xét trung bình, p95 hay mọi request.

## 3. SLA là thỏa thuận mức dịch vụ

SLA mô tả cam kết giữa bên cung cấp và bên nhận dịch vụ. Nó có thể nằm trong hợp đồng khách hàng, điều khoản dịch vụ, thỏa thuận với đối tác hoặc một thỏa thuận nội bộ có tính ràng buộc giữa các đơn vị. Trong môi trường doanh nghiệp, cần đọc đúng tài liệu áp dụng thay vì giả định mọi SLA đều có cùng cấu trúc.

Một SLA thường quy định:

- **Các bên và phạm vi:** dịch vụ, môi trường, khu vực, nhóm khách hàng và chức năng được cam kết.
- **Chỉ số và ngưỡng:** availability, latency, thời gian phản hồi hỗ trợ, thời gian khôi phục hoặc các chỉ số khác.
- **Phương pháp đo:** nguồn dữ liệu, công thức, mẫu số, chu kỳ báo cáo, múi giờ và cách xử lý sự kiện lỗi.
- **Cửa sổ và lịch áp dụng:** đo liên tục, theo tháng hoặc theo kỳ; thời gian bảo trì được xử lý thế nào.
- **Ngoại lệ:** trường hợp không tính vào mức vi phạm, nếu các bên đã thống nhất, chẳng hạn bảo trì có thông báo hoặc lỗi do điều kiện nằm ngoài phạm vi trách nhiệm.
- **Trách nhiệm các bên:** nghĩa vụ cung cấp, thông báo, phối hợp, hỗ trợ và cung cấp thông tin.
- **Biện pháp khi không đạt:** service credit, hoàn phí, quyền chấm dứt, kế hoạch khắc phục hoặc cơ chế khác theo hợp đồng.
- **Quy trình khiếu nại và báo cáo:** thời hạn thông báo, dữ liệu cần cung cấp và đầu mối xử lý.

Không phải SLA nào cũng có service credit hoặc hình thức bồi hoàn giống nhau. Hệ quả phụ thuộc vào nội dung thỏa thuận, luật áp dụng và điều kiện cụ thể. Nhóm kỹ thuật cần phối hợp với bộ phận phụ trách hợp đồng/pháp lý khi diễn giải nghĩa vụ; không tự suy ra trách nhiệm pháp lý từ một con số trên dashboard.

SLA cũng không nhất thiết phản ánh mọi khía cạnh chất lượng mà người dùng quan tâm. Một hợp đồng có thể chỉ cam kết availability, trong khi nhóm nội bộ vẫn cần theo dõi latency, freshness, correctness, tỷ lệ lỗi theo endpoint và các tín hiệu khác để vận hành tốt.

## 4. So sánh SLO nội bộ và SLA

| Khía cạnh | SLO nội bộ | SLA |
|---|---|---|
| Mục đích | Điều hành chất lượng và ưu tiên độ tin cậy | Xác định cam kết giữa các bên |
| Đối tượng chính | Service owner, SRE, Operations, nhóm phát triển | Nhà cung cấp và khách hàng/đối tác hoặc các bên trong thỏa thuận |
| Cách hình thành | Dựa trên nhu cầu người dùng, dữ liệu vận hành và khả năng kỹ thuật | Dựa trên thương lượng, hợp đồng, chính sách và phạm vi dịch vụ |
| Nội dung | SLI, mục tiêu, cửa sổ, phạm vi, owner và hành động | Chỉ số, công thức, cửa sổ, phạm vi, ngoại lệ, trách nhiệm và hệ quả |
| Mức mục tiêu | Thường có khoảng đệm cao hơn cam kết SLA | Mức cam kết chính thức đã thống nhất |
| Khi không đạt | Tiêu thụ error budget, điều tra và điều chỉnh ưu tiên kỹ thuật | Xử lý theo điều khoản, có thể gồm service credit hoặc biện pháp khác |
| Thay đổi | Nhóm có thể đề xuất và quản trị theo quy trình nội bộ | Thường cần quy trình phê duyệt hoặc thỏa thuận của các bên |
| Bằng chứng | Telemetry, SLI report, alert, error budget và review vận hành | Dữ liệu đo theo phương pháp được SLA quy định, báo cáo và hồ sơ liên quan |

Một SLO nội bộ có thể nghiêm ngặt hơn SLA để tạo vùng an toàn. Nếu SLA quy định availability 99,5%, nhóm có thể đặt SLO 99,9%. Khi SLO bắt đầu suy giảm, nhóm có cơ hội xử lý trước khi chạm ngưỡng cam kết. Tuy nhiên, mục tiêu nội bộ cần được chọn có cơ sở; không nên hứa một SLO không thể đo hoặc không thể duy trì.

## 5. Ví dụ số: SLO 99,9% và SLA 99,5%

Giả sử một dịch vụ có cửa sổ đánh giá 30 ngày liên tục, tổng thời gian là:

\[
30 \times 24 \times 60 = 43.200\text{ phút}
\]

Nếu SLI availability được đo theo thời gian và không có khoảng loại trừ, mức gián đoạn tối đa tương ứng là:

| Mục tiêu | Tỷ lệ không khả dụng cho phép | Thời gian gián đoạn tối đa trong 30 ngày |
|---|---:|---:|
| SLO 99,9% | 0,1% | 43,2 phút |
| SLA 99,5% | 0,5% | 216 phút (3 giờ 36 phút) |

Minh họa tương quan bằng thanh tỷ lệ (mỗi khối xấp xỉ 10 phút):

```text
SLO 99,9% | ████                                      | 43,2 phút
SLA 99,5% | ██████████████████████                    | 216 phút
```

Khoảng chênh lệch là vùng đệm để nhóm xử lý sự cố trước khi vi phạm SLA. Nhưng phép tính trên chỉ đúng khi SLI availability đo theo thời gian liên tục và cùng cửa sổ 30 ngày. Nếu SLI được đo theo request, mẫu số là tổng request hợp lệ; khi đó không thể quy đổi trực tiếp tỷ lệ lỗi thành số phút gián đoạn.

Ví dụ với SLI request-based:

\[
SLI = \frac{\text{số request hợp lệ thành công}}{\text{tổng request hợp lệ}} \times 100\%
\]

Nếu có 10.000.000 request hợp lệ trong kỳ và 99,9% thành công, số request lỗi được phép theo mục tiêu là 10.000. Một đợt lỗi ngắn lúc tải thấp có thể ảnh hưởng ít request; một lỗi ngắn vào giờ cao điểm có thể ảnh hưởng rất nhiều request. Vì vậy, phải chọn cách đo phản ánh trải nghiệm người dùng và quy định rõ request nào thuộc mẫu số.

## 6. Error budget: công cụ điều hành gắn với SLO

**Error budget** là mức lỗi hoặc mức không đáp ứng mục tiêu mà SLO cho phép trong cửa sổ đánh giá. Nó được tính từ mục tiêu SLO và định nghĩa SLI. Error budget giúp nhóm biết còn bao nhiêu “dư địa” trước khi mục tiêu bị vi phạm.

Với SLO availability 99,9% theo request, error budget là 0,1% số request hợp lệ trong cửa sổ. Với SLO 99,9% theo thời gian, ngân sách tương ứng là 0,1% thời gian trong cửa sổ. Hai cách tính không thể thay thế nhau nếu mẫu số khác nhau.

Nhóm có thể sử dụng error budget như sau:

- Khi ngân sách còn dồi dào, tiếp tục phát hành trong giới hạn quy trình và rủi ro thông thường.
- Khi tốc độ tiêu thụ ngân sách tăng nhanh, điều tra nguyên nhân, giảm phạm vi rollout hoặc tăng cường giám sát.
- Khi ngân sách gần cạn hoặc đã cạn, ưu tiên khắc phục độ tin cậy và cân nhắc hoãn thay đổi rủi ro cao theo chính sách nội bộ.
- Khi lỗi do một phụ thuộc hoặc nền tảng, phối hợp owner liên quan và ghi nhận tác động vào đúng SLI.

Error budget không phải quyền được phép gây lỗi cho đến khi dùng hết. Mục tiêu của nó là tạo cơ sở định lượng để cân bằng phát triển tính năng và độ tin cậy. Nhóm cần định nghĩa cách xử lý khi ngân sách cạn, ai có quyền quyết định ngoại lệ và điều kiện khôi phục nhịp phát hành.

### Theo dõi tốc độ tiêu thụ ngân sách

Chỉ nhìn tỷ lệ SLO tại thời điểm hiện tại có thể bỏ lỡ một đợt suy giảm đang diễn ra. Burn rate mô tả tốc độ tiêu thụ error budget so với tốc độ tương ứng để dùng hết ngân sách trong cửa sổ SLO. Ví dụ, burn rate 1 nghĩa là ngân sách đang được tiêu thụ đúng tốc độ để hết vào cuối cửa sổ; burn rate 5 nghĩa là nhanh gấp năm lần.

Nhóm có thể thiết lập cảnh báo theo nhiều cửa sổ để nhận ra sự cố nghiêm trọng nhanh và xu hướng suy giảm chậm. Ngưỡng cụ thể phụ thuộc vào SLO, lưu lượng và mức độ ảnh hưởng; không nên sao chép ngưỡng của dịch vụ khác mà không kiểm chứng.

## 7. Cách thiết kế SLO nội bộ từ nhu cầu người dùng

SLO nên bắt đầu từ hành trình và kết quả mà người dùng cần, sau đó chọn SLI phản ánh chất lượng đó.

### Bước 1: Xác định dịch vụ và hành trình quan trọng

Liệt kê các giao dịch chính, ví dụ đăng nhập, tìm kiếm, tạo đơn, thanh toán hoặc truy xuất báo cáo. Xác định chức năng nào ảnh hưởng trực tiếp đến người dùng và chức năng nào có thể suy giảm tạm thời.

### Bước 2: Chọn SLI phù hợp

Với mỗi hành trình, xác định sự kiện tốt và sự kiện xấu. Ví dụ, request chỉ được tính là tốt nếu trả về kết quả nghiệp vụ đúng và hoàn thành trong thời gian cho phép. Một HTTP 200 không nhất thiết là thành công nếu nội dung trả về báo giao dịch thất bại hoặc dữ liệu không hợp lệ.

### Bước 3: Chốt mẫu số và điều kiện đo

Xác định request nào được tính, có loại health check hoặc traffic nội bộ không, cách xử lý request bị hủy, retry, timeout và lỗi từ client. Định nghĩa phải nhất quán để nhóm không thể vô tình cải thiện SLI chỉ bằng cách loại bỏ các request lỗi.

### Bước 4: Chọn mục tiêu và cửa sổ

Dùng dữ liệu lịch sử, nhu cầu người dùng, mức độ quan trọng và chi phí để chọn ngưỡng. Chọn cửa sổ đủ dài để phản ánh độ tin cậy nhưng cũng đủ nhạy để phát hiện vấn đề. Có thể dùng cửa sổ trượt 28 hoặc 30 ngày cho mục tiêu tổng thể, kèm cửa sổ ngắn để cảnh báo burn rate.

### Bước 5: Gắn owner và hành động

Mỗi SLO cần có owner, dashboard, cảnh báo, quy trình review và hành động khi lệch mục tiêu. Xác định ai có quyền điều chỉnh mục tiêu, ai chấp nhận rủi ro và cách thông báo khi thay đổi ảnh hưởng đến SLA.

### Bước 6: Xem xét lại định kỳ

Đánh giá SLO khi hành vi người dùng, kiến trúc, tải, phụ thuộc, mô hình kinh doanh hoặc điều khoản SLA thay đổi. Một SLO được đặt từ dữ liệu của giai đoạn thử nghiệm có thể không còn phù hợp sau khi dịch vụ tăng trưởng.

## 8. Đồng bộ SLO nội bộ với SLA

Nhóm kỹ thuật cần hiểu SLA để biết cam kết bên ngoài, nhưng nên điều hành dịch vụ bằng SLO và các SLI đủ chi tiết. Quy trình đồng bộ có thể gồm:

1. Đọc đúng bản SLA hiện hành và xác định bên chịu trách nhiệm diễn giải điều khoản.
2. Trích xuất chỉ số, phạm vi, cửa sổ, mẫu số, ngoại lệ, quy tắc báo cáo và hệ quả khi vi phạm.
3. Xác định SLI nội bộ tương ứng; nếu phương pháp đo khác, ghi rõ sự khác biệt.
4. Chọn SLO nội bộ có khoảng đệm phù hợp để phát hiện suy giảm sớm.
5. Thiết lập dashboard và cảnh báo cho cả mục tiêu nội bộ lẫn nguy cơ vi phạm SLA.
6. Định nghĩa cách chuyển cấp khi error budget tiêu thụ nhanh hoặc SLA có nguy cơ bị vi phạm.
7. Định kỳ đối chiếu báo cáo kỹ thuật với báo cáo SLA chính thức.

Không nên dùng một dashboard SLO làm bằng chứng duy nhất cho việc tuân thủ SLA nếu hợp đồng quy định nguồn dữ liệu, cửa sổ hoặc ngoại lệ khác. Cần duy trì phép đo và báo cáo theo đúng điều khoản cam kết.

### SLA, OLA và trách nhiệm giữa các nhóm

Trong tổ chức lớn, SLA với khách hàng có thể được hỗ trợ bởi **OLA (Operational Level Agreement)** giữa các nhóm nội bộ. Ví dụ, nhóm sản phẩm cam kết SLA availability với khách hàng, trong khi nhóm Platform có OLA về thời gian phản hồi sự cố hạ tầng hoặc năng lực hỗ trợ. OLA giúp phân chia trách nhiệm vận hành bên trong; nó không tự động thay đổi nghĩa vụ của tổ chức với khách hàng.

Nếu SLA phụ thuộc vào nhiều nhóm, cần ánh xạ mỗi cam kết đến các SLO và OLA có liên quan. Tổng hợp các mục tiêu nội bộ phải tính đến phần thời gian và độ tin cậy mà mỗi phụ thuộc tiêu thụ. Không thể đơn giản lấy SLO của từng thành phần rồi cộng hoặc nhân một cách máy móc mà không xét kiến trúc, tính độc lập lỗi và cách đo đầu cuối.

## 9. Dùng SLO và SLA trong Operational Readiness Review

Trong ORR, nhóm cần chứng minh rằng mục tiêu nội bộ có thể đo được và cam kết bên ngoài có thể được đáp ứng bằng năng lực thực tế.

Các câu hỏi cần xem xét:

- SLI có định nghĩa, mẫu số, nguồn dữ liệu và owner rõ ràng không?
- SLO có phản ánh hành trình quan trọng và được chọn dựa trên nhu cầu người dùng không?
- SLA hiện hành đã được xác định đúng phạm vi, cửa sổ, ngoại lệ và phương pháp đo chưa?
- SLO nội bộ có khoảng đệm hợp lý so với SLA và các cam kết khác không?
- Dashboard, alert và burn-rate alert đã được thử trong môi trường phù hợp chưa?
- Nhóm biết phải làm gì khi SLO suy giảm, error budget gần cạn hoặc có nguy cơ vi phạm SLA không?
- Các phụ thuộc có mục tiêu và giới hạn phù hợp để hỗ trợ SLO đầu cuối không?
- Owner, lịch trực, escalation, báo cáo khách hàng và quy trình xử lý vi phạm cam kết đã rõ chưa?
- Bằng chứng đo lường có thể truy vết, còn hiệu lực và khớp với phiên bản production dự kiến không?

Bằng chứng có thể gồm định nghĩa SLI, tài liệu SLO, SLA hiện hành, dashboard, truy vấn đo, kết quả kiểm tra alert, báo cáo error budget, load test, lịch trực và quy trình thông báo. Nếu SLA do bộ phận khác quản lý, service owner cần xác nhận đã có bản cam kết áp dụng và hiểu các nghĩa vụ kỹ thuật liên quan.

Một dịch vụ không nên được coi là sẵn sàng chỉ vì có con số SLO trong tài liệu. Nếu metric không được thu thập, alert chưa định tuyến, owner chưa xác nhận hoặc năng lực không đáp ứng mục tiêu, nhóm chưa có bằng chứng vận hành đầy đủ. Tương tự, việc chưa vi phạm SLA trong giai đoạn thử nghiệm không chứng minh dịch vụ có đủ năng lực cho tải production.

## 10. Ví dụ: API đặt hàng có SLO nội bộ và SLA khách hàng

Một doanh nghiệp cung cấp API đặt hàng cho đối tác. Hợp đồng quy định availability tối thiểu 99,5% theo tháng, với công thức và ngoại lệ cụ thể. Nhóm dịch vụ chọn SLO nội bộ 99,9% theo tỷ lệ request hợp lệ thành công trong cửa sổ trượt 30 ngày. Ngoài ra, nhóm theo dõi p95 latency dưới 300 ms và tỷ lệ sự kiện đơn hàng được chuyển đến hệ thống downstream trong vòng 2 phút.

Nhóm xây dashboard theo dõi từng SLI, đặt cảnh báo khi burn rate tăng nhanh và giao service owner chịu trách nhiệm review error budget. Khi availability xuống dưới SLO nhưng vẫn cao hơn ngưỡng SLA, nhóm vẫn điều tra và ưu tiên khắc phục vì mục tiêu nội bộ đã bị vi phạm. Việc chưa chạm SLA không phải lý do để bỏ qua suy giảm chất lượng.

Trong một tháng có sự cố làm tỷ lệ request thành công giảm mạnh, nhóm xác định thời gian, số request bị ảnh hưởng, phạm vi tenant và nguyên nhân từ một phụ thuộc dùng chung. SRE xử lý sự cố và cập nhật báo cáo SLO; bộ phận chịu trách nhiệm hợp đồng xác định cách tính SLA theo điều khoản, bao gồm các ngoại lệ được quy định. Nếu SLA bị vi phạm, tổ chức thực hiện quy trình thông báo và biện pháp đã thỏa thuận. Nhóm cập nhật runbook, cảnh báo và kế hoạch giảm phụ thuộc để hạn chế tái diễn.

Ví dụ này cho thấy SLO là tín hiệu điều hành hằng ngày, còn SLA là cam kết cần được xác định và báo cáo theo thỏa thuận. Hai hệ thống đo cần nhất quán ở mức có thể đối chiếu, đồng thời tôn trọng sự khác nhau về phạm vi và quy tắc.

## 11. Những nhầm lẫn thường gặp

- **SLO và SLA là một con số:** chúng có thể dùng cùng SLI nhưng khác mục đích, phạm vi, cửa sổ hoặc quy tắc đo.
- **SLA luôn là 99,9%:** không có ngưỡng phổ quát; mức cam kết phụ thuộc dịch vụ, hợp đồng và nhu cầu khách hàng.
- **SLO càng cao càng tốt:** mục tiêu cần phù hợp với nhu cầu, chi phí và khả năng kỹ thuật; độ tin cậy dư thừa có thể làm chậm phát triển mà không tạo thêm giá trị tương xứng.
- **Chưa vi phạm SLA nghĩa là dịch vụ đang khỏe:** nhóm có thể đã vi phạm SLO nội bộ hoặc đang tiêu thụ error budget quá nhanh.
- **Có SLO nghĩa là có SLA:** SLO nội bộ không tự tạo ra nghĩa vụ hợp đồng.
- **SLA có service credit trong mọi trường hợp:** hệ quả phải đọc từ điều khoản thực tế.
- **Availability theo thời gian giống availability theo request:** hai cách đo có mẫu số khác nhau và có thể phản ánh trải nghiệm khác nhau.
- **SLO được đặt một lần là đủ:** mục tiêu cần được xem xét khi tải, hành trình, kiến trúc hoặc cam kết thay đổi.
- **Error budget là số lỗi được phép bỏ qua:** ngân sách là công cụ quản trị; nhóm vẫn cần xử lý sự cố và bảo vệ người dùng.

## 12. Checklist xác nhận SLO và SLA trước go-live

Trước khi trình ORR, hãy kiểm tra:

1. Các hành trình và chức năng quan trọng của người dùng đã được xác định chưa?
2. Mỗi SLI có công thức, mẫu số, phạm vi, nguồn dữ liệu và owner chưa?
3. SLO có mục tiêu, cửa sổ đánh giá và hành động khi lệch mục tiêu chưa?
4. Error budget có được tính theo đúng loại SLI và có quy trình xử lý khi tiêu thụ nhanh không?
5. SLA hiện hành đã được xác nhận, gồm chỉ số, cửa sổ, ngoại lệ, trách nhiệm và hệ quả chưa?
6. SLO nội bộ có đủ khoảng đệm để phát hiện nguy cơ vi phạm SLA không?
7. Dashboard, alert và cảnh báo burn rate đã được thử và định tuyến đúng chưa?
8. Các phụ thuộc và OLA nội bộ có hỗ trợ mục tiêu đầu cuối không?
9. Owner, lịch trực, escalation và quy trình báo cáo khi có nguy cơ vi phạm SLA đã rõ chưa?
10. Bằng chứng đo lường và quyết định chấp nhận rủi ro có thể truy vết không?

Khi SLO được định nghĩa rõ và SLA được hiểu đúng, nhóm có thể quản lý chất lượng bằng dữ liệu trước khi vi phạm cam kết. Đây là cơ sở để đánh giá dịch vụ có đủ năng lực duy trì trải nghiệm đã hứa và có thể vận hành production một cách có kiểm soát.
