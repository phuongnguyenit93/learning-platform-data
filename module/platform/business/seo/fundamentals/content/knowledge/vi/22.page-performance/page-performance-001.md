# Liên hệ giữa hiệu năng, trải nghiệm người dùng và mục tiêu website

Hiệu năng trang không chỉ là việc website tải nhanh bao nhiêu giây. Người dùng đánh giá một trang qua nhiều khoảnh khắc: nội dung chính xuất hiện lúc nào, thao tác có phản hồi ngay không, bố cục có nhảy khi đang đọc không và họ có hoàn thành được việc cần làm hay không. Một trang có thể tải nhanh nhưng vẫn khó sử dụng vì nút phản hồi chậm, quảng cáo che nội dung hoặc biểu mẫu liên tục thay đổi vị trí. Ngược lại, một trang có nhiều thành phần vẫn có thể tạo trải nghiệm tốt nếu ưu tiên nội dung quan trọng, phản hồi ổn định và tránh tải công việc không cần thiết.

Trong SEO, hiệu năng cần được xem cùng chất lượng nội dung, khả năng crawl/index, nhu cầu tìm kiếm và mục tiêu kinh doanh. Một trang sản phẩm cần giúp người dùng hiểu sản phẩm, so sánh và mua hàng; một bài hướng dẫn cần hiển thị nội dung dễ đọc; một trang đặt lịch cần phản hồi tốt khi người dùng chọn thời gian và gửi biểu mẫu. Tối ưu hiệu năng có ý nghĩa khi cải thiện khả năng tiếp cận nội dung, giảm ma sát và hỗ trợ hoàn thành nhiệm vụ.

Core Web Vitals cung cấp ba chỉ số trải nghiệm thực tế quan trọng: Largest Contentful Paint (LCP) đo thời gian hiển thị nội dung lớn nhất, Interaction to Next Paint (INP) đo độ phản hồi tương tác và Cumulative Layout Shift (CLS) đo mức dịch chuyển bố cục không mong muốn. Các ngưỡng “tốt” hiện hành được đánh giá ở phân vị thứ 75 của lượt truy cập: LCP không quá 2,5 giây, INP không quá 200 mili giây và CLS không quá 0,1. Các chỉ số này giúp phát hiện vấn đề, nhưng không thay thế đánh giá nội dung, khả năng sử dụng hay mục tiêu chuyển đổi.

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa hiệu năng, trải nghiệm người dùng, SEO và mục tiêu website.
- Phân biệt tốc độ tải với khả năng phản hồi, độ ổn định bố cục và khả năng hoàn thành tác vụ.
- Đọc và diễn giải LCP, INP, CLS cùng các chỉ số chẩn đoán bổ trợ.
- Phân biệt dữ liệu thực tế (field data) và dữ liệu phòng thí nghiệm (lab data).
- Sử dụng PageSpeed Insights, Lighthouse, Chrome DevTools, CrUX và Search Console đúng mục đích.
- Phân tích hiệu năng theo thiết bị, thị trường, template và nhóm người dùng.
- Xác định nguyên nhân từ máy chủ, mạng, JavaScript, hình ảnh, font, quảng cáo và bên thứ ba.
- Ưu tiên tối ưu theo mức ảnh hưởng đến người dùng và giá trị kinh doanh.
- Thiết kế thử nghiệm để đánh giá tác động của cải thiện hiệu năng.
- Theo dõi KPI kỹ thuật, trải nghiệm và kinh doanh sau triển khai.

## 1. Hiệu năng trang là một phần của trải nghiệm tổng thể

Người dùng không trải nghiệm website qua một con số duy nhất. Họ cảm nhận trang qua tốc độ xuất hiện thông tin, sự phản hồi khi thao tác, khả năng đọc, tính dễ hiểu và mức độ tin cậy. Hiệu năng kỹ thuật là một yếu tố quan trọng trong trải nghiệm, nhưng cần kết hợp với nội dung, điều hướng, khả năng truy cập và chất lượng chức năng.

### Bốn câu hỏi từ góc nhìn người dùng

1. **Tôi có thấy được nội dung cần thiết không?** Trang có hiển thị tiêu đề, hình ảnh, giá, hướng dẫn hoặc thông tin chính đủ sớm không?
2. **Tôi có thể tương tác không?** Menu, bộ lọc, tìm kiếm, nút mua hàng và biểu mẫu có phản hồi khi người dùng thao tác không?
3. **Trang có ổn định không?** Nội dung có bất ngờ nhảy vị trí, nút có bị đẩy xuống hoặc quảng cáo có che phần đang đọc không?
4. **Tôi có hoàn thành được mục tiêu không?** Người dùng có thể tìm thông tin, so sánh, mua hàng, đăng ký hoặc liên hệ mà không bị gián đoạn không?

Một trang có LCP tốt nhưng INP kém vẫn có thể gây khó chịu nếu bộ lọc mất vài giây mới phản hồi. Một trang có INP tốt nhưng CLS cao có thể khiến người dùng bấm nhầm nút khi bố cục dịch chuyển. Vì vậy, cần đánh giá đồng thời các khía cạnh.

### Hiệu năng khác với cảm giác “nhanh” như thế nào?

Tốc độ tải thường được hiểu là thời gian cần để nội dung xuất hiện. Hiệu năng trang rộng hơn, gồm:

- **Loading:** nội dung quan trọng xuất hiện nhanh đến đâu.
- **Interactivity:** trang phản hồi tốt đến mức nào khi người dùng thao tác.
- **Visual stability:** bố cục có ổn định trong khi tải và tương tác không.
- **Reliability:** trang có hoạt động nhất quán trên thiết bị, mạng và thị trường khác nhau không.
- **Task completion:** người dùng có hoàn thành tác vụ chính một cách thuận lợi không.

Một website cần tối ưu cho trải nghiệm thực tế, không chỉ cho điểm số trong một lần chạy kiểm tra.

### Ví dụ theo loại website

| Loại trang | Tác vụ chính | Vấn đề hiệu năng dễ gây ma sát |
|---|---|---|
| Trang sản phẩm | Xem thông tin, chọn biến thể, thêm giỏ hàng | Ảnh chính tải chậm, giá xuất hiện muộn, nút mua hàng phản hồi chậm. |
| Trang danh mục | Duyệt, lọc và sắp xếp sản phẩm | JavaScript nặng, bộ lọc chậm, danh sách nhảy vị trí. |
| Bài hướng dẫn | Đọc và tìm đoạn thông tin cần thiết | Font tải muộn, quảng cáo làm dịch chuyển nội dung, ảnh lớn chặn hiển thị. |
| Trang đặt lịch | Chọn thời gian và gửi thông tin | Lịch phản hồi chậm, biểu mẫu mất trạng thái, lỗi khi gửi. |
| Trang dịch vụ địa phương | Xem địa chỉ, giờ hoạt động và liên hệ | Bản đồ hoặc widget bên thứ ba làm chậm nội dung chính. |

Hiệu năng tốt cần được định nghĩa theo tác vụ và người dùng của từng loại trang.

## 2. Mối quan hệ giữa hiệu năng và SEO

Hiệu năng hỗ trợ SEO thông qua trải nghiệm, khả năng truy cập nội dung và mức độ ổn định của website. Tuy nhiên, một trang nhanh không tự động có thứ hạng cao. Công cụ tìm kiếm vẫn cần hiểu nội dung, đánh giá mức liên quan và quyết định trang có đáp ứng nhu cầu truy vấn hay không.

### Hiệu năng không thay thế mức độ liên quan

Giả sử hai trang cùng trả lời một truy vấn. Trang A có nội dung chuyên sâu, chính xác, hữu ích và đáp ứng tốt ý định tìm kiếm; trang B tải nhanh hơn một chút nhưng nội dung mỏng và không giải quyết được câu hỏi. Không nên kết luận trang B sẽ xếp hạng cao hơn chỉ vì nhanh hơn.

Hiệu năng nên được xem là một phần của chất lượng trải nghiệm tổng thể. Khi nội dung và mức liên quan tương đương, trải nghiệm tốt hơn có thể góp phần tạo lợi thế; nhưng không có công thức đơn giản chuyển một điểm Lighthouse thành thứ hạng.

### Hiệu năng hỗ trợ người dùng tiếp cận nội dung

Trang phản hồi ổn định giúp người dùng:

- Nhìn thấy nội dung chính sớm hơn.
- Đọc và điều hướng mà không bị gián đoạn.
- Sử dụng tìm kiếm, bộ lọc và biểu mẫu dễ dàng.
- Tránh thao tác nhầm do bố cục dịch chuyển.
- Hoàn thành hành trình mà không phải tải lại hoặc thử nhiều lần.

Những yếu tố này có thể ảnh hưởng đến mức độ hài lòng, tương tác và kết quả kinh doanh. Không nên diễn giải một thay đổi trong bounce rate hoặc conversion là tác động SEO trực tiếp nếu chưa kiểm soát các yếu tố khác.

### Hiệu năng và khả năng crawl/render

Hiệu năng máy chủ và tài nguyên cũng ảnh hưởng khả năng crawler tải trang. Nếu website thường xuyên trả 5xx, timeout hoặc API quan trọng không phản hồi, crawler có thể không nhận được nội dung đầy đủ. Đây là vấn đề kỹ thuật cần xử lý độc lập với điểm Core Web Vitals.

Phân biệt:

- **Hiệu năng trải nghiệm:** người dùng nhìn thấy và tương tác với trang như thế nào.
- **Khả năng phục vụ crawler:** máy chủ có trả HTML và tài nguyên cần thiết ổn định không.
- **Khả năng lập chỉ mục:** nội dung có đủ điều kiện và được công cụ tìm kiếm chọn vào chỉ mục không.

Ba khía cạnh liên quan nhưng không đồng nhất. Một trang có thể có Core Web Vitals tốt nhưng canonical sai; hoặc có thể index được dù điểm hiệu năng chưa tốt.

### Page Experience và Core Web Vitals

Google sử dụng các tín hiệu trải nghiệm trang trong hệ thống tìm kiếm, trong đó Core Web Vitals là một phần. Các tín hiệu này không bảo đảm thứ hạng và không nên được tối ưu tách rời khỏi nội dung hữu ích. Khi nhiều trang có mức liên quan tương tự, trải nghiệm tốt vẫn là mục tiêu có ích cho người dùng và website.

## 3. Hiểu Core Web Vitals

Core Web Vitals là bộ chỉ số tập trung vào ba khía cạnh trải nghiệm thực tế: loading, interactivity và visual stability. Cần đọc từng chỉ số theo đúng ý nghĩa thay vì gộp thành một điểm tốc độ duy nhất.

### Ngưỡng đánh giá hiện hành

*Đánh giá theo phân vị thứ 75 của lượt truy cập, thường xem riêng mobile và desktop.*

| Chỉ số | Tốt | Cần cải thiện | Kém |
|---|---:|---:|---:|
| LCP | ≤ 2,5 giây | > 2,5 đến 4 giây | > 4 giây |
| INP | ≤ 200 ms | > 200 đến 500 ms | > 500 ms |
| CLS | ≤ 0,1 | > 0,1 đến 0,25 | > 0,25 |

Các ngưỡng được áp dụng cho phân vị thứ 75 của dữ liệu field, không phải điểm trung bình của mọi lượt truy cập. Một trang có giá trị p75 tốt vẫn có thể có một nhóm người dùng gặp trải nghiệm rất kém; vì vậy cần xem phân bố và phân đoạn dữ liệu.

### LCP – Largest Contentful Paint

LCP đo thời điểm phần tử nội dung lớn nhất trong vùng nhìn ban đầu được hiển thị. Phần tử đó có thể là ảnh lớn, poster video, hình nền được tải qua CSS hoặc khối văn bản lớn.

LCP giúp trả lời: người dùng nhìn thấy phần nội dung chính đầu tiên khi nào? Nếu ảnh hero hoặc ảnh sản phẩm chính xuất hiện muộn, người dùng có thể cảm nhận trang chậm dù logo và menu đã hiện.

Các nguyên nhân phổ biến:

- TTFB cao do máy chủ hoặc cache chậm.
- Tài nguyên LCP được phát hiện muộn vì phụ thuộc JavaScript.
- Ảnh LCP quá lớn hoặc không được nén đúng định dạng.
- Tài nguyên LCP bị lazy-load không phù hợp.
- CSS hoặc JavaScript chặn render.
- Font hoặc nội dung chính tải từ host bên thứ ba chậm.

Hướng tối ưu thường bắt đầu bằng việc xác định chính xác phần tử LCP, rồi kiểm tra TTFB, thời gian phát hiện request, thời gian tải tài nguyên và thời gian render.

### INP – Interaction to Next Paint

INP đo độ trễ tương tác bằng cách quan sát các tương tác đủ điều kiện trong suốt vòng đời trang và phản ánh trải nghiệm tương tác tổng thể. Nó xem xét độ trễ từ thao tác người dùng đến lần vẽ tiếp theo, bao gồm các giai đoạn xử lý sự kiện, thực thi mã và chờ render.

INP trả lời: khi người dùng bấm, chạm hoặc nhập, giao diện phản hồi nhanh đến mức nào? Ví dụ, người dùng chọn bộ lọc nhưng danh sách chỉ thay đổi sau một khoảng chờ dài; hoặc bấm nút thêm giỏ hàng nhưng trang bị treo do JavaScript chạy quá lâu.

Các nguyên nhân phổ biến:

- Main thread bị chiếm bởi JavaScript dài.
- Event handler làm quá nhiều việc đồng bộ.
- Hydration hoặc script bên thứ ba chạy nặng.
- DOM quá lớn khiến style/layout/render chậm.
- Tính toán và cập nhật giao diện không được chia nhỏ.
- API chậm khiến giao diện chờ dữ liệu mà không có phản hồi trung gian.

INP thay thế First Input Delay (FID) làm Core Web Vital vào tháng 3 năm 2024. FID chỉ đo độ trễ của tương tác đầu tiên và không phản ánh đầy đủ các tương tác tiếp theo; INP cung cấp cái nhìn rộng hơn.

### CLS – Cumulative Layout Shift

CLS đo tổng mức dịch chuyển bố cục bất ngờ trong một phiên tương tác trang, dựa trên các lần layout shift không mong muốn. Ví dụ, người dùng đang định bấm một nút nhưng quảng cáo tải vào phía trên khiến nút bị đẩy xuống.

Các nguyên nhân phổ biến:

- Ảnh hoặc video không khai báo kích thước.
- Quảng cáo hoặc embed được chèn vào mà không dành sẵn không gian.
- Font web tải muộn làm thay đổi kích thước dòng và bố cục.
- Banner, cookie notice hoặc thông báo xuất hiện phía trên nội dung.
- Nội dung động được chèn vào trước vùng đang đọc.
- Component thay đổi kích thước sau khi tải dữ liệu.

Hướng tối ưu là dành trước không gian cho nội dung động, khai báo `width`/`height` hoặc `aspect-ratio` cho media, dùng chiến lược font phù hợp và tránh chèn nội dung phía trên phần người dùng đang tương tác.

### Không gộp ba chỉ số thành một khái niệm

| Tình huống | Chỉ số thường liên quan |
|---|---|
| Ảnh sản phẩm chính xuất hiện muộn | LCP |
| Bấm lọc sản phẩm nhưng giao diện phản hồi chậm | INP |
| Banner tải vào làm nút mua hàng nhảy vị trí | CLS |
| Trang HTML trả chậm từ máy chủ | Có thể làm LCP xấu qua TTFB |
| JavaScript nặng chặn main thread | Có thể làm INP xấu |

Một thay đổi có thể tác động nhiều chỉ số. Ví dụ, giảm JavaScript có thể cải thiện INP và giúp nội dung render sớm hơn, nhưng cần đo lại để xác nhận.

## 4. Các chỉ số bổ trợ để tìm nguyên nhân

Core Web Vitals cho biết trải nghiệm ở cấp kết quả; các chỉ số chẩn đoán giúp xác định phần nào của quá trình gây chậm.

### TTFB – Time to First Byte

TTFB đo thời gian từ khi bắt đầu request đến khi nhận byte đầu tiên của response. TTFB chịu ảnh hưởng bởi DNS, kết nối, TLS, mạng, CDN, cache, xử lý ứng dụng và database.

TTFB cao có thể kéo LCP chậm theo vì trình duyệt phải chờ HTML hoặc response ban đầu trước khi phát hiện và tải tài nguyên. Tuy nhiên, TTFB không phải Core Web Vital.

### FCP – First Contentful Paint

FCP đo thời điểm trình duyệt hiển thị nội dung đầu tiên, chẳng hạn văn bản, hình ảnh hoặc canvas. FCP giúp đánh giá thời gian người dùng bắt đầu nhìn thấy phản hồi của trang. FCP tốt không bảo đảm nội dung chính đã xuất hiện; phần tử đầu tiên có thể chỉ là logo hoặc spinner.

### TBT – Total Blocking Time

TBT là chỉ số lab phản ánh tổng thời gian main thread bị chặn bởi các tác vụ dài trong khoảng từ FCP đến Time to Interactive trong Lighthouse. TBT hữu ích để chẩn đoán JavaScript nặng, nhưng không phải chỉ số field Core Web Vital và không thay thế INP.

### Speed Index

Speed Index là chỉ số lab ước lượng mức độ nội dung hiển thị dần trong viewport. Nó giúp so sánh tiến trình hiển thị giữa các lần kiểm tra, nhưng không trực tiếp đo tương tác hoặc độ ổn định bố cục.

### Tải trang và thời gian hoàn tất

Các chỉ số như `load` event, DOMContentLoaded hoặc thời gian tải toàn bộ tài nguyên có thể hữu ích khi debug, nhưng không đại diện đầy đủ cho trải nghiệm. Một trang có thể phát sự kiện load sớm trong khi ảnh hero hoặc dữ liệu quan trọng vẫn chưa xuất hiện.

## 5. Field data và lab data khác nhau như thế nào?

Đo hiệu năng cần kết hợp dữ liệu thực tế và kiểm tra có kiểm soát. Hai loại dữ liệu trả lời các câu hỏi khác nhau.

### Field data – dữ liệu người dùng thực

Field data được thu thập từ lượt truy cập thực tế trên thiết bị, mạng, vị trí và hành vi đa dạng. Dữ liệu này phản ánh trải nghiệm ngoài môi trường thử nghiệm.

CrUX thường tổng hợp dữ liệu trong cửa sổ 28 ngày gần nhất. Dữ liệu có thể được cung cấp ở cấp URL hoặc cấp origin tùy mức độ sẵn có; nếu một URL không đủ mẫu, báo cáo có thể không có dữ liệu URL riêng. Vì vậy, cần đọc rõ phạm vi mà công cụ đang hiển thị và tránh coi dữ liệu origin là kết quả chính xác của mọi trang con.

Ví dụ nguồn dữ liệu:

- Chrome User Experience Report (CrUX).
- PageSpeed Insights field data.
- Search Console Core Web Vitals report.
- Real User Monitoring (RUM) do website triển khai.

Ưu điểm:

- Phản ánh điều kiện thực tế, gồm thiết bị cũ và mạng chậm.
- Giúp phát hiện vấn đề theo thị trường, thiết bị và nhóm người dùng nếu nguồn dữ liệu cho phép.
- Đánh giá được trải nghiệm sau khi triển khai thay đổi.

Hạn chế:

- Dữ liệu có độ trễ và cần đủ lượng truy cập.
- Không phải URL nào cũng có dữ liệu riêng.
- Một số nguồn chỉ cung cấp dữ liệu tổng hợp hoặc theo nhóm.
- Không dễ tái tạo chính xác một lỗi chỉ từ phân vị tổng.

### Lab data – dữ liệu phòng thí nghiệm

Lab data được đo trong môi trường thử nghiệm có cấu hình nhất định, chẳng hạn Lighthouse với thiết bị giả lập và mạng được giới hạn.

Ưu điểm:

- Có thể lặp lại cùng kịch bản để so sánh trước/sau.
- Dễ kiểm tra waterfall, main thread, script và tài nguyên.
- Hữu ích khi phát triển và debug một URL hoặc template.

Hạn chế:

- Không đại diện cho mọi thiết bị, mạng và hành vi người dùng.
- Kết quả có thể thay đổi theo máy chạy, cache và điều kiện thử nghiệm.
- Không thể thay thế dữ liệu field khi đánh giá trải nghiệm thực tế.

### So sánh và cách dùng

| Câu hỏi | Nguồn phù hợp |
|---|---|
| Người dùng thực tế có gặp LCP/INP/CLS kém không? | Field data: CrUX, RUM, PSI field data. |
| Tài nguyên nào làm LCP chậm trong một lần thử? | Lab: Lighthouse, DevTools Performance/Network. |
| Nhóm URL nào đang có vấn đề theo Search Console? | Core Web Vitals report trong GSC. |
| Thay đổi vừa deploy có cải thiện ngay trong môi trường thử nghiệm không? | Lab test lặp lại với cùng điều kiện. |
| Người dùng ở thị trường hoặc thiết bị nào bị ảnh hưởng? | RUM có phân đoạn phù hợp; field data khi có đủ mẫu. |

Quy trình tốt thường là: dùng field data để chọn vấn đề quan trọng, dùng lab data để tìm nguyên nhân, triển khai sửa và quay lại field data để xác nhận tác động thực tế.

## 6. Đo lường theo người dùng, thiết bị và thị trường

Một điểm số trung bình toàn website có thể che giấu nhóm người dùng có trải nghiệm kém. Người dùng ở thị trường có mạng di động chậm, thiết bị phổ thông hoặc độ trễ cao có thể gặp vấn đề khác với nhân viên kiểm thử tại văn phòng.

### Phân đoạn theo thiết bị

Đo riêng:

- Mobile.
- Desktop.
- Tablet nếu có đủ dữ liệu.
- Thiết bị cấu hình thấp và cao nếu RUM cho phép.

Mobile thường có CPU yếu hơn, bộ nhớ hạn chế và mạng biến động. JavaScript nặng có thể gây INP xấu hơn dù trên desktop trang phản hồi tốt.

### Phân đoạn theo thị trường và mạng

Kiểm tra các thị trường có lượng truy cập hoặc doanh thu quan trọng. Chú ý:

- Độ trễ mạng đến origin/CDN.
- Vị trí CDN edge và cache hit rate.
- Tốc độ mạng di động phổ biến.
- DNS, TLS và thời gian kết nối.
- Host API hoặc tài nguyên bên thứ ba ở khu vực khác.
- Ngôn ngữ và font cần tải.

Không suy luận chất lượng mạng của cả quốc gia từ một lần thử đơn lẻ. Dùng dữ liệu đủ mẫu và phân tích xu hướng.

### Phân đoạn theo template và hành trình

Nhóm URL theo loại trang:

- Trang chủ.
- Danh mục và trang lọc.
- Trang sản phẩm.
- Bài viết/hướng dẫn.
- Trang dịch vụ và biểu mẫu.
- Trang thanh toán hoặc bước chuyển đổi (nếu được đo trong phạm vi phù hợp).

Các template có cấu trúc và script khác nhau. Nếu toàn bộ trang sản phẩm có INP xấu, có thể nguyên nhân nằm trong component chọn biến thể hoặc thư viện đánh giá. Nếu chỉ một số URL chậm, kiểm tra ảnh, dữ liệu hoặc thành phần riêng.

### Phân đoạn theo nguồn truy cập

Organic, paid, email và direct có thể tạo ra hành vi tải khác nhau. Ví dụ landing page từ quảng cáo có nhiều script tracking; trang organic có thể được mở trực tiếp từ kết quả tìm kiếm. Cần kiểm tra hiệu năng theo hành trình thực tế nhưng không loại bỏ script thiết yếu chỉ vì một nguồn traffic có cấu hình khác.

## 7. Công cụ đánh giá hiệu năng

Không có một công cụ nào trả lời mọi câu hỏi. Hãy chọn công cụ theo mục tiêu: theo dõi thực tế, chẩn đoán, kiểm tra theo nhóm hay so sánh trước/sau.

### PageSpeed Insights

PageSpeed Insights kết hợp dữ liệu field từ CrUX khi có dữ liệu và kết quả lab từ Lighthouse. Khi đọc báo cáo:

- Phân biệt phần Field Data với Lab Data.
- Xem riêng mobile và desktop nếu có.
- Đọc LCP, INP, CLS và các chỉ số bổ trợ.
- Kiểm tra Diagnostics và Opportunities để tìm nguyên nhân.
- Xem phần tử LCP và các request liên quan.
- Không coi điểm tổng 0–100 là toàn bộ trải nghiệm.

### Lighthouse

Lighthouse kiểm tra hiệu năng, khả năng truy cập, best practices và SEO kỹ thuật trong một lần chạy có kiểm soát. Với hiệu năng, báo cáo có thể cho thấy:

- Tài nguyên chặn render.
- JavaScript không sử dụng hoặc quá nặng.
- Hình ảnh chưa tối ưu.
- Tác vụ main thread dài.
- Cấu hình cache chưa phù hợp.
- Vấn đề về kích thước và tải font.

Lighthouse là lab tool. Điểm số có thể dao động giữa các lần chạy; nên chạy nhiều lần trong điều kiện tương tự và xem xét các chỉ số cụ thể.

### Chrome DevTools

Các panel hữu ích:

- **Network:** request waterfall, status, size, cache, priority và thời gian tải.
- **Performance:** main thread, long tasks, layout, paint và hoạt động JavaScript.
- **Rendering:** paint flashing, layout shift regions và mô phỏng một số điều kiện hiển thị.
- **Coverage:** xác định phần CSS/JavaScript không được dùng trong phiên kiểm tra.
- **Lighthouse:** chạy audit lab ngay trong trình duyệt.

### Search Console Core Web Vitals report

Báo cáo Core Web Vitals trong Search Console nhóm URL theo trạng thái và loại vấn đề dựa trên dữ liệu field có sẵn. Nó hữu ích để xác định nhóm URL cần ưu tiên, nhưng không phải báo cáo debug chi tiết cho từng request. Khi phát hiện nhóm kém, chọn URL đại diện và dùng PSI/DevTools để tìm nguyên nhân.

### CrUX và RUM

CrUX cung cấp dữ liệu trải nghiệm thực tế tổng hợp từ người dùng Chrome đủ điều kiện. RUM do website tự triển khai có thể bổ sung ngữ cảnh như template, release, loại thiết bị, thị trường hoặc bước trong hành trình. Khi thu thập RUM, cần tuân thủ quyền riêng tư, chỉ thu thập dữ liệu cần thiết và không gửi thông tin cá nhân không cần thiết.

## 8. Liên hệ LCP với nội dung và mục tiêu website

LCP thường gắn với nội dung lớn nhất trong viewport ban đầu. Vì vậy, cần xác định phần tử LCP theo từng template và xem nó có phải nội dung người dùng cần thấy đầu tiên không.

### Trang sản phẩm

Phần tử LCP có thể là ảnh sản phẩm chính hoặc tiêu đề lớn. Hướng tối ưu:

- Dùng ảnh đúng kích thước hiển thị và định dạng phù hợp.
- Nén ảnh nhưng giữ chất lượng đủ để người dùng đánh giá sản phẩm.
- Không lazy-load ảnh LCP trong viewport ban đầu.
- Dùng `srcset`/`sizes` để trình duyệt chọn ảnh phù hợp thiết bị.
- Đảm bảo request ảnh được phát hiện sớm từ HTML.
- Tránh chờ API không cần thiết mới hiển thị tên và mô tả sản phẩm.

Không giảm chất lượng ảnh đến mức người dùng không thể xem chi tiết sản phẩm. Mục tiêu là tải đúng tài nguyên với kích thước phù hợp.

### Bài viết/hướng dẫn

Phần tử LCP có thể là tiêu đề hoặc ảnh đầu bài. Tối ưu:

- Trả HTML có nội dung chính sớm.
- Giảm CSS chặn render và script không thiết yếu.
- Tải font cần thiết hợp lý, tránh nhiều biến thể font không dùng.
- Tối ưu ảnh đầu bài và tránh quảng cáo chen trước nội dung.
- Không trì hoãn nội dung chỉ để đợi analytics hoặc widget.

### Trang dịch vụ địa phương

Nếu phần tử LCP là bản đồ nhúng nặng, hãy xem liệu bản đồ có cần tải ngay hay không. Có thể hiển thị địa chỉ, giờ hoạt động và nút chỉ đường trước; tải bản đồ tương tác khi người dùng cần. Nội dung cốt lõi phải rõ ràng ngay từ đầu.

### Phân tích waterfall của LCP

LCP thường có thể phân tích thành các giai đoạn:

1. TTFB – chờ response HTML.
2. Resource load delay – thời gian từ khi HTML bắt đầu đến khi trình duyệt phát hiện request LCP.
3. Resource load duration – thời gian tải tài nguyên LCP.
4. Element render delay – thời gian từ khi tải xong đến khi phần tử được vẽ.

Nếu ảnh LCP tải muộn vì JavaScript mới tạo URL ảnh, hãy làm URL có thể được phát hiện sớm hơn. Nếu tải ảnh nhanh nhưng render bị trì hoãn do CSS hoặc main thread, tối ưu đường render thay vì chỉ nén ảnh.

## 9. Liên hệ INP với hành trình tương tác

INP có ý nghĩa đặc biệt với các trang mà người dùng cần thao tác để hoàn thành nhiệm vụ. Tối ưu không chỉ là giảm dung lượng JavaScript mà còn phải làm cho giao diện phản hồi rõ ràng.

### Các tương tác quan trọng

| Loại trang | Tương tác cần quan sát |
|---|---|
| Danh mục | Chọn bộ lọc, sắp xếp, chuyển trang và mở sản phẩm. |
| Sản phẩm | Chọn màu/kích thước, cập nhật số lượng, thêm giỏ hàng. |
| Bài viết | Mở mục lục, tìm kiếm trong bài, mở accordion. |
| Đặt lịch | Chọn ngày/giờ, chuyển bước, xác nhận thông tin. |
| Form liên hệ | Nhập dữ liệu, kiểm tra lỗi và gửi form. |

### Giảm tác vụ JavaScript dài

- Chia nhỏ công việc lớn thành các phần ngắn.
- Tránh xử lý đồng bộ nặng ngay trong event handler.
- Chuyển phép tính phù hợp sang Web Worker.
- Giảm thư viện và script không cần thiết.
- Tránh render lại toàn bộ cây DOM khi chỉ một phần thay đổi.
- Debounce/throttle các sự kiện phù hợp như nhập tìm kiếm hoặc resize.
- Giữ main thread sẵn sàng phản hồi thao tác người dùng.

### Phản hồi giao diện ngay

Với thao tác cần chờ API, có thể cập nhật trạng thái nút hoặc hiển thị loading có kích thước ổn định để người dùng biết hệ thống đã nhận thao tác. Sau đó cập nhật kết quả khi dữ liệu về. Không giả vờ thành công nếu request thất bại; cần thông báo và cho phép thử lại.

### Tránh làm giao diện treo khi chờ dữ liệu

Nếu người dùng bấm bộ lọc và trang chờ API, hãy giữ tương tác khác ở trạng thái hợp lý, thể hiện trạng thái đang tải và tránh block main thread. Tối ưu cả thời gian xử lý phía client lẫn latency API.

### Đo tương tác thực tế

Lab test có thể không tái hiện đúng các thao tác người dùng. RUM và dữ liệu field giúp xác định tương tác nào gây INP cao. Khi debug, tái tạo đúng thao tác, mở Performance panel và kiểm tra event processing, long task, style/layout và paint.

## 10. Liên hệ CLS với độ tin cậy và khả năng hoàn thành tác vụ

Layout shift có thể khiến người dùng mất vị trí đọc, bấm nhầm hoặc không chắc thao tác đã được thực hiện. Đây là vấn đề trải nghiệm và độ tin cậy, đặc biệt trên mobile.

### Khai báo kích thước ảnh và video

```html
<img
  src="/images/product.webp"
  alt="Sản phẩm"
  width="800"
  height="600">
```

Kích thước giúp trình duyệt dành trước không gian phù hợp. Với ảnh responsive, vẫn có thể dùng `srcset`/`sizes`; kích thước tỷ lệ cần được giữ ổn định.

### Dành trước không gian cho quảng cáo và embed

Nếu quảng cáo hoặc video nhúng xuất hiện sau khi tải, đặt vùng chứa có kích thước hoặc tỷ lệ phù hợp. Tránh chèn một khối lớn lên phía trên nội dung người dùng đang đọc.

### Quản lý font web

Font tải muộn có thể làm văn bản đổi kích thước và gây dịch chuyển. Cần:

- Chỉ tải các font weight/style thực sự dùng.
- Dùng `font-display` phù hợp với trải nghiệm.
- Chọn fallback font có metrics gần với font chính khi có thể.
- Preload font quan trọng khi có lý do rõ ràng, tránh preload quá nhiều.

### Banner và cookie notice

Banner thông báo nên được bố trí sao cho không đẩy toàn bộ nội dung đang đọc xuống bất ngờ. Có thể dùng vùng cố định đã dành sẵn hoặc overlay không che khuất thao tác quan trọng; cần cân nhắc khả năng truy cập và thiết bị nhỏ.

### Nội dung động

Nếu nội dung mới cần xuất hiện, hãy dành không gian trước hoặc chèn ở vị trí không làm dịch chuyển nội dung hiện tại. Với cập nhật do người dùng chủ động, layout shift có thể được đánh giá khác với shift bất ngờ; tuy vậy vẫn nên giữ trải nghiệm dễ dự đoán.

## 11. Tối ưu nền tảng: máy chủ, mạng và tài nguyên

Tối ưu hiệu năng nên bắt đầu từ dữ liệu, không phải từ việc thêm một plugin cache hoặc nén tất cả tài nguyên. Mỗi vấn đề cần gắn với nguyên nhân có thể kiểm chứng.

### Máy chủ và TTFB

- Dùng CDN/cache cho nội dung có thể cache.
- Tối ưu truy vấn database và connection pool.
- Giảm công việc đồng bộ trong request quan trọng.
- Dùng SSR hoặc static generation phù hợp với nội dung.
- Theo dõi latency ở origin và CDN edge.
- Giữ TLS, DNS và kết nối ổn định.

### Hình ảnh

- Chọn kích thước phù hợp viewport.
- Dùng định dạng hiện đại khi trình duyệt hỗ trợ.
- Nén theo nội dung và chất lượng cần thiết.
- Dùng responsive images.
- Lazy-load ảnh ngoài viewport ban đầu.
- Ưu tiên tải ảnh LCP khi phù hợp.

### JavaScript và CSS

- Loại bỏ code không dùng và giảm bundle.
- Chia code theo route hoặc component.
- Trì hoãn script không thiết yếu.
- Giảm CSS chặn render và giữ critical styles hợp lý.
- Tránh tải nhiều thư viện trùng chức năng.
- Theo dõi script bên thứ ba và quyền kiểm soát của nhà cung cấp.

### Font

- Dùng WOFF2 khi phù hợp.
- Giảm số family và weight.
- Chỉ preload font cần thiết cho phần đầu trang.
- Kiểm tra cache và CORS của font cross-origin.

### Cache và CDN

- Đặt cache policy phù hợp cho tài nguyên versioned.
- Dùng cache lâu hơn cho file có tên chứa hash/version.
- Cập nhật HTML và asset theo thứ tự tránh tham chiếu file chưa tồn tại.
- Kiểm tra cache hit ratio và invalidation.
- Không cache dữ liệu cá nhân hoặc nội dung nhạy cảm công khai.

## 12. Cân bằng hiệu năng với chức năng và nội dung

Tối ưu hiệu năng không đồng nghĩa loại bỏ mọi thành phần nặng. Một số thành phần có vai trò trực tiếp với mục tiêu website; cần đánh giá giá trị và chi phí của chúng.

### Ví dụ về đánh đổi

| Thành phần | Giá trị có thể mang lại | Rủi ro hiệu năng | Cách cân bằng |
|---|---|---|---|
| Ảnh chất lượng cao | Giúp người dùng đánh giá sản phẩm | File lớn, LCP chậm | Responsive image, nén và ưu tiên đúng ảnh. |
| Chat hỗ trợ | Giải đáp câu hỏi, hỗ trợ chuyển đổi | Script bên thứ ba, main thread | Tải trì hoãn hoặc theo nhu cầu; không chặn nội dung chính. |
| Bản đồ tương tác | Giúp tìm địa điểm | Tải thư viện và tile nặng | Hiển thị địa chỉ trước, tải bản đồ khi cần. |
| Review widget | Tăng thông tin và niềm tin | Request và script bổ sung | Server render phần review quan trọng hoặc tải widget sau. |
| Consent manager | Quản lý lựa chọn quyền riêng tư | Script có thể chặn tài nguyên khác | Thiết kế luồng nhẹ và kiểm tra không chặn nội dung cần thiết. |
| Analytics | Đo lường hành vi | Script và request phụ | Giảm tag trùng, tải không chặn và đo đúng nhu cầu. |

Không nên loại bỏ chức năng quan trọng chỉ để đạt điểm Lighthouse cao hơn. Hãy tìm cách tải có thứ tự, giảm chi phí và giữ trải nghiệm cốt lõi.

### Ưu tiên nội dung cốt lõi

Trên trang sản phẩm, tên, mô tả, ảnh chính và hành động mua hàng quan trọng hơn một carousel trang trí. Trên bài viết, nội dung và mục lục quan trọng hơn widget mạng xã hội. Đưa nội dung cần thiết đến người dùng trước, rồi tải dần phần bổ trợ.

### Không hy sinh khả năng truy cập

Không dùng kỹ thuật tối ưu khiến nội dung chỉ có thể truy cập bằng chuột, ẩn focus, bỏ label form hoặc loại bỏ thông báo trạng thái. Hiệu năng và accessibility cần được xem cùng nhau.

## 13. Liên hệ hiệu năng với mục tiêu kinh doanh

Mục tiêu cuối cùng của website có thể là bán hàng, tạo lead, đăng ký, đặt lịch, hỗ trợ hoặc cung cấp thông tin. Tối ưu hiệu năng cần gắn với tác vụ cụ thể để biết thay đổi nào đáng đầu tư.

### Xác định tác vụ chính

Ví dụ:

- Thương mại điện tử: xem sản phẩm → chọn biến thể → thêm giỏ hàng → thanh toán.
- Website dịch vụ: đọc dịch vụ → xem bằng chứng → gửi yêu cầu tư vấn.
- Website nội dung: tìm bài → đọc → mở tài liệu liên quan hoặc đăng ký nhận tin.
- Website địa phương: tìm địa chỉ/giờ mở cửa → gọi điện hoặc chỉ đường.

Mỗi hành trình có những điểm hiệu năng quan trọng khác nhau. Một trang đích quảng cáo có thể cần tối ưu form đầu tiên; một trang danh mục cần tối ưu bộ lọc và danh sách sản phẩm.

### KPI kỹ thuật và KPI kinh doanh

| Nhóm | Ví dụ KPI | Câu hỏi trả lời |
|---|---|---|
| Hiệu năng | LCP, INP, CLS, TTFB, lỗi tài nguyên | Trang nhanh, phản hồi và ổn định đến đâu? |
| Trải nghiệm | Tỷ lệ lỗi thao tác, thời gian hoàn thành tác vụ, rage clicks nếu đo phù hợp | Người dùng có gặp ma sát không? |
| Hành vi | Engagement, bước tiếp theo, form abandonment | Người dùng có tiếp tục hành trình không? |
| Kinh doanh | Conversion rate, revenue per session, lead rate, booking completion | Website có đạt mục tiêu không? |
| SEO | Organic impressions, clicks, CTR, landing page sessions | Hiệu suất tìm kiếm thay đổi ra sao? |

Không dùng một KPI thay cho tất cả. LCP tốt hơn là kết quả kỹ thuật; conversion tăng là kết quả kinh doanh; organic clicks thay đổi còn phụ thuộc nhu cầu, thứ hạng, mùa vụ và đối thủ.

### Đo trước và sau

Trước khi triển khai, ghi nhận:

- Baseline Core Web Vitals theo template và thiết bị.
- TTFB, lỗi request và thời gian tải tài nguyên.
- Tỷ lệ hoàn thành tác vụ hoặc chuyển đổi.
- Organic traffic và hiệu suất landing page.
- Thời gian, release và các thay đổi đồng thời.

Sau khi triển khai, đo lại trong điều kiện tương đương. Field data có độ trễ, vì vậy không kết luận tác động thực tế chỉ từ lần chạy Lighthouse ngay sau deploy.

### Kiểm soát yếu tố gây nhiễu

Khi conversion hoặc traffic thay đổi, kiểm tra:

- Mùa vụ và biến động nhu cầu tìm kiếm.
- Giá, tồn kho và khuyến mãi.
- Thay đổi nội dung, template hoặc CTA.
- Nguồn traffic và chiến dịch quảng cáo.
- Thay đổi tracking/analytics.
- Thay đổi đối thủ và SERP.
- Thiết bị, quốc gia và chất lượng mạng.

Nếu nhiều thay đổi diễn ra cùng lúc, khó kết luận cải thiện hiệu năng là nguyên nhân duy nhất. Hãy dùng thử nghiệm có kiểm soát khi có thể.

## 14. Thiết kế thử nghiệm cải thiện hiệu năng

Một thay đổi kỹ thuật cần được đánh giá bằng giả thuyết, chỉ số và điều kiện thành công rõ ràng. Thử nghiệm giúp tránh tối ưu theo cảm giác hoặc chỉ theo điểm số.

### Ví dụ giả thuyết

“Ảnh sản phẩm chính hiện được tải bằng JavaScript sau khi trang khởi tạo. Nếu đưa URL ảnh vào HTML và chọn kích thước responsive phù hợp, LCP trên mobile sẽ giảm mà không làm giảm chất lượng ảnh hoặc tỷ lệ tương tác với sản phẩm.”

### Thiết kế thử nghiệm

1. Chọn template và nhóm URL có vấn đề rõ.
2. Đo baseline field/lab và KPI kinh doanh.
3. Xác định một thay đổi chính để có thể quy kết tác động.
4. Kiểm tra trên nhóm URL đại diện và thiết bị mục tiêu.
5. Triển khai theo cohort hoặc A/B nếu hệ thống cho phép.
6. Theo dõi chỉ số kỹ thuật và guardrail trải nghiệm/kinh doanh.
7. Đánh giá đủ thời gian và số lượng mẫu.
8. Mở rộng nếu kết quả tốt, rollback nếu có tác động tiêu cực.

### Chọn guardrail

Ví dụ khi giảm dung lượng ảnh:

- Guardrail chất lượng ảnh và khả năng xem chi tiết sản phẩm.
- Tỷ lệ lỗi ảnh.
- Tỷ lệ thêm giỏ hàng.
- Conversion rate.
- CLS nếu kích thước ảnh không được giữ ổn định.

Khi trì hoãn script chat, theo dõi thời gian người dùng cần để nhận hỗ trợ và tỷ lệ liên hệ thành công. Không chỉ đo điểm tốc độ.

### Phân biệt kết quả lab và field

Lab test có thể cải thiện ngay vì kịch bản thử nghiệm lặp lại; field data cần thời gian để tích lũy lượt truy cập mới. Nếu field data chưa đổi, kiểm tra thời gian dữ liệu, lượng mẫu và nhóm URL. Không nên thay đổi liên tục trước khi có đủ bằng chứng.

## 15. Ví dụ thực hành: tối ưu trang sản phẩm

### Bối cảnh giả định

Một website bán thiết bị gia dụng có trang sản phẩm với lưu lượng organic quan trọng. Người dùng chủ yếu truy cập bằng mobile. Báo cáo ban đầu cho thấy:

| Hạng mục | Hiện trạng |
|---|---|
| LCP p75 mobile | 4,2 giây – kém |
| INP p75 mobile | 280 ms – cần cải thiện |
| CLS p75 mobile | 0,18 – cần cải thiện |
| LCP element | Ảnh sản phẩm chính |
| Network | Ảnh tải sau khi JavaScript gọi API; file ảnh lớn hơn kích thước hiển thị. |
| Main thread | Một bundle lọc/review chạy tác vụ dài sau khi trang mở. |
| Layout | Vùng review và banner khuyến mãi không dành trước không gian. |
| Mục tiêu website | Tăng khả năng xem sản phẩm và hoàn thành thêm giỏ hàng. |

Các số liệu trên là giả định phục vụ bài tập, không phải benchmark chung cho mọi website.

### Chẩn đoán

- LCP chậm do ảnh được phát hiện muộn, tải file lớn và phụ thuộc JavaScript.
- INP bị ảnh hưởng bởi tác vụ JavaScript dài trên main thread.
- CLS phát sinh khi review và banner được chèn sau khi nội dung đã hiển thị.
- Người dùng mobile chịu ảnh hưởng rõ hơn vì CPU và mạng có thể yếu hơn desktop.

### Kế hoạch cải thiện

1. Đưa URL ảnh sản phẩm chính vào HTML sớm, chọn kích thước responsive và nén phù hợp.
2. Không lazy-load ảnh LCP; lazy-load ảnh dưới viewport.
3. Chia bundle theo chức năng và trì hoãn widget review không thiết yếu.
4. Tối ưu event handler, tránh tác vụ dài và giảm DOM cập nhật không cần thiết.
5. Dành trước không gian cho review và banner để giảm CLS.
6. Giữ thông tin tên, mô tả và hành động chính có thể hiển thị sớm.
7. Kiểm tra lại trên mobile, mạng mô phỏng và dữ liệu field sau triển khai.

### Bảng đo lường mục tiêu

| Chỉ số | Baseline giả định | Mục tiêu thử nghiệm |
|---|---:|---:|
| LCP p75 mobile | 4,2 giây | ≤ 2,5 giây |
| INP p75 mobile | 280 ms | ≤ 200 ms |
| CLS p75 mobile | 0,18 | ≤ 0,1 |
| Tỷ lệ ảnh lỗi | Đo baseline | Không tăng |
| Add-to-cart rate | Đo baseline | Không giảm; theo dõi khả năng cải thiện |
| Conversion rate | Đo baseline | Không giảm do thay đổi chất lượng/UX |

Mục tiêu là ngưỡng thử nghiệm, không phải cam kết kết quả. Nếu không đạt, cần xem lại waterfall, main thread và layout shift thay vì chỉ thêm tối ưu chung.

## 16. Quy trình quản trị hiệu năng theo vòng đời

### Bước 1: Xác định mục tiêu website

Xác định tác vụ chính, trang đích quan trọng, nhóm người dùng và thị trường. Không chọn KPI trước khi biết website cần người dùng làm gì.

### Bước 2: Thiết lập baseline

Thu thập field data, lab data, RUM và KPI kinh doanh. Phân đoạn theo mobile/desktop, template và thị trường.

### Bước 3: Tìm nhóm có vấn đề

Dùng Search Console và field data để tìm nhóm URL có Core Web Vitals kém. Xác định URL đại diện và kiểm tra bằng PSI/Lighthouse/DevTools.

### Bước 4: Xác định nguyên nhân

Kiểm tra TTFB, waterfall, LCP element, long tasks, layout shifts, API, font, ảnh, CDN và script bên thứ ba.

### Bước 5: Xếp hạng ưu tiên

Đánh giá mức ảnh hưởng, số URL, giá trị kinh doanh, số người dùng bị ảnh hưởng, công sức và rủi ro.

### Bước 6: Thiết kế thay đổi

Đặt giả thuyết và chọn giải pháp ở đúng tầng. Tránh áp dụng cùng một tối ưu cho mọi template nếu nguyên nhân khác nhau.

### Bước 7: Kiểm thử trước phát hành

Chạy lab test nhiều lần trong điều kiện tương đương; kiểm tra chức năng, accessibility, nội dung, tracking và các guardrail.

### Bước 8: Triển khai có kiểm soát

Triển khai theo nhóm hoặc cohort khi có thể. Ghi release ID, URL mẫu và thời điểm thay đổi.

### Bước 9: Xác minh sau phát hành

Kiểm tra production bằng DevTools/PSI và theo dõi RUM. Xác nhận trang vẫn có nội dung, canonical, liên kết và chức năng đúng.

### Bước 10: Đánh giá field và mục tiêu kinh doanh

Chờ dữ liệu thực tế đủ thời gian, so sánh Core Web Vitals, hành vi và conversion. Mở rộng, điều chỉnh hoặc rollback theo kết quả.

### Sơ đồ quản trị

```mermaid
flowchart TD
    A[Xác định mục tiêu website và tác vụ người dùng] --> B[Thu thập baseline field, lab và KPI kinh doanh]
    B --> C[Phân đoạn theo thiết bị, thị trường và template]
    C --> D[Chọn nhóm URL có vấn đề]
    D --> E[Chẩn đoán LCP, INP, CLS và nguyên nhân]
    E --> F[Ưu tiên theo tác động và công sức]
    F --> G[Đặt giả thuyết và thiết kế thay đổi]
    G --> H[Kiểm thử lab, chức năng và guardrails]
    H --> I[Triển khai có kiểm soát]
    I --> J[Đo field data và KPI sau phát hành]
    J --> K{Trải nghiệm và mục tiêu có cải thiện?}
    K -->|Có| L[Mở rộng và tiếp tục giám sát]
    K -->|Không| M[Phân tích lại hoặc rollback]
    M --> E
```

## 17. Những sai lầm thường gặp

- **Chỉ tối ưu điểm Lighthouse:** điểm lab không đại diện mọi người dùng. Đối chiếu field data và tác vụ thực tế.
- **Coi website nhanh là chắc chắn xếp hạng cao:** hiệu năng không thay thế nội dung và mức liên quan. Tối ưu trong chiến lược SEO tổng thể.
- **Chỉ nhìn LCP:** INP và CLS có thể vẫn gây trải nghiệm kém. Theo dõi đủ ba Core Web Vitals.
- **Dùng số trung bình thay p75:** có thể che nhóm người dùng gặp trải nghiệm tệ. Đọc phân vị và phân đoạn.
- **Nhầm TBT với INP:** TBT là lab diagnostic, INP là field metric. Dùng đúng mục đích.
- **Nhầm FID với INP:** FID đã được thay thế trong Core Web Vitals. Theo dõi INP.
- **Lazy-load ảnh LCP:** làm request ảnh quan trọng được phát hiện muộn. Ưu tiên ảnh trong viewport ban đầu.
- **Nén ảnh quá mức:** làm giảm khả năng đánh giá sản phẩm. Cân bằng kích thước và chất lượng.
- **Trì hoãn mọi script:** có thể làm chức năng quan trọng không hoạt động đúng lúc. Phân loại script theo vai trò.
- **Loại bỏ chức năng có giá trị chỉ để tăng điểm:** có thể làm giảm hỗ trợ hoặc chuyển đổi. Tìm phương án tải nhẹ hơn.
- **Bỏ qua CLS:** quảng cáo, ảnh và font có thể làm người dùng bấm nhầm. Dành trước không gian.
- **Chỉ kiểm tra desktop:** mobile có CPU và mạng khác. Phân tích theo thiết bị.
- **Dùng một URL mẫu cho toàn website:** không đại diện mọi template. Chọn mẫu theo nhóm trang.
- **Kết luận từ một lần chạy:** lab có thể dao động. Chạy nhiều lần trong điều kiện tương đương.
- **Đánh giá field data ngay sau deploy:** dữ liệu thực tế cần thời gian tích lũy. Theo dõi đủ chu kỳ và ghi rõ độ trễ.
- **Gộp hiệu năng với conversion:** conversion còn chịu ảnh hưởng bởi giá, tồn kho, nội dung và nguồn traffic. Kiểm soát yếu tố gây nhiễu.
- **Không theo dõi sau phát hành:** script bên thứ ba hoặc nội dung mới có thể làm chỉ số xấu trở lại. Thiết lập giám sát liên tục.

## 18. Checklist đánh giá hiệu năng và trải nghiệm

### Mục tiêu và baseline

- [ ] Đã xác định tác vụ chính của website và từng template.
- [ ] Đã chọn URL/nhóm URL quan trọng theo SEO và kinh doanh.
- [ ] Đã thu thập field data và lab data.
- [ ] Đã phân đoạn mobile/desktop, thị trường và template khi có dữ liệu.
- [ ] Đã ghi KPI kỹ thuật, trải nghiệm và kinh doanh trước thay đổi.

### Core Web Vitals

- [ ] Đã kiểm tra LCP và xác định phần tử LCP.
- [ ] Đã kiểm tra INP qua tương tác thực tế.
- [ ] Đã kiểm tra CLS và xác định nguồn layout shift.
- [ ] Đã dùng p75 và đọc riêng từng thiết bị.
- [ ] Đã phân biệt Core Web Vitals với chỉ số lab bổ trợ.

### Chẩn đoán và tối ưu

- [ ] Đã kiểm tra TTFB, Network waterfall và cache.
- [ ] Đã kiểm tra kích thước/ưu tiên ảnh LCP.
- [ ] Đã kiểm tra JavaScript, long tasks và main thread.
- [ ] Đã kiểm tra kích thước DOM và layout recalculation.
- [ ] Đã dành trước không gian cho ảnh, quảng cáo và nội dung động.
- [ ] Đã đánh giá script bên thứ ba theo giá trị và chi phí.
- [ ] Nội dung, canonical, robots và internal links vẫn hoạt động đúng.

### Phát hành và đánh giá

- [ ] Đã có giả thuyết và mục tiêu đo lường rõ.
- [ ] Đã kiểm thử lab nhiều lần trong điều kiện tương đương.
- [ ] Đã kiểm tra chức năng, accessibility và guardrails.
- [ ] Đã ghi release ID và thời điểm triển khai.
- [ ] Đã xác minh production sau phát hành.
- [ ] Đã theo dõi field data sau khi đủ thời gian tích lũy.
- [ ] Đã so sánh conversion/SEO với yếu tố gây nhiễu.
- [ ] Đã có quyết định mở rộng, điều chỉnh hoặc rollback dựa trên bằng chứng.

## 19. Bài tập thực hành

### Bối cảnh

Một website thương mại điện tử có ba template chính. Nhóm SEO và sản phẩm đang đánh giá hiệu năng cho thị trường mobile:

| Template | LCP p75 | INP p75 | CLS p75 | Tác vụ chính |
|---|---:|---:|---:|---|
| Trang sản phẩm | 4,0 giây | 260 ms | 0,17 | Xem sản phẩm, chọn biến thể, thêm giỏ hàng. |
| Trang danh mục | 2,7 giây | 420 ms | 0,06 | Lọc, sắp xếp và mở sản phẩm. |
| Bài hướng dẫn | 2,2 giây | 150 ms | 0,21 | Đọc nội dung và mở liên kết liên quan. |

Kiểm tra lab cho thấy:

- Trang sản phẩm tải ảnh hero sau khi JavaScript gọi API; ảnh lớn hơn kích thước hiển thị.
- Trang danh mục có một bundle lọc sản phẩm chiếm main thread trong tác vụ dài.
- Bài hướng dẫn có quảng cáo được chèn phía trên đoạn người dùng đang đọc mà không dành trước không gian.
- Desktop có chỉ số tốt hơn mobile ở cả ba template.
- Mục tiêu kinh doanh là tăng hoàn thành thêm giỏ hàng và duy trì chất lượng nội dung tìm kiếm.

Các số liệu là dữ liệu giả định. Người học cần dựa vào chúng để lập kế hoạch và nêu rõ bằng chứng bổ sung cần thu thập.

### Nhiệm vụ

1. Phân loại template theo Core Web Vitals tốt, cần cải thiện hoặc kém.
2. Xác định chỉ số và nguyên nhân có khả năng gây vấn đề ở từng template.
3. Xếp hạng ưu tiên theo tác động đến người dùng và mục tiêu website.
4. Đề xuất thay đổi LCP cho trang sản phẩm.
5. Đề xuất thay đổi INP cho trang danh mục.
6. Đề xuất thay đổi CLS cho bài hướng dẫn.
7. Xác định field data và lab data cần dùng để kiểm chứng.
8. Thiết kế KPI kỹ thuật, guardrails và KPI kinh doanh trước/sau.
9. Nêu các yếu tố gây nhiễu cần kiểm soát khi đánh giá thêm giỏ hàng.

### Sản phẩm cần nộp

- Bảng chẩn đoán theo template.
- Bảng ưu tiên và giả thuyết cải thiện.
- Kế hoạch kiểm thử lab và field.
- KPI và guardrails.
- Lịch theo dõi sau phát hành.

### Gợi ý tự đối chiếu

Một lời giải tốt cần ưu tiên trang sản phẩm vì LCP và CLS đều kém, đồng thời liên quan trực tiếp đến hành động mua. Trang danh mục cần tập trung INP do thao tác lọc chậm. Bài hướng dẫn cần giảm CLS bằng cách dành trước không gian quảng cáo. Cả ba nhóm cần được đánh giá riêng trên mobile và xác minh bằng field data sau khi triển khai. Conversion không được quy kết cho hiệu năng nếu giá, tồn kho hoặc chiến dịch cũng thay đổi.

## 20. Tự kiểm tra kiến thức

1. Vì sao hiệu năng trang rộng hơn khái niệm tốc độ tải?
2. Hiệu năng có vai trò gì trong SEO và vì sao không thay thế nội dung hữu ích?
3. LCP, INP và CLS lần lượt đo khía cạnh nào?
4. Ngưỡng “tốt” hiện hành của ba Core Web Vitals là bao nhiêu?
5. Vì sao phải đánh giá ở phân vị thứ 75 và tách mobile/desktop?
6. TTFB, FCP và TBT khác Core Web Vitals như thế nào?
7. Field data và lab data bổ trợ nhau ra sao?
8. Công cụ nào giúp tìm nguyên nhân LCP chậm hoặc INP kém?
9. Làm thế nào tối ưu ảnh LCP mà vẫn giữ chất lượng nội dung?
10. Những nguyên nhân nào có thể làm INP xấu?
11. Vì sao ảnh, quảng cáo và font có thể làm CLS tăng?
12. Làm thế nào liên hệ hiệu năng với tác vụ và mục tiêu kinh doanh?
13. Vì sao cần guardrails khi thử nghiệm cải thiện hiệu năng?
14. Những yếu tố nào có thể gây nhiễu khi conversion thay đổi?

Người học đạt yêu cầu khi có thể giải thích các chỉ số, chọn đúng công cụ, chẩn đoán theo template và thiết kế thay đổi có đo lường cả trải nghiệm lẫn kết quả website.

## 21. Nguyên tắc áp dụng vào hiệu năng trang

Hãy bắt đầu từ tác vụ mà người dùng cần hoàn thành và xác định phần nội dung/tương tác quan trọng nhất của từng template. Dùng field data để tìm nhóm người dùng có trải nghiệm kém, sau đó dùng Lighthouse, PageSpeed Insights và DevTools để tìm nguyên nhân. Đọc LCP, INP và CLS riêng biệt; dùng TTFB, FCP, TBT và waterfall như chỉ số chẩn đoán bổ trợ.

Ưu tiên nội dung chính và tương tác cốt lõi. Tối ưu ảnh LCP, giảm JavaScript chặn main thread, dành trước không gian cho nội dung động và kiểm soát script bên thứ ba. Đo theo mobile, thị trường và template vì điểm tổng có thể che giấu nhóm người dùng bị ảnh hưởng. Giữ nội dung, khả năng truy cập, canonical và liên kết hoạt động đúng trong quá trình tối ưu.

Đánh giá thay đổi bằng baseline, giả thuyết, field/lab data và KPI kinh doanh. Không kết luận hiệu năng là nguyên nhân duy nhất khi traffic hoặc conversion thay đổi; hãy kiểm tra mùa vụ, giá, tồn kho, nguồn truy cập và thay đổi nội dung. Theo dõi sau phát hành và tiếp tục cải tiến dựa trên bằng chứng thực tế.

## 22. Tài liệu tham khảo

- Google Search Central, [Understanding page experience in Google Search results](https://developers.google.com/search/docs/appearance/page-experience): vai trò của trải nghiệm trang trong tìm kiếm.
- Google Search Central, [Core Web Vitals and Google Search results](https://developers.google.com/search/docs/appearance/core-web-vitals): cách Core Web Vitals liên hệ với tìm kiếm.
- web.dev, [Web Vitals](https://web.dev/articles/vitals): định nghĩa và ngưỡng các chỉ số trải nghiệm.
- web.dev, [Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp): cách chẩn đoán và cải thiện LCP.
- web.dev, [Optimize Interaction to Next Paint](https://web.dev/articles/optimize-inp): cách cải thiện khả năng phản hồi tương tác.
- web.dev, [Optimize Cumulative Layout Shift](https://web.dev/articles/optimize-cls): cách chẩn đoán và giảm layout shift.
- Google PageSpeed Insights, [About PageSpeed Insights](https://developers.google.com/speed/docs/insights/v5/about): cách kết hợp dữ liệu thực tế và Lighthouse.
- Chrome for Developers, [Lighthouse performance scoring](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring/): cách hiểu điểm hiệu năng lab.
