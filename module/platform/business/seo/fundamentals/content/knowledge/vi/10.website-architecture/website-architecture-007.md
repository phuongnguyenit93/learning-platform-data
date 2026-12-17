# Kết hợp HTML sitemap với điều hướng để nối trang quan trọng và hỗ trợ người dùng

Trong chương **Kiến trúc website**, bài học này giải thích cách dùng HTML sitemap kết hợp với menu điều hướng, breadcrumb và liên kết theo ngữ cảnh để giúp người dùng tìm được trang quan trọng. Một website có nhiều nội dung hoặc nhiều cấp danh mục cần những đường đi rõ ràng để người dùng hiểu cấu trúc và chuyển đến đúng thông tin. HTML sitemap cung cấp một trang tổng quan có tổ chức; điều hướng giúp người dùng tiếp cận các khu vực thường dùng trong suốt quá trình truy cập.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Vì vậy, việc kết hợp HTML sitemap và điều hướng cần phục vụ cả khả năng sử dụng lẫn khả năng khám phá trang: trang quan trọng phải có vị trí hợp lý trong cấu trúc, liên kết rõ ràng và có thể truy cập ổn định.

Sau bài học, bạn có thể:

- Phân biệt HTML sitemap, XML sitemap, menu điều hướng và breadcrumb.
- Xác định khi nào website cần một trang HTML sitemap.
- Thiết kế HTML sitemap theo nhóm chủ đề, loại trang và nhiệm vụ người dùng.
- Kết hợp sitemap với điều hướng toàn cục, điều hướng theo ngữ cảnh và liên kết nội bộ.
- Tạo liên kết dễ hiểu, có thể truy cập và có đích URL rõ ràng.
- Phát hiện trang mồ côi, đường dẫn quá sâu và những vấn đề trong cấu trúc liên kết.
- Đo lường hiệu quả và duy trì HTML sitemap khi website thay đổi.

## 1. HTML sitemap là gì?

HTML sitemap là một trang web hiển thị danh sách các khu vực, danh mục hoặc trang quan trọng của website dưới dạng liên kết HTML để người dùng có thể tìm và mở trực tiếp. Nội dung thường được nhóm theo chủ đề hoặc cấu trúc website, thay vì trình bày như một danh sách URL không có ngữ cảnh.

Ví dụ, một website thương mại điện tử có thể tổ chức HTML sitemap thành các nhóm:

- Sản phẩm: điện thoại, máy tính, thiết bị gia dụng.
- Dịch vụ: giao hàng, thanh toán, bảo hành.
- Hướng dẫn: chọn sản phẩm, sử dụng, bảo trì.
- Hỗ trợ: liên hệ, đổi trả, câu hỏi thường gặp.

Người dùng có thể mở trang HTML sitemap từ một liên kết trong footer, trang trợ giúp hoặc khu vực điều hướng phù hợp. Từ trang đó, họ nhìn thấy bức tranh tổng quan và đi đến những trang cần tìm.

HTML sitemap có thể hỗ trợ công cụ tìm kiếm khám phá các URL thông qua liên kết HTML có thể thu thập dữ liệu. Tuy nhiên, mục tiêu chính của nó là giúp người dùng định hướng; nó không bảo đảm công cụ tìm kiếm sẽ crawl hoặc lập chỉ mục mọi URL được liệt kê, cũng không tự tạo ra thứ hạng cao.

## 2. Phân biệt HTML sitemap với các thành phần điều hướng khác

HTML sitemap thường bị nhầm với XML sitemap hoặc menu điều hướng. Chúng có liên quan nhưng phục vụ những nhiệm vụ khác nhau.

| Thành phần | Đối tượng và mục đích chính | Cách trình bày thường gặp |
|---|---|---|
| HTML sitemap | Người dùng cần xem tổng quan và tìm các trang trong website | Một trang HTML có các nhóm liên kết theo chủ đề hoặc cấu trúc |
| XML sitemap | Công cụ tìm kiếm cần nhận danh sách URL mà website muốn được xem xét khám phá | Tệp XML chứa URL và một số metadata được hỗ trợ |
| Menu điều hướng chính | Người dùng cần truy cập nhanh các khu vực cốt lõi | Menu ở đầu trang, thanh điều hướng hoặc menu di động |
| Menu phụ/điều hướng theo ngữ cảnh | Người dùng cần di chuyển trong một khu vực hoặc chủ đề cụ thể | Sidebar, tab, liên kết nội dung, menu danh mục |
| Breadcrumb | Người dùng cần biết vị trí hiện tại và quay lại cấp cao hơn | Chuỗi đường dẫn phân cấp, ví dụ Trang chủ > Sản phẩm > Máy lọc không khí |
| Liên kết nội bộ trong nội dung | Người dùng cần mở thông tin bổ trợ đúng thời điểm | Liên kết đặt trong đoạn văn, bảng, thẻ nội dung hoặc module liên quan |

### 2.1. HTML sitemap và XML sitemap

Hai loại sitemap không thay thế cho nhau:

- **HTML sitemap** là trang giao diện cho người dùng. Nội dung nên có tiêu đề, nhóm liên kết và mô tả đủ rõ để người đọc hiểu điểm đến.
- **XML sitemap** là tệp dữ liệu dành cho trình thu thập dữ liệu. Nó liệt kê các URL mà website muốn công cụ tìm kiếm xem xét, theo định dạng XML.

XML sitemap hữu ích để thông báo các URL chuẩn quan trọng, nhất là với website lớn hoặc cấu trúc phức tạp. HTML sitemap hữu ích khi người dùng cần một trang tổng quan hoặc đường dẫn thay thế để tìm nội dung. Một website có thể dùng cả hai, nhưng cần duy trì chúng theo mục tiêu riêng.

Không nên sao chép nguyên danh sách URL trong XML sitemap thành một trang HTML khổng lồ. Trang HTML cần được tổ chức theo nhu cầu người dùng; XML sitemap cần tuân theo quy tắc kỹ thuật và chỉ liệt kê URL phù hợp.

### 2.2. HTML sitemap và menu điều hướng

Menu điều hướng thường chỉ hiển thị các khu vực cấp cao hoặc những đường dẫn được dùng thường xuyên. Nếu đưa mọi URL vào menu chính, giao diện sẽ quá tải và người dùng khó chọn.

HTML sitemap cung cấp một cái nhìn rộng hơn, có thể bao gồm các trang ít xuất hiện trong menu nhưng vẫn hữu ích như chính sách, hướng dẫn, danh mục phụ hoặc tài liệu hỗ trợ. Menu điều hướng đưa người dùng đến các khu vực thường dùng; HTML sitemap giúp họ khám phá cấu trúc rộng hơn.

### 2.3. HTML sitemap và breadcrumb

Breadcrumb cho biết trang hiện tại nằm ở đâu trong hệ thống phân cấp. Nó giúp người dùng quay lại danh mục hoặc chủ đề cha. HTML sitemap cho thấy nhiều nhánh của website cùng lúc. Hai thành phần bổ trợ nhau: breadcrumb giúp điều hướng theo chiều dọc của một nhánh, còn HTML sitemap giúp nhìn tổng thể nhiều nhánh.

### 2.4. HTML sitemap và liên kết nội bộ theo ngữ cảnh

Liên kết theo ngữ cảnh xuất hiện trong nội dung khi một trang khác có thể giúp người đọc hiểu sâu hơn hoặc thực hiện bước tiếp theo. Ví dụ, bài hướng dẫn chọn máy lọc không khí có thể liên kết đến danh mục máy theo diện tích phòng.

HTML sitemap không thay thế các liên kết này. Một đường dẫn từ nội dung liên quan thường có ngữ cảnh cụ thể hơn và giúp người dùng hiểu vì sao nên mở trang đích. Hãy kết hợp nhiều loại đường dẫn để người dùng có thể tìm thấy trang qua những hành trình tự nhiên.

## 3. Khi nào nên tạo HTML sitemap?

Không phải website nào cũng cần một trang HTML sitemap riêng. Website nhỏ, cấu trúc đơn giản và menu rõ ràng có thể không cần thêm trang tổng quan. HTML sitemap hữu ích hơn khi có một hoặc nhiều điều kiện sau:

- Website có nhiều danh mục, chủ đề hoặc cấp nội dung.
- Người dùng thường gặp khó khăn khi tìm một trang cụ thể qua menu hiện tại.
- Có nhiều trang hỗ trợ, chính sách hoặc tài liệu không phù hợp để đặt hết trong menu chính.
- Website có nhiều loại nội dung như sản phẩm, bài viết, hướng dẫn, địa điểm và dịch vụ.
- Cấu trúc website thay đổi theo thời gian và cần một trang tổng quan dễ kiểm tra.
- Người dùng có nhu cầu khám phá danh sách chủ đề hoặc khu vực thay vì chỉ tìm một trang cụ thể.

Trước khi tạo, hãy kiểm tra dữ liệu tìm kiếm nội bộ, phản hồi khách hàng, hành vi điều hướng và cấu trúc hiện tại. Nếu vấn đề thực sự là menu khó dùng hoặc phân cấp danh mục không rõ, cần sửa kiến trúc điều hướng; chỉ thêm một trang sitemap sẽ không giải quyết tận gốc.

## 4. Thiết kế HTML sitemap theo nhu cầu người dùng

### 4.1. Bắt đầu từ nhiệm vụ người dùng

Hãy xác định những việc người dùng muốn hoàn thành và các trang hỗ trợ từng nhiệm vụ. Ví dụ với website bán thiết bị gia dụng:

- Tìm sản phẩm theo loại hoặc nhu cầu.
- So sánh thông số và lựa chọn sản phẩm.
- Tìm thông tin giao hàng, thanh toán và bảo hành.
- Học cách lắp đặt, sử dụng hoặc vệ sinh thiết bị.
- Liên hệ đội ngũ hỗ trợ.

Nhóm liên kết theo những nhiệm vụ này có thể dễ hiểu hơn việc sao chép nguyên cấu trúc thư mục kỹ thuật của website. Cấu trúc URL và cấu trúc người dùng nhìn thấy có thể liên quan nhưng không nhất thiết phải giống hệt nhau.

### 4.2. Nhóm trang theo chủ đề và cấp độ

Một HTML sitemap dễ dùng thường có:

1. Tiêu đề rõ ràng cho trang tổng quan.
2. Các nhóm lớn tương ứng với khu vực hoặc nhiệm vụ chính.
3. Các nhóm con được đặt dưới đúng chủ đề cha.
4. Văn bản liên kết mô tả đích đến.
5. Thứ tự nhóm nhất quán với cách người dùng hiểu website.

Ví dụ cấu trúc:

```text
Trang chủ
├── Sản phẩm
│   ├── Điện thoại
│   ├── Máy tính
│   └── Thiết bị gia dụng
├── Dịch vụ
│   ├── Giao hàng
│   ├── Thanh toán
│   └── Bảo hành
├── Hướng dẫn
│   ├── Chọn sản phẩm
│   ├── Sử dụng thiết bị
│   └── Bảo trì và vệ sinh
└── Hỗ trợ
    ├── Câu hỏi thường gặp
    ├── Chính sách đổi trả
    └── Liên hệ
```

Đây là cấu trúc minh họa. Với website có nhiều sản phẩm hoặc hàng nghìn bài viết, không nên hiển thị mọi URL trên một trang duy nhất. Có thể chia sitemap HTML theo nhóm nội dung hoặc dẫn đến các trang danh mục tổng quan.

### 4.3. Ưu tiên trang quan trọng

HTML sitemap nên giúp người dùng tiếp cận những trang có giá trị và thường khó tìm. Có thể ưu tiên:

- Trang chủ đề hoặc danh mục cấp cao.
- Trang sản phẩm/dịch vụ chủ lực.
- Trang hướng dẫn có nhiều người cần.
- Trang hỗ trợ, chính sách và thông tin liên hệ.
- Trang địa phương hoặc phiên bản thị trường khi người dùng cần chọn khu vực.

Không cần đưa mọi URL tham số, trang lọc, trang tìm kiếm nội bộ, trang phân trang hoặc URL kỹ thuật vào HTML sitemap. Những URL đó có thể gây nhiễu và làm trang tổng quan khó sử dụng.

### 4.4. Dùng nhãn liên kết rõ ràng

Văn bản liên kết cần cho người dùng biết trang đích chứa gì. Nên dùng “Chính sách bảo hành máy lọc không khí” thay vì “Xem thêm”. Nếu một nhóm có nhiều liên kết cùng tên, bổ sung ngữ cảnh để phân biệt.

Tránh nhồi từ khóa vào mọi liên kết. Anchor text nên tự nhiên, chính xác và hữu ích. Không cần lặp một cụm từ khóa chính xác trong tất cả liên kết đến cùng một trang.

### 4.5. Giữ cấu trúc đủ ngắn và dễ quét

Người dùng thường mở HTML sitemap để tìm nhanh. Hãy:

- Dùng heading cho các nhóm chính và nhóm con.
- Giới hạn số cấp hiển thị để người đọc không phải theo dõi một cây quá sâu.
- Chia thành nhiều phần hoặc trang theo chủ đề khi danh sách quá dài.
- Dùng danh sách có thứ tự hoặc không thứ tự phù hợp với quan hệ phân cấp.
- Cung cấp khoảng trắng, kiểu chữ và bố cục dễ đọc trên màn hình nhỏ.
- Tránh mô tả dài cho mọi liên kết; chỉ thêm mô tả khi tên trang chưa đủ rõ.

## 5. Kết hợp HTML sitemap với hệ thống điều hướng

Một cấu trúc điều hướng tốt tạo nhiều đường đi có ý nghĩa đến trang quan trọng. HTML sitemap là một phần trong hệ thống đó.

```mermaid
flowchart TD
    H[Trang chủ] --> N[Menu điều hướng chính]
    H --> S[HTML sitemap]
    H --> C[Liên kết chủ đề nổi bật]
    N --> A[Danh mục cấp cao]
    S --> A
    S --> B[Trang hỗ trợ]
    S --> D[Trang hướng dẫn]
    A --> P[Trang sản phẩm]
    D --> P
    P --> R[Trang bảo hành và hỗ trợ]
    A --> T[Breadcrumb]
    P --> T
```

### 5.1. Menu điều hướng toàn cục

Menu toàn cục thường xuất hiện nhất quán trên nhiều trang. Nó nên tập trung vào các khu vực chính mà người dùng cần truy cập thường xuyên. Với website lớn, có thể dùng menu nhiều cấp hoặc mega menu, nhưng cần bảo đảm:

- Nhãn menu dễ hiểu và không quá nhiều mục ngang hàng.
- Nhóm mục phản ánh cách người dùng tìm nội dung.
- Menu hoạt động trên máy tính và thiết bị di động.
- Người dùng có thể truy cập bằng bàn phím và công nghệ hỗ trợ.
- Các liên kết quan trọng có URL đích rõ ràng.

Không nên đưa toàn bộ danh mục và mọi bài viết vào menu toàn cục. HTML sitemap có thể cung cấp phần tổng quan sâu hơn mà không làm menu chính quá tải.

### 5.2. Điều hướng theo khu vực

Menu phụ, sidebar, tab hoặc liên kết trong trang giúp người dùng khám phá các nội dung trong cùng một khu vực. Ví dụ, trang danh mục máy tính có thể liên kết đến laptop, máy tính để bàn, phụ kiện và hướng dẫn chọn cấu hình.

Điều hướng theo khu vực nên giữ ngữ cảnh. Khi người dùng đang ở trang sản phẩm, các liên kết đến thông số, hướng dẫn sử dụng, bảo hành và sản phẩm liên quan có thể hữu ích hơn một danh sách tổng hợp không liên quan.

### 5.3. Breadcrumb

Breadcrumb nên thể hiện đường dẫn phân cấp có ý nghĩa, không chỉ phản ánh chuỗi thư mục kỹ thuật. Ví dụ:

```text
Trang chủ > Thiết bị gia dụng > Máy lọc không khí > Mẫu sản phẩm X
```

Mỗi cấp có thể liên kết đến trang cha tương ứng. Trang hiện tại nên được nhận diện rõ là vị trí cuối. Nếu dùng dữ liệu có cấu trúc BreadcrumbList, nội dung đánh dấu cần nhất quán với breadcrumb hiển thị cho người dùng.

### 5.4. Liên kết theo ngữ cảnh

Đặt liên kết ở nơi người dùng cần thông tin bổ trợ hoặc bước tiếp theo. Ví dụ:

- Bài hướng dẫn chọn sản phẩm liên kết đến danh mục phù hợp.
- Trang sản phẩm liên kết đến hướng dẫn sử dụng và bảo hành.
- Trang chính sách liên kết đến biểu mẫu yêu cầu hỗ trợ.
- Bài giải thích thuật ngữ liên kết đến bài chuyên sâu hơn.

Liên kết nên giúp người dùng hoàn thành nhiệm vụ. Tránh thêm nhiều liên kết chỉ để tăng số lượng hoặc dùng anchor text không phản ánh nội dung đích.

### 5.5. Đặt đường dẫn đến HTML sitemap ở vị trí dễ tìm

HTML sitemap thường có thể được liên kết từ footer, khu vực trợ giúp hoặc trang điều hướng tổng quan. Vị trí phụ thuộc cấu trúc và hành vi người dùng. Nếu người dùng thường tìm thông tin chính sách trong footer, có thể đặt liên kết “Sơ đồ website” gần nhóm hỗ trợ.

Không cần đặt HTML sitemap ở vị trí nổi bật nhất trên mọi trang nếu người dùng hiếm khi cần nó. Điều quan trọng là trang có thể được tìm thấy khi cần và nội dung được tổ chức tốt.

## 6. Tạo liên kết HTML có thể truy cập và thu thập dữ liệu

Để liên kết hoạt động tốt cho người dùng và trình thu thập dữ liệu, hãy dùng phần tử liên kết HTML với thuộc tính `href` chứa URL đích.

Ví dụ:

```html
<nav aria-label="Sơ đồ website">
  <h1>Sơ đồ website</h1>

  <section aria-labelledby="products-heading">
    <h2 id="products-heading">Sản phẩm</h2>
    <ul>
      <li><a href="/dien-thoai/">Điện thoại</a></li>
      <li><a href="/may-tinh/">Máy tính</a></li>
      <li><a href="/thiet-bi-gia-dung/">Thiết bị gia dụng</a></li>
    </ul>
  </section>

  <section aria-labelledby="support-heading">
    <h2 id="support-heading">Hỗ trợ</h2>
    <ul>
      <li><a href="/chinh-sach-doi-tra/">Chính sách đổi trả</a></li>
      <li><a href="/bao-hanh/">Thông tin bảo hành</a></li>
      <li><a href="/lien-he/">Liên hệ</a></li>
    </ul>
  </section>
</nav>
```

Các điểm cần lưu ý:

- Dùng `<a href="...">` cho liên kết điều hướng.
- Dùng `<nav>` khi nhóm liên kết là một khu vực điều hướng; cung cấp `aria-label` nếu trang có nhiều khu vực điều hướng tương tự.
- Dùng heading để xác định nhóm nội dung.
- Dùng danh sách HTML để thể hiện các mục cùng cấp hoặc quan hệ phân cấp.
- Bảo đảm URL đích hợp lệ và trả về nội dung phù hợp.
- Văn bản liên kết có ý nghĩa khi đọc độc lập hoặc trong ngữ cảnh nhóm.

Tránh tạo liên kết chỉ bằng sự kiện JavaScript như `<div onclick="...">` mà không có URL đích. Giao diện có thể vẫn mở trang khi người dùng nhấp, nhưng liên kết như vậy kém rõ ràng đối với bàn phím, công nghệ hỗ trợ và trình thu thập dữ liệu.

JavaScript có thể hỗ trợ mở rộng/thu gọn nhóm trong HTML sitemap, nhưng nội dung liên kết quan trọng cần có trong HTML được kết xuất và có thể truy cập. Không yêu cầu người dùng hoặc trình thu thập dữ liệu thực hiện một chuỗi thao tác không cần thiết mới nhìn thấy URL đích.

## 7. Kết hợp sitemap và điều hướng để giảm trang mồ côi

Trang mồ côi (orphan page) là URL không có liên kết nội bộ nào dẫn đến nó trong phạm vi website được kiểm tra. Trang vẫn có thể được phát hiện qua sitemap XML hoặc liên kết bên ngoài, nhưng người dùng khó tìm thấy qua điều hướng thông thường.

HTML sitemap có thể tạo thêm một đường dẫn nội bộ đến trang quan trọng. Tuy nhiên, không nên chỉ dựa vào sitemap để xử lý trang mồ côi. Hãy tìm vị trí tự nhiên để liên kết trang trong menu, danh mục, breadcrumb hoặc nội dung liên quan.

### 7.1. Xác định trang quan trọng

Không phải URL nào cũng cần xuất hiện trong mọi khu vực điều hướng. Hãy ưu tiên trang dựa trên:

- Giá trị đối với người dùng và nhiệm vụ cần hoàn thành.
- Vai trò trong hành trình khách hàng hoặc cấu trúc chủ đề.
- Mức độ quan trọng với mục tiêu kinh doanh.
- Nhu cầu tìm kiếm và dữ liệu truy cập.
- Tính ổn định và khả năng duy trì nội dung.

### 7.2. Kiểm tra độ sâu liên kết

Độ sâu liên kết (click depth) là số bước điều hướng cần đi từ một trang gốc hoặc trang bắt đầu được chọn đến URL đích. Nếu trang quan trọng nằm quá sâu, người dùng có thể khó tìm và trình thu thập dữ liệu có thể ít khám phá trang hơn tùy cấu trúc và khả năng crawl.

Không có một con số độ sâu tối đa áp dụng cho mọi website. Hãy đánh giá theo quy mô, loại nội dung và nhiệm vụ. Trang quan trọng nên có đường đi hợp lý từ các trang cấp cao hoặc trang chủ đề liên quan.

### 7.3. Đối chiếu danh sách URL và liên kết

Có thể kết hợp:

- Crawl website để thu thập URL có thể truy cập qua liên kết.
- Danh sách URL chuẩn từ CMS hoặc cơ sở dữ liệu nội dung.
- Sitemap XML để xem những URL được khai báo cho công cụ tìm kiếm.
- HTML sitemap để kiểm tra các trang người dùng có thể tìm qua trang tổng quan.
- Dữ liệu Search Console và phân tích truy cập để nhận diện trang quan trọng.

Đối chiếu các nguồn giúp tìm:

- URL có trong sitemap XML nhưng không có liên kết nội bộ.
- URL quan trọng không xuất hiện trong HTML sitemap hoặc điều hướng.
- URL đã xóa nhưng vẫn còn liên kết.
- URL tham số hoặc biến thể không cần thiết đang xuất hiện trong danh sách.
- Trang có liên kết nội bộ nhưng trả về lỗi hoặc chuyển hướng nhiều bước.

## 8. Những URL nào nên và không nên đưa vào HTML sitemap?

HTML sitemap được thiết kế cho người dùng nên danh sách cần chọn lọc. Một số nhóm thường phù hợp:

- Trang chủ và các khu vực cấp cao.
- Danh mục sản phẩm hoặc dịch vụ chính.
- Trang hướng dẫn, tài nguyên và trung tâm kiến thức.
- Trang hỗ trợ, liên hệ, chính sách và thông tin quan trọng.
- Trang địa phương hoặc khu vực nếu người dùng cần tìm theo địa điểm.
- Trang chuyên biệt có giá trị nhưng khó tìm qua menu chính.

Những URL thường không cần đưa vào HTML sitemap:

- URL có tham số theo dõi hoặc biến thể lọc/sắp xếp không có giá trị độc lập.
- Trang kết quả tìm kiếm nội bộ.
- URL phiên, giỏ hàng, thanh toán hoặc khu vực cá nhân cần xác thực.
- Trang đã xóa, trả lỗi hoặc chuyển hướng sang URL khác.
- Trang trùng lặp không phải phiên bản chuẩn.
- URL kỹ thuật chỉ phục vụ hệ thống.

Việc một URL không xuất hiện trong HTML sitemap không có nghĩa trang đó không quan trọng. Có thể trang đã có đường dẫn tốt trong menu hoặc liên kết ngữ cảnh. Ngược lại, đưa URL vào HTML sitemap không bảo đảm trang đó đủ chất lượng để lập chỉ mục.

## 9. Thiết kế HTML sitemap cho website lớn

Với website có hàng nghìn hoặc hàng trăm nghìn URL, một trang HTML chứa toàn bộ liên kết sẽ khó sử dụng và có thể tạo tải lớn.

Các cách tổ chức phù hợp hơn:

### 9.1. Chia theo nhóm nội dung

Tạo một trang tổng quan liên kết đến các sitemap theo nhóm như sản phẩm, dịch vụ, bài viết, địa điểm hoặc tài liệu. Mỗi trang con chỉ liệt kê các trang có liên quan.

### 9.2. Dùng phân cấp thay vì danh sách phẳng

Nhóm các liên kết theo danh mục và chủ đề. Danh sách phẳng hàng nghìn URL buộc người dùng phải quét quá nhiều mục và không hiểu quan hệ giữa các trang.

### 9.3. Phân trang hoặc tìm kiếm trong sitemap khi cần

Nếu một nhóm vẫn quá lớn, có thể chia thành các trang theo chủ đề hoặc trang con. Nếu có chức năng tìm kiếm trong sitemap, cần bảo đảm người dùng vẫn có các đường dẫn duyệt danh mục và không phụ thuộc duy nhất vào biểu mẫu tìm kiếm.

### 9.4. Không tạo trang sitemap tự động thiếu kiểm soát

Nếu HTML sitemap được sinh từ CMS, cần có quy tắc lọc:

- Chỉ đưa URL có ý nghĩa với người dùng.
- Loại URL trùng lặp, URL chuyển hướng và URL lỗi.
- Dùng tên trang đã được biên tập, không chỉ hiển thị slug.
- Giữ thứ tự nhóm nhất quán.
- Không đưa nội dung riêng tư hoặc trang cần xác thực vào danh sách công khai.
- Cập nhật khi nội dung được thêm, đổi hoặc xóa.

## 10. Khả năng truy cập và trải nghiệm sử dụng

HTML sitemap cần dễ dùng trên nhiều thiết bị và cho người dùng có nhu cầu truy cập khác nhau.

### 10.1. Hỗ trợ bàn phím và công nghệ hỗ trợ

- Các liên kết có thể nhận focus bằng bàn phím.
- Trạng thái focus nhìn thấy rõ.
- Thứ tự tab hợp lý theo thứ tự nội dung.
- Heading phản ánh cấu trúc phân cấp.
- Khu vực điều hướng có tên dễ phân biệt.
- Màu sắc và độ tương phản giúp văn bản dễ đọc.
- Không dùng màu sắc duy nhất để biểu thị quan hệ hoặc trạng thái.

### 10.2. Hỗ trợ thiết bị di động

- Danh sách liên kết có khoảng cách đủ để chạm.
- Nhóm nội dung có thể thu gọn nếu danh sách dài, nhưng cần nhãn và trạng thái rõ.
- Không dùng bảng rộng khó đọc trên màn hình nhỏ khi danh sách phân cấp đơn giản là đủ.
- Trang tải nhanh và không phụ thuộc hiệu ứng không cần thiết.

### 10.3. Tránh nội dung gây nhầm lẫn

Tên liên kết phải phù hợp với trang đích. Nếu trang đã đổi tên hoặc URL, cần cập nhật nhãn để người dùng không mở một trang khác với kỳ vọng. Nếu có nhiều phiên bản ngôn ngữ, ghi rõ ngôn ngữ hoặc khu vực khi cần.

## 11. Quy trình xây dựng và duy trì HTML sitemap

### Bước 1: Kiểm kê cấu trúc website

Thu thập các khu vực, danh mục, trang nội dung, trang hỗ trợ và URL quan trọng. Dùng dữ liệu CMS, sơ đồ thông tin, crawl website và phản hồi người dùng để hiểu cấu trúc hiện tại.

### Bước 2: Xác định nhóm người dùng và nhiệm vụ

Xác định người dùng thường đến website để làm gì và họ cần tìm những trang nào. Phân nhóm theo chủ đề hoặc nhiệm vụ có ý nghĩa thay vì chỉ theo cách tổ chức dữ liệu nội bộ.

### Bước 3: Chọn URL phù hợp

Giữ URL chuẩn, có thể truy cập và phục vụ người dùng. Loại URL lỗi, chuyển hướng, tham số không cần thiết, trang riêng tư và trang trùng lặp.

### Bước 4: Thiết kế phân cấp và nhãn liên kết

Tạo nhóm cấp cao, nhóm con và văn bản liên kết rõ ràng. Kiểm tra xem người dùng có thể đoán đúng điểm đến chỉ từ nhãn và ngữ cảnh hay không.

### Bước 5: Tích hợp với điều hướng hiện tại

Đặt liên kết đến HTML sitemap ở vị trí dễ tìm. Đồng bộ tên nhóm với menu, breadcrumb và danh mục để tránh người dùng phải học nhiều cách gọi khác nhau.

### Bước 6: Kiểm tra kỹ thuật và khả năng truy cập

Kiểm tra mã phản hồi, URL đích, liên kết hỏng, khả năng điều hướng bàn phím, cấu trúc heading và hiển thị di động. Bảo đảm các liên kết quan trọng có `href` hợp lệ.

### Bước 7: Đối chiếu với XML sitemap và cấu trúc liên kết

Kiểm tra những URL quan trọng có được liên kết từ các trang phù hợp và được khai báo trong XML sitemap nếu chúng là URL chuẩn muốn công cụ tìm kiếm xem xét. Hai sitemap không cần chứa cùng một danh sách; chúng phục vụ mục đích khác nhau.

### Bước 8: Theo dõi và cập nhật

Khi thêm danh mục, đổi URL, xóa nội dung hoặc thay đổi điều hướng, cập nhật HTML sitemap và các liên kết liên quan. Đặt người phụ trách và lịch kiểm tra định kỳ.

## 12. Đo lường hiệu quả của HTML sitemap và điều hướng

Không nên đánh giá HTML sitemap chỉ bằng việc trang đã tồn tại. Hãy xem người dùng có tìm thấy và sử dụng nó không, cấu trúc có giúp họ đi đến trang cần thiết không và các trang quan trọng có được kết nối tốt hơn không.

| Mục tiêu | Dữ liệu hoặc phương pháp | Câu hỏi đánh giá |
|---|---|---|
| Người dùng tìm thấy HTML sitemap | Lượt xem trang, đường dẫn truy cập, lượt nhấp vào liên kết sitemap | Trang có dễ tìm từ footer hoặc khu vực hỗ trợ không? |
| Liên kết trong sitemap hữu ích | Sự kiện nhấp theo nhóm liên kết, hành trình tiếp theo | Người dùng có đến được khu vực cần tìm không? |
| Cấu trúc website dễ hiểu | Kiểm thử người dùng, phản hồi, tìm kiếm nội bộ | Người dùng có xác định đúng nhóm và tên liên kết không? |
| Giảm trang mồ côi | Crawl website, đối chiếu URL CMS và liên kết | Trang quan trọng có ít URL bị cô lập hơn không? |
| Hỗ trợ khám phá URL | Nhật ký crawl, Search Console và kiểm tra URL | Các trang quan trọng có được phát hiện và truy cập không? |
| Điều hướng hỗ trợ chuyển đổi | Phân tích hành trình và sự kiện chuyển đổi | Người dùng có tìm được sản phẩm, dịch vụ hoặc hỗ trợ cần thiết không? |

### 12.1. Theo dõi lượt nhấp trong HTML sitemap

Nếu cần hiểu cách người dùng sử dụng trang, có thể đo sự kiện nhấp theo nhóm liên kết hoặc loại trang đích. Không nhất thiết theo dõi từng liên kết nếu điều đó tạo quá nhiều dữ liệu khó phân tích. Có thể nhóm theo `section`, `destination_type` hoặc mẫu đường dẫn.

Hãy bảo đảm tracking không cản trở điều hướng, không làm chậm trang và tuân thủ yêu cầu quyền riêng tư áp dụng.

### 12.2. Kiểm tra bằng crawl website

Một công cụ crawl có thể giúp phát hiện:

- HTML sitemap có liên kết đến URL trả lỗi hoặc chuyển hướng.
- Trang quan trọng không có liên kết nội bộ.
- Liên kết đến URL không chuẩn hoặc biến thể tham số.
- Trang có độ sâu liên kết lớn bất thường.
- Liên kết bị hỏng trong menu, footer, breadcrumb hoặc nội dung.

Hãy phân biệt URL được tìm thấy qua sitemap với URL được khám phá qua liên kết. Một công cụ crawl có thể dùng cả hai nguồn; khi kiểm tra trang mồ côi, cần hiểu rõ phạm vi và nguồn URL đầu vào của lần crawl.

### 12.3. Kết hợp Search Console và nhật ký máy chủ

Search Console giúp kiểm tra trạng thái lập chỉ mục và hiệu suất tìm kiếm của URL. Nhật ký máy chủ cho biết yêu cầu thực tế đến máy chủ, nhưng cần xác minh user-agent trước khi coi đó là trình thu thập dữ liệu của công cụ tìm kiếm.

Nếu một URL nằm trong HTML sitemap nhưng chưa có dấu hiệu được crawl, hãy kiểm tra liên kết có thể truy cập không, trang sitemap có được tìm thấy không, URL đích có bị chặn hay lỗi không và có đường dẫn nội bộ khác không. Không nên kết luận chỉ từ việc URL đã xuất hiện trên HTML sitemap.

## 13. Các lỗi thường gặp khi kết hợp HTML sitemap với điều hướng

**Sao chép toàn bộ XML sitemap thành HTML.** Danh sách có thể chứa URL kỹ thuật, tham số và biến thể không hữu ích cho người dùng. Hãy chọn lọc theo nhiệm vụ và cấu trúc nội dung.

**Dùng HTML sitemap thay cho menu chính.** Người dùng cần truy cập nhanh các khu vực cốt lõi từ nhiều trang. Sitemap không thay thế menu điều hướng toàn cục.

**Chỉ đặt liên kết trong HTML sitemap.** Trang quan trọng vẫn cần liên kết từ danh mục, nội dung hoặc điều hướng phù hợp. Không nên cô lập trang trong một danh sách tổng quan duy nhất.

**Đưa quá nhiều URL vào một trang.** Danh sách dài làm người dùng khó quét và khó hiểu. Hãy nhóm theo chủ đề hoặc chia trang.

**Dùng nhãn liên kết chung chung.** “Xem thêm” hoặc “Tại đây” không cho biết đích đến. Hãy mô tả nội dung hoặc nhiệm vụ của trang.

**Tạo liên kết không có `href`.** Thành phần chỉ phản ứng với nhấp chuột có thể kém truy cập và khó được thu thập dữ liệu. Dùng liên kết HTML thực cho điều hướng.

**Không cập nhật sau khi thay đổi URL.** HTML sitemap có thể giữ liên kết hỏng, URL cũ hoặc tên trang không còn đúng. Cần có quy trình đồng bộ với CMS và lịch phát hành.

**Cho rằng HTML sitemap bảo đảm lập chỉ mục.** Sitemap tạo thêm đường dẫn khám phá nhưng không quyết định chất lượng, canonical hoặc quyết định lập chỉ mục của công cụ tìm kiếm.

## 14. Ví dụ thực tế: tổ chức website thương mại điện tử

Một website bán thiết bị gia dụng có các khu vực sản phẩm, hướng dẫn và hỗ trợ. Người dùng phản ánh khó tìm trang bảo hành và hướng dẫn vệ sinh sản phẩm. Menu chính hiện chỉ có Sản phẩm, Khuyến mãi và Tin tức.

### 14.1. Đánh giá hiện trạng

Đội ngũ phát hiện:

- Trang bảo hành chỉ được liên kết từ một số trang sản phẩm.
- Hướng dẫn vệ sinh nằm rải rác trong blog.
- Một số trang sản phẩm không có liên kết đến hướng dẫn tương ứng.
- Footer có liên kết đến “Hỗ trợ” nhưng trang hỗ trợ chưa phân nhóm rõ.
- XML sitemap chứa các URL bài viết và sản phẩm chuẩn, nhưng người dùng không có trang tổng quan để duyệt các nội dung này.

### 14.2. Thiết kế hệ thống điều hướng

Đội ngũ quyết định:

- Giữ menu chính gọn với các khu vực Sản phẩm, Hướng dẫn và Hỗ trợ.
- Tạo HTML sitemap với các nhóm Sản phẩm, Hướng dẫn sử dụng, Bảo trì và Hỗ trợ.
- Đặt liên kết “Sơ đồ website” trong footer, gần khu vực hỗ trợ.
- Thêm breadcrumb cho trang sản phẩm và trang hướng dẫn.
- Liên kết từ trang sản phẩm đến hướng dẫn vệ sinh và chính sách bảo hành tương ứng.

### 14.3. Cấu trúc HTML sitemap minh họa

```text
Sơ đồ website
├── Sản phẩm
│   ├── Máy lọc không khí
│   ├── Máy hút bụi
│   └── Máy lọc nước
├── Hướng dẫn sử dụng
│   ├── Hướng dẫn lắp đặt
│   ├── Hướng dẫn vận hành
│   └── Câu hỏi thường gặp
├── Bảo trì và vệ sinh
│   ├── Vệ sinh máy lọc không khí
│   ├── Thay bộ lọc
│   └── Bảo dưỡng máy hút bụi
└── Hỗ trợ
    ├── Chính sách bảo hành
    ├── Chính sách đổi trả
    └── Liên hệ
```

### 14.4. Đo lường sau triển khai

Đội ngũ có thể theo dõi:

- Lượt xem HTML sitemap và lượt nhấp theo từng nhóm.
- Lượt truy cập trang bảo hành và hướng dẫn từ các đường dẫn mới.
- Số liên kết hỏng và URL chuyển hướng trong HTML sitemap.
- Số trang quan trọng không có liên kết nội bộ qua crawl.
- Hành trình từ trang sản phẩm đến hướng dẫn và hỗ trợ.
- Phản hồi người dùng về khả năng tìm thông tin.

Nếu người dùng vẫn không tìm thấy trang bảo hành, cần kiểm tra cả nhãn menu, vị trí liên kết, nội dung trang hỗ trợ và hành vi thực tế. Không nên mặc định thêm nhiều liên kết vào sitemap sẽ tự giải quyết vấn đề.

## 15. Checklist trước khi phát hành HTML sitemap

- [ ] Đã xác định nhu cầu người dùng cần được hỗ trợ bằng trang tổng quan.
- [ ] Nhóm liên kết phản ánh chủ đề và nhiệm vụ người dùng.
- [ ] Trang quan trọng có nhãn liên kết rõ ràng.
- [ ] URL được liệt kê là URL phù hợp, không lỗi và không phải biến thể kỹ thuật không cần thiết.
- [ ] HTML sitemap không sao chép máy móc toàn bộ XML sitemap.
- [ ] Menu chính vẫn gọn và hỗ trợ truy cập nhanh các khu vực cốt lõi.
- [ ] Breadcrumb và liên kết theo ngữ cảnh bổ trợ cho sitemap.
- [ ] Liên kết điều hướng dùng `href` hợp lệ.
- [ ] Heading, danh sách và landmark có cấu trúc dễ hiểu.
- [ ] Trang hoạt động bằng bàn phím và trên thiết bị di động.
- [ ] Có đường dẫn đến HTML sitemap từ vị trí người dùng dễ tìm.
- [ ] Có quy trình cập nhật khi URL hoặc cấu trúc website thay đổi.
- [ ] Đã kiểm tra liên kết hỏng, trang mồ côi và URL chuyển hướng.
- [ ] Có chỉ số hoặc phương pháp đánh giá hiệu quả sau phát hành.

## 16. Bài tập tự kiểm tra

Một website giáo dục có các khu vực khóa học, bài học, tài liệu tải xuống, hướng dẫn thanh toán và hỗ trợ học viên. Menu chính chỉ có “Khóa học”, “Tin tức” và “Liên hệ”. Người dùng thường hỏi cách tìm bài học cũ và chính sách hoàn phí.

**Yêu cầu:**

1. Đề xuất các nhóm chính cho HTML sitemap.
2. Chọn những liên kết nên nằm trong menu toàn cục.
3. Nêu vị trí đặt liên kết đến HTML sitemap.
4. Mô tả cách dùng breadcrumb và liên kết theo ngữ cảnh để hỗ trợ người học.
5. Đề xuất cách đo xem cấu trúc mới có giúp người dùng tìm bài học và chính sách hoàn phí tốt hơn không.

**Gợi ý tự đối chiếu:**

- HTML sitemap có thể chia thành Khóa học, Bài học và tài liệu, Thanh toán và chính sách, Hỗ trợ học viên.
- Menu toàn cục nên có các khu vực người dùng thường truy cập như Khóa học, Học tập, Hỗ trợ; không cần đưa mọi bài học vào menu.
- Liên kết đến sitemap có thể đặt trong footer hoặc trang trợ giúp.
- Breadcrumb có thể thể hiện Trang chủ > Khóa học > Tên khóa học > Bài học; trang bài học liên kết đến tài liệu và hỗ trợ liên quan.
- Theo dõi lượt nhấp theo nhóm, lượt xem trang đích, tìm kiếm nội bộ, phản hồi người dùng và số liên kết hỏng.

### Câu hỏi củng cố

**Câu 1.** HTML sitemap khác XML sitemap ở điểm nào?

**Gợi ý trả lời:** HTML sitemap là trang giao diện giúp người dùng tìm nội dung; XML sitemap là tệp dữ liệu liệt kê URL cho công cụ tìm kiếm xem xét khám phá. Hai loại có thể cùng tồn tại nhưng không thay thế nhau.

**Câu 2.** Vì sao không nên đưa mọi URL vào menu điều hướng chính?

**Gợi ý trả lời:** Menu chính cần ưu tiên khu vực cốt lõi và truy cập thường xuyên. Quá nhiều mục làm giao diện khó dùng; HTML sitemap có thể cung cấp danh sách rộng hơn theo nhóm.

**Câu 3.** Một trang có trong HTML sitemap nhưng không có liên kết nào khác dẫn đến. Trang đó đã có cấu trúc liên kết tốt chưa?

**Gợi ý trả lời:** Chưa chắc. HTML sitemap tạo một đường dẫn nhưng trang vẫn có thể thiếu liên kết theo ngữ cảnh hoặc vị trí trong danh mục. Cần xem vai trò và hành trình người dùng để bổ sung đường dẫn phù hợp.

**Câu 4.** Vì sao liên kết điều hướng nên dùng phần tử `<a>` với `href`?

**Gợi ý trả lời:** Nó cung cấp URL đích rõ ràng, hỗ trợ bàn phím và công nghệ hỗ trợ, đồng thời giúp trình thu thập dữ liệu nhận diện liên kết tốt hơn.

**Câu 5.** HTML sitemap có bảo đảm mọi URL trong danh sách được lập chỉ mục không?

**Gợi ý trả lời:** Không. Nó tạo đường dẫn khám phá và hỗ trợ người dùng, nhưng việc crawl và lập chỉ mục còn phụ thuộc khả năng truy cập, canonical, chỉ thị, nội dung và quyết định của công cụ tìm kiếm.

## 17. Nguồn tham khảo

- **Google Search Central – Links crawlable:** https://developers.google.com/search/docs/crawling-indexing/links-crawlable — cách tạo liên kết có thể được thu thập dữ liệu.
- **Google Search Central – Build and submit a sitemap:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap — cách tạo và gửi XML sitemap.
- **Google Search Central – Learn about sitemaps:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview — vai trò và giới hạn của sitemap trong tìm kiếm.
- **W3C WAI – Menus:** https://www.w3.org/WAI/tutorials/menus/ — hướng dẫn xây dựng menu và điều hướng dễ truy cập.
- **W3C WAI – Page Structure:** https://www.w3.org/WAI/tutorials/page-structure/ — cấu trúc trang, heading và landmark.
- **Schema.org – SiteNavigationElement:** https://schema.org/SiteNavigationElement — mô tả ngữ nghĩa cho thành phần điều hướng website.

Tài liệu của Google giải thích liên kết và XML sitemap trong quá trình tìm kiếm; tài liệu W3C tập trung vào khả năng truy cập và cấu trúc điều hướng. HTML sitemap nên được thiết kế trước hết để giúp người dùng tìm nội dung, sau đó mới đánh giá đóng góp của các liên kết vào khả năng khám phá URL.

## Kết luận

HTML sitemap cung cấp một trang tổng quan có tổ chức để người dùng tìm các khu vực và trang quan trọng. Menu chính hỗ trợ truy cập nhanh, menu theo khu vực và breadcrumb giữ ngữ cảnh, còn liên kết trong nội dung giúp người dùng đi đến thông tin bổ trợ đúng lúc. XML sitemap phục vụ việc cung cấp danh sách URL cho công cụ tìm kiếm và có vai trò kỹ thuật riêng. Khi kết hợp các thành phần này, hãy chọn lọc URL, nhóm theo nhu cầu, dùng liên kết HTML có `href`, giữ cấu trúc dễ truy cập và cập nhật sau mỗi thay đổi website. Đo lường bằng hành vi người dùng, crawl và dữ liệu tìm kiếm để biết cấu trúc có thực sự giúp tìm thấy nội dung hay không.
