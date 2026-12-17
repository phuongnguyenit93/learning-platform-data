# Phân biệt traffic thương hiệu và phi thương hiệu trong giới hạn dữ liệu

Traffic tìm kiếm thương hiệu (*branded organic search*) và phi thương hiệu (*non-branded organic search*) phản ánh hai cách người dùng tìm đến website. Truy vấn thương hiệu có chứa tên doanh nghiệp, tên miền, biến thể tên hoặc sản phẩm/dịch vụ đặc trưng của thương hiệu. Truy vấn phi thương hiệu thường mô tả nhu cầu, vấn đề, danh mục hoặc giải pháp mà không nêu thương hiệu cụ thể.

Phân tách hai nhóm giúp đánh giá mức độ người dùng chủ động tìm doanh nghiệp và khả năng website tiếp cận nhu cầu mới. Tuy nhiên, **branded traffic không đồng nghĩa với khách hàng cũ, còn non-branded traffic không đồng nghĩa với người dùng mới**. Một người chưa từng biết thương hiệu có thể tìm tên công ty sau khi nhìn thấy quảng cáo; một khách hàng hiện tại có thể tìm một truy vấn chung để so sánh hoặc tìm hướng dẫn.

Google Search Console hiện có bộ lọc branded/non-branded dùng hệ thống phân loại có hỗ trợ AI; Search Analytics API cũng đã hỗ trợ trường `brandedClassification`. Các công cụ này giúp giảm công sức phân loại thủ công, nhưng không tạo ra dữ liệu hoàn hảo. Truy vấn ẩn danh, giới hạn số dòng, điều kiện đủ dữ liệu, phân loại nhầm và khác biệt giữa Search Console với analytics đều ảnh hưởng kết quả.

Bài học này hướng dẫn định nghĩa hai nhóm, sử dụng bộ lọc của Search Console, tự xây taxonomy khi chưa có bộ lọc, phân tích dữ liệu trong giới hạn, tính tỷ trọng và tốc độ tăng trưởng, kết hợp với hành vi sau click và diễn giải đúng ý nghĩa thương mại.

## 1. Branded và non-branded là gì?

### 1.1. Truy vấn thương hiệu

Branded query là truy vấn có chứa tên thương hiệu hoặc yếu tố đủ đặc trưng để nhận diện thương hiệu đó. Có thể bao gồm:

- Tên doanh nghiệp hoặc tổ chức.
- Tên miền và cách viết không dấu/biến thể chính tả.
- Lỗi gõ phổ biến hoặc cách viết tắt.
- Tên sản phẩm, dịch vụ hoặc dòng sản phẩm đặc trưng.
- Tên thương hiệu kết hợp với nhu cầu, địa điểm hoặc thuộc tính.
- Tên thương hiệu kết hợp với từ so sánh, đánh giá, tuyển dụng, hỗ trợ hoặc đăng nhập.

Ví dụ minh họa với thương hiệu giả định **An Nhiên**:

| Truy vấn | Phân loại sơ bộ | Lý do |
|---|---|---|
| An Nhiên | Branded | Tên thương hiệu |
| an nhien official | Branded | Biến thể tên và ý định truy cập chính thức |
| annhien.vn | Branded | Tên miền |
| máy lọc nước An Nhiên | Branded | Tên thương hiệu kết hợp danh mục |
| lõi lọc AquaPure của An Nhiên | Branded | Sản phẩm/dòng sản phẩm gắn với thương hiệu |
| An Nhiên bảo hành | Branded | Truy vấn hỗ trợ sau mua |
| đánh giá máy lọc nước An Nhiên | Branded | Truy vấn đánh giá có nhắc thương hiệu |

Tên và sản phẩm trong bảng chỉ là ví dụ giả định.

### 1.2. Truy vấn phi thương hiệu

Non-branded query là truy vấn không chứa tên thương hiệu hoặc yếu tố được phân loại là đặc trưng cho thương hiệu. Ví dụ:

- máy lọc nước gia đình
- cách thay lõi lọc nước
- máy lọc nước cho căn hộ nhỏ
- chi phí bảo trì máy lọc nước
- so sánh máy lọc nước RO và Nano
- cửa hàng sửa máy lọc nước gần đây

Nhóm này thường cho biết website có tiếp cận được nhu cầu rộng hơn ngoài những người chủ động tìm tên thương hiệu hay không.

### 1.3. Truy vấn hỗn hợp và truy vấn cạnh tranh

Một truy vấn có thể chứa thương hiệu của doanh nghiệp cùng tên đối thủ hoặc một cụm từ chung:

- An Nhiên so với AquaHome
- máy lọc nước An Nhiên có tốt không
- lõi lọc An Nhiên giá bao nhiêu

Theo cách phân loại hai nhóm, truy vấn có tên An Nhiên thường thuộc branded. Tuy nhiên, khi phân tích chiến lược, nên gắn thêm nhãn phụ như `comparison`, `review`, `support`, `transactional` hoặc `competitor` để hiểu mục đích cụ thể. Branded/non-branded và search intent là hai chiều phân loại khác nhau.

### 1.4. Không đồng nhất branded với navigational

Truy vấn thương hiệu có thể là:

- Navigational: tìm website, cửa hàng hoặc trang đăng nhập.
- Informational: tìm cách sử dụng hoặc bảo trì sản phẩm thương hiệu.
- Commercial investigation: tìm đánh giá, so sánh hoặc giá.
- Transactional: mua sản phẩm hoặc đặt dịch vụ.

Tương tự, non-branded query có thể có ý định mua rất rõ. Vì vậy, cần phân tích cả brand classification và intent thay vì chỉ dùng một nhãn.

## 2. Vì sao cần tách hai nhóm traffic?

Tổng organic clicks có thể che khuất hai xu hướng trái chiều: nhu cầu tìm thương hiệu tăng trong khi khả năng tiếp cận người tìm kiếm mới giảm, hoặc ngược lại.

### 2.1. Đánh giá nhu cầu tìm thương hiệu

Branded clicks và impressions có thể phản ánh mức độ người dùng chủ động tìm tên doanh nghiệp/sản phẩm trên Google. Xu hướng tăng có thể liên quan đến:

- Nhận biết thương hiệu tăng.
- Chiến dịch quảng cáo hoặc truyền thông.
- Ra mắt sản phẩm hoặc cửa hàng.
- PR, sự kiện hoặc nội dung được nhắc đến bên ngoài website.
- Khách hàng hiện tại tìm hỗ trợ, bảo hành hoặc thông tin sản phẩm.
- Mùa vụ hoặc nhu cầu ngành hàng thay đổi.

Search Console cho biết hoạt động tìm kiếm có chứa thương hiệu, nhưng không tự xác định nguyên nhân làm nhu cầu đó tăng.

### 2.2. Đánh giá khả năng tiếp cận nhu cầu chưa gắn với thương hiệu

Non-branded traffic cho biết website có xuất hiện và nhận click từ những truy vấn không nêu thương hiệu. Phân tích nhóm này giúp tìm:

- Chủ đề mới đang mở rộng.
- Trang có thể tiếp cận người chưa chủ động tìm thương hiệu.
- Truy vấn thông tin có khả năng hỗ trợ hành trình mua.
- Cơ hội xây nội dung theo nhu cầu và thị trường.
- Nhóm truy vấn có impression cao nhưng CTR thấp.

Non-branded traffic không phải phép đo trực tiếp số người mới. Người đã biết thương hiệu vẫn có thể tìm kiếm bằng truy vấn chung.

### 2.3. Phân biệt tăng trưởng thương hiệu và tăng trưởng khám phá

| Câu hỏi | Nhóm nên xem trước | Dữ liệu bổ sung |
|---|---|---|
| Người dùng có tìm tên thương hiệu nhiều hơn không? | Branded impressions/clicks | Campaign, PR, branded search trend |
| Website có tiếp cận thêm nhu cầu chung không? | Non-branded impressions/clicks | Query clusters, page groups, intent |
| Người tìm thương hiệu có mua hàng không? | Branded landing pages | GA4, CRM, order data |
| Người tìm nhu cầu chung có chuyển đổi không? | Non-branded landing pages | Conversion funnel, lead quality, revenue |
| Một chiến dịch có làm tăng tìm kiếm thương hiệu không? | Branded trend trước/sau chiến dịch | Lịch chạy chiến dịch, thị trường đối chứng nếu có |

## 3. Phân loại branded/non-branded trong Google Search Console

Google đã bổ sung bộ lọc branded queries trong Search results Performance report. Bộ lọc tự động chia dữ liệu thành hai nhóm Branded và Non-branded, cho phép xem clicks, impressions, CTR và average position của từng nhóm.

### 3.1. Điều kiện khả dụng

Theo tài liệu Google hiện hành:

- Bộ lọc chỉ có trên các top-level properties đủ điều kiện.
- Không khả dụng cho một số sub-properties, chẳng hạn URL-prefix theo đường dẫn hoặc property chỉ đại diện cho subdomain.
- Website cần có đủ query/impression volume để hệ thống phân loại.
- Nếu không thấy bộ lọc, không nên kết luận rằng website không có branded traffic; có thể property chưa đáp ứng điều kiện hoặc chưa được hỗ trợ.
- Tài liệu Help hiện hành mô tả cửa sổ lịch sử 16 tháng; hãy kiểm tra date range thực tế trên property vì dữ liệu chỉ có từ thời điểm tính năng khả dụng cho website.

### 3.2. Cách mở bộ lọc

1. Mở đúng Search Console property.
2. Vào **Performance → Search results**.
3. Chọn search type cần phân tích, ví dụ Web.
4. Mở filter bar và chọn **Query**.
5. Chọn **Branded** hoặc **Non-branded**.
6. Đọc clicks, impressions, CTR và average position trong cùng khoảng thời gian.
7. Lặp lại với nhóm còn lại và giữ nguyên date range, search type cùng các bộ lọc khác.

Bộ lọc áp dụng cho các search type được hỗ trợ như Web, Image, Video và News trong Search results report. Đừng trộn các search type khi so sánh hai giai đoạn.

### 3.3. Dùng Insights report

Search Console Insights có thẻ phân tách clicks branded và non-branded để xem cơ cấu traffic. Thẻ này phù hợp cho cái nhìn nhanh về tỷ trọng click, còn Performance report phù hợp hơn khi cần phân tích theo thời gian và các dimension.

### 3.4. Bộ lọc này không ảnh hưởng thứ hạng

Branded classification là công cụ phân tích báo cáo. Việc chọn Branded hoặc Non-branded không thay đổi cách Google xếp hạng website và không phải tín hiệu ranking.

## 4. Hệ thống phân loại của Google và giới hạn của nó

Google cho biết việc nhận diện branded query dùng hệ thống nội bộ có hỗ trợ AI, không chỉ dựa trên regex hoặc việc tìm một chuỗi ký tự trong query.

### 4.1. Hệ thống có thể nhận diện

- Tên thương hiệu trên nhiều ngôn ngữ.
- Biến thể và lỗi chính tả.
- Tên miền.
- Sản phẩm hoặc dịch vụ đặc trưng gắn với website.
- Truy vấn không viết tên thương hiệu đầy đủ nhưng có ngữ cảnh chỉ đến sản phẩm/dịch vụ riêng.

Điều này hữu ích khi người dùng gõ sai tên, dùng tên viết tắt hoặc tìm sản phẩm đặc trưng mà không ghi tên công ty.

### 4.2. Phân loại có thể sai

Google lưu ý một số truy vấn có thể bị nhận diện nhầm vì phân loại phụ thuộc ngữ cảnh. Ví dụ:

- Một từ vừa là tên thương hiệu vừa là danh từ thông dụng.
- Một sản phẩm có tên gần giống với sản phẩm của nhiều doanh nghiệp.
- Tên viết tắt trùng với thuật ngữ ngành.
- Truy vấn chứa tên thương hiệu đối thủ nhưng không chứa tên thương hiệu của website.
- Cách viết địa phương hoặc chuyển tự không rõ ràng.

Vì vậy, hãy dùng bộ lọc như một lớp phân tích tiện lợi, không xem kết quả phân loại là taxonomy hoàn hảo.

### 4.3. Kiểm tra mẫu truy vấn

Khi đánh giá một property:

1. Lấy các truy vấn quan trọng mà nhóm biết rõ ngữ cảnh.
2. So sánh với nhóm Branded/Non-branded của Search Console.
3. Ghi lại trường hợp phân loại sai hoặc khó xác định.
4. Xem lỗi có tập trung ở một tên sản phẩm, ngôn ngữ hoặc thị trường không.
5. Dùng taxonomy nội bộ cho phân tích chi tiết nếu cần.

Không thể xem toàn bộ query bị ẩn để kiểm tra từng trường hợp. Mẫu kiểm tra chỉ giúp đánh giá chất lượng phân loại trên dữ liệu quan sát được.

## 5. Giới hạn dữ liệu khi phân tách branded và non-branded

Search Console không cung cấp danh sách đầy đủ mọi truy vấn của người dùng. Một số giới hạn cần được hiểu trước khi tính tỷ trọng.

### 5.1. Anonymized queries

Một số truy vấn hiếm được ẩn khỏi bảng Queries để bảo vệ quyền riêng tư. Các query ẩn danh thường vẫn được tính trong tổng biểu đồ nếu không áp dụng query filter. Khi dùng bộ lọc query dạng chứa/không chứa hoặc regex, dữ liệu ẩn danh có thể bị loại khỏi kết quả lọc.

Điều này đặc biệt quan trọng khi tự phân loại bằng regex: tổng Branded + Non-branded trong bảng query không nhất thiết bằng tổng clicks/impressions của property.

### 5.2. Data truncation và giới hạn số dòng

Search Console chỉ hiển thị một phần các dòng query quan trọng nhất. Những truy vấn ít click hoặc long-tail có thể không xuất hiện trong bảng. Search Analytics API cũng có giới hạn nội bộ và không bảo đảm trả về mọi dòng dữ liệu.

Do đó:

- Không coi danh sách query đang thấy là toàn bộ query của website.
- Không coi số dòng branded tìm được bằng regex là toàn bộ branded demand.
- Không so sánh tỷ lệ từ bảng query bị giới hạn với tổng chart mà không ghi rõ phạm vi.
- Dùng dữ liệu tổng hợp của bộ lọc branded khi có thể, đồng thời nêu giới hạn phân loại.

### 5.3. Ngưỡng volume và property eligibility

Nếu website có ít impressions hoặc query volume thấp, branded filter có thể không xuất hiện. Việc thiếu filter là giới hạn khả dụng của công cụ, không phải bằng chứng rằng branded queries bằng 0.

### 5.4. Không có dữ liệu người dùng duy nhất từ query classification

Search Console báo cáo clicks và impressions theo quy tắc của Google Search. Nó không cho biết chính xác:

- Bao nhiêu người duy nhất đã tìm thương hiệu.
- Bao nhiêu người lần đầu biết đến thương hiệu.
- Bao nhiêu người đã là khách hàng.
- Một người đã thấy quảng cáo hay bài PR trước khi tìm kiếm hay chưa.
- Một click có tạo ra đơn hàng hoặc lead chất lượng không.

Để trả lời các câu hỏi này, cần dữ liệu analytics, CRM, hệ thống đơn hàng, nghiên cứu thương hiệu hoặc thiết kế đo lường khác.

### 5.5. Không gộp các nguồn traffic

Branded organic search trong Search Console không đồng nghĩa với:

- Direct traffic trong GA4.
- Paid branded search.
- Traffic từ email, social hoặc referral.
- Lượt truy cập ứng dụng.
- Tổng số lượt tìm thương hiệu trên mọi công cụ tìm kiếm.

Search Console đo hiệu suất trong Google Search cho property được chọn. Cần giữ đúng phạm vi này khi đặt tên dashboard hoặc báo cáo.

## 6. Khi không có branded filter: tự xây taxonomy

Nếu property chưa đủ điều kiện, có thể phân loại thủ công từ danh sách query quan sát được. Kết quả cần được ghi là **ước tính trên tập query có thể quan sát**, không phải tổng đầy đủ của branded/non-branded traffic.

### 6.1. Xây dựng brand lexicon

Tạo danh sách từ khóa thương hiệu gồm:

| Nhóm | Ví dụ giả định |
|---|---|
| Tên chính thức | An Nhiên |
| Tên viết liền/không dấu | annhien, an nhien |
| Tên miền | annhien.vn |
| Biến thể/lỗi gõ | an nhienn, annien |
| Viết tắt | AN nếu được dùng phổ biến và không mơ hồ |
| Sản phẩm đặc trưng | AquaPure, PureHome |
| Dịch vụ đặc trưng | An Nhiên Care |
| Tên thương hiệu cũ | Tên trước khi đổi thương hiệu nếu còn được tìm |
| Tên địa phương/chuyển tự | Biến thể tiếng địa phương, phiên âm hoặc chữ viết khác |

Chỉ thêm tên sản phẩm/dịch vụ nếu chúng thực sự gắn riêng với thương hiệu. Tên danh mục phổ biến như “máy lọc nước RO” không nên được gắn branded chỉ vì doanh nghiệp bán sản phẩm đó.

### 6.2. Xử lý từ có nhiều nghĩa

Một tên có thể vừa là thương hiệu vừa là từ thông dụng. Ví dụ một từ tiếng Anh có thể là tên doanh nghiệp, tên địa danh hoặc danh từ. Không nên phân loại bằng chuỗi ký tự đơn thuần khi có nguy cơ nhầm.

Với các trường hợp mơ hồ:

- Xem query đầy đủ và landing page.
- Xem quốc gia/ngôn ngữ.
- Xem các từ đi kèm như giá, đăng nhập, sản phẩm, tuyển dụng.
- Gắn nhãn `ambiguous` hoặc `review` thay vì ép vào một nhóm.
- Lưu quy tắc để các kỳ sau phân loại nhất quán.

### 6.3. Tách truy vấn thương hiệu hỗn hợp

Có thể xây thêm nhóm phân tích nội bộ:

- `brand_core`: chỉ có tên thương hiệu hoặc tên miền.
- `brand_product`: tên thương hiệu + sản phẩm/dịch vụ.
- `brand_support`: bảo hành, đăng nhập, liên hệ, hướng dẫn.
- `brand_comparison`: so sánh thương hiệu với đối thủ.
- `brand_review`: đánh giá, phản hồi, uy tín.
- `nonbrand_generic`: danh mục hoặc nhu cầu chung.
- `nonbrand_problem`: vấn đề người dùng muốn giải quyết.
- `nonbrand_local`: truy vấn dịch vụ/sản phẩm gắn địa điểm nhưng không có tên thương hiệu.
- `ambiguous`: cần xem xét thủ công.

Đây là taxonomy nội bộ; nó không phải các nhãn chuẩn trong Search Console.

## 7. Dùng regex và bộ lọc query một cách thận trọng

Search Console hỗ trợ lọc query bằng chuỗi hoặc regular expression. Regex hữu ích để gom các biến thể tên thương hiệu trong tập query đang được hiển thị.

### 7.1. Ví dụ regex đơn giản

Với thương hiệu giả định An Nhiên, một regex minh họa có thể là:

```regex
(?i)(an\s?nhien|annhien\.vn|aqua[p]?ure|purehome)
```

Regex này chỉ minh họa cách gom một số biến thể. Cần kiểm tra cú pháp RE2 và các trường hợp trùng từ; dấu `(?i)` có thể không cần thiết nếu công cụ đang lọc không phân biệt hoa/thường.

### 7.2. Vì sao regex không tương đương với branded classification?

Regex chỉ tìm chuỗi đã biết. Nó khó nhận diện:

- Lỗi chính tả chưa đưa vào danh sách.
- Tên sản phẩm đặc trưng chưa có trong lexicon.
- Truy vấn nhắc đến thương hiệu bằng ngữ cảnh nhưng không có tên.
- Biến thể viết bằng ngôn ngữ/chữ viết khác.
- Từ đa nghĩa cần hiểu ngữ cảnh.

Hệ thống branded classification của Google có thể dùng ngữ cảnh và các tín hiệu rộng hơn. Vì thế, hai phương pháp không nhất thiết cho cùng kết quả.

### 7.3. Tính ước lượng từ query table

Nếu chỉ có query table:

1. Export các dòng query đang có.
2. Chuẩn hóa chữ hoa/thường, dấu cách và biến thể chính tả.
3. Gắn nhãn branded, non-branded, mixed hoặc ambiguous.
4. Kiểm tra mẫu thủ công.
5. Tính clicks/impressions theo nhãn trong tập quan sát.
6. Ghi rõ query ẩn danh và dòng bị truncation không được đại diện đầy đủ.

Không dùng query filter rồi lấy kết quả làm tổng chính thức của property vì query ẩn danh có thể bị loại khỏi tập lọc.

## 8. Phân tích bằng Search Analytics API

Từ bản cập nhật tháng 11/2026, Search Analytics API hỗ trợ phân loại branded/non-branded thông qua `brandedClassification`. Điều này giúp tự động hóa báo cáo cho các property đủ điều kiện.

### 8.1. Giá trị phân loại

API hỗ trợ:

- `BRANDED`
- `NON_BRANDED`

Trường phân loại có thể được dùng để nhóm hoặc lọc dữ liệu. Nếu property không đủ điều kiện, phản hồi có thể không có dòng dữ liệu cho phân loại này.

### 8.2. Ví dụ request nhóm theo phân loại và ngày

Ví dụ JSON minh họa cho một truy vấn Search Analytics API:

```json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "type": "web",
  "dimensions": ["date", "brandedClassification"],
  "rowLimit": 25000
}
```

Request này minh họa cách nhóm dữ liệu theo ngày và loại branded classification. Trong triển khai thật, cần dùng đúng `siteUrl`, OAuth scope, date range và các tham số được API hỗ trợ tại thời điểm chạy.

### 8.3. Ví dụ request lọc riêng branded

```json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "type": "web",
  "dimensions": ["date"],
  "dimensionFilterGroups": [
    {
      "groupType": "and",
      "filters": [
        {
          "dimension": "brandedClassification",
          "operator": "equals",
          "expression": "BRANDED"
        }
      ]
    }
  ],
  "rowLimit": 25000
}
```

Để lấy nhóm non-branded, thay `BRANDED` bằng `NON_BRANDED`.

### 8.4. Giới hạn kết hợp filter

Theo tài liệu API hiện hành:

- Chỉ hỗ trợ toán tử `equals` cho `brandedClassification`.
- Dữ liệu phân loại qua API có từ ngày 21/02/2026.
- Không thể kết hợp việc lọc hoặc nhóm theo `brandedClassification` với filter `query` trong cùng request.
- Dữ liệu phân loại chỉ có cho top-level properties đủ query/impression volume.
- API có giới hạn số dòng và không bảo đảm trả về mọi dòng dữ liệu.
- Cần kiểm tra date range và dữ liệu khả dụng của property trước khi xây dashboard tự động.

Vì vậy, nếu muốn vừa dùng branded classification vừa phân tích một query cụ thể, hãy tách thành các request phù hợp hoặc dùng quy trình phân tích riêng; không giả định có thể kết hợp mọi filter trong một request.

### 8.5. Phân biệt API với bulk data export

Search Analytics API và bulk data export là hai cách truy cập dữ liệu khác nhau. Khi xây pipeline BigQuery, hãy kiểm tra schema export đang dùng có trường phân loại branded hay không; không tự giả định mọi trường mới trong API đều xuất hiện ngay trong bảng bulk export.

## 9. Các chỉ số nên tính

Để so sánh hai nhóm, cần thống nhất property, search type, date range, aggregation và các filter khác.

### 9.1. Tỷ trọng clicks branded

Nếu có tổng clicks của hai nhóm trong cùng phạm vi:

\[
\text{Branded Click Share} =
\frac{\text{Branded Clicks}}{\text{Branded Clicks}+\text{Non-branded Clicks}}\times100\%
\]

Tương tự:

\[
\text{Non-branded Click Share} =
\frac{\text{Non-branded Clicks}}{\text{Branded Clicks}+\text{Non-branded Clicks}}\times100\%
\]

Đây là tỷ trọng trong hai nhóm được phân loại, không phải tỷ trọng toàn bộ người dùng hoặc toàn bộ traffic của doanh nghiệp. Nếu dữ liệu thiếu, property chưa đủ điều kiện hoặc hai tập không cùng phạm vi, cần ghi rõ mẫu số.

### 9.2. Tỷ trọng impressions

\[
\text{Branded Impression Share} =
\frac{\text{Branded Impressions}}{\text{Branded Impressions}+\text{Non-branded Impressions}}\times100\%
\]

Tỷ trọng impressions cho biết cơ cấu hiển thị, không đồng nghĩa với cơ cấu nhu cầu tìm kiếm toàn thị trường vì Search Console chỉ đo những lần website được hiển thị.

### 9.3. Tốc độ tăng trưởng theo nhóm

\[
\text{Growth Rate} =
\frac{\text{Current Period}-\text{Previous Period}}{\text{Previous Period}}\times100\%
\]

Tính riêng cho branded clicks, non-branded clicks, impressions và conversion nếu có dữ liệu tương ứng. Nếu kỳ trước bằng 0, không tính phần trăm tăng trưởng theo công thức thông thường; hãy báo số tuyệt đối hoặc dùng cách so sánh khác.

### 9.4. CTR theo nhóm

\[
\text{CTR}_{brand} = \frac{\text{Branded Clicks}}{\text{Branded Impressions}}\times100\%
\]

\[
\text{CTR}_{nonbrand} = \frac{\text{Non-branded Clicks}}{\text{Non-branded Impressions}}\times100\%
\]

Không lấy trung bình cộng CTR từng query để tạo CTR tổng. Dùng tổng clicks chia tổng impressions trong cùng nhóm và cùng cấp tổng hợp.

### 9.5. Tỷ lệ non-brand/brand

\[
\text{Non-brand-to-brand Click Ratio} =
\frac{\text{Non-branded Clicks}}{\text{Branded Clicks}}
\]

Chỉ số này cho biết quy mô click phi thương hiệu tương đối so với branded clicks. Nó không phải tỷ lệ người mới trên người cũ.

## 10. Đọc kết hợp clicks, impressions, CTR và position

Không nên đánh giá brand performance bằng một metric đơn lẻ.

| Mẫu biến động | Diễn giải có thể có | Việc cần kiểm tra |
|---|---|---|
| Branded clicks tăng, impressions tăng | Nhu cầu tìm thương hiệu hoặc độ phủ branded tăng | Campaign, PR, sản phẩm, mùa vụ, country |
| Branded impressions tăng, clicks không tăng | Thương hiệu xuất hiện nhiều hơn nhưng chưa tạo thêm click | CTR, position, query mix, SERP |
| Branded clicks giảm, non-branded tăng | Traffic đang chuyển cơ cấu sang nhu cầu chung hoặc branded demand giảm | Marketing, mùa vụ, query/page và conversion |
| Non-branded impressions tăng, CTR giảm | Website mở rộng hiển thị sang nhiều truy vấn chung hơn | Query intent, position, snippet, landing page |
| Non-branded clicks giảm, impressions ổn định | CTR có thể giảm hoặc query mix thay đổi | CTR theo query, device, country, page |
| Branded CTR cao hơn non-branded | Người tìm thương hiệu có thể có ý định truy cập rõ hơn | Position, query intent và loại trang |
| Average position xấu đi ở non-brand | Website có thể mở rộng sang query mới ở vị trí thấp | Query mới, impressions và nhóm page |

Các diễn giải trên là giả thuyết. Hãy phân đoạn dữ liệu trước khi kết luận.

### 10.1. Branded tăng không nhất thiết SEO tốt hơn

Branded clicks có thể tăng do quảng cáo truyền hình, social, PR, sự kiện hoặc hoạt động offline. SEO có thể là kênh nhận click sau cùng, nhưng không nhất thiết là nguyên nhân tạo ra nhu cầu thương hiệu.

### 10.2. Non-branded tăng không nhất thiết có thêm khách hàng mới

Khách hàng hiện tại vẫn có thể tìm bằng truy vấn chung. Non-branded growth cho thấy khả năng tiếp cận query không nêu thương hiệu tăng, nhưng cần analytics/CRM để đánh giá người dùng mới, lead mới hoặc doanh thu tăng thêm.

### 10.3. Branded CTR cao không phải benchmark cho non-brand

Người tìm tên thương hiệu có thể đã biết họ muốn truy cập website nào. Người tìm truy vấn chung đang cân nhắc nhiều lựa chọn. Vì vậy, branded CTR thường cao hơn là điều có thể xảy ra và không nên dùng nó làm ngưỡng mục tiêu cho non-branded.

## 11. Phân tích theo query, page và search intent

Phân tách brand chỉ là bước đầu. Để hiểu tăng trưởng, cần biết nhóm truy vấn và trang nào đóng góp.

### 11.1. Branded query clusters

Chia branded queries thành:

- Brand navigation: tên thương hiệu, website, đăng nhập, cửa hàng.
- Brand + product: tên thương hiệu và model/dòng sản phẩm.
- Brand + category: thương hiệu và danh mục.
- Brand + support: bảo hành, sửa chữa, hướng dẫn, hotline.
- Brand + comparison: so sánh với đối thủ.
- Brand + reputation: đánh giá, khiếu nại, phản hồi.

Các nhóm này có mục đích khác nhau. Tăng branded support queries có thể phản ánh lượng khách hàng cần trợ giúp, không nhất thiết là tăng nhu cầu mua mới.

### 11.2. Non-branded query clusters

Có thể phân loại theo:

- Vấn đề: sản phẩm không hoạt động, cách sửa, cách chọn.
- Danh mục: máy lọc nước, thiết bị gia dụng, dịch vụ bảo trì.
- So sánh: loại công nghệ, tính năng, mức giá.
- Giao dịch: mua, giá, khuyến mãi, đặt lịch.
- Địa phương: cửa hàng, dịch vụ hoặc giao hàng theo khu vực.
- Thông tin: hướng dẫn, giải thích, tiêu chuẩn.

### 11.3. Kết nối query với page

Trong Performance report:

1. Chọn branded hoặc non-branded.
2. Mở Queries để xem các truy vấn quan trọng có thể quan sát.
3. Chọn query hoặc nhóm query.
4. Mở Pages để xem URL nhận impression/click.
5. Kiểm tra trang có đáp ứng đúng intent và CTA không.
6. So sánh cùng nhóm page giữa hai kỳ.

Nhớ rằng query table có thể thiếu truy vấn ẩn danh và bị giới hạn số dòng. Một trang có thể nhận traffic từ nhiều query không được hiển thị trong bảng.

### 11.4. Đọc cannibalization trong từng nhóm

Nếu nhiều URL xuất hiện cho một branded query hoặc non-branded query, không tự động kết luận cannibalization. Kiểm tra các URL có vai trò khác nhau không, canonical nào được chọn và trang nào phù hợp intent nhất.

## 12. Phân tích theo quốc gia, thiết bị và search type

Brand awareness và cách người dùng gọi thương hiệu có thể khác nhau giữa thị trường.

### 12.1. Theo quốc gia

So sánh branded/non-branded theo country để phát hiện:

- Thị trường có brand demand cao.
- Quốc gia có non-brand visibility còn thấp.
- Tên thương hiệu được viết theo biến thể địa phương.
- Sự khác nhau giữa truy vấn ngôn ngữ địa phương và tiếng Anh.
- Thị trường có branded clicks giảm sau thay đổi phân phối hoặc chiến dịch.

Country trong Search Console phản ánh nơi truy vấn phát sinh, không phải địa chỉ giao hàng hay nơi doanh nghiệp đặt trụ sở.

### 12.2. Theo thiết bị

Branded query có thể có tỷ lệ mobile cao do người dùng tìm cửa hàng, hotline hoặc đăng nhập. Non-branded informational query có thể có tỷ lệ desktop cao hơn trong một số ngành. Đây là giả thuyết cần xác minh bằng dữ liệu.

### 12.3. Theo search type

Bộ lọc branded có thể áp dụng cho các search type hỗ trợ trong Search results report. Khi so sánh, tách Web, Image, Video và News vì mục đích tìm kiếm, quy tắc click/impression và loại nội dung khác nhau.

## 13. Kết hợp Search Console với GA4, CRM và dữ liệu kinh doanh

Search Console cho biết query branded/non-branded đã tạo clicks và impressions. Để biết người dùng làm gì sau click, cần dữ liệu website và hệ thống kinh doanh.

### 13.1. Ghép theo landing page và thời gian

Một cách thực tế:

1. Xuất dữ liệu clicks theo nhóm branded/non-branded và landing page khi dữ liệu cho phép.
2. Dùng landing page trong GA4 để phân tích sessions, engagement và conversion.
3. So sánh cùng khoảng thời gian, thị trường và loại trang.
4. Ghi rõ Search Console và GA4 có khác biệt về timezone, consent, attribution và cách đếm.

Không thể ghép từng click Search Console với từng user/session GA4 chỉ bằng báo cáo tổng hợp. Đây là phân tích theo nhóm, không phải nối danh tính người dùng.

### 13.2. KPI sau click

| KPI | Branded landing | Non-branded landing |
|---|---|---|
| Sessions | Phiên đến từ truy vấn branded theo phương pháp ghép dữ liệu | Phiên đến từ truy vấn non-branded theo phương pháp ghép dữ liệu |
| Engagement | Mức độ tương tác | Mức độ tương tác |
| Conversion rate | Tỷ lệ hoàn tất hành động | Tỷ lệ hoàn tất hành động |
| Revenue/lead | Giá trị đơn hàng hoặc lead | Giá trị đơn hàng hoặc lead |
| New/returning | Phân tích từ analytics nếu có | Phân tích từ analytics nếu có |

GA4 không tự động biết chính xác query Search Console của từng session trong mọi trường hợp. Nếu dùng phương pháp suy luận theo landing page, cần ghi rõ đó là proxy và có thể gộp nhiều query.

### 13.3. Đối chiếu CRM và đơn hàng

Để đánh giá chất lượng lead/đơn hàng:

- Ghi nhận landing page đầu tiên.
- Lưu source/medium và campaign khi consent cho phép.
- Phân biệt lead mới, lead quay lại và lead đủ điều kiện.
- Đối chiếu transaction ID, doanh thu và trạng thái đơn.
- Giữ nguyên currency gốc và quy tắc quy đổi.
- Không dùng quốc gia người dùng thay cho thị trường giao dịch.

### 13.4. Không nhầm branded search với direct traffic

Người dùng có thể gõ tên miền trực tiếp mà không qua Google Search; đó thường là direct theo cách phân loại analytics. Ngược lại, người dùng có thể tìm tên thương hiệu trên Google rồi nhấp website; đó là organic search branded trong Search Console.

Hai nguồn này có thể liên quan đến nhận diện thương hiệu nhưng không thể cộng hoặc thay thế trực tiếp cho nhau.

## 14. Đo brand awareness mà không phóng đại kết luận

Branded query trends là một tín hiệu về nhu cầu tìm kiếm có tên thương hiệu, không phải phép đo toàn diện về nhận biết thương hiệu.

### 14.1. Tín hiệu nên theo dõi

- Branded impressions và clicks.
- Branded click share trong tổng branded + non-branded được phân loại.
- Xu hướng theo quốc gia và ngôn ngữ.
- Các nhóm query brand + product/support/review.
- Direct traffic và branded paid search từ hệ thống analytics/ads riêng.
- Search volume từ nguồn nghiên cứu từ khóa hoặc Google Trends nếu phù hợp.
- Khảo sát brand awareness hoặc brand lift nếu có thiết kế đo lường.

### 14.2. Ghi chú các yếu tố gây nhiễu

Branded search có thể thay đổi do:

- Chiến dịch quảng cáo.
- PR và earned media.
- Người nổi tiếng/đối tác nhắc thương hiệu.
- Ra mắt hoặc ngừng sản phẩm.
- Thay đổi phân phối và cửa hàng.
- Khuyến mãi và mùa vụ.
- Sự cố dịch vụ hoặc làn sóng khiếu nại.
- Thay đổi tên thương hiệu, domain hoặc cách viết.

Ghi chú campaign dates và sự kiện vào báo cáo để giải thích biến động. Không quy toàn bộ mức tăng branded clicks cho SEO nếu không có thiết kế phân tích phù hợp.

### 14.3. Dùng nhóm đối chứng khi có thể

Nếu muốn đánh giá chiến dịch thương hiệu:

- So sánh trước/sau chiến dịch.
- So sánh thị trường có chiến dịch với thị trường tương tự không chạy.
- Kiểm tra cùng kỳ năm trước.
- Theo dõi branded và non-branded riêng.
- Kiểm tra paid, direct và referral cùng thời gian.

Đây vẫn là phân tích quan sát nếu không có thiết kế thử nghiệm hoặc phương pháp kiểm soát yếu tố gây nhiễu. Hãy diễn giải là mối liên hệ/xu hướng khi chưa chứng minh được nhân quả.

## 15. Ví dụ thực hành: branded tăng nhưng non-branded giảm

Một website thương mại điện tử theo dõi Search Console trong hai kỳ có cùng độ dài, cùng property và search type. Số liệu dưới đây là giả định.

### 15.1. Dữ liệu ban đầu

| Metric | Kỳ A | Kỳ B |
|---|---:|---:|
| Branded clicks | 4.000 | 5.000 |
| Non-branded clicks | 6.000 | 5.400 |
| Branded impressions | 40.000 | 50.000 |
| Non-branded impressions | 300.000 | 270.000 |

### 15.2. Tính tỷ trọng branded clicks

Kỳ A:

\[
\frac{4.000}{4.000+6.000}\times100\%=40\%
\]

Kỳ B:

\[
\frac{5.000}{5.000+5.400}\times100\%\approx48,08\%
\]

Tỷ trọng branded clicks tăng khoảng 8,08 điểm phần trăm.

### 15.3. Tính tăng trưởng từng nhóm

Branded clicks:

\[
\frac{5.000-4.000}{4.000}\times100\%=25\%
\]

Non-branded clicks:

\[
\frac{5.400-6.000}{6.000}\times100\%=-10\%
\]

Tổng clicks tăng từ 10.000 lên 10.400, tức tăng 4%. Tuy nhiên, tăng trưởng tổng che khuất việc non-branded clicks giảm 10%.

### 15.4. Đặt giả thuyết

- Chiến dịch thương hiệu hoặc PR có thể làm branded demand tăng.
- Một nhóm non-branded pages có thể mất visibility.
- Non-branded query mix có thể thay đổi theo mùa vụ.
- Đối thủ có thể tăng hiện diện cho các truy vấn danh mục.
- Bộ lọc branded có thể phân loại nhầm một số truy vấn cần kiểm tra.

### 15.5. Phân tích tiếp

1. So sánh non-branded impressions/clicks theo query cluster.
2. Mở Pages để xác định URL mất traffic.
3. Phân đoạn country/device.
4. Kiểm tra position và CTR của nhóm non-brand.
5. Đối chiếu lịch campaign/PR với branded growth.
6. Kiểm tra analytics/CRM để xem conversion và doanh thu thay đổi ra sao.
7. Lấy mẫu query để kiểm tra phân loại branded/non-branded.

### 15.6. Kết luận đúng mức

Dữ liệu cho thấy branded clicks tăng và non-branded clicks giảm trong kỳ quan sát. Chưa đủ cơ sở để nói chiến dịch thương hiệu gây ra mức tăng hoặc SEO non-brand thất bại. Cần tìm nguyên nhân theo query, page, thị trường và đối chiếu các hoạt động marketing.

## 16. Quy trình báo cáo branded/non-branded định kỳ

### Bước 1 — Chốt phạm vi

- Property.
- Search type.
- Date range.
- Country/device filters.
- Aggregation và timezone.

### Bước 2 — Kiểm tra phương pháp phân loại

- Dùng branded filter của Search Console nếu property đủ điều kiện.
- Nếu dùng API, kiểm tra `brandedClassification` và các giới hạn request.
- Nếu dùng regex, ghi rõ lexicon, quy tắc và mức độ bao phủ.
- Lấy mẫu kiểm tra các truy vấn quan trọng.

### Bước 3 — Thu thập metric

Cho từng nhóm, ghi:

- Clicks.
- Impressions.
- CTR.
- Average position.
- Growth rate so với kỳ trước/cùng kỳ.
- Click share và impression share.

### Bước 4 — Phân đoạn

- Query clusters.
- Pages.
- Country.
- Device.
- Search type.
- Intent.

### Bước 5 — Kết nối dữ liệu sau click

- Sessions và engagement theo landing page.
- Conversion, lead quality và revenue.
- New/returning từ analytics, nếu có.
- CRM/order status.

### Bước 6 — Diễn giải và ghi giới hạn

- Ghi yếu tố campaign/PR/mùa vụ.
- Nêu query ẩn danh và truncation.
- Ghi trường hợp classifier có thể nhầm.
- Phân biệt chỉ số quan sát được với giả thuyết nguyên nhân.

### Bước 7 — Chọn hành động

- Với non-brand: cải thiện coverage chủ đề, intent và landing pages.
- Với brand: cải thiện trang điều hướng, sản phẩm, hỗ trợ và trải nghiệm thương hiệu.
- Với cả hai: kiểm tra kỹ thuật, nội dung, snippet và conversion funnel.

## 17. Những lỗi thường gặp

- **Coi branded traffic là khách hàng cũ:** query không cho biết lịch sử quan hệ của từng người.
- **Coi non-branded traffic là người dùng mới:** khách hàng hiện tại cũng tìm bằng truy vấn chung.
- **Coi branded clicks là tổng brand awareness:** bỏ qua paid, direct, social, offline và các công cụ tìm kiếm khác.
- **Coi branded filter là chính xác tuyệt đối:** bỏ qua khả năng phân loại nhầm.
- **Coi thiếu filter là không có branded query:** quên điều kiện top-level property và volume.
- **Dùng regex như bộ phân loại hoàn chỉnh:** bỏ lỡ biến thể, lỗi gõ, sản phẩm đặc trưng và truy vấn đa ngôn ngữ.
- **Tính tỷ trọng từ query table rồi so với tổng chart:** bỏ qua query ẩn danh và truncation.
- **Cộng dữ liệu khác search type hoặc date range:** tạo mẫu số không tương thích.
- **Nhầm brand query với navigational query:** bỏ qua review, support, comparison và transactional intent.
- **Gộp tên đối thủ vào non-brand một cách máy móc:** mất nhóm truy vấn so sánh có giá trị riêng.
- **Dùng branded CTR làm benchmark cho non-brand:** bỏ qua khác biệt về intent và mức độ quen thuộc.
- **Quy mức tăng branded cho SEO:** không kiểm tra chiến dịch và yếu tố bên ngoài.
- **Dùng GSC để kết luận user mới/returning:** vượt quá dữ liệu công cụ cung cấp.
- **Ghép query với từng user GA4:** tạo cảm giác có dữ liệu cá nhân mà báo cáo không cung cấp.
- **Không kiểm tra landing page:** bỏ qua việc branded/non-brand có thể dẫn đến loại trang khác nhau.
- **Không ghi lại taxonomy:** làm kết quả phân loại thay đổi không nhất quán giữa các kỳ.

## 18. Checklist phân tích

### Phạm vi và phân loại

- [ ] Đúng Search Console property và search type.
- [ ] Kiểm tra property có đủ điều kiện branded filter.
- [ ] Dùng cùng date range và filter khi so sánh hai nhóm.
- [ ] Hiểu cách Google nhận diện brand, biến thể và sản phẩm đặc trưng.
- [ ] Lấy mẫu kiểm tra các query phân loại đáng ngờ.
- [ ] Nếu dùng regex, lưu brand lexicon và quy tắc xử lý từ mơ hồ.

### Dữ liệu và công thức

- [ ] Ghi clicks, impressions, CTR và average position riêng cho từng nhóm.
- [ ] Tính click share/impression share trên cùng phạm vi.
- [ ] Tính growth rate với mẫu số kỳ trước phù hợp.
- [ ] Không lấy query table làm tổng đầy đủ.
- [ ] Ghi giới hạn anonymized queries và data truncation.
- [ ] Nếu dùng API, kiểm tra giới hạn `brandedClassification` và query filter.

### Phân tích kinh doanh

- [ ] Tách branded query theo product, support, review và comparison.
- [ ] Tách non-brand theo intent và topic cluster.
- [ ] Phân tích page, country, device và search type.
- [ ] Đối chiếu campaign, PR, mùa vụ và sự kiện.
- [ ] Kết nối landing page với GA4/CRM/order data ở cấp tổng hợp.
- [ ] Không suy luận new/returning trực tiếp từ brand classification.

### Báo cáo và hành động

- [ ] Ghi rõ phương pháp phân loại và thời gian dữ liệu.
- [ ] Tách số liệu quan sát khỏi giả thuyết nguyên nhân.
- [ ] Xác định nhóm URL/query tạo biến động.
- [ ] Đề xuất hành động riêng cho brand và non-brand.
- [ ] Đo lại bằng cùng phạm vi và phương pháp.

## 19. Tài liệu chính thức nên tham khảo

Các tính năng và giới hạn Search Console có thể thay đổi. Khi triển khai báo cáo, hãy đối chiếu tài liệu hiện hành:

- [Introducing the branded queries filter in Search Console](https://developers.google.com/search/blog/2025/11/search-console-branded-filter): định nghĩa branded query, cách phân loại AI-assisted và điều kiện khả dụng.
- [Performance report: Common tasks and use cases](https://support.google.com/webmasters/answer/17010961): hướng dẫn dùng branded/non-branded filter và đo brand awareness.
- [Performance report: Dimensions and data groupings](https://support.google.com/webmasters/answer/17011259): giới hạn query ẩn danh, truncation và branded classification.
- [New filtering and reporting capabilities in the Search Analytics API](https://developers.google.com/search/blog/2026/11/search-analytics-api-update): hỗ trợ branded classification trong API từ tháng 11/2026.
- [Search Analytics API reference](https://developers.google.com/webmaster-tools/v1/searchanalytics/query): filter `brandedClassification`, giá trị hỗ trợ và giới hạn kết hợp filter.

## Kết luận

Phân biệt branded và non-branded giúp hiểu cơ cấu nhu cầu tìm kiếm có tên thương hiệu và khả năng tiếp cận truy vấn chung. Branded traffic thường phản ánh người dùng đang tìm thương hiệu hoặc sản phẩm đặc trưng; non-branded traffic cho thấy website xuất hiện cho nhu cầu không nêu thương hiệu. Hai nhóm không tương đương với khách hàng cũ và người dùng mới. Hãy ưu tiên bộ lọc branded của Search Console khi property đủ điều kiện, kiểm tra mẫu phân loại và dùng API `brandedClassification` cho báo cáo tự động nếu phù hợp. Khi phải dùng regex, ghi rõ lexicon và coi kết quả là ước lượng vì query ẩn danh và truncation làm danh sách không đầy đủ. Cuối cùng, phân tích clicks, impressions, CTR và position cùng query intent, landing page, quốc gia, thiết bị, campaign, GA4 và CRM; chỉ kết luận điều mà dữ liệu thực sự chứng minh.
