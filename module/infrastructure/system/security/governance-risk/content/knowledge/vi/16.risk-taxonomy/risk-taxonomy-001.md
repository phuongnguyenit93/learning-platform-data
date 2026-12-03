# Risk taxonomy

Trong quản trị rủi ro an toàn thông tin, tổ chức thường ghi nhận nhiều rủi ro với cách diễn đạt khác nhau. Một nhóm gọi sự cố lộ dữ liệu là rủi ro bảo mật, nhóm khác xếp nó vào rủi ro vận hành, còn bộ phận pháp chế có thể xem đây là rủi ro quyền riêng tư hoặc tuân thủ. Nếu không có cách phân loại thống nhất, tổ chức khó tổng hợp mức phơi nhiễm, so sánh giữa các đơn vị, nhận biết xu hướng và giao trách nhiệm xử lý.

Risk taxonomy là hệ thống phân loại rủi ro có cấu trúc, dùng chung trong tổ chức. Taxonomy cung cấp các nhóm và tiêu chí để mô tả rủi ro nhất quán, đồng thời cho phép xem một rủi ro từ nhiều chiều như nguồn phát sinh, sự kiện, tài sản, mục tiêu bị ảnh hưởng và loại tác động. Một taxonomy tốt giúp người lập hồ sơ chọn đúng nhóm, người quản lý hiểu phạm vi trách nhiệm và lãnh đạo có thể tổng hợp thông tin để ra quyết định.

Bài học này trình bày mục đích, nguyên tắc thiết kế, các nhóm rủi ro thường gặp trong an toàn thông tin, cách phân biệt các chiều phân loại, quy trình gán nhóm và cách duy trì taxonomy. Taxonomy cần phù hợp với bối cảnh, mục tiêu và khẩu vị rủi ro của tổ chức; danh mục trong bài là cấu trúc tham khảo để điều chỉnh, không phải danh sách bắt buộc giống nhau cho mọi doanh nghiệp.

## 1. Risk taxonomy là gì?

Risk taxonomy là một hệ thống phân loại có thứ bậc hoặc có cấu trúc, mô tả những loại rủi ro mà tổ chức muốn nhận diện, đánh giá, theo dõi và báo cáo. Mỗi nhóm có tên, định nghĩa, phạm vi bao gồm, phạm vi loại trừ và quy tắc gán nhãn. Nhóm lớn có thể chia thành nhóm nhỏ hơn để người dùng phân loại chi tiết mà vẫn tổng hợp được ở cấp cao.

Ví dụ, nhóm “Rủi ro công nghệ và hệ thống” có thể gồm các nhóm con như:

- Sự cố hạ tầng và nền tảng.
- Lỗi phần mềm và cấu hình.
- Quản lý thay đổi và phát hành.
- Năng lực, dung lượng và hiệu năng.
- Sao lưu, khôi phục và khả năng phục hồi kỹ thuật.

Khi nhiều hồ sơ được phân loại theo cùng một taxonomy, tổ chức có thể trả lời những câu hỏi như: nhóm rủi ro nào đang tăng; đơn vị nào chịu nhiều rủi ro về bên thứ ba; các rủi ro ảnh hưởng tính sẵn sàng tập trung ở dịch vụ nào; biện pháp kiểm soát nào đang được dùng để giảm một nhóm rủi ro; và nhóm nào cần được xem xét trong kỳ rà soát tiếp theo.

Taxonomy là công cụ tổ chức tri thức và dữ liệu rủi ro. Nó không tự xác định mức độ nghiêm trọng, không thay thế đánh giá khả năng xảy ra và tác động, cũng không tự quyết định phương án xử lý. Hai rủi ro cùng thuộc một nhóm có thể có mức độ, chủ sở hữu, nguyên nhân và biện pháp xử lý hoàn toàn khác nhau.

## 2. Vì sao tổ chức cần taxonomy thống nhất?

**Tạo ngôn ngữ chung.** Các đơn vị có thể dùng thuật ngữ khác nhau để mô tả cùng một tình huống. Định nghĩa và quy tắc phân loại giúp hạn chế cách hiểu tùy tiện, đặc biệt khi nhiều nhóm cùng cập nhật sổ đăng ký rủi ro.

**Tổng hợp và so sánh.** Lãnh đạo có thể xem mức phơi nhiễm theo nhóm, đơn vị, dịch vụ hoặc kỳ báo cáo. Các số liệu chỉ có ý nghĩa khi các hồ sơ được phân loại trên cơ sở nhất quán.

**Làm rõ trách nhiệm.** Một số nhóm rủi ro thường gắn với các chức năng chuyên môn hoặc chủ sở hữu mục tiêu cụ thể. Taxonomy hỗ trợ xác định đầu mối phối hợp, nhưng việc giao một người chịu trách nhiệm cho từng rủi ro vẫn phải được ghi riêng.

**Hỗ trợ ưu tiên nguồn lực.** Khi thấy rủi ro về quản lý danh tính, nhà cung cấp hoặc khôi phục dịch vụ tập trung ở nhiều đơn vị, tổ chức có thể cân nhắc chương trình kiểm soát chung, đầu tư hoặc thay đổi quy trình.

**Nhận biết xu hướng và rủi ro tập trung.** Taxonomy cho phép theo dõi các nhóm có số lượng sự cố, mức tác động hoặc rủi ro còn lại tăng lên. Nó cũng hỗ trợ phát hiện một nguyên nhân chung đang ảnh hưởng nhiều dịch vụ.

**Cải thiện báo cáo và kiểm toán.** Định nghĩa, mã nhóm và lịch sử thay đổi giúp truy vết cách rủi ro được phân loại, tổng hợp và báo cáo. Người rà soát có thể kiểm tra một hồ sơ đã được gán nhóm theo quy tắc nào.

## 3. Nguyên tắc thiết kế taxonomy

Một taxonomy hữu ích cần tuân thủ các nguyên tắc sau:

1. **Phù hợp mục tiêu và bối cảnh:** Nhóm rủi ro phải phản ánh các mục tiêu, tài sản, quy trình, nghĩa vụ và mô hình hoạt động của tổ chức. Doanh nghiệp cung cấp dịch vụ số có thể cần phân loại rõ rủi ro dữ liệu, nền tảng, danh tính, nhà cung cấp và tính liên tục.
2. **Có định nghĩa rõ ràng:** Mỗi nhóm cần giải thích nội dung thuộc nhóm, trường hợp không thuộc nhóm và ví dụ điển hình. Tên nhóm ngắn gọn nhưng không được mơ hồ.
3. **Có cấu trúc nhất quán:** Cùng một cấp phân loại nên dựa trên cùng một logic. Không nên đặt nhóm theo nguồn phát sinh ở nhánh này, theo tác động ở nhánh khác rồi coi tất cả là các lựa chọn ngang hàng.
4. **Hạn chế trùng lặp:** Các nhóm cùng cấp nên có ranh giới đủ rõ để người dùng chọn được nhóm chính. Nếu một rủi ro liên quan nhiều nhóm, dùng nhãn phụ hoặc chiều phân loại bổ sung thay vì tạo các bản ghi trùng lặp.
5. **Đủ chi tiết nhưng dễ dùng:** Nhóm quá rộng làm mất thông tin; nhóm quá nhỏ làm người lập hồ sơ khó chọn và khiến dữ liệu bị phân tán. Chỉ tạo nhóm con khi có nhu cầu quản trị, báo cáo hoặc giao trách nhiệm cụ thể.
6. **Ổn định và có thể mở rộng:** Taxonomy không nên thay đổi theo từng sự cố nhỏ. Tuy nhiên, nó phải có quy trình cập nhật khi mô hình kinh doanh, công nghệ, nghĩa vụ hoặc bối cảnh rủi ro thay đổi.
7. **Truy vết được:** Mỗi nhóm cần mã ổn định, tên, định nghĩa, nhóm cha (nếu có), người quản lý taxonomy và thời điểm hiệu lực. Khi đổi tên hoặc gộp nhóm, cần lưu lịch sử để báo cáo quá khứ không bị diễn giải sai.
8. **Gắn với quyết định:** Mỗi nhóm nên có mục đích sử dụng rõ ràng như tổng hợp báo cáo, phân công đầu mối, theo dõi chỉ số hoặc phân tích xu hướng. Không nên tạo nhóm chỉ để làm danh sách dài hơn.

Taxonomy có thể có nhiều tầng. Ví dụ, cấp 1 là “Rủi ro công nghệ”, cấp 2 là “Quản lý thay đổi”, cấp 3 là “Thay đổi cấu hình không được kiểm thử”. Tổ chức nên giới hạn số tầng vừa đủ cho quy mô và năng lực phân loại của người dùng.

## 4. Các nhóm rủi ro thường gặp trong an toàn thông tin

Danh mục dưới đây là một cấu trúc tham khảo cho quản trị rủi ro an toàn thông tin. Tổ chức có thể đổi tên, gộp hoặc tách nhóm để phù hợp với hoạt động của mình. Các nhóm không phải lúc nào cũng loại trừ nhau vì một rủi ro có thể có nhiều nguyên nhân hoặc tác động.

### 4.1. Rủi ro quản trị, chiến lược và mô hình điều hành

Nhóm này liên quan đến định hướng, chính sách, khẩu vị rủi ro, phân quyền và khả năng giám sát của lãnh đạo. Ví dụ:

- Chiến lược an toàn thông tin không theo kịp mục tiêu kinh doanh hoặc thay đổi công nghệ.
- Trách nhiệm giữa đơn vị nghiệp vụ, CNTT, an toàn thông tin và nhà cung cấp không rõ ràng.
- Khẩu vị rủi ro chưa được cụ thể hóa thành giới hạn và ngưỡng hành động.
- Quyết định chấp nhận rủi ro không đúng thẩm quyền hoặc thiếu bằng chứng.
- Chương trình quản trị rủi ro không bao phủ các dịch vụ hoặc tài sản trọng yếu.

Nhóm này thường liên quan đến hội đồng quản trị, ban điều hành, lãnh đạo đơn vị, bộ phận quản trị rủi ro và chức năng an toàn thông tin.

### 4.2. Rủi ro tài sản thông tin và dữ liệu

Nhóm này tập trung vào việc nhận diện, sở hữu, phân loại, sử dụng, lưu trữ, chia sẻ, lưu giữ và hủy bỏ thông tin. Ví dụ:

- Không biết dữ liệu nhạy cảm đang được lưu ở đâu hoặc được sao chép đến hệ thống nào.
- Phân loại dữ liệu sai dẫn đến áp dụng biện pháp bảo vệ không phù hợp.
- Dữ liệu bị sửa đổi, mất mát hoặc tiết lộ trái phép.
- Dữ liệu lưu lâu hơn nhu cầu hoặc bị hủy không an toàn.
- Dữ liệu giữa các hệ thống không đồng nhất, ảnh hưởng tính toàn vẹn của quyết định.

Khi phân loại nhóm này, cần ghi rõ loại dữ liệu và giai đoạn vòng đời liên quan. Không phải mọi lỗi dữ liệu đều là sự cố bảo mật; một sai lệch chất lượng dữ liệu có thể thuộc nhóm này nếu nó tạo rủi ro đối với mục tiêu hoặc nghĩa vụ.

### 4.3. Rủi ro danh tính, xác thực và kiểm soát truy cập

Nhóm này liên quan đến việc xác định người dùng, xác thực danh tính, cấp quyền, sử dụng quyền và thu hồi quyền. Ví dụ:

- Tài khoản đặc quyền bị lạm dụng hoặc bị chiếm đoạt.
- Xác thực đa yếu tố không được áp dụng cho tài khoản có rủi ro cao.
- Quyền truy cập vượt quá nhiệm vụ hoặc không được rà soát định kỳ.
- Tài khoản của nhân viên nghỉ việc vẫn còn hoạt động.
- Danh tính máy, khóa API hoặc thông tin xác thực của dịch vụ bị lộ.

Nhóm này thường được theo dõi bằng các chỉ số như số tài khoản đặc quyền chưa rà soát, số quyền truy cập quá hạn, thời gian thu hồi quyền và tỷ lệ hệ thống trọng yếu áp dụng cơ chế xác thực phù hợp.

### 4.4. Rủi ro an ninh mạng và mối đe dọa bên ngoài

Nhóm này tập trung vào hành vi hoặc sự kiện từ môi trường bên ngoài có thể ảnh hưởng đến hệ thống, dữ liệu và dịch vụ. Ví dụ:

- Lừa đảo qua thư điện tử hoặc tin nhắn nhằm lấy thông tin xác thực.
- Mã độc, ransomware hoặc hành vi khai thác lỗ hổng.
- Tấn công từ chối dịch vụ làm gián đoạn dịch vụ trực tuyến.
- Xâm nhập qua giao diện công khai, thiết bị biên hoặc cấu hình sai.
- Chiến dịch tấn công có chủ đích nhằm vào nhân sự hoặc nhà cung cấp.

Không nên gộp mọi rủi ro an toàn thông tin vào nhóm “an ninh mạng”. Một sự cố do nhân viên vô tình gửi nhầm dữ liệu có thể thuộc nhóm con người hoặc dữ liệu; nếu sự kiện đó có yếu tố tấn công mạng, có thể gắn thêm nhãn mối đe dọa bên ngoài.

### 4.5. Rủi ro công nghệ, hệ thống và cấu hình

Nhóm này bao gồm điểm yếu hoặc sự cố của phần cứng, phần mềm, hạ tầng, nền tảng, kiến trúc và cấu hình kỹ thuật. Ví dụ:

- Lỗi phần mềm hoặc thư viện dễ bị khai thác.
- Hệ điều hành hoặc thiết bị mạng không được vá đúng hạn.
- Cấu hình lưu trữ, mạng hoặc dịch vụ đám mây không an toàn.
- Năng lực xử lý hoặc dung lượng không đáp ứng tải.
- Thay đổi hệ thống gây lỗi tương thích hoặc làm gián đoạn dịch vụ.

Phân biệt rủi ro công nghệ với rủi ro vận hành: lỗi kỹ thuật là nguyên nhân hoặc sự kiện kỹ thuật; việc quy trình thay đổi không có phê duyệt có thể là nguyên nhân thuộc quản lý quy trình. Một hồ sơ có thể ghi một nhóm chính và các nhãn phụ để thể hiện mối liên hệ.

### 4.6. Rủi ro vận hành và quy trình

Nhóm này phát sinh từ thiết kế, thực hiện, bàn giao hoặc giám sát các quy trình hằng ngày. Ví dụ:

- Quy trình cấp quyền, sao lưu hoặc xử lý sự cố không được thực hiện nhất quán.
- Công việc phụ thuộc vào thao tác thủ công, dễ bỏ sót hoặc nhập sai.
- Phân tách nhiệm vụ không đầy đủ.
- Quy trình thay đổi thiếu đánh giá tác động và bước khôi phục.
- Hoạt động giám sát không phát hiện kịp thời sai lệch.

Nhóm vận hành thường giao thoa với công nghệ, con người và bên thứ ba. Nên xác định nguyên nhân chính theo hồ sơ và dùng nhãn phụ để thể hiện các khía cạnh còn lại.

### 4.7. Rủi ro con người và văn hóa an toàn

Nhóm này liên quan đến năng lực, hành vi, nhận thức, sự sẵn sàng và tính liêm chính của nhân sự. Ví dụ:

- Nhân viên thiếu kỹ năng nhận biết lừa đảo hoặc xử lý dữ liệu nhạy cảm.
- Sai sót thao tác gây thay đổi hoặc tiết lộ thông tin.
- Lạm dụng quyền truy cập có chủ đích.
- Thiếu nhân sự có năng lực cho các vai trò quan trọng.
- Văn hóa báo cáo sự cố yếu khiến dấu hiệu cảnh báo bị che giấu hoặc xử lý muộn.

Khi đánh giá nhóm này, cần phân biệt lỗi vô ý, thiếu năng lực, quy trình gây nhầm lẫn và hành vi cố ý. Biện pháp xử lý phù hợp có thể khác nhau, từ cải thiện thiết kế quy trình và đào tạo đến tăng giám sát hoặc xử lý vi phạm.

### 4.8. Rủi ro bên thứ ba và chuỗi cung ứng

Nhóm này liên quan đến nhà cung cấp, đối tác, đơn vị gia công, nền tảng đám mây và các mắt xích trong chuỗi cung ứng. Ví dụ:

- Nhà cung cấp không đáp ứng yêu cầu bảo vệ dữ liệu trong hợp đồng.
- Dịch vụ phụ thuộc vào một nhà cung cấp duy nhất hoặc một khu vực hạ tầng.
- Nhà cung cấp bị xâm nhập và trở thành đường dẫn vào hệ thống của tổ chức.
- Không có quyền kiểm tra hoặc bằng chứng về kiểm soát của nhà cung cấp.
- Việc chấm dứt hợp đồng không bảo đảm thu hồi tài khoản và hủy dữ liệu.

Đánh giá bên thứ ba cần xét mức độ quan trọng của dịch vụ, loại dữ liệu được xử lý, quyền truy cập, phụ thuộc kỹ thuật, khả năng thay thế và phương án thoát khỏi dịch vụ.

### 4.9. Rủi ro quyền riêng tư và bảo vệ dữ liệu cá nhân

Nhóm này tập trung vào cách tổ chức thu thập, sử dụng, chia sẻ, lưu giữ và xử lý dữ liệu cá nhân. Ví dụ:

- Thu thập dữ liệu vượt quá mục đích đã xác định.
- Chia sẻ dữ liệu cho bên nhận không phù hợp hoặc thiếu căn cứ cần thiết.
- Không đáp ứng yêu cầu của chủ thể dữ liệu.
- Dữ liệu cá nhân bị truy cập hoặc tiết lộ trái phép.
- Không xác định được nơi lưu trữ, thời hạn lưu giữ hoặc luồng chuyển dữ liệu.

Rủi ro quyền riêng tư có thể phát sinh ngay cả khi không có tấn công mạng, chẳng hạn thiết kế quy trình thu thập dữ liệu không phù hợp. Một sự cố lộ dữ liệu cá nhân có thể đồng thời được gắn nhóm dữ liệu, an ninh mạng, bên thứ ba và tuân thủ tùy nguyên nhân, sự kiện và tác động.

### 4.10. Rủi ro pháp lý, quy định và hợp đồng

Nhóm này liên quan đến khả năng không đáp ứng nghĩa vụ pháp luật, quy định, tiêu chuẩn bắt buộc hoặc cam kết hợp đồng. Ví dụ:

- Không đáp ứng yêu cầu thông báo hoặc xử lý sự cố theo thời hạn áp dụng.
- Không tuân thủ điều khoản bảo mật hoặc yêu cầu kiểm toán của khách hàng.
- Không duy trì bằng chứng theo yêu cầu của hợp đồng hoặc cơ quan quản lý.
- Thay đổi quy định nhưng quy trình nội bộ chưa được cập nhật.
- Nhà cung cấp hoặc đơn vị nghiệp vụ không đáp ứng nghĩa vụ đã cam kết.

Không nên xem mọi phát hiện kiểm toán là một rủi ro pháp lý. Phát hiện là bằng chứng về một thiếu sót; cần phân tích nghĩa vụ, nguyên nhân và hậu quả để xác định nhóm rủi ro phù hợp.

### 4.11. Rủi ro tính sẵn sàng, liên tục và khả năng phục hồi

Nhóm này liên quan đến khả năng duy trì hoặc khôi phục dịch vụ khi có gián đoạn. Ví dụ:

- Trung tâm dữ liệu, vùng đám mây hoặc đường truyền gặp sự cố.
- Bản sao lưu không đầy đủ hoặc không thể khôi phục.
- Kế hoạch liên tục kinh doanh và khôi phục thảm họa không được kiểm thử.
- Phụ thuộc vào nhân sự chủ chốt hoặc một điểm lỗi đơn.
- Thời gian khôi phục thực tế vượt mục tiêu đã cam kết.

Nhóm này cần liên kết với mức độ quan trọng của dịch vụ, mục tiêu thời gian khôi phục, mục tiêu điểm khôi phục và kết quả diễn tập. Việc có bản sao lưu không đồng nghĩa tổ chức đã chứng minh được khả năng khôi phục.

### 4.12. Rủi ro vật lý và môi trường

Nhóm này bao gồm các điều kiện tại địa điểm, thiết bị và môi trường vật lý có thể ảnh hưởng đến tài sản hoặc hoạt động. Ví dụ:

- Người không được phép vào khu vực máy chủ hoặc phòng lưu trữ.
- Thiết bị bị mất, trộm cắp hoặc phá hoại.
- Cháy, ngập, nhiệt độ hoặc nguồn điện ảnh hưởng đến hạ tầng.
- Hồ sơ giấy hoặc thiết bị chứa dữ liệu bị bỏ lại không an toàn.
- Kiểm soát khách ra vào hoặc quản lý thiết bị mang đi không đầy đủ.

Nhóm này có thể được phối hợp giữa an toàn thông tin, quản lý cơ sở vật chất, an toàn lao động và đơn vị vận hành.

### 4.13. Rủi ro dự án, thay đổi và chuyển đổi

Nhóm này phát sinh khi triển khai dự án, thay đổi kiến trúc, chuyển dữ liệu, nâng cấp hệ thống hoặc đưa dịch vụ mới vào vận hành. Ví dụ:

- Yêu cầu an toàn thông tin không được đưa vào thiết kế từ đầu.
- Dữ liệu chuyển đổi bị thiếu, sai hoặc lộ trong quá trình di chuyển.
- Kiểm thử bảo mật không hoàn tất trước khi phát hành.
- Kế hoạch quay lui không khả thi.
- Dự án phụ thuộc nhà cung cấp hoặc nhân sự chủ chốt mà không có phương án thay thế.

Rủi ro dự án cần được theo dõi trong suốt vòng đời, sau đó chuyển sang quản lý vận hành khi dịch vụ được bàn giao. Không nên để rủi ro dự án biến mất khỏi sổ đăng ký chỉ vì dự án đã đóng.

### 4.14. Rủi ro danh tiếng và niềm tin

Nhóm này phản ánh khả năng mất niềm tin của khách hàng, đối tác, nhân viên, nhà đầu tư hoặc cộng đồng do cách tổ chức bảo vệ thông tin và ứng phó sự cố. Ví dụ:

- Sự cố dữ liệu gây mất niềm tin của khách hàng.
- Thông tin công bố về mức độ an toàn không phản ánh đúng thực tế.
- Phản hồi sự cố thiếu nhất quán hoặc chậm trễ làm tổn hại uy tín.
- Đối tác chấm dứt hợp tác do tổ chức không đáp ứng yêu cầu bảo mật.

Danh tiếng thường là một dạng tác động hoặc hậu quả của rủi ro có nguyên nhân ở nhóm khác. Vì vậy, cần cân nhắc xem có nên dùng “danh tiếng” làm nhóm chính hay chỉ dùng làm chiều tác động trong mô hình của tổ chức.

## 5. Phân biệt các chiều phân loại

Một lỗi thiết kế phổ biến là đưa các khái niệm khác bản chất vào cùng một danh sách lựa chọn. Chẳng hạn, “nhà cung cấp”, “ransomware”, “mất dữ liệu” và “thiệt hại tài chính” lần lượt có thể là nguồn, sự kiện và tác động. Chúng không nên được coi là các nhóm ngang hàng nếu taxonomy chỉ có một trường phân loại.

Để tránh nhầm lẫn, tổ chức nên xác định các chiều phân loại riêng:

| Chiều phân loại | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Nhóm rủi ro chính | Rủi ro thuộc lĩnh vực quản trị nào? | Công nghệ, con người, bên thứ ba, quyền riêng tư |
| Nguồn hoặc nguyên nhân | Điều kiện nào có thể tạo ra rủi ro? | Lỗ hổng chưa vá, sai sót thao tác, nhà cung cấp phụ thuộc |
| Mối đe dọa | Tác nhân hoặc yếu tố nào có thể gây hại? | Kẻ tấn công, mã độc, thiên tai, nhân viên bất mãn |
| Sự kiện rủi ro | Điều gì có thể xảy ra? | Tài khoản bị chiếm đoạt, dữ liệu bị xóa, dịch vụ ngừng hoạt động |
| Tài sản hoặc quy trình bị ảnh hưởng | Điều gì có thể chịu tác động? | Cơ sở dữ liệu khách hàng, hệ thống thanh toán, quy trình cấp quyền |
| Loại tác động | Hậu quả thuộc khía cạnh nào? | Bí mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, uy tín |
| Đơn vị hoặc phạm vi | Rủi ro liên quan đến đâu? | Đơn vị kinh doanh, trung tâm dữ liệu, dịch vụ thuê ngoài |

Một rủi ro có thể có nhiều giá trị ở các chiều khác nhau. Ví dụ: nguồn là lỗ hổng chưa vá; mối đe dọa là kẻ tấn công bên ngoài; sự kiện là máy chủ bị xâm nhập; tài sản là cơ sở dữ liệu khách hàng; tác động là tiết lộ dữ liệu, gián đoạn dịch vụ và nghĩa vụ pháp lý. Nhóm rủi ro chính có thể là “Công nghệ và hệ thống” hoặc “An ninh mạng” tùy quy tắc phân loại đã được tổ chức phê duyệt.

### 5.1. Nhóm rủi ro và loại tác động không giống nhau

Một rủi ro thuộc nhóm công nghệ vẫn có thể gây tác động đến tài chính, pháp lý, danh tiếng và hoạt động. Ngược lại, tác động đến tính sẵn sàng có thể xuất phát từ lỗi phần mềm, thiên tai, nhà cung cấp hoặc sai sót con người.

Do đó, khi báo cáo, cần tách câu hỏi “rủi ro thuộc nhóm nào?” khỏi câu hỏi “rủi ro ảnh hưởng đến điều gì?”. Nếu tổ chức dùng tác động làm nhóm chính, cần ghi rõ mô hình đó và tránh trộn với taxonomy theo nguyên nhân.

### 5.2. Nhóm rủi ro và sự cố không giống nhau

Sự cố là sự kiện đã xảy ra; rủi ro mô tả khả năng một sự kiện trong tương lai ảnh hưởng đến mục tiêu. Một sự cố có thể cung cấp bằng chứng để cập nhật đánh giá rủi ro, nhưng không phải mọi bản ghi sự cố đều cần trở thành một bản ghi rủi ro riêng. Tổ chức nên liên kết hồ sơ sự cố với rủi ro tương ứng để giữ được quan hệ giữa dữ liệu tổn thất và hoạt động quản trị.

### 5.3. Nhóm rủi ro và kiểm soát không giống nhau

Kiểm soát là biện pháp được thiết kế để thay đổi khả năng xảy ra hoặc tác động của rủi ro. “MFA”, “mã hóa”, “sao lưu” hay “đào tạo nhận thức” là biện pháp kiểm soát, không phải nhóm rủi ro. Một kiểm soát có thể hỗ trợ giảm nhiều rủi ro; một rủi ro có thể cần nhiều kiểm soát.

## 6. Cấu trúc dữ liệu và mã taxonomy

Taxonomy nên được quản lý như một danh mục dữ liệu có phiên bản. Mỗi mục phân loại có thể bao gồm:

| Trường | Ý nghĩa |
|---|---|
| Mã nhóm | Mã duy nhất và ổn định, ví dụ GOV, DATA, IAM, TECH, TPR |
| Tên nhóm | Tên hiển thị bằng ngôn ngữ được tổ chức sử dụng |
| Nhóm cha | Mã của nhóm cấp trên nếu có |
| Định nghĩa | Mô tả ngắn gọn nội dung nhóm bao gồm |
| Bao gồm | Các tình huống điển hình thuộc nhóm |
| Loại trừ | Các trường hợp dễ nhầm nhưng thuộc nhóm khác |
| Ví dụ | Một hoặc nhiều tình huống minh họa |
| Chủ quản taxonomy | Vai trò duy trì định nghĩa và xử lý yêu cầu thay đổi |
| Trạng thái | Đang dùng, ngừng dùng hoặc chờ hiệu lực |
| Phiên bản và ngày hiệu lực | Thời điểm thay đổi được áp dụng |

Mã nhóm cần ổn định ngay cả khi tên hiển thị được chỉnh sửa. Không nên tái sử dụng mã đã ngừng dùng cho một nhóm khác vì điều đó có thể làm sai lệch dữ liệu lịch sử. Nếu gộp hoặc tách nhóm, cần có bảng ánh xạ từ mã cũ sang mã mới và ghi lại ngày hiệu lực.

Một bản ghi rủi ro nên có mã taxonomy chính và có thể có các nhãn phụ. Ví dụ:

| Trường phân loại | Giá trị minh họa |
|---|---|
| Nhóm chính | TECH – Công nghệ, hệ thống và cấu hình |
| Nhóm phụ | IAM – Danh tính và kiểm soát truy cập |
| Nguồn/nguyên nhân | Quyền truy cập đặc quyền không được rà soát |
| Sự kiện | Tài khoản quản trị bị chiếm đoạt |
| Tài sản | Nền tảng quản lý đơn hàng |
| Tác động | Toàn vẹn dữ liệu, gián đoạn hoạt động, tổn thất tài chính |
| Phạm vi | Dịch vụ bán hàng trực tuyến |

Tổ chức cần quyết định rõ liệu mỗi hồ sơ chỉ được chọn một nhóm chính hay có thể chọn nhiều nhóm. Nếu cho phép nhiều nhóm chính, việc tổng hợp số lượng rủi ro có thể bị đếm trùng. Một cách thường dùng là yêu cầu một nhóm chính để tổng hợp, đồng thời cho phép nhiều nhãn phụ để phục vụ phân tích đa chiều.

## 7. Quy trình phân loại một rủi ro

Có thể áp dụng quy trình sau khi ghi nhận rủi ro mới hoặc rà soát một hồ sơ cũ:

1. **Đọc mô tả rủi ro:** Xác định nguyên nhân, sự kiện có thể xảy ra và hậu quả đối với mục tiêu.
2. **Xác định phạm vi:** Ghi nhận dịch vụ, tài sản, quy trình, đơn vị, địa điểm và bên thứ ba liên quan.
3. **Chọn chiều phân loại:** Xác định trường nào dùng để phân nhóm chính, trường nào là nhãn phụ, trường nào mô tả nguồn, sự kiện hoặc tác động.
4. **Chọn nhóm chính:** Dựa trên định nghĩa, phạm vi bao gồm và quy tắc ưu tiên của taxonomy.
5. **Bổ sung nhãn phụ:** Ghi các khía cạnh liên quan để phục vụ truy vấn và phân tích, tránh tạo bản ghi trùng.
6. **Kiểm tra tính nhất quán:** So sánh với hướng dẫn phân loại và các ví dụ đã được phê duyệt. Nếu trường hợp nằm giữa hai nhóm, ghi rõ lý do chọn.
7. **Xác nhận với bên liên quan:** Người chịu trách nhiệm rủi ro hoặc đầu mối quản trị xác nhận nhóm có phản ánh đúng bối cảnh không.
8. **Lưu dấu vết:** Ghi mã nhóm, người phân loại, ngày phân loại, phiên bản taxonomy và lý do thay đổi nếu có.
9. **Rà soát khi có thay đổi:** Cập nhật khi nguyên nhân, sự kiện, tài sản, phạm vi hoặc cấu trúc taxonomy thay đổi.

Quy trình phân loại không thay thế đánh giá rủi ro. Sau khi phân nhóm, tổ chức vẫn cần đánh giá khả năng xảy ra, tác động, kiểm soát hiện có, rủi ro còn lại và quyết định xử lý theo phương pháp của mình.

## 8. Ví dụ thực hành: Quyền truy cập kho dữ liệu đám mây

Một doanh nghiệp lưu dữ liệu khách hàng trong kho lưu trữ đám mây. Trong đợt rà soát, nhóm an toàn thông tin phát hiện một nhóm người dùng có quyền đọc rộng hơn nhiệm vụ. Nếu tài khoản của một người dùng bị chiếm đoạt hoặc người dùng truy cập sai mục đích, dữ liệu có thể bị xem hoặc sao chép trái phép. Hậu quả có thể gồm khiếu nại, gián đoạn dịch vụ xử lý dữ liệu, chi phí ứng phó và nghĩa vụ pháp lý.

Một mô tả rủi ro có thể viết:

“Do quyền đọc kho dữ liệu đám mây được cấp rộng và không được rà soát kịp thời, người không có nhu cầu công việc phù hợp có thể truy cập hoặc sao chép dữ liệu khách hàng, dẫn đến tiết lộ thông tin, ảnh hưởng niềm tin và phát sinh nghĩa vụ xử lý theo quy định.”

Có thể phân loại hồ sơ như sau:

| Chiều | Phân loại |
|---|---|
| Nhóm chính | IAM – Danh tính, xác thực và kiểm soát truy cập |
| Nhóm phụ | DATA – Tài sản thông tin và dữ liệu; TECH – Công nghệ và cấu hình |
| Nguồn/nguyên nhân | Cấp quyền quá rộng; rà soát quyền chưa hiệu quả |
| Mối đe dọa | Người dùng nội bộ truy cập sai mục đích hoặc tài khoản bị chiếm đoạt |
| Sự kiện | Dữ liệu khách hàng bị truy cập hoặc sao chép trái phép |
| Tài sản | Kho dữ liệu khách hàng trên nền tảng đám mây |
| Tác động | Bí mật dữ liệu, quyền riêng tư, tuân thủ, uy tín và tài chính |
| Phạm vi | Dịch vụ khách hàng và nền tảng dữ liệu |

Người chịu trách nhiệm rủi ro có thể là lãnh đạo đơn vị sở hữu dịch vụ; chủ sở hữu dữ liệu xác định yêu cầu phân loại và sử dụng; nhóm nền tảng vận hành kiểm soát quyền; nhóm an toàn thông tin tư vấn và xác minh; pháp chế hỗ trợ đánh giá nghĩa vụ. Các vai trò này được ghi ở trường trách nhiệm riêng, không suy ra chỉ từ mã taxonomy.

Ví dụ cũng cho thấy việc chọn một nhóm chính phụ thuộc vào quy tắc của tổ chức. Nếu taxonomy quy định phân loại theo nguyên nhân kỹ thuật chính, có thể chọn TECH làm nhóm chính. Nếu tổ chức ưu tiên quản trị truy cập và danh tính, có thể chọn IAM. Điều quan trọng là quy tắc được công bố, áp dụng nhất quán và có thể giải thích.

## 9. Quản trị và duy trì taxonomy

Taxonomy cần có chủ quản. Tùy mô hình tổ chức, trách nhiệm này có thể thuộc bộ phận quản trị rủi ro doanh nghiệp, an toàn thông tin hoặc một hội đồng quản trị dữ liệu rủi ro. Chủ quản duy trì danh mục, tiếp nhận yêu cầu thay đổi, giải quyết trường hợp phân loại khó và bảo đảm các nhóm sử dụng cùng một phiên bản.

Một quy trình quản trị taxonomy nên xác định:

- Ai có quyền đề xuất thêm, sửa, gộp, tách hoặc ngừng dùng nhóm.
- Ai đánh giá tác động của thay đổi đến báo cáo, hệ thống, chỉ số và trách nhiệm.
- Ai phê duyệt thay đổi và ngày hiệu lực.
- Cách thông báo, hướng dẫn và đào tạo người sử dụng.
- Cách ánh xạ hồ sơ cũ sang cấu trúc mới và giữ lại lịch sử.
- Tần suất rà soát và các sự kiện kích hoạt rà soát ngoài kế hoạch.

Các sự kiện có thể kích hoạt rà soát gồm dịch vụ mới, mua bán hoặc sáp nhập, thay đổi mô hình cung cấp dịch vụ, sử dụng nền tảng hoặc nhà cung cấp mới, thay đổi nghĩa vụ pháp lý, sự cố nghiêm trọng và sự xuất hiện của loại rủi ro mới.

Tổ chức nên theo dõi chất lượng taxonomy bằng các chỉ số như tỷ lệ hồ sơ chưa phân loại, tỷ lệ hồ sơ dùng nhóm “Khác”, số lần thay đổi nhóm sau rà soát, tỷ lệ hồ sơ thiếu định nghĩa hoặc chủ sở hữu, mức độ nhất quán giữa các đơn vị và thời gian xử lý yêu cầu cập nhật. Nếu nhóm “Khác” tăng nhanh, có thể taxonomy đang thiếu một nhóm cần thiết hoặc hướng dẫn phân loại chưa rõ.

Khi taxonomy thay đổi, không nên âm thầm sửa dữ liệu lịch sử. Cần lưu phiên bản, ngày hiệu lực và quy tắc ánh xạ. Báo cáo theo thời gian phải cho biết đang sử dụng phiên bản nào và liệu dữ liệu cũ đã được ánh xạ lại hay chưa.

## 10. Những sai lầm thường gặp

- **Dùng một danh sách trộn nhiều chiều:** Nguồn, sự kiện, tài sản và tác động bị đặt ngang hàng khiến người dùng không biết nên chọn gì.
- **Tạo quá nhiều nhóm:** Nhóm quá chi tiết làm người dùng phân loại không nhất quán và khiến báo cáo bị phân mảnh.
- **Định nghĩa nhóm quá rộng:** Các nhóm chồng lấn khiến cùng một rủi ro được gán tùy ý theo người lập hồ sơ.
- **Không quy định nhóm chính:** Một hồ sơ được tính vào nhiều nhóm nhưng báo cáo không kiểm soát việc đếm trùng.
- **Dùng nhóm rủi ro thay cho kiểm soát:** Tên một biện pháp như mã hóa hoặc sao lưu không mô tả loại rủi ro.
- **Dùng sự cố thay cho rủi ro:** Tổ chức chỉ thống kê sự cố đã xảy ra và bỏ qua các kịch bản có thể ảnh hưởng mục tiêu trong tương lai.
- **Không có chủ quản taxonomy:** Nhóm mới được thêm tùy tiện, định nghĩa không được cập nhật và các đơn vị dùng phiên bản khác nhau.
- **Thay đổi mã không lưu lịch sử:** Báo cáo quá khứ mất khả năng truy vết hoặc bị hiểu sai.
- **Cho rằng taxonomy quyết định mức độ rủi ro:** Hai hồ sơ cùng nhóm vẫn cần đánh giá riêng về khả năng, tác động, kiểm soát và rủi ro còn lại.

## 11. Tự kiểm tra

Khi thiết kế hoặc sử dụng taxonomy, hãy tự hỏi:

1. Các nhóm có phản ánh đúng mục tiêu và bối cảnh của tổ chức không?
2. Mỗi nhóm có định nghĩa, phạm vi bao gồm, loại trừ và ví dụ dễ hiểu không?
3. Các nhóm cùng cấp có đang dùng cùng một logic phân loại không?
4. Nguồn, mối đe dọa, sự kiện, tài sản và tác động có được ghi ở các chiều riêng không?
5. Mỗi hồ sơ có nhóm chính để tổng hợp và nhãn phụ để phân tích đa chiều không?
6. Có người chịu trách nhiệm duy trì taxonomy và phê duyệt thay đổi không?
7. Mã nhóm và phiên bản có được lưu để truy vết dữ liệu lịch sử không?
8. Các chỉ số chất lượng có giúp phát hiện nhóm “Khác” tăng hoặc phân loại không nhất quán không?

**Bài tập áp dụng:** Một tổ chức sử dụng dịch vụ quản lý nhân sự trên nền tảng của nhà cung cấp. Nhà cung cấp thông báo một lỗ hổng trong thành phần xác thực; tổ chức cần cập nhật hệ thống, rà soát quyền truy cập và xác định liệu dữ liệu nhân viên có bị truy cập trái phép hay không. Hãy viết một phát biểu rủi ro theo cấu trúc nguyên nhân – sự kiện – hậu quả. Sau đó chọn nhóm chính, tối thiểu hai nhãn phụ và điền các chiều nguồn, mối đe dọa, sự kiện, tài sản, tác động và phạm vi. Giải thích quy tắc nào khiến bạn chọn nhóm chính đó và thông tin nào còn cần xác minh.

Một taxonomy có giá trị khi người lập hồ sơ có thể sử dụng nhất quán, người quản lý có thể tổng hợp và so sánh, còn lãnh đạo có thể dùng thông tin đó để phân bổ nguồn lực và theo dõi rủi ro. Vì vậy, taxonomy phải được định nghĩa, quản trị, phiên bản hóa và xem xét cùng với thay đổi trong hoạt động của tổ chức.
