# Xác thực một chiều, xác thực hai chiều và các ranh giới tin cậy

Xác thực bằng chứng chỉ số cho phép một bên xác minh danh tính của bên kia dựa trên chứng chỉ, chuỗi chứng thực và bằng chứng bên đó đang nắm giữ khóa riêng tương ứng. Trong kết nối TLS thông thường, máy khách xác thực máy chủ để biết mình đang kết nối đúng dịch vụ. Với xác thực hai chiều bằng chứng chỉ (mutual TLS, thường viết tắt là mTLS), máy chủ cũng yêu cầu và xác thực chứng chỉ của máy khách. Hai mô hình có mục đích khác nhau và tạo ra các ranh giới tin cậy khác nhau.

Điểm cốt lõi khi thiết kế là phân biệt ba việc: xác minh chứng chỉ có được một tổ chức phát hành đáng tin cậy chứng thực hay không, xác minh đầu kết nối có thật sự sở hữu khóa riêng tương ứng hay không, và quyết định danh tính đã xác thực được phép làm gì. Chứng chỉ hợp lệ không tự động cấp quyền truy cập vào mọi tài nguyên.

Phạm vi bài học là các khái niệm bảo mật và giao thức ở mức tổng quát. Các nguyên tắc áp dụng độc lập với ngôn ngữ lập trình, thư viện TLS hoặc nền tảng triển khai.

## Chứng chỉ xác nhận điều gì?

Chứng chỉ số X.509 liên kết một khóa công khai với thông tin định danh và được tổ chức phát hành chứng chỉ (Certificate Authority, CA) ký. Một chứng chỉ đầu cuối (leaf certificate) thường chứa các thông tin như:

- Khóa công khai của chủ thể.
- Subject và các định danh trong Subject Alternative Name (SAN), ví dụ tên DNS, địa chỉ IP, URI hoặc định danh khác theo chính sách.
- Issuer, số sê-ri, thời hạn hiệu lực.
- Key Usage và Extended Key Usage (EKU) mô tả các mục đích sử dụng khóa được phép.
- Chữ ký của CA trên nội dung chứng chỉ.

Chứng chỉ không chứa khóa riêng. Bên được xác thực phải chứng minh khả năng sử dụng khóa riêng tương ứng, thường thông qua một chữ ký trong quá trình bắt tay TLS. Việc chỉ gửi một tệp chứng chỉ không chứng minh người gửi đang sở hữu khóa riêng; chứng chỉ có thể bị sao chép công khai.

Một chuỗi chứng chỉ thường có cấu trúc:

```text
Trust anchor (điểm tin cậy được cấu hình, thường là CA gốc)
        |
        v
Intermediate CA (CA trung gian, có thể có nhiều cấp)
        |
        v
Leaf certificate (chứng chỉ của máy chủ hoặc máy khách)
        |
        v
Proof of possession (bằng chứng sở hữu khóa riêng trong phiên bắt tay)
```

CA trung gian ký chứng chỉ ở cấp dưới. Bên xác minh xây dựng và kiểm tra đường dẫn từ chứng chỉ đầu cuối đến một trust anchor mà chính sách cục bộ chấp nhận. Chứng chỉ gốc không tự trở nên đáng tin chỉ vì nó tự ký; nó phải được cài đặt hoặc phân phối vào vùng tin cậy bằng một quy trình đáng tin cậy. Thông thường, bên gửi cung cấp chứng chỉ đầu cuối và các CA trung gian cần thiết; trust anchor được bên xác minh quản lý riêng.

## Xác thực một chiều trong TLS

Trong mô hình một chiều phổ biến, máy khách xác thực máy chủ. Ví dụ, trình duyệt kết nối đến một dịch vụ HTTPS. Máy chủ gửi chứng chỉ của dịch vụ và chứng minh đang nắm giữ khóa riêng tương ứng. Máy khách kiểm tra chuỗi chứng chỉ, tên dịch vụ và các điều kiện theo chính sách tin cậy của mình.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    participant T as Trust store của máy khách
    C->>S: Khởi tạo kết nối TLS
    S-->>C: Chứng chỉ máy chủ và bằng chứng khóa riêng
    C->>T: Xác minh chuỗi và chính sách chứng chỉ
    T-->>C: Chấp nhận hoặc từ chối
    C->>C: Đối chiếu tên dịch vụ và mục đích sử dụng
    C->>S: Hoàn tất bắt tay nếu hợp lệ
```

Khi xác thực thành công, máy khách có cơ sở tin rằng đầu TLS phía bên kia là dịch vụ được chứng chỉ đại diện và bên đó có khả năng sử dụng khóa riêng. TLS đồng thời thiết lập khóa phiên để bảo vệ tính bí mật và toàn vẹn dữ liệu trên kênh truyền.

Ở mô hình này, máy chủ không nhất thiết xác thực danh tính máy khách ở tầng TLS. Máy khách vẫn có thể phải đăng nhập bằng mật khẩu, mã dùng một lần, khóa bảo mật, token hoặc một cơ chế xác thực ứng dụng khác. Vì vậy, “TLS có chứng chỉ máy chủ” không có nghĩa người dùng đã được xác thực.

### Máy khách cần kiểm tra những gì?

Việc xác minh không dừng ở chữ ký của CA. Chính sách của máy khách thường cần xem xét các yếu tố sau:

1. **Đường dẫn tin cậy:** chữ ký của từng chứng chỉ trong chuỗi hợp lệ và chuỗi kết thúc tại trust anchor được chấp nhận.
2. **Danh tính dịch vụ:** tên DNS hoặc địa chỉ IP mà máy khách định kết nối phải khớp định danh thích hợp trong SAN của chứng chỉ. Chỉ có một chuỗi chứng chỉ hợp lệ không chứng minh đó là đúng máy chủ mà máy khách mong muốn.
3. **Thời hạn:** thời điểm hiện tại nằm trong khoảng `Not Before` và `Not After`; đồng hồ hệ thống cần được đồng bộ hợp lý.
4. **Mục đích sử dụng:** Key Usage, EKU và các ràng buộc chính sách cho phép chứng chỉ được dùng để xác thực máy chủ.
5. **Thuật toán và độ mạnh khóa:** chữ ký, thuật toán và kích thước khóa đáp ứng chính sách an ninh hiện hành.
6. **Tình trạng chứng chỉ:** kiểm tra thu hồi theo chính sách và khả năng của hệ thống, ví dụ qua CRL hoặc OCSP.
7. **Ràng buộc đường dẫn:** các giới hạn của CA, name constraints và chính sách chứng thực liên quan phải được tuân thủ.

Nếu tên dịch vụ không khớp, chứng chỉ đã hết hạn, thiếu CA trung gian cần thiết hoặc chuỗi kết thúc ở CA không được tin cậy, máy khách phải xử lý theo chính sách xác minh đã cấu hình. Bỏ qua lỗi chứng chỉ để “kết nối cho chạy” làm mất ý nghĩa xác thực và mở đường cho giả mạo đầu cuối.

## Xác thực hai chiều bằng chứng chỉ (mTLS)

Trong mTLS, hai đầu kết nối xác thực lẫn nhau. Máy khách vẫn kiểm tra chứng chỉ máy chủ như trong mô hình một chiều. Ngoài ra, máy chủ yêu cầu máy khách cung cấp chứng chỉ và kiểm tra chứng chỉ đó theo trust store cùng chính sách dành cho danh tính máy khách.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    participant TC as Trust store của máy khách
    participant TS as Trust store của máy chủ
    C->>S: Khởi tạo kết nối TLS
    S-->>C: Chứng chỉ máy chủ và bằng chứng khóa riêng
    C->>TC: Xác minh chuỗi và danh tính máy chủ
    TC-->>C: Chấp nhận hoặc từ chối
    S-->>C: Yêu cầu chứng chỉ máy khách
    C-->>S: Chứng chỉ máy khách và bằng chứng khóa riêng
    S->>TS: Xác minh chuỗi và chính sách máy khách
    TS-->>S: Chấp nhận hoặc từ chối
    C->>S: Hoàn tất bắt tay và sử dụng kênh TLS
```

Sơ đồ mô tả logic xác thực ở mức khái niệm; thứ tự thông điệp cụ thể phụ thuộc phiên bản TLS và cấu hình. Điều quan trọng là cả hai phía đều xác minh chứng chỉ của đối tác và bằng chứng sở hữu khóa riêng trước khi tin cậy danh tính được xác lập cho kết nối.

Máy chủ có thể cấu hình yêu cầu chứng chỉ máy khách theo chế độ bắt buộc hoặc tùy chọn. Nếu bắt buộc, thiếu chứng chỉ hoặc chứng chỉ không hợp lệ thường làm quá trình xác thực thất bại và kết nối không được thiết lập theo chính sách. Nếu tùy chọn, máy khách có thể không gửi chứng chỉ; ứng dụng phải xử lý rõ trạng thái kết nối chưa có danh tính máy khách được xác thực. Không nên vô tình coi “không có chứng chỉ” là một danh tính hợp lệ.

### Máy chủ cần kiểm tra những gì ở chứng chỉ máy khách?

Máy chủ thực hiện các kiểm tra tương tự máy khách khi xác minh máy chủ, nhưng áp dụng chính sách dành cho vai trò máy khách:

1. Xây dựng chuỗi từ client certificate đến một trust anchor được máy chủ chấp nhận; kiểm tra chữ ký và các ràng buộc của CA trung gian.
2. Kiểm tra thời hạn hiệu lực, thuật toán, độ mạnh khóa và trạng thái thu hồi theo chính sách.
3. Kiểm tra Key Usage và EKU phù hợp với mục đích xác thực máy khách, thường là `clientAuth` khi EKU được sử dụng.
4. Xác minh bằng chứng sở hữu khóa riêng tương ứng với khóa công khai trong chứng chỉ.
5. Đọc định danh được chính sách công nhận, thường là một giá trị SAN hoặc thuộc tính Subject đã quy định; không mặc định mọi trường tên trong chứng chỉ đều là danh tính ứng dụng.
6. Ánh xạ định danh đó thành principal của dịch vụ và áp dụng authorization riêng sau khi xác thực thành công.

Máy chủ có thể giới hạn CA được phép phát hành client certificate, loại định danh được chấp nhận hoặc phạm vi workload được kết nối. Việc tin cậy một CA rộng không có nghĩa mọi chứng chỉ do CA đó phát hành đều phải được cấp quyền sử dụng dịch vụ.

### Hai phía có thể dùng các CA khác nhau

Xác thực hai chiều không có nghĩa hai chứng chỉ phải do cùng một CA phát hành. Trust store của mỗi phía phục vụ một hướng xác thực riêng:

| Bên xác minh | Chứng chỉ cần xác minh | Nguồn tin cậy thường được cấu hình ở đâu |
|---|---|---|
| Máy khách | Chứng chỉ máy chủ | Trust store hoặc trust bundle của máy khách |
| Máy chủ | Chứng chỉ máy khách | Trust store hoặc trust bundle của máy chủ |

Một tổ chức có thể dùng CA công khai cho các máy chủ hướng Internet và CA nội bộ riêng cho chứng chỉ máy khách của workload. Máy chủ chỉ nên chấp nhận các CA, loại chứng chỉ và định danh máy khách mà chính sách dịch vụ cho phép. Cài đặt một CA vào trust store có thể mở rộng phạm vi chủ thể được chấp nhận, nên thay đổi trust bundle phải được quản lý như thay đổi bảo mật.

## Ranh giới tin cậy nằm ở đâu?

Ranh giới tin cậy là nơi hệ thống quyết định bằng chứng nào được chấp nhận và danh tính nào được phép đi tiếp. Trong xác thực bằng chứng chỉ, ranh giới này không chỉ nằm ở CA. Nó còn nằm ở nơi phân phối trust anchor, nơi giữ khóa riêng, nơi kiểm tra tên và mục đích chứng chỉ, nơi ánh xạ chứng chỉ thành principal, và nơi ra quyết định phân quyền.

```mermaid
flowchart TD
    A[Trust anchors và chính sách PKI] --> B[Kiểm tra chuỗi chứng chỉ]
    B --> C[Kiểm tra danh tính và mục đích sử dụng]
    C --> D[Proof of possession]
    D --> E[Danh tính đầu kết nối đã xác thực]
    E --> F[Ánh xạ thành principal của hệ thống]
    F --> G[Kiểm tra quyền theo tài nguyên và hành động]
    G --> H[Cho phép hoặc từ chối yêu cầu]
```

Mỗi bước trả lời một câu hỏi khác nhau:

- CA có chứng thực khóa công khai gắn với định danh này không?
- Chứng chỉ có phù hợp với vai trò và dịch vụ đang kết nối không?
- Đầu kết nối có chứng minh đang nắm giữ khóa riêng không?
- Danh tính trong chứng chỉ được ánh xạ thành tài khoản, dịch vụ hoặc workload nào?
- Principal đó có quyền thực hiện hành động cụ thể trên tài nguyên cụ thể không?

Không nên gộp các câu hỏi này thành một điều kiện “chứng chỉ hợp lệ”. Một chứng chỉ được CA tin cậy có thể thuộc về một máy khách không có quyền gọi API quản trị. Xác thực trả lời “đối tác là ai theo chính sách”; phân quyền trả lời “đối tác đó được làm gì”.

### Định danh trong chứng chỉ và ánh xạ danh tính

Đối với máy chủ, SAN thường chứa tên DNS hoặc địa chỉ IP mà máy khách cần xác minh. Đối với máy khách, SAN có thể chứa URI định danh workload, DNS, email hoặc một định danh theo quy ước của tổ chức. Subject Distinguished Name cũng có thể tham gia ánh xạ, nhưng chính sách cần xác định rõ trường nào là nguồn danh tính chuẩn.

Tránh ánh xạ quyền chỉ bằng một phần tên hiển thị hoặc một CN không được ràng buộc chặt. Hai chứng chỉ khác nhau có thể có giá trị hiển thị giống nhau; một CA được tin cậy có thể phát hành nhiều loại chứng chỉ cho nhiều mục đích. Hệ thống nên kiểm tra issuer, SAN, EKU, chính sách CA và các thuộc tính định danh cần thiết trước khi ánh xạ principal. Nếu dùng serial number hoặc fingerprint, cần tính đến việc chứng chỉ được gia hạn sẽ có giá trị mới và cần quy trình cập nhật ánh xạ.

## Ranh giới khi TLS kết thúc tại proxy hoặc gateway

Trong kiến trúc có reverse proxy, load balancer hoặc API gateway, kết nối TLS từ máy khách có thể kết thúc tại thiết bị trung gian. Khi đó, proxy là bên trực tiếp kiểm tra chứng chỉ máy khách. Kết nối từ proxy đến dịch vụ phía sau là một kết nối khác với chính sách TLS riêng.

```text
Máy khách -- mTLS --> Proxy / Gateway -- TLS hoặc mTLS --> Dịch vụ phía sau
     |                       |                                  |
     |                       |                                  |
     +-- chứng minh khóa ----+                                  |
                             +-- xác thực client cert           |
                             +-- chuyển tiếp danh tính đã kiểm tra
```

Nếu dịch vụ phía sau chỉ nhận một header như `X-Client-Cert-Subject`, nó không tự chứng minh được máy khách ban đầu đã có chứng chỉ hợp lệ. Header có giá trị tin cậy chỉ khi proxy đã xác minh chứng chỉ, loại bỏ mọi header cùng tên do bên ngoài gửi vào, ghi lại giá trị đã chuẩn hóa, và dịch vụ phía sau chỉ nhận lưu lượng từ proxy qua một kênh được bảo vệ. Nếu client có thể truy cập trực tiếp dịch vụ phía sau hoặc tự đặt header, ranh giới tin cậy bị phá vỡ.

Nếu proxy dùng mTLS với dịch vụ phía sau, chứng chỉ ở chặng đó thường xác thực danh tính của proxy hoặc workload proxy. Nó không tự động chứng minh danh tính máy khách ban đầu. Muốn chuyển danh tính đầu cuối, hệ thống cần một cơ chế truyền danh tính được bảo vệ và xác minh rõ ràng ở phía nhận. Trong môi trường service mesh, cần phân biệt danh tính workload của từng proxy/service với danh tính người dùng cuối ở tầng ứng dụng.

## Quản lý khóa riêng và vòng đời chứng chỉ

Độ tin cậy của xác thực phụ thuộc vào việc bảo vệ khóa riêng. Nếu khóa riêng bị đánh cắp, kẻ tấn công có thể chứng minh quyền sở hữu khóa và giả mạo chủ thể trong phạm vi chứng chỉ còn được chấp nhận. Một số biện pháp quản lý quan trọng:

- Tạo khóa trong môi trường được kiểm soát; cân nhắc HSM, TPM hoặc kho khóa được bảo vệ khi mức rủi ro yêu cầu.
- Giới hạn quyền đọc và sử dụng khóa; tránh phân phối một khóa riêng dùng chung cho nhiều dịch vụ hoặc nhiều môi trường.
- Theo dõi ngày hết hạn và tự động hóa cấp mới, phân phối, thay thế chứng chỉ.
- Xây dựng quy trình thu hồi và xử lý khóa bị lộ, bao gồm thay khóa, thu hồi chứng chỉ và điều tra phạm vi ảnh hưởng.
- Quản lý CA, trust anchor và trust bundle có kiểm soát thay đổi, kiểm thử trước khi triển khai diện rộng.
- Đảm bảo đồng hồ hệ thống chính xác để đánh giá thời hạn chứng chỉ và dữ liệu trạng thái thu hồi.

CRL và OCSP là các cơ chế phổ biến để cung cấp trạng thái thu hồi. Việc kiểm tra có thể bị ảnh hưởng khi dịch vụ trạng thái không truy cập được. Chính sách “soft fail” có thể duy trì tính sẵn sàng nhưng chấp nhận rủi ro tiếp tục tin chứng chỉ chưa kiểm tra được; “hard fail” giảm khả năng chấp nhận chứng chỉ bị thu hồi nhưng có thể làm gián đoạn kết nối khi hạ tầng kiểm tra gặp sự cố. Lựa chọn phải dựa trên mô hình đe dọa và yêu cầu sẵn sàng của dịch vụ. Chứng chỉ thời hạn ngắn và quy trình xoay vòng tự động có thể giảm cửa sổ rủi ro, nhưng không thay thế hoàn toàn quy trình xử lý sự cố khóa bị lộ.

## Lỗi cấu hình và cách phân tích

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Máy khách báo không tin cậy issuer | Thiếu CA trung gian, trust anchor không được cài hoặc chuỗi không hợp lệ | Kiểm tra chuỗi được gửi, đường dẫn chứng thực và trust store đúng môi trường |
| Chứng chỉ hợp lệ nhưng tên máy chủ không khớp | SAN không chứa tên DNS/IP đang truy cập hoặc client kết nối nhầm endpoint | Đối chiếu hostname thực tế với SAN và cấu hình định tuyến |
| mTLS thất bại vì thiếu client certificate | Máy chủ yêu cầu chứng chỉ bắt buộc nhưng client không gửi hoặc không có khóa tương ứng | Kiểm tra chính sách yêu cầu chứng chỉ và kho khóa phía client |
| Chứng chỉ máy khách bị từ chối | CA không được chấp nhận, EKU sai, hết hạn, bị thu hồi hoặc định danh không được ánh xạ | Kiểm tra từng điều kiện xác minh và chính sách principal của dịch vụ |
| Kết nối thành công nhưng API trả về từ chối quyền | Xác thực TLS thành công nhưng principal không có quyền nghiệp vụ | Kiểm tra bước ánh xạ danh tính và chính sách authorization |
| Backend không nhận đúng danh tính client ban đầu | TLS kết thúc ở proxy hoặc header danh tính không được bảo vệ đúng cách | Kiểm tra ranh giới TLS, đường truy cập trực tiếp backend và cơ chế truyền danh tính |
| Lỗi xuất hiện không ổn định | Đồng hồ sai, cấu hình trust không đồng nhất, xoay vòng chứng chỉ hoặc trạng thái thu hồi không nhất quán | Đối chiếu thời gian, trust bundle, phiên bản triển khai và log xác minh ở từng chặng |

Khi điều tra, ghi nhận cả chứng chỉ đầu cuối, issuer, SAN, EKU, thời hạn, trust anchor được dùng và bước xác minh thất bại. Không tắt xác minh chứng chỉ hoặc chấp nhận mọi CA như một cách xử lý sự cố tạm thời; cách đó có thể biến lỗi cấu hình có thể chẩn đoán thành lỗ hổng giả mạo danh tính.

## Tiêu chí kiểm thử và review

Một thiết kế xác thực bằng chứng chỉ nên được kiểm thử ở cả đường thành công lẫn đường từ chối. Bộ trường hợp kiểm thử nên bao gồm:

1. Chứng chỉ máy chủ hợp lệ, đúng SAN, đúng EKU và chuỗi kết thúc ở trust anchor được chấp nhận.
2. Chứng chỉ máy chủ hết hạn, chưa đến thời điểm hiệu lực hoặc tên SAN không khớp.
3. Thiếu CA trung gian, CA không được tin cậy hoặc chữ ký chứng chỉ không hợp lệ.
4. Chứng chỉ sai mục đích sử dụng, thuật toán hoặc chính sách khóa.
5. mTLS với client certificate hợp lệ và bằng chứng sở hữu khóa riêng hợp lệ.
6. mTLS khi client không gửi chứng chỉ, gửi chứng chỉ từ CA không được chấp nhận hoặc gửi chứng chỉ hết hạn/bị thu hồi.
7. Chứng chỉ được xác thực nhưng principal không có quyền gọi hành động được yêu cầu.
8. TLS kết thúc ở proxy: header giả từ client bị loại bỏ và backend chỉ tin danh tính do proxy xác thực qua kênh bảo vệ.
9. Xoay vòng trust anchor hoặc chứng chỉ: các bên chuyển đổi theo kế hoạch mà không vô tình mở rộng phạm vi tin cậy.

Khi review, hãy xác nhận cấu hình một chiều hay hai chiều là chủ ý; trust store của từng phía chứa đúng CA; xác minh tên dịch vụ được bật; client certificate được yêu cầu đúng mức; danh tính được ánh xạ rõ ràng; và phân quyền diễn ra sau xác thực. Kiểm thử cả lỗi cấu hình lẫn thay đổi vòng đời giúp phát hiện các ranh giới tin cậy bị mở rộng ngoài dự kiến.

## Kết luận

Xác thực một chiều thường giúp máy khách xác minh máy chủ; mTLS bổ sung bước máy chủ xác minh máy khách bằng chứng chỉ và bằng chứng sở hữu khóa riêng. Mỗi phía cần chính sách tin cậy riêng, và các chứng chỉ không nhất thiết phải do cùng một CA phát hành. Ranh giới bảo mật còn phụ thuộc vào cách quản lý khóa, kiểm tra danh tính, ánh xạ principal, phân quyền và xử lý các điểm kết thúc TLS trung gian. Lỗi ở các bước này cần được xử lý theo chính sách rõ ràng; không được suy ra tính an toàn luồng, quyền truy cập hay danh tính người dùng chỉ từ việc bắt tay TLS thành công.
