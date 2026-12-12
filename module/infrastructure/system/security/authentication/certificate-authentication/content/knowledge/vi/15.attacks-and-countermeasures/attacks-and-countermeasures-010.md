# Giả mạo header tại proxy hoặc tin cậy nhầm chứng chỉ từ CA ngoài phạm vi

Trong kiến trúc TLS kết thúc tại reverse proxy, API gateway hoặc bộ cân bằng tải, thành phần biên có thể xác minh chứng chỉ client rồi chuyển danh tính đã xác thực tới dịch vụ phía sau bằng HTTP header. Cách làm này chỉ an toàn khi backend biết chắc header đến từ proxy đáng tin cậy và proxy đã loại bỏ mọi giá trị tương tự do client tự gửi. Nếu backend nhận trực tiếp header do client kiểm soát, kẻ tấn công có thể giả mạo danh tính mà không cần sở hữu khóa riêng của chứng chỉ.

Một rủi ro liên quan xuất hiện khi hệ thống chấp nhận chứng chỉ từ bất kỳ CA nào có mặt trong kho tin cậy chung. CA đó có thể hợp lệ cho một mục đích khác nhưng không có thẩm quyền cấp chứng chỉ client cho dịch vụ nội bộ. Chữ ký và đường dẫn chứng nhận hợp lệ không tự chứng minh CA được phép cấp loại danh tính đang được sử dụng.

Bài học này phân tích hai lỗi ranh giới tin cậy trên và cách phòng vệ ở mức bảo mật hệ thống chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vì sao HTTP header mang thông tin chứng chỉ không tự trở thành bằng chứng xác thực.
- Mô tả cách giả mạo header xảy ra khi proxy và backend không có ranh giới tin cậy rõ ràng.
- Phân biệt CA được tin cậy nói chung với CA được phép cấp chứng chỉ cho một mục đích cụ thể.
- Thiết kế kiểm tra đường dẫn, mục đích chứng chỉ, danh tính và phạm vi CA.
- Bảo vệ kết nối proxy–backend, loại bỏ header không đáng tin và ngăn truy cập trực tiếp backend.
- Nhận diện các lỗi cấu hình, dấu hiệu tấn công và trường hợp cần kiểm thử.

## 1. Hai ranh giới tin cậy dễ bị nhầm

Hãy xét một dịch vụ có kiến trúc:

~~~text
CLIENT
  |
  | TLS / mTLS
  v
PROXY hoặc API GATEWAY
  |  - kết thúc TLS
  |  - xác minh chứng chỉ client
  |  - chuyển danh tính đã xác minh
  |
  | HTTP header + kết nối proxy-backend được bảo vệ
  v
BACKEND SERVICE
  |
  v
Tài nguyên và dữ liệu
~~~

Có hai câu hỏi phải được trả lời riêng:

1. **Ai đã xác thực client?** Nếu TLS kết thúc tại proxy, proxy là thành phần nhận chứng chỉ và thực hiện xác minh ở biên.
2. **Backend dựa vào đâu để tin danh tính được chuyển tiếp?** Backend phải xác thực proxy và bảo đảm chỉ proxy được phép tạo hoặc thay thế header danh tính.

Một header như **X-Forwarded-Client-Cert**, **X-SSL-Client-Cert** hoặc **X-Client-Cert** chỉ là dữ liệu HTTP. Tên header không chứng minh giá trị bên trong do proxy đáng tin tạo ra. Client có thể gửi một header cùng tên nếu proxy không loại bỏ hoặc ghi đè nó.

Ranh giới thứ hai nằm ở CA. Việc một CA có mặt trong trust store chỉ có nghĩa hệ thống có thể tin cậy CA đó theo một cấu hình nào đó. Nó không có nghĩa CA được phép cấp mọi loại chứng chỉ cho mọi ứng dụng. Xác minh đường dẫn chứng nhận phải gắn với mục đích, trust domain và profile được dịch vụ chấp nhận.

## 2. Giả mạo header danh tính tại proxy

### Header không phải bằng chứng mật mã

HTTP header có thể chứa tên chủ thể, issuer, serial, Subject Alternative Name, fingerprint hoặc thậm chí nội dung chứng chỉ. Những giá trị đó có thể hữu ích để chuyển tiếp thông tin sau khi proxy xác minh TLS. Tuy nhiên, bản thân header không chứng minh người gửi đã kiểm soát khóa riêng.

Kẻ tấn công có thể tự gửi yêu cầu như:

~~~http
GET /admin HTTP/1.1
Host: internal.example
X-Forwarded-Client-Cert: Subject="CN=platform-admin"
X-Authenticated-User: platform-admin
~~~

Đây là ví dụ minh họa một yêu cầu giả mạo. Nếu backend tin header mà không xác thực nguồn gửi, nó có thể gán yêu cầu cho platform-admin dù client chưa từng hoàn tất mTLS với chứng chỉ đó.

Không cần giả mạo chữ ký chứng chỉ để khai thác lỗi này. Kẻ tấn công chỉ cần kiểm soát dữ liệu header mà backend đang dùng làm căn cứ danh tính.

### Các điều kiện thường dẫn tới lỗ hổng

- Proxy giữ nguyên header cùng tên do client gửi.
- Proxy nối thêm giá trị mới vào giá trị cũ thay vì loại bỏ và tạo lại từ đầu.
- Backend tin header danh tính từ mọi địa chỉ mạng.
- Backend có thể được truy cập trực tiếp, bỏ qua proxy.
- Proxy và backend giao tiếp qua kênh không được xác thực.
- Có nhiều proxy nhưng không xác định proxy nào được phép tạo, sửa hoặc chuyển tiếp header.
- Backend lấy một trường tên dễ giả mạo như CN làm principal mà không kiểm tra nguồn và quy tắc ánh xạ.
- Các header trùng tên, khác chữ hoa/thường hoặc cách mã hóa khác nhau được các lớp xử lý không nhất quán.

### Ví dụ luồng tấn công

~~~text
Kẻ tấn công
    |
    | Gửi header danh tính giả
    v
Proxy cấu hình sai
    |
    | Giữ nguyên header do client gửi
    | hoặc nối thêm header xác thực
    v
Backend tin header
    |
    | Ánh xạ tên giả thành principal đặc quyền
    v
Truy cập trái phép
~~~

Một biến thể khác xảy ra khi proxy xác minh chứng chỉ nhưng backend vẫn có đường truy cập trực tiếp. Kẻ tấn công gọi thẳng backend và gửi header giả, tránh hoàn toàn bước xác minh chứng chỉ tại proxy.

### Tác động

Tùy quyền mà backend gắn với header, hậu quả có thể gồm:

- Mạo danh người dùng, thiết bị hoặc dịch vụ khác.
- Vượt qua xác thực mTLS ở lớp biên.
- Truy cập API nội bộ hoặc chức năng quản trị.
- Ghi log sai danh tính, làm sai lệch điều tra và kiểm toán.
- Gửi yêu cầu thay mặt chủ thể khác và tạo giao dịch không được ủy quyền.

## 3. Phòng vệ header ở proxy và backend

### Loại bỏ header do client cung cấp

Tại điểm vào đầu tiên mà tổ chức kiểm soát, proxy phải loại bỏ mọi header dành riêng để truyền danh tính đã xác thực. Sau đó, chỉ khi xác minh client thành công, proxy mới tạo header chuẩn của hệ thống.

Nguyên tắc xử lý:

1. Xác định danh sách header danh tính được tổ chức sử dụng.
2. Xóa mọi giá trị cùng tên do client gửi trước khi xử lý xác thực.
3. Xác minh chứng chỉ client và bằng chứng kiểm soát khóa riêng trong TLS.
4. Trích xuất các thuộc tính đã được profile cho phép.
5. Tạo đúng một biểu diễn header chuẩn từ kết quả xác minh.
6. Nếu xác thực thất bại hoặc không có chứng chỉ, không tạo header xác thực thành công.

Không nên nối header do client gửi với header do proxy tạo. Không nên giữ lại một phần giá trị cũ, vì backend có thể chọn nhầm giá trị theo thứ tự hoặc cách phân tích.

### Chuẩn hóa và từ chối dữ liệu mơ hồ

Proxy và backend cần thống nhất:

- Tên header chuẩn và cách xử lý chữ hoa/thường.
- Có cho phép nhiều giá trị hay không.
- Cách xử lý header trùng lặp.
- Cách mã hóa và giải mã giá trị chứng chỉ hoặc tên.
- Giới hạn kích thước và ký tự hợp lệ.
- Cách xử lý dấu phẩy, dấu nháy, dấu phân cách và khoảng trắng.

Nếu một request chứa nhiều giá trị danh tính mâu thuẫn, hệ thống nên từ chối hoặc đưa vào xử lý lỗi có kiểm soát. Không nên chọn giá trị đầu tiên, cuối cùng hoặc giá trị có quyền cao nhất.

### Backend chỉ tin proxy đã xác thực

Backend phải biết request đến từ proxy hoặc gateway nào được phép chuyển tiếp danh tính. Các biện pháp thường dùng gồm:

- Chỉ cho phép đường mạng từ proxy tới backend.
- Dùng TLS có xác thực hai chiều giữa proxy và backend.
- Xác thực danh tính proxy bằng chứng chỉ riêng, được giới hạn theo trust domain.
- Không công khai listener backend ra mạng không cần thiết.
- Xác minh danh tính proxy trước khi sử dụng header xác thực.
- Từ chối header danh tính nếu request đến từ nguồn không được phép.

Giới hạn mạng hữu ích nhưng không nên là căn cứ duy nhất. Kết nối proxy–backend cần có xác thực mật mã và cấu hình quyền rõ ràng.

### Chỉ một lớp chịu trách nhiệm tạo danh tính

Trong chuỗi nhiều proxy, phải chỉ định thành phần nào có thẩm quyền xác minh client và thành phần nào được phép chuyển tiếp kết quả. Các lớp trung gian phải bảo toàn tính toàn vẹn của dữ liệu, không tự nâng quyền hoặc tự thay danh tính.

Một mô hình an toàn có thể là:

~~~text
Client
  |
  v
Edge proxy: xác minh client certificate
  |  xóa header đầu vào, tạo header chuẩn
  |
  v
Internal proxy: chỉ chuyển tiếp header từ edge đã xác thực
  |
  v
Backend: xác thực proxy và chỉ nhận header từ đường tin cậy
~~~

Nếu một proxy trung gian không thể được tin cậy để bảo toàn header, cần xác thực lại client tại backend hoặc chuyển danh tính bằng một assertion có chữ ký và audience rõ ràng.

### Không chuyển tiếp nhiều dữ liệu hơn cần thiết

Chứng chỉ công khai không chứa khóa riêng, nhưng có thể chứa tên, địa chỉ email, tổ chức, mã thiết bị hoặc thông tin định danh nhạy cảm. Thay vì chuyển toàn bộ chứng chỉ qua nhiều lớp, chỉ chuyển các thuộc tính tối thiểu mà backend cần. Nếu cần chuyển toàn bộ chứng chỉ để backend tự xác minh, phải bảo vệ kênh và định nghĩa rõ trách nhiệm xác minh.

## 4. Tin cậy nhầm chứng chỉ từ CA ngoài phạm vi

### Trust store chung có thể quá rộng

Một máy chủ hoặc thư viện TLS có thể sử dụng trust store chứa CA công khai, CA doanh nghiệp, CA đối tác và CA thử nghiệm. Tập CA này có thể phù hợp để xác minh chứng chỉ máy chủ trên Internet, nhưng quá rộng nếu được dùng nguyên trạng để xác minh chứng chỉ client cho một API nội bộ.

Ví dụ, dịch vụ nội bộ chỉ muốn chấp nhận chứng chỉ client do CA thiết bị của tổ chức cấp. Nếu dịch vụ chấp nhận mọi CA trong trust store hệ điều hành, chứng chỉ từ một CA công khai hoặc CA đối tác có thể xây dựng được đường dẫn hợp lệ tới một trust anchor trong kho. Dịch vụ có thể vô tình tin chứng chỉ nằm ngoài miền danh tính được phép.

**Chữ ký hợp lệ và chuỗi hợp lệ không đồng nghĩa issuer có thẩm quyền cho mục đích cụ thể.**

### Các nguyên nhân cấu hình quá rộng

- Dùng cùng một trust store cho xác minh máy chủ Internet và xác minh client nội bộ.
- Tin toàn bộ CA gốc doanh nghiệp mà không giới hạn profile hoặc loại chủ thể.
- Thêm CA đối tác hoặc CA thử nghiệm vào kho chung để xử lý tạm một lỗi.
- Chỉ kiểm tra chứng chỉ có chuỗi tới một root bất kỳ.
- Chỉ kiểm tra issuer DN hoặc tên CA thay vì xác minh chữ ký và đường dẫn thực tế.
- Bỏ qua mục đích chứng chỉ, policy OID hoặc ràng buộc tên.
- Dùng cấu hình fallback sang một trust store rộng hơn khi kho riêng không xác minh được.
- Không rà soát CA sau khi hợp đồng, quan hệ đối tác hoặc môi trường thử nghiệm kết thúc.

## 5. Giới hạn CA theo mục đích và trust domain

### Tách tập CA cho từng mục đích

Nên xác định tập CA được phép theo loại kết nối và loại danh tính:

| Mục đích | Nguồn tin cậy phù hợp |
|---|---|
| Xác minh máy chủ Internet | Trust store máy chủ theo chính sách trình duyệt hoặc hệ điều hành |
| Xác minh client nội bộ | CA client nội bộ được phê duyệt |
| Xác minh thiết bị quản lý | CA thiết bị và profile thiết bị đã đăng ký |
| Xác minh dịch vụ giữa các tổ chức | CA đối tác hoặc trust domain riêng theo hợp đồng |
| Môi trường thử nghiệm | CA thử nghiệm tách biệt, không dùng cho production |

Việc tách có thể thực hiện bằng trust store riêng, trust policy riêng hoặc cấu hình xác minh chuyên biệt. Cần tránh để một thay đổi trong trust store dùng cho mục đích này vô tình mở rộng quyền tin cậy của mục đích khác.

### Kiểm tra đường dẫn tới đúng trust anchor

Bên xác minh cần xây dựng và xác minh đường dẫn chứng nhận tới một trust anchor được cho phép cho mục đích đang xét. Cần xem xét toàn bộ đường dẫn, không chỉ trường Issuer của chứng chỉ leaf.

Các kiểm tra cần có:

- Chữ ký từng chứng chỉ trong đường dẫn.
- Thời hạn và trạng thái thu hồi theo chính sách.
- Basic Constraints và quyền CA của chứng chỉ trung gian.
- Key Usage keyCertSign khi phần mở rộng Key Usage hiện diện.
- Name Constraints và path length khi áp dụng.
- Mục đích chứng chỉ và EKU theo profile client.
- Certificate Policies hoặc profile OID nếu tổ chức dùng chúng để phân biệt mức bảo đảm.
- Danh tính trong SAN hoặc thuộc tính được profile chỉ định.

Issuer DN có thể trùng hoặc được khai báo trong một chứng chỉ không đáng tin. Không được xác định CA chỉ bằng cách so sánh chuỗi tên issuer.

### EKU không thay thế allowlist CA

EKU clientAuth có thể cho biết chứng chỉ được dùng cho mục đích xác thực client theo profile. Tuy nhiên, EKU không tự chứng minh CA được phép cấp danh tính cho hệ thống cụ thể. Một CA bên ngoài có thể phát hành chứng chỉ clientAuth hợp lệ cho mục đích của nó, nhưng dịch vụ nội bộ vẫn không có nghĩa vụ chấp nhận CA đó.

Ngược lại, CA nằm trong allowlist cũng không làm mọi chứng chỉ do CA phát hành tự động hợp lệ. Chứng chỉ vẫn phải đáp ứng profile, mục đích, danh tính, thời hạn, trạng thái và các ràng buộc khác.

### Certificate Policies và Name Constraints

Certificate Policies có thể giúp phân biệt profile hoặc mức bảo đảm khi tổ chức định nghĩa rõ OID và quy tắc xử lý. Không được coi một OID không biết là quyền cao hoặc tự động chấp nhận mọi policy chỉ vì chữ ký hợp lệ.

Name Constraints có thể giới hạn phạm vi tên trong chứng chỉ cấp dưới. Chúng hữu ích để ràng buộc namespace, nhưng không thay thế kiểm tra CA được phép, EKU, danh tính và phân quyền ứng dụng. Một chứng chỉ có DNS name trong miền nội bộ không tự chứng minh nó thuộc dịch vụ được cấp quyền.

## 6. Tấn công qua CA ngoài phạm vi

Một kịch bản có thể diễn ra như sau:

~~~text
CA ngoài phạm vi phát hành chứng chỉ client
              |
              v
Chứng chỉ có chữ ký và thời hạn hợp lệ
              |
              v
Dịch vụ dùng trust store quá rộng
              |
              v
Đường dẫn tới một root được tin cậy
              |
              v
Dịch vụ không kiểm tra thẩm quyền CA/profile
              |
              v
Chấp nhận danh tính ngoài phạm vi
              |
              v
Ánh xạ sai principal hoặc cấp quyền sai
~~~

Kẻ tấn công có thể sử dụng chứng chỉ được cấp hợp lệ cho một hệ thống khác, hoặc khai thác quy trình cấp chứng chỉ của một CA không được phép cấp danh tính nội bộ. Nếu dịch vụ chỉ kiểm tra "chuỗi có hợp lệ không?" mà không kiểm tra "CA này có được phép cấp loại danh tính này cho dịch vụ này không?", chứng chỉ có thể vượt qua xác minh.

Không nhất thiết CA ngoài phạm vi đã bị xâm nhập. Lỗi có thể nằm hoàn toàn ở chính sách tin cậy quá rộng của bên xác minh.

### Tác động

- Chủ thể ngoài tổ chức có thể được coi là client nội bộ.
- Chứng chỉ cho môi trường thử nghiệm có thể được chấp nhận ở production.
- Chứng chỉ máy chủ hoặc chứng chỉ dùng cho mục đích khác có thể bị dùng sai vai trò.
- Dịch vụ có thể ánh xạ tên trùng sang principal nội bộ.
- Phạm vi truy cập của đối tác hoặc thiết bị có thể vượt quá hợp đồng và chính sách.

## 7. Phòng vệ kết hợp: xác minh chứng chỉ trước, rồi ánh xạ danh tính

Quy trình xác thực client nên bao gồm nhiều lớp:

1. Xác minh đường dẫn tới trust anchor được phép cho endpoint và mục đích.
2. Kiểm tra CA và profile có thẩm quyền cấp loại chứng chỉ đó.
3. Kiểm tra thời hạn, trạng thái thu hồi và các ràng buộc của đường dẫn.
4. Kiểm tra EKU, Key Usage và thuật toán phù hợp với xác thực client.
5. Xác minh bằng chứng kiểm soát khóa riêng trong TLS.
6. Trích xuất định danh theo trường được profile phê duyệt.
7. Kết hợp trust domain, loại định danh và giá trị để ánh xạ duy nhất tới principal.
8. Tra cứu trạng thái hiện tại của principal và áp dụng phân quyền.

Không nên lấy CN, OU hoặc một header tên người dùng rồi bỏ qua các bước xác minh nguồn. Một chứng chỉ hợp lệ về mật mã nhưng ngoài phạm vi vẫn phải bị từ chối.

### Ví dụ chính sách chấp nhận

~~~text
Endpoint: internal-service
Client authentication: required
Allowed trust domain: internal-device-ca
Allowed profile: managed-device-client
Required purpose: clientAuth
Required identity: registered device identifier
Revocation policy: enforced
Header identity source: authenticated edge proxy only
Backend access: mutually authenticated proxy connection
Ambiguous or missing identity: reject
~~~

Đây là mô hình chính sách minh họa, không phải cấu hình của một sản phẩm cụ thể. Giá trị trust domain và profile phải được xác định theo hệ thống thực tế.

## 8. Bảo vệ header được chuyển tiếp

Nếu proxy cần chuyển danh tính tới backend, cần thiết kế hợp đồng dữ liệu rõ ràng.

### Chỉ tạo header sau xác thực thành công

Header danh tính chỉ được tạo khi:

- Proxy đã yêu cầu chứng chỉ theo chính sách.
- Chứng chỉ đã vượt qua kiểm tra đường dẫn và profile.
- Client đã chứng minh kiểm soát khóa riêng.
- Danh tính đã được ánh xạ hoặc xác nhận theo quy tắc.

Nếu không có chứng chỉ, xác thực thất bại hoặc danh tính mơ hồ, proxy không được tạo header thành công giả. Backend cần phân biệt request không có danh tính đã xác thực với request đã xác thực.

### Xác thực proxy với backend

Backend nên chỉ nhận danh tính chuyển tiếp trên một kết nối từ proxy được phép. Dùng mTLS giữa proxy và backend giúp backend xác minh danh tính proxy, còn proxy xác minh backend. Chứng chỉ của proxy cần có profile riêng và quyền truy cập được giới hạn.

Không nên chỉ tin địa chỉ IP hoặc một header khác do cùng proxy chuyển tiếp. Nếu backend có thể được truy cập trực tiếp từ mạng người dùng hoặc mạng đối tác, header có thể bị giả mạo ở đường đi khác.

### Cân nhắc assertion có chữ ký

Trong hệ thống nhiều lớp hoặc nhiều miền tin cậy, có thể dùng một assertion có chữ ký để chuyển danh tính. Assertion cần ràng buộc:

- Issuer là proxy hoặc dịch vụ xác thực được chỉ định.
- Audience là backend hoặc dịch vụ đích cụ thể.
- Thời hạn ngắn và thời điểm phát hành.
- Định danh chủ thể và mức xác thực đã thực hiện.
- Mã chống phát lại hoặc định danh phiên khi cần.
- Chữ ký được backend xác minh bằng khóa của issuer đã cấu hình.

Assertion có chữ ký giúp bảo vệ tính toàn vẹn và nguồn gốc khi chuyển qua nhiều thành phần, nhưng không loại bỏ yêu cầu xác minh proxy, kiểm soát audience, thời hạn và phân quyền.

### Tránh tin header từ backend khác

Nếu một dịch vụ phía sau lại chuyển tiếp header cho dịch vụ tiếp theo, phải xác định nó có quyền chuyển tiếp danh tính hay không. Không phải mọi backend đã xác thực đều được phép tạo lại header danh tính. Quyền phát hành assertion hoặc header cần được giới hạn theo vai trò và phạm vi.

## 9. Rà soát cấu hình CA và proxy

Một quy trình rà soát có thể chia thành các nhóm:

### Rà soát trust store

- Xác định trust store nào dùng cho xác minh máy chủ và trust store nào dùng cho xác minh client.
- Liệt kê CA được phép cấp từng loại danh tính.
- Loại bỏ CA thử nghiệm, CA hết nhu cầu hoặc CA ngoài hợp đồng khỏi phạm vi production.
- Kiểm tra CA trung gian và cross-sign có thể tạo đường dẫn thay thế ngoài dự kiến.
- Kiểm tra fallback path hoặc fallback trust store.
- Xác nhận profile, EKU, policy OID và Name Constraints được xử lý đúng.

### Rà soát proxy

- Xác định chính xác nơi TLS kết thúc.
- Xác định thành phần nào xác minh chứng chỉ client.
- Liệt kê tất cả header danh tính được dùng.
- Xác nhận header đầu vào cùng tên luôn bị loại bỏ.
- Xác nhận proxy chỉ tạo header sau xác thực thành công.
- Kiểm tra xử lý header trùng lặp và giá trị mơ hồ.
- Bảo vệ kết nối proxy–backend bằng xác thực mật mã.
- Chặn truy cập trực tiếp backend ngoài các đường được phê duyệt.

### Rà soát phân quyền

- Ánh xạ định danh theo trust domain, profile và trường được phê duyệt.
- Không dùng tên hiển thị làm khóa duy nhất.
- Kiểm tra trạng thái principal và quyền hiện hành.
- Không suy ra quyền quản trị chỉ từ một thuộc tính trong chứng chỉ.
- Ghi nhận nguồn danh tính và lý do cho phép/từ chối.

## 10. Kiểm thử bảo mật

Kiểm thử phải chứng minh rằng header giả và chứng chỉ ngoài phạm vi không thể vượt qua ranh giới tin cậy.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Client gửi header danh tính giả nhưng không có chứng chỉ | Proxy xóa header; backend không xác thực client |
| Client gửi header giả cùng lúc với chứng chỉ hợp lệ của principal khác | Proxy ghi đè bằng danh tính từ chứng chỉ đã xác minh; không giữ giá trị giả |
| Client gửi hai header danh tính mâu thuẫn | Request bị từ chối hoặc chuẩn hóa theo quy tắc an toàn đã định |
| Gọi trực tiếp backend từ mạng client | Kết nối bị chặn hoặc backend từ chối do proxy chưa được xác thực |
| Proxy không có chứng chỉ proxy-backend hợp lệ | Backend từ chối kết nối |
| Chứng chỉ client có chuỗi hợp lệ tới CA công khai ngoài allowlist | Từ chối |
| Chứng chỉ từ CA được phép nhưng sai EKU/profile | Từ chối |
| Chứng chỉ đã hết hạn hoặc bị thu hồi | Từ chối theo chính sách |
| Chứng chỉ có tên trùng nhưng từ trust domain khác | Không ánh xạ sang principal nội bộ |
| Chứng chỉ hợp lệ nhưng principal bị khóa | Từ chối truy cập |
| Header có ký tự phân cách hoặc mã hóa bất thường | Từ chối hoặc xử lý theo quy tắc chuẩn hóa đã kiểm thử |
| Proxy trung gian cố thay đổi danh tính | Backend phát hiện nguồn không được phép hoặc assertion không hợp lệ |

### Kiểm thử đường dẫn chứng nhận thay thế

Khi có nhiều CA trung gian, cross-sign hoặc trust anchor, cần kiểm tra các đường dẫn mà thư viện xác minh có thể xây dựng. Một chứng chỉ có thể dẫn tới nhiều đường dẫn; không nên giả định chỉ có một đường dẫn dựa trên issuer hiển thị.

Kiểm tra rằng mọi đường dẫn được chấp nhận đều kết thúc tại trust anchor được phép và đáp ứng profile. Nếu một đường dẫn khác dẫn tới CA ngoài phạm vi nhưng vẫn được chấp nhận do trust store chung, cần giới hạn cấu hình hoặc tách trust domain.

## 11. Giám sát và phát hiện

Các sự kiện hữu ích để phát hiện sai cấu hình hoặc tấn công:

- Request từ client chứa header danh tính trước khi proxy xác thực.
- Header danh tính trùng lặp hoặc có nhiều giá trị mâu thuẫn.
- Backend nhận header xác thực từ nguồn không phải proxy được phép.
- Kết nối trực tiếp tới backend bị từ chối.
- Chứng chỉ client có issuer hoặc trust anchor ngoài allowlist.
- Chứng chỉ đúng CA nhưng sai profile, EKU hoặc định danh.
- Đường dẫn chứng nhận thay đổi do intermediate hoặc cross-sign mới.
- Tỷ lệ xác thực client tăng hoặc giảm bất thường.
- Nhiều principal khác nhau được ánh xạ từ cùng một định danh.
- Request đặc quyền xuất hiện từ một trust domain không dự kiến.

Nhật ký nên ghi nhận nguồn kết nối, danh tính proxy, tham chiếu chứng chỉ, trust anchor, profile, principal sau ánh xạ và quyết định phân quyền. Không ghi khóa riêng hoặc bí mật phiên. Dữ liệu log cần được bảo vệ để kẻ tấn công không thể sửa lịch sử xác thực.

## 12. Ứng phó khi phát hiện giả mạo hoặc tin cậy sai CA

Khi có dấu hiệu giả mạo header hoặc chứng chỉ ngoài phạm vi được chấp nhận:

1. Xác định endpoint, proxy, backend và đường kết nối có thể bị ảnh hưởng.
2. Tạm thời vô hiệu hóa đường truy cập trực tiếp backend hoặc header danh tính không được bảo vệ.
3. Chuyển sang xác thực proxy–backend bằng mTLS hoặc cơ chế assertion đã xác minh nếu kiến trúc hỗ trợ.
4. Loại bỏ header do client gửi và bảo đảm proxy ghi đè từ kết quả xác thực.
5. Thu hẹp trust store của client authentication về đúng CA và profile được phép.
6. Rà soát các chứng chỉ đã được chấp nhận từ CA ngoài phạm vi và các principal được ánh xạ.
7. Thu hồi hoặc vô hiệu hóa chứng chỉ, phiên và quyền bị ảnh hưởng theo quy trình.
8. Kiểm tra log để xác định yêu cầu trái phép và tác động dữ liệu.
9. Sửa cấu hình, kiểm thử lại các trường hợp giả mạo, bypass và alternate path.
10. Ghi nhận nguyên nhân gốc và cập nhật quy trình quản trị CA, proxy, trust store.

Không nên chỉ xóa một header khỏi request mẫu rồi kết luận đã khắc phục. Cần kiểm tra tất cả listener, proxy, đường dự phòng, backend và các biến thể tên header đang được ứng dụng sử dụng.

## 13. Những lỗi thường gặp

- **Tin header vì tên có chữ Client-Cert:** header vẫn là dữ liệu HTTP có thể bị client tự gửi.
- **Chỉ nối thêm header xác thực:** giá trị giả cũ có thể vẫn tồn tại và backend có thể chọn sai.
- **Không chặn truy cập trực tiếp backend:** kẻ tấn công có thể bỏ qua proxy xác minh.
- **Chỉ dựa vào IP của proxy:** không xác minh mật mã nguồn tạo danh tính.
- **Tin mọi CA trong trust store:** CA được tin cậy cho mục đích khác có thể không có thẩm quyền cấp client identity.
- **Chỉ kiểm tra issuer DN:** tên issuer không chứng minh đường dẫn và thẩm quyền cấp phát.
- **Chỉ kiểm tra EKU clientAuth:** EKU không thay thế allowlist CA và profile.
- **Dùng chung trust store máy chủ và client:** mở rộng phạm vi CA cho xác thực client ngoài dự kiến.
- **Bỏ qua cross-sign hoặc đường dẫn thay thế:** một đường dẫn khác có thể dẫn tới trust anchor không được phép.
- **Ánh xạ principal chỉ bằng CN hoặc OU:** thuộc tính có thể trùng, lỗi thời hoặc không được CA xác minh.
- **Tin proxy trung gian bất kỳ:** mọi hop có quyền sửa danh tính phải được xác định và xác thực.
- **Không đồng bộ thu hồi và phiên:** chứng chỉ bị thu hồi nhưng session hoặc token cũ vẫn có thể tiếp tục truy cập.

## 14. Bài tập tự kiểm tra

1. Một backend nhận X-Forwarded-Client-Cert và cấp quyền quản trị dựa trên Subject trong header. Hãy mô tả cách client không có chứng chỉ có thể lợi dụng cấu hình này nếu proxy không xóa header đầu vào.
2. Thiết kế thứ tự xử lý tại proxy để bảo đảm header do client gửi không thể ghi đè danh tính đã xác minh.
3. Vì sao backend cần xác thực proxy bằng mTLS hoặc cơ chế tương đương ngay cả khi firewall chỉ cho phép địa chỉ IP của proxy?
4. Một dịch vụ dùng trust store hệ điều hành để xác minh chứng chỉ client nội bộ. Chứng chỉ từ CA công khai có chuỗi hợp lệ và EKU clientAuth. Vì sao dịch vụ vẫn có thể phải từ chối?
5. Xây dựng chính sách allowlist CA và profile cho ba nhóm: người dùng nội bộ, thiết bị quản lý và dịch vụ đối tác.
6. Một chứng chỉ có thể xây dựng hai đường dẫn do cross-sign; một đường dẫn kết thúc tại CA được phép, đường còn lại tại CA ngoài phạm vi. Nêu cách kiểm tra và giới hạn kết quả xác minh.
7. Trong kiến trúc nhiều proxy, xác định thành phần nào được phép tạo header danh tính và cách backend kiểm tra tính toàn vẹn của dữ liệu qua từng hop.
8. Lập ma trận kiểm thử gồm header giả, header trùng, truy cập thẳng backend, CA ngoài allowlist, sai EKU, chứng chỉ bị thu hồi và principal bị khóa.

## Kết luận

Giả mạo header tại proxy xảy ra khi backend tin dữ liệu danh tính mà client có thể tự gửi hoặc khi đường truy cập bỏ qua proxy xác minh. Phòng vệ cần loại bỏ header đầu vào, chỉ tạo header sau khi xác thực chứng chỉ thành công, xác thực proxy với backend và giới hạn mọi hop có quyền chuyển tiếp danh tính. Tin cậy nhầm CA xảy ra khi trust store quá rộng hoặc hệ thống chỉ kiểm tra chuỗi mà không kiểm tra thẩm quyền CA cho mục đích cụ thể. Xác minh client cần gắn với trust domain, profile, EKU, đường dẫn, định danh và trạng thái hiện tại. Chỉ khi cả nguồn chứng chỉ và nguồn header đều được xác thực đúng phạm vi, backend mới có cơ sở dùng danh tính đó cho quyết định phân quyền.
