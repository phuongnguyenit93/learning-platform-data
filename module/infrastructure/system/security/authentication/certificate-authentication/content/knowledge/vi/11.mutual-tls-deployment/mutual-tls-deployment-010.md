# Ranh giới tin cậy giữa các môi trường, tổ chức và dịch vụ dùng mTLS

Mutual TLS (mTLS) cho phép hai đầu của một kết nối TLS xác thực chứng chỉ của nhau. Cơ chế này hữu ích khi dịch vụ cần xác minh danh tính máy khách, workload hoặc hệ thống đối tác ở tầng kết nối. Tuy nhiên, việc hai phía xác thực thành công không tự xác định toàn bộ ranh giới tin cậy của hệ thống. Một CA được chấp nhận quá rộng, một trust store dùng chung giữa môi trường thử nghiệm và sản xuất, hoặc một proxy chuyển tiếp danh tính không an toàn có thể khiến phạm vi tin cậy vượt xa dự kiến.

Thiết kế mTLS cần trả lời rõ: tổ chức nào được tin cậy, môi trường nào được kết nối, dịch vụ nào được phép đại diện cho danh tính nào, chứng chỉ được xác minh theo chính sách nào và quyền nào được cấp sau xác thực. Ranh giới tin cậy phải được xác định ở cả tầng PKI, kết nối TLS, ánh xạ danh tính, phân quyền ứng dụng và quy trình vận hành.

Bài học trình bày các nguyên tắc bảo mật và quản trị mTLS tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## mTLS xác thực hai đầu kết nối, nhưng không tự định nghĩa quyền truy cập

Trong TLS một chiều phổ biến, máy khách xác minh chứng chỉ máy chủ. Với mTLS, máy chủ cũng yêu cầu và xác minh chứng chỉ máy khách. Mỗi phía kiểm tra chứng chỉ của đối tác dựa trên trust anchor, chính sách và danh tính mà phía đó chấp nhận.

Quy trình xác thực ở mỗi hướng thường gồm:

1. Xây dựng chuỗi từ chứng chỉ đầu cuối đến trust anchor được cấu hình tin cậy.
2. Kiểm tra chữ ký, thời hạn, Key Usage, Extended Key Usage (EKU), ràng buộc đường dẫn và trạng thái thu hồi theo chính sách.
3. Đối chiếu danh tính trong Subject Alternative Name (SAN) với loại chủ thể và dịch vụ mong đợi.
4. Xác minh bằng chứng sở hữu khóa riêng tương ứng trong quá trình bắt tay.
5. Ánh xạ danh tính chứng chỉ thành principal hoặc danh tính kết nối mà hệ thống sử dụng.
6. Áp dụng authorization cho hành động và tài nguyên cụ thể.

Chứng chỉ hợp lệ cho biết một CA được tin cậy đã chứng thực liên kết giữa khóa công khai và thông tin định danh theo chính sách phát hành. Bằng chứng bắt tay cho thấy đầu kết nối có thể sử dụng khóa riêng tương ứng. Các bước đó không tự chứng minh rằng chủ thể được phép gọi mọi API, đọc mọi dữ liệu hoặc truy cập mọi môi trường.

| Lớp | Câu hỏi | Ví dụ quyết định |
|---|---|---|
| PKI và trust store | CA nào được chấp nhận? | Chỉ tin CA phát hành danh tính workload sản xuất |
| Xác minh TLS | Đầu kết nối có chứng chỉ hợp lệ và đúng danh tính không? | Chấp nhận `service-a` thuộc namespace sản xuất |
| Ánh xạ danh tính | Chứng chỉ tương ứng với principal nào? | Ánh xạ URI định danh thành `payments-api` |
| Authorization | Principal được làm gì? | Chỉ cho phép gọi API đọc trạng thái thanh toán |
| Quản trị vòng đời | Ai được cấp, gia hạn, thu hồi và thay đổi trust? | Chủ sở hữu dịch vụ và nhóm PKI phê duyệt theo phạm vi |

Một triển khai an toàn phải giữ các quyết định này tách bạch và có thể kiểm tra. Nếu một CA được tin cậy phát hành chứng chỉ cho nhiều loại chủ thể, relying party vẫn cần giới hạn danh tính được chấp nhận và quyền của từng principal.

## Xác định ranh giới tin cậy trước khi cấu hình mTLS

Ranh giới tin cậy mô tả nơi hệ thống chấp nhận một danh tính hoặc bằng chứng do một miền quản trị khác cung cấp. Ranh giới có thể nằm giữa:

- Môi trường phát triển, kiểm thử, staging và sản xuất.
- Các đơn vị, nhóm sản phẩm hoặc tenant trong cùng tổ chức.
- Hai tổ chức độc lập, chẳng hạn doanh nghiệp và đối tác.
- Các dịch vụ có mức độ nhạy cảm hoặc quyền hạn khác nhau.
- Hệ thống nội bộ và dịch vụ do nhà cung cấp vận hành.
- Tầng proxy/gateway và dịch vụ phía sau.

Không nên xác định ranh giới chỉ dựa trên địa chỉ mạng hoặc vị trí triển khai. Một workload ở mạng nội bộ vẫn có thể bị xâm phạm; một dịch vụ bên ngoài có thể được tin cậy cho một giao dịch cụ thể nếu danh tính, mục đích và quyền được giới hạn. mTLS giúp xác thực đầu kết nối nhưng không thay thế phân đoạn mạng, bảo vệ endpoint, giám sát hay kiểm soát quyền.

### Môi trường phát triển, kiểm thử và sản xuất

Mỗi môi trường thường có dữ liệu, quyền và mức độ quan trọng khác nhau. Nếu cùng một CA hoặc trust bundle được dùng rộng rãi cho cả môi trường phát triển và sản xuất, chứng chỉ được cấp cho workload thử nghiệm có thể được chấp nhận ngoài dự kiến tại dịch vụ sản xuất, đặc biệt nếu quy tắc ánh xạ danh tính không kiểm tra namespace môi trường.

Một mô hình tách biệt có thể dùng:

| Thành phần | Môi trường phát triển/kiểm thử | Môi trường sản xuất |
|---|---|---|
| CA phát hành | CA riêng hoặc CA trung gian giới hạn cho môi trường phi sản xuất | CA riêng hoặc CA trung gian được kiểm soát chặt cho sản xuất |
| Trust store | Chỉ chứa CA cần cho dịch vụ phi sản xuất | Chỉ chứa CA được phép xác thực danh tính sản xuất và phụ thuộc đã phê duyệt |
| Namespace danh tính | Có thành phần nhận diện rõ môi trường thử nghiệm | Namespace riêng, không trùng với định danh phi sản xuất |
| Quyền cấp chứng chỉ | Phù hợp với dữ liệu và quyền thử nghiệm | Phê duyệt chặt, giới hạn owner và phạm vi phát hành |
| Quyền dịch vụ | Không có quyền truy cập dữ liệu sản xuất | Chỉ cấp quyền cần thiết cho nghiệp vụ sản xuất |
| Quy trình thu hồi | Có thể độc lập với quy trình sản xuất | Có giám sát, escalation và phối hợp vận hành riêng |

Tách CA là một cách giảm phạm vi ảnh hưởng, nhưng không phải lựa chọn duy nhất. Nếu dùng chung CA gốc với các CA trung gian riêng, cần giới hạn quyền của từng CA trung gian, kiểm tra đường dẫn và bảo đảm trust store chỉ chấp nhận đúng miền phát hành. Dù dùng mô hình nào, danh tính của môi trường phải được thể hiện rõ trong chứng chỉ hoặc được ánh xạ từ nguồn đáng tin cậy.

Không nên cho phép chứng chỉ phi sản xuất truy cập sản xuất chỉ vì chữ ký CA hợp lệ. Dịch vụ sản xuất cần kiểm tra namespace, loại chứng chỉ, issuer được chấp nhận và chính sách authorization riêng.

## Ranh giới tin cậy giữa các tổ chức

Trong kết nối doanh nghiệp với đối tác, mỗi tổ chức có thể sở hữu PKI, quy trình cấp phát và chính sách bảo mật riêng. mTLS tạo một cơ chế xác thực hai chiều ở tầng kết nối, nhưng hai bên phải thống nhất rõ phạm vi chứng chỉ được chấp nhận và cách ánh xạ danh tính sang quyền nghiệp vụ.

Trước khi thiết lập trust, hai bên cần xác định:

- Danh tính nào của mỗi bên sẽ xuất hiện trong chứng chỉ và dạng SAN được sử dụng.
- CA nào được phép phát hành chứng chỉ cho kết nối đối tác.
- Trust anchor được trao đổi và xác minh qua kênh quản trị nào.
- Chứng chỉ được dùng cho máy chủ, máy khách hay cả hai vai trò; EKU có phù hợp không.
- Dịch vụ, endpoint, môi trường và loại giao dịch nào nằm trong phạm vi kết nối.
- Ai chịu trách nhiệm cấp mới, gia hạn, thu hồi và thông báo sự cố.
- Thời gian phản hồi khi chứng chỉ hết hạn, bị thu hồi hoặc khóa riêng bị nghi lộ.
- Cách xử lý khi quan hệ đối tác chấm dứt hoặc thay đổi phạm vi.

Việc tin CA của đối tác không đồng nghĩa tin mọi chứng chỉ do CA đó phát hành cho mọi mục đích. Nếu một CA phát hành chứng chỉ cho nhiều hệ thống, relying party nên giới hạn danh tính theo SAN, EKU, issuer, policy OID hoặc các ràng buộc khác phù hợp với profile đã thống nhất.

### Tin cậy trực tiếp và liên kết qua CA trung gian

Hai tổ chức có thể triển khai trust theo nhiều mô hình:

| Mô hình | Cách hoạt động | Điểm cần quản trị |
|---|---|---|
| Trust anchor riêng cho đối tác | Mỗi bên cài CA gốc hoặc CA phát hành cụ thể của đối tác vào trust store có phạm vi giới hạn | Phân phối trust anchor, xoay vòng, thu hồi và loại bỏ khi kết thúc hợp tác |
| CA trung gian chuyên biệt | Một CA cấp trên ký CA trung gian dành riêng cho một đối tác hoặc loại dịch vụ | Ràng buộc namespace, mục đích và giới hạn phát hành của CA trung gian |
| Liên kết qua PKI chung | Hai bên dựa vào một miền CA hoặc trust framework đã được quản trị chung | Phạm vi thành viên, chính sách phát hành, kiểm toán và xử lý khi một thành viên bị xâm phạm |
| Gateway xác thực thay dịch vụ | Gateway kết thúc mTLS với đối tác rồi chuyển danh tính đã xác minh vào miền nội bộ | Bảo vệ kênh gateway-backend, loại bỏ header giả và giới hạn quyền đại diện của gateway |

Trust anchor phải được xác minh qua kênh quản trị đáng tin cậy. Không nên lấy một chứng chỉ gốc từ chính kết nối chưa xác thực rồi tự động thêm vào trust store. Thay đổi trust store là thay đổi ranh giới bảo mật, cần phê duyệt, ghi nhận và có kế hoạch rollback.

## Ranh giới giữa các dịch vụ nội bộ

Trong kiến trúc nhiều dịch vụ, mTLS có thể xác thực workload gọi dịch vụ đích. Mỗi dịch vụ nên có danh tính riêng hoặc danh tính nhóm có phạm vi rõ ràng. Nếu nhiều dịch vụ dùng chung một chứng chỉ hoặc khóa riêng, việc xâm phạm một thành phần có thể cho phép giả mạo các thành phần khác.

Ví dụ, dịch vụ `orders` gọi `payments`. Dịch vụ đích cần xác minh danh tính workload `orders` và chỉ cấp quyền gọi các thao tác được phê duyệt. Việc xác thực thành công không nên tự động cấp quyền quản trị hoặc quyền truy cập mọi dữ liệu thanh toán.

```mermaid
flowchart LR
    O[Workload orders\nDanh tính orders] -->|mTLS| P[payments API]
    I[Workload inventory\nDanh tính inventory] -->|mTLS| P
    P --> A{Authorization}
    A -->|orders: create payment intent| X[Cho phép hành động được cấp]
    A -->|inventory: read limited status| Y[Cho phép phạm vi đọc giới hạn]
    A -->|Danh tính hoặc quyền không phù hợp| Z[Từ chối]
```

Một chính sách có thể ánh xạ principal theo định danh chính xác và cấp quyền theo cặp nguồn-đích, ví dụ `orders` được gọi `payments.createIntent`, còn `inventory` chỉ được gọi `payments.readStatus`. Không nên dùng điều kiện rộng như “mọi chứng chỉ do CA nội bộ phát hành đều được gọi mọi dịch vụ”.

### Danh tính workload và phạm vi namespace

Danh tính workload có thể được biểu diễn bằng URI SAN, DNS SAN hoặc một dạng định danh đã thống nhất. Dạng định danh cần có namespace rõ ràng để tránh trùng giữa tổ chức, môi trường, tenant và dịch vụ. Ví dụ khái niệm:

```text
spiffe://example.org/prod/payments/api
spiffe://example.org/staging/payments/api
spiffe://partner.example/prod/billing/client
```

Các URI trên chỉ minh họa cách phân biệt tổ chức, môi trường và dịch vụ; tổ chức có thể dùng quy ước khác. Điều quan trọng là verifier so khớp chính xác định danh được mong đợi và không chỉ kiểm tra một phần chuỗi hoặc tên hiển thị.

Nếu dùng Name Constraints hoặc chính sách CA để giới hạn namespace, cần xác minh bộ kiểm tra đường dẫn thực thi đúng các ràng buộc. Nếu namespace được thể hiện trong SAN nhưng không có giới hạn CA, authorization vẫn phải kiểm tra namespace theo chính sách ứng dụng. Việc một URI hợp lệ về cú pháp không chứng minh nó được phép đại diện cho dịch vụ.

## Trust store và nguyên tắc tin cậy tối thiểu

Trust store xác định những trust anchor mà một verifier có thể dùng để xây dựng đường dẫn chứng chỉ. Một trust store dùng chung cho quá nhiều dịch vụ, tổ chức và môi trường có thể làm mở rộng phạm vi chấp nhận ngoài dự kiến.

Nguyên tắc quản trị nên gồm:

- Chỉ thêm CA cần thiết cho vai trò và phạm vi kết nối cụ thể.
- Ưu tiên CA hoặc CA trung gian chuyên biệt thay vì tin toàn bộ một PKI rộng nếu không cần thiết.
- Tách trust bundle giữa môi trường và miền quản trị có mức rủi ro khác nhau.
- Ràng buộc loại chứng chỉ và mục đích sử dụng bằng EKU, Key Usage và profile phát hành.
- Kiểm tra SAN hoặc định danh principal chính xác; không chỉ dựa vào issuer hoặc CN.
- Quản lý thời hạn, thu hồi và xoay vòng trust anchor có kế hoạch.
- Theo dõi thay đổi trust store như một thay đổi bảo mật cần phê duyệt.

Một CA có thể phát hành chứng chỉ hợp lệ về mặt PKI nhưng không được phép đại diện cho mọi dịch vụ. Trust anchor rộng làm tăng blast radius khi khóa CA hoặc quy trình cấp phát bị xâm phạm. Giới hạn trust theo dịch vụ, môi trường và tổ chức giúp giảm số danh tính có thể được chấp nhận.

### Xác minh chuỗi và chính sách chứng chỉ

Verifier mTLS cần kiểm tra chuỗi chứng chỉ đến trust anchor được chấp nhận, thời hạn, trạng thái thu hồi, Key Usage, EKU và các ràng buộc liên quan. Với chứng chỉ máy khách, EKU cần phù hợp với mục đích client authentication theo profile áp dụng. Với chứng chỉ máy chủ, cần xác minh danh tính đích theo SAN và mục đích server authentication.

Không nên bỏ qua xác minh tên vì kết nối đã được mã hóa. Mã hóa bảo vệ kênh với peer đang kết nối; xác minh tên và danh tính bảo đảm peer đó là đối tượng mà hệ thống mong đợi. Một kẻ tấn công có thể thiết lập TLS mã hóa với client nhưng vẫn là peer sai nếu client chấp nhận chứng chỉ không đúng tên hoặc CA quá rộng.

## Ranh giới khi mTLS kết thúc tại proxy hoặc gateway

Trong nhiều kiến trúc, mTLS từ client kết thúc tại reverse proxy, load balancer hoặc API gateway. Proxy là TLS peer trực tiếp và là bên kiểm tra chứng chỉ của client. Dịch vụ phía sau nhận một kết nối khác từ proxy; nó không tự động biết danh tính đầu cuối ban đầu.

```mermaid
flowchart LR
    C[Đối tác hoặc client] -->|mTLS: client cert được xác minh| G[Gateway / Proxy]
    G -->|Kênh nội bộ được bảo vệ| S[Dịch vụ phía sau]
    G --> M[Ánh xạ danh tính và chính sách]
    M -->|Danh tính đã xác minh, phạm vi giới hạn| S
```

Nếu gateway chuyển danh tính qua header hoặc metadata, cần bảo đảm:

1. Gateway xác minh đầy đủ chứng chỉ, chuỗi, danh tính và trạng thái theo chính sách.
2. Gateway loại bỏ header danh tính cùng tên do client gửi vào trước khi đặt giá trị đã xác minh.
3. Kênh từ gateway đến backend được bảo vệ và backend xác thực gateway.
4. Backend chỉ nhận lưu lượng từ gateway được phê duyệt; không có đường truy cập trực tiếp cho client bỏ qua gateway.
5. Danh tính được chuyển tiếp có nguồn gốc, tính toàn vẹn và phạm vi rõ ràng.
6. Gateway chỉ được đại diện cho danh tính client trong những dịch vụ và hành động đã được cấp quyền.

Nếu backend có thể truy cập trực tiếp hoặc tin header từ bất kỳ nguồn nào, client có thể giả mạo danh tính bằng cách tự đặt header. mTLS giữa gateway và backend xác thực gateway, không tự xác thực lại client ban đầu. Hai danh tính cần được phân biệt trong log và chính sách: peer TLS trực tiếp là gateway; danh tính đầu cuối là client đã được gateway xác minh và chuyển tiếp.

## Phân quyền sau mTLS

Sau khi chứng chỉ được xác minh, hệ thống cần ánh xạ nó thành principal ổn định và áp dụng quyền tối thiểu. Ánh xạ có thể dựa trên SAN đã chuẩn hóa, issuer được chấp nhận, loại workload, tenant hoặc các thuộc tính được cấp phát từ nguồn tin cậy.

Một chính sách authorization nên xét:

- Danh tính gọi (caller) và nguồn cấp danh tính.
- Dịch vụ đích và môi trường đích.
- Hành động được yêu cầu.
- Tài nguyên hoặc tenant mà hành động tác động.
- Mức độ nhạy cảm và điều kiện bổ sung của yêu cầu.
- Trạng thái danh tính, quyền và quan hệ đối tác tại thời điểm truy cập.

Không nên cấp quyền chỉ dựa trên việc chứng chỉ được ký bởi một CA chung. Nếu CA phát hành chứng chỉ cho nhiều nhóm, việc chỉ kiểm tra issuer có thể khiến một workload ít quyền được chấp nhận như workload quyền cao. Nên dùng danh tính chính xác và quy tắc rõ ràng; khi quyền thay đổi, cập nhật chính sách hoặc thu hồi credential theo quy trình.

### Phân tách tenant và chống nhầm lẫn danh tính

Trong hệ thống nhiều tenant, hai khách hàng có thể có tên dịch vụ hoặc Subject giống nhau. Principal cần bao gồm namespace tổ chức/tenant hoặc một định danh toàn cục không nhập nhằng. Không nên gộp hai danh tính chỉ vì cùng CN, hostname ngắn hoặc địa chỉ email.

Nếu một chứng chỉ chứa nhiều SAN, chính sách phải xác định SAN nào được dùng để ánh xạ danh tính và liệu các SAN còn lại có được phép xuất hiện hay không. Nếu không, một chứng chỉ hợp lệ cho một tên có thể bị dùng để đại diện cho một tên khác ngoài ý muốn. Các định danh phải được kiểm tra theo profile phát hành và chính sách của dịch vụ nhận.

## Quản lý vòng đời trust giữa các miền

Ranh giới tin cậy thay đổi theo vòng đời đối tác, dịch vụ và chứng chỉ. Việc onboarding một tổ chức hoặc môi trường mới cần có quy trình phê duyệt; việc offboarding phải loại bỏ quyền tin cậy và danh tính không còn được phép.

| Sự kiện | Việc cần làm |
|---|---|
| Onboarding đối tác | Xác minh tổ chức, trao đổi trust anchor qua kênh đáng tin cậy, thống nhất SAN/profile, EKU, phạm vi dịch vụ và owner hai phía |
| Tạo dịch vụ mới | Cấp danh tính riêng, giới hạn namespace, gắn owner và xác định quyền gọi dịch vụ đích |
| Thêm môi trường | Tạo namespace và trust policy riêng; kiểm thử không thể dùng chứng chỉ môi trường khác |
| Gia hạn hoặc thay chứng chỉ | Xác minh chứng chỉ mới, triển khai theo giai đoạn và theo dõi chứng chỉ cũ đến khi gỡ bỏ |
| Xoay vòng CA hoặc trust anchor | Phân phối và xác minh trust anchor mới, hỗ trợ giai đoạn chuyển tiếp có giới hạn, loại bỏ trust cũ đúng thời điểm |
| Thu hồi do nghi lộ khóa | Cập nhật CRL/OCSP, làm mới cache, xử lý phiên/ticket và thông báo các bên phụ thuộc |
| Thay đổi phạm vi hợp tác | Thu hẹp quyền, namespace và danh tính được chấp nhận; rà soát chứng chỉ hiện hành |
| Offboarding đối tác | Ngừng chấp nhận CA/danh tính đối tác, thu hồi hoặc vô hiệu hóa credential theo chính sách, gỡ trust bundle và kiểm tra đường truy cập còn lại |

Trust anchor cũ không nên được giữ lại vô thời hạn chỉ để tránh gián đoạn. Giai đoạn chồng lấn khi xoay vòng phải có thời điểm bắt đầu, thời điểm kết thúc, chủ sở hữu và tiêu chí xác nhận. Nếu đối tác chấm dứt hợp tác, cần loại bỏ trust ở mọi verifier, gateway và môi trường có liên quan, không chỉ xóa một cấu hình trung tâm.

## Thu hồi và phản ứng khi một miền bị xâm phạm

Nếu một tổ chức đối tác hoặc CA trung gian bị xâm phạm, phạm vi ảnh hưởng có thể bao gồm nhiều chứng chỉ và dịch vụ. Phản ứng cần xác định chứng chỉ, issuer, CA, namespace và các relying party đã chấp nhận danh tính liên quan.

Các bước quản trị có thể gồm:

1. Xác định CA, khóa, chứng chỉ, tổ chức và dịch vụ bị ảnh hưởng.
2. Đánh giá khả năng phát hành chứng chỉ giả hoặc sử dụng khóa riêng trái phép.
3. Phối hợp CA để thu hồi chứng chỉ liên quan và cập nhật trạng thái.
4. Làm mới cache CRL/OCSP và xác minh các gateway/verifier đã áp dụng.
5. Thu hẹp hoặc tạm ngừng trust anchor, namespace hoặc quan hệ đối tác khi cần.
6. Xử lý kết nối dài hạn, session resumption, token và principal đã được cấp trước sự cố.
7. Cấp khóa/chứng chỉ mới sau khi hoàn tất xác minh và triển khai.
8. Thông báo cho các bên liên quan và ghi nhận thời gian phát hiện, thu hồi, phân phối và áp dụng.

Thu hồi chứng chỉ không tự động đóng các kết nối mTLS đã thiết lập hoặc thu hồi token ứng dụng. Nếu rủi ro yêu cầu vô hiệu hóa ngay, hệ thống phải có cơ chế xử lý phiên, ticket và credential ở tầng ứng dụng. Với CA trung gian bị xâm phạm, có thể cần thay đổi trust policy hoặc trust anchor; việc này cần kế hoạch để tránh tiếp tục tin chứng chỉ giả và tránh làm gián đoạn ngoài phạm vi.

## Quan sát, nhật ký và trách nhiệm vận hành

Một hệ thống mTLS nhiều miền cần khả năng truy vết từ danh tính chứng chỉ đến kết nối và hành động. Nhật ký nên ghi nhận những thuộc tính cần thiết:

- Danh tính peer TLS đã được xác minh và issuer/serial hoặc fingerprint cần thiết để tra cứu.
- Dịch vụ, môi trường, tenant và endpoint đích.
- Kết quả xác minh chuỗi, SAN, EKU, trạng thái và chính sách.
- Principal sau ánh xạ và quyết định authorization.
- Danh tính proxy/gateway nếu có kết thúc TLS trung gian.
- Phiên bản trust bundle hoặc chính sách được dùng khi xác minh.
- Thời điểm gia hạn, thu hồi, thay trust anchor và triển khai cấu hình.

Không ghi khóa riêng, bí mật phiên, token hoặc dữ liệu xác thực nhạy cảm vào log. Cần bảo vệ tính toàn vẹn và quyền truy cập của nhật ký vì chúng có thể tiết lộ cấu trúc dịch vụ và quan hệ giữa các tổ chức. Mỗi trust relationship nên có owner ở cả hai phía, kênh liên hệ sự cố, SLA phản hồi và quy trình thay đổi.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Dùng một trust store rộng cho mọi môi trường | Chứng chỉ dev/test có thể được chấp nhận ở production | Tách trust bundle hoặc giới hạn CA/namespace theo môi trường |
| Tin toàn bộ chứng chỉ do CA đối tác phát hành | Đối tác có thể vô tình hoặc cố ý cấp chứng chỉ ngoài phạm vi dịch vụ | Giới hạn issuer, SAN, EKU, policy và principal được phép |
| Chỉ kiểm tra issuer hoặc CN | Chấp nhận sai danh tính hoặc nhầm tenant | Đối chiếu SAN chính xác và namespace tổ chức/môi trường |
| Coi mTLS thành authorization | Peer đã xác thực có thể truy cập quá quyền | Phân quyền riêng theo caller, service, action và resource |
| Dùng chung khóa/chứng chỉ cho nhiều workload | Một workload bị lộ có thể giả mạo các workload khác | Danh tính và khóa riêng theo workload hoặc nhóm có phạm vi rõ |
| Tin header danh tính từ proxy mà không ràng buộc nguồn | Client có thể tự giả mạo danh tính | Gateway xóa header đầu vào, backend xác thực gateway và giới hạn đường truy cập |
| Coi mTLS gateway-backend là xác thực lại client gốc | Nhầm danh tính gateway với danh tính đầu cuối | Ghi nhận và kiểm tra riêng hai lớp danh tính |
| Không có quy trình offboarding | CA hoặc đối tác cũ tiếp tục được tin | Rà soát và gỡ trust ở mọi verifier, gateway và môi trường |
| Xoay vòng CA không có giai đoạn chuyển tiếp rõ | Dịch vụ gián đoạn hoặc trust cũ tồn tại quá lâu | Kế hoạch rollover có thời hạn và tiêu chí xác nhận |
| Chỉ thu hồi chứng chỉ mà bỏ qua phiên/token | Phiên cũ tiếp tục có thể thực hiện hành động | Xử lý kết nối, ticket, token và principal theo chính sách sự cố |
| Không kiểm thử trust âm | Không phát hiện chứng chỉ sai môi trường hoặc sai tổ chức được chấp nhận | Kiểm thử cả chứng chỉ hợp lệ lẫn issuer/namespace/tenant bị cấm |

## Kiểm thử ranh giới tin cậy mTLS

Kiểm thử cần xác minh không chỉ kết nối hợp lệ mà cả những danh tính phải bị từ chối. Các trường hợp quan trọng gồm:

1. **Đúng môi trường:** chứng chỉ production được chấp nhận tại dịch vụ production; chứng chỉ dev/staging bị từ chối.
2. **Sai tổ chức:** chứng chỉ có chuỗi hợp lệ từ CA không được phê duyệt cho quan hệ đối tác bị từ chối.
3. **Sai namespace:** SAN hợp lệ về cú pháp nhưng nằm ngoài namespace dịch vụ hoặc tenant được phép phải bị từ chối.
4. **Sai vai trò:** chứng chỉ có EKU không phù hợp với client authentication hoặc server authentication bị từ chối.
5. **Sai dịch vụ:** chứng chỉ do CA đúng phát hành nhưng định danh không khớp peer mong đợi bị từ chối.
6. **Quyền quá rộng:** peer được xác thực nhưng gọi hành động hoặc tài nguyên ngoài quyền phải nhận từ chối authorization.
7. **Đường proxy:** header danh tính giả từ client bị loại bỏ; backend chỉ tin gateway đã xác thực.
8. **Truy cập vòng qua gateway:** client không thể bỏ qua điểm kiểm soát để gửi danh tính giả trực tiếp đến backend.
9. **Thu hồi:** chứng chỉ bị thu hồi không được chấp nhận sau khi verifier nhận trạng thái mới; cache cũ và độ trễ được đo.
10. **Rollover:** CA/trust anchor mới được triển khai, CA cũ bị loại bỏ đúng hạn và không có khoảng thời gian tin cậy ngoài dự kiến.
11. **Offboarding:** sau khi chấm dứt quan hệ, chứng chỉ và CA của đối tác không còn được chấp nhận ở bất kỳ verifier thuộc phạm vi quản lý.
12. **Cô lập tenant:** chứng chỉ của tenant này không thể truy cập tài nguyên của tenant khác chỉ vì cùng issuer hoặc cùng loại dịch vụ.

Kiểm thử nên chạy trên từng trust store và điểm kết thúc TLS quan trọng, bao gồm các vùng hoặc môi trường có cấu hình riêng. Cần lưu lại chứng chỉ thử nghiệm, đường dẫn chứng thực, chính sách và lý do chấp nhận/từ chối để có thể tái hiện kết quả.

## Tiêu chí review thiết kế và vận hành

Trước khi đưa mTLS vào một quan hệ tin cậy mới, hãy xác nhận:

- Ranh giới giữa tổ chức, môi trường, tenant và dịch vụ được mô tả rõ.
- Mỗi bên biết chính xác CA và namespace nào họ chấp nhận, cho mục đích nào.
- Trust anchor được trao đổi qua kênh quản trị đáng tin cậy và có owner.
- Chứng chỉ có định danh SAN rõ ràng, EKU phù hợp và được xác minh đầy đủ.
- Danh tính được ánh xạ thành principal không nhập nhằng; authorization giới hạn theo hành động và tài nguyên.
- Khóa/chứng chỉ không được dùng chung rộng hơn mức cần thiết.
- TLS termination và chuyển tiếp danh tính qua proxy được bảo vệ, không thể giả mạo hoặc bỏ qua.
- Có quy trình onboarding, gia hạn, thu hồi, rollover, thay đổi phạm vi và offboarding.
- Độ trễ thu hồi, cache và phiên đang hoạt động được tính đến trong mô hình rủi ro.
- Nhật ký cho phép truy vết peer, principal, quyết định và phiên bản chính sách mà không làm lộ bí mật.
- Bộ kiểm thử bao gồm trường hợp sai tổ chức, sai môi trường, sai namespace, sai tenant và vượt quyền.

## Kết luận

mTLS xác thực hai đầu kết nối bằng chứng chỉ và bằng chứng sở hữu khóa, nhưng ranh giới tin cậy còn phụ thuộc vào CA được chấp nhận, namespace danh tính, môi trường, tổ chức, cách ánh xạ principal và authorization. Tách trust store, giới hạn CA trung gian, định danh SAN không nhập nhằng và quyền tối thiểu giúp giảm phạm vi ảnh hưởng. Khi mTLS kết thúc tại proxy, phải bảo vệ đường chuyển tiếp danh tính và phân biệt peer trực tiếp với client ban đầu. Onboarding, rollover, thu hồi và offboarding cần có owner cùng quy trình kiểm thử. Một kết nối mTLS thành công chỉ nên mở ra bước kiểm tra quyền tiếp theo; nó không phải sự cho phép mặc định đối với mọi dịch vụ hoặc tài nguyên.
