# Dependency trong phục hồi

Khi một dịch vụ trọng yếu bị gián đoạn, tổ chức thường tập trung khôi phục chính hệ thống đang gặp lỗi. Tuy nhiên, hệ thống đó có thể chưa thể hoạt động nếu danh tính người dùng chưa sẵn sàng, mạng chưa được khôi phục, khóa mã hóa không truy cập được, dữ liệu chưa đồng bộ hoặc nhà cung cấp phụ thuộc vẫn ngừng dịch vụ. Một ứng dụng có máy chủ khỏe mạnh nhưng không kết nối được cơ sở dữ liệu, DNS hoặc cổng thanh toán vẫn chưa thể cung cấp dịch vụ cho khách hàng.

**Dependency trong phục hồi (phụ thuộc trong phục hồi)** là các quan hệ giữa hoạt động kinh doanh, quy trình, con người, thông tin, công nghệ, cơ sở vật chất và bên thứ ba mà tổ chức cần để duy trì hoặc khôi phục hoạt động sau gián đoạn. Phân tích phụ thuộc giúp xác định thành phần nào phải sẵn sàng trước, thành phần nào có thể khôi phục song song, nơi nào có điểm nghẽn và rủi ro nào có thể làm kế hoạch phục hồi thất bại.

Trong module SECURITY_GOVERNANCE_RISK, quản lý phụ thuộc trong phục hồi liên kết đánh giá tác động kinh doanh, nhận diện tài sản, rủi ro, kiểm soát, nhà cung cấp và kế hoạch liên tục kinh doanh. Tổ chức cần biết một hoạt động trọng yếu cần những nguồn lực nào, các nguồn lực đó phụ thuộc lẫn nhau ra sao, thứ tự khôi phục hợp lý và bằng chứng nào chứng minh khả năng phục hồi đã được kiểm tra.

## 1. Dependency trong phục hồi là gì?

Một dependency là mối quan hệ trong đó hoạt động, dịch vụ hoặc tài sản cần một thành phần khác để thực hiện chức năng. Thành phần được cần đến có thể là nội bộ hoặc bên ngoài; vật lý hoặc kỹ thuật; con người, dữ liệu, thông tin, công nghệ hay dịch vụ.

Ví dụ, quy trình xử lý đơn hàng trực tuyến có thể phụ thuộc vào:

- Nhân viên chăm sóc khách hàng và đội vận hành.
- Hệ thống quản lý đơn hàng.
- Cơ sở dữ liệu khách hàng và đơn hàng.
- Dịch vụ định danh và xác thực.
- Kết nối mạng, DNS và dịch vụ đám mây.
- Cổng thanh toán và nhà cung cấp vận chuyển.
- Dữ liệu cấu hình, khóa mã hóa và tài liệu vận hành.
- Điện, kết nối Internet và địa điểm làm việc.

Nếu một thành phần thiết yếu chưa sẵn sàng, hoạt động có thể không khôi phục được dù các thành phần khác đã hoạt động. Do đó, kế hoạch phục hồi phải xem xét toàn bộ chuỗi phụ thuộc, không chỉ hệ thống được nêu tên trong kế hoạch.

Dependency trong phục hồi có hai chiều quan trọng:

1. **Phụ thuộc để hoạt động:** thành phần nào cần có để quy trình thực hiện được công việc.
2. **Phụ thuộc để phục hồi:** thành phần nào cần có để khôi phục chính quy trình hoặc thành phần khác.

Hai chiều có thể khác nhau. Ví dụ, một ứng dụng cần hệ thống định danh để người dùng đăng nhập trong vận hành bình thường; nhưng để khôi phục hệ thống định danh, đội kỹ thuật có thể cần tài khoản khẩn cấp, thiết bị xác thực độc lập, bản sao cấu hình và hệ thống quản lý khóa. Những điều kiện phục hồi này phải được nhận diện riêng.

## 2. Vì sao phải phân tích phụ thuộc?

Một kế hoạch có thể mô tả đầy đủ các bước khôi phục từng hệ thống nhưng vẫn không khả thi nếu thứ tự hoặc điều kiện phụ thuộc bị bỏ sót.

Phân tích phụ thuộc giúp:

- Xác định đầy đủ nguồn lực cần thiết cho hoạt động trọng yếu.
- Sắp xếp thứ tự khôi phục theo quan hệ tiên quyết.
- Phát hiện điểm nghẽn và thành phần dùng chung.
- Nhận diện phụ thuộc đơn, không có phương án thay thế.
- Xác định rủi ro từ nhà cung cấp và chuỗi cung ứng.
- Đánh giá khả năng đáp ứng RTO, RPO và thời gian gián đoạn tối đa có thể chịu đựng.
- Lập kế hoạch khôi phục theo từng giai đoạn.
- Xác định nguồn lực dự phòng và phương án thay thế.
- Tránh việc khôi phục một thành phần nhưng làm thành phần khác quá tải hoặc mất an toàn.
- Tạo cơ sở cho diễn tập, kiểm thử và đầu tư khả năng phục hồi.

Nếu không hiểu phụ thuộc, tổ chức có thể khôi phục ứng dụng trước khi có dữ liệu, khởi động dịch vụ trước khi hệ thống định danh sẵn sàng, hoặc chuyển sang trung tâm dự phòng nhưng vẫn dùng chung một nhà cung cấp mạng đã bị gián đoạn.

## 3. Phân biệt dependency map, asset inventory và BIA

Ba loại thông tin này bổ trợ nhau nhưng phục vụ mục đích khác nhau.

| Thành phần | Câu hỏi chính | Nội dung |
|---|---|---|
| Asset inventory | Tổ chức có những tài sản nào? | Danh mục hệ thống, thiết bị, dữ liệu, dịch vụ, chủ sở hữu và thuộc tính |
| Business Impact Analysis (BIA) | Hoạt động nào quan trọng và gián đoạn gây tác động gì? | Mức độ trọng yếu, thời gian chịu đựng, RTO, RPO và ưu tiên |
| Dependency map | Hoạt động cần những thành phần nào và chúng liên kết ra sao? | Quan hệ phụ thuộc, hướng phụ thuộc, thứ tự tiên quyết và điểm nghẽn |
| Recovery plan | Làm thế nào để duy trì hoặc khôi phục? | Chiến lược, trình tự, vai trò, nguồn lực, thủ tục và tiêu chí xác minh |

BIA xác định nhu cầu phục hồi. Dependency map giải thích những điều kiện cần để đạt nhu cầu đó. Recovery plan chuyển kết quả thành hành động.

Ví dụ, BIA xác định quy trình thanh toán phải khôi phục trong một khoảng thời gian mục tiêu và chỉ chấp nhận mất dữ liệu trong giới hạn nhất định. Dependency map chỉ ra quy trình này cần IAM, cơ sở dữ liệu giao dịch, mạng, khóa mã hóa, cổng thanh toán và nhân sự trực. Recovery plan xác định cách khôi phục từng thành phần, thứ tự, người thực hiện và cách xác minh.

Không nên xem dependency map là bản sao của sơ đồ kiến trúc. Sơ đồ kiến trúc thường thể hiện cấu trúc kỹ thuật; bản đồ phụ thuộc phục hồi cần thể hiện cả điều kiện nghiệp vụ, con người, nhà cung cấp, dữ liệu, năng lực và thứ tự khôi phục.

## 4. Các nhóm phụ thuộc cần xem xét

Phạm vi phân tích cần rộng hơn hạ tầng công nghệ. Một hoạt động có thể phụ thuộc vào nhiều nhóm nguồn lực.

| Nhóm phụ thuộc | Ví dụ | Câu hỏi phục hồi |
|---|---|---|
| Con người | Nhân viên có kỹ năng, người phê duyệt, chuyên gia trực | Ai có thể thực hiện và ai có quyền quyết định? |
| Quy trình | Hướng dẫn vận hành, phê duyệt, thủ tục thay thế | Quy trình nào phải được khởi động trước? |
| Dữ liệu và thông tin | Cơ sở dữ liệu, hồ sơ, cấu hình, tài liệu, khóa | Dữ liệu nào cần khôi phục và từ nguồn nào? |
| Ứng dụng | ERP, CRM, hệ thống giao dịch, ứng dụng nội bộ | Ứng dụng nào cần hoạt động trước? |
| Hạ tầng | Máy chủ, lưu trữ, mạng, ảo hóa, container | Nền tảng nào là điều kiện tiên quyết? |
| Danh tính và bảo mật | IAM, MFA, PKI, secret store, hệ thống khóa | Có thể xác thực và quản trị an toàn khi hệ thống chính mất không? |
| Cơ sở vật chất | Điện, làm mát, văn phòng, trung tâm dữ liệu | Địa điểm và tiện ích có sẵn không? |
| Viễn thông | Internet, WAN, DNS, thoại, kết nối riêng | Có đường truyền và kênh liên lạc thay thế không? |
| Nhà cung cấp | Cloud, SaaS, MSP, cổng thanh toán, vận chuyển | Nhà cung cấp có cam kết và năng lực phục hồi nào? |
| Tài chính và hậu cần | Ngân sách khẩn cấp, thiết bị thay thế, vận chuyển | Có thể huy động nguồn lực đúng lúc không? |
| Pháp lý và tuân thủ | Nghĩa vụ thông báo, lưu giữ, quyền sử dụng dữ liệu | Có điều kiện nào giới hạn phương án phục hồi không? |
| Khách hàng và đối tác | Dữ liệu đầu vào, xác nhận giao dịch, kênh liên lạc | Bên ngoài cần thực hiện điều gì để dịch vụ hoạt động? |

Không phải mọi phụ thuộc đều có mức độ quan trọng như nhau. Cần gắn mỗi phụ thuộc với hoạt động cụ thể, mức ảnh hưởng khi không sẵn sàng và thời điểm cần có trong quá trình phục hồi.

## 5. Phân biệt phụ thuộc trực tiếp, gián tiếp và dùng chung

### 5.1. Phụ thuộc trực tiếp

Là thành phần mà hoạt động cần tương tác trực tiếp để thực hiện chức năng. Ví dụ, ứng dụng bán hàng cần cơ sở dữ liệu đơn hàng để ghi nhận giao dịch.

### 5.2. Phụ thuộc gián tiếp

Là thành phần không được hoạt động sử dụng trực tiếp nhưng cần thiết để một phụ thuộc khác hoạt động. Ví dụ, cơ sở dữ liệu cần hệ thống lưu trữ, hệ thống lưu trữ cần mạng và nguồn điện.

### 5.3. Phụ thuộc dùng chung

Là thành phần hỗ trợ nhiều hoạt động hoặc dịch vụ. Ví dụ, một nền tảng IAM có thể xác thực người dùng cho ERP, CRM, cổng khách hàng và hệ thống hỗ trợ.

Phụ thuộc dùng chung có thể tạo tác động lan rộng. Nếu một thành phần dùng chung ngừng hoạt động, nhiều quy trình có thể đồng thời không khôi phục được. Vì vậy, cần xác định mức độ tập trung và phương án dự phòng cho các thành phần này.

### 5.4. Phụ thuộc ẩn

Là quan hệ không được ghi trong tài liệu chính thức hoặc chỉ xuất hiện khi xảy ra gián đoạn. Ví dụ, một nhóm vận hành cần tài khoản email công ty để nhận mã xác thực khôi phục, trong khi email lại phụ thuộc vào hệ thống định danh đang gặp sự cố.

Phụ thuộc ẩn thường được phát hiện qua phỏng vấn, diễn tập, phân tích nhật ký, kiểm tra quy trình và thử nghiệm phục hồi thực tế.

## 6. Xác định phụ thuộc từ hoạt động kinh doanh

Nên bắt đầu từ hoạt động và kết quả cần duy trì, sau đó truy ngược các nguồn lực cần thiết. Nếu bắt đầu chỉ từ danh sách máy chủ, tổ chức có thể bỏ sót quy trình, nhân sự, đối tác và dữ liệu cần thiết.

Một cách tiếp cận:

1. Chọn hoạt động hoặc dịch vụ đã được BIA xác định là trọng yếu.
2. Mô tả đầu vào, đầu ra, khách hàng và thời điểm hoạt động.
3. Xác định các bước nghiệp vụ chính.
4. Hỏi từng bước cần con người, dữ liệu, ứng dụng, hạ tầng và bên ngoài nào.
5. Xác định các thành phần phụ thuộc của từng nguồn lực.
6. Ghi hướng quan hệ, chủ sở hữu và thời điểm cần sẵn sàng.
7. Xác minh với người trực tiếp vận hành.
8. Kiểm tra quan hệ trong tình huống gián đoạn và phục hồi.

Ví dụ, hoạt động xử lý yêu cầu hỗ trợ khách hàng có thể cần nhân viên, hệ thống ticket, dữ liệu khách hàng, email, điện thoại và nền tảng định danh. Nếu email ngừng hoạt động, nhóm có thể cần kênh liên lạc thay thế. Nếu hệ thống ticket không sẵn sàng, quy trình thủ công có thể cần biểu mẫu và nơi lưu trữ an toàn.

## 7. Lập bản đồ quan hệ phụ thuộc

Dependency map biểu diễn quan hệ giữa hoạt động và các thành phần cần thiết. Bản đồ có thể dùng sơ đồ, bảng hoặc mô hình dữ liệu; điều quan trọng là có thể truy vết, cập nhật và dùng để lập trình tự phục hồi.

Một sơ đồ đơn giản:

~~~text
Hoạt động xử lý đơn hàng
       |
       +--> Nhân viên và quy trình vận hành
       |
       +--> Ứng dụng quản lý đơn hàng
       |        |
       |        +--> IAM / xác thực
       |        +--> Cơ sở dữ liệu đơn hàng
       |        |        |
       |        |        +--> Lưu trữ
       |        |        +--> Khóa mã hóa
       |        +--> DNS và mạng
       |
       +--> Cổng thanh toán bên ngoài
       |
       +--> Dịch vụ vận chuyển
       |
       +--> Dữ liệu và tài liệu vận hành
~~~

Bản đồ cần thể hiện ít nhất:

- Nút nguồn và nút phụ thuộc.
- Hướng quan hệ: thành phần nào cần thành phần nào.
- Loại quan hệ: bắt buộc, có điều kiện hoặc có thể thay thế.
- Mức độ trọng yếu và thời điểm cần sẵn sàng.
- Chủ sở hữu và đầu mối liên hệ.
- Phương án thay thế hoặc dự phòng.
- Nguồn xác minh và ngày cập nhật.

Với hệ thống lớn, có thể chia bản đồ theo dịch vụ, miền nghiệp vụ hoặc kịch bản. Cần có liên kết giữa các bản đồ để không mất quan hệ xuyên hệ thống.

## 8. Ghi nhận mức độ và tính chất của dependency

Không phải phụ thuộc nào cũng phải khôi phục trước mọi thành phần khác. Cần mô tả mức độ cần thiết và khả năng thay thế.

Có thể dùng các loại sau:

| Loại quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Bắt buộc | Không thể thực hiện hoạt động nếu thành phần không sẵn sàng | Cơ sở dữ liệu giao dịch cần cho xử lý đơn |
| Có điều kiện | Chỉ cần trong một số chức năng hoặc tình huống | Dịch vụ báo cáo cần khi xuất báo cáo cuối ngày |
| Có thể thay thế | Có phương án khác được phê duyệt | Kênh Internet chính có kết nối dự phòng |
| Tạm thời | Chỉ cần trong giai đoạn khôi phục | Công cụ chuyển dữ liệu chỉ cần khi migration |
| Hỗ trợ | Giúp vận hành hiệu quả nhưng có thể trì hoãn trong giới hạn | Dashboard phân tích không thiết yếu |
| Chia sẻ | Nhiều hoạt động cùng phụ thuộc vào một thành phần | IAM hoặc nền tảng DNS dùng chung |

Ngoài loại quan hệ, nên ghi:

- Thời điểm cần thành phần: ngay khi bắt đầu, trước một bước cụ thể hoặc sau khi dịch vụ hoạt động.
- Mức năng lực tối thiểu: công suất, dung lượng, số người hoặc băng thông.
- Thời gian sẵn sàng cần thiết.
- Mức dữ liệu cần có.
- Điều kiện bảo mật và quyền truy cập.
- Phương án thay thế và giới hạn của phương án đó.

## 9. Liên kết dependency với BIA, MTPD, RTO và RPO

Phân tích phụ thuộc cần gắn với mục tiêu phục hồi để xác định thành phần nào phải sẵn sàng và khi nào.

- **MTPD (Maximum Tolerable Period of Disruption):** khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu đựng trước khi tác động trở nên không thể chấp nhận.
- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục hoạt động hoặc hệ thống về mức cần thiết.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.
- **Mức dịch vụ tối thiểu:** năng lực hoặc chức năng thấp nhất cần có để tiếp tục hoạt động trong giai đoạn phục hồi.

RTO thường phải nhỏ hơn MTPD và cần tính đến thời gian cần để kiểm tra, xác minh và chuyển giao sau khi khôi phục. RPO không phải thời gian khôi phục; nó mô tả điểm dữ liệu có thể khôi phục và mức mất dữ liệu chấp nhận được.

Ví dụ, một hoạt động có RTO mục tiêu 4 giờ và RPO 15 phút. Nếu cơ sở dữ liệu cần 3 giờ để khôi phục, IAM cần 2 giờ và mạng cần 1 giờ, không thể đơn giản cộng các con số nếu các hoạt động có thể chạy song song. Cần xác định quan hệ tiên quyết, thời điểm bắt đầu, thời gian kiểm tra và các điều kiện sẵn sàng.

Mục tiêu của từng thành phần cần được suy ra từ nhu cầu của hoạt động và kiến trúc phục hồi, không nên sao chép RTO của hoạt động cho mọi hệ thống phụ thuộc. Một thành phần có thể cần khôi phục sớm hơn hoạt động chính vì nó là điều kiện tiên quyết.

## 10. Xác định thứ tự phục hồi và đường găng

Khi nhiều thành phần phụ thuộc lẫn nhau, tổ chức cần lập trình tự khôi phục. Một số hoạt động có thể chạy song song; một số phải chờ thành phần tiên quyết.

Ví dụ, một quy trình có thể cần:

1. Khôi phục nguồn điện và kết nối.
2. Khôi phục nền tảng ảo hóa hoặc đám mây.
3. Khôi phục lưu trữ và cơ sở dữ liệu.
4. Khôi phục dịch vụ định danh và quản lý khóa theo thứ tự khả thi.
5. Khởi động ứng dụng.
6. Kiểm tra tích hợp và dữ liệu.
7. Mở dịch vụ cho người dùng theo từng nhóm.
8. Theo dõi và xác nhận mức dịch vụ.

**Đường găng (critical path)** là chuỗi công việc phụ thuộc mà độ trễ của một công việc có thể làm chậm thời điểm hoàn thành toàn bộ mục tiêu. Nếu một thành phần nằm trên đường găng không có phương án thay thế, nó có thể quyết định thời gian phục hồi.

Cần tính cả thời gian chờ nhà cung cấp, phê duyệt, cấp quyền, kiểm tra dữ liệu và xác minh nghiệp vụ. Thời gian khởi động máy chủ không đồng nghĩa với thời gian dịch vụ sẵn sàng.

### Phân biệt khôi phục tuần tự và song song

- **Tuần tự:** bước sau chỉ bắt đầu khi bước trước hoàn tất và được xác minh.
- **Song song:** các bước độc lập có thể được thực hiện đồng thời để rút ngắn thời gian.
- **Có điều kiện:** bước có thể bắt đầu nhưng chỉ hoàn tất khi một phụ thuộc được xác nhận.

Kế hoạch cần nêu rõ quan hệ này. Không nên giả định mọi đội đều có thể làm việc song song nếu họ dùng chung nhân sự, quyền truy cập hoặc môi trường.

## 11. Phát hiện điểm nghẽn và phụ thuộc đơn

**Điểm nghẽn (bottleneck)** là thành phần hoặc năng lực giới hạn tốc độ phục hồi của toàn bộ hoạt động. **Phụ thuộc đơn (single point of dependency)** là thành phần mà khi mất đi không có phương án thay thế đủ khả thi trong thời gian cần thiết.

Ví dụ:

- Chỉ một người nắm thông tin khôi phục hệ thống.
- Một nhà cung cấp duy nhất quản lý khóa mã hóa.
- Một kết nối mạng duy nhất phục vụ cả trung tâm chính và dự phòng.
- Một hệ thống định danh dùng chung cho mọi dịch vụ nhưng không có cơ chế truy cập khẩn cấp.
- Một bản sao lưu nằm trong cùng môi trường chịu ảnh hưởng bởi sự cố.
- Một quy trình chỉ có thể thực hiện tại một địa điểm bị gián đoạn.

Để phát hiện, hãy hỏi:

- Có bao nhiêu phương án độc lập để cung cấp thành phần này?
- Phương án dự phòng có thực sự độc lập không?
- Có dùng chung điện, mạng, danh tính, nhà cung cấp hoặc khu vực địa lý không?
- Có người thay thế đủ năng lực không?
- Có thể phục hồi khi thành phần chính mất hoàn toàn không?
- Phương án thay thế đã được kiểm thử chưa?

Không nên kết luận có dự phòng chỉ vì tồn tại một hệ thống thứ hai. Nếu cả hai hệ thống dùng chung nguồn điện, cùng vùng lỗi, cùng tài khoản quản trị hoặc cùng nhà cung cấp phụ, chúng có thể cùng bị ảnh hưởng.

## 12. Phân tích phụ thuộc nhà cung cấp và chuỗi cung ứng

Nhà cung cấp có thể là một phần không thể thiếu của chuỗi phục hồi. Tổ chức cần biết dịch vụ nào được thuê ngoài, mức phụ thuộc, cam kết phục hồi và khả năng phối hợp khi xảy ra gián đoạn.

Các câu hỏi cần xác minh:

- Nhà cung cấp hỗ trợ hoạt động nào và tài sản nào?
- Dịch vụ có phụ thuộc nhà thầu phụ hoặc nền tảng khác không?
- SLA, RTO và RPO của nhà cung cấp được xác định thế nào?
- Nhà cung cấp có thông báo sự cố và cập nhật trạng thái không?
- Có đầu mối trực và cơ chế chuyển cấp ngoài giờ không?
- Tổ chức có thể truy cập dữ liệu, cấu hình và bằng chứng khi dịch vụ gián đoạn không?
- Có phương án chuyển đổi hoặc nhà cung cấp thay thế không?
- Thời gian chuyển đổi có phù hợp MTPD và RTO không?
- Điều khoản hợp đồng có quy định hỗ trợ phục hồi, hoàn trả và chấm dứt không?

SLA của nhà cung cấp không tự động bảo đảm RTO của hoạt động nội bộ. Tổ chức cần cộng thêm thời gian phát hiện, liên hệ, xác minh, tích hợp, kiểm thử và đưa dịch vụ vào sử dụng.

Với nhà cung cấp trọng yếu, cần đánh giá khả năng phục hồi của họ và các phụ thuộc bậc hai. Nếu không có đủ thông tin, cần ghi nhận giới hạn và xem xét biện pháp bổ sung như dự phòng, lưu bản sao độc lập hoặc giảm mức phụ thuộc.

## 13. Phụ thuộc con người, kỹ năng và quyền quyết định

Một kế hoạch phục hồi có thể thất bại nếu chỉ có một người biết thực hiện hoặc người có quyền phê duyệt không thể liên lạc.

Cần xác định:

- Vai trò cần thiết ở từng bước phục hồi.
- Kỹ năng và quyền truy cập cần có.
- Số lượng người tối thiểu để vận hành.
- Người thay thế và cơ chế bàn giao.
- Khả năng làm việc từ xa hoặc tại địa điểm thay thế.
- Cách liên lạc khi email hoặc hệ thống danh bạ không hoạt động.
- Quyền phê duyệt khẩn cấp và giới hạn của quyền đó.
- Tài liệu, runbook và tri thức cần được duy trì.

Đào tạo chéo giúp giảm phụ thuộc vào một cá nhân. Diễn tập cần kiểm tra liệu người thay thế có thể thực hiện quy trình mà không cần sự hỗ trợ của người nắm tri thức ban đầu hay không.

Thông tin liên hệ và tài liệu khẩn cấp nên có bản truy cập độc lập với hệ thống có thể bị gián đoạn. Tuy nhiên, cần bảo vệ chúng bằng quyền truy cập, mã hóa và cơ chế kiểm soát phù hợp.

## 14. Phụ thuộc dữ liệu, sao lưu và khóa mã hóa

Khôi phục ứng dụng mà không có dữ liệu đúng hoặc không thể giải mã dữ liệu sẽ không tạo ra dịch vụ có thể sử dụng.

Cần lập bản đồ:

- Nguồn dữ liệu và hệ thống có thẩm quyền.
- Cơ sở dữ liệu chính, bản sao, snapshot và bản lưu trữ.
- Tần suất sao lưu và thời điểm dữ liệu có thể khôi phục.
- Phụ thuộc giữa ứng dụng, schema và phiên bản dữ liệu.
- Khóa mã hóa, dịch vụ quản lý khóa và quyền truy cập.
- Nhật ký giao dịch và cơ chế đồng bộ.
- Quy trình kiểm tra tính toàn vẹn sau phục hồi.
- Nghĩa vụ lưu giữ, bảo toàn và quyền riêng tư.

Một số tình huống cần đặc biệt chú ý:

**Bản sao lưu phụ thuộc vào môi trường chính:** nếu bản sao lưu cùng tài khoản, cùng miền quản trị hoặc cùng vùng lỗi, một sự cố có thể làm mất cả hai.

**Khóa mã hóa không sẵn sàng:** dữ liệu đã phục hồi nhưng không thể giải mã nếu khóa hoặc quyền truy cập khóa bị mất.

**Dữ liệu lệch phiên bản:** ứng dụng mới có thể không tương thích với dữ liệu cũ hoặc schema chưa được chuyển đổi đúng.

**Sao lưu không nhất quán:** các thành phần giao dịch có thể được khôi phục về những thời điểm khác nhau, gây sai lệch quan hệ dữ liệu.

Vì vậy, kiểm thử phục hồi cần xác minh dữ liệu có thể đọc, giải mã, đối chiếu và được ứng dụng sử dụng đúng.

## 15. Phụ thuộc định danh, mạng và dịch vụ nền tảng

Một số dịch vụ nền tảng có vai trò như điều kiện tiên quyết cho nhiều hệ thống khác.

### Danh tính và xác thực

IAM, SSO, MFA, PKI và dịch vụ quản lý khóa có thể cần thiết để truy cập hệ thống và thực hiện phục hồi. Cần có phương án truy cập khẩn cấp được kiểm soát, có giám sát và không phụ thuộc hoàn toàn vào hệ thống đang được khôi phục.

### DNS và mạng

DNS, định tuyến, firewall, VPN, kết nối Internet và mạng nội bộ có thể ngăn ứng dụng truy cập lẫn nhau. Kế hoạch cần xác định cấu hình, quyền quản trị, bản sao và phương án liên lạc thay thế.

### Nền tảng điện toán và lưu trữ

Ảo hóa, container platform, orchestration, storage, database service và cloud control plane có thể tạo phụ thuộc theo tầng. Cần biết thành phần nào phải khôi phục trước và thành phần nào có thể dùng dịch vụ thay thế.

### Giám sát và công cụ vận hành

Hệ thống log, cảnh báo, quản lý cấu hình và công cụ triển khai có thể cần thiết để xác minh phục hồi. Nếu chúng nằm trong cùng miền lỗi, cần phương án giám sát độc lập.

## 16. Phụ thuộc cơ sở vật chất và tiện ích

Phục hồi công nghệ vẫn cần điều kiện vật lý. Tổ chức nên xem xét:

- Nguồn điện chính, máy phát và nhiên liệu.
- Hệ thống làm mát và kiểm soát môi trường.
- Kết nối viễn thông và nhà mạng.
- Địa điểm thay thế và khả năng tiếp cận.
- Thiết bị đầu cuối, thiết bị mạng và phụ tùng.
- Khu vực làm việc cho đội phục hồi.
- An ninh vật lý và quyền ra vào.
- Vận chuyển thiết bị, tài liệu và nhân sự.
- Nguồn cung vật tư và dịch vụ sửa chữa.

Một trung tâm dự phòng có thể không độc lập nếu nằm cùng khu vực chịu rủi ro thiên tai, dùng chung tuyến điện hoặc cùng nhà mạng. Cần đánh giá các miền lỗi chung và kiểm tra khả năng vận hành thực tế.

## 17. Ma trận dependency và các trường dữ liệu

Một ma trận giúp chuyển bản đồ phụ thuộc thành thông tin có thể quản lý và cập nhật.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Dependency ID | Mã quan hệ duy nhất |
| Hoạt động/dịch vụ phụ thuộc | Hoạt động cần thành phần |
| Thành phần được yêu cầu | Người, hệ thống, dữ liệu, nhà cung cấp hoặc tiện ích |
| Dependency owner | Người xác nhận quan hệ và khả năng sẵn sàng |
| Loại phụ thuộc | Bắt buộc, có điều kiện, thay thế, dùng chung |
| Hướng quan hệ | Thành phần nào cần thành phần nào |
| Thời điểm cần | Giai đoạn phục hồi phải có thành phần |
| Mức năng lực tối thiểu | Công suất, dung lượng, số người hoặc mức dịch vụ |
| RTO/RPO liên quan | Mục tiêu phục hồi áp dụng |
| Phương án thay thế | Cách duy trì nếu phụ thuộc chính không sẵn sàng |
| Nhà cung cấp/phụ thuộc tiếp | Chuỗi phụ thuộc sâu hơn |
| Miền lỗi chung | Điện, mạng, vùng cloud, tài khoản hoặc địa điểm dùng chung |
| Bằng chứng | Hợp đồng, sơ đồ, kiểm thử và xác nhận |
| Ngày xác minh | Thời điểm kiểm tra gần nhất |
| Trạng thái | Đã xác minh, cần cập nhật, có rủi ro hoặc chưa rõ |

### Ví dụ ma trận

| Hoạt động | Phụ thuộc | Loại | Thời điểm cần | Phương án dự phòng |
|---|---|---|---|---|
| Xử lý đơn hàng | IAM | Bắt buộc | Trước khi người dùng truy cập | Tài khoản khẩn cấp có kiểm soát |
| Xử lý đơn hàng | Cơ sở dữ liệu | Bắt buộc | Trước khi mở giao dịch | Bản sao phục hồi đã kiểm thử |
| Xử lý đơn hàng | Cổng thanh toán | Bắt buộc cho thanh toán trực tuyến | Trước khi xử lý giao dịch | Phương thức thanh toán thay thế đã phê duyệt |
| Hỗ trợ khách hàng | Hệ thống ticket | Có thể thay thế tạm thời | Khi bắt đầu tiếp nhận yêu cầu | Quy trình ghi nhận thủ công an toàn |
| Báo cáo quản trị | Dashboard phân tích | Có điều kiện | Sau khi dịch vụ chính ổn định | Báo cáo trích xuất từ nguồn chuẩn |

Giá trị minh họa không thay thế đánh giá thực tế. Mỗi phương án dự phòng cần được kiểm tra về năng lực, quyền truy cập, bảo mật và thời gian kích hoạt.

## 18. Ưu tiên phụ thuộc và thứ tự phục hồi

Ưu tiên cần dựa trên mức độ trọng yếu của hoạt động, quan hệ tiên quyết và thời gian cần thiết. Không nên chỉ khôi phục theo thứ tự hệ thống có sẵn hoặc theo thứ tự dễ làm nhất.

Một cách sắp xếp:

1. Xác định hoạt động trọng yếu và mục tiêu phục hồi.
2. Liệt kê tất cả phụ thuộc trực tiếp và gián tiếp.
3. Đánh dấu phụ thuộc bắt buộc và có thể thay thế.
4. Xác định thành phần dùng chung và điểm nghẽn.
5. Ước tính thời gian phục hồi và thời gian chờ.
6. Xác định bước có thể chạy song song.
7. Tính đường găng và khoảng dự phòng.
8. Sắp xếp các đợt phục hồi.
9. Xác định điều kiện chuyển từ mức dịch vụ tối thiểu sang đầy đủ.
10. Xác nhận với chủ sở hữu nghiệp vụ và vận hành.

### Không chỉ dựa vào RTO riêng lẻ

Một hệ thống có RTO dài hơn có thể cần khôi phục trước nếu nó là điều kiện cho nhiều hoạt động có RTO ngắn. Ngược lại, một hệ thống có RTO ngắn nhưng chỉ hỗ trợ chức năng phụ có thể được khôi phục sau khi dịch vụ thiết yếu đã hoạt động.

Cần phân biệt:

- **Ưu tiên nghiệp vụ:** hoạt động nào cần được khôi phục trước.
- **Ưu tiên kỹ thuật:** thành phần nào phải có trước để hoạt động khác khởi động.
- **Ưu tiên nguồn lực:** nhân sự, thiết bị hoặc nhà cung cấp nào đang khan hiếm.
- **Ưu tiên dữ liệu:** tập dữ liệu nào cần khôi phục trước để bảo đảm tính nhất quán.

Các ưu tiên này phải được phối hợp. Nếu nhiều hoạt động cùng cần một thành phần hoặc đội kỹ thuật, cần có quyết định phân bổ nguồn lực và ghi rõ đánh đổi.

## 19. Quản lý phụ thuộc vòng tròn và phụ thuộc ngược

Phụ thuộc vòng tròn xảy ra khi A cần B để hoạt động nhưng B lại cần A để khởi động hoặc quản trị. Một ví dụ thường gặp là công cụ quản trị cần đăng nhập qua IAM, trong khi IAM lại cần công cụ quản trị đó để khôi phục.

Các trường hợp có thể gồm:

- Hệ thống khôi phục cần email nhưng email cần hệ thống khôi phục.
- IAM cần DNS, nhưng DNS console lại cần IAM.
- Công cụ backup cần nền tảng cloud control plane, trong khi control plane cần dữ liệu hoặc khóa được bảo vệ bởi backup.
- Đội phục hồi cần tài liệu trong hệ thống lưu trữ đang bị gián đoạn.
- Quy trình phê duyệt cần người quản lý nhưng người quản lý chỉ có thể liên lạc qua kênh bị ảnh hưởng.

Cách xử lý:

1. Xác định quan hệ vòng tròn trong bản đồ.
2. Tìm bước khởi động độc lập hoặc đường truy cập thay thế.
3. Thiết lập tài khoản khẩn cấp, bản sao cấu hình hoặc kênh liên lạc ngoài băng (out-of-band) có kiểm soát.
4. Lưu tài liệu phục hồi ở vị trí độc lập và bảo vệ phù hợp.
5. Xác định người có quyền kích hoạt cơ chế dự phòng.
6. Kiểm thử việc sử dụng khi hệ thống chính không sẵn sàng.
7. Thu hồi hoặc đóng quyền tạm thời sau khi phục hồi.

Một phương án độc lập phải thực sự không phụ thuộc vào cùng miền lỗi. Ví dụ, một tài khoản khẩn cấp vẫn không hữu ích nếu xác thực MFA của nó phụ thuộc hoàn toàn vào điện thoại hoặc dịch vụ định danh đang ngừng hoạt động.

## 20. Quản lý thay đổi trong dependency map

Phụ thuộc thay đổi khi tổ chức triển khai hệ thống mới, thay nhà cung cấp, chuyển vùng dữ liệu, sửa kiến trúc, thay đổi nhân sự hoặc điều chỉnh quy trình.

Các sự kiện cần kích hoạt rà soát:

- Thêm hoặc loại bỏ một ứng dụng hay dịch vụ.
- Thay đổi luồng dữ liệu hoặc tích hợp.
- Thay nhà cung cấp, nhà thầu phụ hoặc nhà mạng.
- Thay đổi cơ chế xác thực, khóa hoặc quản lý bí mật.
- Thay đổi địa điểm, vùng cloud hoặc trung tâm dữ liệu.
- Thay đổi RTO, RPO hoặc mức dịch vụ tối thiểu.
- Thay đổi chủ sở hữu hoặc đội vận hành.
- Phát hiện phụ thuộc mới trong sự cố hoặc diễn tập.
- Thay đổi hợp đồng, SLA hoặc điều kiện hỗ trợ.
- Thay đổi nghĩa vụ tuân thủ ảnh hưởng đến phương án phục hồi.

Quy trình cập nhật nên gồm: đề xuất thay đổi, xác định bản đồ và kế hoạch bị ảnh hưởng, xác minh với chủ sở hữu, đánh giá rủi ro, phê duyệt, cập nhật tài liệu, truyền thông và kiểm tra lại khi cần.

Không nên chỉ cập nhật sơ đồ kiến trúc mà bỏ qua kế hoạch phục hồi, danh sách liên hệ, hợp đồng, runbook và hồ sơ BIA.

## 21. Kiểm thử phụ thuộc và diễn tập phục hồi

Bản đồ phụ thuộc chỉ có giá trị khi được xác minh. Phỏng vấn hoặc tài liệu có thể không phản ánh hành vi thực tế khi một thành phần bị mất.

Các hình thức kiểm thử:

- **Walkthrough:** đi qua từng bước và xác minh phụ thuộc, vai trò, đầu vào và đầu ra.
- **Tabletop exercise:** thảo luận kịch bản gián đoạn và quyết định phục hồi.
- **Technical recovery test:** khôi phục một thành phần hoặc dịch vụ trong môi trường kiểm thử.
- **Dependency failure test:** giả lập hoặc kiểm tra có kiểm soát khi một phụ thuộc không sẵn sàng.
- **End-to-end recovery exercise:** kiểm tra toàn bộ chuỗi từ nguồn lực nền tảng đến hoạt động nghiệp vụ.
- **Supplier exercise:** xác minh nhà cung cấp có thể thực hiện cam kết và phối hợp theo kế hoạch.

Cần kiểm tra không chỉ việc hệ thống khởi động mà cả khả năng hoạt động nghiệp vụ. Ví dụ, đăng nhập thành công chưa chứng minh quy trình đơn hàng có thể hoàn tất; cần kiểm tra dữ liệu, tích hợp, phê duyệt và kết quả đầu ra.

### Tiêu chí kiểm thử

- Phụ thuộc đã được nhận diện đầy đủ trong phạm vi.
- Thứ tự phục hồi khả thi.
- Nguồn lực và người thực hiện sẵn sàng.
- Mục tiêu RTO/RPO đạt theo tiêu chí.
- Dữ liệu được kiểm tra tính toàn vẹn.
- Phương án thay thế hoạt động trong giới hạn.
- Không tạo ra điểm yếu an ninh mới.
- Các phụ thuộc ngoài tổ chức được xác nhận.
- Bằng chứng và bài học được lưu.

## 22. Chỉ số quản lý dependency trong phục hồi

Chỉ số giúp đánh giá mức độ hiểu và kiểm soát phụ thuộc.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ hoạt động trọng yếu có dependency map được xác minh | Đo mức bao phủ |
| Tỷ lệ phụ thuộc trọng yếu có owner | Đo trách nhiệm |
| Tỷ lệ phụ thuộc có phương án thay thế đã kiểm thử | Đo khả năng dự phòng |
| Số phụ thuộc đơn chưa có biện pháp xử lý | Nhận diện điểm yếu |
| Số phụ thuộc ẩn phát hiện qua diễn tập | Đánh giá chất lượng lập bản đồ |
| Tỷ lệ phụ thuộc nhà cung cấp có thông tin phục hồi được xác minh | Đo mức sẵn sàng chuỗi cung ứng |
| Tỷ lệ kịch bản phục hồi đạt RTO/RPO | Đo khả năng thực tế |
| Số vòng phụ thuộc chưa được giải quyết | Theo dõi rủi ro khởi động |
| Tỷ lệ bản đồ được cập nhật sau thay đổi | Đo kỷ luật cập nhật |
| Số hành động khắc phục quá hạn | Theo dõi điểm yếu tồn tại |

Cần định nghĩa rõ phạm vi, tử số, mẫu số, kỳ đo và nguồn dữ liệu. Không nên đặt mục tiêu loại bỏ mọi phụ thuộc đơn nếu chi phí không hợp lý; cần đánh giá rủi ro, mức chấp nhận và biện pháp bù trừ có căn cứ.

## 23. Bằng chứng và hồ sơ quản trị

Hồ sơ cần chứng minh tổ chức đã xác định phụ thuộc, đánh giá mức độ quan trọng, phân công trách nhiệm và kiểm thử khả năng phục hồi.

Bằng chứng có thể gồm:

- BIA và danh sách hoạt động trọng yếu.
- Danh mục tài sản, dịch vụ và chủ sở hữu.
- Dependency map và ma trận quan hệ.
- Sơ đồ kiến trúc, luồng dữ liệu và tích hợp.
- Danh mục nhà cung cấp, SLA và thông tin liên hệ khẩn cấp.
- RTO, RPO, MTPD và mức dịch vụ tối thiểu.
- Kế hoạch phục hồi và trình tự khôi phục.
- Danh sách phụ thuộc đơn và phương án xử lý.
- Kết quả kiểm thử, diễn tập và xác minh nhà cung cấp.
- Nhật ký thay đổi bản đồ và phê duyệt.
- Rủi ro còn lại, ngoại lệ và kế hoạch hành động.
- Biên bản rà soát sau diễn tập hoặc sự cố thực tế.

Bằng chứng cần có nguồn, phiên bản, ngày xác minh, người chịu trách nhiệm và phạm vi. Sơ đồ không có ngày cập nhật hoặc owner có thể không còn đáng tin cậy khi kiến trúc thay đổi.

## 24. Ví dụ thực hành: Phục hồi dịch vụ bán hàng trực tuyến

Một doanh nghiệp bán lẻ vận hành nền tảng bán hàng trực tuyến. Hoạt động tiếp nhận và xử lý đơn hàng cần cổng web, API, cơ sở dữ liệu, IAM, DNS, mạng, dịch vụ thanh toán, dịch vụ vận chuyển và đội vận hành.

### 24.1. Xác định hoạt động và mục tiêu

BIA xác định xử lý đơn hàng là hoạt động trọng yếu. Tổ chức đặt mục tiêu phục hồi và mức mất dữ liệu chấp nhận được theo kết quả BIA đã được phê duyệt.

### 24.2. Bản đồ phụ thuộc

~~~text
Tiếp nhận và xử lý đơn hàng
  |
  +--> Nhân viên vận hành / hỗ trợ
  |
  +--> Web và API
  |      |
  |      +--> DNS / mạng
  |      +--> IAM / xác thực
  |      +--> Cơ sở dữ liệu đơn hàng
  |             |
  |             +--> Storage / backup
  |             +--> KMS / khóa mã hóa
  |
  +--> Cổng thanh toán
  |
  +--> Dịch vụ vận chuyển
  |
  +--> Giám sát và cảnh báo
~~~

### 24.3. Xác định thứ tự phục hồi

Có thể cần khôi phục kết nối và nền tảng trước, sau đó bảo đảm quyền truy cập quản trị, khóa, lưu trữ và cơ sở dữ liệu sẵn sàng. Khi dữ liệu đã được kiểm tra, ứng dụng và API được khởi động, tích hợp thanh toán và vận chuyển được xác minh, rồi mới mở lưu lượng cho khách hàng.

Một số hoạt động có thể chạy song song, như chuẩn bị nhân sự, xác minh nhà cung cấp và kiểm tra cấu hình. Thứ tự thực tế cần dựa vào kiến trúc và kết quả diễn tập.

### 24.4. Phát hiện điểm nghẽn

Nhóm phát hiện KMS và IAM cùng phụ thuộc vào một tài khoản quản trị duy nhất. Nếu tài khoản này không thể truy cập, cả việc giải mã dữ liệu và quản trị hệ thống đều có thể bị chậm.

Hành động có thể gồm thiết kế cơ chế truy cập khẩn cấp độc lập, phân tách quyền, lưu tài liệu phục hồi an toàn và kiểm thử định kỳ. Cơ chế khẩn cấp phải có giám sát và được thu hồi hoặc rà soát sau khi sử dụng.

### 24.5. Xác minh phục hồi

Không chỉ kiểm tra trang web mở được. Nhóm cần xác minh đăng nhập, tạo đơn, lưu dữ liệu, thanh toán thử theo môi trường phù hợp, gửi thông tin vận chuyển, đối chiếu giao dịch và kiểm tra nhật ký. Chủ sở hữu nghiệp vụ xác nhận mức dịch vụ tối thiểu trước khi mở rộng lưu lượng.

## 25. Ví dụ thực hành: Phụ thuộc IAM trong phục hồi

Một tổ chức sử dụng SSO và MFA tập trung cho hầu hết hệ thống quản trị. Khi nền tảng IAM gặp sự cố, đội phục hồi không thể đăng nhập vào cloud console, công cụ sao lưu và hệ thống giám sát để xử lý.

### Phân tích

IAM là phụ thuộc dùng chung và có thể tạo vòng phụ thuộc: đội phục hồi cần IAM để quản trị các hệ thống, trong khi IAM lại cần hạ tầng và quyền quản trị để khôi phục.

### Biện pháp quản lý

- Xác định hệ thống và vai trò phụ thuộc vào IAM.
- Duy trì tài khoản khẩn cấp có phạm vi tối thiểu và quyền kiểm soát chặt.
- Bảo vệ thông tin xác thực và phương thức MFA dự phòng.
- Tách quyền quản trị IAM khỏi quyền quản trị các thành phần phụ thuộc.
- Lưu bản sao cấu hình, quy trình và thông tin liên hệ ở nơi độc lập.
- Kiểm thử đăng nhập và khả năng sử dụng tài khoản khẩn cấp trong diễn tập.
- Ghi nhật ký và rà soát mọi lần sử dụng.
- Thu hồi hoặc xoay vòng bí mật sau khi tình huống kết thúc.

Cần tránh tạo tài khoản khẩn cấp không được giám sát hoặc có quyền quá rộng. Mục tiêu là duy trì khả năng phục hồi mà vẫn bảo đảm trách nhiệm và khả năng truy vết.

## 26. Những sai lầm thường gặp

**Chỉ lập danh sách hệ thống.** Phục hồi còn phụ thuộc con người, dữ liệu, nhà cung cấp, tiện ích, quyền và quy trình.

**Chỉ ghi phụ thuộc trực tiếp.** Thành phần gián tiếp hoặc dùng chung có thể là điểm nghẽn thực sự.

**Tin rằng có hệ thống dự phòng là đủ.** Cần kiểm tra miền lỗi chung, quyền truy cập, dữ liệu, năng lực và khả năng kích hoạt.

**Cộng tất cả RTO một cách máy móc.** Cần phân tích bước tuần tự, song song, thời gian chờ và đường găng.

**Không xem xét IAM, DNS và khóa mã hóa.** Những nền tảng này có thể ngăn chính hoạt động phục hồi.

**Bỏ qua nhà thầu phụ.** Phụ thuộc có thể kéo dài qua nhiều tầng nhà cung cấp.

**Không kiểm tra năng lực tối thiểu.** Một dịch vụ có thể hoạt động nhưng không đủ công suất để phục vụ nhu cầu thiết yếu.

**Không xác minh với người trực tiếp vận hành.** Tài liệu chính thức có thể không phản ánh quy trình thực tế hoặc phụ thuộc ngầm.

**Không cập nhật sau thay đổi.** Bản đồ cũ có thể làm sai thứ tự phục hồi và danh sách liên hệ.

**Chỉ kiểm thử thành phần riêng lẻ.** Một hệ thống khôi phục thành công không chứng minh toàn bộ quy trình nghiệp vụ hoạt động.

**Không quản lý vòng phụ thuộc.** Đội phục hồi có thể bị khóa ngoài chính các công cụ cần để khôi phục.

## 27. Bài tập tình huống

Một doanh nghiệp thương mại điện tử vận hành hệ thống xử lý đơn hàng trên nền tảng đám mây. Hệ thống phụ thuộc vào IAM, DNS, cơ sở dữ liệu, KMS, cổng thanh toán, nhà cung cấp vận chuyển và nền tảng giám sát. Đội vận hành có 5 người nhưng chỉ 2 người nắm quy trình khôi phục cơ sở dữ liệu. Nhà cung cấp đám mây có cam kết khôi phục nền tảng, nhưng tổ chức chưa kiểm thử toàn bộ chuỗi phục hồi.

Trong một đợt gián đoạn, hệ thống chính không truy cập được; đội vận hành cũng không thể dùng SSO để vào cloud console. Bản sao lưu tồn tại nhưng việc giải mã cần quyền KMS.

### Nhiệm vụ

1. Liệt kê các phụ thuộc trực tiếp, gián tiếp và dùng chung của hoạt động xử lý đơn hàng.
2. Xác định các vòng phụ thuộc hoặc điểm nghẽn có thể xảy ra.
3. Xác định thông tin cần bổ sung để đánh giá SLA nhà cung cấp và khả năng phục hồi.
4. Đề xuất thứ tự khôi phục và các bước có thể thực hiện song song.
5. Đề xuất cách xử lý phụ thuộc IAM và KMS.
6. Xác định phương án giảm phụ thuộc vào hai chuyên gia cơ sở dữ liệu.
7. Đề xuất bài kiểm thử end-to-end và tiêu chí đạt.
8. Xác định bằng chứng cần lưu và chỉ số theo dõi.

### Gợi ý phân tích

Các phụ thuộc trực tiếp gồm ứng dụng, API, cơ sở dữ liệu, IAM, DNS, KMS, cổng thanh toán, vận chuyển và đội vận hành. Phụ thuộc gián tiếp có thể gồm mạng, lưu trữ, cloud control plane, tài khoản quản trị, nguồn điện và kênh liên lạc. IAM và KMS là phụ thuộc dùng chung hoặc tiên quyết; chúng cần được xem xét đặc biệt vì có thể khóa khả năng phục hồi.

Tổ chức cần xác minh vùng lỗi, quyền quản trị khẩn cấp, thời gian nhà cung cấp khôi phục, quyền truy cập dữ liệu, cách giải mã bản sao lưu và mức dịch vụ tối thiểu. Việc khôi phục nền tảng cloud không tự động khôi phục IAM hoặc quyền truy cập của đội nội bộ.

Kế hoạch nên xác định cách truy cập khẩn cấp độc lập, khôi phục hoặc sử dụng KMS theo quy trình được kiểm soát, kiểm tra dữ liệu và sau đó khởi động ứng dụng. Chuẩn bị nhân sự, liên hệ nhà cung cấp và kiểm tra cấu hình có thể chạy song song nếu không dùng chung nguồn lực bị giới hạn.

Cần đào tạo chéo, tài liệu hóa quy trình và kiểm thử người thay thế. Bài kiểm thử end-to-end phải chứng minh người vận hành có thể truy cập, giải mã, khôi phục dữ liệu, khởi động dịch vụ, xử lý giao dịch thử và xác nhận kết quả trong mục tiêu đã phê duyệt.

## 28. Tự kiểm tra kiến thức

**Câu 1.** Dependency trong phục hồi là gì?

- A. Danh sách máy chủ của trung tâm dữ liệu.
- B. Quan hệ giữa hoạt động và các nguồn lực cần thiết để duy trì hoặc khôi phục hoạt động.
- C. Một chỉ số đo thời gian ngừng dịch vụ.
- D. Danh sách nhà cung cấp đã ký hợp đồng.

Đáp án: **B**. Dependency bao gồm con người, quy trình, dữ liệu, công nghệ, cơ sở vật chất và bên thứ ba.

**Câu 2.** Dependency map khác asset inventory ở điểm nào?

Đáp án gợi ý: Asset inventory liệt kê tài sản và thuộc tính; dependency map mô tả quan hệ, hướng phụ thuộc, điều kiện tiên quyết và thứ tự cần thiết trong phục hồi.

**Câu 3.** Vì sao phụ thuộc dùng chung có thể tạo rủi ro lớn?

Đáp án gợi ý: Một thành phần dùng chung có thể ảnh hưởng đồng thời nhiều hoạt động. Nếu không có phương án độc lập, nó trở thành điểm nghẽn hoặc điểm lỗi tập trung.

**Câu 4.** RTO và RPO khác nhau như thế nào?

Đáp án: RTO là mục tiêu thời gian khôi phục; RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường đo bằng thời gian dữ liệu. Hai chỉ số hỗ trợ các quyết định khác nhau.

**Câu 5.** Vì sao không nên cộng tất cả thời gian khôi phục của các hệ thống?

Đáp án gợi ý: Một số bước có thể chạy song song, một số phải chờ phụ thuộc tiên quyết. Cần phân tích trình tự, thời gian chờ và đường găng.

**Câu 6.** Làm thế nào phát hiện phụ thuộc vòng tròn?

Đáp án gợi ý: Lập bản đồ hướng quan hệ và kiểm tra xem công cụ hoặc thành phần cần để khôi phục có lại phụ thuộc vào chính hệ thống đang khôi phục hay không. Diễn tập thường giúp phát hiện vòng phụ thuộc ẩn.

**Câu 7.** SLA của nhà cung cấp có bảo đảm RTO của hoạt động nội bộ không?

Đáp án: **Không**. Tổ chức còn phải tính thời gian phát hiện, liên hệ, xác minh, tích hợp, kiểm thử và đưa dịch vụ vào sử dụng.

**Câu 8.** Khi nào cần cập nhật dependency map?

Đáp án gợi ý: Khi thay đổi hệ thống, dữ liệu, nhà cung cấp, nhân sự, địa điểm, kiến trúc, mục tiêu phục hồi hoặc khi sự cố/diễn tập phát hiện phụ thuộc mới.

---

Quản lý dependency trong phục hồi giúp tổ chức hiểu điều kiện thực tế để duy trì và khôi phục hoạt động trọng yếu. Khi các phụ thuộc trực tiếp, gián tiếp, dùng chung và ẩn được xác định, có chủ sở hữu, được sắp xếp theo mục tiêu phục hồi và kiểm thử theo kịch bản, tổ chức có thể giảm điểm nghẽn, tránh vòng phụ thuộc và xây dựng kế hoạch liên tục kinh doanh khả thi hơn.
