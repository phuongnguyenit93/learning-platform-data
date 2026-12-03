# Important business service

## 1. Important business service là gì?

**Important business service (dịch vụ nghiệp vụ quan trọng)** là dịch vụ mà nếu bị gián đoạn hoặc suy giảm vượt ngưỡng, tổ chức có thể gây ra tác động không thể chấp nhận đối với khách hàng, người sử dụng, thị trường, đối tác hoặc khả năng thực hiện nghĩa vụ của mình. Khái niệm này tập trung vào kết quả mà tổ chức cung cấp cho bên nhận dịch vụ, thay vì chỉ nhìn vào một ứng dụng, phòng ban hay quy trình riêng lẻ.

Một dịch vụ nghiệp vụ quan trọng thường được cung cấp xuyên suốt nhiều đơn vị, quy trình, hệ thống, dữ liệu, nhân sự, cơ sở vật chất và nhà cung cấp. Ví dụ, dịch vụ thanh toán trực tuyến có thể phụ thuộc vào ứng dụng khách hàng, xác thực, cổng thanh toán, hệ thống chống gian lận, cơ sở dữ liệu, mạng, nhà cung cấp cloud, ngân hàng đối tác và nhóm vận hành. Nếu một phụ thuộc trọng yếu ngừng hoạt động, khách hàng có thể không hoàn tất giao dịch dù phần lớn hệ thống vẫn đang chạy.

Việc xác định important business service giúp tổ chức tập trung khả năng chống chịu vào những dịch vụ có hậu quả gián đoạn lớn nhất. Tổ chức xác định dịch vụ nào cần được bảo vệ ưu tiên, mức gián đoạn tối đa có thể chấp nhận, các phụ thuộc phải kiểm soát và cách chứng minh dịch vụ có thể tiếp tục hoặc phục hồi trong tình huống nghiêm trọng nhưng hợp lý.

Trong module **SECURITY_GOVERNANCE_RISK**, việc quản trị dịch vụ nghiệp vụ quan trọng kết nối đánh giá tác động, risk register, business continuity, disaster recovery, incident governance, quản lý nhà cung cấp và giám sát. Mục tiêu là bảo vệ kết quả dịch vụ và các bên phụ thuộc, đồng thời tạo cơ sở cho quyết định, phân công trách nhiệm và kiểm toán.

## 2. Tập trung vào kết quả dịch vụ

Để xác định một dịch vụ có quan trọng hay không, cần mô tả kết quả mà khách hàng hoặc bên nhận dịch vụ cần đạt được. Ví dụ:

- Khách hàng có thể thanh toán cho hàng hóa hoặc dịch vụ.
- Người bệnh có thể đặt lịch và tiếp cận hồ sơ cần thiết.
- Nhân viên có thể nhận lương đúng kỳ.
- Người dân có thể nộp hồ sơ hoặc nhận kết quả từ một dịch vụ công.
- Đối tác có thể gửi và nhận giao dịch cần thiết để duy trì chuỗi cung ứng.
- Khách hàng có thể truy cập tài khoản và thực hiện các thao tác tài chính cơ bản.

Mô tả “hệ thống CRM”, “phòng vận hành” hoặc “cụm máy chủ production” chưa đủ để xác định important business service. Đó là hệ thống, đơn vị hoặc thành phần hỗ trợ. Dịch vụ cần được mô tả từ góc nhìn kết quả đầu cuối, bao gồm điểm bắt đầu, điểm kết thúc, đối tượng nhận và điều kiện hoàn thành.

Ví dụ, “nền tảng thanh toán” là tên một hệ thống hoặc nhóm công nghệ. “Khách hàng có thể thanh toán thành công và nhận xác nhận giao dịch” là kết quả dịch vụ. Một dịch vụ có thể sử dụng nhiều nền tảng, và một nền tảng có thể hỗ trợ nhiều dịch vụ quan trọng.

## 3. Phân biệt dịch vụ nghiệp vụ quan trọng với khái niệm liên quan

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Important business service | Kết quả đầu cuối mà tổ chức cung cấp cho khách hàng hoặc bên nhận dịch vụ, có thể gây tác động không thể chấp nhận nếu gián đoạn | Khách hàng thực hiện thanh toán |
| Business process | Chuỗi hoạt động nội bộ tạo ra một kết quả hoặc hỗ trợ dịch vụ | Đối soát giao dịch cuối ngày |
| Business function | Năng lực hoặc trách nhiệm của một đơn vị | Quản lý tài chính, chăm sóc khách hàng |
| Product | Gói sản phẩm hoặc giá trị thương mại cung cấp cho thị trường | Tài khoản thanh toán điện tử |
| IT service | Dịch vụ công nghệ hỗ trợ người dùng hoặc hệ thống | Dịch vụ định danh, DNS, cơ sở dữ liệu |
| Application/system | Thành phần công nghệ cụ thể | Ứng dụng mobile, API gateway |
| Critical asset | Tài sản có vai trò quan trọng trong việc cung cấp dịch vụ | Cơ sở dữ liệu giao dịch |

Một business process có thể hỗ trợ nhiều dịch vụ; một dịch vụ có thể phụ thuộc vào nhiều process và IT service. Không nên đánh đồng một hệ thống được phân loại “critical” với một important business service. Hệ thống có thể quan trọng vì hỗ trợ nhiều dịch vụ, nhưng đánh giá khả năng chống chịu cần xác định dịch vụ đầu cuối và tác động nếu kết quả dịch vụ không còn được cung cấp.

### 3.1. Important business service và critical business function

Một số tổ chức dùng thuật ngữ critical business function để mô tả hoạt động cần duy trì. Important business service nhấn mạnh kết quả được cung cấp cho khách hàng hoặc bên nhận dịch vụ và tác động khi kết quả đó bị gián đoạn. Hai khái niệm có thể liên quan nhưng không phải lúc nào cũng trùng nhau. Khi sử dụng, tổ chức cần định nghĩa thuật ngữ trong phương pháp nội bộ để tránh mỗi đơn vị phân loại theo một cách.

## 4. Vì sao cần xác định dịch vụ nghiệp vụ quan trọng?

Nếu mọi hệ thống và quy trình đều được xem là quan trọng như nhau, tổ chức khó phân bổ nguồn lực và khó biết đâu là điểm cần bảo vệ trước. Việc xác định important business service giúp:

- Tập trung đầu tư vào dịch vụ mà gián đoạn có thể gây tác động lớn.
- Xác định ranh giới trách nhiệm và chủ sở hữu dịch vụ đầu cuối.
- Hiểu các phụ thuộc kỹ thuật, nhân sự, dữ liệu, địa điểm và nhà cung cấp.
- Thiết lập impact tolerance dựa trên mức tác động có thể chấp nhận.
- Ưu tiên BIA, BCP, DR, incident response và kiểm thử khả năng chống chịu.
- Xác định điểm tập trung rủi ro và phụ thuộc đơn lẻ.
- Hỗ trợ quyết định chấp nhận rủi ro, đầu tư dự phòng hoặc thay đổi kiến trúc.
- Cung cấp căn cứ để giải trình với lãnh đạo, khách hàng, đối tác và kiểm toán.

Việc xác định dịch vụ quan trọng cũng giúp tránh hai thái cực: bỏ sót một dịch vụ có ảnh hưởng lớn vì nó nằm rải rác qua nhiều đơn vị, hoặc gắn nhãn quan trọng cho quá nhiều hệ thống mà không đánh giá tác động đầu cuối.

## 5. Tiêu chí xác định mức độ quan trọng

Tổ chức cần có phương pháp rõ ràng, nhất quán và được phê duyệt. Các tiêu chí thường xem xét gồm:

| Tiêu chí | Câu hỏi đánh giá | Ví dụ tác động |
|---|---|---|
| Customer impact | Khách hàng có mất khả năng thực hiện nhu cầu thiết yếu không? | Không thể thanh toán hoặc truy cập dịch vụ đã cam kết |
| Scale and reach | Bao nhiêu người, tổ chức hoặc khu vực có thể bị ảnh hưởng? | Nhiều khách hàng hoặc nhiều chi nhánh cùng bị gián đoạn |
| Time criticality | Tác động tăng nhanh như thế nào theo thời gian? | Giao dịch không thể trì hoãn đến ngày làm việc tiếp theo |
| Substitutability | Có phương án thay thế thực tế và đủ năng lực không? | Không có kênh thay thế cho giao dịch |
| Financial impact | Thiệt hại tài chính trực tiếp và gián tiếp có thể lớn đến đâu? | Mất doanh thu, chi phí khắc phục hoặc bồi thường |
| Legal and contractual impact | Có thể vi phạm nghĩa vụ hoặc cam kết nào? | Không đáp ứng thời hạn cung cấp dịch vụ hoặc thông báo |
| Safety and wellbeing | Sự gián đoạn có thể ảnh hưởng đến sức khỏe, an toàn hoặc quyền lợi cơ bản không? | Dịch vụ y tế hoặc hỗ trợ khẩn cấp không sẵn sàng |
| Market/system impact | Sự cố có thể lan sang đối tác, thị trường hoặc dịch vụ liên kết không? | Giao dịch liên ngân hàng bị ảnh hưởng |
| Vulnerable users | Nhóm người dùng dễ bị tổn thương có chịu tác động lớn hơn không? | Người dùng không có kênh thay thế phù hợp |
| Reputational impact | Mất niềm tin có thể ảnh hưởng lâu dài đến tổ chức không? | Khách hàng ngừng sử dụng dịch vụ sau sự cố kéo dài |

Không nên chỉ cộng điểm các tiêu chí rồi tự động kết luận. Một số tác động như an toàn con người, nghĩa vụ bắt buộc hoặc mất khả năng cung cấp dịch vụ thiết yếu có thể là điều kiện quyết định dù số lượng người bị ảnh hưởng không lớn. Phương pháp cần quy định ngưỡng, trọng số nếu có, điều kiện bắt buộc và cấp phê duyệt.

## 6. Xác định ranh giới dịch vụ

Một dịch vụ cần có ranh giới rõ để các nhóm đánh giá cùng một đối tượng. Mô tả phạm vi nên bao gồm:

- Tên dịch vụ và kết quả cuối cùng.
- Khách hàng, người sử dụng hoặc bên nhận dịch vụ.
- Pháp nhân và đơn vị chịu trách nhiệm cung cấp.
- Điểm bắt đầu và điểm kết thúc của hành trình dịch vụ.
- Kênh cung cấp và thời gian hoạt động.
- Khu vực địa lý và nhóm người dùng.
- Loại giao dịch, dữ liệu và chức năng nằm trong phạm vi.
- Các phần bị loại trừ và lý do.
- Mối liên hệ với sản phẩm, quy trình và dịch vụ công nghệ.

Ví dụ, dịch vụ “thanh toán trực tuyến” có thể bắt đầu khi khách hàng khởi tạo lệnh thanh toán và kết thúc khi giao dịch được chấp nhận hoặc bị từ chối với trạng thái rõ ràng. Phạm vi cần xác định có bao gồm hoàn tiền, tra soát, đối soát hay hỗ trợ khách hàng không. Nếu các hoạt động này được quản lý như dịch vụ riêng, cần mô tả quan hệ giữa chúng.

### 6.1. Tránh ranh giới quá rộng hoặc quá hẹp

Ranh giới quá rộng như “toàn bộ hoạt động ngân hàng” khó xác định tiêu chí và phụ thuộc cụ thể. Ranh giới quá hẹp như “máy chủ API thanh toán” chỉ mô tả một thành phần kỹ thuật và có thể bỏ qua hành trình khách hàng. Nên chọn mức dịch vụ đủ cụ thể để đo tác động, nhưng đủ rộng để bao gồm các thành phần cần thiết tạo ra kết quả.

### 6.2. Xác định điểm bắt đầu và kết thúc

Đối với mỗi dịch vụ, cần xác định:

1. Sự kiện nào bắt đầu nhu cầu dịch vụ?
2. Ai khởi tạo yêu cầu hoặc giao dịch?
3. Những bước nào phải hoàn thành để tạo ra kết quả?
4. Khi nào dịch vụ được xem là hoàn tất?
5. Nếu không hoàn tất, bên nhận dịch vụ chịu tác động gì?
6. Có quy trình ngoại lệ, hủy, hoàn tiền hoặc xử lý thủ công không?

Ranh giới rõ giúp đo thời gian gián đoạn và xác định khi nào một lỗi thành phần đã thực sự làm dịch vụ không thể cung cấp kết quả.

## 7. Phương pháp nhận diện important business service

Có thể thực hiện theo các bước:

### Bước 1. Thu thập danh mục dịch vụ

Tập hợp danh mục sản phẩm, dịch vụ, quy trình, cam kết khách hàng, dịch vụ công nghệ và các hoạt động tạo ra kết quả cho bên ngoài. Trao đổi với đơn vị kinh doanh, vận hành, quản trị rủi ro, pháp chế và chủ sở hữu dữ liệu.

### Bước 2. Mô tả kết quả đầu cuối

Viết mỗi dịch vụ từ góc nhìn người nhận: ai cần kết quả gì, qua kênh nào và điều kiện hoàn thành là gì. Tránh dùng tên phòng ban hoặc hệ thống làm tên dịch vụ.

### Bước 3. Xác định ranh giới

Ghi điểm bắt đầu, kết thúc, nhóm người dùng, pháp nhân, khu vực, giờ hoạt động, phạm vi dữ liệu và các phần bị loại trừ.

### Bước 4. Phân tích tác động khi gián đoạn

Đánh giá tác động theo thời gian, quy mô, nhóm người dùng, khả năng thay thế, nghĩa vụ và ảnh hưởng dây chuyền. Xem xét cả trường hợp suy giảm một phần và gián đoạn hoàn toàn.

### Bước 5. Đánh giá khả năng thay thế và thời gian chịu đựng

Xác định khách hàng có thể chuyển sang kênh nào, năng lực của kênh thay thế và thời gian cần để kích hoạt. Không coi phương án thủ công là thay thế khả thi nếu nhân sự, dữ liệu hoặc năng lực không đủ.

### Bước 6. Xếp hạng và đề xuất

Áp dụng tiêu chí đã phê duyệt, ghi căn cứ và mức độ tin cậy. Đề xuất dịch vụ quan trọng, dịch vụ cần theo dõi hoặc dịch vụ không thuộc danh mục.

### Bước 7. Thẩm định liên chức năng

Đối chiếu với dữ liệu khách hàng, hợp đồng, BIA, risk register, kiến trúc và phụ thuộc. Yêu cầu các owner xác nhận ranh giới, tác động và kết quả phân loại.

### Bước 8. Phê duyệt và công bố

Trình cấp có thẩm quyền phê duyệt danh mục. Lưu phiên bản, ngày hiệu lực, người phê duyệt và điều kiện rà soát lại.

### Bước 9. Liên kết với quản trị khả năng chống chịu

Gán service owner, thiết lập impact tolerance, lập service map, đánh giá phụ thuộc, xây dựng phương án duy trì và kiểm thử theo kịch bản.

### Bước 10. Rà soát định kỳ và khi có thay đổi

Rà soát khi có sản phẩm mới, thay đổi thị trường, dữ liệu, nhà cung cấp, kiến trúc, mô hình vận hành hoặc sự cố làm thay đổi hiểu biết về tác động.

~~~mermaid
flowchart TD
    A[Thu thập danh mục dịch vụ] --> B[Mô tả kết quả đầu cuối]
    B --> C[Xác định ranh giới và người nhận]
    C --> D[Phân tích tác động gián đoạn]
    D --> E[Đánh giá khả năng thay thế]
    E --> F[Áp dụng tiêu chí xếp hạng]
    F --> G[Thẩm định liên chức năng]
    G --> H[Phê duyệt danh mục]
    H --> I[Đặt impact tolerance và lập service map]
    I --> J[Kiểm thử và rà soát lại]
~~~

## 8. Impact tolerance là gì?

**Impact tolerance (ngưỡng tác động có thể chấp nhận)** là mức gián đoạn hoặc suy giảm tối đa mà tổ chức xác định có thể chịu đựng đối với một dịch vụ trước khi tác động trở nên không thể chấp nhận. Ngưỡng cần được xác định dựa trên hậu quả đối với khách hàng, bên nhận dịch vụ và tổ chức, không chỉ dựa trên khả năng kỹ thuật hiện tại hoặc mục tiêu nội bộ dễ đạt.

Impact tolerance có thể biểu diễn bằng thời gian gián đoạn, số lượng giao dịch không thể xử lý, tỷ lệ yêu cầu thất bại, số người bị ảnh hưởng, mức tồn đọng, mức suy giảm chức năng hoặc kết hợp nhiều chỉ số.

Ví dụ, dịch vụ xác nhận thanh toán có thể có ngưỡng thời gian gián đoạn tối đa và ngưỡng số giao dịch bị treo. Nếu chỉ đo uptime, tổ chức có thể bỏ qua trường hợp hệ thống vẫn phản hồi nhưng xác nhận sai hoặc không thể hoàn tất giao dịch.

### 8.1. Impact tolerance không phải RTO

Các khái niệm thường liên quan nhưng có mục đích khác nhau:

| Khái niệm | Ý nghĩa | Câu hỏi |
|---|---|---|
| Impact tolerance | Ngưỡng tác động tối đa có thể chấp nhận đối với dịch vụ | Tác động đến khách hàng trở nên không thể chấp nhận từ mức nào? |
| RTO – Recovery Time Objective | Mục tiêu thời gian khôi phục một hệ thống, quy trình hoặc dịch vụ sau gián đoạn | Cần khôi phục trong bao lâu? |
| RPO – Recovery Point Objective | Mức mất dữ liệu theo thời gian có thể chấp nhận khi khôi phục | Có thể mất tối đa lượng dữ liệu của khoảng thời gian nào? |
| MTPD/MAO | Thời gian tối đa gián đoạn hoặc hoạt động không sẵn sàng mà tổ chức có thể chịu trước khi hậu quả nghiêm trọng | Bao lâu thì tổ chức không thể tiếp tục chịu gián đoạn? |
| SLA | Mức dịch vụ đã cam kết với khách hàng hoặc đối tác | Tổ chức cam kết cung cấp mức dịch vụ nào? |
| SLO | Mục tiêu mức dịch vụ nội bộ hoặc kỹ thuật | Đội vận hành đặt mục tiêu đo lường nào? |

RTO và RPO là các mục tiêu quan trọng cho khôi phục công nghệ và dữ liệu. Chúng cần hỗ trợ khả năng duy trì dịch vụ trong impact tolerance, nhưng không thay thế impact tolerance. Một dịch vụ có thể được khôi phục trong RTO nhưng vẫn gây tác động không thể chấp nhận do tồn đọng giao dịch, sai lệch dữ liệu hoặc thời gian phục vụ khách hàng quá lâu.

### 8.2. Impact tolerance không phải cam kết uptime đơn lẻ

Uptime có thể đo trạng thái kỹ thuật của một thành phần nhưng không phản ánh đầy đủ kết quả dịch vụ. Cần xem dịch vụ có thể hoàn tất giao dịch, cung cấp dữ liệu chính xác, xử lý đúng thứ tự và hỗ trợ khách hàng hay không. Một hệ thống “up” nhưng trả kết quả sai vẫn có thể làm dịch vụ thất bại.

## 9. Xác định impact tolerance

Việc xác định ngưỡng cần có sự tham gia của service owner, business owner, risk owner, vận hành, công nghệ và các chức năng liên quan.

### 9.1. Phân tích tác động theo thời gian

Mô tả tác động khi dịch vụ bị gián đoạn trong các khoảng thời gian tăng dần. Ví dụ:

- Giai đoạn đầu: một số giao dịch chậm, có thể xử lý lại.
- Sau đó: tồn đọng tăng, khách hàng phải liên hệ hỗ trợ.
- Tiếp theo: đối tác không thể hoàn tất quy trình phụ thuộc, phát sinh tổn thất.
- Giai đoạn kéo dài: tổ chức không đáp ứng cam kết hoặc nghĩa vụ, tác động lan rộng.

Các mốc cần dựa trên dữ liệu, trải nghiệm, nghĩa vụ và phân tích thực tế. Không lấy một mốc RTO hiện tại làm impact tolerance nếu chưa phân tích hậu quả.

### 9.2. Chọn chỉ số đo

Một dịch vụ có thể cần nhiều chỉ số:

- Thời gian liên tục dịch vụ không cung cấp được kết quả.
- Số giao dịch không thể hoàn tất hoặc bị treo.
- Tỷ lệ yêu cầu thất bại trong cửa sổ thời gian.
- Số khách hàng hoặc tổ chức bị ảnh hưởng.
- Khối lượng tồn đọng và thời gian xử lý hết tồn đọng.
- Số dữ liệu bị mất, sai lệch hoặc cần đối soát.
- Thời gian không thể truy cập dữ liệu thiết yếu.
- Khả năng cung cấp kênh thay thế và năng lực thực tế của kênh đó.

Chỉ số phải có định nghĩa, đơn vị, nguồn dữ liệu, cửa sổ đo, ngưỡng cảnh báo và owner.

### 9.3. Xem xét các nhóm bị ảnh hưởng

Tác động không phân bổ đồng đều. Một dịch vụ có thể vẫn hoạt động cho phần lớn khách hàng nhưng làm nhóm khách hàng dễ bị tổn thương mất khả năng tiếp cận. Cần xem xét nhóm người dùng có ít lựa chọn thay thế, khách hàng phụ thuộc vào thời gian, người cần hỗ trợ đặc biệt và bên nhận dịch vụ quan trọng.

### 9.4. Phê duyệt ngưỡng

Impact tolerance cần được phê duyệt bởi cấp có thẩm quyền, có căn cứ, phiên bản, ngày hiệu lực và người chịu trách nhiệm. Ngưỡng cần được rà soát khi dịch vụ, khách hàng, nghĩa vụ, thị trường hoặc mô hình vận hành thay đổi.

## 10. Service mapping – lập bản đồ dịch vụ đầu cuối

Service mapping mô tả cách dịch vụ được cung cấp thông qua con người, quy trình, công nghệ, dữ liệu, địa điểm và bên thứ ba. Mục tiêu là hiểu phụ thuộc nào có thể làm dịch vụ bị gián đoạn và cách tác động lan truyền.

Một service map có thể bao gồm:

1. **People:** nhân sự, vai trò, kỹ năng, ca trực, người thay thế và quyền quyết định.
2. **Process:** quy trình nghiệp vụ, kiểm soát, hướng dẫn vận hành và quy trình thủ công.
3. **Technology:** ứng dụng, hạ tầng, mạng, cloud, database, API, thiết bị và nền tảng dùng chung.
4. **Information and data:** dữ liệu giao dịch, cấu hình, log, khóa, bản sao và thông tin cần cho vận hành.
5. **Facilities:** văn phòng, trung tâm dữ liệu, nguồn điện, viễn thông và địa điểm làm việc.
6. **Third parties:** cloud provider, SaaS, ngân hàng đối tác, nhà thầu phụ và đơn vị hỗ trợ.
7. **Governance:** owner, phê duyệt, hợp đồng, quyền kiểm toán, quy trình escalation và cơ chế giám sát.

### 10.1. Lập bản đồ theo luồng dịch vụ

Nên bắt đầu từ yêu cầu của khách hàng và lần theo các bước để tạo ra kết quả. Với dịch vụ thanh toán:

1. Khách hàng khởi tạo giao dịch trên ứng dụng.
2. Dịch vụ định danh xác thực người dùng.
3. Hệ thống kiểm tra số dư và giới hạn.
4. Cơ chế chống gian lận đánh giá giao dịch.
5. Payment gateway gửi yêu cầu đến đối tác thanh toán.
6. Hệ thống nhận kết quả và cập nhật sổ giao dịch.
7. Khách hàng nhận xác nhận và biên nhận.
8. Hoạt động đối soát và hỗ trợ xử lý sai lệch được thực hiện.

Mỗi bước cần liên kết đến quy trình, người, ứng dụng, dữ liệu, vendor và control. Không chỉ lập sơ đồ hạ tầng vì sơ đồ đó có thể bỏ qua các bước nghiệp vụ và điểm quyết định.

### 10.2. Xác định điểm lỗi và đường phụ thuộc

Với mỗi thành phần, hỏi:

- Nếu thành phần ngừng hoạt động, dịch vụ có thể tiếp tục không?
- Có thành phần thay thế và năng lực dự phòng không?
- Dữ liệu có được đồng bộ và nhất quán không?
- Ai có quyền chuyển sang phương án dự phòng?
- Thời gian kích hoạt dự phòng là bao lâu?
- Phương án có được kiểm thử trong điều kiện thực tế không?
- Có một nhà cung cấp hoặc khu vực duy nhất đang hỗ trợ nhiều thành phần không?

Một thành phần có thể không phải hệ thống lớn nhưng vẫn là điểm lỗi đơn lẻ, chẳng hạn một tài khoản quản trị duy nhất, một chứng thư hết hạn hoặc một người duy nhất biết cách khôi phục.

## 11. Đánh giá phụ thuộc và concentration risk

**Concentration risk (rủi ro tập trung phụ thuộc)** xuất hiện khi nhiều dịch vụ hoặc thành phần dựa vào cùng một nhà cung cấp, địa điểm, nền tảng, đội ngũ hoặc công nghệ. Một sự cố tại điểm tập trung có thể ảnh hưởng đồng thời nhiều dịch vụ.

Ví dụ:

- Nhiều ứng dụng cùng dùng một identity provider.
- Nhiều dịch vụ phụ thuộc một vùng cloud.
- Các hệ thống trọng yếu dùng chung một nhà cung cấp viễn thông.
- Một nhà thầu phụ vận hành logging hoặc backup cho nhiều vendor.
- Chỉ một nhóm nhỏ có quyền và kiến thức để khôi phục nền tảng.

Khi lập service map, cần ghi quan hệ dùng chung giữa các dịch vụ và xác định tác động dây chuyền. Việc mỗi dịch vụ có phương án DR riêng không đảm bảo toàn tổ chức có thể khôi phục nếu các phương án đều phụ thuộc cùng một nền tảng.

### 11.1. Đánh giá khả năng thay thế

Một phụ thuộc chỉ được coi là có thể thay thế nếu phương án thay thế:

- Được phê duyệt và có thể kích hoạt trong thời gian phù hợp.
- Có đủ năng lực và quyền truy cập.
- Có dữ liệu, cấu hình và thông tin cần thiết.
- Không tạo ra rủi ro lớn hơn.
- Có nhân sự được đào tạo.
- Đã được kiểm thử và có bằng chứng.

Một hợp đồng với nhà cung cấp thứ hai hoặc một bản sao dữ liệu không tự chứng minh khả năng chuyển đổi. Cần kiểm tra thời gian, năng lực, tương thích, quyền sử dụng và điều kiện thực tế.

## 12. Liên kết important business service với BIA và BCP

**Business Impact Analysis (BIA)** đánh giá hậu quả khi hoạt động hoặc dịch vụ bị gián đoạn, xác định ưu tiên phục hồi và nhu cầu nguồn lực. Important business service cung cấp đối tượng đầu cuối để BIA phân tích.

Quá trình có thể liên kết như sau:

- Xác định dịch vụ và kết quả cần bảo vệ.
- Xác định tác động theo thời gian và các nhóm bị ảnh hưởng.
- Xác định impact tolerance và mục tiêu phục hồi.
- Lập service map và xác định phụ thuộc.
- Xây dựng business continuity plan (BCP) và disaster recovery plan (DRP).
- Kiểm thử các phương án và xác minh khả năng đáp ứng tolerance.

BCP tập trung duy trì hoạt động nghiệp vụ ở mức chấp nhận được trong gián đoạn. DRP tập trung khôi phục công nghệ và dữ liệu. Hai kế hoạch cần phối hợp vì khôi phục hệ thống không tự động khôi phục toàn bộ dịch vụ.

## 13. Thiết kế phương án duy trì và phục hồi dịch vụ

Phương án resilience cần được xây dựng dựa trên service map và impact tolerance. Có thể gồm:

- Dự phòng hạ tầng, mạng, vùng hoặc địa điểm.
- Replication dữ liệu và backup có bảo vệ.
- Quy trình vận hành thủ công hoặc kênh thay thế.
- Nhà cung cấp dự phòng và điều khoản hỗ trợ.
- Năng lực nhân sự thay thế và cross-training.
- Quy trình chuyển đổi, failover và rollback.
- Cơ chế ưu tiên giao dịch hoặc nhóm khách hàng khi năng lực hạn chế.
- Cách thông báo và hỗ trợ khách hàng trong gián đoạn.
- Phương án phục hồi dữ liệu và đối soát sau khi dịch vụ trở lại.

### 13.1. Không đồng nhất backup với resilience

Backup giúp khôi phục dữ liệu, nhưng không đảm bảo ứng dụng, danh tính, mạng, nhân sự và quy trình có thể tiếp tục hoạt động. Một bản backup chưa được kiểm thử có thể không khôi phục được trong thời gian cần thiết. Resilience cần xem toàn bộ khả năng cung cấp kết quả dịch vụ.

### 13.2. Thiết kế degraded mode

Trong một số trường hợp, dịch vụ có thể cung cấp một phần chức năng thay vì dừng hoàn toàn. Ví dụ:

- Tạm dừng chức năng không thiết yếu nhưng giữ chức năng tra cứu.
- Giới hạn số giao dịch để bảo vệ hệ thống.
- Chuyển sang xử lý thủ công với giới hạn và kiểm soát bổ sung.
- Ưu tiên giao dịch hoặc nhóm người dùng có nhu cầu cấp thiết.

Degraded mode cần có điều kiện kích hoạt, phạm vi, owner, thời hạn, kiểm soát rủi ro và điều kiện quay lại hoạt động bình thường. Không nên dùng chế độ suy giảm nếu làm sai lệch dữ liệu hoặc vi phạm nghĩa vụ.

## 14. Kiểm thử khả năng chống chịu của dịch vụ

Việc có kế hoạch trên giấy chưa đủ. Tổ chức cần kiểm thử liệu dịch vụ có thể tiếp tục hoặc phục hồi trong các kịch bản nghiêm trọng nhưng hợp lý.

### 14.1. Xây dựng kịch bản

Kịch bản có thể gồm:

- Mất một vùng cloud hoặc địa điểm.
- Nhà cung cấp trọng yếu ngừng cung cấp dịch vụ.
- Identity provider không sẵn sàng.
- Mất kết nối mạng hoặc viễn thông.
- Ransomware hoặc sự cố làm dữ liệu không thể truy cập.
- Tài khoản quản trị bị chiếm hoặc quyền truy cập bị vô hiệu.
- Thiếu nhân sự chủ chốt trong thời gian dài.
- Gián đoạn đồng thời nhiều phụ thuộc dùng chung.
- Dữ liệu bị sai lệch hoặc không thể đối soát.

Kịch bản cần có mức độ nghiêm trọng, thời gian, phạm vi và giả định rõ. Không cần giả định mọi tình huống xảy ra đồng thời, nhưng nên kiểm tra các phụ thuộc chung có thể làm nhiều biện pháp dự phòng thất bại.

### 14.2. Hình thức kiểm thử

| Hình thức | Mô tả | Bằng chứng |
|---|---|---|
| Tabletop exercise | Nhóm thảo luận kịch bản, quyết định và trách nhiệm | Biên bản, quyết định, gap |
| Walkthrough | Đi theo từng bước của kế hoạch và xác minh thông tin | Checklist, tài liệu và kết quả xác nhận |
| Technical test | Kiểm tra failover, restore, chuyển tuyến hoặc cấu hình dự phòng | Log, kết quả kiểm thử và thời gian |
| Simulation | Mô phỏng tình huống có kiểm soát để kiểm tra phối hợp | Timeline, hành động, điểm nghẽn |
| End-to-end service test | Kiểm tra kết quả dịch vụ từ điểm bắt đầu đến điểm kết thúc | Tỷ lệ giao dịch, thời gian, dữ liệu và phản hồi |

### 14.3. Đánh giá kết quả so với impact tolerance

Kết quả cần so sánh với ngưỡng đã phê duyệt:

- Dịch vụ bị gián đoạn trong bao lâu?
- Bao nhiêu người hoặc giao dịch bị ảnh hưởng?
- Có mất hoặc sai lệch dữ liệu không?
- Kênh thay thế có đáp ứng nhu cầu thực tế không?
- Thời gian phục hồi có nằm trong tolerance không?
- Có phụ thuộc nào không thể khôi phục theo giả định?
- Quyết định và liên lạc có được thực hiện đúng không?

Nếu vượt tolerance, tổ chức cần xác định nguyên nhân, đánh giá risk, lập remediation và kiểm thử lại. Không nên thay đổi tolerance chỉ để làm cho kết quả thử nghiệm trở thành đạt; mọi điều chỉnh ngưỡng cần phân tích tác động và phê duyệt độc lập phù hợp.

## 15. Quản trị và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Board/Executive leadership | Phê duyệt định hướng, khẩu vị rủi ro và mức chấp nhận tác động; giám sát dịch vụ trọng yếu |
| Important business service owner | Chịu trách nhiệm đầu cuối về định nghĩa, phạm vi, tolerance, service map và kế hoạch cải thiện |
| Business process owner | Quản lý quy trình tạo ra kết quả dịch vụ và phương án thay thế |
| Risk owner | Đánh giá rủi ro, residual risk, treatment và quyết định trong thẩm quyền |
| Technology/service owner | Quản lý ứng dụng, hạ tầng, năng lực, vận hành và khôi phục |
| Data owner | Xác định dữ liệu, phân loại, chất lượng, quyền truy cập và khôi phục |
| Vendor manager | Quản lý phụ thuộc, hợp đồng, evidence và escalation với nhà cung cấp |
| Business continuity manager | Điều phối BIA, BCP, diễn tập và kế hoạch liên tục |
| Security team | Đánh giá threat, control, incident response và bằng chứng bảo mật |
| Internal audit/assurance | Đánh giá độc lập theo phạm vi và kế hoạch được giao |

Important business service cần có một owner đầu cuối, ngay cả khi nhiều nhóm cùng cung cấp. Owner không phải tự thực hiện mọi công việc; họ chịu trách nhiệm bảo đảm các phụ thuộc, quyết định và hành động được điều phối.

## 16. Theo dõi và quản lý thay đổi dịch vụ

Danh mục dịch vụ và service map phải được cập nhật khi:

- Có sản phẩm, kênh hoặc nhóm khách hàng mới.
- Thay đổi ranh giới dịch vụ, pháp nhân hoặc khu vực.
- Thay đổi kiến trúc, cloud, mạng hoặc nền tảng dùng chung.
- Thêm, thay thế hoặc chấm dứt vendor/subprocessor.
- Thay đổi quy trình, nhân sự chủ chốt hoặc mô hình trực.
- Có sự cố, diễn tập hoặc kiểm toán phát hiện phụ thuộc chưa biết.
- Impact tolerance, nghĩa vụ hoặc khả năng thay thế thay đổi.

Mọi thay đổi trọng yếu cần được đánh giá qua change governance. Cập nhật service map, BIA, risk register, BCP/DRP, vendor register và control mapping khi có tác động.

### 16.1. Chỉ số giám sát

Chỉ số có thể gồm:

- Thời gian cung cấp dịch vụ và thời gian gián đoạn.
- Số giao dịch hoặc yêu cầu không hoàn tất.
- Tỷ lệ xử lý thành công trong kênh chính và kênh thay thế.
- Thời gian tồn đọng và thời gian xử lý hết backlog.
- Số phụ thuộc trọng yếu chưa có phương án thay thế.
- Số finding liên quan service map hoặc control chưa đóng.
- Tình trạng kiểm thử BCP/DR và các action quá hạn.
- Số sự cố vendor ảnh hưởng đến dịch vụ.
- Số lần vượt ngưỡng cảnh báo hoặc impact tolerance.

Mỗi chỉ số cần có định nghĩa, nguồn, tần suất, ngưỡng, owner và hành động khi vượt ngưỡng. Không chỉ theo dõi uptime của hạ tầng nếu kết quả nghiệp vụ có thể thất bại dù hệ thống vẫn phản hồi.

## 17. Ví dụ thực tế: dịch vụ thanh toán trực tuyến

### 17.1. Mô tả dịch vụ

Một tổ chức cung cấp dịch vụ cho phép khách hàng thanh toán trực tuyến và nhận xác nhận giao dịch. Dịch vụ hoạt động qua ứng dụng web và mobile, tích hợp với hệ thống định danh, hệ thống quản lý tài khoản, payment gateway và đối tác ngân hàng.

Kết quả cần bảo vệ là khách hàng có thể khởi tạo giao dịch, được xác thực, giao dịch được xử lý chính xác và nhận trạng thái cuối cùng. Việc chỉ hiển thị giao diện hoặc nhận yêu cầu nhưng không thể xác nhận kết quả chưa được xem là dịch vụ hoàn thành.

### 17.2. Phân tích tác động

Nếu dịch vụ gián đoạn:

- Khách hàng không thể hoàn tất thanh toán.
- Đơn hàng hoặc giao dịch có thể bị treo.
- Đối tác thương mại có thể không xác nhận đơn hàng.
- Tồn đọng tăng và cần đối soát thủ công.
- Có nguy cơ giao dịch trùng lặp hoặc sai trạng thái khi khôi phục.
- Bộ phận hỗ trợ nhận nhiều yêu cầu và cần thông báo cho khách hàng.

### 17.3. Impact tolerance minh họa

Các ngưỡng sau chỉ minh họa cách xây dựng, không phải tiêu chuẩn chung:

| Chỉ số | Ngưỡng giả định | Cách đo |
|---|---|---|
| Thời gian dịch vụ không thể hoàn tất giao dịch | Không vượt quá 60 phút liên tục | Theo dõi giao dịch kiểm thử và trạng thái xử lý |
| Tỷ lệ giao dịch thất bại ngoài mức bình thường | Không vượt ngưỡng được phê duyệt trong cửa sổ 15 phút | Tỷ lệ giao dịch hợp lệ không hoàn tất |
| Giao dịch ở trạng thái không xác định | Phải được đối soát trong thời hạn đã quy định | Số giao dịch pending và tuổi tồn đọng |
| Mất dữ liệu giao dịch đã xác nhận | Không chấp nhận mất giao dịch đã ghi nhận thành công | Đối chiếu ledger, log và bản sao |
| Khả năng hỗ trợ khách hàng | Kênh thông báo và tra cứu trạng thái phải duy trì theo phương án dự phòng | Kiểm tra kênh thay thế và khả năng xử lý |

Impact tolerance cuối cùng cần dựa trên tác động, dữ liệu thực tế, nghĩa vụ và phê duyệt. Nếu một chỉ số đã vượt ngưỡng, dịch vụ cần escalation và kích hoạt phương án đã xác định.

### 17.4. Service map rút gọn

| Bước dịch vụ | Thành phần | Phụ thuộc | Control chính |
|---|---|---|---|
| Khởi tạo | Ứng dụng web/mobile | CDN, DNS, mạng | Bảo vệ ứng dụng, availability monitoring |
| Xác thực | Identity provider | MFA, directory, federation | IAM, logging, credential protection |
| Kiểm tra giao dịch | Payment service | Database, risk engine | Authorization, integrity checks |
| Xử lý thanh toán | Payment gateway | Vendor, ngân hàng đối tác | Vendor monitoring, API security |
| Ghi nhận kết quả | Transaction ledger | Database, message queue | Replication, backup, reconciliation |
| Thông báo | Notification service | Email/SMS/push vendor | Retry, delivery monitoring |
| Đối soát | Operations process | Ledger, đối tác | Segregation of duties, audit trail |

### 17.5. Kịch bản kiểm thử

Tổ chức kiểm thử tình huống payment gateway không sẵn sàng trong khi ứng dụng và hệ thống nội bộ vẫn hoạt động. Nhóm đánh giá:

- Hệ thống có phát hiện gateway lỗi không?
- Giao dịch được chuyển sang trạng thái an toàn hay bị lặp?
- Có thể chuyển sang đối tác dự phòng không?
- Dữ liệu giao dịch có được giữ nhất quán không?
- Khách hàng có nhận thông báo đúng không?
- Đội vận hành có thể đối soát sau khi khôi phục không?
- Thời gian và số giao dịch bị ảnh hưởng có nằm trong impact tolerance không?

Nếu kiểm thử cho thấy không thể chuyển sang đối tác dự phòng trong ngưỡng, cần xem lại năng lực, hợp đồng, kỹ thuật tích hợp và phương án thủ công. Kết quả phải tạo action có owner, thời hạn và kiểm thử lại.

## 18. Mẫu hồ sơ important business service

YAML dưới đây minh họa cấu trúc hồ sơ. Mã, ngày, tolerance và số liệu là giả định để học tập, cần thay bằng dữ liệu được xác minh và phê duyệt.

~~~yaml
service:
  service_id: IBS-PAY-001
  name: Dịch vụ thanh toán trực tuyến
  description: >-
    Cho phép khách hàng khởi tạo, xác thực và hoàn tất giao dịch thanh toán,
    đồng thời nhận trạng thái giao dịch cuối cùng.
  service_outcome: Khách hàng thanh toán thành công hoặc nhận trạng thái từ chối rõ ràng
  service_owner: Chủ sở hữu dịch vụ thanh toán
  business_unit: Digital services
  legal_entities:
    - Pháp nhân cung cấp dịch vụ
  channels:
    - Web
    - Mobile
    - Partner API
  customer_groups:
    - Khách hàng cá nhân
    - Đối tác thương mại
  operating_window: 24x7
  importance_status: Important
  approval:
    approver: Ủy ban rủi ro theo thẩm quyền
    approved_date: 2026-12-03
    version: 1.0

scope:
  start_event: Khách hàng khởi tạo giao dịch
  end_event: Giao dịch có trạng thái cuối cùng và được thông báo
  included:
    - Xác thực khách hàng
    - Kiểm tra giao dịch
    - Xử lý qua payment gateway
    - Ghi nhận và thông báo kết quả
    - Đối soát giao dịch
  exclusions:
    - Dịch vụ bán hàng của đối tác

impact_tolerance:
  - metric: Maximum continuous service disruption
    threshold: 60 minutes
    measurement: Theo dõi giao dịch kiểm thử và trạng thái dịch vụ
  - metric: Unknown transaction backlog
    threshold: Không vượt ngưỡng được phê duyệt
    measurement: Số giao dịch pending và tuổi tồn đọng
  - metric: Confirmed transaction data loss
    threshold: Zero confirmed transactions lost
    measurement: Đối soát ledger và log
  approval_owner: Risk committee
  review_trigger:
    - Thay đổi dịch vụ hoặc nhóm khách hàng
    - Thay đổi payment gateway
    - Sự cố nghiêm trọng

dependencies:
  people:
    - SOC on-call
    - Payment operations
    - Platform engineering
  processes:
    - Transaction processing
    - Reconciliation
    - Incident response
  technology:
    - Mobile and web applications
    - Identity provider
    - Payment gateway
    - Transaction database
    - Message queue
    - Monitoring platform
  third_parties:
    - Cloud provider
    - Payment gateway provider
    - Banking partner
    - Notification provider

risks:
  - risk_id: RSK-PAY-AVAIL-01
    scenario: Payment gateway outage prevents transaction completion
    owner: Payment service risk owner
    treatment: Redundant provider and tested failover
  - risk_id: RSK-PAY-DATA-01
    scenario: Transaction state becomes inconsistent during recovery
    owner: Data owner
    treatment: Durable messaging and reconciliation

resilience:
  continuity_plan: BCP-PAY-01
  recovery_plan: DR-PAY-01
  test_frequency: Theo kế hoạch được phê duyệt
  last_test_date: 2026-11-15
  open_actions:
    - action_id: ACT-PAY-01
      description: Kiểm thử chuyển đổi sang payment gateway dự phòng
      owner: Payment platform team
      status: Planned

review:
  next_review_date: 2027-03-03
  triggers:
    - Thay đổi kiến trúc hoặc nhà cung cấp
    - Thay đổi impact tolerance
    - Sự cố vượt ngưỡng
    - Thay đổi nghĩa vụ hoặc phạm vi dịch vụ
~~~

Hồ sơ thực tế cần liên kết với BIA, risk register, service map, BCP/DRP, vendor register và bằng chứng kiểm thử. Không sử dụng các giá trị minh họa làm tolerance hoặc cam kết vận hành khi chưa được phê duyệt.

## 19. Quản lý thay đổi và rà soát danh mục dịch vụ

Danh mục important business service không phải danh sách cố định. Tổ chức cần rà soát khi:

- Ra mắt hoặc ngừng sản phẩm, dịch vụ hoặc kênh.
- Thay đổi nhóm khách hàng, thị trường hoặc pháp nhân.
- Mở rộng loại dữ liệu hoặc mục đích xử lý.
- Chuyển nền tảng, cloud, địa điểm hoặc nhà cung cấp.
- Thay đổi quy trình, năng lực, giờ hoạt động hoặc cam kết.
- Sự cố cho thấy tác động thực tế lớn hơn đánh giá ban đầu.
- Kiểm thử phát hiện tolerance không thể đáp ứng.
- Có thay đổi về nghĩa vụ, hợp đồng hoặc khẩu vị rủi ro.

Thay đổi cần cập nhật service description, ranh giới, impact tolerance, service map và các kế hoạch liên quan. Nếu dịch vụ mới được xác định là quan trọng, cần gán owner và đưa vào chu kỳ BIA, resilience testing và báo cáo.

## 20. Các lỗi thường gặp khi xác định important business service

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Gọi một ứng dụng là dịch vụ quan trọng | Bỏ qua kết quả đầu cuối và phụ thuộc ngoài ứng dụng | Mô tả dịch vụ theo nhu cầu và kết quả của người nhận |
| Định nghĩa dịch vụ quá rộng | Không thể đo tác động hoặc giao owner rõ | Chia theo kết quả có thể xác định, giữ quan hệ giữa các dịch vụ |
| Định nghĩa quá hẹp theo từng máy chủ | Bỏ sót hành trình dịch vụ và tác động dây chuyền | Lập service map từ đầu đến cuối |
| Chỉ xem doanh thu | Bỏ qua an toàn, quyền lợi khách hàng, nghĩa vụ và tác động xã hội | Dùng nhiều chiều tác động |
| Xếp mọi hệ thống là quan trọng | Không ưu tiên được nguồn lực | Phân biệt service, process, IT service và asset |
| Đặt tolerance theo RTO hiện tại | Ngưỡng phản ánh năng lực hiện có thay vì tác động chấp nhận được | Phân tích tác động độc lập rồi xác định mục tiêu phục hồi |
| Chỉ đo uptime | Bỏ qua giao dịch sai, dữ liệu mất hoặc backlog | Dùng chỉ số kết quả dịch vụ và tác động |
| Giả định phương án thủ công luôn khả thi | Kế hoạch không đủ nhân lực hoặc năng lực khi xảy ra sự cố | Kiểm thử năng lực và điều kiện kích hoạt |
| Không nhận diện phụ thuộc chung | Nhiều dịch vụ cùng thất bại khi một vendor hoặc nền tảng gặp sự cố | Phân tích concentration risk và shared dependency |
| Chỉ lập service map một lần | Sơ đồ lỗi thời sau thay đổi | Rà soát theo sự kiện và change governance |
| Không gán owner đầu cuối | Các nhóm đẩy trách nhiệm cho nhau | Chỉ định service owner và RACI |
| Chỉ kiểm thử thành phần | Không biết dịch vụ đầu cuối có đạt tolerance không | Thực hiện end-to-end service testing |
| Hạ tolerance sau khi kiểm thử thất bại mà không phân tích | Che giấu khoảng trống resilience | Phân tích tác động, phê duyệt và ghi rõ cơ sở điều chỉnh |

## 21. Bài tập thực hành

Một doanh nghiệp cung cấp nền tảng đặt lịch và thanh toán dịch vụ cho khách hàng. Nền tảng gồm ứng dụng mobile, dịch vụ định danh, hệ thống đặt lịch, payment gateway, cơ sở dữ liệu và nhà cung cấp SMS. Khi SMS ngừng hoạt động, khách hàng không nhận được mã xác nhận; khi payment gateway ngừng hoạt động, khách hàng không thể hoàn tất thanh toán; khi cơ sở dữ liệu đặt lịch bị lỗi, nhân viên không thể xác nhận lịch hẹn.

Hãy thực hiện:

1. Đề xuất cách mô tả kết quả dịch vụ đầu cuối và xác định ranh giới.
2. Phân biệt dịch vụ nghiệp vụ với ứng dụng, quy trình và IT service.
3. Đánh giá mức độ quan trọng dựa trên khách hàng, thời gian, khả năng thay thế và nghĩa vụ.
4. Xác định các phụ thuộc về người, quy trình, công nghệ, dữ liệu và vendor.
5. Đề xuất impact tolerance có ít nhất ba chỉ số, kèm đơn vị và cách đo.
6. Phân biệt impact tolerance với RTO, RPO và SLA.
7. Nhận diện concentration risk và điểm lỗi đơn lẻ.
8. Đề xuất phương án duy trì/degraded mode và phục hồi.
9. Xây dựng kịch bản kiểm thử nghiêm trọng nhưng hợp lý.
10. Xác định owner, evidence và chu kỳ rà soát.

**Gợi ý phân tích:** Dịch vụ nên được mô tả theo kết quả khách hàng có thể đặt lịch và hoàn tất thanh toán, sau đó nhận xác nhận. SMS có thể là một kênh xác nhận nhưng cần đánh giá liệu có kênh thay thế; payment gateway và database có thể là phụ thuộc trực tiếp làm dịch vụ không hoàn tất. Tolerance nên xem thời gian không thể đặt lịch, số yêu cầu tồn đọng, giao dịch không xác định và khả năng xử lý thủ công. RTO của database không thay thế ngưỡng tác động đối với toàn bộ hành trình. Kịch bản kiểm thử nên xem đồng thời mất gateway và năng lực đối soát, hoặc mất dịch vụ định danh dùng chung. Kết quả cần được so sánh với tolerance, ghi gap và kiểm thử lại sau remediation.

## 22. Checklist trước khi phê duyệt important business service

- [ ] Dịch vụ được mô tả bằng kết quả đầu cuối cho khách hàng hoặc bên nhận.
- [ ] Điểm bắt đầu, điểm kết thúc và phạm vi được xác định.
- [ ] Nhóm khách hàng, pháp nhân, khu vực và kênh cung cấp được ghi rõ.
- [ ] Tiêu chí quan trọng có căn cứ và được áp dụng nhất quán.
- [ ] Tác động theo thời gian và nhóm dễ bị tổn thương được xem xét.
- [ ] Khả năng thay thế được đánh giá bằng năng lực thực tế.
- [ ] Impact tolerance có chỉ số, ngưỡng, đơn vị, cửa sổ đo và owner.
- [ ] Impact tolerance được phân biệt với RTO, RPO, MTPD và SLA.
- [ ] Service map bao gồm people, process, technology, data, facilities và third parties.
- [ ] Phụ thuộc chung và concentration risk được nhận diện.
- [ ] Shared responsibility và vendor evidence được xem xét.
- [ ] BCP, DRP, incident response và change governance được liên kết.
- [ ] Kịch bản kiểm thử phản ánh tình huống nghiêm trọng nhưng hợp lý.
- [ ] Kết quả kiểm thử được so sánh với impact tolerance.
- [ ] Gap có owner, hành động, thời hạn và tiêu chí xác minh.
- [ ] Service owner và cấp phê duyệt được xác định.
- [ ] Danh mục, service map và tolerance có lịch rà soát, trigger cập nhật.

## 23. Kết luận

Important business service là dịch vụ được xác định dựa trên kết quả đầu cuối mà tổ chức cung cấp và tác động không thể chấp nhận nếu dịch vụ bị gián đoạn hoặc suy giảm. Để quản trị dịch vụ này, tổ chức cần xác định ranh giới, đánh giá mức độ quan trọng, thiết lập impact tolerance, lập service map và nhận diện phụ thuộc cùng rủi ro tập trung. Các kế hoạch BIA, BCP, DR, incident response và kiểm thử phải được liên kết với dịch vụ thực tế. Khi có owner, chỉ số, bằng chứng và cơ chế rà soát rõ ràng, tổ chức có thể ưu tiên nguồn lực đúng chỗ, kiểm tra khả năng chống chịu đầu cuối và đưa ra quyết định dựa trên tác động đối với khách hàng và các bên liên quan.
