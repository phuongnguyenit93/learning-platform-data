# Quản lý tiền tệ, địa chỉ, đơn vị, định dạng ngày và thông tin liên hệ theo văn hóa từng thị trường

Một website đa ngôn ngữ có thể dịch đúng từng câu nhưng vẫn tạo trải nghiệm sai nếu hiển thị giá bằng tiền tệ không phù hợp, dùng đơn vị đo xa lạ, đảo thứ tự địa chỉ, diễn giải ngày tháng gây nhầm lẫn hoặc trình bày số điện thoại không thể gọi từ thị trường của người dùng. Đây là những chi tiết thường bị xem như việc định dạng giao diện, trong khi chúng ảnh hưởng trực tiếp đến khả năng hiểu thông tin, niềm tin, quyết định mua hàng và khả năng liên hệ doanh nghiệp.

SEO quốc tế cần bảo đảm mỗi phiên bản thị trường có thông tin thực tế và cách trình bày phù hợp. Công cụ tìm kiếm có thể hiểu ngôn ngữ của trang, nhưng người dùng mới là người quyết định có tin giá, tìm được địa chỉ, hiểu kích thước sản phẩm và gọi được số liên hệ hay không. Một trang địa phương hóa tốt cần tách **dữ liệu gốc**, **quy tắc locale** và **giá trị thực tế theo thị trường**, sau đó hiển thị nhất quán trên nội dung, metadata, structured data và hệ thống giao dịch.

## 1. Phân biệt dữ liệu, locale và cách hiển thị

### 1.1. Dữ liệu gốc (canonical data)

Dữ liệu gốc là giá trị được lưu trong hệ thống theo một định dạng ổn định, không phụ thuộc cách trình bày cho từng thị trường. Ví dụ:

- Giá trị tiền tệ: số tiền và mã tiền tệ.
- Địa chỉ: các thành phần địa chỉ riêng biệt, không chỉ một chuỗi đã định dạng.
- Kích thước: giá trị số và đơn vị đo.
- Thời điểm: timestamp hoặc ngày giờ có múi giờ xác định.
- Số điện thoại: số quốc tế chuẩn hóa và phần mở rộng nếu có.

Không nên lưu duy nhất chuỗi hiển thị như “1.299,50 €” làm dữ liệu giá. Chuỗi đó không cho biết chắc chắn dấu chấm là phân cách hàng nghìn hay dấu thập phân nếu thiếu locale, cũng không thể dùng an toàn cho tính toán.

### 1.2. Locale

Locale là bộ quy tắc để định dạng và diễn giải dữ liệu cho một nhóm người dùng. Locale có thể ảnh hưởng đến:

- Dấu thập phân và dấu phân tách hàng nghìn.
- Vị trí ký hiệu tiền tệ.
- Định dạng ngày, giờ và tên tháng.
- Đơn vị đo lường mặc định.
- Thứ tự thành phần địa chỉ.
- Cách trình bày số điện thoại.
- Quy tắc viết hoa, dấu câu và một số quy ước văn hóa.

Ví dụ mã locale:

| Locale | Thị trường/ngôn ngữ | Ví dụ quy ước |
| --- | --- | --- |
| vi-VN | Tiếng Việt tại Việt Nam | VND, địa chỉ theo cách viết phổ biến tại Việt Nam, ngày-tháng-năm. |
| en-US | Tiếng Anh tại Hoa Kỳ | USD, tháng-ngày-năm trong nhiều ngữ cảnh, hệ đo lường customary. |
| en-GB | Tiếng Anh tại Vương quốc Anh | GBP, ngày-tháng-năm, hệ mét phổ biến nhưng miles vẫn dùng cho khoảng cách đường bộ. |
| de-DE | Tiếng Đức tại Đức | EUR, dấu phẩy thập phân và dấu chấm phân tách hàng nghìn. |
| ja-JP | Tiếng Nhật tại Nhật Bản | JPY, thứ tự địa chỉ và cách biểu thị ngày theo quy ước Nhật. |

Locale không tự quyết định giá bán, thuế, địa chỉ giao hàng hay số điện thoại của doanh nghiệp. Nó chủ yếu cung cấp quy tắc trình bày và diễn giải.

### 1.3. Thị trường và dữ liệu vận hành

Thị trường là nơi doanh nghiệp thực sự bán hàng hoặc cung cấp dịch vụ. Mỗi thị trường có thể có dữ liệu riêng:

- Bảng giá và tiền tệ giao dịch.
- Thuế và phí bắt buộc.
- Địa chỉ cửa hàng, văn phòng hoặc đơn vị phân phối.
- Phạm vi giao hàng và phương thức vận chuyển.
- Danh mục sản phẩm, kích thước hoặc phiên bản có sẵn.
- Giờ làm việc và kênh hỗ trợ.
- Số điện thoại và quy tắc gọi.

Không thể dùng locale để suy ra các dữ liệu này. Ví dụ, đổi locale từ en-US sang en-GB không tự động biến giá USD thành giá GBP theo tỷ giá hiện tại, cũng không tạo ra một địa chỉ trả hàng tại Anh.

### 1.4. Ba lớp cần được quản lý riêng

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Dữ liệu gốc | Giá trị thực là gì? | Giá 1299.5, currency EUR. |
| Locale | Trình bày giá trị như thế nào? | de-DE có thể hiển thị 1.299,50 €. |
| Thị trường | Giá trị nào áp dụng và doanh nghiệp phục vụ ở đâu? | Giá niêm yết Đức, VAT và điều kiện giao hàng tại Đức. |

Tách ba lớp giúp tránh việc đổi giao diện làm thay đổi nhầm dữ liệu hoặc hiển thị một chính sách không áp dụng cho người dùng.

## 2. Xây dựng mô hình dữ liệu đa thị trường

### 2.1. Lưu giá trị có cấu trúc

Với mỗi loại dữ liệu, lưu giá trị và thuộc tính cần thiết:

| Nhóm | Trường dữ liệu gợi ý | Ví dụ |
| --- | --- | --- |
| Tiền tệ | amount, currency, price_type, valid_from, valid_until | 1299.50, EUR, sale_price. |
| Địa chỉ | country_code, postal_code, locality, administrative_area, street, building, unit | DE, 10115, Berlin, Invalidenstraße 10. |
| Đơn vị | value, unit_code, measurement_type, precision | 12.5, kg, mass, 1 decimal. |
| Ngày/giờ | date, time, timezone, calendar, locale | 2026-12-15, 09:30, Europe/Berlin. |
| Điện thoại | E.164 number, extension, contact_type, country_code | +4930123456, ext 204. |

Tên trường là ví dụ thiết kế, không phải một schema bắt buộc. Hãy điều chỉnh theo CMS, ERP, PIM, CRM và hệ thống thương mại đang dùng.

### 2.2. Tách dữ liệu chuẩn khỏi chuỗi hiển thị

Ví dụ một bản ghi giá có các trường product_id, market, amount, currency, price_type, valid_from và valid_until. Giá trị số và mã tiền tệ được lưu riêng; giao diện de-DE có thể định dạng amount thành “1.299,50 €” nhưng dữ liệu giao dịch vẫn giữ số và mã tiền tệ riêng. Không lưu chuỗi đã định dạng làm nguồn để tính thuế, giảm giá hoặc tổng đơn.

### 2.3. Có nguồn dữ liệu chuẩn cho từng nhóm

Không nhất thiết mọi dữ liệu đều đến từ một hệ thống duy nhất. Có thể phân công:

- ERP hoặc hệ thống commerce quản lý giá, thuế và tồn kho.
- PIM quản lý kích thước, trọng lượng và thông số sản phẩm.
- CRM hoặc contact management quản lý số liên hệ.
- Location management quản lý địa chỉ và giờ của cơ sở.
- CMS quản lý nội dung, locale và bản dịch.

Điều quan trọng là mỗi trường có nguồn có thẩm quyền, người sở hữu và quy tắc đồng bộ. Không để biên tập viên tự nhập lại giá hoặc số điện thoại vào hàng chục trang nếu dữ liệu đã có trong hệ thống vận hành.

### 2.4. Quản lý phiên bản và lịch hiệu lực

Một giá, giờ mở cửa hoặc địa chỉ có thể thay đổi theo thời gian. Nên lưu giá trị hiện tại, ngày bắt đầu hiệu lực, ngày hết hiệu lực nếu có, thị trường áp dụng, nguồn và người phê duyệt, cùng lịch sử thay đổi. Điều này giúp tránh hiển thị giá cũ, số điện thoại cũ hoặc giờ mở cửa đã hết hạn trong trang SEO, structured data, feed sản phẩm và email.

## 3. Quản lý tiền tệ và giá theo thị trường

### 3.1. Phân biệt mã tiền tệ và ký hiệu

Mỗi loại tiền tệ cần được nhận diện bằng mã ISO 4217, ví dụ:

- VND — đồng Việt Nam.
- USD — đô la Mỹ.
- GBP — bảng Anh.
- EUR — euro.
- JPY — yên Nhật.
- CAD — đô la Canada.

Ký hiệu như “$” có thể được dùng ở nhiều quốc gia. Chỉ hiển thị “$99” có thể gây nhầm USD, CAD, AUD hoặc NZD. Khi có nguy cơ nhầm lẫn, ghi rõ mã tiền tệ hoặc tên tiền tệ, đặc biệt ở trang giá, checkout và điều khoản thanh toán.

### 3.2. Định dạng số và vị trí ký hiệu

Cùng một giá trị có thể được hiển thị khác nhau theo locale:

| Locale | Giá trị gốc | Ví dụ hiển thị |
| --- | --- | --- |
| en-US | 1234.56 USD | $1,234.56 |
| de-DE | 1234.56 EUR | 1.234,56 € |
| fr-FR | 1234.56 EUR | 1 234,56 € |
| vi-VN | 1234567 VND | Ví dụ có thể hiển thị 1.234.567 ₫ theo quy ước của website. |
| ja-JP | 1234 JPY | ¥1,234 |

Đây là ví dụ định dạng, không phải báo giá hoặc quy tắc làm tròn bắt buộc. Hãy dùng thư viện locale/ICU/CLDR thay vì tự nối ký hiệu và dấu phân cách bằng chuỗi.

### 3.3. Không nhầm định dạng với chuyển đổi tỷ giá

Có hai thao tác khác nhau:

1. **Định dạng:** hiển thị cùng một giá trị tiền tệ theo quy ước locale.
2. **Chuyển đổi:** tính giá trị mới theo tỷ giá và chính sách giá của thị trường.

Ví dụ, 100 USD không thể đổi thành một số tiền EUR chỉ bằng cách thay ký hiệu “$” thành “€”. Nếu doanh nghiệp bán tại Đức, giá EUR cần được xác định bởi bảng giá, tỷ giá, biên lợi nhuận, thuế và chiến lược thương mại đã phê duyệt.

Không lấy tỷ giá thị trường theo thời gian thực để tự động thay giá niêm yết nếu hệ thống kinh doanh chưa cho phép. Giá có thể cần cố định theo kỳ, theo hợp đồng hoặc theo quy định địa phương.

### 3.4. Giá trước thuế, sau thuế và phí

Quy tắc hiển thị giá phụ thuộc thị trường và loại khách hàng. Cần xác định:

- Giá hiển thị đã gồm thuế hay chưa.
- Loại thuế và thuế suất áp dụng.
- Phí vận chuyển, xử lý hoặc lắp đặt.
- Phí bắt buộc khác.
- Giá dành cho người tiêu dùng hay doanh nghiệp.
- Thời điểm và điều kiện khuyến mãi.

Không chỉ đổi ký hiệu tiền tệ mà giữ nguyên cách hiển thị thuế của thị trường khác. Trang giá và checkout cần dùng cùng một logic để người dùng không thấy một mức giá trên trang SEO rồi một tổng tiền bất ngờ ở bước thanh toán.

### 3.5. Hiển thị giá khuyến mãi có căn cứ

Nếu có giá gốc và giá khuyến mãi, cần lưu giá gốc thực tế, giá bán hiện tại, thời hạn khuyến mãi, thị trường áp dụng, điều kiện và giới hạn. Không gạch giá giả để tạo cảm giác giảm giá. Không để structured data khai báo giá khuyến mãi sau khi chương trình kết thúc hoặc khi giá hiển thị trên trang đã thay đổi.

### 3.6. Structured data cho giá

Ví dụ Product/Offer JSON-LD:

```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy pha cà phê Aster One",
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/de/aster-one/",
    "price": "1299.50",
    "priceCurrency": "EUR",
    "availability": "https://schema.org/InStock"
  }
}
```

Đây là ví dụ giả định. Giá và tiền tệ phải khớp với nội dung hiển thị và thị trường mà URL phục vụ. Giá trong structured data không được khác trang chỉ vì một hệ thống format hoặc đồng bộ bị lỗi.

### 3.7. SEO và nội dung giá

Để người dùng và công cụ tìm kiếm hiểu giá:

- Ghi rõ mã tiền tệ hoặc ngữ cảnh quốc gia.
- Đặt giá gần CTA và thông tin điều kiện mua.
- Nêu rõ thuế/phí nếu có ý nghĩa với quyết định.
- Không để giá chỉ xuất hiện trong ảnh.
- Đồng bộ giá trên trang, feed, structured data và checkout.
- Cập nhật sitemap/lastmod chỉ khi nội dung thực sự được cập nhật theo chính sách site.

Không tạo URL mới cho mỗi tỷ giá hoặc mỗi biến thể hiển thị. Phiên bản thị trường cần URL ổn định và dữ liệu thương mại đúng.

## 4. Quản lý địa chỉ theo quy ước từng quốc gia

### 4.1. Địa chỉ không có một thứ tự chung toàn cầu

Các quốc gia khác nhau về thứ tự tên người nhận, số nhà, đường, khu vực và mã bưu chính; tên và cấp hành chính; cách viết số nhà, căn hộ, tầng hoặc tòa nhà; vị trí mã bưu chính; việc có sử dụng mã bưu chính hay không; và cách ghi tên địa phương bằng chữ Latin hoặc hệ chữ bản địa.

Không nên tạo một mẫu địa chỉ cố định kiểu “Street, City, State, ZIP” rồi bắt mọi thị trường điền vào. Cấu trúc đó không phù hợp với nhiều quốc gia.

### 4.2. Lưu địa chỉ thành các trường

Một mô hình linh hoạt có thể gồm:

- recipient hoặc organization.
- address_line_1 và address_line_2.
- building, floor, unit.
- dependent_locality hoặc district.
- locality/city.
- administrative_area/state/province.
- postal_code.
- country_code.

Không phải quốc gia nào cũng dùng tất cả trường. Không bắt buộc postal_code nếu thị trường hoặc địa chỉ cụ thể không có mã bưu chính. Cần cho phép trường tùy chọn và nhãn hiển thị theo quốc gia.

### 4.3. Ví dụ khác biệt cách trình bày

| Thị trường | Thành phần thường cần | Lưu ý |
| --- | --- | --- |
| Việt Nam | Người nhận, số nhà/đường, phường/xã, quận/huyện, tỉnh/thành, quốc gia | Thứ tự có thể khác giữa form giao hàng và cách viết địa chỉ bưu chính; dùng dữ liệu hành chính hiện hành. |
| Hoa Kỳ | Người nhận, street address, apartment/suite, city, state, ZIP Code | State và ZIP Code có vai trò quan trọng trong định tuyến. |
| Vương quốc Anh | Người nhận, số nhà/đường, locality, post town, postcode | Postcode thường được dùng để xác định khu vực giao hàng. |
| Nhật Bản | Mã bưu chính, tỉnh, thành phố/quận, khu vực, block/lot, tòa nhà/phòng | Thứ tự địa chỉ và cách viết có thể khác cách trình bày phương Tây. |
| Đức | Người nhận, đường và số nhà, postal code, thành phố, quốc gia | Số nhà thường đứng sau tên đường. |

Đây là mô hình khái quát. Hệ thống giao hàng phải tuân theo chuẩn của nhà vận chuyển và quy định địa phương.

### 4.4. Không làm mất địa chỉ gốc

Nên lưu địa chỉ gốc do khách hàng hoặc đơn vị vận hành cung cấp, địa chỉ đã xác minh/chuẩn hóa, chuỗi hiển thị theo locale và kết quả xác thực hoặc geocoding nếu có. Không tự động dịch tên đường, tên tòa nhà hoặc tên người nhận nếu việc đó làm mất khả năng tìm kiếm/giao hàng. Có thể lưu thêm dạng Latin/transliteration để hỗ trợ hệ thống quốc tế, nhưng giữ nguyên tên chính thức.

### 4.5. Địa chỉ trên trang SEO và LocalBusiness

Với doanh nghiệp có địa điểm thực tế:

- Dùng địa chỉ công khai chính xác trên location page.
- Phân biệt địa chỉ trụ sở, cửa hàng, kho và địa chỉ trả hàng.
- Không hiển thị địa chỉ kho riêng tư nếu khách hàng không được đến.
- Không dùng địa chỉ ảo làm địa điểm tiếp khách.
- Địa chỉ trong structured data phải khớp nội dung hiển thị.

Ví dụ PostalAddress:

```json
{
  "@type": "PostalAddress",
  "streetAddress": "10 Invalidenstraße",
  "postalCode": "10115",
  "addressLocality": "Berlin",
  "addressCountry": "DE"
}
```

Địa chỉ trên chỉ là ví dụ định dạng. Không dùng dữ liệu giả định làm địa chỉ doanh nghiệp thật.

### 4.6. Địa chỉ trong biểu mẫu và trải nghiệm người dùng

Form nhập địa chỉ cần:

- Chọn quốc gia trước hoặc cho phép hệ thống suy ra có thể chỉnh sửa.
- Thay đổi nhãn và thứ tự trường theo quốc gia.
- Không bắt buộc trường không áp dụng.
- Có gợi ý định dạng nhưng không từ chối hợp lệ chỉ vì khác mẫu.
- Cho phép nhập dấu và ký tự bản địa.
- Hiển thị bản xem trước địa chỉ trước khi xác nhận.
- Hỗ trợ địa chỉ giao hàng và địa chỉ hóa đơn khác nhau.

Một form quá cứng có thể khiến người dùng không thể nhập địa chỉ hợp lệ, làm giảm tỷ lệ chuyển đổi và tăng yêu cầu hỗ trợ.

## 5. Quản lý đơn vị đo lường

### 5.1. Phân biệt hệ đo lường

Một số thị trường chủ yếu dùng hệ mét; một số dùng hệ đo lường customary hoặc kết hợp. Website có thể cần hiển thị chiều dài (mm, cm, m, inch, feet), khối lượng (g, kg, oz, lb), dung tích (ml, l, US fluid ounce, gallon), nhiệt độ (°C, °F), diện tích (m², ft²) và vận tốc (km/h, mph).

Không giả định tất cả người dùng tiếng Anh đều dùng hệ đo lường giống nhau. en-US và en-GB có nhiều khác biệt về đơn vị dù cùng ngôn ngữ.

### 5.2. Lưu giá trị và đơn vị riêng biệt

Ví dụ, một bản ghi sản phẩm lưu weight.value = 12.5, weight.unit = kg, width.value = 60 và width.unit = cm. Giao diện có thể chuyển đổi sang lb và inch khi phù hợp, nhưng dữ liệu gốc vẫn giữ giá trị chuẩn. Cần ghi rõ đơn vị cạnh con số; không để “12.5” đứng một mình trong bảng thông số.

### 5.3. Chuyển đổi đơn vị chính xác

Một số hệ số cơ bản:

- 1 inch = 2,54 cm.
- 1 foot = 0,3048 m.
- 1 pound = 0,45359237 kg.
- 1 mile = 1,609344 km.
- Fahrenheit = Celsius × 9/5 + 32.

Ví dụ 60 cm tương đương khoảng 23,62 inch. Có thể làm tròn hiển thị thành 23,6 inch nếu độ chính xác đó phù hợp với sản phẩm.

Không làm tròn quá sớm trong quá trình tính toán. Giữ độ chính xác ở dữ liệu gốc, chỉ làm tròn ở lớp hiển thị theo yêu cầu sản phẩm và thị trường.

### 5.4. Không phải mọi đơn vị cùng tên đều tương đương

Một số đơn vị có biến thể theo hệ thống:

- US gallon và Imperial gallon khác nhau.
- US fluid ounce và Imperial fluid ounce khác nhau.
- Tấn metric, short ton và long ton khác nhau.
- Cup có thể khác theo quy ước quốc gia và lĩnh vực.

Khi có thể gây nhầm lẫn, ghi rõ loại đơn vị. Không chuyển một con số gallon mà không biết nó thuộc hệ nào.

### 5.5. Giữ độ chính xác theo ngữ cảnh

Độ chính xác cần dựa trên mục đích:

- Kích thước đồ nội thất: có thể cần một chữ số thập phân theo inch hoặc cm.
- Khối lượng hàng vận chuyển: có thể cần độ chính xác khác với khối lượng hiển thị cho khách.
- Thành phần dinh dưỡng: tuân thủ quy định nhãn hàng hóa.
- Thông số kỹ thuật: giữ dung sai và độ chính xác của nhà sản xuất.

Không tự làm tròn thông số theo cách khiến sản phẩm có vẻ nhỏ hơn, nhẹ hơn hoặc mạnh hơn thực tế.

### 5.6. Hiển thị song song hai hệ đo

Với sản phẩm quốc tế, có thể hiển thị cả hai:

| Thuộc tính | Hệ mét | Hệ imperial |
| --- | --- | --- |
| Chiều rộng | 60 cm | 23,6 in |
| Chiều sâu | 45 cm | 17,7 in |
| Khối lượng | 12,5 kg | 27,6 lb |

Chỉ dùng bảng chuyển đổi khi giúp người mua so sánh. Tránh hiển thị quá nhiều chữ số hoặc hai hệ đo ở mọi dòng nếu làm trang khó đọc.

## 6. Định dạng ngày, giờ và múi giờ

### 6.1. Tránh định dạng ngày mơ hồ

Chuỗi 03/04/2026 có thể được hiểu là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy locale. Với ngày quan trọng như hạn đăng ký, ngày giao hàng, ngày sự kiện và thời hạn khuyến mãi, nên dùng tên tháng hoặc cách trình bày không mơ hồ.

Ví dụ:

| Locale | Ví dụ ngày hiển thị |
| --- | --- |
| en-US | April 3, 2026 |
| en-GB | 3 April 2026 |
| vi-VN | 3 tháng 4 năm 2026 |
| ja-JP | 2026年4月3日 |

Các ví dụ cùng biểu diễn ngày 3 tháng 4 năm 2026.

### 6.2. Lưu ngày và thời điểm đúng loại

Phân biệt:

- **Date-only:** ngày lịch, không có giờ hoặc múi giờ, ví dụ ngày sinh hoặc ngày hết hạn theo lịch.
- **Local date-time:** thời điểm địa phương cần gắn với múi giờ.
- **Instant/timestamp:** một thời điểm xác định trên dòng thời gian, thường lưu UTC.

Không chuyển date-only sang UTC rồi hiển thị lại theo múi giờ khác nếu nghiệp vụ yêu cầu giữ nguyên ngày lịch. Ngày sinh “3 tháng 4” không nên thành “2 tháng 4” chỉ vì chuyển múi giờ.

### 6.3. Lưu múi giờ có định danh

Với lịch hẹn, sự kiện hoặc giờ mở cửa, lưu múi giờ theo IANA time zone, ví dụ:

- Asia/Ho_Chi_Minh.
- America/New_York.
- Europe/London.
- Europe/Berlin.
- Asia/Tokyo.

Không chỉ lưu một offset như UTC+7 nếu cần xử lý lịch trong khu vực có thay đổi giờ mùa hè. Offset cố định không biểu diễn đầy đủ quy tắc múi giờ theo ngày.

### 6.4. Giờ mùa hè (DST)

Một số khu vực thay đổi offset theo mùa, một số không. Khi hiển thị lịch:

- Lưu múi giờ IANA của địa điểm sự kiện/cơ sở.
- Tính giờ theo quy tắc múi giờ ở ngày diễn ra.
- Không giả định một offset cố định quanh năm.
- Kiểm tra giờ địa phương sau khi thay đổi DST.
- Hiển thị rõ tên múi giờ khi người dùng ở nhiều quốc gia.

Ví dụ, một webinar tổ chức lúc 09:00 Europe/London cần được hiển thị theo ngày cụ thể; không cố định là UTC+0 quanh năm.

### 6.5. Định dạng giờ 12 giờ và 24 giờ

Một số locale thường dùng đồng hồ 12 giờ với AM/PM; nhiều locale khác dùng 24 giờ. Ví dụ: 2:30 PM và 14:30. Không chỉ thay dấu giờ mà bỏ mất AM/PM. Với thông tin giao dịch, lịch hẹn và giờ đóng cửa, cách trình bày phải rõ ràng và nhất quán.

### 6.6. Ngày lễ và lịch địa phương

Lịch nghỉ, ngày lễ và mùa vụ khác nhau giữa thị trường. Website cần kiểm tra ngày lễ quốc gia và địa phương, ngày nghỉ của doanh nghiệp hoặc đối tác vận chuyển, giờ mở cửa đặc biệt, thời hạn đặt hàng để giao trước lễ, mùa bán hàng và thời điểm khuyến mãi. Không dùng một lịch ngày lễ toàn cầu cho mọi thị trường. Nếu trang công bố ngày giao hàng hoặc giờ hoạt động, phải lấy từ lịch vận hành thực tế.

## 7. Quản lý số điện thoại và thông tin liên hệ

### 7.1. Lưu số điện thoại theo định dạng chuẩn quốc tế

E.164 là định dạng số điện thoại quốc tế thường dùng, gồm dấu cộng, mã quốc gia và số thuê bao, không chứa cách trình bày cục bộ; tổng độ dài số không vượt quá 15 chữ số, không tính dấu cộng. Ví dụ giả định:

```text
+84901234567
+442079460123
+14155550123
```

Định dạng này phù hợp để lưu trữ, đối chiếu và tạo liên kết gọi điện. Cần dùng thư viện xử lý số điện thoại có nhận biết quốc gia để xác thực, không tự ghép mã quốc gia với chuỗi người dùng nhập.

### 7.2. Tách số chuẩn và số hiển thị

Nên lưu số điện thoại chuẩn E.164, mã quốc gia, số máy lẻ nếu có, loại liên hệ (bán hàng, hỗ trợ, cửa hàng, báo chí hoặc khẩn cấp), giờ tiếp nhận, ngôn ngữ hỗ trợ và thị trường áp dụng. Giao diện có thể hiển thị số theo cách quen thuộc tại địa phương, nhưng liên kết gọi cần dùng số chuẩn phù hợp.

### 7.3. Trunk prefix và số nội hạt

Số điện thoại quốc gia có thể có tiền tố quay số nội hạt (trunk prefix) không được dùng giống nhau khi gọi quốc tế. Không tự xóa hoặc thêm số 0 dựa trên quy tắc của một quốc gia cho mọi quốc gia khác.

Dùng thư viện như libphonenumber để phân tích số theo quốc gia, xác thực định dạng và tạo dạng quốc tế. Việc một số đúng định dạng không bảo đảm số đó đang hoạt động hoặc thuộc doanh nghiệp.

### 7.4. Số tổng đài, số địa phương và số tracking

Doanh nghiệp có thể dùng số trực tiếp của chi nhánh, tổng đài trung tâm, số miễn phí tại thị trường hoặc số tracking để đo nguồn cuộc gọi. Mỗi số cần có mục đích rõ. Nếu số tracking được hiển thị, phải bảo đảm định tuyến đúng và không khiến người dùng gọi nhầm. Giữ nguồn chuẩn để xác minh số thực tế của doanh nghiệp.

### 7.5. Giờ liên hệ và ngôn ngữ hỗ trợ

Không chỉ hiển thị một số điện thoại quốc tế mà bỏ qua thời gian tiếp nhận. Cần cho biết giờ làm việc theo múi giờ nào, ngày làm việc và ngày nghỉ, có hỗ trợ ngoài giờ hay không, có hỗ trợ ngôn ngữ của trang hay không, và có phí cuộc gọi quốc tế hoặc số miễn phí trong nước hay không nếu có liên quan.

Nếu trang tiếng Nhật chỉ có tổng đài hỗ trợ tiếng Anh trong giờ Hoa Kỳ, cần nói rõ để người dùng không kỳ vọng sai.

### 7.6. Thông tin liên hệ trong SEO và structured data

Với trang địa điểm, thông tin liên hệ nên hiển thị rõ trên trang, khớp dữ liệu nguồn và hồ sơ địa phương, dùng đúng số của cơ sở hoặc mô tả rõ tổng đài, có liên kết tel: phù hợp trên thiết bị di động và được đánh dấu trong structured data khi thuộc tính áp dụng.

Không thêm số điện thoại giả hoặc số không thể kết nối chỉ để lấp đầy schema. Không dùng một số duy nhất cho mọi quốc gia nếu người dùng sẽ không gọi được hoặc không được định tuyến phù hợp.

## 8. Điều chỉnh theo văn hóa và khả năng tiếp cận

### 8.1. Văn hóa không chỉ là dịch ngôn ngữ

Thông tin có thể đúng về dữ liệu nhưng cách trình bày vẫn không phù hợp. Cần xem cách xưng hô và mức độ trang trọng, cách viết tên người và tên tổ chức, thứ tự họ/tên, cách gọi chức danh, hình ảnh và ví dụ phù hợp thị trường, cách thể hiện giá/khuyến mãi/CTA và quy tắc lịch sự trong thông tin liên hệ.

Không suy diễn văn hóa theo khuôn mẫu. Hãy kiểm tra với người biên tập hoặc chuyên gia thị trường và dữ liệu khách hàng thực tế.

### 8.2. Tên riêng và transliteration

Tên người, tên đường, tổ chức và địa điểm nên được lưu ở dạng chính thức. Có thể cung cấp transliteration hoặc cách viết Latin bổ sung khi cần tìm kiếm, nhưng không thay thế tên gốc nếu làm sai danh tính hoặc gây khó khăn cho người địa phương.

### 8.3. Khả năng tiếp cận

Các trường giá, ngày, đơn vị và địa chỉ phải có nhãn rõ ràng cho trình đọc màn hình. Không chỉ dùng màu sắc hoặc biểu tượng để phân biệt giá gốc và giá giảm, đơn vị đo, ngày hết hạn, giờ địa phương, số điện thoại và loại liên hệ. Dùng định dạng văn bản có thể đọc được, không chỉ đưa thông tin vào hình ảnh hoặc canvas không có nội dung thay thế.

### 8.4. Không dùng biểu tượng văn hóa thay cho dữ liệu

Không dùng cờ quốc gia làm cách duy nhất để biểu thị ngôn ngữ hoặc tiền tệ. Cờ không thể thay cho mã tiền tệ, tên ngôn ngữ hoặc thị trường. Ghi nhãn bằng văn bản để người dùng hiểu rõ.

## 9. Ảnh hưởng đến SEO và trải nghiệm tìm kiếm

### 9.1. Nội dung hiển thị cần khớp dữ liệu có cấu trúc

Nếu trang hiển thị giá 1.299,50 EUR nhưng JSON-LD khai báo 1.299 USD, công cụ tìm kiếm và người dùng có thể nhận tín hiệu mâu thuẫn. Tương tự, địa chỉ, giờ hoạt động, trọng lượng và số liên hệ cần khớp dữ liệu thật.

Thiết lập quy trình để sinh structured data từ cùng nguồn dữ liệu với nội dung, dùng mã tiền tệ ISO thay cho ký hiệu mơ hồ trong priceCurrency, dùng địa chỉ đúng với thị trường và địa điểm, ghi số điện thoại theo định dạng có thể xác minh, và chỉ đánh dấu giá trị thực sự hiển thị và áp dụng.

### 9.2. Dùng thuộc tính phù hợp trong structured data

Một số thuộc tính liên quan:

- price và priceCurrency trong Offer.
- PostalAddress cho địa chỉ.
- telephone cho số liên hệ.
- openingHoursSpecification cho giờ mở cửa.
- Các thuộc tính kích thước/trọng lượng phù hợp với loại dữ liệu và schema được hỗ trợ.

Không tạo schema riêng cho mọi cách hiển thị nếu dữ liệu thực tế giống nhau. Structured data cần mô tả thực thể và nội dung của URL đó.

### 9.3. Tránh nội dung chỉ thay định dạng

Hai URL thị trường không trở thành nội dung hữu ích riêng chỉ vì một trang hiển thị “$1,299” và trang kia “£1,299”. Cần bảo đảm giá, thuế, sản phẩm, giao hàng, bảo hành và thông tin hỗ trợ thực sự áp dụng cho thị trường.

Nếu các khác biệt chỉ là cách trình bày của cùng một nội dung và không có nhu cầu URL riêng, hãy cân nhắc dùng một phiên bản chung với định dạng phù hợp người dùng thay vì tạo nhiều URL gần như trùng lặp.

### 9.4. Tính nhất quán NAP và tín hiệu địa phương

Với doanh nghiệp có cửa hàng hoặc văn phòng tiếp khách, địa chỉ và số điện thoại trên trang location phải đúng; tên, địa chỉ và điện thoại trên hồ sơ địa phương cần nhất quán về ý nghĩa; cần phân biệt số tổng đài và số chi nhánh; giờ hoạt động phải khớp lịch thực tế; không dùng địa chỉ kho hoặc văn phòng ảo làm cửa hàng.

Khác biệt trình bày hợp lệ không nhất thiết là lỗi NAP; điều quan trọng là các nguồn cùng mô tả đúng một cơ sở.

## 10. Triển khai trong CMS và hệ thống kỹ thuật

### 10.1. Dùng locale-aware formatting

Ưu tiên thư viện và chuẩn quốc tế đã được kiểm thử như:

- Unicode CLDR/ICU cho quy tắc locale, tiền tệ, số, ngày, giờ và đơn vị.
- Intl API trong môi trường JavaScript khi phù hợp.
- Thư viện chuyên dụng như libphonenumber cho số điện thoại.
- Dữ liệu địa chỉ và validator phù hợp với quốc gia/nhà vận chuyển.

Không tự viết hàng loạt quy tắc format bằng các phép thay dấu phẩy/chấm hoặc regex đơn giản. Các quy tắc locale có nhiều ngoại lệ và có thể được cập nhật.

### 10.2. Ví dụ định dạng tiền tệ trong JavaScript

```javascript
const amount = 1234.56;
const usPrice = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD"
}).format(amount);
const germanPrice = new Intl.NumberFormat("de-DE", {
  style: "currency",
  currency: "EUR"
}).format(amount);
console.log(usPrice);
console.log(germanPrice);
```

Ví dụ minh họa định dạng locale. Trong ứng dụng thật, amount và currency phải lấy từ giá đã được xác định cho thị trường; không dùng cùng một amount rồi đổi currency để giả lập chuyển đổi tỷ giá.

### 10.3. Ví dụ định dạng ngày

```javascript
const date = new Date("2026-04-03T12:00:00Z");
const usDate = new Intl.DateTimeFormat("en-US", {
  dateStyle: "long",
  timeZone: "America/New_York"
}).format(date);
const ukDate = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "long",
  timeZone: "Europe/London"
}).format(date);
console.log(usDate);
console.log(ukDate);
```

Đây là một timestamp cụ thể được định dạng theo múi giờ đã chọn. Với ngày lịch không có giờ, hãy dùng kiểu dữ liệu date-only và tránh chuyển đổi múi giờ không cần thiết.

### 10.4. Ví dụ hiển thị đơn vị

```javascript
const length = 60;
const metric = new Intl.NumberFormat("en-GB", {
  style: "unit",
  unit: "centimeter",
  unitDisplay: "short"
}).format(length);
console.log(metric);
```

Khả năng hỗ trợ đơn vị phụ thuộc runtime và dữ liệu ICU. Nếu cần chuyển đổi đơn vị, thực hiện phép tính bằng giá trị gốc và hệ số chuẩn trước khi định dạng.

### 10.5. Quy tắc cho CMS

CMS nên hỗ trợ locale mặc định và locale fallback, nội dung dịch và nội dung địa phương hóa riêng, dữ liệu thị trường có nguồn và ngày hiệu lực, định dạng theo locale nhưng không làm thay đổi dữ liệu gốc, trạng thái thiếu bản dịch hoặc thiếu dữ liệu thị trường, workflow phê duyệt giá/địa chỉ/đơn vị/liên hệ và quan hệ giữa các phiên bản nội dung.

Không tự động fallback giá, số điện thoại hoặc chính sách từ thị trường khác khi thiếu dữ liệu. Fallback ngôn ngữ cho một đoạn mô tả có thể chấp nhận trong một số trường hợp; fallback dữ liệu giao dịch sai thị trường có thể gây thiệt hại.

## 11. Quy trình kiểm tra chất lượng theo thị trường

### Bước 1: Xác định locale và market

Ghi rõ ngôn ngữ và locale, quốc gia/khu vực áp dụng, nhóm khách hàng, sản phẩm/dịch vụ được cung cấp và nguồn dữ liệu vận hành.

### Bước 2: Kiểm tra tiền tệ và giá

- Mã tiền tệ đúng.
- Giá trị có hiệu lực.
- Giá trước/sau thuế đúng quy định và cách công bố.
- Giá khuyến mãi còn thời hạn.
- Structured data khớp nội dung.
- Checkout dùng cùng logic.

### Bước 3: Kiểm tra địa chỉ

- Trường địa chỉ đúng theo quốc gia.
- Không bắt buộc trường không áp dụng.
- Giữ nguyên tên riêng và ký tự địa phương.
- Mã bưu chính hợp lệ nếu có.
- Địa chỉ hiển thị khớp dữ liệu giao hàng hoặc location page.

### Bước 4: Kiểm tra đơn vị

- Loại đơn vị phù hợp thị trường.
- Hệ đơn vị được ghi rõ.
- Chuyển đổi chính xác.
- Làm tròn phù hợp ngữ cảnh.
- Structured data và bảng thông số khớp nhau.

### Bước 5: Kiểm tra ngày, giờ và múi giờ

- Không có định dạng ngày mơ hồ.
- Giờ có múi giờ khi cần.
- DST được xử lý theo ngày và địa điểm.
- Ngày lễ và giờ đặc biệt đúng thị trường.
- Thời hạn giá và giao hàng được hiển thị rõ.

### Bước 6: Kiểm tra liên hệ

- Số đúng quốc gia và đúng loại liên hệ.
- Số chuẩn E.164 được phân tích đúng.
- Số máy lẻ không bị mất.
- Link tel: hoạt động.
- Giờ và ngôn ngữ hỗ trợ được nêu rõ.

### Bước 7: Kiểm tra SEO và dữ liệu hiển thị

- Nội dung và structured data khớp nhau.
- Canonical và hreflang trỏ đến phiên bản phù hợp.
- Trang có thể crawl và index.
- Giá và thông tin quan trọng không chỉ nằm trong ảnh.
- Các liên kết nội bộ không dẫn sang thị trường sai.

### Bước 8: Kiểm tra với người dùng bản địa

Nhờ người có năng lực ngôn ngữ và hiểu thị trường kiểm tra cách đọc giá, cách nhập và hiểu địa chỉ, đơn vị và thông số, ngày/giờ/múi giờ, số liên hệ và giờ hỗ trợ, cùng cách diễn đạt có tự nhiên và tôn trọng văn hóa hay không.

## 12. Ví dụ thực hành: cùng một sản phẩm ở ba thị trường

Ví dụ sau là dữ liệu giả định để minh họa cách phối hợp giá, đơn vị, ngày và liên hệ.

### 12.1. Bối cảnh

Một doanh nghiệp bán máy lọc không khí tại Việt Nam, Hoa Kỳ và Đức. Sản phẩm có cùng mã model nhưng giá, điện áp, phụ kiện và hỗ trợ khác nhau.

| Trường | Việt Nam | Hoa Kỳ | Đức |
| --- | --- | --- | --- |
| Locale | vi-VN | en-US | de-DE |
| Currency | VND | USD | EUR |
| Đơn vị chiều dài | cm | inch (có thể kèm cm) | cm |
| Trọng lượng | kg | lb (có thể kèm kg) | kg |
| Định dạng ngày | ngày/tháng/năm | tháng/ngày/năm trong nhiều ngữ cảnh | ngày.tháng.năm |
| Số hỗ trợ | Số Việt Nam | Số Hoa Kỳ | Số Đức |

### 12.2. Quyết định dữ liệu

Hệ thống lưu Product ID chung để nhận diện cùng model, giá và currency riêng theo thị trường, thông số chuẩn bằng hệ mét, điện áp/phụ kiện và biến thể SKU theo thị trường, ngày hiệu lực của giá, số liên hệ và giờ hỗ trợ theo thị trường.

Không dùng một giá gốc rồi đổi ký hiệu tiền tệ. Không hiển thị cùng một thông số điện áp nếu sản phẩm có phiên bản kỹ thuật khác nhau.

### 12.3. Hiển thị thông tin

Trang Việt Nam hiển thị giá VND và thông số phù hợp người mua trong nước. Trang Hoa Kỳ hiển thị USD, đơn vị inch/lb khi hữu ích và thông tin bảo hành Hoa Kỳ. Trang Đức hiển thị EUR theo locale de-DE, thông tin giao hàng và chính sách áp dụng tại Đức.

Nếu ngày khuyến mãi kết thúc lúc nửa đêm theo giờ địa phương, hệ thống cần lưu đúng múi giờ thị trường. Không dùng múi giờ máy chủ để tính thời điểm kết thúc.

### 12.4. Kiểm tra kết quả

- Giá trang, Offer schema và checkout trùng khớp.
- Mã tiền tệ đúng với thị trường.
- Kích thước có đơn vị và không làm tròn sai.
- Địa chỉ hỗ trợ/trả hàng đúng thực tế.
- Ngày khuyến mãi không mơ hồ.
- Số điện thoại gọi đúng bộ phận và có giờ hỗ trợ.
- Người dùng có thể chuyển sang thị trường khác mà không bị mất ngữ cảnh ngoài ý muốn.

## 13. Những sai lầm thường gặp

- **Lưu giá dưới dạng chuỗi đã định dạng:** gây lỗi tính toán, sắp xếp và đồng bộ.
- **Chỉ thay ký hiệu tiền tệ:** tạo giá sai vì không thực hiện chuyển đổi và phê duyệt giá thị trường.
- **Không ghi rõ mã tiền tệ:** ký hiệu “$” hoặc “¥” có thể gây nhầm lẫn.
- **Hiển thị sai thuế và phí:** khiến giá trên trang khác tổng tiền thanh toán.
- **Dùng một mẫu địa chỉ toàn cầu:** không phù hợp thứ tự và trường địa chỉ của nhiều nước.
- **Bắt buộc postal code ở mọi quốc gia:** ngăn người dùng nhập địa chỉ hợp lệ.
- **Dịch tên đường hoặc tên riêng:** làm sai địa chỉ và khó giao hàng.
- **Chuyển đổi đơn vị bằng hệ số sai:** đặc biệt với gallon, ounce và ton.
- **Làm tròn quá sớm:** làm sai thông số sản phẩm.
- **Dùng định dạng ngày mơ hồ:** gây nhầm hạn giao hàng hoặc ngày sự kiện.
- **Lưu giờ mà không có múi giờ:** dẫn đến sai lịch khi người dùng ở quốc gia khác.
- **Cố định UTC offset quanh năm:** bỏ qua giờ mùa hè.
- **Ghép mã quốc gia vào số điện thoại bằng chuỗi:** có thể tạo số không hợp lệ.
- **Dùng số tổng đài chung mà không nêu rõ:** người dùng không biết bộ phận hoặc quốc gia được hỗ trợ.
- **Để nội dung và structured data khác nhau:** tạo tín hiệu mâu thuẫn.
- **Tự động fallback dữ liệu giao dịch từ thị trường khác:** hiển thị giá, địa chỉ hoặc chính sách không áp dụng.
- **Dựa vào cờ thay cho tên ngôn ngữ/thị trường:** gây nhầm lẫn và thiếu thông tin.
- **Không kiểm thử với người bản địa:** bỏ sót vấn đề diễn đạt và trải nghiệm.

## 14. Checklist nghiệm thu

### Dữ liệu và quản trị

- [ ] Dữ liệu gốc được lưu tách khỏi chuỗi hiển thị.
- [ ] Mỗi trường có nguồn dữ liệu có thẩm quyền.
- [ ] Locale và market được lưu riêng.
- [ ] Có ngày hiệu lực và lịch sử thay đổi cho dữ liệu biến động.
- [ ] Không fallback dữ liệu giá/địa chỉ/liên hệ từ thị trường không phù hợp.

### Tiền tệ và giá

- [ ] Mã ISO 4217 chính xác.
- [ ] Dấu thập phân và phân cách hàng nghìn đúng locale.
- [ ] Giá niêm yết thực sự áp dụng tại thị trường.
- [ ] Thuế, phí và khuyến mãi chính xác.
- [ ] Trang, structured data, feed và checkout khớp nhau.

### Địa chỉ và đơn vị

- [ ] Form địa chỉ thay đổi theo quốc gia.
- [ ] Không bắt buộc trường không áp dụng.
- [ ] Giữ tên riêng và ký tự địa phương.
- [ ] Đơn vị đo được ghi rõ.
- [ ] Chuyển đổi và làm tròn có kiểm soát.
- [ ] Phân biệt đơn vị có biến thể như US gallon và Imperial gallon.

### Ngày giờ và liên hệ

- [ ] Ngày quan trọng không mơ hồ.
- [ ] Date-only được phân biệt với timestamp.
- [ ] Múi giờ IANA được lưu khi cần.
- [ ] DST và ngày lễ địa phương được xử lý.
- [ ] Số điện thoại chuẩn hóa và gọi được.
- [ ] Giờ, ngôn ngữ và bộ phận hỗ trợ được nêu rõ.

### SEO và trải nghiệm

- [ ] Nội dung hiển thị khớp structured data.
- [ ] Giá và thông số không chỉ nằm trong hình ảnh.
- [ ] Địa chỉ và số liên hệ trên location page chính xác.
- [ ] Phiên bản locale có URL/canonical/hreflang phù hợp.
- [ ] Internal links dẫn đến thị trường đúng.
- [ ] Đã kiểm tra trên thiết bị di động và với người dùng bản địa.

## 15. Nguồn tham khảo chính thức

- [Unicode CLDR](https://cldr.unicode.org/): dữ liệu và quy tắc locale cho định dạng số, tiền tệ, ngày, giờ và nhiều quy ước địa phương.
- [Unicode ICU User Guide](https://unicode-org.github.io/icu/userguide/): hướng dẫn sử dụng thư viện quốc tế hóa và định dạng theo locale.
- [W3C Internationalization](https://www.w3.org/International/): nguyên tắc thiết kế website đa ngôn ngữ và hỗ trợ quốc tế hóa.
- [Google Search Central: Localized versions](https://developers.google.com/search/docs/specialty/international/localized-versions): hướng dẫn liên kết các phiên bản ngôn ngữ/khu vực bằng hreflang.
- [Schema.org](https://schema.org/): từ vựng structured data như Offer, priceCurrency và PostalAddress.
- [Google libphonenumber](https://github.com/google/libphonenumber): thư viện phân tích, định dạng và xác thực số điện thoại quốc tế.

## Kết luận

Quản lý tiền tệ, địa chỉ, đơn vị, ngày giờ và thông tin liên hệ theo thị trường cần bắt đầu từ dữ liệu có cấu trúc và nguồn chuẩn. Locale quyết định cách trình bày; thị trường quyết định giá, địa chỉ, chính sách, đơn vị và kênh liên hệ thực tế. Hãy lưu dữ liệu gốc riêng, dùng thư viện quốc tế hóa đã được kiểm thử, xác định múi giờ và đơn vị đúng, giữ tên riêng/địa chỉ chính xác, đồng bộ nội dung với structured data và checkout. Kết hợp kiểm thử kỹ thuật với rà soát của người bản địa để mỗi phiên bản website vừa dễ tìm kiếm, vừa giúp khách hàng hiểu và sử dụng thông tin chính xác.
