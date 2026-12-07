# So sánh kiểm thử hộp trắng, hộp đen và hộp xám

Trong kiểm thử bảo mật, cùng một ứng dụng có thể được đánh giá từ ba góc nhìn khác nhau: người kiểm thử nhìn thấy mã nguồn và cấu trúc bên trong (**hộp trắng**), chỉ tương tác với giao diện bên ngoài (**hộp đen**), hoặc được cung cấp một phần thông tin nội bộ (**hộp xám**). Ba cách tiếp cận này trả lời câu hỏi **người kiểm thử biết gì về hệ thống và có quyền tiếp cận đến đâu**. Chúng bổ sung cho nhau để phát hiện lỗ hổng trước và sau khi ứng dụng chạy.

Bài học thuộc mô-đun **DEVSECOPS_SAST_DAST**, tập trung phân biệt **SAST** (Static Application Security Testing — phân tích bảo mật tĩnh) với **DAST** (Dynamic Application Security Testing — kiểm thử bảo mật động), chọn phương pháp theo loại rủi ro, đánh giá kết quả và đưa các kiểm tra phù hợp vào CI/CD. Sau bài học, bạn có thể:

- Phân biệt hộp trắng, hộp đen, hộp xám theo dữ liệu đầu vào, mức độ hiểu biết, ưu thế và giới hạn.
- Giải thích vì sao **hộp trắng không đồng nghĩa hoàn toàn với SAST** và **hộp đen không đồng nghĩa hoàn toàn với DAST**.
- Thiết kế kiểm thử cho một API từ ba góc nhìn, diễn giải bằng chứng và nhận diện cảnh báo sai.
- Ghép Semgrep, CodeQL và OWASP ZAP vào một quy trình kiểm thử bảo mật có phạm vi và điều kiện dừng rõ ràng.

## 1. Hiểu đúng “hộp” trong kiểm thử phần mềm

“Hộp” là hình ảnh ẩn dụ cho hệ thống cần kiểm thử. Sự khác biệt cốt lõi nằm ở **những gì người kiểm thử được biết và sử dụng** khi thiết kế phép thử, chứ không đơn thuần nằm ở tên công cụ.

### 1.1. Kiểm thử hộp trắng (white-box testing)

**Hộp trắng** nghĩa là người kiểm thử có thể xem nội bộ hệ thống, chẳng hạn mã nguồn, sơ đồ kiến trúc, luồng dữ liệu, cấu hình, mô hình phân quyền, câu truy vấn và các điều kiện rẽ nhánh.

Ví dụ, khi xem một hàm xử lý API, người kiểm thử có thể lần theo dữ liệu từ tham số người dùng đến câu truy vấn SQL, hoặc thấy một nhánh xử lý không kiểm tra quyền sở hữu trước khi trả về tài liệu. Từ hiểu biết này, họ viết phép thử nhắm trúng nhánh rủi ro và xác định nguyên nhân ngay trong mã.

**Ưu điểm:** phát hiện sớm lỗi triển khai; phân tích được đường đi dữ liệu và các nhánh hiếm; kết quả thường kèm vị trí sửa rõ ràng; thuận tiện tích hợp vào lúc lập trình và pull request.

**Giới hạn:** cần quyền truy cập và khả năng hiểu nội bộ; mã nguồn không mô tả đầy đủ cấu hình thực tế, proxy, hạ tầng, quyền vận hành hay tương tác giữa dịch vụ; có thể phát sinh cảnh báo với đường đi không thể khai thác thực tế. Ngay cả khi có mã nguồn, người kiểm thử vẫn có thể bỏ sót yêu cầu nghiệp vụ.

Ví dụ hoạt động hộp trắng: đọc/review mã, phân tích luồng dữ liệu với CodeQL, quét mã bằng Semgrep, kiểm thử đơn vị có chủ đích dựa vào các nhánh nguồn, kiểm tra cấu hình trong kho mã.

### 1.2. Kiểm thử hộp đen (black-box testing)

**Hộp đen** nghĩa là người kiểm thử quan sát hệ thống thông qua đầu vào và đầu ra được phép sử dụng, không dựa vào mã nguồn hoặc cấu trúc triển khai nội bộ. Họ gửi yêu cầu HTTP, thao tác qua trình duyệt, quan sát phản hồi, trạng thái phiên và những hành vi lộ ra bên ngoài.

Ví dụ, với trang đăng nhập, người kiểm thử thử các trường hợp tài khoản hợp lệ/không hợp lệ, phiên hết hạn hoặc thiếu cookie, rồi đối chiếu hành vi thực tế với yêu cầu bảo mật. Với API, họ kiểm tra liệu hai tài khoản khác nhau có truy cập được tài nguyên của nhau hay không.

**Ưu điểm:** phản ánh hành vi của ứng dụng **đang chạy**; có thể kiểm tra hệ thống khi không được chia sẻ mã nguồn; dễ phát hiện cấu hình HTTP sai, lỗi xác thực, thông tin nhạy cảm bị lộ trong phản hồi, hoặc khác biệt giữa thiết kế và triển khai.

**Giới hạn:** khó suy ra chính xác dòng mã gây lỗi; phạm vi quét phụ thuộc khả năng khám phá endpoint và trạng thái phiên; khó kiểm tra nhánh không tiếp cận được; thường cần môi trường kiểm thử, dữ liệu mẫu và biện pháp ngăn các thao tác phá hủy dữ liệu. Một phản hồi “không thấy lỗi” **không** chứng minh mã nguồn an toàn.

Ví dụ hoạt động hộp đen: thăm dò luồng nghiệp vụ qua giao diện, kiểm thử API với tài khoản thử nghiệm, quét ứng dụng chạy bằng OWASP ZAP, kiểm tra HTTP security headers hoặc cách quản lý phiên.

### 1.3. Kiểm thử hộp xám (gray-box testing)

**Hộp xám** nằm giữa hai mức trên. Người kiểm thử chỉ biết **một phần** cấu trúc hoặc được cấp một số khả năng đặc biệt, ví dụ tài liệu OpenAPI, tài khoản có các vai trò khác nhau, sơ đồ thành phần, mô hình dữ liệu giản lược hoặc thông tin về luồng xác thực. Họ vẫn kiểm tra hành vi từ các giao diện chạy thực tế.

Ví dụ, đội kiểm thử được cấp hai tài khoản thử nghiệm (nhân viên và quản trị), danh sách endpoint từ OpenAPI và mô tả “mỗi khách hàng chỉ được đọc hóa đơn của mình”, nhưng không có toàn bộ mã nguồn. Thông tin này giúp họ tạo phép thử phân quyền có mục tiêu, thay vì chỉ quét ngẫu nhiên.

**Ưu điểm:** tập trung nhanh vào luồng quan trọng; kiểm tra tốt phân quyền theo vai trò, phiên đăng nhập và quan hệ tài nguyên; đối chiếu được tài liệu thiết kế với hành vi thực tế.

**Giới hạn:** kết quả bị giới hạn bởi phần thông tin được cung cấp; sơ đồ và tài liệu có thể lỗi thời; người kiểm thử có thể vô tình giả định thiết kế là đúng và bỏ sót đường đi không được tài liệu hóa.

> Hộp xám **không phải** một tỷ lệ cố định “50% có mã nguồn”. Hai nhóm kiểm thử có thể cùng gọi là hộp xám nhưng nhận các mức truy cập rất khác nhau; cần ghi rõ thông tin được cấp trong kế hoạch kiểm thử.

## 2. Bảng so sánh ba cách tiếp cận

| Tiêu chí | Hộp trắng | Hộp đen | Hộp xám |
|---|---|---|---|
| Hiểu biết nội bộ | Cao: mã nguồn, cấu hình, kiến trúc | Không dựa vào thông tin nội bộ | Một phần: tài liệu API, vai trò, luồng, cấu trúc chọn lọc |
| Góc nhìn chính | Cách hệ thống được xây dựng | Hành vi hệ thống từ bên ngoài | Hành vi bên ngoài với tri thức chọn lọc |
| Đầu vào điển hình | Repository, dependency, cấu hình, sơ đồ luồng dữ liệu | URL, giao diện, HTTP request/response | URL, tài khoản test, OpenAPI, mô hình quyền, đôi khi mã một phần |
| Lỗi thường nổi bật | Luồng dữ liệu không an toàn, API nguy hiểm, secret trong mã, nhánh thiếu kiểm tra | Lỗi hành vi khi chạy, cấu hình HTTP/TLS, dữ liệu lộ, kiểm soát truy cập sai | Lỗi phân quyền theo vai trò/đối tượng, luồng đăng nhập và phiên, sai lệch thiết kế–thực tế |
| Khả năng chỉ ra dòng mã | Thường tốt | Thường hạn chế | Tùy phạm vi nội bộ được chia sẻ |
| Khả năng thấy cấu hình triển khai | Chỉ phần đã được cung cấp | Tốt đối với hành vi bộc lộ ra ngoài | Tốt hơn nếu được cấp cả sơ đồ triển khai |
| Chi phí chuẩn bị | Cần mã và người hiểu hệ thống | Cần môi trường đang chạy, dữ liệu, phạm vi phép thử | Cần môi trường đang chạy và phối hợp cung cấp ngữ cảnh |
| Điểm mù điển hình | Môi trường runtime khác mã phân tích; nhận định sai đường khai thác | Endpoint/nhánh không khám phá được; không biết nguyên nhân | Phụ thuộc độ đầy đủ và độ mới của ngữ cảnh |
| Thời điểm thuận lợi | Khi viết mã, code review, pull request | Sau deploy vào test/staging, trước phát hành, kiểm tra định kỳ | Kiểm tra tích hợp, nghiệp vụ, phân quyền trên test/staging |
| Ví dụ công cụ/hoạt động | Semgrep, CodeQL, source review, unit test | ZAP thăm dò ứng dụng, kiểm thử thủ công qua HTTP | ZAP với tài khoản và API spec, kiểm thử API theo ma trận quyền |

Các công cụ trong bảng là **ví dụ ứng dụng**, không phải ranh giới bất biến. Một người có mã nguồn vẫn có thể dùng ZAP để làm kiểm thử động từ góc nhìn hộp trắng; một người chỉ có đặc tả API có thể kiểm tra hộp xám mà không chạy SAST.

## 3. Hộp trắng/đen/xám khác trục với SAST/DAST

Hai nhóm khái niệm trả lời **hai câu hỏi khác nhau**:

- **Hộp trắng / hộp đen / hộp xám:** người kiểm thử **biết và truy cập được những gì**?
- **SAST / DAST:** công cụ hoặc phép kiểm tra **phân tích hiện vật tĩnh hay tương tác với ứng dụng đang chạy**?

**SAST** phân tích mã nguồn, mã biên dịch hoặc hiện vật tĩnh mà không cần chạy toàn bộ ứng dụng để quan sát phản hồi. Vì thế, SAST **thường thuộc góc nhìn hộp trắng**. Tuy nhiên, một phép kiểm thử hộp trắng cũng có thể chạy chương trình, như unit test, fuzzing có hiểu biết mã nguồn, instrumentation hoặc kiểm thử tích hợp dựa trên nhánh mã. Chúng không mặc nhiên là SAST.

**DAST** gửi đầu vào và quan sát ứng dụng trong lúc chạy, nên **thường được triển khai theo hộp đen**. Nếu có thêm tài khoản, đặc tả API, mô hình phân quyền hoặc mã nguồn để xác định luồng kiểm thử thì hoạt động DAST có thể mang tính **hộp xám hoặc hộp trắng**.

| Tình huống | Góc nhìn theo mức truy cập | Kỹ thuật |
|---|---|---|
| CodeQL đọc source code, lần theo dữ liệu từ request đến hàm nguy hiểm | Hộp trắng | SAST |
| Semgrep phân tích commit trong pull request | Hộp trắng | SAST |
| ZAP quét URL staging khi chỉ biết địa chỉ công khai | Hộp đen | DAST |
| ZAP được cấu hình đăng nhập, nhập OpenAPI và chạy với tài khoản test | Hộp xám | DAST |
| Kỹ sư đọc mã, sau đó gửi HTTP request để kiểm chứng nhánh nghi vấn | Hộp trắng kết hợp kiểm thử hành vi | Review mã + DAST/kiểm thử thủ công |
| Unit test gọi hàm phân quyền sau khi xem chi tiết triển khai | Hộp trắng | Kiểm thử động cấp mã, **không phải SAST** |

Sơ đồ sau mô tả hai chiều độc lập:

~~~mermaid
flowchart TB
    A["Mức độ hiểu biết / quyền truy cập"]
    A --> W["Hộp trắng: thấy nội bộ"]
    A --> G["Hộp xám: biết một phần"]
    A --> B["Hộp đen: chỉ giao diện ngoài"]
    C["Cách kiểm tra"]
    C --> S["SAST: phân tích mã/hiện vật tĩnh"]
    C --> D["DAST: tương tác ứng dụng đang chạy"]
    W -. "thường dùng" .-> S
    B -. "thường dùng" .-> D
    G -. "có thể dùng" .-> D
    W -. "có thể kiểm thử động" .-> D
~~~

**Quy tắc chọn đúng:** muốn biết “phần này có đường dữ liệu nguy hiểm trong code không?” → bắt đầu bằng SAST/review mã. Muốn biết “phiên bản đã triển khai có thực sự cho phép hành vi nguy hiểm không?” → kiểm thử động. Muốn đánh giá tác động nghiệp vụ hoặc ma trận quyền → cung cấp ngữ cảnh thích hợp cho kiểm thử hộp xám và xác minh bằng nhiều tài khoản.

## 4. Ví dụ xuyên suốt: API xem hóa đơn

Giả sử dịch vụ web có endpoint **GET /api/invoices/{id}**. Yêu cầu nghiệp vụ: mỗi khách hàng chỉ được xem hóa đơn thuộc tài khoản của họ. Hệ thống đã xác thực người gửi request nhưng lập trình viên quên kiểm tra quyền đối với hóa đơn cụ thể.

Đoạn Python sau chỉ minh họa lỗ hổng:

~~~python
@app.get("/api/invoices/<invoice_id>")
@login_required
def get_invoice(invoice_id):
    invoice = repository.find_invoice(invoice_id)
    if invoice is None:
        abort(404)
    return jsonify(invoice.to_public_dict())
~~~

Lệnh **login_required** chỉ kiểm tra người gọi đã đăng nhập. Nó **không xác nhận hóa đơn thuộc quyền người đó**. Nếu tài khoản A đoán/biết ID hóa đơn của tài khoản B và API vẫn trả dữ liệu, đó là lỗi **Broken Object Level Authorization (BOLA)**, thường được gọi là IDOR trong các tình huống truy cập tài nguyên trực tiếp.

### 4.1. Cùng lỗi, ba cách tìm khác nhau

**Theo hộp trắng:**

1. Đọc hàm xử lý và xác định nguồn đầu vào **invoice_id** từ URL.
2. Lần tới câu gọi **repository.find_invoice(invoice_id)** và kiểm tra luồng xác thực.
3. Phát hiện không có phép kiểm tra chủ sở hữu hoặc chính sách phân quyền trước khi trả dữ liệu.
4. Viết unit/integration test cho vai trò đúng, vai trò khác và tài nguyên không tồn tại; sau đó xác minh bản sửa bằng chạy test.

SAST có thể hỗ trợ chỉ ra mẫu truy cập dữ liệu không an toàn nếu có quy tắc phù hợp. Nhưng việc xác định “hóa đơn phải thuộc tài khoản nào” thường cần hiểu biết nghiệp vụ; **không mặc định Semgrep hoặc CodeQL sẽ tự phát hiện mọi trường hợp BOLA**.

**Theo hộp đen:**

1. Dùng hai tài khoản và các hóa đơn thử nghiệm mà nhóm có quyền sử dụng.
2. Đăng nhập bằng tài khoản A, yêu cầu hóa đơn của A; ghi nhận phản hồi hợp lệ.
3. Giữ phiên của A nhưng yêu cầu ID hóa đơn thuộc B; đối chiếu trạng thái và nội dung phản hồi.
4. Nếu trả thông tin riêng của B, lưu request/response đã **che token và thông tin cá nhân**, cùng phiên bản dịch vụ.

Ngay cả khi chỉ nhìn HTTP, phép thử vẫn chứng minh lỗi hành vi nếu tài nguyên, quyền sở hữu và phản hồi được xác nhận. Hộp đen thuần túy có thể tốn công tạo dữ liệu và xác định tài nguyên hợp lệ.

**Theo hộp xám:**

1. Nhận tài liệu OpenAPI, hai tài khoản test với quyền đã biết và quy tắc sở hữu hóa đơn.
2. Lập ma trận chủ thể–tài nguyên: A→hóa đơn A (cho phép); A→hóa đơn B (từ chối); B→hóa đơn B (cho phép).
3. Gửi các request tương ứng trên staging bằng bộ dữ liệu có kiểm soát; kiểm cả khi đổi vai trò, thay ID hoặc phiên hết hạn.
4. Đối chiếu kết quả thực tế với chính sách, báo chính xác trường hợp sai khác.

Trong trường hợp này, **hộp xám thường hiệu quả hơn hộp đen thuần túy** vì người kiểm thử đã biết chính sách sở hữu và cách tạo đối tượng test; tuy vậy không được suy ra rằng mọi bài toán đều có hộp xám tốt hơn.

### 4.2. Bản sửa và tiêu chí chấp nhận

Bản sửa cần thực thi **ủy quyền phía máy chủ** với người đang đăng nhập, không chỉ ẩn ID hoặc kiểm tra ở giao diện người dùng:

~~~python
@app.get("/api/invoices/<invoice_id>")
@login_required
def get_invoice(invoice_id):
    invoice = repository.find_invoice(invoice_id)
    if invoice is None:
        abort(404)
    if invoice.customer_id != current_user.customer_id:
        abort(403)  # Có thể chọn 404 theo chính sách tránh lộ sự tồn tại
    return jsonify(invoice.to_public_dict())
~~~

Trong sản phẩm thật, nên tập trung chính sách phân quyền ở tầng phù hợp để mọi endpoint có thể tái sử dụng và kiểm thử; so sánh **customer_id** chỉ minh họa một trường hợp đơn giản, chưa xử lý ủy quyền thay mặt, quản trị, đa tenant hoặc kiểm soát cấp trường.

Bộ test tối thiểu phải xác nhận: A xem đúng hóa đơn A; A không xem được hóa đơn B; B xem đúng hóa đơn B; người chưa đăng nhập bị từ chối; ID không tồn tại trả phản hồi đúng chính sách. Trả **403** hay **404** phụ thuộc thiết kế bảo mật, nhưng quan trọng là **không trả nội dung trái quyền**. Dù bản vá qua SAST, vẫn chạy lại phép thử API để kiểm tra hành vi runtime.

## 5. Chọn cách tiếp cận theo nhóm lỗ hổng

| Nguy cơ cần kiểm tra | Điểm bắt đầu phù hợp | Lý do và bước xác minh |
|---|---|---|
| Injection qua dữ liệu đầu vào đến SQL/shell | Hộp trắng + SAST (Semgrep/CodeQL) | Theo luồng từ nguồn dữ liệu đến điểm dùng nguy hiểm; sau đó kiểm chứng có kiểm soát trên staging nếu cần |
| Secret/token bị commit trong repository | Hộp trắng, quét mã/secret chuyên dụng | Tìm chuỗi hoặc cấu hình trong mã; xác minh secret còn hiệu lực theo quy trình an toàn, thu hồi/luân chuyển nếu lộ |
| Header HTTP, cookie flag, TLS hoặc cấu hình máy chủ sai | Hộp đen + DAST/passive check | Cần kiểm tra phản hồi từ bản đang triển khai; không chỉ xem cấu hình dự kiến |
| XSS, lỗi xử lý input và output | Kết hợp SAST với DAST | SAST tìm dòng dữ liệu chưa được bảo vệ; DAST xác minh ứng dụng thực thi đầu vào ở ngữ cảnh cụ thể |
| BOLA/IDOR, phân quyền theo vai trò hoặc đối tượng | Hộp xám + kiểm thử thủ công/automation | Cần biết tài khoản, tài nguyên sở hữu và kỳ vọng nghiệp vụ; scanner tự động dễ bỏ sót |
| Logic giảm giá, thanh toán hoặc chuyển trạng thái sai | Hộp xám, kiểm thử nghiệp vụ | Yêu cầu quy tắc nghiệp vụ và các trạng thái đặc thù, khó suy ra từ một chữ ký lỗ hổng |
| Rủi ro chỉ xảy ra sau deploy hoặc qua reverse proxy | Hộp đen/hộp xám + DAST | Mã nguồn có thể đúng nhưng wiring, ingress, proxy, biến môi trường hoặc middleware runtime khác dự kiến |
| Thành phần bên thứ ba dễ bị tấn công | SCA/dependency scanning kết hợp xác minh runtime | Đây còn là lớp kiểm tra riêng; chỉ chạy SAST hoặc DAST không đủ bao phủ phụ thuộc |

Bảng chỉ nêu **điểm khởi đầu**. Các kỹ thuật có thể và thường nên kết hợp: một cảnh báo SAST chưa chứng minh khai thác được, còn một DAST scan không tìm thấy lỗi chưa xác nhận hệ thống an toàn.

## 6. Semgrep, CodeQL, ZAP đứng ở đâu?

| Công cụ | Vai trò chính | Dữ liệu quan sát | Kết quả điển hình | Hạn chế cần nhớ |
|---|---|---|---|---|
| **Semgrep** | SAST, quét mã dựa trên rule và một số hình thức phân tích luồng dữ liệu tùy quy tắc/phiên bản | File nguồn trong repository | Rule ID, đường dẫn, dòng mã, mô tả mức độ rủi ro | Kết quả phụ thuộc rule, ngôn ngữ và bối cảnh; không xác minh runtime |
| **CodeQL** | SAST dựa trên cơ sở dữ liệu mã và truy vấn phân tích (có thể gồm data flow) | Mã được trích xuất/build theo ngôn ngữ hỗ trợ | Alert hoặc đường đi dữ liệu dẫn tới sink | Phải cấu hình đúng ngôn ngữ, build và query suite; không thay thế kiểm thử nghiệp vụ |
| **OWASP ZAP** | DAST đối với ứng dụng web/API đang chạy | URL, HTTP request/response, phiên và cấu hình quét | Cảnh báo endpoint, bằng chứng HTTP, mức tin cậy | Phạm vi khám phá và xác thực quyết định độ phủ; không tự suy ra đầy đủ logic phân quyền |

**Phân biệt các chế độ ZAP:**

- **Passive scanning:** xem và phân tích lưu lượng đã quan sát, không tự gửi payload tấn công để khai thác lỗ hổng. Phù hợp để quét sơ bộ hoặc chạy baseline trong pipeline.
- **Spider/crawl:** khám phá URL và luồng, có thể tạo request; cần chú ý các endpoint gây thay đổi dữ liệu.
- **Active scanning:** chủ động gửi payload kiểm tra và có thể làm thay đổi trạng thái hoặc gây tải; chỉ chạy khi được phép, trên môi trường và phạm vi đã được thống nhất.

ZAP baseline **không tương đương** một cuộc active scan toàn diện. Các điểm lỗi như BOLA phải có thêm test phân quyền với nhiều danh tính và dữ liệu thử nghiệm.

## 7. Đọc, xác minh và xử lý cảnh báo

Dù dùng góc nhìn nào, **finding** là tín hiệu cần kiểm tra. Đừng đồng nhất “scanner báo lỗi” với “đã xác nhận lỗ hổng”, cũng đừng đồng nhất “scanner không báo” với “không có rủi ro”.

Quy trình xử lý từng finding:

1. **Xác định phạm vi:** repository/commit, service, endpoint, môi trường, tài khoản và phiên bản được quét.
2. **Đọc bằng chứng:** rule và đường dẫn dữ liệu của Semgrep/CodeQL; HTTP request/response, vị trí tham số, điều kiện phiên và confidence của ZAP.
3. **Kiểm tra điều kiện kích hoạt:** nhánh mã có được gọi không; dữ liệu ngoài có tới điểm nguy hiểm không; biện pháp kiểm soát đã có tác dụng chưa; quyền test có đúng hay không.
4. **Tái hiện an toàn:** ưu tiên unit/integration test hoặc staging, dữ liệu giả và tài khoản test; tránh thao tác phá hủy, quá tải hoặc dò quét ngoài phạm vi được cấp.
5. **Phân loại và xử lý:** xác nhận lỗi (true positive), cảnh báo sai (false positive), chưa đủ dữ liệu (needs investigation), hoặc chấp nhận rủi ro có lý do và thời hạn; ghi rõ người phụ trách.
6. **Sửa và kiểm tra hồi quy:** sửa nguyên nhân, bổ sung test phù hợp, chạy lại phép kiểm tra; ghi nhận bằng chứng rằng hành vi trái quyền không còn tồn tại.

### Một số tình huống dễ nhầm

- **SAST báo SQL injection nhưng câu truy vấn dùng tham số an toàn**: cần xem chính xác đường đi dữ liệu và cách API truy vấn được gọi; có thể là false positive hoặc rule chưa hiểu wrapper tự tạo.
- **SAST không báo BOLA ở ví dụ hóa đơn**: đây có thể là **false negative** hoặc đơn giản là loại rủi ro không nằm trong quy tắc hiện chạy; không có alert không đủ để bỏ test.
- **ZAP báo thiếu header trên endpoint test**: xác nhận phản hồi nào thực sự thiếu, mức độ ảnh hưởng, header có cần thiết theo chính sách không, và proxy có bổ sung ở môi trường production không.
- **DAST trả 200 khi A gọi URL hóa đơn B**: chỉ coi là lỗi phân quyền sau khi xác minh dữ liệu trả về thực sự thuộc B và A không có quyền truy cập theo chính sách.
- **DAST trả 403**: chứng minh request cụ thể bị từ chối; chưa chứng minh mọi tổ hợp endpoint, tài khoản hoặc ID đều được bảo vệ.

Mẫu báo cáo ngắn nên chứa: **mã finding**, thời điểm/commit, endpoint hoặc file/dòng, độ nghiêm trọng theo tác động và khả năng xảy ra, bước tái hiện đã làm sạch dữ liệu nhạy cảm, kết quả mong đợi/thực tế, tình trạng xác minh, người xử lý và liên kết bản sửa/test. Hạn chế đưa token, cookie, thông tin khách hàng hay payload nguy hiểm thực tế vào artifact công khai.

## 8. Đưa các kiểm tra vào CI/CD

Một pipeline hữu ích chia điểm kiểm tra theo giai đoạn. Các phép kiểm tra nhanh, ít phụ thuộc môi trường nên chạy sớm; các phép kiểm tra cần ứng dụng đang chạy thì thực hiện sau khi đã triển khai bản ứng viên lên test/staging.

~~~mermaid
flowchart LR
    A["Developer / Pull Request"] --> B["Build, unit tests"]
    B --> C["SAST: Semgrep + CodeQL"]
    C --> D{"Đạt ngưỡng chính sách?"}
    D -- "Chưa" --> E["Triage, sửa và chạy lại"]
    E --> A
    D -- "Đạt" --> F["Deploy staging cô lập"]
    F --> G["ZAP baseline / passive DAST"]
    G --> H["Kiểm thử hộp xám: auth + ma trận quyền"]
    H --> I{"Rủi ro được xử lý?"}
    I -- "Chưa" --> E
    I -- "Có" --> J["Phê duyệt / phát hành"]
~~~

| Thời điểm | Phép kiểm tra | Điều kiện để có kết quả đáng tin |
|---|---|---|
| Khi lập trình và pull request | Semgrep rules phù hợp ngôn ngữ, CodeQL code scanning | Quét đúng nhánh/commit; quy tắc đủ liên quan; build/extraction thành công; review finding mới |
| Khi build/release candidate | Unit/integration test cho validation và authorization | Test phủ các nhánh rủi ro, có trường hợp âm tính và dữ liệu chủ sở hữu khác nhau |
| Khi đã deploy staging | ZAP passive/baseline, kiểm tra cookie/header/session | Ứng dụng sẵn sàng; địa chỉ đúng; chỉ quét phạm vi được cho phép; có báo cáo lưu lại |
| Kiểm thử tích hợp hoặc trước phát hành quan trọng | Gray-box API tests với role matrix, active scan có kiểm soát nếu được phép | Tài khoản/dữ liệu cô lập; phạm vi endpoint rõ; đội vận hành biết thời điểm và giới hạn quét |

Ví dụ gọi Semgrep trên môi trường CI đã cài CLI (tùy chính sách có thể thay bộ rule tự chọn cho chế độ **auto**):

~~~bash
semgrep scan --config auto --json --output semgrep-results.json .
~~~

Lệnh trên ghi kết quả dạng JSON để lưu artifact. Với Semgrep CLI, cần cấu hình **ngưỡng thất bại của job** (chẳng hạn tùy chọn **--error** và chính sách severity) theo rule đã chọn; không nên coi số lượng alert bất kỳ là rào cản phát hành tuyệt đối mà chưa triage.

Với **CodeQL**, cấu hình workflow code scanning cho các ngôn ngữ thực dùng, chọn query suite phù hợp, bảo đảm bước tạo cơ sở dữ liệu/build thành công, và đưa cảnh báo vào quá trình review pull request. Phiên bản action, phương thức build và quyền ghi kết quả code scanning phụ thuộc hệ thống CI/GitHub hiện hành; cần tham khảo hướng dẫn chính thức trước khi cố định cấu hình triển khai.

Ví dụ ZAP baseline trên máy chạy Docker, **sau khi staging đã sẵn sàng**, với **STAGING_URL** trỏ tới môi trường được cấp phép:

~~~bash
docker run --rm \
  -v "$(pwd)":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" \
  -r zap-baseline.html -J zap-baseline.json
~~~

Đây là ví dụ cho runner dùng Bash/Linux; đường dẫn gắn volume cần điều chỉnh cho runner khác. Trước khi chạy, xác thực biến môi trường **STAGING_URL** có giá trị và chỉ rõ host/path được phép quét. Nếu cần scan phần sau đăng nhập, hãy cấu hình context, authentication và tài khoản thử nghiệm theo tài liệu ZAP; bảo vệ secret trong cơ chế secret manager của CI. Không dùng active scan tùy tiện với production.

**Thiết kế quality gate theo rủi ro:**

- Chặn lỗi SAST có độ tin cậy cao và mức nghiêm trọng vượt ngưỡng được thống nhất, đặc biệt finding mới trong phần mã thay đổi; cho phép quy trình ngoại lệ có giải thích và thời hạn.
- Tách **lỗi công cụ/quét thất bại** khỏi “không tìm thấy lỗ hổng”: nếu chưa build được database CodeQL hoặc ZAP không truy cập staging thì coi là **kiểm tra chưa hoàn thành**, không phải PASS.
- Ưu tiên chặn bài test xác thực/phân quyền đang fail, vì đó là hành vi nghiệp vụ được kiểm chứng.
- Lưu version công cụ/ruleset, phạm vi scan, artifact báo cáo và đường dẫn triage để có thể so sánh giữa các lần chạy.
- Theo dõi **false positive**, **false negative** phát hiện qua kiểm thử bổ sung và lỗi lặp lại; cải tiến rule/test dựa trên dữ liệu thay vì chỉ tối ưu số lượng alert.

## 9. Chọn hộp nào trong từng tình huống?

**Tình huống A — Pull request sửa hàm tạo truy vấn SQL.** Có mã nguồn và cần phản hồi nhanh trước merge: bắt đầu bằng **hộp trắng/SAST** (Semgrep, CodeQL) cùng unit test cho dữ liệu biên. Nếu nghi vấn còn tồn tại, tái hiện có kiểm soát trên môi trường test.

**Tình huống B — Kiểm tra ứng dụng của nhà cung cấp, chỉ có URL thử nghiệm.** Chọn **hộp đen/DAST** và đánh giá hành vi UI/API được phép; ghi rõ các giới hạn vì không thấy mã, cấu hình hoặc tất cả endpoint.

**Tình huống C — API nhiều vai trò, có OpenAPI và tài khoản nhân viên/quản trị.** Chọn **hộp xám/DAST có định hướng** để kiểm các cặp vai trò–tài nguyên–hành động; bổ sung SAST nếu đội phát triển có repository. Đặc biệt quan trọng với BOLA, BFLA (Broken Function Level Authorization) và lỗi luồng nghiệp vụ.

**Tình huống D — Lỗi chỉ xảy ra sau khi đi qua reverse proxy.** Dựa vào **DAST trên bản deploy thực tế** để xác minh header, redirect, session và quyền; người có mã nguồn có thể điều tra thêm theo hộp trắng để tìm nguyên nhân.

### Bảng quyết định nhanh

| Câu hỏi đầu tiên | Hướng bắt đầu |
|---|---|
| Có repository và muốn cảnh báo sớm tại PR? | Hộp trắng, SAST và test cấp mã |
| Chỉ có URL và muốn quan sát thực tế? | Hộp đen, DAST trong phạm vi được cấp phép |
| Có tài khoản, API spec và chính sách quyền? | Hộp xám, kiểm thử hành vi theo vai trò |
| Có cả code và staging? | Kết hợp SAST + DAST; dùng ngữ cảnh nội bộ để khoanh vùng và xác minh |
| Cần đánh giá lô-gic sở hữu dữ liệu? | Xây test âm tính với hai chủ thể/tài nguyên trước; đừng chỉ trông chờ scanner |

## 10. Tự kiểm tra mức hiểu

**Câu 1.** Bạn chạy ZAP lên staging sau khi xem mã nguồn để xác định endpoint rủi ro. Đây là SAST hay DAST, hộp nào?

**Đáp án:** Vẫn là **DAST** vì tương tác với ứng dụng đang chạy; về góc nhìn, người kiểm thử có thông tin nội bộ nên quá trình có thể xếp **hộp trắng có kiểm thử động** hoặc hộp xám nếu chỉ được cấp một phần mã/ngữ cảnh.

**Câu 2.** CodeQL không báo lỗi phân quyền ở API hóa đơn. Có thể đóng ticket BOLA không?

**Đáp án:** **Không.** Cần xác minh bằng test quyền chủ sở hữu. Công cụ SAST có thể không có query mô hình hóa đúng chính sách nghiệp vụ.

**Câu 3.** ZAP baseline trên staging không có alert nghiêm trọng. Có thể kết luận ứng dụng an toàn và bỏ kiểm thử phân quyền không?

**Đáp án:** **Không.** Baseline chủ yếu cung cấp kiểm tra thụ động; các luồng theo role, object và trạng thái cần test có ngữ cảnh và bằng chứng riêng.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — cách chạy scan, cấu hình quy tắc và xử lý finding.
- [CodeQL Documentation](https://codeql.github.com/docs/) — code scanning, truy vấn và phân tích luồng dữ liệu.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — baseline scan, context, xác thực, passive và active scanning.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — cách thiết kế và thực thi các phép kiểm tra bảo mật ứng dụng web.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — những rủi ro API như Broken Object Level Authorization.

**Ghi nhớ:** “hộp” diễn tả **mức hiểu biết của người kiểm thử**; SAST/DAST mô tả **cách phân tích tĩnh hay kiểm tra lúc chạy**. Một chiến lược DevSecOps tốt kết hợp chúng theo rủi ro và chứng minh kết quả bằng test, dữ liệu, phạm vi quét cùng bằng chứng có thể lặp lại.
