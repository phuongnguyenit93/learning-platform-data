# Kiểm tra mục đích sử dụng và chính sách thuật toán

Một chứng chỉ có thể có chữ ký hợp lệ và nằm trong một chuỗi tin cậy nhưng vẫn không phù hợp với kết nối hiện tại. Bên xác minh phải kiểm tra chứng chỉ có được phép dùng cho **mục đích đang thực hiện** hay không, đồng thời các thuật toán và tham số mật mã có đáp ứng chính sách an toàn hay không. Nếu bỏ qua một trong hai nhóm kiểm tra, hệ thống có thể chấp nhận chứng chỉ đúng về nguồn phát hành nhưng sai vai trò hoặc quá yếu về mật mã.

Bài học này tập trung vào cách kiểm tra mục đích sử dụng và chính sách thuật toán trong xác thực bằng chứng chỉ số. Nội dung áp dụng cho người dùng, thiết bị, máy chủ và dịch vụ; độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Phân biệt mục đích chứng chỉ với danh tính và chuỗi tin cậy.
- Đánh giá Key Usage (KU), Extended Key Usage (EKU) và các giới hạn liên quan.
- Kiểm tra thuật toán ký chứng chỉ, thuật toán khóa công khai và tham số khóa.
- Áp dụng chính sách thuật toán theo vai trò, mức rủi ro và giai đoạn chuyển đổi.
- Xử lý chứng chỉ không phù hợp một cách nhất quán, có thể kiểm toán.

## 1. Vì sao phải kiểm tra mục đích và thuật toán?

Quá trình xác minh chứng chỉ không chỉ trả lời “ai đã phát hành chứng chỉ này?” mà còn phải trả lời “chứng chỉ này có được phép dùng trong tình huống hiện tại không?” và “các cơ chế mật mã bảo vệ nó có đủ mạnh không?”.

Hãy xem hai ví dụ:

- Một chứng chỉ có chuỗi CA hợp lệ nhưng chỉ được cấp cho mục đích ký mã. Nếu một dịch vụ dùng nó để xác thực máy chủ TLS, chứng chỉ không phù hợp với mục đích kết nối.
- Một chứng chỉ có EKU đúng cho xác thực máy chủ nhưng được ký bằng thuật toán hoặc khóa đã bị chính sách hiện tại loại bỏ. Chứng chỉ vẫn không được chấp nhận chỉ vì mục đích sử dụng phù hợp.

Do đó, việc xác minh cần kết hợp ít nhất các nhóm kiểm tra sau:

1. **Niềm tin và tính toàn vẹn:** đường dẫn chứng chỉ hợp lệ, chữ ký trên chứng chỉ được xác minh.
2. **Danh tính:** Subject/SAN khớp với chủ thể mà bên xác minh mong đợi.
3. **Mục đích và giới hạn:** KU, EKU, Basic Constraints, Name Constraints và chính sách chứng chỉ cho phép cách sử dụng hiện tại.
4. **Chất lượng mật mã:** thuật toán, tham số và độ dài khóa đáp ứng chính sách áp dụng.
5. **Trạng thái và thời hạn:** chứng chỉ còn hiệu lực và không bị thu hồi theo chính sách.
6. **Bằng chứng kiểm soát khóa:** chủ thể chứng minh được quyền sử dụng khóa riêng tương ứng trong phiên khi giao thức yêu cầu.

Các nhóm kiểm tra bổ sung cho nhau. Không một thuộc tính riêng lẻ nào thay thế toàn bộ quá trình xác minh.

## 2. Xác định mục đích trước khi đánh giá chứng chỉ

Trước khi đọc các phần mở rộng, bên xác minh cần xác định rõ ngữ cảnh: đang xác thực máy chủ, xác thực máy khách, kiểm tra chữ ký phần mềm, bảo vệ email hay xác minh một vai trò khác. Mục đích cần được xác định từ chính sách và giao thức đang sử dụng, không được suy ra chỉ từ tên Subject hoặc nội dung mà bên trình chứng chỉ tự khai.

| Ngữ cảnh | Câu hỏi cần trả lời |
|---|---|
| Xác thực máy chủ | Chứng chỉ có được phép đại diện cho máy chủ và định danh đích có khớp không? |
| Xác thực máy khách | Chứng chỉ có được phép dùng để xác thực người dùng, thiết bị hoặc dịch vụ ở phía gọi không? |
| Ký mã/phần mềm | Chứng chỉ có mục đích ký mã và chính sách phát hành có đáp ứng yêu cầu không? |
| Bảo vệ email | Chứng chỉ có hỗ trợ mục đích ký hoặc mã hóa email tương ứng không? |
| CA phát hành | Chứng chỉ có được phép ký chứng chỉ khác hoặc ký CRL không? |
| Dịch vụ trạng thái | Chứng chỉ có được phép ký phản hồi trạng thái chứng chỉ theo vai trò được giao không? |

Một chủ thể có thể có nhiều vai trò, nhưng không nên cấp một chứng chỉ với mọi mục đích chỉ để tiện sử dụng. Khi các vai trò có rủi ro hoặc vòng đời khác nhau, tách chứng chỉ và khóa theo mục đích giúp giới hạn tác động nếu một khóa bị lộ.

## 3. Key Usage: khóa được phép thực hiện thao tác nào?

Key Usage là phần mở rộng X.509 xác định các thao tác mật mã được phép đối với khóa công khai trong chứng chỉ. Bên xác minh cần kiểm tra KU có tương thích với loại khóa, giao thức và thao tác đang thực hiện không.

Một số bit KU thường gặp:

| Key Usage | Ý nghĩa khái quát |
|---|---|
| `digitalSignature` | Khóa có thể được dùng để tạo chữ ký số |
| `contentCommitment` | Hỗ trợ chữ ký với mục đích cam kết nội dung theo chính sách áp dụng |
| `keyEncipherment` | Dùng khóa để mã hóa một khóa khác trong cơ chế phù hợp |
| `dataEncipherment` | Dùng khóa để mã hóa dữ liệu trực tiếp; ít phổ biến trong nhiều thiết kế hiện đại |
| `keyAgreement` | Dùng khóa trong cơ chế thỏa thuận khóa |
| `keyCertSign` | Dùng khóa để ký chứng chỉ CA |
| `cRLSign` | Dùng khóa để ký danh sách thu hồi chứng chỉ |
| `encipherOnly` / `decipherOnly` | Giới hạn một số cách dùng trong cơ chế thỏa thuận khóa theo quy tắc áp dụng |

Không phải mọi khóa hoặc giao thức đều cần cùng tập KU. Một cơ chế bắt tay hiện đại có thể dùng chữ ký số và thỏa thuận khóa tạm thời, trong khi một cơ chế cũ có thể có yêu cầu khác. Vì vậy, không nên sao chép một bộ KU cố định cho mọi chứng chỉ máy chủ.

### Kiểm tra KU trong ngữ cảnh thực tế

Bên xác minh cần:

- Xác định thao tác mật mã được giao thức yêu cầu.
- Kiểm tra chứng chỉ có KU hay không và các bit nào được đặt.
- Đối chiếu KU với thuật toán và loại khóa.
- Từ chối nếu KU hiện diện nhưng không cho phép thao tác cần thiết.
- Không suy ra quyền ký chứng chỉ chỉ từ việc khóa hỗ trợ chữ ký số thông thường; `keyCertSign` là quyền riêng cho vai trò CA.

Trong X.509, KU là phần mở rộng có thể được đánh dấu critical. Nếu bên xác minh không hiểu một phần mở rộng critical, nó phải xử lý theo quy tắc xác minh và không được bỏ qua giới hạn chưa hiểu.

## 4. Extended Key Usage: chứng chỉ được cấp cho mục đích nào?

Extended Key Usage xác định các mục đích sử dụng mà chứng chỉ được dự kiến hỗ trợ. EKU thường chứa một hoặc nhiều Object Identifier (OID). Một chứng chỉ có thể cho phép một mục đích hoặc một tập mục đích đã được xác định.

Một số EKU phổ biến:

| EKU | Mục đích khái quát |
|---|---|
| `serverAuth` | Xác thực máy chủ |
| `clientAuth` | Xác thực máy khách |
| `codeSigning` | Ký mã hoặc phần mềm |
| `emailProtection` | Bảo vệ email, gồm các mục đích ký hoặc mã hóa phù hợp |
| `timeStamping` | Ký phản hồi đóng dấu thời gian |
| `OCSPSigning` | Ký phản hồi OCSP theo vai trò được cấp |
| `anyExtendedKeyUsage` | OID thể hiện mục đích mở rộng tổng quát theo quy tắc áp dụng; không nên dùng như cách né tránh chính sách |

Danh sách trên không đầy đủ. Một số tổ chức có thể dùng EKU riêng, nhưng ý nghĩa của OID cần được định nghĩa và bên relying party phải biết cách xử lý.

### EKU phải phù hợp với mục đích phiên

Nếu bên xác minh đang xác thực máy chủ, chứng chỉ cần cho phép mục đích xác thực máy chủ theo chính sách. Chứng chỉ chỉ dành cho ký mã không trở thành chứng chỉ máy chủ chỉ vì có chuỗi CA hợp lệ. Tương tự, chứng chỉ `clientAuth` không mặc nhiên phù hợp để xác thực một máy chủ ở đầu kia của kết nối.

Nếu EKU không xuất hiện, cách xử lý phụ thuộc quy tắc PKI và chính sách của bên xác minh. Theo cách diễn giải X.509 phổ biến, không có EKU có thể có nghĩa là chứng chỉ không bị giới hạn mục đích bởi phần mở rộng này. Tuy nhiên, ứng dụng hoặc chính sách nội bộ có thể yêu cầu EKU cụ thể. Bên xác minh phải áp dụng quy tắc đã công bố, không tự ý diễn giải sự vắng mặt là “được phép mọi thứ” hoặc “không được phép gì” trong mọi tình huống.

### Tránh cấp EKU quá rộng

CA không nên cấp `serverAuth`, `clientAuth`, `codeSigning` và các mục đích khác cùng lúc chỉ để một chứng chỉ dùng được ở nhiều nơi. EKU rộng làm tăng số ngữ cảnh mà chứng chỉ có thể được chấp nhận và có thể khiến một khóa bị lộ gây ảnh hưởng lớn hơn.

Nếu một workload thực sự cần nhiều vai trò, hãy đánh giá tách chứng chỉ hoặc tạo profile riêng với lý do và kiểm soát tương ứng. Mục đích phải được phê duyệt trước khi cấp, không được mở rộng chỉ vì bên yêu cầu đưa OID vào CSR.

## 5. KU và EKU phải nhất quán

KU và EKU trả lời hai câu hỏi khác nhau nhưng cần tương thích:

- KU xác định thao tác mật mã mà khóa được phép thực hiện.
- EKU xác định mục đích chứng chỉ được dự kiến dùng.

Ví dụ, một chứng chỉ có EKU `serverAuth` nhưng KU không cho phép thao tác chữ ký cần thiết của giao thức có thể không sử dụng được. Ngược lại, một chứng chỉ có KU `digitalSignature` không có nghĩa nó được phép dùng cho mọi mục đích ký hoặc xác thực.

| Trường hợp | Cách đánh giá |
|---|---|
| EKU phù hợp, KU không phù hợp | Từ chối vì thao tác mật mã cần thiết không được cho phép |
| KU phù hợp, EKU không phù hợp | Từ chối vì mục đích phiên không được chứng chỉ cho phép |
| KU và EKU đều phù hợp | Tiếp tục các kiểm tra danh tính, chuỗi, thuật toán, trạng thái và bằng chứng khóa |
| Không có EKU hoặc KU | Áp dụng đúng quy tắc chuẩn và chính sách đã công bố; không tự suy đoán |
| Chứng chỉ CA thiếu quyền ký CA | Không chấp nhận nó làm CA phát hành |

Các bit KU và EKU cần được đánh giá theo giao thức thực tế, thuật toán khóa và profile chứng chỉ. Một bảng mẫu không thể thay thế việc xác định yêu cầu kỹ thuật của ngữ cảnh sử dụng.

## 6. Basic Constraints, Name Constraints và Certificate Policies

Ngoài KU và EKU, các phần mở rộng khác có thể giới hạn cách chứng chỉ được sử dụng hoặc phạm vi danh tính mà CA được phép phát hành.

### Basic Constraints

Basic Constraints xác định chứng chỉ có đại diện cho CA hay không và có thể chứa giới hạn độ sâu đường dẫn CA. Bên xác minh cần kiểm tra:

- Chứng chỉ CA trung gian có `CA=TRUE` theo yêu cầu không?
- Chứng chỉ đầu cuối có bị gắn thuộc tính CA trái chính sách không?
- Giới hạn đường dẫn (path length) có được tuân thủ không?
- KU có bao gồm `keyCertSign` khi chứng chỉ được dùng để ký chứng chỉ khác không?

Không được chấp nhận một chứng chỉ đầu cuối làm CA chỉ vì chữ ký của nó hợp lệ. Vai trò CA phải được cho phép bởi Basic Constraints, KU và đường dẫn tin cậy.

### Name Constraints

Name Constraints giới hạn các namespace mà một CA trung gian được phép cấp chứng chỉ. Ví dụ, một CA chỉ được cấp chứng chỉ cho các tên thuộc miền hoặc namespace đã xác định. Bên xác minh phải kiểm tra SAN của chứng chỉ chủ thể có nằm trong phạm vi được phép không.

Name Constraints không thay thế việc xác minh quyền kiểm soát định danh khi cấp phát. Nó là một giới hạn bổ sung trên đường dẫn chứng chỉ.

### Certificate Policies

Certificate Policies có thể chỉ ra chính sách hoặc mức bảo đảm gắn với chứng chỉ. Bên xác minh chỉ nên dựa vào OID chính sách khi hiểu ý nghĩa, phạm vi và quy tắc chấp nhận tương ứng. Sự hiện diện của một OID không tự chứng minh rằng mọi quy trình cấp phát đã được thực hiện đúng; cần có cơ chế quản trị và kiểm toán phía CA.

## 7. Chính sách thuật toán mật mã

Chính sách thuật toán xác định thuật toán, tham số và độ mạnh tối thiểu được chấp nhận trong một hệ thống. Chính sách cần xem xét ít nhất hai phần riêng biệt của chứng chỉ:

1. **Thuật toán chữ ký chứng chỉ:** thuật toán CA sử dụng để ký chứng chỉ.
2. **Thuật toán khóa công khai của chủ thể:** loại khóa và tham số được chứng chỉ chứa, chẳng hạn thuật toán, kích thước khóa hoặc đường cong.

Hai phần này có thể dùng thuật toán khác nhau. Một chứng chỉ có thể chứa khóa công khai của một loại nhưng được CA ký bằng thuật toán khác. Bên xác minh cần kiểm tra cả hai theo chính sách.

### Các yếu tố của chính sách

- Thuật toán có được tiêu chuẩn và chính sách hiện hành chấp nhận không?
- Độ dài khóa hoặc tham số có đáp ứng mức bảo mật tối thiểu không?
- Hàm băm dùng trong chữ ký có còn được chấp nhận không?
- Chữ ký có dùng chế độ hoặc tham số an toàn theo quy tắc của thuật toán không?
- Thuật toán có bị hạn chế do lỗ hổng, rủi ro vận hành hoặc yêu cầu tuân thủ không?
- Có yêu cầu tương thích với các bên relying party hoặc giao thức hiện tại không?

Không nên đánh giá thuật toán chỉ bằng tên gọi. Độ an toàn còn phụ thuộc tham số, cách sử dụng, triển khai, khả năng chống tấn công và thời điểm đánh giá.

## 8. Thuật toán chữ ký và khóa công khai trong chứng chỉ

### Thuật toán chữ ký chứng chỉ

Chữ ký của CA bảo vệ nội dung chứng chỉ. Bên xác minh cần kiểm tra thuật toán chữ ký được khai báo có nằm trong danh sách được phép và có đáp ứng chính sách hiện hành không. Những thuật toán hoặc hàm băm đã bị xem là yếu hoặc bị loại bỏ theo chính sách phải bị từ chối, kể cả khi chữ ký có thể được tính toán và kiểm tra về mặt kỹ thuật.

Việc lựa chọn cần chú ý:

- Thuật toán chữ ký và hàm băm kết hợp.
- Tham số chữ ký, chẳng hạn cách mã hóa hoặc padding nếu thuật toán yêu cầu.
- Khả năng xác minh nhất quán giữa các bên.
- Trạng thái hỗ trợ và thời điểm kết thúc chấp nhận thuật toán cũ.

### Thuật toán và tham số khóa chủ thể

Bên xác minh cần đánh giá khóa công khai trong chứng chỉ:

- Loại thuật toán có được chấp nhận cho mục đích hiện tại không?
- Kích thước khóa hoặc tham số có đủ mạnh không?
- Đường cong, nhóm hoặc tham số miền có nằm trong danh sách được phép không?
- Khóa có tương thích với Key Usage và giao thức không?
- Có hạn chế nào đối với khóa dùng cho ký, xác thực hoặc thỏa thuận khóa không?

Một khóa đủ mạnh cho một thao tác không nhất thiết được chấp nhận cho mọi thao tác. Chính sách có thể cho phép một loại khóa trong xác thực nhưng không cho phép dùng nó để ký chứng chỉ hoặc bảo vệ dữ liệu dài hạn.

### Tránh trộn lẫn các lớp thuật toán

Không nên chỉ kiểm tra thuật toán khóa của chủ thể rồi bỏ qua thuật toán CA đã dùng để ký chứng chỉ. Cũng không nên chỉ kiểm tra chữ ký CA mà bỏ qua khóa công khai của chủ thể. Cả hai đều tham gia vào chuỗi bảo đảm mật mã và cần được đánh giá độc lập.

## 9. Thiết kế danh sách thuật toán được phép và bị cấm

Chính sách thuật toán nên được quản lý thành danh sách có kiểm soát, có chủ sở hữu và có lịch rà soát. Có thể phân loại:

- **Được phép:** thuật toán và tham số đáp ứng yêu cầu hiện tại.
- **Được phép có điều kiện:** chỉ dùng trong một số ngữ cảnh, hệ thống hoặc thời hạn chuyển tiếp đã xác định.
- **Không còn cấp mới:** không phát hành chứng chỉ mới với thuật toán đó, nhưng có thể cần kế hoạch xử lý chứng chỉ cũ.
- **Bị cấm:** không chấp nhận cho xác minh hoặc sử dụng theo chính sách.

Danh sách phải quy định rõ thuật toán, tham số, mục đích và ngày hiệu lực. Không nên dùng một danh sách chung mơ hồ như “chỉ dùng thuật toán mạnh”.

### Ví dụ về cách phân loại chính sách

| Nhóm | Quy tắc quản trị | Hành động xác minh |
|---|---|---|
| Thuật toán/khóa đạt yêu cầu | Được liệt kê trong profile hiện hành | Chấp nhận nếu mọi kiểm tra khác đạt |
| Thuật toán còn dùng trong hệ thống cũ | Có thời hạn chuyển đổi và chủ sở hữu rủi ro | Chỉ chấp nhận trong phạm vi ngoại lệ được duyệt |
| Thuật toán không còn cấp mới | Chặn phát hành chứng chỉ mới | Lập kế hoạch thay chứng chỉ hiện hữu |
| Thuật toán bị cấm do rủi ro nghiêm trọng | Không có ngoại lệ thông thường | Từ chối xác minh hoặc sử dụng |

Các quyết định phải dựa trên tiêu chuẩn và hướng dẫn mật mã được tổ chức chấp nhận, không dựa trên sở thích cá nhân hoặc một cấu hình mặc định không được rà soát.

## 10. Xử lý chứng chỉ cũ và chuyển đổi thuật toán

Thay đổi chính sách thuật toán có thể ảnh hưởng đến chứng chỉ đã phát hành và hệ thống chưa thể nâng cấp ngay. Vì vậy, cần có kế hoạch chuyển đổi rõ ràng.

Một kế hoạch hợp lý có thể gồm:

1. Kiểm kê chứng chỉ đang được sử dụng, thuật toán chữ ký, loại khóa, tham số và mục đích.
2. Phân loại theo mức rủi ro, thời hạn còn lại và mức độ quan trọng của dịch vụ.
3. Xác định ngày dừng cấp mới và ngày dừng chấp nhận thuật toán cũ.
4. Tạo khóa và chứng chỉ mới theo profile được chấp nhận.
5. Cập nhật các bên relying party và xác minh khả năng tương thích.
6. Thu hồi hoặc loại bỏ chứng chỉ cũ theo kế hoạch.
7. Theo dõi ngoại lệ và đóng ngoại lệ khi hệ thống đã chuyển đổi.

Không nên để ngoại lệ thuật toán tồn tại vô thời hạn. Mỗi ngoại lệ cần có lý do, phạm vi, chủ sở hữu rủi ro, biện pháp bù đắp, ngày hết hạn và kế hoạch khắc phục.

## 11. Đánh giá theo ngữ cảnh sử dụng

Cùng một chứng chỉ có thể được đánh giá trong nhiều ngữ cảnh khác nhau. Bên xác minh phải biết vai trò đang cần kiểm tra và áp dụng đúng chính sách.

### Ví dụ 1: Chứng chỉ máy chủ

Ứng dụng kết nối đến một máy chủ. Bên xác minh kiểm tra định danh máy chủ, EKU cho mục đích máy chủ, KU phù hợp với thao tác mật mã của giao thức, thuật toán chữ ký CA và khóa công khai chủ thể. Chứng chỉ chỉ dành cho `clientAuth` không phù hợp để xác thực máy chủ nếu chính sách yêu cầu `serverAuth`.

### Ví dụ 2: Chứng chỉ máy khách

Một thiết bị hoặc dịch vụ trình chứng chỉ để xác thực với hệ thống nhận. Bên xác minh cần kiểm tra EKU cho mục đích máy khách, KU phù hợp, định danh chủ thể và chính sách thuật toán. Việc chứng chỉ được CA nội bộ ký không tự cấp quyền truy cập; danh tính sau đó vẫn phải được ánh xạ sang principal và phân quyền.

### Ví dụ 3: Chứng chỉ CA

Một chứng chỉ trung gian được dùng để xác minh chữ ký chứng chỉ khác. Bên xác minh phải kiểm tra Basic Constraints, KU có `keyCertSign`, giới hạn đường dẫn và Name Constraints nếu có. Một chứng chỉ đầu cuối không thể được nâng thành CA chỉ vì có khóa hỗ trợ chữ ký số.

### Ví dụ 4: Chứng chỉ ký mã

Một phần mềm được xác minh bằng chữ ký. Bên xác minh cần kiểm tra mục đích ký mã, chuỗi tin cậy, thuật toán chữ ký, trạng thái chứng chỉ và các chính sách bổ sung. EKU `serverAuth` không thay thế EKU ký mã.

## 12. Xử lý khi kiểm tra không đạt

Kết quả kiểm tra cần rõ ràng và nhất quán. Không nên âm thầm bỏ qua EKU, KU hoặc cảnh báo thuật toán chỉ để kết nối tiếp tục.

Các tình huống thường cần từ chối:

- EKU không cho phép mục đích đang thực hiện.
- KU không cho phép thao tác mật mã mà giao thức yêu cầu.
- Chứng chỉ đầu cuối có thuộc tính CA hoặc chứng chỉ CA thiếu giới hạn cần thiết.
- Thuật toán chữ ký hoặc khóa công khai nằm trong danh sách bị cấm.
- Kích thước khóa hoặc tham số không đạt ngưỡng tối thiểu.
- Phần mở rộng critical không được hiểu hoặc không thể xử lý theo quy tắc.
- Chính sách chứng chỉ bắt buộc không đáp ứng.

Nếu hệ thống cần hỗ trợ tương thích cũ, ngoại lệ phải được phê duyệt và giới hạn. Có thể ghi nhận mã lý do từ chối, chứng chỉ liên quan, chính sách được áp dụng và thời điểm, nhưng không ghi dữ liệu bí mật hoặc khóa riêng vào nhật ký.

### Fail closed và ngoại lệ có kiểm soát

Đối với xác thực bảo vệ tài nguyên nhạy cảm, khi không thể xác định mục đích hoặc thuật toán có được phép hay không, hành vi an toàn thường là từ chối kết nối. Nếu chính sách cho phép ngoại lệ, ngoại lệ phải có thời hạn, phạm vi, người chịu trách nhiệm và biện pháp bù đắp. Không nên biến chế độ tương thích thành cách bỏ qua xác minh mặc định.

## 13. Checklist xác minh mục đích và thuật toán

### Mục đích và phần mở rộng

- [ ] Đã xác định vai trò của chứng chỉ trong phiên hiện tại.
- [ ] EKU cho phép đúng mục đích cần dùng.
- [ ] KU tương thích với thao tác mật mã và loại khóa.
- [ ] Basic Constraints xác định đúng vai trò CA hoặc đầu cuối.
- [ ] Name Constraints và Certificate Policies được kiểm tra khi có áp dụng.
- [ ] Các phần mở rộng critical đều được xử lý theo quy tắc xác minh.

### Chính sách thuật toán

- [ ] Thuật toán chữ ký chứng chỉ được phép.
- [ ] Thuật toán khóa công khai của chủ thể được phép.
- [ ] Kích thước khóa, đường cong, nhóm và tham số đáp ứng ngưỡng.
- [ ] Hàm băm và tham số chữ ký không thuộc nhóm bị cấm.
- [ ] Chính sách thuật toán có phiên bản, chủ sở hữu và ngày hiệu lực.
- [ ] Ngoại lệ có lý do, phạm vi, thời hạn và kế hoạch chuyển đổi.

### Kết quả xác minh

- [ ] Danh tính chứng chỉ khớp với chủ thể mong đợi.
- [ ] Đường dẫn chứng chỉ và trạng thái thu hồi được kiểm tra.
- [ ] Chủ thể chứng minh quyền kiểm soát khóa riêng theo giao thức khi cần.
- [ ] Lỗi kiểm tra dẫn đến quyết định từ chối hoặc ngoại lệ có kiểm soát.
- [ ] Nhật ký lưu lý do và chính sách áp dụng mà không làm lộ bí mật.

## 14. Tình huống tự đánh giá

**Tình huống 1: Chứng chỉ có EKU `codeSigning`, nhưng được trình trong một kết nối cần xác thực máy chủ.** Có thể chấp nhận vì CA tin cậy đã ký không?

Không. Chữ ký CA hợp lệ không thay đổi mục đích chứng chỉ. Bên xác minh phải kiểm tra EKU phù hợp với vai trò máy chủ theo chính sách.

**Tình huống 2: Chứng chỉ có EKU `serverAuth` nhưng KU không cho phép thao tác chữ ký mà giao thức đang yêu cầu.** Có thể bỏ qua KU không?

Không. KU và EKU phải tương thích. Chứng chỉ cần đáp ứng cả mục đích lẫn thao tác mật mã.

**Tình huống 3: Thuật toán chữ ký CA được chấp nhận, nhưng khóa công khai của chủ thể quá yếu theo chính sách hiện hành.** Chứng chỉ có đạt không?

Không. Phải kiểm tra độc lập thuật toán chữ ký chứng chỉ và thuật toán/tham số khóa chủ thể.

**Tình huống 4: Một chứng chỉ trung gian có chữ ký hợp lệ nhưng không được phép ký chứng chỉ khác theo Basic Constraints hoặc KU.** Có thể dùng nó để xây dựng đường dẫn không?

Không. Vai trò CA và quyền ký chứng chỉ phải được xác nhận trong đường dẫn. Chữ ký hợp lệ không tự cấp quyền CA.

**Tình huống 5: Một hệ thống cũ chỉ hỗ trợ thuật toán đã bị loại khỏi chính sách cấp mới.** Có nên giữ ngoại lệ vĩnh viễn để tránh gián đoạn không?

Không. Nếu phải có ngoại lệ tạm thời, cần giới hạn phạm vi, ghi nhận chủ sở hữu rủi ro, biện pháp bù đắp, ngày hết hạn và kế hoạch chuyển đổi.

## 15. Kết luận

Kiểm tra mục đích sử dụng và chính sách thuật toán là phần thiết yếu của xác minh chứng chỉ. KU xác định thao tác mật mã được phép, EKU xác định mục đích chứng chỉ, còn Basic Constraints, Name Constraints và Certificate Policies đặt thêm giới hạn cho vai trò và phạm vi tin cậy. Bên xác minh phải đánh giá các thuộc tính này trong ngữ cảnh kết nối thực tế.

Chính sách thuật toán cần kiểm tra cả chữ ký CA trên chứng chỉ lẫn thuật toán và tham số của khóa công khai chủ thể. Khi kết hợp kiểm tra mục đích, giới hạn, độ mạnh mật mã, danh tính và trạng thái chứng chỉ, hệ thống giảm nguy cơ chấp nhận chứng chỉ sai vai trò hoặc dựa trên thuật toán không còn an toàn. Các ngoại lệ tương thích cần được giới hạn và có kế hoạch loại bỏ rõ ràng.
