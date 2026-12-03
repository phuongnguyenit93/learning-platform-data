# Risk khi mua sản phẩm

## Mở đầu: một sản phẩm tốt về chức năng vẫn có thể tạo ra rủi ro

Một doanh nghiệp chuẩn bị mua nền tảng quản lý khách hàng để thay thế hệ thống cũ. Sản phẩm mới có giao diện thuận tiện, tích hợp nhanh và chi phí thuê bao thấp. Nhà cung cấp cam kết có mã hóa, sao lưu và hỗ trợ kỹ thuật. Tuy nhiên, nhóm mua sắm chưa làm rõ dữ liệu được lưu ở đâu, nhà cung cấp phụ nào có thể truy cập, tài khoản hỗ trợ có quyền gì, nhật ký được giữ bao lâu, lỗ hổng được thông báo thế nào và dữ liệu sẽ được hoàn trả hoặc xóa ra sao khi chấm dứt hợp đồng. Nếu quyết định mua chỉ dựa trên tính năng và giá, tổ chức có thể đưa thêm một điểm phơi nhiễm mới vào môi trường công nghệ và dữ liệu của mình.

**Risk khi mua sản phẩm** là rủi ro phát sinh khi tổ chức lựa chọn, mua, tiếp nhận, tích hợp, sử dụng, bảo trì hoặc ngừng sử dụng một sản phẩm có thể ảnh hưởng đến tài sản, dữ liệu, hoạt động, nghĩa vụ và mục tiêu của tổ chức. Trong quản trị rủi ro an toàn thông tin, sản phẩm có thể là phần mềm, phần cứng, thiết bị mạng, thiết bị IoT, nền tảng đám mây, công cụ bảo mật, thư viện phần mềm, mô hình AI hoặc một giải pháp công nghệ được đóng gói.

Trong module **SECURITY_GOVERNANCE_RISK**, việc đánh giá rủi ro khi mua sản phẩm kết nối quản trị dự án và sản phẩm với quản lý nhà cung cấp, kiến trúc bảo mật, quyền riêng tư, kiểm soát, risk register và bằng chứng. Mục tiêu là xác định sản phẩm có phù hợp với nhu cầu và khẩu vị rủi ro hay không; hiểu những rủi ro nào đến từ chính sản phẩm, nhà cung cấp, chuỗi cung ứng và cách tổ chức triển khai; đồng thời thiết lập điều kiện để lựa chọn, nghiệm thu, vận hành và kết thúc sản phẩm một cách có kiểm soát.

Quyết định mua không kết thúc khi đơn hàng được phê duyệt. Rủi ro có thể xuất hiện trong quá trình tích hợp, cập nhật, hỗ trợ từ xa, xử lý dữ liệu, thay đổi nhà cung cấp hoặc khi sản phẩm hết hỗ trợ. Vì vậy, đánh giá cần bắt đầu trước khi cam kết mua và tiếp tục trong suốt vòng đời sản phẩm.

## 1. Phạm vi rủi ro khi mua sản phẩm

Mua sản phẩm là một hoạt động kinh doanh có thể tạo ra nhiều loại phụ thuộc. Sản phẩm có thể lưu trữ dữ liệu, thực thi mã, kết nối mạng, điều khiển thiết bị, xử lý giao dịch hoặc trở thành thành phần thiết yếu của dịch vụ.

### 1.1. Sản phẩm có thể thuộc những nhóm nào?

- **Phần mềm thương mại:** ứng dụng đóng gói, hệ thống ERP/CRM, công cụ quản lý nhân sự, phần mềm kế toán.
- **Phần mềm dạng dịch vụ (SaaS):** nền tảng được truy cập qua mạng và do nhà cung cấp vận hành.
- **Hạ tầng và nền tảng:** máy chủ, thiết bị lưu trữ, nền tảng đám mây, hệ thống ảo hóa và container.
- **Thiết bị mạng và bảo mật:** firewall, router, switch, VPN, EDR, SIEM, IAM và thiết bị giám sát.
- **Phần cứng và thiết bị đầu cuối:** máy tính, điện thoại, thiết bị lưu trữ di động, máy in và thiết bị chuyên dụng.
- **IoT và OT:** camera, cảm biến, thiết bị điều khiển, thiết bị y tế hoặc thiết bị công nghiệp kết nối mạng.
- **Thành phần phần mềm:** thư viện, framework, package, image container và phần mềm nguồn mở.
- **Sản phẩm có AI:** mô hình, dịch vụ suy luận, công cụ hỗ trợ ra quyết định hoặc nền tảng phân tích.
- **Giải pháp tích hợp:** nhiều sản phẩm và thành phần của các nhà cung cấp khác nhau được đóng gói thành một giải pháp.

Một sản phẩm có thể bao gồm phần mềm, phần cứng, dịch vụ bảo trì, dịch vụ lưu trữ, cập nhật và hỗ trợ. Hợp đồng ghi tên một nhà cung cấp không có nghĩa chỉ có một bên tham gia chuỗi cung ứng.

### 1.2. Phân biệt mua sản phẩm với thuê dịch vụ

Ranh giới giữa sản phẩm và dịch vụ có thể không rõ. Một tổ chức có thể mua giấy phép phần mềm nhưng nhà cung cấp vẫn lưu trữ dữ liệu và vận hành hạ tầng; hoặc mua thiết bị nhưng phụ thuộc nhà sản xuất để cập nhật firmware và xử lý lỗ hổng.

| Hình thức | Đặc điểm | Trọng tâm đánh giá |
| --- | --- | --- |
| Mua sản phẩm sở hữu | Tổ chức nhận phần mềm hoặc thiết bị để tự vận hành | Chất lượng sản phẩm, nguồn gốc, cấu hình, cập nhật, bảo hành và hỗ trợ |
| Thuê bao SaaS | Nhà cung cấp vận hành ứng dụng và thường lưu trữ dữ liệu | Xử lý dữ liệu, phân quyền, vị trí lưu trữ, subprocessor, tính sẵn sàng và khả năng rời dịch vụ |
| Thuê hoặc thuê mua thiết bị | Tổ chức sử dụng thiết bị theo thời hạn hoặc điều kiện hợp đồng | Quyền quản trị, bảo trì, thu hồi, xóa dữ liệu và trách nhiệm khi kết thúc |
| Mua giải pháp tích hợp | Nhiều sản phẩm và dịch vụ kết hợp | Ranh giới trách nhiệm, tương thích, chuỗi cung ứng và quản lý thay đổi |
| Sử dụng thành phần nguồn mở | Thành phần có thể được tải và tích hợp vào sản phẩm | Giấy phép, nguồn gốc, bảo trì, lỗ hổng và phụ thuộc phiên bản |

Khi mua sản phẩm kèm dịch vụ, cần đánh giá cả sản phẩm và dịch vụ. Các yêu cầu về bảo mật, quyền riêng tư, tính liên tục và trách nhiệm hỗ trợ phải bao phủ toàn bộ mô hình cung cấp thực tế.

### 1.3. Rủi ro của sản phẩm và rủi ro của nhà cung cấp

Hai nhóm rủi ro có liên hệ nhưng cần được phân tích riêng:

- **Rủi ro sản phẩm:** thiết kế không an toàn, cấu hình mặc định yếu, thiếu khả năng ghi nhật ký, lỗ hổng, lỗi chất lượng, tương thích kém hoặc không đáp ứng nhu cầu.
- **Rủi ro nhà cung cấp:** năng lực tài chính yếu, thiếu quy trình phát triển an toàn, quản lý nhân sự không phù hợp, hỗ trợ kém, thay đổi quyền sở hữu hoặc không thực hiện cam kết.
- **Rủi ro chuỗi cung ứng:** thành phần bên thứ ba, thư viện, firmware, nhà thầu phụ hoặc kênh phân phối bị xâm phạm hay không được kiểm soát.
- **Rủi ro tích hợp và sử dụng:** sản phẩm được cấu hình sai, kết nối quá rộng, phân quyền không phù hợp hoặc được dùng ngoài mục đích thiết kế.

Một nhà cung cấp có hồ sơ tốt không bảo đảm mọi phiên bản sản phẩm đều an toàn. Một sản phẩm có tính năng bảo mật tốt cũng không bù được việc nhà cung cấp không thể phát hành bản vá hoặc hỗ trợ khi xảy ra sự cố.

## 2. Vì sao cần đánh giá rủi ro trước khi mua?

**Bảo vệ tài sản và dữ liệu.** Sản phẩm có thể xử lý thông tin nhạy cảm, nắm quyền quản trị hoặc kết nối đến hệ thống trọng yếu. Đánh giá sớm giúp hạn chế việc đưa thành phần không phù hợp vào môi trường.

**Tránh tạo phụ thuộc khó đảo ngược.** Sản phẩm có thể sử dụng định dạng dữ liệu riêng, API đóng hoặc quy trình vận hành đặc thù. Nếu không đánh giá khả năng chuyển đổi, tổ chức có thể bị khóa vào một nhà cung cấp.

**Kiểm soát chi phí toàn vòng đời.** Giá mua ban đầu chưa phản ánh chi phí tích hợp, đào tạo, vận hành, cập nhật, tuân thủ, mở rộng và kết thúc sử dụng.

**Đáp ứng yêu cầu quản trị và hợp đồng.** Sản phẩm cần phù hợp với chính sách, tiêu chuẩn, nghĩa vụ và yêu cầu của khách hàng.

**Giảm gián đoạn.** Sản phẩm không tương thích hoặc thiếu hỗ trợ có thể làm gián đoạn quy trình quan trọng.

**Bảo vệ quyền riêng tư.** Một sản phẩm có thể thu thập dữ liệu nhiều hơn mức cần thiết, sử dụng dữ liệu cho mục đích khác hoặc chuyển dữ liệu đến bên xử lý phụ.

**Tăng khả năng ứng phó.** Nếu nhà cung cấp có quy trình thông báo sự cố, cung cấp log và hỗ trợ điều tra rõ ràng, tổ chức có thể phản ứng hiệu quả hơn.

**Tạo căn cứ cho quyết định.** Người phê duyệt có thể hiểu rủi ro còn lại, điều kiện hợp đồng, biện pháp bù đắp và lý do chọn sản phẩm.

## 3. Các nhóm rủi ro khi mua sản phẩm

### 3.1. Rủi ro bảo mật thông tin

- Sản phẩm có lỗ hổng chưa được xử lý hoặc không có cam kết vá lỗi.
- Cấu hình mặc định sử dụng mật khẩu yếu, giao thức cũ hoặc quyền quá rộng.
- Thiếu mã hóa khi truyền hoặc lưu dữ liệu.
- Thiếu xác thực mạnh, phân quyền chi tiết hoặc quản lý phiên.
- Nhật ký không đủ để phát hiện và điều tra hoạt động bất thường.
- Giao diện quản trị hoặc API có thể truy cập từ mạng không phù hợp.
- Cơ chế cập nhật không xác thực tính toàn vẹn của gói phần mềm.
- Sản phẩm chứa thành phần độc hại hoặc bị can thiệp trong chuỗi cung ứng.

### 3.2. Rủi ro quyền riêng tư và dữ liệu

- Thu thập dữ liệu cá nhân vượt mục đích.
- Không xác định rõ vai trò và trách nhiệm xử lý dữ liệu.
- Dữ liệu được lưu hoặc truy cập ở khu vực pháp lý không phù hợp.
- Nhà cung cấp hoặc subprocessor sử dụng dữ liệu ngoài chỉ dẫn.
- Không thể đáp ứng yêu cầu truy cập, sửa, xóa hoặc hạn chế xử lý khi áp dụng.
- Dữ liệu không được xóa đầy đủ khi kết thúc hợp đồng.
- Dữ liệu được dùng để huấn luyện mô hình hoặc phân tích ngoài mục đích đã thông báo.

### 3.3. Rủi ro chất lượng và độ tin cậy

- Sản phẩm không đáp ứng yêu cầu chức năng hoặc hiệu năng.
- Lỗi phần mềm gây sai lệch dữ liệu hoặc giao dịch.
- Thiết bị không ổn định, dễ hỏng hoặc không phù hợp môi trường sử dụng.
- Kết quả xử lý không nhất quán hoặc không thể kiểm chứng.
- Tài liệu kỹ thuật thiếu hoặc không cập nhật.
- Khả năng tương thích với hệ thống hiện tại không được xác nhận.

### 3.4. Rủi ro vận hành và tính liên tục

- Sản phẩm ngừng hoạt động hoặc phụ thuộc một vùng hạ tầng.
- Nhà cung cấp không đáp ứng thời gian hỗ trợ hoặc khôi phục.
- Không có bản sao lưu hoặc khả năng xuất dữ liệu.
- Thiếu phương án vận hành khi dịch vụ bị gián đoạn.
- Thiết bị hoặc phần mềm không thể bảo trì trong thời gian cần thiết.
- Cập nhật làm gián đoạn chức năng hoặc phá vỡ tích hợp.

### 3.5. Rủi ro nhà cung cấp và chuỗi cung ứng

- Nhà cung cấp thiếu năng lực kỹ thuật hoặc tài chính.
- Nhà sản xuất phụ hoặc subprocessor không được công bố.
- Thành phần bên thứ ba không được kiểm kê hoặc theo dõi lỗ hổng.
- Nhà cung cấp thay đổi chủ sở hữu, địa điểm hoặc mô hình kinh doanh.
- Không có quy trình xử lý lỗ hổng và thông báo sự cố.
- Kênh phân phối hoặc firmware có nguy cơ bị giả mạo.
- Phụ thuộc vào một nhà cung cấp duy nhất hoặc một thành phần độc quyền.

### 3.6. Rủi ro pháp lý, tuân thủ và hợp đồng

- Sản phẩm không đáp ứng yêu cầu bảo vệ dữ liệu hoặc lưu trữ hồ sơ.
- Điều khoản sử dụng cho phép nhà cung cấp sử dụng dữ liệu quá rộng.
- Hợp đồng không quy định rõ quyền kiểm toán, thông báo sự cố hoặc hỗ trợ điều tra.
- Quyền sở hữu trí tuệ hoặc giấy phép không rõ.
- Sản phẩm không đáp ứng tiêu chuẩn bắt buộc của ngành hoặc khách hàng.
- Điều khoản trách nhiệm, bồi thường và giới hạn trách nhiệm không phù hợp với mức rủi ro.

### 3.7. Rủi ro chiến lược và tài chính

- Tổng chi phí sở hữu cao hơn dự kiến.
- Phí thuê bao hoặc chi phí mở rộng thay đổi đáng kể.
- Nhà cung cấp ngừng sản phẩm hoặc thay đổi lộ trình.
- Sản phẩm không còn phù hợp với kiến trúc và chiến lược.
- Chi phí chuyển đổi hoặc di chuyển dữ liệu quá lớn.
- Tổ chức mất khả năng thương lượng do phụ thuộc công nghệ.

### 3.8. Rủi ro đạo đức và tác động xã hội

Với sản phẩm có AI, phân tích hoặc tự động hóa, cần xem xét:

- Kết quả có thể thiên lệch hoặc phân biệt đối xử không?
- Dữ liệu huấn luyện có nguồn gốc và quyền sử dụng rõ không?
- Người dùng có hiểu giới hạn của kết quả không?
- Có cơ chế xem xét của con người đối với quyết định ảnh hưởng đáng kể không?
- Sản phẩm có tạo giám sát quá mức hoặc ảnh hưởng quyền cá nhân không?
- Nhà cung cấp có thể giải thích cách dữ liệu và mô hình được sử dụng không?

## 4. Nguyên tắc quản trị rủi ro trong mua sắm

### 4.1. Đánh giá theo mức độ rủi ro

Không phải mọi sản phẩm đều cần cùng một mức thẩm định. Một phụ kiện văn phòng không xử lý dữ liệu và không kết nối mạng có thể cần quy trình đơn giản. Một nền tảng lưu dữ liệu khách hàng hoặc thiết bị điều khiển hệ thống trọng yếu cần thẩm định sâu hơn, kiểm tra kỹ thuật và phê duyệt ở cấp phù hợp.

Phân loại cần dựa trên chức năng, dữ liệu, quyền truy cập, kết nối, mức độ quan trọng, phụ thuộc và tác động khi sản phẩm thất bại.

### 4.2. Bảo mật và quyền riêng tư từ đầu

Yêu cầu bảo mật, quyền riêng tư, khả năng phục hồi và bằng chứng cần được xác định trong yêu cầu mua sắm. Nếu chỉ xem xét sau khi chọn sản phẩm, tổ chức có thể phát hiện thiếu sót khi đã ký hợp đồng hoặc đầu tư tích hợp.

### 4.3. Trách nhiệm rõ ràng

Mua sắm, chủ sở hữu nghiệp vụ, IT, an toàn thông tin, GRC, pháp chế và quản lý nhà cung cấp cần biết vai trò của mình. Người chọn sản phẩm không nên tự quyết định chấp nhận mọi rủi ro vượt thẩm quyền.

### 4.4. Xem xét toàn vòng đời

Đánh giá cần bao phủ lựa chọn, ký hợp đồng, giao nhận, triển khai, vận hành, cập nhật, hỗ trợ, thay đổi và kết thúc sử dụng. Quyết định mua cần xem chi phí và rủi ro trong toàn bộ thời gian sử dụng.

### 4.5. Quyết định dựa trên bằng chứng

Cam kết bán hàng, tài liệu tiếp thị và câu trả lời tự khai của nhà cung cấp là đầu vào ban đầu. Với sản phẩm rủi ro cao, cần yêu cầu tài liệu kỹ thuật, báo cáo độc lập, kết quả kiểm thử, chứng nhận phù hợp, bằng chứng vận hành hoặc kiểm tra thực tế.

### 4.6. Không mặc định chứng nhận bảo đảm mọi rủi ro

Chứng nhận hoặc báo cáo bảo đảm có thể hữu ích, nhưng phải kiểm tra phạm vi, thời kỳ, phiên bản sản phẩm, dịch vụ được bao phủ, ngoại lệ và trách nhiệm còn lại của khách hàng. Chứng nhận của nhà cung cấp không tự chứng minh cấu hình triển khai tại tổ chức là an toàn.

## 5. Quy trình đánh giá rủi ro khi mua sản phẩm

Một quy trình theo cổng kiểm soát (stage gate) giúp bảo đảm các vấn đề trọng yếu được xem xét trước khi tổ chức cam kết chi phí hoặc đưa sản phẩm vào sử dụng.

~~~mermaid
flowchart TD
    A[Đề xuất nhu cầu] --> B[Phân loại sản phẩm và dữ liệu]
    B --> C[Xác định yêu cầu và tiêu chí]
    C --> D[Thẩm định sản phẩm và nhà cung cấp]
    D --> E[Đánh giá rủi ro và phương án xử lý]
    E --> F{Rủi ro trong thẩm quyền chấp nhận?}
    F -->|Không| G[Thiết kế lại, thương lượng hoặc chọn phương án khác]
    G --> D
    F -->|Có| H[Phê duyệt và ký hợp đồng]
    H --> I[Kiểm thử, triển khai và nghiệm thu]
    I --> J[Vận hành, giám sát và đánh giá lại]
    J --> K[Kết thúc, chuyển đổi hoặc xóa dữ liệu]
~~~

### 5.1. Giai đoạn 1 — Xác định nhu cầu

Làm rõ vấn đề nghiệp vụ, kết quả mong muốn, người dùng, dữ liệu, hệ thống cần tích hợp và thời gian sử dụng. Xem xét liệu có thể giải quyết bằng sản phẩm hiện có, thay đổi quy trình hoặc phương án ít rủi ro hơn không.

### 5.2. Giai đoạn 2 — Phân loại và xác định mức thẩm định

Xác định sản phẩm có:

- Xử lý dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Kết nối mạng nội bộ hoặc Internet.
- Quyền quản trị, quyền truy cập đặc quyền hoặc quyền điều khiển.
- Vai trò trong quy trình hoặc dịch vụ trọng yếu.
- Phụ thuộc vào cập nhật và hỗ trợ nhà cung cấp.
- Thành phần nguồn mở hoặc bên thứ ba.
- Chức năng AI, phân tích hoặc ra quyết định tự động.

Kết quả phân loại quyết định mức độ thẩm định, kiểm thử và phê duyệt.

### 5.3. Giai đoạn 3 — Xác định yêu cầu

Đưa yêu cầu chức năng, bảo mật, quyền riêng tư, vận hành, tương thích, hỗ trợ, khả năng xuất dữ liệu và kết thúc sử dụng vào hồ sơ yêu cầu hoặc RFP. Yêu cầu nên có tiêu chí kiểm chứng và mức độ bắt buộc.

### 5.4. Giai đoạn 4 — Thẩm định sản phẩm và nhà cung cấp

Thu thập hồ sơ, đánh giá năng lực, xem tài liệu bảo mật, kiểm tra thành phần, tham chiếu khách hàng, báo cáo độc lập và kết quả thử nghiệm. Với rủi ro cao, có thể yêu cầu demo kỹ thuật, proof of concept hoặc kiểm thử trong môi trường giới hạn.

### 5.5. Giai đoạn 5 — Đánh giá và xử lý rủi ro

Ghi nhận kịch bản, nguyên nhân, tác động, khả năng, kiểm soát hiện có và residual risk. Xác định điều kiện phải đáp ứng trước khi ký, điều kiện phải hoàn tất trước khi go-live và biện pháp bù đắp tạm thời.

### 5.6. Giai đoạn 6 — Phê duyệt và ký kết

Bảo đảm người có thẩm quyền hiểu rủi ro còn lại, điều kiện hợp đồng, nghĩa vụ và chi phí toàn vòng đời. Các yêu cầu trọng yếu cần được đưa vào hợp đồng hoặc phụ lục có thể thực thi.

### 5.7. Giai đoạn 7 — Kiểm thử và nghiệm thu

Xác minh sản phẩm đáp ứng yêu cầu chức năng và phi chức năng, cấu hình bảo mật đúng, tích hợp an toàn, dữ liệu được xử lý theo mục đích và hồ sơ vận hành đã sẵn sàng.

### 5.8. Giai đoạn 8 — Vận hành và giám sát

Theo dõi lỗ hổng, cập nhật, sự cố, hiệu năng, thay đổi nhà cung cấp, subprocessor, chứng nhận và mức độ đáp ứng SLA. Đánh giá lại khi có thay đổi hoặc trigger.

### 5.9. Giai đoạn 9 — Kết thúc vòng đời

Thu hồi quyền, xuất dữ liệu, chuyển đổi, xóa dữ liệu, thu hồi thiết bị, hủy giấy phép, xử lý bản sao lưu và lưu bằng chứng kết thúc.

## 6. Xác định yêu cầu trước khi lựa chọn

Yêu cầu mua sắm nên chuyển nhu cầu nghiệp vụ thành tiêu chí có thể đánh giá. Tránh mô tả chung như “phải bảo mật tốt” hoặc “đáp ứng tiêu chuẩn”.

### 6.1. Yêu cầu nghiệp vụ và chức năng

- Chức năng cần thiết và chức năng tùy chọn.
- Nhóm người dùng và khối lượng dự kiến.
- Hiệu năng, khả năng mở rộng và mức sẵn sàng.
- Tương thích với hệ thống và quy trình hiện tại.
- Khả năng tích hợp qua API hoặc giao thức.
- Yêu cầu báo cáo, truy xuất và quản lý dữ liệu.
- Điều kiện hỗ trợ đa địa điểm hoặc đa đơn vị.

### 6.2. Yêu cầu an toàn thông tin

- Xác thực mạnh và hỗ trợ SSO khi phù hợp.
- Phân quyền theo vai trò và nguyên tắc đặc quyền tối thiểu.
- Quản lý tài khoản quản trị và tài khoản dịch vụ.
- Mã hóa dữ liệu khi truyền và lưu trữ.
- Quản lý khóa mã hóa và quyền truy cập khóa.
- Ghi nhật ký đăng nhập, truy cập, thay đổi và hành động quản trị.
- Xuất log đến hệ thống giám sát của tổ chức.
- Quản lý lỗ hổng, bản vá và thời hạn hỗ trợ.
- Cập nhật phần mềm có xác thực tính toàn vẹn.
- Sao lưu, phục hồi và khả năng xuất dữ liệu.
- Phân tách môi trường và bảo vệ giao diện quản trị.
- Cơ chế thông báo, điều tra và hỗ trợ ứng phó sự cố.

### 6.3. Yêu cầu quyền riêng tư và dữ liệu

- Xác định mục đích và loại dữ liệu được xử lý.
- Thu thập tối thiểu theo nhu cầu.
- Quy định vai trò controller/processor khi áp dụng.
- Xác định địa điểm xử lý và subprocessor.
- Hỗ trợ quyền của cá nhân theo yêu cầu áp dụng.
- Quy định thời hạn lưu và cơ chế xóa.
- Hạn chế dùng dữ liệu cho mục đích khác.
- Quy định dữ liệu dùng cho phân tích hoặc huấn luyện AI.
- Hỗ trợ cung cấp bằng chứng và xử lý sự cố.

### 6.4. Yêu cầu vận hành và liên tục

- SLA về tính sẵn sàng và hỗ trợ.
- RTO/RPO nếu sản phẩm hỗ trợ quy trình trọng yếu.
- Kế hoạch khôi phục và kiểm thử định kỳ.
- Thông báo bảo trì và thay đổi.
- Năng lực hỗ trợ trong thời gian cam kết.
- Quy trình xử lý sự cố và liên lạc khẩn cấp.
- Khả năng chuyển đổi sang sản phẩm hoặc nhà cung cấp khác.

### 6.5. Yêu cầu vòng đời và khả năng thoát

- Thời gian hỗ trợ và chính sách end-of-life.
- Lộ trình phát hành và thông báo ngừng sản phẩm.
- Khả năng xuất dữ liệu ở định dạng phổ biến.
- Tài liệu API và cấu hình.
- Hỗ trợ di chuyển dữ liệu và chuyển giao.
- Xóa dữ liệu, bản sao và thông tin xác thực sau kết thúc.
- Thu hồi thiết bị và xử lý dữ liệu trên thiết bị.
- Chi phí, thời hạn và điều kiện chấm dứt.

## 7. Thẩm định nhà cung cấp và sản phẩm

Due diligence là quá trình thu thập và kiểm tra thông tin để đánh giá nhà cung cấp, sản phẩm và khả năng đáp ứng yêu cầu. Mức độ thẩm định phải tương xứng với mức rủi ro.

### 7.1. Hồ sơ tổ chức và năng lực nhà cung cấp

Kiểm tra:

- Thông tin pháp nhân và quyền cung cấp sản phẩm.
- Kinh nghiệm và khách hàng tham chiếu.
- Năng lực hỗ trợ tại khu vực hoạt động.
- Năng lực tài chính và tính ổn định.
- Cấu trúc sở hữu và các thay đổi gần đây.
- Năng lực xử lý sự cố và quản lý lỗ hổng.
- Chính sách nhân sự và kiểm soát truy cập của nhân viên hỗ trợ.
- Nhà thầu phụ và phụ thuộc trọng yếu.

### 7.2. Hồ sơ bảo mật và quyền riêng tư

Có thể yêu cầu:

- Kiến trúc bảo mật và mô hình luồng dữ liệu.
- Chính sách phát triển phần mềm an toàn.
- Quy trình tiếp nhận và xử lý lỗ hổng.
- Chính sách cập nhật, hỗ trợ và end-of-life.
- Báo cáo kiểm thử bảo mật hoặc đánh giá độc lập.
- Chứng nhận hoặc báo cáo bảo đảm có phạm vi phù hợp.
- Quy trình thông báo và ứng phó sự cố.
- Tài liệu bảo vệ dữ liệu và thỏa thuận xử lý.
- Danh sách subprocessor và vị trí xử lý.
- Mô tả mã hóa, quản lý khóa, logging và backup.

### 7.3. Đánh giá chuỗi cung ứng phần mềm

Với phần mềm, cần xem:

- Danh mục thành phần phần mềm (SBOM) khi phù hợp.
- Nguồn và quy trình xây dựng gói phát hành.
- Cách xác minh chữ ký hoặc tính toàn vẹn.
- Cách theo dõi lỗ hổng trong thư viện phụ thuộc.
- Quy trình xử lý thành phần không còn bảo trì.
- Kiểm soát truy cập vào kho mã và pipeline build.
- Cách thông báo khi thành phần bên thứ ba có lỗ hổng.

SBOM giúp nhìn thấy thành phần, nhưng không tự chứng minh phần mềm an toàn. Cần kết hợp với quản lý lỗ hổng, kiểm tra nguồn, quy trình phát hành và khả năng cập nhật.

### 7.4. Đánh giá bằng chứng độc lập

Khi nhà cung cấp cung cấp chứng nhận hoặc báo cáo đánh giá, cần kiểm tra:

- Đơn vị đánh giá và tính độc lập.
- Phạm vi tổ chức, sản phẩm và dịch vụ.
- Phiên bản hoặc môi trường được đánh giá.
- Kỳ đánh giá và thời hạn hiệu lực.
- Ngoại lệ và điểm yếu được nêu.
- Các kiểm soát khách hàng phải tự triển khai.
- Báo cáo có bao phủ subprocessor hay không.

Không nên chỉ kiểm tra logo chứng nhận hoặc trang bìa báo cáo. Phạm vi và ngoại lệ mới quyết định bằng chứng đó có phù hợp với sản phẩm đang mua hay không.

### 7.5. Thử nghiệm và xác minh

Với sản phẩm rủi ro cao, có thể thực hiện:

- Proof of concept với dữ liệu giả hoặc dữ liệu đã giảm định danh.
- Kiểm tra cấu hình mặc định.
- Kiểm thử xác thực, phân quyền và phiên.
- Kiểm tra tích hợp, API và giao tiếp mạng.
- Kiểm tra log và khả năng xuất log.
- Kiểm tra sao lưu, xuất dữ liệu và khôi phục.
- Đánh giá hiệu năng và khả năng chịu lỗi.
- Kiểm tra khả năng nâng cấp và rollback.

Thử nghiệm cần có phạm vi, môi trường, tiêu chí thành công, người phê duyệt và cách xử lý dữ liệu thử. Không dùng dữ liệu thật nhạy cảm trong môi trường thử nghiệm nếu chưa có căn cứ và biện pháp phù hợp.

## 8. Đánh giá rủi ro theo loại sản phẩm

### 8.1. SaaS và nền tảng đám mây

Các câu hỏi trọng tâm:

- Dữ liệu được lưu ở đâu và ai có thể truy cập?
- Nhà cung cấp và subprocessor xử lý dữ liệu nào?
- Có thể cấu hình SSO, MFA và phân quyền chi tiết không?
- Có log quản trị và log truy cập để xuất không?
- Dữ liệu được mã hóa và quản lý khóa thế nào?
- Có hỗ trợ backup, export và khôi phục không?
- Có thể giới hạn vùng, tenant và kết nối không?
- Khi chấm dứt thuê bao, dữ liệu được hoàn trả và xóa thế nào?
- Nhà cung cấp thông báo sự cố và thay đổi ra sao?

Tổ chức cần hiểu mô hình chia sẻ trách nhiệm. Nhà cung cấp có thể bảo vệ hạ tầng, nhưng khách hàng vẫn chịu trách nhiệm cấu hình tenant, tài khoản, quyền, dữ liệu và tích hợp theo mô hình dịch vụ.

### 8.2. Phần mềm cài đặt tại chỗ

Rủi ro thường gặp:

- Cài đặt trên hệ điều hành hoặc nền tảng không được hỗ trợ.
- Dịch vụ chạy với quyền quá cao.
- Tài khoản mặc định hoặc cổng quản trị mở rộng.
- Cập nhật thủ công và thiếu quy trình xác minh.
- Không có log hoặc không thể chuyển log ra hệ thống tập trung.
- Thiếu tài liệu khôi phục và rollback.
- Bản quyền hoặc nguồn cài đặt không rõ.

Trước nghiệm thu, cần kiểm tra cấu hình hardening, quyền, luồng mạng, logging, backup, cập nhật và tài liệu vận hành.

### 8.3. Phần cứng, thiết bị mạng và IoT

Đánh giá:

- Nguồn gốc và tính xác thực của thiết bị.
- Firmware, cơ chế cập nhật và chữ ký.
- Mật khẩu mặc định và tài khoản dịch vụ.
- Cổng giao tiếp, giao thức và dịch vụ không cần thiết.
- Khả năng phân đoạn mạng và giới hạn kết nối.
- Bảo vệ dữ liệu lưu trên thiết bị.
- Cơ chế reset, xóa và xử lý khi thanh lý.
- Thời gian hỗ trợ firmware và phụ tùng.
- Khả năng giám sát trạng thái và phát hiện thay đổi.

Thiết bị có thể tiếp tục tạo rủi ro sau khi ngừng sử dụng nếu thông tin xác thực, dữ liệu hoặc kết nối còn tồn tại.

### 8.4. Phần mềm nguồn mở và thư viện

Nguồn mở có thể giúp tăng tính minh bạch và giảm chi phí, nhưng cần quản lý:

- Giấy phép và điều kiện sử dụng.
- Nguồn tải và độ tin cậy của repository.
- Tình trạng bảo trì và cộng đồng hỗ trợ.
- Phiên bản và phụ thuộc bắc cầu.
- Lỗ hổng đã công bố và thời gian vá.
- Khả năng thay thế thành phần không còn hỗ trợ.
- Quy trình cập nhật và kiểm tra tương thích.

Không nên giả định thành phần nguồn mở mặc nhiên an toàn hoặc không an toàn. Rủi ro phụ thuộc vào thành phần, cách sử dụng, mức phơi nhiễm và khả năng duy trì.

### 8.5. Sản phẩm có AI

Cần xem xét:

- Dữ liệu đầu vào và nguồn gốc dữ liệu huấn luyện.
- Mục đích sử dụng dữ liệu và điều khoản của nhà cung cấp.
- Khả năng dữ liệu nhạy cảm xuất hiện trong đầu ra.
- Cơ chế lưu prompt, log và lịch sử tương tác.
- Quyền truy cập vào mô hình và dữ liệu.
- Độ chính xác, thiên lệch và khả năng giải thích.
- Tác động của kết quả đến cá nhân hoặc quyết định nghiệp vụ.
- Giới hạn sử dụng, giám sát con người và xử lý lỗi.
- Thay đổi phiên bản mô hình và khả năng tái kiểm tra.

Nếu AI xử lý dữ liệu cá nhân hoặc ảnh hưởng đến quyết định về cá nhân, cần phối hợp đánh giá privacy risk và các yêu cầu pháp lý áp dụng.

## 9. Đánh giá mức độ rủi ro

Mô hình đánh giá giúp so sánh sản phẩm và xác định mức thẩm định. Cần dùng tiêu chí rõ, dữ liệu phù hợp và phán đoán chuyên môn.

### 9.1. Yếu tố đánh giá

- Mức độ quan trọng của quy trình sử dụng sản phẩm.
- Loại dữ liệu và mức nhạy cảm.
- Quyền truy cập hoặc quyền điều khiển.
- Mức kết nối với mạng và hệ thống khác.
- Tác động nếu sản phẩm bị lỗi, bị xâm phạm hoặc ngừng hoạt động.
- Mức phụ thuộc nhà cung cấp và chuỗi cung ứng.
- Khả năng phát hiện và phục hồi.
- Khả năng thay thế hoặc rời sản phẩm.
- Mức độ thay đổi và độ mới của công nghệ.
- Hiệu lực kiểm soát và chất lượng bằng chứng.

### 9.2. Thang đánh giá minh họa

| Điểm | Mức | Mô tả |
| --- | --- | --- |
| 1 | Thấp | Không xử lý dữ liệu nhạy cảm, ít kết nối, dễ thay thế và tác động giới hạn |
| 2 | Hạn chế | Có kết nối hoặc dữ liệu nội bộ ở phạm vi nhỏ, có kiểm soát sẵn có |
| 3 | Trung bình | Xử lý dữ liệu nghiệp vụ hoặc tích hợp nhiều hệ thống, cần thẩm định có cấu trúc |
| 4 | Cao | Xử lý dữ liệu nhạy cảm, quyền quan trọng hoặc hỗ trợ quy trình trọng yếu |
| 5 | Rất cao | Có quyền quản trị rộng, xử lý dữ liệu cá nhân quy mô lớn, điều khiển hệ thống trọng yếu hoặc gây hậu quả nghiêm trọng nếu thất bại |

Có thể dùng điểm Impact × Likelihood để sàng lọc, nhưng với mua sắm nên bổ sung yếu tố phơi nhiễm, phụ thuộc, khả năng thoát và mức độ không chắc chắn. Không nên để một điểm tổng thấp che khuất điều kiện bắt buộc như không thể bảo vệ dữ liệu hoặc không thể đáp ứng yêu cầu pháp lý.

### 9.3. Inherent risk và residual risk

**Inherent risk** là mức rủi ro trước khi xét các kiểm soát cụ thể. Ví dụ, nền tảng SaaS xử lý dữ liệu khách hàng và cho phép truy cập từ xa có mức phơi nhiễm vốn có đáng kể.

**Residual risk** là mức rủi ro còn lại sau khi xem xét các kiểm soát đã được triển khai và có bằng chứng. Ví dụ, SSO, MFA, phân quyền theo vai trò, mã hóa, log và điều khoản xử lý dữ liệu có thể giảm rủi ro, nhưng không loại bỏ hoàn toàn phụ thuộc nhà cung cấp hoặc nguy cơ sự cố.

Chỉ giảm mức rủi ro khi kiểm soát có phạm vi phù hợp, đã được triển khai và có bằng chứng đủ tin cậy. Cam kết trong proposal hoặc roadmap chưa phải kiểm soát đang hoạt động.

### 9.4. Ví dụ ma trận sàng lọc

| Tiêu chí | Sản phẩm A: ứng dụng nội bộ không kết nối | Sản phẩm B: SaaS quản lý khách hàng |
| --- | --- | --- |
| Dữ liệu | Không có dữ liệu cá nhân | Dữ liệu khách hàng và lịch sử giao dịch |
| Kết nối | Cục bộ | Internet, API và SSO |
| Quyền | Người dùng thông thường | Nhân viên, quản trị viên và nhà cung cấp |
| Tác động khi lỗi | Hạn chế | Ảnh hưởng quy trình chăm sóc khách hàng |
| Phụ thuộc | Dễ thay thế | Có dữ liệu và workflow phụ thuộc nền tảng |
| Mức thẩm định | Cơ bản | Nâng cao |

Bảng minh họa cho thấy mức thẩm định cần khác nhau. Quyết định cuối cùng phải dựa trên kiến trúc, dữ liệu và bối cảnh thực tế.

## 10. Điều khoản hợp đồng và phân bổ trách nhiệm

Hợp đồng là một lớp kiểm soát quan trọng, nhưng chỉ có giá trị khi điều khoản rõ, có thể thực thi và phù hợp với cách sản phẩm được cung cấp.

### 10.1. Phạm vi và mô tả sản phẩm

Ghi rõ:

- Phiên bản, cấu hình và thành phần được mua.
- Môi trường và mục đích sử dụng.
- Số lượng người dùng, thiết bị hoặc tài nguyên.
- Các tính năng và dịch vụ đi kèm.
- Phụ thuộc và thành phần bên thứ ba.
- Tiêu chí nghiệm thu và tài liệu bàn giao.

### 10.2. Bảo mật và quản lý lỗ hổng

Điều khoản có thể quy định:

- Yêu cầu bảo mật tối thiểu.
- Quy trình thông báo và xử lý lỗ hổng.
- Thời hạn thông báo bản vá theo mức độ.
- Cơ chế cập nhật và xác minh tính toàn vẹn.
- Quyền nhận thông tin bảo mật và khuyến cáo.
- Hỗ trợ điều tra và bảo toàn bằng chứng.
- Thông báo khi có thay đổi ảnh hưởng bảo mật.

Thời hạn cụ thể cần dựa trên mức độ rủi ro, năng lực và khả năng thương lượng; không nên dùng một SLA giống nhau cho mọi loại sản phẩm.

### 10.3. Dữ liệu và quyền riêng tư

Điều khoản cần làm rõ:

- Vai trò và chỉ dẫn xử lý.
- Mục đích, loại dữ liệu và nhóm cá nhân.
- Vị trí lưu trữ và chuyển dữ liệu.
- Danh sách và thay đổi subprocessor.
- Quyền truy cập và bảo mật nhân sự hỗ trợ.
- Thời hạn lưu, hoàn trả và xóa.
- Hỗ trợ quyền của cá nhân và xử lý sự cố.
- Hạn chế sử dụng dữ liệu ngoài mục đích.

### 10.4. Sự cố và tính liên tục

- Kênh liên lạc và đầu mối khẩn cấp.
- Thời hạn thông báo sự cố theo hợp đồng và luật áp dụng.
- Phạm vi hỗ trợ điều tra và cung cấp log.
- Kế hoạch khôi phục và kiểm thử.
- Mục tiêu SLA, RTO/RPO khi phù hợp.
- Thông báo bảo trì và gián đoạn.
- Nghĩa vụ phối hợp khi xảy ra sự cố lớn.

### 10.5. Quyền đánh giá và bằng chứng

Có thể yêu cầu:

- Báo cáo bảo đảm định kỳ.
- Thông tin về kiểm thử bảo mật và lỗ hổng trọng yếu.
- Bằng chứng tuân thủ các điều khoản.
- Quyền đánh giá hoặc kiểm toán theo điều kiện phù hợp.
- Thông báo về ngoại lệ và kế hoạch khắc phục.
- Hỗ trợ trả lời câu hỏi từ khách hàng hoặc cơ quan có thẩm quyền.

### 10.6. Chấm dứt và thoát khỏi sản phẩm

- Điều kiện chấm dứt và hỗ trợ chuyển đổi.
- Định dạng và thời hạn xuất dữ liệu.
- Xóa dữ liệu và bản sao theo điều kiện đã thỏa thuận.
- Thu hồi tài khoản, khóa và quyền truy cập.
- Bàn giao tài liệu, cấu hình và kiến thức.
- Hỗ trợ trong giai đoạn chuyển tiếp.
- Xác nhận hoàn tất và bằng chứng xóa.

### 10.7. Giới hạn trách nhiệm và bồi thường

Các điều khoản về giới hạn trách nhiệm, bồi thường, sở hữu trí tuệ và bảo hiểm cần được pháp chế đánh giá theo luật và mức rủi ro. Người mua cần hiểu phần tổn thất nào có thể không được bồi hoàn hoặc có giới hạn, đặc biệt khi sản phẩm xử lý dữ liệu nhạy cảm hoặc hỗ trợ dịch vụ trọng yếu.

## 11. Kiểm thử, triển khai và nghiệm thu

Một sản phẩm được chọn qua thẩm định vẫn có thể tạo rủi ro nếu triển khai sai. Nghiệm thu cần xác minh cả chức năng và yêu cầu kiểm soát.

### 11.1. Chuẩn bị triển khai

- Xác định chủ sở hữu sản phẩm và hệ thống.
- Hoàn tất kiến trúc và luồng dữ liệu.
- Xác định tài khoản, vai trò và quyền quản trị.
- Xác định luồng mạng, API và kết nối bên ngoài.
- Chuẩn bị cấu hình bảo mật.
- Xác định môi trường thử nghiệm và dữ liệu sử dụng.
- Xác định phương án rollback và khôi phục.
- Đào tạo người vận hành và người dùng.

### 11.2. Kiểm thử chấp nhận

Kiểm tra:

- Chức năng theo yêu cầu.
- Hiệu năng và độ ổn định.
- Xác thực, phân quyền và phân tách nhiệm vụ.
- Mã hóa và quản lý khóa.
- Nhật ký và khả năng giám sát.
- Sao lưu, xuất dữ liệu và khôi phục.
- Tương thích và tích hợp.
- Khả năng cập nhật và rollback.
- Quyền riêng tư và thời hạn lưu.
- Tài liệu, hỗ trợ và quy trình vận hành.

### 11.3. Điều kiện go-live

Trước khi đưa vào vận hành, cần xác nhận:

- Các yêu cầu bắt buộc đã đạt.
- Vấn đề nghiêm trọng đã được khắc phục hoặc có quyết định phù hợp.
- Rủi ro còn lại được phê duyệt đúng thẩm quyền.
- Tài khoản mặc định và quyền không cần thiết đã được xử lý.
- Log, cảnh báo và đầu mối hỗ trợ đã hoạt động.
- Backup, restore và phương án khôi phục đã được kiểm tra.
- Hợp đồng và tài liệu bàn giao đầy đủ.
- Owner và SLA đã được xác nhận.

Không nên đưa sản phẩm vào vận hành chỉ vì đã giao hàng hoặc hết thời gian thử nghiệm. Nghiệm thu phải dựa trên tiêu chí được thống nhất trước.

## 12. Quản lý trong thời gian sử dụng

Rủi ro sản phẩm thay đổi theo thời gian. Một sản phẩm an toàn ở thời điểm mua có thể trở nên rủi ro khi có lỗ hổng mới, nhà cung cấp thay đổi, cấu hình mở rộng hoặc phiên bản hết hỗ trợ.

### 12.1. Quản lý lỗ hổng và cập nhật

- Theo dõi thông báo bảo mật của nhà cung cấp.
- Đánh giá mức độ và khả năng ảnh hưởng đến phiên bản đang dùng.
- Xác định tài sản và dịch vụ bị ảnh hưởng.
- Lập kế hoạch vá hoặc biện pháp bù đắp.
- Kiểm thử bản cập nhật và rollback.
- Xác minh sau triển khai.
- Lưu bằng chứng và cập nhật risk register.

### 12.2. Quản lý thay đổi sản phẩm

Nhà cung cấp có thể thay đổi tính năng, API, mô hình lưu trữ, subprocessor, giao diện quản trị hoặc điều khoản dịch vụ. Tổ chức cần yêu cầu thông báo thay đổi trọng yếu và đánh giá tác động trước khi chấp nhận khi có thể.

### 12.3. Theo dõi hiệu năng và tính liên tục

- Theo dõi SLA và sự cố dịch vụ.
- Kiểm tra backup và khả năng khôi phục.
- Theo dõi năng lực và tình trạng nhà cung cấp.
- Kiểm tra giới hạn dung lượng hoặc số lượng người dùng.
- Xem xét kế hoạch kinh doanh liên tục.
- Kiểm tra phương án chuyển đổi hoặc vận hành thay thế.

### 12.4. Rà soát quyền và dữ liệu

- Rà soát tài khoản người dùng và quản trị.
- Thu hồi quyền khi nhân sự hoặc nhà cung cấp thay đổi.
- Kiểm tra dữ liệu được thu thập và sử dụng.
- Rà soát thời hạn lưu và dữ liệu không còn cần thiết.
- Xác minh quyền truy cập hỗ trợ từ xa.
- Kiểm tra luồng dữ liệu mới và bên nhận mới.

### 12.5. Đánh giá nhà cung cấp định kỳ

Tần suất đánh giá phụ thuộc mức độ quan trọng và rủi ro. Có thể xem báo cáo bảo đảm, sự cố, thay đổi tổ chức, tình trạng hỗ trợ, kết quả xử lý lỗ hổng, thay đổi subprocessor và năng lực tài chính.

## 13. Quản lý sự cố liên quan đến sản phẩm

Khi sản phẩm hoặc nhà cung cấp gặp sự cố, tổ chức cần biết ai chịu trách nhiệm, dữ liệu nào bị ảnh hưởng và cách phối hợp.

### 13.1. Các tình huống

- Phát hiện lỗ hổng nghiêm trọng trong phiên bản đang sử dụng.
- Nhà cung cấp bị xâm phạm và thông tin xác thực hỗ trợ có nguy cơ lộ.
- Bản cập nhật gây lỗi hoặc làm gián đoạn dịch vụ.
- Thiết bị bị giả mạo hoặc firmware bị can thiệp.
- Dữ liệu bị truy cập trái phép tại nền tảng của nhà cung cấp.
- Nhà cung cấp ngừng dịch vụ hoặc mất khả năng hỗ trợ.

### 13.2. Các bước xử lý

1. Tiếp nhận thông báo và xác minh nguồn.
2. Xác định sản phẩm, phiên bản, tài sản và dữ liệu liên quan.
3. Đánh giá mức độ, phạm vi và tác động.
4. Phối hợp nhà cung cấp, SOC, IT, pháp chế, privacy và chủ sở hữu nghiệp vụ.
5. Áp dụng biện pháp giới hạn như cô lập, tắt chức năng, thu hồi quyền hoặc vá lỗi.
6. Bảo toàn log và bằng chứng.
7. Đánh giá nghĩa vụ thông báo theo luật, hợp đồng và chính sách.
8. Khôi phục dịch vụ và xác minh an toàn.
9. Cập nhật risk register, finding và kế hoạch cải tiến.

### 13.3. Kiểm tra sau sự cố

Sau sự cố, cần xem liệu đánh giá trước mua có bỏ sót yếu tố nào, điều khoản hợp đồng có đủ không, thông báo của nhà cung cấp có kịp thời không, kiểm soát triển khai có hoạt động không và cần thay đổi tiêu chí thẩm định cho các lần mua tiếp theo hay không.

## 14. Kết thúc vòng đời và khả năng thoát

Kết thúc sử dụng là một phần của quản trị rủi ro sản phẩm. Nếu không có kế hoạch, tổ chức có thể mất dữ liệu, để lại tài khoản hoạt động hoặc tiếp tục phụ thuộc vào sản phẩm hết hỗ trợ.

### 14.1. Chuẩn bị kết thúc

- Xác định ngày hết hợp đồng hoặc ngày ngừng hỗ trợ.
- Xác định sản phẩm thay thế và kế hoạch chuyển đổi.
- Lập danh sách dữ liệu, cấu hình và tích hợp cần chuyển.
- Xác định người chịu trách nhiệm và lịch trình.
- Đánh giá rủi ro gián đoạn trong thời gian chuyển tiếp.
- Thông báo cho các bên liên quan.

### 14.2. Xuất và chuyển dữ liệu

Kiểm tra định dạng, tính đầy đủ, khả năng đọc, metadata, quyền truy cập và khả năng nhập vào hệ thống mới. Nên thực hiện thử nghiệm xuất/nhập trước thời điểm chấm dứt nếu sản phẩm chứa dữ liệu quan trọng.

### 14.3. Thu hồi và xóa

- Thu hồi tài khoản và token.
- Thu hồi quyền hỗ trợ từ xa.
- Xóa hoặc đặt lại thiết bị theo quy trình.
- Yêu cầu nhà cung cấp xóa dữ liệu và bản sao theo thỏa thuận.
- Xử lý khóa, chứng thư và thông tin xác thực.
- Xác minh bản sao lưu, log và dữ liệu dẫn xuất theo chính sách.
- Lưu xác nhận xóa hoặc hồ sơ tiêu hủy khi cần.

### 14.4. Xử lý thiết bị vật lý

Thiết bị có thể chứa ổ lưu trữ, cấu hình mạng, khóa, chứng thư hoặc thông tin xác thực. Trước khi trả, thanh lý hoặc tái sử dụng, cần thực hiện xóa an toàn hoặc tiêu hủy theo mức độ nhạy cảm và quy trình tổ chức.

### 14.5. Kiểm tra sau kết thúc

Xác nhận:

- Dữ liệu đã được chuyển hoặc xử lý theo quyết định.
- Tài khoản và quyền truy cập đã bị thu hồi.
- Tích hợp và kết nối không còn cần thiết đã được ngắt.
- Giấy phép và chi phí định kỳ đã kết thúc.
- Bằng chứng bàn giao và xóa được lưu.
- Rủi ro còn lại và nghĩa vụ lưu trữ đã được ghi nhận.

## 15. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Business owner | Xác định nhu cầu, mục đích và tác động đến hoạt động |
| Product/system owner | Chịu trách nhiệm về sản phẩm, phạm vi, cấu hình và vòng đời |
| Procurement | Điều phối lựa chọn, hồ sơ nhà cung cấp, thương lượng và đơn hàng |
| CISO/security team | Đánh giá yêu cầu bảo mật, kiến trúc, lỗ hổng và giám sát |
| Privacy officer/DPO nếu áp dụng | Tư vấn đánh giá quyền riêng tư và nghĩa vụ xử lý dữ liệu |
| GRC/risk management | Định nghĩa phương pháp, quản lý risk register và theo dõi rủi ro còn lại |
| Legal/compliance | Rà soát hợp đồng, nghĩa vụ, giấy phép và yêu cầu áp dụng |
| IT/architecture | Đánh giá tương thích, tích hợp, triển khai và vận hành |
| Finance | Đánh giá chi phí, ngân sách và tổng chi phí sở hữu |
| Vendor manager | Theo dõi hiệu lực nhà cung cấp, SLA và thay đổi |
| Internal audit | Đánh giá độc lập quy trình mua sắm và quản lý rủi ro khi phù hợp |
| Approver/management | Quyết định mua và chấp nhận rủi ro trong thẩm quyền |

### 15.1. Ma trận trách nhiệm minh họa

| Hoạt động | Business owner | Procurement | Security/GRC | Legal/Privacy | Management |
| --- | --- | --- | --- | --- | --- |
| Xác định nhu cầu | R/A | C | C | I | I |
| Phân loại rủi ro | C | I | R | C | A theo thẩm quyền |
| Đánh giá sản phẩm | R | C | R | C | I |
| Thẩm định nhà cung cấp | C | R | R | C | A theo thẩm quyền |
| Rà soát hợp đồng | C | R | C | R | A theo thẩm quyền |
| Chấp nhận residual risk | C | I | C | C | A |
| Nghiệm thu | R | C | R | C | I |
| Giám sát vòng đời | R | C | R | C | A theo thẩm quyền |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Ma trận thực tế cần điều chỉnh theo cơ cấu và quy định của tổ chức; mỗi hoạt động nên có một vai trò A rõ ràng.

## 16. Bằng chứng phục vụ quyết định và kiểm toán

Một quyết định mua có kiểm soát cần có hồ sơ đủ để tái dựng lý do lựa chọn, mức rủi ro và điều kiện phê duyệt.

Các bằng chứng có thể gồm:

- Đề xuất nhu cầu và business case.
- Phân loại sản phẩm và dữ liệu.
- Yêu cầu chức năng, bảo mật và quyền riêng tư.
- RFP, tiêu chí chấm điểm và kết quả lựa chọn.
- Hồ sơ thẩm định nhà cung cấp.
- Báo cáo bảo đảm, chứng nhận và ngoại lệ.
- Kiến trúc, data flow và đánh giá tích hợp.
- SBOM hoặc danh mục thành phần khi phù hợp.
- Kết quả proof of concept và kiểm thử.
- Risk assessment, residual risk và quyết định phê duyệt.
- Hợp đồng, phụ lục bảo mật và thỏa thuận xử lý dữ liệu.
- Biên bản nghiệm thu và kết quả kiểm tra go-live.
- Hồ sơ cập nhật, lỗ hổng, sự cố và đánh giá định kỳ.
- Hồ sơ xuất dữ liệu, thu hồi quyền và xác nhận xóa khi kết thúc.

### 16.1. Liên kết bằng chứng với rủi ro và kiểm soát

Một chuỗi truy xuất có thể là:

~~~text
Purchase request
  -> Product / Supplier ID
    -> Data and system scope
      -> Risk ID / Risk scenario
        -> Security and privacy requirements
          -> Due diligence evidence
            -> Risk decision / approval
              -> Contract and acceptance criteria
                -> Test and deployment evidence
                  -> Operational monitoring
                    -> Exit and deletion evidence
~~~

### 16.2. Metadata hồ sơ mua sắm

| Trường | Nội dung |
| --- | --- |
| Purchase ID | Mã đề xuất hoặc giao dịch mua |
| Product ID | Mã sản phẩm và phiên bản |
| Supplier ID | Mã nhà cung cấp |
| Business owner | Chủ sở hữu nghiệp vụ |
| Product/system owner | Chủ sở hữu kỹ thuật |
| Data classification | Phân loại dữ liệu được xử lý |
| Risk ID | Rủi ro liên quan |
| Assessment date | Ngày đánh giá |
| Approver | Người phê duyệt |
| Contract reference | Hợp đồng và phụ lục |
| Acceptance criteria | Tiêu chí nghiệm thu |
| Evidence references | Hồ sơ thẩm định và kiểm thử |
| Review date | Ngày đánh giá lại |
| Lifecycle status | Đề xuất, thử nghiệm, vận hành, ngừng sử dụng |

Hồ sơ cần được phân loại và bảo vệ. Báo cáo bảo mật, sơ đồ kiến trúc, SBOM và thông tin lỗ hổng có thể nhạy cảm; chỉ người có nhu cầu công việc mới được truy cập.

## 17. Chỉ số theo dõi rủi ro mua sản phẩm

Tổ chức có thể dùng các chỉ số sau để đánh giá chất lượng quy trình:

| Chỉ số | Ý nghĩa |
| --- | --- |
| High-risk purchase coverage | Tỷ lệ sản phẩm rủi ro cao được thẩm định trước khi ký |
| Security requirement coverage | Tỷ lệ yêu cầu bảo mật bắt buộc được đáp ứng hoặc có quyết định ngoại lệ |
| Due diligence completion | Tỷ lệ hồ sơ thẩm định hoàn tất trước phê duyệt |
| Open procurement risks | Số rủi ro mua sắm còn mở theo mức độ |
| Supplier assessment freshness | Mức cập nhật của đánh giá nhà cung cấp trọng yếu |
| Critical vulnerability SLA | Tỷ lệ lỗ hổng nghiêm trọng được xử lý theo cam kết |
| Acceptance defect rate | Số vấn đề trọng yếu phát hiện khi nghiệm thu |
| Unapproved integration count | Số kết nối hoặc tích hợp chưa được phê duyệt |
| EOL exposure | Số sản phẩm đang dùng đã hết hoặc sắp hết hỗ trợ |
| Exit readiness | Tỷ lệ sản phẩm trọng yếu có kế hoạch xuất dữ liệu và kết thúc |
| Evidence completeness | Tỷ lệ hồ sơ mua sắm có đủ bằng chứng bắt buộc |

Mỗi chỉ số cần định nghĩa mẫu số, nguồn, kỳ đo, owner và ngưỡng hành động. Không nên tối ưu tỷ lệ thẩm định bằng cách hoàn thành biểu mẫu hình thức; chất lượng và tính phù hợp của bằng chứng vẫn cần được kiểm tra.

## 18. Tình huống thực hành: mua nền tảng quản lý khách hàng

Một doanh nghiệp muốn mua nền tảng SaaS để quản lý thông tin khách hàng, lịch sử giao dịch và yêu cầu hỗ trợ. Sản phẩm cần tích hợp với hệ thống định danh, email và kho dữ liệu phân tích.

### 18.1. Xác định nhu cầu và phạm vi

Business owner xác định mục tiêu là hợp nhất hồ sơ khách hàng và giảm thời gian xử lý yêu cầu. Nhóm dự án xác định dữ liệu gồm thông tin liên hệ, mã khách hàng, lịch sử giao dịch, nội dung trao đổi và tệp đính kèm. Sản phẩm sẽ được nhân viên hỗ trợ, quản lý và một số nhân viên nhà cung cấp sử dụng.

### 18.2. Phân loại

Sản phẩm được xếp mức rủi ro cao vì xử lý dữ liệu khách hàng, truy cập qua Internet, tích hợp nhiều hệ thống và trở thành thành phần quan trọng của quy trình hỗ trợ.

### 18.3. Đặt yêu cầu

Nhóm yêu cầu SSO, MFA, phân quyền theo vai trò, log quản trị, xuất log, mã hóa, backup, xuất dữ liệu, thời hạn thông báo sự cố, danh sách subprocessor, cơ chế xóa và hỗ trợ chấm dứt dịch vụ.

### 18.4. Thẩm định

Nhóm security xem kiến trúc, báo cáo kiểm thử và quy trình quản lý lỗ hổng. Privacy/legal xem mục đích, vai trò xử lý, vị trí dữ liệu và điều khoản. Procurement kiểm tra năng lực, tham chiếu khách hàng, chi phí toàn vòng đời và điều kiện chấm dứt.

Thử nghiệm cho thấy sản phẩm hỗ trợ MFA và SSO, nhưng log chi tiết chỉ được giữ trong thời gian ngắn ở gói tiêu chuẩn. Nhà cung cấp có thể tăng thời hạn lưu ở gói cao hơn hoặc chuyển log về hệ thống của khách hàng qua API.

### 18.5. Đánh giá và xử lý rủi ro

Rủi ro chính gồm thiếu bằng chứng điều tra khi sự cố xảy ra, quyền hỗ trợ từ xa quá rộng, phụ thuộc nhà cung cấp và khó xuất dữ liệu đầy đủ. Nhóm yêu cầu bật log xuất về SIEM, giới hạn quyền hỗ trợ theo ticket và ghi điều khoản về xuất dữ liệu, xóa và thông báo sự cố.

Nếu một yêu cầu chưa thể đáp ứng trước go-live, cần đánh giá residual risk, xác định kiểm soát bù đắp, thời hạn và cấp có thẩm quyền chấp nhận. Điều kiện này phải được ghi nhận, không chỉ trao đổi qua email không chính thức.

### 18.6. Nghiệm thu

Trước khi vận hành, nhóm kiểm tra SSO/MFA, quyền người dùng, log, tích hợp, backup/export, quy trình yêu cầu xóa và kênh hỗ trợ sự cố. Dữ liệu thử nghiệm được tạo giả. Các vấn đề nghiêm trọng phải được xử lý hoặc có quyết định theo thẩm quyền.

### 18.7. Giám sát

Trong vận hành, owner theo dõi SLA, sự cố, thay đổi subprocessor, cập nhật bảo mật, quyền hỗ trợ và việc xuất log. GRC rà soát residual risk định kỳ và khi có thay đổi trọng yếu.

### 18.8. Kết thúc

Khi thay nền tảng, doanh nghiệp cần xuất dữ liệu và metadata, kiểm tra khả năng nhập vào hệ thống mới, thu hồi tài khoản, ngắt tích hợp và nhận xác nhận xóa dữ liệu theo hợp đồng.

Tình huống cho thấy đánh giá rủi ro mua sản phẩm phải đi cùng quyết định kiến trúc, hợp đồng, nghiệm thu và vận hành. Giá mua hoặc tính năng tốt không thể thay thế việc xác định điều kiện bảo vệ và khả năng thoát.

## 19. Những sai lầm thường gặp

- **Chọn chỉ theo giá và tính năng.** Chi phí vòng đời, bảo mật và khả năng thoát không được xem xét.
- **Đánh giá quá muộn.** Rủi ro được phát hiện sau khi đã ký hoặc tích hợp.
- **Dựa hoàn toàn vào bảng tự khai của nhà cung cấp.** Không kiểm tra bằng chứng độc lập hoặc thử nghiệm.
- **Coi chứng nhận là bảo đảm tuyệt đối.** Không xem phạm vi, kỳ và ngoại lệ.
- **Chỉ đánh giá nhà cung cấp.** Bỏ qua thiết kế và phiên bản sản phẩm cụ thể.
- **Bỏ qua thành phần bên thứ ba.** Không biết thư viện, firmware hoặc subprocessor tham gia.
- **Không xác định luồng dữ liệu.** Log, bản sao và môi trường hỗ trợ không được tính đến.
- **Không đưa yêu cầu vào hợp đồng.** Cam kết trong buổi demo không trở thành nghĩa vụ rõ ràng.
- **Nghiệm thu theo chức năng.** Không kiểm tra bảo mật, quyền riêng tư và khôi phục.
- **Không phân định trách nhiệm chia sẻ.** Nhà cung cấp và khách hàng đều cho rằng bên kia xử lý vấn đề.
- **Không có kế hoạch thoát.** Dữ liệu và quy trình bị khóa vào nền tảng.
- **Không đánh giá lại.** Lỗ hổng, thay đổi dịch vụ và EOL không được theo dõi.
- **Chấp nhận rủi ro không đúng thẩm quyền.** Owner dự án tự quyết định phần rủi ro vượt khẩu vị.
- **Thiếu bằng chứng.** Không thể giải thích vì sao sản phẩm được chọn và rủi ro được chấp nhận.

## 20. Tự kiểm tra trước khi phê duyệt mua sản phẩm

Trước khi phê duyệt, hãy tự hỏi:

1. Nhu cầu và mục đích sử dụng sản phẩm đã rõ chưa?
2. Sản phẩm thuộc loại nào và có những thành phần/dịch vụ nào đi kèm?
3. Dữ liệu nào được thu thập, lưu, truyền và xử lý?
4. Sản phẩm có kết nối hệ thống hoặc nắm quyền truy cập nào?
5. Tác động nếu sản phẩm bị xâm phạm, lỗi hoặc ngừng hoạt động là gì?
6. Nhà cung cấp, nhà sản xuất, subprocessor và chuỗi cung ứng đã được xác định chưa?
7. Yêu cầu bảo mật, quyền riêng tư và vận hành có tiêu chí kiểm chứng không?
8. Bằng chứng thẩm định có phù hợp phạm vi và phiên bản sản phẩm không?
9. Lỗ hổng, cập nhật và thời gian hỗ trợ được quản lý thế nào?
10. Hợp đồng có quy định sự cố, dữ liệu, kiểm toán và trách nhiệm không?
11. Sản phẩm có được kiểm thử và nghiệm thu theo tiêu chí không?
12. Residual risk có được đánh giá và phê duyệt đúng thẩm quyền không?
13. Có owner, quy trình giám sát và lịch đánh giá lại không?
14. Có thể xuất dữ liệu, thu hồi quyền và kết thúc sản phẩm an toàn không?
15. Hồ sơ có đủ để giải thích quyết định mua và tái dựng việc đánh giá không?

Nếu câu trả lời chưa rõ, cần ghi nhận khoảng trống, xác định owner và hoàn tất thẩm định hoặc xin quyết định phù hợp trước khi cam kết mua hay đưa sản phẩm vào vận hành.

## Kết luận

Risk khi mua sản phẩm là rủi ro phát sinh trong quá trình lựa chọn, mua, triển khai, sử dụng và kết thúc một sản phẩm có thể ảnh hưởng đến dữ liệu, hệ thống, hoạt động và mục tiêu của tổ chức. Rủi ro không chỉ đến từ nhà cung cấp mà còn từ thiết kế sản phẩm, thành phần chuỗi cung ứng, cấu hình tích hợp, điều khoản hợp đồng và cách tổ chức vận hành.

Quản trị hiệu quả cần bắt đầu trước khi mua: xác định nhu cầu và phạm vi, phân loại sản phẩm, đặt yêu cầu bảo mật và quyền riêng tư, thẩm định nhà cung cấp và sản phẩm, đánh giá inherent risk và residual risk, thương lượng điều khoản, kiểm thử và nghiệm thu. Trong suốt vòng đời, tổ chức cần theo dõi lỗ hổng, cập nhật, sự cố, thay đổi và năng lực nhà cung cấp; đồng thời duy trì kế hoạch xuất dữ liệu, thu hồi quyền và xóa an toàn khi kết thúc. Khi trách nhiệm, quyết định và bằng chứng được liên kết với risk register và control register, tổ chức có thể lựa chọn sản phẩm phù hợp, giải trình rủi ro còn lại và duy trì khả năng kiểm soát.
