## Truy nguyên sai lệch giá và tồn kho giữa biến thể trên trang, dữ liệu có cấu trúc và Merchant Center

Một sản phẩm thương mại điện tử có thể có nhiều biến thể theo màu sắc, kích thước, dung lượng, chất liệu hoặc cấu hình. Mỗi biến thể có thể có SKU, GTIN, ảnh, giá và tình trạng tồn kho riêng. Khi người dùng chọn một biến thể trên trang, thông tin hiển thị phải đại diện đúng biến thể đó. Dữ liệu có cấu trúc và nguồn dữ liệu gửi lên Google Merchant Center cũng phải mô tả cùng một mặt hàng, cùng mức giá và cùng khả năng mua.

Sai lệch thường không nằm ở một trường đơn lẻ. Feed có thể gửi giá của biến thể màu xanh nhưng URL lại mở biến thể màu đen; giao diện cập nhật giá bằng JavaScript nhưng HTML ban đầu và JSON-LD vẫn giữ giá cũ; kho đã hết nhưng cache hoặc microdata vẫn báo còn hàng; hoặc hệ thống nhóm biến thể bằng một ID trong khi Merchant Center nhận các mặt hàng như những sản phẩm độc lập. Những lỗi này có thể làm sản phẩm bị từ chối, hạn chế hiển thị hoặc khiến người mua mất niềm tin.

Bài học này trình bày cách xác định danh tính từng biến thể, phân biệt ID mặt hàng với ID nhóm, đối chiếu giá và tồn kho giữa PIM/ERP, trang sản phẩm, structured data và Merchant Center, đọc lỗi trong Merchant Center, tìm nguyên nhân theo thời điểm crawl, xử lý cache và cập nhật dữ liệu, rồi thiết lập kiểm tra tự động. Mục tiêu là truy ra nguồn phát sinh sai lệch và khôi phục một chuỗi dữ liệu nhất quán từ hệ thống nghiệp vụ đến trải nghiệm người mua.

## 1. Một biến thể là một mặt hàng cụ thể

Trang sản phẩm có thể trình bày một sản phẩm cha với nhiều lựa chọn. Ví dụ một áo khoác có màu xanh hoặc đen và các kích thước S, M, L. Mỗi tổ hợp màu-kích thước là một biến thể cụ thể:

| Product group | Variant | SKU ví dụ | Giá | Tồn kho |
|---|---|---|---:|---|
| Áo khoác A | Xanh, S | JKT-A-BLU-S | 890.000 VND | Còn |
| Áo khoác A | Xanh, M | JKT-A-BLU-M | 890.000 VND | Hết |
| Áo khoác A | Đen, S | JKT-A-BLK-S | 920.000 VND | Còn |
| Áo khoác A | Đen, M | JKT-A-BLK-M | 920.000 VND | Còn |

Nếu người dùng chọn màu xanh, size M, trang phải hiển thị giá và trạng thái của JKT-A-BLU-M. Không được lấy tồn kho của màu đen hoặc giá của size S để mô tả biến thể đang chọn.

### 1.1. Phân biệt sản phẩm cha và biến thể

- **Product group/parent product:** nhóm các biến thể có cùng bản chất sản phẩm và chia sẻ những thuộc tính chung.
- **Variant:** một lựa chọn cụ thể được xác định bởi các thuộc tính như màu, size hoặc chất liệu.
- **SKU:** mã hàng do doanh nghiệp quản lý, thường xác định một mặt hàng hoặc biến thể trong hệ thống.
- **GTIN:** mã định danh thương mại toàn cầu nếu mặt hàng có mã này.
- **Merchant Center item ID:** giá trị thuộc tính id dùng để nhận diện một mặt hàng trong nguồn dữ liệu Merchant Center.
- **Item group ID:** thuộc tính item_group_id dùng để nhóm các biến thể thuộc cùng một sản phẩm cha.

Một nhóm có thể có nhiều biến thể nhưng mỗi biến thể phải có ID riêng. Không dùng chung một item ID cho tất cả màu và size khác nhau.

### 1.2. Thuộc tính chung và thuộc tính riêng

Thuộc tính chung có thể gồm thương hiệu, dòng sản phẩm, mô tả tổng quan và một số đặc điểm không đổi giữa các biến thể. Thuộc tính riêng có thể gồm màu, size, GTIN, SKU, ảnh biến thể, giá và availability.

Không mặc định mọi trường đều chung. Một sản phẩm có thể có giá khác nhau theo dung lượng, chất liệu hoặc cấu hình; tồn kho có thể khác nhau theo từng size; ảnh có thể khác theo màu. Hãy xác định cấp dữ liệu của từng thuộc tính trong product model.

## 2. Sơ đồ chuỗi dữ liệu cần đối chiếu

Một luồng dữ liệu điển hình:

    PIM / ERP / Inventory / Pricing
                 |
                 v
          Product variant model
                 |
          +------+------+
          |             |
          v             v
     Product page    Feed / Merchant API
          |             |
          v             v
      HTML / JSON-LD  Merchant Center
          |             |
          +------+------+
                 |
                 v
         Google crawl / review

Trong thực tế có thể có thêm cache, CDN, nền tảng thương mại điện tử, plugin, hệ thống quản lý feed hoặc lớp đồng bộ trung gian. Mỗi lớp có thể giữ một bản dữ liệu khác thời điểm.

### 2.1. Bốn nơi phải nhất quán

Với một biến thể cụ thể, cần đối chiếu tối thiểu:

1. **Nguồn nghiệp vụ:** SKU, giá, currency, tồn kho và thời điểm cập nhật trong PIM/ERP/pricing/inventory.
2. **Landing page:** biến thể được chọn, giá hiển thị, trạng thái hàng, ảnh và khả năng đặt mua.
3. **Structured data:** Product/Offer hoặc ProductGroup/Product phản ánh đúng biến thể, giá và availability.
4. **Merchant Center:** item ID, item_group_id, variant attributes, link, price và availability.

Checkout là điểm xác minh bổ sung rất quan trọng: một nút mua đang hoạt động phải dẫn đến giao dịch có thể hoàn tất theo điều kiện đã công bố. Nếu trang báo còn hàng nhưng checkout từ chối do hết kho, chuỗi dữ liệu vẫn sai.

## 3. Xác định nguồn dữ liệu chuẩn cho từng trường

Không nên sửa trực tiếp feed hoặc JSON-LD trước khi xác định hệ thống nào sở hữu giá trị.

| Trường | Nguồn chuẩn thường gặp | Câu hỏi cần xác nhận |
|---|---|---|
| Product ID | PIM hoặc product master | ID có ổn định qua lần đổi tên và đổi giá không? |
| SKU/variant ID | PIM/ERP | Mỗi biến thể có mã riêng và không tái sử dụng không? |
| GTIN | Nhà sản xuất hoặc product master | GTIN có thuộc đúng biến thể không? |
| Item group ID | Quy tắc catalog/PIM | Các biến thể cùng nhóm có dùng chung một parent ID không? |
| Color/size/material | PIM | Giá trị có khớp lựa chọn hiển thị không? |
| Price/currency | Pricing service hoặc ERP | Giá nào đang có hiệu lực tại thị trường mục tiêu? |
| Sale price | Pricing/promotion service | Khuyến mại bắt đầu và kết thúc lúc nào? |
| Availability | Inventory/OMS | Biến thể có thể đặt hàng thật không? |
| Availability date | Inventory/supply chain | Ngày giao dự kiến có được xác nhận không? |
| Image | DAM/PIM | Ảnh có đại diện đúng màu hoặc biến thể không? |
| Landing URL | CMS/ecommerce platform | URL có mở đúng biến thể đã gửi không? |

Nếu CMS lưu bản sao của giá hoặc tồn kho, phải quy định cách đồng bộ và thời hạn dữ liệu. Không dùng “giá mới nhất theo timestamp” như một quy tắc chung nếu chưa xác định độ tin cậy và thứ tự ưu tiên của các hệ thống.

## 4. Phân biệt item ID và item_group_id trong Merchant Center

Hai thuộc tính này giải quyết hai vấn đề khác nhau:

| Thuộc tính | Vai trò | Quy tắc |
|---|---|---|
| id | Nhận diện một mặt hàng trong nguồn dữ liệu | Duy nhất cho từng biến thể; giữ ổn định khi cập nhật mặt hàng. |
| item_group_id | Nhóm các biến thể của cùng một sản phẩm cha | Dùng chung cho các biến thể thuộc cùng nhóm. |

Ví dụ:

| id | item_group_id | color | size |
|---|---|---|---|
| JKT-A-BLU-S | JKT-A | Blue | S |
| JKT-A-BLU-M | JKT-A | Blue | M |
| JKT-A-BLK-S | JKT-A | Black | S |
| JKT-A-BLK-M | JKT-A | Black | M |

Không gửi parent SKU như một mặt hàng bán riêng nếu nó chỉ là mã nhóm. Không dùng cùng một id cho nhiều biến thể. Không dùng item_group_id thay cho id.

### 4.1. Vì sao ID phải ổn định?

Merchant Center dùng ID để nhận diện mặt hàng qua các lần cập nhật. Nếu ID thay đổi mỗi lần giá, tiêu đề hoặc tồn kho đổi, hệ thống có thể coi đó là mặt hàng mới, làm đứt lịch sử và tạo dữ liệu trùng.

Không đưa giá, ngày khuyến mại hoặc trạng thái hàng vào ID. Nếu SKU của doanh nghiệp có thể thay đổi, hãy dùng một ID catalog bất biến cho item và lưu ánh xạ với SKU hiện hành.

### 4.2. Nhóm biến thể phải thực sự cùng một sản phẩm

Chỉ dùng chung item_group_id khi các mặt hàng là biến thể của cùng một sản phẩm, chẳng hạn cùng mẫu áo khác màu/size. Không nhóm hai model khác thế hệ hoặc hai sản phẩm chỉ cùng danh mục vào một item group.

## 5. Thuộc tính biến thể trong nguồn dữ liệu Merchant Center

Các thuộc tính thường dùng để mô tả biến thể gồm:

- id: ID riêng của từng mặt hàng.
- item_group_id: ID nhóm cha.
- title: tên mặt hàng, có thể nêu màu hoặc size.
- color: màu của biến thể.
- size: kích thước.
- material: chất liệu nếu có.
- pattern: kiểu họa tiết nếu có.
- age_group và gender: khi thuộc nhóm sản phẩm có liên quan.
- gtin, mpn, brand: định danh và thương hiệu phù hợp.
- price, sale_price, sale_price_effective_date: giá và thời gian khuyến mại.
- availability, availability_date: trạng thái và ngày có hàng khi áp dụng.
- link: URL landing page của mặt hàng/biến thể.
- image_link: ảnh đại diện đúng biến thể.

Không phải mọi sản phẩm đều cần tất cả thuộc tính. Hãy áp dụng đặc tính bắt buộc và khuyến nghị theo ngành hàng và đặc tả Merchant Center hiện hành.

### 5.1. Giá trị biến thể phải cụ thể

Nếu trang hiển thị “Xanh navy”, đừng gửi một giá trị màu chung “Xanh” nếu điều đó làm mất khả năng nhận diện biến thể. Nếu nền tảng có tên màu thương mại, hãy chuẩn hóa để dữ liệu feed và landing page cùng mô tả một màu. Giá trị không nhất thiết phải giống từng ký tự trong mọi trường, nhưng phải chỉ cùng một mặt hàng và không gây nhầm lẫn.

### 5.2. Ảnh phải đúng biến thể

Nếu feed gửi biến thể màu đen, ảnh chính nên cho thấy màu đen. Không dùng ảnh mặc định màu trắng cho tất cả biến thể nếu người dùng có thể hiểu nhầm. URL ảnh phải tải được và đại diện đúng item được quảng bá.

## 6. Đối chiếu biến thể với URL landing page

Merchant Center cần dẫn người dùng đến trang cụ thể của mặt hàng được gửi. Nếu một product group có nhiều màu và size, link của từng item nên mở đúng biến thể hoặc chọn sẵn biến thể tương ứng.

Ví dụ:

    https://shop.example.com/jacket-a?color=blue&size=m

Khi mở URL này:

- Màu xanh phải được chọn.
- Size M phải được chọn.
- Ảnh phải là màu xanh.
- Giá phải là giá của biến thể xanh/M.
- Availability phải là tồn kho của biến thể xanh/M.
- Nút mua phải áp dụng đúng SKU xanh/M.

Nếu URL chỉ mở trang chung và mặc định chọn màu đen/size S, trong khi feed mô tả màu xanh/size M, Google và người mua có thể thấy mặt hàng khác với item đã gửi.

### 6.1. URL phải chọn sẵn biến thể khi tải trực tiếp

Kiểm tra URL bằng cửa sổ riêng tư hoặc phiên không có trạng thái lựa chọn trước đó. Không dựa vào cookie, local storage hoặc lần truy cập trước để xác định biến thể. Một crawler mới phải có thể mở URL và nhìn thấy lựa chọn tương ứng.

### 6.2. Không phụ thuộc thao tác người dùng để hiển thị dữ liệu cần thiết

Các thông tin giá, availability và biến thể phải có thể được nhận diện khi trang tải. Merchant Center lưu ý dữ liệu sản phẩm không nên thay đổi sau lần tải ban đầu theo cách khiến crawler chụp được giá trị khác với dữ liệu đã gửi. Nếu trang chỉ hiển thị đúng giá sau một tương tác, một lựa chọn thủ công hoặc một lần gọi API muộn, cần sửa luồng render.

### 6.3. Website một trang và website nhiều trang

Google hướng dẫn hai mô hình Product variant structured data:

- **Một trang cho tất cả biến thể:** người dùng chọn màu/size trên cùng URL hoặc qua query parameters. Trang có thể mô tả ProductGroup và các Product variant; cần có URL có thể chọn trước từng biến thể.
- **Nhiều trang cho biến thể:** mỗi biến thể hoặc nhóm biến thể có URL riêng. Mỗi trang cần markup đầy đủ, tự chứa cho những thực thể được định nghĩa trên trang đó; ProductGroup có thể được mô tả đầy đủ trên từng trang theo hướng dẫn.

Không sao chép một ví dụ JSON-LD của website một trang sang website nhiều trang mà bỏ mất URL hoặc quan hệ biến thể cần thiết.

## 7. Structured data: ProductGroup và Product

Với biến thể, Google khuyến nghị dùng Schema.org ProductGroup cùng các thuộc tính hasVariant, variesBy và productGroupID, bên cạnh dữ liệu Product.

| Thành phần | Ý nghĩa |
|---|---|
| ProductGroup | Nhóm các biến thể của cùng một sản phẩm. |
| productGroupID | ID của nhóm, thường tương ứng parent SKU. |
| variesBy | Thuộc tính phân biệt biến thể như color hoặc size. |
| hasVariant | Các Product cụ thể thuộc nhóm. |
| Product | Một biến thể có định danh riêng. |
| sku/gtin | Định danh của biến thể. |
| Offer | Giá, currency, URL và availability của biến thể. |

Google hiện liệt kê các thuộc tính biến thể được hỗ trợ trong variesBy gồm color, size, suggestedAge, suggestedGender, material và pattern. Chỉ khai báo thuộc tính mà sản phẩm thực sự dùng để phân biệt biến thể.

### 7.1. Ví dụ JSON-LD cho một product group

Ví dụ minh họa một trang có các biến thể màu và size:

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "ProductGroup",
      "@id": "https://shop.example.com/jacket-a#group",
      "name": "Áo khoác A",
      "productGroupID": "JKT-A",
      "brand": {
        "@type": "Brand",
        "name": "Example Wear"
      },
      "variesBy": [
        "https://schema.org/color",
        "https://schema.org/size"
      ],
      "hasVariant": [
        {
          "@type": "Product",
          "@id": "https://shop.example.com/jacket-a?color=blue&size=s#product",
          "name": "Áo khoác A - xanh - S",
          "sku": "JKT-A-BLU-S",
          "color": "Blue",
          "size": "S",
          "image": "https://cdn.example.com/jacket-a-blue.webp",
          "offers": {
            "@type": "Offer",
            "url": "https://shop.example.com/jacket-a?color=blue&size=s",
            "price": "890000",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock"
          }
        },
        {
          "@type": "Product",
          "@id": "https://shop.example.com/jacket-a?color=blue&size=m#product",
          "name": "Áo khoác A - xanh - M",
          "sku": "JKT-A-BLU-M",
          "color": "Blue",
          "size": "M",
          "image": "https://cdn.example.com/jacket-a-blue.webp",
          "offers": {
            "@type": "Offer",
            "url": "https://shop.example.com/jacket-a?color=blue&size=m",
            "price": "890000",
            "priceCurrency": "VND",
            "availability": "https://schema.org/OutOfStock"
          }
        },
        {
          "@type": "Product",
          "@id": "https://shop.example.com/jacket-a?color=black&size=s#product",
          "name": "Áo khoác A - đen - S",
          "sku": "JKT-A-BLK-S",
          "color": "Black",
          "size": "S",
          "image": "https://cdn.example.com/jacket-a-black.webp",
          "offers": {
            "@type": "Offer",
            "url": "https://shop.example.com/jacket-a?color=black&size=s",
            "price": "920000",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock"
          }
        }
      ]
    }
    </script>

Đây là ví dụ rút gọn, không phải mẫu áp dụng nguyên trạng cho mọi website. Giá, trạng thái, URL, SKU và ảnh phải lấy từ dữ liệu thực. Các thuộc tính bắt buộc của Product cho merchant listing hoặc product snippet vẫn cần được đáp ứng theo loại tính năng mà website hướng đến.

### 7.2. Định danh nhóm và biến thể phải khớp

productGroupID là ID nhóm cha. Mỗi Product variant cần ID riêng, ví dụ sku hoặc gtin. Nếu dùng inProductGroupWithID ở từng Product thay cho productGroupID trên ProductGroup, các giá trị phải nhất quán.

Không dùng SKU của một biến thể làm productGroupID nếu các biến thể có SKU khác nhau. Không để JSON-LD nhóm màu xanh/M vào parent ID khác với item_group_id của feed nếu chúng đại diện cùng nhóm.

### 7.3. Canonical và mô hình URL

Với website một trang cho nhiều biến thể, Google hướng dẫn có một canonical URL riêng cho ProductGroup, thường là URL cơ sở không chọn sẵn biến thể. Với website nhiều trang, không có một canonical URL duy nhất đại diện ProductGroup nếu các trang biến thể có tầm quan trọng ngang nhau; mỗi trang cần markup đầy đủ theo hướng dẫn của Google.

Không áp dụng canonical về trang cơ sở một cách máy móc nếu kiến trúc thực tế là nhiều trang biến thể độc lập. Hãy xác định mô hình trang trước khi thiết kế canonical và markup.

## 8. Feed Merchant Center và structured data có vai trò khác nhau

Feed/API là nguồn dữ liệu thương mại mà doanh nghiệp gửi đến Merchant Center. Structured data nằm trên landing page và giúp Google hiểu nội dung trang. Hai nguồn phải mô tả cùng mặt hàng, nhưng không phải hai bản sao tùy ý có thể sửa riêng.

| Thành phần | Nơi quản lý | Mục đích |
|---|---|---|
| Product data source | Feed, API hoặc nền tảng kết nối | Cung cấp ID, tiêu đề, giá, tồn kho, URL và thuộc tính thương mại. |
| Landing page HTML | Website | Cho người dùng xem đúng sản phẩm, giá và trạng thái. |
| Product structured data | JSON-LD, Microdata hoặc RDFa trên trang | Mô tả thực thể và Offer bằng dữ liệu có cấu trúc. |
| Checkout | Nền tảng giao dịch | Xác nhận sản phẩm có thể đặt với giá và điều kiện thực tế. |

Nếu feed và HTML khớp nhưng JSON-LD sai, Google vẫn có thể phát hiện mismatch qua structured data. Nếu JSON-LD đúng nhưng feed cũ, Merchant Center vẫn có thể báo lỗi. Cần so sánh cả ba nguồn và checkout.

## 9. Đối chiếu giá ở cấp biến thể

Giá cần được so sánh theo đúng item, thị trường, currency và thời điểm.

### 9.1. Bảng đối chiếu giá

Với mỗi biến thể, ghi:

- Item ID và SKU.
- Giá thường.
- Giá khuyến mại nếu có.
- Currency.
- Thời gian khuyến mại.
- Giá hiển thị trên landing page.
- Giá trong JSON-LD.
- Giá trong Merchant Center.
- Thời điểm cập nhật từng nguồn.

Ví dụ:

| Biến thể | Giá nguồn chuẩn | Giá trang | Giá JSON-LD | Giá feed |
|---|---:|---:|---:|---:|
| Xanh/S | 890.000 | 890.000 | 890.000 | 890.000 |
| Xanh/M | 890.000 | 890.000 | 890.000 | 920.000 |
| Đen/S | 920.000 | 920.000 | 890.000 | 920.000 |

Trong ví dụ, Xanh/M lệch ở feed; Đen/S lệch trong structured data. Không sửa toàn bộ nhóm bằng một giá chung. Sửa đúng record của từng biến thể.

### 9.2. Giá thường và giá khuyến mại

Merchant Center có các thuộc tính:

- price: giá thường.
- sale_price: giá khuyến mại.
- sale_price_effective_date: khoảng thời gian áp dụng giá khuyến mại.

Khi chương trình khuyến mại có hiệu lực, giá đang áp dụng phải hiển thị rõ trên landing page và dữ liệu gửi đi phải phản ánh đúng giá hiện hành theo đặc tả. Thời gian bắt đầu/kết thúc và múi giờ của khuyến mại phải chính xác. Một feed có thể còn sale_price sau khi chương trình kết thúc hoặc kích hoạt sớm do sai timezone.

Ví dụ:

| Trường | Giá trị minh họa |
|---|---|
| price | 920000 VND |
| sale_price | 890000 VND |
| sale_price_effective_date | 2026-12-20T00:00+0700/2026-12-25T23:59+0700 |

Nếu thời điểm hiện tại nằm ngoài khoảng sale, landing page và feed không được thể hiện 890.000 VND như giá đang áp dụng.

### 9.3. Giá theo biến thể

Nếu sản phẩm có nhiều giá, đừng gửi một mức giá thấp nhất cho tất cả biến thể. Mỗi item feed phải tương ứng với đúng giá của biến thể được link. Nếu trang hiển thị một khoảng giá, URL được gửi phải chọn trước biến thể có giá tương ứng hoặc dữ liệu cần chỉ rõ giá nào thuộc variant nào theo hướng dẫn Merchant Center.

### 9.4. Currency và thị trường

Đối chiếu:

- Mã tiền tệ ISO 4217.
- Thị trường mục tiêu của nguồn dữ liệu.
- Giá nổi bật trên trang.
- Currency trong structured data.
- Currency trong feed.
- Quy tắc chuyển đổi tiền tệ nếu có.

Không gửi giá VND trong feed nhắm thị trường khác nếu landing page hiển thị currency khác. Nếu trang hỗ trợ nhiều currency, cần xác định giá/currency mà người dùng và crawler tại thị trường mục tiêu nhìn thấy.

### 9.5. Giá theo số lượng tối thiểu hoặc bán theo lô

Nếu chỉ bán theo gói hoặc số lượng tối thiểu, giá gửi đi phải tuân theo quy tắc Merchant Center cho số lượng bán tối thiểu. Không gửi giá một đơn vị khi người mua bắt buộc phải mua cả gói có tổng giá cao hơn.

### 9.6. Giá thành viên hoặc giá đăng nhập

Nếu giá chỉ hiển thị sau đăng nhập, mã thành viên hoặc điều kiện cá nhân hóa, cần kiểm tra chính sách và yêu cầu landing page của chương trình tương ứng. Không để crawler nhận một giá công khai trong khi người mua phổ thông thấy giá khác. Giá thành viên cần được mô tả đúng điều kiện và không được dùng làm giá chung nếu người mua không đủ điều kiện.

## 10. Đối chiếu availability ở cấp biến thể

Availability phải phản ánh khả năng mua thực tế của item:

| Trạng thái nghiệp vụ | Feed availability thường dùng | Điều cần thể hiện trên trang |
|---|---|---|
| Có thể mua và giao | in_stock | Trạng thái còn hàng và nút mua hoạt động. |
| Không thể mua do hết kho | out_of_stock | Thông báo hết hàng hoặc nút mua bị vô hiệu hóa. |
| Có thể đặt trước | preorder | Ngày dự kiến phát hành/giao và điều kiện đặt trước. |
| Có thể đặt sau khi nhập kho | backorder | Ngày hoặc khoảng thời gian giao dự kiến. |

Không dùng out_of_stock để tạm dừng hiển thị sản phẩm trong Merchant Center. Google có thuộc tính pause để tạm dừng sản phẩm trong một khoảng thời gian giới hạn, hoặc excluded_destination khi cần loại khỏi một đích đến lâu hơn; hãy kiểm tra giới hạn và hướng dẫn hiện hành trước khi dùng.

### 10.1. Nút mua là một phần của bằng chứng

Nếu feed báo in_stock, landing page phải có cách đặt mua hoạt động. Nếu người dùng không thể mua vì hết hàng, giới hạn giao hàng hoặc biến thể không tồn tại, trạng thái feed không được là in_stock cho item đó.

### 10.2. Tồn kho theo địa điểm

Nếu sản phẩm chỉ có tại một số cửa hàng hoặc chỉ giao ở một số khu vực, phải công bố điều kiện đó rõ ràng. Tránh thay availability âm thầm theo IP, cookie hoặc vị trí mà crawler không thể xác định ổn định. Nếu dùng tính năng local inventory hoặc regional availability, cấu hình theo đúng đặc tả thay vì tạo một trạng thái chung gây mâu thuẫn.

### 10.3. Availability date

Với preorder/backorder, nếu có ngày dự kiến, dữ liệu và landing page cần thống nhất. Không dùng ngày ước lượng thiếu căn cứ hoặc để ngày cũ tồn tại sau khi lịch giao thay đổi.

## 11. Landing page phải hiển thị đúng item đã gửi

Merchant Center kiểm tra landing page để xác minh thông tin trong nguồn dữ liệu. Các yếu tố quan trọng gồm:

- Sản phẩm hoặc biến thể chính xác.
- Title và description phù hợp.
- Ảnh đúng biến thể.
- Giá và currency rõ ràng.
- Availability có thể nhìn thấy.
- Nút mua hoặc cách đặt hàng hoạt động nếu item có thể mua.
- Điều kiện giao hàng, pickup hoặc preorder được nêu rõ.

Trang có nhiều biến thể phải cho người dùng và crawler nhận diện được item được quảng bá. Nếu feed link đến áo xanh size M nhưng trang mở áo đen size S, dữ liệu không khớp dù product group là cùng một áo.

### 11.1. Trạng thái phải rõ khi tải trang

Google nêu landing page cần hiển thị nhất quán thông tin sản phẩm trong quá trình tải. Tránh đổi giá, availability hoặc selected variant sau khi trang đã tải xong theo cách khiến crawler nhận thông tin khác với thông tin đã gửi. Cần đảm bảo dữ liệu trong HTML trả về đã chứa giá và trạng thái phù hợp khi có thể.

### 11.2. Không phụ thuộc IP hoặc cookie để đổi item

Không hiển thị màu, giá hoặc tồn kho khác nhau cho crawler và người dùng dựa trên user-agent, cookie hoặc vị trí mà không có quy tắc được hỗ trợ. Nếu có khác biệt thị trường, hãy dùng cấu hình thị trường rõ ràng và đảm bảo landing page, feed và currency cùng nhất quán.

### 11.3. Không bắt người dùng nhập mã bưu chính trước khi thấy availability

Google yêu cầu người dùng có thể thấy thông tin availability của sản phẩm ngay trên landing page, thay vì phải nhập postal code trước mới biết sản phẩm còn hàng hay không. Nếu có hạn chế giao hàng, hiển thị rõ phạm vi áp dụng.

## 12. Đối chiếu HTML ban đầu, JavaScript và structured data

Một lỗi phổ biến là ba lớp cho ba giá trị khác nhau:

| Lớp | Ví dụ sai lệch |
|---|---|
| HTML ban đầu | Giá 920.000 VND, còn hàng. |
| JavaScript sau khi tải | Giá 890.000 VND, hết hàng. |
| JSON-LD | Giá 890.000 VND, còn hàng. |
| Merchant Center feed | Giá 920.000 VND, còn hàng. |

Khi đó không thể chỉ nhìn trang sau khi JavaScript chạy rồi kết luận feed đúng. Cần lưu:

- HTML response ban đầu.
- DOM sau khi JavaScript hoàn tất.
- JSON-LD hoặc Microdata mà crawler có thể phát hiện.
- Network response của API giá/tồn kho.
- Feed đã gửi.
- Thời điểm Merchant Center crawl hoặc báo lỗi.

### 12.1. Structured data nên có trong initial HTML

Google khuyến nghị đưa Product structured data vào HTML ban đầu để hỗ trợ các loại shopping results và giảm phụ thuộc vào render JavaScript. Với giá và availability thay đổi nhanh, markup chỉ được thêm sau khi người dùng tương tác có thể làm crawl kém tin cậy hơn.

### 12.2. Loại bỏ markup cũ hoặc mâu thuẫn

Kiểm tra:

- Plugin SEO có tạo Product schema không?
- Theme có Microdata cũ không?
- JavaScript có chèn thêm JSON-LD khác không?
- Có nhiều Offer với giá hoặc availability khác nhau không?
- Có một schema cho parent product và schema khác cho selected variant không?

Giữ một nguồn sinh dữ liệu có thẩm quyền. Nếu nhiều block được dùng, chúng phải mô tả cùng thực thể và không mâu thuẫn.

## 13. Các nguyên nhân sai lệch thường gặp

| Nguyên nhân | Biểu hiện |
|---|---|
| ID biến thể dùng sai | Giá hoặc tồn kho của SKU khác được gắn vào item. |
| item_group_id không đúng | Các mặt hàng không cùng sản phẩm bị nhóm chung hoặc một nhóm bị tách rời. |
| URL không preselect variant | Feed nói xanh/M nhưng trang mở đen/S. |
| Giá parent thay cho giá variant | Tất cả biến thể nhận cùng giá dù giá khác nhau. |
| Availability cấp product thay cho variant | Một biến thể hết hàng nhưng các biến thể khác bị báo hết hoặc ngược lại. |
| Feed cập nhật chậm | Website đã đổi giá/tồn kho nhưng Merchant Center vẫn giữ giá trị cũ. |
| Cache HTML/CDN cũ | Crawler thấy giá hoặc trạng thái cũ. |
| JavaScript cập nhật sau khi tải | HTML ban đầu khác DOM cuối cùng. |
| Structured data cũ | JSON-LD/Microdata không được cập nhật cùng giao diện. |
| Sale date/timezone sai | Giá khuyến mại xuất hiện sai thời điểm. |
| Currency/market không khớp | Feed và trang dùng đơn vị tiền tệ hoặc thị trường khác nhau. |
| IP/cookie personalization | Crawler và người dùng thấy item hoặc availability khác nhau. |
| Giá tối thiểu/bán theo lô | Feed gửi giá đơn vị nhưng trang yêu cầu mua cả gói. |
| Checkout không đồng bộ | Trang báo còn hàng nhưng giao dịch thất bại do hết kho. |

## 14. Quy trình truy nguyên sai lệch theo một item cụ thể

Không bắt đầu bằng cách sửa hàng loạt. Chọn một item bị báo lỗi, xác định đúng biến thể và lần theo các lớp theo thứ tự.

**Bước 1 — Ghi nhận item ID.** Lấy ID Merchant Center, item_group_id, SKU, GTIN và URL bị ảnh hưởng.

**Bước 2 — Ghi thời điểm lỗi.** Lưu trạng thái hiện tại, thời điểm Google lấy mẫu/crawl nếu có và nội dung cảnh báo.

**Bước 3 — Đọc nguồn chuẩn.** Tra PIM/ERP/pricing/inventory theo SKU và variant ID; ghi giá, currency, availability, thời điểm hiệu lực và timestamp cập nhật.

**Bước 4 — Mở đúng landing URL.** Dùng phiên mới, không có cookie lựa chọn trước. Xác minh URL mở đúng màu/size, giá, ảnh và trạng thái.

**Bước 5 — Kiểm tra checkout.** Thử luồng đặt hàng an toàn theo môi trường kiểm thử hoặc kiểm tra trạng thái giỏ mà không tạo đơn thật. Xác nhận item và giá không đổi ngoài dự kiến.

**Bước 6 — Lấy HTML ban đầu.** Kiểm tra response HTML và nội dung có sẵn trước khi JavaScript chạy.

**Bước 7 — Kiểm tra DOM sau render.** Xem JavaScript có đổi selected variant, giá hoặc availability không.

**Bước 8 — Kiểm tra structured data.** Đọc JSON-LD/Microdata và đối chiếu Product, Offer, SKU/GTIN, color, size, price, currency, availability và URL.

**Bước 9 — Kiểm tra feed/API.** Tìm đúng item ID trong nguồn dữ liệu đã gửi và xác nhận các thuộc tính variant.

**Bước 10 — Kiểm tra Merchant Center.** Xem Products/Needs attention, item status, vấn đề cụ thể và thời điểm sampled at.

**Bước 11 — Tìm lớp đầu tiên sai.** So sánh dữ liệu theo timestamp để xác định mismatch bắt đầu từ nguồn, mapping, cache, HTML, schema hay feed.

**Bước 12 — Sửa tại nguồn sở hữu.** Sửa product record, mapping hoặc lịch đồng bộ; không vá riêng một lớp nếu lỗi xuất phát từ nguồn chung.

**Bước 13 — Đồng bộ và xác minh lại.** Cập nhật feed/API, purge cache nếu cần, kiểm tra URL và markup, sau đó theo dõi Merchant Center crawl/review.

## 15. Bảng trace mẫu cho một biến thể

Ghi cùng một snapshot thời gian để tránh so sánh giá trị ở các thời điểm khác nhau.

| Trường | PIM/ERP | Landing page | Structured data | Merchant Center |
|---|---|---|---|---|
| Item ID/SKU | JKT-A-BLU-M | JKT-A-BLU-M | sku = JKT-A-BLU-M | id = JKT-A-BLU-M |
| Parent group | JKT-A | JKT-A | productGroupID = JKT-A | item_group_id = JKT-A |
| Color | Blue | Blue | color = Blue | color = Blue |
| Size | M | M | size = M | size = M |
| Price | 890.000 | 890.000 | 890000 | 890000 VND |
| Availability | Out of stock | Hết hàng | OutOfStock | out_of_stock |
| URL | Variant URL | Đã chọn xanh/M | Offer URL xanh/M | link xanh/M |
| Updated at | 10:02 | 10:04 | 10:04 | feed 10:05 |

Nếu một cột khác, hãy ghi rõ khác biệt và timestamp. Không dùng bảng chỉ để đánh dấu “khớp/không khớp”; giá trị thực giúp truy ra mapping sai.

## 16. Chẩn đoán lỗi sai lệch giá

Merchant Center có thể báo lỗi như Mismatched product price hoặc vấn đề về độ khớp giữa price trong nguồn dữ liệu và landing page.

### 16.1. Kiểm tra đúng biến thể trước

- ID feed có trỏ đến đúng SKU không?
- URL có preselect đúng variant không?
- Giá có phải giá của variant đó không?
- Ảnh, color và size có khớp item không?
- Trang có hiển thị một khoảng giá thay vì giá của variant không?

### 16.2. Kiểm tra sale price

- sale_price có còn hiệu lực không?
- sale_price_effective_date có đúng timezone không?
- Trang có hiển thị sale price tại thời điểm crawler lấy mẫu không?
- JSON-LD có cập nhật giá khuyến mại không?
- Có giá thành viên hoặc giá coupon bị hiển thị khác với giá feed không?

### 16.3. Kiểm tra JavaScript và HTML

Google Merchant Center mô tả việc crawl landing page và so sánh giá trong HTML trả về với giá trong product data. Nếu giá chỉ được thay đổi bằng JavaScript sau khi trang tải, có thể xảy ra mismatch. Kiểm tra response HTML ban đầu và đảm bảo giá phù hợp có mặt ngay khi server trả trang.

### 16.4. Kiểm tra số lượng tối thiểu

Nếu sản phẩm bán theo lốc, bộ hoặc số lượng tối thiểu, xác minh giá feed là tổng giá người mua bắt buộc phải trả theo quy định Merchant Center, không phải giá cho một đơn vị không thể mua riêng.

### 16.5. Kiểm tra currency và thị trường

So sánh currency trong feed với currency nổi bật trên landing page của thị trường mục tiêu. Nếu website tự chuyển đổi tiền tệ theo IP, hãy kiểm tra liệu crawler có thấy cùng giá/currency mà feed khai báo không.

## 17. Chẩn đoán lỗi sai lệch availability

Merchant Center có thể báo Mismatched product availability hoặc Inaccurate availability status due to inconsistency between feed and landing page.

### 17.1. Kiểm tra trạng thái variant

- Variant có thực sự còn kho không?
- Tồn kho có đang bị giữ cho đơn hàng chưa thanh toán không?
- Có tồn kho tại cửa hàng nhưng không giao online không?
- Có thể đặt trước hoặc backorder không?
- Checkout có chấp nhận item ở thời điểm kiểm tra không?

### 17.2. Kiểm tra trạng thái hiển thị

Landing page cần nói rõ còn hàng/hết hàng. Nếu hết hàng, có thể dùng nhãn Sold out hoặc làm mờ/vô hiệu hóa nút mua. Nếu preorder/backorder, ngày dự kiến giao cần hiển thị rõ.

### 17.3. Kiểm tra cập nhật theo khu vực

Google cảnh báo việc dùng IP detection hoặc dynamic landing page để thay đổi availability theo vị trí có thể tạo sai lệch. Nếu có hạn chế giao hàng hoặc chỉ pickup tại cửa hàng, cần thể hiện rõ. Nếu sử dụng tính năng local inventory hoặc regional availability, cấu hình theo đúng chương trình thay vì làm trang hiển thị trạng thái không ổn định.

### 17.4. Kiểm tra dữ liệu cũ

Tìm microdata hoặc HTML cũ có thể vẫn báo InStock dù giao diện đã cập nhật. Kiểm tra cả JSON-LD, Microdata, feed, cache và checkout; xóa hoặc cập nhật markup mâu thuẫn.

## 18. Lỗi variant mismatch: item trong feed không phải item trên trang

Đây là nhóm lỗi dễ bị nhầm với sai giá hoặc sai tồn kho.

Ví dụ:

- Feed item: áo xanh size M.
- URL mở: áo đen size S.
- Giá của áo đen size S trùng giá feed nên lỗi giá không xuất hiện.
- Nhưng color, size, image hoặc product identity không khớp.

Hướng kiểm tra:

1. Mở trực tiếp link trong feed.
2. Ghi selected color/size.
3. Kiểm tra ảnh chính.
4. Kiểm tra SKU hoặc variant ID được chọn trong trang.
5. Kiểm tra link có bị redirect về URL sản phẩm cha không.
6. Kiểm tra JavaScript có ghi đè lựa chọn từ query parameter không.
7. Kiểm tra feed link và mobile_link nếu hai URL khác nhau.

Merchant Center có thể báo Different product landing page nếu link đưa đến trang khác hoặc thiếu các yếu tố chính của mặt hàng. Không chuyển hướng URL biến thể hết hàng sang một sản phẩm tương tự nếu trang đích không còn là đúng mặt hàng được quảng bá.

## 19. Xử lý sai item_group_id hoặc trùng ID

Kiểm tra các quy tắc:

- Mỗi variant có id riêng.
- Các variant cùng parent dùng chung item_group_id.
- Không có hai biến thể khác nhau dùng chung id.
- Không nhóm các model khác bản chất vào một group.
- Không tạo một dòng parent như item độc lập nếu parent chỉ là mã nhóm.
- SKU/GTIN và variant attributes phải tương ứng đúng mặt hàng.

Nếu hệ thống dùng SKU làm ID Merchant Center, không thay đổi SKU hàng loạt nếu chưa có mapping migration. Nếu cần đổi, lập kế hoạch cập nhật, tránh tạo duplicate item hoặc làm mất lịch sử dữ liệu.

## 20. Lỗi giá do cache và đồng bộ theo thời gian

Một luồng cập nhật có thể diễn ra:

1. Pricing service đổi giá lúc 10:00.
2. API cache cập nhật lúc 10:01.
3. Trang sản phẩm được purge cache lúc 10:02.
4. Feed mới được gửi lúc 10:10.
5. Merchant Center crawl trang lúc 10:05.

Ở thời điểm crawl, trang đã có giá mới nhưng feed vẫn giữ giá cũ. Khi feed cập nhật sau đó, lỗi có thể tự hết hoặc cần lần crawl tiếp theo.

### 20.1. Lập timeline

Ghi timestamp cho:

- Giá hoặc tồn kho thay đổi trong nguồn chuẩn.
- Event được phát.
- Cache invalidation.
- HTML/JSON-LD được cập nhật.
- Feed được tạo.
- Feed được upload hoặc API cập nhật.
- Merchant Center sampled at/crawl.
- Checkout xác nhận.

### 20.2. Đồng bộ theo sự kiện

Với giá và tồn kho thay đổi thường xuyên, có thể dùng event-driven updates:

- Khi giá đổi, cập nhật canonical product record và feed/API.
- Khi availability đổi, cập nhật landing page, structured data và feed.
- Purge cache của URL/variant liên quan.
- Ghi log thời điểm hoàn tất từng bước.
- Phát cảnh báo nếu một bước vượt quá SLA.

Nếu dùng batch feed, đặt lịch upload gần thời điểm website cập nhật và theo dõi độ trễ. Với cập nhật từng item thường xuyên, cân nhắc Merchant API theo khả năng nền tảng.

## 21. Automatic item updates: hỗ trợ nhưng không thay thế nguồn dữ liệu đúng

Merchant Center có Automatic item updates để hỗ trợ cập nhật một số sai lệch giá hoặc availability dựa trên thông tin website. Tính năng này không thay thế việc gửi dữ liệu thường xuyên và chính xác.

Lưu ý:

- Google vẫn yêu cầu dữ liệu feed/API khớp landing page.
- Structured data hoặc thông tin có thể trích xuất phải đúng.
- Nếu microdata và product data thường xuyên khác nhau, khả năng cập nhật tự động có thể bị hạn chế hoặc tạm dừng.
- Automatic item updates không phải cách che giấu một hệ thống đồng bộ lỗi.
- Khi giá thay đổi thường xuyên, hãy tự động cập nhật product data theo lịch hoặc qua API phù hợp.

Nếu Merchant Center cập nhật tự động một giá trị, hãy truy ngược vì sao nguồn dữ liệu ban đầu không khớp và sửa tại nguồn sở hữu.

## 22. Đọc Diagnostics trong Merchant Center

Khi có lỗi:

1. Mở Products.
2. Chọn Needs attention hoặc khu vực hiển thị sản phẩm có vấn đề.
3. Lọc theo loại lỗi.
4. Mở một item cụ thể.
5. Ghi lại item ID, issue, trạng thái, thời điểm lấy mẫu và URL.
6. Tải danh sách item bị ảnh hưởng nếu cần phân tích theo lô.
7. Nhóm item theo product group, feed source, template hoặc nguồn dữ liệu.

Các nhóm lỗi thường gặp:

| Nhóm issue | Cần kiểm tra |
|---|---|
| Mismatched product price | price, sale_price, currency, HTML, JSON-LD và timestamp. |
| Mismatched product availability | availability, checkout, tồn kho theo variant và cập nhật feed. |
| Different product landing page | link, selected variant, redirect và nội dung trang. |
| Missing/incorrect variant attributes | item_group_id, color, size, GTIN, SKU và title. |
| Insufficient match of microdata | structured data có đúng item, giá và availability không. |
| Product data processing issue | định dạng feed, ID, thuộc tính bắt buộc và lỗi đồng bộ. |

Tên issue và vị trí menu có thể thay đổi theo giao diện Merchant Center. Dùng issue cụ thể và mẫu item Google cung cấp thay vì chỉ tìm kiếm bằng tên lỗi tổng quát.

## 23. Cách khoanh vùng theo nhóm lỗi

Nếu nhiều item cùng bị sai, hãy tìm mẫu chung:

- Cùng một feed/data source?
- Cùng một template trang?
- Cùng một loại variant?
- Cùng một currency hoặc thị trường?
- Cùng một thời điểm cập nhật?
- Cùng một CDN/cache?
- Cùng một plugin structured data?
- Cùng một hệ thống inventory?

Ví dụ, tất cả biến thể size M đều báo hết hàng nhưng ERP có tồn kho. Có thể mapping size M dùng sai variant ID hoặc tồn kho được đọc từ warehouse khác. Nếu chỉ một SKU bị sai, có thể lỗi nằm ở bản ghi cụ thể hoặc một giá trị feed.

Không sửa hàng trăm item bằng tay trước khi tìm nguyên nhân chung. Một lỗi mapping ở template có thể tạo hàng nghìn mismatch.

## 24. Quy trình khắc phục lỗi và yêu cầu xem xét lại

Sau khi xác định nguyên nhân:

1. Sửa dữ liệu ở nguồn chuẩn hoặc mapping chịu trách nhiệm.
2. Cập nhật HTML/landing page.
3. Cập nhật JSON-LD/Microdata.
4. Đồng bộ feed hoặc Merchant API.
5. Kiểm tra item ID và variant attributes.
6. Xóa cache liên quan.
7. Mở lại landing URL trong phiên mới.
8. Xác minh HTML ban đầu và structured data.
9. Kiểm tra item trong Merchant Center.
10. Theo dõi lần crawl/review tiếp theo.

Nếu sản phẩm đã bị disapprove, Merchant Center có thể cho phép yêu cầu website check hoặc review sau khi sửa. Chỉ gửi yêu cầu khi thay đổi đã thực sự có hiệu lực trên website và nguồn dữ liệu. Thời gian xử lý phụ thuộc loại issue và quá trình crawl; không hứa một thời hạn cố định cho mọi trường hợp.

Nếu cho rằng issue không chính xác, dùng luồng appeal hoặc “I disagree” khi có sẵn và cung cấp bằng chứng cụ thể. Không gửi nhiều yêu cầu review liên tiếp khi dữ liệu vẫn chưa đồng bộ.

## 25. Ví dụ truy nguyên: feed gửi giá sai cho một biến thể

Một áo khoác có hai màu. Màu xanh size M được bán với giá 890.000 VND. Merchant Center báo Mismatched product price.

### 25.1. Dữ kiện ban đầu

| Lớp | Giá |
|---|---:|
| Pricing service cho JKT-A-BLU-M | 890.000 |
| Landing page khi chọn xanh/M | 890.000 |
| JSON-LD cho xanh/M | 890.000 |
| Feed item JKT-A-BLU-M | 920.000 |

### 25.2. Truy nguyên

- Item ID đúng với SKU.
- item_group_id đúng parent.
- URL preselect xanh/M.
- HTML và JSON-LD khớp nguồn chuẩn.
- Feed export lấy giá từ trường parent product thay vì variant price.

### 25.3. Sửa

- Sửa mapping feed để lấy giá theo variant ID.
- Regenerate item JKT-A-BLU-M.
- Upload feed/API.
- Kiểm tra lại giá và currency trong Merchant Center.
- Theo dõi crawl/review.

Không sửa giá landing page lên 920.000 chỉ để khớp feed nếu nguồn chuẩn xác nhận giá đúng là 890.000.

## 26. Ví dụ truy nguyên: tồn kho sai vì URL không chọn đúng biến thể

Một giày thể thao có size 39 hết hàng nhưng size 40 còn hàng. Feed item size 39 báo out_of_stock, nhưng Merchant Center cho rằng landing page còn hàng.

### 26.1. Dữ kiện

- Feed link đến /shoe-x?size=39.
- Trang bỏ qua query parameter và mặc định chọn size 40.
- HTML hiển thị “Còn hàng”.
- JSON-LD ghi InStock cho Product cha.
- Checkout thêm size 40 vào giỏ.

### 26.2. Nguyên nhân

Landing URL không preselect size 39. Crawler thấy availability của size 40 trong khi feed mô tả size 39.

### 26.3. Sửa

- Sửa route để query parameter chọn đúng size.
- Hiển thị “Hết hàng” cho size 39.
- Đảm bảo Product/Offer markup gắn availability với đúng biến thể.
- Giữ item size 40 có ID và availability riêng.
- Kiểm tra checkout không tự chuyển size khi item đã chọn hết hàng.

## 27. Ví dụ truy nguyên: giá khuyến mại lệch do timezone

Một sản phẩm giảm giá trong chiến dịch cuối tuần. Feed dùng sale_price_effective_date theo UTC nhưng hệ thống pricing dùng giờ Việt Nam. Chương trình đã bắt đầu trên website nhưng Merchant Center vẫn dùng giá thường, hoặc ngược lại.

Kiểm tra:

- Múi giờ nguồn pricing.
- Múi giờ của sale_price_effective_date.
- Thời điểm bắt đầu và kết thúc.
- Giá hiển thị ở HTML ban đầu.
- JSON-LD Offer.
- Feed item và timestamp upload.

Giải pháp là chuẩn hóa thời gian và timezone, đồng bộ giá khuyến mại trên trang và feed, sau đó xác minh lại đúng thời điểm hiệu lực. Không chỉ thay đổi chuỗi ngày trong feed mà bỏ qua cách pricing service tính thời gian.

## 28. Tự động hóa kiểm tra trước khi gửi feed

Có thể xây dựng một bước preflight để so sánh từng item trước khi upload:

| Kiểm tra | Quy tắc |
|---|---|
| Unique ID | Mỗi variant có ID duy nhất. |
| Group consistency | Các variant cùng parent dùng cùng item_group_id. |
| Variant identity | SKU, color, size và GTIN khớp product record. |
| Landing URL | Mở đúng variant được gửi. |
| Price | Giá feed bằng giá hiệu lực của variant và currency đúng. |
| Sale price | Khoảng hiệu lực và timezone hợp lệ. |
| Availability | Feed khớp inventory và trạng thái checkout. |
| Structured data | Product/Offer mô tả đúng variant và giá trị. |
| Image | Ảnh đại diện đúng màu/biến thể. |
| URL status | Landing page trả 200, không redirect ngoài dự kiến. |
| Market | Currency, availability và delivery condition đúng thị trường. |

### 28.1. So sánh bằng khóa biến thể

Không join dữ liệu chỉ bằng tên sản phẩm vì tên có thể trùng giữa màu hoặc size. Dùng variant ID/SKU ổn định; có thể đối chiếu GTIN như một khóa bổ sung khi có.

Ví dụ logic:

    for each feed_item:
        variant = product_catalog.find_by_variant_id(feed_item.id)
        assert feed_item.item_group_id == variant.parent_group_id
        assert feed_item.price == variant.effective_price
        assert feed_item.currency == variant.currency
        assert feed_item.availability == variant.merchant_availability
        assert feed_item.link == variant.landing_url

Đây là pseudocode minh họa. Hệ thống thật cần xử lý currency precision, sale windows, variant ID mapping, missing values và lỗi API.

### 28.2. Ngăn upload khi có lỗi nghiêm trọng

Có thể chặn feed publish nếu:

- ID trùng.
- item_group_id sai.
- Giá âm hoặc thiếu currency.
- Availability không hợp lệ.
- Link không mở được.
- Variant URL chọn sai SKU.
- Giá feed khác giá nguồn chuẩn vượt mức cho phép.

Với dữ liệu thiếu không nghiêm trọng, có thể đưa vào hàng đợi kiểm tra thay vì tự tạo giá trị mặc định.

## 29. Giám sát độ trễ và freshness

Đo thời gian từ khi nguồn chuẩn thay đổi đến khi tất cả lớp được cập nhật:

    End-to-end freshness =
    Merchant Center update time - Source change time

Theo dõi riêng:

- Source update latency.
- API/cache latency.
- HTML/structured data publish latency.
- Feed generation/upload latency.
- Merchant Center processing/crawl latency.

Đặt SLA theo loại dữ liệu. Giá và tồn kho thường cần cập nhật nhanh hơn mô tả sản phẩm. Khi một bước chậm, hệ thống nên phát cảnh báo trước khi Google phát hiện mismatch.

## 30. KPI để đánh giá chất lượng product data

Không chỉ đo số lỗi đã sửa. Theo dõi:

| Nhóm | Chỉ số |
|---|---|
| Data quality | Tỷ lệ variant có ID, group ID, SKU/GTIN hợp lệ. |
| Price accuracy | Tỷ lệ giá feed khớp landing page và structured data. |
| Availability accuracy | Tỷ lệ availability khớp inventory và checkout. |
| Landing page match | Tỷ lệ URL mở đúng variant. |
| Freshness | P50/P95 thời gian đồng bộ từ source đến Merchant Center. |
| Merchant Center health | Số item approved/disapproved và issue theo nhóm. |
| SEO | Product impressions, clicks, CTR và hiệu suất rich result khi có. |
| Commerce | Product views, add-to-cart, checkout, purchase và revenue. |

Phân đoạn theo feed source, category, template, market và variant type để tìm nhóm lỗi. Tỷ lệ lỗi toàn catalog thấp vẫn có thể che một nhóm biến thể quan trọng bị lỗi hoàn toàn.

## 31. Phân biệt lỗi dữ liệu với biến động hiệu suất

Không phải mọi giảm impressions hoặc clicks đều do giá/availability mismatch. Hãy xác định:

- Có issue hoặc disapproval trong Merchant Center không?
- Số item được phê duyệt có thay đổi không?
- Google có crawl landing page và thấy mismatch không?
- Search Console có thay đổi indexability hoặc rich result không?
- Nhu cầu tìm kiếm, mùa vụ hoặc giá cạnh tranh có thay đổi không?
- Sản phẩm có thật sự hết hàng hoặc đổi giá không?

Nếu Merchant Center báo lỗi nhưng organic Search vẫn ổn định, có thể vấn đề chủ yếu ảnh hưởng Shopping ads/free listings. Nếu product rich results hoặc indexability cũng giảm, cần kiểm tra thêm structured data và crawl. Tách các kênh để không gán mọi tác động cho cùng một nguyên nhân.

## 32. Quy trình vận hành khi có thay đổi giá hoặc tồn kho

**Bước 1 — Nhận thay đổi.** Pricing hoặc inventory service phát sự kiện theo variant ID.

**Bước 2 — Chuẩn hóa dữ liệu.** Tạo snapshot gồm ID, group ID, SKU, GTIN, color, size, price, currency, sale window và availability.

**Bước 3 — Cập nhật trang.** Render đúng variant, giá, trạng thái, ảnh và nút mua.

**Bước 4 — Cập nhật structured data.** Sinh Product/Offer hoặc ProductGroup/Product từ cùng snapshot.

**Bước 5 — Cập nhật feed/API.** Gửi đúng item ID, item_group_id, link và thuộc tính thương mại.

**Bước 6 — Purge cache.** Xóa cache API, HTML và CDN của các URL biến thể bị ảnh hưởng.

**Bước 7 — Chạy preflight.** So sánh nguồn chuẩn, HTML, structured data và feed.

**Bước 8 — Xác minh checkout.** Đảm bảo trạng thái mua phù hợp với availability.

**Bước 9 — Theo dõi Merchant Center.** Kiểm tra processing, Needs attention và thời điểm crawl.

**Bước 10 — Lưu audit trail.** Ghi dữ liệu cũ/mới, người hoặc hệ thống thay đổi, timestamp và kết quả xác minh.

## 33. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một item ID cho tất cả biến thể | Google không phân biệt được mặt hàng cụ thể. | Tạo ID duy nhất cho từng variant. |
| Dùng SKU parent làm item ID cho mọi variant | Các mặt hàng bị trùng định danh. | Dùng item ID riêng và item_group_id chung. |
| Nhóm sản phẩm chỉ cùng danh mục vào một item_group_id | Nhóm biến thể không đúng thực thể. | Chỉ nhóm các biến thể của cùng sản phẩm. |
| Feed link đến trang không preselect variant | Crawler thấy giá hoặc tồn kho của lựa chọn khác. | Tạo URL chọn sẵn màu/size. |
| Lấy giá parent cho mọi variant | Giá trong feed không khớp biến thể. | Đọc giá theo variant ID. |
| Dùng availability tổng của product group | Một variant hết hàng làm sai trạng thái các variant khác. | Đọc inventory ở cấp variant. |
| JSON-LD chỉ mô tả biến thể mặc định | Không phản ánh item feed đang quảng bá. | Sinh Product variant markup theo mô hình trang. |
| Microdata cũ tồn tại cùng JSON-LD mới | Crawler đọc các giá trị mâu thuẫn. | Loại markup cũ hoặc đồng bộ một nguồn chuẩn. |
| Giá chỉ cập nhật sau JavaScript | Crawler có thể thấy giá cũ trong HTML ban đầu. | Đưa dữ liệu quan trọng vào initial HTML. |
| Sale date sai timezone | Giá khuyến mại sai thời điểm. | Chuẩn hóa timezone và effective date. |
| Tồn kho thay đổi theo IP không minh bạch | Crawler và người mua thấy trạng thái khác. | Dùng cấu hình thị trường/khu vực được hỗ trợ và hiển thị rõ. |
| Dựa hoàn toàn vào Automatic item updates | Lỗi nguồn dữ liệu lặp lại vẫn tồn tại. | Sửa nguồn và cập nhật feed thường xuyên. |
| Sửa feed để khớp trang sai | Sai lệch nguồn chuẩn không được xử lý. | Xác minh nguồn chuẩn trước khi sửa. |
| Chỉ xem trạng thái Approved | Không biết nhóm biến thể nào đang lỗi hoặc lệch. | Phân tích item-level issues và tỷ lệ theo nhóm. |

## 34. Mẫu báo cáo truy nguyên sai lệch

| Trường | Nội dung cần ghi |
|---|---|
| Issue ID | Mã cảnh báo hoặc case. |
| Merchant item ID | ID mặt hàng bị ảnh hưởng. |
| item_group_id | Nhóm sản phẩm cha. |
| SKU/GTIN | Định danh biến thể. |
| Variant attributes | Color, size, material hoặc cấu hình. |
| Landing URL | URL cụ thể trong feed. |
| Source price/availability | Giá và trạng thái trong nguồn chuẩn. |
| HTML value | Giá và trạng thái trong response ban đầu. |
| Rendered DOM value | Giá và trạng thái sau JavaScript. |
| Structured data value | Product/Offer trong JSON-LD hoặc Microdata. |
| Feed/API value | Giá và availability đã gửi. |
| Checkout result | Có thể đặt hàng đúng item không? |
| Timestamps | Thời điểm thay đổi, publish, upload và crawl. |
| First mismatch layer | Lớp đầu tiên có giá trị sai. |
| Root cause | Mapping, cache, ID, variant URL, timezone hoặc logic tồn kho. |
| Fix | Nơi sửa và thay đổi cụ thể. |
| Revalidation | Kết quả kiểm tra lại và trạng thái Merchant Center. |
| Owner | Người chịu trách nhiệm và lịch theo dõi. |

## 35. Danh sách kiểm tra trước khi phát hành

- [ ] Mỗi biến thể có ID riêng và ổn định.
- [ ] Các biến thể cùng sản phẩm dùng chung item_group_id chính xác.
- [ ] Không trộn item ID với item_group_id.
- [ ] SKU/GTIN thuộc đúng biến thể.
- [ ] Color, size, material và pattern khớp dữ liệu trang.
- [ ] Feed link mở đúng biến thể được chọn sẵn.
- [ ] Ảnh đại diện đúng màu hoặc cấu hình.
- [ ] Giá, sale price, currency và thời gian khuyến mại khớp.
- [ ] Availability phản ánh tồn kho và khả năng checkout của từng biến thể.
- [ ] Preorder/backorder có ngày giao dự kiến rõ ràng khi cần.
- [ ] HTML ban đầu có thông tin giá và availability phù hợp.
- [ ] JavaScript không thay đổi thông tin sau tải theo cách tạo mismatch.
- [ ] JSON-LD/Microdata mô tả đúng ProductGroup, Product và Offer.
- [ ] Không có structured data cũ hoặc trùng lặp mâu thuẫn.
- [ ] Feed/API được cập nhật đồng bộ với website.
- [ ] Cache HTML, API và CDN được purge đúng URL.
- [ ] Đã kiểm tra checkout và điều kiện giao hàng.
- [ ] Đã xem Diagnostics/Needs attention theo item ID.
- [ ] Đã ghi timestamp và tìm lớp đầu tiên sai lệch.
- [ ] Có preflight tự động và cảnh báo freshness.
- [ ] Đã xác minh lại sau crawl/review.

## 36. Kết luận

Muốn truy nguyên sai lệch giá và tồn kho, trước hết phải nhận diện đúng từng biến thể. Merchant Center dùng id để nhận diện một item và item_group_id để nhóm các biến thể của cùng sản phẩm; Product structured data có thể mô tả quan hệ đó bằng ProductGroup, hasVariant, variesBy và productGroupID. Mỗi item phải dẫn đến landing URL chọn sẵn đúng màu, size hoặc cấu hình, với ảnh, giá, currency, availability và khả năng checkout tương ứng. Hãy lần theo dữ liệu từ PIM/ERP/pricing/inventory đến HTML ban đầu, DOM sau JavaScript, JSON-LD/Microdata, feed/API và Merchant Center Diagnostics; ghi timestamp để phân biệt lỗi mapping với lỗi cache hoặc độ trễ đồng bộ. Khi tìm thấy lớp đầu tiên sai, sửa tại nguồn sở hữu, đồng bộ tất cả nơi liên quan và xác minh lại sau crawl. Preflight tự động theo variant ID, giám sát độ mới và báo cáo theo nhóm giúp ngăn lỗi tái diễn trên toàn catalog.

## 37. Tài liệu tham khảo chính thức

- Google Search Central — Product variant structured data (ProductGroup, Product): https://developers.google.com/search/docs/appearance/structured-data/product-variants
- Google Search Central — Product snippet structured data: https://developers.google.com/search/docs/appearance/structured-data/product-snippet
- Google Search Central — Merchant listing structured data: https://developers.google.com/search/docs/appearance/structured-data/merchant-listing
- Google Merchant Center Help — Product data specification: https://support.google.com/merchants/answer/7052112
- Google Merchant Center Help — Item group ID (item_group_id): https://support.google.com/merchants/answer/6324507
- Google Merchant Center Help — About landing page requirements: https://support.google.com/merchants/answer/4752265
- Google Merchant Center Help — How to fix mismatched product availability: https://support.google.com/merchants/answer/12470049
- Google Merchant Center Help — How to fix inaccurate availability status: https://support.google.com/merchants/answer/9773127
- Google Merchant Center Help — How to fix mismatched product price: https://support.google.com/merchants/answer/12159029
- Google Merchant Center Help — Insufficient match of microdata price information: https://support.google.com/merchants/answer/15071338
- Google Merchant Center Help — Insufficient match of microdata availability information: https://support.google.com/merchants/answer/15095088
- Google Merchant Center Help — Different product landing page: https://support.google.com/merchants/answer/13640287
