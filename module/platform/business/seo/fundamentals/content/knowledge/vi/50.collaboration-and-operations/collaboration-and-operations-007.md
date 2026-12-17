# Xây dựng tài liệu hướng dẫn cho biên tập viên và nhóm phát triển

SEO chỉ vận hành ổn định khi người làm nội dung và người xây dựng website hiểu cùng một yêu cầu. Biên tập viên cần biết cách chọn chủ đề, đáp ứng nhu cầu tìm kiếm, trình bày thông tin đáng tin cậy và cập nhật bài viết. Nhóm phát triển cần biết trang phải được render, thu thập dữ liệu, lập chỉ mục và đo lường như thế nào. Nếu hướng dẫn nằm rải rác trong tin nhắn, ticket hoặc kinh nghiệm cá nhân, cùng một yêu cầu có thể được hiểu theo nhiều cách và khó kiểm tra sau khi phát hành.

Tài liệu hướng dẫn tốt chuyển mục tiêu SEO thành công việc có thể thực hiện và nghiệm thu. Trong phạm vi SEO_FUNDAMENTALS, tài liệu cần kết nối chiến lược theo nhu cầu tìm kiếm, chất lượng nội dung, liên kết, khả năng crawl và index, tối ưu theo thị trường, đo hiệu quả và chẩn đoán biến động lưu lượng. Mỗi tài liệu nên giúp một nhóm hoàn thành một nhiệm vụ cụ thể, đồng thời cho nhóm còn lại biết đầu vào, đầu ra và điểm cần phối hợp.

## 1. Chọn đúng loại tài liệu và người đọc

Không phải mọi kiến thức đều nên đặt trong một tài liệu dài. Trước khi viết, xác định người đọc đang cần làm việc gì và chọn định dạng phù hợp.

| Loại tài liệu | Người dùng chính | Nội dung cần có | Ví dụ sử dụng |
|---|---|---|---|
| Hướng dẫn biên tập | Biên tập viên, quản lý nội dung | Mục tiêu bài viết, ý định tìm kiếm, tiêu chuẩn nguồn tin, cấu trúc, hình ảnh, liên kết và quy trình cập nhật | Viết hoặc làm mới một bài hướng dẫn |
| Đặc tả SEO kỹ thuật | Developer, tech lead, QA | Hành vi mong đợi của template, URL, HTML, HTTP, robots, canonical, sitemap, dữ liệu có cấu trúc và đo lường | Xây dựng template bài viết hoặc sửa lỗi index |
| Checklist vận hành | Biên tập viên, SEO, QA | Các bước ngắn theo thứ tự, tiêu chí đạt/không đạt và nơi lưu bằng chứng | Kiểm tra trước khi xuất bản |
| Runbook xử lý sự cố | SEO, developer, quản trị hệ thống | Dấu hiệu, phạm vi ảnh hưởng, cách khoanh vùng, hành động, xác minh và khôi phục | Lưu lượng tìm kiếm giảm hoặc trang không được lập chỉ mục |
| Từ điển và quy ước | Tất cả nhóm | Thuật ngữ, định nghĩa, cách đặt tên, quy tắc URL và cách diễn giải chỉ số | Thống nhất cách hiểu về canonical, CTR hoặc intent |

Một tài liệu có thể liên kết đến tài liệu khác, nhưng cần có một nơi chịu trách nhiệm cho từng quy tắc. Ví dụ, quy tắc đặt tiêu đề chi tiết nên có chủ sở hữu trong hướng dẫn biên tập; đặc tả template chỉ cần nêu trường tiêu đề lấy từ đâu và cách hiển thị. Tránh sao chép cùng một quy định vào nhiều nơi vì các bản sao dễ lệch nhau sau một lần cập nhật.

## 2. Xác định mục tiêu, phạm vi và trách nhiệm

### 2.1. Bắt đầu từ nhiệm vụ của người đọc

Trước khi viết, trả lời ngắn gọn các câu hỏi:

- Ai sẽ dùng tài liệu: biên tập viên mới, biên tập viên phụ trách chuyên mục, SEO specialist, developer hay QA?
- Họ đang thực hiện nhiệm vụ nào và ở bước nào trong quy trình?
- Họ cần biết những đầu vào, quyền truy cập hoặc quyết định nào trước khi bắt đầu?
- Sau khi làm xong, kết quả nào chứng minh công việc đạt yêu cầu?
- Nếu có lỗi, người đọc cần kiểm tra ở đâu và liên hệ vai trò nào?

Viết mục tiêu bằng hành động quan sát được. “Hiểu SEO kỹ thuật” quá rộng; “kiểm tra một URL có thể crawl, có canonical đúng và không bị noindex ngoài dự kiến” là mục tiêu có thể thực hiện và xác minh.

### 2.2. Ghi rõ phạm vi và điều không thuộc phạm vi

Nêu rõ loại trang, thị trường, hệ thống, vai trò và tình huống mà hướng dẫn áp dụng. Nếu quy tắc chỉ dùng cho trang bài viết, không để người đọc hiểu rằng nó áp dụng cho trang hồ sơ, trang tìm kiếm nội bộ hoặc trang phân trang. Nếu một quyết định cần đội pháp lý, bảo mật hoặc quản trị dữ liệu phê duyệt, chỉ rõ điểm bàn giao.

Phạm vi rõ giúp tránh hai lỗi thường gặp: áp dụng một quy tắc cho loại trang không phù hợp và bỏ sót nhóm chịu trách nhiệm thực hiện. Khi tài liệu chỉ mô tả một trường hợp cụ thể, hãy ghi điều kiện áp dụng ngay đầu tài liệu.

### 2.3. Phân công vai trò

Vai trò có thể thay đổi theo quy mô tổ chức, nhưng mỗi đầu việc cần một người chịu trách nhiệm cuối cùng và một người thực hiện rõ ràng.

| Công việc | SEO | Biên tập viên | Developer | QA / người duyệt |
|---|---|---|---|---|
| Xác định nhu cầu tìm kiếm và mục tiêu | Chịu trách nhiệm | Tham gia | Được thông tin | Tham vấn khi cần |
| Viết nội dung và xác minh nguồn | Tham vấn | Chịu trách nhiệm, thực hiện | Được thông tin | Kiểm tra theo quy trình biên tập |
| Đặc tả hành vi SEO của template | Chịu trách nhiệm về yêu cầu SEO | Tham vấn | Chịu trách nhiệm giải pháp kỹ thuật | Xác minh tiêu chí nghiệm thu |
| Triển khai mã và cấu hình | Tham vấn | Được thông tin | Chịu trách nhiệm, thực hiện | Kiểm thử |
| Kiểm tra trước phát hành | Điều phối kiểm tra SEO | Kiểm tra nội dung | Kiểm tra kỹ thuật | Ghi nhận kết quả |
| Theo dõi sau phát hành | Phân tích hiệu quả SEO | Theo dõi chất lượng bài | Theo dõi lỗi kỹ thuật | Xác nhận và lưu bằng chứng |

Không dùng bảng vai trò thay cho tên người phụ trách trong một dự án cụ thể. Khi tạo ticket hoặc kế hoạch phát hành, ghi người chịu trách nhiệm, người duyệt và người cần được thông báo.

## 3. Cấu trúc chuẩn của một tài liệu hướng dẫn

Một tài liệu vận hành nên có cấu trúc dễ tra cứu. Có thể dùng khung sau và điều chỉnh theo loại tài liệu:

1. **Tên và mục tiêu:** nói rõ người đọc sẽ hoàn thành việc gì.
2. **Đối tượng và phạm vi:** nhóm người dùng, loại trang, thị trường và điều kiện áp dụng.
3. **Vai trò:** người thực hiện, người duyệt và điểm cần phối hợp.
4. **Điều kiện đầu vào:** dữ liệu, quyền truy cập, công cụ và quyết định cần có.
5. **Quy trình:** các bước theo thứ tự, mỗi bước có hành động và kết quả mong đợi.
6. **Ví dụ:** trường hợp đúng, trường hợp sai và cách xử lý ngoại lệ.
7. **Tiêu chí nghiệm thu:** điều kiện đạt, cách kiểm tra và bằng chứng cần lưu.
8. **Xử lý lỗi và khôi phục:** dấu hiệu thất bại, hướng khoanh vùng, người cần báo và cách quay lại trạng thái ổn định.
9. **Nguồn tham khảo:** tài liệu chính thức, đặc tả liên quan và tài liệu nội bộ có chủ sở hữu.
10. **Thông tin quản lý:** người sở hữu, người duyệt, phiên bản, ngày cập nhật và lịch sử thay đổi.

Không thêm mục chỉ để làm tài liệu dài hơn. Nếu một hướng dẫn chỉ có ba bước, hãy trình bày ba bước cùng tiêu chí xác minh. Nếu quy trình phức tạp, chia thành các phần nhỏ và liên kết đến tài liệu chuyên sâu.

### 3.1. Viết bước hướng dẫn có thể thực hiện

Mỗi bước nên bắt đầu bằng động từ cụ thể: mở, kiểm tra, đối chiếu, cập nhật, lưu hoặc xác nhận. Nêu rõ nơi thao tác, dữ liệu cần dùng và kết quả mong đợi. Tránh các câu như “đảm bảo SEO tốt” hoặc “tối ưu hợp lý” nếu không giải thích cách đánh giá.

Ví dụ:

| Câu hướng dẫn mơ hồ | Câu hướng dẫn có thể kiểm chứng |
|---|---|
| Kiểm tra URL thân thiện | Đọc URL đã xuất bản, xác nhận phản ánh nội dung chính, không chứa tham số theo dõi và trả về URL chuẩn dự kiến |
| Tối ưu tiêu đề | Đối chiếu tiêu đề với ý định tìm kiếm, nội dung đã xác minh và tiêu đề hiển thị trên trang; ghi lý do nếu thay đổi |
| Kiểm tra index | Mở URL Inspection, xem trạng thái lập chỉ mục, canonical Google chọn và kết quả crawl gần nhất |
| Kiểm tra liên kết | Mở từng liên kết quan trọng, xác nhận đích đến liên quan, trả phản hồi phù hợp và không tạo vòng lặp chuyển hướng |

Khi thao tác phụ thuộc quyền truy cập hoặc giao diện có thể thay đổi, ghi tên công cụ và đường dẫn điều hướng ở mức đủ dùng, đồng thời nêu cách xác minh bằng kết quả thay vì chỉ dựa vào vị trí nút bấm.

## 4. Viết hướng dẫn dành cho biên tập viên

Hướng dẫn biên tập phải giúp người viết chuyển nhu cầu tìm kiếm thành nội dung hữu ích và có căn cứ. Tài liệu cần hỗ trợ cả trước, trong và sau khi xuất bản.

### 4.1. Chuẩn bị trước khi viết

Content brief nên cung cấp:

- Đối tượng đọc và vấn đề họ muốn giải quyết.
- Ý định tìm kiếm chính và các câu hỏi phụ cần trả lời.
- Phạm vi chủ đề, góc tiếp cận và điểm khác biệt có căn cứ của bài.
- Dữ kiện, nguồn sơ cấp, chuyên gia hoặc tài liệu cần tham khảo.
- Các trang hiện có cần cập nhật, liên kết nội bộ nên cân nhắc và nội dung trùng lặp cần tránh.
- Thị trường, ngôn ngữ, đơn vị đo, bối cảnh văn hóa và yêu cầu địa phương hóa nếu có.
- Người duyệt nội dung, hạn hoàn thành và điều kiện xuất bản.

Brief không nên ép người viết lặp lại từ khóa theo mật độ máy móc hoặc tạo độ dài cố định không liên quan đến nhu cầu. Từ khóa giúp nhận diện chủ đề và cách người dùng diễn đạt vấn đề; bài viết cần trả lời vấn đề đó đầy đủ, rõ ràng và trung thực.

### 4.2. Viết và biên tập nội dung

Hướng dẫn nên quy định cách xử lý các yếu tố sau:

| Yếu tố | Hướng dẫn cho biên tập viên | Cách tự kiểm tra |
|---|---|---|
| Tiêu đề | Nêu đúng chủ thể và lợi ích hoặc thông tin chính; không hứa điều bài không cung cấp | Đọc riêng tiêu đề và kiểm tra xem có thể hiểu sai nội dung không |
| Mở bài | Nêu bối cảnh, vấn đề và giá trị bài viết | Người đọc có hiểu bài sẽ giúp họ điều gì sau vài câu đầu không? |
| Cấu trúc | Dùng heading mô tả đúng nội dung từng phần; sắp xếp theo hành trình giải quyết vấn đề | Có phần nào lặp ý hoặc bỏ sót câu hỏi quan trọng không? |
| Dữ kiện | Ghi nguồn, thời điểm, đơn vị và mức độ chắc chắn | Có thể truy ngược từng con số hoặc phát biểu quan trọng về nguồn không? |
| Hình ảnh | Có liên quan, quyền sử dụng rõ, chất lượng đủ tốt và chú thích chính xác | Ảnh có làm người đọc hiểu sai sự kiện hoặc chủ thể không? |
| Liên kết | Dẫn đến nguồn hỗ trợ và trang nội bộ có liên quan thực sự | Đích đến có hoạt động, cập nhật và bổ sung giá trị cho người đọc không? |
| Cập nhật | Sửa khi dữ kiện, sản phẩm, chính sách hoặc bối cảnh thay đổi | Có ghi nội dung đã thay đổi và lý do cập nhật không? |

Đối với nội dung tin tức, cần ghi thời điểm sự kiện và phân biệt thông tin đã xác nhận với dự đoán hoặc đang được điều tra. Với nội dung chuyên môn, nêu giới hạn, giả định và trường hợp không áp dụng. Không bỏ nguồn chỉ vì bài đã có nhiều liên kết hoặc trích dẫn.

### 4.3. Kiểm tra trước xuất bản

Checklist biên tập có thể gồm:

- Bài trả lời đúng mục đích và câu hỏi chính của người đọc.
- Tiêu đề, mở bài, heading và nội dung không mâu thuẫn.
- Dữ kiện quan trọng có nguồn kiểm chứng, đơn vị và thời điểm rõ ràng.
- Hình ảnh, biểu đồ và trích dẫn có quyền sử dụng, chú thích và ngữ cảnh phù hợp.
- Liên kết nội bộ và liên kết ngoài hoạt động, có liên quan.
- Không có nội dung trùng lặp không cần thiết, placeholder, lỗi chính tả hoặc thông tin nhạy cảm ngoài ý muốn.
- Tác giả, người duyệt, ngày xuất bản và ngày cập nhật phản ánh đúng quy trình thực tế.
- Các trường metadata mà template yêu cầu đã được điền đúng.

Biên tập viên nên ghi lại các quyết định ngoại lệ. Ví dụ, nếu tiêu đề cần giữ một thuật ngữ chuyên ngành hoặc bài chưa thể liên kết đến trang liên quan vì trang đích chưa xuất bản, ghi lý do và người cần theo dõi.

## 5. Viết đặc tả cho nhóm phát triển

Developer cần yêu cầu rõ về hành vi mong đợi, phạm vi ảnh hưởng và cách nghiệm thu. Một yêu cầu “tối ưu SEO template bài viết” không đủ để triển khai vì có thể được hiểu thành nhiều thay đổi khác nhau.

### 5.1. Mô tả yêu cầu theo cấu trúc

Mỗi yêu cầu kỹ thuật nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu | ID ổn định để tham chiếu trong ticket, tài liệu và kết quả QA |
| Vấn đề | Hành vi hiện tại và ảnh hưởng đến người dùng hoặc công cụ tìm kiếm |
| Mục tiêu | Kết quả mong đợi sau triển khai |
| Phạm vi | Template, loại URL, thị trường, thiết bị hoặc hệ thống liên quan |
| Quy tắc | Điều kiện và hành vi cụ thể của trang |
| Ngoại lệ | Trường hợp rỗng, lỗi dữ liệu, nội dung riêng tư hoặc trạng thái chưa xuất bản |
| Tiêu chí nghiệm thu | Kết quả quan sát được, có thể kiểm tra bằng URL hoặc phản hồi thực tế |
| Đo lường | Chỉ số hoặc log cần theo dõi sau phát hành |
| Phụ thuộc và rủi ro | Hệ thống, nhóm, quyền truy cập hoặc thay đổi có thể ảnh hưởng |
| Người phụ trách | Người viết yêu cầu, người triển khai, người duyệt và người QA |

### 5.2. Mô tả hành vi SEO cần kiểm tra

Đặc tả có thể cần các nhóm yêu cầu sau tùy loại trang:

**URL và phản hồi HTTP:** quy tắc tạo slug, chuẩn hóa chữ hoa/thường, dấu gạch, tham số, chuyển hướng và mã phản hồi khi nội dung không tồn tại. Nêu rõ URL nào là URL chuẩn và các biến thể cần xử lý.

**HTML và khả năng render:** tiêu đề trang, H1, nội dung chính, liên kết và metadata quan trọng cần xuất hiện trong HTML mà công cụ tìm kiếm có thể xử lý. Nếu nội dung phụ thuộc JavaScript, kiểm tra HTML sau render và trạng thái tải tài nguyên.

**Crawl và index:** quy tắc robots meta, `X-Robots-Tag`, `robots.txt`, canonical và trạng thái xuất bản. Phân biệt trang công khai đủ điều kiện lập chỉ mục với trang nội bộ, trang riêng tư hoặc trang đang chờ duyệt.

**Sitemap và liên kết nội bộ:** xác định URL đủ điều kiện được đưa vào sitemap, cách cập nhật khi xuất bản hoặc gỡ bài, và cách tránh liên kết đến URL lỗi hoặc chuyển hướng không cần thiết.

**Dữ liệu có cấu trúc:** chỉ khai báo thông tin có thật và hiển thị trên trang; xác định loại dữ liệu, trường bắt buộc, trường tùy chọn và cách xử lý khi thiếu dữ liệu. Dữ liệu có cấu trúc không bảo đảm kết quả hiển thị đặc biệt.

**Thị trường và ngôn ngữ:** xác định URL theo ngôn ngữ/thị trường, nội dung địa phương hóa, canonical và `hreflang` nếu website có các phiên bản tương đương. Không dùng một trang dịch tự động hoặc khác nội dung đáng kể như thể chúng luôn là phiên bản tương đương.

**Đo lường:** xác định sự kiện, thông số, hệ thống ghi nhận và cách kiểm tra. Phân biệt dữ liệu phân tích hành vi trên website với dữ liệu hiệu suất tìm kiếm trong Search Console.

Không đưa tất cả các nhóm này vào mọi ticket. Chỉ ghi những phần liên quan đến thay đổi và chỉ rõ mục nào không áp dụng nếu người triển khai có thể hiểu nhầm.

### 5.3. Viết tiêu chí nghiệm thu có thể quan sát

Tiêu chí nghiệm thu phải mô tả kết quả, không chỉ mô tả ý định. Ví dụ cho một template bài viết:

| Điều kiện | Kết quả mong đợi | Cách xác minh |
|---|---|---|
| Bài đã xuất bản và công khai | URL trả `200`, nội dung chính hiển thị, không có `noindex` ngoài dự kiến | Mở URL, kiểm tra response và HTML đã render |
| Bài có URL chuẩn | Canonical trỏ đến URL chuẩn dự kiến | Đọc thẻ canonical trong HTML |
| Bài chưa xuất bản | Không xuất hiện trong sitemap công khai; khách không được xem nội dung nháp | Kiểm tra sitemap và truy cập bằng phiên khách |
| Bài bị gỡ không có trang thay thế | URL trả `404` hoặc `410` theo quy tắc sản phẩm | Gửi request và xác nhận response thực tế |
| Bài có phiên bản ngôn ngữ tương đương | Các phiên bản được liên kết ngôn ngữ đúng và canonical phù hợp | Kiểm tra `hreflang`, canonical và URL đích |
| Sự kiện đo lường được yêu cầu | Sự kiện được ghi nhận một lần theo điều kiện đã mô tả | Kiểm tra công cụ debug hoặc dữ liệu thử nghiệm |

Các ví dụ trên là mẫu để điều chỉnh theo kiến trúc thực tế. Không giả định mọi website dùng cùng quy tắc canonical, trạng thái bản nháp hoặc cách xử lý ngôn ngữ.

## 6. Quy trình phối hợp từ yêu cầu đến phát hành

Quy trình nên có điểm bàn giao rõ ràng để yêu cầu không bị thất lạc giữa biên tập, SEO và phát triển.

1. **Tiếp nhận nhu cầu:** người yêu cầu mô tả vấn đề, người bị ảnh hưởng, URL hoặc ví dụ, mức độ ưu tiên và kết quả mong đợi.
2. **Phân tích SEO và nội dung:** SEO xác định tác động đến nhu cầu tìm kiếm, crawl/index, nội dung, liên kết, thị trường và đo lường. Biên tập viên cung cấp bối cảnh nội dung.
3. **Viết đặc tả:** chuyển quyết định thành quy tắc, phạm vi, ngoại lệ và tiêu chí nghiệm thu. Gắn tài liệu liên quan thay vì sao chép.
4. **Rà soát liên chức năng:** biên tập viên xác nhận tính khả thi trong quy trình nội dung; developer xác nhận giải pháp kỹ thuật; QA xác nhận có thể kiểm tra; nhóm liên quan xem xét rủi ro.
5. **Triển khai:** developer cập nhật mã hoặc cấu hình và ghi lại phần thay đổi, môi trường, phụ thuộc và cách khôi phục.
6. **Kiểm thử:** QA và SEO kiểm tra các URL đại diện, trường hợp biên và tiêu chí nghiệm thu. Biên tập viên kiểm tra nội dung hiển thị.
7. **Phát hành:** ghi phiên bản, thời điểm, người phê duyệt, thay đổi và kế hoạch theo dõi.
8. **Theo dõi:** so sánh kết quả thực tế với mục tiêu, kiểm tra lỗi phát sinh và cập nhật tài liệu nếu hành vi cuối cùng khác đặc tả.

Nếu phát hiện lỗi nghiêm trọng liên quan đến quyền riêng tư, khả năng truy cập hoặc nội dung sai, xử lý theo quy trình sự cố tương ứng. Không chờ một chu kỳ báo cáo SEO mới sửa lỗi đã được xác nhận.

## 7. Mẫu brief và ticket có thể tái sử dụng

### 7.1. Mẫu brief cho nội dung

```text
Tên nội dung:
Người đọc mục tiêu:
Nhu cầu / câu hỏi cần giải quyết:
Ý định tìm kiếm chính:
Các câu hỏi phụ:
Phạm vi và góc tiếp cận:
Nguồn dữ kiện cần dùng:
Trang hiện có cần cập nhật hoặc liên kết:
Thị trường / ngôn ngữ:
Người viết:
Người duyệt:
Điều kiện xuất bản:
Ngày rà soát tiếp theo (nếu có):
```

### 7.2. Mẫu ticket kỹ thuật SEO

```text
ID / Tên yêu cầu:
Vấn đề hiện tại:
Ví dụ URL và bằng chứng:
Mục tiêu sau triển khai:
Phạm vi template / loại trang / thị trường:
Quy tắc mong đợi:
Ngoại lệ và trạng thái biên:
Ảnh hưởng đến crawl / index / nội dung / đo lường:
Tiêu chí nghiệm thu:
Kế hoạch kiểm thử:
Kế hoạch phát hành và khôi phục:
Phụ thuộc:
Người phụ trách / người duyệt:
```

### 7.3. Ví dụ ticket đã điền

**Vấn đề:** Một số trang bài viết đã gỡ vẫn trả mã `200` với thông báo “không tìm thấy nội dung”. Điều này khiến trạng thái HTTP không phản ánh việc tài nguyên đã biến mất.

**Mục tiêu:** Khi bài không còn tồn tại và không có trang thay thế tương đương, URL trả về `404` hoặc `410` theo quy tắc sản phẩm. Khi bài có trang thay thế thực sự tương đương, URL cũ chuyển hướng `301` đến URL mới.

**Phạm vi:** Template bài viết công khai và endpoint phân phối trang tương ứng. Không áp dụng cho trang lưu trữ hợp lệ hoặc trang tạm thời bảo trì.

**Tiêu chí nghiệm thu:**

- URL của bài đã xóa không có trang thay thế trả đúng mã `404` hoặc `410`.
- URL có trang thay thế được chuyển hướng một lần đến đích liên quan.
- Không tạo vòng lặp hoặc chuỗi chuyển hướng không cần thiết.
- Liên kết nội bộ và sitemap được cập nhật theo trạng thái mới.
- Các trang còn hoạt động vẫn trả `200` và nội dung bình thường.

**Bằng chứng:** Lưu URL kiểm thử, mã phản hồi, chuỗi chuyển hướng và kết quả kiểm tra sitemap.

Ví dụ này cho thấy một yêu cầu kỹ thuật cần xác định trạng thái nội dung và trường hợp ngoại lệ. Nếu chỉ ghi “sửa lỗi 404”, developer có thể không biết URL nào cần chuyển hướng và URL nào phải trả mã không tồn tại.

## 8. Kiểm tra tài liệu trước khi công bố

Tài liệu cũng cần được kiểm tra như một sản phẩm. Trước khi đưa vào sử dụng, rà soát:

| Nhóm kiểm tra | Câu hỏi | Dấu hiệu đạt |
|---|---|---|
| Người đọc | Có xác định đúng nhóm và nhiệm vụ không? | Người đọc biết mình cần làm gì và kết quả là gì |
| Phạm vi | Có nói rõ loại trang, thị trường và ngoại lệ không? | Không phải tự đoán nơi áp dụng |
| Tính chính xác | Quy tắc SEO và kỹ thuật có đúng với hành vi mong đợi không? | Có ví dụ và cách kiểm tra cụ thể |
| Khả năng thực hiện | Các bước có đầu vào, hành động và đầu ra không? | Người mới có thể làm theo mà không cần diễn giải thêm ở các bước chính |
| Phối hợp | Có người chịu trách nhiệm, người duyệt và điểm bàn giao không? | Không có bước quan trọng bị bỏ ngỏ |
| Nghiệm thu | Có tiêu chí và bằng chứng rõ không? | QA có thể kết luận đạt hoặc không đạt |
| Duy trì | Có chủ sở hữu, phiên bản và ngày rà soát không? | Biết ai cập nhật khi quy trình thay đổi |
| Liên kết | Tài liệu tham chiếu còn đúng và không trùng lặp nội dung? | Đường dẫn hoạt động, nguồn có thẩm quyền và chủ sở hữu rõ |

Nên nhờ ít nhất một người thuộc nhóm sử dụng thực tế đọc thử. Một tài liệu có thể đúng về mặt chuyên môn nhưng vẫn khó dùng nếu giả định người đọc biết sẵn thuật ngữ hoặc công cụ. Ghi lại câu hỏi người đọc thường hỏi và bổ sung câu trả lời vào đúng phần hướng dẫn.

## 9. Quản lý phiên bản và giữ tài liệu luôn đúng

Tài liệu cần có một nguồn chuẩn, người sở hữu và quy trình cập nhật. Một trang hướng dẫn cũ có thể gây lỗi vận hành nghiêm trọng hơn việc không có hướng dẫn, nhất là khi mô tả sai quy tắc index, canonical, quyền truy cập hoặc quy trình xuất bản.

### 9.1. Metadata tối thiểu

Ở đầu tài liệu hoặc trong hệ thống quản lý tài liệu, ghi:

- Tên tài liệu và mã định danh ổn định.
- Người sở hữu và nhóm sử dụng chính.
- Người duyệt nội dung chuyên môn.
- Trạng thái: bản nháp, đang rà soát, đang áp dụng hoặc đã ngừng dùng.
- Phiên bản và ngày cập nhật gần nhất.
- Phạm vi áp dụng và tài liệu thay thế nếu có.
- Lịch sử thay đổi có ngày, nội dung và người thực hiện.

Không đánh dấu tài liệu là đã áp dụng nếu chưa có người chịu trách nhiệm phê duyệt. Nếu tài liệu chỉ dùng thử nghiệm, ghi rõ môi trường hoặc nhóm thử nghiệm.

### 9.2. Khi nào phải cập nhật

Rà soát tài liệu khi:

- Template, hệ thống quản trị nội dung, quy tắc URL hoặc cấu hình SEO thay đổi.
- Google cập nhật hướng dẫn có ảnh hưởng trực tiếp đến quy trình đang dùng.
- Quy trình biên tập, kiểm duyệt, quyền riêng tư hoặc phân công vai trò thay đổi.
- QA phát hiện tài liệu không khớp với hành vi thực tế.
- Có sự cố lặp lại cho thấy hướng dẫn thiếu bước hoặc thiếu trường hợp ngoại lệ.
- Một thị trường hoặc ngôn ngữ mới được đưa vào phạm vi vận hành.

Khi thay đổi quy tắc, cập nhật tài liệu nguồn và các tài liệu phụ thuộc. Tìm các liên kết tham chiếu đến phiên bản cũ, thông báo cho nhóm đang sử dụng và đánh dấu tài liệu hết hiệu lực nếu đã có bản thay thế.

### 9.3. Đo hiệu quả của tài liệu

Không đánh giá tài liệu chỉ bằng lượt xem hoặc số trang đã viết. Theo dõi các tín hiệu phản ánh công việc có tốt hơn không:

- Tỷ lệ ticket SEO phải hỏi lại vì thiếu yêu cầu hoặc tiêu chí nghiệm thu.
- Số lỗi lặp lại do biên tập viên và developer hiểu khác nhau.
- Thời gian từ lúc nhận yêu cầu đến khi có đặc tả được duyệt.
- Tỷ lệ thay đổi vượt qua QA ở lần kiểm tra đầu tiên.
- Số URL bị lỗi do cấu hình sai sau phát hành, như noindex ngoài dự kiến, canonical sai hoặc sitemap chứa URL không hợp lệ.
- Mức độ cập nhật của tài liệu và số tài liệu không còn chủ sở hữu.

Đặt đường cơ sở trước khi đánh giá thay đổi. Nếu một chỉ số xấu đi, kiểm tra cả độ phức tạp của công việc, nguồn lực, phạm vi thay đổi và cách thu thập dữ liệu; không tự động quy nguyên nhân cho chất lượng tài liệu.

## 10. Dùng tài liệu để xử lý biến động SEO

Khi lưu lượng tìm kiếm giảm, tài liệu phối hợp cần giúp các nhóm cùng làm việc trên một bộ dữ kiện. SEO xác định URL, khoảng thời gian, loại tìm kiếm và mức độ ảnh hưởng. Developer kiểm tra thay đổi kỹ thuật, log, trạng thái phản hồi, crawl và triển khai gần đây. Biên tập viên rà soát thay đổi nội dung, ý định tìm kiếm, độ mới và nguồn thông tin. Mỗi nhóm ghi bằng chứng và giả thuyết riêng.

Runbook chẩn đoán nên tách các hướng kiểm tra:

1. **Dữ liệu:** xác nhận khoảng ngày, múi giờ, bộ lọc, độ trễ và nguồn đo lường.
2. **Phạm vi:** xác định giảm ở một URL, một template, một thị trường, một thiết bị hay toàn website.
3. **Crawl và index:** kiểm tra mã phản hồi, robots, canonical, sitemap, trạng thái lập chỉ mục và thay đổi template.
4. **Nội dung và nhu cầu:** xem thay đổi nội dung, độ chính xác, tính thời sự, mức cạnh tranh và nhu cầu tìm kiếm.
5. **Liên kết:** kiểm tra liên kết nội bộ, liên kết ngoài có liên quan và các thay đổi cấu trúc điều hướng.
6. **Thị trường:** kiểm tra ngôn ngữ, URL địa phương, nội dung bản địa hóa và các phiên bản tương đương.
7. **Hành động và theo dõi:** ghi giả thuyết, mức độ chắc chắn, thay đổi được thực hiện, thời điểm và chỉ số dùng để đánh giá.

Phân biệt Search với Discover khi đọc báo cáo. Search gắn với truy vấn; Discover là nguồn phân phối nội dung theo sở thích và bối cảnh người dùng. Không gộp hai nguồn thành một kết luận về từ khóa hoặc nhu cầu. Tương tự, dữ liệu phân tích trên website cho biết hành vi sau khi truy cập, còn Search Console phản ánh hiệu suất trên bề mặt tìm kiếm tương ứng.

Mẫu ghi nhận sự cố:

```text
Mã sự cố:
Thời điểm phát hiện:
URL / template / thị trường bị ảnh hưởng:
Nguồn dữ liệu và khoảng thời gian:
Chỉ số thay đổi:
Mức độ ảnh hưởng:
Thay đổi gần đây:
Kết quả kiểm tra crawl / index:
Kết quả rà soát nội dung / liên kết:
Giả thuyết và bằng chứng:
Hành động đã thực hiện:
Người phụ trách:
Thời điểm đánh giá lại:
Kết quả sau xử lý:
```

Một kết luận tốt nêu điều đã biết, điều còn là giả thuyết và dữ liệu cần thu thập tiếp. Cách ghi này giúp tránh sửa hàng loạt tiêu đề hoặc cấu hình khi nguyên nhân chưa được khoanh vùng.

## 11. Nguyên tắc để tài liệu thực sự được sử dụng

- Viết theo nhiệm vụ của người đọc, không viết theo cấu trúc phòng ban hoặc lịch sử dự án.
- Dùng thuật ngữ thống nhất và giải thích ở lần xuất hiện đầu tiên; liên kết đến từ điển thay vì định nghĩa khác nhau ở nhiều nơi.
- Đưa ví dụ sát công việc thực tế, gồm cả trường hợp thành công, lỗi và ngoại lệ.
- Đặt checklist tại điểm sử dụng, chẳng hạn trước xuất bản hoặc trước phát hành, để người thực hiện dễ tra cứu.
- Ghi rõ bằng chứng cần lưu và nơi lưu theo quy trình của tổ chức.
- Giữ tài liệu ngắn ở phần thao tác chính, chuyển kiến thức nền hoặc trường hợp hiếm sang mục tham khảo riêng.
- Thu thập phản hồi từ người sử dụng và cập nhật theo lỗi hoặc câu hỏi lặp lại.
- Loại bỏ hoặc đánh dấu tài liệu lỗi thời để tránh hai hướng dẫn cùng được coi là nguồn chuẩn.

Tài liệu hướng dẫn là một phần của quy trình SEO. Khi biên tập viên biết nội dung cần đáp ứng điều gì, developer biết hành vi kỹ thuật phải tạo ra, và QA biết cách chứng minh kết quả, đội ngũ có thể phối hợp trên cùng một định nghĩa về chất lượng. Việc duy trì tài liệu theo phiên bản và bằng chứng thực tế giúp chiến lược SEO được triển khai nhất quán qua các lần thay đổi nội dung, template và thị trường.

## 12. Tài liệu tham khảo

- [Google Search Central: SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide) — nền tảng về cách giúp công cụ tìm kiếm hiểu nội dung và giúp người dùng tìm thấy website.
- [Google Search Central: Search Essentials](https://developers.google.com/search/docs/essentials) — các yêu cầu và nguyên tắc cơ bản để nội dung đủ điều kiện xuất hiện trên Google Search.
- [Google Search Central: Quy định về robots meta tag và X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) — cách kiểm soát việc crawl và lập chỉ mục bằng chỉ thị robots.
- [Google Search Central: Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview) — vai trò và cách xây dựng sitemap cho công cụ tìm kiếm.
- [Google Search Central: Quản lý các phiên bản ngôn ngữ và khu vực](https://developers.google.com/search/docs/specialty/international/localized-versions) — cách khai báo các phiên bản nội dung theo ngôn ngữ và thị trường.
- [Search Console Help: Báo cáo hiệu suất](https://support.google.com/webmasters/answer/7576553?hl=vi) — cách đọc dữ liệu hiệu suất tìm kiếm trong Search Console.

Khi đưa tài liệu vào vận hành, đối chiếu các hướng dẫn chính thức hiện hành và đặc tả kỹ thuật thực tế của website. Nếu hành vi sản phẩm khác ví dụ trong tài liệu, cập nhật đặc tả và tiêu chí nghiệm thu theo hành vi đã được phê duyệt.
