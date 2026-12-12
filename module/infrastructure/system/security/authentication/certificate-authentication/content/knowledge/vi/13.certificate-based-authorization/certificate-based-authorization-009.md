# Ghi dấu vết bên gọi, danh tính đã ánh xạ và quyết định cấp quyền

Trong hệ thống xác thực bằng chứng chỉ, việc xác minh chứng chỉ chỉ cho biết bên kết nối có một danh tính mật mã được chấp nhận theo chính sách. Hệ thống còn phải ánh xạ chứng chỉ đó sang một principal, kiểm tra principal được phép làm gì và ghi lại vì sao yêu cầu được cho phép hoặc từ chối. Khi xảy ra sự cố, chỉ lưu tên chứng chỉ hoặc kết quả “đăng nhập thành công” sẽ không đủ để tái dựng điều gì đã xảy ra.

Một dấu vết kiểm toán hữu ích cần liên kết được **bên gọi**, **danh tính đã ánh xạ**, **tài nguyên và hành động được yêu cầu**, **quyết định cấp quyền** cùng **bằng chứng và chính sách tại thời điểm quyết định**. Các liên kết này phải nhất quán xuyên suốt một yêu cầu, kể cả khi yêu cầu đi qua nhiều dịch vụ hoặc được xử lý bất đồng bộ. Đồng thời, nhật ký phải được bảo vệ khỏi sửa đổi và không làm lộ khóa riêng hay bí mật xác thực.

Bài học trình bày các nguyên tắc ghi dấu vết và kiểm toán ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao cần ghi dấu vết đầy đủ?

Trong xác thực bằng chứng chỉ, một yêu cầu thường đi qua nhiều bước:

1. Bên gọi thiết lập kết nối và trình chứng chỉ.
2. Bên nhận xác minh chuỗi, chữ ký, thời hạn, mục đích và trạng thái chứng chỉ.
3. Hệ thống xác định bên gọi có kiểm soát khóa riêng tương ứng hay không.
4. Thông tin chứng chỉ được ánh xạ sang principal nội bộ.
5. Chính sách cấp quyền đánh giá principal, hành động, tài nguyên và ngữ cảnh.
6. Hệ thống cho phép hoặc từ chối yêu cầu.
7. Các dịch vụ tiếp theo có thể tiếp tục xử lý yêu cầu và tạo thêm quyết định.

Nếu chỉ ghi một dòng “mTLS thành công”, người điều tra không biết chứng chỉ nào đã được dùng, ánh xạ sang tài khoản nào, chính sách nào được áp dụng hoặc quyền nào đã được cấp. Nếu chỉ ghi “HTTP 403”, cũng khó xác định từ chối do chứng chỉ, ánh xạ danh tính, chính sách hay trạng thái tài nguyên.

Ghi dấu vết đầy đủ giúp:

- Điều tra hoạt động bất thường và xác định bên gọi thực sự.
- Chứng minh một quyết định cấp quyền dựa trên danh tính và chính sách nào.
- Phát hiện cấu hình sai, ánh xạ nhầm tenant hoặc sử dụng chứng chỉ ngoài mục đích.
- Theo dõi việc thay đổi chính sách và ảnh hưởng của nó.
- Đáp ứng yêu cầu kiểm toán, tuân thủ và truy vết giao dịch.
- Phân biệt lỗi xác thực, lỗi ánh xạ, lỗi phân quyền và lỗi nghiệp vụ.

Nhật ký cần phản ánh đúng những gì hệ thống đã xác minh tại thời điểm xử lý. Không nên ghi một giá trị do bên gọi tự khai như thể đó là danh tính đã được xác thực.

## 2. Phân biệt bên gọi, chứng chỉ, principal và danh tính nghiệp vụ

Các khái niệm này liên quan nhưng không đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Bên gọi (caller) | Thực thể hoặc kết nối đang gửi yêu cầu tại thời điểm xử lý. | Một workload, thiết bị, người dùng hoặc dịch vụ trung gian. |
| Chứng chỉ | Bằng chứng mật mã được trình trong phiên xác thực. | Chứng chỉ X.509 có SAN và khóa công khai. |
| Khóa riêng | Bí mật được dùng để chứng minh quyền kiểm soát khóa tương ứng. | Khóa của workload được dùng trong mTLS. |
| Principal đã ánh xạ | Danh tính nội bộ mà hệ thống xác định sau khi xác minh chứng chỉ và áp dụng quy tắc ánh xạ. | `principal-7812` thuộc tenant `org-042`. |
| Danh tính nghiệp vụ | Người hoặc đối tượng được biểu diễn trong nghiệp vụ. | Tài khoản khách hàng, nhân viên hoặc chủ sở hữu tài nguyên. |
| Danh tính ủy quyền | Bên thực hiện thay mặt cho một chủ thể khác. | Dịch vụ xử lý yêu cầu thay mặt người dùng đã xác thực. |

Một chứng chỉ có thể được gia hạn nhiều lần, nên cùng một principal có thể gắn với nhiều chứng chỉ theo thời gian. Ngược lại, một CA có thể phát hành chứng chỉ cho nhiều principal. Vì vậy, không nên dùng serial number, CN hoặc tên issuer riêng lẻ làm principal ID lâu dài.

Khi ghi sự kiện, nên lưu cả định danh chứng chỉ cụ thể và principal đã ánh xạ. Định danh chứng chỉ giúp xác định bằng chứng đã được dùng; principal giúp liên kết hoạt động với danh tính nội bộ ổn định.

## 3. Dữ liệu cần ghi ở từng giai đoạn

Không phải mọi sự kiện đều cần chứa toàn bộ dữ liệu. Nên ghi theo giai đoạn và liên kết các sự kiện bằng mã tương quan ổn định.

### 3.1. Sự kiện xác thực chứng chỉ

Sự kiện xác thực nên cho biết chứng chỉ nào đã được kiểm tra và kết quả ra sao. Các trường hữu ích gồm:

- Thời điểm và mã tương quan của phiên hoặc yêu cầu.
- Danh tính bên gọi theo thông tin kết nối đã quan sát được, trong phạm vi chính sách cho phép.
- Dấu vân tay chứng chỉ, issuer đã xác minh, serial number và thời hạn.
- Loại SAN và định danh được dùng trong xác minh.
- Trust anchor hoặc miền tin cậy đã dùng để xác minh đường dẫn.
- Kết quả kiểm tra chữ ký, chuỗi, mục đích, tên, thời hạn và trạng thái thu hồi.
- Kết quả chứng minh quyền kiểm soát khóa riêng trong phiên.
- Lý do từ chối nếu xác thực thất bại.

Không nhất thiết phải lưu toàn bộ chứng chỉ trong mọi bản ghi. Dấu vân tay cùng các thuộc tính cần thiết thường đủ để tham chiếu đến chứng chỉ trong kho kiểm kê có kiểm soát. Nếu cần lưu bản sao chứng chỉ phục vụ điều tra, phải có chính sách lưu trữ và quyền truy cập phù hợp.

### 3.2. Sự kiện ánh xạ danh tính

Sự kiện ánh xạ cần chỉ rõ thông tin đã xác minh được liên kết với principal nào. Có thể ghi:

- Issuer hoặc trust domain đã được xác minh.
- Loại định danh được dùng, chẳng hạn DNS SAN, URI SAN hoặc định danh thiết bị.
- Giá trị định danh sau khi chuẩn hóa theo đúng quy tắc của loại dữ liệu.
- Organization ID, tenant, environment và namespace.
- Principal ID được chọn.
- Nguồn registry hoặc hồ sơ danh tính đã cung cấp quan hệ ánh xạ.
- Phiên bản hoặc dấu nhận diện của quy tắc ánh xạ.
- Kết quả: duy nhất, không tìm thấy, mơ hồ hoặc bị từ chối.

Không ghi giá trị tenant hoặc principal do client tự gửi như kết quả ánh xạ. Nếu yêu cầu có một trường khai báo tenant, có thể ghi nó như dữ liệu yêu cầu chưa xác minh và ghi riêng giá trị tenant mà hệ thống xác định từ nguồn tin cậy.

### 3.3. Sự kiện quyết định cấp quyền

Sự kiện phân quyền cần trả lời được ai yêu cầu làm gì, trên tài nguyên nào, trong ngữ cảnh nào và vì sao quyết định được đưa ra. Những trường thường hữu ích:

| Trường | Mục đích |
| --- | --- |
| `decision_id` | Định danh duy nhất cho một quyết định cấp quyền. |
| `request_id` / `trace_id` | Liên kết quyết định với yêu cầu và các dịch vụ liên quan. |
| `subject_id` | Principal đã xác minh và ánh xạ. |
| `actor_id` | Bên trực tiếp thực hiện hành động, nếu khác subject. |
| `resource` | Tài nguyên hoặc đối tượng được truy cập. |
| `action` | Hành động cụ thể được yêu cầu. |
| `tenant` / `environment` / `namespace` | Phạm vi của chủ thể và tài nguyên. |
| `effect` | Cho phép, từ chối hoặc kết quả trung gian theo mô hình chính sách. |
| `policy_id` / `policy_version` | Chính sách đã được áp dụng. |
| `reason_code` | Lý do có cấu trúc cho quyết định. |
| `evaluated_at` | Thời điểm đánh giá. |
| `context` | Các thuộc tính ngữ cảnh được dùng, đã được lọc dữ liệu nhạy cảm. |

Không nên chỉ ghi một chuỗi mô tả tự do như “được phép”. Mã lý do có cấu trúc giúp tổng hợp, cảnh báo và kiểm toán nhất quán. Có thể bổ sung mô tả dễ đọc cho con người, nhưng mô tả không nên thay thế các trường quyết định chính.

## 4. Liên kết các sự kiện bằng mã tương quan

Một yêu cầu có thể đi qua cổng kết nối, dịch vụ xác thực, dịch vụ ánh xạ, bộ quyết định chính sách và dịch vụ nghiệp vụ. Mỗi thành phần có thể tạo log riêng. Nếu không có mã tương quan, việc ghép các bản ghi thành một câu chuyện sẽ khó khăn và dễ nhầm yêu cầu.

Nên dùng các định danh có phạm vi rõ:

- **Connection/session ID:** định danh phiên kết nối hoặc phiên TLS.
- **Request ID:** định danh một yêu cầu nghiệp vụ.
- **Trace ID:** liên kết các hoạt động xuyên qua nhiều dịch vụ.
- **Decision ID:** định danh một quyết định cấp quyền cụ thể.
- **Certificate fingerprint:** nhận diện chứng chỉ cụ thể đã được sử dụng.
- **Principal ID:** nhận diện principal nội bộ đã ánh xạ.

Các ID này phục vụ mục đích khác nhau và không nên dùng thay thế lẫn nhau. Một phiên TLS có thể phục vụ nhiều yêu cầu nghiệp vụ; một request có thể tạo nhiều quyết định; một principal có thể xuất hiện trong nhiều phiên.

### 4.1. Tạo và truyền mã tương quan

Mã tương quan nên được tạo hoặc xác nhận tại ranh giới tin cậy. Nếu hệ thống chấp nhận ID do client gửi, cần kiểm tra định dạng, giới hạn độ dài và tránh cho phép giá trị gây giả mạo hoặc làm nhiễu log. Có thể giữ ID bên ngoài như metadata tham khảo, đồng thời tạo ID nội bộ riêng để liên kết sự kiện.

Khi chuyển yêu cầu giữa các dịch vụ, thành phần trung gian phải truyền mã tương quan đúng ngữ cảnh. Không nên ghi đè trace ID đã được xác lập bởi một miền tin cậy khác nếu không có quy tắc liên kết rõ ràng. Với yêu cầu bất đồng bộ, mã tương quan cần được đưa vào thông điệp công việc để sự kiện xử lý sau vẫn liên kết được với yêu cầu gốc.

### 4.2. Không dùng dữ liệu cá nhân làm mã tương quan

Không nên dùng email, tên người dùng, số điện thoại hoặc dữ liệu nhạy cảm làm trace ID. Mã ngẫu nhiên hoặc định danh kỹ thuật không mang ý nghĩa nghiệp vụ giúp giảm rò rỉ thông tin và tránh làm lộ danh tính trong các hệ thống log dùng chung.

## 5. Ghi lại chuỗi tin cậy và bằng chứng xác thực

Để giải thích vì sao chứng chỉ được chấp nhận, bản ghi cần tham chiếu đến các yếu tố đã được kiểm tra:

1. Chứng chỉ đầu cuối và dấu vân tay của nó.
2. Issuer và chuỗi chứng chỉ đã xây dựng.
3. Trust anchor hoặc trust domain được sử dụng.
4. Kết quả xác minh chữ ký và các ràng buộc CA.
5. Tên hoặc định danh được so khớp với SAN.
6. Key Usage và Extended Key Usage liên quan.
7. Trạng thái thu hồi và nguồn thông tin trạng thái, nếu đã kiểm tra.
8. Kết quả proof of possession trong phiên, chẳng hạn xác minh chữ ký bắt tay.
9. Phiên bản chính sách tin cậy và thời điểm kiểm tra.

Không cần ghi bí mật để chứng minh việc xác thực đã xảy ra. Tuyệt đối không ghi khóa riêng, passphrase, token giải mã, session secret hoặc nội dung nhạy cảm của dữ liệu ký vào nhật ký. Khi cần lưu bằng chứng chi tiết, hãy dùng định danh tham chiếu đến kho chứng chỉ hoặc hệ thống kiểm toán có quyền truy cập giới hạn.

## 6. Ghi lại quyết định cấp quyền có thể giải thích

Một quyết định tốt cần đủ thông tin để người kiểm toán hiểu chính sách đã được áp dụng và dữ liệu nào đã ảnh hưởng đến kết quả.

Ví dụ về các lý do có cấu trúc:

| Mã lý do minh họa | Ý nghĩa |
| --- | --- |
| `IDENTITY_MAPPED` | Chứng chỉ được ánh xạ thành công sang một principal duy nhất. |
| `IDENTITY_NOT_FOUND` | Không tìm thấy principal phù hợp trong registry. |
| `IDENTITY_AMBIGUOUS` | Có nhiều kết quả ánh xạ không thể phân biệt an toàn. |
| `TENANT_MISMATCH` | Chủ thể và tài nguyên thuộc phạm vi tenant không tương thích. |
| `ENVIRONMENT_MISMATCH` | Danh tính không được phép hoạt động trong môi trường đích. |
| `ACTION_NOT_ALLOWED` | Chính sách không cho phép hành động được yêu cầu. |
| `RESOURCE_SCOPE_DENIED` | Chủ thể không có quyền trên tài nguyên cụ thể. |
| `CERTIFICATE_REVOKED` | Chứng chỉ bị thu hồi theo nguồn trạng thái đã xác minh. |
| `CERTIFICATE_PURPOSE_INVALID` | KU, EKU hoặc profile không phù hợp mục đích. |
| `POLICY_UNAVAILABLE` | Không thể lấy hoặc đánh giá chính sách theo yêu cầu. |

Đây là các mã minh họa; tổ chức cần định nghĩa từ điển mã lỗi ổn định, có chủ sở hữu và phiên bản. Không nên thay đổi ý nghĩa của một mã cũ mà không có quản lý phiên bản vì điều đó làm sai báo cáo lịch sử.

### 6.1. Ghi cả quyết định cho phép và từ chối

Nhật ký chỉ ghi các lần từ chối sẽ thiếu bằng chứng về những truy cập thành công. Nhật ký chỉ ghi các lần cho phép sẽ bỏ sót các cuộc dò quét, thử quyền hoặc lỗi cấu hình. Cần ghi cả hai loại theo mức chi tiết và thời hạn lưu phù hợp.

Đối với quyết định cho phép, nên ghi chính sách và phạm vi quyền được cấp. Đối với từ chối, nên ghi lý do cụ thể đủ để điều tra mà không tiết lộ thông tin nội bộ quá mức cho bên gọi.

### 6.2. Phân biệt từ chối chính sách với lỗi hệ thống

Một yêu cầu có thể thất bại vì principal không có quyền, nhưng cũng có thể thất bại vì bộ quyết định chính sách không truy cập được, registry lỗi hoặc trạng thái thu hồi không thể kiểm tra. Đây là các nguyên nhân khác nhau.

Không nên ghi mọi lỗi kỹ thuật thành `ACCESS_DENIED` nếu điều đó che khuất sự cố sẵn sàng hoặc lỗi cấu hình. Cần có trạng thái và reason code riêng cho:

- Từ chối có chủ đích theo chính sách.
- Không xác minh được danh tính.
- Không ánh xạ được principal.
- Không đánh giá được chính sách.
- Lỗi phụ thuộc hoặc timeout.
- Lỗi nội bộ cần điều tra.

## 7. Bên gọi thay mặt chủ thể khác

Trong kiến trúc nhiều dịch vụ, một dịch vụ có thể nhận yêu cầu từ người dùng rồi gọi dịch vụ khác thay mặt người dùng đó. Khi đó cần phân biệt:

- **Actor:** thực thể trực tiếp gửi yêu cầu đến dịch vụ hiện tại.
- **Subject:** chủ thể mà hành động được thực hiện thay mặt, nếu có.
- **Original caller:** bên khởi tạo yêu cầu ban đầu.
- **Delegation context:** bằng chứng và phạm vi cho phép actor hành động thay subject.

Ví dụ, người dùng xác thực bằng chứng chỉ hoặc cơ chế danh tính khác, sau đó cổng dịch vụ gọi API nội bộ bằng chứng chỉ workload của chính cổng. Dịch vụ đích nhìn thấy chứng chỉ của cổng ở lớp mTLS, nhưng điều đó không tự chứng minh người dùng ban đầu có quyền. Nếu cổng truyền danh tính người dùng, thông tin đó cần được ràng buộc bằng cơ chế ủy quyền được tin cậy, có phạm vi và thời hạn rõ ràng.

Nhật ký ở dịch vụ đích nên ghi cả actor là workload của cổng và subject là người dùng ban đầu đã được xác minh trong ngữ cảnh ủy quyền. Không nên ghi người dùng ban đầu như thể họ trực tiếp trình chứng chỉ cho dịch vụ đích nếu thực tế không phải vậy.

### 7.1. Ngăn giả mạo danh tính được chuyển tiếp

Header hoặc trường dữ liệu do client tự gửi như `X-User`, `tenant`, `role` không tự trở thành bằng chứng ủy quyền. Ranh giới tin cậy cần loại bỏ hoặc ghi đè các trường danh tính không đáng tin từ bên ngoài, sau đó tạo ngữ cảnh được xác thực bằng cơ chế nội bộ.

Khi một dịch vụ chuyển tiếp danh tính, cần ghi nhận nguồn phát hành thông tin ủy quyền, actor đã xác thực, subject được đại diện, phạm vi hành động và thời hạn. Dịch vụ đích phải kiểm tra tính xác thực và tính toàn vẹn của ngữ cảnh đó theo chính sách.

### 7.2. Không làm mất dấu vết khi có nhiều tầng trung gian

Nếu một yêu cầu đi qua nhiều proxy hoặc dịch vụ, cần duy trì liên kết giữa trace ID và chuỗi actor. Mỗi dịch vụ ghi lại danh tính peer trực tiếp đã xác thực ở tầng kết nối và thông tin subject được ủy quyền ở tầng ứng dụng. Nhờ vậy, điều tra viên có thể phân biệt thành phần nào trực tiếp kết nối và ai là chủ thể nghiệp vụ ban đầu.

## 8. Bảo vệ tính toàn vẹn và nguồn gốc của nhật ký

Nhật ký kiểm toán chỉ có giá trị nếu có thể tin rằng bản ghi không bị sửa, xóa hoặc chèn thêm trái phép. Một tiến trình bị xâm phạm không nên có khả năng thay đổi lịch sử truy cập của chính nó mà không để lại dấu vết.

Các biện pháp thường dùng:

- Gửi sự kiện đến hệ thống thu thập tập trung qua kênh được xác thực và bảo vệ tính toàn vẹn.
- Giới hạn quyền ghi, đọc, xóa và quản trị nhật ký theo vai trò riêng.
- Dùng lưu trữ chỉ ghi thêm hoặc cơ chế chống sửa đổi khi mức rủi ro yêu cầu.
- Gắn thời gian từ nguồn đồng hồ được quản lý và ghi nhận độ lệch nếu cần.
- Theo dõi khoảng trống, thứ tự bất thường hoặc mất nguồn sự kiện.
- Bảo vệ thông tin cấu hình và khóa dùng để ký hoặc xác thực log.
- Ghi nhận mọi thao tác quản trị, xuất dữ liệu và thay đổi chính sách lưu trữ.

Hash chain, chữ ký sự kiện hoặc cơ chế lưu trữ bất biến có thể tăng khả năng phát hiện sửa đổi. Tuy nhiên, chúng không tự bảo đảm nguồn gốc nếu khóa ký log bị chiếm quyền hoặc hệ thống thu thập có thể bị điều khiển. Cần quản lý khóa, phân tách nhiệm vụ và kiểm toán độc lập.

### 8.1. Thời gian và thứ tự sự kiện

Thời gian chính xác quan trọng khi tái dựng chuỗi xác thực và cấp quyền. Các hệ thống cần đồng bộ đồng hồ, lưu thời điểm theo định dạng rõ ràng và tránh chỉ dựa vào giờ địa phương không có múi giờ.

Trong hệ thống phân tán, thứ tự đến của log có thể khác thứ tự sự kiện thực tế do độ trễ mạng hoặc hàng đợi. Nên lưu cả thời điểm sự kiện và thời điểm thu thập, cùng ID tương quan và thông tin thứ tự cục bộ nếu cần. Không suy ra thứ tự nhân quả chỉ từ thời điểm nhận log.

## 9. Bảo vệ quyền riêng tư và giảm dữ liệu nhạy cảm

Ghi đủ bằng chứng không có nghĩa là thu thập mọi dữ liệu. Nhật ký xác thực có thể chứa định danh người dùng, tên thiết bị, địa chỉ mạng, tenant, tài nguyên và hành vi truy cập. Nếu lưu quá rộng hoặc giữ quá lâu, nhật ký trở thành nguồn rò rỉ dữ liệu.

Nguyên tắc giảm thiểu dữ liệu:

- Chỉ ghi trường cần thiết để giải thích và kiểm toán quyết định.
- Ưu tiên principal ID hoặc mã tham chiếu thay cho tên cá nhân nếu không cần tên thật.
- Không ghi khóa riêng, mật khẩu, token, session secret hoặc nội dung xác thực bí mật.
- Che hoặc rút gọn dữ liệu nhạy cảm trong thông báo lỗi dành cho bên gọi.
- Giới hạn quyền đọc log; người vận hành chỉ xem được phạm vi cần cho nhiệm vụ.
- Đặt thời hạn lưu theo mục đích, nghĩa vụ và rủi ro; xóa hoặc ẩn danh khi hết nhu cầu.
- Bảo vệ dữ liệu xuất ra báo cáo, hệ thống phân tích và bản sao lưu.

Địa chỉ IP hoặc định danh thiết bị có thể là dữ liệu nhạy cảm tùy môi trường. Cần đánh giá mục đích và quy định áp dụng trước khi ghi hoặc chia sẻ chúng.

## 10. Ví dụ về một chuỗi sự kiện có thể kiểm toán

Giả sử workload `inventory-agent` kết nối đến dịch vụ quản lý bằng mTLS và yêu cầu đọc trạng thái của một tài nguyên. Một chuỗi sự kiện khái niệm có thể như sau:

```text
1. TLS_AUTHENTICATION
   trace_id: tr-8f31
   certificate_fingerprint: sha256:...
   issuer: Workload Issuing CA
   serial: 4201
   result: success

2. IDENTITY_MAPPING
   trace_id: tr-8f31
   certificate_fingerprint: sha256:...
   organization: org-042
   environment: production
   namespace: org-042/services
   principal_id: principal-7812
   result: unique_match

3. AUTHORIZATION_DECISION
   trace_id: tr-8f31
   decision_id: dec-91b2
   actor_id: principal-7812
   action: inventory.read
   resource: asset-550
   policy_version: inventory-policy-12
   effect: allow
   reason_code: ACTION_ALLOWED

4. RESOURCE_OPERATION
   trace_id: tr-8f31
   decision_id: dec-91b2
   result: success
```

Ví dụ này cho thấy một trace ID liên kết các giai đoạn; dấu vân tay chứng chỉ nhận diện bằng chứng cụ thể; principal ID xác định danh tính nội bộ; decision ID liên kết quyết định với thao tác tài nguyên. Giá trị minh họa không phải thông tin xác thực thật và không bao gồm khóa riêng.

Nếu cùng workload yêu cầu `inventory.delete` nhưng chính sách chỉ cho phép đọc, sự kiện phân quyền cần ghi `effect: deny`, policy version và reason code phù hợp. Dịch vụ không nên chỉ ghi “TLS thành công”, vì kết nối đã xác thực không đồng nghĩa thao tác được cấp quyền.

## 11. Ghi dấu vết trong hệ thống bất đồng bộ

Một yêu cầu được chấp nhận có thể tạo công việc trong hàng đợi để xử lý sau. Khi đó, tiến trình xử lý có thể chạy dưới tài khoản dịch vụ khác hoặc ở thời điểm khác.

Để giữ dấu vết:

1. Gắn request ID, trace ID và decision ID vào thông điệp công việc theo cấu trúc được kiểm soát.
2. Ghi actor đã gửi công việc và subject được ủy quyền nếu có.
3. Ghi phiên bản chính sách và phạm vi quyền tại thời điểm chấp nhận.
4. Khi xử lý, xác minh tính toàn vẹn và nguồn gốc thông điệp theo cơ chế của hệ thống.
5. Ghi danh tính tiến trình xử lý thực tế, thời điểm bắt đầu/kết thúc và kết quả.
6. Nếu cần đánh giá lại quyền tại thời điểm xử lý, ghi rõ đó là quyết định mới và liên kết với quyết định ban đầu.

Không nên giả định quyết định cấp quyền trước đó luôn có hiệu lực vô hạn. Nếu công việc được xử lý sau một khoảng thời gian dài, chứng chỉ, quyền hoặc trạng thái tài nguyên có thể đã thay đổi. Chính sách cần xác định quyền được kiểm tra tại thời điểm nhận yêu cầu, thời điểm thực thi hay cả hai.

## 12. Giám sát và cảnh báo từ dữ liệu kiểm toán

Khi các sự kiện được chuẩn hóa và liên kết tốt, hệ thống có thể phát hiện hành vi bất thường:

- Một chứng chỉ được dùng từ nhiều vị trí hoặc môi trường không dự kiến.
- Một principal có nhiều lần ánh xạ mơ hồ hoặc thay đổi namespace.
- Một tenant liên tục yêu cầu tài nguyên thuộc tenant khác.
- Một workload thực hiện hành động ngoài mẫu hành vi hoặc ngoài vai trò.
- Một chứng chỉ bị thu hồi vẫn xuất hiện trong yêu cầu mới.
- Tỷ lệ từ chối tăng đột ngột sau thay đổi chính sách.
- Một dịch vụ phát sinh nhiều quyết định cho phép nhưng không có thao tác nghiệp vụ tương ứng.
- Một nguồn sự kiện ngừng gửi log hoặc có khoảng trống bất thường.

Cảnh báo nên gắn với mức độ rủi ro, ngữ cảnh và người chịu trách nhiệm xử lý. Không nên cảnh báo mọi lỗi như nhau; timeout của dịch vụ chính sách khác với việc một chứng chỉ bị thu hồi vẫn cố truy cập tài nguyên nhạy cảm.

## 13. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Chỉ ghi “xác thực thành công” | Không biết chứng chỉ, principal hoặc quyết định quyền nào đã được dùng. | Ghi sự kiện xác thực, ánh xạ và phân quyền riêng nhưng liên kết được. |
| Dùng CN hoặc serial làm principal ID | Có thể nhầm chứng chỉ hoặc principal giữa CA và tenant. | Lưu định danh chứng chỉ và principal ID ổn định trong ngữ cảnh riêng. |
| Tin tenant do client tự khai | Log và quyết định có thể gán nhầm tổ chức. | Ghi riêng giá trị yêu cầu và tenant đã xác minh từ nguồn tin cậy. |
| Không ghi policy version | Không thể tái dựng vì sao quyết định cũ được đưa ra. | Ghi ID/phiên bản chính sách và thời điểm đánh giá. |
| Chỉ ghi quyết định cho phép | Bỏ sót hành vi dò quét và lỗi từ chối. | Ghi cả allow, deny và lỗi hệ thống với reason code khác nhau. |
| Gộp actor và subject | Mất thông tin ai trực tiếp gọi và ai được đại diện. | Ghi actor, subject và delegation context riêng. |
| Không truyền trace ID qua dịch vụ | Không ghép được các sự kiện của cùng yêu cầu. | Duy trì mã tương quan có kiểm soát xuyên suốt luồng xử lý. |
| Cho tiến trình tự sửa log của mình | Kẻ tấn công có thể xóa hoặc sửa dấu vết. | Thu thập tập trung, phân tách quyền và bảo vệ tính toàn vẹn. |
| Ghi khóa hoặc token vào log | Tạo thêm nơi rò rỉ bí mật. | Chỉ ghi metadata và lọc dữ liệu nhạy cảm. |
| Giữ log quá lâu hoặc quá rộng | Tăng nguy cơ xâm phạm quyền riêng tư. | Tối thiểu hóa, giới hạn truy cập và đặt thời hạn lưu. |
| Không phân biệt lỗi hệ thống với deny | Che khuất sự cố chính sách hoặc tính sẵn sàng. | Dùng trạng thái và mã lý do riêng cho từng loại lỗi. |

## 14. Danh sách kiểm tra thiết kế audit trail

Trước khi đưa hệ thống xác thực và phân quyền dựa trên chứng chỉ vào vận hành, hãy xác nhận:

1. Sự kiện xác thực ghi được chứng chỉ cụ thể, issuer, kết quả xác minh và bằng chứng kiểm soát khóa.
2. Sự kiện ánh xạ ghi principal, organization, environment, namespace và nguồn registry có thẩm quyền.
3. Sự kiện quyết định ghi subject, actor nếu có, action, resource, effect, reason code và policy version.
4. Trace ID, request ID và decision ID có phạm vi rõ và liên kết được các dịch vụ.
5. Dữ liệu do client tự khai được phân biệt với danh tính và ngữ cảnh đã xác minh.
6. Quy trình ủy quyền ghi riêng actor, subject và bằng chứng delegation.
7. Cả quyết định cho phép, từ chối và lỗi hệ thống đều được ghi nhận phù hợp.
8. Nhật ký có bảo vệ tính toàn vẹn, nguồn gốc, thời gian và thứ tự sự kiện.
9. Quyền ghi, đọc, xóa và quản trị log được phân tách.
10. Không ghi khóa riêng, token, passphrase hoặc bí mật phiên.
11. Dữ liệu cá nhân và dữ liệu nhạy cảm được tối thiểu hóa, giới hạn truy cập và thời hạn lưu.
12. Sự kiện bất đồng bộ giữ được ngữ cảnh yêu cầu và quyết định ban đầu.
13. Có giám sát cho ánh xạ mơ hồ, truy cập chéo tenant, chứng chỉ thu hồi và thay đổi bất thường.
14. Có thể truy vấn lại một quyết định lịch sử bằng các ID, phiên bản chính sách và nguồn dữ liệu đã ghi.

Một audit trail đáng tin cậy liên kết được bằng chứng chứng chỉ với principal đã ánh xạ và quyết định cấp quyền thực tế. Việc ghi riêng từng giai đoạn, dùng mã tương quan có kiểm soát, lưu phiên bản chính sách, phân biệt actor với subject và bảo vệ tính toàn vẹn của log giúp điều tra viên tái dựng chính xác một yêu cầu. Khi đồng thời giảm thiểu dữ liệu nhạy cảm và giới hạn quyền truy cập nhật ký, hệ thống có thể giải thích quyết định bảo mật mà không tạo thêm một nguồn rò rỉ thông tin.
