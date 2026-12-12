# Gắn quyền truy cập với danh tính theo nguyên tắc tối thiểu

Chứng chỉ số giúp hệ thống xác minh danh tính của một cá nhân, thiết bị hoặc dịch vụ. Sau khi xác thực chứng chỉ thành công, hệ thống cần quyết định chủ thể đó được phép truy cập tài nguyên nào và thực hiện hành động gì. Đây là bước **phân quyền (authorization)**. Chứng chỉ hợp lệ không tự động cấp mọi quyền; nó cung cấp bằng chứng danh tính để hệ thống ánh xạ thành một chủ thể bảo mật (principal) rồi áp dụng chính sách truy cập.

Nguyên tắc quyền tối thiểu (least privilege) yêu cầu mỗi principal chỉ nhận những quyền cần thiết để hoàn thành nhiệm vụ được giao, trong phạm vi tài nguyên và thời gian phù hợp. Quyền nên được cấp rõ ràng, mặc định từ chối khi không có chính sách cho phép, có thể rà soát và thu hồi khi nhu cầu thay đổi.

Nội dung này trình bày xác thực và phân quyền dựa trên chứng chỉ ở phạm vi bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Xác thực danh tính và phân quyền là hai quyết định khác nhau

Trong một hệ thống sử dụng chứng chỉ, luồng cơ bản gồm hai quyết định:

- **Xác thực (authentication):** kiểm tra chứng chỉ, chuỗi tin cậy, thời hạn, trạng thái thu hồi, danh tính và bằng chứng chủ thể kiểm soát khóa riêng. Kết quả là một danh tính đã được xác minh theo chính sách.
- **Phân quyền (authorization):** dùng danh tính đó cùng tài nguyên, hành động và ngữ cảnh để quyết định cho phép hay từ chối yêu cầu.

Ví dụ, một dịch vụ báo cáo kết nối tới dịch vụ quản lý thanh toán bằng mTLS. Chứng chỉ máy khách được xác minh thành công và ánh xạ thành principal `payment-reporting-service`. Kết quả xác thực chỉ cho biết bên gọi là dịch vụ báo cáo đã được nhận diện. Chính sách phân quyền có thể cho phép principal này đọc trạng thái giao dịch, nhưng từ chối hoàn tiền, sửa thông tin người nhận hoặc thay đổi cấu hình thanh toán.

Nếu chứng chỉ hợp lệ nhưng principal không có quyền thực hiện hành động, yêu cầu phải bị từ chối ở tầng phân quyền. Nếu chứng chỉ không hợp lệ, hệ thống phải từ chối ở tầng xác thực trước khi tạo một principal đã xác thực. Không nên dùng kết quả của lớp này để thay thế lớp kia.

## 2. Từ chứng chỉ X.509 đến principal

Chứng chỉ X.509 chứa khóa công khai và các thuộc tính nhận diện, chẳng hạn Subject, Subject Alternative Name (SAN), Issuer, thời hạn và các phần mở rộng. Sau khi xác minh chứng chỉ, hệ thống cần ánh xạ những thuộc tính đáng tin cậy thành một định danh nội bộ ổn định.

Principal có thể đại diện cho:

- Một người dùng hoặc nhân viên.
- Một dịch vụ đang gọi dịch vụ khác.
- Một thiết bị được quản lý.
- Một tác nhân tự động hoặc một workload trong hạ tầng.
- Một tổ chức hoặc đơn vị được xác minh theo chính sách.

Việc ánh xạ phải dựa trên thuộc tính đã được xác minh và quy tắc rõ ràng. Một số lựa chọn thường gặp:

| Thuộc tính | Cách sử dụng có thể phù hợp | Điểm cần thận trọng |
| --- | --- | --- |
| SAN DNS | Nhận diện dịch vụ hoặc máy chủ theo tên DNS đã xác minh | Phải kiểm tra đúng tên đích và miền được phép; không chấp nhận tên chỉ vì nó xuất hiện trong chứng chỉ |
| SAN URI | Nhận diện workload hoặc dịch vụ theo định danh URI | Cần quy định namespace, issuer và quy tắc chuẩn hóa URI |
| SAN email | Nhận diện địa chỉ email trong hồ sơ chứng chỉ phù hợp | Địa chỉ có thể thay đổi hoặc được tái sử dụng; cần nguồn xác minh và chính sách vòng đời |
| Subject Distinguished Name | Ánh xạ theo tên chủ thể hoặc thuộc tính tổ chức | Subject có thể không duy nhất; không nên chỉ dựa vào Common Name nếu thiếu quy tắc bổ sung |
| Issuer kết hợp serial number | Nhận diện một chứng chỉ cụ thể | Cấp lại hoặc luân chuyển chứng chỉ sẽ tạo serial mới, cần cập nhật ánh xạ |
| Fingerprint chứng chỉ | Nhận diện chính xác một chứng chỉ đã được phê duyệt | Thay chứng chỉ làm fingerprint đổi; cần quy trình chuyển đổi và thu hồi fingerprint cũ |

Không có một thuộc tính duy nhất phù hợp cho mọi loại principal. Hệ thống cần xác định danh tính dựa trên hồ sơ cấp phát, CA được tin cậy và mục đích sử dụng. Nếu nhiều CA có thể phát hành cùng một tên, ánh xạ chỉ dựa vào tên có thể khiến chứng chỉ từ nguồn không mong muốn nhận cùng principal.

Một định danh nội bộ nên ổn định qua các lần gia hạn chứng chỉ khi danh tính nghiệp vụ không thay đổi. Ví dụ, principal của một dịch vụ có thể giữ nguyên dù serial number và fingerprint thay đổi sau luân chuyển khóa. Nếu chính sách gắn quyền trực tiếp với fingerprint, cần quy trình cập nhật quyền và danh sách được phép cho mỗi lần thay chứng chỉ.

## 3. Chứng chỉ không phải danh sách quyền truy cập

Chứng chỉ thông thường xác nhận mối liên hệ giữa danh tính và khóa công khai theo chính sách của CA. Các trường như Subject, SAN, Key Usage, Extended Key Usage hoặc Certificate Policies có thể cung cấp thông tin phục vụ xác minh và phân loại, nhưng không tự động là quyền truy cập tài nguyên của ứng dụng.

Ví dụ:

- EKU `clientAuth` cho biết chứng chỉ được dự kiến dùng cho xác thực máy khách TLS; nó không cấp quyền đọc cơ sở dữ liệu.
- Một SAN URI nhận diện dịch vụ gọi; nó không tự cấp quyền gọi mọi API.
- Một OID chính sách chứng chỉ có thể biểu thị hồ sơ cấp phát hoặc mức bảo đảm; ứng dụng chỉ nên dùng nó làm đầu vào chính sách khi có quy tắc tin cậy rõ ràng.
- Một trường tổ chức hoặc đơn vị không nên được diễn giải thành vai trò quản trị nếu CA và quy trình cấp phát không bảo đảm thuộc tính đó.

Nếu tổ chức cần mang thuộc tính hoặc quyền được ủy quyền trong chứng chỉ, phải có hồ sơ, nguồn phát hành và quy tắc xác minh riêng. Chứng chỉ thuộc tính (attribute certificate) là một mô hình riêng để mang thuộc tính về chủ thể; nó cũng cần được xác minh về issuer, phạm vi, thời hạn và chính sách. Không nên tự suy ra quyền từ một trường văn bản tùy ý trong chứng chỉ X.509.

Thiết kế thường dễ quản trị hơn khi chứng chỉ cung cấp danh tính, còn hệ thống quản lý truy cập tập trung giữ vai trò, nhóm và quyền tài nguyên. Khi quyền thay đổi, tổ chức có thể cập nhật chính sách mà không cần cấp lại chứng chỉ chỉ để thay đổi quyền ứng dụng.

## 4. Áp dụng nguyên tắc quyền tối thiểu

Quyền tối thiểu có nghĩa là chỉ cấp đúng quyền cần thiết, cho đúng chủ thể, trên đúng tài nguyên và trong khoảng thời gian cần thiết. Nguyên tắc này giảm thiệt hại nếu khóa riêng bị lộ, chứng chỉ bị sử dụng sai hoặc một dịch vụ bị xâm phạm.

Một chính sách quyền tối thiểu cần trả lời:

1. **Ai?** Principal nào đã được xác thực?
2. **Trên tài nguyên nào?** Tài nguyên cụ thể, phạm vi dữ liệu hoặc nhóm đối tượng nào được truy cập?
3. **Làm hành động gì?** Đọc, tạo, cập nhật, xóa, phê duyệt, ký hoặc quản trị?
4. **Trong điều kiện nào?** Môi trường, thời gian, mức độ nhạy cảm, trạng thái thiết bị hoặc ngữ cảnh yêu cầu nào được phép?
5. **Trong bao lâu?** Quyền có thời hạn, cần phê duyệt lại hoặc cần rà soát vào thời điểm nào?

Các quy tắc cơ bản:

- Mặc định từ chối nếu không có chính sách cho phép rõ ràng.
- Không cấp quyền quản trị chỉ vì principal đã xác thực bằng chứng chỉ.
- Tách quyền đọc khỏi quyền ghi, xóa, phê duyệt và quản lý cấu hình.
- Giới hạn phạm vi tài nguyên thay vì cấp quyền trên toàn hệ thống.
- Dùng quyền tạm thời cho công việc đặc biệt và tự động hết hạn khi hoàn tất.
- Rà soát và loại bỏ quyền không còn cần thiết.
- Ghi nhận quyết định truy cập để có thể kiểm toán.

Quyền tối thiểu cần được áp dụng cả với dịch vụ nội bộ. Một dịch vụ được CA nội bộ tin cậy không có nghĩa nó phải được truy cập tất cả dịch vụ hoặc dữ liệu trong mạng.

## 5. Mô hình RBAC và ABAC

Hai mô hình thường dùng để gắn quyền với principal là RBAC và ABAC. Chúng có thể được kết hợp.

### Role-Based Access Control (RBAC)

RBAC gán quyền cho vai trò; principal được gán một hoặc nhiều vai trò theo trách nhiệm. Ví dụ, principal `payment-reporting-service` được gán vai trò `transaction-reader`, và vai trò này chỉ có quyền đọc trạng thái giao dịch.

Ưu điểm của RBAC là dễ quản lý khi tổ chức có nhóm nhiệm vụ ổn định. Tuy nhiên, vai trò quá rộng hoặc tích lũy quá nhiều vai trò có thể khiến quyền vượt nhu cầu thực tế. Cần định nghĩa vai trò theo nhiệm vụ cụ thể và rà soát thành viên định kỳ.

### Attribute-Based Access Control (ABAC)

ABAC quyết định dựa trên thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Thuộc tính chủ thể có thể gồm principal, nhóm, loại workload hoặc đơn vị; thuộc tính tài nguyên có thể gồm mức nhạy cảm, chủ sở hữu hoặc vùng dữ liệu; thuộc tính môi trường có thể gồm thời gian, mạng nguồn hoặc trạng thái thiết bị.

Ví dụ, một dịch vụ có thể đọc dữ liệu báo cáo nếu principal thuộc nhóm báo cáo, tài nguyên nằm trong phạm vi được giao và yêu cầu đến từ môi trường sản xuất đã được phê duyệt. Nếu một điều kiện không đạt, chính sách từ chối.

### Kết hợp RBAC và ABAC

RBAC có thể xác định quyền nền theo nhiệm vụ, còn ABAC giới hạn quyền theo tài nguyên và ngữ cảnh. Dù dùng mô hình nào, thuộc tính danh tính lấy từ chứng chỉ phải được xác minh trước khi đưa vào quyết định. Không tin một thuộc tính chỉ vì nó được gửi trong dữ liệu yêu cầu.

| Tiêu chí | RBAC | ABAC |
| --- | --- | --- |
| Cơ sở quyết định | Vai trò được gán cho principal | Thuộc tính chủ thể, tài nguyên, hành động và môi trường |
| Phù hợp khi | Nhiệm vụ và nhóm quyền tương đối ổn định | Cần giới hạn linh hoạt theo tài nguyên và ngữ cảnh |
| Rủi ro thường gặp | Vai trò quá rộng hoặc tích lũy quyền | Chính sách phức tạp, thuộc tính sai hoặc không nhất quán |
| Kiểm soát | Rà soát vai trò và thành viên | Quản trị nguồn thuộc tính, quy tắc và thứ tự áp dụng |

## 6. Luồng từ chứng chỉ đến quyết định truy cập

Một luồng tham khảo cho dịch vụ sử dụng mTLS:

1. Client kết nối và trình bày chứng chỉ máy khách.
2. Điểm kết thúc TLS xác minh chuỗi, thời hạn, trạng thái thu hồi, danh tính, EKU/KU và bằng chứng kiểm soát khóa riêng.
3. Hệ thống ánh xạ thuộc tính chứng chỉ đã xác minh thành principal nội bộ ổn định.
4. Thành phần phân quyền lấy vai trò hoặc thuộc tính đáng tin cậy của principal.
5. Chính sách đánh giá principal, tài nguyên, hành động và ngữ cảnh.
6. Yêu cầu chỉ được thực hiện khi quyết định là cho phép.
7. Hệ thống ghi nhận principal, tài nguyên, hành động, kết quả và lý do theo chính sách kiểm toán.

```text
Chứng chỉ máy khách
        |
        v
Xác minh TLS / PKI
(chuỗi, thời hạn, thu hồi, EKU/KU, proof of possession)
        |
        v
Ánh xạ danh tính đã xác minh
        |
        v
Principal nội bộ
        |
        +------ Vai trò / thuộc tính đáng tin cậy
        |
        v
Chính sách truy cập
(principal + tài nguyên + hành động + ngữ cảnh)
        |
        v
   Cho phép / Từ chối
        |
        v
Thực hiện hoặc chặn yêu cầu + ghi kiểm toán
```

Nếu TLS kết thúc tại proxy hoặc cổng API, dịch vụ phía sau chỉ được tin danh tính do điểm kết thúc TLS xác minh và chuyển qua kênh nội bộ được bảo vệ. Không nên tin trực tiếp một header danh tính do client bên ngoài tự gửi. Proxy cần xóa hoặc ghi đè header do client cung cấp, xác thực kết nối tới dịch vụ phía sau và bảo vệ tính toàn vẹn của thông tin principal.

## 7. Ví dụ thiết kế quyền tối thiểu cho dịch vụ

Giả sử một tổ chức có ba dịch vụ:

- `report-service`: tổng hợp và đọc dữ liệu báo cáo.
- `payment-service`: xử lý giao dịch và hoàn tiền.
- `audit-service`: đọc sự kiện kiểm toán và lưu trữ bằng chứng.

Mỗi dịch vụ có chứng chỉ máy khách do CA nội bộ phát hành. Sau khi xác minh chứng chỉ, hệ thống ánh xạ chúng thành principal tương ứng. Chính sách quyền có thể như sau:

| Principal | Tài nguyên | Hành động được phép | Hành động bị từ chối |
| --- | --- | --- | --- |
| `report-service` | Dữ liệu giao dịch đã được phép báo cáo | Đọc | Tạo giao dịch, hoàn tiền, xóa |
| `payment-service` | Giao dịch thuộc phạm vi xử lý | Tạo và cập nhật trạng thái theo quy trình | Quản trị CA, sửa log kiểm toán |
| `audit-service` | Nhật ký kiểm toán | Đọc và lưu trữ theo chính sách | Thay đổi giao dịch, hoàn tiền |

Nếu `report-service` gửi yêu cầu hoàn tiền, chứng chỉ của nó vẫn hợp lệ nhưng chính sách không cho phép hành động đó. Hệ thống từ chối yêu cầu và ghi nhận `authorization denied`. Nếu chứng chỉ của `report-service` hết hạn hoặc bị thu hồi, kết nối bị từ chối ở bước xác thực trước khi xét quyền.

Ví dụ này cho thấy phân quyền theo principal giới hạn ảnh hưởng khi một dịch vụ bị xâm phạm. Kẻ tấn công kiểm soát `report-service` không tự động có quyền hoàn tiền hoặc thay đổi dữ liệu thanh toán.

## 8. Quyền truy cập phải theo vòng đời chứng chỉ và danh tính

Danh tính và quyền có thể thay đổi trong khi chứng chỉ vẫn còn thời hạn. Ví dụ, nhân viên chuyển bộ phận, dịch vụ bị ngừng, thiết bị bị mất hoặc một workload không còn được phép gọi hệ thống. Do đó, chính sách phân quyền cần có vòng đời riêng và liên kết với quản lý chứng chỉ.

Các sự kiện cần xử lý:

- **Cấp chứng chỉ:** xác minh danh tính, quyền yêu cầu và phạm vi principal trước khi gán quyền ban đầu.
- **Gia hạn hoặc thay khóa:** giữ principal nghiệp vụ nếu danh tính không đổi, nhưng xác minh lại chứng chỉ và cập nhật serial/fingerprint nếu chính sách có dùng chúng.
- **Thay đổi vai trò:** cập nhật quyền trong hệ thống phân quyền; không giả định chứng chỉ còn hạn đồng nghĩa vai trò cũ vẫn đúng.
- **Thu hồi chứng chỉ:** từ chối xác thực chứng chỉ đã thu hồi theo chính sách và vô hiệu hóa phiên hoặc thông tin xác thực liên quan khi cần.
- **Chấm dứt danh tính:** loại bỏ quyền và chặn cấp mới; thu hồi chứng chỉ còn hiệu lực nếu chủ thể không còn đủ điều kiện.
- **Sự cố khóa riêng:** thay khóa, thu hồi chứng chỉ liên quan, rà soát hoạt động đã thực hiện và kiểm tra quyền của principal bị ảnh hưởng.

Hệ thống có thể cache kết quả xác thực hoặc phân quyền để tăng hiệu năng. Cache phải có thời hạn phù hợp và cơ chế vô hiệu hóa khi chứng chỉ bị thu hồi, principal bị khóa hoặc quyền thay đổi. Cache quyền quá lâu có thể khiến một chủ thể tiếp tục truy cập sau khi đã mất thẩm quyền.

## 9. Các biện pháp bảo vệ chính sách phân quyền

**Quản trị nguồn danh tính:** chỉ dùng thuộc tính từ chứng chỉ đã được xác minh và nguồn quản lý danh tính đáng tin cậy. Không cho phép requester tự chọn một principal hoặc vai trò tùy ý trong yêu cầu truy cập.

**Từ chối mặc định:** nếu không tìm thấy chính sách cho principal, tài nguyên hoặc hành động, từ chối. Không dùng quyền mặc định rộng chỉ để tránh lỗi vận hành.

**Tách nhiệm vụ:** người hoặc dịch vụ có quyền yêu cầu chứng chỉ không nhất thiết được quyền phê duyệt quyền truy cập. Với quyền đặc biệt, nên có phê duyệt độc lập và kiểm soát thay đổi.

**Giới hạn thời gian:** quyền đặc biệt nên có thời hạn, mục đích và chủ sở hữu. Quyền tạm thời phải tự hết hạn hoặc được rà soát trước khi gia hạn.

**Bảo vệ đường truyền danh tính:** nếu proxy chuyển principal tới dịch vụ phía sau, chỉ chấp nhận thông tin từ proxy tin cậy qua kênh bảo vệ; ngăn client giả mạo header hoặc trường nhận diện.

**Kiểm toán:** ghi nhận principal, chứng chỉ hoặc issuer/serial cần thiết, tài nguyên, hành động, kết quả và chính sách được áp dụng. Không ghi khóa riêng, bí mật phiên hoặc dữ liệu xác thực nhạy cảm.

**Rà soát quyền:** định kỳ xác nhận mỗi principal còn cần quyền nào, ai là chủ sở hữu nghiệp vụ và quyền nào cần bị loại bỏ.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Coi chứng chỉ hợp lệ là được phép truy cập mọi tài nguyên | Danh tính xác thực có quyền quá rộng | Tách xác thực khỏi phân quyền và áp dụng chính sách theo tài nguyên/hành động |
| Ánh xạ chỉ theo Common Name không duy nhất | Nhiều chứng chỉ có thể nhận cùng principal | Dùng thuộc tính đã xác minh với namespace và issuer phù hợp |
| Coi EKU `clientAuth` là quyền gọi API | Nhầm mục đích xác thực TLS với quyền ứng dụng | Dùng EKU để kiểm tra vai trò chứng chỉ, rồi đánh giá quyền riêng |
| Tin vai trò do client tự gửi | Client có thể tự nâng quyền | Lấy vai trò từ nguồn đáng tin cậy và chính sách được quản lý |
| Cấp quyền quản trị cho mọi dịch vụ nội bộ | Một dịch vụ bị xâm phạm có thể ảnh hưởng toàn hệ thống | Cấp quyền tối thiểu theo nhiệm vụ và tài nguyên |
| Dùng fingerprint làm định danh duy nhất nhưng không có quy trình luân chuyển | Chứng chỉ mới hợp lệ bị từ chối hoặc quyền cũ không được loại bỏ | Quản lý ánh xạ trong quá trình thay chứng chỉ và thu hồi fingerprint cũ |
| Cache quyền quá lâu | Quyền đã thu hồi vẫn được sử dụng | Đặt TTL phù hợp và cơ chế vô hiệu hóa cache |
| Tin header danh tính từ client qua proxy | Có thể giả mạo principal | Proxy xóa header bên ngoài, tự thiết lập danh tính và bảo vệ kết nối nội bộ |
| Không rà soát quyền sau khi chủ thể đổi vai trò | Quyền cũ tồn tại lâu hơn nhu cầu | Liên kết vòng đời danh tính với rà soát và thu hồi quyền |

## 11. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Chứng chỉ hợp lệ và ánh xạ tới principal đã biết | Principal được xác định đúng; tiếp tục đánh giá chính sách |
| Chứng chỉ hợp lệ nhưng không ánh xạ được danh tính | Từ chối theo chính sách, không tạo principal tùy ý |
| Hai issuer khác nhau phát hành cùng Subject | Không gộp thành một principal nếu trust domain không được phép |
| Principal có quyền đọc nhưng yêu cầu xóa | Từ chối hành động xóa |
| Principal không có chính sách tương ứng | Từ chối mặc định |
| Principal thuộc vai trò đúng nhưng tài nguyên ngoài phạm vi | Từ chối truy cập tài nguyên đó |
| Chứng chỉ có EKU `clientAuth` nhưng principal không có quyền API | Xác thực có thể thành công; phân quyền từ chối |
| Chứng chỉ hết hạn hoặc bị thu hồi | Từ chối ở bước xác thực, không dùng quyền đã cache để bỏ qua |
| Chứng chỉ được gia hạn, serial thay đổi nhưng danh tính không đổi | Ánh xạ principal tiếp tục đúng theo chính sách; chứng chỉ mới vẫn được xác minh |
| Principal bị khóa hoặc vai trò bị thu hồi | Yêu cầu mới bị từ chối và cache quyền được vô hiệu hóa theo chính sách |
| Proxy nhận header danh tính giả từ client | Header bị xóa/ghi đè; dịch vụ chỉ nhận principal do proxy xác minh |
| Quyền tạm thời hết hạn | Từ chối hành động sau thời điểm hết hạn |
| Hai dịch vụ có cùng CA nhưng quyền khác nhau | Mỗi principal chỉ có quyền đã gán; không suy rộng quyền từ CA chung |

Kiểm thử nên bao gồm cả trường hợp cho phép và từ chối. Với mỗi yêu cầu, xác nhận danh tính được ánh xạ đúng, chính sách được chọn đúng, hành động thực tế không vượt quyền và log ghi đúng nguyên nhân. Không chỉ kiểm tra mã phản hồi; cần kiểm tra trạng thái tài nguyên sau yêu cầu để chắc chắn thao tác bị từ chối không tạo tác động phụ.

## 12. Danh sách kiểm tra khi thiết kế phân quyền dựa trên chứng chỉ

- [ ] Đã xác định loại principal và thuộc tính chứng chỉ được dùng để ánh xạ danh tính.
- [ ] Thuộc tính ánh xạ đã được xác minh theo đúng CA, trust domain và hồ sơ cấp phát.
- [ ] Không dùng một trường tên không duy nhất làm định danh duy nhất nếu thiếu ràng buộc bổ sung.
- [ ] Đã tách kết quả xác thực chứng chỉ khỏi quyết định phân quyền.
- [ ] Đã định nghĩa quyền theo principal, tài nguyên, hành động và ngữ cảnh.
- [ ] Mặc định từ chối khi không có chính sách cho phép.
- [ ] Đã áp dụng quyền tối thiểu, giới hạn phạm vi và thời hạn quyền đặc biệt.
- [ ] Vai trò và quyền được lấy từ nguồn đáng tin cậy, không nhận tùy ý từ client.
- [ ] Đã có quy trình cập nhật quyền khi danh tính hoặc vai trò thay đổi.
- [ ] Đã xử lý thu hồi chứng chỉ, vô hiệu hóa principal và cache xác thực/phân quyền.
- [ ] Đã bảo vệ thông tin danh tính khi proxy chuyển tới dịch vụ phía sau.
- [ ] Có log quyết định và quy trình rà soát quyền định kỳ.
- [ ] Đã kiểm thử cả truy cập được phép, truy cập bị từ chối và các tình huống luân chuyển chứng chỉ.

## Ghi nhớ

- Chứng chỉ xác thực danh tính; hệ thống phân quyền quyết định principal được làm gì trên tài nguyên nào.
- Ánh xạ chứng chỉ thành principal phải dựa trên thuộc tính đã xác minh, có xét issuer và trust domain.
- KU/EKU mô tả mục đích sử dụng khóa/chứng chỉ, không tự cấp quyền truy cập ứng dụng.
- Nguyên tắc quyền tối thiểu yêu cầu phạm vi hẹp, mặc định từ chối, thời hạn phù hợp và rà soát định kỳ.
- RBAC gán quyền theo vai trò; ABAC đánh giá thuộc tính của chủ thể, tài nguyên, hành động và môi trường; có thể kết hợp cả hai.
- Quyền phải được cập nhật khi danh tính, vai trò, chứng chỉ hoặc trạng thái thu hồi thay đổi.
- Mọi quyết định cho phép hoặc từ chối cần có thể giải thích và kiểm toán mà không làm lộ bí mật xác thực.
