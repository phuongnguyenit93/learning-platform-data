# Kiểm kê chứng chỉ, chủ sở hữu và cảnh báo hết hạn

Chứng chỉ số chỉ duy trì giá trị xác thực khi còn phù hợp với danh tính, mục đích sử dụng, chuỗi tin cậy và thời hạn hiệu lực. Trong một tổ chức có nhiều dịch vụ, thiết bị, workload và môi trường, chứng chỉ thường được phát hành bởi nhiều CA, lưu ở nhiều vị trí và do nhiều nhóm vận hành quản lý. Nếu không có kiểm kê tập trung và chủ sở hữu rõ ràng, một chứng chỉ có thể hết hạn mà không ai nhận cảnh báo, hoặc bị thay đổi mà dịch vụ phụ thuộc không được cập nhật.

Kiểm kê chứng chỉ là quá trình phát hiện, ghi nhận, đối chiếu và duy trì thông tin về các chứng chỉ mà tổ chức sử dụng hoặc chịu trách nhiệm. Quản lý chủ sở hữu xác định ai chịu trách nhiệm về dịch vụ, chứng chỉ, việc gia hạn và phản ứng khi có sự cố. Cảnh báo hết hạn biến dữ liệu kiểm kê thành hành động có thời hạn, giúp đội ngũ thay thế chứng chỉ trước khi dịch vụ bị gián đoạn.

Bài học tập trung vào quản trị và vận hành bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Vì sao cần kiểm kê chứng chỉ?

Chứng chỉ có thể xuất hiện ở nhiều nơi: điểm cuối TLS công khai, dịch vụ nội bộ, gateway, thiết bị mạng, thiết bị đầu cuối, workload, hệ thống ký tài liệu, hệ thống xác thực máy khách hoặc kho khóa của một ứng dụng. Một số chứng chỉ được quản lý tự động bởi CA hoặc nền tảng; một số được tạo thủ công, mua từ nhà cung cấp hoặc được nhúng trong thiết bị.

Nếu chỉ dựa vào danh sách chứng chỉ do một CA cung cấp, tổ chức có thể bỏ sót chứng chỉ từ CA khác, chứng chỉ tự ký, chứng chỉ được nhập thủ công hoặc chứng chỉ nằm trong môi trường không kết nối với CA. Nếu chỉ quét các dịch vụ đang hoạt động, tổ chức có thể không thấy chứng chỉ máy khách, chứng chỉ chưa được triển khai, chứng chỉ trong kho lưu trữ hoặc endpoint tạm thời đang ngừng hoạt động.

Kiểm kê đầy đủ giúp tổ chức:

- Biết chứng chỉ nào đang được sử dụng, ở đâu và cho dịch vụ hoặc chủ thể nào.
- Xác định chứng chỉ sắp hết hạn, đã hết hạn, bị thu hồi hoặc dùng cấu hình không còn đáp ứng chính sách.
- Tìm được người hoặc nhóm chịu trách nhiệm xử lý từng chứng chỉ.
- Lập kế hoạch gia hạn, thay khóa, triển khai chứng chỉ mới và gỡ bỏ chứng chỉ cũ.
- Phát hiện chứng chỉ không rõ nguồn gốc, không có chủ sở hữu hoặc nằm ngoài quy trình cấp phát được phê duyệt.
- Hỗ trợ ứng phó khi khóa riêng bị lộ, CA bị xâm phạm hoặc chính sách tin cậy thay đổi.
- Cung cấp bằng chứng cho kiểm toán, quản trị rủi ro và kế hoạch duy trì dịch vụ.

Mục tiêu không chỉ là đếm số lượng chứng chỉ. Một bản ghi chỉ hữu ích khi có thể trả lời được chứng chỉ thuộc về ai, đang bảo vệ tài nguyên nào, có thể được thay thế bằng cách nào và ai sẽ hành động khi trạng thái thay đổi.

## Những gì cần được ghi trong danh mục

Một bản ghi kiểm kê nên chứa đủ thông tin để nhận diện chứng chỉ, tìm vị trí sử dụng, đánh giá rủi ro và điều phối xử lý. Không phải mọi tổ chức đều cần cùng một bộ trường, nhưng các nhóm thông tin sau thường cần thiết.

| Nhóm thông tin | Trường tiêu biểu | Mục đích |
|---|---|---|
| Định danh chứng chỉ | Fingerprint, serial number, issuer, Subject, SAN | Phân biệt chứng chỉ và xác định bên phát hành, chủ thể được chứng thực |
| Hiệu lực | Not Before, Not After, trạng thái hiện tại, thời điểm phát hiện | Theo dõi thời hạn và tình trạng sử dụng |
| Mật mã | Thuật toán chữ ký, loại khóa, kích thước hoặc tham số khóa, Key Usage, EKU | Đánh giá khả năng tương thích và chính sách an ninh |
| Chuỗi tin cậy | CA trung gian, trust anchor hoặc miền tin cậy, trạng thái thu hồi | Hiểu điều kiện xác minh và phụ thuộc PKI |
| Vị trí | Hostname, endpoint, thiết bị, kho khóa hoặc hệ thống lưu trữ, môi trường | Tìm nơi cần triển khai hoặc thay thế chứng chỉ |
| Dịch vụ và mục đích | Tên dịch vụ, chức năng, loại xác thực, tài nguyên được bảo vệ | Đánh giá tác động khi chứng chỉ hết hạn hoặc bị thu hồi |
| Trách nhiệm | Chủ sở hữu dịch vụ, chủ sở hữu kỹ thuật, nhóm vận hành, người dự phòng | Xác định người nhận cảnh báo và người thực hiện xử lý |
| Vòng đời | CA cấp phát, phương thức cấp, quy trình gia hạn, ngày thay gần nhất | Lập kế hoạch thay thế và xác định mức tự động hóa |
| Quản trị | Mức độ quan trọng, nguồn phát hiện, trạng thái phê duyệt, ngoại lệ | Ưu tiên xử lý và phục vụ kiểm toán |

Một ví dụ bản ghi ở mức khái niệm:

```yaml
certificate:
  fingerprint: "<dấu-vân-tay-chứng-chỉ>"
  serial_number: "<số-sê-ri>"
  issuer: "<CA-phát-hành>"
  subject: "<chủ-thể>"
  san:
    - "<định-danh-dịch-vụ>"
  not_after: "<thời-điểm-hết-hạn-UTC>"
  key_usage: "<mục-đích-khóa>"
  location: "<endpoint-hoặc-kho-khóa>"
  service: "<dịch-vụ>"
  environment: "<môi-trường>"
  owner_team: "<nhóm-chịu-trách-nhiệm>"
  renewal_method: "<quy-trình-gia-hạn>"
  criticality: "<mức-độ-quan-trọng>"
```

Đây chỉ là ví dụ về cấu trúc dữ liệu. Tên trường, định dạng và quy trình lưu trữ cần phù hợp với chính sách của tổ chức. Danh mục không được chứa khóa riêng, mật khẩu kho khóa, mã truy cập hoặc bí mật có thể dùng để mạo danh chủ thể. Có thể lưu tham chiếu đến hệ thống quản lý bí mật hoặc kho khóa được kiểm soát, nhưng quyền truy cập bí mật phải được quản lý riêng.

### Nhận diện duy nhất và các lần cấp lại

Một dịch vụ có thể có nhiều chứng chỉ cho cùng tên DNS, chẳng hạn trong quá trình chuyển đổi từ chứng chỉ cũ sang chứng chỉ mới. Không nên dùng riêng Subject hoặc SAN làm khóa định danh bản ghi vì nhiều chứng chỉ có thể cùng chứa một tên. Fingerprint nhận diện một chứng chỉ cụ thể; serial number cần được kết hợp với issuer vì các CA khác nhau có thể dùng cùng một số sê-ri.

Khi cấp lại, chứng chỉ mới thường có fingerprint và serial number khác. Danh mục nên giữ quan hệ giữa phiên bản cũ và mới, trạng thái triển khai, thời điểm chuyển đổi và thời điểm chứng chỉ cũ được gỡ bỏ. Việc ghi đè bản ghi cũ sẽ làm mất lịch sử cần thiết cho điều tra và kiểm toán.

## Phát hiện chứng chỉ từ nhiều nguồn

Không có một nguồn phát hiện duy nhất bao phủ mọi chứng chỉ. Nên kết hợp các nguồn có phạm vi khác nhau và đối chiếu kết quả để giảm điểm mù.

| Nguồn phát hiện | Có thể tìm thấy | Giới hạn cần lưu ý |
|---|---|---|
| Hệ thống CA và cổng đăng ký | Chứng chỉ đã phát hành, requester, thời hạn và thông tin cấp phát | Không nhất thiết biết chứng chỉ đang được triển khai ở đâu; có thể bỏ sót CA ngoài tổ chức |
| Quét TLS endpoint | Chứng chỉ máy chủ đang được trình bày tại endpoint có thể truy cập | Không thấy mọi chứng chỉ máy khách, chứng chỉ chưa triển khai hoặc endpoint không thể quét |
| Hệ thống quản lý tài sản và dịch vụ | Quan hệ giữa hostname, thiết bị, ứng dụng, môi trường và nhóm sở hữu | Có thể thiếu thông tin chứng chỉ cụ thể hoặc dữ liệu chưa cập nhật |
| Kho khóa và cấu hình dịch vụ | Chứng chỉ được tham chiếu trong cấu hình hoặc kho lưu trữ | Cần quyền truy cập có kiểm soát; không thu thập hoặc xuất khóa riêng |
| Nền tảng hạ tầng và dịch vụ đám mây | Chứng chỉ gắn với load balancer, gateway, ingress hoặc dịch vụ được quản lý | Phạm vi phụ thuộc tài khoản, vùng, dự án và quyền truy cập được cấu hình |
| Certificate Transparency (CT) | Chứng chỉ công khai được ghi vào log CT | Không phải danh mục đầy đủ cho PKI nội bộ hoặc chứng chỉ không thuộc phạm vi CT |
| Nhà cung cấp và đối tác | Chứng chỉ dùng trong kết nối hoặc thiết bị do bên ngoài quản lý | Cần quy định trách nhiệm cung cấp thông tin, cảnh báo và thay thế |

Kết quả phát hiện cần được chuẩn hóa, loại bỏ bản ghi trùng và liên kết với tài sản hoặc dịch vụ. Quét endpoint có thể thấy chứng chỉ đang được phục vụ nhưng không biết đó là chứng chỉ nào trong kho cấu hình của tổ chức; nguồn CA có thể biết chứng chỉ đã cấp nhưng không biết nó còn đang được dùng hay không. Đối chiếu hai nguồn giúp tìm chứng chỉ đã cấp nhưng không còn triển khai và chứng chỉ đang hoạt động nhưng không có trong danh mục cấp phát.

### Phạm vi và độ tin cậy của dữ liệu phát hiện

Mỗi bản ghi nên lưu nguồn phát hiện, thời điểm phát hiện gần nhất và mức độ chắc chắn của quan hệ giữa chứng chỉ với dịch vụ. Một chứng chỉ lấy từ endpoint có thể xác nhận nó đang được trình bày tại endpoint đó vào thời điểm quét; nó chưa chắc xác định được chủ sở hữu nghiệp vụ. Một chứng chỉ từ CA có thể chứng minh CA đã cấp nó, nhưng chưa chứng minh nó đã được cài đặt thành công.

Các nguồn có thể bỏ sót do quyền truy cập không đầy đủ, endpoint tạm ngừng, thiết bị ngoại tuyến, cache, mạng phân đoạn hoặc hệ thống của đối tác. Vì vậy, kiểm kê cần có lịch đồng bộ và quy trình xác nhận của chủ sở hữu. Bản ghi không được xem là đầy đủ chỉ vì một lần quét không tìm thấy chứng chỉ khác.

## Xác định chủ sở hữu và trách nhiệm

Chứng chỉ cần có chủ sở hữu chịu trách nhiệm xuyên suốt vòng đời. Chủ sở hữu không nhất thiết là tên Subject trong chứng chỉ, người tạo CSR hoặc người có quyền sử dụng khóa riêng. Một chứng chỉ có thể đại diện cho dịch vụ do một nhóm sở hữu, được nhóm nền tảng triển khai và được một nhà cung cấp vận hành.

Nên xác định rõ các vai trò:

- **Chủ sở hữu nghiệp vụ hoặc dịch vụ:** chịu trách nhiệm về mục đích, mức độ quan trọng và tác động khi dịch vụ mất khả năng xác thực.
- **Chủ sở hữu kỹ thuật:** hiểu cấu hình, endpoint, phụ thuộc và cách triển khai chứng chỉ mới.
- **Nhóm vận hành PKI hoặc bảo mật:** quản lý chính sách, CA, quy trình phát hành, kiểm tra và hỗ trợ xử lý sự cố.
- **Người phê duyệt:** xác nhận thay đổi hoặc gia hạn phù hợp với quyền và quy trình của tổ chức.
- **Người dự phòng hoặc nhóm thay thế:** tiếp nhận cảnh báo khi chủ sở hữu chính vắng mặt hoặc không còn đảm nhiệm vai trò.
- **Nhà cung cấp hoặc đối tác:** thực hiện phần công việc đã được hợp đồng phân định và cung cấp bằng chứng hoàn thành.

Một người có thể đảm nhiệm nhiều vai trò ở hệ thống nhỏ, nhưng trách nhiệm cần được ghi nhận. Không nên gán mọi chứng chỉ cho một hộp thư chung mà không có nhóm xử lý và thời hạn phản hồi. Hộp thư chung có thể nhận cảnh báo, nhưng phải có người chịu trách nhiệm xác nhận và theo dõi đến khi đóng việc.

### Quy tắc gán chủ sở hữu

Khi phát hiện chứng chỉ mới, quy trình cần tìm chủ sở hữu từ những nguồn có thẩm quyền như danh mục dịch vụ, hệ thống quản lý tài sản, hồ sơ đăng ký chứng chỉ hoặc quan hệ sở hữu endpoint. Nếu không xác định được chủ sở hữu, bản ghi phải được đánh dấu rõ là chưa có owner và chuyển đến nhóm quản trị phù hợp để phân loại.

Không nên tự suy ra owner chỉ từ địa chỉ email trong Subject, tên máy, tên miền hoặc người đã tạo CSR. Những dữ liệu đó có thể hỗ trợ điều tra nhưng không nhất thiết phản ánh trách nhiệm hiện tại. Chủ sở hữu cần xác nhận rằng họ chịu trách nhiệm với dịch vụ, biết cách gia hạn và có quyền điều phối thay đổi.

Khi dịch vụ chuyển nhóm, thiết bị được bàn giao hoặc nhà cung cấp thay đổi, danh mục phải cập nhật owner và quy trình liên hệ. Thay đổi chủ sở hữu là một sự kiện vòng đời cần được kiểm soát tương tự thay đổi cấu hình chứng chỉ.

## Theo dõi vòng đời và trạng thái chứng chỉ

Danh mục nên biểu diễn vòng đời thay vì chỉ lưu ngày hết hạn. Các trạng thái có thể gồm:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Discovered | Đã phát hiện nhưng chưa xác nhận đầy đủ nguồn và owner | Xác minh, phân loại và gán owner |
| Approved/Active | Đã xác nhận và đang được sử dụng theo chính sách | Theo dõi thời hạn, chuỗi tin cậy và trạng thái |
| Renewal planned | Đã có kế hoạch gia hạn hoặc thay thế | Theo dõi tiến độ và ngày hoàn tất dự kiến |
| Issued | Chứng chỉ mới đã được CA cấp | Kiểm tra nội dung và chuẩn bị triển khai |
| Deployed/Verified | Chứng chỉ mới đã được triển khai và xác minh tại các điểm sử dụng | Theo dõi ổn định, cập nhật quan hệ với chứng chỉ cũ |
| Expiring | Đang đến gần thời hạn hết hiệu lực | Thực hiện gia hạn theo mức ưu tiên |
| Expired | Đã quá thời điểm hết hạn | Đánh giá tác động, thay thế khẩn cấp hoặc ngừng sử dụng |
| Revoked | Chứng chỉ đã bị thu hồi | Ngừng tin cậy, thay thế và kiểm tra mọi nơi còn sử dụng |
| Retired | Không còn được sử dụng và đã được gỡ khỏi các vị trí liên quan | Lưu lịch sử và bằng chứng gỡ bỏ |

Trạng thái nên được cập nhật từ sự kiện phát hành, triển khai, kiểm tra endpoint, thu hồi và xác nhận của owner. Không đánh dấu chứng chỉ cũ là `Retired` chỉ vì chứng chỉ mới đã được cấp; cần xác minh mọi điểm sử dụng đã chuyển đổi và chứng chỉ cũ không còn được trình bày hoặc tham chiếu.

Ngoài ngày hết hạn của chứng chỉ đầu cuối, hệ thống nên theo dõi thời hạn và trạng thái của CA trung gian, trust anchor, CRL và các điểm phụ thuộc khác theo chính sách. Một chứng chỉ máy chủ còn hạn vẫn có thể không xác minh được nếu CA trung gian đã hết hạn, bị thu hồi hoặc không còn được tin cậy. Theo dõi chỉ leaf certificate sẽ không phát hiện mọi nguyên nhân làm hỏng chuỗi tin cậy.

## Thiết kế cảnh báo hết hạn

Cảnh báo cần được gửi đủ sớm để owner có thể xác minh yêu cầu, xin phê duyệt, phát hành chứng chỉ mới, triển khai trên các điểm sử dụng và kiểm tra kết quả. Thời gian chuẩn bị phụ thuộc loại chứng chỉ, mức độ quan trọng của dịch vụ, thời gian xử lý của CA, quy trình thay đổi và khả năng tự động hóa.

Một lịch cảnh báo có thể dùng các mốc trước ngày hết hạn, ví dụ 90, 60, 30, 14, 7 và 1 ngày. Đây chỉ là ví dụ tham khảo; tổ chức cần chọn mốc phù hợp với thời gian gia hạn thực tế và mức rủi ro. Chứng chỉ được gia hạn tự động và kiểm thử đầy đủ có thể cần lịch khác với chứng chỉ cho hệ thống quan trọng phải phê duyệt thủ công hoặc phụ thuộc nhà cung cấp.

### Tính thời gian còn lại

Thời gian còn lại nên được tính từ thời điểm UTC hiện tại đến `Not After` của chứng chỉ. Việc lưu và so sánh thời điểm theo một chuẩn thống nhất giúp giảm sai lệch do múi giờ, giờ mùa hè hoặc cấu hình máy chủ. Hệ thống cũng cần đồng bộ đồng hồ và theo dõi sai lệch thời gian vì đồng hồ sai có thể làm cảnh báo đến muộn hoặc phát sinh cảnh báo giả.

Về mặt logic:

```text
remaining_time = certificate.not_after_utc - current_time_utc

if certificate.status is active and remaining_time <= alert_threshold:
    create_or_update_expiration_alert(certificate, owner, remaining_time)
```

Điều kiện thực tế cần tính thêm trạng thái thu hồi, chứng chỉ đã được thay thế hay chưa, owner hiện tại, ngoại lệ đã phê duyệt và việc cảnh báo trước đó đã được xử lý hay chưa. Không tiếp tục gửi cảnh báo hết hạn cho chứng chỉ đã được gỡ bỏ và xác nhận nghỉ sử dụng; ngược lại, không đóng cảnh báo chỉ vì một chứng chỉ mới đã được cấp nếu nó chưa được triển khai.

### Mức ưu tiên và lịch cảnh báo

Không nên chỉ dùng số ngày còn lại để quyết định mức độ nghiêm trọng. Cần kết hợp thời gian còn lại với mức quan trọng của dịch vụ, phạm vi ảnh hưởng, khả năng gia hạn tự động, độ phức tạp triển khai và mức độ chắc chắn về owner.

| Tình huống | Mức xử lý gợi ý | Hành động |
|---|---|---|
| Còn nhiều thời gian, owner đã xác nhận kế hoạch | Theo dõi | Giữ lịch nhắc và cập nhật tiến độ |
| Đến mốc chuẩn bị gia hạn nhưng chưa có kế hoạch | Cần hành động | Gửi owner, tạo công việc và yêu cầu ngày hoàn tất dự kiến |
| Gần hết hạn, dịch vụ quan trọng hoặc gia hạn phụ thuộc nhiều nhóm | Ưu tiên cao | Escalate đến quản lý dịch vụ và nhóm PKI; theo dõi thường xuyên hơn |
| Sắp hết hạn hoặc đã hết hạn khi dịch vụ còn hoạt động | Khẩn cấp | Kích hoạt quy trình xử lý sự cố hoặc thay thế khẩn cấp theo chính sách |
| Không có owner hoặc owner không phản hồi | Rủi ro quản trị | Chuyển đến nhóm chịu trách nhiệm danh mục và quản lý dịch vụ để xác định owner |
| Đã thu hồi do nghi ngờ khóa bị lộ | Sự cố bảo mật | Xử lý ngay theo quy trình compromise; không chờ lịch cảnh báo hết hạn |

Cảnh báo hết hạn và cảnh báo thu hồi là hai loại sự kiện khác nhau. Chứng chỉ bị thu hồi có thể cần ngừng tin cậy ngay cả khi còn nhiều tháng hiệu lực. Không được trì hoãn xử lý thu hồi cho đến mốc cảnh báo hết hạn tiếp theo.

## Nội dung và luồng xử lý cảnh báo

Một cảnh báo hữu ích phải cung cấp đủ thông tin để người nhận hành động mà không phải tự tìm lại toàn bộ hồ sơ. Tối thiểu nên có:

- Tên dịch vụ, môi trường và vị trí sử dụng chứng chỉ.
- Subject/SAN, issuer và fingerprint hoặc serial để nhận diện chính xác.
- Thời điểm hết hạn theo UTC và thời gian còn lại.
- Mức độ quan trọng và tác động dự kiến nếu chứng chỉ hết hạn.
- Chủ sở hữu dịch vụ, nhóm kỹ thuật, người dự phòng và nhóm hỗ trợ PKI.
- Quy trình gia hạn, liên kết đến công việc hoặc hướng dẫn nội bộ nếu có.
- Trạng thái gia hạn và thời hạn phản hồi cần thiết.

Luồng xử lý nên có trạng thái và người chịu trách nhiệm:

```mermaid
flowchart TD
    A[Phát hiện chứng chỉ đến ngưỡng cảnh báo] --> B[Đối chiếu trạng thái và owner]
    B --> C{Đã có chứng chỉ thay thế được xác minh?}
    C -- Có --> D[Kiểm tra triển khai tại mọi điểm sử dụng]
    D --> E{Đã chuyển đổi hoàn tất?}
    E -- Có --> F[Đóng cảnh báo và lưu bằng chứng]
    E -- Không --> G[Theo dõi các điểm còn dùng chứng chỉ cũ]
    C -- Không --> H[Gửi cảnh báo và tạo công việc gia hạn]
    H --> I{Owner phản hồi đúng hạn?}
    I -- Có --> J[Theo dõi phát hành và triển khai]
    I -- Không --> K[Escalate đến quản lý và nhóm PKI]
    J --> D
    K --> J
```

Một cảnh báo không nên được xem là hoàn thành chỉ vì email hoặc thông báo đã được gửi. Cần có xác nhận owner, kế hoạch, người thực hiện, ngày dự kiến và bằng chứng chứng chỉ mới đã hoạt động. Nếu cảnh báo bị bỏ qua, hệ thống cần tự động chuyển cấp theo thời hạn đã quy định.

### Chống cảnh báo trùng và cảnh báo mệt mỏi

Quét thường xuyên có thể tạo ra nhiều cảnh báo giống nhau cho cùng một chứng chỉ. Hệ thống nên dùng định danh ổn định của chứng chỉ và trạng thái cảnh báo để cập nhật một sự kiện đang mở, thay vì tạo công việc mới mỗi lần quét. Có thể gửi nhắc lại theo lịch, nhưng cần giữ nguyên người chịu trách nhiệm và lịch sử trao đổi.

Nên phân biệt:

- **Cảnh báo mới:** chứng chỉ lần đầu đi vào ngưỡng cần hành động.
- **Nhắc lại:** cảnh báo đang mở chưa có tiến triển hoặc chưa được xác nhận.
- **Escalation:** vượt quá thời hạn phản hồi hoặc mức rủi ro tăng.
- **Đã xử lý:** chứng chỉ mới được triển khai và xác minh, hoặc chứng chỉ cũ đã được gỡ bỏ theo quy trình.
- **Ngoại lệ:** owner có lý do được phê duyệt để giữ một chứng chỉ trong thời hạn nhất định, kèm biện pháp giảm thiểu và ngày hết hạn ngoại lệ.

Không nên tắt cảnh báo vô thời hạn chỉ vì owner đã nhận thông báo. Ngoại lệ cần có người phê duyệt, phạm vi, lý do, ngày xem xét lại và điều kiện kết thúc. Chứng chỉ sắp hết hạn không thể được xem là an toàn chỉ vì có một ticket đang mở.

## Quy trình gia hạn và xác minh sau thay thế

Gia hạn thành công không chỉ là nhận được tệp chứng chỉ mới. Chứng chỉ phải được phát hành cho đúng chủ thể, có khóa công khai tương ứng với khóa riêng được quản lý, đáp ứng chính sách và được triển khai tại mọi điểm sử dụng.

Một quy trình thay thế có kiểm soát thường gồm:

1. Xác nhận owner, mục đích, SAN, môi trường và danh sách điểm sử dụng.
2. Xác định có cần tạo cặp khóa mới hay không theo chính sách; bảo vệ khóa riêng trong toàn bộ quá trình.
3. Gửi yêu cầu gia hạn hoặc cấp mới, hoàn thành thẩm tra và phê duyệt cần thiết.
4. Kiểm tra chứng chỉ mới: chuỗi tin cậy, tên/định danh, thời hạn, Key Usage, EKU, thuật toán và trạng thái.
5. Phân phối chứng chỉ đến các điểm sử dụng qua kênh và quy trình được kiểm soát.
6. Cập nhật cấu hình, reload hoặc triển khai theo cách phù hợp với dịch vụ.
7. Kiểm tra từ góc nhìn của bên kết nối rằng chứng chỉ mới thực sự được trình bày và được chấp nhận.
8. Theo dõi lỗi sau chuyển đổi, giữ phương án khôi phục phù hợp và xác nhận mọi điểm sử dụng đã chuyển.
9. Gỡ chứng chỉ cũ khỏi cấu hình hoặc kho không còn cần thiết; cập nhật trạng thái và lịch sử trong danh mục.

Trong giai đoạn chuyển đổi, có thể cần cho phép chứng chỉ cũ và mới cùng tồn tại trong một khoảng thời gian được kiểm soát. Điều này giúp tránh gián đoạn khi nhiều nút hoặc client chưa chuyển đồng thời. Tuy nhiên, khoảng chồng lấn phải có giới hạn và không được giữ khóa hoặc chứng chỉ cũ lâu hơn mức cần thiết.

Nếu gia hạn thất bại, cần xác định nguyên nhân: thẩm tra chưa xong, CA không sẵn sàng, yêu cầu sai định danh, khóa không phù hợp, cấu hình chưa được triển khai hoặc dịch vụ không nạp chứng chỉ mới. Owner và nhóm hỗ trợ cần biết ai xử lý từng bước; không nên chỉ chuyển cảnh báo giữa các nhóm mà không có một người chịu trách nhiệm điều phối.

## Chứng chỉ không có owner hoặc không còn sử dụng

Chứng chỉ không có chủ sở hữu là rủi ro quản trị vì không có người chịu trách nhiệm xác nhận mục đích, gia hạn hoặc thu hồi. Khi phát hiện, cần phân loại theo vị trí, tên dịch vụ, issuer, SAN, tài sản liên quan và nguồn phát hiện. Chuyển bản ghi cho nhóm quản lý tài sản hoặc nhóm PKI để xác định owner; đặt thời hạn xử lý và theo dõi đến khi có quyết định.

Không nên tự động xóa chứng chỉ chỉ vì không tìm được owner. Nó có thể đang bảo vệ một dịch vụ ít được sử dụng hoặc một thiết bị quan trọng không xuất hiện trong danh mục mới. Cần xác minh với chủ sở hữu hạ tầng và quan sát điểm sử dụng trước khi gỡ bỏ. Nếu xác nhận không còn sử dụng, lưu bằng chứng và chuyển trạng thái `Retired`.

Chứng chỉ không rõ nguồn phát hành, tự ký ngoài quy trình hoặc dùng thuật toán không còn được chấp nhận cần được đánh dấu để điều tra. Quyết định chấp nhận, thay thế hoặc gỡ bỏ phải theo chính sách và mức tác động; không được bỏ qua chỉ vì chứng chỉ chưa hết hạn.

## Chỉ số vận hành và báo cáo

Một chương trình kiểm kê nên theo dõi cả chất lượng dữ liệu và khả năng xử lý. Các chỉ số hữu ích có thể gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Tổng chứng chỉ đang hoạt động | Quy mô danh mục theo phạm vi và môi trường |
| Tỷ lệ chứng chỉ có owner xác nhận | Mức độ rõ ràng về trách nhiệm |
| Số chứng chỉ không rõ nguồn hoặc không có owner | Khoảng trống kiểm kê và quản trị |
| Số chứng chỉ trong từng ngưỡng hết hạn | Khối lượng công việc cần xử lý theo thời gian |
| Tỷ lệ gia hạn hoàn tất trước hạn | Hiệu quả của quy trình vòng đời |
| Số chứng chỉ hết hạn vẫn đang được trình bày | Rủi ro gián đoạn và điểm yếu vận hành |
| Thời gian trung bình từ cảnh báo đến triển khai | Khả năng phản hồi của các nhóm |
| Tỷ lệ cảnh báo quá hạn hoặc bị escalation | Mức độ tuân thủ quy trình và khả năng điều phối |
| Số chứng chỉ bị thu hồi nhưng vẫn còn được sử dụng | Rủi ro bảo mật cần xử lý ngay |

Các chỉ số cần được phân đoạn theo mức độ quan trọng, CA, môi trường, nhóm owner và loại chứng chỉ. Một tỷ lệ tổng thể tốt có thể che giấu một số chứng chỉ cực kỳ quan trọng sắp hết hạn. Báo cáo nên nêu cả xu hướng, các trường hợp ngoại lệ và hành động khắc phục, không chỉ hiển thị số lượng.

## Các lỗi kiểm kê và cảnh báo thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Chỉ lấy dữ liệu từ một CA | Bỏ sót chứng chỉ từ CA khác, tự ký hoặc nhập thủ công | Kết hợp nhiều nguồn phát hiện và đối chiếu định kỳ |
| Dùng Subject làm định danh duy nhất | Gộp nhầm nhiều chứng chỉ hoặc mất lịch sử cấp lại | Dùng fingerprint; kết hợp serial với issuer |
| Không ghi vị trí triển khai | Không biết cần thay chứng chỉ ở endpoint hoặc kho nào | Liên kết bản ghi với tài sản, dịch vụ, môi trường và điểm sử dụng |
| Không có owner hoặc owner đã rời vai trò | Cảnh báo không được xử lý | Có owner chính, người dự phòng và quy trình cập nhật quyền sở hữu |
| Chỉ cảnh báo một lần | Thông báo có thể bị bỏ qua mà không được theo dõi | Nhắc lại, escalation và trạng thái công việc rõ ràng |
| Đóng cảnh báo khi CA đã cấp chứng chỉ mới | Dịch vụ vẫn có thể đang trình bày chứng chỉ cũ | Chỉ đóng sau khi xác minh triển khai ở mọi điểm sử dụng |
| Không theo dõi CA trung gian hoặc trạng thái thu hồi | Chuỗi tin cậy có thể lỗi dù leaf certificate còn hạn | Theo dõi phụ thuộc chuỗi và sự kiện thu hồi |
| Lưu khóa riêng trong danh mục | Tăng nguy cơ lộ bí mật và mạo danh | Chỉ lưu metadata và tham chiếu đến kho khóa được bảo vệ |
| Tắt cảnh báo bằng ngoại lệ vô thời hạn | Rủi ro hết hạn bị che khuất | Ngoại lệ có phê duyệt, thời hạn và biện pháp giảm thiểu |
| Không kiểm tra đồng hồ | Cảnh báo sai thời điểm hoặc kiểm tra thời hạn không chính xác | Đồng bộ thời gian và giám sát sai lệch |

## Tiêu chí kiểm thử và review

Khi đánh giá một quy trình kiểm kê và cảnh báo, cần xác minh:

1. Các nguồn phát hiện bao phủ CA nội bộ, CA bên ngoài, endpoint, kho khóa, thiết bị và dịch vụ được quản lý trong phạm vi tổ chức.
2. Bản ghi có fingerprint, issuer, serial, SAN, thời hạn, mục đích, vị trí và nguồn phát hiện đủ để nhận diện chính xác.
3. Khóa riêng và bí mật không bị đưa vào danh mục hoặc nội dung cảnh báo.
4. Owner nghiệp vụ, owner kỹ thuật, nhóm vận hành và người dự phòng được xác định; bản ghi thiếu owner có quy trình xử lý.
5. Cảnh báo được tạo đúng ngưỡng theo UTC và mức độ quan trọng; thay đổi thời hạn hoặc chứng chỉ mới cập nhật cảnh báo hiện hành.
6. Cảnh báo trùng được gộp hoặc cập nhật; nhắc lại và escalation hoạt động theo thời hạn.
7. Chứng chỉ mới được xác minh tại endpoint trước khi cảnh báo đóng và chứng chỉ cũ được đánh dấu nghỉ sử dụng sau khi gỡ bỏ.
8. Chứng chỉ bị thu hồi được xử lý ngay theo quy trình sự cố, không chờ mốc hết hạn.
9. Chứng chỉ CA trung gian và các phụ thuộc chuỗi quan trọng cũng được theo dõi.
10. Báo cáo phân biệt chứng chỉ đang hoạt động, sắp hết hạn, hết hạn, thu hồi, không rõ owner và đã nghỉ sử dụng.

Nên kiểm thử các tình huống như owner không phản hồi, chứng chỉ mới được cấp nhưng chưa triển khai, endpoint vẫn trình bày chứng chỉ cũ, nhiều chứng chỉ cùng SAN, CA ngoài danh mục, chứng chỉ máy khách không nhìn thấy qua quét TLS và kho trạng thái không truy cập được. Kiểm thử phải xác nhận cảnh báo dẫn đến hành động có người chịu trách nhiệm và chỉ được đóng khi có bằng chứng phù hợp.

## Kết luận

Kiểm kê chứng chỉ cần kết hợp nhiều nguồn phát hiện, nhận diện từng phiên bản bằng fingerprint, ghi lại vị trí và mục đích sử dụng, đồng thời gắn owner có trách nhiệm. Cảnh báo hết hạn phải dựa trên thời gian UTC, mức độ quan trọng, thời gian gia hạn thực tế và trạng thái xử lý; cảnh báo cần có nhắc lại, escalation và bằng chứng hoàn tất. Chứng chỉ mới chỉ được xem là thay thế khi đã được xác minh tại mọi điểm sử dụng và chứng chỉ cũ được gỡ theo quy trình. Một danh mục được duy trì tốt giúp tổ chức tránh gián đoạn, phát hiện chứng chỉ không rõ nguồn và phản ứng nhanh khi vòng đời hoặc trạng thái tin cậy thay đổi.
