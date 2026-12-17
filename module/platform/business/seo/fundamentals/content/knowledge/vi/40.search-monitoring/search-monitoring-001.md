# Xây dựng tập truy vấn theo dõi đại diện cho thị trường và mục tiêu

Trong chương **Giám sát tìm kiếm**, bài học này hướng dẫn xây dựng một tập truy vấn có cấu trúc để theo dõi khả năng hiển thị tìm kiếm theo đúng thị trường, sản phẩm và mục tiêu kinh doanh. Tập truy vấn cần phản ánh các nhóm nhu cầu quan trọng, không chỉ tập trung vào vài từ khóa có lượng tìm kiếm cao hoặc những cụm từ website đang xếp hạng tốt.

Một tập truy vấn theo dõi là mẫu quan sát được quản trị có chủ đích. Nó giúp phát hiện xu hướng, so sánh các nhóm chủ đề, thị trường, ý định và thiết bị, đồng thời chỉ ra nơi cần điều tra. Nó không phải toàn bộ những gì khách hàng tìm kiếm và cũng không thay thế dữ liệu truy vấn thực tế trong Search Console.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Tập truy vấn đại diện giúp biến các mục tiêu đó thành một hệ thống theo dõi ổn định, có thể giải thích và cập nhật.

Sau bài học, bạn có thể:

- Chuyển mục tiêu kinh doanh thành các phân khúc truy vấn cần theo dõi.
- Phân nhóm truy vấn theo thương hiệu, ý định, hành trình tìm kiếm, chủ đề, sản phẩm, địa lý, thiết bị và mùa vụ.
- Kết hợp dữ liệu Search Console, Google Trends, nghiên cứu từ khóa, tìm kiếm nội bộ và thông tin từ khách hàng.
- Chuẩn hóa và gom nhóm biến thể mà không làm mất khác biệt về ý định hoặc thị trường.
- Chọn mẫu truy vấn cân bằng giữa nhu cầu, giá trị kinh doanh, mức độ quan trọng và khả năng theo dõi.
- Thiết kế trọng số và chỉ số visibility có thể diễn giải.
- Phân biệt dữ liệu truy vấn thực tế với dữ liệu thứ hạng mô phỏng từ công cụ bên thứ ba.
- Theo dõi theo cùng điều kiện thị trường, thiết bị, ngôn ngữ và thời gian.
- Nhận biết giới hạn của Search Console và Google Trends.
- Thiết lập quy trình cập nhật, cảnh báo và quản trị tập truy vấn.

## 1. Tập truy vấn theo dõi là gì?

Tập truy vấn theo dõi (tracked query set hoặc keyword monitoring set) là danh sách có cấu trúc gồm các cụm từ tìm kiếm được chọn để quan sát hiệu suất tìm kiếm trong một phạm vi xác định.

Mỗi truy vấn được gắn với ngữ cảnh như:
- Thị trường hoặc quốc gia.
- Ngôn ngữ.
- Chủ đề, danh mục hoặc sản phẩm.
- Ý định tìm kiếm.
- Giai đoạn hành trình khách hàng.
- Nhóm thương hiệu hoặc không thương hiệu.
- Địa điểm và thiết bị dùng để kiểm tra SERP.
- Trang đích mong muốn.
- Mục tiêu và chỉ số cần theo dõi.

Ví dụ, một cửa hàng bán máy lọc không khí có thể theo dõi các nhóm:
- Truy vấn thương hiệu: tên cửa hàng, tên thương hiệu sản phẩm.
- Truy vấn danh mục: máy lọc không khí, máy lọc không khí gia đình.
- Truy vấn so sánh: máy lọc không khí HEPA hay ion, máy lọc không khí cho phòng ngủ.
- Truy vấn giao dịch: mua máy lọc không khí, giá máy lọc không khí.
- Truy vấn vấn đề: máy lọc không khí có tác dụng gì, phòng bao nhiêu mét vuông cần máy lọc nào.
- Truy vấn địa phương: cửa hàng máy lọc không khí tại một thành phố cụ thể.

Mỗi nhóm phản ánh một nhu cầu khác nhau. Nếu chỉ theo dõi cụm “máy lọc không khí”, đội SEO sẽ bỏ lỡ các truy vấn so sánh, câu hỏi, biến thể theo phòng và nhu cầu mua hàng.

### 1.1. Tập theo dõi không phải toàn bộ thị trường tìm kiếm

Không có danh sách từ khóa hữu hạn nào chứa đầy đủ mọi cách người dùng diễn đạt nhu cầu. Người tìm có thể:
- Dùng từ đồng nghĩa.
- Viết sai chính tả.
- Kết hợp thương hiệu và nhu cầu.
- Thêm địa điểm, kích thước, giá hoặc thuộc tính.
- Dùng câu hỏi dài tự nhiên.
- Tìm một cụm từ mới xuất hiện do xu hướng hoặc sự kiện.

Search Console cũng không hiển thị toàn bộ truy vấn đã dẫn đến website. Một số truy vấn bị ẩn vì quyền riêng tư, dữ liệu bảng có giới hạn và dữ liệu có thể được gán cho URL canonical. Vì vậy tập theo dõi là một mẫu vận hành, không phải phép kiểm kê đầy đủ nhu cầu.

### 1.2. Tập truy vấn phải phục vụ một quyết định cụ thể

Mỗi truy vấn cần trả lời ít nhất một câu hỏi:
- Chúng ta có đang hiện diện ở nhu cầu quan trọng không?
- Nhóm chủ đề nào đang tăng hoặc giảm visibility?
- Trang đích nào đang nhận truy vấn mục tiêu?
- Đối thủ nào xuất hiện trong SERP của nhóm truy vấn này?
- Thị trường hoặc thiết bị nào có khoảng trống?
- Nhu cầu tìm kiếm đang giảm hay website đang mất khả năng cạnh tranh?
- Nội dung hiện có có đáp ứng đúng ý định không?

Nếu một truy vấn không gắn với quyết định, mục tiêu hoặc phân khúc cần theo dõi, nên xem lại lý do đưa nó vào danh sách.

## 2. Bắt đầu từ mục tiêu kinh doanh và phạm vi thị trường

Không nên bắt đầu bằng cách thu thập hàng nghìn từ khóa rồi mới tìm cách phân loại. Hãy xác định doanh nghiệp muốn phát triển thị trường, sản phẩm và kết quả nào trước.

### 2.1. Xác định mục tiêu

Ví dụ mục tiêu:
- Tăng khách hàng tiềm năng từ dịch vụ có biên lợi nhuận cao.
- Tăng organic clicks cho nhóm danh mục chiến lược.
- Mở rộng độ phủ tìm kiếm ở một quốc gia hoặc tỉnh thành.
- Tăng khả năng hiển thị cho nhóm sản phẩm mới.
- Bảo vệ lượng tìm kiếm thương hiệu.
- Tăng traffic không thương hiệu ở giai đoạn nghiên cứu và so sánh.
- Cải thiện visibility cho nội dung hỗ trợ sau mua hàng.

Mục tiêu cần đủ cụ thể để quyết định phân khúc nào cần có trong tập theo dõi và mức ưu tiên của chúng.

### 2.2. Lập bản đồ thị trường

Ghi rõ:
- Sản phẩm hoặc dịch vụ nào đang được bán.
- Thị trường địa lý nào đang phục vụ.
- Ngôn ngữ khách hàng sử dụng.
- Phân khúc khách hàng chính.
- Danh mục hoặc giải pháp nào có ưu tiên kinh doanh.
- Sản phẩm nào mới ra mắt, sắp ngừng bán hoặc có tính mùa vụ.
- Khu vực nào có khả năng phục vụ thực tế.

Không theo dõi một truy vấn địa phương ở thành phố mà doanh nghiệp không giao hàng hoặc không cung cấp dịch vụ, trừ khi có mục tiêu nghiên cứu riêng.

### 2.3. Từ mục tiêu đến phân khúc

~~~text
Mục tiêu kinh doanh
       |
       v
Thị trường và sản phẩm ưu tiên
       |
       v
Nhóm khách hàng và nhu cầu
       |
       v
Ý định tìm kiếm và hành trình
       |
       v
Chủ đề / cụm truy vấn
       |
       v
Mẫu truy vấn đại diện
       |
       v
Metric, nguồn dữ liệu và lịch theo dõi
~~~

Ví dụ:

| Mục tiêu | Phân khúc cần theo dõi | Quyết định được hỗ trợ |
|---|---|---|
| Tăng doanh số sản phẩm | Truy vấn danh mục, model, giá, mua hàng | Ưu tiên trang danh mục và sản phẩm |
| Tăng lead dịch vụ | Truy vấn dịch vụ, chi phí, địa điểm, đặt lịch | Ưu tiên landing page và nội dung chuyển đổi |
| Mở rộng nhận diện | Truy vấn thương hiệu và truy vấn không thương hiệu đầu phễu | Đánh giá độ phủ và nhu cầu mới |
| Phát triển nội dung | Truy vấn câu hỏi, hướng dẫn, so sánh | Lập kế hoạch nội dung và internal links |
| Phát triển SEO địa phương | Truy vấn dịch vụ + địa điểm và truy vấn gần tôi | Đánh giá khả năng hiển thị theo khu vực |

## 3. Phân tầng tập truy vấn

Một tập truy vấn tốt cần có nhiều chiều phân đoạn. Không nhất thiết mọi truy vấn phải có đủ mọi nhãn, nhưng quy tắc phân loại phải thống nhất.

### 3.1. Thương hiệu và không thương hiệu

**Branded queries** chứa tên thương hiệu doanh nghiệp, tên miền, tên sản phẩm riêng hoặc biến thể có thể nhận diện thương hiệu.

Ví dụ:
- My Business Shop.
- My Business Shop máy lọc không khí.
- Tên thương hiệu riêng của một dòng sản phẩm.
- Tên miền viết liền hoặc biến thể chính tả phổ biến.

**Non-branded queries** mô tả nhu cầu hoặc danh mục mà không nhắc đến thương hiệu của doanh nghiệp.

Ví dụ:
- Máy lọc không khí phòng ngủ.
- Máy lọc không khí cho nhà có thú cưng.
- Mua máy lọc không khí HEPA.

Nên tách branded và non-branded vì hai nhóm có ý nghĩa khác nhau:
- Branded thường phản ánh nhu cầu đã biết doanh nghiệp hoặc sản phẩm.
- Non-branded phản ánh khả năng tiếp cận nhu cầu rộng hơn.
- Một chiến dịch thương hiệu có thể làm branded traffic tăng mà non-branded visibility không đổi.
- Một đối thủ có thể tăng branded demand nhờ quảng cáo hoặc phân phối, không nhất thiết do SEO tốt hơn.

**Lưu ý:** bộ lọc branded/non-branded trong Search Console chỉ là ước lượng khi lọc query. Truy vấn ẩn có thể bị loại khỏi các kết quả lọc. Hãy ghi rõ danh sách từ thương hiệu, biến thể và giới hạn của phép phân loại.

Truy vấn thương hiệu đối thủ nên có nhãn riêng như competitor_brand. Đây là tập benchmark SERP bên ngoài; không gộp vào branded traffic của website.

### 3.2. Ý định tìm kiếm

Một cách phân loại phổ biến:

| Ý định | Nhu cầu | Ví dụ |
|---|---|---|
| Informational | Tìm hiểu kiến thức hoặc giải pháp | Máy lọc không khí hoạt động thế nào |
| Commercial investigation | Nghiên cứu trước khi chọn | Máy lọc không khí tốt cho phòng 30 m² |
| Transactional | Có ý định mua hoặc thực hiện hành động | Mua máy lọc không khí HEPA |
| Navigational | Tìm website hoặc thương hiệu cụ thể | Đăng nhập My Business Shop |
| Local | Tìm dịch vụ hoặc địa điểm trong khu vực | Cửa hàng máy lọc không khí gần đây |

Ý định không phải lúc nào cũng tách biệt. Một truy vấn có thể vừa mang tính thương mại vừa mang tính địa phương. Nên lưu primary_intent và secondary_intent nếu cần thay vì cố ép mọi truy vấn vào một nhãn duy nhất.

### 3.3. Giai đoạn hành trình khách hàng

Có thể nhóm theo:
- **Nhận biết:** nhận ra vấn đề hoặc nhu cầu.
- **Cân nhắc:** tìm hiểu giải pháp, so sánh lựa chọn.
- **Quyết định:** giá, nơi mua, ưu đãi, đặt lịch.
- **Sử dụng và duy trì:** hướng dẫn, bảo hành, sửa chữa, thay thế phụ kiện.

| Giai đoạn | Dạng truy vấn | Nội dung đích |
|---|---|---|
| Nhận biết | Có nên dùng máy lọc không khí, bụi mịn là gì | Bài giải thích, hướng dẫn |
| Cân nhắc | So sánh HEPA và than hoạt tính | Bài so sánh, trang tư vấn |
| Quyết định | Giá máy lọc không khí model X | Trang sản phẩm, danh mục |
| Sau mua | Cách thay bộ lọc model X | Hướng dẫn, hỗ trợ |

Không mặc định truy vấn informational không có giá trị kinh doanh. Một truy vấn đầu phễu có thể tạo nhu cầu và hỗ trợ quyết định mua sau này.

### 3.4. Chủ đề, thực thể và cụm truy vấn

Gom các truy vấn cùng nhu cầu vào một topic cluster. Việc gom nhóm dựa trên:
- Ý định tìm kiếm.
- Loại kết quả Google hiển thị.
- Nội dung mà người dùng kỳ vọng.
- Sản phẩm hoặc thực thể được nhắc đến.
- Trang đích có thể đáp ứng nhu cầu.

Ví dụ cluster air_purifier_room_size:
- Máy lọc không khí phòng 20 m2.
- Máy lọc không khí cho phòng 30m2.
- Chọn máy lọc không khí theo diện tích phòng.
- CADR cho phòng ngủ bao nhiêu là đủ.

Không chỉ gom theo từ giống nhau. Hai truy vấn có nhiều từ chung vẫn có thể cần hai trang khác nhau nếu intent và SERP khác biệt. Ngược lại, các cách diễn đạt khác nhau có thể cùng một nhu cầu và cùng một trang đích.

### 3.5. Head, mid-tail và long-tail

- **Head terms:** cụm rộng, thường có nhu cầu lớn và cạnh tranh cao.
- **Mid-tail:** cụm cụ thể hơn, mô tả danh mục hoặc thuộc tính.
- **Long-tail:** truy vấn dài, cụ thể, thường thể hiện nhu cầu hoặc bối cảnh rõ.

Ví dụ:
- Head: máy lọc không khí.
- Mid-tail: máy lọc không khí cho phòng ngủ.
- Long-tail: máy lọc không khí cho phòng ngủ 25 m2 có nuôi mèo.

Không đánh giá giá trị chỉ bằng volume. Truy vấn dài có thể ít tìm kiếm nhưng rất sát nhu cầu, có khả năng chuyển đổi hoặc giúp phát hiện một vấn đề chưa được nội dung hiện tại giải quyết.

### 3.6. Sản phẩm, danh mục và vòng đời

Gắn truy vấn với:
- Danh mục.
- Thương hiệu sản phẩm.
- Model hoặc mã sản phẩm.
- Thuộc tính.
- Giá hoặc phân khúc.
- Tình trạng còn hàng.
- Sản phẩm mới, chủ lực hoặc sắp ngừng bán.

Nếu một sản phẩm ngừng kinh doanh, truy vấn liên quan có thể vẫn có nhu cầu nhưng mục tiêu SEO cần thay đổi: chuyển sang sản phẩm thay thế, trang hỗ trợ hoặc giữ nội dung lịch sử phù hợp. Đừng tiếp tục xem mọi truy vấn sản phẩm hết hàng là KPI bán hàng.

### 3.7. Địa lý, ngôn ngữ và thiết bị

Gắn các chiều:
- Quốc gia.
- Tỉnh/thành phố hoặc khu vực phục vụ.
- Ngôn ngữ truy vấn.
- Ngôn ngữ giao diện.
- Thiết bị desktop/mobile/tablet.
- Vị trí kiểm tra SERP nếu dùng rank tracker.

Cùng một truy vấn có thể cho kết quả khác nhau giữa:
- Thành phố và vùng nông thôn.
- Mobile và desktop.
- Tiếng Việt có dấu và biến thể không dấu.
- Quốc gia hoặc ngôn ngữ khác nhau.

Không tạo một dòng cho mọi tổ hợp địa lý/thiết bị nếu không có mục tiêu đo riêng. Hãy chọn các tổ hợp có ý nghĩa với khách hàng và khả năng phục vụ của doanh nghiệp.

### 3.8. Mùa vụ và sự kiện

Gắn nhãn:
- Evergreen.
- Seasonal.
- Event-driven.
- Launch-related.
- Short-lived trend.

Ví dụ:
- Truy vấn máy lạnh có mùa vụ theo thời tiết.
- Quà Tết tăng nhu cầu trước Tết.
- Sản phẩm mới có thể có giai đoạn ra mắt.
- Một chủ đề tin tức có thể tăng nhanh rồi giảm.

Giữ lịch sử nhiều năm nếu có. So sánh cùng mùa hoặc cùng thời điểm năm trước khi phù hợp; không diễn giải một đợt giảm sau mùa cao điểm thành mất thứ hạng ngay lập tức.

## 4. Xây dựng nguồn dữ liệu truy vấn

Không nguồn nào bao phủ toàn bộ thị trường. Hãy kết hợp nhiều nguồn và ghi lại mỗi nguồn trả lời câu hỏi gì.

### 4.1. Search Console

Search Console Performance cho biết các truy vấn thực tế đã tạo impression/click cho property trong khoảng thời gian và loại tìm kiếm đã chọn.

Dùng để:
- Tìm truy vấn đang tạo clicks và impressions.
- Tìm truy vấn có impressions nhưng CTR thấp.
- Phát hiện truy vấn mới bắt đầu xuất hiện.
- Xem truy vấn theo page, country, device và search appearance.
- Tìm các truy vấn giảm hoặc tăng bất thường.
- So sánh branded và non-branded ở mức gần đúng.

Giới hạn:
- Truy vấn ẩn vì quyền riêng tư không xuất hiện trong bảng.
- Bảng có thể chỉ hiển thị tối đa 1.000 dòng trong giao diện.
- Biểu đồ và bảng có thể khác tổng do cách tổng hợp, lọc và giới hạn dòng.
- Khi lọc theo query, các truy vấn ẩn có thể bị loại.
- Dữ liệu page thường được gán cho URL canonical Google chọn.
- Search Console chỉ cho thấy truy vấn dẫn đến website, không phải mọi truy vấn của thị trường.

Vì vậy, Search Console phù hợp để hiểu hiệu suất thực tế của website và bổ sung query set; không đủ để tự xây dựng toàn bộ thị trường mục tiêu.

### 4.2. Keyword research tools

Công cụ nghiên cứu từ khóa có thể cung cấp:
- Ước lượng search volume.
- Biến thể và từ khóa liên quan.
- Độ khó cạnh tranh ước lượng.
- CPC hoặc tín hiệu quảng cáo.
- Câu hỏi và chủ đề liên quan.
- Dữ liệu theo quốc gia hoặc ngôn ngữ.

Đây là ước lượng của nhà cung cấp, không phải số tìm kiếm chính xác của Google. Mỗi công cụ có cơ sở dữ liệu, cách nhóm biến thể và thời gian cập nhật riêng.

Dùng chúng để mở rộng query universe và so sánh tương đối; không cộng volume từ nhiều công cụ như thể chúng là những lượng tìm kiếm độc lập.

### 4.3. Google Trends

Google Trends hữu ích để:
- So sánh mức quan tâm tương đối giữa các chủ đề.
- Xem thay đổi theo thời gian.
- Phát hiện mùa vụ và chủ đề tăng nhanh.
- So sánh mức quan tâm giữa quốc gia hoặc khu vực.
- Tìm truy vấn và chủ đề liên quan.

Trends dùng mẫu truy vấn đã tổng hợp, ẩn danh và chuẩn hóa theo thời gian/địa lý. Giá trị 0–100 là mức quan tâm tương đối trong phạm vi lựa chọn, không phải search volume tuyệt đối. Khi so sánh cần giữ cùng khoảng thời gian, địa điểm và loại dữ liệu phù hợp.

Nếu một cụm có quá ít lượt tìm kiếm trong phạm vi đã chọn, Trends có thể không tạo được biểu đồ. Không có biểu đồ không chứng minh rằng nhu cầu bằng 0; hãy thử mở rộng khoảng thời gian hoặc xem topic rộng hơn, đồng thời ghi rõ thay đổi phạm vi.

Khi nhập dữ liệu, phân biệt **search term** và **topic**. Search term đo cụm từ cụ thể được nhập; topic là nhóm chủ đề do Google nhận diện, có thể gom các cách diễn đạt hoặc ngôn ngữ liên quan. Chọn search term khi cần kiểm tra một cách diễn đạt chính xác; chọn topic khi câu hỏi là mức quan tâm rộng hơn. Không so sánh hai loại như thể chúng có cùng phạm vi.

Google Trends có thể giúp giải thích thị trường đang giảm nhu cầu hay website đang mất visibility. Nó không cho biết thứ hạng của website.

### 4.4. Tìm kiếm nội bộ trên website

Search box nội bộ cho biết người đã vào website đang tìm gì:
- Tên sản phẩm không có trong menu.
- Cách gọi khác với taxonomy hiện tại.
- Nhu cầu hỗ trợ sau mua.
- Bộ lọc hoặc thuộc tính khách hàng quan tâm.
- Nội dung người dùng kỳ vọng nhưng chưa tìm thấy.

Cần lọc truy vấn rác, spam, mã lỗi, dữ liệu cá nhân hoặc nội dung nhạy cảm. Không lưu thông tin định danh không cần thiết. Dữ liệu này phản ánh khách truy cập hiện tại, không đại diện cho toàn bộ người dùng tìm kiếm bên ngoài.

### 4.5. Hỗ trợ khách hàng, bán hàng và nghiên cứu người dùng

Nguồn có thể gồm:
- Câu hỏi thường gặp.
- Nội dung chat hỗ trợ đã được khử định danh.
- Câu hỏi của nhân viên bán hàng.
- Lý do khách hàng từ chối mua.
- Từ ngữ khách hàng dùng khi mô tả vấn đề.
- Phản hồi về sản phẩm và dịch vụ.

Những nguồn này giúp phát hiện ngôn ngữ và nhu cầu chưa xuất hiện trong query set. Chúng không chứng minh có search volume; cần đối chiếu bằng Search Console, keyword tools hoặc Trends.

### 4.6. SERP và đối thủ

Quan sát kết quả tìm kiếm giúp hiểu:
- Loại trang Google đang ưu tiên.
- Intent phổ biến.
- Tính năng SERP.
- Đối thủ và loại nội dung xuất hiện.
- Câu hỏi liên quan.
- Local pack, shopping, video hoặc hình ảnh.

Không sao chép toàn bộ từ khóa của đối thủ. Một đối thủ có thể phục vụ thị trường, mô hình kinh doanh hoặc danh mục khác. Chỉ giữ truy vấn phù hợp với sản phẩm, năng lực và khách hàng mục tiêu của website.

### 4.7. Bảng vai trò của nguồn

| Nguồn | Câu hỏi chính | Giới hạn chính |
|---|---|---|
| Search Console | Người dùng thực tế tìm gì để đến website? | Truy vấn ẩn, giới hạn dòng, chỉ dữ liệu của property |
| Keyword tools | Thị trường có thể tìm những cụm nào và volume ước lượng ra sao? | Ước lượng theo nhà cung cấp |
| Google Trends | Nhu cầu tương đối đang thay đổi thế nào? | Chỉ số chuẩn hóa, không phải volume tuyệt đối |
| Site search | Khách trên website đang muốn tìm gì? | Chỉ phản ánh người đã vào website |
| Sales/support | Khách hàng diễn đạt vấn đề và câu hỏi ra sao? | Không đại diện search volume |
| SERP review | Google đang trả về loại kết quả nào? | Ảnh chụp theo thời điểm, vị trí và thiết bị |
| Rank tracker | Website xuất hiện ở đâu trong một phép đo SERP cố định? | Mẫu vị trí/thiết bị, không phải thứ hạng của mọi người |

## 5. Chuẩn hóa và gom nhóm truy vấn

Trước khi chọn mẫu, cần làm sạch dữ liệu nhưng không được xóa những khác biệt có ý nghĩa.

### 5.1. Chuẩn hóa chuỗi

Có thể chuẩn hóa:
- Khoảng trắng thừa.
- Chữ hoa/chữ thường.
- Ký tự Unicode tương đương.
- Dấu câu không mang ý nghĩa.
- Biến thể lỗi chính tả phổ biến nếu mục tiêu là gom về một nhóm.

Không tự động xóa:
- Dấu tiếng Việt.
- Tên model.
- Mã sản phẩm.
- Địa danh.
- Số đo và đơn vị.
- Tên thương hiệu.
- Từ phủ định như “không”, “tránh”, “có nên”.
- Từ thể hiện ý định như “mua”, “giá”, “sửa”, “so sánh”.

Ví dụ, “máy lọc không khí có ion” và “máy lọc không khí không ion” không phải một truy vấn giống nhau. Xóa từ phủ định sẽ làm hỏng ý định.

### 5.2. Tiếng Việt có dấu và không dấu

Người dùng có thể gõ:
- “máy lọc không khí”.
- “may loc khong khi”.

Có thể gắn hai chuỗi vào cùng một chủ đề nếu intent và SERP tương đương. Tuy nhiên, vẫn giữ raw_query và normalized_query riêng để:
- Phân tích cách người dùng diễn đạt.
- Kiểm tra khác biệt SERP.
- Phát hiện lỗi chính tả hoặc biến thể thương hiệu.
- Tránh mất dữ liệu truy vấn gốc.

Không mặc định Google luôn xử lý mọi biến thể có dấu/không dấu giống hệt nhau ở mọi thị trường.

### 5.3. Gom nhóm theo ý định và SERP

Quy trình:
1. Tạo danh sách truy vấn thô.
2. Loại truy vấn không liên quan hoặc dữ liệu rác.
3. Chuẩn hóa chuỗi.
4. Gán topic/entity.
5. Gán primary intent và secondary intent nếu cần.
6. Kiểm tra SERP của các truy vấn đại diện.
7. Gom các truy vấn có cùng nhu cầu và loại trang đích.
8. Tách nhóm khi SERP hoặc nhiệm vụ người dùng khác rõ rệt.

Ví dụ:
- “máy lọc không khí phòng ngủ” và “máy lọc không khí cho phòng ngủ” có thể cùng nhóm.
- “máy lọc không khí phòng ngủ có trẻ nhỏ” có thể cần một nhánh riêng nếu nội dung và SERP khác.
- “cách vệ sinh máy lọc không khí” là nhu cầu hướng dẫn sau mua, không nên gộp vào nhóm mua sản phẩm chỉ vì cùng tên sản phẩm.

### 5.4. Gán trang đích mục tiêu

Mỗi cluster nên có:
- URL đích chính.
- URL hỗ trợ nếu cần.
- Trạng thái URL (đã tồn tại, cần tối ưu, cần tạo).
- Canonical dự kiến.
- Lý do chọn trang.

Nếu nhiều truy vấn cùng intent nhưng được gán cho nhiều URL không rõ vai trò, có thể xảy ra cannibalization hoặc đo lường sai. Nếu một URL nhận nhiều intent không liên quan, có thể cần tách nội dung.

## 6. Chọn mẫu truy vấn đại diện

Không thể theo dõi mọi truy vấn theo cùng mức chi tiết. Hãy chọn mẫu đủ rộng để bao phủ các phân khúc quan trọng nhưng đủ nhỏ để đội có thể kiểm tra và hành động.

### 6.1. Tiêu chí đưa vào

Một truy vấn có thể được chọn nếu đáp ứng một hoặc nhiều điều kiện:
- Phù hợp trực tiếp với sản phẩm/dịch vụ.
- Gắn với mục tiêu doanh thu hoặc lead.
- Đại diện cho một intent quan trọng.
- Có impressions/clicks hiện tại.
- Có nhu cầu ước lượng đáng kể trong thị trường.
- Là truy vấn chiến lược dù volume thấp.
- Đại diện cho một khu vực hoặc ngôn ngữ quan trọng.
- Giúp phát hiện khoảng trống nội dung.
- Đang có biến động cần giám sát.
- Đại diện cho một chủ đề mới hoặc xu hướng đang tăng.

Không chọn chỉ vì volume cao nếu doanh nghiệp không phục vụ nhu cầu đó.

### 6.2. Tiêu chí loại hoặc đưa vào danh sách phụ

Có thể loại khỏi tập chính nếu:
- Không liên quan đến sản phẩm hoặc khách hàng.
- Truy vấn quá mơ hồ, không có intent phù hợp.
- Chỉ là biến thể trùng lặp và không có khác biệt SERP.
- Sản phẩm không còn được cung cấp và không có mục tiêu nội dung phù hợp.
- Không có cách diễn giải metric hoặc hành động sau khi theo dõi.
- Truy vấn chỉ xuất hiện một lần do spam hoặc dữ liệu nhiễu.

Không xóa vĩnh viễn một truy vấn quan trọng chỉ vì hiện tại chưa có impression. Có thể chuyển sang danh sách khám phá hoặc theo dõi định kỳ với tần suất thấp hơn.

### 6.3. Chọn mẫu phân tầng

Stratified sampling giúp bảo đảm mỗi nhóm quan trọng có đại diện.

Trong ngữ cảnh này, đây thường là **mẫu phân tầng có chủ đích** để bao phủ các phân khúc chiến lược, không phải mẫu ngẫu nhiên thống kê từ toàn bộ truy vấn của thị trường. Tập này giúp theo dõi nhất quán và phát hiện biến động trong các nhóm đã chọn; không thể dùng trực tiếp để ước lượng tổng số tìm kiếm hoặc thị phần của toàn thị trường.

Ví dụ tập truy vấn cho website thương mại điện tử:

| Tầng | Nhóm | Ví dụ truy vấn | Mục đích |
|---|---|---|---|
| Brand | Thương hiệu doanh nghiệp | My Business Shop | Theo dõi nhu cầu thương hiệu |
| Brand | Thương hiệu sản phẩm | Model AirPure A300 | Theo dõi nhu cầu model |
| Non-brand | Danh mục rộng | Máy lọc không khí | Theo dõi độ phủ danh mục |
| Non-brand | So sánh | Máy lọc HEPA hay than hoạt tính | Theo dõi cân nhắc |
| Non-brand | Giao dịch | Mua máy lọc không khí | Theo dõi ý định mua |
| Non-brand | Câu hỏi | Máy lọc không khí có cần thay lõi không | Theo dõi nhu cầu thông tin |
| Local | Khu vực | Cửa hàng máy lọc không khí tại Hà Nội | Theo dõi thị trường địa phương |
| Seasonal | Theo mùa | Máy lọc không khí mùa nồm | Theo dõi nhu cầu theo mùa |

Trong mỗi tầng, chọn truy vấn đại diện:
- Truy vấn có nhu cầu lớn.
- Truy vấn có giá trị kinh doanh cao.
- Truy vấn phản ánh intent khác biệt.
- Truy vấn có vị trí/visibility cần cải thiện.
- Một số long-tail thể hiện nhu cầu cụ thể.
- Truy vấn mới hoặc đang tăng.

Không phân bổ số lượng bằng nhau một cách máy móc. Tầng quan trọng hơn có thể có nhiều truy vấn, nhưng tầng nhỏ vẫn cần đủ đại diện để không bị biến mất khỏi báo cáo.

### 6.4. Kết hợp truy vấn cố định và truy vấn khám phá

Nên duy trì ba nhóm:

**Core set**
- Tập truy vấn chiến lược ổn định.
- Dùng để so sánh theo tháng/quý/năm.
- Chỉ thay đổi khi có lý do và ghi version.

**Coverage set**
- Bổ sung truy vấn cho danh mục, intent, khu vực và sản phẩm.
- Dùng để kiểm tra độ phủ theo phân khúc.
- Cập nhật theo chu kỳ.

**Discovery set**
- Truy vấn mới từ Search Console, Trends, site search, support và nghiên cứu thị trường.
- Dùng để phát hiện nhu cầu mới.
- Chưa nhất thiết đưa ngay vào chỉ số xu hướng dài hạn.

Không trộn truy vấn mới vào core set mà không ghi nhận phiên bản. Nếu thêm nhiều truy vấn có thứ hạng tốt, visibility trung bình có thể tăng dù website không cải thiện ở các truy vấn cũ.

### 6.5. Tránh thiên lệch lựa chọn

Các sai lầm thường gặp:
- Chỉ chọn từ khóa website đang xếp hạng cao.
- Chỉ chọn từ khóa có volume lớn.
- Chỉ chọn từ khóa có thứ hạng giảm.
- Chỉ chọn truy vấn có thể chuyển đổi ngay.
- Chọn nhiều biến thể gần giống nhau của một chủ đề.
- Bỏ qua câu hỏi và truy vấn dài.
- Bỏ qua khu vực hoặc thiết bị quan trọng.
- Thay danh sách mỗi tháng theo kết quả vừa nhìn thấy.

Để giảm thiên lệch:
- Lưu tiêu chí chọn trước.
- Giữ core set ổn định.
- Đặt hạn mức cho từng tầng.
- Lưu lý do thêm/xóa.
- Đánh giá coverage theo phân khúc.
- Giữ truy vấn chưa có thứ hạng nếu nó quan trọng với mục tiêu.

## 7. Gán trọng số và xây dựng chỉ số visibility

Không phải mọi truy vấn có giá trị như nhau. Một truy vấn thương hiệu có thể quan trọng để bảo vệ nhận diện; một truy vấn giao dịch có thể quan trọng vì doanh thu; một truy vấn thông tin có thể quan trọng vì mở rộng tệp khách hàng.

### 7.1. Trọng số theo mục tiêu

Có thể gán trọng số dựa trên:
- Mức liên quan đến mục tiêu kinh doanh.
- Ý định tìm kiếm.
- Giá trị sản phẩm/dịch vụ.
- Nhu cầu thị trường ước lượng.
- Mức ưu tiên chiến lược.
- Khu vực hoặc phân khúc cần phát triển.

| Cluster | Mức ưu tiên minh họa | Lý do |
|---|---|---|
| Mua máy lọc không khí | Cao | Gần quyết định mua |
| So sánh bộ lọc | Cao | Hỗ trợ cân nhắc |
| Máy lọc không khí là gì | Trung bình | Mở rộng nhận biết |
| Tên thương hiệu | Cao | Bảo vệ truy vấn điều hướng |
| Hướng dẫn thay lõi | Trung bình | Hỗ trợ sau mua và giữ khách hàng |

Mức ưu tiên là quyết định chiến lược nội bộ, không phải số liệu volume của Google.

### 7.2. Không nhầm trọng số với search volume

Search volume từ công cụ nghiên cứu là ước lượng. Search Console impressions là số lần kết quả website được hiển thị, không phải tổng nhu cầu thị trường.

Không dùng impressions của website làm trọng số thị trường một cách máy móc, vì các truy vấn website không xuất hiện sẽ có ít hoặc không có impressions. Điều đó có thể khiến tập truy vấn ưu tiên các từ khóa website vốn đã mạnh và bỏ qua khoảng trống.

Nếu dùng volume ước lượng, lưu:
- Nhà cung cấp.
- Thị trường.
- Thời điểm cập nhật.
- Cách nhóm biến thể.
- Khoảng volume hoặc mức ước lượng.
- Độ tin cậy nội bộ.

### 7.3. Công thức chỉ số visibility có trọng số

Có thể xây một chỉ số nội bộ để theo dõi thay đổi trong tập truy vấn:

~~~text
Visibility Index =
  SUM(query_weight x normalized_visibility)
  / SUM(query_weight)
~~~

Trong đó:
- query_weight là trọng số đã xác định trước.
- normalized_visibility là điểm visibility theo quy tắc cố định, ví dụ điểm theo vị trí hoặc trạng thái xuất hiện trong top N.
- Tập truy vấn, vị trí địa lý, thiết bị, ngôn ngữ và thời điểm đo phải được giữ nhất quán.

Ví dụ thang điểm nội bộ:
- Top 3: 100.
- Vị trí 4–10: 70.
- Vị trí 11–20: 35.
- Vị trí ngoài top 20 hoặc không tìm thấy: 0.

Đây chỉ là thang điểm minh họa. Không có thang điểm Google chính thức như vậy. Đội SEO phải ghi công thức, phạm vi và thay đổi phiên bản.

Khi tính điểm organic, chỉ dùng vị trí của kết quả organic theo định nghĩa đã chọn. Theo dõi riêng local pack, quảng cáo, shopping, video hoặc các search features khác; không cộng chúng vào organic position nếu không có quy tắc minh bạch. Cùng một SERP có thể có nhiều loại hiển thị với ý nghĩa và cơ hội click khác nhau.

### 7.4. Chỉ số visibility không phải traffic hay market share

Visibility Index:
- Không phải số clicks.
- Không phải search volume.
- Không phải tỷ lệ thị phần tìm kiếm thực.
- Không chứng minh doanh thu tăng.
- Không thể so sánh giữa hai công cụ nếu cách lấy SERP và tính điểm khác nhau.

Báo cáo chỉ số này cùng Search Console clicks/impressions và dữ liệu kinh doanh. Nếu index tăng nhưng clicks hoặc conversion không tăng, cần kiểm tra intent, vị trí, SERP features, query mix và landing page.

### 7.5. Giữ trọng số ổn định khi so sánh

Nếu thay trọng số mỗi tháng, chỉ số có thể thay đổi dù thứ hạng từng truy vấn không đổi.

Quy tắc:
- Chọn trọng số theo mục tiêu của một kỳ.
- Lưu version và ngày hiệu lực.
- Khi cần thay trọng số, tạo series mới hoặc tính lại lịch sử theo cùng phương pháp.
- Không so sánh trực tiếp hai phiên bản khác công thức.
- Báo cáo song song điểm theo từng phân khúc để giải thích thay đổi tổng.

## 8. Theo dõi truy vấn bằng đúng nguồn dữ liệu

Không có một công cụ duy nhất trả lời mọi câu hỏi. Mỗi nguồn có đơn vị, cách tổng hợp và giới hạn khác nhau.

### 8.1. Search Console: truy vấn thực tế và hiệu suất website

Dùng Search Console để theo dõi:
- Clicks.
- Impressions.
- CTR.
- Average position.
- Query.
- Page.
- Country.
- Device.
- Search appearance.

Nên dùng cùng Search type, date range, property và bộ lọc khi so sánh. Ghi rõ truy vấn được lọc bằng regex, contains hay exact match.

Search Console cho biết website thực sự nhận impression/click cho truy vấn nào. Nó không phải công cụ theo dõi thứ hạng cố định cho mọi query trong thị trường.

### 8.2. Rank tracker: mẫu vị trí SERP

Công cụ theo dõi thứ hạng thường kiểm tra một truy vấn theo:
- Quốc gia hoặc thành phố.
- Ngôn ngữ.
- Thiết bị.
- Công cụ tìm kiếm.
- Thời điểm.
- Domain và URL xuất hiện.

Kết quả là một phép đo SERP tại điều kiện được chọn. Vị trí của người dùng thực tế có thể khác do địa lý, thiết bị, thời điểm, ngữ cảnh và cách hiển thị SERP.

Dùng rank tracker để:
- Theo dõi mẫu truy vấn cố định.
- So sánh tương đối với đối thủ.
- Phát hiện biến động theo nhóm.
- Kiểm tra local SERP ở vị trí xác định.
- Quan sát tính năng SERP.

Không báo cáo một vị trí đơn lẻ như thứ hạng phổ quát của website.

### 8.3. Google Trends: bối cảnh nhu cầu

Dùng Trends để xem:
- Chủ đề có đang tăng/giảm trên toàn thị trường không.
- Mùa vụ có lặp lại theo năm không.
- Khu vực nào có mức quan tâm tương đối cao.
- Truy vấn hoặc chủ đề liên quan nào đang nổi lên.

Trends không thay thế Search Console hoặc rank tracker:
- Search Console đo hiệu suất website.
- Rank tracker đo vị trí trong mẫu SERP.
- Trends đo mức quan tâm tìm kiếm tương đối của thị trường.

### 8.4. Analytics và CRM: kết quả kinh doanh

Dùng analytics/CRM để theo dõi:
- Organic sessions.
- Qualified leads.
- Orders.
- Revenue.
- Conversion rate.
- Giá trị đơn hàng.
- Tỷ lệ lead thành khách hàng.

Không kỳ vọng clicks và sessions khớp tuyệt đối. Search Console và analytics có cách ghi nhận, consent, timezone và attribution khác nhau. Hãy so sánh xu hướng và điều tra chênh lệch lớn.

### 8.5. Server logs và crawl data

Dùng logs khi cần hiểu:
- Googlebot truy cập URL nào.
- Crawl frequency.
- Response status.
- Thời gian phản hồi.
- URL có bị lỗi hoặc timeout không.
- Thay đổi crawl sau khi triển khai internal links hoặc sitemap.

Logs không cho biết truy vấn người dùng gõ vào Google. Chúng bổ sung góc nhìn kỹ thuật cho tập truy vấn, đặc biệt khi truy vấn mục tiêu gắn với một nhóm trang chưa được crawl hoặc index.

## 9. Theo dõi theo thị trường, thiết bị và vị trí

### 9.1. Địa lý trong Search Console

Search Console country dimension cho biết quốc gia gắn với dữ liệu tìm kiếm. Nó không phải vị trí chính xác của từng người dùng và không đủ để đánh giá thứ hạng local theo từng phường/xã.

Nếu doanh nghiệp hoạt động ở nhiều thị trường:
- Tách query set theo quốc gia.
- Gắn ngôn ngữ.
- Kiểm tra trang đích phù hợp.
- Kiểm tra hreflang và canonical khi có website đa ngôn ngữ.
- So sánh hiệu suất cùng kỳ và cùng Search type.

### 9.2. Vị trí rank tracking

Đối với truy vấn local, ghi rõ:
- Địa điểm kiểm tra.
- Bán kính hoặc vùng đại diện nếu công cụ hỗ trợ.
- Mobile/desktop.
- Ngôn ngữ.
- Loại kết quả cần quan sát: organic blue links, local pack, maps, shopping.

Không gộp local pack với organic position thành một điểm nếu công cụ không định nghĩa rõ cách tính.

### 9.3. Thiết bị

Mobile và desktop có thể có:
- Query mix khác nhau.
- SERP features khác nhau.
- Vị trí và snippet khác nhau.
- Hành vi chuyển đổi khác nhau.

Tách thiết bị khi có khác biệt đáng kể về mục tiêu hoặc trải nghiệm. Không phân đoạn quá nhỏ nếu số liệu không đủ để diễn giải.

### 9.4. Ngôn ngữ và biến thể truy vấn

Nếu thị trường có nhiều ngôn ngữ:
- Giữ query nguyên bản.
- Gán language.
- Gán market.
- Kiểm tra intent tương đương.
- Không dịch máy rồi coi bản dịch là truy vấn thực.
- Phân biệt biến thể địa phương và cách gọi sản phẩm.

Một từ có thể mang nghĩa khác giữa các quốc gia hoặc vùng. Không gom chỉ vì bản dịch giống nhau.

## 10. Lịch theo dõi và so sánh theo thời gian

Tần suất phụ thuộc mục tiêu, lượng dữ liệu và mức biến động. Không phải mọi truy vấn cần được xem mỗi ngày.

### 10.1. Hằng ngày

Phù hợp để kiểm tra:
- Sự cố lớn hoặc thay đổi đột ngột.
- Nhóm truy vấn thương hiệu quan trọng.
- Chiến dịch ra mắt hoặc sự kiện ngắn hạn.
- Lỗi tracking hoặc dữ liệu bất thường.
- Cảnh báo từ hệ thống.

Dữ liệu mới nhất có thể chưa hoàn chỉnh. Không hành động mạnh chỉ từ một ngày biến động nhỏ.

### 10.2. Hằng tuần

Phù hợp để:
- Xem xu hướng core set.
- Tìm cluster tăng/giảm.
- Kiểm tra truy vấn mới.
- Xem biến động SERP và đối thủ.
- Kiểm tra thị trường/thiết bị có thay đổi.
- Phát hiện trang đích không còn phù hợp.

So sánh cùng số ngày trong tuần khi có hiệu ứng cuối tuần.

### 10.3. Hằng tháng hoặc theo quý

Phù hợp để:
- Đánh giá coverage theo danh mục.
- Xem thay đổi dài hạn.
- So sánh cùng kỳ năm trước.
- Đánh giá mùa vụ.
- Xem lại trọng số và mục tiêu.
- Loại truy vấn không còn phù hợp.
- Bổ sung chủ đề mới.
- Đánh giá tác động kinh doanh.

### 10.4. Chọn khoảng so sánh

| Mục tiêu | Khoảng so sánh có thể phù hợp |
|---|---|
| Phát hiện sự cố mới | 7 ngày gần nhất so với 7 ngày trước |
| Xu hướng vận hành | 28 ngày so với 28 ngày trước |
| Mùa vụ | Cùng kỳ năm trước |
| Thử nghiệm SEO | Baseline và post-period đã đăng ký |
| Ra mắt sản phẩm | Giai đoạn trước và sau launch cùng bối cảnh |
| Thị trường mới | Theo dõi cohort từ khi bắt đầu có dữ liệu |

Không so sánh các giai đoạn khác độ dài hoặc có ngày lễ/sự kiện khác biệt mà không ghi chú.

### 10.5. Ghi chú sự kiện (annotations)

Lưu mốc:
- Deploy nội dung hoặc template.
- Đổi title/meta.
- Thay canonical/robots.
- Migration.
- Thay đổi sitemap.
- Chiến dịch quảng cáo.
- Khuyến mãi và thay đổi giá.
- Sản phẩm hết hàng.
- Google Search update.
- Sự cố server/CDN.
- Thay đổi analytics/consent.

Annotations giúp người đọc liên hệ biến động với sự kiện đã xảy ra, nhưng không tự chứng minh sự kiện đó là nguyên nhân.

## 11. Thiết kế cảnh báo và ngưỡng phát hiện biến động

Cảnh báo tốt phải giúp phát hiện vấn đề có thể hành động. Không nên gửi cảnh báo cho mọi thay đổi nhỏ của một truy vấn ít dữ liệu.

### 11.1. Dùng ngưỡng tuyệt đối và tương đối

Ví dụ:
- Clicks giảm hơn 25% và mất ít nhất 100 clicks trong kỳ.
- Impressions giảm hơn 30% trong một cluster có đủ dữ liệu.
- Một nhóm truy vấn thương hiệu không còn xuất hiện trong top N của rank tracker.
- Tỷ lệ URL canonical được index giảm rõ rệt.
- Tỷ lệ truy vấn không có trang đích phù hợp tăng.

Đây là ví dụ nội bộ, không phải ngưỡng Google khuyến nghị. Ngưỡng cần dựa trên baseline và độ biến động thực tế.

### 11.2. Dùng baseline và độ biến động

Để tránh cảnh báo giả:
- Xem lịch sử nhiều tuần/tháng.
- So sánh cùng thứ trong tuần hoặc cùng mùa.
- Dùng rolling average hoặc median.
- Chỉ cảnh báo khi có đủ impressions/clicks.
- Xác định mức thay đổi tối thiểu.
- Kết hợp nhiều tín hiệu nếu phù hợp.

Ví dụ, CTR giảm 50% từ 2 clicks/4 impressions không có ý nghĩa vận hành như CTR giảm 20% trên hàng chục nghìn impressions.

### 11.3. Cảnh báo theo cluster, không chỉ từng truy vấn

Một truy vấn riêng có thể biến động ngẫu nhiên. Nếu nhiều truy vấn cùng cluster giảm:
- Có thể trang đích chung gặp vấn đề.
- Có thể intent hoặc SERP thay đổi.
- Có thể đối thủ mới xuất hiện.
- Có thể nhu cầu toàn thị trường giảm.
- Có thể website mất indexability.

Nhóm cảnh báo theo topic, landing page, market và intent để giúp tìm nguyên nhân.

### 11.4. Phân cấp cảnh báo

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Trang chiến lược mất index hoặc server 5xx diện rộng | Kiểm tra ngay |
| High | Cluster doanh thu giảm mạnh qua nhiều kỳ | Điều tra trong ngày làm việc |
| Medium | Một nhóm intent giảm visibility rõ | Phân tích tuần |
| Low | Truy vấn riêng biến động nhẹ hoặc volume thấp | Theo dõi, không hành động ngay |

Mức cảnh báo phải dựa trên tác động kinh doanh, độ tin cậy dữ liệu và khả năng hành động.

## 12. Phân tích khi tập truy vấn cho thấy sụt giảm

Khi có cảnh báo, không sửa nội dung ngay. Hãy xác định giảm do nhu cầu, visibility, CTR, indexability hay cách đo.

### 12.1. Nhu cầu tìm kiếm giảm

Dấu hiệu:
- Impressions và clicks giảm.
- Google Trends cho thấy mức quan tâm cũng giảm.
- Các truy vấn cùng ngành giảm theo mùa hoặc sự kiện.

Hướng xử lý:
- So sánh cùng kỳ năm trước.
- Xem truy vấn thay thế hoặc chủ đề mới.
- Điều chỉnh lịch nội dung và hàng tồn kho.
- Không coi đây là lỗi ranking nếu visibility tương đối ổn định.

### 12.2. Visibility hoặc thứ hạng giảm

Dấu hiệu:
- Impressions hoặc vị trí giảm ở nhiều truy vấn cùng cluster.
- Rank tracker cho thấy website mất vị trí ở cùng điều kiện đo.
- Đối thủ hoặc loại trang khác xuất hiện nhiều hơn.

Hướng xử lý:
- Kiểm tra landing page và intent.
- Kiểm tra nội dung, internal links, canonical và index status.
- Kiểm tra SERP thay đổi.
- Xem các Google Search updates.
- Đánh giá chất lượng và độ hữu ích của trang.

Google lưu ý kết quả tìm kiếm biến động tự nhiên; một dịch chuyển nhỏ ở nhóm top results không nhất thiết cần thay đổi lớn ngay. Nếu sụt giảm diện rộng hoặc sâu, cần điều tra kỹ hơn.

### 12.3. Impressions ổn định nhưng clicks giảm

Khả năng:
- CTR giảm.
- Title/snippet không còn phù hợp.
- SERP features chiếm nhiều không gian.
- Vị trí giảm nhẹ.
- Query mix chuyển sang truy vấn rộng.
- Người tìm nhận được câu trả lời trực tiếp trên SERP.

Hướng xử lý:
- Xem query và page dimension.
- Phân tích CTR theo vị trí, thiết bị và quốc gia.
- Quan sát SERP thực tế.
- Kiểm tra title/snippet được Google hiển thị.
- Không kết luận title là nguyên nhân duy nhất.

### 12.4. Chỉ một thị trường hoặc thiết bị giảm

Khả năng:
- Trang bản địa hóa không phù hợp.
- Hreflang hoặc canonical sai.
- Mobile rendering hoặc UX có lỗi.
- Nhu cầu khu vực thay đổi.
- SERP địa phương khác biệt.
- Đối thủ địa phương tăng visibility.

Hướng xử lý:
- Tách dữ liệu theo country/device.
- Kiểm tra URL đích.
- Kiểm tra hreflang/canonical và nội dung bản địa.
- Kiểm tra trải nghiệm mobile.
- Dùng rank tracker ở cùng vị trí và thiết bị để đối chiếu.

### 12.5. Dữ liệu đo thay đổi

Khả năng:
- Search Console có data anomaly.
- Analytics đổi consent hoặc tracking.
- Query filter hoặc regex thay đổi.
- Property hoặc search type khác.
- Rank tracker đổi địa điểm hoặc thiết bị.
- URL canonical thay đổi làm dữ liệu được gán sang URL khác.

Hướng xử lý:
- Xác minh cấu hình báo cáo.
- Kiểm tra data anomalies.
- So sánh nhiều nguồn.
- Ghi nhận thay đổi phương pháp đo.
- Không gọi đó là mất traffic thật trước khi xác minh.

## 13. Quản trị tập truy vấn theo thời gian

Tập truy vấn cần có chủ sở hữu và quy tắc thay đổi. Nếu mỗi người thêm/xóa theo cảm tính, chỉ số theo dõi sẽ mất tính so sánh.

### 13.1. Cấu trúc dữ liệu đề xuất

Mỗi dòng truy vấn có thể lưu các trường:

| Trường | Ý nghĩa |
|---|---|
| query_id | ID ổn định |
| tracking_profile_id | Hồ sơ điều kiện đo: market, language, location, device và search engine |
| raw_query | Truy vấn gốc |
| normalized_query | Chuỗi chuẩn hóa |
| topic_cluster | Chủ đề/cụm |
| primary_intent | Ý định chính |
| secondary_intent | Ý định phụ nếu có |
| brand_type | Branded, non-branded, competitor |
| funnel_stage | Awareness, consideration, decision, retention |
| product_category | Danh mục/sản phẩm |
| market | Quốc gia hoặc thị trường |
| language | Ngôn ngữ |
| location | Địa điểm dùng để đo nếu có |
| device | Thiết bị |
| seasonality | Evergreen, seasonal, event |
| target_url | URL đích chính |
| priority | Mức ưu tiên |
| weight | Trọng số nội bộ |
| source | GSC, keyword tool, Trends, site search, support... |
| volume_estimate | Ước lượng và nhà cung cấp nếu có |
| first_seen | Ngày phát hiện |
| last_reviewed | Ngày rà soát |
| status | Active, discovery, paused, retired |
| owner | Người chịu trách nhiệm |
| set_version | Phiên bản tập truy vấn |

Không phải mọi hệ thống đều cần tất cả trường. Chọn schema vừa đủ để hỗ trợ phân tích, kiểm toán và cập nhật.

Nếu cùng một truy vấn được theo dõi ở nhiều thành phố hoặc thiết bị, mỗi tổ hợp điều kiện đo cần một tracking profile riêng. Có thể dùng cặp query_id + tracking_profile_id làm khóa duy nhất để không trộn các lần đo khác bối cảnh.

### 13.2. Quy tắc thêm truy vấn

Thêm vào core set khi:
- Truy vấn đại diện cho một mục tiêu chiến lược.
- Có nhu cầu hoặc bằng chứng kinh doanh phù hợp.
- Intent và trang đích đã rõ.
- Có thể đo ổn định.
- Có lý do cần theo dõi lâu dài.

Thêm vào discovery set khi:
- Truy vấn mới xuất hiện.
- Xu hướng đang tăng.
- Có câu hỏi khách hàng mới.
- Chưa xác định được trang đích hoặc giá trị dài hạn.

### 13.3. Quy tắc loại truy vấn

Chỉ loại khi:
- Sản phẩm/dịch vụ không còn thuộc phạm vi.
- Truy vấn không còn đại diện cho mục tiêu.
- Cluster đã được hợp nhất có lý do.
- Không thể đo hoặc diễn giải sau nhiều lần rà soát.
- Truy vấn là spam hoặc không liên quan.

Lưu trạng thái retired, lý do và ngày loại. Không xóa lịch sử vì cần biết tại sao chỉ số hoặc tập truy vấn thay đổi.

### 13.4. Versioning

Mỗi phiên bản cần ghi:
- Ngày hiệu lực.
- Số truy vấn thêm.
- Số truy vấn loại.
- Trọng số thay đổi.
- Quy tắc phân loại thay đổi.
- Người phê duyệt.
- Ảnh hưởng đến khả năng so sánh.

Khi thay đổi lớn, giữ song song một khoảng thời gian:
- Series cũ để so sánh lịch sử.
- Series mới theo phạm vi và trọng số mới.

Không nối hai series khác định nghĩa thành một đường xu hướng mà không có ghi chú.

## 14. Quy trình xây dựng tập truy vấn từ đầu

### Bước 1: Viết mục tiêu

Nêu rõ:
- Mục tiêu kinh doanh.
- Thị trường.
- Sản phẩm/dịch vụ.
- Khách hàng.
- Kết quả cần theo dõi.

### Bước 2: Xây query universe

Thu thập truy vấn từ:
- Search Console.
- Keyword research tools.
- Google Trends.
- Site search.
- Sales/support.
- SERP và đối thủ.
- Từ điển sản phẩm, danh mục và cách gọi địa phương.

Lưu nguồn và thời điểm lấy.

### Bước 3: Làm sạch và chuẩn hóa

- Loại dữ liệu rác.
- Giữ raw query.
- Tạo normalized query.
- Giữ dấu, mã sản phẩm, địa danh và từ phủ định khi có ý nghĩa.
- Phát hiện biến thể và trùng lặp.

### Bước 4: Phân loại

Gán:
- Brand type.
- Intent.
- Funnel stage.
- Topic cluster.
- Product/category.
- Market/language.
- Device/location nếu cần.
- Seasonality.

### Bước 5: Xác định landing page

Gán URL đích và kiểm tra:
- URL có tồn tại không?
- Có indexable không?
- Canonical có đúng không?
- Nội dung có đáp ứng intent không?
- Có nhiều URL cùng cạnh tranh không?

### Bước 6: Chọn mẫu phân tầng

- Giữ truy vấn chiến lược.
- Chọn đại diện cho từng cluster quan trọng.
- Bổ sung truy vấn thương mại và thông tin.
- Có cả head, mid-tail và long-tail.
- Giữ đại diện thị trường và thiết bị.
- Tạo discovery set cho truy vấn mới.

### Bước 7: Gán trọng số và metric

- Chọn mục tiêu của từng tầng.
- Xác định metric.
- Gán trọng số nếu cần.
- Ghi công thức visibility.
- Định nghĩa điều kiện so sánh.

### Bước 8: Thiết lập nguồn theo dõi

- Search Console cho hiệu suất thực tế.
- Rank tracker cho SERP sample.
- Trends cho nhu cầu tương đối.
- Analytics/CRM cho kết quả kinh doanh.
- Logs cho crawl kỹ thuật.

### Bước 9: Kiểm tra baseline

Lưu:
- Ngày bắt đầu.
- Query set version.
- Search type.
- Country/device/location.
- Clicks/impressions/CTR/position.
- SERP snapshot nếu có.
- Trang đích.
- Metric kinh doanh.

### Bước 10: Chạy và rà soát

- Theo dõi theo lịch.
- Kiểm tra cảnh báo.
- Điều tra cluster biến động.
- Cập nhật discovery set.
- Review core set theo quý hoặc khi chiến lược đổi.
- Lưu mọi thay đổi phiên bản.

## 15. Ví dụ tập truy vấn cho thị trường Việt Nam

Giả sử một cửa hàng thương mại điện tử bán máy lọc không khí, phục vụ khách hàng trên toàn quốc và có giao hàng tại các thành phố lớn.

Mục tiêu:
- Tăng organic clicks không thương hiệu cho danh mục máy lọc không khí.
- Tăng visibility ở truy vấn so sánh và tư vấn.
- Theo dõi truy vấn thương hiệu.
- Đánh giá nhu cầu theo thành phố và thiết bị mobile.

### 15.1. Mẫu query set

| ID | Truy vấn mẫu | Cluster | Intent | Brand type | Funnel |
|---|---|---|---|---|---|
| Q001 | My Business Shop | Brand | Navigational | Branded | Decision |
| Q002 | máy lọc không khí | Category | Commercial | Non-branded | Consideration |
| Q003 | mua máy lọc không khí | Purchase | Transactional | Non-branded | Decision |
| Q004 | máy lọc không khí giá bao nhiêu | Price | Commercial | Non-branded | Decision |
| Q005 | máy lọc không khí HEPA | Filter type | Commercial | Non-branded | Consideration |
| Q006 | máy lọc không khí cho phòng ngủ | Room use | Commercial | Non-branded | Consideration |
| Q007 | máy lọc không khí phòng 30 m2 | Room size | Commercial | Non-branded | Consideration |
| Q008 | máy lọc không khí có tốt không | Evaluation | Informational | Non-branded | Awareness |
| Q009 | cách thay lõi máy lọc không khí | Maintenance | Informational | Non-branded | Retention |
| Q010 | cửa hàng máy lọc không khí Hà Nội | Local | Local/Transactional | Non-branded | Decision |
| Q011 | máy lọc không khí cho nhà có thú cưng | Pet household | Commercial | Non-branded | Consideration |
| Q012 | máy lọc không khí mùa nồm | Seasonal | Informational/Commercial | Non-branded | Awareness |

Đây là mẫu minh họa để thiết kế cấu trúc. Trước khi đưa vào core set, cần kiểm tra truy vấn thực tế, SERP, khả năng phục vụ và dữ liệu nhu cầu.

### 15.2. Chọn vị trí rank tracking

Với Q010:
- Market: Việt Nam.
- Location: Hà Nội.
- Device: Mobile.
- Language: Vietnamese.
- Search engine: Google.
- SERP feature cần ghi riêng: Local pack và organic results.

Với Q002:
- Có thể theo dõi ở phạm vi quốc gia.
- Nếu khách hàng chủ yếu dùng mobile, đặt mobile là điều kiện chính.
- Có thể thêm desktop làm phân khúc phụ nếu có quyết định kinh doanh liên quan.

Không lấy vị trí ở Hà Nội để đại diện cho toàn bộ Việt Nam.

### 15.3. Phân tích một thay đổi

Giả sử Q002 có impressions ổn định nhưng clicks giảm:
1. Kiểm tra CTR và average position trong Search Console.
2. So sánh query mix và page đích.
3. Kiểm tra SERP trên cùng thiết bị/vị trí.
4. Xem Trends để biết nhu cầu chung có thay đổi không.
5. Xem đối thủ và SERP features.
6. Kiểm tra title/snippet, canonical và trạng thái index.
7. Ghi kết luận và hành động.

Nếu Trends cũng giảm tương tự, có thể nhu cầu đang giảm. Nếu Trends ổn định nhưng rank tracker và vị trí GSC giảm, cần điều tra visibility. Nếu impressions ổn định nhưng CTR giảm, kiểm tra snippet và SERP.

## 16. Các lỗi thường gặp khi xây query set

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ theo dõi head terms | Bỏ qua long-tail và intent cụ thể | Phân tầng head/mid/long-tail |
| Chỉ chọn từ khóa đang xếp hạng | Thiên lệch về kết quả tốt hiện tại | Giữ truy vấn chiến lược chưa có visibility |
| Trộn brand và non-brand | Không biết tăng trưởng đến từ đâu | Tách nhóm thương hiệu |
| Gom theo từ giống nhau | Gộp các intent khác nhau | Kiểm tra SERP và landing page |
| Chọn quá nhiều biến thể | Tăng chi phí và làm lệch trọng số | Cluster và chọn đại diện |
| Dùng volume ước lượng như dữ liệu chính xác | Ưu tiên sai | Lưu nguồn, ngày và độ tin cậy |
| Coi Trends là search volume | Diễn giải sai nhu cầu | Dùng chỉ số Trends theo tính chất tương đối |
| Coi rank tracker là vị trí của mọi người | Báo cáo sai bối cảnh | Ghi rõ location, device, time |
| Thay query set liên tục | Mất khả năng so sánh | Versioning và core set ổn định |
| Chỉ nhìn visibility | Bỏ qua traffic và conversion | Ghép GSC, analytics và CRM |
| Bỏ qua canonical | Gán dữ liệu sai URL | Kiểm tra URL canonical |
| Cảnh báo theo phần trăm trên mẫu nhỏ | Nhiều false alarms | Dùng ngưỡng tuyệt đối và tối thiểu dữ liệu |

## 17. Checklist đánh giá tập truy vấn

### Mục tiêu và phạm vi
- [ ] Có mục tiêu kinh doanh rõ.
- [ ] Có thị trường, quốc gia và ngôn ngữ.
- [ ] Có danh mục/sản phẩm/dịch vụ ưu tiên.
- [ ] Truy vấn phù hợp với khả năng phục vụ.

### Phân loại
- [ ] Branded và non-branded được tách.
- [ ] Có intent và funnel stage.
- [ ] Có topic cluster.
- [ ] Có head, mid-tail và long-tail.
- [ ] Có nhãn địa lý, thiết bị và mùa vụ khi cần.
- [ ] Có URL đích cho cluster quan trọng.

### Chọn mẫu
- [ ] Có đại diện cho mỗi phân khúc chiến lược.
- [ ] Không chỉ chọn truy vấn volume cao.
- [ ] Không chỉ chọn truy vấn đang xếp hạng tốt.
- [ ] Có truy vấn thương mại và thông tin.
- [ ] Có danh sách core, coverage và discovery.
- [ ] Có tiêu chí thêm/xóa và lý do.

### Dữ liệu và metric
- [ ] Ghi nguồn và ngày lấy dữ liệu.
- [ ] Phân biệt Search Console, rank tracker và Trends.
- [ ] Hiểu query anonymization và row limits.
- [ ] Ghi điều kiện location/device/language.
- [ ] Có metric visibility và traffic.
- [ ] Có metric kinh doanh khi phù hợp.
- [ ] Trọng số và công thức được lưu version.

### Quản trị
- [ ] Có owner.
- [ ] Có lịch review.
- [ ] Có version.
- [ ] Có annotations.
- [ ] Có ngưỡng cảnh báo theo baseline.
- [ ] Có quy trình điều tra trước khi sửa.
- [ ] Có lịch sử truy vấn đã retired.

## 18. Bài tập tự kiểm tra

Một website bán thiết bị gia dụng tại Việt Nam muốn xây tập truy vấn theo dõi cho danh mục máy lọc không khí. Website bán hàng toàn quốc, có cửa hàng tại Hà Nội và TP.HCM, phần lớn khách truy cập dùng mobile. Đội SEO có dữ liệu Search Console 6 tháng, Google Trends và dữ liệu tìm kiếm nội bộ.

Các truy vấn thô thu thập được:

| ID | Truy vấn |
|---|---|
| A | máy lọc không khí |
| B | mua máy lọc không khí |
| C | máy lọc không khí cho phòng ngủ |
| D | may loc khong khi phong ngu |
| E | máy lọc không khí có tốt không |
| F | cách thay lõi máy lọc không khí |
| G | cửa hàng máy lọc không khí Hà Nội |
| H | My Business Shop |
| I | máy lọc không khí giá rẻ |
| J | máy lọc không khí cho nhà có mèo |
| K | máy lọc không khí mùa nồm |
| L | cách sửa điện thoại iPhone |

**Yêu cầu:**
1. Chia truy vấn thành branded, non-branded và không liên quan.
2. Gán intent và funnel stage cho các truy vấn phù hợp.
3. Xác định truy vấn nào có thể gom cùng cluster và truy vấn nào cần giữ riêng.
4. Chọn một core set đại diện gồm ít nhất sáu truy vấn.
5. Nêu truy vấn nào nên nằm trong discovery set và lý do.
6. Xác định điều kiện rank tracking cho truy vấn địa phương G.
7. Chọn nguồn dữ liệu phù hợp cho từng mục tiêu: traffic thực tế, vị trí SERP, nhu cầu thị trường và hành vi tìm kiếm nội bộ.
8. Đề xuất một công thức visibility index có trọng số và nêu giới hạn của nó.
9. Đề xuất lịch theo dõi và một cảnh báo có ngưỡng tối thiểu dữ liệu.
10. Giải thích vì sao không thể dùng danh sách query trong Search Console như toàn bộ nhu cầu của thị trường.

**Gợi ý tự đối chiếu:**
- H và các biến thể thương hiệu thuộc branded.
- A, B, C, D, E, F, G, I, J, K thuộc non-branded nếu không có thương hiệu.
- L không liên quan đến danh mục đang theo dõi.
- C và D có thể cùng cluster nếu intent/SERP tương đương; vẫn giữ raw query và normalized query.
- A đại diện danh mục rộng; B và I thể hiện nhu cầu giao dịch/giá; C và J thể hiện bối cảnh sử dụng; E là informational; F là hỗ trợ sau mua; G là local; K là seasonal.
- G cần cố định địa điểm Hà Nội, thiết bị, ngôn ngữ và loại kết quả cần đo.
- Search Console đo hiệu suất thực tế; rank tracker đo vị trí trong mẫu SERP; Trends đo quan tâm tương đối; site search cho biết khách trên website đang tìm gì.
- Visibility index cần công thức, trọng số và version cố định; không phải market share hay traffic.
- Query table của Search Console không đầy đủ do truy vấn ẩn và giới hạn dòng; kết hợp thêm nguồn khác.

### Câu hỏi củng cố

**Câu 1.** Tập truy vấn theo dõi đại diện là gì?

**Gợi ý trả lời:** Là mẫu truy vấn có cấu trúc được chọn theo mục tiêu và phân khúc thị trường để theo dõi ổn định, không phải toàn bộ truy vấn người dùng có thể tìm.

**Câu 2.** Vì sao cần tách branded và non-branded?

**Gợi ý trả lời:** Hai nhóm phản ánh nhu cầu khác nhau. Branded cho biết nhu cầu đã biết thương hiệu; non-branded cho biết khả năng tiếp cận nhu cầu rộng hơn.

**Câu 3.** Vì sao không gom truy vấn chỉ dựa trên từ giống nhau?

**Gợi ý trả lời:** Vì ý định và loại SERP có thể khác. Cần xem nhu cầu và trang đích phù hợp.

**Câu 4.** Search Console có cho biết toàn bộ truy vấn của thị trường không?

**Gợi ý trả lời:** Không. Nó chỉ hiển thị truy vấn dẫn đến property và còn có truy vấn ẩn, giới hạn dòng cùng các cách tổng hợp dữ liệu.

**Câu 5.** Google Trends đo search volume tuyệt đối không?

**Gợi ý trả lời:** Không. Trends cung cấp chỉ số quan tâm tương đối được chuẩn hóa theo thời gian, địa điểm và phạm vi lựa chọn.

**Câu 6.** Rank tracker có thể đại diện cho thứ hạng của mọi người dùng không?

**Gợi ý trả lời:** Không. Nó đo SERP theo điều kiện cụ thể như vị trí, thiết bị, ngôn ngữ và thời điểm.

**Câu 7.** Vì sao cần giữ core set ổn định?

**Gợi ý trả lời:** Để so sánh xu hướng qua thời gian. Thêm/xóa truy vấn hoặc đổi trọng số có thể làm chỉ số thay đổi dù visibility thực tế không đổi.

**Câu 8.** Visibility Index có phải market share không?

**Gợi ý trả lời:** Không. Đây là chỉ số nội bộ dựa trên mẫu truy vấn và quy tắc tính điểm đã chọn.

## 19. Nguồn tham khảo

- **Google Search Central – Debugging drops in Google Search traffic:** https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops — dùng Search Console Performance và Google Trends để phân biệt thay đổi traffic do ranking, nhu cầu, mùa vụ, SERP hoặc dữ liệu.
- **Google Search Central – Get started with Google Trends:** https://developers.google.com/search/docs/monitor-debug/trends-start — dùng Trends để hiểu nhu cầu, khác biệt giữa thị trường và mùa vụ; dữ liệu là mẫu truy vấn tổng hợp, ẩn danh và chuẩn hóa.
- **Google Search Console Help – Performance report (Search results): Dimensions and data groupings:** https://support.google.com/webmasters/answer/17011259 — query, page, country, device và giới hạn truy vấn ẩn/dữ liệu bị cắt.
- **Google Search Console Help – Performance report (Search results): Troubleshooting data discrepancies:** https://support.google.com/webmasters/answer/17010575 — khác biệt chart/table, giới hạn 1.000 dòng và cách tổng hợp.
- **Google Search Central – A deep dive into Search Console performance data filtering and limits:** https://developers.google.com/search/blog/2022/10/performance-data-deep-dive — quyền riêng tư, query anonymization, row limits và dữ liệu export.
- **Google Trends Help – Compare search terms and topics:** https://support.google.com/trends/answer/17309543 — khác biệt giữa search term cụ thể và topic được Google nhóm.
- **Google Trends Help – Explore results by region:** https://support.google.com/trends/answer/4355212 — mức quan tâm theo khu vực và cách diễn giải dữ liệu tương đối.

Tài liệu Google giải thích cách đọc dữ liệu hiệu suất tìm kiếm, phân tích biến động traffic và dùng Trends để hiểu thị trường. Khi áp dụng, hãy ghi rõ phạm vi property, search type, thời gian, quốc gia, thiết bị và phiên bản query set để bảo đảm so sánh có ý nghĩa.

## Kết luận

Tập truy vấn đại diện bắt đầu từ mục tiêu kinh doanh và thị trường, sau đó phân tầng theo thương hiệu, ý định, hành trình, chủ đề, sản phẩm, địa lý, thiết bị và mùa vụ. Kết hợp Search Console, keyword tools, Trends, site search, khách hàng và SERP để tạo query universe; chuẩn hóa nhưng giữ khác biệt có ý nghĩa; chọn mẫu phân tầng gồm core, coverage và discovery set. Gán trọng số và chỉ số visibility với công thức ổn định, đồng thời hiểu rằng đây không phải search volume, traffic hay market share. Search Console đo hiệu suất thực tế của website, rank tracker đo một mẫu SERP cố định, Trends phản ánh nhu cầu tương đối và analytics/CRM đo kết quả kinh doanh. Quản trị query set bằng owner, version, lịch review, annotations và cảnh báo dựa trên baseline để theo dõi dài hạn mà không làm mất tính so sánh.

