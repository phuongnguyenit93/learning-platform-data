# Nghiên cứu nhu cầu theo danh mục, sản phẩm, thuộc tính và tình huống sử dụng

Trong thương mại điện tử, nhu cầu tìm kiếm không chỉ thể hiện qua tên sản phẩm. Người mua có thể bắt đầu bằng một danh mục rộng như “máy lọc nước”, thu hẹp theo thuộc tính như “máy lọc nước RO 10 lõi”, tìm một model cụ thể, hoặc mô tả tình huống như “máy lọc nước cho gia đình có trẻ nhỏ”. Nếu website chỉ tổ chức SEO quanh danh sách từ khóa hoặc tên sản phẩm, nhiều nhu cầu quan trọng sẽ không có trang đích phù hợp.

Nghiên cứu nhu cầu theo danh mục, sản phẩm, thuộc tính và tình huống sử dụng giúp doanh nghiệp hiểu người mua đang tìm gì, ở giai đoạn nào và cần loại trang nào để giải quyết nhu cầu đó. Kết quả nghiên cứu được dùng để xây taxonomy, danh mục, trang sản phẩm, trang bộ lọc có giá trị, trang giải pháp theo tình huống và nội dung tư vấn. Mục tiêu là ánh xạ đúng nhu cầu vào đúng URL, tránh tạo hàng loạt trang gần giống nhau hoặc để nhiều trang cạnh tranh cùng một ý định tìm kiếm.

Bài học này trình bày cách thu thập dữ liệu, phân lớp truy vấn, gom cụm theo ý định, xác định thuộc tính có nhu cầu thực, thiết kế kiến trúc trang đích, quản lý faceted navigation và ưu tiên cơ hội SEO cho website thương mại điện tử.

## 1. Hiểu bốn lớp nhu cầu tìm kiếm trong thương mại điện tử

Một truy vấn có thể thể hiện nhu cầu ở nhiều mức độ. Bốn lớp dưới đây là khung phân tích hữu ích; chúng có thể giao nhau và không phải lúc nào cũng tạo thành bốn loại URL riêng.

| Lớp nhu cầu | Người mua đang tìm gì? | Ví dụ | Trang đích thường phù hợp |
|---|---|---|---|
| Danh mục (category) | Một nhóm sản phẩm giải quyết nhu cầu rộng | máy lọc nước, máy hút bụi, giày chạy bộ | Trang danh mục hoặc danh mục con |
| Sản phẩm (product) | Một sản phẩm, thương hiệu hoặc model cụ thể | máy lọc nước AquaHome A100, iPhone 17 Pro 256GB | Trang sản phẩm hoặc trang model/biến thể |
| Thuộc tính (attribute) | Sản phẩm có đặc điểm, thông số hoặc điều kiện cụ thể | máy lọc nước RO 10 lõi, giày chạy bộ chống nước | Danh mục được lọc hoặc landing page thuộc tính có giá trị |
| Tình huống sử dụng (use case) | Giải pháp cho một người dùng, hoàn cảnh hoặc vấn đề | máy lọc nước cho gia đình 5 người, laptop cho sinh viên thiết kế | Trang giải pháp, landing page theo nhu cầu hoặc guide có liên kết thương mại |

### 1.1. Nhu cầu danh mục

Truy vấn danh mục thường mô tả nhóm sản phẩm, chưa xác định một model cụ thể. Người tìm kiếm có thể đang khám phá lựa chọn và cần so sánh nhiều sản phẩm.

Ví dụ:

- máy lọc nước
- máy hút bụi không dây
- ghế công thái học
- balo laptop
- sữa rửa mặt

Trang danh mục nên giúp người dùng hiểu phạm vi sản phẩm, lọc theo tiêu chí quan trọng, so sánh lựa chọn và đi đến trang sản phẩm. Nếu danh mục quá rộng, có thể cần chia thành danh mục con theo loại hoặc nhu cầu có ý nghĩa.

### 1.2. Nhu cầu sản phẩm

Truy vấn sản phẩm thường có mức độ cụ thể cao hơn. Người mua có thể tìm theo:

- Thương hiệu: “máy lọc nước AquaHome”.
- Model: “AquaHome A100”.
- Mã sản phẩm/SKU: “A100-RO”.
- Phiên bản hoặc dung lượng: “điện thoại X 256GB”.
- Sản phẩm kèm từ chỉ hành động: “mua”, “giá”, “bảo hành”, “đánh giá”.

Trang sản phẩm cần trả lời các câu hỏi quyết định mua như thông số, giá, tình trạng hàng, biến thể, chính sách giao hàng, bảo hành và khả năng tương thích. Nếu có nhiều biến thể, cần quyết định biến thể nào là URL độc lập, biến thể nào chỉ là lựa chọn trong cùng trang.

### 1.3. Nhu cầu thuộc tính

Thuộc tính là đặc điểm giúp người mua thu hẹp lựa chọn. Có thể chia thành:

- **Thông số kỹ thuật:** công suất, dung tích, kích thước, số lõi, tốc độ, bộ nhớ.
- **Công nghệ hoặc cấu tạo:** RO, Nano, inverter, không dây, OLED.
- **Thương hiệu/dòng sản phẩm:** AquaHome, dòng A, dòng Pro.
- **Giá và điều kiện thương mại:** dưới 5 triệu, trả góp, miễn phí vận chuyển.
- **Đặc điểm vật lý:** màu sắc, chất liệu, kích cỡ, trọng lượng.
- **Tính năng:** chống nước, lọc bụi mịn, kết nối Bluetooth.
- **Tương thích:** dùng cho model nào, hệ điều hành nào hoặc phụ kiện nào.

Không phải mọi thuộc tính đều có nhu cầu tìm kiếm đủ lớn để tạo trang riêng. Một số chỉ hữu ích như bộ lọc trong giao diện; một số có thể hình thành landing page nếu người dùng thực sự tìm và trang có nội dung/giá trị riêng.

### 1.4. Nhu cầu theo tình huống sử dụng

Use case mô tả bối cảnh, mục đích, người dùng hoặc vấn đề cần giải quyết. Ví dụ:

- máy lọc nước cho gia đình 5 người
- laptop cho sinh viên kiến trúc
- ghế làm việc cho người đau lưng
- máy hút bụi cho nhà có thú cưng
- giày chạy bộ cho người mới bắt đầu
- máy lọc nước cho nguồn nước giếng

Trang use case cần giải thích tiêu chí lựa chọn và đưa ra các sản phẩm phù hợp. Nếu chỉ thay cụm từ trong tiêu đề rồi hiển thị cùng một lưới sản phẩm, các trang có thể mỏng, trùng lặp và không đáp ứng được nhu cầu khác biệt.

## 2. Vì sao cần nghiên cứu nhu cầu trước khi xây kiến trúc?

### 2.1. Tránh tổ chức website theo cấu trúc nội bộ của doanh nghiệp

Danh mục trong ERP, kho hàng hoặc sơ đồ phòng ban có thể không trùng với cách khách hàng tìm kiếm. Một công ty có thể phân loại theo nhà cung cấp hoặc mã ngành, trong khi người mua tìm theo công dụng, công nghệ, đối tượng sử dụng hoặc vấn đề.

Nghiên cứu nhu cầu giúp thiết kế cấu trúc gần với ngôn ngữ và cách ra quyết định của khách hàng, đồng thời vẫn giữ được quan hệ với dữ liệu sản phẩm nội bộ.

### 2.2. Phát hiện khoảng trống landing page

Website có thể có đủ sản phẩm nhưng thiếu trang đích cho các nhu cầu phổ biến. Ví dụ, cửa hàng có nhiều máy lọc nước cho gia đình nhưng chưa có trang giúp người mua chọn theo số thành viên, nguồn nước hoặc công nghệ lọc.

Khoảng trống có thể được xử lý bằng:

- Tạo danh mục con nếu nhu cầu là một nhóm sản phẩm ổn định.
- Tạo trang thuộc tính nếu người dùng tìm một tập sản phẩm có tiêu chí rõ.
- Tạo trang use case nếu cần giải thích bối cảnh và tiêu chí lựa chọn.
- Cải thiện trang sản phẩm nếu nhu cầu đã cụ thể đến model.
- Bổ sung bài tư vấn và liên kết đến danh mục/sản phẩm nếu truy vấn thiên về tìm hiểu.

### 2.3. Giảm cannibalization và trang trùng lặp

Nếu website tạo một URL cho mọi cách diễn đạt gần giống nhau, nhiều trang có thể nhắm đến cùng một ý định. Ví dụ “máy lọc nước gia đình”, “máy lọc nước cho nhà ở” và “máy lọc nước dùng trong gia đình” có thể cùng cần một landing page nếu SERP và nhu cầu thực tế tương tự.

Nghiên cứu theo ý định giúp xác định khi nào nên gộp truy vấn vào một trang, khi nào cần một trang riêng và khi nào chỉ cần bộ lọc giao diện.

### 2.4. Kết nối SEO với doanh thu và vận hành

Không phải truy vấn có volume lớn nhất luôn là cơ hội tốt nhất. Một truy vấn model cụ thể có thể có lượng tìm kiếm thấp hơn danh mục rộng nhưng người tìm kiếm đang gần quyết định mua. Cần xem đồng thời nhu cầu, giá trị đơn hàng, biên lợi nhuận, tồn kho, khả năng cạnh tranh và năng lực nội dung.

## 3. Thu thập dữ liệu nhu cầu từ nhiều nguồn

Không nên dựa vào một công cụ từ khóa duy nhất. Mỗi nguồn cho biết một phần hành vi và cần được đối chiếu.

### 3.1. Dữ liệu truy vấn từ Google Search Console

Search Console cho biết các truy vấn đã tạo impression/click cho website, cùng trang đích và các chỉ số hiệu suất tìm kiếm.

Có thể dùng để:

- Tìm truy vấn đang tạo impression nhưng trang đích chưa phù hợp.
- Phát hiện cách gọi sản phẩm hoặc thuộc tính mà khách hàng thực sự dùng.
- Xác định trang danh mục và sản phẩm có truy vấn chồng lấn.
- Tìm truy vấn có CTR thấp để xem lại tiêu đề, snippet và mức độ khớp ý định.
- Theo dõi thay đổi truy vấn theo mùa hoặc sau khi tạo landing page.

Giới hạn: Search Console phản ánh dữ liệu của website trong phạm vi báo cáo, không phải toàn bộ nhu cầu thị trường. Một số truy vấn có thể bị ẩn hoặc dữ liệu bị giới hạn; không nên xem danh sách này là kho từ khóa đầy đủ.

### 3.2. Công cụ nghiên cứu từ khóa

Công cụ keyword research có thể cung cấp gợi ý truy vấn, ước lượng volume, xu hướng hoặc mức cạnh tranh. Dùng chúng để mở rộng danh sách và so sánh tương đối, nhưng cần hiểu:

- Volume thường là ước lượng, có thể gộp biến thể gần nhau.
- Dữ liệu khác nhau giữa công cụ và thị trường.
- Volume không nói đầy đủ về ý định, khả năng chuyển đổi hoặc giá trị kinh doanh.
- Một truy vấn mới hoặc rất cụ thể có thể chưa có số liệu ổn định.

Không nên loại bỏ một nhu cầu chỉ vì công cụ báo volume thấp hoặc bằng 0. Hãy đối chiếu với dữ liệu nội bộ và SERP.

### 3.3. Google Trends và yếu tố mùa vụ

Google Trends giúp quan sát mức quan tâm tương đối theo thời gian, khu vực và nhóm truy vấn. Có thể dùng để nhận diện:

- Nhu cầu tăng theo mùa.
- Sản phẩm gắn với thời tiết hoặc dịp lễ.
- Khác biệt quan tâm giữa khu vực.
- Tên gọi hoặc xu hướng mới nổi.

Trends không phải số volume tuyệt đối. Hãy dùng để nhận diện xu hướng và đối chiếu với dữ liệu bán hàng, tồn kho, Search Console và kế hoạch kinh doanh.

### 3.4. Tìm kiếm nội bộ trên website

Internal site search cho biết người dùng đã vào website nhưng chưa tìm thấy sản phẩm hoặc cần một tiêu chí cụ thể. Đây là nguồn rất hữu ích để tìm thuộc tính và use case.

Ví dụ truy vấn nội bộ:

- “máy cho nước giếng”
- “lọc được asen”
- “lõi thay thế A100”
- “máy dưới 10 triệu”
- “máy nhỏ cho căn hộ”

Phân tích:

- Truy vấn nào thường xuyên xuất hiện?
- Có bao nhiêu lượt tìm kiếm không có kết quả?
- Người dùng có sửa truy vấn nhiều lần không?
- Truy vấn nào dẫn đến click sản phẩm hoặc mua hàng?
- Bộ lọc nào được dùng nhiều nhưng không có landing page tương ứng?

Không đưa nguyên văn dữ liệu cá nhân hoặc thông tin nhạy cảm vào kho nghiên cứu. Nên chuẩn hóa và tổng hợp truy vấn theo nhóm nhu cầu.

### 3.5. Dữ liệu thương mại và vận hành

Đối chiếu nhu cầu tìm kiếm với:

- Dữ liệu bán hàng theo danh mục, thương hiệu, model và thuộc tính.
- Tỷ lệ chuyển đổi, giá trị đơn hàng và biên lợi nhuận.
- Tồn kho và khả năng cung ứng.
- Sản phẩm mới, sản phẩm sắp ngừng bán.
- Trả hàng, đổi hàng và lý do không mua.
- Câu hỏi thường gặp trước và sau bán.

Một thuộc tính có thể có nhu cầu tìm kiếm nhưng doanh nghiệp không có đủ sản phẩm phù hợp. Ngược lại, doanh nghiệp có thể có nhóm hàng lợi thế nhưng chưa có trang đích đáp ứng cách khách hàng tìm kiếm.

### 3.6. Dữ liệu từ chăm sóc khách hàng và đội bán hàng

Nhân viên tư vấn thường nghe những câu hỏi tự nhiên mà người mua không nhất thiết gõ nguyên văn vào Google:

- “Nhà tôi có 5 người thì chọn công suất nào?”
- “Nguồn nước giếng khoan có dùng được máy này không?”
- “Lõi này có thay được model cũ không?”
- “Máy có lắp vừa tủ bếp không?”
- “Bao lâu phải thay lõi?”

Những câu hỏi này có thể trở thành use case, thuộc tính, FAQ trên trang sản phẩm hoặc nội dung tư vấn. Cần xác minh tính phổ biến và tính chính xác chuyên môn trước khi đưa thành landing page.

### 3.7. SERP và đối thủ

Tìm trực tiếp truy vấn trên công cụ tìm kiếm để quan sát:

- Loại trang đang xuất hiện: category, product, guide, comparison hay video.
- Các kết quả có cùng một loại ý định hay không.
- Các bộ lọc hoặc thuộc tính xuất hiện trong nội dung trang.
- PAA, related searches và cách diễn đạt liên quan.
- Kết quả mua sắm, hình ảnh, video hoặc local nếu có.
- Đối thủ đang tổ chức danh mục và nội dung như thế nào.

Không sao chép taxonomy của đối thủ một cách máy móc. SERP là bằng chứng về cách nhu cầu được đáp ứng trong thị trường, còn kiến trúc của website phải phù hợp với sản phẩm, dữ liệu và lợi thế riêng.

### 3.8. Bảng tổng hợp nguồn dữ liệu

| Nguồn | Cho biết | Điểm cần thận trọng |
|---|---|---|
| Search Console | Truy vấn và trang đã có hiệu suất | Không đại diện toàn thị trường |
| Keyword tools | Gợi ý, volume ước lượng, cạnh tranh | Số liệu không tuyệt đối và có thể gộp biến thể |
| Google Trends | Xu hướng và mùa vụ tương đối | Không phải volume tuyệt đối |
| Internal search | Nhu cầu ngay trong website | Chỉ phản ánh người đã truy cập website |
| Analytics/CRM | Hành vi, chuyển đổi và giá trị | Cần phân tích đúng attribution và quyền riêng tư |
| Sales/support | Ngôn ngữ và câu hỏi thực tế | Có thể thiên lệch theo nhân viên/kênh |
| SERP | Ý định và loại trang đang được ưu tiên | Thay đổi theo thị trường, thời gian và truy vấn |
| Inventory/catalog | Khả năng cung ứng và thuộc tính sản phẩm | Không tự chứng minh có nhu cầu tìm kiếm |

## 4. Xây bộ phân loại nhu cầu và thuộc tính

Sau khi thu thập dữ liệu, cần chuẩn hóa để không có nhiều tên gọi khác nhau cho cùng một ý nghĩa.

### 4.1. Tạo danh mục thuộc tính theo ngành hàng

Với ngành hàng máy lọc nước, có thể có các nhóm thuộc tính:

| Nhóm thuộc tính | Ví dụ giá trị |
|---|---|
| Công nghệ lọc | RO, Nano, UF |
| Số lõi | 5 lõi, 7 lõi, 10 lõi |
| Công suất | 10 lít/giờ, 15 lít/giờ |
| Nguồn nước | Nước máy, nước giếng khoan |
| Kiểu lắp đặt | Để bàn, tủ đứng, âm tủ |
| Đối tượng/quy mô | Gia đình 2 người, gia đình 5 người, văn phòng |
| Giá | Dưới 5 triệu, 5–10 triệu, trên 10 triệu |
| Tính năng | Nóng lạnh, cảnh báo thay lõi, tiết kiệm điện |
| Bảo trì | Chi phí lõi, chu kỳ thay lõi, khả năng tự thay |

Danh sách này là mô hình ban đầu. Cần xác minh thuộc tính nào thực sự có trong catalog và thuộc tính nào khách hàng quan tâm.

### 4.2. Chuẩn hóa từ đồng nghĩa và biến thể ngôn ngữ

Người dùng có thể gọi cùng một sản phẩm theo nhiều cách. Ví dụ:

- “máy lọc nước RO” và “máy lọc nước thẩm thấu ngược”.
- “máy âm tủ” và “máy lắp dưới chậu”.
- “lõi lọc thay thế” và “lõi thay cho model A100”.
- “máy cho nhà nhỏ” và “máy lọc nước cho căn hộ”.

Hãy lưu các biến thể truy vấn trong một nhóm nhu cầu chuẩn hóa. Không nhất thiết tạo URL riêng cho mỗi cách gọi nếu chúng cùng ý định và cùng tập sản phẩm.

### 4.3. Phân biệt thuộc tính lọc và thuộc tính có nhu cầu tìm kiếm

Một thuộc tính có ích cho bộ lọc nội bộ chưa chắc có nhu cầu tìm kiếm bên ngoài. Ví dụ màu sắc có thể là bộ lọc cần thiết cho quần áo, nhưng không phải màu nào cũng đáng có trang SEO riêng.

Ngược lại, một thuộc tính có thể không phải bộ lọc chính trong catalog nhưng lại thể hiện nhu cầu quan trọng, như “máy lọc nước cho nguồn nước giếng nhiễm phèn”. Thuộc tính này có thể cần nội dung tư vấn và giải pháp chứ không chỉ lọc theo một giá trị đơn giản.

### 4.4. Phân biệt thuộc tính đơn và tổ hợp thuộc tính

Người mua thường kết hợp nhiều tiêu chí:

- máy lọc nước RO dưới 10 triệu
- máy lọc nước nóng lạnh 10 lõi
- laptop 16GB RAM cho thiết kế đồ họa
- giày chạy bộ chống nước size 42

Không nên tạo landing page cho mọi tổ hợp. Cần đánh giá nhu cầu, SERP, số lượng sản phẩm, khả năng tạo nội dung riêng và mức độ khác biệt so với trang cha.

## 5. Phân tích ý định và gom cụm truy vấn

Nghiên cứu từ khóa chỉ có giá trị khi hiểu các truy vấn có cần cùng một trang hay không.

### 5.1. Phân loại ý định tìm kiếm

Một khung phân loại phổ biến:

| Ý định | Mục tiêu người tìm kiếm | Dạng truy vấn thương mại điện tử |
|---|---|---|
| Informational | Tìm hiểu hoặc giải quyết câu hỏi | máy lọc nước RO hoạt động thế nào |
| Commercial investigation | So sánh và cân nhắc lựa chọn | máy lọc nước RO tốt, so sánh RO và Nano |
| Transactional | Mua hoặc thực hiện hành động | mua máy lọc nước A100, giá máy lọc nước |
| Navigational | Tìm thương hiệu/trang cụ thể | website AquaHome, bảo hành AquaHome |

Một truy vấn có thể pha trộn ý định. Ví dụ “máy lọc nước cho gia đình 5 người loại nào tốt” vừa có nhu cầu tìm hiểu vừa có ý định chọn sản phẩm.

### 5.2. Gom cụm theo ý định, không chỉ theo từ giống nhau

Hai truy vấn có nhiều từ chung nhưng có thể cần hai loại trang khác nhau. Ngược lại, hai truy vấn khác từ ngữ nhưng có thể cùng ý định.

Ví dụ:

| Truy vấn | Ý định | Trang đích đề xuất |
|---|---|---|
| máy lọc nước RO | Khám phá danh mục | Danh mục máy lọc nước RO |
| máy lọc nước thẩm thấu ngược | Cùng ý định với RO | Cùng trang danh mục RO nếu SERP tương đồng |
| máy lọc nước AquaHome A100 | Tìm model cụ thể | Trang sản phẩm A100 |
| giá máy lọc nước A100 | Xem giá/mua model | Trang sản phẩm A100 |
| máy lọc nước cho nhà có trẻ nhỏ | Chọn giải pháp theo tình huống | Landing page/guide có lựa chọn phù hợp |
| cách chọn máy lọc nước cho gia đình | Tìm hiểu tiêu chí | Bài hướng dẫn có liên kết đến danh mục |

### 5.3. Dùng SERP để xác minh cụm

Khi không chắc hai truy vấn có nên cùng URL:

1. Tìm từng truy vấn trên cùng thị trường và thiết bị khi có thể.
2. So sánh loại trang xuất hiện ở các vị trí nổi bật.
3. Xem các URL có lặp lại giữa hai SERP không.
4. So sánh định dạng nội dung: danh mục, sản phẩm, guide hay video.
5. Kiểm tra nhu cầu có khác về sản phẩm, thuộc tính hoặc giai đoạn mua không.
6. Quyết định gộp, tách hoặc chỉ liên kết giữa hai trang.

Không dùng một quy tắc phần trăm trùng SERP cố định cho mọi ngành. Hãy xem SERP như một tín hiệu và kết hợp dữ liệu catalog, kinh doanh, nhu cầu người dùng.

### 5.4. Tạo bản đồ truy vấn đến URL

Mỗi cụm nhu cầu nên có:

- Tên nhóm nhu cầu chuẩn hóa.
- Các truy vấn/biến thể ngôn ngữ.
- Ý định chính và ý định phụ.
- Loại trang phù hợp.
- URL hiện có hoặc URL đề xuất.
- Thuộc tính/sản phẩm liên quan.
- Nguồn bằng chứng và mức độ tin cậy.
- Người chịu trách nhiệm cập nhật.

Ví dụ:

| Nhóm nhu cầu | Truy vấn đại diện | Loại trang | URL mẫu |
|---|---|---|---|
| Danh mục RO | máy lọc nước RO | Category | `/may-loc-nuoc/ro/` |
| Model A100 | máy lọc nước A100, giá A100 | Product | `/san-pham/a100/` |
| Nóng lạnh | máy lọc nước nóng lạnh | Attribute landing | `/may-loc-nuoc/nong-lanh/` |
| Gia đình đông người | máy lọc nước cho gia đình 5 người | Use case | `/giai-phap/may-loc-nuoc-gia-dinh-5-nguoi/` |
| Chọn công nghệ | nên chọn RO hay Nano | Guide | `/tu-van/so-sanh-ro-va-nano/` |

URL chỉ là ví dụ minh họa. Cấu trúc thực tế cần phù hợp taxonomy và quy ước URL của website.

## 6. Chọn loại trang phù hợp với từng nhu cầu

Không phải mỗi nhóm từ khóa đều cần một loại landing page mới. Hãy chọn trang dựa trên câu hỏi mà người dùng muốn giải quyết.

### 6.1. Trang danh mục

Phù hợp khi người dùng muốn xem một nhóm sản phẩm và so sánh nhiều lựa chọn.

Trang danh mục tốt nên có:

- Tên danh mục và mô tả ngắn về phạm vi.
- Danh sách sản phẩm thực sự thuộc danh mục.
- Bộ lọc theo thuộc tính quan trọng.
- Sắp xếp phù hợp.
- Nội dung giúp người mua hiểu tiêu chí lựa chọn.
- Liên kết đến danh mục con, trang tư vấn và sản phẩm nổi bật.

Không nên chỉ có tiêu đề và một lưới sản phẩm lặp lại mà không giải thích phạm vi hoặc giúp người dùng chọn.

### 6.2. Trang danh mục con

Tạo danh mục con khi có một nhóm sản phẩm ổn định, có nhu cầu và khác biệt rõ so với danh mục cha. Ví dụ “máy lọc nước RO” và “máy lọc nước Nano” có thể là các nhánh riêng nếu catalog, nhu cầu và SERP hỗ trợ cách phân chia đó.

Không tạo danh mục con chỉ vì một thuộc tính hiếm hoặc có rất ít sản phẩm không ổn định.

### 6.3. Trang sản phẩm

Trang sản phẩm đáp ứng nhu cầu model/SKU cụ thể. Nên có:

- Tên và model chính xác.
- Thông số kỹ thuật có cấu trúc.
- Giá, tồn kho và biến thể cập nhật.
- Hình ảnh, video và tài liệu hướng dẫn liên quan.
- Chính sách giao hàng, đổi trả và bảo hành.
- Thông tin tương thích/phụ kiện nếu có.
- Đánh giá thực tế và câu hỏi liên quan khi có.
- Liên kết quay lại danh mục và sản phẩm thay thế.

Nếu sản phẩm hết hàng tạm thời, cần quyết định theo vòng đời sản phẩm và phương án thay thế. Không xóa URL ngay nếu trang còn giá trị tìm kiếm, liên kết hoặc sản phẩm thay thế phù hợp.

### 6.4. Trang thuộc tính/facet landing page

Một trang thuộc tính có thể phù hợp khi:

- Có nhóm truy vấn rõ ràng và nhu cầu lặp lại.
- Tập sản phẩm đủ ổn định và có lựa chọn thực.
- Thuộc tính có ý nghĩa với quyết định mua.
- SERP cho thấy người dùng cần một tập kết quả riêng.
- Trang có thể cung cấp nội dung, bộ lọc và điều hướng có ích.
- Có cách kiểm soát URL và tránh tổ hợp trùng lặp.

Ví dụ “máy lọc nước nóng lạnh” có thể đáng cân nhắc nếu đây là nhóm sản phẩm thực và người mua tìm theo đặc tính này. “Máy lọc nước màu trắng có chiều rộng 31 cm” có thể chỉ là một bộ lọc hẹp, không nhất thiết cần URL SEO riêng.

### 6.5. Trang tình huống sử dụng

Use case page phù hợp khi bối cảnh người mua làm thay đổi tiêu chí lựa chọn. Ví dụ “máy lọc nước cho nguồn nước giếng” cần giải thích chất lượng nguồn nước, loại xử lý, điều kiện khảo sát và giới hạn của từng công nghệ.

Trang nên có:

- Mô tả rõ tình huống và đối tượng.
- Tiêu chí lựa chọn gắn với tình huống.
- Sản phẩm hoặc nhóm sản phẩm phù hợp.
- Hạn chế, điều kiện sử dụng và trường hợp cần tư vấn chuyên môn.
- Liên kết đến danh mục/sản phẩm và nội dung giải thích.

Nếu use case không làm thay đổi lựa chọn sản phẩm hoặc nội dung tư vấn, có thể gộp vào một guide hoặc category thay vì tạo URL riêng.

### 6.6. Bài hướng dẫn và trang so sánh

Truy vấn dạng “cách chọn”, “nên mua loại nào”, “A hay B tốt hơn” thường cần giải thích. Bài tư vấn có thể hỗ trợ giai đoạn nghiên cứu và dẫn người đọc đến danh mục/sản phẩm.

Không biến bài hướng dẫn thành một trang danh mục thứ hai. Bài cần cung cấp kiến thức và tiêu chí; trang danh mục tập trung giúp lọc, so sánh và mua.

## 7. Thiết kế taxonomy từ nhu cầu và catalog

Taxonomy là hệ thống phân loại và quan hệ giữa các nhóm nội dung/sản phẩm. Với ecommerce, taxonomy nên phản ánh cả catalog và cách người mua tìm kiếm.

### 7.1. Phân biệt taxonomy và bộ lọc

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Taxonomy | Tổ chức nhóm sản phẩm có quan hệ ổn định | Máy lọc nước → RO → Máy lọc nước nóng lạnh RO |
| Facet/filter | Thu hẹp tập sản phẩm theo tiêu chí | Giá, số lõi, công suất, màu sắc |
| Tag | Gắn nhãn linh hoạt hoặc chiến dịch | Mới ra mắt, bán chạy, quà tặng |
| Use case | Tổ chức theo bối cảnh/nhu cầu | Cho căn hộ nhỏ, cho gia đình đông người |

Một thuộc tính có thể vừa là facet vừa có một landing page riêng nếu có nhu cầu tìm kiếm và giá trị đủ rõ.

### 7.2. Không nhất thiết taxonomy phải là một cây đơn

Sản phẩm có thể thuộc nhiều chiều phân loại. Ví dụ một máy lọc nước có thể thuộc:

- Danh mục máy lọc nước.
- Công nghệ RO.
- Nhóm nóng lạnh.
- Nhóm phù hợp cho gia đình.
- Một thương hiệu cụ thể.

Trong hệ thống dữ liệu, đây có thể là quan hệ nhiều-nhiều. Trong điều hướng SEO, cần chọn đường dẫn chính và các landing page có giá trị để tránh tạo quá nhiều đường dẫn gần giống.

### 7.3. Dùng taxonomy chuẩn hóa cho sản phẩm

Mỗi sản phẩm nên có các trường thuộc tính nhất quán. Ví dụ:

| Field | Giá trị ví dụ |
|---|---|
| product_id | A100 |
| category | Máy lọc nước |
| technology | RO |
| filter_count | 10 |
| hot_cold | Có |
| installation_type | Tủ đứng |
| capacity | 15 lít/giờ |
| use_case | Gia đình |
| price | 12.900.000 VND |
| availability | In stock |

Chuẩn hóa giúp bộ lọc hoạt động, trang landing page lấy đúng sản phẩm và dữ liệu SEO không bị mâu thuẫn. Cần xác định đơn vị đo, giá trị cho phép, cách biểu diễn “không có dữ liệu” và nguồn cập nhật.

### 7.4. Xử lý thuộc tính không đồng nhất

Nếu một sản phẩm ghi “15L/h”, sản phẩm khác ghi “15 lít/giờ”, hệ thống cần chuẩn hóa đơn vị để so sánh và lọc. Với thuộc tính định tính, cần map từ đồng nghĩa vào giá trị chuẩn mà không làm mất ngữ nghĩa gốc.

Không tự suy diễn thuộc tính kỹ thuật từ tên sản phẩm nếu dữ liệu nguồn chưa xác nhận.

## 8. Quản lý faceted navigation và URL indexation

Faceted navigation cho phép người dùng kết hợp nhiều bộ lọc. Đây là công cụ UX hữu ích nhưng có thể tạo số lượng URL rất lớn.

### 8.1. Vì sao facet có thể tạo vấn đề SEO?

Ví dụ danh mục máy lọc nước có bộ lọc:

- Công nghệ: RO, Nano, UF.
- Số lõi: 5, 7, 10.
- Giá: dưới 5 triệu, 5–10 triệu, trên 10 triệu.
- Nóng lạnh: có/không.
- Thương hiệu: AquaHome, PureLife.

Khi kết hợp, số URL có thể tăng nhanh. Nhiều tổ hợp có ít sản phẩm, không có nhu cầu tìm kiếm riêng hoặc khác nhau rất ít về nội dung. Nếu tất cả đều được crawl và index, website có thể lãng phí crawl resources và tạo nhiều trang chất lượng thấp hoặc trùng lặp.

### 8.2. Phân loại facet theo mục tiêu

| Loại facet | Cách xử lý thường cân nhắc |
|---|---|
| Có nhu cầu tìm kiếm rõ, tập sản phẩm ổn định | Có thể tạo landing page indexable với URL chuẩn |
| Hữu ích cho UX nhưng ít/không có nhu cầu tìm kiếm riêng | Giữ chức năng lọc, kiểm soát indexation và crawl |
| Tổ hợp rất hẹp hoặc hiếm | Tránh tạo landing page SEO riêng |
| Sắp xếp/thứ tự hiển thị | Không tạo trang indexable riêng nếu nội dung chỉ đổi thứ tự |
| Giá trị phiên hoặc trạng thái giao diện | Không dùng làm URL SEO độc lập |

### 8.3. Tạo allowlist cho facet SEO

Thay vì cho phép mọi tổ hợp được index, xác định trước các facet hoặc tổ hợp đủ điều kiện:

- Có truy vấn hoặc bằng chứng nhu cầu.
- Có số lượng sản phẩm phù hợp và còn ổn định.
- Có ý định khác biệt so với danh mục cha.
- Có nội dung và điều hướng hữu ích.
- Có URL chuẩn, dễ quản lý.
- Có người chịu trách nhiệm cập nhật.

Các tổ hợp ngoài allowlist vẫn có thể hoạt động cho người dùng nhưng cần chiến lược crawl/indexation riêng.

### 8.4. URL, canonical và noindex

Các cách kiểm soát phổ biến gồm:

- Dùng URL chuẩn, ổn định cho landing page facet được chọn.
- Chuẩn hóa thứ tự tham số để tránh nhiều URL biểu diễn cùng một trạng thái.
- Dùng canonical khi trang biến thể thực sự tương đương với URL chuẩn và phù hợp mục đích canonicalization.
- Dùng `noindex` cho các trang không muốn xuất hiện trong kết quả tìm kiếm khi cần và khi crawler có thể truy cập để đọc chỉ thị.
- Kiểm soát liên kết nội bộ để không tạo vô số đường dẫn facet không cần thiết.

Canonical không phải cách thay thế cho việc phân tích nội dung. Nếu một landing page facet có ý định và nội dung khác biệt, canonical về danh mục cha có thể làm mất tín hiệu của trang đó. Ngược lại, không nên canonical mọi tổ hợp về chính nó nếu chúng tạo ra hàng loạt trang gần như trùng nhau.

Không chặn robots.txt một cách máy móc các URL cần được crawl để đọc `noindex` hoặc canonical. Cần thiết kế phối hợp giữa crawl control, index directives, canonical và internal links.

### 8.5. Kiểm soát tham số và trạng thái bộ lọc

Xác định:

- Tham số nào làm thay đổi tập sản phẩm.
- Tham số nào chỉ thay đổi thứ tự.
- Tham số nào chỉ phục vụ tracking.
- Có thể chuẩn hóa thứ tự tham số hay không.
- URL có thể chia sẻ và tải lại đúng trạng thái bộ lọc không.
- Trang có tạo liên kết crawlable đến mọi tổ hợp hay không.

Không nên để mỗi lần click filter tạo một URL mới được liên kết từ hàng nghìn trang nếu tổ hợp đó không có giá trị SEO.

## 9. Xây dựng bản đồ kiến trúc demand-to-page

Kết quả nghiên cứu nên được chuyển thành một bản đồ có thể dùng cho SEO, UX, content, merchandising và kỹ thuật.

### 9.1. Các trường nên có trong demand map

| Trường | Nội dung |
|---|---|
| Demand ID | Mã nhóm nhu cầu ổn định |
| Category | Danh mục liên quan |
| Query cluster | Truy vấn đại diện và biến thể |
| Demand layer | Category, Product, Attribute hoặc Use case |
| Intent | Informational, commercial, transactional hoặc navigational |
| SERP pattern | Loại trang/feature đang xuất hiện |
| Product set | Tập sản phẩm phù hợp |
| Landing page type | Category, PDP, facet, use case, guide |
| Target URL | URL hiện tại hoặc đề xuất |
| Index decision | Index, noindex, canonical hoặc chưa tạo URL |
| Evidence | GSC, keyword tool, internal search, sales, SERP |
| Priority | Mức ưu tiên và lý do |
| Owner | Người chịu trách nhiệm |

### 9.2. Một cụm ý định chính nên có một trang đích chủ đạo

Không có nghĩa mỗi trang chỉ được xếp hạng cho một từ khóa. Một trang tốt có thể đáp ứng nhiều truy vấn cùng ý định. Nguyên tắc là xác định URL chủ đạo cho mỗi cụm nhu cầu, sau đó dùng internal links để kết nối các trang liên quan.

Ví dụ:

- Danh mục RO là trang chủ đạo cho truy vấn về nhóm máy RO.
- Trang A100 là trang chủ đạo cho truy vấn model và giá A100.
- Guide so sánh RO/Nano là trang chủ đạo cho nhu cầu tìm hiểu công nghệ.
- Landing page gia đình đông người là trang chủ đạo nếu SERP và nhu cầu chứng minh đây là use case riêng.

### 9.3. Xác định khi nào cần tạo URL mới

Chỉ tạo trang mới khi có đủ lý do:

1. Nhu cầu có thể mô tả rõ.
2. Ý định khác biệt so với trang hiện có.
3. Có sản phẩm/nội dung phù hợp để đáp ứng.
4. Trang mới có giá trị độc lập cho người dùng.
5. Có cách liên kết vào kiến trúc và quản lý vòng đời.

Nếu thiếu một số điều kiện, có thể mở rộng trang hiện có, thêm bộ lọc, thêm phần tư vấn hoặc tạo liên kết nội bộ thay vì tạo URL mới.

### 9.4. Ví dụ sơ đồ demand-to-page

```mermaid
flowchart TD
    A[Nhu cầu tìm kiếm] --> B[Danh mục]
    A --> C[Sản phẩm/model]
    A --> D[Thuộc tính]
    A --> E[Tình huống sử dụng]
    B --> F[Trang category]
    C --> G[Trang product]
    D --> H{Có nhu cầu và giá trị riêng?}
    H -- Có --> I[Facet landing page]
    H -- Không --> J[Bộ lọc UX, không tạo trang SEO riêng]
    E --> K{Cần tư vấn theo bối cảnh?}
    K -- Có --> L[Use-case page hoặc guide]
    K -- Không --> F
    F --> G
    I --> G
    L --> F
    L --> G
```

## 10. Ưu tiên cơ hội theo nhu cầu và giá trị kinh doanh

Không thể chỉ xếp hạng cơ hội bằng volume. Cần kết hợp nhiều tiêu chí và ghi rõ giả định.

### 10.1. Các tiêu chí đánh giá

- **Nhu cầu tìm kiếm:** volume ước lượng, impression hiện tại, xu hướng, mức độ lặp lại.
- **Ý định:** người tìm đang khám phá, so sánh hay sẵn sàng mua.
- **Giá trị kinh doanh:** doanh thu, biên lợi nhuận, giá trị đơn hàng, chiến lược ngành hàng.
- **Khả năng đáp ứng:** số lượng sản phẩm, chất lượng dữ liệu, tồn kho, nội dung chuyên môn.
- **Cạnh tranh:** chất lượng SERP, thương hiệu mạnh, độ khó xây dựng trang tốt hơn.
- **Tính khác biệt:** trang mới có giải quyết nhu cầu chưa được đáp ứng không?
- **Chi phí triển khai:** phát triển, biên tập, quản lý catalog và bảo trì.
- **Rủi ro SEO:** trùng lặp, cannibalization, facet bùng nổ, URL không ổn định.

### 10.2. Mô hình chấm điểm minh họa

Có thể chấm từng tiêu chí từ 1 đến 5 và gán trọng số theo mục tiêu doanh nghiệp. Ví dụ:

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Nhu cầu tìm kiếm | 20% |
| Ý định và khả năng chuyển đổi | 25% |
| Giá trị ngành hàng | 20% |
| Khả năng đáp ứng/catalog | 15% |
| Cơ hội cạnh tranh | 10% |
| Chi phí và rủi ro triển khai | 10% |

Điểm tổng có thể tính:

\[
\text{Priority Score}=\sum_{i=1}^{n}(\text{Score}_i\times\text{Weight}_i)
\]

Đối với tiêu chí chi phí/rủi ro, cần đảo chiều thang điểm để điểm cao có nghĩa là chi phí hoặc rủi ro thấp. Trọng số trên chỉ là ví dụ; không có bộ trọng số phù hợp cho mọi doanh nghiệp.

### 10.3. Đừng để điểm số thay thế phán đoán

Một use case có volume nhỏ nhưng có giá trị tư vấn cao có thể đáng triển khai. Một facet có volume lớn nhưng chỉ tạo trang gần giống danh mục cha có thể không nên index. Điểm số giúp minh bạch quyết định, không thay thế kiểm tra SERP và giá trị thực của landing page.

### 10.4. Ưu tiên theo mùa và vòng đời sản phẩm

Nhu cầu có thể thay đổi theo mùa, chiến dịch, thời tiết, năm học hoặc vòng đời model. Lập kế hoạch trước thời điểm nhu cầu tăng, đồng thời kiểm tra tồn kho và khả năng cung ứng để trang không quảng bá lựa chọn không thể mua.

## 11. Đo lường sau khi triển khai kiến trúc

Sau khi tạo hoặc cải thiện landing page, cần đo cả khả năng tìm thấy trang và giá trị kinh doanh.

### 11.1. Chỉ số tìm kiếm

- Impression và click theo cụm truy vấn.
- CTR theo loại trang và thiết bị.
- Vị trí trung bình theo nhóm truy vấn, dùng như chỉ báo xu hướng chứ không phải kết luận độc lập.
- Số URL được index trong nhóm landing page mục tiêu.
- Truy vấn mới xuất hiện sau khi triển khai.
- Mức độ chồng lấn truy vấn giữa category, facet và product.

### 11.2. Chỉ số hành vi và kinh doanh

- Click từ category đến product.
- Sử dụng bộ lọc và sắp xếp.
- Add-to-cart và checkout.
- Conversion rate theo landing page và cụm nhu cầu.
- Doanh thu/giá trị đơn hàng theo nhóm sản phẩm.
- Tỷ lệ không có kết quả trong internal search.
- Tỷ lệ thoát hoặc quay lại SERP nếu có nguồn đo đáng tin cậy và tuân thủ quyền riêng tư.

### 11.3. Kiểm tra hiệu suất theo loại trang

Không gộp tất cả URL vào một báo cáo chung. Hãy phân nhóm:

- Category và category con.
- Product detail pages.
- Facet landing pages.
- Use-case pages.
- Guides/comparison pages.

Mỗi loại trang có mục tiêu khác nhau. Category có thể cần tăng lượt click đến sản phẩm; product page cần hỗ trợ quyết định mua; guide có thể hỗ trợ khám phá và dẫn người đọc đến danh mục.

### 11.4. Phát hiện cannibalization

Theo dõi khi nhiều URL cùng nhận impression cho một nhóm truy vấn. Kiểm tra:

- Các URL có cùng ý định hay khác ý định?
- Google có luân phiên URL được hiển thị không?
- Nội dung và internal links có chỉ rõ trang chủ đạo không?
- Có trang facet gần giống category cha không?
- Có nhiều trang sản phẩm cho cùng một model/biến thể không?

Không phải mọi trường hợp nhiều URL cùng xuất hiện đều là cannibalization. Chỉ xử lý khi sự chồng lấn làm giảm khả năng đáp ứng ý định hoặc gây phân tán tín hiệu.

## 12. Ví dụ thực hành: nghiên cứu nhu cầu cho ngành hàng máy lọc nước

Một cửa hàng có các sản phẩm máy lọc nước RO, Nano, máy nóng lạnh và nhiều model khác nhau. Nhóm SEO cần xác định cấu trúc trang để đáp ứng nhu cầu tìm kiếm và không tạo quá nhiều URL facet.

### 12.1. Thu thập truy vấn ban đầu

Từ Search Console, công cụ từ khóa, internal search và câu hỏi của đội tư vấn, nhóm ghi nhận các truy vấn giả định:

| Truy vấn | Nguồn phát hiện | Nhu cầu sơ bộ |
|---|---|---|
| máy lọc nước | Keyword tool, GSC | Khám phá danh mục |
| máy lọc nước RO | GSC, SERP | Danh mục theo công nghệ |
| máy lọc nước AquaHome A100 | GSC, sales | Tìm model cụ thể |
| giá máy lọc nước A100 | GSC, keyword tool | Giá và mua model |
| máy lọc nước nóng lạnh | Internal search, keyword tool | Thuộc tính/tính năng |
| máy lọc nước cho gia đình 5 người | Sales/support | Use case theo quy mô gia đình |
| máy lọc nước cho nước giếng | Support, internal search | Use case theo nguồn nước |
| thay lõi lọc A100 | Support, GSC | Phụ kiện/bảo trì tương thích |
| cách chọn máy lọc nước RO hay Nano | Keyword tool, SERP | So sánh/tư vấn |

Đây là dữ liệu giả định để minh họa phương pháp, không phải số liệu thị trường.

### 12.2. Gom nhóm theo ý định và trang đích

| Cụm nhu cầu | Ý định | Trang đích đề xuất | Lý do |
|---|---|---|---|
| Máy lọc nước | Khám phá | Category máy lọc nước | Tập hợp toàn bộ nhóm sản phẩm |
| Máy lọc nước RO | Khám phá theo công nghệ | Category RO | Nhóm sản phẩm ổn định và khác biệt |
| AquaHome A100 và giá A100 | Transactional/product | PDP A100 | Cùng model, cùng trang đích |
| Máy lọc nước nóng lạnh | Attribute/commercial | Facet landing nếu nhu cầu và catalog đủ | Thuộc tính có thể tạo nhóm lựa chọn riêng |
| Máy cho gia đình 5 người | Use case/commercial | Use-case page | Cần giải thích công suất và tiêu chí lựa chọn |
| Máy cho nước giếng | Use case/informational-commercial | Guide hoặc use-case page | Cần tư vấn theo đặc điểm nguồn nước |
| Thay lõi lọc A100 | Phụ kiện/transactional | Trang lõi tương thích hoặc phụ kiện | Nhu cầu cụ thể sau mua và thay thế |
| RO hay Nano | Informational/commercial | Bài so sánh | Người dùng cần hiểu khác biệt trước khi chọn |

### 12.3. Quyết định về facet

Giả sử danh mục có bộ lọc công nghệ, số lõi, nóng lạnh, giá và thương hiệu. Nhóm quyết định:

- Index landing page RO vì có nhu cầu riêng và tập sản phẩm ổn định.
- Đánh giá landing page nóng lạnh dựa trên SERP, lượng sản phẩm và khả năng tạo nội dung riêng.
- Giữ số lõi và khoảng giá chủ yếu là bộ lọc UX nếu chưa có bằng chứng nhu cầu đủ mạnh.
- Không index mọi tổ hợp như RO + 10 lõi + nóng lạnh + một thương hiệu + một khoảng giá.
- Chuẩn hóa URL và kiểm soát liên kết đến các tổ hợp ngoài allowlist.

### 12.4. Thiết kế liên kết nội bộ

- Category máy lọc nước liên kết đến RO, Nano và nhóm nóng lạnh được chọn.
- Trang RO liên kết đến các sản phẩm RO và bài so sánh công nghệ.
- Use-case gia đình 5 người liên kết đến sản phẩm phù hợp và hướng dẫn tính nhu cầu nước.
- Guide RO/Nano liên kết đến hai danh mục tương ứng.
- Trang sản phẩm A100 liên kết đến lõi thay thế tương thích và hướng dẫn bảo trì.

Liên kết nên dùng anchor text mô tả đích đến, giúp người dùng và crawler hiểu mối quan hệ giữa các trang.

### 12.5. Đo lường

Sau triển khai, nhóm theo dõi riêng:

- Impression/click của category RO và danh mục nóng lạnh.
- Truy vấn model A100 đến đúng PDP.
- Tỷ lệ click từ use-case page đến sản phẩm.
- Add-to-cart và conversion của các landing page.
- Số URL facet được crawl/index ngoài kế hoạch.
- Truy vấn trùng giữa category cha và facet.

Nếu use-case page có traffic nhưng ít người click đến sản phẩm, cần xem nội dung có giúp lựa chọn và CTA có rõ không. Nếu nhiều facet được index ngoài dự kiến, cần rà soát internal links, URL rules và index directives.

## 13. Những lỗi thường gặp

- **Chỉ nghiên cứu từ khóa volume cao:** bỏ qua nhu cầu cụ thể và truy vấn dài có ý định rõ.
- **Chỉ dùng keyword tool:** không đối chiếu GSC, internal search, sales và SERP.
- **Đồng nhất thuộc tính catalog với nhu cầu SEO:** mọi bộ lọc không cần có URL indexable.
- **Tạo URL cho mọi tổ hợp facet:** sinh nhiều trang ít giá trị và khó crawl.
- **Gộp các truy vấn khác ý định:** dùng một trang không đáp ứng được cả hai nhu cầu.
- **Tách biến thể ngôn ngữ thành nhiều URL:** tạo trang gần giống chỉ vì cách diễn đạt khác nhau.
- **Tạo use-case page chỉ thay tiêu đề:** nội dung và danh sách sản phẩm không khác biệt thực chất.
- **Dùng category cho truy vấn model:** trang danh mục không trả lời đủ thông tin sản phẩm cụ thể.
- **Dùng PDP cho truy vấn tư vấn rộng:** trang sản phẩm không giải quyết câu hỏi so sánh hoặc hướng dẫn.
- **Không chuẩn hóa thuộc tính:** cùng một giá trị được lưu bằng nhiều đơn vị/tên khác nhau.
- **Không xác minh số lượng sản phẩm:** landing page facet rỗng hoặc chỉ có một vài sản phẩm tạm thời.
- **Không xem SERP:** suy đoán loại trang chỉ từ từ khóa.
- **Volume được xem như nhu cầu tuyệt đối:** bỏ qua mùa vụ, thị trường và sai số công cụ.
- **Không quản lý vòng đời sản phẩm:** URL model hết hàng hoặc ngừng bán không có phương án.
- **Canonical sai:** gộp một landing page có ý định riêng về category cha.
- **Robots/noindex phối hợp sai:** crawler không thể đọc chỉ thị cần thiết hoặc vẫn khám phá vô số URL.
- **Không đo theo loại trang:** gộp category, PDP, facet và guide khiến khó chẩn đoán.
- **Coi nhiều URL cùng có impression là cannibalization:** chưa kiểm tra ý định và vai trò từng trang.

## 14. Checklist nghiên cứu nhu cầu và thiết kế kiến trúc

### Nghiên cứu nhu cầu

- [ ] Đã thu thập truy vấn từ GSC, keyword tools, internal search và SERP.
- [ ] Đã bổ sung câu hỏi từ sales, support và dữ liệu thương mại.
- [ ] Đã xem xu hướng/mùa vụ và khác biệt thị trường.
- [ ] Đã ghi nguồn và độ tin cậy cho từng nhóm nhu cầu.
- [ ] Đã phân loại category, product, attribute và use case.
- [ ] Đã chuẩn hóa từ đồng nghĩa và biến thể ngôn ngữ.

### Gom cụm và ánh xạ trang

- [ ] Đã xác định ý định chính của từng cụm.
- [ ] Đã đối chiếu SERP để quyết định gộp hay tách.
- [ ] Đã chọn loại trang phù hợp: category, PDP, facet, use case hoặc guide.
- [ ] Mỗi cụm có URL chủ đạo hoặc quyết định chưa tạo URL.
- [ ] Trang mới có giá trị độc lập và đáp ứng nhu cầu khác biệt.
- [ ] Có internal links kết nối các trang theo hành trình mua.

### Taxonomy và facet

- [ ] Thuộc tính catalog được chuẩn hóa về tên, giá trị và đơn vị.
- [ ] Đã phân biệt taxonomy, facet, tag và use case.
- [ ] Có allowlist cho facet landing page được index.
- [ ] Tổ hợp facet ít giá trị được kiểm soát crawl/index.
- [ ] URL và tham số được chuẩn hóa.
- [ ] Canonical, noindex và robots được thiết kế phối hợp.
- [ ] Trang facet có sản phẩm, nội dung và điều hướng phù hợp.

### Ưu tiên và đo lường

- [ ] Đã đánh giá nhu cầu, ý định, giá trị kinh doanh và khả năng cung ứng.
- [ ] Đã cân nhắc cạnh tranh, chi phí, rủi ro trùng lặp và khả năng bảo trì.
- [ ] Có người chịu trách nhiệm cho taxonomy và landing page.
- [ ] Đã thiết lập KPI riêng theo loại trang.
- [ ] Theo dõi truy vấn, URL index, hành vi và chuyển đổi.
- [ ] Rà soát cannibalization dựa trên ý định, không chỉ số lượng URL.
- [ ] Có kế hoạch cập nhật khi sản phẩm, tồn kho hoặc nhu cầu mùa vụ thay đổi.

## Kết luận

Nghiên cứu nhu cầu thương mại điện tử cần nhìn qua bốn lớp: danh mục, sản phẩm, thuộc tính và tình huống sử dụng. Hãy kết hợp dữ liệu tìm kiếm với internal search, SERP, câu hỏi khách hàng, catalog và kết quả kinh doanh để hiểu cả cách người mua diễn đạt nhu cầu lẫn khả năng đáp ứng của doanh nghiệp. Sau khi gom cụm theo ý định, ánh xạ mỗi nhóm vào loại trang phù hợp và chỉ tạo URL riêng khi trang có giá trị độc lập. Taxonomy cần chuẩn hóa thuộc tính; faceted navigation cần allowlist và quy tắc crawl/index để tránh tổ hợp trùng lặp. Cuối cùng, đo lường riêng category, product, facet, use case và guide để biết kiến trúc có giúp người dùng tìm đúng sản phẩm và hoàn thành hành trình mua hay không.
