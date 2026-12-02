# Phân biệt sự kiện, cảnh báo, sự cố, vấn đề và yêu cầu thay đổi

Trong một hệ thống đang hoạt động, một thông điệp “pod restarted”, một cảnh báo “tỷ lệ lỗi tăng”, một cuộc gọi của khách hàng “không thể thanh toán”, một lỗi cấu hình chưa được sửa và một đề xuất thay cấu hình có thể liên quan đến cùng một chuỗi sự việc. Tuy nhiên, **chúng không phải cùng một loại đối tượng vận hành**. Nếu gọi tất cả là “sự cố”, đội ngũ sẽ mất khả năng ưu tiên phản ứng; nếu coi mọi cảnh báo là bằng chứng hệ thống hỏng, nhóm trực sẽ bị ngập trong nhiễu.

Bài học thuộc chương **Tổng quan** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**, tập trung vào cách phân loại và liên kết năm khái niệm nền tảng: **event, alert, incident, problem và change request**. Đây là nền tảng để phát hiện, đánh giá ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc cốt lõi:** Một quan sát trong hệ thống chưa chắc gây ảnh hưởng; một cảnh báo chưa chắc là sự cố; một sự cố chưa cần biết nguyên nhân; một vấn đề có thể tồn tại trước hoặc sau sự cố; và một yêu cầu thay đổi là cách quản trị việc điều chỉnh hệ thống, dù có hay không có sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa và nhận diện đúng năm loại bản ghi vận hành.
2. Giải thích mối quan hệ một-nhiều, nhiều-một giữa event, alert, incident, problem và change request.
3. Đưa ra quyết định triage dựa trên bằng chứng về **ảnh hưởng tới người dùng và dịch vụ**, thay vì tên thông báo hoặc mức độ “đáng sợ” của log.
4. Chọn quy trình và người chịu trách nhiệm phù hợp cho việc ứng phó tức thời, điều tra dài hạn hay thực hiện thay đổi.
5. Ghi nhận liên kết giữa các bản ghi để có thể truy vết từ tín hiệu ban đầu đến việc khôi phục và phòng ngừa tái diễn.

## 2. Bảng phân biệt nhanh

| Khái niệm | Câu hỏi cốt lõi | Bản chất | Khi nào phát sinh? | Kết quả cần quản lý |
|---|---|---|---|---|
| **Event – Sự kiện** | “Điều gì vừa xảy ra hoặc thay đổi trạng thái?” | Dữ kiện quan sát được | Khi hệ thống, ứng dụng hoặc công cụ phát hiện một hành vi/chuyển trạng thái | Ghi nhận, phân loại, tương quan; chỉ hành động khi có ý nghĩa |
| **Alert – Cảnh báo** | “Tín hiệu nào cần một người hoặc cơ chế tự động chú ý?” | Thông báo dựa trên quy tắc/phát hiện bất thường | Khi điều kiện cảnh báo được thỏa mãn | Xác minh, xử lý hoặc đóng sau khi có bằng chứng |
| **Incident – Sự cố** | “Dịch vụ đang bị gián đoạn/suy giảm hoặc đối mặt nguy cơ đáng kể nào?” | Tình huống cần ứng phó phối hợp, dựa trên tác động | Khi xác nhận hoặc có căn cứ hợp lý về ảnh hưởng không mong muốn | Hạn chế tác hại, khôi phục dịch vụ, thông tin và xác nhận ổn định |
| **Problem – Vấn đề** | “Nguyên nhân hoặc điều kiện tiềm ẩn nào có thể tạo ra một hay nhiều sự cố?” | Đối tượng phân tích, quản lý nguyên nhân và tái diễn | Khi phát hiện mẫu lỗi, rủi ro nền, hoặc sau một incident | Làm rõ nguyên nhân/điều kiện góp phần, giải pháp lâu dài, workaround |
| **Change Request – Yêu cầu thay đổi** | “Cần thay đổi điều gì trong hệ thống, với rủi ro và quyền phê duyệt ra sao?” | Đề xuất có kiểm soát để sửa đổi sản phẩm, cấu hình hoặc hạ tầng | Khi dự định thay đổi một thành phần hay cách vận hành được quản lý | Đánh giá, phê duyệt theo chính sách, triển khai, xác minh, đóng |

Sự khác biệt quan trọng nhất là **đối tượng được quản trị**:

- **Event** mô tả **đã quan sát thấy gì**.
- **Alert** mô tả **điều gì cần được chú ý**.
- **Incident** mô tả **dịch vụ/người dùng đang chịu tác động gì và cần phục hồi ra sao**.
- **Problem** mô tả **điều gì khiến rủi ro hoặc lỗi lặp lại tồn tại**.
- **Change request** mô tả **cần thay đổi hệ thống như thế nào và kiểm soát rủi ro thực hiện ra sao**.

Định nghĩa tên, trạng thái và chính sách có thể khác nhau giữa tổ chức hoặc công cụ IT Service Management (ITSM). Bài này dùng cách hiểu nhất quán với thực hành vận hành DevOps/SRE: **phân loại theo mục đích và tác động**, rồi ánh xạ vào quy trình nội bộ của đội.

## 3. Event: dữ kiện quan sát, chưa phải lời kêu cứu

Một **event** là một sự kiện được hệ thống hoặc công cụ giám sát ghi nhận, thường có timestamp, nguồn và loại sự kiện. Ví dụ:

- Kubernetes tạo thêm replica khi lưu lượng tăng.
- Một tiến trình khởi động lại hoặc một container bị OOMKilled.
- Một phiên bản phần mềm vừa được triển khai.
- Job đồng bộ dữ liệu kết thúc thành công hoặc chạy lâu hơn thường lệ.
- Trạng thái kiểm tra sức khỏe của một phụ thuộc chuyển từ *healthy* sang *unhealthy*.
- Người dùng thực hiện thao tác đăng nhập thất bại.

Event có thể là **bình thường**, **có tính thông tin**, **bất thường** hoặc **cần can thiệp**. Tự bản thân một event chưa cho biết người dùng có bị ảnh hưởng hay không. Ví dụ, một pod restart trong lúc rolling deployment có thể là hành vi dự kiến; mười pod liên tục crash trong vùng duy nhất có thể làm hệ thống ngừng phục vụ.

### 3.1. Event khác log, metric và trace như thế nào?

- **Log** là bản ghi thông điệp/trạng thái, thường có ngữ cảnh chi tiết. Một dòng log có thể biểu diễn một event.
- **Metric** là số đo có nhãn theo thời gian, ví dụ số yêu cầu hoặc độ trễ. Một mẫu metric chưa nhất thiết là event trong hệ thống quản trị sự kiện.
- **Trace** mô tả hành trình thực thi xuyên nhiều thành phần; các span và dấu mốc trong trace cung cấp bằng chứng cho việc điều tra.
- **Event vận hành** thường là một bản ghi có ý nghĩa về chuyển trạng thái hoặc hành động, có thể được tổng hợp từ log, metric, trace, webhook và hệ thống triển khai.

Không nên tạo ticket incident cho mỗi event. Công việc đầu tiên của *event management* là **thu thập, lọc, bổ sung ngữ cảnh và tương quan** để nhận ra tín hiệu hữu ích. Nếu hàng nghìn event restart đến từ cùng một rollout, nhóm vận hành nên thấy bối cảnh rollout thay vì nhận hàng nghìn thông báo rời rạc.

### 3.2. Một event hữu ích chứa gì?

| Trường | Ví dụ | Công dụng |
|---|---|---|
| Thời điểm | 10:02:14 UTC+7 | Đặt vào timeline và so sánh trước/sau |
| Nguồn | deployment-controller | Biết nơi phát sinh |
| Đối tượng | checkout / vùng ap-southeast-1 | Khoanh vùng thành phần |
| Loại | config-deployed | Phân biệt thay đổi có chủ đích với bất thường |
| Giá trị/ngữ cảnh | phiên bản cấu hình v42 | Tương quan với lỗi sau đó |
| Correlation ID | deploy-742 | Liên kết bản ghi có liên quan |

Event có thể là điểm khởi đầu của chuỗi điều tra, nhưng **không được coi là nguyên nhân chỉ vì nó xảy ra gần thời điểm sự cố**.

## 4. Alert: yêu cầu chú ý, không phải kết luận có incident

**Alert** là kết quả của một quy tắc hoặc mô hình phát hiện thấy điều kiện cần được kiểm tra hoặc xử lý. Cảnh báo thường kết hợp phép đo, ngưỡng, thời gian duy trì và cách chuyển thông tin đến người phù hợp.

Ví dụ:

- Tỷ lệ yêu cầu checkout thất bại lớn hơn 5% trong 5 phút.
- Ổ đĩa còn ít hơn 10% dung lượng và tiếp tục giảm.
- Queue tồn đọng nhiều hơn mức xử lý được trong thời gian mục tiêu.
- Một synthetic check thất bại liên tiếp từ nhiều địa điểm.
- Bằng chứng về người dùng không thể truy cập một hành trình cốt lõi.

Một alert có thể đúng về mặt **quy tắc** nhưng không tương đương một incident. Chẳng hạn, CPU một node vượt 90% trong 2 phút nhưng các replica còn lại vẫn đảm bảo chất lượng dịch vụ. Ngược lại, sự cố có thể xảy ra trước khi alert đủ thời gian kích hoạt hoặc trên một luồng nghiệp vụ chưa có giám sát.

### 4.1. Alert cần có hành động rõ ràng

Một cảnh báo hữu ích thường trả lời được:

1. **Tín hiệu nào vượt điều kiện?** Metric, luật, cửa sổ thời gian và phạm vi.
2. **Vì sao đáng quan tâm?** Liên hệ với chất lượng dịch vụ, phụ thuộc hoặc nguy cơ.
3. **Ai nhận?** Đội on-call và đường leo thang nếu không phản hồi.
4. **Làm gì đầu tiên?** Link dashboard, runbook, bước xác minh an toàn.
5. **Khi nào coi là được xử lý?** Điều kiện phục hồi của tín hiệu và việc đánh giá tác động.

Ví dụ một đặc tả cảnh báo mang tính minh họa (không phải cấu hình dùng trực tiếp cho một sản phẩm giám sát):

~~~yaml
alert_name: CheckoutHighFailureRate
service: checkout
signal: failed_requests / eligible_requests
condition: ratio > 0.05 for 5 minutes
scope: production
owner: checkout-oncall
runbook: internal-runbook/checkout-failures
first_action: verify impact with dashboard and safe test transaction
escalate_when: core payment flow affected or impact growing
~~~

Quy tắc thực tế cần xác định mẫu số hợp lệ, xử lý khi rất ít/không có lưu lượng, phân đoạn theo vùng/nhóm người dùng và kiểm soát nhiễu. Nếu ngưỡng đơn thuần quá nhạy, alert fatigue có thể khiến người trực bỏ lỡ tín hiệu nguy hiểm.

### 4.2. Các trạng thái và kết quả xử lý alert

Một hệ thống giám sát có thể ghi *firing*, *acknowledged*, *silenced* hoặc *resolved*. Đây là **trạng thái của tín hiệu**, không nhất thiết là trạng thái dịch vụ. Alert đã *resolved* chỉ cho biết quy tắc không còn thỏa mãn; incident liên quan có thể vẫn mở vì queue chưa thoát backlog hoặc còn dữ liệu cần đối soát.

Một cảnh báo sau triage có thể dẫn đến:

- **Không có incident:** kết quả là hành vi dự kiến, cảnh báo sai/ngưỡng kém hoặc nguy cơ chưa thành tác động; ghi nhận và điều chỉnh giám sát nếu cần.
- **Mở hoặc liên kết incident:** có tác động tới người dùng, hoặc nguy cơ đủ lớn cần phản ứng có điều phối.
- **Mở problem:** phát hiện bất thường tái diễn cần phân tích dài hạn, dù hiện tại chưa tác động trực tiếp.
- **Đề xuất change request:** có thay đổi cấu hình/giám sát/hạ tầng cần kiểm soát để xử lý nguy cơ.

## 5. Incident: đối tượng ưu tiên khôi phục dịch vụ

**Incident** là một gián đoạn hoặc suy giảm chất lượng dịch vụ ngoài dự kiến, hoặc tình huống rủi ro đủ nghiêm trọng cần tổ chức phản ứng vận hành. Đích đến của *incident management* là **giảm tác động và khôi phục trạng thái phục vụ chấp nhận được càng sớm và an toàn càng tốt**.

Một incident có thể được mở từ nhiều nguồn:

- Alert cho biết tỷ lệ lỗi cao, được xác minh có ảnh hưởng thực.
- Khách hàng hoặc bộ phận hỗ trợ báo một luồng thanh toán không thực hiện được dù dashboard vẫn xanh.
- Hệ thống phát hiện nguy cơ nghiêm trọng về tính toàn vẹn dữ liệu, dù chưa chứng minh được có dữ liệu sai.
- Kỹ sư nhận ra một dependency trọng yếu bị gián đoạn, có nguy cơ tác động dây chuyền.

Điểm mấu chốt: **chưa tìm ra root cause vẫn có thể và thường nên khai báo incident**. Việc trì hoãn chỉ để điều tra nguyên nhân làm chậm huy động nguồn lực, truyền thông và các biện pháp giảm ảnh hưởng.

### 5.1. Incident trả lời những câu hỏi nào?

| Câu hỏi | Ví dụ nội dung |
|---|---|
| Người dùng chịu tác động gì? | 30% yêu cầu tạo đơn thất bại tại vùng A |
| Từ lúc nào? | Dấu hiệu đầu tiên lúc 10:03; xác nhận lúc 10:08 |
| Mức độ ảnh hưởng và độ cấp thiết? | Luồng thanh toán cốt lõi, không có đường vòng an toàn |
| Ai điều phối? | IC, technical lead, communications lead, người ghi timeline |
| Đang giảm thiểu bằng cách nào? | Rollback cấu hình, giảm tải, chuyển tuyến có kiểm soát |
| Khi nào công bố khôi phục? | Khi SLI, luồng người dùng và các dữ liệu liên quan đạt tiêu chí |

Đội trực có thể gán cấp **SEV1/SEV2/SEV3** dựa trên chính sách tổ chức, quy mô và mức độ ảnh hưởng. Không có quy tắc phổ quát rằng cứ một alert “critical” thì phải là SEV1: nhãn cảnh báo phản ánh quy tắc giám sát, còn SEV phản ánh tác động và cách huy động.

Khi nhiều alert cùng bắt nguồn từ một nguyên nhân, **thường chỉ cần một incident đại diện cho cùng tác động và quá trình ứng phó**, liên kết các alert làm bằng chứng. Ngược lại, cùng một loại alert xuất hiện tại hai hệ thống độc lập có thể cần hai incident nếu phạm vi, người xử lý và kế hoạch khôi phục khác nhau.

### 5.2. Đóng incident không đồng nghĩa sửa triệt để

Incident có thể được đóng khi dịch vụ đã khôi phục và hậu quả vận hành tức thời được kiểm soát theo tiêu chí rõ ràng. Bản sửa dài hạn có thể chưa hoàn thành và cần theo dõi dưới **problem** hoặc **change request**. Việc đóng incident vì alert biến mất, khi backlog hoặc lỗi dữ liệu vẫn đang ảnh hưởng người dùng, là kết luận thiếu bằng chứng.

## 6. Problem: tìm và quản lý nguyên nhân, điều kiện tái diễn

Trong thực hành ITSM, **problem** đại diện cho nguyên nhân hoặc nguyên nhân tiềm ẩn của một hay nhiều incident. Tại thời điểm mở bản ghi problem, đội ngũ **có thể chưa biết chính xác nguyên nhân**; điều quan trọng là có câu hỏi phân tích và trách nhiệm theo dõi rõ ràng.

Ví dụ:

- Nhiều incident timeout tái diễn mỗi khi tải tăng vào cuối tháng.
- Rollback phục hồi checkout, nhưng đội chưa biết vì sao kiểm thử không phát hiện cấu hình timeout sai.
- Độ lệch dữ liệu giữa hai vùng chưa gây gián đoạn thấy được, nhưng có nguy cơ dẫn tới lỗi nghiêm trọng.
- Đội vận hành phát hiện một dependency có điểm nghẽn đơn, cần đánh giá trước khi xảy ra incident.

**Incident hỏi “làm sao phục vụ lại?”; problem hỏi “vì sao sự cố có thể phát sinh/tái diễn và cần ngăn chặn thế nào?”** Hai luồng công việc cần trao đổi bằng chứng với nhau nhưng có ưu tiên và thời hạn khác nhau.

### 6.1. Đừng nhầm triệu chứng, tác nhân và nguyên nhân

Với hệ thống checkout:

- **Triệu chứng:** giao dịch thất bại, độ trễ tăng.
- **Tác nhân kích hoạt:** deployment cấu hình timeout ở 10:02.
- **Cơ chế lỗi:** timeout mới nhỏ hơn thời gian đáp ứng thực tế của backend ở tải cao.
- **Điều kiện góp phần:** không thử nghiệm với tải đại diện, thiếu canary/guardrail, alert chỉ tổng hợp theo toàn hệ thống nên phát hiện chậm.

Nói “do kỹ sư đặt timeout sai” vừa bỏ qua điều kiện hệ thống vừa không gợi ý đầy đủ biện pháp phòng ngừa. Postmortem không đổ lỗi tập trung vào điều kiện, công cụ, quyết định với thông tin sẵn có và hành động có thể kiểm chứng.

### 6.2. Workaround, known error và permanent fix

- **Workaround:** biện pháp tạm để giảm ảnh hưởng, chẳng hạn chuyển một loại giao dịch sang tuyến xử lý dự phòng có giới hạn.
- **Known error:** vấn đề đã được phân tích đủ để biết cơ chế lỗi và/hoặc cách xử lý tạm, theo cách đặt tên trong nhiều quy trình ITSM; cách quản trị cụ thể tùy tổ chức.
- **Permanent fix:** thay đổi dài hạn giúp loại bỏ hoặc giảm xác suất/cường độ tái diễn, thường cần đi qua cơ chế quản lý thay đổi.

Một problem có thể liên kết nhiều incident; một incident cũng có thể liên quan nhiều problem nếu có nhiều cơ chế lỗi độc lập. Không nên ép mọi sự cố vào giả định “một nguyên nhân gốc duy nhất”.

## 7. Change request: đề xuất thay đổi có kiểm soát

**Change request** (thường gọi RFC – *Request for Change*) là đề xuất có cấu trúc nhằm bổ sung, sửa hoặc loại bỏ một thành phần dịch vụ, cấu hình, hạ tầng hay quy trình thuộc phạm vi quản lý thay đổi.

Ví dụ:

- Tăng timeout sau khi kiểm tra phân phối độ trễ thật.
- Bổ sung circuit breaker và retry có giới hạn để chịu lỗi tốt hơn.
- Thiết lập canary rollout và điều kiện tự dừng triển khai.
- Thay phiên bản database, chuyển tuyến lưu lượng hoặc mở rộng dung lượng hạ tầng.
- Chỉnh quy tắc alert để giảm nhiễu mà vẫn phát hiện nhanh lỗi thực.

Change request không phải bản ghi mô tả ảnh hưởng hiện tại. Nó là **cơ chế ra quyết định trước và trong khi thực hiện thay đổi**, nhằm cân nhắc lợi ích, rủi ro, kế hoạch triển khai, xác minh và khôi phục nếu thất bại.

Một RFC hữu ích có:

1. **Mục tiêu và lý do:** cần thay đổi gì; liên quan incident/problem/SLO nào hoặc nhu cầu phát triển nào.
2. **Phạm vi và rủi ro:** hệ thống, người dùng, dữ liệu, dependency, tương thích và cửa sổ ảnh hưởng.
3. **Kế hoạch thực hiện:** người chịu trách nhiệm, các bước, điều kiện tiên quyết và thời điểm triển khai.
4. **Cách kiểm chứng:** metric/SLI, kiểm tra chức năng, dấu hiệu dừng.
5. **Kế hoạch hoàn tác hoặc ứng phó dự phòng:** khi nào rollback, ai quyết định và hậu quả có thể tồn tại.
6. **Phê duyệt/kiểm soát theo chính sách:** đúng người, đúng mức rủi ro, có lưu vết.

### 7.1. Phân biệt change request và bản thân thay đổi

Một **change** là hành động đã thực hiện trên hệ thống; **change request** là bản ghi quản trị việc đề xuất, đánh giá và điều phối hành động đó. Sự kiện “đã deploy cấu hình v42” có thể được ghi nhận dưới dạng event; bản RFC là hồ sơ xác nhận vì sao và bằng cách nào việc deploy được thực hiện.

Các loại thay đổi thường được quản trị theo mức rủi ro:

| Loại thường gặp | Đặc điểm | Ví dụ |
|---|---|---|
| **Standard change** | Lặp lại được, rủi ro thấp, quy trình và điều kiện đã phê duyệt trước | Xoay vòng chứng chỉ theo runbook đã kiểm chứng |
| **Normal change** | Cần đánh giá/phê duyệt tương ứng trước triển khai | Thay topology database hoặc chính sách timeout |
| **Emergency change** | Khẩn cấp để khắc phục rủi ro/sự cố nghiêm trọng; đi theo quy trình phê duyệt khẩn rút gọn | Vá khẩn hoặc thay cấu hình để khôi phục dịch vụ |

Phân loại và quyền phê duyệt phụ thuộc chính sách tổ chức. **Khẩn cấp không có nghĩa là bỏ qua mọi kiểm soát**: vẫn cần người chịu trách nhiệm, lý do, rủi ro, kết quả xác minh và lưu vết sau thực hiện.

### 7.2. Incident có luôn cần RFC không?

Không. Có incident được khôi phục khi phụ thuộc bên ngoài hoạt động lại, không cần thay đổi cấu hình của đội. Ngược lại, một RFC có thể do yêu cầu kinh doanh hoặc phòng ngừa chủ động, hoàn toàn không liên quan incident. Nếu rollback là hành động khẩn để phục hồi, hãy ghi lại trong timeline incident và tuân thủ chính sách emergency change áp dụng; không trì hoãn xử lý nguy cấp chỉ vì nhầm RFC thông thường với mọi thao tác ứng cứu.

## 8. Quan hệ giữa năm đối tượng: có thể liên kết, không phải chuỗi bắt buộc

~~~mermaid
flowchart LR
    E["Event<br/>Quan sát"] -->|Có điều kiện đáng chú ý| A["Alert<br/>Cần xác minh"]
    A -->|Có ảnh hưởng hoặc rủi ro đủ lớn| I["Incident<br/>Khôi phục dịch vụ"]
    I -->|Điều tra nguyên nhân, nguy cơ tái diễn| P["Problem<br/>Quản lý nguyên nhân"]
    P -->|Đề xuất khắc phục lâu dài| C["Change request<br/>Kiểm soát thay đổi"]
    E -.->|Phản ánh người dùng hoặc tín hiệu khác| I
    A -.->|Chưa có ảnh hưởng, nhưng rủi ro tồn tại| P
    I -.->|Cần rollback hoặc hotfix khẩn| C
    C -.->|Triển khai tạo thêm event| E
    C -.->|Thay đổi thất bại có thể gây ảnh hưởng| I
~~~

Sơ đồ biểu diễn **các đường đi thường gặp**, không phải luồng bắt buộc. Một số quan hệ thực tế:

- **Nhiều event → một alert:** nhiều mẫu tỷ lệ lỗi vượt ngưỡng được gộp vào một cảnh báo.
- **Nhiều alert → một incident:** alert độ trễ, lỗi 5xx và backlog cùng phản ánh một lần gián đoạn checkout.
- **Không có alert → vẫn có incident:** khách hàng báo lỗi thanh toán mà metric hạ tầng chưa phản ánh.
- **Nhiều incident → một problem:** ba lần gián đoạn trong tháng có chung điểm yếu timeout.
- **Một problem → nhiều RFC:** thêm canary, điều chỉnh kiểm thử, sửa thư viện retry.
- **RFC → event, đôi khi → incident:** triển khai có kế hoạch tạo event; nếu gây gián đoạn ngoài dự kiến, cần xử lý incident.

Sự tương quan thời gian là dữ kiện để điều tra, không tự động chứng minh nhân quả. Nếu một alert xuất hiện ngay sau deployment, hãy kiểm tra đường đi kỹ thuật và thực nghiệm phù hợp trước khi kết luận deployment gây lỗi.

## 9. Quy tắc phân loại khi tiếp nhận thông tin

Người on-call có thể áp dụng chuỗi câu hỏi sau:

| Câu hỏi khi triage | Nếu “có” | Việc nên làm |
|---|---|---|
| Đây chỉ là bản ghi một hành động/trạng thái đã quan sát? | **Event** | Bổ sung nguồn, thời gian, đối tượng; tương quan với trạng thái khác |
| Có quy tắc phát hiện yêu cầu chú ý? | **Alert** | Xác minh tính đúng của tín hiệu, phạm vi và hành trình người dùng |
| Dịch vụ bị suy giảm/gián đoạn hoặc có nguy cơ đáng kể cần ứng phó tức thời? | **Incident** | Khai báo, đánh giá SEV, phân vai, giảm thiểu, truyền thông |
| Có cơ chế lỗi/điểm yếu cần phân tích và ngăn tái diễn? | **Problem** | Tạo/ghép hồ sơ phân tích, ghi điều kiện góp phần và hành động |
| Có chủ đích sửa đổi hệ thống/cấu hình/quy trình được quản lý? | **Change request** | Đánh giá rủi ro, kế hoạch, xác minh và phê duyệt phù hợp |

Các câu trả lời **không loại trừ nhau**. Một sự kiện triển khai có thể tạo alert và mở incident; problem được điều tra song song; một change request cho rollback khẩn hoặc bản sửa lâu dài được liên kết vào cùng hồ sơ.

### 9.1. Tình huống phân loại nhanh

| Tình huống | Phân loại hợp lý | Giải thích |
|---|---|---|
| Kubernetes thêm ba pod do autoscaling, SLI ổn định | Event | Trạng thái dự kiến, chưa cần cảnh báo/incident |
| Dung lượng đĩa đạt 85%, chưa ảnh hưởng dịch vụ, có thời gian để xử lý | Event + Alert nếu vượt ngưỡng đã định | Yêu cầu chú ý và lập kế hoạch; chưa tự động là incident |
| Synthetic check lỗi hai lần nhưng mẫu thật vẫn tốt; sau đó check tự ổn định | Alert, có thể là false positive | Xác minh; điều chỉnh probe nếu cần; không ép thành incident |
| Người dùng ở một vùng không thể đăng nhập, chưa có cảnh báo | Incident | Tác động xác thực đủ rõ dù hệ thống giám sát bỏ sót |
| Cứ mỗi kỳ chốt sổ queue tăng vượt khả năng xử lý, từng gây nhiều incident | Problem, liên kết các incident cũ | Điều kiện nền/tái diễn cần giải quyết lâu dài |
| Đề xuất bổ sung autoscaling theo queue depth | Change request | Cần đánh giá tính ổn định, giới hạn, chi phí và rollback |
| Hotfix được triển khai làm lỗi tăng và phải rollback | Change + event triển khai + incident nếu ảnh hưởng đáng kể | Cần lưu cả kế hoạch/thao tác và hậu quả |

### 9.2. Khi thông tin còn mơ hồ

Đừng chờ dữ liệu tuyệt đối đầy đủ. Ghi rõ **điều đã xác nhận**, **giả thuyết**, **dữ liệu còn thiếu** và **thời điểm đánh giá lại**. Nếu nguy cơ mất dữ liệu hoặc gián đoạn diện rộng là đáng kể, ưu tiên khai báo và huy động sớm; có thể hạ SEV hoặc đóng theo quy trình khi đã loại trừ ảnh hưởng.

Mục đích phân loại là đưa hành động về đúng nhịp độ, không phải tranh luận đặt tên trong lúc người dùng còn bị ảnh hưởng.

## 10. Case study xuyên suốt: lỗi thanh toán sau thay đổi timeout

**Bối cảnh giả định:** Hệ thống thương mại điện tử sử dụng dịch vụ checkout gọi backend xử lý thanh toán. Một thay đổi cấu hình làm timeout ngắn hơn độ trễ thực tế dưới tải. Luồng thanh toán xuất hiện tỷ lệ thất bại cao. Đội ngũ có monitoring, trực on-call và hệ thống lưu change request.

### 10.1. Timeline và cách đặt loại bản ghi

| Thời điểm (UTC+7) | Điều xảy ra | Bản ghi / quyết định |
|---|---|---|
| **09:40** | Đề xuất thay đổi timeout để tối ưu khả năng phản hồi | **CHG-044**: RFC, đánh giá và phê duyệt theo chính sách |
| **10:02** | Triển khai cấu hình v42 | **EVT-101**: event triển khai, liên kết CHG-044 |
| **10:03** | Tỷ lệ checkout thất bại bắt đầu tăng | Các metric/log/trace là bằng chứng, chưa cần gọi tất cả là incident record |
| **10:06** | Quy tắc tỷ lệ lỗi trên 5% trong 3 phút kích hoạt | **ALT-201**: alert gửi on-call |
| **10:08** | On-call xác minh lỗi ở hành trình thanh toán, tác động lớn | **INC-301**: mở incident, gán SEV theo ảnh hưởng; chỉ định IC |
| **10:11** | Thông báo tình hình đã xác nhận, ghi mốc cập nhật tiếp theo | Bản cập nhật thuộc hồ sơ INC-301 |
| **10:16** | Đội kỹ thuật đánh giá và chọn rollback cấu hình | Hành động khôi phục ghi vào INC-301; kiểm soát thay đổi khẩn nếu chính sách yêu cầu |
| **10:20** | Triển khai rollback; tạo event deployment mới | Event triển khai và bản ghi thao tác được liên kết |
| **10:26** | Tỷ lệ lỗi giảm; đội kiểm tra thanh toán mẫu, queue và đơn hàng | Bằng chứng xác minh khôi phục trong INC-301 |
| **10:34** | Ảnh hưởng chính chấm dứt sau khi kiểm tra tiêu chí dịch vụ | IC xác nhận phục hồi và cập nhật trạng thái incident |
| **Ngày kế tiếp** | Postmortem xác định cơ chế timeout và khoảng trống kiểm thử | **PRB-401**: problem theo dõi nguyên nhân/điều kiện góp phần |
| **Sau postmortem** | Đề xuất canary, kiểm thử tải và cơ chế rollback tự động | **CHG-045, CHG-046**: RFC phòng ngừa; liên kết PRB-401 |

Một timeline như trên cho thấy sự khác biệt giữa **bằng chứng xuất hiện**, **người trực nhận cảnh báo**, **dịch vụ được xác nhận hỏng**, **đội tìm nguyên nhân** và **kế hoạch thay đổi lâu dài**. Không nên thay thế tất cả bằng một ticket “checkout error” thiếu thông tin.

### 10.2. Các đối tượng cùng liên kết, không chồng mục đích

- **EVT-101** giúp trả lời thay đổi nào đã diễn ra ngay trước khi lỗi tăng.
- **ALT-201** cho biết vì sao đội on-call được gọi và độ trễ cảnh báo.
- **INC-301** tập hợp quyết định, SEV, phạm vi ảnh hưởng, giảm thiểu, thông tin khách hàng và tiêu chí khôi phục.
- **PRB-401** giữ câu hỏi vì sao ngưỡng timeout không phù hợp được triển khai và vì sao hệ thống không ngăn được.
- **CHG-045/046** kiểm soát giải pháp phòng ngừa, người triển khai, kiểm thử, phê duyệt và phương án rollback.

Ngay cả khi các bản ghi tham chiếu chung một hệ thống, **mỗi bản ghi có chủ đích và điều kiện đóng riêng**. INC-301 có thể được đóng sau khôi phục, trong khi PRB-401 và CHG-045 vẫn mở để hoàn thành cải tiến.

## 11. Mẫu dữ liệu và cách liên kết hồ sơ vận hành

Không có một schema phổ quát cho tất cả công cụ ITSM, nhưng nên duy trì các định danh ổn định và liên kết hai chiều.

~~~yaml
event:
  id: EVT-101
  type: deployment
  service: checkout
  observed_at: "2026-11-30T10:02:00+07:00"
  change_request: CHG-044

alert:
  id: ALT-201
  signal: checkout_failure_ratio
  fired_at: "2026-11-30T10:06:00+07:00"
  related_events: [EVT-101]
  related_incidents: [INC-301]

incident:
  id: INC-301
  service: checkout
  detected_at: "2026-11-30T10:06:00+07:00"
  declared_at: "2026-11-30T10:08:00+07:00"
  impact_started_at: "2026-11-30T10:03:00+07:00"
  restored_at: "2026-11-30T10:34:00+07:00"
  related_alerts: [ALT-201]
  related_problems: [PRB-401]

problem:
  id: PRB-401
  linked_incidents: [INC-301]
  state: investigating
  change_requests: [CHG-045, CHG-046]

change_request:
  id: CHG-045
  purpose: Add canary rollout checks for checkout
  linked_problem: PRB-401
  verification: Canary aborts on unacceptable failure rate
~~~

*Lưu ý:* Tất cả ID, thời gian, metric và trạng thái trong ví dụ là giả định. Đây là **mô hình minh họa quan hệ**, không phải schema chuẩn bắt buộc. Trong hệ thống thật cần áp dụng quy định lưu trữ, giới hạn dữ liệu nhạy cảm và nhất quán tên trường.

Tối thiểu, mỗi hồ sơ nên có **người sở hữu, trạng thái, thời điểm tạo/cập nhật, phạm vi hệ thống, mô tả có thể kiểm chứng và liên kết liên quan**. Với incident cần thêm tác động người dùng, SEV, timeline quyết định và bằng chứng khôi phục. Với problem cần giả thuyết, bằng chứng, điều kiện góp phần và công việc phòng ngừa. Với RFC cần rủi ro, kế hoạch, quyền quyết định và bước xác minh.

## 12. Tách nhiệm vụ của từng quy trình trong tổ chức

| Đối tượng/quy trình | Người phụ trách thường gặp | Tiêu chí hoàn thành thực tế |
|---|---|---|
| **Event management** | Platform/observability team, nhóm sở hữu dịch vụ | Tín hiệu được ghi, gắn ngữ cảnh, tương quan/lọc đúng |
| **Alert response** | On-call của dịch vụ | Alert được xác minh, hành động hoặc đóng với lý do; không bị bỏ quên |
| **Incident management** | Incident Commander, technical lead, communications lead và các chuyên gia | Ảnh hưởng đã được xử lý/xác minh, các bên được thông tin, phần việc còn lại có chủ sở hữu |
| **Problem management** | Chủ dịch vụ, SRE, kỹ sư phụ trách phân tích, nhóm kiến trúc | Rủi ro/điều kiện góp phần được hiểu và xử lý ở mức được chấp nhận; action items có bằng chứng |
| **Change enablement / management** | Người đề xuất, người kiểm tra/phê duyệt theo mức rủi ro, người triển khai | Thay đổi được thực hiện và xác minh hoặc hoàn tác theo kế hoạch, có lưu vết |

Một người có thể giữ nhiều vai ở nhóm nhỏ, nhưng nên phân biệt **người xử lý phục hồi** với **người theo dõi sửa lâu dài** để các action items không bị bỏ qua sau khi ứng cứu.

Trong sự cố nghiêm trọng, **Incident Commander (IC)** điều phối ưu tiên, quyền quyết định, nhóm thực hiện và nhịp truyền thông; IC không nhất thiết phải trực tiếp sửa hệ thống. Khi khôi phục, việc điều tra problem và triển khai change có thể chuyển sang nhịp công việc bình thường với người sở hữu mới được xác nhận rõ.

## 13. Những ca dễ nhầm và cách giải quyết

### 13.1. Alert “critical” nhưng chưa có người dùng bị ảnh hưởng

Ví dụ: memory usage của node đạt ngưỡng critical nhưng ứng dụng có replica dự phòng, SLI bình thường. Đây chắc chắn là **alert cần xác minh**, chưa mặc nhiên là SEV1. Nếu có nguy cơ sập toàn bộ cụm trong vài phút và không có biện pháp dự phòng, vẫn có cơ sở để khai báo incident **do nguy cơ nghiêm trọng**, kể cả chưa thấy lỗi ở người dùng. Phải nêu rõ cơ sở rủi ro này.

### 13.2. Không có alert nhưng người dùng không đăng nhập được

Incident vẫn cần khai báo khi bằng chứng hỗ trợ đáng tin cậy cho thấy ảnh hưởng. Sau khi phục hồi, mở problem/action item để tìm vì sao hệ thống giám sát không phát hiện lỗi nghiệp vụ; một change request có thể cần thiết để bổ sung synthetic checks.

### 13.3. Một lỗi lặp lại đã có workaround

Mỗi lần dịch vụ bị ảnh hưởng theo tiêu chí khai báo vẫn cần được ghi nhận dưới **incident** phù hợp. **Problem** chung lưu điều kiện nền và workaround đã xác minh. Việc có workaround không xóa bỏ tác động thực tế, và việc sự cố tái diễn không có nghĩa phải mở một problem mới mỗi lần.

### 13.4. Thay đổi có kế hoạch gây thời gian ngừng dịch vụ

Nếu bảo trì đã được thông báo, phạm vi và thời lượng đúng theo cửa sổ cho phép, đây có thể là **thay đổi có kế hoạch** và event vận hành liên quan. Nếu vượt phạm vi đã cam kết, kéo dài bất ngờ hoặc làm hỏng dịch vụ ngoài dự kiến, đội ngũ phải đánh giá **incident**. Đừng dùng nhãn “planned maintenance” để che tác động ngoài mong đợi.

### 13.5. Khắc phục incident bằng thao tác khẩn

Một rollback hoặc thay đổi cấu hình trong ứng cứu có thể là **hành động kỹ thuật trong incident** đồng thời thuộc chính sách quản lý **emergency change**. Hãy lưu lý do, rủi ro, người ra quyết định, người thực hiện, điều kiện đảo ngược và kết quả. Bản ghi này giúp postmortem thấy điều gì thật sự khiến hệ thống phục hồi.

### 13.6. Yêu cầu người dùng khác gì yêu cầu thay đổi?

Một *service request* thường là yêu cầu cung cấp một dịch vụ có sẵn, chẳng hạn cấp quyền đúng theo quy trình; không phải mọi service request đều là RFC. Một yêu cầu tính năng mới có thể trở thành backlog sản phẩm; khi có kế hoạch đưa thay đổi vào thành phần được kiểm soát thì quy trình change request thích hợp có thể được áp dụng. **Không nên gọi mọi ticket hỗ trợ là incident hoặc RFC.**

## 14. Chỉ số phù hợp với từng đối tượng

Mỗi loại bản ghi trả lời một câu hỏi khác nhau nên không nên đo thành công bằng một con số chung.

| Đối tượng | Chỉ số có thể tham khảo | Cần tránh |
|---|---|---|
| Event | Độ phủ nguồn dữ liệu, độ trễ thu nhận, độ đầy đủ trường/tương quan | Coi càng nhiều event càng có nghĩa giám sát càng tốt |
| Alert | Tỷ lệ alert có hành động hữu ích, thời gian acknowledge, tỷ lệ lặp/nhiễu, số incident bị phát hiện muộn | Ép mọi alert thành incident để chứng minh cảnh báo “đúng” |
| Incident | Thời gian phát hiện, thời gian giảm thiểu, thời gian phục hồi, tác động thực tế tới SLI/SLO/người dùng | Chỉ đếm số incident rồi khuyến khích không khai báo |
| Problem | Tỷ lệ tái diễn, rủi ro được giải quyết, action items đã kiểm chứng | Đóng problem khi chưa có bằng chứng rủi ro được chấp nhận |
| Change request | Tỷ lệ triển khai đạt tiêu chí, change failure rate, rollback, thời gian hoàn tất theo loại rủi ro | Tối ưu số lượng thay đổi bằng cách bỏ kiểm soát cần thiết |

Các chỉ số thời gian cần có **định nghĩa mốc bắt đầu và kết thúc nhất quán**. Ví dụ, “time to detect” tính từ khi ảnh hưởng bắt đầu đến khi được phát hiện, khác với “time to acknowledge” tính từ khi alert gửi đến lúc người trực nhận. Không dùng “MTTR” đơn độc khi các đội hiểu khác nhau giữa *repair*, *restore* và *recover*.

## 15. Bài tập áp dụng

Xem từng tình huống và tự xác định **cần tạo hoặc liên kết những loại bản ghi nào**, rồi đối chiếu với gợi ý.

### Bài tập A — CPU cao sau khi tăng lưu lượng

Hệ thống ghi nhận nhiều event scale-up. CPU của một nhóm node cao hơn 85% trong 8 phút; cảnh báo tài nguyên gửi on-call. Tỷ lệ lỗi, độ trễ người dùng và các giao dịch cốt lõi vẫn ổn định.

**Gợi ý:** Có **event** và **alert**. Tiếp tục quan sát xu hướng và kiểm tra năng lực dự phòng; chưa đủ dữ kiện để khẳng định có incident. Nếu đây là rủi ro dung lượng kéo dài, mở **problem** hoặc đầu việc cải tiến theo quy trình; khi cần nâng dung lượng, lập **change request** tương ứng.

### Bài tập B — Người dùng báo checkout lỗi nhưng metric xanh

Nhân viên hỗ trợ ghi nhận nhiều khách hàng tại một khu vực không thể hoàn tất thanh toán. Dashboard backend tổng thể không bất thường; kiểm tra đầu cuối tại khu vực đó tái hiện lỗi.

**Gợi ý:** Mở **incident** trên cơ sở ảnh hưởng đã xác minh dù không có alert. Trong incident, kiểm tra phân đoạn metric theo khu vực và luồng nghiệp vụ. Sau khi khôi phục, theo dõi **problem** về khoảng trống quan sát và đề xuất **change request** nếu cần bổ sung kiểm thử/giám sát.

### Bài tập C — Sửa lỗi chốc lát, tái diễn hàng tuần

Mỗi khi queue lớn, đội trực khởi động lại worker và dịch vụ tạm ổn. Sự cố quay lại tuần sau. Kỹ sư đề xuất sửa cơ chế retry và triển khai canary.

**Gợi ý:** Mỗi lần ảnh hưởng cần có **incident record** tương ứng; các lần liên kết tới một **problem** về nguyên nhân tái diễn. Restart có thể là workaround. Phương án retry/canary cần được quản trị bằng **change request** với kiểm thử và kế hoạch rollback.

### Bài tập D — Deployment mới hoàn toàn bình thường

Một bản cập nhật được phê duyệt, triển khai thành công, metric và luồng nghiệp vụ sau triển khai không suy giảm.

**Gợi ý:** Có **change request** và **event triển khai**. Không có lý do để tự tạo alert, incident hoặc problem nếu không tồn tại tín hiệu/rủi ro cần quản lý tương ứng.

## 16. Checklist thao tác cho người trực và người điều phối

Khi tiếp nhận tín hiệu hoặc ticket mới, kiểm tra:

1. **Phân loại ban đầu:** Đây là quan sát, cảnh báo, tác động cần phục hồi, nguyên nhân cần xử lý dài hạn hay đề xuất thay đổi?
2. **Ảnh hưởng và tính cấp bách:** Người dùng nào, hành trình nào, thời lượng bao lâu, rủi ro có lan rộng không?
3. **Liên kết:** Đã có incident/problem/change request liên quan chưa? Có nên gắn vào hồ sơ hiện hữu để tránh trùng?
4. **Chủ sở hữu:** Ai đang on-call, ai là IC khi cần, ai phụ trách truyền thông, ai chịu trách nhiệm sửa lâu dài?
5. **Quyết định và bằng chứng:** Điều gì đã được xác minh, điều gì chỉ là giả thuyết, hành động nào được thực hiện, kết quả ra sao?
6. **Điều kiện đóng:** Alert hết điều kiện kích hoạt, incident khôi phục, problem giảm rủi ro và RFC đã triển khai/kiểm chứng đều có tiêu chí riêng.
7. **Học hỏi:** Có lỗ hổng runbook, giám sát hoặc phối hợp cần đưa vào postmortem và diễn tập tiếp theo không?

Hãy nhớ năm câu hỏi định hướng:

> **Event:** Điều gì xảy ra? **Alert:** Điều gì đáng chú ý? **Incident:** Ai đang bị ảnh hưởng và khôi phục thế nào? **Problem:** Vì sao điều đó xảy ra hoặc có thể tái diễn? **Change request:** Chúng ta sẽ thay đổi hệ thống một cách kiểm soát ra sao?

Phân biệt được năm khái niệm giúp đội DevOps tránh ba sai lệch thường gặp: bị ngập bởi tín hiệu không hành động được, chậm ứng phó vì mải tìm nguyên nhân, và bỏ quên biện pháp phòng ngừa khi dịch vụ đã hoạt động trở lại. Các bản ghi được **liên kết đúng, có người chịu trách nhiệm và có bằng chứng**, từ đó hỗ trợ toàn bộ vòng đời quản lý sự cố của một dịch vụ tin cậy.
