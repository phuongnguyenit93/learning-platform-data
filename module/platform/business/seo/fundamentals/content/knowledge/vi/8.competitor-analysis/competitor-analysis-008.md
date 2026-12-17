# Phân biệt tương quan với quan hệ nhân quả khi so sánh đối thủ

Khi phân tích đối thủ SEO, nhóm thường thấy hai hiện tượng cùng xuất hiện: website có nhiều liên kết hơn thường có thứ hạng tốt hơn; trang có nội dung dài hơn thường nhận nhiều lượt truy cập hơn; hoặc đối thủ cập nhật nội dung rồi lưu lượng tăng. Những quan sát này có thể cho thấy một mối liên hệ, nhưng chưa đủ để kết luận yếu tố thứ nhất đã gây ra kết quả thứ hai.

**Tương quan** mô tả mức độ hai biến cùng thay đổi. **Quan hệ nhân quả** nói rằng một thay đổi ở yếu tố này tạo ra thay đổi ở kết quả kia trong những điều kiện xác định. Phân biệt hai khái niệm giúp doanh nghiệp tránh sao chép hoạt động của đối thủ chỉ vì chúng xuất hiện cùng với thành công, đồng thời đưa ra quyết định SEO dựa trên bằng chứng đáng tin cậy hơn.

Trong phân tích đối thủ, phần lớn dữ liệu công khai là dữ liệu quan sát: số liệu thứ hạng, lượt truy cập ước tính, nội dung, liên kết và thay đổi trên website. Nhóm hiếm khi biết đầy đủ các yếu tố nội bộ của đối thủ hoặc có thể kiểm soát cách họ triển khai. Vì vậy, cần diễn giải kết quả thận trọng, ghi rõ giả định và phân biệt điều đã quan sát với điều đang giả thuyết.

## 1. Tương quan là gì?

Tương quan (correlation) thể hiện mức độ hai biến có xu hướng biến động cùng nhau. Nếu số lượng liên kết trỏ đến một nhóm trang tăng và vị trí tìm kiếm của nhóm trang đó cũng có xu hướng tốt hơn, hai biến có tương quan dương trong tập dữ liệu đang xét.

Tương quan có thể:

- **Dương:** một biến tăng thường đi cùng biến kia tăng; hoặc cả hai cùng giảm.
- **Âm:** một biến tăng thường đi cùng biến kia giảm.
- **Gần bằng không:** không quan sát thấy mối liên hệ tuyến tính rõ trong dữ liệu; điều này không loại trừ quan hệ phi tuyến hoặc mối liên hệ trong một phân khúc nhỏ.

Với tương quan Pearson, hệ số \(r\) nằm trong khoảng từ -1 đến +1:

\[
r = \frac{\operatorname{cov}(X,Y)}{\sigma_X\sigma_Y}
\]

Trong đó \(X\) và \(Y\) là hai biến, \(\operatorname{cov}(X,Y)\) là hiệp phương sai, còn \(\sigma_X\) và \(\sigma_Y\) là độ lệch chuẩn. Giá trị gần +1 biểu thị mối liên hệ tuyến tính dương mạnh; gần -1 biểu thị mối liên hệ tuyến tính âm mạnh; gần 0 biểu thị mối liên hệ tuyến tính yếu.

Hệ số tương quan không cho biết biến nào gây ra biến nào. Nó cũng không mô tả đầy đủ quan hệ phi tuyến, tác động theo ngưỡng hoặc các nhóm dữ liệu khác nhau. Một hệ số tương quan cao vẫn có thể xuất hiện khi không có quan hệ nhân quả trực tiếp.

### Ví dụ trong SEO

Giả sử khi so sánh 50 website trong một ngành, nhóm nhận thấy website có nhiều referring domains (tên miền giới thiệu liên kết) thường có vị trí trung bình tốt hơn. Đây là tương quan quan sát được trong mẫu đó.

Chưa thể kết luận rằng tăng số referring domains sẽ tự động cải thiện thứ hạng. Website lớn có thể vừa có nhiều liên kết tự nhiên, vừa có thương hiệu mạnh, nội dung tốt, sản phẩm phong phú và được tìm kiếm nhiều hơn. Những yếu tố này cũng có thể liên quan đến khả năng hiển thị.

Tương quan là điểm bắt đầu để đặt câu hỏi và hình thành giả thuyết, không phải câu trả lời cuối cùng.

## 2. Quan hệ nhân quả là gì?

Quan hệ nhân quả (causation) tồn tại khi một yếu tố hoặc can thiệp làm thay đổi kết quả so với điều sẽ xảy ra nếu yếu tố đó không được áp dụng, trong cùng một bối cảnh và theo một cách xác định.

Ví dụ, doanh nghiệp thay đổi tiêu đề và mô tả của một nhóm trang. Câu hỏi nhân quả là: việc thay đổi đó có làm tăng CTR của nhóm trang so với trường hợp không thay đổi hay không?

Khái niệm quan trọng là **kết quả phản thực** (counterfactual): kết quả mà cùng một đơn vị sẽ có trong tình huống khác. Với một trang đã được cập nhật, ta quan sát được kết quả sau cập nhật, nhưng không thể đồng thời quan sát chính trang đó trong cùng thời gian nếu nó không được cập nhật. Thiết kế nghiên cứu cần xây dựng một nhóm so sánh hoặc phương pháp ước lượng để đại diện cho tình huống không can thiệp.

Có thể biểu diễn ý tưởng bằng hai kết quả tiềm năng:

\[
Y(1) = \text{kết quả khi có can thiệp}
\]
\[
Y(0) = \text{kết quả khi không có can thiệp}
\]
\[
\text{Tác động nhân quả cá thể} = Y(1) - Y(0)
\]

Với cùng một trang trong cùng một thời điểm, ta chỉ quan sát được một trong hai kết quả. Vì vậy, tác động nhân quả thường phải được ước lượng từ thí nghiệm hoặc thiết kế nghiên cứu có nhóm đối chứng phù hợp.

Trong SEO, “can thiệp” có thể là cập nhật nội dung, cải thiện tốc độ tải, thay đổi cấu trúc liên kết nội bộ, triển khai dữ liệu có cấu trúc hoặc thay đổi mẫu trang. “Kết quả” có thể là CTR, lượt nhấp, chuyển đổi hoặc doanh thu. Cần xác định rõ can thiệp và kết quả trước khi phân tích.

## 3. Vì sao tương quan không chứng minh quan hệ nhân quả?

Một mối tương quan có thể xuất hiện vì nhiều cơ chế khác nhau. Ba tình huống cơ bản thường gặp là nguyên nhân chung, quan hệ ngược chiều và sự trùng hợp.

### Một yếu tố thứ ba tác động đến cả hai biến

Đây là hiện tượng nhiễu do biến thứ ba (confounding). Một yếu tố khác có thể làm thay đổi cả biến được xem là nguyên nhân lẫn kết quả.

Ví dụ, website có thương hiệu mạnh thường có nhiều liên kết được nhắc đến tự nhiên và cũng có nhiều lượt tìm kiếm tên thương hiệu. Nếu website có nhiều backlink đồng thời có traffic cao, không thể mặc định backlink là nguyên nhân duy nhất. Mức độ nổi tiếng có thể góp phần tạo ra cả hai.

~~~mermaid
flowchart TD
    A[Độ nhận biết thương hiệu] --> B[Số liên kết được nhắc đến]
    A --> C[Lượt tìm kiếm và khả năng hiển thị]
    D[Chất lượng nội dung] --> B
    D --> C
    B -. giả thuyết cần kiểm tra .-> C
~~~

Sơ đồ thể hiện hai yếu tố có thể ảnh hưởng đồng thời đến liên kết và khả năng hiển thị. Mũi tên nét đứt là giả thuyết về tác động trực tiếp cần được kiểm chứng; dữ liệu tương quan đơn thuần không xác nhận mũi tên đó.

### Quan hệ nhân quả có thể đi theo chiều ngược lại

Đôi khi kết quả tốt tạo ra yếu tố mà ta tưởng là nguyên nhân.

Ví dụ, trang có thứ hạng và lượng truy cập cao có thể được nhiều người nhìn thấy, trích dẫn và liên kết đến. Khi quan sát thấy trang có nhiều backlink, nhóm có thể kết luận backlink giúp trang đạt thứ hạng cao. Nhưng một phần liên kết có thể được tạo ra sau khi trang đã nổi bật.

Đây là vấn đề nhân quả ngược (reverse causality). Để kiểm tra, cần xem thứ tự thời gian: liên kết xuất hiện trước hay sau thay đổi thứ hạng? Dù xuất hiện trước cũng chưa đủ chứng minh nhân quả, nhưng nếu yếu tố được cho là nguyên nhân chỉ xuất hiện sau kết quả thì giả thuyết ban đầu cần được xem xét lại.

### Hai biến cùng thay đổi do xu hướng hoặc sự kiện

Một xu hướng thị trường có thể làm nhiều website cùng tăng lượt truy cập. Nếu một đối thủ xuất bản nội dung đúng lúc nhu cầu ngành tăng, việc traffic tăng sau khi xuất bản không chứng minh nội dung mới tạo ra toàn bộ mức tăng.

Ví dụ:

- Truy vấn về điều hòa tăng khi thời tiết nắng nóng.
- Nhiều website bán điều hòa cùng nhận thêm lượt tìm kiếm.
- Một đối thủ vừa cập nhật bài tư vấn trong giai đoạn đó.
- Traffic của đối thủ tăng sau cập nhật.

Mùa nóng có thể giải thích một phần hoặc phần lớn mức tăng. Muốn ước lượng tác động của nội dung, cần so sánh với xu hướng chung và nhóm trang tương đồng.

### Sự trùng hợp ngẫu nhiên

Khi so sánh nhiều website, nhiều chỉ số và nhiều khoảng thời gian, một số mối tương quan có thể xuất hiện ngẫu nhiên. Nếu chỉ chọn những mối quan hệ trùng với câu chuyện mình muốn chứng minh, kết luận sẽ bị thiên lệch.

Hãy xác định giả thuyết trước, chọn chỉ số phù hợp và báo cáo cả kết quả không ủng hộ giả thuyết.

## 4. Các yếu tố gây nhiễu thường gặp khi so sánh đối thủ SEO

Một số yếu tố có thể ảnh hưởng đến cả hoạt động SEO được quan sát và kết quả tìm kiếm:

| Yếu tố gây nhiễu | Ảnh hưởng có thể có | Ví dụ khi so sánh đối thủ |
|---|---|---|
| Mức độ nhận biết thương hiệu | Tác động đến lượt tìm kiếm thương hiệu, lượt truy cập, liên kết và chuyển đổi | Thương hiệu lớn có nhiều backlink và traffic trực tiếp |
| Quy mô website | Tác động đến số trang, số chủ đề, dữ liệu và cơ hội được liên kết | Website có hàng nghìn trang thường có tổng traffic lớn hơn website nhỏ |
| Tuổi đời và lịch sử website | Có thể liên quan đến nội dung tích lũy, liên kết và độ ổn định | Website hoạt động lâu năm có nhiều tài nguyên đã được lập chỉ mục |
| Chất lượng và độ phù hợp nội dung | Tác động đến khả năng đáp ứng truy vấn và khả năng được tham chiếu | Trang có nghiên cứu gốc vừa được liên kết vừa thu hút người dùng |
| Ngân sách và nguồn lực | Tác động đến sản xuất nội dung, kỹ thuật, PR và quảng bá | Đối thủ có đội ngũ lớn triển khai nhiều hoạt động cùng lúc |
| Nhu cầu thị trường và mùa vụ | Tác động đến lượt tìm kiếm, traffic và chuyển đổi | Nhiều website cùng tăng trong mùa cao điểm |
| Độ khó và ý định truy vấn | Tác động đến cơ hội xếp hạng và giá trị lượt truy cập | Website có nhiều traffic từ truy vấn rộng nhưng ít đơn hàng |
| Phạm vi địa lý và ngôn ngữ | Tác động đến SERP, nhu cầu và đối thủ có thể xuất hiện | Website phục vụ toàn quốc được so với cửa hàng chỉ phục vụ một tỉnh |
| Thiết bị và trải nghiệm | Tác động đến hiển thị, hành vi và chuyển đổi | Một trang hoạt động tốt trên desktop nhưng khó dùng trên mobile |
| Thay đổi thuật toán và SERP | Tác động đến nhiều website cùng lúc | Tính năng SERP mới làm giảm lượt nhấp tự nhiên của cả nhóm |
| Tồn kho, giá và năng lực phục vụ | Tác động đến chuyển đổi và nhu cầu quảng bá | Trang vẫn có traffic nhưng sản phẩm hết hàng |
| Cách đo lường | Tạo khác biệt giả giữa các website hoặc giai đoạn | Công cụ ước tính traffic dùng nguồn và mô hình khác nhau |

Không phải yếu tố nào cũng có thể đo được đầy đủ. Khi dữ liệu thiếu, hãy nêu rõ giới hạn thay vì giả định các website giống nhau ở những yếu tố không quan sát được.

## 5. Thứ tự thời gian và cơ chế tác động

Để một yếu tố có thể là nguyên nhân của kết quả, nó phải xảy ra trước kết quả theo cơ chế hợp lý. Tuy nhiên, xảy ra trước chỉ là điều kiện cần, chưa phải bằng chứng đủ.

Ví dụ, một đối thủ xuất bản bài so sánh mới vào tháng 3 và có lượt truy cập tăng trong tháng 4. Nhóm cần kiểm tra:

- Trang đã được thu thập dữ liệu và lập chỉ mục khi nào?
- Trang bắt đầu nhận hiển thị cho truy vấn nào?
- Nhu cầu của các truy vấn đó có tăng trong tháng 4 không?
- Đối thủ có chạy chiến dịch truyền thông hoặc quảng cáo không?
- Website có thay đổi kỹ thuật, điều hướng hoặc cấu trúc nội dung cùng thời gian không?
- Đối thủ có thêm sản phẩm, thay đổi giá hoặc mở rộng khu vực phục vụ không?
- Các website cùng ngành có tăng tương tự không?

Một cơ chế tác động hợp lý có thể là: nội dung mới trả lời tốt hơn một nhóm câu hỏi, được lập chỉ mục, nhận hiển thị và thu hút lượt nhấp. Nhưng nếu traffic tăng do chiến dịch thương hiệu hoặc mùa vụ, tác động của nội dung có thể nhỏ hơn mức tăng tổng thể.

Hãy vẽ chuỗi sự kiện theo thời gian và đánh dấu các thay đổi khác xảy ra trong cùng giai đoạn. Điều này giúp tránh quy mọi biến động cho hành động dễ nhìn thấy nhất.

## 6. Đảm bảo phép so sánh giữa các đối thủ có ý nghĩa

Ngay cả khi không đưa ra kết luận nhân quả, một phép so sánh tương quan cũng có thể sai nếu các đối tượng hoặc chỉ số không tương đương.

### So sánh cùng loại website và cùng phạm vi

Không nên so sánh tổng traffic của một sàn thương mại điện tử toàn quốc với một cửa hàng chỉ có một địa điểm rồi kết luận chiến lược SEO của sàn tốt hơn. Quy mô, mô hình kinh doanh và số lượng trang khác nhau quá lớn.

Thay vào đó, chọn đơn vị so sánh gần nhau:

- Cùng nhóm sản phẩm hoặc dịch vụ.
- Cùng thị trường địa lý và ngôn ngữ.
- Cùng nhóm ý định tìm kiếm.
- Cùng loại trang, ví dụ danh mục với danh mục hoặc bài hướng dẫn với bài hướng dẫn.
- Cùng khoảng thời gian và độ dài quan sát.

Nếu không tìm được đối tượng tương đồng, hãy ghi nhận sự khác biệt và giới hạn mục tiêu so sánh.

### Chuẩn hóa chỉ số

Tổng số tuyệt đối thường bị chi phối bởi quy mô. Có thể cần dùng tỷ lệ hoặc chỉ số trên một đơn vị:

| Chỉ số tổng | Cách chuẩn hóa có thể cân nhắc |
|---|---|
| Tổng lượt truy cập tự nhiên | Lượt truy cập trên mỗi URL đủ điều kiện hoặc theo nhóm trang |
| Tổng số backlink | Số referring domains theo trang hoặc theo nhóm trang; xem xét chất lượng và mức liên quan |
| Tổng số bài viết | Số trang hữu ích được lập chỉ mục trong một chủ đề |
| Tổng số chuyển đổi | Tỷ lệ chuyển đổi trên phiên hoặc trên lượt truy cập đủ điều kiện |
| Tổng doanh thu | Doanh thu trên phiên, trên khách hàng hoặc trên nhóm sản phẩm |

Chuẩn hóa không tự giải quyết mọi vấn đề. Ví dụ, traffic trên mỗi URL có thể bị méo nếu một website có nhiều trang mỏng hoặc cách phân loại URL khác website kia. Luôn mô tả mẫu số và quy tắc lọc dữ liệu.

### Đồng nhất định nghĩa và nguồn đo lường

Các công cụ ước tính traffic của bên thứ ba có thể sử dụng mô hình, tập dữ liệu và cách phân loại khác nhau. Không nên so sánh trực tiếp con số của hai nhà cung cấp như thể chúng là số liệu analytics chính xác.

Khi có thể:

- Dùng cùng một công cụ và cùng cấu hình cho các website đối thủ.
- Ghi rõ đây là số liệu ước tính.
- Không trộn dữ liệu phiên truy cập, người dùng, lượt nhấp và lượt hiển thị.
- Phân biệt traffic thương hiệu với phi thương hiệu nếu dữ liệu cho phép.
- Phân biệt tìm kiếm tự nhiên với quảng cáo, direct, referral và social.
- Giữ cùng khoảng thời gian và múi giờ.

Search Console của doanh nghiệp cung cấp dữ liệu hiệu suất cho website được xác minh; nó không cung cấp dữ liệu tương đương của đối thủ. Với đối thủ, nhiều chỉ số thường là ước tính hoặc quan sát công khai. Cần phân biệt hai cấp độ dữ liệu này trong báo cáo.

## 7. Các phương pháp phân tích và giới hạn của chúng

Không phải câu hỏi nào cũng cần mô hình thống kê phức tạp. Chọn phương pháp theo câu hỏi, chất lượng dữ liệu và mức độ chắc chắn cần đạt.

| Phương pháp | Có thể trả lời | Giới hạn chính |
|---|---|---|
| Thống kê mô tả | Biến nào đang khác nhau, thay đổi ra sao? | Không xác định nguyên nhân |
| Phân tích tương quan | Hai biến có cùng biến động không? | Nhạy với ngoại lệ, biến gây nhiễu và quan hệ phi tuyến |
| Phân tầng (stratification) | Mối liên hệ có còn trong các nhóm tương đồng không? | Có thể còn yếu tố gây nhiễu chưa đo được; nhóm nhỏ làm giảm độ chính xác |
| Hồi quy đa biến | Mối liên hệ còn lại sau khi điều chỉnh một số biến quan sát là bao nhiêu? | Không tự loại bỏ nhiễu chưa đo, sai mô hình hoặc sai số đo |
| Ghép cặp (matching) | Nhóm can thiệp và đối chứng tương đồng ở đặc điểm quan sát được đến đâu? | Không xử lý được yếu tố gây nhiễu không quan sát; phụ thuộc chất lượng ghép |
| Difference-in-Differences (DiD) | Mức thay đổi tương đối của nhóm can thiệp so với nhóm đối chứng là bao nhiêu? | Cần giả định xu hướng song song và không có can thiệp đồng thời gây sai lệch |
| Chuỗi thời gian gián đoạn | Kết quả có thay đổi về mức hoặc xu hướng sau một sự kiện không? | Khó tách tác động nếu cùng lúc có mùa vụ, thay đổi khác hoặc cú sốc thị trường |
| Thử nghiệm ngẫu nhiên | Can thiệp có tạo khác biệt so với nhóm đối chứng không? | Khó triển khai trong một số thay đổi SEO; cần thiết kế phù hợp và lưu ý tác động lan truyền giữa các trang |

### Thống kê mô tả

Bắt đầu bằng biểu đồ theo thời gian, bảng phân phối và so sánh theo nhóm truy vấn. Xem trung vị, trung bình, độ phân tán và các ngoại lệ. Một website có vài trang rất lớn có thể làm trung bình traffic mỗi trang tăng mạnh dù phần lớn trang còn lại hoạt động bình thường.

### Phân tích tương quan

Có thể tính tương quan giữa số referring domains và vị trí trung bình, hoặc giữa số trang được lập chỉ mục và lượt nhấp. Trước khi tính, cần:

- Chọn cùng đơn vị phân tích, ví dụ URL, nhóm trang hoặc website.
- Kiểm tra biểu đồ phân tán để phát hiện ngoại lệ và quan hệ phi tuyến.
- Phân tích riêng theo loại truy vấn hoặc loại trang nếu có lý do.
- Ghi số lượng quan sát và khoảng thời gian.
- Không diễn giải hệ số tương quan như phần trăm tác động nhân quả.

### Hồi quy đa biến

Một mô hình hồi quy tuyến tính đơn giản có thể được viết:

\[
Y_i = \beta_0 + \beta_1 X_i + \gamma_1 Z_{1i} + \cdots + \gamma_k Z_{ki} + \varepsilon_i
\]

Trong đó:

- \(Y_i\) là kết quả cần phân tích, chẳng hạn lượt nhấp của trang \(i\).
- \(X_i\) là yếu tố quan tâm, chẳng hạn số referring domains.
- \(Z_{1i}, \ldots, Z_{ki}\) là các biến kiểm soát quan sát được.
- \(\beta_1\) mô tả mối liên hệ có điều kiện giữa \(X\) và \(Y\) trong mô hình.
- \(\varepsilon_i\) là phần biến động chưa được mô hình giải thích.

Hệ số \(\beta_1\) không tự động là tác động nhân quả. Để diễn giải nhân quả, cần các giả định mạnh hơn, như không còn yếu tố gây nhiễu quan trọng chưa đo được, mô hình được xác định phù hợp và biến được đo lường đáng tin cậy.

## 8. Difference-in-Differences: ví dụ ước lượng tác động trước và sau

Difference-in-Differences (DiD, sai khác trong sai khác) so sánh mức thay đổi của nhóm có can thiệp với mức thay đổi của nhóm đối chứng trong cùng khoảng thời gian.

Phương pháp này hữu ích khi không thể ngẫu nhiên hóa can thiệp nhưng có nhóm so sánh tương đồng và dữ liệu trước/sau. Ví dụ, một đối thủ cập nhật nội dung cho một nhóm trang danh mục. Nhóm nghiên cứu muốn ước lượng thay đổi lượt nhấp tương đối của các trang được cập nhật so với nhóm trang tương tự không cập nhật. Bảng dưới đây giả định người phân tích có dữ liệu lượt nhấp đáng tin cậy cho cả hai nhóm, chẳng hạn dữ liệu nội bộ hoặc dữ liệu được chia sẻ hợp lệ. Với website đối thủ chỉ có dữ liệu ước tính từ công cụ bên thứ ba, không nên trình bày các con số đó như lượt nhấp thực tế.

### Dữ liệu minh họa

Giả sử hai nhóm có lượt nhấp trung bình mỗi tuần như sau:

| Nhóm trang | Trước cập nhật | Sau cập nhật | Mức thay đổi |
|---|---:|---:|---:|
| Nhóm được cập nhật | 1.000 | 1.300 | +300 |
| Nhóm đối chứng | 900 | 990 | +90 |

Chênh lệch trong sai khác:

\[
\text{DiD} = (1.300 - 1.000) - (990 - 900)
\]
\[
\text{DiD} = 300 - 90 = 210
\]

Theo thiết kế và giả định của ví dụ, chênh lệch thay đổi ước lượng là 210 lượt nhấp mỗi tuần so với nhóm đối chứng. Đây là kết quả minh họa, không phải bằng chứng rằng cập nhật nội dung chắc chắn tạo ra đúng 210 lượt nhấp trong một nghiên cứu thực tế.

### Giả định quan trọng: xu hướng song song

Giả định cốt lõi là nếu không có cập nhật, nhóm được cập nhật và nhóm đối chứng sẽ có xu hướng thay đổi tương tự nhau trong giai đoạn sau. Không yêu cầu hai nhóm có cùng mức traffic ban đầu; điều quan trọng là xu hướng của chúng có thể so sánh được.

Để đánh giá giả định:

- Thu thập nhiều điểm dữ liệu trước can thiệp, không chỉ một mốc.
- Vẽ đường xu hướng của hai nhóm trước cập nhật.
- Chọn nhóm đối chứng có cùng loại trang, ý định và thị trường.
- Kiểm tra mùa vụ và thay đổi thuật toán ảnh hưởng khác nhau đến hai nhóm không.
- Ghi nhận các thay đổi đồng thời như giá, tồn kho, liên kết, chiến dịch và kỹ thuật.

DiD có thể sai lệch nếu nhóm đối chứng cũng chịu tác động của cập nhật, nhóm được chọn vì đang tăng/giảm bất thường, hoặc có thay đổi khác chỉ tác động đến một nhóm. Kết quả nên được báo cáo cùng kiểm tra độ nhạy và giới hạn.

## 9. Ví dụ: đánh giá mối liên hệ giữa backlink và thứ hạng

Giả sử nhóm phân tích 30 website cùng ngành và thấy các website có nhiều referring domains thường có thứ hạng tốt hơn cho nhóm từ khóa mục tiêu.

### Điều có thể kết luận từ tương quan

- Trong mẫu 30 website, số referring domains và vị trí tìm kiếm có mối liên hệ thống kê theo chiều quan sát được.
- Mối liên hệ này có thể đáng nghiên cứu thêm.
- Các website nổi bật về liên kết là những đối tượng phù hợp để khảo sát nguồn được tham chiếu và nội dung tạo liên kết.

### Điều chưa thể kết luận

- Tăng thêm 100 referring domains sẽ cải thiện một số vị trí xác định.
- Backlink là nguyên nhân duy nhất tạo ra khác biệt thứ hạng.
- Mọi backlink đều có giá trị như nhau.
- Website có ít liên kết sẽ không thể cạnh tranh.

### Các yếu tố cần kiểm tra

1. Mức độ nhận biết thương hiệu và lượng tìm kiếm thương hiệu.
2. Chất lượng, mức phù hợp và độ bao phủ của nội dung.
3. Quy mô, tuổi đời và cấu trúc website.
4. Chất lượng và mức liên quan của referring domains.
5. Loại truy vấn, độ khó, thị trường và loại trang.
6. Các chiến dịch truyền thông hoặc sự kiện tạo ra liên kết.
7. Thứ tự thời gian giữa liên kết mới và thay đổi khả năng hiển thị.

Nếu mục tiêu là hiểu tác động của một chiến dịch thu hút liên kết, hãy xác định nhóm trang được tác động, thời điểm triển khai, nhóm so sánh và các kết quả cần đo. Dữ liệu công khai của đối thủ có thể không đủ để xác nhận đầy đủ các biến này; khi đó chỉ nên trình bày kết quả như quan sát và giả thuyết.

## 10. Ví dụ: nội dung dài hơn có làm tăng traffic không?

Nhóm thấy các bài viết của một đối thủ có thứ hạng tốt thường dài hơn bài của doanh nghiệp. Kết luận “cần viết dài hơn để tăng traffic” là quá vội.

Có nhiều cách giải thích khác:

- Chủ đề phức tạp cần nhiều nội dung để trả lời đầy đủ; độ dài là hệ quả của phạm vi chủ đề.
- Website lớn có nhiều chuyên gia, dữ liệu và nguồn lực nên vừa viết nội dung chi tiết vừa có thương hiệu mạnh.
- Bài dài thường bao phủ nhiều truy vấn hơn, nhưng cũng có thể chứa phần không cần thiết.
- Một số bài dài có thể được chọn vì đang đứng cao, trong khi bài ngắn đứng thấp bị bỏ qua (thiên lệch chọn mẫu).
- Người dùng có thể cần câu trả lời ngắn cho truy vấn đơn giản.

Để nghiên cứu, hãy so sánh các trang có cùng ý định, chủ đề, loại trang và độ phức tạp. Đánh giá mức độ đầy đủ, độ chính xác, bằng chứng, cấu trúc và khả năng hoàn thành tác vụ thay vì chỉ đếm từ.

Nếu muốn kiểm tra tác động của việc bổ sung nội dung, có thể chọn một nhóm trang tương đồng, xác định chính xác phần nội dung sẽ thêm, dùng nhóm đối chứng và theo dõi các chỉ số phù hợp. Không nên thêm chữ chỉ để đạt một độ dài mục tiêu.

## 11. Ví dụ: tốc độ trang và kết quả tìm kiếm

Một đối thủ có Core Web Vitals tốt và traffic cao hơn doanh nghiệp. Hai yếu tố cùng xuất hiện không chứng minh tốc độ là nguyên nhân duy nhất của chênh lệch.

Website đó có thể có:

- Thương hiệu được tìm kiếm nhiều hơn.
- Nội dung và sản phẩm phù hợp hơn.
- Cấu trúc website tốt hơn.
- Nhiều trang và chủ đề hơn.
- Nguồn lực kỹ thuật lớn hơn.
- Trải nghiệm chuyển đổi và dịch vụ tốt hơn.

Tốc độ và trải nghiệm trang vẫn đáng cải thiện vì chúng ảnh hưởng đến khả năng sử dụng và có thể là một phần của hệ thống xếp hạng. Nhưng khi đánh giá tác động, cần chọn trang hoặc nhóm trang có vấn đề rõ, đo trước/sau, theo dõi nhóm đối chứng và kiểm soát thay đổi đồng thời.

Ví dụ, nếu cải thiện LCP trên một nhóm trang, có thể theo dõi LCP thực tế, tỷ lệ hoàn thành tác vụ, chuyển đổi và hiệu suất tìm kiếm. Không nên chỉ nhìn traffic tổng thể rồi quy toàn bộ thay đổi cho LCP.

## 12. Thiết kế nghiên cứu khi muốn kiểm tra một giả thuyết SEO

Một nghiên cứu có cấu trúc giúp giảm nguy cơ nhầm tương quan với nhân quả.

### Bước 1: Viết câu hỏi nhân quả rõ ràng

Tránh câu hỏi mơ hồ như “backlink có tốt không?”. Hãy xác định:

- Can thiệp nào? Ví dụ: triển khai liên kết nội bộ từ các trang chủ đề liên quan.
- Đối tượng nào? Ví dụ: 40 trang danh mục đủ điều kiện.
- Kết quả nào? Ví dụ: lượt nhấp tự nhiên phi thương hiệu mỗi tuần.
- Thời gian nào? Ví dụ: 8 tuần trước và 8 tuần sau triển khai.
- So với điều gì? Ví dụ: các trang tương tự chưa được cập nhật.

### Bước 2: Vẽ cơ chế và xác định biến

Ghi biến can thiệp, kết quả, yếu tố gây nhiễu có thể có và những biến trung gian. Ví dụ, thay đổi liên kết nội bộ có thể làm bot khám phá trang tốt hơn, sau đó ảnh hưởng khả năng lập chỉ mục và hiển thị. Nếu muốn đo tổng tác động của liên kết nội bộ, không nên tùy tiện kiểm soát một biến trung gian nằm trên chính con đường tác động.

Phân biệt:

- **Biến gây nhiễu:** ảnh hưởng đến cả khả năng nhận can thiệp và kết quả.
- **Biến trung gian:** nằm trên đường tác động từ can thiệp đến kết quả.
- **Biến kết quả:** chỉ số cần giải thích.
- **Biến kiểm soát:** biến được đưa vào thiết kế hoặc mô hình để xử lý khác biệt phù hợp.

Kiểm soát sai biến có thể làm sai lệch kết quả. Chẳng hạn, nếu can thiệp làm tăng số lượt hiển thị rồi mới tăng lượt nhấp, kiểm soát lượt hiển thị có thể loại bỏ một phần tác động mà nghiên cứu muốn đo.

### Bước 3: Chọn nhóm so sánh phù hợp

Nếu có thể, phân bổ ngẫu nhiên các trang đủ điều kiện vào nhóm can thiệp và nhóm đối chứng. Nếu không thể, chọn nhóm tương đồng về:

- Loại trang và ý định tìm kiếm.
- Chủ đề, mức độ cạnh tranh và lượng truy cập nền.
- Xu hướng trước can thiệp.
- Thị trường, thiết bị và mức độ quan trọng kinh doanh.
- Tình trạng kỹ thuật và khả năng lập chỉ mục.

Ghi rõ tiêu chí loại trang và tránh chọn nhóm đối chứng chỉ vì chúng có kết quả thuận lợi. Nếu các trang chia sẻ liên kết nội bộ, cùng xuất hiện cho một truy vấn hoặc cùng chịu tác động từ thay đổi mẫu website, kết quả của nhóm này có thể ảnh hưởng đến nhóm kia; cần cân nhắc nguy cơ lan truyền trước khi phân nhóm.

### Bước 4: Thu thập dữ liệu trước và sau

Lưu dữ liệu nền trước khi triển khai. Theo dõi cùng định nghĩa chỉ số và cùng cách lọc trong cả hai giai đoạn. Nếu có thể, dùng nhiều điểm dữ liệu theo tuần để nhìn xu hướng và phát hiện biến động bất thường.

Ghi lại các sự kiện đồng thời: cập nhật thuật toán, thay đổi giá, chiến dịch, thay đổi tồn kho, sự cố website, nội dung mới và biến động mùa vụ.

### Bước 5: Phân tích và kiểm tra độ nhạy

So sánh thay đổi của nhóm can thiệp với nhóm đối chứng. Kiểm tra xu hướng trước can thiệp, ngoại lệ, nhóm trang có kết quả bất thường và các cách định nghĩa chỉ số khác nhau. Thử phân tích theo thiết bị, quốc gia hoặc nhóm truy vấn nếu các phân nhóm được xác định hợp lý.

Không chỉ báo cáo kết quả thuận lợi. Nếu kết quả không rõ hoặc khoảng bất định lớn, hãy nói rằng dữ liệu chưa đủ để kết luận.

### Bước 6: Diễn giải trong giới hạn thiết kế

Nêu rõ:

- Mức thay đổi quan sát được.
- Mức thay đổi tương đối sau khi so với nhóm đối chứng nếu có.
- Phạm vi trang và truy vấn áp dụng.
- Giả định quan trọng.
- Yếu tố gây nhiễu chưa đo được.
- Khả năng áp dụng kết quả sang website hoặc thị trường khác.

Một nghiên cứu trên một nhóm trang không tự động chứng minh hiệu quả giống nhau với mọi loại trang.

## 13. Những thiên lệch và hiện tượng thống kê dễ gặp khi nghiên cứu đối thủ

| Thiên lệch | Biểu hiện | Cách giảm thiểu |
|---|---|---|
| Thiên lệch chọn mẫu | Chỉ chọn đối thủ thành công hoặc chỉ chọn từ khóa đang tăng | Xác định tiêu chí mẫu trước và ghi cả trường hợp không thành công |
| Thiên lệch sống sót (survivorship bias) | Chỉ quan sát website còn hoạt động, bỏ qua website đã rời thị trường | Nhận diện giới hạn của mẫu và lịch sử dữ liệu nếu có |
| Thiên lệch xác nhận | Chỉ tìm dữ liệu ủng hộ niềm tin sẵn có | Viết trước giả thuyết và tìm cả bằng chứng phản bác |
| Hồi quy về trung bình | Một trang có kết quả cực cao/thấp tự quay về mức thường gặp | Dùng nhiều mốc nền và nhóm so sánh |
| Thiên lệch đo lường | Dùng số liệu ước tính như dữ liệu thực | Ghi nguồn, định nghĩa và sai số có thể có |
| Thiên lệch thời điểm | So sánh một website trong mùa cao điểm với website khác trong mùa thấp điểm | Căn cùng giai đoạn và xem nhiều chu kỳ |
| Thiên lệch sống sót của nội dung | Chỉ nhìn bài đang xếp hạng mà không biết các bài thất bại | So sánh cả tập trang nếu có dữ liệu đáng tin cậy |
| Thiên lệch lựa chọn sau can thiệp | Chỉ phân tích các trang đã tăng trưởng sau cập nhật | Xác định nhóm theo tiêu chí trước khi xem kết quả |
| Nghịch lý Simpson | Mối liên hệ trong dữ liệu gộp khác hoặc đảo chiều khi chia theo nhóm | Kiểm tra kết quả theo loại trang, ý định, thị trường và các nhóm có ý nghĩa |

Đặc biệt, không nên chọn đối thủ chỉ vì họ đang đứng đầu rồi dùng các đặc điểm của họ để giải thích thành công. Đây là cách dễ tạo ra câu chuyện hợp lý nhưng không kiểm chứng được.

Nghịch lý Simpson xảy ra khi xu hướng nhìn thấy trong dữ liệu gộp khác với xu hướng trong từng nhóm riêng, đôi khi còn đảo chiều. Ví dụ, một website có thể có tỷ lệ chuyển đổi tổng thể cao hơn đối thủ vì nhận nhiều traffic từ nhóm truy vấn dễ chuyển đổi; nhưng khi so sánh riêng từng nhóm ý định, tỷ lệ của website đó lại thấp hơn. Khi kết quả tổng hợp và kết quả phân nhóm khác nhau, cần kiểm tra cách phân bố các nhóm trước khi diễn giải.

## 14. Cách viết kết luận trong báo cáo cạnh tranh

Ngôn ngữ báo cáo cần thể hiện đúng cấp độ bằng chứng.

| Cấp độ bằng chứng | Cách diễn đạt phù hợp | Cách diễn đạt nên tránh |
|---|---|---|
| Quan sát mô tả | “Website A có nhiều referring domains hơn trong mẫu được khảo sát.” | “Website A xếp hạng cao vì có nhiều backlink.” |
| Tương quan | “Trong mẫu này, số referring domains có tương quan dương với lượt hiển thị.” | “Tăng backlink sẽ làm tăng lượt hiển thị.” |
| Phân tích có điều chỉnh | “Mối liên hệ vẫn tồn tại sau khi điều chỉnh các biến đã đo trong mô hình.” | “Đã loại bỏ mọi yếu tố gây nhiễu.” |
| Nghiên cứu bán thực nghiệm | “Ước lượng DiD gợi ý nhóm được cập nhật tăng tương đối so với nhóm đối chứng, với giả định xu hướng song song.” | “Can thiệp chắc chắn tạo ra toàn bộ mức tăng.” |
| Thử nghiệm ngẫu nhiên hợp lệ | “Trong phạm vi thử nghiệm này, phân bổ can thiệp tạo ra khác biệt trung bình giữa hai nhóm.” | “Kết quả sẽ giống hệt trên mọi website và thị trường.” |

Một kết luận tốt thường có bốn phần:

1. **Điều quan sát được:** số liệu, phạm vi và thời gian.
2. **Cách phân tích:** phương pháp, nhóm so sánh và biến đã xét.
3. **Diễn giải:** điều dữ liệu ủng hộ và mức độ chắc chắn.
4. **Giới hạn và hành động:** yếu tố chưa biết, bước kiểm tra tiếp theo và quyết định có thể thực hiện.

Ví dụ: “Trong 12 tuần quan sát, nhóm trang danh mục được cập nhật có lượt nhấp tăng 18%, trong khi nhóm đối chứng tương đồng tăng 7%. Chênh lệch thay đổi là 11 điểm phần trăm theo cách tính đã chọn. Kết quả gợi ý cập nhật có thể đã đóng góp vào mức tăng, nhưng cần kiểm tra xu hướng trước can thiệp, mùa vụ và các thay đổi về giá/tồn kho trước khi xem đây là ước lượng nhân quả đáng tin cậy.”

## 15. Quy trình phân biệt tương quan và nhân quả khi so sánh đối thủ

1. **Nêu quan sát:** xác định hai biến đang cùng thay đổi như thế nào.
2. **Đặt câu hỏi nhân quả:** nêu rõ can thiệp, kết quả, đối tượng, thời gian và tình huống đối chứng.
3. **Xác định cơ chế:** giải thích vì sao yếu tố được cho là nguyên nhân có thể tác động đến kết quả.
4. **Liệt kê biến gây nhiễu:** thương hiệu, quy mô, mùa vụ, nội dung, kỹ thuật, ngân sách, thị trường và đo lường.
5. **Kiểm tra thứ tự thời gian:** xác định yếu tố xuất hiện trước kết quả và những thay đổi đồng thời.
6. **Chọn nhóm so sánh:** ưu tiên phân bổ ngẫu nhiên; nếu không thể, dùng nhóm tương đồng và nêu giả định.
7. **Đồng nhất dữ liệu:** cùng đơn vị, định nghĩa, nguồn, thị trường và khoảng thời gian.
8. **Chọn phương pháp:** mô tả, tương quan, phân tầng, hồi quy, ghép cặp, DiD hoặc chuỗi thời gian tùy dữ liệu.
9. **Kiểm tra độ bền:** xem ngoại lệ, xu hướng nền, cách đo khác và bằng chứng phản bác.
10. **Báo cáo đúng mức:** phân biệt điều quan sát, mối liên hệ và tác động nhân quả đã được thiết kế nghiên cứu hỗ trợ.

## 16. Checklist trước khi đưa ra kết luận về đối thủ

- [ ] Đã xác định rõ biến được cho là nguyên nhân và biến kết quả.
- [ ] Đã phân biệt tương quan với quan hệ nhân quả.
- [ ] Đã kiểm tra khả năng có biến gây nhiễu hoặc quan hệ nhân quả ngược.
- [ ] Đã xem xét xu hướng thị trường, mùa vụ và sự kiện đồng thời.
- [ ] Đã kiểm tra thứ tự thời gian của các thay đổi.
- [ ] Các website, trang và truy vấn được so sánh có phạm vi tương đồng hoặc khác biệt đã được ghi rõ.
- [ ] Định nghĩa chỉ số, nguồn dữ liệu và khoảng thời gian nhất quán.
- [ ] Số liệu ước tính của đối thủ được đánh dấu đúng là ước tính.
- [ ] Nhóm đối chứng hoặc phương pháp phân tích phù hợp với câu hỏi.
- [ ] Các giả định của phương pháp đã được kiểm tra ở mức có thể.
- [ ] Đã tìm bằng chứng phản bác và kiểm tra độ nhạy.
- [ ] Kết luận nêu rõ mức độ chắc chắn và giới hạn.
- [ ] Hành động đề xuất dựa trên cơ chế và giá trị kinh doanh, không chỉ dựa trên việc đối thủ đang làm.

## Kết luận

Tương quan cho biết các biến cùng thay đổi; quan hệ nhân quả cho biết một can thiệp tạo ra thay đổi trong kết quả so với tình huống không có can thiệp. Khi so sánh đối thủ SEO, những mối liên hệ giữa backlink, nội dung, tốc độ, thứ hạng và traffic thường chịu ảnh hưởng của thương hiệu, quy mô, mùa vụ, ngân sách, ý định truy vấn và cách đo lường. Vì vậy, cần xác định cơ chế, kiểm tra thứ tự thời gian, chọn nhóm so sánh phù hợp và sử dụng phương pháp có giả định rõ ràng. Báo cáo phải phân biệt dữ kiện, tương quan và tác động nhân quả để doanh nghiệp không sao chép hành động của đối thủ một cách máy móc mà có thể quyết định dựa trên bằng chứng.
