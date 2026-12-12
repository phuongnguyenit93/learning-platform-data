# Thiết lập chuỗi máy chủ và kho CA chấp nhận chứng chỉ máy khách

Trong mutual TLS (mTLS), hai phía đều xác thực bằng chứng chỉ. Máy khách xác minh chứng chỉ máy chủ để biết mình đang kết nối đến đúng dịch vụ; máy chủ xác minh chứng chỉ máy khách để biết danh tính hoặc workload đang yêu cầu kết nối. Vì vậy, cấu hình mTLS cần chuẩn bị hai thành phần tin cậy có vai trò khác nhau: **chuỗi chứng chỉ máy chủ được trình bày cho máy khách** và **kho CA mà máy chủ chấp nhận khi kiểm tra chứng chỉ máy khách**.

Chuỗi máy chủ giúp máy khách xây dựng đường dẫn từ chứng chỉ cuối của máy chủ đến một trust anchor mà máy khách tin cậy. Kho CA phía máy chủ xác định những CA nào được phép làm điểm tin cậy khi xác minh chứng chỉ máy khách. Hai cấu hình này liên quan nhưng không thể thay thế cho nhau. Việc một CA được máy khách tin cậy để xác thực máy chủ không tự động có nghĩa máy chủ phải tin CA đó để xác thực máy khách.

Bài học này giải thích cách chuẩn bị chuỗi chứng chỉ máy chủ, lựa chọn và phân phối CA tin cậy cho xác thực máy khách, kiểm tra đường dẫn chứng chỉ trong mTLS và quản lý thay đổi trust store. Nội dung áp dụng cho hệ thống bảo mật nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Hai hướng xác thực trong mTLS

Trong TLS thông thường, máy khách thường xác thực máy chủ. Với mTLS, máy chủ cũng yêu cầu máy khách trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng tương ứng.

~~~text
Máy khách                                      Máy chủ
   |                                               |
   |------------ ClientHello --------------------->|
   |                                               |
   |<----------- ServerHello ----------------------|
   |<----------- Certificate (server) -------------|
   |<----------- CertificateVerify (server) -------|
   |<----------- Finished --------------------------|
   |                                               |
   | Kiểm tra chuỗi máy chủ bằng                   |
   | kho CA tin cậy của máy khách                 |
   |                                               |
   |<----------- CertificateRequest --------------|
   |                                               |
   |------------ Certificate (client) ------------>|
   |------------ CertificateVerify (client) ------>|
   |------------ Finished ------------------------->|
   |                                               |
   | Máy chủ kiểm tra chuỗi máy khách bằng         |
   | kho CA được cấu hình cho xác thực client      |
   |                                               |
   |========== Kênh mTLS được thiết lập ===========|
~~~

Sơ đồ thể hiện các vai trò khái quát. Thứ tự thông điệp cụ thể phụ thuộc phiên bản TLS và luồng bắt tay. Điều cần nhớ là:

- Máy chủ trình chứng chỉ và các chứng chỉ CA trung gian cần thiết để máy khách xây dựng đường dẫn.
- Máy khách xác minh chứng chỉ máy chủ dựa trên kho tin cậy của chính nó.
- Máy chủ yêu cầu chứng chỉ máy khách và kiểm tra đường dẫn của chứng chỉ đó dựa trên chính sách tin cậy phía máy chủ.
- Mỗi bên cần xác minh bằng chứng sở hữu khóa riêng của peer theo giao thức.

## 2. Phân biệt chuỗi chứng chỉ và kho CA tin cậy

Hai khái niệm thường bị nhầm:

| Thành phần | Ai cung cấp hoặc quản lý? | Vai trò |
|---|---|---|
| Chuỗi chứng chỉ máy chủ (server certificate chain) | Máy chủ gửi trong quá trình bắt tay | Cung cấp chứng chỉ cuối và các chứng chỉ CA trung gian cần thiết để xây dựng đường dẫn |
| Kho CA tin cậy của máy khách | Máy khách hoặc tổ chức quản lý máy khách | Xác định trust anchor được chấp nhận khi xác minh máy chủ |
| Kho CA tin cậy cho client authentication | Máy chủ hoặc tổ chức quản lý dịch vụ | Xác định trust anchor được chấp nhận khi xác minh chứng chỉ máy khách |
| Kho khóa/danh tính của máy chủ | Đơn vị vận hành máy chủ | Giữ khóa riêng máy chủ và chứng chỉ tương ứng để máy chủ chứng minh danh tính |
| Kho khóa/danh tính của máy khách | Đơn vị quản lý máy khách | Giữ khóa riêng máy khách và chứng chỉ tương ứng để máy khách chứng minh danh tính |

**Chuỗi chứng chỉ là dữ liệu được trình bày; trust store là cấu hình xác định điều gì được tin cậy.** Máy chủ không thể tự làm cho chứng chỉ của mình đáng tin chỉ bằng cách gửi thêm một chứng chỉ root. Máy khách phải có trust anchor được cài đặt hoặc phê duyệt qua một kênh tin cậy độc lập.

Tương tự, máy khách gửi chuỗi chứng chỉ của mình không buộc máy chủ phải chấp nhận CA phát hành. Máy chủ cần có chính sách tin cậy riêng cho các danh tính máy khách được phép kết nối.

## 3. Chuẩn bị chuỗi chứng chỉ máy chủ

Một chuỗi phổ biến gồm:

1. **Chứng chỉ máy chủ (leaf/end-entity):** chứa danh tính máy chủ, khóa công khai và các thuộc tính sử dụng.
2. **Chứng chỉ CA trung gian:** chứng chỉ của CA đã ký chứng chỉ máy chủ; có thể cần nhiều cấp trung gian.
3. **Trust anchor:** CA gốc hoặc điểm tin cậy được máy khách cấu hình độc lập.

~~~text
Máy khách
  Kho CA tin cậy
       |
       v
    Root CA  <---------------- Trust anchor đã cài đặt
       |
       | ký
       v
Intermediate CA
       |
       | ký
       v
Server certificate <--------- Máy chủ gửi leaf
       |
       +---------------------- Máy chủ gửi intermediate
~~~

Trong cấu hình thông thường, máy chủ gửi chứng chỉ leaf cùng các chứng chỉ intermediate cần thiết. Root CA thường không cần gửi vì máy khách đã có trust anchor tương ứng. Gửi root không thể thay thế việc cài đặt root qua kênh tin cậy.

### Chứng chỉ intermediate phải đầy đủ

Nếu máy chủ bỏ sót một CA trung gian, máy khách có thể không xây dựng được đường dẫn dù chứng chỉ leaf được CA phát hành hợp lệ. Một số máy khách có thể đã lưu intermediate trong cache hoặc có cơ chế tìm chứng chỉ bổ sung, nhưng không nên phụ thuộc vào hành vi đó.

Máy chủ nên gửi đúng các intermediate cần thiết theo đường dẫn dự kiến. Không gửi một tập chứng chỉ dư thừa hoặc không liên quan, vì điều đó có thể làm quá trình xây dựng đường dẫn mơ hồ và gây khó khăn khi điều tra.

### Thứ tự chứng chỉ

Chuỗi thường được trình bày từ chứng chỉ leaf đến intermediate gần leaf, rồi đến các intermediate cấp cao hơn. Bên xác thực vẫn phải xây dựng và kiểm tra đường dẫn theo quan hệ issuer, chữ ký và chính sách; không nên chỉ tin thứ tự các chứng chỉ trong thông điệp.

### Kiểm tra chứng chỉ leaf máy chủ

Trước khi triển khai, cần xác nhận:

- SAN chứa tên DNS hoặc địa chỉ IP mà máy khách thực sự dùng để kết nối.
- Chứng chỉ còn trong thời hạn.
- Key Usage và Extended Key Usage cho phép xác thực máy chủ theo hồ sơ áp dụng.
- Thuật toán và tham số khóa đáp ứng chính sách.
- Chứng chỉ được ký bởi CA phù hợp và chuỗi có thể xây dựng tới trust anchor dự kiến.
- Khóa riêng tương ứng được giữ an toàn và máy chủ có thể sử dụng để tạo bằng chứng bắt tay.

Không dùng Subject CN như cách thay thế mặc định cho SAN khi xác minh tên máy chủ. Danh tính cần được so khớp theo quy tắc hiện hành của giao thức và chính sách.

## 4. Xây dựng kho CA chấp nhận chứng chỉ máy khách

Kho CA cho xác thực máy khách (client-authentication trust store) chứa hoặc tham chiếu các trust anchor mà máy chủ chấp nhận khi xây dựng đường dẫn từ chứng chỉ máy khách. Đây là một quyết định bảo mật: mỗi CA được thêm vào có thể trở thành nguồn phát hành danh tính được hệ thống chấp nhận trong phạm vi cấu hình.

Một kho CA được thiết kế tốt nên:

- Chỉ chứa CA được phê duyệt cho nhóm máy khách hoặc workload cần kết nối.
- Ưu tiên CA nội bộ hoặc CA chuyên biệt có phạm vi cấp phát rõ ràng khi hệ thống yêu cầu danh tính nội bộ.
- Có chủ sở hữu, lý do tin cậy, phạm vi sử dụng và thời hạn rà soát.
- Được phân phối qua quy trình quản trị đáng tin cậy.
- Có quy trình thêm, thay thế và loại bỏ trust anchor.
- Được tách theo môi trường, dịch vụ, tenant hoặc mức độ nhạy cảm khi cần.

Không nên đưa toàn bộ CA công khai hoặc toàn bộ CA doanh nghiệp vào trust store client chỉ vì việc đó giúp kết nối dễ thành công hơn. CA được tin cậy rộng hơn phạm vi cần thiết sẽ làm tăng số nguồn có thể phát hành chứng chỉ được máy chủ chấp nhận.

### Chọn CA dựa trên danh tính cần chấp nhận

Trước khi thêm CA, hãy trả lời:

1. Những tổ chức, nhóm thiết bị hoặc workload nào được phép kết nối?
2. CA nào được ủy quyền phát hành chứng chỉ cho các danh tính đó?
3. CA có chính sách xác minh danh tính phù hợp không?
4. Chứng chỉ do CA đó phát hành có thể chứa những SAN hoặc thuộc tính nào?
5. Có thể giới hạn phạm vi bằng Name Constraints, certificate policy hoặc kiểm tra ứng dụng không?
6. Ai phê duyệt việc thêm CA và ai chịu trách nhiệm rà soát?

Một CA nội bộ có thể phát hành chứng chỉ cho nhiều loại chủ thể. Nếu máy chủ chỉ cần chấp nhận chứng chỉ của một nhóm dịch vụ cụ thể, chỉ tin CA chưa đủ; cần thêm điều kiện về danh tính, hồ sơ, EKU và chính sách ứng dụng.

## 5. Trust store không phải kho khóa riêng

Một lỗi cấu hình phổ biến là nhầm kho chứa CA tin cậy với kho chứa khóa riêng của danh tính cục bộ.

| Kho | Chứa gì? | Dùng để làm gì? |
|---|---|---|
| Trust store | Chứng chỉ CA hoặc trust anchor được chấp nhận | Xác minh chứng chỉ do peer trình bày |
| Key store/identity store | Khóa riêng và chứng chỉ danh tính của chính thành phần | Chứng minh danh tính của thành phần với peer |
| Certificate chain bundle | Leaf và các intermediate liên quan | Trình bày đường dẫn cần thiết trong bắt tay |

Máy chủ mTLS có thể cần cả:

- Khóa riêng và chứng chỉ máy chủ để xác thực với máy khách.
- Trust store chứa CA được chấp nhận để xác minh chứng chỉ máy khách.

Máy khách mTLS cũng có thể cần cả:

- Khóa riêng và chứng chỉ máy khách để xác thực với máy chủ.
- Trust store chứa CA được chấp nhận để xác minh chứng chỉ máy chủ.

Hai kho này có mục đích, quyền truy cập và vòng đời khác nhau. Không nên đặt khóa riêng vào trust store hoặc coi việc cài một chứng chỉ CA vào kho danh tính là đủ để thiết lập niềm tin.

## 6. Máy chủ kiểm tra chuỗi chứng chỉ máy khách như thế nào?

Khi máy khách gửi chứng chỉ, máy chủ cần xây dựng đường dẫn từ leaf đến một trust anchor trong kho CA được cấu hình cho client authentication.

Các bước khái quát:

1. Phân tích chứng chỉ leaf và các intermediate máy khách gửi.
2. Xác định issuer và tìm chứng chỉ CA cấp trên phù hợp.
3. Dùng AKI/SKI và thông tin tên để hỗ trợ lựa chọn issuer; không coi chúng là bằng chứng tin cậy.
4. Xác minh chữ ký của từng chứng chỉ trong đường dẫn.
5. Kiểm tra Basic Constraints, Key Usage, giới hạn CA và các ràng buộc khác.
6. Xác minh đường dẫn kết thúc ở trust anchor được máy chủ chấp nhận.
7. Kiểm tra thời hạn, trạng thái thu hồi, thuật toán và chính sách chứng chỉ.
8. Kiểm tra mục đích client authentication theo EKU và hồ sơ.
9. Xác minh máy khách chứng minh quyền kiểm soát khóa riêng trong phiên TLS.
10. Ánh xạ danh tính đã xác minh sang quyền truy cập ứng dụng.

Máy khách có thể gửi leaf và intermediate, nhưng không thể tự chọn trust anchor của máy chủ. Trust anchor đến từ cấu hình của bên xác thực.

### EKU và Key Usage của chứng chỉ máy khách

Chứng chỉ máy khách dùng trong mTLS cần phù hợp với mục đích client authentication theo hồ sơ và chính sách. Thường cần xem xét:

- Key Usage có cho phép thao tác chữ ký cần thiết hay không.
- Extended Key Usage có cho phép TLS client authentication hay không.
- Các giới hạn tên hoặc chính sách có áp dụng cho CA trong đường dẫn không.
- Danh tính trong SAN hoặc thuộc tính được tổ chức quy định có thể ánh xạ đến một principal hợp lệ hay không.

Không nên chấp nhận mọi chứng chỉ từ một CA chỉ vì chữ ký hợp lệ. Một CA có thể phát hành chứng chỉ cho nhiều mục đích, và ứng dụng phải xác định chứng chỉ đang được dùng đúng vai trò.

## 7. CertificateRequest và danh sách CA được gợi ý

Trong TLS, máy chủ có thể gửi CertificateRequest để yêu cầu máy khách xác thực bằng chứng chỉ. Thông điệp có thể chứa thông tin về các CA được chấp nhận hoặc các gợi ý liên quan đến chứng chỉ phù hợp.

Thông tin CA trong CertificateRequest giúp máy khách chọn chứng chỉ có khả năng được máy chủ chấp nhận. Tuy nhiên, danh sách này:

- Không tự cài CA vào trust store của máy khách.
- Không chứng minh máy chủ thực sự tin một CA nếu phần xác minh phía máy chủ được cấu hình sai.
- Không thay thế kiểm tra đường dẫn, chữ ký, EKU và chính sách.
- Không phải danh sách quyền truy cập ứng dụng.

Máy khách có thể có nhiều chứng chỉ. Nó cần chọn chứng chỉ phù hợp với yêu cầu, danh tính đích, mục đích sử dụng và chính sách của tổ chức. Nếu không có chứng chỉ phù hợp, máy khách có thể gửi danh sách rỗng hoặc không hoàn thành xác thực theo cách được giao thức cho phép; máy chủ sẽ quyết định tiếp tục hay từ chối dựa trên chính sách.

## 8. Ánh xạ chứng chỉ máy khách sang danh tính ứng dụng

Xác minh đường dẫn chứng chỉ chỉ cho biết chứng chỉ được phát hành qua chuỗi CA được chấp nhận và đáp ứng các điều kiện xác minh. Ứng dụng vẫn phải xác định chứng chỉ đại diện cho tài khoản, dịch vụ hoặc thiết bị nào.

Các thuộc tính có thể dùng để ánh xạ:

- SAN URI hoặc định danh workload theo hồ sơ.
- SAN DNS cho một dịch vụ hoặc thiết bị có tên được quản lý.
- SAN email hoặc định danh người dùng nếu chính sách cấp phát cho phép.
- Subject hoặc thuộc tính tổ chức theo quy tắc đã được chuẩn hóa.
- Extension riêng của tổ chức, nếu có định nghĩa và kiểm tra rõ ràng.

Nên ưu tiên định danh ổn định, duy nhất và được xác minh theo quy trình cấp chứng chỉ. Tránh ánh xạ chỉ dựa trên chuỗi CN tùy ý hoặc một trường có thể bị nhiều chủ thể dùng trùng.

Sau khi ánh xạ, ứng dụng áp dụng phân quyền:

| Kết quả xác thực | Quyết định phân quyền ví dụ |
|---|---|
| Chứng chỉ thuộc dịch vụ báo cáo | Cho phép đọc dữ liệu báo cáo |
| Chứng chỉ thuộc dịch vụ thanh toán | Cho phép gọi API thanh toán trong phạm vi được cấp |
| Chứng chỉ thuộc thiết bị quản lý | Cho phép truy cập kênh quản trị thiết bị đã đăng ký |
| Chứng chỉ hợp lệ nhưng không ánh xạ được danh tính | Từ chối truy cập ứng dụng hoặc yêu cầu đăng ký bổ sung |

Không cấp quyền chỉ dựa trên việc chứng chỉ được CA tin cậy ký. Tin cậy CA và quyền nghiệp vụ là hai quyết định khác nhau.

## 9. Tách trust store theo dịch vụ và môi trường

Một tổ chức có thể có nhiều dịch vụ mTLS với nhóm máy khách khác nhau. Dùng chung một trust store lớn cho tất cả dịch vụ có thể khiến một CA được tin ở phạm vi này cũng được chấp nhận ở phạm vi khác.

Ví dụ:

~~~text
PKI của tổ chức
      |
      +-----------------------+
      |                       |
      v                       v
CA cho workload          CA cho thiết bị
      |                       |
      v                       v
Dịch vụ nội bộ A         Cổng quản lý thiết bị
Trust store A            Trust store B
      |                       |
Chấp nhận nhóm A         Chấp nhận nhóm thiết bị
~~~

Tách trust store có thể được thực hiện theo:

- Môi trường sản xuất, kiểm thử và phát triển.
- Dịch vụ hoặc nhóm API.
- Tenant hoặc tổ chức đối tác.
- Loại danh tính: workload, thiết bị, người dùng.
- Mức độ nhạy cảm và phạm vi quyền.

Mỗi trust store cần có chủ sở hữu, mục đích, danh sách CA được phê duyệt và quy trình cập nhật. Nếu một CA bị xâm phạm, việc phân tách giúp xác định phạm vi ảnh hưởng và loại bỏ trust anchor có mục tiêu hơn.

## 10. Thay đổi và xoay vòng CA tin cậy

CA có thể thay khóa, thay chứng chỉ, thay cấu trúc phân cấp hoặc ngừng hoạt động. Trust store vì thế cần được quản lý như một tài sản bảo mật có vòng đời.

Một quy trình thay đổi trust anchor có thể gồm:

1. Xác định CA hiện tại và lý do thay đổi.
2. Xác minh độc lập chứng chỉ CA mới và khóa công khai mới qua kênh quản trị tin cậy.
3. Đánh giá phạm vi danh tính mà CA mới được phép phát hành.
4. Phê duyệt thay đổi và xác định thời điểm chuyển tiếp.
5. Phân phối trust anchor mới tới các máy chủ cần xác minh client certificate.
6. Trong giai đoạn chuyển tiếp, chỉ tin đồng thời CA cũ và mới nếu có kế hoạch, giới hạn thời gian và đánh giá rủi ro rõ ràng.
7. Kiểm tra các máy khách đã được cấp chứng chỉ từ CA mới và xác minh đường dẫn hoạt động.
8. Loại bỏ CA cũ khi không còn chứng chỉ hoặc phụ thuộc hợp lệ cần dùng.
9. Ghi nhận kết quả, chủ sở hữu và bằng chứng kiểm toán.

Không nên xóa CA cũ quá sớm nếu vẫn còn máy khách hợp lệ dùng chứng chỉ do CA đó cấp. Cũng không nên giữ CA cũ vô thời hạn sau khi đã hết nhu cầu, vì trust anchor cũ tiếp tục mở rộng phạm vi chấp nhận.

### CA cũ bị xâm phạm

Nếu khóa CA phát hành chứng chỉ máy khách bị lộ, chỉ xóa chứng chỉ leaf của một máy khách không đủ. Máy chủ cần đánh giá và thu hồi trust đối với CA hoặc chứng chỉ CA bị ảnh hưởng, cập nhật trạng thái và có thể chuyển sang CA mới. Việc xử lý cần xét cấu trúc phân cấp, cross-signing và các trust anchor còn lại.

Nếu CA bị xâm phạm vẫn nằm trong trust store, máy chủ có thể tiếp tục chấp nhận chứng chỉ giả mạo được ký bằng khóa bị lộ. Thời gian phân phối thay đổi trust store vì vậy là một phần quan trọng của phản ứng sự cố.

## 11. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ gửi leaf certificate từ máy chủ | Máy khách thiếu intermediate để xây dựng đường dẫn | Gửi đầy đủ các intermediate cần thiết |
| Gửi root CA và cho rằng máy khách sẽ tự tin | Root được gửi qua cùng kết nối không tạo trust anchor | Phân phối root qua kênh quản trị tin cậy |
| Dùng trust store máy chủ cho xác thực client mà không rà soát | Có thể chấp nhận CA rộng hơn nhu cầu | Tạo trust store có phạm vi client authentication rõ ràng |
| Dùng một trust store cho mọi dịch vụ | Một CA có thể được chấp nhận ngoài phạm vi dự kiến | Tách theo dịch vụ, môi trường hoặc tenant |
| Nhầm trust store với kho khóa danh tính | Thiếu cấu hình một trong hai hướng xác thực | Quản lý trust anchor và khóa riêng/chứng chỉ cục bộ riêng biệt |
| Chấp nhận chứng chỉ chỉ vì CA nằm trong trust store | Bỏ qua EKU, danh tính, thu hồi và phân quyền | Kiểm tra toàn bộ đường dẫn và chính sách |
| Coi danh sách CA trong CertificateRequest là trust anchor | Nhầm gợi ý chọn chứng chỉ với cấu hình tin cậy | Duy trì trust store độc lập ở mỗi phía |
| Không kiểm tra SAN của chứng chỉ máy chủ | Có thể kết nối đến máy chủ có tên không phù hợp | So khớp tên đích với SAN |
| Không gửi intermediate của client | Máy chủ không xây dựng được đường dẫn | Client cung cấp chuỗi cần thiết theo yêu cầu |
| Tin CA đối tác mà không giới hạn danh tính | Đối tác có thể phát hành chứng chỉ cho principal ngoài phạm vi | Áp dụng profile, name constraint hoặc kiểm tra ánh xạ |
| Xóa CA cũ trước khi chuyển đổi xong | Máy khách hợp lệ bị từ chối | Có kế hoạch chuyển tiếp và kiểm kê chứng chỉ |
| Giữ CA cũ sau khi đã hết nhu cầu | Mở rộng phạm vi tin cậy không cần thiết | Rà soát và loại bỏ trust anchor đúng thời điểm |

## 12. Tình huống minh họa: dịch vụ chỉ chấp nhận workload nội bộ

Một dịch vụ dữ liệu yêu cầu mọi máy khách phải xác thực bằng mTLS. Tổ chức có một CA nội bộ chuyên cấp chứng chỉ cho workload. Máy chủ cần chấp nhận các dịch vụ đã đăng ký, nhưng không muốn chấp nhận mọi chứng chỉ do CA công khai hoặc CA doanh nghiệp khác phát hành.

Quy trình triển khai:

1. Nhóm PKI xác minh và phê duyệt root CA nội bộ chuyên cấp chứng chỉ workload.
2. Nhóm vận hành phân phối root certificate tới trust store client authentication của dịch vụ qua kênh quản trị đáng tin cậy.
3. Máy chủ được cấu hình trình leaf certificate cùng các intermediate cần thiết của chính nó.
4. Khi workload kết nối, máy chủ yêu cầu chứng chỉ máy khách.
5. Workload gửi leaf và intermediate tương ứng; nó chứng minh quyền kiểm soát khóa riêng trong phiên.
6. Máy chủ xây dựng đường dẫn tới root CA nội bộ, kiểm tra chữ ký, thời hạn, thu hồi, EKU và các ràng buộc.
7. Ứng dụng đọc định danh workload đã được xác minh và ánh xạ sang quyền API cụ thể.
8. Log ghi nhận principal, serial/fingerprint, kết quả xác minh và quyết định truy cập.

Nếu một workload không còn được phép truy cập, tổ chức có thể thu hồi chứng chỉ, vô hiệu hóa danh tính hoặc loại bỏ quyền ứng dụng theo quy trình. Nếu CA phát hành bị xâm phạm, tổ chức phải đánh giá trust anchor và chuyển đổi CA, không chỉ chặn một chứng chỉ leaf.

## 13. Checklist triển khai chuỗi máy chủ và kho CA cho mTLS

**Chuỗi máy chủ**

- [ ] Máy chủ có chứng chỉ leaf với SAN khớp tên mà máy khách sử dụng.
- [ ] Chứng chỉ còn hiệu lực và có mục đích xác thực máy chủ phù hợp.
- [ ] Khóa riêng máy chủ được bảo vệ và có thể tạo bằng chứng bắt tay.
- [ ] Máy chủ gửi đầy đủ intermediate cần thiết.
- [ ] Root CA được máy khách tin cậy qua kênh độc lập.
- [ ] Chuỗi đã được kiểm tra với các trust store và chính sách dự kiến.

**Kho CA chấp nhận chứng chỉ máy khách**

- [ ] Xác định rõ nhóm danh tính máy khách được phép kết nối.
- [ ] Chỉ thêm CA đã được phê duyệt cho phạm vi đó.
- [ ] Trust store client authentication được tách khỏi kho danh tính chứa khóa riêng.
- [ ] Có chính sách kiểm tra EKU, Key Usage, SAN, thời hạn, thu hồi và ràng buộc CA.
- [ ] Máy khách gửi đủ intermediate cần thiết để xây dựng đường dẫn.
- [ ] Có ánh xạ danh tính đã xác minh sang quyền ứng dụng.
- [ ] Trust store được tách theo dịch vụ, môi trường hoặc tenant khi cần.

**Vận hành và thay đổi**

- [ ] Có chủ sở hữu, quy trình phê duyệt và kiểm kê trust anchor.
- [ ] Có quy trình thêm, xoay vòng và loại bỏ CA.
- [ ] Có kế hoạch chuyển tiếp để không làm gián đoạn máy khách hợp lệ.
- [ ] Có quy trình khẩn cấp khi CA hoặc khóa bị xâm phạm.
- [ ] Có giám sát lỗi xây dựng đường dẫn và lỗi xác minh client certificate.
- [ ] Nhật ký không chứa khóa riêng hoặc bí mật xác thực.

## 14. Nguyên tắc cần nhớ

Trong mTLS, máy chủ trình chuỗi chứng chỉ của mình để máy khách xác minh; máy chủ đồng thời duy trì kho CA riêng để xác minh chứng chỉ máy khách. Chuỗi được trình bày cung cấp các chứng chỉ cần thiết để xây dựng đường dẫn, còn trust store xác định trust anchor mà bên xác thực chấp nhận. Hai hướng xác thực cần được thiết kế, phân phối và vận hành độc lập.

Một triển khai an toàn cần gửi đủ intermediate, cài trust anchor qua kênh đáng tin cậy, giới hạn CA được chấp nhận theo nhóm danh tính, kiểm tra mục đích và trạng thái chứng chỉ, rồi ánh xạ danh tính sang quyền ứng dụng. Quản lý trust store theo vòng đời giúp hệ thống duy trì kết nối hợp lệ mà vẫn kiểm soát được phạm vi tin cậy khi CA hoặc danh tính thay đổi.
