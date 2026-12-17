# Kiểm soát liên kết từ template, footer và thành phần dùng chung

Liên kết nội bộ không chỉ xuất hiện trong phần thân bài. Trên nhiều website, phần lớn liên kết được tạo tự động từ template và các thành phần dùng chung như header, menu, breadcrumb, sidebar, thẻ nội dung liên quan, khối sản phẩm và footer. Một thay đổi nhỏ trong component có thể ảnh hưởng đến hàng trăm hoặc hàng nghìn URL cùng lúc. Vì vậy, quản trị liên kết từ template cần được xem như một phần của kiến trúc website, trải nghiệm điều hướng và kiểm soát SEO kỹ thuật.

Các liên kết dùng chung giúp người dùng chuyển giữa những khu vực quan trọng, giúp crawler khám phá URL và cung cấp ngữ cảnh về cấu trúc website. Tuy nhiên, nếu component tự động chèn quá nhiều liên kết, dùng anchor text không tự nhiên, trỏ đến URL sai hoặc hiển thị không phù hợp với loại trang, toàn website có thể xuất hiện một mạng liên kết khó hiểu và khó bảo trì.

Mục tiêu của bài học là xây dựng quy tắc kiểm soát liên kết từ template, footer và component dùng chung: xác định vai trò của từng nhóm liên kết, chọn đích đến và anchor phù hợp, quản lý điều kiện hiển thị, kiểm tra HTML và hành vi điều hướng, rồi theo dõi tác động sau khi phát hành. Nguyên tắc xuyên suốt là mỗi liên kết cần có lý do rõ ràng đối với người dùng hoặc cấu trúc thông tin của website.

## 1. Phân biệt liên kết theo nguồn tạo ra

Liên kết nội bộ là liên kết từ một URL trên cùng website hoặc cùng hệ thống domain được quản trị, dẫn đến một URL khác thuộc website. Có thể phân nhóm theo nơi liên kết được tạo:

| Nhóm liên kết | Nguồn tạo | Ví dụ | Vai trò thường gặp |
|---|---|---|---|
| Liên kết trong nội dung | Người viết hoặc biên tập viên đặt trong thân bài | Liên kết đến bài giải thích thuật ngữ hoặc hướng dẫn liên quan | Bổ sung ngữ cảnh và giúp hoàn thành nhiệm vụ |
| Liên kết điều hướng toàn cục | Header, menu chính, menu phụ | Trang danh mục, giải pháp, giới thiệu, liên hệ | Giúp truy cập các khu vực chính |
| Breadcrumb | Template theo cấu trúc phân cấp | Trang chủ → danh mục → sản phẩm | Cho biết vị trí và đường quay lại |
| Sidebar hoặc menu theo ngữ cảnh | Template hoặc component theo nhóm trang | Danh mục con, bộ lọc, bài cùng chủ đề | Hỗ trợ khám phá trong một khu vực |
| Liên kết liên quan | Component lấy dữ liệu theo chủ đề, sản phẩm hoặc quy tắc biên tập | Bài liên quan, sản phẩm tương tự | Gợi ý bước tiếp theo |
| Liên kết thương mại | Thẻ sản phẩm, khối dịch vụ, CTA | Xem chi tiết, so sánh, đặt lịch | Hỗ trợ đánh giá và chuyển đổi |
| Liên kết footer | Footer toàn cục hoặc footer theo khu vực | Chính sách, hỗ trợ, chi nhánh, danh mục chính | Cung cấp lối truy cập bổ sung và thông tin tin cậy |
| Liên kết tiện ích | Component dùng chung | Đăng nhập, giỏ hàng, ngôn ngữ, tìm kiếm | Hỗ trợ tác vụ vận hành |

Phân loại theo nguồn giúp tìm nơi cần sửa. Phân loại theo mục đích giúp đánh giá liên kết có nên tồn tại hay không. Hai cách phân loại này nên được lưu riêng trong tài liệu kiểm kê.

### Liên kết dùng chung có phạm vi ảnh hưởng rộng

Một liên kết trong bài viết thường chỉ ảnh hưởng đến một URL nguồn. Một liên kết trong header hoặc footer có thể xuất hiện trên phần lớn trang của một loại template hoặc toàn website. Nếu component bị lỗi, nhiều trang có thể cùng trỏ đến đích sai hoặc cùng sử dụng anchor không phù hợp.

Do đó, khi thay đổi một component dùng chung, cần xác định:

- Những loại trang nào sử dụng component.
- Component được hiển thị trên toàn site hay chỉ trong một khu vực.
- Link có xuất hiện trên desktop, mobile và các trạng thái khác nhau không.
- Đích đến có thay đổi theo ngôn ngữ, thị trường, loại sản phẩm hoặc trạng thái đăng nhập không.
- Có component khác đang tạo cùng liên kết hay không.
- Ai chịu trách nhiệm về nội dung, dữ liệu và quy tắc hiển thị của component.

## 2. Hiểu vai trò của template trong kiến trúc liên kết

Template định nghĩa cách một nhóm trang được trình bày và kết nối. Một website thương mại điện tử có thể có template danh mục, sản phẩm, bài viết, trang thương hiệu, trang hỗ trợ và trang địa phương. Mỗi template thường có tập liên kết mặc định khác nhau.

Ví dụ:

- Trang danh mục có thể liên kết đến danh mục cha, danh mục con, bộ lọc và sản phẩm nổi bật.
- Trang sản phẩm có thể liên kết đến danh mục, thương hiệu, phụ kiện tương thích, hướng dẫn sử dụng và chính sách bảo hành.
- Bài viết có thể liên kết đến chủ đề cha, bài liên quan, trang giải pháp và tài liệu chuyên sâu.
- Trang hỗ trợ có thể liên kết đến sản phẩm, model, chủ đề lỗi, hướng dẫn tiếp theo và kênh liên hệ.

Template tốt tạo ra cấu trúc lặp lại có chủ đích. Template kém có thể khiến mọi trang có cùng một danh sách liên kết bất kể ngữ cảnh.

### Tách cấu trúc toàn cục và cấu trúc theo ngữ cảnh

**Liên kết toàn cục** giúp người dùng truy cập các khu vực quan trọng của website, chẳng hạn menu chính, logo về trang chủ, đăng nhập, hỗ trợ và chính sách.

**Liên kết theo ngữ cảnh** thay đổi theo trang hiện tại, chẳng hạn breadcrumb, danh mục con, bài liên quan, sản phẩm tương thích hoặc tài liệu hướng dẫn cho đúng model.

Hai loại này bổ trợ cho nhau. Không nên biến footer thành danh sách mọi chủ đề, cũng không nên đặt toàn bộ điều hướng theo ngữ cảnh vào menu toàn cục.

### Không đồng nhất template với URL

Một template có thể tạo ra hàng nghìn URL. Ngược lại, một URL có thể sử dụng nhiều component khác nhau tùy thiết bị hoặc trạng thái. Kiểm tra một trang mẫu duy nhất chưa đủ để kết luận mọi trang cùng template đều có liên kết đúng.

Hãy lập danh sách loại trang, component và điều kiện dữ liệu của từng loại. Với trang có biến thể như sản phẩm còn hàng/hết hàng, bài đã lưu trữ hoặc trang địa phương không có dịch vụ, cần kiểm tra cả các trạng thái đó.

## 3. Kiểm kê component và liên kết dùng chung

Trước khi sửa, hãy biết những component nào đang tạo liên kết và chúng được dùng ở đâu. Inventory component giúp tránh thay đổi một chỗ nhưng bỏ sót một bản sao khác.

### Các khu vực nên kiểm tra

| Khu vực | Liên kết thường gặp | Câu hỏi kiểm tra |
|---|---|---|
| Logo và header | Logo về trang chủ, menu, tài khoản, giỏ hàng | Đích có đúng, nhãn có rõ và menu có hoạt động trên mobile không? |
| Menu chính | Danh mục, giải pháp, dịch vụ, nội dung chủ đạo | Cấu trúc có phản ánh ưu tiên và phân cấp thông tin không? |
| Mega menu | Danh mục con, nhóm sản phẩm, trang chủ đề | Có quá nhiều lựa chọn hoặc liên kết không liên quan không? |
| Breadcrumb | Trang cha, danh mục và trang hiện tại | Đường dẫn có khớp cấu trúc thực và đích có hợp lệ không? |
| Sidebar | Nhóm nội dung, danh mục, bài liên quan | Có đúng ngữ cảnh của loại trang và chủ đề không? |
| Related content | Bài liên quan, chủ đề kế tiếp | Có thực sự liên quan và tránh lặp chính URL hiện tại không? |
| Product card | Trang chi tiết sản phẩm, thương hiệu, danh mục | Link có trỏ đến đúng model và URL chuẩn không? |
| CTA component | Đăng ký, đặt lịch, yêu cầu báo giá, liên hệ | Hành động và đích đến có đúng lời hứa không? |
| Footer | Chính sách, hỗ trợ, liên hệ, danh mục chính | Có thông tin cần thiết và tránh danh sách từ khóa dài không? |
| Locale switcher | Phiên bản ngôn ngữ hoặc thị trường tương ứng | Có dẫn đến đúng trang tương đương không? |
| Pagination | Trang trước, trang sau, số trang | Liên kết có hoạt động và hỗ trợ khám phá nội dung không? |
| Mobile navigation | Menu thu gọn, accordion, thanh điều hướng | Link có truy cập được và không bị ẩn ngoài ý muốn không? |

### Mẫu inventory component

| Trường | Nội dung cần ghi |
|---|---|
| Component ID | Mã nhận diện trong design system hoặc CMS |
| Tên component | Header, footer, breadcrumb, related cards... |
| Template sử dụng | Product, category, article, support... |
| Vị trí hiển thị | Header, body, sidebar, footer, mobile menu |
| Phạm vi | Toàn site, theo thư mục, theo thị trường hoặc theo loại trang |
| Nguồn dữ liệu | CMS, catalog, taxonomy, cấu hình hoặc logic ứng dụng |
| Quy tắc chọn link | Cố định, theo cha-con, theo chủ đề, theo sản phẩm hoặc thủ công |
| Anchor pattern | Nhãn hiển thị và quy tắc tạo nhãn |
| Số link dự kiến | Số lượng trong điều kiện thông thường |
| Điều kiện ẩn/hiện | Loại trang, trạng thái, ngôn ngữ, tồn kho hoặc quyền truy cập |
| Owner | Người chịu trách nhiệm nội dung và kỹ thuật |
| Ngày kiểm tra | Thời điểm audit gần nhất |
| Vấn đề | Link sai, trùng, quá nhiều, thiếu hoặc khó sử dụng |

Không nhất thiết phải kiểm kê mọi component ngay từ đầu. Bắt đầu với component có phạm vi rộng, nhiều liên kết hoặc có ảnh hưởng đến trang quan trọng.

## 4. Đặt quy tắc cho header và menu điều hướng

Header thường là khu vực điều hướng có độ phủ rộng. Nó giúp người dùng hiểu website cung cấp gì và truy cập các khu vực chính. Menu nên phản ánh cấu trúc thông tin và ưu tiên thực tế của doanh nghiệp.

### Chọn các mục điều hướng chính

Ưu tiên các khu vực mà nhiều người dùng cần truy cập. Ví dụ:

- Danh mục sản phẩm hoặc nhóm dịch vụ chính.
- Giải pháp theo nhu cầu hoặc ngành.
- Tài nguyên và trung tâm hỗ trợ.
- Thông tin doanh nghiệp và liên hệ.
- Tài khoản hoặc tác vụ giao dịch nếu phù hợp.

Không đưa mọi trang vào menu chính. Menu quá dài làm người dùng khó chọn, nhất là trên thiết bị di động. Các trang cấp sâu nên được đặt trong menu con, trang hub hoặc liên kết theo ngữ cảnh.

### Quy tắc cho mega menu

Mega menu có thể hiển thị nhiều nhóm liên kết. Để kiểm soát:

1. Chia liên kết theo nhóm có tên rõ.
2. Giữ thứ tự theo mức độ quan trọng và hành trình người dùng.
3. Dùng anchor mô tả đúng đích đến.
4. Không lặp cùng một URL dưới nhiều nhãn nếu không có lý do.
5. Chỉ hiển thị nhóm liên quan đến khu vực hoặc loại sản phẩm hiện tại khi điều đó giúp người dùng.
6. Kiểm tra thao tác bàn phím, chạm và trạng thái mở/đóng.
7. Tránh tạo menu chỉ để đưa hàng trăm liên kết vào mọi trang.

Menu có thể dùng accordion hoặc nhóm mở rộng trên mobile. Các liên kết cần có thể truy cập bằng thao tác phù hợp, có trạng thái focus rõ và không phụ thuộc duy nhất vào hover.

### Logo và liên kết về trang chủ

Logo thường liên kết về trang chủ. Hãy dùng đích trang chủ đúng thị trường hoặc ngôn ngữ hiện tại nếu website có nhiều phiên bản. Văn bản thay thế hoặc tên truy cập cần giúp người dùng hiểu liên kết đưa họ về đâu.

Không dùng logo để dẫn đến một trang chiến dịch hoặc URL khác chỉ vì mục tiêu marketing tạm thời, trừ khi đây là quyết định thiết kế có chủ đích và không làm mất kỳ vọng điều hướng thông thường.

## 5. Kiểm soát breadcrumb và liên kết phân cấp

Breadcrumb thể hiện vị trí của trang trong cấu trúc website và giúp người dùng quay lại cấp cao hơn. Đây là liên kết theo ngữ cảnh, thường được tạo tự động từ taxonomy, danh mục hoặc quan hệ cha-con.

### Nguyên tắc thiết kế breadcrumb

- Thể hiện đường dẫn có ý nghĩa với người dùng.
- Dùng tên danh mục hoặc trang đích dễ hiểu.
- Các cấp liên kết phải tồn tại và có nội dung phù hợp.
- Không biến breadcrumb thành chuỗi từ khóa.
- Không nhất thiết tạo breadcrumb theo mọi bộ lọc hoặc tham số URL.
- Trang hiện tại thường được thể hiện là mục cuối; cách hiển thị và đánh dấu cần nhất quán.
- Kiểm tra cấu trúc hiển thị và dữ liệu có cấu trúc nếu website triển khai BreadcrumbList.

### Breadcrumb theo cấu trúc thực

Ví dụ:

Trang chủ → Thiết bị gia dụng → Máy lọc nước → Model A

Đường dẫn này giúp người dùng hiểu sản phẩm thuộc danh mục nào. Nếu trang sản phẩm có nhiều danh mục liên quan, cần chọn một đường dẫn chính ổn định thay vì thay đổi breadcrumb theo mỗi lần truy cập hoặc nguồn referral.

### Breadcrumb và phân cấp URL không bắt buộc giống nhau

Đường dẫn URL có thể được tổ chức theo kỹ thuật hoặc lịch sử hệ thống. Breadcrumb nên phản ánh quan hệ nội dung hữu ích. Hai cấu trúc có thể khác nhau, nhưng phải nhất quán và dễ hiểu.

Không tạo một cấp breadcrumb chỉ vì một đoạn URL tồn tại. Nếu cấp đó không có trang đích thực hoặc không giúp điều hướng, cần xem lại taxonomy hoặc cách trình bày.

## 6. Quản trị liên kết từ footer

Footer là khu vực dùng chung ở cuối trang. Nó thường chứa thông tin doanh nghiệp, chính sách, hỗ trợ, liên hệ, khu vực phục vụ và một số danh mục quan trọng. Footer hữu ích khi cung cấp lối truy cập bổ sung, đặc biệt với người dùng đã cuộn đến cuối trang.

### Nên đặt gì trong footer?

Tùy loại website, footer có thể chứa:

- Giới thiệu doanh nghiệp và thông tin liên hệ.
- Chính sách quyền riêng tư, điều khoản, đổi trả và bảo hành.
- Trung tâm hỗ trợ, câu hỏi thường gặp và hướng dẫn quan trọng.
- Danh mục hoặc giải pháp chính.
- Thông tin chi nhánh và khu vực phục vụ.
- Tài khoản, đăng nhập hoặc tác vụ khách hàng.
- Tài nguyên doanh nghiệp hoặc tài liệu cần truy cập thường xuyên.

Không phải footer nào cũng cần tất cả nhóm này. Chỉ giữ những liên kết thực sự có ích hoặc cần thiết về vận hành, pháp lý và hỗ trợ.

### Tránh footer trở thành danh sách từ khóa

Một số website thêm hàng chục hoặc hàng trăm liên kết chứa biến thể từ khóa ở cuối mọi trang. Cách làm này thường gây rối cho người dùng, tạo nội dung lặp và làm giảm tính rõ ràng của cấu trúc.

Hãy tránh:

- Danh sách dài các thành phố hoặc biến thể từ khóa không có trang địa phương thực chất.
- Liên kết lặp lại nhiều lần đến cùng một URL bằng các anchor khác nhau.
- Liên kết đến trang mỏng được tạo chỉ để nhận link.
- Văn bản liên kết ẩn hoặc khó đọc.
- Các nhóm liên kết không có tiêu đề hoặc không thể hiện quan hệ.
- Footer tự động kéo toàn bộ danh mục hoặc tag vào mọi trang.

Liên kết sitewide không tự động là xấu. Một liên kết footer đến chính sách bảo hành hoặc trung tâm hỗ trợ có thể hợp lý vì người dùng cần truy cập từ nhiều khu vực. Điều cần kiểm soát là mức độ liên quan, số lượng, cách trình bày và mục đích thực.

### Footer toàn cục và footer theo ngữ cảnh

Một website lớn có thể dùng footer toàn cục cho thông tin doanh nghiệp, chính sách và hỗ trợ, đồng thời có một khối điều hướng theo ngữ cảnh trong khu vực nội dung. Không nên tạo nhiều footer khác nhau mà không có quy tắc vì dễ phát sinh liên kết sai và khó duy trì.

Nếu cần footer riêng theo thị trường, phải kiểm soát nguồn dữ liệu và người duyệt. Địa chỉ, số điện thoại, giờ hoạt động và chính sách phải khớp với phiên bản website tương ứng.

## 7. Quản trị component liên quan và nội dung đề xuất

Các khối liên kết liên quan thường được tạo tự động từ chủ đề, danh mục, tag, sản phẩm hoặc dữ liệu hành vi. Chúng có thể giúp người dùng khám phá nội dung tiếp theo, nhưng chất lượng phụ thuộc vào quy tắc chọn.

### Related articles

Khối bài liên quan nên ưu tiên:

- Cùng chủ đề hoặc giải quyết câu hỏi tiếp nối.
- Bổ sung kiến thức còn thiếu trong hành trình.
- Là nội dung còn hiệu lực và có giá trị.
- Có tiêu đề mô tả rõ điều người dùng sẽ nhận được.
- Không bao gồm URL hiện tại.

Không chỉ dựa vào tag chung như “SEO”, “marketing” hoặc “sản phẩm” để chọn bài. Một bài có cùng tag chưa chắc liên quan đến nhiệm vụ của trang hiện tại.

### Related products và phụ kiện tương thích

Với trang sản phẩm, liên kết đến sản phẩm tương tự, phụ kiện hoặc linh kiện cần dựa trên dữ liệu đúng:

- Model và phiên bản tương thích.
- Danh mục và thuộc tính kỹ thuật.
- Trạng thái bán, tồn kho và thị trường.
- Quan hệ thay thế hoặc nâng cấp đã được xác nhận.
- Chính sách và điều kiện áp dụng.

Không hiển thị phụ kiện không tương thích chỉ vì chúng thuộc cùng danh mục. Với sản phẩm ngừng bán, có thể liên kết đến model thay thế hoặc trang hỗ trợ nếu quan hệ đó được xác minh.

### CTA và khối chuyển đổi

CTA nên dẫn đến hành động đúng với lời hứa:

- “Xem chi tiết” dẫn đến trang chi tiết tương ứng.
- “Tải hướng dẫn” dẫn đến đúng tài liệu và định dạng.
- “Đặt lịch” dẫn đến biểu mẫu đặt lịch đang hoạt động.
- “Yêu cầu báo giá” dẫn đến luồng yêu cầu báo giá.

Nếu component dùng chung một CTA cho mọi loại trang, kiểm tra xem hành động có phù hợp với bối cảnh hay không. Một CTA bán hàng trên bài hỗ trợ sau mua có thể làm gián đoạn tác vụ người dùng.

### Tag, tác giả và archive

Không tự động liên kết mọi tag, tác giả hoặc archive chỉ vì CMS hỗ trợ. Hãy xem trang đích có nội dung hữu ích, có thể khám phá và có mục đích rõ không. Nếu trang tag chỉ chứa một bài hoặc nội dung mỏng, cần cân nhắc cách tổ chức và indexability thay vì mặc định đưa nó vào mọi component.

## 8. Quy tắc chọn đích đến cho liên kết dùng chung

Một liên kết tốt phải dẫn đến đúng trang, có nội dung đáp ứng kỳ vọng và hoạt động ổn định. Trước khi component tạo link, cần xác định quy tắc chọn URL.

### Kiểm tra đích đến

- URL thuộc đúng domain, ngôn ngữ và thị trường.
- Trang trả về trạng thái phù hợp, thường là 200 với trang cần truy cập.
- Trang không bị noindex ngoài chủ đích.
- Canonical trỏ đến URL hợp lệ và đúng phiên bản.
- Không tạo chuỗi redirect không cần thiết.
- Không dẫn đến 404/410 hoặc trang lỗi.
- Nội dung đích phù hợp với anchor và ngữ cảnh nguồn.
- Trang đích có thể truy cập bằng quyền phù hợp với người dùng dự kiến.

Không phải mọi URL 3xx đều sai; một số redirect có chủ đích. Tuy nhiên, component nên được cập nhật để trỏ trực tiếp đến URL cuối khi có thể, tránh phát sinh chuỗi chuyển hướng ở mỗi lần tải trang.

### Đích đến động cần có quy tắc dự phòng

Component có thể lấy dữ liệu từ CMS hoặc catalog. Nếu trường URL trống, sản phẩm bị xóa hoặc trang đích không còn hợp lệ, hệ thống cần xử lý rõ:

- Ẩn liên kết nếu không có đích hợp lệ.
- Hiển thị nội dung tĩnh phù hợp nếu component vẫn cần thiết.
- Chuyển đến trang thay thế đã được xác nhận.
- Ghi log hoặc cảnh báo cho owner để sửa dữ liệu.

Không tạo anchor rỗng, href thiếu, hoặc link dẫn về trang chủ như một giá trị mặc định cho mọi trường hợp.

### Ngôn ngữ và thị trường

Với website đa ngôn ngữ, component cần liên kết đến phiên bản tương ứng nếu tồn tại. Nếu không có bản dịch, cần có quy tắc rõ ràng: giữ người dùng ở trang hiện tại, đưa đến trang ngôn ngữ trung tâm hoặc thông báo không có bản tương đương. Không tự chuyển đến một trang khác chủ đề chỉ vì cùng có slug.

Liên kết chuyển ngôn ngữ không thay thế việc cấu hình hreflang. Hai cơ chế có vai trò khác nhau: liên kết giúp người dùng điều hướng; hreflang cung cấp tín hiệu về phiên bản ngôn ngữ/khu vực cho công cụ tìm kiếm.

## 9. Viết anchor text cho liên kết từ template

Anchor text là phần văn bản có thể nhấp của liên kết. Nó giúp người dùng hiểu đích đến và cung cấp ngữ cảnh cho công cụ tìm kiếm. Anchor nên ngắn, rõ và mô tả chính xác trang đích.

### Nguyên tắc viết anchor

- Dùng tên danh mục, sản phẩm hoặc chủ đề đúng với trang đích.
- Ưu tiên ngôn ngữ tự nhiên thay vì chuỗi từ khóa.
- Tránh nhãn chung chung như “xem thêm” khi có thể mô tả đích cụ thể.
- Không dùng anchor hứa một nội dung mà trang đích không có.
- Không lặp nhiều anchor gần nhau cùng trỏ đến một URL nếu không cần.
- Giữ nhãn dễ hiểu khi đọc độc lập hoặc bằng trình đọc màn hình.

Ví dụ:

| Anchor yếu hoặc gây nhầm | Anchor rõ hơn |
|---|---|
| Xem thêm | Hướng dẫn bảo trì máy lọc nước |
| Click here | Chính sách bảo hành |
| Sản phẩm tốt nhất | Máy lọc nước cho căn hộ |
| Tìm hiểu | Cách tính tồn kho an toàn |
| Xem chi tiết | Thông số Model A |

### Anchor động từ dữ liệu

Component có thể lấy tên sản phẩm hoặc danh mục làm anchor. Cần kiểm tra:

- Tên có quá dài hoặc chứa mã nội bộ không?
- Có tên trùng khiến người dùng khó phân biệt không?
- Tên có đúng phiên bản và thị trường không?
- Anchor có mô tả đúng đích hay chỉ là nhãn quảng cáo?
- Dữ liệu rỗng hoặc lỗi có tạo anchor vô nghĩa không?

Không tự động thêm từ khóa thương mại vào mọi anchor. Nếu tên sản phẩm chính thức không chứa từ khóa đó, không nên chèn vào một cách máy móc.

### Tránh anchor lặp trên diện rộng

Header, breadcrumb và footer có thể lặp cùng anchor vì chúng thực hiện vai trò điều hướng ổn định. Việc lặp lại này không tự động là vi phạm. Tuy nhiên, nếu hàng loạt component đều lặp một anchor giàu từ khóa đến cùng URL mà không phục vụ thêm nhu cầu người dùng, hãy xem lại thiết kế và số lượng liên kết.

Không có một tỷ lệ anchor text chính xác áp dụng cho mọi website. Đánh giá theo ngữ cảnh, tính tự nhiên, cấu trúc và trải nghiệm thực tế.

## 10. Kiểm soát số lượng, vị trí và mức độ ưu tiên liên kết

Không có một con số tối đa phổ quát cho số liên kết nội bộ trên mỗi trang. Số lượng hợp lý phụ thuộc độ phức tạp của nội dung, mục đích trang, cấu trúc điều hướng và khả năng người dùng sử dụng.

### Dấu hiệu component có quá nhiều liên kết

- Menu có quá nhiều lựa chọn ngang cấp.
- Footer dài đến mức thông tin quan trọng khó tìm.
- Sidebar lặp lại toàn bộ danh mục không liên quan.
- Khối bài liên quan hiển thị số lượng lớn nhưng ít liên quan.
- Trang sản phẩm có nhiều khối cross-sell cạnh tranh với hành động chính.
- Liên kết lặp nhiều lần trong cùng viewport mà không tạo giá trị mới.
- Người dùng phải cuộn qua nhiều khối link để đến nội dung chính.

### Ưu tiên theo nhiệm vụ

Với mỗi component, hãy hỏi:

1. Người dùng cần thực hiện tác vụ nào ở khu vực này?
2. Liên kết nào giúp họ hoàn thành tác vụ hoặc khám phá bước tiếp theo?
3. Có thể nhóm liên kết theo chủ đề hoặc phân cấp không?
4. Có liên kết nào đã xuất hiện ở vị trí dễ tiếp cận hơn không?
5. Có thể loại bỏ liên kết ít dùng hoặc không liên quan không?

Không nên xóa liên kết chỉ vì nó lặp giữa các trang. Một liên kết chính sách trong footer có thể cần thiết trên toàn website. Ngược lại, không nên giữ liên kết chỉ vì nó đã tồn tại lâu nếu không còn mục đích.

### Tránh nhầm số lượng link với giá trị link

Thêm nhiều liên kết không tự động làm trang tốt hơn. Giá trị nằm ở mức liên quan, khả năng khám phá, ngữ cảnh, chất lượng đích đến và việc người dùng có cần liên kết đó hay không.

Khi đánh giá SEO, cũng không nên giả định rằng mỗi liên kết lặp trên mọi URL mang một lượng giá trị độc lập giống nhau. Cần xem cấu trúc tổng thể, độ nổi bật, nội dung nguồn và mục đích của component.

## 11. Đảm bảo liên kết có thể được khám phá và truy cập

Một liên kết điều hướng nên được triển khai bằng phần tử anchor có đích URL thực. Các điều khiển chỉ phản ứng với sự kiện click mà không có href có thể gây khó khăn cho crawler, bàn phím và công nghệ hỗ trợ.

Ví dụ về liên kết HTML:

    <a href="/ho-tro/bao-hanh">Chính sách bảo hành</a>

Nếu một thành phần mở menu, tab hoặc accordion, hãy dùng đúng phần tử điều khiển cho hành động đó; khi người dùng cần chuyển trang, cung cấp liên kết thực sự. Không biến mọi thẻ hoặc nút thành một vùng click không có ngữ nghĩa.

### Kiểm tra render và DOM

Với component được tạo bằng JavaScript:

- Kiểm tra HTML ban đầu và DOM sau khi render.
- Xác nhận liên kết có href thực và đúng URL.
- Kiểm tra crawler có thể khám phá liên kết trong điều kiện phù hợp.
- Đảm bảo nội dung và link quan trọng không chỉ xuất hiện sau một tương tác không thể thực hiện.
- Kiểm tra lỗi JavaScript có làm mất component hoặc link không.
- Kiểm tra phiên bản mobile và các trạng thái menu đóng/mở.

Google có thể xử lý một số nội dung JavaScript, nhưng không nên phụ thuộc vào các hành vi click tùy biến phức tạp để tạo ra điều hướng cốt lõi. Liên kết HTML rõ ràng thường dễ kiểm tra, dễ truy cập và bền vững hơn.

### Khả năng truy cập

- Dùng anchor có tên dễ hiểu.
- Bảo đảm có trạng thái focus nhìn thấy được.
- Không phụ thuộc duy nhất vào hover.
- Menu có thể thao tác bằng bàn phím.
- Trạng thái mở/đóng được thông báo phù hợp.
- Liên kết hình ảnh có văn bản thay thế mô tả chức năng hoặc đích đến.
- Không dùng màu sắc đơn thuần để biểu thị một link.

Trải nghiệm truy cập tốt giúp nhiều nhóm người dùng điều hướng và cũng làm cấu trúc HTML rõ ràng hơn.

## 12. Kiểm soát liên kết theo loại trang và trạng thái dữ liệu

Component dùng chung cần hiểu loại trang và trạng thái dữ liệu để tránh tạo liên kết không phù hợp.

### Trang sản phẩm

Quy tắc gợi ý:

- Breadcrumb theo danh mục chính đã xác định.
- Liên kết đến thương hiệu nếu trang thương hiệu có nội dung hữu ích.
- Phụ kiện chỉ hiển thị khi tương thích đã được xác minh.
- Hướng dẫn sử dụng và bảo hành phải đúng model.
- Sản phẩm thay thế cần nêu quan hệ thay thế rõ ràng.
- Nếu sản phẩm ngừng bán, cung cấp lựa chọn tiếp theo hoặc thông tin hỗ trợ phù hợp.

### Trang danh mục

- Liên kết đến danh mục cha và danh mục con thực sự tồn tại.
- Không tự động tạo liên kết cho mọi giá trị lọc nếu chúng tạo URL mỏng hoặc trùng.
- Bộ lọc cần có quy tắc URL, canonical và indexability phù hợp với chiến lược crawl.
- Sản phẩm hiển thị cần có URL chuẩn và trạng thái hợp lệ.
- Các danh mục nổi bật nên dựa trên cấu trúc và nhu cầu, không chỉ dựa vào số lượng từ khóa.

### Bài viết

- Breadcrumb theo chủ đề hoặc chuyên mục chính.
- Bài liên quan dựa trên chủ đề và nhu cầu tiếp nối.
- Liên kết đến nguồn, hướng dẫn sâu hơn hoặc giải pháp phù hợp.
- Tránh component tự động chèn cùng một danh sách bài trên mọi bài viết.
- Không tạo link đến trang tác giả/tag chỉ vì metadata tồn tại nếu trang đích không có giá trị.

### Trang hỗ trợ

- Liên kết đến đúng sản phẩm, model, phiên bản và nhóm lỗi.
- Hiển thị hướng dẫn kế tiếp theo trình tự xử lý.
- CTA liên hệ hỗ trợ xuất hiện khi người dùng cần trợ giúp hoặc bước tự xử lý không còn phù hợp.
- Không dẫn đến sản phẩm không liên quan chỉ để bán thêm.

### Trang địa phương

- Link đến khu vực hoặc chi nhánh có hoạt động thực tế.
- Địa chỉ và thông tin liên hệ phải nhất quán.
- Không tạo hàng loạt trang địa phương chỉ thay tên thành phố nhưng thiếu nội dung và dịch vụ riêng.
- Liên kết vùng cần phản ánh phạm vi phục vụ thực tế.

## 13. Quản trị liên kết đến trang noindex, redirect và URL không chuẩn

Không phải mọi URL có thể truy cập đều nên được dùng làm đích điều hướng chính. Component cần tránh dẫn người dùng và crawler qua các URL kỹ thuật không cần thiết.

### Các trạng thái cần kiểm tra

| Trạng thái đích | Cách xử lý gợi ý |
|---|---|
| 200, nội dung phù hợp và indexable | Có thể dùng làm đích điều hướng thông thường |
| 3xx có đích thay thế phù hợp | Cập nhật component để trỏ trực tiếp đến URL cuối khi có thể |
| 404/410 | Gỡ link hoặc chọn trang thay thế thực sự tương đương |
| noindex ngoài chủ đích | Xác minh cấu hình và vai trò trang trước khi tiếp tục liên kết |
| canonical sang URL khác | Cân nhắc trỏ link trực tiếp đến URL canonical nếu đó là trang đích mong muốn |
| robots.txt chặn crawl | Xác minh vì sao URL bị chặn và liệu liên kết có cần thiết |
| URL có tham số không cần thiết | Chuẩn hóa theo quy tắc URL và canonical đã thống nhất |
| Trang yêu cầu đăng nhập | Chỉ hiển thị cho đối tượng phù hợp và có thông báo quyền truy cập rõ |

### Phân biệt mục tiêu crawl và mục tiêu hiển thị

Một trang có thể cần thiết cho người dùng nhưng không cần xuất hiện trên kết quả tìm kiếm. Ví dụ trang tài khoản, bước checkout hoặc tài liệu dành riêng cho khách hàng. Không nên tự động xóa mọi liên kết đến trang noindex; trước tiên cần xác định liên kết có phục vụ tác vụ hay không.

Ngược lại, nếu một trang cần được khám phá và lập chỉ mục, nhưng component trỏ đến URL redirect hoặc URL bị chặn, cần sửa đường dẫn và kiểm tra tín hiệu kỹ thuật.

Không dùng nofollow trên toàn bộ liên kết nội bộ như một cách tùy tiện để điều khiển phân phối tín hiệu. Chỉ thị nofollow có ý nghĩa riêng và không thay thế kiến trúc liên kết, robots hoặc canonical. Quyết định cần dựa trên mục tiêu và hướng dẫn hiện hành.

## 14. Kiểm soát liên kết đa ngôn ngữ và đa thị trường

Website đa ngôn ngữ thường có menu, footer, breadcrumb và component dùng chung cho nhiều thị trường. Nếu cấu hình không đúng, người dùng có thể bị đưa sang trang khác ngôn ngữ, sai giá hoặc sai điều kiện dịch vụ.

### Quy tắc cho bộ chuyển ngôn ngữ

- Nếu có trang tương đương, liên kết đến đúng phiên bản của trang đó.
- Nếu không có trang tương đương, thông báo rõ hoặc đưa người dùng đến một điểm lựa chọn ngôn ngữ hợp lý.
- Không mặc định ghép slug giống nhau giữa hai ngôn ngữ.
- Không tự chuyển hướng người dùng chỉ dựa vào IP nếu không có cách chọn lại dễ dàng.
- Giữ đúng ngữ cảnh sản phẩm, thị trường, giá và chính sách.
- Kiểm tra cả desktop, mobile và trang lỗi.

### Link điều hướng và hreflang

Liên kết chuyển ngôn ngữ là điều hướng cho người dùng. Hreflang là tín hiệu giúp công cụ tìm kiếm hiểu các phiên bản ngôn ngữ hoặc khu vực tương đương. Một cơ chế không thay thế cơ chế còn lại.

Nếu component tạo liên kết ngôn ngữ sai, hãy kiểm tra dữ liệu mapping giữa các URL. Nếu hreflang sai, cần xử lý ở cấu hình kỹ thuật tương ứng. Không sửa href rồi mặc định hreflang đã đúng.

## 15. Tránh các mẫu liên kết gây hại cho trải nghiệm và cấu trúc

Một số mẫu thiết kế có thể làm liên kết dùng chung mất mục đích:

| Mẫu vấn đề | Hệ quả | Hướng xử lý |
|---|---|---|
| Footer có danh sách từ khóa dài | Khó đọc và tạo liên kết lặp không cần thiết | Giữ nhóm chính sách, hỗ trợ và danh mục quan trọng |
| Menu có quá nhiều mục ngang cấp | Người dùng khó chọn và menu mobile phức tạp | Gom nhóm theo nhu cầu và phân cấp |
| Related links chỉ dựa vào tag chung | Gợi ý không liên quan | Chọn theo chủ đề, intent và bước tiếp theo |
| Link đến URL redirect | Tăng bước chuyển hướng và khó theo dõi | Cập nhật URL cuối trong nguồn dữ liệu |
| Link đến trang 404 | Tạo ngõ cụt | Gỡ hoặc thay bằng trang tương đương |
| Anchor tự động nhồi từ khóa | Câu chữ thiếu tự nhiên | Dùng tên và mô tả đích thực tế |
| Link trùng trong nhiều component cạnh nhau | Giao diện rối và lặp thông tin | Xem lại vai trò từng component |
| Link chỉ hoạt động bằng JavaScript click | Khó truy cập và kiểm tra | Dùng anchor có href cho điều hướng |
| Link mobile bị ẩn hoặc không bấm được | Người dùng không hoàn thành tác vụ | Kiểm thử touch, focus và trạng thái menu |
| Component dùng dữ liệu cũ | Đưa đến model, chính sách hoặc trang không còn đúng | Đồng bộ nguồn dữ liệu và đặt owner |
| Tự động tạo hàng loạt trang địa phương | Nội dung mỏng và không phản ánh dịch vụ thực | Chỉ tạo trang khi có thông tin và năng lực địa phương |
| Mọi trang đều liên kết đến cùng nhóm bài | Cấu trúc thiếu ngữ cảnh | Chọn liên kết theo loại trang và chủ đề |

## 16. Quy trình quản trị và thay đổi component

Thay đổi liên kết dùng chung có thể tác động diện rộng, vì vậy nên có quy trình rõ ràng trước khi triển khai.

### Bước 1: Xác định vấn đề và mục tiêu

Mô tả vấn đề cụ thể: menu quá dài, footer thiếu chính sách, breadcrumb sai cấp, related content không liên quan hoặc component đang trỏ đến URL redirect. Xác định tác động mong muốn đối với người dùng và cấu trúc website.

### Bước 2: Kiểm kê phạm vi ảnh hưởng

Lập danh sách component, template, URL và thị trường bị ảnh hưởng. Xác định component dùng chung ở cấp toàn site hay chỉ một thư mục. Kiểm tra dữ liệu nguồn và các bản triển khai khác nhau.

### Bước 3: Xây dựng quy tắc liên kết

Định nghĩa:

- Điều kiện component được hiển thị.
- Cách chọn URL đích.
- Anchor text và nhãn truy cập.
- Số lượng liên kết và thứ tự.
- Hành vi khi thiếu dữ liệu hoặc đích không hợp lệ.
- Quy tắc theo ngôn ngữ, thiết bị và trạng thái trang.
- Owner nội dung và owner kỹ thuật.

### Bước 4: Kiểm thử trên tập URL đại diện

Chọn trang từ mỗi loại template, ngôn ngữ và trạng thái dữ liệu. Kiểm tra desktop, mobile, HTML, DOM sau render, URL đích và khả năng thao tác.

### Bước 5: Triển khai có kiểm soát

Nếu thay đổi có phạm vi lớn, cân nhắc triển khai theo nhóm template hoặc thị trường. Lưu phiên bản, danh sách URL và thời điểm phát hành để có thể so sánh.

### Bước 6: Crawl và kiểm tra sau phát hành

Kiểm tra số link, anchor, mã phản hồi, redirect, canonical, trạng thái indexability, liên kết mồ côi và các lỗi phát sinh. So sánh với mẫu trước thay đổi.

### Bước 7: Theo dõi và điều chỉnh

Theo dõi phản hồi người dùng, hành vi điều hướng, crawl, impressions và các chỉ số phù hợp. Nếu phát hiện lỗi diện rộng, sửa component hoặc rollback theo quy trình release của website.

## 17. Đo lường chất lượng liên kết từ template

Không có một chỉ số duy nhất phản ánh chất lượng của hệ thống liên kết dùng chung. Cần kết hợp kiểm tra kỹ thuật, dữ liệu crawl và hành vi người dùng.

### Chỉ số kỹ thuật

- Số URL nhận liên kết từ component.
- Số lượng liên kết nội bộ theo template.
- Tỷ lệ link trỏ đến URL 200, redirect, 404 hoặc URL không chuẩn.
- Số URL mồ côi hoặc có độ sâu click lớn.
- Số link bị trùng hoặc anchor rỗng.
- Tỷ lệ component render đầy đủ trên các mẫu trang.
- Số trang có canonical hoặc indexability không phù hợp với mục tiêu.

### Chỉ số khám phá và tìm kiếm

- URL mới được phát hiện qua liên kết nội bộ.
- Tình trạng crawl và lập chỉ mục của nhóm trang mục tiêu.
- Impressions, clicks và truy vấn của các trang được liên kết.
- Thay đổi hiệu suất sau khi sửa cấu trúc điều hướng.

Không kết luận một component làm tăng crawl hoặc thứ hạng chỉ từ tương quan thời gian. Cần kiểm tra thay đổi khác và so sánh theo nhóm trang.

### Chỉ số hành vi

- Clicks trên menu hoặc nhóm điều hướng nếu có tracking phù hợp.
- Lượt chuyển từ bài viết đến trang giải pháp/sản phẩm.
- Lượt dùng breadcrumb hoặc bộ lọc.
- Lượt truy cập tài liệu hỗ trợ từ trang sản phẩm.
- Tỷ lệ hoàn thành tác vụ sau khi đi qua component.
- Phản hồi về việc tìm thông tin hoặc điều hướng.

Không cần theo dõi click cho mọi liên kết nếu dữ liệu đó không giúp ra quyết định. Hãy chọn sự kiện có ý nghĩa, đặt tên nhất quán và bảo đảm không thu thập dữ liệu vượt nhu cầu.

### Kiểm tra link depth

Độ sâu liên kết là số lần nhấp cần thiết để đi từ một trang xuất phát, thường là trang chủ hoặc trang hub, đến một URL. Các trang quan trọng bị chôn sâu có thể khó được người dùng và crawler khám phá hơn.

Hãy xác định trang nào cần được truy cập thường xuyên và đặt liên kết ở cấp phù hợp. Không có một giới hạn click-depth cố định cho mọi website; cấu trúc, quy mô và khả năng khám phá thực tế quan trọng hơn một con số máy móc.

## 18. Ví dụ thực hành: kiểm soát component trên website thương mại điện tử

Ví dụ dưới đây là tình huống giả định. Một website bán thiết bị gia dụng có bốn template chính: danh mục, sản phẩm, bài viết và hỗ trợ.

### Hiện trạng

- Header có menu liệt kê nhiều danh mục, trong đó có một số danh mục đã ngừng kinh doanh.
- Breadcrumb sản phẩm lấy đường dẫn từ danh mục đầu tiên trong dữ liệu, nhưng thứ tự danh mục thay đổi theo nguồn truy cập.
- Footer chứa nhiều liên kết thành phố được tạo tự động dù doanh nghiệp chỉ phục vụ một số khu vực.
- Related products lấy sản phẩm cùng tag, dẫn đến một số phụ kiện không tương thích.
- Bài viết nào cũng hiển thị cùng một nhóm bài liên quan chung.

### Đánh giá

| Component | Vấn đề | Rủi ro |
|---|---|---|
| Header | Danh mục hết hiệu lực vẫn xuất hiện | Người dùng đi vào trang không còn sản phẩm |
| Breadcrumb | Đường dẫn không ổn định | Người dùng khó hiểu cấu trúc và quay lại |
| Footer | Link địa phương không phản ánh khu vực phục vụ | Thông tin gây hiểu nhầm và trang đích thiếu giá trị |
| Related products | Dựa vào tag thay vì tương thích | Đề xuất sai sản phẩm/phụ kiện |
| Related articles | Danh sách chung cho mọi bài | Liên kết không giúp hoàn thành nhu cầu tiếp theo |

### Quy tắc mới

1. Header chỉ hiển thị danh mục đang hoạt động và có trang đích hợp lệ.
2. Breadcrumb dùng danh mục chính được xác định trong catalog, không thay đổi theo referral.
3. Footer chỉ liên kết đến khu vực có dịch vụ thực tế và thông tin đã xác minh.
4. Related products dùng quan hệ tương thích hoặc thay thế được quản trị trong dữ liệu sản phẩm.
5. Related articles chọn theo topic và câu hỏi tiếp nối; loại URL hiện tại khỏi danh sách.
6. Nếu dữ liệu thiếu, component ẩn liên kết không hợp lệ và ghi nhận lỗi cho owner.

### Kiểm tra sau triển khai

- Crawl mẫu URL ở cả bốn template.
- Xác nhận không còn link đến danh mục ngừng hoạt động.
- Kiểm tra breadcrumb ổn định và đúng danh mục.
- Xác minh các trang địa phương có dịch vụ thực.
- Kiểm tra model/phụ kiện tương thích.
- Thử menu và component trên mobile.
- So sánh link depth, link errors và hành vi điều hướng trước/sau.

Ví dụ cho thấy vấn đề không nằm ở việc có nhiều hay ít link một cách tuyệt đối. Vấn đề nằm ở quy tắc tạo link, dữ liệu nguồn và mức phù hợp với nhiệm vụ người dùng.

## 19. Mẫu quy chuẩn cho component liên kết

Có thể dùng mẫu sau để thống nhất yêu cầu trước khi phát triển hoặc sửa component:

| Trường | Quy tắc cần xác định |
|---|---|
| Component | Tên và mã component |
| Mục đích | Nhu cầu người dùng mà component hỗ trợ |
| Template | Những loại trang sử dụng |
| Phạm vi | Toàn site, khu vực, thị trường hoặc thiết bị |
| Nguồn dữ liệu | CMS, taxonomy, catalog hoặc cấu hình |
| Điều kiện hiển thị | Khi nào hiển thị/ẩn |
| URL đích | Cách chọn URL chuẩn và xử lý thiếu dữ liệu |
| Anchor | Quy tắc nhãn, độ rõ và cách xử lý tên dài |
| Số lượng | Số link dự kiến và cách giới hạn |
| Thứ tự | Quy tắc sắp xếp theo ưu tiên |
| Ngôn ngữ | Cách chọn trang tương đương theo locale |
| Accessibility | Keyboard, focus, label và ngữ nghĩa HTML |
| SEO kỹ thuật | Crawlable link, canonical, redirect và indexability |
| Owner | Người chịu trách nhiệm nội dung/dữ liệu/kỹ thuật |
| QA | URL mẫu, trạng thái cần kiểm tra và tiêu chí đạt |
| Monitoring | Chỉ số, cảnh báo và lịch rà soát |

## 20. Checklist kiểm soát liên kết từ template và footer

### Kiểm kê và mục đích

- [ ] Đã liệt kê header, menu, breadcrumb, sidebar, related content, CTA và footer.
- [ ] Đã xác định template và URL chịu ảnh hưởng của từng component.
- [ ] Mỗi nhóm liên kết có mục đích rõ ràng với người dùng hoặc cấu trúc website.
- [ ] Đã xác định owner nội dung, dữ liệu và kỹ thuật.

### Đích đến và anchor

- [ ] Link trỏ đến URL đúng, có nội dung phù hợp và đúng thị trường/ngôn ngữ.
- [ ] Không có link đến 404, URL redirect không cần thiết hoặc URL sai canonical ngoài chủ đích.
- [ ] Anchor mô tả đúng đích, tự nhiên và dễ hiểu.
- [ ] Không có anchor rỗng, nhãn chung chung khó hiểu hoặc chuỗi từ khóa nhồi nhét.
- [ ] Component xử lý rõ khi dữ liệu nguồn thiếu hoặc trang đích không hợp lệ.

### Cấu trúc và trải nghiệm

- [ ] Menu có phân cấp rõ và không quá tải.
- [ ] Breadcrumb phản ánh cấu trúc có ý nghĩa và ổn định.
- [ ] Footer chứa thông tin hữu ích, không biến thành danh sách từ khóa.
- [ ] Related links phù hợp chủ đề và nhiệm vụ tiếp theo.
- [ ] Link mobile có thể thao tác và không bị che/ẩn ngoài ý muốn.
- [ ] Menu hỗ trợ bàn phím, focus và nhãn truy cập rõ.

### SEO kỹ thuật và phát hành

- [ ] Liên kết điều hướng dùng anchor có href thực.
- [ ] Component JavaScript được kiểm tra trong DOM sau render.
- [ ] Canonical, redirect, indexability và sitemap được xem xét khi liên quan.
- [ ] Link đa ngôn ngữ trỏ đến đúng trang tương đương; hreflang được kiểm tra riêng.
- [ ] Đã crawl mẫu trước/sau thay đổi.
- [ ] Đã kiểm tra các trạng thái dữ liệu và loại template quan trọng.
- [ ] Có lịch theo dõi, người phụ trách và phương án xử lý khi phát hiện lỗi diện rộng.

## Kết luận

Template, footer và component dùng chung tạo ra một phần lớn cấu trúc liên kết nội bộ của website. Chúng giúp người dùng khám phá các khu vực chính, hiểu vị trí của trang và tiếp tục hành trình. Vì được tái sử dụng trên nhiều URL, một quy tắc hoặc lỗi trong component có thể ảnh hưởng diện rộng.

Hãy kiểm kê component theo phạm vi, phân biệt liên kết toàn cục với liên kết theo ngữ cảnh, xác định đích đến và anchor bằng quy tắc rõ ràng, rồi kiểm tra khả năng truy cập, crawl và hành vi thực tế. Footer không cần chứa mọi URL; menu không cần liệt kê mọi danh mục; khối liên quan cần dựa trên nhu cầu thay vì chỉ dựa vào tag. Khi mỗi liên kết có mục đích, dữ liệu nguồn đáng tin và owner chịu trách nhiệm, hệ thống điều hướng sẽ dễ sử dụng, dễ bảo trì và hỗ trợ tốt hơn cho SEO dài hạn.
