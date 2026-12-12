# Tấn công trung gian khi bỏ qua định danh hoặc thêm điểm neo tùy tiện

Trong xác thực bằng chứng chỉ số, TLS có thể tạo một kênh được mã hóa nhưng kênh đó chỉ bảo vệ đúng peer khi bên kết nối xác minh đầy đủ chứng chỉ và danh tính đích. Nếu ứng dụng bỏ qua kiểm tra tên máy chủ, chấp nhận mọi chứng chỉ hoặc tự ý thêm một CA không đáng tin vào kho tin cậy, kẻ trung gian có thể đứng giữa hai bên và thiết lập các kênh mã hóa riêng với mỗi phía. Dữ liệu vẫn được mã hóa trên từng chặng, nhưng người dùng hoặc dịch vụ có thể đang trao đổi với peer giả mạo.

Đây là một dạng tấn công trung gian (man-in-the-middle, MITM) khai thác lỗi thiết lập niềm tin. Rủi ro không chỉ đến từ thuật toán mã hóa yếu. Nguyên nhân thường nằm ở việc hệ thống không xác minh đúng danh tính mong đợi hoặc mở rộng miền tin cậy mà không kiểm soát. Bài học tập trung vào cách nhận diện, đánh giá và phòng vệ trước các lỗi này trong PKI nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. TLS cần xác minh cả chuỗi tin cậy và danh tính đích

Khi một client kết nối tới một dịch vụ bằng TLS, việc kiểm tra chứng chỉ thường phải trả lời ít nhất hai câu hỏi riêng:

1. **Chứng chỉ có được phát hành qua một đường dẫn tin cậy không?** Client xác minh chữ ký, chuỗi chứng chỉ, điều kiện CA, thời hạn, trạng thái thu hồi và chính sách áp dụng tới một trust anchor đã được cấu hình.
2. **Chứng chỉ có đại diện đúng peer mà client định kết nối không?** Client so khớp danh tính trong chứng chỉ với danh tính đích dự kiến, chẳng hạn tên DNS hoặc địa chỉ IP theo quy tắc của giao thức.

Hai điều kiện này bổ sung cho nhau. Một chứng chỉ có thể được ký bởi CA đáng tin cậy nhưng được cấp cho một tên miền khác. Ngược lại, một chứng chỉ có thể chứa đúng tên miền nhưng được ký bởi CA mà client không tin cậy. Cả hai trường hợp đều phải bị từ chối nếu không đáp ứng chính sách.

Ví dụ, client muốn kết nối `payments.example`. Server trình bày chứng chỉ có chuỗi hợp lệ tới CA gốc đã tin cậy, nhưng SAN chỉ chứa `reports.example`. Chuỗi tin cậy hợp lệ không làm chứng chỉ trở thành danh tính của `payments.example`. Nếu client bỏ qua bước so khớp tên, client có thể chấp nhận một peer không phải dịch vụ dự kiến.

## 2. Tấn công trung gian khi bỏ qua kiểm tra danh tính

Trong tình huống bình thường, client xác minh chứng chỉ của server, kiểm tra tên đích và thiết lập khóa phiên với đúng server. Nếu một thành phần trung gian kiểm soát được đường truyền, nó có thể cố gắng làm client tin rằng thành phần đó chính là server đích.

Khi kiểm tra danh tính bị tắt hoặc cấu hình sai, client có thể chấp nhận chứng chỉ không liên quan tới tên đích. Kẻ trung gian khi đó có thể:

- Thiết lập một kết nối TLS riêng với client bằng chứng chỉ mà client chấp nhận sai.
- Thiết lập một kết nối TLS khác tới server thật.
- Chuyển tiếp, quan sát hoặc thay đổi dữ liệu ở giữa hai kết nối theo khả năng kiểm soát của mình.
- Trả nội dung giả hoặc sửa yêu cầu trước khi chuyển tiếp tới server thật.

Mỗi chặng có thể vẫn dùng mã hóa và xác thực toàn vẹn. Tuy nhiên, client đã mã hóa dữ liệu tới kẻ trung gian, còn server thật nhận dữ liệu từ một kết nối khác. Mã hóa không bảo vệ client khỏi việc gửi dữ liệu cho sai peer nếu danh tính peer không được xác minh.

### Các dạng bỏ qua định danh thường gặp

- Tắt hoàn toàn xác minh chứng chỉ để “khắc phục” lỗi kết nối.
- Chấp nhận mọi chứng chỉ được server trình bày, bất kể chuỗi hoặc danh tính.
- Chỉ kiểm tra chữ ký CA nhưng bỏ qua so khớp tên DNS/IP.
- Chỉ kiểm tra tên trong Subject hoặc Common Name theo cách cũ, bỏ qua quy tắc SAN hiện hành.
- Cho phép wildcard hoặc tên thay thế vượt phạm vi chính sách mong muốn.
- Bỏ qua lỗi chứng chỉ trong môi trường thử nghiệm rồi đưa nguyên cấu hình đó vào môi trường thật.

Một thông báo lỗi chứng chỉ có thể là dấu hiệu cấu hình sai, chứng chỉ hết hạn hoặc tấn công. Bỏ qua lỗi chỉ làm mất tín hiệu bảo vệ; nó không sửa nguyên nhân.

## 3. Tấn công khi thêm trust anchor tùy tiện

Trust anchor là điểm bắt đầu tin cậy được cấu hình cho quá trình xác minh đường dẫn chứng chỉ. Trong nhiều hệ thống, trust anchor được biểu diễn bằng chứng chỉ CA gốc hoặc thông tin khóa và danh tính tương ứng. Việc thêm một CA gốc vào kho tin cậy mở rộng tập CA có thể phát hành chứng chỉ được chấp nhận.

Nếu một chứng chỉ CA không được kiểm chứng nguồn gốc bị thêm vào trust store, client có thể bắt đầu tin cậy các chứng chỉ do CA đó phát hành. Nếu CA mới có thể phát hành chứng chỉ cho những tên miền mà client truy cập, nó có thể tạo ra chứng chỉ giả mạo được client chấp nhận theo cấu hình mới.

Các tình huống rủi ro gồm:

- Người dùng cài một CA gốc không rõ nguồn gốc theo hướng dẫn giả mạo.
- Phần mềm hoặc thiết bị bị xâm phạm tự thêm trust anchor vào kho tin cậy hệ thống.
- Một gói cấu hình được phân phối qua kênh không xác thực chứa CA không được phê duyệt.
- CA thử nghiệm hoặc CA cá nhân được thêm vào trust store sản xuất mà không giới hạn phạm vi.
- Một tổ chức giữ CA cũ hoặc CA đối tác trong kho tin cậy sau khi quan hệ tin cậy đã kết thúc.

Khi trust anchor mới được thêm, client có thể tin các chứng chỉ mới mà trước đó sẽ bị từ chối. Vì vậy, thay đổi trust store là thay đổi chính sách bảo mật có tác động rộng, không phải thao tác cấu hình vô hại.

## 4. Phân biệt CA gốc, CA trung gian và chứng chỉ đầu cuối

Không phải mọi chứng chỉ CA đều là trust anchor. CA trung gian thường được tin cậy thông qua một đường dẫn tới CA gốc hoặc trust anchor được cấu hình. Chứng chỉ đầu cuối đại diện cho máy chủ, máy khách, thiết bị hoặc người dùng và không nên được thêm vào kho CA gốc như một CA.

| Thành phần | Vai trò | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| Trust anchor / CA gốc | Điểm bắt đầu tin cậy được cấu hình trực tiếp | Thêm CA không đáng tin có thể mở rộng miền chứng chỉ được chấp nhận trên diện rộng |
| CA trung gian | Phát hành chứng chỉ cấp dưới trong phạm vi được ủy quyền | Tin sai CA trung gian hoặc bỏ qua ràng buộc có thể mở rộng quyền phát hành |
| Chứng chỉ đầu cuối | Gắn danh tính peer với khóa công khai | Chấp nhận sai tên hoặc sai mục đích có thể cho phép mạo danh một peer cụ thể |
| Chứng chỉ tự ký | Chứng chỉ tự xác minh chữ ký bằng khóa nằm trong chính nó | Chữ ký tự kiểm tra được không tự chứng minh nguồn gốc đáng tin |

Việc một chứng chỉ tự ký có chữ ký hợp lệ chỉ cho biết chữ ký phù hợp với khóa công khai của nó. Niềm tin phải đến từ một quy trình xác minh và phân phối riêng. Không nên biến chứng chỉ tự ký thành trust anchor chỉ vì kết nối gặp lỗi với CA hiện tại.

## 5. Vì sao CA tùy tiện có thể tạo MITM?

Giả sử client tin CA gốc A và xác minh chứng chỉ cho `portal.example`. Một CA không được tổ chức phê duyệt bị thêm vào trust store. CA mới có thể phát hành chứng chỉ chứa danh tính `portal.example` theo cách mà client chấp nhận. Khi kẻ trung gian kiểm soát được đường truyền hoặc một điểm phân phối cấu hình, nó có thể trình bày chứng chỉ do CA mới ký.

Nếu client chỉ kiểm tra rằng chứng chỉ nối tới “một CA nào đó trong kho tin cậy”, và CA mới có quyền phát hành cho tên miền đó, client có thể chấp nhận peer trung gian. Kiểm tra tên vẫn có thể thành công vì chứng chỉ giả có đúng tên đích. Trong tình huống này, điểm yếu là miền CA được tin cậy đã bị mở rộng ngoài ý muốn.

Điều này cho thấy hai lớp kiểm tra cần được bảo vệ đồng thời:

- Kiểm tra danh tính đích ngăn chứng chỉ cho tên khác được dùng thay thế.
- Quản trị trust anchor ngăn CA không được phê duyệt phát hành chứng chỉ cho tên đích.

So khớp tên chính xác không đủ nếu một CA không đáng tin đã được đưa vào trust store. Ngược lại, trust store được quản trị tốt cũng không bù được việc ứng dụng bỏ qua kiểm tra tên.

## 6. Dấu hiệu và hậu quả của MITM do lỗi niềm tin

Một số dấu hiệu cần điều tra:

- Chứng chỉ của một dịch vụ thay đổi đột ngột về issuer, serial hoặc fingerprint mà không có kế hoạch gia hạn hay thay CA.
- Client bắt đầu chấp nhận chứng chỉ được ký bởi CA mới không nằm trong danh mục đã phê duyệt.
- Trust store xuất hiện CA gốc mới, CA thử nghiệm hoặc chứng chỉ tự ký không có hồ sơ thay đổi.
- Một số client báo tên máy chủ không khớp, trong khi client khác lại kết nối thành công do cấu hình xác minh khác nhau.
- Chứng chỉ có SAN không phù hợp với tên đích nhưng vẫn được chấp nhận.
- Lưu lượng tới dịch vụ nhạy cảm đi qua proxy hoặc điểm kết thúc TLS không được phê duyệt.
- Người dùng được yêu cầu cài CA mới để truy cập một dịch vụ vốn hoạt động bình thường.

Hậu quả có thể gồm:

- Lộ thông tin xác thực, token, dữ liệu cá nhân hoặc dữ liệu nghiệp vụ.
- Sửa đổi yêu cầu và phản hồi, dẫn tới giao dịch sai hoặc nội dung bị thao túng.
- Thu thập thông tin để thực hiện tấn công tiếp theo.
- Mạo danh dịch vụ hoặc người dùng trong hệ thống liên kết.
- Mất khả năng kiểm toán vì client và server ghi nhận các peer khác nhau.
- Mở rộng phạm vi ảnh hưởng nếu CA tùy tiện được tin trên nhiều thiết bị hoặc toàn tổ chức.

Không phải mọi thay đổi issuer đều là tấn công. Gia hạn, thay CA, TLS inspection được tổ chức phê duyệt hoặc thay đổi hạ tầng có thể làm chứng chỉ thay đổi. Cần đối chiếu với kế hoạch thay đổi và nguồn phân phối tin cậy trước khi kết luận.

## 7. Biện pháp phòng vệ khi xác minh chứng chỉ

### Không tắt xác minh chứng chỉ

Client phải xác minh chuỗi tin cậy và danh tính đích theo đúng giao thức. Không sử dụng cấu hình “trust all”, callback luôn trả về thành công hoặc cơ chế bỏ qua lỗi chứng chỉ trong môi trường sản xuất.

Nếu xác minh thất bại, hãy tìm nguyên nhân: thiếu CA trung gian, chứng chỉ hết hạn, SAN sai, trust store chưa cập nhật hoặc chứng chỉ bị thu hồi. Sửa chứng chỉ và cấu hình tin cậy theo quy trình được phê duyệt.

### So khớp danh tính đích đúng quy tắc

- Với tên DNS, xác minh tên đích theo SAN DNS và quy tắc so khớp tên hiện hành.
- Với địa chỉ IP, cần SAN dạng IP phù hợp; không coi chuỗi văn bản trong Common Name là thay thế tương đương.
- Áp dụng wildcard theo đúng phạm vi được phép; không chấp nhận wildcard quá rộng hoặc so khớp chuỗi tùy tiện.
- Không cho phép ứng dụng tự bỏ qua lỗi tên vì proxy, redirect hoặc cấu hình môi trường.
- Nếu dùng định danh URI hoặc tên dịch vụ nội bộ, quy định namespace và quy tắc chuẩn hóa rõ ràng.

### Quản trị trust anchor có kiểm soát

- Chỉ thêm CA từ nguồn đã xác minh và được chủ sở hữu bảo mật phê duyệt.
- Xác minh fingerprint, khóa công khai, danh tính CA và kênh phân phối độc lập.
- Giới hạn CA theo miền quản trị, nhóm thiết bị hoặc mục đích khi hệ thống hỗ trợ.
- Tách trust store thử nghiệm và sản xuất.
- Ghi nhận người phê duyệt, lý do, phạm vi, ngày thêm và ngày rà soát.
- Loại bỏ CA không còn cần thiết và kiểm tra ảnh hưởng trước khi thay trust anchor.

## 8. Phòng vệ ở cấp PKI và tổ chức

Quản trị trust anchor cần được xem là một phần của quản lý vòng đời PKI.

**Bảo vệ CA gốc:** giới hạn quyền truy cập, bảo vệ khóa ký, kiểm soát quy trình phát hành và ghi nhận mọi thay đổi. CA gốc thường có quyền lực rộng; nếu khóa bị lộ hoặc bị sử dụng sai, phạm vi ảnh hưởng có thể rất lớn.

**Giới hạn CA trung gian:** dùng Basic Constraints, Key Usage, Name Constraints và chính sách chứng chỉ để giới hạn phạm vi phát hành. Không cấp quyền rộng hơn nhu cầu của CA trung gian.

**Phân phối trust store an toàn:** dùng kênh quản trị có xác thực, kiểm tra tính toàn vẹn và quy trình phê duyệt. Không cho ứng dụng hoặc người dùng tùy ý thêm CA vào kho tin cậy sản xuất.

**Kiểm kê và đối soát:** duy trì danh mục trust anchor được phép, so sánh với cấu hình thực tế trên máy chủ, thiết bị và môi trường chạy. Phát hiện CA lạ, CA trùng lặp hoặc CA đã hết nhu cầu.

**Kiểm soát TLS inspection:** nếu tổ chức cần giải mã TLS tại proxy để kiểm tra an ninh, CA dùng cho inspection phải được phê duyệt, giới hạn phạm vi, bảo vệ khóa và thông báo rõ theo chính sách. Proxy phải có kiểm soát truy cập, log và quy trình xử lý dữ liệu nhạy cảm. Việc này không nên được triển khai bằng cách yêu cầu người dùng cài một CA không rõ nguồn gốc.

## 9. Certificate pinning và giới hạn của nó

Certificate pinning là kỹ thuật giới hạn chứng chỉ hoặc khóa công khai được chấp nhận cho một dịch vụ cụ thể, thay vì chỉ dựa vào toàn bộ kho CA công khai. Pinning có thể giảm rủi ro khi một CA ngoài dự kiến được thêm vào trust store hoặc khi một CA được tin cậy phát hành sai chứng chỉ.

Pinning cần được thiết kế cẩn thận:

- Pin khóa công khai (SPKI) có thể ổn định hơn pin toàn bộ chứng chỉ khi chứng chỉ được gia hạn nhưng cặp khóa giữ nguyên.
- Cần có khóa dự phòng hoặc quy trình thay pin để tránh khóa chính bị mất khiến client không thể kết nối.
- Cần phân phối thay đổi pin qua kênh tin cậy và có kế hoạch chuyển đổi trước khi khóa hoặc chứng chỉ cũ hết hiệu lực.
- Pinning không thay thế kiểm tra thời hạn, chữ ký, mục đích sử dụng và trạng thái thu hồi.
- Pinning cứng có thể gây gián đoạn khi dịch vụ thay CA hoặc thay khóa ngoài kế hoạch.

Pinning không phải lựa chọn bắt buộc cho mọi ứng dụng. Cần đánh giá mô hình đe dọa, khả năng cập nhật client và rủi ro vận hành. Dù có pinning, ứng dụng vẫn phải xác minh danh tính đích và các điều kiện chứng chỉ cơ bản.

## 10. Xử lý khi phát hiện CA lạ hoặc lỗi xác minh danh tính

Khi phát hiện trust anchor không được phê duyệt hoặc dấu hiệu MITM, không nên chỉ xóa một tệp CA rồi coi sự cố đã kết thúc. Cần đánh giá phạm vi ảnh hưởng và các kết nối đã được thiết lập.

Một quy trình ứng phó có thể gồm:

1. **Bảo toàn bằng chứng:** ghi nhận thời điểm, thiết bị, dịch vụ, issuer, serial, fingerprint, SAN và nguồn cấu hình trust store.
2. **Cô lập thay đổi đáng ngờ:** ngăn CA lạ được phân phối thêm; hạn chế hoặc cô lập thiết bị bị ảnh hưởng theo mức rủi ro.
3. **Xác minh nguồn gốc:** đối chiếu fingerprint và thông tin CA với danh mục tin cậy, hồ sơ phê duyệt và kênh phân phối độc lập.
4. **Xác định phạm vi:** tìm các thiết bị, ứng dụng, người dùng và kết nối đã tin CA đó hoặc bỏ qua xác minh danh tính.
5. **Loại bỏ trust anchor trái phép:** thực hiện qua quy trình quản trị có kiểm soát và xác nhận cấu hình đã được cập nhật trên mọi điểm liên quan.
6. **Xử lý credential bị ảnh hưởng:** thu hồi hoặc thay chứng chỉ, thay khóa riêng nếu có khả năng bị lộ, vô hiệu hóa token và phiên liên quan.
7. **Đóng kết nối và xác thực lại:** kết thúc các kết nối đáng ngờ, loại bỏ ticket hoặc cache danh tính khi cần và buộc thiết lập kết nối mới theo chính sách.
8. **Rà soát dữ liệu:** xác định dữ liệu nào có thể đã bị quan sát hoặc sửa đổi; đánh giá giao dịch và thông tin xác thực bị ảnh hưởng.
9. **Khôi phục và giám sát:** triển khai lại trust store đúng, kiểm tra danh tính đích, theo dõi issuer/fingerprint bất thường và ghi nhận bài học sự cố.

Nếu CA hợp lệ bị xâm phạm, cần áp dụng quy trình ứng phó ở cấp CA: đánh giá chứng chỉ cấp dưới, thu hồi hoặc thay CA, cập nhật trust anchor và xác minh lại các bên phụ thuộc. Chỉ xóa CA lạ khỏi một máy khách không giải quyết được chứng chỉ giả đã được phát hành và phân phối ở nơi khác.

## 11. Ví dụ: chứng chỉ đúng tên nhưng CA không được phép

Một tổ chức chỉ phê duyệt CA gốc `Organization Root` cho dịch vụ nội bộ. Một thiết bị bị cài thêm CA `Unknown Root` qua gói cấu hình không rõ nguồn. Một điểm trung gian có thể trình bày chứng chỉ chứa SAN `inventory.internal.example`, được ký bởi `Unknown Root`.

Nếu thiết bị chỉ kiểm tra tên SAN và chấp nhận mọi CA có trong trust store, kết nối có thể được chấp nhận dù CA mới không thuộc chính sách tổ chức. Khi đó, kiểm tra tên đã đạt nhưng kiểm soát trust anchor thất bại.

Thiết kế đúng cần:

- Chỉ chấp nhận đường dẫn tới CA được phê duyệt cho miền dịch vụ đó.
- Quản lý việc thêm CA qua quy trình có xác thực và phê duyệt.
- Đối soát trust store để phát hiện `Unknown Root`.
- Ghi nhận issuer và fingerprint của chứng chỉ dịch vụ để phát hiện thay đổi ngoài kế hoạch.
- Nếu cần TLS inspection, dùng CA inspection do tổ chức quản lý và giới hạn phạm vi, thay vì CA tùy tiện.

## 12. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Tắt xác minh chứng chỉ để sửa lỗi kết nối | Chấp nhận peer giả mạo và mở đường cho MITM | Sửa chuỗi, thời hạn, SAN hoặc trust store đúng nguyên nhân |
| Chỉ xác minh chữ ký CA, bỏ qua tên đích | Chứng chỉ cho dịch vụ khác có thể được dùng thay thế | So khớp danh tính đích theo SAN và quy tắc hiện hành |
| Thêm CA không rõ nguồn vào trust store | Mở rộng miền chứng chỉ được chấp nhận | Xác minh nguồn, fingerprint, phê duyệt và giới hạn phạm vi |
| Tin chứng chỉ tự ký vì chữ ký hợp lệ | Nhầm khả năng tự xác minh với niềm tin | Thiết lập trust anchor qua kênh quản trị độc lập |
| Đưa CA thử nghiệm vào môi trường sản xuất | Tạo đường phát hành chứng chỉ ngoài kiểm soát | Tách trust store theo môi trường và kiểm kê định kỳ |
| Cho phép wildcard quá rộng | Một chứng chỉ có thể đại diện nhiều tên ngoài dự kiến | Giới hạn wildcard theo quy tắc tên và hồ sơ dịch vụ |
| Chỉ xóa CA lạ nhưng không xử lý phiên hiện tại | Kết nối đã thiết lập có thể tiếp tục dùng ngữ cảnh cũ | Đóng kết nối, vô hiệu hóa ticket/cache và xác thực lại |
| Dùng pinning mà không có khóa dự phòng | Thay khóa hợp lệ có thể làm client mất kết nối | Có pin dự phòng và kế hoạch cập nhật pin an toàn |
| Tin proxy TLS inspection mà không kiểm soát khóa | Proxy trở thành điểm có thể đọc hoặc giả mạo lưu lượng | Giới hạn quyền, bảo vệ khóa, kiểm toán và công bố chính sách |

## 13. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Chuỗi hợp lệ, CA được phê duyệt, SAN khớp tên đích | Chấp nhận nếu các kiểm tra khác đạt |
| Chuỗi hợp lệ nhưng SAN không khớp tên đích | Từ chối |
| Chứng chỉ đúng tên nhưng được ký bởi CA không được tin cậy | Từ chối |
| Chứng chỉ tự ký không được cấu hình làm trust anchor | Từ chối |
| CA mới được thêm qua quy trình phê duyệt và giới hạn đúng phạm vi | Chỉ chấp nhận chứng chỉ phù hợp với phạm vi được cấp |
| CA lạ được thêm trái phép vào trust store | Phát hiện qua đối soát và không chấp nhận theo chính sách |
| Ứng dụng gặp lỗi chứng chỉ | Không tự động chuyển sang chế độ bỏ qua xác minh |
| Wildcard vượt phạm vi cho phép | Từ chối tên không phù hợp |
| Chứng chỉ hợp lệ nhưng đã bị thu hồi | Từ chối theo chính sách trạng thái |
| Trust anchor bị xóa trong khi kết nối cũ còn mở | Kiểm thử đóng kết nối/ticket và yêu cầu xác minh lại theo chính sách |
| Pin chính thay đổi nhưng pin dự phòng hợp lệ | Chuyển đổi theo kế hoạch mà không chấp nhận CA ngoài phạm vi |
| Proxy TLS inspection được phê duyệt | Chỉ CA inspection được quản lý mới được chấp nhận trong phạm vi quy định |
| Proxy hoặc CA inspection không còn được phép | Ngừng tin cậy, đóng phiên liên quan và kiểm tra lại danh tính peer |

Kiểm thử cần kiểm tra cả cấu hình trên thiết bị và hành vi thực tế của ứng dụng. Một trust store được quản lý đúng không đủ nếu một thành phần vẫn bỏ qua xác minh tên; một ứng dụng xác minh tên đúng cũng không đủ nếu trust store bị mở rộng trái phép.

## 14. Danh sách kiểm tra phòng vệ

- [ ] Mọi kết nối TLS đều xác minh chuỗi tin cậy theo trust store được phê duyệt.
- [ ] Danh tính đích được so khớp theo SAN và quy tắc DNS/IP phù hợp.
- [ ] Không có chế độ “trust all” hoặc bỏ qua lỗi chứng chỉ trong môi trường sản xuất.
- [ ] Trust anchor được thêm qua kênh quản trị xác thực, có phê duyệt và ghi nhận.
- [ ] Trust store thử nghiệm và sản xuất được tách biệt.
- [ ] Có danh mục CA gốc và CA trung gian được phép, cùng chủ sở hữu và mục đích.
- [ ] CA trung gian có ràng buộc phù hợp về Basic Constraints, Key Usage và phạm vi tên.
- [ ] Có đối soát định kỳ để phát hiện CA mới, CA lạ hoặc CA hết nhu cầu.
- [ ] TLS inspection nếu có được phê duyệt, giới hạn phạm vi và bảo vệ khóa ký.
- [ ] Pinning nếu dùng có khóa dự phòng và quy trình thay pin.
- [ ] Có cảnh báo khi issuer, serial, fingerprint hoặc SAN thay đổi ngoài kế hoạch.
- [ ] Có quy trình ứng phó cho CA lạ, CA bị xâm phạm và kết nối MITM nghi ngờ.
- [ ] Có cách vô hiệu hóa phiên, ticket và kết nối đã được thiết lập khi miền tin cậy thay đổi.

## Ghi nhớ

- TLS chỉ bảo vệ đúng peer khi client xác minh cả chuỗi tin cậy và danh tính đích.
- Bỏ qua hostname/SAN verification có thể khiến client chấp nhận peer giả mạo dù kết nối vẫn được mã hóa.
- Thêm trust anchor tùy tiện mở rộng tập CA có thể phát hành chứng chỉ được chấp nhận và tạo điều kiện cho MITM.
- Chữ ký tự hợp lệ hoặc tên miền khớp riêng lẻ không đủ để thiết lập niềm tin.
- Trust store là cấu hình bảo mật quan trọng, cần nguồn gốc, phê duyệt, giới hạn phạm vi và kiểm kê.
- Pinning có thể bổ sung kiểm soát nhưng không thay thế xác minh chứng chỉ và cần kế hoạch luân chuyển.
- Khi phát hiện CA lạ hoặc xác minh danh tính bị bỏ qua, cần xử lý cả trust store, credential, phiên và kết nối đang tồn tại.
