# Đọc lưới thứ hạng địa phương theo vị trí người tìm và giới hạn của phạm vi lấy mẫu

Một doanh nghiệp có thể xuất hiện ở vị trí đầu trong Google Maps khi chủ cửa hàng tự tìm tại địa chỉ của mình, nhưng lại đứng thấp hơn hoặc không xuất hiện khi khách hàng tìm từ khu vực cách đó vài kilomet. Đây không nhất thiết là lỗi theo dõi. Kết quả tìm kiếm địa phương thay đổi theo vị trí người tìm, truy vấn và bối cảnh tìm kiếm.

Lưới thứ hạng địa phương (local rank grid hoặc geo-grid) giúp quan sát sự khác biệt đó bằng cách chạy cùng một truy vấn tại nhiều tọa độ trên bản đồ. Mỗi điểm đại diện cho một vị trí tìm kiếm được chọn trong phạm vi nghiên cứu. Kết quả cho biết hồ sơ doanh nghiệp xuất hiện ở đâu, ở vị trí nào và vùng nào có độ phủ tốt hoặc yếu trong mẫu đã đo.

Tuy nhiên, geo-grid chỉ là phương pháp lấy mẫu của công cụ theo dõi bên thứ ba. Nó không phải báo cáo thứ hạng chính thức của Google, không mô tả mọi vị trí mà khách hàng có thể tìm kiếm và không tạo ra một thứ hạng duy nhất cho cả thành phố. Muốn diễn giải đúng, cần giữ cố định truy vấn, bề mặt tìm kiếm, tọa độ, thiết bị, ngôn ngữ, thời điểm và độ sâu kết quả; đồng thời hiểu các điểm được chọn đại diện cho khu vực nào và điểm nào không nằm trong mẫu.

Bài học này thuộc chương **SEO địa phương** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn thiết kế và đọc geo-grid, hiểu tác động của vị trí người tìm, lựa chọn bán kính và khoảng cách điểm, tính độ phủ top 3/top 10, diễn giải vị trí trung bình và kết quả ngoài phạm vi đo, nhận diện sai lệch lấy mẫu, so sánh các lần quét và biến bản đồ thành quyết định SEO có thể kiểm chứng.

## 1. Lưới thứ hạng địa phương là gì?

Geo-grid là một tập hợp các điểm tọa độ được bố trí trên bản đồ quanh một khu vực quan tâm. Công cụ theo dõi gửi một truy vấn tìm kiếm tại từng điểm và ghi nhận vị trí của doanh nghiệp trong tập kết quả được công cụ quan sát.

Ví dụ, một cửa hàng sửa điện thoại muốn hiểu khả năng hiển thị cho truy vấn “sửa điện thoại” trong khu vực phục vụ. Thay vì chỉ tìm một lần tại cửa hàng, người làm SEO chọn một tâm lưới và bố trí nhiều điểm xung quanh. Mỗi điểm cho biết hồ sơ doanh nghiệp có xuất hiện trong phạm vi kết quả được theo dõi hay không.

### Một điểm trên lưới đại diện cho điều gì?

Một điểm là một quan sát với bộ điều kiện xác định:

- Từ khóa hoặc truy vấn.
- Vĩ độ và kinh độ được dùng làm vị trí tìm kiếm.
- Bề mặt tìm kiếm được đo, ví dụ Google Maps hoặc local pack trên Google Search.
- Ngôn ngữ và thiết bị theo cấu hình công cụ.
- Ngày, giờ hoặc thời điểm chạy.
- Độ sâu kết quả mà công cụ thu thập.
- Danh tính Business Profile được đối chiếu.
- Nhà cung cấp công cụ và phương thức mô phỏng vị trí.

Nếu thiếu các thông tin này, rất khó biết hai điểm hoặc hai lần quét có thể so sánh trực tiếp hay không.

### Geo-grid trả lời câu hỏi nào?

- Doanh nghiệp xuất hiện ở những khu vực nào cho một truy vấn cụ thể?
- Vùng nào có nhiều điểm nằm trong top 3 hoặc top 10?
- Độ phủ thay đổi ra sao khi đi xa khỏi địa chỉ doanh nghiệp?
- Đối thủ nào xuất hiện tại những khu vực doanh nghiệp đang yếu?
- Sau khi cập nhật hồ sơ hoặc landing page địa phương, mẫu quan sát có thay đổi không?
- Khu vực nào đáng ưu tiên nghiên cứu thêm về nhu cầu và khả năng phục vụ?

### Geo-grid không trả lời điều gì?

- Không cho biết chính xác mọi khách hàng trong khu vực nhìn thấy kết quả nào.
- Không xác định một thứ hạng duy nhất cho cả thành phố.
- Không chứng minh nguyên nhân của thay đổi thứ hạng.
- Không đo trực tiếp số cuộc gọi, lượt ghé cửa hàng hoặc doanh thu.
- Không thay thế Google Business Profile Performance, Search Console, GA4 hoặc CRM.
- Không chứng minh một doanh nghiệp có thể phục vụ mọi điểm trên bản đồ.

## 2. Vì sao thứ hạng địa phương thay đổi theo vị trí người tìm?

Google cho biết kết quả địa phương chủ yếu dựa trên ba nhóm yếu tố: **mức độ liên quan (relevance), khoảng cách (distance) và độ nổi bật (prominence)**. Khoảng cách được xét từ vị trí người tìm đến doanh nghiệp hoặc vị trí mà truy vấn chỉ định. Nếu người tìm không chia sẻ vị trí, Google dùng thông tin vị trí mà hệ thống có thể ước tính. [Google Business Profile: Tips to improve your local ranking](https://support.google.com/business/answer/7091)

### Relevance – mức độ liên quan

Mức độ liên quan phản ánh Business Profile phù hợp với nhu cầu trong truy vấn đến đâu.

Ví dụ:

- Truy vấn “sửa điện thoại” cần hồ sơ phù hợp với dịch vụ sửa chữa.
- Truy vấn “thay pin iPhone” cần doanh nghiệp thể hiện dịch vụ thay pin và khả năng xử lý thiết bị tương ứng.
- Truy vấn “cửa hàng điện thoại” có thể ưu tiên loại hình kinh doanh bán lẻ hơn một đơn vị chỉ nhận sửa chữa.

Một doanh nghiệp gần điểm tìm kiếm nhưng không phù hợp dịch vụ vẫn có thể xếp sau một doanh nghiệp ở xa hơn nhưng phù hợp hơn.

### Distance – khoảng cách

Khoảng cách là yếu tố làm cho kết quả thay đổi trên bản đồ. Khi người tìm dịch chuyển, các doanh nghiệp ở gần vị trí mới có thể trở nên phù hợp hơn về mặt địa lý.

Điều này giải thích vì sao một cửa hàng có thể:

- Có độ phủ tốt quanh địa chỉ.
- Mất dần vị trí khi ra xa.
- Không xuất hiện ở một số khu vực ngoài phạm vi thuận tiện.
- Có thứ hạng khác nhau giữa các khu dân cư trong cùng một quận.

Không có một bán kính cố định áp dụng cho mọi ngành. Khoảng cách mà người dùng chấp nhận với quán cà phê, phòng khám, gara ô tô hoặc dịch vụ sửa chữa tại nhà có thể rất khác nhau.

### Prominence – độ nổi bật

Độ nổi bật phản ánh mức độ được biết đến của doanh nghiệp. Google nêu các ví dụ như thông tin về doanh nghiệp trên web và đánh giá của khách hàng trong tài liệu hướng dẫn Business Profile.

Geo-grid không đo trực tiếp độ nổi bật. Nếu doanh nghiệp yếu ở nhiều điểm, bản đồ chỉ cho thấy phạm vi xuất hiện thấp; muốn hiểu nguyên nhân phải xem thêm hồ sơ, đánh giá, nội dung website, liên kết và các tín hiệu khác.

### Không tự suy ra trọng số của ba yếu tố

Google không công bố công thức hoặc trọng số chi tiết cho các yếu tố xếp hạng địa phương. Không thể nhìn một bản đồ rồi kết luận “khoảng cách chiếm 60%” hoặc “review chiếm 30%”. Hãy dùng relevance, distance và prominence như khung chẩn đoán, không như công thức tính thứ hạng.

## 3. Vị trí người tìm không chỉ là tên thành phố

Cụm từ “tìm kiếm tại TP.HCM” quá rộng nếu mục tiêu là hiểu sự khác nhau giữa các khu vực nhỏ. Người tìm ở gần cửa hàng, ở đầu bên kia quận hoặc ở khu dân cư khác có thể nhận được các kết quả khác nhau.

Google có thể ước tính vị trí từ nhiều nguồn, tùy khả năng và cài đặt, chẳng hạn vị trí thiết bị, địa chỉ nhà/cơ quan trong tài khoản, IP hoặc hoạt động tìm kiếm trước đó. Google cũng nêu rằng vị trí, ngôn ngữ, thiết bị, thời gian và ngữ cảnh có thể khiến kết quả khác nhau. [Google Search Help: Understand and manage your location](https://support.google.com/websearch/answer/179386) · [Why your Google Search results differ from others](https://support.google.com/websearch/answer/12412910)

### Các lớp vị trí cần phân biệt

- **Địa chỉ doanh nghiệp:** địa chỉ thực tế được khai báo trên Business Profile.
- **Tâm lưới:** điểm tham chiếu dùng để bố trí các điểm lấy mẫu.
- **Điểm tìm kiếm:** tọa độ giả định mà công cụ dùng cho từng quan sát.
- **Vị trí thực của người dùng:** nơi khách hàng thật đang tìm kiếm; công cụ geo-grid không thể đại diện đầy đủ cho mọi người dùng.
- **Khu vực phục vụ:** khu vực doanh nghiệp có thể cung cấp dịch vụ theo mô hình hoạt động thực tế.

Không được coi tâm lưới là vị trí duy nhất của khách hàng. Cũng không nên nhầm khu vực phục vụ do doanh nghiệp khai báo với một lời bảo đảm rằng doanh nghiệp sẽ xếp hạng đồng đều tại tất cả điểm trong vùng đó.

### Truy vấn có địa danh và truy vấn “gần tôi”

Hai truy vấn có thể thể hiện ngữ cảnh khác nhau:

~~~text
sửa điện thoại
sửa điện thoại gần tôi
sửa điện thoại quận 3
thay pin iPhone
thay pin iPhone tại quận 3
~~~

Truy vấn có địa danh đưa thêm ngữ cảnh khu vực vào câu hỏi. Truy vấn “gần tôi” phụ thuộc vào vị trí mà Google nhận diện cho người tìm. Khi đo, cần giữ nguyên cách viết truy vấn và không gộp các biến thể thành một từ khóa duy nhất.

## 4. Phân biệt các bề mặt tìm kiếm địa phương

Một doanh nghiệp có thể xuất hiện trong nhiều bề mặt:

- Local pack trên trang kết quả Google Search.
- Google Maps.
- Local Finder hoặc danh sách kết quả bản đồ mở rộng.
- Kết quả organic website thông thường.
- Các module hoặc tính năng tìm kiếm địa phương khác.

Các bề mặt này có giao diện và tập kết quả khác nhau. Vị trí số 2 trên Google Maps không nhất thiết tương đương vị trí số 2 trong local pack trên Google Search.

### Chọn đúng bề mặt cho câu hỏi

| Bề mặt | Câu hỏi phù hợp |
|---|---|
| Google Maps | Hồ sơ xuất hiện thế nào trong trải nghiệm tìm địa điểm trên Maps? |
| Local pack trên Search | Hồ sơ xuất hiện thế nào trong khối kết quả địa phương của Search? |
| Local Finder | Danh sách địa phương mở rộng hiển thị doanh nghiệp ở đâu? |
| Organic website results | Trang website xếp hạng thế nào trong kết quả web thông thường? |

Không trộn thứ hạng Maps với thứ hạng organic website vào cùng một cột “Google rank”. Nếu công cụ chỉ hỗ trợ một bề mặt, hãy ghi rõ bề mặt đó trong báo cáo.

## 5. Chọn truy vấn trước khi thiết kế lưới

Mỗi geo-grid nên đo một truy vấn hoặc một nhóm truy vấn được xác định rõ. Nếu chạy quá nhiều truy vấn không cùng ý định, bản đồ sẽ khó diễn giải.

### Các nhóm truy vấn địa phương

| Nhóm truy vấn | Ví dụ | Mục đích |
|---|---|---|
| Từ khóa thương hiệu | cửa hàng ABC | Đo khả năng tìm thấy thương hiệu |
| Dịch vụ chính | sửa điện thoại | Đo độ phủ cho dịch vụ cốt lõi |
| Dịch vụ cụ thể | thay pin iPhone | Đo nhu cầu dịch vụ chuyên biệt |
| Danh mục địa phương | cửa hàng điện thoại | Đo khả năng xuất hiện theo loại hình |
| Truy vấn có địa danh | sửa điện thoại quận 3 | Đo nhu cầu gắn với địa bàn |
| Truy vấn “gần tôi” | sửa điện thoại gần tôi | Đo kết quả theo vị trí tìm kiếm giả định |

### Không gộp từ khóa thương hiệu và không thương hiệu

Tìm kiếm tên cửa hàng thường có ý định điều hướng rõ. Tìm kiếm một dịch vụ chung là truy vấn khám phá, nơi người dùng có thể chưa biết doanh nghiệp.

Nếu gộp hai loại, mức độ hiển thị thương hiệu có thể làm kết quả tổng thể trông tốt hơn khả năng thu hút khách hàng mới.

### Chọn truy vấn theo dịch vụ thực tế

Chỉ đo các dịch vụ doanh nghiệp thật sự cung cấp. Không theo dõi “nha khoa trẻ em” nếu cơ sở không tiếp nhận trẻ em, hoặc “sửa máy lạnh tại nhà” nếu doanh nghiệp chỉ nhận máy tại cửa hàng.

Điều này giúp tránh tối ưu một vùng hiển thị không thể chuyển thành khách hàng phù hợp.

### Mỗi truy vấn là một phép đo riêng

Ví dụ, cùng một grid 5×5 có thể chạy hai lần:

- “sửa điện thoại”.
- “thay pin iPhone”.

Kết quả phải được lưu thành hai quan sát riêng. Không lấy điểm tốt của truy vấn này bù cho điểm yếu của truy vấn kia.

## 6. Thiết kế lưới: tâm, bán kính, số điểm và khoảng cách

Một lưới cần mô tả rõ phạm vi địa lý và mật độ lấy mẫu. Các công cụ thường cho phép chọn tâm, bán kính, số hàng/cột hoặc khoảng cách giữa các điểm. Đây là lựa chọn phương pháp đo của người dùng và nhà cung cấp, không phải chuẩn lưới do Google quy định.

### Tâm lưới

Tâm có thể được chọn theo:

- Địa chỉ cửa hàng.
- Trung tâm khu vực kinh doanh.
- Khu vực tập trung khách hàng hiện tại.
- Khu vực muốn mở rộng.
- Một khu vực địa lý cụ thể cần nghiên cứu.

Nếu mục tiêu là đo độ phủ quanh cửa hàng, tâm tại địa chỉ cửa hàng thường dễ diễn giải. Nếu mục tiêu là kiểm tra một vùng thị trường rộng, cần giải thích vì sao chọn tâm đó và nó đại diện cho vùng nào.

### Bán kính

Bán kính xác định phạm vi bên ngoài của lưới. Chọn bán kính dựa trên:

- Khoảng cách khách hàng thường di chuyển.
- Loại dịch vụ và mức độ khẩn cấp.
- Địa hình, sông, cầu, đường cao tốc và ranh giới khu vực.
- Mật độ dân cư và phân bố nhu cầu.
- Phạm vi doanh nghiệp thực sự phục vụ.

Không chọn bán kính quá rộng chỉ để tạo bản đồ nhiều màu. Một lưới bao phủ cả khu vực doanh nghiệp không thể phục vụ sẽ làm loãng tín hiệu và dễ dẫn đến quyết định sai.

### Số điểm và mật độ

Lưới 3×3 có 9 điểm; lưới 5×5 có 25 điểm; lưới 7×7 có 49 điểm. Số điểm lớn hơn tạo quan sát dày hơn trong vùng được chọn, nhưng không tự động làm kết quả chính xác hơn nếu các điểm không đại diện cho nơi có khách hàng.

| Thiết kế | Số điểm | Khi nào cân nhắc |
|---|---:|---|
| 3×3 | 9 | Khảo sát nhanh một vùng nhỏ |
| 5×5 | 25 | Theo dõi định kỳ với độ phân giải vừa phải |
| 7×7 | 49 | Nghiên cứu vùng rộng hoặc cần nhiều điểm hơn |
| 9×9 | 81 | Chỉ khi có lý do rõ về độ phân giải và ngân sách đo |

Đây là ví dụ về số lượng điểm theo kích thước lưới, không phải khuyến nghị chính thức của Google hay ngưỡng tối ưu cho mọi ngành.

### Khoảng cách giữa các điểm

Nếu bán kính tăng nhưng số hàng/cột giữ nguyên, khoảng cách giữa các điểm sẽ lớn hơn. Nếu muốn quan sát khu vực nhỏ hơn, có thể tăng mật độ điểm hoặc thu hẹp phạm vi.

Không nên diễn giải một vùng không có điểm đo như vùng có thứ hạng kém. Đơn giản là vùng đó chưa được lấy mẫu.

### Chọn thiết kế theo câu hỏi

- Muốn hiểu độ phủ quanh cửa hàng: dùng lưới tập trung quanh địa chỉ.
- Muốn so sánh hai khu dân cư: có thể thiết kế hai vùng quan sát riêng.
- Muốn theo dõi khu vực rộng: chọn bán kính và số điểm phù hợp với mật độ địa lý.
- Muốn kiểm tra một dịch vụ có phạm vi hẹp: thu hẹp vùng vào nơi khách hàng có khả năng tìm và sử dụng dịch vụ.

## 7. Điểm lưới phải đại diện cho khu vực có ý nghĩa

Một lưới đều về mặt hình học không nhất thiết đều về nhu cầu khách hàng.

Ví dụ, một grid 5×5 có thể chứa:

- Khu dân cư đông đúc.
- Khu công nghiệp.
- Công viên hoặc hồ.
- Sông hoặc vùng mặt nước.
- Đường cao tốc.
- Khu vực ít người sinh sống.
- Khu vực doanh nghiệp không phục vụ.

Nếu tất cả 25 điểm được tính trọng số ngang nhau, các vùng ít khách hàng có thể ảnh hưởng nhiều đến kết quả tổng hợp.

### Lấy mẫu theo mục tiêu nghiên cứu

Có thể chọn một trong các cách:

1. **Lưới đều:** phù hợp để quan sát phân bố không gian một cách nhất quán.
2. **Lưới theo khu dân cư:** ưu tiên điểm gần nơi có khách hàng tiềm năng.
3. **Lưới theo vùng phục vụ:** tập trung vào các khu vực doanh nghiệp có thể phục vụ.
4. **Lưới theo nhu cầu:** chọn vùng dựa trên dữ liệu khách hàng, cuộc gọi hoặc đơn hàng.
5. **Lưới kết hợp:** giữ một grid chuẩn để so sánh theo thời gian và bổ sung các điểm nghiên cứu riêng.

Không thay đổi điểm lưới mỗi lần chạy chỉ để có màu sắc đẹp hơn. Nếu thiết kế mẫu thay đổi, phải ghi nhận đó là một phiên bản đo khác.

### Điểm không hợp lệ và điểm không tìm thấy doanh nghiệp

Cần phân biệt:

- **Điểm không hợp lệ:** công cụ không thể lấy kết quả, tọa độ lỗi, lỗi dịch vụ hoặc điểm nằm ngoài vùng có thể đo theo cấu hình.
- **Điểm hợp lệ nhưng doanh nghiệp không xuất hiện trong top N:** đây là một quan sát có giá trị; doanh nghiệp không được tìm thấy trong độ sâu đã theo dõi.
- **Điểm không có kết quả địa phương:** truy vấn tại điểm đó có thể không kích hoạt bề mặt địa phương hoặc công cụ không trả được local result.

Không tự loại các điểm không có thứ hạng khỏi mẫu mà không nêu lý do. Việc loại bỏ có thể làm tỷ lệ phủ trông cao hơn thực tế.

## 8. Định nghĩa thứ hạng và độ sâu theo dõi

Một công cụ có thể chỉ ghi nhận top 3, top 10, top 20 hoặc một độ sâu khác. Vì vậy, “không xuất hiện” phải luôn được hiểu theo giới hạn của lần đo.

### Ví dụ

Nếu công cụ theo dõi top 20:

- Vị trí 1–3: xuất hiện trong top 3.
- Vị trí 4–10: xuất hiện trong top 10 nhưng ngoài top 3.
- Vị trí 11–20: xuất hiện trong phạm vi đo nhưng ngoài top 10.
- Không tìm thấy trong top 20: ngoài phạm vi kết quả đã theo dõi.

Không thể kết luận doanh nghiệp đứng vị trí 21 nếu công cụ chỉ kiểm tra top 20. Có thể doanh nghiệp đứng thấp hơn, không được trả về hoặc không xuất hiện trong tập kết quả tại thời điểm đó.

### Ghi rõ giới hạn N

Báo cáo cần ghi:

~~~text
Surface: Google Maps
Tracked depth: Top 20
Not found: Không xuất hiện trong 20 kết quả được theo dõi
~~~

Nếu một lần chạy theo dõi top 10 và lần sau theo dõi top 20, không so sánh tỷ lệ “not found” như cùng một thước đo.

### Không gán số 0 cho điểm không tìm thấy

Rank 0 có thể bị hiểu là vị trí tốt nhất hoặc dữ liệu thiếu tùy công cụ. Nên dùng nhãn rõ như:

- Not found in top 20.
- Outside tracked depth.
- No local result returned.
- Invalid point.

Khi xuất dữ liệu, giữ trạng thái riêng thay vì ép mọi trường hợp thành một số thứ hạng.

## 9. Các chỉ số chính để đọc geo-grid

Không nên chỉ nhìn màu hoặc vị trí trung bình. Cần ít nhất một chỉ số độ phủ, phân bố vị trí và tỷ lệ điểm không tìm thấy.

### Top 3 coverage

Tỷ lệ điểm hợp lệ mà doanh nghiệp xuất hiện trong top 3:

~~~text
Top 3 coverage (%)
= Số điểm hợp lệ có rank từ 1 đến 3
  / Tổng số điểm hợp lệ × 100%
~~~

### Top 10 coverage

~~~text
Top 10 coverage (%)
= Số điểm hợp lệ có rank từ 1 đến 10
  / Tổng số điểm hợp lệ × 100%
~~~

### Found within tracked depth

~~~text
Found coverage (%)
= Số điểm hợp lệ có rank trong độ sâu theo dõi
  / Tổng số điểm hợp lệ × 100%
~~~

### Not found rate

~~~text
Not found rate (%)
= Số điểm hợp lệ không tìm thấy doanh nghiệp trong top N
  / Tổng số điểm hợp lệ × 100%
~~~

### Average rank among found points

~~~text
Average rank (found points)
= Tổng thứ hạng của các điểm có rank
  / Số điểm có rank
~~~

Chỉ số này mô tả vị trí trung bình trong các điểm tìm thấy doanh nghiệp. Nó có thiên lệch nếu bỏ qua các điểm không tìm thấy: một doanh nghiệp chỉ xuất hiện ở vài điểm rất tốt vẫn có thể có average rank đẹp.

### Weighted coverage

Nếu các điểm có trọng số khác nhau theo dân số, khách hàng hoặc nhu cầu, có thể tính:

~~~text
Weighted top 3 coverage (%)
= Tổng trọng số của các điểm có rank 1–3
  / Tổng trọng số của tất cả điểm hợp lệ × 100%
~~~

Trọng số phải có nguồn và cách xác định rõ. Không gán trọng số tùy ý chỉ để làm chỉ số tăng.

### Rank distribution

Báo cáo tỷ lệ điểm theo nhóm:

- Top 3.
- 4–10.
- 11–20.
- Không tìm thấy trong top 20.
- Điểm không hợp lệ (báo riêng, không tính như không tìm thấy).

Phân bố cho biết doanh nghiệp đang mạnh ở mức nào và bao nhiêu điểm chưa được phủ.

## 10. Ví dụ tính độ phủ của một lưới 5×5

Giả sử một cửa hàng sửa điện thoại theo dõi truy vấn “sửa điện thoại” trên Google Maps bằng lưới 5×5. Tất cả 25 điểm đều hợp lệ; công cụ ghi nhận top 20.

Kết quả mẫu:

| Nhóm thứ hạng | Số điểm | Tỷ lệ |
|---|---:|---:|
| Top 3 | 8 | 32% |
| Vị trí 4–10 | 7 | 28% |
| Vị trí 11–20 | 5 | 20% |
| Không tìm thấy trong top 20 | 5 | 20% |
| Tổng | 25 | 100% |

### Tính top 3 coverage

~~~text
Top 3 coverage
= 8 / 25 × 100%
= 32%
~~~

### Tính top 10 coverage

~~~text
Top 10 coverage
= (8 + 7) / 25 × 100%
= 60%
~~~

### Tính found coverage trong top 20

~~~text
Found coverage
= (8 + 7 + 5) / 25 × 100%
= 80%
~~~

### Tính not found rate

~~~text
Not found rate
= 5 / 25 × 100%
= 20%
~~~

### Tính average rank trong các điểm tìm thấy

Giả sử các thứ hạng thực tế là:

- Top 3: 1, 2, 3, 2, 3, 1, 2, 3 (tổng 17).
- Vị trí 4–10: 4, 5, 6, 7, 8, 9, 10 (tổng 49).
- Vị trí 11–20: 11, 12, 14, 16, 18 (tổng 71).

~~~text
Average rank among found points
= (17 + 49 + 71) / 20
= 137 / 20
= 6,85
~~~

Average rank 6,85 chỉ áp dụng cho 20 điểm tìm thấy doanh nghiệp. Nó không thể hiện đủ việc 5 điểm còn lại không có doanh nghiệp trong top 20.

### Có nên tính vị trí trung bình có giới hạn?

Một số báo cáo có thể quy ước điểm không tìm thấy trong top 20 thành 21 để tính chỉ số capped average:

~~~text
Capped average rank
= (Tổng rank tìm thấy + 21 × số điểm not found)
  / Tổng số điểm hợp lệ

= (137 + 21 × 5) / 25
= 9,68
~~~

Chỉ số 9,68 là cách mã hóa phục vụ so sánh trong phạm vi top 20, không phải vị trí thật của các điểm không tìm thấy. Phải ghi rõ quy ước “not found = 21”; không so sánh với average rank của công cụ dùng cách tính khác.

## 11. Đọc bản đồ theo vùng, không chỉ theo một con số

Bản đồ thường hiển thị màu theo vị trí. Cách tô màu cụ thể tùy công cụ, nhưng mục tiêu là giúp nhận ra khu vực mạnh và yếu.

### Vùng mạnh

Có thể là khu vực:

- Gần địa chỉ doanh nghiệp.
- Có nhiều điểm top 3 hoặc top 10.
- Có nhu cầu phù hợp với dịch vụ.
- Có khách hàng hiện tại.
- Có đường di chuyển thuận tiện.

Vùng mạnh là nơi doanh nghiệp đang có khả năng hiển thị tốt trong mẫu đã đo. Không nên kết luận rằng mọi khách hàng ở vùng này đều nhìn thấy doanh nghiệp.

### Vùng yếu

Có thể là khu vực:

- Xa địa chỉ doanh nghiệp.
- Có đối thủ gần hơn.
- Truy vấn chưa khớp với danh mục hoặc dịch vụ.
- Doanh nghiệp chưa được biết đến rộng rãi.
- Nằm ngoài phạm vi khách hàng thực tế.
- Có sai lệch do thiết kế hoặc công cụ lấy mẫu.

Vùng yếu cần được điều tra theo nguyên nhân, không tự động dẫn đến việc tạo thêm landing page hoặc mở thêm địa chỉ giả.

### Vùng chuyển tiếp

Một số điểm có thể chuyển từ top 3 sang 4–10 rồi 11–20 khi đi xa khỏi địa chỉ. Đây có thể là biểu hiện của phạm vi hiển thị giảm dần theo khoảng cách.

Không nên coi ranh giới màu trên bản đồ là ranh giới xếp hạng chính xác. Giữa hai điểm lấy mẫu vẫn có thể có kết quả khác.

### Bản đồ không phải bản đồ dân số

Một grid đều có thể có nhiều điểm ở khu vực ít dân cư hơn khu vực khác. Hãy kết hợp bản đồ với dữ liệu khách hàng và phạm vi phục vụ để biết vùng nào đáng ưu tiên.

## 12. Đọc sự thay đổi theo khoảng cách

Khoảng cách là một trong các yếu tố địa phương mà Google công khai mô tả. Vì vậy, việc thứ hạng giảm khi đi xa khỏi địa chỉ không nhất thiết chứng minh hồ sơ bị phạt hoặc có lỗi kỹ thuật.

### Phân tích theo vành đai

Có thể nhóm điểm thành các vành đai dựa trên khoảng cách đến địa chỉ doanh nghiệp:

| Vành đai | Mục tiêu phân tích |
|---|---|
| Gần địa chỉ | Đo khả năng hiển thị tại khu vực lân cận |
| Trung gian | Quan sát vùng chuyển tiếp |
| Xa hơn | Kiểm tra giới hạn phạm vi hiển thị và nhu cầu thực tế |

Các ngưỡng kilomet phải được chọn theo ngành, địa bàn và hành vi khách hàng. Không có một bán kính chuẩn cho mọi loại doanh nghiệp.

### So sánh các vành đai

Có thể tính top 3 coverage và top 10 coverage riêng cho từng vành đai. Nếu top 3 coverage giảm dần theo khoảng cách, hãy xem đó là một mẫu quan sát cần diễn giải cùng relevance, prominence và đặc điểm địa lý.

### Không khuyến nghị tạo địa chỉ giả để mở rộng vùng

Đặt địa chỉ không có hoạt động kinh doanh thật, dùng hộp thư hoặc địa điểm không đủ điều kiện để tạo thêm điểm xếp hạng có thể vi phạm chính sách Business Profile. Nếu doanh nghiệp cần phục vụ khu vực xa hơn, hãy cải thiện khả năng phục vụ thật, nội dung dịch vụ và thông tin khu vực; chỉ tạo hồ sơ địa điểm khi có cơ sở kinh doanh đủ điều kiện.

## 13. So sánh doanh nghiệp với đối thủ trên cùng lưới

Geo-grid có thể giúp quan sát đối thủ xuất hiện tại những điểm doanh nghiệp đang yếu.

### Điều kiện so sánh

- Cùng truy vấn.
- Cùng bề mặt tìm kiếm.
- Cùng tọa độ.
- Cùng ngày hoặc khoảng thời gian gần nhau.
- Cùng độ sâu theo dõi.
- Cùng phương pháp xác định doanh nghiệp.
- Cùng thiết kế mẫu.

Nếu đối thủ có nhiều địa điểm, phải xác định đang đo một hồ sơ cụ thể hay toàn bộ thương hiệu. Không so một cửa hàng đơn lẻ với tổng hợp của cả chuỗi mà không ghi rõ.

### Các chỉ số cạnh tranh

- Tỷ lệ điểm đối thủ nằm trong top 3.
- Tỷ lệ điểm đối thủ nằm trong top 10.
- Số điểm đối thủ xuất hiện mà doanh nghiệp không xuất hiện.
- Số điểm doanh nghiệp xuất hiện trước đối thủ.
- Mức độ thay đổi theo từng vùng.

Không nên chỉ so average rank. Một đối thủ có thể có average rank tốt nhờ xuất hiện ở vài điểm gần cửa hàng, trong khi doanh nghiệp có độ phủ top 10 rộng hơn.

### Cẩn thận khi nhiều đối thủ cùng xuất hiện

Tại một điểm, một đối thủ có thể nằm top 3 nhưng doanh nghiệp đứng vị trí 5. Ở điểm khác, doanh nghiệp có thể đứng 2 còn đối thủ không xuất hiện trong top 20. Cần đọc phân bố trên toàn lưới, không chỉ nhìn một điểm.

## 14. Phân biệt độ phủ không gian và hiệu quả kinh doanh

Rank grid là công cụ đo quan sát hiển thị. Nó không cho biết trực tiếp khách hàng có gọi điện, yêu cầu báo giá hay đến cửa hàng.

### Các tầng đo lường cần kết hợp

| Tầng | Nguồn dữ liệu | Chỉ số |
|---|---|---|
| Local visibility | Công cụ geo-grid | Top 3/top 10 coverage, rank distribution |
| Profile discovery | Business Profile Performance | Searches, views, interactions |
| Website | GA4 và Search Console | Organic sessions, landing pages, conversions |
| Lead | CRM hoặc hệ thống cuộc gọi | Calls, forms, qualified leads |
| Kinh doanh | POS/CRM/ERP | Appointments, visits, orders, revenue |

### Business Profile Performance không phải báo cáo thứ hạng tại tọa độ

Google Business Profile Performance cung cấp dữ liệu về cách khách hàng tìm và tương tác với hồ sơ, gồm các chỉ số như searches, views và actions/interactions tùy hồ sơ. Dữ liệu này có thể bao gồm hoạt động từ kết quả organic và Google Ads theo tài liệu Google. Báo cáo không cho biết hồ sơ đứng vị trí nào tại từng tọa độ của một geo-grid. [Google Business Profile: Understand your performance](https://support.google.com/business/answer/9918094)

### Không suy ra cuộc gọi từ một điểm top 3

Một điểm top 3 có thể nằm ở khu vực ít khách hàng, hoặc người tìm không chọn doanh nghiệp. Một điểm ngoài top 10 vẫn có thể tạo khách hàng qua thương hiệu, giới thiệu hoặc website.

Muốn đánh giá hiệu quả, cần ghép dữ liệu hiển thị với hành động thực tế và chất lượng lead.

## 15. Các giới hạn lấy mẫu quan trọng

Geo-grid là mẫu quan sát có chủ đích. Mọi kết luận cần nêu rõ mẫu đại diện cho điều gì.

### Giới hạn 1: Không phải mọi vị trí người dùng

Một grid 25 điểm chỉ quan sát 25 tọa độ. Người tìm thực tế có thể ở bất kỳ nơi nào trong khu vực, kể cả giữa các điểm.

Không thể nói “doanh nghiệp đứng top 3 tại 32% toàn thành phố” nếu mẫu chỉ gồm 25 điểm đều và không có thiết kế đại diện dân số. Cách diễn đạt chính xác hơn là “8/25 điểm hợp lệ trong grid có thứ hạng top 3 ở lần đo này”.

### Giới hạn 2: Lấy mẫu đều không phản ánh mật độ dân cư

Nếu một grid có 25 điểm nhưng phần lớn khách hàng sống tập trung tại 5 điểm, cách tính đều trọng số có thể không phản ánh cơ hội kinh doanh.

Có thể xây dựng weighted coverage nếu có dữ liệu dân số, khách hàng hoặc nhu cầu đủ tin cậy. Phải lưu lại nguồn và phương pháp gán trọng số.

### Giới hạn 3: Độ phân giải hữu hạn

Khoảng cách giữa các điểm có thể bỏ qua những khác biệt nhỏ giữa các tuyến phố, khu dân cư hoặc ranh giới địa lý. Grid càng thưa thì vùng không được quan sát càng lớn.

Tăng số điểm làm tăng độ phân giải của mẫu, nhưng cũng tăng chi phí và không loại bỏ các sai lệch khác.

### Giới hạn 4: Kết quả thay đổi theo thời gian

Kết quả có thể khác giữa các lần chạy do:

- Thay đổi hồ sơ doanh nghiệp.
- Đối thủ thay đổi thông tin hoặc địa điểm.
- Review và nội dung mới.
- Thay đổi thuật toán.
- Thay đổi dữ liệu hoặc bề mặt hiển thị.
- Thời điểm tìm kiếm.
- Công cụ cập nhật phương pháp truy vấn.

Không kết luận có thay đổi SEO thật chỉ từ một lần quét.

### Giới hạn 5: Thiết bị, ngôn ngữ và cá nhân hóa

Google cho biết kết quả có thể khác theo ngôn ngữ, thiết bị, vị trí, thời gian, ngữ cảnh và hoạt động cá nhân hóa. Công cụ geo-grid có thể mô phỏng một số yếu tố nhưng không tái tạo hoàn hảo mọi người dùng. [Google Search Help: Why results differ](https://support.google.com/websearch/answer/12412910)

### Giới hạn 6: Độ sâu kết quả

Nếu công cụ chỉ kiểm tra top 20, “không tìm thấy” không có nghĩa doanh nghiệp không xuất hiện ở mọi vị trí thấp hơn. Khi thay đổi độ sâu theo dõi, các tỷ lệ cần được tính lại theo cùng định nghĩa.

### Giới hạn 7: Độ chính xác của tọa độ mô phỏng

Một công cụ có thể gửi vị trí qua phương thức khác nhau. Điểm tọa độ được hiển thị trên bản đồ không bảo đảm Google xử lý request như một người dùng thật có GPS tại đúng điểm đó.

Hãy lưu nhà cung cấp công cụ, phương pháp và phiên bản nếu có. Khi công cụ thay đổi cách mô phỏng vị trí, cần đánh dấu điểm gãy trong chuỗi dữ liệu.

### Giới hạn 8: Kết quả địa phương có thể không xuất hiện

Không phải mọi truy vấn ở mọi tọa độ đều tạo cùng một local pack hoặc Maps result. Nếu bề mặt địa phương không xuất hiện, không tự diễn giải đó là thứ hạng 0. Ghi trạng thái trả về và phân tích riêng.

### Giới hạn 9: Doanh nghiệp nhiều địa điểm

Nếu thương hiệu có nhiều cửa hàng, kết quả có thể phản ánh hồ sơ gần nhất hoặc hồ sơ phù hợp nhất tại từng điểm. Phải xác định đang theo dõi một Business Profile hay cả thương hiệu. Không gộp mọi địa điểm thành một hồ sơ giả định.

### Giới hạn 10: Không đo trực tiếp thị phần tìm kiếm

Tỷ lệ điểm top 3 không phải market share, không phải tỷ lệ người dùng nhìn thấy doanh nghiệp và không phải tỷ lệ khách hàng tiềm năng. Nó chỉ là tỷ lệ điểm mẫu đạt điều kiện xếp hạng đã định nghĩa.

## 16. Trọng số điểm lưới: khi nào nên dùng?

Mặc định, nhiều báo cáo tính mỗi điểm có trọng số bằng nhau. Điều này đơn giản và hữu ích để quan sát phân bố địa lý, nhưng không phải lúc nào cũng phù hợp cho quyết định kinh doanh.

### Khi nào equal weighting phù hợp?

- Muốn quan sát độ phủ địa lý một cách nhất quán.
- So sánh nhiều lần chạy trên cùng một grid.
- Chưa có dữ liệu dân số hoặc khách hàng đủ tin cậy.
- Mục tiêu là chẩn đoán mẫu không gian, không ước lượng số người tiếp cận.

### Khi nào weighted coverage có ích?

- Có dữ liệu phân bố khách hàng hiện tại theo khu vực.
- Có dữ liệu dân số hoặc nhu cầu tiềm năng phù hợp.
- Có khu vực phục vụ được xác định rõ.
- Muốn ưu tiên khu vực có khả năng tạo doanh thu cao hơn.

### Công thức weighted coverage

~~~text
Weighted top 3 coverage
= Σ(weight_i × I(rank_i ≤ 3))
  / Σ(weight_i của tất cả điểm hợp lệ)

Trong đó:
I(condition) = 1 nếu điều kiện đúng, ngược lại = 0
~~~

Trọng số phải không âm và có quy tắc. Không loại các điểm yếu khỏi mẫu chỉ vì chúng làm giảm chỉ số.

### Không dùng trọng số để che vùng yếu

Có thể báo cáo song song:

- Equal-weight coverage.
- Weighted coverage.
- Số điểm hợp lệ.
- Số điểm not found.
- Nguồn dữ liệu trọng số.

Hai chỉ số bổ sung cho nhau. Weighted coverage cao không có nghĩa toàn bộ khu vực đều có độ phủ tốt.

## 17. So sánh các lần quét theo thời gian

Muốn đánh giá thay đổi, cần giữ nguyên phương pháp đo.

### Những yếu tố cần cố định

- Truy vấn chính xác.
- Ngôn ngữ.
- Bề mặt tìm kiếm.
- Tâm lưới.
- Tọa độ từng điểm.
- Số hàng/cột.
- Bán kính hoặc khoảng cách điểm.
- Độ sâu kết quả.
- Công cụ và cấu hình.
- Danh tính Business Profile.
- Cách xử lý điểm invalid và not found.

### Lịch theo dõi

Tần suất phụ thuộc mức độ biến động và mục tiêu. Có thể theo dõi theo tuần hoặc tháng để quan sát xu hướng, sau các thay đổi lớn hoặc trước/sau chiến dịch. Không cần chạy quá dày nếu dữ liệu không dẫn đến quyết định mới.

### Lưu baseline

Mỗi lần chạy nên có:

- Scan ID.
- Ngày giờ.
- Query.
- Grid center.
- Radius/spacing.
- Grid dimensions.
- Surface.
- Device/language.
- Tracked depth.
- Tool/provider.
- Profile ID.
- Kết quả tại từng điểm.
- Thay đổi đã triển khai kể từ lần trước.

### Khi nào không được so sánh trực tiếp?

Nếu thay đổi bán kính, số điểm, truy vấn, bề mặt, độ sâu hoặc phương pháp mô phỏng vị trí, kết quả mới không còn hoàn toàn cùng mẫu. Có thể so sánh như nghiên cứu mới nhưng phải ghi rõ khác biệt, không trình bày như tăng/giảm liên tục trên cùng một thước đo.

## 18. Đọc bản đồ trước và sau khi tối ưu

Một bản đồ trước/sau có thể giúp quan sát sự thay đổi, nhưng không chứng minh thay đổi SEO là nguyên nhân duy nhất.

### Ví dụ thay đổi

Trước khi tối ưu:

- Top 3 coverage: 20%.
- Top 10 coverage: 48%.
- Not found rate: 36%.

Sau khi tối ưu:

- Top 3 coverage: 32%.
- Top 10 coverage: 60%.
- Not found rate: 20%.

Nếu cả hai lần dùng cùng query, grid, surface, tracked depth và công cụ, có thể nói mẫu quan sát cho thấy coverage đã tăng.

Không nên kết luận ngay rằng cập nhật Business Profile tạo ra toàn bộ mức tăng. Cần xem đồng thời:

- Đối thủ có thay đổi không?
- Google có cập nhật giao diện hoặc thuật toán không?
- Review và dữ liệu hồ sơ có thay đổi?
- Có thay đổi về giờ mở cửa, danh mục hoặc dịch vụ?
- Website và landing page địa phương có được cải thiện?
- Công cụ đo có thay đổi phương pháp?

### Tách thay đổi quan sát và giải thích nguyên nhân

Báo cáo nên có hai phần:

1. **What changed:** số liệu và vùng nào thay đổi.
2. **Why it may have changed:** giả thuyết cùng bằng chứng cần kiểm tra.

Không ghi giả thuyết như sự thật nếu chưa có dữ liệu xác nhận.

## 19. Chẩn đoán vùng yếu theo relevance, distance và prominence

Bản đồ cho biết nơi kết quả yếu; bước tiếp theo là xác định nhóm nguyên nhân cần kiểm tra.

### Trường hợp A: Yếu gần địa chỉ doanh nghiệp

Nếu nhiều điểm gần cửa hàng vẫn ngoài top 10, hãy kiểm tra:

- Business Profile đã xác minh và thông tin có chính xác không.
- Primary category có phản ánh hoạt động chính không.
- Dịch vụ/sản phẩm có được mô tả rõ không.
- Tên, địa chỉ, số điện thoại và giờ hoạt động có nhất quán không.
- Có hồ sơ trùng lặp hoặc sai địa điểm không.
- Đối thủ có mức độ liên quan cao hơn không.
- Website có trang dịch vụ phù hợp không.

### Trường hợp B: Mạnh gần, yếu dần khi đi xa

Có thể là phạm vi hiển thị giảm theo khoảng cách. Cần kiểm tra:

- Vùng xa có phải thị trường mục tiêu thật không.
- Có khách hàng hoặc nhu cầu tại vùng đó không.
- Đối thủ gần người tìm hơn không.
- Dịch vụ có thực sự được cung cấp tại vùng đó không.
- Có thể mở rộng năng lực phục vụ một cách hợp pháp và thực tế không.

Không cố tạo hồ sơ giả để khắc phục khoảng cách.

### Trường hợp C: Yếu ở một hướng địa lý cụ thể

Có thể do ranh giới tự nhiên, tuyến giao thông, đối thủ tập trung hoặc mật độ khách hàng khác nhau. Hãy kết hợp bản đồ với dữ liệu khách hàng và khảo sát thực địa.

### Trường hợp D: Một truy vấn yếu, truy vấn khác mạnh

Có thể là vấn đề relevance hoặc ý định tìm kiếm. Ví dụ doanh nghiệp có độ phủ tốt cho “sửa điện thoại” nhưng yếu với “thay pin iPhone”. Hãy kiểm tra hồ sơ dịch vụ, nội dung website, mức độ chuyên môn và khả năng thực hiện dịch vụ cụ thể.

### Trường hợp E: Doanh nghiệp mất độ phủ ở nhiều điểm cùng lúc

Kiểm tra theo thứ tự:

1. Dữ liệu và cấu hình lần quét.
2. Trạng thái Business Profile.
3. Thay đổi danh mục, địa chỉ hoặc thông tin doanh nghiệp.
4. Thay đổi đối thủ và thị trường.
5. Thay đổi website, landing pages và khả năng crawl/index.
6. Thay đổi rộng hơn trong kết quả tìm kiếm.

## 20. Chuyển kết quả geo-grid thành kế hoạch hành động

Không phải điểm nào màu đỏ cũng cần một trang landing page mới. Hành động phải dựa trên nguyên nhân, nhu cầu và khả năng phục vụ.

### Nếu relevance là vấn đề

- Kiểm tra danh mục chính và danh mục phụ phù hợp.
- Cập nhật dịch vụ thực tế.
- Bổ sung mô tả rõ ràng.
- Đảm bảo website mô tả đúng loại dịch vụ.
- Tạo trang dịch vụ riêng khi có nhu cầu và nội dung hữu ích.
- Dùng nội dung địa phương có bằng chứng thực tế, tránh trang doorway chỉ thay tên địa danh.

### Nếu prominence là vấn đề

- Cải thiện chất lượng trải nghiệm và dịch vụ.
- Khuyến khích khách hàng thật để lại đánh giá theo chính sách.
- Phản hồi đánh giá một cách hữu ích.
- Xây dựng quan hệ và đề cập thương hiệu trên các nguồn liên quan.
- Tăng chất lượng nội dung và uy tín website.
- Đảm bảo thông tin doanh nghiệp chính xác trên các nguồn quan trọng.

Không mua review, tạo review giả hoặc dùng chiến thuật thao túng đánh giá.

### Nếu khoảng cách là yếu tố chính

- Đánh giá lại phạm vi phục vụ.
- Xem dữ liệu khách hàng và lead theo khu vực.
- Cải thiện thông tin dịch vụ tại nhà nếu doanh nghiệp thật sự cung cấp.
- Tạo trang khu vực khi có nội dung, nhân sự và bằng chứng phục vụ thực tế.
- Xem xét địa điểm mới chỉ khi có hoạt động kinh doanh đủ điều kiện.

### Nếu vấn đề nằm ở đo lường

- Xác nhận lại tọa độ và truy vấn.
- Kiểm tra nhà cung cấp công cụ.
- Chạy lại một mẫu nhỏ để xác minh.
- Đánh dấu lần quét có lỗi.
- Không đưa dữ liệu lỗi vào baseline.

## 21. Thiết kế geo-grid cho doanh nghiệp một địa điểm và nhiều địa điểm

### Doanh nghiệp một địa điểm

- Chọn tâm gần địa chỉ thực.
- Xác định vùng khách hàng có thể đến.
- Bố trí điểm theo mật độ dân cư và khu vực phục vụ.
- Chạy từng truy vấn dịch vụ chính.
- Theo dõi cùng một grid qua thời gian.

### Doanh nghiệp dịch vụ tại nhà (service-area business)

Nếu doanh nghiệp không tiếp khách tại địa chỉ và phục vụ khách ở nhiều khu vực:

- Không hiển thị địa chỉ không đủ điều kiện chỉ để tạo lợi thế.
- Chọn các vùng đo theo phạm vi dịch vụ thực tế.
- Ghi rõ tâm và vùng lấy mẫu cho từng cụm.
- Không suy ra doanh nghiệp có độ phủ đồng đều trong toàn bộ service area.
- Phân tích khả năng đáp ứng, thời gian di chuyển và lead theo vùng.

### Doanh nghiệp nhiều chi nhánh

Mỗi địa điểm cần được nhận diện riêng:

- Business Profile tương ứng.
- Địa chỉ và giờ hoạt động.
- Khu vực phục vụ.
- Truy vấn liên quan.
- Grid center và vùng đo.
- Kết quả theo từng điểm.

Không gộp nhiều cửa hàng vào một grid mà không ghi rõ profile nào được tính là doanh nghiệp. Khi so sánh chi nhánh, cần giữ cùng phương pháp và lưu ý khác biệt về mật độ, cạnh tranh và vùng phục vụ.

### Thương hiệu chuỗi

Có thể có báo cáo cấp thương hiệu để tổng hợp, nhưng dữ liệu gốc vẫn nên giữ theo từng địa điểm. Tổng hợp không được làm mất khả năng xác định cửa hàng nào tạo ra độ phủ tại điểm nào.

## 22. Kết hợp geo-grid với dữ liệu thực tế của khách hàng

Một grid hữu ích hơn khi đối chiếu với dữ liệu vận hành.

### Dữ liệu có thể dùng

- Địa chỉ hoặc khu vực của khách hàng theo mức chi tiết được phép.
- Cuộc gọi và form theo vùng.
- Lịch hẹn.
- Đơn hàng và doanh thu.
- Khu vực giao hàng.
- Thời gian di chuyển.
- Lý do khách hàng chọn hoặc không chọn doanh nghiệp.
- Tỷ lệ lead đủ điều kiện theo vùng.

Cần tuân thủ chính sách quyền riêng tư và chỉ dùng dữ liệu vị trí ở mức cần thiết. Không đưa dữ liệu cá nhân hoặc địa chỉ khách hàng vào báo cáo chia sẻ rộng.

### So sánh visibility với demand

Có thể tạo bảng:

| Khu vực | Top 3 coverage | Lead thực tế | Doanh thu | Nhận định |
|---|---:|---:|---:|---|
| Khu vực A | Cao | Cao | Cao | Vùng đang hoạt động tốt |
| Khu vực B | Thấp | Cao | Trung bình | Cần kiểm tra khả năng hiển thị |
| Khu vực C | Cao | Thấp | Thấp | Có thể thiếu nhu cầu hoặc chuyển đổi |
| Khu vực D | Thấp | Thấp | Thấp | Chưa có bằng chứng để ưu tiên |

Các giá trị trong bảng cần lấy từ dữ liệu thật; đây chỉ là cấu trúc minh họa.

### Không dùng rank grid thay khảo sát thị trường

Nếu một vùng có visibility thấp và doanh thu thấp, chưa chắc SEO là vấn đề. Có thể vùng đó ít nhu cầu, không thuận tiện di chuyển hoặc không nằm trong vùng phục vụ. Cần kiểm tra trước khi đầu tư.

## 23. Quy trình vận hành một lần đo chuẩn

### Trước khi chạy

1. Xác định câu hỏi kinh doanh.
2. Chọn Business Profile cần theo dõi.
3. Chọn một truy vấn cụ thể.
4. Chọn bề mặt tìm kiếm.
5. Xác định ngôn ngữ và thiết bị.
6. Chọn tâm lưới và phạm vi.
7. Chọn số điểm và khoảng cách.
8. Chọn tracked depth.
9. Ghi nhà cung cấp và cấu hình công cụ.
10. Lưu mã lần đo và ngày giờ.

### Khi chạy

- Kiểm tra tất cả điểm đã được gửi.
- Ghi trạng thái từng điểm.
- Phân biệt invalid với not found.
- Lưu thứ hạng và danh sách đối thủ khi công cụ hỗ trợ.
- Không sửa cấu hình giữa chừng mà không tạo phiên bản mới.

### Sau khi chạy

1. Kiểm tra tổng số điểm.
2. Xác minh các điểm lỗi.
3. Tính top 3/top 10 coverage.
4. Tính found coverage và not found rate.
5. Đọc rank distribution.
6. Xem bản đồ theo vùng.
7. So sánh với lần đo trước nếu cùng phương pháp.
8. Đối chiếu với Business Profile Performance và dữ liệu lead.
9. Ghi giả thuyết và hành động tiếp theo.

~~~mermaid
flowchart TD
    A["Xác định câu hỏi và mục tiêu"] --> B["Chọn truy vấn, profile và bề mặt"]
    B --> C["Thiết kế tâm, bán kính và các điểm"]
    C --> D["Chạy geo-grid với cấu hình cố định"]
    D --> E["Kiểm tra điểm hợp lệ và tracked depth"]
    E --> F["Tính coverage và rank distribution"]
    F --> G["Đọc vùng mạnh, yếu và khoảng cách"]
    G --> H["Đối chiếu profile, website và lead"]
    H --> I["Xác định giả thuyết nguyên nhân"]
    I --> J["Chọn hành động có thể kiểm chứng"]
    J --> K["Lặp lại cùng thiết kế để đo thay đổi"]
~~~

## 24. Mẫu báo cáo geo-grid

Mỗi báo cáo nên có đủ thông tin để người khác lặp lại phép đo.

### Thông tin lần đo

~~~text
Business Profile:
Profile ID:
Query:
Search surface:
Language:
Device:
Grid center:
Grid dimensions:
Radius / spacing:
Tracked depth:
Tool / provider:
Run date and time:
Valid points:
Invalid points:
Not found points:
~~~

### Bảng tổng hợp

| Metric | Kết quả | Định nghĩa |
|---|---:|---|
| Valid points | 25 | Số điểm hợp lệ |
| Top 3 coverage | 32% | 8/25 điểm có rank 1–3 |
| Top 10 coverage | 60% | 15/25 điểm có rank 1–10 |
| Found within top 20 | 80% | 20/25 điểm có rank 1–20 |
| Not found in top 20 | 20% | 5/25 điểm không thấy trong top 20 |
| Average rank among found | 6,85 | Trung bình trên 20 điểm tìm thấy |

### Nhận định

- Vùng có độ phủ top 3 tốt nhất.
- Vùng có tỷ lệ not found cao.
- Mối liên hệ quan sát được với khoảng cách.
- Đối thủ thường xuất hiện ở vùng yếu.
- Các điểm invalid hoặc không có local result.
- Những yếu tố thay đổi so với baseline.
- Giới hạn của mẫu và các giả thuyết chưa xác minh.

### Hành động tiếp theo

Mỗi hành động nên có:

- Vấn đề được quan sát.
- Giả thuyết nguyên nhân.
- Bằng chứng cần kiểm tra.
- Hành động đề xuất.
- Người phụ trách.
- Thời hạn.
- Chỉ số đánh giá lại.
- Ngày chạy lại cùng cấu hình.

## 25. Những sai lầm thường gặp khi đọc geo-grid

- **Coi một điểm là thứ hạng toàn thành phố:** mỗi điểm chỉ đại diện cho tọa độ đã lấy mẫu.
- **Chỉ kiểm tra tại địa chỉ cửa hàng:** bỏ qua khác biệt ở các khu dân cư xung quanh.
- **Chọn bán kính quá rộng:** làm mẫu bao gồm khu vực không có nhu cầu hoặc không thể phục vụ.
- **Coi số điểm nhiều là đại diện tốt:** mật độ cao không tự khắc phục sai lệch chọn mẫu.
- **Gộp nhiều truy vấn:** làm mất khác biệt giữa thương hiệu, dịch vụ và ý định tìm kiếm.
- **Gộp Maps với local pack:** trộn hai bề mặt có thể cho kết quả khác nhau.
- **Bỏ qua not found:** average rank chỉ tính các điểm tìm thấy sẽ có thể trông tốt giả tạo.
- **Gán rank 0 cho not found:** làm sai công thức và cách diễn giải.
- **Coi not found trong top 20 là vị trí 21 thật:** đây chỉ là ngoài độ sâu đo.
- **Loại điểm yếu khỏi mẫu:** làm tăng coverage giả tạo.
- **Không ghi tọa độ và thời điểm:** không thể tái lập hoặc so sánh.
- **Thay đổi grid giữa các lần chạy:** biến động có thể do thiết kế mẫu, không phải SEO.
- **Coi grid là báo cáo chính thức của Google:** đây là phép đo bên thứ ba.
- **Coi màu bản đồ là nguyên nhân:** màu chỉ mô tả kết quả, không giải thích lý do.
- **Đổ mọi vùng yếu cho khoảng cách:** relevance và prominence cũng cần được xem xét.
- **Tạo địa chỉ giả để mở rộng coverage:** rủi ro vi phạm chính sách và gây hiểu nhầm.
- **Coi top 3 coverage là thị phần:** tỷ lệ điểm mẫu không tương đương tỷ lệ người dùng.
- **Không đối chiếu lead:** visibility không tự tạo ra doanh thu.
- **Gộp nhiều chi nhánh:** không biết hồ sơ nào tạo kết quả tại điểm nào.
- **Chỉ nhìn một lần quét:** không phân biệt biến động ngắn hạn với xu hướng.

## 26. Checklist nghiệm thu phép đo

### Phạm vi và truy vấn

- Đã xác định mục tiêu đo.
- Business Profile được chọn đúng.
- Truy vấn chính xác và có ý định rõ.
- Từ khóa thương hiệu và không thương hiệu được tách.
- Bề mặt tìm kiếm được ghi rõ.

### Thiết kế mẫu

- Tâm lưới có lý do.
- Bán kính phù hợp vùng phục vụ.
- Số điểm và spacing được ghi.
- Các điểm có ý nghĩa địa lý.
- Điểm invalid được đánh dấu riêng.
- Không tự loại điểm not found.

### Cấu hình

- Ngôn ngữ và thiết bị được ghi.
- Tracked depth được ghi.
- Công cụ/provider được ghi.
- Ngày giờ được lưu.
- Profile identity được xác nhận.

### Phân tích

- Có top 3 coverage.
- Có top 10 coverage.
- Có found coverage và not found rate.
- Average rank nêu rõ mẫu số.
- Có rank distribution.
- Có phân tích theo vùng và khoảng cách.
- Có so sánh đối thủ khi phù hợp.
- Có nêu giới hạn lấy mẫu.

### Quyết định

- Đã đối chiếu Business Profile Performance.
- Đã xem website và landing page.
- Đã đối chiếu lead hoặc hành động thực tế.
- Giả thuyết nguyên nhân được tách khỏi dữ kiện.
- Hành động phù hợp với năng lực phục vụ.
- Không dùng địa chỉ hoặc review giả.
- Lần đo tiếp theo giữ nguyên phương pháp hoặc ghi rõ thay đổi.

## 27. Nguồn tham khảo chính thức

Tài liệu Google mô tả các yếu tố xếp hạng địa phương, cách vị trí được dùng trong Search và các chỉ số Business Profile. Google không công bố một chuẩn geo-grid, số điểm, bán kính hoặc công thức coverage bắt buộc.

- Google Business Profile Help – [Tips to improve your local ranking on Google](https://support.google.com/business/answer/7091): relevance, distance, prominence và thông tin hồ sơ.
- Google Search Help – [Understand and manage your location when you search](https://support.google.com/websearch/answer/179386): các nguồn Google có thể dùng để ước tính vị trí tìm kiếm.
- Google Search Help – [Why your Google Search results differ from others](https://support.google.com/websearch/answer/12412910): khác biệt do thời gian, vị trí, ngôn ngữ, thiết bị, ngữ cảnh và cá nhân hóa.
- Google Search Help – [Personalization and Google Search results](https://support.google.com/websearch/answer/12410098): ảnh hưởng của cá nhân hóa và các yếu tố ngữ cảnh vẫn được dùng.
- Google Business Profile Help – [Understand your Business Profile performance](https://support.google.com/business/answer/9918094): searches, views và customer interactions trong báo cáo hiệu suất hồ sơ.

## Kết luận

Geo-grid giúp nhìn thấy sự khác nhau về độ phủ tìm kiếm địa phương giữa các tọa độ. Một kết quả tốt cần được mô tả cùng truy vấn, bề mặt, thời điểm, tâm lưới, bán kính, số điểm và độ sâu theo dõi. Các chỉ số như top 3 coverage, top 10 coverage, found coverage, not found rate và rank distribution giúp đọc bản đồ đầy đủ hơn một con số average rank.

Mẫu lưới chỉ đại diện cho những điểm đã đo. Nó không phải thứ hạng phổ quát của doanh nghiệp, không phải thị phần và không chứng minh nguyên nhân biến động. Hãy giữ cấu hình ổn định khi so sánh, phân biệt điểm invalid với điểm không tìm thấy, xem xét relevance, distance và prominence, rồi đối chiếu với Business Profile Performance, website, lead và dữ liệu kinh doanh. Khi đó, bản đồ mới trở thành một công cụ chẩn đoán và ưu tiên hành động có cơ sở.
