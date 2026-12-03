# Hệ thống và dữ liệu thuộc phạm vi

## Phạm vi governance là gì?

Trong module `SECURITY_GOVERNANCE_RISK`, phạm vi governance xác định những gì tổ chức cần đưa vào cơ chế quản trị rủi ro an toàn thông tin: đơn vị và hoạt động nào, hệ thống nào, loại dữ liệu nào, con người và nhà cung cấp nào, cùng các kết nối và phụ thuộc liên quan. Phạm vi giúp tổ chức biết tài sản nào cần được nhận diện, ai chịu trách nhiệm, rủi ro nào cần đánh giá, kiểm soát nào cần áp dụng và bằng chứng nào phải được duy trì.

Một phạm vi được xác định tốt phải phản ánh cách dịch vụ thực sự hoạt động. Ranh giới không chỉ là danh sách máy chủ hoặc địa chỉ mạng. Một dịch vụ có thể chạy trên nền tảng đám mây, sử dụng nhà cung cấp định danh, kết nối API với đối tác, xử lý dữ liệu qua thiết bị đầu cuối và lưu bản sao trong hệ thống sao lưu. Nếu chỉ ghi nhận máy chủ ứng dụng, phần lớn đường đi của dữ liệu và các điểm có thể phát sinh rủi ro sẽ bị bỏ sót.

Phạm vi có thể được xác định ở nhiều cấp độ. Tổ chức có thể xác định phạm vi của chương trình quản trị an toàn thông tin toàn doanh nghiệp, một đơn vị kinh doanh, một dịch vụ trọng yếu, một hệ thống hoặc một lần đánh giá rủi ro cụ thể. Mỗi phạm vi cần nêu rõ mục đích và ranh giới. Một hệ thống nằm ngoài phạm vi của một cuộc đánh giá không có nghĩa hệ thống đó không quan trọng hoặc không cần được quản trị; nó có thể thuộc một phạm vi khác hoặc được xử lý thông qua mối phụ thuộc và giao diện với hệ thống đang đánh giá.

## 1. Xác định đối tượng thuộc phạm vi

Khi xác định phạm vi, cần xem xét toàn bộ thành phần góp phần cung cấp dịch vụ, xử lý thông tin hoặc có khả năng ảnh hưởng đến an toàn của dịch vụ. Các nhóm đối tượng thường gặp gồm:

| Nhóm | Thành phần cần xem xét | Ví dụ |
|---|---|---|
| Dịch vụ và quy trình nghiệp vụ | Hoạt động tạo ra giá trị, quy trình xử lý và các điểm ra quyết định | Đăng ký khách hàng, xử lý đơn hàng, thanh toán, hỗ trợ người dùng |
| Ứng dụng và phần mềm | Ứng dụng nội bộ, phần mềm thương mại, dịch vụ SaaS, API và thành phần tích hợp | CRM, cổng khách hàng, hệ thống quản lý nhân sự, dịch vụ gửi email |
| Hạ tầng và nền tảng | Máy chủ, máy ảo, container, nền tảng đám mây, mạng, thiết bị lưu trữ và thiết bị đầu cuối | Cụm Kubernetes, tài khoản cloud, máy trạm hỗ trợ, thiết bị mạng |
| Dữ liệu và thông tin | Dữ liệu nghiệp vụ, dữ liệu cá nhân, hồ sơ, cấu hình, log, bản sao và khóa | Hồ sơ khách hàng, giao dịch, nhật ký truy cập, bản sao lưu, khóa mã hóa |
| Danh tính và quyền truy cập | Tài khoản người dùng, tài khoản đặc quyền, tài khoản dịch vụ, cơ chế xác thực và kho bí mật | IdP, tài khoản quản trị, service account, API token, secret store |
| Con người và tổ chức | Chủ sở hữu, người vận hành, người dùng, nhà thầu và bên được ủy quyền | Nhân viên chăm sóc khách hàng, quản trị viên, nhóm hỗ trợ thuê ngoài |
| Nhà cung cấp và bên thứ ba | Đơn vị cung cấp, xử lý, lưu trữ, truyền tải hoặc hỗ trợ hệ thống và dữ liệu | Nhà cung cấp cloud, trung tâm dữ liệu, cổng thanh toán, đơn vị xử lý dữ liệu |
| Địa điểm và môi trường | Cơ sở vật lý, văn phòng, trung tâm dữ liệu, môi trường phát triển và vận hành | Văn phòng hỗ trợ, data center, môi trường production, staging và test |

Không phải thành phần nào cũng cần được quản lý với cùng mức chi tiết. Mức độ chi tiết nên tương xứng với mức độ quan trọng của dịch vụ, độ nhạy cảm của dữ liệu, quyền truy cập, khả năng gây ảnh hưởng và nghĩa vụ của tổ chức. Tuy vậy, các thành phần có thể tác động đáng kể đến tài sản thuộc phạm vi cần được nhận diện, kể cả khi chúng do bên thứ ba vận hành.

## 2. Bắt đầu từ dịch vụ và mục tiêu cần bảo vệ

Một cách thực tế để xác định phạm vi là bắt đầu từ dịch vụ hoặc mục tiêu nghiệp vụ mà tổ chức muốn bảo vệ, sau đó lần theo các thành phần cần thiết để cung cấp dịch vụ đó. Cách tiếp cận này giúp tránh việc chỉ kiểm kê những thiết bị mà một nhóm kỹ thuật đang trực tiếp quản lý.

Với mỗi dịch vụ, cần trả lời:

- Dịch vụ phục vụ ai và hỗ trợ mục tiêu nghiệp vụ nào?
- Quy trình nào tạo, nhận, sử dụng hoặc thay đổi thông tin?
- Dịch vụ cần những ứng dụng, nền tảng, mạng, thiết bị và danh tính nào để hoạt động?
- Dữ liệu nào được xử lý và dữ liệu đi qua những hệ thống hoặc tổ chức nào?
- Ai sở hữu dịch vụ, dữ liệu và các thành phần kỹ thuật?
- Nhà cung cấp hoặc bên thứ ba nào có thể truy cập, lưu trữ, xử lý hay làm gián đoạn dịch vụ?
- Nếu một thành phần ngừng hoạt động hoặc bị xâm nhập, dịch vụ và các mục tiêu liên quan sẽ bị ảnh hưởng ra sao?

Mục tiêu nghiệp vụ giúp xác định mức độ quan trọng. Chẳng hạn, hai ứng dụng cùng lưu tên và địa chỉ email có thể có mức độ quan trọng khác nhau nếu một ứng dụng phục vụ hoạt động nội bộ ít khẩn cấp, còn ứng dụng kia là kênh giao dịch chính của khách hàng. Phạm vi và chiều sâu đánh giá cần phản ánh bối cảnh đó.

## 3. Lập bản đồ luồng dữ liệu

Danh mục dữ liệu chỉ cho biết dữ liệu tồn tại ở đâu tại một thời điểm. Bản đồ luồng dữ liệu cho biết dữ liệu được tạo ra, di chuyển, biến đổi, sử dụng, chia sẻ, lưu giữ và xóa như thế nào. Đây là cơ sở quan trọng để nhận diện điểm tập trung dữ liệu, đường truyền, bên nhận dữ liệu và bản sao có thể bị bỏ sót.

Với mỗi loại dữ liệu quan trọng, cần xem xét vòng đời:

1. **Thu thập hoặc tạo lập:** dữ liệu được nhập từ người dùng, thiết bị, đối tác hay hệ thống khác?
2. **Truyền nhận:** dữ liệu đi qua mạng, API, hàng đợi, kênh truyền tệp hoặc kết nối của nhà cung cấp nào?
3. **Xử lý và sử dụng:** ứng dụng, nhân viên, dịch vụ tự động hoặc mô hình phân tích nào đọc hay thay đổi dữ liệu?
4. **Lưu trữ:** dữ liệu nằm trong cơ sở dữ liệu, kho đối tượng, tệp đính kèm, bộ nhớ đệm hoặc thiết bị nào?
5. **Chia sẻ:** dữ liệu được chuyển cho đơn vị nội bộ, đối tác, cơ quan có thẩm quyền hoặc nhà cung cấp nào?
6. **Sao lưu và lưu trữ dài hạn:** bản sao được tạo ở đâu, ai có quyền truy cập và thời hạn lưu giữ là bao lâu?
7. **Lưu trữ ngoại tuyến hoặc xuất dữ liệu:** có báo cáo tải xuống, bản trích xuất, tệp tạm hay bản sao trên thiết bị người dùng không?
8. **Xóa hoặc hủy:** dữ liệu được xóa khỏi hệ thống chính, bản sao, môi trường thử nghiệm và nhà cung cấp theo cách nào?

Không nên chỉ theo dõi dữ liệu nghiệp vụ chính. Metadata, nhật ký, bản ghi giám sát, dữ liệu chẩn đoán, cấu hình, khóa mã hóa, thông tin xác thực và dữ liệu sao lưu cũng có thể tiết lộ thông tin nhạy cảm hoặc cho phép truy cập hệ thống. Ví dụ, log có thể chứa địa chỉ email, mã định danh, thông tin phiên hoặc một phần nội dung yêu cầu; bản sao lưu có thể chứa dữ liệu đã bị xóa khỏi hệ thống chính.

Một bản đồ luồng dữ liệu tối thiểu nên ghi nguồn, đích, loại dữ liệu, mục đích, phương thức truyền, điểm lưu trữ, bên xử lý, biện pháp bảo vệ và chủ sở hữu. Với luồng quan trọng, cần ghi cả tần suất, khối lượng tương đối, vùng lưu trữ, thời gian lưu giữ và cách xử lý lỗi hoặc truyền lại. Bản đồ nên được cập nhật khi tích hợp, nhà cung cấp, loại dữ liệu hoặc kiến trúc thay đổi.

## 4. Nhận diện môi trường và bản sao thường bị bỏ sót

Một phạm vi chỉ mô tả môi trường production thường chưa đầy đủ. Môi trường phát triển, kiểm thử, staging, đào tạo, phân tích dữ liệu và hỗ trợ vận hành có thể chứa bản sao dữ liệu thật, thông tin xác thực hoặc quyền truy cập đến hệ thống chính.

Các vị trí cần kiểm tra bao gồm:

- Môi trường phát triển và kiểm thử, gồm máy cá nhân của lập trình viên, máy chủ CI/CD, kho mã nguồn, artifact registry và hệ thống quản lý lỗi.
- Bản sao cơ sở dữ liệu, snapshot, bản sao lưu, kho lưu trữ dài hạn và dữ liệu xuất phục vụ báo cáo.
- Tệp tải xuống, bảng tính, email, công cụ cộng tác, bộ nhớ đệm và thư mục chia sẻ.
- Log ứng dụng, log truy cập, dữ liệu telemetry, bản ghi phiên và hệ thống giám sát.
- Tài khoản dịch vụ, API key, token, chứng thư, khóa mã hóa và kho quản lý bí mật.
- Thiết bị đầu cuối, thiết bị di động, thiết bị hỗ trợ từ xa và các kết nối VPN hoặc truy cập đặc quyền.
- Tài khoản và tài nguyên trên nhiều vùng, nhiều tài khoản cloud, nhiều tenant hoặc nhiều nhà cung cấp.

Ví dụ, nhóm phát triển có thể dùng một bản sao dữ liệu khách hàng trong môi trường thử nghiệm để tái hiện lỗi. Nếu bản sao này không được nhận diện, dữ liệu có thể thiếu biện pháp che giấu, được cấp quyền rộng hơn hoặc lưu giữ lâu hơn môi trường chính. Khi xác định phạm vi, cần ghi nhận mục đích sử dụng, loại dữ liệu, quyền truy cập, biện pháp bảo vệ và thời hạn xóa của bản sao.

## 5. Xác định ranh giới và giao diện với hệ thống bên ngoài

Không phải hệ thống phụ thuộc nào cũng nằm dưới quyền quản trị trực tiếp của tổ chức. Tuy nhiên, hệ thống bên ngoài có thể nhận dữ liệu, cung cấp danh tính, xác thực giao dịch, truyền thông báo, lưu trữ bản sao hoặc cho phép nhân sự truy cập từ xa. Vì vậy, phạm vi cần ghi rõ ranh giới quản lý và giao diện với các bên liên quan.

Với mỗi phụ thuộc hoặc giao diện, nên xác định:

- Tên dịch vụ, hệ thống hoặc bên thứ ba và chức năng mà nó cung cấp.
- Dữ liệu hoặc lệnh được gửi và nhận; mức độ nhạy cảm và mục đích xử lý.
- Cách kết nối, xác thực, phân quyền, mã hóa và ghi nhận hoạt động.
- Chủ sở hữu quan hệ nhà cung cấp và người chịu trách nhiệm kỹ thuật.
- Cam kết dịch vụ, yêu cầu thông báo sự cố, hỗ trợ khôi phục và nghĩa vụ hợp đồng liên quan.
- Trách nhiệm của tổ chức và trách nhiệm của nhà cung cấp.
- Phương án dự phòng hoặc cách vận hành khi phụ thuộc không khả dụng.

Mô hình trách nhiệm chia sẻ đặc biệt quan trọng với dịch vụ đám mây. Nhà cung cấp có thể chịu trách nhiệm cho một phần hạ tầng vật lý hoặc nền tảng, trong khi khách hàng vẫn chịu trách nhiệm về cấu hình tài khoản, danh tính, quyền truy cập, dữ liệu, mã hóa hoặc cấu hình mạng tùy loại dịch vụ. Không nên suy ra rằng việc thuê dịch vụ đồng nghĩa với việc chuyển toàn bộ trách nhiệm an toàn thông tin cho nhà cung cấp.

Ranh giới nên thể hiện rõ thành phần nào do tổ chức sở hữu, thành phần nào do tổ chức vận hành, thành phần nào do bên thứ ba vận hành và những giao diện nào cần được kiểm soát. Một thành phần nằm ngoài quyền kiểm soát trực tiếp vẫn có thể là phụ thuộc trọng yếu và cần được đưa vào đánh giá rủi ro nhà cung cấp.

## 6. Phân loại dữ liệu để xác định mức bảo vệ

Phân loại dữ liệu giúp quyết định dữ liệu nào cần bảo vệ ở mức nào và những thành phần nào phải nằm trong phạm vi. Tổ chức cần có tiêu chí phù hợp với nghĩa vụ pháp lý, hợp đồng, tác động kinh doanh và mức độ nhạy cảm. Tên nhãn có thể khác nhau giữa các tổ chức, nhưng cách phân loại phải nhất quán và được người sử dụng hiểu.

Một mô hình minh họa có thể gồm:

| Mức phân loại | Đặc điểm | Ví dụ minh họa | Hướng bảo vệ thường cần xem xét |
|---|---|---|---|
| Công khai | Được phép công bố rộng rãi; việc tiết lộ không gây tác động đáng kể | Nội dung trang giới thiệu đã được phê duyệt | Bảo đảm tính toàn vẹn, phê duyệt công bố và kiểm soát thay đổi |
| Nội bộ | Dùng trong tổ chức; không dành cho công chúng | Quy trình nội bộ, tài liệu vận hành thông thường | Kiểm soát truy cập theo vai trò, chia sẻ đúng đối tượng |
| Mật | Việc tiết lộ hoặc thay đổi có thể gây thiệt hại đáng kể | Hợp đồng, dữ liệu khách hàng, báo cáo kinh doanh chưa công bố | Hạn chế truy cập, mã hóa phù hợp, ghi log và kiểm soát chia sẻ |
| Rất nhạy cảm | Có thể gây tác động nghiêm trọng nếu bị lộ, sửa đổi hoặc mất | Thông tin xác thực, khóa bí mật, dữ liệu cá nhân nhạy cảm hoặc dữ liệu thanh toán được bảo vệ | Quyền tối thiểu, bảo vệ mạnh, giám sát tăng cường, quản lý vòng đời và truy cập đặc quyền |

Đây chỉ là ví dụ về cách tổ chức có thể thiết kế nhãn. Cần dùng chính sách phân loại đã được tổ chức phê duyệt và điều chỉnh theo quy định áp dụng. Không nên gắn một nhãn chung cho toàn bộ hệ thống nếu hệ thống xử lý nhiều loại dữ liệu khác nhau. Một ứng dụng có thể chứa dữ liệu công khai, dữ liệu nội bộ, dữ liệu khách hàng và thông tin xác thực với yêu cầu bảo vệ khác nhau.

Phân loại cũng cần áp dụng cho bản sao, bản xuất, log, dữ liệu thử nghiệm và dữ liệu do nhà cung cấp xử lý. Khi dữ liệu được tổng hợp, ẩn danh hoặc biến đổi, cần có căn cứ để xác định mức nhạy cảm mới; không nên mặc định rằng mọi dữ liệu đã loại bỏ một trường định danh đều không còn rủi ro nhận diện.

## 7. Xây dựng danh mục tài sản có thể dùng cho quản trị

Danh mục tài sản là bản ghi có cấu trúc về những đối tượng thuộc phạm vi. Danh mục nên giúp người dùng trả lời được tài sản là gì, phục vụ mục đích nào, ai chịu trách nhiệm, chứa hoặc xử lý dữ liệu gì, phụ thuộc vào đâu và cần được bảo vệ như thế nào.

Các trường thông tin hữu ích gồm:

| Trường | Ý nghĩa |
|---|---|
| Mã định danh và tên tài sản | Nhận diện duy nhất và tra cứu tài sản |
| Loại tài sản | Dịch vụ, ứng dụng, dữ liệu, hạ tầng, danh tính, nhà cung cấp hoặc quy trình |
| Mục đích và quy trình liên quan | Tài sản hỗ trợ hoạt động hoặc mục tiêu nào |
| Chủ sở hữu nghiệp vụ | Người chịu trách nhiệm về giá trị và rủi ro của tài sản |
| Chủ sở hữu kỹ thuật hoặc vận hành | Người chịu trách nhiệm duy trì thành phần kỹ thuật |
| Dữ liệu và phân loại | Loại dữ liệu được xử lý và mức nhạy cảm |
| Vị trí và môi trường | Nơi lưu trữ hoặc vận hành, gồm vùng cloud và môi trường triển khai |
| Phụ thuộc và giao diện | Hệ thống, dịch vụ, nhà cung cấp hoặc kết nối liên quan |
| Mức độ quan trọng | Tác động nếu mất tính bảo mật, toàn vẹn hoặc sẵn sàng |
| Yêu cầu bảo vệ và phục hồi | Kiểm soát, thời gian khôi phục và yêu cầu liên tục |
| Trạng thái vòng đời | Đang đề xuất, phát triển, vận hành, tạm ngừng hoặc ngừng sử dụng |
| Ngày xác minh gần nhất | Thời điểm thông tin được xác nhận và người xác nhận |

Không nhất thiết phải lưu tất cả trường trong một công cụ duy nhất. Tổ chức có thể liên kết CMDB, danh mục cloud, hệ thống quản lý danh tính, danh mục dữ liệu và hồ sơ nhà cung cấp. Điều cần bảo đảm là có mã hoặc quan hệ đủ rõ để truy xuất thông tin liên quan, tránh tạo nhiều danh sách rời rạc và mâu thuẫn.

Danh mục cần có nguồn dữ liệu và người chịu trách nhiệm cập nhật. Có thể kết hợp dữ liệu tự động từ nền tảng kỹ thuật với xác nhận của chủ sở hữu nghiệp vụ. Dữ liệu tự động giúp phát hiện tài nguyên mới hoặc cấu hình thay đổi, nhưng không tự xác định được giá trị nghiệp vụ, mục đích xử lý hay mức tác động nếu dịch vụ bị gián đoạn.

## 8. Đánh giá mức quan trọng và ưu tiên phạm vi

Không phải mọi tài sản đều cần cùng độ sâu đánh giá. Để ưu tiên, tổ chức nên xem xét tác động nếu tài sản bị lộ, bị sửa đổi, không truy cập được hoặc bị sử dụng sai mục đích. Có thể đánh giá theo ba thuộc tính cơ bản:

- **Tính bảo mật (confidentiality):** hậu quả khi thông tin bị tiết lộ cho người hoặc hệ thống không được phép.
- **Tính toàn vẹn (integrity):** hậu quả khi dữ liệu hoặc chức năng bị sửa đổi, phá hủy hay xử lý sai.
- **Tính sẵn sàng (availability):** hậu quả khi dữ liệu hoặc dịch vụ không thể truy cập khi cần.

Đánh giá cần gắn với bối cảnh. Ví dụ, dữ liệu lịch làm việc nội bộ có thể ít nhạy cảm về bảo mật nhưng dịch vụ lập lịch có thể có yêu cầu sẵn sàng cao trong một hoạt động liên tục. Ngược lại, một kho lưu trữ khóa bí mật có thể không cần nhiều người truy cập nhưng yêu cầu bảo mật và toàn vẹn rất cao.

Ngoài ba thuộc tính trên, có thể xem xét nghĩa vụ pháp lý và hợp đồng, tác động đến khách hàng, an toàn con người, uy tín, tài chính, khả năng phục hồi, mức độ phụ thuộc và khả năng thay thế. Việc ưu tiên cần được ghi lại cùng giả định và tiêu chí, để các nhóm có thể hiểu vì sao một tài sản cần mức kiểm soát hoặc tần suất rà soát cao hơn.

Phạm vi nên đủ rộng để bao gồm các thành phần có thể ảnh hưởng đáng kể đến mục tiêu, nhưng độ sâu kiểm kê và kiểm thử có thể dựa trên rủi ro. Một dịch vụ trọng yếu có thể cần bản đồ phụ thuộc chi tiết và xác minh thường xuyên; một hệ thống phụ trợ ít tác động có thể dùng hồ sơ gọn hơn, miễn là các kết nối quan trọng vẫn được ghi nhận.

## 9. Quyết định đưa vào hoặc loại trừ khỏi phạm vi

Phạm vi rõ ràng phải nêu cả nội dung được bao gồm và các loại trừ quan trọng. Việc loại trừ cần có lý do, người phê duyệt, tác động và cách quản lý phần giao tiếp với phạm vi hiện tại. Không nên loại trừ một hệ thống chỉ vì hệ thống đó do nhà cung cấp vận hành, thuộc đơn vị khác hoặc khó thu thập thông tin.

Một thành phần có thể được xem xét loại trừ khỏi phạm vi trực tiếp khi có căn cứ cho thấy nó không xử lý dữ liệu thuộc phạm vi, không cung cấp chức năng trọng yếu, không có đường kết nối hoặc quyền truy cập có thể ảnh hưởng đến phạm vi, và không bị ràng buộc bởi nghĩa vụ áp dụng. Ngay cả khi đủ căn cứ, tổ chức vẫn nên ghi nhận mối quan hệ hoặc phụ thuộc nếu chúng có thể thay đổi trong tương lai.

Trước khi loại trừ, cần kiểm tra:

1. Thành phần có lưu trữ, truyền, xử lý hoặc truy cập dữ liệu thuộc phạm vi không?
2. Thành phần có thể quản lý, xác thực, định tuyến, sao lưu hoặc khôi phục hệ thống thuộc phạm vi không?
3. Thành phần có kết nối mạng, tài khoản dùng chung, quyền quản trị hoặc đường truy cập hỗ trợ không?
4. Thành phần có thể gây gián đoạn hoặc làm thay đổi tính toàn vẹn của dịch vụ thuộc phạm vi không?
5. Hợp đồng, quy định hoặc cam kết với khách hàng có yêu cầu đưa thành phần vào phạm vi không?
6. Có bằng chứng đủ tin cậy để hỗ trợ quyết định loại trừ không?

Nếu một thành phần bị loại khỏi đánh giá chi tiết, có thể vẫn cần ghi nó như một phụ thuộc bên ngoài và đánh giá rủi ro tại giao diện. Chẳng hạn, hệ thống định danh do nhà cung cấp SaaS vận hành có thể không thuộc quyền quản trị hạ tầng của doanh nghiệp, nhưng tài khoản quản trị SaaS và cơ chế liên kết định danh vẫn có thể quyết định ai truy cập được dữ liệu khách hàng.

## 10. Ví dụ: xác định phạm vi cho dịch vụ quản lý khách hàng

Giả sử một doanh nghiệp cung cấp cổng trực tuyến để khách hàng đăng ký, cập nhật thông tin và theo dõi yêu cầu hỗ trợ. Dịch vụ chạy trên nền tảng đám mây, dùng nhà cung cấp định danh, gửi email qua dịch vụ bên ngoài và đồng bộ một số dữ liệu sang hệ thống phân tích.

Một phạm vi ban đầu có thể bao gồm:

- Dịch vụ cổng khách hàng và các quy trình đăng ký, cập nhật hồ sơ, gửi yêu cầu hỗ trợ.
- Ứng dụng web, API, cơ sở dữ liệu, hàng đợi xử lý, kho tệp và các thành phần cloud liên quan.
- Tài khoản cloud, mạng, cấu hình bảo mật, hệ thống triển khai và công cụ giám sát có quyền quản lý hoặc ảnh hưởng đến dịch vụ.
- Dữ liệu định danh, thông tin liên hệ, nội dung yêu cầu hỗ trợ, tệp đính kèm, log và bản sao lưu.
- Nhân viên hỗ trợ, quản trị viên, nhóm phát triển, nhóm vận hành và nhà thầu có quyền truy cập.
- Nhà cung cấp định danh, gửi email, lưu trữ, phân tích và các kết nối API liên quan.
- Môi trường staging hoặc kiểm thử nếu có bản sao dữ liệu thật, thông tin xác thực hoặc đường kết nối có thể ảnh hưởng đến production.

Các hệ thống tài chính hoặc nhân sự độc lập có thể không nằm trong phạm vi trực tiếp của lần đánh giá này nếu chúng không xử lý dữ liệu cổng khách hàng và không có kết nối hoặc quyền có thể ảnh hưởng đến dịch vụ. Tuy nhiên, nếu hệ thống tài chính nhận dữ liệu giao dịch từ cổng, giao diện truyền dữ liệu đó vẫn cần được mô tả và đánh giá. Nếu tài khoản quản trị cloud dùng chung với một nền tảng khác, tài khoản và quyền quản trị đó có thể trở thành phụ thuộc nằm trong phạm vi.

Luồng dữ liệu rút gọn có thể được mô tả như sau:

```mermaid
flowchart LR
    U[Khách hàng] -->|Thông tin đăng ký| W[Cổng khách hàng]
    W -->|Xác thực| I[Nhà cung cấp định danh]
    W -->|Hồ sơ và yêu cầu| D[(Cơ sở dữ liệu)]
    W -->|Thông báo| M[Dịch vụ email]
    D -->|Dữ liệu được chọn| A[Nền tảng phân tích]
    D -->|Bản sao lưu| B[(Kho sao lưu)]
    S[Nhân viên hỗ trợ] -->|Truy cập theo vai trò| W
    O[Nhóm vận hành] -->|Quản trị và giám sát| W
```

Sơ đồ này chưa mô tả mọi chi tiết kỹ thuật, nhưng đã chỉ ra các bên nhận dữ liệu và phụ thuộc cần xác minh. Khi triển khai thực tế, cần bổ sung giao thức, cơ chế xác thực, vùng lưu trữ, phân loại dữ liệu, quyền truy cập, chủ sở hữu và biện pháp bảo vệ cho từng luồng.

## 11. Mẫu mô tả phạm vi

Một mô tả phạm vi nên ngắn gọn đủ để các nhóm hiểu cùng một ranh giới, đồng thời có liên kết đến danh mục và bản đồ chi tiết. Có thể dùng cấu trúc sau:

| Thành phần mô tả | Nội dung cần ghi |
|---|---|
| Mục đích | Vì sao cần xác định phạm vi và quyết định nào sẽ sử dụng kết quả |
| Dịch vụ hoặc mục tiêu | Dịch vụ, quy trình hoặc mục tiêu nghiệp vụ được bảo vệ |
| Đơn vị và địa điểm | Đơn vị tham gia, địa điểm vận hành và vùng địa lý liên quan |
| Hệ thống và nền tảng | Ứng dụng, hạ tầng, mạng, môi trường và công cụ quản trị |
| Dữ liệu | Loại dữ liệu, mức phân loại, vòng đời và vị trí xử lý/lưu trữ |
| Con người và vai trò | Chủ sở hữu, người vận hành, người dùng, nhà thầu và bên được ủy quyền |
| Bên thứ ba | Nhà cung cấp, dịch vụ thuê ngoài, bên xử lý dữ liệu và phụ thuộc |
| Giao diện và luồng | Kết nối, trao đổi dữ liệu, quyền truy cập và điểm bàn giao trách nhiệm |
| Bao gồm | Thành phần được quản trị hoặc đánh giá trực tiếp |
| Loại trừ và lý do | Thành phần không thuộc phạm vi trực tiếp, căn cứ và rủi ro liên quan |
| Trách nhiệm | Người phê duyệt phạm vi, chủ sở hữu tài sản và người duy trì hồ sơ |
| Điều kiện xem xét lại | Sự kiện hoặc chu kỳ khiến phạm vi phải được cập nhật |

Ví dụ câu mô tả phạm vi: “Phạm vi đánh giá bao gồm dịch vụ cổng khách hàng, các ứng dụng và thành phần cloud phục vụ dịch vụ, dữ liệu khách hàng được xử lý, các môi trường có quyền truy cập hoặc bản sao dữ liệu thật, nhân sự vận hành và các nhà cung cấp có xử lý dữ liệu hoặc cung cấp phụ thuộc trọng yếu. Các hệ thống không có kết nối, dữ liệu hoặc quyền có thể ảnh hưởng đến dịch vụ được loại khỏi phạm vi trực tiếp; các giao diện liên quan vẫn được ghi nhận và đánh giá.”

Đây là mẫu diễn đạt, không phải tuyên bố có thể áp dụng nguyên văn cho mọi tổ chức. Phạm vi cuối cùng phải được xác nhận với chủ sở hữu nghiệp vụ, chủ sở hữu hệ thống, bộ phận an toàn thông tin và các bên chịu trách nhiệm liên quan.

## 12. Duy trì phạm vi khi hệ thống thay đổi

Phạm vi không phải tài liệu lập một lần rồi giữ nguyên. Hệ thống và luồng dữ liệu thay đổi khi tổ chức triển khai tính năng mới, chuyển nền tảng, mở rộng vùng cloud, thay nhà cung cấp, thay đổi tích hợp, mua lại doanh nghiệp hoặc điều chỉnh quy trình nghiệp vụ.

Các sự kiện nên kích hoạt việc xem xét phạm vi gồm:

- Đưa vào sử dụng ứng dụng, dịch vụ, tài khoản cloud, API hoặc môi trường mới.
- Thay đổi loại dữ liệu được thu thập, mục đích xử lý, bên nhận hoặc thời gian lưu giữ.
- Tích hợp hoặc ngừng tích hợp với hệ thống nội bộ hay nhà cung cấp.
- Thay đổi quyền quản trị, mô hình định danh, đường truy cập từ xa hoặc cơ chế triển khai.
- Di chuyển dữ liệu, mở rộng vùng địa lý, thay đổi nơi lưu trữ hoặc cơ chế sao lưu.
- Thay đổi nhà cung cấp, bên thầu phụ, điều khoản hợp đồng hoặc mô hình trách nhiệm chia sẻ.
- Sự cố, phát hiện kiểm toán hoặc kết quả đánh giá cho thấy có tài sản hay luồng dữ liệu chưa được nhận diện.
- Thay đổi nghĩa vụ pháp lý, yêu cầu khách hàng hoặc mục tiêu kinh doanh.

Quy trình quản lý thay đổi nên yêu cầu người đề xuất xác định tác động đến tài sản, dữ liệu, phụ thuộc, trách nhiệm và rủi ro. Khi thay đổi được phê duyệt, danh mục tài sản, bản đồ dữ liệu, hồ sơ nhà cung cấp và đánh giá rủi ro liên quan cần được cập nhật. Những thay đổi khẩn cấp cũng cần được ghi nhận và rà soát sau khi triển khai.

Định kỳ, chủ sở hữu phạm vi nên xác nhận rằng danh mục vẫn phản ánh hệ thống đang vận hành. Việc xác nhận cần dựa trên bằng chứng như dữ liệu khám phá tài nguyên, danh sách tài khoản, sơ đồ tích hợp, hồ sơ thay đổi, hợp đồng và trao đổi với chủ sở hữu dịch vụ. Nếu không có thay đổi, việc xác nhận vẫn nên ghi lại thời điểm và người xác nhận.

## 13. Các sai lệch thường gặp khi xác định phạm vi

| Sai lệch | Hệ quả | Cách kiểm tra hoặc khắc phục |
|---|---|---|
| Chỉ liệt kê máy chủ và thiết bị | Bỏ sót dịch vụ SaaS, dữ liệu, danh tính, quy trình và bên thứ ba | Bắt đầu từ dịch vụ và luồng dữ liệu; lần theo các phụ thuộc |
| Chỉ xét môi trường production | Bỏ sót bản sao dữ liệu, bí mật và quyền truy cập trong môi trường khác | Kiểm kê dev, test, staging, CI/CD, sao lưu và thiết bị đầu cuối |
| Chỉ ghi dữ liệu trong cơ sở dữ liệu chính | Bỏ sót log, tệp xuất, cache, bản sao lưu và dữ liệu do đối tác nhận | Theo dõi toàn bộ vòng đời dữ liệu và các bản sao |
| Loại nhà cung cấp khỏi phạm vi vì không sở hữu hạ tầng | Bỏ qua rủi ro tại giao diện, quyền truy cập và xử lý dữ liệu | Ghi nhận phụ thuộc, trách nhiệm chia sẻ và bằng chứng giám sát |
| Dùng một nhãn phân loại cho toàn hệ thống | Đánh giá sai mức bảo vệ của các tập dữ liệu khác nhau | Phân loại theo loại dữ liệu và mục đích sử dụng |
| Không ghi lý do loại trừ | Không thể giải thích ranh giới hoặc đánh giá rủi ro còn lại | Ghi căn cứ, người phê duyệt, giao diện và điều kiện xem xét lại |
| Danh mục không có chủ sở hữu hoặc ngày xác minh | Thông tin nhanh lỗi thời và không ai chịu trách nhiệm cập nhật | Gán chủ sở hữu và chu kỳ xác nhận |
| Không liên kết phạm vi với quản lý thay đổi | Hệ thống mới hoặc luồng mới không được đưa vào quản trị | Tích hợp kiểm tra phạm vi vào quy trình thay đổi và mua sắm |

Một dấu hiệu cảnh báo là các nhóm đưa ra những câu trả lời khác nhau khi được hỏi hệ thống nào xử lý dữ liệu khách hàng, ai có quyền quản trị hoặc dữ liệu được gửi đến nhà cung cấp nào. Sự khác biệt này cho thấy tổ chức chưa có một mô tả phạm vi được thống nhất hoặc hồ sơ chưa phản ánh thực tế.

## 14. Quy trình thực hành xác định phạm vi

Có thể thực hiện theo trình tự sau cho một dịch vụ hoặc lần đánh giá rủi ro:

1. **Xác định mục tiêu:** nêu dịch vụ, quyết định quản trị và lý do cần xác định phạm vi.
2. **Xác định chủ sở hữu:** chỉ định người chịu trách nhiệm nghiệp vụ, kỹ thuật và điều phối phạm vi.
3. **Lần theo quy trình:** ghi nhận các hoạt động, người dùng, đầu vào, đầu ra và điểm ra quyết định.
4. **Lập danh mục thành phần:** nhận diện ứng dụng, hạ tầng, dữ liệu, danh tính, thiết bị, môi trường và nhà cung cấp.
5. **Vẽ luồng và phụ thuộc:** ghi nguồn, đích, giao diện, quyền truy cập, vị trí xử lý và bản sao dữ liệu.
6. **Phân loại và ưu tiên:** đánh giá độ nhạy cảm, mức độ quan trọng, tác động và nghĩa vụ liên quan.
7. **Xác định bao gồm và loại trừ:** ghi ranh giới trực tiếp, phụ thuộc bên ngoài, căn cứ và phê duyệt.
8. **Xác minh với các bên:** đối chiếu với chủ sở hữu nghiệp vụ, vận hành, an toàn thông tin, pháp chế và nhà cung cấp khi cần.
9. **Phê duyệt và lưu hồ sơ:** công bố mô tả phạm vi, danh mục, sơ đồ, giả định và các điểm chưa chắc chắn.
10. **Duy trì:** liên kết việc cập nhật phạm vi với quản lý thay đổi và rà soát định kỳ.

```mermaid
flowchart TD
    A[Xác định dịch vụ và mục tiêu] --> B[Nhận diện quy trình và các bên tham gia]
    B --> C[Kiểm kê hệ thống, dữ liệu và môi trường]
    C --> D[Lập bản đồ luồng dữ liệu và phụ thuộc]
    D --> E[Phân loại và đánh giá mức độ quan trọng]
    E --> F{Thành phần có thể ảnh hưởng đến mục tiêu?}
    F -->|Có| G[Đưa vào phạm vi trực tiếp]
    F -->|Không hoặc gián tiếp| H[Ghi loại trừ và phụ thuộc nếu có]
    G --> I[Xác minh ranh giới và trách nhiệm]
    H --> I
    I --> J[Phê duyệt, lưu bằng chứng và duy trì]
    J --> K[Thay đổi hệ thống hoặc dữ liệu?]
    K -->|Có| C
    K -->|Chưa| J
```

## Tự kiểm tra phạm vi

Trước khi sử dụng phạm vi để đánh giá rủi ro hoặc xác định kiểm soát, hãy kiểm tra các câu hỏi sau:

- Mục tiêu nghiệp vụ và dịch vụ được bảo vệ đã được mô tả rõ chưa?
- Danh mục có bao gồm ứng dụng, hạ tầng, dữ liệu, danh tính, con người, quy trình và nhà cung cấp không?
- Các môi trường phát triển, kiểm thử, sao lưu, log và thiết bị đầu cuối có được xem xét không?
- Luồng dữ liệu có chỉ ra nguồn, đích, bên nhận, nơi lưu trữ và cách xóa không?
- Các phụ thuộc và giao diện bên ngoài có chủ sở hữu và trách nhiệm rõ ràng không?
- Dữ liệu có được phân loại theo mức nhạy cảm và tác động không?
- Mỗi loại trừ có lý do, bằng chứng, người phê duyệt và cách quản lý rủi ro tại giao diện không?
- Danh mục có chủ sở hữu, nguồn dữ liệu và ngày xác minh không?
- Quy trình thay đổi có yêu cầu xem xét tác động đến phạm vi không?

Nếu một câu hỏi chưa có câu trả lời, cần ghi rõ khoảng trống, người phụ trách xác minh và thời hạn. Không nên coi thông tin chưa biết là bằng chứng rằng thành phần đó không tồn tại hoặc không thuộc phạm vi.

## Kết luận

Phạm vi governance xác định ranh giới mà tổ chức dùng để nhận diện tài sản, đánh giá rủi ro, phân công trách nhiệm và kiểm chứng biện pháp bảo vệ. Để phạm vi phản ánh thực tế, cần bắt đầu từ dịch vụ và mục tiêu nghiệp vụ, lần theo hệ thống và luồng dữ liệu trong toàn bộ vòng đời, xem xét môi trường phụ trợ và bên thứ ba, phân loại dữ liệu, ghi nhận giao diện và giải thích rõ các loại trừ.

Một danh mục tài sản có chủ sở hữu và được cập nhật, kết hợp với bản đồ luồng dữ liệu và hồ sơ phụ thuộc, tạo nền tảng cho các quyết định quản trị có căn cứ. Khi hệ thống, dữ liệu hoặc nhà cung cấp thay đổi, phạm vi cũng phải được xem xét lại để bảo đảm những rủi ro mới được nhận diện và giao cho đúng người xử lý.
