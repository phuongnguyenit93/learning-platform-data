# Thẩm tra danh tính và quyền yêu cầu cấp chứng chỉ

Trước khi một CA phát hành chứng chỉ, hệ thống phải xác định chứng chỉ sẽ đại diện cho ai hoặc cho đối tượng nào, người gửi yêu cầu có quyền đăng ký thay mặt chủ thể đó hay không, và các định danh được yêu cầu có bằng chứng phù hợp hay không. Công việc này được gọi là thẩm tra danh tính (identity proofing) và kiểm tra quyền yêu cầu cấp chứng chỉ (enrollment authorization).

Hai câu hỏi này có liên quan nhưng không giống nhau. Một người có thể chứng minh danh tính cá nhân của mình nhưng không có quyền yêu cầu chứng chỉ đại diện cho tổ chức. Một quản trị viên có thể có quyền đăng ký thiết bị trong tổ chức nhưng vẫn phải chứng minh thiết bị cụ thể thuộc phạm vi quản lý. Nếu bỏ qua một trong hai bước, CA có thể phát hành chứng chỉ hợp lệ về mặt chữ ký nhưng gắn sai khóa với sai chủ thể hoặc cấp chứng chỉ cho người không có thẩm quyền.

Bài học trình bày các nguyên tắc thẩm tra và cấp chứng chỉ ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Phân biệt danh tính, quyền đăng ký và quyền sử dụng

Quy trình cấp chứng chỉ cần phân biệt ít nhất ba loại quyết định:

| Quyết định | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Thẩm tra danh tính | Chủ thể thực sự là ai? | Người nộp hồ sơ là nhân viên đã được xác minh; thiết bị có định danh tài sản đã đăng ký |
| Ủy quyền đăng ký | Người hoặc hệ thống gửi yêu cầu có được phép yêu cầu chứng chỉ cho chủ thể và định danh này không? | Quản trị viên thiết bị được phép đăng ký chứng chỉ cho một nhóm thiết bị thuộc đơn vị mình |
| Phân quyền sau xác thực | Chủ thể có chứng chỉ được phép làm gì trong dịch vụ nhận chứng chỉ? | Workload được xác thực nhưng chỉ được gọi một nhóm API nhất định |

Thẩm tra danh tính là cơ sở để gắn một định danh với bằng chứng. Ủy quyền đăng ký kiểm soát ai có thể yêu cầu CA tạo ra sự gắn kết đó. Phân quyền sau xác thực là quyết định của relying party khi chứng chỉ được sử dụng. Không nên coi việc vượt qua bước đăng ký là quyền truy cập vĩnh viễn vào mọi dịch vụ.

## Xác định chính xác chủ thể và định danh cần chứng thực

Trước khi thu thập bằng chứng, chính sách cấp chứng chỉ phải xác định chủ thể (subject) là loại đối tượng nào và định danh nào sẽ được đưa vào chứng chỉ. Tùy mục đích, chủ thể có thể là:

- **Cá nhân:** người dùng, nhân viên, nhà thầu hoặc người đại diện.
- **Tổ chức:** pháp nhân, đơn vị, bộ phận hoặc một vai trò đại diện của tổ chức.
- **Tên miền hoặc dịch vụ:** một tên DNS, địa chỉ dịch vụ hoặc định danh dịch vụ.
- **Thiết bị:** máy tính, thiết bị mạng, thiết bị công nghiệp hoặc thiết bị chuyên dụng.
- **Workload:** một dịch vụ, tiến trình, thành phần hệ thống hoặc danh tính máy trong môi trường hạ tầng.

Một chủ thể có thể có nhiều định danh, nhưng không phải mọi định danh đều được tự động chấp nhận. Chính sách cần quy định nguồn dữ liệu chuẩn, cách chuẩn hóa, phạm vi duy nhất và quan hệ giữa các định danh. Ví dụ, tên hiển thị của một cá nhân có thể thay đổi hoặc trùng nhau; một tên DNS có thể có nhiều bí danh; tên thiết bị có thể được tái sử dụng sau khi thiết bị cũ ngừng hoạt động.

Định danh được ghi vào chứng chỉ phải phản ánh mục đích sử dụng. Với xác thực máy chủ, relying party thường kiểm tra tên DNS hoặc địa chỉ IP trong SAN. Với xác thực máy khách hoặc workload, tổ chức có thể dùng URI hoặc một định danh SAN theo quy ước đã công bố. Không nên dùng một trường tên dễ thay đổi làm căn cứ duy nhất cho danh tính và quyền truy cập.

## Thẩm tra danh tính theo loại chủ thể

Không có một loại bằng chứng duy nhất phù hợp cho mọi đối tượng. Mức độ và cách kiểm tra phải dựa trên rủi ro nếu chứng chỉ được cấp sai.

| Chủ thể | Bằng chứng có thể cần | Điểm cần xác minh |
|---|---|---|
| Cá nhân | Giấy tờ định danh, hồ sơ nhân sự hoặc nguồn định danh có thẩm quyền | Tài liệu thuộc đúng người, còn hiệu lực và được kiểm tra qua nguồn đáng tin cậy |
| Tổ chức | Hồ sơ pháp lý, dữ liệu đăng ký tổ chức, bằng chứng đại diện | Tổ chức tồn tại, tên pháp lý chính xác và người đại diện có thẩm quyền |
| Tên miền | Thử thách chứng minh quyền kiểm soát tên miền hoặc quy trình xác minh tương đương | Người yêu cầu kiểm soát đúng tên miền và phạm vi tên được yêu cầu |
| Thiết bị | Hồ sơ tài sản, mã đăng ký, chứng thực thiết bị hoặc quy trình bàn giao | Thiết bị thuộc tổ chức, trạng thái quản lý hợp lệ và không bị thay thế |
| Workload/dịch vụ | Hồ sơ triển khai, danh mục dịch vụ, quan hệ sở hữu và bằng chứng từ môi trường quản lý | Workload tồn tại, thuộc đúng môi trường và người yêu cầu có quyền đại diện |

Một bằng chứng chỉ có giá trị khi nguồn phát hành, phạm vi và thời điểm được xác minh. Tệp do người yêu cầu tự tải lên không tự chứng minh nội dung trong tệp là đúng. Khi có thể, RA nên kiểm tra trực tiếp với nguồn có thẩm quyền hoặc dùng một thử thách chứng minh quyền kiểm soát mà bên thứ ba khó giả mạo.

### Thẩm tra cá nhân và tổ chức

Với cá nhân, quy trình có thể kiểm tra danh tính qua nguồn đáng tin cậy, đối chiếu thông tin trên hồ sơ với thông tin đăng ký và xác minh người gửi có quyền thực hiện giao dịch. Với chứng chỉ đại diện tổ chức, cần xác minh thêm tổ chức được nêu có tồn tại và người yêu cầu có quyền đại diện hoặc được ủy quyền cho mục đích đó.

Không nên suy ra quyền đại diện chỉ từ địa chỉ email, chức danh tự khai hoặc việc người yêu cầu có thể truy cập một hệ thống nội bộ. Những yếu tố này có thể là tín hiệu bổ trợ nhưng cần được đối chiếu với nguồn thẩm quyền phù hợp. Khi quyền đại diện có giới hạn theo thời gian, bộ phận hoặc hành động, phạm vi đó phải được áp dụng vào quyết định cấp chứng chỉ.

### Xác minh quyền kiểm soát tên miền

Chứng chỉ máy chủ thường cần chứng minh người yêu cầu có quyền kiểm soát tên DNS được đưa vào SAN. Một quy trình có thể phát hành một giá trị thử thách duy nhất và yêu cầu người đăng ký đặt giá trị đó tại vị trí mà chỉ người kiểm soát tên miền hoặc hạ tầng tương ứng mới có thể thay đổi, chẳng hạn bản ghi DNS hoặc một tài nguyên được chỉ định.

Quy trình cần bảo đảm thử thách:

- Gắn với đúng tên miền và loại chứng chỉ đang yêu cầu.
- Có giá trị khó đoán, thời hạn giới hạn và chỉ được chấp nhận một lần.
- Được kiểm tra từ một góc nhìn độc lập phù hợp, tránh chỉ tin kết quả do người yêu cầu tự khai.
- Không cho phép bằng chứng của một tên miền hoặc một lần đăng ký được dùng để chứng minh quyền với tên miền khác.
- Được làm mới khi hết hạn hoặc khi nội dung yêu cầu thay đổi.

Quyền kiểm soát một tên miền cha không phải lúc nào cũng có nghĩa người yêu cầu được cấp chứng chỉ cho mọi tên con theo mọi chính sách. Cần quy định rõ phạm vi tên được phép, bao gồm cách xử lý wildcard và các giới hạn định danh. Việc kiểm soát một máy chủ web hoặc một tài khoản email đơn lẻ cũng không nhất thiết chứng minh quyền kiểm soát toàn bộ tên miền.

### Đăng ký thiết bị và workload

Với thiết bị và workload, danh tính thường gắn với một quy trình quản lý vòng đời: tạo mới, đưa vào sử dụng, chuyển chủ sở hữu, thay thế, ngừng hoạt động và xóa khỏi hệ thống. Mã tài sản hoặc tên máy có thể được tái sử dụng; do đó, cần gắn định danh với hồ sơ quản lý có trạng thái và thời điểm.

Một thiết bị có thể chứng minh quyền sở hữu khóa thông qua một khóa được tạo trong phần cứng được bảo vệ hoặc một cơ chế chứng thực được tổ chức chấp nhận. Tuy nhiên, bằng chứng khóa được tạo trong phần cứng chỉ nói về khóa hoặc môi trường tạo khóa theo phạm vi của cơ chế chứng thực; nó không tự chứng minh thiết bị đang thuộc quyền quản lý của tổ chức. RA vẫn cần đối chiếu với quy trình đăng ký và chính sách quản lý thiết bị.

Với workload tạm thời hoặc tự động mở rộng, quy trình phải xác định rõ nguồn thẩm quyền tạo workload, định danh được phép phát hành và cách thu hồi khi workload bị xóa. Nếu một danh tính dịch vụ được chia sẻ cho nhiều workload, cần đánh giá nguy cơ một thành phần bị xâm phạm có thể giả làm toàn bộ nhóm.

## Kiểm tra quyền của người gửi yêu cầu

Người gửi yêu cầu (requester) không nhất thiết là chủ thể được ghi trong chứng chỉ. Một quản trị viên có thể đăng ký thiết bị thay cho tổ chức; một hệ thống tự động có thể gửi yêu cầu cho workload; một người đại diện có thể yêu cầu chứng chỉ cho tổ chức. Vì vậy, quy trình phải xác minh cả danh tính requester lẫn thẩm quyền của requester đối với chủ thể và các định danh cụ thể.

Chính sách ủy quyền nên xác định:

1. Ai được phép gửi yêu cầu: cá nhân, nhóm vận hành, hệ thống tự động hoặc tổ chức đối tác.
2. Ai được phép phê duyệt: người quản lý, chủ sở hữu tài nguyên, RA hoặc quy trình độc lập.
3. Chủ thể nào requester được đại diện: cá nhân, tổ chức, miền tên, thiết bị hoặc workload.
4. Loại chứng chỉ và mục đích nào được yêu cầu: máy chủ, máy khách, ký tài liệu hoặc mục đích khác.
5. Định danh và thuộc tính nào được phép yêu cầu: SAN, Subject, thời hạn, thuật toán hoặc các ràng buộc liên quan.
6. Quyền ủy quyền có thời hạn, có thể bị thu hồi và được ghi nhận như thế nào.

Quyền gửi một yêu cầu không đồng nghĩa quyền tự phê duyệt yêu cầu đó. Với chứng chỉ có mức ảnh hưởng cao, có thể cần nguyên tắc nhiều người phê duyệt hoặc phân tách người tạo yêu cầu khỏi người phê duyệt. Hệ thống cũng cần ngăn requester thay đổi nội dung quan trọng sau khi đã được phê duyệt.

## Vai trò của CSR và bằng chứng sở hữu khóa

Yêu cầu ký chứng chỉ (Certificate Signing Request, CSR) thường chứa khóa công khai và các thuộc tính mà requester đề nghị đưa vào chứng chỉ. CSR theo định dạng phổ biến có chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai trong yêu cầu. Việc xác minh chữ ký CSR giúp chứng minh người tạo yêu cầu có khả năng sử dụng khóa riêng tại thời điểm tạo yêu cầu.

Tuy nhiên, chữ ký CSR không xác minh danh tính thực của chủ thể và không chứng minh requester có quyền yêu cầu mọi tên hoặc thuộc tính được ghi trong CSR. Ví dụ, một requester có thể tạo khóa của chính mình và ký một CSR đề nghị cấp chứng chỉ cho tên miền của một tổ chức khác. Chữ ký CSR vẫn có thể hợp lệ, nhưng yêu cầu phải bị từ chối nếu không có bằng chứng kiểm soát tên miền và thẩm quyền đăng ký tương ứng.

Quy trình RA/CA cần kiểm tra riêng:

- Chữ ký CSR hợp lệ và gắn với đúng khóa công khai được yêu cầu.
- Thuật toán và độ mạnh khóa đáp ứng chính sách.
- Các thuộc tính trong CSR thuộc phạm vi requester được phép yêu cầu.
- Subject và SAN được đối chiếu với bằng chứng danh tính và quyền kiểm soát.
- Key Usage, EKU, thời hạn và loại chứng chỉ phù hợp với mục đích.
- Nội dung cuối cùng được CA ký đúng với nội dung đã phê duyệt.

Không nên mặc nhiên sao chép toàn bộ thuộc tính do requester cung cấp vào chứng chỉ. CA cần áp dụng mẫu và chính sách phát hành để chỉ đưa vào các thuộc tính được phép, tránh việc requester tự gán vai trò, tên dịch vụ hoặc quyền đặc biệt.

## Gắn bằng chứng với nội dung chứng chỉ được phát hành

Một rủi ro quan trọng là bằng chứng được thu thập cho một nội dung nhưng CA lại ký một nội dung khác. Ví dụ, RA phê duyệt tên `service-a.example`, nhưng yêu cầu bị sửa thành `admin.example` trước khi CA phát hành. Nếu quy trình chỉ ghi nhận trạng thái “đã phê duyệt” mà không ràng buộc phê duyệt với toàn bộ nội dung yêu cầu, thay đổi có thể không bị phát hiện.

Để bảo vệ tính liên kết giữa thẩm tra và phát hành:

- Ghi nhận phiên bản hoặc dấu vết mật mã của nội dung yêu cầu đã được phê duyệt.
- Ràng buộc phê duyệt với khóa công khai, Subject, SAN, mục đích, thời hạn và các thuộc tính nhạy cảm.
- Kiểm tra lại tính toàn vẹn và thẩm quyền trước khi CA ký.
- Từ chối hoặc yêu cầu phê duyệt lại nếu nội dung thay đổi sau khi xác minh.
- Lưu chứng cứ về người phê duyệt, thời điểm, nguồn xác minh và kết quả.

CA chịu trách nhiệm cuối cùng về nội dung chứng chỉ do khóa CA ký. Việc RA đã phê duyệt không loại bỏ trách nhiệm kiểm tra chính sách phát hành ở phía CA.

## Quy trình cấp chứng chỉ từ yêu cầu đến phát hành

Một luồng cấp chứng chỉ có thể được tổ chức theo các bước sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu và định danh mục tiêu] --> B[Xác thực requester]
    B --> C[Kiểm tra quyền đại diện và phạm vi yêu cầu]
    C --> D[Thẩm tra danh tính chủ thể và quyền kiểm soát định danh]
    D --> E[Kiểm tra CSR, khóa công khai và thuộc tính]
    E --> F[Phê duyệt nội dung yêu cầu]
    F --> G[CA kiểm tra lại chính sách và tính toàn vẹn]
    G --> H[Ký và phát hành chứng chỉ]
    H --> I[Phân phối, công bố và lưu vết]
    I --> J[Theo dõi, gia hạn hoặc thu hồi]
```

Các bước có thể được tự động hóa hoặc kết hợp theo mức rủi ro, nhưng không nên bỏ mất các quyết định cốt lõi. Với yêu cầu rủi ro thấp, một số kiểm tra có thể được thực hiện tự động bằng nguồn dữ liệu có thẩm quyền. Với chứng chỉ có quyền đại diện rộng hoặc tác động lớn, có thể cần phê duyệt bổ sung, xác minh độc lập hoặc kiểm tra thủ công.

### Ví dụ: yêu cầu chứng chỉ cho một dịch vụ

Một nhóm vận hành yêu cầu chứng chỉ máy chủ cho `payments.example`. Quy trình hợp lý cần xác định:

1. Requester đăng nhập bằng một danh tính đã được xác thực và thuộc nhóm được phép yêu cầu chứng chỉ dịch vụ.
2. Hệ thống xác nhận nhóm đó chịu trách nhiệm với dịch vụ thanh toán và được phép yêu cầu đúng tên `payments.example`.
3. Bằng chứng kiểm soát tên miền được thực hiện theo thử thách mới, gắn với đúng tên và yêu cầu hiện tại.
4. CSR có chữ ký hợp lệ; khóa công khai, thuật toán và các thuộc tính đáp ứng chính sách.
5. RA phê duyệt nội dung cụ thể gồm định danh, mục đích, thời hạn và khóa công khai.
6. CA xác minh phê duyệt và ký đúng nội dung được duyệt.
7. Chứng chỉ được phân phối đến chủ thể và công bố theo chính sách; nhật ký ghi lại nguồn yêu cầu và kết quả.

Nếu requester chỉ kiểm soát một máy chủ có thể truy cập qua Internet nhưng không chứng minh được quyền kiểm soát tên miền, hoặc nhóm vận hành không được ủy quyền cho dịch vụ thanh toán, yêu cầu phải bị từ chối dù CSR có chữ ký hợp lệ.

## Chính sách cấp chứng chỉ và mức bảo đảm

Chính sách cấp chứng chỉ (certificate issuance policy) cần mô tả loại chủ thể được chấp nhận, loại bằng chứng, phương pháp xác minh, quyền requester, mục đích chứng chỉ và điều kiện phê duyệt. Mức bảo đảm của quy trình phải tương xứng với hậu quả khi cấp sai.

Các yếu tố cần xác định gồm:

- Loại chủ thể và nguồn dữ liệu chuẩn cho từng loại.
- Mức xác minh cần thiết, bao gồm xác minh trực tiếp, đối chiếu nguồn độc lập hoặc chứng thực thiết bị.
- Điều kiện requester được đại diện cho chủ thể và giới hạn quyền của requester.
- Các định danh có thể đưa vào Subject và SAN; quy tắc wildcard, bí danh và tên con.
- Thuật toán, độ mạnh khóa, Key Usage, EKU và thời hạn được phép.
- Số bước phê duyệt, yêu cầu phân tách nhiệm vụ và trường hợp cần xác minh tăng cường.
- Bằng chứng và nhật ký cần lưu, thời hạn lưu giữ và quyền truy cập hồ sơ.
- Điều kiện từ chối, khiếu nại, sửa sai, gia hạn, thay thế và thu hồi.

Không nên dùng cùng một quy trình nhẹ cho mọi loại chứng chỉ. Chứng chỉ cho một dịch vụ thử nghiệm có phạm vi hẹp có thể có quy trình khác với chứng chỉ đại diện cho CA, hệ thống quản trị hoặc một dịch vụ có quyền truy cập dữ liệu nhạy cảm. Mức bảo đảm cần được mô tả rõ để relying party biết họ đang dựa vào loại bằng chứng nào.

## Gia hạn, thay đổi và thu hồi

Thẩm tra không phải lúc nào cũng kết thúc ở lần cấp đầu tiên. Danh tính, quyền đại diện và quyền kiểm soát tài nguyên có thể thay đổi theo thời gian. Khi gia hạn hoặc cấp lại, hệ thống cần xác định bằng chứng nào vẫn còn hiệu lực và bằng chứng nào phải kiểm tra lại.

| Sự kiện | Kiểm tra cần cân nhắc |
|---|---|
| Gia hạn chứng chỉ | Danh tính và quyền requester còn hiệu lực không; khóa mới có được yêu cầu; định danh và mục đích có thay đổi không |
| Thay đổi SAN hoặc Subject | Thẩm tra lại quyền kiểm soát và quyền yêu cầu cho mọi định danh mới; phê duyệt lại nội dung |
| Đổi chủ sở hữu thiết bị hoặc dịch vụ | Thu hồi hoặc thay thế chứng chỉ cũ; xác minh chủ sở hữu mới và quyền quản lý |
| Nhân viên nghỉ việc hoặc đổi vai trò | Thu hồi quyền requester và đánh giá chứng chỉ được cấp thông qua quyền đại diện đó |
| Workload bị xóa hoặc thay thế | Ngừng sử dụng danh tính cũ, thu hồi khi cần và đăng ký định danh mới theo chính sách |
| Phát hiện gian lận hoặc bằng chứng sai | Đình chỉ/thu hồi chứng chỉ liên quan, bảo toàn nhật ký và điều tra phạm vi ảnh hưởng |

Một chứng chỉ còn trong thời hạn không nhất thiết còn phù hợp với trạng thái hiện tại của chủ thể. Nếu quyền kiểm soát tên miền chuyển sang tổ chức khác, người quản lý cũ không nên tiếp tục dùng chứng chỉ chỉ vì nó chưa hết hạn. Chính sách cần xác định sự kiện nào kích hoạt thu hồi và cách thông báo đến relying party.

## Bảo vệ dữ liệu và hồ sơ thẩm tra

Hồ sơ thẩm tra có thể chứa dữ liệu cá nhân, tài liệu pháp lý, thông tin thiết bị hoặc bằng chứng kiểm soát tài nguyên. Cần thu thập đúng mức cần thiết, giới hạn quyền truy cập và bảo vệ dữ liệu trong quá trình truyền, lưu trữ và xóa bỏ.

Nhật ký phục vụ kiểm toán nên ghi nhận các thông tin cần thiết như:

- Mã yêu cầu và loại chứng chỉ.
- Danh tính requester, chủ thể dự kiến và người phê duyệt.
- Các định danh được yêu cầu và mục đích sử dụng.
- Loại bằng chứng, nguồn xác minh, thời điểm và kết quả.
- Dấu vết của nội dung đã phê duyệt và nội dung chứng chỉ đã phát hành.
- Quyết định chấp nhận, từ chối, yêu cầu bổ sung hoặc thu hồi cùng lý do.

Không nên ghi bí mật xác thực, khóa riêng hoặc dữ liệu nhạy cảm không cần thiết vào nhật ký. Bằng chứng có thể được lưu dưới dạng tham chiếu, kết quả xác minh hoặc dấu vết kiểm tra thay vì sao chép toàn bộ tài liệu nhạy cảm. Thời hạn lưu giữ phải đáp ứng yêu cầu kiểm toán và nghĩa vụ bảo vệ dữ liệu áp dụng.

## Các lỗi thẩm tra và cấp chứng chỉ thường gặp

| Lỗi | Hậu quả | Biện pháp kiểm soát |
|---|---|---|
| Chỉ xác minh requester, không xác minh chủ thể | Người gửi hợp lệ có thể yêu cầu chứng chỉ cho đối tượng không thuộc quyền quản lý | Xác minh riêng requester, chủ thể và mối quan hệ đại diện |
| Chỉ xác minh chủ thể, không kiểm tra requester | Người không có thẩm quyền có thể đăng ký chứng chỉ thay chủ thể | Kiểm tra vai trò, phạm vi và thời hạn ủy quyền |
| Coi chữ ký CSR là bằng chứng danh tính | Người giữ một khóa bất kỳ có thể yêu cầu tên của người khác | Tách proof of possession khỏi identity proofing và authorization |
| Tin thuộc tính CSR mà không lọc | Requester có thể tự gán tên hoặc mục đích vượt quyền | Áp dụng mẫu phát hành và danh sách thuộc tính được phép |
| Phê duyệt trạng thái thay vì nội dung | Yêu cầu có thể bị sửa sau khi RA duyệt | Ràng buộc phê duyệt với toàn bộ thuộc tính quan trọng |
| Dùng bằng chứng đã hết hạn hoặc tái sử dụng | Quyền cũ có thể bị dùng để cấp chứng chỉ mới | Thử thách mới, thời hạn và kiểm soát dùng một lần |
| Không kiểm tra lại khi gia hạn | Chứng chỉ tiếp tục đại diện cho danh tính hoặc quyền đã thay đổi | Xác định điều kiện tái thẩm tra theo sự kiện và mức rủi ro |
| Lưu hồ sơ quá rộng hoặc không bảo vệ | Lộ dữ liệu cá nhân và bằng chứng đăng ký | Tối thiểu hóa dữ liệu, phân quyền và thời hạn lưu giữ |
| Không có quy trình thu hồi khi quyền thay đổi | Chứng chỉ vẫn được chấp nhận sau khi chủ thể mất quyền | Kết nối quản lý nhân sự/tài sản với quy trình thu hồi và thông báo |

## Tiêu chí kiểm thử và review

Khi review quy trình đăng ký chứng chỉ, cần kiểm tra cả trường hợp hợp lệ và trường hợp phải từ chối:

1. Chủ thể được xác minh đúng và requester có quyền yêu cầu trong phạm vi được giao.
2. Requester đã xác thực nhưng không có quyền đại diện cho chủ thể bị từ chối.
3. Danh tính chủ thể hợp lệ nhưng bằng chứng kiểm soát tên miền hoặc tài nguyên không hợp lệ bị từ chối.
4. CSR có chữ ký hợp lệ nhưng chứa SAN hoặc thuộc tính vượt phạm vi được phép bị từ chối hoặc yêu cầu sửa và phê duyệt lại.
5. Chữ ký CSR sai, khóa không đáp ứng chính sách hoặc mục đích chứng chỉ không phù hợp bị từ chối.
6. Thử thách xác minh đã hết hạn, đã dùng hoặc thuộc yêu cầu khác không được chấp nhận.
7. Nội dung thay đổi sau phê duyệt làm mất hiệu lực phê duyệt cũ.
8. Người phê duyệt không thể tự cấp quyền vượt quá vai trò của mình.
9. Gia hạn sau khi quyền requester, chủ sở hữu hoặc định danh thay đổi phải thực hiện thẩm tra cần thiết.
10. Nhật ký đủ để truy vết ai yêu cầu, ai xác minh, ai phê duyệt và CA đã ký nội dung nào mà không làm lộ bí mật.

Một quy trình tốt phải có khả năng giải thích vì sao một yêu cầu được chấp nhận hoặc từ chối. Kết quả không nên phụ thuộc vào việc người vận hành nhớ một ngoại lệ không được ghi lại. Các trường hợp ngoại lệ cần có chủ sở hữu, lý do, phạm vi, thời hạn và phê duyệt rõ ràng.

## Kết luận

Thẩm tra danh tính xác định chứng chỉ sẽ đại diện cho ai; kiểm tra quyền yêu cầu xác định ai được phép đăng ký chứng chỉ cho chủ thể và định danh cụ thể; còn phân quyền sau xác thực quyết định chứng chỉ được dùng để làm gì. CSR có chữ ký chỉ chứng minh khả năng sử dụng khóa riêng, không tự chứng minh danh tính hay thẩm quyền. Một quy trình cấp chứng chỉ đáng tin cậy phải xác minh bằng chứng theo loại chủ thể, ràng buộc phê duyệt với chính xác nội dung được ký, bảo vệ hồ sơ và đánh giá lại khi quyền hoặc định danh thay đổi. Những nguyên tắc này áp dụng cho cá nhân, tổ chức, tên miền, thiết bị và workload trên mọi nền tảng.
