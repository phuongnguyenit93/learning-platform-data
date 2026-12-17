# Đọc LCP, INP và CLS ở phân vị 75 theo thiết bị và kiểm tra độ đầy đủ của mẫu

Core Web Vitals (CWV) là nhóm chỉ số trải nghiệm thực tế tập trung vào tốc độ tải nội dung chính, khả năng phản hồi khi tương tác và độ ổn định bố cục. Khi đọc báo cáo, cần xem **phân vị 75 (p75) riêng cho từng nhóm thiết bị**, đồng thời kiểm tra dữ liệu có đủ độ phủ và đại diện cho những URL cần theo dõi hay không.

Ba chỉ số hiện hành là Largest Contentful Paint (LCP), Interaction to Next Paint (INP) và Cumulative Layout Shift (CLS). Mỗi chỉ số đo một khía cạnh khác nhau và có ngưỡng đánh giá riêng. Một trang có LCP tốt vẫn có thể phản hồi chậm khi người dùng nhấn nút; một trang tải nhanh vẫn có thể dịch chuyển bố cục làm người dùng bấm nhầm.

Không nên gộp mobile và desktop thành một con số, dùng trung bình thay cho p75 hoặc coi “không có dữ liệu” là “đạt”. Trước khi kết luận, hãy xác định nguồn dữ liệu, khoảng thời gian, cấp độ URL hay origin, thiết bị được bao phủ và tỷ lệ URL quan trọng thực sự có dữ liệu thực địa.

## 1. Core Web Vitals và ý nghĩa của phân vị 75

### 1.1. Ba khía cạnh trải nghiệm

| Chỉ số | Đo lường | Câu hỏi thực tế |
| --- | --- | --- |
| LCP | Thời gian phần tử nội dung lớn nhất trong vùng nhìn thấy được hiển thị | Nội dung chính xuất hiện đủ nhanh không? |
| INP | Độ trễ tương tác từ lúc người dùng thao tác đến khi trình duyệt hiển thị phản hồi tiếp theo | Trang phản hồi nhanh khi người dùng click, chạm hoặc nhập liệu không? |
| CLS | Mức độ dịch chuyển bố cục không mong muốn trong vòng đời trang | Nội dung có đứng yên đủ ổn định để người dùng đọc và thao tác không? |

CWV đo trải nghiệm người dùng thực tế (field experience) khi có dữ liệu phù hợp. Chúng không mô tả toàn bộ chất lượng website, không thay thế tính hữu ích của nội dung và không bảo đảm một thứ hạng tìm kiếm cụ thể.

### 1.2. Phân vị 75 là gì?

Phân vị 75 là giá trị mà khoảng 75% số quan sát nằm bằng hoặc thấp hơn giá trị đó, còn khoảng 25% quan sát nằm cao hơn. Với các chỉ số CWV, giá trị p75 giúp nhìn vào phần trải nghiệm kém hơn của phân phối thay vì chỉ nhìn một lần tải nhanh hoặc giá trị trung bình.

Ví dụ, nếu LCP p75 của mobile là 3,0 giây, điều đó có nghĩa khoảng 75% trải nghiệm trong tập dữ liệu được đo có LCP bằng hoặc nhanh hơn 3,0 giây, còn khoảng 25% chậm hơn. Đây không có nghĩa 75% URL của website đạt chuẩn, cũng không có nghĩa mọi người dùng đều có LCP 3,0 giây.

### 1.3. Tính p75 từ dữ liệu quan sát

Nếu có tập dữ liệu thô đủ điều kiện, cách hiểu đơn giản là sắp xếp các giá trị từ thấp đến cao rồi xác định điểm tại phân vị 75. Với `n` quan sát, một cách xác định vị trí gần đúng là:

\[
\text{Vị trí p75} = \lceil 0{,}75 \times n \rceil
\]

Ví dụ với 8 lần quan sát đã sắp xếp:

```text
1,8s; 2,0s; 2,1s; 2,3s; 2,4s; 2,5s; 2,8s; 3,0s
```

Vị trí gần đúng là `ceil(0,75 × 8) = 6`, tương ứng 2,5 giây. Đây là ví dụ minh họa cách hiểu percentile; hệ thống đo có thể dùng quy tắc nội suy hoặc phân phối có trọng số khác. Khi đọc CrUX, PageSpeed Insights hoặc Search Console, nên dùng p75 do nguồn cung cấp thay vì tự tính lại từ histogram đã được tổng hợp.

### 1.4. Tính riêng theo thiết bị

Phải phân tích các tập trải nghiệm độc lập theo form factor hoặc nhóm thiết bị mà nguồn dữ liệu hỗ trợ, thường là mobile/phone và desktop. Không trộn hai phân phối rồi lấy một p75 chung nếu mục tiêu là chẩn đoán trải nghiệm trên từng thiết bị.

Lý do mobile và desktop có thể khác nhau:

- Năng lực CPU, bộ nhớ và GPU khác nhau.
- Chất lượng mạng và độ trễ kết nối khác nhau.
- Kích thước viewport làm thay đổi phần tử LCP và bố cục.
- Cách người dùng tương tác bằng chạm, click hoặc bàn phím khác nhau.
- Phân phối URL, quốc gia, trình duyệt và hành vi sử dụng có thể khác nhau.

Không lấy trung bình p75 mobile với p75 desktop. Nếu cần một chỉ số tổng hợp cho tổ chức, phải xác định rõ mục đích, trọng số và cách tổng hợp; chỉ số đó không thay thế báo cáo theo thiết bị.

## 2. Ngưỡng đánh giá LCP, INP và CLS

Các ngưỡng Core Web Vitals được đánh giá tại p75. Đối với mỗi chỉ số, giá trị thấp hơn thường tốt hơn.

| Chỉ số | Tốt (Good) | Cần cải thiện (Needs improvement) | Kém (Poor) |
| --- | ---: | ---: | ---: |
| LCP | ≤ 2,5 giây | > 2,5 đến 4,0 giây | > 4,0 giây |
| INP | ≤ 200 ms | > 200 đến 500 ms | > 500 ms |
| CLS | ≤ 0,10 | > 0,10 đến 0,25 | > 0,25 |

Giá trị đúng tại ranh giới thuộc nhóm tốt hơn: LCP 2,5 giây là Good; INP 200 ms là Good; CLS 0,10 là Good. Cần giữ đơn vị rõ ràng để tránh nhầm giây với mili giây.

### 2.1. LCP — Largest Contentful Paint

LCP đo thời gian hiển thị phần tử nội dung lớn nhất được quan sát trong vùng nhìn thấy ban đầu. Phần tử này có thể là ảnh lớn, poster video, ảnh nền được tải qua CSS hoặc khối văn bản lớn, tùy trang và viewport.

LCP thấp thường cần phối hợp các thành phần:

- Thời gian phản hồi máy chủ (TTFB).
- Thời điểm trình duyệt phát hiện tài nguyên LCP.
- Thời gian tải tài nguyên, đặc biệt là ảnh lớn.
- Thời gian giải mã ảnh và render nội dung.
- Tài nguyên chặn render, CSS và JavaScript.

LCP cao không đồng nghĩa mọi tài nguyên đều chậm. Cần xác định phần tử LCP thực tế và phân rã thời gian để tìm đúng nút thắt.

### 2.2. INP — Interaction to Next Paint

INP đo độ trễ tương tác trong suốt vòng đời trang. Một tương tác có thể gồm input delay, thời gian xử lý event handler và presentation delay trước khi trình duyệt vẽ khung hình tiếp theo.

INP phản ánh các thao tác như click, chạm hoặc nhập liệu. Giá trị INP của một lượt truy cập được xác định từ những tương tác đủ điều kiện trong lượt đó; cách chọn tương tác đại diện có xử lý các trường hợp nhiều tương tác. Sau đó, dữ liệu trải nghiệm được tổng hợp ở p75 theo phạm vi và thiết bị.

INP không giống FID (First Input Delay). INP đã thay thế FID làm Core Web Vital từ tháng 3 năm 2024. FID chỉ đo độ trễ đầu vào của tương tác đầu tiên, còn INP xem xét khả năng phản hồi xuyên suốt lượt truy cập.

Một lượt truy cập không có tương tác phù hợp có thể không có giá trị INP. Vì vậy, thiếu dữ liệu INP không tự động chứng minh trang phản hồi tốt hoặc xấu.

### 2.3. CLS — Cumulative Layout Shift

CLS đo tổng điểm dịch chuyển bố cục không mong muốn. Một layout shift xảy ra khi phần tử đang hiển thị đổi vị trí giữa các khung hình mà không xuất phát từ thao tác người dùng được xem là có chủ đích.

Các nguyên nhân thường gặp:

- Ảnh hoặc video không khai báo kích thước/aspect ratio.
- Quảng cáo hoặc embed được chèn vào mà không dành sẵn không gian.
- Font web tải muộn làm văn bản đổi kích thước hoặc xuống dòng.
- Banner, cookie notice hoặc nội dung động đẩy phần chính xuống.
- Component tải muộn làm thay đổi kích thước vùng hiển thị.

CLS được tính trong vòng đời trang bằng các session window; một cửa sổ gom các layout shift gần nhau, với khoảng cách và độ dài tối đa theo định nghĩa metric. Vì vậy, chỉ kiểm tra ảnh chụp đầu trang ngay sau load có thể bỏ sót dịch chuyển xảy ra sau đó.

## 3. Đọc p75 cho từng thiết bị và từng chỉ số

### 3.1. Không trộn đơn vị hoặc hướng tốt/xấu

- LCP dùng giây.
- INP dùng mili giây.
- CLS là điểm số không có đơn vị.
- Với cả ba, giá trị thấp hơn thường tốt hơn.

Không so sánh trực tiếp `2,4` của LCP với `180` của INP hoặc `0,08` của CLS. Mỗi chỉ số có thang đo và ngưỡng riêng.

### 3.2. Ví dụ bảng p75 mobile và desktop

Giả sử dữ liệu thực địa có p75 như sau:

| Thiết bị | LCP p75 | Đánh giá | INP p75 | Đánh giá | CLS p75 | Đánh giá |
| --- | ---: | --- | ---: | --- | ---: | --- |
| Mobile | 3,1 giây | Cần cải thiện | 520 ms | Kém | 0,08 | Tốt |
| Desktop | 2,3 giây | Tốt | 180 ms | Tốt | 0,12 | Cần cải thiện |

Diễn giải:

- Mobile cần ưu tiên LCP và INP. CLS đã ở mức tốt.
- Desktop có LCP và INP tốt, nhưng cần xử lý layout shift.
- Không thể kết luận toàn website “tốt” chỉ vì desktop đạt hai chỉ số.
- Không thể lấy trung bình mobile và desktop để che đi vấn đề INP mobile.

### 3.3. Đánh giá tổng thể CWV

Đối với một phạm vi URL và thiết bị, trải nghiệm đạt đánh giá CWV tốt khi cả ba chỉ số LCP, INP và CLS đều ở mức Good tại p75. Nếu một chỉ số ở mức Poor, phạm vi đó chưa đạt đánh giá tốt dù hai chỉ số còn lại tốt.

Khi báo cáo, vẫn nên hiển thị từng metric thay vì chỉ ghi “Pass/Fail”. Nhãn tổng hợp cho biết trạng thái nhưng không cho biết cần sửa LCP, INP hay CLS.

### 3.4. Đọc xu hướng thay vì một lần chụp

So sánh p75 theo các kỳ liên tiếp và ghi nhận:

- Ngày bắt đầu và kết thúc collection period.
- Thiết bị và nhóm URL.
- Phiên bản template hoặc đợt triển khai.
- Thay đổi CDN, ảnh, font, JavaScript hoặc API.
- Thay đổi về tỷ trọng traffic theo quốc gia hoặc loại thiết bị.

CrUX thường dùng cửa sổ dữ liệu trượt 28 ngày. Hai lần kiểm tra gần nhau có thể chia sẻ phần lớn trải nghiệm trong cửa sổ, nên không phải hai mẫu độc lập hoàn toàn. Đừng kết luận một deploy vừa thực hiện đã gây ra toàn bộ thay đổi nếu cửa sổ còn chứa dữ liệu trước deploy.

## 4. Phân biệt field data và lab data

### 4.1. Field data — dữ liệu thực địa

Field data được thu thập từ trải nghiệm thực tế của người dùng trong điều kiện thiết bị, mạng, vị trí và hành vi đa dạng. Chrome UX Report (CrUX) là nguồn field data phổ biến cho Core Web Vitals.

Field data hữu ích để:

- Đánh giá trải nghiệm thực tế của người dùng đủ điều kiện trong tập dữ liệu.
- Đọc p75 theo thiết bị.
- Theo dõi xu hướng theo collection period.
- Xác định nhóm URL hoặc origin đang gặp vấn đề.
- Đánh giá trạng thái CWV theo cách Google sử dụng dữ liệu thực địa.

CrUX không đại diện cho mọi người dùng hoặc toàn bộ traffic của website. Dữ liệu được tổng hợp từ người dùng Chrome đủ điều kiện và tuân theo các điều kiện thu thập/quyền riêng tư của CrUX.

### 4.2. Lab data — dữ liệu phòng thí nghiệm

Lab data được đo trong môi trường kiểm soát hoặc mô phỏng, ví dụ Lighthouse chạy trên cấu hình thiết bị/mạng giả lập.

Lab data hữu ích để:

- Tái lập và điều tra nguyên nhân kỹ thuật.
- So sánh trước/sau một thay đổi trong cùng điều kiện.
- Xem waterfall, tài nguyên chặn render, main-thread work và layout.
- Kiểm tra một URL khi không có field data.

Lab data không thay thế p75 field data. Một lần chạy Lighthouse không phải phân vị 75 của trải nghiệm thực tế và không chứng minh mọi người dùng đều có kết quả tương tự.

### 4.3. Kết hợp hai loại dữ liệu

| Tình huống | Field data | Lab data |
| --- | --- | --- |
| Xác định người dùng thực đang gặp vấn đề | Nguồn chính | Hỗ trợ tìm nguyên nhân |
| Tái lập lỗi sau deploy | Có thể chưa phản ánh ngay | Chạy nhiều lần trong điều kiện cố định |
| URL không có CrUX data | Có thể không khả dụng | Dùng để chẩn đoán, không gán nhãn field p75 |
| So sánh hiệu năng giữa các thị trường | Có thể phân tích nếu nguồn hỗ trợ đủ dữ liệu | Cần mô phỏng các điều kiện tương ứng |
| Đánh giá trạng thái CWV thực địa | Dùng field data | Không dùng lab score thay thế |

## 5. Nguồn dữ liệu và phạm vi báo cáo

Không phải công cụ nào cũng cung cấp cùng một cấp độ dữ liệu. Khi ghi p75, luôn ghi nguồn, phạm vi URL, thiết bị và khoảng thời gian.

### 5.1. Chrome UX Report (CrUX)

CrUX cung cấp dữ liệu trải nghiệm thực địa cho các trang/origin đủ điều kiện. Tùy công cụ và giao diện truy cập, dữ liệu có thể có ở cấp URL hoặc cấp origin, cùng các chiều form factor và khoảng thời gian.

CrUX không phải log truy cập của website và không phải bảng thống kê đầy đủ mọi pageview. Không dùng số URL có trong CrUX làm tổng số URL tồn tại trên website.

### 5.2. PageSpeed Insights

PageSpeed Insights có thể hiển thị:

- Field data từ CrUX nếu URL hoặc origin có dữ liệu phù hợp.
- Lab diagnostics từ Lighthouse.
- Thông tin phạm vi dữ liệu, chẳng hạn URL cụ thể hay origin, tùy trường hợp.

Đọc kỹ nhãn dữ liệu. Nếu URL không có field data nhưng công cụ hiển thị origin-level field data, không được gán p75 của origin thành p75 riêng của URL đó.

### 5.3. Search Console Core Web Vitals report

Báo cáo Core Web Vitals trong Search Console nhóm các URL có đặc điểm trải nghiệm tương tự và thể hiện tình trạng theo thiết bị. Đây là báo cáo theo nhóm URL, không phải danh sách đầy đủ mọi lần tải hoặc mọi URL riêng lẻ.

Dùng báo cáo để:

- Nhận diện nhóm URL có trạng thái Good, Needs improvement hoặc Poor.
- Xem xu hướng và nhóm vấn đề theo thiết bị.
- Chọn URL mẫu để kiểm tra sâu bằng PageSpeed Insights, Lighthouse hoặc công cụ khác.
- Theo dõi xác nhận sau khi sửa.

Một nhóm URL có thể đại diện nhiều trang cùng template. Cần kiểm tra mẫu URL và phạm vi nhóm trước khi quy kết lỗi cho toàn bộ URL.

### 5.4. CrUX API và dữ liệu BigQuery

CrUX API có thể trả dữ liệu tổng hợp cho origin hoặc URL với các metric và form factor được hỗ trợ. Dữ liệu có thể bao gồm percentile và phân phối histogram tùy endpoint/schema.

CrUX BigQuery phù hợp cho phân tích lịch sử hoặc tổng hợp ở cấp độ dataset được cung cấp. Cần hiểu đúng schema, chu kỳ xuất bản và phạm vi dữ liệu; không mặc định dataset có raw event hoặc số lượt truy cập chính xác của website.

### 5.5. Real User Monitoring (RUM) nội bộ

Website có thể thu thập Web Vitals từ người dùng thật bằng thư viện phù hợp và gửi về hệ thống analytics. RUM nội bộ giúp phân tích theo URL, template, thiết bị, quốc gia, phiên bản ứng dụng hoặc loại mạng theo nhu cầu.

Khi triển khai RUM:

- Xác định rõ mẫu số và cách lấy mẫu (sampling).
- Tách thiết bị, URL, template và thị trường.
- Ghi phiên bản deploy và thời điểm đo.
- Bảo vệ dữ liệu cá nhân, không gửi thông tin nhạy cảm.
- Không so sánh RUM nội bộ với CrUX như thể hai nguồn có cùng tập người dùng.
- Dùng định nghĩa metric và cách tính p75 nhất quán.

## 6. Kiểm tra độ đầy đủ của mẫu dữ liệu

Độ đầy đủ của mẫu không chỉ là số lượng bản ghi. Cần biết URL mục tiêu nào có field data, thiết bị nào có dữ liệu, dữ liệu ở cấp URL hay origin và những nhóm quan trọng nào đang bị bỏ trống.

### 6.1. Xác định danh mục URL kỳ vọng

Tạo tập URL cần theo dõi từ crawl website, CMS, sitemap đã kiểm tra hoặc danh sách landing page quan trọng. Gắn metadata:

- URL chuẩn.
- Page type và template.
- Thư mục hoặc nhóm nội dung.
- Thị trường/ngôn ngữ.
- Mức ưu tiên kinh doanh.
- Thiết bị mục tiêu nếu có khác biệt.

Đây là mẫu số để đo độ phủ dữ liệu. Không dùng riêng danh sách URL có CrUX làm mẫu số vì như vậy sẽ bỏ qua những URL không có dữ liệu.

### 6.2. Phân biệt các mức độ có dữ liệu

Với từng URL và từng thiết bị, phân loại:

1. **URL-level field data:** có dữ liệu thực địa gắn với chính URL.
2. **Origin-level fallback:** không có dữ liệu URL-level nhưng có dữ liệu của origin; chỉ dùng làm bối cảnh chung.
3. **No field data:** nguồn không cung cấp dữ liệu phù hợp cho URL/thiết bị trong phạm vi kiểm tra.
4. **Lab-only:** chỉ có kết quả kiểm tra phòng thí nghiệm, chưa có field data.
5. **Not checked / stale:** chưa kiểm tra hoặc dữ liệu quá cũ so với mục tiêu báo cáo.

Không gộp origin fallback vào URL-level coverage. Không gộp lab-only vào field data. Không gán “Good” cho no data.

### 6.3. Tính tỷ lệ độ phủ URL-level

\[
\text{URL-level coverage} =
\frac{\text{Số URL mục tiêu có field data URL-level}}
{\text{Tổng số URL mục tiêu cần theo dõi}}\times 100\%
\]

Có thể tính riêng cho mobile và desktop, cũng như cho từng metric nếu độ sẵn có khác nhau. Báo cáo thêm tỷ lệ origin fallback và no data để người đọc biết phần còn lại được đại diện ở cấp nào.

### 6.4. Ví dụ kiểm tra độ đầy đủ

Giả sử website có 400 URL quan trọng trong danh mục theo dõi. Khi kiểm tra mobile:

| Trạng thái dữ liệu | Số URL | Tỷ lệ trên 400 URL |
| --- | ---: | ---: |
| Có URL-level field data | 220 | 55% |
| Chỉ có origin-level fallback | 90 | 22,5% |
| Không có field data | 70 | 17,5% |
| Chưa kiểm tra hoặc dữ liệu quá cũ | 20 | 5% |
| **Tổng** | **400** | **100%** |

URL-level coverage mobile là 55%. Có thể báo thêm 22,5% URL có bối cảnh origin-level, nhưng không được cộng cả hai rồi gọi là URL-level coverage 77,5%. Desktop cần tính riêng theo cùng danh mục URL và cùng quy tắc phân loại.

### 6.5. Kiểm tra độ phủ theo metric

Một URL có thể có LCP và CLS nhưng không có INP field data phù hợp. Vì vậy, độ phủ nên theo dõi riêng từng metric khi nguồn cung cấp trạng thái khác nhau:

- URL có LCP p75 theo mobile/desktop.
- URL có INP p75 theo mobile/desktop.
- URL có CLS p75 theo mobile/desktop.
- URL chỉ có origin-level data.
- URL không có field data.

Không suy ra một metric bị thiếu từ hai metric còn lại. Nếu INP không có dữ liệu, hãy ghi “không có dữ liệu INP” và dùng lab/RUM để điều tra tương tác nếu cần.

### 6.6. Không suy diễn số lượng mẫu khi nguồn không cung cấp

Một số giao diện hoặc API cung cấp p75 và histogram nhưng không hiển thị số lượt truy cập thô chính xác. Không tự ước lượng sample size từ p75 hoặc histogram đã tổng hợp. Nếu nguồn không cung cấp số lượng quan sát, hãy báo “không được nguồn cung cấp” và dùng các chỉ báo độ phủ có thể kiểm chứng như số URL có dữ liệu, cấp độ URL/origin, thiết bị và collection period.

Với RUM nội bộ, nếu có sample count, hãy ghi rõ số quan sát hợp lệ, cách lấy mẫu, tỷ lệ loại bỏ dữ liệu và số URL được đại diện. Một lượng event lớn trên vài URL không đồng nghĩa toàn bộ website có mẫu đầy đủ.

## 7. Đánh giá tính đại diện của dữ liệu

Ngay cả khi có dữ liệu, mẫu có thể thiên lệch về một số URL, thiết bị hoặc nhóm người dùng. Cần xem dữ liệu có phản ánh các phần quan trọng của website hay không.

### 7.1. Độ phủ theo loại trang và template

Kiểm tra các nhóm:

- Trang chủ và landing page chính.
- Trang danh mục/hub.
- Trang sản phẩm/dịch vụ.
- Bài viết và tài liệu.
- Trang địa phương hoặc chi nhánh.
- Template mới triển khai.

Nếu một template quan trọng không có URL-level field data, không nên suy luận từ template khác. Dùng origin-level data làm bối cảnh và lab/RUM trên URL mẫu để tìm vấn đề kỹ thuật.

### 7.2. Độ phủ theo thiết bị

Mobile và desktop phải có bảng độ phủ riêng. Nếu mobile có dữ liệu cho phần lớn URL còn desktop chỉ có một phần nhỏ, không thể coi desktop no data là Good hoặc lấy số mobile thay thế.

Ngoài form factor, có thể kiểm tra viewport, loại thiết bị, mạng hoặc quốc gia bằng RUM nội bộ nếu có cơ sở và quyền thu thập phù hợp. Không giả định CrUX cung cấp mọi chiều phân tích mà hệ thống analytics nội bộ có.

### 7.3. Độ phủ theo thị trường và địa lý

Người dùng ở các thị trường có thể gặp độ trễ mạng, CDN và máy chủ khác nhau. Nếu nguồn field data không cung cấp phân đoạn địa lý cần thiết, có thể dùng RUM nội bộ hoặc lab mô phỏng để bổ sung; phải ghi rõ đó là nguồn khác.

### 7.4. Khoảng thời gian và độ mới dữ liệu

Ghi rõ collection period, ngày truy xuất và ngày triển khai. Dữ liệu cửa sổ 28 ngày có độ trễ và làm mượt biến động ngắn hạn. Một sự cố kéo dài vài giờ có thể chưa thể hiện rõ trong p75 CrUX ngay lập tức.

Không so sánh hai báo cáo có collection period khác nhau như thể chúng là snapshot đồng thời. Không so sánh dữ liệu trước deploy với dữ liệu sau deploy khi cửa sổ thời gian chồng lấn lớn mà không ghi chú.

### 7.5. Kiểm tra tính nhất quán của URL

Trước khi tổng hợp:

- Chuẩn hóa host, giao thức và đường dẫn.
- Phân biệt URL canonical với biến thể query parameter.
- Kiểm tra redirect và canonical.
- Ánh xạ URL vào đúng template/page type.
- Không đếm một URL nhiều lần chỉ vì có nhiều nguồn dữ liệu.
- Giữ lại URL quan trọng thiếu dữ liệu trong mẫu số độ phủ.

## 8. Quy trình đọc báo cáo LCP, INP và CLS

### Bước 1: Xác định phạm vi báo cáo

Ghi nguồn (Search Console, PageSpeed Insights, CrUX API, BigQuery hoặc RUM), URL hay origin, thiết bị, collection period và thời điểm lấy dữ liệu.

### Bước 2: Kiểm tra dữ liệu có tồn tại

Phân biệt URL-level field data, origin-level fallback, lab-only, no data và dữ liệu cũ. Không bắt đầu phân tích ngưỡng trước khi biết dữ liệu đang đại diện cho phạm vi nào.

### Bước 3: Đọc p75 riêng cho từng metric và thiết bị

Đối chiếu LCP, INP và CLS với ngưỡng Good/Needs improvement/Poor. Giữ đúng đơn vị. Không thay p75 bằng average hoặc một lần chạy Lighthouse.

### Bước 4: Xác định metric gây trạng thái tổng thể

Nếu mobile có INP Poor nhưng LCP và CLS Good, ưu tiên điều tra khả năng phản hồi trên mobile. Không dành toàn bộ nguồn lực tối ưu ảnh nếu LCP vốn đã tốt và nút thắt là JavaScript xử lý tương tác.

### Bước 5: Kiểm tra độ phủ và tính đại diện

Đếm URL mục tiêu có dữ liệu theo thiết bị, template, loại trang và metric. Ghi riêng origin fallback, no data và lab-only. Kiểm tra các URL kinh doanh quan trọng có được đại diện không.

### Bước 6: Chọn URL mẫu và chẩn đoán kỹ thuật

Với LCP, xem phần tử LCP, TTFB, discovery, tải ảnh, CSS và JavaScript. Với INP, xem long tasks, event handlers, main-thread work và presentation delay. Với CLS, xác định phần tử dịch chuyển, kích thước media, font và vùng quảng cáo/nhúng.

### Bước 7: So sánh theo kỳ và deploy

Đối chiếu collection period, phiên bản template, thay đổi tài nguyên và tỷ trọng thiết bị. Phân biệt biến động thật với thay đổi mẫu hoặc thay đổi phạm vi URL.

### Bước 8: Ghi kết luận và giới hạn

Kết luận cần ghi metric, p75, thiết bị, phạm vi dữ liệu, collection period, độ phủ và giới hạn. Nếu dữ liệu thiếu, ghi rõ điều chưa thể kết luận và phương pháp bổ sung.

## 9. Ví dụ tổng hợp: đọc metric và độ đầy đủ mẫu

Tình huống giả định: một website có 500 URL mục tiêu trong 3 template chính. Báo cáo field data cho thấy:

### 9.1. Kết quả p75 theo thiết bị

| Metric | Mobile p75 | Mobile status | Desktop p75 | Desktop status |
| --- | ---: | --- | ---: | --- |
| LCP | 2,9 giây | Cần cải thiện | 2,2 giây | Tốt |
| INP | 240 ms | Cần cải thiện | 170 ms | Tốt |
| CLS | 0,07 | Tốt | 0,08 | Tốt |

Diễn giải: mobile có hai chỉ số cần cải thiện, desktop đạt cả ba. Cần ưu tiên điều tra LCP và INP mobile; không thể dùng desktop tốt để kết luận toàn website đã đạt CWV trên mobile.

### 9.2. Độ phủ URL-level

| Thiết bị | URL có field data | URL chỉ có origin fallback | URL không có field data | URL mục tiêu |
| --- | ---: | ---: | ---: | ---: |
| Mobile | 310 | 110 | 80 | 500 |
| Desktop | 240 | 140 | 120 | 500 |

URL-level coverage mobile là 62%; desktop là 48%. Hai tỷ lệ này không cho biết mọi URL trong phần có dữ liệu đều có cùng hiệu năng. Cần xem tiếp theo template và nhóm URL.

### 9.3. Phân đoạn theo template

| Template | URL mục tiêu | Mobile URL-level data | Desktop URL-level data |
| --- | ---: | ---: | ---: |
| Product | 250 | 210 | 170 |
| Category | 100 | 70 | 45 |
| Article | 150 | 30 | 25 |

Template bài viết có độ phủ thấp hơn. Không nên kết luận bài viết có CWV tốt chỉ vì các URL sản phẩm và danh mục có dữ liệu. Chọn URL bài viết quan trọng để chạy lab test, triển khai RUM nếu phù hợp và tiếp tục theo dõi field data.

### 9.4. Kết luận báo cáo mẫu

“Trong collection period được ghi nhận, p75 mobile cho thấy LCP 2,9 giây và INP 240 ms ở mức cần cải thiện; CLS 0,07 ở mức tốt. Desktop đạt Good ở cả ba metric. URL-level field data bao phủ 62% danh mục mục tiêu trên mobile và 48% trên desktop; các URL còn lại được tách thành origin fallback hoặc no data. Template Article có độ phủ URL-level thấp nên chưa đủ căn cứ kết luận trạng thái field CWV của toàn bộ nhóm. Ưu tiên điều tra LCP/INP mobile ở URL đại diện và bổ sung kiểm tra cho nhóm Article.”

## 10. Những lỗi diễn giải thường gặp

- **Dùng average thay cho p75:** che khuất phần trải nghiệm chậm hơn.
- **Gộp mobile và desktop:** bỏ qua khác biệt về thiết bị và mạng.
- **Coi p75 là tỷ lệ URL đạt chuẩn:** p75 là phân vị của phân phối trải nghiệm trong phạm vi dữ liệu.
- **Coi no data là Good:** thiếu dữ liệu không phải kết quả đạt chuẩn.
- **Dùng origin p75 làm URL p75:** nhầm cấp độ dữ liệu.
- **Cộng origin fallback vào URL-level coverage:** làm độ phủ URL bị phóng đại.
- **Dùng một lần Lighthouse để kết luận field p75:** lab và field đo trong điều kiện khác nhau.
- **Cho rằng CrUX đại diện mọi traffic:** CrUX có điều kiện thu thập và không phải analytics toàn website.
- **Tự suy ra sample count từ histogram hoặc percentile:** nguồn có thể không cung cấp số lượt quan sát thô.
- **Bỏ qua INP không có dữ liệu:** không có INP không chứng minh tương tác nhanh.
- **Đọc một metric riêng lẻ rồi kết luận CWV đạt:** cần cả LCP, INP và CLS ở mức Good trong phạm vi đánh giá.
- **Không ghi collection period:** bỏ qua độ trễ và cửa sổ 28 ngày trượt.
- **So sánh các kỳ chồng lấn như mẫu độc lập:** phóng đại mức chắc chắn của thay đổi.
- **Chỉ kiểm tra URL có dữ liệu:** bỏ sót template và trang quan trọng không được đại diện.
- **Sửa sai thành phần:** tối ưu ảnh khi INP là vấn đề chính hoặc giảm JavaScript khi CLS do quảng cáo chèn muộn.

## 11. Checklist nghiệm thu báo cáo CWV

### Phạm vi và dữ liệu

- [ ] Ghi nguồn dữ liệu, collection period và ngày truy xuất.
- [ ] Xác định dữ liệu ở cấp URL hay origin.
- [ ] Tách mobile/phone và desktop theo khả năng nguồn hỗ trợ.
- [ ] Phân biệt field data, lab data và RUM nội bộ.
- [ ] Không coi CrUX là toàn bộ traffic website.

### Metric và p75

- [ ] Đọc LCP p75 bằng giây và so với ngưỡng 2,5/4,0 giây.
- [ ] Đọc INP p75 bằng mili giây và so với ngưỡng 200/500 ms.
- [ ] Đọc CLS p75 và so với ngưỡng 0,10/0,25.
- [ ] Không dùng average hoặc trộn p75 giữa thiết bị.
- [ ] Đánh giá tổng thể chỉ khi cả ba metric được xem xét.

### Độ đầy đủ và tính đại diện

- [ ] Có danh mục URL mục tiêu làm mẫu số.
- [ ] Tính URL-level coverage riêng theo thiết bị.
- [ ] Ghi riêng origin fallback, no data, lab-only và stale/not checked.
- [ ] Kiểm tra độ phủ theo template, loại trang và thị trường phù hợp.
- [ ] Không tự tạo sample count nếu nguồn không cung cấp.
- [ ] Giữ URL quan trọng thiếu dữ liệu trong mẫu số theo dõi.

### Chẩn đoán và hành động

- [ ] Chọn URL mẫu đại diện cho từng nhóm có vấn đề.
- [ ] Điều tra đúng nguyên nhân LCP, INP hoặc CLS.
- [ ] Đối chiếu ngày deploy và collection period.
- [ ] Ghi rõ giới hạn dữ liệu và điều chưa thể kết luận.
- [ ] Theo dõi lại field data sau thay đổi và không kỳ vọng cửa sổ 28 ngày cập nhật tức thì.

## Kết luận

Đọc Core Web Vitals đúng cách cần lấy p75 riêng theo thiết bị cho LCP, INP và CLS; đối chiếu từng giá trị với ngưỡng Good, Needs improvement và Poor; rồi kiểm tra dữ liệu có thực sự đại diện cho danh mục URL cần theo dõi hay không. Hãy phân biệt field với lab, URL-level với origin-level, có dữ liệu với không có dữ liệu và ghi rõ collection period. Khi báo cáo cả kết quả metric lẫn độ phủ mẫu, nhóm SEO có thể ưu tiên đúng template và thiết bị cần cải thiện mà không biến dữ liệu thiếu thành kết luận hiệu năng tốt.
