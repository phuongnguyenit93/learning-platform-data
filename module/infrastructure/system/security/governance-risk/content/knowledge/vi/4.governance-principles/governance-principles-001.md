# Accountability

Trong chương **Nguyên tắc governance**, *accountability* là nguyên tắc yêu cầu một cá nhân hoặc vai trò được xác định phải giải trình về quyết định, kết quả và việc thực hiện nghĩa vụ đã được giao. Người giữ vai trò này cần hiểu rõ mình chịu trách nhiệm về điều gì, có quyền quyết định đến đâu, phải báo cáo cho ai và sẽ xử lý thế nào khi kết quả không đạt yêu cầu.

Trong module **SECURITY_GOVERNANCE_RISK**, accountability kết nối quản trị rủi ro an toàn thông tin với trách nhiệm quản lý thực tế. Từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động đến lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại, mỗi quyết định cần có chủ thể chịu trách nhiệm giải trình. Chính sách, phân quyền và bằng chứng giúp tổ chức biết ai đã quyết định, căn cứ nào được sử dụng và hành động tiếp theo thuộc về ai.

## 1. Accountability là gì?

Accountability thường được dịch là **trách nhiệm giải trình**. Đây là nghĩa vụ của một vai trò phải trả lời về kết quả trong phạm vi được giao, giải thích cơ sở của quyết định, cung cấp bằng chứng và chịu sự xem xét khi kết quả không đạt mục tiêu hoặc không tuân thủ chính sách.

Accountability bao gồm nhiều yếu tố:

- **Quyền sở hữu kết quả:** có một vai trò được xác định rõ là đầu mối chịu trách nhiệm cuối cùng về kết quả hoặc quyết định.
- **Quyền hạn phù hợp:** người giữ vai trò có thể đưa ra quyết định, yêu cầu hành động hoặc nâng cấp vấn đề trong phạm vi được ủy quyền.
- **Nghĩa vụ giải thích:** có thể trình bày mục tiêu, căn cứ, giả định, lựa chọn và lý do chấp nhận một mức rủi ro.
- **Bằng chứng:** có hồ sơ cho thấy quyết định đã được phê duyệt và hành động đã được thực hiện.
- **Theo dõi và khắc phục:** có cơ chế nhận diện sai lệch, xử lý vấn đề và xem xét lại quyết định khi bối cảnh thay đổi.

Accountability không chỉ xuất hiện khi xảy ra sự cố. Nó phải được xác lập từ lúc giao mục tiêu, trong quá trình vận hành và khi đánh giá kết quả. Nếu tổ chức chỉ hỏi “ai chịu lỗi?” sau một sự cố, accountability đã bị thu hẹp thành việc tìm người để quy trách nhiệm. Mục đích quản trị rộng hơn là bảo đảm quyết định có chủ thể, nguồn lực, giám sát và hành động khắc phục.

## 2. Phân biệt accountability với responsibility, authority và liability

Các khái niệm này thường đi cùng nhau nhưng trả lời những câu hỏi khác nhau.

| Khái niệm | Câu hỏi chính | Ý nghĩa trong an toàn thông tin |
|---|---|---|
| Accountability — trách nhiệm giải trình | Ai phải trả lời về kết quả và quyết định cuối cùng? | Chủ sở hữu rủi ro giải thích vì sao chọn phương án xử lý và vì sao rủi ro còn lại được chấp nhận |
| Responsibility — trách nhiệm thực hiện | Ai phải làm công việc cụ thể? | Nhóm vận hành cấu hình mã hóa, rà soát quyền truy cập hoặc chạy kiểm tra |
| Authority — thẩm quyền | Ai được phép quyết định hoặc phê duyệt điều gì? | Người được ủy quyền phê duyệt ngoại lệ, cấp nguồn lực hoặc chấp nhận rủi ro trong hạn mức |
| Liability — trách nhiệm pháp lý | Ai có thể phải chịu hậu quả pháp lý theo luật, hợp đồng hoặc quy định áp dụng? | Tổ chức hoặc cá nhân có thể chịu nghĩa vụ pháp lý tùy vai trò, hành vi và quy định liên quan |

Ví dụ, kỹ sư hệ thống có responsibility cấu hình mã hóa cho bản sao lưu. Chủ sở hữu dịch vụ có thể là người accountable về việc bảo vệ dịch vụ và bảo đảm kiểm soát được triển khai. Người quản lý được ủy quyền có authority phê duyệt thay đổi hoặc chấp nhận rủi ro trong giới hạn. Liability được xác định theo luật, hợp đồng và tình tiết cụ thể; nó không thể suy ra chỉ từ một bảng phân công nội bộ.

Một người có thể giữ nhiều vai trò, nhưng tổ chức phải nói rõ vai trò nào đang được thực hiện trong từng quyết định. Việc một người trực tiếp làm công việc không tự động khiến họ có thẩm quyền phê duyệt kết quả hoặc chấp nhận rủi ro.

## 3. Các nguyên tắc thiết kế accountability

Một mô hình accountability hữu hiệu cần tuân theo các nguyên tắc sau.

### 3.1. Rõ chủ thể và phạm vi

Mỗi kết quả quan trọng, rủi ro hoặc quyết định cần có một vai trò chịu trách nhiệm giải trình được chỉ định. Phạm vi phải đủ cụ thể để biết trách nhiệm bắt đầu và kết thúc ở đâu: hệ thống nào, loại dữ liệu nào, quy trình nào, kỳ báo cáo nào hoặc ngưỡng rủi ro nào.

Tránh mô tả chung chung như “bộ phận CNTT chịu trách nhiệm bảo mật”. Cách mô tả này không cho biết nhóm nào chịu trách nhiệm với dịch vụ nào, ai phê duyệt ngoại lệ và ai báo cáo khi kiểm soát không hiệu quả.

### 3.2. Gắn trách nhiệm với thẩm quyền

Không thể yêu cầu một người chịu trách nhiệm về kết quả nhưng lại không cho họ quyền đưa ra quyết định hoặc yêu cầu nguồn lực cần thiết. Khi thẩm quyền không đủ, văn bản phân công phải chỉ rõ cấp quản lý có quyền phê duyệt và tuyến nâng cấp.

Ví dụ, chủ sở hữu rủi ro có thể được giao theo dõi rủi ro và đề xuất phương án xử lý, nhưng ngân sách triển khai vượt hạn mức của họ phải được trình cấp quản lý có thẩm quyền.

### 3.3. Phân biệt quyền sở hữu với việc thực hiện

Người accountable có thể giao nhóm chuyên môn thực hiện công việc. Việc giao nhiệm vụ cần nêu rõ đầu ra, thời hạn, tiêu chí nghiệm thu và cách báo cáo. Người giữ trách nhiệm giải trình vẫn phải theo dõi việc thực hiện trong phạm vi vai trò của mình.

Nếu tổ chức chính thức chuyển giao quyền sở hữu một rủi ro hoặc dịch vụ cho vai trò khác, hồ sơ phân công, quyền hạn và tuyến báo cáo cần được cập nhật. Không nên dựa vào thỏa thuận miệng hoặc giả định rằng người nhận việc đã tiếp nhận toàn bộ trách nhiệm.

### 3.4. Có thể kiểm chứng

Trách nhiệm giải trình cần được hỗ trợ bằng bằng chứng: quyết định, phê duyệt, hồ sơ rủi ro, kết quả kiểm soát, báo cáo và biên bản rà soát. Bằng chứng phải cho biết ai thực hiện hoặc phê duyệt, thời điểm, phạm vi và phiên bản liên quan.

### 3.5. Có cơ chế phản biện và nâng cấp

Người thực hiện cần có cách báo cáo khi nhiệm vụ không khả thi, nguồn lực thiếu, kiểm soát thất bại hoặc rủi ro vượt ngưỡng. Người giám sát phải xem xét thông tin bất lợi và đưa ra quyết định hoặc nâng cấp đúng thời hạn. Một mô hình chỉ ghi nhận kết quả tốt mà không có cách báo cáo vấn đề sẽ tạo động cơ che giấu sai lệch.

### 3.6. Tương xứng với mức độ rủi ro

Rủi ro càng lớn, quyết định càng cần được xem xét ở cấp có thẩm quyền và năng lực phù hợp. Không phải mọi sự kiện đều cần trình ban lãnh đạo; tổ chức nên thiết lập ngưỡng, cấp phê duyệt và thời hạn báo cáo theo mức tác động.

## 4. Accountability trong cấu trúc governance

Accountability cần được thể hiện xuyên suốt từ cấp định hướng đến cấp vận hành. Tên chức danh và sơ đồ tổ chức có thể khác nhau, nhưng các vai trò sau thường cần được xác định.

| Cấp hoặc vai trò | Phạm vi accountability | Ví dụ về đầu ra |
|---|---|---|
| Hội đồng quản trị hoặc cơ quan quản trị cao nhất | Giám sát cách tổ chức quản lý rủi ro; xem xét mức độ phù hợp giữa rủi ro và mục tiêu; phê duyệt hoặc giám sát khẩu vị rủi ro theo cơ chế quản trị | Biên bản giám sát, quyết định định hướng, yêu cầu hành động |
| Ban điều hành | Chuyển định hướng thành chính sách, nguồn lực, mục tiêu và cơ chế thực hiện; bảo đảm các đơn vị báo cáo rủi ro | Chính sách được phê duyệt, ngân sách, báo cáo quản trị |
| Chủ sở hữu nghiệp vụ hoặc dịch vụ | Chịu trách nhiệm về rủi ro ảnh hưởng đến mục tiêu nghiệp vụ trong phạm vi được giao | Quyết định xử lý, kế hoạch liên tục, báo cáo rủi ro dịch vụ |
| Chủ sở hữu rủi ro | Theo dõi một rủi ro cụ thể, đánh giá phương án ứng phó và đề xuất hoặc phê duyệt chấp nhận rủi ro theo hạn mức | Hồ sơ rủi ro, quyết định xử lý, ngày rà soát |
| Chủ sở hữu tài sản hoặc dữ liệu | Bảo đảm tài sản có phân loại, yêu cầu bảo vệ và quyền sử dụng phù hợp | Danh mục tài sản, phân loại dữ liệu, phê duyệt truy cập |
| Chủ sở hữu kiểm soát | Bảo đảm kiểm soát được thiết kế, vận hành và có bằng chứng | Mô tả kiểm soát, kết quả kiểm tra, kế hoạch khắc phục |
| Bộ phận an ninh thông tin và quản trị rủi ro | Cung cấp phương pháp, tư vấn, giám sát và báo cáo theo nhiệm vụ được giao | Tiêu chuẩn, hướng dẫn, phân tích rủi ro, báo cáo độc lập theo chức năng |
| Kiểm toán nội bộ hoặc chức năng đảm bảo độc lập | Đánh giá độc lập về governance và hiệu lực kiểm soát; báo cáo phát hiện theo điều lệ | Báo cáo kiểm toán, khuyến nghị, xác nhận theo dõi khắc phục |

Hội đồng quản trị giám sát tổng thể, nhưng không nhất thiết phê duyệt mọi rủi ro vận hành. Quyền chấp nhận rủi ro cần được phân cấp theo khẩu vị, ngưỡng và văn bản ủy quyền. Một quyết định chỉ được xem là hợp lệ khi người phê duyệt có thẩm quyền đối với loại rủi ro và mức tác động tương ứng.

## 5. Kết nối accountability với mô hình ba tuyến

Mô hình ba tuyến có thể giúp tổ chức làm rõ cách quản lý rủi ro, hỗ trợ giám sát và đảm bảo độc lập:

- **Tuyến thứ nhất — các đơn vị vận hành:** trực tiếp sở hữu và quản lý rủi ro phát sinh trong hoạt động; thực hiện kiểm soát và báo cáo sai lệch.
- **Tuyến thứ hai — các chức năng chuyên môn và giám sát:** cung cấp chính sách, phương pháp, tư vấn, theo dõi và thách thức việc quản lý rủi ro của tuyến thứ nhất.
- **Tuyến thứ ba — kiểm toán nội bộ:** cung cấp đảm bảo độc lập về governance, quản trị rủi ro và kiểm soát theo phạm vi kiểm toán.

Mô hình này không có nghĩa trách nhiệm được chia đều hoặc chuyển hết cho một tuyến. Đơn vị vận hành vẫn là nơi trực tiếp quản lý rủi ro trong công việc hằng ngày. Chức năng tuyến hai hỗ trợ và giám sát theo nhiệm vụ; tuyến ba đánh giá độc lập. Cơ chế báo cáo cần bảo đảm vấn đề trọng yếu có thể được chuyển lên cấp quản trị phù hợp.

Để giữ tính độc lập, tổ chức cần tránh để một chức năng vừa thiết kế hoặc vận hành kiểm soát, vừa tự đưa ra đảm bảo độc lập về chính kiểm soát đó mà không có biện pháp xử lý xung đột lợi ích.

## 6. Thiết lập accountability cho quản trị rủi ro an toàn thông tin

Có thể áp dụng quy trình sau để gắn trách nhiệm giải trình với vòng đời rủi ro.

### Bước 1: Xác định đối tượng cần quản trị

Xác định tài sản, dữ liệu, hệ thống, dịch vụ, quy trình hoặc mục tiêu kinh doanh liên quan. Mô tả phạm vi đủ rõ để không nhầm lẫn giữa một tài sản với toàn bộ hệ thống hoặc giữa rủi ro của một dịch vụ với rủi ro cấp tổ chức.

### Bước 2: Chỉ định chủ sở hữu và ghi nhận phạm vi

Chọn người có hiểu biết về hoạt động chịu ảnh hưởng và có khả năng điều phối hoặc trình quyết định. Hồ sơ cần ghi tên vai trò, phạm vi, người thay thế khi vắng mặt, cấp báo cáo và thời điểm rà soát việc phân công.

### Bước 3: Xác định thẩm quyền và ngưỡng quyết định

Nêu rõ người đó được quyền phê duyệt điều gì: chấp nhận rủi ro đến mức nào, cấp nguồn lực bao nhiêu, cho phép ngoại lệ trong bao lâu hoặc phê duyệt thay đổi thuộc phạm vi nào. Với quyết định vượt ngưỡng, chỉ rõ cấp nhận báo cáo và thời gian cần phản hồi.

### Bước 4: Giao trách nhiệm thực hiện

Mỗi hành động xử lý rủi ro cần có người thực hiện, chủ sở hữu kết quả, thời hạn, nguồn lực, tiêu chí hoàn thành và bằng chứng cần nộp. Tránh giao nhiệm vụ chỉ bằng tên nhóm chung chung nếu không thể truy ra cá nhân hoặc vai trò đầu mối.

### Bước 5: Theo dõi và yêu cầu báo cáo

Thiết lập chu kỳ báo cáo phù hợp với mức rủi ro. Báo cáo cần thể hiện trạng thái kiểm soát, tiến độ xử lý, vấn đề tồn đọng, thay đổi trong bối cảnh và rủi ro còn lại. Chủ sở hữu phải xem xét báo cáo và ghi lại quyết định.

### Bước 6: Phản biện và nâng cấp

Khi kiểm soát không đạt, hành động quá hạn hoặc rủi ro vượt khẩu vị, người phát hiện cần báo cáo theo tuyến đã định. Cấp có thẩm quyền quyết định bổ sung nguồn lực, thay đổi phương án, tạm dừng hoạt động, chấp nhận rủi ro trong hạn mức hoặc trình cấp cao hơn.

### Bước 7: Rà soát lại trách nhiệm

Rà soát khi có thay đổi nhân sự, cơ cấu tổ chức, nhà cung cấp, công nghệ, quy trình hoặc mục tiêu. Một vai trò đã thay đổi nhưng danh mục chủ sở hữu không được cập nhật sẽ làm đứt chuỗi accountability.

## 7. Ví dụ thực tế: bản sao lưu dữ liệu khách hàng chưa được mã hóa

Một doanh nghiệp lưu bản sao lưu chứa dữ liệu khách hàng trên nền tảng đám mây. Trong đợt kiểm tra, bộ phận an ninh thông tin phát hiện một vùng lưu trữ chưa bật mã hóa. Nếu tài khoản bị chiếm quyền, dữ liệu có thể bị truy cập trái phép.

Tổ chức đã xác định chủ sở hữu dịch vụ là người chịu trách nhiệm giải trình về rủi ro của dịch vụ; nhóm vận hành đám mây triển khai cấu hình; bộ phận an ninh thông tin tư vấn tiêu chuẩn và theo dõi; chủ sở hữu dữ liệu xác nhận mức độ nhạy cảm; cấp điều hành phê duyệt các quyết định vượt hạn mức.

| Công việc hoặc quyết định | Vai trò thực hiện | Accountability và bằng chứng |
|---|---|---|
| Xác nhận loại dữ liệu và yêu cầu bảo vệ | Chủ sở hữu dữ liệu | Xác nhận phân loại và yêu cầu bảo vệ dữ liệu |
| Đánh giá nguy cơ và đề xuất biện pháp | An ninh thông tin cùng nhóm kỹ thuật | Hồ sơ đánh giá, khuyến nghị mã hóa và kiểm soát khóa |
| Triển khai mã hóa và kiểm thử khôi phục | Nhóm vận hành đám mây | Phiếu thay đổi, cấu hình, kết quả kiểm thử |
| Bảo đảm biện pháp được vận hành ổn định | Chủ sở hữu kiểm soát | Lịch kiểm tra, kết quả giám sát và xử lý sai lệch |
| Quyết định về rủi ro còn lại trong hạn mức | Chủ sở hữu dịch vụ hoặc rủi ro theo ủy quyền | Quyết định có căn cứ, người phê duyệt, ngày hết hạn hoặc ngày rà soát |
| Xử lý rủi ro vượt ngưỡng được ủy quyền | Cấp điều hành có thẩm quyền | Biên bản quyết định, nguồn lực và chỉ đạo thực hiện |

Giả sử nhóm vận hành không thể hoàn thành thay đổi trong thời hạn vì hệ thống cũ không hỗ trợ mã hóa. Nhóm phải báo cáo trở ngại, tác động và phương án thay thế. Chủ sở hữu dịch vụ xem xét phương án tạm thời như giới hạn quyền truy cập, tách vùng lưu trữ hoặc thay đổi lịch sao lưu; nếu rủi ro còn lại vượt hạn mức, họ trình cấp có thẩm quyền. Việc nhóm kỹ thuật đã gửi cảnh báo không tự động hoàn thành nghĩa vụ giải trình của chủ sở hữu dịch vụ.

Sau khi thay đổi được triển khai, cần xác nhận mã hóa thực sự có hiệu lực, khóa được quản lý phù hợp, quyền truy cập được giới hạn và quy trình khôi phục vẫn hoạt động. Chủ sở hữu kiểm soát cung cấp bằng chứng kiểm tra; chủ sở hữu rủi ro xem xét kết quả và cập nhật hồ sơ. Nếu bằng chứng không đầy đủ, trạng thái rủi ro không nên được đóng chỉ dựa trên thông báo “đã triển khai”.

## 8. Bằng chứng chứng minh accountability

Tổ chức cần lưu được cả bằng chứng về việc phân công và bằng chứng về kết quả thực hiện.

| Nội dung cần chứng minh | Bằng chứng phù hợp | Câu hỏi rà soát |
|---|---|---|
| Vai trò và phạm vi đã được giao | Điều lệ, mô tả vai trò, ma trận trách nhiệm, quyết định bổ nhiệm | Phạm vi và người chịu trách nhiệm có rõ không? |
| Thẩm quyền được xác lập | Ma trận ủy quyền, chính sách phê duyệt, giới hạn chấp nhận rủi ro | Người quyết định có đúng thẩm quyền không? |
| Rủi ro có chủ sở hữu | Hồ sơ rủi ro, danh mục tài sản và dịch vụ | Chủ sở hữu đã xác nhận và có đủ khả năng thực hiện vai trò không? |
| Hành động được giao và theo dõi | Kế hoạch xử lý, phiếu công việc, thời hạn, trạng thái | Mỗi hành động có người thực hiện và người theo dõi không? |
| Quyết định có căn cứ | Biên bản họp, hồ sơ lựa chọn, phê duyệt và giả định | Có thể tái dựng lý do và thông tin tại thời điểm quyết định không? |
| Kiểm soát đã vận hành | Nhật ký, kết quả kiểm tra, báo cáo giám sát, bằng chứng khắc phục | Bằng chứng có bao phủ đúng phạm vi và thời gian cần thiết không? |
| Sai lệch được xử lý | Hồ sơ ngoại lệ, sự cố, nâng cấp và hành động khắc phục | Vấn đề có được xử lý đúng cấp và đúng thời hạn không? |
| Trách nhiệm được rà soát | Biên bản rà soát định kỳ, lịch sử cập nhật chủ sở hữu | Phân công có còn phù hợp sau thay đổi không? |

Bằng chứng cần có nguồn gốc rõ, thời điểm, người tạo hoặc phê duyệt, phạm vi và khả năng truy xuất. Quyền truy cập hồ sơ phải được giới hạn phù hợp với độ nhạy cảm. Nhật ký hệ thống có thể chứng minh một thao tác đã diễn ra, nhưng thường không tự chứng minh người quản lý đã xem xét và chấp nhận rủi ro. Muốn chứng minh accountability, cần kết hợp bằng chứng thực hiện với bằng chứng giám sát và quyết định.

## 9. Đo lường hiệu quả accountability

Một số chỉ số có thể giúp phát hiện điểm yếu trong mô hình trách nhiệm giải trình:

- Tỷ lệ tài sản, dịch vụ và rủi ro quan trọng có chủ sở hữu đã xác nhận.
- Tỷ lệ chủ sở hữu có quyền hạn và tuyến báo cáo được ghi nhận đầy đủ.
- Tỷ lệ hành động xử lý rủi ro hoàn thành đúng hạn.
- Số quyết định chấp nhận rủi ro đã hết hạn hoặc chưa được rà soát.
- Thời gian trung bình từ lúc phát hiện vấn đề trọng yếu đến khi được nâng cấp đúng cấp.
- Tỷ lệ kiểm soát quan trọng có bằng chứng kiểm tra trong kỳ.
- Số phát hiện lặp lại do hành động khắc phục không xử lý nguyên nhân gốc.

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, người tổng hợp, tần suất, ngưỡng cảnh báo và hành động khi vượt ngưỡng. Không nên đánh giá người giữ accountability chỉ bằng tỷ lệ hoàn thành công việc. Cần xem xét chất lượng quyết định, mức độ giảm rủi ro, tính trung thực của báo cáo và khả năng phát hiện sớm vấn đề.

## 10. Các lỗi thường gặp

- **Trách nhiệm giải trình không gắn với quyền hạn:** người được giao phải chịu kết quả nhưng không có khả năng yêu cầu nguồn lực hoặc nâng cấp vấn đề.
- **Nhiều vai trò cùng chịu trách nhiệm cuối cùng mà không có cơ chế rõ:** khi xảy ra sai lệch, các bên đùn đẩy hoặc chờ nhau quyết định.
- **Nhầm người thực hiện với người accountable:** nhóm kỹ thuật hoàn thành thao tác nhưng không ai xem xét rủi ro còn lại và phê duyệt kết quả.
- **Giao việc nhưng không theo dõi:** nhiệm vụ được chuyển cho nhà cung cấp hoặc nhóm khác mà chủ sở hữu không kiểm tra đầu ra.
- **Phê duyệt vượt thẩm quyền:** người quản lý chấp nhận rủi ro vượt hạn mức hoặc gia hạn ngoại lệ mà không trình cấp phù hợp.
- **Chỉ lưu bằng chứng hoàn thành:** hồ sơ cho thấy đã làm một thao tác nhưng không thể hiện quyết định, giám sát và hiệu lực của kiểm soát.
- **Không cập nhật chủ sở hữu:** nhân sự hoặc cơ cấu thay đổi nhưng hồ sơ vẫn trỏ đến người không còn giữ vai trò.
- **Biến accountability thành văn hóa đổ lỗi:** nhân viên ngại báo cáo vấn đề, khiến tổ chức mất cơ hội khắc phục sớm.

## 11. Tự kiểm tra mô hình accountability

Khi xem xét một rủi ro, dịch vụ hoặc kiểm soát quan trọng, hãy tự hỏi:

1. Vai trò nào chịu trách nhiệm giải trình về kết quả và phạm vi đó được ghi ở đâu?
2. Người giữ vai trò có thẩm quyền, năng lực, thông tin và nguồn lực phù hợp không?
3. Ai trực tiếp thực hiện từng hành động và tiêu chí hoàn thành là gì?
4. Quyết định nào được phép phê duyệt tại cấp hiện tại, quyết định nào phải nâng cấp?
5. Người accountable nhận báo cáo với tần suất nào và phải phản hồi ra sao khi có sai lệch?
6. Bằng chứng nào cho thấy quyết định và hoạt động giám sát đã diễn ra?
7. Khi nhân sự, hệ thống hoặc bối cảnh rủi ro thay đổi, ai cập nhật quyền sở hữu và ma trận phân quyền?

Accountability biến trách nhiệm bảo mật thành cam kết có thể thực hiện và kiểm chứng. Khi chủ thể, phạm vi, thẩm quyền, hành động và bằng chứng được liên kết, tổ chức có thể đưa ra quyết định rủi ro có căn cứ, phát hiện sớm sai lệch và giải thích rõ cách mình bảo vệ tài sản cũng như mục tiêu kinh doanh.
