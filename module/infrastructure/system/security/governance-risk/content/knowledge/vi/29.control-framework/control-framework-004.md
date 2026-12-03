# Detective control

## Mở đầu: phát hiện kịp thời để tổ chức có thể hành động

Một nhân viên đăng nhập vào hệ thống quản lý dữ liệu khách hàng lúc nửa đêm từ một địa điểm chưa từng xuất hiện trong lịch sử truy cập. Bản thân lần đăng nhập có thể hợp lệ: nhân viên đang đi công tác hoặc sử dụng mạng mới. Nhưng nếu tài khoản này tiếp tục tải xuống hàng nghìn hồ sơ trong vài phút, thay đổi quyền truy cập và tạo một phiên đăng nhập mới, chuỗi hành vi có thể cho thấy tài khoản đã bị chiếm đoạt. Nếu tổ chức chỉ lưu nhật ký mà không có quy tắc phát hiện, người vận hành có thể không nhận ra dấu hiệu bất thường. Nếu cảnh báo được tạo nhưng không có người tiếp nhận, sự kiện vẫn có thể kéo dài. Nếu cảnh báo được phát hiện, phân loại và chuyển đến đúng nhóm ứng phó kịp thời, tổ chức có cơ hội giới hạn phạm vi truy cập, bảo toàn bằng chứng và giảm hậu quả.

**Detective control (kiểm soát phát hiện)** là biện pháp được thiết kế để nhận biết, xác định hoặc báo hiệu một sự kiện, sai lệch, hành vi hay trạng thái không phù hợp đã xảy ra hoặc đang diễn ra. Kiểm soát phát hiện giúp tổ chức nhận ra rằng một rủi ro có thể đã hiện thực hóa, một kiểm soát khác không hoạt động như dự kiến hoặc một điều kiện cần được điều tra.

Trong module **SECURITY_GOVERNANCE_RISK**, detective control là một thành phần của khung kiểm soát giúp theo dõi mức phơi nhiễm và phát hiện dấu hiệu rủi ro trong hoạt động. Kiểm soát này có thể dựa trên nhật ký, cảnh báo kỹ thuật, đối chiếu dữ liệu, rà soát thủ công, giám sát giao dịch hoặc kiểm tra độc lập. Giá trị của nó phụ thuộc vào việc phát hiện đúng, đủ nhanh, có người chịu trách nhiệm và có quy trình xử lý tiếp theo.

Một cảnh báo không tự động chứng minh có sự cố; một bản ghi nhật ký cũng không tự động chứng minh tổ chức đã phát hiện. Kiểm soát phát hiện chỉ có hiệu lực khi nó nhận biết được điều kiện cần quan sát, chuyển tín hiệu đến đúng người hoặc hệ thống và tạo ra bằng chứng để xử lý, đánh giá và cải thiện.

## 1. Detective control là gì?

Detective control là kiểm soát nhằm nhận diện một sự kiện hoặc sai lệch sau khi nó bắt đầu xảy ra hoặc sau khi một điều kiện không phù hợp đã xuất hiện. Kiểm soát có thể hoạt động liên tục, theo lịch, theo mẫu hoặc khi có một điều kiện kích hoạt.

Ví dụ trong an toàn thông tin:

- SIEM phát hiện nhiều lần đăng nhập thất bại rồi có một lần đăng nhập thành công từ cùng một tài khoản.
- EDR cảnh báo tiến trình có hành vi bất thường trên máy trạm.
- DLP nhận diện việc gửi tệp chứa dữ liệu nhạy cảm đến địa chỉ không được phép.
- Nhóm IAM rà soát định kỳ và phát hiện tài khoản nhân viên đã chuyển bộ phận nhưng vẫn giữ quyền cũ.
- Nhóm tài chính đối chiếu số dư hoặc giao dịch và phát hiện bản ghi bị thay đổi bất thường.
- Nhóm vận hành kiểm tra nhật ký sao lưu và phát hiện một số bản sao lưu thất bại liên tiếp.
- Nhóm quản lý nhà cung cấp rà soát báo cáo dịch vụ và phát hiện thời gian gián đoạn vượt cam kết.

Một detective control thường gồm nhiều thành phần:

1. **Đối tượng quan sát:** hệ thống, tài khoản, dữ liệu, giao dịch, quy trình hoặc trạng thái cần theo dõi.
2. **Nguồn bằng chứng:** nhật ký, telemetry, báo cáo, kết quả đối chiếu hoặc hồ sơ kiểm tra.
3. **Tiêu chí phát hiện:** điều kiện, ngưỡng, mẫu hành vi hoặc quy tắc xác định sai lệch.
4. **Cơ chế thông báo:** cảnh báo, ticket, báo cáo ngoại lệ hoặc thông báo cho người chịu trách nhiệm.
5. **Quy trình phân loại và xử lý:** xác minh, điều tra, chuyển cấp, khắc phục hoặc đóng cảnh báo.
6. **Bằng chứng vận hành:** dữ liệu đầu vào, kết quả phát hiện, thời điểm, người tiếp nhận và hành động.

Nếu thiếu một thành phần quan trọng, kiểm soát có thể tạo ra cảm giác an toàn mà không giúp tổ chức nhận biết và xử lý rủi ro đúng lúc.

## 2. Phân biệt detective control với preventive và corrective control

Trong khung kiểm soát, preventive, detective và corrective mô tả các mục tiêu khác nhau. Chúng thường bổ trợ nhau trong một chuỗi bảo vệ.

| Loại kiểm soát | Mục tiêu chính | Câu hỏi | Ví dụ |
| --- | --- | --- | --- |
| Preventive control | Ngăn sự kiện xảy ra hoặc làm giảm khả năng xảy ra | Làm thế nào để ngăn hành vi hoặc sai lệch? | MFA, quyền tối thiểu, phê duyệt trước khi thay đổi |
| Detective control | Nhận biết sự kiện hoặc sai lệch đã xảy ra/đang diễn ra | Làm thế nào để biết điều bất thường đã xuất hiện? | Cảnh báo đăng nhập bất thường, rà soát nhật ký, đối chiếu giao dịch |
| Corrective control | Khắc phục nguyên nhân hoặc phục hồi sau sự kiện | Làm thế nào để sửa và đưa hoạt động về trạng thái phù hợp? | Thu hồi quyền, vá lỗi, khôi phục dữ liệu, sửa cấu hình |

Ví dụ, MFA là kiểm soát phòng ngừa nhằm giảm khả năng tài khoản bị chiếm đoạt bằng mật khẩu đơn lẻ. Hệ thống giám sát đăng nhập bất thường là kiểm soát phát hiện. Quy trình khóa tài khoản, thu hồi phiên và đặt lại thông tin xác thực là hành động khắc phục hoặc ứng phó. Ba hoạt động cần liên kết với nhau nhưng không nên được ghi nhận như một kiểm soát duy nhất nếu mục tiêu, owner và bằng chứng khác nhau.

### 2.1. Phát hiện không đồng nghĩa với ngăn chặn

Detective control thường nhận biết sự kiện sau khi một hành vi đã bắt đầu. Nó không nhất thiết ngăn được lần truy cập đầu tiên, giao dịch sai đầu tiên hoặc dữ liệu đầu tiên bị xem trái phép.

Tuy nhiên, phát hiện kịp thời có thể hạn chế hậu quả nếu kết quả phát hiện kích hoạt hành động phù hợp. Ví dụ, phát hiện sớm tài khoản bị chiếm đoạt và khóa phiên có thể ngăn kẻ tấn công tiếp tục truy cập nhiều hệ thống. Khả năng giảm impact này phụ thuộc vào tốc độ phát hiện, thời gian phản ứng, quyền xử lý và khả năng cô lập.

### 2.2. Phát hiện và giám sát liên tục

Giám sát liên tục là một cách tổ chức hoạt động theo dõi. Detective control có thể được thực hiện liên tục bằng công cụ hoặc theo chu kỳ bằng con người. Một cuộc rà soát quyền truy cập hàng quý vẫn là kiểm soát phát hiện, dù không hoạt động theo thời gian thực.

Không nên dùng cụm từ “giám sát liên tục” nếu nguồn dữ liệu chỉ được xem xét theo lịch hoặc cảnh báo có độ trễ lớn. Mô tả cần phản ánh đúng tần suất và phạm vi thực tế.

## 3. Vai trò của detective control trong quản trị rủi ro

**Phát hiện sự kiện sớm.** Kiểm soát giúp tổ chức nhận ra hành vi bất thường, lỗi, vi phạm hoặc suy giảm kiểm soát trước khi hậu quả lan rộng.

**Xác minh kiểm soát phòng ngừa.** Dữ liệu phát hiện có thể cho biết kiểm soát phòng ngừa có bị bỏ qua, thất bại hoặc có ngoại lệ không.

**Giới hạn hậu quả.** Khi cảnh báo được xử lý nhanh, tổ chức có thể khóa tài khoản, cô lập thiết bị, dừng giao dịch hoặc kích hoạt ứng phó.

**Cung cấp dữ liệu cho đánh giá rủi ro.** Sự kiện, near miss và xu hướng cảnh báo có thể làm thay đổi đánh giá likelihood, impact và residual risk.

**Hỗ trợ tuân thủ và trách nhiệm giải trình.** Nhật ký, báo cáo rà soát và hồ sơ cảnh báo cho thấy tổ chức đã theo dõi yêu cầu nào, trong phạm vi nào và xử lý sai lệch ra sao.

**Tìm ra vấn đề có tính hệ thống.** Nhiều cảnh báo cùng loại có thể cho thấy quy trình yếu, cấu hình sai lặp lại hoặc kiểm soát phòng ngừa chưa phù hợp.

Detective control không thay thế preventive control. Nếu một loại sự kiện lặp lại thường xuyên, tổ chức cần phân tích nguyên nhân và xem xét ngăn sự kiện từ đầu thay vì chỉ tăng số lượng cảnh báo.

## 4. Các dạng detective control

Detective control có thể được phân loại theo cách thực hiện, nguồn dữ liệu và loại sự kiện cần phát hiện. Một kiểm soát có thể thuộc nhiều nhóm.

### 4.1. Phát hiện tự động bằng công nghệ

Hệ thống tự động thu thập dữ liệu và so sánh với quy tắc, ngưỡng hoặc mô hình:

- SIEM tương quan nhật ký từ nhiều nguồn.
- EDR phát hiện hành vi bất thường trên thiết bị đầu cuối.
- NDR nhận diện lưu lượng mạng đáng ngờ.
- DLP phát hiện dữ liệu nhạy cảm được chia sẻ hoặc truyền ra ngoài.
- IAM/PAM cảnh báo thay đổi quyền hoặc sử dụng tài khoản đặc quyền bất thường.
- Giám sát cơ sở dữ liệu phát hiện truy vấn hoặc thay đổi bất thường.
- Giám sát cấu hình phát hiện tài nguyên đám mây bị mở quyền ngoài tiêu chuẩn.

Ưu điểm là tốc độ, khả năng xử lý khối lượng lớn và tính lặp lại. Hạn chế có thể gồm dữ liệu thiếu, quy tắc không phù hợp, cảnh báo sai, phụ thuộc vào cấu hình và thiếu người xử lý.

### 4.2. Rà soát thủ công

Người có trách nhiệm kiểm tra hồ sơ hoặc dữ liệu theo lịch hoặc khi có yêu cầu:

- Rà soát quyền truy cập.
- Kiểm tra mẫu giao dịch.
- Kiểm tra nhật ký quản trị.
- Rà soát thay đổi cấu hình.
- Kiểm tra hồ sơ nhà cung cấp.
- Xem xét các ngoại lệ và hành động quá hạn.

Rà soát thủ công có thể nhận ra bối cảnh mà công cụ chưa hiểu, nhưng phụ thuộc năng lực, tính độc lập, phạm vi mẫu và chất lượng tài liệu.

### 4.3. Đối chiếu và phát hiện sai lệch

Đối chiếu so sánh hai hoặc nhiều nguồn dữ liệu độc lập để phát hiện chênh lệch:

- Đối chiếu tài khoản trong IAM với danh sách nhân sự đang làm việc.
- Đối chiếu giao dịch trong hệ thống nghiệp vụ với sổ kế toán.
- Đối chiếu cấu hình thực tế với baseline đã phê duyệt.
- Đối chiếu danh sách tài sản với dữ liệu quét mạng.
- Đối chiếu bản sao lưu dự kiến với kết quả sao lưu thực tế.

Đối chiếu có giá trị khi hai nguồn có định nghĩa và thời điểm tương thích. Nếu dữ liệu trễ hoặc khác khóa định danh, chênh lệch có thể xuất hiện giả hoặc bị bỏ sót.

### 4.4. Kiểm tra độc lập và đánh giá định kỳ

Một nhóm độc lập hoặc người không trực tiếp vận hành kiểm soát có thể kiểm tra mẫu, xác minh hồ sơ hoặc đánh giá việc tuân thủ. Ví dụ:

- Kiểm toán nội bộ kiểm tra bằng chứng rà soát quyền.
- Nhóm bảo mật đánh giá cấu hình theo baseline.
- Bộ phận tuân thủ kiểm tra mẫu hồ sơ xử lý dữ liệu.
- Đơn vị quản lý chất lượng kiểm tra việc hoàn tất các bước phê duyệt.

Tính độc lập cần được xác định theo mục tiêu kiểm tra và mô hình phân công. Người thực hiện kiểm tra không nên tự xác nhận công việc của chính mình khi cần bảo đảm độc lập.

### 4.5. Phát hiện qua báo cáo và phản ánh

Một số sai lệch được nhận biết qua báo cáo của người dùng, khách hàng, nhà cung cấp hoặc nhân viên:

- Người dùng báo cáo email lừa đảo.
- Khách hàng phản ánh giao dịch không nhận diện.
- Nhân viên báo cáo mất thiết bị hoặc gửi nhầm dữ liệu.
- Nhà cung cấp thông báo sự cố ảnh hưởng đến dịch vụ.
- Bộ phận vận hành báo cáo quy trình thủ công không khớp.

Kênh báo cáo cần dễ tiếp cận, có hướng dẫn và không tạo rào cản không cần thiết. Tổ chức cần bảo vệ thông tin người báo cáo và xử lý phản ánh theo quy trình.

## 5. Thiết kế detective control theo mục tiêu phát hiện

Một kiểm soát phát hiện tốt bắt đầu từ mục tiêu rõ ràng. “Theo dõi hệ thống” quá rộng để đánh giá hiệu lực. Cần xác định sự kiện nào phải được nhận biết, bằng dữ liệu nào, trong thời gian nào và ai cần nhận kết quả.

### 5.1. Xác định kịch bản rủi ro

Bắt đầu từ kịch bản nguyên nhân – sự kiện – tác động:

> Do tài khoản đặc quyền có thể bị lạm dụng, người không được phép có thể truy cập dữ liệu khách hàng và xuất dữ liệu với số lượng lớn, dẫn đến tiết lộ thông tin và nghĩa vụ xử lý sự cố.

Từ kịch bản này, tổ chức có thể xác định dấu hiệu cần phát hiện:

- Đăng nhập đặc quyền từ vị trí hoặc thiết bị bất thường.
- Sử dụng tài khoản ngoài giờ hoặc ngoài nhiệm vụ.
- Thay đổi quyền hoặc tạo tài khoản mới không có phê duyệt.
- Truy vấn hoặc xuất dữ liệu vượt mức sử dụng thông thường.
- Tắt hoặc thay đổi cấu hình ghi nhật ký.
- Truy cập nhiều kho dữ liệu trong thời gian ngắn.

### 5.2. Xác định mục tiêu kiểm soát

Mục tiêu nên mô tả kết quả mong đợi, ví dụ:

“Các hoạt động sử dụng tài khoản đặc quyền có rủi ro cao trên hệ thống CRM được ghi nhận, phát hiện và chuyển đến nhóm chịu trách nhiệm trong thời hạn quy định để xác minh và xử lý.”

Mục tiêu này cụ thể hơn “giám sát tài khoản quản trị” vì nêu đối tượng, hoạt động, kết quả và yêu cầu chuyển xử lý.

### 5.3. Xác định phạm vi và nguồn dữ liệu

Cần nêu:

- Hệ thống, tài khoản, dữ liệu và địa điểm thuộc phạm vi.
- Loại sự kiện cần theo dõi.
- Nguồn nhật ký hoặc báo cáo.
- Trường dữ liệu tối thiểu cần có.
- Tần suất thu thập và độ trễ cho phép.
- Khoảng thời gian lưu giữ và cách truy xuất bằng chứng.
- Các hệ thống hoặc tài khoản chưa được bao phủ.

Nếu nguồn dữ liệu không ghi nhận một hoạt động, quy tắc phát hiện không thể nhận biết hoạt động đó. Vì vậy, phạm vi telemetry là một phần của thiết kế kiểm soát.

### 5.4. Xác định tiêu chí phát hiện

Tiêu chí có thể dựa trên:

- Ngưỡng số lượng hoặc tốc độ.
- Mẫu hành vi hoặc chuỗi sự kiện.
- So sánh với baseline.
- Danh sách cho phép hoặc danh sách hạn chế.
- Quy tắc đối chiếu giữa nhiều nguồn.
- Điều kiện thời gian, địa điểm, tài khoản hoặc loại dữ liệu.

Ngưỡng cần được kiểm tra với dữ liệu thực tế. Ngưỡng quá thấp tạo nhiều cảnh báo không hữu ích; ngưỡng quá cao có thể bỏ sót hành vi bất thường. Cần có owner và quy trình thay đổi quy tắc.

### 5.5. Xác định người nhận và hành động tiếp theo

Mỗi cảnh báo cần có:

- Nhóm hoặc vai trò tiếp nhận.
- Mức độ ưu tiên và thời hạn phản hồi.
- Hướng dẫn phân loại và xác minh.
- Điều kiện chuyển cấp.
- Quyền thực hiện hành động ban đầu.
- Cách ghi nhận kết quả và đóng cảnh báo.

Một cảnh báo không có người nhận, không có thời hạn hoặc không có quy trình xử lý sẽ không tạo ra năng lực phát hiện hữu hiệu.

## 6. Nguồn telemetry và chất lượng dữ liệu

Telemetry là dữ liệu quan sát được tạo ra từ hệ thống, thiết bị, ứng dụng, mạng hoặc quy trình. Detective control phụ thuộc vào chất lượng và độ bao phủ của nguồn dữ liệu.

### 6.1. Các nguồn phổ biến

| Nguồn | Dữ liệu quan sát | Ví dụ phát hiện |
| --- | --- | --- |
| IAM/Directory | Đăng nhập, thay đổi tài khoản, nhóm và quyền | Tài khoản bị khóa/mở bất thường, quyền tăng ngoài phê duyệt |
| PAM | Phiên đặc quyền, phê duyệt và lệnh quản trị | Phiên truy cập ngoài thời gian hoặc không có ticket |
| EDR | Tiến trình, hành vi tệp và thiết bị | Hành vi mã hóa hoặc thực thi đáng ngờ |
| SIEM | Nhật ký tương quan nhiều nguồn | Chuỗi đăng nhập, thay đổi quyền và xuất dữ liệu bất thường |
| Firewall/Proxy/DNS | Kết nối mạng và truy cập tên miền | Kết nối đến đích không phù hợp hoặc lưu lượng bất thường |
| DLP | Nội dung hoặc thuộc tính dữ liệu được truyền | Chia sẻ dữ liệu nhạy cảm sai kênh |
| Database audit | Truy vấn, thay đổi và quyền truy cập dữ liệu | Đọc hoặc sửa lượng lớn bản ghi |
| Cloud audit/configuration | Thay đổi tài nguyên và quyền trên nền tảng đám mây | Kho lưu trữ bị mở công khai |
| ITSM/Change management | Ticket, thay đổi, phê duyệt và sự cố | Thay đổi sản xuất không có phê duyệt |
| HR/IAM feed | Trạng thái nhân sự và quyền | Tài khoản còn hoạt động sau khi nhân viên rời tổ chức |
| Finance/ERP | Giao dịch, đối chiếu và phê duyệt | Giao dịch trùng hoặc sai lệch giá trị |

### 6.2. Các yêu cầu chất lượng dữ liệu

- **Đầy đủ:** nguồn ghi nhận đủ hệ thống, tài khoản và loại sự kiện trong phạm vi.
- **Chính xác:** trường dữ liệu phản ánh đúng sự kiện và danh tính.
- **Kịp thời:** dữ liệu đến hệ thống giám sát trong độ trễ chấp nhận được.
- **Nhất quán:** thời gian, định dạng, mã tài sản và định danh được chuẩn hóa.
- **Có thể truy xuất:** biết nguồn, thời điểm và quá trình biến đổi.
- **Toàn vẹn:** nhật ký được bảo vệ khỏi sửa đổi hoặc xóa trái phép.
- **Sẵn sàng:** dữ liệu có thể truy cập khi cần điều tra hoặc kiểm tra.

### 6.3. Đồng bộ thời gian

Nếu các hệ thống ghi thời gian khác nhau, việc ghép chuỗi sự kiện có thể sai. Tổ chức cần đồng bộ thời gian, lưu múi giờ hoặc chuẩn hóa timestamp và giám sát tình trạng đồng bộ. Khi điều tra, phải biết thời gian trong nhật ký là thời gian máy nguồn, thời gian nhận log hay thời gian xử lý.

### 6.4. Phát hiện khi nguồn dữ liệu bị mất

Không có cảnh báo không đồng nghĩa không có sự kiện. Nguồn log có thể ngừng gửi, cảm biến có thể bị tắt hoặc dữ liệu có thể bị mất. Cần có kiểm soát phát hiện tình trạng mất telemetry, chẳng hạn cảnh báo khi nguồn không gửi dữ liệu trong khoảng thời gian dự kiến, kiểm tra heartbeat và đối chiếu số lượng bản ghi.

## 7. Quy tắc phát hiện và chất lượng cảnh báo

Một quy tắc phát hiện chuyển dữ liệu thành tín hiệu cần xem xét. Quy tắc cần đủ nhạy để nhận biết sự kiện quan trọng nhưng đủ chính xác để người xử lý không bị quá tải.

### 7.1. Loại quy tắc thường gặp

- **Threshold-based:** cảnh báo khi giá trị vượt ngưỡng, như số lần đăng nhập thất bại.
- **Pattern-based:** nhận diện một mẫu hoặc chuỗi hành vi đã biết.
- **Correlation-based:** kết hợp nhiều sự kiện từ các nguồn khác nhau.
- **Baseline/anomaly-based:** phát hiện sai khác so với hành vi bình thường.
- **Reconciliation-based:** phát hiện chênh lệch giữa hai nguồn dữ liệu.
- **Policy-violation-based:** nhận diện hoạt động không đáp ứng quy định.

Không có loại quy tắc nào phù hợp với mọi kịch bản. Quy tắc dựa trên ngưỡng dễ giải thích nhưng có thể bỏ sót hành vi chậm và phân tán. Phát hiện bất thường có thể nhận ra mẫu mới nhưng dễ tạo cảnh báo khó giải thích.

### 7.2. False positive và false negative

**False positive (dương tính giả)** là cảnh báo được kích hoạt nhưng sau xác minh không có sự kiện hoặc sai lệch cần xử lý theo tiêu chí. **False negative (âm tính giả)** là sự kiện cần phát hiện nhưng kiểm soát không tạo tín hiệu.

| Trường hợp | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| True positive | Có sự kiện cần phát hiện và kiểm soát phát hiện được | Có cơ hội xử lý theo quy trình |
| False positive | Không có sự kiện cần xử lý nhưng có cảnh báo | Tốn thời gian triage, tăng nhiễu |
| False negative | Có sự kiện nhưng kiểm soát bỏ sót | Sự kiện có thể kéo dài hoặc gây hậu quả |
| True negative | Không có sự kiện và không có cảnh báo | Không cần hành động thêm theo quy tắc đó |

Tổ chức cần cân bằng giữa khả năng phát hiện và số lượng cảnh báo sai. Với sự kiện có hậu quả rất nghiêm trọng, có thể chấp nhận ngưỡng cảnh báo nhạy hơn, nhưng phải có năng lực xác minh và xử lý.

### 7.3. Precision và recall

Trong đánh giá kỹ thuật, có thể dùng:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

Trong đó TP là số trường hợp phát hiện đúng, FP là cảnh báo sai và FN là sự kiện bị bỏ sót trong tập đánh giá đã xác định.

Precision cao cho thấy tỷ lệ cảnh báo đúng trong các cảnh báo được đánh giá cao. Recall cao cho thấy kiểm soát phát hiện được phần lớn sự kiện trong tập mẫu đã biết. Hai chỉ số phụ thuộc chất lượng nhãn và phạm vi dữ liệu kiểm thử; không thể khẳng định không có false negative chỉ vì chưa tìm thấy sự kiện bị bỏ sót.

### 7.4. Quản lý ngưỡng và quy tắc

Mỗi quy tắc nên có:

- Mục tiêu và kịch bản rủi ro liên quan.
- Nguồn dữ liệu và trường cần thiết.
- Logic, ngưỡng và phạm vi.
- Mức độ ưu tiên và điều kiện chuyển cấp.
- Chủ sở hữu quy tắc.
- Ngày triển khai, phiên bản và lịch rà soát.
- Kết quả kiểm thử và thay đổi đã phê duyệt.

Thay đổi ngưỡng cần có lý do và đánh giá tác động. Không nên tắt một quy tắc gây nhiều cảnh báo mà không tìm hiểu liệu cảnh báo sai đến từ dữ liệu, logic hay hoạt động thực tế.

## 8. Quy trình xử lý cảnh báo

Phát hiện chỉ là bước đầu. Tổ chức cần quy trình tiếp nhận, phân loại, xác minh, chuyển cấp và lưu kết quả.

### 8.1. Triage — phân loại ban đầu

Người tiếp nhận cần xác định:

- Cảnh báo đến từ nguồn nào và có đủ dữ liệu không?
- Tài sản, tài khoản hoặc dịch vụ nào liên quan?
- Mức độ quan trọng và phạm vi có thể bị ảnh hưởng?
- Đây là hoạt động hợp lệ, sai lệch vận hành hay dấu hiệu sự cố?
- Có cần hành động tức thời để bảo toàn bằng chứng hoặc giới hạn tác động không?

Triage không phải là điều tra toàn diện. Mục tiêu là xác định mức ưu tiên, người xử lý và hành động tiếp theo.

### 8.2. Xác minh và điều tra

Nhóm xử lý đối chiếu nguồn, kiểm tra hoạt động liên quan, xác định phạm vi và ghi lại bằng chứng. Cần phân biệt dữ kiện quan sát được với giả thuyết. Nếu có dấu hiệu sự cố, kích hoạt quy trình ứng phó sự cố tương ứng.

### 8.3. Chuyển cấp

Điều kiện chuyển cấp có thể gồm:

- Tài khoản đặc quyền hoặc tài sản trọng yếu bị ảnh hưởng.
- Có khả năng lộ dữ liệu nhạy cảm hoặc dữ liệu cá nhân.
- Sự kiện lan rộng hoặc chưa thể khống chế.
- Có dấu hiệu gian lận, phá hoại hoặc tấn công có chủ đích.
- Kiểm soát phát hiện hoặc nguồn log bị vô hiệu hóa.
- Thời gian xử lý vượt SLA.
- Có nghĩa vụ thông báo hoặc quyết định vượt thẩm quyền.

### 8.4. Hành động sau phát hiện

Hành động có thể gồm khóa tài khoản, thu hồi phiên, cô lập thiết bị, chặn luồng dữ liệu, dừng giao dịch, khôi phục cấu hình hoặc thông báo cho chủ sở hữu. Hành động cần theo quyền hạn và quy trình; không nên tự động thực hiện thao tác có thể làm gián đoạn dịch vụ trọng yếu nếu chưa có điều kiện được phê duyệt.

### 8.5. Đóng cảnh báo và cập nhật hồ sơ

Khi kết thúc xử lý, cần ghi:

- Kết quả xác minh.
- Sự kiện có thật hay cảnh báo sai.
- Tài sản và phạm vi ảnh hưởng.
- Hành động đã thực hiện.
- Thời gian phát hiện, tiếp nhận và xử lý.
- Nguyên nhân hoặc yếu tố góp phần nếu xác định được.
- Bằng chứng và liên kết hồ sơ sự cố/ticket.
- Hành động cải tiến hoặc thay đổi quy tắc cần thiết.

Không nên đóng cảnh báo chỉ vì đã gửi cho nhóm khác. Cần xác nhận bên nhận đã tiếp nhận hoặc có ticket theo dõi với owner.

## 9. Tốc độ phát hiện và khả năng giảm impact

Thời gian là yếu tố quan trọng đối với nhiều detective control. Một cảnh báo được tạo sau khi hậu quả đã hoàn tất có thể vẫn hữu ích cho điều tra, nhưng ít khả năng hạn chế tác động đang diễn ra.

Các mốc thời gian có thể theo dõi:

- **Time to detect:** thời gian từ khi sự kiện bắt đầu đến khi được phát hiện.
- **Time to acknowledge:** thời gian từ khi cảnh báo được tạo đến khi có người tiếp nhận.
- **Time to triage:** thời gian từ khi tiếp nhận đến khi phân loại và xác định bước xử lý.
- **Time to contain:** thời gian từ khi phát hiện đến khi giới hạn được sự kiện.
- **Time to recover:** thời gian từ khi xảy ra sự kiện đến khi dịch vụ được phục hồi theo tiêu chí.

Các định nghĩa cần thống nhất. Ví dụ, thời điểm phát hiện có thể là lúc công cụ tạo cảnh báo, lúc SOC xác nhận hoặc lúc tổ chức nhận ra sự kiện qua một nguồn khác. Báo cáo cần nêu mốc nào được sử dụng.

### 9.1. Phát hiện sớm có thể giảm hậu quả như thế nào?

Giả sử một tài khoản bị chiếm đoạt:

1. Hệ thống nhận diện đăng nhập bất thường.
2. Cảnh báo được chuyển đến SOC.
3. SOC xác minh tài khoản và hành vi.
4. Nhóm IAM thu hồi phiên và khóa thông tin xác thực.
5. Nhóm ứng phó kiểm tra dữ liệu đã truy cập.

Nếu chuỗi này hoàn tất trước khi dữ liệu bị xuất hoặc quyền bị mở rộng, hậu quả có thể được giới hạn. Nếu cảnh báo bị bỏ qua, sự kiện có thể kéo dài và impact tăng lên. Vì vậy, hiệu quả thực tế là kết quả của cả phát hiện lẫn khả năng phản ứng.

### 9.2. Giới hạn của thời gian trung bình

Thời gian trung bình có thể che giấu một số sự kiện kéo dài rất lâu. Nên xem trung vị, phân vị cao, số trường hợp vượt SLA và nhóm tài sản trọng yếu. Cần phân tích riêng các cảnh báo nghiêm trọng thay vì chỉ báo cáo một con số toàn tổ chức.

## 10. Thiết kế detective control theo vòng đời

Một kiểm soát phát hiện cần được thiết kế, triển khai, kiểm thử, vận hành và cải tiến.

### 10.1. Thiết kế

- Xác định rủi ro và sự kiện cần phát hiện.
- Xác định mục tiêu, phạm vi và nguồn dữ liệu.
- Định nghĩa tiêu chí, ngưỡng và logic.
- Xác định owner, người nhận và SLA.
- Xác định điều kiện chuyển cấp và hành động.
- Xác định bằng chứng cần lưu và thời hạn lưu.

### 10.2. Triển khai

- Kết nối nguồn dữ liệu.
- Kiểm tra phạm vi và tính đầy đủ.
- Cấu hình quy tắc và kênh cảnh báo.
- Phân quyền truy cập và quản lý thay đổi.
- Thiết lập lịch trực, người nhận và phương án dự phòng.
- Tài liệu hóa hướng dẫn xử lý.

### 10.3. Kiểm thử trước vận hành

- Dùng tình huống kiểm thử được phê duyệt để xác nhận quy tắc tạo cảnh báo.
- Kiểm tra cảnh báo đến đúng nhóm và đúng mức ưu tiên.
- Xác minh timestamp, tài sản và thông tin ngữ cảnh.
- Kiểm tra khi nguồn dữ liệu ngừng gửi hoặc trường dữ liệu bị thiếu.
- Đánh giá cảnh báo sai và trường hợp có thể bị bỏ sót.
- Kiểm tra quyền truy cập, lưu giữ và bảo vệ bằng chứng.

### 10.4. Vận hành và rà soát

- Theo dõi tình trạng nguồn dữ liệu.
- Xem xét cảnh báo và kết quả triage.
- Rà soát ngưỡng và quy tắc theo thay đổi.
- Kiểm tra SLA, ca trực và năng lực người nhận.
- Phân tích xu hướng false positive, false negative và cảnh báo lặp.
- Kiểm tra mẫu hồ sơ đã đóng.

### 10.5. Cải tiến

Khi kiểm soát bỏ sót hoặc tạo quá nhiều cảnh báo sai, cần xác định nguyên nhân: nguồn dữ liệu, logic, ngưỡng, tài sản chưa được bao phủ, thiếu ngữ cảnh, thiếu năng lực hoặc quy trình xử lý. Mọi thay đổi quan trọng cần được kiểm thử và phê duyệt.

## 11. Đánh giá hiệu lực detective control

Đánh giá hiệu lực cần xem xét cả thiết kế và vận hành. Một công cụ có thể đang chạy nhưng kiểm soát vẫn không hiệu quả nếu không bao phủ đúng tài sản hoặc cảnh báo không được xử lý.

### 11.1. Hiệu lực thiết kế (design effectiveness)

Kiểm soát có được thiết kế để phát hiện đúng sự kiện và sai lệch trong kịch bản không?

Cần kiểm tra:

- Mục tiêu có rõ và liên kết với rủi ro không?
- Tiêu chí phát hiện có đủ cụ thể không?
- Nguồn dữ liệu có thể quan sát sự kiện không?
- Phạm vi và tần suất có phù hợp không?
- Ngưỡng có được xác định bằng căn cứ không?
- Có quy trình xử lý, SLA và chuyển cấp không?
- Có người chịu trách nhiệm và nguồn lực không?

### 11.2. Hiệu lực triển khai và bao phủ

Kiểm soát đã được triển khai trên toàn bộ phạm vi cần thiết chưa?

- Tất cả hệ thống và tài khoản trọng yếu đã gửi dữ liệu chưa?
- Có tài sản chưa được đưa vào danh mục hoặc chưa kết nối không?
- Quy tắc có được bật ở môi trường đúng không?
- Cảnh báo có đến đúng hàng đợi và người nhận không?
- Có khoảng trống về thời gian lưu hoặc đồng bộ dữ liệu không?
- Các ngoại lệ và nguồn không khả dụng có được theo dõi không?

### 11.3. Hiệu lực vận hành (operating effectiveness)

Kiểm soát có hoạt động đúng trong kỳ đánh giá không?

Bằng chứng có thể gồm:

- Nhật ký nguồn dữ liệu và tình trạng kết nối.
- Lịch sử quy tắc và thay đổi cấu hình.
- Cảnh báo thực tế và kết quả triage.
- Ticket, hồ sơ điều tra và chuyển cấp.
- Kết quả kiểm thử định kỳ.
- Bằng chứng người trực nhận và xử lý cảnh báo.
- Báo cáo ngoại lệ và hành động khắc phục.

Không nên kết luận kiểm soát hiệu quả chỉ từ ảnh chụp cấu hình tại một thời điểm. Cần kiểm tra mẫu hoạt động trong khoảng thời gian đại diện.

### 11.4. Phương pháp kiểm tra

| Phương pháp | Mục đích | Ví dụ |
| --- | --- | --- |
| Inquiry | Hiểu cách kiểm soát được vận hành | Phỏng vấn SOC về cách tiếp nhận và phân loại cảnh báo |
| Inspection | Kiểm tra tài liệu và cấu hình | Xem quy tắc, danh sách nguồn log, ma trận phân quyền |
| Observation | Quan sát người vận hành thực hiện | Quan sát một phiên triage |
| Reperformance | Tự thực hiện lại bước kiểm tra | Chạy lại truy vấn hoặc đối chiếu mẫu |
| Sampling | Kiểm tra một mẫu hồ sơ trong kỳ | Chọn cảnh báo để xác minh thời gian và kết quả xử lý |
| Scenario test | Kiểm tra khả năng phát hiện theo kịch bản | Dùng tình huống giả lập đã được phê duyệt để xác nhận cảnh báo |

Mẫu kiểm tra cần dựa trên mức rủi ro, quy mô và tần suất kiểm soát. Không nên chọn mẫu chỉ từ những cảnh báo đã xử lý thành công; cần xem cả cảnh báo quá hạn, bị đóng sai, nguồn dữ liệu mất và trường hợp không tạo cảnh báo trong kịch bản kiểm thử.

## 12. Chỉ số đánh giá detective control

Chỉ số nên phản ánh khả năng quan sát, phát hiện, phân loại và chuyển xử lý. Một số chỉ số tham khảo:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Bao phủ | Tỷ lệ tài sản trọng yếu có nguồn telemetry phù hợp | Xem phạm vi có được quan sát không |
| Tính sẵn sàng | Tỷ lệ thời gian nguồn dữ liệu gửi log bình thường | Phát hiện điểm mù do mất dữ liệu |
| Kịp thời | Độ trễ từ sự kiện đến khi dữ liệu sẵn sàng | Đánh giá khả năng phát hiện đúng lúc |
| Phát hiện | Tỷ lệ tình huống kiểm thử được phát hiện | Đánh giá khả năng nhận biết theo kịch bản kiểm thử |
| Chất lượng | Precision và recall trên tập đánh giá có nhãn | Xem cảnh báo đúng và trường hợp bị bỏ sót trong phạm vi kiểm thử |
| Xử lý | Mean/median time to acknowledge và triage | Đánh giá tốc độ tiếp nhận và phân loại |
| Ứng phó | Time to contain hoặc tỷ lệ cảnh báo nghiêm trọng được chuyển cấp đúng SLA | Đánh giá khả năng giới hạn hậu quả |
| Nhiễu | Tỷ lệ false positive hoặc cảnh báo bị đóng không cần hành động | Theo dõi chất lượng quy tắc và tải vận hành |
| Hoàn tất | Tỷ lệ cảnh báo có kết quả, owner và bằng chứng | Đánh giá khả năng truy xuất |
| Cải tiến | Số quy tắc được cập nhật sau sự cố hoặc kiểm thử | Theo dõi việc học hỏi và cải thiện |

Mỗi chỉ số cần có định nghĩa, công thức, mẫu số, nguồn dữ liệu, kỳ báo cáo, owner và ngưỡng hành động. Ví dụ, “tỷ lệ phát hiện” cần nêu rõ tập tình huống kiểm thử, mức độ đại diện và cách xác định một phát hiện đúng.

### 12.1. Không tối ưu một chỉ số riêng lẻ

Nếu chỉ đặt mục tiêu giảm false positive, nhóm vận hành có thể nâng ngưỡng quá cao và bỏ sót sự kiện. Nếu chỉ đặt mục tiêu tăng số cảnh báo, hệ thống có thể tạo nhiều tín hiệu không hữu ích. Cần cân bằng chất lượng phát hiện, thời gian xử lý, mức bao phủ và mức độ nghiêm trọng của sự kiện.

## 13. Detective control và các thành phần của khung kiểm soát

Detective control cần được liên kết với chính sách, quy trình, trách nhiệm, công nghệ và hoạt động bảo đảm.

### 13.1. Liên kết với mục tiêu kiểm soát

Một mục tiêu kiểm soát cần nêu trạng thái mong muốn. Ví dụ:

“Các thay đổi đối với cấu hình bảo mật của hệ thống trọng yếu được ghi nhận và phát hiện khi không có phê duyệt hợp lệ.”

Detective control có thể kiểm tra thay đổi thực tế với hồ sơ change management, phát hiện thay đổi không có ticket hoặc sai khác với baseline.

### 13.2. Liên kết với control owner

Mỗi kiểm soát cần có owner chịu trách nhiệm về thiết kế, phạm vi, vận hành, bằng chứng và cải tiến. Người vận hành hằng ngày có thể là một nhóm khác; trách nhiệm cuối cùng vẫn cần rõ.

### 13.3. Liên kết với risk register

Kiểm soát phát hiện cần gắn với một hoặc nhiều kịch bản rủi ro. Khi cảnh báo cho thấy kịch bản đã xảy ra hoặc có xu hướng tăng, chủ sở hữu rủi ro cần xem xét lại likelihood, impact, residual risk và kế hoạch xử lý.

### 13.4. Liên kết với incident management

Khi tín hiệu được xác minh là sự cố, cần chuyển sang quy trình quản lý sự cố. Hồ sơ cảnh báo và hồ sơ sự cố nên liên kết bằng mã tham chiếu để giữ được chuỗi bằng chứng từ phát hiện đến xử lý.

### 13.5. Liên kết với assurance và kiểm toán

Chức năng bảo đảm hoặc kiểm toán có thể kiểm tra thiết kế, phạm vi, mẫu cảnh báo, thời gian xử lý và lịch sử thay đổi quy tắc. Hồ sơ phải đủ để tái dựng cách kiểm soát phát hiện và cách tổ chức phản ứng.

## 14. Ví dụ thực hành: phát hiện truy cập bất thường vào dữ liệu khách hàng

Một tổ chức lưu dữ liệu khách hàng trong nền tảng CRM. Kịch bản rủi ro là tài khoản hợp lệ bị chiếm đoạt và dùng để truy cập hoặc xuất dữ liệu trái phép.

### 14.1. Xác định mục tiêu

Mục tiêu detective control:

“Các hành vi truy cập và xuất dữ liệu khách hàng có dấu hiệu bất thường trên CRM được ghi nhận, phát hiện và chuyển đến SOC trong thời hạn quy định để xác minh.”

### 14.2. Nguồn dữ liệu

- Nhật ký đăng nhập và xác thực.
- Nhật ký sử dụng tài khoản đặc quyền.
- Nhật ký truy vấn và xuất dữ liệu.
- Danh mục tài khoản, vai trò và đơn vị.
- Hồ sơ yêu cầu truy cập hoặc ticket hỗ trợ.
- Thông tin thiết bị và vị trí truy cập theo chính sách.

### 14.3. Dấu hiệu phát hiện

- Một tài khoản đăng nhập từ nhiều môi trường bất thường trong khoảng thời gian ngắn.
- Tài khoản truy cập lượng dữ liệu vượt đáng kể mức thông thường.
- Quyền được tăng mà không có phê duyệt liên quan.
- Tải dữ liệu ngoài thời gian hoặc nhiệm vụ thông thường.
- Nhật ký bị tắt hoặc có khoảng trống không giải thích được.

Các dấu hiệu này là tiêu chí điều tra, không tự động chứng minh hành vi độc hại. Một nhân viên có thể có nhiệm vụ hợp lệ cần xuất dữ liệu lớn; cảnh báo cần được đối chiếu với bối cảnh và phê duyệt.

### 14.4. Luồng xử lý

1. SIEM nhận dữ liệu từ CRM, IAM và nền tảng quản trị.
2. Quy tắc phát hiện tạo cảnh báo khi xuất hiện chuỗi hành vi cần xem xét.
3. SOC tiếp nhận, kiểm tra tài khoản, thiết bị, thời gian và yêu cầu nghiệp vụ.
4. Nếu hoạt động hợp lệ, ghi căn cứ và đóng cảnh báo theo quy trình.
5. Nếu có dấu hiệu chiếm đoạt, chuyển cấp cho nhóm ứng phó, IAM và chủ sở hữu dữ liệu.
6. Nhóm được ủy quyền thu hồi phiên, giới hạn tài khoản hoặc cô lập thành phần liên quan.
7. Nhóm ứng phó xác định phạm vi dữ liệu và bảo toàn bằng chứng.
8. Chủ sở hữu rủi ro cập nhật hồ sơ, đánh giá residual risk và theo dõi hành động cải tiến.

### 14.5. Bằng chứng

- Cấu hình nguồn log và phạm vi CRM được bao phủ.
- Phiên bản quy tắc và kết quả kiểm thử.
- Cảnh báo, timestamp và thông tin ngữ cảnh.
- Hồ sơ triage, kết quả xác minh và người xử lý.
- Ticket chuyển cấp và hành động ứng phó.
- Kết quả điều tra, phạm vi dữ liệu và báo cáo sự cố nếu có.
- Bài học và thay đổi quy tắc sau sự kiện.

### 14.6. Đánh giá hiệu lực

Nhóm kiểm soát có thể chọn mẫu cảnh báo trong kỳ, kiểm tra nguồn dữ liệu, thời gian tạo cảnh báo, thời gian tiếp nhận, tính đầy đủ của triage và việc chuyển cấp. Đồng thời, tổ chức dùng tình huống kiểm thử được phê duyệt để xem quy tắc có nhận biết được các hành vi đã xác định không.

Nếu quy tắc hoạt động nhưng không có log xuất dữ liệu cho một số tài khoản, phạm vi kiểm soát chưa đầy đủ. Nếu cảnh báo được tạo nhưng SOC không nhận được hoặc không xử lý trong SLA, chuỗi kiểm soát cũng chưa hiệu quả.

## 15. Quản trị thay đổi và vòng đời quy tắc phát hiện

Quy tắc phát hiện có thể trở nên lỗi thời khi hệ thống, hành vi người dùng, mối đe dọa hoặc quy trình thay đổi. Cần quản lý vòng đời:

1. Đề xuất quy tắc mới hoặc thay đổi.
2. Nêu rủi ro, mục tiêu, nguồn dữ liệu và phạm vi.
3. Đánh giá ảnh hưởng đến hoạt động và cảnh báo.
4. Kiểm thử trên dữ liệu phù hợp hoặc môi trường thử nghiệm.
5. Phê duyệt và triển khai theo quản lý thay đổi.
6. Theo dõi false positive, false negative và hiệu quả vận hành.
7. Rà soát định kỳ, điều chỉnh hoặc ngừng quy tắc khi có căn cứ.

Khi ngừng quy tắc, cần đánh giá liệu có khoảng trống phát hiện mới hay không và kiểm soát thay thế nào được dùng. Không nên xóa quy tắc hoặc lịch sử chỉ vì cảnh báo ít xuất hiện.

### 15.1. Quản lý ngoại lệ

Một số tài khoản hoặc hệ thống có hành vi đặc thù có thể cần ngoại lệ khỏi quy tắc chung. Ngoại lệ cần:

- Lý do và phạm vi cụ thể.
- Người phê duyệt và chủ sở hữu.
- Thời hạn hoặc ngày rà soát.
- Kiểm soát thay thế nếu cần.
- Bằng chứng và điều kiện kết thúc.

Không nên thêm tài khoản vào danh sách loại trừ vô thời hạn để giảm cảnh báo sai. Cần xem xét liệu quy tắc có thể được cải thiện bằng ngữ cảnh, phân nhóm hoặc điều kiện hợp lệ rõ ràng.

## 16. Rủi ro và giới hạn của detective control

Detective control cũng có thể thất bại hoặc tạo rủi ro mới:

- **Mất nguồn dữ liệu:** hệ thống không ghi hoặc không gửi log.
- **Thiếu bao phủ:** một số tài sản, tài khoản hoặc luồng dữ liệu không được giám sát.
- **Độ trễ cao:** cảnh báo xuất hiện sau khi hậu quả đã lan rộng.
- **Cảnh báo sai nhiều:** người vận hành bị quá tải và bỏ qua tín hiệu quan trọng.
- **Bỏ sót sự kiện:** quy tắc không nhận diện kỹ thuật hoặc hành vi mới.
- **Sai ngữ cảnh:** hành vi hợp lệ bị xem là độc hại hoặc ngược lại.
- **Thiếu người xử lý:** cảnh báo đến hàng đợi không có người nhận.
- **Thiếu quyền hành động:** người nhận không thể khóa tài khoản hoặc chuyển cấp kịp thời.
- **Mất tính toàn vẹn bằng chứng:** nhật ký có thể bị sửa, xóa hoặc thiếu đồng bộ.
- **Phụ thuộc nhà cung cấp:** dịch vụ giám sát bên ngoài ngừng hoạt động hoặc không đáp ứng SLA.
- **Lạm dụng quyền giám sát:** dữ liệu theo dõi có thể chứa thông tin cá nhân và cần được bảo vệ.

Tổ chức cần đánh giá các rủi ro này như một phần của chính kiểm soát phát hiện. Có thể cần kiểm soát bổ sung để giám sát tình trạng nguồn log, bảo vệ nhật ký, kiểm tra hàng đợi cảnh báo và đánh giá năng lực trực.

## 17. Bằng chứng phục vụ quản trị và kiểm toán

Để chứng minh detective control được thiết kế và vận hành, tổ chức nên lưu:

- Mục tiêu kiểm soát và kịch bản rủi ro liên quan.
- Mô tả phạm vi, nguồn dữ liệu và tài sản được bao phủ.
- Danh mục quy tắc, logic, ngưỡng và chủ sở hữu.
- Hồ sơ phê duyệt và lịch sử thay đổi quy tắc.
- Bằng chứng kết nối, độ đầy đủ và tình trạng nguồn telemetry.
- Kết quả kiểm thử tình huống và kiểm tra định kỳ.
- Cảnh báo thực tế, phân loại, triage và kết quả xác minh.
- Ticket, chuyển cấp và hồ sơ ứng phó liên quan.
- Báo cáo SLA, thời gian phát hiện và thời gian xử lý.
- Phân tích false positive, false negative và cảnh báo bị bỏ sót.
- Bằng chứng xử lý ngoại lệ và rà soát danh sách loại trừ.
- Báo cáo hiệu lực, phát hiện kiểm toán và hành động cải tiến.

Mỗi bằng chứng cần có nguồn, thời điểm, phạm vi, người thực hiện và liên kết đến kiểm soát. Nhật ký và hồ sơ có thể chứa thông tin nhạy cảm nên cần giới hạn quyền truy cập, bảo vệ tính toàn vẹn và lưu giữ theo chính sách.

### 17.1. Truy xuất từ rủi ro đến bằng chứng

Người đánh giá nên có thể truy theo chuỗi:

\`\`\`text
Risk ID
  -> Risk scenario
    -> Control ID
      -> Detection objective
        -> Data sources and rule version
          -> Alert / review record
            -> Triage and response ticket
              -> Evidence and outcome
                -> Control effectiveness assessment
\`\`\`

Chuỗi liên kết này giúp giải thích vì sao kiểm soát được xem là phù hợp và kết quả vận hành có hỗ trợ kết luận hiệu lực hay không.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Control owner | Chịu trách nhiệm về mục tiêu, thiết kế, phạm vi, hiệu lực và cải tiến kiểm soát |
| Control operator | Theo dõi, tiếp nhận cảnh báo, thực hiện rà soát và ghi nhận kết quả |
| SOC/Monitoring team | Vận hành nguồn giám sát, triage và chuyển cấp theo quy trình |
| System/Asset owner | Xác nhận phạm vi tài sản, bối cảnh hoạt động và hành động trong hệ thống |
| Incident response | Điều tra và xử lý khi cảnh báo được xác minh là sự cố |
| Data owner | Xác nhận phân loại dữ liệu, quyền truy cập và hậu quả liên quan |
| Risk owner | Cập nhật kịch bản, likelihood, impact và residual risk |
| GRC/Internal control | Thiết lập phương pháp, theo dõi ngoại lệ và tổng hợp hiệu lực |
| IT/Engineering | Duy trì nguồn telemetry, cấu hình và tích hợp kỹ thuật |
| Legal/Privacy/Compliance | Tư vấn nghĩa vụ, quyền riêng tư và giới hạn giám sát |
| Internal audit | Đánh giá độc lập theo phạm vi và kế hoạch kiểm toán |

Một người có thể kiêm nhiều vai trò tùy quy mô tổ chức, nhưng trách nhiệm cuối cùng, quyền phê duyệt và người thực hiện cần được xác định rõ. Đặc biệt, người vận hành cảnh báo không tự động có quyền chấp nhận rủi ro hoặc thay đổi phạm vi giám sát.

## 19. Tự kiểm tra detective control

Khi đánh giá một kiểm soát phát hiện, hãy tự hỏi:

1. Kiểm soát có mục tiêu rõ và liên kết với kịch bản rủi ro không?
2. Đã xác định sự kiện hoặc sai lệch cụ thể cần phát hiện chưa?
3. Nguồn dữ liệu có đầy đủ, chính xác, kịp thời và có thể truy xuất không?
4. Phạm vi tài sản, tài khoản, dữ liệu và dịch vụ có được bao phủ không?
5. Quy tắc và ngưỡng có được kiểm thử trên tình huống phù hợp không?
6. Có cơ chế phát hiện mất nguồn dữ liệu hoặc gián đoạn telemetry không?
7. Cảnh báo có mức ưu tiên, owner, SLA và điều kiện chuyển cấp không?
8. Có xử lý false positive và đánh giá nguy cơ false negative không?
9. Người nhận có quyền và nguồn lực để xác minh, hành động không?
10. Có bằng chứng về triage, xử lý, kết quả và thay đổi quy tắc không?
11. Thiết kế và vận hành có được kiểm tra trong một kỳ đại diện không?
12. Kiểm soát phát hiện có liên kết với quy trình ứng phó và Risk Register không?
13. Có bảo vệ nhật ký, dữ liệu giám sát và quyền riêng tư không?
14. Chỉ số có phản ánh chất lượng và kết quả thay vì chỉ đếm số cảnh báo không?

Nếu câu trả lời chưa rõ, cần xác định khoảng trống về dữ liệu, phạm vi, quy tắc, trách nhiệm hoặc bằng chứng và giao người chịu trách nhiệm xử lý.

## Kết luận

Detective control là biện pháp nhận biết sự kiện, hành vi hoặc sai lệch đã xảy ra hay đang diễn ra. Trong khung kiểm soát an toàn thông tin, nó giúp tổ chức nhận ra dấu hiệu rủi ro, xác minh hiệu lực của các biện pháp phòng ngừa, hỗ trợ ứng phó và cung cấp dữ liệu cho việc cập nhật đánh giá rủi ro.

Một kiểm soát phát hiện hiệu quả cần có mục tiêu và phạm vi rõ, nguồn dữ liệu đáng tin, tiêu chí phát hiện phù hợp, người tiếp nhận, SLA, quy trình triage và bằng chứng vận hành. Tổ chức phải đánh giá cả thiết kế, mức bao phủ, độ kịp thời và hiệu lực thực tế; đồng thời theo dõi cảnh báo sai, sự kiện bị bỏ sót và tình trạng mất telemetry. Khi kết quả phát hiện được liên kết với ứng phó, chủ sở hữu rủi ro và cải tiến kiểm soát, detective control mới góp phần giới hạn hậu quả và duy trì trách nhiệm giải trình.
