# Thiết kế breadcrumb và mối liên hệ giữa các tầng nội dung

Breadcrumb (đường dẫn điều hướng phân cấp) cho người dùng biết họ đang ở đâu trong cấu trúc website và có thể quay lại những tầng nội dung phía trên. Một breadcrumb được thiết kế tốt thể hiện mối quan hệ giữa trang hiện tại với chuyên mục cha, chuyên mục cấp cao hơn và trang chủ. Nó cũng tạo ra các liên kết nội bộ có ngữ cảnh, giúp người dùng khám phá nội dung và hỗ trợ công cụ tìm kiếm hiểu cấu trúc website.

Breadcrumb chỉ là một phần của kiến trúc thông tin. Để các tầng nội dung liên hệ với nhau rõ ràng, website cần có taxonomy hợp lý, trang chuyên mục có vai trò cụ thể, liên kết giữa trang cha và trang con, liên kết giữa các trang cùng cấp và những liên kết ngữ cảnh giữa các chủ đề liên quan. Không nên chỉ thêm một thanh breadcrumb rồi xem như đã hoàn thành kiến trúc website.

Trong SEO Fundamentals, cấu trúc này hỗ trợ khả năng khám phá URL, thu thập dữ liệu, hiểu mối quan hệ nội dung và tạo trải nghiệm điều hướng nhất quán. Giá trị chính của breadcrumb đến từ việc giúp người dùng định vị và di chuyển thuận tiện; dữ liệu có cấu trúc có thể bổ sung cách diễn giải cho công cụ tìm kiếm nhưng không bảo đảm một kiểu hiển thị cụ thể trên SERP.

## 1. Breadcrumb là gì và giải quyết vấn đề nào?

Breadcrumb là một chuỗi điều hướng thể hiện vị trí của trang hiện tại trong hệ thống phân cấp nội dung. Mỗi mục trước trang hiện tại thường là một liên kết đến trang ở tầng cao hơn.

Ví dụ, người đọc đang xem bài về breadcrumb trong một website kiến thức SEO có thể thấy:

```text
Trang chủ > SEO > Kiến trúc website > Thiết kế breadcrumb và mối liên hệ giữa các tầng nội dung
```

Chuỗi này giúp người đọc hiểu bài viết thuộc chủ đề SEO, nằm trong khu vực kiến trúc website và có thể quay lại trang kiến trúc website hoặc trang SEO tổng quan.

### 1.1. Ba lợi ích chính

**Định vị:** người dùng nhận biết vị trí hiện tại trong website, nhất là khi họ đi thẳng từ công cụ tìm kiếm đến một bài viết sâu hoặc trang sản phẩm.

**Điều hướng:** người dùng có thể quay lại chuyên mục cha hoặc tầng nội dung rộng hơn mà không phải dùng nút Back nhiều lần hay mở lại menu chính.

**Thể hiện cấu trúc:** các liên kết trong breadcrumb biểu diễn quan hệ phân cấp giữa trang hiện tại và các trang tổ tiên. Chúng bổ sung ngữ cảnh cho người dùng và tạo thêm đường dẫn nội bộ có thể khám phá.

### 1.2. Breadcrumb không phải là gì?

- Không phải menu điều hướng chính của toàn website.
- Không phải sơ đồ website (XML sitemap hoặc HTML sitemap).
- Không phải lịch sử các trang mà người dùng vừa truy cập.
- Không phải thanh phân trang (pagination).
- Không phải danh sách mọi chủ đề hoặc thẻ (tag) gắn với bài viết.
- Không phải cơ chế thay thế liên kết nội bộ trong nội dung.

Breadcrumb nên thể hiện một đường đi phân cấp ổn định và có ý nghĩa. Nó không nên thay đổi chỉ vì người dùng đã đến trang từ một đường dẫn khác hoặc vừa xem một trang khác trong phiên truy cập.

## 2. Phân biệt cấu trúc nội dung, URL và điều hướng

Ba lớp này có liên quan nhưng không nhất thiết giống hệt nhau:

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Cấu trúc nội dung (taxonomy/information architecture) | Trang thuộc chủ đề hoặc nhóm nào? Quan hệ cha-con là gì? | SEO → Kiến trúc website → Breadcrumb. |
| Cấu trúc URL | Địa chỉ kỹ thuật của trang là gì? | `/seo/website-architecture/breadcrumb/`. |
| Điều hướng (navigation) | Người dùng có thể đi đến trang bằng những menu và liên kết nào? | Menu SEO, trang chuyên mục, liên kết trong bài và breadcrumb. |

Một website có thể dùng URL phẳng như `/guides/breadcrumb-design/` nhưng vẫn có taxonomy và breadcrumb thể hiện đường dẫn “Trang chủ > SEO > Kiến trúc website”. Ngược lại, URL có nhiều đoạn không tự chứng minh cấu trúc nội dung hợp lý nếu các tầng đó không có vai trò thực tế.

Không bắt buộc mọi website phải đưa toàn bộ chuyên mục vào URL. Điều quan trọng là URL ổn định, có thể truy cập và nhất quán với cách website quản lý nội dung. Nếu thay đổi cấu trúc URL, cần đánh giá chuyển hướng, canonical, sitemap và liên kết nội bộ.

## 3. Thiết kế các tầng nội dung

Trước khi viết breadcrumb, cần xác định các tầng nội dung và vai trò của từng tầng. Một mô hình phổ biến gồm trang chủ, khu vực chủ đề, chuyên mục, chuyên mục con và trang nội dung chi tiết.

### 3.1. Ví dụ cấu trúc phân cấp

```mermaid
flowchart TD
    H[Trang chủ]
    H --> S[SEO]
    S --> A[Kiến trúc website]
    S --> K[Nghiên cứu từ khóa]
    S --> C[Chất lượng nội dung]
    A --> B[Breadcrumb]
    A --> U[URL và cấu trúc thư mục]
    A --> L[Liên kết nội bộ]
    B --> B1[Thiết kế breadcrumb]
    B --> B2[Structured data BreadcrumbList]
```

Trong sơ đồ này:

- **Trang chủ** là điểm vào rộng nhất, giới thiệu các khu vực chính.
- **Khu vực SEO** gom những nhóm nội dung thuộc lĩnh vực SEO.
- **Chuyên mục Kiến trúc website** giới thiệu và liên kết đến các chủ đề về cấu trúc trang, URL, điều hướng và liên kết.
- **Trang chủ đề Breadcrumb** giải thích một khái niệm hoặc nhóm kiến thức cụ thể.
- **Trang bài học chi tiết** có thể là bài hiện tại hoặc một bài chuyên sâu nằm dưới trang chủ đề.

Không phải website nào cũng cần nhiều tầng như vậy. Một website nhỏ có thể chỉ cần trang chủ, một vài chuyên mục và các trang chi tiết. Tạo thêm tầng chỉ có ích khi tầng đó có đủ nội dung, có mục đích phân loại rõ và giúp người dùng lựa chọn.

### 3.2. Vai trò của từng tầng

| Tầng | Vai trò | Nội dung nên có |
| --- | --- | --- |
| Trang chủ | Giới thiệu tổ chức hoặc phạm vi website, dẫn đến các khu vực chính | Thông điệp chính, điều hướng, nhóm sản phẩm hoặc chủ đề quan trọng. |
| Trang khu vực/chủ đề lớn | Giới thiệu một lĩnh vực hoặc nhóm nhu cầu | Tóm tắt phạm vi, các chuyên mục chính và đường dẫn nổi bật. |
| Trang chuyên mục | Tổ chức các nội dung cùng chủ đề hoặc cùng loại | Mô tả chuyên mục, phân nhóm con, bài nổi bật và liên kết đến nội dung liên quan. |
| Trang chuyên mục con | Thu hẹp chủ đề để người dùng tìm đúng nhóm nội dung | Mô tả phạm vi hẹp, các bài hoặc tài nguyên thuộc nhóm. |
| Trang chi tiết | Giải quyết một câu hỏi, tác vụ hoặc nhu cầu cụ thể | Câu trả lời đầy đủ, bằng chứng, ví dụ, liên kết đến cha và nội dung liên quan. |

Trang chuyên mục không nên chỉ là một danh sách liên kết không có ngữ cảnh. Nếu một chuyên mục có nhiều nội dung, hãy giúp người dùng hiểu phạm vi của nó, phân biệt các nhánh và chọn nội dung tiếp theo.

### 3.3. Phân cấp không đồng nghĩa với độ sâu vô hạn

Mỗi tầng bổ sung tạo thêm một bước định vị và bảo trì. Cấu trúc quá sâu khiến người dùng khó tìm nội dung, các trang cha có thể trở nên rỗng và đường dẫn nội bộ đến trang quan trọng bị kéo dài.

Hãy cân nhắc:

- Một tầng mới có giúp phân biệt nhóm nhu cầu hoặc loại nội dung không?
- Có đủ nội dung và giá trị để tạo trang cha riêng không?
- Người dùng có hiểu tên chuyên mục mà không cần biết thuật ngữ nội bộ không?
- Có thể đặt nội dung ở tầng hiện tại và dùng bộ lọc hoặc nhóm liên kết rõ ràng không?
- Các trang quan trọng có đường đi hợp lý từ trang chủ hoặc khu vực chính không?

Không có một số tầng tối đa phù hợp với mọi website. Hãy thiết kế dựa trên lượng nội dung, hành trình người dùng, khả năng quản trị và cách crawler khám phá URL.

## 4. Breadcrumb phản ánh đường dẫn cha-con như thế nào?

Breadcrumb thường hiển thị các trang tổ tiên từ rộng đến hẹp, kết thúc ở trang hiện tại. Ví dụ:

```text
Trang chủ > SEO > Kiến trúc website > Thiết kế breadcrumb
```

Mỗi mục có vai trò rõ:

1. **Trang chủ:** đưa người dùng về điểm vào chính.
2. **SEO:** đưa người dùng đến khu vực tổng quan của chủ đề.
3. **Kiến trúc website:** đưa người dùng đến chuyên mục cha trực tiếp.
4. **Thiết kế breadcrumb:** cho biết trang hiện tại; thường hiển thị dưới dạng văn bản thay vì liên kết đến chính nó.

### 4.1. Nguyên tắc chọn các mục breadcrumb

- Chọn các tầng có quan hệ phân cấp thực sự với trang hiện tại.
- Dùng tên ngắn, rõ và quen thuộc với người dùng.
- Mỗi mục cha nên dẫn đến trang có nội dung và vai trò tương ứng.
- Thứ tự đi từ tầng rộng đến tầng cụ thể.
- Mục cuối cùng nhận diện trang hiện tại.
- Không đưa mọi tag, bộ lọc hoặc từ khóa vào breadcrumb.
- Giữ đường dẫn ổn định giữa các lần truy cập, trừ khi taxonomy được thay đổi có chủ đích.

Không nên thêm các mục chỉ để làm breadcrumb dài hơn hoặc chèn từ khóa. Nếu một chuyên mục cha không có nội dung hữu ích, cần xem lại taxonomy thay vì tạo liên kết đến một trang rỗng.

### 4.2. Có cần hiển thị breadcrumb trên trang chủ không?

Trang chủ thường là điểm bắt đầu của cấu trúc nên không có tầng cha để thể hiện. Nhiều website không hiển thị breadcrumb trên trang chủ. Với các trang sâu, breadcrumb hữu ích hơn vì người dùng có thể đến trực tiếp từ SERP hoặc một liên kết bên ngoài.

### 4.3. Trang có nhiều chuyên mục cha

Một bài viết có thể liên quan đến nhiều chuyên mục. Ví dụ bài “Tối ưu liên kết nội bộ cho trang sản phẩm” vừa thuộc “Kiến trúc website” vừa liên quan đến “SEO thương mại điện tử”. Nếu hiển thị tất cả các nhánh trong một breadcrumb, đường dẫn sẽ dài và khó hiểu.

Nên chọn một đường dẫn chính ổn định dựa trên cách tổ chức nội dung và hành trình phổ biến. Các chuyên mục khác có thể liên kết đến bài qua danh sách nội dung liên quan hoặc liên kết ngữ cảnh. Một URL chuẩn (canonical URL) nên được duy trì cho cùng một nội dung, tránh tạo nhiều URL chỉ để thể hiện các đường phân loại khác nhau.

Nếu website cần thay đổi chuyên mục chính, hãy cập nhật breadcrumb và các liên kết liên quan nhất quán. Đừng chọn đường dẫn breadcrumb theo trang người dùng vừa xem vì kết quả sẽ thay đổi theo phiên và khó duy trì một cấu trúc ổn định.

## 5. Mối liên hệ giữa trang cha, trang con và trang cùng cấp

Breadcrumb thể hiện một đường đi phân cấp. Nhưng website cần nhiều kiểu quan hệ để người dùng khám phá đầy đủ chủ đề.

### 5.1. Quan hệ cha-con (parent-child)

Trang cha giới thiệu phạm vi lớn hơn và dẫn đến các trang con. Trang con giải quyết một phần cụ thể và cung cấp đường quay lại trang cha qua breadcrumb hoặc liên kết nội dung.

Ví dụ:

- Trang cha “Kiến trúc website” giới thiệu taxonomy, URL, điều hướng và liên kết nội bộ.
- Trang con “Thiết kế breadcrumb” hướng dẫn xây dựng đường dẫn điều hướng phân cấp.
- Trang con “Thiết kế URL” giải thích cách đặt và quản lý địa chỉ.
- Trang con “Liên kết nội bộ” trình bày cách kết nối các nội dung.

Trang cha nên cung cấp cái nhìn tổng quan và đường đi đến các nhánh. Trang con không nên chỉ lặp lại toàn bộ nội dung của trang cha; nó cần có phạm vi và giá trị riêng.

### 5.2. Quan hệ giữa các trang cùng cấp (sibling)

Các trang cùng cấp thường thuộc cùng một chuyên mục cha nhưng trả lời các câu hỏi khác nhau. Liên kết giữa chúng hữu ích khi có quan hệ ngữ nghĩa hoặc người đọc thường cần xem tiếp nội dung kia.

Ví dụ, người đọc về breadcrumb có thể cần tìm hiểu thêm về menu điều hướng, taxonomy hoặc liên kết nội bộ. Có thể tạo khu vực “Chủ đề liên quan” hoặc đặt liên kết trong đoạn giải thích phù hợp.

Không cần liên kết tất cả trang cùng cấp với nhau. Một chuyên mục có hàng trăm bài sẽ trở nên rối nếu mọi trang đều liên kết chéo. Chọn liên kết dựa trên mối quan hệ nội dung và bước tiếp theo có ích.

### 5.3. Quan hệ ngữ cảnh giữa các nhánh khác nhau

Một số nội dung liên quan nhưng không nằm trên cùng một đường phân cấp. Ví dụ bài về cấu trúc breadcrumb có thể liên kết đến bài về dữ liệu có cấu trúc, dù hai bài thuộc hai nhánh chuyên mục khác nhau.

Những liên kết ngữ cảnh này tạo nên đồ thị nội dung (content graph) bên cạnh cây phân cấp (taxonomy tree). Cây phân cấp giúp phân loại; đồ thị liên kết giúp kết nối những nội dung liên quan theo nhu cầu thực tế.

```mermaid
flowchart TD
    H[Trang chủ] --> S[SEO]
    S --> A[Kiến trúc website]
    S --> D[Dữ liệu có cấu trúc]
    A --> B[Breadcrumb]
    A --> N[Điều hướng]
    A --> I[Liên kết nội bộ]
    D --> J[Schema BreadcrumbList]
    B -. liên kết ngữ cảnh .-> J
    B --> N
    B --> I
```

Trong sơ đồ, breadcrumb là một trang con của “Kiến trúc website”, còn bài Schema BreadcrumbList nằm trong nhánh “Dữ liệu có cấu trúc”. Liên kết ngữ cảnh giữa hai trang giúp người đọc chuyển đến chủ đề liên quan mà không làm thay đổi vị trí phân cấp chính của trang.

### 5.4. Vai trò của trang hub hoặc pillar page

Với một chủ đề rộng, có thể dùng trang hub (trang trung tâm) hoặc pillar page để giới thiệu các nhánh và liên kết đến nội dung chuyên sâu. Trang hub cần có nội dung tổng quan thực sự, giúp người dùng hiểu phạm vi và chọn nhánh phù hợp.

Một trang hub hữu ích thường có:

- Mô tả ngắn về chủ đề và đối tượng phù hợp.
- Các nhóm nội dung con được phân loại rõ.
- Tóm tắt ngắn cho từng nhánh, không chỉ liệt kê tiêu đề.
- Liên kết đến bài chuyên sâu, tài liệu và công cụ có liên quan.
- Đường quay lại các tầng rộng hơn.
- Quy trình cập nhật khi nội dung con thay đổi hoặc được bổ sung.

Không nên tạo trang hub chỉ để gom liên kết hoặc nhắm một từ khóa rộng. Nó cần giúp người dùng định hướng và cung cấp giá trị độc lập.

## 6. Thiết kế breadcrumb dễ dùng và dễ tiếp cận

Breadcrumb là thành phần điều hướng nên cần hoạt động tốt bằng bàn phím, trình đọc màn hình và trên màn hình nhỏ.

### 6.1. Cấu trúc hiển thị

Một số nguyên tắc giao diện:

- Đặt breadcrumb ở vị trí dễ nhận biết, thường gần đầu nội dung và sau phần điều hướng chính.
- Dùng dấu phân cách nhất quán như `>` hoặc `/`; dấu phân cách chỉ mang tính trình bày.
- Giữ tên mục ngắn để tránh chiếm quá nhiều chiều ngang.
- Cho phép cuộn ngang hoặc xử lý gọn trên màn hình nhỏ nếu chuỗi dài.
- Đảm bảo độ tương phản và kích thước chữ đủ đọc.
- Tránh để breadcrumb chồng lấn với tiêu đề hoặc menu trên thiết bị di động.

Không nên cắt mất mục cuối hoặc khiến người dùng không biết trang hiện tại là gì. Nếu phải rút gọn trên màn hình nhỏ, hãy giữ cách nhận diện vị trí và khả năng truy cập các tầng quan trọng.

### 6.2. Ngữ nghĩa và khả năng truy cập

Nên dùng phần tử điều hướng có nhãn và danh sách có thứ tự. Ví dụ HTML:

```html
<nav aria-label="Breadcrumb">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/seo/">SEO</a></li>
    <li><a href="/seo/website-architecture/">Kiến trúc website</a></li>
    <li aria-current="page">
      Thiết kế breadcrumb và mối liên hệ giữa các tầng nội dung
    </li>
  </ol>
</nav>
```

Trong ví dụ:

- `nav` xác định đây là một khu vực điều hướng.
- `aria-label="Breadcrumb"` cung cấp tên dễ nhận biết cho công nghệ hỗ trợ.
- `ol` thể hiện thứ tự các tầng.
- Các tầng cha là liên kết có thể thao tác bằng bàn phím.
- `aria-current="page"` đánh dấu mục hiện tại.

Không nên dùng chỉ một chuỗi văn bản không có cấu trúc hoặc các `div` có sự kiện nhấp thay cho liên kết. Người dùng cần có thể điều hướng bằng bàn phím và hiểu được mục tiêu của từng liên kết.

### 6.3. Văn bản liên kết

Tên mỗi mục nên phản ánh đúng trang đích. Ví dụ “Kiến trúc website” rõ hơn “Danh mục 3” hoặc “Xem thêm”. Tránh dùng cùng một nhãn chung cho nhiều trang cha khác nhau nếu điều đó gây nhầm lẫn.

Không cần nhồi từ khóa vào tên breadcrumb. Tên gọi nên tự nhiên, ngắn và nhất quán với tiêu đề trang cha, menu và nội dung website.

## 7. Dữ liệu có cấu trúc BreadcrumbList

Ngoài breadcrumb hiển thị, website có thể khai báo dữ liệu có cấu trúc theo Schema.org bằng kiểu `BreadcrumbList`. Dữ liệu này mô tả chuỗi mục điều hướng và vị trí của từng mục.

### 7.1. Các thuộc tính cơ bản

Một `BreadcrumbList` thường chứa các `ListItem` trong `itemListElement`. Mỗi mục có:

- `@type`: `ListItem`.
- `position`: vị trí theo thứ tự, bắt đầu từ 1.
- `name`: tên hiển thị của mục.
- `item`: URL của trang tương ứng; với mục cuối cùng, một số cách triển khai có thể bỏ thuộc tính này nếu đó là trang hiện tại.

Ví dụ JSON-LD cho trang bài học hiện tại:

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
      "item": "https://example.com/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "SEO",
      "item": "https://example.com/seo/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Kiến trúc website",
      "item": "https://example.com/seo/website-architecture/"
    },
    {
      "@type": "ListItem",
      "position": 4,
      "name": "Thiết kế breadcrumb và mối liên hệ giữa các tầng nội dung",
      "item": "https://example.com/seo/website-architecture/breadcrumb/"
    }
  ]
}
</script>
```

`example.com` và các URL trong ví dụ là địa chỉ minh họa. Khi triển khai, thay bằng URL chuẩn thực tế của website. Vị trí phải tăng tuần tự và thứ tự trong dữ liệu có cấu trúc cần khớp với breadcrumb mà người dùng nhìn thấy.

### 7.2. Dữ liệu có cấu trúc phải khớp nội dung hiển thị

Không nên khai báo một đường dẫn trong JSON-LD nhưng hiển thị một đường dẫn khác. Tên mục, thứ tự và URL cần phản ánh breadcrumb thực tế. Không thêm chuyên mục ẩn, từ khóa hoặc trang không liên quan chỉ để mở rộng dữ liệu.

JSON-LD giúp máy đọc dữ liệu có cấu trúc; nó không thay thế các liên kết HTML hiển thị. Nếu chỉ có JSON-LD mà người dùng không có breadcrumb để sử dụng, website đã bỏ lỡ lợi ích điều hướng chính.

### 7.3. Rich result không được bảo đảm

Khai báo `BreadcrumbList` hợp lệ giúp công cụ tìm kiếm hiểu dữ liệu được cung cấp và có thể đủ điều kiện cho một kiểu hiển thị breadcrumb trên kết quả tìm kiếm. Tuy nhiên, công cụ tìm kiếm quyết định có hiển thị tính năng đó hay không. Đánh dấu hợp lệ không bảo đảm rich result xuất hiện, không bảo đảm thứ hạng và không thay thế chất lượng nội dung.

Sau khi triển khai, kiểm tra cú pháp JSON-LD, các URL, thứ tự mục và sự nhất quán với breadcrumb hiển thị. Có thể dùng công cụ kiểm tra dữ liệu có cấu trúc của nhà cung cấp tìm kiếm để phát hiện lỗi và cảnh báo.

## 8. Xử lý các trường hợp đặc biệt

### 8.1. Sản phẩm thuộc nhiều danh mục

Một sản phẩm có thể được liệt kê trong nhiều danh mục. Ví dụ máy lọc nước có thể thuộc “Thiết bị gia đình”, “Thiết bị lọc nước” và “Sản phẩm tiết kiệm năng lượng”. Nếu breadcrumb thay đổi theo bộ lọc hoặc đường đi của phiên truy cập, người dùng có thể nhìn thấy các đường dẫn không nhất quán cho cùng một URL.

Hãy chọn một danh mục chính ổn định làm đường dẫn breadcrumb mặc định. Các danh mục khác có thể liên kết đến cùng trang sản phẩm. Nếu hệ thống thực sự có các trang đích khác nhau với nội dung và URL khác nhau, cần quản lý canonical và vai trò từng trang rõ ràng.

### 8.2. Bộ lọc, tham số và phân trang

Các trang lọc như màu sắc, kích thước, giá hoặc thương hiệu không phải lúc nào cũng là tầng taxonomy. Không nên đưa mọi lựa chọn bộ lọc vào breadcrumb nếu chúng tạo ra chuỗi dài hoặc URL không có giá trị nội dung riêng.

Phân trang cũng là một cơ chế khác. Trang 2 của danh sách không nhất thiết là một tầng phân cấp nội dung mới; hãy thiết kế điều hướng phân trang riêng và giữ breadcrumb thể hiện chuyên mục chứa danh sách.

### 8.3. Trang tìm kiếm nội bộ

Kết quả tìm kiếm nội bộ thường được tạo theo truy vấn người dùng và không phải chuyên mục cố định. Breadcrumb của trang này có thể chỉ thể hiện khu vực website hoặc không cần dùng cấu trúc chuyên mục sâu. Không đưa mọi cụm từ người dùng nhập thành mục breadcrumb.

### 8.4. Bài viết mới hoặc chưa có chuyên mục cha

Trước khi xuất bản, xác định bài thuộc nhóm chủ đề nào và trang nào sẽ dẫn đến nó. Nếu nội dung thực sự độc lập, có thể đặt dưới khu vực rộng hơn thay vì tạo chuyên mục mới chỉ cho một bài. Đảm bảo bài vẫn có đường dẫn nội bộ từ một trang có thể khám phá.

### 8.5. Website đa ngôn ngữ hoặc đa thị trường

Tên breadcrumb cần được bản địa hóa theo ngôn ngữ của phiên bản trang. Mỗi phiên bản nên có đường dẫn đến các trang cha tương ứng trong cùng thị trường/ngôn ngữ. Không nên hiển thị breadcrumb tiếng Việt trên trang tiếng Anh chỉ vì dữ liệu taxonomy được lưu bằng một ngôn ngữ nội bộ.

Nếu các phiên bản ngôn ngữ tương đương được kết nối bằng `hreflang`, hãy bảo đảm breadcrumb và liên kết nội bộ dẫn đến đúng phiên bản. `hreflang` và breadcrumb giải quyết hai vấn đề khác nhau: một bên khai báo phiên bản ngôn ngữ/khu vực tương ứng, bên kia giúp định vị trong cấu trúc website.

## 9. Breadcrumb và khả năng khám phá nội dung

Liên kết trong breadcrumb có thể tạo thêm đường dẫn nội bộ từ trang sâu về các tầng cha. Nhưng khả năng khám phá nội dung phụ thuộc vào toàn bộ hệ thống liên kết.

### 9.1. Tránh trang mồ côi

Trang mồ côi (orphan page) là trang không có liên kết nội bộ phù hợp trỏ đến từ các trang khác trong website. Breadcrumb trên trang mồ côi chỉ tạo đường dẫn ngược về cha; nó không tự tạo đường dẫn từ cha xuống trang đó.

Vì vậy, trang cha hoặc trang chuyên mục cần có liên kết đến các trang con quan trọng. Có thể bổ sung liên kết từ hub, danh mục, bài liên quan và menu khi phù hợp.

### 9.2. Tạo đường đi hai chiều có ý nghĩa

Một cấu trúc tốt thường có:

- Trang cha dẫn xuống các trang con quan trọng.
- Trang con có breadcrumb dẫn về trang cha.
- Các trang cùng cấp liên kết với nhau khi có quan hệ nội dung.
- Trang chi tiết liên kết ngữ cảnh đến chủ đề liên quan ở nhánh khác.
- Trang hub tổng hợp và cập nhật các nhánh quan trọng.

Đây không phải yêu cầu mọi cặp trang phải liên kết hai chiều. Mục tiêu là bảo đảm người dùng có thể khám phá nội dung theo nhiều hướng hợp lý mà không tạo mạng lưới liên kết rối.

### 9.3. Độ sâu nhấp chuột và mức độ ưu tiên

Độ sâu nhấp chuột là số bước liên kết cần đi từ một điểm vào được chọn đến trang đích. Trang quan trọng nên có đường dẫn rõ từ các khu vực có thể truy cập. Breadcrumb giúp người dùng đi ngược lên tầng cha, còn liên kết từ trang cha, hub và các bài liên quan giúp họ đi xuống hoặc đi ngang.

Không có một con số độ sâu duy nhất bảo đảm xếp hạng. Hãy đánh giá độ sâu cùng mức độ quan trọng, chất lượng liên kết, khả năng crawl, cấu trúc điều hướng và nhu cầu người dùng.

## 10. Đo lường và kiểm tra breadcrumb

Breadcrumb cần được kiểm tra cả về trải nghiệm, tính chính xác của taxonomy và chất lượng triển khai kỹ thuật.

| Nhóm kiểm tra | Chỉ số hoặc câu hỏi | Cách sử dụng |
| --- | --- | --- |
| Sử dụng | Lượt nhấp vào từng tầng breadcrumb, tỷ lệ tương tác trên thiết bị | Xem người dùng có dùng breadcrumb để quay lại hoặc khám phá không. |
| Điều hướng | Trang cha có giúp người dùng tiếp tục đến nội dung liên quan không? | Kiểm tra chất lượng trang chuyên mục và liên kết từ cha xuống con. |
| Khả năng khám phá | Trang quan trọng có liên kết nội bộ từ hub hoặc danh mục không? | Tìm trang mồ côi và đường dẫn thiếu. |
| Nhất quán | Cùng một URL có breadcrumb ổn định không? | Kiểm tra quy tắc chọn danh mục chính và đường dẫn chuẩn. |
| Kỹ thuật | Liên kết có trả mã phù hợp, không tạo redirect chain và không trỏ URL sai không? | Rà soát liên kết, canonical và trạng thái trang đích. |
| Structured data | JSON-LD có hợp lệ và khớp breadcrumb hiển thị không? | Kiểm tra `BreadcrumbList`, vị trí, tên và URL. |
| Di động và truy cập | Breadcrumb có đọc được, thao tác được bằng bàn phím và trình đọc màn hình không? | Kiểm tra giao diện, nhãn điều hướng và `aria-current`. |

### 10.1. Sự kiện phân tích có thể theo dõi

Nếu cần hiểu cách người dùng sử dụng breadcrumb, có thể ghi nhận sự kiện nhấp với các thuộc tính như:

- `breadcrumb_label`: tên mục được nhấp.
- `breadcrumb_position`: vị trí của mục trong chuỗi.
- `breadcrumb_target`: URL đích.
- `page_location`: URL trang hiện tại.
- `device_category`: loại thiết bị.
- `market` hoặc `language`: thị trường/ngôn ngữ nếu hệ thống đo lường hỗ trợ.

Không thu thập dữ liệu cá nhân không cần thiết trong sự kiện điều hướng. Đảm bảo cách đo tuân thủ cấu hình đồng ý cookie và chính sách dữ liệu của tổ chức.

### 10.2. Cách kiểm tra một URL cụ thể

1. Mở trang như người dùng và xác nhận breadcrumb hiển thị đúng vị trí.
2. Nhấp từng mục cha để xác nhận URL đích phù hợp và trang đích có nội dung.
3. Kiểm tra trên màn hình nhỏ, bàn phím và trình đọc màn hình.
4. Xem HTML để xác nhận cấu trúc `nav`, danh sách và liên kết.
5. Kiểm tra JSON-LD nếu website triển khai `BreadcrumbList`.
6. Đối chiếu URL trong breadcrumb với URL chuẩn, redirect và liên kết nội bộ.
7. Kiểm tra trang cha có liên kết xuống trang hiện tại hoặc trang cùng nhóm quan trọng không.
8. Lặp lại với các loại trang và mẫu URL khác nhau, không chỉ kiểm tra một bài viết.

## 11. Quy trình triển khai breadcrumb trên website

### Bước 1: Kiểm kê các loại trang

Liệt kê trang chủ, trang danh mục, chuyên mục con, trang sản phẩm, bài viết, trang địa điểm, trang hỗ trợ và các loại trang đặc thù. Xác định loại nào cần breadcrumb và loại nào không cần.

### Bước 2: Xây dựng taxonomy và quy tắc chọn cha

Xác định chủ đề cấp cao, chuyên mục và quan hệ cha-con. Đặt quy tắc cho nội dung có nhiều chuyên mục, sản phẩm có nhiều danh mục và trang đa ngôn ngữ. Mỗi URL nên có một đường dẫn breadcrumb chính ổn định.

### Bước 3: Kiểm tra chất lượng trang cha

Đảm bảo mỗi trang cha có vai trò, mô tả, nội dung hoặc danh sách liên kết hữu ích. Nếu trang cha rỗng, trùng lặp hoặc không cần thiết, xem lại cấu trúc trước khi đưa nó vào breadcrumb.

### Bước 4: Thiết kế giao diện và ngữ nghĩa

Chọn vị trí, kiểu phân cách, nhãn, cách hiển thị trên thiết bị di động và hỗ trợ truy cập. Dùng các phần tử HTML phù hợp và bảo đảm liên kết có thể thao tác bằng bàn phím.

### Bước 5: Tạo dữ liệu có cấu trúc nhất quán

Nếu triển khai `BreadcrumbList`, tạo dữ liệu từ cùng nguồn taxonomy dùng để render breadcrumb. Tránh duy trì hai danh sách thủ công riêng biệt vì chúng có thể lệch nhau khi đổi tên hoặc di chuyển chuyên mục.

### Bước 6: Kiểm thử theo mẫu URL

Chọn đại diện cho từng loại trang và kiểm tra breadcrumb, URL đích, canonical, JSON-LD, liên kết nội bộ, thiết bị và khả năng truy cập. Kiểm tra cả trang có nhiều chuyên mục, trang đa ngôn ngữ và trang sản phẩm có bộ lọc.

### Bước 7: Phát hành và theo dõi

Triển khai theo phạm vi phù hợp, theo dõi lỗi, lượt nhấp breadcrumb, trạng thái crawl và các cảnh báo dữ liệu có cấu trúc. Khi thay đổi taxonomy, cập nhật breadcrumb, trang cha, liên kết và lịch sử thay đổi cùng lúc.

## 12. Những sai lầm thường gặp

- **Chỉ tạo breadcrumb từ URL:** URL nhiều tầng không đảm bảo phản ánh đúng quan hệ nội dung.
- **Dùng đường dẫn theo lịch sử truy cập:** cùng một trang hiển thị breadcrumb khác nhau theo phiên, làm mất tính ổn định.
- **Đưa mọi tag và bộ lọc vào breadcrumb:** tạo chuỗi dài và làm lẫn taxonomy với trạng thái lọc.
- **Tạo trang cha rỗng:** breadcrumb dẫn người dùng đến một trang không có giá trị.
- **Chỉ có liên kết ngược từ con lên cha:** trang con vẫn có thể là trang mồ côi nếu trang cha không dẫn xuống.
- **Liên kết chéo tất cả trang cùng cấp:** làm rối trải nghiệm và tạo nhiều liên kết không cần thiết.
- **Không thống nhất danh mục chính:** cùng URL có nhiều breadcrumb khác nhau không có quy tắc.
- **JSON-LD khác breadcrumb hiển thị:** tạo tín hiệu không nhất quán và khó bảo trì.
- **Chỉ có structured data, không có giao diện breadcrumb:** bỏ qua lợi ích điều hướng cho người dùng.
- **Xem breadcrumb là yếu tố bảo đảm thứ hạng:** dữ liệu có cấu trúc không bảo đảm rich result hoặc vị trí xếp hạng.
- **Không kiểm tra trên di động và công nghệ hỗ trợ:** thành phần có thể khó đọc hoặc khó thao tác.
- **Đổi taxonomy mà không cập nhật liên kết:** làm breadcrumb trỏ đến URL cũ, redirect hoặc trang không còn phù hợp.

## 13. Checklist thiết kế breadcrumb và tầng nội dung

### Taxonomy và cấu trúc

- [ ] Mỗi tầng nội dung có vai trò và phạm vi rõ.
- [ ] Tên chuyên mục dễ hiểu với người dùng.
- [ ] Trang cha có nội dung hoặc điều hướng hữu ích.
- [ ] Độ sâu phân cấp phù hợp với lượng nội dung và nhu cầu.
- [ ] Nội dung có nhiều chuyên mục có quy tắc chọn đường dẫn chính.
- [ ] Cây phân cấp được bổ sung bằng liên kết ngữ cảnh khi cần.

### Breadcrumb hiển thị

- [ ] Đường dẫn đi từ tầng rộng đến trang hiện tại.
- [ ] Các mục cha liên kết đến URL đúng và có thể truy cập.
- [ ] Mục cuối nhận diện trang hiện tại.
- [ ] Tên mục ngắn, rõ và nhất quán.
- [ ] Không đưa tag hoặc bộ lọc không cần thiết vào chuỗi.
- [ ] Có cấu trúc điều hướng và hỗ trợ truy cập phù hợp.
- [ ] Hiển thị tốt trên thiết bị di động.

### Liên kết và kỹ thuật

- [ ] Trang cha liên kết xuống trang con quan trọng.
- [ ] Trang con có đường quay lại cha.
- [ ] Trang quan trọng không bị mồ côi.
- [ ] Liên kết cùng cấp và liên kết ngữ cảnh thực sự hữu ích.
- [ ] URL breadcrumb nhất quán với canonical và quy tắc chuyển hướng.
- [ ] JSON-LD `BreadcrumbList` khớp với nội dung hiển thị nếu được triển khai.
- [ ] Có quy trình kiểm tra sau khi thay đổi taxonomy hoặc URL.

## Kết luận

Breadcrumb thể hiện vị trí của trang trong cấu trúc nội dung và giúp người dùng quay lại các tầng cha. Để thiết kế hiệu quả, cần xác định taxonomy rõ ràng, phân vai cho trang chủ, trang khu vực, chuyên mục và trang chi tiết, sau đó kết nối các trang cha-con, trang cùng cấp và nội dung liên quan bằng những liên kết có ngữ cảnh. Breadcrumb hiển thị cần dễ hiểu, dễ thao tác và ổn định; `BreadcrumbList` cần khớp với nội dung thực tế nếu được dùng. Khi kết hợp breadcrumb với trang hub, liên kết nội bộ và quy trình quản trị taxonomy, website tạo được hệ thống nội dung dễ khám phá, dễ duy trì và phục vụ tốt hơn cho cả người dùng lẫn công cụ tìm kiếm.
