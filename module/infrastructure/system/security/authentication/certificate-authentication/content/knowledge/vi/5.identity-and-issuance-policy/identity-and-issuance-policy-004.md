# Hồ sơ chứng chỉ theo mục đích sử dụng và phạm vi tin cậy

Một chứng chỉ số không nên được phát hành chỉ vì một chủ thể đã chứng minh được danh tính. Bên cấp phát còn phải xác định chứng chỉ sẽ được dùng để làm gì, danh tính nào được phép xuất hiện trong chứng chỉ, khóa có đặc tính nào được chấp nhận và những bên xác thực nào có thể tin cậy chứng chỉ đó. Các quyết định này được thể hiện trong **hồ sơ chứng chỉ (certificate profile)** và chính sách cấp phát, đồng thời phải được bên xác thực áp dụng khi kiểm tra.

Hồ sơ chứng chỉ là tập hợp quy tắc xác định cấu trúc, trường dữ liệu, phần mở rộng, thuật toán, thời hạn và giới hạn sử dụng của một loại chứng chỉ. Phạm vi tin cậy xác định những danh tính, mục đích, tổ chức và môi trường mà bên xác thực chấp nhận. Hai khái niệm liên quan chặt chẽ nhưng không đồng nhất: hồ sơ định hướng cách cấp chứng chỉ; chính sách tin cậy quyết định liệu chứng chỉ được chấp nhận trong một ngữ cảnh cụ thể hay không.

Bài học trình bày các nguyên tắc PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Các trường và phần mở rộng của chứng chỉ được mô tả ở mức khái niệm để có thể áp dụng cho danh tính máy chủ, người dùng, thiết bị, dịch vụ và các chủ thể khác.

## 1. Hồ sơ chứng chỉ giải quyết vấn đề gì?

Nếu mọi chủ thể đều được cấp chứng chỉ với cùng một tập quyền và thuộc tính, hệ thống khó phân biệt chứng chỉ dành cho xác thực máy chủ với chứng chỉ dành cho xác thực người dùng, ký tài liệu hoặc xác thực thiết bị. Một chứng chỉ có thể chứa khóa hợp lệ và chữ ký CA hợp lệ nhưng vẫn không phù hợp với mục tiêu mà bên xác thực đang cần.

Hồ sơ chứng chỉ giải quyết vấn đề này bằng cách chuẩn hóa yêu cầu cho từng loại chứng chỉ. Hồ sơ trả lời các câu hỏi:

- Chủ thể nào đủ điều kiện được cấp loại chứng chỉ này?
- Danh tính nào phải được xác minh trước khi phát hành?
- Những trường định danh nào được phép xuất hiện và có ý nghĩa gì?
- Khóa công khai và thuật toán nào được chấp nhận?
- Chứng chỉ được phép dùng cho mục đích nào?
- Thời hạn hiệu lực và yêu cầu gia hạn là gì?
- Có giới hạn về CA, namespace hoặc phạm vi phát hành không?
- Những thông tin nào cần được công bố để bên xác thực kiểm tra trạng thái?
- Ai phê duyệt, phát hành, giám sát và thu hồi chứng chỉ?

Hồ sơ tốt giúp các chứng chỉ cùng loại có cấu trúc và ý nghĩa nhất quán. Bên xác thực có thể dựa vào các thuộc tính đã được quy định thay vì tự suy đoán từ tên chủ thể hoặc từ việc chứng chỉ có chữ ký hợp lệ.

### Hồ sơ không phải là một nhãn mô tả

Đặt tên chứng chỉ là “máy chủ”, “người dùng” hay “nội bộ” không tạo ra giới hạn mật mã. Những giới hạn phải được thể hiện trong nội dung chứng chỉ, quy tắc của CA và chính sách bên xác thực. Nếu hồ sơ ghi một mục đích nhưng CA vẫn cấp chứng chỉ với phần mở rộng rộng hơn, hoặc bên xác thực bỏ qua phần mở rộng, tên hồ sơ không ngăn được việc sử dụng sai.

Hồ sơ cần được thực thi ở cả hai phía:

1. **Bên cấp phát:** chỉ phát hành chứng chỉ đáp ứng các điều kiện của hồ sơ sau khi kiểm tra yêu cầu và danh tính.
2. **Bên xác thực:** chỉ chấp nhận chứng chỉ nếu nội dung, chuỗi tin cậy và ngữ cảnh đáp ứng chính sách của bên đó.

## 2. Các thành phần thường được xác định trong hồ sơ

Một hồ sơ chứng chỉ có thể quy định nhiều trường và phần mở rộng. Các thành phần cụ thể phụ thuộc vào loại danh tính, tiêu chuẩn áp dụng và chính sách của tổ chức.

| Thành phần | Vai trò trong hồ sơ | Câu hỏi chính sách |
|---|---|---|
| Chủ thể và định danh | Xác định người, thiết bị, dịch vụ hoặc tổ chức được chứng chỉ đại diện | Danh tính nào đã được xác minh và được phép ghi vào chứng chỉ? |
| Khóa công khai | Liên kết chứng chỉ với khóa mà chủ thể sẽ chứng minh quyền kiểm soát | Loại khóa và độ mạnh nào được chấp nhận? |
| Thuật toán chữ ký | Xác định cơ chế CA dùng để ký chứng chỉ | Thuật toán có đáp ứng chính sách hiện hành không? |
| Subject Alternative Name (SAN) | Chứa tên DNS, địa chỉ IP, URI hoặc định danh khác theo loại chủ thể | Thuộc tính nào là danh tính chính cần kiểm tra? |
| Key Usage (KU) | Giới hạn các thao tác mật mã được phép dùng khóa | Khóa được phép dùng để ký, xác minh hay thực hiện mục đích nào? |
| Extended Key Usage (EKU) | Nêu mục đích sử dụng chứng chỉ ở mức ứng dụng hoặc giao thức | Chứng chỉ dành cho xác thực máy chủ, máy khách hay mục đích khác? |
| Basic Constraints | Phân biệt CA với chứng chỉ chủ thể cuối và có thể giới hạn độ sâu đường dẫn | Chứng chỉ có được phép phát hành chứng chỉ khác không? |
| Name Constraints | Giới hạn namespace tên mà CA trung gian có thể phát hành | CA được phép cấp chứng chỉ cho phạm vi tên nào? |
| Certificate Policies | Tham chiếu chính sách cấp phát hoặc mức bảo đảm áp dụng | Chứng chỉ được cấp theo chính sách nào và bên xác thực có chấp nhận không? |
| Thời hạn và trạng thái | Xác định thời gian hiệu lực và cách kiểm tra thu hồi | Chứng chỉ có thời hạn bao lâu và bị thu hồi được công bố thế nào? |

Không phải hồ sơ nào cũng cần mọi phần mở rộng. Điều quan trọng là mỗi trường được đưa vào phải có ý nghĩa xác định, được CA tạo đúng và được bên xác thực diễn giải theo chính sách.

## 3. Phân biệt Key Usage và Extended Key Usage

Key Usage (KU) và Extended Key Usage (EKU) đều giới hạn mục đích của chứng chỉ nhưng thể hiện các khía cạnh khác nhau.

**Key Usage** mô tả các thao tác mật mã mà khóa được phép thực hiện. Tùy loại khóa và hồ sơ, các giá trị có thể liên quan đến ký số, xác minh chữ ký, mã hóa khóa hoặc bảo vệ dữ liệu. KU cần phù hợp với khả năng và vai trò của khóa; không nên bật mọi giá trị chỉ để chứng chỉ có thể dùng được trong nhiều tình huống.

**Extended Key Usage** mô tả mục đích sử dụng chứng chỉ trong các ngữ cảnh cao hơn, chẳng hạn xác thực máy chủ, xác thực máy khách, ký mã hoặc bảo vệ email. EKU giúp bên xác thực biết chứng chỉ được cấp cho loại hoạt động nào. Một chứng chỉ chỉ được cấp cho mục đích xác thực máy chủ không mặc nhiên phù hợp để xác thực máy khách.

Hai phần mở rộng này cần được xem xét cùng nhau và theo hồ sơ áp dụng. Một chứng chỉ có thể có KU cho phép thao tác ký nhưng EKU lại giới hạn chứng chỉ vào một mục đích khác. Bên xác thực phải kiểm tra toàn bộ yêu cầu, không chỉ tìm một giá trị đơn lẻ rồi chấp nhận.

| Ví dụ loại chứng chỉ | Định hướng KU/EKU | Kiểm tra bổ sung |
|---|---|---|
| Máy chủ | KU và EKU phù hợp với cơ chế xác thực máy chủ được sử dụng | Tên máy chủ trong SAN phải khớp mục tiêu kết nối |
| Máy khách hoặc workload | KU và EKU phù hợp với xác thực phía máy khách | Danh tính client phải thuộc namespace và tài khoản được phép |
| Ký tài liệu | KU phù hợp với thao tác ký; EKU hoặc chính sách nêu rõ mục đích ký | Quy trình xác minh người ký, thời điểm và tính toàn vẹn tài liệu |
| CA trung gian | Basic Constraints xác định vai trò CA; KU cho phép ký chứng chỉ theo chính sách | Ràng buộc phát hành, độ sâu đường dẫn và phạm vi tên |

Không nên dùng một chứng chỉ đa mục đích chỉ vì nó thuận tiện cho việc quản lý khóa. Tách hồ sơ theo mục đích giúp giảm nguy cơ một khóa được chấp nhận trong ngữ cảnh rộng hơn dự kiến.

## 4. Thiết kế định danh và namespace

Hồ sơ phải quy định rõ chứng chỉ đại diện cho ai hoặc cho đối tượng nào. Một tên hiển thị trong chứng chỉ chưa chắc là định danh duy nhất. Nhiều người, thiết bị hoặc dịch vụ có thể có tên gần giống nhau; bí danh có thể thay đổi; và cùng một tên có thể xuất hiện ở các tổ chức hoặc tenant khác nhau.

### Chọn thuộc tính định danh phù hợp

- Với máy chủ, định danh thường là tên DNS hoặc địa chỉ IP được đặt trong SAN.
- Với dịch vụ hoặc workload, định danh có thể là URI hoặc mã định danh thuộc một namespace do tổ chức quản lý.
- Với người dùng, định danh có thể liên kết với hồ sơ nhân sự, tài khoản hoặc thuộc tính đã được xác minh theo chính sách.
- Với thiết bị, định danh cần gắn với hồ sơ đăng ký và trạng thái quản lý của thiết bị.
- Với CA, định danh và phạm vi phát hành cần phân biệt rõ vai trò CA với chủ thể cuối.

Hồ sơ cần nêu nguồn dữ liệu có thẩm quyền để xác minh các thuộc tính này. Không nên cho phép người yêu cầu tự khai một tên tùy ý rồi phát hành chứng chỉ mà không kiểm tra quyền kiểm soát hoặc thẩm quyền đối với tên đó.

### Giới hạn namespace

Namespace là phạm vi tên mà một tổ chức hoặc miền quản trị sở hữu và quản lý. Ví dụ, một CA nội bộ có thể được phép cấp chứng chỉ cho các workload trong `service.internal`, nhưng không được phát hành danh tính trong namespace của một đối tác hoặc tên miền công cộng.

Các giới hạn có thể được thực hiện bằng nhiều lớp:

1. Chính sách đăng ký xác minh chủ thể chỉ yêu cầu tên thuộc namespace được giao.
2. Hồ sơ quy định loại SAN, mẫu tên và các thuộc tính định danh được phép.
3. CA trung gian được giới hạn phạm vi phát hành theo ràng buộc phù hợp.
4. Bên xác thực so khớp danh tính mong đợi và kiểm tra namespace theo chính sách của mình.
5. Quyền truy cập được ánh xạ đến đúng tổ chức, tenant, môi trường và chủ thể.

Một giới hạn ở khâu cấp phát không thay thế kiểm tra ở khâu xác thực. Nếu bên xác thực chỉ kiểm tra chữ ký CA mà không kiểm tra tên hoặc namespace, chứng chỉ có thể được chấp nhận sai mục tiêu.

## 5. Phạm vi tin cậy và quan hệ với hồ sơ chứng chỉ

Phạm vi tin cậy xác định những chứng chỉ nào bên xác thực chấp nhận trong một mục đích cụ thể. Phạm vi này chịu ảnh hưởng bởi trust anchor, đường dẫn chứng chỉ, chính sách CA, danh tính, mục đích sử dụng và ngữ cảnh kết nối.

Hồ sơ chứng chỉ và phạm vi tin cậy liên hệ với nhau như sau:

| Lớp | Trách nhiệm | Ví dụ quyết định |
|---|---|---|
| Hồ sơ cấp phát | Xác định chứng chỉ được tạo ra với thuộc tính và giới hạn nào | Chứng chỉ workload phải có URI trong namespace nội bộ và EKU phù hợp |
| Chính sách CA | Xác định CA được phép cấp loại chứng chỉ nào và cho ai | CA workload chỉ cấp cho các dịch vụ đã đăng ký |
| Trust anchor và đường dẫn | Xác định cơ sở phát hành nào được bên xác thực chấp nhận | Chỉ chấp nhận chuỗi dẫn đến CA nội bộ được phê duyệt |
| Chính sách bên xác thực | Xác định chứng chỉ được chấp nhận trong ngữ cảnh cụ thể | Chấp nhận workload của tenant A khi gọi một dịch vụ thuộc tenant A |
| Chính sách cấp quyền | Xác định hành động danh tính đã xác thực được phép thực hiện | Workload chỉ được đọc một tập tài nguyên cụ thể |

Một CA được tin cậy không có nghĩa mọi chứng chỉ do CA đó phát hành đều được chấp nhận cho mọi mục đích. Tương tự, chứng chỉ có EKU phù hợp không có nghĩa CA phát hành nó nằm trong miền tin cậy. Cần đánh giá đồng thời đường dẫn, profile, danh tính và chính sách bên xác thực.

### Phân tách miền tin cậy

Khi các nhóm danh tính có mức rủi ro hoặc quy trình quản lý khác nhau, có thể tách CA, hồ sơ hoặc chính sách theo miền. Ví dụ:

- CA dành cho máy chủ công khai.
- CA nội bộ dành cho workload và dịch vụ.
- CA dành cho danh tính thiết bị đã đăng ký.
- CA hoặc quy trình ký riêng cho tài liệu và nội dung phát hành.

Phân tách giúp giảm ảnh hưởng khi một CA hoặc quy trình cấp phát bị xâm phạm. Tuy nhiên, việc tách phải có lý do và được quản lý nhất quán; quá nhiều CA hoặc hồ sơ gần giống nhau có thể làm tăng lỗi vận hành và khiến việc luân chuyển, thu hồi khó kiểm soát.

## 6. Ví dụ về các hồ sơ theo mục đích

Các ví dụ sau mô tả hướng thiết kế. Chúng không phải cấu hình có thể áp dụng nguyên trạng cho mọi PKI; tổ chức cần điều chỉnh theo tiêu chuẩn và mô hình rủi ro.

### Hồ sơ xác thực máy chủ

Mục tiêu là giúp bên kết nối xác minh đúng máy chủ mà họ dự định truy cập. Hồ sơ có thể yêu cầu:

- Chủ thể là dịch vụ hoặc máy chủ đã được đăng ký.
- SAN chứa tên DNS hoặc địa chỉ IP cần xác thực theo quy tắc đã định.
- KU và EKU phù hợp với xác thực máy chủ trong giao thức dự kiến.
- Khóa và thuật toán đáp ứng chính sách mật mã.
- Thời hạn đủ ngắn để giới hạn thời gian sử dụng chứng chỉ bị lộ, nhưng phù hợp khả năng gia hạn.
- Có cơ chế công bố và kiểm tra trạng thái thu hồi.

Bên xác thực vẫn phải kiểm tra tên thực tế đang kết nối, chuỗi đến CA được chấp nhận, thời hạn, mục đích và trạng thái. Chứng chỉ máy chủ hợp lệ cho một tên không tự động hợp lệ cho tên khác.

### Hồ sơ xác thực máy khách hoặc workload

Mục tiêu là xác minh dịch vụ, thiết bị hoặc workload đang yêu cầu truy cập. Hồ sơ có thể yêu cầu:

- Chủ thể đã được đăng ký trong hệ thống quản lý danh tính.
- SAN chứa định danh ổn định, chẳng hạn URI thuộc namespace được phép.
- EKU phù hợp với xác thực máy khách.
- Khóa riêng được bảo vệ theo mức rủi ro của workload.
- Thời hạn và quy trình gia hạn gắn với vòng đời workload.
- Thông tin phát hành cho phép ánh xạ đến đúng tenant, môi trường và tài khoản.

Việc xác thực thành công chỉ xác nhận danh tính theo chứng chỉ. Bên nhận còn phải đánh giá workload có quyền gọi API hoặc truy cập tài nguyên đang yêu cầu hay không.

### Hồ sơ chứng chỉ người dùng

Mục tiêu là liên kết khóa với một người dùng đã được xác minh. Hồ sơ cần quy định:

- Quy trình xác minh danh tính trước khi phát hành.
- Thuộc tính định danh được phép ghi và cách xử lý thay đổi thông tin cá nhân.
- Mục đích sử dụng, thời hạn và giới hạn của khóa.
- Cách bảo vệ khóa riêng, kể cả khi thiết bị bị mất hoặc người dùng rời tổ chức.
- Cách thu hồi chứng chỉ khi tài khoản bị khóa hoặc điều kiện cấp phát không còn đúng.

Không nên dùng tên hiển thị hoặc địa chỉ liên hệ đơn lẻ làm cơ sở cấp quyền cao nếu chúng không được xác minh và liên kết với một danh tính duy nhất.

### Hồ sơ chứng chỉ thiết bị

Mục tiêu là xác minh một thiết bị thuộc quyền quản lý của tổ chức hoặc một miền tin cậy cụ thể. Hồ sơ có thể gắn chứng chỉ với mã định danh thiết bị đã đăng ký, yêu cầu khóa được bảo vệ và giới hạn việc sử dụng theo trạng thái quản lý. Khi thiết bị bị mất, thanh lý hoặc không còn đáp ứng chính sách, chứng chỉ và quyền liên quan phải được thu hồi hoặc vô hiệu hóa theo quy trình.

## 7. Hồ sơ dành cho CA và giới hạn phát hành

Hồ sơ của CA trung gian khác với hồ sơ của chứng chỉ chủ thể cuối. CA có quyền ký chứng chỉ khác nên cần được giới hạn chặt chẽ.

Một hồ sơ CA thường phải xác định:

- Vai trò CA và việc được phép phát hành chứng chỉ hay không.
- Phạm vi tên hoặc namespace được phép cấp.
- Loại chứng chỉ và mục đích được phép phát hành.
- Độ sâu đường dẫn CA được phép tạo.
- Khóa, thuật toán và thời hạn của chứng chỉ CA.
- Quy trình bảo vệ khóa ký CA, phê duyệt phát hành và kiểm toán.
- Cách thu hồi hoặc ngừng tin cậy khi CA bị xâm phạm.

Basic Constraints là phần mở rộng quan trọng để thể hiện chứng chỉ có phải CA hay không và có thể đặt giới hạn đường dẫn. Name Constraints có thể giới hạn namespace mà CA trung gian được phép phát hành. Những ràng buộc này cần được hỗ trợ và thực thi bởi các bên xác thực theo tiêu chuẩn liên quan; không nên giả định mọi thành phần xử lý chứng chỉ đều diễn giải mọi ràng buộc giống nhau nếu chưa kiểm tra khả năng tương thích.

CA gốc thường được quản lý với mức bảo vệ và kiểm soát cao hơn CA trung gian vì nó có thể là cơ sở tin cậy cho nhiều nhánh phát hành. CA gốc nên được sử dụng theo chính sách đã xác định, với khóa riêng được bảo vệ nghiêm ngặt và hoạt động phát hành được giới hạn. Việc tách CA gốc khỏi hoạt động cấp chứng chỉ thường giúp giảm mức độ sử dụng trực tiếp khóa gốc.

## 8. Quy trình cấp phát theo hồ sơ

Một quy trình cấp chứng chỉ cần biến hồ sơ thành các bước kiểm tra có thể thực thi và kiểm toán.

```text
Yêu cầu cấp chứng chỉ
        |
        v
Xác định loại chủ thể và mục đích
        |
        v
Chọn hồ sơ chứng chỉ được phê duyệt
        |
        v
Xác minh danh tính và quyền yêu cầu
        |
        v
Kiểm tra khóa, định danh và phạm vi
        |
        v
Phê duyệt theo chính sách
        |
        v
CA phát hành chứng chỉ theo hồ sơ
        |
        v
Kiểm tra chứng chỉ đã phát hành
        |
        v
Phân phối và ghi nhận vòng đời
```

### Các bước cần kiểm soát

1. **Tiếp nhận yêu cầu:** xác định người hoặc hệ thống yêu cầu, danh tính cần cấp và mục đích sử dụng.
2. **Chọn hồ sơ:** chỉ cho phép chọn hồ sơ phù hợp với loại chủ thể và phạm vi quản trị.
3. **Xác minh danh tính:** kiểm tra bằng chứng về quyền kiểm soát tên, quan hệ tổ chức, quyền quản lý thiết bị hoặc quyền sở hữu tài khoản theo chính sách.
4. **Kiểm tra yêu cầu khóa:** xác minh khóa công khai, thuật toán và các thuộc tính đáp ứng hồ sơ.
5. **Kiểm tra định danh:** xác nhận SAN và các thuộc tính khác thuộc namespace được phép, không chứa định danh ngoài phạm vi.
6. **Phê duyệt:** yêu cầu phê duyệt bổ sung đối với chứng chỉ có quyền hoặc phạm vi nhạy cảm.
7. **Phát hành:** CA tạo chứng chỉ đúng các trường, phần mở rộng và thời hạn đã quy định.
8. **Kiểm tra sau phát hành:** xác minh nội dung thực tế khớp hồ sơ và yêu cầu đã phê duyệt.
9. **Phân phối:** chuyển chứng chỉ và thông tin liên quan qua kênh bảo vệ, không làm lộ khóa riêng.
10. **Ghi nhận:** lưu thông tin cần thiết để gia hạn, kiểm toán, giám sát và thu hồi.

Kiểm tra sau phát hành rất quan trọng. Một hồ sơ có thể được định nghĩa đúng nhưng cấu hình CA sai hoặc dữ liệu yêu cầu bị xử lý nhầm. Đối chiếu chứng chỉ thực tế với hồ sơ giúp phát hiện sai lệch trước khi chứng chỉ được sử dụng.

## 9. Vòng đời hồ sơ và chứng chỉ

Hồ sơ chứng chỉ cần được quản lý như một chính sách bảo mật có phiên bản. Khi yêu cầu thay đổi, cần đánh giá ảnh hưởng đến chứng chỉ đã phát hành và các bên đang xác thực chúng.

| Giai đoạn | Hoạt động | Kiểm soát cần có |
|---|---|---|
| Thiết kế | Xác định chủ thể, mục đích, thuộc tính và phạm vi | Mô hình đe dọa, chủ sở hữu và phê duyệt |
| Phát hành phiên bản | Ban hành hồ sơ và quy tắc áp dụng | Phiên bản, ngày hiệu lực, lịch sử thay đổi |
| Cấp chứng chỉ | Xác minh yêu cầu và tạo chứng chỉ theo hồ sơ | Kiểm tra tự động, phê duyệt và nhật ký |
| Giám sát | Theo dõi chứng chỉ, khóa, lỗi xác thực và bất thường | Kiểm kê, cảnh báo và báo cáo |
| Gia hạn hoặc thay khóa | Cấp chứng chỉ mới và chuyển đổi bên sử dụng | Kế hoạch chuyển tiếp, kiểm tra tương thích |
| Thu hồi | Ngừng chấp nhận chứng chỉ không còn đủ điều kiện | CRL, OCSP hoặc cơ chế trạng thái phù hợp |
| Ngừng hồ sơ | Dừng phát hành theo phiên bản cũ | Đánh giá chứng chỉ còn tồn tại và thời hạn chuyển đổi |

### Khi hồ sơ thay đổi

Nếu thay đổi chỉ là cách diễn giải hoặc tài liệu hóa, ảnh hưởng có thể nhỏ. Nếu thay đổi làm hẹp hoặc mở rộng mục đích, namespace, thuật toán hay thời hạn, cần xác định chứng chỉ hiện tại có còn phù hợp hay phải cấp lại. Không nên âm thầm thay đổi ý nghĩa của một hồ sơ trong khi chứng chỉ cũ vẫn đang được chấp nhận.

Một quá trình chuyển đổi có thể gồm:

1. Ban hành phiên bản hồ sơ mới và xác định ngày bắt đầu.
2. Xác định chứng chỉ cũ nào không đáp ứng quy tắc mới.
3. Cấp chứng chỉ mới cho các chủ thể đủ điều kiện.
4. Cập nhật bên xác thực để hiểu đúng hồ sơ mới.
5. Theo dõi các chứng chỉ cũ còn hoạt động.
6. Thu hồi hoặc ngừng chấp nhận chứng chỉ cũ theo thời hạn chuyển đổi.

### Khi khóa hoặc danh tính thay đổi

Nếu khóa riêng bị lộ, danh tính thay đổi, thiết bị bị mất hoặc workload bị xóa, chứng chỉ có thể không còn phản ánh trạng thái thực tế. Quy trình phải xác định ai có quyền yêu cầu thu hồi, cách xác minh sự kiện và thời gian tối đa để trạng thái mới được áp dụng. Gia hạn chứng chỉ không nên tự động giữ mọi thuộc tính cũ nếu quyền hoặc danh tính đã thay đổi.

## 10. Kiểm tra hồ sơ ở phía xác thực

Bên xác thực cần áp dụng chính sách của mình, kể cả khi chứng chỉ được phát hành bởi CA đáng tin. Các kiểm tra thường gồm:

- Đường dẫn chứng chỉ kết thúc ở trust anchor được phép cho mục đích hiện tại.
- Chữ ký, thời hạn, ràng buộc CA và thuật toán đáp ứng chính sách.
- KU và EKU phù hợp với hoạt động đang thực hiện.
- SAN hoặc thuộc tính định danh khớp với danh tính mong đợi.
- Namespace, tenant, môi trường và phạm vi phát hành được phép.
- Trạng thái thu hồi được xử lý theo chính sách.
- Bằng chứng kiểm soát khóa riêng được xác minh trong phiên hiện tại nếu giao thức yêu cầu.
- Danh tính đã xác thực được ánh xạ sang quyền phù hợp, theo nguyên tắc quyền tối thiểu.

Không phải mọi thông tin về hồ sơ đều được nhúng trong chứng chỉ. Một số điều kiện có thể nằm trong chính sách CA hoặc danh mục nội bộ. Vì vậy, bên xác thực cần biết hồ sơ và chính sách nào đang áp dụng, đồng thời tránh chấp nhận chỉ dựa trên một chuỗi ký hiệu hoặc tên hồ sơ do bên gửi tự khai.

### Certificate Policies và mức bảo đảm

Certificate Policies có thể tham chiếu đến chính sách phát hành hoặc mức bảo đảm mà chứng chỉ được cấp theo. Bên xác thực có thể dùng thông tin này để quyết định chứng chỉ có phù hợp với yêu cầu của tài nguyên hay không. Tuy nhiên, một mã chính sách trong chứng chỉ không tự chứng minh rằng quy trình cấp phát đã được thực hiện đúng. Tổ chức cần duy trì tài liệu chính sách, quy trình đánh giá và kiểm toán để hỗ trợ ý nghĩa của mã đó.

Nếu một tài nguyên yêu cầu mức xác minh danh tính cao, bên xác thực cần kiểm tra rằng hồ sơ và quy trình cấp phát thực sự đáp ứng mức đó. Không nên suy ra mức bảo đảm chỉ từ tên CA, tên chứng chỉ hoặc một trường mô tả.

## 11. Lỗi thiết kế hồ sơ thường gặp

| Lỗi | Hệ quả | Hướng kiểm soát |
|---|---|---|
| Một hồ sơ dùng cho mọi mục đích | Chứng chỉ có thể được sử dụng rộng hơn nhu cầu | Tách hồ sơ theo vai trò và mục đích |
| KU/EKU quá rộng | Chứng chỉ được chấp nhận trong ngữ cảnh ngoài dự kiến | Chỉ cấp các giá trị cần thiết và kiểm tra ở bên xác thực |
| Định danh do người yêu cầu tự khai | Chứng chỉ có thể đại diện cho chủ thể khác | Xác minh quyền đối với tên và namespace |
| Không giới hạn CA trung gian | CA có thể phát hành ngoài phạm vi | Áp dụng Basic Constraints, Name Constraints và chính sách phát hành |
| Tin cậy CA nhưng bỏ qua mục đích | Chứng chỉ đúng chuỗi nhưng sai chức năng vẫn được chấp nhận | Kiểm tra profile và mục đích ở phía xác thực |
| Thời hạn quá dài | Chứng chỉ hoặc khóa bị lộ có thể tiếp tục được dùng lâu | Chọn thời hạn theo rủi ro và khả năng gia hạn |
| Không kiểm tra sau phát hành | Sai lệch giữa hồ sơ và chứng chỉ thực tế không được phát hiện | Đối chiếu tự động và lưu kết quả |
| Không quản lý phiên bản hồ sơ | Các bên hiểu khác nhau về ý nghĩa chứng chỉ | Phiên bản hóa, thông báo thay đổi và kế hoạch chuyển đổi |
| Không có quy trình thu hồi | Danh tính đã mất điều kiện vẫn được chấp nhận | Gắn cấp phát với quy trình vòng đời và trạng thái thu hồi |
| Dùng mã chính sách như bằng chứng duy nhất | Bên xác thực có thể tin một mức bảo đảm không được chứng minh | Kiểm toán quy trình cấp phát và áp dụng chính sách tương ứng |

Một hồ sơ quá rộng thường xuất phát từ mong muốn giảm công sức vận hành. Nhưng khi nhiều loại chủ thể và mục đích dùng chung một chứng chỉ, việc điều tra sự cố, thu hồi quyền và giới hạn ảnh hưởng trở nên khó hơn. Thiết kế hồ sơ cần cân bằng giữa số lượng loại chứng chỉ có thể quản lý và mức độ tách biệt thực sự cần thiết.

## 12. Ví dụ thiết kế một bộ hồ sơ trong tổ chức

Một tổ chức quản lý ba nhóm danh tính: máy chủ cung cấp dịch vụ công khai, workload nội bộ và thiết bị thuộc quyền quản lý. Tổ chức có thể định nghĩa ba hồ sơ riêng:

| Thuộc tính | Máy chủ công khai | Workload nội bộ | Thiết bị quản lý |
|---|---|---|---|
| Chủ thể | Dịch vụ có tên DNS được xác minh | Workload đã đăng ký | Thiết bị có hồ sơ quản lý |
| Định danh | SAN chứa DNS hoặc IP theo chính sách | SAN chứa URI trong namespace nội bộ | Định danh thiết bị ổn định |
| Mục đích | Xác thực máy chủ | Xác thực máy khách hoặc workload | Xác thực thiết bị theo giao thức áp dụng |
| CA phát hành | CA được phép cho tên miền công khai | CA nội bộ giới hạn namespace workload | CA hoặc nhánh phát hành dành cho thiết bị |
| Khóa | Đạt chính sách thuật toán và bảo vệ khóa | Được bảo vệ trong miền vận hành workload | Được bảo vệ theo mức quản lý thiết bị |
| Vòng đời | Gắn với quyền kiểm soát tên và trạng thái dịch vụ | Gắn với vòng đời workload | Gắn với đăng ký, tuân thủ và thanh lý thiết bị |
| Bên xác thực | Dịch vụ hoặc người dùng truy cập máy chủ | Dịch vụ nhận kết nối nội bộ | Hệ thống quản lý hoặc dịch vụ tiếp nhận thiết bị |

Các hồ sơ này không nhất thiết phải dùng ba CA gốc khác nhau. Có thể dùng các CA trung gian được giới hạn khác nhau dưới một cấu trúc PKI phù hợp, miễn là bên xác thực thực thi đúng ràng buộc và chính sách. Nếu hậu quả khi một quy trình cấp phát bị xâm phạm rất lớn, tách CA và khóa ký có thể giúp cô lập rủi ro tốt hơn.

Trước khi đưa vào sử dụng, tổ chức cần kiểm thử cả chứng chỉ hợp lệ và chứng chỉ sai phạm vi: tên không thuộc namespace, EKU không đúng, CA không được phép, chứng chỉ hết hạn, chứng chỉ đã thu hồi và danh tính không còn hoạt động. Một bộ hồ sơ chỉ được xem là có hiệu lực khi cả bên cấp phát lẫn bên xác thực thực thi đúng các điều kiện của nó.

## 13. Bảng kiểm xây dựng và phê duyệt hồ sơ

Khi đề xuất một hồ sơ mới hoặc sửa hồ sơ hiện có, hãy trả lời:

1. Loại chủ thể nào sẽ được cấp chứng chỉ?
2. Danh tính được xác minh từ nguồn nào và ai có thẩm quyền phê duyệt?
3. Thuộc tính định danh nào là bắt buộc, và namespace được phép là gì?
4. Mục đích sử dụng nào được cho phép? KU và EKU phải phản ánh điều đó ra sao?
5. Khóa và thuật toán nào được chấp nhận, và ai kiểm soát khóa riêng?
6. CA nào được phép phát hành? CA trung gian có giới hạn tên hoặc độ sâu nào?
7. Thời hạn, gia hạn và trạng thái thu hồi được quản lý thế nào?
8. Bên xác thực kiểm tra hồ sơ, danh tính và phạm vi tin cậy ra sao?
9. Hồ sơ có phiên bản, chủ sở hữu, người phê duyệt và lịch rà soát không?
10. Nếu hồ sơ hoặc CA bị thay đổi hay xâm phạm, các chứng chỉ hiện hành được xử lý thế nào?

Hồ sơ nên được phê duyệt bởi người chịu trách nhiệm về PKI và chủ sở hữu nghiệp vụ của danh tính hoặc tài nguyên liên quan. Những thay đổi làm mở rộng phạm vi tin cậy cần được đánh giá như thay đổi bảo mật quan trọng, có kiểm soát và có thể kiểm toán.

## 14. Những điều cần ghi nhớ

Hồ sơ chứng chỉ xác định một loại chứng chỉ được tạo ra như thế nào: chủ thể, định danh, khóa, thuật toán, phần mở rộng, thời hạn và giới hạn phát hành. Phạm vi tin cậy xác định bên xác thực chấp nhận những chứng chỉ nào cho mục đích, danh tính và môi trường cụ thể. Hai lớp phải phối hợp: CA cấp đúng hồ sơ, còn bên xác thực kiểm tra đường dẫn, mục đích, danh tính và chính sách của mình.

KU và EKU giúp giới hạn cách sử dụng chứng chỉ; SAN và namespace xác định danh tính; Basic Constraints và Name Constraints giới hạn vai trò và phạm vi CA; Certificate Policies tham chiếu chính sách cấp phát. Không trường nào trong số này tự thay thế việc xác minh danh tính, bảo vệ khóa riêng, kiểm tra thu hồi hoặc cấp quyền.

Thiết kế tốt bắt đầu từ mục đích và mô hình đe dọa, áp dụng nguyên tắc quyền tối thiểu, phân tách các miền cần thiết và quản lý hồ sơ trong suốt vòng đời. Khi yêu cầu cấp phát, chứng chỉ thực tế và chính sách xác thực được kiểm tra nhất quán, PKI có thể hỗ trợ quyết định tin cậy rõ ràng và giới hạn danh tính đúng phạm vi.
