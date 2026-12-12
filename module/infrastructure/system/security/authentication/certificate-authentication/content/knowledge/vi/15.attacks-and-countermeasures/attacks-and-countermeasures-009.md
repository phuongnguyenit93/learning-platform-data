# Nhầm danh tính người dùng, thiết bị và dịch vụ khi ánh xạ quyền

Chứng chỉ số giúp xác minh một khóa công khai được liên kết với danh tính theo chính sách của tổ chức phát hành. Sau bước xác minh mật mã, hệ thống thường phải chuyển danh tính trong chứng chỉ thành principal nội bộ, rồi dùng principal đó để quyết định quyền truy cập. Đây là một ranh giới bảo mật quan trọng: nếu ánh xạ sai, một chứng chỉ hợp lệ vẫn có thể dẫn đến việc cấp quyền cho nhầm người dùng, thiết bị hoặc dịch vụ.

Nhầm danh tính xảy ra khi hệ thống diễn giải một chứng chỉ thành sai chủ thể, gộp nhiều chủ thể thành một, hoặc dùng một danh tính đúng trong sai ngữ cảnh. Nguyên nhân có thể đến từ việc chọn sai trường SAN, so sánh tên thiếu namespace, tin CA quá rộng, xử lý nhiều SAN mơ hồ, tái sử dụng định danh, hoặc tin metadata danh tính do một thành phần trung gian tự khai báo.

Bài học này phân tích các dạng nhầm danh tính thường gặp trong xác thực bằng chứng chỉ và ánh xạ quyền. Trọng tâm là cách phân biệt người dùng, thiết bị và workload; giữ ranh giới giữa xác thực và phân quyền; phát hiện trường hợp ánh xạ mơ hồ; và thiết kế kiểm soát để một chứng chỉ không thể vô tình đại diện cho chủ thể hoặc quyền ngoài phạm vi được cấp. Nội dung áp dụng cho bảo mật nói chung, độc lập với ngôn ngữ lập trình và nền tảng.

## 1. Xác thực đúng chứng chỉ vẫn có thể cấp nhầm quyền

Một quy trình xác thực chứng chỉ thường gồm nhiều bước:

1. Xác minh chữ ký và đường dẫn chứng chỉ tới trust anchor được chấp nhận.
2. Kiểm tra thời hạn, trạng thái thu hồi, thuật toán và mục đích sử dụng.
3. Đọc danh tính từ SAN hoặc trường được hồ sơ cho phép.
4. Ánh xạ danh tính đó sang principal nội bộ.
5. Áp dụng chính sách cho principal, hành động và tài nguyên.

Các bước này trả lời những câu hỏi khác nhau. Xác minh đường dẫn cho biết chứng chỉ được phát hành qua miền tin cậy được chấp nhận. Ánh xạ principal xác định chứng chỉ đại diện cho chủ thể nào trong hệ thống. Phân quyền quyết định chủ thể đó được làm gì.

Ví dụ, một chứng chỉ có thể được CA nội bộ ký hợp lệ nhưng thuộc về dịch vụ báo cáo. Nếu hệ thống chỉ kiểm tra rằng chứng chỉ được CA nội bộ ký rồi ánh xạ mọi chứng chỉ của CA thành vai trò quản trị, dịch vụ báo cáo có thể nhận quyền vượt quá nhiệm vụ của nó.

| Lớp kiểm soát | Câu hỏi cần trả lời | Lỗi nếu bỏ qua |
|---|---|---|
| Trust validation | Chứng chỉ có thuộc chuỗi tin cậy được chấp nhận không? | Chấp nhận nguồn cấp không được phép |
| Certificate purpose | Chứng chỉ có được cấp cho vai trò xác thực này không? | Dùng chứng chỉ sai mục đích |
| Identity mapping | Chứng chỉ đại diện cho principal nào? | Nhận nhầm người dùng, thiết bị hoặc dịch vụ |
| Authorization | Principal được phép làm gì trên tài nguyên nào? | Cấp quyền quá mức hoặc sai đối tượng |
| Context binding | Danh tính có được dùng đúng dịch vụ, tenant và phiên không? | Dùng lại danh tính ở sai ngữ cảnh |

Không được xem kết quả “chứng chỉ hợp lệ” là quyết định cho phép truy cập hoàn chỉnh. Mỗi lớp phải có quy tắc rõ và có thể kiểm toán.

## 2. Phân biệt người dùng, thiết bị và dịch vụ

Người dùng, thiết bị và dịch vụ đều có thể được xác thực bằng chứng chỉ, nhưng chúng đại diện cho các loại chủ thể khác nhau và thường cần chính sách khác nhau.

| Loại chủ thể | Ví dụ định danh | Câu hỏi xác minh | Quyền thường được áp dụng |
|---|---|---|---|
| Người dùng | Mã nhân viên hoặc định danh tài khoản trong SAN | Ai đang sử dụng thông tin xác thực và tài khoản còn được phép hoạt động không? | Quyền theo vai trò, nhóm và ngữ cảnh phiên |
| Thiết bị | Mã thiết bị hoặc định danh phần cứng được quản lý | Thiết bị nào đang kết nối và trạng thái quản lý của nó ra sao? | Quyền theo loại thiết bị, trạng thái tuân thủ và mục đích |
| Dịch vụ/workload | URI định danh dịch vụ trong namespace | Workload nào đang gọi và thuộc trust domain nào? | Quyền service-to-service theo API, hành động và tài nguyên |

Một chứng chỉ thiết bị không nên tự động được coi là chứng chỉ người dùng. Một chứng chỉ máy chủ không nên được dùng như danh tính client nếu profile không cho phép. Một workload chạy trên thiết bị được quản lý cũng không đồng nghĩa với chính thiết bị đó.

### Một máy có thể chứa nhiều danh tính

Một máy chủ có thể chạy nhiều workload độc lập. Nếu tất cả workload dùng chung một chứng chỉ của máy chủ, dịch vụ nhận kết nối không thể phân biệt workload nào thực hiện yêu cầu. Khi một workload bị xâm phạm, các workload khác có thể bị ảnh hưởng bởi cùng danh tính và khóa.

Tương tự, một người dùng có thể sử dụng nhiều thiết bị. Nếu chứng chỉ của mọi thiết bị được ánh xạ thẳng về cùng một principal mà không lưu thông tin thiết bị, hệ thống có thể mất khả năng áp dụng chính sách theo trạng thái thiết bị hoặc thu hồi riêng từng thiết bị.

Thiết kế cần xác định rõ chủ thể được chứng chỉ đại diện. Nếu cần biểu diễn quan hệ giữa người dùng và thiết bị, hãy lưu quan hệ đó trong registry hoặc chính sách có kiểm soát thay vì suy ra từ một trường tên không đủ ngữ nghĩa.

## 3. Chọn sai trường định danh trong chứng chỉ

X.509 có nhiều trường tên. Subject, Common Name (CN), Subject Alternative Name (SAN), Issuer và các extension khác không thể thay thế cho nhau.

Một số lỗi thường gặp:

- Dùng CN làm định danh chính dù hồ sơ yêu cầu SAN.
- Lấy bất kỳ SAN nào đầu tiên thay vì chọn đúng loại tên.
- Dùng Issuer DN làm principal, khiến mọi chứng chỉ từ cùng CA bị gộp.
- Dùng Key Usage hoặc EKU như thể chúng là danh tính người dùng.
- Dùng Key ID, serial hoặc fingerprint của chứng chỉ làm principal lâu dài.
- Dùng tên hiển thị thay cho định danh đã chuẩn hóa theo hồ sơ.

### Quy tắc chọn nguồn định danh

Hồ sơ xác thực cần quy định:

1. Loại chứng chỉ được chấp nhận: người dùng, máy khách, máy chủ, thiết bị hay workload.
2. Trường hoặc loại SAN được dùng làm định danh chính.
3. Có cho phép nhiều giá trị cùng loại hay không.
4. Nếu có nhiều giá trị, cách chọn hoặc điều kiện từ chối.
5. Namespace và trust domain cần gắn với định danh.
6. Quy tắc chuẩn hóa và so sánh.
7. Cách xử lý trường thiếu, không hợp lệ hoặc không được hỗ trợ.

Không nên tự động chuyển sang CN nếu SAN không có giá trị phù hợp. Fallback âm thầm tạo ra hai cách xác định danh tính khác nhau, khiến cùng một chứng chỉ có thể được diễn giải khác nhau giữa các dịch vụ.

## 4. Va chạm định danh do thiếu namespace

Một tên ngắn có thể hợp lệ trong nhiều phạm vi. Ví dụ, hai tenant có thể đều có tài khoản operator, hai môi trường có thể cùng có workload processor, hoặc hai CA khác nhau có thể cấp chứng chỉ cho cùng một DN.

Nếu hệ thống chỉ dùng tên trần làm khóa principal, các chủ thể khác nhau có thể bị gộp.

~~~text
Tenant A                         Tenant B
  operator                         operator
     |                                |
     v                                v
  Certificate A                   Certificate B
     |                                |
     +---------------+----------------+
                     |
                     v
            Mapping chỉ theo operator
                     |
                     v
             Principal bị gộp nhầm
~~~

Khóa ánh xạ nên bao gồm các thành phần xác định phạm vi:

~~~text
Principal Mapping Key
  = Trust Domain
  + Identity Type
  + Namespace / Tenant
  + Canonical Identifier
~~~

Trust domain phải là tham chiếu ổn định do hệ thống quản lý và gắn với nguồn tin cậy đã xác minh. Không nên chỉ dùng chuỗi Issuer DN làm trust domain vì các CA khác nhau có thể có tên giống nhau, hoặc một CA có thể thay đổi cách biểu diễn tên.

Fingerprint và serial hữu ích để nhận diện một bản chứng chỉ cụ thể. Chúng thường không phù hợp làm principal lâu dài vì thay đổi khi chứng chỉ được cấp lại.

## 5. Nhầm lẫn giữa loại chứng chỉ và mục đích sử dụng

Một CA có thể phát hành nhiều loại chứng chỉ cho các mục đích khác nhau. Chỉ kiểm tra chữ ký CA mà không kiểm tra profile, Key Usage và Extended Key Usage có thể dẫn đến việc chứng chỉ được chấp nhận sai vai trò.

Ví dụ:

- Chứng chỉ được cấp cho xác thực máy chủ bị dùng làm chứng chỉ xác thực máy khách.
- Chứng chỉ thiết bị bị ánh xạ thành danh tính người dùng.
- Chứng chỉ ký tài liệu bị chấp nhận cho xác thực phiên mạng.
- Chứng chỉ của môi trường kiểm thử được chấp nhận trong môi trường sản xuất.

Các biện pháp:

- Dùng profile cấp phát riêng cho từng loại chủ thể và mục đích.
- Kiểm tra Key Usage và EKU theo vai trò đang xác minh.
- Giới hạn CA được tin cậy theo dịch vụ, tenant và môi trường.
- Kiểm tra SAN theo đúng loại định danh được quy định.
- Không suy ra quyền từ việc chứng chỉ được ký bởi một CA có uy tín chung.

Một chứng chỉ chỉ nên được chấp nhận khi cả nguồn phát hành, mục đích, danh tính và ngữ cảnh đều phù hợp.

## 6. Nhiều SAN và ánh xạ mơ hồ

Một chứng chỉ có thể chứa nhiều SAN. Điều đó hữu ích khi một dịch vụ có nhiều tên kết nối, nhưng có thể gây nhầm nếu các SAN đại diện cho nhiều principal khác nhau.

Ví dụ, một chứng chỉ có thể chứa nhiều tên DNS hoặc URI. Nếu một thành phần chọn SAN đầu tiên còn thành phần khác chọn SAN khớp với yêu cầu, hai thành phần có thể gán hai danh tính khác nhau cho cùng một chứng chỉ.

Quy tắc an toàn:

- Xác định một loại SAN chính theo hồ sơ.
- Phân biệt định danh chính và alias.
- Chỉ cho phép alias đã được đăng ký và gắn với cùng principal.
- Từ chối chứng chỉ nếu các giá trị phù hợp trỏ tới nhiều principal khác nhau.
- Không phụ thuộc vào thứ tự SAN trong chứng chỉ.
- Ghi nhận giá trị đã chọn và lý do lựa chọn trong log.

Nếu ứng dụng cần xác thực tên máy chủ, tất cả tên hợp lệ trong chứng chỉ không nhất thiết là principal nghiệp vụ. Việc một chứng chỉ phục vụ nhiều hostname không tự động có nghĩa nó đại diện cho nhiều tài khoản hoặc dịch vụ.

## 7. Unicode, tên tương tự và chuẩn hóa không nhất quán

Tên định danh có thể được biểu diễn theo nhiều cách. DNS quốc tế hóa, Unicode, email và URI có các quy tắc chuẩn hóa khác nhau. Một hệ thống chuyển toàn bộ tên thành chữ thường hoặc xóa dấu câu có thể vô tình gộp các chủ thể khác nhau.

Rủi ro thường gặp:

- Ký tự Unicode nhìn giống nhau nhưng có mã điểm khác nhau.
- Một tên có nhiều biểu diễn Unicode tương đương.
- Một thành phần dùng dạng A-label của IDNA, thành phần khác dùng Unicode.
- Domain email được chuẩn hóa đúng nhưng local-part bị thay đổi sai.
- URI bị chuyển toàn bộ thành chữ thường làm thay đổi path có phân biệt hoa thường.
- DN được so sánh bằng chuỗi hiển thị thay vì matching rule của X.500.

Biện pháp:

1. Xác định loại định danh trước khi chuẩn hóa.
2. Dùng một hồ sơ IDNA/Unicode có phiên bản và áp dụng thống nhất.
3. Giữ giá trị gốc để kiểm toán.
4. Dùng quy tắc so sánh theo loại tên, không dùng một phép xử lý chuỗi chung.
5. Phát hiện ký tự vô hình và ký tự đồng hình có rủi ro.
6. Kiểm tra va chạm sau chuẩn hóa trước khi cấp hoặc ánh xạ principal.

Chuẩn hóa không loại bỏ mọi nguy cơ giả mạo bằng ký tự tương tự. Quy trình đăng ký tên và kiểm soát quyền sở hữu định danh vẫn cần thiết.

## 8. Tái sử dụng định danh và vòng đời tài khoản

Một định danh có thể bị tái sử dụng sau khi người dùng rời tổ chức, thiết bị bị thanh lý hoặc workload ngừng hoạt động. Nếu hệ thống chỉ dựa vào tên, chứng chỉ mới có thể bị ánh xạ nhầm sang quyền cũ của chủ thể trước.

Ví dụ, tài khoản service-operator bị xóa nhưng tên đó được cấp lại cho một người dùng khác. Nếu registry giữ nguyên liên kết cũ hoặc cache quyền không được cập nhật, người dùng mới có thể nhận quyền trước đây.

Các kiểm soát cần có:

- Principal ID nội bộ ổn định và không tái sử dụng.
- Quy trình đóng tài khoản, thu hồi chứng chỉ và gỡ quyền đồng bộ.
- Thời gian cách ly hoặc quy trình phê duyệt khi tái sử dụng tên.
- Liên kết chứng chỉ với trạng thái hiện tại của tài khoản hoặc workload.
- Rà soát alias, nhóm và vai trò khi đổi chủ sở hữu.
- Không tự động kế thừa quyền chỉ vì định danh văn bản giống nhau.

Khi cấp lại chứng chỉ cho cùng một workload, cần xác minh quan hệ với principal hiện có. Khi cấp cho chủ thể mới, phải tạo hoặc liên kết principal mới theo quy trình đã phê duyệt.

## 9. Tin CA quá rộng và cấp chứng chỉ sai chủ thể

CA là nguồn phát hành chứng chỉ, nhưng việc tin CA không đồng nghĩa mọi chứng chỉ do CA đó ký đều phù hợp với mọi dịch vụ.

Nếu một CA có quyền cấp chứng chỉ cho người dùng, máy chủ, thiết bị và workload mà không có profile hoặc namespace riêng, một sai sót trong quy trình cấp phát có thể làm chứng chỉ được chấp nhận ở phạm vi không mong muốn.

Biện pháp phòng vệ:

- Tách CA theo mục đích hoặc trust domain khi cần.
- Giới hạn quyền cấp chứng chỉ theo nhóm chủ thể.
- Xác minh quyền yêu cầu SAN và principal trước khi ký.
- Dùng profile với Key Usage, EKU, Name Constraints và policy phù hợp.
- Giới hạn trust anchor được chấp nhận tại từng dịch vụ.
- Kiểm toán hoạt động cấp phát và phát hiện chứng chỉ ngoài profile.
- Có quy trình khẩn cấp để loại bỏ CA hoặc thu hồi chứng chỉ bị cấp sai.

Đặc biệt, không nên cho phép bên yêu cầu tự chọn principal tùy ý mà không có bằng chứng quyền sở hữu hoặc phê duyệt tương ứng.

## 10. Nhầm danh tính qua proxy, gateway và metadata

Trong kiến trúc có proxy hoặc gateway, TLS có thể kết thúc ở thành phần trung gian. Thành phần này xác minh chứng chỉ peer rồi chuyển danh tính đến dịch vụ phía sau.

Nếu dịch vụ phía sau tin một header hoặc trường metadata danh tính mà bất kỳ client nào cũng có thể gửi, client có thể tự khai báo principal khác. Đây là lỗi ranh giới tin cậy: metadata nhận diện không còn được gắn chắc với kết quả xác thực.

~~~text
Client
  |
  | mTLS
  v
Gateway / Proxy
  |  xác minh chứng chỉ
  |  ánh xạ principal
  |
  | Kênh nội bộ được bảo vệ
  | metadata có nguồn gốc xác thực
  v
Backend Service
  | kiểm tra nguồn gateway
  | kiểm tra định dạng và ngữ cảnh principal
  v
Authorization Policy
~~~

Kiểm soát cần có:

- Chỉ gateway/proxy được chỉ định mới có quyền cung cấp metadata danh tính.
- Kênh từ gateway đến backend phải được xác thực và bảo vệ.
- Backend phải từ chối metadata danh tính từ nguồn không được tin cậy.
- Xóa hoặc ghi đè header do client gửi trước khi tạo metadata đã xác minh.
- Ràng buộc principal với dịch vụ đích, tenant và phiên kết nối.
- Ghi nhận thành phần đã xác minh và ánh xạ danh tính.
- Không coi một header như X-Client-Identity là bằng chứng mật mã độc lập.

Nếu backend có thể thực hiện xác thực đầu cuối, hãy cân nhắc duy trì mTLS đến backend. Nếu gateway kết thúc TLS, cần có hợp đồng tin cậy rõ ràng cho việc chuyển danh tính.

## 11. Nhầm lẫn giữa xác thực và phân quyền

Một lỗi thiết kế phổ biến là ánh xạ trực tiếp tên hoặc thuộc tính chứng chỉ thành quyền. Ví dụ, nếu principal chứa từ admin, hệ thống có thể vô tình cấp vai trò quản trị. Tên định danh là dữ liệu, không phải chính sách được phê duyệt.

Một quyết định phân quyền cần ít nhất:

- Principal đã xác minh.
- Loại chủ thể: người dùng, thiết bị hay workload.
- Dịch vụ hoặc tài nguyên đích.
- Hành động được yêu cầu.
- Tenant và môi trường.
- Trạng thái tài khoản, thiết bị hoặc workload.
- Điều kiện bổ sung như MFA, trạng thái tuân thủ hoặc phê duyệt.

Ví dụ:

| Danh tính đã xác minh | Yêu cầu | Quyết định |
|---|---|---|
| Người dùng thuộc nhóm vận hành | Xem trạng thái dịch vụ | Có thể cho phép |
| Người dùng thuộc nhóm vận hành | Thay đổi trust anchor | Cần quyền quản trị riêng và phê duyệt |
| Thiết bị được quản lý | Gửi trạng thái tuân thủ | Cho phép trong phạm vi thiết bị |
| Thiết bị được quản lý | Đọc dữ liệu nhân sự | Từ chối |
| Workload báo cáo | Đọc kho báo cáo | Cho phép |
| Workload báo cáo | Xóa dữ liệu thanh toán | Từ chối |

Vai trò và quyền phải đến từ registry hoặc policy engine được quản lý, không được suy diễn từ tên hiển thị hoặc một extension không được quy định.

## 12. Nhầm danh tính giữa các giao thức và dịch vụ

Một public key có thể được biểu diễn trong nhiều định dạng hoặc được dùng ở nhiều hệ thống. Tuy nhiên, điều đó không làm cho danh tính và mục đích giữa các giao thức trở nên tương đương.

Ví dụ:

- Chứng chỉ X.509 dùng cho TLS bị dùng nhầm trong một ngữ cảnh yêu cầu SSH certificate.
- Một chứng chỉ được cấp cho xác thực máy chủ bị dùng trong vai trò xác thực client.
- Một principal SSH được coi như SAN X.509 mà không có quy tắc ánh xạ.
- Một danh tính được xác minh cho dịch vụ A được dùng lại để truy cập dịch vụ B mà không kiểm tra audience hoặc phạm vi.

Biện pháp:

- Xác định rõ giao thức và vai trò xác thực.
- Dùng profile và khóa theo mục đích khi phù hợp.
- Kiểm tra Key Usage, EKU, loại chứng chỉ và chính sách ứng dụng.
- Ràng buộc danh tính với dịch vụ hoặc audience đích khi mô hình hỗ trợ.
- Không suy ra quyền xuyên giao thức chỉ từ việc cùng sử dụng một public key.
- Quản lý trust anchor riêng theo hệ sinh thái và phạm vi.

## 13. Cache, phiên dài và trạng thái danh tính đã thay đổi

Danh tính có thể thay đổi trong khi một kết nối hoặc phiên xác thực vẫn tồn tại. Người dùng có thể bị khóa tài khoản, thiết bị bị đánh dấu không tuân thủ, workload bị thu hồi chứng chỉ hoặc quyền truy cập bị rút lại.

Nếu hệ thống chỉ kiểm tra chứng chỉ lúc bắt đầu phiên rồi giữ quyền vô thời hạn, nó có thể tiếp tục cho phép hoạt động sau khi trạng thái chủ thể đã thay đổi.

Các câu hỏi cần trả lời:

- Phiên được phép tồn tại bao lâu sau khi xác thực?
- Quyền có được kiểm tra lại cho từng yêu cầu nhạy cảm không?
- Cache principal và quyền có thời hạn bao lâu?
- Khi tài khoản hoặc chứng chỉ bị thu hồi, làm thế nào để vô hiệu hóa phiên hiện tại?
- Có cơ chế gửi sự kiện thay đổi trạng thái tới các điểm thực thi không?

Biện pháp:

- Giới hạn thời gian phiên theo mức rủi ro.
- Làm mới trạng thái cho hành động nhạy cảm.
- Đặt TTL rõ ràng cho cache principal và quyền.
- Có cơ chế chấm dứt phiên hoặc vô hiệu hóa token khi danh tính bị thu hồi.
- Không dùng dữ liệu trạng thái cũ vô thời hạn khi không thể liên hệ nguồn xác minh.
- Ghi log thời điểm xác minh và phiên bản chính sách đã áp dụng.

## 14. Tình huống minh họa: chứng chỉ thiết bị bị ánh xạ thành quyền người dùng

Một tổ chức cấp chứng chỉ cho thiết bị để thiết bị gửi trạng thái quản lý đến dịch vụ nội bộ. Chứng chỉ có SAN chứa mã thiết bị. Một dịch vụ khác lại dùng chung CA và có quy tắc ánh xạ CN thành tên tài khoản người dùng.

Nếu cấu hình không phân biệt profile, chứng chỉ thiết bị có thể bị diễn giải như danh tính người dùng. Nếu tên thiết bị trùng với tên tài khoản, hệ thống có nguy cơ cấp nhầm quyền người dùng cho thiết bị.

Quy trình phòng vệ:

1. Tách profile chứng chỉ thiết bị khỏi profile chứng chỉ người dùng.
2. Kiểm tra EKU và loại định danh theo đúng vai trò.
3. Dùng namespace riêng cho thiết bị và người dùng.
4. Chỉ ánh xạ SAN thiết bị vào registry thiết bị.
5. Không dùng CN làm fallback cho tài khoản người dùng.
6. Kiểm tra principal và loại chủ thể trước khi áp dụng policy.
7. Từ chối nếu chứng chỉ có trường định danh mâu thuẫn hoặc không thuộc profile được chấp nhận.
8. Ghi log loại chủ thể, nguồn tin cậy và quyết định ánh xạ.

Kết quả là chứng chỉ thiết bị chỉ có thể đại diện cho một thiết bị đã đăng ký và chỉ nhận quyền gửi trạng thái trong phạm vi cho phép.

## 15. Tình huống minh họa: proxy chuyển tiếp danh tính không đáng tin

Một dịch vụ backend nhận kết nối từ proxy. Proxy xác minh chứng chỉ của client và gửi principal trong metadata. Nếu backend cũng cho phép client gửi trực tiếp metadata cùng tên trường, backend có thể nhầm dữ liệu do client tự khai báo với kết quả xác thực của proxy.

Kiểm soát:

1. Backend chỉ chấp nhận kết nối từ proxy được xác thực.
2. Proxy xóa các trường danh tính đầu vào do client cung cấp.
3. Proxy tạo metadata mới từ kết quả xác minh chứng chỉ.
4. Kênh proxy-backend được bảo vệ bằng xác thực riêng.
5. Backend kiểm tra principal, audience, tenant và loại chủ thể.
6. Backend áp dụng policy riêng cho hành động yêu cầu.
7. Nhật ký ghi rõ principal, proxy xác minh và quyết định phân quyền.

Nếu một trong các ràng buộc nguồn gốc metadata không đáp ứng, backend phải từ chối yêu cầu hoặc chuyển sang quy trình xác minh được phê duyệt.

## 16. Các anti-pattern và biện pháp phòng vệ

| Anti-pattern | Hậu quả | Biện pháp |
|---|---|---|
| Chỉ tin CA mà không kiểm tra profile | Chứng chỉ sai mục đích được chấp nhận | Kiểm tra EKU, Key Usage, SAN và profile |
| Dùng CN làm fallback âm thầm | Cùng chứng chỉ có thể được ánh xạ theo nhiều quy tắc | Chỉ dùng nguồn định danh đã quy định |
| Ánh xạ chỉ theo tên trần | Người dùng hoặc workload ở tenant khác bị gộp | Gắn trust domain và namespace |
| Chọn SAN đầu tiên | Kết quả phụ thuộc thứ tự và có thể mơ hồ | Quy định SAN chính và từ chối trường hợp xung đột |
| Dùng fingerprint làm principal lâu dài | Cấp lại chứng chỉ tạo danh tính mới | Tách principal ổn định khỏi certificate instance |
| Gộp user, device và workload | Một loại chủ thể nhận quyền của loại khác | Dùng identity type và registry riêng |
| Suy quyền từ chuỗi tên | Tên có thể bị đăng ký hoặc cấp sai | Dùng policy được quản lý |
| Tin header danh tính từ client | Client có thể tự khai báo principal | Chỉ tin metadata từ proxy đã xác thực |
| Dùng chung CA quá rộng | Sai sót cấp phát lan qua nhiều miền | Tách CA/profile và giới hạn trust |
| Không xử lý tái sử dụng tên | Chủ thể mới kế thừa quyền cũ | Principal ID ổn định và quy trình chuyển quyền |
| Cache quyền vô thời hạn | Quyền đã bị rút vẫn tiếp tục có hiệu lực | TTL, làm mới và vô hiệu hóa phiên |
| Bỏ qua trạng thái thiết bị/workload | Chủ thể không còn tuân thủ vẫn được truy cập | Kiểm tra trạng thái và điều kiện theo ngữ cảnh |
| Dùng chung key qua nhiều giao thức | Mất ranh giới mục đích và khó thu hồi | Tách khóa/profile theo mục đích |
| Không ghi log nguồn ánh xạ | Khó điều tra quyết định sai | Ghi nguồn, namespace, phiên bản quy tắc và principal |

## 17. Thiết kế quy trình ánh xạ danh tính an toàn

Một quy trình ánh xạ nên có các bước và điều kiện từ chối rõ ràng:

~~~text
Nhận chứng chỉ
     |
     v
Xác minh CA, đường dẫn,
thời hạn, trạng thái, mục đích
     |
     v
Xác định loại chủ thể
     |
     v
Chọn đúng trường định danh
     |
     v
Chuẩn hóa theo hồ sơ
     |
     v
Gắn trust domain và namespace
     |
     v
Kiểm tra duy nhất và va chạm
     |
     v
Tra cứu principal đã đăng ký
     |
     v
Kiểm tra trạng thái chủ thể
     |
     v
Đánh giá policy theo hành động
     |
     v
Cho phép hoặc từ chối
~~~

Các trường hợp cần từ chối hoặc yêu cầu xử lý riêng:

- Chứng chỉ không thuộc trust anchor được chấp nhận.
- Loại chứng chỉ hoặc EKU không phù hợp.
- Không có định danh theo hồ sơ.
- Có nhiều định danh chính hoặc các giá trị mâu thuẫn.
- Định danh chuẩn hóa bị va chạm.
- Không tìm thấy principal đã đăng ký.
- Principal đã bị vô hiệu hóa hoặc thuộc sai tenant.
- Chứng chỉ đã hết hạn hoặc bị thu hồi.
- Metadata danh tính đến từ nguồn không được xác thực.
- Policy không cho phép hành động hoặc tài nguyên yêu cầu.

Không nên tự động chọn một kết quả gần đúng khi ánh xạ thất bại. Một quyết định từ chối có lý do rõ ràng an toàn hơn việc gán nhầm principal.

## 18. Log, kiểm toán và điều tra nhầm danh tính

Khi một yêu cầu được chấp nhận hoặc từ chối, hệ thống cần lưu đủ dữ liệu để tái hiện quyết định mà không ghi bí mật.

Thông tin nên có:

| Trường | Mục đích |
|---|---|
| Certificate fingerprint hoặc serial và issuer reference | Xác định bản chứng chỉ cụ thể |
| Trust domain và identity type | Xác định phạm vi và loại chủ thể |
| SAN type và nguồn định danh | Biết trường nào được dùng |
| Canonical identifier hoặc mã tham chiếu | Tái hiện kết quả chuẩn hóa |
| Principal ID | Xác định danh tính nội bộ được ánh xạ |
| Phiên bản mapping/policy | Giải thích quy tắc tại thời điểm quyết định |
| Nguồn xác minh | Xác định thành phần trực tiếp kiểm tra chứng chỉ |
| Hành động và tài nguyên | Biết yêu cầu nào được đánh giá |
| Quyết định và lý do | Hỗ trợ kiểm toán và điều tra |

Giới hạn quyền xem log và thời gian lưu giữ đối với dữ liệu cá nhân, email hoặc định danh thiết bị. Không ghi private key, bí mật phiên hoặc token nhạy cảm. Nếu dùng mã tham chiếu thay cho giá trị gốc, phải bảo đảm có thể tra cứu theo quy trình được phân quyền.

Khi phát hiện ánh xạ sai:

1. Tạm dừng hoặc giới hạn principal và policy bị ảnh hưởng.
2. Xác định chứng chỉ, CA, namespace và thành phần đã thực hiện ánh xạ.
3. Kiểm tra những yêu cầu đã được chấp nhận theo mapping sai.
4. Thu hồi hoặc cấp lại chứng chỉ nếu cần.
5. Sửa registry, alias và policy liên quan.
6. Làm mới cache và vô hiệu hóa phiên chịu ảnh hưởng.
7. Rà soát các chủ thể khác có cùng quy tắc hoặc cùng nguồn cấp.
8. Ghi nhận nguyên nhân gốc và biện pháp phòng ngừa tái diễn.

## 19. Checklist chống nhầm danh tính khi ánh xạ quyền

- [ ] Phân biệt rõ người dùng, thiết bị và workload.
- [ ] Xác minh đường dẫn, thời hạn, trạng thái và mục đích chứng chỉ trước khi ánh xạ.
- [ ] Quy định loại SAN hoặc trường định danh chính cho từng profile.
- [ ] Không dùng CN hoặc trường khác làm fallback âm thầm.
- [ ] Gắn trust domain, identity type, tenant và namespace vào khóa ánh xạ.
- [ ] Chuẩn hóa DNS, IP, email, URI và DN theo quy tắc riêng.
- [ ] Từ chối nhiều SAN mâu thuẫn hoặc ánh xạ không duy nhất.
- [ ] Không dùng Key ID, serial hoặc fingerprint làm principal lâu dài.
- [ ] Có quy trình cấp lại, đổi tên, tái sử dụng định danh và đóng tài khoản.
- [ ] Giới hạn CA và profile theo mục đích, dịch vụ và môi trường.
- [ ] Không tin metadata danh tính từ client hoặc proxy không được xác thực.
- [ ] Ràng buộc principal với audience, dịch vụ đích và tenant khi phù hợp.
- [ ] Tách xác thực khỏi phân quyền; policy phải xét hành động và tài nguyên.
- [ ] Giới hạn cache và có cơ chế vô hiệu hóa phiên khi trạng thái đổi.
- [ ] Ghi log nguồn định danh, quy tắc, principal, policy và quyết định.
- [ ] Có quy trình ứng phó khi phát hiện ánh xạ sai hoặc cấp quyền nhầm.

## 20. Nguyên tắc cần nhớ

Nhầm danh tính có thể xảy ra sau khi chữ ký chứng chỉ đã được xác minh thành công. Rủi ro nằm ở việc chọn sai trường tên, thiếu namespace, trộn lẫn người dùng với thiết bị hoặc workload, tin CA quá rộng, xử lý SAN mơ hồ hay sử dụng metadata không có nguồn gốc xác thực.

Để phòng vệ, hãy xác định loại chủ thể và profile trước, chọn định danh theo quy tắc rõ ràng, chuẩn hóa theo đúng loại tên, gắn với trust domain và namespace, kiểm tra va chạm rồi mới tra cứu principal. Sau đó, áp dụng phân quyền theo hành động, tài nguyên và trạng thái hiện tại. Khi một bước không đủ căn cứ, từ chối hoặc yêu cầu xử lý có kiểm soát thay vì tự chọn một danh tính gần đúng.
