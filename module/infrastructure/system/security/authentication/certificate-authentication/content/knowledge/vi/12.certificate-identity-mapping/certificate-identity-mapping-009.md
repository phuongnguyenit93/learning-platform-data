# Phân tách tổ chức, môi trường và không gian tên khi ánh xạ chứng chỉ

Sau khi xác minh chuỗi chứng chỉ và bằng chứng kiểm soát khóa riêng, hệ thống cần ánh xạ chứng chỉ sang một danh tính có ý nghĩa trong miền quản trị của mình. Danh tính đó có thể đại diện cho người dùng, thiết bị, dịch vụ hoặc workload. Trong môi trường nhiều tổ chức và nhiều môi trường vận hành, chỉ lấy một trường tên trong chứng chỉ để tìm tài khoản là không đủ. Cùng một chuỗi định danh có thể xuất hiện ở nhiều tổ chức, môi trường hoặc không gian tên khác nhau.

Ánh xạ an toàn cần giữ riêng ba chiều: **tổ chức** xác định miền sở hữu hoặc quản trị; **môi trường** xác định phạm vi vận hành như phát triển, thử nghiệm hoặc sản xuất; **không gian tên** xác định miền định danh mà tên được cấp phát. Ba chiều này phải được liên kết bằng nguồn dữ liệu và chính sách đáng tin cậy. Nếu gộp chúng thành một chuỗi tên không có phạm vi, chứng chỉ hợp lệ của một tổ chức hoặc môi trường có thể bị diễn giải nhầm thành danh tính ở nơi khác.

Bài học này trình bày các nguyên tắc ánh xạ danh tính chứng chỉ ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Ánh xạ danh tính là gì?

Chứng chỉ X.509 chứa khóa công khai, thông tin bên phát hành, thông tin chủ thể và các extension. Sau khi xác minh chứng chỉ, bên nhận cần xác định chứng chỉ đại diện cho thực thể nào trong hệ thống của mình. Quá trình liên kết thông tin chứng chỉ với một principal, tài khoản, thiết bị hoặc workload được gọi là ánh xạ danh tính (identity mapping).

Ví dụ, một chứng chỉ có URI SAN đại diện cho `service://orders/worker`. Hệ thống cần biết định danh đó thuộc tổ chức nào, môi trường nào và namespace nào; sau đó mới xác định principal tương ứng và các quyền được cấp.

Ánh xạ danh tính không đồng nghĩa với xác minh chứng chỉ và cũng không đồng nghĩa với phân quyền:

| Giai đoạn | Câu hỏi cần trả lời | Kết quả |
| --- | --- | --- |
| Xác minh chứng chỉ | Chứng chỉ có chuỗi tin cậy, chữ ký, thời hạn, mục đích và trạng thái hợp lệ không? | Chứng chỉ có được chấp nhận về mặt mật mã và chính sách không? |
| Ánh xạ danh tính | Chứng chỉ hợp lệ đại diện cho principal nào, thuộc tổ chức, môi trường và namespace nào? | Danh tính nội bộ đã được xác định rõ phạm vi. |
| Phân quyền | Principal đó được phép thực hiện hành động nào trên tài nguyên nào? | Quyết định cho phép hoặc từ chối thao tác. |

Một chứng chỉ có thể hợp lệ nhưng không ánh xạ được đến principal nào. Trong trường hợp đó, hệ thống không nên tự tạo tài khoản hoặc gán một danh tính gần giống. Tương tự, ánh xạ thành công không có nghĩa principal được phép truy cập mọi tài nguyên.

## 2. Ba chiều cần được phân tách

### 2.1. Tổ chức

Tổ chức là miền sở hữu, quản trị hoặc chịu trách nhiệm đối với một danh tính. Tổ chức có thể là công ty, đơn vị thành viên, khách hàng thuê dịch vụ, cơ quan hoặc một miền quản trị độc lập.

Nên dùng định danh tổ chức ổn định, chẳng hạn mã tenant hoặc mã tổ chức được quản lý, thay vì chỉ dùng tên hiển thị. Tên tổ chức có thể đổi, trùng nhau hoặc có nhiều cách viết; định danh ổn định giúp tránh việc thay đổi tên làm thay đổi principal ngoài ý muốn.

Không nên mặc định rằng tên CA phát hành chính là tổ chức sở hữu chứng chỉ. Một CA có thể phát hành chứng chỉ cho nhiều tổ chức; một tổ chức cũng có thể dùng nhiều CA. Quan hệ giữa issuer và tổ chức phải được xác lập qua chính sách phát hành, hồ sơ đăng ký hoặc dữ liệu quản trị được tin cậy.

### 2.2. Môi trường

Môi trường mô tả phạm vi vận hành, ví dụ:

- Phát triển (development): dùng để phát triển và thử nghiệm sớm.
- Kiểm thử hoặc staging: dùng để xác nhận trước khi đưa vào sản xuất.
- Sản xuất (production): phục vụ hoạt động thực tế và dữ liệu thật.
- Môi trường chuyên biệt: phục hồi sau thảm họa, kiểm định, sandbox hoặc môi trường được cô lập theo yêu cầu.

Một dịch vụ có thể tồn tại ở nhiều môi trường với cùng tên logic, nhưng các danh tính và quyền không nên tự động dùng chung. Chứng chỉ của `orders-api` trong môi trường thử nghiệm không được mặc nhiên đại diện cho `orders-api` trong môi trường sản xuất.

Môi trường nên được xác định bằng cấu hình tin cậy, CA/profile riêng hoặc thuộc tính đã được cấp và xác minh theo chính sách. Không nên suy ra môi trường chỉ từ một chuỗi CN hoặc SAN do người yêu cầu tự khai báo.

### 2.3. Không gian tên

Không gian tên (namespace) là miền trong đó một định danh được diễn giải và quản lý. Cùng một tên có thể hợp lệ trong hai namespace khác nhau mà không chỉ cùng một thực thể.

Ví dụ:

| Namespace | Định danh |
| --- | --- |
| `tenant-a/services` | `orders-api` |
| `tenant-b/services` | `orders-api` |
| `tenant-a/devices` | `orders-api` |
| `tenant-a/production/services` | `orders-api` |

Các giá trị văn bản giống nhau nhưng phạm vi khác nhau. Nếu hệ thống chỉ dùng `orders-api` làm khóa tra cứu, nó có thể trả nhầm principal hoặc trộn quyền giữa các miền.

Namespace có thể dựa trên miền DNS, URI, mã tổ chức, nhóm tài sản hoặc một cấu trúc định danh do tổ chức quản lý. Quan trọng là quy tắc cấp phát và quyền sở hữu namespace phải rõ ràng, tránh để chủ thể tự nhận một namespace mà nó không có quyền kiểm soát.

## 3. Những nguồn dữ liệu dùng để ánh xạ

Ánh xạ nên kết hợp thông tin từ chứng chỉ đã được xác minh với nguồn dữ liệu quản trị có thẩm quyền. Không phải mọi chiều tổ chức, môi trường và namespace đều phải được mã hóa trực tiếp trong chứng chỉ; một số thông tin có thể được xác định qua hồ sơ phát hành hoặc registry nội bộ.

### 3.1. Thông tin từ chứng chỉ

Các trường và extension thường được xem xét gồm:

| Thành phần | Có thể hỗ trợ xác định |
| --- | --- |
| Issuer và khóa CA | Miền phát hành và chính sách CA đã được chấp nhận. |
| Subject | Thông tin chủ thể theo profile; cần hiểu chính sách xác minh của trường này. |
| Subject Alternative Name (SAN) | DNS name, IP, URI hoặc định danh khác theo loại GeneralName. |
| Certificate Policies | Chính sách hoặc mục đích cấp phát được biểu diễn bằng OID, nếu profile sử dụng. |
| Extended Key Usage | Mục đích sử dụng chứng chỉ như xác thực máy chủ hoặc máy khách. |
| Serial number | Nhận diện một chứng chỉ cụ thể trong phạm vi CA phát hành, không phải định danh principal toàn cục. |

Chứng chỉ là dữ liệu đã được CA ký, nhưng điều đó không có nghĩa mọi giá trị bên trong đều có ý nghĩa như nhau. Ý nghĩa của Subject, SAN và policy phụ thuộc vào quy trình xác minh danh tính, profile và phạm vi mà CA được phép chứng nhận.

### 3.2. Registry hoặc hồ sơ danh tính có thẩm quyền

Registry có thể lưu quan hệ giữa định danh chứng chỉ và principal nội bộ. Hồ sơ có thể gồm mã tổ chức, môi trường, namespace, chủ sở hữu, trạng thái tài sản, vai trò và ngày hiệu lực. Registry cần có chủ sở hữu dữ liệu, kiểm soát cập nhật và nhật ký thay đổi.

Ví dụ, khi CA phát hành chứng chỉ cho một workload, hệ thống cấp phát có thể ghi nhận:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Issuing authority | CA nội bộ dành cho workload |
| Organization ID | `org-042` |
| Environment | `production` |
| Namespace | `org-042/services` |
| SAN URI | `spiffe://org-042.example/services/orders-api` |
| Principal ID | `principal-7812` |

Đây chỉ là ví dụ về dữ liệu quản trị. Hệ thống cần bảo đảm bản ghi được tạo từ một quy trình cấp phát đã xác minh, không phải từ nội dung tùy ý do bên kết nối tự khai sau khi có chứng chỉ.

### 3.3. Nguồn dữ liệu phải có độ tin cậy phù hợp

Thông tin tổ chức hoặc môi trường lấy từ hệ thống quản lý tài sản chỉ hữu ích nếu nguồn đó được bảo vệ. Nếu người dùng thông thường có thể sửa mã tổ chức, namespace hoặc môi trường mà không qua phê duyệt, ánh xạ có thể bị thao túng dù chứng chỉ hợp lệ.

Nên xác định rõ:

- Ai có quyền tạo hoặc sửa quan hệ giữa chứng chỉ và principal?
- Nguồn nào có thẩm quyền xác nhận tổ chức sở hữu một định danh?
- Thay đổi môi trường hoặc namespace có cần phê duyệt độc lập không?
- Khi tài sản chuyển tổ chức hoặc ngừng hoạt động, bản ghi cũ được vô hiệu hóa như thế nào?
- Làm thế nào phát hiện một SAN được ánh xạ đồng thời đến nhiều principal không tương thích?

## 4. Không dùng một trường đơn lẻ làm danh tính toàn cục

Một số cách ánh xạ đơn giản có thể tạo xung đột:

- Chỉ dùng CN: nhiều chủ thể có thể cùng tên `gateway`.
- Chỉ dùng SAN: cùng một URI hoặc DNS name có thể xuất hiện ở môi trường hoặc tổ chức khác nếu namespace không được phân tách.
- Chỉ dùng serial number: các CA khác nhau có thể phát hành chứng chỉ trùng số sê-ri.
- Chỉ dùng tên issuer hiển thị: CA có thể đổi tên, thay khóa hoặc có issuer name giống nhau trong những ngữ cảnh khác nhau.
- Chỉ dùng tên miền: miền DNS có thể được phân cấp, ủy quyền hoặc chuyển quyền kiểm soát.

Một khóa ánh xạ khái niệm có thể kết hợp:

```text
(trust domain hoặc issuer đã xác minh,
 loại định danh,
 giá trị định danh đã chuẩn hóa,
 organization ID,
 environment,
 namespace)
```

Không phải mọi thành phần đều phải nằm trong chứng chỉ. Đây là mô hình để hệ thống giữ ngữ cảnh khi tra cứu và áp dụng chính sách. Issuer phải được nhận diện bằng ngữ cảnh khóa và chuỗi tin cậy phù hợp, không chỉ bằng một chuỗi tên hiển thị. Serial number có thể được lưu để tham chiếu bản ghi chứng chỉ cụ thể, nhưng không thay thế principal ID.

## 5. Tách biệt tổ chức trong môi trường nhiều tenant

Trong hệ thống nhiều tenant, các tổ chức có thể dùng chung một CA, một dịch vụ xác thực hoặc một hạ tầng mạng. Việc dùng chung hạ tầng không có nghĩa danh tính và quyền được dùng chung.

### 5.1. Dùng CA chung cho nhiều tổ chức

Nếu một CA phát hành chứng chỉ cho nhiều tenant, issuer đơn lẻ không đủ để xác định tổ chức. Hệ thống cần thêm thông tin đã được xác minh, chẳng hạn namespace SAN được phân bổ theo tenant, hồ sơ đăng ký gắn với organization ID hoặc profile phát hành có ràng buộc tenant.

CA và registry phải ngăn một tenant yêu cầu SAN thuộc namespace của tenant khác. Việc kiểm tra cần dựa trên quyền sở hữu namespace và hồ sơ đăng ký, không dựa vào việc chuỗi yêu cầu có vẻ hợp lệ.

### 5.2. Không tin mã tenant do bên kết nối tự gửi

Một client có thể gửi thêm header hoặc thuộc tính ứng dụng khai báo `tenant-a`. Giá trị này không được dùng để ghi đè tổ chức đã xác định từ chứng chỉ và registry. Nếu giao thức có thông tin tenant bổ sung, hệ thống cần kiểm tra nó nhất quán với danh tính đã xác minh.

Nếu client trình chứng chỉ thuộc `tenant-a` nhưng yêu cầu truy cập dữ liệu của `tenant-b`, hệ thống cần từ chối hoặc áp dụng một quan hệ chia sẻ đã được phê duyệt rõ ràng. Không được suy ra quyền truy cập chéo tenant chỉ từ việc cả hai tenant dùng chung CA.

### 5.3. Ngăn va chạm và rò rỉ chéo tenant

Các biện pháp quan trọng gồm:

- Dùng organization ID ổn định và namespace riêng cho mỗi tenant.
- Kiểm tra quyền sở hữu SAN trước khi phát hành chứng chỉ.
- Lưu issuer, loại SAN, giá trị định danh và tenant trong cùng ngữ cảnh tra cứu.
- Không tìm principal chỉ bằng CN, serial hoặc chuỗi SAN chưa phân loại.
- Không cho phép một bản ghi ánh xạ mơ hồ tự động chọn principal đầu tiên tìm thấy.
- Kiểm thử việc một tenant cố sử dụng chứng chỉ hoặc định danh của tenant khác.
- Giới hạn dữ liệu trả về để tenant không thể liệt kê danh tính hoặc tài sản của tenant khác.

## 6. Tách biệt môi trường phát triển, kiểm thử và sản xuất

Một tổ chức thường có nhiều môi trường. Cùng một dịch vụ có thể xuất hiện ở development, staging và production, nhưng mỗi môi trường có mức tin cậy, dữ liệu và quyền khác nhau.

### 6.1. Ranh giới tin cậy riêng cho từng môi trường

Một cách thiết kế là sử dụng CA, trust anchor hoặc profile riêng theo môi trường. Ví dụ:

| Môi trường | Namespace minh họa | Chính sách tin cậy |
| --- | --- | --- |
| Development | `org-042/dev/services` | Chấp nhận chứng chỉ phát triển trong phạm vi thử nghiệm. |
| Staging | `org-042/staging/services` | Chấp nhận chứng chỉ thử nghiệm tích hợp đã được phê duyệt. |
| Production | `org-042/prod/services` | Chỉ chấp nhận nguồn phát hành và profile sản xuất được kiểm soát chặt. |

Nếu dùng CA chung, phải có ràng buộc profile, namespace và chính sách đủ rõ để chứng chỉ development không thể được ánh xạ thành principal production. Việc chỉ thêm chuỗi `prod` vào tên nhưng không kiểm tra quyền cấp phát không tạo ra ranh giới bảo mật.

### 6.2. Không nâng cấp danh tính bằng cách đổi nhãn môi trường

Một chứng chỉ development không trở thành chứng chỉ production chỉ vì một thành phần đổi metadata hoặc thay giá trị môi trường trong yêu cầu truy cập. Đưa dịch vụ vào production cần quy trình cấp phát riêng: xác minh tài sản, chủ sở hữu, namespace, profile, khóa và quyền vận hành.

Không nên sao chép khóa riêng hoặc chứng chỉ từ môi trường thử nghiệm sang sản xuất. Môi trường sản xuất nên có khóa và chứng chỉ riêng, được phát hành theo chính sách sản xuất và được bảo vệ với mức phù hợp.

### 6.3. Rủi ro khi trust store trộn lẫn môi trường

Nếu một máy chủ production chấp nhận CA phát triển mà không có ràng buộc bổ sung, chứng chỉ do môi trường phát triển cấp có thể vượt qua kiểm tra chuỗi. Khi ánh xạ danh tính lỏng lẻo, nó có thể bị gán nhầm quyền production.

Trust store cần phản ánh đúng miền tin cậy. Nếu có lý do nghiệp vụ để chấp nhận nhiều CA, phải ràng buộc từng CA với namespace, profile và môi trường được phép. Không nên dùng một danh sách CA rộng rồi bỏ qua ngữ cảnh phát hành ở bước ánh xạ.

## 7. Thiết kế namespace cho DNS, URI và định danh nội bộ

Namespace cần có quy tắc rõ về chủ sở hữu, cách cấp tên, phạm vi và chuẩn hóa. Một số loại định danh thường gặp:

### 7.1. Namespace DNS

Tên DNS được quản lý theo ranh giới nhãn. Ví dụ `api.org-a.example` và `api.org-b.example` có thể thuộc hai tổ chức khác nhau. Khi ánh xạ, cần xác minh tổ chức có quyền kiểm soát miền hoặc tên được cấp.

Không nên kiểm tra quyền sở hữu bằng phép so khớp chuỗi con đơn giản. Ví dụ, `org-a.example.evil.test` không thuộc miền `org-a.example`. Cần so khớp theo nhãn DNS và chính sách ủy quyền tên miền. Wildcard cũng cần giới hạn đúng phạm vi; một wildcard rộng không nên được coi là quyền đại diện cho mọi namespace.

### 7.2. Namespace URI

URI SAN có thể biểu diễn danh tính dịch vụ hoặc workload với cấu trúc phân cấp. Một URI có thể chứa trust domain, nhóm, namespace và tên chủ thể. Bên phát hành và bên xác minh cần thống nhất cách diễn giải từng phần.

Không nên coi mọi URI có cùng hostname là cùng principal. Phần path hoặc các thành phần định danh khác có thể phân biệt tổ chức, môi trường và workload. Việc chuẩn hóa phải tuân theo cú pháp và quy tắc của URI; không tự ý viết thường hoặc loại bỏ thành phần có ý nghĩa phân biệt.

### 7.3. Namespace của người dùng và thiết bị

Tên người dùng như `alex`, `operator` hoặc mã thiết bị ngắn có thể trùng giữa các tổ chức. Cần kết hợp namespace hoặc mã tổ chức ổn định. Không dùng tên hiển thị làm định danh duy nhất nếu nó không được bảo đảm duy nhất trong miền quản trị.

Đối với thiết bị, nên gắn định danh với hồ sơ tài sản có trạng thái và chủ sở hữu. Khi thiết bị được chuyển tổ chức, bán, thay thế hoặc thanh lý, quan hệ namespace và quyền cần được cập nhật; không nên giữ ánh xạ cũ vô thời hạn.

## 8. Chuẩn hóa định danh mà không làm thay đổi ý nghĩa

Trước khi tra cứu, hệ thống có thể cần chuẩn hóa định danh. Tuy nhiên, chuẩn hóa sai có thể khiến hai danh tính khác nhau bị gộp thành một hoặc tạo ra cách so khớp ngoài ý muốn.

Nguyên tắc:

- Phân loại loại SAN trước khi chuẩn hóa: DNS, IP, URI hoặc loại khác.
- Với DNS, tuân thủ quy tắc DNS và IDNA; DNS không phân biệt chữ hoa/chữ thường.
- Với IP, phân tích thành giá trị địa chỉ và so sánh theo dạng nhị phân chuẩn.
- Với URI, áp dụng quy tắc chuẩn hóa URI phù hợp; không mặc định mọi thành phần đều không phân biệt hoa/thường.
- Với mã tổ chức và namespace nội bộ, dùng quy tắc chuẩn hóa được công bố và quản lý tập trung.
- Không loại bỏ dấu, ký tự phân cách hoặc tiền tố namespace chỉ để làm cho hai chuỗi khớp.
- Từ chối định danh không hợp lệ hoặc mơ hồ thay vì đoán.

Ví dụ, nếu một hệ thống viết thường mọi chuỗi URI trước khi tra cứu, nó có thể làm thay đổi ý nghĩa của phần path trong một namespace phân biệt hoa/thường. Nếu hệ thống so khớp DNS bằng hậu tố chuỗi mà không kiểm tra ranh giới nhãn, tên miền giả có thể được gán nhầm vào tổ chức khác.

## 9. Quy trình ánh xạ danh tính có kiểm soát

Một quy trình tổng quát nên thực hiện theo các bước:

1. **Xác minh chứng chỉ:** kiểm tra chữ ký, đường dẫn đến trust anchor, thời hạn, trạng thái thu hồi và mục đích sử dụng.
2. **Xác minh bằng chứng khóa:** bảo đảm bên kết nối chứng minh kiểm soát khóa riêng tương ứng trong phiên.
3. **Nhận diện issuer:** xác định CA và khóa phát hành theo chuỗi đã xác minh, không chỉ dùng tên hiển thị.
4. **Trích xuất định danh có kiểu:** đọc SAN hoặc thuộc tính được profile cho phép; ghi rõ loại GeneralName.
5. **Chuẩn hóa an toàn:** chuẩn hóa theo quy tắc riêng của loại định danh.
6. **Xác định tổ chức:** tra cứu quan hệ issuer/profile/namespace với organization ID trong nguồn dữ liệu có thẩm quyền.
7. **Xác định môi trường:** kiểm tra CA, profile, namespace hoặc thuộc tính đã được cấp có cho phép môi trường đích không.
8. **Xác định namespace:** xác nhận chủ thể có quyền sở hữu hoặc được gán định danh trong namespace đó.
9. **Tra cứu principal:** dùng khóa ánh xạ đầy đủ để tìm một principal duy nhất đang hoạt động.
10. **Phân quyền:** áp dụng chính sách truy cập riêng cho principal và tài nguyên được yêu cầu.
11. **Ghi nhận quyết định:** lưu kết quả, nguồn dữ liệu, phiên bản chính sách và lý do chấp nhận hoặc từ chối.

Có thể mô tả quyết định ánh xạ như sau:

```text
Chấp nhận ánh xạ
    = Chứng chỉ được xác minh
    AND issuer/profile được phép
    AND định danh thuộc namespace hợp lệ
    AND tổ chức và môi trường khớp chính sách
    AND tìm được đúng một principal đang hoạt động
```

Nếu không tìm thấy principal, có nhiều kết quả hoặc dữ liệu tổ chức/môi trường mâu thuẫn, hệ thống nên từ chối ánh xạ và tạo sự kiện kiểm tra. Không nên chọn kết quả đầu tiên hoặc tự động tạo principal mới từ chứng chỉ chưa đăng ký.

## 10. Nhiều SAN và quy tắc chọn principal

Một chứng chỉ có thể chứa nhiều SAN. Ví dụ, chứng chỉ máy chủ có nhiều DNS SAN; chứng chỉ workload có thể chứa nhiều định danh theo profile. Nếu mỗi SAN ánh xạ đến một principal khác nhau, hệ thống cần quy tắc rõ ràng để tránh cấp quyền hợp nhất ngoài dự kiến.

Các cách kiểm soát gồm:

- Chỉ định một định danh chính theo profile và dùng các SAN khác cho mục đích bổ sung đã xác định.
- Cho phép một chứng chỉ ánh xạ đến nhiều principal chỉ khi có quan hệ rõ ràng, được phê duyệt và cần thiết.
- Không hợp nhất quyền của mọi principal được tìm thấy nếu profile không cho phép.
- Từ chối nếu SAN thuộc nhiều tổ chức hoặc môi trường không tương thích.
- Không coi wildcard là danh sách định danh cụ thể đã được đăng ký.

Ví dụ, chứng chỉ có `DNS:api.org-a.example` và `DNS:api.org-b.example` không nên tự động ánh xạ thành một principal chung nếu hai tên thuộc hai tổ chức khác nhau. Trường hợp đặc biệt như dịch vụ dùng chung cần có chủ sở hữu, quan hệ ủy quyền và chính sách chia sẻ được xác định rõ.

## 11. Xử lý xung đột, trùng lặp và thay đổi danh tính

Xung đột ánh xạ có thể xảy ra khi:

- Hai tổ chức dùng cùng tên chủ thể.
- Hai CA phát hành chứng chỉ có SAN giống nhau nhưng thuộc miền tin cậy khác nhau.
- Một SAN được đăng ký cho nhiều principal.
- Một thiết bị được chuyển từ tổ chức này sang tổ chức khác nhưng bản ghi cũ chưa bị vô hiệu hóa.
- Một chứng chỉ cũ vẫn còn hiệu lực trong lúc chứng chỉ mới được cấp.
- Một namespace được tái sử dụng sau khi chủ thể cũ ngừng hoạt động.

Chính sách cần phân biệt việc một principal có nhiều chứng chỉ trong giai đoạn luân chuyển với việc nhiều principal cùng tranh chấp một định danh. Giai đoạn chồng lấp chứng chỉ cũ và mới có thể hợp lệ nếu cả hai cùng ánh xạ đến một principal ổn định, nhưng cần thời hạn và trạng thái rõ ràng.

Khi phát hiện xung đột:

1. Không tự động chọn một principal theo thứ tự tìm kiếm.
2. Tạm từ chối ánh xạ hoặc giới hạn quyền theo chính sách an toàn.
3. Ghi lại issuer, serial, SAN, organization ID, environment và namespace liên quan.
4. Đối chiếu hồ sơ tài sản, yêu cầu cấp chứng chỉ và lịch sử thay đổi.
5. Xác định chủ sở hữu có thẩm quyền để giải quyết.
6. Cập nhật registry, thu hồi hoặc cấp lại chứng chỉ nếu cần.
7. Kiểm tra các phiên và tài nguyên có thể đã bị ánh xạ sai.

## 12. Quản lý vòng đời của ánh xạ

Quan hệ giữa chứng chỉ và principal thay đổi theo vòng đời tài sản. Cấp chứng chỉ, gia hạn, thay khóa, chuyển môi trường, chuyển tổ chức và thanh lý đều có thể ảnh hưởng đến ánh xạ.

| Sự kiện | Việc cần làm với ánh xạ |
| --- | --- |
| Cấp chứng chỉ lần đầu | Tạo bản ghi gắn chứng chỉ với principal, tổ chức, môi trường và namespace đã xác minh. |
| Gia hạn cùng danh tính | Xác minh lại quyền và cập nhật quan hệ chứng chỉ mới với principal ổn định. |
| Thay khóa | Liên kết chứng chỉ mới với principal sau khi kiểm tra proof of possession và quyền cấp phát. |
| Chuyển môi trường | Cấp chứng chỉ theo profile và namespace của môi trường đích; không chỉ đổi nhãn trên bản ghi cũ. |
| Chuyển tổ chức | Xác minh quyền sở hữu mới, cập nhật namespace và thu hồi hoặc vô hiệu hóa quan hệ cũ. |
| Thu hồi chứng chỉ | Ngừng dùng chứng chỉ đó để ánh xạ phiên mới theo chính sách; lưu lịch sử phục vụ kiểm toán. |
| Thanh lý thiết bị/dịch vụ | Vô hiệu hóa principal hoặc quan hệ tài sản, thu hồi chứng chỉ và loại bỏ quyền còn sót. |

Không nên xóa lịch sử ánh xạ ngay khi chứng chỉ hết hạn hoặc bị thu hồi. Lịch sử cần thiết cho kiểm toán và điều tra, nhưng bản ghi lịch sử phải được đánh dấu không còn hoạt động để tránh bị dùng lại trong xác thực hiện tại.

## 13. Ví dụ: cùng tên dịch vụ ở hai tổ chức và ba môi trường

Giả sử hai tổ chức `org-042` và `org-057` đều có dịch vụ tên `orders-api`. Mỗi tổ chức có môi trường development, staging và production. Tên logic giống nhau nhưng sáu danh tính cần được tách biệt.

| Organization ID | Environment | Namespace | Principal minh họa |
| --- | --- | --- | --- |
| `org-042` | development | `org-042/dev/services` | `p-042-dev-orders` |
| `org-042` | staging | `org-042/staging/services` | `p-042-stage-orders` |
| `org-042` | production | `org-042/prod/services` | `p-042-prod-orders` |
| `org-057` | development | `org-057/dev/services` | `p-057-dev-orders` |
| `org-057` | staging | `org-057/staging/services` | `p-057-stage-orders` |
| `org-057` | production | `org-057/prod/services` | `p-057-prod-orders` |

Nếu hệ thống chỉ tra cứu `orders-api`, nó có thể trả về nhiều principal. Nếu chỉ tra cứu DNS SAN, hai tổ chức có thể đã dùng hai tên miền khác nhau nhưng vẫn cần xác định môi trường và principal. Một khóa ánh xạ đầy đủ phải giữ được ngữ cảnh tổ chức, môi trường và namespace.

Khi `org-042` development gọi dịch vụ production của `org-057`, chứng chỉ của nó vẫn ánh xạ về principal development thuộc `org-042`. Việc có kết nối mạng hoặc dùng chung CA không thay đổi principal đó. Quyền truy cập chéo chỉ được cấp nếu có một quan hệ ủy quyền riêng, được phê duyệt và giới hạn theo tài nguyên.

## 14. Kiểm toán và giám sát ánh xạ

Để điều tra sự cố và chứng minh quyết định, hệ thống nên ghi lại metadata cần thiết:

- Dấu vân tay chứng chỉ, issuer đã xác minh và serial number.
- Loại SAN và giá trị định danh được dùng để ánh xạ.
- Organization ID, environment, namespace và principal được chọn.
- Nguồn registry hoặc hồ sơ đã cung cấp quan hệ ánh xạ.
- Phiên bản chính sách và thời điểm quyết định.
- Kết quả xác minh chứng chỉ, trạng thái thu hồi và proof of possession.
- Lý do từ chối khi không tìm thấy principal, có xung đột hoặc sai phạm vi.
- Các thay đổi ánh xạ, người hoặc hệ thống phê duyệt và thời điểm có hiệu lực.

Không ghi khóa riêng hoặc bí mật xác thực vào nhật ký. Nhật ký ánh xạ cần được bảo vệ khỏi sửa đổi trái phép và chỉ cấp quyền đọc cho người có nhiệm vụ. Nên theo dõi các dấu hiệu như một SAN đột ngột ánh xạ sang tổ chức khác, chứng chỉ development được dùng ở production, một principal nhận nhiều chứng chỉ không dự kiến hoặc số lượng xung đột namespace tăng bất thường.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Chỉ dùng CN làm principal ID | Tên trùng giữa tổ chức hoặc môi trường. | Dùng định danh có kiểu và ngữ cảnh tổ chức/namespace. |
| Coi issuer là tổ chức sở hữu | Một CA có thể phục vụ nhiều tổ chức hoặc một tổ chức dùng nhiều CA. | Dùng registry và chính sách phát hành để xác định quan hệ. |
| Bỏ qua môi trường | Chứng chỉ development có thể được gán nhầm principal production. | Tách trust, profile hoặc namespace theo môi trường. |
| Dùng chung namespace giữa tenant | Có thể va chạm hoặc truy cập chéo tổ chức. | Phân vùng namespace và kiểm tra quyền sở hữu định danh. |
| Tra cứu chỉ bằng serial number | Trùng serial giữa các CA có thể dẫn đến nhầm chứng chỉ. | Kết hợp issuer đã xác minh và thông tin định danh phù hợp. |
| So khớp namespace bằng chuỗi con | Tên giả có thể vượt qua kiểm tra ranh giới. | Dùng quy tắc so khớp theo loại định danh và ranh giới chính xác. |
| Tin tenant hoặc environment do client tự khai | Client có thể tự nhận tổ chức hoặc môi trường khác. | Xác định từ chứng chỉ, profile và nguồn dữ liệu có thẩm quyền. |
| Tự chọn principal đầu tiên khi có nhiều kết quả | Quyền có thể bị gán sai và không ổn định. | Từ chối trường hợp mơ hồ và xử lý xung đột. |
| Tự động hợp nhất quyền từ nhiều SAN | Một chứng chỉ có thể nhận quyền vượt phạm vi. | Quy định định danh chính và chính sách đa SAN rõ ràng. |
| Giữ ánh xạ cũ sau khi chuyển tổ chức | Danh tính cũ tiếp tục được chấp nhận. | Vô hiệu hóa quan hệ cũ, cấp mới và lưu lịch sử. |

## 16. Danh sách kiểm tra khi thiết kế identity mapping

Trước khi chấp nhận một chứng chỉ làm danh tính trong hệ thống, hãy xác nhận:

1. Chuỗi chứng chỉ, chữ ký, thời hạn, trạng thái thu hồi và mục đích sử dụng đã được xác minh.
2. Bên kết nối chứng minh kiểm soát khóa riêng tương ứng.
3. Issuer được nhận diện theo khóa và chuỗi tin cậy, không chỉ theo tên hiển thị.
4. Định danh được trích xuất từ trường SAN hoặc thuộc tính được profile cho phép, với loại dữ liệu rõ ràng.
5. Organization ID lấy từ nguồn dữ liệu có thẩm quyền và ổn định.
6. Environment được xác định theo trust/profile/namespace đã được quản lý, không dựa vào chuỗi tự khai.
7. Namespace có chủ sở hữu, quy tắc cấp phát và ranh giới so khớp rõ ràng.
8. Khóa tra cứu giữ đủ ngữ cảnh issuer, loại định danh, tổ chức, môi trường và namespace.
9. Không có nhiều principal mâu thuẫn cùng khớp; trường hợp mơ hồ bị từ chối.
10. Nhiều SAN và wildcard được xử lý theo profile, không tự động hợp nhất quyền.
11. Danh tính đã ánh xạ được phân quyền riêng theo tài nguyên và hành động.
12. Gia hạn, thay khóa, chuyển tổ chức, chuyển môi trường và thu hồi cập nhật ánh xạ đúng vòng đời.
13. Nhật ký ghi đủ bằng chứng và lý do quyết định mà không chứa bí mật.
14. Đã kiểm thử va chạm tên, tenant giả, chứng chỉ sai môi trường, namespace gần giống và dữ liệu registry không nhất quán.

Ánh xạ chứng chỉ an toàn cần giữ riêng tổ chức, môi trường và namespace để cùng một chuỗi tên không thể bị diễn giải thành nhiều danh tính ngoài ý muốn. Chứng chỉ đã xác minh cung cấp bằng chứng mật mã và định danh theo profile; registry có thẩm quyền xác định chủ thể thuộc miền quản trị nào; chính sách ánh xạ liên kết chúng với một principal duy nhất. Khi ranh giới được duy trì qua cả vòng đời và phân quyền được thực hiện riêng, hệ thống giảm nguy cơ va chạm danh tính, truy cập chéo tenant và nhầm lẫn giữa môi trường thử nghiệm với sản xuất.
