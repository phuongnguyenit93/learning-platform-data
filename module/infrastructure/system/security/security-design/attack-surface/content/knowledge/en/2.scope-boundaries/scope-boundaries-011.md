# Scope được ủy quyền

Một hoạt động rà soát hoặc kiểm thử bảo mật chỉ được thực hiện trong phạm vi đã được chủ sở hữu có thẩm quyền cho phép. Phạm vi đó xác định hệ thống nào được kiểm tra, ai được phép thực hiện, hành động nào được chấp nhận, trong khoảng thời gian nào và phải tuân theo giới hạn gì. Trong an ninh ứng dụng và hạ tầng, phạm vi được ủy quyền (authorized scope) là ranh giới vận hành giữa mục tiêu kiểm thử hợp lệ và những tài nguyên hoặc hoạt động chưa được cho phép.

Việc xác định phạm vi là một phần thiết yếu của quản lý bề mặt tấn công. Một hệ thống có thể có nhiều domain, API, tài khoản cloud, mạng nội bộ, danh tính dịch vụ, nhà cung cấp và bản sao dữ liệu. Không phải mọi thành phần có liên hệ kỹ thuật với hệ thống đều tự động nằm trong phạm vi kiểm thử. Ví dụ, một ứng dụng có thể gọi API của đối tác thanh toán; điều đó không trao quyền kiểm thử hạ tầng của đối tác. Một domain có thể trỏ tới dịch vụ dùng chung; việc domain thuộc tổ chức cũng không chứng minh mọi tenant hoặc dịch vụ phía sau đều được phép kiểm tra.

Bài học này trình bày cách thiết lập, xác minh, ghi nhận và duy trì phạm vi được ủy quyền để hoạt động bảo mật có mục tiêu rõ ràng, giới hạn an toàn và có thể kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích authorized scope và phân biệt phạm vi kiểm thử với toàn bộ bề mặt tấn công đã biết.
- Xác định tài sản, môi trường, danh tính, dữ liệu, hành động, thời gian và bên liên quan thuộc phạm vi.
- Phân biệt rõ tài sản được phép kiểm tra, tài sản bị loại trừ và tài sản chưa xác định quyền sở hữu.
- Lập ma trận hành động được phép, cần phê duyệt bổ sung hoặc bị cấm.
- Ghi nhận bằng chứng ủy quyền, quy tắc tương tác và điều kiện dừng.
- Cập nhật phạm vi khi kiến trúc, quyền sở hữu hoặc kế hoạch kiểm thử thay đổi.

## 1. Authorized scope là gì?

**Authorized scope** là tập hợp các tài sản, hoạt động, tác nhân, điều kiện và giới hạn mà một chủ thể có thẩm quyền cho phép nhóm bảo mật thực hiện trong một mục tiêu cụ thể. Phạm vi cần đủ cụ thể để một người thực hiện có thể xác định trước khi bắt đầu:

- Tài sản nào được phép tiếp cận?
- Mục tiêu kiểm thử là gì?
- Ai là người phê duyệt và ai chịu trách nhiệm vận hành?
- Những thao tác nào được phép hoặc bị cấm?
- Hoạt động diễn ra ở môi trường và thời gian nào?
- Dữ liệu nào có thể được xử lý, lưu giữ hoặc đưa vào bằng chứng?
- Khi có sự cố hoặc phát hiện ngoài dự kiến, cần dừng và liên hệ ai?

Phạm vi được ủy quyền không đồng nghĩa với danh sách tất cả tài sản mà tổ chức sở hữu. Danh mục tài sản mô tả những gì tổ chức có; phạm vi kiểm thử mô tả phần nào được phép đưa vào một hoạt động cụ thể. Hai tập hợp này có thể khác nhau.

Ví dụ, tổ chức có 20 ứng dụng production, nhưng một đợt kiểm thử chỉ được phê duyệt cho hai API trong môi trường staging, sử dụng tài khoản thử nghiệm và không thực hiện kiểm thử tải. Những ứng dụng còn lại vẫn thuộc bề mặt tấn công tổng thể nhưng nằm ngoài phạm vi của đợt kiểm thử đó.

**Ủy quyền phải có căn cứ rõ ràng.** Việc tài nguyên truy cập được từ Internet, xuất hiện trong DNS, có tên miền giống tổ chức hoặc có thể đăng nhập bằng tài khoản đang sở hữu không tự tạo ra quyền kiểm thử. Cần có xác nhận từ chủ sở hữu hoặc người đại diện có thẩm quyền đối với tài sản và hoạt động cụ thể.

## 2. Các chiều cần xác định trong phạm vi

Một phạm vi tốt mô tả nhiều chiều. Chỉ ghi tên ứng dụng hoặc một dải IP thường không đủ để xác định giới hạn thực tế.

| Chiều phạm vi | Nội dung cần xác định | Ví dụ |
|---|---|---|
| Mục tiêu và mục đích | Câu hỏi bảo mật cần trả lời | Xác minh kiểm soát truy cập của API hồ sơ |
| Tổ chức và quyền sở hữu | Đơn vị sở hữu, đơn vị vận hành, bên phê duyệt | Nhóm sản phẩm A; nhóm nền tảng vận hành |
| Tài sản | Tên, ID, hostname, API, tài khoản cloud, subnet | api-staging.example.internal, cloud account ID |
| Môi trường | Production, staging, development, sandbox | Chỉ staging |
| Giao diện và giao thức | Endpoint, cổng, giao thức, chức năng | HTTPS API /v1/profile |
| Danh tính | Tài khoản, vai trò, tenant, service account được dùng | Hai tài khoản thử nghiệm có vai trò khác nhau |
| Dữ liệu | Loại dữ liệu được phép sử dụng và mức nhạy cảm | Dữ liệu tổng hợp, không dùng hồ sơ khách hàng thật |
| Hoạt động | Kỹ thuật và hành động được cho phép | Kiểm tra xác thực và phân quyền ở mức yêu cầu đơn lẻ |
| Thời gian | Ngày, giờ, múi giờ và thời hạn | 09:00–17:00 UTC+7 trong hai ngày đã duyệt |
| Nguồn thực hiện | Địa chỉ IP, máy kiểm thử, tài khoản hoặc đội thực hiện | Máy quét từ IP VPN đã đăng ký |
| Giới hạn | Tần suất, tải, số lượng yêu cầu, dữ liệu tối đa | Giới hạn tốc độ đã thống nhất |
| Loại trừ | Tài sản và hoạt động không được thực hiện | Production, kiểm thử từ chối dịch vụ, hệ thống đối tác |
| Bên thứ ba | Nhà cung cấp, dịch vụ dùng chung và phê duyệt liên quan | Chỉ kiểm tra tích hợp phía tổ chức sở hữu |
| Liên hệ và xử lý sự cố | Người nhận thông báo, kênh liên hệ, điều kiện dừng | Trực vận hành và đầu mối an ninh |

Các trường này cần được mô tả theo cách có thể đối chiếu với cấu hình thực tế. Ví dụ, “API staging” nên đi kèm hostname hoặc định danh dịch vụ; “tài khoản thử nghiệm” nên đi kèm vai trò và tenant; “không gây ảnh hưởng” nên được chuyển thành giới hạn cụ thể về tải, dữ liệu và hành động.

## 3. Xác định mục tiêu trước khi chọn tài sản

Bắt đầu bằng câu hỏi cần được kiểm chứng, không bắt đầu bằng một danh sách công cụ. Mục tiêu cụ thể giúp xác định tài sản nào có liên quan và mức tương tác cần thiết.

Ví dụ về mục tiêu:

- Xác minh người dùng không thể đọc hồ sơ thuộc tenant khác.
- Xác minh API quản trị yêu cầu vai trò được phê duyệt.
- Kiểm tra cấu hình quyền đọc của một bucket thử nghiệm.
- Xác minh pipeline triển khai chỉ dùng danh tính có quyền tối thiểu.
- Kiểm tra một luồng dữ liệu từ API tới hệ thống log có loại bỏ trường nhạy cảm.

Mục tiêu nên nêu kết quả cần xác minh và phạm vi nghiệp vụ. “Kiểm tra toàn bộ hệ thống” quá rộng nếu không có danh sách tài sản, phương pháp, giới hạn và phê duyệt tương ứng.

Sau khi xác định mục tiêu, lập danh sách tài sản có quan hệ trực tiếp với luồng cần kiểm tra. Ghi nhận cả phụ thuộc kỹ thuật để biết điểm nào có thể bị tác động gián tiếp. Phụ thuộc được phát hiện không mặc nhiên được đưa vào phạm vi; nó là tín hiệu để xác minh quyền sở hữu và xin phê duyệt nếu cần.

## 4. Phân loại tài sản theo trạng thái phạm vi

Mỗi tài sản nên được gán một trạng thái rõ ràng. Có thể dùng bốn nhóm sau:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| In scope | Đã xác định và có ủy quyền cho hoạt động cụ thể | Chỉ thực hiện các hành động được ghi rõ |
| Out of scope | Đã xác định là bị loại trừ hoặc không được phép | Không kiểm thử; tránh gửi yêu cầu chủ động |
| Conditional | Chỉ được thực hiện khi đáp ứng điều kiện hoặc có phê duyệt bổ sung | Kiểm tra điều kiện trước khi bắt đầu |
| Unknown / unverified | Chưa xác minh quyền sở hữu, định danh hoặc quyền ủy quyền | Tạm dừng tương tác và yêu cầu xác minh |

Không nên coi unknown là in scope chỉ vì tài sản nằm cạnh một hệ thống được phê duyệt. Tương tự, tài sản được đánh dấu in scope không có nghĩa mọi hành động trên tài sản đều được phép; trạng thái tài sản và quyền đối với hành động cần được mô tả riêng.

Ví dụ: API gateway staging được phép kiểm tra xác thực và phân quyền. Database mà API gọi tới có thể được ghi nhận là phụ thuộc kỹ thuật nhưng nằm ngoài phạm vi tương tác trực tiếp. Nhóm kiểm thử có thể xác minh kết quả qua API theo phương pháp được duyệt, nhưng không tự ý kết nối database hoặc truy vấn dữ liệu trực tiếp.

## 5. Xác minh ranh giới tài sản và quyền sở hữu

Tên gọi và quan hệ kỹ thuật có thể gây nhầm lẫn. Cần xác minh tài sản bằng định danh ổn định và chủ sở hữu chịu trách nhiệm.

### 5.1. Domain, hostname và API

Đối với domain và hostname, ghi lại tên đầy đủ, môi trường, chủ sở hữu DNS, dịch vụ đích và thời điểm xác minh. Một wildcard như *.example.com có thể bao phủ hostname do nhóm khác hoặc nhà cung cấp vận hành. Không nên suy ra quyền kiểm thử toàn bộ wildcard từ việc một hostname cụ thể đã được phê duyệt.

Với API, cần ghi endpoint hoặc nhóm endpoint, phiên bản, phương thức, chức năng và môi trường. Nếu chỉ một số thao tác được phép, hãy nêu rõ chúng. Quyền kiểm tra endpoint đọc không tự động bao gồm quyền gọi thao tác ghi, xóa, hoàn tiền hoặc thay đổi cấu hình.

### 5.2. Địa chỉ IP và mạng

Một dải IP có thể chứa nhiều máy chủ, thiết bị dùng chung hoặc địa chỉ được cấp lại. Hãy xác minh dải địa chỉ, chủ sở hữu, môi trường, cổng và giao thức được phép. Làm rõ liệu kiểm thử chỉ được thực hiện từ nguồn xác định hay có thể đi qua VPN, bastion hoặc mạng nội bộ.

Nếu tài sản nằm trên mạng dùng chung, cần xác định cách giới hạn đích để tránh ảnh hưởng hệ thống ngoài phạm vi. Việc một IP thuộc dải của tổ chức không chứng minh mọi dịch vụ trên IP đó đều được ủy quyền.

### 5.3. Tài khoản cloud và tài nguyên dùng chung

Trong cloud, định danh tài nguyên nên bao gồm tài khoản hoặc subscription, vùng, project, resource ID và chủ sở hữu. Tên bucket, tên database hoặc nhãn môi trường có thể trùng nhau giữa các tài khoản.

Phân biệt rõ quyền đọc cấu hình, quyền thực hiện kiểm thử qua giao diện, quyền thay đổi tài nguyên và quyền truy cập dữ liệu. Phê duyệt rà soát cấu hình không tự động cấp quyền sửa policy, tạo người dùng, xóa tài nguyên hoặc truy cập dữ liệu thật.

### 5.4. Danh tính và tenant

Nêu chính xác tài khoản hoặc vai trò được dùng, tenant tương ứng, cách cấp credential, thời hạn và quyền dự kiến. Tài khoản hỗ trợ hoặc quản trị có quyền rộng cần được xử lý riêng. Không dùng credential của người dùng thật nếu kế hoạch không cho phép.

Đối với ứng dụng đa tenant, cần chỉ rõ tenant thử nghiệm, tài khoản đại diện và dữ liệu được phép sử dụng. Không mở rộng thử nghiệm sang tenant khác chỉ vì có thể thay đổi một mã định danh trong request.

### 5.5. Nhà cung cấp và hệ thống bên thứ ba

Một ứng dụng có thể phụ thuộc vào dịch vụ định danh, CDN, cổng thanh toán, gửi email, phân tích hoặc nền tảng hỗ trợ. Tổ chức sử dụng dịch vụ không nhất thiết có quyền kiểm thử hạ tầng của nhà cung cấp.

Ghi rõ thành phần do tổ chức sở hữu, thành phần do nhà cung cấp vận hành và điểm tích hợp giữa chúng. Nếu hoạt động có thể tác động tới nhà cung cấp, cần có phê duyệt thích hợp theo hợp đồng và quy trình của bên liên quan. Khi chưa có, giới hạn kiểm tra ở phía tài sản do tổ chức kiểm soát.

## 6. Xác định hành động được phép

Phạm vi tài sản và phạm vi hành động là hai lớp riêng. Hãy lập ma trận hành động để người thực hiện biết chính xác có thể làm gì.

| Nhóm hành động | Ví dụ | Cách ghi trong phạm vi |
|---|---|---|
| Quan sát thụ động | Đọc sơ đồ, xem cấu hình đã xuất, rà soát tài liệu | Nêu nguồn dữ liệu và người được cấp quyền |
| Kiểm tra cấu hình | Rà soát policy, role, security group, cấu hình API | Ghi rõ tài khoản và quyền đọc được cấp |
| Kiểm thử xác thực | Xác minh luồng đăng nhập bằng tài khoản thử nghiệm | Ghi rõ tài khoản, môi trường và giới hạn |
| Kiểm thử phân quyền | Kiểm tra quyền trên đối tượng, tenant và chức năng | Ghi rõ cặp tài khoản/đối tượng thử nghiệm |
| Kiểm thử đầu vào | Gửi dữ liệu thử nghiệm có kiểm soát | Nêu loại dữ liệu và giới hạn yêu cầu |
| Kiểm thử tải | Tạo lưu lượng hoặc đo năng lực xử lý | Cần phê duyệt riêng về mức tải, thời gian và giám sát |
| Thay đổi dữ liệu/cấu hình | Tạo, sửa, xóa, đổi role hoặc policy | Chỉ thực hiện nếu được nêu rõ, có kế hoạch phục hồi |
| Kiểm thử tác động cao | Kiểm thử có thể làm gián đoạn, khóa tài khoản hoặc thay đổi trạng thái thật | Mặc định không thực hiện nếu chưa có phê duyệt rõ ràng |
| Kiểm thử hệ thống bên thứ ba | Tương tác với hạ tầng nhà cung cấp | Cần xác nhận quyền của bên sở hữu và điều kiện riêng |

Một cách biểu diễn rõ ràng là chia hành động thành ba nhóm:

- **Được phép:** có mô tả và điều kiện cụ thể trong văn bản ủy quyền.
- **Cần phê duyệt bổ sung:** chỉ thực hiện sau khi người có thẩm quyền xác nhận điều kiện phát sinh.
- **Bị cấm:** không thực hiện trong đợt kiểm thử này.

Nếu tài liệu không nói rõ một hành động có được phép hay không, hãy coi đó là chưa được ủy quyền và yêu cầu làm rõ trước khi thực hiện. Không suy diễn quyền từ mục tiêu chung hoặc từ việc một công cụ có thể thực hiện hành động đó.

## 7. Quy tắc tương tác (Rules of Engagement)

Rules of Engagement (RoE) mô tả cách nhóm thực hiện hoạt động trong phạm vi đã duyệt. RoE biến sự cho phép ở mức tổng quát thành những giới hạn vận hành có thể tuân thủ.

Một RoE nên bao gồm:

**Thời gian và múi giờ.** Ghi ngày bắt đầu, ngày kết thúc, khung giờ được phép, ngày nghỉ nếu có và cách xử lý khi hoạt động kéo dài ngoài cửa sổ. Thời gian phải có múi giờ để các nhóm không hiểu khác nhau.

**Nguồn thực hiện.** Ghi IP nguồn, VPN, máy kiểm thử, tài khoản và nhóm người thực hiện. Điều này giúp đội vận hành nhận diện hoạt động đã duyệt và phân biệt với lưu lượng bất thường khác.

**Tần suất và giới hạn.** Nêu giới hạn tốc độ, số yêu cầu đồng thời, kích thước dữ liệu, số lượng bản ghi và thời gian tối đa. Nếu cần thay đổi giới hạn, phải có người phê duyệt.

**Dữ liệu thử nghiệm.** Ưu tiên dữ liệu tổng hợp hoặc tài khoản chuyên dụng. Nếu cần dùng dữ liệu thật, phải ghi rõ loại dữ liệu, mục đích, quyền truy cập, cách che dữ liệu, nơi lưu bằng chứng và thời hạn xóa.

**Tác động được chấp nhận.** Xác định các hành động có thể tạo bản ghi, gửi thông báo, khóa tài khoản thử nghiệm hoặc thay đổi trạng thái. Ghi rõ tác động nào không được phép và cơ chế phục hồi.

**Giám sát và phối hợp.** Chỉ định đầu mối vận hành, an ninh, chủ sở hữu ứng dụng và người phê duyệt. Xác định kênh liên hệ trong giờ kiểm thử và cách thông báo trước/sau mỗi giai đoạn.

**Bằng chứng.** Quy định nội dung có thể lưu: thời điểm, endpoint, mã phản hồi, mã định danh kiểm thử, ảnh chụp đã che dữ liệu và log liên quan. Tránh thu thập nhiều dữ liệu hơn mức cần thiết để chứng minh phát hiện.

**Điều kiện dừng.** Nêu rõ sự kiện yêu cầu dừng ngay, ví dụ: phát hiện dữ liệu của người dùng thật ngoài tài khoản thử nghiệm, ảnh hưởng dịch vụ, truy cập nhầm tài sản, dấu hiệu xâm nhập ngoài dự kiến hoặc mất liên lạc với đầu mối vận hành.

Sơ đồ sau mô tả luồng phê duyệt và bắt đầu một hoạt động:

~~~mermaid
flowchart TD
    A["Xác định mục tiêu kiểm thử"] --> B["Lập danh sách tài sản và phụ thuộc"]
    B --> C["Xác minh chủ sở hữu và quyền ủy quyền"]
    C --> D{"Mọi tài sản và hành động đã rõ?"}
    D -->|Chưa| E["Làm rõ hoặc loại khỏi phạm vi"]
    E --> C
    D -->|Rồi| F["Ghi RoE, thời gian và giới hạn"]
    F --> G["Chủ sở hữu có thẩm quyền phê duyệt"]
    G --> H{"Được phê duyệt?"}
    H -->|Không| I["Không bắt đầu; cập nhật kế hoạch"]
    H -->|Có| J["Kiểm tra trước khi thực hiện"]
    J --> K["Thực hiện trong phạm vi"]
    K --> L{"Có điều kiện dừng?"}
    L -->|Có| M["Dừng, bảo toàn bằng chứng và thông báo"]
    L -->|Không| N["Kết thúc, đối soát và báo cáo"]
~~~

## 8. Bằng chứng ủy quyền và trách nhiệm

Một phạm vi có giá trị khi có thể chứng minh ai đã cho phép hoạt động nào. Tài liệu ủy quyền cần được lưu ở nơi phù hợp với quy trình của tổ chức và có thể truy xuất khi cần.

Thông tin thường cần có:

- Tên hoạt động, mục tiêu, mã yêu cầu hoặc mã dự án.
- Danh tính người phê duyệt, chức vụ hoặc vai trò có thẩm quyền.
- Chủ sở hữu tài sản và đầu mối vận hành liên quan.
- Danh sách tài sản, môi trường và hành động được duyệt.
- Thời hạn và điều kiện của ủy quyền.
- Các loại trừ, giới hạn, điều kiện dừng và yêu cầu xử lý dữ liệu.
- Phiên bản tài liệu, thời điểm phê duyệt và lịch sử thay đổi.

Cần phân biệt người đề xuất, người thực hiện, chủ sở hữu tài sản và người phê duyệt. Một người có thể giữ nhiều vai trò, nhưng quyền phê duyệt phải phù hợp với chính sách quản trị và quyền kiểm soát tài sản. Việc một thành viên trong nhóm kỹ thuật yêu cầu kiểm thử không tự động chứng minh họ có quyền cho phép hoạt động trên toàn bộ hệ thống.

Nếu phạm vi được cập nhật, hãy lưu phiên bản mới và ghi rõ phần thay đổi. Người thực hiện cần biết phiên bản nào đang có hiệu lực trước khi bắt đầu hoặc tiếp tục.

## 9. Xử lý tài sản ngoài dự kiến và thay đổi phạm vi

Trong quá trình rà soát, nhóm có thể phát hiện hostname mới, API ẩn, tài khoản cloud liên kết hoặc dịch vụ bên thứ ba chưa có trong danh sách. Phát hiện một tài sản không đồng nghĩa với việc được phép tiếp tục kiểm tra tài sản đó.

Quy trình xử lý nên là:

1. Ghi nhận dấu hiệu và nguồn phát hiện ở mức tối thiểu cần thiết.
2. Không thực hiện tương tác chủ động thêm với tài sản chưa xác minh.
3. Xác định chủ sở hữu và mối quan hệ với mục tiêu đã duyệt qua đầu mối phù hợp.
4. Đề xuất đưa vào phạm vi, giữ ngoài phạm vi hoặc ghi nhận là phụ thuộc cần theo dõi.
5. Chờ phê duyệt cập nhật trước khi mở rộng hoạt động.
6. Lưu phiên bản phạm vi mới và thông báo cho những người liên quan.

Phạm vi cũng cần được cập nhật khi có thay đổi từ phía tổ chức: đổi domain, chuyển môi trường, thay đổi tài khoản cloud, di chuyển dữ liệu, thêm tenant, thay nhà cung cấp, điều chỉnh quyền hoặc đổi lịch kiểm thử. Nếu thay đổi làm mất điều kiện an toàn ban đầu, cần tạm dừng phần công việc bị ảnh hưởng để xác minh lại.

## 10. Điều kiện dừng và xử lý phát hiện nhạy cảm

Điều kiện dừng cần được thống nhất trước khi kiểm thử. Người thực hiện không nên tự quyết định tiếp tục khi có dấu hiệu vượt khỏi phạm vi hoặc ảnh hưởng ngoài dự kiến.

Ví dụ về điều kiện dừng:

- Request hoặc kết quả trả về cho thấy dữ liệu của người dùng hay tenant thật không nằm trong kế hoạch.
- Tài sản đích không khớp định danh đã được phê duyệt.
- Hoạt động làm tăng lỗi, độ trễ hoặc ảnh hưởng chức năng của dịch vụ.
- Có dấu hiệu truy cập vào hệ thống của nhà cung cấp hoặc đơn vị khác.
- Tài khoản thử nghiệm bị khóa ngoài dự kiến hoặc thay đổi trạng thái thật.
- Credential, khóa hoặc bí mật có nguy cơ bị lộ trong công cụ hoặc bằng chứng.
- Hết cửa sổ kiểm thử hoặc mất khả năng liên hệ với người chịu trách nhiệm.

Khi dừng, hãy ngừng các thao tác liên quan, không tiếp tục mở rộng truy cập, ghi lại thời điểm và trạng thái, bảo toàn bằng chứng tối thiểu theo quy định, sau đó thông báo cho đầu mối đã chỉ định. Chỉ tiếp tục khi nguyên nhân đã được xử lý và phạm vi hoặc RoE được xác nhận lại nếu cần.

Nếu phát hiện dữ liệu nhạy cảm ngoài dự kiến, không sao chép thêm để “chứng minh cho chắc”. Chỉ lưu thông tin tối thiểu đủ để xác định vị trí, loại vấn đề và thời điểm; làm theo quy trình xử lý dữ liệu và báo cáo sự cố của tổ chức.

## 11. Ví dụ: phạm vi kiểm thử phân quyền API

Một nhóm bảo mật cần xác minh API xem hồ sơ có kiểm tra quyền theo tenant hay không. Phạm vi được đề xuất như sau:

| Thành phần | Phạm vi đã duyệt |
|---|---|
| Mục tiêu | Xác minh người dùng không đọc được hồ sơ ngoài tenant |
| Môi trường | Staging |
| API | GET /v1/profiles/{profile_id} trên hostname staging đã xác minh |
| Tài khoản | Hai tài khoản thử nghiệm thuộc hai tenant giả lập |
| Dữ liệu | Hồ sơ tổng hợp, không chứa dữ liệu khách hàng thật |
| Hành động | Gửi yêu cầu đọc với các ID thuộc tài khoản thử nghiệm |
| Giới hạn | Yêu cầu đơn lẻ, tần suất thấp, không chạy tải |
| Ngoài phạm vi | Production, database trực tiếp, API quản trị, tenant thật và hạ tầng nhà cung cấp |
| Thời gian | Cửa sổ kiểm thử đã ghi trong phê duyệt |
| Điều kiện dừng | Response chứa dữ liệu thật hoặc gây ảnh hưởng staging |

Trong phạm vi này, nhóm có thể dùng hai tài khoản thử nghiệm để xác minh kết quả truy cập giữa các tenant giả lập. Nếu một response vô tình chứa dữ liệu thật, nhóm phải dừng thao tác liên quan và thông báo theo RoE. Nhóm không được tự mở rộng sang endpoint quản trị, database hoặc production để tìm hiểu sâu hơn nếu chưa có phê duyệt.

Ví dụ cho thấy phạm vi cần gắn cả tài sản, hành động, danh tính và dữ liệu. Chỉ ghi “được kiểm thử API hồ sơ” sẽ để lại nhiều câu hỏi: API nào, phương thức nào, tài khoản nào, dữ liệu nào và có được phép gửi yêu cầu thay đổi hay không.

## 12. Mẫu tài liệu phạm vi được ủy quyền

Có thể sử dụng mẫu sau để chuẩn hóa một đợt rà soát. Các trường phải được điền và xác nhận bởi những người có trách nhiệm; ví dụ trong mẫu không thay thế phê duyệt thực tế.

### 12.1. Bản mô tả dễ đọc

| Trường | Giá trị cần ghi |
|---|---|
| Mã hoạt động | Mã yêu cầu hoặc mã dự án |
| Mục tiêu | Câu hỏi bảo mật cần xác minh |
| Người phê duyệt | Tên, vai trò và căn cứ thẩm quyền |
| Chủ sở hữu tài sản | Nhóm và đầu mối chịu trách nhiệm |
| Người thực hiện | Nhóm, tài khoản và nguồn kiểm thử |
| Tài sản in scope | Định danh đầy đủ, môi trường và chủ sở hữu |
| Tài sản out of scope | Tài sản bị loại trừ và lý do |
| Hành động được phép | Các thao tác và phương pháp cụ thể |
| Hành động cần duyệt thêm | Điều kiện và người phê duyệt bổ sung |
| Giới hạn | Tần suất, dữ liệu, tải và nguồn thực hiện |
| Thời gian | Bắt đầu, kết thúc và múi giờ |
| Dữ liệu và bằng chứng | Loại dữ liệu, cách che, nơi lưu, thời hạn xóa |
| Điều kiện dừng | Sự kiện, người nhận thông báo và cách liên hệ |
| Phiên bản | Phiên bản tài liệu và lịch sử phê duyệt |

### 12.2. Bản ghi YAML minh họa

~~~yaml
scope_id: SEC-TEST-2026-014
objective: verify_tenant_authorization_for_profile_api
approval:
  status: approved
  approver_role: application_security_owner
  approved_at: "2026-11-20T09:00:00+07:00"
  expires_at: "2026-11-22T17:00:00+07:00"
owners:
  asset_owner: customer_platform_team
  operations_contact: platform_on_call
  test_team: security_assurance
environment: staging
assets:
  in_scope:
    - id: profile-api-staging
      type: https_api
      hostname: api-staging.example.internal
      endpoints:
        - method: GET
          path: /v1/profiles/{profile_id}
  out_of_scope:
    - production_environment
    - direct_database_access
    - third_party_identity_provider_infrastructure
identities:
  allowed_test_accounts:
    - tenant-a-test-user
    - tenant-b-test-user
data:
  allowed: synthetic_test_records
  prohibited: production_customer_data
actions:
  allowed:
    - authenticated_read_request
    - tenant_boundary_authorization_check
  requires_additional_approval:
    - configuration_change
    - load_test
  prohibited:
    - destructive_operation
    - denial_of_service_test
    - production_access
limits:
  request_rate: low
  concurrent_requests: 1
  source: approved_test_vpn
schedule:
  timezone: Asia/Ho_Chi_Minh
  start: "2026-11-21T09:00:00+07:00"
  end: "2026-11-21T17:00:00+07:00"
stop_conditions:
  - unexpected_real_customer_data
  - service_degradation
  - asset_identity_mismatch
evidence:
  minimize_sensitive_data: true
  redact_credentials: true
  retention_days: 30
change_control:
  require_reapproval_for_scope_expansion: true
~~~

Các định danh và mốc thời gian trong YAML chỉ phục vụ minh họa cấu trúc. Khi áp dụng, hãy thay bằng giá trị thật đã được xác minh; không sao chép ví dụ thành một phê duyệt có hiệu lực.

## 13. Duy trì phạm vi trong suốt vòng đời kiểm thử

Phạm vi không phải tài liệu chỉ đọc ở thời điểm khởi động. Nó cần được dùng trong lập kế hoạch, thực hiện, xử lý phát hiện và đóng hoạt động.

**Trước khi bắt đầu:** đối chiếu hostname, IP, resource ID, tenant, môi trường và tài khoản với danh sách đã duyệt. Kiểm tra thời hạn, người phê duyệt, nguồn thực hiện, giới hạn và đầu mối vận hành. Xác minh các công cụ được cấu hình để chỉ nhắm tới tài sản được phép.

**Trong khi thực hiện:** duy trì danh sách tài sản và hành động đang kiểm tra; ghi nhận thay đổi, ngoại lệ và điều kiện dừng. Nếu kết quả cho thấy đích đến khác dự kiến, dừng thao tác liên quan và xác minh trước khi tiếp tục.

**Khi có thay đổi:** yêu cầu phê duyệt bổ sung nếu mở rộng tài sản, phương pháp, quyền, dữ liệu, nguồn hoặc thời gian. Cập nhật phiên bản tài liệu và thông báo cho nhóm thực hiện.

**Khi kết thúc:** xác nhận hoạt động đã dừng, thu hồi hoặc hết hạn tài khoản và credential thử nghiệm, xóa dữ liệu tạm theo chính sách, lưu bằng chứng đúng thời hạn và ghi nhận tài sản chưa kiểm tra được. Báo cáo cần nêu rõ phạm vi thực tế đã hoàn thành và phần bị loại trừ hoặc bị chặn.

Có thể theo dõi một số chỉ số để cải thiện quy trình:

- Tỷ lệ tài sản kiểm thử có chủ sở hữu và định danh đã xác minh.
- Tỷ lệ hoạt động có văn bản ủy quyền còn hiệu lực trước khi bắt đầu.
- Số lần phải dừng do tài sản hoặc hành động không rõ phạm vi.
- Số thay đổi phạm vi được phê duyệt và ghi nhận đúng phiên bản.
- Tỷ lệ tài khoản thử nghiệm được thu hồi sau khi kết thúc.
- Tỷ lệ phát hiện có thể truy vết tới tài sản, hành động và bằng chứng thuộc phạm vi.

Các chỉ số này giúp phát hiện điểm yếu trong quy trình phê duyệt và chuẩn bị. Không nên dùng số lượng tài sản được kiểm thử làm thước đo duy nhất; một đợt kiểm thử nhỏ nhưng có mục tiêu và giới hạn rõ ràng vẫn có thể tạo ra kết quả bảo mật có giá trị.

## 14. Sai lầm thường gặp

**Coi tài sản có thể truy cập là tài sản được phép kiểm thử.** Khả năng kết nối chỉ cho biết đường mạng tồn tại. Cần xác minh quyền sở hữu và văn bản ủy quyền.

**Dùng wildcard quá rộng.** Một wildcard domain hoặc dải IP có thể bao gồm hệ thống dùng chung, môi trường khác hoặc dịch vụ của nhà cung cấp. Xác định từng định danh và chủ sở hữu.

**Chỉ định tài sản mà không chỉ định hành động.** Được phép kiểm tra một API không có nghĩa được phép xóa dữ liệu, thay đổi role hoặc chạy kiểm thử tải. Ghi quyền theo từng loại hành động.

**Bỏ qua phụ thuộc và bên thứ ba.** Một request có thể đi qua CDN, dịch vụ định danh, cổng thanh toán hoặc nền tảng SaaS. Phân biệt phần do tổ chức sở hữu với phần do bên khác vận hành.

**Không xác định tenant và dữ liệu thử nghiệm.** Kiểm thử đa tenant có thể vô tình chạm tới dữ liệu thật. Ghi rõ tài khoản, tenant và dữ liệu được phép dùng.

**Không có thời hạn và điều kiện dừng.** Một phê duyệt không giới hạn có thể bị dùng sau khi kiến trúc hoặc quyền sở hữu đã thay đổi. Đặt thời gian hiệu lực và sự kiện yêu cầu dừng.

**Mở rộng phạm vi theo phát hiện kỹ thuật.** Phát hiện hostname hoặc tài khoản liên quan không tự mở rộng ủy quyền. Ghi nhận, xác minh và xin phê duyệt trước khi kiểm tra tiếp.

**Không đối soát sau kiểm thử.** Tài khoản, token, tệp tạm và thay đổi thử nghiệm có thể còn tồn tại. Đưa thu hồi và dọn dẹp vào bước kết thúc.

## 15. Quy trình thiết lập scope có thể áp dụng

Một quy trình thực tế có thể đi theo các bước sau:

1. Nêu mục tiêu bảo mật và câu hỏi cần xác minh.
2. Xác định người phê duyệt, chủ sở hữu tài sản, nhóm vận hành và người thực hiện.
3. Lập danh sách tài sản bằng định danh cụ thể, môi trường và chủ sở hữu.
4. Phân loại từng tài sản là in scope, out of scope, conditional hoặc unknown.
5. Liệt kê hành động được phép, cần duyệt thêm và bị cấm.
6. Xác định tài khoản, tenant, dữ liệu, nguồn thực hiện, thời gian và giới hạn.
7. Ghi Rules of Engagement, cách xử lý dữ liệu, bằng chứng và điều kiện dừng.
8. Lấy phê duyệt có thể truy xuất và lưu phiên bản có hiệu lực.
9. Đối chiếu cấu hình thực tế trước khi chạy công cụ hoặc bắt đầu tương tác.
10. Theo dõi thay đổi, dừng khi vượt ranh giới và xin duyệt lại khi cần.
11. Kết thúc bằng việc thu hồi quyền thử nghiệm, xử lý dữ liệu tạm và báo cáo phần đã thực hiện.

Một hoạt động chỉ nên bắt đầu khi tài sản, hành động, thời gian và người phê duyệt đã rõ. Nếu một yếu tố quan trọng còn mơ hồ, hãy thu hẹp hoạt động về phần đã xác minh hoặc chờ làm rõ.

## Kết luận

Scope được ủy quyền xác định ranh giới mà một hoạt động bảo mật được phép diễn ra. Để ranh giới đó có thể thực thi, cần mô tả rõ tài sản, chủ sở hữu, môi trường, danh tính, dữ liệu, hành động, thời gian, giới hạn và bên liên quan. Hãy xác minh quyền trước khi tương tác, phân biệt tài sản đã duyệt với tài sản chưa rõ, duy trì Rules of Engagement và dừng khi phát hiện vượt phạm vi. Khi phạm vi được quản lý như một phần sống của quy trình bảo mật, tổ chức có thể kiểm thử có mục tiêu, giảm nguy cơ ảnh hưởng ngoài dự kiến và tạo bằng chứng đáng tin cậy cho quyết định gia cố.
