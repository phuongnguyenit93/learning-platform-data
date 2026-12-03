# Control framework là gì

Một tổ chức có thể sở hữu nhiều chính sách, quy trình, công cụ bảo mật và yêu cầu tuân thủ nhưng vẫn khó biết liệu các biện pháp đó có bảo vệ đúng tài sản và mục tiêu hay không. Các phòng ban có thể dùng thuật ngữ khác nhau cho cùng một hoạt động, thực hiện kiểm soát trùng lặp hoặc bỏ sót một rủi ro quan trọng. **Control framework (khung kiểm soát)** cung cấp cấu trúc chung để tổ chức xác định mục tiêu kiểm soát, lựa chọn biện pháp, phân công trách nhiệm, triển khai và đánh giá hiệu lực một cách nhất quán.

Trong quản trị rủi ro an toàn thông tin, khung kiểm soát giúp chuyển yêu cầu bảo vệ tài sản thành các hoạt động cụ thể có thể vận hành và kiểm tra. Khung này liên kết mục tiêu kinh doanh, chính sách, rủi ro, kiểm soát, bằng chứng và hoạt động giám sát. Nó cũng hỗ trợ tổ chức giải thích vì sao một kiểm soát được chọn, rủi ro nào mà kiểm soát đó xử lý và kết quả nào cho thấy kiểm soát đang hoạt động.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích khái niệm, mục đích và các thành phần cơ bản của một control framework.
- Phân biệt khung kiểm soát với chính sách, tiêu chuẩn, quy trình, danh mục kiểm soát và bằng chứng.
- Nhận biết cách khung kiểm soát kết nối mục tiêu, rủi ro, kiểm soát, trách nhiệm và giám sát.
- Mô tả các cách phân loại kiểm soát theo chức năng, phương thức triển khai và lĩnh vực áp dụng.
- So sánh ở mức khái quát một số khung và tài liệu tham chiếu phổ biến.
- Lựa chọn và điều chỉnh khung kiểm soát theo bối cảnh, nghĩa vụ và mức độ rủi ro của tổ chức.
- Xây dựng ví dụ ánh xạ từ rủi ro đến mục tiêu kiểm soát, hoạt động kiểm soát và bằng chứng.

## 1. Khái niệm control framework

**Control framework** là cấu trúc có tổ chức gồm các nguyên tắc, thành phần, mục tiêu, lĩnh vực hoặc yêu cầu kiểm soát, được dùng để định hướng cách thiết kế, lựa chọn, triển khai, vận hành và đánh giá các biện pháp kiểm soát. Khung cung cấp ngôn ngữ và cách sắp xếp chung để nhiều nhóm có thể phối hợp trong quản trị.

Trong an toàn thông tin, kiểm soát (control) là biện pháp duy trì hoặc thay đổi rủi ro. Kiểm soát có thể là chính sách, quy trình, cơ chế kỹ thuật, trách nhiệm, hoạt động giám sát hoặc kết hợp nhiều thành phần. Ví dụ, kiểm soát truy cập không chỉ là một tính năng đăng nhập; nó có thể bao gồm quy định cấp quyền, phê duyệt của chủ sở hữu dữ liệu, xác thực, ghi nhật ký, rà soát định kỳ và thu hồi quyền khi không còn nhu cầu.

Khung kiểm soát giúp trả lời:

- Tổ chức muốn đạt kết quả bảo vệ nào?
- Những rủi ro và nghĩa vụ nào cần được kiểm soát?
- Những loại kiểm soát nào cần có để hỗ trợ mục tiêu?
- Ai chịu trách nhiệm thiết kế, thực hiện, giám sát và đánh giá?
- Cần bằng chứng nào để chứng minh kiểm soát được thiết kế và vận hành?
- Làm thế nào nhận biết kiểm soát không hiệu quả hoặc không còn phù hợp?

Một khung có thể được áp dụng cho toàn tổ chức, một hệ thống, một quy trình hoặc một phạm vi cụ thể như quản lý nhà cung cấp. Phạm vi áp dụng phải được xác định rõ để tránh hiểu rằng một bộ kiểm soát của dự án đã bao phủ mọi hoạt động.

### 1.1. Khung kiểm soát không phải là một công cụ đơn lẻ

Khung kiểm soát không nhất thiết là một phần mềm, bảng tính hay danh sách câu hỏi. Các công cụ đó có thể hỗ trợ lưu trữ và theo dõi, nhưng khung còn xác định logic quản trị: mục tiêu nào cần đạt, rủi ro nào cần xử lý, vai trò nào chịu trách nhiệm và cách đánh giá kết quả.

Một bảng liệt kê hàng trăm biện pháp nhưng không gắn với mục tiêu, rủi ro, chủ sở hữu và bằng chứng có thể trở thành danh sách kiểm tra hình thức. Ngược lại, một khung được áp dụng có chủ đích giúp tổ chức chọn đúng kiểm soát, xác định phạm vi, giải thích ngoại lệ và theo dõi cải tiến.

### 1.2. Ví dụ đơn giản

Một tổ chức muốn bảo vệ hồ sơ nhân viên khỏi truy cập trái phép. Mục tiêu kiểm soát có thể là chỉ người có nhiệm vụ được phép truy cập hồ sơ. Hoạt động kiểm soát có thể gồm phê duyệt quyền theo vai trò, xác thực mạnh, ghi nhật ký và rà soát quyền định kỳ. Bằng chứng có thể là yêu cầu cấp quyền, phê duyệt, cấu hình xác thực, nhật ký và biên bản rà soát.

Khung kiểm soát giúp tổ chức xác định các hoạt động này thuộc lĩnh vực nào, yêu cầu nào cần áp dụng, ai sở hữu và cách đánh giá. Nhờ đó, bộ phận nhân sự, công nghệ thông tin, an toàn thông tin và kiểm toán có thể dùng cùng một cách mô tả.

## 2. Vì sao tổ chức cần khung kiểm soát?

Khi tổ chức phát triển, hệ thống, dữ liệu, nhà cung cấp và nghĩa vụ ngày càng đa dạng. Nếu từng bộ phận tự xây kiểm soát theo cách riêng, tổ chức có thể gặp những vấn đề sau:

- **Thiếu bao phủ:** một rủi ro quan trọng không có kiểm soát hoặc không có người chịu trách nhiệm.
- **Trùng lặp:** nhiều nhóm thực hiện các hoạt động tương tự nhưng dùng biểu mẫu và lịch khác nhau, làm tăng chi phí.
- **Không nhất quán:** cùng một loại tài sản được bảo vệ theo tiêu chí khác nhau mà không có lý do rõ ràng.
- **Khó chứng minh:** chính sách có nêu yêu cầu nhưng không có bằng chứng vận hành hoặc không biết bằng chứng nằm ở đâu.
- **Khó đánh giá:** kết quả kiểm tra giữa các đơn vị không thể so sánh vì tiêu chí và cách diễn giải khác nhau.
- **Khó thích ứng:** thay đổi công nghệ, mối đe dọa, yêu cầu pháp lý hoặc mô hình kinh doanh không được chuyển thành thay đổi kiểm soát kịp thời.

Khung kiểm soát giúp tạo một cấu trúc chung để xác định phạm vi, phân công trách nhiệm và theo dõi khoảng trống. Nó cũng hỗ trợ lãnh đạo nhìn thấy mối liên hệ giữa đầu tư kiểm soát và mức độ bảo vệ mục tiêu.

### 2.1. Lợi ích trong quản trị rủi ro

Khung kiểm soát có thể hỗ trợ:

1. **Chuyển mục tiêu thành hành động:** diễn giải mục tiêu bảo vệ dữ liệu, dịch vụ và hoạt động thành mục tiêu kiểm soát cụ thể.
2. **Ưu tiên theo rủi ro:** tập trung nguồn lực vào các rủi ro có khả năng hoặc tác động đáng kể.
3. **Phân định trách nhiệm:** chỉ rõ người thiết kế, người vận hành, người giám sát và người phê duyệt ngoại lệ.
4. **Chuẩn hóa bằng chứng:** xác định loại hồ sơ cần lưu, nguồn tạo và thời hạn rà soát.
5. **Đo lường và cải tiến:** theo dõi mức triển khai, hiệu lực và các điểm cần khắc phục.
6. **Hỗ trợ giải trình:** cung cấp cấu trúc để báo cáo cho lãnh đạo, kiểm toán, khách hàng hoặc bên giám sát.

Khung không tự bảo đảm rằng tổ chức an toàn. Kết quả phụ thuộc vào việc lựa chọn phù hợp, triển khai đúng, vận hành đều đặn và xử lý khi kiểm soát thất bại.

## 3. Các thành phần cơ bản của khung kiểm soát

Một khung kiểm soát có thể được tổ chức theo nhiều cách, nhưng thường cần những thành phần sau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Nguyên tắc và phạm vi | Nêu định hướng, đối tượng và ranh giới áp dụng | Áp dụng cho hệ thống xử lý dữ liệu khách hàng |
| Mục tiêu kiểm soát | Mô tả kết quả cần đạt | Chỉ người được ủy quyền mới truy cập dữ liệu |
| Lĩnh vực kiểm soát | Nhóm các mục tiêu có liên quan | Quản lý danh tính, bảo vệ dữ liệu, vận hành, ứng phó sự cố |
| Hoạt động kiểm soát | Mô tả biện pháp cụ thể | Phê duyệt quyền, xác thực mạnh, rà soát tài khoản |
| Chủ sở hữu | Phân công trách nhiệm | Chủ sở hữu dữ liệu, quản trị hệ thống, chủ sở hữu kiểm soát |
| Tiêu chí triển khai | Xác định yêu cầu, tần suất, phạm vi và ngoại lệ | Rà soát quyền mỗi quý và khi nhân sự thay đổi |
| Bằng chứng | Chứng minh thiết kế và vận hành | Danh sách quyền, phê duyệt, nhật ký, báo cáo rà soát |
| Đánh giá và giám sát | Đo lường hiệu lực, phát hiện sai lệch | Kiểm tra mẫu tài khoản và theo dõi hành động khắc phục |
| Quản lý thay đổi | Cập nhật khi bối cảnh thay đổi | Rà soát sau khi thêm hệ thống hoặc nhà cung cấp mới |

### 3.1. Nguyên tắc và phạm vi

Nguyên tắc xác định cách tổ chức tiếp cận kiểm soát. Ví dụ: quản lý rủi ro dựa trên bằng chứng; phân quyền theo nhu cầu công việc; trách nhiệm phải rõ ràng; kiểm soát cần tương xứng với mức độ quan trọng của tài sản; ngoại lệ phải được phê duyệt và theo dõi.

Phạm vi cần chỉ ra đơn vị, quy trình, địa điểm, hệ thống, dữ liệu và bên thứ ba được bao phủ. Nếu một hệ thống có nhiều môi trường hoặc nhiều đơn vị vận hành, cần xác định môi trường nào áp dụng yêu cầu nào.

### 3.2. Mục tiêu kiểm soát và hoạt động kiểm soát

Mục tiêu kiểm soát mô tả kết quả mong muốn. Hoạt động kiểm soát mô tả việc tổ chức làm để đạt kết quả đó.

Ví dụ:

- Mục tiêu: bảo đảm quyền truy cập được cấp phù hợp với nhiệm vụ.
- Hoạt động: người quản lý phê duyệt yêu cầu; hệ thống cấp quyền theo vai trò; quyền đặc biệt được giới hạn; danh sách quyền được rà soát theo lịch.
- Bằng chứng: yêu cầu và phê duyệt, cấu hình vai trò, nhật ký cấp quyền và kết quả rà soát.

Một mục tiêu có thể cần nhiều hoạt động kiểm soát. Một hoạt động cũng có thể hỗ trợ nhiều mục tiêu. Vì vậy, cần mô tả mối liên hệ thay vì giả định mỗi mục tiêu chỉ tương ứng một biện pháp.

### 3.3. Chủ sở hữu và trách nhiệm

Mỗi kiểm soát cần có người hoặc vai trò chịu trách nhiệm. Trách nhiệm có thể được phân tách:

- Người thiết kế xác định cách kiểm soát xử lý rủi ro và yêu cầu cần đạt.
- Chủ sở hữu kiểm soát chịu trách nhiệm bảo đảm kiểm soát được vận hành.
- Người thực hiện tiến hành hoạt động cụ thể và lưu bằng chứng.
- Người giám sát theo dõi chỉ số, ngoại lệ và vấn đề.
- Người đánh giá độc lập kiểm tra thiết kế hoặc hiệu lực theo phạm vi được giao.

Trong tổ chức nhỏ, một người có thể kiêm nhiều vai trò. Tuy nhiên, các quyết định quan trọng như phê duyệt quyền đặc quyền hoặc chấp nhận rủi ro cao cần tuân thủ cơ chế phân tách trách nhiệm phù hợp.

### 3.4. Bằng chứng và tiêu chí đánh giá

Khung kiểm soát cần nêu loại bằng chứng phù hợp với từng hoạt động. Ví dụ, yêu cầu rà soát quyền cần có danh sách tài khoản trong phạm vi, người rà soát, thời điểm, kết quả và bằng chứng xử lý quyền không còn cần thiết.

Tiêu chí đánh giá cần làm rõ thế nào là đạt, không đạt hoặc cần cải thiện. Tiêu chí nên đo lường được khi có thể, nhưng không nên tạo chỉ số chỉ để đạt mục tiêu báo cáo. Một tỷ lệ hoàn thành cao không chứng minh kiểm soát hiệu quả nếu phạm vi kiểm tra bỏ sót tài khoản quan trọng.

## 4. Phân loại kiểm soát

Phân loại giúp người quản trị hiểu kiểm soát tác động vào rủi ro ở đâu và được triển khai bằng cách nào. Một kiểm soát có thể đồng thời thuộc nhiều nhóm phân loại.

### 4.1. Theo chức năng

| Loại kiểm soát | Mục đích | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Ngăn nguyên nhân dẫn đến sự kiện hoặc giảm khả năng sự kiện xảy ra | Xác thực mạnh, phân quyền tối thiểu, phân đoạn mạng |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch đã xảy ra hay đang diễn ra | Giám sát nhật ký, cảnh báo đăng nhập bất thường, đối soát giao dịch |
| Khắc phục (corrective) | Khôi phục trạng thái hoặc giảm hậu quả sau sự kiện | Thu hồi khóa, khôi phục từ bản sao lưu, sửa cấu hình |
| Răn đe (deterrent) | Làm giảm động cơ hoặc ý định thực hiện hành vi không phù hợp | Quy định xử lý vi phạm, thông báo giám sát, kiểm tra tuân thủ |
| Bù trừ (compensating) | Giảm rủi ro khi kiểm soát dự kiến không thể triển khai đầy đủ | Cô lập hệ thống cũ, tăng giám sát và giới hạn truy cập |
| Chỉ đạo (directive) | Định hướng hành vi và cách thực hiện | Chính sách, tiêu chuẩn, hướng dẫn và đào tạo |

Một biện pháp có thể đảm nhiệm nhiều chức năng. Ví dụ, cảnh báo đăng nhập đặc quyền vừa có chức năng phát hiện, vừa có thể tạo tác dụng răn đe khi người dùng biết hoạt động được giám sát.

### 4.2. Theo phương thức triển khai

- **Thủ công:** con người thực hiện theo quy trình, ví dụ quản lý phê duyệt quyền truy cập.
- **Tự động:** hệ thống thực hiện theo cấu hình hoặc quy tắc, ví dụ tự khóa phiên không hoạt động.
- **Kết hợp:** hệ thống hỗ trợ nhưng con người vẫn phải xem xét hoặc quyết định, ví dụ công cụ phát hiện giao dịch bất thường và chuyên viên điều tra cảnh báo.

Kiểm soát thủ công có thể linh hoạt nhưng dễ phụ thuộc vào con người và bằng chứng thực hiện. Kiểm soát tự động có thể nhất quán ở quy mô lớn nhưng phụ thuộc cấu hình, chất lượng dữ liệu và quản lý thay đổi. Kiểm soát kết hợp cần làm rõ điểm bàn giao giữa hệ thống và người thực hiện.

### 4.3. Theo lĩnh vực áp dụng

| Lĩnh vực | Ví dụ kiểm soát |
|---|---|
| Quản trị và tổ chức | Chính sách an toàn thông tin, phân công vai trò, giám sát của lãnh đạo |
| Con người | Kiểm tra trước tuyển dụng theo quy định, đào tạo, thu hồi quyền khi nghỉ việc |
| Vật lý | Kiểm soát ra vào, camera, bảo vệ phòng máy và thiết bị |
| Công nghệ | Xác thực, mã hóa, cấu hình an toàn, quản lý bản vá và ghi nhật ký |
| Dữ liệu | Phân loại, giới hạn chia sẻ, sao lưu, lưu giữ và xóa dữ liệu |
| Vận hành | Quản lý thay đổi, quản lý lỗ hổng, giám sát và ứng phó sự cố |
| Bên thứ ba | Thẩm định nhà cung cấp, điều khoản bảo mật, giám sát dịch vụ và kế hoạch thoát |

Không nên coi các nhóm này là những ngăn tách biệt. Một rủi ro về dữ liệu khách hàng có thể cần chính sách, đào tạo, kiểm soát truy cập, mã hóa, quản lý nhà cung cấp và giám sát cùng lúc.

### 4.4. Phân loại theo thời điểm tác động

Có thể xem kiểm soát theo vị trí trong chuỗi rủi ro:

**Nguyên nhân → Sự kiện → Hệ quả**

- Kiểm soát xử lý nguyên nhân làm giảm điều kiện tạo rủi ro.
- Kiểm soát trước sự kiện ngăn sự kiện xảy ra hoặc giảm khả năng thành công.
- Kiểm soát phát hiện nhận biết sự kiện càng sớm càng tốt.
- Kiểm soát giảm nhẹ hạn chế phạm vi hoặc mức độ hệ quả.
- Kiểm soát khôi phục giúp đưa hoạt động về trạng thái chấp nhận được.

Phân loại này giúp nhóm đánh giá nhận ra một hệ thống có thể có nhiều biện pháp phòng ngừa nhưng thiếu khả năng phát hiện hoặc khôi phục. Một chương trình kiểm soát cân bằng cần xem xét cả trước, trong và sau sự kiện.

## 5. Khung kiểm soát, chính sách, tiêu chuẩn và quy trình

Các thuật ngữ thường được dùng cùng nhau nhưng có vai trò khác nhau. Phân biệt rõ giúp xây dựng hệ thống tài liệu dễ hiểu và tránh nhầm lẫn giữa yêu cầu với cách thực hiện.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Khung kiểm soát | Tổ chức sắp xếp mục tiêu và lĩnh vực kiểm soát theo cấu trúc nào? | Khung quản trị và kiểm soát an toàn thông tin |
| Chính sách | Tổ chức cam kết hoặc yêu cầu điều gì? | Chính sách kiểm soát truy cập |
| Tiêu chuẩn | Mức yêu cầu cụ thể tối thiểu là gì? | Yêu cầu xác thực, độ dài khóa hoặc cấu hình mã hóa |
| Quy trình | Ai làm gì, khi nào và theo bước nào? | Quy trình cấp và thu hồi tài khoản |
| Hướng dẫn | Thực hiện một công việc cụ thể ra sao? | Hướng dẫn cấu hình xác thực đa yếu tố |
| Danh mục kiểm soát | Những kiểm soát cụ thể nào được định nghĩa hoặc lựa chọn? | Danh mục kiểm soát truy cập, sao lưu và giám sát |
| Bằng chứng | Có gì chứng minh yêu cầu đã được triển khai và vận hành? | Nhật ký, phiếu phê duyệt, báo cáo rà soát |

Một khung có thể tham chiếu nhiều chính sách, tiêu chuẩn và quy trình. Chính sách có thể đặt yêu cầu ở cấp cao; tiêu chuẩn cụ thể hóa mức tối thiểu; quy trình xác định cách thực hiện; bằng chứng chứng minh việc thực hiện.

Ví dụ, khung kiểm soát xác định lĩnh vực quản lý danh tính. Chính sách yêu cầu quyền truy cập phải được phê duyệt. Tiêu chuẩn yêu cầu tài khoản đặc quyền dùng xác thực mạnh. Quy trình quy định các bước cấp quyền. Nhật ký và phiếu phê duyệt là bằng chứng cho thấy hoạt động đã diễn ra.

## 6. Một số khung và tài liệu tham chiếu phổ biến

Không có một khung duy nhất phù hợp cho mọi tổ chức. Một số khung tập trung vào quản trị và mục tiêu tổ chức; một số đưa ra kết quả an ninh ở mức khái quát; một số cung cấp danh mục kiểm soát chi tiết hoặc yêu cầu đối với hệ thống quản lý.

| Khung hoặc tài liệu | Trọng tâm chính | Cách thường được sử dụng |
|---|---|---|
| ISO/IEC 27001 | Yêu cầu đối với hệ thống quản lý an toàn thông tin (ISMS) | Thiết lập, vận hành, đánh giá và cải tiến ISMS trong phạm vi xác định |
| ISO/IEC 27002 | Hướng dẫn tham chiếu các biện pháp kiểm soát an toàn thông tin | Hỗ trợ lựa chọn, diễn giải và triển khai kiểm soát |
| NIST Cybersecurity Framework (CSF) | Kết quả và năng lực quản trị rủi ro an ninh mạng | Đánh giá trạng thái hiện tại, xác định trạng thái mục tiêu và ưu tiên cải thiện |
| NIST SP 800-53 | Danh mục kiểm soát bảo mật và quyền riêng tư cho hệ thống và tổ chức | Chọn và điều chỉnh bộ kiểm soát theo mức độ quan trọng và yêu cầu áp dụng |
| COBIT | Quản trị và quản lý thông tin, công nghệ doanh nghiệp | Liên kết mục tiêu doanh nghiệp, mục tiêu quản trị và thực hành quản lý CNTT |
| COSO Internal Control – Integrated Framework | Hệ thống kiểm soát nội bộ phục vụ mục tiêu vận hành, báo cáo và tuân thủ | Thiết kế và đánh giá kiểm soát nội bộ ở phạm vi doanh nghiệp |

Các tài liệu trên có mục đích, cấu trúc và mức độ chi tiết khác nhau. Không nên coi chúng là các danh sách tương đương hoặc thay thế lẫn nhau. Tổ chức có thể kết hợp nhiều nguồn tham chiếu nếu xác định rõ mục tiêu và cách ánh xạ.

### 6.1. ISO/IEC 27001 và ISO/IEC 27002

ISO/IEC 27001 đưa ra yêu cầu đối với hệ thống quản lý an toàn thông tin. Tổ chức xác định bối cảnh, phạm vi, đánh giá và xử lý rủi ro, vận hành, đánh giá hiệu lực và cải tiến ISMS. Phụ lục A của tiêu chuẩn cung cấp bộ tham chiếu kiểm soát để tổ chức xem xét trong quá trình xử lý rủi ro và lập tuyên bố áp dụng theo yêu cầu tiêu chuẩn.

ISO/IEC 27002 cung cấp hướng dẫn về các biện pháp kiểm soát an toàn thông tin. Nó giúp hiểu mục đích và cách triển khai kiểm soát. Việc có một kiểm soát trong tài liệu tham chiếu không có nghĩa mọi tổ chức phải áp dụng giống nhau; lựa chọn cần dựa trên đánh giá rủi ro, nghĩa vụ và phạm vi ISMS.

### 6.2. NIST Cybersecurity Framework

NIST CSF cung cấp một cách tổ chức kết quả an ninh mạng ở cấp cao để quản trị và trao đổi về rủi ro. Trong phiên bản 2.0, các chức năng cốt lõi gồm:

- **Govern:** thiết lập và giám sát chiến lược, chính sách, vai trò và kỳ vọng quản trị rủi ro.
- **Identify:** hiểu tài sản, bối cảnh, rủi ro và cơ hội cải thiện.
- **Protect:** triển khai biện pháp bảo vệ để giảm khả năng và tác động.
- **Detect:** phát hiện và phân tích sự kiện an ninh mạng.
- **Respond:** ứng phó với sự cố đã phát hiện.
- **Recover:** khôi phục năng lực và dịch vụ sau sự cố.

Các chức năng giúp tổ chức xem xét toàn bộ vòng đời quản trị rủi ro. CSF có thể hỗ trợ đánh giá trạng thái hiện tại và xác định trạng thái mục tiêu; tổ chức vẫn cần lựa chọn thực hành, kiểm soát và bằng chứng cụ thể phù hợp với môi trường của mình.

### 6.3. NIST SP 800-53

NIST SP 800-53 cung cấp danh mục kiểm soát bảo mật và quyền riêng tư. Danh mục này được tổ chức theo các họ kiểm soát và có thể được lựa chọn, điều chỉnh theo loại hệ thống, mức độ tác động và yêu cầu áp dụng. Tổ chức cần xác định phiên bản, tài liệu bổ trợ và hướng dẫn lựa chọn phù hợp với bối cảnh.

Một danh mục chi tiết hữu ích khi cần đặc tả kiểm soát ở cấp hệ thống. Tuy nhiên, việc chọn nhiều kiểm soát không tự động làm giảm rủi ro; cần xem xét khả năng triển khai, tính phù hợp, hiệu lực và chi phí vận hành.

### 6.4. COBIT và COSO

COBIT hỗ trợ quản trị và quản lý thông tin, công nghệ doanh nghiệp, kết nối mục tiêu doanh nghiệp với các mục tiêu quản trị và thực hành quản lý. Nó hữu ích khi tổ chức muốn làm rõ cách công nghệ hỗ trợ mục tiêu, cách ra quyết định và cách đo lường hiệu quả quản trị.

COSO Internal Control – Integrated Framework tập trung vào kiểm soát nội bộ trong phạm vi doanh nghiệp, bao gồm các mục tiêu vận hành, báo cáo và tuân thủ. Khung này rộng hơn an toàn thông tin thuần túy; tổ chức có thể dùng nó để đặt kiểm soát an toàn thông tin trong bức tranh kiểm soát nội bộ chung.

## 7. Lựa chọn và điều chỉnh khung kiểm soát

Chọn khung chỉ vì nó phổ biến hoặc được một tổ chức khác sử dụng có thể tạo ra bộ kiểm soát quá nặng hoặc không giải quyết đúng rủi ro. Cần bắt đầu từ bối cảnh và mục tiêu của chính tổ chức.

### 7.1. Các yếu tố cần xem xét

- **Mục tiêu kinh doanh:** tổ chức cung cấp sản phẩm hoặc dịch vụ gì, phụ thuộc vào hệ thống nào và cần duy trì hoạt động nào?
- **Tài sản và dữ liệu:** loại dữ liệu, mức độ nhạy cảm, giá trị và luồng xử lý ra sao?
- **Mối đe dọa và điểm yếu:** những tình huống nào có khả năng xảy ra và ảnh hưởng đáng kể?
- **Nghĩa vụ:** luật, quy định, hợp đồng, yêu cầu khách hàng hoặc cam kết nội bộ nào áp dụng?
- **Quy mô và năng lực:** tổ chức có nhân lực, ngân sách, công nghệ và khả năng vận hành kiểm soát nào?
- **Môi trường công nghệ:** hệ thống tại chỗ, đám mây, thiết bị đầu cuối, tích hợp và nhà cung cấp có đặc điểm gì?
- **Mức trưởng thành hiện tại:** quy trình đã được định nghĩa, triển khai, đo lường và cải tiến đến đâu?
- **Khả năng kiểm tra:** có thể thu thập bằng chứng và đánh giá hiệu lực của kiểm soát không?

### 7.2. Quy trình lựa chọn

1. **Xác định phạm vi:** nêu đơn vị, hệ thống, dữ liệu, quy trình và mục tiêu.
2. **Xác định nghĩa vụ bắt buộc:** lập danh sách yêu cầu pháp lý, hợp đồng và yêu cầu quản trị có hiệu lực.
3. **Đánh giá rủi ro:** xác định kịch bản, khả năng, tác động và rủi ro còn lại theo phương pháp của tổ chức.
4. **Chọn nguồn tham chiếu:** chọn khung, tiêu chuẩn hoặc danh mục kiểm soát có nội dung phù hợp.
5. **Ánh xạ yêu cầu:** liên kết mục tiêu tổ chức, rủi ro, yêu cầu và kiểm soát hiện có.
6. **Phân tích khoảng trống:** xác định kiểm soát thiếu, chưa đủ phạm vi, chưa vận hành hoặc chưa có bằng chứng.
7. **Ưu tiên triển khai:** xếp thứ tự theo rủi ro, nghĩa vụ, phụ thuộc, chi phí và thời gian.
8. **Phê duyệt và truyền đạt:** thống nhất phạm vi, vai trò, ngoại lệ và kế hoạch triển khai.
9. **Theo dõi và cải tiến:** đánh giá hiệu lực, cập nhật khi rủi ro hoặc bối cảnh thay đổi.

### 7.3. Điều chỉnh có kiểm soát

Điều chỉnh (tailoring) là lựa chọn, bổ sung, thay đổi cách áp dụng hoặc xác định mức độ thực hiện kiểm soát phù hợp với bối cảnh. Điều chỉnh không có nghĩa bỏ qua yêu cầu bắt buộc. Với mỗi kiểm soát được điều chỉnh hoặc không áp dụng, cần ghi:

- Phạm vi và lý do.
- Rủi ro hoặc yêu cầu liên quan.
- Bằng chứng hỗ trợ quyết định.
- Biện pháp thay thế hoặc kiểm soát bù trừ nếu cần.
- Người có thẩm quyền phê duyệt.
- Thời hạn và điều kiện xem xét lại.

Ví dụ, một ứng dụng nội bộ không lưu dữ liệu thanh toán có thể không cần một số biện pháp chuyên biệt dành cho môi trường xử lý thanh toán. Tuy nhiên, tổ chức vẫn cần xác minh phạm vi dữ liệu và các luồng tích hợp trước khi kết luận kiểm soát đó không liên quan.

## 8. Ánh xạ từ rủi ro đến kiểm soát

Ánh xạ (mapping) giúp chứng minh kiểm soát được chọn để xử lý rủi ro nào và đáp ứng mục tiêu hoặc yêu cầu nào. Việc ánh xạ cũng giúp nhận ra một kiểm soát có thể đáp ứng nhiều yêu cầu và một yêu cầu có thể cần nhiều kiểm soát.

### 8.1. Các lớp ánh xạ

Một chuỗi truy vết có thể được tổ chức như sau:

**Mục tiêu kinh doanh → Tài sản → Kịch bản rủi ro → Mục tiêu kiểm soát → Hoạt động kiểm soát → Bằng chứng → Kết quả đánh giá**

Ví dụ:

| Lớp | Nội dung minh họa |
|---|---|
| Mục tiêu kinh doanh | Bảo vệ hồ sơ nhân viên và duy trì hoạt động nhân sự |
| Tài sản | Cơ sở dữ liệu nhân sự |
| Kịch bản rủi ro | Tài khoản đã nghỉ việc vẫn truy cập được dữ liệu do thu hồi quyền chậm |
| Mục tiêu kiểm soát | Chỉ tài khoản có nhu cầu công việc hợp lệ được phép truy cập |
| Hoạt động kiểm soát | Nhận thông báo thay đổi nhân sự, vô hiệu hóa tài khoản, rà soát quyền và giám sát đăng nhập |
| Bằng chứng | Yêu cầu nghỉ việc, dấu thời gian thông báo, nhật ký vô hiệu hóa, báo cáo rà soát |
| Kết quả đánh giá | Tỷ lệ thu hồi đúng hạn, ngoại lệ, phát hiện và hành động khắc phục |

### 8.2. Ma trận ánh xạ

Ma trận có thể lưu nhiều quan hệ giữa kiểm soát và rủi ro:

| Mã rủi ro | Mục tiêu kiểm soát | Kiểm soát | Chủ sở hữu | Bằng chứng chính |
|---|---|---|---|---|
| R-01 | Thu hồi quyền khi không còn nhu cầu | Quy trình thay đổi trạng thái nhân sự và vô hiệu hóa tài khoản | Nhân sự và quản trị danh tính | Hồ sơ thay đổi, nhật ký tài khoản |
| R-01 | Phát hiện truy cập bất thường | Cảnh báo đăng nhập từ tài khoản đã hết hiệu lực hoặc có hành vi bất thường | Vận hành an toàn thông tin | Cảnh báo, hồ sơ điều tra |
| R-02 | Bảo đảm khả năng khôi phục | Sao lưu và thử khôi phục theo phạm vi xác định | Chủ sở hữu hệ thống | Báo cáo sao lưu, kết quả thử khôi phục |

Ma trận cần được duy trì khi thay đổi tài sản, hệ thống, kiểm soát hoặc yêu cầu. Nếu chỉ cập nhật một danh sách kiểm soát mà không cập nhật liên kết đến rủi ro, tổ chức có thể không biết kiểm soát nào đang hỗ trợ mục tiêu nào.

### 8.3. Tránh ánh xạ hình thức

Một kiểm soát được gắn với nhiều yêu cầu không có nghĩa nó đáp ứng tất cả các yêu cầu đó. Cần đọc nội dung, mục đích, phạm vi và tiêu chí đánh giá của từng yêu cầu. Ghi chú lý do ánh xạ và các điều kiện cần thiết để tránh kết luận quá mức.

Ví dụ, một hệ thống có chức năng ghi nhật ký không tự động đáp ứng mọi yêu cầu giám sát. Cần xem loại sự kiện được ghi, độ đầy đủ, đồng bộ thời gian, bảo vệ nhật ký, thời gian lưu, khả năng cảnh báo và quy trình điều tra.

## 9. Thiết kế, triển khai và đánh giá hiệu lực kiểm soát

Một khung kiểm soát chỉ có ý nghĩa khi các biện pháp được triển khai và vận hành. Cần phân biệt ba khía cạnh:

- **Hiệu quả thiết kế (design effectiveness):** nếu được thực hiện như dự kiến, kiểm soát có đủ khả năng xử lý rủi ro và đạt mục tiêu không?
- **Triển khai (implementation):** kiểm soát đã thực sự được đưa vào môi trường và phạm vi cần bảo vệ chưa?
- **Hiệu lực vận hành (operating effectiveness):** kiểm soát có hoạt động nhất quán, đúng người, đúng thời điểm và đúng phạm vi trong kỳ đánh giá không?

Ví dụ, quy trình yêu cầu rà soát quyền mỗi quý có thể được thiết kế phù hợp. Nếu không có bằng chứng quy trình đã được áp dụng cho hệ thống mới, triển khai chưa đầy đủ. Nếu các kỳ rà soát được thực hiện nhưng không xử lý quyền dư thừa, hiệu lực vận hành vẫn có vấn đề.

### 9.1. Tiêu chí đánh giá

Khi đánh giá một kiểm soát, cần xác định:

- Mục tiêu và rủi ro mà kiểm soát xử lý.
- Phạm vi tài sản, hệ thống, người dùng và thời gian.
- Tần suất, người thực hiện và người phê duyệt.
- Điều kiện đầu vào và kết quả mong muốn.
- Bằng chứng được tạo ra và cách bảo vệ bằng chứng.
- Ngoại lệ, lỗi, sự cố và cách xử lý.
- Mức phụ thuộc vào các kiểm soát hoặc nhà cung cấp khác.

### 9.2. Chỉ số theo dõi

Một số chỉ số có thể hỗ trợ giám sát:

| Chỉ số | Ý nghĩa | Cần thận trọng với |
|---|---|---|
| Tỷ lệ yêu cầu quyền có phê duyệt | Mức tuân thủ bước phê duyệt | Hồ sơ có thể đủ chữ ký nhưng phê duyệt sai vai trò |
| Thời gian thu hồi quyền sau nghỉ việc | Khả năng xử lý thay đổi nhân sự | Trung bình có thể che giấu trường hợp chậm nghiêm trọng |
| Tỷ lệ cảnh báo được xử lý trong thời hạn | Khả năng phản hồi giám sát | Đóng cảnh báo nhanh không đồng nghĩa xử lý đúng |
| Tỷ lệ thử khôi phục đạt yêu cầu | Khả năng phục hồi dữ liệu | Mẫu thử có thể không đại diện cho dữ liệu quan trọng |
| Số ngoại lệ kiểm soát còn mở | Mức tồn đọng cần quản lý | Số lượng ít không có nghĩa tác động thấp |

Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, mục tiêu và cách xử lý khi vượt ngưỡng. Không nên dùng một chỉ số đơn lẻ làm bằng chứng duy nhất về hiệu lực.

## 10. Quản trị ngoại lệ và kiểm soát bù trừ

Không phải kiểm soát nào cũng có thể triển khai giống nhau trong mọi môi trường. Có thể tồn tại hệ thống cũ, hạn chế nhà cung cấp, ràng buộc vận hành hoặc yêu cầu đặc thù. Khi một yêu cầu không thể đáp ứng đầy đủ, tổ chức cần quản lý ngoại lệ có kiểm soát.

Một hồ sơ ngoại lệ nên nêu:

- Yêu cầu hoặc kiểm soát không đáp ứng.
- Lý do và phạm vi ngoại lệ.
- Rủi ro phát sinh hoặc phần rủi ro tăng thêm.
- Kiểm soát bù trừ và bằng chứng về hiệu lực.
- Người chịu trách nhiệm và cấp phê duyệt.
- Thời hạn, hành động dài hạn và điều kiện thu hồi ngoại lệ.

Kiểm soát bù trừ là biện pháp thay thế hoặc bổ sung nhằm giảm rủi ro khi kiểm soát ban đầu không thể triển khai hoặc chưa đủ hiệu lực. Ví dụ, nếu hệ thống cũ chưa hỗ trợ xác thực đa yếu tố, tổ chức có thể cô lập mạng, giới hạn truy cập qua máy chủ trung gian, giám sát phiên đặc quyền và đặt kế hoạch thay thế. Những biện pháp này không nhất thiết đem lại mức bảo vệ tương đương; cần đánh giá giới hạn và phần rủi ro còn lại.

Ngoại lệ không nên tồn tại vô thời hạn. Cần có ngày hết hạn hoặc lịch rà soát, tiêu chí đóng và cảnh báo khi điều kiện không còn được đáp ứng.

## 11. Ví dụ tổng hợp: xây khung kiểm soát cho dữ liệu khách hàng

Một doanh nghiệp thương mại điện tử xử lý dữ liệu khách hàng qua website, hệ thống chăm sóc khách hàng và nền tảng phân tích. Dữ liệu được chia sẻ với một số nhà cung cấp phục vụ thanh toán, vận chuyển và gửi thông báo.

### 11.1. Xác định mục tiêu và rủi ro

Mục tiêu là bảo vệ tính bảo mật và toàn vẹn của dữ liệu khách hàng, duy trì dịch vụ và đáp ứng nghĩa vụ áp dụng. Một số kịch bản rủi ro được nhận diện:

- Nhân viên hoặc tài khoản dịch vụ truy cập dữ liệu vượt nhu cầu công việc.
- Khóa API bị lộ và bị dùng để truy vấn dữ liệu.
- Dữ liệu được chia sẻ với nhà cung cấp vượt phạm vi đã phê duyệt.
- Dữ liệu bị sửa sai trong quá trình đồng bộ.
- Dịch vụ phụ thuộc bị gián đoạn làm chậm xử lý đơn hàng.

### 11.2. Xây dựng nhóm mục tiêu kiểm soát

| Lĩnh vực | Mục tiêu kiểm soát | Hoạt động kiểm soát minh họa |
|---|---|---|
| Quản trị | Có trách nhiệm và quy tắc rõ ràng | Chính sách dữ liệu, phân công chủ sở hữu, quy trình ngoại lệ |
| Danh tính và truy cập | Chỉ người và dịch vụ được phép mới truy cập | Phê duyệt quyền, xác thực mạnh, phân quyền tối thiểu, rà soát |
| Bảo vệ dữ liệu | Dữ liệu được xử lý và chia sẻ phù hợp | Phân loại, mã hóa, giới hạn xuất dữ liệu, quản lý khóa |
| Phát triển và thay đổi | Thay đổi không tạo điểm yếu không được kiểm soát | Rà soát mã, kiểm tra cấu hình, quản lý bí mật, phê duyệt triển khai |
| Vận hành và giám sát | Phát hiện sớm hoạt động bất thường | Nhật ký, cảnh báo, đối soát và điều tra |
| Nhà cung cấp | Phụ thuộc bên ngoài được quản lý | Thẩm định, điều khoản bảo mật, giám sát dịch vụ và quản lý quyền tích hợp |
| Liên tục và khôi phục | Dịch vụ và dữ liệu có thể được phục hồi | Sao lưu, thử khôi phục, kế hoạch liên tục và phương án dự phòng |

### 11.3. Phân công và bằng chứng

Chủ sở hữu dữ liệu xác định mục đích sử dụng và người được truy cập. Bộ phận công nghệ thông tin vận hành nền tảng và kiểm soát kỹ thuật. An toàn thông tin giám sát cảnh báo và tư vấn yêu cầu bảo vệ. Mua sắm và pháp chế quản lý điều khoản nhà cung cấp. Chủ sở hữu rủi ro theo dõi kịch bản và quyết định xử lý trong phạm vi thẩm quyền.

Bằng chứng có thể gồm danh mục dữ liệu, phê duyệt truy cập, cấu hình vai trò, nhật ký truy cập, kết quả kiểm thử, hồ sơ nhà cung cấp, báo cáo giám sát và kết quả thử khôi phục. Mỗi bằng chứng cần có nguồn, phạm vi, thời gian và người chịu trách nhiệm.

### 11.4. Đánh giá và cải tiến

Tổ chức kiểm tra mẫu tài khoản, xem xét cảnh báo, đối chiếu dữ liệu chia sẻ với hợp đồng và thử khôi phục. Kết quả được ghi nhận thành phát hiện, nguyên nhân, mức ảnh hưởng, hành động khắc phục và thời hạn. Nếu một kiểm soát không đạt, chủ sở hữu phải đánh giá lại rủi ro liên quan và xem xét có cần biện pháp tạm thời hoặc thay đổi quyết định chấp nhận rủi ro không.

Ví dụ cho thấy khung kiểm soát kết nối các hoạt động của nhiều đơn vị thành một hệ thống có thể theo dõi. Nó không đòi hỏi mọi tổ chức dùng cùng một danh sách; tổ chức cần điều chỉnh theo rủi ro và nghĩa vụ thực tế.

## 12. Những lỗi thường gặp khi xây dựng khung kiểm soát

- **Sao chép nguyên bộ khung:** áp dụng mọi yêu cầu mà không xét phạm vi, rủi ro, nghĩa vụ và năng lực.
- **Đồng nhất khung với danh sách kiểm tra:** chỉ đánh dấu có hoặc không mà không xác định mục tiêu và hiệu lực.
- **Tập trung vào tài liệu:** có chính sách và quy trình nhưng không có hoạt động thực tế hoặc bằng chứng.
- **Thiếu chủ sở hữu:** kiểm soát tồn tại nhưng không ai chịu trách nhiệm vận hành và cải tiến.
- **Không ánh xạ rủi ro:** kiểm soát được chọn vì quen thuộc, không rõ nó xử lý kịch bản nào.
- **Ánh xạ quá mức:** một biện pháp được coi là đáp ứng nhiều yêu cầu mà không kiểm tra nội dung và phạm vi.
- **Bỏ qua kiểm soát bù trừ:** ngoại lệ được phê duyệt nhưng không có biện pháp thay thế hoặc thời hạn.
- **Đánh giá bằng chỉ số đơn giản:** tỷ lệ hoàn thành cao được coi là hiệu lực dù kết quả không chứng minh mục tiêu.
- **Không cập nhật:** khung không thay đổi khi hệ thống, dữ liệu, nhà cung cấp hoặc mối đe dọa thay đổi.
- **Không xử lý phát hiện:** vấn đề được ghi nhận nhưng thiếu người phụ trách, thời hạn và theo dõi đóng.

Một khung có ích phải được duy trì như một phần của hoạt động quản trị. Nếu nó chỉ được dùng khi chuẩn bị đánh giá hoặc kiểm toán, tổ chức khó nhận ra các kiểm soát đã suy giảm giữa hai kỳ.

## 13. Quy trình triển khai khung kiểm soát

Tổ chức có thể triển khai theo các bước sau:

1. **Thiết lập bảo trợ và phạm vi:** xác định người bảo trợ, đơn vị tham gia, tài sản và mục tiêu.
2. **Thu thập nghĩa vụ:** xác định yêu cầu pháp lý, hợp đồng, chính sách và cam kết liên quan.
3. **Đánh giá rủi ro:** xác định kịch bản, mức độ ưu tiên và rủi ro còn lại.
4. **Chọn khung tham chiếu:** chọn nguồn phù hợp với mục tiêu và mức độ chi tiết cần thiết.
5. **Xây dựng danh mục kiểm soát:** xác định mục tiêu, hoạt động, phạm vi và tiêu chí.
6. **Ánh xạ và phân tích khoảng trống:** liên kết rủi ro, yêu cầu, kiểm soát hiện có và bằng chứng.
7. **Phân công và phê duyệt:** xác định chủ sở hữu, người thực hiện, người giám sát và thẩm quyền ngoại lệ.
8. **Triển khai theo ưu tiên:** lập kế hoạch, nguồn lực, thời hạn và phụ thuộc.
9. **Đánh giá hiệu lực:** kiểm tra thiết kế, triển khai và vận hành.
10. **Theo dõi và cải tiến:** xử lý phát hiện, cập nhật khung và báo cáo lãnh đạo.

Không nhất thiết triển khai mọi lĩnh vực cùng lúc. Có thể bắt đầu từ tài sản hoặc quy trình có rủi ro cao, sau đó mở rộng theo kế hoạch. Tuy nhiên, phạm vi từng giai đoạn cần được ghi rõ để tránh nhầm phần đã triển khai với phần chưa được bao phủ.

## 14. Tự kiểm tra

### Câu hỏi 1

Một công ty có chính sách yêu cầu mọi tài khoản quản trị phải dùng xác thực mạnh. Vì sao chỉ có chính sách này chưa đủ để chứng minh kiểm soát truy cập đang hoạt động?

**Gợi ý:** cần biết tài khoản nào nằm trong phạm vi, cấu hình đã được triển khai chưa, có ngoại lệ nào, ai rà soát và bằng chứng nào cho thấy tài khoản thực sự dùng xác thực mạnh. Cũng cần kiểm tra việc thu hồi quyền và giám sát tài khoản.

### Câu hỏi 2

Phân biệt mục tiêu kiểm soát “chỉ người có nhiệm vụ được truy cập dữ liệu” với hoạt động kiểm soát “quản lý phê duyệt yêu cầu cấp quyền và bộ phận quản trị cấp quyền theo vai trò”.

**Gợi ý:** mục tiêu mô tả kết quả cần đạt; hoạt động mô tả các bước cụ thể để đạt kết quả. Bằng chứng có thể gồm yêu cầu, phê duyệt, cấu hình vai trò và lịch sử cấp quyền.

### Câu hỏi 3

Một tổ chức áp dụng khung tham chiếu của ngành nhưng bỏ qua một số kiểm soát vì cho rằng không liên quan. Hồ sơ điều chỉnh cần có những nội dung nào?

**Gợi ý:** cần nêu phạm vi, kiểm soát được điều chỉnh hoặc không áp dụng, lý do, đánh giá rủi ro và nghĩa vụ liên quan, bằng chứng, kiểm soát thay thế nếu cần, người phê duyệt và thời điểm xem xét lại. Không được loại bỏ yêu cầu bắt buộc.

### Câu hỏi 4

Một công cụ tự động tạo cảnh báo khi có đăng nhập bất thường. Những yếu tố nào cần được kiểm tra trước khi kết luận kiểm soát phát hiện hoạt động hiệu quả?

**Gợi ý:** kiểm tra nguồn và phạm vi nhật ký, quy tắc cảnh báo, độ chính xác, đồng bộ thời gian, người nhận, thời gian phản hồi, quy trình điều tra, xử lý cảnh báo sai và bằng chứng về các lần kiểm tra thực tế.

### Bài tập thực hành

Chọn một quy trình hoặc tài sản trong tổ chức giả định, chẳng hạn hệ thống nhân sự, kho dữ liệu khách hàng hoặc dịch vụ thanh toán. Hãy xây một phần khung kiểm soát cho phạm vi đó:

| Nội dung | Yêu cầu |
|---|---|
| Phạm vi | Mô tả tài sản, quy trình, mục tiêu và các bên phụ thuộc |
| Rủi ro | Viết ít nhất hai kịch bản có nguyên nhân, sự kiện và hệ quả |
| Mục tiêu kiểm soát | Xác định kết quả cần đạt cho từng rủi ro |
| Hoạt động kiểm soát | Đề xuất biện pháp phòng ngừa, phát hiện hoặc khắc phục |
| Trách nhiệm | Gán chủ sở hữu, người thực hiện và người giám sát |
| Bằng chứng | Nêu tài liệu hoặc dữ liệu chứng minh thiết kế và vận hành |
| Đánh giá | Xác định tiêu chí, tần suất và cách xử lý khi không đạt |
| Ngoại lệ | Nêu cách phê duyệt, kiểm soát bù trừ và thời hạn xem xét lại |

Sau khi hoàn thành, kiểm tra xem mỗi kiểm soát có liên kết với rủi ro và mục tiêu cụ thể không. Nếu không thể nêu bằng chứng hoặc người chịu trách nhiệm, hãy xem lại cách mô tả kiểm soát.

## Ghi nhớ

Control framework là cấu trúc giúp tổ chức sắp xếp mục tiêu, rủi ro, hoạt động kiểm soát, trách nhiệm, bằng chứng và giám sát thành một hệ thống nhất quán. Khung có thể tham chiếu các tiêu chuẩn hoặc danh mục phổ biến, nhưng cần được lựa chọn và điều chỉnh theo bối cảnh, nghĩa vụ và rủi ro thực tế. Giá trị của khung thể hiện ở khả năng giúp kiểm soát được thiết kế đúng, triển khai đầy đủ, vận hành có hiệu lực và cải tiến khi điều kiện thay đổi.
