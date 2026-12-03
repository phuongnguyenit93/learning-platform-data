# Risk owner và action owner

Một rủi ro có thể liên quan đến nhiều phòng ban, hệ thống và nhà cung cấp. Bộ phận an toàn thông tin có thể nhận diện kịch bản, IT có thể triển khai biện pháp kỹ thuật, nghiệp vụ có thể thay đổi quy trình và pháp chế có thể tư vấn nghĩa vụ. Nếu không xác định ai chịu trách nhiệm quản lý rủi ro tổng thể và ai chịu trách nhiệm hoàn thành từng hành động, hồ sơ rủi ro dễ trở thành danh sách vấn đề không có người thúc đẩy. Hai vai trò giúp làm rõ điều đó là **risk owner (chủ sở hữu rủi ro)** và **action owner (chủ sở hữu hành động)**.

Risk owner chịu trách nhiệm giải trình về việc quản lý một rủi ro trong phạm vi được giao: hiểu kịch bản và tác động, bảo đảm có phương án xử lý, theo dõi tiến độ, xem xét rủi ro còn lại và đưa vấn đề đến đúng cấp có thẩm quyền. Action owner chịu trách nhiệm thực hiện một hành động cụ thể trong kế hoạch xử lý, chẳng hạn triển khai MFA, cập nhật quy trình thu hồi quyền, kiểm thử khôi phục hoặc hoàn tất đánh giá nhà cung cấp. Một rủi ro có thể có nhiều action owner, nhưng cần có một đầu mối rõ ràng cho từng hành động.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Phân định risk owner và action owner kết nối quyết định quản trị với công việc thực tế: người chịu trách nhiệm tổng thể có thể nhìn thấy rủi ro xuyên suốt, còn người thực hiện hành động có mục tiêu, thời hạn và bằng chứng cụ thể. Sự phân định này hỗ trợ phân bổ nguồn lực, xử lý chậm trễ, phê duyệt đúng thẩm quyền và giải trình trước lãnh đạo hoặc kiểm toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích trách nhiệm của risk owner và action owner trong quản lý rủi ro.
- Phân biệt ownership của rủi ro với quyền sở hữu tài sản, quyền vận hành kiểm soát và trách nhiệm thực hiện hành động.
- Xác định ai phù hợp làm risk owner dựa trên quyền hạn, hiểu biết nghiệp vụ và khả năng quản lý tác động.
- Giao action owner cho từng hành động với phạm vi, đầu ra, thời hạn và tiêu chí hoàn thành rõ ràng.
- Phân định trách nhiệm giữa risk owner, action owner, control owner, asset owner và các bên tham gia.
- Theo dõi tiến độ, xử lý phụ thuộc, chậm trễ và thay đổi phạm vi hành động.
- Xác định ai có quyền chấp nhận rủi ro còn lại và khi nào phải leo thang.
- Ghi nhận ownership, quyết định và bằng chứng trong risk register.

## 1. Risk owner là ai?

**Risk owner** là cá nhân hoặc vai trò được tổ chức chỉ định chịu trách nhiệm giải trình về việc quản lý một rủi ro cụ thể trong phạm vi thẩm quyền. Risk owner bảo đảm rủi ro được hiểu, đánh giá, xử lý và theo dõi; phối hợp với các bên liên quan; xem xét các thay đổi có thể làm mức rủi ro tăng hoặc giảm; và trình quyết định lên cấp cao hơn khi vượt thẩm quyền.

Risk owner không nhất thiết là người trực tiếp thực hiện mọi kiểm soát hoặc hành động. Người này cần có đủ hiểu biết về hoạt động chịu tác động, quyền huy động hoặc đề xuất nguồn lực, khả năng phối hợp các đơn vị và quyền đưa vấn đề đến cấp quyết định phù hợp.

Ví dụ:

- Với rủi ro gián đoạn dịch vụ đơn hàng, lãnh đạo đơn vị sở hữu dịch vụ có thể là risk owner vì hiểu tác động đến khách hàng và hoạt động kinh doanh.
- Với rủi ro sai lệch báo cáo tài chính do thay đổi dữ liệu trái phép, lãnh đạo nghiệp vụ tài chính hoặc chủ sở hữu quy trình có thể được giao ownership theo mô hình quản trị.
- Với rủi ro dữ liệu khách hàng bị truy cập trái phép, lãnh đạo đơn vị chịu trách nhiệm về dịch vụ hoặc dữ liệu có thể là risk owner; an toàn thông tin hỗ trợ đánh giá và kiểm soát.
- Với rủi ro nhà cung cấp trọng yếu, chủ sở hữu dịch vụ hoặc quan hệ nhà cung cấp có thể chịu trách nhiệm quản lý rủi ro tổng thể.

### Ownership là trách nhiệm giải trình, không phải lỗi cá nhân

Từ “owner” không có nghĩa người đó gây ra rủi ro hoặc phải tự mình xử lý mọi nguyên nhân. Rủi ro có thể phát sinh từ nhiều điều kiện và nhiều đơn vị. Risk owner được chỉ định để bảo đảm có người điều phối và chịu trách nhiệm về quyết định quản lý, không phải để quy kết lỗi.

Risk owner cũng không mặc nhiên là chủ sở hữu pháp lý của tài sản hoặc người có quyền chấp nhận mọi mức rủi ro. Quyền quyết định phải theo điều lệ quản trị, ma trận ủy quyền, khẩu vị rủi ro và nghĩa vụ áp dụng.

## 2. Action owner là ai?

**Action owner** là cá nhân hoặc vai trò được giao chịu trách nhiệm hoàn thành một hành động cụ thể nhằm xử lý rủi ro, khắc phục khoảng trống hoặc đáp ứng điều kiện quản trị. Action owner tổ chức công việc, phối hợp người thực hiện, quản lý thời hạn và phụ thuộc, báo cáo tiến độ, cung cấp bằng chứng và thông báo sớm khi hành động có nguy cơ không hoàn thành.

Ví dụ:

- Trưởng nhóm IAM được giao làm action owner cho hành động tích hợp thu hồi tài khoản nhân viên nghỉ việc với hệ thống HR.
- Quản lý hạ tầng làm action owner cho việc kiểm thử khôi phục dữ liệu và ghi nhận kết quả.
- Quản lý mua sắm làm action owner cho việc bổ sung điều khoản bảo mật và thông báo sự cố vào hợp đồng nhà cung cấp.
- Chủ quy trình nghiệp vụ làm action owner cho việc cập nhật bước phê duyệt giao dịch và đào tạo nhân viên.

Action owner cần biết rõ hành động phải tạo ra kết quả gì, phạm vi nào được bao phủ, ai cần tham gia, thời hạn và cách chứng minh hoàn thành. Một tên người đứng cạnh mô tả chung như “tăng cường bảo mật” chưa tạo thành giao việc có thể quản lý.

### Một hành động có thể có nhiều người thực hiện

Action owner có thể điều phối nhiều kỹ sư, chuyên viên, nhà cung cấp hoặc đơn vị hỗ trợ. Tuy nhiên, hồ sơ cần có một đầu mối chịu trách nhiệm cuối cùng cho hành động để không xảy ra tình trạng mọi người đều tham gia nhưng không ai chịu trách nhiệm hoàn tất.

Nếu một hạng mục quá lớn, có nhiều đầu ra độc lập hoặc kéo dài qua nhiều giai đoạn, nên tách thành các hành động nhỏ hơn. Mỗi hành động cần owner, thời hạn, tiêu chí hoàn thành và bằng chứng riêng.

## 3. Phân biệt risk owner và action owner

Hai vai trò liên quan chặt chẽ nhưng trả lời hai câu hỏi khác nhau:

- **Risk owner:** Ai chịu trách nhiệm bảo đảm rủi ro được quản lý và quyết định phù hợp được đưa ra?
- **Action owner:** Ai chịu trách nhiệm hoàn thành công việc cụ thể đã được giao để xử lý rủi ro?

| Khía cạnh | Risk owner | Action owner |
|---|---|---|
| Đối tượng ownership | Một rủi ro hoặc nhóm rủi ro được giao | Một hành động hoặc đầu ra xử lý cụ thể |
| Trọng tâm | Quản lý rủi ro tổng thể và quyết định | Thực hiện, điều phối và hoàn thành hành động |
| Trách nhiệm chính | Hiểu rủi ro, lựa chọn/đề xuất xử lý, theo dõi và leo thang | Lập kế hoạch chi tiết, triển khai, báo cáo và cung cấp bằng chứng |
| Phạm vi thời gian | Theo vòng đời của rủi ro | Từ lúc nhận hành động đến khi được xác minh và đóng |
| Số lượng | Một rủi ro nên có một risk owner chính thức | Một rủi ro có thể có nhiều action owner cho nhiều hành động |
| Quyền quyết định | Theo thẩm quyền quản lý rủi ro; có thể trình chấp nhận rủi ro | Theo thẩm quyền triển khai công việc; không mặc nhiên được chấp nhận rủi ro |
| Kết quả | Rủi ro được quản lý, đánh giá và báo cáo phù hợp | Hành động đạt tiêu chí, có bằng chứng và được xác minh |
| Khi chậm trễ | Xem xét ảnh hưởng đến rủi ro, điều chỉnh hoặc leo thang | Giải thích nguyên nhân, đề xuất khắc phục và cập nhật dự báo hoàn thành |

### Ví dụ đơn giản

Một rủi ro được ghi nhận: tài khoản của nhân viên đã nghỉ việc có thể tiếp tục truy cập ứng dụng do quy trình thu hồi quyền chưa đồng bộ.

- Risk owner: lãnh đạo đơn vị sở hữu quy trình quản lý danh tính hoặc dịch vụ liên quan, chịu trách nhiệm bảo đảm rủi ro được xử lý.
- Action owner 1: trưởng nhóm HR systems tích hợp sự kiện nghỉ việc vào luồng thông báo.
- Action owner 2: trưởng nhóm IAM tự động thu hồi quyền trên các ứng dụng thuộc phạm vi.
- Action owner 3: chủ sở hữu ứng dụng rà soát tài khoản tồn dư và xác nhận kết quả.
- Action owner 4: an toàn thông tin kiểm tra mẫu bằng chứng và xác minh hiệu quả kiểm soát theo kế hoạch.

Risk owner theo dõi toàn bộ các hành động, xử lý phụ thuộc và xác định liệu rủi ro còn lại có thể chấp nhận hay phải chuyển cấp. Mỗi action owner chịu trách nhiệm với đầu ra được giao.

## 4. Phân biệt với các vai trò ownership khác

Trong một hồ sơ rủi ro có thể xuất hiện nhiều loại owner. Nếu không định nghĩa rõ, tổ chức dễ giao nhầm trách nhiệm hoặc giả định một vai trò đã bao phủ tất cả.

| Vai trò | Chịu trách nhiệm về | Không tự động đồng nghĩa với |
|---|---|---|
| Risk owner | Quản lý một rủi ro và các quyết định liên quan trong thẩm quyền | Người gây ra rủi ro, asset owner hoặc người thực hiện mọi hành động |
| Action owner | Hoàn thành một hành động xử lý cụ thể | Risk owner hoặc người có quyền chấp nhận rủi ro |
| Asset owner | Giá trị, mục đích, phân loại và yêu cầu bảo vệ của tài sản | Risk owner của mọi rủi ro liên quan đến tài sản |
| Information / data owner | Yêu cầu nghiệp vụ và quản trị thông tin hoặc tập dữ liệu | Người vận hành hệ thống lưu dữ liệu |
| System owner | Phạm vi, vận hành, cấu hình và phụ thuộc của hệ thống | Người quyết định mức rủi ro nghiệp vụ trong mọi trường hợp |
| Control owner | Thiết kế, duy trì và giám sát một kiểm soát | Risk owner của tất cả rủi ro mà kiểm soát hỗ trợ |
| Control operator | Thực hiện kiểm soát theo tần suất và quy trình | Người chịu trách nhiệm cuối cùng về thiết kế kiểm soát |
| Process owner | Mục tiêu, hiệu quả và quản trị quy trình nghiệp vụ | Risk owner duy nhất của mọi rủi ro trong quy trình |
| Risk coordinator | Hỗ trợ phương pháp, tổng hợp và cập nhật hồ sơ rủi ro | Người có quyền quyết định hoặc chấp nhận rủi ro |

### Ví dụ về sự khác biệt

Một cơ sở dữ liệu khách hàng có data owner là lãnh đạo nghiệp vụ khách hàng, system owner là quản lý nền tảng dữ liệu và control owner là người phụ trách kiểm soát truy cập. Rủi ro truy cập trái phép có thể được giao cho lãnh đạo sở hữu dịch vụ làm risk owner. Hành động triển khai rà soát quyền có thể giao cho trưởng nhóm IAM làm action owner. Các vai trò có thể thuộc cùng một đơn vị hoặc các đơn vị khác nhau, nhưng trách nhiệm phải được ghi riêng.

## 5. Chọn risk owner phù hợp

Việc chọn risk owner nên dựa trên khả năng quản lý tác động và thẩm quyền, không chỉ dựa vào việc ai phát hiện rủi ro hoặc ai hiểu sâu nhất về kỹ thuật.

### Hiểu hoạt động và hậu quả

Người được giao cần hiểu mục tiêu, quy trình, dịch vụ, khách hàng và tài sản chịu ảnh hưởng. Người này cần có khả năng giải thích vì sao rủi ro quan trọng, hậu quả nếu không xử lý và những đánh đổi khi thay đổi hoạt động.

### Có quyền điều phối hoặc tiếp cận người có thẩm quyền

Risk owner cần có khả năng huy động các đơn vị liên quan, đề xuất nguồn lực, ưu tiên hành động và trình vấn đề lên cấp quyết định. Nếu không có quyền trực tiếp, phải có tuyến bảo trợ và leo thang rõ ràng.

### Có trách nhiệm nghiệp vụ tương ứng

Ưu tiên người chịu trách nhiệm với dịch vụ, quy trình hoặc mục tiêu bị ảnh hưởng. Rủi ro kỹ thuật không mặc nhiên thuộc về bộ phận IT nếu hậu quả chính nằm ở hoạt động nghiệp vụ. Ngược lại, rủi ro về nền tảng dùng chung có thể cần ownership ở cấp quản lý dịch vụ công nghệ, phối hợp với các đơn vị tiêu thụ.

### Có khả năng duy trì ownership

Risk owner cần có thời gian, năng lực và vị trí đủ ổn định để theo dõi rủi ro. Nếu người được giao sắp rời vai trò hoặc chỉ tham gia tạm thời, cần chỉ định người thay thế và quy trình bàn giao.

### Không có xung đột trách nhiệm không thể kiểm soát

Với rủi ro liên quan đến một hoạt động do chính người đó vận hành, tổ chức cần cân nhắc cơ chế rà soát độc lập hoặc phê duyệt cấp cao hơn. Điều này không có nghĩa người vận hành không thể là risk owner; điều quan trọng là các quyết định chấp nhận rủi ro và kiểm tra hiệu quả phải có mức độc lập phù hợp.

### Tránh chọn owner chỉ vì chức danh

Chức danh cao không tự động bảo đảm người đó hiểu phạm vi hoặc có quyền xử lý. Việc chỉ định cần ghi rõ rủi ro nào thuộc ownership, quyền hạn, trách nhiệm và kỳ vọng báo cáo. Một lãnh đạo có thể là owner của rủi ro cấp doanh nghiệp, trong khi quản lý quy trình chịu ownership cho kịch bản cụ thể trong đơn vị.

## 6. Chọn action owner và viết hành động có thể giao việc

Action owner nên là người có khả năng tổ chức thực hiện đầu ra cụ thể, tiếp cận nguồn lực và phối hợp các bên phụ thuộc.

### Tiêu chí chọn action owner

- Có quyền hoặc khả năng điều phối công việc thuộc phạm vi hành động.
- Hiểu kỹ thuật, quy trình hoặc nghiệp vụ cần thay đổi.
- Có thể tiếp cận nhân sự, ngân sách, công cụ và nhà cung cấp cần thiết.
- Có khả năng cung cấp bằng chứng và cập nhật trạng thái đúng hạn.
- Có tuyến báo cáo khi phát sinh trở ngại hoặc cần thay đổi phạm vi.
- Không được giao một hành động nằm ngoài thẩm quyền mà không có người bảo trợ.

### Hành động cần mô tả theo kết quả

Một hành động tốt nên nêu:

1. **Động từ và kết quả:** triển khai, cấu hình, rà soát, cập nhật, kiểm thử, xác minh hoặc đào tạo để tạo ra kết quả cụ thể.
2. **Phạm vi:** hệ thống, dữ liệu, quy trình, đơn vị, nhóm tài khoản hoặc nhà cung cấp nào được bao phủ.
3. **Tiêu chí hoàn thành:** điều kiện có thể kiểm tra để xác nhận hành động đạt yêu cầu.
4. **Bằng chứng:** cấu hình, nhật ký, biên bản, báo cáo kiểm thử, danh sách đối chiếu hoặc xác nhận phê duyệt.
5. **Thời hạn và mốc:** ngày hoàn thành, mốc trung gian và phụ thuộc.
6. **Nguồn lực và phối hợp:** nhóm tham gia, ngân sách, công cụ và quyết định cần có.

Ví dụ:

- Mơ hồ: “Cải thiện kiểm soát tài khoản.”
- Có thể giao việc: “Trưởng nhóm IAM rà soát toàn bộ tài khoản đặc quyền trên ba ứng dụng sản xuất thuộc phạm vi, xác nhận owner nghiệp vụ cho từng tài khoản, thu hồi tài khoản không còn nhu cầu và lưu báo cáo đối chiếu cùng phê duyệt trước ngày đã thống nhất.”

### Tách hành động lớn thành các đầu ra

“Triển khai quản lý truy cập tập trung” có thể gồm thiết kế, tích hợp, thử nghiệm, triển khai theo nhóm, xử lý ngoại lệ và vận hành. Nếu một người không thể quản lý toàn bộ đầu ra hoặc các mốc có phụ thuộc riêng, hãy tách thành các action item và chỉ định owner cho từng phần. Risk owner vẫn theo dõi kế hoạch tổng thể.

## 7. Trách nhiệm của risk owner trong vòng đời rủi ro

Risk owner không chỉ xuất hiện khi rủi ro được ghi vào sổ. Ownership kéo dài qua các giai đoạn nhận diện, đánh giá, xử lý, theo dõi và đóng hoặc chuyển trạng thái.

| Giai đoạn | Trách nhiệm của risk owner | Đầu ra hoặc bằng chứng |
|---|---|---|
| Nhận diện | Xác nhận rủi ro thuộc phạm vi và kịch bản có ý nghĩa với mục tiêu | Risk statement, phạm vi và owner được ghi nhận |
| Đánh giá | Bảo đảm tác động, khả năng xảy ra, kiểm soát và giả định được xem xét | Kết quả đánh giá và căn cứ |
| Ưu tiên | Đối chiếu khẩu vị, ngưỡng và mức độ quan trọng | Mức ưu tiên và yêu cầu leo thang nếu cần |
| Chọn phương án | Xem xét tránh, giảm thiểu, chia sẻ hoặc chấp nhận theo thẩm quyền | Quyết định xử lý và lý do |
| Lập kế hoạch | Bảo đảm hành động có owner, thời hạn, nguồn lực và tiêu chí | Kế hoạch xử lý rủi ro |
| Triển khai | Theo dõi action owner, phụ thuộc, tiến độ và trở ngại | Báo cáo trạng thái và quyết định tháo gỡ |
| Xác minh | Bảo đảm có bằng chứng và kiểm tra hiệu quả phù hợp | Kết quả xác minh thiết kế/vận hành |
| Đánh giá lại | Xem xét rủi ro còn lại và tác động của thay đổi | Đánh giá mới, quyết định chấp nhận hoặc leo thang |
| Theo dõi | Giám sát chỉ số, ngoại lệ, sự cố và trigger rà soát | Báo cáo rủi ro và hành động tiếp theo |
| Đóng hoặc chuyển giao | Xác nhận điều kiện đóng, chuyển owner hoặc lưu hồ sơ | Phê duyệt đóng/bàn giao và lịch sử quyết định |

Risk owner có thể ủy quyền việc cập nhật dữ liệu hoặc tổ chức cuộc họp, nhưng không nên để trách nhiệm giải trình tổng thể trở nên không rõ. Nếu risk owner thay đổi, phải có bàn giao kịch bản, đánh giá, quyết định, hành động đang mở và ngày rà soát tiếp theo.

## 8. Trách nhiệm của action owner trong vòng đời hành động

Action owner chịu trách nhiệm biến quyết định xử lý thành kết quả có thể xác minh.

### Khi nhận hành động

Xác nhận hiểu mục tiêu, phạm vi, tiêu chí hoàn thành, thời hạn, nguồn lực, phụ thuộc và quyền hạn. Nếu hành động không khả thi hoặc mô tả chưa rõ, cần trao đổi ngay với risk owner để điều chỉnh trước khi bắt đầu.

### Lập kế hoạch thực hiện

Chia công việc thành các bước, xác định người thực hiện, lịch, phụ thuộc, kiểm soát thay đổi và cách quản lý rủi ro trong quá trình triển khai. Với hành động có thể ảnh hưởng hệ thống sản xuất, dữ liệu hoặc dịch vụ trọng yếu, cần tuân thủ quy trình phê duyệt và triển khai hiện hành.

### Báo cáo tiến độ và vấn đề

Thông báo trạng thái theo tần suất đã thống nhất. Nếu có nguy cơ trễ hạn, thiếu ngân sách, phụ thuộc chưa được đáp ứng hoặc phạm vi thay đổi, action owner cần báo sớm, nêu nguyên nhân, tác động và phương án. Không nên chờ đến ngày hết hạn mới báo rằng hành động không thể hoàn thành.

### Cung cấp bằng chứng

Gửi bằng chứng cho risk owner hoặc người xác minh. Bằng chứng cần cho thấy đúng phạm vi đã được xử lý, kết quả đạt tiêu chí và có thể truy xuất. Ảnh chụp cấu hình đơn lẻ có thể không đủ nếu không cho biết hệ thống, thời điểm, phạm vi hoặc người thực hiện.

### Bàn giao và đóng hành động

Khi hoàn thành, action owner cập nhật kết quả, đính kèm bằng chứng, ghi nhận ngoại lệ và chuyển giao vận hành nếu cần. Hành động chỉ được đóng theo quy trình khi người có trách nhiệm xác minh hoặc chấp thuận kết quả. Việc action owner đánh dấu “done” không tự động có nghĩa rủi ro đã giảm hoặc có thể chấp nhận.

## 9. Quan hệ giữa risk owner, action owner và control owner

Một rủi ro có thể được xử lý bằng cách cải thiện một hoặc nhiều kiểm soát. Khi đó cần phân biệt người quản lý rủi ro, người thực hiện dự án/hành động và người duy trì kiểm soát sau khi triển khai.

| Vai trò | Trước khi thay đổi | Trong triển khai | Sau khi thay đổi |
|---|---|---|---|
| Risk owner | Xác nhận nhu cầu và phương án xử lý | Theo dõi rủi ro, quyết định hoặc leo thang vấn đề | Đánh giá rủi ro còn lại và giám sát xu hướng |
| Action owner | Xác định đầu ra, kế hoạch và nguồn lực | Thực hiện thay đổi, kiểm thử và lưu bằng chứng | Bàn giao kết quả, xử lý lỗi còn mở |
| Control owner | Xác định yêu cầu kiểm soát và tiêu chí vận hành | Tham gia thiết kế, kiểm tra và tiếp nhận | Duy trì, giám sát và báo cáo hiệu quả kiểm soát |
| Control operator | Mô tả cách kiểm soát đang được thực hiện | Có thể tham gia thử nghiệm hoặc hướng dẫn | Thực hiện kiểm soát theo tần suất và quy trình |

Ví dụ, action owner triển khai công cụ quản lý đặc quyền. Sau khi dự án kết thúc, control owner chịu trách nhiệm vận hành quy trình cấp, rà soát và thu hồi quyền; các control operator thực hiện tác vụ hằng ngày. Risk owner tiếp tục theo dõi xem kiểm soát có giảm đúng kịch bản rủi ro hay không.

Không nên để dự án triển khai kết thúc mà không có người tiếp nhận kiểm soát. Một công cụ đã cài đặt nhưng không có ngân sách vận hành, người giám sát hoặc quy trình xử lý cảnh báo có thể không tạo ra hiệu quả bền vững.

## 10. RACI mẫu cho quản lý rủi ro và hành động

RACI giúp phân định người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người được tham vấn (Consulted) và người cần được thông báo (Informed).

- **R – Responsible:** trực tiếp thực hiện công việc hoặc phối hợp tạo đầu ra.
- **A – Accountable:** chịu trách nhiệm cuối cùng về kết quả của hoạt động; nên có một đầu mối A rõ ràng cho mỗi hoạt động.
- **C – Consulted:** cung cấp ý kiến trước hoặc trong quá trình thực hiện.
- **I – Informed:** nhận thông tin về tiến độ hoặc kết quả.

Ma trận dưới đây là ví dụ, cần điều chỉnh theo cơ cấu và ma trận ủy quyền của tổ chức:

| Hoạt động | Risk owner | Action owner | Control owner | Risk / Security | Lãnh đạo có thẩm quyền |
|---|---|---|---|---|---|
| Xác nhận kịch bản và tác động nghiệp vụ | A | I | C | R/C | I |
| Đánh giá mức rủi ro và kiểm soát | A | C | C | R | I hoặc C |
| Đề xuất phương án xử lý | A/R | C | C | C | I hoặc C |
| Phê duyệt kế hoạch trong thẩm quyền | A | C | C | C | I |
| Phê duyệt vượt thẩm quyền hoặc chấp nhận rủi ro cao | R/C | I | C | C | A |
| Lập kế hoạch hành động chi tiết | C | A/R | C | C | I |
| Triển khai hành động | I/C | A | R/C | C | I |
| Duy trì kiểm soát sau triển khai | I/C | C | A | C | I |
| Xác minh bằng chứng hành động | A/C | R | C | R/C hoặc assurance | I |
| Đánh giá rủi ro còn lại | A/R | C | C | C | I hoặc A nếu vượt ngưỡng |
| Báo cáo rủi ro quá hạn | A/R | R/C | C | C | I hoặc A theo mức độ |

RACI không thay thế quyền phê duyệt chính thức. Cần phân biệt người đề xuất, người xác minh độc lập và người chấp thuận rủi ro. Với rủi ro nghiêm trọng, việc risk owner tự đánh giá và tự phê duyệt có thể không đáp ứng yêu cầu độc lập; cần tuyến phê duyệt cao hơn hoặc cơ chế assurance.

## 11. Ghi risk owner và action owner trong risk register

Risk register nên thể hiện ownership ở cả cấp rủi ro và cấp hành động. Không nên chỉ có một cột “Owner” cho mọi loại trách nhiệm vì người đọc sẽ không biết ai quản lý rủi ro và ai thực hiện công việc.

### Trường thông tin cấp rủi ro

- Risk ID và risk statement.
- Mục tiêu, tài sản, quy trình và đơn vị chịu tác động.
- Risk owner và đơn vị của owner.
- Người thay thế hoặc tuyến leo thang khi owner vắng mặt.
- Đánh giá khả năng xảy ra, tác động và mức rủi ro.
- Kiểm soát hiện có và control owner.
- Phương án xử lý và lý do lựa chọn.
- Rủi ro còn lại, người có thẩm quyền chấp nhận và ngày quyết định.
- Trạng thái, ngày rà soát và trigger cập nhật.

### Trường thông tin cấp hành động

- Action ID và Risk ID liên kết.
- Mô tả hành động và kết quả cần đạt.
- Action owner và đơn vị thực hiện.
- Người phối hợp, người phê duyệt thay đổi và bên phụ thuộc.
- Ngày bắt đầu, hạn hoàn thành và các mốc trung gian.
- Mức ưu tiên, nguồn lực và trạng thái.
- Tiêu chí hoàn thành và bằng chứng cần nộp.
- Trạng thái xác minh, người xác minh và ngày đóng.
- Lý do trễ hạn, quyết định gia hạn và tác động đến rủi ro.

### Ví dụ bản ghi

| Trường | Ví dụ |
|---|---|
| Risk ID | R-IAM-021 |
| Risk statement | Do quy trình thu hồi quyền chưa đồng bộ, tài khoản của nhân viên đã nghỉ có thể tiếp tục truy cập ứng dụng, dẫn đến truy cập trái phép dữ liệu nội bộ. |
| Risk owner | Giám đốc dịch vụ nền tảng nhân sự và định danh |
| Đánh giá hiện tại | Cao theo thang đánh giá nội bộ |
| Phương án | Giảm thiểu bằng tích hợp sự kiện nghỉ việc, tự động thu hồi và rà soát quyền |
| Action ID | A-IAM-021-01 |
| Hành động | Tích hợp luồng nghỉ việc từ HR vào hệ thống IAM và xác minh thu hồi trên các ứng dụng thuộc phạm vi |
| Action owner | Trưởng nhóm IAM |
| Hạn hoàn thành | Ngày được phê duyệt trong kế hoạch |
| Tiêu chí hoàn thành | Tài khoản trong phạm vi được đối chiếu; quyền bị thu hồi theo thời hạn; kiểm thử mẫu đạt; ngoại lệ có owner và thời hạn |
| Bằng chứng | Kết quả tích hợp, nhật ký thu hồi, báo cáo kiểm thử và danh sách ngoại lệ |
| Người xác minh | Control owner hoặc chức năng assurance theo quy trình |
| Rủi ro còn lại | Đánh giá lại sau khi xác minh hiệu lực và phạm vi kiểm soát |

Ví dụ không quy định mức đánh giá hoặc thời hạn chung cho mọi tổ chức. Các giá trị phải được xác định theo phương pháp, khẩu vị và kế hoạch đã phê duyệt.

## 12. Theo dõi tiến độ và xử lý hành động quá hạn

Hành động có thể bị trễ do thiếu ngân sách, phụ thuộc nhà cung cấp, xung đột ưu tiên, thay đổi kiến trúc hoặc tiêu chí ban đầu không thực tế. Việc theo dõi cần giúp phát hiện sớm tác động đến rủi ro.

### Trạng thái hành động cần có định nghĩa

| Trạng thái | Ý nghĩa gợi ý | Điều kiện cập nhật |
|---|---|---|
| Planned | Đã được giao nhưng chưa bắt đầu | Có owner, phạm vi, hạn và kế hoạch |
| In progress | Đang thực hiện | Có cập nhật tiến độ và mốc tiếp theo |
| Blocked | Bị cản trở bởi phụ thuộc hoặc quyết định chưa có | Ghi nguyên nhân, tác động và người cần tháo gỡ |
| At risk | Có nguy cơ không hoàn thành đúng hạn hoặc không đạt tiêu chí | Có dự báo, phương án và ngày cần quyết định |
| Completed – pending verification | Action owner báo hoàn thành, đang chờ xác minh | Đã nộp bằng chứng và phạm vi hoàn thành |
| Verified / Closed | Kết quả đã được xác minh và chấp thuận theo quy trình | Đạt tiêu chí, bằng chứng được lưu và người đóng được ghi nhận |
| Cancelled / Replaced | Hành động bị hủy hoặc thay bằng hành động khác | Có lý do và phê duyệt; rủi ro được đánh giá lại |

Tên trạng thái có thể khác nhau giữa các hệ thống, nhưng cần định nghĩa rõ. Không nên dùng trạng thái “Completed” cho cả lúc action owner tự báo xong và lúc kết quả đã được xác minh.

### Khi hành động có nguy cơ trễ hạn

Action owner cần báo risk owner trước hạn nếu có thể dự báo trễ. Thông tin cần gồm nguyên nhân, công việc đã hoàn thành, phần còn lại, phụ thuộc, tác động đến rủi ro, phương án tăng tốc hoặc thay thế và ngày hoàn thành dự kiến mới.

Risk owner đánh giá xem việc trễ có làm rủi ro vượt khẩu vị, vi phạm nghĩa vụ hoặc làm mất hiệu lực kiểm soát tạm thời không. Nếu có, cần áp dụng biện pháp tạm thời, điều chỉnh phạm vi, bổ sung nguồn lực hoặc leo thang. Gia hạn không tự động làm rủi ro trở nên chấp nhận được.

### Quản lý ngoại lệ và hành động thay thế

Nếu hành động ban đầu không khả thi, action owner không nên tự đóng hoặc thay đổi mục tiêu. Cần trình risk owner xem xét phương án thay thế, tác động, thời hạn và tiêu chí mới. Nếu thay đổi làm tăng rủi ro còn lại, cần phê duyệt theo thẩm quyền.

### Theo dõi theo mức rủi ro

Tần suất báo cáo nên tương xứng với mức độ nghiêm trọng, tốc độ thay đổi và mức trễ. Rủi ro cao hoặc có nghĩa vụ sắp đến hạn cần được theo dõi thường xuyên hơn hành động ít ảnh hưởng. Không nên chờ đến cuộc họp định kỳ nếu xuất hiện dấu hiệu nguy cơ tức thời.

## 13. Rủi ro còn lại và quyền chấp nhận

Hoàn thành hành động không đồng nghĩa rủi ro đã biến mất. Kiểm soát có thể không bao phủ toàn bộ phạm vi, có thể thất bại trong một số điều kiện hoặc chỉ giảm khả năng xảy ra mà không loại bỏ hậu quả.

### Trách nhiệm của risk owner

Risk owner bảo đảm rủi ro còn lại được đánh giá sau khi hành động và kiểm soát được xác minh. Người này xem xét mức rủi ro so với khẩu vị, các ngoại lệ, phụ thuộc, tác động phi tài chính và yêu cầu bắt buộc. Nếu rủi ro nằm trong thẩm quyền, risk owner có thể đề xuất hoặc phê duyệt theo quy định. Nếu vượt thẩm quyền, phải trình cấp có quyền quyết định.

### Action owner không mặc nhiên có quyền chấp nhận rủi ro

Action owner có thể xác nhận công việc kỹ thuật đã hoàn thành nhưng không tự quyết định rằng tổ chức nên tiếp tục chịu rủi ro. Người thực hiện một biện pháp không nhất thiết có góc nhìn hoặc thẩm quyền để cân nhắc tác động kinh doanh, nghĩa vụ và khẩu vị rủi ro.

### Điều kiện của quyết định chấp nhận

Hồ sơ chấp nhận rủi ro cần nêu kịch bản, mức rủi ro còn lại, lý do, lựa chọn đã xem xét, người phê duyệt, thời hạn, điều kiện và trigger rà soát. Chấp nhận có thể có thời hạn hoặc gắn với kiểm soát bổ sung. Không nên dùng chấp nhận rủi ro để thay thế nghĩa vụ bắt buộc hoặc che giấu hành động chưa hoàn thành.

### Khi cần leo thang

- Rủi ro vượt khẩu vị hoặc ngưỡng được phê duyệt.
- Có khả năng ảnh hưởng nghiêm trọng đến con người, khách hàng hoặc dịch vụ trọng yếu.
- Nghĩa vụ pháp lý hoặc hợp đồng có nguy cơ không được đáp ứng.
- Hành động trọng yếu bị trễ hoặc kiểm soát tạm thời mất hiệu lực.
- Có bất đồng về mức tác động, phạm vi hoặc quyền chấp nhận.
- Risk owner không có thẩm quyền hoặc nguồn lực để xử lý.

## 14. Thay đổi risk owner hoặc action owner

Ownership cần được duy trì khi nhân sự thay đổi, cơ cấu tổ chức tái lập hoặc hành động được chuyển sang đơn vị khác.

### Thay đổi risk owner

Việc thay đổi cần có người phê duyệt theo quy định và hồ sơ bàn giao. Người nhận ownership cần được cung cấp:

- Risk statement, mục tiêu, tài sản và phạm vi.
- Đánh giá hiện tại, giả định và bằng chứng.
- Kiểm soát hiện có, control owner và các ngoại lệ.
- Phương án xử lý, hành động đang mở, action owner và thời hạn.
- Quyết định đã được phê duyệt, rủi ro còn lại và điều kiện chấp nhận.
- Sự cố, thay đổi và trigger rà soát gần nhất.

Không nên chỉ thay tên trong risk register mà không xác nhận người mới hiểu và nhận trách nhiệm.

### Thay đổi action owner

Action owner cũ cần bàn giao trạng thái, công việc còn lại, phụ thuộc, tài liệu, bằng chứng, quyết định và rủi ro tiến độ. Người mới xác nhận nhận nhiệm vụ và thời hạn. Nếu thay đổi làm trễ hoặc thay đổi tiêu chí, risk owner cần đánh giá tác động.

### Nghỉ việc hoặc vắng mặt đột xuất

Với rủi ro và hành động trọng yếu, nên có người thay thế hoặc cơ chế tiếp nhận tạm thời. Danh mục ownership cần được rà soát khi thay đổi nhân sự, cơ cấu hoặc hợp đồng nhà cung cấp.

## 15. Chỉ số theo dõi chất lượng ownership

Chỉ số cần đánh giá khả năng quản lý rủi ro và hoàn thành hành động, không chỉ đếm số tên người đã được điền.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Bao phủ risk owner | Tỷ lệ rủi ro trọng yếu có risk owner được chỉ định và xác nhận | Đo mức độ rõ trách nhiệm quản lý |
| Chất lượng ownership | Tỷ lệ risk owner có quyền điều phối hoặc tuyến leo thang rõ | Phát hiện việc giao owner hình thức |
| Bao phủ action owner | Tỷ lệ hành động đang mở có action owner, hạn và tiêu chí hoàn thành | Đo khả năng chuyển quyết định thành công việc |
| Đúng hạn | Tỷ lệ hành động hoàn thành đúng hạn và số hành động quá hạn | Theo dõi năng lực triển khai |
| Chất lượng bằng chứng | Tỷ lệ hành động được xác minh đạt tiêu chí ngay lần đầu | Đánh giá tính rõ ràng và chất lượng thực hiện |
| Xử lý trở ngại | Thời gian từ khi báo blocked/at risk đến khi có quyết định | Đánh giá khả năng tháo gỡ phụ thuộc |
| Rà soát rủi ro | Tỷ lệ rủi ro được risk owner rà soát đúng chu kỳ | Theo dõi ownership liên tục |
| Chấp nhận đúng thẩm quyền | Tỷ lệ quyết định chấp nhận có cấp phê duyệt và thời hạn hợp lệ | Kiểm soát quyền quyết định |
| Bàn giao | Tỷ lệ thay đổi owner có hồ sơ bàn giao được xác nhận | Duy trì tính liên tục |

Mỗi chỉ số cần định nghĩa mẫu số, nguồn dữ liệu, tần suất, ngưỡng và người chịu trách nhiệm. Tỷ lệ hành động đúng hạn cao không chứng minh rủi ro đã giảm; cần xem thêm chất lượng bằng chứng, hiệu quả kiểm soát và mức rủi ro còn lại.

## 16. Tình huống thực hành: rủi ro tài khoản nhân viên nghỉ việc

Một tổ chức sử dụng nhiều ứng dụng để xử lý dữ liệu khách hàng và tài chính. Khi nhân viên nghỉ việc, bộ phận nhân sự gửi thông báo cho IT theo danh sách định kỳ. Một số ứng dụng do nhà cung cấp vận hành không nằm trong luồng thu hồi tự động. Kiểm tra phát hiện một tài khoản của nhân viên đã nghỉ vẫn còn quyền truy cập.

### Xác định rủi ro và risk owner

Risk statement:

> Do quy trình thông báo nghỉ việc và thu hồi quyền chưa bao phủ đầy đủ các ứng dụng nội bộ và dịch vụ bên ngoài, tài khoản của nhân viên đã nghỉ có thể tiếp tục truy cập dữ liệu hoặc chức năng không còn cần thiết, dẫn đến truy cập trái phép, sửa đổi hoặc tiết lộ thông tin.

Lãnh đạo chịu trách nhiệm về dịch vụ quản lý danh tính hoặc chủ sở hữu quy trình nhân sự – truy cập được chỉ định làm risk owner theo mô hình quản trị. Người này xác nhận phạm vi ứng dụng, tác động, mức rủi ro và phương án xử lý.

### Phân rã hành động và giao action owner

| Action ID | Hành động | Action owner | Tiêu chí hoàn thành minh họa |
|---|---|---|---|
| A-01 | Đối chiếu danh sách nhân viên nghỉ việc với tài khoản trên các ứng dụng thuộc phạm vi và thu hồi quyền tồn dư | Trưởng nhóm IAM | Danh sách được đối chiếu; tài khoản không còn nhu cầu đã bị khóa/thu hồi; ngoại lệ được ghi nhận |
| A-02 | Bổ sung sự kiện nghỉ việc vào luồng tích hợp HR – IAM | Quản lý HR systems | Sự kiện kiểm thử được truyền đúng và tạo tác vụ thu hồi theo quy tắc đã duyệt |
| A-03 | Thiết lập danh mục ứng dụng và đầu mối xác nhận thu hồi ở nhà cung cấp | Vendor manager | Có danh sách dịch vụ, owner và xác nhận thu hồi theo quy trình hợp đồng |
| A-04 | Xây dựng kiểm soát rà soát tài khoản tồn dư định kỳ | Control owner IAM | Có quy trình, tần suất, phạm vi, người thực hiện và bằng chứng rà soát |
| A-05 | Kiểm tra hiệu quả kiểm soát sau triển khai | Chức năng assurance / an toàn thông tin theo phân công | Mẫu kiểm tra đạt tiêu chí, phát hiện được ghi nhận và xử lý |

Risk owner theo dõi phụ thuộc giữa HR systems, IAM, chủ sở hữu ứng dụng và nhà cung cấp. Nếu action owner không thể hoàn thành do thiếu danh mục ứng dụng, risk owner cần điều phối đơn vị sở hữu ứng dụng hoặc trình cấp quản lý giải quyết.

### Xác minh và đánh giá lại

Action owner nộp danh sách đối chiếu, nhật ký thu hồi, kết quả kiểm thử tích hợp và bằng chứng rà soát. Người xác minh kiểm tra mẫu và phạm vi. Risk owner đánh giá lại khả năng xảy ra và tác động sau khi kiểm soát hoạt động, xem xét tài khoản dịch vụ hoặc ngoại lệ còn tồn tại và trình chấp nhận rủi ro nếu vượt thẩm quyền.

Việc đóng các action item không tự động đóng rủi ro. Risk owner cần xác nhận kịch bản đã được giảm đến mức phù hợp, hoặc chuyển quyết định lên cấp có thẩm quyền.

## 17. Tình huống thực hành: hành động khắc phục phụ thuộc nhiều đơn vị

Một rủi ro gián đoạn dịch vụ được đánh giá cao vì hệ thống sao lưu chưa được kiểm thử khôi phục. Risk owner là lãnh đạo sở hữu dịch vụ. Kế hoạch xử lý gồm nâng cấp hạ tầng lưu trữ, cập nhật quy trình sao lưu, kiểm thử khôi phục và đào tạo nhóm trực vận hành.

Nếu giao toàn bộ việc này cho một action owner mà không tách đầu ra, tiến độ có thể khó theo dõi. Tổ chức có thể phân công:

- Quản lý hạ tầng làm action owner cho nâng cấp lưu trữ và cấu hình bản sao.
- Chủ quy trình vận hành làm action owner cho cập nhật lịch và thủ tục sao lưu.
- Trưởng nhóm ứng dụng làm action owner cho kiểm thử tính nhất quán dữ liệu sau khôi phục.
- Quản lý vận hành làm action owner cho đào tạo, diễn tập và bàn giao ca.

Risk owner điều phối các phụ thuộc và xác định thứ tự: không thể kiểm thử khôi phục toàn diện trước khi cấu hình và dữ liệu thử nghiệm sẵn sàng. Các action owner phải thống nhất mốc tích hợp, tiêu chí thành công và cách lưu bằng chứng. Nếu một hạng mục trễ làm toàn bộ kế hoạch không thể đạt mục tiêu, risk owner xem xét nguồn lực, biện pháp tạm thời và leo thang.

Sau triển khai, control owner tiếp nhận việc vận hành sao lưu và lịch kiểm thử định kỳ. Risk owner theo dõi kết quả khôi phục, thời gian đạt mục tiêu và rủi ro còn lại. Các action owner có thể đóng nhiệm vụ dự án sau khi bàn giao, trong khi trách nhiệm quản lý rủi ro và kiểm soát tiếp tục tồn tại.

## 18. Những sai lầm thường gặp

**Dùng một cột Owner cho cả rủi ro và hành động.** Người đọc không biết ai chịu trách nhiệm tổng thể và ai thực hiện từng việc. Cần có trường riêng cho risk owner và action owner.

**Chọn người phát hiện rủi ro làm risk owner theo mặc định.** Người phát hiện có thể là chuyên viên an toàn thông tin nhưng không có quyền quản lý hoạt động bị ảnh hưởng. Cần chọn owner theo trách nhiệm nghiệp vụ và thẩm quyền.

**Giao risk owner cho IT chỉ vì rủi ro liên quan công nghệ.** Hậu quả có thể thuộc về khách hàng hoặc quy trình nghiệp vụ. Cần xác định người chịu trách nhiệm với mục tiêu bị ảnh hưởng và phối hợp với IT.

**Giao action owner mà không có đầu ra cụ thể.** Hành động chung chung khó theo dõi và khó xác minh. Cần nêu phạm vi, tiêu chí, thời hạn và bằng chứng.

**Có nhiều action owner nhưng không có đầu mối.** Nhiều người tham gia không có nghĩa trách nhiệm rõ. Mỗi hành động cần một owner chính và danh sách người phối hợp.

**Nhầm action owner với control owner.** Người triển khai kiểm soát có thể kết thúc nhiệm vụ sau dự án; control owner vẫn phải duy trì kiểm soát. Cần bàn giao rõ.

**Cho rằng hoàn thành hành động là rủi ro đã được xử lý.** Hành động có thể không hiệu quả, không đủ phạm vi hoặc chưa được xác minh. Cần đánh giá lại rủi ro còn lại.

**Để action owner tự chấp nhận rủi ro.** Người thực hiện công việc không mặc nhiên có thẩm quyền quyết định mức rủi ro tổ chức sẽ giữ lại. Cần theo ma trận ủy quyền.

**Không báo sớm khi hành động trễ.** Trễ hạn có thể làm kiểm soát tạm thời mất hiệu lực hoặc rủi ro vượt ngưỡng. Action owner cần báo sớm và risk owner phải đánh giá tác động.

**Thay đổi owner mà không bàn giao.** Người mới có thể không biết giả định, quyết định và hành động đang mở. Cần hồ sơ bàn giao và xác nhận nhận trách nhiệm.

**Đo ownership bằng số lượng tên được điền.** Một cái tên không chứng minh người đó có thẩm quyền hoặc thực sự theo dõi. Cần đánh giá quyền hạn, chất lượng hành động, bằng chứng và kết quả quản lý rủi ro.

## 19. Câu hỏi tự kiểm tra

1. Risk owner chịu trách nhiệm giải trình về những nội dung nào trong vòng đời rủi ro?
2. Action owner khác risk owner ở đối tượng ownership và kết quả cần đạt như thế nào?
3. Vì sao người phát hiện rủi ro không nhất thiết là risk owner phù hợp?
4. Một hành động xử lý rủi ro cần có những thuộc tính nào để có thể giao việc và xác minh?
5. Phân biệt risk owner, action owner và control owner bằng ví dụ triển khai MFA.
6. Nếu action owner báo hành động không thể hoàn thành đúng hạn, cần thông báo và đánh giá những nội dung nào?
7. Vì sao hoàn thành hành động không đồng nghĩa rủi ro đã được chấp nhận hoặc đóng?
8. Ai có quyền chấp nhận rủi ro còn lại và khi nào cần leo thang?
9. Khi risk owner thay đổi, những thông tin nào cần được bàn giao?
10. Hãy xây dựng một ví dụ có một risk owner và ít nhất ba action owner cho cùng một rủi ro.

## Kết luận

Risk owner chịu trách nhiệm giải trình về việc quản lý rủi ro xuyên suốt vòng đời, từ xác nhận kịch bản và đánh giá đến lựa chọn phương án, theo dõi hành động, xem xét rủi ro còn lại và leo thang quyết định. Action owner chịu trách nhiệm hoàn thành một hành động cụ thể với phạm vi, đầu ra, thời hạn, nguồn lực và bằng chứng rõ ràng. Một rủi ro có thể có nhiều hành động và nhiều action owner, nhưng cần một risk owner chính thức để điều phối tổng thể. Khi phân biệt rõ hai vai trò với asset owner và control owner, tổ chức có thể chuyển quyết định xử lý thành công việc có thể theo dõi, xác minh và giải trình; đồng thời bảo đảm việc chấp nhận rủi ro còn lại được thực hiện đúng thẩm quyền.
