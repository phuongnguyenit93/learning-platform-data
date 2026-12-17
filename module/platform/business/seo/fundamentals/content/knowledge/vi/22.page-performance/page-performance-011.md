# Thiết lập ngân sách hiệu năng và theo dõi hồi quy sau triển khai

Website có thể đạt tốc độ tốt sau một đợt tối ưu nhưng chậm dần khi đội ngũ bổ sung tính năng, thư viện, ảnh, quảng cáo và công cụ đo lường. Một bundle JavaScript tăng kích thước, ảnh hero tải muộn, tag bên thứ ba chiếm luồng chính hoặc thành phần giao diện làm bố cục dịch chuyển đều có thể khiến trải nghiệm xấu đi sau một lần phát hành.

Ngân sách hiệu năng (performance budget) giúp chuyển mục tiêu “website phải nhanh” thành những giới hạn có thể đo và kiểm tra. Ngân sách có thể áp dụng cho Core Web Vitals, kích thước tài nguyên, số request, thời gian phản hồi hoặc các chỉ số riêng của sản phẩm. Khi kết hợp với kiểm thử tự động, dữ liệu người dùng thực và quy trình theo dõi sau triển khai, ngân sách giúp phát hiện hồi quy trước khi ảnh hưởng lan rộng.

Bài học này tập trung vào cách xây dựng ngân sách theo từng loại trang, đặt ngưỡng cảnh báo và ngưỡng chặn phát hành, tích hợp Lighthouse vào CI, đo hiệu năng trong môi trường thật và xử lý hồi quy sau deploy. Mục tiêu là duy trì trải nghiệm ổn định theo thời gian, đồng thời bảo vệ khả năng tải nội dung, tương tác và các tín hiệu SEO quan trọng.

## 1. Ngân sách hiệu năng là gì?

Ngân sách hiệu năng là tập hợp các giới hạn được thống nhất cho những chỉ số ảnh hưởng đến hiệu năng và trải nghiệm người dùng. Các giới hạn này giúp đội sản phẩm, thiết kế và kỹ thuật đánh giá tác động của một tính năng trước khi đưa nó vào website.

Ví dụ về ngân sách:

- JavaScript ban đầu không vượt quá một kích thước truyền tải đã định.
- Tổng ảnh trong vùng nhìn đầu tiên không vượt một giới hạn.
- Số font family và số biến thể font được kiểm soát.
- Số request hoặc số nguồn bên thứ ba được giới hạn.
- LCP ở phân vị 75 phải nằm trong ngưỡng mục tiêu.
- Bundle chính không được tăng quá mức đã thống nhất so với bản phát hành trước.
- Không để INP hoặc CLS vượt ngưỡng khi đo bằng dữ liệu người dùng thực.

Ngân sách không chỉ là một con số trong tài liệu. Nó cần có:

1. **Chỉ số:** đo điều gì.
2. **Phạm vi:** URL, template, thiết bị hoặc nhóm người dùng nào.
3. **Ngưỡng:** giá trị cảnh báo và giá trị không được vượt.
4. **Nguồn đo:** build, lab test, RUM hoặc CrUX.
5. **Tần suất:** khi build, pull request, trước deploy hay sau deploy.
6. **Chủ sở hữu:** nhóm chịu trách nhiệm.
7. **Ngoại lệ:** lý do, người phê duyệt và ngày hết hạn nếu có.

Nếu chỉ ghi mục tiêu mà không đo tự động, ngân sách khó duy trì. Nếu chỉ đo mà không có người chịu trách nhiệm xử lý, cảnh báo sẽ dần bị bỏ qua.

## 2. Phân biệt ngân sách tài nguyên, thời gian và trải nghiệm

Một trang có ít tài nguyên chưa chắc tải nhanh. Ngược lại, trang có nhiều ảnh nhưng tải đúng thứ tự, phân phối qua CDN và không chặn nội dung chính vẫn có thể mang lại trải nghiệm tốt.

Vì vậy, nên kết hợp ba nhóm ngân sách:

| Nhóm | Ví dụ chỉ số | Câu hỏi trả lời |
|---|---|---|
| Tài nguyên (quantity) | KB JavaScript, CSS, ảnh, font; số request; số script bên thứ ba | Trang phải tải bao nhiêu dữ liệu và xử lý bao nhiêu tài nguyên? |
| Thời gian (timing) | TTFB, FCP, LCP, TBT trong lab | Người dùng nhìn thấy nội dung và nhận phản hồi sớm đến đâu? |
| Trải nghiệm thực tế (field) | LCP, INP, CLS ở p75; tỷ lệ phiên đạt ngưỡng | Người dùng thật có trải nghiệm ổn định trên thiết bị và mạng của họ không? |

Ngân sách tài nguyên hữu ích để ngăn bundle, ảnh hoặc font tăng dần. Ngân sách thời gian giúp kiểm tra tác động của tài nguyên đến đường dẫn hiển thị quan trọng. Dữ liệu field cho biết trải nghiệm thực tế sau khi website hoạt động với nhiều thiết bị, mạng và hành vi khác nhau.

Không nên dùng một chỉ số duy nhất như Lighthouse Performance score để đại diện cho tất cả. Điểm tổng hợp có thể dao động theo môi trường kiểm thử và không giải thích đầy đủ trải nghiệm của từng nhóm người dùng.

## 3. Các chỉ số Core Web Vitals cần theo dõi

Core Web Vitals hiện gồm ba chỉ số:

| Chỉ số | Đo lường | Mức tốt ở p75 |
|---|---|---:|
| Largest Contentful Paint (LCP) | Tốc độ hiển thị phần tử nội dung lớn nhất trong vùng nhìn thấy | ≤ 2,5 giây |
| Interaction to Next Paint (INP) | Khả năng phản hồi sau tương tác của người dùng | ≤ 200 ms |
| Cumulative Layout Shift (CLS) | Mức dịch chuyển bố cục không mong muốn trong vòng đời trang | ≤ 0,1 |

Một trang được đánh giá có Core Web Vitals tốt khi các chỉ số áp dụng đều đạt ngưỡng tốt ở phân vị 75. Hãy xem đây là mục tiêu trải nghiệm, không phải bảo đảm xếp hạng tìm kiếm.

### LCP – tốc độ hiển thị nội dung chính

LCP ghi nhận thời điểm phần tử nội dung lớn nhất trong vùng nhìn thấy được hiển thị. Phần tử đó thường là ảnh hero, ảnh sản phẩm, khối tiêu đề hoặc đoạn văn lớn.

LCP có thể xấu đi khi:

- Máy chủ phản hồi HTML chậm.
- Ảnh LCP phát hiện muộn do được tạo bằng JavaScript.
- Ảnh có dung lượng lớn hoặc không dùng kích thước phù hợp.
- Tài nguyên LCP có mức ưu tiên thấp.
- CSS hoặc JavaScript chặn quá trình render.
- Font làm nội dung chính xuất hiện muộn.
- CDN hoặc cache không phục vụ được tài nguyên gần người dùng.

Khi theo dõi hồi quy, cần lưu cả giá trị LCP và thông tin phần tử LCP. Nếu LCP tăng sau deploy, hãy xác định phần tử nào đang trở thành LCP và thời gian bị tiêu tốn ở giai đoạn máy chủ, phát hiện tài nguyên, tải tài nguyên hay render.

### INP – khả năng phản hồi sau tương tác

INP đánh giá độ trễ từ khi người dùng tương tác đến khi trình duyệt hiển thị phản hồi tiếp theo. Chỉ số này quan sát các tương tác click, tap và bàn phím trong vòng đời trang, sau đó phản ánh tương tác có độ trễ đáng kể.

INP có thể xấu đi khi:

- JavaScript chạy tác vụ dài trên main thread.
- Event handler thực hiện quá nhiều công việc đồng bộ.
- Component render lại quá rộng.
- Script bên thứ ba chiếm CPU.
- Tính toán layout/style quá tốn kém.
- Ứng dụng xử lý nhiều dữ liệu ngay sau thao tác.

Trong lab, Total Blocking Time (TBT) thường được dùng như chỉ báo chẩn đoán liên quan đến main-thread blocking. TBT không phải INP và không thay thế dữ liệu tương tác thực tế. Hãy dùng TBT để phát hiện nguy cơ trong kiểm thử tự động, rồi xác minh INP bằng RUM hoặc CrUX.

### CLS – độ ổn định bố cục

CLS đo tổng mức dịch chuyển bố cục không mong muốn trong vòng đời trang. Những nguyên nhân thường gặp:

- Ảnh hoặc video không khai báo kích thước.
- Quảng cáo hoặc widget chèn nội dung phía trên phần đang đọc.
- Font thay thế làm chữ đổi kích thước.
- Banner thông báo xuất hiện muộn và đẩy nội dung.
- Component được render sau khi tải API nhưng không dành sẵn không gian.

Khi theo dõi hồi quy, không chỉ kiểm tra CLS ngay sau page load. Các dịch chuyển có thể xảy ra sau khi người dùng cuộn, tương tác hoặc nội dung bên thứ ba tải xong.

## 4. Chọn thêm chỉ số chẩn đoán và chỉ số kinh doanh

Core Web Vitals cho biết kết quả trải nghiệm, nhưng không phải lúc nào cũng chỉ ra nguyên nhân. Nên theo dõi thêm các chỉ số phù hợp:

| Chỉ số | Ý nghĩa | Vai trò trong kiểm soát |
|---|---|---|
| TTFB | Thời gian từ lúc yêu cầu đến byte phản hồi đầu tiên | Phát hiện hồi quy máy chủ, cache hoặc CDN |
| FCP | Thời điểm nội dung đầu tiên xuất hiện | Theo dõi khả năng hiển thị ban đầu |
| TBT | Tổng thời gian main thread bị chặn trong lab | Chẩn đoán nguy cơ phản hồi chậm |
| JavaScript transfer size | Kích thước JS truyền qua mạng | Ngăn bundle tăng |
| CSS transfer size | Kích thước CSS truyền qua mạng | Kiểm soát tài nguyên chặn render |
| Image bytes | Tổng dung lượng ảnh theo trang hoặc viewport | Phát hiện ảnh quá lớn |
| Request count | Số request cần để tải trang | Theo dõi độ phức tạp mạng |
| Third-party cost | Số nguồn và chi phí tài nguyên bên ngoài | Kiểm soát quảng cáo, analytics, chat và embed |
| API latency | Độ trễ API phục vụ nội dung | Tìm nguyên nhân chậm dữ liệu |
| Conversion/checkout completion | Tỷ lệ hoàn thành hành động kinh doanh | Kiểm tra tác động thực tế của thay đổi |

Chỉ số kinh doanh không thay thế chỉ số hiệu năng. Tuy nhiên, kết hợp chúng giúp xác định cải thiện tốc độ có hỗ trợ mục tiêu sản phẩm hay không và tính năng nào đáng được ưu tiên.

## 5. Xác định phạm vi ngân sách theo loại trang

Không nên đặt cùng một ngân sách cho mọi URL. Bài viết, trang sản phẩm, trang danh mục và dashboard có nội dung, tương tác và tài nguyên khác nhau.

### Nhóm trang nên phân loại

- Trang chủ.
- Trang danh mục hoặc trang kết quả tìm kiếm.
- Trang sản phẩm/dịch vụ.
- Bài viết và tài liệu kiến thức.
- Trang địa phương.
- Trang chuyển đổi như đăng ký, đặt lịch hoặc thanh toán.
- Trang tài khoản hoặc ứng dụng sau đăng nhập.

### Chọn URL đại diện

Với mỗi template, chọn URL có dữ liệu thật và đại diện cho trường hợp nặng:

- Trang sản phẩm có ảnh lớn, biến thể và nhiều thông số.
- Danh mục có nhiều thẻ sản phẩm và bộ lọc.
- Bài viết có ảnh, video, bảng và embed.
- Trang chủ có nhiều thành phần quảng bá.
- Trang thanh toán có script cần thiết và tương tác quan trọng.

Không chỉ chọn trang đơn giản nhất. Nếu URL đại diện không có ảnh lớn, quảng cáo, nội dung dài hoặc component phức tạp, kiểm thử sẽ không phát hiện những hồi quy có thể xuất hiện trên các trang nặng hơn.

### Phân đoạn theo thiết bị và thị trường

Ít nhất cần xem xét:

- Mobile và desktop.
- Mạng chậm và mạng nhanh.
- Người dùng mới và người dùng quay lại.
- Thị trường hoặc khu vực có hạ tầng phân phối khác nhau.
- Trình duyệt phổ biến trong tập khách hàng.

Ngân sách ưu tiên mobile thường giúp tránh việc tối ưu chỉ cho máy tính cấu hình cao. Tuy nhiên, nếu khách hàng sử dụng nhiều thiết bị hoặc có quy trình làm việc đặc thù trên desktop, cần có mục tiêu riêng cho nhóm đó.

## 6. Thiết lập baseline trước khi đặt ngân sách

Baseline là dữ liệu hiệu năng ban đầu dùng làm mốc so sánh. Không nên đặt ngân sách tùy ý rồi buộc sản phẩm phải theo một con số không phù hợp với nội dung và kiến trúc.

### Thu thập dữ liệu hiện trạng

1. Chọn các template và URL đại diện.
2. Chạy Lighthouse nhiều lần trong cùng môi trường.
3. Ghi nhận median của các lần chạy để giảm ảnh hưởng của nhiễu.
4. Thu thập RUM theo thiết bị, trình duyệt, template và phiên bản phát hành.
5. Đối chiếu CrUX/PageSpeed Insights nếu có dữ liệu.
6. Ghi nhận kích thước bundle, ảnh, CSS, font và script bên thứ ba.
7. Ghi lại thời điểm, cấu hình thiết bị, mạng và phiên bản Chrome dùng trong lab.

### Tách baseline lab và field

| Nguồn | Đặc điểm | Dùng để |
|---|---|---|
| Lab (Lighthouse/WebPageTest) | Môi trường kiểm soát, có thể lặp lại | Kiểm tra hồi quy trong PR/build và chẩn đoán |
| RUM | Đo trên người dùng thực, có thể phân đoạn chi tiết | Phát hiện thay đổi sau deploy và xác định nhóm bị ảnh hưởng |
| CrUX | Dữ liệu thực tế của người dùng Chrome đủ điều kiện, tổng hợp công khai | Theo dõi Core Web Vitals trong Search Console/PageSpeed Insights |

Lab và field không đo cùng điều kiện. Lab thường dùng thiết bị/mạng mô phỏng, còn field phản ánh thiết bị, mạng, vị trí, cache và hành vi thật. Không so sánh trực tiếp một lần Lighthouse trên desktop với p75 mobile trong CrUX.

### CrUX và p75

CrUX dùng cửa sổ trượt 28 ngày và tổng hợp Core Web Vitals ở phân vị 75. Điều này giúp phản ánh trải nghiệm phần lớn lượt truy cập, nhưng khiến tác động của một deploy mới có thể chưa xuất hiện đầy đủ ngay trong báo cáo.

CrUX chỉ bao phủ người dùng Chrome đủ điều kiện và website đáp ứng tiêu chí dữ liệu. RUM có thể đo nhiều trình duyệt và cho phép phân đoạn sâu hơn. Khi so sánh RUM với CrUX, cần lọc cùng trình duyệt, thiết bị, phạm vi URL và phân vị.

## 7. Xây dựng ngân sách tài nguyên

Ngân sách tài nguyên giúp ngăn website tăng dung lượng hoặc số request theo thời gian.

### JavaScript

Theo dõi:

- Kích thước bundle ban đầu được tải.
- Kích thước JavaScript theo route hoặc template.
- Kích thước chunk tải sau tương tác.
- Số script bên thứ ba.
- Mức tăng so với bản phát hành trước.

Không chỉ đo tổng kích thước build trên đĩa. Hãy đo kích thước truyền qua mạng sau nén và xác định phần nào thực sự được tải ở lần truy cập đầu.

### CSS

Theo dõi CSS critical, CSS toàn trang và stylesheet theo route. CSS không dùng, selector phức tạp hoặc stylesheet lớn có thể làm tăng thời gian tải và tính toán style.

### Ảnh và video

Đặt giới hạn riêng cho:

- Ảnh hero hoặc ảnh LCP.
- Ảnh trong vùng nhìn đầu tiên.
- Ảnh sản phẩm.
- Thumbnail và ảnh dưới màn hình đầu tiên.
- Video poster và nội dung nhúng.

Dùng kích thước ảnh phù hợp với viewport, định dạng hiện đại và nén hợp lý. Không lazy-load ảnh LCP nếu điều đó làm ảnh được phát hiện muộn; các ảnh ngoài viewport có thể tải trễ theo chiến lược phù hợp.

### Font

Theo dõi số font family, số weight và tổng dung lượng font. Mỗi biến thể font có thể tạo thêm request và làm chậm hiển thị chữ. Ưu tiên chỉ tải weight cần thiết, dùng subset phù hợp ngôn ngữ và khai báo fallback.

### Tài nguyên bên thứ ba

Các nguồn như quảng cáo, analytics, chat, video embed, A/B testing và tag manager có thể thêm script, request và tác vụ main thread.

Với mỗi tích hợp, ghi:

- Mục đích kinh doanh.
- Chủ sở hữu.
- Số request và dung lượng.
- Tác động đến LCP/INP/CLS.
- Điều kiện cần tải.
- Ngày đánh giá lại.

Không giữ một script chỉ vì nó đã được cài từ lâu. Nếu không có người chịu trách nhiệm hoặc không chứng minh được giá trị, hãy xem xét loại bỏ hoặc trì hoãn.

### Số request và kết nối

Số request không phải chỉ số trải nghiệm độc lập, nhưng có ích khi so sánh các phiên bản trong cùng điều kiện. Một trang có quá nhiều host có thể phải thiết lập nhiều kết nối, chịu DNS/TLS overhead và phụ thuộc thêm bên thứ ba.

Không đặt giới hạn số request quá cứng mà không xét HTTP/2, HTTP/3, cache và thứ tự tải. Hãy dùng số request như một chỉ báo kết hợp với bytes, timing và trải nghiệm.

## 8. Xây dựng ngân sách thời gian và trải nghiệm

Ngân sách thời gian cần phản ánh những gì người dùng thực sự cảm nhận:

- TTFB để phát hiện vấn đề từ server/CDN.
- LCP để biết nội dung chính xuất hiện sớm hay muộn.
- INP để đo phản hồi tương tác.
- CLS để đo độ ổn định bố cục.
- FCP và TBT trong lab để hỗ trợ chẩn đoán.

### Ngưỡng mục tiêu và ngưỡng nội bộ

Ngưỡng Core Web Vitals là tiêu chuẩn công khai của Google. Ngưỡng ngân sách nội bộ là quyết định của đội sản phẩm và kỹ thuật. Ví dụ, đội có thể đặt mục tiêu LCP p75 nội bộ thấp hơn 2,5 giây để có khoảng dự phòng khi traffic, thiết bị hoặc nội dung thay đổi.

Không nhất thiết đặt mọi ngưỡng đúng bằng ranh giới “Good”. Nếu ngân sách chỉ cho phép đến sát ngưỡng, một thay đổi nhỏ có thể khiến nhiều URL chuyển sang nhóm cần cải thiện.

### Ngưỡng tuyệt đối và ngưỡng thay đổi

Nên dùng đồng thời:

- **Ngưỡng tuyệt đối:** giá trị không được vượt, ví dụ LCP p75 phải dưới mục tiêu.
- **Ngưỡng hồi quy:** mức tăng tối đa so với baseline hoặc phiên bản ổn định gần nhất.

Một trang có thể vẫn nằm trong ngưỡng tuyệt đối nhưng đã chậm đi đáng kể. Ngược lại, một lần đo có thể vượt ngưỡng do nhiễu dù sản phẩm không thay đổi. Kết hợp hai loại ngưỡng giúp phát hiện cả xu hướng xấu và vi phạm rõ ràng.

## 9. Ví dụ ngân sách theo template

Bảng dưới đây là ví dụ giả định để minh họa cách lập ngân sách. Đây không phải ngưỡng bắt buộc cho mọi website. Cần điều chỉnh dựa trên baseline, nội dung, thiết bị và dữ liệu người dùng thực.

| Nhóm trang | JS ban đầu (transfer) | CSS ban đầu | Ảnh vùng đầu | Mục tiêu LCP p75 | Mục tiêu INP p75 | Mục tiêu CLS p75 |
|---|---:|---:|---:|---:|---:|---:|
| Bài viết kiến thức | ≤ 180 KB | ≤ 55 KB | ≤ 300 KB | ≤ 2,3 giây | ≤ 180 ms | ≤ 0,08 |
| Trang danh mục | ≤ 220 KB | ≤ 65 KB | ≤ 450 KB | ≤ 2,5 giây | ≤ 200 ms | ≤ 0,1 |
| Trang sản phẩm | ≤ 240 KB | ≤ 70 KB | ≤ 500 KB | ≤ 2,5 giây | ≤ 200 ms | ≤ 0,1 |
| Trang chủ | ≤ 250 KB | ≤ 75 KB | ≤ 500 KB | ≤ 2,5 giây | ≤ 200 ms | ≤ 0,1 |

### Vì sao phải có ngân sách riêng?

- Bài viết chủ yếu cần hiển thị nội dung và đọc dễ dàng.
- Danh mục cần nhiều ảnh, bộ lọc và thao tác sắp xếp.
- Trang sản phẩm có ảnh lớn, biến thể, giá và hành động thêm vào giỏ.
- Trang chủ có thể chứa banner, video và nhiều tích hợp tiếp thị.

Nếu một template có dữ liệu hoặc hành vi đặc biệt, hãy tạo ngân sách riêng thay vì nới giới hạn cho tất cả trang.

### Ghi rõ cách đo

Một ngân sách có ý nghĩa phải định nghĩa:

- JS/CSS tính theo transfer size hay uncompressed size.
- Ảnh vùng đầu được tính theo viewport nào.
- Có tính tài nguyên bên thứ ba không.
- LCP/INP/CLS lấy từ CrUX hay RUM.
- p75 được tính theo URL, template hay toàn origin.
- Phân đoạn mobile/desktop.
- Cửa sổ thời gian và số lượng mẫu tối thiểu.

Nếu không thống nhất cách đo, các nhóm có thể báo cáo cùng một ngân sách nhưng thực tế đang so sánh các tập dữ liệu khác nhau.

## 10. Đặt baseline và chính sách hồi quy

Baseline cần đại diện cho phiên bản ổn định đã được chấp nhận. Có thể lưu:

- Commit hoặc build ID.
- Ngày giờ phát hành.
- Phiên bản Chrome/Lighthouse.
- URL và template được đo.
- Cấu hình thiết bị và mạng.
- Số lần chạy và median.
- Bundle/resource summary.
- Các chỉ số LCP, INP, CLS, TTFB và TBT.
- Báo cáo hoặc artifact kiểm thử.

### So sánh cùng điều kiện

Khi so sánh trước/sau:

- Dùng cùng URL và trạng thái nội dung.
- Dùng cùng thiết bị giả lập và network throttling.
- Dùng cùng vùng chạy CI hoặc máy kiểm thử.
- Giữ cùng phiên bản công cụ khi có thể.
- Chạy nhiều lần và so sánh median.
- Tách cold cache và warm cache nếu cả hai quan trọng.

Không so sánh một lần chạy có cache nóng với một lần chạy cache lạnh rồi kết luận deploy đã cải thiện.

### Ví dụ chính sách hồi quy

Đội kỹ thuật có thể định nghĩa:

- Cảnh báo nếu JavaScript ban đầu tăng trên 10% so với baseline.
- Cảnh báo nếu LCP lab tăng trên 10% qua nhiều lần chạy.
- Chặn phát hành nếu bundle vượt hard limit đã thống nhất.
- Chặn phát hành nếu thay đổi làm mất nội dung chính hoặc gây lỗi render.
- Tạo incident nếu RUM p75 của LCP/INP/CLS vượt ngưỡng và duy trì qua cửa sổ quan sát đủ mẫu.

Các tỷ lệ trên chỉ là ví dụ chính sách. Đội cần chọn ngưỡng theo độ nhiễu của hệ thống và mức độ ảnh hưởng chấp nhận được.

## 11. Tích hợp kiểm tra ngân sách vào CI

Kiểm thử trong CI giúp phát hiện hồi quy trước khi code được phát hành. Có thể chia kiểm tra thành hai lớp:

1. **Build-time budget:** kiểm tra bundle, CSS, ảnh và kích thước tài nguyên sinh ra.
2. **Browser-based budget:** triển khai bản build lên môi trường test, chạy Lighthouse và kiểm tra các chỉ số runtime.

Build-time thường nhanh và ít nhiễu, nhưng không biết tài nguyên nào thực sự được tải ở từng URL. Browser-based test phản ánh luồng tải thực hơn nhưng chịu ảnh hưởng của môi trường, mạng và cấu hình Chrome.

### Những URL cần chạy trong CI

- Trang chủ.
- Một bài viết.
- Một trang danh mục.
- Một trang sản phẩm.
- Một trang chuyển đổi quan trọng.
- Một trang có thành phần JavaScript nặng.

Không nhất thiết chạy toàn bộ URL trong mỗi pull request. Có thể chọn mẫu đại diện ở PR và chạy bộ rộng hơn theo lịch hoặc trước release lớn.

### Lighthouse CI

Lighthouse CI là bộ công cụ chạy Lighthouse trong quy trình tích hợp liên tục. Nó có thể chạy nhiều lần trên cùng URL, lưu báo cáo, so sánh kết quả theo thời gian và tạo assertion để cảnh báo hoặc làm CI thất bại.

Lighthouse CI mặc định chạy Lighthouse nhiều lần cho mỗi URL và có thể dùng median report. Nên giữ số lần chạy nhất quán để giảm nhiễu khi so sánh giữa các commit.

### Ví dụ cấu hình Lighthouse CI

~~~javascript
module.exports = {
  ci: {
    collect: {
      url: [
        'http://localhost:8080/',
        'http://localhost:8080/kien-thuc/seo-co-ban/',
        'http://localhost:8080/danh-muc/may-loc-nuoc/',
        'http://localhost:8080/san-pham/model-a/'
      ],
      numberOfRuns: 3
    },
    assert: {
      assertions: {
        'categories:performance': ['warn', { minScore: 0.90 }],
        'largest-contentful-paint': ['error', { maxNumericValue: 2500 }],
        'cumulative-layout-shift': ['error', { maxNumericValue: 0.10 }],
        'total-blocking-time': ['warn', { maxNumericValue: 300 }]
      }
    },
    upload: {
      target: 'temporary-public-storage'
    }
  }
};
~~~

Đây là ví dụ cấu hình minh họa. Cần kiểm tra ID audit, phiên bản Lighthouse và cách lưu báo cáo trong phiên bản Lighthouse CI của dự án. Không dùng TBT thay cho INP; TBT chỉ là chỉ báo lab về main-thread blocking. Nếu môi trường CI quá nhiễu, có thể bắt đầu với cảnh báo rồi chuyển các điều kiện ổn định sang chặn build.

### Build-time bundle budget

Ví dụ chính sách:

~~~text
main JavaScript bundle:
  warning: 180 KB transfer
  error:   220 KB transfer

initial CSS:
  warning: 60 KB transfer
  error:   75 KB transfer

third-party scripts:
  warning: 3 origins
  error:   5 origins
~~~

Các con số trên chỉ minh họa. Hãy đo đúng kích thước sau nén và xác định rõ có tính chunk tải sau tương tác hay không. Không để ngưỡng cảnh báo và ngưỡng lỗi trùng nhau nếu muốn phân biệt mức độ.

## 12. Quy tắc cảnh báo và chặn phát hành

Không phải mọi chỉ số đều nên làm build thất bại ngay. Một chính sách quá chặt có thể khiến CI thường xuyên đỏ do nhiễu, làm đội ngũ bỏ qua cảnh báo.

### Phân loại mức độ

| Mức | Ví dụ | Hành động |
|---|---|---|
| Thông tin | Một chỉ số thay đổi nhỏ nhưng vẫn trong ngân sách | Lưu báo cáo và theo dõi |
| Cảnh báo | Bundle tăng, LCP lab xấu đi hoặc resource count tăng | Yêu cầu reviewer xem xét và ghi nhận lý do |
| Chặn phát hành | Vượt hard budget, trang lỗi, nội dung chính không hiển thị | Sửa hoặc có ngoại lệ được phê duyệt |
| Incident sau deploy | RUM cho thấy nhóm người dùng bị ảnh hưởng nghiêm trọng | Dừng rollout, rollback hoặc hotfix |

### Điều kiện chặn hợp lý

- Bundle chính vượt giới hạn tuyệt đối.
- Nội dung quan trọng không hiển thị hoặc trang không thể tương tác.
- LCP lab tăng nghiêm trọng và tái hiện được.
- CLS tăng do banner hoặc quảng cáo làm dịch chuyển nội dung chính.
- Script mới gây lỗi JavaScript hoặc block main thread kéo dài.
- Trang sản phẩm/checkout mất chức năng thiết yếu.
- Thay đổi gây lỗi SEO như noindex ngoài chủ đích, canonical sai hoặc nội dung không render.

### Cơ chế ngoại lệ

Đôi khi một tính năng có giá trị kinh doanh cần thêm tài nguyên. Ngoại lệ phải ghi:

- Chỉ số nào vượt ngân sách.
- Lý do sản phẩm cần tính năng.
- Tác động dự kiến đến người dùng.
- Biện pháp giảm thiểu.
- Người phê duyệt.
- Thời hạn xem xét lại.

Không để ngoại lệ tồn tại vô thời hạn. Khi tính năng không còn cần thiết hoặc có phương án nhẹ hơn, phải thu hồi ngoại lệ.

## 13. Đo hiệu năng sau triển khai bằng RUM

Lab test kiểm tra một môi trường giả lập. RUM (Real User Monitoring) thu thập dữ liệu hiệu năng từ phiên truy cập thực tế, giúp phát hiện ảnh hưởng của thiết bị, mạng, vị trí, trình duyệt và hành vi người dùng.

### Vì sao cần RUM?

- Biết phiên bản mới có làm trải nghiệm xấu đi không.
- Phân biệt lỗi chỉ xảy ra trên mobile hoặc một trình duyệt.
- Tìm template hoặc route bị ảnh hưởng.
- Xác định khu vực địa lý có TTFB cao.
- Liên hệ hiệu năng với chuyển đổi, thoát trang và doanh thu.
- Phát hiện vấn đề mà lab test không tái hiện được.

### Dữ liệu nên thu thập

- Tên metric và giá trị.
- Metric ID và delta nếu dùng thư viện Web Vitals.
- URL hoặc page template.
- Device class.
- Browser family/version ở mức cần thiết.
- Country/region nếu có lý do phân tích.
- Release/build ID.
- Network type nếu có và trình duyệt cung cấp.
- Timestamp và sample rate.
- Trạng thái consent và chính sách dữ liệu.

Không thu thập dữ liệu cá nhân, nội dung form, token hoặc query string chứa thông tin nhạy cảm. Hãy chuẩn hóa URL và loại bỏ tham số riêng tư trước khi gửi telemetry.

### Ví dụ tích hợp web-vitals

~~~javascript
import { onCLS, onINP, onLCP } from 'web-vitals';

function sendMetric(metric) {
  const payload = {
    name: metric.name,
    value: metric.value,
    delta: metric.delta,
    id: metric.id,
    path: location.pathname,
    release: window.APP_RELEASE
  };

  const body = new Blob([JSON.stringify(payload)], {
    type: 'application/json'
  });

  const sent = navigator.sendBeacon &&
    navigator.sendBeacon('/rum/web-vitals', body);

  if (!sent) {
    fetch('/rum/web-vitals', {
      method: 'POST',
      body,
      keepalive: true,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}

onLCP(sendMetric);
onINP(sendMetric);
onCLS(sendMetric);
~~~

Đây là ví dụ tối giản. Trong hệ thống thật, cần kiểm soát consent, sampling, retry, kích thước payload, endpoint thu thập và cách lưu dữ liệu. Có thể dùng attribution build của thư viện để ghi nhận phần tử LCP hoặc interaction gây chậm khi cần chẩn đoán sâu.

### Phân đoạn RUM

Tối thiểu nên xem:

- p75 theo template và thiết bị.
- p75 theo release/build ID.
- p75 theo thị trường hoặc vùng CDN.
- p75 theo browser family.
- Số lượng mẫu và tỷ lệ dữ liệu thiếu.
- Tỷ lệ lượt truy cập đạt ngưỡng tốt.

Một chỉ số tổng hợp toàn website có thể che giấu một nhóm URL rất chậm. Ví dụ, trang chủ nhanh có thể kéo số liệu origin xuống trong khi trang sản phẩm mobile vẫn gặp vấn đề.

## 14. Dùng CrUX, PageSpeed Insights và Search Console đúng cách

### Chrome UX Report (CrUX)

CrUX cung cấp dữ liệu trải nghiệm người dùng Chrome đủ điều kiện. Dữ liệu được tổng hợp theo URL hoặc origin và dùng cửa sổ trượt 28 ngày. Đây là nguồn quan trọng để xem Core Web Vitals ở quy mô thực tế.

CrUX không thay thế RUM vì không cung cấp toàn bộ phân đoạn và chi tiết cần thiết để tìm nguyên nhân. Website nhỏ hoặc URL ít lượt truy cập có thể không có dữ liệu URL-level.

### PageSpeed Insights

PageSpeed Insights kết hợp:

- Field data từ CrUX nếu URL hoặc origin có dữ liệu.
- Lab data từ Lighthouse để kiểm tra tại thời điểm chạy.

Khi đọc báo cáo, hãy phân biệt rõ hai phần. Field data mô tả người dùng thật trong cửa sổ tổng hợp; lab data là một lần kiểm thử có điều kiện mô phỏng.

### Search Console Core Web Vitals report

Báo cáo Core Web Vitals nhóm URL theo trạng thái và loại vấn đề. Báo cáo hữu ích để phát hiện template hoặc nhóm URL có hiệu năng yếu, nhưng không thay thế RUM cho chẩn đoán tức thời sau deploy.

### Phối hợp các nguồn

| Nguồn | Thời điểm hữu ích | Vai trò |
|---|---|---|
| Bundle analyzer/build budget | Mỗi build | Ngăn tăng kích thước tài nguyên |
| Lighthouse CI | PR, staging, trước release | Phát hiện hồi quy có thể tái hiện |
| RUM | Ngay sau deploy và liên tục | Phát hiện ảnh hưởng trên người dùng thật |
| PageSpeed Insights | Khi audit URL cụ thể | Đối chiếu field và lab |
| CrUX | Theo dõi xu hướng dài hơn | Đánh giá Core Web Vitals theo dữ liệu Chrome |
| Search Console | Theo dõi nhóm URL | Phát hiện nhóm trang có vấn đề |

## 15. Thiết lập cảnh báo sau deploy

Một cảnh báo có giá trị cần nói rõ điều gì xấu đi, từ khi nào, ảnh hưởng đến nhóm nào và ai chịu trách nhiệm.

### Cảnh báo theo metric

Ví dụ:

- LCP p75 mobile tăng vượt ngân sách.
- INP p75 của trang sản phẩm tăng sau release.
- CLS p75 vượt 0,1 ở một template.
- TTFB tăng ở một vùng CDN.
- JavaScript error rate tăng cùng thời điểm.
- Tỷ lệ phiên có LCP tốt giảm mạnh.

### Cảnh báo theo thay đổi

So sánh release mới với release ổn định trước đó:

- Mức thay đổi tuyệt đối.
- Phần trăm thay đổi.
- Số lượng mẫu.
- Tỷ lệ người dùng bị ảnh hưởng.
- Template/route.
- Device và region.

Không cảnh báo chỉ vì một mẫu đơn lẻ. Dùng số lượng mẫu tối thiểu, cửa sổ quan sát và điều kiện lặp lại để giảm false positive.

### Cảnh báo theo hành động kinh doanh

Nếu LCP hoặc INP tăng đồng thời với tỷ lệ thêm giỏ hàng, bắt đầu checkout hoặc hoàn tất đăng ký giảm, cần điều tra cả hai. Tuy nhiên, không kết luận hiệu năng là nguyên nhân duy nhất nếu chưa kiểm tra thay đổi giá, tồn kho, chiến dịch, lỗi thanh toán hoặc nguồn traffic.

### Ví dụ ma trận cảnh báo

| Tình huống | Mức độ | Hành động |
|---|---|---|
| Bundle tăng nhẹ nhưng vẫn trong ngân sách | Warning | Review thay đổi và ghi nhận |
| LCP lab xấu đi ở một URL trong một lần chạy | Info/Warning | Chạy lại trong cùng điều kiện |
| LCP RUM mobile vượt ngưỡng sau release và đủ mẫu | High | Điều tra release và dừng rollout nếu ảnh hưởng rộng |
| INP tăng ở trang checkout, tương tác thanh toán bị trễ | Critical | Kiểm tra luồng giao dịch, cân nhắc rollback |
| CLS tăng do banner chèn vào nội dung | High | Sửa kích thước/vị trí hoặc cơ chế hiển thị |
| Search Console chưa đổi ngay sau deploy | Monitor | Chờ dữ liệu cập nhật, dùng RUM để đánh giá sớm |

## 16. Quy trình rollout an toàn

Theo dõi hồi quy cần được gắn với quy trình phát hành, không chỉ xem báo cáo sau khi sự cố xảy ra.

### Trước deploy

1. Chạy build-time budget.
2. Chạy Lighthouse CI trên các URL đại diện.
3. So sánh với baseline.
4. Kiểm tra thay đổi lớn về bundle, ảnh, font và script bên thứ ba.
5. Kiểm tra SEO guardrails như title, canonical, robots, structured data, nội dung chính và HTTP status.
6. Ghi nhận ngoại lệ nếu ngân sách cần thay đổi.

### Canary hoặc rollout theo tỷ lệ

Nếu nền tảng hỗ trợ, phát hành cho một phần traffic trước:

- Gắn release ID rõ ràng.
- Đo RUM của nhóm release mới.
- So sánh với nhóm còn ở phiên bản cũ trong cùng thời gian.
- Phân đoạn mobile/desktop, template và thị trường.
- Theo dõi lỗi JavaScript, API, TTFB và chuyển đổi.

Chỉ mở rộng khi không có dấu hiệu hồi quy nghiêm trọng. Nếu hệ thống không hỗ trợ canary, có thể dùng một nhóm URL hoặc môi trường staging gần production để giảm rủi ro trước khi phát hành toàn bộ.

### Sau deploy

Trong giai đoạn đầu:

- Theo dõi lỗi kỹ thuật và RUM theo release.
- So sánh với baseline và nhóm control nếu có.
- Kiểm tra các URL có traffic hoặc chuyển đổi quan trọng.
- Theo dõi Search Console và CrUX theo chu kỳ cập nhật dữ liệu.
- Lưu kết quả và quyết định rollout.

RUM thường cho tín hiệu sớm hơn CrUX. Không đợi đủ 28 ngày mới xử lý một hồi quy rõ ràng trong dữ liệu người dùng thực.

## 17. Quy trình chẩn đoán hồi quy sau triển khai

Khi thấy hiệu năng xấu đi, cần xác định phạm vi và thay đổi liên quan trước khi sửa.

### Bước 1: Xác định thời điểm bắt đầu

So sánh thời gian metric bắt đầu xấu đi với:

- Release/build mới.
- Thay đổi CDN hoặc cache.
- Thay đổi API/backend.
- Thêm tag hoặc script bên thứ ba.
- Thay đổi nội dung hoặc template.
- Chiến dịch traffic hoặc biến động thị trường.

### Bước 2: Xác định phạm vi

Kiểm tra:

- Toàn site hay một template?
- Mobile hay desktop?
- Một browser hay nhiều browser?
- Một region hay toàn cầu?
- Người dùng mới hay người dùng quay lại?
- Một URL hay toàn bộ route?

### Bước 3: Đối chiếu lab và field

Nếu lab xấu đi và RUM cũng xấu đi, khả năng hồi quy có liên quan đến code hoặc tài nguyên mới tăng lên.

Nếu lab ổn nhưng RUM xấu, kiểm tra thiết bị thật, mạng, API, cache, vị trí CDN, quảng cáo và hành vi người dùng.

Nếu lab xấu nhưng RUM chưa đổi, xác minh điều kiện lab, độ nhiễu, số lần chạy và mức độ ảnh hưởng đến traffic thực.

### Bước 4: Tìm nguyên nhân theo metric

**LCP tăng:**

- Kiểm tra TTFB và cache.
- Xác định phần tử LCP.
- Kiểm tra thời điểm phát hiện và tải ảnh/font.
- Kiểm tra CSS/JS chặn render.
- Kiểm tra API cung cấp nội dung chính.

**INP tăng:**

- Xem interaction attribution.
- Tìm long task và event handler nặng.
- Kiểm tra component render lại.
- Kiểm tra script bên thứ ba.
- Kiểm tra tác vụ đồng bộ sau click/tap.

**CLS tăng:**

- Xác định layout shift source.
- Kiểm tra ảnh/video thiếu kích thước.
- Kiểm tra quảng cáo, banner và embed.
- Kiểm tra font swap.
- Kiểm tra component xuất hiện sau API.

### Bước 5: Khắc phục và xác minh

1. Tái hiện lỗi trên URL và thiết bị đại diện.
2. Xác định commit hoặc thay đổi liên quan.
3. Sửa nguyên nhân.
4. Chạy lại lab test trong cùng điều kiện.
5. Phát hành theo tỷ lệ nếu có thể.
6. Theo dõi RUM và chỉ số kinh doanh.
7. Cập nhật baseline hoặc ngân sách chỉ khi thay đổi được chấp nhận có chủ đích.

## 18. Bảo vệ SEO khi tối ưu hiệu năng

Một thay đổi nhằm giảm dung lượng có thể vô tình làm mất nội dung hoặc tín hiệu SEO. Vì vậy, kiểm thử hiệu năng cần có các kiểm tra chức năng và SEO đi kèm.

### Nội dung và render

- Nội dung chính vẫn xuất hiện trong HTML hoặc được render ổn định.
- Lazy loading không ngăn crawler khám phá nội dung cần thiết.
- Không trì hoãn ảnh LCP theo cách khiến nội dung chính xuất hiện muộn.
- Không ẩn nội dung quan trọng sau thao tác mà crawler không thực hiện.
- Không thay nội dung bằng skeleton kéo dài hoặc placeholder.

### Metadata và chỉ mục

- Title và meta description vẫn đúng.
- Canonical không bị thay đổi ngoài chủ đích.
- Robots meta và X-Robots-Tag không bị thêm noindex nhầm.
- Structured data vẫn khớp nội dung hiển thị.
- HTTP status và redirect phản ánh đúng URL.
- Hreflang và liên kết nội bộ vẫn hoạt động.

### Ảnh và nội dung đa phương tiện

- Ảnh sản phẩm/biên tập vẫn có alt phù hợp.
- Ảnh được phục vụ ở kích thước và định dạng đúng.
- Video embed có poster và nội dung thay thế phù hợp.
- Tải trì hoãn không làm mất nội dung cần khám phá.

### Trải nghiệm và chuyển đổi

- Nút, biểu mẫu, bộ lọc và thao tác mua hàng vẫn hoạt động.
- Không loại bỏ chức năng quan trọng chỉ để giảm điểm Lighthouse.
- Không trì hoãn script thiết yếu đến mức làm hỏng trải nghiệm.
- Accessibility không bị giảm do thay đổi thứ tự tải hoặc tương tác.

Google dùng Core Web Vitals trong hệ thống xếp hạng, nhưng điểm tốt không bảo đảm thứ hạng cao. Hãy xem hiệu năng là một phần của trải nghiệm trang tổng thể và vẫn ưu tiên nội dung phù hợp, hữu ích cùng khả năng truy cập.

## 19. Theo dõi hiệu năng cho SPA và điều hướng mềm

Với ứng dụng một trang (SPA), người dùng có thể chuyển route mà không tải lại toàn bộ tài liệu. Nếu chỉ đo page load đầu tiên, các tương tác sau đó có thể không được phản ánh đầy đủ.

Chrome 151 đã giới thiệu API mới để đo Core Web Vitals qua các lần điều hướng mềm trong SPA. Phiên bản mới của thư viện web-vitals, một số giải pháp RUM và Chrome DevTools có thể sử dụng các API này. Tại thời điểm cập nhật tài liệu này, CrUX bắt đầu xuất bản dữ liệu thử nghiệm cho soft navigation; các trình duyệt engine khác chưa hỗ trợ cùng API.

Khi giám sát SPA:

- Ghi nhận route hoặc loại điều hướng trong RUM.
- Đo thời điểm nội dung route mới xuất hiện.
- Theo dõi INP cho thao tác chuyển route và nội dung tương ứng.
- Phân biệt page load đầy đủ với soft navigation.
- Kiểm tra phiên bản thư viện đo lường và phạm vi browser hỗ trợ.
- Không so sánh trực tiếp dữ liệu route mới với CrUX cũ nếu cách tổng hợp khác nhau.

Tình trạng hỗ trợ soft navigation còn có thể thay đổi. Cần kiểm tra tài liệu web-vitals và Chrome mới nhất khi triển khai.

## 20. Ví dụ thực hành: phát hiện hồi quy sau khi thêm công cụ chat

### Hiện trạng

Một website thương mại điện tử thêm widget chat vào trang sản phẩm. Sau deploy:

- JavaScript ban đầu tăng 95 KB.
- TBT trong Lighthouse tăng từ 180 ms lên 420 ms.
- INP p75 mobile tăng từ 170 ms lên 235 ms trong RUM.
- LCP gần như không đổi.
- Tỷ lệ mở widget thấp.

Đây là ví dụ giả định để minh họa quy trình phân tích.

### Phân tích

1. So sánh release ID cho thấy thay đổi bắt đầu ngay sau khi widget được bật.
2. RUM cho thấy nhóm mobile bị ảnh hưởng nhiều hơn desktop.
3. Trace hiệu năng cho thấy script chat thực thi nhiều tác vụ trên main thread.
4. Tỷ lệ người dùng mở chat thấp, nên tải widget ngay từ đầu tạo chi phí cho phần lớn phiên không sử dụng.

### Hướng xử lý

- Chỉ tải widget khi người dùng chủ động mở hoặc khi có tín hiệu cần thiết.
- Dùng facade nhẹ nếu widget hỗ trợ.
- Giới hạn số lần render lại.
- Tải script sau khi nội dung chính đã sẵn sàng.
- Đặt lại budget cho third-party JavaScript.
- Kiểm tra INP và TBT sau thay đổi.

### Xác minh

Chạy lại Lighthouse trên trang sản phẩm và theo dõi RUM theo release mới. Nếu INP trở lại trong ngân sách và tỷ lệ sử dụng chat không giảm ngoài dự kiến, có thể mở rộng rollout.

## 21. Ví dụ thực hành: đặt ngân sách cho trang sản phẩm

Một cửa hàng có nhiều ảnh sản phẩm, bộ chọn biến thể, đánh giá và widget khuyến mãi. Đội kỹ thuật muốn ngăn trang sản phẩm chậm dần qua các lần cập nhật.

### Baseline giả định

| Chỉ số | Baseline |
|---|---:|
| JS ban đầu | 260 KB |
| CSS ban đầu | 72 KB |
| Ảnh vùng đầu | 620 KB |
| LCP p75 mobile | 2,9 giây |
| INP p75 mobile | 215 ms |
| CLS p75 mobile | 0,12 |

### Ngân sách mục tiêu ban đầu

| Chỉ số | Ngân sách đề xuất |
|---|---:|
| JS ban đầu | ≤ 220 KB |
| CSS ban đầu | ≤ 65 KB |
| Ảnh vùng đầu | ≤ 450 KB |
| LCP p75 mobile | ≤ 2,5 giây |
| INP p75 mobile | ≤ 200 ms |
| CLS p75 mobile | ≤ 0,1 |

### Cách triển khai

1. Phân tích bundle và loại mã không dùng.
2. Chia code theo route và trì hoãn widget không thiết yếu.
3. Dùng ảnh responsive và định dạng phù hợp.
4. Dành sẵn kích thước cho ảnh, đánh giá và banner.
5. Giảm tác vụ đồng bộ trong bộ chọn biến thể.
6. Thêm bundle budget và Lighthouse CI vào PR.
7. Thu thập RUM theo template, device và release.
8. Theo dõi sau deploy trước khi mở rộng rollout.

Ngân sách mục tiêu có thể được điều chỉnh khi đội có baseline mới, nhưng mọi thay đổi phải có lý do và người phê duyệt.

## 22. Những sai lầm thường gặp khi quản trị ngân sách

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng Lighthouse score | Không biết người dùng thật gặp vấn đề gì | Kết hợp lab, RUM và CrUX |
| Dùng cùng ngân sách cho mọi template | Trang nặng hoặc nhiều tương tác không được phản ánh | Chia ngân sách theo loại trang |
| Chỉ đặt giới hạn kích thước | Trang nhẹ nhưng vẫn render chậm | Kết hợp resource và timing budgets |
| Chỉ nhìn giá trị trung bình | Che giấu nhóm người dùng chậm | Theo dõi p75 và phân đoạn |
| So sánh lab với field trực tiếp | Kết luận sai do điều kiện đo khác nhau | So sánh cùng nguồn và cùng phạm vi |
| Chạy Lighthouse một lần | Kết quả dễ bị nhiễu | Chạy nhiều lần và dùng median |
| Chặn CI bởi mọi thay đổi nhỏ | CI đỏ thường xuyên, đội ngũ bỏ qua cảnh báo | Phân biệt warn/error và hard budgets |
| Không có baseline | Không biết thay đổi tốt lên hay xấu đi | Lưu kết quả theo commit/release |
| Không gắn release ID vào RUM | Khó liên hệ hồi quy với deploy | Gắn build ID vào telemetry |
| Chỉ theo dõi sau deploy | Hồi quy đã đến production mới được phát hiện | Chạy budget trong PR và staging |
| Chỉ theo dõi toàn site | Một template chậm bị che bởi template nhanh | Phân đoạn theo URL/template |
| Đợi CrUX cập nhật mới xử lý | Phản ứng quá muộn với hồi quy mới | Dùng RUM cho tín hiệu sớm |
| Nới ngân sách để build xanh | Tích lũy nợ hiệu năng | Yêu cầu lý do, owner và thời hạn ngoại lệ |
| Tối ưu điểm số bằng cách bỏ tính năng thiết yếu | Trải nghiệm hoặc chuyển đổi xấu đi | Đánh giá cả chức năng và chỉ số kinh doanh |
| Bỏ qua SEO guardrails | Nội dung, canonical hoặc robots có thể sai | Kết hợp kiểm thử SEO với performance test |

## 23. Checklist thiết lập và vận hành ngân sách hiệu năng

### Xác định ngân sách

- [ ] Đã phân loại template và URL quan trọng.
- [ ] Đã chọn mobile/desktop và nhóm mạng phù hợp.
- [ ] Đã thu thập baseline lab và field.
- [ ] Đã đặt ngân sách tài nguyên cho JS, CSS, ảnh, font và bên thứ ba.
- [ ] Đã đặt ngân sách thời gian và Core Web Vitals.
- [ ] Đã định nghĩa p75, phạm vi URL, cửa sổ dữ liệu và sample size.
- [ ] Đã phân biệt ngưỡng cảnh báo và ngưỡng chặn.
- [ ] Đã có owner và quy trình phê duyệt ngoại lệ.

### Kiểm tra trước deploy

- [ ] Build-time budget chạy tự động.
- [ ] Lighthouse CI chạy trên các URL đại diện.
- [ ] Có nhiều lần chạy và so sánh median.
- [ ] Báo cáo được lưu theo commit/release.
- [ ] Bundle, resource size và timing được so với baseline.
- [ ] SEO guardrails về nội dung, canonical, robots, status và structured data được kiểm tra.

### Theo dõi sau deploy

- [ ] RUM ghi nhận LCP, INP và CLS.
- [ ] Dữ liệu được gắn release ID.
- [ ] Có phân đoạn theo template, device, browser và region.
- [ ] Có cảnh báo cho hồi quy vượt ngưỡng và đủ mẫu.
- [ ] Có thể so sánh release mới với control hoặc phiên bản trước.
- [ ] Theo dõi TTFB, lỗi JS, API và chuyển đổi khi có liên quan.
- [ ] Có quy trình dừng rollout, rollback hoặc hotfix.

### Rà soát định kỳ

- [ ] Kiểm tra Core Web Vitals report và CrUX.
- [ ] Đối chiếu Search Console với RUM.
- [ ] Rà soát script bên thứ ba và ngoại lệ ngân sách.
- [ ] Cập nhật baseline sau thay đổi đã được chấp nhận.
- [ ] Xóa ngân sách hoặc cảnh báo không còn giá trị.
- [ ] Ghi lại nguyên nhân và bài học từ từng hồi quy.

## 24. Tài liệu tham khảo và nguyên tắc cập nhật

Các ngưỡng Core Web Vitals, công cụ và API đo lường có thể được cập nhật. Khi triển khai, hãy đối chiếu tài liệu chính thức:

- Google Search Central, Core Web Vitals và kết quả tìm kiếm: https://developers.google.com/search/docs/appearance/core-web-vitals
- Google Search Central, Trải nghiệm trang trong kết quả tìm kiếm: https://developers.google.com/search/docs/appearance/page-experience
- web.dev, Performance budgets 101: https://web.dev/articles/performance-budgets-101
- web.dev, Your first performance budget: https://web.dev/articles/your-first-performance-budget
- web.dev, Performance monitoring with Lighthouse CI: https://web.dev/articles/lighthouse-ci
- web.dev, Why is CrUX data different from my RUM data?: https://web.dev/articles/crux-and-rum-differences
- web.dev, Core Web Vitals: https://web.dev/explore/learn-core-web-vitals
- web.dev, How SPA architectures affect Core Web Vitals: https://web.dev/articles/vitals-spa-faq
- Chrome for Developers, Introduction to Lighthouse: https://developer.chrome.com/docs/lighthouse/overview
- web-vitals library: https://github.com/GoogleChrome/web-vitals

Các nguyên tắc cần nhớ:

- Ngân sách hiệu năng cần có chỉ số, phạm vi, ngưỡng, nguồn đo và owner.
- Kết hợp ngân sách tài nguyên, timing và dữ liệu người dùng thực.
- Core Web Vitals đánh giá ở p75; ngưỡng tốt hiện tại là LCP ≤ 2,5 giây, INP ≤ 200 ms và CLS ≤ 0,1.
- Lab test giúp tái hiện hồi quy; RUM giúp phát hiện ảnh hưởng thật; CrUX giúp theo dõi xu hướng Chrome theo cửa sổ 28 ngày.
- Chạy kiểm thử trong PR/build và tiếp tục giám sát sau deploy.
- Dùng cảnh báo, hard budget và quy trình ngoại lệ để kiểm soát thay đổi.
- Bảo vệ nội dung, chức năng và tín hiệu SEO trong mọi lần tối ưu.

## Kết luận

Thiết lập ngân sách hiệu năng giúp đội ngũ giữ tốc độ website ổn định khi sản phẩm tiếp tục phát triển. Ngân sách cần kết hợp giới hạn tài nguyên, thời gian và Core Web Vitals; được chia theo template và thiết bị; có baseline, ngưỡng cảnh báo và ngưỡng chặn rõ ràng.

Để ngăn hồi quy, hãy chạy kiểm tra bundle và Lighthouse CI trong quy trình phát triển, sau đó theo dõi RUM theo release ngay khi deploy. Dùng CrUX, PageSpeed Insights và Search Console để đánh giá xu hướng dài hơn, đồng thời điều tra theo template, thiết bị và thị trường. Khi phát hiện vấn đề, xác định thời điểm, phạm vi và nguyên nhân trước khi rollback hoặc sửa. Mỗi lần tối ưu phải giữ được nội dung, khả năng tương tác và các tín hiệu SEO cần thiết, để website nhanh hơn mà vẫn hoàn thành tốt mục tiêu của người dùng và doanh nghiệp.
