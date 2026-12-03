# Xử lý phạm vi dùng chung

Trong quản trị an toàn thông tin, một hệ thống, quy trình hoặc tài sản thường phục vụ nhiều đơn vị cùng lúc. Hạ tầng mạng, nền tảng định danh, dịch vụ lưu trữ, trung tâm dữ liệu, quy trình ứng phó sự cố và nhà cung cấp đám mây có thể nằm ngoài quyền quản lý trực tiếp của một nhóm nhưng vẫn ảnh hưởng đến rủi ro của nhóm đó. Khi nhiều bên cùng sử dụng hoặc cùng chịu trách nhiệm, tổ chức cần xác định rõ phần việc chung, ranh giới của từng bên và cách phối hợp. Đó là cách xử lý phạm vi dùng chung.

Phạm vi dùng chung liên quan trực tiếp đến quản trị rủi ro an toàn thông tin: tổ chức phải nhận diện tài sản và quan hệ phụ thuộc, hiểu tác động khi thành phần chung gặp sự cố, xác định chủ sở hữu và quyền quyết định, rồi lựa chọn biện pháp ứng phó phù hợp. Nếu ranh giới hoặc trách nhiệm không rõ, một kiểm soát quan trọng có thể bị bỏ sót vì mỗi đơn vị nghĩ rằng bên khác đang thực hiện; ngược lại, nhiều bên có thể triển khai trùng lặp mà vẫn không xử lý được điểm yếu cốt lõi.

## Phạm vi dùng chung là gì?

Phạm vi dùng chung là phần tài sản, hoạt động, dịch vụ, dữ liệu, kiểm soát hoặc trách nhiệm được hai hay nhiều đơn vị hay bên liên quan cùng sử dụng, cùng phụ thuộc hoặc cùng quản lý. Phạm vi này có thể xuất hiện trong một tổ chức hoặc giữa tổ chức với nhà cung cấp, khách hàng và đối tác.

Một số ví dụ thường gặp:

- **Hạ tầng và nền tảng:** mạng nội bộ, hệ thống định danh, máy chủ ảo hóa, nền tảng container, dịch vụ sao lưu, hệ thống giám sát và trung tâm dữ liệu phục vụ nhiều sản phẩm.
- **Quy trình chung:** quản lý thay đổi, cấp và thu hồi quyền, ứng phó sự cố, quản lý nhà cung cấp, sao lưu và khôi phục.
- **Dữ liệu và tích hợp:** kho dữ liệu dùng chung, API nội bộ, danh mục khách hàng, luồng dữ liệu giữa các đơn vị hoặc môi trường phân tích tập trung.
- **Dịch vụ bên ngoài:** nền tảng đám mây, dịch vụ xác thực, dịch vụ gửi thư, trung tâm hỗ trợ hoặc đơn vị vận hành thuê ngoài.
- **Kiểm soát dùng chung:** chính sách phân loại dữ liệu, tiêu chuẩn cấu hình, giám sát tập trung, đào tạo nhận thức và kiểm toán nội bộ.

Không nên hiểu phạm vi dùng chung chỉ là danh sách các hệ thống được nhiều người truy cập. Một dịch vụ có thể chỉ do một nhóm vận hành nhưng tạo ra rủi ro cho nhiều đơn vị; một quy trình có thể do nhiều nhóm cùng thực hiện dù các nhóm không dùng chung một ứng dụng. Vì vậy, cần xem xét cả quyền kiểm soát, quan hệ phụ thuộc, luồng dữ liệu và tác động khi dịch vụ không sẵn sàng hoặc bị xâm phạm.

## Phân biệt các loại ranh giới

Khi xác định phạm vi, cần tách bạch một số khái niệm thường bị gộp chung:

- **Phạm vi tổ chức:** các đơn vị, chức năng, địa điểm và hoạt động thuộc trách nhiệm quản trị của tổ chức.
- **Phạm vi hệ thống hoặc dịch vụ:** các thành phần kỹ thuật, dữ liệu, môi trường, quy trình vận hành và giao diện tạo nên một dịch vụ cụ thể.
- **Phạm vi đánh giá:** những đối tượng, địa điểm, thời kỳ và tiêu chí được một đợt đánh giá hoặc kiểm toán xem xét.
- **Phạm vi trách nhiệm:** những hoạt động mà một bên có quyền quyết định, thực hiện, giám sát hoặc phải giải trình.
- **Phạm vi kiểm soát:** các đối tượng và hoạt động mà một biện pháp kiểm soát được thiết kế để bao phủ.

Các phạm vi này có liên quan nhưng không nhất thiết trùng nhau. Chẳng hạn, hệ thống định danh tập trung có thể do bộ phận hạ tầng vận hành, được nhiều sản phẩm sử dụng, nằm trong phạm vi đánh giá của một số dịch vụ và chịu sự giám sát của bộ phận an toàn thông tin. Nếu tài liệu chỉ nêu tên hệ thống mà không mô tả các mối quan hệ này, người đọc sẽ khó biết trách nhiệm nào thuộc từng bên.

Ranh giới cần mô tả cả phần nằm trong phạm vi lẫn các giao diện với phần bên ngoài. Một hệ thống có thể không quản lý thiết bị của nhà cung cấp, nhưng vẫn cần ghi nhận kết nối, dữ liệu trao đổi, quyền truy cập và trách nhiệm xử lý sự cố tại giao diện đó. Việc loại trừ một thành phần khỏi phạm vi quản lý trực tiếp không loại bỏ rủi ro mà thành phần đó gây ra.

## Nguyên tắc xử lý phạm vi dùng chung

**Một là, xác định theo dịch vụ và quan hệ phụ thuộc.** Bắt đầu từ mục tiêu, dịch vụ hoặc quy trình cần bảo vệ, sau đó lần theo tài sản, dữ liệu, nhân sự, nhà cung cấp và kiểm soát hỗ trợ. Cách này giúp phát hiện các thành phần dùng chung nằm ngoài sơ đồ tổ chức.

**Hai là, chỉ rõ chủ sở hữu và người thực hiện.** Mỗi tài sản hoặc kiểm soát quan trọng cần có một đầu mối chịu trách nhiệm cuối cùng. Nhiều nhóm có thể cùng thực hiện, nhưng phải biết ai điều phối, ai phê duyệt và ai giải quyết khi có bất đồng.

**Ba là, mô tả ranh giới và điểm giao tiếp.** Tài liệu cần nêu dữ liệu nào đi qua, quyền nào được trao, dịch vụ nào phụ thuộc, sự kiện nào phải thông báo và bên nào chịu trách nhiệm ở mỗi đoạn.

**Bốn là, đánh giá rủi ro theo cả thành phần chung và từng bên sử dụng.** Một điểm yếu của nền tảng chung có thể ảnh hưởng đồng thời đến nhiều dịch vụ. Đánh giá cần xem xét tác động tổng hợp, mức độ lan truyền và các yêu cầu riêng của từng đơn vị.

**Năm là, duy trì bằng chứng có thể truy xuất.** Quyết định về phạm vi, phân công trách nhiệm, kiểm soát và ngoại lệ phải được ghi lại. Khi đánh giá hoặc kiểm toán, tổ chức cần chỉ ra bằng chứng từ bên vận hành thành phần chung và bằng chứng cho thấy đơn vị sử dụng đã thực hiện phần việc của mình.

## Quy trình xác định và thống nhất phạm vi

Một quy trình thực tế có thể triển khai theo các bước sau:

1. **Chọn đối tượng cần quản trị:** xác định dịch vụ, sản phẩm, quy trình hoặc chương trình đánh giá đang cần làm rõ phạm vi. Nêu mục tiêu, chủ sở hữu nghiệp vụ và kết quả cần bảo vệ.
2. **Lập bản đồ tài sản và phụ thuộc:** liệt kê ứng dụng, hạ tầng, dữ liệu, luồng tích hợp, địa điểm, nhân sự, nhà cung cấp và quy trình hỗ trợ. Ghi nhận thành phần nào được dùng chung và các dịch vụ phụ thuộc vào nó.
3. **Xác định ranh giới và giao diện:** mô tả thành phần thuộc phạm vi, thành phần do bên khác quản lý, dữ liệu hoặc quyền đi qua ranh giới, cùng các điểm bàn giao vận hành.
4. **Phân loại trách nhiệm:** xác định bên chịu trách nhiệm cuối cùng, bên thực hiện, bên phê duyệt, bên tư vấn và bên cần được thông báo cho từng hoạt động hoặc kiểm soát.
5. **Đánh giá rủi ro và yêu cầu:** xem xét tác động khi thành phần chung bị mất tính bí mật, toàn vẹn hoặc sẵn sàng; đánh giá khả năng ảnh hưởng lan sang nhiều đơn vị; ghi nhận yêu cầu riêng của từng bên.
6. **Thống nhất biện pháp và thỏa thuận vận hành:** xác định kiểm soát chung, kiểm soát riêng, thời gian phản hồi, cơ chế báo cáo, quản lý thay đổi, xử lý sự cố và cách cung cấp bằng chứng.
7. **Phê duyệt và duy trì:** người có thẩm quyền xác nhận phạm vi, giả định, phụ thuộc và ngoại lệ. Đặt lịch rà soát cũng như điều kiện phải cập nhật khi hệ thống, nhà cung cấp hoặc trách nhiệm thay đổi.

```mermaid
flowchart TD
    A[Chọn dịch vụ hoặc quy trình] --> B[Kiểm kê tài sản và phụ thuộc]
    B --> C[Xác định ranh giới và giao diện]
    C --> D[Phân công trách nhiệm]
    D --> E[Đánh giá rủi ro chung và riêng]
    E --> F[Thống nhất kiểm soát và thỏa thuận vận hành]
    F --> G[Phê duyệt phạm vi và lưu bằng chứng]
    G --> H[Rà soát khi có thay đổi]
    H --> B
```

## Phân bổ trách nhiệm giữa các bên

Khi nhiều đơn vị tham gia, trách nhiệm nên được mô tả ở mức hoạt động cụ thể thay vì chỉ ghi “phối hợp”. Ma trận RACI là một cách đơn giản để làm rõ vai trò: Responsible là bên trực tiếp thực hiện; Accountable là bên chịu trách nhiệm cuối cùng; Consulted là bên cần được tham vấn; Informed là bên cần được thông báo. Với mỗi hoạt động, nên có một đầu mối Accountable rõ ràng; có thể có nhiều bên Responsible khi công việc cần phối hợp.

| Hoạt động | Đơn vị sở hữu dịch vụ | Đơn vị vận hành nền tảng chung | An toàn thông tin | Nhà cung cấp |
|---|---|---|---|---|
| Xác định yêu cầu nghiệp vụ và mức độ quan trọng | A/R | C | C | I |
| Vận hành hạ tầng dùng chung | C | A/R | C | R hoặc C theo hợp đồng |
| Xác định yêu cầu kiểm soát an toàn | A | R/C | R/C | C |
| Cấp quyền cho người dùng của dịch vụ | A/R | R với nền tảng định danh | C | I |
| Giám sát và xử lý sự cố trong phạm vi dịch vụ | A/R | C | C/điều phối | R theo phạm vi hợp đồng |
| Giám sát và xử lý sự cố tại nền tảng chung | C | A/R | C/điều phối | R theo phạm vi hợp đồng |
| Chấp nhận rủi ro còn lại của dịch vụ | A | C | C | I hoặc C theo thỏa thuận |

Bảng trên chỉ là ví dụ minh họa. Tổ chức cần điều chỉnh theo cơ cấu, hợp đồng và quyền hạn thực tế. Đặc biệt, nhà cung cấp có thể chịu trách nhiệm thực hiện một số tác vụ kỹ thuật, nhưng tổ chức sử dụng dịch vụ vẫn cần xác định người chịu trách nhiệm đối với quyết định rủi ro và nghĩa vụ của chính mình.

Với dịch vụ nội bộ dùng chung, có thể lập thỏa thuận mức dịch vụ hoặc thỏa thuận vận hành (SLA/OLA). Tài liệu nên nêu rõ phạm vi dịch vụ, thời gian hỗ trợ, mức sẵn sàng mục tiêu, đầu mối liên hệ, thời hạn thông báo sự cố, cách yêu cầu thay đổi, lịch bảo trì, trách nhiệm sao lưu và khôi phục, cách xử lý phát hiện bảo mật và loại bằng chứng được cung cấp. Các chỉ tiêu cần đo được và phù hợp với mức độ quan trọng của dịch vụ.

## Quản lý kiểm soát dùng chung

Kiểm soát dùng chung là biện pháp được thiết kế hoặc vận hành tập trung để hỗ trợ nhiều hệ thống hay đơn vị. Ví dụ gồm xác thực đa yếu tố, quản lý cấu hình chuẩn, giám sát tập trung, đào tạo nhận thức, quy trình ứng phó sự cố và quản lý nhà cung cấp.

Khi sử dụng một kiểm soát chung, cần trả lời các câu hỏi:

- Kiểm soát bao phủ những đơn vị, hệ thống, môi trường và loại dữ liệu nào?
- Ai thiết kế, vận hành, phê duyệt thay đổi và theo dõi hiệu lực?
- Có điều kiện tiên quyết nào mà đơn vị sử dụng phải tự thực hiện không?
- Bằng chứng nào được tạo ra, ai có thể truy cập và chu kỳ cung cấp là bao lâu?
- Nếu kiểm soát chung không hoạt động, ai đánh giá tác động, thông báo và triển khai biện pháp thay thế?

Ví dụ, bộ phận hạ tầng có thể cung cấp dịch vụ sao lưu tập trung. Bộ phận này chịu trách nhiệm vận hành nền tảng, theo dõi tác vụ sao lưu và kiểm tra khả năng khôi phục ở cấp nền tảng. Tuy nhiên, chủ sở hữu từng ứng dụng vẫn cần xác định dữ liệu nào phải sao lưu, tần suất phù hợp, thời gian khôi phục mục tiêu, yêu cầu lưu giữ và xác nhận dữ liệu sau khôi phục có dùng được hay không. Một báo cáo sao lưu thành công của nền tảng không tự chứng minh ứng dụng đã đáp ứng mọi mục tiêu khôi phục.

Do đó, tổ chức cần phân biệt kiểm soát do bên cung cấp thực hiện với trách nhiệm bổ sung của bên sử dụng. Trong dịch vụ đám mây, nhà cung cấp có thể bảo vệ trung tâm dữ liệu và lớp hạ tầng, trong khi khách hàng vẫn phải cấu hình quyền truy cập, bảo vệ dữ liệu, quản lý khóa hoặc giám sát hoạt động tùy mô hình dịch vụ. Phân chia cụ thể phải dựa trên kiến trúc và hợp đồng thực tế, không nên suy ra chỉ từ tên dịch vụ.

## Đánh giá rủi ro lan truyền từ thành phần chung

Thành phần dùng chung có thể trở thành điểm tập trung rủi ro. Một lỗi cấu hình, tài khoản quản trị bị chiếm quyền hoặc gián đoạn nền tảng có thể ảnh hưởng đến nhiều dịch vụ cùng lúc. Khi đánh giá, cần xem xét:

- **Phạm vi ảnh hưởng:** có bao nhiêu đơn vị, hệ thống, khách hàng hoặc quy trình phụ thuộc?
- **Mức độ tập trung:** thành phần có phải điểm lỗi đơn (single point of failure) hay có phương án dự phòng độc lập?
- **Khả năng lan truyền:** quyền quản trị, kết nối mạng hoặc luồng dữ liệu có thể khiến sự cố ở một vùng ảnh hưởng vùng khác không?
- **Tác động khác nhau:** cùng một sự cố có thể gây hậu quả khác nhau với từng dịch vụ do mức độ quan trọng và nghĩa vụ khác nhau.
- **Khả năng phát hiện và khôi phục:** ai phát hiện, ai điều phối, ai quyết định ưu tiên khôi phục và bằng chứng nào xác nhận dịch vụ đã phục hồi?

Rủi ro của thành phần chung cần được liên kết với hồ sơ rủi ro của từng dịch vụ phụ thuộc. Không nên cộng hoặc nhân điểm rủi ro một cách máy móc; cần mô tả kịch bản chung, tác động tổng thể và phần tác động riêng của mỗi đơn vị. Nếu biện pháp ứng phó yêu cầu chấp nhận rủi ro, quyết định phải được đưa ra bởi người có thẩm quyền đối với rủi ro tương ứng. Một đơn vị sử dụng không thể tự chấp nhận rủi ro thay cho đơn vị sở hữu nền tảng, và chủ nền tảng cũng không thể tự quyết định thay cho mọi chủ dịch vụ.

## Bằng chứng và hồ sơ cần duy trì

Để phạm vi dùng chung có thể được kiểm tra, tổ chức nên duy trì một bộ hồ sơ nhất quán. Tùy quy mô, hồ sơ có thể nằm trong danh mục tài sản, hồ sơ kiến trúc, sổ đăng ký rủi ro, ma trận kiểm soát hoặc hệ thống quản lý dịch vụ. Những thông tin cốt lõi gồm:

| Hồ sơ | Nội dung cần thể hiện |
|---|---|
| Mô tả phạm vi | Mục tiêu, dịch vụ, đơn vị tham gia, ranh giới, giả định và phần loại trừ có lý do |
| Bản đồ phụ thuộc | Tài sản, dữ liệu, giao diện, nhà cung cấp và các dịch vụ chịu ảnh hưởng |
| Ma trận trách nhiệm | Chủ sở hữu, người thực hiện, người phê duyệt, bên tham vấn và bên nhận thông tin |
| Danh mục kiểm soát chung | Mục tiêu kiểm soát, phạm vi bao phủ, bên vận hành, điều kiện sử dụng và bằng chứng |
| Thỏa thuận vận hành | Mức dịch vụ, đầu mối, thời hạn phản hồi, thông báo sự cố, thay đổi và khôi phục |
| Hồ sơ rủi ro | Kịch bản, tác động chung và riêng, biện pháp xử lý, rủi ro còn lại và người phê duyệt |
| Hồ sơ rà soát | Ngày rà soát, thay đổi, phát hiện, quyết định và hành động tiếp theo |

Bằng chứng từ bên vận hành cần đủ để bên sử dụng xác minh phần kiểm soát liên quan đến dịch vụ của mình. Có thể sử dụng báo cáo kiểm soát, kết quả kiểm thử, nhật ký vận hành, hồ sơ thay đổi, báo cáo sự cố hoặc xác nhận khôi phục. Nếu bằng chứng chứa thông tin nhạy cảm của nhiều bên, cần thỏa thuận cách chia sẻ, che dữ liệu và giới hạn người truy cập mà vẫn giữ được khả năng xác minh.

## Xử lý bất đồng, khoảng trống và thay đổi

Trong thực tế, các bên có thể bất đồng về ranh giới hoặc cho rằng một hoạt động thuộc trách nhiệm của bên kia. Cần có cơ chế giải quyết theo thứ tự: ghi rõ vấn đề và tác động; đối chiếu kiến trúc, hợp đồng, chính sách và thỏa thuận vận hành; xác định người có quyền quyết định; thống nhất biện pháp tạm thời để kiểm soát rủi ro; sau đó cập nhật hồ sơ và thời hạn xử lý. Trong thời gian chưa giải quyết xong, không nên để khoảng trống trách nhiệm khiến kiểm soát quan trọng bị dừng.

Khi không bên nào nhận trách nhiệm cho một kiểm soát, chủ sở hữu governance cần chỉ định đầu mối xử lý hoặc đưa vấn đề lên cấp có thẩm quyền. Nếu các bên cùng thực hiện nhưng không có người chịu trách nhiệm cuối cùng, phải điều chỉnh ma trận trách nhiệm. Nếu một bên không cung cấp được bằng chứng, cần xác định đó là thiếu sót về vận hành, quyền truy cập bằng chứng hay điều khoản hợp đồng chưa đầy đủ.

Phạm vi dùng chung cần được rà soát khi có thay đổi về kiến trúc, tích hợp, dữ liệu, nhà cung cấp, mô hình vận hành, cơ cấu tổ chức, mức độ quan trọng của dịch vụ hoặc nghĩa vụ áp dụng. Việc thêm một đơn vị sử dụng nền tảng có thể làm thay đổi tải, mức ảnh hưởng, yêu cầu phân tách dữ liệu và quyền truy cập. Thay đổi cần được đánh giá trước khi triển khai hoặc theo quy trình khẩn cấp đã phê duyệt; sau đó cập nhật bản đồ phụ thuộc, phân công, đánh giá rủi ro và bằng chứng.

## Ví dụ: nền tảng định danh dùng chung

Một tổ chức có ba đơn vị nghiệp vụ cùng sử dụng nền tảng định danh tập trung. Nhóm hạ tầng vận hành máy chủ và dịch vụ xác thực; từng đơn vị quản lý danh sách nhân sự, vai trò nghiệp vụ và yêu cầu truy cập ứng dụng; bộ phận an toàn thông tin thiết lập tiêu chuẩn xác thực, theo dõi cảnh báo và phối hợp xử lý sự cố.

Nếu chỉ ghi “hệ thống định danh thuộc bộ phận hạ tầng”, phạm vi vẫn chưa đầy đủ. Cần làm rõ:

1. Nhóm hạ tầng chịu trách nhiệm tính sẵn sàng, cấu hình nền tảng, bản vá, sao lưu và nhật ký ở lớp dịch vụ.
2. Mỗi đơn vị nghiệp vụ chịu trách nhiệm phê duyệt quyền phù hợp với công việc, thông báo thay đổi nhân sự và xác nhận rà soát quyền của ứng dụng mình.
3. Bộ phận an toàn thông tin xác định yêu cầu xác thực, theo dõi chỉ báo bất thường, đánh giá rủi ro và điều phối phản ứng khi sự cố ảnh hưởng nhiều đơn vị.
4. Các bên thống nhất đầu mối trực, cách phân loại sự cố, thời hạn thông báo, thứ tự khôi phục và cách lưu bằng chứng.

Khi tài khoản quản trị nền tảng bị nghi ngờ xâm phạm, sự cố có thể ảnh hưởng đến cả ba đơn vị. Nhóm hạ tầng phải bảo vệ và điều tra nền tảng; an toàn thông tin điều phối đánh giá mức độ lan truyền; từng đơn vị xác định ứng dụng, dữ liệu và người dùng bị ảnh hưởng, đồng thời thực hiện biện pháp bảo vệ thuộc quyền quản lý của mình. Quy trình này chỉ vận hành hiệu quả khi ranh giới và trách nhiệm đã được thống nhất trước sự cố.

## Sai lầm thường gặp

- **Chỉ dựa vào sơ đồ tổ chức:** sơ đồ không thể hiện đầy đủ quan hệ phụ thuộc kỹ thuật, luồng dữ liệu và trách nhiệm tại giao diện.
- **Ghi “dùng chung” nhưng không phân công:** thuật ngữ chung chung không chỉ ra ai vận hành, ai phê duyệt và ai cung cấp bằng chứng.
- **Giả định nhà cung cấp chịu mọi trách nhiệm:** hợp đồng và mô hình dịch vụ mới xác định phần việc thực tế; khách hàng vẫn có nghĩa vụ và kiểm soát riêng.
- **Đánh giá rủi ro riêng lẻ:** bỏ qua sự cố tại thành phần chung có thể đồng thời ảnh hưởng nhiều dịch vụ.
- **Loại trừ thành phần mà không đánh giá giao diện:** rủi ro vẫn có thể đi qua kết nối, dữ liệu hoặc quyền truy cập ở ranh giới.
- **Dùng một báo cáo chung cho mọi mục đích:** bằng chứng cần gắn với phạm vi, kỳ đánh giá và kiểm soát cụ thể.
- **Không cập nhật sau thay đổi:** phạm vi và phân công cũ có thể không còn phản ánh kiến trúc hay quan hệ sử dụng hiện tại.

## Tự kiểm tra phạm vi dùng chung

Trước khi phê duyệt một phạm vi dùng chung, hãy xác nhận rằng mục tiêu và dịch vụ cần bảo vệ đã rõ; tài sản, dữ liệu, luồng tích hợp và bên phụ thuộc đã được nhận diện; ranh giới cùng giao diện đã được mô tả; mỗi hoạt động và kiểm soát quan trọng có chủ sở hữu, người thực hiện và người phê duyệt; rủi ro chung lẫn tác động riêng đã được đánh giá; các bên đã thống nhất cơ chế vận hành, thông báo sự cố và cung cấp bằng chứng; và có điều kiện rà soát khi phát sinh thay đổi. Nếu còn câu hỏi chưa có người chịu trách nhiệm trả lời, phạm vi chưa đủ rõ để làm cơ sở cho quyết định governance.
