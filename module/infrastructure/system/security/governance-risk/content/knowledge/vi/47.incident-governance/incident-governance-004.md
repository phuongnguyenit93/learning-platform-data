# Escalation policy

## 1. Escalation policy là gì?

**Escalation policy (chính sách chuyển cấp xử lý)** quy định khi nào một sự kiện hoặc sự cố an toàn thông tin phải được chuyển từ nhóm đang tiếp nhận sang cấp chuyên môn, cấp quản lý hoặc nhóm ứng phó có thẩm quyền cao hơn. Chính sách xác định tiêu chí kích hoạt, người nhận, thời hạn, thông tin phải bàn giao, quyền quyết định và cách xác nhận việc tiếp nhận.

Trong quản trị sự cố, không phải mọi cảnh báo đều cần gọi lãnh đạo, nhưng một sự cố có tác động lớn không được giữ lại ở tuyến đầu khi vượt quá năng lực, quyền hạn hoặc thời gian xử lý của nhóm đó. Escalation giúp đưa đúng người vào đúng thời điểm để hạn chế thiệt hại, điều phối nguồn lực, đưa ra quyết định có ảnh hưởng rộng và thực hiện nghĩa vụ thông báo.

Ví dụ, SOC nhận cảnh báo đăng nhập bất thường vào một tài khoản quản trị. Nhóm trực đầu tiên xác minh dấu hiệu, kiểm tra phạm vi và mở incident record. Nếu có bằng chứng tài khoản đã bị chiếm quyền hoặc hành động quản trị trái phép trên hệ thống production, sự cố cần được chuyển ngay cho nhóm incident response, chủ sở hữu hệ thống và người điều phối sự cố. Nếu dữ liệu khách hàng có nguy cơ bị truy cập hoặc dịch vụ trọng yếu bị ảnh hưởng, cần kích hoạt tuyến quản lý, pháp chế/quyền riêng tư và lãnh đạo theo tiêu chí đã định.

Trong module **SECURITY_GOVERNANCE_RISK**, escalation policy liên kết incident governance với phân quyền trách nhiệm, khẩu vị rủi ro, quản lý nhà cung cấp, truyền thông, bằng chứng và quyết định chấp nhận rủi ro. Chính sách cần bảo đảm sự cố được chuyển cấp kịp thời, có dấu vết và được xử lý bởi người có thẩm quyền.

## 2. Mục tiêu và nguyên tắc

Một chính sách chuyển cấp hiệu quả cần đạt các mục tiêu:

- Phát hiện sớm trường hợp vượt năng lực hoặc quyền hạn của tuyến hiện tại.
- Giảm thời gian từ lúc nhận biết đến lúc người có trách nhiệm hành động.
- Bảo đảm sự cố nghiêm trọng được ưu tiên nguồn lực và giám sát phù hợp.
- Làm rõ người điều phối, người ra quyết định và người thực hiện.
- Kết nối các nhóm kỹ thuật, nghiệp vụ, pháp chế, truyền thông và lãnh đạo.
- Đáp ứng thời hạn nội bộ, hợp đồng và nghĩa vụ thông báo áp dụng.
- Duy trì thông tin nhất quán, bảo vệ bằng chứng và hạn chế chia sẻ quá mức.
- Ghi nhận lý do chuyển cấp, quyết định, thời điểm và kết quả.

Các nguyên tắc cốt lõi:

1. **Chuyển cấp theo dấu hiệu và tác động:** không chờ xác định đầy đủ nguyên nhân mới báo cho nhóm có khả năng giảm thiểu thiệt hại.
2. **Ưu tiên an toàn và giới hạn thiệt hại:** xử lý nguy cơ đang diễn ra theo playbook và thẩm quyền đã giao.
3. **Không trì hoãn vì chưa chắc chắn:** có thể chuyển cấp với trạng thái “đang xác minh” khi dấu hiệu đủ nghiêm trọng.
4. **Một đầu mối điều phối:** sự cố lớn cần người điều phối rõ ràng để tránh nhiều nhóm đưa ra chỉ đạo xung đột.
5. **Quyền hạn đi cùng trách nhiệm:** người nhận escalation phải biết họ cần quyết định hoặc hành động gì.
6. **Bảo mật thông tin:** chỉ chia sẻ thông tin cần thiết qua kênh được phê duyệt.
7. **Có thể truy vết:** mọi lần chuyển cấp và quyết định quan trọng phải được ghi nhận.

## 3. Phân biệt event, alert, incident và crisis

Escalation cần bắt đầu từ việc hiểu loại tình huống đang xử lý:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Event – Sự kiện | Hoạt động hoặc trạng thái được hệ thống ghi nhận | Người dùng đăng nhập, thay đổi cấu hình, tiến trình khởi chạy |
| Alert – Cảnh báo | Tín hiệu cho thấy có thể cần điều tra hoặc hành động | Nhiều lần xác thực thất bại hoặc đăng nhập từ vị trí bất thường |
| Security incident – Sự cố an toàn thông tin | Sự kiện hoặc chuỗi sự kiện đã hoặc có khả năng ảnh hưởng đến tính bảo mật, toàn vẹn hoặc sẵn sàng của thông tin và hệ thống | Tài khoản bị chiếm quyền, dữ liệu bị truy cập trái phép, mã độc làm gián đoạn dịch vụ |
| Major incident – Sự cố nghiêm trọng | Sự cố có mức tác động, phạm vi, tốc độ lan rộng hoặc yêu cầu phối hợp vượt ngưỡng thông thường | Nhiều dịch vụ trọng yếu bị gián đoạn hoặc dữ liệu nhạy cảm có nguy cơ bị lộ |
| Crisis – Khủng hoảng | Tình huống đe dọa nghiêm trọng mục tiêu, hoạt động, uy tín hoặc khả năng tồn tại của tổ chức và cần điều hành ở cấp lãnh đạo | Sự cố diện rộng kéo dài, ảnh hưởng nhiều bên và cần quyết định chiến lược |

Không phải alert nào cũng là incident và không phải incident nào cũng là crisis. Ngược lại, khi có dấu hiệu đáng tin cậy về tác động nghiêm trọng, tổ chức có thể kích hoạt escalation trước khi mọi chi tiết được xác nhận. Trạng thái và mức độ có thể được cập nhật khi có bằng chứng mới.

## 4. Phạm vi áp dụng của chính sách

Escalation policy nên áp dụng cho các sự cố có liên quan đến:

- Hệ thống thông tin, mạng, cloud, nền tảng và ứng dụng của tổ chức.
- Dữ liệu khách hàng, nhân viên, đối tác, tài chính hoặc bí mật kinh doanh.
- Danh tính, tài khoản đặc quyền, khóa, token và thông tin xác thực.
- Thiết bị đầu cuối, máy chủ, container, thiết bị mạng và môi trường OT nếu thuộc phạm vi.
- Nhà cung cấp, nhà thầu phụ và dịch vụ thuê ngoài.
- Hành vi nội bộ, truy cập trái phép, lạm dụng quyền hoặc vi phạm chính sách.
- Sự cố ảnh hưởng đến tính sẵn sàng, toàn vẹn hoặc tính bảo mật.
- Sự cố có thể tạo nghĩa vụ theo hợp đồng, pháp luật hoặc cam kết khách hàng.

Chính sách cần chỉ rõ pháp nhân, đơn vị, dịch vụ, môi trường và loại dữ liệu thuộc phạm vi. Nếu một dịch vụ do nhà cung cấp vận hành, cần xác định cách nhận thông báo từ vendor, đầu mối phối hợp và trách nhiệm xử lý của tổ chức.

## 5. Mô hình tuyến xử lý và các loại escalation

Một mô hình phổ biến gồm các tuyến sau:

| Tuyến | Vai trò | Trách nhiệm chính |
|---|---|---|
| L1 – Tiếp nhận và giám sát | Service desk, SOC analyst hoặc người trực đầu tiên | Ghi nhận, xác minh sơ bộ, phân loại, thực hiện hành động ban đầu được phép và chuyển cấp khi đạt tiêu chí |
| L2 – Chuyên môn ứng phó | Incident responder, security engineer, cloud/network/application specialist | Điều tra sâu, xác định phạm vi, đề xuất containment, khôi phục và xử lý kỹ thuật |
| L3 – Điều phối và quản lý | Incident manager, security manager, IT operations manager, business owner | Điều phối nhiều nhóm, ưu tiên nguồn lực, quyết định trong phạm vi được giao và cập nhật lãnh đạo |
| L4 – Lãnh đạo/điều hành khủng hoảng | Executive sponsor, ban điều hành hoặc crisis team | Quyết định chiến lược, chấp nhận rủi ro lớn, phân bổ nguồn lực và phê duyệt truyền thông quan trọng |

Các tuyến là mô hình tham khảo. Tổ chức nhỏ có thể gộp vai trò, nhưng phải giữ rõ người nhận, quyền quyết định và người thay thế.

### 5.1. Functional escalation – Chuyển cấp theo chuyên môn

Chuyển sự cố đến nhóm có kiến thức hoặc công cụ cần thiết, ví dụ từ SOC đến IAM, cloud platform, network, ứng dụng, pháp chế hoặc quyền riêng tư. Chuyển cấp theo chuyên môn có thể diễn ra song song nếu sự cố ảnh hưởng nhiều miền.

### 5.2. Hierarchical escalation – Chuyển cấp theo thẩm quyền

Chuyển lên quản lý khi sự cố vượt quyền quyết định, cần nguồn lực bổ sung, có nguy cơ ảnh hưởng mục tiêu nghiệp vụ hoặc cần chấp nhận rủi ro vượt ngưỡng. Người quản lý không thay thế điều tra kỹ thuật; họ giúp đưa ra quyết định và điều phối.

### 5.3. External escalation – Chuyển cấp ra bên ngoài

Liên hệ nhà cung cấp, đơn vị ứng cứu, chuyên gia pháp lý, cơ quan có thẩm quyền hoặc bên liên quan theo hợp đồng và nghĩa vụ áp dụng. Việc liên hệ cần có người được ủy quyền, kênh chính thức và nội dung đã được kiểm tra.

### 5.4. Emergency escalation – Chuyển cấp khẩn cấp

Kích hoạt khi cần hành động ngay để giảm thiệt hại, ví dụ tài khoản đặc quyền đang bị lạm dụng, dữ liệu có dấu hiệu bị lấy đi hoặc dịch vụ trọng yếu bị tấn công. Có thể gọi trực tiếp người có thẩm quyền thay vì chờ hàng đợi thông thường, sau đó hoàn thiện hồ sơ.

## 6. Phân loại mức độ sự cố làm cơ sở chuyển cấp

Tổ chức cần định nghĩa thang severity thống nhất. Ví dụ:

| Mức | Mô tả tổng quát | Ví dụ minh họa | Tuyến xử lý |
|---|---|---|---|
| SEV-1 – Critical | Tác động nghiêm trọng hoặc đang lan rộng; ảnh hưởng dữ liệu nhạy cảm, hệ thống trọng yếu hoặc nhiều đơn vị; cần điều phối khẩn cấp | Nghi ngờ truy cập trái phép diện rộng vào dữ liệu khách hàng; nhiều dịch vụ trọng yếu không sẵn sàng | Kích hoạt incident manager, nhóm ứng phó, lãnh đạo và chức năng liên quan ngay |
| SEV-2 – High | Tác động đáng kể, phạm vi có thể mở rộng hoặc kiểm soát quan trọng bị suy giảm | Tài khoản đặc quyền có dấu hiệu bị chiếm; một dịch vụ quan trọng bị gián đoạn | Chuyển L2/L3 theo thời hạn ưu tiên, thông báo risk owner và quản lý dịch vụ |
| SEV-3 – Moderate | Tác động giới hạn, có thể quản lý bởi nhóm chuyên môn nhưng cần theo dõi | Một endpoint có cấu hình sai nhưng đã giới hạn phạm vi và chưa có dấu hiệu khai thác | L1 chuyển nhóm chuyên môn; theo dõi và cập nhật theo lịch |
| SEV-4 – Low | Tác động thấp, chưa xác nhận ảnh hưởng hoặc được xử lý theo quy trình thông thường | Cảnh báo đơn lẻ được xác minh là hoạt động hợp lệ hoặc sự kiện ít tác động | Ghi nhận, xử lý theo quy trình thường lệ và nâng mức nếu có dấu hiệu mới |

Thang trên không phải chuẩn bắt buộc cho mọi tổ chức. Cần định nghĩa tiêu chí định lượng hoặc định tính theo bối cảnh, dịch vụ, dữ liệu và khẩu vị rủi ro. Không nên chỉ dựa vào điểm của công cụ phát hiện.

### 6.1. Các chiều đánh giá severity

Khi phân loại, xem xét đồng thời:

- **Impact:** ảnh hưởng đến tính bảo mật, toàn vẹn, sẵn sàng, con người, tài chính, pháp lý và uy tín.
- **Scope:** số hệ thống, người dùng, pháp nhân, địa điểm và khách hàng bị ảnh hưởng.
- **Data sensitivity:** loại dữ liệu, số lượng, mức nhạy cảm và khả năng nhận diện cá nhân.
- **Privilege:** mức quyền của tài khoản hoặc thành phần liên quan.
- **Spread and persistence:** khả năng lan rộng, tồn tại và tái diễn.
- **Exploitability:** dấu hiệu khai thác thực tế, mức độ dễ bị khai thác và điều kiện cần thiết.
- **Business criticality:** mức độ trọng yếu của dịch vụ và thời gian gián đoạn có thể chấp nhận.
- **Regulatory/contractual impact:** nghĩa vụ thông báo, điều khoản dịch vụ và yêu cầu bên liên quan.
- **Confidence:** độ tin cậy của thông tin hiện có; mức độ chưa chắc chắn không được dùng để trì hoãn escalation khi tác động tiềm tàng nghiêm trọng.

### 6.2. Severity khác với priority

Severity phản ánh mức độ nghiêm trọng của sự cố; priority phản ánh thứ tự và tốc độ xử lý trong bối cảnh nguồn lực và phụ thuộc. Một sự cố có thể có severity cao nhưng cần phối hợp nhiều nhóm trước khi có hành động kỹ thuật; một sự cố severity trung bình có thể được ưu tiên ngay vì đang ảnh hưởng một hoạt động có thời hạn quan trọng.

Tổ chức cần ghi riêng severity, priority, lý do và người xác nhận. Không nên hạ severity chỉ vì nhóm ứng phó đang bận hoặc chưa có người xử lý.

## 7. Tiêu chí kích hoạt escalation

Chính sách cần nêu các trigger cụ thể. Có thể chuyển cấp khi xuất hiện một hoặc nhiều dấu hiệu:

### 7.1. Vượt ngưỡng tác động

- Hệ thống hoặc dịch vụ trọng yếu bị gián đoạn.
- Dữ liệu nhạy cảm có nguy cơ bị truy cập, thay đổi, xóa hoặc công bố trái phép.
- Nhiều đơn vị, khách hàng hoặc khu vực bị ảnh hưởng.
- Khả năng khôi phục vượt mục tiêu thời gian đã phê duyệt.
- Tác động tài chính, pháp lý hoặc uy tín vượt ngưỡng nội bộ.

### 7.2. Vượt năng lực hoặc quyền hạn

- L1 không thể xác minh hoặc xử lý trong thời hạn mục tiêu.
- Cần quyền truy cập, công cụ hoặc chuyên môn mà nhóm hiện tại không có.
- Hành động cần thiết có thể gây gián đoạn diện rộng hoặc mất dữ liệu.
- Cần quyết định chấp nhận rủi ro, tạm dừng dịch vụ hoặc thông báo ra bên ngoài.
- Các nhóm bất đồng về mức độ hoặc phương án xử lý và không thể giải quyết ở cấp hiện tại.

### 7.3. Dấu hiệu đe dọa hoặc lan rộng

- Tài khoản đặc quyền, tài khoản dịch vụ hoặc hệ thống định danh có dấu hiệu bị chiếm.
- Có dấu hiệu di chuyển ngang, duy trì truy cập hoặc thay đổi cấu hình trái phép.
- Nhiều tài sản xuất hiện hành vi bất thường có liên hệ.
- Có dấu hiệu dữ liệu bị truy cập hoặc truyền ra ngoài không theo quy trình.
- Cơ chế logging, monitoring hoặc backup trọng yếu bị vô hiệu hóa.

### 7.4. Nghĩa vụ và bên thứ ba

- Có thể phát sinh nghĩa vụ thông báo theo pháp luật, hợp đồng hoặc cam kết khách hàng.
- Vendor hoặc subprocessor xác nhận sự cố ảnh hưởng đến dữ liệu/dịch vụ của tổ chức.
- Cơ quan có thẩm quyền, khách hàng hoặc đối tác yêu cầu thông tin.
- Sự cố ảnh hưởng đến dịch vụ dùng chung hoặc chuỗi cung ứng.

### 7.5. Sự kiện kích hoạt tự động

Một số điều kiện có thể tự động tạo thông báo hoặc gọi người trực, ví dụ:

- Hệ thống phát hiện hành động đặc quyền bất thường.
- Dịch vụ trọng yếu vượt ngưỡng gián đoạn.
- Log của control plane bị ngắt ngoài cửa sổ bảo trì.
- DLP hoặc công cụ bảo vệ dữ liệu tạo cảnh báo mức cao.
- Vendor gửi thông báo sự cố theo kênh chính thức.

Automation chỉ khởi tạo thông báo hoặc hành động đã được phê duyệt. Cần xác định cách xử lý false positive, lỗi tích hợp, mất kênh thông báo và người chịu trách nhiệm xác nhận.

## 8. Thời hạn phản hồi và quy tắc không chờ quá hạn

Escalation policy cần quy định thời hạn tiếp nhận, xác nhận và hành động theo severity. Các thời hạn phải phù hợp với năng lực trực, mức độ rủi ro, nghĩa vụ và mục tiêu dịch vụ.

Ví dụ về SLA nội bộ để tổ chức điều chỉnh:

| Mức | Xác nhận tiếp nhận | Bắt đầu đánh giá/chuyển nhóm | Cập nhật trạng thái |
|---|---:|---:|---|
| SEV-1 | Ngay lập tức qua kênh khẩn cấp | Kích hoạt nhóm ứng phó ngay | Theo nhịp do incident commander quy định |
| SEV-2 | Trong 15 phút | Trong 30 phút | Theo chu kỳ ngắn đã thống nhất |
| SEV-3 | Trong 1 giờ làm việc | Trong 4 giờ làm việc | Theo mốc trong incident record |
| SEV-4 | Trong 1 ngày làm việc | Theo hàng đợi thông thường | Khi có thay đổi hoặc đóng sự kiện |

Các con số trên chỉ là ví dụ, không phải SLA pháp lý hoặc chuẩn chung. Tổ chức cần phê duyệt mục tiêu thực tế và phân biệt giờ làm việc với thời gian liên tục.

### 8.1. Không phản hồi hoặc không liên lạc được

Nếu người nhận không xác nhận trong thời hạn:

1. Gửi lại qua kênh dự phòng đã công bố.
2. Gọi người thay thế hoặc quản lý trực tiếp.
3. Chuyển lên cấp tiếp theo theo escalation matrix.
4. Ghi thời điểm, kênh, người đã liên hệ và kết quả.
5. Không để sự cố nghiêm trọng chờ một cá nhân duy nhất.

Với SEV-1, không chờ hết SLA thông thường mới chuyển cấp. Người trực phải kích hoạt kênh khẩn cấp ngay theo playbook.

### 8.2. Escalation theo thời gian và theo điều kiện

Chuyển cấp có thể dựa trên thời gian chưa xử lý hoặc điều kiện rủi ro. Ví dụ, nếu một finding chưa được xác minh sau thời hạn, chuyển đến L2; nếu có dấu hiệu dữ liệu nhạy cảm bị lộ, chuyển cấp ngay dù mới nhận cảnh báo. Hai cơ chế cần tồn tại song song.

## 9. Escalation matrix và thông tin bàn giao

Escalation matrix là bảng xác định tình huống nào cần liên hệ ai, qua kênh nào, trong thời hạn nào và ai thay thế khi người chính không sẵn sàng.

### 9.1. Mẫu ma trận

| Trigger | Người nhận chính | Người nhận tiếp theo | Hành động mong đợi |
|---|---|---|---|
| Cảnh báo cần xác minh | SOC/L1 | SOC lead | Xác minh, tạo incident record và phân loại |
| Có dấu hiệu xâm nhập hoặc tài khoản bị chiếm | Incident response/L2 | Security manager | Điều tra, containment theo playbook và đánh giá phạm vi |
| Dịch vụ trọng yếu bị gián đoạn | Service owner/operations lead | Incident manager | Điều phối khôi phục, đánh giá tác động nghiệp vụ |
| Có nguy cơ dữ liệu cá nhân hoặc dữ liệu khách hàng bị ảnh hưởng | Privacy/legal contact và risk owner | Executive sponsor theo ngưỡng | Xác minh nghĩa vụ, bảo toàn bằng chứng và chuẩn bị quyết định thông báo |
| Vendor xác nhận sự cố | Vendor manager và service owner | Third-party risk owner | Kích hoạt điều khoản, lấy thông tin và phối hợp ứng phó |
| Sự cố vượt thẩm quyền hoặc cần chấp nhận rủi ro lớn | Incident manager | Lãnh đạo có thẩm quyền | Quyết định nguồn lực, giới hạn hoạt động và phương án xử lý |
| Có nguy cơ khủng hoảng hoặc ảnh hưởng rộng | Crisis lead/executive sponsor | Crisis management team | Kích hoạt điều hành khủng hoảng và truyền thông đã phê duyệt |

Tên vai trò và người nhận thực tế phải được điền trong danh bạ trực có kiểm soát. Không nên để ma trận chỉ ghi tên nhóm chung mà thiếu số liên hệ, kênh dự phòng, người thay thế và phạm vi quyền quyết định.

### 9.2. Nội dung bàn giao tối thiểu

Khi chuyển cấp, người gửi cần cung cấp:

- Incident ID và thời điểm phát hiện.
- Tóm tắt sự kiện, dấu hiệu và trạng thái hiện tại.
- Severity, priority và lý do phân loại.
- Hệ thống, tài sản, dữ liệu, người dùng và đơn vị bị ảnh hưởng.
- Bằng chứng đã thu thập và nguồn của bằng chứng.
- Những bước đã thực hiện, kết quả và hành động đang chạy.
- Rủi ro tức thời, giả định và thông tin chưa xác minh.
- Quyết định hoặc hỗ trợ đang cần từ người nhận.
- Người phụ trách hiện tại và cách liên hệ.

Thông tin bàn giao phải đủ để người nhận tiếp tục công việc mà không cần bắt đầu lại từ đầu. Không gửi mật khẩu, token, khóa bí mật hoặc dữ liệu nhạy cảm qua kênh không được phê duyệt.

## 10. Vai trò và quyền quyết định

### 10.1. Incident commander

Incident commander là người điều phối tổng thể khi sự cố cần nhiều nhóm. Trách nhiệm thường gồm:

- Xác nhận mục tiêu xử lý và mức độ ưu tiên.
- Phân công lead kỹ thuật, nghiệp vụ và truyền thông.
- Điều phối họp, cập nhật và quyết định trong thẩm quyền.
- Theo dõi rủi ro, phụ thuộc và hành động còn mở.
- Chuyển cấp khi sự cố vượt ngưỡng hoặc cần quyết định cấp cao hơn.
- Bảo đảm quyết định và mốc thời gian được ghi nhận.

Incident commander không nhất thiết là người điều tra kỹ thuật giỏi nhất. Người này cần có quyền điều phối và khả năng đưa các nhóm vào cùng một kế hoạch.

### 10.2. Security/technical lead

Technical lead chịu trách nhiệm điều tra, đề xuất containment, eradication và recovery theo playbook; đánh giá độ tin cậy của bằng chứng; nêu giới hạn và rủi ro kỹ thuật. Các hành động có thể gây tác động lớn cần được thực hiện theo quyền đã giao hoặc xin phê duyệt.

### 10.3. Business/service owner

Business hoặc service owner xác định tác động đến khách hàng, quy trình, dịch vụ, cam kết và thứ tự ưu tiên nghiệp vụ. Họ phối hợp quyết định giới hạn chức năng, chuyển sang phương án dự phòng hoặc tạm dừng hoạt động theo thẩm quyền.

### 10.4. Legal, privacy và compliance

Các chức năng này đánh giá nghĩa vụ, hợp đồng, bảo vệ dữ liệu, yêu cầu lưu giữ và thông báo. Họ tư vấn thời hạn, nội dung và bên nhận thông báo; việc phát hành thông tin ra bên ngoài phải theo cơ chế phê duyệt.

### 10.5. Executive sponsor và crisis lead

Lãnh đạo quyết định nguồn lực, khẩu vị rủi ro, việc tạm dừng hoạt động trọng yếu, chấp nhận rủi ro vượt ngưỡng và kích hoạt cơ chế khủng hoảng. Cần có người thay thế và ma trận ủy quyền khi lãnh đạo chính không sẵn sàng.

### 10.6. Nguyên tắc phân tách trách nhiệm

Người phát hiện, người điều tra, người phê duyệt hành động có tác động lớn và người phát ngôn có thể là các vai trò khác nhau. Với tổ chức nhỏ, một người có thể kiêm nhiệm, nhưng quyết định quan trọng cần có ghi nhận, cơ chế rà soát và người chịu trách nhiệm rõ ràng.

## 11. Kênh liên lạc và quản lý thông tin

Escalation chỉ hiệu quả nếu kênh liên lạc sẵn sàng và được bảo vệ. Tổ chức nên xác định:

- Kênh incident ticket hoặc case management làm hồ sơ chính.
- Kênh paging hoặc hotline cho tình huống khẩn cấp.
- Kênh họp/bridge có quyền truy cập được kiểm soát.
- Kênh dự phòng khi email, chat hoặc nền tảng chính bị ảnh hưởng.
- Danh bạ trực, người thay thế và cách cập nhật.
- Quy tắc phân loại thông tin, chia sẻ và lưu trữ.

### 11.1. Kênh dự phòng

Nếu hệ thống email hoặc chat của tổ chức bị ảnh hưởng, nhóm ứng phó cần kênh thay thế đã được chuẩn bị và kiểm thử. Kênh dự phòng phải có kiểm soát danh tính, quyền truy cập, ghi nhận người tham gia và quy tắc bảo mật. Không tự ý chuyển sang tài khoản cá nhân hoặc nhóm chat công khai để trao đổi chi tiết nhạy cảm.

### 11.2. Nhịp cập nhật

Incident commander hoặc người được giao cần đặt nhịp cập nhật phù hợp severity. Mỗi bản cập nhật nên gồm:

- Trạng thái và mức độ hiện tại.
- Tác động đã xác nhận và phạm vi chưa rõ.
- Hành động đang thực hiện và kết quả.
- Rủi ro, trở ngại và quyết định cần hỗ trợ.
- Mốc cập nhật tiếp theo.

Khi chưa có thông tin mới, vẫn cần thông báo rằng đánh giá đang tiếp tục nếu nhịp cập nhật đã cam kết. Không suy đoán nguyên nhân hoặc đưa ra kết luận chưa có bằng chứng.

## 12. Escalation đến khách hàng, cơ quan và bên ngoài

Không phải mọi sự cố đều cần thông báo ra bên ngoài. Quyết định phụ thuộc bản chất sự cố, loại dữ liệu, pháp nhân, khu vực, hợp đồng, vai trò xử lý dữ liệu và nghĩa vụ có hiệu lực.

Các nhóm có thể cần xem xét gồm:

- Khách hàng hoặc đối tác bị ảnh hưởng.
- Cơ quan quản lý hoặc cơ quan có thẩm quyền.
- Nhà cung cấp cloud, viễn thông, SaaS hoặc subprocessor.
- Đơn vị ứng cứu sự cố hoặc chuyên gia độc lập.
- Cơ quan thực thi pháp luật khi phù hợp và được phê duyệt.
- Công ty bảo hiểm hoặc bên tài trợ theo điều khoản hợp đồng.

### 12.1. Quy trình quyết định thông báo

1. Xác định dữ liệu, dịch vụ, chủ thể và khu vực bị ảnh hưởng.
2. Xác định vai trò pháp lý và hợp đồng của tổ chức và vendor.
3. Chuyển thông tin cho pháp chế, quyền riêng tư và tuân thủ.
4. Xác minh thời hạn, tiêu chí và nội dung thông báo theo nghĩa vụ áp dụng.
5. Xác định người có thẩm quyền phê duyệt.
6. Chuẩn bị nội dung dựa trên dữ kiện đã xác minh, phân biệt thông tin đã biết và đang điều tra.
7. Gửi qua kênh chính thức, lưu bản gửi và bằng chứng giao nhận.
8. Cập nhật khi có thông tin mới theo yêu cầu hoặc cam kết.

Chính sách nội bộ không thay thế việc xác định nghĩa vụ cụ thể. Không nên dùng một thời hạn chung cho mọi loại sự cố hoặc mọi khu vực. Pháp chế/tuân thủ cần xác minh thời hạn theo quy định và hợp đồng đang áp dụng.

### 12.2. Phát ngôn và truyền thông

Chỉ người phát ngôn hoặc vai trò được ủy quyền mới phát hành thông tin công khai. Nội dung cần được rà soát bởi incident commander, pháp chế, privacy và lãnh đạo theo cơ chế tổ chức. Không chia sẻ chi tiết kỹ thuật, dữ liệu cá nhân hoặc giả thuyết chưa xác minh khi chưa có cơ sở và thẩm quyền.

## 13. Escalation trong sự cố liên quan vendor

Khi vendor phát hiện hoặc thông báo sự cố, tổ chức cần:

- Xác nhận thời điểm nhận và mã sự cố của vendor.
- Xác định dịch vụ, dữ liệu, hệ thống và subprocessor liên quan.
- Kích hoạt vendor manager, service owner và third-party risk owner.
- Đối chiếu điều khoản thông báo, hỗ trợ, evidence và quyền kiểm tra.
- Yêu cầu thông tin về tác động, phạm vi, biện pháp containment và thời gian cập nhật.
- Đánh giá tác động đến hệ thống tích hợp và dữ liệu do tổ chức quản lý.
- Quyết định giới hạn kết nối, tạm dừng xử lý hoặc chuyển sang phương án dự phòng nếu cần.
- Liên kết với incident record nội bộ và quản lý quyết định.

Không nên giả định rằng vendor đã xử lý xong thì rủi ro của tổ chức cũng đã được giải quyết. Tổ chức cần xác minh phần trách nhiệm của mình, đánh giá residual risk và xác định có nghĩa vụ thông báo riêng hay không.

## 14. De-escalation và hạ mức sự cố

Hạ mức severity hoặc chuyển sự cố về tuyến xử lý thông thường cần có căn cứ. Điều kiện có thể gồm:

- Hoạt động gây hại đã được ngăn chặn hoặc giới hạn.
- Phạm vi ảnh hưởng đã được xác định đủ để quản lý.
- Không còn dấu hiệu lan rộng hoặc nguy cơ tức thời theo tiêu chí.
- Dịch vụ đã khôi phục hoặc có phương án ổn định.
- Các nhóm cần thiết đã xác nhận trạng thái.
- Nghĩa vụ thông báo và hành động còn lại đã được giao.
- Incident commander hoặc người có thẩm quyền phê duyệt việc hạ mức.

Hạ mức không đồng nghĩa đóng incident. Sự cố có thể tiếp tục ở trạng thái monitoring, recovery hoặc follow-up. Nếu xuất hiện bằng chứng mới làm tăng tác động, cần nâng mức lại ngay.

## 15. Escalation khi không thống nhất hoặc không có người nhận

Có thể xảy ra trường hợp các nhóm bất đồng về severity, quyền quyết định hoặc trách nhiệm. Chính sách cần quy định:

- Người đang điều phối tạm thời và cách duy trì hành động bảo vệ.
- Cấp có thẩm quyền phân xử mức độ và ưu tiên.
- Cách ghi nhận quan điểm khác nhau và bằng chứng hỗ trợ.
- Cơ chế chuyển cấp nếu người có thẩm quyền không phản hồi.
- Người thay thế khi role owner vắng mặt.

Khi bất đồng về mức độ, áp dụng cách đánh giá thận trọng phù hợp với tác động tiềm tàng trong khi xác minh. Không được để tranh luận trách nhiệm làm chậm hành động giới hạn thiệt hại.

Nếu một nhóm từ chối nhận incident vì cho rằng thuộc trách nhiệm của nhóm khác, incident manager cần giữ quyền điều phối, xác định người tạm thời chịu trách nhiệm và chuyển lên cấp quản lý để phân xử. Sau sự cố, cập nhật RACI và quy trình nếu ranh giới trách nhiệm chưa rõ.

## 16. Quy trình escalation trong vòng đời sự cố

### Bước 1. Tiếp nhận và ghi nhận

Ghi thời điểm, nguồn phát hiện, dấu hiệu, tài sản, người báo cáo và bằng chứng ban đầu. Tạo Incident ID để mọi nhóm tham chiếu cùng một hồ sơ.

### Bước 2. Xác minh sơ bộ và phân loại

Kiểm tra tính hợp lệ của cảnh báo, xác định sự kiện có phải incident không và đánh giá sơ bộ severity. Ghi rõ điều gì đã xác nhận, điều gì chỉ là giả thuyết.

### Bước 3. So sánh với trigger

Đối chiếu impact, scope, dữ liệu, quyền, nghĩa vụ, thời gian và năng lực xử lý với escalation criteria. Nếu đạt trigger, chuyển cấp ngay.

### Bước 4. Thông báo người nhận và yêu cầu xác nhận

Gửi incident summary qua kênh chính, đồng thời dùng kênh khẩn cấp nếu severity yêu cầu. Nêu rõ hành động hoặc quyết định cần người nhận thực hiện.

### Bước 5. Bàn giao và xác nhận trách nhiệm

Người nhận xác nhận tiếp nhận, chỉ định người phụ trách và thống nhất bước tiếp theo. Người gửi ghi thời điểm bàn giao và giữ trách nhiệm cho đến khi việc tiếp nhận được xác nhận.

### Bước 6. Kích hoạt nhóm phối hợp

Incident commander gọi các nhóm kỹ thuật, nghiệp vụ, pháp chế, privacy, vendor và truyền thông phù hợp. Tránh mời rộng không cần thiết hoặc chia sẻ dữ liệu vượt phạm vi.

### Bước 7. Theo dõi và chuyển cấp tiếp

Đánh giá lại severity, tác động, nguồn lực và thời gian. Nếu vượt thẩm quyền hoặc không đạt mục tiêu, chuyển lên cấp cao hơn theo ma trận.

### Bước 8. Hạ mức hoặc đóng escalation

Chỉ hạ mức khi đạt điều kiện và có phê duyệt. Ghi các hành động còn mở, người chịu trách nhiệm và lịch cập nhật.

### Bước 9. Hậu kiểm

Rà soát thời gian phản hồi, chất lượng bàn giao, độ chính xác của severity, kênh liên lạc và điểm nghẽn. Cập nhật chính sách, danh bạ và playbook khi cần.

~~~mermaid
flowchart TD
    A[Nhận event hoặc alert] --> B[Ghi nhận và xác minh sơ bộ]
    B --> C{Có phải incident?}
    C -- Không --> D[Ghi nhận và đóng theo quy trình cảnh báo]
    C -- Có --> E[Phân loại severity và impact]
    E --> F{Đạt escalation trigger?}
    F -- Không --> G[Xử lý ở tuyến hiện tại và theo dõi]
    F -- Có --> H[Thông báo tuyến chuyên môn/quản lý]
    H --> I{Người nhận xác nhận?}
    I -- Không --> J[Kênh dự phòng và chuyển cấp tiếp]
    J --> H
    I -- Có --> K[Bàn giao và kích hoạt điều phối]
    K --> L[Đánh giá lại impact và hành động]
    L --> M{Cần nâng cấp hoặc khủng hoảng?}
    M -- Có --> N[Kích hoạt cấp lãnh đạo/crisis team]
    N --> L
    M -- Không --> O{Đủ điều kiện hạ mức?}
    O -- Không --> L
    O -- Có --> P[Hạ mức, theo dõi và hậu kiểm]
~~~

## 17. Ví dụ thực tế: nghi ngờ tài khoản quản trị bị chiếm

### 17.1. Tình huống

SOC nhận cảnh báo tài khoản quản trị cloud đăng nhập từ một thiết bị chưa được quản lý và thực hiện thay đổi quyền trên một số tài nguyên production. Người dùng sở hữu tài khoản chưa xác nhận hoạt động này. Một số log chưa đầy đủ nên phạm vi chưa được xác định.

### 17.2. Quyết định chuyển cấp

Đây là dấu hiệu liên quan tài khoản đặc quyền và thay đổi production. Dù chưa xác nhận dữ liệu bị truy cập, tổ chức nên chuyển cấp ngay đến incident response và cloud platform owner theo trigger đã định. Nếu có dấu hiệu thay đổi quyền diện rộng, truy cập dữ liệu nhạy cảm hoặc gián đoạn dịch vụ, nâng lên SEV-1/SEV-2 theo ma trận nội bộ và kích hoạt incident commander.

### 17.3. Thông tin bàn giao

- Incident ID, thời điểm cảnh báo và nguồn phát hiện.
- Tài khoản, role, account cloud và tài nguyên liên quan.
- Các thay đổi đã quan sát và log hiện có.
- Trạng thái xác nhận của chủ tài khoản.
- Phạm vi chưa xác định và khoảng trống log.
- Hành động ban đầu đã thực hiện theo playbook.
- Hỗ trợ cần từ IAM, cloud, SOC và risk owner.

### 17.4. Nhóm nhận escalation

| Nhóm | Trách nhiệm |
|---|---|
| Incident commander | Điều phối, xác định nhịp cập nhật và quyết định chuyển cấp |
| Incident response/SOC | Điều tra, bảo toàn evidence và đề xuất containment |
| IAM/cloud platform | Kiểm tra danh tính, phiên, quyền và thay đổi cấu hình |
| Service/data owner | Xác định tài sản, dữ liệu và tác động nghiệp vụ |
| Risk owner | Đánh giá risk, residual risk và nhu cầu chuyển cấp |
| Legal/privacy | Xem xét nghĩa vụ nếu có khả năng dữ liệu bị ảnh hưởng |
| Executive sponsor | Quyết định nguồn lực hoặc giới hạn hoạt động nếu vượt thẩm quyền |

### 17.5. Kết quả và bài học

Sau khi xác minh, nếu hoạt động được xác nhận là trái phép, incident commander duy trì mức nghiêm trọng phù hợp, giao hành động xử lý và cập nhật các bên liên quan. Nếu cảnh báo là hoạt động hợp lệ, vẫn cần kiểm tra vì sao thiết bị hoặc quy trình không được nhận diện và cập nhật rule nếu cần.

Bài học có thể gồm cải thiện danh mục thiết bị, quy trình xác minh hành động quản trị, độ bao phủ log và danh bạ trực. Không nên hạ mức chỉ vì chủ tài khoản trả lời chậm hoặc vì chưa thấy bằng chứng dữ liệu bị lấy đi.

## 18. Mẫu escalation message

Thông báo chuyển cấp nên ngắn gọn, đủ dữ kiện và nêu rõ yêu cầu hành động. Ví dụ:

~~~text
Subject: [SEV-2] Incident INC-2026-014 – Nghi ngờ truy cập trái phép tài khoản quản trị

Incident ID: INC-2026-014
Detected at: 2026-12-03 09:15 (múi giờ tổ chức)
Current severity: SEV-2 – High
Status: Đang xác minh

Summary:
SOC ghi nhận đăng nhập bất thường bằng tài khoản quản trị cloud và
thay đổi quyền trên tài nguyên production. Chủ tài khoản chưa xác nhận
hoạt động. Chưa xác định đầy đủ phạm vi ảnh hưởng.

Known impact:
- Tài khoản và một số tài nguyên production có liên quan.
- Chưa có kết luận về truy cập dữ liệu.
- Một phần log cần được thu thập bổ sung.

Actions completed:
- Đã mở incident record và lưu bằng chứng ban đầu.
- Đã thông báo SOC lead và cloud platform on-call.

Requested action:
- Incident response tiếp nhận điều tra.
- IAM/cloud xác minh phiên và thay đổi quyền.
- Service owner xác định dữ liệu và dịch vụ liên quan.

Next update: Theo nhịp cập nhật của incident commander.
Contact: Incident coordinator qua kênh trực được phê duyệt.
~~~

Mẫu trên chỉ minh họa cấu trúc. Không đưa thông tin xác thực, dữ liệu khách hàng hoặc chi tiết nhạy cảm không cần thiết vào tiêu đề hay kênh thông báo rộng.

## 19. Mẫu escalation matrix và cấu hình chính sách

YAML dưới đây minh họa cách biểu diễn trigger, mức độ, người nhận và thời hạn. Các vai trò, thời hạn và ngưỡng phải được điều chỉnh, phê duyệt theo tổ chức.

~~~yaml
policy:
  policy_id: SEC-INC-ESC-01
  title: Incident escalation policy
  version: 1.0
  owner: Security governance
  effective_date: 2026-12-03
  review_frequency: Annual and upon major incident

severity_levels:
  - id: SEV-1
    name: Critical
    criteria:
      - Nhiều dịch vụ trọng yếu bị ảnh hưởng
      - Dữ liệu nhạy cảm có nguy cơ bị truy cập trái phép trên diện rộng
      - Cần quyết định cấp điều hành ngay
    escalation_target:
      - Incident commander
      - Security executive
      - Crisis lead
    acknowledgement_target: Immediate

  - id: SEV-2
    name: High
    criteria:
      - Tài khoản đặc quyền có dấu hiệu bị chiếm
      - Dịch vụ quan trọng bị ảnh hưởng đáng kể
      - Control trọng yếu bị vô hiệu hoặc có dấu hiệu bị vượt qua
    escalation_target:
      - Incident response lead
      - Security manager
      - Service owner
    acknowledgement_target: 15 minutes

  - id: SEV-3
    name: Moderate
    criteria:
      - Phạm vi giới hạn và có thể quản lý bởi nhóm chuyên môn
      - Chưa có dấu hiệu ảnh hưởng nghiêm trọng
    escalation_target:
      - SOC lead
      - Relevant technical owner
    acknowledgement_target: 1 business hour

  - id: SEV-4
    name: Low
    criteria:
      - Tác động thấp hoặc cảnh báo đã được xác minh
    escalation_target:
      - SOC queue
    acknowledgement_target: 1 business day

triggers:
  - trigger_id: TRG-PRIV-01
    description: Dấu hiệu truy cập trái phép dữ liệu nhạy cảm
    minimum_severity: SEV-2
    immediate_escalation: true
    notify:
      - Incident response
      - Data owner
      - Privacy and legal contact

  - trigger_id: TRG-PRIV-02
    description: Tác động diện rộng hoặc nhiều dịch vụ trọng yếu
    minimum_severity: SEV-1
    immediate_escalation: true
    notify:
      - Incident commander
      - Executive sponsor
      - Crisis lead

  - trigger_id: TRG-VENDOR-01
    description: Vendor thông báo sự cố ảnh hưởng dịch vụ hoặc dữ liệu
    minimum_severity: SEV-2
    immediate_escalation: true
    notify:
      - Vendor manager
      - Service owner
      - Third-party risk owner

escalation_rules:
  no_acknowledgement:
    action:
      - Retry through approved backup channel
      - Contact designated alternate
      - Escalate to next management level
    log_required: true
  disagreement:
    interim_severity: Use cautious assessment based on potential impact
    decision_owner: Incident commander or delegated authority
  downgrade:
    approval_required: true
    evidence_required: true

communication:
  primary_record: Incident management system
  emergency_channel: Approved on-call paging service
  backup_channel: Approved emergency contact procedure
  external_statement_approval:
    - Legal
    - Privacy or compliance
    - Authorized executive or spokesperson

records:
  required_fields:
    - incident_id
    - detected_at
    - severity_and_rationale
    - escalation_trigger
    - sender_and_recipient
    - channel_and_acknowledgement_time
    - information_handed_over
    - decisions_and_approvals
    - next_update

review:
  next_review_date: 2027-12-03
  triggers:
    - Major incident
    - Failed escalation or missed acknowledgement
    - Organizational or service change
    - Regulatory or contractual change
~~~

Không dùng trực tiếp các thời hạn minh họa làm cam kết vận hành. Danh bạ, số liên hệ, kênh khẩn cấp và người thay thế cần được quản lý trong hệ thống nội bộ có kiểm soát quyền truy cập.

## 20. Bằng chứng cần lưu cho hoạt động escalation

Để chứng minh chính sách được thực hiện, tổ chức nên lưu:

- Incident record và thời điểm phát hiện.
- Severity, rationale và lịch sử thay đổi mức độ.
- Trigger đã kích hoạt và căn cứ đánh giá.
- Thời điểm gửi, người gửi, người nhận, kênh và xác nhận tiếp nhận.
- Nội dung bàn giao và bằng chứng tham chiếu.
- Lần gọi lại, kênh dự phòng và chuyển cấp khi không phản hồi.
- Quyết định, người phê duyệt và lý do.
- Biên bản họp, nhịp cập nhật và action owner.
- Thông báo vendor, khách hàng hoặc cơ quan theo quy trình.
- Quyết định hạ mức, đóng escalation và hậu kiểm.

Hồ sơ phải có timestamp thống nhất hoặc ghi rõ múi giờ, kiểm soát truy cập và thời hạn lưu giữ. Bằng chứng cần bảo vệ tính toàn vẹn và chuỗi quản lý khi có yêu cầu điều tra hoặc pháp lý.

## 21. Kiểm thử và duy trì escalation policy

Chính sách chỉ hữu ích khi người trực có thể sử dụng trong điều kiện thực tế. Tổ chức nên kiểm tra:

- Danh bạ trực có đúng và cập nhật không?
- Người nhận có xác nhận qua kênh chính và dự phòng không?
- Người thay thế có đủ quyền và thông tin không?
- Trigger có dễ hiểu và áp dụng nhất quán không?
- Các nhóm có hiểu vai trò và quyền quyết định không?
- Kênh liên lạc có hoạt động khi hệ thống chính bị ảnh hưởng không?
- Thông tin bàn giao có đủ để nhóm tiếp nhận hành động không?
- Quy trình thông báo bên ngoài có đúng người phê duyệt không?

Các hình thức kiểm thử:

- Tabletop exercise với tình huống giả định.
- Kiểm tra danh bạ và xác nhận trực định kỳ.
- Diễn tập kỹ thuật có kiểm soát theo playbook.
- Kiểm thử kênh dự phòng và cơ chế paging.
- Rà soát hồ sơ sau sự cố thật.

Không thực hiện diễn tập gây ảnh hưởng production nếu chưa có phê duyệt, phạm vi, kế hoạch an toàn và phương án dừng. Kết quả kiểm thử cần tạo action để sửa danh bạ, trigger, thời hạn, RACI hoặc playbook.

### 21.1. Chỉ số đánh giá

- **Time to acknowledge:** thời gian từ khi gửi escalation đến khi người nhận xác nhận.
- **Time to engage:** thời gian đến khi nhóm chuyên môn bắt đầu tham gia.
- **Escalation compliance:** tỷ lệ escalation đáp ứng quy tắc và thời hạn nội bộ.
- **Missed escalation:** số trường hợp trigger đạt nhưng không chuyển cấp đúng lúc.
- **False escalation:** số lần chuyển cấp không cần thiết theo tiêu chí đã định; cần phân tích nguyên nhân, không khuyến khích hạ mức tùy tiện.
- **Unreachable contact:** số lần người nhận hoặc kênh không liên lạc được.
- **Handover completeness:** tỷ lệ hồ sơ bàn giao đủ trường thông tin.
- **Repeated escalation failure:** số lỗi chuyển cấp tái diễn.

Chỉ số cần phân tầng theo severity và thời gian hoạt động. Không dùng KPI để khuyến khích nhóm trì hoãn escalation hoặc hạ severity nhằm đạt mục tiêu.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ chuyển cấp sau khi xác định đầy đủ nguyên nhân | Mất thời gian trong khi tác động có thể tăng | Chuyển cấp sớm khi trigger nghiêm trọng xuất hiện, ghi rõ mức độ chưa chắc chắn |
| Severity chỉ dựa vào điểm công cụ | Bỏ qua dữ liệu, nghiệp vụ và phạm vi thực tế | Đánh giá nhiều chiều và có người xác nhận |
| Ma trận chỉ ghi tên nhóm | Không biết liên hệ ai hoặc ai thay thế | Duy trì danh bạ trực, kênh và quyền quyết định |
| Không có quy tắc khi người nhận im lặng | Incident bị mắc kẹt ở một tuyến | Đặt thời hạn xác nhận, kênh dự phòng và tuyến thay thế |
| Nhầm severity với priority | Xếp mức không nhất quán | Ghi riêng mức nghiêm trọng và thứ tự xử lý |
| Không chỉ định incident commander | Nhiều nhóm đưa ra chỉ đạo xung đột | Chỉ định một đầu mối điều phối |
| Chia sẻ thông tin quá rộng | Tăng nguy cơ lộ dữ liệu và bằng chứng | Áp dụng need-to-know và kênh được phê duyệt |
| Để nhóm kỹ thuật tự quyết định thông báo bên ngoài | Có thể vi phạm thẩm quyền hoặc nghĩa vụ | Phối hợp legal/privacy/compliance và người phát ngôn |
| Hạ mức khi chưa đủ bằng chứng | Nguy cơ bỏ sót tác động còn tồn tại | Đặt điều kiện de-escalation và yêu cầu phê duyệt |
| Không lưu thời điểm bàn giao | Không chứng minh được SLA và trách nhiệm | Ghi timestamp, người gửi/nhận và acknowledgement |
| Không kiểm thử danh bạ | Kênh và người trực có thể không hoạt động khi cần | Kiểm tra định kỳ và diễn tập |
| Không cập nhật sau sự cố | Lỗi quy trình lặp lại | Đưa bài học thành action có owner và thời hạn |

## 23. Bài tập thực hành

Một tổ chức nhận thông báo từ nhà cung cấp cloud rằng một thành phần dịch vụ quản trị có dấu hiệu bị truy cập trái phép. Vendor đang điều tra và chưa xác nhận dữ liệu của khách hàng có bị ảnh hưởng hay không. Cùng thời điểm, SOC nội bộ ghi nhận một số thay đổi quyền bất thường trên tài khoản tích hợp với dịch vụ này. Dịch vụ hỗ trợ nhiều quy trình nghiệp vụ quan trọng.

Hãy xây dựng cách áp dụng escalation policy:

1. Xác định đây là event, alert hay incident ở từng nguồn thông tin và lý do.
2. Nêu các trigger cần chuyển cấp ngay.
3. Đề xuất severity ban đầu và những dữ kiện cần để xác nhận hoặc điều chỉnh.
4. Xác định nhóm L1, L2, L3 và lãnh đạo cần tham gia.
5. Xây dựng thông tin bàn giao giữa SOC, cloud team, vendor manager và service owner.
6. Xác định cách xử lý nếu vendor hoặc người nhận nội bộ không phản hồi đúng hạn.
7. Nêu các câu hỏi cần pháp chế/privacy xác minh trước khi quyết định thông báo bên ngoài.
8. Xác định điều kiện hạ mức, bằng chứng và người phê duyệt.
9. Đề xuất bài học và chỉ số để đánh giá chất lượng escalation sau sự cố.

**Gợi ý phân tích:** Thông báo vendor và thay đổi quyền bất thường là các dấu hiệu cần liên kết để đánh giá thành một incident tiềm tàng. Do dịch vụ quan trọng và có dấu hiệu liên quan quyền truy cập, cần chuyển ngay cho incident response, cloud/IAM, vendor manager, service owner và incident manager; không chờ vendor kết luận toàn bộ. Severity ban đầu cần dựa trên phạm vi dịch vụ, quyền bị thay đổi, dữ liệu có thể truy cập và mức gián đoạn; ghi rõ thông tin chưa xác minh. Nếu người nhận không phản hồi, dùng kênh dự phòng và chuyển cấp theo ma trận. Legal/privacy xác định vai trò, dữ liệu, khu vực, nghĩa vụ hợp đồng và thời hạn thông báo áp dụng. Chỉ hạ mức khi phạm vi được hiểu, hành động giới hạn thiệt hại có hiệu lực, không còn trigger nghiêm trọng và người có thẩm quyền phê duyệt. Sau sự cố, đánh giá thời gian vendor thông báo, time to acknowledge, chất lượng bàn giao và các điểm nghẽn trong danh bạ.

## 24. Checklist trước khi ban hành escalation policy

- [ ] Phạm vi dịch vụ, dữ liệu, đơn vị và vendor được xác định.
- [ ] Event, alert, incident, major incident và crisis được phân biệt.
- [ ] Severity có tiêu chí và ví dụ phù hợp với tổ chức.
- [ ] Trigger theo tác động, năng lực, quyền hạn và nghĩa vụ được nêu rõ.
- [ ] Functional, hierarchical, external và emergency escalation được quy định.
- [ ] Thời hạn xác nhận, bắt đầu xử lý và cập nhật được phê duyệt.
- [ ] Có quy tắc khi người nhận không phản hồi hoặc không liên lạc được.
- [ ] Escalation matrix có người nhận, người thay thế, kênh và quyền quyết định.
- [ ] Nội dung bàn giao tối thiểu được chuẩn hóa.
- [ ] Incident commander và các vai trò hỗ trợ được phân công.
- [ ] Quy trình thông báo khách hàng/cơ quan được legal/privacy/compliance rà soát.
- [ ] Kênh liên lạc chính và dự phòng được bảo vệ và kiểm thử.
- [ ] Điều kiện hạ mức và đóng escalation được xác định.
- [ ] Bằng chứng, timestamp và lịch sử quyết định được lưu.
- [ ] Danh bạ, SLA, playbook và policy có owner, phiên bản và lịch rà soát.
- [ ] Có kế hoạch diễn tập, chỉ số đo lường và cải tiến sau sự cố.

## 25. Kết luận

Escalation policy xác định khi nào sự cố phải được chuyển đến tuyến chuyên môn, quản lý hoặc lãnh đạo có thẩm quyền, ai tiếp nhận, cần phản hồi trong thời hạn nào và thông tin gì phải được bàn giao. Một chính sách hiệu quả cần có tiêu chí severity và trigger rõ ràng, ma trận người nhận cùng người thay thế, quy tắc xử lý khi không phản hồi, quyền quyết định, kênh liên lạc an toàn và hồ sơ truy vết. Khi chính sách được kiểm thử, cập nhật theo thay đổi tổ chức và rút kinh nghiệm từ sự cố, tổ chức có thể rút ngắn thời gian phản ứng, điều phối nguồn lực đúng lúc và quản lý tác động cùng rủi ro còn lại một cách có trách nhiệm.
