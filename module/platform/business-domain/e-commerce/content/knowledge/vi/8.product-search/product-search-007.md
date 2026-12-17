# Phân biệt kết quả tự nhiên, nội dung tài trợ và gợi ý mua thêm

> **Trọng tâm:** Phân biệt vai trò của kết quả tìm, tác động trả phí lên vị trí và quan hệ mua thêm trên từng lần xuất hiện. **Nguyên tắc cốt lõi:** Tài trợ không thay thế điều kiện khớp, bằng chứng tương thích hoặc lựa chọn của khách; nguồn đề xuất không được làm đổi quyền giữ hàng và tiền thực trả.

## Mục tiêu học tập

- Phân loại một lần xuất hiện theo hai trục vai trò đề xuất và tác động tài trợ, kể cả trường hợp đồng thời mua thêm và tài trợ.
- Thiết kế điều kiện đủ, giới hạn vị trí, loại trùng và nhãn cho từng vùng mà không làm sai bộ lọc hoặc lộ hàng bị hạn chế.
- Kiểm chứng quan hệ bổ sung trên đúng biến thể điểm neo và xử lý kết quả cũ khi khách đổi ngữ cảnh.
- Tính tổng giỏ, phân bổ ưu đãi và khoản hoàn từng dòng mà không dùng nguồn quảng cáo thay cho lịch sử giao dịch.
- Viết tiêu chí nghiệm thu cho chiếc cuối, yêu cầu gửi lại, công bố tài trợ và đo lường không nhân đôi.

Khách tìm “bình giữ nhiệt 500 ml dưới 300.000 đồng” cần nhận ra sản phẩm nào khớp nhu cầu, sản phẩm nào được trả tiền để xuất hiện và đề xuất nào chỉ có ích nếu mua cùng món đã chọn. Ba nhóm có thể dùng cùng một ảnh, cùng một giá và cùng nút thêm giỏ, nhưng không có cùng ý nghĩa. Nếu đặc tả chỉ có một danh sách `products`, đội phát triển dễ trộn tiền tài trợ với độ phù hợp, còn khách có thể hiểu một phụ kiện được đề xuất là vật bắt buộc để hoàn tất đơn.

Bài học tập trung vào việc xác định nguồn xuất hiện, điều kiện đủ để được đề xuất, cách trình bày và hậu quả giao dịch của từng nhóm. Không cần thiết kế thuật toán đấu giá quảng cáo hay học máy. Đầu ra cần đạt là bộ quy tắc nghiệp vụ mà nhóm tìm kiếm, kinh doanh, vận hành danh mục và kiểm thử cùng đọc được.

## 1. Ba nhóm khác nhau ở câu hỏi chúng trả lời

### 1.1. Kết quả tự nhiên: sản phẩm nào khớp nhu cầu tìm?

Kết quả tự nhiên là tập sản phẩm được chọn và sắp theo chính sách tìm kiếm thông thường, không được mua vị trí trong chính lần hiển thị đó. “Tự nhiên” không có nghĩa thứ tự hoàn toàn khách quan hoặc không phục vụ mục tiêu kinh doanh. Cửa hàng vẫn có thể sắp theo mức khớp, giá, khả dụng, độ mới hoặc chính sách bán đã công bố. Điểm cần chốt là một khoản tài trợ cụ thể có mua quyền chen vào hay thay đổi thứ tự của mục đang được gắn nhãn tự nhiên hay không.

Với truy vấn có bộ lọc cứng, sản phẩm được coi là khớp phải thỏa các điều kiện ấy trên đúng biến thể. Không được ghép giá rẻ của biến thể 350 ml với dung tích 500 ml của biến thể khác để tạo ra một kết quả tưởng như phù hợp.

### 1.2. Nội dung tài trợ: ai trả tiền để mục này có cơ hội được thấy?

Nội dung tài trợ là sản phẩm hoặc nội dung có việc xuất hiện/vị trí chịu tác động của một thỏa thuận trả tiền trong ngữ cảnh đang xét. Nó vẫn có thể rất phù hợp với truy vấn. Sự phù hợp không xóa đi nguồn tài trợ; ngược lại, tài trợ không tự cấp quyền vượt mọi điều kiện tìm kiếm, công bố hay mua hàng.

BA cần phân biệt **đủ điều kiện tham gia vị trí tài trợ**, **được chọn cho vị trí** và **đã hiển thị cho khách**. Một chiến dịch đang hoạt động chưa chắc được xuất hiện trong mọi lượt tìm. Bài này không quyết định mô hình tính phí; nếu hệ thống có tính phí, định nghĩa “hiển thị đủ điều kiện ghi nhận” và xử lý sự kiện gửi lại phải do chính sách chiến dịch quy định riêng.

### 1.3. Gợi ý mua thêm: món nào có ích bên cạnh ngữ cảnh hiện có?

Gợi ý mua thêm giúp khách cân nhắc một món khác dựa trên sản phẩm đang xem, biến thể đã chọn hoặc giỏ hiện tại. Ví dụ: túi đựng vừa bình 500 ml, ống hút tương thích hoặc viên vệ sinh phù hợp vật liệu. Một gợi ý tốt giải thích được mối quan hệ, không chỉ có xác suất được nhấp cao.

Cần tách món **bổ sung**, món **thay thế** và món **nâng cấp**. Đề xuất bình 750 ml khi khách đang xem bình 500 ml là phương án thay thế/nâng cấp, không phải phụ kiện nên mua đồng thời. Nếu giới thiệu một sản phẩm thay thế như món mua thêm, khách có thể mua hai món không cần thiết hoặc tưởng lựa chọn ban đầu thiếu bộ phận.

| Đặc điểm | Tự nhiên | Tài trợ | Mua thêm |
|---|---|---|---|
| Căn cứ chính của việc xuất hiện | Nhu cầu tìm và chính sách tìm kiếm | Cơ hội hiển thị có tác động trả tiền, trong tập được phép | Quan hệ với sản phẩm/biến thể/giỏ làm điểm neo |
| Ngữ cảnh tối thiểu | Truy vấn, bộ lọc, kênh, quyền công bố | Ngữ cảnh tìm và điều kiện chiến dịch/vị trí | Điểm neo cụ thể và điều kiện quan hệ |
| Khách cần nhận biết gì? | Vì sao mục khớp hoặc được xếp tại đây | Đây là mục tài trợ, tách khỏi đánh giá khớp tự nhiên | Mua riêng có chủ đích; lý do và giới hạn tương thích |
| Có tự làm thay đổi giỏ không? | Không | Không | Không |
| Có bảo đảm giữ tồn/giá không? | Không | Không | Không |

## 2. Không ép ba khái niệm thành một trường loại duy nhất

Một phụ kiện được đề xuất trong giỏ có thể đồng thời được nhà bán trả tiền để ưu tiên vị trí. Nếu mô hình buộc chọn duy nhất `SPONSORED` hoặc `CROSS_SELL`, việc chọn vế sau có thể làm mất nhãn tài trợ; chọn vế trước lại mất lý do tương thích. Nên mô tả ít nhất hai trục độc lập:

- **Cách chọn và vai trò:** khớp truy vấn, bổ sung, thay thế hoặc nâng cấp; điểm neo nào tạo ra lựa chọn.
- **Tác động thương mại lên vị trí:** không có tài trợ trong lần xuất hiện này, hoặc có tài trợ kèm tham chiếu chiến dịch và cách công bố tương ứng.

Một sản phẩm không mang “bản chất tài trợ” vĩnh viễn. Cùng SKU có thể xuất hiện tự nhiên hôm nay và trong một vị trí tài trợ ngày mai. Ngay trong một trang, SKU ấy có thể đủ điều kiện cho cả hai tập ứng viên. Hệ thống phải quyết định biểu diễn và đo lường từng lần xuất hiện, không ghi một cờ toàn cục rồi dùng cho mọi kênh.

Bộ thông tin nghiệp vụ cho **một lần đề xuất** có thể gồm:

| Nhóm thông tin | Nội dung phải giải thích được |
|---|---|
| Định danh | Mã lần đề xuất; sản phẩm, biến thể hoặc tập biến thể làm bằng chứng |
| Điểm đặt | Trang kết quả tìm, chi tiết sản phẩm, giỏ; vùng/vị trí cụ thể |
| Ngữ cảnh | Truy vấn và bộ lọc đã áp dụng; điểm neo là SKU hoặc dòng giỏ; kênh và nơi nhận nếu có |
| Nguồn lựa chọn | Tìm kiếm thường, quy tắc tương thích, tập hợp bộ sản phẩm hoặc nguồn khác đã thống nhất |
| Vai trò đề xuất | Khớp truy vấn, bổ sung, thay thế hay nâng cấp |
| Tài trợ | Có/không trong lần xuất hiện; tham chiếu chiến dịch nếu có; nhãn cần công bố |
| Căn cứ hiển thị | Các điều kiện cứng đã đạt, thuộc tính còn chưa xác định, lý do ngắn gọn được phép công bố |
| Dữ liệu bán | Biến thể làm căn cứ giá/khả dụng; thời điểm hoặc phiên bản đánh giá |
| Chính sách | Phiên bản điều kiện công bố, phối trộn, loại trùng và cách giải thích |

Không nhất thiết đưa mọi trường lên thẻ sản phẩm. Tuy nhiên, nếu chỉ lưu SKU và vị trí thì khi kiểm thử khó biết đây là lỗi khớp, lỗi chiến dịch hay lỗi phối trộn. Dữ liệu nội bộ cũng không có nghĩa tất cả được công khai; lý do giải thích cho khách không nên lộ thông tin hạn chế hoặc suy đoán nhạy cảm về họ.

## 3. Đặt điều kiện bắt buộc trước quyền cạnh tranh vị trí

### 3.1. Tách quyền công bố, độ phù hợp và quyền mua

Ba lớp kiểm tra không thay thế nhau:

1. **Được phép công bố:** sản phẩm, nhà bán, kênh và nội dung có được xuất hiện trước đối tượng hiện tại không? Nếu không, phải loại cả thẻ, gợi ý và số đếm có thể làm lộ mặt hàng.
2. **Đúng ngữ cảnh:** mục có thỏa điều kiện tìm hay quan hệ bổ sung đang được tuyên bố không? Điều kiện chưa biết không được biến thành “đạt”.
3. **Được phép giao dịch lúc khách hành động:** khi thêm giỏ/chốt đơn phải kiểm lại tồn, giá, quyền ưu đãi và các điều kiện mua có liên quan.

Một hệ thống có thể cho phép hiển thị hàng hết tồn kèm trạng thái rõ ràng, hoặc chỉ hiển thị hàng còn mua được. Phải chốt lựa chọn theo từng vùng. Không tự suy từ việc chiến dịch còn tiền rằng hàng đang ngừng bán được quyền nhận đơn.

### 3.2. Phạm vi ví dụ trong bài

Để kiểm chứng nhất quán, các ví dụ sau dùng chính sách cửa hàng Mộc như sau:

- Vùng kết quả tìm và vị trí tài trợ trong kết quả cùng phải thỏa truy vấn và bộ lọc cứng. Không có ngoại lệ chen mục “gần giống” vào tập khớp.
- Chỉ biến thể công bố, được mở bán và có lượng khả dụng lớn hơn không tại lần đánh giá mới được chọn vào ba vùng đang xét. Đây là chính sách ví dụ, không phải quy tắc chung của mọi cửa hàng.
- Hàng hết tồn sau hiển thị có thể còn nằm trên trang cũ; giao dịch vẫn phải kiểm lại. Không coi bộ lọc trước đó là lời hứa giữ hàng.
- Gợi ý bổ sung phải có bằng chứng tương thích với đúng SKU điểm neo. Chưa chọn biến thể và không chứng minh được tương thích cho mọi lựa chọn thì yêu cầu chọn biến thể trước hoặc chỉ đưa gợi ý ở mức có điều kiện, không gọi là đã tương thích.
- Mục tài trợ có nhãn rõ tại chính lần xuất hiện, kể cả trong vùng mua thêm. Không dùng nhãn “được đề xuất” để thay thế nhãn tài trợ.
- Không thêm giỏ mặc định, không chọn sẵn trả phí và không trình bày mua thêm là điều kiện để mua món chính nếu chính sách sản phẩm không có quan hệ bắt buộc đó.

Nếu cửa hàng muốn có vùng khám phá ngoài bộ lọc, đặc tả phải coi đó là một vùng khác, nói rõ điều kiện nào đã được nới và không gọi các mục ấy là kết quả thỏa bộ lọc. Không được âm thầm chuyển một vị trí quảng cáo không khớp thành “khám phá” chỉ để tránh kiểm tra.

## 4. Quy tắc xếp, phối trộn và xử lý trùng

### 4.1. Tạo các tập ứng viên riêng trước khi phối trộn

Có thể mô tả luồng nghiệp vụ theo bốn bước: hiểu ngữ cảnh; lọc điều kiện bắt buộc; chọn/sắp ứng viên trong từng nguồn; phối trộn theo chính sách vị trí. Cách triển khai kỹ thuật có thể khác nhưng đầu ra phải giải thích được bằng các bước ấy.

Tiền tài trợ chỉ tác động trong lớp mà chính sách cho phép. Nếu cùng tiền đó âm thầm thay đổi thứ tự vùng được gọi là tự nhiên, định nghĩa tự nhiên trong tài liệu không còn đúng. BA cần hỏi cụ thể “khoản chi nào có quyền thay thứ tự vùng nào”, không chấp nhận câu trả lời chung “hệ thống tự tối ưu”.

```mermaid
flowchart TD
    A["Nhận truy vấn, bộ lọc và điểm neo"] --> B["Lọc quyền công bố và điều kiện cứng"]
    B --> C["Tập khớp tự nhiên"]
    B --> D["Tập đủ điều kiện tài trợ"]
    B --> E["Tập quan hệ mua thêm đã kiểm chứng"]
    C --> F["Phối trộn theo vùng, giới hạn và loại trùng"]
    D --> F
    E --> F
    F --> G["Gắn nhãn nguồn và lý do đúng từng mục"]
    G --> H["Khách tự chọn sản phẩm, biến thể, số lượng"]
    H --> I["Kiểm tra lại điều kiện giao dịch"]
    I --> J["Xác nhận giỏ hoặc báo thay đổi cần quyết định"]
```

Sơ đồ không có bước “không đủ điều kiện nhưng chiến dịch trả cao thì vẫn hiển thị”. Không đủ dữ kiện tương thích cũng không tạo ra một đường tắt sang tập mua thêm đã kiểm chứng.

### 4.2. Một chính sách phối trộn mẫu có thể kiểm thử

Với vùng tìm kiếm của Mộc, cấu hình ví dụ là tối đa một thẻ tài trợ trước danh sách tự nhiên, và chỉ có khi tồn tại ứng viên đủ điều kiện. Các mục tự nhiên giữ thứ tự tương đối theo bộ sắp xếp đã chọn. Phân trang tính trên các sản phẩm duy nhất của tập tự nhiên; vị trí tài trợ có chỉ tiêu hiển thị riêng, không làm nhảy hoặc mất sản phẩm khi chuyển trang.

Nếu SKU đã được chọn cho thẻ tài trợ đầu trang và cũng có trong tự nhiên, Mộc áp dụng **hiển thị một lần trên cùng trang**, giữ lần tài trợ có nhãn và loại bản tự nhiên trùng khỏi vùng hiển thị của trang ấy. Chỗ trống trong danh sách tự nhiên được bù bằng ứng viên tự nhiên kế tiếp chưa hiển thị. Quy tắc phân trang phải ghi nhận các SKU đã dùng để không đưa lại SKU bị bù nhầm ở trang sau. Đây là một lựa chọn thiết kế mẫu; nếu hệ thống giữ cả hai lần thì phải nêu rõ cách công bố, giới hạn lặp và cách đo hai lần xuất hiện.

Với vùng mua thêm trong giỏ, tối đa hai SKU bổ sung khác nhau; không lấy lại đúng SKU đã có đủ số lượng trong giỏ theo chính sách đề xuất. Không mặc định việc khách mua bình nghĩa là họ muốn thêm một bình nữa. Nếu đề xuất tăng số lượng là nghiệp vụ thực sự, đặt nó thành kiểu gợi ý riêng và ghi rõ lý do.

### 4.3. Trùng sản phẩm không luôn trùng biến thể

Cần chọn khóa loại trùng theo cách trình bày. Nếu mỗi thẻ đại diện một sản phẩm và khách chọn biến thể trong thẻ, hai thẻ cùng sản phẩm thường là trùng ở mức ấy. Nếu danh sách chủ đích hiển thị từng SKU, không được loại tất cả biến thể vì cùng sản phẩm cha; nhưng vẫn không dùng SKU không khớp để bù vào vị trí vừa trống.

Khi đổi bộ lọc, thứ tự sắp hoặc điểm neo, tập loại trùng phải được tính trong ngữ cảnh mới. Không dùng dấu “đã thấy trước” ở một truy vấn khác để khiến sản phẩm hợp lệ biến mất vĩnh viễn.

## 5. Nhãn và lời giải thích là một phần của hợp đồng kết quả

### 5.1. Nói rõ nguồn, không hứa quá dữ liệu

Thẻ tài trợ cần được nhận ra ngay trong vùng nó xuất hiện và trên các kích thước màn hình được hỗ trợ. BA đặc tả nội dung nhãn, vị trí tương đối, hành vi khi cuộn và cách biểu đạt với công nghệ hỗ trợ; không chỉ nói “designer tự gắn”. Bài này không kết luận thuật ngữ nào đáp ứng mọi quy định pháp lý. Đội sản phẩm cần xác nhận nội dung cuối theo chính sách công bố và yêu cầu áp dụng cho thị trường.

Lý do “phù hợp bình Mộc 500 ml, mã B500” có thể kiểm chứng hơn “dành riêng cho bạn”. Nếu chỉ dựa vào mã bình đang trong giỏ, không cần nói hệ thống biết sở thích hay nhu cầu cá nhân của khách. Một đề xuất trả phí vẫn có thể có lý do tương thích thật, nhưng phải hiển thị cả tài trợ và lý do, không dùng lý do thật để che nguồn trả phí.

| Tình huống | Thông điệp phù hợp với dữ kiện mẫu | Cách nói dễ gây hiểu sai |
|---|---|---|
| SKU thỏa tìm và trả tiền cho vị trí | “Tài trợ”; vẫn ghi dung tích và giá đúng SKU | “Kết quả tốt nhất” chỉ vì trả nhiều tiền |
| Túi vừa SKU B500 | “Túi đựng tương thích bình B500; mua riêng” | “Bắt buộc có để hoàn tất đơn bình” khi không có quy tắc ấy |
| Chưa chọn cỡ bình | “Chọn dung tích để xem phụ kiện phù hợp” | “Vừa mọi bình” khi chỉ biết tên sản phẩm cha |
| Món thay thế dung tích lớn hơn | “Phương án 750 ml, không thỏa bộ lọc 500 ml hiện tại” trong vùng riêng được phép | Trộn vào kết quả khớp và giữ nhãn 500 ml |
| Gợi ý hết tồn sau hiển thị | “Món này hiện không còn đủ số lượng; giỏ chưa được thay đổi” | “Đã thêm” rồi tự thay bằng SKU khác |

### 5.2. Nhãn không phải chỉ là màu hoặc biểu tượng

Không chỉ dùng khác biệt màu nền để phân biệt tài trợ và tự nhiên. Nội dung phải còn hiểu được khi ảnh chưa tải, màn hình nhỏ hoặc khách dùng phương thức truy cập không dựa trên màu. Tương tự, giải thích ưu đãi chỉ bằng giá gạch ngang mà không có điều kiện khiến khách tưởng bấm thêm là được giá ấy.

Không nhất thiết công bố điểm xếp hạng hay mức chi của chiến dịch. Khách cần hiểu đây là tài trợ và sản phẩm liên quan thế nào; đội vận hành cần bằng chứng đủ để giải trình quy tắc, không phải phơi bày toàn bộ thông tin thương mại lên thẻ.

## 6. Gợi ý mua thêm chỉ trở thành giao dịch sau lựa chọn của khách

### 6.1. Bấm vào thẻ khác với chấp nhận tăng tổng tiền

Mở chi tiết, chọn biến thể, thêm giỏ và xác nhận đơn là các hành động khác nhau. Đặc tả cần nêu nút đang làm gì và trạng thái phản hồi nào chứng minh việc ấy đã xảy ra. Với sản phẩm có lựa chọn bắt buộc, nút “Thêm” không được tự chọn một cỡ vừa dự đoán mà không cho khách biết.

Một gợi ý phải có số lượng, biến thể và giá áp dụng. Nếu lượng trong giỏ đã thay đổi, không tiếp tục tính ưu đãi từ ảnh chụp giỏ lúc tải trang. Phí giao có thể đổi khi thêm một nhà bán hoặc nhóm giao mới; chỉ được gọi là “tổng mới” sau khi phần phụ thuộc ấy đã được xác định, hoặc phải nói rõ phần còn là ước tính.

### 6.2. Quyền dùng ưu đãi không đến từ nguồn đề xuất

“Tài trợ”, “mua thêm” và “giá ưu đãi” là ba khái niệm độc lập. Một chiến dịch tài trợ không tự làm phát sinh mã giảm cho khách. Một phụ kiện nằm trong vùng mua thêm không tự đủ điều kiện hưởng giá combo nếu thiếu SKU, số lượng hoặc điều kiện của chương trình.

Ví dụ Mộc có mã giảm đơn 30.000 đồng cho giỏ tiền hàng từ 300.000 đồng, gồm cả bình và túi. Nếu chỉ mua bình 240.000 đồng thì chưa đạt ngưỡng. Thêm túi 60.000 đồng sau lựa chọn của khách làm giỏ đạt 300.000 đồng và đủ quyền dùng mã trong ca mẫu. Không được hiển thị giá bình 216.000 đồng ngay trong kết quả tìm như một giá chắc chắn cho người chưa có giỏ đủ điều kiện.

Nếu muốn nêu lợi ích dự kiến, có thể diễn đạt “giảm 30.000 đồng khi giỏ đủ 300.000 đồng và dùng mã hợp lệ”, kèm điều kiện còn thiếu. Không tự thêm túi để giúp khách đạt ngưỡng, cũng không giấu tổng chi tăng thêm phía sau số tiền được giảm.

### 6.3. Đề xuất cũ không bảo đảm chiếc cuối

Tại lúc giỏ hiển thị gợi ý túi T500, lượng khả dụng có thể bằng một. Hai người cùng bấm thêm không được cùng tạo quyền giữ chiếc ấy. Chính sách của Mộc trong bài là **thêm giỏ chưa giữ tồn**; lúc chấp nhận đơn mới quyết định giữ số lượng. Do đó hai giỏ đều có thể lưu túi, nhưng chỉ một yêu cầu chấp nhận đơn nhận được quyền giữ khi cùng tranh chiếc cuối. Bên không giữ được phải nhận kết quả chưa chấp nhận phần bị ảnh hưởng và phương án được phép, không âm thầm đổi sang T750.

Gửi lại cùng yêu cầu đặt hàng với cùng mã và cùng nội dung phải nhận cùng kết quả đã quyết định, không thêm dòng, nhân đôi giữ tồn hoặc thu tiền. Cùng mã nhưng thay SKU/số lượng là xung đột nội dung cần xử lý rõ, không được xem phần thay đổi là yêu cầu mới đã được đồng ý.

## 7. Sản phẩm mẫu: từ tìm bình đến mua thêm và hoàn một phần

### 7.1. Dữ liệu đầu vào

Cửa hàng Mộc nhận truy vấn “bình giữ nhiệt 500 ml”, lọc tiền hàng không quá 250.000 đồng, chỉ mặt hàng đang được bán. Địa chỉ của khách nằm trong vùng phục vụ; trong tình huống này không có phí giao, thuế tách riêng, điểm thưởng hoặc tiền từ nguồn khác. Giá dưới đây đã là giá tiền hàng dùng để tính giỏ.

| SKU | Sản phẩm và thuộc tính | Giá | Khả dụng tại đánh giá | Tài trợ | Quan hệ được biết |
|---|---|---:|---:|---|---|
| B500 | Bình Mộc 500 ml | 240.000đ | 10 | Không | Điểm neo cho túi T500 |
| C500 | Bình Cỏ 500 ml | 245.000đ | 5 | Chiến dịch SC đang hợp lệ | Không có phụ kiện được xác nhận trong bộ dữ liệu |
| L750 | Bình Lá 750 ml | 230.000đ | 4 | Chiến dịch SL đang hợp lệ | Không thỏa dung tích truy vấn |
| T500 | Túi đựng vừa đúng B500 | 60.000đ | 1 | Chiến dịch ST cho vùng mua thêm | Bổ sung cho B500; không xác nhận cho C500 |
| T750 | Túi đựng bình lớn 750 ml | 70.000đ | 8 | Không | Không vừa B500 |
| V01 | Viên vệ sinh dùng được cho B500 | 20.000đ | 0 | Không | Bổ sung phù hợp nhưng hết tồn |

Thứ tự tự nhiên trước khi phối trộn của truy vấn là B500 rồi C500. Chiến dịch SC đủ điều kiện vị trí tài trợ đầu trang, SL trả cho vị trí nhưng sản phẩm L750 không thỏa bộ lọc. ST chỉ được xét cho vùng mua thêm khi điểm neo là B500; không biến túi thành bình để tham gia kết quả truy vấn. Các quy tắc vị trí và loại trùng theo mục 4.

Mã giảm `MOC30` hợp lệ cho khách trong ca này: giảm 30.000đ khi tiền hàng trước giảm của giỏ ít nhất 300.000đ. Phân bổ giảm giá theo tỷ lệ tiền hàng từng dòng; các số trong ví dụ chia hết nên không có phần làm tròn. Khi khách được chấp thuận trả một dòng sau giao, cửa hàng bảo lưu ưu đãi của dòng giữ lại; tiền hàng hoàn bằng thực trả đã phân bổ của dòng được trả. Điều kiện này là chính sách đã chốt của ca mẫu, không tự áp sang một chương trình khác.

### 7.2. Kết quả tìm và lời giải thích

Kết quả đầu trang có C500 kèm nhãn tài trợ. Vùng tự nhiên hiển thị B500, không lặp C500 trên cùng trang. L750 bị loại khỏi vị trí tài trợ của truy vấn vì sai dung tích, dù giá thấp hơn giới hạn và chiến dịch hợp lệ. Không lấy tiền tài trợ làm lý do bỏ điều kiện 500 ml. T500 không phải bình nên không nằm trong tập kết quả khớp truy vấn này.

Khách chọn B500. Khi đã có SKU B500 làm điểm neo, vùng mua thêm có T500 với nhãn tài trợ và giải thích tương thích B500, mua riêng. T750 không được đề xuất là tương thích; V01 không xuất hiện do chính sách vùng loại hàng hết tồn. Nếu không có món thứ hai đủ điều kiện thì vùng chỉ có một món, không bù bằng sản phẩm không phù hợp cho đủ hai vị trí.

### 7.3. Giỏ và tiền từng dòng

Khách chủ động thêm một B500 và một T500, rồi dùng MOC30. Giỏ trước giảm là 300.000đ. Phân bổ:

| Dòng | Tiền hàng trước giảm | Tỷ trọng | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| B500 × 1 | 240.000đ | 80% | 24.000đ | 216.000đ |
| T500 × 1 | 60.000đ | 20% | 6.000đ | 54.000đ |
| Tổng | 300.000đ | 100% | 30.000đ | 270.000đ |

Khách xác nhận tổng 270.000đ. Yêu cầu đặt R1 được chấp nhận thành D1, giữ một B500 và chiếc T500 cuối. Khoản thu thành công là 270.000đ. Nguồn tài trợ của T500 được giữ để đo đường dẫn đề xuất, nhưng không làm đổi số thực trả hay quyền trả hàng theo chính sách đã chốt.

Nếu bỏ T500 **trước** xác nhận đơn, giỏ chỉ còn 240.000đ, không đạt ngưỡng MOC30. Tổng mới là 240.000đ, không phải 216.000đ. Việc tính lại này phải được thể hiện trước khi khách chấp nhận giao dịch mới. Nếu bỏ túi **sau** khi đơn đã chấp nhận thì phải đi theo chính sách hủy đơn hiện hành, không giả làm giỏ nháp và không âm thầm sửa lịch sử phân bổ.

### 7.4. Hai người tranh túi và yêu cầu gửi lại

Khách thứ hai cũng có gợi ý T500 và đã thêm túi vào giỏ trước khi R1 được chấp nhận. Khi yêu cầu R2 đến sau điểm giữ thành công của R1, hệ thống không còn chiếc T500 khả dụng cho R2. Theo chính sách ca này, không chấp nhận đơn R2 có đủ hai dòng như đề nghị; không thu 270.000đ rồi mới tự bỏ túi. Nếu khách muốn chỉ mua bình, hệ thống trình bày giỏ mới 240.000đ, nêu mã giảm không còn áp dụng và lấy xác nhận mới trước khi chấp nhận đơn chỉ bình.

Khi R1 được gửi lại cùng mã/cùng nội dung, kết quả vẫn là D1; số giữ, số đơn và khoản thu không tăng. Khi gửi R1 nhưng đổi T500 thành T750, hệ thống trả xung đột nội dung, không tạo đơn mới từ sự thay đổi. Việc gắn “đến từ vùng mua thêm” không được miễn quy tắc chống lặp.

### 7.5. Trả một phần sau giao

Sau khi D1 đã giao, khách trả T500 và được chấp thuận theo chính sách mẫu. Tiền hàng được hoàn là **54.000đ**, không phải giá niêm yết 60.000đ và không phải tổng giảm giá của giỏ. B500 giữ thực trả 216.000đ; cửa hàng không truy thu 24.000đ giảm giá đã phân bổ cho bình vì chính sách ca này bảo lưu ưu đãi dòng giữ lại.

Lập nghĩa vụ hoàn RT1 gắn đúng D1, dòng T500 và lượng trả một. Trước khi có kết quả thực, hiển thị phải hoàn hoặc đang xử lý, không nói đã hoàn. Sau xác nhận bên thanh toán hoàn thành công RT1, đối chiếu: thu 270.000đ − hoàn 54.000đ = thu ròng 216.000đ. Sự kiện xác nhận RT1 gửi hai lần vẫn chỉ ghi một kết quả hoàn cho cùng nghĩa vụ.

Túi trở về kho không tự có nghĩa lại được bán. Cần bước đánh giá hàng trả theo chính sách vận hành trước khi đưa vào khả dụng. Nhãn tài trợ và khả năng một chiến dịch tiếp tục chạy không có quyền bỏ bước này. Nguồn khám phá không thay thế trạng thái hàng, trạng thái tiền hoặc quyền của khách.

### 7.6. Gói quyết định đầu-cuối cần bàn giao

Các dữ kiện, giá và chính sách tại mục 7.1 là đầu vào cố định. Bảng dưới là đầu ra kiểm thử của cùng ca D1, không phải các giao dịch mới để cộng thêm. Mã lần đề xuất trong bảng là định danh minh họa, không phải ID chiến dịch toàn cục.

| Mốc / định danh | Quyết định và thông tin cần lưu | Bằng chứng đầu ra |
|---|---|---|
| Tìm bình, lần P-SC | Chọn C500 vào vị trí trả phí, vai trò khớp truy vấn; nguồn SC; lưu ngữ cảnh 500 ml và trần 250.000đ | Một thẻ C500 có chữ “Tài trợ”, giá 245.000đ; vùng tự nhiên còn B500 giá 240.000đ; không L750, không đếm C500 hai lần |
| Chọn điểm neo B500, lần P-ST | T500 có vai trò bổ sung, nguồn ST; bằng chứng tương thích gắn B500 | Thẻ “Tài trợ — Túi đựng tương thích bình B500; mua riêng”, giá 60.000đ; không chọn sẵn và chưa đổi giỏ |
| Khách thêm T500 | Lưu một B500, một T500; đánh giá MOC30 với giỏ 300.000đ | Hiển thị tổng 270.000đ; giảm 24.000đ cho B500 và 6.000đ cho T500; thêm giỏ vẫn chưa giữ tồn |
| Chấp nhận R1 thành D1 | Khách đã xác nhận; kiểm tồn có thẩm quyền giữ một B500 và một T500; lưu nội dung R1 và phân bổ tiền | Một đơn D1; T500 khả dụng từ một về không tại điểm giữ; sau xác nhận thu thành công chỉ có khoản 270.000đ |
| Gửi lại R1 sau chấp nhận | Cùng mã/cùng nội dung tham chiếu D1, trả kết quả hiện tại; khác nội dung trả xung đột | Không thêm đơn, giữ, gia hạn giữ hay thu tiền; nguồn ST vẫn chỉ là dữ liệu đường dẫn |
| Sau giao, chấp thuận trả T500 | Gắn RT1 với dòng T500, lượng một, giá trị thực trả lịch sử 54.000đ | Có nghĩa vụ hoàn 54.000đ; B500 vẫn 216.000đ; đang yêu cầu hoàn chưa được gọi là đã hoàn |
| Xác nhận RT1 thành công | Ghi một kết quả thực, không nhân đôi khi cùng thông báo tới lại | Hoàn lũy kế T500 54.000đ; thu ròng D1 216.000đ; lượng túi trả chờ đánh giá, chưa tự đưa vào bán |

**Bốn điểm phân tích thiết kế:**

1. **Lưu tài trợ theo lần xuất hiện, không theo SKU:** P-SC và P-ST giữ nguồn riêng để C500 hoặc T500 không bị mang nhãn sai trong lần xuất hiện không tài trợ khác. Vai trò bổ sung vẫn tồn tại khi ST mua ưu tiên vị trí.
2. **Tách tập đủ điều kiện khỏi phối trộn:** L750 bị loại trước cạnh tranh vị trí; không cần biết mức chi chiến dịch vẫn nghiệm thu được việc sai dung tích không lọt vào tập khớp. Quy tắc loại trùng giữ một lần có nhãn chứ không biến nguồn trả phí thành tự nhiên.
3. **Tách đề xuất khỏi cam kết:** Sự kiện thấy thẻ hoặc thêm giỏ chỉ thể hiện lựa chọn đang cân nhắc. Điểm chấp nhận R1 mới cấp quyền giữ, nhờ đó trang cũ của khách thứ hai không tạo thêm chiếc T500.
4. **Tách đo lường khỏi sổ tiền:** P-ST có thể được dùng quy công chuyển đổi nhưng RT1 luôn dựa trên dòng đã trả 54.000đ. Đổi cách quy công hoặc giá quảng cáo sau đó không sửa khoản hoàn của khách.

**Nhánh ngoại lệ — điểm neo đổi trong lúc gợi ý đang tải:** Giả sử khách chuyển từ B500 sang C500 trước khi phản hồi P-ST tới. Dữ liệu cũ vẫn có thể đúng cho B500 nhưng không chứng minh tương thích với C500. Phản hồi phải mang tham chiếu ngữ cảnh/điểm neo; chỉ áp dụng khi khớp trạng thái hiện hành. Không hiển thị lại nhãn tương thích B500 dưới C500, không tự thêm T500; yêu cầu gợi ý mới hoặc hiển thị chưa có phụ kiện đã xác nhận. Nhánh này độc lập với đơn D1; không đổi lại giá, dòng đơn hoặc khoản RT1 đã tồn tại.

Ba ca nghiệm thu bổ sung cho gói bàn giao:

- **Given** cùng C500 đủ điều kiện ở tự nhiên và SC được chọn trả phí; **When** phối trộn trang mẫu; **Then** chỉ một C500 có nhãn tài trợ, B500 vẫn giữ thứ tự hợp lệ và chỉ tiêu sản phẩm duy nhất không tăng vì có hai nguồn.
- **Given** P-ST gắn B500 nhưng ngữ cảnh hiện hành đã là C500; **When** nhận phản hồi cũ; **Then** không gán T500 là tương thích với C500, không đổi giỏ và không ghi sự kiện đã thấy cho một thẻ thực tế không hiển thị.
- **Given** D1 đã thu 270.000đ và RT1 đã được xác nhận thành công 54.000đ; **When** cùng thông báo hoàn đến lại hoặc báo cáo đổi nguồn quy công; **Then** tổng hoàn vẫn 54.000đ, thu ròng vẫn 216.000đ và không phát sinh nghĩa vụ tiền mới.

## 8. Bảng quyết định cho các điểm dễ nhầm

| Trường hợp | Quyết định đúng theo chính sách Mộc | Không được làm |
|---|---|---|
| L750 có tài trợ, sai dung tích tìm | Loại khỏi vị trí tài trợ trong kết quả khớp | Gắn tài trợ rồi bỏ qua bộ lọc 500 ml |
| C500 vừa tài trợ vừa khớp tự nhiên | Hiển thị một lần có nhãn theo quy tắc loại trùng | Đổi thành tự nhiên để làm mất nhãn hoặc đếm hai sản phẩm duy nhất |
| T500 được trả tiền trong vùng mua thêm B500 | Giữ cả nhãn tài trợ lẫn lý do tương thích | Chỉ ghi “mua thêm” và giấu tài trợ |
| Khách đang xem C500 | Không xác nhận T500 tương thích vì bộ dữ liệu chưa chứng minh | Suy tương thích từ việc cả hai bình đều 500 ml |
| V01 phù hợp nhưng hết tồn | Không bù vào vùng hiện chỉ nhận hàng có thể bán | Coi phù hợp là đủ bất kể khả dụng |
| T500 vừa hết tồn sau lần gợi ý | Kiểm lại tại điểm cam kết, báo thay đổi và giữ lựa chọn của khách | Tự thay T750 hoặc chấp nhận giữ quá số có |
| Chỉ B500 trong giỏ | Không áp MOC30 vì dưới ngưỡng | Giữ giá đã dự tính khi có túi |
| T500 được trả sau giao và chấp thuận | Hoàn 54.000đ theo phân bổ lịch sử của D1 | Dùng giá quảng cáo hiện tại hoặc thu hồi ưu đãi bình trái chính sách mẫu |
| Không có ứng viên tài trợ hợp lệ | Không hiển thị thẻ tài trợ; bố cục theo cấu hình không có tài trợ | Bắt buộc lấp chỗ bằng ứng viên vi phạm điều kiện |

## 9. Đo lường nhưng không đánh đồng thành công của ba vùng

### 9.1. Xác định đơn vị trước khi tính tỷ lệ

Một sản phẩm xuất hiện ở hai vùng không tự là hai sản phẩm khác nhau, nhưng có thể là hai lần xuất hiện. Vì vậy cần tách số sản phẩm duy nhất, số thẻ đã phân phối, số lần đủ điều kiện ghi nhận hiển thị, số nhấp và số lựa chọn thêm giỏ. “Trang đã trả về dữ liệu” cũng không nhất thiết bằng “khách đã thấy thẻ”; định nghĩa phải do hợp đồng đo lường chỉ rõ.

Mỗi sự kiện nên gắn ngữ cảnh đề xuất, vùng, vị trí, SKU và nguồn tài trợ tại lần đó. Nếu phía gửi thử lại cùng mã sự kiện/cùng nội dung, không cộng lại cùng một hành động theo định nghĩa đã chọn. Không gom mọi lần nhấp cùng SKU trong ngày thành một chỉ vì muốn chống trùng; hai thao tác thực sự khác nhau cần hai định danh sự kiện và chính sách đo nhất quán.

### 9.2. Ghi nhận chuyển đổi không được sửa giao dịch

Một đơn có thể có đường dẫn qua kết quả tự nhiên rồi gợi ý tài trợ. Quy tắc quy công cho nguồn nào là quyết định đo lường riêng, cần phiên bản và phạm vi thời gian. Nó không được làm xuất hiện thêm dòng hàng, tạo thêm khoản thu hoặc sửa khoản hoàn để nâng hiệu quả chiến dịch.

Với D1, dữ liệu vận hành luôn ghi thu 270.000đ và hoàn 54.000đ theo thực tế. Báo cáo có thể cho biết doanh thu trước hoàn, khoản hoàn và doanh thu ròng, nhưng không cộng 60.000đ giá niêm yết của túi như thể đó là số tiền đã giữ được. Nếu đánh giá riêng tiền hàng T500 thì thực trả ban đầu là 54.000đ và đã hoàn toàn bộ 54.000đ trong ca này. Không cộng cả doanh thu giỏ cho từng vùng rồi gọi tổng là doanh thu thuần của cửa hàng.

Chỉ số nên được đọc theo mục tiêu: vùng tìm giúp tìm đúng; tài trợ phải có kết quả thương mại mà không phá điều kiện bắt buộc; mua thêm cần hữu ích, tương thích và được khách tự chọn. Nhấp cao nhưng khách liên tục bỏ món nhầm, khiếu nại hoặc trả do sai tương thích là tín hiệu cần xem lại, không phải lý do giữ nguyên cách trộn.

## 10. Tiêu chí nghiệm thu kiểm chứng được

1. **Tài trợ không vượt điều kiện cứng:** Với truy vấn 500 ml, giới hạn 250.000đ và dữ liệu mục 7, L750 không xuất hiện trong vùng kết quả khớp hoặc vị trí tài trợ của vùng ấy dù chiến dịch đang hợp lệ.
2. **Giữ nhãn theo lần xuất hiện:** C500 được chọn vị trí tài trợ phải có nhãn tài trợ; sự phù hợp tự nhiên không xóa nhãn. Một lần xuất hiện khác không tài trợ không được gắn nhãn chỉ vì SKU từng có chiến dịch.
3. **Loại trùng có quy tắc:** C500 xuất hiện một lần trên trang mẫu; B500 vẫn có mặt trong vùng tự nhiên. Thứ tự tương đối của những mục tự nhiên còn lại không thay do loại C500 trùng.
4. **Không lấp chỗ sai:** Khi mọi ứng viên tài trợ không đủ điều kiện, trang vẫn có kết quả tự nhiên hợp lệ và không chèn mục không khớp để lấp vị trí.
5. **Tương thích đúng điểm neo:** Với B500 đã chọn, T500 có thể được gợi ý; với C500, không gọi T500 là đã tương thích vì chưa có bằng chứng. Đổi điểm neo phải tính lại quan hệ.
6. **Tài trợ và mua thêm cùng tồn tại:** T500 trong giỏ B500 thể hiện nguồn tài trợ và lý do tương thích, không chỉ một trong hai.
7. **Tự nguyện thêm giỏ:** Tải trang, hiển thị thẻ hoặc mở chi tiết không tự tăng số lượng giỏ. Khách chọn bỏ qua vẫn có thể mua B500 độc lập theo điều kiện của B500.
8. **Ưu đãi đúng ngưỡng:** B500 riêng có tổng 240.000đ và không dùng MOC30; B500 cộng T500 đủ điều kiện thì tổng là 270.000đ, phân bổ 216.000đ/54.000đ. Bỏ túi trước xác nhận làm tổng bình về 240.000đ và phải được hiển thị rõ.
9. **Chiếc cuối không bị giữ hai lần:** Hai giỏ cùng có T500 không tạo quyền giữ ở bước thêm giỏ. Khi chấp nhận đơn tranh chiếc cuối, tối đa một chiếc được giữ; bên thua không tự nhận T750 và không bị thu tổng của phương án chưa được chấp nhận.
10. **Gửi lại an toàn:** Cùng R1/cùng nội dung trả D1, một lần giữ và một khoản thu. R1/khác nội dung bị xác định xung đột.
11. **Hoàn theo lịch sử:** Trả T500 của D1 được chấp thuận tạo nghĩa vụ 54.000đ; B500 giữ 216.000đ. Sự kiện hoàn lặp không làm tổng hoàn vượt 54.000đ cho dòng này; chưa xác nhận thì không hiển thị đã hoàn.
12. **Đo đúng nguồn và giao dịch:** Một sự kiện được thử lại không thành hai lượt theo cùng định danh. Nguồn tài trợ, quan hệ mua thêm và số tiền thực tế được lưu độc lập; thay quy tắc quy công không sửa sổ thu/hoàn của D1.
13. **Giữ điều kiện sau đổi ngữ cảnh:** Đổi bộ lọc, biến thể hoặc điểm neo không dùng lại nhãn tương thích hoặc giá của ngữ cảnh cũ. Chỉ mục đủ điều kiện trong ngữ cảnh mới mới được tuyên bố khớp.
14. **Không lộ hàng bị hạn chế công bố:** Một SKU bị tắt công bố với khách hiện tại không hiện qua thẻ, gợi ý phụ hoặc số đếm riêng làm lộ sự tồn tại, dù chiến dịch còn hoạt động.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Dùng một cờ `is_ad` vĩnh viễn trên SKU | Gắn nhãn sai ở lần xuất hiện khác và mất vai trò mua thêm | Ghi nguồn tài trợ theo lần đề xuất; vai trò là trục riêng |
| Mọi mục có nhãn tài trợ đều được vượt bộ lọc | Trang chứa sản phẩm không giải quyết nhu cầu đã khai báo | Tách điều kiện bắt buộc khỏi quyền cạnh tranh vị trí |
| Phụ kiện có cùng dung tích là chắc chắn vừa | Gợi ý sai tương thích và tăng trả hàng | Có quan hệ được xác minh với đúng SKU hoặc giữ trạng thái chưa biết |
| Tự thêm món để đạt ngưỡng giảm giá | Khách bị tăng chi không theo ý muốn | Cho khách chủ động chọn, hiển thị tổng mới và điều kiện ưu đãi |
| Dùng giá có điều kiện làm giá chắc chắn trên thẻ tìm | Khách tưởng một bình riêng có giá 216.000đ | Tách giá hiện tại với lợi ích dự kiến và điều kiện còn thiếu |
| Coi danh sách gợi ý là giữ tồn | Hai người đều được hứa chiếc cuối | Chốt điểm giữ thực sự; kiểm tra lại và có kết quả tranh chấp rõ |
| Tính hoàn từ giá hiện tại hoặc nguồn quảng cáo | Hoàn sai tiền đã trả và sai quyền lợi dòng giữ lại | Bám lượng trả, phân bổ lịch sử và chính sách trả/hủy đã chấp nhận |
| Chỉ đo nhấp mà không phân biệt vị trí và nguồn | Không biết hiệu quả do phù hợp hay do chèn vị trí; dễ đếm trùng | Định nghĩa lần xuất hiện, sự kiện, nguồn và số tiền ròng tách biệt |

## Bài thực hành

### Bài 1. Xếp đúng vai trò và nguồn

Cửa hàng có bốn lần xuất hiện độc lập: (a) C500 khớp truy vấn và được chọn vào vị trí trả phí; (b) B500 khớp truy vấn trong vùng tự nhiên, không chịu tác động trả phí ở lần đó; (c) T500 được gợi ý bổ sung cho B500, có chiến dịch ST trả tiền ưu tiên vị trí; (d) L750 ở vùng phương án thay thế riêng, không tài trợ, kèm thông báo khác dung tích bộ lọc hiện tại. Giả sử vùng phương án thay thế này được chính sách cho phép và không được gọi là kết quả khớp.

1. Ghi vai trò và tình trạng tài trợ của từng lần xuất hiện.
2. Mục nào phải giữ nhãn tài trợ dù có lý do phù hợp thật?
3. Vì sao không thể dùng một trường ba giá trị `ORGANIC/SPONSORED/CROSS_SELL` để lưu hết nghĩa của (c)?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. (a) là khớp truy vấn, có tài trợ; (b) là khớp truy vấn tự nhiên, không tài trợ trong lần này; (c) là bổ sung cho B500, có tài trợ; (d) là thay thế, không tài trợ, không tuyên bố thỏa bộ lọc hiện tại.
2. (a) và (c) đều giữ nhãn. C500 khớp truy vấn và T500 tương thích không làm mất tác động trả tiền lên vị trí.
3. Chọn `CROSS_SELL` làm mất thuộc tính tài trợ; chọn `SPONSORED` làm mất vai trò và điểm neo bổ sung. Hai trục cần được lưu độc lập hoặc biểu diễn theo mô hình tương đương không làm mất thông tin.

</details>

### Bài 2. Giữ đúng biến thể và điều kiện ưu đãi

Bộ tìm đang lọc bình 500 ml, tiền hàng một bình không quá 250.000đ. Sản phẩm D có D350 giá 190.000đ và D500 giá 280.000đ; cả hai được bán và còn tồn. Sản phẩm E có E500 giá 240.000đ, còn tồn và có chiến dịch tài trợ hợp lệ. Túi ET phù hợp E500 giá 80.000đ, còn tồn, không tài trợ. Chương trình giảm 40.000đ cho giỏ tiền hàng từ 320.000đ, khách đủ quyền dùng; phân bổ theo tỷ lệ tiền hàng, không có phí/thuế tách riêng. Với đơn đã chấp nhận, chính sách trả hàng bảo lưu ưu đãi của phần giữ lại.

1. D có được gọi là khớp bộ lọc không? Giải thích ở đúng cấp SKU.
2. E500 xuất hiện ở vị trí tài trợ thì có cần nhãn không, dù nó là bình duy nhất đủ điều kiện trong dữ liệu?
3. Khách tự chọn E500 và ET, đủ điều kiện chương trình. Tính tổng, giảm phân bổ và thực trả từng dòng.
4. Sau giao, khách được chấp thuận trả ET. Tính tiền hàng hoàn và tiền hàng giữ lại; nêu khác biệt nếu khách bỏ ET trước xác nhận đơn.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Không. D350 đạt giá nhưng sai dung tích; D500 đúng dung tích nhưng vượt giá. Không có cùng một SKU đạt cả hai điều kiện, nên không ghép dữ liệu hai biến thể thành một bằng chứng.
2. Có. Việc ít ứng viên hoặc E500 khớp thật không thay đổi nguồn tác động trả tiền của vị trí.
3. Giỏ là 240.000 + 80.000 = 320.000đ; giảm 40.000đ; thu 280.000đ. E500 chiếm 75%, nhận giảm 30.000đ và thực trả 210.000đ. ET chiếm 25%, nhận giảm 10.000đ và thực trả 70.000đ.
4. Trả ET được chấp thuận thì hoàn 70.000đ, E500 giữ 210.000đ theo chính sách đã nêu; sau khi hoàn thành công, thu ròng là 210.000đ. Nếu bỏ ET trước xác nhận, giỏ còn 240.000đ dưới ngưỡng, không giảm 40.000đ; tổng cần khách chấp nhận là 240.000đ. Không dùng kết quả giỏ nháp để sửa hồi tố đơn đã chấp nhận.

</details>

### Bài 3. Viết kết quả cho chiếc cuối và sự kiện gửi lại

Trong ca độc lập này, bình E500 giá 240.000đ, túi ET giá 80.000đ tương thích E500; cả hai được công bố và mở bán. ET có chiến dịch trả tiền cho vị trí mua thêm và phải mang nhãn tài trợ. Khách đủ quyền dùng chương trình giảm 40.000đ khi giỏ tiền hàng từ 320.000đ; phân bổ theo tỷ lệ tiền hàng. Không có phí, thuế tách riêng hoặc nguồn tiền khác; khi trả một dòng được chấp thuận, ưu đãi dòng giữ lại được bảo lưu. Khách A và B đều nhìn thấy túi ET khi khả dụng bằng một, đều tự thêm ET và E500 vào giỏ. Thêm giỏ không giữ tồn. Chính sách là chấp nhận nguyên đơn hoặc trả kết quả chưa chấp nhận, không tự chấp nhận phần còn lại. Yêu cầu OA của A được quyết định trước, đã chấp nhận và giữ ET cuối; OB của B đến sau. A thanh toán thành công một lần 280.000đ. Sau giao, A được chấp thuận trả ET và bên thanh toán xác nhận khoản hoàn H1 thành công 70.000đ; sự kiện H1 đến hai lần. Đây là dữ kiện bài 3 riêng, không cộng với các đơn ở mục 7.

1. Kết quả của OB và phương án nếu B chỉ muốn mua E500 là gì?
2. OA được gửi lại cùng nội dung thì số đơn, lượng giữ ET và khoản thu của A phải thế nào? Nếu OA được gửi lại với hai ET thì sao?
3. Tính tổng hoàn, thu ròng và trạng thái cuối của nghĩa vụ H1 sau hai thông báo xác nhận.
4. Viết một Given–When–Then chứng minh gợi ý trả phí không có quyền bỏ qua lượng khả dụng và một ca chứng minh đo lường nguồn không thay đổi khoản hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. OB không được chấp nhận đủ hai dòng và không bị thu tiền cho một đơn không được chấp nhận. Nếu B chỉ mua E500, trình bày phương án mới 240.000đ, không còn giảm vì dưới 320.000đ; cần B xác nhận mới trước khi chấp nhận. Không thay ET bằng túi khác.
2. OA cùng nội dung trả lại kết quả đơn đã có: một đơn của A, một ET đã giữ theo OA trước khi chuyển sang thực hiện và một khoản thu 280.000đ. Không hiểu thời điểm sau giao là ET vẫn đang bị giữ tạm. OA đổi thành hai ET là xung đột nội dung, không tạo cam kết cho phần thêm.
3. Tổng hoàn cho H1 là 70.000đ, thu ròng 210.000đ. Nghĩa vụ H1 hoàn thành một lần; lần thông báo thứ hai không tạo nghĩa vụ hay chuyển tiền mới. ET trả về chưa tự trở thành khả dụng khi chưa được đánh giá hàng trả.
4. Ví dụ: **Given** ET được gợi ý tài trợ cho cả hai giỏ nhưng OA đã giữ chiếc cuối, **When** OB đề nghị nhận cùng ET, **Then** OB chưa được chấp nhận theo chính sách nguyên đơn, không thu tiền và không vượt lượng khả dụng. Ca đo lường: **Given** đơn A có thực trả ET 70.000đ và H1 đã hoàn thành, **When** quy tắc quy công chuyển đổi được đổi sang một nguồn hiển thị khác, **Then** số tiền hoàn vẫn 70.000đ, thu ròng vẫn 210.000đ, không sinh giao dịch tiền mới.

</details>

### Bài 4. Thiết kế vùng đề xuất khi ngữ cảnh đổi

Ca độc lập: cửa hàng Đèn có L1 là đèn bàn USB-C giá 300.000đ, L2 là đèn bàn dùng đầu DC giá 280.000đ, A1 là bộ nguồn tương thích L1 giá 100.000đ và A2 chỉ tương thích L2 giá 80.000đ. Tất cả được công bố, mở bán và có đủ tồn. Chưa có bằng chứng A1 phù hợp L2. L1 khớp truy vấn “đèn bàn USB-C không quá 320.000đ”, đồng thời có chiến dịch QL cho vị trí trả phí đầu kết quả; A1 có chiến dịch QA cho vị trí mua thêm của L1. L2, A2 không tài trợ. Trang mẫu chỉ hiển thị một lần mỗi SKU, tối đa một thẻ tài trợ đầu kết quả; vùng mua thêm chỉ nhận món bổ sung đã xác nhận theo đúng điểm neo. Không tự chọn hoặc thêm món.

Khách đang xem L1 với phiên ngữ cảnh V1 rồi chuyển sang L2/V2; phản hồi gợi ý A1/V1 đến sau. Trong một nhánh giao dịch riêng, khách chủ động chọn L1 cùng A1 và dùng mã giảm 40.000đ cho giỏ từ 400.000đ, khách đủ quyền; phân bổ theo tỷ lệ tiền hàng. Đơn được chấp nhận, thu thành công 360.000đ, giao đủ; sau đó A1 được chấp thuận trả. Không có phí, thuế tách riêng hoặc nguồn tiền khác; ưu đãi của dòng giữ lại được bảo lưu. Mã đề nghị hoàn H4 bị gửi lại khi lần đầu chưa rõ kết quả; bên thanh toán sau đó xác nhận H4 thành công. Không cộng nhánh này với D1.

1. Lập ba dòng quyết định cho L1 ở tìm kiếm, A1 khi điểm neo L1 và phản hồi A1/V1 đến lúc V2 hiện hành. Mỗi dòng ghi vai trò, nguồn tài trợ, điều kiện đã/chưa đạt, nhãn, hành động được phép và tác động giỏ.
2. Nêu cách loại trùng L1; giải thích vì sao không bù L2 vào vị trí tài trợ của tập khớp hiện tại chỉ vì giá L2 thấp hơn.
3. Tính giảm phân bổ, thực trả từng dòng, nghĩa vụ hoàn A1 và thu ròng sau khi H4 thành công. Nêu cách xử lý H4 khi chưa biết kết quả thay vì tạo khoản hoàn thứ hai.
4. Viết ba Given–When–Then: công bố tài trợ khi mua thêm, phản hồi cũ sau đổi điểm neo và gửi lại H4. Chỉ rõ bằng chứng kiểm thử, không chỉ nhận xét giao diện đẹp hay không.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Bộ quyết định cần thể hiện đủ các trục:

   | Lần xuất hiện | Vai trò / nguồn | Điều kiện và nhãn | Hành động / giỏ |
   |---|---|---|---|
   | L1 ở kết quả | Khớp truy vấn, có QL | L1 đúng USB-C, giá 300.000đ ≤ 320.000đ; thẻ có chữ “Tài trợ” | Cho xem/chọn L1; tải thẻ không thêm giỏ |
   | A1 với L1/V1 hiện hành | Bổ sung, có QA | Có quan hệ A1–L1; chữ “Tài trợ”, lý do tương thích L1 và mua riêng | Khách có thể chọn thêm; chưa thao tác thì giỏ không đổi |
   | A1/V1 đến khi L2/V2 hiện hành | Dữ liệu bổ sung và QA của ngữ cảnh cũ, không phải bằng chứng hợp lệ cho V2 | Chưa chứng minh A1–L2; không dựng thẻ tương thích L2 từ phản hồi này | Bỏ áp dụng phản hồi cũ; lấy gợi ý V2, có thể chọn A2 sau đánh giá; giỏ không đổi |

2. Giữ một L1 tại lần QL có nhãn, không thêm bản tự nhiên trùng trên cùng trang; các mục tự nhiên hợp lệ còn lại giữ thứ tự và quy tắc bù/phân trang đã định. L2 sai đầu kết nối nên không thuộc tập khớp, dù giá thấp; mua vị trí cũng không tạo quyền vượt điều kiện ấy. Nếu đưa L2 vào vùng thay thế riêng thì phải nêu rõ khác điều kiện, không giả là kết quả USB-C.
3. Giỏ gốc 400.000đ: L1 chiếm 75%, nhận giảm 30.000đ, thực trả 270.000đ; A1 chiếm 25%, giảm 10.000đ, thực trả 90.000đ. Nghĩa vụ hoàn A1 là 90.000đ; sau xác nhận H4 thành công, thu ròng 360.000 − 90.000 = 270.000đ. Khi H4 chưa rõ, lưu trạng thái chờ đối soát và tham chiếu lần đầu, kiểm tra đúng H4; không báo đã hoàn và không tạo nghĩa vụ mới chỉ vì gửi lại. Đã xác nhận thành công thì sự kiện lặp không làm tổng hoàn tăng lên 180.000đ.
4. Các ca mẫu và bằng chứng:
   - **Given** L1/V1 còn hiện hành và A1 được QA ưu tiên; **When** hiển thị vùng mua thêm; **Then** thẻ có nhãn tài trợ cùng lý do tương thích L1, giá 100.000đ, nút chủ động mua riêng; so sánh giỏ trước/sau tải trang chứng minh không tự thêm.
   - **Given** giao diện đã sang L2/V2; **When** A1/V1 phản hồi muộn; **Then** không áp dụng nhãn tương thích cho L2 và giỏ giữ nguyên; nhật ký ngữ cảnh cùng ảnh kết quả chứng minh V1 bị bỏ, gợi ý V2 không bị ghi đè.
   - **Given** H4 gắn dòng A1 và nghĩa vụ 90.000đ đã tồn tại nhưng kết quả chưa rõ; **When** yêu cầu thử lại rồi nhận hai bản xác nhận thành công cho H4; **Then** chỉ một nghĩa vụ, hoàn tổng 90.000đ, thu ròng 270.000đ; bảng đối soát và tham chiếu hoàn chứng minh không có khoản tiền mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một SKU có thể xuất hiện tự nhiên ở một lần nhưng có tài trợ ở lần khác?
2. “Tương thích với món đang xem” có đủ để bỏ nhãn tài trợ trong vùng mua thêm không? Vì sao?
3. Điểm khác nhau giữa tập đủ điều kiện tài trợ và các mục thực tế đã hiển thị là gì?
4. Nếu không có phụ kiện đủ điều kiện cho vị trí thứ hai, nên để trống hay bù một món chỉ có cùng dung tích? Giải thích nguyên tắc.
5. Vì sao tách sự kiện hiển thị, hành động thêm giỏ và chấp nhận đơn lại quan trọng khi tranh chiếc cuối?
6. Khi sửa cách quy công chuyển đổi sau một đơn trả hàng, phần dữ liệu nào có thể đổi và phần nào phải bám giao dịch thực?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nguồn tài trợ mô tả tác động trả tiền của **lần xuất hiện**, không phải thuộc tính cố định của SKU. Bởi vậy cần lưu lần, vùng và ngữ cảnh; gắn cờ vĩnh viễn dễ làm sai nhãn ở lần không chịu tài trợ.
2. Không. Tương thích mô tả quan hệ với điểm neo, tài trợ mô tả nguồn ưu tiên vị trí. Hai sự thật cùng tồn tại nên phải thể hiện cả hai; lý do hữu ích không xóa nguồn trả phí.
3. Đủ điều kiện chỉ cho phép cạnh tranh vị trí; chọn theo giới hạn và phối trộn có thể loại tiếp. Đã trả dữ liệu về trang cũng chưa nhất thiết đã được khách nhìn thấy theo định nghĩa đo lường, nên không tự đếm ba trạng thái thành một.
4. Không bù sai chỉ để đủ số lượng. Theo chính sách ví dụ, chỉ đề xuất có bằng chứng tương thích đúng SKU và đủ quyền bán; cùng dung tích không chứng minh quan hệ hình dạng/đầu nối. Vùng có thể chỉ có một món hoặc không hiển thị theo cấu hình.
5. Hiển thị là thông tin, thêm giỏ là lựa chọn nháp, còn chấp nhận đơn mới cấp quyền giữ trong chính sách bài. Nếu trộn ba mốc, hai trang cũ đều có thể được hứa chiếc cuối hoặc bị giữ tồn ngoài ý muốn.
6. Báo cáo quy công có thể thay cách phân bổ nguồn khi chính sách cho phép và có phiên bản, nhưng không được đổi dòng hàng, khoản thu, khoản hoàn hay trạng thái tiền có thật. Doanh thu trước hoàn và doanh thu ròng cần đối chiếu giao dịch, không nhân cả giỏ cho từng vùng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần xuất hiện lưu đúng vai trò, nguồn tài trợ, vùng và ngữ cảnh; trường hợp tài trợ đồng thời mua thêm không mất một trục.
- [ ] Bộ lọc cứng có bằng chứng trên cùng SKU; ứng viên tài trợ sai dung tích, biến thể hoặc giá bị loại khỏi vùng khớp.
- [ ] Quyền công bố áp dụng cả thẻ, gợi ý và số đếm; chiến dịch hoạt động không làm lộ mặt hàng bị hạn chế.
- [ ] Nhãn tài trợ hiển thị tại chính thẻ cần công bố, đọc được trên kích thước hỗ trợ và không chỉ dựa vào màu.
- [ ] Gợi ý tương thích gắn đúng điểm neo; đổi SKU hoặc nhận phản hồi cũ không tái dùng kết luận thiếu bằng chứng.
- [ ] Giới hạn vị trí, khóa loại trùng, quy tắc bù và phân trang có ca kiểm chứng không làm mất/lặp sản phẩm.
- [ ] Không có ứng viên hợp lệ thì không lấp chỗ bằng món sai; phương án thay thế tách khỏi kết quả được gọi là khớp.
- [ ] Tải thẻ hoặc xem chi tiết không đổi giỏ; thêm món là lựa chọn chủ động với SKU, số lượng và tổng mới rõ ràng.
- [ ] Mã giảm được xét theo giỏ hiện tại và quyền dùng; giá có điều kiện không bị gọi là giá chắc chắn của món mua riêng.
- [ ] Hai yêu cầu tranh chiếc cuối không vượt khả dụng; cùng khóa/cùng nội dung không tạo thêm đơn, giữ hoặc thu, khác nội dung bị phát hiện.
- [ ] Trả một phần dùng phân bổ tiền lịch sử; khoản hoàn chưa rõ kết quả được đối soát theo tham chiếu, không hoàn hoặc báo thành công lặp.
- [ ] Chỉ số sản phẩm duy nhất, lần xuất hiện và chuyển đổi có định nghĩa riêng; gửi lại sự kiện và đổi quy công không nhân tiền thực tế.

## Kết luận

Phân biệt ba nhóm không dừng ở đổi màu thẻ. Cần mô tả vai trò lựa chọn, nguồn tài trợ, điều kiện bắt buộc, điểm neo và cách công bố của từng lần xuất hiện. Sau đó, mọi lựa chọn đều phải đi qua cùng kỷ luật giao dịch: khách tự quyết định thêm món, tổng tiền và quyền ưu đãi được xác nhận đúng ngữ cảnh, chiếc cuối không bị giữ hai lần, yêu cầu gửi lại không nhân đôi và hoàn một phần bám tiền thực trả lịch sử. Khi những ranh giới ấy rõ, cửa hàng có thể giới thiệu sản phẩm và khai thác vị trí thương mại mà không làm sai ý nghĩa của kết quả tìm hoặc quyền lợi của khách.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khái niệm và hành vi nền tảng; chính sách vị trí, MOC30 và số liệu Mộc trong bài là thiết kế giả định, không phải mặc định của các dịch vụ được dẫn.

1. [Shopify Help Center — Customizing product recommendations with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-recommendations). Tra cứu khác biệt giữa sản phẩm bổ sung và sản phẩm liên quan/thay thế, cùng điều kiện để một gợi ý được xuất hiện.
2. [Google Ads Help — About Shopping ads](https://support.google.com/google-ads/answer/2454022). Tra cứu cách quảng cáo mua sắm dùng dữ liệu sản phẩm và chiến dịch; làm đối chiếu cho nguồn xuất hiện trả phí, không suy chính sách phối trộn Mộc thành quy tắc của Google.
3. [W3C WAI — Understanding WCAG 2.2 SC 1.4.1: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html). Tra cứu yêu cầu không dùng màu làm cách duy nhất truyền đạt phân biệt, phục vụ kiểm tra nhãn trên thẻ tài trợ.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần và trạng thái xử lý hoàn để phân biệt nghĩa vụ hoàn với kết quả tiền đã xác nhận; nguồn đề xuất không thay đổi khoản thu/hoàn thực.
