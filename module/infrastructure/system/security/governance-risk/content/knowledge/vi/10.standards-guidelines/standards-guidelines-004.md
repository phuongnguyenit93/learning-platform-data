# Control statement

Một chính sách an toàn thông tin có thể nêu rằng tổ chức phải bảo vệ dữ liệu nhạy cảm, giới hạn quyền truy cập và theo dõi hoạt động quan trọng. Tuy nhiên, nếu yêu cầu chỉ dừng ở những câu chung như vậy, các nhóm có thể hiểu và thực hiện theo những cách rất khác nhau. Người quản lý không biết cần kiểm tra điều gì; người vận hành không rõ phải làm gì; kiểm toán khó xác định bằng chứng nào chứng minh yêu cầu đã được đáp ứng. **Control statement (tuyên bố kiểm soát)** giúp chuyển mục tiêu và nguyên tắc thành một yêu cầu rõ ràng, có thể áp dụng và kiểm tra.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Control statement kết nối quyết định xử lý rủi ro với việc thiết kế, vận hành và đánh giá kiểm soát. Một tuyên bố tốt nêu rõ kết quả hoặc hành vi cần được bảo đảm, phạm vi áp dụng, trách nhiệm và tiêu chí có thể xác minh; nhờ đó tổ chức có cơ sở xây quy trình, phân công, thu thập bằng chứng và đánh giá hiệu quả.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích control statement và phân biệt nó với mục tiêu kiểm soát, hoạt động kiểm soát, chính sách và thủ tục.
- Nhận diện các thành phần cần có trong một tuyên bố kiểm soát rõ ràng và có thể kiểm tra.
- Viết control statement từ rủi ro, yêu cầu pháp lý, tiêu chuẩn hoặc nhu cầu nghiệp vụ.
- Đánh giá tính cụ thể, khả thi, đo lường được và phù hợp của một tuyên bố kiểm soát.
- Ánh xạ control statement với chủ sở hữu, quy trình, hệ thống, bằng chứng và phương pháp kiểm tra.
- Điều chỉnh kiểm soát theo phạm vi và rủi ro, quản lý ngoại lệ và duy trì tuyên bố khi môi trường thay đổi.

## 1. Control statement là gì?

**Control statement** là câu hoặc nhóm câu mô tả yêu cầu mà một kiểm soát phải đáp ứng để xử lý một rủi ro hoặc hỗ trợ một mục tiêu an toàn thông tin. Tuyên bố thường được viết theo hướng quy định điều gì phải được thực hiện, bảo vệ đối tượng nào, trong phạm vi nào và theo điều kiện nào. Nó đóng vai trò cầu nối giữa nguyên tắc quản trị cấp cao và cách kiểm soát được thiết kế, vận hành, giám sát.

Ví dụ, nguyên tắc “truy cập dữ liệu phải an toàn” quá rộng để kiểm tra. Một control statement rõ hơn có thể là: “Quyền truy cập vào kho dữ liệu khách hàng phải được cấp theo vai trò đã được phê duyệt, giới hạn ở mức cần thiết cho nhiệm vụ và được chủ sở hữu dữ liệu rà soát theo chu kỳ quy định.” Tuyên bố này chỉ ra đối tượng, hành vi bắt buộc và trách nhiệm giám sát. Tổ chức vẫn cần quy trình chi tiết để xác định vai trò, chu kỳ, cách phê duyệt và bằng chứng.

Control statement không nhất thiết mô tả toàn bộ cấu hình kỹ thuật. Nó nên đủ rõ để nhiều nhóm hiểu cùng một yêu cầu, đồng thời đủ ổn định để không phải sửa mỗi khi thay đổi một sản phẩm hoặc nhà cung cấp cụ thể. Chi tiết triển khai có thể nằm trong tiêu chuẩn kỹ thuật, quy trình, hướng dẫn vận hành hoặc cấu hình hệ thống.

### Mối quan hệ giữa rủi ro, mục tiêu và kiểm soát

Một kiểm soát chỉ có ý nghĩa khi biết nó đang xử lý rủi ro nào và góp phần đạt kết quả gì. Chuỗi liên kết thường có dạng:

```text
Mục tiêu kinh doanh
        |
        v
Tài sản và hoạt động cần bảo vệ
        |
        v
Kịch bản rủi ro và tác động
        |
        v
Mục tiêu kiểm soát
        |
        v
Control statement
        |
        v
Hoạt động, quy trình và cấu hình kiểm soát
        |
        v
Bằng chứng và kiểm tra hiệu quả
```

Ví dụ, mục tiêu kinh doanh là duy trì xử lý đơn hàng chính xác. Kịch bản rủi ro là người không có thẩm quyền sửa dữ liệu đơn hàng. Mục tiêu kiểm soát là bảo vệ tính toàn vẹn và khả năng truy vết. Control statement có thể yêu cầu thay đổi dữ liệu quan trọng phải được xác thực, phê duyệt theo thẩm quyền và ghi nhận đầy đủ. Các bước phê duyệt, nhật ký và đối soát là hoạt động cụ thể để thực hiện tuyên bố đó.

## 2. Phân biệt control statement với các khái niệm liên quan

Các tài liệu governance thường dùng nhiều thuật ngữ gần nhau. Nếu không phân biệt, tổ chức có thể viết một tuyên bố quá chung hoặc biến nó thành hướng dẫn thao tác khó duy trì.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Mục tiêu an toàn thông tin | Kết quả bảo mật mà tổ chức muốn đạt | Dữ liệu khách hàng chỉ được truy cập bởi người có thẩm quyền. |
| Control objective (mục tiêu kiểm soát) | Kết quả cụ thể mà nhóm kiểm soát cần bảo đảm | Ngăn truy cập trái phép vào dữ liệu khách hàng. |
| Control statement | Yêu cầu mà kiểm soát phải đáp ứng | Quyền truy cập phải được phê duyệt, cấp theo vai trò và rà soát định kỳ. |
| Control activity (hoạt động kiểm soát) | Công việc thực tế được thực hiện để đáp ứng yêu cầu | Quản lý gửi yêu cầu, chủ sở hữu dữ liệu phê duyệt, IT cấp quyền và lưu nhật ký. |
| Policy (chính sách) | Định hướng và nguyên tắc bắt buộc ở cấp tổ chức | Tổ chức chỉ cấp quyền truy cập theo nhu cầu công việc và thẩm quyền. |
| Standard (tiêu chuẩn nội bộ) | Quy định mức hoặc cấu hình cụ thể cần tuân thủ | Tài khoản quản trị phải sử dụng xác thực đa yếu tố và định danh riêng. |
| Procedure (quy trình) | Trình tự, vai trò và bước thực hiện | Các bước yêu cầu, phê duyệt, cấp, rà soát và thu hồi quyền. |
| Guideline (hướng dẫn) | Khuyến nghị cách thực hiện hoặc lựa chọn | Gợi ý thiết kế nhóm quyền và cách rà soát quyền hiệu quả. |
| Evidence (bằng chứng) | Thông tin chứng minh kiểm soát được thiết kế hoặc vận hành | Phiếu phê duyệt, danh sách quyền, nhật ký và biên bản rà soát. |

Một chính sách có thể chứa nhiều control statement. Một control statement có thể được thực hiện bởi nhiều hoạt động hoặc công nghệ. Ngược lại, một hoạt động kiểm soát có thể hỗ trợ nhiều tuyên bố nếu có thể chứng minh đáp ứng từng yêu cầu. Không nên xem việc có tài liệu hoặc cấu hình là bằng chứng đầy đủ nếu chưa xác minh việc vận hành thực tế.

## 3. Thành phần của một control statement tốt

Không có một mẫu câu duy nhất phù hợp với mọi tổ chức. Tuy vậy, một tuyên bố có thể kiểm tra thường cần thể hiện những thành phần sau, tùy mức độ phù hợp.

| Thành phần | Nội dung cần làm rõ | Câu hỏi gợi ý |
|---|---|---|
| Hành động hoặc trạng thái bắt buộc | Điều gì phải được thực hiện hoặc duy trì? | Phải phê duyệt, mã hóa, giám sát, rà soát hay lưu giữ điều gì? |
| Đối tượng được bảo vệ | Dữ liệu, hệ thống, tài khoản, dịch vụ hoặc hoạt động nào? | Kiểm soát áp dụng cho tài sản nào? |
| Phạm vi áp dụng | Đơn vị, môi trường, loại dữ liệu, người dùng hoặc bên thứ ba nào? | Có bao gồm hệ thống thử nghiệm, tài khoản dịch vụ và nhà cung cấp không? |
| Chủ thể chịu trách nhiệm | Ai sở hữu, phê duyệt, thực hiện và giám sát? | Ai chịu trách nhiệm cuối cùng và ai thực hiện công việc? |
| Điều kiện hoặc tần suất | Khi nào, bao lâu một lần hoặc trong trường hợp nào? | Theo sự kiện, liên tục, hằng tháng hay khi thay đổi? |
| Tiêu chí hoặc ngưỡng | Mức nào được xem là đáp ứng? | Cần đạt ngưỡng, thời hạn hoặc điều kiện nào? |
| Bằng chứng | Dữ liệu nào cho phép xác minh? | Nhật ký, phê duyệt, báo cáo hay kết quả kiểm thử nào được lưu? |
| Ngoại lệ và leo thang | Trường hợp không thể đáp ứng được xử lý ra sao? | Ai phê duyệt ngoại lệ, thời hạn và biện pháp bù trừ là gì? |

Không phải tuyên bố nào cũng cần chứa tất cả chi tiết trên trong một câu. Có thể đặt một yêu cầu ngắn trong thư viện kiểm soát và liên kết đến tiêu chuẩn hoặc quy trình quy định tần suất, ngưỡng, người thực hiện và bằng chứng. Điều quan trọng là các chi tiết cần thiết phải được xác định ở đâu đó và có thể truy xuất.

### Cấu trúc câu gợi ý

Một cấu trúc hữu ích là:

> [Chủ thể chịu trách nhiệm] phải [hành động hoặc duy trì trạng thái] đối với [đối tượng/phạm vi], theo [điều kiện hoặc tần suất], bảo đảm [tiêu chí hoặc kết quả], và lưu [bằng chứng] theo quy định.

Ví dụ:

> Chủ sở hữu hệ thống phải bảo đảm quyền truy cập đặc quyền vào môi trường sản xuất được phê duyệt trước khi cấp, gắn với danh tính cá nhân, được rà soát theo chu kỳ đã quy định và có nhật ký để truy xuất.

Cấu trúc này giúp người viết kiểm tra câu có nêu rõ ai làm gì, với đối tượng nào và kết quả nào cần được chứng minh. Nếu một chi tiết thay đổi thường xuyên theo công nghệ, có thể đặt nó trong tiêu chuẩn kỹ thuật được liên kết thay vì đưa vào câu chính.

## 4. Nguyên tắc viết control statement

### Rõ ràng và không mơ hồ

Sử dụng động từ có thể hiểu và kiểm tra như “phải phê duyệt”, “phải mã hóa”, “phải ghi nhận”, “phải rà soát” hoặc “phải thu hồi”. Hạn chế các từ không xác định được tiêu chí như “đầy đủ”, “phù hợp”, “thường xuyên”, “kịp thời” hoặc “an toàn” nếu không có định nghĩa đi kèm.

Ví dụ, “quyền truy cập cần được kiểm tra thường xuyên” không xác định ai kiểm tra và khi nào. Có thể viết: “Chủ sở hữu dữ liệu phải rà soát danh sách quyền truy cập ít nhất theo chu kỳ được quy định và sau các thay đổi nhân sự hoặc vai trò có ảnh hưởng; kết quả rà soát và hành động thu hồi quyền phải được lưu lại.” Chu kỳ cụ thể được tổ chức xác định theo mức độ rủi ro và yêu cầu áp dụng.

### Có thể kiểm chứng

Người đánh giá cần có cách xác định yêu cầu đã được đáp ứng hay chưa. Câu “nhân viên phải nhận thức về an toàn thông tin” khó kiểm tra nếu không xác định hoạt động hoặc kết quả. Tuyên bố có thể yêu cầu nhân viên thuộc phạm vi hoàn thành đào tạo theo chương trình, được kiểm tra mức độ hiểu biết và có hồ sơ hoàn thành. Nếu mục tiêu là thay đổi hành vi, tổ chức nên bổ sung phép đo phù hợp thay vì chỉ đếm lượt tham dự.

### Phù hợp với rủi ro và phạm vi

Tuyên bố cần giải quyết rủi ro đã xác định và áp dụng cho đúng tài sản, quy trình hoặc môi trường. Không nên áp dụng một mức kiểm soát giống nhau cho mọi hệ thống nếu tác động và yêu cầu khác nhau. Tuy nhiên, việc loại trừ một tài sản hoặc nhóm người dùng phải có căn cứ, được phê duyệt và được ghi nhận.

### Khả thi và có thể vận hành

Yêu cầu phải phù hợp với năng lực, công nghệ, quy trình và nguồn lực của tổ chức. Nếu tuyên bố yêu cầu rà soát thủ công hàng ngày hàng nghìn tài khoản mà không có nhân lực hoặc công cụ hỗ trợ, kiểm soát có thể chỉ tồn tại trên giấy. Cần xác định khả năng tự động hóa, phân vai và cách xử lý ngoại lệ.

### Nhất quán và không trùng lặp không cần thiết

Từ ngữ, thuật ngữ, vai trò và cách xác định phạm vi cần nhất quán giữa các tuyên bố. Nếu nhiều tuyên bố cùng yêu cầu ghi nhật ký nhưng quy định thời hạn, quyền truy cập hoặc phạm vi khác nhau, cần giải thích mối quan hệ để tránh xung đột.

### Bền vững trước thay đổi kỹ thuật

Control statement nên mô tả kết quả hoặc yêu cầu cần bảo đảm thay vì phụ thuộc vào tên sản phẩm cụ thể. Ví dụ, “mọi tài khoản quản trị phải sử dụng sản phẩm X” dễ lỗi thời khi tổ chức thay công nghệ. Có thể viết yêu cầu về xác thực mạnh, định danh riêng, quản lý phiên và ghi nhật ký; cấu hình kỹ thuật cụ thể được đặt trong tiêu chuẩn triển khai.

## 5. Quy trình xây dựng control statement

Có thể thực hiện theo bảy bước để bảo đảm tuyên bố có căn cứ và sử dụng được.

### Bước 1: Xác định mục tiêu và rủi ro cần xử lý

Làm rõ mục tiêu kinh doanh, tài sản, kịch bản rủi ro và tác động. Xác định kiểm soát cần ngăn ngừa, phát hiện hay khắc phục điều gì. Không bắt đầu bằng cách sao chép một câu từ tiêu chuẩn khi chưa hiểu rủi ro và phạm vi của tổ chức.

### Bước 2: Xác định nguồn yêu cầu

Xem xét chính sách nội bộ, yêu cầu pháp lý, hợp đồng, tiêu chuẩn, hướng dẫn chuyên ngành và quyết định quản trị. Ghi rõ nguồn, điều kiện áp dụng và phiên bản hoặc ngày hiệu lực để có thể truy xuất. Nếu chưa chắc nghĩa vụ có áp dụng, cần xác minh với chức năng chuyên môn.

### Bước 3: Xác định phạm vi và chủ sở hữu

Chỉ rõ loại tài sản, dữ liệu, hệ thống, đơn vị, người dùng, môi trường và bên thứ ba nằm trong phạm vi. Xác định chủ sở hữu kiểm soát, người thực hiện và người có thẩm quyền phê duyệt. Cần xem xét các bản sao dữ liệu, tài khoản dịch vụ, truy cập từ xa và hệ thống phụ thuộc.

### Bước 4: Viết yêu cầu ở cấp độ phù hợp

Diễn đạt trạng thái hoặc hành động bắt buộc bằng ngôn ngữ rõ ràng. Giữ phần tuyên bố ổn định và đưa chi tiết thay đổi theo công nghệ vào tiêu chuẩn hoặc quy trình liên kết. Tránh gộp nhiều yêu cầu độc lập vào một câu nếu chúng có chủ sở hữu, tần suất hoặc bằng chứng khác nhau.

### Bước 5: Xác định tiêu chí vận hành và bằng chứng

Chỉ rõ cách thực hiện, thời điểm, tần suất, ngưỡng, nguồn dữ liệu và hồ sơ cần lưu. Xác định cách xử lý trường hợp không đáp ứng. Các chi tiết này có thể nằm trong tài liệu hỗ trợ, nhưng phải có liên kết rõ đến control statement.

### Bước 6: Rà soát và phê duyệt

Chủ sở hữu nghiệp vụ, an toàn thông tin, công nghệ, pháp chế, quyền riêng tư và tuân thủ rà soát theo phạm vi liên quan. Kiểm tra tính rõ ràng, khả thi, không mâu thuẫn, khả năng đo lường và sự phù hợp với rủi ro. Người có thẩm quyền phê duyệt theo quy trình quản lý chính sách và kiểm soát.

### Bước 7: Triển khai, đánh giá và cập nhật

Phân công thực hiện, thông báo yêu cầu, tích hợp vào quy trình và thu thập bằng chứng. Đánh giá thiết kế và hiệu quả vận hành, theo dõi ngoại lệ, phát hiện kiểm toán và thay đổi bối cảnh. Cập nhật tuyên bố khi rủi ro, yêu cầu hoặc phạm vi thay đổi.

## 6. Ví dụ control statement theo nhóm kiểm soát

Các ví dụ dưới đây minh họa cách chuyển mục tiêu thành yêu cầu có thể kiểm tra. Đây không phải bộ câu chữ bắt buộc dùng cho mọi tổ chức; phạm vi, tần suất, ngưỡng và bằng chứng phải được điều chỉnh theo đánh giá rủi ro và nghĩa vụ áp dụng.

| Nhóm kiểm soát | Ví dụ control statement | Bằng chứng có thể kiểm tra |
|---|---|---|
| Quản lý danh tính | Tài khoản người dùng phải gắn với một danh tính được xác định, được cấp theo nhu cầu công việc và được thu hồi khi không còn căn cứ truy cập. | Danh sách tài khoản, yêu cầu cấp quyền, hồ sơ nhân sự nghỉ việc và nhật ký thu hồi. |
| Truy cập đặc quyền | Quyền quản trị vào hệ thống trọng yếu phải được phê duyệt, giới hạn theo nhiệm vụ, xác thực mạnh và ghi nhật ký phiên truy cập. | Danh sách tài khoản đặc quyền, phê duyệt, cấu hình xác thực và nhật ký phiên. |
| Phân loại dữ liệu | Tập dữ liệu thuộc phạm vi phải được phân loại theo tiêu chí của tổ chức và có chủ sở hữu chịu trách nhiệm xác nhận. | Danh mục dữ liệu, nhãn phân loại và quyết định của chủ sở hữu. |
| Mã hóa | Dữ liệu thuộc nhóm cần bảo vệ bằng mật mã phải được mã hóa khi lưu trữ hoặc truyền theo tiêu chuẩn kỹ thuật đã phê duyệt. | Cấu hình mã hóa, danh mục luồng dữ liệu và hồ sơ quản lý khóa. |
| Sao lưu và khôi phục | Dữ liệu và hệ thống trọng yếu phải được sao lưu theo yêu cầu khôi phục đã phê duyệt; khả năng khôi phục phải được kiểm thử và ghi nhận. | Lịch sao lưu, báo cáo tác vụ, biên bản kiểm thử và kết quả khôi phục. |
| Quản lý thay đổi | Thay đổi có ảnh hưởng đến hệ thống sản xuất phải được đánh giá, phê duyệt, kiểm thử và ghi nhận trước khi triển khai, trừ quy trình khẩn cấp được kiểm soát riêng. | Phiếu thay đổi, kết quả kiểm thử, phê duyệt và nhật ký triển khai. |
| Quản lý lỗ hổng | Lỗ hổng trên tài sản thuộc phạm vi phải được ghi nhận, ưu tiên theo mức rủi ro và xử lý trong thời hạn do tổ chức quy định. | Kết quả quét, hồ sơ lỗ hổng, mức ưu tiên, ngoại lệ và bằng chứng khắc phục. |
| Ghi nhật ký | Hoạt động bảo mật và thay đổi quan trọng phải được ghi nhận, bảo vệ khỏi sửa đổi trái phép và lưu theo thời hạn đã xác định. | Cấu hình logging, nhật ký, quyền truy cập và hồ sơ rà soát. |
| Ứng phó sự cố | Sự cố an toàn thông tin phải được tiếp nhận, phân loại, chuyển cấp và xử lý theo quy trình đã phê duyệt; quyết định và bằng chứng xử lý phải được lưu. | Hồ sơ sự cố, mốc thời gian, quyết định, thông báo và báo cáo sau sự cố. |
| Nhà cung cấp | Nhà cung cấp có quyền truy cập hoặc xử lý dữ liệu trọng yếu phải được đánh giá rủi ro và có điều khoản bảo mật, trách nhiệm sự cố và điều kiện kết thúc dịch vụ phù hợp. | Hồ sơ thẩm định, hợp đồng, danh sách nhà thầu phụ và đánh giá định kỳ. |

Một tuyên bố có thể được chia thành nhiều câu nếu các yêu cầu có mục đích hoặc cách kiểm tra khác nhau. Ví dụ, yêu cầu xác thực mạnh và yêu cầu ghi nhật ký phiên quản trị có thể được quản lý thành hai kiểm soát liên kết để mỗi kiểm soát có chủ sở hữu và bằng chứng riêng.

## 7. Đánh giá chất lượng control statement

Trước khi phê duyệt, người rà soát nên kiểm tra tuyên bố theo các tiêu chí sau:

| Tiêu chí | Dấu hiệu đạt | Dấu hiệu cần sửa |
|---|---|---|
| Rõ yêu cầu | Nêu hành động hoặc trạng thái có thể hiểu thống nhất | Dùng các từ như “đảm bảo an toàn” mà không giải thích |
| Rõ phạm vi | Xác định đối tượng, đơn vị hoặc môi trường | Không rõ hệ thống hay loại dữ liệu nào được bao phủ |
| Có trách nhiệm | Xác định vai trò chịu trách nhiệm hoặc liên kết đến ma trận vai trò | Dùng câu bị động khiến không rõ ai thực hiện |
| Có thể kiểm tra | Có tiêu chí và bằng chứng phù hợp | Không thể xác định điều kiện đạt hoặc không đạt |
| Phù hợp rủi ro | Xử lý đúng kịch bản và mức tác động | Kiểm soát không liên quan hoặc quá mức so với rủi ro |
| Khả thi | Có quy trình, nguồn lực và khả năng vận hành | Yêu cầu không thể thực hiện trong môi trường thực tế |
| Nhất quán | Không xung đột với chính sách và kiểm soát khác | Có định nghĩa, tần suất hoặc phạm vi mâu thuẫn |
| Duy trì được | Không phụ thuộc không cần thiết vào sản phẩm cụ thể | Phải sửa câu mỗi khi thay phiên bản hoặc nhà cung cấp |

### Ví dụ chỉnh sửa câu chưa tốt

**Câu chưa tốt:** “Hệ thống phải được bảo vệ thường xuyên.”

Vấn đề: không xác định hệ thống, loại bảo vệ, người chịu trách nhiệm, tần suất hay bằng chứng.

**Câu rõ hơn:** “Chủ sở hữu hệ thống phải bảo đảm các bản vá bảo mật áp dụng cho hệ thống thuộc phạm vi được đánh giá theo mức độ rủi ro, triển khai trong thời hạn quy định hoặc có ngoại lệ được phê duyệt; trạng thái bản vá và bằng chứng xử lý phải được lưu trong hệ thống quản lý lỗ hổng.”

**Câu chưa tốt:** “Nhân viên không được truy cập dữ liệu trái phép.”

Vấn đề: đây là nguyên tắc đúng nhưng thiếu cơ chế quản trị.

**Câu rõ hơn:** “Quyền truy cập dữ liệu thuộc phạm vi phải được cấp dựa trên vai trò và nhu cầu công việc, được phê duyệt bởi người có thẩm quyền, rà soát theo chu kỳ quy định và thu hồi khi nhu cầu truy cập kết thúc; yêu cầu và kết quả xử lý phải được lưu.”

## 8. Ánh xạ control statement với tiêu chuẩn và hướng dẫn

Tổ chức thường tham chiếu các tiêu chuẩn, khuôn khổ và hướng dẫn để thiết kế hệ thống kiểm soát. Những tài liệu này có thể mô tả yêu cầu ở mức nguyên tắc, mục tiêu hoặc biện pháp tham khảo. Tổ chức cần chuyển nội dung phù hợp thành control statement nội bộ để xác định ai phải làm gì và bằng chứng nào cần có trong bối cảnh của mình.

### Vì sao cần ánh xạ?

- Giúp chứng minh yêu cầu từ nhiều nguồn được đáp ứng bởi những kiểm soát nào.
- Giảm trùng lặp khi nhiều tiêu chuẩn có yêu cầu tương tự.
- Nhận diện yêu cầu bổ sung hoặc khoảng trống chưa được bao phủ.
- Hỗ trợ kiểm toán và đánh giá tuân thủ theo từng nguồn.
- Duy trì liên kết khi tiêu chuẩn, chính sách hoặc kiểm soát thay đổi.

### Cấu trúc ma trận ánh xạ

| Nguồn yêu cầu | Tham chiếu | Control statement nội bộ | Chủ sở hữu | Bằng chứng | Trạng thái |
|---|---|---|---|---|---|
| Chính sách quản lý truy cập | Nguyên tắc quyền tối thiểu | Quyền truy cập phải được phê duyệt theo nhu cầu và giới hạn theo vai trò. | Chủ sở hữu dữ liệu / hệ thống | Yêu cầu truy cập, danh sách quyền và rà soát | Đang triển khai |
| Yêu cầu bảo vệ dữ liệu | Phân loại và bảo vệ dữ liệu nhạy cảm | Dữ liệu thuộc nhóm bảo vệ cao phải được xử lý theo yêu cầu mã hóa, truy cập và lưu giữ đã phê duyệt. | Data owner | Hồ sơ phân loại, cấu hình và nhật ký | Cần xác minh |
| Quy trình ứng phó sự cố | Tiếp nhận và chuyển cấp | Sự cố phải được phân loại, chuyển cấp và lưu quyết định theo quy trình đã phê duyệt. | Incident manager | Hồ sơ sự cố và mốc thời gian | Đã vận hành |

Ma trận trên chỉ là ví dụ cấu trúc. Khi sử dụng trong tổ chức, cần ghi chính xác tên nguồn, phiên bản, điều khoản tham chiếu, điều kiện áp dụng, chủ sở hữu, trạng thái và bằng chứng. Không nên ghi “đã đáp ứng tiêu chuẩn” chỉ vì có một câu kiểm soát tương tự; cần kiểm tra nội dung, phạm vi và mức độ đáp ứng thực tế.

### Tránh ánh xạ một-một máy móc

Một control statement có thể hỗ trợ nhiều yêu cầu, và một yêu cầu có thể cần nhiều kiểm soát để đáp ứng. Ánh xạ phải dựa trên nội dung và mục đích, không chỉ dựa trên sự giống nhau của từ ngữ. Nếu một kiểm soát chỉ đáp ứng một phần, ma trận cần ghi rõ phần còn thiếu và hành động xử lý.

## 9. Chủ sở hữu, vận hành và bằng chứng kiểm soát

Một control statement chỉ hữu ích khi được giao cho người chịu trách nhiệm và tích hợp vào hoạt động. Tổ chức cần phân biệt các vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Chịu trách nhiệm về thiết kế, phạm vi, hiệu quả và việc duy trì kiểm soát. |
| Control operator | Thực hiện hoạt động kiểm soát theo quy trình và lịch đã quy định. |
| Data / system owner | Xác nhận giá trị nghiệp vụ, phạm vi tài sản và yêu cầu bảo vệ liên quan. |
| Information security / risk | Tư vấn phương pháp, đánh giá rủi ro, theo dõi và hỗ trợ kiểm tra. |
| Compliance / legal / privacy | Diễn giải nghĩa vụ và tư vấn yêu cầu áp dụng. |
| Internal audit / assurance | Đánh giá độc lập thiết kế và hiệu quả vận hành theo phạm vi được giao. |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần chú ý xung đột nhiệm vụ và yêu cầu độc lập. Người vận hành kiểm soát không nên tự xác nhận hiệu quả của chính công việc mình nếu cần một đánh giá độc lập.

### Bằng chứng thiết kế và bằng chứng vận hành

**Bằng chứng thiết kế** cho thấy kiểm soát được xây dựng phù hợp với rủi ro và yêu cầu. Ví dụ: chính sách, sơ đồ quy trình, ma trận vai trò, cấu hình được phê duyệt và tài liệu thiết kế.

**Bằng chứng vận hành** cho thấy kiểm soát đã thực sự được thực hiện trong khoảng thời gian được đánh giá. Ví dụ: phiếu phê duyệt, nhật ký, báo cáo rà soát quyền, kết quả kiểm thử, hồ sơ xử lý ngoại lệ và bằng chứng khắc phục.

Bằng chứng cần có nguồn gốc, thời điểm, phạm vi, người thực hiện và khả năng truy xuất. Ảnh chụp màn hình đơn lẻ có thể hữu ích nhưng thường chưa đủ nếu không xác định được hệ thống, thời điểm, người thực hiện và tính toàn vẹn của thông tin. Nên ưu tiên nguồn dữ liệu có thể truy xuất và kiểm chứng.

### Kiểm tra thiết kế và hiệu quả vận hành

Đánh giá thiết kế xem xét liệu kiểm soát có thể xử lý rủi ro theo yêu cầu nếu được thực hiện đúng hay không. Đánh giá vận hành xem xét kiểm soát có được thực hiện nhất quán, đúng thời điểm, bởi người có thẩm quyền và có kết quả phù hợp hay không.

Ví dụ, một tuyên bố yêu cầu rà soát quyền truy cập hằng quý có thể có quy trình và biểu mẫu được phê duyệt. Đây là bằng chứng thiết kế. Để đánh giá vận hành, cần kiểm tra các kỳ rà soát thực tế, danh sách tài khoản trong phạm vi, người phê duyệt, quyền bị thu hồi và bằng chứng xử lý ngoại lệ.

## 10. Điều chỉnh kiểm soát và quản lý ngoại lệ

Không phải mọi hệ thống đều có cùng kiến trúc hoặc mức rủi ro. Tổ chức có thể cần điều chỉnh cách triển khai để phù hợp bối cảnh, nhưng việc điều chỉnh không được làm mất mục tiêu bảo vệ hoặc vi phạm nghĩa vụ bắt buộc.

### Điều chỉnh theo phạm vi và rủi ro

Khi một control statement áp dụng cho nhiều loại hệ thống, tiêu chuẩn hỗ trợ có thể quy định mức thực hiện khác nhau theo mức độ quan trọng, loại dữ liệu, môi trường và khả năng phơi nhiễm. Ví dụ, hệ thống xử lý dữ liệu nhạy cảm có thể cần tần suất rà soát quyền cao hơn hệ thống công khai ít rủi ro.

Mọi cách áp dụng khác nhau cần có tiêu chí rõ, tránh quyết định tùy tiện theo từng nhóm. Việc loại trừ một hệ thống khỏi phạm vi phải dựa trên căn cứ, có người phê duyệt và được xem xét lại khi hệ thống thay đổi.

### Kiểm soát bù trừ

Nếu biện pháp chuẩn không thể triển khai do giới hạn kỹ thuật hoặc vận hành, tổ chức có thể xem xét kiểm soát bù trừ. Kiểm soát bù trừ cần xử lý cùng rủi ro hoặc đạt mức bảo vệ tương đương trong bối cảnh cụ thể. Cần đánh giá tính độc lập, độ bao phủ, độ tin cậy, khả năng vận hành và bằng chứng.

Ví dụ, một hệ thống cũ chưa hỗ trợ xác thực đa yếu tố có thể cần được đặt sau một cổng truy cập được bảo vệ, giới hạn mạng, sử dụng tài khoản định danh riêng và giám sát phiên. Đây chỉ là phương án cần đánh giá; tổ chức phải kiểm tra liệu biện pháp có thực sự giảm rủi ro đến mức chấp nhận được và có phù hợp với yêu cầu bắt buộc hay không.

### Quản lý ngoại lệ

Ngoại lệ là trường hợp được phép không đáp ứng một yêu cầu trong điều kiện và thời hạn xác định. Hồ sơ ngoại lệ cần có:

- Control statement và hệ thống hoặc hoạt động bị ảnh hưởng.
- Lý do, giới hạn kỹ thuật hoặc nguyên nhân nghiệp vụ.
- Rủi ro, tác động và nghĩa vụ liên quan.
- Kiểm soát bù trừ và rủi ro còn lại.
- Chủ sở hữu rủi ro, người đề xuất và người phê duyệt đúng thẩm quyền.
- Thời hạn hiệu lực, mốc khắc phục và điều kiện thu hồi ngoại lệ.
- Bằng chứng theo dõi và ngày xem xét lại.

Ngoại lệ không nên trở thành trạng thái mặc định hoặc kéo dài vô thời hạn. Khi hết hạn, hệ thống cần được đưa về trạng thái tuân thủ, ngoại lệ phải được phê duyệt lại theo quy trình hoặc rủi ro phải được chuyển cấp.

## 11. Quản lý vòng đời control statement

Control statement cần được quản lý như một phần của hệ thống governance, có phiên bản, chủ sở hữu và lịch sử thay đổi.

| Giai đoạn | Công việc chính | Hồ sơ cần lưu |
|---|---|---|
| Đề xuất | Xác định rủi ro, mục tiêu, nguồn yêu cầu và phạm vi | Đề xuất, hồ sơ rủi ro, tham chiếu nguồn |
| Soạn thảo | Viết câu yêu cầu, xác định chủ sở hữu và tiêu chí | Bản dự thảo và giải thích phạm vi |
| Rà soát | Kiểm tra tính rõ ràng, khả thi, nhất quán và nghĩa vụ | Ý kiến góp ý, đánh giá tác động và nội dung chỉnh sửa |
| Phê duyệt | Phê duyệt theo thẩm quyền và ngày hiệu lực | Quyết định, người phê duyệt và phiên bản |
| Triển khai | Cập nhật chính sách, tiêu chuẩn, quy trình, hệ thống và đào tạo | Kế hoạch triển khai, cấu hình và hồ sơ truyền thông |
| Giám sát | Thu thập chỉ số, bằng chứng, ngoại lệ và phát hiện | Báo cáo kiểm soát, kết quả kiểm tra và hành động |
| Rà soát | Đánh giá lại khi thay đổi hoặc theo chu kỳ | Biên bản rà soát và quyết định duy trì/sửa đổi |
| Ngừng áp dụng | Xác định kiểm soát thay thế và tác động liên quan | Phê duyệt ngừng, ánh xạ thay thế và lịch sử phiên bản |

Các sự kiện có thể kích hoạt rà soát gồm thay đổi pháp luật hoặc hợp đồng, sự cố, phát hiện kiểm toán, thay đổi công nghệ, chuyển nhà cung cấp, thay đổi mục tiêu kinh doanh hoặc kết quả đánh giá cho thấy kiểm soát không còn hiệu quả.

## 12. Tình huống thực hành: kiểm soát quyền truy cập dữ liệu khách hàng

Một doanh nghiệp bán lẻ lưu dữ liệu khách hàng trong CRM và một kho phân tích. Nhân viên kinh doanh cần xem thông tin liên hệ và lịch sử giao dịch; bộ phận hỗ trợ cần tra cứu để xử lý khiếu nại; nhóm phân tích cần dữ liệu tổng hợp; nhà cung cấp phần mềm có thể truy cập môi trường để hỗ trợ kỹ thuật.

### Xác định rủi ro và mục tiêu kiểm soát

Kịch bản rủi ro gồm nhân viên xem dữ liệu ngoài nhu cầu công việc, tài khoản nghỉ việc vẫn còn quyền, nhà cung cấp truy cập không được giám sát và dữ liệu được xuất ra tệp cá nhân. Tác động có thể gồm lộ thông tin, sử dụng sai mục đích, khiếu nại, chi phí xử lý và mất niềm tin.

Mục tiêu kiểm soát là bảo đảm dữ liệu khách hàng chỉ được truy cập theo nhu cầu và thẩm quyền, hoạt động truy cập có thể truy vết và quyền được thu hồi khi không còn cần thiết.

### Viết control statement

Một tuyên bố có thể là:

> Quyền truy cập dữ liệu khách hàng trong CRM và kho phân tích phải được cấp theo vai trò và nhu cầu công việc đã được xác nhận, phê duyệt bởi chủ sở hữu dữ liệu hoặc người được ủy quyền, giới hạn ở mức cần thiết và được rà soát theo chu kỳ quy định. Quyền phải được thu hồi khi nhân sự thay đổi vai trò hoặc chấm dứt công việc; mọi lần cấp, thay đổi và thu hồi quyền phải có hồ sơ truy xuất.

Một tuyên bố liên quan đến nhà cung cấp có thể là:

> Truy cập hỗ trợ của nhà cung cấp vào dữ liệu khách hàng phải được phê duyệt theo từng nhu cầu, giới hạn thời gian và phạm vi, sử dụng cơ chế xác thực được tổ chức chấp thuận và được ghi nhật ký để rà soát sau khi phiên hỗ trợ kết thúc.

### Triển khai và bằng chứng

Chủ sở hữu dữ liệu xác định vai trò và phê duyệt nhu cầu nghiệp vụ. Data steward hỗ trợ duy trì danh mục dữ liệu và quy tắc phân quyền. Nhóm IT cấp quyền theo yêu cầu hợp lệ và thu hồi khi có thay đổi. An toàn thông tin theo dõi nhật ký và đánh giá rủi ro; quyền riêng tư và pháp chế tư vấn điều kiện xử lý và chia sẻ dữ liệu.

Bằng chứng có thể gồm ma trận vai trò, phiếu yêu cầu, phê duyệt, danh sách quyền, kết quả rà soát, nhật ký truy cập, hồ sơ phiên hỗ trợ và biên bản thu hồi quyền. Người đánh giá cần đối chiếu danh sách nhân sự và tài khoản thực tế để xác minh tính đầy đủ của phạm vi.

### Đánh giá và cải tiến

Nếu kiểm tra phát hiện tài khoản nhà cung cấp vẫn có quyền truy cập sau khi hoàn thành hỗ trợ, tổ chức cần xác định nguyên nhân, mức độ phơi nhiễm, dữ liệu có thể đã bị truy cập và hiệu quả của biện pháp giám sát. Control owner lập hành động khắc phục, xác định thời hạn và kiểm tra lại. Nếu quy trình hiện tại không hỗ trợ thu hồi tự động, tổ chức có thể bổ sung quy trình kết thúc phiên, cảnh báo quyền tồn tại và rà soát độc lập.

## 13. Những sai lầm thường gặp

**Viết tuyên bố quá chung.** Những câu như “bảo vệ dữ liệu phù hợp” không cho biết phạm vi, hành động và tiêu chí. Cần làm rõ yêu cầu có thể kiểm tra.

**Biến control statement thành hướng dẫn cấu hình.** Câu chứa quá nhiều lệnh kỹ thuật cụ thể có thể lỗi thời khi thay sản phẩm. Giữ yêu cầu ở mức kết quả và đặt cấu hình trong tiêu chuẩn kỹ thuật.

**Gộp nhiều kiểm soát độc lập vào một câu.** Khi một câu bao gồm cấp quyền, mã hóa, sao lưu và ứng phó sự cố, việc xác định chủ sở hữu và kiểm tra trở nên khó. Nên tách theo mục đích và cách đánh giá.

**Không nêu phạm vi.** Câu “mọi tài khoản phải được rà soát” có thể bị hiểu khác nhau về tài khoản dịch vụ, tài khoản nhà cung cấp, tài khoản thử nghiệm và tài khoản khẩn cấp. Cần xác định phạm vi hoặc liên kết đến danh mục được quản lý.

**Dùng từ mơ hồ mà không có định nghĩa.** “Định kỳ”, “kịp thời” hoặc “phù hợp” cần được cụ thể hóa trong tuyên bố hoặc tài liệu liên kết.

**Không gắn với rủi ro.** Một kiểm soát được sao chép từ thư viện có thể không xử lý rủi ro của tổ chức. Cần xác định mục tiêu, kịch bản và lý do áp dụng.

**Coi tài liệu là bằng chứng vận hành.** Chính sách được phê duyệt chỉ chứng minh yêu cầu được thiết kế; cần hồ sơ thực tế để chứng minh kiểm soát được vận hành.

**Cho phép ngoại lệ không thời hạn.** Ngoại lệ cần chủ sở hữu, phê duyệt, biện pháp bù trừ, thời hạn và điều kiện xem xét lại.

## 14. Câu hỏi tự kiểm tra

1. Control statement khác control objective và control activity như thế nào?
2. Vì sao câu “hệ thống phải được bảo vệ thường xuyên” chưa phải là một control statement đủ tốt?
3. Hãy viết một control statement cho việc sao lưu và khôi phục dữ liệu trọng yếu.
4. Những thành phần nào cần được xác định để kiểm tra một tuyên bố kiểm soát?
5. Một control statement có thể ánh xạ với nhiều yêu cầu từ tiêu chuẩn hoặc hợp đồng không? Cần điều kiện gì để kết luận đáp ứng?
6. Phân biệt bằng chứng thiết kế và bằng chứng vận hành bằng một ví dụ.
7. Một hệ thống cũ không thể triển khai biện pháp chuẩn. Tổ chức cần đánh giá và phê duyệt kiểm soát bù trừ như thế nào?
8. Những sự kiện nào có thể kích hoạt việc rà soát hoặc cập nhật control statement?

## Kết luận

Control statement diễn đạt yêu cầu mà một kiểm soát phải đáp ứng để xử lý rủi ro và hỗ trợ mục tiêu an toàn thông tin. Tuyên bố có chất lượng cần rõ hành động, đối tượng, phạm vi, trách nhiệm và tiêu chí xác minh; được xây dựng từ rủi ro và nguồn yêu cầu phù hợp; liên kết với quy trình, bằng chứng và người sở hữu; đồng thời được rà soát, điều chỉnh và quản lý ngoại lệ trong suốt vòng đời. Khi các yêu cầu được viết nhất quán và có thể kiểm tra, tổ chức có cơ sở triển khai kiểm soát hiệu quả, theo dõi rủi ro còn lại và chứng minh trách nhiệm trước lãnh đạo, khách hàng và kiểm toán.
