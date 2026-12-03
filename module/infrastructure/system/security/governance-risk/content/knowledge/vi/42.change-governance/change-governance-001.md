# Change risk

Thay đổi là một phần thường xuyên trong hoạt động của tổ chức: triển khai hệ thống mới, nâng cấp nền tảng, sửa cấu hình, thay đổi quyền truy cập, chuyển dữ liệu, điều chỉnh quy trình, thay nhà cung cấp hoặc cập nhật chính sách. Thay đổi có thể giúp tăng hiệu quả, giảm rủi ro và đáp ứng nhu cầu kinh doanh, nhưng cũng có thể tạo ra lỗ hổng, gián đoạn dịch vụ, mất dữ liệu, vi phạm nghĩa vụ hoặc làm suy yếu kiểm soát đang hoạt động.

**Change risk (rủi ro thay đổi)** là khả năng một thay đổi được đề xuất, phê duyệt, triển khai hoặc vận hành tạo ra hậu quả không mong muốn đối với mục tiêu, tài sản, dịch vụ, con người, dữ liệu, nghĩa vụ hoặc khả năng kiểm soát của tổ chức. Quản lý change risk là quá trình nhận diện, đánh giá, xử lý, phê duyệt, giám sát và rà soát rủi ro trong suốt vòng đời thay đổi.

Trong SECURITY_GOVERNANCE_RISK, change risk kết nối quản trị thay đổi với quản trị rủi ro an toàn thông tin. Mọi thay đổi có ảnh hưởng đến hệ thống, dữ liệu, nhà cung cấp, kiểm soát hoặc nghĩa vụ cần được xem xét theo mức độ tác động. Tổ chức cần hiểu điều gì có thể sai, ai chịu trách nhiệm, biện pháp nào phải có trước khi triển khai, cách phát hiện sự cố và cách khôi phục khi thay đổi không đạt kết quả.

## 1. Change risk là gì?

Change risk phát sinh khi trạng thái hiện tại của tổ chức được điều chỉnh. Thay đổi có thể là thay đổi công nghệ, cấu hình, quy trình, tổ chức, nhân sự, nhà cung cấp, dữ liệu, địa điểm hoặc mô hình vận hành. Rủi ro không chỉ nằm ở nội dung thay đổi mà còn ở cách thay đổi được lập kế hoạch, kiểm thử, phê duyệt, triển khai và bàn giao.

Ví dụ:

- Nâng cấp hệ thống IAM có thể gây lỗi xác thực hoặc mở rộng quyền ngoài dự kiến.
- Thay đổi quy tắc firewall có thể làm gián đoạn dịch vụ hoặc mở cổng không cần thiết.
- Chuyển dữ liệu sang cloud có thể tạo rủi ro về vị trí lưu trữ, quyền truy cập và trách nhiệm nhà cung cấp.
- Thay đổi quy trình xử lý sự cố có thể làm chậm việc chuyển cấp hoặc thông báo.
- Thay nhà cung cấp dịch vụ có thể làm mất khả năng truy xuất dữ liệu hoặc bằng chứng.
- Tái cấu trúc nhân sự có thể để lại tài khoản cũ hoặc làm mất chủ sở hữu kiểm soát.

### Thay đổi không chỉ là thay đổi kỹ thuật

Một thay đổi chính sách hoặc trách nhiệm cũng có thể làm thay đổi rủi ro. Ví dụ, chuyển quyền phê duyệt ngoại lệ sang một cấp quản lý khác có thể làm thay đổi mức giám sát, tốc độ quyết định và khả năng xung đột lợi ích. Thay đổi sản phẩm có thể làm phát sinh dữ liệu mới, khách hàng mới hoặc nghĩa vụ mới.

### Rủi ro thay đổi và rủi ro vận hành sau thay đổi

Change risk bao gồm rủi ro trong quá trình chuyển trạng thái và rủi ro do trạng thái mới tạo ra. Một đợt triển khai có thể hoàn tất không lỗi nhưng cấu hình mới vẫn làm giảm khả năng giám sát hoặc tạo phụ thuộc lâu dài. Vì vậy, đánh giá không dừng ở thời điểm go-live.

## 2. Vì sao cần quản lý change risk?

Quản lý thay đổi có kỷ luật giúp tổ chức đạt mục tiêu thay đổi mà vẫn duy trì mức rủi ro trong giới hạn được chấp nhận.

- **Bảo vệ tính sẵn sàng:** giảm nguy cơ gián đoạn dịch vụ và mất khả năng phục hồi.
- **Bảo vệ dữ liệu:** tránh truy cập sai, mất mát, thay đổi trái phép hoặc chuyển dữ liệu ngoài phạm vi.
- **Duy trì kiểm soát:** bảo đảm kiểm soát hiện có không bị vô hiệu hóa hoặc suy yếu ngoài ý muốn.
- **Đáp ứng nghĩa vụ:** nhận diện yêu cầu pháp lý, hợp đồng và chính sách bị ảnh hưởng.
- **Giảm sự cố triển khai:** phát hiện lỗi qua đánh giá, kiểm thử và kế hoạch quay lui.
- **Làm rõ trách nhiệm:** xác định người đề xuất, người đánh giá, người phê duyệt và người triển khai.
- **Hỗ trợ quyết định:** cung cấp thông tin về lợi ích, rủi ro, phương án và rủi ro còn lại.
- **Tạo khả năng truy vết:** lưu lại lý do, phê duyệt, kết quả kiểm thử và quyết định sau triển khai.

Nếu không quản lý change risk, tổ chức có thể triển khai thay đổi không được đánh giá, bỏ qua phụ thuộc, thiếu phương án khôi phục hoặc không biết ai chịu trách nhiệm khi xảy ra sự cố.

## 3. Phân biệt change risk với các khái niệm liên quan

| Khái niệm | Trọng tâm | Câu hỏi chính |
|---|---|---|
| Change management | Quản lý yêu cầu, đánh giá, phê duyệt, lập lịch, triển khai và đóng thay đổi | Thay đổi được kiểm soát theo quy trình nào? |
| Change risk | Rủi ro do thay đổi hoặc cách thực hiện thay đổi tạo ra | Điều gì có thể sai và hậu quả là gì? |
| Project risk | Rủi ro ảnh hưởng mục tiêu, tiến độ, chi phí hoặc kết quả của dự án | Dự án có thể không đạt mục tiêu như thế nào? |
| Operational risk | Rủi ro trong hoạt động thường xuyên | Hoạt động hằng ngày có thể thất bại ra sao? |
| Security risk | Rủi ro ảnh hưởng tính bảo mật, toàn vẹn và sẵn sàng | Tài sản và thông tin có thể bị tổn hại thế nào? |
| Configuration management | Quản lý trạng thái và thay đổi cấu hình của thành phần | Cấu hình nào đang có hiệu lực và ai đã thay đổi? |
| Release/deployment management | Đưa phiên bản hoặc thay đổi vào môi trường vận hành | Bản phát hành được triển khai an toàn ra sao? |
| Business continuity | Duy trì hoặc khôi phục hoạt động khi có gián đoạn | Tổ chức tiếp tục hoạt động như thế nào khi xảy ra sự cố? |

Change management là cơ chế quản trị; change risk là nội dung rủi ro cần được đánh giá trong cơ chế đó. Một quy trình thay đổi đầy đủ vẫn có thể xử lý rủi ro kém nếu câu hỏi đánh giá không phù hợp hoặc bằng chứng không đáng tin.

## 4. Phạm vi thay đổi cần xem xét

Tổ chức cần xác định những thay đổi nào phải đi qua quy trình quản lý thay đổi và mức đánh giá tương ứng. Các nhóm thường gặp:

### Thay đổi công nghệ và hạ tầng

- Máy chủ, hệ điều hành, mạng và thiết bị bảo mật.
- Cloud, container, nền tảng ảo hóa và dịch vụ SaaS.
- Cơ sở dữ liệu, kho dữ liệu và hệ thống sao lưu.
- IAM, PAM, MFA, khóa mã hóa và chứng thư.
- Firewall, DNS, VPN, proxy và API gateway.
- Công cụ giám sát, SIEM, EDR và DLP.

### Thay đổi ứng dụng và dữ liệu

- Phát hành phiên bản phần mềm.
- Thay đổi mã nguồn, thư viện và thành phần bên thứ ba.
- Thay đổi schema, luồng dữ liệu hoặc giao diện API.
- Chuyển đổi, sao chép, lưu trữ hoặc xóa dữ liệu.
- Thay đổi mô hình phân quyền hoặc xử lý dữ liệu cá nhân.

### Thay đổi quy trình và kiểm soát

- Sửa chính sách, tiêu chuẩn hoặc quy trình.
- Thay đổi tần suất rà soát và giám sát.
- Thay đổi bước phê duyệt hoặc phân tách nhiệm vụ.
- Thay đổi quy trình ứng phó sự cố, backup hoặc khôi phục.
- Thay đổi tiêu chí acceptance và escalation.

### Thay đổi tổ chức và nhân sự

- Tái cấu trúc đơn vị hoặc phân công lại trách nhiệm.
- Thay đổi chủ sở hữu tài sản, dữ liệu hoặc rủi ro.
- Thay đổi nhân sự có quyền đặc quyền.
- Thuê ngoài hoặc chuyển giao hoạt động.
- Thay đổi địa điểm làm việc hoặc mô hình làm việc từ xa.

### Thay đổi nhà cung cấp và hợp đồng

- Lựa chọn, thay thế hoặc chấm dứt nhà cung cấp.
- Thêm nhà thầu phụ.
- Thay đổi vị trí xử lý dữ liệu.
- Thay đổi điều khoản bảo mật, SLA hoặc quyền kiểm toán.
- Thay đổi mô hình dịch vụ hoặc trách nhiệm chung.

### Thay đổi kinh doanh và sản phẩm

- Ra mắt sản phẩm hoặc tính năng mới.
- Mở rộng thị trường, khách hàng hoặc kênh phân phối.
- Thay đổi mô hình doanh thu hoặc quy trình nghiệp vụ.
- Tích hợp, sáp nhập hoặc mua lại.
- Thay đổi cách sử dụng dữ liệu hoặc tự động hóa quyết định.

Không phải mọi thay đổi đều cần cùng cấp phê duyệt. Phạm vi và mức đánh giá phải dựa trên tác động, mức trọng yếu, tính khẩn cấp và nghĩa vụ liên quan.

## 5. Phân loại thay đổi

Phân loại giúp chọn quy trình, mức đánh giá và thẩm quyền phù hợp. Một mô hình phổ biến gồm thay đổi chuẩn, thay đổi thông thường và thay đổi khẩn cấp; tổ chức cần định nghĩa cụ thể theo môi trường của mình.

| Loại thay đổi | Đặc điểm | Cách quản lý |
|---|---|---|
| Standard change | Lặp lại, rủi ro thấp, đã được đánh giá trước và có quy trình chuẩn được phê duyệt | Thực hiện theo mẫu, điều kiện và phạm vi đã định; vẫn ghi nhận và giám sát |
| Normal change | Cần đánh giá và phê duyệt riêng trước khi triển khai | Đánh giá rủi ro, kiểm thử, lập kế hoạch, phê duyệt và review |
| Emergency change | Cần thực hiện nhanh để xử lý sự cố hoặc giảm nguy cơ nghiêm trọng | Phê duyệt khẩn theo cơ chế được ủy quyền, ghi nhận lý do, kiểm tra hậu triển khai |

### Standard change không phải thay đổi không có rủi ro

Thay đổi chuẩn chỉ được coi là chuẩn khi đã có phạm vi, điều kiện, hướng dẫn và tiêu chí rủi ro được phê duyệt. Nếu điều kiện thay đổi hoặc có sự cố lặp lại, cần xem xét đưa thay đổi trở lại quy trình normal change.

### Emergency change không phải bỏ qua kiểm soát

Tình huống khẩn cấp có thể cần rút ngắn một số bước, nhưng vẫn cần xác định người có thẩm quyền, phạm vi tối thiểu, biện pháp bảo vệ, ghi nhận quyết định và rà soát sau triển khai. Việc bỏ qua mọi ghi nhận sẽ làm mất khả năng giải trình.

### Thay đổi có tác động cao

Một thay đổi có thể cần hội đồng hoặc cấp quản trị cao hơn khi ảnh hưởng hệ thống trọng yếu, dữ liệu nhạy cảm, dịch vụ khách hàng, nghĩa vụ pháp lý, nhà cung cấp trọng yếu hoặc mức rủi ro vượt khẩu vị.

## 6. Nguồn phát sinh change risk

Rủi ro có thể xuất phát từ nội dung thay đổi, cách triển khai hoặc bối cảnh xung quanh.

### Rủi ro về thiết kế

- Yêu cầu không đầy đủ hoặc mâu thuẫn.
- Kiến trúc mới tạo điểm lỗi đơn hoặc phụ thuộc chưa được đánh giá.
- Kiểm soát bảo mật không được đưa vào thiết kế.
- Phạm vi dữ liệu hoặc người dùng bị đánh giá thấp.
- Kế hoạch chuyển đổi không tính đến tình huống biên.

### Rủi ro về triển khai

- Thực hiện sai thứ tự hoặc sai môi trường.
- Thiếu phân tách nhiệm vụ.
- Quyền triển khai quá rộng.
- Cấu hình sai hoặc dùng nhầm phiên bản.
- Không kiểm tra tính tương thích.
- Thay đổi ngoài cửa sổ hoặc không thông báo cho bên liên quan.

### Rủi ro về kiểm thử

- Kiểm thử không bao phủ trường hợp quan trọng.
- Dữ liệu kiểm thử không đại diện.
- Môi trường kiểm thử khác biệt đáng kể với sản xuất.
- Kết quả kiểm thử không được rà soát độc lập.
- Lỗi nghiêm trọng bị chấp nhận mà không có quyết định đúng thẩm quyền.

### Rủi ro về vận hành

- Đội vận hành không được đào tạo hoặc bàn giao.
- Giám sát không nhận diện được trạng thái mới.
- Tài liệu và runbook lỗi thời.
- Năng lực hỗ trợ hoặc dự phòng không đủ.
- Không có phương án quay lui khả thi.

### Rủi ro về bên ngoài

- Nhà cung cấp thay đổi dịch vụ hoặc API.
- Lỗ hổng mới xuất hiện trong thành phần phụ thuộc.
- Quy định hoặc hợp đồng thay đổi.
- Sự kiện môi trường hoặc hạ tầng ảnh hưởng kế hoạch.
- Phụ thuộc vào một số nhân sự hoặc chuyên gia bên ngoài.

## 7. Nhận diện rủi ro theo vòng đời thay đổi

Rủi ro cần được xem xét tại nhiều thời điểm, vì thông tin ban đầu có thể thay đổi khi thiết kế và triển khai tiến triển.

| Giai đoạn | Câu hỏi nhận diện |
|---|---|
| Đề xuất | Vì sao cần thay đổi? Mục tiêu và phạm vi có rõ không? |
| Phân tích | Tài sản, dữ liệu, dịch vụ, bên liên quan và nghĩa vụ nào bị ảnh hưởng? |
| Thiết kế | Kiến trúc, kiểm soát và phụ thuộc mới có tạo rủi ro không? |
| Phê duyệt | Rủi ro còn lại có trong khẩu vị? Ai có thẩm quyền? |
| Kiểm thử | Trường hợp thất bại, bảo mật và khôi phục đã được kiểm tra chưa? |
| Triển khai | Có thể gián đoạn, mất dữ liệu hoặc thay đổi ngoài dự kiến không? |
| Ổn định | Có chỉ báo, cảnh báo và người hỗ trợ không? |
| Đóng thay đổi | Kết quả có đạt mục tiêu? Có rủi ro hoặc phát hiện còn mở không? |

### Kỹ thuật nhận diện

- Phỏng vấn chủ sở hữu dịch vụ, kiến trúc sư, vận hành, an toàn thông tin và nghiệp vụ.
- Walkthrough luồng thay đổi từ đề xuất đến đóng.
- Xem sơ đồ kiến trúc, data flow, danh mục tài sản và phụ thuộc.
- Phân tích sự cố và thay đổi thất bại trong quá khứ.
- Dùng checklist theo loại thay đổi.
- Phân tích tình huống “điều gì có thể sai?” (what-if).
- Xây dựng kịch bản tấn công hoặc gián đoạn phù hợp.
- Xem xét thay đổi đồng thời và xung đột lịch triển khai.

### Phát biểu rủi ro rõ ràng

Nên mô tả rủi ro theo cấu trúc nguyên nhân – sự kiện – hậu quả.

Ví dụ:

“Do quy trình chuyển đổi dữ liệu không có bước đối soát độc lập, dữ liệu giao dịch có thể bị thiếu hoặc nhân đôi trong quá trình migration, dẫn đến sai lệch số dư và gián đoạn dịch vụ.”

Cách mô tả này giúp xác định kiểm soát cần có, bằng chứng cần thu thập và người chịu trách nhiệm.

## 8. Đánh giá change risk

Đánh giá rủi ro cần phù hợp với mức độ thay đổi và mô hình quản trị rủi ro của tổ chức. Có thể dùng phương pháp định tính, bán định lượng hoặc định lượng.

### Các yếu tố đánh giá

- Mức trọng yếu của dịch vụ và tài sản.
- Độ nhạy cảm, khối lượng và vòng đời dữ liệu.
- Quyền truy cập mới hoặc thay đổi quyền hiện có.
- Mức độ phức tạp và tính mới của công nghệ.
- Phạm vi người dùng, đơn vị và khách hàng bị ảnh hưởng.
- Số lượng hệ thống và nhà cung cấp phụ thuộc.
- Khả năng phát hiện lỗi trước khi tác động lan rộng.
- Khả năng khôi phục và tính sẵn sàng của phương án thay thế.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn.
- Kinh nghiệm, năng lực và lịch sử thay đổi của đội triển khai.
- Tác động khi thay đổi thất bại hoặc bị khai thác.

### Khả năng xảy ra

Đánh giá khả năng thay đổi gây ra sự kiện không mong muốn dựa trên độ phức tạp, mức độ mới, chất lượng thiết kế, kết quả kiểm thử, phụ thuộc, thay đổi đồng thời và lịch sử sự cố.

### Tác động

Đánh giá hậu quả theo nhiều chiều:

- Bảo mật, toàn vẹn và sẵn sàng thông tin.
- Dịch vụ và hoạt động kinh doanh.
- Khách hàng, nhân viên và các bên liên quan.
- Pháp lý, tuân thủ và hợp đồng.
- Tài chính và chi phí phục hồi.
- Danh tiếng và niềm tin.
- An toàn con người hoặc môi trường nếu có liên quan.

### Rủi ro vốn có, hiện tại và còn lại

- **Rủi ro vốn có (inherent risk):** mức rủi ro trước khi xét các kiểm soát.
- **Rủi ro hiện tại:** mức rủi ro trong bối cảnh kiểm soát đang có tại thời điểm đánh giá.
- **Rủi ro còn lại (residual risk):** mức rủi ro sau khi tính đến các biện pháp dự kiến hoặc đã triển khai theo định nghĩa của phương pháp tổ chức.

Khi đánh giá thay đổi, cần ghi rõ đang chấm rủi ro trước triển khai, trong giai đoạn chuyển đổi hay sau khi kiểm soát mới hoạt động. Không nên dùng một điểm số mà không nói rõ trạng thái và giả định.

### Ví dụ thang đánh giá định tính

| Mức | Khả năng | Tác động |
|---|---|---|
| 1 – Rất thấp | Khó xảy ra trong điều kiện đã biết | Ảnh hưởng nhỏ, dễ khôi phục, không ảnh hưởng nghĩa vụ trọng yếu |
| 2 – Thấp | Có thể xảy ra nhưng ít khả năng | Ảnh hưởng hạn chế, có biện pháp xử lý sẵn |
| 3 – Trung bình | Có thể xảy ra trong vòng đời thay đổi | Ảnh hưởng đáng kể đến một dịch vụ hoặc nhóm người dùng |
| 4 – Cao | Có nhiều yếu tố làm tăng khả năng | Ảnh hưởng lớn, gián đoạn hoặc nghĩa vụ có thể bị tác động |
| 5 – Rất cao | Khả năng xảy ra cao hoặc có tín hiệu rõ | Tác động nghiêm trọng, diện rộng hoặc khó phục hồi |

Thang điểm chỉ minh họa. Tổ chức phải định nghĩa tiêu chí và ngưỡng phù hợp. Với nghĩa vụ bắt buộc hoặc tình huống an toàn nghiêm trọng, không nên để điểm tổng hợp che khuất điều kiện phải xử lý.

## 9. Đánh giá tác động thay đổi

Một đánh giá change risk tốt phải xác định phạm vi ảnh hưởng và các phụ thuộc, thay vì chỉ xem thành phần trực tiếp được sửa.

### Tài sản và dịch vụ

- Thành phần nào thay đổi?
- Dịch vụ nào sử dụng thành phần đó?
- Có hệ thống downstream hoặc upstream phụ thuộc không?
- Môi trường production, development và recovery có bị ảnh hưởng khác nhau không?

### Dữ liệu

- Có dữ liệu cá nhân, tài chính, xác thực hoặc dữ liệu nhạy cảm không?
- Dữ liệu được tạo, sao chép, chuyển đổi, lưu hoặc xóa ở đâu?
- Có thay đổi vị trí, người nhận hoặc mục đích xử lý không?
- Có cần kiểm tra tính toàn vẹn và đối soát không?

### Danh tính và quyền

- Ai sẽ có quyền mới hoặc quyền bị thay đổi?
- Tài khoản dịch vụ, nhà cung cấp và tài khoản khẩn cấp có bị ảnh hưởng không?
- MFA, PAM và logging có tiếp tục hoạt động không?
- Có nguy cơ quyền tồn tại lâu hơn nhu cầu không?

### Kiểm soát và nghĩa vụ

- Kiểm soát nào bị thay đổi, tạm dừng hoặc thay thế?
- Nghĩa vụ pháp lý, hợp đồng, giấy phép hoặc chứng nhận nào bị ảnh hưởng?
- Có cần thông báo, phê duyệt hoặc đánh giá bổ sung không?
- Bằng chứng nào cần tạo trong và sau thay đổi?

### Hoạt động và con người

- Người dùng cần đào tạo hoặc thông báo gì?
- Bộ phận hỗ trợ có đủ năng lực không?
- Quy trình vận hành và ứng phó có cần cập nhật không?
- Có rủi ro do thiếu nhân sự, thời gian hoặc xung đột lịch không?

## 10. Kiểm soát rủi ro trong quản trị thay đổi

Các kiểm soát cần được thiết kế theo từng giai đoạn. Không phải mọi thay đổi cần cùng bộ thủ tục, nhưng những thay đổi trọng yếu phải có kiểm soát đủ mạnh.

### Trước khi phê duyệt

- Có yêu cầu thay đổi với mục tiêu và lý do rõ ràng.
- Xác định phạm vi, chủ sở hữu và các bên bị ảnh hưởng.
- Đánh giá rủi ro và nghĩa vụ.
- Phân tích phụ thuộc và tác động.
- Có phương án triển khai, kiểm thử và quay lui.
- Có ước lượng nguồn lực và cửa sổ triển khai.
- Xác định tiêu chí thành công và điều kiện dừng.
- Chỉ định người có thẩm quyền phê duyệt.

### Trong thiết kế và phát triển

- Áp dụng security by design và privacy by design khi phù hợp.
- Phân tách môi trường và quyền.
- Quản lý mã nguồn, thư viện và cấu hình.
- Review thiết kế và thay đổi kiến trúc.
- Kiểm tra bảo mật và quyền riêng tư.
- Bảo vệ bí mật, khóa và thông tin xác thực.
- Quản lý dữ liệu kiểm thử.

### Trước triển khai

- Kiểm thử chức năng, tích hợp, hiệu năng và bảo mật.
- Xác minh backup hoặc phương án khôi phục.
- Xác nhận phê duyệt và điều kiện triển khai.
- Kiểm tra checklist và runbook.
- Thông báo người dùng và đội hỗ trợ.
- Xác nhận giám sát và cảnh báo đã sẵn sàng.
- Xác định người có quyền dừng hoặc rollback.

### Trong triển khai

- Thực hiện theo kế hoạch và cửa sổ đã duyệt.
- Ghi nhận người thực hiện, thời gian và bước triển khai.
- Giới hạn quyền và theo dõi hoạt động đặc quyền.
- Kiểm tra từng điểm kiểm soát hoặc checkpoint.
- Dừng khi điều kiện an toàn không còn được đáp ứng.

### Sau triển khai

- Xác minh dịch vụ và dữ liệu.
- Theo dõi log, cảnh báo và chỉ số.
- Kiểm tra quyền và cấu hình.
- Xác nhận người dùng và vận hành chấp nhận.
- Xử lý lỗi và ngoại lệ.
- Thực hiện post-implementation review.
- Cập nhật tài liệu, tài sản, rủi ro và kiểm soát.

## 11. Phân quyền và phê duyệt thay đổi

Phê duyệt cần tương xứng với mức độ rủi ro và tác động. Một thay đổi ít rủi ro, đã chuẩn hóa có thể được phê duyệt theo cơ chế ủy quyền; thay đổi ảnh hưởng dịch vụ trọng yếu hoặc nghĩa vụ cần cấp có thẩm quyền cao hơn.

### Vai trò chính

- **Change requester:** người đề xuất và nêu mục tiêu thay đổi.
- **Change owner:** người chịu trách nhiệm điều phối và kết quả thay đổi.
- **Technical owner:** người chịu trách nhiệm kỹ thuật và thiết kế.
- **Risk owner:** người chịu trách nhiệm đối với rủi ro liên quan.
- **Control owner:** người vận hành kiểm soát bị ảnh hưởng.
- **Security/privacy reviewer:** đánh giá an toàn thông tin và quyền riêng tư.
- **Service owner:** đánh giá tác động đến dịch vụ và người dùng.
- **Change authority/CAB:** cấp có thẩm quyền phê duyệt theo loại và mức rủi ro.
- **Implementer:** người thực hiện triển khai.
- **Verifier:** người xác minh kết quả sau triển khai.

### Phân tách nhiệm vụ

Người đề xuất không nên tự phê duyệt và tự xác nhận thành công đối với thay đổi có tác động cao. Với thay đổi trọng yếu, cần có rà soát độc lập về rủi ro, kiểm thử hoặc kết quả. Nếu tổ chức nhỏ không thể tách hoàn toàn vai trò, cần kiểm soát bù trừ như giám sát bổ sung, phê duyệt cấp trên và review sau triển khai.

### Change Advisory Board (CAB)

CAB là nhóm tư vấn hoặc diễn đàn xem xét thay đổi theo mô hình tổ chức. CAB có thể bao gồm đại diện vận hành, an toàn thông tin, kiến trúc, nghiệp vụ, quản lý dịch vụ và các bên liên quan. CAB không thay thế trách nhiệm phê duyệt của người có thẩm quyền được quy định.

## 12. Kế hoạch triển khai và rollback

Kế hoạch triển khai cần mô tả cách chuyển từ trạng thái hiện tại sang trạng thái mong muốn, các điều kiện kiểm soát và cách xử lý nếu kết quả không đạt.

### Kế hoạch triển khai

- Phạm vi thành phần và môi trường.
- Phiên bản, cấu hình hoặc dữ liệu sẽ thay đổi.
- Trình tự và thời lượng từng bước.
- Người thực hiện và người xác minh.
- Quyền truy cập và công cụ cần thiết.
- Cửa sổ triển khai và thông báo.
- Checkpoint và tiêu chí tiếp tục.
- Giám sát và chỉ số trong quá trình triển khai.
- Phụ thuộc và điều kiện bên ngoài.

### Kế hoạch rollback

Rollback là phương án đưa hệ thống hoặc dịch vụ về trạng thái ổn định trước đó hoặc trạng thái thay thế đã xác định. Kế hoạch cần:

- Xác định điều kiện kích hoạt.
- Xác định người có quyền quyết định rollback.
- Mô tả các bước khôi phục.
- Xác định dữ liệu nào cần phục hồi hoặc đối soát.
- Xác định thời gian và tác động dự kiến.
- Kiểm tra khả năng tương thích của dữ liệu và schema.
- Bảo đảm backup hoặc snapshot có thể sử dụng.
- Ghi nhận điểm không thể quay lui và phương án thay thế.
- Xác định cách xác minh sau rollback.

### Rollback không phải lúc nào cũng đơn giản

Một thay đổi dữ liệu hoặc schema có thể không thể đảo ngược bằng cách khôi phục phiên bản ứng dụng cũ. Giao dịch mới có thể đã phát sinh, dữ liệu đã được chuyển đổi hoặc bên ngoài đã nhận thông tin. Khi đó cần phương án forward fix, đối soát, phục hồi chọn lọc hoặc quy trình bù trừ.

### Điều kiện dừng

Trước khi triển khai cần xác định các điều kiện buộc dừng, ví dụ lỗi vượt ngưỡng, dữ liệu không đối soát, cảnh báo bảo mật nghiêm trọng, mất khả năng giám sát hoặc không thể xác minh tính toàn vẹn.

## 13. Kiểm thử thay đổi

Kiểm thử giúp giảm xác suất lỗi nhưng không loại bỏ hoàn toàn rủi ro. Phạm vi kiểm thử cần phản ánh mục tiêu, độ phức tạp, phụ thuộc và hậu quả nếu thất bại.

### Các loại kiểm thử

- Unit test và integration test.
- Kiểm thử chức năng và hồi quy.
- Kiểm thử hiệu năng và tải.
- Kiểm thử bảo mật và cấu hình.
- Kiểm thử quyền truy cập và phân tách nhiệm vụ.
- Kiểm thử chuyển đổi và đối soát dữ liệu.
- Kiểm thử backup, restore và failover.
- Kiểm thử khả năng tương thích và tích hợp.
- Kiểm thử người dùng chấp nhận (UAT).
- Kiểm thử quy trình vận hành và ứng phó.

### Kiểm thử bảo mật

Tùy thay đổi, có thể cần:

- SAST/DAST hoặc kiểm tra mã nguồn.
- Quét thành phần phụ thuộc và thư viện.
- Kiểm tra cấu hình cloud và network.
- Xác minh MFA, IAM và quyền đặc quyền.
- Kiểm tra log và cảnh báo.
- Kiểm tra secrets và quản lý khóa.
- Kiểm thử phân quyền và kiểm soát truy cập dữ liệu.

### Kiểm thử dữ liệu

Với migration hoặc thay đổi schema, cần kiểm tra:

- Tổng số bản ghi và tính đầy đủ.
- Tính nhất quán giữa nguồn và đích.
- Quan hệ khóa và ràng buộc dữ liệu.
- Giá trị biên và dữ liệu lỗi.
- Quyền truy cập sau chuyển đổi.
- Bảo toàn metadata và lịch sử cần thiết.
- Khả năng phục hồi khi chuyển đổi thất bại.

### Tiêu chí chấp nhận

Mỗi bài kiểm thử cần có kết quả mong đợi, tiêu chí pass/fail, người rà soát và bằng chứng. Lỗi nghiêm trọng không được bỏ qua chỉ vì tiến độ. Nếu cần chấp nhận ngoại lệ, phải ghi rõ rủi ro, biện pháp bù trừ, thời hạn và cấp phê duyệt.

## 14. Emergency change và quản lý sau sự kiện

Emergency change thường xuất hiện khi cần xử lý sự cố, lỗ hổng đang bị khai thác, nguy cơ mất dữ liệu hoặc gián đoạn nghiêm trọng. Mục tiêu là giảm tác động nhanh nhưng vẫn duy trì khả năng kiểm soát.

### Trước khi thực hiện

- Xác định lý do khẩn cấp và mức độ rủi ro nếu trì hoãn.
- Xác định phạm vi thay đổi tối thiểu cần thiết.
- Có phê duyệt theo cơ chế khẩn đã ủy quyền.
- Tham vấn vai trò kỹ thuật và an toàn thông tin phù hợp.
- Ghi nhận kế hoạch, rủi ro, kiểm thử tối thiểu và điều kiện dừng.
- Xác định người triển khai, người giám sát và người nhận thông tin.

### Trong khi thực hiện

- Duy trì kênh liên lạc và giám sát.
- Ghi lại các bước, thời gian và thay đổi thực tế.
- Kiểm tra kết quả theo checkpoint.
- Dừng hoặc chuyển phương án khi điều kiện không an toàn.

### Sau khi thực hiện

- Hoàn thiện hồ sơ và phê duyệt còn thiếu theo quy chế.
- Kiểm tra cấu hình và dịch vụ.
- Xác minh rủi ro đã được giảm.
- Thực hiện post-implementation review.
- Ghi nhận sai lệch, nguyên nhân và bài học.
- Cập nhật tài liệu và baseline.

### Ngăn emergency change trở thành lối tắt

Nếu một nhóm liên tục dùng emergency change cho công việc có thể lập kế hoạch, cần phân tích nguyên nhân như quản lý năng lực kém, lịch phát hành không phù hợp, thiếu quy trình chuẩn hoặc áp lực kinh doanh. Tần suất emergency change là một chỉ báo cần theo dõi.

## 15. Change risk trong môi trường Agile và DevOps

Môi trường phát hành thường xuyên không loại bỏ nhu cầu quản lý rủi ro. Thay đổi nhỏ, tự động hóa và triển khai liên tục vẫn cần kiểm soát phù hợp.

### Kiểm soát tích hợp vào pipeline

- Review mã nguồn và phê duyệt thay đổi.
- Kiểm tra tự động về chất lượng và bảo mật.
- Quét thư viện và thành phần phụ thuộc.
- Kiểm tra cấu hình và secrets.
- Kiểm thử tự động và hồi quy.
- Triển khai theo giai đoạn hoặc canary.
- Theo dõi chỉ số và cảnh báo sau phát hành.
- Có cơ chế rollback hoặc tắt tính năng.

### Feature flag và progressive delivery

Feature flag, canary hoặc blue-green deployment có thể giới hạn phạm vi ảnh hưởng và giúp quan sát kết quả trước khi mở rộng. Tuy nhiên, cần quản lý quyền bật/tắt, trạng thái cờ, dữ liệu giữa phiên bản và kế hoạch dọn dẹp sau phát hành.

### Rủi ro thay đổi đồng thời

Nhiều thay đổi nhỏ có thể tương tác và tạo tác động lớn. Tổ chức cần quản lý lịch triển khai, phụ thuộc, cửa sổ đóng băng khi cần và khả năng xác định thay đổi nào gây ra sự cố.

### Không đánh đồng tự động hóa với phê duyệt

Pipeline có thể thực hiện kiểm thử và triển khai tự động, nhưng tiêu chí rủi ro, quyền phê duyệt và điều kiện dừng vẫn cần được xác định. Tự động hóa sai quy tắc có thể nhân rộng lỗi rất nhanh.

## 16. Tích hợp change risk với các quy trình quản trị

Change risk có liên hệ với nhiều quy trình khác. Tổ chức cần tạo điểm kiểm tra để thay đổi không làm mất liên kết giữa các hoạt động.

### Quản lý tài sản và cấu hình

Cập nhật danh mục tài sản, chủ sở hữu, phiên bản, cấu hình chuẩn và quan hệ phụ thuộc sau thay đổi. Nếu không cập nhật, monitoring và ứng phó có thể dựa trên dữ liệu cũ.

### Quản lý rủi ro

Đánh giá lại rủi ro khi thay đổi ảnh hưởng nguyên nhân, khả năng, tác động hoặc hiệu quả kiểm soát. Cập nhật risk register và quyết định acceptance nếu cần.

### Quản lý tuân thủ

Xác định nghĩa vụ pháp lý, hợp đồng, giấy phép, quyền riêng tư và tiêu chuẩn bị ảnh hưởng. Thay đổi không được triển khai trước khi đáp ứng điều kiện bắt buộc hoặc có quyết định đúng thẩm quyền.

### Quản lý nhà cung cấp

Đánh giá thay đổi nhà cung cấp, nhà thầu phụ, vị trí dữ liệu, API và shared responsibility. Cập nhật điều khoản, bằng chứng và kế hoạch monitoring.

### Quản lý sự cố và tính liên tục

Đảm bảo quy trình incident response, backup, disaster recovery, RTO/RPO và liên lạc khẩn cấp phù hợp với trạng thái mới.

### Quản lý quyền riêng tư

Thay đổi mục đích xử lý, loại dữ liệu, đối tượng, luồng dữ liệu hoặc bên nhận có thể cần đánh giá tác động quyền riêng tư và cập nhật thông tin cho chủ thể dữ liệu theo nghĩa vụ áp dụng.

### Quản lý bằng chứng

Xác định log, hồ sơ kiểm thử, phê duyệt, kết quả chuyển đổi và bằng chứng vận hành cần lưu. Cập nhật thời hạn lưu giữ và nơi lưu khi kiến trúc thay đổi.

## 17. Thay đổi có ảnh hưởng đến khẩu vị và acceptance

Một thay đổi có thể làm mức rủi ro vượt khẩu vị hoặc khiến quyết định acceptance cũ không còn phù hợp.

### Khi cần đánh giá lại

- Thay đổi làm tăng phạm vi dữ liệu hoặc số người dùng.
- Kiểm soát bù trừ bị loại bỏ hoặc suy giảm.
- Phụ thuộc mới làm tăng rủi ro tập trung.
- Tác động tiềm tàng tăng do dịch vụ trở nên trọng yếu.
- Nghĩa vụ hoặc tiêu chí áp dụng thay đổi.
- Rủi ro mới không nằm trong phạm vi acceptance trước đây.

### Điều kiện phê duyệt

Hồ sơ phê duyệt cần cho thấy:

- Rủi ro trước và sau thay đổi.
- Các phương án đã xem xét.
- Kiểm soát hiện có và kiểm soát bổ sung.
- Rủi ro còn lại và lý do chấp nhận.
- Chủ sở hữu rủi ro và cấp phê duyệt.
- Điều kiện, thời hạn và trigger rà soát lại.
- Kế hoạch theo dõi sau triển khai.

Không nên coi phê duyệt thay đổi là sự chấp nhận mặc nhiên mọi rủi ro phát sinh. Nếu rủi ro còn lại vượt thẩm quyền hoặc khẩu vị, cần chuyển cấp hoặc điều chỉnh phương án.

## 18. Post-implementation review

Post-implementation review (PIR) là hoạt động rà soát sau triển khai nhằm xác định thay đổi có đạt mục tiêu, kiểm soát có hoạt động và rủi ro có nằm trong giới hạn hay không.

### Câu hỏi cần trả lời

- Thay đổi có đạt mục tiêu và phạm vi đã phê duyệt không?
- Có lỗi, sự cố, gián đoạn hoặc sai lệch nào xảy ra không?
- Dữ liệu và cấu hình có đúng, đầy đủ và toàn vẹn không?
- Các kiểm soát mới có được triển khai và vận hành không?
- Giám sát và cảnh báo có hoạt động không?
- Người dùng và vận hành có thể sử dụng trạng thái mới không?
- Tài liệu, runbook, danh mục tài sản và risk register đã cập nhật chưa?
- Rủi ro còn lại có khác với đánh giá trước triển khai không?
- Có hành động tiếp theo hoặc bài học cần áp dụng không?

### Thời điểm PIR

PIR có thể diễn ra ngay sau triển khai đối với thay đổi có rủi ro cao, sau giai đoạn ổn định hoặc theo lịch được xác định. Không nên chờ quá lâu đến khi log hoặc bằng chứng không còn sẵn.

### Kết quả PIR

- Xác nhận thay đổi thành công.
- Xác định vấn đề cần khắc phục.
- Đề xuất cập nhật kiểm soát hoặc tài liệu.
- Đánh giá lại rủi ro còn lại.
- Xác định bài học cho thay đổi tương tự.
- Đóng thay đổi khi đáp ứng tiêu chí.

## 19. Quản lý hồ sơ và bằng chứng thay đổi

Hồ sơ thay đổi phải đủ để người khác có thể hiểu vì sao thay đổi được thực hiện, ai phê duyệt, đã đánh giá gì, kết quả ra sao và trạng thái sau triển khai.

### Hồ sơ cần lưu

- Mã và mô tả thay đổi.
- Người đề xuất, change owner và chủ sở hữu dịch vụ.
- Lý do, mục tiêu và phạm vi.
- Phân loại và mức rủi ro.
- Tài sản, dữ liệu, hệ thống và phụ thuộc bị ảnh hưởng.
- Đánh giá an toàn thông tin, quyền riêng tư và tuân thủ.
- Phương án và lựa chọn được phê duyệt.
- Kết quả kiểm thử và bằng chứng rà soát.
- Kế hoạch triển khai, rollback và điều kiện dừng.
- Người phê duyệt và thời điểm phê duyệt.
- Log triển khai và kết quả xác minh.
- Sự cố, ngoại lệ và quyết định phát sinh.
- Kết quả PIR và hành động còn mở.

### Chất lượng bằng chứng

Bằng chứng cần có nguồn, thời điểm, phạm vi, người tạo và khả năng truy vết. Ảnh chụp màn hình đơn lẻ có thể không chứng minh toàn bộ quá trình hoặc kỳ thời gian. Với thay đổi trọng yếu, cần giữ log hệ thống, ticket, kết quả kiểm thử và phê duyệt có liên kết.

### Bảo vệ hồ sơ

Hồ sơ thay đổi có thể chứa thông tin cấu hình, lỗ hổng, sơ đồ kiến trúc, dữ liệu khách hàng hoặc bí mật kỹ thuật. Cần giới hạn quyền truy cập, bảo vệ tính toàn vẹn và lưu giữ theo chính sách evidence retention.

## 20. Chỉ số và giám sát change risk

Chỉ số giúp theo dõi chất lượng quản trị thay đổi, nhưng cần kết hợp số liệu tiến độ với chất lượng và kết quả rủi ro.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ thay đổi có đánh giá rủi ro | Mức độ bao phủ đánh giá | Cần kiểm tra chất lượng đánh giá |
| Tỷ lệ thay đổi có phê duyệt đúng thẩm quyền | Kỷ luật quản trị | Đối chiếu vai trò và thời điểm |
| Tỷ lệ thay đổi có kiểm thử đạt | Chất lượng kiểm thử | Không chỉ đếm trạng thái pass |
| Tỷ lệ thay đổi thất bại | Mức độ đạt kết quả | Định nghĩa thất bại nhất quán |
| Số sự cố liên quan thay đổi | Tác động đến vận hành | Phân tích mức nghiêm trọng và nguyên nhân |
| Tỷ lệ emergency change | Mức sử dụng quy trình khẩn | Theo dõi xu hướng và nguyên nhân |
| Tỷ lệ rollback | Mức thay đổi cần quay lui | Không tự động xem mọi rollback là thất bại |
| Tỷ lệ thay đổi có PIR đúng hạn | Mức rà soát sau triển khai | Ưu tiên thay đổi rủi ro cao |
| Số phát hiện bảo mật còn mở sau triển khai | Mức tồn đọng rủi ro | Theo dõi thời hạn và biện pháp bù trừ |
| Tỷ lệ cập nhật tài liệu/tài sản | Chất lượng bàn giao | Xác minh dữ liệu thực tế |
| Số thay đổi không có hồ sơ | Mức thay đổi ngoài quy trình | Cần điều tra nguyên nhân và phạm vi |
| Tỷ lệ hành động khắc phục hoàn thành | Hiệu quả xử lý vấn đề | Cần xác minh kết quả |

### Leading và lagging indicators

Leading indicators giúp nhận diện vấn đề trước khi hậu quả xảy ra, như tỷ lệ thay đổi thiếu đánh giá rủi ro hoặc số phụ thuộc chưa được xác minh. Lagging indicators phản ánh kết quả đã xảy ra, như số sự cố, rollback hoặc vi phạm nghĩa vụ do thay đổi.

Không nên tối ưu một chỉ số đơn lẻ. Ví dụ, giảm tỷ lệ rollback bằng cách không cho phép rollback có thể làm tăng tác động khi triển khai thất bại.

## 21. Quy trình quản lý change risk

Một quy trình tham khảo có thể triển khai qua mười hai bước.

### Bước 1: Ghi nhận yêu cầu

Tạo mã thay đổi, nêu lý do, mục tiêu, phạm vi, người đề xuất và thời điểm mong muốn.

### Bước 2: Phân loại thay đổi

Xác định standard, normal hay emergency; mức trọng yếu; hệ thống và dịch vụ liên quan.

### Bước 3: Phân tích tác động

Xác định tài sản, dữ liệu, người dùng, nhà cung cấp, quy trình, nghĩa vụ và phụ thuộc bị ảnh hưởng.

### Bước 4: Nhận diện và đánh giá rủi ro

Mô tả kịch bản, khả năng, tác động, kiểm soát hiện có và rủi ro còn lại.

### Bước 5: Xác định phương án xử lý

Lựa chọn kiểm soát, kiểm thử, triển khai theo giai đoạn, rollback, giám sát và biện pháp bù trừ.

### Bước 6: Rà soát chuyên môn

Lấy ý kiến an toàn thông tin, quyền riêng tư, pháp chế, tuân thủ, kiến trúc và vận hành theo phạm vi.

### Bước 7: Phê duyệt

Trình người hoặc hội đồng có thẩm quyền; ghi nhận điều kiện, ngoại lệ và thời hạn.

### Bước 8: Chuẩn bị triển khai

Hoàn thiện kế hoạch, lịch, nhân sự, quyền, backup, truyền thông và điều kiện dừng.

### Bước 9: Kiểm thử

Thực hiện kiểm thử phù hợp, xác minh kết quả và xử lý lỗi trước khi go-live.

### Bước 10: Triển khai và giám sát

Thực hiện theo kế hoạch, ghi nhận hoạt động, theo dõi chỉ số và kích hoạt rollback nếu cần.

### Bước 11: Rà soát sau triển khai

Xác minh mục tiêu, kiểm soát, dữ liệu, tài liệu, rủi ro và hành động còn mở.

### Bước 12: Đóng và cải tiến

Đóng thay đổi khi đáp ứng tiêu chí, cập nhật hồ sơ và ghi nhận bài học.

### Luồng quản lý

~~~text
Yêu cầu thay đổi
       |
       v
Phân loại và xác định phạm vi
       |
       v
Phân tích tác động và đánh giá rủi ro
       |
       v
Chọn biện pháp, kiểm thử và rollback
       |
       v
Rà soát và phê duyệt
       |
       v
Chuẩn bị và triển khai
       |
       v
Giám sát / dừng / rollback nếu cần
       |
       v
PIR, cập nhật hồ sơ và đóng
~~~

## 22. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Change requester | Nêu nhu cầu, lý do và kết quả mong muốn |
| Change owner | Điều phối hồ sơ, đánh giá, lịch, triển khai và đóng thay đổi |
| Service owner | Đánh giá tác động đến dịch vụ và người dùng |
| Risk owner | Đánh giá và chịu trách nhiệm về rủi ro còn lại |
| Control owner | Xác định kiểm soát bị ảnh hưởng và bằng chứng |
| CISO/ATTT | Rà soát rủi ro bảo mật, kiến trúc và kiểm soát kỹ thuật |
| Privacy/legal/compliance | Đánh giá nghĩa vụ và tác động dữ liệu/quy định |
| Technical owner/architect | Đánh giá thiết kế, phụ thuộc và phương án kỹ thuật |
| Change authority/CAB | Phê duyệt hoặc tư vấn theo thẩm quyền |
| Implementer | Thực hiện thay đổi theo kế hoạch |
| Verifier | Xác minh kết quả, kiểm soát và điều kiện đóng |
| Internal audit | Đánh giá độc lập cơ chế quản trị thay đổi |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Change owner | Service/technical owner | ATTT/tuân thủ | Risk owner | Change authority |
|---|---|---|---|---|---|
| Ghi nhận và phân loại | R | C | C | C | I |
| Phân tích tác động | R | R | C | A/C | I |
| Đánh giá rủi ro | C | C | R/C | A | I |
| Xác định kiểm thử và rollback | R | A/R | C | C | I |
| Phê duyệt thay đổi | C | C | C | C | A |
| Triển khai | A/C | R | I/C | I | I |
| Xác minh sau triển khai | R | R | C | C | I |
| Đóng thay đổi | R | C | C | A/C | I |

RACI cần được điều chỉnh theo quy mô và cơ cấu tổ chức. Với thay đổi có rủi ro cao, cần tránh để người triển khai tự phê duyệt và tự xác minh toàn bộ kết quả.

## 23. Ví dụ thực tế: thay đổi quy tắc firewall

### Bối cảnh

Đội vận hành cần mở luồng kết nối mới giữa ứng dụng thanh toán và dịch vụ đối soát. Thay đổi có thể cải thiện hoạt động nhưng cũng tạo nguy cơ mở rộng bề mặt tấn công.

### Nhận diện rủi ro

- Mở sai địa chỉ nguồn hoặc đích.
- Dùng cổng rộng hơn yêu cầu.
- Quy tắc tồn tại lâu hơn thời hạn cần thiết.
- Không ghi log hoặc không giám sát lưu lượng.
- Tác động đến dịch vụ khác dùng chung thiết bị.
- Không có phương án khôi phục nếu thay đổi gây gián đoạn.

### Kiểm soát

- Xác minh chủ sở hữu ứng dụng và mục đích luồng.
- Áp dụng nguyên tắc quyền tối thiểu cho địa chỉ, cổng và giao thức.
- Phê duyệt độc lập theo quy trình.
- Kiểm thử trong môi trường phù hợp.
- Ghi log thay đổi và xác minh cấu hình sau triển khai.
- Đặt thời hạn rà soát hoặc tự hết hiệu lực nếu là quy tắc tạm thời.
- Có kế hoạch rollback và người có quyền dừng.

### Fieldwork và bằng chứng

Hồ sơ gồm ticket, sơ đồ luồng, đánh giá rủi ro, phê duyệt, kết quả kiểm thử, cấu hình trước/sau, log triển khai và kết quả xác minh. Sau triển khai, đội giám sát kiểm tra lưu lượng và cảnh báo.

### PIR

Rà soát sau triển khai xác nhận luồng hoạt động đúng, không mở rộng ngoài phạm vi và có chủ sở hữu. Nếu quy tắc tạm thời, cần xác minh việc thu hồi đúng hạn.

## 24. Ví dụ thực tế: migration dữ liệu sang cloud

### Bối cảnh

Một tổ chức chuyển dữ liệu khách hàng và hồ sơ giao dịch từ hệ thống tại chỗ sang nền tảng cloud. Thay đổi ảnh hưởng đến dữ liệu, kiến trúc, nhà cung cấp, quyền truy cập và kế hoạch khôi phục.

### Rủi ro chính

- Dữ liệu bị thiếu, nhân đôi hoặc sai định dạng.
- Dữ liệu được lưu ở vị trí không phù hợp với nghĩa vụ.
- Quyền truy cập cloud quá rộng.
- Khóa mã hóa hoặc secrets bị lộ.
- Log không bao phủ hoạt động chuyển đổi.
- Ứng dụng cũ và mới không nhất quán.
- Backup hoặc rollback không thể khôi phục trạng thái dữ liệu.
- Nhà cung cấp hoặc nhà thầu phụ không được đánh giá đầy đủ.
- Người dùng và đội vận hành chưa được đào tạo.

### Kiểm soát và kiểm thử

- Kiểm kê và phân loại dữ liệu.
- Xác minh luồng dữ liệu và vị trí lưu.
- Đánh giá nhà cung cấp và shared responsibility.
- Kiểm thử migration trên bản sao dữ liệu phù hợp.
- Đối soát số lượng, tổng kiểm tra và tính nhất quán.
- Kiểm tra IAM, MFA, mã hóa, log và cảnh báo.
- Kiểm thử backup, restore và kế hoạch chuyển đổi ngược.
- Có phê duyệt go/no-go theo tiêu chí.

### Điều kiện go/no-go

Chỉ triển khai khi dữ liệu kiểm thử đạt tiêu chí, quyền truy cập được xác minh, log hoạt động, backup có thể phục hồi, các nghĩa vụ đã được đánh giá và người có thẩm quyền phê duyệt rủi ro còn lại.

### Sau triển khai

Theo dõi hiệu năng, lỗi, cảnh báo, độ đầy đủ dữ liệu và phản hồi người dùng. Thực hiện PIR, cập nhật sơ đồ kiến trúc, danh mục tài sản, risk register và kế hoạch monitoring nhà cung cấp.

## 25. Quản lý thay đổi không được phê duyệt hoặc phát hiện ngoài quy trình

Thay đổi ngoài quy trình (unauthorized change) có thể xuất hiện do thao tác khẩn, lỗi quy trình, quyền quá rộng hoặc cố ý né kiểm soát.

### Dấu hiệu

- Cấu hình thay đổi nhưng không có ticket.
- Tài khoản đặc quyền thực hiện thao tác ngoài cửa sổ.
- Phiên bản production không khớp hồ sơ phát hành.
- Quy tắc firewall hoặc IAM không có chủ sở hữu.
- Hệ thống bị thay đổi bởi tài khoản nhà cung cấp chưa được phê duyệt.
- Log cho thấy thay đổi nhưng không có hồ sơ tương ứng.

### Xử lý

1. Xác minh thay đổi, thời điểm, người thực hiện và phạm vi.
2. Đánh giá tác động đến dịch vụ, dữ liệu và kiểm soát.
3. Bảo toàn log và bằng chứng.
4. Hạn chế hoặc cô lập rủi ro khi cần.
5. Chuyển cấp cho chủ sở hữu và chức năng liên quan.
6. Xác định có cần rollback hoặc forward fix.
7. Điều tra nguyên nhân và trách nhiệm.
8. Cập nhật hồ sơ, đánh giá rủi ro và hành động khắc phục.

Không nên tự động rollback mọi thay đổi ngoài quy trình; rollback sai có thể làm tăng tác động. Quyết định cần dựa trên trạng thái kỹ thuật, mức rủi ro và thẩm quyền.

## 26. Các yếu tố làm tăng rủi ro thay đổi

Một số yếu tố có thể làm tăng khả năng hoặc tác động:

- Thay đổi lớn, phức tạp hoặc chưa từng thực hiện.
- Phụ thuộc nhiều hệ thống hoặc nhà cung cấp.
- Không có môi trường kiểm thử tương đương.
- Dữ liệu nhạy cảm hoặc dịch vụ trọng yếu.
- Cửa sổ triển khai ngắn hoặc thời điểm tải cao.
- Thay đổi đồng thời với nhiều hệ thống.
- Thiếu tài liệu, chuyên gia hoặc người xác minh.
- Quyền triển khai tập trung vào một cá nhân.
- Kiểm thử không đầy đủ hoặc có lỗi chưa xử lý.
- Không có rollback hoặc backup đã kiểm thử.
- Chuyển đổi dữ liệu một chiều.
- Nghĩa vụ thông báo hoặc phê duyệt phức tạp.
- Nhà cung cấp không minh bạch hoặc bằng chứng thiếu tin cậy.
- Lịch sử thay đổi thất bại hoặc sự cố lặp lại.

Các yếu tố này có thể dùng làm tiêu chí phân tầng và quyết định mức rà soát.

## 27. Quản lý thay đổi theo danh mục và phụ thuộc

Từng thay đổi có thể được đánh giá riêng nhưng nhiều thay đổi cùng thời điểm có thể tạo rủi ro tổng hợp.

### Theo dõi thay đổi đồng thời

- Lập lịch các thay đổi ảnh hưởng cùng dịch vụ hoặc nền tảng.
- Xác định phụ thuộc và thứ tự triển khai.
- Kiểm tra xung đột cấu hình và tài nguyên.
- Tránh nhiều thay đổi rủi ro cao cùng tác động vào một điểm lỗi.
- Có người điều phối và cửa sổ tích hợp.

### Tác động dây chuyền

Ví dụ, thay đổi IAM làm gián đoạn xác thực, khiến đội vận hành không truy cập được hệ thống giám sát; đồng thời thay đổi mạng làm gián đoạn kênh quản trị. Hai thay đổi riêng lẻ có thể được đánh giá thấp nhưng khi kết hợp sẽ cản trở khả năng ứng phó.

### Quản trị ở cấp danh mục

Với chương trình lớn, cần tổng hợp thay đổi theo dịch vụ, tài sản, nhà cung cấp, lịch triển khai và mức rủi ro. Các thay đổi có chung nguyên nhân hoặc phụ thuộc cần được đánh giá cùng nhau.

## 28. Giới hạn và sai lầm thường gặp

- **Coi mọi thay đổi như nhau:** không điều chỉnh mức kiểm soát theo rủi ro.
- **Chỉ đánh giá trước phê duyệt:** bỏ qua thay đổi trong quá trình triển khai và vận hành.
- **Chỉ xem tác động kỹ thuật:** bỏ qua dữ liệu, quyền riêng tư, hợp đồng và con người.
- **Mô tả rủi ro chung chung:** không xác định nguyên nhân, sự kiện và hậu quả.
- **Phê duyệt dựa trên tiến độ:** chấp nhận rủi ro mà không có bằng chứng.
- **Thiếu phân tách nhiệm vụ:** người triển khai tự phê duyệt và xác minh.
- **Kiểm thử không đại diện:** môi trường hoặc dữ liệu khác biệt đáng kể.
- **Rollback chỉ tồn tại trên giấy:** chưa kiểm thử hoặc không tương thích dữ liệu.
- **Lạm dụng emergency change:** quy trình khẩn trở thành cách làm thông thường.
- **Không quản lý thay đổi đồng thời:** bỏ qua phụ thuộc và tác động tổng hợp.
- **Không cập nhật hồ sơ:** danh mục tài sản, cấu hình và risk register lỗi thời.
- **Đóng thay đổi ngay sau go-live:** không theo dõi giai đoạn ổn định.
- **Chỉ đo tỷ lệ thành công:** bỏ qua sự cố nhỏ, ngoại lệ và vấn đề lặp lại.
- **Không quản lý thay đổi ngoài quy trình:** không phát hiện thao tác trái phép.
- **Không xác minh khắc phục:** đóng phát hiện dựa trên lời xác nhận.

## 29. Danh sách kiểm tra change risk

Trước khi phê duyệt hoặc triển khai thay đổi, có thể xác nhận:

- Mục tiêu, lý do và phạm vi thay đổi rõ ràng.
- Loại thay đổi và mức trọng yếu được xác định.
- Tài sản, dịch vụ, dữ liệu và phụ thuộc được nhận diện.
- Rủi ro bảo mật, quyền riêng tư, tuân thủ và vận hành được đánh giá.
- Chủ sở hữu rủi ro và kiểm soát được xác định.
- Phương án xử lý và rủi ro còn lại được ghi nhận.
- Kiểm thử có tiêu chí và bằng chứng.
- Quyền triển khai và phê duyệt được phân tách phù hợp.
- Kế hoạch triển khai, rollback và điều kiện dừng được chuẩn bị.
- Backup và khả năng khôi phục được xác minh.
- Người dùng, vận hành và nhà cung cấp được thông báo khi cần.
- Giám sát và cảnh báo sau triển khai sẵn sàng.
- Người có thẩm quyền đã phê duyệt.
- Kết quả được xác minh sau triển khai.
- PIR và hành động còn mở được theo dõi.
- Tài liệu, tài sản, cấu hình và risk register được cập nhật.

## 30. Kết luận

Change risk là rủi ro phát sinh khi tổ chức thay đổi công nghệ, dữ liệu, quy trình, nhân sự, nhà cung cấp hoặc mô hình vận hành. Rủi ro có thể xuất hiện ở khâu thiết kế, phê duyệt, kiểm thử, triển khai và vận hành sau thay đổi. Vì vậy, quản trị thay đổi cần kết hợp với đánh giá rủi ro, an toàn thông tin, quyền riêng tư, tuân thủ và tính liên tục.

Một quy trình hiệu quả xác định rõ phạm vi và loại thay đổi, đánh giá khả năng và tác động, chọn kiểm soát, phân quyền phê duyệt, kiểm thử, lập kế hoạch rollback, giám sát triển khai và thực hiện rà soát sau thay đổi. Hồ sơ phải cho thấy lý do, quyết định, bằng chứng và rủi ro còn lại. Khi change risk được quản lý xuyên suốt vòng đời và tổng hợp theo phụ thuộc, tổ chức có thể thực hiện thay đổi có kiểm soát, duy trì khả năng phục hồi và bảo vệ các mục tiêu quản trị rủi ro an toàn thông tin.
