# Xây dựng taxonomy, nhãn và điều hướng dễ hiểu

Kiến trúc website không chỉ là cách sắp xếp thư mục hoặc đặt URL. Đó là cách doanh nghiệp tổ chức thông tin, đặt tên cho các nhóm nội dung và giúp người dùng di chuyển giữa những phần liên quan để hoàn thành mục tiêu. Một website có taxonomy rõ ràng, nhãn dễ hiểu và hệ thống điều hướng nhất quán giúp khách truy cập tìm đúng thông tin, đồng thời giúp công cụ tìm kiếm khám phá mối quan hệ giữa các trang.

Trong SEO, cấu trúc nội dung và liên kết nội bộ ảnh hưởng đến khả năng khám phá trang, cách công cụ tìm kiếm hiểu chủ đề và cách người dùng tiếp tục hành trình. Tuy nhiên, taxonomy tốt không phải là tạo thật nhiều danh mục, thẻ hoặc cấp thư mục. Nó cần phản ánh cách khách hàng hiểu sản phẩm và vấn đề, phù hợp với quy mô nội dung, hỗ trợ vận hành và có thể mở rộng khi website phát triển.

Bài học này giải thích cách thiết kế taxonomy, lựa chọn nhãn, xây dựng điều hướng chính và phụ, sử dụng breadcrumb và liên kết theo ngữ cảnh, cũng như quản lý bộ lọc để kiến trúc website vừa dễ dùng vừa thân thiện với SEO.

## 1. Taxonomy, nhãn và điều hướng là gì?

Ba khái niệm có liên quan nhưng giữ vai trò khác nhau:

- **Taxonomy (hệ thống phân loại):** tập hợp các khái niệm, nhóm, thuộc tính và mối quan hệ dùng để tổ chức nội dung hoặc sản phẩm. Ví dụ, cửa hàng thể thao phân loại sản phẩm theo loại giày, mục đích sử dụng, thương hiệu và địa hình.
- **Nhãn (label):** từ ngữ hiển thị để gọi tên một mục, danh mục, liên kết, nút hoặc bộ lọc. Ví dụ: “Giày chạy bộ”, “Hướng dẫn chọn size”, “Sắp xếp theo giá”.
- **Điều hướng (navigation):** hệ thống các thành phần và liên kết giúp người dùng biết mình đang ở đâu, có thể đi đâu và làm cách nào để đến nội dung cần tìm. Ví dụ: menu chính, menu phụ, breadcrumb, liên kết trong bài và chân trang.

Có thể hình dung mối quan hệ như sau:

```text
Nhu cầu và mô hình nội dung
          |
          v
Taxonomy: các nhóm và quan hệ
          |
          v
Nhãn: tên gọi dễ hiểu cho từng mục
          |
          v
Điều hướng: cách người dùng truy cập các mục
          |
          v
Trang nội dung, sản phẩm và hành động
```

Ví dụ, taxonomy của một website giáo dục có thể có nhóm “SEO”, bên trong gồm “Nghiên cứu từ khóa”, “Kiến trúc website” và “Đo lường”. Nhãn hiển thị trong menu có thể là “Nghiên cứu từ khóa”. Điều hướng chính cho phép người học mở nhóm SEO; breadcrumb cho biết họ đang ở bài “Xây dựng taxonomy, nhãn và điều hướng dễ hiểu”.

Taxonomy là mô hình tổ chức ở phía sau; menu hoặc breadcrumb là một số cách trình bày mô hình đó. Không nhất thiết mọi nhóm taxonomy đều phải xuất hiện trong menu, và một trang có thể được tiếp cận qua nhiều đường dẫn phù hợp.

## 2. Vì sao taxonomy và điều hướng quan trọng với SEO?

Một kiến trúc tốt tạo lợi ích cho cả người dùng, đội ngũ vận hành và công cụ tìm kiếm.

### 2.1. Giúp người dùng tìm đúng nội dung

Người dùng thường không biết chính xác URL hoặc tên nội bộ của một tài liệu. Họ dựa vào các nhóm quen thuộc, nhãn và liên kết để định hướng. Taxonomy rõ ràng giúp họ:

- Hiểu website có những chủ đề, sản phẩm hoặc dịch vụ nào.
- Nhận ra danh mục phù hợp với nhu cầu.
- Thu hẹp lựa chọn bằng thuộc tính và bộ lọc.
- Biết mình đang ở vị trí nào trong cấu trúc.
- Tìm nội dung liên quan hoặc bước tiếp theo mà không phải quay lại tìm kiếm từ đầu.

Nếu nhãn mơ hồ, danh mục chồng chéo hoặc menu quá phức tạp, người dùng có thể bỏ cuộc dù website có nội dung tốt.

### 2.2. Hỗ trợ khám phá và thu thập dữ liệu

Bot tìm kiếm khám phá nhiều URL thông qua liên kết, sitemap và các nguồn khác. Liên kết nội bộ rõ ràng giúp bot tìm thấy trang quan trọng và hiểu mối quan hệ giữa các trang. Một trang chỉ tồn tại trong CMS nhưng không có liên kết nội bộ phù hợp có thể khó được phát hiện hoặc ít được ưu tiên khám phá hơn.

Điều hướng không bảo đảm một trang sẽ được lập chỉ mục hoặc xếp hạng. Khả năng lập chỉ mục còn phụ thuộc mã trạng thái, chỉ thị robots, canonical, chất lượng nội dung, khả năng truy cập và các tín hiệu khác. Tuy nhiên, kiến trúc và liên kết nội bộ là những yếu tố website có thể chủ động thiết kế.

### 2.3. Làm rõ mối quan hệ chủ đề

Trang danh mục có thể giới thiệu một chủ đề rộng; trang con trả lời câu hỏi cụ thể; trang sản phẩm hoặc dịch vụ đáp ứng ý định giao dịch. Liên kết giữa các trang liên quan giúp người dùng và công cụ tìm kiếm hiểu được cách nội dung hỗ trợ lẫn nhau.

Ví dụ, trang “Giày chạy bộ” có thể liên kết đến “Giày chạy bộ cho người mới”, “Cách chọn size giày chạy bộ”, “Giày trail” và các sản phẩm phù hợp. Các bài hướng dẫn có thể liên kết đến danh mục hoặc sản phẩm khi đó là bước tiếp theo tự nhiên.

### 2.4. Hỗ trợ mở rộng website mà không mất kiểm soát

Khi số lượng bài viết, sản phẩm, khu vực hoặc ngôn ngữ tăng, taxonomy thống nhất giúp nhóm biết nội dung mới thuộc nhóm nào, nhãn nào được phép sử dụng và URL nào cần duy trì. Điều này giảm tình trạng danh mục trùng, thẻ không có mục đích và các trang mồ côi.

## 3. Bắt đầu từ người dùng và nội dung, không bắt đầu từ danh sách từ khóa

Taxonomy nên phản ánh cách khách hàng hiểu lĩnh vực và cách doanh nghiệp cung cấp thông tin. Không nên lấy toàn bộ danh sách từ khóa rồi biến mỗi cụm thành một danh mục.

### 3.1. Xác định nhóm người dùng và nhiệm vụ

Hãy xác định ai truy cập website và họ muốn hoàn thành việc gì:

- Người mới cần hiểu khái niệm hoặc cách bắt đầu.
- Người đang so sánh cần xem tiêu chí, ưu nhược điểm và lựa chọn.
- Người sẵn sàng mua cần tìm sản phẩm, giá, tồn kho hoặc cách đặt dịch vụ.
- Khách hàng hiện tại cần hướng dẫn sử dụng, bảo trì hoặc hỗ trợ.
- Đối tác hoặc nhà tuyển dụng có thể cần một khu vực thông tin riêng.

Một website có thể phục vụ nhiều nhóm, nhưng menu chính không nhất thiết phải liệt kê mọi nhiệm vụ. Hãy xác định những nhóm có nhu cầu thường xuyên và ưu tiên các đường đi quan trọng nhất.

### 3.2. Thu thập ngôn ngữ và câu hỏi thực tế

Các nguồn hữu ích gồm:

- Phỏng vấn khách hàng và nhân viên tư vấn.
- Câu hỏi lặp lại từ bán hàng và hỗ trợ.
- Từ khóa, truy vấn Search Console và gợi ý tìm kiếm.
- Cách người dùng phân loại sản phẩm trong quá trình mua.
- Dữ liệu tìm kiếm nội bộ trên website.
- Kiểm tra SERP và cấu trúc website của các đối thủ phù hợp.
- Phản hồi từ thử nghiệm điều hướng và quan sát hành vi.

Ghi lại cách khách hàng gọi tên nhóm sản phẩm, vấn đề hoặc tài liệu. Nhãn nội bộ như “Solutions”, “Resources”, “Misc” hoặc “Other” có thể quen thuộc với đội ngũ nhưng chưa chắc giúp khách hàng hiểu nội dung bên trong.

### 3.3. Kiểm kê nội dung hiện có

Trước khi thiết kế taxonomy mới, hãy lập danh mục các trang và loại nội dung hiện có:

- Trang chủ, trang giới thiệu và trang liên hệ.
- Danh mục, sản phẩm, dịch vụ và trang địa phương.
- Bài viết, hướng dẫn, tài liệu, video và nghiên cứu.
- FAQ, tài liệu hỗ trợ và trang tải xuống.
- Trang chiến dịch, sự kiện hoặc nội dung theo mùa.

Với mỗi URL, ghi tiêu đề, loại trang, chủ đề, đối tượng, ý định, trạng thái index, traffic và liên kết nội bộ nếu có dữ liệu. Việc kiểm kê giúp nhận ra các trang trùng vai trò, nhóm chưa có trang đại diện và nội dung không còn phù hợp.

### 3.4. Phân biệt loại nội dung và chủ đề

Một bài viết và một trang sản phẩm có thể cùng thuộc chủ đề “Máy lọc không khí”, nhưng khác loại nội dung và mục tiêu. Nên phân biệt:

- **Loại nội dung (content type):** bài viết, sản phẩm, danh mục, trang dịch vụ, tài liệu, video, FAQ.
- **Chủ đề (topic):** SEO, giày chạy bộ, máy lọc không khí, quản lý kho.
- **Đối tượng hoặc bối cảnh:** người mới, doanh nghiệp nhỏ, cửa hàng thời trang, khu vực địa lý.
- **Thuộc tính:** thương hiệu, kích cỡ, màu sắc, giá, công suất hoặc tính năng.

Không nên gộp tất cả vào một cây danh mục. Chủ đề và loại nội dung có thể là hai chiều khác nhau; thuộc tính thường phù hợp với bộ lọc hoặc metadata hơn là tạo ra một nhánh danh mục cho mọi tổ hợp.

## 4. Thiết kế taxonomy theo cấu trúc phù hợp

Không có một mô hình taxonomy duy nhất. Cách tổ chức phụ thuộc loại website, số lượng nội dung, hành vi người dùng và khả năng vận hành.

### 4.1. Taxonomy phân cấp (hierarchical taxonomy)

Taxonomy phân cấp tổ chức nội dung theo quan hệ cha – con. Nhóm rộng chứa các nhóm hẹp hơn.

Ví dụ website bán thiết bị chạy bộ:

```text
Sản phẩm
├── Giày chạy bộ
│   ├── Giày chạy đường nhựa
│   ├── Giày chạy địa hình
│   └── Giày chạy cho người mới
├── Quần áo chạy bộ
│   ├── Áo chạy bộ
│   └── Quần chạy bộ
└── Phụ kiện
    ├── Đồng hồ chạy bộ
    └── Bình nước
```

Ưu điểm:

- Thể hiện quan hệ bao quát và chuyên biệt.
- Hỗ trợ menu, breadcrumb và liên kết nội bộ.
- Dễ xác định vị trí của trang trong cấu trúc.
- Phù hợp với danh mục có nhiều cấp độ rõ ràng.

Hạn chế:

- Có thể trở nên quá sâu nếu phân chia theo mọi thuộc tính.
- Một sản phẩm có thể thuộc nhiều nhóm và gây khó khăn khi chọn một URL duy nhất.
- Cấu trúc có thể phản ánh quan điểm nội bộ thay vì cách khách hàng tìm kiếm.

Chỉ tạo cấp con khi nhóm đó có ý nghĩa, có đủ nội dung hoặc sản phẩm, và giúp người dùng thu hẹp lựa chọn.

### 4.2. Taxonomy theo thuộc tính hoặc khía cạnh (faceted classification)

Với website có nhiều sản phẩm, người dùng thường cần kết hợp nhiều thuộc tính thay vì đi theo một cây danh mục duy nhất.

Ví dụ trong danh mục giày chạy bộ:

- Loại địa hình: đường nhựa, trail.
- Thương hiệu: A, B, C.
- Kích cỡ: 38, 39, 40, 41.
- Màu sắc: đen, trắng, xanh.
- Mức giá: dưới 1 triệu, 1–2 triệu, trên 2 triệu.
- Mục đích: chạy hằng ngày, thi đấu, tập luyện.

Người dùng có thể chọn “Giày trail” + “Thương hiệu A” + “Size 40”. Đây là lọc theo nhiều khía cạnh (facets). Mỗi khía cạnh nên có tập giá trị được định nghĩa rõ và không tạo ra các lựa chọn vô nghĩa.

Không phải mọi tổ hợp lọc đều cần một trang SEO riêng. Các tổ hợp có thể sinh ra lượng URL rất lớn, nhiều trang ít sản phẩm hoặc gần như trùng lặp. Cần xác định những trang lọc nào thực sự đáp ứng nhu cầu tìm kiếm và đáng để cho công cụ tìm kiếm khám phá.

### 4.3. Taxonomy dạng mạng hoặc nhiều chiều

Một nội dung có thể liên quan đến nhiều chủ đề mà không nhất thiết nằm trong một cây phân cấp duy nhất. Ví dụ bài “Cách chọn size giày chạy bộ” có thể liên quan đến giày chạy bộ, người mới, mua hàng online và hướng dẫn sử dụng.

Có thể biểu diễn quan hệ bằng:

- Chủ đề chính và chủ đề liên quan.
- Thẻ có kiểm soát.
- Liên kết theo ngữ cảnh.
- Thuộc tính metadata.
- Trang hub hoặc landing page chuyên biệt.

Không cần tạo nhiều bản sao của cùng một bài để đặt bài vào nhiều nhóm. Có thể giữ một URL ổn định và liên kết bài từ những trang liên quan.

### 4.4. Kết hợp các mô hình

Website thường dùng taxonomy phân cấp cho danh mục chính, thuộc tính cho bộ lọc và liên kết theo chủ đề cho các mối quan hệ chéo. Ví dụ:

```text
Danh mục phân cấp: Giày chạy bộ > Giày trail
Thuộc tính: Thương hiệu A, size 40, màu đen
Chủ đề nội dung: Chọn giày trail cho người mới
Liên kết theo ngữ cảnh: Bài hướng dẫn -> danh mục giày trail
```

Sự kết hợp này giúp người dùng có nhiều cách khám phá mà không buộc mọi mối quan hệ phải trở thành một cấp danh mục.

## 5. Xây dựng quy tắc taxonomy rõ ràng

Một taxonomy dễ mở rộng cần có quy tắc đặt tên, định nghĩa và quản trị. Nếu mỗi biên tập viên tự tạo danh mục theo ý mình, website có thể xuất hiện nhiều nhóm gần nghĩa như “Hướng dẫn”, “Cẩm nang”, “Kiến thức” và “Tips” nhưng không có ranh giới rõ.

### 5.1. Mỗi nhóm cần có định nghĩa

Với mỗi danh mục hoặc nhóm chủ đề, ghi:

- Tên chính thức.
- Mục đích và đối tượng phục vụ.
- Loại nội dung hoặc sản phẩm được đưa vào.
- Điều kiện để một trang thuộc nhóm.
- Những nội dung không thuộc nhóm.
- Nhóm cha, nhóm con và nhóm liên quan.
- Người phụ trách và ngày rà soát.

Ví dụ:

| Thuộc tính | Định nghĩa cho nhóm “Hướng dẫn chọn giày” |
|---|---|
| Mục đích | Giúp người mua chọn mẫu giày phù hợp với nhu cầu và điều kiện sử dụng |
| Đối tượng | Người đang tìm hiểu hoặc cân nhắc mua giày |
| Nội dung phù hợp | Chọn size, chọn theo địa hình, mục đích chạy, ngân sách |
| Không thuộc nhóm | Tin tức thương hiệu, thông báo tuyển dụng, chính sách đổi trả thuần túy |
| Nhóm liên quan | Giày chạy bộ, chăm sóc giày, đánh giá sản phẩm |

### 5.2. Dùng tên nhóm quen thuộc và nhất quán

Tên danh mục nên:

- Ngắn gọn, mô tả đúng nội dung.
- Dùng ngôn ngữ khách hàng quen thuộc.
- Có cùng mức độ khái quát với các nhóm ngang hàng.
- Tránh biệt ngữ nội bộ nếu người dùng không hiểu.
- Tránh trùng tên hoặc gần nghĩa nhưng không có định nghĩa riêng.
- Dùng nhất quán trong menu, breadcrumb, tiêu đề và liên kết.

Ví dụ, trong cùng một cấp danh mục, nên dùng các nhóm cùng loại như “Giày chạy bộ”, “Quần áo chạy bộ”, “Phụ kiện chạy bộ”. Không nên đặt cạnh nhau các mục “Giày chạy bộ”, “Mua hàng”, “Sản phẩm mới” nếu chúng đại diện cho những chiều phân loại khác nhau.

### 5.3. Giữ số cấp vừa đủ

Độ sâu taxonomy phụ thuộc quy mô và cách người dùng tìm thông tin. Một website nhỏ có thể chỉ cần hai cấp; website lớn có thể cần nhiều cấp hơn. Không có quy tắc cứng rằng mọi trang phải cách trang chủ một số lần nhấp nhất định.

Hãy kiểm tra:

- Người dùng có hiểu được quan hệ giữa nhóm cha và nhóm con không?
- Nhóm con có đủ nội dung hoặc sản phẩm không?
- Việc thêm một cấp có giúp thu hẹp lựa chọn không?
- Có thể dùng bộ lọc thay vì tạo thêm danh mục không?
- Trang quan trọng có đường dẫn điều hướng và liên kết nội bộ hợp lý không?

Tránh cấu trúc quá sâu khiến nội dung khó tìm. Cũng tránh đưa tất cả nội dung vào một nhóm quá rộng khiến người dùng phải lọc qua danh sách dài.

### 5.4. Tránh danh mục rỗng và trang phân loại ít giá trị

Danh mục chỉ có một sản phẩm, không có nội dung giới thiệu hoặc không có nhu cầu riêng có thể không đáng xuất hiện trong điều hướng chính. Tương tự, trang thẻ được tạo tự động cho một từ xuất hiện trong bài có thể không cung cấp giá trị bổ sung.

Trước khi tạo danh mục mới, hãy xác định:

1. Có nhu cầu người dùng hoặc mục tiêu điều hướng rõ không?
2. Có đủ nội dung hoặc sản phẩm để trang hữu ích không?
3. Trang có khác biệt đáng kể với danh mục hiện tại không?
4. Có thể duy trì và cập nhật nội dung không?
5. Trang có vai trò trong cấu trúc liên kết và hành trình không?

Nếu chưa đủ điều kiện, có thể dùng thuộc tính, thẻ nội bộ hoặc liên kết theo ngữ cảnh mà không cần tạo trang phân loại công khai.

## 6. Phân biệt danh mục, thẻ và thuộc tính

Ba thành phần này thường bị dùng lẫn lộn, dẫn đến taxonomy rối.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Danh mục (category) | Nhóm nội dung hoặc sản phẩm theo chủ đề chính, thường có phân cấp | Giày chạy bộ, máy lọc không khí, hướng dẫn SEO |
| Thẻ (tag) | Gắn nhãn chủ đề hoặc đặc điểm có thể xuất hiện ở nhiều nhóm | Người mới, bảo trì, mùa mưa, nghiên cứu |
| Thuộc tính (attribute) | Mô tả đặc điểm có giá trị xác định, thường dùng lọc hoặc so sánh | Size 40, màu đen, công suất 40 m², thương hiệu A |

### Khi nào nên dùng danh mục?

Dùng danh mục khi nhóm đó đại diện cho một phần ổn định trong cấu trúc nội dung hoặc danh mục sản phẩm, có vai trò điều hướng và có thể có trang tổng quan riêng.

### Khi nào nên dùng thẻ?

Dùng thẻ khi một nhãn chủ đề áp dụng cho nội dung thuộc nhiều danh mục và giúp người dùng khám phá thêm. Thẻ cần có quy tắc và số lượng kiểm soát; không nên tạo thẻ cho mọi từ khóa hoặc mọi bài viết.

Nếu một thẻ chỉ gắn với một bài và không giúp điều hướng, có thể không cần tạo trang thẻ công khai. Nếu trang thẻ có giá trị, hãy viết phần giới thiệu, chọn nội dung phù hợp và tránh để trang chỉ là danh sách liên kết mỏng.

### Khi nào nên dùng thuộc tính?

Dùng thuộc tính cho các đặc điểm có thể mô tả hoặc lọc nhất quán, đặc biệt trong thương mại điện tử và danh mục dữ liệu. Ví dụ, size, màu, chất liệu, dung tích, công suất, mức giá và tình trạng hàng.

Không nên tạo danh mục riêng cho mọi giá trị thuộc tính. Một danh mục “Giày size 40 màu đen thương hiệu A” có thể không cần thiết nếu người dùng có thể chọn các thuộc tính đó bằng bộ lọc.

## 7. Thiết kế nhãn dễ hiểu và có thể dự đoán

Nhãn là giao diện ngôn ngữ của kiến trúc. Người dùng nhìn nhãn để quyết định có nhấp hay không, vì vậy nhãn cần mô tả đúng điểm đến và phù hợp với cách họ gọi tên nhu cầu.

### 7.1. Nguyên tắc viết nhãn

- **Rõ nghĩa:** người dùng có thể đoán đúng nội dung sau khi nhấp.
- **Cụ thể:** dùng tên nhóm hoặc hành động thay vì từ chung chung như “Khác”, “Xem thêm” khi có thể mô tả rõ hơn.
- **Ngắn gọn:** đủ ngắn để hiển thị trong menu và trên điện thoại.
- **Nhất quán:** các mục ngang cấp dùng cấu trúc và mức độ chi tiết tương tự.
- **Đúng kỳ vọng:** nhãn liên kết phải khớp với tiêu đề và nội dung trang đích.
- **Dễ dịch và bản địa hóa:** tránh lối chơi chữ hoặc thuật ngữ nội bộ khó chuyển sang ngôn ngữ khác.

### 7.2. Nhãn danh mục và nhãn hành động

Hãy phân biệt tên một nhóm với hành động người dùng thực hiện:

| Mục đích | Nhãn phù hợp | Nhãn dễ gây mơ hồ |
|---|---|---|
| Mở danh mục | Giày chạy bộ | Khám phá |
| Xem tài liệu | Hướng dẫn sử dụng | Tài nguyên |
| Xem bảng giá | Bảng giá | Giải pháp |
| Liên hệ | Liên hệ tư vấn | Bắt đầu |
| Lọc sản phẩm | Thương hiệu, Kích cỡ, Màu sắc | Tùy chọn 1, Tùy chọn 2 |
| Xem nội dung hỗ trợ | Trung tâm trợ giúp | Khác |

Các nhãn ngắn như “Giải pháp” hoặc “Khám phá” không phải lúc nào cũng sai; chúng chỉ phù hợp khi ngữ cảnh và cách dùng nhất quán khiến người dùng hiểu được.

### 7.3. Nhãn liên kết (anchor text)

Anchor text là phần văn bản có thể nhấp của một liên kết. Nó giúp người dùng hiểu trang đích và cung cấp ngữ cảnh cho công cụ tìm kiếm.

Thực hành tốt:

- Dùng mô tả ngắn gọn, phản ánh nội dung trang đích.
- Đặt liên kết trong câu hoặc khu vực phù hợp với ngữ cảnh.
- Dùng cùng một nhãn cho cùng một điểm đến khi phù hợp.
- Tránh các liên kết chung chung như “tại đây” nếu có thể diễn đạt rõ hơn.
- Không nhồi cùng một từ khóa chính xác vào mọi liên kết.
- Không tạo liên kết chỉ để thao túng thứ hạng; liên kết cần hữu ích cho người đọc.

Ví dụ, trong bài về chọn giày chạy bộ, liên kết “xem hướng dẫn đo chân và chọn size giày” rõ nghĩa hơn “nhấp vào đây”. Anchor text nên tự nhiên và không cần lặp nguyên văn một cụm từ ở mọi vị trí.

### 7.4. Nhãn bộ lọc và trạng thái

Nhãn bộ lọc cần cho người dùng biết thuộc tính nào đang được chọn và giá trị đó có nghĩa gì. Ví dụ:

- Thương hiệu: Nike, Adidas, Asics.
- Kích cỡ: 38, 39, 40.
- Mức giá: Dưới 1 triệu đồng, 1–2 triệu đồng.
- Địa hình: Đường nhựa, Đường mòn.

Trạng thái lọc nên hiển thị rõ, có thể bỏ chọn và có cách xóa tất cả bộ lọc. Không dùng nhãn nội bộ hoặc mã dữ liệu như `brand_01`, `size_m` trong giao diện người dùng.

## 8. Xây dựng điều hướng chính và phụ

Điều hướng cần hỗ trợ những nhiệm vụ quan trọng nhất và xuất hiện nhất quán trên các trang.

### 8.1. Điều hướng chính (primary navigation)

Menu chính thường chứa các khu vực cấp cao mà người dùng cần truy cập thường xuyên. Ví dụ website B2B có thể gồm:

```text
Trang chủ
Sản phẩm
Giải pháp theo ngành
Tài nguyên
Bảng giá
Liên hệ
```

Không có số mục tối ưu cố định. Hãy chọn theo ưu tiên kinh doanh và nhu cầu người dùng. Nếu có quá nhiều mục cấp cao, nhóm chúng thành các khu vực rõ ràng; nếu quá ít, người dùng có thể không tìm thấy nội dung quan trọng.

### 8.2. Điều hướng phụ (secondary navigation)

Điều hướng phụ giúp người dùng khám phá các mục trong một khu vực, chẳng hạn menu con trong “Tài nguyên” gồm “Hướng dẫn”, “Nghiên cứu”, “Webinar” và “Tài liệu”.

Menu con nên phản ánh quan hệ cha – con thực tế. Tránh tạo nhiều cấp chỉ vì có nhiều bài viết; có thể dùng trang hub hoặc liên kết theo chủ đề để dẫn đến nội dung sâu hơn.

### 8.3. Điều hướng theo ngữ cảnh (contextual navigation)

Đây là các liên kết nằm trong nội dung, thường dẫn đến tài liệu giải thích thêm, sản phẩm liên quan hoặc bước tiếp theo. Chúng đặc biệt hữu ích khi người dùng cần đi từ thông tin tổng quan đến câu trả lời chi tiết.

Ví dụ:

- Bài “Cách chọn size giày chạy bộ” liên kết đến bảng size theo thương hiệu.
- Bài “Nguyên nhân tồn kho sai lệch” liên kết đến hướng dẫn kiểm kê.
- Trang sản phẩm liên kết đến chính sách đổi trả và hướng dẫn bảo quản.

Liên kết theo ngữ cảnh cần có lý do rõ ràng. Không cần chèn liên kết vào mọi lần xuất hiện của một thuật ngữ.

### 8.4. Điều hướng chân trang (footer navigation)

Footer thường chứa thông tin liên hệ, chính sách, giới thiệu, điều khoản, hỗ trợ và một số đường dẫn quan trọng. Không nên dùng footer làm nơi nhồi hàng trăm liên kết từ khóa hoặc danh mục địa phương.

Những liên kết trong footer vẫn có thể được người dùng và bot khám phá, vì vậy cần bảo đảm chúng hợp lệ và dẫn đến trang có ích.

### 8.5. Menu di động

Trên điện thoại, menu thường được thu gọn thành nút mở rộng hoặc thanh điều hướng. Cần bảo đảm:

- Nút mở menu có nhãn dễ hiểu và có thể thao tác bằng bàn phím hoặc công nghệ hỗ trợ.
- Người dùng biết mục nào mở submenu và mục nào dẫn đến trang.
- Menu không che khuất nội dung hoặc khó đóng.
- Các liên kết quan trọng không biến mất hoàn toàn khỏi phiên bản di động.
- Nội dung và liên kết quan trọng vẫn có thể được khám phá khi menu đóng.

Không nên triển khai menu chỉ hoạt động khi rê chuột nếu người dùng di động không thể truy cập. Các mục điều hướng cần là liên kết hoặc nút có ngữ nghĩa phù hợp.

## 9. Breadcrumb và dấu hiệu vị trí

Breadcrumb là chuỗi liên kết cho biết vị trí hiện tại của trang trong cấu trúc website. Ví dụ:

```text
Trang chủ > Sản phẩm > Giày chạy bộ > Giày trail
```

Breadcrumb giúp người dùng:

- Biết mình đang ở đâu.
- Quay lại danh mục cha.
- Khám phá các nhóm nội dung cùng cấp hoặc rộng hơn.

### 9.1. Cách thiết kế breadcrumb

- Thể hiện thứ bậc có ý nghĩa với người dùng.
- Dùng nhãn thống nhất với tên danh mục.
- Các cấp cha nên là liên kết khi có trang tương ứng.
- Trang hiện tại nên được nhận diện rõ và thường không cần tự liên kết.
- Trên màn hình nhỏ, trình bày gọn và tránh tràn ngang khó đọc.
- Không đưa mọi bộ lọc hoặc tham số vào breadcrumb nếu chúng không phải cấp taxonomy.

Breadcrumb không nhất thiết phải phản ánh toàn bộ đường đi người dùng vừa nhấp qua. Một trang có thể được truy cập từ nhiều nơi; breadcrumb nên thể hiện cấu trúc chính thức hoặc đường phân cấp phù hợp, nhất quán.

### 9.2. Breadcrumb và SEO

Breadcrumb cung cấp liên kết nội bộ và ngữ cảnh phân cấp. Công cụ tìm kiếm có thể dùng thông tin này để hiểu cấu trúc trang và trong một số trường hợp hiển thị đường dẫn dạng breadcrumb trên SERP. Cách hiển thị phụ thuộc nền tảng và thiết bị; triển khai breadcrumb không bảo đảm kết quả tìm kiếm sẽ hiển thị đúng dạng mong muốn.

Có thể dùng dữ liệu có cấu trúc `BreadcrumbList` khi phù hợp. Dữ liệu phải khớp với breadcrumb người dùng nhìn thấy và tuân thủ cú pháp của schema. Dữ liệu có cấu trúc không thay thế liên kết HTML thực tế và không bảo đảm rich result.

Ví dụ JSON-LD minh họa:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "name": "Trang chủ",
      "item": "https://example.vn/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "Sản phẩm",
      "item": "https://example.vn/san-pham/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Giày chạy bộ",
      "item": "https://example.vn/san-pham/giay-chay-bo/"
    }
  ]
}
</script>
```

Đây là ví dụ cấu trúc; URL và tên phải được thay bằng dữ liệu thật của website. Không khai báo đường dẫn giả hoặc cấp danh mục không tồn tại.

## 10. Thiết kế cấu trúc URL phù hợp với taxonomy

URL nên dễ đọc, ổn định và phản ánh tài nguyên. Một cấu trúc minh họa:

```text
/san-pham/
/san-pham/giay-chay-bo/
/san-pham/giay-chay-bo/giay-trail/
/huong-dan/chon-size-giay-chay-bo/
```

Path có thể phản ánh phân cấp, nhưng không bắt buộc phải sao chép toàn bộ taxonomy. Có website dùng URL ngắn cho sản phẩm dù sản phẩm xuất hiện trong nhiều danh mục. Điều quan trọng là URL ổn định, có thể truy cập, có liên kết nhất quán và không tạo nhiều bản sao nội dung không cần thiết.

### 10.1. Quy tắc URL nên thống nhất

- Dùng slug mô tả nội dung, tránh chuỗi mã khó hiểu nếu không cần thiết.
- Chọn quy ước chữ thường và dấu gạch nối nhất quán.
- Quyết định cách dùng dấu gạch chéo cuối và chuyển hướng biến thể nếu cần.
- Tránh thay đổi URL thường xuyên chỉ để thêm từ khóa.
- Không đưa mọi thuộc tính lọc vào path nếu chúng tạo quá nhiều tổ hợp khó quản lý.
- Dùng canonical phù hợp khi có nhiều URL thể hiện nội dung tương đương.

### 10.2. Không nhầm taxonomy với URL

Taxonomy là cách phân loại logic; URL là địa chỉ truy cập. Một bài viết có thể thuộc chủ đề “SEO” và có URL `/kien-thuc/cau-truc-website/` mà không cần lồng toàn bộ đường dẫn danh mục. Một sản phẩm có thể xuất hiện trong nhiều bộ sưu tập nhưng vẫn dùng một URL chuẩn.

Nếu di chuyển URL, cần lập bản đồ URL cũ và mới, chuyển hướng vĩnh viễn phù hợp khi tài nguyên thực sự chuyển địa chỉ, cập nhật liên kết nội bộ và sitemap, rồi theo dõi lỗi sau triển khai. Không nên đổi taxonomy và URL hàng loạt nếu chưa đánh giá tác động.

## 11. Quản lý bộ lọc và điều hướng theo khía cạnh

Bộ lọc giúp người dùng thu hẹp danh sách sản phẩm hoặc nội dung. Tuy nhiên, nó cũng có thể tạo ra rất nhiều URL và đường dẫn mà bot có thể khám phá.

### 11.1. Thiết kế bộ lọc theo nhu cầu

Chỉ đưa vào những thuộc tính có ích cho quyết định của người dùng. Ví dụ danh mục máy lọc không khí có thể lọc theo:

- Diện tích phòng phù hợp.
- Công nghệ lọc.
- Độ ồn.
- Công suất hoặc lưu lượng gió.
- Giá và thương hiệu.
- Tình trạng còn hàng.

Tên thuộc tính phải rõ, đơn vị phải nhất quán và giá trị lọc phải chính xác. Không tạo bộ lọc mà dữ liệu không được duy trì.

### 11.2. Nguy cơ bùng nổ URL

Nếu danh mục có 5 thương hiệu, 6 mức kích cỡ, 4 màu và 3 cách sắp xếp, các tổ hợp có thể tạo ra rất nhiều URL. Khi thêm phân trang và tham số theo dõi, số biến thể còn tăng.

Không phải URL lọc nào cũng có giá trị tìm kiếm riêng. Một số chỉ thay đổi thứ tự, một số tạo danh sách rất ít sản phẩm, một số có thể trùng nội dung với danh mục gốc. Nếu tất cả đều được liên kết như trang độc lập, website có thể lãng phí tài nguyên crawl và làm khó việc quản trị canonical, sitemap và báo cáo.

### 11.3. Xác định tổ hợp lọc nào đáng để lập chỉ mục

Đánh giá từng nhóm dựa trên:

- Có nhu cầu tìm kiếm thực tế và phù hợp không?
- SERP có hiển thị trang danh mục hoặc trang lọc tương tự không?
- Trang có đủ sản phẩm hoặc nội dung hữu ích không?
- Tiêu đề, mô tả, nội dung và URL có thể ổn định không?
- Doanh nghiệp có thể duy trì dữ liệu, tồn kho và trải nghiệm không?
- Trang có khác biệt đủ rõ với danh mục gốc hoặc các tổ hợp khác không?

Ví dụ, “giày trail” có thể đáng làm thành danh mục ổn định nếu có nhiều sản phẩm và nhu cầu riêng. Tổ hợp “giày trail + size 40 + màu đen + sắp xếp giá tăng dần” thường chỉ là trạng thái lọc cá nhân, không nhất thiết cần một trang SEO độc lập.

### 11.4. Kiểm soát crawl và index có chủ đích

Các biện pháp có thể bao gồm:

- Chỉ liên kết đến những trang lọc có giá trị và tránh tạo đường dẫn qua mọi tổ hợp.
- Dùng quy tắc tham số và URL nhất quán để giảm biến thể không cần thiết.
- Dùng canonical như tín hiệu cho URL tương đương khi phù hợp.
- Dùng `noindex` cho trang không nên xuất hiện trong chỉ mục nếu bot có thể truy cập và đọc chỉ thị.
- Quản lý robots.txt để kiểm soát crawl theo mục tiêu kỹ thuật, hiểu rằng chặn crawl có thể khiến bot không đọc được canonical hoặc `noindex` trên URL đó.
- Giữ sitemap tập trung vào URL chuẩn, quan trọng và có thể lập chỉ mục.

Không áp dụng một quy tắc chung cho tất cả tham số. Bộ lọc có thể tạo trang hữu ích trong một website nhưng chỉ tạo trạng thái tạm thời trong website khác. Cần thử nghiệm và theo dõi crawl, index, traffic và chuyển đổi.

## 12. Liên kết nội bộ để kết nối taxonomy

Liên kết nội bộ là đường đi giữa các trang trên cùng website. Một hệ thống liên kết tốt giúp người dùng tiếp tục hành trình và giúp bot khám phá những trang có liên quan.

### 12.1. Các nhóm liên kết quan trọng

- **Liên kết phân cấp:** từ trang chủ đến danh mục, từ danh mục đến trang con.
- **Liên kết theo ngữ cảnh:** giữa những nội dung giải thích hoặc hỗ trợ lẫn nhau.
- **Liên kết liên quan:** từ sản phẩm đến phụ kiện, từ bài viết đến tài liệu bổ sung.
- **Liên kết điều hướng:** menu chính, menu phụ, breadcrumb và footer.
- **Liên kết hành động:** từ nội dung thông tin đến trang đăng ký, liên hệ hoặc mua khi phù hợp.

### 12.2. Nguyên tắc liên kết

- Trang quan trọng cần có ít nhất một đường liên kết nội bộ có thể khám phá.
- Dùng anchor text mô tả đúng điểm đến.
- Liên kết từ trang có chủ đề liên quan khi có ích cho người đọc.
- Tránh tạo quá nhiều liên kết lặp lại hoặc danh sách liên kết không có ngữ cảnh.
- Kiểm tra liên kết hỏng, chuyển hướng dài và liên kết đến URL không chuẩn.
- Không chỉ dựa vào tìm kiếm nội bộ hoặc sự kiện JavaScript không có liên kết HTML phù hợp để bot khám phá nội dung.

### 12.3. Trang hub và cụm nội dung

Trang hub là trang tổng quan kết nối các nội dung cùng chủ đề. Nó có thể giới thiệu chủ đề, phân chia các nhóm câu hỏi và liên kết đến tài nguyên chi tiết.

Ví dụ:

```text
Trang hub: Kiến thức SEO
├── Nghiên cứu từ khóa
│   ├── Phân loại từ khóa
│   └── Làm sạch danh sách từ khóa
├── Ý định tìm kiếm và SERP
│   ├── Phân tích dạng kết quả
│   └── Khác biệt theo vị trí và thiết bị
└── Kiến trúc website
    ├── Taxonomy và điều hướng
    └── Cấu trúc URL và liên kết nội bộ
```

Các bài con nên liên kết về hub khi nó giúp người đọc hiểu chủ đề rộng hơn; hub liên kết đến các bài con để người dùng đi sâu. Không cần buộc mọi bài trong website phải thuộc một cấu trúc hub giống nhau.

## 13. Điều hướng cho website đa ngôn ngữ và đa thị trường

Khi website có nhiều phiên bản ngôn ngữ hoặc thị trường, taxonomy và nhãn cần được bản địa hóa, không chỉ dịch máy.

### 13.1. Duy trì quan hệ giữa các phiên bản

Các phiên bản tương đương nên có cách liên kết rõ ràng để người dùng chuyển ngôn ngữ hoặc khu vực. Bộ chọn ngôn ngữ nên thể hiện ngôn ngữ hoặc thị trường đích, không chỉ dùng biểu tượng lá cờ nếu điều đó có thể gây nhầm lẫn.

Ví dụ nhãn:

```text
Ngôn ngữ: Tiếng Việt
Chọn ngôn ngữ: English | Tiếng Việt
Thị trường: Việt Nam | Singapore
```

Ngôn ngữ và quốc gia không phải lúc nào cũng tương ứng một-một. Một ngôn ngữ có thể dùng ở nhiều thị trường; một thị trường có thể có nhiều ngôn ngữ.

### 13.2. Nhất quán taxonomy giữa các ngôn ngữ

Không nhất thiết mọi ngôn ngữ phải có số lượng danh mục giống hệt nhau. Có thể một thị trường không cung cấp một nhóm sản phẩm hoặc có chủ đề đặc thù. Điều quan trọng là ánh xạ đúng các trang thực sự tương đương và tránh đưa người dùng đến trang không tồn tại hoặc không phù hợp.

Nếu có các phiên bản tương đương, cần duy trì liên kết thay thế và `hreflang` phù hợp theo cấu hình SEO đa ngôn ngữ. Hreflang không thay thế menu, bộ chọn ngôn ngữ hoặc liên kết nội bộ; nó là chú thích dành cho công cụ tìm kiếm về các phiên bản ngôn ngữ/khu vực.

### 13.3. Bản địa hóa nhãn và thuật ngữ

Một nhãn dịch đúng từ điển vẫn có thể không phải cách khách hàng địa phương thường dùng. Hãy kiểm tra từ khóa, câu hỏi cộng đồng, phỏng vấn và phản hồi của người dùng bản địa. Duy trì bảng thuật ngữ để tên danh mục, bộ lọc, nút và breadcrumb nhất quán.

## 14. Kiểm tra taxonomy và điều hướng bằng dữ liệu người dùng

Không nên đánh giá kiến trúc chỉ dựa trên ý kiến của đội nội bộ. Cần quan sát xem người dùng có hiểu nhãn và tìm được nội dung hay không.

### 14.1. Card sorting

Card sorting là phương pháp yêu cầu người tham gia nhóm các thẻ nội dung theo cách họ cho là hợp lý và đặt tên cho từng nhóm.

Có thể dùng:

- **Open card sorting:** người tham gia tự tạo nhóm và đặt tên.
- **Closed card sorting:** người tham gia phân thẻ vào các nhóm đã có.
- **Hybrid card sorting:** có nhóm gợi ý nhưng người tham gia vẫn có thể đề xuất nhóm mới.

Phương pháp này giúp phát hiện cách người dùng hiểu chủ đề, nhưng không tự động tạo ra taxonomy cuối cùng. Cần xem xét cả mục tiêu kinh doanh, nội dung thực tế và kết quả kiểm tra điều hướng.

### 14.2. Tree testing

Tree testing kiểm tra khả năng tìm đúng mục trong cấu trúc phân cấp mà không cần thiết kế giao diện hoàn chỉnh. Người tham gia được giao nhiệm vụ, ví dụ “Tìm hướng dẫn chọn size giày chạy bộ”, rồi chọn đường đi trong cây danh mục.

Các chỉ số có thể theo dõi:

- Tỷ lệ hoàn thành nhiệm vụ.
- Tỷ lệ chọn đúng nhóm ngay lần đầu.
- Thời gian hoàn thành.
- Số lần quay lại hoặc chọn sai nhánh.
- Các nhãn gây nhầm lẫn và đường đi thường được chọn.

Tree testing giúp đánh giá cấu trúc và tên nhóm trước khi đầu tư xây dựng menu hoặc giao diện đầy đủ.

### 14.3. Phân tích hành vi trên website

Có thể dùng analytics và dữ liệu tìm kiếm nội bộ để quan sát:

- Người dùng thường vào từ trang nào và đi tiếp đến đâu.
- Danh mục nào có lượt xem nhưng ít lượt nhấp vào trang con.
- Từ khóa tìm kiếm nội bộ nào thường không có kết quả.
- Người dùng có sử dụng bộ lọc hay không.
- Trang nào có tỷ lệ thoát hoặc rời hành trình cao trong bối cảnh phù hợp.
- Menu, breadcrumb hoặc liên kết nào được sử dụng nhiều.

Không nên kết luận một menu kém chỉ vì ít lượt nhấp. Có thể người dùng đã tìm được thông tin ngay trên trang hoặc có đường đi khác thuận tiện hơn. Hãy kết hợp quan sát, thử nghiệm và phản hồi.

### 14.4. Kiểm thử khả năng tiếp cận

Điều hướng cần hoạt động với nhiều cách tương tác:

- Có thể thao tác bằng bàn phím.
- Có trạng thái focus dễ nhận biết.
- Nút và liên kết có tên dễ hiểu cho công nghệ hỗ trợ.
- Menu mở rộng/collapse có trạng thái và hành vi rõ.
- Màu sắc không phải tín hiệu duy nhất để phân biệt mục đang chọn.
- Thứ tự tab hợp lý và không tạo bẫy bàn phím.

Khả năng tiếp cận là một phần của chất lượng trải nghiệm. Việc kiểm tra cũng giúp phát hiện menu phụ thuộc chuột, nhãn thiếu hoặc cấu trúc HTML không phù hợp.

## 15. Quản trị taxonomy theo vòng đời website

Taxonomy cần có người quản lý và quy trình thay đổi. Nếu ai cũng có thể tạo danh mục hoặc thẻ tùy ý, cấu trúc sẽ nhanh chóng mất tính nhất quán.

### 15.1. Quy định quyền tạo và sửa nhãn

Xác định:

- Ai có quyền tạo danh mục mới?
- Ai duyệt tên và định nghĩa?
- Khi nào được tạo thẻ mới?
- Có cần hợp nhất nhãn gần nghĩa không?
- Ai chịu trách nhiệm kiểm tra trang danh mục và liên kết?
- Khi thay đổi tên hoặc URL, ai cập nhật chuyển hướng và liên kết nội bộ?

### 15.2. Duy trì từ điển taxonomy

Một bảng quản trị có thể gồm:

| Trường | Ví dụ |
|---|---|
| ID | `CAT-RUNNING-SHOES` |
| Tên hiển thị | Giày chạy bộ |
| Slug | `giay-chay-bo` |
| Định nghĩa | Nhóm giày được thiết kế cho hoạt động chạy bộ |
| Nhóm cha | Sản phẩm |
| Tên đồng nghĩa | Giày chạy |
| Tên không dùng | Giày thể thao chung nếu không đúng phạm vi |
| URL | `/san-pham/giay-chay-bo/` |
| Người phụ trách | Nhóm sản phẩm hoặc nội dung |
| Trạng thái | Đang dùng, cần rà soát, đã hợp nhất |
| Ngày cập nhật | Ngày kiểm tra gần nhất |

Từ điển giúp đội nội dung, sản phẩm, SEO và kỹ thuật dùng cùng một hệ thuật ngữ.

### 15.3. Quy trình thêm danh mục hoặc nhãn mới

1. Nêu nhu cầu người dùng hoặc vấn đề vận hành cần giải quyết.
2. Kiểm tra nhóm hiện tại có thể đáp ứng bằng nhãn hoặc thuộc tính đã có không.
3. Xác định nội dung/sản phẩm và điều kiện thuộc nhóm.
4. Kiểm tra mức độ khác biệt với danh mục hoặc thẻ hiện tại.
5. Đánh giá nhu cầu, SERP và vai trò SEO nếu trang sẽ được công khai.
6. Xác định nhãn, slug, URL, liên kết nội bộ và breadcrumb.
7. Kiểm tra trải nghiệm và khả năng lập chỉ mục.
8. Ghi nhận chủ sở hữu, quy tắc và ngày rà soát.

### 15.4. Xử lý đổi tên, hợp nhất hoặc ngừng dùng

Khi taxonomy thay đổi:

- Kiểm tra các URL bị ảnh hưởng và dữ liệu hiệu suất.
- Xác định nội dung nào cần chuyển nhóm, giữ URL hoặc hợp nhất.
- Nếu URL thay đổi, lập bản đồ chuyển hướng phù hợp.
- Cập nhật menu, breadcrumb, liên kết nội bộ và sitemap.
- Kiểm tra canonical, mã trạng thái và liên kết sau triển khai.
- Theo dõi lỗi 404, chuyển hướng, crawl/index và traffic.
- Lưu lịch sử thay đổi để có thể truy vết.

Không xóa danh mục hoặc URL đang có traffic và liên kết mà chưa đánh giá phương án thay thế. Một danh mục không còn xuất hiện trong menu vẫn có thể có người truy cập từ tìm kiếm hoặc liên kết ngoài.

## 16. Những lỗi thường gặp khi xây dựng taxonomy và điều hướng

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo danh mục theo mọi từ khóa | Cấu trúc phình to, nhiều nhóm trùng nghĩa | Nhóm theo nhu cầu, ý định và loại trang |
| Danh mục và thẻ không có định nghĩa | Nội dung bị phân loại tùy tiện | Duy trì từ điển taxonomy và quy tắc gán nhãn |
| Dùng tên nội bộ khó hiểu | Người dùng không đoán được nội dung | Dùng ngôn ngữ khách hàng và kiểm thử nhãn |
| Quá nhiều cấp phân cấp | Người dùng khó tìm và khó quay lại | Chỉ thêm cấp khi nó giúp thu hẹp lựa chọn |
| Một trang bị sao chép thành nhiều URL theo danh mục | Nội dung trùng lặp và khó quản lý URL chuẩn | Duy trì URL ổn định và liên kết từ nhiều nhóm phù hợp |
| Tạo trang thẻ cho mọi thuật ngữ | Nhiều trang mỏng, ít giá trị | Chỉ công khai trang thẻ có nhu cầu và nội dung hữu ích |
| Bộ lọc tạo vô số URL | Crawl và quản trị index khó kiểm soát | Chọn tổ hợp có giá trị, kiểm soát liên kết và tham số |
| Chỉ dùng menu, thiếu liên kết theo ngữ cảnh | Người đọc khó đi sâu theo câu hỏi | Bổ sung liên kết nội dung liên quan một cách tự nhiên |
| Menu chỉ hoạt động bằng chuột | Người dùng điện thoại hoặc bàn phím gặp khó khăn | Dùng liên kết/nút có ngữ nghĩa và kiểm tra accessibility |
| Breadcrumb không khớp cấu trúc | Người dùng mất định hướng, dữ liệu không nhất quán | Đồng bộ nhãn, phân cấp và URL |
| Đổi URL mà không chuyển hướng | Mất đường dẫn cũ, phát sinh 404 | Lập bản đồ URL và kiểm tra sau di chuyển |
| Dùng taxonomy giống nhau cho mọi thị trường | Nhãn và nhóm không phù hợp địa phương | Bản địa hóa dựa trên nhu cầu và sản phẩm thực tế |

## 17. Ví dụ thực hành: xây dựng taxonomy cho website bán thiết bị chạy bộ

Giả sử cửa hàng bán giày, quần áo và phụ kiện chạy bộ. Người dùng gồm người mới bắt đầu, người chạy đường nhựa, người chạy trail và người đang tìm thiết bị theo dõi luyện tập.

### 17.1. Xác định các nhiệm vụ chính

- Tìm loại sản phẩm phù hợp với hoạt động.
- Thu hẹp lựa chọn theo thương hiệu, kích cỡ, giá và địa hình.
- Hiểu cách chọn, sử dụng và bảo quản thiết bị.
- So sánh sản phẩm trước khi mua.
- Tìm thông tin giao hàng, đổi trả và hỗ trợ sau mua.

### 17.2. Taxonomy đề xuất

```text
Trang chủ
├── Sản phẩm
│   ├── Giày chạy bộ
│   │   ├── Giày đường nhựa
│   │   └── Giày trail
│   ├── Quần áo chạy bộ
│   │   ├── Áo chạy bộ
│   │   └── Quần chạy bộ
│   └── Phụ kiện
│       ├── Đồng hồ chạy bộ
│       └── Bình nước
├── Hướng dẫn
│   ├── Bắt đầu chạy bộ
│   ├── Chọn giày và kích cỡ
│   └── Chăm sóc thiết bị
├── Đánh giá và so sánh
├── Khuyến mại
└── Hỗ trợ
    ├── Giao hàng
    ├── Đổi trả
    └── Liên hệ
```

### 17.3. Thuộc tính và bộ lọc

Trong danh mục giày chạy bộ, người dùng có thể lọc theo thương hiệu, size, màu, giá, loại địa hình và mục đích sử dụng. Các thuộc tính này không nhất thiết trở thành cấp danh mục. Chỉ những nhóm có nhu cầu riêng và đủ sản phẩm mới nên được xem xét thành trang danh mục ổn định.

### 17.4. Nhãn và đường điều hướng

Menu chính dùng nhãn “Sản phẩm”, “Hướng dẫn”, “Đánh giá và so sánh”, “Khuyến mại” và “Hỗ trợ”. Trong bài “Cách chọn size giày chạy bộ”, có liên kết đến bảng size của từng thương hiệu và danh mục giày tương ứng. Breadcrumb của trang giày trail có thể là “Trang chủ > Sản phẩm > Giày chạy bộ > Giày trail”.

### 17.5. Quyết định URL

Ví dụ URL:

```text
/san-pham/giay-chay-bo/
/san-pham/giay-chay-bo/giay-trail/
/huong-dan/chon-size-giay-chay-bo/
/ho-tro/chinh-sach-doi-tra/
```

Trang sản phẩm riêng có thể dùng URL ổn định, kể cả khi sản phẩm xuất hiện trong nhiều danh mục. Bộ lọc như size, màu và sắp xếp cần được quản lý để tránh tạo hàng loạt URL không có giá trị SEO.

### 17.6. Kiểm tra với người dùng

Giao cho người tham gia các nhiệm vụ:

1. Tìm giày phù hợp cho người mới bắt đầu.
2. Tìm giày trail có kích cỡ 40.
3. Tìm hướng dẫn chọn size khi mua online.
4. Tìm chính sách đổi trả nếu giày không vừa.

Quan sát họ chọn mục nào, có hiểu nhãn không, mất bao lâu và có đi nhầm nhánh không. Dùng kết quả để điều chỉnh taxonomy và menu trước khi mở rộng toàn bộ danh mục.

Ví dụ này là mô hình minh họa. Taxonomy thực tế cần dựa trên danh mục hàng, truy vấn, SERP, cách khách hàng lựa chọn và khả năng duy trì dữ liệu của cửa hàng.

## 18. Danh sách kiểm tra trước khi triển khai

- [ ] Đã xác định nhóm người dùng và nhiệm vụ chính.
- [ ] Đã kiểm kê nội dung và loại trang hiện có.
- [ ] Đã phân biệt chủ đề, loại nội dung, danh mục, thẻ và thuộc tính.
- [ ] Mỗi danh mục có định nghĩa, điều kiện và người phụ trách.
- [ ] Tên nhóm và nhãn dùng ngôn ngữ khách hàng hiểu.
- [ ] Số cấp phân cấp phù hợp với nội dung và cách người dùng tìm kiếm.
- [ ] Không tạo danh mục rỗng hoặc trang thẻ không có giá trị.
- [ ] Menu chính, menu phụ, footer và breadcrumb nhất quán.
- [ ] Liên kết theo ngữ cảnh giúp người dùng đi tiếp tự nhiên.
- [ ] URL ổn định và không sao chép nội dung thành nhiều địa chỉ không cần thiết.
- [ ] Bộ lọc có thuộc tính rõ và có quy tắc quản lý URL/crawl/index.
- [ ] Trang quan trọng có liên kết nội bộ có thể khám phá.
- [ ] Menu hoạt động trên điện thoại, bàn phím và công nghệ hỗ trợ.
- [ ] Đã kiểm thử cấu trúc bằng card sorting, tree testing hoặc nhiệm vụ thực tế khi phù hợp.
- [ ] Có quy trình duyệt, đổi tên, hợp nhất và ngừng sử dụng taxonomy.
- [ ] Có kế hoạch kiểm tra crawl, index, traffic và hành vi sau triển khai.

Taxonomy, nhãn và điều hướng tốt giúp website thể hiện nội dung theo cách khách hàng dễ hiểu, tạo đường đi rõ ràng giữa các trang và hỗ trợ công cụ tìm kiếm khám phá cấu trúc. Khi thiết kế dựa trên nhu cầu thật, phân biệt danh mục với thẻ và thuộc tính, dùng nhãn nhất quán, quản lý bộ lọc và duy trì liên kết nội bộ, doanh nghiệp có thể mở rộng website mà vẫn giữ được trải nghiệm và nền tảng SEO có trật tự.
