# Thiết lập tin cậy hai chiều giữa các miền quản trị

Khi hai tổ chức hoặc hai miền quản trị độc lập cần giao tiếp qua mutual TLS (mTLS), mỗi bên phải xác minh danh tính của bên kia. Miền A cần tin cậy có kiểm soát đối với chứng chỉ do miền B phát hành; đồng thời miền B cần một cấu hình riêng để xác minh chứng chỉ của miền A. Việc thiết lập kết nối TLS thành công chỉ chứng minh rằng các bước mật mã của phiên đã hoàn tất. Nó không tự chứng minh hai bên đã thống nhất đúng danh tính, phạm vi tin cậy hoặc quyền nghiệp vụ.

**Tin cậy hai chiều không có nghĩa hai bên phải tin mọi CA, mọi chứng chỉ hoặc mọi danh tính của nhau.** Mỗi miền cần xác định trust anchor được chấp nhận, loại chứng chỉ được phép, namespace danh tính, mục đích sử dụng, cách thu hồi và quy tắc ánh xạ danh tính sang quyền cục bộ. Hai hướng xác minh có thể dùng cấu hình khác nhau vì mỗi bên có rủi ro, tài nguyên và chính sách riêng.

Bài học này trình bày cách thiết kế quan hệ tin cậy giữa các miền quản trị, lựa chọn mô hình liên kết PKI, trao đổi và xác minh trust anchor, cấu hình mTLS theo từng hướng, quản lý danh tính và quyền, cùng cách vận hành và kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Miền quản trị và ranh giới tin cậy

Miền quản trị là phạm vi mà một tổ chức hoặc đơn vị có thẩm quyền quản lý danh tính, CA, chính sách chứng chỉ, thiết bị và quy trình vận hành. Hai miền có thể thuộc hai tổ chức khác nhau, hai công ty thành viên, một tổ chức và nhà cung cấp, hoặc hai đơn vị có trách nhiệm bảo mật độc lập.

Mỗi miền thường có:

- Một hoặc nhiều CA phát hành chứng chỉ.
- Kho trust anchor và chính sách xác minh riêng.
- Không gian định danh riêng cho người dùng, dịch vụ, thiết bị hoặc workload.
- Quy trình cấp phát, gia hạn, thu hồi và ứng phó sự cố.
- Quy tắc phân quyền và kiểm toán riêng.
- Chủ sở hữu chịu trách nhiệm cho kết nối và dữ liệu được chia sẻ.

Ví dụ, miền A vận hành dịch vụ thanh toán; miền B vận hành dịch vụ đối soát. Hai miền cần gửi dữ liệu cho nhau qua mTLS. A phải xác minh client certificate mà B trình ra; B cũng phải xác minh client certificate của A nếu B nhận kết nối từ A. Mỗi bên chỉ nên tin những CA và loại danh tính cần thiết cho giao tiếp đã thỏa thuận.

### Ranh giới tin cậy không trùng với ranh giới mạng

Hai hệ thống có thể nằm trong cùng mạng riêng nhưng vẫn thuộc hai miền quản trị khác nhau. Ngược lại, hai hệ thống qua Internet có thể thuộc cùng một tổ chức và được quản lý dưới một miền tin cậy chung.

Không nên xem địa chỉ IP, kết nối VPN, vị trí mạng hoặc khả năng truy cập cổng dịch vụ là bằng chứng danh tính. mTLS bổ sung xác thực bằng chứng chỉ và quyền kiểm soát khóa; quyết định quyền vẫn cần dựa trên danh tính đã xác minh và chính sách tài nguyên.

## 2. “Hai chiều” là hai quyết định xác minh độc lập

Trong một phiên mTLS, cả hai bên đều có thể trình chứng chỉ. Tuy nhiên, việc xác minh ở mỗi hướng có cấu hình và trách nhiệm riêng:

- Khi A là TLS client và B là TLS server, A xác minh chứng chỉ máy chủ của B; B xác minh client certificate của A.
- Khi B khởi tạo một kết nối mới đến A, vai trò đảo lại: B xác minh chứng chỉ máy chủ của A; A xác minh client certificate của B.
- Trong một kết nối cụ thể, mỗi bên cần kiểm tra chứng chỉ peer theo trust store và chính sách tương ứng với vai trò của mình.

| Hướng xác minh | Bên trình chứng chỉ | Bên xác minh | Câu hỏi |
|---|---|---|---|
| A xác minh B | B trình server certificate | A | Chứng chỉ có đại diện đúng dịch vụ B mà A định kết nối không? |
| B xác minh A | A trình client certificate | B | Chứng chỉ có đại diện đúng client hoặc workload A được phép kết nối không? |
| B xác minh A trong kết nối mới | A trình server certificate | B | B có đang kết nối đúng endpoint của A không? |
| A xác minh B trong kết nối mới | B trình client certificate | A | Client B có được phép gọi dịch vụ A không? |

Một cấu hình chỉ cho phép A tin CA của B để xác minh server certificate không tự động làm B tin CA của A để xác minh client certificate. Hai bên phải cấu hình cả hai hướng nếu nghiệp vụ cần giao tiếp khởi tạo từ cả hai phía.

Ngay cả trong cùng một handshake, việc A tin chứng chỉ máy chủ của B không đồng nghĩa A đã cấp quyền cho mọi client certificate do B phát hành. Tin cậy PKI và authorization là hai quyết định khác nhau.

## 3. Xác định mục tiêu và phạm vi trước khi trao đổi trust anchor

Trước khi nhập CA của đối tác vào trust store, hai miền cần thống nhất mục tiêu giao tiếp và phạm vi được tin cậy.

Các câu hỏi cần trả lời:

1. Dịch vụ nào của A cần giao tiếp với dịch vụ nào của B?
2. Bên nào khởi tạo kết nối và bên nào tiếp nhận?
3. Cần xác minh server certificate, client certificate hay cả hai?
4. Chứng chỉ đại diện cho người dùng, máy chủ, thiết bị hay workload?
5. Những CA hoặc profile chứng chỉ nào được chấp nhận?
6. Những định danh nào được phép xuất hiện trong SAN?
7. Danh tính đã xác minh được ánh xạ sang principal cục bộ nào?
8. Những hành động và tài nguyên nào được phép?
9. Ai chịu trách nhiệm gia hạn, thu hồi, thay CA và xử lý sự cố?
10. Quan hệ tin cậy có thời hạn hay điều kiện kết thúc nào?

Thỏa thuận nên xác định rõ dịch vụ và mục đích, thay vì tuyên bố chung chung rằng “A tin B”. Một kết nối phục vụ đối soát dữ liệu không nên tự động được dùng để truy cập quản trị, ký giao dịch hoặc gọi mọi API nội bộ.

### Ma trận phạm vi tin cậy

Có thể ghi phạm vi theo từng hướng:

| Thuộc tính | Miền A chấp nhận từ B | Miền B chấp nhận từ A |
|---|---|---|
| CA / trust anchor | CA B được phê duyệt cho dịch vụ cụ thể | CA A được phê duyệt cho dịch vụ cụ thể |
| Loại chứng chỉ | Client certificate của workload B | Client certificate của workload A |
| Namespace | URI hoặc SAN thuộc miền B đã đăng ký | URI hoặc SAN thuộc miền A đã đăng ký |
| Mục đích | Client authentication | Client authentication |
| Tài nguyên | API đối soát của A | API nhận dữ liệu của B |
| Thời hạn quan hệ | Theo thỏa thuận A-B | Theo thỏa thuận A-B |
| Chủ sở hữu | Đầu mối A và đầu mối B | Đầu mối B và đầu mối A |

Bảng này là phạm vi chính sách, không phải danh sách cho phép mọi chứng chỉ do CA tương ứng phát hành.

## 4. Các mô hình liên kết PKI

Có nhiều cách thiết lập quan hệ tin cậy. Không có mô hình duy nhất phù hợp cho mọi tổ chức.

### 4.1. Trao đổi trust anchor có giới hạn

Mỗi miền cài đặt trust anchor của miền kia hoặc một CA chuyên biệt được dành riêng cho quan hệ đối tác. Mỗi bên tiếp tục giữ quyền kiểm soát CA và chính sách phát hành của mình.

Ưu điểm:

- Cấu trúc đơn giản, dễ hiểu.
- Không cần hợp nhất hệ thống CA.
- Có thể giới hạn vào một CA hoặc một nhóm chứng chỉ chuyên dụng.

Hạn chế:

- Cần quản lý phân phối và thay thế trust anchor ở cả hai bên.
- Nếu tin một root quá rộng, bên nhận có thể vô tình chấp nhận nhiều chứng chỉ ngoài nhu cầu.
- Quan hệ trust có thể trở nên khó kiểm soát khi số đối tác tăng.

Mô hình này phù hợp khi số miền ít và phạm vi chứng chỉ có thể giới hạn rõ.

### 4.2. CA chuyên biệt cho đối tác

Mỗi miền có thể tạo một intermediate CA hoặc issuing CA chuyên biệt để phát hành chứng chỉ dùng trong kết nối liên miền. Trust anchor có thể vẫn là root hiện có, nhưng chính sách cấp phát được tách riêng.

Ưu điểm:

- Tách biệt chứng chỉ đối tác khỏi chứng chỉ nội bộ.
- Có thể đặt profile, thời hạn, EKU, Name Constraints và quy trình phê duyệt riêng.
- Khi chấm dứt quan hệ, có thể xử lý nhánh CA chuyên biệt mà ít ảnh hưởng hơn đến các dịch vụ khác.

Hạn chế:

- Cần quản lý thêm CA và khóa CA.
- Cấu hình giới hạn phải được xác minh bởi bên dựa vào chứng chỉ.
- CA chuyên biệt vẫn có thể tạo rủi ro nếu khóa hoặc quy trình phát hành bị xâm phạm.

### 4.3. Cross-certification

Ký chéo tạo chứng chỉ CA liên kết giữa hai miền PKI. Nó có thể giúp xây dựng đường dẫn từ chứng chỉ của miền này đến trust anchor mà miền kia đã chấp nhận.

Ký chéo không tự động làm hai miền tin mọi chứng chỉ của nhau. Mỗi bên vẫn cần xác minh đường dẫn, giới hạn CA, chính sách, mục đích và namespace. Cross-certification cũng làm tăng độ phức tạp của path building và có thể tạo nhiều đường dẫn thay thế.

Chỉ nên dùng khi có nhu cầu tương tác rõ ràng, quy trình quản trị liên miền và kế hoạch gỡ bỏ quan hệ khi kết thúc.

### 4.4. Bridge CA hoặc mô hình liên kết trung gian

Một Bridge CA có thể hỗ trợ kết nối nhiều miền PKI độc lập mà không yêu cầu mọi miền trao đổi trust trực tiếp với tất cả miền còn lại. Mỗi miền thiết lập quan hệ với bridge theo chính sách.

Mô hình này có thể giảm số liên kết trực tiếp khi số miền lớn, nhưng bridge trở thành thành phần có ảnh hưởng cao. Cần quản trị nghiêm ngặt phạm vi, chính sách, vận hành và sự cố của bridge. Một lỗi ở bridge có thể ảnh hưởng đến nhiều miền.

### 4.5. Liên kết qua dịch vụ danh tính hoặc trust federation

Một số hệ thống dùng dịch vụ liên kết danh tính để trao đổi assertion hoặc token đã ký, trong khi mTLS bảo vệ kênh truyền và xác thực workload. Trong trường hợp này, PKI và federation có vai trò bổ sung nhau:

- Chứng chỉ mTLS xác minh endpoint hoặc workload ở tầng kết nối.
- Assertion hoặc token liên kết danh tính có thể mô tả người dùng hoặc quyền theo giao thức riêng.
- Ứng dụng vẫn phải xác minh issuer, audience, thời hạn, chữ ký và ánh xạ principal.

Không nên coi việc mTLS thành công là bằng chứng rằng assertion của người dùng hoặc quyền nghiệp vụ đã hợp lệ.

## 5. Trao đổi và xác minh trust anchor an toàn

Trust anchor là dữ liệu cấu hình bảo mật. Nếu một miền cài root giả hoặc nhầm CA, nó có thể chấp nhận chứng chỉ do bên không được phép kiểm soát phát hành.

Quy trình trao đổi nên bao gồm:

1. Miền phát hành cung cấp chứng chỉ CA hoặc thông tin trust anchor qua kênh đã thỏa thuận.
2. Miền nhận xác minh fingerprint hoặc khóa công khai qua một kênh độc lập.
3. Hai bên xác nhận Subject, issuer, serial, thời hạn, thuật toán, Basic Constraints, Key Usage và phạm vi.
4. Xác định CA đó được dùng làm trust anchor hay chỉ là intermediate hỗ trợ xây dựng đường dẫn.
5. Kiểm tra chính sách và mục đích chứng chỉ.
6. Phê duyệt bởi người có thẩm quyền ở miền nhận.
7. Phân phối vào trust store đúng ứng dụng hoặc dịch vụ.
8. Kiểm tra lại cấu hình thực tế và ghi nhận phiên bản.

Không được tin root chỉ vì chữ ký tự ký của nó hợp lệ. Chữ ký tự ký chứng minh tính nhất quán với khóa trong chứng chỉ, không chứng minh nguồn gốc đáng tin. Fingerprint phải được xác nhận qua kênh độc lập đã được xác thực, chẳng hạn quy trình trao đổi được ký duyệt hoặc đầu mối PKI đã đăng ký.

### Không nhập cả trust store của đối tác

Mỗi bên nên chỉ thêm trust anchor cần thiết cho quan hệ đã phê duyệt. Nhập toàn bộ kho CA của đối tác có thể mở rộng đáng kể phạm vi tin cậy và làm cho chứng chỉ không liên quan được chấp nhận.

Cũng cần phân biệt việc phân phối intermediate để xây dựng đường dẫn với việc thêm một CA làm trust anchor. Không nâng intermediate thành trust anchor chỉ để xử lý lỗi thiếu chuỗi.

## 6. Ràng buộc CA và profile chứng chỉ liên miền

Hai miền cần thống nhất profile chứng chỉ tối thiểu để bên xác minh biết chứng chỉ nào có thể được dùng trong quan hệ liên miền.

Các thuộc tính quan trọng:

- **Basic Constraints:** xác định chứng chỉ có vai trò CA hay không.
- **Key Usage:** giới hạn hoạt động khóa; CA ký chứng chỉ cần quyền phù hợp, còn chứng chỉ cuối cần mục đích tương ứng.
- **Extended Key Usage:** phân biệt server authentication và client authentication khi profile yêu cầu.
- **Subject Alternative Name:** chứa định danh được xác minh, chẳng hạn DNS-ID hoặc URI-ID.
- **Name Constraints:** giới hạn namespace mà CA cấp dưới được phép chứng nhận.
- **Certificate Policies:** xác định chính sách cấp phát và mức bảo đảm.
- **Validity:** giới hạn thời gian chứng chỉ được chấp nhận.
- **Thuật toán và tham số:** phải đáp ứng chính sách mật mã của cả hai bên.

### Namespace phải tránh xung đột

Hai miền có thể dùng cùng tên hiển thị, mã dịch vụ hoặc tên máy nội bộ. Nếu bên nhận chỉ so sánh một chuỗi tên chung, có thể ánh xạ nhầm danh tính.

Nên dùng namespace có thể phân biệt nguồn, ví dụ URI định danh workload thuộc miền hoặc tên DNS thuộc miền quản trị được xác minh. Bên nhận cần xác minh SAN theo quy tắc của giao thức và ánh xạ đến một principal nội bộ đã đăng ký.

Không nên dựa vào CN, địa chỉ IP hoặc tên do peer tự khai để quyết định danh tính. Các thuộc tính trong chứng chỉ cần được kiểm tra theo profile và nguồn cấp phát có thẩm quyền.

### Không cho CA đối tác phát hành ngoài phạm vi

Nếu một CA của miền B được chấp nhận để xác minh workload, miền A cần giới hạn loại chứng chỉ và namespace được phép. Có thể dùng CA chuyên biệt, Name Constraints, policy OID, allowlist định danh hoặc kiểm tra bổ sung ở tầng ứng dụng.

Các kiểm soát này cần được thực thi ở bên xác minh. Một thỏa thuận trên giấy không ngăn được chứng chỉ ngoài phạm vi nếu trust store và ứng dụng không kiểm tra.

## 7. Thiết lập mTLS theo từng hướng

Sau khi thống nhất PKI và profile, mỗi miền cấu hình xác minh theo vai trò.

### Khi A kết nối đến B

1. A xác định endpoint B từ cấu hình hoặc danh mục dịch vụ đáng tin cậy.
2. A thiết lập TLS và nhận server certificate của B.
3. A xây dựng và xác thực đường dẫn đến trust anchor được phê duyệt cho B.
4. A kiểm tra thời hạn, thu hồi, EKU, SAN và định danh tham chiếu của B.
5. B yêu cầu client certificate theo chính sách.
6. A trình client certificate của workload A và chứng minh quyền kiểm soát khóa riêng trong handshake.
7. B xác thực đường dẫn và trạng thái chứng chỉ A theo trust store dành cho client identity.
8. B ánh xạ danh tính A sang principal cục bộ và đánh giá quyền trên tài nguyên.
9. Chỉ sau khi cả xác thực và authorization đạt, B mới cho phép thao tác.

### Khi B kết nối đến A

Thực hiện quy trình tương tự với vai trò và chính sách đảo ngược. B xác minh server certificate của A; A xác minh client certificate của B.

Hai miền không cần dùng cùng một CA hoặc cùng một profile, nhưng cần thống nhất những thuộc tính cần thiết để tương tác. Nếu A chỉ nhận kết nối từ workload B, A có thể chỉ tin CA chuyên biệt cấp client certificate cho workload B. Nếu B cần xác minh server của A, B có thể dùng một trust anchor hoặc profile khác.

### Sơ đồ tổng quát

```mermaid
sequenceDiagram
    participant WA as Workload A
    participant SA as Dịch vụ A
    participant SB as Dịch vụ B
    participant WB as Workload B

    Note over SA,SB: Hai miền có trust store và chính sách riêng

    WA->>SB: Kết nối TLS + client certificate A
    SB-->>WA: Server certificate B
    WA->>WA: Xác minh B theo trust store A
    SB->>SB: Xác minh client A theo trust store B
    SB->>SB: Ánh xạ principal A và kiểm tra quyền
    SB-->>WA: Cho phép hoặc từ chối

    WB->>SA: Kết nối TLS + client certificate B
    SA-->>WB: Server certificate A
    WB->>WB: Xác minh A theo trust store B
    SA->>SA: Xác minh client B theo trust store A
    SA->>SA: Ánh xạ principal B và kiểm tra quyền
    SA-->>WB: Cho phép hoặc từ chối
```

Sơ đồ thể hiện hai hướng giao tiếp độc lập. Trong một triển khai, A và B có thể không cần mở kết nối mới theo cả hai hướng; nhưng nếu cả hai hướng tồn tại, mỗi hướng cần được cấu hình, kiểm thử và giám sát riêng.

## 8. Tách xác thực chứng chỉ khỏi authorization

Chứng chỉ hợp lệ trả lời rằng peer kiểm soát khóa tương ứng và danh tính được chứng nhận phù hợp với chính sách xác minh. Nó không tự cấp quyền truy cập tài nguyên.

Sau khi xác minh chứng chỉ, ứng dụng nên tạo principal đã chuẩn hóa từ các thuộc tính được tin cậy. Việc ánh xạ cần xét:

- Miền phát hành hoặc issuer.
- SAN hoặc định danh được xác minh.
- Loại chủ thể: người dùng, thiết bị, dịch vụ hoặc workload.
- Mục đích chứng chỉ và profile.
- Trạng thái chủ thể trong danh mục hoặc hệ thống quản lý danh tính.
- Quan hệ đối tác còn hiệu lực.
- Quyền được cấp cho tài nguyên và hành động cụ thể.

Ví dụ, A có thể chấp nhận chứng chỉ workload B để gọi API nhận dữ liệu, nhưng chỉ cho phép principal `partner-b/reconciliation-agent` gửi dữ liệu đối soát. Chứng chỉ khác do cùng CA B phát hành không tự động được cấp quyền gọi API quản trị.

### Quy tắc tối thiểu

- Không cấp quyền chỉ dựa trên việc chuỗi chứng chỉ kết thúc ở CA đối tác.
- Không ánh xạ mọi chứng chỉ của một CA thành cùng một tài khoản quyền cao.
- Không dùng Subject hoặc CN làm principal nếu chưa có quy tắc định danh ổn định.
- Giới hạn quyền theo dịch vụ, hành động, tài nguyên và môi trường.
- Kiểm tra trạng thái quyền ở mỗi yêu cầu hoặc theo cơ chế cache có thời hạn phù hợp.
- Ghi nhận principal đã xác minh và quyết định authorization.

## 9. Quản lý trust store và thay đổi CA

Mỗi miền cần quản lý trust store của mình theo quy trình kiểm soát thay đổi. Các thay đổi gồm thêm root, gỡ root, thay intermediate, cross-signing, thay khóa CA hoặc thay profile phát hành.

Trước khi thêm trust anchor:

- Xác minh nguồn và fingerprint qua kênh độc lập.
- Xác định chính xác ứng dụng và hướng xác minh sẽ sử dụng nó.
- Giới hạn phạm vi CA và namespace.
- Phê duyệt bởi chủ sở hữu bảo mật và chủ sở hữu dịch vụ.
- Kiểm thử đường dẫn và chứng chỉ đại diện.
- Ghi mã phiên bản trust bundle và thời điểm hiệu lực.

Trước khi gỡ trust anchor:

- Xác định chứng chỉ và dịch vụ còn phụ thuộc.
- Kiểm tra hệ thống ngoại tuyến, dự phòng và bên thứ ba.
- Chuyển chứng chỉ hoặc đường dẫn sang CA mới.
- Xác nhận không còn kết nối hợp lệ phụ thuộc root cũ.
- Có kế hoạch rollback phù hợp, ngoại trừ trường hợp root bị xâm phạm.
- Theo dõi lỗi sau khi gỡ.

### Thay đổi khẩn cấp

Nếu khóa CA đối tác bị xâm phạm, miền nhận phải đánh giá toàn bộ chứng chỉ và đường dẫn phụ thuộc. Có thể cần ngừng tin CA, chặn kết nối, thu hồi chứng chỉ, yêu cầu cấp lại và thay trust anchor. Không nên giữ CA bị xâm phạm chỉ để duy trì tương thích.

Nếu chỉ một workload bị lộ khóa, có thể thu hồi chứng chỉ hoặc vô hiệu hóa principal tương ứng mà không nhất thiết gỡ toàn bộ root đối tác. Quyết định phụ thuộc phạm vi sự cố và khả năng tin cậy của CA.

## 10. Thu hồi và trạng thái chứng chỉ liên miền

Hai miền cần thống nhất cách kiểm tra trạng thái chứng chỉ. Các lựa chọn có thể gồm CRL, Delta CRL, OCSP, OCSP stapling hoặc cơ chế trạng thái được profile quy định.

Cần xác định:

- Ai phát hành CRL hoặc OCSP response?
- Bên nào chịu trách nhiệm truy cập nguồn trạng thái?
- Những chứng chỉ nào phải được kiểm tra: leaf, intermediate hay cả hai theo chính sách?
- Freshness tối đa là bao lâu?
- Khi responder hoặc distribution point không sẵn sàng, hệ thống fail closed hay áp dụng ngoại lệ giới hạn?
- Ai thông báo và xử lý khi chứng chỉ bị thu hồi?
- Làm thế nào để truyền thông tin thu hồi khẩn cấp giữa hai miền?

Không được coi trạng thái không xác định là trạng thái tốt. Với giao tiếp có quyền cao hoặc dữ liệu nhạy cảm, chính sách thường cần yêu cầu trạng thái đủ mới và xử lý nghiêm khi không thể xác minh. Nếu cho phép dùng cache cũ trong một cửa sổ giới hạn, phải xác định thời gian, phạm vi và người phê duyệt ngoại lệ.

### Thu hồi và vô hiệu hóa quyền cục bộ

Thu hồi chứng chỉ và vô hiệu hóa quyền trong ứng dụng là hai hành động liên quan nhưng khác nhau. Nếu một principal bị nghi lạm dụng, bên nhận có thể cần chặn principal ngay lập tức trong authorization store, đồng thời yêu cầu CA thu hồi chứng chỉ. Không nên chờ chu kỳ CRL tiếp theo nếu rủi ro cần chặn ngay.

## 11. Quản trị quan hệ tin cậy và trách nhiệm hai bên

Một quan hệ mTLS liên miền cần thỏa thuận vận hành, không chỉ trao đổi tệp CA. Hai bên nên có đầu mối và trách nhiệm rõ ràng.

| Chủ đề | Trách nhiệm cần thống nhất |
|---|---|
| Chủ sở hữu nghiệp vụ | Mục đích kết nối, dữ liệu và dịch vụ được chia sẻ |
| Chủ sở hữu PKI | CA, trust anchor, profile và chính sách chứng chỉ |
| Quản lý khóa | Bảo vệ khóa, quyền sử dụng, sao lưu và ứng phó lộ khóa |
| Vận hành kết nối | Endpoint, TLS policy, chứng chỉ và giám sát |
| Quản lý danh tính | Namespace, ánh xạ principal và trạng thái tài khoản/workload |
| Authorization | Tài nguyên, hành động và quyền được cấp |
| Thu hồi | Thời gian phản hồi, thông báo và quy trình chặn |
| Thay đổi | Lịch nâng cấp CA, thay chứng chỉ và thay trust bundle |
| Sự cố | Đầu mối 24/7 hoặc kênh khẩn cấp phù hợp, phạm vi thông báo |
| Kết thúc quan hệ | Thu hồi chứng chỉ, gỡ trust anchor, xóa quyền và xác nhận hoàn tất |

### Thỏa thuận tin cậy

Tài liệu thỏa thuận nên nêu ít nhất:

- Danh tính và chủ sở hữu của hai miền.
- Dịch vụ, endpoint và hướng kết nối.
- Trust anchor và CA được chấp nhận.
- Profile chứng chỉ, EKU, SAN và thuật toán.
- Phương thức kiểm tra thu hồi và freshness.
- Quy tắc ánh xạ danh tính và quyền.
- Thời hạn, gia hạn và điều kiện chấm dứt.
- Quy trình thay đổi và thông báo.
- Quy trình ứng phó sự cố và thời gian phản hồi.
- Bằng chứng kiểm toán cần trao đổi.

Không nên coi việc ký thỏa thuận là thay thế kiểm soát kỹ thuật. Chính sách trong hệ thống phải thực thi đúng phạm vi đã thỏa thuận.

## 12. Vòng đời chứng chỉ và khóa trong quan hệ liên miền

Chứng chỉ đối tác cần được quản lý từ đăng ký đến thu hồi. Một chứng chỉ còn hiệu lực về mặt thời gian nhưng quan hệ đối tác đã chấm dứt vẫn không nên được chấp nhận.

Các sự kiện cần xử lý:

- Workload được đăng ký hoặc ngừng hoạt động.
- Chủ sở hữu dịch vụ thay đổi.
- Khóa riêng được xoay vòng.
- Chứng chỉ hết hạn hoặc được cấp lại.
- CA trung gian hoặc root thay đổi.
- Quan hệ đối tác thay đổi phạm vi.
- Một miền bị xâm phạm hoặc không còn đáp ứng chính sách.
- Thỏa thuận liên miền kết thúc.

Khi cấp lại chứng chỉ, cần kiểm tra định danh và quyền còn đúng không; không mặc định thông tin cũ vẫn hợp lệ. Khi một miền ngừng hợp tác, cần thu hồi hoặc vô hiệu hóa chứng chỉ liên quan, gỡ quyền ứng dụng, xóa trust anchor chuyên biệt nếu không còn cần và xác nhận các endpoint không còn chấp nhận peer cũ.

### Chứng chỉ ngắn hạn

Chứng chỉ có thời hạn ngắn có thể giảm thời gian một credential bị lạm dụng nếu quy trình thu hồi chậm. Tuy nhiên, thời hạn ngắn không thay thế kiểm tra trạng thái hoặc quản lý quyền. Cần bảo đảm hệ thống cấp phát có thể gia hạn an toàn và không tạo ra khoảng trống khi dịch vụ không lấy được chứng chỉ mới.

## 13. TLS termination, proxy và truyền danh tính

Trong kiến trúc có load balancer, gateway hoặc proxy, cần xác định nơi thực hiện mTLS. Thành phần kết thúc TLS là bên trực tiếp xác minh chứng chỉ peer trong phiên đó.

Nếu gateway xác minh client certificate rồi chuyển yêu cầu đến backend, backend cần biết danh tính đã xác minh đến từ gateway đáng tin cậy. Có thể truyền principal qua một kênh nội bộ được bảo vệ, nhưng phải ngăn client bên ngoài tự gửi hoặc ghi đè metadata danh tính.

Các yêu cầu:

- Gateway chỉ chấp nhận trust anchor và profile được phê duyệt.
- Gateway kiểm tra đầy đủ chain, SAN, EKU, trạng thái và chính sách.
- Header hoặc metadata danh tính do client cung cấp phải bị loại bỏ hoặc ghi đè.
- Backend chỉ tin metadata từ gateway đã được xác thực và được phép truyền danh tính.
- Kết nối gateway-backend có xác thực riêng nếu ranh giới tin cậy yêu cầu.
- Log cần phân biệt peer TLS trực tiếp và principal được chuyển tiếp.

Nếu TLS passthrough, endpoint cuối cùng mới là bên xác minh chứng chỉ. Không được cho rằng proxy đã xác minh khi nó chỉ chuyển tiếp byte TLS.

## 14. Rủi ro thường gặp khi thiết lập tin cậy hai chiều

| Sai lầm | Hậu quả | Kiểm soát |
|---|---|---|
| Hai bên nhập toàn bộ CA của nhau | Phạm vi tin cậy rộng hơn nhu cầu | Chỉ chấp nhận CA/profile chuyên biệt |
| Cho rằng trust một chiều tự động thành hai chiều | Một hướng handshake thất bại hoặc không được xác minh | Cấu hình và kiểm thử riêng từng hướng |
| Coi CA được tin là authorization | Mọi chứng chỉ do CA phát hành có thể được cấp quyền quá rộng | Ánh xạ principal và quyền theo danh tính cụ thể |
| Không ràng buộc namespace | Danh tính trùng hoặc giả mạo giữa miền | SAN/URI namespace rõ và kiểm tra nguồn |
| Không xác minh fingerprint root | Cài CA giả hoặc sai CA | Xác nhận qua kênh độc lập |
| Dùng chung một trust store cho mọi ứng dụng | Ứng dụng nhận nhiều CA không cần thiết | Trust store theo mục đích và phạm vi |
| Bỏ qua thu hồi đối tác | Chứng chỉ bị lộ vẫn được chấp nhận | CRL/OCSP và chặn principal cục bộ |
| Không có đầu mối sự cố | Thu hồi hoặc thay CA chậm | Thỏa thuận liên lạc và SLA sự cố |
| Proxy chuyển tiếp header tự khai | Giả mạo danh tính client | Chỉ tin metadata từ proxy đã xác thực |
| Không gỡ trust khi kết thúc hợp tác | Quan hệ tin cậy còn tồn tại ngoài ý muốn | Quy trình offboarding và xác minh gỡ bỏ |
| Tin chứng chỉ hợp lệ là đủ | Peer có thể gọi tài nguyên ngoài quyền | Authorization theo hành động và tài nguyên |

## 15. Ma trận kiểm thử liên miền

Kiểm thử cần bao phủ từng hướng xác minh, loại danh tính và tình huống vòng đời.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| A xác minh server B | B trình chứng chỉ có chain và SAN hợp lệ; CA B được A tin cho mục đích đó | A xác minh thành công |
| B xác minh client A | A trình client certificate thuộc profile được B chấp nhận | B xác minh thành công |
| Chỉ cấu hình trust A→B | A tin CA B, B chưa tin CA A | Chỉ hướng được cấu hình hoạt động; không giả định hai chiều |
| Chứng chỉ từ CA không được phép | Peer trình chứng chỉ do CA ngoài phạm vi phát hành | Từ chối |
| SAN ngoài namespace | CA được tin nhưng định danh không thuộc namespace đối tác | Từ chối |
| EKU sai mục đích | Chứng chỉ chỉ có serverAuth nhưng được dùng làm client identity | Từ chối theo profile |
| Chứng chỉ bị thu hồi | CRL/OCSP báo revoked | Từ chối và ghi nhận |
| Trạng thái không xác định | Không lấy được dữ liệu đủ mới | Áp dụng chính sách; không coi là good |
| Chứng chỉ hợp lệ nhưng principal không được cấp quyền | TLS xác thực thành công, ứng dụng không có quyền | Từ chối thao tác ở authorization |
| Khóa riêng không khớp chứng chỉ | Peer không chứng minh được quyền kiểm soát khóa | Handshake thất bại |
| Root giả hoặc fingerprint sai | Trust anchor không khớp bản đã phê duyệt | Không cài đặt và từ chối |
| Intermediate vượt giới hạn | PathLenConstraint hoặc Name Constraints bị vi phạm | Đường dẫn không hợp lệ |
| Thay CA đối tác | Trust bundle mới được triển khai theo kế hoạch | Chỉ chấp nhận đường dẫn mới sau khi xác minh |
| Đối tác ngừng hoạt động | Quan hệ bị chấm dứt, chứng chỉ hoặc principal cũ còn tồn tại | Chặn quyền và gỡ trust theo quy trình |
| Proxy chuyển danh tính | Header bên ngoài cố giả mạo principal | Gateway loại bỏ/ghi đè; backend chỉ tin gateway |
| TLS session được tái sử dụng | Phiên cũ tồn tại sau khi quyền thay đổi | Thời hạn phiên và chính sách vô hiệu hóa giới hạn rủi ro |

### Kiểm thử riêng cho mỗi hướng

Nên lập hai bộ kiểm thử độc lập:

- A là client, B là server: A xác minh server B; B xác minh client A.
- B là client, A là server: B xác minh server A; A xác minh client B.

Mỗi bộ phải có ca thành công, sai CA, sai SAN, sai EKU, hết hạn, thu hồi, trạng thái không xác định, sai khóa và principal không có quyền. Không chỉ kiểm tra một kết nối thành công rồi kết luận quan hệ hai chiều đã hoàn chỉnh.

## 16. Quy trình triển khai theo giai đoạn

Một kế hoạch triển khai có thể gồm:

1. **Khởi tạo quan hệ:** xác định chủ sở hữu, mục đích, dịch vụ và dữ liệu được trao đổi.
2. **Đánh giá rủi ro:** xác định loại danh tính, quyền, tác động và mức bảo đảm.
3. **Chốt mô hình PKI:** chọn trust anchor trực tiếp, CA chuyên biệt, cross-certification hoặc bridge/federation.
4. **Thống nhất profile:** xác định EKU, SAN, namespace, thuật toán, thời hạn và kiểm tra thu hồi.
5. **Trao đổi trust anchor:** xác minh fingerprint qua kênh độc lập và phê duyệt ở cả hai miền.
6. **Cấu hình từng hướng:** thiết lập trust store và chính sách server/client riêng.
7. **Ánh xạ danh tính và quyền:** tạo principal cụ thể, giới hạn tài nguyên và hành động.
8. **Kiểm thử trong môi trường giới hạn:** xác minh cả hai hướng và các trường hợp âm tính.
9. **Triển khai có giám sát:** mở quyền theo từng dịch vụ hoặc nhóm workload.
10. **Đối soát và vận hành:** theo dõi chứng chỉ, trạng thái thu hồi, lỗi handshake và thay đổi trust.
11. **Rà soát định kỳ:** xác nhận chủ sở hữu, phạm vi, CA, profile và quyền vẫn cần thiết.
12. **Kết thúc quan hệ:** thu hồi credential, vô hiệu hóa principal, gỡ trust anchor và xác nhận không còn kết nối được phép.

Nên bắt đầu với một dịch vụ có phạm vi hẹp và dữ liệu ít nhạy cảm để kiểm chứng mô hình. Sau khi xác nhận các ranh giới tin cậy và vận hành, có thể mở rộng theo phê duyệt. Không nên đưa trust anchor vào toàn bộ tổ chức trước khi biết rõ những ứng dụng nào sẽ sử dụng nó.

## 17. Checklist quản trị tin cậy hai chiều

Trước khi đưa quan hệ vào vận hành, hãy xác nhận:

1. Hai miền và chủ sở hữu nghiệp vụ đã được xác định.
2. Mục đích, dịch vụ, dữ liệu và hướng kết nối đã được mô tả.
3. Mỗi hướng xác minh có trust store và chính sách rõ ràng.
4. Trust anchor được xác minh qua kênh độc lập.
5. Chỉ CA và profile cần thiết được chấp nhận.
6. Namespace SAN hoặc URI của mỗi miền không gây nhầm lẫn.
7. EKU, Key Usage, Name Constraints và Certificate Policies phù hợp.
8. Chuỗi chứng chỉ, thời hạn và trạng thái thu hồi được kiểm tra.
9. Danh tính chứng chỉ được ánh xạ sang principal cục bộ cụ thể.
10. Authorization giới hạn theo tài nguyên và hành động.
11. Proxy hoặc TLS terminator có trách nhiệm xác minh rõ ràng.
12. Có đầu mối gia hạn, thay CA, thu hồi và sự cố ở cả hai miền.
13. Có phiên bản trust bundle và bằng chứng triển khai.
14. Có thời hạn hoặc điều kiện kết thúc quan hệ.
15. Đã kiểm thử cả hai hướng và các trường hợp từ chối.
16. Có quy trình offboarding để xóa trust và quyền khi hợp tác kết thúc.

## Kết luận

Thiết lập tin cậy hai chiều giữa các miền quản trị là quá trình thống nhất và thực thi phạm vi xác minh giữa các bên độc lập. Mỗi miền phải xác định trust anchor, CA, profile, namespace, trạng thái chứng chỉ và cách ánh xạ danh tính của đối tác. Trong mTLS, hai hướng xác minh cần được cấu hình riêng; tin cậy một chiều không tự tạo ra tin cậy hai chiều.

Chứng chỉ hợp lệ chỉ xác nhận danh tính theo phạm vi PKI đã chấp nhận. Ứng dụng vẫn phải ánh xạ danh tính sang principal cục bộ và kiểm tra quyền cho từng tài nguyên, hành động. Quản trị trust anchor qua kênh độc lập, giới hạn CA, kiểm tra thu hồi, quản lý thay đổi và có quy trình kết thúc quan hệ giúp hai miền giao tiếp an toàn mà không mở rộng niềm tin vượt quá nhu cầu.
