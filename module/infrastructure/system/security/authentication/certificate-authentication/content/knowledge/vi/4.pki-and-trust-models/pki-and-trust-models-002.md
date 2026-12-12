# Chứng chỉ gốc, chứng chỉ trung gian và chứng chỉ thực thể cuối

## Mục tiêu

Trong hạ tầng khóa công khai (PKI), một chứng chỉ số thường không đứng riêng lẻ. Chứng chỉ của máy chủ, thiết bị hoặc người dùng có thể được một tổ chức phát hành chứng chỉ (CA) ký; chứng chỉ CA đó lại có thể được một CA cấp cao hơn ký. Chuỗi các chữ ký và ràng buộc này giúp bên xác thực đi từ chứng chỉ cần kiểm tra đến một điểm tin cậy đã được cấu hình.

Ba vai trò thường gặp là:

- **Chứng chỉ gốc (root certificate):** chứng chỉ của CA gốc, thường được tự ký và được cài đặt hoặc cấu hình làm điểm tin cậy.
- **Chứng chỉ trung gian (intermediate certificate):** chứng chỉ CA được một CA khác ký, dùng để phát hành chứng chỉ cho CA cấp dưới hoặc cho thực thể cuối.
- **Chứng chỉ thực thể cuối (end-entity certificate):** chứng chỉ được cấp cho máy chủ, thiết bị, người dùng hoặc một thực thể cần xác thực; nó không được dùng làm CA trong đường dẫn chứng chỉ.

Hiểu đúng vai trò của từng loại giúp tránh nhầm lẫn giữa chữ ký hợp lệ và niềm tin, giữa CA và chủ thể được xác thực, cũng như giữa xác thực danh tính và cấp quyền truy cập.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hay nền tảng triển khai. Sau bài học, bạn có thể:

- Phân biệt chứng chỉ gốc, chứng chỉ trung gian và chứng chỉ thực thể cuối.
- Mô tả cách CA ký và xác minh chứng chỉ trong một hệ thống phân cấp.
- Giải thích vai trò của trust anchor và trust store.
- Phân biệt chuỗi chứng chỉ được gửi với đường dẫn chứng chỉ được xác minh.
- Nhận biết các điều kiện cần để một chứng chỉ CA được chấp nhận.
- Đánh giá một chuỗi chứng chỉ và phát hiện lỗi về vai trò, chữ ký, mục đích hoặc chính sách tin cậy.

## 1. Chứng chỉ số và mối quan hệ phát hành

Chứng chỉ X.509 là một cấu trúc dữ liệu được ký số, liên kết một khóa công khai với thông tin về chủ thể và các thuộc tính sử dụng. Nó thường chứa các thông tin như:

- Chủ thể (Subject) được chứng chỉ mô tả.
- Tổ chức phát hành (Issuer) đã ký chứng chỉ.
- Khóa công khai và thuật toán khóa (Subject Public Key Info).
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Số sê-ri do issuer cấp.
- Các phần mở rộng như Subject Alternative Name, Basic Constraints, Key Usage, Extended Key Usage và thông tin thu hồi.
- Chữ ký số của issuer trên phần nội dung chứng chỉ được ký.

Chứng chỉ công khai không phải là bí mật. Điều cần bảo vệ là khóa riêng tương ứng với khóa công khai trong chứng chỉ. Khi một CA ký chứng chỉ, CA dùng khóa riêng của mình để tạo chữ ký. Bên nhận có thể dùng khóa công khai của CA để kiểm tra chữ ký và phát hiện nội dung chứng chỉ đã bị thay đổi.

Một chữ ký chứng chỉ hợp lệ chỉ chứng minh rằng nội dung được ký bởi khóa riêng tương ứng với khóa công khai issuer đang dùng để xác minh. Để tin danh tính trong chứng chỉ, bên nhận còn phải biết vì sao khóa công khai của issuer đáng tin cậy và chứng chỉ có phù hợp với mục đích đang kiểm tra hay không.

### Quan hệ issuer và subject

Trong một cấu trúc đơn giản, Subject của chứng chỉ CA cấp trên tương ứng với Issuer trong chứng chỉ do CA đó phát hành. Tuy nhiên, so khớp tên Issuer và Subject chỉ là một phần của việc xây dựng đường dẫn. Bên xác thực vẫn phải kiểm tra chữ ký bằng khóa công khai thích hợp, các ràng buộc tên, chính sách và những điều kiện khác.

Ví dụ:

- Root CA phát hành chứng chỉ cho Intermediate CA.
- Intermediate CA phát hành chứng chỉ cho một máy chủ.
- Máy chủ trình chứng chỉ của chính nó và thường cả chứng chỉ trung gian cần thiết để bên nhận có thể xây dựng đường dẫn.

~~~mermaid
flowchart TD
    Root["Chứng chỉ CA gốc"]
    Intermediate["Chứng chỉ CA trung gian"]
    Leaf["Chứng chỉ máy chủ / thiết bị"]
    Root -->|"ký chứng chỉ trung gian"| Intermediate
    Intermediate -->|"ký chứng chỉ thực thể cuối"| Leaf
~~~

Mũi tên thể hiện quan hệ phát hành và chữ ký: CA phía trên ký chứng chỉ của chủ thể phía dưới. Khi xác minh, bên nhận kiểm tra chữ ký của chứng chỉ con bằng khóa công khai trong chứng chỉ issuer tương ứng, rồi tiếp tục cho đến điểm tin cậy.

## 2. Chứng chỉ gốc và trust anchor

Chứng chỉ gốc thường là chứng chỉ X.509 của CA gốc. Nó thường có Subject và Issuer giống nhau, được ký bằng khóa riêng tương ứng với khóa công khai trong chính chứng chỉ. Tuy vậy, việc một chứng chỉ tự ký không tự làm cho nó đáng tin.

**Niềm tin vào CA gốc đến từ việc bên xác thực chủ động chấp nhận nó làm trust anchor**, chẳng hạn thông qua cấu hình của hệ điều hành, trình duyệt, thiết bị, tổ chức hoặc một quy trình phân phối tin cậy. Chữ ký tự ký giúp kiểm tra tính nhất quán giữa khóa và nội dung chứng chỉ, nhưng không chứng minh CA đó xứng đáng được tin cậy.

### Trust anchor là gì?

Trust anchor là thông tin tin cậy mà thuật toán xác minh đường dẫn sử dụng làm điểm bắt đầu hoặc điểm kết thúc tin cậy. Nó thường được biểu diễn bằng khóa công khai và thông tin nhận dạng của CA; trong nhiều hệ thống, nó được lưu dưới dạng chứng chỉ gốc trong trust store.

Cần phân biệt:

- **Root certificate:** một chứng chỉ X.509 cụ thể, thường tự ký, chứa khóa công khai và thông tin của CA gốc.
- **Trust anchor:** cấu hình tin cậy mà bên xác thực chấp nhận. Nó có thể tham chiếu chứng chỉ gốc, nhưng về mặt mô hình PKIX không nhất thiết phải được xử lý như một chứng chỉ thông thường trong đường dẫn.

Điều này quan trọng khi phân tích đường dẫn: không nên giả định mọi extension nằm trong chứng chỉ gốc sẽ luôn được xử lý giống extension của các chứng chỉ trung gian. Các ràng buộc bổ sung có thể được đặt trong cấu hình trust anchor hoặc chính sách của bên xác thực.

### Trust store

Trust store là kho chứa các điểm tin cậy mà một thành phần sử dụng để xác minh chứng chỉ. Tùy hệ thống, kho này có thể chứa:

- CA gốc công khai được tổ chức hoặc nhà cung cấp hệ điều hành chấp nhận.
- CA nội bộ được quản trị viên phân phối cho thiết bị thuộc tổ chức.
- Các trust anchor chuyên biệt cho một ứng dụng hoặc một nhóm dịch vụ.
- Thông tin chính sách hoặc giới hạn tin cậy gắn với CA.

Trust store càng rộng thì phạm vi CA có thể được chấp nhận càng lớn. Cài đặt một CA gốc không phù hợp hoặc phân phối CA nội bộ thiếu kiểm soát có thể khiến bên xác thực chấp nhận chứng chỉ được cấp bởi một tổ chức không nên có quyền xác thực danh tính đó.

Vì vậy, quản lý trust store là một phần của quản trị danh tính và ranh giới tin cậy. Cần xác định ai có quyền thêm, xóa hoặc thay thế trust anchor, thiết bị nào nhận cấu hình đó và cách kiểm tra thay đổi.

## 3. Chứng chỉ trung gian

Chứng chỉ trung gian là chứng chỉ CA được CA cấp trên ký. CA trung gian thường được sử dụng để tách khóa phát hành hằng ngày khỏi khóa của CA gốc. CA gốc có thể được giữ ngoại tuyến hoặc bảo vệ nghiêm ngặt hơn; CA trung gian thực hiện các hoạt động cấp phát thường xuyên.

Một PKI có thể có một hoặc nhiều tầng trung gian:

~~~mermaid
flowchart TD
    Root["Root CA<br/>Trust anchor"]
    Policy["Policy / Issuing CA"]
    Service["Service CA"]
    Web["Chứng chỉ máy chủ"]
    Device["Chứng chỉ thiết bị"]
    Root --> Policy
    Policy --> Service
    Service --> Web
    Service --> Device
~~~

Trong ví dụ, Root CA ký chứng chỉ cho Policy CA. Policy CA ký chứng chỉ cho Service CA. Service CA cấp chứng chỉ cho máy chủ và thiết bị. Mỗi tầng có thể chịu trách nhiệm cho một nhóm danh tính, môi trường hoặc mục đích phát hành khác nhau.

### Vì sao dùng CA trung gian?

Một số lý do phổ biến:

- **Giới hạn phạm vi ảnh hưởng:** nếu khóa của một CA trung gian bị lộ, tổ chức có thể thu hồi hoặc thay thế CA đó mà không nhất thiết phải thay toàn bộ CA gốc.
- **Tách nhiệm vụ:** các CA trung gian có thể phụ trách những nhóm danh tính hoặc quy trình cấp phát riêng.
- **Bảo vệ khóa gốc:** khóa gốc có thể được giữ trong môi trường kiểm soát cao, chỉ sử dụng cho hoạt động ký CA hoặc gia hạn theo quy trình nghiêm ngặt.
- **Áp dụng chính sách:** các tầng trung gian có thể có giới hạn về loại chứng chỉ, tên, mục đích và độ sâu của đường dẫn.
- **Vận hành theo vùng hoặc đơn vị:** tổ chức lớn có thể giao quyền phát hành cho các CA theo khu vực, bộ phận hoặc hệ thống.

Việc có nhiều tầng CA không tự làm PKI an toàn hơn. Mỗi CA trung gian tạo thêm một khóa riêng, một chứng chỉ, một chính sách và một quy trình vận hành cần bảo vệ. Nếu cấu hình sai, tầng trung gian có thể mở rộng quyền tin cậy ngoài dự kiến.

### Điều kiện để chứng chỉ trung gian được chấp nhận

Một chứng chỉ trung gian thường phải thỏa mãn các điều kiện như:

- Chữ ký của chứng chỉ được xác minh bằng khóa công khai của issuer phù hợp.
- Basic Constraints xác định chứng chỉ là CA (cA = TRUE).
- Nếu Key Usage hiện diện, nó cho phép keyCertSign để xác minh chữ ký chứng chỉ.
- Chứng chỉ còn hiệu lực tại thời điểm xác minh.
- Các giới hạn về path length, name constraints và certificate policies được tuân thủ.
- Mục đích và phạm vi phát hành phù hợp với chính sách của trust anchor và bên xác thực.
- Trạng thái thu hồi được xử lý theo chính sách áp dụng.

Không phải mọi chứng chỉ do một CA ký đều là chứng chỉ CA. Chứng chỉ của một máy chủ do CA cấp là chứng chỉ thực thể cuối nếu nó không được phát hành với vai trò CA.

## 4. Chứng chỉ thực thể cuối

Chứng chỉ thực thể cuối (end-entity certificate) được cấp cho chủ thể cần xác thực hoặc bảo vệ một mục đích cụ thể. Chủ thể có thể là:

- Máy chủ hoặc tên miền.
- Thiết bị mạng, thiết bị đầu cuối hoặc thiết bị công nghiệp.
- Người dùng hoặc danh tính cá nhân trong một hệ thống được quản lý.
- Dịch vụ hoặc workload cần xác thực với dịch vụ khác.
- Một thực thể ký dữ liệu hoặc tài liệu theo chính sách được xác định.

Chứng chỉ thực thể cuối thường chứa khóa công khai mà chủ thể sử dụng để chứng minh quyền kiểm soát khóa riêng tương ứng. Nó không được dùng để phát hành chứng chỉ CA khác.

### Dấu hiệu nhận biết

Một chứng chỉ thực thể cuối thường có:

- Basic Constraints với cA = FALSE, hoặc không có Basic Constraints theo hồ sơ áp dụng.
- Key Usage giới hạn theo mục đích, ví dụ digitalSignature hoặc keyEncipherment khi phù hợp với thuật toán và giao thức.
- Extended Key Usage mô tả mục đích như server authentication hoặc client authentication khi hồ sơ chứng chỉ yêu cầu.
- Subject Alternative Name chứa định danh mà bên xác thực cần đối chiếu, chẳng hạn tên DNS hoặc URI.
- Thời hạn hiệu lực và chính sách cấp phát phù hợp với loại chủ thể.

Không được chỉ dựa vào tên Subject để quyết định chứng chỉ được dùng cho mục đích nào. Bên xác thực cần kiểm tra SAN, Key Usage, EKU và chính sách tương ứng với giao thức.

### Chứng chỉ máy chủ và chứng chỉ máy khách

Trong TLS, chứng chỉ máy chủ thường giúp client xác minh danh tính máy chủ mà nó đang kết nối. Client kiểm tra chuỗi tin cậy và tên máy chủ mong đợi, sau đó xác minh bằng chứng sở hữu khóa riêng trong quá trình bắt tay.

Với xác thực máy khách bằng chứng chỉ (client certificate authentication), máy chủ yêu cầu client trình chứng chỉ và chứng minh kiểm soát khóa riêng tương ứng. Máy chủ xác minh danh tính client theo trust anchor, chính sách và mục đích sử dụng được chấp nhận.

Chứng chỉ máy chủ và máy khách đều có thể là chứng chỉ thực thể cuối. Việc chúng được sử dụng theo hướng nào phụ thuộc vào EKU, chính sách và giao thức, không phụ thuộc vào việc chúng được CA trung gian nào phát hành.

## 5. So sánh ba vai trò

| Tiêu chí | Chứng chỉ gốc | Chứng chỉ trung gian | Chứng chỉ thực thể cuối |
|---|---|---|---|
| Chủ thể thường là | CA gốc | CA cấp dưới | Máy chủ, thiết bị, người dùng hoặc dịch vụ |
| Vai trò | Điểm tin cậy được cấu hình hoặc chứng chỉ đại diện CA gốc | CA phát hành các chứng chỉ cấp dưới | Danh tính hoặc khóa cần được xác thực |
| Issuer | Thường trùng Subject | CA cấp trên | CA trung gian hoặc CA gốc |
| Chữ ký | Thường tự ký; niềm tin đến từ cấu hình trust anchor | Được CA cấp trên ký | Được CA phát hành ký |
| Basic Constraints | Thường cA = TRUE | cA = TRUE | cA = FALSE hoặc lược bỏ theo hồ sơ |
| Key Usage | Thường cho phép keyCertSign, có thể cRLSign | Thường cho phép keyCertSign, có thể cRLSign | Theo mục đích của chủ thể; không dùng keyCertSign để phát hành CA |
| Có phát hành chứng chỉ khác? | Có thể ký CA trung gian hoặc thực thể cuối theo chính sách | Có thể ký CA cấp dưới hoặc thực thể cuối theo giới hạn | Không |
| Có được gửi trong kết nối TLS? | Thường không cần gửi nếu client đã có trust anchor | Thường được gửi để hỗ trợ xây dựng đường dẫn | Thường được gửi để xác thực chủ thể |
| Cách tin cậy | Được cấu hình trước trong trust store hoặc chính sách | Được tin qua chuỗi đến trust anchor | Được tin sau khi xác minh đường dẫn và mục đích |

Bảng mô tả mô hình phổ biến, không phải mọi hồ sơ PKI đều dùng cùng một cách phân tầng hoặc cùng một tập extension. Ví dụ, trust anchor có thể được cấu hình dưới dạng thông tin khóa và tên thay vì một chứng chỉ gốc được gửi trên mạng.

## 6. Chuỗi chứng chỉ và đường dẫn chứng chỉ

Hai thuật ngữ thường bị dùng thay thế cho nhau nhưng có ý nghĩa khác nhau:

- **Certificate chain (chuỗi chứng chỉ):** tập chứng chỉ được cung cấp hoặc thu thập để thể hiện mối quan hệ issuer và subject.
- **Certification path (đường dẫn chứng chỉ):** đường dẫn được bên xác thực xây dựng và kiểm tra từ chứng chỉ đích đến trust anchor theo một chính sách cụ thể.

Một máy chủ TLS thường gửi chứng chỉ thực thể cuối cùng và các chứng chỉ CA trung gian cần thiết. Máy chủ thường không gửi chứng chỉ gốc vì client đã có trust anchor trong trust store. Tuy nhiên, cách gửi cụ thể phụ thuộc giao thức và cấu hình.

~~~mermaid
flowchart LR
    subgraph Presented["Chứng chỉ được máy chủ cung cấp"]
        Leaf["Chứng chỉ máy chủ"]
        Intermediate["CA trung gian"]
        Leaf --> Intermediate
    end
    subgraph Local["Thông tin tin cậy phía client"]
        Root["Trust anchor / CA gốc"]
    end
    Intermediate -->|"xây dựng đường dẫn"| Root
~~~

Sơ đồ thể hiện một trường hợp thông dụng: máy chủ cung cấp chứng chỉ của mình cùng CA trung gian, còn client có sẵn trust anchor. Client không chỉ ghép các chứng chỉ theo tên; nó phải kiểm tra chữ ký và chính sách.

### Path building

Path building là quá trình tìm đường dẫn có thể nối chứng chỉ đích với một trust anchor được chấp nhận. Một chứng chỉ có thể có nhiều chứng chỉ issuer phù hợp, chẳng hạn trong mô hình cross-signing. Vì vậy, có thể tồn tại nhiều đường dẫn ứng viên.

Việc tìm được một chuỗi có Subject/Issuer khớp nhau không có nghĩa chuỗi đó hợp lệ. Path building chỉ tạo ra ứng viên để xác minh.

### Path validation

Path validation kiểm tra đường dẫn ứng viên có đáp ứng các điều kiện tin cậy hay không. Những kiểm tra thường gặp gồm:

1. Chữ ký của mỗi chứng chỉ được xác minh bằng khóa công khai của issuer thích hợp.
2. Đường dẫn kết thúc ở trust anchor được bên xác thực chấp nhận.
3. Chứng chỉ còn hiệu lực theo thời gian kiểm tra.
4. Basic Constraints cho phép các chứng chỉ trung gian giữ vai trò CA.
5. Key Usage và Extended Key Usage phù hợp với mục đích xác thực.
6. Path length, name constraints và certificate policies không bị vi phạm.
7. Các critical extension được xử lý đúng.
8. Trạng thái thu hồi được kiểm tra theo chính sách của hệ thống.

Một chứng chỉ có chữ ký hợp lệ vẫn có thể bị từ chối nếu nó hết hạn, sai tên máy chủ, không có mục đích sử dụng phù hợp hoặc nằm trong một đường dẫn không được tin cậy.

## 7. Ví dụ phân tích một đường dẫn

Giả sử một dịch vụ cần xác thực máy chủ api.example.test. Hệ thống có cấu trúc:

~~~mermaid
flowchart TD
    Root["Example Root CA"]
    Intermediate["Example Issuing CA"]
    Server["api.example.test<br/>Server certificate"]
    Root -->|"ký chứng chỉ CA"| Intermediate
    Intermediate -->|"ký chứng chỉ máy chủ"| Server
~~~

Client nhận chứng chỉ máy chủ và chứng chỉ Example Issuing CA. Trust store của client đã có Example Root CA.

Để chấp nhận kết nối, client cần kiểm tra:

- Chứng chỉ máy chủ được Example Issuing CA ký đúng.
- Chứng chỉ Example Issuing CA được Example Root CA ký đúng.
- Example Root CA là trust anchor mà client chấp nhận.
- Chứng chỉ máy chủ còn hiệu lực.
- SAN có định danh khớp với api.example.test.
- Key Usage và EKU phù hợp với xác thực máy chủ TLS.
- Các ràng buộc CA, chính sách và trạng thái thu hồi được xử lý theo yêu cầu.
- Máy chủ chứng minh kiểm soát khóa riêng tương ứng trong quá trình bắt tay TLS.

Nếu chữ ký của chứng chỉ máy chủ đúng nhưng client không tin Example Root CA, kết nối không được chấp nhận theo chính sách tin cậy đó. Nếu Example Root CA được tin nhưng SAN không khớp tên máy chủ, chứng chỉ vẫn không xác thực được máy chủ mà client mong đợi.

### Điều gì xảy ra khi CA trung gian bị lộ khóa?

Nếu khóa riêng của Example Issuing CA bị lộ, kẻ tấn công có thể tạo chữ ký cho chứng chỉ mới trong phạm vi mà CA đó được chấp nhận. Hệ thống cần có quy trình thu hồi chứng chỉ CA trung gian hoặc loại bỏ nó khỏi đường dẫn tin cậy, thay thế khóa và đánh giá các chứng chỉ đã phát hành.

Thu hồi CA trung gian có thể ảnh hưởng đến nhiều chứng chỉ thực thể cuối được ký bởi CA đó. Vì vậy, việc phân tách CA theo mục đích và phạm vi có thể giảm vùng ảnh hưởng, nhưng phải cân đối với chi phí quản trị.

## 8. Cross-signing và nhiều đường dẫn có thể có

Trong một số PKI, một CA có thể có nhiều chứng chỉ khác nhau cùng đại diện cho một khóa hoặc một danh tính CA, nhưng được ký bởi các CA cấp trên khác nhau. Cách làm này thường được gọi là cross-signing.

Cross-signing có thể hỗ trợ chuyển đổi từ một hệ thống tin cậy cũ sang hệ thống mới hoặc giúp các client có trust store khác nhau xây dựng đường dẫn. Tuy nhiên, nó cũng có thể tạo ra nhiều đường dẫn ứng viên.

~~~mermaid
flowchart TD
    OldRoot["Root CA cũ"]
    NewRoot["Root CA mới"]
    CrossA["Chứng chỉ CA trung gian<br/>được Root cũ ký"]
    CrossB["Chứng chỉ CA trung gian<br/>được Root mới ký"]
    Leaf["Chứng chỉ thực thể cuối"]
    OldRoot --> CrossA
    NewRoot --> CrossB
    CrossA --> Leaf
    CrossB --> Leaf
~~~

Trong sơ đồ, hai chứng chỉ CA trung gian có thể cùng chứa khóa công khai của một CA, nhưng issuer và chữ ký khác nhau. Client có thể xây dựng đường dẫn qua một trong hai nhánh tùy trust store và chính sách.

Không nên giả định rằng mọi client đều chọn cùng một đường dẫn. Một đường dẫn có thể kết thúc ở trust anchor được chấp nhận, trong khi đường dẫn khác kết thúc ở CA mà client không tin. Việc kiểm thử phải bao gồm các trust store và môi trường thực tế cần hỗ trợ.

## 9. Những lỗi thiết kế và cấu hình thường gặp

**Tin chứng chỉ gốc chỉ vì nó tự ký.** Chữ ký tự ký không tạo ra niềm tin. Trust anchor phải được phân phối và chấp nhận qua một quy trình đáng tin cậy.

**Gửi hoặc yêu cầu chứng chỉ gốc trong mọi kết nối.** Thông thường, client đã có trust anchor trong trust store; máy chủ cung cấp chứng chỉ thực thể cuối và các CA trung gian cần thiết. Việc gửi root không thay thế cấu hình tin cậy phía client.

**Nhầm CA trung gian với chứng chỉ thực thể cuối.** Chứng chỉ của máy chủ do CA ký không trở thành CA. Bên xác thực cần kiểm tra Basic Constraints và Key Usage.

**Chỉ so sánh Subject và Issuer.** Tên khớp không chứng minh chữ ký hợp lệ. Phải xác minh chữ ký bằng khóa công khai issuer và áp dụng các ràng buộc khác.

**Bỏ qua SAN và chỉ kiểm tra Common Name.** Việc xác minh tên máy chủ cần tuân theo quy tắc hiện hành của giao thức và hồ sơ chứng chỉ; không nên dựa vào một trường tên cũ khi SAN được yêu cầu.

**Không kiểm tra mục đích sử dụng.** Chứng chỉ có thể hợp lệ về chữ ký nhưng không phù hợp với server authentication, client authentication hoặc mục đích đang yêu cầu.

**Cho CA trung gian quyền phát hành quá rộng.** Thiếu giới hạn về path length, name constraints, policy hoặc quyền quản trị có thể khiến một CA cấp dưới phát hành chứng chỉ vượt phạm vi dự định.

**Không có quy trình xử lý khi CA bị xâm phạm.** Nếu khóa CA bị lộ, cần xác định chứng chỉ nào chịu ảnh hưởng, cách thu hồi, cách phân phối trạng thái mới và cách thay khóa.

**Cài đặt trust anchor tùy tiện.** Một CA được thêm vào trust store có thể làm thay đổi đáng kể những danh tính mà hệ thống chấp nhận. Việc quản trị trust store cần có kiểm soát thay đổi và kiểm toán.

## 10. Quy trình review một chuỗi chứng chỉ

Khi đánh giá một cấu trúc PKI hoặc một kết nối đang sử dụng chứng chỉ, hãy đi theo các bước sau:

1. **Xác định chứng chỉ đích:** đó là chứng chỉ máy chủ, thiết bị, người dùng hay workload? Định danh nào cần được xác minh?
2. **Xác định trust anchor:** bên xác thực tin CA nào, trust anchor được cài đặt từ đâu và chính sách nào cho phép sử dụng?
3. **Xây dựng đường dẫn ứng viên:** liệt kê chứng chỉ issuer và CA trung gian cần thiết để nối chứng chỉ đích đến trust anchor.
4. **Kiểm tra vai trò từng chứng chỉ:** CA trung gian phải có Basic Constraints phù hợp; chứng chỉ thực thể cuối không được sử dụng làm CA.
5. **Xác minh chữ ký:** kiểm tra chữ ký của từng chứng chỉ bằng khóa công khai issuer thích hợp.
6. **Kiểm tra thời hạn và trạng thái:** xác minh thời hạn, thu hồi và các chính sách thời gian.
7. **Kiểm tra mục đích:** đối chiếu SAN, Key Usage, EKU và yêu cầu của giao thức.
8. **Kiểm tra ràng buộc đường dẫn:** xem xét path length, name constraints, certificate policies và critical extensions.
9. **Xác minh bằng chứng sở hữu khóa:** kiểm tra giao thức có chứng minh bên kết nối kiểm soát khóa riêng hay không.
10. **Đánh giá cấp quyền:** sau khi xác thực, ánh xạ danh tính sang quyền truy cập theo chính sách ứng dụng.

Kết quả review cần chỉ ra rõ lỗi nằm ở đâu: trust anchor không được chấp nhận, chữ ký sai, chứng chỉ hết hạn, tên không khớp, CA không đủ quyền, mục đích không phù hợp hay bằng chứng sở hữu khóa không hợp lệ. Việc xác định đúng nguyên nhân giúp xử lý lỗi mà không nới lỏng toàn bộ chính sách tin cậy.

## 11. Bài tập phân tích

Một tổ chức có một CA gốc ngoại tuyến, hai CA trung gian và nhiều chứng chỉ cho máy chủ, thiết bị. CA trung gian thứ nhất chỉ phát hành chứng chỉ máy chủ; CA trung gian thứ hai phát hành chứng chỉ cho thiết bị nội bộ.

Hãy phân tích các câu hỏi:

1. Vì sao tổ chức không nên dùng trực tiếp khóa CA gốc để ký mọi chứng chỉ máy chủ và thiết bị?
2. Trust anchor được phân phối và lưu ở đâu trong các hệ thống cần xác minh?
3. Máy chủ cần gửi những chứng chỉ nào để client có thể xây dựng đường dẫn?
4. Vì sao chứng chỉ CA trung gian phải được kiểm tra Basic Constraints và Key Usage?
5. Nếu chứng chỉ máy chủ có chữ ký hợp lệ nhưng SAN không khớp tên client truy cập, client nên xử lý thế nào?
6. Nếu CA trung gian thứ hai bị lộ khóa riêng, phạm vi ảnh hưởng có thể được giới hạn ra sao?
7. Nếu cùng một CA trung gian có chứng chỉ cross-signed bởi hai root khác nhau, vì sao hai client có trust store khác nhau có thể chấp nhận kết quả khác nhau?
8. Sau khi xác thực chứng chỉ thiết bị, hệ thống cần thêm bước nào để quyết định thiết bị được phép truy cập tài nguyên?

**Gợi ý tự kiểm tra:**

- Khóa CA gốc cần được bảo vệ nghiêm ngặt vì nó có thể tạo ra các CA trung gian hoặc chứng chỉ nằm trong phạm vi tin cậy rộng.
- Trust anchor thường được cấu hình sẵn trong trust store hoặc chính sách tin cậy của bên xác thực.
- Máy chủ thường cung cấp chứng chỉ thực thể cuối và các chứng chỉ trung gian cần thiết; root thường đã có ở phía client.
- CA trung gian cần được xác định đúng vai trò CA và được phép xác minh chữ ký chứng chỉ theo Key Usage khi extension này hiện diện.
- Tên không khớp là lỗi xác thực danh tính máy chủ; chữ ký hợp lệ không khắc phục được lỗi đó.
- Thu hồi CA trung gian, thay khóa và phân tách phạm vi CA có thể giúp giới hạn ảnh hưởng.
- Đường dẫn cross-signed phụ thuộc trust anchor và chính sách của từng client.
- Xác thực chứng chỉ không tự cấp quyền ứng dụng; cần bước ủy quyền theo danh tính và chính sách.

## 12. Checklist đánh giá vai trò chứng chỉ

Trước khi chấp nhận một đường dẫn chứng chỉ, hãy kiểm tra:

- [ ] Chứng chỉ đích thuộc về đúng máy chủ, thiết bị, người dùng hoặc workload cần xác thực?
- [ ] Trust anchor được cấu hình và phân phối qua kênh tin cậy?
- [ ] Chứng chỉ gốc có được chấp nhận theo chính sách thay vì chỉ vì nó tự ký?
- [ ] Các CA trung gian có chữ ký hợp lệ từ issuer phù hợp?
- [ ] Basic Constraints xác định đúng CA và thực thể cuối?
- [ ] Key Usage và Extended Key Usage phù hợp với vai trò của từng chứng chỉ?
- [ ] SAN hoặc định danh cần thiết khớp với chủ thể mà bên xác thực mong đợi?
- [ ] Đường dẫn đáp ứng path length, name constraints và certificate policies?
- [ ] Chứng chỉ còn hiệu lực và trạng thái thu hồi được xử lý theo chính sách?
- [ ] Bên kết nối chứng minh được quyền kiểm soát khóa riêng tương ứng?
- [ ] Các đường dẫn cross-signed hoặc đường dẫn thay thế đã được đánh giá trong trust store mục tiêu?
- [ ] Sau xác thực, ứng dụng có thực hiện quyết định ủy quyền riêng?

Chứng chỉ gốc, chứng chỉ trung gian và chứng chỉ thực thể cuối tạo thành các vai trò khác nhau trong PKI. Chứng chỉ gốc đại diện cho điểm tin cậy được cấu hình; chứng chỉ trung gian mở rộng khả năng phát hành theo một chuỗi có kiểm soát; chứng chỉ thực thể cuối gắn khóa công khai với chủ thể cần xác thực. Bên xác thực phải kiểm tra đường dẫn, chữ ký, vai trò, mục đích và chính sách trước khi kết luận danh tính được tin cậy.
