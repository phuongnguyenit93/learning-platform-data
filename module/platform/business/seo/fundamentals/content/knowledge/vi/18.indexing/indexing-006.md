# Phân tích lỗi 404 mềm, nội dung thiếu và phản hồi không nhất quán

Một URL có thể truy cập được nhưng vẫn không được công cụ tìm kiếm lập chỉ mục. Một trong những nguyên nhân thường gặp là trang trả mã HTTP không phản ánh đúng nội dung: trang báo “không tìm thấy” nhưng máy chủ trả `200 OK`, trang có nội dung thật lại trả `404`, hoặc crawler nhận một phiên bản khác với người dùng. Những tình huống này làm công cụ tìm kiếm khó xác định tài nguyên có tồn tại và có giá trị hay không.

**Soft 404 (lỗi 404 mềm)** là trường hợp URL trả về phản hồi có vẻ thành công, thường là `200 OK`, nhưng nội dung cho thấy trang không tồn tại, không có dữ liệu hoặc không đáp ứng được yêu cầu. Một số chuyển hướng đến trang không liên quan cũng có thể bị đánh giá tương tự. **Thin content (nội dung mỏng/thiếu)** là trang có quá ít thông tin hữu ích, nội dung lặp lại hoặc không đáp ứng đủ nhu cầu. **Phản hồi không nhất quán** là tình trạng cùng một URL có mã trạng thái, nội dung hoặc chỉ thị khác nhau tùy thời điểm, user-agent, cookie, khu vực, cache hay quá trình render.

Ba vấn đề có liên quan nhưng không đồng nghĩa. Trang mỏng không tự động là soft 404; trang trả `404 Not Found` đúng cách không phải soft 404; và phản hồi không nhất quán có thể làm phát sinh soft 404 hoặc lỗi lập chỉ mục khác. Cần kiểm tra đồng thời mã HTTP, nội dung thực tế, HTML sau render, header, canonical, robots và dữ liệu máy chủ trước khi quyết định sửa.

## 1. Phân biệt 404 thật, soft 404 và nội dung mỏng

### 1.1. 404 thật (hard 404)

`404 Not Found` là mã trạng thái HTTP cho biết máy chủ không tìm thấy tài nguyên tại URL được yêu cầu. Khi một trang đã bị xóa, URL gõ sai hoặc tài nguyên chưa từng tồn tại, trả `404` thường là cách thể hiện đúng.

Một trang 404 tùy chỉnh vẫn có thể có thiết kế đẹp, menu, ô tìm kiếm và gợi ý nội dung liên quan. Điều quan trọng là phản hồi HTTP vẫn phải là `404`, thay vì `200 OK` chỉ vì máy chủ đã render một trang HTML hoàn chỉnh.

Ví dụ phản hồi đúng:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
```

Nội dung trang có thể giải thích rằng địa chỉ không tồn tại và giúp người dùng quay lại danh mục hoặc tìm nội dung khác. Trang 404 hữu ích không cần phải để trống.

### 1.2. Soft 404

Soft 404 thường xảy ra khi URL trả `200 OK` nhưng nội dung cho thấy tài nguyên không có thật hoặc không cung cấp nội dung đáng kể. Ví dụ:

- URL sản phẩm không tồn tại nhưng template vẫn trả trang trắng với mã `200`.
- Trang danh mục không có sản phẩm, không có nội dung giải thích và chỉ hiển thị thông báo “không tìm thấy kết quả”.
- URL bài viết sai slug nhưng ứng dụng trả về trang “Bài viết không tồn tại” với mã `200`.
- Một URL cũ chuyển hướng đến trang chủ hoặc danh mục chung không liên quan.
- JavaScript tải khung giao diện thành công nhưng API dữ liệu lỗi, khiến người dùng chỉ thấy một trang rỗng trong khi HTTP chính vẫn là `200`.

Công cụ tìm kiếm có thể nhận diện những trang như vậy là soft 404 và không lập chỉ mục chúng. Trạng thái được báo cáo trong công cụ quản trị tìm kiếm là tín hiệu chẩn đoán; cần kiểm tra URL và phản hồi thực tế để xác định nguyên nhân.

### 1.3. Thin content (nội dung mỏng)

Thin content mô tả trang có giá trị thông tin thấp so với nhu cầu mà trang muốn đáp ứng. Trang có thể trả `200 OK` hoàn toàn hợp lệ nhưng vẫn thiếu nội dung hữu ích.

Ví dụ:

- Nhiều trang địa phương chỉ thay tên quận/huyện, còn nội dung giống hệt nhau và không có thông tin phục vụ từng khu vực.
- Trang danh mục chỉ có một câu mô tả chung, không giúp người dùng phân biệt sản phẩm hoặc lựa chọn.
- Trang sản phẩm thiếu thông số, tình trạng, hình ảnh, chính sách hoặc thông tin cần thiết để quyết định.
- Bài viết lặp lại thông tin phổ biến, không giải thích câu hỏi cụ thể và không có dữ liệu, ví dụ hoặc hướng dẫn cần thiết.
- Trang tag hoặc bộ lọc có một vài kết quả không tạo thành nhóm nội dung hữu ích.

Không có ngưỡng số từ cố định để xác định thin content. Một trang có ít chữ vẫn có thể hữu ích nếu đáp ứng trọn vẹn nhu cầu, chẳng hạn trang tra cứu trạng thái đơn hàng hoặc trang thông số ngắn nhưng chính xác. Ngược lại, bài rất dài vẫn có thể mỏng về giá trị nếu chỉ lặp ý và không giải quyết câu hỏi.

### 1.4. So sánh ba trường hợp

| Trường hợp | HTTP status thường gặp | Nội dung | Vấn đề chính |
|---|---|---|---|
| 404 thật | `404` hoặc `410` | Báo tài nguyên không tồn tại/đã bị gỡ | Phản hồi phù hợp nếu URL thực sự không còn |
| Soft 404 | Thường `200`; đôi khi chuyển hướng không phù hợp | Trang lỗi, rỗng hoặc không liên quan | Mã phản hồi không phản ánh trạng thái thực |
| Thin content | Thường `200` | Có nội dung nhưng ít giá trị hoặc không đủ đáp ứng nhu cầu | Chất lượng và mức độ hữu ích thấp |

Không nên chỉ dựa vào mã HTTP để kết luận chất lượng. Cần xem mã trạng thái, nội dung và mục đích của URL cùng lúc.

## 2. Vì sao soft 404 ảnh hưởng đến lập chỉ mục?

Công cụ tìm kiếm cần xác định URL có đại diện cho một tài nguyên thực, có nội dung và có ích cho người tìm kiếm hay không. Nếu máy chủ trả `200` cho một trang không tồn tại, hệ thống nhận được tín hiệu kỹ thuật rằng request thành công nhưng nội dung lại cho thấy ngược lại.

Điều này có thể dẫn đến:

- URL không được lập chỉ mục vì hệ thống đánh giá trang không có nội dung đủ điều kiện.
- Trang đã index trước đó bị loại khỏi chỉ mục sau khi nội dung trở thành rỗng hoặc lỗi.
- Crawler tiếp tục yêu cầu URL không có giá trị vì máy chủ vẫn trả thành công.
- Báo cáo indexability khó hiểu vì mã HTTP và trạng thái nội dung không đồng nhất.
- Người dùng vào từ kết quả tìm kiếm gặp trang không đáp ứng kỳ vọng.

Soft 404 không đồng nghĩa website bị phạt. Đây thường là vấn đề chất lượng phản hồi hoặc cách quản lý vòng đời URL. Hãy xử lý nguyên nhân ở ứng dụng, dữ liệu, template hoặc hạ tầng.

## 3. Nguyên nhân thường tạo ra soft 404

### 3.1. Trang không tồn tại nhưng template luôn trả 200

Một số hệ thống dùng cùng một template cho cả trang hợp lệ và trang lỗi. Khi không tìm thấy bản ghi, template vẫn render header, footer và thông báo lỗi, sau đó máy chủ trả `200 OK`.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html
```

```html
<main>
  <h1>Không tìm thấy sản phẩm</h1>
  <p>Sản phẩm này không tồn tại hoặc đã bị gỡ.</p>
</main>
```

Nội dung hiển thị rõ ràng là lỗi, nhưng mã HTTP lại nói request thành công. Với URL sản phẩm không tồn tại, ứng dụng nên trả `404` hoặc `410` tùy trạng thái tài nguyên.

### 3.2. Trang danh mục hoặc bộ lọc không có kết quả

Bộ lọc có thể tạo URL cho tổ hợp không có sản phẩm. Nếu trang chỉ hiện “Không có kết quả” và trả `200`, công cụ tìm kiếm có thể nhận diện là soft 404.

Cần phân biệt:

- Danh mục có thật nhưng tạm thời hết hàng: có thể giữ trang `200` nếu trang vẫn cung cấp thông tin danh mục, lựa chọn thay thế và giá trị hữu ích.
- Tổ hợp lọc ngẫu nhiên không có sản phẩm: thường không nên tạo landing page indexable; cần kiểm soát URL và phản hồi phù hợp.
- Danh mục không tồn tại: trả `404` hoặc redirect nếu có danh mục thay thế thực sự tương đương.

Không nên trả `404` cho mọi bộ lọc rỗng một cách máy móc, vì một số URL là trạng thái giao diện mà người dùng vẫn cần sử dụng. Chính sách phụ thuộc vào việc URL có đại diện cho tài nguyên độc lập hay không.

### 3.3. Redirect đến trang không liên quan

Khi xóa sản phẩm hoặc bài viết, một số website chuyển tất cả URL cũ về trang chủ. Người dùng không nhận được nội dung tương đương, còn công cụ tìm kiếm có thể xem chuyển hướng là soft 404.

Chỉ nên redirect khi có trang thay thế đáp ứng gần tương đương nhu cầu ban đầu. Nếu không có trang phù hợp, trả `404` hoặc `410` thường chính xác hơn.

### 3.4. API hoặc JavaScript không tải được dữ liệu

Website dùng client-side rendering có thể trả một HTML shell với mã `200`, sau đó gọi API để tải sản phẩm hoặc bài viết. Nếu API lỗi, trả danh sách rỗng hoặc không có dữ liệu, người dùng và crawler có thể chỉ thấy trang trống.

Các nguyên nhân thường gặp:

- API trả `404`, `403`, `429` hoặc `5xx` nhưng frontend không xử lý trạng thái.
- API trả `200` cùng JSON rỗng dù ID tài nguyên không tồn tại.
- JavaScript lỗi hoặc phụ thuộc vào thao tác người dùng mới tải nội dung chính.
- Request bị chặn bởi CORS, firewall, cookie hoặc cơ chế chống bot.
- Dữ liệu chỉ được tải khi cuộn hoặc nhấp mà không có đường dẫn crawlable phù hợp.

Nên kiểm tra cả phản hồi HTML ban đầu, request API, console, network và trang sau render. Với URL nội dung không tồn tại, máy chủ hoặc tầng render nên trả mã trạng thái phù hợp ngay trong response chính khi có thể.

### 3.5. Dữ liệu sản phẩm hoặc CMS không đồng bộ

URL có thể còn tồn tại trong sitemap hoặc liên kết nội bộ nhưng bản ghi sản phẩm đã bị xóa khỏi PIM/CMS. Template nhận URL hợp lệ nhưng không tìm thấy dữ liệu, rồi vẫn trả `200`.

Cần đồng bộ vòng đời dữ liệu:

- Khi xóa hoặc ngừng bán, xác định trang sẽ giữ, thay thế, redirect hay gỡ.
- Cập nhật sitemap và liên kết nội bộ.
- Xóa URL khỏi feed hoặc module sinh liên kết nếu không còn hợp lệ.
- Không để cache giữ bản ghi rỗng hoặc trạng thái cũ.

## 4. Nhận diện nội dung thiếu và trang chất lượng thấp

Không phải trang nào ít chữ cũng là thin content. Cần đánh giá mức độ đáp ứng nhu cầu, tính độc đáo, độ chính xác và giá trị sử dụng.

### 4.1. Các dấu hiệu cần rà soát

- Nội dung không trả lời câu hỏi chính mà tiêu đề hoặc truy vấn gợi ra.
- Nhiều trang dùng cùng một đoạn mô tả và chỉ thay một vài từ.
- Thiếu thông tin đặc thù như thông số, điều kiện, giá, quy trình hoặc phạm vi dịch vụ.
- Trang chỉ có danh sách liên kết hoặc sản phẩm mà không có ngữ cảnh cần thiết cho người dùng.
- Nội dung được tạo tự động từ template nhưng không có giá trị riêng.
- Trang có nhiều đoạn lặp, câu chung chung hoặc thông tin không kiểm chứng.
- Không có thông tin cần thiết để so sánh, đánh giá hoặc thực hiện bước tiếp theo.
- Nội dung đã lỗi thời hoặc mâu thuẫn với sản phẩm/chính sách hiện tại.

### 4.2. Đánh giá theo ý định tìm kiếm

Hãy xác định người dùng muốn hoàn thành việc gì:

| Ý định | Ví dụ nhu cầu | Nội dung cần có |
|---|---|---|
| Thông tin | Hiểu máy lọc nước RO hoạt động ra sao | Nguyên lý, thuật ngữ, điều kiện và giới hạn |
| Hướng dẫn | Tự kiểm tra model hoặc thay lõi | Các bước, công cụ, cảnh báo, hình minh họa và trường hợp cần chuyên gia |
| Thương mại | So sánh các loại máy lọc nước | Tiêu chí, thông số, chi phí, điểm khác biệt và giới hạn |
| Giao dịch | Mua một model cụ thể | Giá, tồn kho, thông số, giao hàng, bảo hành và hành động mua |
| Địa phương | Tìm dịch vụ bảo trì gần nơi ở | Khu vực phục vụ thật, quy trình, thông tin liên hệ và điều kiện dịch vụ |

Một trang có thể ngắn nếu nhiệm vụ đơn giản. Điều quan trọng là người dùng có thể hoàn thành nhiệm vụ mà không phải tìm lại cùng thông tin ở nơi khác.

### 4.3. Kiểm tra tính độc đáo và thông tin thực tế

Với từng URL, hỏi:

- Trang có thông tin riêng nào ngoài các câu mẫu?
- Có dữ liệu sản phẩm, ví dụ, hình ảnh, hướng dẫn hoặc bằng chứng đáng tin không?
- Có khác biệt thực sự so với trang cùng loại không?
- Các thông tin có chính xác và còn hiệu lực không?
- Người đọc có thể dùng nội dung để đưa ra quyết định hoặc thực hiện nhiệm vụ không?

Không thêm văn bản dài chỉ để tăng số từ. Bổ sung thông tin có ích, chẳng hạn thông số, điều kiện áp dụng, quy trình, so sánh hoặc câu hỏi thực tế.

### 4.4. Phân biệt thin content với nội dung trùng lặp

Thin content thường thiếu giá trị; duplicate content là nhiều URL có nội dung giống hoặc rất tương tự. Một trang có thể vừa mỏng vừa trùng lặp, nhưng cách xử lý có thể khác:

- Nếu một trang có thể bổ sung thông tin riêng, hãy cải thiện nội dung.
- Nếu nhiều URL cùng đáp ứng một ý định và không có lý do tồn tại riêng, cân nhắc hợp nhất và redirect phù hợp.
- Nếu URL chỉ là biến thể kỹ thuật, dùng canonical hoặc chuẩn hóa URL theo đúng bản chất.
- Nếu trang không còn giá trị và không có thay thế, trả `404` hoặc `410`.

## 5. Phản hồi không nhất quán là gì?

Phản hồi không nhất quán xảy ra khi cùng một URL không trả về trạng thái và nội dung ổn định trong những lần request có điều kiện tương đương. Ví dụ, người dùng thấy trang sản phẩm nhưng crawler nhận trang trống; một request trả `200` trong khi request khác trả `404`; hoặc CDN lưu bản lỗi rồi tiếp tục phân phối cho các lượt truy cập sau.

### 5.1. Các dạng không nhất quán phổ biến

| Dạng | Biểu hiện | Nguyên nhân có thể |
|---|---|---|
| Theo user-agent | Bot và trình duyệt nhận nội dung khác nhau | Chặn bot, cấu hình server, cloaking ngoài ý muốn hoặc cố ý |
| Theo cookie/session | URL hoạt động khi đăng nhập nhưng trả trang rỗng khi không có cookie | Nội dung phụ thuộc phiên hoặc quyền truy cập |
| Theo vị trí/ngôn ngữ | Người dùng ở các quốc gia nhận nội dung hoặc redirect khác nhau | Geo routing, locale detection, cache key thiếu biến |
| Theo thời điểm | Lúc trả `200`, lúc `5xx` hoặc `404` | Hệ thống không ổn định, deploy, database hoặc upstream lỗi |
| Theo cache/CDN | Máy chủ gốc đúng nhưng CDN trả bản cũ | Cache key, TTL, purge hoặc header cache sai |
| Theo phương thức request | `HEAD` và `GET` trả mã hoặc header khác nhau | Server xử lý method không nhất quán |
| Theo render | HTML ban đầu có nội dung nhưng sau render biến mất, hoặc ngược lại | JavaScript, API, hydration hoặc lỗi tài nguyên |
| Theo canonical/robots | Các phiên bản cùng trang gửi chỉ thị khác nhau | Template, plugin hoặc cấu hình locale không đồng nhất |

### 5.2. Vì sao điều này gây khó cho indexing?

Công cụ tìm kiếm có thể truy cập trang ở một thời điểm và nhận trạng thái khác với lần trước. Nếu trạng thái không ổn định, hệ thống khó xác định URL có thực sự tồn tại, có nội dung hay đã bị gỡ. Điều này có thể dẫn đến:

- URL bị phân loại sai là lỗi hoặc soft 404.
- Nội dung được crawl không giống nội dung người dùng thấy.
- Canonical hoặc robots directive được đọc không nhất quán.
- Trang quan trọng bị bỏ khỏi chỉ mục hoặc được cập nhật chậm.
- Báo cáo lỗi thay đổi theo thời gian, khó tái hiện.

### 5.3. Không phục vụ nội dung khác nhau có chủ đích cho crawler

Không nên nhận diện Googlebot chỉ để gửi cho bot một nội dung khác nhằm thao túng kết quả tìm kiếm. Cấu hình cần bảo đảm crawler và người dùng nhận nội dung chính tương đương, ngoại trừ khác biệt hợp lý về trình bày hoặc cá nhân hóa không làm thay đổi bản chất nội dung.

Nếu có cơ chế bảo vệ bot, WAF hoặc rate limit, hãy kiểm tra để crawler hợp lệ không bị chặn nhầm. Xác minh crawler bằng phương pháp phù hợp, không chỉ dựa trên chuỗi user-agent có thể giả mạo.

## 6. Kiểm tra mã HTTP và nội dung thực tế

Mã HTTP cần phản ánh đúng trạng thái của tài nguyên. Chọn mã trước khi điều chỉnh template hoặc nội dung.

### 6.1. Bảng chọn HTTP status

| Trạng thái tài nguyên | Mã thường phù hợp | Ghi chú |
|---|---|---|
| Trang tồn tại và hoạt động bình thường | `200 OK` | Nội dung phải thực sự có và đáp ứng mục đích URL |
| URL không tồn tại | `404 Not Found` | Dùng cho URL sai hoặc tài nguyên không có |
| Tài nguyên đã bị gỡ vĩnh viễn, không có thay thế | `410 Gone` | Thể hiện rõ tài nguyên đã biến mất |
| Tài nguyên chuyển vĩnh viễn sang URL tương đương | `301` hoặc `308` | Redirect đến trang thay thế phù hợp |
| Chuyển hướng tạm thời | `302` hoặc `307` | Dùng khi thay đổi chỉ là tạm thời |
| Máy chủ tạm thời không thể phục vụ | `503 Service Unavailable` | Có thể kèm `Retry-After` nếu dự kiến thời điểm phục hồi |
| Lỗi máy chủ ngoài dự kiến | `500` hoặc mã `5xx` phù hợp | Cần điều tra hạ tầng/ứng dụng, không giả làm 404 |
| Không được phép truy cập | `401` hoặc `403` tùy cơ chế | Kiểm tra quyền và không dùng thay cho trang nội dung công khai |

Không trả `200 OK` cho mọi trường hợp chỉ vì muốn hiển thị một trang HTML. Không trả `404` cho trang đang tồn tại chỉ vì dữ liệu tạm thời chưa tải được.

### 6.2. Trang 404 tùy chỉnh vẫn phải trả 404

Ví dụ:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
```

```html
<main>
  <h1>Không tìm thấy trang</h1>
  <p>Địa chỉ này có thể đã thay đổi hoặc không còn tồn tại.</p>
  <a href="/">Quay về trang chủ</a>
  <a href="/huong-dan/">Xem thư viện hướng dẫn</a>
</main>
```

Người dùng vẫn có thể điều hướng tiếp, trong khi mã HTTP phản ánh đúng rằng URL hiện tại không tồn tại.

### 6.3. Không dùng redirect đại trà về trang chủ

Nếu sản phẩm cũ được thay bằng model mới tương đương, redirect có thể hợp lý. Nếu không có sản phẩm thay thế, redirect về trang chủ thường không đáp ứng ý định ban đầu và có thể bị xem là soft 404.

Hãy chọn:

- Redirect đến trang thay thế có quan hệ rõ ràng.
- Giữ trang lưu trữ nếu nội dung vẫn hữu ích.
- Trả `404` hoặc `410` nếu không còn tài nguyên và không có thay thế.

### 6.4. Phân biệt lỗi tạm thời và lỗi vĩnh viễn

Nếu database hoặc dịch vụ upstream tạm thời không hoạt động, không nên trả `404` cho hàng loạt URL hợp lệ. Dùng mã `5xx` phù hợp, thường là `503` khi dịch vụ tạm thời không sẵn sàng, để thể hiện đúng trạng thái. Khi hệ thống phục hồi, URL có thể tiếp tục trả `200`.

## 7. Quy trình chẩn đoán soft 404 và phản hồi không nhất quán

### 7.1. Bước 1: Xác định URL và trạng thái trong báo cáo

Thu thập:

- URL chính xác, gồm giao thức, hostname, đường dẫn và tham số.
- Trạng thái trong Search Console hoặc công cụ quản trị tìm kiếm.
- Lần crawl gần nhất và thông tin phản hồi nếu có.
- Loại trang: sản phẩm, danh mục, bài viết, trang địa phương, tìm kiếm nội bộ hay trang chức năng.
- Thời điểm bắt đầu lỗi và các lần deploy/thay đổi dữ liệu liên quan.

Không chỉ lấy URL từ báo cáo. Hãy nhóm chúng theo template hoặc pattern để tìm lỗi có tính hệ thống.

### 7.2. Bước 2: Kiểm tra GET và HEAD

Kiểm tra phản hồi HTTP từ bên ngoài. Ví dụ dùng `curl`:

```bash
curl -sS -D - -o /dev/null https://example.com/san-pham/model-khong-ton-tai/
curl -I https://example.com/san-pham/model-khong-ton-tai/
```

Lệnh đầu gửi request GET và hiển thị response header; lệnh thứ hai kiểm tra HEAD. Không phải server nào cũng xử lý HEAD giống GET, vì vậy cần xem phản hồi GET là chính khi xác định nội dung người dùng nhận được.

Ghi nhận:

- Status code.
- Redirect chain và URL cuối.
- `Content-Type`.
- `Cache-Control`, `Age` hoặc header CDN liên quan.
- `X-Robots-Tag` nếu có.
- Thời gian phản hồi và lỗi kết nối.

### 7.3. Bước 3: So sánh nội dung và HTML sau render

Kiểm tra cả:

- HTML ban đầu từ server.
- DOM sau khi JavaScript chạy.
- Nội dung hiển thị cho người dùng chưa đăng nhập.
- Nội dung hiển thị trên mobile và desktop.
- Request API cung cấp dữ liệu chính.
- Meta robots, canonical và các thẻ liên quan.

Nếu HTML ban đầu chỉ có app shell nhưng nội dung chính phụ thuộc API, hãy xác minh crawler có thể tải và render tài nguyên cần thiết. Nếu API lỗi, cần xử lý trạng thái trong response chính thay vì để trang thành công giả.

### 7.4. Bước 4: So sánh nhiều điều kiện request

Thử các trường hợp cần thiết:

- Trình duyệt thông thường và crawler đã xác minh.
- Có và không có cookie/session.
- Các locale hoặc khu vực phục vụ chính.
- Trước và sau khi purge cache.
- Nhiều thời điểm khác nhau nếu lỗi không ổn định.
- GET và HEAD nếu hệ thống có xử lý riêng.

Không cần tạo mọi tổ hợp thử nghiệm. Chọn điều kiện dựa trên cách website định tuyến, cá nhân hóa và cache.

### 7.5. Bước 5: Xác định nguồn lỗi

Phân loại nguyên nhân:

- Router không tìm thấy tài nguyên nhưng vẫn trả 200.
- Template lỗi không đặt đúng status code.
- CMS/PIM thiếu bản ghi hoặc đồng bộ chậm.
- API trả dữ liệu rỗng hoặc lỗi.
- JavaScript không render nội dung chính.
- CDN cache sai status hoặc nội dung.
- WAF/rate limit chặn crawler.
- Geo redirect hoặc locale fallback không nhất quán.
- Dữ liệu hết hàng hoặc bị gỡ nhưng URL chưa có chính sách vòng đời.

### 7.6. Bước 6: Sửa và kiểm tra lại

- Sửa mã HTTP theo trạng thái thật của tài nguyên.
- Bổ sung nội dung hữu ích nếu URL vẫn cần tồn tại.
- Hợp nhất hoặc redirect nếu có trang thay thế tương đương.
- Cập nhật sitemap và liên kết nội bộ.
- Xóa cache hoặc điều chỉnh cache key nếu phản hồi bị lưu sai.
- Kiểm tra crawler truy cập lại và trạng thái index sau đó.

## 8. Chẩn đoán theo loại trang

### 8.1. Trang sản phẩm hết hàng

Không phải sản phẩm hết hàng là trang không tồn tại. Nếu sản phẩm vẫn được bán lại, có thông tin kỹ thuật hoặc có nhu cầu tham khảo, có thể giữ `200 OK` và cập nhật trạng thái hết hàng.

Trang nên cung cấp:

- Trạng thái tồn kho chính xác.
- Thông tin sản phẩm và thông số còn hiệu lực.
- Dự kiến có hàng lại nếu doanh nghiệp có căn cứ.
- Sản phẩm thay thế thực sự tương đương.
- Cách nhận thông báo hoặc liên hệ nếu phù hợp.

Nếu sản phẩm đã ngừng bán vĩnh viễn:

- Redirect khi có model thay thế tương đương và đáp ứng cùng nhu cầu.
- Giữ trang lưu trữ nếu nó còn giá trị tham khảo và có thông tin rõ về trạng thái.
- Trả `404` hoặc `410` khi không còn giá trị và không có trang thay thế.

Không để template trả trang trắng `200` chỉ vì tồn kho bằng 0.

### 8.2. Trang danh mục rỗng

Một danh mục có thể tạm thời không có sản phẩm vì hết hàng, thay đổi nguồn cung hoặc đang cập nhật. Hãy quyết định dựa trên trạng thái thực:

- Nếu danh mục vẫn là nhóm sản phẩm thật và có nội dung hữu ích, giữ `200`, giải thích tình trạng và cung cấp lựa chọn liên quan.
- Nếu URL danh mục không còn tồn tại, trả `404` hoặc redirect đến danh mục thay thế tương đương.
- Nếu một tổ hợp facet ngẫu nhiên không có kết quả, kiểm soát URL để không tạo hàng loạt landing page rỗng.

### 8.3. Trang bài viết đã xóa

- Nếu bài được chuyển sang URL mới và nội dung tương đương, redirect vĩnh viễn.
- Nếu bài đã được hợp nhất vào một bài tổng hợp, redirect khi trang tổng hợp thực sự đáp ứng nhu cầu cũ.
- Nếu bài không còn và không có thay thế, trả `404` hoặc `410`.
- Nếu nội dung chỉ cần cập nhật, giữ URL và sửa thông tin thay vì tạo URL mới không cần thiết.

### 8.4. Trang địa phương hoặc trang theo biến thể

Nhiều trang địa phương chỉ thay tên thành phố nhưng không có thông tin khác biệt. Đây có thể là thin content hoặc trang doorway. Hãy chỉ duy trì URL khi có dịch vụ thực, thông tin địa phương có ích, phạm vi phục vụ rõ và nội dung phù hợp. Không tạo hàng loạt trang cho khu vực doanh nghiệp không hoạt động.

### 8.5. Trang phân trang và bộ lọc

- Trang phân trang ngoài phạm vi cần trả trạng thái phù hợp, không trả `200` với danh sách rỗng cho mọi giá trị page.
- Bộ lọc có kết quả rỗng cần được xử lý theo chính sách URL và mục đích người dùng.
- Không index mọi tổ hợp bộ lọc.
- Giữ URL phân trang ổn định cho những trang có nội dung cần được khám phá.

## 9. Phản hồi không nhất quán do cache, CDN và hạ tầng

Một URL có thể đúng ở máy chủ gốc nhưng sai khi đi qua cache hoặc CDN. Cần kiểm tra toàn bộ đường đi của request.

### 9.1. Cache lưu sai status hoặc nội dung

Ví dụ, khi sản phẩm chưa được đồng bộ, server trả trang lỗi `404`. CDN cache phản hồi đó quá lâu. Sau khi sản phẩm được tạo, máy chủ gốc đã trả `200` nhưng CDN vẫn trả `404`.

Trường hợp ngược lại cũng có thể xảy ra: CDN cache trang `200` rỗng rồi tiếp tục phân phối sau khi dữ liệu đã được khôi phục.

Kiểm tra:

- Cache key có bao gồm những biến thực sự làm thay đổi nội dung không?
- CDN có cache 404/5xx không và trong bao lâu?
- Có purge cache khi cập nhật sản phẩm hoặc nội dung không?
- Header `Vary` có phù hợp với ngôn ngữ hoặc loại nội dung không?
- Có khác biệt giữa response từ origin và edge không?

### 9.2. WAF và rate limiting

Firewall ứng dụng web hoặc cơ chế chống bot có thể trả `403`, `429` hoặc challenge cho crawler. Nếu crawler hợp lệ bị chặn, trang có thể bị báo lỗi truy cập hoặc không thể cập nhật index.

Hãy kiểm tra log WAF, xác minh crawler và điều chỉnh chính sách phù hợp. Không nên tắt toàn bộ bảo vệ chỉ để crawler truy cập; cần cho phép đúng crawler và URL công khai trong phạm vi cần thiết.

### 9.3. Lỗi database hoặc dịch vụ upstream

Nếu dữ liệu không tải được tạm thời, ứng dụng không nên chuyển mọi URL hợp lệ thành 404 hoặc trang rỗng 200. Cần trả mã `5xx` phù hợp và ghi log lỗi để phân biệt sự cố hệ thống với tài nguyên không tồn tại.

### 9.4. Locale và geo routing

Chuyển hướng theo IP hoặc ngôn ngữ có thể khiến crawler nhận URL khác với URL người dùng mong đợi. Hãy cung cấp URL phiên bản thị trường rõ ràng, tránh redirect bắt buộc không cho truy cập phiên bản khác và bảo đảm canonical/hreflang phù hợp.

Nếu một phiên bản ngôn ngữ chưa có nội dung, không trả trang dịch máy rỗng hoặc trang fallback không liên quan với `200`. Có thể giữ lựa chọn ngôn ngữ, thông báo phiên bản chưa có hoặc xử lý URL theo chính sách nội dung thực tế.

## 10. Cải thiện trang mỏng mà không tạo nội dung dư thừa

Khi URL vẫn có mục đích và nhu cầu, hãy cải thiện phần thiếu thay vì chỉ thêm văn bản chung chung.

### 10.1. Bổ sung thông tin theo loại trang

| Loại trang | Thông tin có thể bổ sung |
|---|---|
| Sản phẩm | Thông số xác minh, ảnh thật, tình trạng, tương thích, bảo hành, hướng dẫn và chi phí liên quan |
| Danh mục | Tiêu chí chọn, khác biệt giữa nhóm, bộ lọc hữu ích, câu hỏi thường gặp và sản phẩm thực tế |
| Bài hướng dẫn | Các bước, điều kiện, cảnh báo, ví dụ, hình minh họa, lỗi thường gặp và nguồn |
| Dịch vụ | Phạm vi, quy trình, khu vực, điều kiện, thời gian, chi phí hoặc cách báo giá |
| Trang địa phương | Địa chỉ/địa bàn phục vụ thật, đội ngũ, điều kiện tiếp nhận và thông tin địa phương hữu ích |
| Trang nghiên cứu | Phương pháp, nguồn dữ liệu, kết quả, giới hạn và người kiểm chứng |

### 10.2. Hợp nhất trang có nội dung chồng lấn

Nếu nhiều URL chỉ có vài khác biệt nhỏ nhưng cùng đáp ứng một ý định, có thể hợp nhất:

1. So sánh truy vấn, nội dung, traffic, backlinks và chuyển đổi.
2. Chọn URL chính hoặc xây trang tổng hợp tốt hơn.
3. Chuyển phần thông tin độc đáo có giá trị sang trang chính.
4. Redirect URL cũ khi trang đích thay thế tương đương.
5. Cập nhật liên kết nội bộ, canonical và sitemap.
6. Theo dõi lỗi redirect và trạng thái index.

Không hợp nhất chỉ vì hai trang có từ khóa giống nhau; cần xem ý định và nhiệm vụ người dùng.

### 10.3. Khi nên gỡ thay vì cải thiện

Gỡ nội dung khi trang không còn mục đích, không có nhu cầu đáng kể, không thể xác minh hoặc cập nhật và không có giá trị tham khảo. Trước khi gỡ, kiểm tra liên kết bên ngoài, traffic giới thiệu, chuyển đổi và vai trò hỗ trợ khách hàng.

Không giữ trang rỗng `200` chỉ để tránh mất URL. Một mã `404` hoặc `410` chính xác tốt hơn một trang lỗi giả thành công.

## 11. Quy trình kiểm tra trong Search Console và công cụ crawl

### 11.1. Search Console

Trong báo cáo Page indexing, xem các nhóm như Soft 404, Not found (404), Server error (5xx), Crawled – currently not indexed hoặc các trạng thái loại trừ liên quan. Tên và cách nhóm báo cáo có thể thay đổi theo phiên bản giao diện.

Với URL mẫu:

- Dùng URL Inspection để xem trạng thái được báo cáo.
- Kiểm tra lần crawl gần nhất và trạng thái phản hồi.
- Xem URL có bị robots block hoặc có chỉ thị noindex không.
- Kiểm tra canonical do website khai báo và canonical Google chọn nếu công cụ cung cấp.
- Dùng Live Test để kiểm tra khả năng truy cập hiện tại, nhưng nhớ rằng live test không đồng nghĩa chỉ mục đã cập nhật.

### 11.2. Công cụ crawl website

Thiết lập crawl để thu thập:

- URL và status code.
- Redirect chain.
- Title, H1 và nội dung chính.
- Canonical, meta robots và X-Robots-Tag nếu công cụ hỗ trợ.
- Số lượng từ hoặc độ dài nội dung như tín hiệu sàng lọc, không phải ngưỡng kết luận.
- Liên kết nội bộ và trang nguồn dẫn đến URL.
- URL trong sitemap nhưng không crawl được.

Nhóm kết quả theo template và pattern để tìm lỗi hệ thống. Không cần đọc thủ công từng URL nếu hàng nghìn trang cùng dùng một template; hãy lấy mẫu đại diện và xác minh nguyên nhân ở tầng tạo trang.

### 11.3. Server logs

Log giúp xác nhận crawler thực sự đã yêu cầu URL nào, lúc nào và nhận mã gì. Phân tích:

- Tần suất request theo URL hoặc pattern.
- Status code theo thời gian.
- Request lặp vào trang lỗi hoặc trang rỗng.
- Khác biệt giữa crawler và người dùng.
- Tỷ lệ request đến URL chuẩn so với URL biến thể.
- Các đợt 5xx hoặc 429 trùng thời điểm deploy/cache.

Xác minh crawler trước khi phân tích theo user-agent; chuỗi user-agent có thể bị giả mạo.

## 12. Ví dụ thực hành: xử lý một nhóm soft 404 trên website thương mại điện tử

Giả sử website bán máy lọc nước có 500 URL sản phẩm cũ. Sau khi đồng bộ PIM, nhiều model đã bị ngừng bán. Một số URL vẫn trả `200 OK` nhưng nội dung chỉ hiện “Sản phẩm không tồn tại”. Search Console ghi nhận một nhóm URL là Soft 404.

### 12.1. Kiểm kê trạng thái sản phẩm

Nhóm SEO và sản phẩm phân loại:

| Nhóm | Trạng thái thực tế | Hướng xử lý |
|---|---|---|
| Model tạm hết hàng | Có kế hoạch nhập lại | Giữ trang `200`, cập nhật tồn kho và thông tin hữu ích |
| Model ngừng bán, có model thay thế tương đương | Có trang model mới đáp ứng cùng nhu cầu | Redirect đến trang thay thế phù hợp |
| Model ngừng bán, không có thay thế | Không còn sản phẩm và không có nội dung tham khảo cần giữ | Trả `404` hoặc `410` |
| Model vẫn bán nhưng API lỗi | Dữ liệu có trong PIM nhưng không tải được trên trang | Sửa API/render; không trả 404 hoặc trang rỗng giả |
| Model có trang lưu trữ hữu ích | Không bán nhưng người dùng cần tài liệu kỹ thuật | Giữ `200` với trạng thái ngừng bán, thông tin lưu trữ và lựa chọn liên quan |

### 12.2. Sửa nguyên nhân ở ứng dụng

Trước đây router không phân biệt bản ghi không tồn tại và API tạm thời lỗi. Khi không có dữ liệu, template luôn trả `200`.

Nhóm kỹ thuật thay đổi logic:

- Không tìm thấy Product ID: trả `404`.
- Product ID đã bị gỡ vĩnh viễn và có quy tắc lưu trạng thái: quyết định `410` hoặc redirect theo mapping.
- API tạm thời không sẵn sàng: trả `503` hoặc lỗi `5xx` phù hợp.
- Sản phẩm còn tồn tại nhưng hết hàng: trả `200` và hiển thị trạng thái tồn kho.
- Sản phẩm có trang lưu trữ: trả `200` với nội dung thực tế, nêu rõ trạng thái và thông tin tham khảo.

### 12.3. Kiểm tra sau triển khai

1. Crawl lại nhóm 500 URL.
2. So sánh mã HTTP với trạng thái sản phẩm trong PIM.
3. Kiểm tra trang 404 tùy chỉnh có thực sự trả `404`.
4. Kiểm tra redirect chỉ đến model thay thế tương đương.
5. Kiểm tra trang hết hàng vẫn có nội dung và thông tin chính xác.
6. Kiểm tra API lỗi không còn tạo trang rỗng `200`.
7. Cập nhật sitemap và liên kết nội bộ.
8. Theo dõi log và báo cáo Page indexing sau khi crawler truy cập lại.

Mục tiêu là phản hồi đúng với trạng thái tài nguyên. Không đặt mục tiêu giảm số soft 404 bằng cách biến mọi URL thành `200` hoặc redirect tất cả về trang chủ.

## 13. Những sai lầm thường gặp

- **Trả 200 cho trang không tồn tại:** template hiển thị lỗi nhưng status vẫn thành công.
- **Trả 404 cho sự cố tạm thời:** database hoặc API lỗi khiến URL hợp lệ bị đánh dấu không tồn tại.
- **Redirect mọi URL cũ về trang chủ:** trang đích không đáp ứng ý định ban đầu.
- **Đánh đồng thin content với soft 404:** hai vấn đề cần chẩn đoán riêng.
- **Đo chất lượng bằng số từ:** thêm chữ không liên quan không làm trang hữu ích hơn.
- **Giữ trang sản phẩm hết hàng thành trang rỗng:** bỏ qua nhu cầu tham khảo và lựa chọn thay thế.
- **Không kiểm tra HTML sau render:** app shell trả 200 nhưng dữ liệu chính không tải.
- **Không kiểm tra cache/CDN:** phản hồi cũ tiếp tục được phân phối.
- **Chỉ thử trên trình duyệt đã đăng nhập:** crawler và khách chưa đăng nhập có thể nhận trạng thái khác.
- **Không đồng bộ sitemap và internal links:** URL đã gỡ vẫn được khai báo hoặc liên kết từ nhiều trang.
- **Coi trạng thái Search Console là nguyên nhân:** báo cáo là dấu hiệu cần điều tra, không thay thế kiểm tra response.
- **Yêu cầu xác thực quá mức với trang công khai:** WAF hoặc cookie làm crawler không truy cập được nội dung cần index.
- **Thay status code mà không kiểm tra mục đích URL:** xử lý hàng loạt có thể làm hỏng trang còn giá trị.

## 14. Checklist chẩn đoán và xử lý

- [ ] Xác định URL, loại trang, mục đích và trạng thái thực tế của tài nguyên.
- [ ] Phân biệt 404 thật, soft 404, thin content và lỗi phản hồi không nhất quán.
- [ ] Kiểm tra GET, status code, redirect và response header.
- [ ] Kiểm tra nội dung HTML ban đầu và DOM sau render.
- [ ] Kiểm tra request API, dữ liệu CMS/PIM và lỗi JavaScript.
- [ ] So sánh phản hồi theo crawler, cookie, locale, cache và thời điểm khi cần.
- [ ] Xác minh crawler hợp lệ và kiểm tra log WAF/CDN.
- [ ] Đối chiếu nội dung với ý định tìm kiếm và thông tin thực tế.
- [ ] Chọn `200`, `404`, `410`, redirect hoặc `5xx` theo đúng trạng thái tài nguyên.
- [ ] Bổ sung giá trị thực hoặc hợp nhất nội dung nếu trang vẫn cần tồn tại.
- [ ] Cập nhật sitemap, canonical và internal links sau khi thay đổi URL.
- [ ] Kiểm tra lại bằng crawl, log và Search Console sau lần crawl mới.
- [ ] Ghi owner, nguyên nhân, thay đổi và kết quả để tránh lỗi tái diễn.

## Kết luận

Soft 404 xảy ra khi phản hồi cho thấy URL thành công nhưng nội dung hoặc chuyển hướng lại cho thấy tài nguyên không tồn tại hay không có giá trị; thin content là vấn đề thiếu thông tin hữu ích; phản hồi không nhất quán khiến crawler và người dùng có thể nhận trạng thái khác nhau. Muốn xử lý đúng, hãy xác định trạng thái thật của URL, kiểm tra mã HTTP cùng nội dung HTML/API sau render, so sánh phản hồi qua cache và các điều kiện truy cập, rồi chọn cách giữ `200`, trả `404`/`410`, redirect hoặc dùng `5xx` phù hợp. Với trang còn mục đích, bổ sung thông tin riêng và hữu ích; với trang đã mất, phản hồi đúng trạng thái và cập nhật các tín hiệu liên quan. Việc sửa tận gốc ở router, CMS/PIM, API, template và CDN giúp công cụ tìm kiếm hiểu đúng tài nguyên và giúp người dùng không gặp những trang lỗi giả thành công.
