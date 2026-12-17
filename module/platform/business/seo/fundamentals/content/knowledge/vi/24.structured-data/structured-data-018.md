## Quản lý structured data theo CMS và nguồn dữ liệu chuẩn

Dữ liệu có cấu trúc chỉ đáng tin cậy khi các giá trị trong markup được lấy từ nguồn dữ liệu đúng, được cập nhật cùng nội dung hiển thị và tuân theo một quy tắc thống nhất. Nếu website nhập thủ công JSON-LD ở từng trang, giá, tác giả, ngày xuất bản, tình trạng hàng hoặc thông tin doanh nghiệp rất dễ sai lệch sau khi CMS hay hệ thống vận hành thay đổi.

Quản lý structured data theo CMS cần bắt đầu từ mô hình nội dung và quyền sở hữu dữ liệu. CMS quản lý nội dung biên tập; PIM có thể quản lý thông tin sản phẩm; ERP hoặc hệ thống tồn kho quản lý giá và số lượng; DAM quản lý hình ảnh; hệ thống đánh giá quản lý review; taxonomy quản lý danh mục. Một trang có thể kết hợp nhiều nguồn, nhưng mỗi trường cần có nguồn chuẩn, quy tắc chuyển đổi, điều kiện hiển thị và cách xử lý khi dữ liệu thiếu.

Bài học này trình bày cách thiết kế nguồn dữ liệu chuẩn (source of truth), xây dựng content model trong CMS, lập bản đồ trường sang Schema.org, tạo lớp dữ liệu trung gian, sinh JSON-LD theo template, quản lý cập nhật và đa ngôn ngữ, kiểm tra tính nhất quán, xử lý cache và lỗi đồng bộ, đồng thời thiết lập quy trình phát hành và giám sát. Mục tiêu là tạo markup đúng với nội dung thực tế, có thể bảo trì trên quy mô lớn và không phụ thuộc vào thao tác sửa thủ công từng URL.

## 1. Vì sao structured data cần được quản lý từ nguồn dữ liệu?

Structured data mô tả các thực thể và quan hệ của trang bằng một định dạng máy có thể đọc. Ví dụ:

- Article mô tả bài viết, tác giả và ngày xuất bản.
- Product mô tả sản phẩm, thương hiệu và thuộc tính liên quan.
- Offer mô tả giá, tiền tệ và tình trạng cung cấp.
- Organization mô tả tổ chức và các thông tin nhận diện.
- BreadcrumbList mô tả đường dẫn phân cấp.
- LocalBusiness mô tả doanh nghiệp hoặc địa điểm kinh doanh.

Các giá trị này thường đã tồn tại trong CMS hoặc hệ thống nghiệp vụ. Nếu đội SEO nhập lại trong một trường JSON tùy ý, website có thể xuất hiện hai bản dữ liệu không đồng bộ:

| Dữ liệu trên giao diện | Dữ liệu trong structured data | Rủi ro |
|---|---|---|
| Giá sản phẩm mới là 2.490.000 đồng | Offer vẫn ghi 2.290.000 đồng | Người dùng và công cụ tìm kiếm nhận thông tin khác nhau. |
| Bài viết đã cập nhật | dateModified vẫn là ngày cũ | Thông tin thời gian không phản ánh nội dung. |
| Tác giả đã thay đổi | author vẫn là tài khoản cũ | Sai lệch về trách nhiệm nội dung. |
| Sản phẩm đã hết hàng | availability vẫn là InStock | Dữ liệu thương mại không chính xác. |
| Địa điểm đã đổi địa chỉ | PostalAddress vẫn chứa địa chỉ cũ | Người dùng có thể đến nhầm địa điểm. |

Nguồn dữ liệu chuẩn giúp xác định hệ thống nào sở hữu giá trị, ai được phép sửa, thời điểm cập nhật, cách xử lý xung đột và cách các template sử dụng dữ liệu đó. Khi giao diện và markup được sinh từ cùng một nguồn, nguy cơ sai lệch giảm đáng kể.

## 2. Phân biệt CMS, nguồn dữ liệu chuẩn và lớp trình bày

CMS không nhất thiết là nguồn dữ liệu chuẩn cho mọi trường. CMS thường quản lý nội dung biên tập và quy trình xuất bản, trong khi dữ liệu sản phẩm hoặc tồn kho có thể do hệ thống chuyên biệt quản lý.

| Hệ thống | Dữ liệu thường sở hữu | Ví dụ |
|---|---|---|
| CMS | Nội dung bài viết, tiêu đề, mô tả, tác giả, ngày xuất bản, taxonomy | Article, BlogPosting, landing page. |
| PIM (Product Information Management) | Mã sản phẩm, tên, thương hiệu, thuộc tính, mô tả chuẩn, biến thể | Product, ProductGroup, SKU. |
| ERP hoặc hệ thống thương mại | Giá bán, tiền tệ, tồn kho, trạng thái kinh doanh | Offer, price, availability. |
| DAM (Digital Asset Management) | Ảnh, video, bản quyền, caption, kích thước và biến thể media | image, video, thumbnail. |
| Hệ thống review | Nội dung đánh giá, tác giả đánh giá, điểm và trạng thái duyệt | Review, AggregateRating. |
| CRM hoặc hệ thống địa điểm | Thông tin liên hệ, khu vực phục vụ, trạng thái chi nhánh | Organization, LocalBusiness. |
| Taxonomy service | Danh mục, chủ đề, quan hệ cha-con và slug chuẩn | BreadcrumbList, category. |
| Identity hoặc author service | Hồ sơ tác giả, tên hiển thị, trang hồ sơ và thông tin công khai | Person, Organization. |

Lớp trình bày (frontend hoặc server rendering) nhận dữ liệu đã được chuẩn hóa rồi tạo HTML và structured data. Không nên để mỗi component tự truy vấn nhiều hệ thống và tự quyết định ý nghĩa của từng trường; điều đó làm quy tắc phân tán, khó kiểm tra và khó sửa khi thay đổi nguồn dữ liệu.

## 3. Xác định source of truth cho từng trường

Source of truth là hệ thống được chỉ định làm nguồn có thẩm quyền cho một trường dữ liệu. Không nhất thiết chỉ có một hệ thống chuẩn cho toàn bộ website. Có thể có một nguồn chuẩn cho giá, một nguồn khác cho tên tác giả và một nguồn khác cho địa chỉ chi nhánh.

### 3.1. Lập bảng quyền sở hữu dữ liệu

Ví dụ:

| Trường nghiệp vụ | Nguồn chuẩn | Hệ thống sử dụng | Quy tắc |
|---|---|---|---|
| Article headline | CMS | HTML, Article schema | Dùng tiêu đề đã xuất bản. |
| Article author | Author service hoặc CMS | HTML, Article schema | Dùng hồ sơ tác giả công khai. |
| datePublished | CMS publishing workflow | HTML, Article schema | Ghi lần xuất bản đầu tiên. |
| dateModified | CMS revision/publish event | HTML, Article schema | Cập nhật khi nội dung thay đổi đáng kể theo quy ước. |
| Product name | PIM | HTML, Product schema | Dùng tên sản phẩm chuẩn theo locale. |
| SKU/GTIN/MPN | PIM hoặc master product catalog | HTML, Product schema | Kiểm tra định dạng và tính duy nhất. |
| Price/currency | Pricing service hoặc ERP | HTML, Offer schema | Dùng giá áp dụng cho thị trường và thời điểm hiện tại. |
| Availability | Inventory service | HTML, Offer schema | Ánh xạ trạng thái theo quy tắc đã thống nhất. |
| Product image | DAM | HTML, Product schema | Chọn ảnh đã duyệt và có URL truy cập được. |
| Review rating | Review platform | HTML, AggregateRating | Chỉ tổng hợp đánh giá hợp lệ và được phép hiển thị. |
| Store address | Location management system | HTML, LocalBusiness | Dùng địa chỉ của đúng chi nhánh. |
| Breadcrumb hierarchy | Taxonomy service | HTML, BreadcrumbList | Dùng cùng cây phân cấp cho giao diện và schema. |

### 3.2. Một trường chỉ có một nguồn sở hữu chính

Nếu nhiều hệ thống cùng có giá trị cho một trường, cần chọn nguồn sở hữu và quy định đồng bộ. Ví dụ, CMS có thể lưu giá để hiển thị nhưng ERP mới là nguồn chuẩn về giá bán. Khi đó, CMS chỉ nhận giá đồng bộ từ ERP; biên tập viên không tự sửa trường giá.

Không dùng quy tắc “lấy giá trị được cập nhật gần nhất” nếu không có kiểm soát. Một bản import lỗi có thể ghi đè dữ liệu đúng. Nguồn ưu tiên phải dựa trên quyền sở hữu, không chỉ timestamp.

### 3.3. Quy định fallback

Khi nguồn chuẩn không trả dữ liệu, cần xác định hành vi:

- Bỏ thuộc tính optional nếu không có dữ liệu hợp lệ.
- Không tự điền giá trị giả để schema trông đầy đủ.
- Không lấy giá cũ từ cache vô thời hạn khi pricing service lỗi.
- Không dùng địa chỉ của trụ sở chính thay cho chi nhánh nếu trang nói về chi nhánh khác.
- Ghi log để đội vận hành xử lý khi trường bắt buộc cho template bị thiếu.

Fallback phải được thiết kế theo từng trường và từng loại nội dung. Một trường thiếu có thể khiến trang vẫn hiển thị bình thường nhưng không đủ điều kiện cho một rich result cụ thể.

## 4. Xây dựng content model trong CMS

Content model xác định mỗi loại nội dung có những trường nào, kiểu dữ liệu gì, trường nào bắt buộc và ai được phép sửa.

Ví dụ content model cho Article:

| Trường CMS | Kiểu dữ liệu | Bắt buộc | Dùng cho |
|---|---|---|---|
| title | Text | Có | headline, h1 |
| slug | Slug | Có | URL |
| summary | Rich text hoặc text | Theo template | description |
| body | Rich text | Có | articleBody hoặc nội dung hiển thị |
| author_id | Reference | Có theo chính sách biên tập | author |
| published_at | Date/time | Khi xuất bản | datePublished |
| updated_at | Date/time | Khi cập nhật | dateModified |
| hero_asset_id | Asset reference | Theo template | image |
| section_id | Taxonomy reference | Có nếu dùng breadcrumb | isPartOf, breadcrumb |
| locale | Locale | Có | inLanguage, URL và hreflang |
| publication_status | Enum | Có | Điều kiện sinh markup |

Content model cho Product có thể tham chiếu dữ liệu PIM thay vì sao chép tất cả thuộc tính vào CMS. CMS có thể lưu nội dung biên tập riêng như phần giới thiệu, hướng dẫn sử dụng hoặc nội dung SEO; dữ liệu định danh, giá và tồn kho lấy từ hệ thống chuyên biệt.

### 4.1. Dùng kiểu dữ liệu rõ ràng

Ưu tiên field có kiểu:

- Date/time cho ngày giờ.
- Decimal hoặc integer cho giá và số lượng.
- Boolean cho trạng thái bật/tắt.
- Enum cho availability hoặc publication status.
- Reference cho tác giả, sản phẩm, địa điểm và asset.
- URL field đã được xác thực cho liên kết.

Không lưu giá dưới dạng chuỗi tùy ý như “khoảng 2,5 triệu” nếu cần tạo Offer.price. Lưu giá trị số và currency riêng; giao diện có thể định dạng thành chuỗi phù hợp với ngôn ngữ.

### 4.2. Phân biệt nội dung biên tập và dữ liệu kỹ thuật

Trường nội dung như headline hoặc body phục vụ biên tập. Trường như SKU, GTIN, priceValidUntil hoặc availability có quy tắc dữ liệu riêng. Không nên gom mọi thứ vào một trường JSON tự do vì CMS khó xác thực, khó tìm kiếm và khó phân quyền.

### 4.3. Không để biên tập viên phải viết JSON-LD thủ công

Biên tập viên nên nhập nội dung qua form CMS có nhãn rõ ràng. Template hoặc service tạo structured data tự động từ các trường đã kiểm tra. Nếu cần hỗ trợ ngoại lệ, dùng cấu hình có kiểm soát và schema validation; không cho phép dán bất kỳ script JSON-LD nào vào body mà không qua kiểm tra.

## 5. Kiến trúc sinh structured data

Một kiến trúc có thể tổ chức theo luồng:

    CMS / PIM / ERP / DAM / Review / Taxonomy
                     |
                     v
             Đồng bộ và xác thực
                     |
                     v
          Canonical content model
                     |
                     v
           Schema mapping layer
                     |
              +------+------+
              |             |
              v             v
          HTML view      JSON-LD
              |             |
              +------+------+
                     |
                     v
               Published page

Canonical content model là cấu trúc trung gian thống nhất, không nhất thiết là một hệ thống lưu trữ mới. Nó có thể là một object được tạo từ các nguồn chuẩn khi render hoặc publish.

### 5.1. Vì sao cần lớp mapping?

Lớp mapping chuyển khái niệm nghiệp vụ thành thuộc tính Schema.org và quy tắc riêng của công cụ tìm kiếm.

Ví dụ:

- Trạng thái inventory “available” có thể ánh xạ sang schema.org/InStock.
- Trạng thái “preorder” có thể ánh xạ sang PreOrder nếu đúng ý nghĩa.
- Trạng thái “discontinued” không nên tự ánh xạ sang OutOfStock nếu sản phẩm đã bị ngừng kinh doanh và trang thể hiện điều đó.
- Ngày xuất bản nội bộ có thể được lưu UTC rồi định dạng ISO 8601.
- Danh sách asset có thể được chuyển thành URL ảnh đầy đủ và có thể crawl.

Mapping cần có kiểm tra kiểu dữ liệu, giá trị cho phép và quy tắc fallback. Không để frontend tự diễn giải enum khác nhau giữa desktop, mobile và các template.

### 5.2. Dùng template theo page type

Tạo template riêng cho từng loại trang:

| Page type | Kiểu schema thường cân nhắc |
|---|---|
| Bài viết | Article, BlogPosting hoặc NewsArticle tùy nội dung. |
| Trang sản phẩm | Product và Offer khi đủ dữ liệu. |
| Trang danh mục | ItemList hoặc BreadcrumbList khi phù hợp. |
| Trang doanh nghiệp | Organization hoặc LocalBusiness theo thực thể. |
| Trang sự kiện | Event nếu có sự kiện thật và đủ thông tin. |
| Trang hỏi đáp | QAPage khi đáp ứng điều kiện. |
| Trang diễn đàn | DiscussionForumPosting khi là bài đăng do người dùng tạo. |

Không gắn tất cả loại schema lên mọi URL. Chỉ tạo thực thể phù hợp với nội dung chính và những thực thể liên quan thật sự có trên trang.

## 6. Ánh xạ CMS field sang Schema.org

Mapping nên được ghi thành tài liệu có phiên bản và có người chịu trách nhiệm.

Ví dụ cho Article:

| Nguồn CMS | Schema.org property | Quy tắc |
|---|---|---|
| title | headline | Dùng tiêu đề hiển thị. |
| author reference | author | Tham chiếu Person hoặc Organization có tên hợp lệ. |
| published_at | datePublished | ISO 8601, không dùng ngày import. |
| updated_at | dateModified | Chỉ cập nhật khi nội dung thực sự được sửa theo quy ước. |
| hero image asset | image | Dùng URL ảnh có thể truy cập, phù hợp nội dung. |
| locale | inLanguage | Dùng mã ngôn ngữ phù hợp. |
| canonical URL | mainEntityOfPage hoặc url | Dùng URL chuẩn của trang. |

Ví dụ cho Product:

| Nguồn dữ liệu | Schema.org property | Quy tắc |
|---|---|---|
| PIM product name | name | Tên sản phẩm chuẩn theo thị trường. |
| PIM brand reference | brand | Thực thể Brand hoặc Organization có tên đúng. |
| PIM SKU | sku | Mã định danh nội bộ chính xác. |
| PIM GTIN | gtin8/gtin12/gtin13/gtin14 | Chọn đúng loại và độ dài mã. |
| Pricing service | offers.price | Giá trị số, không chứa ký hiệu tiền tệ. |
| Pricing service | offers.priceCurrency | Mã tiền tệ ISO 4217. |
| Inventory service | offers.availability | Ánh xạ enum theo trạng thái thật. |
| DAM | image | Ảnh đại diện của đúng sản phẩm hoặc biến thể. |
| Review service | aggregateRating | Chỉ khi có đánh giá hợp lệ và được hiển thị. |

### 6.1. Mapping một-một hay chuyển đổi?

Không phải mọi field CMS đều tương ứng trực tiếp với property schema. Có trường cần:

- Chuyển đổi kiểu, ví dụ DateTime sang ISO 8601.
- Chuẩn hóa chuỗi, ví dụ bỏ khoảng trắng thừa.
- Kết hợp nhiều field, ví dụ address gồm street, locality, region, postal code và country.
- Tạo thực thể tham chiếu, ví dụ author thành Person.
- Lọc dữ liệu, ví dụ chỉ lấy ảnh đã duyệt.
- Tính toán, ví dụ số lượng đánh giá hợp lệ.

Mỗi phép chuyển đổi phải có quy tắc và test dữ liệu biên. Không nên dùng một hàm định dạng chung cho các trường có ngữ nghĩa khác nhau.

## 7. Quản lý thực thể và @id ổn định

Khi một trang mô tả nhiều thực thể có quan hệ, @id giúp nhận diện cùng một thực thể qua các khối JSON-LD hoặc URL khác nhau.

Ví dụ:

    {
      "@context": "https://schema.org",
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example Company",
      "url": "https://www.example.com/"
    }

Một Article có thể tham chiếu tổ chức xuất bản:

    {
      "@context": "https://schema.org",
      "@type": "Article",
      "@id": "https://www.example.com/guides/seo/#article",
      "headline": "Hướng dẫn SEO cơ bản",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    }

URL @id cần ổn định và có ý nghĩa. Không tạo ID ngẫu nhiên mỗi lần render. Không dùng cùng một @id cho hai thực thể khác nhau. Nếu website có nhiều ngôn ngữ hoặc nhiều chi nhánh, cần quy định ID theo thực thể và locale phù hợp.

### 7.1. Tránh tạo thực thể trùng lặp

Một trang có thể có JSON-LD do theme tạo, plugin SEO tạo và custom code tạo. Nếu cả ba cùng mô tả Organization hoặc Product nhưng dùng giá trị khác nhau, Google có thể nhận nhiều thực thể mâu thuẫn.

Hãy lập danh sách thành phần chịu trách nhiệm tạo schema:

- Theme hoặc template.
- Plugin SEO.
- Plugin thương mại điện tử.
- Custom integration.
- Tag manager hoặc script chèn ngoài.

Chọn một nguồn sở hữu chính cho từng loại thực thể. Nếu cần nhiều block JSON-LD, chúng phải liên kết nhất quán bằng @id và không tạo bản ghi cạnh tranh.

## 8. Ví dụ sinh Article JSON-LD từ CMS

Giả sử CMS có:

- Tiêu đề: “Cách xây dựng cấu trúc website dễ crawl”.
- URL canonical: https://www.example.com/guides/site-architecture/
- Tác giả: Nguyễn An, có hồ sơ công khai.
- Ngày xuất bản và cập nhật.
- Ảnh đại diện đã được duyệt.
- Ngôn ngữ tiếng Việt.

JSON-LD được sinh từ cùng các trường dùng để render trang:

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "Article",
      "@id": "https://www.example.com/guides/site-architecture/#article",
      "mainEntityOfPage": {
        "@type": "WebPage",
        "@id": "https://www.example.com/guides/site-architecture/"
      },
      "headline": "Cách xây dựng cấu trúc website dễ crawl",
      "image": [
        "https://www.example.com/media/site-architecture-1200x630.webp"
      ],
      "datePublished": "2026-10-12T09:00:00+07:00",
      "dateModified": "2026-11-04T14:30:00+07:00",
      "author": {
        "@type": "Person",
        "name": "Nguyễn An",
        "url": "https://www.example.com/authors/nguyen-an/"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "inLanguage": "vi"
    }
    </script>

Giá trị ví dụ chỉ minh họa cấu trúc. Trong production, không sao chép nguyên văn mà phải lấy từ record CMS đã xuất bản và xác thực. Nếu tác giả hoặc ảnh chưa có, xử lý theo yêu cầu của template và hướng dẫn của loại rich result; không bịa giá trị.

## 9. Ví dụ sinh Product và Offer từ PIM, pricing và inventory

Giả sử một trang sản phẩm có tên, thương hiệu, SKU từ PIM; giá và tiền tệ từ pricing service; availability từ inventory service; ảnh từ DAM.

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "Product",
      "@id": "https://shop.example.com/products/air-cleaner-a/#product",
      "name": "Máy lọc không khí Air Cleaner A",
      "image": [
        "https://shop.example.com/media/air-cleaner-a-front.webp"
      ],
      "description": "Máy lọc không khí cho không gian gia đình.",
      "sku": "AC-A-100",
      "brand": {
        "@type": "Brand",
        "name": "Example Home"
      },
      "offers": {
        "@type": "Offer",
        "url": "https://shop.example.com/products/air-cleaner-a/",
        "price": "2490000",
        "priceCurrency": "VND",
        "availability": "https://schema.org/InStock"
      }
    }
    </script>

Trong hệ thống thật:

- Giá phải là giá hiện hành cho đúng thị trường, biến thể và thời điểm.
- Tiền tệ phải khớp với giá và nội dung giao diện.
- Availability phải lấy từ trạng thái tồn kho hoặc khả năng cung cấp thực tế.
- URL Offer phải dẫn đến trang mua đúng sản phẩm.
- Mô tả phải phản ánh sản phẩm hiển thị.
- Không thêm AggregateRating nếu website không có đánh giá hợp lệ.

Nếu sản phẩm có nhiều biến thể với giá và SKU khác nhau, cần chọn mô hình ProductGroup/hasVariant hoặc cấu trúc Product phù hợp. Không gom nhiều biến thể thành một Offer duy nhất nếu người dùng phải chọn biến thể mới xác định được giá.

## 10. Chuẩn hóa giá, tiền tệ và tình trạng hàng

Giá là trường thường thay đổi nhanh và có ảnh hưởng trực tiếp đến niềm tin người dùng.

### 10.1. Lưu giá dưới dạng dữ liệu có kiểu

Nên lưu:

- Giá trị số.
- Mã tiền tệ.
- Thị trường hoặc khu vực áp dụng.
- Loại giá: niêm yết, khuyến mại hoặc giá theo điều kiện.
- Thời điểm bắt đầu và kết thúc nếu có.
- Biến thể hoặc SKU áp dụng.

Không lưu một chuỗi “2.490.000đ giảm còn 2.290.000đ” rồi cố tách bằng regex để tạo Offer. Giá hiển thị có thể định dạng theo locale, nhưng schema cần giá trị số và currency riêng.

### 10.2. Availability là enum có quy tắc

Các trạng thái nghiệp vụ có thể gồm:

- Còn hàng.
- Tạm hết hàng.
- Có thể đặt trước.
- Ngừng kinh doanh.
- Chỉ có tại cửa hàng.
- Không cung cấp ở thị trường hiện tại.

Ánh xạ sang Schema.org availability cần dựa trên ý nghĩa thật và loại trang. Không biến mọi trạng thái không có hàng thành OutOfStock nếu sản phẩm đã bị ngừng cung cấp vĩnh viễn; khi không có giá trị phù hợp hoặc dữ liệu không chắc chắn, hãy bỏ trường hoặc chọn cấu trúc thích hợp.

### 10.3. Đồng bộ thời gian thực và cache

Nếu giá/tồn kho thay đổi thường xuyên, cần xác định độ trễ chấp nhận được:

- Cache giá trong bao lâu?
- Khi inventory cập nhật, cache HTML có bị xóa không?
- JSON-LD và giao diện có dùng cùng một snapshot dữ liệu không?
- Khi API lỗi, có hiển thị trạng thái cũ hay bỏ Offer?

Không để HTML hiển thị giá mới nhưng JSON-LD còn giá cũ do hai lớp cache khác nhau. Nếu cần cache, nên tạo snapshot nhất quán hoặc invalidation theo sự kiện cập nhật.

## 11. Quản lý tác giả và ngày xuất bản

Thông tin author và ngày đăng thường đến từ workflow biên tập.

### 11.1. Author

CMS nên tham chiếu author record thay vì lưu tên tác giả tự do trên từng bài. Author record có thể chứa:

- Tên hiển thị.
- URL hồ sơ.
- Vai trò hoặc chuyên môn công khai.
- Ảnh đại diện nếu có.
- Tổ chức liên quan.

Khi tác giả đổi tên hoặc URL hồ sơ, cập nhật một record để các bài liên quan được đồng bộ. Không thay author của bài cũ chỉ vì người biên tập mới tiếp quản nếu người đó không thực sự là tác giả hoặc người chịu trách nhiệm nội dung.

### 11.2. datePublished và dateModified

datePublished nên lấy từ thời điểm bài được xuất bản lần đầu. dateModified lấy từ revision hoặc publish event theo quy ước. Không dùng ngày đồng bộ vào hệ thống, ngày build website hoặc ngày crawler truy cập làm ngày cập nhật nội dung.

Nếu chỉ sửa lỗi chính tả nhỏ, tổ chức có thể không muốn thay đổi dateModified. Hãy định nghĩa rõ thay đổi nào được xem là cập nhật nội dung đáng kể và áp dụng nhất quán.

## 12. Quản lý hình ảnh và media từ DAM

DAM thường là nguồn chuẩn cho media, nhưng CMS có thể quyết định asset nào dùng cho từng bài hoặc sản phẩm.

Các trường nên quản lý:

- Asset ID ổn định.
- URL hoặc rendition phù hợp.
- Alt text và caption theo ngữ cảnh.
- Kích thước, định dạng và tỉ lệ.
- Quyền sử dụng và thời hạn bản quyền.
- Trạng thái duyệt.
- Quan hệ với sản phẩm, bài viết hoặc chiến dịch.

Khi sinh image trong schema:

- Chọn ảnh thực sự đại diện cho nội dung.
- Dùng URL có thể crawl và trả ảnh hợp lệ.
- Không dùng ảnh placeholder hoặc ảnh đã hết quyền.
- Không lấy thumbnail nội bộ yêu cầu token hoặc đăng nhập.
- Đồng bộ ảnh với nội dung hiển thị.

Một asset có thể có nhiều rendition. Cần chọn ảnh đủ lớn và phù hợp yêu cầu của loại rich result; không mặc định URL thumbnail nhỏ nhất là ảnh schema tốt nhất.

## 13. Quản lý review và AggregateRating

Review có thể được lưu trong hệ thống đánh giá độc lập. Khi tích hợp:

- Chỉ lấy đánh giá hợp lệ, đã xuất bản và gắn với đúng sản phẩm hoặc thực thể.
- Không cộng review của nhiều SKU không liên quan.
- Không đưa đánh giá nội bộ chưa hiển thị lên trang vào schema.
- Không tự tạo rating từ điểm khảo sát không phải review của khách hàng.
- Cập nhật ratingValue và reviewCount theo cùng một tập dữ liệu.

Nếu giao diện hiển thị 4,6/5 từ 120 đánh giá, schema không được ghi 4,9/5 từ 200 đánh giá. Cần xác định cách làm tròn và cách lọc đánh giá bị xóa, spam hoặc trùng lặp.

Ngoài yêu cầu Schema.org, Google có chính sách riêng về review snippet và self-serving reviews. Một markup hợp lệ không đồng nghĩa loại trang hoặc quan hệ đánh giá đủ điều kiện hiển thị review snippet. Hãy kiểm tra hướng dẫn hiện hành cho loại thực thể cụ thể trước khi bật template.

## 14. Quản lý Organization, LocalBusiness và địa điểm

Thông tin tổ chức và chi nhánh thường nằm trong hệ thống quản lý doanh nghiệp hoặc địa điểm.

### 14.1. Organization

Nguồn dữ liệu chuẩn có thể quản lý:

- Tên pháp lý hoặc tên thương hiệu công khai.
- URL chính.
- Logo.
- Địa chỉ trụ sở nếu phù hợp.
- Kênh liên hệ công khai.
- Hồ sơ mạng xã hội chính thức.

Không đưa dữ liệu nội bộ, số điện thoại cá nhân hoặc địa chỉ riêng không công khai vào schema.

### 14.2. LocalBusiness

Mỗi chi nhánh cần record riêng:

- Tên địa điểm.
- Địa chỉ đầy đủ.
- Số điện thoại công khai.
- Giờ mở cửa theo ngày và múi giờ địa phương.
- URL trang chi nhánh.
- Tọa độ nếu có dữ liệu chính xác.
- Trạng thái hoạt động.

Không dùng một địa chỉ chung cho mọi trang chi nhánh. Nếu cửa hàng đóng cửa, cần cập nhật trang và dữ liệu theo trạng thái thực tế.

### 14.3. Nhiều địa điểm và @id

Tạo ID ổn định riêng cho từng chi nhánh. Có thể dùng parentOrganization để liên kết chi nhánh với tổ chức mẹ khi quan hệ đó đúng. Tránh dùng chung một @id cho tất cả cửa hàng vì chúng là các thực thể khác nhau.

## 15. Breadcrumb và taxonomy

BreadcrumbList nên được tạo từ cùng cây phân cấp mà giao diện dùng để hiển thị breadcrumb. Nếu giao diện cho thấy:

    Trang chủ > Thiết bị gia dụng > Máy lọc không khí > Model A

thì schema cần mô tả cùng thứ tự và URL tương ứng.

Nguồn taxonomy cần quy định:

- ID danh mục.
- Tên hiển thị theo locale.
- URL chuẩn.
- Quan hệ cha-con.
- Danh mục ưu tiên nếu sản phẩm thuộc nhiều danh mục.

Nếu một sản phẩm thuộc nhiều danh mục, cần xác định breadcrumb chính theo logic điều hướng hoặc canonical content model. Không tạo nhiều BreadcrumbList mâu thuẫn chỉ vì CMS cho phép chọn nhiều category.

## 16. Quản lý đa ngôn ngữ và đa thị trường

Một nội dung có thể có nhiều phiên bản ngôn ngữ hoặc thị trường. Dữ liệu có cấu trúc cần phản ánh phiên bản đang hiển thị.

Kiểm tra:

- name, headline và description có đúng ngôn ngữ không?
- Giá và currency có khớp thị trường không?
- Availability có phản ánh khả năng cung cấp ở thị trường đó không?
- Địa chỉ và giờ mở cửa có dùng múi giờ địa phương không?
- URL và canonical có đúng phiên bản locale không?
- inLanguage có khớp nội dung không?
- Hreflang có liên kết đúng các phiên bản tương đương không?

Không dịch máy tên thương hiệu, SKU, GTIN hoặc tên pháp lý nếu dữ liệu chuẩn không yêu cầu. Không dùng giá VND trên trang phục vụ thị trường có currency khác.

### 16.1. Quan hệ giữa canonical và hreflang

Mỗi phiên bản ngôn ngữ thường cần canonical về chính URL của phiên bản đó nếu đây là nội dung riêng cho locale. Hreflang liên kết các phiên bản tương đương. Structured data nên được sinh theo URL và ngôn ngữ của trang hiện tại, không dùng một block schema của ngôn ngữ khác cho mọi locale.

## 17. Quy trình nội dung từ draft đến publish

Structured data không nên xuất hiện như nội dung đã xuất bản khi bài vẫn là draft hoặc chờ duyệt.

Một workflow có thể gồm:

1. Draft: nội dung được tạo, chưa công khai.
2. Review: biên tập viên kiểm tra nội dung và nguồn.
3. Approved: nội dung được duyệt.
4. Scheduled: đặt lịch xuất bản.
5. Published: trang công khai và đủ điều kiện sinh schema.
6. Updated: nội dung được chỉnh sửa theo revision.
7. Unpublished hoặc archived: nội dung không còn công khai.
8. Deleted: nội dung bị xóa theo chính sách lưu trữ.

Template phải kiểm tra publication status trước khi sinh markup. Draft preview có thể hiển thị dữ liệu để người biên tập xem trước, nhưng không được phát hành công khai hoặc cho crawler index như trang đã xuất bản.

## 18. Tạo structured data từ cùng nguồn với HTML

Một nguyên tắc quan trọng là HTML và JSON-LD phải lấy từ cùng một snapshot dữ liệu hoặc cùng một hàm mapping.

Ví dụ logic:

    const productView = buildProductView(productRecord, priceRecord, stockRecord);
    const html = renderProductPage(productView);
    const jsonLd = buildProductJsonLd(productView);

Trong đó productView đã chuẩn hóa:

- Tên và mô tả.
- SKU và thương hiệu.
- Giá và tiền tệ.
- Availability.
- Ảnh.
- URL canonical.

Nếu HTML và JSON-LD gọi các API khác nhau ở thời điểm khác nhau, giá hoặc trạng thái hàng có thể lệch nhau. Hãy tạo dữ liệu đã chuẩn hóa một lần cho request hoặc publish snapshot rồi dùng cho cả hai.

### 18.1. JSON encoding an toàn

Khi sinh JSON-LD, dùng JSON serializer của framework hoặc thư viện chuẩn. Không nối chuỗi thủ công từ dữ liệu CMS vì dấu ngoặc kép, ký tự xuống dòng, dấu gạch chéo hoặc nội dung người dùng có thể làm hỏng JSON hoặc tạo nguy cơ injection.

Không chèn HTML chưa được làm sạch vào trường text. Nếu cần lấy nội dung từ rich text, hãy chuyển thành văn bản theo quy tắc an toàn và giữ đúng nội dung người dùng nhìn thấy.

### 18.2. Render server-side hay client-side?

JSON-LD có thể được render server-side hoặc được thêm bằng JavaScript. Server-side thường giúp dữ liệu có sẵn ngay trong HTML ban đầu và dễ kiểm soát hơn. Nếu thêm bằng JavaScript, cần bảo đảm Google có thể render script, dữ liệu không phụ thuộc thao tác người dùng và không tạo ra markup khác với nội dung hiển thị.

Đối với template quan trọng hoặc dữ liệu thay đổi thường xuyên, ưu tiên cách render có thể kiểm tra và xác minh ổn định.

## 19. Quản lý cache và đồng bộ nhiều hệ thống

Cache cải thiện hiệu năng nhưng có thể làm structured data cũ hơn giao diện.

Các lớp cache thường gặp:

- Cache API từ PIM, ERP hoặc inventory.
- Cache dữ liệu trong CMS.
- Cache object hoặc application.
- Cache HTML tại server.
- CDN cache.
- Cache trình duyệt.

### 19.1. Xác định TTL theo loại dữ liệu

Không nhất thiết mọi trường có cùng TTL:

| Dữ liệu | Tính chất | Cách quản lý |
|---|---|---|
| Article headline | Ít thay đổi | Cache tương đối dài, purge khi publish. |
| Author profile | Thay đổi không thường xuyên | Cache theo author record và invalidate khi cập nhật. |
| Product description | Thay đổi theo đợt | Đồng bộ từ PIM và purge trang liên quan. |
| Price | Có thể thay đổi thường xuyên | TTL ngắn hoặc event invalidation. |
| Availability | Có thể thay đổi nhanh | Đồng bộ theo inventory event hoặc TTL ngắn. |
| Review aggregate | Thay đổi theo review mới | Tính toán lại theo lịch hoặc event, có timestamp. |
| Store hours | Thay đổi theo lịch và ngày lễ | Quản lý timezone và ngày đặc biệt. |

### 19.2. Event-driven invalidation

Khi PIM thay đổi giá trị sản phẩm, hệ thống có thể phát sự kiện để:

1. Cập nhật cache canonical product model.
2. Xác định các URL dùng sản phẩm đó.
3. Purge HTML và structured data liên quan.
4. Ghi log thời điểm đồng bộ.
5. Kiểm tra lại trang sau khi cache được làm mới.

Không cần rebuild toàn bộ website nếu chỉ một sản phẩm thay đổi. Dùng quan hệ giữa record và URL để cập nhật có mục tiêu.

### 19.3. Xử lý lỗi nguồn dữ liệu

Nếu một nguồn bị lỗi:

- Không phát hành dữ liệu bịa hoặc tự suy đoán.
- Dùng fallback đã được phê duyệt nếu có.
- Bỏ trường optional khi không thể xác minh.
- Giữ snapshot gần nhất chỉ khi chính sách cho phép và dữ liệu vẫn còn hiệu lực.
- Ghi log, cảnh báo và theo dõi thời gian lỗi.

Đối với dữ liệu giá hoặc tồn kho, cần cân nhắc rủi ro hiển thị giá cũ cao hơn lợi ích giữ markup đầy đủ.

## 20. Kiểm tra dữ liệu trước khi sinh markup

Validation nên diễn ra ở nhiều lớp.

### 20.1. Validation cấp field

- Field bắt buộc không rỗng.
- URL hợp lệ và dùng scheme phù hợp.
- Ngày giờ đúng định dạng.
- Giá là số hợp lệ.
- Currency thuộc danh sách mã được hỗ trợ.
- Enum availability nằm trong tập giá trị cho phép.
- ID tham chiếu tồn tại.
- Ảnh đã duyệt và có URL truy cập.

### 20.2. Validation cấp thực thể

- Product có định danh phù hợp và Offer khớp sản phẩm.
- Article có headline và tác giả đúng.
- LocalBusiness có địa chỉ của đúng chi nhánh.
- Breadcrumb không chứa vòng lặp hoặc node không tồn tại.
- Review aggregate có số lượng và rating nhất quán.
- QAPage có đúng một Question và câu trả lời đúng trạng thái.

### 20.3. Validation cấp trang

- Markup mô tả đúng nội dung chính của URL.
- Canonical và URL trong schema nhất quán.
- Không tạo nhiều thực thể chính mâu thuẫn.
- Nội dung markup hiển thị với người dùng.
- Không có giá trị thuộc thị trường hoặc locale khác.
- Không có trường bị cache cũ.

### 20.4. Validation cấp template

Kiểm tra một tập trang đại diện:

- Trang đầy đủ dữ liệu.
- Trang thiếu ảnh hoặc tác giả.
- Sản phẩm hết hàng.
- Sản phẩm có nhiều biến thể.
- Bài đã cập nhật.
- Bài đã unpublish.
- Chi nhánh đóng cửa.
- Trang locale khác.

## 21. Kiểm thử tự động trong quy trình phát triển

Structured data có thể được kiểm tra trong CI hoặc trước khi publish.

Các bước có thể gồm:

1. Unit test cho mapping function.
2. Schema validation cho JSON output.
3. Snapshot test cho template.
4. Integration test với record CMS/PIM giả lập.
5. Kiểm tra URL canonical và @id.
6. Kiểm tra dữ liệu HTML và JSON-LD dùng chung giá trị.
7. Kiểm tra trường bắt buộc theo page type.
8. So sánh schema output giữa phiên bản template trước và sau.

Ví dụ test logic:

    expect(productSchema.offers.price).toBe(productView.price);
    expect(productSchema.offers.priceCurrency).toBe(productView.currency);
    expect(productSchema.offers.availability).toBe(productView.schemaAvailability);
    expect(productSchema.url).toBe(productView.canonicalUrl);

Đây là ví dụ minh họa. Trong code thật, cần kiểm tra cấu trúc object đúng theo schema builder và dữ liệu test không chứa thông tin khách hàng thật.

### 21.1. Test dữ liệu biên

Nên kiểm tra:

- Giá bằng 0, giá âm hoặc giá thiếu.
- Availability không xác định.
- Ngày xuất bản ở múi giờ khác.
- Tên có ký tự đặc biệt.
- Mô tả chứa dấu ngoặc kép hoặc xuống dòng.
- Ảnh không truy cập được.
- Tác giả bị xóa hoặc hồ sơ chuyển URL.
- Sản phẩm có nhiều currency hoặc variant.
- Bài bị unpublish nhưng cache chưa purge.

## 22. Kiểm tra thủ công bằng công cụ tìm kiếm

### 22.1. Schema Markup Validator

Dùng Schema Markup Validator để kiểm tra cấu trúc Schema.org tổng quát, các loại và thuộc tính được nhận diện.

### 22.2. Rich Results Test

Dùng Rich Results Test để kiểm tra những loại structured data mà Google hỗ trợ cho rich result. Công cụ có thể chỉ ra trường bắt buộc, trường khuyến nghị và lỗi liên quan.

Không phải mọi kiểu Schema.org đều tạo rich result. Markup hợp lệ ở cấp từ vựng không bảo đảm trang đủ điều kiện cho một tính năng cụ thể của Google.

### 22.3. URL Inspection

Kiểm tra:

- Google có thể crawl URL không?
- HTML render có chứa nội dung và structured data không?
- Trang có bị noindex hoặc robots chặn không?
- Canonical Google chọn có khớp URL mong muốn không?
- Dữ liệu có cấu trúc trong bản render có mới không?

### 22.4. Search Console

Theo dõi báo cáo enhancement hoặc rich result nếu Google cung cấp cho loại dữ liệu đó. Kiểm tra xu hướng mục hợp lệ, lỗi, cảnh báo và URL bị ảnh hưởng. Không nhầm báo cáo không tồn tại với lỗi markup; Google không cung cấp báo cáo riêng cho mọi loại Schema.org.

## 23. Quản lý phiên bản schema và template

Khi thay đổi content model hoặc template, cần quản lý migration:

- Ghi phiên bản mapping.
- Ghi lý do thay đổi.
- Liệt kê page type bị ảnh hưởng.
- Xác định field được thêm, bỏ hoặc đổi nguồn.
- Kiểm tra backward compatibility.
- Chạy test với dữ liệu cũ và mới.
- Phát hành theo từng nhóm template.
- Theo dõi lỗi sau deploy.

Ví dụ, trường price chuyển từ CMS sang pricing service. Cần xác định thời điểm dừng dùng trường cũ, cách xử lý bản ghi chưa được đồng bộ và cách rollback nếu service mới lỗi.

Không thay đổi schema version hoặc template toàn bộ website cùng lúc nếu chưa có test và kế hoạch khôi phục. Một thay đổi nhỏ trong mapping có thể ảnh hưởng hàng nghìn URL.

## 24. Quản trị quyền và trách nhiệm

Phân quyền giúp tránh sửa dữ liệu không đúng thẩm quyền:

| Vai trò | Trách nhiệm |
|---|---|
| SEO | Xác định mục tiêu tìm kiếm, loại schema, yêu cầu Google và quy tắc nội dung. |
| Content editor | Nhập và duyệt nội dung biên tập trong CMS. |
| Product data team | Quản lý dữ liệu chuẩn của sản phẩm trong PIM. |
| Pricing/inventory team | Quản lý giá, tiền tệ và trạng thái cung cấp. |
| Developer | Xây mapping, template, validation và cache invalidation. |
| QA | Kiểm tra dữ liệu, template, thiết bị và regression. |
| Data governance | Quy định nguồn chuẩn, quyền truy cập, retention và audit trail. |

Mỗi trường cần có owner và người xử lý khi sai. Nếu một lỗi giá xuất hiện, đội SEO không nên tự sửa một bản JSON-LD riêng; cần tìm nguồn chuẩn và sửa đúng hệ thống sở hữu.

## 25. Theo dõi và cảnh báo

Một dashboard vận hành có thể theo dõi:

- Số URL có schema theo page type.
- Tỷ lệ URL có lỗi validation.
- Số trường bắt buộc bị thiếu.
- Tỷ lệ mismatch giữa HTML và JSON-LD.
- Tuổi dữ liệu giá/tồn kho.
- Số URL dùng canonical hoặc @id sai.
- Lỗi render JSON hoặc script bị thiếu.
- Tỷ lệ schema output thay đổi sau deploy.
- Báo cáo enhancement và rich result trong Search Console.

Thiết lập cảnh báo khi:

- Giá trong schema khác giá giao diện.
- Sản phẩm hết hàng nhưng markup còn InStock.
- Bài unpublish vẫn xuất hiện trong sitemap hoặc markup.
- Template mới tạo trùng thực thể Organization/Product.
- Tỷ lệ lỗi tăng đột ngột sau deploy.
- API nguồn chuẩn lỗi quá ngưỡng.

Không dùng một chỉ số tổng hợp duy nhất để đánh giá. Hãy cảnh báo theo mức độ nghiêm trọng và số URL bị ảnh hưởng.

## 26. Ví dụ thực hành: thay đổi giá từ hệ thống pricing

Một website bán hàng dùng CMS để tạo trang sản phẩm, PIM để quản lý tên và SKU, pricing service để quản lý giá, inventory service để quản lý trạng thái hàng.

### 26.1. Luồng dữ liệu

1. PIM gửi product ID, tên, brand, SKU và ảnh.
2. Pricing service trả giá hiện tại theo thị trường.
3. Inventory service trả trạng thái hàng.
4. Backend tạo ProductView đã chuẩn hóa.
5. HTML và Product/Offer JSON-LD cùng sử dụng ProductView.
6. Khi giá đổi, event pricing invalidates cache của các URL liên quan.

### 26.2. Tình huống lỗi

Giá mới đã được pricing service cập nhật nhưng CDN vẫn lưu HTML cũ. Giao diện và JSON-LD cùng lấy từ HTML cache nên cả hai hiển thị giá cũ. Sau đó frontend lấy API giá mới và cập nhật giao diện bằng JavaScript, khiến người dùng thấy giá mới nhưng JSON-LD vẫn cũ.

### 26.3. Cách xử lý

- Xác định thời điểm pricing event phát sinh.
- Kiểm tra cache ở backend, page cache và CDN.
- Dùng cùng snapshot giá cho server render và schema.
- Purge các URL sản phẩm bị ảnh hưởng.
- Kiểm tra HTML ban đầu và bản render sau JavaScript.
- Đo độ trễ từ cập nhật giá đến khi mọi lớp đồng bộ.

Không giải quyết bằng cách sửa tay JSON-LD cho một URL vì các trang khác vẫn có thể gặp cùng lỗi.

## 27. Ví dụ thực hành: thay đổi author và cập nhật bài viết

Một bài viết được chuyển từ tác giả cộng tác viên sang đồng tác giả là chuyên gia nội bộ. CMS chỉ thay tên hiển thị trong body, còn trường author reference vẫn trỏ đến hồ sơ cũ.

Kết quả:

- Giao diện hiển thị hai tác giả.
- Article schema chỉ có một tác giả cũ.
- Author profile và URL không đồng bộ.
- dateModified không được cập nhật dù nội dung và quyền biên tập đã thay đổi đáng kể.

Cách xử lý:

1. Xác định quy tắc author: một tác giả, nhiều tác giả hay người chịu trách nhiệm chính.
2. Cập nhật author references trong CMS.
3. Sinh author array hoặc cấu trúc Person/Organization theo đúng nội dung hiển thị và hướng dẫn.
4. Cập nhật dateModified theo workflow biên tập.
5. Render lại HTML và JSON-LD từ cùng record.
6. Kiểm tra URL hồ sơ, tên hiển thị và ngày.

Không chỉ thay chuỗi tên trong JSON-LD. Cần sửa nguồn dữ liệu chuẩn để các template và trang hồ sơ cùng nhất quán.

## 28. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| CMS là nguồn chuẩn cho mọi trường | Giá, tồn kho hoặc review có thể sai nguồn. | Xác định owner theo từng field. |
| Nhập JSON-LD thủ công từng trang | Khó cập nhật và dễ sai lệch. | Sinh markup từ content model và template. |
| Dùng chuỗi giá định dạng để tạo Offer | Giá và currency khó xác thực. | Lưu số và mã tiền tệ riêng. |
| HTML và schema lấy dữ liệu ở thời điểm khác nhau | Giá, availability hoặc author bị lệch. | Dùng cùng canonical view/snapshot. |
| Dùng fallback tùy tiện khi API lỗi | Dữ liệu giả hoặc cũ vẫn được phát hành. | Quy định fallback theo field và freshness. |
| Plugin và theme cùng tạo schema | Có thực thể trùng hoặc mâu thuẫn. | Chỉ định một chủ sở hữu cho mỗi loại schema. |
| Tạo @id ngẫu nhiên mỗi lần render | Thực thể không ổn định. | Dùng ID dựa trên URL hoặc entity ID ổn định. |
| Cache không được purge khi dữ liệu đổi | Markup cũ tiếp tục xuất hiện. | Event invalidation và giám sát độ trễ. |
| Dùng một schema cho mọi locale | Tên, giá và ngôn ngữ sai thị trường. | Sinh theo locale và market hiện tại. |
| Đưa review nội bộ hoặc giả vào AggregateRating | Dữ liệu không phản ánh đánh giá hiển thị. | Chỉ lấy review hợp lệ từ nguồn chuẩn. |
| Không kiểm tra dữ liệu sau publish | Lỗi chỉ được phát hiện sau khi crawl. | Validation trước publish và monitoring sau deploy. |
| Chỉ chạy Rich Results Test | Không phát hiện hết mismatch nghiệp vụ. | Kết hợp schema validation, kiểm tra giao diện và nguồn dữ liệu. |

## 29. Mẫu tài liệu mapping và quản lý nguồn dữ liệu

| Trường | Nội dung cần ghi |
|---|---|
| Page type | Article, Product, LocalBusiness hoặc loại khác. |
| CMS field/API | Tên trường hoặc endpoint nguồn. |
| Source owner | Hệ thống sở hữu dữ liệu. |
| Schema type/property | Kiểu và thuộc tính Schema.org. |
| Data type | String, number, boolean, date, URL, enum hoặc reference. |
| Required rule | Bắt buộc theo template hoặc rich result nào. |
| Transform | Chuẩn hóa, định dạng, mapping enum hoặc kết hợp field. |
| Fallback | Bỏ field, dùng snapshot hợp lệ hay chặn publish. |
| Freshness/TTL | Độ mới và thời hạn cache. |
| Locale/market | Phạm vi ngôn ngữ và thị trường. |
| Visibility | Vị trí nội dung xuất hiện trên trang. |
| Validation | Quy tắc và test cần chạy. |
| Owner | Người chịu trách nhiệm. |
| Version | Phiên bản mapping và ngày thay đổi. |

Mẫu này nên được lưu cùng tài liệu kỹ thuật của CMS hoặc hệ thống quản lý nội dung. Mỗi page type có mapping riêng và có lịch sử thay đổi.

## 30. Danh sách kiểm tra trước khi phát hành

- [ ] Đã xác định source of truth cho từng trường.
- [ ] Mỗi trường có owner, kiểu dữ liệu và quy tắc fallback.
- [ ] Content model CMS phân biệt nội dung biên tập và dữ liệu nghiệp vụ.
- [ ] Biên tập viên không phải nhập JSON-LD thủ công.
- [ ] Có lớp mapping hoặc canonical content model dùng chung.
- [ ] Template được chọn theo page type thực tế.
- [ ] HTML và JSON-LD dùng cùng dữ liệu hoặc snapshot.
- [ ] @id ổn định và không trùng giữa các thực thể khác nhau.
- [ ] Giá, currency và availability khớp giao diện.
- [ ] Author, datePublished và dateModified lấy từ workflow đúng.
- [ ] Ảnh lấy từ DAM, có quyền sử dụng và truy cập được.
- [ ] Review aggregate chỉ dùng dữ liệu hợp lệ, hiển thị trên trang.
- [ ] Organization và LocalBusiness có thông tin đúng thực thể/chi nhánh.
- [ ] Breadcrumb dùng cùng taxonomy với giao diện.
- [ ] Locale, currency, canonical và hreflang nhất quán.
- [ ] Draft/unpublished content không được phát hành markup như trang công khai.
- [ ] JSON được serialize an toàn, không nối chuỗi thủ công.
- [ ] Cache được invalidation khi nguồn dữ liệu thay đổi.
- [ ] Có unit/integration tests và kiểm tra dữ liệu biên.
- [ ] Đã chạy Schema Markup Validator, Rich Results Test và URL Inspection phù hợp.
- [ ] Có dashboard, cảnh báo và quy trình rollback.

## 31. Kết luận

Quản lý structured data bền vững cần bắt đầu từ quyền sở hữu dữ liệu, không phải từ việc viết JSON-LD ở từng trang. Hãy chỉ định source of truth cho từng field, xây content model có kiểu rõ ràng, chuẩn hóa dữ liệu qua một lớp mapping, rồi sinh HTML và structured data từ cùng nguồn. Dùng template theo loại trang, giữ @id ổn định, xử lý giá, tồn kho, tác giả, media, review, địa điểm và locale theo đúng hệ thống sở hữu. Khi dữ liệu thay đổi, đồng bộ cache và markup theo sự kiện; trước khi publish, kiểm tra cả cú pháp lẫn tính đúng đắn nghiệp vụ và sự khớp với nội dung hiển thị. Kết hợp kiểm thử tự động, công cụ của Google và giám sát sau deploy để phát hiện sai lệch sớm. Một quy trình có chủ sở hữu và lịch sử thay đổi giúp dữ liệu có cấu trúc chính xác, nhất quán và có thể mở rộng theo quy mô website.
