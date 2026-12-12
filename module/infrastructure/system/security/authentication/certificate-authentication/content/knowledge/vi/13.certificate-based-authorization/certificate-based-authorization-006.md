# Giới hạn tin cậy vào thuộc tính do chứng chỉ tự mang theo

Chứng chỉ số chứa các thông tin được tổ chức phát hành ký, chẳng hạn tên chủ thể, tên thay thế, tổ chức, mục đích sử dụng hoặc mã chính sách. Chữ ký hợp lệ chứng minh nội dung chứng chỉ không bị sửa đổi sau khi phát hành và liên kết nội dung đó với khóa của tổ chức phát hành. Tuy nhiên, điều này không có nghĩa mọi thuộc tính trong chứng chỉ đều là sự thật tuyệt đối, còn hiện hành hoặc tự động trao quyền truy cập.

Khi phân quyền dựa trên chứng chỉ, hệ thống phải xác định rõ tổ chức phát hành đã xác minh điều gì, theo hồ sơ nào, cho phạm vi nào và trong thời gian nào. Một thuộc tính như OU, nhóm, vai trò hoặc mã chính sách chỉ nên được dùng khi có quy tắc cấp phát, nguồn tin cậy và mục đích sử dụng được phê duyệt. Việc chứng chỉ được một CA tin cậy ký không đủ để biến mọi chuỗi văn bản trong chứng chỉ thành quyền truy cập.

Bài học này trình bày cách giới hạn niềm tin vào thuộc tính chứng chỉ và dùng chúng an toàn trong quyết định phân quyền ở mức bảo mật hệ thống chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích chữ ký chứng chỉ chứng minh điều gì và không chứng minh điều gì về thuộc tính được chứa bên trong.
- Phân biệt định danh, thuộc tính mô tả, mục đích sử dụng và quyền truy cập.
- Đánh giá mức bảo đảm của Subject, SAN, OU, EKU, Certificate Policies và phần mở rộng tùy chỉnh.
- Giới hạn nguồn CA, hồ sơ cấp phát và loại thuộc tính được phép dùng cho từng quyết định.
- Tránh cấp quyền trực tiếp từ dữ liệu do chứng chỉ tự khai báo hoặc từ CA không có thẩm quyền.
- Kết hợp thuộc tính chứng chỉ với danh mục danh tính và chính sách phân quyền có thẩm quyền.
- Xử lý thuộc tính lỗi thời, mâu thuẫn, bị thu hồi hoặc không thể xác minh.

## 1. Chữ ký chứng chỉ xác nhận điều gì?

Một chứng chỉ khóa công khai X.509 là một cấu trúc dữ liệu được CA hoặc tổ chức phát hành ký. Nội dung có thể chứa danh tính chủ thể, khóa công khai, thời hạn, mục đích sử dụng và các thuộc tính khác.

Khi xác minh chữ ký chứng chỉ thành công, bên xác minh có bằng chứng rằng:

- Nội dung được xác minh đúng với nội dung mà người giữ khóa ký của tổ chức phát hành đã ký.
- Chứng chỉ được phát hành dưới danh tính của issuer trong đường dẫn tin cậy đang được chấp nhận.
- Các trường và phần mở rộng không bị thay đổi sau khi ký mà không làm chữ ký mất hiệu lực.

Chữ ký không tự chứng minh rằng:

- Mọi thông tin do người yêu cầu chứng chỉ cung cấp đều đúng.
- CA đã kiểm tra mọi thuộc tính theo mức bảo đảm mà hệ thống phân quyền mong muốn.
- Thuộc tính vẫn còn đúng ở thời điểm hiện tại.
- Chủ thể vẫn đang làm việc ở đơn vị, giữ vai trò hoặc có quyền như lúc cấp chứng chỉ.
- Chủ thể được phép thực hiện một hành động nghiệp vụ cụ thể.

CA chỉ có thể xác nhận các thông tin mà quy trình đăng ký, kiểm tra và hồ sơ cấp phát của nó thực sự bao phủ. Nếu CA xác minh quyền kiểm soát một tên DNS nhưng không xác minh quan hệ lao động của người yêu cầu, chứng chỉ không thể được dùng làm bằng chứng rằng người đó là nhân viên của tổ chức.

### Nguồn gốc khác với mức bảo đảm

Issuer cho biết ai đã ký chứng chỉ. Hồ sơ cấp phát (certificate profile) và quy trình xác minh cho biết issuer đã kiểm tra điều gì trước khi ký. Hai chứng chỉ cùng được một CA phát hành có thể mang mức bảo đảm khác nhau nếu được cấp theo các profile khác nhau.

Ví dụ, CA có thể phát hành:

- Chứng chỉ máy chủ sau khi xác minh quyền kiểm soát tên DNS.
- Chứng chỉ thiết bị sau khi xác minh thiết bị đã đăng ký trong danh mục tài sản.
- Chứng chỉ người dùng sau khi xác minh danh tính theo quy trình nhân sự.

Không nên suy ra chứng chỉ máy chủ đã xác minh danh tính nhân viên, hoặc chứng chỉ người dùng có quyền quản trị, chỉ vì chúng cùng được ký bởi một CA thuộc tổ chức.

## 2. Phân biệt định danh, thuộc tính và quyền

Một quyết định phân quyền an toàn cần phân biệt ba lớp thông tin:

- **Định danh:** chủ thể là ai, ví dụ mã người dùng, mã thiết bị hoặc mã dịch vụ.
- **Thuộc tính:** chủ thể có đặc điểm nào, ví dụ thuộc đơn vị nào, loại thiết bị nào, môi trường nào hoặc mục đích chứng chỉ nào.
- **Quyền:** chủ thể được phép thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào.

Các lớp này liên quan nhưng không đồng nghĩa. Một chứng chỉ có thể xác nhận thiết bị thuộc nhóm thiết bị sản xuất, nhưng điều đó không tự trao quyền đọc mọi dữ liệu sản xuất. Một chứng chỉ có thể xác nhận người dùng thuộc đơn vị tài chính, nhưng không tự trao quyền phê duyệt giao dịch.

| Dữ liệu | Ví dụ | Có thể hỗ trợ | Không tự chứng minh |
|---|---|---|---|
| Định danh | Mã chủ thể ổn định trong SAN URI | Tra cứu đúng hồ sơ | Mọi quyền của chủ thể |
| Thuộc tính tổ chức | OU hoặc mã đơn vị | Phân loại, áp dụng chính sách | Chủ thể hiện vẫn thuộc đơn vị đó |
| Mục đích chứng chỉ | EKU clientAuth hoặc serverAuth | Giới hạn mục đích mật mã | Quyền nghiệp vụ |
| Chính sách chứng chỉ | Certificate Policy OID | Nhận diện profile hoặc mức bảo đảm theo quy ước | Quyền truy cập nếu chưa có quy tắc ánh xạ |
| Quyền ứng dụng | Vai trò người duyệt hoặc quyền quản trị | Quyết định truy cập | Không nên được suy ra chỉ từ chuỗi văn bản không được kiểm chứng |

Quyền truy cập nên được quyết định bởi chính sách có thẩm quyền dựa trên định danh đã xác minh, thuộc tính đáng tin cậy, trạng thái hiện tại và ngữ cảnh yêu cầu. Chứng chỉ có thể cung cấp một số đầu vào, nhưng không nên trở thành nguồn quyền duy nhất nếu quy trình cấp phát không được thiết kế như một hệ thống cấp quyền.

## 3. Đánh giá các thuộc tính thường gặp trong chứng chỉ

### Subject Distinguished Name và Common Name

Subject DN mô tả chủ thể bằng các thành phần tên có cấu trúc như tổ chức, đơn vị hoặc Common Name (CN). Các giá trị này có thể hữu ích để hiển thị hoặc hỗ trợ tra cứu, nhưng không mặc nhiên duy nhất, bất biến hay được xác minh theo cùng một quy trình.

OU có thể chứa tên phòng ban, nhóm hoặc đơn vị. Nếu người yêu cầu chứng chỉ có thể tự điền OU, hoặc CA chỉ kiểm tra cú pháp mà không đối chiếu danh mục nhân sự, OU không phải bằng chứng đáng tin cậy về tư cách thành viên. Ngay cả khi CA xác minh OU lúc cấp, thuộc tính đó có thể lỗi thời sau khi nhân sự chuyển bộ phận.

Không nên cấp quyền chỉ vì Subject DN chứa chuỗi như OU=Administrators, CN=Finance Manager hoặc một tên chức danh. Cần biết ai có thẩm quyền cấp giá trị, CA đã xác minh ra sao và hệ thống có đối chiếu với trạng thái hiện tại không.

### Subject Alternative Name (SAN)

SAN có thể chứa DNS name, địa chỉ IP, email, URI và các dạng tên khác. Nó thường được dùng để xác minh danh tính dịch vụ hoặc mang một định danh theo hồ sơ cấp phát.

SAN chỉ có ý nghĩa trong loại tên và phạm vi được xác định. DNS SAN xác nhận tên dịch vụ theo quy trình kiểm soát tên của CA; nó không chứng minh chủ sở hữu tên có một vai trò nghiệp vụ. Email SAN cũng không tự chứng minh người dùng hiện còn kiểm soát hộp thư hoặc còn thuộc tổ chức.

Nếu SAN URI mang mã chủ thể nội bộ, hệ thống cần xác minh CA được phép cấp namespace đó và mã đã được đăng ký cho đúng chủ thể. Không nên chấp nhận cùng URI từ bất kỳ CA nào chỉ vì chuỗi URI trùng nhau.

### Key Usage và Extended Key Usage

Key Usage (KU) giới hạn các hoạt động mật mã mà khóa được phép thực hiện. Extended Key Usage (EKU) giới hạn mục đích sử dụng chứng chỉ trong các ngữ cảnh như xác thực máy chủ hoặc client.

Ví dụ, clientAuth cho biết chứng chỉ phù hợp với mục đích xác thực client theo hồ sơ áp dụng. Nó không có nghĩa client được quyền truy cập mọi API. serverAuth cũng không có nghĩa máy chủ được phép đọc hoặc sửa mọi dữ liệu.

KU và EKU là các ràng buộc kỹ thuật về cách dùng khóa/chứng chỉ, không phải vai trò nghiệp vụ như quản trị viên, kế toán hoặc người phê duyệt.

### Certificate Policies

Certificate Policies có thể chứa một hoặc nhiều Policy OID để nhận diện chính sách cấp phát hoặc mức bảo đảm được tổ chức phát hành tuyên bố. OID chỉ có ý nghĩa khi các bên có tài liệu định nghĩa và quy tắc tin cậy tương ứng.

Không nên diễn giải một OID chưa biết thành quyền cao. Ngay cả OID đã biết cũng chỉ có thể hỗ trợ quyết định nếu:

- CA được phép phát hành chứng chỉ theo policy đó.
- Profile và quy trình xác minh thực sự đáp ứng yêu cầu của policy.
- Bên xác minh có quy tắc ánh xạ policy sang ngữ cảnh cụ thể.
- Policy còn được chấp nhận và không bị thay thế hoặc giới hạn bởi chính sách hiện tại.

Một Policy OID không phải access token và không tự cấp vai trò trong ứng dụng.

### Phần mở rộng tùy chỉnh

Tổ chức có thể định nghĩa extension riêng để mang mã tổ chức, nhóm thiết bị, phân loại dữ liệu hoặc thuộc tính khác. Extension tùy chỉnh chỉ đáng tin khi semantics, OID, nguồn cấp, profile, quyền sửa đổi và cách xử lý đã được thống nhất.

Nếu một extension chứa chuỗi role=admin nhưng không có quy trình xác minh người yêu cầu và giới hạn CA được phép phát hành, chuỗi đó chỉ là dữ liệu được ký, không phải bằng chứng đủ để cấp quyền quản trị.

Nếu extension được đánh dấu critical, bên xác minh không hiểu hoặc không thể thực thi đúng phải từ chối chứng chỉ theo quy tắc X.509. Tuy nhiên, cờ critical chỉ yêu cầu xử lý extension; nó không chứng minh nội dung extension có thẩm quyền nghiệp vụ hoặc tự động làm nội dung đó đáng tin.

### Bảng tóm tắt

| Thuộc tính | Có thể dùng cho | Cần xác minh thêm | Không nên tự suy ra |
|---|---|---|---|
| Subject DN / OU / CN | Mô tả hoặc tra cứu chủ thể | Profile, CA, nguồn dữ liệu và tính hiện hành | Vai trò hoặc quyền quản trị |
| SAN DNS/IP | Xác minh tên dịch vụ hoặc endpoint | Quyền kiểm soát tên và phạm vi CA | Quyền nghiệp vụ của chủ dịch vụ |
| SAN email | Tham chiếu địa chỉ theo profile | Quyền sở hữu và trạng thái hiện tại | Danh tính bất biến hoặc quyền truy cập |
| SAN URI | Định danh theo namespace | Thẩm quyền cấp URI, tính duy nhất và hồ sơ chủ thể | Quyền chỉ từ việc chuỗi URI khớp |
| KU / EKU | Giới hạn mục đích mật mã | Profile chứng chỉ và yêu cầu giao thức | Vai trò ứng dụng |
| Certificate Policies | Nhận diện profile/mức bảo đảm | OID, tài liệu policy, CA và quy tắc chấp nhận | Quyền truy cập trực tiếp |
| Custom extension | Thuộc tính theo profile riêng | Định nghĩa, thẩm quyền, tính toàn vẹn và thời hạn | Nội dung tùy ý do issuer ký |

## 4. Giới hạn nguồn tin cậy và phạm vi CA

Một hệ thống có thể tin cậy nhiều CA cho nhiều mục đích. Việc CA nằm trong trust store chung không có nghĩa nó được phép cấp mọi loại danh tính hoặc thuộc tính cho mọi dịch vụ.

### Phân tách trust domain

Nên xác định CA hoặc đường dẫn nào được phép phát hành cho từng loại chủ thể và mục đích. Ví dụ:

| Trust domain | Phạm vi phát hành được phép | Không được dùng để |
|---|---|---|
| CA thiết bị nội bộ | Danh tính thiết bị đã đăng ký | Cấp vai trò người dùng |
| CA người dùng | Danh tính nhân viên theo hồ sơ nhân sự | Cấp danh tính máy chủ |
| CA dịch vụ | Danh tính dịch vụ và tên dịch vụ được kiểm soát | Cấp quyền quản trị cá nhân |
| CA đối tác | Danh tính đối tác trong phạm vi hợp đồng | Cấp quyền cho chủ thể nội bộ không liên quan |

Đây là ví dụ về phân tách chính sách. Mỗi trust domain cần được xác định bằng cấu hình và quy trình quản trị, không dựa vào tên hiển thị của CA.

### Giới hạn theo profile cấp phát

Ngay trong một CA, cần phân biệt profile chứng chỉ. Một CA có thể cấp chứng chỉ máy chủ, client, thiết bị và người dùng với mức kiểm tra khác nhau. Bên xác minh nên kiểm tra profile qua policy OID, extension được kiểm soát hoặc metadata quản trị đáng tin cậy.

Không nên chỉ dựa vào tên CA hoặc một trường OU chung để xác định profile. Nếu CA không cung cấp cách phân biệt profile đủ tin cậy, hệ thống nên giới hạn phạm vi sử dụng hoặc yêu cầu thiết kế lại quy trình phát hành.

### Name Constraints không thay thế kiểm soát thuộc tính

Name Constraints có thể giới hạn các dạng tên trong chứng chỉ cấp dưới, chẳng hạn miền DNS hoặc namespace tên. Nó không phải cơ chế tổng quát để xác nhận mọi thuộc tính tổ chức hoặc quyền nghiệp vụ.

Một CA bị giới hạn chỉ cấp tên dưới corp.example vẫn có thể cấp chứng chỉ cho nhiều dịch vụ khác nhau trong miền đó. Điều này không chứng minh mỗi dịch vụ có cùng quyền hoặc cùng chủ sở hữu. Phạm vi tên là một ràng buộc của đường dẫn chứng nhận, không phải mô hình phân quyền đầy đủ.

## 5. Không biến dữ liệu do chứng chỉ mang theo thành quyền tự cấp

Một lỗi thiết kế phổ biến là đọc một thuộc tính trong chứng chỉ rồi cấp quyền trực tiếp mà không kiểm tra nguồn gốc và ngữ cảnh.

Ví dụ:

- Nếu OU bằng Administrators, cấp quyền quản trị.
- Nếu CN có từ finance, cho phép truy cập dữ liệu tài chính.
- Nếu custom extension chứa role=approver, cho phép phê duyệt giao dịch.
- Nếu chứng chỉ được ký bởi CA công khai, cho phép truy cập API nội bộ.

Các quy tắc này chỉ an toàn khi chúng được thiết kế như một profile cấp quyền có thẩm quyền, với CA được giới hạn, nguồn thuộc tính được xác minh, vòng đời đồng bộ và quyết định được kiểm soát. Nếu không, thuộc tính có thể bị giả mạo ở bước yêu cầu cấp chứng chỉ hoặc được cấp từ một CA không có thẩm quyền.

### Nguyên tắc least privilege

Ngay cả khi thuộc tính đáng tin, quyền được suy ra phải giới hạn đúng phạm vi:

- Giới hạn tài nguyên và hành động cụ thể.
- Giới hạn môi trường, tenant hoặc đối tác.
- Giới hạn thời gian và điều kiện sử dụng.
- Không cấp quyền cao hơn chỉ vì có một thuộc tính rộng.
- Yêu cầu phê duyệt riêng cho quyền nhạy cảm hoặc đặc quyền.

Một thuộc tính chứng minh chủ thể thuộc nhóm vận hành có thể hỗ trợ xác định chính sách vận hành, nhưng không nên tự động trao toàn bộ quyền quản trị hệ thống.

## 6. Kết hợp chứng chỉ với nguồn danh tính có thẩm quyền

Với các thuộc tính thay đổi thường xuyên như phòng ban, vai trò, trạng thái nhân sự hoặc quyền phê duyệt, nên dùng chứng chỉ để xác thực chủ thể rồi tra cứu trạng thái hiện tại từ nguồn danh tính hoặc hệ thống quản lý quyền có thẩm quyền.

Quy trình tham khảo:

~~~text
Nhận chứng chỉ và bằng chứng kiểm soát khóa
                  |
                  v
Xác minh chữ ký, đường dẫn, thời hạn, thu hồi
                  |
                  v
Kiểm tra CA + profile + mục đích được phép
                  |
                  v
Trích xuất định danh đã được profile cho phép
                  |
                  v
Ánh xạ duy nhất tới principal đã đăng ký
                  |
                  v
Tra cứu thuộc tính và trạng thái hiện tại
                  |
                  v
Đánh giá chính sách theo tài nguyên, hành động,
ngữ cảnh và mức rủi ro
                  |
                  v
Cho phép hoặc từ chối; ghi nhận quyết định
~~~

### Chứng chỉ làm bằng chứng xác thực

Chứng chỉ có thể chứng minh một khóa công khai được liên kết với định danh theo quy trình cấp phát. Trong phiên xác thực, bên trình chứng chỉ còn phải chứng minh kiểm soát khóa riêng. Sau đó, hệ thống ánh xạ định danh tới principal.

### Nguồn danh tính cung cấp thuộc tính hiện hành

Danh mục nhân sự, hệ thống quản lý thiết bị hoặc registry dịch vụ có thể cung cấp thông tin cập nhật hơn về:

- Trạng thái đang hoạt động hoặc đã bị khóa.
- Đơn vị, vai trò hoặc chủ sở hữu hiện tại.
- Mức độ quản lý và tuân thủ của thiết bị.
- Phạm vi dịch vụ và môi trường được phép.
- Các quyền đã được phê duyệt và thời điểm hết hiệu lực.

Nguồn này cũng phải được bảo vệ, có thẩm quyền và có kiểm soát thay đổi. Không nên thay niềm tin mù quáng vào chứng chỉ bằng niềm tin mù quáng vào một cơ sở dữ liệu khác.

### Quyết định theo ngữ cảnh

Một principal có thể được phép thực hiện hành động này nhưng không được phép thực hiện hành động khác. Chính sách nên xét tài nguyên, hành động, môi trường, mức rủi ro, trạng thái thiết bị và thời điểm. Chứng chỉ là một bằng chứng trong quyết định đó, không phải toàn bộ quyết định.

## 7. Khi nào có thể tin thuộc tính nằm trong chứng chỉ?

Một thuộc tính có thể được dùng làm đầu vào phân quyền khi đáp ứng các điều kiện rõ ràng:

1. **Nguồn phát hành được phép:** CA hoặc issuer được phê duyệt cho loại thuộc tính và loại chủ thể đó.
2. **Profile được định nghĩa:** trường, extension hoặc OID có semantics cụ thể, không mơ hồ.
3. **Quy trình xác minh phù hợp:** issuer đã kiểm tra nguồn dữ liệu và quyền yêu cầu thuộc tính theo mức bảo đảm cần thiết.
4. **Phạm vi được giới hạn:** thuộc tính chỉ có hiệu lực trong trust domain, audience, dịch vụ hoặc mục đích đã định.
5. **Thời hạn phù hợp:** vòng đời chứng chỉ và thuộc tính không dài hơn mức chấp nhận được đối với rủi ro thay đổi.
6. **Có cơ chế cập nhật hoặc thu hồi:** thay đổi thuộc tính hoặc quyền có thể được phản ánh kịp thời.
7. **Có quy tắc xử lý xung đột:** nhiều giá trị, giá trị thiếu hoặc nguồn không nhất quán phải có kết quả xác định.
8. **Có kiểm toán:** quyết định ánh xạ và cấp quyền có thể truy vết về chứng chỉ, CA, profile và nguồn dữ liệu.

Nếu thiếu một điều kiện quan trọng, không nên nâng thuộc tính đó thành căn cứ cấp quyền. Có thể chỉ dùng nó để hiển thị hoặc hỗ trợ tra cứu trong khi chờ xác minh từ nguồn có thẩm quyền.

## 8. Thuộc tính tĩnh và nguy cơ lỗi thời

Chứng chỉ thường có thời hạn dài hơn một phiên đăng nhập hoặc một quyết định phân quyền. Trong khoảng thời gian đó, chủ thể có thể:

- Chuyển đơn vị hoặc thay đổi chức danh.
- Rời tổ chức hoặc bị đình chỉ quyền.
- Thay đổi chủ sở hữu thiết bị hoặc dịch vụ.
- Mất quyền truy cập vào một hệ thống.
- Không còn đáp ứng điều kiện tuân thủ.

Nếu vai trò hoặc nhóm được ghi cố định trong chứng chỉ, thuộc tính đó có thể lỗi thời trước khi chứng chỉ hết hạn. Việc chứng chỉ vẫn nằm trong khoảng hiệu lực không chứng minh quyền nghiệp vụ vẫn còn.

### Giảm rủi ro lỗi thời

- Không nhúng quyền dài hạn vào chứng chỉ nếu quyền thay đổi thường xuyên.
- Dùng định danh ổn định trong chứng chỉ và tra cứu quyền hiện tại ở nguồn quản lý.
- Giữ thời hạn chứng chỉ phù hợp với mức độ biến động của thuộc tính.
- Thu hồi hoặc cấp lại chứng chỉ khi thuộc tính trọng yếu thay đổi.
- Có cơ chế khóa principal hoặc phiên độc lập với thu hồi chứng chỉ.
- Giới hạn thời hạn phiên và làm mới quyết định quyền cho thao tác nhạy cảm.

Nếu thuộc tính được nhúng là bắt buộc cho một quyết định, cần xác định rõ khoảng trễ tối đa từ khi thuộc tính thay đổi tới khi hệ thống ngừng tin thuộc tính cũ.

## 9. Xử lý thuộc tính thiếu, mâu thuẫn hoặc không được hỗ trợ

Hệ thống cần hành vi xác định cho các trường hợp bất thường:

| Tình huống | Cách xử lý an toàn |
|---|---|
| Thuộc tính cần thiết không có | Từ chối quyết định cần thuộc tính đó hoặc tra cứu nguồn có thẩm quyền |
| Thuộc tính đến từ CA không được phép | Không sử dụng thuộc tính; từ chối nếu nó là điều kiện bắt buộc |
| OID hoặc extension không được hiểu | Nếu critical, từ chối chứng chỉ; nếu non-critical, không tự suy diễn semantics |
| Nhiều giá trị mâu thuẫn | Từ chối ánh xạ hoặc chuyển sang quy trình xử lý có phê duyệt |
| Thuộc tính không khớp hồ sơ nội bộ | Từ chối hoặc yêu cầu đồng bộ dữ liệu qua quy trình chính thức |
| Principal đã bị khóa | Từ chối dù chứng chỉ còn hạn |
| Chứng chỉ bị thu hồi hoặc hết hạn | Từ chối xác thực theo chính sách |
| Không xác minh được nguồn dữ liệu hiện tại | Không nâng thuộc tính chưa xác minh thành quyền |

Không nên chọn giá trị đầu tiên, giá trị có quyền cao nhất hoặc giá trị dễ dùng nhất khi dữ liệu mâu thuẫn. Không nên bỏ qua lỗi rồi gán quyền mặc định rộng.

### Critical và non-critical

Nếu chứng chỉ chứa extension critical mà bên xác minh không hiểu hoặc không thể xử lý đúng, chứng chỉ phải bị từ chối theo quy tắc X.509. Với extension non-critical không được hiểu, bên xác minh có thể bỏ qua extension trong xác minh đường dẫn chung, nhưng không được tự suy diễn nội dung không biết thành quyền.

Việc một extension là critical chỉ thể hiện yêu cầu xử lý của giao thức. Nó không chứng minh issuer có thẩm quyền nghiệp vụ để cấp mọi giá trị trong extension đó.

## 10. Attribute Certificate và chứng chỉ khóa công khai

Chứng chỉ khóa công khai X.509 chủ yếu liên kết một khóa công khai với chủ thể và các thông tin liên quan. X.509 cũng định nghĩa Attribute Certificate, một loại chứng chỉ riêng dùng để mang các thuộc tính gắn với một chủ thể hoặc holder.

Attribute Certificate có thể phù hợp khi cần tách thuộc tính hoặc vai trò khỏi chứng chỉ khóa công khai. Tuy nhiên, nó vẫn cần:

- Issuer có thẩm quyền cấp thuộc tính.
- Cách liên kết attribute certificate với đúng holder.
- Thời hạn và trạng thái thu hồi được kiểm tra.
- Quy tắc xác minh chữ ký và chính sách áp dụng.
- Quy tắc xử lý thuộc tính trùng, mâu thuẫn hoặc lỗi thời.

Việc dùng Attribute Certificate không làm thuộc tính tự động đáng tin hơn. Nó chỉ cung cấp một cấu trúc chuyên biệt để biểu diễn và quản lý thuộc tính. Bên xác minh vẫn phải đánh giá issuer, profile và phạm vi sử dụng.

Không nên nhầm một extension tùy chỉnh trong chứng chỉ khóa công khai với một Attribute Certificate độc lập. Hai cơ chế có cấu trúc, cách liên kết và quy tắc xác minh khác nhau.

## 11. Ví dụ phân tích rủi ro

### Ví dụ A: OU được dùng làm vai trò quản trị

Một CA cho phép người yêu cầu tự nhập OU. Ứng dụng cấp quyền quản trị khi chứng chỉ có OU là Administrators.

**Vấn đề:** CA chỉ ký giá trị do người yêu cầu cung cấp, không xác minh tư cách quản trị. Chữ ký hợp lệ chỉ bảo vệ nội dung đã được cấp, không chứng minh người đó có quyền quản trị.

**Cách xử lý:** bỏ quy tắc cấp quyền trực tiếp từ OU. Xác minh danh tính, ánh xạ tới principal và tra cứu vai trò từ nguồn phân quyền có thẩm quyền. Nếu OU cần dùng, chỉ chấp nhận từ profile và CA đã được phê duyệt, có quy trình xác minh và cập nhật.

### Ví dụ B: CA công khai cấp chứng chỉ cho tên dịch vụ

Một chứng chỉ máy chủ có DNS SAN hợp lệ do CA công khai phát hành. Dịch vụ nội bộ cho phép mọi chứng chỉ có tên DNS thuộc miền công ty truy cập API quản trị.

**Vấn đề:** CA đã xác minh quyền kiểm soát tên theo chính sách của nó, nhưng điều đó không chứng minh người trình chứng chỉ là dịch vụ nội bộ được phép quản trị.

**Cách xử lý:** giới hạn trust domain cho client authentication, dùng chứng chỉ client hoặc cơ chế danh tính dịch vụ được quản lý, ánh xạ tới principal đã đăng ký và áp dụng quyền riêng.

### Ví dụ C: vai trò trong chứng chỉ đã lỗi thời

Chứng chỉ người dùng có custom extension ghi vai trò approver. Người dùng đã chuyển sang bộ phận khác nhưng chứng chỉ vẫn còn hạn.

**Vấn đề:** thuộc tính tĩnh không phản ánh trạng thái nhân sự hiện tại.

**Cách xử lý:** cập nhật hoặc thu hồi chứng chỉ khi thuộc tính trọng yếu thay đổi; đồng thời tra cứu vai trò hiện tại ở nguồn quản lý quyền trước khi cho phép phê duyệt.

### Ví dụ D: OID chính sách không được biết

Chứng chỉ chứa Policy OID mới nhưng dịch vụ xác minh không có tài liệu hoặc cấu hình ánh xạ OID đó.

**Vấn đề:** dịch vụ không biết mức bảo đảm và ý nghĩa của OID. Tự coi OID mới là mức quyền cao sẽ tạo lỗi tin cậy.

**Cách xử lý:** không gán quyền từ OID chưa được phê duyệt. Cập nhật tài liệu policy, xác nhận CA và profile, sau đó triển khai quy tắc ánh xạ có kiểm soát.

### Ví dụ E: nhiều CA cùng phát hành một thuộc tính

Hai CA được tin cậy cùng có thể phát hành URI SAN giống nhau. Chỉ CA thứ nhất được phép cấp mã định danh cho hệ thống thanh toán.

**Vấn đề:** nếu ứng dụng chỉ kiểm tra URI SAN, chứng chỉ từ CA thứ hai có thể nhận nhầm quyền.

**Cách xử lý:** kết hợp trust domain, loại định danh và giá trị; chỉ chấp nhận nguồn CA được phê duyệt cho profile đó.

## 12. Quy trình thiết kế và rà soát chính sách

Khi một thuộc tính chứng chỉ được đề xuất dùng cho phân quyền, hãy thực hiện các bước sau:

1. **Nêu quyết định cần hỗ trợ:** xác định tài nguyên, hành động và mức rủi ro; không bắt đầu từ trường dữ liệu có sẵn rồi cố gán quyền.
2. **Chọn định danh chủ thể:** xác định thuộc tính nào ánh xạ tới principal ổn định.
3. **Xác định thuộc tính cần thiết:** phân biệt thuộc tính mô tả, thuộc tính xác thực và quyền nghiệp vụ.
4. **Chọn nguồn phát hành:** chỉ định CA, trust domain và profile được phép cấp.
5. **Đánh giá quy trình xác minh:** xác định issuer đã kiểm tra nguồn thuộc tính tới mức nào.
6. **Định nghĩa semantics:** tài liệu hóa OID, SAN type hoặc extension, quy tắc chuẩn hóa và phạm vi.
7. **Xác định vòng đời:** quy định thời hạn, cập nhật, thu hồi, chuyển chủ thể và xử lý dữ liệu cũ.
8. **Thiết kế quyết định fail-safe:** thiếu, mơ hồ, mâu thuẫn hoặc không xác minh được thì không cấp quyền dựa trên thuộc tính đó.
9. **Kết hợp nguồn hiện hành:** tra cứu trạng thái và quyền thay đổi thường xuyên từ danh mục có thẩm quyền.
10. **Kiểm thử và kiểm toán:** thử cả chứng chỉ hợp lệ, sai CA, sai profile, thuộc tính giả, thuộc tính cũ và principal bị khóa.

### Câu hỏi rà soát trước khi tin một thuộc tính

- Ai đã đưa giá trị này vào chứng chỉ?
- CA có xác minh giá trị hay chỉ ký dữ liệu người yêu cầu cung cấp?
- CA đó có được phép phát hành loại thuộc tính này không?
- Profile nào quy định semantics và mức bảo đảm?
- Thuộc tính có thể thay đổi sau khi cấp không?
- Có thể tra cứu trạng thái hiện tại từ nguồn khác không?
- Giá trị có duy nhất trong đúng trust domain không?
- Nếu thuộc tính thiếu hoặc mâu thuẫn, hệ thống làm gì?
- Thuộc tính này chỉ xác định chủ thể hay thực sự có thẩm quyền quyết định quyền?

Nếu không trả lời được các câu hỏi này, chưa nên dùng thuộc tính làm căn cứ cấp quyền nhạy cảm.

## 13. Nhật ký và kiểm toán quyết định

Để điều tra khi cấp quyền nhầm, cần ghi nhận vì sao hệ thống tin một thuộc tính và quyết định quyền nào đã được đưa ra.

Thông tin nên lưu gồm:

- Tham chiếu chứng chỉ, issuer, serial hoặc fingerprint.
- Trust domain, đường dẫn chứng nhận và profile được chấp nhận.
- Thuộc tính được sử dụng, loại trường/OID và nguồn xác minh.
- Principal được ánh xạ.
- Trạng thái và phiên bản dữ liệu danh tính hoặc phân quyền đã tra cứu.
- Tài nguyên, hành động, ngữ cảnh và kết quả quyết định.
- Lý do từ chối hoặc ngoại lệ được áp dụng.
- Thời điểm, phiên bản chính sách và thành phần đưa ra quyết định.

Không ghi khóa riêng, bí mật phiên hoặc dữ liệu nhạy cảm không cần thiết. Nhật ký và bảng ánh xạ phải được bảo vệ khỏi sửa đổi trái phép. Các thay đổi trust domain, profile và quyền đặc biệt nên có người phê duyệt, lịch sử phiên bản và khả năng khôi phục.

## 14. Những lỗi thường gặp

- **Tin mọi thuộc tính vì chữ ký chứng chỉ hợp lệ:** chữ ký xác nhận nguồn gốc và tính toàn vẹn, không xác nhận CA đã kiểm tra mọi giá trị theo mức cần thiết.
- **Dùng OU hoặc CN làm vai trò:** các trường tên có thể do người yêu cầu cung cấp hoặc đã lỗi thời.
- **Coi EKU là quyền ứng dụng:** EKU giới hạn mục đích chứng chỉ, không trao quyền đọc, ghi hoặc quản trị.
- **Coi Policy OID là access token:** OID chỉ có ý nghĩa khi được định nghĩa và ánh xạ theo chính sách đã phê duyệt.
- **Chấp nhận extension tùy chỉnh không rõ nguồn:** không biết ai cấp, xác minh thế nào và ai có quyền định nghĩa semantics.
- **Tin mọi CA trong trust store như nhau:** CA có thể được tin cậy cho các mục đích khác nhau.
- **Dùng Name Constraints như mô hình phân quyền:** giới hạn tên không xác định vai trò hoặc quyền nghiệp vụ.
- **Không cập nhật thuộc tính tĩnh:** vai trò trong chứng chỉ có thể lỗi thời trước ngày hết hạn.
- **Cho phép fallback khi thuộc tính thiếu:** hệ thống có thể lấy trường yếu hơn để cấp quyền.
- **Chọn giá trị có quyền cao nhất khi mâu thuẫn:** tạo đường nâng quyền từ dữ liệu không nhất quán.
- **Không kiểm tra trạng thái principal:** chứng chỉ còn hạn nhưng tài khoản đã bị khóa vẫn có thể được chấp nhận sai.
- **Bỏ qua quyền ở tầng ứng dụng:** xác thực danh tính thành công không đồng nghĩa mọi hành động đều được phép.

## 15. Bài tập tự kiểm tra

1. Một chứng chỉ có chữ ký hợp lệ và Subject chứa OU là Administrators. Có thể cấp quyền quản trị chỉ từ thuộc tính này không? Hãy liệt kê những bằng chứng cần có trước khi tin OU.
2. Một CA công khai phát hành chứng chỉ với DNS SAN thuộc miền công ty. Vì sao điều này không đủ để xác thực dịch vụ nội bộ có quyền gọi API quản trị?
3. Một chứng chỉ có EKU clientAuth. Giải thích điều EKU này cho biết và những điều nó không quyết định về quyền ứng dụng.
4. Một Policy OID mới xuất hiện trong chứng chỉ nhưng dịch vụ chưa có tài liệu định nghĩa. Hệ thống nên xử lý ra sao?
5. Một custom extension chứa vai trò người phê duyệt nhưng chứng chỉ có thời hạn một năm. Người dùng đổi vai trò sau hai tháng. Đề xuất cách giảm rủi ro thuộc tính lỗi thời.
6. Hai CA cùng phát hành một URI SAN giống nhau nhưng chỉ một CA có thẩm quyền cấp định danh nội bộ. Thiết kế khóa ánh xạ và điều kiện chấp nhận.
7. So sánh việc nhúng vai trò vào chứng chỉ với việc dùng chứng chỉ để xác thực rồi tra cứu vai trò hiện tại từ nguồn quản lý quyền. Nêu ưu điểm và rủi ro của mỗi cách.
8. Thiết kế một quy trình kiểm toán cho quyết định cấp quyền dựa trên chứng chỉ, ghi rõ thông tin cần lưu và cách xử lý khi thuộc tính thiếu, mâu thuẫn hoặc không còn hiện hành.

## Kết luận

Thuộc tính trong chứng chỉ là dữ liệu được issuer ký, nhưng mức tin cậy của chúng phụ thuộc vào thẩm quyền CA, profile và quy trình xác minh đã thực hiện. Subject, OU, SAN, EKU, Policy OID và extension tùy chỉnh có ý nghĩa khác nhau; không trường nào tự động trở thành quyền nghiệp vụ. Hệ thống cần giới hạn CA và profile được phép, xác minh định danh trước, dùng thuộc tính theo đúng semantics và đối chiếu trạng thái hiện tại từ nguồn có thẩm quyền khi cần. Khi thuộc tính thiếu, mơ hồ, lỗi thời hoặc không xác minh được, không cấp quyền dựa trên giá trị đó. Tách xác thực chứng chỉ khỏi phân quyền giúp tránh việc một thuộc tính được ký nhưng không đủ căn cứ trở thành đường nâng quyền.
