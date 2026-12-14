# Kiểm thử chấp nhận từ góc nhìn các bên sử dụng

> **Chương:** Cấp độ và phạm vi  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Kiểm thử chấp nhận trả lời câu hỏi nào?

Một công ty triển khai hệ thống đặt vé xem phim mới. Developer đã hoàn tất unit test; QA đã chạy integration và system test; các API trả về đúng hợp đồng. Tuy nhiên, khi nhân viên quầy vé thử quy trình thực tế, họ phát hiện một vấn đề: khách có thể giữ ghế nhưng không hiểu vé chưa được thanh toán; khi thanh toán bị gián đoạn, nhân viên không biết đơn nào cần đối soát; bộ phận vận hành không có cách tra cứu giao dịch bị treo.

Hệ thống có thể đáp ứng nhiều yêu cầu kỹ thuật nhưng vẫn chưa sẵn sàng cho mục đích sử dụng. Câu hỏi cần trả lời lúc này không chỉ là “các test đã pass chưa?” mà là:

- Người sử dụng dự kiến có thể hoàn thành nhiệm vụ của họ không?
- Quy trình nghiệp vụ có được hỗ trợ đúng trong điều kiện vận hành thực tế không?
- Khách hàng hoặc chủ sở hữu sản phẩm có nhận được kết quả đã cam kết không?
- Bộ phận vận hành có thể giám sát, hỗ trợ và phục hồi khi xảy ra sự cố không?
- Các nghĩa vụ hợp đồng, chính sách hoặc quy định áp dụng có được đáp ứng không?
- Bằng chứng hiện có có đủ để người có thẩm quyền chấp nhận sản phẩm hoặc quyết định triển khai không?

**Kiểm thử chấp nhận (acceptance testing)** là hoạt động đánh giá hệ thống/giải pháp theo tiêu chí chấp nhận, nhu cầu, mục đích sử dụng và các điều kiện liên quan để hỗ trợ quyết định chấp nhận. Nó thường được thực hiện từ góc nhìn của khách hàng, người dùng, nghiệp vụ, vận hành hoặc bên có thẩm quyền khác.

Acceptance testing là một cấp độ kiểm thử trong nhiều mô hình phân loại, nhưng phạm vi và người tham gia có thể thay đổi theo dự án. Nó không nhất thiết chỉ diễn ra một lần ở cuối dự án; việc đánh giá prototype, bản increment hoặc pilot cũng có thể cung cấp bằng chứng chấp nhận sớm.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích mục đích và phạm vi của acceptance testing.
- Phân biệt kiểm thử chấp nhận với system testing, verification và validation.
- Nhận diện các bên liên quan và góc nhìn chấp nhận khác nhau.
- Chuyển nhu cầu của từng bên thành tiêu chí, kịch bản và bằng chứng có thể đánh giá.
- Chuẩn bị người tham gia, dữ liệu, môi trường và quy trình thực hiện UAT/nghiệm thu.
- Ghi nhận finding, defect, ngoại lệ và rủi ro tồn dư.
- Tổng hợp bằng chứng để khuyến nghị chấp nhận, chấp nhận có điều kiện, yêu cầu sửa hoặc từ chối.

## 2. Acceptance testing là cấp độ kiểm thử, không chỉ là một buổi demo

Một buổi demo cho thấy sản phẩm có thể chạy qua một luồng đã chuẩn bị. Một buổi UAT có cấu trúc cần kiểm tra các nhiệm vụ và tiêu chí đã thống nhất, có người tham gia phù hợp, dữ liệu đại diện, bằng chứng và cách xử lý phát hiện.

| Hoạt động | Mục tiêu chính | Câu hỏi |
|---|---|---|
| Demo | Giới thiệu khả năng hoặc tiến độ của sản phẩm. | “Bạn có thể xem tính năng đang hoạt động không?” |
| System testing | Đánh giá hệ thống tích hợp so với yêu cầu hệ thống. | “Hệ thống có đáp ứng đặc tả trong phạm vi test không?” |
| Acceptance testing | Đánh giá giải pháp theo tiêu chí chấp nhận và mục đích sử dụng. | “Giải pháp có đáp ứng nhu cầu và điều kiện chấp nhận của bên sử dụng không?” |
| Operational acceptance | Đánh giá khả năng vận hành, hỗ trợ, giám sát và phục hồi. | “Đội vận hành có thể triển khai, theo dõi và xử lý sự cố không?” |
| Validation | Xác nhận sản phẩm phù hợp nhu cầu và bối cảnh sử dụng. | “Chúng ta có đang xây dựng giải pháp phù hợp không?” |

Một acceptance test có thể dùng chính test case tự động của system test nếu tiêu chí và người có thẩm quyền chấp nhận phù hợp. Tuy nhiên, việc đổi nhãn một bộ system test thành UAT không làm nó tự động phản ánh góc nhìn người dùng.

### 2.1. Khi nào acceptance testing có thể bắt đầu?

Có thể bắt đầu ở nhiều thời điểm:

- **Sớm:** xem xét nhu cầu, prototype, quy trình và tiêu chí trước khi code hoàn chỉnh.
- **Theo increment:** nghiệm thu một phần chức năng hoặc một lát cắt quy trình sau mỗi vòng phát triển.
- **Trước phát hành:** thực hiện UAT, kiểm thử quy trình nghiệp vụ và operational acceptance trên build đại diện.
- **Pilot/rollout giới hạn:** đánh giá giải pháp trong môi trường gần thực tế, với phạm vi và điều kiện kiểm soát.
- **Sau triển khai:** xác nhận các tiêu chí vận hành, kết quả sử dụng và nghĩa vụ hỗ trợ trong điều kiện thực tế.

Không phải mọi hình thức acceptance đều có thể thay thế nhau. Prototype có thể xác nhận cách hiểu luồng nhưng không chứng minh giao dịch thật được ghi nhận đúng; UAT trên staging có thể đánh giá nghiệp vụ nhưng chưa chứng minh năng lực vận hành production.

## 3. Các bên liên quan nhìn sản phẩm theo những tiêu chí khác nhau

Một sản phẩm thường có nhiều nhóm sử dụng hoặc chịu ảnh hưởng. Mỗi nhóm có mục tiêu, quyền hạn, rủi ro và bằng chứng riêng.

### 3.1. Các góc nhìn điển hình

| Bên liên quan | Điều họ quan tâm | Ví dụ câu hỏi chấp nhận |
|---|---|---|
| **Khách hàng/chủ sở hữu sản phẩm** | Kết quả bàn giao, phạm vi, giá trị và cam kết. | Hệ thống có cung cấp các chức năng đã đặt hàng và đáp ứng tiêu chí nghiệm thu không? |
| **Người dùng cuối** | Hoàn thành nhiệm vụ, dễ hiểu, hiệu quả và khả năng tiếp cận. | Tôi có thể tìm ghế, thanh toán và nhận vé mà không cần trợ giúp không? |
| **Nghiệp vụ** | Quy trình, chính sách, ngoại lệ và tính chính xác nghiệp vụ. | Giao dịch hoàn tiền, đổi vé và đối soát có tuân theo chính sách không? |
| **Vận hành/SRE/IT** | Triển khai, giám sát, sao lưu, phục hồi, bảo mật vận hành. | Có cảnh báo khi thanh toán bị treo và có hướng dẫn khôi phục không? |
| **Hỗ trợ khách hàng** | Tra cứu, giải thích và xử lý yêu cầu. | Nhân viên có thể tìm đơn theo mã giao dịch và giải thích trạng thái cho khách không? |
| **An ninh/bảo vệ dữ liệu** | Quyền truy cập, dữ liệu cá nhân, nhật ký và ứng phó sự cố. | Người dùng có thể xem dữ liệu của người khác không? Log có làm lộ thông tin nhạy cảm không? |
| **Tài chính/đối soát** | Tiền thu, hoàn tiền, phí, hóa đơn và tính nhất quán. | Tổng tiền trên đơn có khớp giao dịch thanh toán và báo cáo đối soát không? |
| **Pháp chế/tuân thủ** | Nghĩa vụ hợp đồng, quy định và lưu giữ hồ sơ. | Có đủ bằng chứng về sự đồng ý, thông báo và thời hạn lưu trữ theo yêu cầu áp dụng không? |
| **Đối tác tích hợp** | Hợp đồng API, sự kiện, dữ liệu và quy trình phối hợp. | Hệ thống có gửi đúng message, xử lý retry và báo lỗi theo thỏa thuận không? |

Không phải mọi dự án đều cần tất cả vai trò. Nhóm phải xác định bên nào thực sự sử dụng, sở hữu quy trình, chịu rủi ro hoặc có quyền phê duyệt.

### 3.2. Người tham gia và người quyết định không nhất thiết là một

- Người dùng cuối có thể thực hiện nhiệm vụ và cung cấp phản hồi.
- Product owner có thể quản lý tiêu chí và ưu tiên.
- Đại diện nghiệp vụ có thể xác nhận quy trình.
- QA có thể thiết kế test, điều phối và đánh giá bằng chứng.
- Người có thẩm quyền ký nghiệm thu hoặc chấp nhận rủi ro có thể là khách hàng, chủ sản phẩm hoặc người được ủy quyền.

Không nên mặc định một tester có quyền chấp nhận rủi ro kinh doanh. Vai trò, quyền quyết định và quy trình ký nhận phải được thống nhất trước.

## 4. Các dạng kiểm thử chấp nhận thường gặp

Tên gọi phụ thuộc ngành, hợp đồng và tổ chức. Một số dạng phổ biến:

| Dạng | Góc nhìn | Trọng tâm | Ví dụ |
|---|---|---|---|
| **User Acceptance Testing (UAT)** | Người dùng/nghiệp vụ | Nhiệm vụ và quy trình sử dụng. | Nhân viên rạp thực hiện đặt, đổi và hủy vé. |
| **Business Acceptance Testing (BAT)** | Chủ quy trình/đơn vị nghiệp vụ | Quy tắc, kết quả và chính sách nghiệp vụ. | Đối soát doanh thu, áp dụng khuyến mãi, hoàn tiền. |
| **Operational Acceptance Testing (OAT)** | Vận hành/IT/SRE | Khả năng triển khai, giám sát, hỗ trợ và phục hồi. | Thử cảnh báo, backup/restore, rollback và runbook. |
| **Contractual Acceptance** | Khách hàng/nhà cung cấp | Điều khoản và deliverable đã cam kết. | Đối chiếu phạm vi, SLA hoặc hồ sơ bàn giao. |
| **Regulatory/Compliance Acceptance** | Bên tuân thủ/có thẩm quyền | Nghĩa vụ theo quy định áp dụng. | Kiểm tra audit trail, quyền truy cập và hồ sơ theo chính sách. |
| **Alpha testing** | Người dùng/đội nội bộ trong môi trường được kiểm soát | Phản hồi sớm trước khi mở rộng ra bên ngoài. | Nhân viên nội bộ thử bản gần hoàn chỉnh. |
| **Beta testing** | Nhóm người dùng bên ngoài được chọn | Hành vi trong bối cảnh thực tế hơn và phản hồi sử dụng. | Nhóm khách mời thử ứng dụng trước khi phát hành rộng. |

Alpha/beta thường là cách tổ chức thử nghiệm trước phát hành; chúng không thay thế mọi kiểm tra hợp đồng, bảo mật hay vận hành. UAT cũng không mặc định là kiểm thử khả dụng duy nhất.

### 4.1. Phân biệt UAT, BAT và OAT qua cùng một tính năng

Tính năng: khách đặt vé, thanh toán, nhận vé và nhân viên có thể hỗ trợ khi giao dịch bị gián đoạn.

- **UAT:** khách hoặc nhân viên thực hiện nhiệm vụ mua vé; kiểm tra hiểu trạng thái và hoàn thành quy trình.
- **BAT:** nghiệp vụ xác nhận quy tắc giá, giữ ghế, hủy, hoàn tiền và đối soát.
- **OAT:** vận hành xác nhận log, cảnh báo, phân quyền, backup, runbook và khả năng phục hồi.
- **Contractual acceptance:** khách hàng kiểm tra deliverable và điều kiện nghiệm thu đã ký.
- **Compliance acceptance:** người phụ trách tuân thủ xem xét bằng chứng và quy trình theo yêu cầu áp dụng.

Một số test có thể cung cấp bằng chứng cho nhiều dạng, nhưng cần ghi rõ tiêu chí và người chấp nhận cho từng kết luận.

## 5. Từ nhu cầu của stakeholder đến tiêu chí chấp nhận

Không nên bắt đầu bằng danh sách test case chung chung. Hãy xác định **ai cần điều gì, trong bối cảnh nào, kết quả nào được xem là đạt và ai xác nhận**.

### 5.1. Mẫu chuyển đổi

1. Xác định stakeholder và nhiệm vụ/quy trình của họ.
2. Ghi nhu cầu hoặc kết quả mong muốn.
3. Xác định rủi ro nếu nhu cầu không được đáp ứng.
4. Viết acceptance criteria có thể quan sát.
5. Chọn tình huống bình thường, ngoại lệ và giá trị biên.
6. Xác định test data, môi trường và oracle.
7. Chỉ định người tham gia, người quan sát và người ra quyết định.

### 5.2. Ví dụ tiêu chí cho hệ thống đặt vé

| Stakeholder | Nhu cầu | Tiêu chí chấp nhận minh họa | Bằng chứng |
|---|---|---|---|
| Khách mua vé | Biết mình đã giữ hay đã mua ghế. | Trạng thái giữ chỗ và trạng thái thanh toán được hiển thị tách biệt, cùng bước tiếp theo. | Quan sát tác vụ, phản hồi và UI test. |
| Nhân viên quầy | Tìm và hỗ trợ đơn bị treo. | Nhân viên có quyền tra cứu theo mã đơn/giao dịch và thấy trạng thái phù hợp với phân quyền. | Kịch bản hỗ trợ, API/UI, audit log. |
| Nghiệp vụ | Không bán trùng ghế. | Một ghế không có hai lượt giữ còn hiệu lực hoặc hai vé đã phát hành trái quy tắc. | Integration/system test và đối soát dữ liệu. |
| Tài chính | Đối soát tiền. | Số tiền đơn, payment reference và báo cáo giao dịch khớp theo quy tắc đã duyệt. | Báo cáo đối soát và dữ liệu sandbox/đại diện. |
| Vận hành | Phát hiện giao dịch treo. | Cảnh báo được tạo khi trạng thái vượt ngưỡng thời gian đã định; runbook chỉ rõ bước kiểm tra. | Diễn tập sự cố, metric, alert và runbook. |
| An ninh | Bảo vệ dữ liệu khách. | Nhân viên chỉ xem trường dữ liệu phù hợp vai trò; thao tác tra cứu có audit trail. | Role matrix, negative test và audit log. |

Các tiêu chí trong bảng là ví dụ. Ngưỡng thời gian, trường dữ liệu, quyền và quy tắc tài chính phải được chủ sở hữu nghiệp vụ phê duyệt.

### 5.3. Tiêu chí phải có thể đánh giá

Tránh các câu:
- “Giao diện thân thiện.”
- “Thanh toán nhanh.”
- “Hệ thống ổn định.”
- “Nhân viên có thể hỗ trợ tốt.”

Có thể làm rõ thành:
- Người dùng thực hiện nhiệm vụ nào, trên thiết bị nào, có cần trợ giúp không?
- Thời gian phản hồi được đo ở endpoint nào, mức tải nào, percentile nào?
- Sự cố nào phải được phát hiện, trong bao lâu và qua cảnh báo nào?
- Nhân viên có thể thực hiện bước hỗ trợ nào với vai trò nào và bằng chứng audit nào?

Không tự đặt ngưỡng thay cho bên sở hữu yêu cầu. Nếu chưa có quyết định, ghi nhận câu hỏi mở và người cần làm rõ.

## 6. Acceptance testing khác system testing và validation ra sao?

Các hoạt động có thể giao nhau nhưng trả lời những câu hỏi khác nhau.

| Khía cạnh | System testing | Acceptance testing | Validation |
|---|---|---|---|
| Câu hỏi | Hệ thống có đáp ứng yêu cầu hệ thống? | Giải pháp có đáp ứng tiêu chí chấp nhận của bên sử dụng/khách hàng? | Sản phẩm có phù hợp nhu cầu và mục đích sử dụng? |
| Trọng tâm | Hành vi tích hợp và thuộc tính chất lượng. | Điều kiện chấp nhận, quy trình và kết quả của stakeholder. | Giá trị, tính phù hợp và hiệu quả trong bối cảnh. |
| Người tham gia | QA, kỹ thuật và chuyên gia kiểm thử. | Người dùng, nghiệp vụ, khách hàng, vận hành hoặc bên có thẩm quyền. | Người dùng/khách hàng, product, nghiệp vụ và nhóm nghiên cứu. |
| Bằng chứng | Test result, log, metric, trace và defect. | Kết quả UAT/BAT/OAT, biên bản, checklist và ngoại lệ. | Quan sát, phỏng vấn, kết quả nhiệm vụ và dữ liệu sử dụng. |
| Kết luận | Đạt/chưa đạt yêu cầu hệ thống trong phạm vi test. | Được chấp nhận, chấp nhận có điều kiện hoặc chưa chấp nhận theo quy trình. | Giải pháp phù hợp/chưa phù hợp với nhu cầu đã nghiên cứu trong phạm vi bằng chứng. |

**Verification** có thể xuất hiện trong cả system và acceptance testing: các bên đối chiếu hành vi với tiêu chí đã duyệt. **Validation** thường là một mục tiêu quan trọng của acceptance testing, nhưng một buổi UAT chỉ kiểm tra checklist hợp đồng mà không quan sát bối cảnh người dùng có thể chưa cung cấp đủ bằng chứng validation.

## 7. Chuẩn bị kế hoạch UAT/nghiệm thu

Một kế hoạch acceptance testing nên ngắn gọn nhưng trả lời được ai, kiểm tra điều gì, ở đâu, khi nào, bằng cách nào và ai quyết định.

### 7.1. Thành phần kế hoạch

| Thành phần | Nội dung |
|---|---|
| Mục tiêu | Quyết định chấp nhận nào cần hỗ trợ? |
| Phạm vi | Chức năng, quy trình, vai trò, phiên bản và phần loại trừ. |
| Stakeholder | Người dùng đại diện, nghiệp vụ, khách hàng, vận hành, tuân thủ. |
| Tiêu chí | Acceptance criteria, điều khoản, quy tắc và ngưỡng. |
| Kịch bản | Nhiệm vụ, luồng chính, ngoại lệ, quyền và tình huống rủi ro. |
| Môi trường | UAT/staging/pilot, dependency, cấu hình và khác biệt với production. |
| Dữ liệu | Tài khoản, vai trò, fixture, trạng thái, dữ liệu giả lập và cách reset. |
| Lịch và nguồn lực | Phiên thử, người điều phối, người quan sát, hỗ trợ kỹ thuật. |
| Bằng chứng | Test result, ghi chú, ảnh/log đã bảo vệ dữ liệu, biên bản và defect. |
| Quyết định | Người có thẩm quyền, điều kiện pass, ngoại lệ và quy trình ký nhận. |

### 7.2. Entry criteria

Ví dụ điều kiện bắt đầu UAT:
- Build có phiên bản rõ, đã qua các kiểm tra kỹ thuật bắt buộc.
- Test environment và dependency cần thiết sẵn sàng.
- Acceptance criteria đã được nghiệp vụ/chủ sở hữu thống nhất.
- Tài khoản và dữ liệu đại diện đã chuẩn bị.
- Kịch bản và nhiệm vụ được người tham gia hiểu.
- Có cách ghi nhận finding, defect và quyết định.

Không nhất thiết mọi dự án phải chờ tất cả system test hoàn tất mới bắt đầu acceptance. Có thể thử sớm một luồng đủ đại diện, nhưng cần ghi rõ các giới hạn kỹ thuật còn lại.

### 7.3. Exit criteria

Ví dụ:
- Các tiêu chí chấp nhận trọng yếu đã có kết quả hoặc ngoại lệ được phê duyệt.
- Không còn defect blocker chưa có quyết định xử lý.
- Finding được phân loại, có owner và hạn xử lý.
- Người có thẩm quyền đã xem bằng chứng và rủi ro tồn dư.
- Tài liệu bàn giao, hỗ trợ và vận hành cần thiết đã sẵn sàng.
- Kết quả UAT/OAT/BAT được ghi lại và ký nhận theo quy trình.

Exit criteria không đồng nghĩa “mọi test phải pass tuyệt đối”. Có thể có ngoại lệ được chấp nhận, nhưng phải minh bạch về tác động và điều kiện.

## 8. Chọn người tham gia và tổ chức phiên nghiệm thu

### 8.1. Chọn người tham gia phù hợp

Người tham gia nên đại diện cho:
- Vai trò sử dụng thực tế.
- Quy trình và nhiệm vụ chính.
- Mức kinh nghiệm khác nhau nếu liên quan.
- Thiết bị, môi trường và yêu cầu trợ năng phù hợp.
- Người chịu trách nhiệm nghiệp vụ và vận hành.

Không nên chỉ chọn người trong nhóm phát triển vì họ đã quen giao diện, thuật ngữ và cách hệ thống hoạt động. Với usability, nhóm thử nhỏ có thể phát hiện vấn đề định tính; không được suy rộng tỷ lệ thành công của toàn bộ người dùng nếu mẫu không đại diện.

### 8.2. Vai trò trong phiên thử

- **Facilitator/điều phối:** giải thích nhiệm vụ, quản lý thời gian, tránh gợi ý câu trả lời.
- **Participant/người tham gia:** thực hiện tác vụ theo vai trò thực tế.
- **Observer/người quan sát:** ghi lại hành vi, thời điểm, khó khăn và bằng chứng.
- **Subject matter expert:** giải thích quy tắc nghiệp vụ khi cần, không sửa kết quả theo ý chủ quan.
- **Recorder/thư ký:** tổng hợp finding, defect và quyết định.
- **Decision owner:** đánh giá bằng chứng và đưa ra quyết định theo thẩm quyền.

Một người có thể kiêm nhiệm, nhưng cần tránh để người quan sát dẫn dắt người tham gia đến câu trả lời mong muốn.

### 8.3. Cách điều phối một phiên UAT

1. Giới thiệu mục tiêu, phạm vi, dữ liệu và quy tắc an toàn.
2. Xác nhận vai trò và trạng thái ban đầu.
3. Giao nhiệm vụ bằng ngôn ngữ tự nhiên, không đọc sẵn từng thao tác nếu đang đánh giá khả dụng.
4. Quan sát người tham gia thực hiện, ghi bằng chứng và câu hỏi phát sinh.
5. Kiểm tra kết quả theo acceptance criteria và expected result.
6. Ghi finding, phân loại mức độ, liên kết defect nếu có.
7. Hỏi người tham gia về điểm khó hiểu sau khi hoàn thành nhiệm vụ.
8. Tổng hợp kết quả, giới hạn và việc cần làm.
9. Để người có thẩm quyền quyết định chấp nhận hoặc yêu cầu bổ sung.

### 8.4. Tránh dẫn dắt người tham gia

Không hỏi: “Bạn có thấy nút thanh toán ở bên phải không?” khi mục tiêu là kiểm tra khả năng tìm nút.

Nên giao: “Hãy hoàn tất việc mua vé cho suất chiếu này.” Sau đó quan sát:
- Họ tìm nút nào?
- Họ hiểu trạng thái ra sao?
- Họ có tự biết bước tiếp theo?
- Họ có cần trợ giúp không?
- Họ có giải thích đúng kết quả cuối?

Ghi nhận cả hành vi và bối cảnh. Không quy lỗi cho người dùng khi giao diện, quy trình hoặc thông tin chưa rõ.

## 9. Thiết kế kịch bản acceptance test

Một kịch bản acceptance test thường mô tả:
- Vai trò người tham gia.
- Mục tiêu/nhiệm vụ.
- Điều kiện trước và dữ liệu.
- Các tình huống cần thử.
- Kết quả hoặc tiêu chí đánh giá.
- Bằng chứng cần thu.
- Điều kiện dừng và xử lý lỗi.

### 9.1. Ví dụ kịch bản UAT mua vé

~~~gherkin
Feature: Khách mua vé và nhận xác nhận

  Scenario: Khách giữ ghế và thanh toán thành công
    Given khách H1 đã đăng nhập
    And suất chiếu còn ghế A12
    When khách chọn ghế A12 và giữ chỗ
    Then hệ thống hiển thị rõ ghế đang được giữ và thời hạn

    When khách hoàn tất thanh toán hợp lệ
    Then đơn có trạng thái thanh toán thành công
    And vé được phát hành theo quy tắc
    And khách có thể tra cứu vé trong tài khoản

  Scenario: Thanh toán bị gián đoạn
    Given khách H1 đang có một lượt giữ hợp lệ
    When kết nối bị gián đoạn sau khi gửi yêu cầu thanh toán
    Then khách có thể tra cứu trạng thái giao dịch
    And giao diện không khuyến khích thao tác có nguy cơ thu tiền trùng
~~~

Đây là ví dụ minh họa. Mã lỗi, thời hạn, trạng thái và quy tắc thanh toán phải theo đặc tả đã duyệt.

### 9.2. Kịch bản theo từng stakeholder

| Stakeholder | Nhiệm vụ | Tiêu chí đánh giá |
|---|---|---|
| Khách mua vé | Chọn ghế, giữ chỗ, thanh toán và tìm vé. | Hiểu trạng thái, hoàn thành nhiệm vụ, không nhầm lẫn giao dịch. |
| Nhân viên quầy | Tra cứu đơn, hỗ trợ khách khi thanh toán treo. | Tìm đúng giao dịch, chỉ xem dữ liệu được phép, thực hiện đúng quy trình hỗ trợ. |
| Tài chính | Đối soát đơn với payment reference và hoàn tiền. | Số tiền, trạng thái và báo cáo khớp quy tắc. |
| Vận hành | Triển khai bản mới, theo dõi cảnh báo và khôi phục. | Runbook đủ rõ, cảnh báo hoạt động, rollback/restore đã được kiểm tra. |
| An ninh | Kiểm tra quyền và nhật ký. | Không truy cập trái phép; audit trail đủ để điều tra. |

Không nên ép mọi stakeholder chạy cùng một kịch bản. Một khách mua vé không thể thay thế chuyên viên tài chính xác nhận đối soát; một kỹ sư vận hành không thể đại diện mọi người dùng về tính dễ hiểu.

## 10. Chuẩn bị dữ liệu và môi trường nghiệm thu

### 10.1. Dữ liệu

Chuẩn bị dữ liệu phù hợp vai trò và tình huống:
- Tài khoản khách, nhân viên quầy, quản lý, tài chính và vận hành.
- Suất chiếu có ghế trống, ghế đã giữ, ghế đã bán và ghế hết hạn.
- Đơn thanh toán thành công, thất bại, đang chờ và cần đối soát.
- Mã khuyến mãi hợp lệ, hết hạn và không đủ điều kiện.
- Dữ liệu lịch sử và giao dịch đại diện cho báo cáo.
- Dữ liệu giả lập cho timeout, retry và callback lặp.

Ưu tiên dữ liệu tổng hợp hoặc đã được bảo vệ phù hợp chính sách. Không dùng dữ liệu cá nhân/thẻ thật trong môi trường UAT nếu không có căn cứ và kiểm soát được phê duyệt.

### 10.2. Môi trường

Ghi rõ:
- Build/version, cấu hình và feature flags.
- Phiên bản database/schema và trạng thái migration.
- Payment sandbox, email/SMS provider, queue và các dịch vụ ngoài.
- Tài khoản/role và quyền truy cập.
- Khác biệt với production về tải, dữ liệu, network, bảo mật và cấu hình.
- Cách reset dữ liệu và phục hồi môi trường.

Môi trường UAT không nhất thiết giống production hoàn toàn, nhưng khác biệt có thể ảnh hưởng kết luận phải được nêu. Ví dụ sandbox có thể mô phỏng thanh toán thành công nhưng không mô phỏng đầy đủ cơ chế đối soát hoặc độ trễ của đối tác thật.

### 10.3. Smoke test trước phiên

Trước khi mời stakeholder:
- Đăng nhập được bằng tài khoản thử.
- Dữ liệu trạng thái đúng.
- Luồng chính chạy được ở mức tối thiểu.
- Tích hợp cần thiết sẵn sàng hoặc có phương án mô phỏng đã thống nhất.
- Log và cách ghi nhận bằng chứng hoạt động.
- Có người hỗ trợ nếu phiên bị chặn.

Nếu môi trường hỏng, nên dừng hoặc chuyển phiên thay vì ghi nhận thất bại của người dùng như failure của sản phẩm.

## 11. Đánh giá kết quả: pass, fail, blocked và finding

Acceptance testing cũng cần trạng thái kết quả rõ ràng.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Pass** | Tiêu chí đã kiểm tra và bằng chứng đáp ứng expected result. | Khách hoàn thành nhiệm vụ, đơn và vé nhất quán. |
| **Fail** | Actual không đáp ứng tiêu chí. | Đơn thanh toán thành công nhưng không có vé. |
| **Blocked** | Không thể kết luận do môi trường, dữ liệu hoặc dependency. | Payment sandbox ngừng hoạt động. |
| **Not run** | Chưa thực hiện. | Kịch bản hoàn tiền chưa đến lượt. |
| **Finding/Observation** | Phát hiện hoặc phản hồi cần phân tích; có thể chưa phải defect. | Người dùng không hiểu nhãn “Đang giữ chỗ”. |
| **Accepted exception** | Ngoại lệ/rủi ro được người có thẩm quyền chấp nhận trong điều kiện xác định. | Một báo cáo ít dùng chưa hoàn thiện nhưng có quy trình thay thế đã phê duyệt. |

Một usability finding không phải lúc nào cũng là defect kỹ thuật. Tuy nhiên, nó có thể chỉ ra tiêu chí chưa phù hợp hoặc yêu cầu cần điều chỉnh. Ngược lại, một test kỹ thuật fail có thể là blocker nghiệm thu ngay cả khi người tham gia không nhìn thấy lỗi trong demo.

### 11.1. Phân biệt severity và priority

- **Severity:** hậu quả nếu vấn đề xảy ra.
- **Priority:** mức cần xử lý sớm trong bối cảnh dự án.
- **Acceptance impact:** tiêu chí/nghĩa vụ nào bị ảnh hưởng và người nào cần quyết định.

Ví dụ, lỗi không thể tra cứu giao dịch sau timeout có thể có severity cao vì rủi ro thu tiền trùng hoặc hỗ trợ sai; priority cao trước release. Một lỗi bố cục ít dùng có thể severity thấp nhưng priority tăng nếu ảnh hưởng người dùng cần trợ năng hoặc vi phạm tiêu chí hợp đồng.

### 11.2. Ghi finding đủ để xử lý

Một finding nên có:
- ID, thời điểm, build và môi trường.
- Stakeholder/role và nhiệm vụ.
- Tiêu chí hoặc mục tiêu liên quan.
- Điều kiện trước và bước tái hiện (nếu có).
- Expected và actual hoặc hành vi quan sát.
- Bằng chứng: log, ảnh, trace, ghi chú hoặc kết quả đo đã bảo vệ dữ liệu.
- Tác động và mức độ.
- Phân loại: defect, yêu cầu chưa rõ, usability finding, change request, môi trường hay ngoại lệ.
- Owner, hành động và thời điểm đánh giá lại.

## 12. Từ kết quả UAT đến quyết định chấp nhận

Kết thúc phiên thử không tự động đồng nghĩa sản phẩm được chấp nhận. Cần tổng hợp kết quả và trình cho người có thẩm quyền.

### 12.1. Các dạng quyết định thường gặp

| Quyết định | Khi nào phù hợp | Điều kiện cần ghi |
|---|---|---|
| **Accepted** | Tiêu chí trọng yếu đạt và bằng chứng đủ trong phạm vi. | Phạm vi, build, tiêu chí và người phê duyệt. |
| **Accepted with conditions** | Có ngoại lệ/rủi ro được chấp nhận có kiểm soát. | Ngoại lệ, tác động, biện pháp giảm thiểu, owner và hạn xử lý. |
| **Rejected / Not accepted** | Tiêu chí trọng yếu chưa đạt hoặc rủi ro không được chấp nhận. | Finding/defect, bằng chứng, điều kiện cần đạt lại. |
| **Deferred / Pending** | Chưa đủ bằng chứng do blocked, thiếu stakeholder hoặc môi trường. | Việc cần bổ sung, owner, thời điểm đánh giá lại. |
| **Limited rollout / Pilot** | Chỉ một phạm vi người dùng/chức năng có thể triển khai có kiểm soát. | Phạm vi, giới hạn, metric, stop condition và rollback. |

Không được diễn giải “accepted with conditions” thành “mọi tiêu chí đều pass”. Điều kiện và ngoại lệ phải được giữ lại trong hồ sơ.

### 12.2. Quyết định phải dựa trên bằng chứng và thẩm quyền

Người quyết định cần biết:
- Tiêu chí nào đã đạt/chưa đạt.
- Test nào pass/fail/blocked/not run.
- Defect nào còn mở và tác động.
- Phạm vi người dùng, môi trường và dữ liệu đã thử.
- Rủi ro tồn dư và biện pháp giảm thiểu.
- Nghĩa vụ hợp đồng/quy định liên quan.
- Kế hoạch giám sát, hỗ trợ và rollback.

QA cung cấp đánh giá và khuyến nghị. Product owner, khách hàng hoặc người có thẩm quyền chịu trách nhiệm chấp nhận rủi ro theo cơ chế của tổ chức. Không nên để người thực thi test tự phê duyệt ngoại lệ vượt thẩm quyền.

## 13. Mẫu biên bản acceptance testing

Có thể dùng mẫu ngắn sau và điều chỉnh theo quy trình của tổ chức.

~~~text
ACCEPTANCE TEST RECORD

1. THÔNG TIN
- Sản phẩm/tính năng:
- Build/version:
- Môi trường:
- Ngày/phiên thử:
- Phạm vi và phần loại trừ:

2. STAKEHOLDER
- Người dùng/nghiệp vụ tham gia:
- Vai trò:
- Người quan sát/điều phối:
- Người có thẩm quyền quyết định:

3. CĂN CỨ VÀ TIÊU CHÍ
- Requirement/acceptance criteria:
- Hợp đồng/chính sách/quy định áp dụng:
- Mục tiêu nhiệm vụ:
- Điều kiện pass/exit:

4. KẾT QUẢ
- Pass:
- Fail:
- Blocked:
- Not run:
- Finding/observation:
- Defect/change request liên quan:

5. GIỚI HẠN VÀ RỦI RO
- Dữ liệu và môi trường:
- Khác biệt với production:
- Kịch bản chưa kiểm tra:
- Rủi ro tồn dư:
- Biện pháp giảm thiểu:

6. QUYẾT ĐỊNH
- Accepted / Accepted with conditions / Rejected / Pending / Pilot:
- Điều kiện/ngoại lệ:
- Owner và thời hạn:
- Kế hoạch giám sát/rollback:
- Người phê duyệt và thời điểm:
~~~

Biên bản phải phản ánh đúng bằng chứng đã thu. Không điền “pass” cho kịch bản chưa chạy hoặc “đã xác nhận” khi người có thẩm quyền chưa đưa ra quyết định.

## 14. Ví dụ tổng hợp: nghiệm thu hệ thống đặt vé

### 14.1. Kịch bản và bằng chứng

| Stakeholder | Kịch bản | Kết quả minh họa | Nhận xét |
|---|---|---|---|
| Khách mua vé | Chọn ghế, giữ và thanh toán | Pass | Khách hoàn thành, đơn và vé nhất quán. |
| Khách mua vé | Mất mạng sau khi gửi thanh toán | Fail | UI không cho biết giao dịch đang xử lý hay thất bại. |
| Nhân viên quầy | Tra cứu đơn theo mã giao dịch | Pass | Có thể tìm và giải thích trạng thái theo role. |
| Tài chính | Đối soát đơn với payment reference | Blocked | Báo cáo sandbox chưa có dữ liệu callback lặp. |
| Vận hành | Diễn tập cảnh báo giao dịch treo | Pass | Alert được tạo theo ngưỡng thử; runbook có hướng dẫn. |
| An ninh | Nhân viên xem đơn ngoài phạm vi quyền | Fail | API trả dữ liệu không thuộc role được cấp. |

Số liệu là ví dụ. Hai failure ảnh hưởng trực tiếp tới khả năng xử lý giao dịch và bảo vệ dữ liệu; một phần đối soát còn blocked.

### 14.2. Đánh giá

- Luồng mua vé bình thường đã có bằng chứng đạt.
- Luồng mất kết nối chưa đáp ứng nhu cầu biết trạng thái và có nguy cơ thao tác lại không an toàn.
- Kiểm soát quyền truy cập chưa đạt.
- Đối soát callback lặp chưa có bằng chứng do môi trường bị chặn.
- OAT về cảnh báo và runbook đạt trong điều kiện thử, nhưng cần nêu giới hạn với production.

### 14.3. Khuyến nghị

Với ví dụ này, nhóm chưa nên khuyến nghị phát hành rộng. Hành động cần ưu tiên:
1. Sửa và retest quyền truy cập đơn.
2. Cải thiện khả năng truy vấn trạng thái sau timeout, xác minh không thu tiền trùng và thử lại với người dùng.
3. Khôi phục môi trường đối soát hoặc dùng phương án test đại diện được phê duyệt.
4. Chạy regression các luồng đặt, hủy, thanh toán và tra cứu bị ảnh hưởng.
5. Trình lại bằng chứng cho người có thẩm quyền; nếu xem xét pilot, phải giới hạn phạm vi và có điều kiện dừng rõ.

### 14.4. Cách diễn đạt kết luận

> “Phiên acceptance đã xác nhận luồng mua vé bình thường và một số hoạt động hỗ trợ/vận hành trong phạm vi thử. Tuy nhiên, kịch bản mất phản hồi sau thanh toán và kiểm soát quyền tra cứu chưa đạt; đối soát callback lặp bị blocked. Nhóm đề nghị chưa chấp nhận phát hành rộng cho tới khi các vấn đề ưu tiên cao được xử lý, retest/regression hoàn tất và stakeholder xem xét lại bằng chứng. Các kết quả hiện tại chỉ áp dụng cho build, dữ liệu và môi trường đã ghi trong biên bản.”

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ tổ chức demo rồi gọi là UAT | Không có nhiệm vụ, tiêu chí và bằng chứng rõ. | Lập kịch bản acceptance và ghi kết quả theo tiêu chí. |
| Chỉ mời người trong nhóm phát triển | Góc nhìn bị thiên lệch vì họ đã quen sản phẩm. | Chọn stakeholder đại diện cho vai trò và bối cảnh thực tế. |
| Chỉ kiểm tra happy path | Bỏ sót ngoại lệ, quyền, timeout và quy trình hỗ trợ. | Chọn kịch bản theo nhu cầu và rủi ro. |
| Để QA tự ký chấp nhận mọi rủi ro | Vượt thẩm quyền và thiếu trách nhiệm nghiệp vụ. | Xác định decision owner và quyền phê duyệt trước. |
| Coi UAT pass là toàn bộ sản phẩm an toàn | Có thể bỏ sót bảo mật, hiệu năng, tích hợp và vận hành. | Kết hợp system, security, performance, OAT và các bằng chứng cần thiết. |
| Coi mọi phản hồi người dùng là defect | Biến sở thích thành bug mà không phân tích yêu cầu. | Phân loại defect, usability finding, change request và nhu cầu chưa rõ. |
| Dẫn dắt người tham gia | Kết quả thử không phản ánh hành vi tự nhiên. | Giao nhiệm vụ trung lập, quan sát trước khi giải thích. |
| Không ghi môi trường và dữ liệu | Không thể tái hiện hoặc đánh giá giới hạn. | Lưu build, môi trường, role, fixture và dependency. |
| Coi accepted with conditions là pass toàn bộ | Ngoại lệ và rủi ro bị che khuất. | Ghi điều kiện, owner, thời hạn và biện pháp giảm thiểu. |
| Mẫu thử nhỏ được suy rộng cho mọi người dùng | Kết luận không có cơ sở thống kê. | Nêu giới hạn mẫu và chọn phương pháp đánh giá phù hợp mục tiêu. |

## 16. Bài tập thực hành

### Tình huống

Một bệnh viện triển khai hệ thống đặt lịch khám. Các nhóm liên quan gồm bệnh nhân, lễ tân, bác sĩ, bộ phận vận hành và quản lý dữ liệu.

Trong buổi UAT:
- Bệnh nhân đặt lịch thành công nhưng không biết lịch đang chờ xác nhận.
- Lễ tân tìm được lịch theo mã bệnh nhân.
- Bác sĩ không thấy danh sách lịch đã được xác nhận sau khi đồng bộ.
- Vận hành chưa thử phục hồi backup.
- Một số tài khoản thử có quyền xem thông tin không thuộc khoa phụ trách.

**Yêu cầu:**

1. Xác định góc nhìn và nhu cầu của ít nhất bốn stakeholder.
2. Viết tiêu chí chấp nhận cho trạng thái chờ xác nhận, đồng bộ lịch bác sĩ và quyền dữ liệu.
3. Phân loại kết quả pass/fail/blocked/finding.
4. Đề xuất hành động trước khi nghiệm thu.
5. Nêu ai có quyền chấp nhận rủi ro còn lại và bằng chứng họ cần xem.

### Gợi ý lời giải

| Stakeholder | Nhu cầu/tiêu chí |
|---|---|
| Bệnh nhân | Thấy rõ lịch đang chờ hay đã xác nhận; có bước tiếp theo và cách tra cứu. |
| Lễ tân | Tra cứu lịch theo quyền được cấp và hỗ trợ bệnh nhân. |
| Bác sĩ | Danh sách lịch đã xác nhận đồng bộ đúng và đủ trong phạm vi phụ trách. |
| Vận hành | Có thể backup/restore và giám sát lỗi đồng bộ. |
| Quản lý dữ liệu/an ninh | Người dùng chỉ xem dữ liệu thuộc phạm vi quyền. |

Phân loại:
- Bệnh nhân không hiểu trạng thái: validation finding, có thể dẫn đến cập nhật acceptance criteria.
- Lễ tân tra cứu được: pass trong phạm vi role và dữ liệu đã thử.
- Bác sĩ không thấy lịch đã xác nhận: fail nếu vi phạm tiêu chí đồng bộ.
- Backup/restore chưa thử: not run, hoặc blocked nếu có trở ngại cụ thể.
- Tài khoản xem dữ liệu ngoài khoa: fail về phân quyền, cần xử lý ưu tiên cao.

Trước nghiệm thu, cần sửa trạng thái và đồng bộ lịch, khắc phục phân quyền, chạy lại các test liên quan và diễn tập phục hồi. Người có thẩm quyền của bệnh viện/chủ sở hữu nghiệp vụ và an ninh cần xem bằng chứng, rủi ro dữ liệu và điều kiện vận hành trước khi chấp nhận.

## 17. Checklist cho kiểm thử chấp nhận

### Stakeholder và mục tiêu
- [ ] Đã xác định ai sử dụng, ai sở hữu quy trình và ai chịu rủi ro?
- [ ] Mỗi bên có mục tiêu/nhiệm vụ và tiêu chí phù hợp?
- [ ] Người tham gia đại diện cho vai trò và bối cảnh cần đánh giá?
- [ ] Người quyết định và phạm vi thẩm quyền đã rõ?

### Tiêu chí và chuẩn bị
- [ ] Acceptance criteria có thể quan sát, đo hoặc đối soát?
- [ ] Kịch bản có luồng bình thường, ngoại lệ và rủi ro cao?
- [ ] Dữ liệu, tài khoản, role và môi trường đã sẵn sàng?
- [ ] Khác biệt với production và giới hạn thử nghiệm được ghi?
- [ ] Có facilitator, observer và cách ghi nhận bằng chứng?

### Thực hiện và kết luận
- [ ] Người tham gia được giao nhiệm vụ trung lập, không bị dẫn dắt?
- [ ] Pass/fail/blocked/not run và finding được phân biệt?
- [ ] Defect, usability finding và change request được phân loại?
- [ ] Rủi ro tồn dư, ngoại lệ và biện pháp giảm thiểu được ghi?
- [ ] Quyết định chấp nhận có người phê duyệt và căn cứ rõ?
- [ ] Điều kiện sau nghiệm thu, giám sát và rollback được xác định?

## 18. Ghi nhớ

**Kiểm thử chấp nhận đánh giá giải pháp từ góc nhìn của những bên sẽ sử dụng, vận hành, sở hữu hoặc chịu trách nhiệm với nó.** Không có một góc nhìn duy nhất đại diện cho mọi nhu cầu: khách hàng quan tâm cam kết, người dùng quan tâm nhiệm vụ, nghiệp vụ quan tâm quy trình, vận hành quan tâm khả năng hỗ trợ, tài chính quan tâm đối soát và an ninh quan tâm quyền/dữ liệu.

Một acceptance test có giá trị khi tiêu chí rõ, người tham gia phù hợp, dữ liệu và môi trường đại diện, bằng chứng được ghi lại và người có thẩm quyền đưa ra quyết định minh bạch. UAT pass không thay thế toàn bộ system/security/performance testing; một demo thành công cũng không thay thế nghiệm thu có căn cứ.

Trước khi chấp nhận sản phẩm, hãy hỏi: **“Ai đang chấp nhận, họ chấp nhận điều gì, dựa trên tiêu chí và bằng chứng nào, còn rủi ro nào chưa được xử lý và ai có quyền quyết định?”**
