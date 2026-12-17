# Thiết kế phân cấp danh mục và danh mục con theo cách người dùng tìm sản phẩm hoặc nội dung

Kiến trúc website quyết định cách người dùng và công cụ tìm kiếm khám phá, hiểu và đi qua các phần nội dung. Một website có hàng nghìn sản phẩm hoặc bài viết nhưng phân cấp danh mục không rõ ràng sẽ khiến người dùng khó tìm thứ họ cần, các trang quan trọng ít được liên kết và crawler phải đi qua những đường dẫn khó hiểu.

Phân cấp danh mục nên phản ánh cách khách hàng nghĩ về sản phẩm, vấn đề họ muốn giải quyết và cách họ tìm kiếm. Với website thương mại điện tử, cấu trúc thường bắt đầu từ ngành hàng hoặc nhóm sản phẩm rồi đi xuống nhóm nhu cầu và loại sản phẩm. Với website nội dung, cấu trúc có thể bắt đầu từ chủ đề lớn rồi chia thành chủ đề con, hướng dẫn và tài liệu chuyên sâu. Cấu trúc tốt giúp người dùng dự đoán được nơi một sản phẩm hoặc bài viết sẽ nằm.

Sau bài học, bạn có thể:

- Phân biệt danh mục, danh mục con, trang sản phẩm, trang nội dung, thẻ và thuộc tính.
- Thiết kế phân cấp dựa trên nhu cầu tìm kiếm và cách người dùng phân loại thông tin.
- Quyết định khi nào nên tạo danh mục mới, gộp danh mục hoặc dùng bộ lọc.
- Tổ chức URL, điều hướng, breadcrumb và liên kết nội bộ nhất quán.
- Hạn chế danh mục mỏng, trùng lặp và các biến thể URL không có giá trị tìm kiếm riêng.
- Kiểm tra kiến trúc bằng tác vụ tìm kiếm, dữ liệu từ khóa, crawl và hiệu suất SEO.

## 1. Kiến trúc website là gì?

Kiến trúc website (website architecture) là cách tổ chức các trang, chủ đề, sản phẩm và mối quan hệ giữa chúng. Kiến trúc thể hiện qua:

- **Phân cấp nội dung:** trang chủ, danh mục cấp cao, danh mục con, trang chi tiết và nội dung hỗ trợ.
- **Điều hướng:** menu chính, menu phụ, breadcrumb, liên kết trong nội dung và các đường dẫn liên quan.
- **Cấu trúc URL:** cách biểu diễn vị trí hoặc loại tài nguyên trong địa chỉ trang.
- **Taxonomy:** hệ thống phân loại như danh mục, chủ đề, loại sản phẩm, thương hiệu hoặc thẻ.
- **Liên kết nội bộ:** cách các trang dẫn người dùng và crawler tới những trang khác.

Một cấu trúc rõ ràng giúp người dùng hiểu website có những nhóm gì và tìm được trang phù hợp với mục tiêu. Với công cụ tìm kiếm, liên kết nội bộ và phân cấp giúp khám phá URL, hiểu quan hệ giữa các trang và nhận biết những trang quan trọng.

Kiến trúc website không chỉ là sơ đồ URL hoặc cách đặt tên thư mục. Hai trang có thể có URL khác nhau nhưng vẫn cùng cấp trong điều hướng; ngược lại, URL có nhiều cấp không nhất thiết phản ánh một cấu trúc nội dung hữu ích. Cần thiết kế đồng thời taxonomy, điều hướng và liên kết.

## 2. Bắt đầu từ cách người dùng tìm và phân loại

Không nên bắt đầu bằng cấu trúc phòng ban nội bộ hoặc tên gọi mà doanh nghiệp quen dùng. Người dùng thường nghĩ theo sản phẩm, công việc, vấn đề, đặc tính hoặc kết quả họ muốn đạt.

Ví dụ, một cửa hàng bán thiết bị gia dụng có thể tổ chức hàng hóa theo ngành hàng:

- Nhà bếp
- Giặt và chăm sóc quần áo
- Làm mát và điều hòa không khí
- Thiết bị vệ sinh

Trong khi đó, người mua có thể tìm theo nhu cầu:

- Máy phù hợp với căn hộ nhỏ.
- Thiết bị tiết kiệm điện.
- Máy dễ vệ sinh.
- Sản phẩm cho gia đình có trẻ nhỏ.

Những nhu cầu này không nhất thiết đều cần trở thành danh mục chính. Một số phù hợp hơn với bộ lọc, trang hướng dẫn chọn mua hoặc landing page chuyên biệt. Cần hiểu cả cách người dùng phân loại và loại trang mà họ mong đợi khi tìm kiếm.

### Thu thập bằng chứng trước khi vẽ cây danh mục

| Nguồn | Điều cần tìm |
|---|---|
| Truy vấn Search Console | Người dùng dùng từ nào để tìm đến website và trang nào nhận truy vấn |
| Công cụ nghiên cứu từ khóa | Nhóm nhu cầu, biến thể từ khóa và chủ đề liên quan |
| SERP | Loại trang đang xếp hạng: danh mục, sản phẩm, hướng dẫn, so sánh hay trang địa phương |
| Tìm kiếm nội bộ | Cụm từ người dùng nhập khi không tìm thấy mục trong điều hướng |
| Dữ liệu bán hàng | Nhóm sản phẩm thường được mua cùng nhau, câu hỏi trước mua và lý do chọn |
| Hỗ trợ khách hàng | Cách khách mô tả vấn đề, thuộc tính họ quan tâm và điểm gây nhầm lẫn |
| Nghiên cứu người dùng | Cách người dùng tự nhóm sản phẩm hoặc nội dung khi làm nhiệm vụ phân loại |
| Phân tích đối thủ | Các nhóm danh mục phổ biến và nhu cầu đang được phục vụ |

Không nên sao chép nguyên cấu trúc của đối thủ. Đối thủ có thể có danh mục sản phẩm, nguồn lực hoặc phân khúc khác. Dùng dữ liệu để hình thành giả thuyết, sau đó kiểm tra với người dùng và mục tiêu kinh doanh của website.

## 3. Phân biệt danh mục, danh mục con, trang chi tiết và bộ lọc

Các loại trang có vai trò khác nhau. Nếu dùng sai loại, website có thể tạo nhiều trang trùng lặp hoặc buộc người dùng đi qua các bước không cần thiết.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Danh mục cấp cao | Gom nhóm lớn có nhu cầu hoặc chủng loại chung | Thiết bị nhà bếp |
| Danh mục con | Chia nhóm lớn thành các nhóm hẹp hơn, có ý nghĩa độc lập | Máy xay, máy ép, nồi chiên |
| Trang sản phẩm | Cung cấp thông tin và hành động cho một sản phẩm cụ thể | Một mẫu máy xay với mã hàng riêng |
| Trang chủ đề | Gom nội dung cùng một chủ đề hoặc nhu cầu thông tin | Hướng dẫn chọn máy xay |
| Bài viết/tài liệu | Giải đáp một câu hỏi hoặc nhiệm vụ cụ thể | Cách vệ sinh máy xay |
| Bộ lọc | Thu hẹp danh sách theo thuộc tính | Công suất, giá, thương hiệu, màu |
| Thẻ (tag) | Gắn nhãn xuyên danh mục cho nội dung có điểm chung | Tiết kiệm điện, dành cho người mới |
| Trang tìm kiếm nội bộ | Hiển thị kết quả theo từ khóa người dùng nhập | Kết quả cho máy xay mini |

Danh mục thường tạo ra một nhóm trang có chủ đề và nhu cầu đủ rõ. Bộ lọc chỉ thay đổi tập kết quả dựa trên thuộc tính. Tag kết nối các nội dung có liên quan nhưng không nhất thiết tạo ra một nhánh phân cấp mới.

Không phải mọi thuộc tính hoặc thẻ đều cần URL có thể lập chỉ mục. Nếu mỗi lựa chọn bộ lọc tạo ra một trang gần giống danh mục gốc, website có thể phát sinh số lượng URL rất lớn mà không tạo thêm giá trị.

## 4. Xây dựng cây danh mục theo nhóm nhu cầu

Một cây danh mục nên có quan hệ cha – con dễ hiểu. Mỗi danh mục con phải thuộc về danh mục cha hợp lý, tên gọi phải dễ đoán và phạm vi nội dung không chồng lấn quá nhiều.

Ví dụ minh họa cho website bán thiết bị nhà bếp:

~~~mermaid
flowchart TD
    A[Thiết bị nhà bếp] --> B[Thiết bị chế biến]
    A --> C[Thiết bị nấu]
    A --> D[Thiết bị bảo quản]
    B --> E[Máy xay]
    B --> F[Máy ép]
    B --> G[Máy trộn]
    C --> H[Nồi chiên không dầu]
    C --> I[Bếp điện]
    C --> J[Lò nướng]
    D --> K[Tủ lạnh]
    D --> L[Tủ đông]
~~~

Trong cấu trúc này, Thiết bị nhà bếp là danh mục rộng; Thiết bị chế biến, Thiết bị nấu và Thiết bị bảo quản là các nhánh theo công dụng; Máy xay, Máy ép và Máy trộn là các danh mục cụ thể hơn. Mỗi sản phẩm nằm trong một hoặc một số danh mục phù hợp theo quy tắc quản trị đã định.

Đây là một cách phân loại để bắt đầu. Với danh mục thực tế, cần xác minh tên gọi và ranh giới giữa các nhóm bằng dữ liệu truy vấn, danh mục hàng hóa và cách khách hàng tìm kiếm.

### Nguyên tắc phân cấp

1. **Từ rộng tới hẹp:** danh mục cha có phạm vi rộng hơn và bao gồm các nhóm con.
2. **Cùng cấp phải cùng logic:** không đặt một nhánh theo công dụng cạnh một nhánh theo màu sắc nếu chúng không cùng vai trò phân loại.
3. **Tên gọi dễ hiểu:** ưu tiên từ ngữ khách hàng sử dụng, tránh thuật ngữ nội bộ.
4. **Phạm vi không chồng lấn tùy tiện:** người dùng cần hiểu sản phẩm hoặc bài viết nên nằm ở đâu.
5. **Có nội dung thực:** danh mục cần đủ sản phẩm, bài viết hoặc thông tin để hữu ích.
6. **Có đường đi tiếp:** danh mục cần dẫn tới nhóm con, trang chi tiết hoặc nội dung hỗ trợ phù hợp.
7. **Có thể mở rộng:** cấu trúc cần chịu được việc bổ sung nhóm mới mà không phải thay đổi toàn bộ website.

Không có một số cấp danh mục tối ưu cho mọi website. Hãy giữ cấu trúc đủ nông để người dùng tiếp cận nhanh, nhưng đủ sâu để các nhóm khác biệt có trang và nội dung riêng.

## 5. Quyết định độ rộng và độ sâu của cấu trúc

Độ rộng là số nhánh ở một cấp; độ sâu là số cấp từ trang gốc tới trang đích. Cấu trúc quá rộng có thể tạo menu khó quét; cấu trúc quá sâu có thể khiến người dùng khó tìm trang quan trọng.

### Khi danh mục quá rộng

Dấu hiệu:

- Menu cấp cao có quá nhiều mục khó phân biệt.
- Nhiều nhóm sản phẩm không cùng bản chất bị gom chung.
- Người dùng phải dùng bộ lọc phức tạp để tìm loại sản phẩm cơ bản.
- Các danh mục lớn có chủ đề quá rộng, khó tạo nội dung mô tả hữu ích.

Cách xử lý:

- Nhóm các mục có cùng nhu cầu hoặc công dụng.
- Tách nhóm lớn khi có bằng chứng về nhu cầu riêng.
- Dùng danh mục con thay vì đưa tất cả mục vào menu cấp đầu.
- Dùng bộ lọc cho thuộc tính xuyên suốt nhiều nhóm.

### Khi danh mục quá sâu

Dấu hiệu:

- Người dùng phải qua nhiều trang trung gian trước khi thấy sản phẩm hoặc bài viết.
- Danh mục trung gian chỉ có một vài mục và không cung cấp thông tin riêng.
- Các trang quan trọng ít liên kết nội bộ.
- Breadcrumb hoặc menu không giúp người dùng hiểu vị trí hiện tại.

Cách xử lý:

- Gộp các cấp không tạo giá trị riêng.
- Đưa liên kết tới danh mục quan trọng từ trang cha hoặc trang tổng quan.
- Dùng bộ lọc để xử lý biến thể thuộc tính.
- Tạo lối đi tắt qua menu hoặc landing page khi có nhóm nhu cầu quan trọng.

### Click depth và khả năng khám phá

Click depth là số lần nhấp cần thiết để đi từ một trang gốc hoặc điểm điều hướng tới trang đích. Trang quan trọng thường nên có đường dẫn dễ tìm qua menu, danh mục hoặc liên kết nội bộ.

Không có quy tắc cứng rằng mọi trang phải nằm trong ba lần nhấp. Một trang sâu vẫn có thể được khám phá tốt nếu có liên kết nội bộ phù hợp, sitemap và cấu trúc logic; ngược lại, trang ở gần trang chủ vẫn có thể khó hiểu nếu điều hướng lộn xộn. Hãy đánh giá đường đi thực tế, tầm quan trọng và khả năng truy cập của từng nhóm trang.

## 6. Chọn tên danh mục theo ngôn ngữ tìm kiếm

Tên danh mục vừa là nhãn điều hướng vừa có thể xuất hiện trong title, heading, breadcrumb và URL. Tên nên mô tả chính xác nội dung, dùng ngôn ngữ tự nhiên và phù hợp với cách khách hàng tìm.

### Cách chọn tên

- Dùng tên gọi phổ biến mà khách hàng hiểu.
- Ưu tiên danh từ hoặc cụm từ mô tả loại sản phẩm/chủ đề.
- Tránh nhồi nhiều biến thể từ khóa vào một nhãn.
- Tránh tên quá sáng tạo nhưng không thể hiện rõ nội dung.
- Phân biệt các nhóm gần nghĩa bằng tiêu chí có ý nghĩa với người dùng.
- Kiểm tra cách gọi theo vùng miền, ngành và ngôn ngữ của thị trường mục tiêu.

Ví dụ, khách hàng có thể tìm máy lọc không khí thay vì một tên phân loại nội bộ như giải pháp xử lý bụi mịn gia đình. Tên nội bộ có thể dùng trong nội dung giải thích, nhưng nhãn danh mục nên ưu tiên cách gọi dễ nhận biết.

### Không tạo danh mục chỉ vì có thêm một biến thể từ khóa

Các truy vấn như máy lọc không khí cho phòng ngủ, máy lọc không khí phòng khách và máy lọc không khí căn hộ nhỏ có thể cùng dẫn tới một danh mục máy lọc không khí với bộ lọc diện tích hoặc hướng dẫn chọn công suất. Chỉ nên tạo trang riêng nếu nhu cầu và tập sản phẩm đủ khác biệt để người dùng cần một trang đích chuyên biệt.

Hãy kiểm tra SERP: nếu các biến thể có cùng loại trang và cùng nhóm kết quả, có thể chúng thuộc một cụm nhu cầu. Nếu SERP khác biệt rõ và người dùng cần thông tin riêng, cân nhắc tách trang.

## 7. Gắn sản phẩm và nội dung vào danh mục phù hợp

Một sản phẩm hoặc bài viết có thể liên quan tới nhiều nhu cầu. Tuy nhiên, việc gắn vào nhiều danh mục cần có quy tắc để tránh tạo ra cấu trúc khó hiểu và URL trùng lặp.

### Với sản phẩm

Một sản phẩm có thể:

- Có một danh mục chính để xác định vị trí mặc định trong breadcrumb và điều hướng.
- Xuất hiện trong các danh mục phụ phù hợp nếu hệ thống hỗ trợ nhiều quan hệ.
- Có thuộc tính như thương hiệu, công suất, kích thước, màu hoặc mức giá để người dùng lọc.
- Được liên kết từ các trang hướng dẫn hoặc trang so sánh liên quan.

Nếu sản phẩm xuất hiện trong nhiều danh mục, nên thống nhất URL chuẩn của trang sản phẩm. Không tạo một bản sao sản phẩm cho từng đường dẫn danh mục nếu nội dung và mã sản phẩm không khác nhau.

### Với nội dung

Một bài viết có thể hỗ trợ một chủ đề chính và liên quan tới các chủ đề phụ. Ví dụ, bài Cách chọn máy lọc không khí cho phòng ngủ có thể thuộc chủ đề thiết bị lọc không khí và liên kết tới trang sản phẩm phù hợp.

Không nên gắn bài vào quá nhiều danh mục chỉ để tăng liên kết. Chọn một vị trí chính trong taxonomy, sau đó dùng liên kết nội bộ theo ngữ cảnh để kết nối tới các nội dung liên quan.

### Danh mục và trang chủ đề

Danh mục sản phẩm thường tập trung vào việc khám phá và chọn sản phẩm. Trang chủ đề nội dung thường tập trung vào việc học, giải quyết vấn đề hoặc khám phá một nhóm kiến thức. Hai loại trang có thể liên kết với nhau nhưng không nên thay thế nhau khi ý định khác biệt.

Ví dụ:

- Danh mục Máy lọc không khí giúp xem và lọc sản phẩm.
- Trang chủ đề Hướng dẫn chọn máy lọc không khí giúp hiểu diện tích phòng, công suất, bộ lọc và chi phí vận hành.
- Bài Khi nào cần thay màng lọc? giải đáp một câu hỏi cụ thể.

## 8. Dùng bộ lọc và thuộc tính mà không tạo vô hạn URL

Bộ lọc giúp người dùng thu hẹp danh sách theo thuộc tính. Trong thương mại điện tử, thuộc tính thường gồm:

- Giá.
- Thương hiệu.
- Kích thước hoặc dung tích.
- Màu sắc.
- Công suất hoặc thông số kỹ thuật.
- Tính năng.
- Tình trạng còn hàng.
- Đánh giá hoặc mức xếp hạng.

Một trang danh mục có thể tạo ra nhiều tổ hợp bộ lọc. Nếu mọi tổ hợp đều có URL có thể crawl và index, số lượng URL có thể tăng rất nhanh.

Ví dụ, danh mục máy lọc không khí có 8 thương hiệu, 5 mức giá, 4 diện tích phòng và 3 màu. Nếu người dùng có thể kết hợp mọi lựa chọn, hệ thống có thể tạo ra hàng trăm hoặc hàng nghìn URL biến thể, dù nhiều trang chỉ khác nhau một vài sản phẩm.

### Quyết định bộ lọc nào nên có trang tìm kiếm riêng

Một tổ hợp bộ lọc chỉ nên cân nhắc thành landing page có thể lập chỉ mục khi:

- Có nhu cầu tìm kiếm riêng được xác nhận.
- SERP cho thấy người dùng cần một trang chuyên biệt.
- Tập sản phẩm hoặc nội dung đủ khác biệt và hữu ích.
- Có tiêu đề, mô tả, nội dung và điều hướng phù hợp.
- Có thể duy trì dữ liệu và tránh trùng lặp với danh mục gốc.

Ví dụ, máy lọc không khí cho phòng ngủ có thể có nhu cầu rõ và tập sản phẩm được tuyển chọn. Nhưng tổ hợp máy lọc không khí màu trắng dưới một mức giá cụ thể, sắp xếp theo đánh giá có thể chỉ là trạng thái lọc tạm thời, không cần tạo trang SEO riêng.

### Quản lý URL bộ lọc

Các lựa chọn kỹ thuật phụ thuộc nền tảng, nhưng cần xác định rõ:

- Bộ lọc nào chỉ thay đổi trạng thái giao diện và không cần URL riêng.
- Bộ lọc nào tạo URL để người dùng chia sẻ hoặc quay lại.
- URL nào được phép crawl và URL nào cần hạn chế khám phá.
- URL nào có nội dung đủ khác biệt để xem xét lập chỉ mục.
- Cách xử lý canonical, robots và liên kết tới biến thể.
- Cách tránh tạo chuỗi tham số hoặc tổ hợp vô hạn.

Không dùng robots.txt, noindex và canonical thay thế lẫn nhau một cách máy móc. Mỗi cơ chế có vai trò khác nhau; cần thiết kế chính sách crawl và index nhất quán cho hệ thống URL lọc.

## 9. Tổ chức URL theo kiến trúc nội dung

URL nên dễ đọc, ổn định và phản ánh nội dung hoặc vị trí logic của trang khi điều đó hữu ích. Ví dụ:

~~~text
example.com/thiet-bi-nha-bep/
example.com/thiet-bi-nha-bep/thiet-bi-che-bien/
example.com/thiet-bi-nha-bep/thiet-bi-che-bien/may-xay/
example.com/san-pham/may-xay-a/
example.com/huong-dan/chon-may-xay/
~~~

Đây là một phương án minh họa. Website có thể dùng cấu trúc URL phẳng hơn, chẳng hạn /may-xay-a/, trong khi vẫn thể hiện quan hệ danh mục bằng breadcrumb và liên kết nội bộ. Điều quan trọng là URL ổn định, không gây nhầm lẫn và không tạo nhiều địa chỉ cho cùng một nội dung.

### Nguyên tắc URL

- Dùng từ ngắn gọn, mô tả nội dung và nhất quán.
- Tránh đưa các tham số sắp xếp, phiên lọc hoặc tracking vào URL chuẩn nếu chúng không tạo nội dung riêng.
- Hạn chế đổi URL đã có lịch sử và liên kết nếu không có lý do rõ ràng.
- Nếu đổi URL, lập kế hoạch chuyển hướng 301 phù hợp và cập nhật liên kết nội bộ, sitemap, canonical.
- Bảo đảm phiên bản HTTP/HTTPS, hostname và dấu gạch chéo được chuẩn hóa.
- Không cố nhồi mọi cấp danh mục vào URL nếu làm địa chỉ quá dài hoặc khó duy trì.

URL là một tín hiệu cấu trúc, nhưng công cụ tìm kiếm còn dựa vào nội dung và liên kết để hiểu quan hệ giữa các trang.

## 10. Thiết kế menu, breadcrumb và liên kết nội bộ

Taxonomy chỉ hữu ích khi người dùng có thể điều hướng qua nó. Cần kết hợp menu, breadcrumb, trang danh mục và liên kết theo ngữ cảnh.

### Menu chính

Menu chính nên thể hiện những nhóm lớn mà người dùng thường cần. Tránh đưa mọi danh mục con vào một menu dài. Có thể dùng menu nhiều cấp hoặc mega menu nếu nhóm sản phẩm rộng, nhưng nhãn và thứ tự cần dễ quét.

Nguyên tắc:

- Ưu tiên nhóm có nhu cầu lớn hoặc quan trọng với mục tiêu kinh doanh.
- Dùng nhãn ngắn, quen thuộc và phân biệt rõ.
- Không thay đổi tên mục quá thường xuyên.
- Bảo đảm menu hoạt động trên thiết bị di động và có thể truy cập bằng bàn phím.
- Dùng liên kết HTML có đích rõ ràng cho các mục điều hướng quan trọng.

### Breadcrumb

Breadcrumb cho biết vị trí hiện tại trong cấu trúc website và tạo đường quay lại cấp cha.

Ví dụ:

~~~text
Trang chủ > Thiết bị nhà bếp > Thiết bị chế biến > Máy xay
~~~

Breadcrumb nên phản ánh quan hệ hợp lý và nhất quán với danh mục chính. Nếu sản phẩm nằm trong nhiều danh mục, chọn đường dẫn chính theo quy tắc rõ ràng thay vì hiển thị ngẫu nhiên.

Breadcrumb giúp người dùng định hướng và cung cấp liên kết nội bộ. Có thể dùng dữ liệu có cấu trúc BreadcrumbList khi phù hợp, nhưng markup phải khớp với breadcrumb hiển thị trên trang.

### Liên kết nội bộ

Liên kết nội bộ nên kết nối:

- Danh mục cha tới danh mục con.
- Danh mục tới sản phẩm hoặc bài viết quan trọng.
- Trang sản phẩm tới hướng dẫn sử dụng, bảo trì hoặc sản phẩm thay thế.
- Bài hướng dẫn tới danh mục hoặc sản phẩm liên quan khi phù hợp.
- Các trang chủ đề tới bài viết chuyên sâu trong cùng cụm.

Anchor text cần mô tả đích đến tự nhiên. Không lặp chính xác một từ khóa ở mọi liên kết nếu điều đó làm nội dung gượng ép.

Không dựa hoàn toàn vào hộp tìm kiếm nội bộ hoặc tương tác JavaScript để người dùng và crawler khám phá nội dung quan trọng. Cần có đường dẫn liên kết có thể truy cập.

## 11. Thiết kế trang danh mục có giá trị

Trang danh mục không nên chỉ là danh sách liên kết hoặc tập sản phẩm không có ngữ cảnh. Trang cần giúp người dùng hiểu nhóm nội dung, so sánh lựa chọn và tiến tới trang chi tiết.

### Thành phần thường hữu ích

- Tên danh mục rõ ràng và heading chính phù hợp.
- Đoạn giới thiệu ngắn giải thích phạm vi danh mục.
- Danh mục con hoặc nhóm sản phẩm nổi bật.
- Bộ lọc và sắp xếp phù hợp.
- Sản phẩm hoặc nội dung có thể khám phá.
- Thông tin giúp lựa chọn như thông số, công dụng hoặc tiêu chí so sánh.
- Liên kết tới hướng dẫn và câu hỏi liên quan.
- Nội dung bổ sung khi cần giải thích một chủ đề phức tạp.

Không phải trang nào cũng cần một bài mô tả dài. Độ dài nội dung nên phục vụ nhu cầu, tránh đẩy danh sách sản phẩm quan trọng xuống quá sâu hoặc lặp lại văn bản chung ở hàng trăm danh mục.

### Tránh danh mục mỏng

Danh mục mỏng có thể xuất hiện khi:

- Không có sản phẩm hoặc nội dung phù hợp.
- Chỉ có một vài mục nhưng không có lý do tồn tại độc lập.
- Nội dung mô tả gần như giống hệt danh mục cha.
- Trang được tạo chỉ để nhắm một biến thể từ khóa.
- Người dùng không thể thực hiện bước tiếp theo có ích.

Khi gặp danh mục mỏng, cân nhắc gộp vào danh mục liên quan, bổ sung sản phẩm/nội dung thực sự phù hợp, hoặc giữ trang ở trạng thái không được lập chỉ mục nếu có lý do nghiệp vụ. Không tạo nội dung chung chung chỉ để làm trang trông dài hơn.

## 12. Quản lý danh mục trùng lặp và nội dung giao nhau

Hai danh mục có thể khác tên nhưng chứa gần như cùng sản phẩm hoặc bài viết. Điều này khiến người dùng khó phân biệt và làm tín hiệu nội dung bị phân tán.

Ví dụ:

- Máy lọc nước gia đình
- Máy lọc nước dùng trong nhà
- Máy lọc nước cho hộ gia đình

Nếu ba trang cùng phục vụ một nhu cầu và cùng tập sản phẩm, có thể nên gộp thành một danh mục rõ ràng. Những biến thể ngôn ngữ khác nên được xử lý trong nội dung, bộ lọc hoặc nhóm từ khóa, trừ khi có ý định và nhu cầu riêng được xác nhận.

### Cách quyết định gộp hay tách

| Câu hỏi | Nếu câu trả lời là có | Hướng cân nhắc |
|---|---|---|
| Hai nhóm có cùng ý định tìm kiếm không? | Có | Có thể gộp |
| SERP cho hai nhóm có cùng loại trang và đối thủ không? | Có | Có thể gộp |
| Tập sản phẩm/nội dung gần như giống nhau không? | Có | Có thể gộp |
| Người dùng cần tiêu chí, thông tin hoặc hành động khác nhau không? | Có | Cân nhắc tách |
| Có đủ sản phẩm/nội dung và bằng chứng nhu cầu riêng không? | Có | Có cơ sở tạo trang riêng |
| Có thể duy trì trang riêng hữu ích lâu dài không? | Không | Tránh tách chỉ vì từ khóa |

Khi gộp trang đã tồn tại, cần rà soát URL, traffic, liên kết nội bộ và backlink trước khi chuyển hướng. Dùng redirect phù hợp tới trang thay thế gần nhất; không chuyển tất cả URL cũ về trang chủ.

## 13. Kiến trúc cho website nội dung và website thương mại điện tử

Hai loại website có thể dùng chung nguyên tắc phân cấp nhưng mục tiêu điều hướng khác nhau.

### Website thương mại điện tử

Thường tổ chức theo:

- Ngành hàng hoặc loại sản phẩm.
- Nhóm công dụng hoặc nhu cầu.
- Thương hiệu và thuộc tính sản phẩm.
- Danh mục con và trang sản phẩm.
- Nội dung hỗ trợ mua, sử dụng và bảo trì.

Ưu tiên giúp người mua tìm, lọc, so sánh và mua sản phẩm. Trang danh mục cần kết nối tới sản phẩm còn kinh doanh và thông tin lựa chọn.

### Website nội dung

Thường tổ chức theo:

- Chủ đề lớn.
- Chủ đề con hoặc cụm chủ đề.
- Hướng dẫn nền tảng.
- Bài chuyên sâu, nghiên cứu, câu hỏi và tài liệu.

Ưu tiên giúp người đọc đi từ câu hỏi rộng tới nội dung cụ thể, hiểu quan hệ giữa các bài và khám phá chủ đề tiếp theo.

Ví dụ cấu trúc website nội dung về chăm sóc cây:

~~~mermaid
flowchart TD
    A[Chăm sóc cây] --> B[Cây trong nhà]
    A --> C[Cây ngoài trời]
    A --> D[Đất và dinh dưỡng]
    B --> E[Ánh sáng trong nhà]
    B --> F[Tưới nước]
    B --> G[Phòng trừ sâu bệnh]
    F --> H[Cách nhận biết cây thiếu nước]
    F --> I[Lịch tưới theo loại cây]
~~~

Một bài viết có thể liên kết tới nhiều chủ đề liên quan, nhưng cần có một vị trí chính trong taxonomy để người dùng hiểu cấu trúc.

## 14. Quy trình thiết kế hoặc tái cấu trúc danh mục

Khi xây mới hoặc cải tổ website, có thể triển khai theo trình tự:

1. **Xác định mục tiêu và người dùng:** biết website phục vụ ai, nhu cầu nào và hành động mong muốn.
2. **Kiểm kê nội dung/tài sản:** lập danh sách sản phẩm, trang, bài viết, loại nội dung và URL hiện có.
3. **Thu thập ngôn ngữ tìm kiếm:** lấy truy vấn, từ khóa, câu hỏi, thuật ngữ và cách phân loại từ khách hàng.
4. **Gom nhóm nhu cầu:** phân cụm theo ý định, loại sản phẩm, chủ đề và tác vụ người dùng.
5. **Phác thảo taxonomy:** xác định danh mục cấp cao, danh mục con, thuộc tính và tag.
6. **Kiểm tra với người dùng:** yêu cầu người dùng phân loại hoặc tìm một số mục tiêu mẫu.
7. **Kiểm tra SERP:** xác nhận loại trang và phạm vi nội dung phù hợp với từng cụm truy vấn.
8. **Thiết kế URL và điều hướng:** quy định URL chuẩn, menu, breadcrumb và liên kết nội bộ.
9. **Xác định chính sách index:** quyết định danh mục, trang lọc, trang tìm kiếm và biến thể nào có giá trị để lập chỉ mục.
10. **Lập kế hoạch chuyển đổi:** ánh xạ URL cũ sang URL mới, redirect, canonical, sitemap và kiểm thử.
11. **Đo lường sau triển khai:** theo dõi crawl, index, click, hành vi tìm kiếm nội bộ và chuyển đổi.

### Kiểm tra taxonomy bằng card sorting

Card sorting là phương pháp nghiên cứu trong đó người tham gia tự nhóm các thẻ đại diện cho sản phẩm, chủ đề hoặc nội dung.

- **Open card sorting:** người tham gia tự tạo nhóm và đặt tên.
- **Closed card sorting:** người tham gia phân loại vào các nhóm đã được định nghĩa.
- **Hybrid card sorting:** người tham gia có nhóm gợi ý nhưng vẫn có thể tạo nhóm mới.

Phương pháp này giúp phát hiện cách người dùng nghĩ về danh mục và nhãn. Kết quả cần được kết hợp với dữ liệu tìm kiếm và mục tiêu kinh doanh; một nhóm người tham gia nhỏ không đại diện tự động cho toàn bộ thị trường.

### Kiểm tra điều hướng bằng tree testing

Tree testing đánh giá xem người dùng có tìm được một mục trong cây điều hướng mà không cần giao diện thiết kế hoàn chỉnh hay không.

Ví dụ nhiệm vụ:

> Hãy tìm nơi bạn sẽ xem các mẫu máy lọc không khí phù hợp với phòng ngủ nhỏ.

Ghi nhận:

- Tỷ lệ tìm đúng mục.
- Thời gian hoàn thành.
- Đường đi người tham gia đã chọn.
- Điểm họ do dự hoặc quay lại.
- Cách họ gọi tên nhóm mà họ mong đợi.

Nếu nhiều người chọn nhánh sai, cần xem lại tên danh mục, ranh giới giữa nhóm hoặc thứ tự điều hướng.

## 15. Kiểm tra kiến trúc bằng dữ liệu SEO

Sau khi xây dựng cấu trúc, cần xác minh nó hoạt động trên website thật.

### Kiểm tra crawl

- Crawler có thể khám phá các danh mục và trang quan trọng qua liên kết HTML không?
- Các trang có trả mã trạng thái phù hợp không?
- Có vòng lặp hoặc chuỗi redirect dài không?
- Có quá nhiều URL bộ lọc, sắp xếp hoặc tham số không cần thiết không?
- Các trang quan trọng có bị orphan, tức không có liên kết nội bộ phù hợp, không?

### Kiểm tra indexability

- Danh mục quan trọng có thể được lập chỉ mục không?
- Canonical có trỏ đúng URL chuẩn không?
- Meta robots và X-Robots-Tag có chỉ thị ngoài ý muốn không?
- Trang lọc và trang tìm kiếm nội bộ có chính sách rõ ràng không?
- Sitemap có chứa URL chuẩn, có thể truy cập và phù hợp không?

Không phải mọi URL có thể crawl đều nên được index. Cần ưu tiên những trang có nội dung độc lập và đáp ứng nhu cầu tìm kiếm thực tế.

### Kiểm tra phân phối liên kết nội bộ

Quan sát:

- Danh mục nào nhận nhiều liên kết từ menu và trang quan trọng?
- Trang sản phẩm hoặc bài viết quan trọng có được liên kết từ danh mục phù hợp không?
- Có danh mục ít liên kết dù có giá trị kinh doanh cao không?
- Anchor text có giúp hiểu đích đến không?
- Có trang nào nhận nhiều liên kết nhưng nội dung ít giá trị không?

Không nên chỉ tối ưu số lượng liên kết. Mối quan hệ và ngữ cảnh của liên kết mới giúp người dùng hiểu vì sao nên đi tới trang đích.

### Kiểm tra hiệu suất theo nhóm trang

Trong Search Console và công cụ phân tích, có thể phân đoạn theo loại URL hoặc danh mục để theo dõi:

- Impressions, clicks, CTR và vị trí của nhóm trang.
- Số URL được lập chỉ mục so với số URL hợp lệ dự kiến.
- Trang nhận truy vấn không phù hợp hoặc nhiều truy vấn trùng lặp.
- Phiên, chuyển đổi và doanh thu theo danh mục.
- Tìm kiếm nội bộ không có kết quả hoặc người dùng phải tìm lại nhiều lần.

Nếu một danh mục có nhiều impressions nhưng ít click hoặc chuyển đổi, hãy kiểm tra ý định, SERP, title, chất lượng trang và tập sản phẩm trước khi kết luận cấu trúc sai.

## 16. Quản trị thay đổi kiến trúc

Danh mục và taxonomy có thể thay đổi khi doanh nghiệp bổ sung sản phẩm, thay đổi chiến lược hoặc hiểu rõ hơn về khách hàng. Mỗi thay đổi cần được quản lý để tránh phá vỡ URL, liên kết và lịch sử tìm kiếm.

Trước khi đổi:

- Xác định lý do và mục tiêu của thay đổi.
- Kiểm kê URL, traffic, backlink và chuyển đổi của trang bị ảnh hưởng.
- Quyết định trang nào giữ, gộp, tách, chuyển hướng hoặc ngừng phục vụ.
- Lập bản đồ URL cũ sang URL mới.
- Cập nhật menu, breadcrumb, liên kết nội bộ và sitemap.
- Kiểm tra canonical, robots và redirect.
- Chuẩn bị theo dõi lỗi 404, 5xx, redirect chain và thay đổi index sau phát hành.

Không đổi URL chỉ để làm cây danh mục trông đẹp hơn nếu lợi ích không đủ lớn. Khi thay đổi có tác động rộng, hãy thử nghiệm trên một phần phù hợp và chuẩn bị phương án khôi phục.

## 17. Ví dụ thực hành: tổ chức danh mục cho cửa hàng thời trang

Giả sử website bán quần áo cho người trưởng thành. Dữ liệu tìm kiếm và câu hỏi khách hàng cho thấy người dùng thường tìm theo loại trang phục, đối tượng, dịp sử dụng và chất liệu.

### Phân cấp danh mục đề xuất

~~~mermaid
flowchart TD
    A[Thời trang] --> B[Thời trang nữ]
    A --> C[Thời trang nam]
    A --> D[Phụ kiện]
    B --> E[Áo nữ]
    B --> F[Quần nữ]
    B --> G[Váy và đầm]
    C --> H[Áo nam]
    C --> I[Quần nam]
    C --> J[Áo khoác nam]
    D --> K[Túi xách]
    D --> L[Thắt lưng]
    D --> M[Ví]
~~~

### Thuộc tính và bộ lọc

Các thuộc tính như kích cỡ, màu sắc, chất liệu, thương hiệu và khoảng giá có thể dùng để lọc trong danh mục. Không phải mọi tổ hợp đều cần trang SEO riêng.

Ví dụ, váy công sở nữ có thể là một nhóm nhu cầu đủ rõ nếu có sản phẩm và SERP riêng. Váy nữ màu xanh, size M, dưới một mức giá cụ thể thường là trạng thái lọc phục vụ lựa chọn tức thời, không nhất thiết cần index.

### Kết nối nội dung hỗ trợ

- Trang Cách chọn size váy liên kết tới danh mục váy và hướng dẫn đo cơ thể.
- Bài Cách phối đồ công sở liên kết tới nhóm áo, quần và váy phù hợp.
- Trang sản phẩm liên kết tới bảng kích cỡ, hướng dẫn bảo quản và sản phẩm liên quan.

### Kiểm tra với người dùng

Yêu cầu người mua tìm một chiếc váy công sở theo kích cỡ và ngân sách. Nếu họ liên tục vào Váy và đầm rồi quay lại menu để tìm Thời trang nữ, có thể nhãn hoặc vị trí điều hướng chưa rõ. Dùng kết quả thử nghiệm để điều chỉnh menu, không tạo thêm danh mục chỉ vì một vài người không tìm thấy ngay.

## Checklist thiết kế phân cấp danh mục

- [ ] Cấu trúc xuất phát từ nhu cầu người dùng và mục tiêu kinh doanh.
- [ ] Đã kiểm tra truy vấn, SERP, tìm kiếm nội bộ và phản hồi khách hàng.
- [ ] Phân biệt rõ danh mục, danh mục con, trang chi tiết, tag và thuộc tính.
- [ ] Mỗi cấp có logic phân loại nhất quán và tên gọi dễ hiểu.
- [ ] Độ rộng và độ sâu hỗ trợ người dùng tìm trang quan trọng thuận tiện.
- [ ] Không tạo danh mục chỉ vì một biến thể từ khóa.
- [ ] Sản phẩm và nội dung có vị trí chính rõ ràng trong taxonomy.
- [ ] Bộ lọc không tạo vô hạn URL có thể crawl/index.
- [ ] URL ổn định, dễ đọc và có chính sách chuẩn hóa.
- [ ] Menu, breadcrumb và liên kết nội bộ phản ánh cấu trúc hợp lý.
- [ ] Trang danh mục cung cấp giá trị và đường đi tiếp cho người dùng.
- [ ] Danh mục mỏng hoặc trùng lặp được gộp, cải thiện hoặc xử lý phù hợp.
- [ ] Đã kiểm tra crawl, indexability và phân phối liên kết nội bộ.
- [ ] Có kế hoạch kiểm thử và theo dõi khi thay đổi kiến trúc.

## Ghi nhớ

Phân cấp danh mục tốt phản ánh cách người dùng tìm, hiểu và lựa chọn sản phẩm hoặc nội dung. Hãy dùng dữ liệu truy vấn, SERP và nghiên cứu người dùng để xây dựng các nhóm từ rộng tới hẹp; phân biệt danh mục với bộ lọc và tag; giữ URL, menu, breadcrumb và liên kết nội bộ nhất quán. Mỗi trang danh mục cần có vai trò hữu ích và nhu cầu riêng. Sau khi triển khai, kiểm tra đường đi của người dùng, khả năng crawl, indexability và hiệu suất theo nhóm trang để tiếp tục điều chỉnh cấu trúc.
