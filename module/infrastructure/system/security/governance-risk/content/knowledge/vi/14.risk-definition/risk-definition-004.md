# Risk cause và consequence

Trong quản trị rủi ro an toàn thông tin, việc gọi tên một rủi ro chỉ bằng những cụm từ như “bị tấn công”, “mất dữ liệu” hoặc “hệ thống ngừng hoạt động” thường chưa đủ để đưa ra quyết định. Người quản trị cần hiểu điều gì có thể dẫn đến sự kiện đó, sự kiện nào có thể xảy ra và kết quả của nó sẽ ảnh hưởng đến mục tiêu của tổ chức ra sao. Ba thành phần **nguyên nhân (cause)**, **sự kiện rủi ro (risk event)** và **hệ quả (consequence)** tạo thành một chuỗi giúp mô tả rủi ro rõ ràng, đánh giá nhất quán và lựa chọn biện pháp xử lý phù hợp.

Bài học đặt chuỗi nguyên nhân và hệ quả trong bức tranh quản trị rủi ro an toàn thông tin: từ tài sản và mục tiêu cần bảo vệ, qua đánh giá khả năng xảy ra và tác động, đến lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt nguyên nhân, sự kiện rủi ro và hệ quả trong một kịch bản rủi ro.
- Nhận diện nguyên nhân gốc, nguyên nhân góp phần và điều kiện làm tăng khả năng xảy ra sự kiện.
- Mô tả hệ quả trực tiếp, gián tiếp và dây chuyền đối với tài sản, hoạt động và mục tiêu kinh doanh.
- Viết một phát biểu rủi ro có quan hệ nhân quả rõ ràng.
- Liên hệ nguyên nhân và hệ quả với đánh giá rủi ro, quyền sở hữu rủi ro và lựa chọn biện pháp kiểm soát.

## 1. Đặt cause và consequence vào mô hình rủi ro

Rủi ro là ảnh hưởng của sự không chắc chắn lên mục tiêu. Trong an toàn thông tin, sự không chắc chắn có thể liên quan đến việc một tác nhân có thực hiện hành vi tấn công hay không, một lỗi có xuất hiện hay không, một nhà cung cấp có gián đoạn dịch vụ hay không, hoặc một điểm yếu có bị khai thác hay không. Rủi ro thường được quan tâm vì có thể làm tổ chức không đạt mục tiêu về bảo mật, vận hành, tài chính, tuân thủ hoặc phục vụ khách hàng.

Một kịch bản rủi ro tiêu cực có thể được mô tả theo chuỗi:

**Nguyên nhân → Sự kiện rủi ro → Hệ quả → Ảnh hưởng đến mục tiêu**

- **Nguyên nhân (cause):** điều kiện, hành động, thiếu sót hoặc tổ hợp yếu tố tạo ra khả năng xảy ra sự kiện hay làm khả năng đó tăng lên.
- **Sự kiện rủi ro (risk event):** việc có thể xảy ra trong tương lai và làm thay đổi trạng thái của tài sản, quy trình hoặc dịch vụ. Sự kiện chưa chắc chắn tại thời điểm đánh giá.
- **Hệ quả (consequence):** kết quả phát sinh nếu sự kiện xảy ra. Một sự kiện có thể tạo ra nhiều hệ quả cùng lúc hoặc nối tiếp nhau.
- **Ảnh hưởng đến mục tiêu:** mức độ mà các hệ quả làm tổ chức lệch khỏi mục tiêu đã đặt ra, chẳng hạn vượt ngân sách, vi phạm cam kết dịch vụ hoặc không đáp ứng yêu cầu bảo vệ dữ liệu.

Ví dụ, một máy chủ có dịch vụ chưa được vá và được mở truy cập quản trị từ Internet là những điều kiện góp phần tạo rủi ro. Sự kiện có thể xảy ra là kẻ tấn công khai thác lỗ hổng để chiếm quyền điều khiển máy chủ. Hệ quả có thể gồm dữ liệu bị truy cập trái phép, dịch vụ phải ngừng để khắc phục và tổ chức phát sinh chi phí điều tra. “Máy chủ chưa được vá” là nguyên nhân hoặc điểm yếu; “bị chiếm quyền điều khiển” là sự kiện; “dữ liệu bị lộ và dịch vụ gián đoạn” là các hệ quả.

Chuỗi này là cách tổ chức suy nghĩ về một kịch bản. Tùy phương pháp quản trị hoặc tiêu chuẩn được áp dụng, thuật ngữ có thể được định nghĩa với sắc thái khác nhau; điều quan trọng là hồ sơ rủi ro phải thể hiện rõ mối quan hệ giữa điều kiện dẫn đến sự kiện và kết quả của sự kiện.

## 2. Nhận diện nguyên nhân rủi ro

Nguyên nhân không chỉ là một lỗi kỹ thuật đơn lẻ. Nó có thể bắt nguồn từ con người, quy trình, công nghệ, bên thứ ba, môi trường hoặc cách tổ chức quản trị. Trong thực tế, một sự kiện thường cần nhiều điều kiện cùng tồn tại.

### 2.1. Nguyên nhân gốc, nguyên nhân góp phần và tác nhân kích hoạt

- **Nguyên nhân gốc (root cause):** điều kiện nền tảng hoặc vấn đề mang tính hệ thống khiến sự kiện có thể lặp lại. Nếu chỉ xử lý biểu hiện bên ngoài mà bỏ qua nguyên nhân gốc, rủi ro có thể quay lại dưới hình thức khác.
- **Nguyên nhân góp phần (contributing cause):** yếu tố làm sự kiện dễ xảy ra hơn, xảy ra nhanh hơn hoặc khó phát hiện hơn. Một nguyên nhân góp phần có thể không đủ để gây ra sự kiện nếu đứng riêng lẻ.
- **Tác nhân kích hoạt (trigger):** hành động hoặc điều kiện gần thời điểm sự kiện, khiến chuỗi nguyên nhân chuyển thành sự kiện cụ thể.

Ví dụ: một nhân viên nhấn vào liên kết giả mạo có thể là tác nhân kích hoạt việc lộ thông tin đăng nhập. Các nguyên nhân góp phần có thể là hệ thống xác thực không chống được lừa đảo, tài khoản có quyền truy cập rộng và người dùng chưa được hướng dẫn nhận diện tình huống bất thường. Nguyên nhân gốc có thể nằm ở chương trình quản lý danh tính thiếu yêu cầu xác thực mạnh và thiếu rà soát quyền định kỳ. Chỉ nhắc “nhân viên bất cẩn” sẽ bỏ qua những điều kiện tổ chức có thể thay đổi.

### 2.2. Các nhóm nguyên nhân thường gặp

| Nhóm | Ví dụ nguyên nhân | Câu hỏi gợi ý |
|---|---|---|
| Con người | Chia sẻ tài khoản, thao tác nhầm, thiếu kỹ năng, lạm dụng quyền | Người thực hiện có đủ năng lực, hướng dẫn và giới hạn quyền không? |
| Quy trình | Không rà soát thay đổi, sao lưu không được kiểm thử, quy trình cấp quyền thiếu bước phê duyệt | Quy trình nào thiếu, không được tuân thủ hoặc không có bằng chứng? |
| Công nghệ | Phần mềm chưa vá, cấu hình sai, thiếu phân đoạn mạng, khóa bí mật lưu không an toàn | Thành phần kỹ thuật nào tạo điểm yếu hoặc tăng mức phơi nhiễm? |
| Bên thứ ba | Nhà cung cấp thiếu kiểm soát, phụ thuộc dịch vụ đơn lẻ, quyền tích hợp quá rộng | Tổ chức phụ thuộc vào bên nào và đã kiểm soát phụ thuộc đó ra sao? |
| Quản trị | Không rõ chủ sở hữu tài sản, trách nhiệm chồng chéo, thiếu ngân sách hoặc giám sát | Ai có quyền quyết định và ai chịu trách nhiệm theo dõi? |
| Môi trường | Mất điện, ngập nước, cháy, sự cố đường truyền hoặc địa điểm | Điều kiện bên ngoài nào có thể làm gián đoạn hoạt động? |

Các nhóm trên giúp mở rộng phạm vi phân tích. Không nên mặc định nguyên nhân luôn nằm ở công nghệ hoặc người dùng cuối. Một cấu hình sai có thể bắt nguồn từ quy trình thay đổi thiếu kiểm soát; một bản vá chậm có thể bắt nguồn từ việc không có chủ sở hữu hệ thống hoặc không có cửa sổ bảo trì được thống nhất.

### 2.3. Phân biệt nguyên nhân, nguồn đe dọa và điểm yếu

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Nguồn đe dọa (threat source):** người, nhóm, sự kiện hoặc điều kiện có khả năng tạo ra mối đe dọa, ví dụ tội phạm mạng, nhân viên nội bộ hoặc thiên tai.
- **Điểm yếu (vulnerability):** thiếu sót có thể bị khai thác hoặc làm tăng mức độ dễ bị tổn thương, ví dụ phần mềm chưa vá, mật khẩu yếu hoặc quyền truy cập quá rộng.
- **Nguyên nhân:** cách các yếu tố như nguồn đe dọa, điểm yếu, mức phơi nhiễm và thiếu sót trong kiểm soát kết hợp để tạo điều kiện cho sự kiện.

Ví dụ, kẻ tấn công là nguồn đe dọa; kho lưu trữ dữ liệu cho phép truy cập công khai là điểm yếu; việc không rà soát quyền truy cập và không có cảnh báo cấu hình công khai là các nguyên nhân góp phần. Sự kiện là người không được phép truy cập và sao chép dữ liệu.

Phân biệt như vậy giúp tránh ghi một nhãn chung chung như “hacker” vào trường nguyên nhân. Tổ chức thường không thể loại bỏ mọi nguồn đe dọa, nhưng có thể giảm điểm yếu, mức phơi nhiễm và điều kiện cho phép sự kiện xảy ra.

## 3. Nhận diện hệ quả của rủi ro

Hệ quả mô tả điều gì xảy ra sau sự kiện và điều gì bị ảnh hưởng. Một sự kiện an toàn thông tin có thể tạo ra nhiều hệ quả trên nhiều lĩnh vực. Vì vậy, đánh giá chỉ dựa trên một loại thiệt hại thường bỏ sót tác động quan trọng.

### 3.1. Các nhóm hệ quả

| Nhóm hệ quả | Biểu hiện có thể gặp |
|---|---|
| Bảo mật (confidentiality) | Thông tin bị xem, sao chép hoặc tiết lộ cho người không có quyền |
| Toàn vẹn (integrity) | Dữ liệu, cấu hình hoặc giao dịch bị sửa đổi, xóa hay làm sai lệch |
| Sẵn sàng (availability) | Hệ thống hoặc dữ liệu không thể sử dụng đúng thời điểm |
| Vận hành | Quy trình bị đình trệ, nhân viên phải chuyển sang xử lý thủ công, tồn đọng công việc |
| Tài chính | Mất doanh thu, chi phí khôi phục, điều tra, tư vấn, bồi thường hoặc tiền phạt |
| Pháp lý và tuân thủ | Vi phạm nghĩa vụ bảo vệ dữ liệu, hợp đồng, quy định hoặc yêu cầu báo cáo |
| Khách hàng và đối tác | Gián đoạn dịch vụ, mất niềm tin, khiếu nại hoặc chấm dứt hợp đồng |
| Danh tiếng và chiến lược | Uy tín suy giảm, mất lợi thế cạnh tranh hoặc chậm kế hoạch kinh doanh |

Ba thuộc tính bảo mật, toàn vẹn và sẵn sàng là điểm bắt đầu hữu ích khi phân tích hệ quả an toàn thông tin. Tuy nhiên, chúng không thay thế việc xem xét các mục tiêu kinh doanh. Ví dụ, một sự cố làm lộ dữ liệu có thể không gây gián đoạn hệ thống nhưng vẫn tạo nghĩa vụ thông báo, chi phí xử lý và tổn hại niềm tin khách hàng.

### 3.2. Hệ quả trực tiếp, gián tiếp và dây chuyền

- **Trực tiếp:** phát sinh ngay từ sự kiện, chẳng hạn tệp dữ liệu bị mã hóa hoặc tài khoản quản trị bị chiếm quyền.
- **Gián tiếp:** xuất hiện do tổ chức phải phản ứng với hệ quả trực tiếp, chẳng hạn tạm dừng dịch vụ để điều tra, thông báo cho khách hàng hoặc thuê chuyên gia phục hồi.
- **Dây chuyền:** một hệ quả kích hoạt hệ quả khác trong các hệ thống hoặc quan hệ phụ thuộc, chẳng hạn dịch vụ thanh toán gián đoạn khiến đơn hàng không thể hoàn tất, kéo theo tồn đọng chăm sóc khách hàng và vi phạm cam kết với đối tác.

Khi lập danh sách hệ quả, cần xem xét cả thời gian ngắn và dài. Một dịch vụ có thể khôi phục trong vài giờ nhưng dữ liệu đã bị sao chép vẫn có thể tiếp tục tạo rủi ro trong nhiều tháng.

### 3.3. Hệ quả và mức độ tác động

Trong nhiều phương pháp, “hệ quả” và “tác động” được dùng gần nghĩa hoặc thay thế cho nhau. Để phân tích nhất quán trong bài học này, có thể dùng **hệ quả** để mô tả kết quả của sự kiện, còn **mức độ tác động** để đánh giá kết quả đó nghiêm trọng đến đâu đối với mục tiêu cụ thể.

Ví dụ:

- Hệ quả: hồ sơ khách hàng bị truy cập trái phép.
- Ảnh hưởng: tổ chức phải điều tra, thông báo theo nghĩa vụ, hỗ trợ khách hàng và có thể chịu chế tài.
- Mức độ tác động: được đánh giá dựa trên số lượng hồ sơ, độ nhạy cảm của dữ liệu, nghĩa vụ áp dụng, chi phí và mức ảnh hưởng đến hoạt động.

Mức độ tác động phụ thuộc bối cảnh. Cùng một loại dữ liệu bị lộ nhưng số lượng, độ nhạy cảm, thời gian phơi nhiễm và nghĩa vụ pháp lý khác nhau có thể dẫn đến mức đánh giá khác nhau.

## 4. Viết phát biểu rủi ro thể hiện rõ quan hệ nhân quả

Một phát biểu rủi ro tốt giúp người đọc hiểu vì sao sự kiện có thể xảy ra và tổ chức có thể chịu kết quả gì. Có thể dùng cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra, dẫn đến [hệ quả] và ảnh hưởng đến [mục tiêu/tài sản].**

Ví dụ chưa đủ rõ:

> Có nguy cơ bị tấn công mạng và mất dữ liệu.

Phát biểu này chưa cho biết điểm yếu nào tạo điều kiện, sự kiện cụ thể là gì, dữ liệu nào bị ảnh hưởng và mục tiêu nào có thể bị cản trở.

Ví dụ rõ hơn:

> Do khóa API được ghi vào nhật ký của quy trình tích hợp liên tục và quyền đọc nhật ký được cấp rộng, người không được phép có thể lấy khóa còn hiệu lực để truy cập hồ sơ khách hàng; sự kiện này có thể làm lộ dữ liệu cá nhân, phát sinh chi phí điều tra và thông báo, đồng thời ảnh hưởng đến nghĩa vụ bảo vệ dữ liệu của tổ chức.

Phát biểu này giúp tách được:

1. **Nguyên nhân:** khóa API xuất hiện trong nhật ký và quyền đọc nhật ký quá rộng.
2. **Sự kiện:** người không được phép lấy khóa và dùng khóa để truy cập hồ sơ.
3. **Hệ quả:** dữ liệu cá nhân bị lộ, phát sinh công việc và chi phí xử lý.
4. **Mục tiêu bị ảnh hưởng:** bảo vệ dữ liệu và đáp ứng nghĩa vụ tuân thủ.

Không phải mọi hồ sơ đều cần một câu dài. Có thể lưu các thành phần trong những trường riêng của sổ đăng ký rủi ro. Dù dùng cách trình bày nào, quan hệ nhân quả phải đủ rõ để người đánh giá khác có thể hiểu và kiểm tra.

## 5. Phân tích một kịch bản rủi ro

Giả sử một doanh nghiệp thương mại điện tử vận hành cổng API phục vụ ứng dụng khách hàng. Khóa API được ghi trong nhật ký triển khai; nhiều nhân viên và tài khoản dịch vụ có thể đọc nhật ký; khóa không được xoay vòng thường xuyên.

| Thành phần | Phân tích trong tình huống |
|---|---|
| Tài sản và mục tiêu | Hồ sơ khách hàng, dịch vụ API; mục tiêu bảo vệ dữ liệu và duy trì dịch vụ |
| Nguồn đe dọa | Người ngoài có khả năng truy cập trái phép vào môi trường lưu nhật ký |
| Nguyên nhân | Bí mật được ghi vào nhật ký; quyền đọc quá rộng; thiếu rà soát và xoay vòng khóa |
| Sự kiện rủi ro | Người không được phép lấy được khóa còn hiệu lực và sử dụng khóa để truy cập API |
| Hệ quả trực tiếp | Hồ sơ khách hàng có thể bị truy vấn hoặc sao chép trái phép |
| Hệ quả tiếp theo | Tổ chức phải thu hồi khóa, điều tra, đánh giá phạm vi ảnh hưởng và có thể tạm dừng một phần tích hợp |
| Mục tiêu bị ảnh hưởng | Bảo mật dữ liệu, tính liên tục của dịch vụ, nghĩa vụ hợp đồng và tuân thủ |

Từ phân tích này, nhóm quản trị có thể đặt câu hỏi cụ thể:

- Có thể ngăn bí mật xuất hiện trong nhật ký bằng cách cấu hình che giấu dữ liệu và dùng kho quản lý bí mật không?
- Có thể giảm khả năng sử dụng khóa bị lộ bằng cách giới hạn quyền, thời hạn và phạm vi của khóa không?
- Có thể phát hiện việc truy cập bất thường bằng nhật ký kiểm toán và cảnh báo không?
- Nếu khóa bị lộ, tổ chức có thể thu hồi, cấp lại và khôi phục dịch vụ trong thời gian chấp nhận được không?

Các câu hỏi cho thấy biện pháp kiểm soát có thể tác động vào nhiều vị trí trong chuỗi. Kiểm soát ngăn bí mật bị ghi vào nhật ký xử lý nguyên nhân; kiểm soát quyền và thời hạn khóa làm giảm khả năng sự kiện thành công; giám sát giúp phát hiện sớm; quy trình ứng phó và thu hồi khóa giúp hạn chế hệ quả.

## 6. Phương pháp tìm nguyên nhân và hệ quả

Phân tích cần dựa trên bằng chứng và bối cảnh của tài sản. Một quy trình thực hành có thể gồm các bước sau:

1. **Xác định mục tiêu và tài sản:** làm rõ tổ chức đang bảo vệ dữ liệu, dịch vụ, quy trình hay nghĩa vụ nào; xác định chủ sở hữu tài sản và bên phụ thuộc.
2. **Mô tả sự kiện có thể xảy ra:** viết sự kiện bằng động từ và đối tượng cụ thể, ví dụ “tài khoản quản trị bị chiếm quyền” thay vì “rủi ro an ninh”.
3. **Lần ngược nguyên nhân:** tìm điều kiện kỹ thuật, con người, quy trình và quản trị tạo điều kiện cho sự kiện. Phân biệt nguyên nhân gốc với yếu tố góp phần.
4. **Lần xuôi hệ quả:** giả định sự kiện xảy ra rồi xem dữ liệu, dịch vụ, khách hàng, nghĩa vụ và hoạt động nào bị ảnh hưởng.
5. **Kiểm tra bằng chứng:** đối chiếu cấu hình, sơ đồ luồng dữ liệu, nhật ký, báo cáo sự cố, kết quả kiểm thử, hợp đồng, đánh giá nhà cung cấp và trao đổi với chủ sở hữu quy trình.
6. **Đánh giá khả năng và mức độ tác động:** xem xét tần suất hoặc điều kiện xuất hiện của nguyên nhân, hiệu lực kiểm soát hiện có, phạm vi phơi nhiễm và mức nghiêm trọng của hệ quả.
7. **Ghi nhận giả định và khoảng trống:** nêu rõ dữ liệu còn thiếu, mức tin cậy của đánh giá và người chịu trách nhiệm xác minh.

Một số kỹ thuật có thể hỗ trợ:

- **5 Whys (hỏi “tại sao” nhiều lần):** lần từ biểu hiện đến điều kiện nền tảng. Cần dừng khi tìm được nguyên nhân có thể kiểm chứng và có khả năng hành động; không nên ép mọi sự cố vào một chuỗi tuyến tính.
- **Sơ đồ xương cá (Ishikawa):** nhóm nguyên nhân theo con người, quy trình, công nghệ, bên thứ ba và môi trường để tránh bỏ sót góc nhìn.
- **Phân tích luồng dữ liệu và mô hình đe dọa:** xác định dữ liệu đi qua đâu, ai có quyền truy cập, điểm tin cậy nằm ở đâu và đường khai thác có thể hình thành thế nào.
- **Bow-tie:** đặt sự kiện trung tâm ở giữa, liệt kê các mối đe dọa/nguyên nhân ở phía trước và hệ quả ở phía sau; sau đó gắn biện pháp phòng ngừa và giảm nhẹ vào từng phía.
- **Phân tích tác động kinh doanh (BIA):** xác định quy trình quan trọng, thời gian gián đoạn có thể chấp nhận và hậu quả vận hành, tài chính hoặc hợp đồng.

Không cần áp dụng mọi kỹ thuật cho mọi rủi ro. Chọn phương pháp phù hợp với độ phức tạp, mức độ quan trọng của tài sản và lượng bằng chứng hiện có.

## 7. Từ cause và consequence đến biện pháp xử lý

Khi đã hiểu chuỗi rủi ro, tổ chức có thể chọn biện pháp theo vị trí cần tác động:

| Vị trí trong chuỗi | Hướng xử lý | Ví dụ |
|---|---|---|
| Nguyên nhân | Loại bỏ hoặc giảm điều kiện tạo rủi ro | Vá lỗ hổng, thu hẹp quyền, chuẩn hóa quy trình thay đổi, đào tạo theo vai trò |
| Trước sự kiện | Ngăn sự kiện xảy ra hoặc giảm khả năng thành công | Xác thực mạnh, phân đoạn mạng, kiểm soát truy cập, kiểm thử cấu hình |
| Sau sự kiện | Phát hiện nhanh và hạn chế phạm vi | Giám sát, cảnh báo, giới hạn tốc độ, cô lập thành phần bị ảnh hưởng |
| Hệ quả | Giảm thiệt hại và khôi phục mục tiêu | Sao lưu đã kiểm thử, kế hoạch liên tục kinh doanh, ứng phó sự cố, quy trình thông báo |

Một kiểm soát có thể tác động đến nhiều thành phần. Chẳng hạn, phân quyền tối thiểu vừa giảm khả năng kẻ tấn công di chuyển trong hệ thống, vừa giới hạn phạm vi dữ liệu có thể bị truy cập. Ngược lại, một kiểm soát chỉ phát hiện sự cố có thể không làm nguyên nhân biến mất nhưng giúp rút ngắn thời gian tồn tại của sự cố và giảm hệ quả.

Trong quy trình quản trị:

- **Chủ sở hữu tài sản** cung cấp thông tin về giá trị, độ nhạy cảm, yêu cầu bảo vệ và phụ thuộc của tài sản.
- **Chủ sở hữu rủi ro (risk owner)** chịu trách nhiệm theo dõi kịch bản, đánh giá mức rủi ro, đề xuất hoặc chấp nhận phương án xử lý trong thẩm quyền.
- **Chủ sở hữu kiểm soát (control owner)** vận hành biện pháp, lưu bằng chứng và báo cáo khi kiểm soát không hoạt động như kỳ vọng.
- **Cấp quản trị có thẩm quyền** quyết định các trường hợp vượt khẩu vị rủi ro hoặc cần chấp nhận ngoại lệ theo chính sách.

Sau khi triển khai kiểm soát, tổ chức cần đánh giá lại khả năng xảy ra và hệ quả còn lại. **Rủi ro còn lại (residual risk)** là phần rủi ro vẫn tồn tại sau khi tính đến các biện pháp hiện có. Việc chấp nhận rủi ro còn lại phải phù hợp khẩu vị và ngưỡng chấp nhận rủi ro, có người chịu trách nhiệm và có cơ sở ghi nhận.

## 8. Những lỗi thường gặp khi phân tích

- **Gọi hệ quả là nguyên nhân:** “mất dữ liệu” là kết quả; cần tìm điều kiện và sự kiện dẫn đến việc mất dữ liệu.
- **Dừng ở một nhãn chung:** “lỗi con người”, “hacker” hoặc “hệ thống yếu” chưa chỉ ra điều kiện có thể kiểm chứng và xử lý.
- **Bỏ qua sự kiện ở giữa:** nối nguyên nhân thẳng với thiệt hại khiến người đọc không biết điều gì thực sự có thể xảy ra.
- **Chỉ ghi một hệ quả:** một sự kiện có thể ảnh hưởng đồng thời đến bảo mật, vận hành, tài chính, khách hàng và tuân thủ.
- **Nhầm nguyên nhân với điểm yếu:** điểm yếu là một phần của bối cảnh; nguyên nhân thường bao gồm cả cách điểm yếu tồn tại, bị phơi nhiễm và không được kiểm soát.
- **Đổ lỗi cho cá nhân:** chỉ tập trung vào hành vi của người thao tác có thể che khuất lỗi thiết kế quy trình, quyền hạn hoặc công cụ.
- **Đánh giá mà không có bằng chứng:** giả định về nguyên nhân hoặc hệ quả cần được ghi rõ và xác minh, đặc biệt khi mức rủi ro cao.
- **Cho rằng kiểm soát đã loại bỏ hoàn toàn rủi ro:** kiểm soát có thể giảm khả năng hoặc tác động, nhưng thường vẫn còn rủi ro cần theo dõi.

## 9. Tự kiểm tra

### Câu hỏi 1

Một tổ chức không bật xác thực đa yếu tố cho tài khoản quản trị. Kẻ tấn công dùng mật khẩu bị đánh cắp để đăng nhập và tải xuống dữ liệu nội bộ. Hãy phân loại nguyên nhân, sự kiện và ít nhất hai hệ quả.

**Gợi ý:** việc thiếu xác thực đa yếu tố và mật khẩu bị lộ là các điều kiện/nguyên nhân; đăng nhập trái phép và tải dữ liệu là sự kiện hoặc các bước trong sự kiện; dữ liệu bị tiết lộ, chi phí điều tra và nghĩa vụ thông báo là những hệ quả có thể có.

### Câu hỏi 2

Vì sao “nhân viên bất cẩn” thường là một mô tả nguyên nhân chưa đầy đủ?

**Gợi ý:** cần kiểm tra thiết kế quy trình, mức độ dễ sử dụng của hệ thống, hướng dẫn, phân quyền, cơ chế xác nhận và khả năng phát hiện thao tác bất thường. Hành vi cá nhân có thể là một yếu tố nhưng không nhất thiết là nguyên nhân gốc.

### Câu hỏi 3

Một nhà cung cấp dịch vụ đám mây ngừng hoạt động trong sáu giờ. Hãy nêu một nguyên nhân có thể có, sự kiện rủi ro và ba hệ quả đối với doanh nghiệp sử dụng dịch vụ.

**Gợi ý:** nguyên nhân có thể là lỗi hạ tầng hoặc thay đổi cấu hình tại nhà cung cấp; sự kiện là dịch vụ không khả dụng; hệ quả có thể là giao dịch bị gián đoạn, doanh thu bị ảnh hưởng và tổ chức không đáp ứng cam kết dịch vụ. Cần xác minh dữ liệu sự cố và điều khoản hợp đồng trước khi kết luận.

### Bài tập thực hành

Chọn một tài sản hoặc dịch vụ quan trọng trong tổ chức, chẳng hạn hệ thống nhân sự, cổng thanh toán hoặc kho dữ liệu khách hàng. Viết một kịch bản theo mẫu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Tài sản và mục tiêu | Tài sản nào cần bảo vệ và mục tiêu nào cần đạt? |
| Nguyên nhân | Điều kiện gốc và các yếu tố góp phần là gì? |
| Sự kiện rủi ro | Điều gì có thể xảy ra? |
| Hệ quả | Kết quả trực tiếp, gián tiếp và dây chuyền là gì? |
| Bằng chứng | Dữ liệu nào hỗ trợ hoặc bác bỏ nhận định? |
| Kiểm soát hiện có | Kiểm soát tác động vào nguyên nhân, sự kiện hay hệ quả? |
| Rủi ro còn lại | Sau kiểm soát, điều gì vẫn có thể xảy ra và ai theo dõi? |

Trao đổi kịch bản với chủ sở hữu tài sản và chủ sở hữu rủi ro. Nếu hai bên không thống nhất được nguyên nhân hoặc hệ quả, hãy ghi lại điểm chưa rõ và bằng chứng cần thu thập. Không tự biến giả định thành sự thật chỉ để hoàn tất biểu mẫu.

## Ghi nhớ

Cause giải thích vì sao sự kiện rủi ro có thể xảy ra; consequence giải thích điều gì có thể xảy ra sau sự kiện và mục tiêu nào bị ảnh hưởng. Khi phân tích được cả hai phía, tổ chức có thể lựa chọn kiểm soát đúng điểm, đánh giá khả năng và tác động có căn cứ, phân định trách nhiệm và theo dõi rủi ro còn lại một cách minh bạch.
