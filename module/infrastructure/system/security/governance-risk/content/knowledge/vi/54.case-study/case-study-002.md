# Governance cho doanh nghiệp lớn

## Mục tiêu học tập

Sau khi hoàn thành case study này, người học có thể:

- Phân tích thách thức quản trị rủi ro an toàn thông tin tại một tập đoàn có nhiều pháp nhân, ngành nghề, hệ thống và nhà cung cấp.
- Thiết kế mô hình governance kết hợp định hướng tập trung với trách nhiệm quản trị tại đơn vị thành viên.
- Phân định vai trò giữa hội đồng quản trị, ban điều hành, quản lý rủi ro, an toàn thông tin, chủ sở hữu nghiệp vụ và kiểm toán nội bộ.
- Chuyển khẩu vị rủi ro thành ngưỡng, giới hạn, cơ chế chuyển cấp và quyết định chấp nhận rủi ro.
- Thiết lập cách tổng hợp rủi ro liên đơn vị, quản lý kiểm soát chung và theo dõi rủi ro nhà cung cấp.
- Xây dựng cơ chế chính sách, ngoại lệ, báo cáo, assurance và kiểm toán có thể truy vết.
- Lập lộ trình triển khai governance theo mức độ trưởng thành và ưu tiên rủi ro.

## 1. Bối cảnh case study

### 1.1. Giới thiệu doanh nghiệp giả định

Tập đoàn An Phú là một doanh nghiệp đa ngành hoạt động tại Việt Nam và một số thị trường trong khu vực. Tập đoàn có công ty thành viên trong các lĩnh vực bán lẻ, logistics, sản xuất và dịch vụ số. Mỗi công ty có khách hàng, quy trình, nền tảng công nghệ và yêu cầu hợp đồng khác nhau. Một số dịch vụ được vận hành tập trung bởi Trung tâm Công nghệ Tập đoàn; một số hệ thống do đơn vị thành viên tự quản lý; nhiều nền tảng quan trọng được thuê từ nhà cung cấp bên ngoài.

Tập đoàn đang tăng trưởng thông qua mở rộng kinh doanh và mua lại doanh nghiệp. Hệ thống thông tin vì vậy hình thành qua nhiều giai đoạn: ứng dụng cũ tại công ty thành viên, nền tảng đám mây dùng chung, hệ thống ERP tập trung, các ứng dụng SaaS và tích hợp API giữa đối tác. Dữ liệu khách hàng và dữ liệu vận hành được trao đổi giữa nhiều đơn vị để hỗ trợ giao hàng, chăm sóc khách hàng, phân tích và báo cáo quản trị.

Ban lãnh đạo nhận thấy rủi ro an toàn thông tin không còn nằm riêng trong từng hệ thống. Một sự cố tại dịch vụ định danh, nền tảng đám mây, nhà cung cấp kết nối hoặc hệ thống quản trị tập trung có thể ảnh hưởng đồng thời đến nhiều công ty. Một quyết định cấp quyền tại công ty thành viên cũng có thể mở rộng khả năng truy cập vào dữ liệu dùng chung của tập đoàn.

Để tập trung phân tích, case study sử dụng các tên và số liệu minh họa. Đây không phải dữ liệu của một doanh nghiệp có thật và không đại diện cho yêu cầu pháp lý cụ thể của bất kỳ ngành nào.

### 1.2. Quy mô và cấu trúc vận hành

Tập đoàn có:

- Một công ty mẹ và sáu công ty thành viên.
- Khoảng 8.000 nhân viên và lực lượng lao động thời vụ theo mùa.
- Nhiều địa điểm vận hành, trung tâm phân phối và cơ sở sản xuất.
- Một Trung tâm Công nghệ Tập đoàn quản lý hạ tầng, định danh và một số nền tảng dùng chung.
- Các nhóm CNTT tại công ty thành viên chịu trách nhiệm ứng dụng và vận hành tại chỗ.
- Một số dịch vụ SaaS và hạ tầng đám mây do nhà cung cấp bên ngoài vận hành.
- Dữ liệu khách hàng, nhân sự, tài chính, đơn hàng, vận chuyển, sản xuất và dữ liệu an ninh.

Mô hình vận hành hiện tại là liên bang không chính thức: công ty mẹ ban hành một số chính sách chung, nhưng các công ty thành viên có quyền tự quyết đáng kể. Không có một danh mục nghĩa vụ tuân thủ, rủi ro và kiểm soát thống nhất trên toàn tập đoàn.

### 1.3. Các sự kiện thúc đẩy thay đổi

Trong một năm, tập đoàn gặp một số vấn đề:

1. Một công ty thành viên phát hiện tài khoản quản trị của nhà cung cấp dịch vụ hỗ trợ vẫn còn hiệu lực sau khi hợp đồng kết thúc.
2. Một thay đổi cấu hình tại nền tảng dùng chung làm gián đoạn nhiều ứng dụng ở các đơn vị khác nhau.
3. Một cuộc đánh giá khách hàng phát hiện bằng chứng rà soát quyền truy cập không nhất quán giữa các công ty.
4. Một đơn vị ký hợp đồng SaaS mới mà chưa hoàn tất đánh giá dữ liệu, nhà cung cấp và quyền truy cập.
5. Ban lãnh đạo nhận báo cáo rủi ro từ nhiều đơn vị nhưng không thể so sánh vì cách chấm điểm, tên rủi ro và ngưỡng đánh giá khác nhau.

Các sự kiện không nhất thiết có cùng nguyên nhân, nhưng cho thấy tập đoàn thiếu một cơ chế quản trị chung để nhận diện rủi ro liên đơn vị, xác định trách nhiệm và cung cấp bằng chứng đáng tin cậy.

## 2. Vấn đề quản trị cần giải quyết

### 2.1. Rủi ro phân mảnh

Mỗi công ty thành viên sử dụng mẫu đánh giá rủi ro, danh mục tài sản và cách phân loại sự cố khác nhau. Cùng một rủi ro có thể được gọi bằng nhiều tên; một rủi ro liên quan nhiều công ty có thể xuất hiện trong nhiều sổ đăng ký nhưng không có chủ sở hữu tổng thể.

Hệ quả là lãnh đạo khó trả lời các câu hỏi:

- Rủi ro an toàn thông tin trọng yếu nhất của toàn tập đoàn là gì?
- Có bao nhiêu dịch vụ phụ thuộc vào cùng một nền tảng hoặc nhà cung cấp?
- Rủi ro nào vượt khẩu vị và cần quyết định ở cấp tập đoàn?
- Kiểm soát chung nào đang hoạt động tốt, kiểm soát nào có khoảng trống?
- Đơn vị nào chịu trách nhiệm khi một sự cố bắt nguồn từ dịch vụ dùng chung?

### 2.2. Trách nhiệm không rõ

Trung tâm Công nghệ Tập đoàn quản lý nền tảng định danh nhưng chủ sở hữu nghiệp vụ tại công ty thành viên quyết định ai cần truy cập dữ liệu. Nếu quyền bị cấp sai, hai bên có thể cho rằng bên kia chịu trách nhiệm. Tương tự, nhà cung cấp vận hành hạ tầng nhưng tập đoàn vẫn chịu trách nhiệm quản lý rủi ro đối với dịch vụ và dữ liệu của mình.

### 2.3. Chính sách không chuyển thành hoạt động

Tập đoàn đã có chính sách an toàn thông tin nhưng một số yêu cầu chưa được chuyển thành quy trình, cấu hình, người chịu trách nhiệm và bằng chứng. Có chính sách quản lý truy cập nhưng chưa có cơ chế rà soát quyền chung; có yêu cầu đánh giá nhà cung cấp nhưng chưa có cổng phê duyệt thống nhất trước khi đưa dịch vụ vào sử dụng.

### 2.4. Không tổng hợp được rủi ro tương quan

Ba công ty thành viên có thể cùng phụ thuộc một nhà cung cấp đám mây. Mỗi công ty đánh giá nhà cung cấp ở mức rủi ro trung bình vì dịch vụ của mình có dự phòng cục bộ. Nhưng khi tổng hợp ở cấp tập đoàn, sự cố tại nhà cung cấp có thể ảnh hưởng đồng thời đến bán hàng, vận chuyển và báo cáo tài chính. Rủi ro liên đơn vị lớn hơn cách nhìn từng hợp đồng riêng lẻ.

### 2.5. Báo cáo thiên về trạng thái thay vì quyết định

Các báo cáo hiện tại tập trung vào số chính sách đã ban hành, số khóa đào tạo hoặc số lỗ hổng đã xử lý. Những chỉ số này có ích nhưng chưa cho biết tổ chức đang đối mặt với rủi ro nào, giới hạn nào bị vượt, quyết định nào cần đưa ra và kiểm soát nào đã được kiểm chứng.

## 3. Mục tiêu thiết kế governance

Ban điều hành giao chương trình GRC thiết kế mô hình quản trị đáp ứng sáu mục tiêu:

1. **Một ngôn ngữ rủi ro chung:** thống nhất định nghĩa, phân loại, cách đánh giá và cách báo cáo.
2. **Trách nhiệm rõ ở từng cấp:** xác định ai sở hữu rủi ro, ai vận hành kiểm soát, ai giám sát và ai đưa ra bảo đảm độc lập.
3. **Kiểm soát chung có thể tái sử dụng:** xây dựng chuẩn tập đoàn nhưng cho phép bổ sung yêu cầu theo ngành, pháp nhân và dịch vụ.
4. **Quản trị theo mức rủi ro:** ưu tiên dịch vụ trọng yếu, dữ liệu nhạy cảm, quyền đặc quyền và phụ thuộc nhà cung cấp.
5. **Quyết định có thể truy vết:** lưu căn cứ, người phê duyệt, điều kiện, thời hạn và rủi ro còn lại.
6. **Báo cáo hướng đến hành động:** tổng hợp rủi ro, khoảng trống, xu hướng, ngưỡng và quyết định cần lãnh đạo.

Mục tiêu không phải tạo một bộ máy phê duyệt tập trung cho mọi thay đổi. Mục tiêu là đặt ra các nguyên tắc và giới hạn chung, sau đó giao quyết định cho đúng cấp gần nhất có đủ thông tin và thẩm quyền.

## 4. Mô hình governance được lựa chọn

### 4.1. Mô hình liên bang có chuẩn chung

Tập đoàn lựa chọn mô hình liên bang (federated governance). Cấp tập đoàn định nghĩa chính sách nền, khẩu vị rủi ro, phương pháp, tiêu chuẩn tối thiểu và yêu cầu báo cáo. Công ty thành viên chịu trách nhiệm áp dụng vào hoạt động, quản lý rủi ro trong phạm vi và đáp ứng yêu cầu bổ sung của ngành hoặc hợp đồng.

Trung tâm Công nghệ Tập đoàn vận hành các nền tảng dùng chung và kiểm soát kỹ thuật tập trung. Chủ sở hữu nghiệp vụ tại từng công ty chịu trách nhiệm về mục đích xử lý, mức độ trọng yếu, quyền truy cập và tác động kinh doanh của dịch vụ họ sở hữu.

Mô hình này cân bằng ba yêu cầu:

- Tập đoàn cần nhìn thấy và quản lý rủi ro tổng thể.
- Đơn vị thành viên cần quyền chủ động để đáp ứng hoạt động riêng.
- Các kiểm soát dùng chung cần có một chủ sở hữu vận hành và bằng chứng nhất quán.

### 4.2. Nguyên tắc thiết kế

- Chính sách tập đoàn đặt mức tối thiểu bắt buộc.
- Đơn vị thành viên có thể áp dụng yêu cầu nghiêm ngặt hơn khi cần.
- Đơn vị không được tự hạ yêu cầu tập đoàn nếu chưa có phê duyệt ngoại lệ.
- Rủi ro được sở hữu tại nơi có quyền kiểm soát hoạt động và khả năng xử lý.
- Rủi ro liên đơn vị có chủ sở hữu tổng thể được chỉ định.
- Dịch vụ dùng chung có chủ sở hữu dịch vụ và các bên tiêu thụ xác định rõ trách nhiệm.
- Quyết định vượt khẩu vị hoặc thẩm quyền phải được chuyển cấp.
- Kiểm toán nội bộ giữ độc lập với việc thiết kế và vận hành kiểm soát.

### 4.3. Cấu trúc governance

~~~mermaid
flowchart TD
    BOARD[Hội đồng quản trị / Ủy ban rủi ro]
    CEO[Ban điều hành tập đoàn]
    GRC[Ủy ban điều phối GRC và an toàn thông tin]
    CISO[CISO / Chức năng an toàn thông tin tập đoàn]
    CRO[Quản lý rủi ro tập đoàn]
    LEGAL[Pháp chế / Tuân thủ / Quyền riêng tư]
    SHARED[Trung tâm Công nghệ và dịch vụ dùng chung]
    BU1[Ban điều hành công ty thành viên]
    BU2[Chủ sở hữu nghiệp vụ / dịch vụ]
    LOCAL[Đầu mối GRC / CNTT / an toàn thông tin tại đơn vị]
    AUDIT[Kiểm toán nội bộ]

    BOARD --> CEO
    CEO --> GRC
    GRC --> CISO
    GRC --> CRO
    GRC --> LEGAL
    GRC --> SHARED
    GRC --> BU1
    BU1 --> BU2
    BU1 --> LOCAL
    AUDIT -. Bảo đảm độc lập .-> BOARD
    AUDIT -. Đánh giá độc lập .-> GRC
~~~

Sơ đồ mô tả quan hệ quản trị tham khảo. Kiểm toán nội bộ không phải cấp phê duyệt vận hành và không thay thế trách nhiệm của ban điều hành. Các đường báo cáo thực tế cần phù hợp với điều lệ, cơ cấu tổ chức và yêu cầu quản trị của doanh nghiệp.

## 5. Cơ cấu ủy ban và diễn đàn quyết định

### 5.1. Hội đồng quản trị hoặc ủy ban rủi ro

Hội đồng quản trị chịu trách nhiệm giám sát định hướng và mức rủi ro tổng thể theo cơ chế quản trị của doanh nghiệp. Các nội dung cần xem xét gồm:

- Khẩu vị rủi ro an toàn thông tin và khả năng chịu đựng gián đoạn.
- Rủi ro chiến lược, rủi ro liên đơn vị và rủi ro vượt ngưỡng.
- Các khoản đầu tư lớn cho khả năng chống chịu và bảo vệ dữ liệu.
- Rủi ro còn lại cần chấp nhận ở cấp cao.
- Sự cố nghiêm trọng và xu hướng rủi ro.
- Hiệu lực của cơ chế giám sát và assurance.

Hội đồng không cần phê duyệt từng yêu cầu cấp quyền hoặc từng bản vá. Hội đồng cần nhận thông tin đủ để giám sát và đưa ra quyết định thuộc thẩm quyền.

### 5.2. Ban điều hành tập đoàn

Ban điều hành chuyển định hướng thành mục tiêu, ngân sách, nguồn lực và trách nhiệm. Ban điều hành:

- Phê duyệt chương trình GRC và chính sách theo phân quyền.
- Bảo đảm các đơn vị có nguồn lực thực hiện.
- Giải quyết xung đột giữa mục tiêu kinh doanh và yêu cầu kiểm soát.
- Quyết định rủi ro trong hạn mức được ủy quyền.
- Chuyển cấp các quyết định vượt thẩm quyền lên hội đồng.

### 5.3. Ủy ban điều phối GRC và an toàn thông tin

Ủy ban này là diễn đàn điều phối liên chức năng, không thay thế trách nhiệm của chủ sở hữu rủi ro. Thành phần có thể gồm đại diện CISO, CRO, pháp chế, tuân thủ, quyền riêng tư, CNTT, mua sắm, liên tục kinh doanh và các công ty thành viên.

Nhiệm vụ:

- Rà soát rủi ro trọng yếu và rủi ro liên đơn vị.
- Theo dõi khoảng trống kiểm soát và hành động khắc phục.
- Xem xét ngoại lệ có tác động vượt phạm vi một đơn vị.
- Điều phối thay đổi chính sách và mapping tuân thủ.
- Rà soát sự cố lớn, xu hướng và bài học.
- Đề xuất đầu tư hoặc quyết định cần ban điều hành.

Ủy ban cần có điều lệ, thành viên, tần suất họp, quyền hạn, quorum nếu cần, biên bản, cơ chế chuyển cấp và danh sách quyết định đang mở.

### 5.4. Diễn đàn tại công ty thành viên

Mỗi công ty có đầu mối hoặc diễn đàn phù hợp để quản lý rủi ro tại đơn vị. Diễn đàn này xem xét rủi ro nghiệp vụ, thay đổi, nhà cung cấp, sự cố, kiểm soát và ngoại lệ. Các vấn đề vượt khẩu vị tập đoàn được chuyển lên cấp chung.

### 5.5. Cuộc họp điều phối dịch vụ dùng chung

Với nền tảng được nhiều đơn vị sử dụng, cần diễn đàn riêng giữa chủ sở hữu dịch vụ, Trung tâm Công nghệ, chủ sở hữu nghiệp vụ và đại diện các đơn vị tiêu thụ. Diễn đàn xem xét thay đổi, năng lực, sự cố, SLA, phụ thuộc, kế hoạch phục hồi và rủi ro tích lũy.

## 6. Phân định trách nhiệm theo mô hình ba tuyến

Tập đoàn áp dụng mô hình ba tuyến như một cách phân biệt trách nhiệm quản lý, giám sát và bảo đảm độc lập. Đây là mô hình chức năng; không bắt buộc mỗi tuyến phải tương ứng với một phòng ban riêng.

| Tuyến | Vai trò trong case study | Trách nhiệm |
|---|---|---|
| Tuyến 1 - Quản lý và vận hành | Ban điều hành đơn vị, chủ sở hữu nghiệp vụ, CNTT, chủ sở hữu kiểm soát | Sở hữu rủi ro, vận hành kiểm soát, xử lý phát hiện và báo cáo |
| Tuyến 2 - Hỗ trợ, giám sát | Quản lý rủi ro, CISO, tuân thủ, quyền riêng tư | Đặt phương pháp, tư vấn, giám sát, thách thức và tổng hợp rủi ro |
| Tuyến 3 - Bảo đảm độc lập | Kiểm toán nội bộ | Đánh giá độc lập về governance, quản lý rủi ro và hiệu lực kiểm soát |

### 6.1. Tuyến 1 sở hữu rủi ro

Chủ sở hữu nghiệp vụ hiểu mục tiêu, khách hàng, dữ liệu và tác động của dịch vụ. Họ phải quyết định nhu cầu truy cập, ưu tiên phục hồi và chấp nhận rủi ro trong phạm vi thẩm quyền. CNTT và an toàn thông tin vận hành kiểm soát được giao, nhưng không thay thế trách nhiệm của chủ sở hữu nghiệp vụ.

### 6.2. Tuyến 2 đặt phương pháp và giám sát

CISO và chức năng quản lý rủi ro xây dựng phương pháp, hướng dẫn, tiêu chuẩn và báo cáo. Họ có quyền yêu cầu thông tin, thách thức đánh giá thiếu căn cứ và chuyển cấp vấn đề. Tuyến 2 không nên nhận sở hữu thay cho mọi rủi ro của đơn vị, vì khi đó trách nhiệm của người quản lý hoạt động sẽ bị mờ.

### 6.3. Tuyến 3 đánh giá độc lập

Kiểm toán nội bộ đánh giá thiết kế và hiệu lực của governance, quy trình và kiểm soát. Kiểm toán có thể đưa ra khuyến nghị và theo dõi hành động, nhưng không nên tự thiết kế hoặc vận hành kiểm soát mà sau đó họ phải đánh giá.

## 7. Khẩu vị rủi ro và thẩm quyền quyết định

### 7.1. Từ khẩu vị đến giới hạn

Ban lãnh đạo phê duyệt tuyên bố khẩu vị rủi ro cấp tập đoàn. Tuyên bố cần được chuyển thành giới hạn cụ thể cho dữ liệu, dịch vụ, quyền truy cập, nhà cung cấp, gián đoạn và ngoại lệ.

Ví dụ minh họa:

- Không chấp nhận truy cập trái phép có chủ đích vào dữ liệu nhạy cảm.
- Không cho phép quyền đặc quyền không có chủ sở hữu hoặc không có cơ chế giám sát.
- Dịch vụ trọng yếu phải có mục tiêu phục hồi và phương án đã kiểm thử.
- Nhà cung cấp trọng yếu phải được đánh giá trước khi xử lý dữ liệu hoặc vận hành dịch vụ.
- Rủi ro vượt ngưỡng phải được chuyển cấp và có quyết định bằng văn bản.

Các tuyên bố trên cần được cụ thể hóa bằng chỉ số và tiêu chí. “Không chấp nhận” không có nghĩa tổ chức có thể bảo đảm sự cố không bao giờ xảy ra; nó có nghĩa rủi ro được ưu tiên xử lý và không được chấp nhận như trạng thái vận hành bình thường.

### 7.2. Ví dụ ngưỡng và điểm chuyển cấp

| Chủ đề | Chỉ số/ngưỡng minh họa | Hành động khi vượt ngưỡng |
|---|---|---|
| Quyền đặc quyền | Tài khoản đặc quyền không rõ chủ sở hữu | Tạm hạn chế quyền theo quy trình, xác minh và chuyển cấp |
| Rà soát quyền | Quyền nhạy cảm quá hạn rà soát | Mở hành động khắc phục, báo cáo chủ sở hữu |
| Dữ liệu | Dữ liệu nhạy cảm được chuyển đến dịch vụ chưa đánh giá | Dừng mở rộng xử lý, đánh giá phạm vi và rủi ro |
| Nhà cung cấp | Dịch vụ trọng yếu không có phương án thoát khả thi | Lập kế hoạch giảm phụ thuộc và chuyển cấp |
| Liên tục | Kết quả kiểm thử vượt RTO/RPO đã phê duyệt | Xác định khoảng trống, đầu tư hoặc quyết định rủi ro |
| Ngoại lệ | Ngoại lệ hết hạn nhưng quyền/kiểm soát vẫn còn | Chuyển cấp, thu hồi hoặc phê duyệt lại đúng thẩm quyền |

Các ngưỡng định lượng cần được xây dựng từ BIA, dữ liệu vận hành, nghĩa vụ và khả năng thực tế. Không nên sao chép một con số mẫu cho mọi công ty thành viên.

### 7.3. Ma trận thẩm quyền

| Quyết định | Cấp đề xuất | Cấp phê duyệt tham khảo |
|---|---|---|
| Rủi ro trong khẩu vị, phạm vi một dịch vụ | Chủ sở hữu dịch vụ | Lãnh đạo đơn vị theo phân quyền |
| Ngoại lệ kiểm soát có thời hạn, tác động giới hạn | Chủ sở hữu kiểm soát và đơn vị | Người có thẩm quyền rủi ro tại đơn vị |
| Rủi ro ảnh hưởng nhiều công ty | Chủ sở hữu rủi ro liên đơn vị | Ban điều hành/ủy ban theo thẩm quyền |
| Rủi ro vượt khẩu vị tập đoàn | Ban điều hành và CRO/CISO trình | Cấp quản trị có thẩm quyền theo điều lệ |
| Dừng dịch vụ trọng yếu kéo dài | Chủ sở hữu dịch vụ và IC khi sự cố | Ban điều hành theo ma trận khẩn cấp |
| Thay đổi chính sách tập đoàn | CISO/CRO/Legal đề xuất | Ban điều hành hoặc hội đồng theo phân quyền |

Ma trận chính thức phải dựa trên điều lệ, quy chế tài chính, chính sách rủi ro và ủy quyền nội bộ. Bảng trên là mẫu thiết kế để thảo luận.

## 8. Chuẩn hóa phương pháp quản lý rủi ro

### 8.1. Taxonomy rủi ro chung

Tập đoàn xây dựng taxonomy dùng chung để các đơn vị phân loại nhất quán:

- Quản trị và chiến lược an toàn thông tin.
- Tài sản và dữ liệu.
- Danh tính và quyền truy cập.
- Kiến trúc, hạ tầng và cấu hình.
- Phát triển phần mềm và thay đổi.
- Vận hành, giám sát và ứng phó sự cố.
- Liên tục kinh doanh và phục hồi.
- Nhà cung cấp và chuỗi cung ứng.
- Quyền riêng tư và quản trị dữ liệu.
- Tuân thủ, hợp đồng và nghĩa vụ.
- Nhân sự, nhận thức và hành vi nội bộ.
- Rủi ro vật lý và môi trường.

Taxonomy cần đủ ổn định để so sánh theo thời gian nhưng vẫn cho phép thêm phân nhóm khi có rủi ro mới.

### 8.2. Cấu trúc một bản ghi rủi ro

Mỗi rủi ro cần có:

- Mã định danh và tên ngắn.
- Mô tả kịch bản nguyên nhân - sự kiện - hậu quả.
- Tài sản, dịch vụ, dữ liệu và đơn vị bị ảnh hưởng.
- Chủ sở hữu rủi ro và người quản lý hành động.
- Nguồn phát hiện và ngày nhận diện.
- Rủi ro vốn có và phương pháp đánh giá.
- Kiểm soát hiện có và bằng chứng hiệu lực.
- Rủi ro còn lại.
- Khẩu vị/giới hạn liên quan.
- Phương án xử lý, thời hạn và nguồn lực.
- Quyết định chấp nhận hoặc chuyển cấp.
- Trạng thái, ngày rà soát và lịch sử thay đổi.

### 8.3. Mô tả rủi ro theo kịch bản

Sử dụng cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra, dẫn đến [hậu quả] đối với [mục tiêu/tài sản/dịch vụ].**

Ví dụ: “Do các công ty thành viên cùng phụ thuộc một nền tảng định danh nhưng chưa có phương án độc lập, sự cố hoặc xâm phạm tại nền tảng có thể làm gián đoạn truy cập và ảnh hưởng đồng thời đến nhiều dịch vụ trọng yếu.”

Mô tả này hữu ích hơn câu “rủi ro cloud cao” vì nêu được phụ thuộc, sự kiện và hậu quả để thiết kế biện pháp xử lý.

### 8.4. Đánh giá và so sánh

Tập đoàn thống nhất thang khả năng, tác động và cách xác định mức rủi ro. Khi tổng hợp, cần giữ thông tin về kịch bản và tác động riêng, không chỉ cộng điểm của các đơn vị. Một rủi ro có thể có xác suất thấp ở cấp đơn vị nhưng hậu quả toàn tập đoàn rất lớn do nhiều dịch vụ cùng phụ thuộc.

## 9. Tổng hợp rủi ro liên đơn vị

### 9.1. Vì sao phải tổng hợp?

Rủi ro tại từng đơn vị có thể độc lập hoặc có tương quan. Tập đoàn cần phân biệt:

- Rủi ro cục bộ chỉ ảnh hưởng một công ty.
- Rủi ro chung do dịch vụ tập trung hỗ trợ nhiều công ty.
- Rủi ro tương quan do nhiều đơn vị cùng chịu tác động từ một nguyên nhân.
- Rủi ro lan truyền khi sự cố ở một đơn vị ảnh hưởng đến đơn vị khác.
- Rủi ro tập trung nhà cung cấp hoặc công nghệ.

### 9.2. Cách tổng hợp

1. Chuẩn hóa taxonomy và mã rủi ro.
2. Liên kết rủi ro với dịch vụ, tài sản, nhà cung cấp và đơn vị.
3. Nhận diện nguyên nhân hoặc điểm phụ thuộc chung.
4. Đánh giá tác động trên toàn bộ phạm vi bị ảnh hưởng.
5. Xác định chủ sở hữu tổng thể và chủ sở hữu tại từng đơn vị.
6. Xác định biện pháp ở cấp tập đoàn và biện pháp cục bộ.
7. Theo dõi một rủi ro liên đơn vị có liên kết đến các bản ghi chi tiết.

### 9.3. Tránh cộng cơ học điểm rủi ro

Không nên cộng điểm khả năng và tác động của sáu công ty để tạo ra một điểm tập đoàn. Cách làm này có thể đếm trùng, che giấu phụ thuộc chung hoặc tạo cảm giác chính xác giả. Nên tổng hợp theo kịch bản, phạm vi, mức tác động, tương quan, năng lực phục hồi và mức vượt khẩu vị.

## 10. Kiểm soát chung và trách nhiệm dịch vụ dùng chung

### 10.1. Danh mục kiểm soát tập đoàn

Tập đoàn xây dựng control catalog dùng chung, gồm:

- Quản lý danh tính, xác thực và quyền đặc quyền.
- Phân loại và xử lý dữ liệu.
- Quản lý cấu hình, lỗ hổng và bản vá.
- Quản lý thay đổi và phát hành.
- Ghi nhật ký, giám sát và phát hiện.
- Ứng phó sự cố và bảo toàn bằng chứng.
- Sao lưu, phục hồi và liên tục kinh doanh.
- Quản lý nhà cung cấp và bên xử lý dữ liệu.
- Quản lý chính sách, đào tạo và nhận thức.
- Đánh giá tuân thủ và assurance.

Mỗi kiểm soát có mã, mục tiêu, mô tả, phạm vi, chủ sở hữu, người vận hành, tần suất và bằng chứng.

### 10.2. Kiểm soát chung và trách nhiệm địa phương

Ví dụ, Trung tâm Công nghệ Tập đoàn vận hành nền tảng IAM và bảo đảm log cấp quyền được lưu. Công ty thành viên chịu trách nhiệm xác nhận nhu cầu công việc, chủ sở hữu dữ liệu phê duyệt quyền và quản lý đơn vị rà soát kết quả. Nếu chỉ có log cấp quyền mà không có xác nhận nhu cầu, kiểm soát vẫn chưa hoàn chỉnh.

### 10.3. Ma trận trách nhiệm dịch vụ dùng chung

| Hoạt động | Trung tâm Công nghệ | Công ty thành viên | Chủ sở hữu nghiệp vụ | CISO/CRO |
|---|---|---|---|---|
| Thiết kế nền tảng dùng chung | R/A | C | C | C |
| Vận hành và giám sát nền tảng | R/A | I | I | C |
| Xác định mục đích và mức độ trọng yếu | C | A | R | C |
| Phê duyệt quyền truy cập nghiệp vụ | C | A | R | C |
| Thực hiện cấp/thu hồi quyền | R | C | A/C theo quy trình | I |
| Đánh giá rủi ro dịch vụ dùng chung | R/C | C | C | A/C |
| Ứng phó sự cố nền tảng | R | C | C | A/C và IC theo sự cố |
| Xác nhận tác động nghiệp vụ | C | A | R | I |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Mỗi hoạt động cần một A rõ ràng; bảng thực tế có thể tách vai trò vận hành kỹ thuật và chủ sở hữu rủi ro để tránh chồng lấn.

## 11. Quản trị chính sách và tiêu chuẩn

### 11.1. Hệ thống phân cấp tài liệu

Tập đoàn thiết kế hệ thống tài liệu gồm:

1. **Chính sách cấp tập đoàn:** nguyên tắc, phạm vi, trách nhiệm và yêu cầu bắt buộc.
2. **Tiêu chuẩn:** yêu cầu kỹ thuật hoặc quản trị tối thiểu để thực hiện chính sách.
3. **Quy trình:** trình tự công việc, vai trò, đầu vào, đầu ra và điểm phê duyệt.
4. **Hướng dẫn/Playbook:** thao tác chi tiết cho từng tình huống hoặc nền tảng.
5. **Biểu mẫu và bằng chứng:** hồ sơ yêu cầu, phê duyệt, rà soát, kiểm thử và báo cáo.

### 11.2. Nguyên tắc chính sách tập đoàn

Chính sách cần:

- Nêu mục đích, phạm vi và đối tượng áp dụng.
- Xác định vai trò và trách nhiệm.
- Đặt yêu cầu tối thiểu có thể kiểm chứng.
- Quy định cơ chế ngoại lệ và chuyển cấp.
- Nêu chủ sở hữu tài liệu, cấp phê duyệt và chu kỳ rà soát.
- Liên kết đến tiêu chuẩn, quy trình và bằng chứng hỗ trợ.

### 11.3. Bổ sung yêu cầu tại đơn vị

Công ty thành viên có thể ban hành quy trình chi tiết hoặc tiêu chuẩn bổ sung. Tài liệu địa phương không được mâu thuẫn với chính sách tập đoàn. Khi có yêu cầu pháp lý hoặc hợp đồng nghiêm ngặt hơn, đơn vị cần ghi nhận căn cứ và áp dụng phần bổ sung tương ứng.

### 11.4. Quản lý phiên bản

Mỗi tài liệu cần có mã, phiên bản, ngày hiệu lực, chủ sở hữu, người phê duyệt, lịch sử thay đổi và tài liệu thay thế nếu có. Khi chính sách thay đổi, cần xác định quy trình, kiểm soát, hợp đồng và đào tạo bị ảnh hưởng.

## 12. Compliance mapping ở cấp tập đoàn

### 12.1. Danh mục nghĩa vụ

Tập đoàn lập danh mục nguồn yêu cầu theo pháp nhân, dịch vụ, thị trường, loại dữ liệu, ngành và hợp đồng. Không giả định mọi nghĩa vụ áp dụng đồng nhất cho tất cả công ty thành viên.

### 12.2. Chuẩn hóa nghĩa vụ

Mỗi điều khoản được diễn giải thành yêu cầu có thể quản lý, giữ tham chiếu nguồn, điều kiện áp dụng, ngày hiệu lực và người xác nhận. Các nghĩa vụ tương tự được liên kết với control catalog nhưng vẫn giữ khác biệt về phạm vi và tần suất.

### 12.3. Crosswalk và khoảng trống

Một kiểm soát chung có thể hỗ trợ nhiều nghĩa vụ. Tuy nhiên, phải đánh giá mức bao phủ thực tế: toàn bộ, một phần, thiếu thiết kế, thiếu triển khai, thiếu vận hành hoặc thiếu bằng chứng. Không kết luận tuân thủ chỉ vì điều khoản đã được gắn mã kiểm soát.

### 12.4. Quản lý thay đổi nguồn

Khi luật, quy định, hợp đồng hoặc tiêu chuẩn thay đổi, GRC xác định nghĩa vụ bị ảnh hưởng, công ty thành viên áp dụng, kiểm soát liên quan, thời hạn và hành động cần thiết. Pháp chế/tuân thủ xác nhận cách diễn giải có thẩm quyền.

## 13. Quản trị dữ liệu và phân loại thông tin

### 13.1. Một sơ đồ phân loại chung

Tập đoàn áp dụng một sơ đồ phân loại dữ liệu chung để các công ty thành viên hiểu thống nhất mức độ bảo vệ. Ví dụ gồm Công khai, Nội bộ, Mật và Hạn chế. Định nghĩa cuối cùng phải phù hợp với dữ liệu, nghĩa vụ và cách vận hành của tập đoàn.

### 13.2. Chủ sở hữu dữ liệu

Chủ sở hữu dữ liệu xác định mục đích, mức phân loại, người được truy cập, thời hạn lưu giữ và điều kiện chia sẻ. Trung tâm Công nghệ cung cấp nền tảng và kiểm soát kỹ thuật; không tự quyết định mục đích nghiệp vụ thay cho chủ sở hữu.

### 13.3. Dữ liệu liên công ty

Khi dữ liệu được chia sẻ giữa công ty thành viên, cần xác định bên gửi, bên nhận, mục đích, trường dữ liệu, vai trò xử lý, căn cứ, kênh truyền và thời hạn. Một thỏa thuận nội bộ không tự động thay thế nghĩa vụ pháp lý hoặc hợp đồng với khách hàng.

### 13.4. Dữ liệu dẫn xuất và bản sao

Báo cáo, tệp xuất, log, bản sao lưu và dữ liệu thử nghiệm cần được đánh giá theo nội dung và khả năng liên kết. Không mặc định bản sao hoặc dữ liệu tổng hợp có mức nhạy cảm thấp hơn dữ liệu nguồn.

## 14. Quản trị IAM và phân tách nhiệm vụ

### 14.1. Một quy trình JML chung

Tập đoàn chuẩn hóa quy trình Joiner-Mover-Leaver để cấp, thay đổi và thu hồi quyền. Đơn vị xác nhận nhu cầu công việc; chủ sở hữu hệ thống hoặc dữ liệu phê duyệt; IAM thực hiện; quyền nhạy cảm được rà soát độc lập.

### 14.2. SoD trong quy trình nhạy cảm

Tập đoàn xây dựng ma trận xung đột cho các hoạt động như tạo và phê duyệt nhà cung cấp, tạo và phê duyệt giao dịch, phát triển và triển khai, cấp quyền và tự phê duyệt, quản trị và xóa log. Quy tắc được thực thi ở IAM/IGA hoặc ứng dụng tùy ngữ cảnh.

### 14.3. Quyền đặc quyền

Quyền quản trị cần tài khoản riêng, phê duyệt, giới hạn thời gian, giám sát phiên và log độc lập. Truy cập khẩn cấp phải có lý do, cảnh báo, thời hạn và hậu kiểm.

### 14.4. Rà soát quyền

Chủ sở hữu hệ thống xác nhận quyền theo chu kỳ dựa trên mức rủi ro. Quyết định thu hồi phải được thực hiện và xác minh. Báo cáo “đã rà soát” không đủ nếu quyền thực tế vẫn còn.

## 15. Quản trị nhà cung cấp và tập trung phụ thuộc

### 15.1. Phân nhóm nhà cung cấp

Tập đoàn phân nhóm nhà cung cấp theo mức độ trọng yếu, loại dữ liệu, quyền truy cập, mức phụ thuộc, khả năng thay thế và tác động nếu dịch vụ gián đoạn. Nhà cung cấp hỗ trợ một quy trình cốt lõi hoặc quản lý dữ liệu nhạy cảm cần mức thẩm định và giám sát phù hợp.

### 15.2. Một quy trình vòng đời nhà cung cấp

Quy trình gồm:

1. Yêu cầu nghiệp vụ và xác định phạm vi.
2. Phân loại mức trọng yếu và dữ liệu.
3. Thẩm định an toàn thông tin, quyền riêng tư và liên tục.
4. Rà soát hợp đồng và trách nhiệm.
5. Phê duyệt trước khi kết nối hoặc chuyển dữ liệu.
6. Theo dõi hiệu suất, sự cố, thay đổi và bằng chứng.
7. Rà soát gia hạn hoặc thay đổi dịch vụ.
8. Thoát dịch vụ, xuất dữ liệu và xác nhận xóa.

### 15.3. Nhìn thấy phụ thuộc sâu

Tập đoàn yêu cầu thông tin về hạ tầng, subprocessor và dịch vụ dùng chung ở mức phù hợp với tính trọng yếu. Nhiều nhà cung cấp trực tiếp có thể cùng sử dụng một nền tảng hoặc khu vực hạ tầng; danh sách hợp đồng riêng lẻ không đủ để nhận diện tập trung.

### 15.4. Rủi ro tập trung toàn tập đoàn

Một nhà cung cấp dùng chung cần có chủ sở hữu rủi ro tổng thể. Báo cáo phải tổng hợp số dịch vụ, đơn vị, dữ liệu và quy trình phụ thuộc; khả năng thay thế; kết quả kiểm thử; và mức tác động khi sự cố xảy ra đồng thời.

## 16. Quản trị thay đổi và kiến trúc

### 16.1. Phân loại thay đổi

Thay đổi chuẩn, thông thường và khẩn cấp cần có tiêu chí và luồng phê duyệt tương ứng. Thay đổi ảnh hưởng dữ liệu nhạy cảm, quyền đặc quyền, kết nối, nhà cung cấp hoặc dịch vụ trọng yếu cần đánh giá tác động bảo mật.

### 16.2. Đánh giá tác động trước thay đổi

Người đề xuất mô tả trạng thái trước/sau, tài sản, dữ liệu, luồng xử lý, quyền, phụ thuộc, kiểm soát và phương án quay lui. An toàn thông tin, chủ sở hữu dịch vụ và các chức năng liên quan đánh giá rủi ro; người có thẩm quyền quyết định điều kiện triển khai.

### 16.3. Kiểm soát thay đổi khẩn cấp

Thay đổi khẩn cấp có thể dùng quy trình rút gọn để khôi phục hoặc ngăn hậu quả. Cần ghi lý do, người phê duyệt, biện pháp tối thiểu, log, tiêu chí quay lui và hậu kiểm trong thời hạn quy định.

### 16.4. Kiến trúc và ngoại lệ

Kiến trúc sư và CISO duy trì nguyên tắc kiến trúc, miền tin cậy, phân đoạn và tiêu chuẩn nền. Ngoại lệ kiến trúc phải có lý do, phạm vi, rủi ro, biện pháp bù đắp, người phê duyệt và ngày hết hạn.

## 17. Quản trị sự cố ở quy mô tập đoàn

### 17.1. Mô hình chỉ huy

Tập đoàn có cơ chế chỉ huy sự cố với Incident Commander (IC) được chỉ định theo mức độ. IC điều phối tổng thể; technical lead điều tra và đề xuất biện pháp; chủ sở hữu nghiệp vụ đánh giá tác động; pháp chế/quyền riêng tư đánh giá nghĩa vụ; truyền thông quản lý thông điệp; lãnh đạo quyết định vấn đề vượt thẩm quyền.

### 17.2. Sự cố liên đơn vị

Khi sự cố ảnh hưởng nhiều công ty, IC tập đoàn được chỉ định làm đầu mối chỉ huy tổng thể theo chính sách. Mỗi đơn vị chỉ định đầu mối địa phương để cung cấp tình hình, triển khai hành động và xác nhận tác động. Trách nhiệm pháp lý và vận hành của từng pháp nhân vẫn cần được giữ rõ.

### 17.3. Bức tranh tình huống chung

Tập đoàn duy trì Common Operating Picture gồm:

- Mã sự cố, mức độ và IC hiện tại.
- Dịch vụ, dữ liệu, đơn vị và khách hàng bị ảnh hưởng.
- Sự kiện đã xác minh, giả thuyết và điểm chưa rõ.
- Hành động ngăn chặn, điều tra, khắc phục và phục hồi.
- Quyết định đã đưa ra và vấn đề cần chuyển cấp.
- Nghĩa vụ thông báo và trạng thái phê duyệt.
- Nhà cung cấp và phụ thuộc liên quan.
- Chủ sở hữu, thời hạn và thời điểm cập nhật tiếp theo.

### 17.4. Bảo toàn bằng chứng và truyền thông

Các đơn vị cần tuân thủ quy trình bảo toàn bằng chứng và dùng kênh chia sẻ được phê duyệt. Thông điệp ra bên ngoài phải qua người phát ngôn và cấp phê duyệt. Pháp chế và quyền riêng tư xác định nghĩa vụ theo từng tình huống, không áp dụng một thời hạn chung cho mọi sự cố.

## 18. Khả năng chống chịu và liên tục kinh doanh

### 18.1. BIA ở cấp dịch vụ

Mỗi dịch vụ trọng yếu cần BIA xác định tác động theo thời gian, khách hàng, dữ liệu, nghĩa vụ, phụ thuộc và mức hoạt động tối thiểu. Kết quả là cơ sở để đặt MTPD, RTO, RPO và MBCO.

### 18.2. Mục tiêu phục hồi nhất quán

RTO phải đủ ngắn để phục hồi trước giới hạn chịu đựng; RPO phải phù hợp mức mất dữ liệu; MBCO cần mô tả chức năng tối thiểu. Các mục tiêu phải được kiểm thử ở cấp dịch vụ đầu cuối, gồm nhà cung cấp, định danh, mạng, dữ liệu và nhân lực.

### 18.3. Kế hoạch liên tục và DR

Tập đoàn xây dựng kế hoạch chung và kế hoạch riêng cho dịch vụ trọng yếu. Kế hoạch cần xác định điều kiện kích hoạt, người chỉ huy, thứ tự phục hồi, nguồn lực, kênh liên lạc, phương án thủ công và tiêu chí kết thúc.

### 18.4. Kiểm thử và khoảng trống

Kết quả kiểm thử được so sánh với ngưỡng đã phê duyệt. Nếu không đạt, cần ghi nhận khoảng trống, nguyên nhân, rủi ro còn lại, biện pháp tạm thời, chủ sở hữu và thời hạn xử lý. Không được sửa mục tiêu chỉ để hợp thức hóa kết quả kiểm thử kém.

## 19. Assurance và kiểm toán

### 19.1. Ba cấp độ bằng chứng

Tập đoàn phân biệt:

- **Thiết kế:** chính sách, quy trình, kiến trúc và ma trận trách nhiệm đã được phê duyệt.
- **Triển khai:** cấu hình, vai trò, công cụ và nguồn lực đã được thiết lập.
- **Vận hành:** log, ticket, biên bản rà soát, kết quả kiểm thử và hành động thực tế cho thấy kiểm soát hoạt động trong kỳ.

Một chính sách được ký không chứng minh quy trình đã vận hành. Một ảnh chụp cấu hình không chứng minh cấu hình đó bao phủ toàn bộ hệ thống hoặc hoạt động ổn định trong kỳ.

### 19.2. Kế hoạch assurance dựa trên rủi ro

Tập đoàn ưu tiên đánh giá độc lập đối với:

- Dịch vụ và dữ liệu trọng yếu.
- Quyền đặc quyền và SoD.
- Kiểm soát dùng chung có ảnh hưởng nhiều công ty.
- Nhà cung cấp có mức tập trung cao.
- Ngoại lệ vượt ngưỡng hoặc kéo dài.
- Kế hoạch phục hồi chưa đạt trong diễn tập.
- Khoảng trống tuân thủ có tác động lớn.

### 19.3. Tái sử dụng bằng chứng

Bằng chứng chung có thể được tái sử dụng cho nhiều đánh giá nếu đúng phạm vi, kỳ và tiêu chí. Ví dụ, một báo cáo kiểm thử IAM tập trung có thể hỗ trợ nhiều công ty thành viên nếu bao phủ đúng tenant, cấu hình và quyền liên quan. Không nên tái sử dụng một báo cáo chung để kết luận cho hệ thống địa phương chưa nằm trong phạm vi.

### 19.4. Theo dõi phát hiện

Mỗi phát hiện có mức độ, nguyên nhân, chủ sở hữu, hành động, thời hạn và tiêu chí đóng. Người xác nhận đóng cần kiểm tra bằng chứng, không chỉ dựa trên trạng thái do người thực hiện cập nhật.

## 20. Kiến trúc thông tin và nền tảng GRC

### 20.1. Dữ liệu quản trị cần liên kết

Nền tảng GRC cần liên kết các thực thể:

- Pháp nhân, đơn vị, dịch vụ và quy trình.
- Tài sản, dữ liệu và nhà cung cấp.
- Nguồn nghĩa vụ và điều khoản.
- Rủi ro, kịch bản và mức đánh giá.
- Mục tiêu kiểm soát và kiểm soát.
- Chủ sở hữu, người vận hành và người phê duyệt.
- Bằng chứng, đánh giá, phát hiện và hành động.
- Ngoại lệ, quyết định chấp nhận và ngày hết hạn.
- Sự cố, thay đổi và kết quả diễn tập.

### 20.2. Nguồn dữ liệu tích hợp

| Hệ thống | Dữ liệu tích hợp | Mục đích |
|---|---|---|
| HRIS | Nhân sự, đơn vị, chức danh, trạng thái làm việc | Vòng đời danh tính và trách nhiệm |
| IAM/IGA/PAM | Tài khoản, quyền, phê duyệt, access review | Quản trị truy cập và SoD |
| CMDB/Asset inventory | Hệ thống, dịch vụ, phụ thuộc và chủ sở hữu | Phạm vi rủi ro và kiểm soát |
| ITSM | Thay đổi, sự cố, ticket và phê duyệt | Truy vết vận hành |
| SIEM | Sự kiện, cảnh báo và log | Bằng chứng giám sát |
| Vulnerability management | Lỗ hổng và trạng thái xử lý | Rủi ro kỹ thuật |
| Vendor management | Hợp đồng, đánh giá và gia hạn | Rủi ro bên thứ ba |
| Document management | Chính sách, quy trình và hồ sơ | Quản lý phiên bản, bằng chứng |
| Backup/DR | Sao lưu, khôi phục và diễn tập | Assurance về khả năng phục hồi |

### 20.3. Tự động hóa có kiểm soát

Tự động hóa có thể nhắc rà soát, thu thập bằng chứng, phát hiện ngoại lệ, so sánh phiên bản và tạo báo cáo. Tuy nhiên, quyết định về tính áp dụng pháp lý, mức rủi ro, chấp nhận rủi ro và kết luận assurance cần người có thẩm quyền xác nhận.

### 20.4. Chất lượng dữ liệu

Nền tảng GRC chỉ hữu ích nếu mã định danh, chủ sở hữu, phạm vi và trạng thái chính xác. Cần xác định nguồn có thẩm quyền cho từng trường, quy tắc đồng bộ, người sửa dữ liệu và cách xử lý bản ghi trùng hoặc lỗi thời.

## 21. Báo cáo quản trị cho lãnh đạo

### 21.1. Báo cáo không chỉ là dashboard số lượng

Lãnh đạo cần hiểu mức độ phơi lộ, xu hướng, tác động và quyết định cần thiết. Báo cáo nên kết hợp chỉ số định lượng với giải thích bối cảnh.

### 21.2. Cấu trúc báo cáo quý

1. Rủi ro trọng yếu toàn tập đoàn và thay đổi so với kỳ trước.
2. Rủi ro vượt khẩu vị, ngưỡng hoặc giới hạn.
3. Sự cố nghiêm trọng và tác động đã xác minh.
4. Rủi ro tập trung nhà cung cấp, công nghệ và dịch vụ dùng chung.
5. Trạng thái kiểm soát trọng yếu và khoảng trống.
6. Ngoại lệ đang còn hiệu lực, sắp hết hạn hoặc quá hạn.
7. Khả năng phục hồi và kết quả diễn tập.
8. Nghĩa vụ tuân thủ mới và thay đổi nguồn.
9. Hành động khắc phục chậm tiến độ.
10. Quyết định, ngân sách hoặc chuyển cấp cần lãnh đạo.

### 21.3. Chỉ số cấp tập đoàn

| Chỉ số | Cách diễn giải |
|---|---|
| Rủi ro còn lại vượt khẩu vị | Cho biết vấn đề cần quyết định hoặc xử lý ưu tiên |
| Số rủi ro liên đơn vị có chủ sở hữu tổng thể | Cho biết mức độ quản trị phụ thuộc chung |
| Tỷ lệ kiểm soát trọng yếu có bằng chứng vận hành đúng kỳ | Cho biết khả năng chứng minh hiệu lực kiểm soát |
| Ngoại lệ quá hạn | Cho biết rủi ro được chấp nhận nhưng chưa được xử lý đúng thời hạn |
| Quyền đặc quyền chưa được rà soát | Cho biết khoảng trống kiểm soát truy cập |
| Nhà cung cấp trọng yếu chưa có phương án thoát đã kiểm thử | Cho biết phụ thuộc khó thay thế |
| Dịch vụ trọng yếu không đạt RTO/RPO trong kiểm thử | Cho biết năng lực phục hồi chưa đáp ứng |
| Hành động kiểm toán quá hạn | Cho biết phát hiện chưa được xử lý |
| Thời gian phát hiện và điều phối sự cố | Cho biết hiệu quả phát hiện và chỉ huy |
| Tỷ lệ mapping nghĩa vụ được xác nhận và đánh giá | Cho biết mức độ quản lý yêu cầu tuân thủ |

Không nên đặt mục tiêu giảm mọi chỉ số xuống bằng không. Ví dụ, số phát hiện tăng có thể phản ánh khả năng giám sát tốt hơn. Cần xem chất lượng phát hiện, mức độ, xu hướng và khả năng xử lý.

## 22. Kế hoạch triển khai trong 12 tháng

Tập đoàn không triển khai mọi thành phần cùng lúc. Lộ trình chia theo giai đoạn để tạo nền tảng, xử lý rủi ro ưu tiên và mở rộng.

| Giai đoạn | Trọng tâm | Kết quả cần có |
|---|---|---|
| Tháng 1-2 | Mandate và thiết kế governance | Điều lệ, vai trò, ma trận thẩm quyền, danh mục đơn vị và dịch vụ trọng yếu |
| Tháng 3-4 | Chuẩn hóa phương pháp | Taxonomy, thang rủi ro, khẩu vị, mẫu risk register và cơ chế chuyển cấp |
| Tháng 5-6 | Kiểm soát và nghĩa vụ | Control catalog, danh mục nghĩa vụ, mapping ưu tiên, chính sách nền |
| Tháng 7-8 | Rủi ro dùng chung | Bản đồ phụ thuộc, nhà cung cấp trọng yếu, IAM/SoD và kiểm soát dịch vụ chung |
| Tháng 9-10 | Assurance và vận hành | Kế hoạch kiểm thử, thu thập bằng chứng, báo cáo và theo dõi phát hiện |
| Tháng 11-12 | Đánh giá hiệu lực và mở rộng | Rà soát độc lập, cải tiến, kế hoạch năm tiếp theo và mở rộng đến các đơn vị |

### 22.1. Giai đoạn 1: Mandate và thiết kế

Ban điều hành phê duyệt mục tiêu, phạm vi, nguồn lực và người bảo trợ. CISO và CRO phối hợp xây dựng mô hình governance, điều lệ ủy ban, ma trận thẩm quyền và cơ chế báo cáo.

### 22.2. Giai đoạn 2: Chuẩn hóa phương pháp

Thống nhất taxonomy, thang đánh giá, định nghĩa rủi ro vốn có/rủi ro còn lại, khẩu vị, ngưỡng và mẫu hồ sơ. Chọn một số dịch vụ trọng yếu để thử nghiệm phương pháp trước khi áp dụng rộng.

### 22.3. Giai đoạn 3: Kiểm soát và nghĩa vụ

Xây control catalog, mapping các nguồn yêu cầu ưu tiên, xác định chủ sở hữu và bằng chứng. Không cố mapping mọi điều khoản ngay lập tức; ưu tiên nguồn có thời hạn, tác động và phạm vi lớn.

### 22.4. Giai đoạn 4: Phụ thuộc dùng chung

Lập bản đồ dịch vụ, nền tảng, nhà cung cấp, dữ liệu và miền lỗi. Tập trung xử lý quyền đặc quyền, SoD, dịch vụ định danh, sao lưu và nhà cung cấp có tác động liên đơn vị.

### 22.5. Giai đoạn 5: Assurance và vận hành

Thiết lập quy trình đánh giá thiết kế/vận hành, thu thập bằng chứng và quản lý phát hiện. Thử nghiệm dashboard và báo cáo với một nhóm lãnh đạo trước khi mở rộng.

### 22.6. Giai đoạn 6: Đánh giá hiệu lực

Kiểm tra governance có tạo ra quyết định kịp thời, trách nhiệm rõ và giảm khoảng trống không. Điều chỉnh cơ cấu, phương pháp, công cụ và nguồn lực theo kết quả.

## 23. Quyết định khó trong quá trình triển khai

### 23.1. Chuẩn hóa hay linh hoạt?

Nếu tập đoàn chuẩn hóa mọi quy trình đến từng thao tác, đơn vị có thể khó đáp ứng đặc thù. Nếu để mọi đơn vị tự quyết, tập đoàn không thể tổng hợp rủi ro. Cách tiếp cận phù hợp là chuẩn hóa kết quả và yêu cầu tối thiểu, cho phép phương thức triển khai khác nhau khi chứng minh được mức bảo vệ tương đương hoặc cao hơn.

### 23.2. Tập trung hay phân quyền?

Các dịch vụ dùng chung cần chủ sở hữu tập trung, nhưng quyền quyết định nghiệp vụ và dữ liệu phải nằm ở đơn vị có trách nhiệm. Quyền khẩn cấp có thể được tập trung theo ma trận thẩm quyền, nhưng phải có giới hạn và hậu kiểm.

### 23.3. Một công cụ GRC hay nhiều công cụ?

Một nền tảng chung có thể tăng khả năng tổng hợp, nhưng không nhất thiết thay thế mọi công cụ chuyên môn. Tập đoàn cần xác định nguồn có thẩm quyền, định danh chung và giao diện tích hợp. Không nên mua công cụ trước khi quy trình, dữ liệu và trách nhiệm được xác định.

### 23.4. Xử lý rủi ro cũ hay thiết kế governance trước?

Hai việc cần diễn ra song song. Rủi ro nghiêm trọng cần xử lý ngay; governance cần được thiết lập để duy trì kiểm soát và tránh tái diễn. Không nên chờ hoàn tất toàn bộ mô hình mới xử lý một quyền đặc quyền đang bị cấp sai hoặc một nhà cung cấp không có kiểm soát cần thiết.

### 23.5. Chấp nhận ngoại lệ hay dừng hoạt động?

Quyết định cần dựa trên tác động, khẩu vị, nghĩa vụ, phương án thay thế và thẩm quyền. Ngoại lệ phải có thời hạn, kiểm soát bù đắp và người chấp nhận. Nếu không có biện pháp đủ hiệu lực hoặc nghĩa vụ không cho phép, có thể cần giới hạn hoặc dừng hoạt động liên quan.

## 24. Kết quả kỳ vọng sau 12 tháng

Nếu chương trình được triển khai và vận hành đúng, tập đoàn kỳ vọng:

- Có một cơ chế governance được phê duyệt, có diễn đàn và quyền hạn rõ.
- Mỗi công ty thành viên có chủ sở hữu rủi ro và đầu mối GRC.
- Có taxonomy, phương pháp đánh giá và khẩu vị rủi ro thống nhất.
- Rủi ro liên đơn vị và phụ thuộc dùng chung được nhận diện.
- Các kiểm soát trọng yếu có chủ sở hữu và bằng chứng.
- Các nghĩa vụ ưu tiên được mapping đến kiểm soát và đánh giá.
- Quyền đặc quyền và xung đột SoD được theo dõi.
- Nhà cung cấp trọng yếu được đánh giá và có phương án liên tục phù hợp.
- Sự cố lớn có IC, bức tranh tình huống và nhật ký quyết định.
- Dịch vụ trọng yếu có ngưỡng chịu đựng, RTO/RPO/MBCO và kết quả kiểm thử.
- Báo cáo lãnh đạo tập trung vào rủi ro, xu hướng và quyết định.
- Phát hiện và ngoại lệ có chủ sở hữu, thời hạn và cơ chế xác minh đóng.

Kết quả này không đồng nghĩa mọi rủi ro đã được loại bỏ hoặc mọi nghĩa vụ đều tự động được đáp ứng. Nó cho thấy tổ chức có cơ chế nhận diện, quyết định, kiểm soát, giám sát và cải tiến có thể kiểm chứng.

## 25. Bài tập phân tích case study

### 25.1. Tình huống mở rộng

Sau khi governance được thiết kế, tập đoàn chuẩn bị hợp nhất nền tảng định danh của sáu công ty thành một dịch vụ IAM dùng chung. Dự án giúp chuẩn hóa xác thực và giảm chi phí vận hành, nhưng làm tăng mức phụ thuộc vào một nền tảng và một đội quản trị tập trung.

Trong giai đoạn thử nghiệm, nhóm dự án phát hiện:

- Một số ứng dụng cũ không hỗ trợ đầy đủ xác thực mạnh.
- Một công ty thành viên có tài khoản dịch vụ không rõ chủ sở hữu.
- Một nhà cung cấp hỗ trợ cần quyền quản trị trong thời gian chuyển đổi.
- Kế hoạch khôi phục IAM chưa được kiểm thử cùng các ứng dụng trọng yếu.
- Một số chủ sở hữu nghiệp vụ chưa hoàn thành rà soát quyền.
- Chưa có quy trình thống nhất để xử lý truy cập khẩn cấp khi nền tảng IAM chính không khả dụng.

Ban dự án muốn triển khai trong quý hiện tại để đạt mục tiêu hợp nhất.

### 25.2. Yêu cầu phân tích

1. Xác định các bên liên quan và chủ sở hữu rủi ro ở cấp tập đoàn, công ty thành viên và dịch vụ dùng chung.
2. Xây dựng tối thiểu năm kịch bản rủi ro cho dự án hợp nhất IAM.
3. Phân biệt rủi ro tập trung, rủi ro chuyển đổi, rủi ro quyền đặc quyền và rủi ro SoD.
4. Đề xuất cổng phê duyệt và điều kiện trước khi triển khai.
5. Thiết kế trách nhiệm giữa Trung tâm Công nghệ, chủ sở hữu nghiệp vụ, IAM, CISO, CRO và nhà cung cấp.
6. Đề xuất phương án quản lý tài khoản dịch vụ chưa rõ chủ sở hữu và quyền nhà cung cấp.
7. Xác định yêu cầu kiểm thử phục hồi, truy cập khẩn cấp và khả năng vận hành khi IAM chính gián đoạn.
8. Xác định rủi ro còn lại cần chuyển cấp và cấp có thẩm quyền chấp nhận.
9. Đề xuất chỉ số theo dõi trong giai đoạn chuyển đổi và sau khi đưa vào vận hành.
10. Liệt kê bằng chứng cần lưu để kiểm toán quyết định triển khai.

### 25.3. Hướng dẫn xây dựng phương án

Một phương án tốt cần xem IAM dùng chung là dịch vụ trọng yếu có phụ thuộc liên đơn vị. Không nên chỉ đánh giá tính năng đăng nhập; cần đánh giá khả năng cấp quyền, thu hồi, khôi phục, tài khoản dịch vụ, quyền nhà cung cấp, log, SoD và các ứng dụng phụ thuộc.

Các điều kiện trước triển khai có thể gồm:

- Danh mục danh tính và tài khoản dịch vụ có chủ sở hữu.
- Quyền nhà cung cấp có phạm vi, thời hạn, phê duyệt và giám sát.
- Chủ sở hữu nghiệp vụ hoàn tất rà soát quyền trọng yếu.
- Ứng dụng cũ có kiểm soát bù đắp được phê duyệt.
- Kiểm thử khôi phục IAM và ứng dụng đầu cuối đạt tiêu chí.
- Có quy trình break-glass được bảo vệ và hậu kiểm.
- Log quản trị được chuyển đến kho độc lập.
- Có kế hoạch quay lui, chuyển đổi theo đợt và tiêu chí dừng.

Nếu một điều kiện trọng yếu chưa đạt, ban dự án cần đánh giá tác động và trình quyết định theo ma trận thẩm quyền. Việc đạt mục tiêu tiến độ không tự động là căn cứ để chấp nhận rủi ro vượt khẩu vị.

### 25.4. Sản phẩm đầu ra của người học

Người học nên chuẩn bị:

- Sơ đồ governance và ma trận RACI.
- Risk register cho dự án hợp nhất IAM.
- Ma trận xung đột SoD.
- Bảng điều kiện go/no-go.
- Kế hoạch xử lý rủi ro và ngoại lệ.
- Kế hoạch kiểm thử và phục hồi.
- Bản SITREP hoặc decision paper cho ban điều hành.
- Danh sách bằng chứng và chỉ số theo dõi.

## 26. Mẫu decision paper trình ban điều hành

Mẫu sau giúp chuyển phân tích rủi ro thành quyết định có thể truy vết.

~~~text
TIÊU ĐỀ: Quyết định triển khai dịch vụ IAM dùng chung
NGƯỜI TRÌNH: Chủ sở hữu chương trình / CISO
NGÀY: [Ngày trình]
PHẠM VI: [Pháp nhân, dịch vụ, hệ thống]

1. MỤC TIÊU VÀ BỐI CẢNH
2. PHẠM VI VÀ CÁC BÊN LIÊN QUAN
3. CÁC LỰA CHỌN
4. RỦI RO VÀ TÁC ĐỘNG
5. KIỂM SOÁT VÀ KẾT QUẢ KIỂM THỬ
6. ĐIỀU KIỆN GO / NO-GO
7. RỦI RO CÒN LẠI VÀ NGOẠI LỆ
8. NGUỒN LỰC VÀ CHI PHÍ
9. KHUYẾN NGHỊ
10. NGƯỜI CÓ THẨM QUYỀN VÀ QUYẾT ĐỊNH
11. ĐIỀU KIỆN, THỜI HẠN VÀ NGÀY RÀ SOÁT
12. BẰNG CHỨNG ĐÍNH KÈM
~~~

Decision paper cần trình bày cả lựa chọn và hệ quả. Nếu đề xuất triển khai có điều kiện, phải ghi rõ điều kiện nào là bắt buộc trước khi triển khai, điều kiện nào có thể hoàn tất sau với kiểm soát tạm thời, ai xác nhận và hậu quả nếu không đạt.

## 27. Những sai lầm thường gặp khi quản trị doanh nghiệp lớn

- **Tập trung hóa mọi quyết định:** tạo nút thắt phê duyệt và làm mờ trách nhiệm của đơn vị.
- **Phân quyền không có chuẩn chung:** không thể tổng hợp rủi ro và so sánh hiệu lực kiểm soát.
- **Coi CISO là chủ sở hữu mọi rủi ro:** chủ sở hữu nghiệp vụ và đơn vị vận hành không thực hiện trách nhiệm của mình.
- **Coi công ty mẹ chịu trách nhiệm thay mọi pháp nhân:** bỏ qua phạm vi và nghĩa vụ riêng của từng đơn vị.
- **Lập ủy ban nhưng không có quyền hạn:** họp nhiều nhưng không có quyết định, chủ sở hữu và thời hạn.
- **Chỉ báo cáo điểm rủi ro:** bỏ qua kịch bản, phụ thuộc, tác động và rủi ro tương quan.
- **Cộng điểm rủi ro cơ học:** đếm trùng hoặc che giấu sự cố có thể ảnh hưởng đồng thời.
- **Đo số lượng chính sách:** không kiểm tra kiểm soát có được triển khai và vận hành.
- **Mua công cụ GRC trước khi chuẩn hóa dữ liệu:** tự động hóa sự thiếu nhất quán.
- **Đánh đồng mapping với tuân thủ:** có liên kết nhưng không có bằng chứng hiệu lực.
- **Bỏ qua nhà cung cấp và subprocessor:** không nhìn thấy điểm phụ thuộc chung.
- **Không quản lý ngoại lệ:** rủi ro được chấp nhận không có thời hạn hoặc kiểm soát bù đắp.
- **Để kiểm toán nội bộ vận hành kiểm soát:** làm suy giảm tính độc lập của assurance.
- **Không kiểm thử dịch vụ đầu cuối:** từng thành phần đạt nhưng toàn bộ dịch vụ không phục hồi đúng mục tiêu.
- **Không theo dõi hành động:** phát hiện và bài học không chuyển thành thay đổi thực tế.

## 28. Kết luận

Governance cho doanh nghiệp lớn cần tạo ra một hệ thống trách nhiệm và quyết định thống nhất trên toàn tập đoàn, đồng thời giữ quyền chủ động phù hợp cho từng công ty thành viên. Mô hình liên bang với chính sách nền, phương pháp chung, chủ sở hữu rủi ro tại đơn vị và cơ chế giám sát tập trung giúp xử lý sự phân mảnh mà không biến mọi hoạt động thành quy trình phê duyệt tập trung. Hiệu lực governance được thể hiện qua khả năng tổng hợp rủi ro liên đơn vị, chuyển khẩu vị thành giới hạn, quản lý kiểm soát và nghĩa vụ, giám sát nhà cung cấp, điều phối sự cố, kiểm thử khả năng phục hồi và cung cấp bằng chứng. Công cụ GRC và báo cáo chỉ tạo giá trị khi dữ liệu có chất lượng, trách nhiệm rõ và các quyết định được theo dõi đến khi hoàn tất.
