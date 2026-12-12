# So sánh xác thực TLS một chiều với xác thực hai chiều bằng chứng chỉ

TLS bảo vệ dữ liệu trao đổi trên một kênh bằng cách mã hóa và kiểm tra tính toàn vẹn. Khi dùng xác thực dựa trên chứng chỉ, TLS còn giúp các bên xác minh danh tính của đối tác trong quá trình bắt tay. **Xác thực TLS một chiều** thường có nghĩa máy khách xác minh chứng chỉ của máy chủ. **Xác thực TLS hai chiều** (mutual TLS hoặc mTLS) yêu cầu cả máy khách và máy chủ xác minh chứng chỉ của nhau.

Khác biệt cốt lõi nằm ở việc bên nào phải chứng minh danh tính ở tầng TLS. Trong TLS một chiều, máy chủ được xác thực bằng chứng chỉ, còn danh tính máy khách thường được xử lý ở tầng ứng dụng nếu cần. Trong mTLS, máy khách cũng trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng; máy chủ xác minh chứng chỉ máy khách trước khi chấp nhận danh tính đó. Cả hai mô hình đều có thể mã hóa và bảo vệ tính toàn vẹn của dữ liệu. mTLS bổ sung xác thực máy khách bằng mật mã, không phải một cơ chế mã hóa mạnh hơn.

## 1. Xác thực TLS một chiều

Trong mô hình một chiều dùng chứng chỉ, máy chủ trình chứng chỉ cho máy khách. Máy khách kiểm tra chứng chỉ và xác minh rằng máy chủ đang kết nối kiểm soát khóa riêng tương ứng. Máy chủ không yêu cầu danh tính máy khách ở tầng TLS, vì vậy phiên TLS không tự cung cấp danh tính mật mã của máy khách cho máy chủ.

Luồng khái quát:

```text
Máy khách                                  Máy chủ
   │                                         │
   │──────── ClientHello ──────────────────>│
   │<─────── ServerHello ───────────────────│
   │<─────── Certificate (máy chủ) ─────────│
   │<─────── CertificateVerify ─────────────│
   │<─────── Finished ──────────────────────│
   │                                         │
   │  Kiểm tra chuỗi, tên, thời hạn, mục đích │
   │  và xác minh bằng chứng sở hữu khóa      │
   │                                         │
   │──────── Finished ─────────────────────>│
   │                                         │
   │<══════ kênh TLS được bảo vệ ═══════════>│
```

Sơ đồ tập trung vào các thông điệp xác thực chứng chỉ ở mức khái niệm; thứ tự và chi tiết thông điệp thay đổi theo phiên bản TLS và phương thức thương lượng. Trong một bắt tay chứng chỉ điển hình, máy khách xác minh đường dẫn chứng chỉ máy chủ tới trust anchor được chấp nhận, kiểm tra danh tính máy chủ mong đợi và xác minh bằng chứng sở hữu khóa riêng được ràng buộc với phiên bắt tay.

Sau khi TLS được thiết lập, máy khách có thể gửi thông tin đăng nhập ở tầng ứng dụng, chẳng hạn thông tin tài khoản, token hoặc một cơ chế xác thực khác. Đây là một bước riêng. TLS một chiều tự nó không chứng minh máy khách là người dùng hay dịch vụ nào.

## 2. Xác thực TLS hai chiều bằng chứng chỉ (mTLS)

Trong mTLS, cả hai phía đều xác thực đối tác bằng chứng chỉ. Máy khách xác minh chứng chỉ máy chủ như trong TLS một chiều. Đồng thời, máy chủ yêu cầu máy khách trình chứng chỉ và xác minh chứng chỉ đó theo chính sách dành cho danh tính máy khách.

Luồng khái quát:

```text
Máy khách                                  Máy chủ
   │                                         │
   │──────── ClientHello ──────────────────>│
   │<─────── ServerHello ───────────────────│
   │<─────── Certificate (máy chủ) ─────────│
   │<─────── CertificateVerify ─────────────│
   │<─────── CertificateRequest ────────────│
   │                                         │
   │──────── Certificate (máy khách) ─────>│
   │──────── CertificateVerify ───────────>│
   │──────── Finished ────────────────────>│
   │                                         │
   │  Máy khách xác minh máy chủ             │
   │  Máy chủ xác minh máy khách             │
   │                                         │
   │<══════ kênh TLS được bảo vệ ═══════════>│
```

Trong TLS 1.3, máy chủ gửi `CertificateRequest` để yêu cầu chứng chỉ máy khách trong bắt tay. Máy khách có thể gửi chuỗi `Certificate` và thông điệp `CertificateVerify` để chứng minh quyền kiểm soát khóa riêng tương ứng. Nếu không có chứng chỉ phù hợp hoặc bằng chứng sở hữu khóa không hợp lệ, kết quả phụ thuộc việc máy chủ cấu hình xác thực máy khách là bắt buộc hay tùy chọn. Với chính sách bắt buộc, bắt tay phải thất bại nếu máy khách không cung cấp bằng chứng hợp lệ.

Trong TLS 1.2, xác thực máy khách bằng chứng chỉ cũng được thực hiện trong bắt tay thông qua các thông điệp yêu cầu chứng chỉ, chứng chỉ máy khách và bằng chứng chữ ký tương ứng. Chi tiết giao thức khác TLS 1.3, nhưng nguyên tắc không đổi: máy chủ cần xác minh chứng chỉ và quyền kiểm soát khóa riêng của máy khách.

## 3. So sánh trực tiếp hai mô hình

| Tiêu chí | TLS một chiều bằng chứng chỉ | TLS hai chiều bằng chứng chỉ (mTLS) |
|---|---|---|
| Danh tính được xác thực ở tầng TLS | Máy chủ xác thực với máy khách | Máy chủ và máy khách xác thực lẫn nhau |
| Chứng chỉ máy chủ | Được máy khách xác minh | Được máy khách xác minh |
| Chứng chỉ máy khách | Không bắt buộc ở tầng TLS | Được máy khách trình khi máy chủ yêu cầu |
| Bên kiểm tra chứng chỉ máy khách | Không có trong quy trình TLS một chiều cơ bản | Máy chủ hoặc thành phần kết thúc TLS |
| Bằng chứng sở hữu khóa riêng | Máy chủ chứng minh quyền kiểm soát khóa riêng | Cả máy chủ và máy khách chứng minh quyền kiểm soát khóa riêng của mình |
| Cách nhận diện máy khách | Thường qua xác thực tầng ứng dụng hoặc cơ chế khác | Có thể dựa trên danh tính gắn với chứng chỉ máy khách |
| Quản lý CA tin cậy | Máy khách cần tin cậy CA cấp chứng chỉ máy chủ | Máy khách và máy chủ cần chính sách tin cậy phù hợp cho chứng chỉ đối tác; hai tập CA có thể khác nhau |
| Vận hành | Đơn giản hơn ở phía máy khách | Cần phát hành, phân phối, xoay vòng và thu hồi chứng chỉ cho máy khách |
| Trường hợp thường gặp | Website và dịch vụ công khai | Giao tiếp giữa dịch vụ, thiết bị quản lý, API đối tác và môi trường nội bộ |

Hai mô hình không khác nhau ở mục tiêu mã hóa kênh. Nếu thương lượng thành công, cả hai đều thiết lập khóa phiên để bảo vệ dữ liệu. mTLS bổ sung việc xác minh danh tính máy khách bằng chứng chỉ tại tầng TLS.

## 4. Những gì mỗi bên phải kiểm tra

Xác thực bằng chứng chỉ không chỉ là kiểm tra chữ ký CA. Bên xác thực phải áp dụng chính sách phù hợp với vai trò của chứng chỉ.

### 4.1. Máy khách kiểm tra chứng chỉ máy chủ

Trong cả TLS một chiều và mTLS, máy khách thường cần:

1. Xây dựng đường dẫn từ chứng chỉ máy chủ tới trust anchor được chấp nhận.
2. Xác minh chữ ký của chứng chỉ và các CA trung gian.
3. Kiểm tra thời hạn hiệu lực và trạng thái thu hồi theo chính sách.
4. Đối chiếu tên máy chủ đang kết nối với SAN phù hợp, thường là `dNSName` hoặc `iPAddress`.
5. Kiểm tra Key Usage, Extended Key Usage và các ràng buộc liên quan đến xác thực máy chủ.
6. Xác minh máy chủ chứng minh quyền kiểm soát khóa riêng tương ứng trong phiên bắt tay.

Một chứng chỉ được CA tin cậy ký nhưng có SAN không khớp tên đích vẫn không xác thực được máy chủ mong đợi. Tương tự, chứng chỉ hợp lệ về cấu trúc nhưng hết hạn, bị thu hồi hoặc không phù hợp mục đích sử dụng phải bị từ chối theo chính sách.

### 4.2. Máy chủ kiểm tra chứng chỉ máy khách trong mTLS

Khi xác thực máy khách bằng chứng chỉ, máy chủ thường cần:

1. Yêu cầu chứng chỉ máy khách theo chính sách xác thực.
2. Xây dựng và xác minh đường dẫn chứng chỉ máy khách tới trust anchor được máy chủ chấp nhận.
3. Kiểm tra thời hạn, trạng thái thu hồi và thuật toán mật mã.
4. Kiểm tra Key Usage và EKU có phù hợp vai trò xác thực máy khách hay không.
5. Xác định danh tính máy khách từ trường được chính sách quy định, chẳng hạn SAN chứa URI, DNS hoặc định danh khác.
6. Xác minh chữ ký chứng minh máy khách kiểm soát khóa riêng tương ứng.
7. Ánh xạ danh tính đã xác thực sang quyền truy cập ở tầng ứng dụng.

Máy chủ không nên chấp nhận chứng chỉ máy khách chỉ vì nó được ký bởi một CA công cộng hoặc CA nội bộ nào đó. Tập trust anchor và loại chứng chỉ được chấp nhận cần giới hạn theo miền tin cậy và vai trò của máy khách.

## 5. Hai phía không nhất thiết dùng cùng một CA

“Hai chiều” mô tả hướng xác thực, không có nghĩa hai bên phải dùng cùng một CA, cùng một chứng chỉ hoặc cùng một chính sách. Máy khách có thể tin cậy một tập CA phát hành chứng chỉ máy chủ; máy chủ có thể tin cậy một tập CA riêng phát hành chứng chỉ máy khách.

Ví dụ:

```text
Máy khách xác minh máy chủ:
  Chứng chỉ máy chủ → CA dịch vụ → Trust anchor phía máy khách

Máy chủ xác minh máy khách:
  Chứng chỉ máy khách → CA thiết bị/đối tác → Trust anchor phía máy chủ
```

Tách biệt hai miền tin cậy giúp giảm phạm vi ảnh hưởng. Một CA được phép cấp chứng chỉ cho máy chủ công khai không nhất thiết được phép cấp danh tính cho máy khách nội bộ. Máy chủ có thể giới hạn chứng chỉ máy khách theo CA, policy OID, EKU, SAN hoặc thuộc tính được quản trị.

Việc dùng cùng một CA cho cả hai hướng vẫn có thể hợp lệ nếu chính sách và quy trình cấp phát phân tách rõ vai trò. Tuy nhiên, không nên suy ra quyền xác thực máy khách chỉ từ việc chứng chỉ được ký bởi CA vốn được tin cậy cho xác thực máy chủ.

## 6. Phân biệt xác thực chứng chỉ với cấp quyền

Chứng chỉ giúp xác minh danh tính hoặc thuộc tính của đối tác. Nó không tự quyết định đối tác được phép truy cập tài nguyên nào. Sau khi xác thực máy khách trong mTLS, hệ thống cần ánh xạ danh tính đã xác minh sang quyền.

Ví dụ, chứng chỉ có thể xác nhận máy khách là `service-inventory`. Điều đó không có nghĩa dịch vụ được quyền đọc dữ liệu thanh toán hoặc thay đổi cấu hình quản trị. Chính sách cấp quyền cần xác định:

- Danh tính nào được truy cập tài nguyên nào.
- Những thao tác nào được phép: đọc, ghi, cập nhật, xóa hoặc quản trị.
- Phạm vi dữ liệu và tenant mà danh tính được phép sử dụng.
- Điều kiện bổ sung như môi trường, thời gian, mức độ rủi ro hoặc trạng thái thiết bị.
- Cách thu hồi quyền khi chứng chỉ, tài khoản hoặc quan hệ đối tác thay đổi.

Không nên dùng một giá trị CN hoặc một chuỗi Subject tùy ý làm quy tắc cấp quyền nếu định danh đó không được CA xác minh và chính sách quản lý rõ ràng. Ưu tiên một định danh ổn định, có quy tắc phát hành và ánh xạ được kiểm soát.

## 7. Khi nào nên dùng TLS một chiều?

TLS một chiều thường phù hợp khi mục tiêu chính là bảo đảm máy khách đang kết nối đúng máy chủ và bảo vệ dữ liệu truyền tải. Máy khách có thể là trình duyệt, ứng dụng người dùng hoặc một dịch vụ gọi API công khai.

Ưu điểm:

- Quy trình cấp phát chứng chỉ tập trung chủ yếu ở phía máy chủ.
- Người dùng không cần cài đặt và bảo vệ chứng chỉ máy khách riêng trong mô hình cơ bản.
- Phù hợp với dịch vụ cần tiếp cận nhiều máy khách không được quản trị tập trung.
- Có thể kết hợp xác thực người dùng ở tầng ứng dụng bằng mật khẩu, token hoặc cơ chế định danh khác.

Giới hạn:

- Máy chủ không có danh tính mật mã của máy khách từ TLS một chiều.
- Nếu chỉ dựa vào TLS mà không có xác thực ứng dụng, máy chủ không biết người hoặc dịch vụ nào đang gửi yêu cầu.
- Xác thực ứng dụng phải được thiết kế riêng, bao gồm quản lý thông tin xác thực, thu hồi và cấp quyền.

Ví dụ phù hợp là một website công khai: người dùng cần xác minh website thật, nhưng danh tính người dùng được xác minh sau đó bằng tài khoản hoặc cơ chế đăng nhập riêng.

## 8. Khi nào nên dùng mTLS?

mTLS phù hợp khi cả hai phía cần xác minh danh tính ở tầng kết nối và có khả năng quản lý chứng chỉ cho các bên tham gia. Những trường hợp thường gặp:

- Giao tiếp giữa các dịch vụ nội bộ (service-to-service).
- API đối tác cần xác định chính xác hệ thống gọi.
- Thiết bị hoặc máy móc kết nối tới nền tảng quản lý.
- Kênh quản trị hoặc truyền dữ liệu giữa các thành phần hạ tầng.
- Hệ thống cần giới hạn truy cập theo danh tính mật mã của workload hoặc thiết bị.

Ưu điểm:

- Máy chủ có thể xác minh danh tính máy khách ngay trong bắt tay TLS.
- Chứng chỉ và khóa riêng cung cấp cơ chế định danh không cần gửi mật khẩu dùng chung trong từng yêu cầu.
- Chính sách có thể giới hạn CA, EKU, SAN và thuộc tính chứng chỉ cho từng nhóm máy khách.
- Có thể giảm phụ thuộc vào token tĩnh hoặc thông tin xác thực được phân phối rộng, nếu quy trình cấp và bảo vệ khóa được thiết kế tốt.

Chi phí và giới hạn:

- Mỗi máy khách cần danh tính chứng chỉ và khóa riêng được bảo vệ.
- Cần quy trình cấp phát, gia hạn, thay khóa, thu hồi và phân phối chứng chỉ.
- Máy chủ cần quản lý CA tin cậy, ánh xạ danh tính và chính sách cấp quyền.
- Sự cố CA hoặc khóa riêng có thể ảnh hưởng nhiều kết nối; cần giám sát và ứng phó.
- Tích hợp đối tác có thể phức tạp hơn do phải phối hợp trust store, định danh và chu kỳ vòng đời.

## 9. mTLS bắt buộc và mTLS tùy chọn

Máy chủ có thể yêu cầu chứng chỉ máy khách theo hai cách chính:

- **Bắt buộc (required):** máy khách phải cung cấp chứng chỉ phù hợp và chứng minh quyền kiểm soát khóa riêng. Nếu thiếu chứng chỉ hoặc xác minh thất bại, kết nối không được chấp nhận theo chính sách.
- **Tùy chọn (optional):** máy chủ yêu cầu hoặc cho phép chứng chỉ nhưng có thể tiếp tục kết nối khi máy khách không cung cấp, tùy cấu hình và giao thức. Ứng dụng phải phân biệt rõ kết nối không có danh tính chứng chỉ với kết nối đã xác thực bằng chứng chỉ.

Chế độ tùy chọn hữu ích trong giai đoạn chuyển đổi hoặc khi một điểm cuối phục vụ nhiều nhóm máy khách. Tuy nhiên, nếu ứng dụng vô tình coi mọi kết nối TLS thành công là đã xác thực máy khách, chế độ tùy chọn có thể tạo ra lỗ hổng cấp quyền.

Một thiết kế an toàn cần xác định rõ hành vi khi:

| Tình huống | mTLS bắt buộc | mTLS tùy chọn |
|---|---|---|
| Máy khách gửi chứng chỉ hợp lệ | Tiếp tục nếu các kiểm tra khác đạt | Có thể tiếp tục với danh tính chứng chỉ đã xác minh |
| Máy khách không gửi chứng chỉ | Từ chối xác thực máy khách | Có thể tiếp tục với trạng thái chưa xác thực bằng chứng chỉ |
| Chứng chỉ sai chuỗi hoặc hết hạn | Từ chối | Thông thường từ chối chứng chỉ không hợp lệ; không nên hạ xuống trạng thái đã xác thực |
| Chứng chỉ hợp lệ nhưng danh tính không được cấp quyền | TLS có thể xác thực thành công, ứng dụng phải từ chối thao tác | Ứng dụng phải từ chối thao tác tương tự |

Không nên biến lỗi xác minh chứng chỉ thành một lần đăng nhập ẩn danh rồi tiếp tục cho phép tài nguyên cần mTLS. Nếu có chế độ dự phòng, phải xác định riêng tài nguyên và quyền được phép trong chế độ đó.

## 10. Quy trình triển khai mTLS ở mức tổng quát

Một triển khai mTLS cần quản lý cả hai phía của quan hệ xác thực:

1. **Xác định danh tính và phạm vi:** liệt kê dịch vụ, thiết bị hoặc đối tác cần được xác thực; xác định định danh nào sẽ được đưa vào chứng chỉ.
2. **Thiết kế miền CA:** quyết định CA nào được phép phát hành chứng chỉ máy chủ và CA nào được phép phát hành chứng chỉ máy khách; xác định trust anchor tương ứng.
3. **Tạo và bảo vệ khóa:** mỗi bên tạo cặp khóa riêng; khóa riêng được lưu trong kho khóa phù hợp và không phân phối cùng chứng chỉ công khai.
4. **Yêu cầu và phát hành chứng chỉ:** gửi khóa công khai và thông tin nhận diện; CA xác minh danh tính hoặc quyền kiểm soát theo chính sách.
5. **Cấu hình phía máy chủ:** cài chứng chỉ máy chủ, chuỗi cần thiết, khóa riêng và chính sách yêu cầu chứng chỉ máy khách.
6. **Cấu hình phía máy khách:** cài trust anchor để xác minh máy chủ; cài chứng chỉ máy khách và quyền sử dụng khóa riêng nếu mTLS yêu cầu.
7. **Xây dựng chính sách xác minh:** quy định kiểm tra chuỗi, SAN, EKU, Key Usage, thời hạn, thu hồi và thuật toán ở cả hai hướng.
8. **Ánh xạ danh tính sang quyền:** định nghĩa danh tính chứng chỉ nào được phép gọi tài nguyên và thao tác cụ thể.
9. **Kiểm thử:** thử chứng chỉ hợp lệ, thiếu chứng chỉ, sai CA, sai SAN, hết hạn, bị thu hồi, sai EKU và khóa không khớp.
10. **Triển khai và giám sát:** theo dõi lỗi bắt tay, chứng chỉ sắp hết hạn, thay đổi CA, lỗi ánh xạ danh tính và hành vi bất thường.

## 11. Quản lý vòng đời chứng chỉ máy khách

mTLS làm tăng số lượng chứng chỉ cần quản lý vì không chỉ máy chủ mà cả máy khách cũng có thể sở hữu chứng chỉ. Mỗi danh tính máy khách cần được theo dõi trong suốt vòng đời:

- **Cấp phát:** xác minh danh tính dịch vụ, thiết bị hoặc đối tác trước khi phát hành.
- **Phân phối:** gửi chứng chỉ công khai và chuỗi cần thiết; bảo vệ khóa riêng trong môi trường của chủ thể.
- **Sử dụng:** giới hạn khóa cho mục đích xác thực máy khách và đúng danh tính.
- **Gia hạn:** phát hành chứng chỉ mới trước khi hết hạn, xác minh lại danh tính theo chính sách.
- **Thay khóa:** tạo cặp khóa mới khi đến chu kỳ hoặc khi có nguy cơ xâm phạm.
- **Thu hồi:** vô hiệu hóa chứng chỉ khi thiết bị mất, dịch vụ ngừng hoạt động, khóa bị lộ hoặc đối tác không còn được phép.
- **Ngừng sử dụng:** xóa hoặc vô hiệu hóa khóa cũ, cập nhật danh sách danh tính và quyền liên quan.

Máy chủ cần kiểm tra trạng thái thu hồi theo chính sách và có cách áp dụng thay đổi quyền. Nếu danh tính máy khách bị thu hồi nhưng session cache hoặc ticket cũ vẫn được chấp nhận, thay đổi có thể chưa có hiệu lực ngay. Cần quản lý session resumption và kết nối đang mở cùng vòng đời chứng chỉ.

## 12. Những lỗi thường gặp khi triển khai mTLS

- **Chỉ cài chứng chỉ máy khách mà không kiểm tra nó:** cần xác minh chuỗi, thời hạn, EKU, SAN, trạng thái thu hồi và proof of possession.
- **Tin mọi CA trong trust store:** giới hạn CA được phép phát hành danh tính máy khách cho đúng miền tin cậy.
- **Dùng cùng chính sách cho chứng chỉ máy chủ và máy khách:** hai vai trò có thể cần EKU, định danh và tập CA khác nhau.
- **Nhầm xác thực với cấp quyền:** chứng chỉ hợp lệ không tự cho phép truy cập mọi tài nguyên.
- **Coi mTLS tùy chọn là bắt buộc:** ứng dụng phải biết kết nối có thực sự xác thực máy khách bằng chứng chỉ hay không.
- **Chấp nhận chứng chỉ sai rồi hạ cấp âm thầm:** lỗi xác minh không nên biến thành danh tính ẩn danh có quyền cao.
- **Không quản lý thu hồi:** chứng chỉ của dịch vụ hoặc thiết bị đã ngừng hoạt động vẫn có thể được chấp nhận nếu không cập nhật trạng thái.
- **Không thay đổi session ticket khi thu hồi khẩn cấp:** phiên cũ có thể tiếp tục kế thừa danh tính đã xác thực trước đó.
- **Dùng một chứng chỉ cho nhiều danh tính không liên quan:** phạm vi ảnh hưởng khi khóa bị lộ sẽ rộng hơn.
- **Không bảo vệ khóa riêng máy khách:** việc phân phối tệp khóa không kiểm soát có thể làm mất giá trị của mTLS.
- **Không giám sát thời hạn:** chứng chỉ máy khách hết hạn có thể gây lỗi diện rộng nếu không có cảnh báo và kế hoạch gia hạn.

## 13. Tình huống minh họa

### 13.1. Website công khai

Một người dùng truy cập website. Trình duyệt xác minh chứng chỉ máy chủ và tên miền, sau đó thiết lập kênh TLS. Website xác thực người dùng bằng tài khoản hoặc một cơ chế ở tầng ứng dụng. Đây là mô hình TLS một chiều bằng chứng chỉ ở tầng TLS.

### 13.2. Hai dịch vụ nội bộ gọi nhau

Dịch vụ A kết nối tới dịch vụ B. A xác minh chứng chỉ máy chủ của B. B đồng thời yêu cầu A trình chứng chỉ máy khách. B xác minh CA, danh tính dịch vụ và bằng chứng sở hữu khóa riêng của A. Sau đó, B ánh xạ danh tính A sang quyền gọi API. Đây là mTLS.

### 13.3. Đối tác tích hợp API

Một tổ chức cho phép đối tác gọi API qua mTLS. Mỗi đối tác được cấp một chứng chỉ máy khách với định danh riêng. Máy chủ chỉ tin cậy CA hoặc hồ sơ phát hành được phê duyệt cho đối tác; danh tính trong chứng chỉ được ánh xạ sang phạm vi API được cấp. Khi hợp đồng kết thúc, chứng chỉ bị thu hồi và quyền liên quan bị xóa; session cũ cũng được xử lý theo chính sách.

## 14. Danh sách rà soát lựa chọn mô hình

Trước khi chọn TLS một chiều hoặc mTLS, hãy xác nhận:

- Có cần xác minh danh tính máy khách ở tầng TLS hay chỉ cần xác minh máy chủ?
- Máy khách có được quản trị tập trung để có thể cấp, bảo vệ và xoay vòng chứng chỉ không?
- Danh tính máy khách được xác minh bởi CA nào và trust anchor nào được máy chủ chấp nhận?
- Chứng chỉ máy khách có EKU, SAN, Key Usage và thời hạn phù hợp không?
- Máy chủ xử lý thế nào khi thiếu chứng chỉ, chứng chỉ không hợp lệ hoặc danh tính không được cấp quyền?
- Danh tính chứng chỉ được ánh xạ sang quyền ở tầng ứng dụng ra sao?
- Có quy trình thu hồi, gia hạn, thay khóa và xử lý chứng chỉ bị lộ không?
- Session resumption và kết nối đang mở được xử lý thế nào khi danh tính hoặc quyền thay đổi?
- Có giám sát lỗi bắt tay, chứng chỉ sắp hết hạn và hoạt động sử dụng khóa bất thường không?
- Các bên có thể kiểm thử và phối hợp cập nhật trust store khi CA hoặc chính sách thay đổi không?

TLS một chiều bằng chứng chỉ xác thực máy chủ với máy khách và phù hợp khi danh tính máy khách được xử lý ở tầng khác hoặc không cần xác thực tại TLS. mTLS xác thực cả hai phía, giúp máy chủ nhận diện máy khách bằng chứng chỉ và bằng chứng sở hữu khóa riêng. Đổi lại, mTLS đòi hỏi quản lý danh tính, CA, chứng chỉ, khóa, thu hồi và cấp quyền cho máy khách một cách có hệ thống. Trong cả hai mô hình, cần tách bạch xác thực chứng chỉ với cấp quyền, đồng thời bảo đảm mọi quyết định dựa trên đúng trust anchor và chính sách của bên xác thực.

## Tài liệu chuẩn tham khảo

- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- RFC 5246 — The Transport Layer Security (TLS) Protocol Version 1.2.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
