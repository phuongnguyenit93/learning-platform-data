# Đối chiếu Recipe và Course list với nội dung công thức, danh sách khóa học và điều kiện hỗ trợ

Dữ liệu có cấu trúc giúp công cụ tìm kiếm hiểu một trang đang mô tả loại nội dung nào và các thuộc tính quan trọng của nội dung đó. Tuy nhiên, chọn đúng schema chỉ là bước đầu. Markup phải phản ánh nội dung người dùng thực sự nhìn thấy, dùng đúng loại thực thể, có đủ thuộc tính theo tính năng muốn triển khai và đáp ứng điều kiện riêng của Google Search.

Hai trường hợp thường bị nhầm là **Recipe** và **Course list**. Recipe mô tả một công thức chế biến món ăn cụ thể; Course mô tả một khóa học có chương trình và mục tiêu học tập; ItemList mô tả danh sách các mục trên một trang tổng hợp. Một trang có nhiều công thức hoặc nhiều khóa học thường cần kết hợp kiểu nội dung với ItemList theo đúng cấu trúc trang.

Điều kiện hỗ trợ cũng khác nhau. Recipe rich result có thể áp dụng cho trang công thức đủ điều kiện. Course list rich result hiện chỉ hỗ trợ nội dung tiếng Anh, dù Google Search có thể hiểu dữ liệu Course theo ngữ nghĩa của Schema.org. Vì vậy, không thể suy ra rằng một trang tiếng Việt sẽ có Course list rich result chỉ vì JSON-LD hợp lệ.

Bài học này thuộc chương **Dữ liệu có cấu trúc** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách đối chiếu nội dung công thức và danh sách khóa học với Recipe, Course và ItemList; phân biệt trang chi tiết với trang tổng hợp; kiểm tra thuộc tính bắt buộc và khuyến nghị; áp dụng điều kiện carousel; đánh giá phạm vi ngôn ngữ được hỗ trợ; và kiểm thử, theo dõi kết quả trong Google Search Console.

## 1. Phân biệt dữ liệu có cấu trúc, schema và rich result

Ba khái niệm liên quan nhưng không đồng nghĩa.

### Dữ liệu có cấu trúc (structured data)

Là cách biểu diễn thông tin theo một cấu trúc có thể đọc bằng máy. Trên website, dữ liệu có cấu trúc giúp mô tả thực thể, thuộc tính và mối quan hệ giữa chúng.

Ví dụ, một trang có thể mô tả:

- Tên món ăn.
- Ảnh món ăn hoàn chỉnh.
- Thành phần.
- Các bước chế biến.
- Thời gian chuẩn bị và nấu.
- Tên khóa học.
- Mô tả khóa học.
- Đơn vị cung cấp khóa học.
- Vị trí của một khóa học trong danh sách.

### Schema.org vocabulary

Schema.org cung cấp bộ từ vựng để mô tả các loại thực thể và thuộc tính. Trong bài này, các kiểu chính gồm:

- **Recipe:** công thức chế biến một món ăn.
- **Course:** khóa học.
- **ItemList:** danh sách các mục.
- **ListItem:** một phần tử trong danh sách.
- **Organization:** tổ chức cung cấp hoặc xuất bản nội dung.
- **Person:** cá nhân, chẳng hạn tác giả công thức.
- **HowToStep:** một bước trong hướng dẫn chế biến.

Schema.org có nhiều thuộc tính hơn những thuộc tính Google dùng cho một rich result cụ thể. Một thuộc tính hợp lệ trong từ vựng Schema.org không có nghĩa thuộc tính đó sẽ tạo ra phần hiển thị nâng cao trong Google Search.

### Rich result

Rich result là cách Google có thể trình bày kết quả tìm kiếm với thông tin bổ sung, tùy loại nội dung, thiết bị, truy vấn và hệ thống hiển thị.

Ví dụ:

- Recipe có thể được trình bày cùng hình ảnh, thời gian chế biến hoặc thông tin công thức.
- Recipe list có thể đủ điều kiện cho host carousel.
- Course list có thể được trình bày thành danh sách khóa học nếu đáp ứng điều kiện hỗ trợ.

Dữ liệu có cấu trúc giúp trang đủ điều kiện được xem xét cho tính năng. Nó không bảo đảm Google sẽ hiển thị rich result, cũng không bảo đảm thứ hạng cao hơn.

## 2. Chọn đúng loại dữ liệu theo nội dung thực tế

Không chọn schema chỉ vì tên loại nghe gần giống tiêu đề trang. Hãy xác định trang đang mô tả một thực thể đơn lẻ hay một tập hợp thực thể.

| Nội dung thực tế | Kiểu dữ liệu phù hợp | Vai trò |
|---|---|---|
| Một công thức nấu phở gà | Recipe | Mô tả món ăn và cách chế biến |
| Trang tổng hợp các công thức món Việt | ItemList | Mô tả danh sách công thức |
| Một khóa học SEO có bài học và giảng viên | Course | Mô tả khóa học |
| Trang liệt kê nhiều khóa học SEO | ItemList | Mô tả danh sách khóa học |
| Trang chứa toàn bộ thông tin của nhiều khóa học | ItemList kết hợp Course | Mô tả danh sách và từng khóa học |

### Không dùng Recipe cho mọi nội dung hướng dẫn

Recipe dành cho nội dung về cách chuẩn bị một món ăn cụ thể. Những nội dung như:

- Hướng dẫn chăm sóc da.
- Công thức pha chế hóa chất làm sạch không phải món ăn.
- Ý tưởng tổ chức tiệc.
- Danh sách mẹo nấu ăn không có công thức cụ thể.
- Bài viết đánh giá nhà hàng.

không tự động trở thành Recipe chỉ vì có từ “công thức” trong tiêu đề.

Google nêu rõ Recipe cần mô tả việc chuẩn bị một món ăn cụ thể. Ví dụ “facial scrub” hoặc “party ideas” không phải tên món ăn hợp lệ cho loại dữ liệu này.

### Không dùng Course cho mọi nội dung giáo dục

Course có nghĩa cụ thể hơn một nội dung có tính hướng dẫn. Google định nghĩa khóa học là một chuỗi hoặc đơn vị chương trình học gồm bài giảng, bài học hoặc mô-đun về một chủ đề; khóa học phải có kết quả học tập rõ ràng về kiến thức hoặc kỹ năng, có một hay nhiều người hướng dẫn và có danh sách học viên.

Một sự kiện công cộng, buổi hội thảo đơn lẻ hoặc video hướng dẫn rất ngắn không tự động là Course.

### ItemList không thay thế kiểu nội dung

ItemList mô tả cấu trúc danh sách, thứ tự và liên kết đến các mục. Nó không nói thay cho Google rằng mỗi mục là món ăn hay khóa học.

Ví dụ:

- Trang tổng hợp công thức cần ItemList và các trang chi tiết Recipe.
- Trang tổng hợp khóa học cần ItemList và các mục Course.
- Không biến một danh sách bài viết bất kỳ thành Course list chỉ bằng cách thêm ItemList.

## 3. Hiểu cấu trúc trang chi tiết và trang tổng hợp

Cách đặt markup phụ thuộc vào cách nội dung được tổ chức trên website.

### Mô hình trang tổng hợp và nhiều trang chi tiết

Đây là mô hình thường gặp khi website có một trang danh sách và mỗi mục có trang riêng.

~~~text
/recipes/
  Trang tổng hợp công thức
  ├── ItemList
  ├── Liên kết công thức 1
  ├── Liên kết công thức 2
  └── Liên kết công thức 3

/recipes/pho-ga/
  Trang chi tiết công thức phở gà
  └── Recipe

/recipes/banh-xeo/
  Trang chi tiết công thức bánh xèo
  └── Recipe

/recipes/goi-cuon/
  Trang chi tiết công thức gỏi cuốn
  └── Recipe
~~~

Với khóa học, cấu trúc tương tự:

~~~text
/courses/
  Trang tổng hợp khóa học
  └── ItemList

/courses/seo-foundations/
  Trang chi tiết khóa học SEO
  └── Course

/courses/content-strategy/
  Trang chi tiết khóa học chiến lược nội dung
  └── Course

/courses/analytics/
  Trang chi tiết khóa học phân tích dữ liệu
  └── Course
~~~

Trang tổng hợp cung cấp mô tả ngắn và liên kết đến từng mục. Trang chi tiết tập trung vào một công thức hoặc một khóa học.

### Mô hình một trang tất cả trong một

Một trang có thể chứa danh sách và toàn bộ thông tin của các mục ngay trên cùng trang. Khi đó, ItemList có thể chứa các đối tượng Recipe hoặc Course lồng bên trong từng ListItem, tùy loại nội dung và hướng dẫn của Google.

Mô hình này phù hợp khi người dùng thực sự có thể xem toàn bộ nội dung của các mục trên trang đó. Không khai báo một trang là all-in-one nếu trang chỉ có tiêu đề và liên kết đến các trang khác.

### Không trộn hai mô hình

Tránh các tình huống:

- Trang tổng hợp khai báo các thuộc tính chi tiết nhưng nội dung không có trên trang.
- Trang chi tiết khai báo ItemList cho nhiều mục không hiển thị.
- URL trong ItemList không dẫn đến trang chi tiết tương ứng.
- Trang tổng hợp liệt kê một số mục nhưng JSON-LD khai báo thêm các mục ẩn.
- Vị trí trong markup khác thứ tự hiển thị cho người dùng.

## 4. Recipe: đối chiếu markup với nội dung công thức

Recipe mô tả một món ăn và thông tin cần thiết để người đọc có thể hiểu hoặc thực hiện công thức.

### Nội dung thực tế nên có

Một trang công thức tốt thường có:

- Tên món ăn.
- Ảnh món ăn hoàn chỉnh.
- Mô tả ngắn.
- Danh sách nguyên liệu và định lượng.
- Số khẩu phần.
- Thời gian chuẩn bị.
- Thời gian nấu.
- Tổng thời gian.
- Các bước chế biến theo thứ tự.
- Tác giả hoặc nguồn biên soạn.
- Phân loại món ăn và vùng ẩm thực.
- Thông tin dinh dưỡng nếu có dữ liệu đáng tin cậy.
- Đánh giá thực tế nếu website thu thập đánh giá hợp lệ.

Không phải tất cả các trường trên đều là thuộc tính bắt buộc của Google Recipe rich result. Tuy nhiên, chúng là dữ liệu hữu ích để người đọc hiểu công thức và giúp markup phản ánh đầy đủ trang.

### Thuộc tính bắt buộc của Recipe rich result

Theo tài liệu Google Search Central, hai thuộc tính bắt buộc là:

| Thuộc tính | Ý nghĩa | Yêu cầu |
|---|---|---|
| name | Tên món ăn | Phải là tên món ăn thực tế |
| image | Ảnh món ăn đã hoàn thành | URL ảnh phải crawlable, indexable và đúng nội dung |

Ảnh cần đại diện cho món ăn được mô tả. Google khuyến nghị cung cấp nhiều ảnh có độ phân giải cao với các tỷ lệ 16:9, 4:3 và 1:1. Tài liệu hiện hành khuyến nghị mỗi ảnh có tổng số pixel tối thiểu 50.000 pixel.

Không dùng ảnh minh họa không liên quan hoặc ảnh của món khác. Nếu ảnh bị chặn bởi robots.txt, yêu cầu đăng nhập hoặc không thể truy cập, Google có thể không dùng được ảnh đó.

### Thuộc tính khuyến nghị

| Thuộc tính | Nội dung | Cách đối chiếu |
|---|---|---|
| author | Người hoặc tổ chức viết công thức | Phải đúng tác giả/đơn vị xuất bản |
| datePublished | Ngày xuất bản | Dùng định dạng ngày ISO 8601 |
| description | Tóm tắt món ăn | Phải phản ánh công thức |
| recipeCategory | Loại bữa ăn hoặc nhóm món | Ví dụ món chính, món tráng miệng |
| recipeCuisine | Vùng hoặc phong cách ẩm thực | Ví dụ Vietnamese, French |
| keywords | Từ khóa mô tả công thức | Không lặp lại category/cuisine như tag |
| prepTime | Thời gian chuẩn bị | Dùng Duration theo ISO 8601 |
| cookTime | Thời gian nấu | Dùng cùng prepTime nếu khai báo |
| totalTime | Tổng thời gian | Phải phù hợp với công thức |
| recipeYield | Số khẩu phần hoặc lượng thành phẩm | Phải khớp phần hiển thị |
| recipeIngredient | Danh sách nguyên liệu | Ghi đúng nguyên liệu và định lượng |
| recipeInstructions | Các bước chế biến | Nên dùng HowToStep hoặc HowToSection |
| nutrition | Thông tin dinh dưỡng | Chỉ khai báo khi có dữ liệu đáng tin cậy |
| aggregateRating | Đánh giá tổng hợp | Chỉ dùng đánh giá thật, đúng chính sách |

### Đối chiếu nội dung với từng thuộc tính

**name** phải là tên món ăn. “Phở gà” phù hợp; “Món ngon cuối tuần” quá chung và không phải tên món.

**image** cần là ảnh món ăn đã hoàn thành. Ảnh nguyên liệu hoặc ảnh người đầu bếp có thể hữu ích trong bài nhưng không thay thế ảnh thành phẩm cho thuộc tính này.

**recipeIngredient** cần ghi nguyên liệu thực sự cần để làm món. Tránh thêm nội dung quảng cáo, định nghĩa dài hoặc thành phần không có trong công thức.

**recipeInstructions** cần phản ánh các bước người đọc thực hiện. Có thể dùng HowToStep cho từng bước hoặc HowToSection để nhóm các bước thành giai đoạn.

**prepTime** và **cookTime** dùng Duration theo ISO 8601. Ví dụ 20 phút là PT20M, 1 giờ là PT1H. Google yêu cầu prepTime và cookTime được dùng cùng nhau khi khai báo các thuộc tính thời gian này.

**nutrition.calories** nếu được khai báo thì recipeYield phải thể hiện số khẩu phần. Không đưa lượng calo giả định vào markup nếu website không có dữ liệu phù hợp.

**aggregateRating** chỉ được khai báo khi website thực sự hiển thị đánh giá hợp lệ của người dùng và tuân thủ chính sách review snippet. Không tự tạo điểm 5 sao hoặc số lượt đánh giá để làm kết quả nổi bật hơn.

## 5. Ví dụ Recipe JSON-LD cho một trang công thức

Giả sử trang chi tiết có tên “Phở gà”, ảnh thành phẩm, bốn khẩu phần, thời gian chuẩn bị và nấu, danh sách nguyên liệu và các bước chế biến.

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Recipe",
  "name": "Phở gà",
  "image": [
    "https://www.example.com/images/pho-ga-16x9.jpg",
    "https://www.example.com/images/pho-ga-4x3.jpg",
    "https://www.example.com/images/pho-ga-1x1.jpg"
  ],
  "author": {
    "@type": "Organization",
    "name": "Bếp Nhà Việt"
  },
  "datePublished": "2026-12-01",
  "description": "Cách nấu phở gà với nước dùng trong và thịt gà mềm.",
  "recipeCuisine": "Vietnamese",
  "recipeCategory": "Main course",
  "keywords": "phở gà, phở gà truyền thống, nước dùng gà",
  "prepTime": "PT20M",
  "cookTime": "PT40M",
  "totalTime": "PT1H",
  "recipeYield": "4 servings",
  "recipeIngredient": [
    "1 con gà khoảng 1,2 kg",
    "500 g bánh phở",
    "2 củ hành tây",
    "1 củ gừng",
    "2 hoa hồi",
    "1 thanh quế nhỏ",
    "Rau thơm và gia vị"
  ],
  "recipeInstructions": [
    {
      "@type": "HowToStep",
      "name": "Sơ chế",
      "text": "Làm sạch gà, gừng và hành tây. Nướng sơ gừng và hành để tạo mùi thơm."
    },
    {
      "@type": "HowToStep",
      "name": "Nấu nước dùng",
      "text": "Luộc gà, hớt bọt và ninh nước dùng cùng hành, gừng, hoa hồi và quế."
    },
    {
      "@type": "HowToStep",
      "name": "Hoàn thiện",
      "text": "Vớt gà, lọc thịt, chần bánh phở và chan nước dùng nóng."
    },
    {
      "@type": "HowToStep",
      "name": "Trình bày",
      "text": "Thêm thịt gà, hành lá và rau thơm rồi dùng nóng."
    }
  ]
}
</script>
~~~

Đây là ví dụ minh họa cấu trúc. Khi triển khai, phải thay ảnh, tên tác giả, ngày xuất bản, thời gian, nguyên liệu và hướng dẫn bằng dữ liệu thực tế của trang. Không giữ nguyên dữ liệu mẫu nếu website không có nội dung tương ứng.

### Những điểm cần kiểm tra trong ví dụ

- Tên món ăn khớp H1 và tiêu đề trang.
- Ảnh là ảnh thành phẩm của chính công thức.
- URL ảnh truy cập được với Googlebot.
- Thành phần và định lượng khớp phần công thức hiển thị.
- Các bước trong JSON-LD giống nội dung người đọc nhìn thấy.
- Thời gian dùng định dạng ISO 8601.
- Tổng thời gian phù hợp với quy trình thực tế.
- Số khẩu phần được trình bày trên trang.
- Không có rating hoặc nutrition giả.

## 6. Recipe list: dùng ItemList cho trang tổng hợp công thức

Một trang tổng hợp có thể liệt kê nhiều công thức theo chủ đề, mùa, nguyên liệu hoặc loại món ăn. Trang này cần thể hiện rõ danh sách cho người dùng và có thể dùng ItemList để mô tả thứ tự các mục.

### Nội dung trang tổng hợp

Ví dụ trang “Các món ăn từ gà” hiển thị:

1. Phở gà.
2. Gà kho gừng.
3. Gỏi gà xé phay.

Mỗi mục có tên, mô tả ngắn và liên kết đến trang chi tiết. Trang chi tiết từng món có Recipe markup riêng.

### ItemList cho trang tổng hợp

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "ItemList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "url": "https://www.example.com/recipes/pho-ga/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "url": "https://www.example.com/recipes/ga-kho-gung/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "url": "https://www.example.com/recipes/goi-ga-xe-phay/"
    }
  ]
}
</script>
~~~

### Điều kiện của ItemList cho Recipe carousel

- Trang phải là trang tổng hợp công thức thực sự.
- ItemList mô tả các công thức được liệt kê trên trang.
- Các ListItem có position đúng thứ tự hiển thị.
- Mỗi URL phải là URL canonical của trang công thức tương ứng.
- Mỗi mục có URL duy nhất.
- Danh sách trong markup phải phản ánh đầy đủ danh sách mà trang thể hiện.
- Người dùng nhấp vào trang tổng hợp từ Search phải đến được trang có danh sách công thức liên quan.

Google cho phép đặt ItemList riêng hoặc cùng với Recipe markup, tùy cấu trúc trang. Với mô hình trang tổng hợp và nhiều trang chi tiết, ItemList nằm trên trang tổng hợp và Recipe nằm trên từng trang chi tiết.

### Không đánh dấu một danh sách liên kết sơ sài

Một trang chỉ có vài liên kết không có mô tả, không có nội dung tổng hợp hoặc không thực sự là bộ sưu tập công thức có thể không đáp ứng mục tiêu của trang tổng hợp. Hãy cung cấp nội dung hữu ích cho người dùng và bảo đảm markup khớp danh sách thực tế.

## 7. Course: xác định nội dung nào thực sự là khóa học

Course mô tả một chương trình hoặc đơn vị học tập có cấu trúc. Để phù hợp với định nghĩa của Google, nội dung cần có:

- Một chủ đề hoặc lĩnh vực học tập rõ ràng.
- Chương trình gồm bài giảng, bài học hoặc mô-đun.
- Kết quả học tập cụ thể về kiến thức hoặc kỹ năng.
- Một hoặc nhiều người hướng dẫn.
- Danh sách học viên tham gia khóa học.

### Ví dụ nội dung phù hợp

- Khóa học SEO nền tảng gồm 8 mô-đun, có mục tiêu xây dựng chiến lược SEO và có giảng viên.
- Khóa học phân tích dữ liệu gồm các bài học về làm sạch dữ liệu, truy vấn và trực quan hóa.
- Khóa học thiết kế giao diện có chương trình, bài tập, giảng viên và học viên.

### Ví dụ không phù hợp

- Một video hai phút hướng dẫn làm sandwich.
- Một sự kiện công cộng như Ngày thiên văn học.
- Một buổi webinar đơn lẻ không có chương trình khóa học.
- Một bài blog tổng hợp mẹo học tập.
- Một trang quảng cáo “Học nhanh, kiếm tiền ngay” nhưng không có chương trình cụ thể.
- Một danh sách tài liệu tải xuống không có cấu trúc khóa học.

### Phân biệt Course với các kiểu nội dung khác

| Nội dung | Kiểu dữ liệu cần xem xét | Vì sao |
|---|---|---|
| Khóa học có chương trình và giảng viên | Course | Có đơn vị học tập rõ |
| Một video bài giảng | VideoObject có thể phù hợp | Video là nội dung media |
| Bài viết hướng dẫn | Article hoặc BlogPosting | Nội dung chính là bài viết |
| Sự kiện học tập một lần | Event nếu đáp ứng điều kiện | Không nhất thiết là khóa học |
| Danh sách khóa học | ItemList kết hợp Course | Mô tả tập hợp khóa học |
| Chương trình đào tạo dài hạn | Có thể cần loại phù hợp khác | Không phải mọi chương trình đều là một Course đơn |

Không dùng Course chỉ vì trang có chữ “khóa học” trong tiêu đề. Phải đối chiếu cấu trúc và bản chất nội dung.

## 8. Điều kiện hỗ trợ Course list rich result

Đây là phần cần kiểm tra kỹ trước khi triển khai cho website.

### Phạm vi ngôn ngữ hiện tại

Theo tài liệu Google Search Central hiện hành, Course list rich result **được hỗ trợ cho nội dung tiếng Anh ở tất cả khu vực có Google Search**.

Điều đó có nghĩa:

- Trang khóa học tiếng Anh có thể được xem xét nếu đáp ứng các điều kiện khác.
- Trang khóa học tiếng Việt không nên được kỳ vọng có Course list rich result chỉ vì markup hợp lệ.
- Việc Schema.org có định nghĩa Course không đồng nghĩa Google đang hiển thị Course list rich result cho mọi ngôn ngữ.
- Phạm vi hỗ trợ có thể thay đổi; cần kiểm tra lại tài liệu Google trước mỗi lần triển khai quan trọng.

Website tiếng Việt vẫn có thể dùng Course để mô tả ngữ nghĩa của khóa học cho các hệ thống hỗ trợ Schema.org. Tuy nhiên, không cam kết rằng Google sẽ hiển thị Course list rich result cho nội dung tiếng Việt.

### Điều kiện về số lượng

Google yêu cầu đánh dấu ít nhất **ba khóa học**. Các khóa học có thể nằm trên:

- Ba hoặc nhiều trang chi tiết riêng.
- Một trang all-in-one chứa toàn bộ thông tin của các khóa học.

### Điều kiện về nội dung

Mỗi khóa học cần có:

- Tên khóa học hợp lệ.
- Mô tả khóa học.
- Đơn vị cung cấp được xác định đúng.
- Nội dung thật và có thể nhìn thấy trên trang.
- Chương trình học đúng định nghĩa Course.

Không dùng tên khóa học để quảng cáo hoặc chèn giá, khuyến mãi. Ví dụ “Khóa học SEO tốt nhất thế giới - giảm 50%” không phải tên Course phù hợp.

### Điều kiện về danh sách

Cần có Carousel markup trên:

- Trang tổng hợp (summary page), hoặc
- Trang all-in-one chứa danh sách và thông tin từng khóa học.

Nếu mỗi khóa học có trang chi tiết riêng, trang tổng hợp phải liệt kê và liên kết đến các trang đó. Các trang chi tiết dùng Course markup.

### Thuộc tính Course được Google hỗ trợ

Theo bảng thuộc tính của Google:

| Thuộc tính | Trạng thái trong hướng dẫn Google | Nội dung |
|---|---|---|
| name | Bắt buộc | Tên khóa học |
| description | Bắt buộc | Mô tả khóa học; giới hạn hiển thị 60 ký tự |
| provider | Được khuyến nghị trong bảng thuộc tính | Tổ chức xuất bản hoặc cung cấp khóa học |

Hướng dẫn kỹ thuật của Google cũng yêu cầu mỗi khóa học có name và provider hợp lệ. Vì vậy, khi triển khai thực tế nên luôn khai báo provider chính xác, dù bảng thuộc tính xếp provider vào nhóm khuyến nghị.

### Thuộc tính ItemList cho Course list

| Thuộc tính | Yêu cầu |
|---|---|
| itemListElement | Danh sách các ListItem |
| ListItem.position | Vị trí thứ tự của khóa học |
| ListItem.url | URL canonical duy nhất của trang khóa học |

URL phải trỏ đến trang khóa học tương ứng, không dùng URL trang chủ hoặc một URL chung cho tất cả mục.

## 9. Ví dụ Course JSON-LD cho một trang chi tiết

Giả sử website có trang chi tiết khóa học “SEO Fundamentals” bằng tiếng Anh. Khóa học có mục tiêu học tập, chương trình gồm nhiều mô-đun và do một tổ chức cung cấp.

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Course",
  "name": "SEO Fundamentals",
  "description": "Learn SEO research, technical audits, and measurement.",
  "provider": {
    "@type": "Organization",
    "name": "Example Learning Academy",
    "sameAs": "https://www.example.com"
  }
}
</script>
~~~

### Đối chiếu với nội dung trang

- SEO Fundamentals là tên khóa học thật.
- Mô tả không phải khẩu hiệu quảng cáo.
- Trang thể hiện chương trình học tương ứng.
- Tổ chức cung cấp được ghi chính xác.
- Nội dung trang có mục tiêu học tập rõ ràng.
- Có giảng viên hoặc người hướng dẫn theo chương trình.
- Trang có thể truy cập và đọc được bởi Googlebot.

Không dùng provider là một thương hiệu không liên quan hoặc một đơn vị không thực sự xuất bản khóa học.

## 10. Ví dụ Course list all-in-one với ba khóa học

Một trang all-in-one có thể liệt kê và mô tả đầy đủ ba khóa học. Ví dụ dưới đây dùng tiếng Anh để phù hợp với phạm vi ngôn ngữ của Course list rich result hiện tại.

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "ItemList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "item": {
        "@type": "Course",
        "url": "https://www.example.com/courses#seo-fundamentals",
        "name": "SEO Fundamentals",
        "description": "Learn SEO research, audits, and measurement.",
        "provider": {
          "@type": "Organization",
          "name": "Example Learning Academy",
          "sameAs": "https://www.example.com"
        }
      }
    },
    {
      "@type": "ListItem",
      "position": 2,
      "item": {
        "@type": "Course",
        "url": "https://www.example.com/courses#content-strategy",
        "name": "Content Strategy",
        "description": "Plan useful content around audience needs.",
        "provider": {
          "@type": "Organization",
          "name": "Example Learning Academy",
          "sameAs": "https://www.example.com"
        }
      }
    },
    {
      "@type": "ListItem",
      "position": 3,
      "item": {
        "@type": "Course",
        "url": "https://www.example.com/courses#web-analytics",
        "name": "Web Analytics",
        "description": "Measure traffic, engagement, and conversions.",
        "provider": {
          "@type": "Organization",
          "name": "Example Learning Academy",
          "sameAs": "https://www.example.com"
        }
      }
    }
  ]
}
</script>
~~~

### Đối chiếu markup với trang all-in-one

- Có ít nhất ba khóa học.
- Từng khóa học có name và description.
- Provider được khai báo chính xác.
- Mỗi mục có position riêng.
- URL của mỗi khóa học là duy nhất.
- URL anchor trỏ đến đúng phần nội dung tương ứng trên trang.
- Nội dung từng khóa học thực sự xuất hiện trên trang.
- Thứ tự trong JSON-LD khớp thứ tự danh sách hiển thị.

Nếu trang chỉ có tiêu đề và một đoạn mô tả ngắn cho mỗi khóa học rồi liên kết sang trang riêng, hãy dùng mô hình summary page và detail pages thay vì giả định đó là all-in-one page.

## 11. Ví dụ Course list với trang tổng hợp và trang chi tiết

Với mô hình có trang riêng cho từng khóa học, trang tổng hợp có thể dùng ItemList như sau:

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "ItemList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "url": "https://www.example.com/courses/seo-fundamentals/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "url": "https://www.example.com/courses/content-strategy/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "url": "https://www.example.com/courses/web-analytics/"
    }
  ]
}
</script>
~~~

Trên từng trang chi tiết, khai báo Course cho khóa học đó.

### Cấu trúc URL

~~~text
/courses/
  ItemList
  ├── SEO Fundamentals
  ├── Content Strategy
  └── Web Analytics

/courses/seo-fundamentals/
  Course: SEO Fundamentals

/courses/content-strategy/
  Course: Content Strategy

/courses/web-analytics/
  Course: Web Analytics
~~~

### Kiểm tra mapping

- ItemList chỉ chứa các khóa học có thật trên trang tổng hợp.
- Mỗi ListItem.url trỏ đến URL canonical của trang chi tiết.
- Mỗi trang chi tiết có Course markup riêng.
- Tên trong danh sách khớp tên trên trang chi tiết.
- Provider thống nhất với đơn vị thực sự cung cấp khóa học.
- Nếu khóa học bị gỡ, cần cập nhật danh sách và markup tương ứng.

## 12. So sánh Recipe và Course list

Hai tính năng có cùng sử dụng dữ liệu có cấu trúc, nhưng đối tượng và điều kiện khác nhau.

| Tiêu chí | Recipe | Course list |
|---|---|---|
| Thực thể chính | Món ăn và công thức | Khóa học |
| Schema chính | Recipe | Course |
| Trang tổng hợp | ItemList | ItemList |
| Trang chi tiết | Recipe cho từng món | Course cho từng khóa học |
| Mục đích | Giúp hiểu nội dung chế biến món ăn | Giúp người học khám phá khóa học |
| Thuộc tính bắt buộc chính | name, image | name, description |
| Thuộc tính khuyến nghị quan trọng | ingredients, instructions, time, author, yield | provider |
| Điều kiện danh sách | ItemList tóm tắt các công thức | Ít nhất ba khóa học và ItemList |
| Nội dung hiển thị | Tên món, ảnh, nguyên liệu, các bước | Tên khóa học, mô tả, nhà cung cấp |
| Điều kiện ngôn ngữ Google | Không có giới hạn tiếng Anh riêng được nêu trong hướng dẫn Recipe | Hiện chỉ hỗ trợ nội dung tiếng Anh |
| Rich result | Recipe rich result và có thể host carousel | Course list rich result và có thể host carousel |

### Điểm giống nhau

- Markup phải phản ánh nội dung hiển thị.
- Cần tuân thủ hướng dẫn chung của Google.
- Có thể dùng JSON-LD.
- Trang phải truy cập được với Googlebot.
- ItemList cần có thứ tự và URL chính xác.
- Rich Results Test giúp kiểm tra lỗi kỹ thuật.
- Search Console giúp theo dõi sau triển khai.
- Không có bảo đảm Google sẽ hiển thị rich result.

### Điểm khác nhau

- Recipe mô tả công thức món ăn, còn Course mô tả đơn vị chương trình học.
- Recipe rich result có các thuộc tính đặc thù như image, recipeIngredient, recipeInstructions, prepTime và cookTime.
- Course list yêu cầu ít nhất ba khóa học và điều kiện về chương trình, người hướng dẫn, học viên.
- Course list rich result hiện bị giới hạn theo ngôn ngữ tiếng Anh.
- Recipe collection và Course list đều có thể dùng ItemList, nhưng nội dung và kiểu dữ liệu bên trong phải đúng loại.

## 13. Carousel: các điều kiện chung của ItemList

Google định nghĩa host carousel là một kiểu rich result dạng danh sách có thể vuốt qua trên thiết bị di động. Carousel markup cần kết hợp ItemList với một trong các loại nội dung được hỗ trợ như Course list, Movie, Recipe hoặc Restaurant.

### Hai mô hình trang được hỗ trợ

**Trang tổng hợp và nhiều trang chi tiết**

- Summary page chứa ItemList.
- Mỗi ListItem có position và URL trang chi tiết.
- Trang chi tiết chứa kiểu dữ liệu cụ thể như Recipe hoặc Course.

**Một trang all-in-one**

- Trang chứa toàn bộ danh sách.
- ItemList chứa các mục và dữ liệu của từng mục.
- Nội dung chi tiết phải thực sự xuất hiện trên trang.

### Quy tắc danh sách

- Tất cả mục trong một carousel phải cùng loại.
- Không trộn Recipe và Course trong cùng một ItemList dành cho carousel.
- Markup phải đầy đủ các mục được liệt kê trên trang.
- Nội dung hiển thị cho người dùng phải tương tự thông tin trong structured data.
- Thứ tự hiển thị trong carousel tuân theo thuộc tính position.
- ListItem phải có URL duy nhất và đúng trang tương ứng.

### Không nhầm host carousel với các carousel khác

Google Search có nhiều kiểu trình bày giống carousel, chẳng hạn một số tính năng tổng hợp kết quả từ nhiều website. Website không thể điều khiển mọi kiểu carousel bằng ItemList markup.

ItemList ở đây nhằm hỗ trợ host carousel của chính website khi kết hợp với loại nội dung được Google hỗ trợ.

## 14. Đối chiếu nội dung hiển thị và structured data

Đây là bước quan trọng nhất trong kiểm tra chất lượng.

### Đối với Recipe

| Nội dung trên trang | Thuộc tính tương ứng | Câu hỏi kiểm tra |
|---|---|---|
| Tên món | name | Có đúng tên món không? |
| Ảnh thành phẩm | image | Ảnh có đúng món không? |
| Tác giả | author | Có đúng người viết không? |
| Thành phần | recipeIngredient | Có đủ nguyên liệu và định lượng không? |
| Hướng dẫn | recipeInstructions | Có đủ các bước không? |
| Thời gian | prepTime, cookTime, totalTime | Có đúng quy trình thực tế không? |
| Khẩu phần | recipeYield | Có đúng số phần không? |
| Dinh dưỡng | nutrition | Có nguồn dữ liệu đáng tin cậy không? |
| Đánh giá | aggregateRating | Có đánh giá thật và hiển thị không? |

### Đối với Course

| Nội dung trên trang | Thuộc tính tương ứng | Câu hỏi kiểm tra |
|---|---|---|
| Tên khóa học | name | Có phải tên khóa học thật không? |
| Mô tả | description | Có nói rõ nội dung và kết quả học tập không? |
| Đơn vị cung cấp | provider | Có đúng tổ chức xuất bản khóa học không? |
| URL khóa học | url | Có phải URL canonical của khóa học không? |
| Vị trí trong danh sách | position | Có khớp thứ tự hiển thị không? |

### Quy tắc khớp dữ liệu

- Không khai báo nguyên liệu không xuất hiện trên trang.
- Không khai báo bước chế biến bị ẩn hoặc không tồn tại.
- Không thêm thời gian nấu chỉ để làm rich result hấp dẫn.
- Không thêm số sao hoặc đánh giá không có thật.
- Không đặt tên khóa học theo câu quảng cáo.
- Không ghi provider là một tổ chức không liên quan.
- Không đưa khóa học đã bị xóa vào ItemList.
- Không khai báo một URL khác với URL người dùng được chuyển đến.

Nếu nội dung trang thay đổi, structured data cần được cập nhật cùng lúc. Một template cũ có thể tạo ra JSON-LD hợp lệ về cú pháp nhưng sai so với nội dung hiện tại.

## 15. Cách triển khai JSON-LD

Google khuyến nghị JSON-LD nếu kiến trúc website cho phép. JSON-LD giúp tách dữ liệu có cấu trúc khỏi markup hiển thị, thuận tiện cho CMS và template.

### Đặt JSON-LD ở đâu?

Có thể đặt script JSON-LD trong head hoặc body của HTML. Điều quan trọng là:

- Nội dung markup phải mô tả đúng trang.
- Google có thể truy cập trang và đọc JSON-LD.
- Nếu tạo bằng JavaScript, dữ liệu phải xuất hiện ổn định sau render.
- Không để dữ liệu bị thiếu do API hoặc lỗi script.
- Không chèn JSON-LD cho trang khác vào một trang không liên quan.

### Dùng @context và @type

Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "Recipe",
  "name": "Phở gà"
}
~~~

- @context xác định từ vựng Schema.org.
- @type xác định kiểu thực thể.
- Các thuộc tính còn lại mô tả thực thể.

### Dùng @graph khi có nhiều thực thể liên quan

Một trang có thể có Recipe, Organization, WebPage hoặc VideoObject. Có thể dùng @graph để mô tả nhiều thực thể và liên kết chúng bằng @id khi cần.

Tuy nhiên, không cần tạo cấu trúc phức tạp nếu trang chỉ có một công thức. Hãy chọn cấu trúc dễ bảo trì và phù hợp hướng dẫn Google.

### Không tạo JSON-LD từ dữ liệu chưa được kiểm chứng

Nếu dữ liệu CMS có thể rỗng hoặc sai định dạng, template cần xử lý trước khi sinh markup.

Ví dụ:

- Không xuất image khi URL ảnh rỗng.
- Không xuất aggregateRating khi chưa có đánh giá.
- Không xuất cookTime nếu hệ thống không có dữ liệu.
- Không tạo Course nếu khóa học đã bị gỡ hoặc chưa được publish.
- Không tạo ListItem nếu URL chi tiết không hợp lệ.

Không dùng chuỗi rỗng hoặc giá trị giả để lấp thuộc tính bắt buộc.

## 16. Xử lý ngôn ngữ và thị trường

Ngôn ngữ là một phần quan trọng của nội dung và khả năng hỗ trợ rich result.

### Recipe đa ngôn ngữ

Nếu cùng một công thức có phiên bản tiếng Việt và tiếng Anh:

- Mỗi trang phải có nội dung tương ứng với ngôn ngữ đó.
- Tên món và mô tả phải đúng phiên bản.
- Nguyên liệu và định lượng phải nhất quán hoặc giải thích rõ khác biệt.
- Ảnh phải đúng món ăn.
- URL canonical và hreflang cần được cấu hình phù hợp.
- Structured data phải mô tả nội dung của chính URL đó.

Không dùng một JSON-LD tiếng Anh cho trang tiếng Việt nếu phần nội dung hiển thị không khớp.

### Course list đa ngôn ngữ

Google hiện ghi rõ Course list rich result hỗ trợ nội dung tiếng Anh. Nếu website có danh sách khóa học tiếng Việt:

- Có thể dùng Course để mô tả khóa học theo Schema.org.
- Vẫn phải đảm bảo dữ liệu đúng và nội dung hiển thị.
- Không hứa hẹn Course list rich result trong Google Search.
- Theo dõi thay đổi tài liệu hỗ trợ của Google.
- Không dịch nội dung chỉ nhằm tạo cảm giác đủ điều kiện nếu trang không phục vụ người học bằng ngôn ngữ đó.

Nếu có phiên bản tiếng Anh thực sự của khóa học, trang tiếng Anh cần nội dung, mô tả và markup tương ứng. Không chỉ thay thuộc tính name và description trong JSON-LD trong khi nội dung trang vẫn là tiếng Việt.

## 17. Điều kiện truy cập và lập chỉ mục

Dữ liệu có cấu trúc không thể được xử lý nếu Google không truy cập được trang hoặc tài nguyên cần thiết.

### Kiểm tra trang

- URL trả phản hồi thành công.
- Không bị robots.txt chặn.
- Không có noindex ngoài ý muốn.
- Không yêu cầu đăng nhập.
- Canonical trỏ đúng URL.
- Trang không chuyển hướng đến một URL không liên quan.
- Nội dung chính có thể render.
- JSON-LD nằm trong HTML hoặc DOM sau render.

### Kiểm tra ảnh Recipe

- URL ảnh có thể crawl và index.
- Máy chủ trả ảnh với Content-Type phù hợp.
- Ảnh không bị hotlink protection chặn Googlebot.
- Ảnh không nằm sau đăng nhập.
- Ảnh có đúng món ăn.
- Kích thước và tỷ lệ đáp ứng khuyến nghị.

### Kiểm tra trang Course

- Trang chi tiết khóa học có thể truy cập.
- URL trong ItemList là URL canonical.
- Tên và mô tả khớp nội dung.
- Provider đúng tổ chức.
- Nội dung chương trình học có thật.
- Các trang không bị noindex hoặc chặn crawler nếu mục tiêu là đủ điều kiện rich result.

## 18. Các lỗi Recipe thường gặp

### Dùng Recipe cho nội dung không phải món ăn

Ví dụ, trang “Cách chăm sóc tóc tại nhà” được đánh dấu Recipe.

Cách sửa: chọn kiểu dữ liệu phản ánh nội dung thật. Không ép một bài hướng dẫn chung thành công thức món ăn.

### Thiếu ảnh hoặc ảnh không truy cập được

Markup có name nhưng không có image, hoặc ảnh trả 403.

Cách sửa: thêm ảnh thành phẩm phù hợp và xác minh Googlebot truy cập được.

### Nguyên liệu và hướng dẫn không khớp

JSON-LD ghi 500 g bột nhưng nội dung trang ghi 300 g.

Cách sửa: đồng bộ dữ liệu nguồn và kiểm tra template.

### Thời gian không hợp lý

prepTime và cookTime dùng sai định dạng, hoặc chỉ khai báo một trong hai khi đã dùng thuộc tính thời gian.

Cách sửa: dùng ISO 8601 và khai báo cặp thuộc tính theo hướng dẫn.

### Khai báo nutrition nhưng thiếu recipeYield

Google yêu cầu recipeYield nếu khai báo nutrition.calories.

Cách sửa: bổ sung số khẩu phần chính xác hoặc bỏ calories nếu không có dữ liệu phù hợp.

### Rating giả

Website tự khai báo 5 sao dù không có đánh giá thật.

Cách sửa: chỉ đánh dấu rating được thu thập và hiển thị đúng chính sách.

### ItemList không phản ánh trang tổng hợp

JSON-LD có 10 công thức nhưng trang chỉ hiển thị 5 công thức.

Cách sửa: đồng bộ danh sách, thứ tự và URL.

## 19. Các lỗi Course list thường gặp

### Gắn Course cho video hoặc sự kiện

Một video hướng dẫn ngắn được đánh dấu Course.

Cách sửa: chỉ dùng Course khi nội dung thực sự là chương trình học có bài học, mục tiêu và người hướng dẫn.

### Có ít hơn ba khóa học

Trang chỉ liệt kê hai khóa học nhưng khai báo Course list.

Cách sửa: chỉ triển khai Course list rich result khi có ít nhất ba khóa học hợp lệ.

### Thiếu mô tả

Course có name nhưng thiếu description.

Cách sửa: bổ sung mô tả ngắn, đúng nội dung và tuân thủ giới hạn hiển thị trong tài liệu Google.

### Provider không rõ hoặc không đúng

Provider là một thương hiệu không xuất bản khóa học.

Cách sửa: khai báo đúng tổ chức cung cấp hoặc xuất bản nội dung.

### Tiêu đề khóa học mang tính quảng cáo

Tên khóa học chứa giá, giảm giá hoặc câu tiếp thị.

Cách sửa: dùng tên khóa học mô tả chủ đề học tập. Giá và ưu đãi có thể xuất hiện ở phần thông tin phù hợp trên trang, không nhồi vào tên Course.

### ItemList thiếu URL hoặc trùng URL

Nhiều ListItem cùng trỏ đến trang chủ hoặc URL không canonical.

Cách sửa: mỗi khóa học có URL riêng, duy nhất và đúng trang chi tiết.

### Danh sách không khớp nội dung

JSON-LD liệt kê khóa học không xuất hiện trên trang.

Cách sửa: đồng bộ danh sách hiển thị và dữ liệu có cấu trúc.

### Kỳ vọng rich result cho nội dung tiếng Việt

Markup hợp lệ nhưng nội dung khóa học là tiếng Việt.

Cách sửa: hiểu đúng phạm vi hỗ trợ hiện tại. Có thể giữ Course markup vì mục tiêu mô tả ngữ nghĩa, nhưng không dự đoán Course list rich result sẽ xuất hiện cho nội dung tiếng Việt.

## 20. Quy trình kiểm tra Recipe và Course list

### Bước 1: Xác định mục tiêu trang

- Trang chi tiết một công thức?
- Trang tổng hợp nhiều công thức?
- Trang chi tiết một khóa học?
- Trang tổng hợp khóa học?
- Trang all-in-one?

### Bước 2: Đối chiếu định nghĩa nội dung

Với Recipe, xác nhận đó là công thức cho một món ăn cụ thể.

Với Course, xác nhận có chương trình, bài học hoặc mô-đun, kết quả học tập, người hướng dẫn và học viên.

### Bước 3: Kiểm tra điều kiện tính năng

Recipe:

- Có name và image.
- Nội dung công thức đúng.
- Nếu dùng carousel, có ItemList và trang tổng hợp phù hợp.

Course list:

- Nội dung khóa học đáp ứng định nghĩa Course.
- Có ít nhất ba khóa học.
- Có name và description.
- Provider được khai báo đúng.
- Có ItemList trên summary page hoặc all-in-one page.
- Nội dung tiếng Anh nếu mục tiêu là Course list rich result hiện tại.

### Bước 4: Kiểm tra JSON-LD

- @context chính xác.
- @type phù hợp.
- Thuộc tính đúng kiểu dữ liệu.
- Không có dấu phẩy thừa hoặc JSON sai cú pháp.
- Không có URL trùng.
- Không có giá trị giả hoặc chuỗi rỗng.
- Không có markup mâu thuẫn với nội dung.

### Bước 5: Kiểm tra tính nhất quán

So sánh từng thuộc tính với nội dung HTML hiển thị. Kiểm tra thứ tự ItemList, URL, ảnh, tên, mô tả và provider.

### Bước 6: Kiểm tra bằng Rich Results Test

Dùng công cụ để xác nhận Google có thể đọc loại rich result tương ứng và phát hiện lỗi kỹ thuật. Với Course list, chú ý cả phần Course list item và Carousel. Với Recipe, kiểm tra Recipe và ItemList nếu triển khai carousel.

### Bước 7: Dùng URL Inspection

Kiểm tra trang Google nhìn thấy, bao gồm:

- Khả năng crawl.
- Khả năng index.
- HTML đã render.
- Structured data được phát hiện.
- Tài nguyên ảnh.
- Canonical được chọn.

### Bước 8: Theo dõi sau triển khai

Sau khi Google crawl và xử lý lại trang:

- Theo dõi Rich result status report phù hợp.
- Theo dõi lỗi mới sau khi thay template.
- Xem Search appearance trong Performance report nếu có dữ liệu.
- Kiểm tra sự thay đổi số mục hợp lệ và không hợp lệ.
- Cho Google thời gian crawl và index lại.

~~~mermaid
flowchart TD
    A["Xác định nội dung và mục tiêu trang"] --> B{"Trang nói về món ăn?"}
    B -->|Có| C["Đối chiếu Recipe"]
    B -->|Không| D{"Trang mô tả khóa học thật?"}
    D -->|Có| E["Đối chiếu Course"]
    D -->|Không| F["Chọn kiểu dữ liệu khác phù hợp"]
    C --> G{"Trang chi tiết hay danh sách?"}
    E --> H{"Có ít nhất 3 khóa học?"}
    H -->|Không| I["Chỉ dùng markup Course cho trang phù hợp; chưa đủ điều kiện Course list"]
    H -->|Có| J["Kiểm tra ngôn ngữ và ItemList"]
    G -->|Chi tiết| K["Recipe trên trang công thức"]
    G -->|Danh sách| L["ItemList và các trang Recipe"]
    J --> M["Kiểm tra summary hoặc all-in-one"]
    K --> N["Rich Results Test và URL Inspection"]
    L --> N
    M --> N
    I --> N
    F --> N
    N --> O["Sửa lỗi và theo dõi Search Console"]
~~~

## 21. Dùng Rich Results Test và Search Console

### Rich Results Test

Rich Results Test giúp kiểm tra các loại structured data Google hỗ trợ cho rich result.

Nên dùng để:

- Kiểm tra Recipe markup.
- Kiểm tra Course list item.
- Kiểm tra Carousel markup.
- Xem thuộc tính bắt buộc bị thiếu.
- Phát hiện lỗi cú pháp hoặc cấu trúc.
- Kiểm tra JSON-LD sau khi render.

Với trang có nhiều loại structured data, công cụ có thể hiển thị lỗi ở một loại khác. Hãy chú ý đúng nhóm tính năng đang kiểm tra. Tài liệu Course list hướng dẫn xem các phần Course list item và Carousels để xác định điều kiện cho tính năng này.

Rich Results Test không đánh giá đầy đủ mọi vấn đề về chất lượng nội dung hoặc tính trung thực. JSON-LD có thể hợp lệ nhưng vẫn vi phạm chính sách.

### URL Inspection

Dùng URL Inspection trong Search Console để kiểm tra URL thực tế:

- Google có truy cập được không?
- Trang có bị robots.txt hoặc noindex chặn không?
- Canonical có đúng không?
- HTML và nội dung được render có đầy đủ không?
- Google phát hiện structured data nào?
- Ảnh có thể truy cập được không?

Sau khi sửa, có thể yêu cầu Google crawl lại URL. Không nên kỳ vọng thay đổi hiển thị ngay lập tức.

### Rich result status reports

Search Console có thể cung cấp báo cáo trạng thái cho các loại rich result được hỗ trợ và phát hiện trên website.

Theo dõi:

- Số mục hợp lệ.
- Số mục có cảnh báo.
- Số mục không hợp lệ.
- Lỗi tăng sau khi thay template.
- Số mục hợp lệ giảm bất thường.
- Thời điểm Google phát hiện lỗi.

Nếu số mục hợp lệ giảm mà số lỗi không tăng tương ứng, kiểm tra xem template có còn xuất JSON-LD hay không bằng URL Inspection.

### Performance report

Dùng Performance report để xem:

- Impressions.
- Clicks.
- CTR.
- Average position.
- Search appearance nếu có bộ lọc tương ứng.

Không đánh giá hiệu quả chỉ bằng số lượng rich result. So sánh dữ liệu trước và sau trong một khoảng thời gian đủ dài, chọn trang có lưu lượng phù hợp và hạn chế yếu tố mùa vụ.

## 22. Đo lường hiệu quả triển khai

Structured data có mục tiêu cải thiện khả năng hiểu nội dung và đủ điều kiện cho cách hiển thị nâng cao. Cần đánh giá bằng cả chất lượng dữ liệu và kết quả tìm kiếm.

### Chỉ số kỹ thuật

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ URL có markup hợp lệ | Mức độ triển khai đúng |
| Recipe item hợp lệ | Số công thức đáp ứng điều kiện |
| Course item hợp lệ | Số khóa học có dữ liệu đúng |
| ItemList URL duy nhất | Mức chính xác của danh sách |
| Lỗi bắt buộc | Thuộc tính cần sửa |
| Cảnh báo | Thuộc tính khuyến nghị hoặc vấn đề chất lượng |
| URL Inspection pass | Google có thể truy cập và đọc trang |
| Image accessibility | Google có thể truy cập ảnh công thức |

### Chỉ số tìm kiếm

- Impressions của rich result.
- Clicks và CTR.
- Average position.
- Search appearance.
- Lưu lượng đến trang công thức.
- Lưu lượng đến trang khóa học.
- Tỷ lệ truy cập từ trang tổng hợp sang trang chi tiết nếu đo bằng analytics.

Không kết luận structured data làm tăng thứ hạng chỉ vì impressions hoặc CTR tăng. Có thể có thay đổi về mùa vụ, truy vấn, vị trí, thiết bị hoặc nội dung.

### Đo trước và sau

1. Chọn một nhóm trang phù hợp.
2. Lưu dữ liệu Performance trước khi triển khai.
3. Thêm markup và kiểm tra tính hợp lệ.
4. Xác nhận Google phát hiện dữ liệu bằng URL Inspection.
5. Chờ crawl và index lại.
6. Theo dõi Search Console trong vài tháng.
7. So sánh nhóm đã triển khai với nhóm tương tự nếu có thể.
8. Ghi nhận các thay đổi khác trong thời gian đo.

## 23. Checklist nghiệm thu Recipe

### Nội dung

- Trang mô tả một món ăn cụ thể.
- Tên món đúng.
- Có ảnh món ăn hoàn chỉnh.
- Nguyên liệu và định lượng hiển thị.
- Hướng dẫn chế biến đầy đủ.
- Thời gian chuẩn bị và nấu đúng.
- Số khẩu phần đúng.
- Dinh dưỡng và đánh giá có nguồn dữ liệu thật.

### Markup

- Có @context Schema.org.
- Có @type Recipe.
- Có name.
- Có image truy cập được.
- Các thuộc tính khuyến nghị khớp trang.
- prepTime và cookTime dùng đúng định dạng.
- nutrition.calories có recipeYield nếu khai báo.
- Không có rating giả.
- JSON-LD hợp lệ.

### Recipe carousel

- Trang tổng hợp hiển thị danh sách công thức.
- ItemList chứa tất cả mục được liệt kê.
- Mỗi ListItem có position.
- Mỗi URL là URL canonical duy nhất.
- Thứ tự khớp trang.
- Mỗi trang chi tiết có Recipe markup.

## 24. Checklist nghiệm thu Course list

### Định nghĩa khóa học

- Có chương trình gồm bài giảng, bài học hoặc mô-đun.
- Có chủ đề học tập rõ.
- Có kết quả học tập cụ thể.
- Có người hướng dẫn.
- Có học viên tham gia.
- Không phải sự kiện công cộng hoặc video ngắn đơn lẻ.

### Điều kiện tính năng

- Có ít nhất ba khóa học.
- Nội dung tiếng Anh nếu muốn đủ điều kiện Course list rich result hiện tại.
- Mỗi khóa học có name và description.
- Provider chính xác.
- Có ItemList trên summary page hoặc all-in-one page.
- Từng ListItem có position và URL canonical duy nhất.
- Các khóa học trong danh sách cùng loại.
- Thứ tự markup khớp trang.

### Kiểm tra kỹ thuật

- URL truy cập được.
- Không bị noindex hoặc robots.txt chặn.
- Nội dung và markup nhất quán.
- Rich Results Test nhận diện Course list item và Carousel.
- URL Inspection xác nhận Google đọc được trang.
- Search Console được theo dõi sau deploy.

## 25. Những sai lầm cần tránh

- **Dùng Recipe cho nội dung không phải món ăn:** chọn loại dữ liệu theo bản chất nội dung.
- **Dùng Course cho video ngắn hoặc sự kiện:** Course cần chương trình và mục tiêu học tập.
- **Nhầm ItemList với Recipe hoặc Course:** ItemList chỉ mô tả danh sách.
- **Thiếu image trong Recipe:** ảnh là thuộc tính bắt buộc cho Recipe rich result.
- **Thiếu name hoặc description trong Course:** không đủ thuộc tính bắt buộc.
- **Không khai báo provider:** dù được xếp khuyến nghị trong bảng thuộc tính, hướng dẫn kỹ thuật yêu cầu provider hợp lệ.
- **Có ít hơn ba khóa học:** không đáp ứng điều kiện Course list.
- **Mong đợi Course list rich result cho trang tiếng Việt:** phạm vi hỗ trợ hiện tại là tiếng Anh.
- **Dùng dữ liệu ẩn hoặc không hiển thị:** vi phạm hướng dẫn chung về structured data.
- **Tạo rating giả:** có thể dẫn đến mất điều kiện rich result hoặc manual action.
- **ItemList thiếu mục:** markup không phản ánh đầy đủ danh sách.
- **URL trùng hoặc sai canonical:** làm mối liên hệ giữa danh sách và trang chi tiết không chính xác.
- **Thứ tự position không khớp:** carousel có thể hiển thị sai thứ tự.
- **Trộn Recipe và Course trong một carousel:** các mục cần cùng loại.
- **Cho rằng Rich Results Test pass là đủ:** công cụ không phát hiện mọi vấn đề chất lượng.
- **Không kiểm tra sau deploy:** template hoặc dữ liệu CMS có thể thay đổi và làm markup lỗi.
- **Cam kết rich result chắc chắn xuất hiện:** Google không bảo đảm hiển thị.

## 26. Nguồn tham khảo chính thức

Tài liệu Google Search Central có thể được cập nhật theo thời gian. Trước khi triển khai, hãy kiểm tra hướng dẫn hiện hành:

- Google Search Central – [Recipe structured data](https://developers.google.com/search/docs/appearance/structured-data/recipe): thuộc tính Recipe, ảnh, nguyên liệu, hướng dẫn và host carousel.
- Google Search Central – [Course list structured data](https://developers.google.com/search/docs/appearance/structured-data/course): định nghĩa khóa học, điều kiện ít nhất ba khóa học, thuộc tính Course và phạm vi ngôn ngữ được hỗ trợ.
- Google Search Central – [Carousel structured data](https://developers.google.com/search/docs/appearance/structured-data/carousel): summary page, detail pages, all-in-one page, ItemList và điều kiện carousel.
- Google Search Central – [General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): nội dung hiển thị, tính liên quan, chất lượng và chính sách chung.
- Google Search Central – [Introduction to structured data](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data): định dạng JSON-LD, Microdata, RDFa và cách sử dụng structured data.
- Schema.org – [Recipe](https://schema.org/Recipe): định nghĩa đầy đủ và thuộc tính của Recipe.
- Schema.org – [Course](https://schema.org/Course): định nghĩa và thuộc tính của Course.
- Schema.org – [ItemList](https://schema.org/ItemList): định nghĩa danh sách có cấu trúc.

## Kết luận

Recipe và Course list đều có thể dùng ItemList để mô tả trang tổng hợp, nhưng thực thể bên trong phải đúng với nội dung thực tế. Recipe dành cho một món ăn cụ thể, với name và image là hai thuộc tính bắt buộc cho Recipe rich result; các thuộc tính như nguyên liệu, hướng dẫn, thời gian và khẩu phần giúp mô tả công thức đầy đủ hơn. Course dành cho một chương trình học thực sự, có bài học hoặc mô-đun, kết quả học tập, người hướng dẫn và học viên.

Với Course list, cần có ít nhất ba khóa học, tên và mô tả hợp lệ, provider chính xác, cùng ItemList trên trang tổng hợp hoặc all-in-one. Điểm quan trọng là Google hiện chỉ hỗ trợ Course list rich result cho nội dung tiếng Anh. Website tiếng Việt có thể dùng Course để mô tả ngữ nghĩa, nhưng không nên hứa hẹn rich result này sẽ xuất hiện.

Trước khi phát hành, hãy đối chiếu từng thuộc tính với nội dung người dùng nhìn thấy, kiểm tra ItemList, URL và thứ tự, dùng Rich Results Test cùng URL Inspection, rồi theo dõi Search Console sau khi Google crawl lại. Markup hợp lệ là điều kiện kỹ thuật cần thiết; tính đúng đắn, đầy đủ và phù hợp của nội dung mới quyết định dữ liệu có đáng tin cậy hay không.
