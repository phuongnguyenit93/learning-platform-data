# Xác thực người dùng bằng chứng chỉ và thẻ thông minh

Xác thực người dùng bằng chứng chỉ số sử dụng cặp khóa mật mã để chứng minh danh tính. Trong mô hình thẻ thông minh (smart card), khóa riêng thường được tạo và lưu bên trong thẻ hoặc một vật mang khóa an toàn tương đương. Người dùng đưa thẻ vào đầu đọc, mở khóa thao tác bằng PIN hoặc cơ chế xác minh cục bộ được chính sách cho phép, rồi thực hiện một phép toán mật mã để chứng minh quyền sử dụng khóa riêng. Hệ thống xác minh chữ ký bằng khóa công khai trong chứng chỉ và kiểm tra danh tính, chuỗi tin cậy cùng các chính sách liên quan.

Thẻ thông minh thường kết hợp hai yếu tố: vật mang khóa mà người dùng sở hữu và PIN mà người dùng biết. Việc có thẻ không tự động chứng minh người đang cầm thẻ là chủ thể hợp pháp; PIN, quy trình cấp phát, xác minh chứng chỉ và kiểm soát phiên đều góp phần tạo nên quy trình xác thực hoàn chỉnh.

Bài học tập trung vào mô hình xác thực bằng chứng chỉ và thẻ thông minh ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, hệ điều hành, thư viện hoặc nền tảng triển khai.

## Vai trò của chứng chỉ và thẻ thông minh

Chứng chỉ số và thẻ thông minh có vai trò bổ sung cho nhau:

- **Chứng chỉ số:** liên kết khóa công khai với danh tính người dùng theo chính sách của CA.
- **Khóa riêng:** tạo chữ ký hoặc thực hiện thao tác mật mã chứng minh quyền sử dụng khóa tương ứng; thường được giữ trong thẻ và không cho phép xuất trực tiếp.
- **Thẻ thông minh:** vật mang khóa và có thể thực hiện thao tác mật mã bên trong thiết bị.
- **PIN:** mở khóa quyền sử dụng khóa trên thẻ theo chính sách của thẻ; PIN thường được xác minh cục bộ bởi thẻ hoặc thiết bị bảo mật.
- **Đầu đọc và thành phần trung gian:** cung cấp kênh giao tiếp giữa thẻ và thiết bị sử dụng, chuyển yêu cầu mật mã đến đúng thẻ.
- **Relying party:** hệ thống nhận kết quả xác thực, kiểm tra chứng chỉ và quyết định có chấp nhận danh tính hay không.

Thẻ không phải là chứng chỉ, và chứng chỉ không phải là khóa riêng. Thẻ có thể chứa một hoặc nhiều chứng chỉ cùng các khóa tương ứng. Chứng chỉ có thể được công bố hoặc sao chép để kiểm tra; khóa riêng phải được bảo vệ. Một bản sao chứng chỉ không đủ để giả mạo chủ thẻ nếu không có khả năng sử dụng khóa riêng tương ứng.

| Thành phần | Dữ liệu hoặc khả năng | Trách nhiệm bảo mật |
|---|---|---|
| Chứng chỉ người dùng | Khóa công khai, định danh, issuer, thời hạn, Key Usage/EKU | Kiểm tra chuỗi, danh tính, mục đích và trạng thái |
| Khóa riêng trên thẻ | Tạo chữ ký hoặc thực hiện thao tác được phép | Bảo vệ khỏi sao chép và giới hạn quyền sử dụng |
| PIN người dùng | Xác minh quyền mở khóa thao tác trên thẻ | Giữ bí mật, giới hạn lần thử và chống quan sát |
| Thẻ và đầu đọc | Lưu trữ, xử lý và truyền lệnh mật mã | Bảo vệ vật lý, firmware, giao tiếp và quyền truy cập |
| Middleware hoặc dịch vụ xác thực | Kết nối ứng dụng với thẻ và định dạng chứng chỉ | Xác minh nguồn, giới hạn quyền và cập nhật an toàn |
| Hệ thống danh tính | Ánh xạ chứng chỉ thành tài khoản/principal | Duy trì ánh xạ duy nhất và trạng thái tài khoản |
| Relying party | Quyết định chấp nhận danh tính và cấp quyền | Xác minh độc lập và áp dụng authorization |

## Thẻ thông minh như một yếu tố sở hữu

Thẻ thông minh là vật mang khóa mà người dùng được cấp và có trách nhiệm bảo quản. Khi khóa riêng được tạo bên trong thẻ và được cấu hình không thể xuất, việc sao chép tệp chứng chỉ không tạo ra bản sao khóa riêng. Người dùng cần có thẻ để thực hiện thao tác ký hoặc xác thực.

Mô hình này thường được xem là yếu tố sở hữu (something you have). Khi thao tác cần PIN, quy trình bổ sung yếu tố kiến thức (something you know). Sự kết hợp này có thể tạo xác thực đa yếu tố nếu hai yếu tố được kiểm tra độc lập và đúng cách.

Tuy nhiên, không nên coi mọi quy trình dùng thẻ đều tự động là MFA. Nếu thẻ không yêu cầu PIN hoặc xác minh người dùng, hệ thống có thể chỉ xác minh possession. Nếu PIN được nhập vào một thiết bị bị kiểm soát hoặc được lưu ở nơi không an toàn, yếu tố kiến thức có thể bị lộ. Nếu người dùng cho người khác mượn cả thẻ lẫn PIN, sự tách biệt hai yếu tố mất ý nghĩa.

### PIN mở khóa thẻ khác với mật khẩu tài khoản

PIN thường được thẻ hoặc thiết bị bảo mật kiểm tra để cho phép sử dụng khóa riêng. PIN không nhất thiết được gửi đến máy chủ xác thực và không phải là mật khẩu dùng để đăng nhập trực tiếp vào tài khoản mạng. Trong mô hình đúng, hệ thống từ xa nhận bằng chứng mật mã được tạo bằng khóa riêng, chứ không nhận PIN của người dùng.

Các nguyên tắc quan trọng:

- PIN chỉ nên được nhập vào giao diện hoặc thiết bị được tin cậy và được thiết kế để chuyển PIN đến thẻ an toàn.
- PIN không được ghi vào log, tệp cấu hình, lịch sử lệnh hoặc hệ thống giám sát.
- Không gửi PIN qua email, tin nhắn hoặc yêu cầu hỗ trợ không được xác minh.
- Số lần nhập sai cần được giới hạn để giảm khả năng đoán PIN.
- Chính sách cần quy định việc mở khóa, đặt lại PIN và xử lý khi thẻ bị khóa.
- PIN quản trị hoặc mã mở khóa (nếu có) phải được quản lý riêng với PIN người dùng.

PIN thường có độ dài và quy tắc khác mật khẩu tài khoản. Không nên giả định chính sách mật khẩu của hệ thống đăng nhập có thể áp dụng nguyên xi cho PIN trên thẻ. Cần tuân thủ khả năng bảo vệ và giới hạn thử của thiết bị, đồng thời có quy trình hỗ trợ người dùng không làm lộ khóa.

## Thành phần của một hệ thống xác thực bằng thẻ

Một triển khai điển hình có thể gồm các thành phần:

1. **Thẻ thông minh:** chứa khóa riêng, chứng chỉ và cơ chế kiểm tra PIN hoặc xác minh cục bộ.
2. **Đầu đọc thẻ:** kết nối vật lý với thẻ và chuyển các lệnh trao đổi dữ liệu.
3. **Thiết bị người dùng:** máy trạm, thiết bị đầu cuối hoặc thiết bị chuyên dụng mà người dùng sử dụng.
4. **Thành phần trung gian:** driver, middleware hoặc dịch vụ thẻ giúp ứng dụng truy cập chứng chỉ và yêu cầu phép toán mật mã.
5. **Hệ thống xác thực:** giao thức hoặc dịch vụ nhận chứng chỉ, yêu cầu bằng chứng sở hữu khóa và xác minh phản hồi.
6. **PKI:** CA, RA, kho công bố và cơ chế thu hồi chứng chỉ.
7. **Nguồn danh tính:** hệ thống tài khoản, thư mục hoặc cơ sở dữ liệu ánh xạ chứng chỉ với người dùng.
8. **Relying party:** ứng dụng hoặc dịch vụ quyết định chấp nhận danh tính và áp dụng quyền.

```mermaid
flowchart LR
    U[Người dùng] -->|Đưa thẻ vào| R[Đầu đọc]
    R <--> C[Thẻ thông minh\nChứng chỉ và khóa riêng]
    U -->|Nhập PIN| C
    C <--> M[Middleware / thành phần trung gian]
    M <--> A[Ứng dụng hoặc dịch vụ xác thực]
    A --> P[PKI và trust store]
    A --> I[Hệ thống danh tính]
    A --> Z[Authorization]
```

Sơ đồ thể hiện các trách nhiệm logic; một số thành phần có thể được tích hợp. Dù kiến trúc cụ thể khác nhau, cần xác định nơi PIN được xử lý, nơi khóa riêng thực hiện phép toán, nơi chứng chỉ được xác minh và nơi quyền truy cập được quyết định.

## Quy trình xác thực người dùng bằng chứng chỉ

Một quy trình challenge-response điển hình có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Thẻ thông minh
    participant S as Dịch vụ xác thực
    participant P as PKI / trust store
    participant I as Hệ thống danh tính
    U->>S: Bắt đầu đăng nhập
    S-->>U: Gửi thử thách mới
    U->>C: Chọn chứng chỉ và nhập PIN
    C->>C: Kiểm tra PIN và quyền sử dụng khóa
    C-->>U: Tạo chữ ký trên thử thách
    U->>S: Gửi chứng chỉ và chữ ký
    S->>P: Xác minh chuỗi, thời hạn, mục đích và trạng thái
    P-->>S: Kết quả xác minh chứng chỉ
    S->>S: Kiểm tra chữ ký và tính mới của thử thách
    S->>I: Ánh xạ chứng chỉ thành principal
    I-->>S: Trạng thái tài khoản và thuộc tính danh tính
    S->>S: Áp dụng chính sách xác thực và authorization
    S-->>U: Chấp nhận hoặc từ chối
```

Luồng có thể khác tùy giao thức. Một số hệ thống dùng TLS client authentication; một số dùng giao thức đăng nhập doanh nghiệp hoặc cơ chế xác thực thiết bị. Điểm cốt lõi là dịch vụ phải gửi hoặc tham gia vào một thử thách mới được ràng buộc với phiên, còn thẻ dùng khóa riêng tạo bằng chứng mà dịch vụ có thể xác minh bằng khóa công khai.

### Các bước xác minh phía dịch vụ

Khi nhận chứng chỉ và chữ ký, dịch vụ không nên chỉ kiểm tra chữ ký thành công. Nó cần thực hiện các bước phù hợp:

1. Xây dựng chuỗi chứng chỉ đến trust anchor được cấu hình chấp nhận.
2. Kiểm tra chữ ký, thời hạn, Basic Constraints, Key Usage và EKU.
3. Kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc cơ chế được chính sách quy định.
4. Đối chiếu định danh trong SAN hoặc trường được profile công nhận với danh tính người dùng mong đợi.
5. Xác minh chữ ký phản hồi bằng khóa công khai trong chứng chỉ.
6. Kiểm tra thử thách chưa hết hạn, chưa được dùng và gắn với đúng phiên/dịch vụ.
7. Ánh xạ chứng chỉ thành principal duy nhất; kiểm tra tài khoản còn hoạt động.
8. Áp dụng chính sách xác thực và phân quyền riêng.

Chữ ký hợp lệ chỉ chứng minh phản hồi được tạo bởi bên có khả năng sử dụng khóa riêng tương ứng. Nếu chứng chỉ không được tin cậy, đã hết hạn, bị thu hồi, sai mục đích hoặc ánh xạ sang tài khoản bị vô hiệu hóa, dịch vụ vẫn phải từ chối.

## Chứng chỉ và khóa trên thẻ

Thẻ có thể chứa một hoặc nhiều cặp khóa và chứng chỉ. Ví dụ, người dùng có thể có chứng chỉ dành cho xác thực, chứng chỉ ký tài liệu và chứng chỉ mã hóa dữ liệu. Tách mục đích giúp áp dụng chính sách và vòng đời phù hợp cho từng loại khóa.

| Loại chứng chỉ/khóa | Mục đích | Điểm cần chú ý |
|---|---|---|
| Xác thực người dùng | Chứng minh danh tính trong đăng nhập hoặc kết nối | EKU và profile phải cho phép mục đích xác thực thích hợp |
| Ký số tài liệu | Ký tài liệu hoặc giao dịch để kiểm tra nguồn gốc và toàn vẹn | Cần quy trình xác nhận ý định ký và bảo vệ nội dung được ký |
| Mã hóa dữ liệu | Hỗ trợ bảo vệ hoặc khôi phục dữ liệu theo chính sách | Cần quy trình lưu giữ/khôi phục khóa phù hợp, không dùng tùy tiện khóa xác thực |

Không nên dùng một khóa cho mọi mục đích nếu chính sách và kiến trúc yêu cầu tách biệt. Việc dùng chung có thể khiến sự cố ở một mục đích ảnh hưởng đến các mục đích khác và làm phức tạp quy trình thu hồi. CA cần phát hành chứng chỉ với Key Usage và EKU đúng; relying party cần kiểm tra chúng thay vì chỉ dựa vào việc chứng chỉ nằm trên thẻ.

### Tạo khóa trong thẻ và thuộc tính không thể xuất

Một thiết kế thường ưu tiên tạo khóa riêng ngay trong thẻ hoặc phần cứng bảo vệ để giảm nguy cơ khóa xuất hiện dưới dạng tệp trên máy trạm. Khi khóa được đánh dấu không thể xuất, hệ thống bên ngoài chỉ gửi yêu cầu thực hiện thao tác; thẻ trả về chữ ký hoặc kết quả mật mã.

Thuộc tính không thể xuất làm giảm nguy cơ sao chép vật liệu khóa, nhưng không loại bỏ mọi nguy cơ. Nếu kẻ tấn công chiếm quyền điều khiển máy trạm, lấy được thẻ và PIN hoặc điều khiển phiên người dùng đã mở khóa thẻ, họ có thể yêu cầu thẻ thực hiện thao tác trong giới hạn quyền. Do đó, bảo vệ endpoint, PIN, thời gian mở khóa, giao diện xác nhận và giám sát sử dụng khóa vẫn rất quan trọng.

## Quản lý PIN và trạng thái thẻ

Thẻ có thể giới hạn số lần nhập PIN sai. Sau số lần thử vượt ngưỡng, thẻ có thể khóa chức năng xác thực cho đến khi được mở khóa theo quy trình quản trị. Điều này giảm khả năng đoán PIN nhưng có thể gây gián đoạn cho người dùng hợp lệ.

Chính sách vận hành cần quy định:

- Cách cấp PIN ban đầu và xác minh người nhận thẻ.
- Cách người dùng thay PIN qua giao diện đáng tin cậy.
- Số lần thử sai và hành vi khi thẻ bị khóa.
- Ai có quyền mở khóa hoặc cấp lại PIN; cần xác minh danh tính ra sao.
- Cách xử lý mã quản trị hoặc mã mở khóa nếu thẻ hỗ trợ.
- Cách hủy quyền truy cập khi thẻ mất, bị đánh cắp hoặc người dùng không còn đủ điều kiện.
- Cách xử lý khi PIN có thể đã bị lộ dù thẻ chưa mất.

Không nên dùng một PIN mặc định chung cho nhiều người hoặc ghi PIN lên thẻ. PIN ban đầu nên được phân phối qua kênh phù hợp, tách biệt với việc bàn giao thẻ khi chính sách yêu cầu. Bộ phận hỗ trợ không nên yêu cầu người dùng đọc PIN qua điện thoại hoặc gửi PIN qua hệ thống ticket.

### PIN cache và khóa thẻ sau khi đăng nhập

Một số môi trường có thể cache trạng thái PIN đã xác minh trong một khoảng thời gian hoặc cho phép thẻ tiếp tục thực hiện thao tác mà không yêu cầu nhập lại PIN ở mỗi lần. Cách này cải thiện trải nghiệm nhưng làm tăng tầm quan trọng của bảo vệ thiết bị và phiên làm việc.

Chính sách cần xác định thời gian mở khóa, điều kiện yêu cầu nhập PIN lại, hành vi khi rút thẻ và cách xử lý khi màn hình bị khóa. Rút thẻ có thể làm một số ứng dụng khóa phiên hoặc yêu cầu xác thực lại, nhưng không đảm bảo mọi kết nối, token hoặc tác vụ nền đều tự chấm dứt. Hệ thống cần quản lý riêng phiên ứng dụng và credential đã được cấp.

## Ánh xạ chứng chỉ với tài khoản người dùng

Sau khi xác minh chứng chỉ, dịch vụ cần xác định principal tương ứng. Ánh xạ thường dựa trên SAN hoặc một định danh được profile chứng chỉ quy định. Ví dụ, một chứng chỉ có thể chứa URI định danh, UPN hoặc một thuộc tính khác được tổ chức quản lý.

Nguyên tắc ánh xạ:

- Dùng định danh duy nhất và có namespace rõ ràng.
- Xác định trường nào là nguồn danh tính chuẩn; không tự chọn CN hoặc email chỉ vì dễ đọc.
- Kiểm tra issuer và profile phát hành khi cần phân biệt các miền CA.
- Không cho phép hai tài khoản khác nhau cùng ánh xạ vào một định danh mơ hồ.
- Xử lý thay đổi tên, đổi tổ chức, đổi tài khoản và hợp nhất danh tính có kiểm soát.
- Kiểm tra trạng thái tài khoản và quyền hiện tại sau khi ánh xạ.

Không nên ánh xạ chỉ dựa trên tên hiển thị vì tên có thể trùng hoặc thay đổi. Nếu chứng chỉ chứa nhiều SAN, chính sách phải quy định trường nào được dùng và xử lý trường hợp các định danh mâu thuẫn. Một chứng chỉ có thể hợp lệ theo PKI nhưng ánh xạ tới tài khoản không tồn tại hoặc đã bị vô hiệu hóa; trong trường hợp đó, xác thực ứng dụng phải bị từ chối.

### Chứng chỉ người dùng và tài khoản đã thay đổi

Khi người dùng đổi phòng ban, đổi vai trò hoặc nghỉ việc, hệ thống danh tính phải cập nhật quyền và trạng thái tài khoản. Không phải mọi thay đổi đều yêu cầu thu hồi chứng chỉ nếu chứng chỉ chỉ xác nhận danh tính và khóa vẫn an toàn. Tuy nhiên, nếu chứng chỉ chứa thuộc tính quyền đã lỗi thời, người dùng không còn thuộc tổ chức hoặc khóa có nguy cơ bị lộ, cần đánh giá cấp lại hoặc thu hồi.

Việc vô hiệu hóa tài khoản không tự động làm chứng chỉ mất hiệu lực ở mọi relying party. Một hệ thống khác có thể vẫn chấp nhận chứng chỉ nếu không kiểm tra trạng thái principal. Ngược lại, thu hồi chứng chỉ không tự động thu hồi access token hoặc phiên đã cấp. Cần phối hợp quản lý tài khoản, chứng chỉ, phiên và token.

## Vòng đời cấp phát và bàn giao thẻ

Quy trình cấp thẻ cần liên kết thẩm tra danh tính, tạo khóa, phát hành chứng chỉ và bàn giao vật mang khóa cho đúng người.

Một quy trình tham khảo:

1. Xác minh danh tính người dùng theo chính sách của tổ chức.
2. Xác nhận người dùng có quyền được cấp thẻ và loại chứng chỉ tương ứng.
3. Tạo hoặc đăng ký thẻ theo quy trình được kiểm soát; ưu tiên tạo khóa trong thẻ khi phù hợp.
4. Tạo yêu cầu chứng chỉ từ khóa công khai và xác minh bằng chứng sở hữu khóa.
5. CA phát hành chứng chỉ đúng định danh, Key Usage, EKU và thời hạn.
6. Liên kết chứng chỉ với tài khoản/principal trong nguồn danh tính có thẩm quyền.
7. Bàn giao thẻ trực tiếp hoặc qua quy trình xác minh người nhận; cấp PIN qua kênh phù hợp.
8. Hướng dẫn người dùng bảo quản thẻ, PIN, cách khóa thẻ và cách báo mất.
9. Ghi nhận owner, serial thẻ, fingerprint/serial chứng chỉ và trạng thái cấp phát trong danh mục quản lý.
10. Kiểm thử đăng nhập và các chính sách cần thiết trước khi đưa thẻ vào sử dụng.

```mermaid
flowchart TD
    A[Thẩm tra danh tính và quyền được cấp] --> B[Đăng ký thẻ và tạo khóa]
    B --> C[Tạo yêu cầu chứng chỉ]
    C --> D[CA kiểm tra và phát hành]
    D --> E[Ánh xạ chứng chỉ với tài khoản]
    E --> F[Bàn giao thẻ và PIN an toàn]
    F --> G[Kiểm thử xác thực và hướng dẫn người dùng]
    G --> H[Theo dõi, gia hạn, thu hồi hoặc thay thế]
```

Người nhận cần được xác minh độc lập với người tạo yêu cầu khi mức rủi ro yêu cầu phân tách nhiệm vụ. Thẻ được gửi qua bưu chính hoặc bên giao nhận cần có quy trình xác minh người nhận và xử lý khi giao thất bại. Không nên bàn giao thẻ cho người khác chỉ dựa trên tên hiển thị hoặc mã nhân viên không được xác minh.

## Mất thẻ, bị đánh cắp hoặc nghi lộ PIN

Khi thẻ mất hoặc bị đánh cắp, tổ chức cần xem xét khả năng người khác có thể sử dụng khóa riêng. Nếu thẻ được bảo vệ bằng PIN mạnh và chưa bị mở khóa, rủi ro có thể khác với tình huống thẻ bị mất cùng PIN hoặc thiết bị đã mở khóa. Tuy nhiên, không nên trì hoãn báo cáo chỉ vì tin rằng PIN sẽ ngăn mọi truy cập.

Quy trình phản ứng nên gồm:

1. Tiếp nhận báo cáo, xác minh người báo và ghi thời điểm, hoàn cảnh mất thẻ.
2. Xác định thẻ, chứng chỉ, khóa, người dùng và mọi hệ thống phụ thuộc.
3. Vô hiệu hóa quyền sử dụng thẻ hoặc principal theo cơ chế quản lý danh tính nếu có.
4. Yêu cầu CA thu hồi chứng chỉ liên quan khi chính sách hoặc đánh giá rủi ro yêu cầu.
5. Cập nhật CRL/OCSP và kiểm tra các relying party quan trọng nhận trạng thái mới.
6. Thu hồi phiên, token và credential đã được cấp dựa trên danh tính có thể bị ảnh hưởng.
7. Cấp thẻ mới, tạo khóa mới và phát hành chứng chỉ mới sau khi xác minh cần thiết.
8. Cập nhật danh mục, owner, lịch sử sự cố và xác nhận thẻ cũ không còn được tin cậy.

Nếu chỉ nghi lộ PIN nhưng thẻ vẫn do người dùng kiểm soát, có thể cần khóa thẻ, thay PIN hoặc thực hiện quy trình mở khóa an toàn. Nếu có dấu hiệu thiết bị người dùng bị xâm phạm hoặc PIN bị ghi lại, cần đánh giá cả khả năng kẻ tấn công đã sử dụng thẻ trong thời gian đó. Thay PIN không khắc phục được việc khóa riêng đã bị sao chép hoặc thẻ đã bị điều khiển trái phép.

### Thu hồi chứng chỉ và vô hiệu hóa tài khoản là hai việc riêng

Vô hiệu hóa tài khoản ngăn principal tiếp tục nhận quyền trong các hệ thống kiểm tra trạng thái tài khoản. Thu hồi chứng chỉ làm thay đổi trạng thái PKI để relying party có thể từ chối chứng chỉ. Trong sự cố mất thẻ, có thể cần cả hai vì chứng chỉ có thể được dùng ở nhiều dịch vụ không chia sẻ cùng hệ thống tài khoản.

Sau khi thu hồi, các hệ thống vẫn có thể dùng CRL/OCSP cache cũ hoặc giữ phiên đã xác thực. Cần xem xét độ trễ cập nhật, kết nối dài hạn và token. Việc CA công bố thu hồi không tự động xóa chứng chỉ khỏi thẻ hoặc đóng mọi phiên đang mở.

## Gia hạn, thay thế và thu hồi trong vòng đời thẻ

Thẻ và chứng chỉ có vòng đời liên quan nhưng không nhất thiết trùng nhau. Một thẻ có thể chứa chứng chỉ sắp hết hạn trong khi phần cứng vẫn hoạt động; chứng chỉ có thể được gia hạn hoặc thay mới theo chính sách. Ngược lại, thẻ có thể hỏng hoặc bị thu hồi trước khi chứng chỉ hết hạn.

| Sự kiện | Hành động cần xem xét |
|---|---|
| Chứng chỉ sắp hết hạn | Xác minh tài khoản và quyền, tạo khóa mới nếu chính sách yêu cầu, cấp và cài chứng chỉ mới |
| Thẻ hỏng | Xác định khóa có thể khôi phục theo chính sách hay phải tạo mới; thu hồi chứng chỉ nếu không còn khả năng kiểm soát khóa |
| Người dùng đổi tên hoặc định danh | Cập nhật nguồn danh tính và cấp chứng chỉ mới nếu định danh trong chứng chỉ cần thay đổi |
| Người dùng chuyển vai trò | Cập nhật quyền; chỉ cấp lại chứng chỉ nếu chứng chỉ chứa thuộc tính vai trò hoặc định danh cần thay đổi |
| Người dùng nghỉ việc | Vô hiệu hóa tài khoản, xử lý phiên/token, thu hồi thẻ và chứng chỉ theo chính sách |
| Khóa riêng nghi bị lộ | Thu hồi chứng chỉ, thay khóa và đánh giá các chữ ký/xác thực đã thực hiện |
| Thay thẻ do nâng cấp hoặc hết vòng đời | Cấp thẻ mới, tạo hoặc chuyển khóa theo chính sách, xác minh triển khai và gỡ thẻ cũ |

Không nên sao chép khóa riêng từ thẻ cũ sang thẻ mới chỉ để tiện gia hạn nếu chính sách yêu cầu khóa mới hoặc thiết bị cũ có thể bị xâm phạm. Với khóa ký hoặc mã hóa có yêu cầu lưu trữ đặc biệt, cần có quy trình riêng để duy trì khả năng kiểm tra chữ ký hoặc giải mã dữ liệu mà không làm suy yếu bảo vệ khóa.

## Bảo vệ đầu đọc, thiết bị người dùng và middleware

Thẻ thông minh có thể bảo vệ khóa riêng tốt nhưng vẫn phụ thuộc vào thiết bị người dùng và đường truyền lệnh. Nếu máy trạm bị kiểm soát, kẻ tấn công có thể hiển thị giao diện PIN giả, ghi lại PIN, yêu cầu thẻ ký dữ liệu ngoài ý muốn hoặc chiếm phiên đã xác thực.

Các biện pháp bảo vệ gồm:

- Dùng đầu đọc và thành phần trung gian từ nguồn được phê duyệt, cập nhật và kiểm soát cấu hình.
- Giới hạn quyền ứng dụng được truy cập thẻ và các thao tác khóa được phép.
- Bảo vệ thiết bị đầu cuối bằng kiểm soát truy cập, cập nhật, chống mã độc và giám sát.
- Hiển thị rõ ngữ cảnh khi người dùng được yêu cầu ký hoặc xác nhận thao tác nhạy cảm.
- Không cho phép ứng dụng tùy ý yêu cầu thẻ ký nội dung mà người dùng không thể nhận biết khi cần xác nhận ý định.
- Giới hạn thời gian PIN được cache và yêu cầu xác minh lại theo mức rủi ro.
- Khóa màn hình khi người dùng rời thiết bị; xử lý thẻ rút khỏi đầu đọc theo chính sách.
- Theo dõi thao tác bất thường và các lần xác thực từ thiết bị hoặc vị trí không mong đợi.

Thẻ có thể giới hạn phép toán mà khóa được phép thực hiện, nhưng giao diện người dùng vẫn cần bảo đảm người dùng hiểu họ đang xác thực hay ký nội dung gì. Xác thực đăng nhập và ký một giao dịch có ý nghĩa pháp lý hoặc tài chính là hai hành động khác nhau; không nên dùng một thao tác xác thực chung để ngầm phê duyệt mọi giao dịch.

## Phân biệt xác thực bằng thẻ với chữ ký số tài liệu

Một khóa trên thẻ có thể được dùng cho xác thực hoặc ký tài liệu, nhưng mục đích và quy trình bảo đảm khác nhau.

| Khía cạnh | Xác thực người dùng | Ký tài liệu/giao dịch |
|---|---|---|
| Mục tiêu | Chứng minh người dùng có thể sử dụng khóa gắn với danh tính | Chứng minh chủ thể đã ký nội dung cụ thể và nội dung không bị thay đổi |
| Dữ liệu được ký | Thử thách mới hoặc transcript phiên theo giao thức | Hash hoặc biểu diễn chuẩn hóa của tài liệu/giao dịch |
| Tính mới | Nonce, phiên và ngữ cảnh kết nối | Phiên bản tài liệu, thời điểm, mã giao dịch hoặc cơ chế chống ký lặp |
| Ý định người dùng | Xác nhận đăng nhập hoặc kết nối | Có thể cần hiển thị nội dung và xác nhận rõ ràng |
| Quyết định sau đó | Ánh xạ principal và kiểm tra quyền | Kiểm tra chữ ký, chứng chỉ, thời điểm, chính sách và nội dung |

Không nên coi việc người dùng nhập PIN để đăng nhập là bằng chứng họ đã đồng ý ký một tài liệu cụ thể. Với giao dịch quan trọng, cần gắn chữ ký với nội dung chính xác và có giao diện xác nhận ý định phù hợp.

## Kiểm soát phiên sau khi xác thực

Sau khi xác thực bằng thẻ thành công, ứng dụng có thể tạo phiên hoặc token để người dùng không phải đưa thẻ và nhập PIN cho mọi yêu cầu. Điều này thuận tiện nhưng tạo ra vòng đời riêng cho phiên.

Chính sách cần xác định:

- Thời hạn phiên và thời điểm yêu cầu xác thực lại.
- Hành động nào cần xác thực tăng cường hoặc yêu cầu thẻ hiện diện lại.
- Rút thẻ có khóa phiên, thu hồi token hoặc chỉ ngăn thao tác mật mã tiếp theo không.
- Cách thu hồi phiên khi thẻ mất, tài khoản bị vô hiệu hóa hoặc chứng chỉ bị thu hồi.
- Cách xử lý phiên dài hạn, kết nối TLS đã mở và token được cấp cho ứng dụng khác.
- Thời gian cache trạng thái tài khoản, quyền và trạng thái thu hồi chứng chỉ.

Không nên giả định rút thẻ sẽ tự động chấm dứt mọi phiên. Một số ứng dụng có thể tiếp tục hoạt động bằng token hoặc cookie đã cấp. Nếu yêu cầu bảo mật là người dùng phải hiện diện thẻ trong suốt phiên, hệ thống cần cơ chế kiểm tra hiện diện hoặc xác thực lại rõ ràng.

## Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Coi có thẻ là đủ để xác thực người dùng | Người nhặt được thẻ có thể thử sử dụng | Yêu cầu PIN hoặc xác minh người dùng theo chính sách và giới hạn lần thử |
| Coi PIN là mật khẩu gửi đến máy chủ | PIN có thể bị lộ qua mạng hoặc log | Xác minh PIN tại thẻ/thiết bị bảo mật; máy chủ nhận bằng chứng mật mã |
| Lưu khóa riêng dưới dạng tệp trên máy trạm | Khóa dễ bị sao chép khi thiết bị bị xâm phạm | Tạo và giữ khóa trong thẻ hoặc thiết bị bảo vệ phù hợp |
| Tin chứng chỉ mà không kiểm tra chuỗi và trạng thái | Chấp nhận chứng chỉ không tin cậy, hết hạn hoặc bị thu hồi | Xác minh đường dẫn, EKU, SAN và trạng thái thu hồi |
| Ánh xạ tài khoản chỉ bằng CN hoặc tên hiển thị | Nhầm người dùng hoặc ánh xạ trùng | Dùng định danh duy nhất theo profile và namespace rõ ràng |
| Dùng một chứng chỉ cho xác thực, ký và mã hóa mà không phân tách | Sự cố hoặc thay đổi chính sách ở một mục đích ảnh hưởng các mục đích khác | Tách khóa/chứng chỉ theo mục đích và kiểm tra Key Usage/EKU |
| Không giới hạn số lần nhập PIN | Tăng khả năng đoán PIN | Giới hạn thử, khóa thẻ và có quy trình mở khóa an toàn |
| Ghi PIN hoặc bí mật thẻ vào log | Lộ yếu tố xác thực | Che dữ liệu nhạy cảm và kiểm tra log/telemetry |
| Cho rằng khóa không thể xuất thì không thể bị lạm dụng | Kẻ tấn công có thể điều khiển thẻ ký nếu chiếm thiết bị và PIN | Bảo vệ endpoint, kiểm soát quyền gọi khóa và giám sát thao tác |
| Chỉ thu hồi chứng chỉ khi mất thẻ, không xử lý tài khoản/phiên | Token hoặc quyền cũ vẫn có thể hoạt động | Phối hợp thu hồi PKI, vô hiệu hóa principal và xử lý phiên/token |
| Cho rằng rút thẻ luôn đóng phiên | Ứng dụng có thể tiếp tục dùng token đã cấp | Xác định rõ hành vi session và kiểm thử từng ứng dụng |
| Không kiểm tra nội dung được ký | Người dùng có thể vô tình ký dữ liệu khác với điều họ nghĩ | Hiển thị nội dung, ràng buộc chữ ký với giao dịch và yêu cầu xác nhận |

## Kiểm thử và tiêu chí review

Một hệ thống xác thực bằng thẻ thông minh cần được kiểm thử cả đường thành công và các trường hợp phải từ chối:

1. **Thẻ hợp lệ và PIN đúng:** thẻ thực hiện chữ ký thử thách, dịch vụ xác minh thành công và ánh xạ đúng principal.
2. **Không có thẻ:** hệ thống không chấp nhận xác thực bằng chứng chỉ nếu không có bằng chứng sở hữu khóa.
3. **PIN sai:** thẻ từ chối thao tác và bộ đếm thử sai hoạt động theo chính sách.
4. **Thẻ bị khóa:** quy trình mở khóa yêu cầu xác minh người dùng và thẩm quyền phù hợp.
5. **Chứng chỉ hết hạn hoặc bị thu hồi:** relying party từ chối theo chính sách dù PIN và chữ ký đều đúng.
6. **CA không được tin cậy hoặc sai EKU:** chứng chỉ bị từ chối.
7. **Định danh không ánh xạ hoặc tài khoản bị vô hiệu hóa:** xác thực ứng dụng bị từ chối sau bước kiểm tra chứng chỉ.
8. **Thẻ mất:** kiểm tra quy trình báo mất, vô hiệu hóa quyền, thu hồi chứng chỉ và xử lý token/phiên.
9. **Rút thẻ trong phiên:** xác minh đúng hành vi của từng ứng dụng, kết nối và token.
10. **PIN bị nghi lộ:** kiểm tra thay PIN/khóa thẻ và đánh giá khả năng thẻ đã bị sử dụng trái phép.
11. **Thay thẻ hoặc gia hạn:** xác minh khóa mới, chứng chỉ mới, ánh xạ principal và gỡ chứng chỉ cũ.
12. **Thiết bị đầu cuối bị xâm phạm:** xác nhận khả năng cô lập thiết bị, giới hạn thao tác khóa và bảo toàn nhật ký.
13. **Ký giao dịch:** xác minh nội dung được hiển thị và chữ ký ràng buộc đúng với giao dịch người dùng xác nhận.
14. **Độ trễ trạng thái:** đo thời gian từ thu hồi chứng chỉ hoặc vô hiệu hóa tài khoản đến khi các điểm xác thực từ chối.

Khi review, cần xác nhận ai cấp thẻ, ai xác minh người nhận, khóa được tạo và lưu ở đâu, PIN được kiểm tra ở đâu, chứng chỉ ánh xạ sang tài khoản nào, trạng thái thu hồi được kiểm tra ra sao và phiên/token sống bao lâu. Phải có owner cho thẻ, chứng chỉ và tài khoản; có quy trình mất thẻ, đổi vai trò, nghỉ việc, gia hạn và thay thế.

## Kết luận

Xác thực người dùng bằng chứng chỉ và thẻ thông minh kết hợp chứng chỉ để liên kết khóa công khai với danh tính, thẻ để giữ và sử dụng khóa riêng, cùng PIN hoặc xác minh cục bộ để kiểm soát thao tác. Dịch vụ phải kiểm tra chuỗi tin cậy, mục đích, trạng thái, chữ ký thử thách, ánh xạ principal và quyền hiện hành. Thẻ không thay thế quản lý tài khoản; PIN không phải mật khẩu gửi đến máy chủ; chứng chỉ hợp lệ không tự cấp quyền. Quy trình an toàn cần bảo vệ thẻ, PIN, thiết bị đầu cuối, phiên/token và vòng đời cấp phát, gia hạn, mất thẻ, thu hồi và thay thế.
