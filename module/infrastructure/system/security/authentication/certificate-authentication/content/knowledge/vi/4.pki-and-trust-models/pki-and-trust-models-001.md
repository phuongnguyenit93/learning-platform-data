# Vai trò của CA, RA, kho công bố và bên xác minh

Hạ tầng khóa công khai (Public Key Infrastructure, PKI) là tập hợp vai trò, chính sách, quy trình và thành phần kỹ thuật giúp tạo lập, phân phối, xác minh và thu hồi chứng chỉ số. PKI không chỉ là một CA hay một kho chứa tệp chứng chỉ. Một hệ thống tin cậy cần xác định ai kiểm tra danh tính người đăng ký, ai phát hành chứng chỉ, nơi công bố thông tin chứng chỉ, ai quyết định tin cậy và theo chính sách nào.

Bốn vai trò thường gặp là tổ chức phát hành chứng chỉ (Certificate Authority, CA), tổ chức đăng ký (Registration Authority, RA), kho công bố (repository) và bên xác minh hoặc bên dựa vào chứng chỉ (relying party). Các vai trò có thể do những tổ chức hoặc hệ thống khác nhau đảm nhiệm. Trong triển khai nhỏ, một tổ chức có thể kiêm nhiều vai trò, nhưng trách nhiệm và ranh giới tin cậy vẫn cần được phân biệt rõ.

Bài học trình bày PKI ở mức khái niệm bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Bốn vai trò trong một PKI

| Vai trò | Trách nhiệm chính | Câu hỏi mà vai trò trả lời |
|---|---|---|
| CA | Phát hành, ký, gia hạn, đình chỉ hoặc thu hồi chứng chỉ theo chính sách | Chứng chỉ nào được CA chứng thực và CA chịu trách nhiệm phát hành ra sao? |
| RA | Tiếp nhận yêu cầu, xác minh danh tính và quyền đăng ký, đề xuất hoặc phê duyệt yêu cầu theo thẩm quyền | Người hoặc hệ thống yêu cầu có đủ điều kiện nhận chứng chỉ này không? |
| Kho công bố | Lưu trữ và phân phối chứng chỉ công khai, CRL và thông tin liên quan | Bên cần xác minh có thể lấy dữ liệu chứng chỉ và trạng thái ở đâu? |
| Bên xác minh (relying party) | Kiểm tra chuỗi chứng chỉ, danh tính, mục đích, trạng thái và chính sách trước khi dựa vào chứng chỉ | Có đủ cơ sở để chấp nhận danh tính và tiếp tục giao dịch không? |

Các vai trò này không thể thay thế cho nhau. RA xác minh hồ sơ đăng ký nhưng thường không ký chứng chỉ bằng khóa riêng của CA. Kho công bố cung cấp dữ liệu nhưng không quyết định dữ liệu đó có đáng tin hay không. Bên xác minh phải tự áp dụng chính sách tin cậy của mình; việc tải được chứng chỉ từ một địa chỉ công bố không đồng nghĩa chứng chỉ hợp lệ.

## Certificate Authority (CA): tổ chức phát hành chứng chỉ

CA là thực thể chịu trách nhiệm phát hành và ký chứng chỉ số. CA dùng khóa riêng ký chứng chỉ để bên khác có thể kiểm tra chữ ký bằng khóa công khai tương ứng. CA phải vận hành theo chính sách chứng thực, kiểm soát quyền phát hành và bảo vệ khóa ký ở mức phù hợp với mức độ tin cậy mà chứng chỉ đại diện.

Các trách nhiệm thường thuộc CA gồm:

- Xác định và duy trì chính sách phát hành chứng chỉ, bao gồm loại chủ thể, mục đích sử dụng, thời hạn và yêu cầu bằng chứng.
- Kiểm tra yêu cầu đã được phê duyệt và các thuộc tính cần đưa vào chứng chỉ.
- Ký và phát hành chứng chỉ theo đúng hồ sơ, chính sách và thẩm quyền.
- Quản lý gia hạn, thay thế, đình chỉ hoặc thu hồi chứng chỉ.
- Công bố thông tin cần thiết để bên khác xây dựng đường dẫn chứng thực và kiểm tra trạng thái.
- Lưu vết hoạt động phát hành, thay đổi cấu hình, sử dụng khóa và xử lý sự cố.

Khóa riêng của CA có giá trị đặc biệt cao. Nếu khóa ký CA bị lộ, kẻ tấn công có thể tạo chứng chỉ giả mà bên xác minh tin cậy CA đó có thể chấp nhận. Vì vậy, khóa CA thường được bảo vệ bằng kiểm soát truy cập nghiêm ngặt, phân tách nhiệm vụ, quy trình phê duyệt nhiều người và thiết bị bảo vệ khóa phù hợp. Các biện pháp như HSM có thể được sử dụng tùy mô hình rủi ro, nhưng thiết bị bảo vệ không thay thế quy trình quản trị khóa và kiểm soát vận hành.

### CA gốc và CA trung gian

PKI thường tổ chức CA theo phân cấp. CA gốc (root CA) nằm ở đỉnh đường dẫn tin cậy. Khóa công khai của nó được phân phối và cấu hình làm trust anchor tại các bên xác minh theo một quy trình tin cậy. CA gốc có thể ký chứng chỉ cho CA trung gian; CA trung gian tiếp tục ký chứng chỉ cho máy chủ, máy khách, thiết bị hoặc chủ thể khác.

```mermaid
flowchart TD
    R[Root CA / Trust anchor] --> I1[Intermediate CA: máy chủ]
    R --> I2[Intermediate CA: thiết bị và workload]
    I1 --> S[Chứng chỉ máy chủ]
    I2 --> C[Chứng chỉ máy khách hoặc thiết bị]
    S --> V[Bên xác minh]
    C --> V
```

CA trung gian giúp giới hạn phạm vi của khóa ký và tách các miền phát hành. Ví dụ, một CA trung gian có thể chỉ phát hành chứng chỉ máy chủ trong một miền tên nhất định, còn CA khác phát hành chứng chỉ thiết bị. Nếu khóa của một CA trung gian bị xâm phạm, phạm vi ảnh hưởng có thể được giới hạn bởi cấu trúc phân cấp, chính sách và các ràng buộc đường dẫn, dù việc khắc phục vẫn có thể tác động đến nhiều chứng chỉ phía dưới.

Trust anchor là dữ liệu tin cậy được bên xác minh cấu hình; nó không được tin chỉ vì một chứng chỉ tự ký hoặc xuất hiện trong kho công bố. Việc thêm, thay thế hoặc gỡ trust anchor là thay đổi ranh giới tin cậy và cần được quản lý có kiểm soát.

## Registration Authority (RA): tổ chức đăng ký và xác minh chủ thể

RA là vai trò tiếp nhận và xác minh yêu cầu chứng chỉ trước khi CA phát hành. RA giúp tách việc xác minh danh tính và quyền đăng ký khỏi thao tác ký bằng khóa riêng của CA. Trong một số mô hình, RA có thể phê duyệt yêu cầu; trong mô hình khác, RA đưa ra kết quả kiểm tra để CA hoặc một quy trình được ủy quyền quyết định.

Tùy loại chứng chỉ và chính sách, RA có thể cần xác minh:

- Danh tính cá nhân, tổ chức, thiết bị hoặc workload đăng ký.
- Quyền đại diện hoặc thẩm quyền của người gửi yêu cầu.
- Quyền kiểm soát định danh được yêu cầu, chẳng hạn tên miền hoặc một định danh tài nguyên.
- Tính hợp lệ của yêu cầu ký chứng chỉ (CSR), bao gồm khóa công khai và các thuộc tính được phép.
- Mục đích sử dụng chứng chỉ và việc yêu cầu có phù hợp với chính sách phát hành hay không.
- Bằng chứng xác minh đã được thu thập, thời điểm, người thực hiện và kết quả phê duyệt.

RA không nên chỉ kiểm tra rằng biểu mẫu đã được điền đủ. Bằng chứng phải phù hợp với mức rủi ro của chứng chỉ. Ví dụ, chứng chỉ cho một tên miền cần xác minh quyền kiểm soát tên miền theo quy trình thích hợp; chứng chỉ đại diện cho một tổ chức có thể cần xác minh tư cách pháp lý và quyền của người đại diện. Chứng chỉ cho thiết bị nội bộ có thể dựa trên quy trình đăng ký thiết bị được tổ chức kiểm soát.

### Phân tách RA và CA

Một lợi ích của việc tách RA khỏi CA là giảm số người hoặc hệ thống có quyền tiếp cận khóa ký CA. RA có thể kiểm tra hồ sơ và chuyển kết quả phê duyệt đến CA qua một kênh được bảo vệ. CA chỉ phát hành khi yêu cầu đáp ứng điều kiện và có bằng chứng phê duyệt hợp lệ.

Phân tách vai trò cần đi kèm kiểm soát thực tế:

- Danh tính và quyền của nhân viên RA phải được xác thực và giới hạn theo nhiệm vụ.
- Quyết định phê duyệt cần được ghi nhận và có thể kiểm tra lại.
- Yêu cầu sau phê duyệt không được sửa thuộc tính nhạy cảm mà không có bước phê duyệt tương ứng.
- CA cần xác minh nguồn gốc và tính toàn vẹn của yêu cầu đã được RA phê duyệt.
- Một người không nên có khả năng tự tạo yêu cầu, tự phê duyệt và tự sử dụng khóa CA nếu chính sách yêu cầu phân tách nhiệm vụ.

Trong hệ thống nhỏ, RA và CA có thể do cùng một tổ chức vận hành hoặc thậm chí được tích hợp trong cùng một dịch vụ. Khi đó, cần thể hiện rõ các bước kiểm tra, quyền hạn và nhật ký để tránh một thao tác đăng ký không được kiểm soát dẫn trực tiếp đến việc ký chứng chỉ.

## Kho công bố (repository): nơi phân phối dữ liệu PKI

Kho công bố là nơi cung cấp dữ liệu công khai mà các bên tham gia PKI cần tra cứu. Nội dung thường bao gồm chứng chỉ CA, chứng chỉ trung gian, chứng chỉ đầu cuối, danh sách thu hồi chứng chỉ (Certificate Revocation List, CRL) và tài liệu chính sách hoặc thông tin truy cập trạng thái.

Kho công bố có thể hỗ trợ các bên:

- Lấy chứng chỉ CA trung gian còn thiếu để xây dựng đường dẫn chứng thực.
- Tra cứu chứng chỉ công khai của chủ thể khi cần.
- Lấy CRL để biết các chứng chỉ nào trong phạm vi CRL đã bị thu hồi.
- Tìm thông tin về điểm truy cập trạng thái chứng chỉ hoặc chính sách áp dụng.
- Lấy tài liệu CP/CPS và thông tin vận hành liên quan nếu tổ chức công bố.

Trong chứng chỉ X.509, Authority Information Access (AIA) có thể chỉ ra nơi lấy chứng chỉ CA phát hành hoặc điểm truy cập OCSP; CRL Distribution Points (CDP) có thể chỉ ra nơi lấy CRL. Đây là thông tin định vị tài nguyên, không phải bằng chứng rằng dữ liệu tải về tự động đáng tin. Bên xác minh vẫn phải kiểm tra chữ ký, chuỗi, phạm vi áp dụng và chính sách của dữ liệu nhận được.

### Kho công bố không phải là trust anchor

Kho công bố chủ yếu giải quyết khả năng sẵn có và phân phối dữ liệu. Kẻ tấn công có thể thay thế, chặn hoặc làm gián đoạn dữ liệu truyền qua một kho không được bảo vệ. Chữ ký trên chứng chỉ và CRL cho phép bên xác minh kiểm tra tính toàn vẹn và nguồn phát hành; việc cấu hình trust anchor theo một kênh quản trị đáng tin cậy mới xác lập điểm bắt đầu của đường dẫn tin cậy.

Do đó, cần phân biệt:

| Thành phần | Chức năng | Điều không thể suy ra |
|---|---|---|
| Trust store của bên xác minh | Chứa trust anchor được cấu hình chấp nhận | Không chứng minh mọi chứng chỉ trong kho công bố đều hợp lệ |
| Kho công bố | Phân phối chứng chỉ và dữ liệu trạng thái | Không tự quyết định CA nào đáng tin |
| Chữ ký CA trên chứng chỉ | Chứng thực nội dung chứng chỉ theo khóa ký của CA | Không tự chứng minh chứng chỉ còn hiệu lực hoặc đúng mục đích |
| CRL/OCSP | Cung cấp thông tin trạng thái thu hồi | Không thay thế kiểm tra đường dẫn, danh tính và quyền sử dụng |

Kho công bố cần có tính sẵn sàng, tính toàn vẹn và quy trình cập nhật phù hợp. Nếu CRL cũ không được thay thế đúng hạn, bên xác minh có thể không có thông tin trạng thái mới nhất. Nếu kho công bố bị gián đoạn, chính sách kiểm tra thu hồi cần xác định rõ hành vi khi không thể truy cập nguồn trạng thái.

## Bên xác minh (relying party): thực thể quyết định có tin cậy hay không

Bên xác minh là người dùng, thiết bị, dịch vụ hoặc hệ thống dựa vào chứng chỉ để đưa ra quyết định. Trong một kết nối TLS, máy khách thường là bên xác minh chứng chỉ máy chủ; khi dùng mTLS, máy chủ cũng là bên xác minh chứng chỉ máy khách. Một ứng dụng ký tài liệu hoặc kiểm tra chữ ký cũng có thể là relying party.

Bên xác minh không chỉ kiểm tra chữ ký của CA. Một quy trình xác minh thường bao gồm:

1. **Xây dựng đường dẫn chứng chỉ:** tìm chuỗi từ chứng chỉ đầu cuối qua các CA trung gian đến trust anchor được chấp nhận.
2. **Xác minh chữ ký và ràng buộc:** kiểm tra chữ ký từng cấp, Basic Constraints, giới hạn CA và các ràng buộc đường dẫn.
3. **Kiểm tra thời hạn:** xác định chứng chỉ đã có hiệu lực và chưa hết hạn tại thời điểm cần đánh giá.
4. **Kiểm tra danh tính:** đối chiếu tên hoặc định danh trong SAN với chủ thể mà bên xác minh mong đợi.
5. **Kiểm tra mục đích:** kiểm tra Key Usage, EKU, chính sách chứng chỉ và ngữ cảnh sử dụng.
6. **Kiểm tra trạng thái:** đánh giá thông tin thu hồi theo chính sách, ví dụ CRL hoặc OCSP.
7. **Áp dụng chính sách cục bộ:** quyết định CA, loại chứng chỉ, thuật toán, độ mạnh khóa và danh tính nào được chấp nhận.
8. **Ánh xạ và phân quyền:** nếu chứng chỉ dùng để xác thực, ánh xạ danh tính sang principal và kiểm tra quyền cho hành động cụ thể.

Việc một chứng chỉ có chuỗi chữ ký hợp lệ không đủ để chấp nhận nó trong mọi bối cảnh. Một chứng chỉ có thể được phát hành hợp lệ nhưng không dành cho xác thực máy chủ, tên SAN có thể không khớp dịch vụ đang truy cập, hoặc chứng chỉ có thể đã bị thu hồi. Bên xác minh cần kiểm tra theo mục đích cụ thể chứ không chỉ kiểm tra “chứng chỉ có CA ký”.

### CRL và OCSP trong quyết định của bên xác minh

CRL là danh sách do CA hoặc đơn vị phát hành CRL được ủy quyền ký, chứa số sê-ri của các chứng chỉ bị thu hồi trong một phạm vi nhất định. Bên xác minh tải CRL, kiểm tra chữ ký, thẩm quyền của bên phát hành, thời hạn cập nhật và phạm vi áp dụng trước khi dùng thông tin trong danh sách. CRL có thể lớn và không phải lúc nào cũng cập nhật tức thời.

OCSP (Online Certificate Status Protocol) cho phép truy vấn trạng thái của một chứng chỉ. Một OCSP responder trả lời trạng thái như `good`, `revoked` hoặc `unknown`, cùng thông tin thời gian và chữ ký phản hồi. Bên xác minh phải kiểm tra chữ ký và thẩm quyền của responder, thời điểm hiệu lực và việc phản hồi có áp dụng cho chứng chỉ đang xét hay không. Phản hồi `good` chỉ nói rằng responder không báo chứng chỉ bị thu hồi theo dữ liệu và chính sách mà nó biết; nó không thay thế việc xác minh chứng chỉ hoặc chứng minh danh tính đúng.

Chính sách khi không truy cập được CRL hoặc OCSP cần được xác định trước. Chấp nhận khi không kiểm tra được trạng thái (soft fail) có thể cải thiện tính sẵn sàng nhưng tăng rủi ro chấp nhận chứng chỉ đã bị thu hồi. Từ chối khi không kiểm tra được (hard fail) giảm rủi ro đó nhưng có thể gây gián đoạn nếu hạ tầng trạng thái gặp sự cố. Lựa chọn cần dựa trên mô hình đe dọa, loại giao dịch và yêu cầu sẵn sàng.

## Luồng phối hợp giữa các vai trò

Một quy trình cấp chứng chỉ điển hình có thể được mô tả như sau:

```mermaid
sequenceDiagram
    participant A as Chủ thể đăng ký
    participant R as RA
    participant C as CA
    participant P as Kho công bố
    participant V as Bên xác minh
    A->>R: Gửi yêu cầu và bằng chứng danh tính
    R->>R: Xác minh danh tính, quyền và thuộc tính
    R-->>C: Chuyển yêu cầu đã được phê duyệt
    C->>C: Kiểm tra phê duyệt và chính sách phát hành
    C->>C: Ký và phát hành chứng chỉ
    C-->>A: Trả chứng chỉ cho chủ thể
    C-->>P: Công bố chứng chỉ và thông tin liên quan
    V->>P: Lấy CA trung gian hoặc trạng thái khi cần
    P-->>V: Trả dữ liệu công bố
    V->>V: Xác minh đường dẫn, danh tính, mục đích và trạng thái
    V-->>V: Chấp nhận hoặc từ chối theo chính sách
```

Sơ đồ thể hiện trách nhiệm logic; trong thực tế, các bước có thể được tự động hóa, kết hợp hoặc phân phối qua nhiều hệ thống. Chủ thể đăng ký có thể tự tạo cặp khóa và gửi CSR chứa khóa công khai, trong khi khóa riêng vẫn ở dưới quyền kiểm soát của chủ thể. Một số quy trình có thể tạo khóa trong môi trường được kiểm soát thay mặt chủ thể, nhưng cần chính sách bảo vệ và bàn giao khóa riêng rõ ràng.

CA có thể công bố chứng chỉ và dữ liệu trạng thái trực tiếp hoặc qua dịch vụ khác. Bên xác minh có thể lấy chứng chỉ trung gian từ kho, cache dữ liệu hoặc dùng thông tin đã có. Dù đường đi dữ liệu khác nhau, quyết định tin cậy vẫn thuộc về bên xác minh và dựa trên trust anchor cùng chính sách mà bên đó cấu hình.

## Chính sách chứng thực và trách nhiệm vận hành

Certificate Policy (CP) mô tả các yêu cầu và điều kiện mà một loại chứng chỉ hoặc một miền PKI cam kết áp dụng. Certification Practice Statement (CPS) mô tả cách CA thực hiện các yêu cầu đó trong thực tế. CP/CPS có thể đề cập đến:

- Quy trình xác minh danh tính và quyền đăng ký.
- Điều kiện cấp, gia hạn, đình chỉ và thu hồi chứng chỉ.
- Yêu cầu tạo, lưu trữ, sao lưu và sử dụng khóa.
- Kiểm soát nhân sự, phân tách nhiệm vụ và phê duyệt.
- Kiểm toán, lưu nhật ký, ứng phó sự cố và khôi phục hoạt động.
- Thời hạn chứng chỉ, thuật toán và mục đích sử dụng.
- Cơ chế công bố chứng chỉ, CRL, OCSP và thông báo sự cố.

CP/CPS giúp relying party và các bên liên quan hiểu mức bảo đảm mà CA tuyên bố cung cấp. Tuy nhiên, việc một tài liệu chính sách tồn tại không tự chứng minh CA đang thực hiện đúng. Cần có kiểm toán, bằng chứng vận hành, quản trị thay đổi và cơ chế xử lý vi phạm.

## Phân tách trách nhiệm và các rủi ro cần xem xét

| Rủi ro | Vai trò hoặc ranh giới bị ảnh hưởng | Biện pháp kiểm soát tiêu biểu |
|---|---|---|
| Cấp chứng chỉ cho sai chủ thể | RA và CA | Xác minh danh tính độc lập, kiểm tra quyền yêu cầu, phê duyệt và lưu bằng chứng |
| Lạm dụng khóa ký CA | CA | Bảo vệ khóa, phân tách nhiệm vụ, kiểm soát truy cập, giám sát và quy trình ứng phó |
| Sửa thuộc tính sau phê duyệt | RA đến CA | Ràng buộc phê duyệt với toàn bộ nội dung yêu cầu, kiểm tra tính toàn vẹn khi chuyển giao |
| Phân phối chứng chỉ hoặc CRL cũ | Kho công bố | Theo dõi thời điểm phát hành, thời hạn, giám sát cập nhật và cache |
| Thay thế dữ liệu tại kho | Kho công bố và bên xác minh | Xác minh chữ ký, issuer, phạm vi và trust anchor; bảo vệ kênh phân phối |
| Cấu hình CA tin cậy quá rộng | Bên xác minh | Giới hạn trust anchor, EKU, SAN, chính sách và miền tên được chấp nhận |
| Không kiểm tra thu hồi | Bên xác minh | Quy định rõ CRL/OCSP, soft fail/hard fail và giám sát nguồn trạng thái |
| Ánh xạ sai danh tính thành quyền | Bên xác minh và ứng dụng | Ánh xạ principal rõ ràng, authorization riêng theo tài nguyên và hành động |

Phân tách nhiệm vụ không chỉ là chia người dùng thành nhiều nhóm. Các bước phải có ranh giới kỹ thuật và bằng chứng có thể kiểm tra: yêu cầu nào được phê duyệt, ai phê duyệt, nội dung nào được ký, khóa nào được sử dụng và chứng chỉ nào đã được công bố hoặc thu hồi.

## Ví dụ đánh giá một quyết định tin cậy

Giả sử một dịch vụ nội bộ nhận kết nối từ một workload. Workload gửi chứng chỉ máy khách. Bên xác minh không nên chỉ hỏi “chứng chỉ có chữ ký hợp lệ không?” mà cần đi qua các câu hỏi theo vai trò:

1. CA nào phát hành chứng chỉ và CA đó có nằm trong miền tin cậy mà dịch vụ này chấp nhận không?
2. RA hoặc quy trình tương đương đã xác minh quyền của workload được đăng ký định danh đó chưa?
3. Chứng chỉ có chuỗi hợp lệ, còn hạn, đúng mục đích client authentication và không bị thu hồi theo chính sách không?
4. SAN hoặc định danh được quy định có khớp workload mà dịch vụ mong đợi không?
5. Workload có chứng minh đang nắm giữ khóa riêng tương ứng không?
6. Principal sau khi xác thực có quyền thực hiện hành động đang yêu cầu không?

Kho công bố có thể cung cấp CA trung gian và thông tin thu hồi, nhưng không trả lời thay cho câu hỏi về quyền của workload. CA chứng thực khóa và định danh theo chính sách phát hành, nhưng không quyết định quyền nghiệp vụ ở từng API. Ứng dụng hoặc lớp authorization chịu trách nhiệm quyết định quyền cuối cùng.

## Tiêu chí kiểm thử và review PKI

Khi đánh giá một PKI hoặc tích hợp chứng chỉ, cần kiểm tra ít nhất:

1. Trách nhiệm CA, RA, kho công bố và relying party có được xác định rõ không?
2. Có thể truy vết yêu cầu từ bằng chứng xác minh, phê duyệt đến chứng chỉ đã ký không?
3. Khóa riêng CA được bảo vệ và quyền phát hành được phân tách như thế nào?
4. Trust anchor được phân phối và thay đổi bằng quy trình nào? Bên xác minh có thể nhận CA ngoài dự kiến không?
5. Kho công bố cung cấp đúng chứng chỉ trung gian và dữ liệu trạng thái mới nhất theo chính sách không?
6. Bên xác minh kiểm tra chuỗi, thời hạn, SAN, EKU, thuật toán, chính sách và trạng thái thu hồi không?
7. Khi CRL/OCSP không truy cập được, hệ thống xử lý theo soft fail hay hard fail đã được phê duyệt?
8. Chứng chỉ hợp lệ nhưng sai danh tính hoặc sai mục đích có bị từ chối không?
9. Xác thực thành công có được tách khỏi quyết định phân quyền không?
10. Có quy trình thu hồi, thay khóa, xoay vòng chứng chỉ và ứng phó khi CA hoặc khóa riêng bị xâm phạm không?

Kiểm thử nên bao gồm chứng chỉ hợp lệ, chứng chỉ hết hạn, sai SAN, sai EKU, thiếu CA trung gian, CA không tin cậy, chứng chỉ bị thu hồi, dữ liệu trạng thái cũ và tình huống không thể truy cập kho công bố. Cần xác nhận hệ thống từ chối đúng trường hợp, ghi nhận đủ thông tin để điều tra và không tự động hạ thấp chính sách khi một thành phần PKI gặp lỗi.

## Kết luận

CA chịu trách nhiệm phát hành và ký chứng chỉ; RA xác minh danh tính cùng quyền đăng ký; kho công bố phân phối chứng chỉ và thông tin trạng thái; bên xác minh xây dựng đường dẫn tin cậy, kiểm tra danh tính, mục đích, trạng thái và quyết định có dựa vào chứng chỉ hay không. Một PKI vững chắc xác định rõ trách nhiệm, bảo vệ khóa CA, ràng buộc phê duyệt với nội dung được ký, duy trì dữ liệu công bố và để bên xác minh áp dụng chính sách của mình. Chứng chỉ được tải về hoặc có chữ ký hợp lệ chỉ là một phần của quyết định tin cậy; danh tính, ngữ cảnh sử dụng và quyền truy cập vẫn phải được kiểm tra riêng.
