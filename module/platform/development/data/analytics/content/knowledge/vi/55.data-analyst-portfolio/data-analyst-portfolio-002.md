# Xác minh quyền công bố dữ liệu và thay dữ liệu nội bộ bằng mẫu giả lập khi cần

> **Chương:** Hồ sơ năng lực Data Analyst  
> **Module:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** biết kiểm tra quyền sử dụng và công bố dữ liệu trước khi đưa một dự án vào portfolio; nhận diện dữ liệu nhạy cảm và rủi ro tái nhận diện; thiết kế dữ liệu giả lập đủ hữu ích cho việc trình bày kỹ năng phân tích; kiểm tra cả tính hữu dụng lẫn nguy cơ tiết lộ; ghi rõ nguồn, giấy phép, giả định và giới hạn của sản phẩm.

## 1. Vì sao portfolio cần một bước kiểm tra quyền dữ liệu

Một portfolio Data Analyst thường có notebook, dashboard, biểu đồ, truy vấn SQL, báo cáo và mô tả kết quả. Những sản phẩm này có thể tiết lộ dữ liệu ngay cả khi analyst không đính kèm file dữ liệu gốc. Ảnh chụp dashboard có thể để lộ tên khách hàng, doanh thu theo cửa hàng, chiến dịch chưa công bố hoặc quy mô một phân khúc nhỏ. Đoạn SQL có thể lộ tên bảng nội bộ, cấu trúc hệ thống và quy tắc kinh doanh. Một con số tổng hợp tưởng như vô danh vẫn có thể tiết lộ hiệu quả của một đối tác hoặc một khách hàng lớn.

Quyền truy cập dữ liệu để làm công việc hằng ngày **không tự động bao gồm quyền đưa dữ liệu lên portfolio cá nhân, GitHub, blog, hồ sơ xin việc hoặc buổi phỏng vấn**. Tương tự, quyền dùng dữ liệu để vận hành sản phẩm không nhất thiết bao gồm quyền dùng dữ liệu cho mục đích đào tạo, nghiên cứu cá nhân hay quảng bá năng lực.

Trước khi công bố, analyst phải trả lời được ba câu hỏi:

1. **Tôi có quyền sử dụng nguồn dữ liệu này cho mục đích và đối tượng người xem cụ thể không?**
2. **Sản phẩm cuối có thể tiết lộ thông tin cá nhân, bí mật kinh doanh, tài sản trí tuệ hoặc thông tin hạn chế nào không?**
3. **Nếu không được phép công bố dữ liệu thật, tôi có thể chứng minh kỹ năng bằng dữ liệu công khai có giấy phép phù hợp hoặc dữ liệu giả lập độc lập không?**

Một dự án chỉ sẵn sàng đưa vào portfolio khi cả quyền sử dụng, quyền công bố và rủi ro của đầu ra đã được xem xét. Việc thay tên hoặc xóa một vài cột không đủ để kết luận dữ liệu an toàn.

## 2. Phân biệt quyền truy cập, quyền sử dụng và quyền công bố

Ba quyền này có phạm vi khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|:--|:--|:--|
| Quyền truy cập | Tôi có được xem hoặc tải dữ liệu để thực hiện công việc được giao không? | Nhân viên được cấp quyền đọc bảng đơn hàng để xây dashboard vận hành. |
| Quyền sử dụng | Tôi được dùng dữ liệu cho mục đích nào, trong thời gian nào và theo điều kiện nào? | Dữ liệu chỉ được dùng để đối soát đơn hàng trong phạm vi hợp đồng. |
| Quyền công bố | Tôi có được chia sẻ dữ liệu hoặc đầu ra cho người ngoài tổ chức không? | Công ty phê duyệt một báo cáo đã qua rà soát để đưa vào bài viết công khai. |

Không suy ra quyền sau từ quyền trước. Có quyền truy cập không có nghĩa có quyền tái sử dụng; có quyền phân tích không có nghĩa có quyền xuất bản.

### 2.1. Xác định chủ thể và nguồn cấp quyền

Một bộ dữ liệu có thể liên quan đến nhiều bên:

- Tổ chức thu thập hoặc tạo dữ liệu;
- Khách hàng, người dùng, nhân viên hoặc cá nhân có dữ liệu trong hệ thống;
- Nhà cung cấp nền tảng, đơn vị xử lý thanh toán, đối tác quảng cáo hoặc bên cấp dữ liệu;
- Chủ sở hữu cơ sở dữ liệu, phần mềm, nội dung hoặc tài sản trí tuệ;
- Bộ phận nội bộ chịu trách nhiệm nghiệp vụ, bảo mật, pháp chế và quản trị dữ liệu.

Đừng mặc định công ty đang lưu dữ liệu thì có toàn quyền công bố. Hợp đồng với đối tác, điều khoản nền tảng, giấy phép dữ liệu, nghĩa vụ bảo mật và quyền của chủ thể dữ liệu có thể giới hạn việc sử dụng hoặc chia sẻ.

### 2.2. Xác định chính xác sản phẩm định công bố

Phạm vi phê duyệt nên mô tả cụ thể:

- Tên dự án và mục đích portfolio;
- Nguồn, bảng, trường và khoảng thời gian dữ liệu;
- Có chứa bản ghi chi tiết, dữ liệu tổng hợp, biểu đồ, ảnh chụp hay mã truy vấn không;
- Nơi công bố: GitHub công khai, website cá nhân, hồ sơ tuyển dụng, bài thuyết trình riêng hoặc nền tảng khác;
- Người xem dự kiến: công chúng, nhà tuyển dụng, khách hàng hay người tham dự buổi phỏng vấn;
- Thời gian lưu, khả năng tải xuống, tái sử dụng và yêu cầu gỡ bỏ;
- Người hoặc bộ phận phê duyệt, phiên bản và ngày hiệu lực.

Một phê duyệt cho buổi trình bày nội bộ không nên được hiểu thành phê duyệt cho repository công khai. Nếu thay đổi audience, dữ liệu, hình thức hoặc mục đích, hãy kiểm tra lại phạm vi cho phép.

## 3. Kiểm tra nguồn dữ liệu và điều kiện cấp phép

Trước khi phân tích, lập hồ sơ nguồn dữ liệu. Tối thiểu cần có tên nguồn, đơn vị cung cấp, ngày lấy, phiên bản, giấy phép hoặc căn cứ sử dụng, mục đích được phép, nghĩa vụ ghi công và giới hạn chia sẻ.

### 3.1. Dữ liệu công khai không đồng nghĩa dữ liệu tự do

“Có thể tải xuống” chỉ mô tả khả năng truy cập. Nó không chứng minh người tải được quyền sao chép, sửa đổi, phân phối hoặc dùng thương mại.

Khi dùng dữ liệu công khai:

- Đọc giấy phép gắn với đúng phiên bản và đúng bộ dữ liệu;
- Kiểm tra điều khoản ghi công, chia sẻ tương tự, hạn chế thương mại hoặc hạn chế tạo sản phẩm phái sinh;
- Kiểm tra quyền đối với cơ sở dữ liệu, không chỉ quyền đối với từng tệp;
- Kiểm tra điều khoản API, website, nền tảng hoặc nhà cung cấp;
- Giữ URL nguồn, ngày tải, phiên bản, checksum nếu phù hợp và bản sao điều khoản tại thời điểm sử dụng;
- Không lấy dữ liệu cá nhân công khai rồi mặc định có thể tái xuất bản hoặc ghép với nguồn khác.

Ví dụ, giấy phép CC BY thường yêu cầu ghi công; giấy phép CC BY-SA có điều kiện chia sẻ tương tự đối với sản phẩm thuộc phạm vi giấy phép; CC0 hướng đến việc từ bỏ hoặc dành quyền rộng hơn trong phạm vi pháp luật cho phép. Open Database License (ODbL) có các điều kiện riêng liên quan đến cơ sở dữ liệu. Đây chỉ là ví dụ định hướng: phải đọc văn bản giấy phép cụ thể, phiên bản, ngoại lệ và luật áp dụng thay vì chỉ dựa vào tên viết tắt.

### 3.2. Dữ liệu do doanh nghiệp hoặc đối tác cung cấp

Kiểm tra hợp đồng, NDA, điều khoản dịch vụ, thỏa thuận xử lý dữ liệu, chính sách nội bộ và yêu cầu của chủ sở hữu. Xác nhận riêng việc:

- Được dùng dữ liệu cho mục đích portfolio hay không;
- Được chia sẻ bản ghi, mẫu nhỏ, số liệu tổng hợp hoặc biểu đồ ở mức nào;
- Có được nêu tên công ty, sản phẩm, đối tác, chiến dịch và khách hàng hay không;
- Có cần ẩn danh, tổng hợp, trì hoãn thời gian hoặc xin phê duyệt trước khi phát hành không;
- Có nghĩa vụ xóa bản sao cục bộ hoặc gỡ nội dung khi hết thời hạn không.

Nếu không tìm thấy căn cứ rõ ràng, xem dữ liệu là **chưa được phép công bố** cho đến khi người có thẩm quyền xác nhận. Không tự diễn giải sự im lặng thành đồng ý.

### 3.3. Dữ liệu do cá nhân tự thu thập

Khảo sát, phỏng vấn, log thử nghiệm hoặc dữ liệu do chính analyst thu thập vẫn có thể chứa dữ liệu cá nhân và quyền của người tham gia. Cần thông báo rõ mục đích, phạm vi, thời hạn lưu, cách sử dụng và việc có công bố hay không; chỉ thu thập những gì cần thiết; bảo vệ file gốc; và tuân thủ quy trình phê duyệt phù hợp. Không dùng danh sách liên hệ cá nhân hoặc dữ liệu thu thập cho mục đích khác với mục đích đã thông báo.

## 4. Phân loại dữ liệu trước khi chia sẻ

Phân loại theo mức độ nhạy cảm và tác động nếu dữ liệu bị lộ. Tên cột không đủ để phân loại: một trường khu vực có thể vô hại khi tổng hợp toàn quốc nhưng có thể nhận diện một cửa hàng hoặc cá nhân khi kết hợp với thời gian và sản phẩm hiếm.

| Nhóm | Ví dụ | Cách xử lý mặc định cho portfolio công khai |
|:--|:--|:--|
| Công khai, có giấy phép rõ | Dữ liệu thời tiết, thống kê dân số hoặc dữ liệu mở được cấp phép | Dùng trong phạm vi giấy phép, ghi nguồn và thực hiện nghĩa vụ kèm theo. |
| Nội bộ | KPI vận hành, dữ liệu thử nghiệm, cấu trúc bảng nội bộ | Không công bố nếu chưa được chủ sở hữu phê duyệt. |
| Bí mật kinh doanh | Biên lợi nhuận, giá hợp đồng, hiệu quả chiến dịch chưa công bố, dự báo doanh số | Không công bố; chỉ dùng ví dụ giả lập độc lập nếu cần. |
| Dữ liệu cá nhân | Tên, email, số điện thoại, địa chỉ, ID tài khoản, lịch sử giao dịch gắn với cá nhân | Không đưa vào portfolio công khai nếu chưa có căn cứ và phê duyệt phù hợp. |
| Dữ liệu nhạy cảm hoặc có rủi ro cao | Thông tin tài chính cá nhân, sức khỏe, vị trí chi tiết, thông tin xác thực hoặc dữ liệu có thể gây hại | Hạn chế tối đa; không dùng làm portfolio công khai. |
| Thông tin bảo mật hệ thống | Token, khóa API, URL nội bộ, hostname, sơ đồ hạ tầng, tên schema nhạy cảm | Loại bỏ và kiểm tra cả lịch sử phiên bản. |
| Dữ liệu phái sinh | Phân khúc, điểm dự báo, đặc trưng, embedding, biểu đồ và số liệu tổng hợp | Đánh giá lại; dữ liệu phái sinh vẫn có thể tiết lộ thông tin gốc. |

### 4.1. Nhận diện định danh trực tiếp và gián tiếp

**Định danh trực tiếp** có thể nhận diện một người ngay khi đứng riêng: tên, email, số điện thoại, số giấy tờ, mã tài khoản có thể tra cứu hoặc địa chỉ cụ thể.

**Định danh gián tiếp** có thể nhận diện khi kết hợp: ngày sinh, giới tính, khu vực nhỏ, nghề nghiệp, thời điểm giao dịch, loại sản phẩm hiếm, số tiền chính xác hoặc một chuỗi sự kiện đặc biệt.

Xóa tên chưa chắc làm dữ liệu vô danh. Ví dụ, một bản ghi có ngày mua chính xác, cửa hàng nhỏ, mặt hàng hiếm và giá trị giao dịch đặc biệt có thể được liên kết với thông tin bên ngoài để suy ra người mua.

### 4.2. Coi đầu ra phân tích là một phần của bề mặt rủi ro

Kiểm tra không chỉ file CSV đầu vào mà cả:

- Ảnh chụp dashboard, biểu đồ và bảng pivot;
- Notebook có output lưu sẵn;
- Log lỗi, traceback, cell output và metadata;
- SQL chứa tên bảng, tenant, customer ID hoặc điều kiện nghiệp vụ nhạy cảm;
- Model artifact, feature importance, prediction sample và vector embedding;
- File tạm, cache, bản export, commit cũ và lịch sử Git;
- Tên file, đường dẫn, comment, URL và thông tin trong slide.

Một notebook đã xóa cell đọc dữ liệu nhưng vẫn lưu output của cell trước đó có thể còn nguyên thông tin nhạy cảm. Hãy kiểm tra nội dung thực tế của artifact cuối.

## 5. Phân biệt ẩn danh, giả danh, che dữ liệu và dữ liệu giả lập

Các kỹ thuật này có mục tiêu và mức bảo vệ khác nhau. Không gọi tất cả là “ẩn danh”.

| Kỹ thuật | Cách làm | Rủi ro còn lại |
|:--|:--|:--|
| Xóa định danh trực tiếp | Bỏ tên, email, số điện thoại | Có thể nhận diện qua thuộc tính gián tiếp hoặc liên kết nguồn ngoài. |
| Che dữ liệu (masking) | Hiển thị một phần, ví dụ XXX-1234 | Giá trị còn lại hoặc bối cảnh có thể vẫn nhận diện; bản gốc có thể tồn tại ở nơi khác. |
| Giả danh (pseudonymization) | Thay định danh bằng mã khác, giữ bảng ánh xạ riêng | Vẫn có thể liên kết lại; thường vẫn phải coi là dữ liệu cá nhân hoặc dữ liệu hạn chế. |
| Tổng hợp (aggregation) | Nhóm bản ghi thành số lượng, tổng hoặc tỷ lệ | Nhóm nhỏ, giá trị cực trị và phép so sánh nhiều lần có thể tiết lộ cá nhân/tổ chức. |
| Ẩn danh (anonymization) | Biến đổi nhằm làm cho cá nhân không thể được nhận diện hợp lý trong bối cảnh sử dụng | Cần đánh giá khả năng tái nhận diện, nguồn bổ trợ và bối cảnh; không có một thao tác đơn giản bảo đảm tuyệt đối. |
| Dữ liệu giả lập (synthetic data) | Tạo bản ghi mới từ quy tắc hoặc mô hình sinh dữ liệu | Nếu sinh từ mô hình học trên dữ liệu thật, có thể ghi nhớ hoặc tiết lộ đặc điểm của bản ghi gốc. |

### 5.1. Giả danh không phải ẩn danh

Thay customer ID 839102 thành customer_001 chỉ thay nhãn. Nếu cùng mã xuất hiện ở nhiều file hoặc có bảng ánh xạ, người có quyền truy cập kết hợp vẫn có thể xác định khách hàng. Hash email cũng không mặc nhiên an toàn: không gian giá trị có thể đoán được, hash không khóa có thể bị dò, và cùng một hash cho phép liên kết qua nhiều nguồn.

### 5.2. Tổng hợp không tự động loại bỏ rủi ro

Một bảng có một dòng “khu vực A, tuần 12, sản phẩm hiếm, 1 đơn hàng” có thể tiết lộ giao dịch của một cá nhân hoặc đối tác. Cần xem xét kích thước nhóm, giá trị cực trị, số chiều phân nhóm và khả năng suy ra bằng phép trừ giữa các báo cáo.

Ngưỡng nhóm tối thiểu (ví dụ yêu cầu mỗi ô có ít nhất k bản ghi) có thể là một biện pháp giảm rủi ro, nhưng không phải chứng nhận ẩn danh. Kết quả còn phụ thuộc mức độ đa dạng của thuộc tính, dữ liệu phụ trợ và số lần truy vấn.

### 5.3. Dữ liệu giả lập phải được tạo theo cách có thể giải thích

Trong portfolio, cách dễ kiểm soát nhất là tạo dữ liệu từ đầu dựa trên quy tắc nghiệp vụ, dùng ID hư cấu và giá trị không sao chép từ hồ sơ thật. Nếu dùng mô hình sinh đã huấn luyện trên dữ liệu nội bộ, phải có đánh giá riêng về rò rỉ, khả năng ghi nhớ, membership inference và quyền sử dụng mô hình/đầu ra.

## 6. Quy trình quyết định: có được công bố không?

Áp dụng quy trình tuần tự sau cho từng dự án, kể cả khi chỉ định công bố một biểu đồ.

1. **Ghi nhận nguồn:** xác định người cung cấp, chủ sở hữu, giấy phép, hợp đồng, ngày và phiên bản.
2. **Chốt mục đích:** mô tả sản phẩm portfolio, audience, nơi phát hành, thời gian lưu và mục đích sử dụng.
3. **Xác minh quyền:** kiểm tra quyền truy cập, sử dụng, chia sẻ và quyền đối với dữ liệu phái sinh.
4. **Phân loại:** đánh dấu dữ liệu cá nhân, bí mật kinh doanh, dữ liệu nhạy cảm, bảo mật hệ thống và giới hạn của bên thứ ba.
5. **Chọn phương án:** dữ liệu công khai đúng giấy phép, dữ liệu được phê duyệt, dữ liệu tổng hợp đã qua review hoặc dữ liệu giả lập độc lập.
6. **Tạo artifact sạch:** chỉ giữ trường cần thiết; xóa output, metadata, thông tin nhận diện và bí mật kỹ thuật.
7. **Kiểm tra rò rỉ:** rà soát bản ghi, nhóm nhỏ, ngoại lệ, lịch sử Git, notebook và file đính kèm.
8. **Kiểm tra tính hữu dụng:** xác nhận dữ liệu đủ để tái tạo biểu đồ, phép tính và kết luận được trình bày.
9. **Xin phê duyệt cuối:** gửi đúng artifact và đúng kênh công bố cho người có thẩm quyền.
10. **Lưu bằng chứng:** giữ quyết định, phạm vi, người duyệt, phiên bản artifact và ngày phát hành theo quy trình tổ chức.

Nếu thiếu bằng chứng ở bước quyền sử dụng/công bố, dừng việc xuất bản dữ liệu đó. Có thể tiếp tục phát triển dự án trên dữ liệu giả lập độc lập để trình bày kỹ năng.

### 6.1. Ma trận quyết định nhanh

| Tình huống | Quyết định mặc định | Việc cần làm |
|:--|:--|:--|
| Dữ liệu mở, giấy phép cho phép tái sử dụng | Có điều kiện | Ghi nguồn, phiên bản và thực hiện mọi nghĩa vụ của giấy phép. |
| Dữ liệu công ty, chỉ có quyền truy cập nội bộ | Không công bố | Xin phê duyệt cụ thể hoặc thay bằng dữ liệu giả lập. |
| Dữ liệu khách hàng đã bỏ tên nhưng còn mã ổn định | Không công bố | Xem là giả danh; không chia sẻ nếu chưa có đánh giá và phê duyệt. |
| Dashboard chỉ có số tổng | Chưa kết luận | Đánh giá nhóm nhỏ, bí mật kinh doanh và khả năng suy luận. |
| Dữ liệu được sinh độc lập từ quy tắc hư cấu | Có thể dùng | Ghi nhãn synthetic, kiểm tra không trộn bản ghi thật và kiểm tra logic. |
| Dữ liệu sinh từ mô hình học trên dữ liệu nhạy cảm | Chưa kết luận | Yêu cầu review quyền, rủi ro ghi nhớ/tái nhận diện và biện pháp bảo vệ. |
| Ảnh chụp màn hình hệ thống nội bộ | Không công bố | Thay bằng dashboard tái tạo trên dữ liệu giả lập; xóa metadata và nhận diện hệ thống. |
| Không rõ ai có quyền phê duyệt | Không công bố | Tìm data owner hoặc bộ phận quản trị/pháp chế phù hợp. |

## 7. Thiết kế bộ dữ liệu giả lập có ích cho portfolio

Dữ liệu giả lập tốt cần phục vụ một câu hỏi phân tích cụ thể. Không nên tạo một bảng ngẫu nhiên lớn chỉ để portfolio trông giống dự án thực tế.

### 7.1. Bắt đầu từ câu hỏi và metric

Ví dụ câu hỏi: “Tỷ lệ chuyển đổi và hiệu quả chi tiêu paid media thay đổi như thế nào giữa các tuần?”

Trước khi sinh dữ liệu, xác định:

- Grain: một dòng là tuần × kênh;
- Dimension: tuần, kênh;
- Measure: sessions, orders, paid media spend, gross sales, refund;
- Metric: conversion rate, net sales, ROAS;
- Quy tắc: orders không vượt sessions; refund không vượt gross sales trong fixture; spend bằng 0 thì ROAS không xác định;
- Phạm vi: dữ liệu minh họa, không phải KPI thực tế của công ty nào.

Grain và metric rõ ràng giúp dữ liệu nhỏ vẫn có thể chứng minh kỹ năng thiết kế dữ liệu, tổng hợp và diễn giải.

### 7.2. Sinh từ quy tắc nghiệp vụ, không lấy mẫu trực tiếp từ dữ liệu nội bộ

Một quy trình an toàn hơn:

1. Viết schema và business rules độc lập;
2. Chọn khoảng giá trị hợp lý dựa trên hiểu biết công khai hoặc giả định hư cấu;
3. Tạo ID mới, không dùng ID thật đã băm hoặc đổi tên;
4. Sinh các bản ghi bằng generator có seed để tái lập;
5. Chủ động thêm trường hợp biên: tuần không có spend, refund bằng 0, nhóm có conversion thấp, số lượng nhỏ;
6. Kiểm tra các ràng buộc logic;
7. Ghi rõ dữ liệu được tạo hoàn toàn từ giả định nào.

Không dùng sample từ bảng thật rồi gọi kết quả là synthetic. Lấy mẫu, bootstrap, đổi tên, cộng nhiễu tùy tiện hoặc làm tròn không tự loại bỏ thông tin gốc.

### 7.3. Chọn mức độ giống dữ liệu thực

Không phải lúc nào cũng cần tái tạo mọi phân phối của dữ liệu nội bộ. Với portfolio, thường chỉ cần giữ:

- Quan hệ logic giữa các trường;
- Một vài quy luật kinh doanh cần minh họa;
- Mức độ biến thiên đủ để biểu đồ và phương pháp có ý nghĩa;
- Trường hợp biên để kiểm tra pipeline;
- Độ phức tạp phù hợp với câu hỏi.

Không cố tái tạo chính xác ngoại lệ hiếm, khách hàng lớn, giá trị giao dịch bất thường hoặc phân khúc rất nhỏ của dữ liệu nội bộ. Những chi tiết đó có thể là dấu vân tay của doanh nghiệp hoặc cá nhân.

## 8. Bộ dữ liệu marketing giả lập dùng trong ví dụ

Ví dụ dưới đây được tạo độc lập để minh họa cấu trúc phân tích. Các tuần, kênh và con số là giả định; không đại diện cho công ty, khách hàng hoặc chiến dịch có thật.

**Grain:** một dòng cho một tuần và một kênh.  
**Tiền tệ:** VND.  
**Paid media spend:** chỉ ghi chi phí paid media trong ví dụ; giá trị 0 ở organic/email không có nghĩa các kênh đó hoàn toàn không tốn chi phí vận hành.

| Week | Channel | Sessions | Orders | Paid media spend | Gross sales | Refund |
|:--|:--|--:|--:|--:|--:|--:|
| 2026-W01 | organic | 1.200 | 72 | 0 | 18.000.000 | 1.000.000 |
| 2026-W01 | paid | 900 | 63 | 4.500.000 | 15.750.000 | 1.250.000 |
| 2026-W01 | email | 400 | 36 | 0 | 9.000.000 | 300.000 |
| 2026-W02 | organic | 1.300 | 78 | 0 | 19.500.000 | 1.200.000 |
| 2026-W02 | paid | 1.000 | 65 | 5.000.000 | 16.250.000 | 1.300.000 |
| 2026-W02 | email | 450 | 40 | 0 | 10.000.000 | 400.000 |

### 8.1. Metric được tính từ fixture

- Conversion rate = orders / sessions;
- Net sales trong ví dụ = gross sales − refund;
- ROAS minh họa = gross sales / paid media spend, chỉ xác định khi paid media spend lớn hơn 0.

| Week | Channel | Conversion rate | Net sales | ROAS |
|:--|:--|--:|--:|--:|
| 2026-W01 | organic | 6,00% | 17.000.000 | Không áp dụng |
| 2026-W01 | paid | 7,00% | 14.500.000 | 3,50 |
| 2026-W01 | email | 9,00% | 8.700.000 | Không áp dụng |
| 2026-W02 | organic | 6,00% | 18.300.000 | Không áp dụng |
| 2026-W02 | paid | 6,50% | 14.950.000 | 3,25 |
| 2026-W02 | email | 8,89% | 9.600.000 | Không áp dụng |

ROAS trong bảng chỉ là gross sales chia paid media spend. Nó chưa trừ giá vốn, chi phí vận hành, phí nền tảng, voucher hoặc các khoản điều chỉnh khác; không diễn giải là lợi nhuận hay hiệu quả tăng thêm do quảng cáo.

Tương tự, net sales trong fixture chỉ là gross sales trừ refund settled được cung cấp trong bảng. Ví dụ không mô hình hóa thuế, chiết khấu, phí, chargeback, giao hàng hoặc chính sách ghi nhận kế toán; không dùng nó như doanh thu thuần chính thức.

### 8.2. Diễn giải đúng mức

Trong fixture, paid conversion rate giảm từ 7,00% xuống 6,50%, trong khi paid media spend tăng từ 4,5 triệu lên 5 triệu VND. ROAS giảm từ 3,50 xuống 3,25. Đây là mô tả hai tuần giả lập, không chứng minh nguyên nhân, không chứng minh thay đổi chiến dịch gây ra biến động và không đại diện cho benchmark ngành.

Với dữ liệu thật, cần kiểm tra attribution window, chất lượng traffic, thay đổi tracking, độ trễ chuyển đổi, mùa vụ, giá bán, khuyến mãi và mức trưởng thành của cohort trước khi đưa ra khuyến nghị.

## 9. Tạo và kiểm tra dữ liệu giả lập bằng Python

Đoạn mã sau tạo đúng sáu dòng fixture trong mục 8 từ các giá trị hư cấu được khai báo trực tiếp. Nó không đọc, lấy mẫu hoặc biến đổi bất kỳ bảng nội bộ nào.

```python
import pandas as pd

rows = [
    ("2026-W01", "organic", 1200, 72, 0,        18_000_000, 1_000_000),
    ("2026-W01", "paid",     900, 63, 4_500_000, 15_750_000, 1_250_000),
    ("2026-W01", "email",   400, 36, 0,         9_000_000,   300_000),
    ("2026-W02", "organic", 1300, 78, 0,        19_500_000, 1_200_000),
    ("2026-W02", "paid",    1000, 65, 5_000_000, 16_250_000, 1_300_000),
    ("2026-W02", "email",   450, 40, 0,        10_000_000,   400_000),
]

columns = [
    "week", "channel", "sessions", "orders",
    "paid_media_spend_vnd", "gross_sales_vnd", "refund_vnd"
]

df = pd.DataFrame(rows, columns=columns)
df["conversion_rate"] = df["orders"] / df["sessions"]
df["net_sales_vnd"] = df["gross_sales_vnd"] - df["refund_vnd"]
df["roas"] = (
    df["gross_sales_vnd"]
    / df["paid_media_spend_vnd"].where(
        df["paid_media_spend_vnd"].gt(0)
    )
)

assert df[["week", "channel"]].duplicated().sum() == 0
assert df["sessions"].gt(0).all()
assert df["orders"].between(0, df["sessions"]).all()
assert df["paid_media_spend_vnd"].ge(0).all()
assert df["gross_sales_vnd"].ge(0).all()
assert df["refund_vnd"].between(0, df["gross_sales_vnd"]).all()
assert df.loc[
    df["paid_media_spend_vnd"].eq(0), "roas"
].isna().all()

df.to_csv("portfolio_synthetic_marketing.csv", index=False)
```

Không thay giá trị ROAS chưa xác định bằng 0. Kênh không có paid media spend nằm ngoài mẫu số của metric này; gán 0 sẽ tạo ấn tượng sai rằng kênh có ROAS bằng 0.

### 9.1. Tái lập và ghi dấu nguồn gốc

Với dữ liệu được sinh bằng ngẫu nhiên, dùng seed cố định và lưu phiên bản generator. Với fixture cố định, lưu script tạo dữ liệu cùng file output. Có thể ghi metadata ngay trong README:

| Thuộc tính | Giá trị minh họa |
|:--|:--|
| Dataset name | portfolio_synthetic_marketing |
| Source type | Synthetic, generated from scratch |
| Generator | scripts/generate_synthetic_marketing.py |
| Generator version | 1.0.0 |
| Seed | Không áp dụng cho fixture cố định |
| Real records used | Không |
| Currency | VND, illustrative |
| Time range | 2026-W01 đến 2026-W02 |
| Intended use | Demonstration and learning only |
| Known limitations | Chỉ sáu dòng; không đại diện dữ liệu thị trường hoặc kết quả thật |

Nếu generator được cập nhật, ghi phiên bản mới để người xem có thể tái tạo kết quả. Không gắn nhãn synthetic cho file nếu một phần dòng hoặc trường vẫn lấy từ nguồn thật mà không được phép.

## 10. Kiểm tra rủi ro tiết lộ và tính hữu dụng

Hai nhóm kiểm tra phải được thực hiện riêng. Một bộ dữ liệu có thể hữu ích nhưng không an toàn; hoặc an toàn nhưng không còn giữ được logic cần thiết cho bài phân tích.

### 10.1. Kiểm tra rủi ro tiết lộ

Với dữ liệu tạo từ đầu, xác minh:

- Không có tên, email, số điện thoại, địa chỉ, account ID hoặc mã thật;
- Không có bản ghi sao chép từ dữ liệu nội bộ;
- Không có tên khách hàng, sản phẩm, đối tác, cửa hàng hoặc chiến dịch chưa công bố;
- Không có giá trị hiếm hoặc tổ hợp thuộc tính được cố tình sao chép từ một trường hợp thật;
- Không có URL, hostname, schema, đường dẫn, token, khóa API hoặc thông tin xác thực;
- Không có output cũ, metadata ẩn, comment hoặc lịch sử commit chứa dữ liệu hạn chế.

Nếu dùng synthetic generator được huấn luyện trên dữ liệu thật, cần thêm đánh giá chuyên sâu: kiểm tra bản ghi gần trùng, khả năng tái tạo outlier, membership inference, attribute inference và nguy cơ liên kết với dữ liệu ngoài. Không thể chỉ nhìn vài dòng mẫu rồi tuyên bố không có rò rỉ.

### 10.2. Kiểm tra tính hữu dụng

Kiểm tra các ràng buộc nghiệp vụ:

- Orders không âm và không vượt sessions;
- Refund không âm và không vượt gross sales trong phạm vi fixture;
- Chi phí không âm;
- Mẫu số bằng 0 dẫn đến metric không xác định, không tự gán 0;
- Tổng theo kênh/tuần khớp với bảng đầu vào;
- Quy tắc grain không tạo dòng trùng;
- Các trường thời gian và đơn vị nhất quán.

Nếu dữ liệu sinh từ mô hình thống kê, có thể so sánh phân phối, tương quan, tỷ lệ thiếu và quan hệ giữa biến. Chỉ so sánh với thống kê tổng hợp đã được phép sử dụng; không kéo dữ liệu gốc vào báo cáo công khai để chứng minh mức giống nhau.

### 10.3. Không hy sinh an toàn để tối đa hóa độ giống

Mục tiêu portfolio là chứng minh khả năng đặt câu hỏi, làm sạch, phân tích, kiểm định, trực quan hóa và diễn giải. Nó không đòi hỏi synthetic data phải tái tạo chính xác mọi phân phối của công ty. Nếu một thuộc tính hiếm hoặc outlier có nguy cơ tiết lộ, hãy thay bằng quy tắc giả định khác và công khai rằng dữ liệu là minh họa.

## 11. Chuẩn bị repository và artifact trước khi công bố

### 11.1. Chỉ đưa file cần thiết vào repository

Một cấu trúc gọn có thể là:

```text
portfolio-project/
├── README.md
├── data/
│   └── portfolio_synthetic_marketing.csv
├── notebooks/
│   └── marketing_analysis.ipynb
├── scripts/
│   └── generate_synthetic_marketing.py
├── sql/
│   └── metric_definitions.sql
└── outputs/
    └── weekly_channel_summary.png
```

Đây là ví dụ cấu trúc. Chỉ thêm dữ liệu, notebook, SQL và ảnh đã qua kiểm tra quyền công bố. Không đưa vào repository:

- Raw exports hoặc bản sao database nội bộ;
- File .env, credential, token, private key, cookie hoặc session;
- Log, cache, file tạm và notebook output chưa được rà soát;
- Ảnh chụp dashboard nội bộ chưa được phê duyệt;
- Tài liệu hợp đồng, NDA, ticket hoặc email nội bộ;
- Dữ liệu công khai nhưng giấy phép không cho phép tái phân phối.

### 11.2. Kiểm tra notebook và lịch sử Git

Trước khi public:

1. Restart kernel và chạy notebook từ đầu bằng dữ liệu portfolio đã duyệt;
2. Xóa output cũ trước khi lưu nếu chưa được kiểm tra;
3. Tìm định danh, đường dẫn nội bộ, URL, tên bảng và chuỗi bí mật;
4. Kiểm tra file ẩn và file lớn;
5. Quét secrets bằng công cụ phù hợp;
6. Xem diff và các commit trước đó;
7. Nếu dữ liệu nhạy cảm từng được commit, xóa file ở commit mới không đủ; cần xử lý lịch sử Git và phối hợp quy trình bảo mật để thu hồi/đổi bí mật nếu có.

Không dán dữ liệu nội bộ vào công cụ quét trực tuyến hoặc dịch vụ bên thứ ba nếu chưa được phép. Chọn công cụ và môi trường kiểm tra phù hợp với chính sách dữ liệu.

### 11.3. Kiểm tra ảnh chụp và báo cáo

- Crop bỏ thanh điều hướng, tài khoản, tên workspace và URL nội bộ;
- Không để tooltip hoặc drill-down hiện một nhóm có quá ít bản ghi;
- Không để bộ lọc, chú giải hoặc tiêu đề tiết lộ khách hàng/đối tác;
- Kiểm tra file ảnh ở độ phân giải gốc và metadata;
- Đảm bảo số liệu trong ảnh được tái tạo từ bộ dữ liệu được phép công bố;
- Ghi nhãn rõ dữ liệu giả lập nếu biểu đồ sử dụng synthetic data.

## 12. Viết mô tả portfolio trung thực và có thể kiểm chứng

Một portfolio tốt giúp người xem hiểu câu hỏi, phương pháp, kết quả và giới hạn. Không cần phóng đại dữ liệu hoặc biến ví dụ giả lập thành thành tích kinh doanh.

### 12.1. Mẫu mô tả nguồn dữ liệu

```markdown
## Data and permissions

- Dataset: portfolio_synthetic_marketing.csv
- Data type: Synthetic data generated from scratch.
- Real customer or company records: Not used.
- Currency and period: Illustrative VND values, 2026-W01 to 2026-W02.
- Intended use: Demonstration of metric design and channel analysis.
- Limitations: The sample is intentionally small and does not represent
  actual company performance or an industry benchmark.
```

Nếu dùng dữ liệu mở, thay nội dung tương ứng bằng tên nguồn, URL, phiên bản, ngày truy cập, giấy phép và cách ghi công theo yêu cầu. Không ghi “public data” nếu chưa xác định giấy phép.

### 12.2. Mẫu mô tả phương pháp

```markdown
## Method

1. Defined the grain as week by channel.
2. Validated session, order, spend, sales and refund constraints.
3. Calculated conversion rate, net sales and paid-media ROAS.
4. Compared descriptive results across the two illustrative weeks.
5. Documented denominator, missing-value and interpretation limits.
```

### 12.3. Không đưa ra tuyên bố vượt quá bằng chứng

Tránh các cách viết như:

- “Chiến dịch đã làm doanh thu tăng 20%” khi chỉ có so sánh trước/sau không có thiết kế nhân quả;
- “Tối ưu ngân sách giúp tiết kiệm X triệu” khi số liệu chỉ là fixture giả lập;
- “Mô hình dự đoán chính xác 95%” khi không có holdout, baseline, metric và quy trình kiểm tra;
- “Đã phân tích dữ liệu khách hàng của công ty” nếu quyền công bố không cho phép tiết lộ nguồn hoặc nếu thực tế đã thay bằng dữ liệu giả lập.

Nên ghi: “Dữ liệu minh họa cho thấy…”, “Trong fixture giả lập…”, “Kết quả mô tả không chứng minh quan hệ nhân quả…” và nêu rõ giả định.

## 13. Tình huống thực hành: chuyển dự án nội bộ thành portfolio an toàn

### 13.1. Bối cảnh

Một Data Analyst đã xây dashboard retention cho sản phẩm nội bộ. Notebook gốc sử dụng dữ liệu user-level, có ngày đăng ký, lần hoạt động gần nhất, gói dịch vụ, khu vực, doanh thu và mã tài khoản. Dashboard cho thấy một phân khúc nhỏ có doanh thu rất cao. Analyst muốn đưa dự án lên GitHub công khai để ứng tuyển.

Nhóm dự án xác nhận analyst có quyền truy cập để làm việc. Tuy nhiên, chưa có phê duyệt công bố; hợp đồng với một đối tác giới hạn chia sẻ dữ liệu; mã tài khoản vẫn liên kết được với hệ thống; biểu đồ có một ô chỉ gồm hai tài khoản.

### 13.2. Nhiệm vụ

1. Phân biệt quyền truy cập và quyền công bố trong trường hợp này.
2. Xác định những trường và đầu ra có rủi ro.
3. Quyết định có thể public notebook hoặc dashboard hiện tại không.
4. Đề xuất cách giữ lại kỹ năng phân tích nhưng không dùng bản ghi nội bộ.
5. Viết phần mô tả nguồn dữ liệu và giới hạn cho portfolio mới.

### 13.3. Đáp án gợi ý

**Quyền:** quyền truy cập để làm việc không chứng minh quyền public. Cần data owner và các bộ phận phù hợp xác nhận hợp đồng, quyền của đối tác, dữ liệu cá nhân, đầu ra và audience. Khi chưa có phê duyệt, không công bố notebook, dashboard hoặc số liệu trích từ nguồn nội bộ.

**Rủi ro:** account ID là định danh giả danh nếu có thể liên kết; ngày hoạt động, gói dịch vụ, khu vực và doanh thu có thể là quasi-identifiers; phân khúc chỉ có hai tài khoản có rủi ro suy luận; doanh thu cao có thể tiết lộ khách hàng lớn hoặc bí mật kinh doanh. Notebook output, metadata, SQL và lịch sử Git cũng cần rà soát.

**Phương án:** tạo fixture retention mới từ đầu với user ID hư cấu, cohort theo tuần, event giả lập và quy tắc churn do analyst tự đặt. Có thể giữ lại cách tính retention, cấu trúc notebook, truy vấn minh họa và cách thiết kế dashboard, nhưng phải tính lại toàn bộ kết quả trên fixture. Không chép các giá trị thật hoặc cố tái tạo chính xác phân khúc hiếm.

**Mô tả portfolio:** ghi rõ dữ liệu giả lập, grain, quy tắc tạo, metric và giới hạn; không nêu tên công ty, đối tác hoặc kết quả thực tế. Nếu muốn nhắc dự án bắt nguồn từ công việc, chỉ mô tả kỹ năng ở mức khái quát và theo phạm vi được tổ chức cho phép.

### 13.4. Bài tập mở rộng

Giả sử bộ dữ liệu tổng hợp theo tháng chỉ có số người dùng hoạt động và tỷ lệ retention. Chủ dự án đề nghị công bố vì không có tên hoặc ID cá nhân. Hãy lập danh sách kiểm tra:

- Các nhóm có đủ lớn không?
- Có phân khúc, địa bàn hoặc tháng nào quá hiếm không?
- Có thể trừ hai bảng tổng hợp để suy ra nhóm nhỏ không?
- Chỉ số có phải bí mật kinh doanh hoặc thuộc hợp đồng đối tác không?
- Ai có thẩm quyền duyệt và artifact cụ thể nào được duyệt?

Không kết luận “đã ẩn danh” chỉ vì bảng không chứa cột định danh trực tiếp.

## 14. Checklist và mẫu hồ sơ phê duyệt

### 14.1. Checklist trước khi đưa dự án vào portfolio

**Nguồn và quyền**

- [ ] Đã ghi nguồn, chủ sở hữu, phiên bản và ngày lấy dữ liệu.
- [ ] Đã đọc giấy phép, hợp đồng, NDA hoặc điều khoản áp dụng.
- [ ] Đã phân biệt quyền truy cập, quyền sử dụng và quyền công bố.
- [ ] Đã xác nhận mục đích, audience, kênh phát hành và thời hạn lưu.
- [ ] Đã có phê duyệt cụ thể nếu dùng dữ liệu hoặc đầu ra nội bộ.

**Riêng tư và bảo mật**

- [ ] Đã phân loại định danh trực tiếp, gián tiếp và dữ liệu nhạy cảm.
- [ ] Đã đánh giá rủi ro tái nhận diện và nhóm nhỏ.
- [ ] Đã kiểm tra bí mật kinh doanh, quyền đối tác và dữ liệu phái sinh.
- [ ] Đã xóa credential, URL nội bộ, metadata và thông tin hệ thống.
- [ ] Đã rà soát notebook output, ảnh, log, file tạm và lịch sử Git.

**Dữ liệu giả lập**

- [ ] Dữ liệu được sinh độc lập từ quy tắc hoặc fixture hư cấu.
- [ ] Không lấy mẫu, đổi tên hoặc chỉ làm nhiễu bản ghi nội bộ rồi gọi là synthetic.
- [ ] ID và giá trị ví dụ không sao chép trường hợp thật.
- [ ] Có generator/version/seed hoặc mô tả quy trình tạo.
- [ ] Có kiểm tra logic, missing, grain, phân phối cần thiết và rủi ro tiết lộ.
- [ ] Biểu đồ và kết luận được tính lại hoàn toàn trên dữ liệu được phép.

**Công bố và diễn giải**

- [ ] README nêu rõ loại dữ liệu, nguồn, giấy phép và giới hạn.
- [ ] Các con số synthetic được ghi nhãn là minh họa.
- [ ] Không có tuyên bố nhân quả hoặc kết quả kinh doanh vượt bằng chứng.
- [ ] Artifact cuối đã được đúng chủ sở hữu/bộ phận phê duyệt.
- [ ] Có quy trình cập nhật hoặc gỡ nội dung khi quyền thay đổi.

### 14.2. Mẫu hồ sơ xin phê duyệt

```markdown
# Portfolio data publication request

**Project:** [Project name]  
**Owner:** [Name / team]  
**Requested publication date:** [Date]  
**Destination:** [Public repository / website / interview deck]

## Data source
- Source and owner:
- Dataset/table/version:
- Date range:
- License, contract or policy:
- Data classification:

## Proposed artifact
- Files, charts, screenshots and code:
- Fields or aggregates included:
- Intended audience:
- Retention and reuse:

## Risk review
- Direct and indirect identifiers:
- Confidential or partner information:
- Re-identification / small-group risk:
- Secrets, metadata and repository history:

## Mitigation
- Aggregation, removal or synthetic replacement:
- Validation performed:
- Known limitations:

## Decision
- [ ] Approved as submitted
- [ ] Approved with conditions
- [ ] More information required
- [ ] Not approved

**Approver / role:**  
**Conditions and scope:**  
**Approval date / version:**
```

Mẫu này giúp chuẩn hóa yêu cầu; nó không thay thế biểu mẫu, quy trình hoặc phê duyệt chính thức của tổ chức.

### 14.3. Tiêu chí hoàn thành

Một dự án portfolio đạt yêu cầu khi người xem có thể hiểu câu hỏi kinh doanh, nguồn và quyền dữ liệu, grain, metric, phương pháp, kết quả, giới hạn và cách tái tạo. Người duyệt có thể xác định chính xác artifact nào được phép phát hành. Nếu dữ liệu thật không được phép công bố, bản portfolio vẫn phải tự chứa và chạy được trên dữ liệu giả lập hoặc dữ liệu công khai có giấy phép phù hợp.

**Kết luận:** quyền công bố phải được xác minh riêng với quyền truy cập và quyền sử dụng. Khi chưa có căn cứ rõ ràng, không phát hành dữ liệu nội bộ hoặc đầu ra có thể tiết lộ thông tin. Hãy tạo dữ liệu giả lập độc lập, kiểm tra cả tính hữu dụng lẫn rủi ro, ghi nhãn trung thực và lưu bằng chứng phê duyệt cho đúng artifact sẽ công bố. Một portfolio đáng tin thể hiện được năng lực phân tích và cả khả năng xử lý dữ liệu có trách nhiệm.
