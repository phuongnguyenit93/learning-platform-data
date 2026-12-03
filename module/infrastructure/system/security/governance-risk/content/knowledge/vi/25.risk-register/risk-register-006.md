# Liên kết risk với control

## 1. Vì sao cần liên kết risk với control?

**Risk register (sổ đăng ký rủi ro)** ghi nhận các kịch bản rủi ro, mức đánh giá, người chịu trách nhiệm, quyết định xử lý và trạng thái theo dõi. **Control (biện pháp kiểm soát)** là chính sách, quy trình, cấu hình kỹ thuật hoặc hoạt động được thiết kế để ngăn ngừa sự kiện, phát hiện dấu hiệu, hạn chế hậu quả hoặc hỗ trợ khôi phục.

Liên kết risk với control là việc ghi nhận rõ biện pháp nào đang tác động đến rủi ro nào, tác động ở bước nào của kịch bản, ai sở hữu biện pháp, trạng thái triển khai ra sao và bằng chứng nào chứng minh biện pháp hoạt động. Liên kết này giúp tổ chức trả lời những câu hỏi quan trọng: rủi ro đang được kiểm soát bằng gì, còn thiếu biện pháp nào, kiểm soát có thực sự hiệu quả không và mức rủi ro còn lại được xác định trên cơ sở nào.

Ví dụ, rủi ro “tài khoản nhân viên bị chiếm quyền dẫn đến lộ hồ sơ khách hàng” có thể liên kết với nhiều kiểm soát: MFA giảm khả năng đăng nhập trái phép; quản lý quyền tối thiểu giới hạn phạm vi dữ liệu; cảnh báo đăng nhập bất thường hỗ trợ phát hiện; quy trình ứng phó và thu hồi phiên giúp hạn chế hậu quả. Một kiểm soát cũng có thể hỗ trợ nhiều rủi ro. MFA có thể liên quan đến rủi ro chiếm quyền tài khoản nhân viên, tài khoản quản trị và tài khoản nhà cung cấp.

Trong module **SECURITY_GOVERNANCE_RISK**, liên kết risk với control tạo cầu nối giữa đánh giá rủi ro, kế hoạch treatment, vận hành kiểm soát và theo dõi rủi ro còn lại. Hồ sơ cần giúp người quản lý hiểu căn cứ của quyết định, người triển khai biết trách nhiệm và người kiểm toán có thể truy vết từ kịch bản đến kiểm soát và bằng chứng.

## 2. Phân biệt risk, control và control objective

Ba khái niệm này có quan hệ với nhau nhưng không thể thay thế nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk | Tình huống không chắc chắn có thể ảnh hưởng đến mục tiêu | Kẻ tấn công chiếm tài khoản nhân viên và tải dữ liệu khách hàng |
| Control objective | Kết quả mà tổ chức muốn đạt để quản lý rủi ro | Chỉ người được phép mới truy cập dữ liệu khách hàng |
| Control | Biện pháp cụ thể được thiết kế để đạt mục tiêu kiểm soát | MFA, rà soát quyền, phê duyệt truy cập và giám sát log |

Một câu như “bảo vệ dữ liệu khách hàng” thường là mục tiêu hoặc yêu cầu chung, chưa mô tả một kiểm soát đủ cụ thể. Để ghi vào danh mục control, cần làm rõ hoạt động nào được thực hiện, ai thực hiện, tần suất, phạm vi, điều kiện kích hoạt và bằng chứng đầu ra.

Ví dụ, control có thể được mô tả như sau: “Nhóm quản trị danh tính rà soát quyền truy cập vào kho dữ liệu khách hàng mỗi quý; các quyền không còn nhu cầu được thu hồi trong thời hạn quy định; kết quả rà soát và phê duyệt ngoại lệ được lưu trong hệ thống quản lý truy cập.” Mô tả này cụ thể hơn “rà soát quyền định kỳ” vì đã nêu chủ thể, đối tượng, tần suất, hành động và bằng chứng.

## 3. Mô hình quan hệ giữa risk và control

Trong thực tế, quan hệ thường là **nhiều – nhiều (many-to-many)**:

- Một risk có thể cần nhiều control để xử lý các nguyên nhân, đường dẫn và hậu quả khác nhau.
- Một control có thể góp phần giảm nhiều risk có cùng cơ chế hoặc dùng chung tài sản.
- Một control có thể chỉ tác động đến một phần của kịch bản, không bao phủ toàn bộ rủi ro.
- Một risk có thể còn khoảng trống kiểm soát dù đã được liên kết với nhiều control.

Vì vậy, không nên chỉ ghi một trường văn bản như `controls: MFA, logging, backup` rồi coi như đã chứng minh rủi ro được kiểm soát. Cần có danh mục control riêng và bản ghi quan hệ giữa từng risk và control, trong đó nêu rõ mục đích liên kết, phạm vi bao phủ, trạng thái và đánh giá hiệu lực.

### 3.1. Liên kết theo nguyên nhân, sự kiện và hậu quả

Một cách hữu ích là đặt control vào đúng vị trí trong kịch bản rủi ro:

| Vị trí trong kịch bản | Vai trò của control | Ví dụ |
|---|---|---|
| Nguyên nhân hoặc điều kiện thuận lợi | Giảm khả năng hình thành tình huống | Vá lỗi, cấu hình an toàn, đào tạo chống lừa đảo |
| Trước sự kiện | Ngăn hành động gây hại xảy ra | MFA, quyền tối thiểu, phân đoạn mạng, phê duyệt giao dịch |
| Trong hoặc sau sự kiện | Phát hiện và hạn chế thời gian hoạt động | SIEM, cảnh báo hành vi bất thường, giám sát truy cập |
| Hậu quả | Hạn chế thiệt hại và hỗ trợ khôi phục | Cô lập hệ thống, sao lưu, kế hoạch khôi phục, thông báo sự cố |

Ví dụ với kịch bản email lừa đảo dẫn đến lộ dữ liệu:

1. Bộ lọc email và đào tạo người dùng tác động đến khả năng email độc hại đến được người dùng hoặc được tương tác.
2. MFA làm giảm khả năng thông tin đăng nhập bị lộ dẫn đến đăng nhập thành công.
3. Quyền tối thiểu giới hạn số hồ sơ mà tài khoản bị chiếm có thể truy cập.
4. Cảnh báo tải dữ liệu bất thường hỗ trợ phát hiện sớm.
5. Quy trình ứng phó giúp khóa tài khoản, thu hồi phiên, điều tra và xử lý hậu quả.

Các biện pháp bổ trợ nhau. Không nên kết luận chỉ cần một control là đủ nếu kịch bản còn những đường dẫn khác có thể dẫn đến cùng hậu quả.

### 3.2. Sơ đồ quan hệ

```mermaid
flowchart LR
    R[Risk: Chiếm quyền tài khoản và lộ dữ liệu] --> C1[Preventive: MFA và lọc email]
    R --> C2[Preventive: Quyền tối thiểu]
    R --> C3[Detective: Cảnh báo truy cập bất thường]
    R --> C4[Corrective: Thu hồi phiên và ứng phó]
    C1 --> E1[Bằng chứng xác thực và cấu hình]
    C2 --> E2[Ma trận quyền và biên bản rà soát]
    C3 --> E3[Log và hồ sơ cảnh báo]
    C4 --> E4[Biên bản diễn tập và xử lý sự cố]
    E1 --> A[Đánh giá thiết kế, triển khai và hiệu lực]
    E2 --> A
    E3 --> A
    E4 --> A
    A --> RR[Đánh giá lại risk và residual risk]
```

Sơ đồ thể hiện quan hệ quản trị. Bằng chứng cần được kiểm tra về phạm vi, thời điểm và tính xác thực; việc có một liên kết hoặc tên tài liệu không tự chứng minh control đã hoạt động.

## 4. Phân loại control để liên kết đúng

Có nhiều cách phân loại control. Tổ chức nên chọn một hệ thống nhất quán, đủ đơn giản để người dùng áp dụng và đủ chi tiết để phân tích mức bao phủ.

### 4.1. Theo chức năng

| Loại control | Mục đích | Ví dụ |
|---|---|---|
| Preventive – Phòng ngừa | Ngăn nguyên nhân hoặc hành động gây hại | MFA, phân quyền, hardening, phê duyệt thay đổi |
| Detective – Phát hiện | Nhận biết sự kiện hoặc dấu hiệu bất thường | SIEM, IDS, rà soát log, cảnh báo DLP |
| Corrective – Khắc phục | Sửa điều kiện hoặc xử lý sai lệch đã phát hiện | Thu hồi quyền, vá lỗi, sửa cấu hình sai |
| Recovery – Khôi phục | Đưa hoạt động về trạng thái chấp nhận được | Khôi phục bản sao lưu, chuyển đổi dự phòng, kế hoạch liên tục kinh doanh |
| Deterrent – Răn đe | Làm giảm động cơ hoặc ý định vi phạm | Quy định xử lý vi phạm, giám sát có thông báo, cam kết trách nhiệm |
| Compensating – Bù trừ | Thay thế tạm thời hoặc bổ sung khi control chính chưa thể triển khai | Giám sát thủ công tăng cường trong thời gian chờ tích hợp MFA |

Một control có thể có nhiều chức năng tùy cách triển khai. Ví dụ, ghi log chủ yếu hỗ trợ phát hiện và điều tra; nếu log không được giám sát hoặc không có quy trình xử lý, khả năng phát hiện thực tế có thể hạn chế.

### 4.2. Theo cách thực hiện

- **Administrative:** chính sách, quy trình, phân công trách nhiệm, đào tạo và phê duyệt.
- **Technical:** cấu hình hệ thống, phần mềm, thiết bị bảo mật, mã hóa, xác thực và giám sát tự động.
- **Physical:** khóa cửa, kiểm soát ra vào, camera, bảo vệ thiết bị và khu vực.

Việc phân loại này giúp nhận diện các phụ thuộc. Một control kỹ thuật có thể cần quy trình quản lý thay đổi; một quy trình hành chính có thể cần hệ thống lưu dấu vết để chứng minh đã thực hiện.

## 5. Thiết kế danh mục control

Danh mục control (control library hoặc control inventory) là nguồn mô tả chuẩn về các biện pháp kiểm soát đang có hoặc dự kiến có. Mỗi control cần một mã định danh ổn định để có thể tham chiếu từ nhiều risk, kế hoạch treatment và bằng chứng.

Các trường thường dùng:

| Trường | Nội dung |
|---|---|
| Control ID | Mã duy nhất, không đổi khi chỉ sửa tên hoặc mô tả |
| Tên control | Tên ngắn, dễ hiểu và phản ánh hành động |
| Mục tiêu kiểm soát | Kết quả cần đạt |
| Mô tả hoạt động | Ai làm gì, với đối tượng nào, khi nào và bằng cách nào |
| Loại và chức năng | Administrative/Technical/Physical; Preventive/Detective/Corrective/Recovery |
| Phạm vi | Hệ thống, dữ liệu, đơn vị, môi trường hoặc nhà cung cấp được bao phủ |
| Control owner | Người hoặc vai trò chịu trách nhiệm thiết kế và vận hành |
| Tần suất | Liên tục, theo sự kiện, hằng ngày, hằng tháng, hằng quý hoặc theo lịch khác |
| Trạng thái | Planned, implemented, operating, suspended hoặc retired theo quy ước nội bộ |
| Bằng chứng | Nguồn, loại tài liệu, log, báo cáo hoặc kết quả kiểm tra |
| Phụ thuộc | Hệ thống, quy trình, nhân sự hoặc nhà cung cấp cần thiết để control hoạt động |
| Ngày rà soát | Thời điểm đánh giá lại mô tả và hiệu lực |

### 5.1. Viết mô tả control có thể kiểm chứng

Mô tả control nên đủ cụ thể để người khác xác định được hoạt động có thực sự diễn ra hay không. Có thể sử dụng cấu trúc:

> **[Vai trò chịu trách nhiệm]** thực hiện **[hoạt động kiểm soát]** đối với **[tài sản/phạm vi]** theo **[tần suất hoặc điều kiện kích hoạt]**, sử dụng **[công cụ/quy trình]**; kết quả được **[rà soát/phê duyệt]** và lưu tại **[nguồn bằng chứng]**.

Ví dụ: “Nhóm quản trị danh tính rà soát các tài khoản đặc quyền trên hệ thống production mỗi tháng, đối chiếu với danh sách nhân sự và yêu cầu công việc; chủ sở hữu hệ thống phê duyệt quyền cần giữ lại; quyền không còn hợp lệ được thu hồi và lưu bằng chứng trong hệ thống quản lý truy cập.”

Tránh các mô tả quá chung như “đảm bảo an toàn”, “kiểm tra thường xuyên” hoặc “có giám sát”. Những cụm từ này không chỉ ra hoạt động, tần suất, phạm vi hay bằng chứng.

### 5.2. Mã định danh và quản lý phiên bản

Mã control nên ổn định, duy nhất và không phụ thuộc vào tên hiển thị. Khi mô tả thay đổi đáng kể, cần lưu lịch sử phiên bản, ngày hiệu lực, người phê duyệt và risk liên quan. Nếu control bị thay thế hoặc ngừng sử dụng, đánh dấu trạng thái phù hợp và giữ quan hệ lịch sử để các đánh giá trước đây vẫn truy vết được.

## 6. Tạo bản ghi liên kết risk-control

Vì quan hệ giữa risk và control là nhiều – nhiều, có thể tạo một bảng liên kết riêng. Mỗi dòng đại diện cho một quan hệ giữa một risk và một control trong một phạm vi cụ thể.

Các trường quan trọng gồm:

- `risk_id` và `control_id`: xác định hai đối tượng được liên kết.
- `relationship_purpose`: lý do liên kết, ví dụ giảm khả năng, giảm tác động hoặc tăng phát hiện.
- `scenario_step`: bước trong kịch bản mà control tác động.
- `coverage`: phần tài sản, hệ thống, người dùng hoặc quy trình được bao phủ.
- `implementation_status`: trạng thái triển khai thực tế của control trong phạm vi này.
- `design_assessment`: đánh giá thiết kế có phù hợp với rủi ro hay không.
- `operating_effectiveness`: đánh giá hoạt động có đúng và ổn định hay không.
- `evidence_refs`: tham chiếu bằng chứng cụ thể.
- `limitations`: ngoại lệ, khoảng trống và giới hạn còn tồn tại.
- `control_owner` và `last_assessed`: người chịu trách nhiệm và ngày đánh giá.

Không nên dùng một trạng thái duy nhất để thay thế mọi thông tin. “Implemented” chỉ cho biết đã triển khai theo một định nghĩa nhất định; nó không tự nói lên phạm vi đầy đủ hay hiệu lực. Cần phân biệt trạng thái triển khai, đánh giá thiết kế, đánh giá vận hành và chất lượng bằng chứng.

## 7. Đánh giá mức độ bao phủ của control

Liên kết chỉ có giá trị khi control thực sự bao phủ phần rủi ro mà nó được gán. Có thể đánh giá coverage theo các chiều sau:

1. **Tài sản:** control áp dụng cho tất cả tài sản trong phạm vi hay chỉ một phần?
2. **Người dùng và danh tính:** tài khoản nhân viên, nhà cung cấp, dịch vụ và tài khoản khẩn cấp có được bao phủ không?
3. **Môi trường:** production, development, cloud, on-premises và thiết bị đầu cuối có cùng phạm vi không?
4. **Thời gian:** control hoạt động liên tục hay chỉ trong giờ làm việc hoặc một số kỳ kiểm tra?
5. **Loại dữ liệu và giao dịch:** dữ liệu nhạy cảm hoặc hoạt động trọng yếu có được bảo vệ đúng mức không?
6. **Ngoại lệ:** có tài khoản, hệ thống hoặc quy trình nào được miễn trừ không; ai phê duyệt và khi nào hết hạn?

Ví dụ, MFA được triển khai cho nhân viên văn phòng nhưng chưa áp dụng cho tài khoản dịch vụ và tài khoản nhà cung cấp. Nếu risk scenario bao gồm cả ba loại danh tính, control chỉ bao phủ một phần. Risk register cần ghi rõ khoảng trống thay vì đánh dấu control là “bao phủ toàn bộ”.

### 7.1. Mức bao phủ minh họa

| Mức | Mô tả |
|---|---|
| Toàn phần | Control bao phủ toàn bộ phạm vi đã xác định, ngoại lệ được xử lý theo quy định và có bằng chứng |
| Một phần | Chỉ một số tài sản, người dùng, môi trường hoặc thời gian được bao phủ |
| Chưa có | Chưa triển khai control phù hợp cho phần rủi ro đang xét |
| Chưa xác minh | Chưa đủ thông tin để xác nhận phạm vi hoặc kết quả triển khai |
| Không áp dụng | Có căn cứ cho thấy control không liên quan đến kịch bản hoặc phạm vi này |

“Chưa xác minh” không đồng nghĩa “không có rủi ro” hoặc “được bao phủ”. Cần ghi người xác minh, thông tin còn thiếu và thời hạn hoàn thành.

## 8. Đánh giá thiết kế và hiệu lực vận hành

Khi liên kết control với risk, cần xem xét ít nhất ba lớp:

- **Thiết kế (design effectiveness):** nếu được thực hiện đúng, control có xử lý nguyên nhân hoặc hậu quả liên quan không? Phạm vi, tần suất và trách nhiệm có phù hợp không?
- **Triển khai (implementation):** control đã được cấu hình, ban hành hoặc đưa vào sử dụng trong phạm vi cam kết chưa?
- **Hiệu lực vận hành (operating effectiveness):** control có được thực hiện đều đặn, đúng quy trình, đúng thời điểm và có xử lý ngoại lệ không?

Một control có thiết kế tốt nhưng chưa triển khai không làm giảm rủi ro hiện tại. Một control đã triển khai nhưng thường xuyên bị bỏ qua cũng không thể được xem là hiệu quả. Cần dựa trên bằng chứng phù hợp với loại control và khoảng thời gian đánh giá.

### 8.1. Bằng chứng kiểm soát

Ví dụ về bằng chứng có thể gồm:

- Cấu hình chính sách MFA, báo cáo độ bao phủ và log xác thực.
- Danh sách quyền, yêu cầu phê duyệt, biên bản rà soát và log thu hồi quyền.
- Quy tắc cảnh báo, sự kiện được phát hiện, hồ sơ phân tích và thời gian phản hồi.
- Báo cáo quét lỗ hổng, hồ sơ vá lỗi và kết quả kiểm thử lại.
- Kết quả diễn tập khôi phục, thời gian thực tế và xác nhận dữ liệu sau khôi phục.
- Hồ sơ đào tạo, bài kiểm tra, tỷ lệ tham gia và kết quả mô phỏng.
- Điều khoản hợp đồng, báo cáo nhà cung cấp, kết quả đánh giá độc lập và biên bản xử lý phát hiện.

Mỗi bằng chứng cần có nguồn, thời điểm, phạm vi, người xác nhận và khả năng truy xuất. Một ảnh chụp cấu hình tại một thời điểm không chứng minh control được vận hành liên tục. Một chính sách đã ký không chứng minh nhân viên tuân thủ quy trình.

### 8.2. Kiểm tra theo mẫu và theo chu kỳ

Với control được thực hiện lặp lại, có thể kiểm tra mẫu các lần vận hành trong kỳ. Chọn mẫu cần phù hợp với tần suất, mức độ trọng yếu và rủi ro. Nếu control diễn ra hằng ngày, chỉ kiểm tra một lần có thể không đại diện; nếu control chỉ kích hoạt khi có sự kiện, cần xác định cách kiểm tra thiết kế và mô phỏng khi kỳ đánh giá không có sự kiện thực tế.

Khi phát hiện ngoại lệ, cần xác định nguyên nhân, phạm vi, thời gian tồn tại, khả năng ảnh hưởng đến risk và biện pháp khắc phục. Không nên loại bỏ một mẫu không đạt khỏi kết quả chỉ vì nó là trường hợp hiếm.

## 9. Đánh giá đóng góp của control vào mức rủi ro

Control có thể giảm khả năng xảy ra, giảm mức độ ảnh hưởng hoặc cải thiện khả năng phát hiện và khôi phục. Khi đánh giá risk sau kiểm soát, cần chỉ ra tác động thực tế của từng control và tránh tính trùng.

Ví dụ:

- MFA có thể giảm khả năng tài khoản bị chiếm quyền qua mật khẩu bị lộ.
- Quyền tối thiểu có thể giảm phạm vi dữ liệu bị truy cập nếu tài khoản bị chiếm.
- Cảnh báo bất thường có thể rút ngắn thời gian phát hiện.
- Sao lưu đã kiểm thử có thể giảm thời gian khôi phục sau khi dữ liệu bị phá hủy.

Không nên tự động trừ một số điểm cố định cho mỗi control. Cần xem xét chất lượng thiết kế, mức bao phủ, hiệu lực vận hành, các đường dẫn rủi ro còn lại và sự phụ thuộc giữa các biện pháp. Nhiều control có thể cùng phụ thuộc một hệ thống định danh; nếu hệ thống đó gặp sự cố, hiệu lực của nhiều control có thể suy giảm đồng thời.

### 9.1. Rủi ro vốn có và rủi ro còn lại

**Rủi ro vốn có (inherent risk)** là mức rủi ro trước khi tính tác dụng của các control liên quan. **Rủi ro hiện tại (current risk)** phản ánh điều kiện control đang vận hành. **Rủi ro còn lại (residual risk)** là phần rủi ro còn tồn tại sau khi các biện pháp xử lý được triển khai hoặc sau quyết định chấp nhận.

Risk register cần ghi rõ đang sử dụng loại mức rủi ro nào. Nếu control chỉ mới được lên kế hoạch, không được dùng hiệu quả dự kiến để hạ current risk. Khi control được triển khai và kiểm chứng, risk owner mới có cơ sở đánh giá lại. Nếu control không bao phủ toàn bộ phạm vi, phần chưa bao phủ phải tiếp tục được phản ánh trong residual risk.

### 9.2. Tránh tính trùng hiệu quả

Giả sử MFA và hệ thống quản lý truy cập đặc quyền đều có tác động đến nguy cơ đăng nhập trái phép. Nếu cả hai cùng dựa vào một nguồn xác thực, không thể mặc định hai biện pháp tạo ra hai mức giảm độc lập. Cần xác định quan hệ phụ thuộc, điều kiện thất bại chung và cách phối hợp giữa các control.

## 10. Phát hiện khoảng trống kiểm soát (control gap)

Control gap là phần nguyên nhân, đường dẫn hoặc hậu quả của risk chưa được kiểm soát đầy đủ. Khoảng trống có thể xuất hiện khi:

- Không có control phù hợp cho một nguyên nhân quan trọng.
- Control chỉ bao phủ một phần tài sản, người dùng hoặc môi trường.
- Control được thiết kế nhưng chưa triển khai.
- Control có triển khai nhưng không được vận hành đúng tần suất.
- Bằng chứng không đủ để xác nhận hiệu lực.
- Ngoại lệ kéo dài hoặc không có người phê duyệt.
- Control phụ thuộc vào một hệ thống hoặc nhà cung cấp có rủi ro riêng.
- Control phát hiện sự kiện nhưng không có người xử lý hoặc quy trình ứng phó.

Khi phát hiện gap, cần ghi mức độ quan trọng, phần rủi ro bị ảnh hưởng, hành động xử lý, người phụ trách và thời hạn. Có thể tạo một treatment action mới hoặc liên kết với kế hoạch đang mở. Nếu khoảng trống làm risk vượt khẩu vị, cần chuyển cấp theo quy trình.

## 11. Quy trình liên kết risk với control

Có thể thực hiện theo tám bước:

### Bước 1. Chọn risk scenario cụ thể

Xác nhận mã risk, phạm vi, nguyên nhân, sự kiện, hậu quả và mức đánh giá. Không liên kết control với một nhãn quá rộng như “rủi ro công nghệ” nếu chưa xác định kịch bản cần quản lý.

### Bước 2. Xác định control objective

Xác định kết quả cần đạt ở từng điểm của kịch bản: ngăn truy cập, giới hạn quyền, phát hiện bất thường, hạn chế thiệt hại hoặc khôi phục hoạt động.

### Bước 3. Tìm control hiện có hoặc dự kiến

Tra cứu danh mục control chuẩn, phỏng vấn control owner và kiểm tra hệ thống hoặc quy trình. Phân biệt control đã vận hành với control đang lập kế hoạch, control bù trừ và biện pháp chưa được phê duyệt.

### Bước 4. Tạo quan hệ risk-control

Ghi mã hai đối tượng, mục đích liên kết, bước kịch bản được tác động, phạm vi bao phủ, trạng thái triển khai và giới hạn. Một risk có thể có nhiều quan hệ; một control có thể được liên kết với nhiều risk.

### Bước 5. Xác nhận owner và bằng chứng

Risk owner xác nhận sự phù hợp của liên kết đối với kịch bản. Control owner xác nhận mô tả, phạm vi và trạng thái vận hành. Gắn tham chiếu bằng chứng để người đánh giá có thể kiểm tra.

### Bước 6. Đánh giá thiết kế và hiệu lực

Kiểm tra liệu control có được thiết kế đúng, triển khai đủ phạm vi và vận hành hiệu quả. Ghi rõ phương pháp kiểm tra, kỳ đánh giá, mẫu đã chọn, phát hiện và độ tin cậy.

### Bước 7. Xác định control gap và hành động

Ghi nhận phần rủi ro chưa được bao phủ hoặc control không đạt. Chọn biện pháp bổ sung, người chịu trách nhiệm, thời hạn và tiêu chí nghiệm thu.

### Bước 8. Đánh giá lại risk và duy trì liên kết

Khi có bằng chứng mới hoặc thay đổi đáng kể, đánh giá lại mức rủi ro hiện tại và residual risk. Rà soát liên kết khi thay đổi hệ thống, quy trình, nhà cung cấp, control owner hoặc trạng thái kiểm soát.

```mermaid
flowchart TD
    A[Chọn risk scenario] --> B[Xác định control objective]
    B --> C[Nhận diện control hiện có và dự kiến]
    C --> D[Tạo liên kết risk-control]
    D --> E[Xác nhận owner và bằng chứng]
    E --> F[Đánh giá thiết kế, phạm vi và vận hành]
    F --> G{Bao phủ và hiệu lực đạt yêu cầu?}
    G -- Không --> H[Ghi control gap và treatment action]
    H --> I[Triển khai và xác minh]
    I --> F
    G -- Có --> J[Đánh giá lại current/residual risk]
    J --> K[Theo dõi và rà soát khi thay đổi]
```

## 12. Ví dụ thực tế: liên kết risk với control cho dữ liệu khách hàng

### 12.1. Kịch bản rủi ro

Một doanh nghiệp lưu hồ sơ khách hàng trên nền tảng đám mây. Nhân viên chăm sóc khách hàng có thể tra cứu và xuất dữ liệu để xử lý yêu cầu. Kịch bản được ghi nhận như sau:

> Kẻ tấn công gửi email giả mạo và chiếm thông tin đăng nhập của nhân viên. Do một số tài khoản chưa bật MFA và quyền xuất dữ liệu rộng, kẻ tấn công có thể truy cập nền tảng, tải hồ sơ khách hàng và làm lộ thông tin cá nhân. Sự việc có thể dẫn đến chi phí điều tra, nghĩa vụ xử lý, khiếu nại và suy giảm niềm tin.

Giả sử risk owner đánh giá current risk ở mức Cao theo thang đo nội bộ. Đây là ví dụ minh họa; mức thực tế phải dựa trên bằng chứng và phương pháp đã phê duyệt.

### 12.2. Danh mục control liên quan

| Control ID | Control | Chức năng | Control owner |
|---|---|---|---|
| CTL-IAM-01 | Bắt buộc MFA cho tài khoản truy cập nền tảng | Phòng ngừa | Nhóm quản trị danh tính |
| CTL-IAM-02 | Rà soát và thu hẹp quyền xuất dữ liệu theo vai trò | Phòng ngừa | Chủ sở hữu ứng dụng |
| CTL-SEC-03 | Cảnh báo đăng nhập bất thường và tải dữ liệu vượt ngưỡng | Phát hiện | Nhóm giám sát an toàn thông tin |
| CTL-IR-04 | Quy trình khóa tài khoản, thu hồi phiên và điều tra truy cập đáng ngờ | Khắc phục | Nhóm ứng phó sự cố |
| CTL-BC-05 | Sao lưu và kiểm thử khôi phục dữ liệu theo lịch | Khôi phục | Nhóm vận hành dữ liệu |

### 12.3. Bảng liên kết risk-control

| Risk ID | Control ID | Mục đích liên kết | Phạm vi minh họa | Nhận định ban đầu |
|---|---|---|---|---|
| RSK-CUST-01 | CTL-IAM-01 | Giảm khả năng đăng nhập bằng thông tin bị lộ | Nhân viên và tài khoản quản trị; còn tài khoản ngoại lệ | Bao phủ một phần, cần kiểm tra ngoại lệ |
| RSK-CUST-01 | CTL-IAM-02 | Giảm phạm vi dữ liệu có thể xuất | Nhóm chăm sóc khách hàng | Đã triển khai, cần kiểm tra quyền thực tế |
| RSK-CUST-01 | CTL-SEC-03 | Phát hiện đăng nhập và tải dữ liệu bất thường | Tài khoản có log gửi về SIEM | Chưa xác nhận độ bao phủ mọi tài khoản |
| RSK-CUST-01 | CTL-IR-04 | Hạn chế thời gian truy cập và xử lý sự cố | Quy trình ứng phó dữ liệu | Có quy trình, cần kiểm tra diễn tập |
| RSK-CUST-01 | CTL-BC-05 | Hỗ trợ khôi phục dữ liệu sau phá hoại | Cơ sở dữ liệu khách hàng | Hỗ trợ tính sẵn sàng/toàn vẹn; không ngăn rò rỉ dữ liệu |

Bảng cho thấy không phải control nào cũng tác động đến cùng một hậu quả. Sao lưu có thể hỗ trợ khôi phục sau xóa hoặc mã hóa dữ liệu, nhưng không ngăn người có quyền tải dữ liệu ra ngoài. Nếu gắn sao lưu với kịch bản rò rỉ, cần nêu rõ giới hạn và không tính nó như biện pháp giảm nguy cơ tiết lộ.

### 12.4. Phát hiện gap và kế hoạch bổ sung

Qua rà soát, tổ chức phát hiện một số tài khoản dịch vụ và tài khoản hỗ trợ chưa nằm trong báo cáo MFA; quyền xuất dữ liệu chưa được rà soát trong kỳ gần nhất; cảnh báo tải dữ liệu chưa có ngưỡng phù hợp cho từng nhóm người dùng. Các gap có thể được chuyển thành hành động:

1. Lập danh sách đầy đủ danh tính người dùng và danh tính máy, xác định ngoại lệ MFA và người phê duyệt.
2. Bật MFA hoặc thiết lập biện pháp xác thực tương đương phù hợp cho các tài khoản còn thiếu.
3. Rà soát quyền xuất dữ liệu, thu hồi quyền không cần thiết và lưu biên bản phê duyệt.
4. Hiệu chỉnh cảnh báo theo hành vi và mức độ nhạy cảm của dữ liệu; kiểm thử quy trình xử lý.
5. Diễn tập khóa tài khoản và thu hồi phiên khi phát hiện dấu hiệu chiếm quyền.

Risk owner theo dõi tổng thể rủi ro; các control owner xác nhận việc triển khai và bằng chứng. Sau khi hành động hoàn tất, tổ chức kiểm tra phạm vi và hiệu lực trước khi đánh giá lại risk.

## 13. Mẫu dữ liệu risk-control

Có thể quản lý danh mục risk, danh mục control và bảng liên kết thành ba thực thể riêng. Mẫu YAML dưới đây minh họa cấu trúc và quan hệ; không phải dữ liệu đánh giá đã được phê duyệt.

```yaml
risk:
  risk_id: RSK-CUST-01
  title: Chiếm quyền tài khoản nhân viên và làm lộ dữ liệu khách hàng
  scenario: >-
    Kẻ tấn công chiếm thông tin đăng nhập của nhân viên, truy cập nền tảng
    và xuất dữ liệu khách hàng do MFA hoặc giới hạn quyền chưa bao phủ đầy đủ.
  current_rating: Cao
  risk_owner: Chủ sở hữu dịch vụ khách hàng

controls:
  - control_id: CTL-IAM-01
    name: MFA cho tài khoản truy cập nền tảng
    objective: Ngăn đăng nhập chỉ dựa trên mật khẩu bị lộ
    function: Preventive
    owner: Nhóm quản trị danh tính
    frequency: Liên tục
    status: Operating
  - control_id: CTL-IAM-02
    name: Rà soát quyền xuất dữ liệu
    objective: Giới hạn dữ liệu tài khoản có thể truy cập và xuất
    function: Preventive
    owner: Chủ sở hữu ứng dụng
    frequency: Hằng quý và khi thay đổi vai trò
    status: Operating
  - control_id: CTL-SEC-03
    name: Cảnh báo đăng nhập và xuất dữ liệu bất thường
    objective: Phát hiện hành vi có dấu hiệu chiếm quyền
    function: Detective
    owner: Nhóm giám sát an toàn thông tin
    frequency: Liên tục
    status: Implemented

risk_control_links:
  - link_id: LNK-001
    risk_id: RSK-CUST-01
    control_id: CTL-IAM-01
    relationship_purpose: Giảm khả năng đăng nhập trái phép
    scenario_step: Đăng nhập bằng thông tin xác thực bị lộ
    coverage: Một phần; còn tài khoản ngoại lệ cần xác minh
    design_assessment: Phù hợp với đường dẫn rủi ro
    operating_effectiveness: Chưa xác minh đầy đủ
    evidence_refs:
      - Báo cáo bao phủ MFA
      - Log xác thực
    limitations:
      - Chưa có bằng chứng cho toàn bộ tài khoản dịch vụ
    last_assessed: 2026-12-03
  - link_id: LNK-002
    risk_id: RSK-CUST-01
    control_id: CTL-IAM-02
    relationship_purpose: Giảm phạm vi dữ liệu có thể xuất
    scenario_step: Truy cập và xuất hồ sơ khách hàng
    coverage: Nhóm chăm sóc khách hàng
    design_assessment: Phù hợp
    operating_effectiveness: Cần kiểm tra mẫu rà soát gần nhất
    evidence_refs:
      - Ma trận quyền
      - Biên bản rà soát quyền
    limitations:
      - Chưa xác nhận quyền của mọi nhóm hỗ trợ
    last_assessed: 2026-12-03

control_gaps:
  - gap_id: GAP-001
    risk_id: RSK-CUST-01
    description: Tài khoản dịch vụ chưa có bằng chứng bao phủ MFA
    severity: Cao
    action_owner: Nhóm quản trị danh tính
    due_date: 2026-12-20
    status: Planned

residual_risk:
  rating: Chưa đánh giá lại
  rationale: Chờ xác minh phạm vi và hiệu lực các control
  approval: Chưa phê duyệt
```

Trong hệ thống thực tế, các trường như `status`, `function`, `coverage` và `design_assessment` cần dùng danh mục giá trị đã được chuẩn hóa. Ngày, tên người, mã bằng chứng và trạng thái trong ví dụ chỉ để minh họa. Cần tránh sao chép thành kết luận thực tế nếu chưa kiểm tra.

## 14. Báo cáo mức độ bao phủ và tình trạng kiểm soát

Risk register có thể tổng hợp nhiều chỉ số để lãnh đạo nhận biết các rủi ro đang thiếu kiểm soát hoặc có kiểm soát yếu. Một số chỉ số hữu ích:

- Số risk chưa có control liên quan.
- Số risk chỉ được bao phủ một phần.
- Số risk có control trọng yếu chưa triển khai.
- Số control chưa có control owner.
- Số control quá hạn đánh giá hoặc thiếu bằng chứng.
- Tỷ lệ control có thiết kế phù hợp nhưng vận hành chưa hiệu quả.
- Số control gap vượt thời hạn xử lý.
- Số risk có residual risk vượt khẩu vị dù đã có control.
- Số ngoại lệ chưa có ngày hết hạn hoặc chưa được phê duyệt.

Khi báo cáo tỷ lệ, cần nêu rõ mẫu số và phạm vi. Ví dụ, “90% risk có liên kết control” không cho biết 90% risk được kiểm soát hiệu quả. Có thể một risk có nhiều liên kết nhưng tất cả control đều chưa triển khai. Vì vậy, báo cáo nên tách số lượng liên kết, mức bao phủ, trạng thái triển khai và hiệu lực vận hành.

## 15. Duy trì liên kết khi có thay đổi

Liên kết risk-control cần được rà soát khi:

- Kịch bản, tài sản, quy trình hoặc mức độ trọng yếu thay đổi.
- Hệ thống được nâng cấp, di chuyển hoặc thay đổi kiến trúc.
- Control được sửa đổi, thay thế, tạm dừng hoặc ngừng sử dụng.
- Control owner, nhà cung cấp hoặc quy trình vận hành thay đổi.
- Có sự cố, phát hiện kiểm toán hoặc kết quả kiểm thử cho thấy control không hiệu quả.
- Xuất hiện ngoại lệ mới hoặc phạm vi tài khoản, dữ liệu và người dùng mở rộng.
- Kế hoạch treatment hoàn tất hoặc mục tiêu kiểm soát thay đổi.

Khi một control bị ngừng, cần xác định risk nào đang phụ thuộc vào nó và liệu có biện pháp thay thế. Không nên xóa quan hệ cũ nếu nó là căn cứ của đánh giá trước đây; hãy lưu lịch sử, ngày kết thúc hiệu lực và lý do thay đổi. Nếu control mới thay thế control cũ, tạo quan hệ mới và ghi nhận thời điểm chuyển tiếp.

## 16. Sai lầm thường gặp khi liên kết risk với control

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi tên control vào risk | Không biết control xử lý phần nào của kịch bản | Ghi mục đích, bước tác động và phạm vi bao phủ |
| Coi một control bao phủ mọi risk | Bỏ sót đường dẫn và hậu quả chưa được xử lý | Đánh giá riêng từng quan hệ risk-control |
| Coi liên kết là bằng chứng hiệu lực | Đánh giá thấp rủi ro hiện tại | Kiểm tra thiết kế, triển khai, vận hành và bằng chứng |
| Không phân biệt risk owner và control owner | Trách nhiệm quản lý rủi ro và vận hành kiểm soát bị lẫn | Ghi vai trò riêng và đầu mối cụ thể |
| Dùng mô tả control chung chung | Không thể kiểm tra hoạt động thực tế | Nêu người thực hiện, hành động, phạm vi, tần suất và đầu ra |
| Bỏ qua ngoại lệ và phạm vi chưa bao phủ | Risk được đánh giá thấp | Ghi coverage, ngoại lệ, người phê duyệt và thời hạn |
| Gộp control phát hiện với control phòng ngừa | Hiểu sai tác động đến likelihood và impact | Phân loại theo chức năng và vị trí trong kịch bản |
| Tính trùng hiệu quả của control phụ thuộc nhau | Mức residual risk bị hạ quá mức | Phân tích phụ thuộc và điều kiện thất bại chung |
| Không cập nhật khi control ngừng hoạt động | Hồ sơ không phản ánh trạng thái thực tế | Kích hoạt rà soát và đánh giá lại risk ngay khi thay đổi |
| Báo cáo tỷ lệ liên kết như tỷ lệ kiểm soát hiệu quả | Lãnh đạo hiểu sai mức độ bảo vệ | Báo cáo riêng liên kết, coverage, trạng thái và hiệu lực |

## 17. Bài tập thực hành

Một công ty cung cấp dịch vụ đặt lịch trực tuyến ghi nhận rủi ro truy cập trái phép vào dữ liệu khách hàng qua API. Risk scenario cho biết một tác nhân có thể khai thác điểm cuối API chưa giới hạn tốc độ, sử dụng tài khoản dịch vụ có quyền đọc rộng và truy xuất dữ liệu vượt nhu cầu. Công ty hiện có các biện pháp: WAF, log API, cảnh báo SIEM, rà soát quyền hằng năm và quy trình ứng phó sự cố. Tuy nhiên, nhóm vận hành chưa xác nhận WAF bao phủ mọi API; log từ một số dịch vụ chưa được gửi về SIEM; lần rà soát quyền gần nhất đã cách đây 14 tháng.

Hãy thực hiện các yêu cầu:

1. Viết mục tiêu kiểm soát cho kịch bản.
2. Liên kết từng control với nguyên nhân, sự kiện hoặc hậu quả mà nó tác động.
3. Xác định chức năng preventive, detective, corrective hoặc recovery của từng control.
4. Đánh giá coverage, trạng thái triển khai và bằng chứng cần có.
5. Chỉ ra ít nhất ba control gap và đề xuất action owner.
6. Giải thích vì sao có WAF và SIEM chưa đủ để kết luận rủi ro đã được kiểm soát hiệu quả.
7. Nêu cách đánh giá lại residual risk sau khi các gap được xử lý.

**Gợi ý phân tích:** WAF có thể giảm một số yêu cầu độc hại nhưng cần xác minh mọi API nằm trong phạm vi và quy tắc phù hợp. Log API và SIEM hỗ trợ phát hiện, nhưng dịch vụ chưa gửi log tạo ra điểm mù. Rà soát quyền hằng năm có thể chưa phù hợp với thay đổi nhanh của tài khoản dịch vụ; cần xác định quyền hiện tại và thời điểm rà soát lại. Quy trình ứng phó chỉ có tác dụng khi người trực nhận cảnh báo, có quyền thu hồi tài khoản và được diễn tập. Các gap gồm thiếu kiểm kê API, thiếu log ở một số dịch vụ, rà soát quyền quá hạn và chưa xác minh khả năng xử lý cảnh báo. Action owner có thể là nhóm API, nhóm SIEM, chủ sở hữu ứng dụng và nhóm IAM. Sau khi khắc phục, kiểm tra phạm vi, thử nghiệm WAF, xác nhận log, rà soát quyền và diễn tập ứng phó; risk owner đánh giá lại likelihood và impact theo bằng chứng rồi trình phê duyệt nếu cần.

## 18. Checklist rà soát liên kết risk-control

- [ ] Risk scenario có mã, phạm vi, nguyên nhân, sự kiện và hậu quả rõ ràng.
- [ ] Control objective gắn với mục tiêu quản lý rủi ro.
- [ ] Mỗi control có mã định danh ổn định và mô tả có thể kiểm chứng.
- [ ] Quan hệ risk-control nêu rõ mục đích và bước kịch bản được tác động.
- [ ] Phạm vi bao phủ, ngoại lệ và giới hạn được ghi nhận.
- [ ] Trạng thái triển khai được phân biệt với hiệu lực vận hành.
- [ ] Risk owner và control owner được xác định riêng.
- [ ] Bằng chứng có nguồn, thời điểm, phạm vi và người xác nhận.
- [ ] Control gap có hành động, owner, thời hạn và tiêu chí hoàn thành.
- [ ] Tác động của control đến likelihood hoặc impact được giải thích.
- [ ] Không tính trùng hiệu quả của các control phụ thuộc nhau.
- [ ] Residual risk được đánh giá lại dựa trên control đã triển khai và kiểm chứng.
- [ ] Liên kết được rà soát khi risk, control, tài sản hoặc nhà cung cấp thay đổi.
- [ ] Báo cáo tách biệt số liên kết, coverage, trạng thái và hiệu lực.

## 19. Kết luận

Liên kết risk với control giúp tổ chức chứng minh rủi ro đang được quản lý bằng những biện pháp cụ thể nào, các biện pháp đó bao phủ phần nào của kịch bản và còn khoảng trống nào cần xử lý. Quan hệ risk-control cần được quản lý rõ ràng, có mã định danh, mục đích, phạm vi, owner, trạng thái và bằng chứng. Việc đánh giá phải phân biệt thiết kế, triển khai và hiệu lực vận hành; chỉ khi có bằng chứng phù hợp mới có thể dùng tác dụng của control để đánh giá lại current risk và residual risk. Khi liên kết được duy trì xuyên suốt vòng đời rủi ro và kiểm soát, risk register trở thành công cụ hỗ trợ quyết định, điều phối treatment và giải trình trước lãnh đạo cũng như kiểm toán.
