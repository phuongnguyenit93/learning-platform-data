# Kiểm thử khi email không tới hoặc nhà cung cấp thư lỗi

Trong luồng đăng ký và khôi phục tài khoản, email là một phần của đường đi bảo mật. Một thư xác minh không tới có thể khiến người dùng mới bị kẹt. Một thư đặt lại mật khẩu đến trễ có thể chứa liên kết đã hết hạn. Một sự cố SMTP còn có thể vô tình làm lộ tài khoản nào tồn tại nếu giao diện phản hồi khác nhau giữa người dùng có thật và địa chỉ không đăng ký.

Bài học này thuộc chương **Đăng ký và khôi phục** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Mục tiêu là thiết kế cách kiểm thử xuyên suốt từ yêu cầu tại Keycloak, việc bàn giao thư cho SMTP, xử lý ở nhà cung cấp đến action của người dùng. Nội dung áp dụng cho hệ thống danh tính dùng chung, không phụ thuộc Java, Spring hay công nghệ của ứng dụng nghiệp vụ.

Sau bài học, người học có thể xây một ma trận lỗi có thể tái hiện, chọn bằng chứng đúng cho từng lớp và xác định hành vi an toàn khi hạ tầng thư không hoạt động.

## 1. “Gửi thành công” là thành công ở lớp nào?

Hãy tách chuỗi gửi thư thành các mốc độc lập:

```mermaid
flowchart LR
    A[Người dùng yêu cầu action] --> B[Keycloak xử lý và tạo thư]
    B --> C[SMTP tiếp nhận thông điệp]
    C --> D[Nhà cung cấp chuyển phát]
    D --> E[Hệ thống thư nhận tiếp nhận]
    E --> F[Thư hiện trong hộp thư hoặc thư mục khác]
    F --> G[Người dùng mở liên kết]
    G --> H[Keycloak xác thực liên kết và hoàn thành action]
```

Các mốc có ý nghĩa khác nhau:

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Trang web trả phản hồi bình thường | Yêu cầu giao diện đã được xử lý theo luồng đó | Thư chắc chắn đã đến người dùng |
| SMTP trả mã chấp nhận sau dữ liệu thư | SMTP nhận trách nhiệm xử lý tiếp | Thư đã vào Inbox |
| Provider báo chuyển phát | Provider ghi nhận kết quả tại lớp mà họ định nghĩa | Người dùng nhìn thấy hoặc đọc thư |
| Người dùng mở trang chứa action | Trình duyệt đã tới đường dẫn | Action đã hoàn thành hợp lệ |
| Trạng thái tài khoản thay đổi đúng | Điều kiện nghiệp vụ của action đã đạt | Mọi phiên hoặc credential khác đều đã được xử lý theo mong muốn |

Theo SMTP, phản hồi chấp nhận sau phần dữ liệu là việc nhận trách nhiệm chuyển tiếp hoặc phát thư. Nó không bảo đảm thư nằm trong Inbox; lỗi sau khi tiếp nhận có thể được báo theo cơ chế khác. [RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html#section-6.1).

Vì vậy, một ca kiểm thử chỉ bấm gửi rồi nhìn thông báo màu xanh là chưa đủ. Mỗi ca phải nói rõ đang kiểm tra mốc nào và lấy bằng chứng từ đâu.

## 2. Chuẩn bị môi trường kiểm thử có kiểm soát

### 2.1. Hai lớp kiểm thử bổ sung cho nhau

**Lớp tích hợp SMTP nội bộ** dùng một SMTP sink hoặc mail catcher để giữ thư trong môi trường thử nghiệm. Lớp này thuận tiện để kiểm tra nội dung, liên kết, lỗi SMTP và trạng thái Keycloak mà không gửi thư tới người thật.

**Lớp chuyển phát thực tế** dùng nhà cung cấp thử nghiệm, sandbox hoặc tập hộp thư do nhóm kiểm thử quản lý. Lớp này kiểm tra các yếu tố mà SMTP sink không mô phỏng đầy đủ: quyền gửi theo domain, chính sách provider, xử lý spam, suppression, bounce và độ trễ đến hệ thống nhận.

Mail catcher không phải bằng chứng về khả năng vào Inbox trên Internet. Ngược lại, gửi thử thành công đến một hộp thư duy nhất cũng không bao phủ lỗi giao thức SMTP, quá tải hoặc đường đi qua mọi node Keycloak.

### 2.2. Bộ dữ liệu tối thiểu

Chuẩn bị các trường hợp độc lập:

- Tài khoản có email chưa xác minh để thử luồng xác minh.
- Tài khoản cục bộ có email hợp lệ để thử khôi phục mật khẩu.
- Địa chỉ không thuộc tài khoản nào để kiểm tra khả năng dò tài khoản.
- Tài khoản không có email hoặc có cấu hình không đủ điều kiện cho luồng đang thử.
- Tài khoản qua IdP bên ngoài để xác định đúng nơi quản lý credential.
- Hộp thư do nhóm kiểm thử sở hữu để nhận thư chậm, thư trùng hoặc bounce.
- Hai realm hoặc tenant thử nghiệm nếu sản phẩm có nhiều phạm vi cấu hình.

Không dùng địa chỉ ngẫu nhiên trên domain của người khác. Với dữ liệu hoàn toàn nội bộ, có thể dùng domain thử nghiệm như `example.test` trong SMTP sink. Với kiểm thử chuyển phát thật, dùng domain và hộp thư mà tổ chức kiểm soát.

Mỗi ca nên có mã riêng và dấu thời gian. Nếu dùng cùng một hộp thư cho nhiều ca, phải có cách nhận diện thư thuộc ca nào; không lấy “thư mới nhất” khi các bài kiểm thử chạy đồng thời.

### 2.3. Cô lập lỗi thử nghiệm

SMTP sink, giao diện xem thư và thông tin xác thực thử nghiệm chỉ nên có phạm vi truy cập cần thiết. Các liên kết trong thư có thể thực hiện thao tác tài khoản, dù tài khoản chỉ dùng để thử.

Chèn lỗi trên realm và đường kết nối đã xác định. Không đổi DNS, chặn mạng hoặc sửa chứng chỉ của hạ tầng dùng chung chỉ để thử một ca. Một ca lỗi có giá trị khi có thể bật, tắt và khôi phục rõ ràng.

## 3. Ghi lại cấu hình trước khi tạo lỗi

Trong Keycloak, SMTP được cấu hình theo realm tại **Realm settings → Email**. Các nhóm thông tin cần đối chiếu gồm địa chỉ gửi, SMTP host/port, cơ chế mã hóa và xác thực. `From`, `Reply-To` và `Envelope From` có vai trò khác nhau; không nên coi chúng là một địa chỉ duy nhất. [Cấu hình email cho realm](https://www.keycloak.org/docs/latest/server_admin/#_email).

Bảng kiểm kê nên có:

| Nhóm | Nội dung cần biết |
|---|---|
| Danh tính gửi | Header From, tên hiển thị, Reply-To, envelope sender và domain được phép gửi |
| Kết nối | Host, port, đường mạng, DNS, proxy/relay nếu có |
| Mã hóa | TLS trực tiếp hay STARTTLS, trust chain và hostname chứng chỉ |
| Xác thực | Cơ chế được provider hỗ trợ, nơi quản lý secret và thời điểm xoay vòng |
| Liên kết | Public hostname, scheme HTTPS, realm và client redirect liên quan |
| Thời gian | Thời hạn action token, phiên xác thực và mức độ trễ thư có thể chấp nhận |
| Giao diện | Email theme, ngôn ngữ, bản HTML và bản văn bản |
| Hạ tầng | Node Keycloak, phiên bản triển khai, cấu hình mạng và nguồn secret |
| Provider | Hạn mức, trạng thái sandbox, danh sách chặn hoặc suppression, cách tra cứu sự kiện |

Không ghi mật khẩu SMTP hoặc client secret vào bảng kiểm kê. Lưu tên tham chiếu đến kho secret và thông tin phiên bản cần thiết để điều tra.

Chức năng **Test connection** có ích để kiểm tra bước kết nối/gửi thử theo cấu hình hiện tại, nhưng không thay cho việc đi qua luồng xác minh hoặc khôi phục thật. Thư thử có thể khác người nhận, template và đường dẫn action so với thư nghiệp vụ.

## 4. Xác định bằng chứng và tiêu chí đạt

Với mỗi ca, chuẩn bị bốn nhóm quan sát:

1. **Giao diện và HTTP:** người dùng thấy gì, chờ bao lâu, có nút gửi lại hay bị mắc vòng lặp không?
2. **Keycloak:** có lỗi xử lý, lỗi template hoặc lỗi SMTP nào; action và trạng thái tài khoản sau yêu cầu là gì?
3. **Hệ thống thư:** có giao dịch SMTP, message ID hoặc sự kiện provider phù hợp không?
4. **Kết quả cuối:** người dùng có thể hoàn thành đúng action, đúng tài khoản và trong thời hạn cho phép không?

Một ca lỗi SMTP chỉ đạt khi cả khả năng vận hành và trạng thái bảo mật đều đúng. Ví dụ, kết nối bị từ chối cần tạo bằng chứng chẩn đoán đủ dùng, nhưng không được làm email tự chuyển sang trạng thái đã xác minh.

Đặt ngưỡng theo thiết kế của hệ thống, chẳng hạn thời gian phản hồi tối đa của yêu cầu và thời gian chờ thư trong môi trường thử nghiệm. Các con số phải là tiêu chí do nhóm chọn, không phải giá trị mặc định được suy đoán của Keycloak.

Không dùng một lệnh chờ cố định rồi kết luận thư không tới. Khi có thể, chờ theo điều kiện với hạn chót, ghi rõ đã quan sát được mốc nào và mốc nào chưa xuất hiện.

## 5. Ma trận lỗi cần bao phủ

| Lỗi được tạo | Dấu hiệu dự kiến | Điều cần xác minh |
|---|---|---|
| Host SMTP không phân giải được | Lỗi DNS ở phía gửi | Phản hồi có giới hạn thời gian; có dấu vết chẩn đoán |
| Kết nối bị từ chối | Không mở được kết nối TCP | Không báo hoàn tất action; không treo yêu cầu vô hạn |
| Kết nối không trả lời | Chờ đến timeout | Timeout phù hợp và tài nguyên được thu hồi |
| TLS sai hostname hoặc không tin cậy | Handshake thất bại | Không tự bỏ kiểm tra chứng chỉ để tiếp tục |
| Cấu hình nhầm TLS trực tiếp/STARTTLS | Lỗi giao thức hoặc handshake | Phát hiện được nguyên nhân và sửa đúng chế độ |
| SMTP credential sai hoặc hết hiệu lực | Xác thực SMTP thất bại | Không lộ secret trong log hoặc giao diện |
| Provider từ chối người gửi | SMTP từ chối theo chính sách | Không nhầm thành lỗi mật khẩu của người dùng |
| Provider trả lỗi tạm thời | Phản hồi lớp `4xx` | Xác định ai chịu trách nhiệm retry và retry có giới hạn |
| Provider trả lỗi lâu dài | Phản hồi lớp `5xx` | Không gửi lại mù quáng cùng yêu cầu sai |
| Kết nối đứt sau khi gửi dữ liệu | Kết quả bàn giao có thể không chắc chắn | Có khả năng thư trùng; trạng thái tài khoản vẫn an toàn |
| Provider chấp nhận rồi bounce | Keycloak có thể đã thấy SMTP thành công | Theo dõi được lỗi sau bàn giao |
| Provider suppression | Không có thư đến dù yêu cầu hợp lệ | Tra cứu được nguyên nhân ở provider |
| Thư bị cách ly hoặc vào Spam | Không thấy trong Inbox | Phân biệt được với lỗi Keycloak không gửi |
| Thư đến sau thời hạn liên kết | Email có mặt nhưng action thất bại | Hướng dẫn lấy liên kết mới, không kéo dài hiệu lực ngoài chính sách |
| Provider quá hạn mức | Từ chối hoặc trì hoãn theo cơ chế provider | Không gây bão retry hoặc làm nghẽn đăng nhập |
| Email theme lỗi | Không tạo được thư đúng | Phân biệt lỗi template với lỗi SMTP |
| Hostname công khai sai | Thư tới nhưng liên kết không truy cập được | Link trỏ đúng miền, HTTPS và đường đi reverse proxy |

Trong SMTP, lớp `4xx` biểu thị lỗi tạm thời và lớp `5xx` biểu thị lỗi lâu dài đối với yêu cầu đó. Tuy nhiên, ý nghĩa này không tự tạo ra cơ chế retry trong mọi thành phần. Cần xác định hệ thống nào còn giữ trách nhiệm xử lý thông điệp. [Mã phản hồi SMTP trong RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html#section-4.2.1).

## 6. Quy trình kiểm thử từng bước

### 6.1. Ca nền: gửi và hoàn tất bình thường

Trước khi tạo lỗi, cần có ca nền thành công:

1. Đặt tài khoản về trạng thái đầu vào đã biết.
2. Bắt đầu luồng bằng điểm vào được hỗ trợ của ứng dụng hoặc Keycloak.
3. Ghi nhận phản hồi và thời điểm bắt đầu.
4. Tìm đúng thư theo tài khoản, ca thử và thời gian.
5. Kiểm tra người nhận, tiêu đề, ngôn ngữ, nội dung HTML/văn bản và liên kết.
6. Mở liên kết bằng ngữ cảnh trình duyệt mà ca thử quy định.
7. Hoàn thành action và kiểm tra trạng thái tài khoản.
8. Thử lại liên kết sau khi hoàn tất theo chính sách dùng một lần của action đang kiểm tra.

Ca nền thất bại thì chưa nên kết luận các ca tạo lỗi hoạt động đúng. Ví dụ, mọi trường hợp đều không nhận thư có thể do SMTP host sai từ đầu, không phải do từng lỗi được chèn.

### 6.2. Ca từ chối SMTP có thể tái hiện

Một SMTP sink hỗ trợ tạo lỗi giúp ca thử có tính xác định. Mailpit cung cấp chức năng Chaos để trả lỗi ở các giai đoạn SMTP và có thể cấu hình xác suất lỗi. [Tài liệu Chaos của Mailpit](https://mailpit.axllent.org/docs/integration/chaos/).

Ví dụ tùy chọn sau dùng cho tiến trình Mailpit trong môi trường thử nghiệm:

```text
--chaos-triggers Sender:451:100
```

Ví dụ có nghĩa là tạo lỗi `451` ở giai đoạn sender với xác suất 100%. Đây là tùy chọn của Mailpit, không phải cấu hình của Keycloak. Dùng lỗi xác định trước khi thử lỗi ngẫu nhiên để tránh bài kiểm thử lúc đạt, lúc trượt mà không có lời giải thích.

Sau khi bật lỗi:

1. Gửi một yêu cầu xác minh hoặc khôi phục.
2. Quan sát SMTP sink xác nhận lỗi đã thực sự được kích hoạt.
3. Kiểm tra phản hồi người dùng và lỗi phía Keycloak.
4. Xác minh tài khoản chưa hoàn thành action.
5. Tắt lỗi và bắt đầu yêu cầu hợp lệ mới.
6. Kiểm tra đường hồi phục và số lượng thư nhận được.

Nếu chỉ ngắt kết nối mạng mà không chứng minh lỗi đã chạm đúng đường gửi thư, bài kiểm thử có thể đang kiểm tra nhầm thành phần.

### 6.3. Ca timeout sau dữ liệu: có thể đã gửi hay chưa?

Đây là một ca dễ bỏ sót. SMTP server có thể đã nhận thông điệp nhưng phản hồi cuối bị mất trước khi phía gửi nhận được. Phía gửi thấy timeout, còn người dùng vẫn có thể nhận thư.

Khi thử ca này, cần kiểm tra cả hai phía:

- SMTP sink hoặc relay có lưu thông điệp không?
- Keycloak ghi nhận lỗi hay thành công?
- Người dùng bấm gửi lại tạo thêm bao nhiêu thư?
- Nếu có nhiều liên kết, trạng thái tài khoản và kết quả sử dụng từng liên kết có đúng chính sách không?

Không thể bảo đảm “chỉ có một email” bằng việc nhìn một phản hồi HTTP. Thiết kế cần chịu được thư trùng mà không tạo ra nhiều lần thay đổi mật khẩu ngoài ý muốn hoặc cho phép dùng lại action đã hoàn thành.

### 6.4. Ca nhận thư nhưng liên kết hết hạn

Dùng thời hạn thử nghiệm ngắn đã được ghi rõ, giữ lại thư và chỉ mở sau hạn. Không cần thay đổi đồng hồ của cả cụm để mô phỏng sự chậm trễ này.

Kết quả mong muốn:

- Liên kết hết hạn không thực hiện action.
- Thông báo đủ rõ để người dùng biết cần lấy liên kết mới.
- Gửi lại được áp dụng theo giới hạn và chính sách.
- Không có thao tác tự đánh dấu email đã xác minh hoặc đặt mật khẩu chỉ để vượt qua lỗi.

Đồng hồ hệ thống vẫn cần được đồng bộ để ca thử có ý nghĩa. Khi điều tra một link “vừa tới đã hết hạn”, đối chiếu thời điểm tạo, thời điểm provider tiếp nhận, thời điểm nhận thư và thời điểm sử dụng.

### 6.5. Ca SMTP thành công nhưng không tới hộp thư

Với provider thử nghiệm, mô phỏng hoặc sử dụng cơ chế sandbox được nhà cung cấp hỗ trợ để tạo bounce, suppression hoặc trì hoãn. Không tạo danh sách người nhận sai ngoài phạm vi kiểm soát.

Thu thập message ID hoặc mã liên quan nếu hệ thống cung cấp. Đối chiếu sự kiện provider với thư và yêu cầu đang kiểm tra. Một trạng thái “delivered” phải được hiểu theo định nghĩa của provider; không coi đó là bằng chứng người dùng đã đọc thư.

Kiểm tra cả miền gửi, SPF/DKIM/DMARC theo kiến trúc email của tổ chức và kết quả xác thực tại hệ thống nhận. Nếu SMTP sink nhận bình thường nhưng thư qua provider bị cách ly, tiếp tục điều tra ở lớp chuyển phát thay vì thay đổi authentication flow không liên quan.

## 7. Retry, gửi lại và phục hồi sau sự cố

### 7.1. Đừng giả định Keycloak là hàng đợi thư bền vững

Việc cấu hình SMTP không đồng nghĩa mọi yêu cầu thất bại được lưu lại và tự gửi sau khi provider hoạt động trở lại. Hành vi phụ thuộc phiên bản, thành phần gửi thư và hạ tầng relay đang dùng. Phải kiểm tra bằng quan sát thực tế hoặc tài liệu của triển khai.

Nếu kiến trúc có relay hoặc queue bền vững, hãy phân biệt:

- Lỗi **trước khi bàn giao thành công**: phía gọi hoặc quy trình gửi lại còn phải quyết định bước tiếp theo.
- Lỗi **sau khi relay đã tiếp nhận**: relay có thể giữ và thử chuyển phát theo chính sách của nó.
- Kết quả **không chắc chắn** do mất phản hồi: có thể xuất hiện thư trùng nếu bên gửi thử lại.

Một cơ chế retry thêm vào hệ thống cần có thời hạn, giới hạn số lần, khoảng chờ tăng dần và cách dừng khi lỗi không còn phù hợp để thử lại. Không để yêu cầu đặt lại mật khẩu cũ nằm trong hàng đợi hàng giờ rồi liên tục phát thư hết hạn khi dịch vụ hồi phục.

### 7.2. Gửi lại không chỉ là thêm một nút

Kiểm tra ít nhất các hành vi:

| Hành vi | Câu hỏi kiểm thử |
|---|---|
| Bấm nhiều lần nhanh | Có giới hạn phù hợp và tránh làm ngập hộp thư không? |
| Mở hai tab | Có tạo trạng thái lệch hoặc nhiều thông báo mâu thuẫn không? |
| Gửi lại sau lỗi tạm thời | Người dùng có thể thử lại mà không cần thao tác quản trị không? |
| Thư cũ đến sau thư mới | Người dùng có hiểu và lấy được link còn hợp lệ không? |
| Dùng link cũ sau khi đã hoàn tất | Có bị từ chối theo chính sách của action không? |
| Provider vừa hồi phục | Có bùng phát lượng gửi hoặc làm nghẽn Keycloak không? |

Không mặc định gửi lại sẽ vô hiệu ngay mọi liên kết trước đó. Hành vi phụ thuộc loại action và phiên bản; cần kiểm tra trực tiếp các tổ hợp link cũ, link mới, trước và sau khi hoàn tất.

### 7.3. Phục hồi và chuyển provider

Nếu có phương án chuyển sang provider dự phòng, kiểm thử trước domain gửi, quyền SMTP, trust, secret, giới hạn và danh tính thư. Một host dự phòng truy cập được chưa chắc đã được phép gửi cùng địa chỉ From.

Trong cụm Keycloak, kiểm tra cấu hình và đường mạng từ mọi node liên quan. Chỉ một node lỗi DNS hoặc không truy cập được secret có thể tạo hiện tượng lúc gửi được, lúc không.

Sau khi phục hồi, kiểm tra số thư tồn, lượng yêu cầu gửi lại, tỷ lệ action hoàn tất và dấu hiệu thư cũ hết hạn. Khôi phục kết nối SMTP chỉ là một mốc, chưa phải bằng chứng toàn bộ hành trình người dùng đã ổn định.

## 8. Kiểm tra bảo mật trong trạng thái lỗi

### 8.1. Không để lỗi SMTP trở thành công cụ dò tài khoản

Thực hiện cùng một tập ca với tài khoản tồn tại và không tồn tại. So sánh:

- Nội dung thông báo và cấu trúc trang.
- Mã trạng thái HTTP hoặc cách redirect.
- Kích thước phản hồi nếu khác biệt rõ.
- Phân bố thời gian phản hồi qua nhiều mẫu.
- Hành vi khi provider hoạt động bình thường và khi SMTP thất bại.

Nếu tài khoản có thật gây lỗi gửi thư công khai còn tài khoản không tồn tại luôn nhận thông báo khác, kẻ tấn công có thể dùng sự cố SMTP để dò danh tính. OWASP khuyến nghị phản hồi nhất quán cho yêu cầu quên mật khẩu, kiểm soát thời gian phản hồi và chống gửi yêu cầu tự động quá mức. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Một câu thông báo chung có thể là: “Nếu thông tin phù hợp với một tài khoản, hướng dẫn khôi phục sẽ được gửi.” Tuy nhiên, chỉ sửa câu chữ chưa xử lý hết khác biệt về HTTP, redirect hoặc thời gian. Cần đo hành vi của flow và theme đang triển khai, không suy ra từ giao diện mặc định.

Trang xác minh email sau khi người dùng đã được nhận diện có ngữ cảnh khác với biểu mẫu quên mật khẩu công khai. Đánh giá việc hiển thị địa chỉ và lỗi theo ngữ cảnh, thay vì dùng một mẫu thông báo cho mọi trường hợp.

### 8.2. Không thay đổi trạng thái bảo mật để che lỗi thư

Khi thư lỗi, không tự động:

- Đánh dấu email đã xác minh.
- Gỡ required action bắt buộc.
- Tắt yêu cầu xác minh cho toàn realm.
- Gửi liên kết khôi phục sang một địa chỉ mới chưa được xác minh theo quy trình.
- Cho phép hỗ trợ viên đặt mật khẩu rõ rồi gửi lại qua email hoặc chat.

Đường hỗ trợ cần có cơ chế chứng minh quyền sở hữu tài khoản và phân quyền phù hợp. Sự cố provider không làm giảm yêu cầu nhận diện đúng người.

### 8.3. Liên kết thư là dữ liệu nhạy cảm

Kiểm tra HTTPS, hostname công khai và redirect về ứng dụng. Không đưa action token vào báo cáo lỗi, log truy cập thu thập rộng rãi, ảnh chụp màn hình hoặc ticket hỗ trợ.

Nếu thư đi qua công cụ bảo vệ liên kết hoặc bộ quét tự động, kiểm tra hành vi mở link trước khi người dùng bấm. Không giả định mỗi lần truy cập URL tương ứng một người dùng thực. Việc một lần GET có ảnh hưởng đến trạng thái hay không phải được quan sát theo loại action và phiên bản đang dùng.

Thử link bị sửa, hết hạn, dùng lại và dùng trong trình duyệt khác. Kết quả phải phù hợp với chính sách của flow; không đặt tiêu chí một cách máy móc rằng mọi action chỉ được mở trên trình duyệt ban đầu, vì nhiều hành trình khôi phục được thiết kế để có thể bắt đầu ở nơi khác.

## 9. Quan sát vận hành và chỉ số đúng nghĩa

Một bộ chỉ số hữu ích có thể theo dõi:

| Chỉ số | Ý nghĩa | Giới hạn cần nhớ |
|---|---|---|
| Số yêu cầu gửi theo loại action | Nhu cầu xác minh/khôi phục | Có thể gồm yêu cầu lặp hoặc không đủ điều kiện |
| Tỷ lệ bàn giao SMTP thành công | Sức khỏe đường gửi ban đầu | Không đo Inbox |
| Độ trễ bàn giao SMTP | Ảnh hưởng lên yêu cầu và tài nguyên | Khác độ trễ chuyển phát |
| Tỷ lệ bounce/suppression | Lỗi sau hoặc tại provider | Phụ thuộc dữ liệu mà provider cung cấp |
| Số lần gửi lại trên một hành trình | Khả năng người dùng gặp khó khăn | Cần phân biệt lỗi thư với hành vi lạm dụng |
| Tỷ lệ hoàn thành action | Kết quả cuối của hành trình | Không phải mọi người nhận thư đều muốn tiếp tục |
| Lỗi link hết hạn | Độ trễ hoặc trải nghiệm sử dụng link | Có thể tăng vì người dùng chủ động mở thư cũ |

Không dùng địa chỉ email, user ID hoặc action token làm nhãn metric có số lượng giá trị không giới hạn. Có thể dùng loại action, môi trường, realm hoặc nhóm provider ở mức độ phù hợp với quy mô và quyền riêng tư.

Một mô hình bản ghi quan sát do hệ thống thiết kế thêm có thể là:

```json
{
  "testCase": "RECOVERY-SMTP-451",
  "realm": "learning-test",
  "action": "password-reset",
  "stage": "smtp-handoff",
  "result": "temporary-failure",
  "smtpCode": 451,
  "elapsedMs": 840,
  "correlationId": "opaque-test-id"
}
```

Đây là schema minh họa, không phải định dạng log mặc định của Keycloak và không phải kết quả kiểm thử đã chạy. Nếu cần liên kết dữ liệu với một tài khoản, dùng cách tham chiếu có kiểm soát trong kho điều tra, không đưa toàn bộ dữ liệu định danh vào dashboard phổ biến.

Thông báo sự cố gửi thư không nên phụ thuộc duy nhất vào chính hệ thống email đang lỗi. Kênh báo động vận hành cần có đường hoạt động độc lập theo thiết kế của tổ chức.

## 10. Cách khoanh vùng khi người dùng báo “không nhận được email”

Một quy trình điều tra ngắn:

1. **Xác định hành trình:** xác minh email, quên mật khẩu, action do quản trị viên gửi hay thư thông báo? Ghi realm, thời điểm và địa chỉ đích theo quy trình hỗ trợ.
2. **Kiểm tra điều kiện gửi:** tài khoản có thuộc luồng đó không, email hiện tại có đúng không, credential được quản lý ở Keycloak hay IdP?
3. **Tìm bằng chứng phía Keycloak:** yêu cầu có tới không, lỗi xảy ra trước tạo thư, tại template hay tại SMTP?
4. **Xác định bàn giao:** relay/provider có nhận đúng thông điệp không? Nếu chưa có bằng chứng, điều tra DNS, mạng, TLS và xác thực.
5. **Tra cứu provider:** bounce, suppression, giới hạn, trì hoãn hoặc trạng thái nhận tại miền đích.
6. **Kiểm tra hộp thư và link:** thư mục Spam/quarantine, quy tắc mailbox, thời điểm thư tới, hostname và hạn sử dụng.
7. **Khôi phục có kiểm soát:** sửa nguyên nhân, hướng dẫn yêu cầu link mới theo chính sách và kiểm tra action cuối cùng.

Không yêu cầu người dùng gửi toàn bộ liên kết đặt lại mật khẩu để chứng minh thư đã đến. Dùng metadata không chứa token và quy trình hỗ trợ phù hợp.

Nếu chỉ một tenant hoặc realm gặp lỗi, ưu tiên kiểm tra phạm vi cấu hình, domain gửi, provider account và đường đi riêng của phạm vi đó. Nếu mọi realm đều lỗi cùng thời điểm, điều tra các phụ thuộc chung trước khi sửa từng flow.

## 11. Hồ sơ kiểm thử và tiêu chí kết thúc

Một hồ sơ ca kiểm thử cần đủ thông tin để người khác tái hiện:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và mục đích | Lỗi nào được kiểm tra và vì sao |
| Phiên bản/cấu hình | Keycloak, SMTP sink hoặc provider, flow và theme liên quan |
| Tiền điều kiện | Trạng thái tài khoản, email, action và dữ liệu thử |
| Cách tạo lỗi | Điểm chèn, thời điểm, xác suất và phạm vi tác động |
| Kết quả mong đợi | UI, thời gian, trạng thái tài khoản và bằng chứng thư |
| Kết quả quan sát | Các mốc thực tế; không thay bằng nhận xét “có vẻ ổn” |
| Khôi phục | Cách tắt lỗi và chứng minh hệ thống trở lại trạng thái bình thường |
| Dữ liệu đính kèm | Log đã che dữ liệu nhạy cảm, message ID phù hợp, ảnh không chứa link bí mật |

Trước khi kết thúc đợt kiểm thử, bảo đảm không còn chế độ tạo lỗi, cấu hình SMTP thử, hạn token rút ngắn hoặc thư chứa token còn truy cập rộng rãi ngoài phạm vi dự kiến.

Bài thực hành là chọn ba tình huống: SMTP trả `451`, SMTP chấp nhận nhưng thư đến sau hạn và provider hồi phục sau gián đoạn. Với mỗi tình huống, mô tả bằng chứng ở từng lớp, cách gửi lại và trạng thái tài khoản cuối cùng. Kết quả cần cho thấy hệ thống vừa có thể giúp người dùng tiếp tục hành trình, vừa giữ nguyên các điều kiện xác minh và khôi phục danh tính đã được thiết kế.