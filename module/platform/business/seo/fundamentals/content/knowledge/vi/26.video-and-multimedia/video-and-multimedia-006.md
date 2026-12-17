# Chọn key moments cho video từ mốc thời gian, tên đoạn và khả năng mở đúng phần nội dung

Key moments là những điểm hoặc đoạn nội dung đáng chú ý trong một video, được gắn với mốc thời gian và nhãn mô tả để người xem có thể đi thẳng đến phần họ cần. Ví dụ, một video hướng dẫn dài tám phút có thể có các đoạn “Chuẩn bị dụng cụ”, “Tháo lõi lọc cũ”, “Lắp lõi mới” và “Kiểm tra rò rỉ”. Người xem có thể chọn đúng chủ đề thay vì phải kéo thanh thời gian và đoán vị trí.

Trong SEO video, key moments giúp công cụ tìm kiếm hiểu cấu trúc nội dung và có thể hiển thị các điểm nổi bật cho một số kết quả video phù hợp. Nhưng một danh sách timestamp chỉ có ích khi mỗi mốc chính xác, tên đoạn mô tả đúng nội dung và URL thực sự mở video tại đúng thời điểm. Nếu liên kết đưa người xem về đầu video, timestamp lệch hoặc nhãn gây hiểu nhầm, trải nghiệm sẽ kém và dữ liệu có cấu trúc mất độ tin cậy.

Bài học này hướng dẫn cách chọn đoạn đáng chú ý, đặt tên dễ hiểu, xác định mốc bắt đầu/kết thúc, tạo deep link có thể mở đúng phần nội dung, dùng YouTube chapters hoặc structured data `Clip`/`SeekToAction` khi phù hợp, và kiểm thử trên trình phát thực tế.

## 1. Key moments là gì?

Key moments là các điểm bắt đầu của những phần nội dung có ý nghĩa trong video. Mỗi điểm thường có một mốc thời gian và tên đoạn. Trong một số cách triển khai, mỗi key moment còn có URL deep link để mở video tại thời điểm tương ứng.

Ví dụ một video “Cách thay lõi lọc nước tại nhà” có thể chia thành:

| Mốc thời gian | Tên đoạn | Nội dung chính |
|---|---|---|
| 00:00 | Giới thiệu và dụng cụ cần chuẩn bị | Nêu mục tiêu và dụng cụ |
| 00:42 | Khóa van và xả áp | Chuẩn bị thiết bị an toàn |
| 01:35 | Tháo lõi lọc cũ | Thực hiện thao tác tháo |
| 03:10 | Lắp lõi lọc mới | Lắp đúng chiều và vị trí |
| 05:05 | Mở nước và kiểm tra rò rỉ | Kiểm tra sau khi lắp |
| 06:20 | Xả nước và hoàn tất | Kết thúc quy trình |

Người xem có thể chọn “Lắp lõi lọc mới” và mở video tại khoảng 03:10 thay vì xem lại từ đầu.

### 1.1. Key moments khác với toàn bộ video

Video là tài nguyên nội dung tổng thể. Key moments là các điểm truy cập đến những phần quan trọng bên trong video. Chúng không nhất thiết là các file video riêng biệt và cũng không bắt buộc phải tạo nhiều bản cắt vật lý.

### 1.2. Key moments khác với transcript

Transcript ghi lại lời nói hoặc nội dung được thể hiện theo trình tự. Key moments chọn ra những điểm/đoạn đáng chú ý để điều hướng nhanh. Transcript có thể giúp người biên tập tìm timestamp và hiểu ngữ cảnh, nhưng không thay thế việc chọn đoạn và đặt tên.

### 1.3. Key moments khác với phụ đề

Phụ đề (captions/subtitles) đồng bộ lời thoại hoặc thông tin âm thanh theo thời gian. Key moments là cấu trúc điều hướng. Một video có phụ đề đầy đủ vẫn có thể không có key moments; ngược lại, key moments không thay thế phụ đề.

### 1.4. Key moments khác với chương (chapters)

Chapters thường chia video thành các phần liên tiếp, bao phủ phần lớn hoặc toàn bộ nội dung. Key moments có thể chọn một số điểm nổi bật mà không cần chia toàn bộ video thành các chương đều nhau.

Một hệ thống chapters tốt có thể là nguồn để tạo key moments, nhưng không nên mặc định mọi chương đều đáng được đưa vào kết quả tìm kiếm. Hãy chọn các phần giúp người xem giải quyết nhu cầu cụ thể.

## 2. Vì sao key moments quan trọng với SEO video và trải nghiệm người xem?

### 2.1. Giúp người xem đến đúng thông tin nhanh hơn

Người tìm kiếm thường có câu hỏi cụ thể: cách tháo một bộ phận, cách so sánh hai lựa chọn, thời gian bảo hành hoặc bước khắc phục lỗi. Nếu video có cấu trúc rõ và mốc thời gian chính xác, người xem có thể bỏ qua phần không liên quan.

Điều này đặc biệt hữu ích với:

- Video hướng dẫn nhiều bước.
- Video đánh giá sản phẩm có nhiều hạng mục.
- Webinar hoặc bài thuyết trình dài.
- Video đào tạo và bài giảng.
- Video hỏi đáp có nhiều câu hỏi riêng.
- Video giải thích quy trình hoặc cách xử lý sự cố.

### 2.2. Tạo thêm ngữ cảnh cho công cụ tìm kiếm

Tên đoạn và timestamp mô tả cấu trúc bên trong video. Structured data phù hợp có thể giúp công cụ tìm kiếm hiểu các đoạn đó và đủ điều kiện hiển thị key moments cho những truy vấn phù hợp.

Tuy nhiên, markup không bảo đảm Google sẽ hiển thị mọi đoạn hoặc tạo rich result. Hệ thống tìm kiếm có thể tự chọn, thay đổi hoặc không hiển thị key moments tùy truy vấn, chất lượng trang, khả năng truy cập video và các điều kiện khác.

### 2.3. Hỗ trợ truy cập và điều hướng

Key moments có tên rõ ràng giúp người dùng hiểu video có những phần nào trước khi xem. Khi được triển khai thành liên kết có thể focus và kích hoạt bằng bàn phím, chúng cũng hỗ trợ người dùng không thuận tiện kéo thanh timeline.

### 2.4. Có thể hỗ trợ hiệu quả landing page

Một trang video tốt nên trả lời được nhu cầu của người tìm kiếm ngay trên trang. Key moments có thể giúp người xem tiếp cận phần liên quan, nhưng cần kết hợp tiêu đề, mô tả, transcript, nội dung văn bản và lời kêu gọi hành động phù hợp. Không nên xem key moments là cách thay thế nội dung hữu ích hoặc bảo đảm tăng thứ hạng.

## 3. Chọn key moments dựa trên cấu trúc và nhu cầu tìm kiếm

Không nên chia video thành các đoạn chỉ vì muốn có nhiều timestamp. Mỗi key moment cần đại diện cho một phần nội dung có giá trị độc lập đối với người xem.

### 3.1. Bắt đầu từ mục tiêu của video

Xác định video được tạo ra để:

- Hướng dẫn một quy trình.
- Trả lời nhiều câu hỏi.
- Giải thích một khái niệm.
- So sánh các lựa chọn.
- Đánh giá sản phẩm.
- Trình bày một sự kiện hoặc bài giảng.
- Hướng dẫn khắc phục sự cố.

Mục tiêu quyết định cách chia đoạn. Video hướng dẫn thường có các bước; video đánh giá có các hạng mục; webinar có các chủ đề hoặc phần hỏi đáp.

### 3.2. Tìm các điểm chuyển chủ đề

Đọc transcript hoặc xem video và đánh dấu:

- Khi người nói chuyển sang một câu hỏi mới.
- Khi bắt đầu một bước trong quy trình.
- Khi xuất hiện một minh họa hoặc thao tác quan trọng.
- Khi bắt đầu so sánh một lựa chọn khác.
- Khi chuyển từ giải thích sang kết luận.
- Khi bắt đầu phần hỏi đáp có nội dung đáng chú ý.

Điểm chuyển chủ đề là ứng viên cho key moment. Sau đó cần xem lại để xác định mốc chính xác và tên đoạn.

### 3.3. Ưu tiên các phần trả lời nhu cầu cụ thể

Một key moment có giá trị khi người xem có thể nói rõ họ sẽ nhận được gì sau khi mở đoạn đó.

Ví dụ:

| Tên chung chung | Tên mô tả tốt hơn |
|---|---|
| Phần 2 | Cách chọn lõi lọc phù hợp với model máy |
| Tiếp theo | Tháo van cấp nước trước khi thay lõi |
| Kết quả | Kiểm tra rò rỉ sau khi lắp lõi mới |
| So sánh | So sánh bộ lọc RO và bộ lọc than hoạt tính |
| Câu hỏi | Bao lâu nên thay lõi lọc một lần? |

Tên tốt giúp người xem hiểu đoạn nội dung mà không cần mở video để đoán.

### 3.4. Không tạo key moment cho đoạn quá ngắn hoặc không có ý nghĩa riêng

Một câu chuyển tiếp như “bây giờ chúng ta sang phần tiếp theo” thường không đáng có key moment riêng. Một đoạn vài giây không chứa nội dung độc lập có thể làm danh sách rối hơn.

Hãy ưu tiên đoạn đủ dài để trả lời một nhu cầu hoặc trình bày một ý trọn vẹn. Không có độ dài cố định phù hợp cho mọi video; độ dài phụ thuộc chủ đề và nhịp nội dung.

### 3.5. Không cố nhồi tất cả từ khóa vào tên đoạn

Tên đoạn nên phản ánh nội dung thực. Không lặp từ khóa, biến tên đoạn thành tiêu đề quảng cáo hoặc hứa hẹn điều video không cung cấp.

Ví dụ, nếu đoạn chỉ hướng dẫn tháo lõi lọc, không đặt tên “Hướng dẫn thay lõi lọc tại nhà an toàn, nhanh nhất, giá rẻ” khi đoạn không bao gồm các thông tin đó.

## 4. Đặt tên đoạn rõ ràng và nhất quán

Tên đoạn là nhãn điều hướng, nên ngắn gọn, cụ thể và đúng với nội dung bắt đầu tại timestamp.

### 4.1. Công thức đặt tên

Có thể dùng một trong các dạng:

- **Động từ + đối tượng:** “Tháo lõi lọc cũ”.
- **Câu hỏi + chủ đề:** “Khi nào cần thay lõi lọc?”.
- **Chủ đề + kết quả:** “Kiểm tra rò rỉ sau khi lắp”.
- **Tên bước + mục tiêu:** “Bước 2: Xả áp trong bình”.
- **So sánh + hai đối tượng:** “RO và Nano khác nhau thế nào?”.

Chọn một cách đặt tên nhất quán trong cùng video.

### 4.2. Tiêu chí tên đoạn tốt

- Mô tả chính xác phần nội dung bắt đầu tại mốc.
- Dễ hiểu khi đứng riêng ngoài ngữ cảnh video.
- Dùng từ ngữ mà người xem mục tiêu quen thuộc.
- Phân biệt được với các đoạn khác.
- Không hứa hẹn thông tin không có trong video.
- Không quá dài hoặc chứa nhiều từ khóa lặp lại.
- Dùng ngôn ngữ nhất quán với video và trang đích.

### 4.3. Tên đoạn không nên chỉ là số thứ tự

“Phần 1”, “Phần 2” hoặc “Tiếp theo” không cho biết nội dung. Nếu dùng số thứ tự, hãy thêm mô tả:

- “Bước 1: Chuẩn bị dụng cụ”.
- “Bước 2: Khóa van cấp nước”.
- “Bước 3: Lắp lõi mới”.

### 4.4. Phân biệt tên video và tên key moment

Tên video mô tả chủ đề tổng thể. Tên key moment mô tả một phần cụ thể. Tránh lặp nguyên tiêu đề video ở tất cả các mốc.

Ví dụ:

- Tiêu đề video: “Hướng dẫn thay lõi lọc nước RO tại nhà”.
- Key moment: “Khóa van và xả áp trước khi tháo lõi”.
- Key moment: “Lắp lõi mới đúng chiều”.
- Key moment: “Kiểm tra rò rỉ sau khi mở nước”.

## 5. Xác định timestamp chính xác

Timestamp phải trỏ đến thời điểm nội dung của đoạn bắt đầu, không phải thời điểm người nói chuẩn bị giới thiệu đoạn đó nếu phần nội dung chính chỉ xuất hiện sau đó.

### 5.1. Xem lại video ở tốc độ bình thường

Để chọn mốc chính xác:

1. Xem video từ đầu đến cuối hoặc đọc transcript đã đồng bộ.
2. Đánh dấu thời điểm chủ đề/bước mới thực sự bắt đầu.
3. Tua lại vài giây trước và sau mốc.
4. Xác nhận hình ảnh, lời nói hoặc thao tác tại thời điểm đó đúng với tên đoạn.
5. Ghi timestamp theo thời gian của video gốc.
6. Kiểm tra lại bằng cách mở URL deep link.

Không chỉ lấy thời điểm xuất hiện tiêu đề trên slide nếu người nói bắt đầu giải thích ở thời điểm khác.

### 5.2. Các cách ghi thời gian

Trong mô tả hoặc danh sách chapters, timestamp thường được trình bày theo dạng:

- `MM:SS` cho video ngắn hơn một giờ.
- `HH:MM:SS` cho video dài từ một giờ trở lên.

Trong structured data `Clip`, `startOffset` và `endOffset` dùng số giây tính từ đầu video.

Ví dụ:

| Hiển thị | Số giây |
|---|---:|
| 00:42 | 42 |
| 01:35 | 95 |
| 03:10 | 190 |
| 05:05 | 305 |
| 01:02:15 | 3735 |

Chú ý: 03:10 là 3 phút 10 giây, tương đương 190 giây, không phải 310 giây.

### 5.3. Timestamp phải tăng dần

Danh sách key moments nên được sắp xếp theo trình tự thời gian. Mỗi mốc phải nhỏ hơn thời lượng video và không được trùng lặp ngoài chủ đích.

Ví dụ không hợp lệ về trình tự:

```text
00:00 Giới thiệu
03:10 Lắp lõi mới
01:35 Tháo lõi cũ
05:05 Kiểm tra rò rỉ
```

Danh sách đã đặt “Lắp lõi mới” trước “Tháo lõi cũ” dù timestamp sau lớn hơn. Hãy sắp xếp lại theo thứ tự thời gian.

### 5.4. Mốc bắt đầu và kết thúc

Một đoạn có thể có thời điểm bắt đầu và kết thúc. Khi dùng `Clip`, `startOffset` xác định điểm bắt đầu; `endOffset` có thể mô tả điểm kết thúc khi cần.

Quy tắc kiểm tra:

- `startOffset` phải nằm trong thời lượng video.
- `endOffset` nếu khai báo phải lớn hơn `startOffset`.
- Đoạn không nên kéo dài sang chủ đề không liên quan.
- Các đoạn liên tiếp có thể chạm nhau hoặc có khoảng nghỉ tùy cấu trúc nội dung.
- Không tạo khoảng thời gian giả chỉ để làm các đoạn có vẻ đều nhau.

### 5.5. Tính timestamp từ transcript

Nếu transcript có timestamp, dùng nó để tìm điểm bắt đầu, sau đó xác minh bằng cách phát video. Transcript tự động có thể lệch do nhận dạng lời nói, khoảng lặng, cắt dựng hoặc độ trễ phụ đề.

Nếu video có phần mở đầu, logo hoặc quảng cáo trước nội dung chính, hãy tính mốc theo thời gian thực của video được phát, bao gồm cả phần mở đầu đó. Không tính từ lúc lời nói bắt đầu nếu trình phát bắt đầu ở giây 0 trước đó.

## 6. Tạo deep link để mở đúng phần video

Một key moment chỉ thực sự hữu ích nếu người dùng có thể mở video tại timestamp tương ứng. Deep link thường dùng tham số thời gian trong URL hoặc một cơ chế điều khiển player.

### 6.1. URL có tham số thời gian

Ví dụ:

```text
https://www.example.com/video-thay-loi-loc/?t=190
```

Khi mở URL này, trang cần đọc tham số `t` và yêu cầu trình phát bắt đầu ở giây 190. Chỉ thêm `?t=190` vào URL mà không có logic xử lý thì chưa tạo ra deep link hoạt động.

### 6.2. Dùng native HTML video

Với trình phát HTML `<video>`, có thể đọc tham số và đặt `currentTime` sau khi metadata sẵn sàng:

```html
<video id="tutorial-video" controls preload="metadata">
  <source src="/media/thay-loi-loc.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ video.
</video>

<script>
  const video = document.getElementById("tutorial-video");
  const params = new URLSearchParams(window.location.search);
  const requestedTime = Number(params.get("t"));

  if (Number.isFinite(requestedTime) && requestedTime >= 0) {
    video.addEventListener("loadedmetadata", () => {
      const safeTime = Math.min(requestedTime, Math.max(0, video.duration - 0.1));
      video.currentTime = safeTime;
    }, { once: true });
  }
</script>
```

Điểm cần lưu ý:

- Chờ `loadedmetadata` để biết thời lượng và đặt vị trí phát hợp lệ.
- Kiểm tra tham số là số hữu hạn và không âm.
- Giới hạn timestamp trong phạm vi video.
- Không tự động phát có âm thanh nếu trình duyệt chặn autoplay.
- Hiển thị trạng thái hoặc thời điểm hiện tại để người dùng biết đã mở đúng đoạn.

Ví dụ trên minh họa logic cơ bản. Với player phức tạp, live stream hoặc video có quảng cáo, cần dùng API tương ứng và xác định timestamp theo timeline mà player cung cấp.

### 6.3. Dùng player nhúng bên thứ ba

Với YouTube hoặc nền tảng video khác, dùng cú pháp deep link và API chính thức của nền tảng. Ví dụ URL YouTube có thể dùng tham số `t` để mở tại thời điểm nhất định:

```text
https://www.youtube.com/watch?v=VIDEO_ID&t=190s
```

Không giả định mọi nền tảng dùng cùng tên tham số hoặc cùng đơn vị. Một player có thể dùng giây, một player khác có thể dùng định dạng thời gian hoặc API riêng.

### 6.4. Deep link phải hoạt động khi tải mới

Không chỉ kiểm tra khi video đã chạy và người dùng nhấn nút trong cùng trang. Hãy sao chép URL deep link, mở trong tab mới hoặc cửa sổ riêng và xác nhận:

- Trang tải đúng video.
- Player được khởi tạo.
- Video nhảy đến đúng timestamp.
- Người dùng có thể tiếp tục phát từ đó.
- Nút Back/Forward không tạo trạng thái khó hiểu.
- Trên mobile, trình duyệt không bỏ qua tham số thời gian.

### 6.5. Giữ URL trang ổn định

Nếu timestamp chỉ là trạng thái phát của cùng một video, URL canonical của trang thường nên trỏ về URL watch page chính, không tạo một canonical khác cho từng timestamp. Các deep link vẫn có thể dùng query parameter để điều hướng đến đoạn cụ thể.

Tránh tạo hàng loạt URL indexable cho mỗi timestamp nếu chúng không phải trang nội dung độc lập. Điều này có thể tạo biến thể URL trùng lặp và làm phân tán tín hiệu của trang video.

## 7. Dùng chapters trên YouTube và nền tảng video

Với video đăng trên YouTube, creator có thể thêm timestamps và tên chương vào mô tả để tạo video chapters. Đây là một cơ chế điều hướng trong sản phẩm YouTube và có thể giúp người xem tìm phần cần xem.

### 7.1. Cách viết danh sách chapters

Ví dụ:

```text
00:00 Giới thiệu
00:42 Chuẩn bị dụng cụ
01:35 Tháo lõi lọc cũ
03:10 Lắp lõi lọc mới
05:05 Kiểm tra rò rỉ
06:20 Xả nước và hoàn tất
```

Mỗi timestamp cần khớp với video. Tên chương cần cụ thể và không lặp lại tiêu đề video.

### 7.2. Quy tắc chapters của nền tảng

YouTube có các điều kiện riêng cho chapters, chẳng hạn danh sách bắt đầu ở `00:00`, có ít nhất ba mốc theo thứ tự tăng dần và mỗi chương đạt độ dài tối thiểu theo quy định của nền tảng. Các quy tắc này có thể thay đổi; trước khi xuất bản, hãy kiểm tra hướng dẫn YouTube hiện hành thay vì áp dụng một danh sách cũ.

### 7.3. Chapters không tự động là structured data Clip

Timestamp trong mô tả YouTube giúp tạo chapters trong giao diện YouTube. Nếu website nhúng video trên trang riêng và muốn cung cấp key moments qua structured data, cần triển khai theo yêu cầu tương ứng của Google Search, chẳng hạn `Clip` hoặc `SeekToAction` khi phù hợp.

Không sao chép máy móc timestamps từ mô tả video sang markup nếu URL deep link trên website không hoạt động.

## 8. Biểu diễn key moments bằng structured data Clip

Với video được lưu trữ hoặc nhúng trên website, `Clip` có thể mô tả các đoạn cụ thể. Mỗi Clip cần tên, mốc bắt đầu và URL đưa người dùng đến đúng đoạn.

### 8.1. Cấu trúc Clip trong VideoObject

Ví dụ JSON-LD:

```json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Hướng dẫn thay lõi lọc nước RO tại nhà",
  "description": "Các bước thay lõi lọc và kiểm tra máy sau khi lắp.",
  "thumbnailUrl": "https://www.example.com/images/video-thay-loi.jpg",
  "uploadDate": "2026-10-12T09:00:00+07:00",
  "duration": "PT7M10S",
  "hasPart": [
    {
      "@type": "Clip",
      "name": "Chuẩn bị dụng cụ",
      "startOffset": 42,
      "endOffset": 95,
      "url": "https://www.example.com/video-thay-loi-loc/?t=42"
    },
    {
      "@type": "Clip",
      "name": "Tháo lõi lọc cũ",
      "startOffset": 95,
      "endOffset": 190,
      "url": "https://www.example.com/video-thay-loi-loc/?t=95"
    },
    {
      "@type": "Clip",
      "name": "Lắp lõi lọc mới",
      "startOffset": 190,
      "endOffset": 305,
      "url": "https://www.example.com/video-thay-loi-loc/?t=190"
    },
    {
      "@type": "Clip",
      "name": "Kiểm tra rò rỉ",
      "startOffset": 305,
      "endOffset": 380,
      "url": "https://www.example.com/video-thay-loi-loc/?t=305"
    }
  ]
}
```

Trong ví dụ:

- `hasPart` liên kết VideoObject với các đoạn Clip.
- `name` là tên đoạn hiển thị.
- `startOffset` là số giây tính từ đầu video.
- `endOffset` là điểm kết thúc nếu muốn mô tả phạm vi đoạn.
- `url` là URL deep link có thể mở đúng mốc.

Các giá trị phải khớp video thực tế. Ví dụ `duration` ở trên là 7 phút 10 giây, tương đương 430 giây; mọi offset cần nhỏ hơn thời lượng đó.

### 8.2. URL của Clip phải thực sự seek được

Đây là điểm rất quan trọng: URL trong `Clip` không chỉ là một URL bất kỳ chứa timestamp. Khi mở URL, trang cần đưa player đến đúng `startOffset`. Nếu URL chỉ tải trang từ đầu, markup mô tả sai hành vi.

Kiểm tra từng URL Clip bằng cách mở độc lập, không chỉ click vào link khi video đã chạy.

### 8.3. Chọn các Clip có giá trị

Không cần khai báo mọi câu hoặc mọi thay đổi nhỏ. Chọn những đoạn:

- Có nội dung khác biệt và hữu ích.
- Có thể mô tả bằng một tên riêng.
- Bắt đầu tại timestamp rõ ràng.
- Có deep link hoạt động.
- Phù hợp với mục tiêu của video và nhu cầu người xem.

### 8.4. Không tạo Clip giả hoặc chồng lấn gây nhầm lẫn

Các đoạn có thể tiếp nối nhau, nhưng cần tránh hai Clip có cùng tên hoặc cùng timestamp mà không có lý do. Không gán một tên đoạn cho thời điểm mà nội dung đó chưa bắt đầu.

## 9. Dùng SeekToAction để mô tả URL template

`SeekToAction` mô tả cách tạo URL có tham số thời gian để mở video tại một vị trí cụ thể. Cách này hữu ích khi website có một quy tắc URL chung cho việc seek đến bất kỳ giây nào.

### 9.1. Ví dụ SeekToAction

```json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Hướng dẫn thay lõi lọc nước RO tại nhà",
  "thumbnailUrl": "https://www.example.com/images/video-thay-loi.jpg",
  "uploadDate": "2026-10-12T09:00:00+07:00",
  "potentialAction": {
    "@type": "SeekToAction",
    "target": "https://www.example.com/video-thay-loi-loc/?t={seek_to_second_number}",
    "startOffset-input": "required name=seek_to_second_number"
  }
}
```

`target` là URL template. `{seek_to_second_number}` là biến được thay bằng số giây cần seek. `startOffset-input` khai báo tham số đầu vào theo định dạng yêu cầu của tính năng.

### 9.2. Website phải xử lý đúng tham số

Markup chỉ có ý nghĩa khi URL template hoạt động. Ví dụ, nếu template dùng `?t=190`, trang phải đọc `t`, khởi tạo đúng video và đặt thời gian phát ở giây 190.

Nếu backend hoặc player chỉ hiểu `?time=190`, nhưng structured data khai báo `?t=190`, hành vi sẽ không khớp. Hãy dùng cùng một quy ước tham số giữa frontend, backend, player và markup.

### 9.3. Chọn Clip hay SeekToAction

| Tiêu chí | Clip | SeekToAction |
|---|---|---|
| Mục đích | Khai báo các đoạn cụ thể do website chọn | Mô tả mẫu URL để seek đến thời điểm bất kỳ |
| Tên đoạn | Có `name` cho từng Clip | Không khai báo danh sách tên đoạn riêng trong action |
| Timestamp | Khai báo `startOffset` từng đoạn | Timestamp được truyền qua biến trong URL |
| URL | URL riêng cho từng đoạn | Một URL template có tham số |
| Khi phù hợp | Muốn kiểm soát chính xác tên và mốc key moments | Website có cơ chế seek ổn định và muốn cung cấp quy tắc seek |

Hãy chọn cách phù hợp với khả năng của website và hướng dẫn Google hiện hành. Không khai báo một action URL template nếu player không thể xử lý tham số.

## 10. Kiểm tra video page và điều kiện khám phá

Key moments chỉ là một phần của SEO video. Trang cần giúp công cụ tìm kiếm nhận biết video chính, truy cập tài nguyên và hiểu nội dung xung quanh.

### 10.1. Trang phải tập trung vào video

Một video landing page tốt nên có:

- Một video chính dễ nhận biết.
- Tiêu đề và mô tả mô tả đúng nội dung.
- Player có thể truy cập và phát.
- Thumbnail ổn định, có thể crawl.
- Nội dung văn bản hỗ trợ như transcript, hướng dẫn hoặc tóm tắt.
- Key moments/chapters nếu video đủ dài và có cấu trúc rõ.

Nếu video chỉ là thành phần phụ trong một trang có nhiều nội dung không liên quan, công cụ có thể khó xác định video chính của trang.

### 10.2. VideoObject cần mô tả đúng video

Ngoài key moments, hãy kiểm tra các thuộc tính liên quan như:

- `name`: tiêu đề video.
- `description`: mô tả nội dung.
- `thumbnailUrl`: URL thumbnail có thể truy cập.
- `uploadDate`: ngày đăng thực tế.
- `duration`: thời lượng đúng theo định dạng ISO 8601 nếu khai báo.
- `contentUrl` hoặc `embedUrl`: URL video hoặc player khi phù hợp.

Không khai báo một video khác với video đang hiển thị hoặc dùng thumbnail không liên quan.

### 10.3. Tài nguyên phải có thể truy cập

Kiểm tra:

- Trang watch page trả response phù hợp.
- Video player và thumbnail không bị chặn ngoài ý muốn.
- Googlebot có thể truy cập những tài nguyên cần thiết.
- Video không yêu cầu đăng nhập nếu muốn nội dung công khai được khám phá.
- URL deep link không bị redirect mất timestamp.
- Query parameter không làm trang trả lỗi hoặc tạo vòng lặp redirect.

### 10.4. Canonical và các biến thể timestamp

Các URL `?t=42`, `?t=95` và `?t=190` thường là các trạng thái phát của cùng một watch page. Nếu chúng không phải trang nội dung độc lập, canonical nên trỏ về URL chính của video page. Vẫn cần giữ khả năng truy cập deep link cho người dùng và tính năng key moments.

### 10.5. Video sitemap và các tín hiệu bổ trợ

Với website có nhiều video, video sitemap có thể cung cấp metadata và URL video/thumbnail để hỗ trợ khám phá. Nó không thay thế structured data, nội dung trang hoặc khả năng truy cập player.

## 11. Quy trình xây dựng và kiểm thử key moments

1. **Xác định mục tiêu video:** hướng dẫn, đánh giá, bài giảng, webinar hay hỏi đáp.
2. **Lấy transcript hoặc xem video:** xác định điểm chuyển chủ đề và thao tác quan trọng.
3. **Chọn ứng viên:** ưu tiên phần trả lời câu hỏi hoặc hoàn thành một nhiệm vụ.
4. **Đặt tên đoạn:** ngắn, cụ thể, phân biệt được và đúng nội dung.
5. **Ghi timestamp:** xác định mốc bắt đầu theo thời gian video gốc.
6. **Xác định phạm vi:** ghi end time nếu cần quản lý đoạn hoặc Clip.
7. **Tạo deep link:** thống nhất tham số URL và logic seek của player.
8. **Chọn phương thức markup:** YouTube chapters, Clip hoặc SeekToAction theo nền tảng và khả năng triển khai.
9. **Kiểm tra từng link:** mở URL trong tab mới và xác nhận player seek đúng.
10. **Kiểm tra structured data:** parse JSON-LD và chạy công cụ kiểm tra phù hợp.
11. **Kiểm tra trang video:** thumbnail, VideoObject, crawlability, canonical và sitemap nếu cần.
12. **Theo dõi sau xuất bản:** kiểm tra lỗi, khả năng phát, hành vi người dùng và thay đổi trên kết quả tìm kiếm.

```mermaid
flowchart TD
    A[Xem video hoặc transcript] --> B[Đánh dấu điểm chuyển chủ đề]
    B --> C[Chọn đoạn có giá trị cho người xem]
    C --> D[Đặt tên rõ ràng]
    D --> E[Ghi start/end timestamp]
    E --> F[Tạo URL deep link]
    F --> G{Nền tảng và cách triển khai?}
    G --> H[YouTube chapters]
    G --> I[Clip markup]
    G --> J[SeekToAction URL template]
    H --> K[Kiểm tra timestamp và điều hướng]
    I --> K
    J --> K
    K --> L[Kiểm tra VideoObject và khả năng crawl]
    L --> M[Theo dõi và cập nhật]
```

## 12. Ví dụ thực hành: video hướng dẫn thay lõi lọc nước

Một doanh nghiệp đăng video hướng dẫn thay lõi lọc nước RO. Video dài 7 phút 10 giây. Người xem thường tìm các thao tác cụ thể như khóa van, tháo lõi, lắp lõi và kiểm tra rò rỉ.

### 12.1. Bản phân đoạn đề xuất

| # | Timestamp | Giây | Tên đoạn | Lý do chọn |
|---:|---:|---:|---|---|
| 1 | 00:00 | 0 | Giới thiệu và dụng cụ cần chuẩn bị | Định hướng và chuẩn bị |
| 2 | 00:42 | 42 | Khóa van và xả áp | Bước cần làm trước khi tháo |
| 3 | 01:35 | 95 | Tháo lõi lọc cũ | Thao tác chính thứ nhất |
| 4 | 03:10 | 190 | Lắp lõi lọc mới đúng chiều | Thao tác chính thứ hai |
| 5 | 05:05 | 305 | Kiểm tra rò rỉ sau khi lắp | Xác minh kết quả |
| 6 | 06:20 | 380 | Xả nước và hoàn tất | Kết thúc quy trình |

Video kết thúc ở 07:10, tức 430 giây. Các mốc đều nằm trong thời lượng video và tăng dần.

### 12.2. Tạo URL cho từng đoạn

```text
https://www.example.com/video-thay-loi-loc/?t=0
https://www.example.com/video-thay-loi-loc/?t=42
https://www.example.com/video-thay-loi-loc/?t=95
https://www.example.com/video-thay-loi-loc/?t=190
https://www.example.com/video-thay-loi-loc/?t=305
https://www.example.com/video-thay-loi-loc/?t=380
```

Mỗi URL phải mở cùng watch page và seek đến đúng giây. Nếu một URL không seek được, không nên đưa nó vào markup như một Clip hợp lệ.

### 12.3. Kiểm tra tên đoạn

Tên “Lắp lõi lọc mới đúng chiều” cụ thể hơn “Bước 4” vì người xem hiểu được giá trị của đoạn. Tên “Kiểm tra rò rỉ sau khi lắp” cũng chỉ rõ kết quả mà người xem sẽ quan sát.

Nếu video thực tế bắt đầu thao tác lắp ở giây 03:18 thay vì 03:10, cần cập nhật timestamp. Không giữ mốc ví dụ chỉ vì đã dùng trong bảng hoặc schema.

### 12.4. Kiểm thử deep link

Với mỗi URL:

1. Mở trong cửa sổ riêng.
2. Chờ player tải metadata.
3. Xác nhận current time gần mốc đã khai báo.
4. Nhấn Play và xem nội dung bắt đầu có khớp tên đoạn không.
5. Thử trên điện thoại.
6. Thử khi autoplay bị chặn.
7. Thử khi người dùng tải lại trang hoặc dùng nút Back.

### 12.5. Tiêu chí đạt

- Mỗi key moment có nội dung riêng và tên dễ hiểu.
- Timestamp đúng với video gốc.
- Mốc thời gian tăng dần và nằm trong duration.
- URL deep link mở đúng video và seek được.
- Markup phản ánh chính xác tên, offset và URL.
- Không có đoạn giả, trùng lặp hoặc gây hiểu nhầm.
- Watch page, thumbnail và video resource có thể truy cập.
- Canonical không tạo một trang indexable riêng cho từng timestamp nếu đó chỉ là trạng thái phát.

## 13. Những lỗi thường gặp

- **Chọn mốc theo cảm tính:** timestamp không trùng thời điểm nội dung bắt đầu.
- **Đặt tên quá chung:** “Phần 1”, “Tiếp theo”, “Kết luận” không đủ ngữ cảnh.
- **Nhồi từ khóa vào tên đoạn:** nhãn khó đọc và không phản ánh nội dung.
- **Chia quá nhiều đoạn:** danh sách rối, nhiều đoạn không có giá trị riêng.
- **Mốc không tăng dần:** thứ tự danh sách không khớp timeline.
- **Offset vượt thời lượng:** link seek đến vị trí không tồn tại.
- **Nhầm phút với giây:** 03:10 bị ghi thành 310 giây thay vì 190 giây.
- **End offset nhỏ hơn start offset:** phạm vi Clip không hợp lệ.
- **URL có timestamp nhưng player bỏ qua:** deep link chỉ thay URL, không thay vị trí phát.
- **Chỉ kiểm tra link trong phiên hiện tại:** không phát hiện lỗi khi mở tab mới.
- **Autoplay bị chặn làm tưởng deep link lỗi:** cần tách hành vi seek khỏi hành vi tự phát.
- **Clip markup không khớp player:** tên, offset hoặc URL không trỏ đến nội dung tương ứng.
- **SeekToAction dùng sai tham số:** URL template không khớp logic ứng dụng.
- **Dùng chapters YouTube thay cho markup website:** hai cơ chế không tự động thay thế nhau.
- **Canonical theo từng timestamp:** tạo nhiều URL cho cùng một video page không cần thiết.
- **Video hoặc thumbnail bị chặn:** công cụ tìm kiếm không truy cập được tài nguyên.
- **Coi key moments bảo đảm rich result:** Google có thể không hiển thị dù markup hợp lệ.
- **Không cập nhật sau khi cắt dựng:** timestamp cũ trỏ sai nội dung sau khi video được chỉnh sửa.

## 14. Checklist chọn key moments và kiểm tra deep link

### Nội dung và tên đoạn

- [ ] Đã xác định mục tiêu và đối tượng xem video.
- [ ] Đã xem video hoặc kiểm tra transcript để tìm điểm chuyển chủ đề.
- [ ] Mỗi key moment trả lời một nhu cầu hoặc thể hiện một phần có giá trị.
- [ ] Tên đoạn ngắn gọn, cụ thể và đúng nội dung.
- [ ] Không lặp tiêu đề video hoặc nhồi từ khóa.
- [ ] Không tạo quá nhiều đoạn ngắn hoặc không có ý nghĩa riêng.

### Timestamp và phạm vi

- [ ] Mốc bắt đầu trỏ đúng thời điểm nội dung xuất hiện.
- [ ] Timestamp được tính từ đầu video gốc.
- [ ] Các mốc được sắp xếp tăng dần.
- [ ] Mọi offset nằm trong thời lượng video.
- [ ] `endOffset` nếu dùng lớn hơn `startOffset`.
- [ ] Đã xác minh chuyển đổi MM:SS/HH:MM:SS sang giây.

### URL và player

- [ ] Mỗi URL deep link mở đúng video.
- [ ] Player thực sự seek đến timestamp khi mở URL mới.
- [ ] Tham số URL khớp logic player hoặc API nền tảng.
- [ ] Không phụ thuộc autoplay để xác nhận vị trí phát.
- [ ] Đã thử desktop, mobile, tab mới và tải lại trang.
- [ ] URL không bị redirect làm mất tham số thời gian.

### Structured data và SEO

- [ ] `VideoObject` mô tả đúng video trên trang.
- [ ] `Clip` có tên, startOffset và URL chính xác nếu dùng.
- [ ] `SeekToAction` dùng URL template khớp ứng dụng nếu dùng.
- [ ] Không khai báo markup cho đoạn không tồn tại.
- [ ] Thumbnail và video resource có thể truy cập.
- [ ] Watch page có nội dung và player rõ ràng.
- [ ] Canonical xử lý hợp lý các URL timestamp.
- [ ] Đã kiểm tra structured data và theo dõi sau deploy.

## Kết luận

Key moments cần được chọn từ những phần nội dung có giá trị, đặt tên cụ thể và gắn với timestamp chính xác. Mốc thời gian phải tính từ đầu video, tăng dần và nằm trong thời lượng thực. Deep link phải mở đúng watch page và thực sự seek player đến vị trí được khai báo; URL có tham số thời gian nhưng player bỏ qua tham số không phải deep link hoạt động. Với YouTube, timestamps trong mô tả có thể tạo chapters theo quy tắc nền tảng; với website riêng, `Clip` mô tả từng đoạn cụ thể còn `SeekToAction` mô tả URL template để seek. Hãy kiểm thử từng link độc lập, đồng bộ markup với video đã xuất bản và nhớ rằng key moments có thể hỗ trợ khả năng hiểu/hiển thị video nhưng không bảo đảm rich result hoặc thứ hạng.
