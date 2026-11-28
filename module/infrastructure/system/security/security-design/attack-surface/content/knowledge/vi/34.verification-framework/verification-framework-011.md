# NIST attack surface definition

## Bối cảnh

Attack surface (bề mặt tấn công) là khái niệm dùng để xác định nơi một đối thủ có thể tương tác với hệ thống và tạo ra tác động không mong muốn. Nếu tổ chức chỉ kiểm kê máy chủ Internet-facing, họ có thể bỏ qua API nội bộ, danh tính dịch vụ, đường đi ngang, quy trình triển khai, nhà cung cấp hoặc con người có quyền truy cập. Những điểm này vẫn có thể mở đường tới tài sản quan trọng.

NIST CSRC Glossary tổng hợp định nghĩa attack surface từ nhiều ấn phẩm. Một cách diễn đạt cốt lõi là: “the set of points on the boundary of a system ... where an attacker can try to enter, cause an effect on, or extract data”. NIST SP 800-53 Rev. 5 và NIST SP 800-160 Vol. 2 Rev. 1 đặt định nghĩa này trong bối cảnh hệ thống, thành phần hệ thống và môi trường. Vì vậy, khi áp dụng, cần xác định rõ hệ thống đang được xem xét và ranh giới của nó.

NIST SP 800-160 Vol. 2 Rev. 1 mở rộng cách nhìn trong nguyên tắc thiết kế “Reduce Attack Surfaces”: xem xét bề mặt tấn công của tổ chức, bao gồm cả môi trường phát triển, vận hành, bảo trì, chuỗi cung ứng, con người và quy trình. Tài liệu cũng phân biệt việc giảm phạm vi điểm có thể bị tấn công, giảm mức độ phơi lộ và giảm thời gian phơi lộ. Đây là nền tảng để xây dựng một quy trình kiểm kê, đánh giá và giảm bề mặt tấn công liên tục.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Trình bày định nghĩa attack surface theo NIST và giải thích ý nghĩa của “boundary” và “points”.
- Xác định phạm vi hệ thống, thành phần và môi trường cần đưa vào đánh giá.
- Phân biệt bề mặt tấn công, vector tấn công và đường tấn công.
- Nhận diện điểm phơi lộ bên ngoài, bên trong, trong quy trình phát triển và chuỗi cung ứng.
- Áp dụng các chiến lược giảm phạm vi, mức phơi lộ và thời gian phơi lộ.
- Tổ chức attack surface review theo vòng đời và lưu bằng chứng có thể kiểm tra.

## 1. Định nghĩa NIST và cách hiểu

Theo NIST, attack surface là tập hợp các điểm trên ranh giới của một hệ thống, thành phần hệ thống hoặc môi trường, nơi kẻ tấn công có thể tìm cách xâm nhập, gây tác động hoặc lấy dữ liệu. Có ba ý quan trọng trong định nghĩa này:

**Điểm (points):** các vị trí mà một chủ thể có thể tương tác với hệ thống. Chúng có thể là cổng mạng, API, giao diện quản trị, luồng dữ liệu, đầu vào tệp, endpoint xác thực, tài khoản dịch vụ, thiết bị vật lý, công cụ triển khai hoặc quy trình hỗ trợ.

**Ranh giới (boundary):** ranh giới không chỉ là firewall hoặc mạng Internet. Nó có thể là ranh giới logic giữa hai dịch vụ, ranh giới tin cậy giữa người dùng và ứng dụng, ranh giới giữa cloud tenant và nhà cung cấp, hoặc ranh giới giữa môi trường phát triển và sản xuất. Ranh giới có thể được xác định bằng kiến trúc, quyền truy cập, luồng dữ liệu, trách nhiệm vận hành và quan hệ tin cậy.

**Khả năng gây tác động:** đối thủ có thể tìm cách đi vào hệ thống, làm thay đổi hành vi hoặc trạng thái của nó, hoặc trích xuất dữ liệu. Vì vậy, một điểm tương tác vẫn thuộc bề mặt tấn công ngay cả khi chưa có lỗ hổng đã biết. Lỗ hổng là một điểm yếu có thể bị khai thác; bề mặt tấn công mô tả các điểm và điều kiện mà qua đó đối thủ có thể tìm cách tạo ra tác động.

Định nghĩa này không đồng nghĩa mọi điểm đều có cùng mức rủi ro. Một endpoint công khai có MFA, giới hạn quyền và giám sát tốt khác với một endpoint quản trị không xác thực. Mục tiêu của kiểm kê là nhìn thấy các điểm và điều kiện trước; bước đánh giá rủi ro sẽ xác định điểm nào cần ưu tiên giảm thiểu.

## 2. Phạm vi của “system”, “system element” và “environment”

Trước khi lập danh sách, cần xác định hệ thống đang được đánh giá. Một ứng dụng có thể là hệ thống quan tâm ở cấp sản phẩm, nhưng ở cấp doanh nghiệp nó chỉ là một thành phần trong nền tảng gồm danh tính, mạng, lưu trữ, CI/CD và dịch vụ của nhà cung cấp.

| Phạm vi | Ví dụ | Câu hỏi cần đặt ra |
|---|---|---|
| Hệ thống (system) | Nền tảng quản lý khách hàng | Người dùng, dịch vụ và hệ thống nào tương tác với nền tảng? |
| Thành phần (system element) | API gateway, database, workload, thiết bị mạng | Thành phần có giao diện, quyền hoặc dữ liệu nào? |
| Môi trường (environment) | Cloud account, mạng doanh nghiệp, pipeline triển khai | Điều kiện môi trường nào có thể làm thay đổi mức phơi lộ? |
| Tổ chức | Nhân sự, đối tác, quy trình vận hành, chuỗi cung ứng | Đối thủ có thể tác động qua người, quy trình hoặc nhà cung cấp nào? |

NIST SP 800-160 Vol. 2 Rev. 1 nhấn mạnh rằng bề mặt tấn công có thể bao gồm cả các phơi lộ nội bộ mà đối thủ tiếp cận được sau khi di chuyển ngang. Phân tích cũng có thể bao gồm môi trường phát triển, vận hành và bảo trì; các dịch vụ phụ thuộc; người dùng; và chuỗi cung ứng. Do đó, chỉ quét địa chỉ IP công khai sẽ không tạo ra bức tranh đầy đủ.

Phạm vi cần được ghi rõ trong tài liệu: hệ thống nào được đưa vào, ranh giới tin cậy ở đâu, môi trường nào được xét, phụ thuộc nào nằm ngoài quyền kiểm soát trực tiếp và giả định nào đang được sử dụng. Nếu không thể đánh giá một phụ thuộc, ghi nhận khoảng trống và chủ sở hữu cần xác minh.

## 3. Các nhóm điểm trên bề mặt tấn công

Có thể tổ chức kiểm kê theo các nhóm sau. Một điểm có thể thuộc nhiều nhóm cùng lúc.

| Nhóm | Điểm tương tác thường gặp | Ví dụ cần xem xét |
|---|---|---|
| Mạng và hạ tầng | IP, cổng, giao thức, VPN, firewall, load balancer | Cổng quản trị công khai, dịch vụ cũ, rule ingress rộng |
| Ứng dụng và API | URL, endpoint, webhook, upload, parser, giao diện quản trị | API thiếu xác thực, endpoint debug, upload không giới hạn |
| Danh tính và quyền | Tài khoản, token, khóa API, federation, tài khoản máy | Tài khoản không dùng, quyền quá rộng, thông tin xác thực dài hạn |
| Dữ liệu và luồng dữ liệu | Kho dữ liệu, export, message queue, backup, chia sẻ tệp | Bucket công khai, bản sao dữ liệu, luồng xuất dữ liệu không được kiểm soát |
| Cloud và cấu hình | Tenant, project, resource, metadata service, control plane | Security group mở rộng, role gắn sai, secret lộ trong cấu hình |
| Thiết bị và vật lý | Cổng thiết bị, console, removable media, phòng máy | Cổng debug, thiết bị không được quản lý, truy cập vật lý không kiểm soát |
| Phát triển và bảo trì | Repository, CI/CD, artifact registry, runner, công cụ quản trị | Pipeline có quyền production, dependency không xác minh, runner dùng chung |
| Con người và quy trình | Help desk, quy trình khôi phục, phê duyệt, tài khoản đối tác | Giả mạo hỗ trợ, phê duyệt thay đổi yếu, quyền nhà thầu không thu hồi |
| Chuỗi cung ứng | SaaS, thư viện, nhà cung cấp, dịch vụ quản lý, cập nhật | Thành phần bên thứ ba bị xâm phạm, tài khoản nhà cung cấp quá quyền |

Danh sách này là khung phân loại để kiểm kê. Không phải mọi nhóm đều có cùng mức liên quan với mọi hệ thống; hãy điều chỉnh theo kiến trúc, chức năng kinh doanh và mô hình đe dọa.

## 4. Phân biệt attack surface, attack vector và attack path

Ba thuật ngữ có liên quan nhưng mô tả ba khía cạnh khác nhau:

- **Attack surface:** tập hợp các điểm và điều kiện mà đối thủ có thể tương tác với hệ thống.
- **Attack vector:** phương thức hoặc kỹ thuật được dùng để khai thác một điểm, chẳng hạn phishing, credential stuffing, khai thác API hoặc lạm dụng quyền dịch vụ.
- **Attack path:** chuỗi bước nối các điểm yếu, danh tính và tài nguyên để đạt mục tiêu, chẳng hạn từ tài khoản người dùng bị chiếm tới quyền cloud rồi tới kho dữ liệu.

Ví dụ, cổng quản trị cloud, API cấp token và pipeline triển khai đều là các điểm trên bề mặt tấn công. Phishing tài khoản quản trị là một vector. Đường đi từ tài khoản bị phishing, qua quyền IAM quá rộng, tới việc tạo khóa truy cập mới là một attack path.

Phân biệt các khái niệm giúp tránh một lỗi phổ biến: đếm số lượng lỗ hổng rồi coi đó là kích thước bề mặt tấn công. Một hệ thống có ít lỗ hổng đã biết vẫn có thể có nhiều điểm phơi lộ và quan hệ tin cậy chưa được kiểm soát. Ngược lại, một điểm tương tác có nhiều lớp bảo vệ có thể có rủi ro thấp hơn một điểm khác.

## 5. Xác định boundary và điểm tương tác

Một attack surface review nên bắt đầu bằng sơ đồ hệ thống và luồng dữ liệu. Ghi nhận các thành phần, người dùng, dịch vụ phụ thuộc, nhà cung cấp, ranh giới mạng, ranh giới danh tính và nơi dữ liệu đi qua. Sau đó xác định các điểm có thể tương tác ở từng ranh giới.

Với mỗi điểm, lưu tối thiểu:

1. Định danh ổn định của tài sản hoặc thành phần.
2. Loại điểm: giao diện, API, cổng, tài khoản, luồng dữ liệu, quy trình hoặc phụ thuộc.
3. Vị trí và ranh giới tin cậy mà điểm đó nối qua.
4. Ai có thể truy cập: Internet, người dùng nội bộ, đối tác, workload hoặc quản trị viên.
5. Cơ chế xác thực, ủy quyền, kiểm tra đầu vào và giám sát.
6. Dữ liệu hoặc chức năng có thể bị tác động.
7. Chủ sở hữu, trạng thái vòng đời và nguồn bằng chứng.
8. Các điểm khác có thể được dùng để đi tiếp tới tài sản quan trọng.

Không giả định một giao diện chỉ có một người dùng hoặc một mục đích. Ví dụ, API nội bộ có thể được gọi bởi nhiều workload, pipeline và nhà cung cấp. Mỗi danh tính gọi và từng scope quyền có thể tạo ra đường truy cập khác nhau.

## 6. Cách NIST tiếp cận việc giảm bề mặt tấn công

NIST SP 800-160 Vol. 2 Rev. 1 mô tả nguyên tắc thiết kế chiến lược “Reduce Attack Surfaces”. Tài liệu giải thích rằng bề mặt lớn khó bảo vệ và cần nhiều công sức để giám sát, phân tích và phản hồi. Thu hẹp bề mặt giúp tập trung nguồn lực phòng thủ vào ít vị trí, tài nguyên và môi trường hơn.

NIST mô tả ba hướng giảm chính:

### Giảm phạm vi (extent)

Loại bỏ những điểm không cần thiết hoặc giảm số chức năng có thể bị lạm dụng. Ví dụ:

- Gỡ API, endpoint, cổng, giao thức và chức năng không còn được sử dụng.
- Tắt dịch vụ mặc định, debug interface và tài khoản không cần thiết.
- Giảm lượng mã thực thi và thành phần phụ thuộc.
- Loại bỏ quyền, tài khoản, khóa và secret đã hết vòng đời.
- Áp dụng least functionality và least privilege.

### Giảm mức phơi lộ (exposure)

Giữ điểm cần thiết nhưng giới hạn ai hoặc thành phần nào có thể tiếp cận. Ví dụ:

- Đặt dịch vụ quản trị sau VPN, bastion hoặc access gateway có kiểm soát.
- Phân đoạn mạng và cô lập thành phần theo mức tin cậy.
- Giới hạn API theo danh tính, audience, scope và nguồn gọi.
- Tách chức năng không thiết yếu khỏi thành phần trọng yếu.
- Dùng nhiều lớp bảo vệ tại các ranh giới quan trọng.

### Giảm thời gian phơi lộ (duration)

Giảm khoảng thời gian một điểm hoặc tài nguyên có thể bị nhắm tới. Ví dụ:

- Cấp quyền just-in-time và tự động thu hồi sau phiên làm việc.
- Dùng credential, token và chứng thư có thời hạn ngắn phù hợp.
- Chỉ bật giao diện bảo trì trong cửa sổ đã phê duyệt.
- Dùng workload tạm thời và loại bỏ sau khi hoàn tất.
- Tắt hoặc cô lập nhanh thành phần có dấu hiệu bị xâm phạm.

Ngoài giảm phạm vi, phơi lộ và thời gian, NIST cũng mô tả việc thay đổi hoặc làm gián đoạn bề mặt tấn công. Ví dụ, tái cấu hình thành phần, di chuyển điểm truy cập hoặc cô lập tạm thời có thể làm thay đổi đường tiếp cận của đối thủ. Các biện pháp này cần được thiết kế để không gây gián đoạn ngoài ý muốn cho người dùng và quy trình kinh doanh.

## 7. Liên hệ với NIST SP 800-53 Rev. 5

NIST SP 800-53 Rev. 5 có các kiểm soát liên quan trực tiếp tới attack surface:

| Kiểm soát | Nội dung liên quan | Cách áp dụng trong review |
|---|---|---|
| SA-11(6) – Attack Surface Reviews | Yêu cầu nhà phát triển thực hiện đánh giá bề mặt tấn công | Rà soát thay đổi thiết kế và triển khai để tìm điểm tương tác mới và vector phát sinh |
| SA-15(5) – Attack Surface Reduction | Yêu cầu giảm bề mặt tấn công theo ngưỡng do tổ chức xác định | Đặt mục tiêu đo lường cho điểm vào, mã thực thi, API và chức năng không cần thiết |
| AC-6 – Least Privilege | Giới hạn quyền theo nhu cầu | Giảm số danh tính và quyền có thể tác động tới tài sản |
| CM-7 – Least Functionality | Cấu hình hệ thống chỉ cung cấp chức năng cần thiết | Tắt dịch vụ, giao thức và tính năng không sử dụng |
| SC-7 – Boundary Protection | Kiểm soát giao tiếp tại các giao diện và ranh giới | Phân đoạn, giới hạn luồng và bảo vệ điểm giao tiếp |

SA-11(6) gắn attack surface review với thay đổi thiết kế và triển khai; SA-15(5) yêu cầu mục tiêu giảm bề mặt được tổ chức xác định. Đây là các điểm tham chiếu để xây dựng quy trình, không phải danh sách đầy đủ cho mọi kiến trúc. Tổ chức cần chọn và điều chỉnh kiểm soát theo hệ thống, nghĩa vụ và mô hình rủi ro của mình.

## 8. Quy trình attack surface review

Một quy trình có thể vận hành theo các bước sau:

1. **Xác định hệ thống quan tâm:** mô tả mục đích, chủ sở hữu, người dùng và ranh giới.
2. **Thu thập kiến trúc:** lập sơ đồ thành phần, luồng dữ liệu, phụ thuộc và trust boundary.
3. **Kiểm kê điểm tương tác:** thu thập giao diện, danh tính, dịch vụ, quy trình, thiết bị và bên thứ ba.
4. **Xác minh khả năng tiếp cận:** xác định ai hoặc thành phần nào có thể chạm tới từng điểm và từ đâu.
5. **Phân tích tác động:** liên kết điểm với dữ liệu, chức năng, quyền và tài sản quan trọng.
6. **Phân tích đường tấn công:** tìm chuỗi bước có thể đưa đối thủ tới mục tiêu có giá trị.
7. **Chọn biện pháp:** giảm phạm vi, phơi lộ hoặc thời gian; gán owner và thời hạn.
8. **Kiểm thử sau thay đổi:** xác minh điểm đã bị loại bỏ, giới hạn hoặc bảo vệ đúng cách.
9. **Cập nhật baseline:** lưu trạng thái mới và đưa thay đổi tiếp theo vào quy trình review.

```mermaid
flowchart TD
    A[Chọn hệ thống và xác định boundary] --> B[Thu thập kiến trúc và luồng dữ liệu]
    B --> C[Kiểm kê điểm tương tác]
    C --> D[Xác minh khả năng tiếp cận và quyền]
    D --> E[Phân tích tác động và attack path]
    E --> F[Chọn biện pháp giảm extent, exposure hoặc duration]
    F --> G[Triển khai thay đổi có kiểm soát]
    G --> H[Kiểm thử và xác minh]
    H --> I[Cập nhật baseline và review định kỳ]
```

Review không chỉ thực hiện một lần trước khi go-live. Mỗi thay đổi có thể thêm API, quyền, dịch vụ, dependency hoặc quan hệ tin cậy mới. Cần kích hoạt review khi thêm thành phần Internet-facing, thay đổi federation, mở cổng, tạo tài khoản dịch vụ, thêm nhà cung cấp, thay đổi pipeline hoặc di chuyển dữ liệu.

## 9. Ví dụ: một API nội bộ tạo ra đường tấn công

Một ứng dụng quản lý đơn hàng có API nội bộ chỉ được gọi từ mạng doanh nghiệp. Đội thiết kế ban đầu cho rằng API không thuộc bề mặt Internet-facing. Tuy nhiên, một workload trong cloud có thể gọi API qua kết nối peering; workload này dùng role có quyền rộng và có thể bị khai thác từ một endpoint công khai khác.

Khi xác định boundary ở cấp ứng dụng, API là điểm tương tác giữa hai thành phần. Khi mở rộng phạm vi sang môi trường cloud, kết nối peering, danh tính workload và endpoint công khai trở thành các điểm liên quan trong cùng đường tấn công. Đối thủ có thể khai thác endpoint, chiếm workload, dùng role quá rộng rồi gọi API nội bộ.

Các biện pháp giảm bề mặt có thể gồm giới hạn quyền workload, ràng buộc API theo danh tính và audience, phân đoạn mạng, loại bỏ quyền không cần thiết và tăng giám sát luồng gọi. Sau thay đổi, kiểm tra từ các nguồn gọi hợp lệ và không hợp lệ để xác nhận API chỉ chấp nhận đúng danh tính và scope được phép.

Ví dụ này cho thấy một điểm có thể không công khai nhưng vẫn có thể tiếp cận qua đường đi ngang. Bề mặt tấn công phải được xem xét trong bối cảnh hệ thống và các phụ thuộc thực tế.

## 10. Đo lường và bằng chứng

Không có một con số duy nhất đại diện đầy đủ cho attack surface. Có thể theo dõi nhiều chỉ số cùng lúc:

- Số điểm Internet-facing và số điểm quản trị công khai.
- Số API, cổng, giao thức và chức năng không có owner hoặc mục đích rõ ràng.
- Số tài khoản đặc quyền, tài khoản máy và credential dài hạn.
- Số luồng dữ liệu hoặc kết nối vượt ranh giới tin cậy chưa được phê duyệt.
- Số thành phần và dependency không còn được hỗ trợ hoặc không còn sử dụng.
- Số điểm mới phát sinh sau mỗi đợt triển khai và tỷ lệ được review trước go-live.
- Thời gian từ khi phát hiện điểm không cần thiết đến khi loại bỏ hoặc giới hạn.
- Số đường tấn công tới tài sản trọng yếu trước và sau biện pháp giảm thiểu.

Chỉ số phải có định nghĩa, nguồn dữ liệu, phạm vi, thời điểm đo và người chịu trách nhiệm. Đếm số cổng hoặc endpoint có thể giúp theo dõi xu hướng nhưng không tự phản ánh mức rủi ro. Một thay đổi có thể làm giảm số lượng điểm nhưng lại tăng quyền hoặc kết nối tại điểm còn lại.

Bằng chứng review nên gồm sơ đồ kiến trúc, inventory, danh sách điểm tương tác, luồng dữ liệu, ranh giới tin cậy, giả định, đường tấn công, quyết định xử lý, ticket thay đổi và kết quả kiểm thử sau thay đổi. Giữ phiên bản để có thể so sánh giữa các lần review.

## 11. Sai lầm thường gặp

**Đồng nhất attack surface với tài sản Internet-facing.** Phơi lộ nội bộ, đường đi ngang, môi trường phát triển và chuỗi cung ứng cũng có thể nằm trong phạm vi.

**Chỉ đếm lỗ hổng.** Điểm tương tác có thể tồn tại trước khi có lỗ hổng được biết đến. Cần kiểm kê giao diện, quyền, luồng dữ liệu và quan hệ tin cậy.

**Không xác định system boundary.** Nếu phạm vi không rõ, nhóm review có thể bỏ qua dịch vụ phụ thuộc hoặc đưa vào các thành phần không liên quan mà không có tiêu chí.

**Chỉ loại bỏ điểm mà không kiểm tra tác động.** Xóa API hoặc cổng có thể làm gián đoạn client hợp lệ. Xác định owner và phụ thuộc trước khi thay đổi.

**Coi biện pháp giảm exposure là loại bỏ lỗ hổng.** Phân đoạn hoặc firewall có thể giảm khả năng tiếp cận, nhưng điểm yếu vẫn tồn tại. Ghi nhận cả trạng thái lỗ hổng và biện pháp bù đắp.

**Không cập nhật sau thay đổi.** Kiến trúc, quyền và nhà cung cấp thay đổi liên tục. Baseline cũ nhanh chóng mất giá trị nếu không được duy trì.

## 12. Checklist review

- [ ] Mục đích hệ thống, system boundary và environment đã được mô tả.
- [ ] Thành phần, người dùng, dịch vụ phụ thuộc và nhà cung cấp đã được kiểm kê.
- [ ] Các điểm tương tác mạng, ứng dụng, API, danh tính, dữ liệu, vật lý và quy trình đã được xem xét.
- [ ] Ranh giới tin cậy và luồng dữ liệu đã được lập sơ đồ.
- [ ] Phơi lộ nội bộ, lateral movement, development, operations và maintenance đã được xem xét.
- [ ] Chủ sở hữu và mục đích của từng điểm quan trọng đã được xác định.
- [ ] Đường tấn công tới tài sản trọng yếu đã được phân tích.
- [ ] Biện pháp giảm extent, exposure hoặc duration có owner và tiêu chí xác minh.
- [ ] Thay đổi đã được kiểm thử để xác nhận điểm bị loại bỏ hoặc giới hạn đúng cách.
- [ ] Baseline, bằng chứng và trigger cho lần review tiếp theo đã được cập nhật.

## 13. Bài tập áp dụng

Một nền tảng thương mại điện tử gồm website công khai, API mobile, dịch vụ xử lý đơn hàng, database, cổng quản trị cloud, pipeline CI/CD và nhà cung cấp email. Nhân viên hỗ trợ có thể yêu cầu reset tài khoản khách hàng qua help desk. Một workload xử lý đơn hàng dùng role cloud có quyền đọc nhiều bucket.

Hãy thực hiện:

1. Xác định system boundary nếu review website và API như một hệ thống; sau đó mở rộng sang môi trường cloud và quy trình hỗ trợ.
2. Liệt kê điểm tương tác theo các nhóm mạng, ứng dụng/API, danh tính, dữ liệu, phát triển, con người và nhà cung cấp.
3. Vẽ ít nhất hai attack path có thể dẫn tới dữ liệu khách hàng hoặc quyền quản trị.
4. Chọn biện pháp giảm phạm vi, phơi lộ và thời gian phơi lộ; giải thích tác động vận hành.
5. Xác định kiểm thử và bằng chứng cần thu thập để xác minh hiệu quả.
6. Đề xuất trigger khiến attack surface review phải chạy lại sau thay đổi.

Kết quả cần nêu rõ giả định và phụ thuộc ngoài phạm vi. Nếu một điểm chưa xác định được owner hoặc quyền truy cập, ghi thành khoảng trống cần xác minh thay vì bỏ qua.

## Tài liệu tham khảo

1. [NIST CSRC Glossary – attack surface](https://csrc.nist.gov/glossary/term/attack_surface). Glossary tổng hợp các định nghĩa từ nhiều ấn phẩm; cần đọc định nghĩa trong ngữ cảnh tài liệu nguồn.
2. [NIST SP 800-160 Vol. 2 Rev. 1 – Developing Cyber-Resilient Systems](https://doi.org/10.6028/NIST.SP.800-160v2r1), đặc biệt nguyên tắc D.5.1.3 “Reduce Attack Surfaces” và Table D-8 về các chiến lược giảm bề mặt.
3. [NIST SP 800-53 Rev. 5 – Security and Privacy Controls for Information Systems and Organizations](https://doi.org/10.6028/NIST.SP.800-53r5), đặc biệt SA-11(6) “Attack Surface Reviews” và SA-15(5) “Attack Surface Reduction”.

## Kết luận

Theo NIST, bề mặt tấn công là tập hợp các điểm trên ranh giới hệ thống, thành phần hoặc môi trường mà đối thủ có thể tìm cách xâm nhập, gây tác động hoặc lấy dữ liệu. Cần xác định boundary rõ ràng, kiểm kê cả điểm bên ngoài lẫn bên trong, xem xét con người, quy trình và chuỗi cung ứng, rồi giảm phạm vi, mức phơi lộ và thời gian phơi lộ. Attack surface review phải đi cùng thay đổi kiến trúc và vòng đời vận hành để baseline luôn phản ánh hệ thống thực tế.
