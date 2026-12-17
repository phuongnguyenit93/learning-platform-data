# Phân biệt kết quả trong phòng thử nghiệm với dữ liệu người dùng thực tế ở cấp URL và origin

Khi đánh giá tốc độ website, bạn có thể thấy cùng một trang đạt điểm Lighthouse rất cao nhưng dữ liệu Core Web Vitals của người dùng thực tế lại ở mức cần cải thiện. Cũng có trường hợp một URL không có dữ liệu người dùng riêng, trong khi công cụ vẫn hiển thị số liệu tổng hợp của toàn origin. Những kết quả này không nhất thiết mâu thuẫn: chúng được thu thập theo cách khác nhau, ở phạm vi khác nhau và trả lời những câu hỏi khác nhau.

**Dữ liệu phòng thử nghiệm (lab data)** được tạo trong một lần kiểm tra có kiểm soát, chẳng hạn Lighthouse chạy trên thiết bị và mạng mô phỏng. **Dữ liệu thực tế (field data)** được tổng hợp từ trải nghiệm của người dùng đủ điều kiện khi truy cập website, phổ biến qua Chrome UX Report (CrUX). Field data có thể được cung cấp cho một URL cụ thể hoặc cho toàn origin. Khi URL không có đủ dữ liệu riêng, công cụ có thể chỉ hiển thị dữ liệu ở cấp origin.

Muốn chẩn đoán đúng, cần đọc rõ nguồn dữ liệu, phạm vi URL/origin, thiết bị, khoảng thời gian và phân vị thống kê. Không nên dùng điểm Lighthouse để thay thế trải nghiệm thực tế, cũng không nên lấy số liệu origin rồi kết luận mọi URL trên website đều có cùng hiệu suất.

## 1. Lab data và field data đo điều gì?

### 1.1. Dữ liệu phòng thử nghiệm (lab data)

Lab data được thu thập bằng một bài kiểm tra chạy trong môi trường xác định. Ví dụ, Lighthouse tải một URL trong trình duyệt tự động với cấu hình thiết bị, CPU và mạng mô phỏng, sau đó ghi nhận các chỉ số và cơ hội tối ưu.

Đặc điểm:

- Đo một lần tải trang trong điều kiện kiểm thử cụ thể.
- Có thể kiểm soát thiết bị mô phỏng, tốc độ mạng, CPU và trạng thái cache.
- Dễ lặp lại để so sánh trước và sau một thay đổi.
- Cung cấp chẩn đoán kỹ thuật như tài nguyên chặn hiển thị, JavaScript dài, ảnh lớn và CSS không dùng.
- Kết quả có thể thay đổi giữa các lần chạy do máy kiểm thử, mạng, máy chủ, quảng cáo hoặc tài nguyên bên thứ ba.

Lab data phù hợp để tìm nguyên nhân và kiểm tra tác động của một thay đổi. Nó không mô tả đầy đủ mọi thiết bị, mạng, vị trí, hành vi và điều kiện mà người dùng thực tế gặp phải.

### 1.2. Dữ liệu người dùng thực tế (field data)

Field data phản ánh trải nghiệm tải trang và tương tác được ghi nhận từ người dùng thực tế trong các điều kiện sử dụng khác nhau. Với hệ sinh thái Google, nguồn thường được nhắc đến là Chrome UX Report (CrUX), tập dữ liệu tổng hợp từ những lượt truy cập Chrome đáp ứng điều kiện thu thập.

Đặc điểm:

- Phản ánh thiết bị, mạng, vị trí và hành vi của người dùng thực tế trong tập dữ liệu.
- Tổng hợp nhiều lượt truy cập trong một khoảng thời gian, thay vì một lần chạy đơn lẻ.
- Có thể khác nhau theo URL, origin và loại thiết bị.
- Thường được xem ở phân vị thứ 75 (p75) khi đánh giá Core Web Vitals.
- Có độ trễ vì cần thu thập và tổng hợp dữ liệu; đây không phải bảng đo thời gian thực.

Field data hữu ích để biết người dùng có thực sự trải nghiệm trang tốt hay không. Nó không phải bản ghi của tất cả người truy cập: dữ liệu phụ thuộc điều kiện tham gia CrUX và có thể không có cho URL hoặc website có lượng truy cập phù hợp chưa đủ.

### 1.3. So sánh nhanh

| Tiêu chí | Lab data | Field data |
|---|---|---|
| Nguồn | Bài kiểm tra mô phỏng như Lighthouse | Trải nghiệm người dùng thực tế, ví dụ CrUX |
| Phạm vi | Một URL trong một lần chạy | URL hoặc origin trong tập dữ liệu và khoảng thời gian |
| Điều kiện | Được thiết lập và mô phỏng | Thiết bị, mạng và hành vi thực tế đa dạng |
| Khả năng lặp lại | Cao hơn nếu giữ nguyên cấu hình | Không thể tái tạo chính xác từng tập người dùng |
| Mục tiêu | Tìm nguyên nhân kỹ thuật và thử giải pháp | Đánh giá trải nghiệm thực tế ở quy mô người dùng |
| Thời gian | Kết quả của lần chạy | Dữ liệu tổng hợp theo cửa sổ thời gian |
| Điểm số | Có thể có Lighthouse Performance Score | Thường thể hiện phân bố chỉ số và trạng thái Core Web Vitals |

Hai loại dữ liệu bổ sung cho nhau. Lab giúp trả lời “điều gì đang làm trang chậm trong môi trường kiểm thử?”, field giúp trả lời “người dùng thực tế đang trải nghiệm ra sao?”.

## 2. Các chỉ số thường gặp trong lab và field data

### 2.1. Core Web Vitals

Core Web Vitals hiện tập trung vào ba chỉ số:

| Chỉ số | Đo lường | Mức tốt | Cần cải thiện | Kém |
|---|---|---:|---:|---:|
| LCP (Largest Contentful Paint) | Thời gian hiển thị phần tử nội dung lớn nhất trong viewport | ≤ 2,5 giây | > 2,5 đến 4 giây | > 4 giây |
| INP (Interaction to Next Paint) | Độ trễ phản hồi của các tương tác người dùng | ≤ 200 ms | > 200 đến 500 ms | > 500 ms |
| CLS (Cumulative Layout Shift) | Mức độ dịch chuyển bố cục ngoài dự kiến | ≤ 0,1 | > 0,1 đến 0,25 | > 0,25 |

Đánh giá Core Web Vitals dùng phân vị thứ 75 của các lượt truy cập đủ điều kiện. Để đạt trạng thái tốt, cả ba chỉ số phải nằm trong ngưỡng tốt ở p75 cho phạm vi được đánh giá.

### 2.2. Lab không đo mọi chỉ số theo cách field đo

Lighthouse có thể đo LCP và CLS trong lần chạy lab. Với khả năng phản hồi, Lighthouse thường cung cấp Total Blocking Time (TBT) như một chỉ số chẩn đoán trong lab. TBT có liên quan đến tình trạng main thread bị chặn, nhưng không phải INP và không thể thay thế INP của người dùng thực tế.

INP cần tương tác thực tế trong các lượt truy cập đủ điều kiện. Một lần chạy Lighthouse tự động có thể không tái tạo được đầy đủ các tương tác, thiết bị đầu vào và hành vi người dùng ngoài đời.

### 2.3. Các chỉ số bổ trợ

Ngoài Core Web Vitals, có thể xem:

- **FCP (First Contentful Paint):** thời điểm nội dung đầu tiên được vẽ.
- **TTFB (Time to First Byte):** thời gian từ lúc bắt đầu request đến byte phản hồi đầu tiên.
- **TBT (Total Blocking Time):** tổng thời gian main thread bị chặn bởi các task dài trong khoảng đo của lab.
- **Speed Index:** mức độ nội dung hiển thị theo thời gian trong bài kiểm tra lab.

Các chỉ số này giúp chẩn đoán, nhưng không thay thế bộ ba Core Web Vitals trong đánh giá trải nghiệm.

### 2.4. FID đã được thay thế bởi INP

First Input Delay (FID) từng là chỉ số Core Web Vitals để đo độ trễ của tương tác đầu tiên. INP đã thay thế FID từ tháng 3 năm 2024 vì đánh giá rộng hơn độ phản hồi trong suốt thời gian người dùng tương tác với trang. Khi đọc báo cáo cũ, cần chú ý giai đoạn dữ liệu và bộ chỉ số được sử dụng.

## 3. Hiểu phân vị p75 và cửa sổ dữ liệu field

Field data thường không dùng trung bình cộng để quyết định trạng thái Core Web Vitals. Thay vào đó, p75 giúp đánh giá phần lớn trải nghiệm người dùng mà vẫn phản ánh những lượt truy cập chậm hơn mức điển hình.

### 3.1. p75 nghĩa là gì?

Giả sử có 100 lượt truy cập và các giá trị LCP được sắp xếp từ thấp đến cao. p75 là giá trị mà khoảng 75% lượt truy cập có kết quả bằng hoặc thấp hơn giá trị đó, còn khoảng 25% có kết quả cao hơn.

Ví dụ minh họa:

| Chỉ số | Giá trị p75 | Đánh giá |
|---|---:|---|
| LCP | 2,3 giây | Tốt |
| INP | 240 ms | Cần cải thiện |
| CLS | 0,08 | Tốt |

Trong ví dụ, trang chưa đạt trạng thái tốt cho Core Web Vitals vì INP ở p75 vượt 200 ms, dù LCP và CLS đều tốt.

### 3.2. Vì sao không chỉ nhìn giá trị trung bình?

Trung bình có thể che khuất nhóm người dùng có trải nghiệm kém. Ví dụ, nhiều lượt truy cập nhanh trên desktop có thể kéo trung bình xuống, trong khi người dùng di động với thiết bị yếu vẫn gặp LCP hoặc INP cao. p75 giúp nhìn rõ hơn phần trải nghiệm chậm trong tập dữ liệu.

### 3.3. CrUX dùng cửa sổ dữ liệu tổng hợp

CrUX thường cung cấp dữ liệu theo cửa sổ 28 ngày cuốn chiếu. Mỗi ngày dữ liệu mới được bổ sung và phần cũ dần rời khỏi cửa sổ. Vì vậy:

- Thay đổi hôm nay không nhất thiết xuất hiện ngay trong field data.
- Báo cáo có thể tiếp tục phản ánh một phần trải nghiệm trước khi triển khai.
- Khi so sánh, cần ghi ngày truy xuất và khoảng dữ liệu.
- Không nên kết luận một thay đổi thất bại chỉ sau vài giờ hoặc một ngày.

### 3.4. Phân tách theo thiết bị

Trải nghiệm mobile và desktop có thể khác nhau đáng kể. Mobile thường có CPU, bộ nhớ và kết nối mạng khác desktop; bố cục cũng có thể tải tài nguyên và kích hoạt tương tác khác nhau.

Khi đọc field data, hãy kiểm tra đúng nhóm thiết bị. Không lấy dữ liệu desktop tốt để kết luận mobile cũng tốt. Nếu công cụ có nhóm thiết bị riêng, so sánh từng nhóm trước khi tổng hợp nhận định.

## 4. Phân biệt dữ liệu cấp URL và cấp origin

Một trong những nguyên nhân gây hiểu nhầm là công cụ có thể hiển thị dữ liệu ở hai phạm vi khác nhau.

### 4.1. URL-level data

URL-level data là dữ liệu gắn với một URL cụ thể, ví dụ:

```text
https://www.example.com/san-pham/may-loc-a100/
```

Dữ liệu này phản ánh các lượt truy cập đủ điều kiện đến URL đó trong tập dữ liệu. Nó hữu ích khi cần đánh giá một landing page, trang sản phẩm hoặc template cụ thể.

Tuy nhiên, không phải URL nào cũng có field data riêng. Một URL mới, ít truy cập hoặc không có đủ dữ liệu đủ điều kiện có thể không xuất hiện trong báo cáo URL-level.

### 4.2. Origin-level data

Origin là tổ hợp giao thức, hostname và cổng. Ví dụ:

```text
https://www.example.com
```

Origin-level data tổng hợp dữ liệu ở phạm vi origin đó, bao gồm trải nghiệm trên nhiều URL thuộc cùng origin trong tập dữ liệu. Nó giúp đánh giá bức tranh tổng thể khi URL cụ thể không có đủ dữ liệu.

Các origin sau là những phạm vi khác nhau:

```text
http://www.example.com
https://www.example.com
https://example.com
https://shop.example.com
https://www.example.com:8443
```

Khác giao thức, hostname hoặc cổng có thể tạo origin khác. Không nên mặc định dữ liệu của `shop.example.com` đại diện cho `www.example.com`, hoặc dữ liệu HTTP đại diện cho HTTPS.

### 4.3. So sánh URL-level và origin-level

| Tiêu chí | URL-level | Origin-level |
|---|---|---|
| Phạm vi | Một URL cụ thể | Nhiều URL trong cùng origin |
| Độ chi tiết | Cao hơn cho trang cần điều tra | Tổng quan ở cấp website/origin |
| Điều kiện dữ liệu | Cần dữ liệu đủ điều kiện cho URL | Có thể có dữ liệu tổng hợp dù URL riêng thiếu dữ liệu |
| Dùng để | Chẩn đoán trang/landing page cụ thể | Hiểu sức khỏe hiệu suất chung của origin |
| Rủi ro diễn giải | Mẫu nhỏ hoặc thiếu dữ liệu | Trang nhiều traffic có thể ảnh hưởng lớn đến kết quả tổng hợp |

### 4.4. Không dùng origin data để khẳng định mọi URL đều có cùng hiệu suất

Một website có thể có trang chủ nhanh, trang sản phẩm trung bình và trang tìm kiếm nội bộ rất chậm. Origin data gộp các trải nghiệm trong cùng phạm vi nên không cho biết chính xác từng URL đang hoạt động ra sao.

Nếu một URL không có dữ liệu riêng nhưng công cụ hiển thị dữ liệu origin, hãy ghi rõ đó là dữ liệu cấp origin. Không gắn nhãn hoặc báo cáo nó như số đo của URL cụ thể.

### 4.5. Vì sao URL có thể không có field data riêng?

Một số nguyên nhân:

- URL có lượng truy cập đủ điều kiện quá thấp trong cửa sổ dữ liệu.
- URL mới xuất bản hoặc mới thay đổi cấu trúc.
- URL có tính chất riêng tư, bị giới hạn truy cập hoặc không đủ điều kiện thu thập.
- Dữ liệu không đáp ứng điều kiện công bố của tập dữ liệu.
- URL có nhiều biến thể và lưu lượng bị phân tán giữa các địa chỉ.

Không có một ngưỡng số lượt truy cập công khai đơn giản để áp dụng cho mọi URL. Nếu dữ liệu URL-level không có, hãy dùng dữ liệu origin như ngữ cảnh tổng quan và kiểm tra trang bằng lab test, log hoặc dữ liệu nội bộ.

## 5. Đọc dữ liệu trong PageSpeed Insights

PageSpeed Insights (PSI) kết hợp dữ liệu phòng thử nghiệm từ Lighthouse với dữ liệu field từ CrUX khi có sẵn.

### 5.1. Hai phần dữ liệu trả lời hai câu hỏi khác nhau

- **Discover what your real users are experiencing:** phần field data, nếu có, phản ánh trải nghiệm người dùng thực tế.
- **Diagnose performance issues:** phần lab data từ Lighthouse giúp kiểm tra một lần tải và đưa ra chẩn đoán kỹ thuật.

Không nên nhìn điểm Performance Score rồi coi đó là điểm Core Web Vitals thực tế. Điểm Lighthouse được tính từ các chỉ số lab và trọng số của phiên bản Lighthouse; field data có cách tổng hợp riêng.

### 5.2. Kiểm tra phạm vi dữ liệu PSI đang hiển thị

Khi mở một URL trong PSI:

1. Xem có phần dữ liệu người dùng thực tế hay không.
2. Kiểm tra dữ liệu đang thuộc URL cụ thể hay được cung cấp ở cấp origin.
3. Ghi lại nhóm thiết bị được chọn.
4. Xem trạng thái LCP, INP và CLS, đặc biệt phân vị p75 nếu được hiển thị.
5. Đọc riêng kết quả Lighthouse lab bên dưới.
6. Không so sánh hai giá trị nếu khác phạm vi, thiết bị hoặc thời điểm mà không ghi chú.

Nếu PSI không có dữ liệu URL cụ thể, giao diện có thể cung cấp dữ liệu origin khi có sẵn. Hãy đọc nhãn phạm vi trên giao diện trước khi dùng số liệu trong báo cáo.

### 5.3. Một lần chạy PSI không đại diện cho mọi người dùng

Lab test của PSI có thể mô phỏng thiết bị và mạng di động. Một lần chạy vẫn là một mẫu trong môi trường kiểm thử. Kết quả có thể thay đổi do:

- Tải máy chủ và CDN tại thời điểm chạy.
- Cache trình duyệt và cache CDN.
- Quảng cáo hoặc script bên thứ ba.
- Dữ liệu động và nội dung cá nhân hóa.
- Tài nguyên được tải theo vị trí hoặc consent.
- Biến động của môi trường chạy kiểm thử.

Hãy chạy nhiều lần trong điều kiện tương đương và xem xu hướng, thay vì phản ứng với một điểm số đơn lẻ.

## 6. Đọc báo cáo Core Web Vitals trong Search Console

Search Console cung cấp báo cáo Core Web Vitals dựa trên dữ liệu field từ CrUX cho các URL thuộc property. Báo cáo thường nhóm những URL có vấn đề hoặc đặc điểm trải nghiệm tương tự, thay vì liệt kê và phân tích chi tiết mọi URL độc lập.

### 6.1. Báo cáo URL theo nhóm

Một nhóm URL có thể cùng dùng template sản phẩm hoặc danh mục và có hành vi hiệu suất tương tự. Khi nhóm được phân loại là Poor hoặc Needs improvement, hãy xem các URL mẫu để tìm template, tài nguyên hoặc thành phần chung.

Không nên giả định tất cả URL trong nhóm có giá trị đo giống hệt nhau. Nhóm giúp khoanh vùng vấn đề; cần kiểm tra mẫu đại diện và URL quan trọng để tìm nguyên nhân.

### 6.2. Trạng thái Good, Needs improvement và Poor

Trạng thái dựa trên các ngưỡng Core Web Vitals ở p75. Một URL hoặc nhóm URL cần đáp ứng ngưỡng tốt cho các chỉ số liên quan để được xếp trạng thái Good.

Khi đọc báo cáo:

- Xem riêng LCP, INP và CLS.
- Xem loại thiết bị.
- Xem nhóm URL bị ảnh hưởng.
- Kiểm tra xu hướng theo thời gian.
- Chọn URL mẫu để kiểm tra bằng PSI hoặc công cụ lab.

### 6.3. Báo cáo có độ trễ

Field data được tổng hợp theo cửa sổ thời gian nên thay đổi trong Search Console không xuất hiện ngay sau khi triển khai. Sau khi sửa, cần chờ dữ liệu mới tích lũy và báo cáo cập nhật. Nếu báo cáo có chức năng xác thực sửa lỗi, hãy hiểu rằng xác thực và cập nhật field data là các bước có thể mất thời gian.

## 7. Vì sao lab và field data có thể khác nhau?

Chênh lệch giữa hai nguồn dữ liệu là điều thường gặp. Hãy tìm yếu tố tạo ra khác biệt thay vì cố làm cho hai kết quả giống nhau.

### 7.1. Thiết bị và năng lực CPU

Lab có thể chạy trên thiết bị mô phỏng với cấu hình cố định. Người dùng thực tế sử dụng nhiều loại điện thoại, máy tính và CPU khác nhau. Một bundle JavaScript có thể hoạt động nhanh trên máy kiểm thử nhưng mất nhiều thời gian parse và thực thi trên điện thoại cấu hình thấp.

### 7.2. Mạng và vị trí địa lý

Mạng mô phỏng không thể đại diện mọi nhà mạng, Wi-Fi, độ trễ và mất gói. Người dùng ở xa origin hoặc CDN edge có thể gặp TTFB và thời gian tải khác với lab chạy gần máy chủ.

### 7.3. Cache và lượt truy cập đầu/cuối

Lab có thể chạy với cache lạnh hoặc nóng tùy cấu hình. Người dùng thực tế có thể đã cache một số tài nguyên, nhưng cũng có thể lần đầu truy cập từ thiết bị mới. Cache CDN, service worker và cache trình duyệt làm trải nghiệm khác nhau.

### 7.4. Nội dung động và bên thứ ba

Quảng cáo, chat widget, analytics, A/B testing, video nhúng, consent manager và script bên thứ ba có thể tải khác nhau theo người dùng. Một lần lab không nhất thiết kích hoạt cùng nội dung như mọi lượt truy cập thực tế.

### 7.5. Tương tác thực tế

INP phụ thuộc tương tác của người dùng trong suốt phiên truy cập. Lab có thể không thực hiện các chuỗi thao tác giống người dùng thực, vì vậy TBT hoặc các kết quả lab khác không thay thế INP field.

### 7.6. Phân phối người dùng và mẫu dữ liệu

Field data phản ánh tập người dùng đủ điều kiện trong CrUX, không phải tất cả người truy cập. Nếu phần lớn người dùng thực tế đến từ thiết bị hoặc khu vực khác với cấu hình lab, kết quả tổng hợp có thể lệch đáng kể.

### 7.7. URL-level và origin-level bị so sánh nhầm

Một bên có thể là lab test của một URL cụ thể, bên còn lại là field data tổng hợp toàn origin. Hai kết quả khác nhau là hợp lý vì chúng không đo cùng phạm vi. Trước khi so sánh, hãy xác nhận URL, origin, thiết bị và khoảng thời gian.

## 8. Quy trình phân tích từ origin xuống URL

Khi origin data xấu, cần tìm nhóm trang gây ảnh hưởng. Khi một URL quan trọng xấu nhưng origin tốt, cần điều tra riêng URL đó.

### 8.1. Bắt đầu bằng phạm vi và nguồn dữ liệu

Ghi lại:

- URL chính xác và origin tương ứng.
- Dữ liệu là lab hay field.
- Field data là URL-level hay origin-level.
- Thiết bị mobile hay desktop.
- Khoảng thời gian và ngày truy xuất.
- Chỉ số đang phân tích: LCP, INP, CLS hoặc chỉ số bổ trợ.

Không bắt đầu điều tra trước khi biết hai kết quả có thể so sánh được hay không.

### 8.2. Nếu origin field data xấu

1. Xem báo cáo Core Web Vitals trong Search Console để xác định nhóm URL bị ảnh hưởng.
2. Chọn URL mẫu trong từng nhóm.
3. Chạy PSI/Lighthouse trên từng URL mẫu để tìm nguyên nhân lab.
4. So sánh template, thành phần dùng chung và tài nguyên bên thứ ba.
5. Kiểm tra khác biệt giữa mobile và desktop.
6. Ưu tiên nhóm URL có mức độ ảnh hưởng và giá trị kinh doanh cao.

Origin xấu không có nghĩa mọi URL đều xấu như nhau. Cần phân nhóm trước khi sửa.

### 8.3. Nếu một URL field data xấu nhưng origin tốt

1. Xác nhận URL-level data thực sự có sẵn, không phải origin fallback.
2. Kiểm tra URL có template hoặc thành phần riêng không.
3. Chạy lab test trực tiếp URL đó.
4. Kiểm tra ảnh LCP, script, font, API, quảng cáo và nội dung động.
5. Kiểm tra các lượt truy cập mobile và các biến thể URL.
6. Sửa vấn đề tại URL/template tương ứng và theo dõi field data sau đó.

Origin tốt không bảo đảm mọi trang đều tốt. Một trang chiến dịch hoặc trang sản phẩm có thể có vấn đề riêng mà số liệu tổng thể không thể hiện rõ.

### 8.4. Nếu lab xấu nhưng field tốt

- Kiểm tra lab có đang dùng cấu hình mô phỏng quá khắt khe hoặc khác với tập người dùng chính không.
- Xác nhận tài nguyên có được cache tốt trong thực tế không.
- Kiểm tra lần chạy có bị ảnh hưởng bởi tải máy chủ hoặc script bên thứ ba không.
- Lặp lại test trong điều kiện ổn định.
- Vẫn xử lý các vấn đề kỹ thuật rõ ràng nếu chúng ảnh hưởng đến khả năng sử dụng hoặc làm trang dễ suy giảm về sau.

Field tốt không có nghĩa bỏ qua mọi vấn đề lab; lab có thể phát hiện rủi ro trước khi nó ảnh hưởng đủ nhiều người dùng để xuất hiện trong dữ liệu tổng hợp.

### 8.5. Nếu lab tốt nhưng field xấu

- Kiểm tra thiết bị và mạng thực tế của người dùng.
- Phân tích INP và các tương tác thật nếu vấn đề nằm ở độ phản hồi.
- Kiểm tra quảng cáo, chat, A/B testing và script bên thứ ba.
- Xem dữ liệu theo mobile/desktop và theo template.
- Kiểm tra CDN, cache, TTFB và khu vực địa lý.
- Tìm thay đổi production chưa có trong môi trường lab.

Đây là trường hợp cần chú ý vì một bài test lab đẹp có thể che khuất trải nghiệm thực tế kém.

## 9. Ví dụ thực hành: URL sản phẩm và dữ liệu origin không giống nhau

Một website thương mại điện tử có origin `https://www.example.com` với nhiều loại trang: trang chủ, danh mục, sản phẩm, bài hướng dẫn và trang tìm kiếm nội bộ.

Nhóm SEO kiểm tra PSI và Search Console, ghi nhận các dữ liệu minh họa sau:

| Phạm vi | Nguồn | Thiết bị | LCP p75 | INP p75 | CLS p75 |
|---|---|---|---:|---:|---:|
| Origin | Field/CrUX | Mobile | 2,4 giây | 180 ms | 0,08 |
| URL sản phẩm A100 | Field/CrUX | Mobile | 3,2 giây | 260 ms | 0,06 |
| URL sản phẩm A100 | Lab/Lighthouse | Mobile mô phỏng | 2,1 giây | Không thay thế INP field | 0,03 |
| URL danh mục | Field/CrUX | Mobile | 2,2 giây | 170 ms | 0,05 |

Các con số trên chỉ là dữ liệu giả định để minh họa cách phân tích, không phải ngưỡng hay kết quả thực tế của website.

### 9.1. Đọc kết quả đúng phạm vi

- Origin field data đang tốt ở cả ba chỉ số trong ví dụ.
- URL sản phẩm A100 có field data riêng và LCP/INP cần cải thiện.
- Lab test của A100 tốt hơn field data, nhưng đây là một lần chạy mô phỏng và không thay thế trải nghiệm người dùng.
- URL danh mục có field data tốt, cho thấy vấn đề có thể tập trung ở template hoặc nội dung sản phẩm A100.

Không nên kết luận A100 tốt chỉ vì lab score tốt, cũng không nên nói toàn origin có LCP 3,2 giây vì đó là số của một URL.

### 9.2. Điều tra nguyên nhân

Nhóm kiểm tra phát hiện trang A100 có ảnh sản phẩm chính lớn, widget đánh giá tải từ bên thứ ba và script chọn biến thể chạy nhiều tác vụ trên main thread. Những thành phần này có thể không xuất hiện hoặc không hoạt động giống nhau trong một lần lab.

Các hướng xử lý:

- Tối ưu ảnh LCP, chọn kích thước phù hợp và ưu tiên tải ảnh chính.
- Giảm tác động của widget bên thứ ba hoặc tải sau khi nội dung chính sẵn sàng.
- Giảm JavaScript đồng bộ và chia nhỏ tác vụ tương tác.
- Kiểm tra dữ liệu sản phẩm và các biến thể trên mobile.
- Đo lại bằng lab để xác nhận nguyên nhân kỹ thuật.
- Theo dõi field data sau khi thay đổi được người dùng sử dụng đủ lâu.

### 9.3. Kiểm tra dữ liệu sau triển khai

Không kỳ vọng CrUX cập nhật ngay sau deploy. Lưu kết quả lab trước/sau để biết thay đổi kỹ thuật có hiệu quả trong môi trường kiểm thử hay không; sau đó theo dõi field data theo cửa sổ cập nhật để xác nhận trải nghiệm thực tế cải thiện.

## 10. Cách lập báo cáo để không nhầm lẫn

Mỗi số liệu hiệu suất nên đi kèm thông tin nguồn và phạm vi.

### 10.1. Mẫu ghi nhận

| Trường | Giá trị cần ghi |
|---|---|
| URL | URL được kiểm tra hoặc ghi rõ origin |
| Phạm vi field | URL-level hay origin-level |
| Nguồn | Lighthouse lab, PSI field, CrUX hoặc Search Console |
| Thiết bị | Mobile, desktop hoặc loại thiết bị tương ứng |
| Thời gian | Ngày chạy lab hoặc cửa sổ field data |
| Chỉ số | LCP, INP, CLS, TBT, TTFB... |
| Phân vị | p75 nếu là field metric được đánh giá theo p75 |
| Cấu hình lab | CPU/network throttling, cache và phiên bản công cụ nếu cần |
| Kết luận | Phát hiện, giới hạn dữ liệu và hành động tiếp theo |

### 10.2. Không so sánh các số liệu khác điều kiện

Tránh các kết luận như:

- “Lighthouse đạt 95 nên Core Web Vitals chắc chắn tốt.”
- “Origin có LCP 2,4 giây nên mọi trang đều đạt.”
- “URL không có field data nên trang không có người dùng.”
- “Lab hôm nay tốt hơn hôm qua nên field data đã cải thiện.”
- “INP lab bằng TBT nên có thể dùng hai chỉ số thay thế nhau.”

Hãy ghi rõ nguồn, phạm vi, thiết bị và thời gian trước khi so sánh.

## 11. Công cụ và nguồn dữ liệu nên dùng

| Công cụ/nguồn | Loại dữ liệu | Phạm vi thường dùng | Mục đích |
|---|---|---|---|
| Lighthouse | Lab | URL trong lần chạy | Chẩn đoán tài nguyên và hiệu suất trong điều kiện kiểm thử |
| PageSpeed Insights | Lab và field nếu có | URL; field có thể là URL hoặc origin | Xem hai góc nhìn trong cùng giao diện |
| Chrome UX Report (CrUX) | Field | URL hoặc origin tùy dữ liệu khả dụng | Theo dõi trải nghiệm người dùng thực tế |
| Search Console Core Web Vitals | Field | Nhóm URL trong property | Tìm nhóm URL có vấn đề và theo dõi xu hướng |
| Real User Monitoring (RUM) | Field nội bộ | Theo URL, template, thiết bị hoặc nhóm người dùng tùy triển khai | Phân tích chi tiết trải nghiệm của khách truy cập website |
| Chrome DevTools Performance | Lab/trace cục bộ | Phiên trình duyệt được ghi | Điều tra main thread, layout, script và tương tác |

RUM có thể bổ sung chiều sâu cho CrUX, đặc biệt khi cần phân đoạn theo template, khu vực, thiết bị hoặc loại người dùng. Tuy nhiên, cần tuân thủ quyền riêng tư, consent và chính sách thu thập dữ liệu của website.

## 12. Những sai lầm thường gặp

- **Đồng nhất Lighthouse score với field Core Web Vitals:** hai nguồn có mục tiêu và cách tính khác nhau.
- **Dùng TBT thay cho INP:** TBT là chỉ số lab chẩn đoán, INP phản ánh tương tác thực tế.
- **Nhầm URL-level với origin-level:** dữ liệu origin không phải số đo của URL đang kiểm tra.
- **Coi origin tốt là mọi trang đều tốt:** một URL hoặc template riêng vẫn có thể chậm.
- **Coi URL thiếu dữ liệu là không có traffic:** có thể chỉ là không đủ dữ liệu đủ điều kiện.
- **Không phân tách thiết bị:** mobile và desktop có thể khác đáng kể.
- **So sánh dữ liệu khác cửa sổ thời gian:** field data có độ trễ và cửa sổ tổng hợp.
- **Kết luận từ một lần chạy lab:** kết quả có thể biến động do môi trường kiểm thử.
- **Chỉ tối ưu lab mà không theo dõi field:** thay đổi có thể không cải thiện trải nghiệm thực tế.
- **Chỉ xem field mà bỏ qua lab:** khó xác định nguyên nhân kỹ thuật cụ thể.
- **Coi dữ liệu CrUX là toàn bộ người dùng:** tập dữ liệu chỉ gồm các lượt truy cập đủ điều kiện thu thập.
- **Sửa toàn origin khi lỗi chỉ ở một template:** có thể tốn nguồn lực và gây tác động không cần thiết.
- **Không ghi phạm vi và nguồn trong báo cáo:** khiến người đọc hiểu sai kết quả.

## 13. Checklist phân tích lab, field, URL và origin

- [ ] Đã xác định kết quả là lab data hay field data.
- [ ] Nếu là field data, đã xác định URL-level hay origin-level.
- [ ] Đã xác nhận đúng origin gồm giao thức, hostname và cổng.
- [ ] Đã kiểm tra dữ liệu theo mobile/desktop hoặc loại thiết bị tương ứng.
- [ ] Đã ghi ngày truy xuất và cửa sổ dữ liệu field.
- [ ] Đã hiểu p75 và các ngưỡng LCP, INP, CLS.
- [ ] Không dùng TBT để thay thế INP.
- [ ] Đã kiểm tra URL Inspection/PSI và đọc nhãn phạm vi dữ liệu.
- [ ] Đã xem nhóm URL trong Search Console nếu origin có vấn đề.
- [ ] Đã chọn URL mẫu và chạy Lighthouse để tìm nguyên nhân.
- [ ] Đã phân biệt vấn đề toàn origin với vấn đề riêng một URL/template.
- [ ] Đã kiểm tra thiết bị, mạng, cache, nội dung động và script bên thứ ba.
- [ ] Đã ghi rõ giới hạn dữ liệu khi URL không có field data riêng.
- [ ] Đã đo lại lab sau khi sửa.
- [ ] Đã chờ field data cập nhật trước khi kết luận hiệu quả thực tế.
- [ ] Báo cáo ghi rõ nguồn, phạm vi, thiết bị, thời gian và chỉ số.

## Kết luận

Lab data là kết quả của một lần kiểm thử có kiểm soát, phù hợp để chẩn đoán nguyên nhân và xác nhận thay đổi kỹ thuật. Field data phản ánh trải nghiệm người dùng thực tế được tổng hợp trong một khoảng thời gian, thường đánh giá Core Web Vitals ở p75. Dữ liệu field có thể thuộc một URL cụ thể hoặc toàn origin; khi URL thiếu dữ liệu riêng, số liệu origin chỉ cung cấp bối cảnh tổng quan và không đại diện cho từng trang. Hãy luôn xác định nguồn, phạm vi, thiết bị và thời gian trước khi so sánh, dùng Search Console để tìm nhóm URL bị ảnh hưởng, dùng Lighthouse để điều tra URL mẫu, rồi theo dõi CrUX/RUM để xác nhận trải nghiệm thực tế sau triển khai.
