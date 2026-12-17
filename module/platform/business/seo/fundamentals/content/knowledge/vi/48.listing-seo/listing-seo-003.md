# Quản lý vòng đời tin đăng, phát hiện trùng tin và chọn hợp nhất, hết hạn hoặc gỡ khỏi chỉ mục

Website đăng tin, marketplace, cổng tuyển dụng, danh bạ doanh nghiệp và nền tảng rao vặt thường có hàng nghìn hoặc hàng triệu URL được tạo từ dữ liệu người dùng. Tin đăng có thể được tạo, duyệt, xuất bản, tạm dừng, gia hạn, bán thành công, tuyển đủ người, hết hạn hoặc bị gỡ. Cùng một đối tượng cũng có thể xuất hiện dưới nhiều URL, nhiều tài khoản hoặc nhiều phiên bản nội dung.

Nếu không quản lý vòng đời, website dễ tích lũy tin cũ, tin trùng, trang mỏng, URL không còn giá trị và dữ liệu có cấu trúc lỗi thời. Người dùng khó tìm được tin phù hợp; công cụ tìm kiếm phải xử lý nhiều URL tương tự; đội vận hành khó đo lường hiệu quả từng tin.

Bài học này thuộc chương **SEO tin đăng** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn:

- Xây dựng mô hình vòng đời tin đăng từ lúc tạo đến khi kết thúc.
- Phân biệt trạng thái nghiệp vụ với trạng thái crawl/index.
- Phát hiện tin trùng chính xác và gần trùng.
- Xác định tin nào là cùng một đối tượng và tin nào là những đề nghị độc lập.
- Chọn URL chính và quyết định hợp nhất, redirect, canonical, hết hạn, noindex hoặc gỡ bỏ.
- Quản lý tin tạm dừng, đã bán, đã tuyển đủ, hết hạn và được gia hạn.
- Đồng bộ nội dung, structured data, sitemap và internal links.
- Kiểm soát trang lọc, URL tham số và các biến thể trùng lặp.
- Theo dõi chất lượng dữ liệu và hiệu quả SEO sau khi xử lý.
- Xây dựng quy trình vận hành có người phụ trách, log và tiêu chí nghiệm thu.

Nguyên tắc quan trọng là quyết định theo **trạng thái thật của đối tượng được đăng, giá trị còn lại với người dùng và mức độ tương đương của nội dung**. Không xóa hoặc hợp nhất chỉ vì hai URL có tiêu đề giống nhau.

## 1. Vì sao vòng đời tin đăng ảnh hưởng đến SEO?

Một trang tin đăng thường có thời hạn và phụ thuộc vào dữ liệu thay đổi liên tục. Ví dụ:

- Tin bán nhà có thể được đặt cọc rồi giao dịch hoàn tất.
- Tin tuyển dụng có thể ngừng nhận hồ sơ trước ngày hết hạn dự kiến.
- Tin rao bán xe có thể được bán hoặc người đăng rút lại.
- Tin cho thuê có thể tạm hết phòng rồi được mở lại.
- Tin dịch vụ có thể bị tạm dừng do người cung cấp không còn nhận khách.

Nếu trạng thái trên website không được cập nhật, người dùng có thể nhấp vào kết quả tìm kiếm rồi gặp thông tin sai hoặc không thể thực hiện hành động mong muốn.

### Hệ quả khi không quản lý vòng đời

| Vấn đề | Hệ quả với người dùng | Hệ quả SEO/vận hành |
|---|---|---|
| Tin hết hạn vẫn hiển thị như đang hoạt động | Mất thời gian liên hệ tin không còn khả dụng | Snippet và structured data không phản ánh thực tế |
| Cùng một tin có nhiều URL | Khó biết đâu là tin mới nhất | Tín hiệu và dữ liệu bị phân tán |
| Tin trùng được tạo hàng loạt | Kết quả tìm kiếm nội bộ kém chất lượng | Nhiều trang tương tự, khó kiểm soát index |
| Xóa URL không có kế hoạch | Người dùng gặp trang lỗi hoặc redirect sai | Có thể tạo soft 404 và mất liên kết nội bộ |
| Tin được gia hạn nhưng tạo URL mới | Lịch sử và liên kết bị chia tách | URL cũ và mới cạnh tranh |
| Trang lọc tạo vô số biến thể | Khó tìm tin và điều hướng | Crawl vào URL ít giá trị |
| Structured data không cập nhật | Kết quả tìm kiếm thể hiện thông tin cũ | Có thể mất eligibility hoặc vi phạm chính sách feature |

### Mục tiêu quản lý

- Mỗi đối tượng đăng có một định danh nghiệp vụ ổn định.
- URL phản ánh đúng trạng thái và nội dung.
- Tin đang hoạt động có thể được khám phá và truy cập.
- Tin trùng được xử lý theo mức độ tương đương.
- Tin hết hạn không tiếp tục quảng bá một hành động đã không còn khả dụng.
- URL đã xóa hoặc hợp nhất trả tín hiệu kỹ thuật phù hợp.
- Người dùng vẫn tìm được thông tin thay thế khi có ích.

## 2. Phân biệt trạng thái nghiệp vụ và trạng thái SEO

Đây là hai lớp trạng thái khác nhau. Một tin có thể đã hết hạn về nghiệp vụ nhưng trang vẫn còn hữu ích để người dùng xem lịch sử. Ngược lại, một tin vẫn hoạt động nhưng có thể chưa đủ chất lượng hoặc không nên được index.

### Trạng thái nghiệp vụ

Trạng thái nghiệp vụ mô tả tình hình thật của tin đăng:

- Draft: bản nháp.
- Pending review: chờ duyệt.
- Active: đang hoạt động.
- Paused: tạm dừng.
- Reserved/Under contract: đã đặt cọc hoặc đang xử lý giao dịch.
- Sold/Filled/Completed: đã bán, đã tuyển đủ hoặc hoàn tất.
- Expired: hết hạn.
- Rejected: bị từ chối.
- Removed: người đăng hoặc quản trị viên đã gỡ.
- Merged: đã hợp nhất vào tin khác.

Tên trạng thái có thể khác nhau theo sản phẩm. Điều quan trọng là định nghĩa chuyển trạng thái rõ ràng.

### Trạng thái SEO

Trạng thái SEO mô tả cách URL được phục vụ và xử lý:

- Indexable: đủ điều kiện cho công cụ tìm kiếm lập chỉ mục.
- Noindex: trang được crawl nhưng có chỉ thị không lập chỉ mục.
- Canonicalized: URL được chỉ định là bản thay thế cho URL chính.
- Redirected: URL chuyển hướng sang URL khác.
- Gone/Not found: URL trả HTTP 410 hoặc 404.
- Blocked from crawling: crawler không thể truy cập do robots hoặc hạn chế khác.
- Indexed: URL đang được hiển thị trong chỉ mục theo dữ liệu có thể quan sát.
- Not indexed: URL chưa được lập chỉ mục hoặc đã bị loại khỏi chỉ mục.

Indexable không có nghĩa chắc chắn đã được index. Noindex cũng không đồng nghĩa với việc người dùng không thể truy cập trang.

### Ma trận kết hợp

| Trạng thái nghiệp vụ | Cách xử lý SEO có thể phù hợp |
|---|---|
| Draft | Không public hoặc yêu cầu đăng nhập; không đưa vào sitemap |
| Pending review | Chưa index; chỉ public khi có lý do và kiểm soát phù hợp |
| Active | Có thể index nếu nội dung đủ giá trị và đáp ứng điều kiện kỹ thuật |
| Paused | Giữ trang nếu tạm dừng ngắn và còn hữu ích; đánh giá index theo nhu cầu |
| Reserved | Hiển thị rõ trạng thái; có thể giữ trang nếu thông tin còn giá trị |
| Sold/Filled | Chuyển sang trang đã hoàn tất, trang lưu trữ, redirect hoặc gỡ tùy giá trị và thay thế |
| Expired | Giữ trang hữu ích, noindex hoặc trả 404/410 tùy trường hợp |
| Rejected | Không index; trả trạng thái phù hợp theo chính sách sản phẩm |
| Removed | Redirect nếu có trang thay thế tương đương; nếu không, trả 404/410 |
| Merged | Chuyển URL cũ về URL chính khi nội dung thực sự được hợp nhất |

Không tạo một quy tắc duy nhất cho mọi loại tin. Tin tuyển dụng, bất động sản, sản phẩm, sự kiện và dịch vụ có vòng đời cũng như kỳ vọng người dùng khác nhau.

## 3. Thiết kế state machine cho tin đăng

State machine xác định các trạng thái hợp lệ và sự kiện có thể chuyển tin từ trạng thái này sang trạng thái khác.

### Vòng đời tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingReview: Submit
    PendingReview --> Active: Approved
    PendingReview --> Rejected: Rejected
    Rejected --> Draft: Edit and resubmit
    Active --> Paused: Pause
    Paused --> Active: Resume
    Active --> Reserved: Reserve
    Reserved --> Active: Reservation cancelled
    Reserved --> Completed: Transaction completed
    Active --> Completed: Sold or filled
    Active --> Expired: Expiration reached
    Paused --> Expired: Expiration reached
    Completed --> Archived: Archive policy
    Expired --> Renewed: Renew with valid offer
    Renewed --> Active
    Active --> Merged: Duplicate consolidation
    Expired --> Removed: Remove permanently
    Archived --> Removed: Retention ended
    Merged --> [*]
    Removed --> [*]
~~~

Đây là mô hình tham khảo. Sản phẩm cần quy định trạng thái nào có thể chuyển ngược, ai có quyền chuyển và điều kiện xác nhận.

### Các trường dữ liệu vòng đời

| Trường | Mục đích |
|---|---|
| listing_id | ID ổn định của tin |
| entity_id | ID của đối tượng hoặc tài sản được đăng |
| owner_id | Người hoặc tổ chức đăng tin |
| status | Trạng thái nghiệp vụ |
| created_at | Thời điểm tạo |
| published_at | Thời điểm xuất bản |
| updated_at | Lần cập nhật nội dung có ý nghĩa |
| expires_at | Thời điểm hết hạn |
| completed_at | Thời điểm bán, tuyển đủ hoặc hoàn tất |
| removed_at | Thời điểm gỡ |
| merged_into | ID tin chính nếu đã hợp nhất |
| canonical_url | URL chính được chọn |
| status_reason | Lý do thay đổi trạng thái |

Không dùng updated_at để thay đổi giả tạo ngày đăng hoặc ngày cập nhật nhằm làm tin trông mới hơn.

### Quy tắc chuyển trạng thái

- Mỗi chuyển trạng thái phải có điều kiện và actor rõ ràng.
- Hệ thống phải ghi lại thời điểm và lý do.
- Tác vụ hết hạn cần xử lý đúng múi giờ.
- Tin đã hoàn tất không tự động trở lại Active chỉ vì người dùng sửa mô tả.
- Gia hạn phải xác nhận tin vẫn còn khả dụng và đáp ứng chính sách.
- Tin đã hợp nhất không được tiếp tục nhận chỉnh sửa độc lập ngoài quy trình quản trị.

## 4. Xác định danh tính của đối tượng được đăng

Trước khi phát hiện trùng, cần xác định “một tin” đại diện cho điều gì.

Ví dụ:

- Một căn nhà là một tài sản, nhưng có thể được nhiều môi giới đăng.
- Một vị trí tuyển dụng có thể được đăng lại bởi cùng công ty hoặc nhiều đơn vị tuyển dụng.
- Một sản phẩm có thể có nhiều người bán, mỗi người có giá và tình trạng riêng.
- Một chiếc xe là một tài sản cụ thể, nhưng nhiều trang có thể mô tả chiếc xe đó.
- Một sự kiện có thể có nhiều phiên hoặc địa điểm khác nhau.

Nếu định nghĩa đối tượng không rõ, thuật toán sẽ hợp nhất nhầm những tin thực sự khác nhau.

### Phân biệt entity và listing

- **Entity:** đối tượng được mô tả, chẳng hạn căn nhà, chiếc xe, sản phẩm hoặc vị trí tuyển dụng.
- **Listing:** đề nghị hoặc tin đăng cụ thể do một người bán, nhà tuyển dụng hoặc nhà cung cấp tạo ra.

Một entity có thể có nhiều listing độc lập. Ví dụ một mẫu điện thoại có nhiều người bán, giá, tình trạng và chính sách giao hàng khác nhau. Không nên hợp nhất các listing độc lập chỉ vì chúng cùng mô tả một sản phẩm.

### Khóa nhận diện

Có thể dùng kết hợp:

- ID từ hệ thống nguồn.
- Người đăng hoặc tổ chức.
- Loại đối tượng.
- Địa chỉ hoặc tọa độ.
- Mã sản phẩm hoặc mã tài sản.
- Số VIN hoặc mã định danh chuyên ngành nếu phù hợp.
- Vị trí tuyển dụng và nhà tuyển dụng.
- Thuộc tính cấu hình.
- Hình ảnh hoặc fingerprint của media.

Tránh dùng một trường dễ thay đổi như title làm khóa duy nhất.

## 5. Phân loại tin trùng

Tin trùng có nhiều dạng. Cần phân loại trước khi chọn hành động.

### Exact duplicate

Hai URL hoặc bản ghi có cùng đối tượng và nội dung gần như giống hệt nhau.

Ví dụ:

- Cùng listing_id được publish hai lần.
- URL có và không có tracking parameter.
- Một tin được tạo lại do retry của API.
- Cùng dữ liệu được hiển thị qua hai route.

### Near duplicate

Hai tin có nội dung gần giống nhưng khác một số thuộc tính.

Ví dụ:

- Cùng căn hộ, khác cách viết tiêu đề.
- Cùng vị trí tuyển dụng nhưng mô tả được chỉnh sửa nhẹ.
- Cùng xe, một bản ghi thiếu vài trường.
- Một tin được sao chép sang danh mục khác.

### Duplicate repost

Người đăng tạo lại cùng một tin để đưa lên đầu danh sách hoặc kéo dài thời gian hiển thị.

Cần xác định đây có phải tin mới thực sự hay chỉ là bản sao của tin đang hoạt động.

### Cross-category duplicate

Cùng một tin được đăng trong nhiều danh mục hoặc khu vực không phù hợp.

Có thể là lỗi phân loại, nhưng cũng có thể một đối tượng thực sự liên quan nhiều danh mục. Cần xem ý định và cách trình bày.

### URL-level duplicate

Cùng nội dung được truy cập qua nhiều URL do:

- Query parameters.
- Sorting và filtering.
- Trailing slash.
- HTTP/HTTPS hoặc host variants.
- Session ID.
- Tracking parameters.
- URL alias.
- Route cũ và mới.

URL-level duplicate có thể xử lý bằng canonical, redirect hoặc quy tắc URL tùy mục tiêu.

## 6. Phát hiện tin trùng bằng nhiều tín hiệu

Không nên dựa duy nhất vào độ giống của tiêu đề. Cần kết hợp thuộc tính nhận diện và ngữ cảnh.

### Tín hiệu so khớp

| Tín hiệu | Cách sử dụng | Hạn chế |
|---|---|---|
| Listing ID | Nhận diện cùng bản ghi | ID có thể bị thay khi import |
| Owner/account | Tìm tin do cùng người đăng | Nhiều người có thể cùng đăng một tài sản |
| Normalized title | So sánh tiêu đề sau chuẩn hóa | Tiêu đề giống không chứng minh cùng đối tượng |
| Description similarity | So sánh nội dung mô tả | Nội dung có thể được sao chép |
| Address/coordinates | So sánh vị trí | Có thể thiếu hoặc làm tròn |
| Price | Hỗ trợ nhận diện | Giá thay đổi theo thời gian |
| Product/asset ID | Nhận diện đối tượng | Không phải ngành nào cũng có ID |
| Image fingerprint | Tìm ảnh giống nhau | Ảnh có thể được tái sử dụng |
| Phone/contact | Hỗ trợ nhận diện nguồn đăng | Là dữ liệu cá nhân cần kiểm soát quyền truy cập |
| Created/updated time | Phân tích hành vi đăng lại | Thời gian mới không đồng nghĩa tin mới |

### Chuẩn hóa trước khi so sánh

Có thể chuẩn hóa:

- Khoảng trắng và dấu câu.
- Chữ hoa/thường.
- Dấu tiếng Việt trong trường so khớp phụ trợ.
- Đơn vị diện tích, tiền tệ hoặc dung tích.
- Định dạng số điện thoại trong hệ thống có quyền xử lý.
- Địa chỉ và mã khu vực.
- URL và query parameters.
- Tên thương hiệu hoặc model.

Giữ nguyên dữ liệu gốc để hiển thị và kiểm toán. Bản chuẩn hóa chỉ phục vụ so khớp.

### Không làm mất khác biệt có ý nghĩa

Ví dụ:

- “Căn hộ 2 phòng ngủ” và “căn hộ 3 phòng ngủ” có thể là hai sản phẩm khác nhau.
- Hai xe cùng model nhưng khác biển số/VIN là hai tài sản.
- Hai công việc cùng title nhưng khác địa điểm hoặc ca làm có thể là hai vị trí.
- Cùng sản phẩm nhưng khác người bán, giá, tình trạng và điều kiện giao hàng là các offer riêng.

## 7. Thiết kế duplicate scoring và quy trình review

Với dữ liệu lớn, có thể dùng điểm tương đồng để tạo danh sách ứng viên cần kiểm tra. Điểm này là công cụ ưu tiên, không phải quyết định tự động xóa.

### Ví dụ trọng số nội bộ

| Tín hiệu | Trọng số minh họa |
|---|---:|
| Cùng external ID | 35 |
| Cùng entity ID | 30 |
| Cùng địa chỉ hoặc asset identifier | 20 |
| Mô tả rất giống | 10 |
| Hình ảnh tương tự | 5 |
| Tổng | 100 |

Một cặp có điểm cao có thể được đưa vào hàng chờ review. Các trọng số cần hiệu chỉnh theo ngành, chất lượng dữ liệu và tỷ lệ false positive.

### Quy trình xử lý

1. Tạo candidate pairs.
2. Chuẩn hóa trường dữ liệu.
3. Tính similarity score.
4. Nhóm các bản ghi thành duplicate cluster.
5. Kiểm tra các thuộc tính khác biệt có ý nghĩa.
6. Chọn bản ghi chính hoặc xác nhận các listing độc lập.
7. Chọn hành động URL.
8. Ghi lý do và người duyệt.
9. Theo dõi kết quả sau xử lý.

### Kiểm soát false positive

- Không tự động hợp nhất chỉ vì score vượt ngưỡng.
- Có review thủ công cho nhóm rủi ro cao.
- Cho phép người đăng khiếu nại hoặc khôi phục nếu hợp nhất nhầm.
- Lưu snapshot trước khi hợp nhất.
- Có quy trình undo trong thời gian phù hợp.
- Kiểm tra ảnh hưởng đến giao dịch và liên hệ người đăng.

## 8. Chọn tin chính trong một cụm trùng

Khi xác nhận nhiều URL đại diện cho cùng một listing, cần chọn URL và bản ghi chính.

### Tiêu chí chọn

- Listing còn hoạt động và chính xác.
- Thông tin đầy đủ, đáng tin cậy.
- Có lịch sử và tương tác hợp lệ.
- Đang có impressions/clicks hoặc backlink có giá trị.
- URL ổn định.
- Nội dung có thể duy trì lâu dài.
- Người đăng hoặc chủ sở hữu hợp lệ.
- Không có vấn đề chính sách hoặc bảo mật.

Không chọn URL chỉ vì nó có tuổi đời lâu nhất hoặc nhiều impressions nhất. Nếu tin cũ đã sai trạng thái, cần ưu tiên thông tin hiện tại và quyền lợi người dùng.

### Duplicate cluster record

| Trường | Nội dung |
|---|---|
| Cluster ID | Mã cụm trùng |
| Primary listing | Tin được chọn |
| Duplicate listings | Các tin còn lại |
| Entity identity | Cơ sở xác nhận cùng đối tượng |
| Difference review | Các thuộc tính khác nhau |
| Action | Merge, redirect, canonical, expire hoặc remove |
| Reviewer | Người duyệt |
| Decision date | Ngày quyết định |
| Evidence | Snapshot và dữ liệu liên quan |

## 9. Phân biệt hợp nhất nội dung và hợp nhất URL

Hai hành động này có liên quan nhưng không giống nhau.

### Hợp nhất nội dung

Là thao tác nghiệp vụ/editorial:

- Chọn thông tin chính xác từ các tin.
- Giữ lại dữ liệu độc nhất và còn hiệu lực.
- Loại thông tin sai hoặc lỗi thời.
- Cập nhật trạng thái và người đăng.
- Gộp nội dung hữu ích vào bản chính.
- Lưu lịch sử các bản ghi nguồn.

### Hợp nhất URL

Là thao tác kỹ thuật:

- Redirect URL cũ sang URL chính.
- Dùng canonical khi các URL tương tự vẫn cần tồn tại.
- Cập nhật internal links.
- Cập nhật sitemap.
- Cập nhật structured data.
- Kiểm tra URL Inspection và response.

Có thể hợp nhất dữ liệu nghiệp vụ nhưng vẫn giữ một số URL cho người dùng nếu chúng đại diện cho các đề nghị độc lập. Không redirect mọi URL chỉ vì chúng thuộc cùng một entity.

## 10. Khi nào nên hợp nhất tin?

Hợp nhất phù hợp khi nhiều tin cùng đại diện một đối tượng hoặc một đề nghị duy nhất và việc giữ nhiều URL không tạo giá trị riêng.

### Trường hợp phù hợp

- Cùng listing được đăng hai lần.
- Cùng tài sản được import trùng.
- Một tin có URL mới do thay đổi route nhưng nội dung không đổi.
- Một tin được sao chép sang danh mục phụ nhưng không có nội dung độc lập.
- Hai bản ghi cùng một offer do lỗi đồng bộ.

### Những gì cần giữ lại

- Mô tả chính xác và còn hiệu lực.
- Thuộc tính quan trọng.
- Ảnh hợp lệ.
- Lịch sử thay đổi cần thiết.
- Đánh giá hoặc câu hỏi có thể gắn hợp lệ với listing chính.
- Thông tin người đăng có quyền công khai.
- Các liên kết nội bộ và external references có giá trị.

Không ghép nội dung mâu thuẫn chỉ để tạo trang dài hơn. Nếu hai tin khác giá, tình trạng hoặc điều kiện, phải xác minh trước khi hợp nhất.

## 11. Chọn redirect hay canonical sau khi hợp nhất

### Dùng 301 redirect khi URL cũ được thay thế vĩnh viễn

Nếu tin trùng đã được hợp nhất vào một URL chính và URL cũ không còn cần tồn tại độc lập, có thể trả redirect 301 đến trang thay thế tương đương.

Ví dụ:

- /listing/old-123 được hợp nhất vào /listing/new-456.
- Người dùng truy cập URL cũ được đưa đến tin chính.
- Internal links và sitemap được cập nhật sang URL chính.

Chỉ redirect khi trang đích có nội dung và mục đích tương đương. Không redirect hàng loạt tin không liên quan về trang chủ hoặc danh mục chung.

### Dùng canonical khi các URL tương tự vẫn được phục vụ

Nếu các biến thể URL cần tiếp tục truy cập vì chức năng người dùng, nhưng nội dung gần như tương đương, có thể dùng rel=canonical để gợi ý URL đại diện.

Ví dụ:

- URL có tracking parameter.
- URL sort không làm thay đổi nội dung chính.
- Một số biến thể hiển thị cùng một listing.

Canonical là tín hiệu để Google lựa chọn URL đại diện, không phải chỉ thị tuyệt đối. Google có thể chọn URL khác nếu tín hiệu và nội dung không phù hợp.

### So sánh

| Tiêu chí | 301 redirect | Canonical |
|---|---|---|
| URL cũ có tiếp tục phục vụ nội dung riêng? | Không | Có thể có |
| Người dùng truy cập URL cũ | Được chuyển sang URL mới | Vẫn ở URL đã nhập |
| Mục tiêu | Thay thế URL vĩnh viễn | Chọn URL đại diện trong nhóm tương tự |
| Tín hiệu với Google | Mạnh | Mạnh nhưng là hint |
| Phù hợp | Hợp nhất URL đã nghỉ | Biến thể vẫn cần phục vụ |

Google mô tả redirect là tín hiệu canonical mạnh và rel=canonical là tín hiệu mạnh; sitemap là tín hiệu yếu hơn. Các tín hiệu nên nhất quán. [Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls).

## 12. Khi nào nên giữ trang tin đã hết hạn?

Hết hạn về nghiệp vụ không đồng nghĩa mọi trang phải xóa ngay.

Có thể giữ trang khi nó vẫn giúp người dùng:

- Xem thông tin của tin đã giao dịch.
- Đọc mô tả và thông số để tham khảo.
- Xem lịch sử hoặc kết quả của một sự kiện.
- Hiểu một vị trí tuyển dụng đã được tuyển đủ.
- Tìm lựa chọn tương tự.
- Truy cập liên kết hoặc nội dung được trích dẫn trước đây.

### Điều kiện giữ trang

- Trang nói rõ tin đã hết hạn, đã bán, đã tuyển đủ hoặc không còn khả dụng.
- Không còn nút liên hệ, đặt mua hoặc ứng tuyển gây hiểu nhầm.
- Thông tin giá/trạng thái không bị trình bày như hiện tại.
- Có thể cung cấp lựa chọn thay thế phù hợp.
- Trang có giá trị độc lập với nội dung tin đang hoạt động.
- Structured data phản ánh trạng thái thực.
- Có quyết định rõ ràng về indexability.

### Giữ trang 200 không có nghĩa phải index

Một trang lưu trữ có thể hữu ích cho người dùng trực tiếp nhưng không còn giá trị trong kết quả tìm kiếm. Khi đó, có thể giữ trang trả HTTP 200 và áp dụng noindex nếu thực sự muốn loại khỏi Search.

Nếu dùng noindex, crawler phải được phép truy cập để đọc chỉ thị. Không chặn URL bằng robots.txt rồi mong Google nhìn thấy noindex.

## 13. Khi nào nên hết hạn và giữ trang lưu trữ?

Đây là lựa chọn phù hợp khi tin đã kết thúc nhưng trang còn giá trị tham khảo.

### Ví dụ

- Tin tuyển dụng đã tuyển đủ nhưng mô tả công việc vẫn hữu ích.
- Nhà đã bán nhưng trang có thông tin khu vực, diện tích và hình ảnh được phép công khai.
- Sự kiện đã kết thúc nhưng chương trình và kết quả vẫn có giá trị.
- Tin xe đã bán nhưng thông số và lịch sử có ích cho người tìm hiểu.

### Các thay đổi cần thực hiện

- Cập nhật trạng thái rõ ràng ở đầu trang.
- Hiển thị ngày hết hạn hoặc ngày hoàn tất nếu có ý nghĩa.
- Xóa CTA không còn hiệu lực.
- Không hiển thị giá hoặc tình trạng như đang có sẵn nếu không đúng.
- Đề xuất tin đang hoạt động tương tự.
- Cập nhật structured data theo loại nội dung.
- Loại trang khỏi feed tin đang hoạt động.
- Đánh giá có nên index trang lưu trữ không.
- Giữ URL ổn định nếu có giá trị và không cần thay thế.

### Không giả tạo tính mới

Không cập nhật datePosted, datePublished hoặc ngày sửa chỉ để khiến tin cũ có vẻ mới. Ngày phải phản ánh đúng sự kiện và dữ liệu thực tế.

## 14. Khi nào nên gỡ khỏi chỉ mục bằng noindex?

Dùng noindex khi trang vẫn cần tồn tại cho người dùng hoặc ứng dụng nhưng không nên xuất hiện trong kết quả tìm kiếm.

### Ví dụ

- Tin đang chờ duyệt nhưng có URL truy cập hạn chế.
- Trang nội bộ hoặc kết quả lọc có giá trị cho thao tác người dùng.
- Trang lưu trữ có ít giá trị tìm kiếm nhưng cần giữ lịch sử.
- Trang hồ sơ hoặc nội dung không phù hợp để hiển thị công khai trên Search.
- Biến thể trang không cần lập chỉ mục.

### Cách triển khai

Có thể dùng meta robots:

~~~html
<meta name="robots" content="noindex">
~~~

Hoặc HTTP response header:

~~~http
X-Robots-Tag: noindex
~~~

### Điều kiện quan trọng

- URL phải có thể crawl để Google đọc noindex.
- Không chặn URL trong robots.txt nếu mục tiêu là để Google thấy chỉ thị.
- Kiểm tra cả HTML render và HTTP header.
- Đảm bảo không có chỉ thị index mâu thuẫn.
- Không đưa URL noindex vào sitemap dành cho trang canonical/indexable.
- Theo dõi trạng thái sau khi Google crawl lại.

Google giải thích rằng noindex sẽ loại trang khỏi Search khi crawler truy cập và đọc được chỉ thị. [Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing).

### Không dùng noindex thay cho canonical

Nếu hai trang là bản sao hoặc gần giống và muốn chọn một URL đại diện, canonical thường là phương pháp phù hợp hơn. Noindex loại trang khỏi Search, không phải tín hiệu để Google chọn một canonical khác trong cùng site.

## 15. Khi nào nên trả 404 hoặc 410?

Nếu tin đã bị xóa vĩnh viễn, không còn nội dung hữu ích và không có trang thay thế tương đương, URL nên trả trạng thái không tìm thấy hoặc đã bị gỡ.

### 404 – Not Found

Dùng khi URL không còn tài nguyên hoặc server không có nội dung tương ứng. Đây là phản hồi bình thường đối với URL không tồn tại.

### 410 – Gone

Dùng khi server xác nhận tài nguyên đã bị gỡ vĩnh viễn.

Đối với Google Search, 404 và 410 đều báo rằng trang không còn tồn tại. 410 có thể khiến crawler giảm tần suất kiểm tra sớm hơn trong một số trường hợp, nhưng không nên chọn chỉ để kỳ vọng tăng tốc loại URL.

### Khi nào phù hợp?

- Tin spam bị gỡ.
- Tin giả hoặc vi phạm không được lưu trữ.
- Tin đã xóa và không có thông tin tham khảo hữu ích.
- Bản ghi được tạo do lỗi và không có trang thay thế.
- Người đăng yêu cầu xóa theo chính sách và quy trình hợp lệ.

### Không làm

- Redirect tất cả tin đã xóa về trang chủ.
- Trả 200 cho trang trống hoặc thông báo “không tìm thấy” giả.
- Chặn robots.txt khiến Google không đọc được 404/410.
- Giữ URL trong sitemap sau khi đã xóa.
- Dùng URL Removal Tool như phương pháp canonicalization lâu dài.

Google khuyến nghị trả 404/410 khi trang không còn và không có nội dung thay thế tương đương; chỉ redirect khi có trang thay thế phù hợp. [Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors).

## 16. Cây quyết định hợp nhất, hết hạn, noindex hoặc gỡ bỏ

Có thể sử dụng cây quyết định sau cho mỗi listing hoặc duplicate cluster.

~~~mermaid
flowchart TD
    A["Tin đăng thay đổi trạng thái hoặc phát hiện trùng"] --> B{"Có phải cùng một listing/offer?"}
    B -->|Không| C["Giữ các listing độc lập"]
    B -->|Có| D{"Có URL/tin chính phù hợp?"}
    D -->|Có| E["Hợp nhất dữ liệu và chọn URL chính"]
    E --> F{"URL cũ cần tồn tại độc lập?"}
    F -->|Không| G["301 redirect URL cũ"]
    F -->|Có, nội dung tương đương| H["Canonical về URL chính"]
    D -->|Không| I{"Tin còn hoạt động?"}
    I -->|Có| J["Giữ URL, sửa nội dung/trạng thái"]
    I -->|Không| K{"Trang còn giá trị cho người dùng?"}
    K -->|Có| L["Giữ trang lưu trữ, bỏ CTA hết hiệu lực"]
    L --> M{"Trang có giá trị trong Search?"}
    M -->|Có| N["Giữ indexable nếu đủ chất lượng"]
    M -->|Không| O["Noindex và cho phép crawl"]
    K -->|Không| P["Gỡ trang và trả 404/410"]
~~~

Cây quyết định là hướng dẫn vận hành. Các trường hợp pháp lý, bảo mật, dữ liệu cá nhân hoặc tranh chấp cần theo chính sách và quy trình chuyên biệt của nền tảng.

## 17. Xử lý tin tạm dừng và tin có thể hoạt động lại

Tin tạm dừng khác tin hết hạn hoặc đã bị xóa.

### Tạm dừng ngắn hạn

Ví dụ người đăng tạm ngưng nhận liên hệ vài ngày:

- Giữ URL nếu trang vẫn có giá trị.
- Hiển thị rõ trạng thái tạm dừng.
- Tắt CTA không thể thực hiện.
- Không tạo URL mới khi mở lại.
- Giữ lịch sử và tín hiệu của URL.
- Đánh giá indexability dựa trên giá trị trang và thời gian tạm dừng.

### Tạm dừng dài hạn

Nếu thời gian tạm dừng kéo dài và trang không còn phục vụ nhu cầu tìm kiếm:

- Đánh giá noindex hoặc trạng thái lưu trữ.
- Cập nhật internal links.
- Không để trang tiếp tục xuất hiện trong danh sách đang hoạt động.
- Theo dõi ngày dự kiến mở lại.
- Có quy trình tự động nhắc người đăng xác nhận.

### Mở lại

Chỉ chuyển Active khi:

- Người đăng xác nhận còn khả dụng.
- Giá và thuộc tính được cập nhật.
- CTA hoạt động.
- Không có tranh chấp hoặc vi phạm.
- Structured data phản ánh đúng.
- Trạng thái sitemap và internal links được đồng bộ.

Không đổi ngày đăng gốc khi mở lại nếu đó không phải một tin mới theo định nghĩa sản phẩm.

## 18. Xử lý gia hạn và đăng lại

Gia hạn là một thao tác dễ tạo duplicate nếu hệ thống luôn sinh URL mới.

### Gia hạn cùng một tin

Nếu đối tượng và đề nghị vẫn là một:

- Giữ listing_id.
- Giữ URL nếu có thể.
- Cập nhật expires_at.
- Ghi lịch sử gia hạn.
- Cập nhật nội dung thay đổi thực tế.
- Giữ ngày đăng gốc nếu vẫn phản ánh đúng.
- Kiểm tra trạng thái structured data.

### Đăng tin mới thực sự

Có thể tạo listing mới nếu:

- Đối tượng hoặc đề nghị đã thay đổi đáng kể.
- Tin cũ đã kết thúc và tin mới là một giao dịch độc lập.
- Có thay đổi quyền sở hữu hoặc điều kiện cung cấp.
- Quy trình sản phẩm yêu cầu một listing mới.

Trong trường hợp đó, cần đánh giá URL cũ riêng: giữ lưu trữ, redirect nếu là thay thế tương đương, noindex hoặc gỡ.

### Chống thao túng ngày đăng

Không cho phép người dùng liên tục đổi datePosted hoặc datePublished mà không có thay đổi thực tế. Với tin tuyển dụng, datePosted cần phản ánh ngày đăng ban đầu; nếu vị trí đã tuyển đủ, phải xử lý tin theo chính sách dữ liệu có cấu trúc liên quan.

## 19. Xử lý tin tuyển dụng hết hạn

Tin tuyển dụng là trường hợp có hướng dẫn cụ thể của Google Search vì người tìm việc cần biết công việc còn nhận hồ sơ hay không.

### Khi công việc không còn nhận hồ sơ

Google hướng dẫn xử lý bằng một trong các cách:

- Điền validThrough và đặt thời điểm trong quá khứ.
- Gỡ trang để URL trả 404 hoặc 410.
- Gỡ dữ liệu có cấu trúc JobPosting khỏi trang.

Google cũng khuyến nghị dùng Indexing API cho URL tin tuyển dụng để thông báo thay đổi nhanh hơn; sitemap vẫn hữu ích cho phạm vi website nói chung.

### Kiểm tra các điểm

- Công việc đã tuyển đủ chưa?
- Apply flow có còn hoạt động không?
- validThrough có đúng không?
- JobPosting markup có còn xuất hiện khi tin hết hạn không?
- Trang có hiển thị rõ trạng thái không?
- Có redirect sang tin khác không?
- URL có bị chặn crawler khiến Google không đọc được thay đổi không?

Không áp dụng nguyên xi quy định riêng của JobPosting cho mọi loại tin rao vặt. Các loại listing khác phải dùng schema và chính sách tương ứng.

Tài liệu: [Job posting structured data](https://developers.google.com/search/docs/appearance/structured-data/job-posting).

## 20. Xử lý tin sản phẩm hết hàng hoặc không còn khả dụng

Trang sản phẩm hoặc offer cần phản ánh đúng tình trạng cung cấp.

### Sản phẩm tạm hết hàng

Nếu sản phẩm dự kiến có lại:

- Giữ trang nếu có nhu cầu tìm kiếm và thông tin hữu ích.
- Cập nhật availability.
- Không hiển thị CTA mua hàng gây hiểu nhầm.
- Cung cấp lựa chọn thông báo khi có hàng nếu có chức năng thật.
- Đề xuất sản phẩm thay thế phù hợp.
- Giữ URL ổn định.

### Sản phẩm ngừng kinh doanh

Nếu không còn bán nhưng trang vẫn có giá trị:

- Hiển thị rõ trạng thái ngừng bán.
- Loại offer cũ hoặc cập nhật availability đúng.
- Giữ thông số và nội dung tham khảo nếu hữu ích.
- Liên kết sản phẩm thay thế gần nhất.
- Đánh giá indexability.

Nếu sản phẩm và nội dung đã bị gỡ hoàn toàn, không có thay thế tương đương, có thể trả 404/410.

Không để structured data khai báo InStock khi sản phẩm đã hết hàng hoặc không còn cung cấp.

## 21. Xử lý tin bất động sản và tin rao vặt

Tin bất động sản và rao vặt thường có thuộc tính địa lý, diện tích, giá, tình trạng và người đăng. Các thuộc tính này giúp phân biệt tin thật với bản sao.

### Tin cùng tài sản

Nếu cùng một căn nhà được đăng bởi nhiều môi giới:

- Xác định nền tảng có cho phép nhiều offer độc lập không.
- So sánh quyền đăng, giá, điều kiện và thông tin liên hệ.
- Không tự động xóa một offer hợp lệ chỉ vì cùng địa chỉ.
- Có thể tạo trang entity tổng hợp nếu sản phẩm có mục tiêu đó.
- Giữ listing độc lập khi mỗi offer có giá trị riêng.
- Xử lý bản sao do cùng người đăng hoặc lỗi import.

### Tin đã bán

- Xác nhận giao dịch hoàn tất.
- Hiển thị trạng thái đã bán nếu giữ trang.
- Tắt chức năng liên hệ mua.
- Đề xuất bất động sản tương tự.
- Giữ hoặc noindex tùy giá trị tham khảo.
- Gỡ khỏi danh sách đang bán và sitemap tương ứng nếu không còn indexable.

### Tin rao vặt đã kết thúc

- Xác nhận người đăng đã gỡ hoặc giao dịch hoàn tất.
- Không để tin hết hạn tiếp tục hiển thị như đang hoạt động.
- Giữ trang nếu còn thông tin tham khảo có giá trị.
- Gỡ nếu nội dung không còn hợp lệ hoặc có yêu cầu xóa hợp pháp.

## 22. Quản lý URL lọc, phân trang và biến thể danh sách

Website listing thường có nhiều URL được tạo bởi bộ lọc:

- /mua-ban?city=hanoi
- /mua-ban?city=hanoi&price=1-2b
- /mua-ban?city=hanoi&sort=price_asc
- /mua-ban?page=2
- /mua-ban?keyword=apartment

Không phải mọi biến thể đều là duplicate. Một bộ lọc có thể tạo một landing page hữu ích nếu có nhu cầu và nội dung đủ riêng biệt.

### Phân loại URL

| Loại URL | Câu hỏi | Hướng xử lý |
|---|---|---|
| Sort-only | Chỉ đổi thứ tự? | Thường không cần index riêng |
| Tracking parameters | Chỉ phục vụ đo lường? | Chuẩn hóa/canonical theo cấu trúc |
| Filter combination ít giá trị | Có tạo nội dung gần trùng? | Hạn chế crawl/index |
| Filter có nhu cầu rõ | Có landing page riêng và giá trị? | Có thể thiết kế URL indexable |
| Pagination | Nội dung trang có khác? | Duy trì điều hướng và URL rõ |
| Search result nội bộ | Có phục vụ nhu cầu tìm kiếm rộng? | Đánh giá chất lượng và index policy |

### Nguyên tắc

- Không để vô hạn tổ hợp filter trở thành URL indexable.
- Chuẩn hóa thứ tự tham số.
- Tránh tạo URL mới cho cùng một tổ hợp filter.
- Chỉ index landing page có giá trị độc lập.
- Không dùng canonical tùy tiện từ mọi trang lọc về category nếu nội dung không tương đương.
- Kiểm soát internal links và sitemap.

## 23. Đồng bộ canonical, robots, sitemap và internal links

Sau khi quyết định xử lý một tin, các tín hiệu SEO phải nhất quán.

### Canonical

- URL chính tự canonical nếu phù hợp.
- URL duplicate canonical về URL chính khi cần giữ khả năng truy cập.
- Không canonical URL không tương đương.
- Không tạo xung đột giữa canonical, redirect và sitemap.

### Robots và noindex

- Dùng noindex khi muốn crawler đọc chỉ thị và loại trang khỏi Search.
- Không chặn robots.txt nếu cần Google đọc noindex hoặc HTTP status.
- Không dùng robots.txt như công cụ canonicalization.
- Không dùng noindex để chọn canonical giữa hai bản sao trong cùng site.

### Sitemap

Sitemap nên ưu tiên URL:

- Canonical.
- Indexable.
- Trả HTTP 200.
- Có nội dung hợp lệ.
- Có giá trị với người dùng.
- Không bị noindex.

Khi tin hết hạn và bị gỡ hoặc chuyển hướng, cập nhật sitemap tương ứng. lastmod phải phản ánh thay đổi nội dung đáng kể, không phải thời điểm chạy cron.

### Internal links

- Danh mục đang hoạt động chỉ liên kết đến tin còn phù hợp.
- Link từ tin cũ đến tin thay thế nếu có.
- Cập nhật link sau khi redirect.
- Loại liên kết đến URL 404/410 không cần thiết.
- Không để trang đã hợp nhất tiếp tục xuất hiện trong feed hoặc pagination.

## 24. Structured data phải phản ánh trạng thái thực

Structured data giúp mô tả nội dung cho công cụ tìm kiếm, nhưng dữ liệu phải khớp nội dung hiển thị.

### Quy tắc

- Chỉ dùng schema phù hợp với loại tin.
- Không khai báo giá, availability hoặc trạng thái sai.
- Không để markup của tin đã hết hạn tiếp tục thể hiện là đang hoạt động.
- Cập nhật ngày và thuộc tính khi dữ liệu thay đổi thật.
- Xóa markup khi trang không còn đại diện cho loại nội dung đó.
- Kiểm tra rendered HTML và structured data sau deployment.

### Ví dụ với JobPosting

Nếu tin tuyển dụng hết hạn:

- validThrough phải phản ánh thời điểm hết hạn.
- Hoặc xóa trang với HTTP 404/410.
- Hoặc gỡ JobPosting structured data.
- Kiểm tra apply flow không còn dẫn đến công việc đã đóng.

Dùng Rich Results Test và URL Inspection để xác minh khi loại structured data được hỗ trợ. Đủ điều kiện không bảo đảm Google sẽ hiển thị rich result.

## 25. Xây dựng automation cho hết hạn và gia hạn

Với số lượng lớn tin, xử lý thủ công không đủ tin cậy.

### Expiration job

Một tác vụ định kỳ có thể:

1. Lấy các tin có expires_at đã đến.
2. Kiểm tra trạng thái nghiệp vụ.
3. Xác minh tin có được gia hạn hợp lệ không.
4. Chuyển Active sang Expired nếu cần.
5. Cập nhật CTA và nội dung.
6. Cập nhật structured data.
7. Cập nhật feed, sitemap và internal links.
8. Ghi log kết quả.
9. Tạo cảnh báo nếu bước nào thất bại.

### Idempotency

Tác vụ hết hạn có thể chạy nhiều lần nhưng không được tạo nhiều thay đổi lặp.

Ví dụ:

- Một tin chỉ chuyển Expired một lần.
- Không tạo nhiều URL lưu trữ.
- Không gửi nhiều thông báo giống nhau.
- Không ghi updated_at liên tục nếu trạng thái không thay đổi.
- Không tạo lại schema hoặc sitemap entry trùng.

### Gia hạn

Trước khi gia hạn:

- Xác nhận người đăng còn quyền.
- Xác nhận đối tượng còn khả dụng.
- Kiểm tra nội dung và giá.
- Kiểm tra giới hạn gia hạn.
- Kiểm tra trùng lặp.
- Lưu lịch sử và thời gian hết hạn mới.

## 26. Xây dựng quy trình xử lý duplicate cluster

Một quy trình chuẩn giúp SEO, product, moderation và engineering cùng xử lý.

### Bước 1: Phát hiện

Dùng ID, normalized fields, similarity, URL patterns và log để tạo candidate cluster.

### Bước 2: Xác minh

- Có cùng entity không?
- Có cùng offer không?
- Có thuộc tính khác biệt quan trọng không?
- Có cùng người đăng hoặc quyền sở hữu không?
- Có nội dung độc lập cho người dùng không?

### Bước 3: Chọn primary

Chọn bản ghi chính xác, đầy đủ, hợp lệ và có khả năng duy trì.

### Bước 4: Chọn hành động nghiệp vụ

- Merge.
- Giữ độc lập.
- Pause.
- Expire.
- Remove.
- Reject.

### Bước 5: Chọn hành động URL

- 301 redirect.
- Canonical.
- Noindex.
- 404/410.
- Giữ indexable.

### Bước 6: Đồng bộ hệ thống

Cập nhật:

- Listing database.
- URL routing.
- Structured data.
- Sitemap.
- Internal links.
- Search feed.
- Cache/CDN.
- Search index nội bộ.
- Analytics event nếu cần.

### Bước 7: Kiểm tra sau xử lý

- URL chính trả 200 và đúng nội dung.
- URL cũ trả redirect hoặc status phù hợp.
- Canonical được render đúng.
- Sitemap không còn URL sai.
- Không có CTA hoặc schema lỗi.
- Không tạo lại duplicate.

## 27. Ví dụ thực hành: hai tin cùng một căn hộ

Các dữ kiện dưới đây là giả định để minh họa.

### Dữ liệu

| Trường | Tin A | Tin B |
|---|---|---|
| Listing ID | L-1001 | L-2098 |
| Entity ID | P-501 | P-501 |
| Địa chỉ | Cùng căn hộ | Cùng căn hộ |
| Diện tích | 72 m² | 72 m² |
| Giá | 3,2 tỷ | 3,2 tỷ |
| Người đăng | Cùng môi giới | Cùng môi giới |
| Nội dung | Giống 95% | Giống 95% |
| URL | /tin/a | /tin/b |
| Trạng thái | Active | Active |

### Nhận định

Các trường chính cho thấy hai bản ghi có khả năng là cùng một offer được tạo trùng. Cần kiểm tra thêm quyền đăng và lịch sử giao dịch trước khi hợp nhất.

### Quyết định

- Chọn Tin A làm primary vì URL ổn định và dữ liệu đầy đủ hơn.
- Hợp nhất thông tin cần thiết từ Tin B vào Tin A.
- Ghi merged_into = L-1001 cho Tin B.
- Redirect 301 /tin/b sang /tin/a.
- Cập nhật internal links và sitemap.
- Kiểm tra canonical, structured data và response.

Không dùng ví dụ này làm quy tắc hợp nhất hai môi giới độc lập cùng đăng một căn hộ với các điều kiện khác nhau.

## 28. Ví dụ thực hành: tin đã bán nhưng còn giá trị tham khảo

### Tình huống

Một trang tin xe đã bán có:

- Thông số xe đầy đủ.
- Hình ảnh được phép lưu trữ.
- Lịch sử bảo dưỡng.
- Backlink từ bài đánh giá.
- Nhiều impressions từ truy vấn model xe.

### Phân tích

Tin không còn khả dụng để mua, nhưng trang có giá trị tham khảo và đáp ứng nhu cầu thông tin.

### Quyết định

- Giữ URL trả 200.
- Hiển thị rõ “Đã bán”.
- Gỡ nút liên hệ mua xe.
- Không trình bày giá cũ như giá đang bán.
- Đề xuất xe cùng model đang hoạt động.
- Cập nhật structured data để không thể hiện offer còn khả dụng.
- Giữ indexable nếu trang còn đáp ứng nhu cầu tìm kiếm và tuân thủ chính sách.

Nếu nội dung không còn hữu ích hoặc có yêu cầu gỡ hợp lệ, cần đánh giá noindex hoặc xóa thay vì giữ mọi trang đã bán vô thời hạn.

## 29. Ví dụ thực hành: tin tuyển dụng hết hạn

### Tình huống

Một tin tuyển dụng đã tuyển đủ người nhưng URL vẫn trả 200, nút Apply còn hoạt động và JobPosting markup vẫn hiển thị.

### Vấn đề

Người tìm việc có thể gửi hồ sơ vào một vị trí không còn tuyển. Structured data cũng không phản ánh trạng thái thực.

### Hành động

- Xác nhận tuyển dụng đã đóng.
- Chọn giữ trang lưu trữ hoặc gỡ trang theo chính sách.
- Nếu giữ trang, hiển thị rõ đã tuyển đủ và bỏ CTA ứng tuyển.
- Đặt validThrough trong quá khứ hoặc gỡ JobPosting markup.
- Nếu gỡ hoàn toàn, trả 404/410.
- Dùng Indexing API theo hướng dẫn dành cho job posting.
- Cập nhật sitemap và internal links.

Không giữ JobPosting như một vị trí đang tuyển khi công việc đã đóng.

## 30. Ví dụ thực hành: nhiều URL do bộ lọc

Một danh mục tin có các URL:

~~~text
/tin-cho-thue
/tin-cho-thue?sort=price_asc
/tin-cho-thue?sort=price_desc
/tin-cho-thue?city=ha-noi
/tin-cho-thue?city=ha-noi&bedrooms=2
/tin-cho-thue?city=ha-noi&bedrooms=2&sort=price_asc
~~~

### Phân tích

- Hai URL sort chỉ thay đổi thứ tự, không tạo nội dung chủ đề riêng.
- URL city có thể đáp ứng nhu cầu địa phương rõ.
- URL city + bedrooms có thể có giá trị nếu đủ tin và nội dung hữu ích.
- URL kết hợp thêm sort không cần một trang indexable riêng.

### Hướng xử lý

- Chuẩn hóa URL và thứ tự tham số.
- Xác định landing page địa phương có giá trị.
- Canonical các biến thể tương đương về URL đại diện nếu phù hợp.
- Hạn chế index các tổ hợp lọc không có giá trị độc lập.
- Duy trì khả năng dùng bộ lọc cho người dùng.
- Không tạo canonical từ mọi filter URL về category nếu nội dung và mục đích khác nhau đáng kể.

## 31. KPI cho quản lý vòng đời tin đăng

Không nên chỉ đo tổng số URL được index. Cần theo dõi chất lượng và tính chính xác của dữ liệu.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Lifecycle | Active listing validity rate | Tỷ lệ tin đang Active thực sự còn khả dụng |
| Lifecycle | Expiration processing time | Thời gian từ lúc hết hạn đến khi trạng thái được cập nhật |
| Duplicate | Duplicate candidate rate | Tỷ lệ bản ghi được phát hiện là ứng viên trùng |
| Duplicate | Confirmed duplicate rate | Tỷ lệ ứng viên được xác nhận trùng |
| Duplicate | False merge rate | Tỷ lệ hợp nhất nhầm |
| URL quality | Canonical consistency | Tỷ lệ URL có canonical đúng theo quy tắc |
| Indexing | Indexable active coverage | Tỷ lệ tin Active đủ điều kiện và được index |
| Indexing | Expired listing indexed count | Số tin hết hạn vẫn xuất hiện không phù hợp |
| Technical | Soft 404 rate | Tỷ lệ URL trả nội dung không tồn tại nhưng status gây hiểu nhầm |
| Sitemap | Sitemap validity | Tỷ lệ URL sitemap là canonical/indexable/200 |
| User experience | Contact/apply success | Tỷ lệ hành động liên hệ/ứng tuyển thành công |
| SEO | Organic clicks and conversions | Hiệu suất tìm kiếm và kết quả kinh doanh |

### Cách diễn giải

- Tỷ lệ duplicate candidate cao có thể do nguồn dữ liệu hoặc logic tạo tin.
- False merge rate cần được giữ rất thấp vì gây mất dữ liệu và quyền lợi người đăng.
- Expired listing indexed count phải được phân loại: trang lưu trữ có chủ đích có thể vẫn hợp lệ.
- Indexable active coverage không đồng nghĩa mọi tin phải được index; trang mỏng hoặc ít giá trị có thể không nên index.

## 32. Giám sát sau khi hợp nhất hoặc hết hạn

Sau hành động, cần xác minh cả kỹ thuật lẫn trải nghiệm.

### Kiểm tra URL chính

- Trả HTTP 200.
- Nội dung đầy đủ và chính xác.
- Canonical đúng.
- Không có noindex ngoài ý muốn.
- Structured data hợp lệ.
- Có internal links phù hợp.
- Có trong sitemap nếu indexable.

### Kiểm tra URL cũ

- 301 đến URL thay thế tương đương, hoặc
- Canonical đúng nếu URL vẫn phục vụ, hoặc
- 404/410 nếu nội dung đã bị gỡ, hoặc
- Noindex nếu trang còn tồn tại nhưng không cần xuất hiện trong Search.

### Kiểm tra Search Console

- URL Inspection.
- Page indexing report.
- Sitemap report.
- Rich Results report nếu có.
- Performance report theo URL/cohort.
- Crawl stats khi cần.

Không kỳ vọng URL cũ biến mất ngay sau deploy. Google cần crawl và xử lý tín hiệu mới. Không gửi request indexing lặp lại cho mọi URL để cố ép kết quả.

## 33. Những sai lầm thường gặp

- **Hợp nhất chỉ vì title giống nhau:** có thể xóa nhầm offer độc lập.
- **Dùng một ID cho entity và listing:** mất khả năng phân biệt nhiều người bán.
- **Xóa tin hết hạn ngay lập tức:** bỏ mất trang lưu trữ còn giá trị.
- **Giữ tin hết hạn như đang hoạt động:** gây hiểu nhầm và sai structured data.
- **Redirect mọi tin cũ về homepage:** dễ tạo soft 404 và trải nghiệm kém.
- **Dùng canonical cho nội dung không tương đương:** tín hiệu canonical không phù hợp.
- **Dùng noindex thay canonical:** loại trang khỏi Search thay vì hợp nhất URL.
- **Chặn robots trước khi Google đọc noindex:** crawler không thấy chỉ thị.
- **Để URL 404 trong sitemap:** sitemap không còn phản ánh URL mong muốn.
- **Đổi ngày đăng khi gia hạn:** tạo tín hiệu mới giả.
- **Giữ JobPosting sau khi tuyển đủ:** dữ liệu có cấu trúc không phản ánh trạng thái.
- **Index mọi tổ hợp filter:** tạo nhiều URL ít giá trị.
- **Xóa lịch sử khi merge:** không thể audit hoặc phục hồi.
- **Tự động merge không có review:** tăng rủi ro false positive.
- **Không đồng bộ cache và feed:** tin cũ vẫn xuất hiện trong danh sách.
- **Chỉ kiểm tra HTTP status:** bỏ qua nội dung render, canonical và schema.
- **Coi số URL index càng nhiều càng tốt:** ưu tiên số lượng thay vì chất lượng.
- **Không theo dõi false merge:** gây thiệt hại cho người đăng và người tìm tin.

## 34. Checklist nghiệm thu vòng đời tin đăng

### Mô hình dữ liệu

- Có listing_id ổn định.
- Phân biệt entity_id và listing_id.
- Có trạng thái nghiệp vụ rõ.
- Có thời điểm tạo, xuất bản, hết hạn và hoàn tất.
- Có lịch sử chuyển trạng thái.
- Có lý do và người thực hiện.
- Có trường merged_into khi hợp nhất.

### Phát hiện trùng

- Có quy tắc chuẩn hóa.
- Có nhiều tín hiệu so khớp.
- Có duplicate cluster.
- Đã kiểm tra thuộc tính khác biệt.
- Đã phân biệt cùng entity với cùng offer.
- Có review trước khi merge.
- Có log và khả năng undo.

### Quyết định URL

- Đã xác định URL chính.
- Redirect chỉ đến nội dung thay thế tương đương.
- Canonical chỉ dùng cho URL tương tự.
- Noindex cho trang cần giữ nhưng không cần Search.
- 404/410 cho nội dung đã gỡ và không có thay thế.
- Không redirect hàng loạt về homepage.
- Không kết hợp chỉ thị mâu thuẫn.

### Hết hạn và gia hạn

- Expiration job hoạt động.
- Múi giờ được xác định.
- Tin hết hạn không còn CTA sai.
- Structured data phản ánh đúng.
- Gia hạn có xác minh.
- Không đổi ngày đăng giả tạo.
- Tin có thể mở lại dùng đúng URL khi phù hợp.

### Đồng bộ SEO

- Sitemap chỉ chứa URL phù hợp.
- Internal links được cập nhật.
- Canonical và robots đúng.
- Filter URL được kiểm soát.
- Structured data được kiểm tra.
- URL Inspection và báo cáo Search Console được theo dõi.

### Vận hành

- Có owner.
- Có SLA xử lý tin hết hạn.
- Có incident log.
- Có duplicate review queue.
- Có KPI false merge.
- Có quy trình khiếu nại/khôi phục.
- Có audit định kỳ.

## 35. Quy trình tổng thể

~~~mermaid
flowchart TD
    A["Tin được tạo hoặc thay đổi"] --> B["Xác thực entity, listing và trạng thái"]
    B --> C["Kiểm tra duplicate candidates"]
    C --> D{"Có cùng listing/offer?"}
    D -->|Không| E["Giữ tin độc lập"]
    D -->|Có| F["Chọn primary và merge dữ liệu"]
    F --> G["Redirect hoặc canonical theo nhu cầu URL"]
    E --> H{"Tin còn hoạt động?"}
    G --> H
    H -->|Có| I["Giữ trang active, index nếu đủ điều kiện"]
    H -->|Tạm dừng| J["Giữ trạng thái và CTA phù hợp"]
    H -->|Đã hết hạn| K{"Còn giá trị cho người dùng?"}
    K -->|Có| L["Giữ archive, cập nhật schema và quyết định noindex/index"]
    K -->|Không| M["Gỡ trang, trả 404/410"]
    I --> N["Đồng bộ sitemap, internal links và feed"]
    J --> N
    L --> N
    M --> N
    N --> O["Kiểm tra URL, canonical, status và structured data"]
    O --> P["Theo dõi index, traffic, conversion và duplicate rate"]
~~~

## 36. Nguồn tham khảo chính thức

- Google Search Central – [How to specify a canonical URL with rel=canonical and other methods](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): chọn URL đại diện, redirect, canonical và sitemap.
- Google Search Central – [Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing): cách dùng meta robots và X-Robots-Tag, yêu cầu crawler phải truy cập được trang.
- Google Search Central – [Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): xử lý 404, 410, redirect và soft 404.
- Google Search Central – [Job posting structured data](https://developers.google.com/search/docs/appearance/structured-data/job-posting): xử lý tin tuyển dụng hết hạn, validThrough, 404/410, JobPosting markup và Indexing API.
- Google Search Central – [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): lựa chọn URL và quản lý sitemap.
- Google Search Central – [Structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): bảo đảm structured data phù hợp nội dung hiển thị và chính sách.

## Kết luận

Quản lý vòng đời tin đăng cần bắt đầu bằng mô hình trạng thái nghiệp vụ rõ ràng và định danh chính xác đối tượng được đăng. Trước khi xử lý duplicate, phải phân biệt cùng entity với cùng offer; hai listing có tiêu đề giống nhau vẫn có thể là hai đề nghị độc lập.

Sau khi xác nhận trùng, chọn bản chính và quyết định hợp nhất nội dung cùng URL bằng redirect hoặc canonical phù hợp. Với tin hết hạn, đánh giá trang còn giá trị cho người dùng hay không: giữ trang lưu trữ khi hữu ích, dùng noindex khi cần giữ trang nhưng không muốn xuất hiện trong Search, hoặc trả 404/410 khi nội dung đã bị gỡ và không có thay thế tương đương.

Mọi thay đổi phải được đồng bộ với structured data, sitemap, internal links, feed và hệ thống trạng thái. Theo dõi false merge, tin hết hạn, canonical, index coverage và chuyển đổi để bảo đảm quy trình vừa duy trì chất lượng tìm kiếm vừa bảo vệ trải nghiệm của người đăng và người tìm tin.
