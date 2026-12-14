# Chia sẻ hiểu biết về rủi ro, phạm vi và giới hạn kiểm chứng

## 1. Vì sao nhóm kiểm thử cần cùng hiểu rủi ro và giới hạn?

Một nhóm phát triển chuẩn bị phát hành dịch vụ đặt phòng họp. Tester báo cáo: “Các ca chức năng chính đã Pass”. Developer hiểu rằng logic đặt phòng đã được kiểm tra. Product owner hiểu rằng nhân viên có thể đặt phòng bình thường. Operations lại muốn biết hệ thống có chịu được giờ cao điểm và phục hồi khi một dịch vụ phụ thuộc gặp lỗi không. Người ra quyết định phát hành cần biết còn rủi ro nào chưa được kiểm chứng và ai chấp nhận rủi ro đó.

Cùng một câu “đã kiểm thử” có thể tạo ra những cách hiểu rất khác nhau. Nếu nhóm không thống nhất **phạm vi kiểm thử**, **rủi ro quan trọng** và **giới hạn của bằng chứng**, kết luận chất lượng dễ bị diễn giải quá mức. Khi sự cố xảy ra, các bên có thể phát hiện rằng họ đã giả định những điều khác nhau về môi trường, dữ liệu, hành vi hoặc trách nhiệm.

Trong chương **Vai trò và phối hợp** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này tập trung vào cách chia sẻ một bức tranh chất lượng chung giữa tester, developer, product owner, operations và các bên liên quan. Mục tiêu là giúp mọi người hiểu:

- Sản phẩm và phiên bản nào đang được đánh giá?
- Những chức năng, tình huống và thuộc tính chất lượng nào nằm trong phạm vi?
- Rủi ro nào có thể gây hậu quả lớn nếu không được phát hiện?
- Bằng chứng hiện có hỗ trợ kết luận đến mức nào?
- Điều gì chưa được kiểm tra hoặc chưa thể kiểm chứng?
- Ai sở hữu rủi ro, ai cần hành động và ai có quyền chấp nhận phần rủi ro còn lại?

Sau bài học, bạn có thể:

1. Xác định và truyền đạt phạm vi kiểm thử, phần nằm ngoài phạm vi, giả định và phụ thuộc.
2. Phân biệt rủi ro sản phẩm với rủi ro dự án, đồng thời mô tả trigger, hậu quả và chủ sở hữu.
3. Chia sẻ mức bao phủ và giới hạn bằng chứng mà không tạo cảm giác bảo đảm tuyệt đối.
4. Phối hợp vai trò và trách nhiệm giữa product, development, QA, operations, security và người dùng nghiệp vụ.
5. Tổ chức trao đổi về rủi ro, ưu tiên, blocker và quyết định chất lượng.
6. Duy trì các hồ sơ chung như scope statement, risk register, evidence map và decision log.
7. Đánh giá tác động khi phạm vi, yêu cầu, build hoặc môi trường thay đổi.

**Tình huống xuyên suốt (giả định học tập):** ứng dụng đặt phòng họp nội bộ gồm web UI, API, cơ sở dữ liệu và dịch vụ thông báo. Mọi quy tắc, số liệu và ngưỡng trong bài là ví dụ để học cách phối hợp, không phải cam kết cho một sản phẩm cụ thể.

## 2. Tạo một bức tranh chung trước khi chia việc

### 2.1. Bốn câu hỏi cần được thống nhất

Trước khi lập kế hoạch chi tiết, nhóm cần cùng trả lời:

| Câu hỏi | Nội dung cần thống nhất | Ví dụ đặt phòng |
| --- | --- | --- |
| **Sản phẩm nào?** | Phiên bản, thành phần, người dùng và môi trường đang đánh giá | Web booking, API v2, build release candidate trên staging |
| **Điều gì quan trọng?** | Mục tiêu nghiệp vụ, thuộc tính chất lượng và rủi ro | Không đặt trùng, bảo vệ lịch riêng tư, phản hồi đủ nhanh |
| **Đã có bằng chứng gì?** | Test đã chạy, môi trường, dữ liệu, kết quả và nguồn oracle | API test đạt với một request; chưa có test cạnh tranh |
| **Còn chưa biết gì?** | Khoảng trống, giả định, phụ thuộc và giới hạn | Chưa thử failover, chưa có dữ liệu tải giờ cao điểm |

Nếu các câu trả lời chưa rõ, hãy ghi thành câu hỏi cần giải quyết. Không nên để một giả định ngầm trở thành cam kết chất lượng.

### 2.2. Dùng ngôn ngữ chung

Các thuật ngữ cần có cách hiểu nhất quán:

- **Scope — Phạm vi:** những phần, hành vi, điều kiện và mục tiêu nằm trong công việc đánh giá.
- **Risk — Rủi ro:** khả năng một sự kiện hoặc điều kiện gây hậu quả không mong muốn.
- **Coverage — Mức bao phủ:** những yêu cầu, điều kiện, trạng thái, môi trường hoặc rủi ro đã được liên kết với hoạt động kiểm thử.
- **Evidence — Bằng chứng:** dữ liệu quan sát được hỗ trợ một nhận định trong điều kiện xác định.
- **Limitation — Giới hạn:** điều kiện hoặc khoảng trống làm hạn chế khả năng suy luận từ bằng chứng.
- **Assumption — Giả định:** điều tạm được xem là đúng để lập kế hoạch nhưng chưa được xác nhận đầy đủ.
- **Dependency — Phụ thuộc:** thành phần, người, dữ liệu hoặc quyết định cần có để hoạt động kiểm thử thực hiện được.
- **Residual risk — Rủi ro còn lại:** rủi ro vẫn tồn tại sau các biện pháp kiểm soát và kiểm thử đã thực hiện.

Không phải mọi nhóm đều dùng đúng cùng một từ. Nếu công cụ hoặc quy trình nội bộ định nghĩa khác, hãy ghi lại định nghĩa áp dụng để tránh hiểu nhầm.

### 2.3. Một kết luận chỉ có ý nghĩa trong phạm vi đã nêu

So sánh:

- “Chức năng đặt phòng đã được kiểm thử.”
- “Trên build RC-4 tại staging, 28 test case về luồng tạo, xem và hủy booking đã chạy; chưa kiểm tra concurrency, failover và tải cao.”

Câu thứ hai cho người đọc biết **đã làm gì và chưa làm gì**. Câu thứ nhất có thể khiến người nhận tưởng rằng mọi rủi ro của chức năng đã được đánh giá.

## 3. Xác định phạm vi kiểm thử và ranh giới

### 3.1. Scope statement nên mô tả những chiều nào?

Một scope statement có thể gồm:

1. **Sản phẩm/thành phần:** web, mobile, API, service, database, tích hợp ngoài.
2. **Chức năng/luồng:** tạo, xem, sửa, hủy, tìm kiếm, thông báo.
3. **Nhóm người dùng và quyền:** nhân viên, quản trị viên, người điều phối, khách.
4. **Dữ liệu và trạng thái:** dữ liệu mới, lịch sử, dữ liệu biên, quyền và trạng thái chuyển tiếp.
5. **Thuộc tính chất lượng:** chức năng, hiệu năng, bảo mật, độ tin cậy, khả dụng, tiếp cận, tương thích.
6. **Cấp độ/loại kiểm thử:** unit, integration, system, acceptance, regression, load, security.
7. **Môi trường và phiên bản:** build, cấu hình, browser, DB schema, feature flag.
8. **Phụ thuộc:** dịch vụ ngoài, tài khoản, thiết bị, dữ liệu seed, nhóm vận hành.
9. **Thời gian và giới hạn:** mốc bàn giao, thời lượng chạy, nguồn lực, các điều kiện chưa sẵn sàng.
10. **Ngoài phạm vi:** điều chưa được đánh giá và lý do.

### 3.2. Ví dụ scope statement

**Phạm vi kiểm thử cho release candidate của ứng dụng đặt phòng (giả định):**

| Mục | Trong phạm vi | Ngoài phạm vi / giới hạn |
| --- | --- | --- |
| Thành phần | Web UI, Booking API, database tích hợp, dịch vụ thông báo sandbox | Ứng dụng native chưa phát hành |
| Luồng | Tạo, xem, hủy booking; kiểm tra quyền owner; xử lý khung đã chiếm | Đặt phòng định kỳ chưa được triển khai |
| Vai trò | Employee, Room Admin | Tài khoản khách bên ngoài |
| Chất lượng | Tính đúng nghiệp vụ, phân quyền cơ bản, p95 API theo tải tham chiếu | Penetration test độc lập toàn hệ thống chưa nằm trong đợt này |
| Môi trường | Staging với cấu hình gần production đã ghi nhận | Hạ tầng production và nhà cung cấp thông báo thật |
| Dữ liệu | Dataset giả lập có biên thời gian và lịch trùng | Dữ liệu lịch sử thật đã ẩn danh chưa được cấp |
| Thời gian | Kiểm thử đến ngày chốt release candidate | Theo dõi vận hành sau phát hành thuộc kế hoạch riêng |

Một mục “ngoài phạm vi” không có nghĩa rủi ro của nó biến mất. Cần nêu **tác động, chủ sở hữu và cách xử lý** nếu rủi ro đó quan trọng đối với quyết định phát hành.

### 3.3. Phân biệt phạm vi kiểm thử với phạm vi sản phẩm

- **Phạm vi sản phẩm:** những chức năng và cam kết mà sản phẩm cung cấp.
- **Phạm vi kiểm thử:** những phần được đánh giá trong một đợt, trên một build và với nguồn lực cụ thể.
- **Phạm vi phát hành:** những chức năng/cấu hình thực sự được bật cho người dùng trong đợt phát hành.

Ví dụ, sản phẩm hỗ trợ Chrome và Safari, nhưng đợt kiểm thử hiện tại chỉ chạy Chrome. Không được diễn đạt rằng “sản phẩm đã kiểm tra tương thích trình duyệt” nếu Safari chưa được đánh giá. Có thể nói “đã kiểm tra Chrome trong phạm vi; Safari còn là khoảng trống”.

### 3.4. Ngoài phạm vi cần có lý do và người nhận rủi ro

Không nên chỉ liệt kê “mobile không test”. Hãy làm rõ:

- Vì sao không kiểm tra: chưa có build, không đủ thiết bị, chưa thuộc release?
- Rủi ro nào có thể phát sinh?
- Người dùng nào bị ảnh hưởng?
- Có workaround hoặc giới hạn phát hành nào?
- Ai sở hữu việc bổ sung kiểm thử?
- Ai có thẩm quyền chấp nhận rủi ro còn lại?

Đây là cách biến “ngoài phạm vi” từ một ghi chú hành chính thành thông tin có thể dùng để ra quyết định.

## 4. Nhận diện và chia sẻ rủi ro

### 4.1. Rủi ro sản phẩm và rủi ro dự án

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Product risk — Rủi ro sản phẩm** | Điều gì có thể sai trong sản phẩm và gây hậu quả cho người dùng/nghiệp vụ? | Hai nhân viên cùng nhận xác nhận cho một phòng cùng giờ |
| **Project risk — Rủi ro dự án** | Điều gì có thể cản trở việc xây dựng, kiểm thử hoặc bàn giao đúng kế hoạch? | Môi trường staging chưa có cấu hình tương đương production |
| **Delivery/dependency risk — Rủi ro bàn giao/phụ thuộc** | Thành phần hoặc bên khác có thể không sẵn sàng? | Dịch vụ thông báo sandbox chưa cấp tài khoản |
| **Operational risk — Rủi ro vận hành** | Điều gì có thể gây gián đoạn khi triển khai và vận hành? | Không có cảnh báo khi queue thông báo bị nghẽn |

Một rủi ro dự án có thể làm tăng rủi ro sản phẩm. Ví dụ thiếu môi trường concurrency test khiến nhóm không biết liệu đặt phòng trùng có được ngăn chặn hay không.

### 4.2. Cấu trúc mô tả một rủi ro

Một rủi ro nên được mô tả bằng:

- **Điều kiện hoặc nguyên nhân:** tình huống có thể kích hoạt.
- **Sự kiện không mong muốn:** điều có thể xảy ra.
- **Hậu quả:** ảnh hưởng tới người dùng, dữ liệu, an toàn, tiền, vận hành hoặc lịch bàn giao.
- **Khả năng/phơi nhiễm:** mức thường xuyên hoặc cơ hội xảy ra theo bối cảnh.
- **Mức ảnh hưởng:** hậu quả nếu xảy ra.
- **Tín hiệu/trigger:** dấu hiệu cho thấy rủi ro đang tăng hoặc đã xảy ra.
- **Biện pháp kiểm soát:** thiết kế, test, giám sát, fallback hoặc quy trình.
- **Owner:** người/nhóm chịu trách nhiệm theo dõi và hành động.
- **Rủi ro còn lại:** phần chưa được loại bỏ sau kiểm soát.

Ví dụ mô tả tốt:

> Khi hai request đặt cùng phòng đến gần đồng thời, nếu kiểm tra chỗ trống và ghi booking không được xử lý nguyên tử, hệ thống có thể xác nhận hai lịch chồng lấn, gây xung đột cuộc họp.

Câu này thể hiện điều kiện, sự kiện và hậu quả. Câu “có thể có bug đặt phòng” quá chung để chọn phép kiểm thử.

### 4.3. Đánh giá rủi ro theo khả năng và tác động

Một ma trận định tính có thể hỗ trợ thảo luận:

| Khả năng | Tác động thấp | Tác động trung bình | Tác động cao |
| --- | --- | --- | --- |
| Thấp | Theo dõi | Xem xét kiểm tra bổ sung | Cần owner xem xét |
| Trung bình | Theo dõi có kế hoạch | Ưu tiên kiểm thử | Ưu tiên cao |
| Cao | Lập biện pháp giảm thiểu | Ưu tiên cao | Xử lý trước quyết định phát hành |

Đây là công cụ giao tiếp, không phải phép tính xác suất chính xác. Nhóm phải định nghĩa mức “thấp/trung bình/cao” theo bối cảnh. Một rủi ro hiếm nhưng gây lộ dữ liệu nghiêm trọng vẫn có thể cần ưu tiên cao.

### 4.4. Ví dụ risk register

| ID | Rủi ro | Khả năng | Tác động | Bằng chứng/kiểm soát hiện có | Khoảng trống và owner |
| --- | --- | --- | --- | --- | --- |
| PR-01 | Hai booking cùng phòng/giờ được Confirmed | Trung bình | Cao | Unit test overlap; test hai request tuần tự | Chưa có concurrency test; Booking team |
| PR-02 | Người không phải owner hủy lịch | Thấp | Cao | API authorization test cho một role | Chưa thử mọi vai trò và endpoint; Security/QA |
| PR-03 | Lịch hiển thị lệch múi giờ | Trung bình | Cao | Một ca UTC+07 | Chưa thử DST và timezone thiết bị/server nếu được hỗ trợ; Frontend/API |
| PR-04 | API chậm giờ cao điểm | Trung bình | Trung bình | Load test 20 người dùng ảo | Chưa đạt tải tham chiếu 50; Performance/Operations |
| PR-05 | Thông báo gửi chậm hoặc mất | Trung bình | Thấp/Trung bình | Sandbox test cơ bản | Chưa thử queue backlog và retry; Integration owner |

Các mức trong bảng là giả định. Risk register cần được cập nhật khi có test mới, defect, thay đổi phạm vi hoặc thông tin vận hành.

### 4.5. Risk owner khác test executor

- **Risk owner:** chịu trách nhiệm theo dõi rủi ro và bảo đảm có quyết định/biện pháp phù hợp.
- **Test owner/executor:** thiết kế và thực hiện phép kiểm thử, thu thập bằng chứng.
- **Fix owner:** chịu trách nhiệm điều tra và sửa vấn đề kỹ thuật.
- **Decision owner:** có thẩm quyền quyết định chấp nhận, giảm thiểu hoặc hoãn phát hành theo quy trình.

Một tester có thể là người thực hiện test PR-01 nhưng không nhất thiết là người có quyền chấp nhận rủi ro đặt trùng. Ghi rõ vai trò giúp tránh việc rủi ro “không có chủ”.

## 5. Chia sẻ mức bao phủ và giới hạn kiểm chứng

### 5.1. Bao phủ có nhiều chiều

Không nên dùng một tỷ lệ duy nhất để đại diện toàn bộ chất lượng. Mức bao phủ có thể được xem theo:

- **Requirement coverage:** yêu cầu nào đã liên kết với test hoặc bằng chứng?
- **Risk coverage:** rủi ro quan trọng nào đã có biện pháp và kết quả?
- **Condition coverage:** dữ liệu, biên, trạng thái, tổ hợp nào đã được thử?
- **Environment coverage:** build, browser, thiết bị, cấu hình nào đã được kiểm tra?
- **Workflow coverage:** luồng chính, luồng thay thế, lỗi và phục hồi nào đã chạy?
- **Quality-attribute coverage:** hiệu năng, bảo mật, độ tin cậy, usability, accessibility nào được đánh giá?

Ví dụ có 100% requirement ID gắn với ít nhất một test case nhưng nhiều test chưa chạy, test chưa kiểm tra biên hoặc môi trường production-like chưa sẵn sàng. Khi đó **liên kết yêu cầu đã đầy đủ** nhưng **bằng chứng thực thi chưa đầy đủ**.

### 5.2. Phân biệt các trạng thái bằng chứng

| Trạng thái | Ý nghĩa cần truyền đạt |
| --- | --- |
| **Designed** | Đã thiết kế test condition/case, chưa chạy |
| **Executed — Pass** | Đã chạy và expected được đáp ứng trong điều kiện ghi nhận |
| **Executed — Fail** | Đã chạy và actual lệch expected |
| **Blocked** | Không thể thực thi/đánh giá vì điều kiện phụ thuộc chưa sẵn sàng |
| **Not Run** | Chưa thực thi trong phạm vi báo cáo |
| **Not Applicable** | Đã xác định không áp dụng với lý do được ghi nhận |
| **Pending clarification** | Chưa có oracle/đặc tả đủ rõ để kết luận |

Không được cộng các ca **Designed**, **Blocked** hoặc **Not Run** vào số ca Pass. Việc có test case cho một rủi ro không đồng nghĩa rủi ro đã được kiểm chứng.

### 5.3. Giới hạn của một kết quả Pass

Một test Pass chỉ hỗ trợ nhận định trong điều kiện đã kiểm tra. Những giới hạn thường gặp:

1. **Miền dữ liệu:** chưa thử mọi giá trị, giá trị biên hoặc dữ liệu lịch sử.
2. **Trạng thái và thứ tự:** chưa thử mọi chuỗi thao tác, retry, concurrency.
3. **Môi trường:** chỉ thử staging, chưa thử cấu hình production hoặc thiết bị khác.
4. **Phụ thuộc:** dùng mock/sandbox nên chưa bao phủ hành vi dịch vụ thật.
5. **Oracle:** expected có thể thiếu hoặc sai nếu căn cứ chưa được xác nhận.
6. **Quan sát:** UI Pass không chứng minh database, queue hoặc side effect đều đúng.
7. **Thời gian và tải:** phép đo ngắn không chứng minh hành vi dài hạn hoặc khi quá tải.
8. **Tính ổn định của test:** flaky test có thể tạo kết quả không đáng tin.
9. **Phạm vi yêu cầu:** đặc tả đúng chưa chắc phản ánh đầy đủ nhu cầu sử dụng.

Vì vậy, báo cáo nên nêu **đã kiểm chứng điều gì và trong điều kiện nào**, không nói “hệ thống không còn lỗi”.

### 5.4. Confidence không phải một con số tùy ý

Nhóm có thể mô tả mức tin cậy theo căn cứ:

- **Bằng chứng mạnh trong phạm vi:** oracle rõ, test lặp lại được, dữ liệu và môi trường phù hợp, quan sát đúng lớp, rủi ro quan trọng đã được kiểm tra.
- **Bằng chứng còn hạn chế:** test có chạy nhưng chỉ trên một môi trường hoặc một tập dữ liệu nhỏ.
- **Chưa đủ bằng chứng:** test Blocked, yêu cầu mơ hồ, phụ thuộc chưa sẵn sàng hoặc không có điểm quan sát.

Nếu dùng nhãn High/Medium/Low, phải định nghĩa tiêu chí của nhóm. Không nên ghi “confidence 95%” khi không có phương pháp thống kê hoặc mô hình xác suất hỗ trợ con số đó.

## 6. Phối hợp vai trò trong hoạt động kiểm thử

### 6.1. Các vai trò thường tham gia

| Vai trò | Đóng góp chính | Thông tin cần chia sẻ |
| --- | --- | --- |
| **Product owner / Business owner** | Mục tiêu, quy tắc nghiệp vụ, phạm vi và quyết định chấp nhận | Rủi ro người dùng, yêu cầu chưa rõ, giới hạn sản phẩm |
| **Tester / QA** | Phân tích rủi ro, thiết kế và thực hiện test, đánh giá bằng chứng | Coverage, Pass/Fail/Blocked, điều kiện chưa kiểm chứng |
| **Developer** | Hiểu thiết kế/mã, phân tích nguyên nhân, sửa và hỗ trợ quan sát | Thành phần thay đổi, tác động, log và giới hạn kỹ thuật |
| **Architect / Tech lead** | Ranh giới hệ thống, kiến trúc, trade-off và tiêu chí kỹ thuật | Phụ thuộc, điểm nghẽn, giả định kiến trúc và rủi ro tích hợp |
| **Operations / SRE** | Môi trường, triển khai, giám sát, backup, phục hồi | Khả năng vận hành, cảnh báo, rollback và sự cố |
| **Security / Privacy** | Threat model, kiểm soát truy cập, dữ liệu và nghĩa vụ bảo vệ | Rủi ro bảo mật, giới hạn test và biện pháp xử lý |
| **Support / User representative** | Tình huống thực tế, hành vi người dùng, phản hồi và workaround | Tác động, nhóm bị ảnh hưởng, mức dễ hiểu và hỗ trợ |
| **Release manager / Decision owner** | Tổng hợp điều kiện phát hành và quyết định theo thẩm quyền | Rủi ro còn lại, phụ thuộc, phương án và người chịu trách nhiệm |

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Dù vậy, cần làm rõ **ai chịu trách nhiệm cho quyết định nào**.

### 6.2. RACI giúp tránh khoảng trống trách nhiệm

RACI thường biểu diễn:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng cho kết quả/quyết định.
- **C — Consulted:** người cần tham vấn hai chiều.
- **I — Informed:** người cần được cập nhật.

Ví dụ ma trận đơn giản:

| Hoạt động | Product owner | QA lead | Developer | Operations | Release owner |
| --- | --- | --- | --- | --- | --- |
| Chốt acceptance criteria | A/R | C | C | I | I |
| Lập risk register kiểm thử | C | A/R | C | C | I |
| Thiết kế test case | C | A/R | C | I | I |
| Sửa defect | I | C | A/R | C | I |
| Chuẩn bị staging | I | C | C | A/R | I |
| Đánh giá rủi ro còn lại | A | R | C | C | C |
| Quyết định phát hành | C | C | C | C | A/R |

Ma trận chỉ là ví dụ. Một công việc nên có **một A rõ ràng** theo cách quản trị của nhóm; tránh để mọi người đều nghĩ người khác chịu trách nhiệm.

### 6.3. Tester cung cấp bằng chứng, không tự nhận mọi quyền quyết định

Tester có trách nhiệm:

- Nêu rủi ro và giới hạn đã phát hiện.
- Đánh giá mức bao phủ và chất lượng bằng chứng.
- Báo blocker hoặc failure theo quy trình.
- Đề xuất kiểm thử bổ sung dựa trên rủi ro.
- Nêu tác động nếu bỏ qua một khoảng trống.

Tester không mặc nhiên có quyền:

- Thay đổi quy tắc nghiệp vụ.
- Chấp nhận rủi ro thay product/security/operations owner.
- Cam kết môi trường production an toàn.
- Quyết định phát hành nếu quy trình giao quyền cho người khác.

Điều này không làm giảm vai trò của QA. Nó giúp kết luận kiểm thử được dùng đúng trong quá trình ra quyết định.

## 7. Tổ chức các cuộc trao đổi về rủi ro và phạm vi

### 7.1. Kickoff kiểm thử

Cuộc kickoff nên chốt:

- Mục tiêu và mốc phát hành.
- Build, thành phần, người dùng và luồng thuộc phạm vi.
- Test basis và phiên bản yêu cầu.
- Rủi ro ban đầu và điều kiện ưu tiên.
- Môi trường, dữ liệu, tài khoản và phụ thuộc.
- Vai trò, owner và kênh trao đổi.
- Tiêu chí hoàn thành/thoát kiểm thử.
- Những điều chưa rõ và thời hạn quyết định.

Đầu ra hữu ích là **scope statement**, **risk register ban đầu**, **dependency list** và danh sách câu hỏi mở.

### 7.2. Risk workshop

Một buổi workshop hiệu quả không chỉ hỏi “có thể có bug gì?” mà cần đi qua:

1. Luồng và tài sản quan trọng.
2. Điều kiện có thể kích hoạt failure.
3. Hậu quả đối với người dùng và nghiệp vụ.
4. Biện pháp hiện có và khoảng trống.
5. Cách phát hiện, phục hồi và giảm tác động.
6. Owner và thời điểm cần quyết định.

Có thể dùng sơ đồ kiến trúc, data flow, state model, lịch sử sự cố hoặc user journey để gợi ý. Ghi nhận cả rủi ro chưa thống nhất và giả định.

### 7.3. Daily sync / checkpoint

Không cần biến buổi cập nhật ngắn thành đọc toàn bộ test report. Mỗi người có thể chia sẻ:

- Rủi ro hoặc blocker mới xuất hiện.
- Thay đổi về build, dữ liệu hoặc môi trường.
- Bằng chứng quan trọng mới thu được.
- Test nào đang bị chặn và phụ thuộc ai.
- Quyết định nào cần owner phản hồi.
- Phạm vi hoặc ưu tiên nào cần điều chỉnh.

Nếu không có thay đổi đáng kể, có thể cập nhật bất đồng bộ bằng bảng trạng thái chung.

### 7.4. Triage và review rủi ro

Triage nên phân biệt:

- **Defect đã có bằng chứng:** actual lệch expected theo căn cứ.
- **Rủi ro chưa thành failure:** có điều kiện nguy hiểm nhưng chưa quan sát được.
- **Vấn đề môi trường:** ngăn test thực thi hoặc làm kết quả không đại diện.
- **Yêu cầu chưa rõ:** chưa có oracle đủ tin cậy.
- **Khoảng trống phạm vi:** một nhóm người dùng/thiết bị/luồng chưa được đánh giá.

Mỗi mục cần quyết định: kiểm tra tiếp, sửa, chấp nhận rủi ro, thay đổi phạm vi hay cần thêm thông tin. Ghi lại owner và ngày xem xét.

### 7.5. Release readiness review

Trước phát hành, các bên nên cùng xem:

- Các tiêu chí bắt buộc và rủi ro ưu tiên cao.
- Defect mở và ảnh hưởng.
- Test Blocked/Not Run và nguyên nhân.
- Khác biệt giữa môi trường test và production.
- Monitoring, alert, backup, rollback và hỗ trợ.
- Rủi ro còn lại, owner và quyết định chấp nhận.
- Giới hạn rollout hoặc điều kiện dừng nếu có.

Không dùng tỷ lệ Pass duy nhất làm quyết định. Một test S1 chưa chạy có thể quan trọng hơn 30 test UI phụ đã Pass.

## 8. Chia sẻ thông tin theo đối tượng nhận

### 8.1. Cùng một rủi ro, nhiều cách diễn đạt

Giả sử rủi ro là hai người có thể nhận xác nhận cho cùng một phòng và giờ.

| Người nhận | Cách trình bày nên dùng |
| --- | --- |
| Product owner | “Có khả năng hai nhân viên cùng tin rằng họ đã đặt được một phòng. Điều này có thể gây xung đột cuộc họp và cần quyết định mức rủi ro chấp nhận.” |
| Developer | “Hai request độc lập cùng ROOM-A và time range có thể cùng qua kiểm tra availability trước khi transaction commit; cần kiểm tra atomicity/constraint và trạng thái cuối.” |
| Operations | “Cần log/cảnh báo cho booking overlap, theo dõi response 201 và số bản ghi Confirmed theo room/time; xác nhận rollback/restore path.” |
| Release owner | “Concurrency test chưa chạy trên build mục tiêu do DB staging chưa có cấu hình tương đương. Đây là khoảng trống liên quan rủi ro cao; cần quyết định hoãn, bổ sung kiểm tra hoặc chấp nhận có điều kiện.” |
| User representative | “Trong tình huống nhiều người đặt cùng lúc, hệ thống cần cho biết rõ ai đã có phòng và ai cần chọn khung khác.” |

Thông tin kỹ thuật nên đủ cho người thực hiện; thông tin quyết định nên nêu **tác động và lựa chọn**. Không cần gửi raw log cho người chỉ cần quyết định, nhưng phải có đường dẫn tới bằng chứng chi tiết.

### 8.2. Cấu trúc một risk briefing ngắn

Một risk briefing có thể theo thứ tự:

1. **Risk statement:** điều kiện, sự kiện và hậu quả.
2. **Current status:** mới là giả thuyết, đã có failure hay đã có bằng chứng kiểm soát?
3. **Evidence:** test/build/môi trường và kết quả.
4. **Scope/limitation:** điều gì đã và chưa được kiểm tra.
5. **Impact:** người dùng, dữ liệu, vận hành hoặc lịch phát hành.
6. **Options:** kiểm tra bổ sung, giảm phạm vi, mitigation, rollback hoặc chấp nhận.
7. **Owner and decision date:** ai hành động, ai quyết định và khi nào cần quyết định.

### 8.3. Phân biệt fact, assumption, risk và decision

| Nhãn | Cách ghi | Ví dụ |
| --- | --- | --- |
| **Fact — Sự kiện đã xác nhận** | Có bằng chứng trực tiếp | Hai request trả 201 trong run R-14 |
| **Assumption — Giả định** | Chưa xác minh, dùng tạm để lập kế hoạch | Staging có isolation level giống production |
| **Risk — Rủi ro** | Điều có thể xảy ra và hậu quả | Hai booking có thể cùng được Confirmed |
| **Decision — Quyết định** | Người có thẩm quyền chốt lựa chọn | Hoãn phát hành để chạy concurrency test trên cấu hình gần production |

Nếu không gắn nhãn, người đọc có thể hiểu một giả định là fact hoặc một đề xuất là quyết định đã được phê duyệt.

## 9. Quản lý giả định, phụ thuộc và câu hỏi mở

### 9.1. Assumption log

Một giả định nên có:

- ID và nội dung cụ thể.
- Lý do cần giả định.
- Người xác nhận hoặc owner cần trả lời.
- Tác động nếu giả định sai.
- Hạn cần xác minh.
- Trạng thái: Open, Confirmed, Rejected, Expired.

Ví dụ:

| ID | Giả định | Nếu sai thì sao? | Owner / hạn |
| --- | --- | --- | --- |
| A-01 | Staging sử dụng cùng kiểu transaction isolation như production | Concurrency test có thể không đại diện | DBA/Operations xác nhận trước performance gate |
| A-02 | Sandbox notification giữ nguyên contract production | Có thể bỏ sót lỗi tích hợp thật | Integration owner |
| A-03 | Tất cả booking dùng timezone Asia/Ho_Chi_Minh | Test thời gian có thể sai kỳ vọng với user khác vùng | Product/API owner |

### 9.2. Dependency log

Phụ thuộc cần được ghi theo dạng có thể hành động:

| ID | Phụ thuộc | Cần gì? | Tác động nếu trễ | Owner |
| --- | --- | --- | --- | --- |
| D-01 | Staging database | Schema và cấu hình concurrency gần production | Không chạy được test cạnh tranh đại diện | Operations/DBA |
| D-02 | Test accounts | Employee, Admin và Viewer | Thiếu bằng chứng phân quyền | QA/Identity owner |
| D-03 | Notification sandbox | Credential và callback endpoint | Chưa kiểm tra luồng thông báo | Integration owner |
| D-04 | Test data | Lịch biên và dataset đủ lớn | Không thể tái lập điều kiện | QA/Data owner |

### 9.3. Không để câu hỏi mở biến mất trong chat

Câu hỏi chưa được giải quyết nên được ghi vào nơi cả nhóm có thể theo dõi, kèm:

- Nội dung câu hỏi.
- Quyết định nào đang bị chặn.
- Người có quyền trả lời.
- Hạn phản hồi.
- Phương án tạm thời, nếu có.
- Cách cập nhật test khi đã có câu trả lời.

Chat hữu ích để trao đổi nhanh nhưng không nên là nơi duy nhất lưu quyết định quan trọng.

## 10. Evidence map và decision log

### 10.1. Evidence map liên kết nhận định với bằng chứng

| Claim / Risk | Bằng chứng hiện có | Giới hạn | Kết luận có thể nói |
| --- | --- | --- | --- |
| PR-01: không đặt trùng | Unit overlap test Pass; hai request tuần tự Pass | Chưa có concurrency test | Logic đơn lẻ đạt; xử lý đồng thời chưa được chứng minh |
| PR-02: phân quyền owner | API test Employee/Viewer Pass | Chưa thử admin delegation | Hai role đã thử đạt; các quyền ủy nhiệm còn thiếu |
| PR-03: timezone | Một test +07 Pass | Chưa thử timezone thiết bị khác và DST nếu có hỗ trợ | Chỉ có bằng chứng cho cấu hình đã chạy |
| PR-04: hiệu năng | p95 = 1,7 giây ở 20 VU | Mục tiêu là 50 VU | Kết quả 20 VU không chứng minh đạt tải mục tiêu |
| PR-05: thông báo | Sandbox nhận một sự kiện thành công | Chưa thử retry/backlog | Luồng thành công cơ bản đã kiểm tra |

Evidence map giúp tránh câu nói chung “đã test rồi”. Nó chỉ ra **claim nào được hỗ trợ, bằng chứng nào hỗ trợ và giới hạn nào còn tồn tại**.

### 10.2. Decision log

Một quyết định quan trọng nên ghi:

| Trường | Ví dụ |
| --- | --- |
| Decision ID | DEC-REL-04 |
| Ngày / phiên bản | Ngày họp và release candidate |
| Vấn đề | Chưa có concurrency test trên môi trường tương đương production |
| Bằng chứng | Test tuần tự đạt; test concurrency Blocked do DB config |
| Các lựa chọn | Hoãn phát hành; bổ sung môi trường; giới hạn rollout; chấp nhận rủi ro |
| Quyết định | Ví dụ: hoãn cho tới khi concurrency test hoàn tất |
| Người có thẩm quyền | Release owner theo quy trình |
| Owner hành động | Operations chuẩn bị DB; QA thực hiện test |
| Điều kiện xem xét lại | Build mới, test kết quả, thay đổi cấu hình |

Decision log không cần dài. Nó cần đủ để người khác hiểu **vì sao nhóm đã chọn**, dựa trên bằng chứng nào và ai chịu trách nhiệm.

## 11. Đánh giá và truyền đạt rủi ro còn lại

### 11.1. Risk mitigation không có nghĩa rủi ro bằng không

Các biện pháp có thể:

- **Avoid:** thay đổi thiết kế/phạm vi để loại bỏ điều kiện rủi ro.
- **Reduce:** giảm khả năng hoặc tác động bằng kiểm soát và kiểm thử.
- **Transfer/share:** chuyển một phần trách nhiệm hoặc rủi ro theo hợp đồng/bên cung cấp, nhưng không làm mất trách nhiệm quản trị của tổ chức.
- **Accept:** chấp nhận rủi ro còn lại bởi người có thẩm quyền, với lý do và điều kiện rõ.

Ví dụ, nếu chưa thể kiểm thử tải production, nhóm có thể giới hạn rollout cho một nhóm nhỏ, theo dõi latency/error rate và có điều kiện rollback. Đây là mitigation có điều kiện, không phải bằng chứng hệ thống đã chịu được toàn bộ tải.

### 11.2. Ghi rủi ro còn lại

Một residual risk record nên có:

- Rủi ro gốc và trạng thái sau kiểm soát.
- Bằng chứng đã thu thập.
- Phần chưa được kiểm chứng.
- Hậu quả và nhóm người dùng bị ảnh hưởng.
- Biện pháp giám sát/giảm tác động.
- Owner theo dõi.
- Người có thẩm quyền chấp nhận.
- Thời hạn xem xét lại hoặc điều kiện đóng.

Không để QA tự nhận trách nhiệm chấp nhận rủi ro thay business owner hoặc người được giao quyền. QA nêu bằng chứng và khuyến nghị; quyền quyết định theo quy trình tổ chức.

### 11.3. Viết kết luận theo phạm vi

**Cách nói quá mức:**

> Hệ thống đặt phòng an toàn và không có lỗi.

**Cách nói có căn cứ hơn:**

> Trên release candidate RC-4 tại staging, các test tạo, xem, hủy và phân quyền cơ bản đã đạt trong các điều kiện ghi nhận. Chưa có bằng chứng cho tải 50 người dùng đồng thời hoặc failover của database; rủi ro đặt trùng khi cạnh tranh vẫn mở. Nhóm cần hoàn tất concurrency test và review phương án phục hồi trước quyết định phát hành.

Kết luận thứ hai không phủ nhận những gì đã đạt. Nó **giữ đúng ranh giới giữa bằng chứng hiện có và điều chưa biết**.

## 12. Thay đổi phạm vi và cập nhật nhận thức chung

### 12.1. Thay đổi yêu cầu làm thay đổi cả kế hoạch kiểm thử

Ví dụ product owner thay quy tắc: quản trị viên được phép đặt phòng cho người khác. Thay đổi này ảnh hưởng:

- Ma trận role/permission.
- Test data và tài khoản.
- API contract và audit event.
- UI hiển thị người đặt/người sở hữu.
- Test authorization và regression.
- Rủi ro truy cập sai hoặc nhầm quyền.

Không chỉ sửa một câu trong tài liệu. Hãy thực hiện impact analysis theo chuỗi:

~~~mermaid
flowchart TD
    A["Requirement / scope change"] --> B["Xác định artifact và thành phần bị ảnh hưởng"]
    B --> C["Cập nhật risk register và assumptions"]
    C --> D["Đánh giá lại test conditions và test cases"]
    D --> E["Cập nhật dữ liệu, môi trường và owner"]
    E --> F["Thực hiện test / review bổ sung"]
    F --> G["Cập nhật evidence map và kết luận"]
    G --> H["Thông báo các bên và ghi decision"]
~~~

### 12.2. Khi build hoặc môi trường thay đổi

Một kết quả Pass trên build trước không tự áp dụng cho build mới. Cần xác định:

- Thay đổi nằm ở thành phần nào?
- Test nào bị ảnh hưởng trực tiếp hoặc gián tiếp?
- Config/feature flag có đổi không?
- Dữ liệu migration có thay đổi không?
- Môi trường có tương đương không?
- Cần retest, regression hay kiểm thử mới?

Việc đánh giá lại không nhất thiết chạy lại mọi test. Chọn theo **change impact và rủi ro**, nhưng phải ghi căn cứ vì sao một nhóm test được chọn hoặc loại trừ.

### 12.3. Cập nhật thông tin theo một nguồn chung

Để tránh nhiều bảng và tin nhắn mâu thuẫn, nhóm có thể chỉ định nguồn chính cho:

- Scope và baseline yêu cầu.
- Risk register và owner.
- Test plan/case/result.
- Evidence và defect.
- Assumption/dependency log.
- Decision log và trạng thái phát hành.

Các công cụ có thể là issue tracker, wiki, test management tool hoặc bảng chia sẻ. Điều quan trọng là **có owner, phiên bản, quyền truy cập và quy tắc cập nhật**, không phải tên công cụ.

## 13. Bàn giao và phối hợp khi có phụ thuộc hoặc blocker

### 13.1. Một blocker cần thông tin nào?

Một blocker tốt mô tả:

1. **Việc đang bị chặn:** test condition, quyết định hoặc mốc nào?
2. **Nguyên nhân hiện biết:** thiếu môi trường, quyền, dữ liệu, contract hay quyết định?
3. **Bằng chứng:** lỗi kết nối, ticket yêu cầu quyền, cấu hình chưa có.
4. **Ảnh hưởng:** test nào chưa chạy, rủi ro nào chưa có bằng chứng?
5. **Owner phụ thuộc:** ai có thể gỡ?
6. **Hạn cần:** mốc nào ảnh hưởng kế hoạch?
7. **Phương án tạm:** có thể chạy phần độc lập hoặc dùng mock trong phạm vi nào?

Ví dụ:

> TC-BOOK-CONCURRENT-01 đang Blocked vì staging DB chưa bật cấu hình transaction cần cho bài test cạnh tranh. Điều này khiến PR-01 chưa có bằng chứng trên môi trường đại diện. DBA/Operations cần xác nhận cấu hình trước ngày test lại; trong thời gian chờ, QA có thể hoàn tất unit test và review logic, nhưng các kết quả đó không thay thế concurrency integration test.

### 13.2. Bàn giao giữa QA và developer

Một handoff tốt cần có:

- Test ID, requirement/risk ID và build.
- Điều kiện ban đầu và dữ liệu.
- Steps và expected/actual.
- Bằng chứng, request ID và log đã làm sạch.
- Tần suất tái hiện và điều kiện đối chứng.
- Phần đã xác nhận và phần còn là giả thuyết.
- Câu hỏi cụ thể cần developer hỗ trợ.
- Điều kiện để tester retest sau sửa.

Không nên chỉ gửi ảnh kèm câu “xem giúp”. Developer cần đủ dữ kiện để bắt đầu phân tích mà không phải dựng lại toàn bộ bối cảnh.

### 13.3. Bàn giao cho operations/release

Operations cần hiểu:

- Thành phần và cấu hình được đánh giá.
- Những rủi ro cần monitor.
- Ngưỡng cảnh báo và tín hiệu failure.
- Cách rollback/khôi phục đã được kiểm tra hay chưa.
- Phụ thuộc bên ngoài và giới hạn sandbox.
- Owner xử lý khi có alert.

Release owner cần hiểu **các điều kiện go/no-go**, issue mở, risk acceptance, phạm vi rollout và người có thẩm quyền quyết định.

## 14. Thực hành: chia sẻ rủi ro và giới hạn trước phát hành

### 14.1. Tình huống

Một release candidate của dịch vụ đặt phòng có kết quả giả định:

- 42/45 test đã có kết quả: 39 Pass, 3 Fail.
- 5 test Blocked do môi trường tích hợp.
- 4 test Not Run do thiếu thời gian.
- Unit test cho logic khoảng thời gian Pass.
- Hai request tuần tự đặt cùng phòng: request thứ hai bị từ chối đúng.
- Chưa có test hai request đồng thời.
- API authorization test cho Employee và Viewer Pass; chưa thử role Admin delegate.
- Load test ở 20 người dùng ảo đạt p95 1,7 giây; mục tiêu tham chiếu là 50 người dùng ảo.
- Staging không có cùng cấu hình DB như production.

**Nhiệm vụ:**

1. Viết scope statement ngắn, nêu rõ trong và ngoài phạm vi.
2. Tạo ít nhất ba product risks và một project/dependency risk.
3. Chỉ ra bằng chứng nào đang hỗ trợ từng risk và khoảng trống nào còn lại.
4. Xác định owner phù hợp cho từng rủi ro.
5. Viết một risk briefing cho product owner và một thông điệp kỹ thuật cho developer.
6. Nêu những điều không được kết luận từ 39 test Pass.
7. Đề xuất các lựa chọn trước phát hành và người có thẩm quyền quyết định.
8. Tạo một residual risk record nếu tổ chức chọn phát hành giới hạn.
9. Xác định thông tin cần cập nhật khi staging được thay bằng môi trường có cấu hình gần production.

### 14.2. Gợi ý phân tích

| Rủi ro | Bằng chứng hiện có | Khoảng trống | Owner gợi ý |
| --- | --- | --- | --- |
| PR-01: đặt trùng khi concurrency | Unit overlap và request tuần tự Pass | Chưa có concurrency integration test, DB staging khác production | Booking team + QA + DBA |
| PR-02: phân quyền Admin delegate | Employee/Viewer test Pass | Vai trò ủy quyền chưa thử | Product/Security/QA |
| PR-03: hiệu năng ở tải mục tiêu | p95 1,7 giây tại 20 VU | Mục tiêu 50 VU chưa đo | Performance/Operations |
| Project risk: staging khác production | Đã biết cấu hình DB không tương đương | Kết quả tích hợp có thể không đại diện | Operations/DBA |

**Kết luận phù hợp:** có bằng chứng tích cực cho một số luồng và role đã thử; chưa đủ bằng chứng cho concurrency, role ủy quyền, tải mục tiêu và cấu hình production-like. Không thể suy ra dịch vụ “an toàn cho mọi trường hợp” từ 39 test Pass.

### 14.3. Ví dụ risk briefing

> Release candidate hiện có 39/42 test đã thực thi đạt; 3 test Fail, 5 Blocked và 4 Not Run. Luồng đặt một lần và xử lý overlap tuần tự có bằng chứng đạt. Tuy nhiên, PR-01 về hai request đồng thời chưa được kiểm chứng trên môi trường có cấu hình DB đại diện; bài đo hiệu năng mới chạy 20 VU trong khi mục tiêu là 50 VU; quyền Admin delegate cũng chưa được thử. Đề xuất giữ quyết định phát hành cho tới khi các owner đánh giá các khoảng trống này, hoặc đưa ra phương án rollout giới hạn kèm monitoring/rollback được phê duyệt. QA cung cấp bằng chứng và đề xuất; release owner cùng các owner rủi ro quyết định theo thẩm quyền.

### 14.4. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Scope nêu cả **in-scope** và **out-of-scope**.
- Mỗi rủi ro có điều kiện, hậu quả, owner và biện pháp.
- Không nhầm test case được thiết kế với test đã chạy.
- Không dùng tỷ lệ Pass để thay thế đánh giá rủi ro.
- Thông điệp cho product và developer phù hợp mục đích người nhận.
- Quyết định chấp nhận rủi ro thuộc đúng người có thẩm quyền.
- Có kế hoạch cập nhật khi môi trường hoặc yêu cầu thay đổi.

## 15. Mẫu tài liệu ngắn để nhóm dùng chung

### 15.1. Scope statement

~~~text
Sản phẩm / release / build:
Mục tiêu kiểm thử:
Thành phần và luồng trong phạm vi:
Vai trò / nhóm người dùng:
Thuộc tính chất lượng:
Cấp độ / loại kiểm thử:
Môi trường / dữ liệu:
Phụ thuộc:
Ngoài phạm vi:
Giới hạn / giả định:
Tiêu chí hoàn thành:
Người phê duyệt / ngày hiệu lực:
~~~

### 15.2. Risk register

~~~text
Risk ID:
Risk type (product / project / operational / dependency):
Điều kiện hoặc nguyên nhân:
Sự kiện có thể xảy ra:
Hậu quả:
Khả năng / phơi nhiễm:
Mức tác động:
Tín hiệu / trigger:
Biện pháp kiểm soát:
Bằng chứng hiện có:
Khoảng trống:
Risk owner:
Residual risk:
Ngày xem xét lại:
~~~

### 15.3. Evidence map

~~~text
Claim / Requirement / Risk ID:
Build / environment / config:
Test IDs / phương pháp:
Dữ liệu và điều kiện đã thử:
Kết quả (Pass / Fail / Blocked / Not Run):
Bằng chứng và vị trí lưu:
Giới hạn của phép kiểm tra:
Kết luận có thể đưa ra:
Rủi ro còn lại:
~~~

### 15.4. Decision log

~~~text
Decision ID:
Vấn đề / câu hỏi:
Phạm vi và rủi ro liên quan:
Bằng chứng đã xem:
Các lựa chọn:
Quyết định:
Lý do:
Người có thẩm quyền:
Owner hành động:
Điều kiện / thời hạn xem xét lại:
Ngày và phiên bản:
~~~

## 16. Những sai lầm thường gặp khi phối hợp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ báo “đã test xong” | Mỗi bên hiểu phạm vi khác nhau | Nêu build, luồng, rủi ro và test chưa chạy |
| Không ghi phần ngoài phạm vi | Người đọc tưởng đã được kiểm chứng | Ghi lý do, ảnh hưởng, owner và kế hoạch |
| Risk register không có owner | Rủi ro bị bỏ quên | Gán người theo dõi và ngày xem xét |
| Chỉ đếm test Pass | Che khuất Blocked, Not Run và rủi ro cao | Dùng evidence map và risk coverage |
| Để giả định trong chat | Quyết định bị mất hoặc hiểu khác | Ghi assumption log và xác nhận |
| Tester tự nhận quyền chấp nhận rủi ro | Sai trách nhiệm quản trị | Phân biệt người cung cấp bằng chứng và decision owner |
| Chỉ dùng ngôn ngữ kỹ thuật với nghiệp vụ | Người quyết định không hiểu tác động | Diễn đạt hậu quả với người dùng và lựa chọn |
| Chỉ dùng ngôn ngữ chung chung với developer | Khó tái hiện và sửa | Ghi điều kiện, request ID, build và trạng thái |
| Không cập nhật khi scope đổi | Kết luận dựa trên căn cứ cũ | Impact analysis và thông báo các bên |
| Giấu giới hạn để tạo cảm giác yên tâm | Quyết định phát hành thiếu căn cứ | Nêu rõ điều đã biết, chưa biết và residual risk |

## 17. Tổng kết: cùng hiểu rủi ro để cùng ra quyết định đúng

Phối hợp kiểm thử hiệu quả đòi hỏi mọi bên chia sẻ cùng một cách hiểu về **phạm vi, rủi ro, bằng chứng và giới hạn**. Scope cho biết phần nào đang được đánh giá; risk register chỉ ra điều gì có thể gây hậu quả; evidence map cho biết nhận định nào đã có bằng chứng; decision log ghi lại ai chọn phương án nào và vì sao.

Hãy duy trì bốn nguyên tắc:

1. **Nói rõ phạm vi:** sản phẩm, build, môi trường, người dùng, luồng và phần chưa kiểm tra.
2. **Gắn rủi ro với owner:** mỗi rủi ro quan trọng phải có người theo dõi, biện pháp và thời điểm xem xét.
3. **Giữ kết luận trong giới hạn bằng chứng:** phân biệt test được thiết kế, test đã chạy, kết quả và giả định.
4. **Đưa quyết định về đúng thẩm quyền:** QA cung cấp bằng chứng và khuyến nghị; owner được giao quyền quyết định chấp nhận rủi ro và phát hành.

Khi mọi người hiểu giống nhau về điều đã được kiểm chứng và điều còn chưa biết, nhóm có thể ưu tiên đúng công việc, bàn giao rõ ràng và ra quyết định chất lượng có trách nhiệm.
