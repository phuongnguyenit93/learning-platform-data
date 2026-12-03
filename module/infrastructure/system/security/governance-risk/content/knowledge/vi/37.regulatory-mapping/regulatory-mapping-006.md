# Yêu cầu theo ngành

Yêu cầu theo ngành (industry-specific requirements) là các nghĩa vụ pháp lý, quy định của cơ quan quản lý, điều kiện giấy phép, tiêu chuẩn chuyên ngành và cam kết có tính ràng buộc áp dụng cho một tổ chức do lĩnh vực hoạt động, loại dịch vụ, đối tượng khách hàng, dữ liệu xử lý hoặc phạm vi địa lý của tổ chức đó. Regulatory mapping là quá trình xác định các yêu cầu có liên quan, diễn giải chúng thành nghĩa vụ cụ thể, ánh xạ tới rủi ro, chính sách, kiểm soát, chủ sở hữu và bằng chứng để tổ chức có thể thực hiện và chứng minh việc đáp ứng.

Một tổ chức hoạt động trong nhiều ngành hoặc cung cấp nhiều dịch vụ có thể chịu nhiều nhóm yêu cầu cùng lúc. Ví dụ, một nền tảng thanh toán trực tuyến có thể chịu yêu cầu liên quan đến hoạt động thanh toán, bảo vệ dữ liệu cá nhân, an toàn hệ thống thông tin, phòng chống gian lận, hợp đồng với ngân hàng đối tác và cam kết dịch vụ. Không phải mọi yêu cầu đều áp dụng cho mọi pháp nhân hoặc mọi hệ thống. Cần xác định chính xác đối tượng, hoạt động, dữ liệu, địa điểm, thời hạn và điều kiện kích hoạt của từng nghĩa vụ.

Trong module **SECURITY_GOVERNANCE_RISK**, regulatory mapping giúp doanh nghiệp kết nối yêu cầu bên ngoài với quản trị rủi ro an toàn thông tin: biết yêu cầu nào phải tuân thủ, rủi ro nào có thể phát sinh khi không đáp ứng, kiểm soát nào cần triển khai, ai chịu trách nhiệm và bằng chứng nào chứng minh việc thực hiện. Đây là cơ sở để lập kế hoạch tuân thủ, đánh giá khoảng trống, xử lý thay đổi quy định và cung cấp thông tin đáng tin cậy cho lãnh đạo, đối tác và kiểm toán.

## 1. Vì sao yêu cầu theo ngành quan trọng?

Các ngành có mô hình kinh doanh, mức độ nhạy cảm của dữ liệu, mức độ ảnh hưởng đến xã hội và rủi ro vận hành khác nhau. Vì vậy, yêu cầu quản lý thường được thiết kế theo đặc thù của ngành hoặc loại dịch vụ.

Ví dụ:

- tổ chức tài chính có thể phải đáp ứng yêu cầu về quản lý rủi ro công nghệ, tính liên tục, bảo vệ thông tin khách hàng và kiểm soát bên cung cấp dịch vụ;
- tổ chức y tế có thể phải bảo vệ hồ sơ sức khỏe, kiểm soát truy cập và bảo đảm tính sẵn sàng của hệ thống phục vụ chăm sóc;
- nhà cung cấp viễn thông có thể phải quản lý an toàn mạng, dữ liệu thuê bao và tính liên tục của dịch vụ;
- nền tảng thương mại điện tử có thể phải quản lý dữ liệu người dùng, giao dịch, gian lận và trách nhiệm với người tiêu dùng;
- nhà cung cấp dịch vụ đám mây có thể phải đáp ứng yêu cầu hợp đồng, bảo mật, khả năng phục hồi và kiểm soát truy cập của khách hàng doanh nghiệp.

Đây là các nhóm chủ đề thường gặp, không phải kết luận rằng mọi tổ chức trong ngành đều chịu cùng một điều khoản. Phạm vi thực tế phải được xác minh theo pháp nhân, giấy phép, hoạt động, loại dữ liệu, địa điểm và quy định đang có hiệu lực.

Regulatory mapping giúp:

- xác định nghĩa vụ thực sự áp dụng và tránh bỏ sót;
- phân biệt nghĩa vụ bắt buộc với tiêu chuẩn hoặc thực hành tự nguyện;
- chuyển văn bản dài thành yêu cầu có thể giao trách nhiệm và kiểm tra;
- tránh nhiều đơn vị diễn giải cùng một yêu cầu theo cách khác nhau;
- phát hiện một kiểm soát có thể đáp ứng nhiều nghĩa vụ;
- nhận diện khoảng trống, ngoại lệ và rủi ro tuân thủ;
- ưu tiên nguồn lực theo mức độ trọng yếu và thời hạn;
- theo dõi thay đổi quy định trước khi chúng ảnh hưởng hoạt động;
- tạo dấu vết có thể truy vết từ nguồn quy định đến bằng chứng thực hiện.

## 2. Phân biệt các loại nguồn yêu cầu

Không phải mọi tài liệu được gọi là “standard”, “framework” hoặc “requirement” đều có cùng tính ràng buộc. Cần ghi nhận nguồn, cơ sở áp dụng và hậu quả nếu không đáp ứng.

| Loại nguồn | Đặc điểm | Ví dụ |
|---|---|---|
| Luật và văn bản quy phạm pháp luật | Nghĩa vụ bắt buộc trong phạm vi điều chỉnh | Luật, nghị định, thông tư, quyết định quy phạm và văn bản hướng dẫn |
| Quy định/ yêu cầu của cơ quan quản lý | Nghĩa vụ hoặc hướng dẫn có tính áp dụng đối với đối tượng thuộc thẩm quyền | Quy định chuyên ngành, yêu cầu báo cáo, chỉ thị hoặc văn bản giám sát |
| Giấy phép và điều kiện hoạt động | Điều kiện mà tổ chức phải duy trì để được phép cung cấp hoạt động/dịch vụ | Điều kiện cấp phép, điều kiện kỹ thuật hoặc yêu cầu duy trì năng lực |
| Hợp đồng và SLA | Nghĩa vụ theo thỏa thuận với khách hàng, đối tác hoặc nhà cung cấp | Cam kết bảo mật, thời gian thông báo sự cố, RTO/RPO, quyền kiểm tra |
| Tiêu chuẩn/chứng nhận | Có thể tự nguyện, được hợp đồng viện dẫn hoặc trở thành yêu cầu theo cơ chế áp dụng | ISO/IEC 27001, PCI DSS hoặc tiêu chuẩn ngành khác |
| Quy tắc nghề nghiệp/hiệp hội | Yêu cầu thành viên hoặc chuẩn mực nghề nghiệp tùy cơ chế tham gia | Quy tắc nghề nghiệp, quy tắc của hiệp hội |
| Chính sách nội bộ | Quy tắc do tổ chức tự ban hành và phê duyệt | Chính sách an toàn thông tin, quy trình quản lý truy cập |
| Cam kết công khai | Cam kết với khách hàng hoặc công chúng có thể tạo nghĩa vụ theo pháp luật hoặc hợp đồng | Tuyên bố quyền riêng tư, cam kết bảo mật và mức dịch vụ |

### 2.1. Xác định tính ràng buộc

Với mỗi nguồn, cần trả lời:

- nguồn có thẩm quyền hoặc được bên có thẩm quyền ban hành không;
- tổ chức có thuộc đối tượng áp dụng không;
- văn bản có hiệu lực trong kỳ đánh giá không;
- điều khoản có bắt buộc hay chỉ khuyến nghị;
- nghĩa vụ có được đưa vào giấy phép, hợp đồng hoặc cam kết không;
- có điều kiện, ngoại lệ, ngưỡng hoặc giai đoạn chuyển tiếp không;
- cơ quan nào có thẩm quyền giải thích hoặc giám sát.

Một tiêu chuẩn kỹ thuật có thể không bắt buộc theo luật, nhưng trở thành nghĩa vụ hợp đồng nếu khách hàng yêu cầu và tổ chức cam kết thực hiện. Ngược lại, việc đạt chứng nhận không tự động chứng minh đã đáp ứng mọi nghĩa vụ pháp lý của ngành.

### 2.2. Không dùng một thứ bậc đơn giản cho mọi trường hợp

Khi hai nguồn có yêu cầu khác nhau, không nên tự động chọn nguồn có tên gọi “cao hơn” hoặc điều khoản có vẻ nghiêm ngặt hơn. Cần xác định phạm vi áp dụng, thẩm quyền, ngày hiệu lực, quan hệ giữa các văn bản, điều khoản chuyên biệt và cơ chế giải quyết xung đột. Vấn đề pháp lý chưa rõ cần được chuyển cho pháp chế hoặc chuyên gia có thẩm quyền.

## 3. Xác định yêu cầu có áp dụng cho tổ chức hay không

Một yêu cầu chỉ nên đưa vào danh mục nghĩa vụ áp dụng khi có căn cứ cho thấy tổ chức, hoạt động hoặc dữ liệu nằm trong phạm vi của yêu cầu đó. Tên ngành nghề đăng ký đơn thuần có thể chưa đủ để xác định toàn bộ nghĩa vụ.

### 3.1. Các chiều cần xem xét

| Chiều áp dụng | Câu hỏi |
|---|---|
| Pháp nhân | Pháp nhân nào cung cấp dịch vụ hoặc ký hợp đồng? |
| Vai trò | Tổ chức là bên kiểm soát dữ liệu, bên xử lý, nhà cung cấp, trung gian hay đơn vị thuê ngoài? |
| Hoạt động | Tổ chức thực hiện hoạt động nào và có cần giấy phép/đăng ký không? |
| Sản phẩm/dịch vụ | Dịch vụ nào thuộc phạm vi điều chỉnh? |
| Dữ liệu | Có xử lý dữ liệu cá nhân, dữ liệu sức khỏe, dữ liệu tài chính, dữ liệu định danh hoặc dữ liệu quan trọng không? |
| Khách hàng | Khách hàng là cá nhân, doanh nghiệp, cơ quan nhà nước hay tổ chức thuộc ngành được quản lý? |
| Địa lý | Hoạt động, dữ liệu, người dùng, máy chủ và nhà cung cấp nằm ở đâu? |
| Hệ thống | Hệ thống nào lưu trữ, truyền, xử lý hoặc quản trị dữ liệu thuộc phạm vi? |
| Quy mô/ngưỡng | Có điều kiện về số lượng người dùng, giá trị giao dịch, quy mô hoặc mức độ trọng yếu không? |
| Thời gian | Nghĩa vụ có hiệu lực từ ngày nào, có giai đoạn chuyển tiếp hoặc thời hạn báo cáo không? |

### 3.2. Xác định vai trò trong chuỗi dịch vụ

Một tổ chức có thể giữ nhiều vai trò trong cùng một chuỗi. Ví dụ, nền tảng công nghệ có thể là bên xử lý dữ liệu cho khách hàng doanh nghiệp ở một dịch vụ, nhưng lại là bên quyết định mục đích xử lý dữ liệu người dùng ở dịch vụ khác. Nghĩa vụ phải được xác định theo hoạt động và vai trò cụ thể, không gán một nhãn duy nhất cho toàn doanh nghiệp.

### 3.3. Ghi nhận lý do không áp dụng

Nếu một yêu cầu được đánh giá là không áp dụng, cần ghi:

- điều kiện áp dụng trong văn bản;
- sự kiện và bằng chứng cho thấy điều kiện không hiện hữu;
- pháp nhân, dịch vụ và kỳ được đánh giá;
- người rà soát và người phê duyệt kết luận;
- trigger khiến kết luận cần được xem xét lại.

Không nên xóa một yêu cầu khỏi danh mục chỉ vì hiện tại chưa có hoạt động liên quan. Có thể giữ trạng thái “chưa áp dụng” hoặc “chờ xác nhận” để xem xét lại khi sản phẩm, khách hàng hoặc địa bàn thay đổi.

## 4. Nguồn tra cứu và xác minh văn bản

Regulatory mapping cần dựa trên nguồn có thẩm quyền và phiên bản đúng. Bản tóm tắt trên trang tư vấn, bài viết quảng bá hoặc tài liệu đào tạo có thể hữu ích để định hướng, nhưng không nên là nguồn duy nhất để kết luận nghĩa vụ.

Nguồn cần ưu tiên tùy pháp vực:

- công báo và cơ sở dữ liệu văn bản quy phạm pháp luật chính thức;
- cổng thông tin của cơ quan lập pháp, chính phủ và bộ/ngành;
- trang của cơ quan quản lý chuyên ngành;
- cơ quan cấp phép và cơ quan giám sát;
- văn bản, quyết định hoặc hướng dẫn chính thức được gửi trực tiếp cho tổ chức;
- hợp đồng đã ký, phụ lục và SLA được phê duyệt;
- tiêu chuẩn chính thức từ tổ chức ban hành hoặc cơ chế chứng nhận;
- ý kiến pháp lý và phân tích chuyên môn được tổ chức phê duyệt.

### 4.1. Thông tin cần ghi cho mỗi nguồn

- tên và mã văn bản;
- cơ quan ban hành;
- ngày ban hành và ngày hiệu lực;
- phiên bản, lần sửa đổi hoặc văn bản thay thế;
- điều, khoản, mục hoặc đoạn liên quan;
- địa chỉ nguồn chính thức và ngày truy cập;
- tình trạng hiệu lực tại ngày đánh giá;
- quan hệ với văn bản hướng dẫn, sửa đổi hoặc chuyển tiếp;
- người xác minh và người phê duyệt diễn giải.

### 4.2. Theo dõi sửa đổi và văn bản hợp nhất

Một văn bản có thể đã được sửa đổi, bổ sung, thay thế hoặc hết hiệu lực một phần. Cần kiểm tra lịch sử và các văn bản liên quan. Bản hợp nhất có thể thuận tiện để đọc, nhưng vẫn nên lưu tham chiếu đến các văn bản ban hành và sửa đổi có thẩm quyền.

### 4.3. Xử lý ngôn ngữ và thuật ngữ

Văn bản có thể dùng thuật ngữ pháp lý hoặc kỹ thuật có ý nghĩa chuyên biệt. Không nên dịch hoặc rút gọn theo cách làm thay đổi nghĩa vụ. Nếu sử dụng bản dịch, cần ghi rõ bản gốc, nguồn dịch và người xác nhận. Các thuật ngữ như “phải”, “cần”, “được phép”, “trong thời hạn”, “trừ trường hợp” và “khi có yêu cầu” có thể tạo ra khác biệt quan trọng.

## 5. Chuyển điều khoản thành nghĩa vụ có thể kiểm chứng

Văn bản pháp lý thường chứa nhiều nội dung trong một điều khoản: đối tượng, hành động, thời hạn, điều kiện, ngoại lệ và cơ quan nhận báo cáo. Regulatory mapping cần tách nội dung thành các nghĩa vụ nguyên tử (atomic obligations) để có thể giao trách nhiệm và kiểm tra.

### 5.1. Cấu trúc một nghĩa vụ

Một nghĩa vụ có thể được diễn đạt theo cấu trúc:

**Đối tượng chịu trách nhiệm + hành động bắt buộc + đối tượng/phạm vi + điều kiện kích hoạt + thời hạn/tần suất + kết quả cần lưu hoặc báo cáo.**

Ví dụ minh họa:

“Đơn vị vận hành dịch vụ phải ghi nhận và lưu dấu vết truy cập đặc quyền đối với hệ thống thuộc phạm vi, bảo đảm có thể truy xuất khi điều tra và lưu theo thời hạn được quy định.”

Khi tách nghĩa vụ, cần xác định:

- ai phải thực hiện;
- phải làm gì;
- áp dụng với tài sản, dữ liệu hoặc hoạt động nào;
- khi nào hoặc với tần suất nào;
- thời hạn hoàn thành;
- ngoại lệ và điều kiện;
- phải thông báo cho ai;
- cần lưu bằng chứng gì.

### 5.2. Tách nghĩa vụ dài thành nhiều yêu cầu

Một điều khoản có thể đồng thời yêu cầu kiểm soát truy cập, lưu log, thông báo sự cố và bảo toàn hồ sơ. Không nên tạo một dòng chung “tuân thủ điều khoản X” nếu các nội dung có chủ sở hữu, kiểm soát và bằng chứng khác nhau.

Mỗi nghĩa vụ cần giữ tham chiếu về điều khoản gốc để người đọc có thể quay lại văn bản và hiểu ngữ cảnh đầy đủ.

### 5.3. Viết yêu cầu kiểm chứng được

Yêu cầu cần đủ cụ thể để xác định bằng chứng đạt hay không đạt. Tránh các mô tả chung như “bảo đảm an toàn phù hợp” nếu không chỉ ra kết quả hoặc tiêu chí cần kiểm tra.

Ví dụ:

| Mô tả chưa đủ rõ | Cách diễn đạt có thể kiểm tra |
|---|---|
| Quản lý truy cập an toàn | Quyền truy cập vào hệ thống thuộc phạm vi phải được cấp theo phê duyệt, giới hạn theo nhiệm vụ và rà soát theo tần suất đã xác định |
| Bảo vệ dữ liệu | Dữ liệu thuộc nhóm phân loại xác định phải được bảo vệ trong quá trình lưu trữ/truyền theo biện pháp được phê duyệt |
| Ứng phó sự cố kịp thời | Sự cố thuộc ngưỡng thông báo phải được phân loại, báo cáo tới đúng đầu mối trong thời hạn áp dụng |
| Quản lý nhà cung cấp | Nhà cung cấp có quyền truy cập hoặc xử lý dữ liệu thuộc phạm vi phải được thẩm định, phê duyệt và giám sát theo mức rủi ro |

Không được tự đặt thời hạn, ngưỡng hoặc biện pháp kỹ thuật rồi gắn chúng là yêu cầu của văn bản nếu nguồn không quy định. Nếu tổ chức tự đặt tiêu chí nội bộ để chứng minh nghĩa vụ, phải phân biệt tiêu chí triển khai nội bộ với câu chữ của nghĩa vụ gốc.

## 6. Regulatory mapping từ nguồn đến bằng chứng

Một bản đồ đầy đủ cần cho phép truy vết theo cả hai chiều: từ điều khoản đến kiểm soát và bằng chứng, cũng như từ một kiểm soát đến các nghĩa vụ mà nó hỗ trợ.

~~~mermaid
flowchart TD
    A[Nguồn pháp lý / hợp đồng / tiêu chuẩn] --> B[Điều khoản và phạm vi áp dụng]
    B --> C[Nghĩa vụ nguyên tử]
    C --> D[Pháp nhân / dịch vụ / tài sản liên quan]
    D --> E[Rủi ro nếu không đáp ứng]
    E --> F[Mục tiêu và kiểm soát]
    F --> G[Chủ sở hữu và quy trình]
    G --> H[Bằng chứng và phương pháp kiểm tra]
    H --> I[Đánh giá trạng thái / khoảng trống]
    I --> J[Hành động, thời hạn và giám sát]
    J --> K[Rà soát khi quy định thay đổi]
    K --> B
~~~

### 6.1. Ánh xạ nghĩa vụ với rủi ro

Với mỗi nghĩa vụ, xác định điều gì có thể xảy ra nếu không đáp ứng:

- bị xử phạt hoặc hạn chế hoạt động;
- mất giấy phép hoặc không đáp ứng điều kiện kinh doanh;
- vi phạm hợp đồng hoặc SLA;
- lộ, mất hoặc xử lý sai dữ liệu;
- gián đoạn dịch vụ;
- khiếu nại, tranh chấp hoặc mất niềm tin;
- phát sinh chi phí điều tra, khắc phục và báo cáo;
- ảnh hưởng đến khách hàng, đối tác hoặc bên liên quan.

Rủi ro cần phản ánh bối cảnh và mức độ thực tế, không chỉ ghi lại tên điều khoản. Một nghĩa vụ có thể tạo nhiều kịch bản rủi ro, và một kịch bản rủi ro có thể liên quan nhiều nghĩa vụ.

### 6.2. Ánh xạ nghĩa vụ với kiểm soát

Một kiểm soát có thể hỗ trợ nhiều nghĩa vụ. Ví dụ, quản lý định danh có thể hỗ trợ yêu cầu về hạn chế truy cập, trách nhiệm giải trình, bảo vệ dữ liệu và quản lý truy cập nhà cung cấp. Ngược lại, một nghĩa vụ có thể cần nhiều kiểm soát phối hợp như chính sách, cấu hình kỹ thuật, phê duyệt, giám sát và xử lý ngoại lệ.

Không nên đánh dấu “được đáp ứng” chỉ vì tên kiểm soát nghe giống tên nghĩa vụ. Cần kiểm tra nội dung, phạm vi, chủ sở hữu và hiệu lực thực tế của kiểm soát.

### 6.3. Ánh xạ kiểm soát với bằng chứng

Với từng kiểm soát, xác định:

- bằng chứng thiết kế;
- bằng chứng triển khai;
- bằng chứng vận hành trong kỳ;
- nguồn tạo và chủ sở hữu;
- phạm vi, thời gian và phương pháp lấy mẫu;
- tiêu chí đánh giá và người rà soát;
- nơi lưu và thời hạn giữ.

Một chính sách có thể chứng minh yêu cầu được ban hành, nhưng không tự chứng minh nhân viên thực hiện. Một ảnh chụp cấu hình tại một thời điểm không chứng minh kiểm soát duy trì trong cả kỳ.

## 7. Bản đồ nghĩa vụ và sổ đăng ký regulatory obligations

Tổ chức nên duy trì một nguồn dữ liệu có cấu trúc để quản lý nghĩa vụ. Tên gọi có thể là Regulatory Obligations Register, Compliance Obligations Register hoặc Legal and Regulatory Register.

### 7.1. Các trường dữ liệu nên có

| Trường | Nội dung |
|---|---|
| Obligation ID | Mã định danh duy nhất |
| Source ID | Mã nguồn pháp lý, hợp đồng hoặc tiêu chuẩn |
| Source title | Tên văn bản và cơ quan ban hành |
| Version/status | Phiên bản và tình trạng hiệu lực |
| Clause reference | Điều, khoản, mục hoặc đoạn |
| Obligation text | Nội dung nghĩa vụ đã diễn giải |
| Binding nature | Bắt buộc, hợp đồng, tiêu chuẩn tự nguyện hoặc chính sách nội bộ |
| Applicability rationale | Lý do áp dụng hoặc không áp dụng |
| Legal entity | Pháp nhân chịu nghĩa vụ |
| Business/service | Hoạt động, sản phẩm hoặc dịch vụ |
| Data/system | Dữ liệu, hệ thống và tài sản liên quan |
| Jurisdiction | Pháp vực, địa điểm hoặc thị trường |
| Effective date | Ngày bắt đầu hiệu lực |
| Deadline/frequency | Thời hạn, chu kỳ hoặc trigger |
| Risk ID | Rủi ro liên quan |
| Control ID | Kiểm soát hỗ trợ đáp ứng |
| Control owner | Người chịu trách nhiệm kiểm soát |
| Evidence reference | Bằng chứng và vị trí lưu |
| Status | Trạng thái đánh giá đáp ứng |
| Gap/action | Khoảng trống, hành động và thời hạn |
| Reviewer/approver | Người rà soát và phê duyệt diễn giải |
| Last reviewed/next review | Ngày rà soát và ngày kế tiếp |

### 7.2. Trạng thái áp dụng và tuân thủ

Nên tách trạng thái áp dụng khỏi trạng thái đáp ứng. Ví dụ:

**Trạng thái áp dụng**

- Applicable: đã xác định áp dụng;
- Not applicable: có căn cứ xác định không áp dụng;
- Pending assessment: đang xác minh phạm vi;
- Trigger-based: chỉ áp dụng khi điều kiện hoặc sự kiện xác định xảy ra.

**Trạng thái đáp ứng**

- Compliant: có bằng chứng đủ và phù hợp cho phạm vi được đánh giá;
- Partially compliant: một phần yêu cầu được đáp ứng, còn khoảng trống;
- Non-compliant: có bằng chứng về việc không đáp ứng;
- Not assessed: chưa thực hiện đánh giá;
- Evidence insufficient: chưa đủ bằng chứng để kết luận;
- Remediation in progress: đang triển khai hành động khắc phục.

“Chưa có bằng chứng” không đồng nghĩa “không tuân thủ” trong mọi trường hợp, nhưng cũng không thể được coi là “đã tuân thủ”. Cần ghi chính xác mức độ chưa chắc chắn và hành động xác minh.

### 7.3. Mẫu một bản ghi nghĩa vụ

~~~text
Obligation ID:
Source ID / tên văn bản:
Cơ quan ban hành:
Phiên bản / tình trạng hiệu lực:
Điều khoản tham chiếu:
Nội dung nghĩa vụ:
Tính ràng buộc:
Pháp nhân / vai trò:
Hoạt động / dịch vụ:
Dữ liệu / hệ thống:
Pháp vực / địa điểm:
Lý do áp dụng:
Ngày hiệu lực:
Thời hạn / tần suất / trigger:
Risk ID:
Control ID:
Control owner:
Evidence reference:
Trạng thái áp dụng:
Trạng thái đáp ứng:
Khoảng trống:
Hành động / người phụ trách / hạn hoàn thành:
Người rà soát / phê duyệt:
Ngày rà soát gần nhất / kế tiếp:
~~~

## 8. Yêu cầu theo một số nhóm ngành

Các ví dụ dưới đây mô tả nhóm chủ đề thường cần kiểm tra khi mapping. Chúng không phải danh sách đầy đủ và không khẳng định mọi tổ chức trong ngành đều chịu cùng một quy định. Cần xác minh theo pháp vực, giấy phép, dịch vụ, dữ liệu và mô hình hoạt động.

### 8.1. Tài chính, ngân hàng và thanh toán

Các chủ đề thường cần xem xét:

- quản trị rủi ro công nghệ và an toàn thông tin;
- quản lý truy cập và tài khoản đặc quyền;
- bảo vệ dữ liệu khách hàng và bí mật nghiệp vụ;
- quản lý thuê ngoài và nhà cung cấp công nghệ;
- quản lý sự cố, báo cáo và phối hợp với cơ quan quản lý;
- tính liên tục, dự phòng và phục hồi;
- kiểm soát giao dịch, gian lận và tính toàn vẹn dữ liệu;
- lưu trữ hồ sơ và khả năng truy xuất;
- phân tách nhiệm vụ và kiểm soát thay đổi.

Với hoạt động thanh toán thẻ, có thể phát sinh tiêu chuẩn ngành hoặc yêu cầu hợp đồng liên quan đến bảo vệ dữ liệu thẻ. Phạm vi áp dụng phụ thuộc vai trò trong chuỗi thanh toán, loại dữ liệu được xử lý và điều khoản với tổ chức thanh toán.

### 8.2. Y tế và chăm sóc sức khỏe

Các chủ đề thường cần xem xét:

- bảo mật và quyền riêng tư của hồ sơ sức khỏe;
- xác thực danh tính người bệnh và người hành nghề;
- phân quyền theo vai trò và nhu cầu chăm sóc;
- ghi nhận truy cập và thay đổi hồ sơ;
- tính toàn vẹn và khả năng sẵn sàng của dữ liệu lâm sàng;
- chia sẻ dữ liệu giữa cơ sở y tế và đối tác;
- quản lý thiết bị y tế kết nối và phần mềm chuyên dụng;
- sao lưu, phục hồi và duy trì hoạt động chăm sóc;
- lưu trữ, hủy và cung cấp hồ sơ theo nghĩa vụ áp dụng.

Một cơ sở y tế có thể đồng thời chịu yêu cầu về dữ liệu cá nhân, hồ sơ chuyên môn, thiết bị y tế, giấy phép hoạt động và hợp đồng với nhà cung cấp. Cần ánh xạ theo từng loại hoạt động và dữ liệu.

### 8.3. Viễn thông và dịch vụ mạng

Các chủ đề thường cần xem xét:

- bảo vệ hạ tầng mạng và hệ thống điều khiển;
- quản lý dữ liệu thuê bao và dữ liệu định vị;
- quản lý truy cập và hoạt động của nhân viên kỹ thuật;
- giám sát, phát hiện và ứng phó sự cố;
- tính liên tục và khả năng phục hồi mạng;
- quản lý thay đổi cấu hình và thiết bị;
- quản lý kết nối liên mạng và bên cung cấp;
- nghĩa vụ thông báo, lưu trữ hoặc phối hợp theo quy định áp dụng.

### 8.4. Thương mại điện tử, nền tảng số và dịch vụ trực tuyến

Các chủ đề thường cần xem xét:

- thông tin minh bạch về dịch vụ và điều khoản;
- bảo vệ dữ liệu người dùng;
- bảo vệ tài khoản, giao dịch và chống gian lận;
- xử lý khiếu nại và yêu cầu của người dùng;
- quản lý nhà bán hàng, đối tác và tích hợp;
- lưu vết giao dịch và thay đổi;
- kiểm soát quảng cáo, nội dung hoặc chức năng nền tảng nếu thuộc phạm vi điều chỉnh;
- xử lý sự cố và thông báo theo nghĩa vụ áp dụng.

### 8.5. Đám mây, trung tâm dữ liệu và dịch vụ CNTT

Các chủ đề thường cần xem xét:

- phân định trách nhiệm giữa nhà cung cấp và khách hàng;
- kiểm soát truy cập quản trị và phân tách tenant;
- bảo vệ dữ liệu khi lưu trữ, truyền và xử lý;
- vị trí dữ liệu và chuyển dữ liệu qua biên giới nếu có;
- quản lý nhà thầu phụ và chuỗi cung ứng;
- logging, monitoring và thông báo sự cố;
- backup, disaster recovery và tính liên tục;
- quyền kiểm toán, cung cấp bằng chứng và hỗ trợ điều tra;
- xuất dữ liệu, xóa dữ liệu và thoát dịch vụ.

### 8.6. Hạ tầng trọng yếu và sản xuất công nghiệp

Các chủ đề thường cần xem xét:

- an toàn hệ thống điều khiển công nghiệp và OT;
- phân đoạn IT/OT và quản lý truy cập từ xa;
- quản lý thay đổi, bản vá và thiết bị cũ;
- an toàn vận hành và khả năng duy trì hoạt động;
- quản lý nhà cung cấp bảo trì và thiết bị kết nối;
- phát hiện, ứng phó và phục hồi;
- kiểm soát truy cập vật lý và môi trường;
- phối hợp giữa an toàn thông tin, an toàn lao động và vận hành.

## 9. Xử lý khi nhiều yêu cầu cùng áp dụng

Một dịch vụ có thể chịu nhiều nghĩa vụ từ luật, cơ quan quản lý, hợp đồng và tiêu chuẩn. Cần xác định quan hệ giữa chúng thay vì tạo các danh sách độc lập không liên kết.

### 9.1. Một kiểm soát đáp ứng nhiều nghĩa vụ

Ví dụ, một quy trình quản lý truy cập có thể hỗ trợ nhiều yêu cầu về bảo vệ dữ liệu, trách nhiệm giải trình, quản lý nhà cung cấp và bảo mật hệ thống. Có thể ánh xạ một Control ID tới nhiều Obligation ID, nhưng cần xác minh kiểm soát đáp ứng đủ phạm vi và điều kiện của từng nghĩa vụ.

### 9.2. Một nghĩa vụ cần nhiều kiểm soát

Yêu cầu về quản lý sự cố có thể cần:

- chính sách và phân loại sự cố;
- công cụ phát hiện và ghi nhận;
- quy trình điều phối và escalation;
- đầu mối pháp chế/tuân thủ;
- quy trình thông báo;
- bảo toàn bằng chứng;
- diễn tập và rà soát sau sự cố.

Không nên gán một kiểm soát đơn lẻ là đáp ứng toàn bộ nghĩa vụ nếu các thành phần khác chưa được triển khai.

### 9.3. Yêu cầu khác nhau hoặc có vẻ mâu thuẫn

Khi hai yêu cầu có thời hạn, phạm vi hoặc cách xử lý khác nhau:

1. xác minh cả hai nguồn và tình trạng hiệu lực;
2. kiểm tra chúng có áp dụng cho cùng pháp nhân, hoạt động và dữ liệu không;
3. xác định yêu cầu nào là bắt buộc, hợp đồng hay tự nguyện;
4. xem xét điều khoản chuyên biệt, ngoại lệ và chuyển tiếp;
5. xác định có thể đáp ứng đồng thời hay không;
6. tham vấn pháp chế hoặc chuyên gia có thẩm quyền;
7. ghi kết luận, căn cứ và người phê duyệt.

Không tự ý chọn yêu cầu ít nghiêm ngặt hơn để giảm chi phí. Cũng không tự động áp dụng cách hiểu nghiêm ngặt nhất nếu cách hiểu đó làm thay đổi nghĩa vụ pháp lý hoặc tạo xung đột với yêu cầu khác.

### 9.4. Tránh nhân bản kiểm soát

Nếu nhiều nghĩa vụ cùng được đáp ứng bằng một kiểm soát, nên duy trì một mô tả kiểm soát chuẩn và liên kết tới các nghĩa vụ. Điều này giúp giảm trùng lặp, nhưng không làm mất yêu cầu bằng chứng hoặc tiêu chí riêng cho từng nghĩa vụ.

## 10. Đánh giá khoảng trống tuân thủ

Sau khi mapping, tổ chức cần đánh giá mức độ đáp ứng theo từng nghĩa vụ. Đánh giá nên dựa trên bằng chứng, không chỉ dựa trên tự xác nhận của chủ sở hữu.

### 10.1. Các câu hỏi đánh giá

- nghĩa vụ có được hiểu đúng và áp dụng đúng không;
- chính sách/quy trình đã phản ánh yêu cầu chưa;
- kiểm soát có được thiết kế phù hợp không;
- kiểm soát đã triển khai trên toàn phạm vi chưa;
- kiểm soát có vận hành trong kỳ không;
- bằng chứng có đầy đủ, phù hợp và truy vết được không;
- ngoại lệ có được phê duyệt và theo dõi không;
- có nghĩa vụ báo cáo hoặc thời hạn chưa đáp ứng không;
- nhà cung cấp và các bên liên quan đã được xem xét chưa.

### 10.2. Phân loại khoảng trống

| Loại khoảng trống | Mô tả | Ví dụ |
|---|---|---|
| No control | Chưa có kiểm soát hỗ trợ nghĩa vụ | Chưa có quy trình xử lý yêu cầu dữ liệu |
| Design gap | Có kiểm soát nhưng thiết kế không bao phủ yêu cầu | Quy trình chỉ áp dụng cho nhân viên, không gồm nhà cung cấp |
| Implementation gap | Thiết kế phù hợp nhưng chưa triển khai đủ | Chưa cấu hình log cho một số hệ thống thuộc phạm vi |
| Operating gap | Đã triển khai nhưng không vận hành nhất quán | Rà soát quyền bị bỏ qua trong một số kỳ |
| Evidence gap | Chưa có bằng chứng đủ để kết luận | Không lưu hồ sơ phê duyệt hoặc kết quả kiểm thử |
| Ownership gap | Không có chủ sở hữu rõ | Không xác định đơn vị chịu trách nhiệm báo cáo |
| Change gap | Chưa cập nhật theo quy định mới | Quy trình vẫn dùng thời hạn cũ sau khi yêu cầu thay đổi |

### 10.3. Xếp ưu tiên

Ưu tiên xử lý có thể xem xét:

- mức độ bắt buộc và hậu quả pháp lý;
- thời hạn hoặc ngày hiệu lực;
- mức độ ảnh hưởng đến dữ liệu và dịch vụ;
- khả năng xảy ra và mức độ tác động;
- số lượng pháp nhân, khách hàng và hệ thống bị ảnh hưởng;
- khả năng lan truyền hoặc tập trung;
- mức độ thiếu kiểm soát và thời gian tồn tại;
- độ tin cậy của bằng chứng và mức bất định;
- năng lực, thời gian và chi phí xử lý.

Không nên chỉ ưu tiên theo điểm rủi ro định tính. Một nghĩa vụ báo cáo có thời hạn cố định có thể cần xử lý ngay cả khi mức rủi ro kỹ thuật được đánh giá thấp.

## 11. Quản trị thay đổi quy định

Regulatory mapping không phải hoạt động làm một lần rồi kết thúc. Văn bản mới, sửa đổi, hướng dẫn, quyết định giám sát, thay đổi giấy phép hoặc hợp đồng có thể làm thay đổi nghĩa vụ.

### 11.1. Nguồn phát hiện thay đổi

- theo dõi công báo và cổng thông tin cơ quan ban hành;
- đăng ký nhận thông báo từ cơ quan quản lý;
- cập nhật từ hiệp hội ngành nghề;
- tư vấn pháp lý và đơn vị chuyên môn;
- thông báo từ khách hàng, ngân hàng đối tác hoặc nhà cung cấp;
- rà soát hợp đồng và gia hạn dịch vụ;
- kiểm toán, thanh tra và yêu cầu của cơ quan quản lý;
- thay đổi mô hình kinh doanh, sản phẩm, dữ liệu hoặc địa bàn.

### 11.2. Quy trình quản lý thay đổi

~~~mermaid
flowchart TD
    A[Phát hiện văn bản/thay đổi] --> B[Xác minh nguồn và hiệu lực]
    B --> C[Phân tích đối tượng và phạm vi áp dụng]
    C --> D[Tách nghĩa vụ và thời hạn]
    D --> E[Đánh giá tác động tới rủi ro/kiểm soát]
    E --> F[Phân công chủ sở hữu và kế hoạch]
    F --> G[Triển khai và thu thập bằng chứng]
    G --> H[Kiểm tra mức đáp ứng]
    H --> I[Cập nhật register và báo cáo]
    I --> J[Theo dõi thay đổi tiếp theo]
~~~

### 11.3. Quản lý thời hạn

Với mỗi thay đổi, cần ghi:

- ngày ban hành;
- ngày có hiệu lực;
- thời hạn chuyển tiếp;
- thời hạn phải hoàn thành hành động;
- ngày phải báo cáo hoặc thông báo;
- ngày rà soát nội bộ;
- phụ thuộc cần hoàn tất trước đó.

Nếu quy định có hiệu lực trong tương lai, tổ chức vẫn cần lập kế hoạch sớm để tránh đến ngày hiệu lực mới phát hiện chưa sẵn sàng.

### 11.4. Đánh giá tác động

Khi thay đổi quy định, cần xác định điều khoản nào mới, bị sửa, bị bãi bỏ hoặc thay thế; pháp nhân và dịch vụ nào chịu ảnh hưởng; chính sách, hệ thống, hợp đồng, đào tạo và bằng chứng nào cần cập nhật. Không nên chỉ gửi thông báo chung mà không xác định người chịu trách nhiệm và hành động cụ thể.

## 12. Vai trò và trách nhiệm trong regulatory mapping

| Vai trò | Trách nhiệm |
|---|---|
| Hội đồng quản trị/ban điều hành | Thiết lập kỳ vọng tuân thủ, giám sát rủi ro và phân bổ nguồn lực |
| Legal/Pháp chế | Xác minh nguồn, diễn giải pháp lý, đánh giá phạm vi và tư vấn xung đột |
| Compliance | Duy trì nghĩa vụ, theo dõi thay đổi, điều phối đánh giá và báo cáo |
| CISO/an toàn thông tin | Ánh xạ nghĩa vụ an toàn thông tin vào chính sách, kiểm soát và bằng chứng |
| Risk management/GRC | Liên kết nghĩa vụ với risk register, appetite, treatment và tổng hợp |
| Chủ sở hữu nghiệp vụ/dịch vụ | Xác nhận hoạt động, dữ liệu, khách hàng và phạm vi áp dụng |
| Chủ sở hữu kiểm soát | Thiết kế, vận hành và cung cấp bằng chứng kiểm soát |
| Mua sắm/quản lý nhà cung cấp | Đưa nghĩa vụ vào hợp đồng và giám sát bên thứ ba |
| Nhân sự/đào tạo | Triển khai đào tạo và ghi nhận nhận thức theo vai trò |
| Internal audit | Đánh giá độc lập tính đầy đủ và hiệu quả của quy trình mapping/tuân thủ |
| External auditor/assessor | Đánh giá theo phạm vi, tiêu chí và thỏa thuận độc lập |

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng cần phân biệt người diễn giải pháp lý, người sở hữu kiểm soát, người xác nhận bằng chứng và người phê duyệt rủi ro.

### 12.1. RACI tham khảo

| Hoạt động | Legal | Compliance/GRC | CISO | Business owner | Control owner | Internal audit |
|---|---|---|---|---|---|---|
| Xác minh nguồn và diễn giải | A/R | C | C | I | I | I |
| Xác định phạm vi áp dụng | A | R | C | C | I | I |
| Tách nghĩa vụ và duy trì register | C | A/R | C | C | I | I |
| Ánh xạ kiểm soát an toàn thông tin | C | C | A/R | C | R | I |
| Triển khai kiểm soát | I | C | C | A | R | I |
| Cung cấp bằng chứng | I | C | C | A | R | I |
| Đánh giá tuân thủ | C | A/R | R | C | C | I |
| Đánh giá độc lập | I | I | I | I | I | A/R |

RACI chỉ là ví dụ. Tổ chức cần điều chỉnh theo cơ cấu, điều lệ, phân quyền và yêu cầu pháp luật.

## 13. Regulatory mapping với bên thứ ba và chuỗi cung ứng

Một số nghĩa vụ của tổ chức có thể liên quan đến hoạt động được thuê ngoài. Thuê ngoài không tự động loại bỏ trách nhiệm của tổ chức đối với khách hàng, dữ liệu hoặc cơ quan quản lý.

Khi mapping nhà cung cấp, cần xác định:

- dịch vụ nào được thuê ngoài và dữ liệu nào được xử lý;
- vai trò của nhà cung cấp và nhà thầu phụ;
- yêu cầu nào phải được đưa vào hợp đồng;
- quyền kiểm tra, nhận báo cáo và yêu cầu bằng chứng;
- thời hạn thông báo sự cố và phối hợp điều tra;
- vị trí lưu trữ và chuyển dữ liệu;
- yêu cầu về truy cập, mã hóa, lưu trữ và xóa dữ liệu;
- khả năng liên tục và phục hồi;
- nghĩa vụ hỗ trợ khi cơ quan quản lý hoặc khách hàng yêu cầu;
- điều kiện chấm dứt, chuyển giao và xóa dữ liệu.

### 13.1. Phân biệt nghĩa vụ của tổ chức và nghĩa vụ hợp đồng của nhà cung cấp

Một điều khoản pháp lý có thể yêu cầu tổ chức kiểm soát việc thuê ngoài. Tổ chức có thể chuyển một số yêu cầu vận hành sang hợp đồng với nhà cung cấp, nhưng vẫn phải giám sát việc thực hiện và đánh giá rủi ro còn lại. Cần thể hiện rõ:

- nghĩa vụ gốc của tổ chức;
- nghĩa vụ được chuyển thành điều khoản hợp đồng;
- bằng chứng nhà cung cấp cần cung cấp;
- kiểm soát mà tổ chức vẫn phải thực hiện;
- trách nhiệm khi nhà cung cấp không đáp ứng.

### 13.2. Kiểm tra báo cáo bảo đảm của nhà cung cấp

Chứng nhận hoặc báo cáo SOC có thể hỗ trợ đánh giá một số kiểm soát, nhưng cần kiểm tra dịch vụ, địa điểm, kỳ, ngoại lệ, nhà thầu phụ và các kiểm soát bổ sung mà khách hàng phải tự triển khai. Không nên coi chứng nhận của nhà cung cấp là bằng chứng rằng mọi nghĩa vụ của tổ chức đã được đáp ứng.

## 14. Liên kết regulatory mapping với risk appetite và risk treatment

Nghĩa vụ bắt buộc có ảnh hưởng đến cách tổ chức lựa chọn treatment. Một rủi ro có thể được đánh giá thấp về khả năng xảy ra nhưng vẫn liên quan đến một yêu cầu phải đáp ứng.

### 14.1. Nghĩa vụ bắt buộc không phải tùy chọn theo appetite

Risk appetite giúp tổ chức xác định mức rủi ro sẵn sàng chấp nhận. Nó không tự cho phép bỏ qua luật, điều kiện giấy phép hoặc nghĩa vụ hợp đồng bắt buộc. Nếu kiểm soát chưa đáp ứng yêu cầu, tổ chức cần khắc phục hoặc xử lý theo cơ chế hợp lệ, không thể chỉ ký risk acceptance để biến nghĩa vụ thành tùy chọn.

### 14.2. Xử lý khoảng trống

Kế hoạch xử lý cần có:

- nghĩa vụ và điều khoản liên quan;
- khoảng trống cụ thể;
- rủi ro và tác động;
- biện pháp khắc phục;
- biện pháp tạm thời nếu cần;
- người chịu trách nhiệm;
- nguồn lực và thời hạn;
- bằng chứng hoàn thành;
- người xác minh và người phê duyệt.

Nếu chưa thể đáp ứng đúng hạn, cần tham vấn pháp chế/compliance để xác định nghĩa vụ thông báo, cơ chế gia hạn hoặc phương án được pháp luật cho phép. Không tự giả định rằng cơ quan quản lý sẽ chấp nhận việc chậm trễ.

### 14.3. Ưu tiên khi có nhiều nghĩa vụ

Ưu tiên có thể xét thời hạn, mức độ bắt buộc, hậu quả, phạm vi ảnh hưởng, mức rủi ro, phụ thuộc và thời gian triển khai. Nghĩa vụ có thời hạn báo cáo cố định hoặc điều kiện giấy phép có thể cần hành động trước các cải tiến tự nguyện khác.

## 15. Ví dụ: mapping yêu cầu theo ngành cho nền tảng thanh toán trực tuyến

Một doanh nghiệp cung cấp nền tảng thanh toán trực tuyến, tích hợp với ngân hàng và đối tác xử lý giao dịch. Nền tảng lưu một số thông tin khách hàng, xử lý dữ liệu giao dịch và có nhà cung cấp hạ tầng đám mây.

### 15.1. Xác định phạm vi

Nhóm mapping trước hết cần làm rõ:

- pháp nhân nào cung cấp dịch vụ và ký hợp đồng;
- vai trò của doanh nghiệp trong chuỗi thanh toán;
- giấy phép hoặc điều kiện hoạt động liên quan;
- dữ liệu khách hàng và dữ liệu giao dịch được xử lý;
- hệ thống, môi trường và nhà cung cấp thuộc phạm vi;
- thị trường và địa điểm hoạt động;
- đối tác nào đặt thêm yêu cầu theo hợp đồng.

### 15.2. Nhóm yêu cầu minh họa

| Nhóm yêu cầu | Nội dung cần xác minh | Kiểm soát có thể liên quan |
|---|---|---|
| Quản lý rủi ro công nghệ | Yêu cầu quản trị, đánh giá rủi ro và giám sát hệ thống | Risk assessment, risk register, báo cáo lãnh đạo |
| Bảo vệ dữ liệu | Nghĩa vụ xử lý, truy cập, lưu trữ và bảo vệ dữ liệu thuộc phạm vi | Phân loại dữ liệu, mã hóa, IAM, logging |
| Hoạt động thanh toán | Yêu cầu theo vai trò và giấy phép trong chuỗi thanh toán | Kiểm soát giao dịch, phân tách nhiệm vụ, đối soát |
| Quản lý sự cố | Điều kiện, đầu mối và thời hạn báo cáo | Incident response, escalation, evidence preservation |
| Thuê ngoài | Yêu cầu quản lý nhà cung cấp và nhà thầu phụ | Due diligence, hợp đồng, giám sát, exit plan |
| Tính liên tục | Yêu cầu về khả năng duy trì và phục hồi dịch vụ | Backup, DR, BCP, diễn tập |
| Cam kết đối tác | SLA, thời hạn thông báo và quyền kiểm tra | Contract register, monitoring, audit evidence |

Các nhóm này chỉ là hướng phân tích. Nhóm pháp chế phải xác định văn bản, điều khoản và phạm vi áp dụng thực tế trước khi ghi thành nghĩa vụ.

### 15.3. Ví dụ một bản ghi mapping

Giả sử hợp đồng với đối tác yêu cầu doanh nghiệp thông báo sự cố ảnh hưởng dữ liệu giao dịch trong thời hạn đã thỏa thuận. Bản ghi có thể gồm:

- Source: hợp đồng dịch vụ đã ký và phụ lục bảo mật;
- Clause: điều khoản thông báo sự cố;
- Obligation: đơn vị chịu trách nhiệm phải đánh giá sự kiện theo định nghĩa hợp đồng và gửi thông báo tới đầu mối đối tác trong thời hạn quy định;
- Applicability: pháp nhân cung cấp nền tảng và các hệ thống xử lý giao dịch;
- Risk: chậm thông báo có thể vi phạm hợp đồng, làm chậm phối hợp ứng cứu và phát sinh tranh chấp;
- Controls: quy trình phân loại sự cố, đầu mối trực, escalation, phê duyệt thông báo;
- Evidence: timeline sự cố, ticket, quyết định phân loại, bản ghi gửi thông báo và xác nhận tiếp nhận;
- Owner: incident manager và đầu mối hợp đồng;
- Status: đánh giá theo hồ sơ sự cố và kiểm thử quy trình.

### 15.4. Kiểm tra hiệu lực

Nhóm không nên chỉ kiểm tra rằng hợp đồng đã được lưu. Cần xác minh đầu mối liên hệ còn hiệu lực, quy trình phân loại có nhận diện đúng sự kiện thuộc phạm vi, người trực có thể truy cập thông tin và quy trình đã được diễn tập. Nếu có sự cố thực tế trong kỳ, có thể kiểm tra timeline và bằng chứng thông báo theo phạm vi được phép.

## 16. Ví dụ: yêu cầu dữ liệu trong dịch vụ y tế số

Một nền tảng đặt lịch và tư vấn y tế trực tuyến xử lý thông tin tài khoản, lịch hẹn và một số dữ liệu sức khỏe do người dùng cung cấp. Dịch vụ sử dụng nhà cung cấp lưu trữ và dịch vụ gửi thông báo.

Các câu hỏi mapping:

- tổ chức giữ vai trò gì đối với từng hoạt động xử lý dữ liệu;
- dữ liệu nào được phân loại là dữ liệu sức khỏe hoặc dữ liệu nhạy cảm theo quy định áp dụng;
- có căn cứ và thông báo phù hợp cho hoạt động xử lý không;
- ai được truy cập và có ghi nhận truy cập không;
- dữ liệu được lưu ở đâu và có chuyển qua biên giới không;
- nhà cung cấp và nhà thầu phụ xử lý dữ liệu theo điều khoản nào;
- khi có sự cố, ai phân loại và xác định nghĩa vụ thông báo;
- dữ liệu được lưu, xuất và xóa theo yêu cầu nào;
- bằng chứng nào chứng minh kiểm soát đã vận hành.

Một chính sách quyền riêng tư công khai không tự chứng minh mọi hoạt động xử lý đều phù hợp. Cần ánh xạ từng mục đích, loại dữ liệu, bên nhận, thời hạn lưu và kiểm soát thực tế.

## 17. Theo dõi chỉ số và báo cáo regulatory mapping

Lãnh đạo cần biết không chỉ số lượng nghĩa vụ mà cả tình trạng áp dụng, mức độ đáp ứng, khoảng trống và nghĩa vụ sắp đến hạn.

| Chỉ số | Ý nghĩa |
|---|---|
| Applicable obligations | Số nghĩa vụ đã xác định áp dụng |
| Applicability pending | Số nghĩa vụ còn chờ xác minh phạm vi |
| Mapping coverage | Tỷ lệ nghĩa vụ đã liên kết với rủi ro, kiểm soát và chủ sở hữu |
| Evidence coverage | Tỷ lệ nghĩa vụ có tham chiếu bằng chứng phù hợp |
| Compliance status | Phân bố compliant, partial, non-compliant, not assessed và evidence insufficient |
| Open gaps | Số khoảng trống chưa khắc phục theo mức độ |
| Overdue actions | Số hành động quá hạn |
| Upcoming deadlines | Số nghĩa vụ có thời hạn trong khoảng thời gian tới |
| Regulatory change lead time | Thời gian từ phát hiện thay đổi đến đánh giá tác động |
| Review freshness | Tỷ lệ nghĩa vụ được rà soát đúng chu kỳ |
| Third-party coverage | Tỷ lệ nhà cung cấp trọng yếu được mapping nghĩa vụ liên quan |

Không nên dùng tỷ lệ “compliant” đơn lẻ làm bằng chứng chắc chắn rằng tổ chức tuân thủ. Chỉ số cần đi kèm phạm vi, mẫu, chất lượng bằng chứng, mức độ trọng yếu và giới hạn đánh giá.

### 17.1. Nội dung báo cáo quản trị

Báo cáo định kỳ có thể nêu:

- thay đổi quy định mới và tác động;
- nghĩa vụ trọng yếu và chủ sở hữu;
- trạng thái đáp ứng theo ngành, pháp nhân và dịch vụ;
- khoảng trống có rủi ro cao hoặc thời hạn gần;
- hành động quá hạn và lý do;
- quyết định ngoại lệ và vấn đề cần escalation;
- phụ thuộc nhà cung cấp;
- bằng chứng thiếu hoặc chưa được xác minh;
- nguồn lực và quyết định cần lãnh đạo hỗ trợ.

## 18. Những sai lầm thường gặp

- **Chỉ lập danh sách tên văn bản:** không tách nghĩa vụ cụ thể. Cần chuyển điều khoản thành nghĩa vụ nguyên tử.
- **Giả định mọi yêu cầu ngành đều áp dụng:** không kiểm tra pháp nhân, giấy phép, vai trò và dữ liệu. Cần ghi căn cứ applicability.
- **Chỉ dùng bài viết tóm tắt:** có thể bỏ sót sửa đổi hoặc ngoại lệ. Cần xác minh nguồn có thẩm quyền.
- **Không kiểm tra hiệu lực:** dùng văn bản đã hết hiệu lực hoặc bỏ qua thời gian chuyển tiếp. Cần quản lý phiên bản và ngày hiệu lực.
- **Đồng nhất tiêu chuẩn với luật:** coi chứng nhận tự nguyện là nghĩa vụ pháp lý hoặc ngược lại. Cần ghi rõ cơ sở ràng buộc.
- **Viết yêu cầu quá chung:** không thể kiểm tra đạt hay không. Cần tách đối tượng, hành động, phạm vi, thời hạn và bằng chứng.
- **Mapping chỉ tới policy:** không liên kết với kiểm soát vận hành. Cần kiểm tra triển khai và hiệu lực.
- **Một kiểm soát được đánh dấu đáp ứng mọi nghĩa vụ:** không xác minh điều kiện riêng. Cần đánh giá từng nghĩa vụ.
- **Bỏ qua hợp đồng và cam kết:** chỉ xem luật. Cần đưa hợp đồng, SLA và cam kết có ràng buộc vào register.
- **Không phân biệt pháp nhân và dịch vụ:** áp dụng một kết luận cho toàn tập đoàn. Cần xác định phạm vi cụ thể.
- **Không quản lý thay đổi:** register nhanh chóng lỗi thời. Cần nguồn theo dõi, owner và trigger cập nhật.
- **Không có chủ sở hữu:** nghĩa vụ tồn tại nhưng không ai chịu trách nhiệm. Cần phân công và escalation.
- **Coi thiếu bằng chứng là compliant:** trạng thái được đánh dấu đạt chỉ vì chưa có phát hiện. Cần tách evidence insufficient.
- **Dùng risk acceptance để bỏ qua nghĩa vụ bắt buộc:** quyết định nội bộ không thay thế tuân thủ. Cần tham vấn pháp chế và xử lý theo cơ chế hợp lệ.
- **Không xem xét nhà thầu phụ:** chỉ mapping nhà cung cấp trực tiếp. Cần hiểu chuỗi cung ứng và phạm vi dữ liệu.

## 19. Câu hỏi kiểm tra chất lượng regulatory mapping

Trước khi phê duyệt bản đồ nghĩa vụ, nhóm phụ trách có thể kiểm tra:

1. Nguồn có thẩm quyền, đúng phiên bản và còn hiệu lực không?
2. Nghĩa vụ có được trích dẫn tới điều khoản cụ thể không?
3. Tính ràng buộc của nguồn đã được phân biệt rõ chưa?
4. Pháp nhân, vai trò, hoạt động, dữ liệu, hệ thống và địa bàn áp dụng đã được xác định chưa?
5. Điều kiện, ngoại lệ, ngưỡng và thời hạn đã được ghi nhận chưa?
6. Điều khoản dài đã được tách thành các nghĩa vụ có thể kiểm tra chưa?
7. Mỗi nghĩa vụ có liên kết tới rủi ro, kiểm soát và chủ sở hữu không?
8. Bằng chứng có chứng minh thiết kế, triển khai và vận hành không?
9. Trạng thái áp dụng và trạng thái đáp ứng có được tách biệt không?
10. Các nghĩa vụ hợp đồng, nhà cung cấp và nhà thầu phụ đã được xem xét chưa?
11. Có quy trình phát hiện, phân tích và triển khai thay đổi quy định không?
12. Khoảng trống có người phụ trách, thời hạn và biện pháp tạm thời không?
13. Nghĩa vụ có được rà soát và báo cáo theo chu kỳ không?
14. Có cơ chế escalation khi nghĩa vụ chưa đáp ứng hoặc có xung đột không?

Nếu chưa thể xác minh một yêu cầu, hãy ghi trạng thái chờ và giao người xử lý. Không nên tự suy diễn phạm vi áp dụng hoặc đánh dấu tuân thủ chỉ để hoàn thiện register.

## Kết luận

Yêu cầu theo ngành cần được xác định theo nguồn có thẩm quyền, phạm vi pháp nhân, vai trò, hoạt động, dữ liệu, hệ thống, địa bàn và thời gian. Regulatory mapping chuyển điều khoản thành nghĩa vụ cụ thể, liên kết với rủi ro, kiểm soát, chủ sở hữu và bằng chứng, đồng thời phân biệt nghĩa vụ bắt buộc với hợp đồng, tiêu chuẩn và chính sách nội bộ. Khi tổ chức duy trì register có cấu trúc, đánh giá khoảng trống dựa trên bằng chứng, quản lý thay đổi và theo dõi thời hạn, doanh nghiệp có thể quản trị nghĩa vụ theo ngành nhất quán hơn và chủ động giảm rủi ro tuân thủ trong hoạt động an toàn thông tin.
