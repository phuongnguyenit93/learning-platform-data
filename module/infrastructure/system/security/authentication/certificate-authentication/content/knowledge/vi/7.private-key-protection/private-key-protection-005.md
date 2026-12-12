# Xử lý mất khóa, nghi lộ khóa và xâm phạm thiết bị giữ khóa

Khóa riêng là bằng chứng mật mã cho phép chủ thể chứng minh quyền sử dụng danh tính gắn với chứng chỉ. Khi khóa riêng bị mất, nghi bị lộ hoặc thiết bị giữ khóa bị xâm phạm, tổ chức phải xem xét liệu một bên khác có thể sử dụng khóa để giả mạo chủ thể hay không. Phản ứng chậm có thể khiến chứng chỉ vẫn được relying party chấp nhận trong khi người không được phép đã có khả năng sử dụng khóa.

Ba tình huống này có liên quan nhưng cần được phân biệt. Mất khóa có thể làm chủ thể hợp pháp không còn khả năng sử dụng chứng chỉ, dù chưa có bằng chứng ai khác lấy được khóa. Nghi lộ khóa nghĩa là có dấu hiệu khóa có thể đã ra khỏi vùng kiểm soát, nhưng chưa đủ dữ liệu kết luận. Xâm phạm thiết bị giữ khóa có thể cho phép kẻ tấn công sử dụng khóa ngay cả khi khóa không thể xuất ra khỏi thiết bị. Vì vậy, không thể chỉ dựa vào việc khóa có xuất được hay không để đánh giá mức độ sự cố.

Bài học trình bày quy trình xử lý sự cố khóa riêng ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện mật mã, hệ điều hành hoặc nền tảng triển khai.

## Phân biệt mất khóa, nghi lộ khóa và xâm phạm thiết bị

| Tình huống | Mô tả | Rủi ro chính | Hướng xử lý ban đầu |
|---|---|---|---|
| Mất khóa | Khóa riêng hoặc phương tiện duy nhất chứa khóa không còn truy cập được | Chủ thể hợp pháp không thể chứng minh quyền sở hữu khóa; bản sao dự phòng có thể không tồn tại hoặc không dùng được | Xác định phạm vi mất, kiểm tra bản sao được phép và đánh giá khả năng khóa đã bị người khác tiếp cận |
| Nghi lộ khóa | Có dấu hiệu khóa, bản sao hoặc quyền sử dụng khóa đã bị truy cập trái phép | Người khác có thể tạo chữ ký hoặc thực hiện xác thực như chủ thể | Xem như sự cố bảo mật đang được điều tra; hạn chế sử dụng và đánh giá thu hồi theo mức rủi ro |
| Xâm phạm thiết bị giữ khóa | Thiết bị, máy chủ, token hoặc môi trường thực hiện thao tác khóa bị kiểm soát trái phép | Kẻ tấn công có thể yêu cầu thiết bị ký hoặc xác thực thay chủ thể, kể cả khi khóa không thể xuất ra | Cô lập thiết bị theo quy trình, bảo toàn bằng chứng và đánh giá mọi thao tác khóa trong thời gian bị ảnh hưởng |

Mất khả năng truy cập không đồng nghĩa khóa chắc chắn bị lộ. Ngược lại, khóa nằm trong phần cứng bảo vệ không đồng nghĩa an toàn nếu kẻ tấn công có thể điều khiển thiết bị hoặc gọi chức năng ký. Đánh giá sự cố cần xét cả tính bí mật của vật liệu khóa, quyền sử dụng khóa, trạng thái thiết bị, danh tính đã được xác thực và các hành động đã thực hiện.

## Nhận diện phạm vi và mức độ nghiêm trọng

Khi nhận báo cáo sự cố, trước tiên cần xác định khóa nào có thể bị ảnh hưởng và chứng chỉ nào phụ thuộc vào khóa đó. Một tổ chức có thể có nhiều loại khóa: khóa máy chủ, khóa máy khách, khóa thiết bị, khóa ký tài liệu, khóa mã hóa dữ liệu và khóa CA. Mức độ ảnh hưởng khác nhau rất lớn.

Các câu hỏi phân loại ban đầu gồm:

- Khóa thuộc cá nhân, thiết bị, workload, dịch vụ, tổ chức hay CA?
- Khóa dùng cho mục đích nào: xác thực, ký, mã hóa, ký mã phần mềm hay mục đích khác?
- Khóa có được dùng ở nhiều hệ thống, môi trường hoặc đối tác không?
- Thiết bị giữ khóa là thiết bị chuyên dụng, kho khóa phần mềm, hệ thống quản lý khóa hay phần cứng bảo vệ?
- Sự cố là mất phương tiện, mất bản sao, truy cập trái phép, mã độc, chiếm quyền quản trị hay nghi ngờ thao tác bất thường?
- Có dấu hiệu khóa đã được dùng để tạo chữ ký, xác thực hoặc thực hiện giao dịch không được phép không?
- Chứng chỉ còn hiệu lực không, CA nào phát hành và relying party nào cần nhận thông tin thu hồi?
- Có khóa khác, tài khoản quản trị hoặc thiết bị khác dùng chung quyền kiểm soát bị ảnh hưởng không?

Mức độ nghiêm trọng nên dựa trên khả năng lạm dụng và hậu quả, không chỉ dựa vào loại thiết bị. Một khóa xác thực workload có quyền truy cập rộng có thể gây ảnh hưởng lớn hơn một khóa thử nghiệm bị mất. Khóa CA hoặc khóa ký gốc có thể ảnh hưởng đến nhiều chứng chỉ hoặc đối tượng trong toàn miền tin cậy, nên thường cần mức ưu tiên cao nhất.

| Mức rủi ro gợi ý | Dấu hiệu | Hành động quản trị |
|---|---|---|
| Nghi vấn cần xác minh | Không tìm thấy khóa, chưa có dấu hiệu truy cập trái phép và thiết bị vẫn được kiểm soát | Mở hồ sơ, xác minh vị trí và bản sao được phép, rà soát nhật ký |
| Cao | Thiết bị thất lạc trong điều kiện không kiểm soát, có truy cập bất thường hoặc nghi lộ bản sao khóa | Hạn chế sử dụng, đánh giá thu hồi nhanh, điều tra các lần sử dụng khóa |
| Nghiêm trọng | Có bằng chứng khóa bị sao chép/sử dụng trái phép, thiết bị bị kiểm soát hoặc khóa có quyền rộng | Kích hoạt ứng phó sự cố, cô lập phạm vi, thu hồi/thay khóa và thông báo bên phụ thuộc |
| Tối khẩn cấp | Khóa CA, khóa gốc hoặc khóa có thể làm giả mạo diện rộng bị xâm phạm | Kích hoạt quy trình khủng hoảng PKI, phối hợp CA và relying party, đánh giá toàn bộ miền tin cậy |

Đây là phân loại tham khảo. Tổ chức cần định nghĩa ngưỡng, quyền quyết định và thời gian phản hồi theo mô hình đe dọa cùng yêu cầu vận hành của mình.

## Quy trình phản ứng sự cố

Một quy trình có thể chia thành các giai đoạn: tiếp nhận, khoanh vùng, quyết định tin cậy, thay thế, khôi phục và rà soát sau sự cố. Các bước có thể diễn ra song song khi cần, nhưng phải có người điều phối và ghi nhận quyết định.

```mermaid
flowchart TD
    A[Phát hiện mất khóa hoặc nghi xâm phạm] --> B[Ghi nhận sự cố và xác định khóa/chứng chỉ]
    B --> C[Đánh giá phạm vi, mục đích và mức rủi ro]
    C --> D[Khoanh vùng thiết bị và hạn chế sử dụng khóa]
    D --> E{Có nguy cơ khóa bị dùng trái phép?}
    E -- Có --> F[Phối hợp CA và relying party để thu hồi hoặc vô hiệu hóa tin cậy]
    E -- Chưa rõ --> G[Điều tra nhanh và áp dụng biện pháp phòng ngừa theo chính sách]
    F --> H[Tạo khóa mới và cấp chứng chỉ thay thế]
    G --> H
    H --> I[Triển khai, xác minh và cập nhật phụ thuộc]
    I --> J[Theo dõi, đóng sự cố và rút kinh nghiệm]
```

### 1. Tiếp nhận và bảo toàn thông tin

Ghi nhận thời điểm phát hiện, người báo cáo, hệ thống liên quan, định danh khóa/chứng chỉ và những gì đã quan sát. Lưu các dấu vết sẵn có như nhật ký truy cập, nhật ký sử dụng khóa, cảnh báo bảo mật, lịch sử thay đổi quyền, thông tin thiết bị và các sự kiện xác thực bất thường.

Không xóa thiết bị, khởi tạo lại hệ thống hoặc xóa nhật ký chỉ để làm cho môi trường “sạch” trước khi đánh giá. Nếu cần cô lập, thực hiện theo quy trình ứng phó để hạn chế thay đổi bằng chứng. Khi có nguy cơ đang bị khai thác, bảo vệ hệ thống và giảm thiệt hại được ưu tiên, đồng thời ghi nhận những hành động đã thực hiện và dữ liệu có thể bị thay đổi.

### 2. Xác định khóa và các phụ thuộc

Liên kết sự cố với fingerprint chứng chỉ, serial number, issuer, Subject/SAN, mục đích khóa, vị trí lưu trữ và chủ sở hữu. Xác định các endpoint, dịch vụ, thiết bị, đối tác và quy trình đang sử dụng khóa hoặc chứng chỉ đó. Với khóa dùng chung, phạm vi có thể rộng hơn một máy chủ hay một tài khoản.

Kiểm tra xem chứng chỉ có nằm trong chuỗi CA nào, có chứng chỉ thay thế hay không, cơ chế thu hồi nào được relying party sử dụng và việc thay khóa có yêu cầu cập nhật cấu hình ở nhiều nơi không. Nếu khóa là khóa CA, cần xác định các chứng chỉ cấp dưới và các trust anchor hoặc chính sách tin cậy liên quan.

### 3. Khoanh vùng và hạn chế sử dụng

Mục tiêu là ngăn việc tiếp tục sử dụng khóa hoặc thiết bị theo cách có thể gây thiệt hại. Biện pháp cụ thể tùy môi trường và có thể bao gồm:

- Hạn chế hoặc tạm dừng quyền truy cập vào thiết bị, kho khóa hoặc dịch vụ có khả năng bị xâm phạm.
- Ngừng cấp yêu cầu ký mới từ thiết bị bị nghi ngờ cho đến khi đánh giá được tính toàn vẹn.
- Cô lập thiết bị hoặc workload theo quy trình vận hành, bảo toàn bằng chứng cần thiết.
- Thu hồi quyền của tài khoản quản trị, credential hoặc phiên có thể đã bị chiếm đoạt.
- Chặn việc triển khai hoặc sử dụng chứng chỉ liên quan trong các hệ thống có thể kiểm soát.
- Thông báo cho đội vận hành, chủ sở hữu dịch vụ, nhóm PKI và bộ phận ứng phó sự cố theo mức độ.

Không phải mọi tình huống mất khóa đều cần tắt toàn bộ dịch vụ. Quyết định phải cân nhắc nguy cơ mạo danh, tác động nếu ngừng dịch vụ và khả năng chuyển sang một khóa hoặc danh tính thay thế an toàn. Nếu có bằng chứng khóa đang bị lạm dụng, ngăn hành động trái phép và thu hồi tin cậy có thể quan trọng hơn duy trì khả năng xác thực bằng khóa cũ.

### 4. Quyết định thu hồi hoặc thay thế

Nếu khóa có thể đã bị lộ hoặc thiết bị bị kiểm soát, chứng chỉ gắn với khóa đó thường cần được đánh giá để thu hồi theo chính sách. Việc thu hồi thông báo rằng chứng chỉ không còn được tin cậy trước khi hết hạn tự nhiên. Cần phối hợp với CA phát hành và các relying party để thông tin trạng thái được cập nhật và được kiểm tra.

Nếu chỉ mất khả năng truy cập và có bằng chứng đáng tin cậy rằng khóa chưa bị tiếp cận, tổ chức vẫn có thể cần cấp chứng chỉ mới vì chủ thể không còn sử dụng được khóa cũ. Việc có thu hồi chứng chỉ cũ hay không phải dựa trên chính sách và khả năng kiểm soát rủi ro. Không được tự kết luận khóa an toàn chỉ vì chưa thấy dấu hiệu lạm dụng.

Thu hồi chứng chỉ không xóa được bản sao khóa riêng mà kẻ tấn công có thể đã lấy. Nó chỉ giúp relying party biết không nên tiếp tục chấp nhận chứng chỉ theo cơ chế trạng thái và chính sách của họ. Cần thay khóa, cập nhật hệ thống và kiểm tra xem chứng chỉ cũ còn được tin ở đâu.

### 5. Tạo khóa mới và cấp chứng chỉ thay thế

Khi thay thế, tạo khóa mới trong môi trường được kiểm soát và theo chính sách mật mã hiện hành. Không tái sử dụng khóa bị nghi xâm phạm chỉ để tránh thay đổi cấu hình. Khóa mới cần có quyền truy cập tối thiểu, mục đích sử dụng đúng và được bảo vệ theo mức độ quan trọng của chủ thể.

Quy trình cấp chứng chỉ thay thế phải xác minh lại các thuộc tính cần thiết: danh tính, quyền đăng ký, khóa công khai mới, SAN/Subject, Key Usage, EKU, thời hạn và CA được phép phát hành. Nếu sự cố làm thay đổi chủ sở hữu hoặc phạm vi dịch vụ, không được chỉ sao chép nguyên trạng chứng chỉ cũ mà không thẩm tra lại.

### 6. Triển khai, xác minh và khôi phục

Phân phối chứng chỉ mới qua kênh được kiểm soát, triển khai tại các điểm sử dụng, cập nhật cấu hình và xác minh từ góc nhìn của bên kết nối. Kiểm tra chuỗi tin cậy, định danh, trạng thái, quyền truy cập và hoạt động nghiệp vụ. Nếu có nhiều endpoint hoặc đối tác, cần theo dõi từng điểm cho đến khi hoàn tất.

Chỉ đóng phần công việc thay thế khi đã có bằng chứng khóa mới hoạt động đúng và các điểm sử dụng không còn dựa vào khóa cũ theo kế hoạch. Cập nhật danh mục chứng chỉ, quan hệ owner, hồ sơ sự cố và trạng thái thu hồi. Duy trì giám sát tăng cường trong khoảng thời gian phù hợp để phát hiện việc tiếp tục sử dụng khóa cũ hoặc hoạt động bất thường.

## Xử lý theo từng loại sự cố

### Mất khóa nhưng không có dấu hiệu bị lộ

Ví dụ: thiết bị lưu khóa bị hỏng hoặc phương tiện chứa khóa bị thất lạc trong khu vực kiểm soát. Trước tiên xác định có bản sao dự phòng hợp lệ hay không và bản sao đó được tạo, bảo vệ theo chính sách nào. Với khóa không thể khôi phục, chủ thể cần tạo cặp khóa mới và xin chứng chỉ thay thế.

Nếu phương tiện thất lạc có thể bị người khác tiếp cận, phải đánh giá như nghi lộ khóa. Nếu thiết bị hỏng vẫn nằm trong khu vực kiểm soát và có bằng chứng thiết bị chưa bị truy cập trái phép, rủi ro lộ khóa có thể thấp hơn nhưng vẫn cần lưu hồ sơ và thực hiện quy trình thay thế. Không tự tạo bản sao từ một bản lưu không rõ nguồn gốc hoặc không xác minh được tính toàn vẹn.

### Nghi lộ khóa riêng

Dấu hiệu có thể gồm khóa xuất hiện ở vị trí không được phép, bản sao lưu bị truy cập, quyền đọc kho khóa bất thường, hoạt động ký không được nhận diện hoặc thiết bị gửi yêu cầu xác thực ngoài dự kiến. Cần coi đây là sự cố có khả năng ảnh hưởng đến danh tính cho đến khi có kết luận.

Ưu tiên hạn chế sử dụng khóa, bảo toàn log, xác định khoảng thời gian có thể bị ảnh hưởng, tìm các hành động đã được ký hoặc xác thực và phối hợp CA để quyết định thu hồi. Sau đó tạo khóa mới, cấp chứng chỉ mới, thay thế tại các điểm sử dụng và rà soát quyền đã được cấp dựa trên danh tính cũ. Nếu khóa đã dùng để ký tài liệu hoặc giao dịch, cần đánh giá riêng tính hợp lệ của các chữ ký được tạo trong khoảng thời gian nghi vấn.

### Xâm phạm thiết bị giữ khóa

Một thiết bị có thể bảo vệ khóa khỏi việc xuất dữ liệu nhưng vẫn cho phép thực hiện thao tác mật mã thông qua giao diện được cấp quyền. Nếu kẻ tấn công chiếm quyền điều khiển thiết bị, tài khoản quản trị hoặc quy trình gọi khóa, họ có thể yêu cầu thiết bị ký hoặc xác thực mà không cần lấy được vật liệu khóa.

Vì vậy, điều tra phải xem xét cả nhật ký sử dụng khóa, danh tính gọi thao tác, quyền quản trị, firmware/phần mềm, cấu hình và các kết nối của thiết bị. Việc chỉ xác nhận “khóa không thể xuất khỏi phần cứng” không đủ để đóng sự cố. Cần đánh giá liệu thiết bị còn đáng tin để tiếp tục giữ khóa hay phải cô lập, phục hồi từ nguồn tin cậy và tạo khóa mới.

### Xâm phạm khóa CA

Sự cố khóa CA có phạm vi đặc biệt nghiêm trọng vì khóa có thể được dùng để ký chứng chỉ cho nhiều chủ thể. Phản ứng cần được điều phối bởi đơn vị chịu trách nhiệm PKI và nhóm ứng phó sự cố, đồng thời xem xét:

- CA nào và cấp nào trong chuỗi tin cậy bị ảnh hưởng.
- Khoảng thời gian khóa có thể bị sử dụng trái phép và các chứng chỉ phát hành trong khoảng đó.
- Chứng chỉ CA cấp dưới hoặc chứng chỉ đầu cuối nào cần thu hồi hoặc thay thế.
- Trust anchor nào cần được thay đổi hoặc phân phối lại theo kế hoạch.
- Relying party, đối tác và các hệ thống phụ thuộc nào cần nhận thông báo.
- Cách duy trì dịch vụ trong khi xây dựng lại miền tin cậy và cấp lại chứng chỉ.

Không nên tự ý xóa một CA khỏi trust store trên diện rộng khi chưa có kế hoạch chuyển đổi, vì hành động đó có thể làm gián đoạn nhiều dịch vụ. Tuy nhiên, nếu có bằng chứng khóa CA bị kiểm soát, việc tiếp tục tin cậy chuỗi đó có thể cho phép chứng chỉ giả được chấp nhận. Cần cân bằng tính liên tục với rủi ro và thực hiện theo kế hoạch ứng phó PKI đã được phê duyệt.

## Thu hồi, thông báo và cập nhật trạng thái tin cậy

CA phát hành chịu trách nhiệm xử lý yêu cầu thu hồi theo chính sách và công bố trạng thái phù hợp. Các relying party cần kiểm tra CRL, OCSP hoặc cơ chế trạng thái được cấu hình. Thời gian từ lúc yêu cầu thu hồi đến khi mọi bên phụ thuộc nhận biết có thể không tức thời; cache, chu kỳ cập nhật và chính sách kiểm tra ảnh hưởng đến cửa sổ rủi ro.

Khi thông báo sự cố, cung cấp đủ thông tin để các bên xác định chứng chỉ và hành động cần thiết: issuer, serial, fingerprint, Subject/SAN, thời điểm thu hồi có hiệu lực theo nguồn trạng thái, phạm vi sử dụng và chứng chỉ thay thế nếu đã có. Không gửi khóa riêng, bí mật xác thực hoặc dữ liệu điều tra nhạy cảm qua kênh không được bảo vệ.

Nếu chứng chỉ bị thu hồi nhưng vẫn còn được trình bày ở endpoint, dịch vụ có thể tiếp tục gây lỗi xác thực hoặc bị relying party không tuân thủ trạng thái chấp nhận. Vì vậy, cần tìm và gỡ chứng chỉ khỏi mọi vị trí sử dụng, đồng thời xác minh các bên phụ thuộc đã cập nhật trạng thái. Việc CA công bố thu hồi không tự động gỡ chứng chỉ khỏi cấu hình máy chủ hoặc thiết bị.

## Khôi phục khóa và bản sao dự phòng

Không phải mọi loại khóa đều nên được sao lưu hoặc khôi phục. Khóa riêng có thể được tạo không thể xuất (non-exportable) để giảm nguy cơ sao chép; một số khóa mã hóa dữ liệu cần có cơ chế phục hồi để tránh mất dữ liệu không thể khôi phục. Chính sách phải phân biệt mục đích khóa và hậu quả của việc mất khóa.

Nếu cho phép sao lưu, cần quy định:

- Loại khóa nào được phép sao lưu và lý do nghiệp vụ.
- Bản sao được mã hóa và bảo vệ bằng cơ chế kiểm soát độc lập như thế nào.
- Ai có quyền tạo, truy cập, khôi phục và phê duyệt việc khôi phục.
- Có yêu cầu nhiều người phê duyệt hoặc phân tách nhiệm vụ không.
- Bản sao được lưu ở đâu, thời hạn lưu và cách hủy an toàn.
- Việc khôi phục được kiểm thử ra sao và cách xác minh bản sao không bị thay đổi.
- Quy trình xử lý nếu chính hệ thống sao lưu hoặc khóa bảo vệ bản sao bị xâm phạm.

Sao lưu khóa ký xác thực có thể mở rộng khả năng mạo danh nếu bản sao bị truy cập trái phép. Ngược lại, mất khóa mã hóa dữ liệu có thể làm dữ liệu không thể giải mã. Cần đánh giá từng mục đích riêng, không áp dụng chính sách sao lưu giống nhau cho mọi khóa. Một bản sao dự phòng chỉ có giá trị khi có thể khôi phục đúng, được bảo vệ và được kiểm tra định kỳ.

## Bảo vệ thiết bị và quyền sử dụng khóa

Thiết bị giữ khóa có thể là phần cứng chuyên dụng, thiết bị đầu cuối, máy chủ, kho khóa phần mềm hoặc dịch vụ quản lý khóa. Bảo vệ vật liệu khóa là cần thiết nhưng phải kết hợp với bảo vệ toàn bộ đường sử dụng khóa.

Các biện pháp quản trị thường gồm:

- Kiểm soát truy cập vật lý và logic đến thiết bị.
- Xác thực mạnh cho quản trị viên và người yêu cầu thao tác khóa.
- Phân tách quyền quản trị thiết bị khỏi quyền yêu cầu ký hoặc xác thực.
- Giới hạn mục đích, số lượng và phạm vi thao tác khóa theo danh tính.
- Giám sát thao tác tạo, sử dụng, thay thế, sao lưu và hủy khóa.
- Quản lý cấu hình, bản cập nhật và tính toàn vẹn của thiết bị.
- Theo dõi hoạt động bất thường và thiết lập quy trình cô lập khi có dấu hiệu xâm phạm.
- Thực hiện kiểm tra định kỳ về quyền, chủ sở hữu và quan hệ giữa khóa với chứng chỉ.

Thiết bị bảo vệ phần cứng có thể giảm nguy cơ xuất khóa nhưng không loại bỏ rủi ro từ quyền quản trị bị chiếm đoạt, phần mềm điều khiển bị xâm phạm hoặc quy trình phê duyệt yếu. Đánh giá phải bao gồm cả nơi khóa được lưu và các chủ thể được phép yêu cầu thiết bị sử dụng khóa.

## Bằng chứng, nhật ký và điều tra sau sự cố

Hồ sơ sự cố cần cho phép tái dựng điều gì đã xảy ra, ai đã quyết định và chứng chỉ nào bị ảnh hưởng. Các dữ liệu hữu ích gồm:

- Thời điểm phát hiện và dòng thời gian các sự kiện.
- Danh tính khóa, fingerprint/serial của chứng chỉ, issuer và mục đích sử dụng.
- Chủ sở hữu, thiết bị, dịch vụ, môi trường và các phụ thuộc.
- Nhật ký truy cập thiết bị/kho khóa, yêu cầu ký và sự kiện xác thực.
- Thay đổi quyền, cấu hình, firmware/phần mềm và hoạt động quản trị.
- Quyết định khoanh vùng, thu hồi, thay khóa, thông báo và người phê duyệt.
- Bằng chứng triển khai khóa/chứng chỉ mới và xác nhận gỡ bỏ chứng chỉ cũ.
- Các giả thuyết đã xem xét, kết luận, điểm chưa xác định và hành động tiếp theo.

Giữ nguyên tính toàn vẹn của bằng chứng và giới hạn quyền truy cập vào hồ sơ điều tra. Không ghi khóa riêng hoặc bản sao bí mật vào ticket hay nhật ký. Khi cần phân tích sâu, dùng quy trình điều tra được phê duyệt và công cụ phù hợp; không tự thử xuất khóa hoặc sao chép dữ liệu nhạy cảm ra khỏi thiết bị.

## Các lỗi phản ứng thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ tìm khóa bị mất mà không đánh giá khả năng bị truy cập | Bỏ sót nguy cơ mạo danh từ bản sao hoặc thiết bị thất lạc | Phân biệt mất khả năng truy cập với nghi lộ khóa và điều tra cả hai |
| Tin rằng khóa non-exportable không thể bị lạm dụng | Kẻ tấn công có thể gọi thiết bị ký nếu chiếm quyền điều khiển | Kiểm tra danh tính gọi thao tác, quyền quản trị và nhật ký sử dụng |
| Chờ có bằng chứng chắc chắn mới khoanh vùng | Kéo dài thời gian kẻ tấn công có thể sử dụng khóa | Áp dụng biện pháp phòng ngừa theo mức rủi ro trong khi điều tra |
| Thu hồi nhưng không thay khóa | Chủ thể không còn chứng chỉ hợp lệ hoặc vẫn dùng khóa bị nghi xâm phạm | Tạo khóa mới, cấp chứng chỉ thay thế và triển khai |
| Cấp chứng chỉ mới nhưng quên endpoint cũ | Một số dịch vụ vẫn trình bày chứng chỉ hoặc khóa cũ | Kiểm kê tất cả điểm sử dụng và xác minh sau triển khai |
| Chỉ cập nhật CA, không thông báo relying party | Các hệ thống phụ thuộc có thể tiếp tục tin hoặc không biết trạng thái mới | Phối hợp cập nhật CRL/OCSP, cache, trust store và thông báo |
| Xóa thiết bị hoặc nhật ký quá sớm | Mất bằng chứng cần cho điều tra | Bảo toàn thông tin theo quy trình trước khi xử lý thiết bị |
| Khôi phục từ bản sao không rõ nguồn gốc | Có thể đưa khóa đã bị sửa đổi hoặc bị lộ trở lại sử dụng | Xác minh nguồn, tính toàn vẹn và quyền truy cập của bản sao |
| Dùng lại khóa bị nghi xâm phạm | Duy trì khả năng mạo danh | Tạo khóa mới trong môi trường tin cậy |
| Không rà soát quyền sau sự cố | Token, phiên hoặc quyền đã cấp có thể tiếp tục bị lạm dụng | Đánh giá và thu hồi credential, phiên, quyền hoặc giao dịch liên quan |

## Kiểm thử và diễn tập quy trình

Quy trình bảo vệ khóa cần được kiểm thử trước khi xảy ra sự cố thật. Có thể dùng diễn tập bàn giấy và môi trường thử nghiệm để xác nhận vai trò, thời gian phản hồi, luồng phê duyệt và khả năng thay thế.

Các tình huống nên kiểm thử:

1. **Mất thiết bị:** người dùng báo mất thiết bị chứa khóa; nhóm vận hành xác định chứng chỉ, owner, phạm vi và quyết định thu hồi/thay thế.
2. **Nghi lộ bản sao:** phát hiện bản sao lưu bị truy cập ngoài dự kiến; xác định khóa và chứng chỉ liên quan, bảo toàn log và đánh giá khả năng lạm dụng.
3. **Thiết bị bị kiểm soát:** tài khoản quản trị bị chiếm; xác định thao tác khóa trong thời gian nghi vấn và quyết định cô lập thiết bị.
4. **Khóa CA bị ảnh hưởng:** kiểm tra quy trình khủng hoảng PKI, liên hệ relying party và kế hoạch tái lập miền tin cậy.
5. **Thu hồi và thay thế:** kiểm tra thời gian công bố trạng thái, cập nhật endpoint, phân phối chứng chỉ mới và gỡ chứng chỉ cũ.
6. **Bản sao dự phòng:** xác minh chỉ người có thẩm quyền mới khôi phục được, bản sao có thể sử dụng và mọi hành động đều được ghi nhận.
7. **Khôi phục dịch vụ:** kiểm tra các hệ thống phụ thuộc, đối tác, thiết bị ngoại tuyến và các môi trường chưa đồng bộ.
8. **Đánh giá quyền sau sự cố:** rà soát phiên, credential, principal và hành động được thực hiện bằng danh tính có thể bị ảnh hưởng.

Đo lường thời gian phát hiện, thời gian khoanh vùng, thời gian thu hồi, thời gian cấp và triển khai khóa mới, tỷ lệ endpoint đã chuyển đổi và số hệ thống còn sử dụng chứng chỉ cũ. Sau diễn tập, cập nhật danh sách liên hệ, quyền phê duyệt, quy trình thông báo và các điểm thiếu trong kiểm kê.

## Tiêu chí review thiết kế bảo vệ khóa

Khi đánh giá hệ thống giữ và sử dụng khóa riêng, hãy xác nhận:

1. Mỗi khóa có chủ sở hữu, mục đích, chứng chỉ liên quan và mức độ quan trọng rõ ràng.
2. Vật liệu khóa được bảo vệ phù hợp; quyền sử dụng khóa được giới hạn và giám sát riêng.
3. Có quy trình báo mất, nghi lộ, xâm phạm thiết bị và khóa CA với người điều phối cùng quyền quyết định cụ thể.
4. Có thể xác định nhanh mọi dịch vụ, endpoint, đối tác và quy trình phụ thuộc vào khóa/chứng chỉ.
5. Quyết định thu hồi dựa trên rủi ro và có phối hợp với CA cùng relying party.
6. Khóa mới được tạo trong môi trường tin cậy, được thẩm tra và cấp chứng chỉ đúng chính sách.
7. Việc thay thế được xác minh ở mọi điểm sử dụng; khóa/chứng chỉ cũ được gỡ hoặc ngừng tin cậy theo kế hoạch.
8. Bản sao dự phòng, nếu được phép, có kiểm soát truy cập, phê duyệt, kiểm tra toàn vẹn và diễn tập khôi phục.
9. Bằng chứng điều tra được bảo toàn mà không làm lộ thêm khóa hoặc bí mật.
10. Có quy trình rà soát credential, phiên và quyền đã phát sinh từ danh tính có thể bị xâm phạm.

## Kết luận

Mất khóa, nghi lộ khóa và xâm phạm thiết bị giữ khóa đòi hỏi đánh giá riêng về khả năng truy cập vật liệu khóa, khả năng sử dụng khóa và phạm vi danh tính bị ảnh hưởng. Phản ứng cần xác định khóa/chứng chỉ cùng các phụ thuộc, bảo toàn bằng chứng, khoanh vùng, quyết định thu hồi, tạo khóa mới và xác minh thay thế trên mọi điểm sử dụng. Khóa không thể xuất khỏi phần cứng vẫn có thể bị lạm dụng nếu thiết bị hoặc quyền điều khiển bị chiếm. Một quy trình tốt kết hợp kiểm kê, chủ sở hữu rõ ràng, bảo vệ khóa, trạng thái thu hồi, quản lý bản sao dự phòng và diễn tập định kỳ để giảm cả nguy cơ mạo danh lẫn gián đoạn dịch vụ.
