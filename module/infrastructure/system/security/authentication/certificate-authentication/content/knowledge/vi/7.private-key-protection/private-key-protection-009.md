# Ngăn lộ khóa qua kho mã, log, bản dựng và gói triển khai

## Mục tiêu

Khóa riêng là thông tin xác thực quan trọng trong hệ thống dùng chứng chỉ số. Khóa này có thể đại diện cho máy chủ, thiết bị, người dùng, workload hoặc một CA. Nếu khóa riêng bị sao chép ra ngoài phạm vi được kiểm soát, người khác có thể sử dụng nó để giả mạo chủ thể, thiết lập kết nối dưới danh tính đó hoặc ký dữ liệu trong phạm vi mà khóa được chấp nhận.

Khóa riêng có thể bị lộ ở nhiều nơi ngoài kho khóa chính: kho mã nguồn, lịch sử commit, log, dữ liệu gỡ lỗi, thư mục tạm, bộ nhớ đệm, bản dựng, ảnh triển khai, gói phát hành, bản sao lưu và hệ thống hỗ trợ. Việc xóa tệp khỏi thư mục hiện tại không đảm bảo các bản sao trước đó đã biến mất.

Bài học này thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung tập trung vào nguyên tắc bảo vệ khóa riêng chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Nhận diện những vị trí thường làm lộ khóa riêng trong vòng đời phát triển và triển khai.
- Phân biệt khóa riêng với chứng chỉ, khóa công khai và CSR.
- Thiết kế quy tắc ngăn bí mật đi vào kho mã, log, bản dựng và gói phát hành.
- Tổ chức việc cấp phát và sử dụng khóa theo quyền tối thiểu.
- Phát hiện khóa bị lộ bằng kiểm tra tự động và quy trình giám sát.
- Xử lý sự cố bằng cách thu hồi, thay khóa, đánh giá phạm vi ảnh hưởng và kiểm soát bản sao.
- Đưa các biện pháp phòng ngừa vào quy trình phát triển, xây dựng và phát hành.

## 1. Vì sao khóa riêng cần được bảo vệ ở mọi giai đoạn?

Chứng chỉ số thường chứa khóa công khai và thông tin định danh. Chứng chỉ có thể được gửi cho bên khác để xác minh chữ ký hoặc thiết lập kết nối. Khóa riêng tương ứng phải được giữ trong phạm vi kiểm soát của chủ thể được cấp chứng chỉ.

Một số loại khóa riêng có mức ảnh hưởng rất lớn:

- **Khóa TLS của máy chủ:** người có khóa có thể chứng minh quyền kiểm soát khóa trong các phiên xác thực máy chủ nếu chứng chỉ còn được chấp nhận.
- **Khóa xác thực client hoặc thiết bị:** người có khóa có thể giả mạo thiết bị hoặc workload trong các hệ thống tin cậy chứng chỉ đó.
- **Khóa ký mã hoặc ký gói:** người có khóa có thể tạo chữ ký khiến phần mềm hoặc gói phát hành có vẻ đến từ đơn vị phát hành hợp lệ.
- **Khóa CA:** người có khóa có thể ký chứng chỉ khác trong phạm vi quyền của CA. Đây thường là sự cố nghiêm trọng hơn nhiều so với lộ khóa của một máy chủ đơn lẻ.

Không phải mọi khóa riêng đều có cùng phạm vi quyền. Rủi ro phụ thuộc vào loại chứng chỉ, mục đích sử dụng, chính sách tin cậy, thời hạn, khả năng thu hồi và nơi khóa được chấp nhận. Tuy nhiên, khi không thể xác định đầy đủ lịch sử sử dụng của khóa đã lộ, cần coi khóa đó là có nguy cơ bị sử dụng trái phép.

### Khóa riêng, chứng chỉ và CSR không giống nhau

| Thành phần | Nội dung | Cách xử lý |
|---|---|---|
| Khóa riêng | Bí mật cho phép thực hiện thao tác mật mã dưới danh tính hoặc vai trò của khóa | Phải được bảo vệ; không đưa vào kho mã, log hoặc gói phát hành |
| Khóa công khai | Phần công khai của cặp khóa, dùng để xác minh chữ ký hoặc thực hiện chức năng công khai phù hợp | Có thể phân phối theo giao thức và chính sách |
| Chứng chỉ | Khóa công khai, định danh, thuộc tính và chữ ký của CA | Thường được phân phối công khai; vẫn cần kiểm tra nội dung và nguồn |
| CSR | Khóa công khai và thông tin yêu cầu, thường kèm chữ ký chứng minh quyền kiểm soát khóa | Không chứa khóa riêng; cần bảo vệ thông tin định danh và giao dịch |

Một tệp có phần mở rộng hoặc tên gợi ý rằng nó là chứng chỉ không đủ để xác định nội dung. Cần kiểm tra định dạng và loại dữ liệu thực tế. Những tệp chứa khối dữ liệu đánh dấu khóa riêng, kể cả khóa được mã hóa, phải được xử lý như vật liệu nhạy cảm.

## 2. Các đường rò rỉ thường gặp

Khóa riêng có thể xuất hiện ngoài kho khóa chính do thao tác thủ công, cấu hình sai, quy trình tự động hoặc công cụ hỗ trợ. Bảng dưới đây tóm tắt các vị trí cần xem xét:

| Vị trí | Cách rò rỉ có thể xảy ra | Biện pháp phòng ngừa chính |
|---|---|---|
| Kho mã nguồn | Commit nhầm tệp khóa, cấu hình hoặc bản sao thử nghiệm | Không lưu khóa trong repository; quét trước commit và trên máy chủ |
| Lịch sử phiên bản | Khóa đã bị xóa ở commit mới nhưng còn trong lịch sử cũ | Quét lịch sử; xử lý sự cố và xoay khóa |
| Pull request, review, issue | Dán nội dung khóa hoặc đính kèm tệp chứa khóa | Quy tắc chia sẻ an toàn; quét nội dung và tệp đính kèm |
| Log và telemetry | Ghi biến môi trường, nội dung tệp, yêu cầu hoặc dữ liệu gỡ lỗi | Không ghi bí mật; che dữ liệu nhạy cảm ở nguồn |
| Bản dựng | Sao chép khóa vào thư mục đầu ra hoặc gói trung gian | Tách bí mật khỏi đầu ra; quét từng giai đoạn |
| Bộ nhớ đệm | Cache lưu tệp khóa, thư mục làm việc hoặc dữ liệu đã giải mã | Cô lập cache, giới hạn quyền và thời gian lưu |
| Ảnh triển khai | Khóa bị đóng gói vào lớp ảnh hoặc cấu hình mặc định | Không đưa khóa vào ảnh; cấp bí mật lúc chạy |
| Gói phát hành | Tệp khóa bị đưa vào archive, installer hoặc package | Kiểm tra nội dung gói cuối trước phát hành |
| Bản sao lưu | Khóa xuất hiện trong bản sao thư mục, snapshot hoặc lưu trữ hỗ trợ | Phân loại, mã hóa, kiểm soát truy cập và thời hạn lưu |
| Máy trạm | Khóa nằm trong thư mục tải xuống, thư mục tạm hoặc bản sao cá nhân | Kho khóa được quản lý, quyền tối thiểu và dọn dẹp có kiểm soát |

Rò rỉ không chỉ xảy ra khi một người cố ý gửi khóa ra ngoài. Một thao tác gỡ lỗi, một bước đóng gói quá rộng hoặc một bản sao lưu tự động cũng có thể làm khóa vượt khỏi ranh giới bảo vệ.

## 3. Ngăn khóa riêng đi vào kho mã nguồn

Kho mã nguồn thường được sao chép sang nhiều máy trạm, máy chủ xây dựng, bản fork và hệ thống lưu trữ. Vì vậy, một khóa riêng được commit vào repository có thể tạo ra nhiều bản sao khó kiểm kê.

### Quy tắc lưu trữ

- Không commit khóa riêng thật vào repository, kể cả repository nội bộ hoặc riêng tư.
- Không lưu khóa trong tệp cấu hình mẫu, ví dụ minh họa, tài liệu, fixture kiểm thử hoặc script triển khai.
- Không đặt khóa trong thư mục dự án với giả định rằng thư mục đó sẽ tự động được loại trừ khi đóng gói.
- Không lưu mật khẩu giải mã khóa cùng repository hoặc cùng nơi lưu bản mã của khóa.
- Không dùng khóa production trong môi trường phát triển, kiểm thử hoặc minh họa.
- Không đưa khóa riêng vào commit message, nội dung review, issue hoặc trao đổi hỗ trợ.

Một tệp bị loại khỏi lần commit mới vẫn có thể còn trong lịch sử repository nếu nó từng được theo dõi. Quy tắc loại trừ tệp mới chỉ giúp ngăn một số thao tác thêm tệp trong tương lai; nó không xóa dữ liệu đã được commit, đã được clone hoặc đã được sao lưu.

### Quét bí mật ở nhiều thời điểm

Một quy trình phát hiện tốt sử dụng nhiều lớp:

1. **Trước khi commit:** quét tệp mới và phần thay đổi để cảnh báo sớm.
2. **Khi tạo pull request:** quét nội dung thay đổi và các tệp đính kèm nếu hệ thống hỗ trợ.
3. **Phía máy chủ repository:** kiểm tra độc lập trước khi chấp nhận thay đổi.
4. **Định kỳ trên toàn bộ repository:** tìm bí mật đã tồn tại trong lịch sử hoặc nhánh cũ.
5. **Sau khi phát hiện sự cố:** quét các bản fork, bản mirror và bản sao có thể truy cập trong phạm vi tổ chức.

Không nên chỉ dựa vào một công cụ quét tại máy người phát triển. Người dùng có thể bỏ qua hook, sử dụng giao diện khác hoặc tải dữ liệu trực tiếp lên máy chủ. Kiểm tra phía máy chủ và quy trình ứng phó vẫn cần thiết.

### Nhận diện khóa riêng

Công cụ quét có thể tìm các dấu hiệu như phần mở đầu của khối khóa riêng, định dạng khóa phổ biến, entropy cao hoặc mẫu nội dung đã biết. Ví dụ, các dấu hiệu văn bản có thể bao gồm:

~~~text
-----BEGIN PRIVATE KEY-----
-----BEGIN ENCRYPTED PRIVATE KEY-----
-----BEGIN RSA PRIVATE KEY-----
-----BEGIN EC PRIVATE KEY-----
~~~

Các dấu hiệu này chỉ giúp nhận diện. Một số định dạng nhị phân không có marker văn bản; một số tệp mã hóa hoặc đóng gói cũng có thể không khớp mẫu. Ngược lại, tài liệu hướng dẫn có thể chứa marker minh họa nhưng không có khóa thật.

Vì vậy, công cụ quét nên kết hợp mẫu định dạng, phân tích cấu trúc, ngữ cảnh, dấu vân tay và quy trình xác minh. Khi một phát hiện có khả năng là khóa thật, cần hạn chế quyền xem nội dung và chuyển nó qua kênh xử lý sự cố được kiểm soát. Không sao chép nguyên khóa vào ticket hoặc thông báo để yêu cầu người khác kiểm tra.

### Không coi lịch sử repository đã được viết lại là bằng chứng khóa an toàn

Xóa commit hoặc viết lại lịch sử có thể giảm khả năng truy cập qua một số đường dẫn, nhưng không chứng minh mọi bản sao đã biến mất. Người khác có thể đã clone, fork, tạo mirror, tải archive hoặc sao lưu repository.

Nếu khóa thật đã xuất hiện trong repository, cần xử lý như một sự cố lộ khóa. Việc làm sạch lịch sử là một bước giảm phơi bày sau đó, không thay thế việc vô hiệu hóa hoặc thay thế khóa.

## 4. Ngăn khóa riêng xuất hiện trong log và telemetry

Log, trace, báo cáo lỗi và dữ liệu giám sát thường được chuyển đến nhiều hệ thống, nhiều nhóm và nhà cung cấp. Một khóa riêng được ghi vào log có thể tồn tại lâu hơn tệp gốc và được sao chép qua nhiều hệ thống phân tích.

### Những nguồn log cần kiểm soát

- Log ứng dụng và log hệ thống.
- Log của công cụ xây dựng, đóng gói và triển khai.
- Dữ liệu đầu vào hoặc đầu ra của bước tự động hóa.
- Thông tin gỡ lỗi và trace của yêu cầu.
- Báo cáo lỗi, crash dump và bản ghi chẩn đoán.
- Lịch sử lệnh, tham số tiến trình và biến môi trường được in ra.
- Bản ghi hỗ trợ, ảnh chụp màn hình và tệp đính kèm.

Không nên in nội dung khóa để xác nhận tệp đã được đọc thành công. Thay vào đó, ghi lại kết quả thao tác, mã tham chiếu hoặc dấu vân tay không nhạy cảm nếu cần đối chiếu.

### Che dữ liệu ở nguồn

Cách an toàn nhất là tránh đưa bí mật vào dữ liệu log ngay từ đầu. Lớp che dữ liệu ở hệ thống thu thập có thể là hàng rào bổ sung, nhưng không nên là lớp bảo vệ duy nhất.

Ví dụ về log an toàn:

~~~text
certificate_key_load: success
key_reference: key-ref-7f2a
private_key_material: [REDACTED]
request_id: req-1842
~~~

Ví dụ này chỉ minh họa cấu trúc log; giá trị tham chiếu không phải khóa. Trong thực tế, mã tham chiếu cũng cần được đánh giá để tránh làm lộ thông tin nội bộ hoặc cho phép truy cập trái phép.

Một số quy tắc:

- Không ghi nội dung tệp khóa hoặc nội dung đã giải mã.
- Không ghi toàn bộ biến môi trường nếu có thể chứa bí mật.
- Không ghi tham số có thể chứa đường dẫn truy cập hoặc nội dung bí mật.
- Không đưa khóa vào thông báo lỗi hoặc exception.
- Không bật chế độ gỡ lỗi có thể dump toàn bộ dữ liệu đầu vào trong môi trường thật.
- Che dữ liệu trước khi gửi sang hệ thống log tập trung, telemetry hoặc bên thứ ba.
- Giới hạn quyền truy cập log và thời gian lưu theo mức độ nhạy cảm.

### Vì sao che ở đầu ra chưa đủ?

Một hệ thống che log có thể chỉ nhận diện chính xác giá trị bí mật đã đăng ký. Nếu khóa được chuyển đổi, chia nhỏ, mã hóa hoặc xuất hiện trong một trường khác, bộ lọc có thể không nhận ra. Một công cụ có thể ghi dữ liệu trước khi lớp che được áp dụng.

Do đó, cần thiết kế để ứng dụng không đọc khóa thành chuỗi có thể ghi log nếu không cần thiết; không đưa bí mật vào thông điệp lỗi; và kiểm tra đường đi dữ liệu từ đầu đến cuối. Che log giúp giảm rủi ro còn sót lại, không thay thế việc tránh ghi bí mật.

## 5. Ngăn khóa riêng đi vào bản dựng

Bản dựng thường tạo ra nhiều tệp trung gian: thư mục đầu ra, archive, ảnh triển khai, gói cài đặt, cache và báo cáo. Nếu quy tắc đóng gói chọn quá rộng, một khóa nằm trong thư mục làm việc có thể vô tình xuất hiện trong sản phẩm.

### Tách bí mật khỏi đầu ra

- Chỉ đưa vào bản dựng các tệp cần thiết cho sản phẩm.
- Không sao chép thư mục làm việc hoặc thư mục cấu hình nhạy cảm một cách không chọn lọc.
- Không đưa khóa riêng vào thư mục tài nguyên, thư mục cấu hình mặc định hoặc dữ liệu mẫu.
- Không tạo khóa production trong bước xây dựng phần mềm nếu có thể tạo và quản lý khóa tại nơi sử dụng.
- Dùng tham chiếu đến dịch vụ quản lý khóa hoặc kho bí mật thay vì nội dung khóa.
- Cấp quyền truy cập bí mật đúng cho bước cần sử dụng, trong khoảng thời gian ngắn nhất có thể.
- Xóa dữ liệu tạm theo quy trình có kiểm soát sau khi hoàn tất, đồng thời xử lý cache và snapshot liên quan.

Một bản dựng có thể cần ký mã hoặc ký gói. Trong trường hợp đó, khóa ký nên được giữ trong dịch vụ ký hoặc phần cứng bảo mật phù hợp. Quy trình xây dựng gửi yêu cầu ký và nhận kết quả, thay vì xuất khóa riêng vào thư mục đầu ra.

### Không nhúng khóa vào ảnh triển khai

Ảnh triển khai thường được sao chép, lưu cache, chia sẻ giữa môi trường và giữ lại nhiều phiên bản. Nếu khóa riêng được đưa vào một lớp ảnh, việc xóa khóa ở lớp sau không đảm bảo loại bỏ nó khỏi lớp trước hoặc lịch sử ảnh.

Nên thiết kế ảnh chứa ứng dụng và cấu hình không nhạy cảm. Khi khởi chạy, workload nhận quyền truy cập vào khóa thông qua một cơ chế được kiểm soát, chẳng hạn kho bí mật, dịch vụ quản lý khóa, phần cứng bảo mật hoặc danh tính workload. Nếu ứng dụng cần dùng khóa để ký hoặc xác thực, ưu tiên thao tác thông qua tham chiếu hoặc dịch vụ thực hiện mật mã mà không xuất khóa.

### Kiểm tra cả đầu ra trung gian

Quét riêng gói phát hành cuối cùng là cần thiết nhưng chưa đủ. Khóa có thể đã bị lưu trong cache, báo cáo, tệp tạm hoặc lớp ảnh trước khi gói cuối được tạo. Quy trình nên xác định mọi đầu ra có thể được lưu, chia sẻ hoặc tái sử dụng và quét ở những ranh giới phù hợp.

## 6. Ngăn khóa riêng đi vào gói triển khai và gói phát hành

Gói triển khai có thể bao gồm archive, installer, package, image, bundle, script khởi tạo, tệp cấu hình hoặc tài liệu vận hành. Một gói sạch ở lần phát hành trước không đảm bảo lần sau cũng sạch nếu quy tắc đóng gói thay đổi.

### Kiểm soát nội dung gói

Trước khi phát hành:

- Liệt kê các tệp dự kiến có trong gói.
- So sánh nội dung thực tế với danh sách cho phép.
- Quét khóa riêng, mật khẩu và bí mật khác trong mọi tệp có thể đọc hoặc phân tích.
- Kiểm tra cả tệp nén lồng nhau, lớp ảnh và tài nguyên nhúng.
- Kiểm tra cấu hình mẫu để bảo đảm không chứa giá trị bí mật thật.
- Xác minh gói không chứa thư mục làm việc, cache hoặc dữ liệu chẩn đoán.
- Lưu kết quả kiểm tra gắn với đúng mã phiên bản và dấu vân tay gói.

Một manifest nội dung giúp nhận biết những tệp nào được đóng gói có chủ đích. Tuy nhiên, manifest chỉ hữu ích nếu được đối chiếu với gói thực tế sau khi hoàn tất. Không nên chỉ tin vào danh sách tệp dự kiến.

### Bí mật lúc triển khai

Nếu workload cần khóa riêng, khóa nên được cấp sau khi gói đã được tạo và xác minh. Việc cấp phát nên gắn với danh tính workload và môi trường cụ thể.

- Môi trường phát triển không nhận khóa production.
- Mỗi dịch vụ chỉ nhận khóa cần thiết cho chức năng của nó.
- Mỗi môi trường có khóa và quyền riêng.
- Quyền truy cập có thể bị thu hồi khi workload bị xóa hoặc thay thế.
- Khóa không được ghi vào cấu hình tĩnh nằm trong gói.
- Các bản sao tạm và bản cache cần có chính sách lưu trữ, xóa và kiểm kê.

Nếu gói cần chứa chứng chỉ công khai, điều đó không có nghĩa gói được phép chứa khóa riêng tương ứng. Cần kiểm tra rõ loại tệp thay vì chỉ tìm tên có chứa từ certificate hoặc key.

## 7. Thiết kế quản lý khóa thay cho việc sao chép tệp khóa

Cách giảm rủi ro hiệu quả là hạn chế số nơi khóa riêng tồn tại và số người hoặc tiến trình có thể đọc nó.

### Kho bí mật và dịch vụ quản lý khóa

Một kho bí mật có thể kiểm soát việc lưu, cấp phát và thu hồi giá trị bí mật. Dịch vụ quản lý khóa hoặc phần cứng bảo mật có thể thực hiện thao tác ký, giải mã hoặc xác thực mà không trả khóa riêng thô cho ứng dụng.

Khi lựa chọn cơ chế, cần xác định:

- Ai có thể tạo khóa?
- Ai có thể sử dụng khóa?
- Ai có thể xuất hoặc sao lưu khóa?
- Khóa được gắn với danh tính và mục đích nào?
- Làm thế nào thu hồi quyền sử dụng?
- Hoạt động nào được ghi nhận và giám sát?
- Quy trình thay khóa hoặc khôi phục được kiểm soát ra sao?

Không phải mọi hệ thống đều cần cùng một mức phần cứng. Khóa CA hoặc khóa ký phát hành thường cần mức bảo vệ và phân tách nhiệm vụ cao hơn khóa dùng cho môi trường thử nghiệm.

### Quyền tối thiểu

Quyền truy cập khóa nên được cấp theo nhu cầu cụ thể:

- Người phát triển không cần đọc khóa production để xây dựng ứng dụng.
- Tiến trình kiểm thử không cần truy cập khóa ký phát hành.
- Một dịch vụ chỉ được dùng khóa thuộc danh tính và mục đích của nó.
- Người quản trị kho khóa không mặc nhiên cần quyền sử dụng mọi khóa.
- Quyền tạo, sử dụng, xuất, xoay vòng và thu hồi có thể được phân tách cho các vai trò khác nhau.

Nếu khóa không thể xuất, vẫn cần kiểm soát ai có thể yêu cầu phần cứng hoặc dịch vụ sử dụng khóa. Không xuất khóa không đồng nghĩa mọi thao tác ký đều an toàn.

### Khóa ngắn hạn và danh tính workload

Khi hệ thống hỗ trợ, có thể dùng danh tính workload và thông tin xác thực có thời hạn ngắn thay cho việc phân phối một khóa tĩnh lâu dài. Điều này giảm thời gian một thông tin xác thực bị lạm dụng nếu bị lộ và giảm nhu cầu sao chép khóa giữa nhiều môi trường.

Tuy nhiên, thông tin xác thực ngắn hạn vẫn cần được cấp cho đúng workload, đúng audience và đúng phạm vi quyền. Cơ chế tự động cấp phát cần có gốc tin cậy và kiểm soát để kẻ tấn công không thể tự nhận danh tính của workload khác.

## 8. Phân tách khóa theo mục đích và môi trường

Không nên dùng một khóa riêng cho nhiều vai trò không liên quan. Phân tách khóa giúp giới hạn phạm vi ảnh hưởng và hỗ trợ thu hồi có chọn lọc.

Ví dụ về phân tách:

| Phạm vi | Khóa phù hợp | Nguyên tắc |
|---|---|---|
| Phát triển | Khóa thử nghiệm riêng | Không có quyền được tin cậy trong production |
| Kiểm thử tích hợp | Khóa môi trường kiểm thử | Chỉ đại diện cho dịch vụ kiểm thử |
| Production TLS | Khóa riêng của dịch vụ hoặc workload | Quyền sử dụng giới hạn theo endpoint và danh tính |
| Ký mã hoặc gói phát hành | Khóa ký chuyên biệt | Chỉ dịch vụ ký được phép sử dụng |
| CA trung gian | Khóa CA theo phạm vi phát hành | Kiểm soát nghiêm ngặt, giám sát và quy trình thu hồi |
| Sao lưu/khôi phục | Khóa hoặc vật liệu phục hồi theo chính sách | Phân quyền và kiểm toán riêng |

Việc tái sử dụng cùng khóa giữa môi trường phát triển và production làm tăng nguy cơ một máy thử nghiệm hoặc một repository ít được bảo vệ ảnh hưởng đến môi trường thật. Nếu khóa phát triển bị lộ, nó không nên có khả năng xác thực trong hệ thống production.

Cũng cần cân nhắc việc dùng một khóa cho nhiều hostname hoặc nhiều workload. Nếu một khóa đại diện cho quá nhiều danh tính, việc lộ khóa có thể ảnh hưởng đến nhiều dịch vụ. Chỉ gộp khi có lý do vận hành rõ ràng và phạm vi tin cậy đã được đánh giá.

## 9. Kiểm soát quy trình CI/CD và tự động hóa

Quy trình tích hợp, xây dựng và triển khai liên tục có thể truy cập repository, kho bí mật, máy chủ xây dựng và hệ thống phát hành. Một cấu hình quyền quá rộng có thể biến bước xây dựng thông thường thành đường truy cập khóa production.

### Tách quyền theo giai đoạn

- Bước kiểm tra mã nguồn chỉ cần đọc repository và chạy kiểm tra.
- Bước xây dựng không cần khóa production nếu không thực hiện thao tác ký hoặc xác thực cần thiết.
- Bước ký chỉ nhận quyền sử dụng khóa ký đúng gói và đúng phiên bản.
- Bước triển khai chỉ nhận quyền cấp bí mật cho workload mục tiêu.
- Bước phát hành không được tự động truy cập các khóa không liên quan.

### Hạn chế quyền của tác vụ tự động

Một tác vụ tự động có thể chạy trên mã do người khác đóng góp. Nếu tác vụ đó nhận sẵn quyền truy cập khóa production, mã không đáng tin có thể cố gắng đọc, sao chép hoặc sử dụng khóa.

Cần đánh giá:

- Tác vụ nào chạy trên thay đổi từ nhánh hoặc nguồn chưa được tin cậy?
- Khi nào bí mật được cấp vào môi trường thực thi?
- Quyền có được cấp theo từng tác vụ hay toàn bộ quy trình?
- Tác vụ có thể truy cập log, cache hoặc artifact của tác vụ khác không?
- Ai có thể sửa định nghĩa quy trình phát hành?
- Có yêu cầu phê duyệt riêng trước thao tác sử dụng khóa nhạy cảm không?

Việc che biến bí mật trong log không thay thế giới hạn quyền. Nếu một tác vụ có thể đọc khóa, nó có thể gửi khóa qua một kênh khác hoặc biến đổi nội dung để né bộ lọc log.

### Môi trường thực thi dùng một lần

Máy xây dựng hoặc môi trường thực thi tạm thời có thể giảm nguy cơ lưu khóa lâu dài, nếu được cấu hình đúng. Tuy nhiên, cần kiểm soát cả snapshot, cache, log, thư mục tạm, ổ đĩa và quyền quản trị. Một môi trường được gọi là tạm thời vẫn có thể để lại dữ liệu trong hệ thống lưu trữ phía sau.

## 10. Phát hiện khóa bị lộ

Phòng ngừa không loại bỏ hoàn toàn sai sót. Hệ thống cần phát hiện sớm và có quy trình xử lý.

### Tín hiệu phát hiện

- Công cụ quét repository tìm thấy khối dữ liệu giống khóa riêng.
- Gói phát hành chứa tệp khóa không có trong manifest cho phép.
- Log hoặc báo cáo lỗi chứa marker hoặc nội dung nghi là khóa.
- Một khóa được truy cập từ danh tính, thiết bị hoặc vị trí bất thường.
- Dịch vụ ký nhận yêu cầu sử dụng khóa ngoài lịch trình hoặc ngoài phạm vi.
- Chứng chỉ được cấp hoặc sử dụng ở một endpoint không được đăng ký.
- Khóa bị đưa vào bản sao lưu hoặc hệ thống lưu trữ không được phê duyệt.

Không phải mọi cảnh báo đều là sự cố thật. Công cụ quét có thể phát hiện ví dụ tài liệu, khóa giả lập hoặc dữ liệu mã hóa. Tuy nhiên, không được bỏ qua cảnh báo chỉ vì tệp nằm trong repository nội bộ hoặc có tên chứa từ test.

### Phân loại phát hiện

Khi đánh giá, cần xác định:

1. Dữ liệu có thực sự là khóa riêng không?
2. Khóa thuộc chứng chỉ, chủ thể hoặc môi trường nào?
3. Khóa có còn hiệu lực và còn được tin cậy không?
4. Khóa có thể đã được sao chép tới đâu?
5. Ai hoặc tiến trình nào có thể truy cập?
6. Có dấu hiệu sử dụng trái phép không?
7. Đây là khóa production, kiểm thử, CA hay khóa không còn được sử dụng?

Việc xác minh cần hạn chế người xem và tránh đưa khóa nguyên vẹn vào công cụ hoặc kênh không được phê duyệt. Có thể dùng dấu vân tay, định danh khóa, metadata và kho quản lý để đối chiếu.

## 11. Ứng phó khi khóa riêng bị lộ

Nếu có bằng chứng đáng tin cậy rằng khóa riêng đã xuất hiện ở nơi không được phép, hãy coi khóa đó có nguy cơ bị xâm phạm. Xóa tệp khỏi vị trí phát hiện không làm khóa trở nên an toàn trở lại.

Một quy trình ứng phó tổng quát:

### Bước 1: Kiểm soát sự cố

- Hạn chế quyền truy cập vào nơi đang chứa khóa.
- Ngăn việc phát hành hoặc sao chép thêm bản dựng có chứa khóa.
- Ghi nhận thời điểm phát hiện, nguồn phát hiện và người xử lý.
- Giữ bằng chứng cần thiết theo quy trình điều tra mà không nhân rộng bản sao bí mật.
- Thông báo cho người chịu trách nhiệm PKI hoặc quản lý khóa.

### Bước 2: Xác định phạm vi

- Xác định khóa thuộc chứng chỉ hoặc vai trò nào.
- Xác định thời điểm khóa có thể đã bị lộ.
- Tìm các bản sao trong repository, lịch sử, log, cache, artifact, gói, ảnh triển khai, bản sao lưu và hệ thống hỗ trợ.
- Xác định những dịch vụ hoặc bên tin cậy chấp nhận chứng chỉ tương ứng.
- Kiểm tra log sử dụng khóa và dấu hiệu cấp phát hoặc ký bất thường.

### Bước 3: Vô hiệu hóa và thay khóa

- Thu hồi chứng chỉ liên quan theo chính sách CA và hệ thống sử dụng.
- Chặn hoặc loại bỏ quyền sử dụng khóa trong kho quản lý.
- Tạo cặp khóa mới trong môi trường được kiểm soát.
- Gửi CSR mới và thực hiện quy trình xác minh, cấp phát.
- Cập nhật dịch vụ, thiết bị và bên phụ thuộc sang chứng chỉ mới.
- Xác nhận khóa cũ không còn được dùng trong quy trình vận hành.

Nếu khóa bị lộ là khóa CA, cần xử lý theo quy trình sự cố CA tương ứng, đánh giá các chứng chỉ đã được ký và thông báo tới các bên phụ thuộc. Mức độ ảnh hưởng có thể rộng hơn một dịch vụ đơn lẻ.

### Bước 4: Giảm phơi bày bản sao

Sau khi khóa đã được vô hiệu hóa hoặc thay thế:

- Loại bỏ khóa khỏi nhánh hiện tại và các gói đang phân phối.
- Làm sạch lịch sử repository theo quy trình được quản lý nếu cần.
- Xử lý artifact, cache, ảnh, log và bản sao lưu theo chính sách lưu trữ.
- Liên hệ các bên quản lý mirror, fork hoặc bản sao được biết đến.
- Kiểm tra lại các điểm lưu trữ có thể đã nhận khóa.

Không nên trì hoãn thu hồi hoặc thay khóa để chỉ tập trung viết lại lịch sử. Việc xóa bản sao giảm khả năng tiếp tục truy cập, nhưng không thể chứng minh không có bản sao bên ngoài đã được tạo.

### Bước 5: Xác minh phục hồi

- Xác minh chứng chỉ mới được cài đặt đúng.
- Kiểm tra các bên phụ thuộc đã chuyển sang khóa mới.
- Kiểm tra trạng thái thu hồi của chứng chỉ cũ theo chính sách.
- Quét lại các kho lưu trữ và gói phát hành liên quan.
- Rà soát nguyên nhân gốc và bổ sung kiểm soát để tránh lặp lại.
- Lưu hồ sơ sự cố, quyết định và kết quả xác minh.

## 12. Tình huống thực tế và cách xử lý

### Tình huống A: Khóa bị commit rồi xóa ở commit sau

Một thành viên vô tình thêm tệp khóa riêng vào repository. Sau khi phát hiện, họ xóa tệp ở commit tiếp theo.

**Vấn đề:** khóa vẫn có thể nằm trong lịch sử repository, clone, fork, mirror và bản sao lưu. Người có quyền đọc lịch sử cũ có thể lấy khóa.

**Cách xử lý:** coi khóa là có nguy cơ bị lộ; xác định chủ thể và chứng chỉ liên quan; thu hồi hoặc vô hiệu hóa theo chính sách; tạo khóa mới; kiểm kê các bản sao; sau đó làm sạch lịch sử và bổ sung quét phía máy chủ.

### Tình huống B: Log gỡ lỗi chứa nội dung khóa

Một thành phần ghi toàn bộ nội dung tệp cấu hình khi xảy ra lỗi. Tệp cấu hình chứa khóa riêng đã giải mã.

**Vấn đề:** log có thể được gửi đến hệ thống tập trung, nhà cung cấp hoặc nhóm có quyền truy cập rộng. Việc xóa tệp cấu hình không xóa log đã phát tán.

**Cách xử lý:** ngừng ghi dữ liệu nhạy cảm; giới hạn quyền và thời gian lưu log bị ảnh hưởng; xác định nơi log đã được chuyển đến; xử lý khóa như có nguy cơ bị lộ; thay khóa và kiểm tra lại cấu hình logging.

### Tình huống C: Khóa xuất hiện trong ảnh triển khai

Một bước đóng gói sao chép toàn bộ thư mục làm việc vào ảnh. Khóa riêng được dùng trong bước kiểm thử nằm trong thư mục đó.

**Vấn đề:** ảnh có thể được cache, đẩy lên registry và triển khai ở nhiều môi trường. Xóa khóa ở lớp sau có thể không xóa dữ liệu khỏi lớp ảnh trước.

**Cách xử lý:** ngừng phát hành ảnh bị ảnh hưởng; xác định các phiên bản ảnh và nơi đã triển khai; xử lý khóa; tạo ảnh mới từ đầu với danh sách tệp cho phép; quét nội dung ảnh cuối và các lớp có thể truy cập.

### Tình huống D: Khóa mã hóa được đưa vào gói phát hành

Một gói phát hành chứa tệp khóa riêng được mã hóa. Mật khẩu giải mã lại nằm trong cấu hình triển khai đi kèm.

**Vấn đề:** bản mã và mật khẩu cùng tồn tại trong phạm vi phân phối. Người lấy được cả hai có thể khôi phục khóa. Ngay cả khi mật khẩu chưa bị lộ, bản mã vẫn có thể bị sao chép và thử giải mã ngoại tuyến.

**Cách xử lý:** coi gói là có nguy cơ chứa khóa; xác định người nhận và bản sao; thay khóa nếu có khả năng truy cập trái phép; loại bỏ cả khóa và mật khẩu khỏi quy trình đóng gói; chuyển sang cấp bí mật lúc triển khai hoặc sử dụng dịch vụ quản lý khóa.

### Tình huống E: Khóa kiểm thử được dùng trong production

Một nhóm tái sử dụng khóa thử nghiệm để tiết kiệm thời gian cấu hình.

**Vấn đề:** khóa thử nghiệm có thể đã được chia sẻ rộng, lưu trong fixture hoặc repository. Khi được tin cậy trong production, phạm vi ảnh hưởng của việc lộ khóa tăng lên.

**Cách xử lý:** thay khóa production bằng khóa riêng được tạo và quản lý theo chính sách production; loại bỏ niềm tin vào khóa thử nghiệm ở môi trường thật; kiểm tra mọi dịch vụ đang chấp nhận khóa đó.

## 13. Đưa kiểm soát vào vòng đời phát triển và phát hành

Một chính sách hiệu quả cần áp dụng liên tục, không chỉ khi chuẩn bị phát hành.

| Giai đoạn | Kiểm soát cần có | Bằng chứng vận hành |
|---|---|---|
| Thiết kế | Phân loại khóa, xác định chủ thể và phạm vi tin cậy | Danh mục khóa và sơ đồ quyền |
| Tạo khóa | Tạo tại nơi được kiểm soát, chọn thuật toán phù hợp | Hồ sơ tạo khóa và định danh khóa |
| Phát triển | Không đưa khóa thật vào repository hoặc dữ liệu mẫu | Kết quả quét và quy tắc review |
| Xây dựng | Không sao chép khóa vào đầu ra, cache hoặc log | Báo cáo quét đầu ra và quyền tác vụ |
| Ký | Dùng dịch vụ hoặc phần cứng ký có kiểm soát | Nhật ký sử dụng khóa và mã phát hành |
| Đóng gói | Quét gói, lớp ảnh và nội dung lồng nhau | Manifest và kết quả kiểm tra gói |
| Triển khai | Cấp bí mật theo danh tính workload, môi trường và quyền tối thiểu | Hồ sơ cấp phát và quyền truy cập |
| Vận hành | Giám sát sử dụng, luân chuyển và thu hồi | Log kiểm toán và lịch vòng đời |
| Kết thúc | Vô hiệu hóa khóa, xử lý bản sao và cập nhật trust | Biên bản thu hồi và kết quả kiểm kê |

### Kiểm tra tự động cần có phạm vi rõ

Một bộ kiểm tra nên xác định:

- Những loại khóa và định dạng nào cần phát hiện.
- Các vị trí nào được quét: thay đổi mã, lịch sử, log, artifact, ảnh, package và bản sao lưu.
- Cách xử lý phát hiện có khả năng là khóa thật.
- Ai có quyền xác nhận false positive.
- Cách ngăn danh sách ngoại lệ trở thành đường bỏ qua vô hạn.
- Cách ghi nhận kết quả quét gắn với đúng phiên bản phát hành.

Nếu phải tạo khóa thử nghiệm cho kiểm thử, hãy dùng khóa giả lập hoặc khóa chuyên dụng không được tin cậy trong production. Không dùng khóa thật trong tài liệu mẫu hoặc bài kiểm thử chỉ để xác nhận công cụ nhận diện.

## 14. Checklist review bảo vệ khóa riêng

Trước khi hợp nhất thay đổi hoặc phát hành gói, hãy kiểm tra:

- [ ] Không có khóa riêng thật trong tệp nguồn, cấu hình, tài liệu, fixture hoặc lịch sử thay đổi mới.
- [ ] Repository được quét ở cả phía người phát triển và phía máy chủ.
- [ ] Quy tắc loại trừ tệp không bị xem nhầm là biện pháp xóa dữ liệu đã commit.
- [ ] Log, trace, crash dump và thông báo lỗi không chứa khóa hoặc dữ liệu đã giải mã.
- [ ] Biến môi trường và tham số tiến trình không bị ghi ra toàn bộ.
- [ ] Bản dựng không sao chép thư mục nhạy cảm vào đầu ra hoặc cache.
- [ ] Ảnh triển khai và các lớp ảnh không chứa khóa riêng.
- [ ] Gói phát hành được kiểm tra nội dung thực tế, kể cả tệp nén lồng nhau.
- [ ] Khóa production được tách khỏi phát triển, kiểm thử và dữ liệu mẫu.
- [ ] Quyền sử dụng khóa được cấp theo danh tính và nhu cầu tối thiểu.
- [ ] Khóa ký được sử dụng qua dịch vụ hoặc phần cứng bảo vệ khi phù hợp.
- [ ] Bí mật được cấp lúc chạy thay vì đóng gói tĩnh.
- [ ] Cache, artifact, bản sao lưu và log có chính sách truy cập và lưu giữ rõ ràng.
- [ ] Có quy trình phát hiện, thu hồi, thay khóa và xử lý các bản sao khi xảy ra lộ khóa.
- [ ] Kết quả quét và kiểm tra gắn với đúng phiên bản được phát hành.

## 15. Bài tập phân tích sự cố

Một nhóm phát triển chuẩn bị phát hành phiên bản mới. Trong quá trình review, công cụ quét phát hiện một khối dữ liệu có định dạng giống khóa riêng trong lịch sử repository. Nhóm xác nhận tệp đã bị xóa khỏi nhánh hiện tại. Cùng lúc, log của một tác vụ xây dựng có bản ghi cấu hình đã được che một phần, còn ảnh triển khai của phiên bản trước vẫn đang được lưu trong registry.

Hãy xây dựng phương án xử lý và trả lời:

1. Vì sao việc xóa tệp khỏi nhánh hiện tại chưa đủ để kết luận khóa an toàn?
2. Cần kiểm tra những bản sao nào ngoài repository?
3. Làm thế nào xác định khóa thuộc chứng chỉ hoặc vai trò nào mà không sao chép nội dung khóa vào ticket?
4. Khi nào cần thu hồi chứng chỉ và tạo cặp khóa mới?
5. Cần xử lý log, ảnh triển khai và cache theo thứ tự nào để giảm tiếp tục phơi bày?
6. Làm sao xác định phiên bản nào đã chứa khóa và những môi trường nào đã triển khai?
7. Kiểm soát nào cần bổ sung để ngăn khóa đi vào lịch sử repository và đầu ra xây dựng?
8. Ai cần phê duyệt việc khôi phục phát hành sau khi thay khóa và xác minh các bên phụ thuộc?

**Gợi ý tự kiểm tra:**

- Lịch sử repository, bản clone, fork, mirror và bản sao lưu có thể còn giữ khóa.
- Log và ảnh triển khai cần được kiểm kê theo mã phiên bản và nơi lưu trữ.
- Có thể đối chiếu bằng dấu vân tay khóa, serial chứng chỉ, mã tham chiếu và hồ sơ quản lý thay vì chia sẻ khóa nguyên vẹn.
- Nếu khóa thật đã vượt khỏi phạm vi kiểm soát, cần coi là có nguy cơ bị xâm phạm và thực hiện thu hồi hoặc thay thế theo chính sách.
- Việc xóa bản sao giảm phơi bày nhưng không thay thế thay khóa.
- Chỉ khôi phục phát hành khi khóa mới đã được triển khai, các bên phụ thuộc đã chuyển đổi và kiểm tra không còn phát hiện khóa cũ trong đầu ra được quản lý.

Khóa riêng cần được bảo vệ xuyên suốt từ lúc tạo đến khi thu hồi. Kho mã, log, bản dựng, cache, ảnh triển khai và gói phát hành đều có thể tạo thêm bản sao ngoài dự kiến. Thiết kế an toàn giảm số nơi chứa khóa, giới hạn quyền sử dụng, quét ở nhiều ranh giới và chuẩn bị sẵn quy trình ứng phó. Khi khóa đã bị lộ, việc xóa tệp chỉ giảm phơi bày; cần đánh giá phạm vi, vô hiệu hóa hoặc thay khóa và xác minh các hệ thống phụ thuộc đã chuyển sang thông tin xác thực mới.
