# Thử liên kết nội bộ với nhóm trang đích đối chứng, đo lượt nhấp và khả năng được crawl

Liên kết nội bộ giúp người dùng chuyển từ một trang sang nội dung liên quan và giúp công cụ tìm kiếm khám phá các URL trong website. Tuy nhiên, khi thêm liên kết vào một nhóm trang, traffic hoặc tần suất crawl có thay đổi hay không còn phụ thuộc vào vị trí đặt link, mức độ liên quan, lượng truy cập của trang nguồn, trạng thái kỹ thuật của trang đích và nhiều yếu tố khác.

Thử nghiệm có nhóm đối chứng giúp đánh giá tác động của một thay đổi liên kết nội bộ có hệ thống hơn. Thay vì thêm link trên toàn website rồi so sánh traffic trước và sau, nhóm SEO chọn các trang đích tương đồng, phân ngẫu nhiên thành nhóm thử nghiệm và nhóm đối chứng, giữ các yếu tố khác ổn định, sau đó đo lượt nhấp nội bộ và hoạt động crawl của Googlebot.

Hai loại kết quả cần được tách biệt:

- **Lượt nhấp nội bộ:** người dùng có nhìn thấy và nhấp vào liên kết mới để đi đến trang đích hay không. Dữ liệu này thường đến từ event analytics hoặc log điều hướng.
- **Khả năng được crawl:** Googlebot có khám phá và gửi request đến trang đích hay không, mất bao lâu để crawl và request có thành công không. Dữ liệu phù hợp nhất ở cấp URL thường đến từ server log đã xác minh bot.

Lượt nhấp không chứng minh Googlebot đã crawl. Một URL được crawl cũng không bảo đảm sẽ được lập chỉ mục hoặc xếp hạng. Bài học này hướng dẫn thiết kế thử nghiệm, chọn nhóm trang, triển khai link có thể crawl, thiết lập đo lường, phân tích tác động và quyết định có nên mở rộng thay đổi.

## 1. Mục tiêu và câu hỏi thử nghiệm

Một thử nghiệm liên kết nội bộ cần bắt đầu từ câu hỏi cụ thể. “Thêm link để SEO tốt hơn” quá rộng, khó xác định biến tác động và khó kết luận.

### 1.1. Các câu hỏi có thể kiểm tra

- Việc thêm một liên kết theo ngữ cảnh từ trang nguồn có liên quan có làm tăng lượt nhấp đến trang đích không?
- Nhóm trang đích được bổ sung link có được Googlebot crawl thường xuyên hơn nhóm đối chứng không?
- Thời gian từ lúc triển khai link đến lần Googlebot fetch tiếp theo có giảm không?
- Tỷ lệ trang đích được Googlebot crawl thành công trong cửa sổ quan sát có tăng không?
- Link mới có giúp người dùng khám phá nội dung sâu hơn trong hành trình hay không?

Không nên gộp tất cả thành một KPI duy nhất. Click là hành vi người dùng; crawl là hoạt động của bot; index và organic traffic là kết quả ở các giai đoạn khác.

### 1.2. Viết giả thuyết có thể bác bỏ

Ví dụ:

> Với các trang hướng dẫn có mức độ liên quan và hiệu suất nền tương đương, việc bổ sung một liên kết nội bộ theo ngữ cảnh từ trang danh mục có traffic ổn định sẽ làm tăng tỷ lệ lượt truy cập nội bộ đến trang đích và tỷ lệ URL được Googlebot crawl thành công trong 28 ngày, so với nhóm trang không nhận liên kết mới.

Giả thuyết cần nêu:

- Đối tượng: loại trang nào được thử nghiệm.
- Can thiệp: loại liên kết, vị trí và trang nguồn.
- Đối chứng: nhóm nào không nhận thay đổi.
- Kết quả chính: click và crawl được định nghĩa như thế nào.
- Cửa sổ đo: thời gian quan sát.
- Phạm vi: property, quốc gia, loại trang hoặc template.

### 1.3. Không giả định liên kết chắc chắn làm tăng thứ hạng

Liên kết là một cách để người dùng và crawler tìm thấy trang. Google dùng liên kết để khám phá URL và hiểu ngữ cảnh/độ liên quan. Nhưng một thử nghiệm tăng click hoặc crawl không tự chứng minh thứ hạng sẽ tăng. Ranking còn phụ thuộc nội dung, tính phù hợp, chất lượng, canonical, khả năng lập chỉ mục, cạnh tranh và nhiều hệ thống khác.

## 2. Phân biệt click, crawl, discovery và indexing

Trước khi chọn KPI, cần phân biệt các khái niệm thường bị dùng thay thế cho nhau.

| Khái niệm | Ý nghĩa | Nguồn đo phù hợp |
|---|---|---|
| Link exposure | Người dùng nhìn thấy liên kết trong vùng hiển thị | Event impression từ analytics hoặc đo visibility |
| Internal link click | Người dùng nhấp liên kết nội bộ | Event analytics, click tracking hoặc điều hướng nội bộ |
| Target page visit | Trang đích được tải trong trình duyệt | Analytics page_view/session hoặc server request của người dùng |
| URL discovery | Google biết đến URL, ví dụ qua link hoặc sitemap | Search Console URL Inspection, crawl/index reports và log theo thời gian |
| Googlebot crawl/fetch | Googlebot gửi request đến URL hoặc tài nguyên | Server/CDN logs đã xác minh bot; Crawl Stats ở cấp tổng quan |
| Indexing | Google chọn đưa URL/canonical vào chỉ mục | Search Console Page indexing và URL Inspection |
| Search performance | Trang nhận impression/click từ kết quả tìm kiếm | Search Console Performance report |

### 2.1. Click nội bộ không phải Google Search click

Click nội bộ là thao tác đi từ trang này sang trang khác trong cùng website. Google Search clicks là lượt nhấp từ kết quả tìm kiếm Google vào website. Không dùng Search Console Performance clicks để đo số người nhấp liên kết nội bộ.

### 2.2. Crawl không đồng nghĩa với discovery

Một URL có thể đã được Google biết qua sitemap, backlink, lần crawl trước hoặc nguồn khác. Thêm link mới không có nghĩa URL được phát hiện lần đầu. Nếu trang đã được crawl trước thử nghiệm, kết quả phù hợp hơn là đo lần fetch tiếp theo, tần suất fetch hoặc tỷ lệ crawl thành công.

### 2.3. Crawl không đồng nghĩa với indexing

Google có thể fetch một URL nhưng không lập chỉ mục URL đó, ví dụ do nội dung trùng lặp, canonical được chọn sang URL khác, chất lượng chưa đủ hoặc có chỉ thị indexability. Ngược lại, một URL bị chặn crawl vẫn có thể xuất hiện trong kết quả dưới dạng URL được biết từ nguồn khác, dù Google không đọc được nội dung trang.

Vì vậy, báo cáo thử nghiệm cần có metric crawl riêng và chỉ dùng index status làm kết quả phụ nếu thiết kế đủ thời gian.

## 3. Chọn đơn vị thử nghiệm và nhóm trang đích

Đơn vị thử nghiệm thường là **trang đích** hoặc **cụm trang đích**. Chọn đơn vị phù hợp giúp giảm nhiễu và tránh việc một trang vừa thuộc treatment vừa ảnh hưởng control.

### 3.1. Xác định tập trang đủ điều kiện

Chọn các URL có đặc điểm tương đồng:

- Cùng loại trang hoặc template.
- Cùng nhóm chủ đề và search intent.
- Trạng thái indexability ổn định.
- Có nội dung đã xuất bản và không nằm trong kế hoạch thay đổi lớn.
- Có trang nguồn liên quan có thể đặt link tự nhiên.
- Có dữ liệu nền đủ để so sánh, nếu mục tiêu là đo thay đổi.
- Không đang bị lỗi 4xx/5xx, redirect ngoài dự kiến hoặc canonical bất thường.

Không nên trộn trang sản phẩm, bài blog, trang địa phương và trang hỗ trợ trong một nhóm nhỏ rồi coi chúng tương đương.

### 3.2. Thu thập dữ liệu nền

Trước khi phân nhóm, thu thập cho từng trang:

| Thuộc tính | Vì sao cần |
|---|---|
| Page type/template | Kiểm soát khác biệt về cấu trúc và hành vi |
| Topic/intent | Tránh so sánh trang có nhu cầu khác nhau |
| Ngày xuất bản/cập nhật | Trang mới và trang cũ có chu kỳ crawl khác nhau |
| Organic clicks/impressions | Đánh giá mức độ hiển thị nền |
| Internal sessions/page views | Đo nhu cầu truy cập nội bộ nền |
| Internal inlinks và click depth | Xác định mức độ liên kết hiện tại |
| Last verified Googlebot fetch | Hiểu chu kỳ crawl trước thử nghiệm |
| HTTP status/response time | Phát hiện vấn đề máy chủ |
| Canonical/robots/noindex | Xác nhận khả năng crawl/index |
| External links | Ghi nhận nguồn discovery khác có thể gây nhiễu |

### 3.3. Ghép cặp hoặc phân tầng

Có thể ghép các trang thành cặp gần tương đương dựa trên:

- Cùng template và intent.
- Impressions/clicks nền gần nhau.
- Số lượng internal inlinks và click depth gần nhau.
- Tuổi trang và lịch cập nhật gần nhau.
- Crawl history tương đương.

Sau khi ghép cặp, phân ngẫu nhiên một trang vào treatment và trang còn lại vào control. Nếu có nhiều trang trong cùng một cụm liên kết chặt chẽ, cân nhắc phân nhóm theo cụm để giảm ảnh hưởng chéo.

### 3.4. Randomization và kiểm soát sai lệch chọn mẫu

Không chọn treatment là những trang đang có traffic thấp nhất chỉ vì muốn “cứu” chúng, rồi so với control là trang tốt nhất. Cách chọn đó tạo selection bias.

Quy trình nên là:

1. Xác định tiêu chí đủ điều kiện trước khi xem kết quả sau thử nghiệm.
2. Lập danh sách trang đủ điều kiện.
3. Ghép cặp hoặc phân tầng theo đặc điểm nền.
4. Dùng random assignment trong từng cặp/tầng.
5. Lưu seed hoặc bảng phân nhóm để có thể tái lập.
6. Không đổi nhóm giữa chừng vì một trang có kết quả kém.

### 3.5. Tránh contamination giữa treatment và control

Nếu trang control được thêm link gián tiếp từ một trang nguồn của treatment, hiệu ứng có thể lan sang control. Cần:

- Kiểm tra đồ thị liên kết trước khi thử nghiệm.
- Không để cùng một thay đổi template thêm link đến cả hai nhóm.
- Ghi nhận mọi liên kết mới đến URL control từ các nhóm khác.
- Nếu các trang phụ thuộc chặt chẽ, randomize theo cụm/hub thay vì từng URL.

## 4. Thiết kế nhóm thử nghiệm và nhóm đối chứng

### 4.1. Treatment group

Nhóm treatment nhận liên kết mới theo quy tắc đã định. Ví dụ:

- Một liên kết theo ngữ cảnh trong phần nội dung chính từ trang danh mục liên quan.
- Một link từ bài hướng dẫn tổng quan đến bài chi tiết.
- Một link từ trang hub có traffic ổn định đến trang đích sâu.

Ghi lại URL nguồn, URL đích, anchor text, vị trí link, ngày triển khai và phiên bản template.

### 4.2. Control group

Nhóm control tiếp tục cấu trúc liên kết hiện tại trong thời gian thử nghiệm. Không cố ý làm giảm link, chặn crawl hoặc thêm một can thiệp khác để tạo đối chứng.

Control không có nghĩa là trang bị cô lập hoàn toàn. Nó vẫn có thể nhận link tự nhiên, backlink hoặc crawl từ nguồn khác. Những thay đổi này cần được ghi nhận.

### 4.3. Giữ can thiệp đơn giản

Trong một thử nghiệm, nên thay đổi một yếu tố chính:

- Có thêm link hay không.
- Hoặc vị trí link.
- Hoặc cách diễn đạt anchor text.
- Hoặc số lượng link từ một nhóm trang nguồn.

Nếu cùng lúc thay title, nội dung, schema, canonical, sitemap và liên kết nội bộ, không thể biết thay đổi nào tạo ra kết quả.

### 4.4. Xác định trước thời gian quan sát

Thời gian phù hợp phụ thuộc traffic, tần suất crawl, mùa vụ và độ lớn hiệu ứng mong đợi. Có thể dùng vài tuần dữ liệu nền và một cửa sổ theo dõi đủ dài để các trang có cơ hội được crawl; site lớn có thể cần ít thời gian hơn, site nhỏ hoặc crawl thưa cần lâu hơn.

Không kết thúc thử nghiệm chỉ vì có một tuần tăng tốt. Ghi trước ngày bắt đầu, ngày kết thúc dự kiến, tiêu chí dừng và điều kiện kéo dài.

## 5. Triển khai liên kết nội bộ có thể crawl

Một link có thể hữu ích với người dùng nhưng không được crawler trích xuất nếu chỉ là sự kiện JavaScript không có URL trong `href`.

### 5.1. Dùng anchor HTML có href thực

Ví dụ link phù hợp:

```html
<a href="/huong-dan-chon-may-loc-nuoc/">
  hướng dẫn chọn máy lọc nước phù hợp
</a>
```

Không nên chỉ dùng:

```html
<span onclick="navigate('/huong-dan-chon-may-loc-nuoc/')">
  hướng dẫn chọn máy lọc nước
</span>
```

Google thường có thể crawl phần tử `<a>` có thuộc tính `href` chứa URL có thể phân giải. Liên kết được JavaScript chèn động vẫn có thể được crawl nếu HTML sau render có cấu trúc anchor và href phù hợp.

### 5.2. Viết anchor text tự nhiên

Anchor text nên:

- Mô tả đúng trang đích.
- Ngắn gọn và đủ ngữ cảnh.
- Phù hợp câu văn xung quanh.
- Giúp người đọc biết họ sẽ mở nội dung gì.
- Không lặp chính xác một từ khóa thương mại trong mọi link.

Ví dụ:

| Anchor | Đánh giá |
|---|---|
| hướng dẫn chọn máy lọc nước theo nhu cầu | Mô tả rõ nội dung trang đích |
| xem thêm | Quá chung nếu đứng một mình |
| máy lọc nước giá rẻ tốt nhất mua ngay | Nhồi nhiều ý định và từ khóa |

Không có số lượng liên kết lý tưởng áp dụng cho mọi trang. Chỉ thêm link khi nó giúp người dùng và phù hợp với nội dung nguồn.

### 5.3. Chọn vị trí link

Các vị trí thường được thử nghiệm:

- Contextual link trong đoạn nội dung chính.
- Link trong mục “Bài liên quan”.
- Link từ trang danh mục/hub.
- Link trong breadcrumb hoặc điều hướng phân cấp.
- Link từ FAQ hoặc phần tài liệu bổ sung.

Không gộp các vị trí này trong cùng một treatment nếu mục tiêu là đo tác động của một vị trí cụ thể. Vị trí khác nhau có thể tạo mức hiển thị và xác suất click khác nhau.

### 5.4. Kiểm tra URL đích

Trước khi bật link, xác minh:

- URL trả về trạng thái HTTP phù hợp, thường là 200.
- Không có redirect chain hoặc vòng lặp không cần thiết.
- Không bị robots.txt chặn crawl nếu muốn Google crawl.
- Không có `noindex` nếu mục tiêu là index.
- Canonical phản ánh URL mong muốn.
- Trang có nội dung thực và không phải trang lỗi/rỗng.
- URL không chứa tham số tracking làm phát sinh bản trùng không cần thiết.

### 5.5. Không dùng link ẩn hoặc điều kiện riêng cho bot

Liên kết cần hiển thị và có ích cho người dùng. Không tạo một tập link chỉ xuất hiện với Googlebot hoặc ẩn link bằng CSS nhằm thao túng crawl. Nếu nội dung được mở bằng accordion/tab, hãy đảm bảo người dùng có thể truy cập và link vẫn có thể được trích xuất trong HTML đã render.

## 6. Đo lượt nhấp vào liên kết mới

Lượt nhấp nội bộ nên được đo bằng analytics event hoặc hệ thống tracking điều hướng. Search Console không cung cấp event click cho từng liên kết nội bộ.

### 6.1. Chọn event và tham số

Một event tùy chỉnh có thể dùng tên `internal_link_click` với các tham số:

| Parameter | Ý nghĩa |
|---|---|
| `experiment_id` | Mã thử nghiệm |
| `variant` | `treatment` hoặc `control` |
| `source_page` | URL/path trang đặt link |
| `target_url` | URL đích |
| `anchor_text` | Nội dung anchor |
| `link_placement` | Vị trí, ví dụ `contextual_body` hoặc `related_content` |
| `link_id` | ID ổn định của link trong thử nghiệm |

Không đưa email, tên, số điện thoại hoặc dữ liệu cá nhân vào event parameters.

### 6.2. Gắn thuộc tính thử nghiệm vào link

Ví dụ markup:

```html
<a
  href="/huong-dan-chon-may-loc-nuoc/"
  data-experiment-id="internal-link-test-01"
  data-variant="treatment"
  data-link-placement="contextual_body"
  data-link-id="category-guide-to-selection-guide">
  hướng dẫn chọn máy lọc nước phù hợp
</a>
```

Các thuộc tính `data-*` chỉ phục vụ đo lường và không thay thế href thật.

### 6.3. Ví dụ gửi event qua dataLayer

Đoạn mã minh họa cho website có Google Tag Manager:

```javascript
document.addEventListener('click', function (event) {
  const target = event.target instanceof Element
    ? event.target
    : event.target?.parentElement;
  const link = target?.closest('a[data-experiment-id]');
  if (!link) return;

  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push({
    event: 'internal_link_click',
    experiment_id: link.dataset.experimentId,
    variant: link.dataset.variant,
    source_page: window.location.pathname,
    target_url: link.href,
    anchor_text: link.textContent.trim(),
    link_placement: link.dataset.linkPlacement,
    link_id: link.dataset.linkId
  });
});
```

Trong GTM, tạo trigger Custom Event tên `internal_link_click`, sau đó gửi event đến GA4 với các parameter tương ứng. Cần kiểm tra listener không tạo event trùng với một tag click hiện có. Với SPA, cần kiểm tra event được gửi trước khi route thay đổi và không gắn listener lặp lại sau mỗi lần render.

### 6.4. Đo link exposure nếu cần CTR chính xác hơn

Nếu muốn tính tỷ lệ nhấp trên số lần link thực sự xuất hiện trong viewport, có thể ghi event `internal_link_impression` khi link đi vào vùng nhìn thấy theo một quy tắc nhất quán, chẳng hạn ít nhất 50% diện tích link nằm trong viewport trong một giây.

Định nghĩa exposure phải giống nhau cho mọi treatment và placement. Nếu không có exposure event, dùng số lượt xem trang nguồn làm mẫu số và gọi chỉ số là clicks trên source page views, không gọi là CTR hiển thị của link.

### 6.5. Công thức đo click

Nếu có link exposure:

\[
\text{Link CTR} = \frac{\text{Internal Link Clicks}}{\text{Link Exposures}}\times100\%
\]

Nếu chỉ có source page views:

\[
\text{Clicks per 1,000 Source Views} =
\frac{\text{Internal Link Clicks}}{\text{Source Page Views}}\times1.000
\]

Hai chỉ số có mẫu số khác nhau và không nên so sánh trực tiếp.

### 6.6. Kiểm tra chất lượng dữ liệu click

- Kiểm tra event có được gửi một lần cho mỗi lần click không.
- Kiểm tra target URL đã chuẩn hóa, không bị mất query/path.
- Loại trừ traffic nội bộ và môi trường staging nếu chính sách analytics yêu cầu.
- Kiểm tra consent mode và ad blockers có làm thiếu event không.
- Phân biệt click với page view thành công; người dùng có thể nhấp nhưng trang đích tải lỗi.
- Đối chiếu event với page_view và server request để tìm sai lệch.

## 7. Đo Googlebot crawl và khả năng được crawl

Để biết Googlebot thực sự truy cập trang đích, cần dữ liệu request. Server log hoặc CDN log có thể cho biết URL, thời điểm, user-agent, status code và thời gian phản hồi.

### 7.1. Dùng server log ở cấp URL

Các trường hữu ích:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm request |
| Requested URL/path | URL được crawl |
| Source IP | Xác minh nguồn request |
| User-agent | Phân loại crawler ban đầu |
| HTTP method | Tách GET/HEAD và request khác |
| Status code | Xác định fetch thành công/lỗi/redirect |
| Response time | Theo dõi độ trễ máy chủ |
| Response bytes | Hiểu quy mô phản hồi |
| Referrer (nếu có) | Bối cảnh request, thường không phải lúc nào cũng có với bot |

### 7.2. Xác minh Googlebot

Không nên chỉ dựa vào chuỗi user-agent `Googlebot`, vì crawler khác có thể giả mạo user-agent. Hãy xác minh IP request bằng reverse DNS rồi xác nhận forward DNS trả về đúng IP, hoặc đối chiếu IP với dải địa chỉ Google công bố.

Tách Googlebot Smartphone, Desktop và các crawler Google khác khi phù hợp. Chỉ tính request đến URL HTML mục tiêu nếu KPI là crawl trang đích; không trộn request đến ảnh, CSS, JavaScript hoặc tài nguyên bên thứ ba.

### 7.3. Phân biệt crawl request với crawl thành công

Một request có thể trả về:

- `200`: fetch nội dung thành công.
- `3xx`: chuyển hướng; cần kiểm tra URL đích và số bước.
- `4xx`: URL không truy cập được hoặc không tồn tại.
- `5xx`: lỗi máy chủ, có thể làm gián đoạn crawl.
- Timeout/DNS/connectivity error: không có response nội dung hoàn chỉnh.

Định nghĩa trước “successful crawl” cho thử nghiệm, ví dụ verified Googlebot GET đến URL trang đích, response 200 và không bị chuyển hướng ngoài dự kiến. Báo cáo thêm tất cả request để không che giấu lỗi.

### 7.4. Chỉ số crawl phù hợp

| Metric | Cách tính | Ý nghĩa |
|---|---|---|
| Crawl coverage | Số URL treatment/control có ít nhất một fetch hợp lệ / tổng URL đủ điều kiện | Tỷ lệ URL được crawl trong cửa sổ |
| Time to next crawl | Thời gian từ triển khai link đến verified Googlebot fetch đầu tiên tiếp theo | Độ trễ crawl sau can thiệp |
| Successful fetch rate | Request hợp lệ / tổng verified Googlebot requests đến URL mục tiêu | Chất lượng fetch |
| Unique target URLs crawled | Số URL đích duy nhất được fetch | Độ phủ URL, không bị phóng đại bởi lặp request |
| Fetches per target URL | Tổng request verified / số URL đích | Tần suất, cần đọc cùng unique URLs |
| Median response time | Trung vị thời gian phản hồi | Khả năng phục vụ crawler |

Không dùng tổng số request đơn lẻ làm kết luận. Một URL được crawl lặp lại nhiều lần có thể làm tổng request tăng dù số URL được crawl không đổi.

### 7.5. Crawl coverage và crawl delay

Nếu URL đã được Googlebot crawl trước thử nghiệm, không gọi lần fetch sau đó là “lần discovery đầu tiên”. Dùng `time to next crawl` hoặc tỷ lệ URL được crawl trong một khoảng thời gian xác định.

Với URL chưa từng được crawl, có thể đo thời gian từ lúc triển khai link đến verified Googlebot fetch đầu tiên, nhưng cần xác nhận Google chưa biết URL qua sitemap, backlink hoặc nguồn khác nếu muốn diễn giải là discovery do link.

## 8. Dùng Search Console đúng vai trò

Search Console bổ sung bằng chứng về crawl, index và liên kết, nhưng mỗi báo cáo có phạm vi khác nhau.

### 8.1. Links report

Trong Search Console, Links → Internal links có thể cho biết các trang nội bộ mà Google đã tìm thấy link đến. Báo cáo hữu ích để kiểm tra tổng quan và xem trang nào có nhiều internal links.

Giới hạn cần nhớ:

- Báo cáo không phải danh sách đầy đủ mọi liên kết.
- Bảng có giới hạn số dòng và có thể bị cắt ở website lớn.
- URL được nhóm theo canonical; các link trùng có thể được gộp.
- Dữ liệu phản ánh link Google đã tìm thấy theo thời gian, không nhất thiết là trạng thái tức thời sau deploy.
- Báo cáo không đo số người dùng nhấp vào từng link.

Vì vậy, Links report là kiểm tra bổ sung, không phải nguồn click tracking hoặc crawl log cấp URL.

### 8.2. Crawl Stats report

Crawl Stats cung cấp bức tranh tổng quan như:

- Tổng số crawl requests.
- Tổng dung lượng tải xuống.
- Thời gian phản hồi trung bình.
- Host status.
- Crawl responses.
- File type, crawl purpose và Googlebot type.

Các URL ví dụ trong báo cáo chỉ mang tính đại diện, không phải danh sách đầy đủ từng URL đã crawl. Dùng báo cáo này để kiểm tra biến động toàn host, trong khi dùng server log để đo các URL treatment/control cụ thể.

### 8.3. URL Inspection

URL Inspection có thể cho biết last crawl, crawl allowed, page fetch, indexing allowed và canonical mà Google chọn. Công cụ phù hợp để kiểm tra mẫu URL trước và sau thử nghiệm.

Live Test kiểm tra khả năng truy cập hiện tại của URL nhưng không xác minh URL đã được phát hiện từ link nội bộ nào. Live Test cũng không bảo đảm URL sẽ được lập chỉ mục. Không chạy live test cho mọi URL trong một nhóm lớn nếu vượt giới hạn công cụ; hãy chọn mẫu đại diện.

### 8.4. Page indexing report

Dùng Page indexing để quan sát trạng thái index theo nhóm. Cần phân biệt:

- Discovered – currently not indexed.
- Crawled – currently not indexed.
- Indexed.
- Alternate page/canonical được chọn sang URL khác.
- Blocked by robots.txt hoặc `noindex`.

Thay đổi trạng thái index có thể đến muộn hơn lần crawl. Không lấy một lần kiểm tra live làm bằng chứng rằng Google đã lập chỉ mục trang.

## 9. Thiết lập baseline và cửa sổ quan sát

### 9.1. Baseline

Trước khi triển khai, thu thập dữ liệu đủ dài để hiểu biến động thông thường của các trang. Ví dụ có thể dùng 2–4 tuần baseline cho site có traffic ổn định, nhưng site ít crawl hoặc có mùa vụ cần thời gian dài hơn.

Ghi nhận:

- Internal link clicks/target page visits.
- Source page views hoặc link exposures.
- Verified Googlebot fetches.
- Crawl coverage và time to next crawl.
- HTTP status/response time.
- Search Console clicks/impressions/index status nếu có.

### 9.2. Cửa sổ sau can thiệp

Thời gian quan sát phải đủ để có cơ hội crawl thực tế. Với website crawl thưa, 7 ngày có thể quá ngắn. Với website cập nhật thường xuyên và có crawl đều, thời gian ngắn hơn có thể đủ để thấy fetch.

Chọn thời gian dựa trên baseline crawl interval, traffic, volume và mức hiệu ứng nhỏ nhất mà nhóm muốn phát hiện. Đặt tiêu chí dừng trước khi xem kết quả.

### 9.3. Tránh thay đổi khác trong cùng kỳ

Ghi lại hoặc trì hoãn những thay đổi có thể ảnh hưởng kết quả:

- Cập nhật nội dung hoặc title/meta của trang đích.
- Thay canonical, robots, noindex hoặc redirect.
- Thay sitemap/lastmod.
- Đổi template hoặc điều hướng toàn site.
- Chiến dịch quảng cáo làm thay đổi traffic trang nguồn.
- Backlink mới hoặc chiến dịch PR.
- Sự cố máy chủ/CDN hoặc thay đổi cache.
- Thay đổi lớn về mùa vụ hoặc nhu cầu tìm kiếm.

Nếu thay đổi không thể tránh, ghi rõ ngày và phạm vi để đưa vào phân tích.

## 10. Phân tích tác động bằng nhóm đối chứng

So sánh đơn giản trước/sau có thể nhầm hiệu ứng thử nghiệm với mùa vụ, xu hướng chung hoặc thay đổi thuật toán. Nhóm đối chứng giúp ước lượng phần thay đổi vượt lên trên biến động chung.

### 10.1. Difference-in-differences

Một phương pháp dễ hiểu là difference-in-differences (DiD):

\[
\text{DiD} = (T_{post}-T_{pre})-(C_{post}-C_{pre})
\]

Trong đó:

- \(T_{pre}\): kết quả nhóm treatment trước thử nghiệm.
- \(T_{post}\): kết quả nhóm treatment sau thử nghiệm.
- \(C_{pre}\): kết quả nhóm control trước thử nghiệm.
- \(C_{post}\): kết quả nhóm control sau thử nghiệm.

DiD ước lượng thay đổi tăng thêm ở treatment so với thay đổi nền của control. Phương pháp này dựa trên giả định rằng nếu không có can thiệp, hai nhóm sẽ có xu hướng thay đổi tương tự. Ghép cặp và theo dõi nhiều kỳ trước thử nghiệm giúp đánh giá giả định này.

### 10.2. Chuẩn hóa theo quy mô

Nếu hai nhóm có số trang hoặc traffic nguồn khác nhau, dùng tỷ lệ hoặc metric chuẩn hóa:

- Clicks trên 1.000 source page views.
- Internal link CTR trên link exposures.
- Crawl coverage (% URL được crawl).
- Verified Googlebot fetches trên mỗi URL đủ điều kiện.
- Median time to next crawl.

Không so sánh 200 click từ 100.000 source views với 100 click từ 10.000 source views chỉ bằng số tuyệt đối.

### 10.3. Đọc kết quả cùng độ bất định

Với số trang hoặc số click nhỏ, kết quả có thể dao động mạnh. Nên báo:

- Số trang trong mỗi nhóm.
- Số quan sát và tổng exposure.
- Mức thay đổi tuyệt đối và tương đối.
- Khoảng tin cậy hoặc mức bất định nếu có phương pháp thống kê phù hợp.
- Các trang ngoại lệ và nguyên nhân.

Trước khi chạy, ước lượng cỡ mẫu từ mức biến động nền, hiệu ứng nhỏ nhất muốn phát hiện, số trang và số lần exposure. Nếu phân nhóm theo hub/cụm, cần tính đến việc các trang trong cùng cụm có hành vi giống nhau nên không tương đương với các quan sát độc lập. Nếu traffic quá thấp để phát hiện hiệu ứng đáng tin cậy, gọi đây là pilot/exploratory test và không diễn giải “không thấy khác biệt” thành “liên kết không có tác động”.

Không dừng thử nghiệm ngay khi p-value vừa vượt một ngưỡng hoặc một tuần có kết quả tốt. Chọn trước cỡ mẫu/cửa sổ và tránh xem kết quả liên tục rồi dừng theo ý muốn.

## 11. Ví dụ thực hành: nhóm 20 trang thử nghiệm và 20 trang đối chứng

Một website có 40 bài hướng dẫn tương tự. Nhóm SEO ghép cặp theo topic, template, organic clicks nền, số internal inlinks và crawl history, sau đó phân ngẫu nhiên 20 trang vào treatment và 20 trang vào control.

Treatment nhận một contextual link từ trang hub liên quan. Control giữ nguyên cấu trúc liên kết trong kỳ đo. Số liệu dưới đây là giả định minh họa.

### 11.1. Đo link click

Trong kỳ thử nghiệm, các link treatment có 5.000 lần exposure trong viewport và nhận 160 click:

\[
\text{Link CTR}=\frac{160}{5.000}\times100\%=3,2\%
\]

Điều này cho biết 3,2% lượt link exposure được ghi nhận thành click. Nó chưa chứng minh các trang đích có tăng organic traffic.

### 11.2. Đo lượt truy cập nội bộ đến trang đích

Chuẩn hóa số phiên truy cập nội bộ đến các trang đích trên 1.000 lượt xem trang nguồn đủ điều kiện:

| Nhóm | Trước thử nghiệm | Sau thử nghiệm | Thay đổi |
|---|---:|---:|---:|
| Treatment | 30 | 52 | +22 |
| Control | 28 | 31 | +3 |

DiD:

\[
\text{DiD}=(52-30)-(31-28)=19
\]

Ước lượng treatment có thêm 19 lượt truy cập nội bộ đến trang đích trên mỗi 1.000 lượt xem trang nguồn so với thay đổi của control.

### 11.3. Đo crawl coverage

Trong cửa sổ quan sát 14 ngày, tỷ lệ URL có ít nhất một verified Googlebot fetch thành công:

| Nhóm | Baseline | Sau thử nghiệm | Thay đổi |
|---|---:|---:|---:|
| Treatment | 12/20 = 60% | 18/20 = 90% | +30 điểm % |
| Control | 12/20 = 60% | 13/20 = 65% | +5 điểm % |

DiD:

\[
\text{DiD}=30-5=25\text{ điểm phần trăm}
\]

Trong ví dụ này, crawl coverage của treatment tăng thêm 25 điểm phần trăm so với thay đổi ở control.

### 11.4. Kết luận đúng mức

Dữ liệu minh họa cho thấy link mới được nhấp, lượt truy cập nội bộ đến trang đích tăng tương đối và tỷ lệ URL treatment được Googlebot fetch thành công tăng nhiều hơn control. Kết quả hỗ trợ giả thuyết rằng liên kết mới giúp người dùng khám phá trang và cải thiện khả năng crawl trong kỳ đo.

Chưa thể kết luận link làm tăng indexing hoặc ranking. Cần kiểm tra canonical/index status, Search Console Performance và tiếp tục theo dõi. Nếu hai nhóm có xu hướng nền khác nhau hoặc treatment nhận thêm thay đổi khác, kết quả DiD cần được diễn giải thận trọng.

## 12. Các yếu tố gây nhiễu cần kiểm soát

### 12.1. Trang nguồn không tương đương

Một link từ trang có 100.000 page views không tương đương link từ trang có 200 page views. Ghi source page views và link exposure để chuẩn hóa lượt nhấp.

### 12.2. Vị trí và khả năng nhìn thấy

Link ở đầu bài có cơ hội được nhìn thấy nhiều hơn link cuối bài. Nếu treatment dùng contextual link đầu bài còn control có link ở footer, thử nghiệm đang so sánh nhiều yếu tố cùng lúc.

### 12.3. Khác biệt về chủ đề và intent

Một trang hướng dẫn phổ biến có nhu cầu khác trang kỹ thuật rất hẹp. Ghép cặp theo topic và intent trước khi phân nhóm.

### 12.4. Thay đổi content hoặc template

Nếu nội dung treatment được cập nhật cùng lúc với việc thêm link, không thể tách hiệu ứng của hai thay đổi. Ghi lại commit/deploy và phiên bản template.

### 12.5. Sitemap và request indexing

Nếu treatment được thêm vào sitemap, đổi `lastmod` hoặc được request indexing trong khi control không được xử lý tương tự, kết quả crawl không còn chỉ phản ánh liên kết nội bộ. Giữ cách xử lý đồng đều hoặc ghi nhận rõ đây là một can thiệp khác.

### 12.6. Backlink và hoạt động marketing

Một trang treatment nhận backlink mới hoặc được quảng bá trên newsletter có thể tăng traffic/crawl độc lập với link thử nghiệm. Theo dõi các thay đổi bên ngoài trong suốt kỳ đo.

### 12.7. Sự cố máy chủ và crawl demand

Response time, lỗi 5xx, DNS, CDN, robots.txt hoặc thay đổi crawl demand ở cấp host có thể ảnh hưởng toàn bộ website. Dùng control group và Crawl Stats để phát hiện biến động chung.

## 13. Phân tích dữ liệu sau thử nghiệm

### 13.1. Kiểm tra dữ liệu triển khai

- Link treatment có xuất hiện đúng trang nguồn không?
- Href có trỏ đúng URL đích không?
- Anchor text và vị trí có đúng spec không?
- Link có bị ẩn, disabled hoặc chỉ hoạt động sau một thao tác không cần thiết không?
- Control có vô tình nhận link mới không?
- Event click có ghi đúng experiment ID và variant không?

### 13.2. Kiểm tra dữ liệu crawl

- Đã xác minh request là Googlebot thật chưa?
- Có chỉ tính request đến URL trang đích không?
- Có tách 200, 3xx, 4xx và 5xx không?
- Có loại trừ tài nguyên CSS/JS/image khi tính page crawl không?
- Có phân biệt crawl mới và recrawl không?
- Có kiểm tra response time và lỗi host không?

### 13.3. Phân tích theo từng phân khúc

Có thể xem riêng:

- Trang có crawl thưa so với trang được crawl thường xuyên.
- Trang mới so với trang cũ.
- Trang có nhiều internal inlinks so với ít inlinks.
- Trang nguồn có traffic cao so với traffic thấp.
- Topic hoặc template khác nhau.
- Desktop/mobile Googlebot nếu có liên quan đến cấu hình render.

Không tạo quá nhiều phân khúc sau khi xem kết quả chỉ để tìm ra một nhóm có uplift đẹp. Hãy ưu tiên phân khúc đã định trước.

### 13.4. Kết hợp crawl với indexing và Search performance

Sau khi có đủ thời gian, kiểm tra:

- URL Inspection: last crawl, crawl allowed, page fetch, indexing allowed, Google-selected canonical.
- Page indexing: trạng thái của nhóm trang.
- Search Console Performance: impressions/clicks theo URL hoặc nhóm trang.
- Analytics: sessions, engagement và conversion sau khi người dùng đến trang.

Các chỉ số này là kết quả phụ hoặc kết quả dài hạn. Không dùng thay thế cho click event và verified Googlebot fetch.

## 14. Quy trình thực hiện thử nghiệm

### Bước 1 — Chốt câu hỏi và giả thuyết

Viết rõ can thiệp, nhóm đối tượng, click metric, crawl metric và thời gian đo.

### Bước 2 — Chọn trang đủ điều kiện

Tạo inventory, loại trang có lỗi kỹ thuật hoặc kế hoạch thay đổi lớn, thu thập baseline.

### Bước 3 — Ghép cặp và randomize

Ghép theo template/topic/performance/crawl history, sau đó phân nhóm treatment/control và lưu kết quả phân nhóm.

### Bước 4 — Thiết kế link

Chọn trang nguồn liên quan, anchor text tự nhiên, vị trí đặt link, href crawlable và quy tắc event tracking.

### Bước 5 — Kiểm tra đo lường

Kiểm thử event click, link exposure nếu dùng, server log, xác minh Googlebot và trạng thái URL đích.

### Bước 6 — Triển khai treatment

Deploy thay đổi trong cùng một cửa sổ, ghi timestamp, commit/version và danh sách URL.

### Bước 7 — Theo dõi mà không can thiệp tùy tiện

Thu thập event clicks, exposures, source page views, Googlebot fetches, response status và các biến động ngoài dự kiến. Không request indexing riêng cho treatment nếu control không được xử lý tương tự.

### Bước 8 — Phân tích theo kế hoạch

Tính rate, crawl coverage, time to next crawl và DiD. Ghi mức bất định, ngoại lệ và sai lệch triển khai.

### Bước 9 — Quyết định

- Mở rộng nếu tác động có ý nghĩa, trải nghiệm tốt và không tạo lỗi crawl.
- Điều chỉnh nếu click tốt nhưng crawl không đổi, hoặc crawl tăng nhưng người dùng không nhấp.
- Dừng nếu link không liên quan, gây nhầm lẫn, làm hỏng điều hướng hoặc phát sinh rủi ro kỹ thuật.

```mermaid
flowchart TD
    A[Đặt giả thuyết và KPI] --> B[Chọn trang đủ điều kiện]
    B --> C[Thu thập baseline và ghép cặp]
    C --> D[Randomize treatment/control]
    D --> E[Thiết kế link và event tracking]
    E --> F[Kiểm tra href, click event và log]
    F --> G[Triển khai treatment]
    G --> H[Thu thập clicks và verified Googlebot fetches]
    H --> I[Kiểm tra indexing và yếu tố gây nhiễu]
    I --> J[Phân tích DiD và mức bất định]
    J --> K{Có hiệu quả và an toàn?}
    K -- Có --> L[Mở rộng có kiểm soát]
    K -- Chưa rõ --> M[Điều chỉnh thiết kế hoặc kéo dài theo kế hoạch]
    K -- Không --> N[Dừng hoặc hoàn tác]
```

## 15. Cách diễn giải các kết quả khác nhau

| Click nội bộ | Googlebot crawl | Cách diễn giải và bước tiếp theo |
|---|---|---|
| Tăng | Tăng | Link có thể giúp cả khám phá của người dùng và crawl; kiểm tra index/organic outcomes sau đó |
| Tăng | Không đổi | Link hữu ích cho điều hướng; kiểm tra href, nguồn link, crawl history và liệu URL đã được crawl thường xuyên từ trước |
| Không đổi | Tăng | Crawler có thể tìm/fetch link nhưng vị trí hoặc anchor chưa thu hút người dùng; kiểm tra exposure và trải nghiệm |
| Không đổi | Không đổi | Kiểm tra triển khai, mức liên quan, source traffic, contamination và độ dài cửa sổ đo |
| Giảm | Tăng | Bot có thể crawl nhiều hơn nhưng người dùng ít nhấp; xem vị trí link, anchor, khả năng nhìn thấy và mức phù hợp |
| Tăng | Fetch lỗi tăng | Link được dùng nhưng trang đích hoặc server có vấn đề; ưu tiên sửa response và redirect |

Không có kết quả đơn lẻ nào đủ để quyết định mở rộng. Xem tác động lên trải nghiệm, crawl thành công, indexability và hiệu quả kinh doanh.

## 16. Những lỗi thường gặp

- **Chỉ so sánh trước/sau:** bỏ qua mùa vụ và xu hướng chung; cần nhóm đối chứng.
- **Chọn treatment theo trang đang yếu:** tạo selection bias.
- **Không randomize hoặc ghép nhóm:** hai nhóm vốn khác nhau trước khi thử nghiệm.
- **Control bị contamination:** control nhận link mới gián tiếp.
- **Thay nhiều yếu tố cùng lúc:** không xác định được nguyên nhân tạo hiệu ứng.
- **Coi click event là crawl:** nhầm hành vi người dùng với request của bot.
- **Coi page view là click vào link:** một lượt tải trang có thể đến từ nhiều nguồn.
- **Gọi clicks/source page views là link CTR:** mẫu số không đo số lần link được nhìn thấy.
- **Chỉ tin user-agent Googlebot:** có thể tính nhầm crawler giả mạo.
- **Đếm mọi request là page crawl:** trộn HTML với ảnh, CSS, JS và tài nguyên khác.
- **Chỉ xem tổng request:** một URL bị crawl lặp có thể làm tổng tăng mà crawl coverage không đổi.
- **Coi Search Console Links report là đầy đủ:** báo cáo là mẫu, có giới hạn và không đo click.
- **Dùng URL Inspection Live Test để chứng minh discovery:** live test kiểm tra khả năng fetch hiện tại, không kiểm tra link giới thiệu.
- **Coi crawl là indexing:** bỏ qua canonical, chất lượng và indexability.
- **Request indexing riêng cho treatment:** tạo thêm một can thiệp ngoài liên kết nội bộ.
- **Kết thúc thử nghiệm quá sớm:** các trang chưa có đủ cơ hội được crawl.
- **Chọn phân khúc sau khi xem kết quả:** tăng nguy cơ cherry-picking.
- **Không lưu timestamp và version:** không xác định được thời điểm can thiệp.

## 17. Checklist trước và sau thử nghiệm

### Thiết kế

- [ ] Có giả thuyết và kết quả chính được định nghĩa rõ.
- [ ] Trang đủ điều kiện và nhóm trang tương đồng.
- [ ] Có baseline đủ dài so với traffic/crawl cycle.
- [ ] Ghép cặp/phân tầng và randomize treatment/control.
- [ ] Kiểm tra contamination và spillover.
- [ ] Xác định thời gian, cỡ mẫu và tiêu chí dừng trước.

### Liên kết

- [ ] Link dùng `<a href>` với URL có thể phân giải.
- [ ] Anchor text mô tả đúng trang đích và tự nhiên.
- [ ] Link nằm ở vị trí đã định trước.
- [ ] Trang nguồn có liên quan và có người dùng thực.
- [ ] URL đích trả response phù hợp, canonical/robots/noindex đã kiểm tra.
- [ ] Không tạo link ẩn hoặc chỉ dành cho crawler.

### Đo click

- [ ] Event có experiment ID, variant, source, target và placement.
- [ ] Event không bị gửi trùng.
- [ ] Nếu tính CTR, có link exposure được định nghĩa rõ.
- [ ] Nếu không có exposure, dùng clicks trên source page views và gọi đúng tên.
- [ ] Không đưa dữ liệu cá nhân vào event parameters.

### Đo crawl

- [ ] Có server/CDN logs theo URL.
- [ ] Googlebot được xác minh bằng DNS/IP, không chỉ user-agent.
- [ ] Tách HTML page requests khỏi resource requests.
- [ ] Phân biệt fetch thành công, redirect và lỗi.
- [ ] Tính crawl coverage, time to next crawl và unique URLs.
- [ ] Dùng Crawl Stats/Links report/URL Inspection đúng giới hạn.

### Phân tích và quyết định

- [ ] So sánh treatment/control trước và sau.
- [ ] Chuẩn hóa theo source views hoặc số URL.
- [ ] Tính DiD khi giả định xu hướng nền phù hợp.
- [ ] Kiểm tra thay đổi nội dung, sitemap, backlink, server và campaign.
- [ ] Đọc indexing và Search performance như kết quả phụ.
- [ ] Ghi mức bất định và giới hạn dữ liệu.
- [ ] Chỉ mở rộng khi tác động và trải nghiệm đều đạt yêu cầu.

## 18. Tài liệu chính thức nên tham khảo

- [Google Search Central — Link best practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable): cách tạo link crawlable, dùng anchor text mô tả và tổ chức liên kết nội bộ.
- [Google Search Console Help — Links report](https://support.google.com/webmasters/answer/9049606): cách đọc Internal links và các giới hạn về mẫu dữ liệu, canonical grouping và số dòng.
- [Google Search Console Help — Crawl Stats report](https://support.google.com/webmasters/answer/9679690): tổng crawl requests, response time, host status, file type, crawl purpose và Googlebot type.
- [Google Search Central — What is Googlebot](https://developers.google.com/search/docs/crawling-indexing/googlebot): cách Googlebot khám phá URL và xác minh request từ Googlebot.
- [Google Search Console Help — URL Inspection tool](https://support.google.com/webmasters/answer/9012289): last crawl, live test, crawl allowed và giới hạn khi suy luận indexing.
- [Google Search Central — Ask Google to recrawl URLs](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl): thời gian crawl có thể thay đổi và request indexing không bảo đảm crawl/index ngay.

## Kết luận

Thử liên kết nội bộ với nhóm đối chứng giúp đo riêng tác động lên điều hướng người dùng và hoạt động crawl. Hãy chọn các trang đích tương đồng, ghép cặp hoặc phân tầng rồi randomize; chỉ thay đổi cách đặt link trong treatment; dùng anchor tự nhiên và HTML `<a href>` có thể crawl. Đo lượt nhấp bằng event analytics, đo exposure nếu cần CTR chính xác, và đo Googlebot fetch bằng server log đã xác minh IP. Dùng Search Console để bổ sung thông tin về internal links, crawl tổng quan và trạng thái URL, đồng thời tôn trọng giới hạn của từng báo cáo. Phân tích thay đổi bằng nhóm đối chứng và difference-in-differences, kiểm soát các yếu tố gây nhiễu, rồi tách kết luận về click, crawl, indexing và ranking. Mở rộng thử nghiệm khi dữ liệu đủ tin cậy và thay đổi thực sự giúp người dùng khám phá nội dung.
