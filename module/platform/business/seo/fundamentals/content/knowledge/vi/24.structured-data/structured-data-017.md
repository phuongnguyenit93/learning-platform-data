# Theo dõi lỗi, cảnh báo và biến động sau khi thay đổi template

Structured data thường được sinh tự động từ template của website. Một thay đổi nhỏ trong template, component hoặc dữ liệu đầu vào có thể ảnh hưởng hàng trăm hay hàng nghìn URL: script JSON-LD có thể biến mất, một property bắt buộc có thể không còn được xuất, ngày xuất bản có thể sai định dạng, hoặc một node có thể bị tạo lặp. Vì vậy, việc kiểm tra một URL ngay sau khi triển khai là chưa đủ. Cần theo dõi theo template, loại structured data, nhóm URL và thời gian để phát hiện lỗi sớm, xác định phạm vi ảnh hưởng và xác nhận bản sửa thực sự có hiệu quả.

Google Search Console cung cấp các báo cáo rich result theo loại dữ liệu được phát hiện, báo cáo Unparsable structured data, URL Inspection và Performance report. Những công cụ này giúp quan sát cách Google nhìn nhận trang, nhưng dữ liệu có độ trễ và giới hạn lấy mẫu. Báo cáo rich result không phải danh sách đầy đủ mọi URL; số lượng trong báo cáo là số items chứ không phải số trang. Một đợt giảm item có thể liên quan đến lỗi markup, thay đổi số trang được index, quyền truy cập, độ trễ crawl hoặc cách báo cáo lấy mẫu.

Bài học này hướng dẫn thiết lập baseline trước khi phát hành template, xây dựng dashboard và cảnh báo, theo dõi thay đổi theo cohort URL, điều tra lỗi cú pháp và lỗi eligibility, sử dụng Search Console và API đúng giới hạn, xác nhận bản sửa, cũng như phân biệt biến động structured data với biến động hiệu suất tìm kiếm.

Sau bài học này, người học có thể:

- Xác định các chỉ số cần theo dõi cho structured data và rich result.
- Phân biệt item, page, URL, issue và search appearance.
- Hiểu phạm vi, độ trễ và giới hạn lấy mẫu của báo cáo Search Console.
- Thiết lập baseline trước và sau khi thay đổi template.
- Theo dõi lỗi theo loại structured data, template, thư mục và phiên bản phát hành.
- Tạo cảnh báo cho lỗi cú pháp, item invalid, item biến mất và biến động bất thường.
- Phân biệt lỗi markup với lỗi crawl, index, access và thay đổi dữ liệu đầu vào.
- Dùng URL Inspection, Rich Results Test, Schema.org Validator và Search Console API để điều tra.
- Đánh giá ảnh hưởng đến impressions, clicks, CTR và search appearance mà không suy diễn quan hệ nhân quả.
- Xây dựng quy trình canary, rollback, validation và hậu kiểm sau triển khai.

## 1. Vì sao phải giám sát structured data?

Structured data thường được sinh từ hệ thống template, CMS, product feed hoặc dữ liệu của nhiều dịch vụ. Một lỗi trong component dùng chung có thể lan ra toàn bộ nhóm trang. Một lỗi chỉ xuất hiện khi dữ liệu thiếu cũng có thể bị bỏ sót nếu chỉ kiểm tra trang có dữ liệu đầy đủ.

Ví dụ:

- Template Article ngừng xuất author sau khi đổi tên field trong CMS.
- Template Product tạo priceCurrency rỗng khi sản phẩm chưa có giá.
- Một thay đổi JavaScript khiến JSON-LD chỉ xuất hiện sau tương tác mà Google không nhận được trong quá trình render.
- Một component mới tạo hai node Product cùng ID nhưng khác giá trị.
- Template trang tác giả dùng sai @id, làm nhiều Person bị nhập thành một thực thể.
- Một lần migration thay đổi URL canonical nhưng @id vẫn được sinh từ URL cũ.
- Component breadcrumb bị xóa khỏi một số loại trang sau khi refactor layout.

Nếu chỉ kiểm tra bằng mắt hoặc chạy Rich Results Test trên một URL, các lỗi theo điều kiện dữ liệu hoặc theo nhóm template có thể không được phát hiện.

### Bốn mục tiêu giám sát

1. **Phát hiện:** biết khi nào lỗi mới xuất hiện hoặc số lượng item thay đổi bất thường.
2. **Khoanh vùng:** xác định template, loại dữ liệu, thư mục hoặc bản phát hành liên quan.
3. **Chẩn đoán:** phân biệt lỗi markup, dữ liệu, crawl, index, access và báo cáo.
4. **Xác nhận:** kiểm tra bản sửa trên mã nguồn, URL thực tế và dữ liệu Google sau khi crawl lại.

Giám sát không chỉ là đếm lỗi. Nó phải nối được thay đổi kỹ thuật với URL bị ảnh hưởng, mức độ quan trọng và trạng thái khắc phục.

## 2. Phân biệt các đối tượng và chỉ số cần theo dõi

Search Console và các công cụ kiểm tra dùng nhiều đơn vị khác nhau. Không hiểu đúng đơn vị sẽ dẫn đến kết luận sai.

| Thuật ngữ | Ý nghĩa |
|---|---|
| URL/page | Một địa chỉ hoặc trang web cụ thể |
| Item | Một đối tượng structured data được phát hiện, ví dụ một Product hoặc Article |
| Node | Một node trong JSON-LD graph; một trang có thể chứa nhiều node |
| Issue | Một loại vấn đề được báo cáo, ví dụ thiếu thuộc tính bắt buộc |
| Example URL | URL mẫu mà báo cáo hiển thị để minh họa issue |
| Valid item | Item không có lỗi nghiêm trọng theo báo cáo rich result tương ứng |
| Invalid item | Item có lỗi nghiêm trọng khiến không đủ điều kiện theo báo cáo đó |
| Search appearance | Loại hình hiển thị hoặc tính năng tìm kiếm được ghi nhận trong Performance report |
| Indexed page | Trang được Google đưa vào chỉ mục; không đồng nghĩa trang chắc chắn có rich result |

### Một trang có thể có nhiều item

Ví dụ một URL bài viết có:

- Một Article.
- Một BreadcrumbList.
- Một Organization.
- Một Person.
- Một hoặc nhiều ImageObject.

Một URL vì vậy có thể đóng góp nhiều node vào graph. Nếu báo cáo tăng từ 1.000 lên 1.200 items, không thể kết luận website có thêm 200 trang.

### Một item không nhất thiết là một rich result hiển thị

Item hợp lệ theo báo cáo chỉ cho biết dữ liệu đáp ứng các kiểm tra tương ứng. Google không bảo đảm item sẽ xuất hiện dưới dạng rich result trong mọi truy vấn. Việc hiển thị còn phụ thuộc chính sách, nội dung, truy vấn, thiết bị, vị trí và hệ thống tìm kiếm.

### Chọn đúng đơn vị cho từng câu hỏi

| Câu hỏi | Đơn vị nên xem |
|---|---|
| Có bao nhiêu URL bị ảnh hưởng? | URL/page |
| Có bao nhiêu Article được nhận diện? | Item Article |
| Lỗi nào đang làm item invalid? | Issue và item |
| Một template làm lỗi bao nhiêu trang? | URL theo template |
| Rich result có giảm traffic không? | Search appearance, impressions, clicks, CTR |
| Google đã crawl lại bản sửa chưa? | Last crawled, URL Inspection |

## 3. Các nguồn dữ liệu giám sát

Không có một công cụ duy nhất bao quát tất cả vấn đề. Kết hợp dữ liệu từ nhiều lớp sẽ giúp xác định nguyên nhân.

| Nguồn | Dùng để theo dõi | Giới hạn cần nhớ |
|---|---|---|
| Search Console Rich result reports | Item hợp lệ/không hợp lệ và issue theo loại rich result | Chỉ có báo cáo cho loại Google hỗ trợ và phát hiện; dữ liệu là mẫu |
| Unparsable structured data report | Lỗi cú pháp nghiêm trọng khiến Google không phân tích được markup | Chỉ xuất hiện nếu Google phát hiện lỗi không parse được |
| URL Inspection | Trạng thái index, crawl, canonical và dữ liệu phát hiện trên URL | Cần kiểm tra URL cụ thể; live test khác dữ liệu đã index |
| Rich Results Test | Kiểm tra loại rich result Google hỗ trợ và lỗi kỹ thuật | Không xác nhận mọi quy tắc chất lượng hoặc mọi type Schema.org |
| Schema.org Validator | Kiểm tra vocabulary và graph Schema.org rộng hơn | Không chứng nhận Google rich result eligibility |
| Crawl nội bộ | Kiểm tra toàn bộ URL theo template và quy tắc riêng | Phản ánh crawler nội bộ, không thay thế Googlebot |
| Log máy chủ/CDN | Xác minh Googlebot có truy cập và response ra sao | Cần xác minh bot, phân tích log đúng |
| Search Console Performance | Impressions, clicks, CTR, position và search appearance | Có độ trễ, dữ liệu bị giới hạn và không chứng minh quan hệ nhân quả |
| CI/CD và release log | Phiên bản template, thời điểm triển khai, nhóm URL | Cần liên kết release với URL/template |

### Search Console Rich result reports

Search Console có báo cáo riêng cho từng loại rich result mà Google phát hiện trên property. Các báo cáo giúp:

- Xem số item hợp lệ và không hợp lệ.
- Xem các issue nghiêm trọng làm item invalid.
- Mở các URL ví dụ để kiểm tra.
- Theo dõi trạng thái xác nhận bản sửa.
- Quan sát biến động sau khi thay đổi structured data.

Các báo cáo không phải danh sách toàn bộ item hoặc URL. Search Console hiển thị một mẫu để đánh giá chất lượng. Nếu URL quan trọng không có trong bảng ví dụ, dùng URL Inspection để kiểm tra riêng.

### Unparsable structured data report

Báo cáo này liệt kê structured data mà Google không thể phân tích vì lỗi cú pháp nghiêm trọng. Khi JSON-LD bị lỗi parse, Google có thể không xác định được intended type của dữ liệu.

Đây là loại lỗi cần ưu tiên vì một lỗi dấu ngoặc, dấu phẩy hoặc chuỗi JSON không hợp lệ có thể làm mất toàn bộ block structured data của template. Báo cáo này chỉ liệt kê lỗi nghiêm trọng; không có mục warning hoặc valid. Báo cáo chỉ xuất hiện khi Google phát hiện dữ liệu không thể parse; không thấy báo cáo không có nghĩa mọi markup đều đúng.

### URL Inspection

URL Inspection giúp kiểm tra một URL cụ thể:

- URL có được index không?
- Google đã crawl URL lần gần nhất khi nào?
- Google chọn canonical nào?
- Trang có lỗi fetch hoặc access không?
- Google phát hiện structured data nào?
- Live test có nhìn thấy dữ liệu hiện tại không?

Live test kiểm tra trạng thái có thể truy cập hiện tại. Kết quả của URL đã index phản ánh lần crawl trước đó. Hai kết quả có thể khác nhau nếu trang vừa được sửa nhưng Google chưa crawl lại.

## 4. Thiết lập baseline trước khi thay đổi template

Baseline là ảnh chụp trạng thái trước khi phát hành thay đổi. Không có baseline, nhóm vận hành khó biết một biến động là mới xuất hiện hay đã tồn tại từ trước.

### Thông tin cần ghi lại

Trước khi deploy, lưu:

- Phiên bản template hoặc commit/release ID.
- Ngày giờ triển khai và phạm vi URL.
- Số URL dự kiến thuộc template.
- Số URL đã crawl được trong lần kiểm tra gần nhất.
- Số item theo từng loại structured data.
- Số item valid và invalid nếu báo cáo có hỗ trợ.
- Danh sách issue hiện có và số URL/item ví dụ.
- Số lỗi unparsable.
- Các URL mẫu đã kiểm tra bằng Rich Results Test.
- Trạng thái index và canonical của nhóm URL quan trọng.
- Search appearance impressions, clicks, CTR và position trong giai đoạn tham chiếu.

### Chọn giai đoạn tham chiếu

Không nên chỉ lưu một ngày duy nhất vì dữ liệu Search Console có độ trễ và traffic thay đổi theo ngày trong tuần. Có thể chọn một giai đoạn trước triển khai đủ đại diện, sau đó so sánh cùng độ dài và cùng loại ngày nếu có tính mùa vụ.

Ví dụ một lần release vào thứ Ba:

- Lưu baseline trước release.
- Theo dõi ngay sau deploy bằng crawl nội bộ và Rich Results Test.
- Theo dõi Search Console khi Google crawl lại.
- So sánh giai đoạn sau với giai đoạn trước có độ dài tương đương.

Không áp dụng một khoảng ngày cố định cho mọi website. Tốc độ crawl, số URL, mức thay đổi và lượng traffic khác nhau.

### Baseline theo template và loại dữ liệu

Không chỉ ghi số tổng toàn site. Tách tối thiểu:

| Nhóm | Ví dụ |
|---|---|
| Template | Article, Product, Category, Profile |
| Structured data type | Article, Product, BreadcrumbList, ProfilePage |
| URL group | /blog/, /product/, /author/ |
| Release | template-v24, schema-generator-v8 |
| Locale | vi, en, ja |
| Device/market | mobile, desktop, quốc gia nếu cần cho hiệu suất |

Nếu một template Product bị lỗi nhưng site còn hàng chục nghìn Article, số liệu tổng có thể che khuất sự cố.

## 5. Theo dõi sau một lần phát hành template

Sau thay đổi template, cần quan sát theo các giai đoạn. Không đợi đến khi traffic giảm mới kiểm tra.

### Giai đoạn A — Trước deploy

1. Ghi release ID và danh sách template thay đổi.
2. Lưu baseline theo loại structured data.
3. Chọn URL đại diện cho các biến thể dữ liệu.
4. Chạy test trên HTML/JSON-LD của phiên bản hiện tại.
5. Xác định tiêu chí rollback nội bộ.

### Giai đoạn B — Ngay sau deploy

Kiểm tra trực tiếp phiên bản mới:

- JSON-LD có xuất hiện trong HTML không?
- Có parse được thành JSON hợp lệ không?
- @context, @type và @id có đúng không?
- Property bắt buộc có được xuất khi dữ liệu tồn tại không?
- Giá trị rỗng/null có bị xuất sai không?
- Các node reference có trỏ đúng ID không?
- Canonical, robots và URL có giữ đúng không?
- Trang không có dữ liệu tùy chọn có bị lỗi không?

Ở giai đoạn này, dùng crawl nội bộ, test tự động và Rich Results Test. Không cần chờ Search Console cập nhật để phát hiện lỗi rõ ràng trong HTML mới.

### Giai đoạn C — Sau khi Google crawl lại

Theo dõi:

- Last crawled của các URL mẫu.
- Rich result report theo loại dữ liệu.
- Số item valid/invalid.
- Issue mới và issue đã biến mất.
- Unparsable structured data.
- URL Inspection của trang đại diện.
- Trạng thái index và canonical.

Google có thể cần thời gian để crawl lại và cập nhật báo cáo. Một URL vừa deploy nhưng chưa được crawl lại có thể vẫn hiển thị dữ liệu cũ trong báo cáo.

### Giai đoạn D — Sau khi dữ liệu ổn định

Khi nhóm URL đã được crawl lại đủ đại diện:

- So sánh baseline và trạng thái sau release.
- Xác nhận không còn lỗi mới.
- Theo dõi search appearance và hiệu suất.
- Ghi nhận release được chấp nhận hoặc cần rollback.
- Cập nhật tài liệu và quy tắc kiểm thử cho template.

## 6. Dashboard theo dõi structured data

Dashboard nên trả lời nhanh: dữ liệu có đang được nhận diện không, issue nào tăng, template nào bị ảnh hưởng và thay đổi có liên quan đến release nào.

### Các nhóm chỉ số

| Nhóm | Chỉ số |
|---|---|
| Coverage | URL dự kiến, URL crawl được, URL có structured data, URL đã index |
| Detection | Item theo type, item theo template, URL mẫu được phát hiện |
| Validity | Valid items, invalid items, tỷ lệ invalid |
| Syntax | Unparsable items/URLs, lỗi JSON parse trong CI |
| Issues | Số item/URL theo issue, issue mới, issue tái phát |
| Crawl/index | Last crawled, indexed URLs, access errors, canonical changes |
| Search performance | Search appearance impressions, clicks, CTR, position |
| Release | Version, deployment time, affected templates, rollback state |
| Remediation | Issue owner, opened date, validation state, time to resolve |

### Công thức theo dõi nội bộ

Tỷ lệ invalid trên số item đã được báo cáo:

~~~text
Invalid rate = Invalid items / (Valid items + Invalid items) * 100%
~~~

Tỷ lệ URL có structured data trong tập URL đã crawl nội bộ:

~~~text
Markup coverage = URLs with expected markup / URLs crawled in template * 100%
~~~

Đây là chỉ số vận hành nội bộ. Không gọi markup coverage là tỷ lệ index hoặc tỷ lệ rich result của Google. Mẫu số phải được ghi rõ và giữ nhất quán giữa các lần so sánh.

### Dashboard nên có bộ lọc

- Structured data type.
- Template.
- Release/version.
- Thư mục URL.
- Ngôn ngữ.
- Trạng thái valid/invalid.
- Issue.
- Trạng thái index.
- Mức độ ưu tiên của URL.

Cho phép mở từ chỉ số tổng đến issue, URL ví dụ, release và người phụ trách. Một biểu đồ tổng mà không thể truy vết đến URL sẽ ít hữu ích khi xử lý sự cố.

## 7. Thiết kế cảnh báo

Cảnh báo cần đủ cụ thể để người nhận biết việc gì đã xảy ra, phạm vi nào bị ảnh hưởng và cần kiểm tra ở đâu. Tránh cảnh báo chỉ nói “SEO giảm” mà không có URL, issue hoặc template.

### Nhóm cảnh báo quan trọng

| Cảnh báo | Điều kiện ví dụ | Hành động đầu tiên |
|---|---|---|
| JSON-LD parse failure | CI hoặc crawler phát hiện JSON không hợp lệ | Dừng rollout hoặc rollback; xem lỗi cú pháp |
| Unparsable tăng | Search Console phát hiện lỗi parse mới | Kiểm tra Unparsable report và URL mẫu |
| Invalid item tăng | Item invalid tăng sau release | Mở issue theo type và template |
| Valid item giảm | Valid item giảm mạnh hoặc mất khỏi template | Kiểm tra crawl, index, markup và sampling |
| Expected markup missing | Template không xuất type dự kiến | Kiểm tra component/generator và điều kiện dữ liệu |
| Required property missing | Property bắt buộc vắng trên nhóm URL | Kiểm tra mapping dữ liệu và null handling |
| ID/reference conflict | Trùng @id hoặc reference không có node đích | Kiểm tra registry và graph generator |
| Index/access regression | URL quan trọng chuyển noindex, blocked hoặc không index | Kiểm tra robots, HTTP, canonical và access |
| Search appearance drop | Impressions/clicks giảm bất thường | Kiểm tra search appearance, demand, ranking và eligibility |
| Validation failed | Google báo bản sửa chưa đạt | Xem issue còn tồn tại trên các URL ví dụ |

### Ngưỡng cảnh báo phải dựa trên baseline

Không có một tỷ lệ giảm cố định phù hợp với mọi website. Chọn ngưỡng dựa trên:

- Quy mô URL của template.
- Mức độ quan trọng của rich result.
- Biến động bình thường của báo cáo.
- Tốc độ Google crawl lại.
- Mức độ nghiêm trọng của issue.
- Số URL hoặc item bị ảnh hưởng.

Ví dụ, một lỗi parse mới trên toàn bộ Product template có thể cần cảnh báo ngay cả khi chỉ có một URL được báo cáo. Một thay đổi nhỏ trong số lượng item trên một template ít traffic có thể cần kiểm tra theo lịch thay vì báo động khẩn cấp.

### Phân cấp mức độ

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Critical | JSON-LD toàn template không parse được; required property biến mất trên trang quan trọng; template trả noindex ngoài dự kiến | Dừng rollout hoặc rollback, báo owner ngay |
| High | Invalid item tăng trên nhóm URL lớn; node Product/Article không còn được nhận diện | Điều tra trong cùng ngày làm việc, khoanh vùng release |
| Medium | Một số URL thiếu property tùy chọn hoặc cảnh báo không ảnh hưởng eligibility | Tạo ticket và xử lý theo mức ảnh hưởng |
| Informational | Item count dao động nhỏ, chưa có issue xác nhận | Theo dõi và đối chiếu crawl/index |

Đây là phân cấp vận hành mẫu. Mỗi tổ chức cần điều chỉnh theo tác động kinh doanh và SLA nội bộ.

## 8. Theo dõi biến động số lượng item

Số lượng item tăng hoặc giảm là tín hiệu cần điều tra, không phải kết luận nguyên nhân.

### Khi số valid item giảm

Kiểm tra theo thứ tự:

1. Số URL được index của nhóm đó có giảm không?
2. Google đã crawl lại các URL sau release chưa?
3. Có issue critical mới không?
4. Có lỗi unparsable không?
5. Template còn xuất structured data không?
6. Quyền truy cập, robots.txt hoặc noindex có thay đổi không?
7. Báo cáo có thay đổi phạm vi mẫu hoặc cách phân loại không?

Google nêu một số nguyên nhân phổ biến khiến số item trong báo cáo giảm: số trang index giảm, lỗi markup nghiêm trọng khiến item không hợp lệ hoặc giới hạn lấy mẫu của báo cáo.

### Khi số invalid item tăng

Đừng chỉ xem tỷ lệ invalid. Hãy xem:

- Issue mới là gì?
- Required property hay recommended property?
- Một URL hay nhiều URL?
- Có cùng template hoặc release không?
- Dữ liệu thiếu ở một nhóm sản phẩm hay toàn bộ?
- Error có lặp lại theo cùng pattern không?

Một issue lặp trên nhiều URL thường gợi ý lỗi template hoặc mapping dữ liệu dùng chung.

### Khi số item tăng

Item tăng không luôn là tín hiệu tốt. Có thể do:

- Template mới bắt đầu xuất structured data.
- Một trang tạo duplicate node.
- Một component lặp lại JSON-LD.
- Sản phẩm có nhiều Offer hoặc nhiều node hơn.
- Google crawl thêm trang mới.
- Số URL index tăng.

Kiểm tra xem item mới có phản ánh đối tượng thật và có ID nhất quán không.

### Khi báo cáo không có dữ liệu

Không có rich result report cho một type không có nghĩa JSON-LD chắc chắn lỗi. Có thể:

- Google không hỗ trợ type đó cho rich result.
- Google chưa phát hiện type trên property.
- URL chưa được index.
- Trang chưa được crawl lại.
- Dữ liệu không parse được.
- Trang bị chặn hoặc yêu cầu đăng nhập.

Dùng Schema.org Validator để kiểm tra vocabulary, Rich Results Test cho loại Google hỗ trợ và URL Inspection để kiểm tra URL cụ thể.

## 9. Điều tra lỗi theo loại

### Lỗi cú pháp JSON

Dấu hiệu:

- Unparsable structured data report xuất hiện.
- Rich Results Test không đọc được block.
- CI báo JSON parse failure.
- Một số node biến mất cùng lúc sau release.

Kiểm tra:

- Dấu ngoặc nhọn và ngoặc vuông.
- Dấu phẩy thừa hoặc thiếu.
- Chuỗi không escape đúng.
- Giá trị undefined hoặc NaN.
- JSON bị ghép từ nhiều fragment sai cách.
- Nội dung HTML hoặc ký tự không hợp lệ lọt vào JSON.

### Lỗi required property

Dấu hiệu:

- Item invalid.
- Issue cụ thể nêu thiếu property bắt buộc.
- Một nhóm URL cùng template gặp lỗi.

Kiểm tra:

- CMS có field đó không?
- Field có bị đổi tên trong migration không?
- API có trả null hoặc empty string không?
- Generator có điều kiện bỏ property sai không?
- Một số loại item có dữ liệu khác với nhóm còn lại không?

### Lỗi dữ liệu không khớp nội dung

Dấu hiệu:

- Rich Results Test có thể không báo lỗi cú pháp.
- Dữ liệu JSON-LD khác với giá, tác giả, ngày hoặc nội dung hiển thị.
- Google không hiển thị rich result dù item kỹ thuật có vẻ hợp lệ.
- Có manual action liên quan structured data.

Kiểm tra nội dung thực tế và chính sách. Không chỉ dựa vào validator để xác nhận chất lượng ngữ nghĩa.

### Lỗi @id và graph

Dấu hiệu:

- Một thực thể có nhiều ID khác nhau ngoài dự kiến.
- Nhiều node dùng chung ID nhưng tên hoặc type mâu thuẫn.
- author, publisher, brand hoặc seller trỏ sai node.
- Node reference không có node mô tả.

Kiểm tra registry ID, URL canonical, fragment và logic sinh graph trong template.

### Lỗi do render hoặc access

Dấu hiệu:

- JSON-LD có trong HTML local nhưng không xuất hiện trong bản Google xử lý.
- URL Inspection báo blocked, fetch error hoặc noindex.
- Script sinh structured data bị lỗi.
- Trang cần tương tác hoặc cookie mới hiển thị dữ liệu.

Kiểm tra raw HTML, rendered HTML, JavaScript console, tài nguyên bị chặn, robots, HTTP status và quyền truy cập.

## 10. Theo dõi theo template và cohort URL

Một cohort là tập URL có cùng đặc điểm để có thể so sánh. Khi triển khai thay đổi, cohort giúp tách ảnh hưởng của template mới khỏi các nhóm trang không thay đổi.

### Ví dụ phân nhóm

| Cohort | Đặc điểm |
|---|---|
| Product-v12 | URL sản phẩm dùng template cũ |
| Product-v13 | URL sản phẩm dùng template mới |
| Article-v8 | URL bài viết không thay đổi |
| Article-v9 | URL bài viết đã chuyển sang component mới |
| Author-v4 | Trang hồ sơ tác giả |

### So sánh nhóm thay đổi và nhóm đối chứng

Nếu chỉ template Product thay đổi:

- Theo dõi nhóm Product đã cập nhật.
- Theo dõi nhóm Article không đổi như đối chứng vận hành.
- So sánh item, issue, index và search appearance theo cùng giai đoạn.

Nhóm đối chứng giúp nhận diện biến động chung của Google hoặc thị trường. Tuy nhiên, hai nhóm có thể khác nhau về nhu cầu tìm kiếm, số lượng URL và tốc độ crawl; cần diễn giải cẩn thận.

### Lưu release metadata

Mỗi lần thay đổi template nên ghi:

- Release ID.
- Commit hoặc version generator.
- Template bị ảnh hưởng.
- Loại structured data được sửa.
- Ngày giờ deploy.
- URL cohort.
- Test đã chạy.
- Người phụ trách.
- Kết quả hậu kiểm.

Khi thấy invalid item tăng, có thể đối chiếu với thời điểm phát hành và xác định phiên bản nào bắt đầu tạo lỗi.

## 11. Theo dõi hiệu suất rich result

Structured data và hiệu suất tìm kiếm có liên quan nhưng không thể suy ra nguyên nhân chỉ từ một biểu đồ.

### Search Console Performance report

Performance report có thể cho biết:

- Impressions.
- Clicks.
- CTR.
- Average position.
- Search appearance khi Google ghi nhận loại hiển thị tương ứng.

Có thể lọc theo search appearance để quan sát một loại rich result cụ thể. Cần nhớ dữ liệu search appearance không có sẵn như một cột tùy ý kết hợp với mọi dimension trong cùng một truy vấn API; với API, thường cần truy vấn searchAppearance trước để lấy các loại hiện có, rồi lọc từng loại ở truy vấn tiếp theo.

### Diễn giải biến động

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Impressions giảm, position ổn định | Nhu cầu tìm kiếm, mùa vụ, phạm vi truy vấn hoặc hiển thị |
| Impressions ổn định, CTR giảm | Snippet, cạnh tranh SERP, thiết bị hoặc thay đổi search appearance |
| Search appearance giảm cùng valid items | Eligibility, crawl, markup hoặc thay đổi loại hiển thị |
| Clicks giảm nhưng impressions không đổi | CTR, vị trí, truy vấn và trải nghiệm SERP |
| Position giảm | Thay đổi thứ hạng, nội dung, cạnh tranh hoặc thuật toán; không quy ngay cho structured data |
| Item count giảm nhưng traffic ổn định | Sampling, crawl delay, rich result không hiển thị hoặc thay đổi báo cáo |

### Không đồng nhất rich result với thứ hạng

Một rich result có thể ảnh hưởng cách kết quả hiển thị và CTR, nhưng việc structured data hợp lệ không bảo đảm rich result sẽ xuất hiện. Một biến động ranking cũng không tự động là hậu quả của lỗi structured data.

Nếu có manual action liên quan structured data, trang có thể mất eligibility cho rich result nhưng vẫn có thể xuất hiện trong kết quả tìm kiếm thông thường. Cần kiểm tra Manual Actions report riêng.

## 12. Dùng Search Console API cho giám sát tự động

Search Console API giúp lấy dữ liệu hiệu suất và kiểm tra trạng thái URL để xây dựng dashboard hoặc workflow nội bộ.

### Search Analytics API

Search Analytics query có thể nhóm dữ liệu theo:

- date.
- page.
- query.
- country.
- device.
- searchAppearance.

Để phân tích search appearance, dùng quy trình hai bước:

1. Query với searchAppearance là dimension duy nhất để lấy danh sách loại appearance có dữ liệu.
2. Query lại, lọc theo từng loại appearance và thêm dimension cần phân tích như page, date hoặc device.

Ví dụ payload khái niệm:

~~~json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "dimensions": ["searchAppearance"]
}
~~~

Sau khi biết loại appearance, có thể lọc theo giá trị cụ thể:

~~~json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "dimensions": ["page", "date"],
  "dimensionFilterGroups": [
    {
      "groupType": "and",
      "filters": [
        {
          "dimension": "searchAppearance",
          "operator": "equals",
          "expression": "RICH_RESULT_TYPE_FROM_QUERY"
        }
      ]
    }
  ]
}
~~~

RICH_RESULT_TYPE_FROM_QUERY là placeholder minh họa, phải thay bằng giá trị thực API trả về cho property. Không tự đoán tên search appearance.

### Giới hạn dữ liệu Search Analytics

API có giới hạn nội bộ và không bảo đảm trả toàn bộ mọi dòng dữ liệu. Khi nhóm hoặc lọc theo page/query, một số dữ liệu có thể bị lược bỏ để đáp ứng giới hạn xử lý. Dữ liệu có thể có độ trễ; tài liệu Google khuyến nghị kiểm tra ngày mới nhất có dữ liệu và tổ chức truy vấn phù hợp.

Không xem API response là bản ghi đầy đủ tuyệt đối của mọi impression hoặc URL. Khi xây dashboard, lưu ngày truy vấn, loại dimension, filter, rowLimit và thời điểm cập nhật.

### URL Inspection API

URL Inspection API có thể giúp kiểm tra trạng thái URL đã được Google index, canonical và thông tin crawl. Có quota theo property và project. Không nên gọi lặp liên tục cho mọi URL sau mỗi lần deploy.

Chiến lược phù hợp:

- Kiểm tra URL quan trọng trước/sau deploy.
- Lấy mẫu đại diện theo template và các biến thể dữ liệu.
- Ưu tiên URL đang có issue hoặc traffic cao.
- Dùng crawl nội bộ để kiểm tra toàn bộ cohort.
- Kiểm tra quota hiện hành trước khi thiết kế lịch chạy tự động.

### Không nhầm API với Rich result report export

Search Analytics API cung cấp dữ liệu hiệu suất tìm kiếm. URL Inspection API cung cấp thông tin kiểm tra URL. Chúng không biến mọi rich result report thành một API đầy đủ liệt kê tất cả item và issue. Với những báo cáo không có endpoint phù hợp, sử dụng Search Console UI và quy trình kiểm tra URL mẫu.

## 13. Xác nhận bản sửa và quy trình validation

Khi đã sửa issue trong template hoặc dữ liệu, cần xác minh từ lớp code đến dữ liệu Google.

### Quy trình

1. **Sửa nguyên nhân:** cập nhật template, mapping dữ liệu hoặc generator.
2. **Kiểm tra unit/integration:** xác nhận JSON sinh ra hợp lệ và có node/property mong đợi.
3. **Kiểm tra URL đại diện:** chạy Rich Results Test và Schema.org Validator phù hợp.
4. **Deploy:** ghi release ID và phạm vi URL.
5. **Kiểm tra live URL:** dùng URL Inspection live test để xem bản hiện tại.
6. **Đợi crawl lại:** theo dõi Last crawled và dữ liệu report.
7. **Request validation:** trong Rich result report, yêu cầu Google xác nhận bản sửa khi phù hợp.
8. **Theo dõi trạng thái:** xem validation có tiến triển, thành công hay còn issue.
9. **Đóng issue:** chỉ đóng khi có bằng chứng từ test và báo cáo sau crawl.

### Validation không đồng nghĩa Google đã index lại toàn bộ

Yêu cầu validation là đề nghị Google kiểm tra các ví dụ liên quan đến issue đã sửa. Nó không bảo đảm mọi URL được crawl ngay, mọi item trở nên valid hoặc rich result xuất hiện. Theo dõi tiến trình và kiểm tra mẫu URL quan trọng.

### Khi validation thất bại

- Đọc issue cụ thể và các URL ví dụ.
- Kiểm tra URL nào còn lỗi.
- Xem Last crawled để biết Google đã thấy bản sửa chưa.
- Kiểm tra xem template đã được sửa trên mọi biến thể chưa.
- Kiểm tra dữ liệu đầu vào có URL nào thiếu property không.
- Chỉ yêu cầu validation lại khi nguyên nhân đã được xử lý.

## 14. Phân biệt lỗi mới với độ trễ crawl và thay đổi lấy mẫu

Một lỗi thường gặp trong vận hành là thấy báo cáo Search Console thay đổi rồi quy ngay cho release mới.

### Độ trễ crawl

Google không nhất thiết crawl lại mọi URL ngay sau khi deploy. Search Console có thể vẫn phản ánh lần crawl trước. Vì vậy:

- Test nội bộ có thể đã PASS.
- Live URL test có thể thấy markup mới.
- Báo cáo index hoặc rich result vẫn có thể hiển thị trạng thái cũ.

Đây không nhất thiết là mâu thuẫn; các công cụ đang phản ánh thời điểm và loại kiểm tra khác nhau.

### Giới hạn lấy mẫu

Rich result report hiển thị mẫu URL/item, không phải toàn bộ. Bảng ví dụ trong issue có giới hạn tối đa 1.000 hàng và có thể bỏ qua một số trường hợp, chẳng hạn issue xuất hiện sau lần crawl gần nhất hoặc ảnh hưởng đến quá nhiều item. Một URL không có trong bảng không chứng minh URL đó không gặp issue; dùng URL Inspection để kiểm tra URL cụ thể.

### Thay đổi số trang được index

Nếu số URL index của template giảm, số item có thể giảm theo dù JSON-LD của các URL còn lại không đổi. Kiểm tra Page indexing report và URL Inspection trước khi sửa template một cách không cần thiết.

### Thay đổi phân loại báo cáo

Search Console có thể cập nhật cách nhóm hoặc đặt nhãn trạng thái trong các báo cáo. Một số report đã thay đổi cách trình bày status; không so sánh trực tiếp các nhãn cũ/mới nếu định nghĩa đã khác. Đối chiếu tài liệu trợ giúp hiện hành và theo dõi theo issue cụ thể.

### Thay đổi tính năng tìm kiếm

Google có thể thay đổi loại rich result được hỗ trợ hoặc cách hiển thị. Một tính năng biến mất khỏi Search không nhất thiết do template lỗi. Kiểm tra Search Gallery, tài liệu type tương ứng và thông báo Search Console.

## 15. Điều tra theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Valid items giảm ngay sau release | Markup bị bỏ, lỗi required property hoặc JSON parse | So sánh HTML trước/sau, Rich Results Test và report issue |
| Valid items giảm nhưng invalid không tăng | Item không còn được xuất, URL mất index, crawl delay hoặc sampling | URL Inspection, Page indexing và markup coverage nội bộ |
| Invalid items tăng ở một template | Lỗi template hoặc mapping dữ liệu | Nhóm URL theo template và release |
| Unparsable report xuất hiện | JSON-LD syntax bị hỏng | Lấy URL ví dụ, kiểm tra raw JSON và generator |
| Một type biến mất khỏi report | Type không còn được sinh, URL chưa index hoặc Google chưa crawl lại | Kiểm tra live URL và URL đã index |
| Search appearance impressions giảm | Eligibility, nhu cầu tìm kiếm, SERP hoặc ranking | Tách search appearance, query, page, device và date |
| Rich Results Test PASS nhưng không có rich result | Không đủ điều kiện nội dung/chính sách, Google không chọn hiển thị | Kiểm tra guideline, nội dung hiển thị và manual action |
| Một số URL lỗi, URL khác cùng template bình thường | Dữ liệu đầu vào hoặc điều kiện render khác nhau | So sánh HTML và dữ liệu của URL lỗi/đúng |
| Author/Product node bị trùng | ID generator hoặc component tạo graph lặp | Kiểm tra @id và các script JSON-LD trên trang |
| Google thấy canonical khác | Canonical, redirect hoặc URL generator lệch | URL Inspection, response headers và canonical HTML |

### Dùng ma trận so sánh URL

Chọn ít nhất:

- Một URL bị lỗi.
- Một URL cùng template đang hoạt động.
- Một URL được cập nhật trong cùng release.
- Một URL không thuộc template thay đổi.

So sánh raw HTML, rendered HTML, JSON-LD, canonical, robots, HTTP status, ngày crawl và dữ liệu CMS. So sánh này thường giúp phân biệt lỗi template chung với dữ liệu riêng của một bản ghi.

## 16. Ví dụ thực hành: theo dõi thay đổi Product template

Một website thương mại điện tử thay đổi Product template để chuyển JSON-LD sang component dùng chung. Trước release, mỗi trang sản phẩm có Product và Offer. Sau release, dashboard ghi nhận:

| Chỉ số | Baseline | Sau release |
|---|---:|---:|
| URL sản phẩm dự kiến | 8.000 | 8.000 |
| URL được crawler nội bộ kiểm tra | 7.800 | 7.800 |
| URL có Product markup | 7.750 | 6.200 |
| Product items hợp lệ trong Search Console | 6.900 | 6.100 |
| Product items không hợp lệ | 120 | 410 |
| Issue thiếu price | 35 | 260 |
| Issue thiếu availability | 85 | 150 |

Các con số là dữ liệu giả định để thực hành, không phải benchmark của Google.

### Bước 1: Nhận diện dấu hiệu

- Markup coverage nội bộ giảm từ 7.750 xuống 6.200.
- Invalid items tăng.
- Issue thiếu price tăng rõ rệt.
- Cùng lúc template vừa được thay đổi.

Đây là bằng chứng mạnh để ưu tiên điều tra Product template, nhưng vẫn cần kiểm tra URL cụ thể và thời điểm Google crawl.

### Bước 2: So sánh URL

Lấy một sản phẩm có markup đầy đủ trước release nhưng mất price sau release và một sản phẩm cùng template vẫn có price. Kiểm tra:

- Field price trong CMS.
- API response.
- Component Product JSON-LD.
- Điều kiện render Offer.
- Giá khuyến mãi và giá thường.
- Trạng thái sản phẩm.

### Bước 3: Xác định nguyên nhân

Giả sử component mới đọc product.currentPrice nhưng API vẫn trả product.price. Khi giá không có trong field mới, component bỏ property price. Các URL có dữ liệu đặc biệt vẫn có thể hoạt động, khiến lỗi không xuất hiện trên mọi sản phẩm.

### Bước 4: Sửa và xác minh

- Sửa mapping về nguồn giá chuẩn.
- Thêm test cho sản phẩm có giá thường, giá khuyến mãi và trường hợp thiếu giá hợp lệ.
- Kiểm tra JSON-LD trên nhiều URL đại diện.
- Deploy bản sửa.
- Dùng live URL test xác nhận dữ liệu hiện tại.
- Theo dõi Rich result report và request validation.

### Bước 5: Đóng issue

Chỉ đóng khi:

- Markup coverage nội bộ trở lại mức dự kiến.
- Các URL đại diện xuất Product/Offer đúng.
- Không có issue mới sau khi Google crawl lại.
- Validation report có kết quả phù hợp.
- Search appearance được theo dõi trong giai đoạn tiếp theo.

Không kết luận thành công chỉ vì một URL đã PASS trong Rich Results Test.

## 17. Quy trình rollback và ngăn tái phát

Nếu lỗi nghiêm trọng xuất hiện sau release, cần có tiêu chí rollback được xác định trước.

### Khi nào nên cân nhắc rollback?

- JSON-LD không parse được trên diện rộng.
- Required property biến mất khỏi phần lớn URL quan trọng.
- Template sinh dữ liệu sai lệch về giá, availability, author hoặc nội dung.
- Canonical/robots thay đổi ngoài dự kiến.
- Component làm hỏng structured data trên nhiều loại trang.
- Bản sửa nhanh chưa đủ an toàn và bản template cũ vẫn hoạt động ổn định.

Rollback cần dựa trên phạm vi và mức độ ảnh hưởng. Nếu lỗi chỉ xuất hiện ở một loại dữ liệu đầu vào, có thể hotfix mapping thay vì rollback toàn bộ website.

### Sau rollback

1. Xác minh template cũ được phục hồi.
2. Crawl lại URL đại diện.
3. Kiểm tra JSON-LD và các property bắt buộc.
4. Kiểm tra canonical, robots và HTTP response.
5. Ghi nhận release bị rollback và nguyên nhân.
6. Thêm test hồi quy để ngăn lỗi quay lại.

### Phòng ngừa

- Duy trì schema contract cho từng template.
- Kiểm tra JSON-LD sinh ra trong CI.
- Test các trường hợp dữ liệu đầy đủ, thiếu và ngoại lệ.
- Kiểm tra graph @id và reference.
- Dùng canary rollout cho thay đổi ảnh hưởng nhiều URL.
- Gắn release ID vào dashboard.
- Có owner cho từng loại structured data.
- Lưu lịch sử issue và kết quả validation.

## 18. Thiết kế test tự động cho template

Search Console là nguồn quan sát sau crawl; CI và crawler nội bộ có thể phát hiện lỗi trước khi deploy.

### Kiểm tra cú pháp

Mỗi block application/ld+json phải parse được như JSON:

~~~javascript
const blocks = [...document.querySelectorAll(
  'script[type="application/ld+json"]'
)];

for (const [index, block] of blocks.entries()) {
  try {
    JSON.parse(block.textContent);
  } catch (error) {
    throw new Error(
      'JSON-LD block ' + index + ' is invalid: ' + error.message
    );
  }
}
~~~

Đoạn mã là ví dụ kiểm tra trong trình duyệt hoặc test runner có DOM. Trong môi trường Node hoặc CI, dùng HTML parser để trích script block và JSON.parse từng block.

### Kiểm tra cấu trúc mong đợi

Test theo template:

- Có type chính đúng.
- Có @id ổn định.
- Có property bắt buộc khi dữ liệu nguồn hợp lệ.
- Không xuất chuỗi rỗng hoặc null sai cách.
- Có reference đến Organization/Person/Product chuẩn.
- Không có duplicate ID ngoài dự kiến.
- Giá, ngày, availability và URL khớp dữ liệu nguồn.

### Kiểm tra biến thể dữ liệu

Với Product:

- Còn hàng.
- Hết hàng.
- Có giá khuyến mãi.
- Không có giá.
- Có nhiều Offer.
- Có nhiều biến thể.

Với Article:

- Một tác giả.
- Nhiều tác giả.
- Thiếu ảnh.
- Nội dung cập nhật.
- Ngày xuất bản và ngày sửa.

Với ProfilePage:

- Person có đủ thông tin.
- Person có liên kết Organization.
- Trang hồ sơ không có dữ liệu giả hoặc placeholder.

### Kiểm tra graph

Nếu template dùng @graph:

- Tập hợp toàn bộ @id trong graph.
- Kiểm tra ID bị trùng ngoài dự kiến.
- Kiểm tra reference đến node đã biết.
- Kiểm tra các node cùng ID không có thuộc tính xung đột.
- Kiểm tra quan hệ mainEntity/mainEntityOfPage, author/publisher, brand/offers/seller.

Test tự động giúp phát hiện regression sớm nhưng không thay thế kiểm tra nội dung và chính sách của Google.

## 19. Checklist giám sát sau thay đổi template

### Trước triển khai

- [ ] Ghi release ID, template và loại structured data bị ảnh hưởng.
- [ ] Lưu baseline theo template và type.
- [ ] Xác định URL đại diện và biến thể dữ liệu.
- [ ] Chạy test JSON syntax và schema contract.
- [ ] Kiểm tra @id, node reference và canonical.
- [ ] Xác định tiêu chí rollback.

### Ngay sau triển khai

- [ ] Crawl nhóm URL canary.
- [ ] Kiểm tra raw HTML và rendered HTML.
- [ ] Chạy Rich Results Test trên URL đại diện.
- [ ] Chạy Schema.org Validator khi cần kiểm tra vocabulary rộng hơn.
- [ ] Kiểm tra canonical, robots, HTTP status và access.
- [ ] Xác nhận không có JSON-LD block bị mất hoặc duplicate.

### Sau khi Google crawl lại

- [ ] Theo dõi Rich result reports theo type.
- [ ] Kiểm tra Unparsable structured data report.
- [ ] So sánh valid/invalid items và issue mới.
- [ ] Kiểm tra Last crawled và URL Inspection.
- [ ] Kiểm tra Page indexing nếu item count giảm.
- [ ] Request validation sau khi sửa issue.
- [ ] Theo dõi search appearance impressions/clicks/CTR.
- [ ] Ghi kết quả và đóng release.

## 20. Bài tập tự kiểm tra

Một website có 5.000 URL Article và vừa cập nhật template. Sau một tuần, Search Console ghi nhận:

- Valid Article items giảm 18%.
- Invalid Article items tăng 2%.
- Unparsable structured data không xuất hiện.
- Số URL Article được index giảm 12%.
- Một số URL ví dụ trong Rich result report có Last crawled trước ngày deploy.
- Search appearance impressions giảm 9%.

Hãy tự trả lời:

1. Vì sao không thể kết luận template mới làm hỏng 18% Article markup chỉ từ số valid items?
2. Cần kiểm tra những dữ liệu nào để tách tác động index khỏi tác động markup?
3. Nên chọn URL nào để chạy URL Inspection và Rich Results Test?
4. Vì sao không có Unparsable report không chứng minh mọi Article markup đều hợp lệ?
5. Làm thế nào để xác định search appearance impressions giảm do eligibility hay do biến động tìm kiếm?
6. Khi nào nên yêu cầu validation và khi nào cần rollback?

### Gợi ý tự đối chiếu

- Valid item giảm có thể liên quan số URL index giảm, lỗi markup hoặc sampling; chưa đủ để kết luận template gây lỗi.
- Kiểm tra Page indexing, URL Inspection, Last crawled và markup nội bộ trên cohort Article.
- Chọn URL quan trọng, URL bị ảnh hưởng, URL cùng template không bị ảnh hưởng và URL thuộc nhóm đối chứng.
- Unparsable report chỉ xuất hiện khi Google phát hiện lỗi parse nghiêm trọng; lỗi ngữ nghĩa hoặc thiếu property vẫn có thể tồn tại.
- Tách search appearance theo loại, xem impressions/clicks/CTR, query, page, device và position; so sánh cùng giai đoạn và xem thay đổi SERP.
- Request validation khi đã sửa nguyên nhân; rollback nếu lỗi nghiêm trọng, lan rộng và không thể khắc phục an toàn bằng hotfix.

## 21. Ghi nhớ

- Theo dõi structured data theo item, URL, type, issue, template và release.
- Search Console rich result reports chỉ hiển thị mẫu; item count không phải page count.
- Unparsable report chỉ xuất hiện khi Google phát hiện lỗi cú pháp không parse được.
- Số item giảm có thể do lỗi markup, số trang index giảm, crawl delay hoặc sampling.
- Baseline trước deploy giúp nhận diện biến động sau thay đổi template.
- Kết hợp Search Console, URL Inspection, Rich Results Test, Schema.org Validator, crawl nội bộ và log.
- Cảnh báo cần chỉ rõ issue, template, URL và release; ngưỡng phải dựa trên baseline.
- Search appearance là chỉ số hiệu suất; không đồng nhất nó với ranking hoặc eligibility.
- Search Analytics API có giới hạn và có thể không trả toàn bộ dữ liệu; searchAppearance cần truy vấn theo quy trình phù hợp.
- Validation không bảo đảm mọi URL được crawl ngay hoặc rich result sẽ xuất hiện.
- Kiểm thử CI, canary, rollback và hậu kiểm giúp ngăn lỗi template lan rộng.

## Tài liệu tham khảo

Các hướng dẫn Search Console và Search Central có thể thay đổi theo giao diện, loại rich result và API. Kiểm tra tài liệu hiện hành trước khi xây dashboard hoặc quy trình tự động:

1. [Google Search Console Help: Rich result report overview](https://support.google.com/webmasters/answer/7552505) — phạm vi báo cáo, số item, issue, mẫu URL và theo dõi bản sửa.
2. [Google Search Console Help: Debug missing structured data or drops in structured data items](https://support.google.com/webmasters/answer/13299423) — nguyên nhân thiếu hoặc giảm item, index, crawl delay, access và sampling.
3. [Google Search Console Help: Unparsable structured data report](https://support.google.com/webmasters/answer/9166415) — lỗi cú pháp nghiêm trọng và cách điều tra.
4. [Google Search Console Help: Fix structured data issues in Search Console](https://support.google.com/webmasters/answer/13300208) — quy trình sửa và request validation.
5. [Google Search Console Help: URL Inspection tool](https://support.google.com/webmasters/answer/9012289) — trạng thái index, live test, rendered page và dữ liệu crawl.
6. [Google Search Console API: Search Analytics query](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) — dimension, filter, searchAppearance và giới hạn truy vấn.
7. [Google Search Console API: Getting your performance data](https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data) — truy vấn search appearance theo hai bước và lấy dữ liệu theo batch.
8. [Google Search Console API: Usage Limits](https://developers.google.com/webmaster-tools/limits) — quota cho Search Analytics và URL Inspection.
9. [Google Search Central: General Structured Data Guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) — tính chính xác, nội dung hiển thị, access và manual action.
10. [Google Search Console Help: Manual Actions report](https://support.google.com/webmasters/answer/9044175) — kiểm tra manual action liên quan structured data và quy trình request review.
