# Sẵn sàng vận hành là gì và vì sao cần đánh giá?

Một dịch vụ có thể khởi động thành công, vượt qua kiểm thử chức năng và triển khai xong lên production, nhưng vẫn chưa sẵn sàng để được vận hành. Khi có lỗi, không ai biết đội nào chịu trách nhiệm; cảnh báo không đến đúng người; dashboard không cho thấy người dùng đang gặp vấn đề; runbook thiếu bước khôi phục; hoặc hệ thống không chịu được tải thực tế. Những khoảng trống đó thường chỉ lộ ra khi dịch vụ đã ảnh hưởng đến khách hàng.

**Sẵn sàng vận hành (operational readiness)** là mức độ một dịch vụ đã có đủ con người, quy trình, thông tin và năng lực kỹ thuật để được đưa vào production, theo dõi, hỗ trợ, xử lý sự cố và phục hồi một cách an toàn. Đánh giá readiness giúp xác định những điều kiện cần có trước khi phát hành, làm rõ rủi ro còn lại và quyết định liệu dịch vụ có thể triển khai hay cần khắc phục thêm.

Trong module DevOps Reliability Operations, chủ đề này đặt nền tảng cho việc đánh giá mức sẵn sàng trước production. Phạm vi xem xét đi từ quyền sở hữu dịch vụ, SLI/SLO và năng lực hệ thống đến khả năng quan sát, cảnh báo, runbook và ứng phó sự cố. Kết quả được tổng hợp trong **Operational Readiness Review (ORR)** để hỗ trợ quyết định triển khai và bàn giao vận hành dựa trên bằng chứng.

## 1. Operational readiness bao gồm điều gì?

Một dịch vụ sẵn sàng vận hành khi tổ chức có thể trả lời rõ ba câu hỏi:

1. **Ai chịu trách nhiệm?** Có đội sở hữu dịch vụ, người trực, tuyến hỗ trợ và quyền ra quyết định khi xảy ra sự cố hay chưa?
2. **Làm sao biết dịch vụ đang khỏe mạnh?** Có chỉ số phản ánh trải nghiệm người dùng, mục tiêu độ tin cậy, dashboard và cảnh báo có thể hành động hay chưa?
3. **Làm gì khi có sự cố?** Có quy trình chẩn đoán, giảm tác động, khôi phục, liên lạc và học hỏi sau sự cố hay chưa?

Ba câu hỏi này liên kết với nhau. Có dashboard nhưng không có người nhận cảnh báo thì khả năng phát hiện không dẫn đến hành động. Có người trực nhưng không có runbook hoặc quyền truy cập cần thiết thì việc xử lý dễ chậm trễ. Có runbook nhưng chưa từng thử khôi phục thì đội vận hành chưa có bằng chứng rằng các bước đó thực sự hiệu quả.

Các khía cạnh thường được đánh giá gồm:

| Khía cạnh | Điều cần xác nhận | Ví dụ về bằng chứng |
|---|---|---|
| Quyền sở hữu và hỗ trợ | Đội chịu trách nhiệm, phạm vi hỗ trợ, lịch trực và tuyến escalation đã rõ | Service catalog, ma trận trách nhiệm, lịch on-call, danh sách liên hệ |
| Kiến trúc và phụ thuộc | Luồng xử lý quan trọng, thành phần phụ thuộc và điểm lỗi có thể ảnh hưởng đến dịch vụ đã được nhận diện | Sơ đồ kiến trúc, dependency map, danh sách giả định và giới hạn |
| SLI, SLO và độ tin cậy | Có cách đo chất lượng dịch vụ và mục tiêu phù hợp với nhu cầu kinh doanh | Định nghĩa SLI, SLO, dashboard, báo cáo error budget |
| Năng lực và hiệu năng | Hệ thống đáp ứng tải dự kiến, có headroom và có kế hoạch khi nhu cầu tăng | Kết quả load test, capacity plan, giới hạn tài nguyên và quota |
| Observability | Có log, metric, trace và dashboard đủ để phát hiện, khoanh vùng vấn đề | Dashboard, truy vấn mẫu, trace của luồng quan trọng |
| Cảnh báo | Cảnh báo phản ánh vấn đề cần hành động, có mức độ ưu tiên và người nhận phù hợp | Alert rules, lịch sử cảnh báo, routing và liên kết runbook |
| Runbook và tài liệu | Các thao tác thường gặp và tình huống lỗi đã có hướng dẫn rõ ràng | Runbook xử lý lỗi, quy trình rollback, hướng dẫn khôi phục |
| Ứng phó sự cố | Đội biết cách phân loại mức độ, điều phối, thông báo và phục hồi | Incident procedure, escalation policy, kết quả diễn tập |
| Khả năng phục hồi và bảo vệ dữ liệu | Có phương án backup, restore, failover và mục tiêu khôi phục phù hợp | Kết quả thử restore, kế hoạch DR, RTO/RPO đã thống nhất |
| Bảo mật và thay đổi | Quyền truy cập, secrets, audit và quy trình phát hành được kiểm soát | Access review, cấu hình quản lý secrets, pipeline, kế hoạch rollback |

Danh sách này là khung đánh giá. Mức độ chi tiết của từng mục phụ thuộc vào mức độ quan trọng của dịch vụ, dữ liệu mà dịch vụ xử lý, lượng người dùng, phạm vi ảnh hưởng khi lỗi và các yêu cầu kinh doanh hoặc pháp lý.

### Quyền sở hữu phải rõ trước khi phát hành

Mỗi dịch vụ cần có một đội chịu trách nhiệm xuyên suốt, từ phát triển đến vận hành. Quyền sở hữu nên làm rõ:

- Đội nào chịu trách nhiệm về tính đúng đắn và độ tin cậy của dịch vụ.
- Ai nhận page ngoài giờ và ai là tuyến hỗ trợ tiếp theo.
- Ai có quyền quyết định rollback, tắt tính năng hoặc chuyển sang phương án dự phòng.
- Đội nào quản lý từng phụ thuộc quan trọng và cách liên hệ khi phụ thuộc gặp sự cố.
- Tài liệu và cấu hình vận hành được lưu ở đâu, ai cập nhật và xem xét định kỳ.

Tên một cá nhân trong tài liệu không thay thế được cơ chế sở hữu của một đội. Lịch trực, quyền truy cập và tuyến escalation phải hoạt động được trong thực tế, kể cả khi một thành viên vắng mặt.

### Mục tiêu độ tin cậy phải đo được

Đánh giá readiness cần xác định dịch vụ đang cung cấp điều gì cho người dùng và đo chất lượng đó như thế nào.

- **SLI (Service Level Indicator)** là chỉ số đo một khía cạnh của dịch vụ, chẳng hạn tỷ lệ request thành công, độ trễ hoặc tính sẵn sàng.
- **SLO (Service Level Objective)** là mục tiêu nội bộ đặt ra cho một SLI trong một khoảng thời gian xác định.
- **SLA (Service Level Agreement)** là cam kết dịch vụ với khách hàng hoặc bên sử dụng, thường đi kèm điều khoản và hệ quả khi không đạt cam kết.

SLI cần có định nghĩa rõ về cách tính, nguồn dữ liệu, phạm vi request và cách xử lý trường hợp ngoại lệ. SLO cần phản ánh kỳ vọng thực tế của người dùng và mức độ quan trọng của dịch vụ. Nếu chỉ đo CPU hoặc bộ nhớ mà không đo kết quả người dùng nhận được, đội vận hành có thể bỏ sót một dịch vụ đang lỗi dù tài nguyên vẫn bình thường.

**Error budget** biểu thị mức suy giảm cho phép tương ứng với SLO trong một cửa sổ đánh giá. Khi ngân sách lỗi được tiêu thụ nhanh, đội có cơ sở để ưu tiên ổn định hệ thống, giảm tốc độ phát hành hoặc điều tra nguyên nhân. Cách sử dụng error budget cần được thống nhất trước để các quyết định vận hành không phụ thuộc vào cảm tính.

### Khả năng quan sát và cảnh báo phải dẫn đến hành động

Observability giúp đội vận hành hiểu điều gì đang diễn ra bên trong hệ thống từ các tín hiệu bên ngoài. Ba loại dữ liệu thường được kết hợp là:

- **Metrics** cho biết xu hướng và trạng thái định lượng theo thời gian, như tỷ lệ lỗi, độ trễ, lưu lượng và mức sử dụng tài nguyên.
- **Logs** ghi lại sự kiện và ngữ cảnh xử lý, giúp tìm nguyên nhân của một request hoặc một lỗi cụ thể.
- **Traces** cho thấy một request đi qua những thành phần nào và thời gian được tiêu thụ ở từng bước.

Dashboard nên ưu tiên các luồng nghiệp vụ quan trọng và các chỉ số liên quan trực tiếp đến SLI/SLO. Cảnh báo nên phát ra khi có vấn đề cần người can thiệp, chỉ rõ mức độ ảnh hưởng, đội nhận xử lý và hành động tiếp theo. Cảnh báo quá nhạy hoặc lặp lại liên tục gây mệt mỏi cho người trực; cảnh báo chỉ dựa trên tài nguyên nhưng không liên hệ với tác động dịch vụ có thể tạo nhiều nhiễu.

Một cảnh báo có giá trị thường trả lời được: điều gì đang bất thường, mức độ nghiêm trọng ra sao, ai cần phản hồi, cần kiểm tra dashboard nào và runbook nào hướng dẫn bước xử lý.

### Runbook và ứng phó sự cố phải dùng được

Runbook là hướng dẫn thực hành cho một thao tác hoặc tình huống vận hành cụ thể. Một runbook tốt nêu rõ:

- Dấu hiệu hoặc điều kiện kích hoạt.
- Phạm vi ảnh hưởng và các kiểm tra ban đầu.
- Các bước xử lý theo thứ tự, quyền truy cập cần thiết và kết quả mong đợi.
- Cách xác nhận dịch vụ đã phục hồi.
- Điều kiện dừng, rollback hoặc escalation.
- Đội sở hữu, người cập nhật và thời điểm rà soát gần nhất.

Quy trình ứng phó sự cố cần xác định cách phân loại mức độ nghiêm trọng, vai trò điều phối, người xử lý kỹ thuật, người phụ trách truyền thông và tuyến escalation. Sau sự cố, đội cần ghi nhận dòng thời gian, tác động, nguyên nhân góp phần và hành động ngăn tái diễn. Diễn tập tình huống và thử runbook giúp phát hiện các bước thiếu quyền truy cập, phụ thuộc chưa được ghi lại hoặc giả định không còn đúng.

## 2. Vì sao cần đánh giá readiness trước production?

Đánh giá trước production giúp phát hiện các khoảng trống vận hành khi chi phí sửa chữa và tác động đến người dùng còn thấp. Nó tạo ra một quyết định có căn cứ về rủi ro và trách nhiệm, thay vì dựa vào cảm giác rằng “build đã xong” hoặc “deploy đã thành công”.

### Giảm rủi ro và giới hạn tác động

Một lỗi trong production có thể ảnh hưởng đến giao dịch, dữ liệu, doanh thu hoặc niềm tin của khách hàng. Việc xem xét phụ thuộc, giới hạn tài nguyên, backup, khả năng rollback và phương án phục hồi giúp đội nhận diện trước những điểm có thể gây gián đoạn lớn. Readiness không loại bỏ mọi lỗi; nó giúp tổ chức phát hiện sớm hơn, phản ứng có tổ chức hơn và giảm thời gian cũng như phạm vi ảnh hưởng.

### Bảo đảm có người chịu trách nhiệm

Khi ownership và tuyến hỗ trợ rõ ràng, sự cố không bị trì hoãn vì các đội tranh luận ai phải xử lý. Đội phát triển biết trách nhiệm sau khi phát hành; đội vận hành biết khi nào cần can thiệp và liên hệ ai; các đội phụ thuộc biết cách phối hợp. Việc bàn giao vì vậy trở thành chuyển giao trách nhiệm có thông tin, thay vì chỉ gửi một thông báo rằng dịch vụ đã lên production.

### Bảo vệ trải nghiệm người dùng và mục tiêu kinh doanh

SLO gắn chất lượng kỹ thuật với trải nghiệm người dùng. Đánh giá readiness giúp xác nhận rằng đội biết cách đo tính sẵn sàng, độ trễ và tỷ lệ lỗi của các luồng quan trọng; đồng thời có cảnh báo khi chất lượng suy giảm. Điều này giúp tổ chức phản ứng trước khi một vấn đề nhỏ lan thành sự cố lớn hoặc vi phạm cam kết dịch vụ.

### Kiểm tra năng lực chịu tải và phục hồi

Một dịch vụ hoạt động ổn định trong môi trường kiểm thử có thể gặp vấn đề khi lưu lượng tăng, dữ liệu lớn hơn hoặc một phụ thuộc bên ngoài chậm đi. Load test, kiểm tra giới hạn, thử failover và thử restore cung cấp bằng chứng về hành vi của hệ thống trong điều kiện bất lợi. Những kết quả này giúp xác định headroom, điểm nghẽn và thời gian phục hồi có thực tế hay không.

### Tăng tốc độ xử lý sự cố và giảm phụ thuộc vào cá nhân

Dashboard, log, trace và runbook được chuẩn bị tốt giúp người trực khoanh vùng vấn đề nhanh hơn. Quy trình escalation và diễn tập giúp thành viên mới có thể tham gia xử lý mà không phải dựa hoàn toàn vào trí nhớ của một kỹ sư đã xây dựng hệ thống. Tổ chức cũng giữ lại được tri thức sau sự cố thông qua tài liệu và hành động cải tiến.

### Tạo quyết định triển khai minh bạch

ORR đưa các rủi ro, bằng chứng và hành động còn thiếu vào cùng một cuộc trao đổi giữa các bên liên quan. Người quyết định có thể thấy rõ điều kiện nào đã đạt, điều kiện nào còn thiếu, tác động có thể xảy ra và ai chịu trách nhiệm xử lý. Nếu chấp nhận một rủi ro còn lại, quyết định đó cần được ghi nhận cùng lý do, người chấp thuận và thời hạn xem xét.

## 3. Operational Readiness Review (ORR) diễn ra như thế nào?

ORR là hoạt động rà soát có cấu trúc để xác nhận một dịch vụ đáp ứng các điều kiện vận hành đã thống nhất. Thành phần tham gia thường gồm đội sở hữu dịch vụ, đại diện vận hành hoặc SRE, bảo mật, nền tảng và các đội quản lý phụ thuộc quan trọng. Thành phần cụ thể thay đổi theo kiến trúc và mức độ rủi ro.

Một quy trình ORR điển hình gồm năm bước:

1. **Xác định phạm vi và mức độ quan trọng.** Làm rõ dịch vụ, luồng nghiệp vụ cần bảo vệ, người dùng bị ảnh hưởng, dữ liệu được xử lý, phụ thuộc và mức độ tác động nếu dịch vụ gián đoạn.
2. **Chuẩn bị bằng chứng.** Thu thập sơ đồ kiến trúc, thông tin ownership, SLI/SLO, dashboard, alert rules, kết quả kiểm thử tải, tài liệu backup/restore, runbook và kế hoạch phát hành.
3. **Rà soát từng điều kiện.** Đối chiếu bằng chứng với tiêu chí đã thống nhất. Ghi rõ khoảng trống, rủi ro, tác động và điều kiện cần bổ sung; tránh đánh dấu đạt chỉ vì một tài liệu có tồn tại.
4. **Đưa ra quyết định.** Chọn trạng thái phù hợp với bằng chứng và mức rủi ro. Ghi lại người quyết định, lý do, điều kiện triển khai và các hành động còn mở.
5. **Theo dõi và bàn giao.** Giao từng hành động cho một đội hoặc người chịu trách nhiệm, đặt thời hạn, xác nhận quyền trực và quyền truy cập, sau đó cập nhật kết quả rà soát khi cần.

Luồng quyết định có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["Xác định phạm vi và rủi ro"] --> B["Thu thập bằng chứng"]
    B --> C["Rà soát readiness"]
    C --> D{"Các điều kiện vận hành đã đạt?"}
    D -->|"Đạt"| E["Ready: cho phép triển khai theo kế hoạch"]
    D -->|"Còn thiếu nhưng có thể chấp nhận"| F["Ready with actions: ghi điều kiện, owner và hạn xử lý"]
    D -->|"Có blocker nghiêm trọng"| G["Not ready: khắc phục và rà soát lại"]
    F --> H["Theo dõi hành động"]
    H --> C
    G --> H
    E --> I["Bàn giao và theo dõi sau phát hành"]
~~~

### Quyết định phải đi kèm điều kiện rõ ràng

Có thể dùng ba trạng thái sau để truyền đạt kết quả ORR:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Ready** | Các điều kiện quan trọng đã có bằng chứng đáp ứng | Có thể triển khai theo kế hoạch và duy trì theo dõi sau phát hành |
| **Ready with actions** | Còn khoảng trống có rủi ro chấp nhận được và có biện pháp kiểm soát | Ghi rõ hành động, owner, thời hạn, người chấp nhận rủi ro và điều kiện cần hoàn thành |
| **Not ready** | Có blocker khiến dịch vụ chưa thể được hỗ trợ hoặc phục hồi an toàn | Hoãn triển khai liên quan, xử lý blocker và thực hiện lại phần rà soát cần thiết |

Không nên dùng trạng thái Ready with actions để hợp thức hóa một rủi ro nghiêm trọng. Ví dụ, chưa có đội chịu trách nhiệm hoặc không có cách nhận và xử lý cảnh báo quan trọng thường là blocker. Một thiếu sót tài liệu ít ảnh hưởng hơn có thể được chấp nhận có điều kiện nếu đã xác định rõ người xử lý, thời hạn và cách kiểm soát rủi ro trong thời gian chờ.

## 4. Ví dụ: đánh giá một API thanh toán trước khi phát hành

Giả sử một đội chuẩn bị đưa API thanh toán mới vào production. Kiểm thử chức năng đều thành công, nhưng ORR phát hiện một số câu hỏi chưa có bằng chứng:

| Câu hỏi trong ORR | Bằng chứng cần xem | Nếu chưa có bằng chứng |
|---|---|---|
| Đội nào chịu trách nhiệm khi thanh toán lỗi ngoài giờ? | Ownership, lịch trực và escalation path | Chưa thể xác nhận sự cố sẽ được tiếp nhận đúng lúc |
| Làm sao phát hiện người dùng không thanh toán được? | SLI cho tỷ lệ giao dịch thành công, dashboard và cảnh báo | Có thể chỉ phát hiện khi khách hàng phản ánh |
| Hệ thống chịu được tải cao điểm không? | Kết quả load test và giới hạn kết nối tới các phụ thuộc | Chưa biết điểm nghẽn và mức headroom |
| Nếu nhà cung cấp thanh toán chậm hoặc không phản hồi thì sao? | Timeout, retry có giới hạn, xử lý trạng thái không chắc chắn và runbook | Có nguy cơ giữ request quá lâu hoặc xử lý giao dịch lặp |
| Nếu bản phát hành gây lỗi thì khôi phục thế nào? | Kế hoạch rollback, kiểm tra tương thích dữ liệu và tiêu chí kích hoạt | Rollback có thể không an toàn hoặc không đủ nhanh |
| Nếu dữ liệu cần khôi phục thì làm thế nào? | Quy trình restore và kết quả thử nghiệm | Backup tồn tại nhưng chưa chứng minh có thể khôi phục |

Đội có thể bổ sung bằng chứng bằng cách kiểm tra lịch trực, chạy thử luồng giao dịch ở tải dự kiến, diễn tập tình huống phụ thuộc bị timeout, xác minh hành vi retry và thử quy trình khôi phục. Nếu một điều kiện quan trọng vẫn chưa được chứng minh, ORR cần ghi nhận đó là rủi ro hoặc blocker thay vì mặc định rằng hệ thống sẽ hoạt động như mong đợi.

Các con số mục tiêu như tỷ lệ giao dịch thành công, độ trễ hay thời gian phục hồi phải được xác định theo yêu cầu kinh doanh và đặc tính của dịch vụ. Một giá trị phù hợp với API nội bộ có thể không đủ cho luồng thanh toán hoặc dịch vụ có tác động lớn đến khách hàng.

## 5. Thế nào là bằng chứng readiness đáng tin cậy?

Một câu trả lời “đã cấu hình” hoặc “đội đã chuẩn bị” chưa đủ để chứng minh readiness. Bằng chứng nên có các đặc điểm sau:

- **Cụ thể:** chỉ rõ dịch vụ, môi trường, luồng xử lý và điều kiện được kiểm tra.
- **Có thể kiểm tra lại:** người tham gia ORR có thể mở dashboard, truy vấn, kết quả kiểm thử hoặc tài liệu gốc để xác nhận.
- **Còn phù hợp:** bằng chứng phản ánh phiên bản kiến trúc, cấu hình và quy trình sắp đưa vào production.
- **Đã thử trong thực tế:** các thao tác quan trọng như rollback, failover, restore và escalation đã được diễn tập hoặc kiểm chứng ở môi trường phù hợp.
- **Có người chịu trách nhiệm:** mỗi khoảng trống và hành động tiếp theo đều có owner cùng thời hạn.

Ví dụ, tài liệu backup chỉ chứng minh rằng một quy trình đã được mô tả. Kết quả restore thành công với dữ liệu và thời gian được ghi nhận mới cho thấy tổ chức có bằng chứng về khả năng khôi phục. Tương tự, việc tạo một alert rule chưa chứng minh người trực sẽ nhận được cảnh báo; cần kiểm tra cả routing, quyền truy cập và phản hồi thực tế.

## 6. Những hiểu lầm thường gặp

**“Ứng dụng chạy được nghĩa là đã sẵn sàng.”** Chạy được chỉ chứng minh một phần hành vi trong điều kiện đã thử. Readiness còn bao gồm khả năng giám sát, hỗ trợ, chịu tải, xử lý lỗi và phục hồi.

**“Có dashboard là đủ observability.”** Dashboard không có chỉ số gắn với trải nghiệm người dùng, dữ liệu thiếu ngữ cảnh hoặc không có người theo dõi sẽ không giúp xử lý sự cố hiệu quả.

**“Có backup là dữ liệu an toàn.”** Backup cần được bảo vệ, có thời hạn lưu phù hợp và được thử khôi phục. Một bản backup không thể restore không đáp ứng mục tiêu phục hồi.

**“Runbook đã viết thì chắc chắn dùng được.”** Runbook có thể lỗi thời, thiếu quyền truy cập hoặc bỏ qua một phụ thuộc. Cần kiểm tra bằng thực hành và cập nhật sau thay đổi.

**“ORR là một biểu mẫu để xin phê duyệt.”** Biểu mẫu chỉ là phương tiện ghi nhận. Giá trị của ORR nằm ở chất lượng bằng chứng, trao đổi về rủi ro, quyết định rõ ràng và việc theo dõi các hành động sau rà soát.

**“Đạt ORR thì sẽ không có sự cố.”** Không quy trình nào loại bỏ hoàn toàn lỗi. Readiness làm tăng khả năng phát hiện, ứng phó và phục hồi, đồng thời giúp tổ chức hiểu và chấp nhận rủi ro còn lại.

## 7. Readiness là năng lực cần duy trì

Operational readiness không kết thúc ở ngày phát hành. Kiến trúc, lưu lượng, phụ thuộc, nhân sự trực, SLO và yêu cầu kinh doanh đều có thể thay đổi. Một dịch vụ từng sẵn sàng có thể trở nên thiếu an toàn nếu runbook không được cập nhật, cảnh báo không còn đúng hoặc tải đã vượt giả định ban đầu.

Nên rà soát lại readiness khi có thay đổi đáng kể như:

- Thay đổi kiến trúc, nền tảng triển khai hoặc luồng dữ liệu quan trọng.
- Thêm phụ thuộc bên ngoài hoặc thay đổi nhà cung cấp.
- Tăng mạnh lưu lượng, mở rộng khu vực phục vụ hoặc thay đổi mức độ quan trọng của dịch vụ.
- Thay đổi SLO, yêu cầu bảo mật, chính sách lưu trữ hoặc mục tiêu phục hồi.
- Xảy ra sự cố nghiêm trọng hoặc phát hiện khoảng trống trong một lần diễn tập.

Sau phát hành, đội tiếp tục theo dõi SLI/SLO, cảnh báo, error budget, sự cố và các hành động đã cam kết trong ORR. Những thông tin đó trở thành đầu vào cho lần đánh giá tiếp theo.

## Kết luận

Một dịch vụ sẵn sàng vận hành khi đội sở hữu có thể chịu trách nhiệm rõ ràng, đo được chất lượng dịch vụ, phát hiện vấn đề, xử lý sự cố và khôi phục theo những cách đã được kiểm chứng. Đánh giá readiness trước production giúp tìm ra khoảng trống trước khi chúng ảnh hưởng đến người dùng, đồng thời tạo cơ sở minh bạch để quyết định triển khai và bàn giao.

ORR có ý nghĩa khi mỗi kết luận gắn với bằng chứng, mỗi rủi ro có người chịu trách nhiệm và mỗi điều kiện triển khai được ghi nhận rõ ràng. Đây là nền tảng để vận hành dịch vụ một cách có kiểm soát trong suốt vòng đời, thay vì chỉ tập trung vào thời điểm deploy.

