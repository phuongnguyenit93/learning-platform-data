# Nghiệm thu dự án đa ngôn ngữ bằng kiểm tra cụm hreflang, canonical, sitemap và URL tự tham chiếu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định danh sách URL tương ứng giữa các phiên bản ngôn ngữ và khu vực.
- Kiểm tra cụm hreflang có đầy đủ, dùng mã locale hợp lệ và liên kết hai chiều.
- Xác nhận mỗi URL có canonical phù hợp với phiên bản ngôn ngữ của chính nó.
- Đối chiếu hreflang trong HTML hoặc XML sitemap với trạng thái URL thực tế.
- Phát hiện URL sai đích, redirect, noindex, bị chặn crawl, canonical chéo ngôn ngữ hoặc thiếu liên kết tự tham chiếu.
- Thiết kế bộ kiểm thử tự động và kiểm tra thủ công trước khi nghiệm thu.
- Lập biên bản lỗi, phân loại mức độ nghiêm trọng và quyết định điều kiện go-live.
- Theo dõi tín hiệu sau triển khai để xác nhận Google có thể truy cập và hiểu đúng các phiên bản địa phương hóa.

## 1. Mục đích nghiệm thu SEO cho website đa ngôn ngữ

Một website đa ngôn ngữ thường có nhiều URL cùng phục vụ một chủ đề nhưng dành cho ngôn ngữ hoặc khu vực khác nhau. Ví dụ, một trang giới thiệu sản phẩm có thể tồn tại ở tiếng Việt, tiếng Anh cho Hoa Kỳ và tiếng Anh cho Vương quốc Anh. Người dùng cần được đưa tới phiên bản phù hợp với ngôn ngữ hoặc khu vực của họ; công cụ tìm kiếm cần hiểu các URL đó là những phiên bản liên quan của cùng một nội dung.

Nếu các tín hiệu kỹ thuật không nhất quán, Google có thể chọn URL không đúng ngôn ngữ, bỏ qua quan hệ hreflang, coi một bản địa phương hóa là bản trùng lặp không được khai báo, hoặc không phát hiện được một số phiên bản. Những lỗi này thường xuất hiện khi:

- Trang ngôn ngữ mới được tạo nhưng chưa được thêm vào cụm hreflang của các phiên bản hiện có.
- Một URL khai báo alternate nhưng trang đối ứng không trỏ ngược lại.
- Tất cả phiên bản ngôn ngữ cùng canonical về URL tiếng Anh hoặc URL mặc định.
- Sitemap chứa URL redirect, URL noindex hoặc URL canonical sang trang khác.
- URL trong hreflang khác URL canonical hoặc khác URL cuối cùng sau redirect.
- Template tạo hreflang từ mã locale không chuẩn hoặc ghép nhầm URL giữa các sản phẩm.
- Môi trường staging bị đưa vào sitemap hoặc website production còn giữ noindex.

Nghiệm thu không chỉ là kiểm tra một thẻ trong HTML. Cần xác nhận toàn bộ chuỗi tín hiệu từ cấu trúc URL, quan hệ giữa các phiên bản, canonical, khả năng crawl, sitemap và liên kết nội bộ. Mỗi URL trong cụm phải được kiểm tra ở cả cấp trang và cấp quan hệ với các trang còn lại.

## 2. Phân biệt hreflang, canonical và sitemap

Ba thành phần này giải quyết các vấn đề khác nhau và phải phối hợp nhất quán.

| Thành phần | Vai trò | Câu hỏi nghiệm thu |
|---|---|---|
| Hreflang | Khai báo các phiên bản ngôn ngữ hoặc khu vực tương ứng | Trang này có những phiên bản locale nào và chúng có liên kết hai chiều không? |
| Canonical | Chỉ ra URL đại diện cho nội dung trùng lặp hoặc rất giống nhau | URL nào là phiên bản chuẩn của trang trong cùng ngôn ngữ/khu vực? |
| XML sitemap | Liệt kê URL mà website muốn công cụ tìm kiếm khám phá và xem là URL canonical | Sitemap có chứa đúng URL chuẩn, có thể crawl và đủ điều kiện lập chỉ mục không? |

Hreflang không thay thế canonical. Canonical không thay thế hreflang. Sitemap cũng không ép Google lập chỉ mục URL; nó chỉ cung cấp tín hiệu khám phá và canonical bổ trợ.

Ví dụ, trang tiếng Việt và trang tiếng Anh có nội dung chính được dịch đầy đủ là hai URL khác nhau phục vụ người dùng khác ngôn ngữ. Mỗi URL thường tự canonical về chính nó, đồng thời khai báo hreflang tới các phiên bản tương ứng. Không canonical tất cả bản dịch về trang tiếng Anh chỉ vì đó là ngôn ngữ gốc.

Google xem các phiên bản ngôn ngữ khác nhau là bản riêng nếu nội dung chính được dịch. Với các biến thể khu vực cùng ngôn ngữ có nội dung chính giống hoặc gần giống, canonical và hreflang cần được thiết kế đồng thời để thể hiện URL chuẩn và phiên bản phù hợp theo khu vực.

## 3. Chốt bản đồ URL và locale trước khi kiểm tra

Trước khi chạy crawler, cần có một bản đồ URL được chủ dự án xác nhận. Không nên tự suy ra quan hệ ngôn ngữ chỉ từ slug, folder hoặc subdomain.

### Danh mục locale

Với mỗi phiên bản, ghi:

- Ngôn ngữ chính.
- Khu vực hoặc thị trường mục tiêu nếu có.
- Mã hreflang dự kiến.
- Host, subdomain hoặc đường dẫn URL.
- Người chịu trách nhiệm nội dung và xác nhận bản dịch.
- Trạng thái: đang hoạt động, chuẩn bị ra mắt, ngừng hỗ trợ hoặc chỉ dùng nội bộ.

Mã hreflang thường dùng mã ngôn ngữ ISO 639-1 và có thể thêm mã khu vực ISO 3166-1 Alpha 2, ví dụ `vi`, `en-US`, `en-GB`, `fr-CA`. Phần ngôn ngữ đứng trước, khu vực đứng sau và phân cách bằng dấu gạch ngang. Mã khu vực nên viết hoa để dễ đọc và quản lý.

Không dùng tên quốc gia thay cho mã ngôn ngữ, không dùng mã tiền tệ làm mã locale, và không tạo mã tùy ý như `uk-en` khi ý định là tiếng Anh tại Vương quốc Anh. Mã locale cần phản ánh ngôn ngữ và thị trường mà trang thực sự phục vụ.

### Bảng URL mapping

| Content ID | Locale | Hreflang | URL production | URL canonical dự kiến | Trạng thái |
|---|---|---|---|---|---|
| product-001 | Tiếng Việt | `vi-VN` | `https://example.com/vi/san-pham/a` | Cùng URL | Published |
| product-001 | English US | `en-US` | `https://example.com/us/products/a` | Cùng URL | Published |
| product-001 | English UK | `en-GB` | `https://example.com/uk/products/a` | Cùng URL | Published |
| product-001 | Mặc định | `x-default` | `https://example.com/choose-language` | Cùng URL | Published |

Đây là dữ liệu minh họa. Trong dự án thật, Content ID phải nối được các URL có cùng chủ đề/nội dung gốc. Một URL không có bản dịch tương ứng không nên được gắn vào cụm chỉ vì nó nằm trong cùng thư mục ngôn ngữ.

### Quy tắc với x-default

`x-default` có thể dùng cho trang chọn ngôn ngữ hoặc trang mặc định dành cho người dùng không khớp với các locale được khai báo. Đây là tùy chọn, không phải điều kiện bắt buộc cho mọi cụm. Nếu có dùng, URL x-default phải tồn tại, có thể truy cập và phù hợp với vai trò mặc định đã định nghĩa.

Nếu website có nhiều phiên bản cùng một ngôn ngữ nhắm tới các khu vực riêng, ví dụ en-US, en-GB và en-CA, có thể cân nhắc thêm một trang ngôn ngữ chung dùng mã `en` cho người dùng tiếng Anh ở khu vực chưa được phân loại. Trang ngôn ngữ chung và x-default có mục đích khác nhau: `en` là phiên bản tiếng Anh không gắn một khu vực cụ thể; `x-default` là phương án mặc định cho ngôn ngữ/khu vực không khớp với các lựa chọn được khai báo.

## 4. Tiêu chí nghiệm thu cụm hreflang

Google yêu cầu mỗi phiên bản ngôn ngữ liệt kê chính nó và tất cả phiên bản thay thế liên quan. Các URL phải được khai báo đầy đủ, tuyệt đối và có liên kết hai chiều.

### Kiểm tra đầy đủ thành viên

Với một cụm có ba phiên bản, mỗi trang phải liệt kê đủ ba URL, gồm chính nó:

- Trang `vi-VN` khai báo `vi-VN`, `en-US`, `en-GB`.
- Trang `en-US` khai báo `vi-VN`, `en-US`, `en-GB`.
- Trang `en-GB` khai báo `vi-VN`, `en-US`, `en-GB`.

Nếu có `x-default`, bổ sung URL đó nhất quán trong toàn bộ cụm. Mỗi trang cần chứa cùng tập alternate; thứ tự có thể khác nhưng giữ cùng thứ tự giúp phát hiện lỗi dễ hơn.

### Kiểm tra liên kết hai chiều

Nếu trang A khai báo trang B là alternate, trang B cũng phải khai báo trang A. Nếu một trang không trỏ ngược, Google có thể bỏ qua các annotation liên quan. Kiểm tra reciprocal phải dựa trên URL chuẩn cuối cùng, không chỉ so chuỗi URL trong source.

### Kiểm tra URL tuyệt đối

Hreflang phải dùng URL đầy đủ có scheme và host, ví dụ:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
~~~

Không dùng đường dẫn tương đối như `/vi/san-pham/a`, URL protocol-relative như `//example.com/vi/san-pham/a`, URL staging, URL preview hoặc URL có host không thuộc cấu hình production.

### Kiểm tra mã locale

Đối chiếu từng mã với URL mapping và ngôn ngữ thực tế của nội dung. `en-US` và `en-GB` có thể dùng cho hai biến thể tiếng Anh nhắm tới hai thị trường; `vi` hoặc `vi-VN` có thể dùng cho nội dung tiếng Việt theo phạm vi dự án.

Google không dùng hreflang hoặc thuộc tính HTML `lang` để tự xác định ngôn ngữ trang; hệ thống dùng thuật toán để xác định ngôn ngữ. Vì vậy, khai báo mã đúng không thể thay thế nội dung thực sự được dịch và trải nghiệm phù hợp.

### Kiểm tra URL có thể truy cập

Mỗi URL được khai báo phải:

- Trả về trang đích hợp lệ, thông thường là HTTP 200.
- Không chuyển hướng sang URL khác.
- Không bị chặn crawl bởi robots.txt.
- Không có meta robots hoặc X-Robots-Tag noindex nếu URL cần được lập chỉ mục.
- Có nội dung chính phù hợp với locale khai báo.
- Có canonical đúng với phiên bản ngôn ngữ/khu vực tương ứng.

URL alternate có thể ở domain khác; các phiên bản không bắt buộc phải nằm cùng một domain. Tuy nhiên, cần xác nhận quyền kiểm soát các domain, trạng thái HTTPS và mapping xuyên domain trong dự án.

## 5. Tiêu chí nghiệm thu canonical cho từng locale

Canonical thể hiện URL mà website muốn công cụ tìm kiếm xem là phiên bản đại diện khi có nhiều URL trùng hoặc rất giống nhau. Với trang đã được bản địa hóa đầy đủ, mỗi locale thường là một trang riêng có nội dung chính bằng ngôn ngữ của nó và nên tự canonical.

### Canonical tự tham chiếu

Trang tiếng Việt:

~~~html
<link rel="canonical"
      href="https://example.com/vi/san-pham/a" />
~~~

Trang tiếng Anh Mỹ:

~~~html
<link rel="canonical"
      href="https://example.com/us/products/a" />
~~~

Trang tiếng Anh Anh:

~~~html
<link rel="canonical"
      href="https://example.com/uk/products/a" />
~~~

Canonical của mỗi URL phải trỏ tới URL chuẩn của nội dung trong cùng ngôn ngữ hoặc locale, hoặc phương án thay thế ngôn ngữ phù hợp nhất nếu không có trang tương đương cùng ngôn ngữ. Với một trang đã được dịch đầy đủ, không đặt canonical về ngôn ngữ gốc chỉ vì bản gốc được tạo trước.

Với các URL cùng ngôn ngữ nhưng khác khu vực, cần phân biệt hai tình huống:

- Nếu mỗi phiên bản có thông tin địa phương thực sự cần thiết, chẳng hạn giá, tiền tệ, điều kiện giao hàng hoặc chính sách khác nhau, có thể giữ từng URL làm phiên bản độc lập và tự canonical.
- Nếu các URL khu vực gần như trùng lặp, hãy xác định URL đại diện trong cùng ngôn ngữ và dùng canonical cùng hreflang theo chiến lược đã chọn. Không tạo nhiều canonical khác nhau cho cùng một nội dung chỉ để giữ mọi URL trong chỉ mục.

Google có thể nhóm các trang cùng ngôn ngữ có nội dung chính giống hoặc rất giống thành một cụm canonical. Canonical là tín hiệu ưu tiên, không phải bảo đảm Google sẽ chọn URL được khai báo. Sau khi triển khai, phải kiểm tra Google-selected canonical để xác nhận kết quả thực tế.

### Canonical không được mâu thuẫn với hreflang

Các lỗi cần phát hiện:

- Trang `/vi/` canonical về `/en/` nhưng hreflang lại khai báo `/vi/` là phiên bản tiếng Việt.
- Hreflang trỏ tới URL có canonical sang một URL khác.
- Canonical trong HTML khác canonical trong HTTP header.
- Sitemap liệt kê một URL nhưng canonical của URL lại chỉ sang trang khác.
- Internal links và redirect liên tục ưu tiên URL khác với canonical dự kiến.

Google xem canonical là tín hiệu, không phải chỉ thị bắt buộc. Redirect, canonical annotation và sitemap có mức tín hiệu khác nhau; các tín hiệu không nhất quán có thể khiến Google chọn URL khác với mong muốn. Khi nghiệm thu, cần kiểm tra cả canonical do website khai báo và Google-selected canonical sau khi Google crawl.

### Biến thể khu vực cùng ngôn ngữ

Ví dụ, trang English US và English UK có phần lớn nội dung giống nhau nhưng khác giá, đơn vị, chính sách giao hàng hoặc điều kiện dịch vụ. Nếu hai URL được giữ riêng để phục vụ hai thị trường, hãy:

1. Xác định phần khác biệt có ý nghĩa với người dùng ở từng thị trường.
2. Dùng hreflang `en-US` và `en-GB` để khai báo phiên bản khu vực.
3. Chọn canonical theo chiến lược đã thống nhất, thường mỗi URL khu vực tự canonical nếu đó là phiên bản cần xuất hiện riêng.
4. Bảo đảm sitemap và internal links sử dụng đúng URL chuẩn.
5. Kiểm tra Google-selected canonical sau khi triển khai.

Không tạo nhiều URL khu vực gần như giống hệt nhau nếu không có khác biệt hữu ích hoặc nhu cầu rõ ràng. Hreflang không phải cách để biến mọi URL trùng lặp thành landing page độc lập.

### Chuẩn hóa URL canonical

Chốt quy tắc thống nhất cho:

- HTTPS và HTTP.
- www và non-www.
- Chữ hoa/thường trong path.
- Dấu gạch cuối URL.
- Tham số tracking và tham số lọc.
- Redirect từ URL cũ.
- Host/subdomain theo locale.
- Trailing slash và URL encoding.

Canonical phải dùng URL đầy đủ, có thể crawl và trả về trang đích hợp lệ. Tránh canonical tới URL có fragment, URL redirect, URL lỗi hoặc URL yêu cầu đăng nhập.

## 6. Phân biệt self-canonical và hreflang self-reference

Hai khái niệm thường bị nhầm:

- **Self-canonical:** trang khai báo `rel="canonical"` trỏ về chính URL chuẩn của trang đó.
- **Hreflang self-reference:** trong tập alternate, trang khai báo chính URL của nó với mã locale tương ứng.

Một trang tiếng Việt có thể cần cả hai:

~~~html
<link rel="canonical"
      href="https://example.com/vi/san-pham/a" />

<link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
<link rel="alternate" hreflang="en-US"
      href="https://example.com/us/products/a" />
<link rel="alternate" hreflang="en-GB"
      href="https://example.com/uk/products/a" />
<link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-language" />
~~~

Self-canonical xác định URL chuẩn của trang; hreflang self-reference xác nhận URL hiện tại là một thành viên trong cụm locale. Thiếu một trong hai có thể làm tín hiệu không đầy đủ dù các URL alternate khác vẫn tồn tại.

## 7. Chọn phương thức triển khai hreflang

Google hỗ trợ ba phương thức khai báo phiên bản địa phương hóa:

1. HTML `link rel="alternate" hreflang` trong phần head.
2. HTTP `Link` response header, thường phù hợp với tài nguyên không phải HTML như PDF.
3. XML sitemap với namespace XHTML.

Ba phương thức tương đương từ góc độ Google. Dự án nên chọn phương thức dễ duy trì nhất. Dùng đồng thời cả ba không đem lại lợi ích bổ sung rõ ràng và làm tăng nguy cơ các tập alternate không khớp nhau.

### Khi dùng HTML

Phù hợp với website có template render server-side hoặc có thể kiểm soát phần head. Kiểm tra source HTML trả về và DOM sau khi JavaScript chạy. Không để JavaScript thay canonical hoặc hreflang thành giá trị khác với HTML ban đầu.

### Khi dùng HTTP header

Phù hợp với PDF hoặc tài nguyên không có HTML head. Header của mỗi tài nguyên cần khai báo đầy đủ cùng tập locale. Cần kiểm tra response header thực tế, không chỉ kiểm tra cấu hình ở CDN hoặc ứng dụng.

### Khi dùng XML sitemap

Phù hợp với website lớn có mapping locale tập trung. Mỗi URL trong sitemap cần có một nhóm alternate nhất quán. Cần kiểm tra XML sau khi render/generate và sitemap được phục vụ thực tế trên production.

### Nếu website dùng nhiều phương thức

Chỉ duy trì nhiều phương thức khi có lý do rõ ràng, ví dụ HTML cho trang web và HTTP header cho PDF. Nếu cùng một URL được khai báo ở nhiều nơi, các tập alternate và canonical phải nhất quán. Không để HTML trỏ tới URL mới trong khi sitemap vẫn trỏ tới URL cũ.

## 8. Nghiệm thu XML sitemap cho website đa ngôn ngữ

Sitemap cần liệt kê các URL chuẩn mà website muốn được khám phá. Với sitemap có hreflang, mỗi URL được biểu diễn bằng một phần tử `<url>`, có `<loc>` cho URL đó và các `<xhtml:link>` liệt kê tất cả phiên bản alternate, bao gồm chính nó.

### Ví dụ XML sitemap

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://example.com/vi/san-pham/a</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/us/products/a" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/uk/products/a" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-language" />
  </url>
  <url>
    <loc>https://example.com/us/products/a</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/us/products/a" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/uk/products/a" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-language" />
  </url>
  <url>
    <loc>https://example.com/uk/products/a</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/us/products/a" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/uk/products/a" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-language" />
  </url>
  <url>
    <loc>https://example.com/choose-language</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/san-pham/a" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/us/products/a" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/uk/products/a" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-language" />
  </url>
</urlset>
~~~

Mỗi URL có cùng tập alternate. Các phần tử `xhtml:link` được lặp trong từng phần tử `url`; không chỉ khai báo một lần ở đầu sitemap.

### Tiêu chí sitemap

- XML hợp lệ, UTF-8 và namespace XHTML được khai báo đúng.
- Mỗi URL có loc là URL tuyệt đối.
- URL được liệt kê là canonical URL, không phải URL redirect hoặc URL trùng lặp.
- Mỗi URL có đủ alternate của cụm, gồm chính nó.
- Hreflang trong sitemap khớp URL mapping và quan hệ hai chiều.
- Không đưa URL noindex, 404, 5xx, bị chặn crawl hoặc canonical sang URL khác vào sitemap.
- Không đưa URL staging, preview, localhost hoặc host thử nghiệm.
- lastmod chỉ phản ánh lần cập nhật nội dung có ý nghĩa, không cập nhật giả theo lịch chạy.
- Sitemap được khai báo trong robots.txt hoặc gửi qua Search Console.
- Sitemap index và các sitemap con được truy cập ổn định.

Google giới hạn mỗi sitemap ở 50 MB chưa nén hoặc 50.000 URL. Nếu vượt giới hạn, chia thành nhiều sitemap và dùng sitemap index. Các thẻ alternate con không tính vào giới hạn URL của sitemap.

## 9. Đối chiếu sitemap, canonical và hreflang

Một dự án chỉ đạt khi các nguồn dữ liệu cùng mô tả một cấu trúc URL. Hãy tạo một bảng kiểm tra hợp nhất cho từng Content ID.

| Kiểm tra | HTML / HTTP | Canonical | Sitemap | Kết quả mong đợi |
|---|---|---|---|---|
| URL hiện tại | Trang trả đúng locale | Tự canonical hoặc canonical đúng cùng ngôn ngữ | Có trong sitemap nếu đủ điều kiện index | Một URL chuẩn duy nhất |
| Alternate cùng cụm | Có đủ phiên bản và self-reference | Canonical phù hợp với chiến lược locale/nhóm trùng lặp | Cùng tập alternate được lặp trong từng URL entry | Quan hệ hai chiều |
| URL đích | URL tuyệt đối, đúng host và locale | Không bị canonical sang trang khác ngoài dự kiến | loc và href là URL canonical cuối | Không redirect, không lỗi |
| Indexability | Không có noindex ngoài ý muốn | Canonical không trỏ tới trang noindex | Không liệt kê URL bị loại khỏi index | URL đủ điều kiện crawl/index |
| Tính nhất quán | Mã locale khớp nội dung | Không xung đột với hreflang | Không thiếu hoặc thừa phiên bản | Một mapping nhất quán |

### Những tổ hợp lỗi nghiêm trọng

- Hreflang trỏ tới URL không tồn tại hoặc trả lỗi.
- URL alternate redirect sang URL khác nhưng annotation vẫn dùng URL cũ.
- URL alternate có canonical sang một locale khác.
- Cụm không có return link.
- Trang tự khai báo hreflang bằng URL không phải URL canonical.
- Sitemap liệt kê URL không canonical hoặc URL noindex.
- HTML và sitemap khai báo hai tập locale khác nhau.
- Trang production còn robots noindex do copy cấu hình từ staging.

Các lỗi này có thể làm Google bỏ qua một phần hoặc toàn bộ annotation, khiến việc định tuyến locale không hoạt động như mong muốn.

## 10. Quy trình kiểm tra trước nghiệm thu

### Bước 1: Chốt phạm vi

Chốt danh sách locale, domain, thư mục URL, loại trang, nhóm nội dung và số lượng URL dự kiến. Ghi rõ trang nào được đưa vào chỉ mục, trang nào chỉ phục vụ chức năng người dùng và trang nào chưa có bản dịch.

### Bước 2: Kiểm tra mẫu URL mapping

Chọn mẫu ở từng loại template: homepage, category, product/service, article, listing, pagination, filter và trang chuyển ngôn ngữ. Xác nhận mapping Content ID giữa các locale trước khi crawl toàn bộ.

### Bước 3: Crawl production hoặc môi trường nghiệm thu

Dùng crawler có khả năng thu thập:

- HTTP status, redirect chain và final URL.
- Canonical khai báo trong HTML và HTTP header.
- Hreflang trong HTML, HTTP header hoặc sitemap.
- Meta robots và X-Robots-Tag.
- Robots.txt và khả năng truy cập.
- Title, H1, ngôn ngữ nội dung và URL.
- Internal links, sitemap inclusion và indexability.

Nếu môi trường staging cần xác thực hoặc chặn crawl, kiểm tra bằng môi trường kiểm thử nội bộ. Không mở staging cho công cụ tìm kiếm chỉ để chạy crawler. Trước go-live, xác nhận production không còn noindex hoặc robots block ngoài dự kiến.

### Bước 4: Kiểm tra toàn bộ cụm

Với mỗi Content ID:

1. Đếm số locale được kỳ vọng.
2. Đọc các hreflang thực tế của từng URL.
3. Kiểm tra URL tự tham chiếu.
4. Kiểm tra mọi cặp A → B có B → A.
5. Kiểm tra tập locale giữa các trang có đồng nhất không.
6. Kiểm tra URL đích trả về 200 và không redirect.
7. Kiểm tra canonical của từng URL.
8. Kiểm tra URL có nằm trong sitemap và sitemap có đúng alternate set không.

### Bước 5: Kiểm tra các trường hợp ngoại lệ

Đặc biệt kiểm tra:

- Locale mới vừa được thêm vào.
- Trang chỉ có một ngôn ngữ và chưa có bản dịch.
- Trang dịch bị gỡ hoặc chuyển sang trạng thái draft.
- Trang hết hàng, hết hạn hoặc bị archive.
- URL có query parameter, pagination hoặc filter.
- Trang có redirect sau đổi slug.
- Nội dung được phân phối trên nhiều domain.
- Trang có bản PDF hoặc tài nguyên không phải HTML.

Không tự thêm URL vào cụm nếu bản dịch chưa tồn tại hoặc không còn được công khai. Cập nhật URL mapping và alternate set đồng thời trên tất cả thành viên của cụm.

### Bước 6: Đối chiếu sitemap

Tải sitemap thực tế từ production, phân tích XML và so sánh với URL mapping. Không chỉ xem file sitemap được tạo trong build artifact. Kiểm tra response status, header content type, XML namespace, URL canonical, alternate set và sitemap index.

### Bước 7: Lưu bằng chứng

Lưu kết quả crawl, bảng lỗi, ví dụ source HTML, sitemap sample, URL Inspection sample, ảnh chụp báo cáo và commit/deployment ID. Mỗi lỗi cần có URL, loại lỗi, expected value, actual value, owner và thời hạn sửa.

## 11. Thiết kế kiểm tra tự động cho cụm hreflang

Với website có nhiều URL, kiểm tra thủ công từng cặp sẽ tốn thời gian và dễ bỏ sót. Có thể xây dựng validator từ URL mapping và dữ liệu crawl.

### Quy tắc kiểm tra logic

Với một cụm có tập URL hợp lệ là U:

- Mỗi URL u phải xuất hiện trong danh sách hreflang của chính nó.
- Mỗi cặp URL trong cùng cụm phải có quan hệ hai chiều.
- Mỗi mã hreflang chỉ ánh xạ tới một URL trong cụm, trừ khi hệ thống có quy tắc riêng đã được phê duyệt.
- Tập alternate của các trang trong cùng cụm phải nhất quán.
- Mỗi URL alternate phải có trạng thái crawl và canonical phù hợp.
- Sitemap entry của mỗi URL phải chứa cùng tập alternate nếu dùng sitemap làm phương thức khai báo.

Pseudocode:

~~~text
for each cluster:
    expected = set(cluster.locale_to_url.values())

    for each page in cluster.pages:
        actual = set(page.hreflang_urls)

        assert page.canonical_url == page.expected_canonical
        assert page.url in actual
        assert actual == expected

        for alternate_url in actual:
            assert alternate_url in cluster.pages
            assert page.url in cluster.pages[alternate_url].hreflang_urls
            assert cluster.pages[alternate_url].http_status == 200
            assert cluster.pages[alternate_url].is_indexable

        assert page.url in sitemap_urls
        assert sitemap_alternates[page.url] == expected
~~~

Đây là logic minh họa. Trong triển khai thực tế, cần chuẩn hóa URL trước khi so sánh, xử lý redirect, query parameter và trường hợp một cụm chỉ có một locale. Nếu dùng HTML/HTTP thay cho sitemap, bỏ phần kiểm tra alternate trong sitemap và kiểm tra phương thức đã chọn.

### Các nhóm lỗi nên xuất từ validator

| Error code | Ý nghĩa | Mức ưu tiên tham khảo |
|---|---|---|
| HREFLANG_MISSING_SELF | Trang không khai báo chính nó | Cao |
| HREFLANG_MISSING_RETURN | Thiếu liên kết hai chiều | Cao |
| HREFLANG_INVALID_CODE | Mã locale không hợp lệ hoặc sai mapping | Cao |
| HREFLANG_DUPLICATE_CODE | Một mã ánh xạ tới nhiều URL không chủ đích | Cao |
| HREFLANG_URL_REDIRECT | URL alternate chuyển hướng | Cao |
| HREFLANG_URL_ERROR | URL alternate trả lỗi hoặc không truy cập được | Critical |
| HREFLANG_NOINDEX | URL alternate không được phép index | Critical nếu cần index |
| HREFLANG_CANONICAL_MISMATCH | Canonical của URL đích không đúng dự kiến | Critical |
| CANONICAL_CROSS_LOCALE | Trang canonical sang locale khác không chủ đích | Critical |
| SITEMAP_NONCANONICAL | Sitemap chứa URL không phải canonical | Cao |
| SITEMAP_HREFLANG_MISMATCH | Tập alternate trong sitemap khác mapping | Cao |
| SITEMAP_XML_INVALID | XML sai cú pháp hoặc namespace | Critical |

Validator không thể tự đánh giá chất lượng bản dịch hoặc tính phù hợp thị trường. Các kiểm tra nội dung và trải nghiệm vẫn cần người phụ trách locale xác nhận.

## 12. Kiểm tra nội dung và trải nghiệm locale

Một cụm hreflang đúng cú pháp vẫn chưa đủ nếu trang không thực sự phục vụ người dùng của locale đó.

### Nội dung chính

- Tiêu đề, H1, mô tả và nội dung chính được dịch hoặc biên soạn phù hợp.
- Giá, tiền tệ, đơn vị đo, ngày tháng, số điện thoại và địa chỉ theo thị trường.
- Điều kiện giao hàng, thanh toán, bảo hành, thuế và pháp lý đúng quốc gia.
- Từ khóa, cách diễn đạt và thuật ngữ tự nhiên với người dùng địa phương.
- Hình ảnh, ví dụ, lời kêu gọi hành động và thông tin liên hệ phù hợp.
- Nội dung không bị trộn ngôn ngữ do template hoặc dữ liệu CMS sai locale.

Không coi việc đổi menu và footer là đã địa phương hóa trang nếu nội dung chính vẫn giữ nguyên ngôn ngữ gốc trong khi URL được khai báo là locale khác. Google xác định ngôn ngữ bằng thuật toán; hreflang chỉ mô tả mối quan hệ phiên bản, không biến nội dung thành bản dịch.

### Bộ chọn ngôn ngữ

- Có liên kết rõ ràng giữa các phiên bản tương ứng.
- Người dùng có thể tự chọn ngôn ngữ/khu vực khác.
- Lựa chọn không phụ thuộc hoàn toàn vào cookie hoặc JavaScript.
- Không tự động chuyển hướng tất cả người dùng theo IP hoặc ngôn ngữ trình duyệt theo cách ngăn họ truy cập phiên bản khác.
- Nếu có gợi ý chuyển vùng, vẫn cung cấp liên kết rõ ràng để người dùng ở lại URL hiện tại.
- Liên kết ngôn ngữ nên trỏ tới trang tương ứng cùng nội dung, không luôn đưa người dùng về homepage của locale khác.

### URL và điều hướng

- URL locale ổn định và dễ hiểu.
- Internal links trỏ tới URL canonical trong cùng locale khi có phiên bản tương ứng.
- Breadcrumb, menu và footer không tạo liên kết chéo locale ngoài chủ đích.
- Trang lỗi 404 và trang tìm kiếm nội bộ không bị đưa nhầm vào cụm alternate.
- Canonical, hreflang, sitemap và internal links không mâu thuẫn.

## 13. Kiểm tra sau triển khai bằng công cụ tìm kiếm

Kiểm tra crawler nội bộ là điều kiện nghiệm thu kỹ thuật ban đầu. Sau khi production được crawl, cần theo dõi tín hiệu từ công cụ tìm kiếm.

### Google Search Console

- Gửi sitemap hoặc sitemap index đã kiểm tra.
- Theo dõi trạng thái xử lý sitemap và các lỗi đọc XML.
- Dùng URL Inspection để kiểm tra một số URL đại diện ở từng locale.
- So sánh user-declared canonical với Google-selected canonical.
- Kiểm tra URL có được crawl, có thể lập chỉ mục và có bị loại trừ không.
- Theo dõi hiệu suất theo Page và Country để xem URL phù hợp có bắt đầu xuất hiện.

URL Inspection chỉ kiểm tra từng URL; không thay thế validator toàn bộ cụm. Không suy luận rằng tất cả hreflang đều đúng chỉ vì một URL báo “URL is on Google”.

### Log máy chủ và crawler

Kiểm tra log để xác nhận Googlebot có thể truy cập các locale, không bị WAF chặn hoặc nhận nội dung khác với người dùng. So sánh URL được crawl với sitemap, URL mapping và trạng thái canonical. Theo dõi 404, 5xx, redirect chain và crawl bất thường sau khi thêm ngôn ngữ mới.

### Theo dõi hiệu suất theo locale

Tạo baseline theo:

- Locale và quốc gia.
- Landing page canonical.
- Clicks, impressions, CTR và query.
- Số URL đủ điều kiện index và số URL được index.
- Chuyển đổi hoặc hành động kinh doanh theo thị trường.

Không yêu cầu mỗi locale có cùng traffic hoặc thứ hạng. Nhu cầu tìm kiếm, độ lớn thị trường, thời điểm ra mắt và mức độ hoàn thiện nội dung khác nhau. Nghiệm thu tập trung vào việc Google hiểu đúng mapping và có thể truy cập các URL mục tiêu; hiệu suất kinh doanh được đánh giá trong giai đoạn tối ưu tiếp theo.

## 14. Ma trận nghiệm thu và phân loại lỗi

Nên chấm kết quả theo từng Content ID và tổng hợp theo template/locale. Không chỉ báo cáo một tỷ lệ pass chung nếu một nhóm trang quan trọng còn lỗi nghiêm trọng.

| Hạng mục | Pass | Fail | Mức độ |
|---|---|---|---|
| URL mapping | Mỗi locale được gắn đúng Content ID | Sai URL hoặc ghép nhầm nội dung | Critical |
| Hreflang syntax | Mã hợp lệ, URL tuyệt đối | Sai mã hoặc URL tương đối | High |
| Hreflang self-reference | Mỗi trang khai báo chính nó | Thiếu URL hiện tại | High |
| Hreflang reciprocal | Tất cả alternate có return link | Một chiều hoặc thiếu locale | High |
| Hreflang target | URL trả 200, đúng locale, crawl được | 3xx, 4xx, 5xx, noindex hoặc blocked | Critical |
| Canonical | URL chuẩn phù hợp cùng locale | Canonical sang locale khác hoặc URL lỗi | Critical |
| Sitemap | Chỉ chứa canonical indexable URL, XML hợp lệ | URL noncanonical/noindex/redirect hoặc XML lỗi | High/Critical |
| Internal links | Liên kết dùng URL canonical đúng locale | Liên kết chéo sai hoặc trỏ URL redirect | Medium/High |
| Nội dung locale | Đúng ngôn ngữ, giá và chính sách | Nội dung sai thị trường hoặc trộn ngôn ngữ | High |
| Production readiness | Không còn staging/noindex ngoài ý muốn | Staging indexable hoặc production bị noindex | Critical |

### Định nghĩa trạng thái

- **PASS:** toàn bộ tiêu chí bắt buộc của hạng mục đã đạt và có bằng chứng.
- **FAIL:** có lỗi cần sửa trước khi nghiệm thu hạng mục.
- **BLOCKED:** chưa thể kiểm tra vì thiếu quyền, môi trường, URL mapping hoặc dữ liệu.
- **NOT APPLICABLE:** hạng mục không áp dụng, phải ghi rõ lý do.
- **ACCEPTED WITH ACTIONS:** chỉ dùng khi lỗi còn lại không ảnh hưởng tính đúng đắn của URL, indexability hoặc quan hệ locale và đã có owner/thời hạn xử lý được phê duyệt.

Không dùng ACCEPTED WITH ACTIONS cho lỗi canonical chéo locale, noindex ngoài ý muốn, hreflang target lỗi hoặc cụm thiếu reciprocal link trên diện rộng.

## 15. Ví dụ nghiệm thu một cụm ba locale

Giả sử cùng một sản phẩm có ba phiên bản:

| Locale | URL | Canonical | Hreflang cần có |
|---|---|---|---|
| vi-VN | `https://example.com/vi/san-pham/a` | Tự tham chiếu | vi-VN, en-US, en-GB |
| en-US | `https://example.com/us/products/a` | Tự tham chiếu | vi-VN, en-US, en-GB |
| en-GB | `https://example.com/uk/products/a` | Tự tham chiếu | vi-VN, en-US, en-GB |

Tất cả URL trả 200, indexable và nằm trong sitemap. Không có x-default trong ví dụ này vì dự án chưa có trang chọn ngôn ngữ mặc định.

### Kết quả crawl ban đầu

| URL | Hreflang self | Return links | Canonical | Sitemap | Kết quả |
|---|---|---|---|---|---|
| vi-VN | Có | Có | Self | Có | PASS |
| en-US | Có | Thiếu vi-VN | Self | Có | FAIL |
| en-GB | Có | Có | Trỏ về en-US | Có | FAIL |

### Phân tích lỗi

- en-US thiếu return link về vi-VN. Google có thể bỏ qua các annotation không có liên kết hai chiều.
- en-GB canonical về en-US trong khi nội dung UK là phiên bản khu vực cần được giữ riêng. Hreflang tới URL en-GB không nhất quán với canonical của nó.
- Sitemap vẫn chứa en-GB dù canonical khai báo sang en-US. Cần sửa canonical hoặc xem xét lại quyết định giữ URL khu vực; không để hai tín hiệu mâu thuẫn.

### Hành động khắc phục

1. Xác nhận nội dung en-GB có khác biệt hữu ích và cần tồn tại độc lập.
2. Nếu giữ URL en-GB, sửa canonical thành self-canonical.
3. Cập nhật tập hreflang của cả ba trang để mỗi trang khai báo đủ ba phiên bản.
4. Đảm bảo các URL trong hreflang là URL chuẩn cuối cùng và trả 200.
5. Kiểm tra sitemap có ba URL canonical và cùng tập alternate trong mỗi entry.
6. Crawl lại toàn bộ cụm và lưu bằng chứng mới.
7. Sau go-live, kiểm tra URL Inspection và Google-selected canonical theo từng locale.

### Điều kiện nghiệm thu sau sửa

- 3/3 URL trả 200 và indexable.
- 3/3 URL tự canonical.
- 3/3 URL có hreflang self-reference.
- Mọi cặp alternate có return link.
- Sitemap XML hợp lệ và có đủ 3 URL canonical.
- Không còn URL redirect, noindex hoặc staging trong cụm.
- Bản dịch và thông tin thị trường được người phụ trách xác nhận.

## 16. Ví dụ lỗi khi thêm locale mới

Website ban đầu chỉ có vi-VN và en-US. Nhóm dự án thêm ja-JP nhưng chỉ cập nhật template trên trang tiếng Nhật. Hai trang cũ vẫn khai báo hai locale ban đầu.

| Trang | Tập hreflang thực tế | Vấn đề |
|---|---|---|
| vi-VN | vi-VN, en-US | Thiếu ja-JP |
| en-US | vi-VN, en-US | Thiếu ja-JP |
| ja-JP | vi-VN, en-US, ja-JP | Chỉ trang mới biết trang mới |

Trang ja-JP khai báo các URL cũ nhưng các trang cũ không trỏ ngược lại ja-JP. Đây là lỗi reciprocal. Việc chỉ thêm alternate ở trang mới không hoàn tất cụm.

Khi ra mắt locale mới, quy trình phải cập nhật toàn bộ thành viên hiện có trong cụm:

1. Xác nhận trang dịch ja-JP đã sẵn sàng và có URL production.
2. Thêm ja-JP vào tập alternate của vi-VN và en-US.
3. Kiểm tra lại self-reference và return link của cả ba trang.
4. Thêm URL và alternate vào sitemap theo đúng cấu trúc.
5. Crawl lại cụm và kiểm tra không còn URL staging hoặc noindex.

Nếu một nội dung chưa được dịch, không thêm URL giả hoặc trỏ tới trang chủ ja-JP chỉ để hoàn thành số lượng alternate. Có thể để trang đó chưa có phiên bản tương ứng và bổ sung sau khi nội dung sẵn sàng.

## 17. Quản lý URL khi nội dung thay đổi hoặc bị gỡ

Quan hệ locale thường bị lỗi sau các thay đổi nội dung:

### Đổi slug

Khi URL đổi, cập nhật đồng thời canonical, hreflang, sitemap, internal links và redirect từ URL cũ. Không để alternate tiếp tục trỏ URL cũ đã redirect.

### Gỡ một bản dịch

Nếu bản dịch bị gỡ, xóa URL đó khỏi tập hreflang của tất cả phiên bản còn lại. Xử lý URL cũ bằng 404/410 hoặc redirect tới nội dung tương đương nếu có. Không giữ URL đã xóa trong sitemap.

### Tạm ẩn nội dung

Nếu URL tạm thời không công khai, xác định có cần giữ index hay không. Không khai báo một URL noindex hoặc cần đăng nhập là alternate hợp lệ cho trang public. Cập nhật sitemap và hreflang theo trạng thái thật.

### Thay đổi locale hoặc chiến lược URL

Nếu chuyển từ subdomain sang subdirectory hoặc thay domain theo thị trường, chuẩn bị URL mapping mới, redirect 1:1, canonical và hreflang mới. Giữ redirect từ URL cũ tới URL tương ứng cùng nội dung/locale, không đưa tất cả URL cũ về homepage.

### Trang không còn bản dịch tương ứng

Không tự động canonical về ngôn ngữ khác nếu trang vẫn có giá trị riêng và được giữ lại. Nếu nội dung không còn phục vụ người dùng hoặc đã được hợp nhất, xử lý bằng redirect/noindex/gỡ theo mục đích trang; sau đó cập nhật cụm hreflang.

## 18. Bộ hồ sơ nghiệm thu cần bàn giao

Một dự án chỉ dễ duy trì sau go-live khi nhóm vận hành nhận được bản đồ URL, kết quả kiểm tra và quy tắc cập nhật. Không chỉ bàn giao một file crawler hoặc một ảnh chụp Search Console.

### Thành phần bắt buộc

1. **Locale register:** ngôn ngữ, khu vực, mã hreflang, người phụ trách và trạng thái.
2. **URL mapping:** Content ID, URL từng locale, canonical dự kiến, trạng thái index và URL thay thế.
3. **Hreflang cluster report:** thành viên mỗi cụm, self-reference, reciprocal links, mã locale và URL lỗi.
4. **Canonical report:** declared canonical, Google-selected canonical nếu đã có dữ liệu, redirect và canonical conflict.
5. **Sitemap report:** sitemap index, sitemap con, số URL, XML validation, canonical parity và alternate parity.
6. **Crawl export:** HTTP status, final URL, robots, indexability, canonical, hreflang, internal links và sitemap inclusion.
7. **Issue log:** mã lỗi, URL, expected/actual, mức độ, owner, hạn sửa, trạng thái và bằng chứng retest.
8. **Release record:** ngày triển khai, commit/build ID, người phê duyệt, phạm vi locale và kế hoạch rollback.
9. **Post-launch monitoring:** URL mẫu, lịch kiểm tra Search Console, log, hiệu suất theo locale và người chịu trách nhiệm.

### Mẫu issue log

| Issue ID | Content ID | Locale | URL | Error code | Expected | Actual | Severity | Owner | Due date | Retest |
|---|---|---|---|---|---|---|---|---|---|---|
| INT-001 | product-001 | en-US | /us/products/a | HREFLANG_MISSING_RETURN | Có return link vi-VN | Thiếu vi-VN | High | SEO dev |  | Pending |
| INT-002 | product-001 | en-GB | /uk/products/a | CANONICAL_CROSS_LOCALE | Canonical theo chiến lược locale | Canonical sang en-US | Critical | Developer |  | Pending |

Các URL trong bảng trên là ví dụ minh họa. Trong issue log thực tế, dùng URL đầy đủ và kèm bằng chứng HTML/XML hoặc kết quả crawl.

### Mẫu biên bản nghiệm thu

~~~text
Tên dự án:
Website / domain:
Ngày nghiệm thu:
Locale được triển khai:
Số Content ID trong phạm vi:
Số URL dự kiến:
Số URL đã crawl:
Phương thức hreflang:
Sitemap index:
Quy tắc canonical:
Tổng cụm hreflang:
Cụm PASS:
Cụm FAIL:
Lỗi Critical còn mở:
Lỗi High còn mở:
Kết quả sitemap validation:
Kết quả URL Inspection mẫu:
Kết quả kiểm tra nội dung locale:
Commit / deployment ID:
Người kiểm tra:
Người phê duyệt:
Quyết định: PASS / FAIL / BLOCKED / ACCEPTED WITH ACTIONS
Điều kiện còn lại:
Ngày kiểm tra sau go-live:
~~~

## 19. Điều kiện go-live và rollback

Không triển khai đồng loạt khi các tín hiệu quan trọng còn mâu thuẫn.

### Điều kiện tối thiểu trước go-live

- URL mapping được chủ dự án và người phụ trách locale xác nhận.
- Các trang cần index trả 200, không bị chặn crawl và không có noindex ngoài dự kiến.
- Canonical nhất quán với URL mapping, không có canonical chéo locale ngoài chiến lược đã phê duyệt.
- Hreflang có mã hợp lệ, URL tuyệt đối, self-reference và return links.
- Sitemap hợp lệ, chỉ liệt kê URL chuẩn đủ điều kiện và có alternate set đúng nếu dùng sitemap hreflang.
- Không còn URL staging, preview hoặc host thử nghiệm trong production.
- Internal links và language switcher trỏ tới URL phù hợp.
- Các lỗi Critical đã được xử lý và retest.
- Có kế hoạch theo dõi, owner và phương án rollback.

### Khi cần rollback

Rollback hoặc tạm dừng phát hành nếu:

- Template tạo canonical/hreflang sai hàng loạt.
- URL locale bị redirect nhầm hoặc trả lỗi diện rộng.
- Production bị noindex hoặc robots block ngoài dự kiến.
- Sitemap bị lỗi khiến toàn bộ sitemap index không thể đọc.
- URL mapping sai làm người dùng bị đưa tới thị trường hoặc chính sách không phù hợp.

Rollback cần khôi phục phiên bản cấu hình ổn định gần nhất, kiểm tra lại HTML/XML và ghi rõ các URL đã thay đổi. Không xóa redirect hoặc dữ liệu cũ trước khi xác nhận đường đi mới hoạt động.

### Triển khai theo đợt

Với website lớn, có thể triển khai theo một nhóm locale hoặc một nhóm template trước. Chọn mẫu đại diện, crawl và kiểm tra Search Console, sau đó mới mở rộng. Mọi đợt phải dùng cùng quy tắc URL mapping và validator để tránh tạo các cụm locale khác nhau ngoài ý muốn.

## 20. Checklist nghiệm thu cuối cùng

### URL mapping và nội dung

- [ ] Danh sách locale, mã ngôn ngữ và mã khu vực đã được xác nhận.
- [ ] Mỗi Content ID chỉ nhóm các URL thực sự tương ứng.
- [ ] Không thêm URL chưa tồn tại hoặc trang draft vào cụm.
- [ ] Nội dung chính được dịch/địa phương hóa và phù hợp thị trường.
- [ ] Bộ chọn ngôn ngữ dẫn tới trang tương ứng, không chỉ dẫn về homepage.
- [ ] Người dùng vẫn có thể chọn locale khác khi hệ thống gợi ý chuyển vùng.

### Hreflang

- [ ] Mã locale hợp lệ và khớp nội dung.
- [ ] URL alternate là URL tuyệt đối, đúng HTTPS và host.
- [ ] Mỗi trang có self-reference.
- [ ] Mỗi alternate có return link.
- [ ] Tập alternate của các trang trong cụm nhất quán.
- [ ] x-default được dùng đúng mục đích nếu có.
- [ ] Không có URL redirect, lỗi, noindex hoặc blocked trong cụm cần index.
- [ ] HTML/HTTP/sitemap không khai báo các tập alternate mâu thuẫn.

### Canonical

- [ ] Mỗi URL có canonical theo chiến lược cùng ngôn ngữ/khu vực.
- [ ] Trang dịch đầy đủ không canonical về ngôn ngữ gốc chỉ vì là bản dịch.
- [ ] Biến thể khu vực cùng ngôn ngữ đã được đánh giá mức độ trùng lặp.
- [ ] Canonical không trỏ tới URL redirect, lỗi, noindex hoặc staging.
- [ ] HTML, HTTP header, sitemap và internal links nhất quán.
- [ ] Google-selected canonical được kiểm tra trên mẫu sau crawl.

### Sitemap

- [ ] XML hợp lệ, UTF-8 và namespace XHTML chính xác nếu dùng hreflang sitemap.
- [ ] Mỗi URL có loc tuyệt đối.
- [ ] Mỗi URL có đủ alternate, bao gồm chính nó.
- [ ] Chỉ liệt kê URL canonical đủ điều kiện index.
- [ ] Không có URL noindex, redirect, 4xx/5xx hoặc staging.
- [ ] lastmod phản ánh cập nhật có ý nghĩa.
- [ ] Sitemap index, sitemap con và robots.txt hoạt động.
- [ ] Kích thước và số URL nằm trong giới hạn.

### Release và theo dõi

- [ ] Crawl toàn bộ phạm vi đã hoàn tất.
- [ ] Các lỗi Critical đã được đóng và retest.
- [ ] Issue log và biên bản nghiệm thu có owner.
- [ ] Deployment ID và kế hoạch rollback đã lưu.
- [ ] Sitemap đã được gửi và trạng thái xử lý được theo dõi.
- [ ] URL Inspection được chạy trên mẫu đại diện từng locale.
- [ ] Có lịch kiểm tra log, indexability và hiệu suất theo thị trường.

## 21. Những lỗi thường gặp khi nghiệm thu

1. **Chỉ kiểm tra một trang trong mỗi ngôn ngữ.** Lỗi có thể nằm ở template, loại trang hoặc cụm nội dung cụ thể.
2. **Chỉ kiểm tra có thẻ hreflang hay không.** Cần kiểm tra mã, URL đích, self-reference và return links.
3. **Khai báo alternate một chiều.** Google có thể bỏ qua các annotation không có liên kết hai chiều.
4. **Dùng mã quốc gia thay cho mã ngôn ngữ.** Hreflang cần mã ngôn ngữ và có thể thêm vùng.
5. **Dùng x-default như một mã ngôn ngữ.** x-default là phương án mặc định, không phải locale cụ thể.
6. **Canonical mọi bản dịch về ngôn ngữ gốc.** Làm mất tín hiệu về URL chuẩn riêng của ngôn ngữ đã dịch.
7. **Giữ canonical chéo locale cho trang có nội dung địa phương riêng.** Cần đánh giá mục đích và mức độ trùng lặp trước khi chọn canonical.
8. **Đưa URL redirect vào hreflang hoặc sitemap.** Luôn dùng URL chuẩn cuối cùng.
9. **Đưa URL noindex hoặc bị robots chặn vào cụm.** Trang không đủ điều kiện làm alternate có thể gây tín hiệu không nhất quán.
10. **Chỉ cập nhật locale mới trên trang mới.** Phải cập nhật return links ở các trang cũ.
11. **Dùng HTML, HTTP và sitemap với ba tập alternate khác nhau.** Chọn phương thức chính hoặc đồng bộ tuyệt đối.
12. **Coi sitemap là lệnh index.** Sitemap chỉ là tín hiệu khám phá và canonical bổ trợ.
13. **Không kiểm tra Google-selected canonical.** Google có thể chọn khác với khai báo của website.
14. **Cho staging được crawl.** Có thể làm lộ bản thử nghiệm và gây trùng lặp.
15. **Tự động redirect người dùng theo IP mà không có lựa chọn.** Có thể cản trở người dùng và crawler truy cập locale khác.
16. **Nghiệm thu kỹ thuật nhưng bỏ qua chất lượng bản địa hóa.** URL và hreflang đúng không bảo đảm giá, chính sách hoặc nội dung phù hợp thị trường.

## 22. Tài liệu tham khảo

- [Tell Google about localized versions of your page — Google Search Central](https://developers.google.com/search/docs/specialty/international/localized-versions): phương thức HTML, HTTP header, sitemap; self-reference, reciprocal links, URL tuyệt đối, x-default và các ví dụ.
- [What is URL canonicalization — Google Search Central](https://developers.google.com/search/docs/crawling-indexing/canonicalization): cách Google nhóm nội dung trùng lặp, khác biệt giữa phiên bản ngôn ngữ và biến thể khu vực.
- [How to specify a canonical URL with rel="canonical" and other methods — Google Search Central](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): self-referential canonical, canonical cùng ngôn ngữ với hreflang, các tín hiệu canonical và best practices.
- [Build and submit a sitemap — Google Search Central](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): giới hạn sitemap, URL tuyệt đối, UTF-8, lastmod và quy tắc chọn canonical URL.
- [Managing multi-regional and multilingual sites — Google Search Central](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites): cách thiết kế website đa ngôn ngữ/đa khu vực và xử lý nội dung tương tự giữa các URL.

---

**Nguyên tắc nghiệm thu:** Mỗi URL phải có vai trò rõ trong bản đồ locale. Hreflang cần self-reference và quan hệ hai chiều; canonical phải phù hợp ngôn ngữ/khu vực; sitemap chỉ liệt kê URL chuẩn đủ điều kiện. Chỉ ký nghiệm thu khi các tín hiệu này nhất quán trên toàn bộ cụm và đã có bằng chứng crawl, XML validation cùng kế hoạch theo dõi sau go-live.
