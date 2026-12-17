# Kiểm tra hreflang tự tham chiếu, đối ứng, mã locale và x-default trong cùng cụm phiên bản

Website đa ngôn ngữ thường có nhiều URL đại diện cho cùng một nội dung ở các ngôn ngữ hoặc thị trường khác nhau. Ví dụ, một trang hướng dẫn có phiên bản tiếng Việt, tiếng Anh tại Hoa Kỳ và tiếng Anh tại Vương quốc Anh. Google cần hiểu các URL đó là những phiên bản địa phương hóa tương ứng để có thể chọn trang phù hợp hơn với ngôn ngữ hoặc khu vực của người tìm kiếm.

Hreflang là tín hiệu giúp Google hiểu mối quan hệ giữa các phiên bản này. Một cấu hình đúng cần được kiểm tra theo cả cụm URL: mỗi phiên bản phải khai báo chính nó, khai báo các phiên bản thay thế, và các URL được liên kết phải tham chiếu ngược trở lại. Mã ngôn ngữ/khu vực phải hợp lệ; URL phải đúng phiên bản; canonical, sitemap và nội dung phải nhất quán. Nếu chỉ kiểm tra một thẻ trên một trang, rất dễ bỏ sót lỗi ở chiều đối ứng hoặc một URL trong cụm.

Bài học này hướng dẫn cách xác định một cụm hreflang, kiểm tra self-reference và return links, chọn mã locale, sử dụng x-default, phân biệt hreflang với canonical, triển khai bằng HTML, HTTP header hoặc XML sitemap, và xây dựng quy trình audit toàn bộ cụm phiên bản.

Sau bài học này, người học có thể:

- Xác định các URL thực sự là phiên bản tương đương của cùng một nội dung.
- Phân biệt ngôn ngữ với khu vực và chọn mã hreflang phù hợp.
- Kiểm tra mỗi URL có khai báo hreflang tự tham chiếu hay không.
- Kiểm tra tất cả phiên bản có khai báo cùng một tập alternate hay không.
- Xác minh các liên kết hreflang có đối ứng hai chiều.
- Kiểm tra URL đích, HTTP status, redirect, canonical và khả năng index.
- Dùng x-default cho người dùng không khớp locale được hỗ trợ.
- Phân biệt hreflang với rel=canonical và HTML lang.
- Chọn phương thức HTML, HTTP header hoặc XML sitemap phù hợp.
- Phát hiện mã locale sai, thiếu return link, URL sai và cụm phiên bản không đầy đủ.
- Audit cụm hreflang bằng crawler, log hoặc script.
- Theo dõi và sửa lỗi khi thêm, đổi hoặc gỡ phiên bản ngôn ngữ.

## 1. Hreflang giải quyết vấn đề gì?

Giả sử một website có ba trang:

- Trang tiếng Việt dành cho người dùng tại Việt Nam.
- Trang tiếng Anh dành cho người dùng tại Hoa Kỳ.
- Trang tiếng Anh dành cho người dùng tại Vương quốc Anh.

Ba trang có cùng mục đích và cùng chủ đề nhưng khác ngôn ngữ hoặc nội dung theo thị trường. Người dùng tìm bằng tiếng Việt nên được đưa đến phiên bản tiếng Việt; người dùng tìm bằng tiếng Anh tại Anh có thể phù hợp với phiên bản en-GB.

Hreflang giúp Google hiểu các URL là những biến thể ngôn ngữ/khu vực của cùng một nội dung. Khi phù hợp, Google có thể hiển thị phiên bản gần với ngôn ngữ hoặc khu vực của người tìm kiếm hơn.

### Hreflang không phải công cụ dịch nội dung

Hreflang không tự dịch trang, không tạo bản địa hóa và không thay thế nội dung thực tế. Website phải có các URL riêng với nội dung phù hợp trước khi khai báo quan hệ giữa chúng.

### Hreflang không phải chỉ thị bắt buộc

Hreflang là tín hiệu giúp Google hiểu các phiên bản. Nó không bảo đảm một URL nhất định sẽ xuất hiện cho mọi người dùng ở một quốc gia. Google còn dùng nhiều tín hiệu khác để xác định ngôn ngữ và lựa chọn kết quả.

### Google tự xác định ngôn ngữ trang

Google không dùng hreflang hoặc thuộc tính HTML lang để tự nhận diện ngôn ngữ của trang. Google sử dụng thuật toán để xác định ngôn ngữ nội dung. Hreflang giúp mô tả mối quan hệ giữa các phiên bản sau khi website đã tổ chức chúng.

## 2. Xác định đúng cụm phiên bản

Một cụm hreflang là tập hợp các URL thực sự đại diện cho cùng một nội dung hoặc cùng một mục đích trang ở các ngôn ngữ/khu vực khác nhau.

### Ví dụ một cụm hợp lệ

Một bài hướng dẫn chọn router có ba phiên bản:

| Locale | URL | Nội dung chính |
|---|---|---|
| vi-VN | https://www.example.com/vi/router/choose/ | Tiếng Việt, ví dụ và thông tin dành cho Việt Nam |
| en-US | https://www.example.com/us/router/choose/ | Tiếng Anh, thông tin dành cho Hoa Kỳ |
| en-GB | https://www.example.com/uk/router/choose/ | Tiếng Anh, thông tin dành cho Vương quốc Anh |

Ba trang cùng giải quyết một nhu cầu và có thể được xem là các phiên bản tương ứng. Khác biệt về tiền tệ, quy định, bảo hành, sản phẩm hoặc cách dùng có thể được bản địa hóa.

### Không gom các trang chỉ vì cùng loại

Không đưa tất cả trang sản phẩm, bài viết hoặc trang danh mục vào một cụm chỉ vì chúng thuộc cùng chủ đề.

Ví dụ:

- Trang chi tiết sản phẩm A không phải alternate của trang chi tiết sản phẩm B.
- Trang danh mục laptop không phải alternate của bài hướng dẫn chọn laptop.
- Trang chủ tiếng Việt không phải alternate của mọi trang con tiếng Anh.
- Bài hướng dẫn thay lõi lọc nước không phải alternate của trang mua lõi lọc nước.

Hreflang kết nối các phiên bản của cùng một nội dung, không phải các trang có liên quan chung chung.

### Cụm có thể có số lượng phiên bản khác nhau

Một trang có thể có tiếng Việt và tiếng Anh nhưng chưa có tiếng Nhật. Một trang khác có thể có thêm tiếng Nhật. Không cần ép mọi URL trên website có cùng số locale. Mỗi cụm phản ánh các phiên bản thực sự tồn tại của nội dung đó.

## 3. Cấu trúc một cụm hreflang đúng

Google yêu cầu mỗi phiên bản ngôn ngữ/khu vực liệt kê:

1. Chính URL của phiên bản hiện tại.
2. Tất cả URL thay thế trong cùng cụm.

Tập khai báo phải tương ứng trên mọi phiên bản của cụm.

### Ví dụ cụm ba phiên bản

Giả sử có:

- vi-VN: https://www.example.com/vi/router/choose/
- en-US: https://www.example.com/us/router/choose/
- en-GB: https://www.example.com/uk/router/choose/

Trên trang vi-VN, khai báo:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/router/choose/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/router/choose/" />
<link rel="alternate" hreflang="en-GB"
      href="https://www.example.com/uk/router/choose/" />
~~~

Trên trang en-US, cũng khai báo đủ ba URL và mã locale tương ứng, trong đó en-US trỏ đến chính trang en-US.

Trên trang en-GB, cũng khai báo đủ ba URL và mã locale tương ứng, trong đó en-GB trỏ đến chính trang en-GB.

### Không chỉ khai báo các trang khác

Nếu trang vi-VN chỉ khai báo en-US và en-GB nhưng không khai báo vi-VN, cấu hình thiếu self-reference. Google hướng dẫn mỗi phiên bản phải liệt kê chính nó cùng tất cả phiên bản còn lại.

### Tập alternate phải nhất quán

Nếu trang A liệt kê A, B, C nhưng trang B chỉ liệt kê A, B thì cụm không nhất quán. Cần sửa để các trang thành viên khai báo cùng tập phiên bản và cùng quan hệ locale-URL.

## 4. Hreflang tự tham chiếu (self-reference)

Self-reference là khai báo alternate trỏ đến chính URL của trang hiện tại với mã hreflang phù hợp.

Ví dụ trên trang tiếng Việt:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/router/choose/" />
~~~

URL trong href phải là URL chuẩn của chính phiên bản đó, không phải:

- URL trang chủ.
- URL của phiên bản tiếng Anh.
- URL có tham số tracking.
- URL redirect sang một địa chỉ khác.
- URL bị canonical sang một trang không phù hợp.

### Vì sao cần self-reference?

Self-reference giúp mỗi trang thể hiện rõ nó là một thành viên của cụm phiên bản. Khi kiểm tra, crawler có thể xác định tập locale và URL mà chính trang đó công bố.

### Cách kiểm tra

Với từng URL:

1. Lấy URL cuối cùng sau redirect.
2. Xác định canonical mà trang khai báo.
3. Đọc tất cả alternate hreflang.
4. Tìm mã locale đại diện cho chính trang.
5. So sánh href với URL canonical hoặc URL chuẩn dự kiến.
6. Xác nhận URL không có tracking parameter hoặc biến thể không cần thiết.

### Các lỗi self-reference thường gặp

- Thiếu dòng hreflang của chính trang.
- Href trỏ về phiên bản mặc định thay vì URL hiện tại.
- Dùng URL HTTP trong khi trang chuẩn là HTTPS.
- Dùng www ở trang này nhưng non-www ở trang khác.
- Href chứa dấu gạch chéo cuối không thống nhất và dẫn đến redirect.
- Dùng mã locale sai cho phiên bản hiện tại.
- Trang canonical về URL khác nhưng hreflang lại tự trỏ vào URL không canonical.

## 5. Liên kết đối ứng (reciprocal/return links)

Hreflang cần có quan hệ hai chiều. Nếu trang A khai báo trang B là phiên bản thay thế, trang B phải khai báo lại trang A.

### Ví dụ

Trang vi-VN:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/guide/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
~~~

Trang en-US:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/guide/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
~~~

Trang en-US phải có liên kết quay lại vi-VN. Nếu thiếu return link, Google có thể bỏ qua hoặc không diễn giải đúng các annotation liên quan.

### Kiểm tra đối ứng theo từng cặp

Với mỗi khai báo A → B:

1. Mở URL B.
2. Tìm hreflang có URL A.
3. Kiểm tra mã locale trên B gắn với URL B đúng.
4. Kiểm tra cả hai trang có cùng tập phiên bản.

Không chỉ kiểm tra một chiều từ trang gốc. Phải kiểm tra mọi thành viên của cụm.

### Đối ứng không có nghĩa thứ tự phải giống nhau

Thứ tự các thẻ alternate không quan trọng. Tuy nhiên, giữ thứ tự ổn định trong CMS hoặc sitemap giúp người vận hành dễ so sánh và phát hiện sai lệch.

## 6. Chọn mã ngôn ngữ và mã khu vực

Giá trị hreflang gồm một hoặc hai phần:

- Mã ngôn ngữ theo ISO 639-1.
- Mã khu vực tùy chọn theo ISO 3166-1 Alpha 2.

Hai phần được phân cách bằng dấu gạch nối.

### Mã ngôn ngữ

Ví dụ:

| Ngôn ngữ | Mã |
|---|---|
| Tiếng Việt | vi |
| Tiếng Anh | en |
| Tiếng Pháp | fr |
| Tiếng Đức | de |
| Tiếng Nhật | ja |
| Tiếng Hàn | ko |
| Tiếng Trung | zh |
| Tiếng Tây Ban Nha | es |
| Tiếng Bồ Đào Nha | pt |

### Mã khu vực

Ví dụ:

| Khu vực | Mã |
|---|---|
| Việt Nam | VN |
| Hoa Kỳ | US |
| Vương quốc Anh | GB |
| Canada | CA |
| Úc | AU |
| Brazil | BR |
| Nhật Bản | JP |
| Singapore | SG |

### Ghép mã ngôn ngữ và khu vực

Ví dụ:

- vi-VN: tiếng Việt hướng đến Việt Nam.
- en-US: tiếng Anh hướng đến Hoa Kỳ.
- en-GB: tiếng Anh hướng đến Vương quốc Anh.
- fr-CA: tiếng Pháp hướng đến Canada.
- pt-BR: tiếng Bồ Đào Nha hướng đến Brazil.
- zh-CN: tiếng Trung hướng đến Trung Quốc.
- zh-TW: tiếng Trung hướng đến Đài Loan.

Mã khu vực bổ sung ngữ cảnh thị trường cho ngôn ngữ. Không phải cứ đặt máy chủ ở một quốc gia thì trang tự động cần mã quốc gia đó.

### Ngôn ngữ chung không nhắm một khu vực cụ thể

Nếu một phiên bản tiếng Anh không nhắm riêng Hoa Kỳ, Anh hoặc Úc, có thể dùng en. Tương tự, có thể dùng vi nếu phiên bản tiếng Việt không giới hạn cho một thị trường cụ thể.

Chỉ thêm region khi nội dung hoặc đối tượng thực sự được nhắm đến một khu vực.

## 7. Các mã locale sai thường gặp

Google chỉ hỗ trợ mã ngôn ngữ ISO 639-1 và mã khu vực ISO 3166-1 Alpha 2 trong cấu trúc hreflang được tài liệu hóa. Không thể chỉ khai báo mã quốc gia.

| Sai | Đúng hoặc cách xử lý |
|---|---|
| VN | vi-VN nếu là tiếng Việt cho Việt Nam |
| US | en-US nếu là tiếng Anh cho Hoa Kỳ |
| UK | en-GB nếu là tiếng Anh cho Vương quốc Anh |
| en_uk | en-GB |
| EN-us | en-US theo quy ước viết mã khu vực hoa |
| es-419 | Dùng mã locale được hỗ trợ phù hợp; Google không hỗ trợ 419 trong định dạng region đã nêu |
| en-EU | Không dùng EU làm region code hreflang |
| en-UN | Không dùng UN làm region code hreflang |

### Region code không phải tên viết tắt tùy ý

Không tự tạo mã theo tên thị trường, tên vùng bán hàng hoặc mã nội bộ của doanh nghiệp. Dùng mã ISO được hỗ trợ.

### Chữ hoa/chữ thường

Google xem giá trị hreflang không phân biệt chữ hoa và chữ thường. Tuy nhiên, nên viết mã khu vực bằng chữ hoa theo quy ước ISO, ví dụ en-GB, vi-VN.

### Không chỉ định quốc gia mà thiếu ngôn ngữ

Giá trị US không có ngôn ngữ nên không hợp lệ. Hreflang luôn cần mã ngôn ngữ; mã khu vực chỉ là phần bổ sung.

## 8. Chọn locale theo nội dung, không theo tên thư mục

Đường dẫn URL có thể gợi ý ngôn ngữ nhưng không tự quyết định mã hreflang.

Ví dụ:

~~~text
/vn/guide/
/en-us/guide/
/en-gb/guide/
~~~

Tên thư mục /vn/ không có nghĩa hreflang là vn. Nếu nội dung là tiếng Việt hướng đến Việt Nam, mã phù hợp là vi-VN.

### Xác định ba điều

1. Ngôn ngữ chính của nội dung là gì?
2. Nội dung có nhắm một khu vực cụ thể không?
3. Phiên bản đó có khác biệt thực tế về giá, quy định, đơn vị đo, bảo hành, dịch vụ hoặc thông tin địa phương không?

Nếu chỉ có một phiên bản tiếng Việt chung, dùng vi có thể phù hợp. Nếu nội dung và dịch vụ dành riêng cho Việt Nam, vi-VN có thể rõ ràng hơn.

### Mã locale không dịch nội dung

Gắn en-US vào trang tiếng Việt không làm trang trở thành tiếng Anh. Hreflang phải phản ánh ngôn ngữ thực tế của URL được khai báo.

### HTML lang là một thuộc tính khác

Thuộc tính lang của HTML mô tả ngôn ngữ nội dung tài liệu cho trình duyệt và công nghệ hỗ trợ. Hreflang mô tả quan hệ alternate giữa các URL. Hai thuộc tính có mục đích khác nhau và không thay thế nhau.

Ví dụ:

~~~html
<html lang="vi">
  <head>
    <link rel="alternate" hreflang="vi-VN"
          href="https://www.example.com/vi/guide/" />
  </head>
</html>
~~~

Giá trị lang có thể dùng mã ngôn ngữ phù hợp với HTML/BCP 47. Đừng suy ra rằng mã lang và hreflang phải luôn giống hệt nhau trong mọi tình huống; hãy dùng đúng cú pháp của từng thuộc tính.

Đoạn mã trên chỉ minh họa sự khác nhau giữa lang và hreflang. Khi triển khai thật, phần head vẫn cần toàn bộ alternate của cụm, không chỉ thẻ tự tham chiếu.

## 9. Dùng x-default cho phiên bản dự phòng

x-default là giá trị đặc biệt trong hreflang, dùng cho URL dự phòng khi ngôn ngữ/khu vực của người dùng không khớp với bất kỳ phiên bản nào được khai báo.

### Khi nào dùng x-default?

Phù hợp nhất với:

- Trang chọn ngôn ngữ.
- Trang chọn quốc gia hoặc thị trường.
- Trang mặc định có khả năng hướng người dùng đến phiên bản phù hợp.
- Phiên bản dự phòng cho người dùng từ locale chưa được website hỗ trợ.

x-default là khuyến nghị, không phải điều kiện bắt buộc cho mọi cụm hreflang.

### Ví dụ

Website có:

- vi-VN: phiên bản tiếng Việt.
- en-US: phiên bản tiếng Anh cho Hoa Kỳ.
- en-GB: phiên bản tiếng Anh cho Vương quốc Anh.
- x-default: trang chọn ngôn ngữ.

Khai báo:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/guide/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
<link rel="alternate" hreflang="en-GB"
      href="https://www.example.com/uk/guide/" />
<link rel="alternate" hreflang="x-default"
      href="https://www.example.com/language-selector/" />
~~~

### x-default không phải ngôn ngữ mặc định

x-default không phải mã ngôn ngữ và không có nghĩa là tiếng Anh. Nó đại diện cho URL fallback khi không có locale nào khác phù hợp.

Không ghép x-default với mã ngôn ngữ hoặc mã khu vực; dùng nguyên giá trị x-default.

### x-default không tự động chuyển hướng người dùng

Khai báo x-default chỉ mô tả URL dự phòng. Website vẫn cần cung cấp trải nghiệm điều hướng phù hợp. Trang chọn ngôn ngữ nên cho người dùng tự chọn và có liên kết rõ ràng đến các phiên bản.

### x-default có thể trỏ đến trang chọn ngôn ngữ

Đây là trường hợp thường dùng. Nếu website có một trang selector chung, URL đó có thể là x-default. Trang selector cũng nên được kiểm tra để bảo đảm nó có thể truy cập, không redirect vòng lặp và không gây nhầm lẫn.

### Đối ứng với x-default

Nếu x-default được đưa vào cụm alternate, hãy giữ khai báo nhất quán trên các phiên bản trong cụm. Trang selector cũng nên khai báo các phiên bản liên quan và chính nó theo cùng mô hình cụm khi nó là một URL thành viên của tập alternate.

## 10. Phân biệt hreflang và rel=canonical

Hai annotation giải quyết hai vấn đề khác nhau:

| Annotation | Mục đích |
|---|---|
| hreflang | Mô tả các phiên bản ngôn ngữ/khu vực tương ứng |
| rel=canonical | Chỉ ra URL đại diện ưu tiên trong nhóm trang trùng lặp hoặc rất giống nhau |

Hreflang không thay thế canonical. Canonical cũng không thay thế hreflang.

### Phiên bản được bản địa hóa thực sự

Nếu mỗi phiên bản có nội dung riêng phù hợp với ngôn ngữ/khu vực, thường nên để canonical trỏ về URL chuẩn của chính phiên bản đó.

Ví dụ:

- Trang vi-VN canonical về chính URL vi-VN.
- Trang en-US canonical về chính URL en-US.
- Trang en-GB canonical về chính URL en-GB.

Sau đó dùng hreflang để kết nối các phiên bản.

### Phiên bản cùng ngôn ngữ gần như trùng lặp

Nếu hai URL cùng ngôn ngữ chỉ khác một số yếu tố nhỏ và nội dung chính gần như giống nhau, Google có thể xem chúng là duplicate. Với các phiên bản vùng cùng ngôn ngữ, cần chọn chiến lược canonical phù hợp và dùng hreflang để giúp Google phân phối URL theo vùng.

Ví dụ hai trang tiếng Đức ở hai domain khác nhau có nội dung chính gần như giống hệt. Website có thể chọn một URL canonical ưu tiên và khai báo hreflang cho các phiên bản vùng theo hướng dẫn Google.

### Không canonical tất cả ngôn ngữ về một trang mặc định

Nếu trang tiếng Việt canonical về trang tiếng Anh trong khi nội dung tiếng Việt là một phiên bản độc lập, tín hiệu sẽ mâu thuẫn. Google có thể không chọn URL mong muốn.

### Google có thể chọn canonical khác

Canonical là tín hiệu, không phải chỉ thị tuyệt đối. Google có thể chọn URL khác nếu các tín hiệu hoặc nội dung cho thấy URL đó là đại diện phù hợp hơn.

### Quy tắc kiểm tra

- Trang localized độc lập: canonical thường tự tham chiếu.
- Trang duplicate cùng ngôn ngữ: xác định URL ưu tiên và áp dụng canonical phù hợp.
- Hreflang trỏ đến URL chuẩn của phiên bản tương ứng.
- Không trộn URL redirect, URL noindex hoặc URL không canonical vào cụm.
- Khi dùng hreflang, canonical nên cùng ngôn ngữ hoặc ngôn ngữ thay thế tốt nhất nếu không có canonical cùng ngôn ngữ.

## 11. Các phương thức triển khai hreflang

Google hỗ trợ ba phương thức:

1. HTML link elements.
2. HTTP Link headers.
3. XML sitemap với namespace XHTML.

Ba phương thức tương đương từ góc nhìn Google. Có thể chọn phương thức thuận tiện nhất cho hệ thống. Dùng đồng thời cả ba không mang lại lợi ích bổ sung trong Search và làm việc bảo trì phức tạp hơn.

### HTML trong head

Phù hợp với trang HTML thông thường.

~~~html
<head>
  <link rel="alternate" hreflang="vi-VN"
        href="https://www.example.com/vi/guide/" />
  <link rel="alternate" hreflang="en-US"
        href="https://www.example.com/us/guide/" />
  <link rel="alternate" hreflang="en-GB"
        href="https://www.example.com/uk/guide/" />
  <link rel="alternate" hreflang="x-default"
        href="https://www.example.com/language-selector/" />
</head>
~~~

Các link cần nằm trong phần head hợp lệ của HTML. Không chèn annotation ở body hoặc chỉ hiển thị bằng nội dung người dùng không thể truy cập.

### HTTP Link header

Phù hợp với tài nguyên không phải HTML, ví dụ PDF. Server trả header Link mô tả các alternate.

~~~http
Link: <https://www.example.com/vi/manual.pdf>; rel="alternate"; hreflang="vi-VN",
      <https://www.example.com/us/manual.pdf>; rel="alternate"; hreflang="en-US",
      <https://www.example.com/language-selector/manual>; rel="alternate"; hreflang="x-default"
~~~

Header cần được trả về nhất quán cho mọi phiên bản của tài nguyên. Không nhầm HTTP Link header với một thẻ HTML được đặt trong nội dung.

### XML sitemap với xhtml:link

Phù hợp khi quản lý số lượng lớn URL bằng sitemap. Mỗi URL entry phải liệt kê tất cả phiên bản thay thế, bao gồm chính URL đó.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://www.example.com/vi/guide/</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/guide/" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://www.example.com/uk/guide/" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://www.example.com/language-selector/" />
  </url>
  <url>
    <loc>https://www.example.com/us/guide/</loc>
    <xhtml:link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/guide/" />
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://www.example.com/uk/guide/" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://www.example.com/language-selector/" />
  </url>
</urlset>
~~~

Trong sitemap thực tế, cần có một URL entry cho từng phiên bản trong cụm; mỗi entry chứa cùng tập xhtml:link alternate. Đoạn trên chỉ hiển thị hai entry để minh họa cấu trúc.

### Chọn một nguồn quản lý chuẩn

Với website lớn, nên sinh hreflang từ một bảng dữ liệu locale mapping hoặc CMS. Không nhập tay độc lập trong HTML, sitemap và header vì dễ lệch URL, mã locale và danh sách thành viên.

## 12. Hreflang phải dùng URL đầy đủ và chuẩn

URL trong hreflang phải là URL tuyệt đối, bao gồm giao thức và hostname.

### Dùng URL đầy đủ

Đúng:

~~~html
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/guide/" />
~~~

Không dùng đường dẫn tương đối:

~~~html
<link rel="alternate" hreflang="en-US"
      href="/us/guide/" />
~~~

### Dùng URL cuối cùng

URL đích nên:

- Trả HTTP 200.
- Có thể crawl.
- Không redirect sang URL khác.
- Không bị noindex.
- Không bị robots.txt chặn.
- Là URL chuẩn của phiên bản.

Nếu href trỏ đến URL redirect, URL lỗi 404 hoặc URL canonical sang trang khác không phù hợp, cụm có thể bị hiểu sai.

### Nhất quán host và giao thức

Không trộn lẫn:

- http và https.
- www và non-www.
- URL có và không có slash cuối.
- Chữ hoa/chữ thường trong path khi server xử lý khác nhau.
- URL có tracking parameter và URL sạch.

Hãy chọn URL chuẩn và dùng nhất quán trong canonical, hreflang, sitemap và internal links.

## 13. Cùng một cụm phiên bản phải có cùng tập alternate

Đây là một trong những lỗi dễ xảy ra nhất khi website có nhiều nhóm nội dung và locale được phát hành theo từng đợt.

### Ví dụ cụm không nhất quán

| Trang | Các locale khai báo |
|---|---|
| vi-VN | vi-VN, en-US, en-GB |
| en-US | vi-VN, en-US |
| en-GB | vi-VN, en-US, en-GB |

Trang en-US thiếu en-GB. Cần bổ sung để ba phiên bản có cùng tập alternate.

### Không trộn URL của hai nội dung khác nhau

Nếu trang A liên kết đến trang B vì B cùng ngôn ngữ nhưng khác sản phẩm hoặc chủ đề, đó không phải quan hệ alternate hợp lệ. Cần lập mapping theo ID nội dung hoặc quan hệ bản địa hóa trong CMS.

### Mỗi locale chỉ có một URL đích trong cụm

Tránh khai báo hai URL khác nhau cùng dùng một mã locale trong cùng một trang. Nếu có hai URL en-US, xác định URL nào là canonical và phiên bản chính xác.

### Kiểm tra tính toàn vẹn

Với mỗi cluster ID:

- Danh sách locale không trùng.
- URL không trùng ngoài ý muốn.
- Mọi URL có mặt ở tất cả trang thành viên.
- Mỗi URL tự khai báo đúng locale của nó.
- Mọi trang trả về URL đích đều hợp lệ.
- x-default nhất quán nếu được dùng.

## 14. Trường hợp một phiên bản chưa được dịch

Không phải mọi trang đều có bản dịch. Khi chưa có phiên bản tương ứng:

- Không khai báo một URL khác chủ đề chỉ để lấp chỗ trống.
- Không trỏ đến trang chủ thay cho trang tương ứng nếu nội dung không tương đương.
- Giữ cụm chỉ gồm các phiên bản thực sự tồn tại.
- Có thể dùng x-default đến language selector hoặc fallback phù hợp.
- Tạo phiên bản mới khi nội dung đã được dịch và kiểm tra chất lượng.

Nếu người dùng mở một URL chưa có bản dịch, website có thể cung cấp thông báo hoặc lựa chọn ngôn ngữ khác. Không nên khai báo trang đó như một bản dịch hoàn chỉnh nếu nội dung vẫn ở ngôn ngữ gốc.

## 15. Nội dung dịch và bản địa hóa

Hreflang không yêu cầu mọi câu chữ phải giống nhau. Các phiên bản có thể thay đổi nội dung để phù hợp thị trường, miễn là chúng vẫn là phiên bản tương ứng của cùng mục đích và chủ đề.

### Những yếu tố có thể bản địa hóa

- Tiền tệ và giá.
- Đơn vị đo.
- Quy định và chính sách.
- Sản phẩm có bán tại thị trường.
- Địa chỉ, thông tin liên hệ và dịch vụ.
- Phương thức thanh toán.
- Điều kiện giao hàng và bảo hành.
- Ví dụ, hình ảnh và thuật ngữ địa phương.

### Nội dung cần tương đương về mục đích

Nếu một trang hướng dẫn chọn máy lọc không khí còn trang alternate là danh mục mua máy lọc không khí, chúng không còn cùng mục đích. Không nên đặt chúng vào cùng cluster.

### Tránh chỉ dịch header/footer

Google có thể xem các trang là duplicate nếu phần nội dung chính vẫn giữ nguyên ngôn ngữ và chỉ dịch các phần không quan trọng như header, footer hoặc điều hướng. Bản địa hóa phải thể hiện ở nội dung chính, không chỉ ở giao diện.

## 16. Hreflang và chuyển hướng theo ngôn ngữ/IP

Website có thể phát hiện ngôn ngữ trình duyệt hoặc vị trí địa lý để gợi ý phiên bản phù hợp. Tuy nhiên, không nên làm cho crawler hoặc người dùng không thể truy cập các URL locale khác.

### Tránh chuyển hướng cưỡng bức

Nếu mọi truy cập vào trang gốc tự động bị chuyển sang một phiên bản dựa trên IP, Google có thể khó crawl và hiểu đầy đủ các phiên bản. Người dùng cũng có thể không mở được phiên bản họ muốn.

### Cách làm phù hợp

- Giữ URL riêng cho từng locale.
- Cho phép truy cập trực tiếp từng URL.
- Có bộ chọn ngôn ngữ/khu vực rõ ràng.
- Có thể gợi ý phiên bản dựa trên trình duyệt, nhưng cho phép người dùng bỏ qua.
- Tránh redirect vòng lặp giữa các locale.
- Không dựa vào cookie hoặc IP để thay thế cấu trúc URL và hreflang.

### Trang chọn ngôn ngữ

Language selector nên:

- Liệt kê các phiên bản hiện có.
- Ghi rõ ngôn ngữ và thị trường.
- Dùng liên kết crawlable.
- Có thể làm URL x-default.
- Không yêu cầu người dùng phải chọn lại ở mọi lần truy cập nếu đã có lựa chọn phù hợp và họ có thể thay đổi.

## 17. Canonical và hreflang trong các trường hợp khu vực cùng ngôn ngữ

Đây là trường hợp cần xem xét cẩn thận vì hai URL có thể cùng ngôn ngữ nhưng nhắm thị trường khác nhau.

### Ví dụ en-US và en-GB

Hai trang có thể khác:

- Giá USD và GBP.
- Điều kiện giao hàng.
- Quy định và bảo hành.
- Chính tả hoặc thuật ngữ.
- Sản phẩm và dịch vụ có sẵn.
- Đơn vị đo hoặc thông tin liên hệ.

Nếu nội dung chính được bản địa hóa đủ để phục vụ hai thị trường, mỗi URL có thể là phiên bản riêng với canonical phù hợp.

### Khi nội dung gần như giống hệt

Nếu hai trang chỉ thay một dòng tiền tệ hoặc vài chi tiết nhỏ trong khi nội dung chính giống nhau, Google có thể xem chúng là duplicate. Khi đó cần chọn URL canonical ưu tiên và dùng hreflang để chỉ ra biến thể khu vực.

### Kiểm tra tín hiệu

Đối chiếu:

- rel=canonical trên từng URL.
- URL được đưa vào sitemap.
- URL được dùng trong hreflang.
- Redirect.
- Internal links.
- Nội dung chính thực tế.

Các tín hiệu không nên mâu thuẫn, ví dụ sitemap chỉ định URL A nhưng canonical lại chỉ định URL B mà không có lý do.

## 18. Các lỗi hreflang phổ biến

| Lỗi | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Thiếu self-reference | Trang không liệt kê chính nó | Thêm alternate trỏ về URL hiện tại |
| Thiếu return link | Trang đích không xác nhận quan hệ | Bổ sung liên kết ngược ở mọi phiên bản |
| Mã chỉ có quốc gia | Không xác định ngôn ngữ | Dùng mã ngôn ngữ và region nếu cần |
| Mã locale không hợp lệ | Google có thể bỏ qua annotation | Dùng ISO 639-1 và ISO 3166-1 Alpha 2 |
| URL tương đối | Không phải URL tuyệt đối theo cú pháp yêu cầu | Dùng URL đầy đủ |
| URL trả 404 | Phiên bản đích không tồn tại | Sửa mapping hoặc gỡ alternate |
| URL redirect | Hreflang trỏ đến URL không phải đích cuối | Dùng URL cuối cùng chuẩn |
| URL noindex | Phiên bản không đủ điều kiện xuất hiện | Kiểm tra mục đích noindex và mapping |
| Canonical sang ngôn ngữ khác | Tín hiệu canonical và locale có thể mâu thuẫn | Canonical cùng ngôn ngữ hoặc lựa chọn phù hợp |
| Tập alternate không đồng nhất | Các trang mô tả cluster khác nhau | Đồng bộ mapping toàn cụm |
| Hai URL cùng một locale | Không rõ URL nào đại diện | Chọn URL chuẩn duy nhất |
| x-default sai đích | Fallback không phù hợp | Trỏ đến selector hoặc fallback thực tế |
| Hreflang đặt trong body | Vị trí không đúng với HTML implementation | Đặt link elements trong head |
| Chỉ có hreflang trên một locale | Các trang khác không tham gia đối ứng | Phát hành đầy đủ trên tất cả phiên bản |
| Dùng trang chủ làm alternate cho mọi trang | Các URL không tương đương nội dung | Map theo từng nội dung cụ thể |

## 19. Quy trình audit một cụm hreflang

Kiểm tra một URL riêng lẻ không đủ. Hãy audit cả cluster.

### Bước 1 — Xác định cluster ID

Tạo một ID nội bộ cho nội dung gốc hoặc nhóm phiên bản. Ví dụ:

~~~text
cluster_id: router-guide-001
vi-VN: https://www.example.com/vi/router/choose/
en-US: https://www.example.com/us/router/choose/
en-GB: https://www.example.com/uk/router/choose/
x-default: https://www.example.com/language-selector/
~~~

### Bước 2 — Crawl từng URL

Thu thập:

- HTTP status.
- URL cuối cùng sau redirect.
- Canonical.
- Hreflang tags hoặc HTTP headers.
- HTML lang.
- Robots meta và robots.txt.
- Indexability.
- Title và H1.
- Ngôn ngữ nội dung chính.

### Bước 3 — Kiểm tra self-reference

Với từng URL, xác nhận:

- Có locale tương ứng với chính nó.
- Href trỏ đúng URL chuẩn.
- URL đích trả 200.
- Không có redirect hoặc tracking parameter.

### Bước 4 — Kiểm tra reciprocal links

Với mọi quan hệ A → B, xác nhận B → A. Nếu thiếu, ghi nhận lỗi theo cặp URL và cluster ID.

### Bước 5 — So sánh tập alternate

Chuẩn hóa danh sách locale-URL trên từng trang và so sánh. Mỗi thành viên cần cùng một tập phiên bản, kể cả x-default nếu được dùng.

### Bước 6 — Kiểm tra locale code

Xác nhận:

- Mã ngôn ngữ ISO 639-1.
- Region code ISO 3166-1 Alpha 2 nếu có.
- Không dùng mã quốc gia đơn lẻ.
- Không dùng mã nội bộ hoặc mã vùng không được hỗ trợ.
- Không có hai URL cùng một locale ngoài chủ đích.

### Bước 7 — Kiểm tra canonical và indexability

- URL được khai báo phải là URL phù hợp để index.
- Canonical không mâu thuẫn với phiên bản.
- Không có noindex ngoài dự kiến.
- Không bị robots.txt chặn.
- Không có redirect chain hoặc lỗi máy chủ.

### Bước 8 — Kiểm tra nội dung

Đảm bảo các URL cùng cụm thực sự tương ứng về chủ đề và mục đích. Nếu trang chỉ dịch menu nhưng nội dung chính không dịch, cần xem lại chiến lược.

### Bước 9 — Kiểm tra x-default

Nếu dùng:

- URL x-default có tồn tại không?
- Có phải trang selector hoặc fallback hợp lý không?
- Có thể truy cập trực tiếp không?
- Có bị redirect theo IP đến một locale không phù hợp không?
- Các trang trong cluster có khai báo cùng x-default không?

### Bước 10 — Kiểm tra sau triển khai

Sau khi sửa:

- Crawl lại toàn bộ cluster.
- So sánh mapping mới với mapping dự kiến.
- Kiểm tra HTML source hoặc response headers.
- Kiểm tra sitemap XML nếu dùng.
- Theo dõi URL Inspection và Search Console khi Google crawl lại.

## 20. Ma trận kiểm tra nhanh

| Hạng mục | PASS khi | FAIL khi |
|---|---|---|
| Cluster mapping | URL là phiên bản tương ứng của cùng nội dung | Trang khác mục đích hoặc khác nội dung |
| Self-reference | Mỗi URL trỏ đến chính nó bằng locale đúng | Thiếu hoặc trỏ sai URL |
| Return links | Mọi alternate đều tham chiếu ngược | Có ít nhất một chiều thiếu |
| Locale code | ISO language và optional region hợp lệ | Chỉ country, mã tự tạo hoặc mã không hỗ trợ |
| URL | Absolute, canonical, 200 | Relative, 404, redirect hoặc URL lỗi |
| Cluster consistency | Mọi thành viên có cùng tập alternate | Một trang thiếu hoặc thừa phiên bản |
| x-default | Fallback rõ ràng và nhất quán nếu dùng | URL không tồn tại hoặc sai mục đích |
| Canonical | Cùng ngôn ngữ hoặc lựa chọn phù hợp | Tất cả phiên bản bị canonical về một locale không phù hợp |
| Indexability | Trang có thể crawl và index theo mục đích | noindex hoặc blocked ngoài ý muốn |
| Content | Nội dung chính phù hợp với locale | Chỉ thay menu/header hoặc nội dung không tương ứng |

## 21. Ví dụ thực hành: sửa một cụm có nhiều lỗi

Một website có ba phiên bản của bài hướng dẫn thanh toán:

| Locale dự kiến | URL |
|---|---|
| vi-VN | https://www.example.com/vi/payment-guide/ |
| en-US | https://www.example.com/us/payment-guide/ |
| en-GB | https://www.example.com/uk/payment-guide/ |

Website còn có trang chọn ngôn ngữ:

https://www.example.com/language/

### Cấu hình hiện tại

- Trang vi-VN khai báo vi-VN, en-US và UK.
- Trang en-US khai báo en-US và vi-VN nhưng thiếu en-GB.
- Trang en-GB dùng mã UK thay vì en-GB.
- Trang vi-VN trỏ en-US đến URL HTTP.
- Trang en-GB canonical về trang en-US.
- Không có x-default.

### Bài tập xác định lỗi

1. Mã UK có hợp lệ không?
2. Trang en-US thiếu điều gì?
3. URL HTTP có nhất quán với URL HTTPS chuẩn không?
4. Canonical en-GB về en-US có hợp lý không?
5. Nên dùng URL nào cho x-default?
6. Cần phát hành những annotation nào trên từng URL?

### Cách sửa đề xuất

- Dùng en-GB thay cho UK.
- Bổ sung en-GB vào danh sách alternate của trang en-US.
- Dùng URL HTTPS chuẩn trên tất cả các phiên bản.
- Kiểm tra nội dung en-GB có được bản địa hóa riêng hay chỉ trùng với en-US. Nếu là phiên bản độc lập, canonical về chính URL en-GB; nếu là duplicate cùng ngôn ngữ, xác định canonical ưu tiên theo nội dung và hướng dẫn canonicalization.
- Có thể dùng trang /language/ làm x-default nếu đây là trang chọn ngôn ngữ thực sự.
- Đảm bảo vi-VN, en-US và en-GB đều liệt kê chính nó, hai phiên bản còn lại và x-default.
- Đảm bảo trang selector cũng được tổ chức phù hợp và không gây redirect vòng lặp.

### Tập annotation sau khi sửa

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi/payment-guide/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/us/payment-guide/" />
<link rel="alternate" hreflang="en-GB"
      href="https://www.example.com/uk/payment-guide/" />
<link rel="alternate" hreflang="x-default"
      href="https://www.example.com/language/" />
~~~

Tập này phải được phát hành nhất quán trên các phiên bản tương ứng.

## 22. Tổ chức dữ liệu hreflang trong CMS

Website có hàng nghìn hoặc hàng triệu URL không nên quản lý mapping bằng cách nhập tay từng thẻ.

### Bản ghi mapping

Một bản ghi có thể gồm:

| Trường | Ví dụ |
|---|---|
| cluster_id | payment-guide-001 |
| locale | vi-VN |
| canonical_url | https://www.example.com/vi/payment-guide/ |
| page_status | published |
| x_default_url | https://www.example.com/language/ |
| content_id | payment-guide |

### Sinh annotation

CMS có thể:

1. Tìm các bản dịch đã publish cùng content_id.
2. Loại bản dịch draft, URL lỗi hoặc phiên bản không còn hoạt động.
3. Kiểm tra locale code.
4. Sinh tập alternate giống nhau trên mọi thành viên.
5. Thêm self-reference.
6. Thêm x-default nếu cluster có cấu hình.
7. Dùng URL canonical cuối cùng.

### Kiểm tra trước khi publish

Không phát hành một phiên bản mới nếu:

- Locale code sai.
- URL chưa publish.
- URL redirect hoặc trả lỗi.
- Bản dịch chưa được duyệt.
- Cluster mapping thiếu return links.
- Canonical không phù hợp.

### Xử lý khi gỡ một locale

Khi một phiên bản bị xóa hoặc ngừng hỗ trợ:

- Gỡ URL đó khỏi tập alternate của tất cả thành viên còn lại.
- Cập nhật sitemap.
- Xử lý URL cũ bằng redirect hoặc trạng thái phù hợp.
- Kiểm tra canonical và internal links.
- Cập nhật language selector.

Không chỉ gỡ thẻ ở trang đã xóa rồi để các phiên bản khác tiếp tục trỏ đến URL 404.

## 23. Đo lường sau khi triển khai

Hreflang không có báo cáo riêng trong Search Console cho biết mọi cụm đã hoàn toàn đúng. Cần kết hợp crawl nội bộ với dữ liệu index và hiệu suất.

### Crawler audit

Theo dõi:

- Tỷ lệ URL có self-reference.
- Tỷ lệ return links hợp lệ.
- Số mã locale không hợp lệ.
- Số URL alternate trả lỗi.
- Số cluster có tập phiên bản không đồng nhất.
- Số trang canonical hoặc noindex không phù hợp.

### Search Console

Theo dõi:

- URL nào được index.
- Google-selected canonical.
- Trang ngôn ngữ/khu vực nào nhận impressions và clicks.
- Truy vấn và quốc gia của người tìm kiếm.
- URL có đang xuất hiện ở thị trường phù hợp không.

Search Console không cung cấp một chỉ số “hreflang pass rate” tổng quát. Dùng crawler để kiểm tra cấu trúc, sau đó dùng Search Console để quan sát cách Google xử lý URL.

### Chỉ số kinh doanh

- Tỷ lệ truy cập đúng locale.
- Tỷ lệ người dùng chuyển phiên bản.
- Tỷ lệ chuyển đổi theo thị trường.
- Tỷ lệ thoát do nội dung hoặc giá không phù hợp.
- Lỗi đặt hàng do sai tiền tệ, khu vực giao hàng hoặc chính sách.

### Không kết luận chỉ từ thứ hạng

Nếu URL en-GB chưa xuất hiện như mong muốn, kiểm tra crawl, index, nội dung, canonical, hreflang và mức độ phù hợp truy vấn. Không giả định nguyên nhân duy nhất là thiếu một thẻ hreflang.

## 24. Checklist trước khi phát hành

### Cụm phiên bản

- [ ] Các URL thực sự là phiên bản ngôn ngữ/khu vực của cùng nội dung.
- [ ] Không ghép các trang chỉ có chủ đề liên quan.
- [ ] Mỗi phiên bản có URL riêng, truy cập được.
- [ ] Bản dịch hoặc bản địa hóa nội dung chính đã hoàn thành.

### Hreflang

- [ ] Mỗi URL liệt kê chính nó.
- [ ] Mỗi URL liệt kê tất cả phiên bản trong cụm.
- [ ] Mọi quan hệ có return link.
- [ ] Tập alternate giống nhau trên tất cả thành viên.
- [ ] Mỗi locale có một URL đích rõ ràng.
- [ ] Không có locale code trùng hoặc sai.

### Mã locale

- [ ] Language code theo ISO 639-1.
- [ ] Region code theo ISO 3166-1 Alpha 2 nếu dùng.
- [ ] Không dùng country code một mình.
- [ ] Không dùng mã nội bộ hoặc mã không được hỗ trợ.
- [ ] Viết region code hoa theo quy ước.

### x-default

- [ ] Có dùng x-default khi cần fallback.
- [ ] URL fallback tồn tại và có thể truy cập.
- [ ] Trang selector/fallback có nội dung và liên kết rõ.
- [ ] x-default nhất quán trên các phiên bản trong cụm.
- [ ] Không nhầm x-default với mã ngôn ngữ mặc định.

### Canonical và URL

- [ ] Hreflang dùng URL tuyệt đối.
- [ ] URL đích trả 200 và không redirect.
- [ ] Canonical phù hợp với ngôn ngữ và chiến lược khu vực.
- [ ] Không canonical tất cả locale về một ngôn ngữ mặc định nếu chúng là trang độc lập.
- [ ] Không có noindex hoặc robots block ngoài dự kiến.
- [ ] Sitemap, internal links và hreflang dùng URL chuẩn nhất quán.

### Sau phát hành

- [ ] Crawl lại toàn bộ cluster.
- [ ] Kiểm tra HTML head hoặc HTTP headers.
- [ ] Kiểm tra XML sitemap nếu dùng.
- [ ] Theo dõi index và canonical trong Search Console.
- [ ] Theo dõi hiệu suất theo quốc gia và locale.
- [ ] Cập nhật mapping khi thêm, sửa hoặc gỡ phiên bản.

## 25. Bài tập tự kiểm tra

Một website bán thiết bị có bốn thị trường:

- Tiếng Việt cho Việt Nam.
- Tiếng Anh cho Hoa Kỳ.
- Tiếng Anh cho Vương quốc Anh.
- Tiếng Pháp cho Canada.

Một bài hướng dẫn có đủ bốn phiên bản. Website có trang chọn ngôn ngữ chung. Trong lần audit, crawler phát hiện:

- Trang vi-VN tự tham chiếu đúng nhưng thiếu fr-CA.
- Trang en-US có đủ bốn phiên bản nhưng en-GB trỏ đến URL HTTP.
- Trang en-GB khai báo mã UK.
- Trang fr-CA trỏ ngược đến vi-VN và en-US nhưng thiếu chính nó.
- Tất cả trang canonical về URL en-US.
- Trang chọn ngôn ngữ chưa được khai báo x-default.

Hãy tự trả lời:

1. Cần dùng mã locale nào cho bốn thị trường?
2. Những trang nào thiếu self-reference hoặc alternate?
3. Cần kiểm tra và sửa return links ra sao?
4. URL HTTP cần được thay bằng URL nào?
5. Canonical hiện tại có phù hợp với bốn phiên bản đã bản địa hóa không?
6. Nên khai báo x-default đến URL nào?
7. Cần kiểm tra gì trước khi kết luận cụm đã hợp lệ?

### Gợi ý tự đối chiếu

- Dùng vi-VN, en-US, en-GB và fr-CA.
- Trang vi-VN phải thêm fr-CA; trang fr-CA phải tự tham chiếu và khai báo đủ bốn phiên bản.
- Mỗi URL trong cụm phải có cùng tập locale-URL và liên kết đối ứng hai chiều.
- Dùng HTTPS URL chuẩn cho en-GB.
- Nếu bốn trang có nội dung được bản địa hóa riêng, mỗi trang thường nên canonical về URL chuẩn của chính phiên bản đó. Nếu một số trang cùng ngôn ngữ chỉ là duplicate, cần đánh giá canonical theo nội dung thực tế.
- Có thể dùng trang chọn ngôn ngữ làm x-default nếu nó là fallback thực sự.
- Kiểm tra status 200, redirect, robots, noindex, canonical, nội dung chính, self-reference, return links, locale code và sitemap.

## 26. Ghi nhớ

- Hreflang mô tả quan hệ giữa các phiên bản ngôn ngữ/khu vực của cùng nội dung.
- Mỗi phiên bản phải liệt kê chính nó và tất cả alternate trong cụm.
- Mọi quan hệ cần return link từ trang đích về trang nguồn.
- Mỗi thành viên phải có cùng tập locale-URL.
- Mã ngôn ngữ dùng ISO 639-1; mã khu vực tùy chọn dùng ISO 3166-1 Alpha 2.
- Không dùng mã quốc gia đơn lẻ như VN hoặc US.
- x-default là fallback cho locale không được liệt kê, thường hữu ích với language selector.
- Hreflang không thay thế canonical; canonical không thay thế hreflang.
- Phiên bản localized độc lập thường canonical về URL chuẩn của chính nó; duplicate cùng ngôn ngữ cần đánh giá canonical phù hợp.
- Dùng URL tuyệt đối, cuối cùng, có thể crawl và trả 200.
- HTML, HTTP header và XML sitemap là các phương thức triển khai tương đương; chọn cách dễ quản lý.
- Google tự xác định ngôn ngữ trang; hreflang không phải công cụ dịch hoặc chỉ thị xếp hạng.
- Audit phải kiểm tra toàn bộ cluster, không chỉ một URL.

## Tài liệu tham khảo

Đối chiếu tài liệu Google Search Central hiện hành khi triển khai hoặc sửa hệ thống locale:

1. [Google Search Central: Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions) — self-reference, return links, mã locale, x-default, HTML, HTTP headers và sitemap.
2. [Google Search Central: Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites) — kiến trúc website đa ngôn ngữ/khu vực và xử lý nội dung trùng lặp.
3. [Google Search Central: How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — canonical, duplicate URLs và quan hệ với hreflang.
4. [Google Search Central: Fix canonicalization issues](https://developers.google.com/search/docs/crawling-indexing/canonicalization-troubleshooting) — chẩn đoán canonical và các biến thể khu vực.
