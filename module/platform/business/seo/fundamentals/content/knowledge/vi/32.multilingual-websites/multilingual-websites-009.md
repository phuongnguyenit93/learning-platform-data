# Phân công người duyệt bản dịch, hình ảnh và metadata theo văn hóa từng thị trường

Một website đa ngôn ngữ không thể được xem là hoàn chỉnh chỉ vì nội dung đã được dịch. Một bản dịch đúng ngữ pháp vẫn có thể không phù hợp với thị trường nếu dùng sai cách gọi sản phẩm, hình ảnh không hợp ngữ cảnh, đơn vị đo không quen thuộc hoặc metadata hứa điều trang đích không cung cấp. Ngược lại, hình ảnh đã được bản địa hóa tốt nhưng title, alt text, slug, giá hoặc thông tin giao hàng vẫn giữ nguyên theo thị trường gốc cũng tạo ra trải nghiệm thiếu nhất quán.

Để kiểm soát chất lượng, doanh nghiệp cần phân công người duyệt theo chuyên môn và theo từng thị trường. Người dịch chịu trách nhiệm về ngôn ngữ; reviewer bản địa kiểm tra cách diễn đạt và văn hóa; chuyên gia sản phẩm xác minh thông tin; SEO reviewer kiểm tra khả năng tìm thấy; người phụ trách hình ảnh đánh giá bối cảnh và quyền sử dụng; pháp lý hoặc compliance kiểm tra các tuyên bố có rủi ro. Mỗi locale cần có một người chịu trách nhiệm cuối cùng để quyết định khi có ý kiến khác nhau và bảo đảm phiên bản được phê duyệt mới nhất được xuất bản.

Bài học này hướng dẫn xây dựng ma trận vai trò, lựa chọn reviewer, phân tầng nội dung theo rủi ro, viết localization brief, duyệt bản dịch, hình ảnh và metadata, xử lý bất đồng, quản lý phiên bản và đo lường chất lượng theo từng thị trường. Mục tiêu là tạo quy trình rõ ràng, có thể mở rộng, trong đó mỗi nội dung được duyệt bởi đúng người và mỗi thay đổi đều có bằng chứng, người chịu trách nhiệm và lịch sử.

Sau bài học, bạn có thể:

- Phân biệt dịch thuật, localization và transcreation.
- Xác định vai trò của reviewer ngôn ngữ, thị trường, sản phẩm, SEO, hình ảnh và pháp lý.
- Xây dựng ma trận RACI và quyền phê duyệt cho từng locale.
- Chọn reviewer dựa trên năng lực, kinh nghiệm thị trường và xung đột lợi ích.
- Phân tầng nội dung theo mức độ rủi ro để chọn số vòng duyệt phù hợp.
- Chuẩn bị brief và glossary giúp reviewer hiểu đúng ngữ cảnh.
- Duyệt nội dung, hình ảnh và metadata theo checklist riêng.
- Kiểm tra yếu tố văn hóa mà không dựa trên định kiến.
- Xác minh quyền hình ảnh, tuyên bố sản phẩm và yêu cầu pháp lý địa phương.
- Quản lý phản hồi, bất đồng, phiên bản và lịch sử phê duyệt.
- Thiết lập quy trình publish và kiểm tra sau xuất bản.
- Đo chất lượng bản địa hóa và cải tiến quy trình theo từng thị trường.

## 1. Vì sao cần phân công reviewer theo thị trường?

Một nội dung có thể được sử dụng ở nhiều quốc gia hoặc khu vực, nhưng cách người dùng hiểu và đánh giá nội dung phụ thuộc vào ngôn ngữ, văn hóa, thói quen mua sắm, kỳ vọng dịch vụ và bối cảnh pháp lý tại nơi họ sinh sống.

### Rủi ro khi chỉ dùng một người dịch

Nếu một người dịch chịu trách nhiệm toàn bộ mà không có bước kiểm tra độc lập, các lỗi sau có thể lọt qua:

- Thuật ngữ sản phẩm dịch đúng nghĩa từ điển nhưng không phải cách gọi phổ biến tại thị trường.
- Câu văn đúng ngữ pháp nhưng quá trang trọng, cứng hoặc khó hiểu.
- Ví dụ, hình ảnh hoặc màu sắc không phù hợp với bối cảnh địa phương.
- Đơn vị đo, định dạng ngày, tiền tệ hoặc cách viết địa chỉ không đúng quy ước.
- Title và meta description dịch sát nguồn nhưng không phản ánh cách người dùng tìm kiếm.
- Tuyên bố về bảo hành, giao hàng hoặc hiệu quả sản phẩm không đúng với thị trường.
- Alt text mô tả sai hình ảnh sau khi đội thiết kế thay asset.
- Nội dung dùng từ ngữ có thể mang nghĩa tiêu cực hoặc gây hiểu nhầm tại địa phương.

### Lợi ích của quy trình duyệt có phân vai

- Đúng chuyên gia kiểm tra đúng loại rủi ro.
- Reviewer hiểu bối cảnh và đối tượng mục tiêu.
- Giảm việc sửa đi sửa lại do brief thiếu.
- Tách lỗi ngôn ngữ khỏi lỗi thông tin sản phẩm.
- Bảo đảm hình ảnh, metadata và nội dung thống nhất.
- Có người quyết định cuối cùng khi reviewer bất đồng.
- Có thể mở rộng quy trình khi thêm locale hoặc tăng số lượng trang.

### Không phải mọi nội dung đều cần cùng số vòng duyệt

Một bài hướng dẫn chung, không có tuyên bố nhạy cảm, có thể chỉ cần dịch giả và reviewer bản địa. Trang thanh toán, chính sách đổi trả, nội dung y tế, tài chính hoặc tuyên bố hiệu quả sản phẩm cần thêm chuyên gia nghiệp vụ và pháp lý phù hợp. Quy trình phải dựa trên mức độ rủi ro thay vì áp dụng một chuỗi duyệt dài cho tất cả.

## 2. Phân biệt translation, localization và transcreation

Trước khi phân công người duyệt, cần xác định công việc thực tế là dịch, bản địa hóa hay sáng tạo lại thông điệp.

### Translation — dịch thuật

Dịch thuật chuyển nội dung từ ngôn ngữ nguồn sang ngôn ngữ đích, giữ nguyên ý nghĩa, dữ kiện và mục tiêu. Người dịch cần bảo đảm thuật ngữ, ngữ pháp, giọng điệu và cấu trúc phù hợp.

Phù hợp với:
- Tài liệu kỹ thuật có nội dung ổn định.
- Hướng dẫn sử dụng.
- Nội dung chính sách cần giữ nghĩa chính xác.
- Thông tin sản phẩm đã chuẩn hóa.

### Localization — bản địa hóa

Localization điều chỉnh nội dung để phù hợp với thị trường đích, có thể gồm:
- Cách gọi sản phẩm và dịch vụ.
- Đơn vị đo, tiền tệ và định dạng ngày.
- Ví dụ, địa danh và bối cảnh sử dụng.
- Cách xưng hô và giọng điệu.
- Hình ảnh và biểu tượng.
- Thông tin giao hàng, thanh toán, hỗ trợ.
- Metadata và từ khóa địa phương.

Localization phải giữ đúng dữ kiện và phạm vi sản phẩm. Không được tự thay đổi tính năng, cam kết hoặc điều kiện thương mại chỉ để câu chữ nghe tự nhiên hơn.

### Transcreation — sáng tạo lại thông điệp

Transcreation điều chỉnh cách diễn đạt, ý tưởng hoặc thông điệp marketing để đạt hiệu quả tương đương ở thị trường đích. Cách viết có thể khác đáng kể so với nguồn, nhưng vẫn phải giữ định vị thương hiệu, ý nghĩa cốt lõi và các giới hạn pháp lý.

Phù hợp với:
- Slogan.
- Campaign headline.
- Quảng cáo.
- Nội dung cảm xúc hoặc kể chuyện.
- CTA cần phù hợp hành vi địa phương.

### Chọn loại công việc

| Loại nội dung | Cách xử lý thường phù hợp | Reviewer chính |
|---|---|---|
| Hướng dẫn kỹ thuật | Translation + kiểm tra chuyên môn | Linguist, product SME |
| Trang sản phẩm | Localization | Linguist, market reviewer, product SME |
| Trang danh mục | Localization + SEO review | Market reviewer, SEO |
| Chính sách | Translation có kiểm soát + legal review | Legal, linguist |
| Slogan chiến dịch | Transcreation | Copywriter bản địa, brand |
| Metadata tìm kiếm | Localization + keyword review | SEO reviewer bản địa |
| Hình ảnh quảng cáo | Cultural adaptation | Market reviewer, visual lead |

## 3. Xác định vai trò trong quy trình duyệt

Một quy trình có thể dùng một người đảm nhận nhiều vai trò ở thị trường nhỏ, nhưng trách nhiệm phải được ghi rõ. Không để mọi reviewer cùng chịu trách nhiệm chung mà không ai có quyền chốt.

### Các vai trò chính

**Localization project owner**

- Quản lý kế hoạch, phạm vi và lịch phát hành.
- Chỉ định reviewer cho từng locale.
- Bảo đảm brief, glossary và source files đầy đủ.
- Theo dõi trạng thái và xử lý blocker.
- Chốt phiên bản được phép publish.

**Translator/localizer**

- Chuyển nội dung sang ngôn ngữ đích.
- Giữ ý nghĩa và dữ kiện nguồn.
- Áp dụng glossary, style guide và tone of voice.
- Ghi chú chỗ không thể dịch trực tiếp hoặc cần quyết định từ thị trường.

**In-market linguistic reviewer**

- Kiểm tra độ tự nhiên, chính tả, ngữ pháp và thuật ngữ.
- Đánh giá giọng điệu theo đối tượng.
- Phát hiện cách diễn đạt khó hiểu hoặc không phổ biến.
- Xác nhận biến thể ngôn ngữ đúng thị trường.

**Market/cultural reviewer**

- Đánh giá ví dụ, bối cảnh, hình ảnh và thông điệp.
- Kiểm tra giả định về thói quen, mùa vụ và hành vi địa phương.
- Phát hiện nội dung có thể gây hiểu nhầm hoặc thiếu nhạy cảm.
- Đề xuất điều chỉnh dựa trên bằng chứng và kiến thức thị trường.

**Product/domain SME**

- Xác minh tên, tính năng, thông số và khả năng cung cấp.
- Kiểm tra quy trình, điều kiện sử dụng và giới hạn.
- Xác nhận sản phẩm hoặc dịch vụ có ở thị trường đó.
- Duyệt tuyên bố về hiệu quả và tương thích.

**Local SEO reviewer**

- Nghiên cứu truy vấn và cách diễn đạt tại thị trường.
- Kiểm tra title, meta description, heading, slug và internal anchors.
- Kiểm tra search intent và SERP địa phương.
- Đề xuất nội dung phù hợp mà không nhồi từ khóa.

**Visual/creative reviewer**

- Kiểm tra hình ảnh, video, minh họa và bố cục.
- Đối chiếu ảnh với sản phẩm, phiên bản và thị trường.
- Kiểm tra chữ trên hình, màu sắc, biểu tượng và khả năng đọc.
- Xác nhận quyền sử dụng asset.

**Legal/compliance reviewer**

- Kiểm tra tuyên bố, điều kiện bán hàng và nội dung chịu quy định.
- Xác minh cảnh báo, bảo hành, giá, quyền riêng tư hoặc điều khoản.
- Chỉ định nội dung cần tư vấn chuyên môn tại thị trường.
- Phê duyệt phần thuộc phạm vi pháp lý.

**Publisher/web operations**

- Đưa nội dung đã duyệt lên CMS.
- Gắn đúng locale, URL, metadata và asset.
- Kiểm tra hreflang, canonical và hiển thị.
- Không tự sửa nội dung đã được duyệt nếu không có yêu cầu mới.

### Một người chịu trách nhiệm cuối cùng

Mỗi locale nên có một market owner hoặc localization owner chịu trách nhiệm chốt phiên bản cuối. Người này xác nhận tất cả các cổng bắt buộc đã hoàn thành, xử lý bất đồng và ghi nhận ngoại lệ được chấp thuận.

## 4. Xây dựng ma trận RACI

RACI giúp phân biệt người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người cần được thông báo.

- R — Responsible: trực tiếp thực hiện.
- A — Accountable: chịu trách nhiệm cuối cùng và phê duyệt.
- C — Consulted: tham vấn chuyên môn.
- I — Informed: được thông báo.

### Ma trận mẫu

| Công việc | Project owner | Translator | Market reviewer | Product SME | SEO | Visual | Legal | Publisher |
|---|---|---|---|---|---|---|---|---|
| Chuẩn bị brief | A | C | C | C | C | I | I | I |
| Dịch nội dung | A | R | C | C | I | I | I | I |
| Duyệt ngôn ngữ | A | C | R | I | I | I | I | I |
| Duyệt thông tin sản phẩm | A | C | C | R | I | I | C | I |
| Duyệt cultural fit | A | C | R | C | I | C | C | I |
| Duyệt SEO metadata | A | C | C | C | R | I | I | I |
| Duyệt hình ảnh | A | I | C | C | I | R | C | I |
| Duyệt pháp lý | C | I | C | C | I | C | A/R | I |
| Publish | A | I | I | I | C | C | I | R |
| Kiểm tra sau publish | A | C | C | C | R | C | I | R |

Đây là mẫu tham khảo. Mỗi công việc chỉ nên có một A để tránh trách nhiệm phê duyệt bị phân tán. Với nội dung có rủi ro pháp lý, legal reviewer có thể là A cho phần pháp lý, còn market owner vẫn chịu trách nhiệm phát hành toàn bộ locale.

### Ma trận phê duyệt theo loại nội dung

| Loại nội dung | Linguistic | Market | Product | SEO | Visual | Legal |
|---|---|---|---|---|---|---|
| Bài blog thông tin | Bắt buộc | Bắt buộc | Khi có claim | Bắt buộc | Khi có asset | Theo rủi ro |
| Trang sản phẩm | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc nếu có ảnh | Khi có claim/điều kiện |
| Metadata | Bắt buộc | Bắt buộc | Khi có thông số | Bắt buộc | Alt/asset khi liên quan | Khi có claim |
| Campaign | Bắt buộc | Bắt buộc | Khi có sản phẩm | Theo mục tiêu | Bắt buộc | Theo rủi ro |
| Chính sách | Bắt buộc | Khi có khác biệt địa phương | C | Không phải cổng chính | I | Bắt buộc |
| Hướng dẫn kỹ thuật | Bắt buộc | Khi cần thuật ngữ địa phương | Bắt buộc | Bắt buộc nếu SEO | Khi có hình | Khi có cảnh báo/quy định |

## 5. Chọn reviewer đủ năng lực cho từng locale

Không phải người nói được ngôn ngữ là reviewer phù hợp. Cần đánh giá năng lực theo nhiệm vụ.

### Tiêu chí lựa chọn

- Năng lực ngôn ngữ ở mức phù hợp.
- Hiểu biến thể ngôn ngữ và khu vực.
- Có kiến thức về ngành hoặc sản phẩm.
- Có kinh nghiệm viết hoặc biên tập cho đối tượng mục tiêu.
- Hiểu văn hóa và ngữ cảnh thị trường.
- Có khả năng nhận diện tuyên bố sai hoặc thiếu căn cứ.
- Biết dùng style guide và glossary.
- Có thời gian đáp ứng lịch review.
- Không có xung đột lợi ích ảnh hưởng tính độc lập.

### Người bản địa và chuyên gia thị trường

Người bản địa có thể nhận biết cách diễn đạt tự nhiên, nhưng chưa chắc hiểu sản phẩm hoặc ngành. Chuyên gia thị trường có thể hiểu khách hàng và cạnh tranh, nhưng không nhất thiết là biên tập viên ngôn ngữ.

Với nội dung quan trọng, nên kết hợp:
- Linguistic reviewer bản địa.
- Market/domain reviewer.
- Product SME khi có thông tin kỹ thuật.

### Kiểm tra năng lực trước khi giao việc

Có thể dùng một đoạn thử nghiệm đã ẩn thông tin nhạy cảm:
1. Yêu cầu reviewer sửa lỗi và giải thích lý do.
2. Kiểm tra cách họ xử lý thuật ngữ và biến thể ngôn ngữ.
3. Đưa một ví dụ có yếu tố văn hóa để xem họ nêu rủi ro thế nào.
4. Kiểm tra khả năng phát hiện claim thiếu căn cứ.
5. Đánh giá cách ghi feedback có thể hành động.

Không đánh giá reviewer chỉ bằng số lỗi họ tìm được. Feedback cần đúng, nhất quán và có thể giải thích.

### Tránh reviewer tự duyệt toàn bộ công việc của mình

Người dịch có thể tự kiểm tra trước khi gửi, nhưng nội dung quan trọng cần có bước review độc lập. Với đội nhỏ, người khác có thể đảm nhận review chéo; nếu không có nguồn lực, phải ghi rõ mức đảm bảo và giới hạn.

## 6. Tạo localization brief trước khi dịch

Brief giúp translator và reviewer hiểu mục tiêu, đối tượng, bối cảnh và giới hạn. Thiếu brief thường dẫn đến nhiều vòng sửa vì mỗi người hiểu nội dung theo một cách.

### Nội dung brief

- Locale: ngôn ngữ và thị trường cụ thể.
- Audience: nhóm người đọc.
- Purpose: mục tiêu của trang.
- Content type: product page, blog, campaign, policy...
- Source material: nội dung nguồn và phiên bản.
- Product context: model, tính năng, giá và availability.
- Tone of voice: giọng điệu.
- Terminology: glossary và từ không dịch.
- Cultural notes: ví dụ, biểu tượng hoặc nội dung cần chú ý.
- SEO target: truy vấn, intent và trang đích.
- Visual assets: ảnh, video, bản quyền và thông tin cần thay.
- Legal constraints: claim hoặc điều kiện cần duyệt.
- Deadline và reviewer.
- Acceptance criteria: tiêu chí hoàn thành.

### Brief phải nêu rõ điều không được thay đổi

Ví dụ:
- Không thay đổi thông số sản phẩm.
- Không thêm cam kết hiệu quả.
- Không đổi điều kiện bảo hành.
- Không tự chuyển đổi giá hoặc thuế nếu chưa có dữ liệu thị trường.
- Không xóa cảnh báo.
- Không thay hình ảnh model khác.
- Không dùng bản dịch tự động làm nội dung cuối nếu chưa review.

### Mẫu localization brief

~~~text
PROJECT:
CONTENT ID:
SOURCE URL/FILE:
SOURCE VERSION:
TARGET LOCALE:
MARKET OWNER:
TARGET AUDIENCE:
CONTENT TYPE:
USER INTENT:
BUSINESS GOAL:

PRODUCT/SERVICE CONTEXT
- Product/model:
- Applicable market:
- Availability:
- Price/currency:
- Warranty/support:
- Verified product claims:

LANGUAGE
- Preferred language variant:
- Tone of voice:
- Glossary:
- Terms not to translate:
- Reading level:

CULTURAL CONTEXT
- Relevant local examples:
- Imagery constraints:
- Symbols/colors to review:
- Seasonal/contextual factors:

SEO
- Primary query:
- Supporting queries:
- Search intent:
- Local SERP notes:
- Target URL:
- Title/meta constraints:

ASSETS
- Image/video IDs:
- Rights/permissions:
- Required adaptations:
- Alt text requirements:

REVIEW
- Translator:
- Linguistic reviewer:
- Market reviewer:
- Product SME:
- SEO reviewer:
- Visual reviewer:
- Legal reviewer:
- Final approver:
- Deadline:
- Acceptance criteria:
~~~

## 7. Duyệt bản dịch về ngôn ngữ và giọng điệu

Linguistic review cần kiểm tra cả độ chính xác và khả năng đọc tự nhiên. Một bản dịch sát chữ có thể làm mất ý nghĩa nếu thành ngữ hoặc cấu trúc câu không phù hợp.

### Checklist ngôn ngữ

- Ngữ pháp và chính tả đúng.
- Dấu câu và cách viết phù hợp locale.
- Cách xưng hô nhất quán.
- Thuật ngữ đúng ngành.
- Tên thương hiệu và tên sản phẩm được giữ đúng.
- Không còn nội dung nguồn chưa dịch ngoài chủ đích.
- Không có lỗi mã hóa hoặc ký tự.
- Không lặp hoặc bỏ sót câu.
- Giọng điệu phù hợp đối tượng.
- Câu văn tự nhiên khi đọc thành tiếng.
- CTA rõ ràng và đúng mức độ trang trọng.
- Nội dung không tạo nghĩa khác so với bản nguồn.

### Kiểm tra biến thể ngôn ngữ

Một ngôn ngữ có thể có nhiều biến thể:
- English (US) và English (UK).
- Portuguese (Brazil) và Portuguese (Portugal).
- Spanish (Mexico) và Spanish (Spain).
- French (France) và French (Canada).
- Chinese Simplified và Traditional theo locale.

Không chỉ thay vài từ khác biệt. Cần xác định biến thể cho chính tả, từ vựng, dấu câu, định dạng, cách gọi sản phẩm và kỳ vọng người đọc.

### Tone of voice

Ghi rõ:
- Trang trọng hay thân thiện.
- Dùng ngôi thứ nhất hay thứ hai.
- Cách xưng hô với khách hàng.
- Mức độ trực tiếp trong CTA.
- Cách diễn đạt lời xin lỗi, cảnh báo và cam kết.
- Từ ngữ thương hiệu cần giữ.

### Back translation có cần thiết?

Dịch ngược có thể hỗ trợ phát hiện sai lệch ở nội dung quan trọng, nhưng không chứng minh bản dịch tự nhiên hoặc đúng văn hóa. Không dùng back translation thay cho reviewer bản địa. Với chính sách hoặc claim nhạy cảm, có thể kết hợp kiểm tra song ngữ và review chuyên môn.

## 8. Duyệt hình ảnh theo văn hóa và thị trường

Hình ảnh có thể truyền tải ý nghĩa khác với câu chữ. Một asset phù hợp ở thị trường gốc chưa chắc phù hợp tại thị trường đích.

### Các yếu tố cần xem xét

- Nhân vật và cách thể hiện con người.
- Trang phục và bối cảnh.
- Không gian gia đình, nơi làm việc hoặc cửa hàng.
- Thực phẩm, vật dụng và hoạt động đời sống.
- Màu sắc, biểu tượng và cử chỉ.
- Kiến trúc, địa danh và môi trường.
- Hình ảnh mùa vụ hoặc sự kiện.
- Chữ xuất hiện trong ảnh.
- Sự phù hợp với sản phẩm và đối tượng.
- Khả năng tiếp cận và độ tương phản.

### Tránh đánh giá dựa trên định kiến

Không giả định mọi người trong một quốc gia có cùng tôn giáo, thói quen, quan điểm hoặc phong cách sống. Reviewer cần chỉ ra rủi ro cụ thể dựa trên bối cảnh, đối tượng và mục tiêu; không yêu cầu thay ảnh chỉ vì một nhận xét chung chung như “thị trường này không thích màu đó”.

### Kiểm tra tính chân thực

- Ảnh có thể hiện đúng sản phẩm bán tại thị trường?
- Model hoặc phụ kiện có đúng phiên bản?
- Bối cảnh có gây hiểu nhầm về nơi bán hoặc dịch vụ?
- Nhân vật có được dùng đúng quyền và mục đích?
- Ảnh có thể khiến người xem hiểu sai kết quả hoặc công dụng?
- Có yếu tố địa phương giả tạo hoặc gây phản cảm?

### Quyền sử dụng và đồng ý

Cần xác minh:
- Quyền sử dụng hình ảnh.
- Phạm vi lãnh thổ.
- Thời hạn giấy phép.
- Kênh được phép sử dụng.
- Model release nếu có người nhận diện được.
- Quyền thương hiệu và tài sản của bên thứ ba.
- Quyền chỉnh sửa hoặc tạo phiên bản địa phương.

Không mặc định ảnh có trên internet là ảnh được phép sử dụng. Không crop bỏ watermark hoặc dấu hiệu quyền tác giả để đưa vào chiến dịch.

### Chữ trên hình và đồ họa

Nếu ảnh có chữ:
- Dịch và kiểm tra lại nội dung.
- Giữ đúng tên sản phẩm và thông số.
- Kiểm tra xuống dòng và khả năng đọc.
- Kiểm tra layout khi chữ dài hơn.
- Cập nhật CTA và đơn vị.
- Tạo alt text phù hợp với ảnh cuối cùng.

### Ma trận quyết định hình ảnh

| Tình huống | Hành động |
|---|---|
| Ảnh sản phẩm giống nhau ở mọi thị trường | Giữ asset, kiểm tra nhãn/claim |
| Ảnh có chữ nguồn | Thiết kế bản locale hoặc thay chữ |
| Bối cảnh không phù hợp người dùng đích | Chọn asset khác có quyền hợp lệ |
| Model sản phẩm khác thị trường | Thay đúng model và xác minh |
| Ảnh có biểu tượng dễ hiểu nhầm | Tham vấn market reviewer |
| Không rõ quyền sử dụng | Giữ lại, yêu cầu xác minh quyền |

## 9. Duyệt metadata theo ngôn ngữ và thị trường

Metadata giúp người dùng và công cụ tìm kiếm hiểu nội dung trước khi truy cập. Metadata dịch nguyên văn từ thị trường gốc có thể không phù hợp với cách người dùng tìm kiếm tại địa phương.

### Các trường cần duyệt

- URL slug.
- Title tag.
- Meta description.
- H1.
- H2/H3 quan trọng.
- Image alt text.
- Image filename khi có quy trình quản lý.
- Open Graph title/description/image.
- Structured data.
- Breadcrumb labels.
- Internal link anchors.
- Canonical.
- Hreflang.
- Ngày xuất bản/cập nhật.
- Product name, price, currency và availability.

### Title và meta description

Reviewer cần kiểm tra:
- Có diễn đạt đúng intent không?
- Có dùng cách gọi tự nhiên tại locale không?
- Có nhắc đúng sản phẩm/dịch vụ không?
- Có claim hoặc giá trị không được chứng minh không?
- Có bị cắt hoặc khó hiểu khi hiển thị không?
- Có trùng lặp không cần thiết với trang khác?
- CTA có phù hợp văn hóa và mục tiêu không?

Không nhồi từ khóa hoặc dịch nguyên cấu trúc title nguồn nếu người dùng địa phương diễn đạt khác.

### URL slug

Slug nên:
- Dễ đọc và nhất quán.
- Phản ánh nội dung.
- Ổn định sau khi publish.
- Dùng quy tắc xử lý dấu và ký tự rõ.
- Không chứa từ ngữ gây hiểu nhầm.
- Tránh thay đổi chỉ để khớp một biến thể từ khóa nhỏ.

Nếu thay slug sau publish, cần redirect và cập nhật canonical, hreflang, sitemap và internal links.

### Alt text

Alt text mô tả nội dung và chức năng của ảnh trong ngữ cảnh. Không dùng alt để nhồi từ khóa. Khi ảnh được thay theo locale, alt text phải mô tả asset thực tế chứ không giữ mô tả của ảnh nguồn.

### Structured data

Các trường như name, description, brand, offers, priceCurrency, availability, address và inLanguage phải phản ánh nội dung đúng thị trường. Không sao chép giá, tiền tệ, tồn kho hoặc chính sách từ locale khác.

### Hreflang và canonical

Reviewer SEO cần kiểm tra:
- Locale code đúng.
- Trang tương ứng có tồn tại.
- URL hreflang là URL chuẩn.
- Các phiên bản có liên kết tương ứng hai chiều theo cấu hình.
- Canonical không trỏ nhầm sang locale khác khi trang đích có nội dung địa phương độc lập.
- x-default được dùng khi có trang chọn ngôn ngữ phù hợp.

Linguistic reviewer không phải người duy nhất quyết định cấu hình kỹ thuật. SEO/web operations chịu trách nhiệm kiểm tra triển khai.

## 10. Kiểm tra văn hóa trong nội dung và thông điệp

Cultural review không chỉ là kiểm tra xem một từ có gây xúc phạm hay không. Nó còn xem cách nội dung đặt vấn đề, ví dụ, giả định, hình ảnh và CTA có phù hợp với bối cảnh người đọc hay không.

### Những yếu tố cần kiểm tra

- Cách gọi tên và xưng hô.
- Cách diễn đạt sự tôn trọng.
- Mức độ trực tiếp của lời mời mua.
- Ví dụ về gia đình, công việc hoặc đời sống.
- Mùa vụ và sự kiện địa phương.
- Thói quen thanh toán và giao hàng.
- Định dạng ngày, giờ và đơn vị.
- Mức độ tin cậy cần có trước khi ra quyết định.
- Cách thể hiện giá, khuyến mãi và điều kiện.
- Biểu tượng hoặc hình ảnh có thể có nghĩa khác.

### Tránh khái quát hóa văn hóa

Không biến nhận xét cá nhân thành quy tắc cho toàn thị trường. Reviewer cần phân biệt:
- Quy định hoặc quy ước có nguồn xác minh.
- Thói quen phổ biến có dữ liệu hỗ trợ.
- Quan sát định tính.
- Sở thích cá nhân.

Nếu chưa có bằng chứng, ghi nhận là giả thuyết cần kiểm tra thay vì yêu cầu thay đổi toàn bộ nội dung.

### Transcreation có kiểm soát

Khi cần viết lại thông điệp, reviewer phải giữ:
- Lợi ích cốt lõi.
- Định vị thương hiệu.
- Điều kiện và giới hạn sản phẩm.
- Tính chính xác của claim.
- Hành động mong muốn.
- Quyền và nghĩa vụ của khách hàng.

Có thể thay ví dụ, nhịp câu hoặc hình ảnh khi có lý do thị trường, nhưng không được tự thêm cam kết hoặc lợi ích không có trong nguồn.

## 11. Phân tầng rủi ro và xác định số vòng duyệt

Một quy trình tốt tập trung review chuyên sâu vào nội dung có thể gây tác động lớn.

### Rủi ro thấp

Ví dụ:
- Bài kiến thức phổ thông.
- Nội dung giới thiệu thương hiệu đã được phê duyệt.
- Hướng dẫn điều hướng không chứa claim nhạy cảm.

Review có thể gồm translator và linguistic reviewer; market reviewer tham gia khi có yếu tố địa phương.

### Rủi ro trung bình

Ví dụ:
- Trang sản phẩm thông thường.
- Nội dung so sánh tính năng.
- Trang danh mục.
- Campaign có giá hoặc khuyến mãi.
- Nội dung có hình ảnh người hoặc bối cảnh địa phương.

Cần thêm product SME, SEO và visual review theo phạm vi.

### Rủi ro cao

Ví dụ:
- Tuyên bố sức khỏe, an toàn, tài chính hoặc hiệu quả có điều kiện.
- Điều khoản, chính sách, bảo hành và quyền người tiêu dùng.
- Nội dung liên quan dữ liệu cá nhân.
- Cảnh báo kỹ thuật.
- Claim được điều chỉnh theo thị trường.
- Nội dung có thể ảnh hưởng quyết định quan trọng.

Cần reviewer chuyên môn và legal/compliance tại thị trường liên quan. Nếu không có người đủ năng lực, nội dung phải chờ xác minh; không bỏ qua bước chỉ để kịp lịch.

### Ma trận phân tầng

| Mức | Loại nội dung | Reviewer tối thiểu |
|---|---|---|
| Low | Nội dung thông tin ổn định | Linguistic |
| Medium | Product/category/marketing | Linguistic + market + product/SEO/visual theo nội dung |
| High | Legal, safety, sensitive claims | Linguistic + domain SME + legal/compliance + market owner |

Phân tầng là công cụ quản trị nội bộ. Doanh nghiệp cần điều chỉnh theo ngành, sản phẩm và yêu cầu tại từng thị trường.

## 12. Quy trình review theo từng vòng

Mỗi vòng duyệt cần có đầu vào, người chịu trách nhiệm và tiêu chí hoàn thành. Tránh gửi cùng một file cho nhiều người mà không nói rõ họ cần kiểm tra điều gì.

### Vòng 1: Source readiness

Project owner xác nhận:
- Nội dung nguồn là phiên bản mới nhất.
- Sản phẩm và thông tin đúng.
- Brief đầy đủ.
- Asset có quyền sử dụng.
- Claim và điều kiện đã có nguồn.
- Locale và người duyệt đã được xác định.

### Vòng 2: Translation/localization

Translator:
- Dịch hoặc bản địa hóa theo brief.
- Áp dụng glossary.
- Đánh dấu chỗ cần quyết định.
- Không tự thay đổi dữ kiện.
- Ghi nhận câu không thể dịch trực tiếp.

### Vòng 3: Linguistic và market review

Reviewer:
- Kiểm tra ngôn ngữ.
- Kiểm tra biến thể locale.
- Đánh giá ngữ cảnh văn hóa.
- Kiểm tra ví dụ, CTA và cách xưng hô.
- Ghi feedback có vị trí và lý do.

### Vòng 4: Product và legal review

Chuyên gia:
- Kiểm tra thông số và claim.
- Xác minh khả năng cung cấp.
- Duyệt cảnh báo và điều kiện.
- Kiểm tra yêu cầu pháp lý thuộc phạm vi.

### Vòng 5: SEO và visual review

SEO:
- Kiểm tra intent, title, meta, slug, headings, alt và internal links.
- Xác minh URL, canonical và hreflang.
Visual:
- Kiểm tra asset, chữ trên hình, bố cục, quyền và tính phù hợp.

### Vòng 6: Final approval và publish

Market owner:
- Xác nhận các cổng bắt buộc đã hoàn thành.
- Xử lý feedback còn mở.
- Chấp nhận hoặc từ chối ngoại lệ.
- Chốt phiên bản.
Publisher:
- Đưa đúng phiên bản lên đúng locale.
- Kiểm tra hiển thị, metadata và asset.
- Ghi ngày publish và URL.

### Sơ đồ quy trình

~~~mermaid
flowchart TD
    A[Source readiness và localization brief] --> B[Translator/localizer]
    B --> C[Linguistic review]
    C --> D[Market và cultural review]
    D --> E[Product/domain review]
    E --> F[SEO và visual review]
    F --> G{Có legal/compliance gate?}
    G -- Có --> H[Legal/compliance review]
    G -- Không --> I[Final approval]
    H --> I
    I --> J{Tất cả lỗi blocker đã đóng?}
    J -- Không --> K[Trả về đúng owner để sửa]
    K --> C
    J -- Có --> L[Publish locale]
    L --> M[Post-publish QA và theo dõi]
~~~

Không phải mọi loại nội dung đều cần tất cả các bước. Project owner có thể bỏ qua một gate không liên quan, nhưng phải ghi lý do và không được bỏ qua gate bắt buộc theo mức rủi ro.

## 13. Viết feedback để người thực hiện có thể sửa

Feedback mơ hồ làm tăng số vòng trao đổi. Reviewer cần nêu vị trí, vấn đề, lý do và đề xuất.

### Mẫu feedback

~~~text
Issue ID:
Locale:
Content ID:
Asset/metadata field:
Location in source:
Current version:
Issue type:
Severity:
Observed problem:
Why it matters:
Suggested change:
Evidence/reference:
Owner:
Due date:
Status:
~~~

### Ví dụ feedback tốt

- Vị trí: title trang sản phẩm.
- Loại lỗi: thuật ngữ.
- Vấn đề: từ đang dùng phổ biến ở locale khác, người mua địa phương thường dùng tên gọi khác.
- Lý do: có thể làm người dùng khó nhận diện sản phẩm.
- Đề xuất: dùng thuật ngữ trong glossary đã được market reviewer xác nhận.
- Bằng chứng: kết quả nghiên cứu truy vấn và tài liệu sản phẩm.

### Phân loại severity

- Blocker: sai thông tin, rủi ro pháp lý/an toàn, sai thị trường, sai sản phẩm hoặc asset không có quyền.
- Major: sai intent, thuật ngữ quan trọng, metadata gây hiểu nhầm, hình ảnh không phù hợp.
- Minor: lỗi văn phong, dấu câu hoặc cách diễn đạt không ảnh hưởng nghĩa.
- Suggestion: đề xuất cải thiện, không bắt buộc trước publish.

### Không sửa trực tiếp thiếu kiểm soát

Nếu reviewer sửa file trực tiếp, hệ thống cần ghi người sửa, thời gian và phiên bản. Không để nhiều bản copy qua email hoặc chat khiến không biết bản nào là bản cuối.

## 14. Xử lý bất đồng giữa reviewer

Bất đồng có thể xảy ra khi ngôn ngữ tự nhiên khác với thuật ngữ sản phẩm, khi SEO đề xuất cụm từ khác với brand voice hoặc khi market reviewer yêu cầu thay asset mà brand team muốn giữ.

### Quy tắc giải quyết

1. Xác định đây là lỗi dữ kiện, quy định, ngôn ngữ hay sở thích.
2. Tìm nguồn có thẩm quyền cho loại quyết định đó.
3. Đánh giá tác động tới người dùng và mục tiêu trang.
4. Đề xuất phương án đáp ứng cả tính chính xác và trải nghiệm.
5. Nếu còn bất đồng, chuyển tới người chịu trách nhiệm cuối cùng.
6. Ghi quyết định và lý do vào decision log.

### Thứ tự ưu tiên

- An toàn, tính hợp pháp và dữ kiện chính xác là điều kiện bắt buộc.
- Ý nghĩa sản phẩm và điều kiện thương mại không được thay đổi tùy tiện.
- Ngôn ngữ phải tự nhiên và đúng locale.
- SEO phải phục vụ intent mà không làm sai thông điệp.
- Brand voice và sở thích hình ảnh được tối ưu trong các giới hạn trên.

### Decision log

~~~text
Decision ID:
Locale:
Content ID:
Issue:
Options considered:
Evidence:
Reviewer positions:
Decision:
Decision owner:
Reason:
Date:
Follow-up required:
~~~

Không dùng biểu quyết đa số để quyết định vấn đề kỹ thuật hoặc pháp lý. Người có chuyên môn và quyền phê duyệt phù hợp phải chịu trách nhiệm.

## 15. Duyệt metadata SEO theo từng thị trường

Metadata cần được review cùng nội dung, không phải một bước dịch tự động ở cuối.

### Nghiên cứu truy vấn địa phương

SEO reviewer bản địa cần xem:
- Cách người dùng gọi sản phẩm.
- Từ đồng nghĩa và biến thể địa phương.
- Truy vấn có thương hiệu và không thương hiệu.
- Search intent.
- Cách SERP thể hiện nội dung.
- Từ ngữ có thể mang nghĩa khác ở locale.
- Cụm từ không nên dùng do sai claim hoặc không phù hợp.

### Title tag

Kiểm tra:
- Chủ đề chính xuất hiện rõ.
- Cách diễn đạt tự nhiên.
- Không nhồi từ khóa.
- Không hứa hẹn ngoài nội dung.
- Phân biệt đúng locale và sản phẩm.
- Không trùng title của trang khác khi có thể tránh.

### Meta description

Kiểm tra:
- Tóm tắt đúng nội dung.
- Nêu lợi ích có thật.
- CTA phù hợp.
- Giá, điều kiện hoặc thời hạn có căn cứ.
- Không tạo cam kết không được hỗ trợ.

### Slug và URL

Cần có quy tắc cho:
- Unicode và dấu.
- Transliteration nếu dùng.
- Dấu phân cách.
- Chữ hoa/thường.
- Thay đổi slug.
- Redirect.
- Canonical.
- Hreflang.

Không tạo slug khác nhau cho cùng nội dung chỉ vì một reviewer thích cách viết khác nếu URL đã được publish và không có lý do thay đổi đủ mạnh.

### Alt text và metadata hình ảnh

Alt text phải mô tả hình ảnh cuối cùng. Nếu asset đổi từ ảnh lifestyle sang ảnh packshot, alt text cũng cần cập nhật. Tên file có thể theo quy ước CMS; không cần thay đổi mọi filename chỉ để chứa từ khóa.

### Open Graph và chia sẻ

Kiểm tra title, description, ảnh xem trước và locale khi nội dung được chia sẻ trên nền tảng khác. Hình ảnh preview cần đúng thị trường và không chứa giá/claim đã hết hạn.

## 16. Quản lý glossary và style guide theo locale

Glossary và style guide giúp các reviewer nhất quán giữa nhiều trang, nhiều người và nhiều đợt phát hành.

### Glossary

Mỗi thuật ngữ có thể gồm:
- Source term.
- Approved target term.
- Forbidden/avoid term.
- Definition.
- Product context.
- Locale.
- Example sentence.
- Source/evidence.
- Approver.
- Date/version.

### Style guide

Nên quy định:
- Biến thể ngôn ngữ.
- Chính tả.
- Dấu câu.
- Cách viết số, ngày và giờ.
- Đơn vị đo.
- Cách viết tiền tệ.
- Xưng hô.
- Giọng điệu.
- Cách viết thương hiệu và model.
- Quy tắc CTA.
- Cách diễn đạt cảnh báo.
- Quy tắc dùng chữ trong hình.

### Quy tắc cập nhật

Khi thay thuật ngữ:
1. Ghi lý do và bằng chứng.
2. Xác định các trang bị ảnh hưởng.
3. Tham vấn reviewer và product owner.
4. Cập nhật glossary.
5. Lên lịch cập nhật nội dung đã publish.
6. Không tự thay toàn bộ bằng find/replace nếu thuật ngữ phụ thuộc ngữ cảnh.

## 17. Quản lý hình ảnh và metadata asset

Một asset có thể có nhiều phiên bản theo locale. Cần có hệ thống nhận diện để tránh publish nhầm ảnh.

### Asset record

~~~text
Asset ID:
Master asset:
Locale:
Market:
Product/model:
Variant:
File URL:
Image purpose:
Text embedded:
Alt text:
Rights owner:
License territory:
License expiry:
Model release:
Approved channels:
Visual reviewer:
Market reviewer:
Version:
Approval status:
~~~

### Quy trình asset

- Chọn master asset.
- Xác định cần giữ nguyên, crop, thay chữ hay thay hình.
- Kiểm tra quyền sử dụng.
- Tạo bản locale.
- Review chất lượng và cultural fit.
- Duyệt alt text.
- Gắn đúng asset vào trang locale.
- Kiểm tra hiển thị thực tế.

### Không làm mất tính chính xác sản phẩm

Không chỉnh màu, kích thước hoặc thành phần sản phẩm theo cách làm người mua hiểu sai. Nếu hình ảnh có tính minh họa, ghi rõ khi cần. Ảnh sản phẩm cần thể hiện đúng phiên bản đang bán ở thị trường.

### Asset library và quyền

Nên lưu master và bản locale trong hệ thống có versioning, quyền truy cập và thông tin license. Không để file cuối cùng chỉ tồn tại trên máy cá nhân của designer hoặc trong một cuộc trò chuyện.

## 18. Quản lý pháp lý và claim theo thị trường

Cùng một claim marketing có thể được chấp nhận ở thị trường này nhưng cần điều kiện hoặc cách diễn đạt khác ở thị trường khác. Reviewer pháp lý cần tham gia khi nội dung có rủi ro.

### Các nhóm cần xem xét

- Tuyên bố hiệu quả hoặc công dụng.
- Tuyên bố sức khỏe hoặc an toàn.
- Giá, thuế và khuyến mãi.
- Điều kiện bảo hành và đổi trả.
- Giao hàng và thời gian cam kết.
- Quyền riêng tư và dữ liệu cá nhân.
- Nội dung tài chính hoặc so sánh.
- Chứng nhận và tiêu chuẩn.
- Nội dung liên quan trẻ em hoặc nhóm dễ bị tổn thương.

### Nguyên tắc

- Không dịch claim thành một cam kết mạnh hơn.
- Không bỏ điều kiện hoặc chú thích.
- Không dùng chứng nhận không áp dụng tại thị trường.
- Không tự chuyển đổi điều khoản pháp lý.
- Không dùng một disclaimer chung thay cho review chuyên môn.
- Ghi rõ nguồn và ngày xác minh.

Bài này không thay thế tư vấn pháp lý tại từng quốc gia. Khi yêu cầu địa phương chưa rõ, legal/compliance owner cần xác minh trước khi publish.

## 19. Thiết lập workflow và trạng thái trong hệ thống nội dung

Workflow cần thể hiện rõ ai đang giữ việc, việc nào bị chặn và bản nào được phép xuất bản.

### Trạng thái tham khảo

- Draft: nội dung nguồn đang được chuẩn bị.
- Ready for localization: brief và source đã sẵn sàng.
- In translation: translator đang xử lý.
- Linguistic review: đang kiểm tra ngôn ngữ.
- Market review: đang kiểm tra địa phương.
- Product review: đang xác minh chuyên môn.
- SEO review: đang kiểm tra metadata và intent.
- Visual review: đang duyệt asset.
- Legal review: đang chờ phê duyệt pháp lý.
- Changes requested: cần sửa.
- Approved: đủ điều kiện publish.
- Published: đã xuất bản.
- Post-publish QA: đang kiểm tra sau xuất bản.
- Archived: đã ngừng sử dụng.

Không cần dùng mọi trạng thái cho mọi nội dung. Chọn workflow phù hợp, nhưng trạng thái phải phân biệt rõ “đang review” và “đã được duyệt”.

### Phân công theo từng locale

Mỗi task nên có:
- Content ID.
- Locale.
- Reviewer role.
- Assignee.
- Due date.
- Status.
- Version.
- Dependency.
- Approval result.
- Comment/issue link.

### Không publish từ bản chưa duyệt

Publisher chỉ dùng phiên bản đã được final approver xác nhận. Nếu có chỉnh sửa sau phê duyệt, phải xác định chỉnh sửa có làm mất hiệu lực của một hoặc nhiều gate review hay không.

## 20. SLA và quản lý năng lực reviewer

Review quá chậm có thể làm trễ phát hành; review quá nhanh nhưng thiếu chuyên môn có thể làm tăng lỗi. Cần lập lịch dựa trên khối lượng và rủi ro.

### Ước lượng công việc

Xem xét:
- Số từ hoặc số màn hình.
- Số asset.
- Số trường metadata.
- Mức độ phức tạp của sản phẩm.
- Số vòng duyệt.
- Tỷ lệ nội dung mới và nội dung tái sử dụng.
- Mức độ rủi ro.
- Thời gian phản hồi từ SME/legal.

### SLA tham khảo

Có thể đặt:
- Xác nhận nhận task trong một khoảng thời gian nội bộ.
- Review ngôn ngữ trong thời hạn theo độ dài.
- Review kỹ thuật theo lịch SME.
- Legal review có thời hạn riêng.
- Escalation khi quá hạn.
- Buffer cho sửa đổi và kiểm tra sau publish.

Không đặt SLA giống nhau cho một title ngắn và một bộ chính sách dài. Không yêu cầu reviewer duyệt nội dung ngoài chuyên môn chỉ để đáp ứng deadline.

### Dự phòng reviewer

Mỗi locale quan trọng nên có:
- Reviewer chính.
- Reviewer thay thế.
- Product SME liên hệ.
- Legal contact khi cần.
- Người có quyền chốt.

Không để một cá nhân duy nhất trở thành điểm nghẽn cho toàn bộ hoạt động của thị trường.

## 21. Đo lường chất lượng và hiệu quả review

Cần đo chất lượng bản địa hóa và hiệu quả quy trình, không chỉ đo tốc độ hoàn thành.

### Chỉ số chất lượng

- Lỗi nghiêm trọng phát hiện sau publish.
- Tỷ lệ lỗi ngôn ngữ theo loại.
- Tỷ lệ metadata cần sửa sau publish.
- Số claim hoặc thông tin sản phẩm sai.
- Số asset bị thay sau publish.
- Tỷ lệ feedback được xử lý đúng hạn.
- Số lần phải rollback.

### Chỉ số vận hành

- Thời gian từ source-ready tới approval.
- Thời gian mỗi vòng review.
- Số vòng sửa trung bình.
- Tỷ lệ task quá hạn.
- Khối lượng theo reviewer.
- Tỷ lệ blocker do thiếu brief hoặc dữ liệu.
- Chi phí review theo locale và loại nội dung.

### Chỉ số thị trường/SEO

- Organic impressions và clicks theo locale.
- CTR và landing page engagement.
- Search queries địa phương.
- Tỷ lệ chuyển đổi.
- Tỷ lệ thoát hoặc hành vi không hoàn thành nhiệm vụ.
- Phản hồi khách hàng về nội dung và hình ảnh.
- Hiệu suất theo sản phẩm hoặc chiến dịch.

Không dùng traffic tăng để kết luận chất lượng dịch thuật tốt hơn nếu không kiểm soát mùa vụ, ngân sách, thay đổi sản phẩm và SERP. Không dùng số lỗi thấp để đánh giá reviewer nếu nội dung chưa được kiểm tra độc lập.

## 22. Ví dụ thực hành: duyệt trang sản phẩm cho hai thị trường

Một doanh nghiệp bán cùng một dòng máy pha cà phê tại hai thị trường. Tên model tương tự nhau nhưng gói phụ kiện, điện áp, bảo hành và cách gọi sản phẩm khác nhau.

### Phạm vi

- Locale A: thị trường thứ nhất.
- Locale B: thị trường thứ hai.
- Nội dung: product page, title/meta, hình ảnh, FAQ và structured data.
- Rủi ro: trung bình, riêng thông số điện và bảo hành cần review chuyên môn.

### Phân công

| Hạng mục | Locale A | Locale B |
|---|---|---|
| Translator | Linguist A | Linguist B |
| Linguistic reviewer | Reviewer A | Reviewer B |
| Market reviewer | Market owner A | Market owner B |
| Product facts | Product SME chung | Product SME chung |
| SEO metadata | SEO A | SEO B |
| Image/cultural review | Visual + market A | Visual + market B |
| Warranty/technical claims | Legal/SME theo thị trường | Legal/SME theo thị trường |
| Final approval | Market owner A | Market owner B |

### Các điểm không được giả định giống nhau

- Gói phụ kiện trong hộp.
- Thông số điện.
- Tên gọi và thuật ngữ.
- Giá và tiền tệ.
- Thời hạn/điều kiện bảo hành.
- Phương thức giao hàng.
- Hình ảnh ổ cắm hoặc môi trường sử dụng.
- Truy vấn và title tìm kiếm.

### Tiêu chí hoàn thành

- Nội dung đúng thông số của locale.
- Reviewer bản địa xác nhận cách diễn đạt.
- SEO reviewer xác nhận metadata và intent.
- Asset đúng model và có quyền sử dụng.
- Điều kiện bảo hành được duyệt.
- Structured data phản ánh đúng giá và availability.
- Final approver xác nhận đúng phiên bản.

## 23. Ví dụ thực hành: duyệt hình ảnh chiến dịch theo thị trường

Một chiến dịch quảng bá sản phẩm gia dụng sử dụng ảnh gia đình trong bối cảnh sinh hoạt tại nhà. Thị trường đích cần kiểm tra xem ảnh có phù hợp với đối tượng và cách sử dụng sản phẩm không.

### Quy trình

1. Creative team cung cấp master asset và mục tiêu hình ảnh.
2. Visual reviewer kiểm tra bố cục, chất lượng và quyền.
3. Market reviewer xem bối cảnh, nhân vật, trang phục và cách sử dụng sản phẩm.
4. Product SME xác nhận sản phẩm được thể hiện đúng.
5. Legal/compliance review claim hoặc nội dung bắt buộc nếu có.
6. Designer tạo bản locale nếu cần thay chữ hoặc crop.
7. Reviewer kiểm tra lại asset cuối, không chỉ master.
8. Publisher xác nhận ảnh đúng URL và alt text.

### Quyết định

- Giữ ảnh nếu phù hợp và không cần điều chỉnh.
- Localize chữ và đồ họa nếu thông điệp cần dịch.
- Thay ảnh nếu bối cảnh hoặc sản phẩm không phù hợp.
- Dừng sử dụng nếu quyền chưa được xác minh.

Không yêu cầu thay ảnh chỉ vì reviewer thích một phong cách khác. Quyết định phải gắn với đối tượng, thông điệp, quyền sử dụng và trải nghiệm thực tế.

## 24. Checklist trước khi publish một locale

### Ngôn ngữ và thị trường

- [ ] Đúng locale và biến thể ngôn ngữ.
- [ ] Đã có translator và linguistic reviewer phù hợp.
- [ ] Cách gọi sản phẩm và thuật ngữ theo glossary.
- [ ] Giọng điệu và cách xưng hô nhất quán.
- [ ] Ví dụ và bối cảnh phù hợp thị trường.
- [ ] Không có nội dung dịch sót hoặc lỗi ký tự.

### Sản phẩm và pháp lý

- [ ] Tên model, thông số và tính năng chính xác.
- [ ] Giá, tiền tệ và availability đúng thị trường.
- [ ] Điều kiện giao hàng và bảo hành đã xác minh.
- [ ] Claim và cảnh báo có nguồn.
- [ ] Legal/compliance gate hoàn tất khi cần.

### Hình ảnh

- [ ] Asset đúng sản phẩm/phiên bản.
- [ ] Cultural review hoàn tất.
- [ ] Chữ trên ảnh đã bản địa hóa.
- [ ] Quyền sử dụng và phạm vi lãnh thổ được xác minh.
- [ ] Alt text mô tả đúng ảnh cuối.
- [ ] Ảnh hiển thị tốt trên mobile.

### SEO và kỹ thuật

- [ ] Title/meta phản ánh intent địa phương.
- [ ] Slug và URL đúng quy ước locale.
- [ ] H1, headings và anchor nhất quán.
- [ ] Canonical đúng.
- [ ] Hreflang đúng và có trang tương ứng.
- [ ] Structured data khớp nội dung.
- [ ] Open Graph và ảnh preview đúng locale.
- [ ] Internal links trỏ tới URL đúng thị trường.

### Phê duyệt và phát hành

- [ ] Tất cả reviewer bắt buộc đã hoàn thành.
- [ ] Blocker và major issues đã đóng.
- [ ] Final approver xác nhận phiên bản.
- [ ] Publisher dùng đúng asset và nội dung.
- [ ] Post-publish QA đã được lên lịch.
- [ ] Change log và reviewer records được lưu.

## 25. Những lỗi thường gặp

- **Chỉ giao cho translator:** thiếu kiểm tra thị trường, sản phẩm và SEO.
- **Reviewer không đúng locale:** dùng sai biến thể ngôn ngữ.
- **Một người duyệt mọi chuyên môn:** không có đủ năng lực để xác minh claim, ảnh và kỹ thuật.
- **Không có final approver:** bất đồng không được giải quyết.
- **Brief thiếu bối cảnh:** reviewer phải đoán đối tượng và mục tiêu.
- **Dịch nguyên văn slogan:** thông điệp không tự nhiên ở thị trường đích.
- **Dựa trên định kiến văn hóa:** thay đổi không có bằng chứng và có thể tạo khuôn mẫu.
- **Giữ ảnh nguồn không phù hợp:** người dùng hiểu sai bối cảnh hoặc sản phẩm.
- **Không xác minh license:** asset có nguy cơ vi phạm quyền sử dụng.
- **Dùng metadata dịch máy:** title và description không khớp truy vấn.
- **Không cập nhật alt text:** mô tả không còn đúng với ảnh.
- **Copy giá và bảo hành từ locale khác:** thông tin thương mại sai.
- **SEO sửa claim mà không hỏi SME:** metadata hứa điều nội dung không hỗ trợ.
- **Legal review quá muộn:** phải viết lại nhiều vòng.
- **Publish từ bản cũ:** nội dung đã sửa nhưng CMS dùng asset hoặc metadata trước đó.
- **Không lưu quyết định:** cùng một tranh luận lặp lại ở nhiều trang.
- **Không có reviewer dự phòng:** một người vắng mặt làm chậm toàn bộ thị trường.
- **Đo thời gian thay cho chất lượng:** review nhanh nhưng lỗi lọt qua.
- **Không kiểm tra sau publish:** lỗi URL, hình ảnh hoặc metadata không được phát hiện.

## Ghi nhớ

Phân công reviewer theo thị trường cần dựa trên loại nội dung, chuyên môn và mức độ rủi ro. Translator bảo đảm ý nghĩa và ngôn ngữ; reviewer bản địa kiểm tra cách diễn đạt; market reviewer đánh giá bối cảnh; product SME xác minh dữ kiện; SEO kiểm tra intent và metadata; visual reviewer kiểm tra hình ảnh và quyền; legal/compliance xử lý nội dung nhạy cảm. Dùng localization brief, glossary, style guide và ma trận RACI để xác định người thực hiện, người phê duyệt và các cổng bắt buộc. Review riêng bản dịch, hình ảnh và metadata, ghi feedback có bằng chứng, xử lý bất đồng qua decision log và chỉ publish phiên bản đã được final approver xác nhận. Sau xuất bản, kiểm tra trang thực tế và đo lỗi, thời gian review, hiệu quả tìm kiếm cùng phản hồi thị trường để cải tiến quy trình.
