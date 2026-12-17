# Quản lý câu hỏi làm rõ và phát hành cùng phiên bản yêu cầu cho các bên

Trong lựa chọn nhà cung cấp, một câu trả lời ngắn như “có hỗ trợ gộp khách hàng” có thể làm thay đổi cách một bên thiết kế demo, tính phí hoặc hiểu tiêu chí đạt. Nếu chỉ một bên nhận được câu trả lời đó, ba hồ sơ nhìn có vẻ cùng đề bài nhưng thực tế không còn so sánh được.

BA cần biến trao đổi rời rạc thành một chuỗi có thể truy vết: **câu hỏi → quyết định có thẩm quyền → yêu cầu và tiêu chí kiểm chứng → bản phát hành chung → xác nhận tiếp nhận**. Mục đích không phải tạo thêm giấy tờ, mà bảo đảm hội đồng ra quyết định trên cùng phạm vi và cùng bằng chứng.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

- Lập nhật ký câu hỏi làm rõ, liên kết từng câu hỏi với mã yêu cầu, kịch bản và phiên bản hồ sơ.
- Phân biệt trả lời về yêu cầu chung, trao đổi riêng về hồ sơ của một bên và sửa đổi yêu cầu chính thức.
- Soạn một gói giải đáp dùng chung mà không tiết lộ thông tin mật của nhà cung cấp.
- Kiểm tra đủ ba bên đã nhận đúng phiên bản, không nhầm “đã gửi” với “đã nhận”.
- Xử lý câu trả lời thiếu bằng chứng, câu hỏi đến muộn và thay đổi ảnh hưởng đến giá hoặc lịch demo.

Đây là bài thuộc phạm vi BUSINESS_ANALYSIS: BA làm rõ nhu cầu, diễn đạt yêu cầu kiểm chứng được và hỗ trợ nghiệm thu. BA không tự thay bộ phận mua hàng quản lý chào giá, cũng không thay hội đồng quyết định lựa chọn.

## 2. Tình huống xuyên suốt: mua CRM cho hai chi nhánh

Đây là đợt mua sắm giả lập của một doanh nghiệp tư nhân, **độc lập với bài Fit-Gap so sánh hai phương án CRM**. Bài này có ba nhà cung cấp A, B, C và không lấy kết luận hay phạm vi chi phí từ bài Fit-Gap để áp vào.

Doanh nghiệp có hai chi nhánh Bắc và Nam, tổng cộng 100 người dùng, 50.000 hồ sơ. Tập dữ liệu demo nhỏ gồm:

| Hồ sơ | Chi nhánh | Mã thành viên | Số tương tác | Đặc điểm cần lưu ý |
|---|---|---|---:|---|
| B01 | Bắc | TV20 | 3 | Dùng chung số liên hệ với N02 |
| B03 | Bắc | TV20 | 4 | Cùng mã thành viên với B01 |
| N02 | Nam | TV21 | 2 | Không được coi là cùng khách với B01 chỉ vì chung liên hệ |

Quản lý vùng được xem cả hai chi nhánh. Ba nhà cung cấp phải được kiểm chứng theo cùng ba kịch bản:

| Mã | Thao tác chính | Bằng chứng đạt |
|---|---|---|
| M1 | Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước khi gộp | Nhân viên Bắc chỉ xem và xuất được hai hồ sơ Bắc; quản lý vùng thấy đủ ba hồ sơ |
| M2 | Đề xuất gộp B01 với B03; thử tự duyệt và thử gộp nhầm N02 | Một người khác có thẩm quyền duyệt gộp đúng; còn hai khách, giữ đủ 9 tương tác; ghi nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng và nhập vào môi trường kiểm tra | Giữ đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt |

Trong M2, khách hợp nhất B01–B03 có 7 tương tác; N02 vẫn có 2 tương tác. Tổng 9 tương tác là tổng của hai khách còn lại, không phải 9 tương tác của khách hợp nhất.

RFI dùng để khảo sát năng lực và phụ thuộc. RFP yêu cầu phản hồi theo M1–M3, tách rõ **sẵn có, cấu hình, tùy chỉnh, chưa đáp ứng**. RFQ dùng cùng phạm vi 100 tài khoản trong 36 tháng, gồm di chuyển dữ liệu, hỗ trợ và bàn giao khi rời hệ thống; thuế và khoản loại trừ phải được tách riêng.

## 3. Quản lý câu hỏi không chỉ là gom email

Một câu hỏi làm rõ có thể có ba kết quả khác nhau. Phân loại sai sẽ khiến một thay đổi quan trọng bị giấu trong phụ lục giải đáp.

| Loại xử lý | Dấu hiệu nhận biết | Cách xử lý |
|---|---|---|
| Làm rõ yêu cầu chung | Giải thích điều đã có, không đổi nghĩa, phạm vi hay tiêu chí đạt | Duyệt nội dung rồi đưa vào bản giải đáp chung |
| Làm rõ hồ sơ riêng | Hỏi một bên vì báo giá, bằng chứng hoặc đề xuất của chính họ còn thiếu | Ghi riêng với mã hồ sơ; không phát tán thông tin thương mại của họ |
| Sửa đổi yêu cầu | Thêm hoặc đổi chức năng, điều kiện đạt, phạm vi giá, thời hạn hoặc tiêu chí đánh giá | Phê duyệt sửa đổi, phát hành bản hồ sơ mới và đánh giá lại thời gian phản hồi |

Ví dụ: “M1 có bao gồm xuất dữ liệu không?” là làm rõ yêu cầu chung vì M1 đã nêu tìm kiếm và xuất. “Báo giá của A đã bao gồm phí xuất dữ liệu khi rời hệ thống chưa?” là làm rõ hồ sơ của A. Nếu câu trả lời dẫn đến việc định nghĩa lại phạm vi bàn giao cho mọi bên, phần định nghĩa chung phải được xử lý và phát hành riêng cho cả ba.

Ngược lại, thêm điều kiện “phải xuất được một định dạng mới chưa nêu trong hồ sơ” không còn là giải thích. Đó là sửa đổi cần phê duyệt. Không được gọi thay đổi ấy là “làm rõ” để bỏ qua kiểm soát phiên bản.

## 4. Phân định trách nhiệm trước khi nhận câu hỏi

Trong tình huống này, BA chuẩn bị yêu cầu và bằng chứng; mua hàng quản lý chào giá và hợp đồng; hội đồng chốt lựa chọn. Quy trình làm rõ nên giữ ranh giới đó:

| Việc | Vai trò chính | Đầu ra |
|---|---|---|
| Tiếp nhận, cấp mã câu hỏi, quản lý kênh trao đổi | Mua hàng | Nhật ký tiếp nhận và danh sách bên được mời |
| Phân tích câu hỏi, liên kết M1–M3, dự thảo nội dung nghiệp vụ | BA | Câu trả lời dự thảo và phân tích ảnh hưởng |
| Xác nhận quyền truy cập, dữ liệu gộp và bàn giao đáp ứng nhu cầu | Chủ dữ liệu, người có thẩm quyền nghiệp vụ liên quan | Xác nhận nội dung và tiêu chí kiểm chứng |
| Phê duyệt thay đổi phạm vi hoặc tiêu chí | Người có thẩm quyền theo quy trình của đợt mua sắm | Quyết định chấp thuận hoặc từ chối thay đổi |
| Phát hành hồ sơ, quản lý phiên bản và bằng chứng nhận | Mua hàng | Gói phát hành chung và bảng tiếp nhận |
| Đánh giá, lựa chọn theo tiêu chí đã công bố | Hội đồng | Biên bản đánh giá và quyết định |

Tên người và quyền phê duyệt cụ thể phải được ghi trong quy trình của đợt mua sắm. Một ghi chú do BA soạn hoặc một lời đồng ý trong buổi họp chưa tự động trở thành yêu cầu chính thức.

## 5. Nhật ký câu hỏi làm rõ tối thiểu

Mỗi câu hỏi cần một mã ổn định, ví dụ Q-001. Không dùng số thứ tự dòng làm mã vì việc sắp xếp lại bảng sẽ phá liên kết.

| Trường | Nội dung cần ghi |
|---|---|
| Mã câu hỏi | Mã duy nhất, không đổi khi sửa câu trả lời |
| Nguồn tiếp nhận | Bên gửi, kênh, thời điểm nhận; giữ trong nhật ký nội bộ |
| Hồ sơ gốc | RFI/RFP/RFQ, phiên bản, điều khoản hoặc mã M1–M3 |
| Nội dung câu hỏi | Ghi đủ ý, không thay bằng một từ như “phân quyền” |
| Phân loại | Yêu cầu chung, hồ sơ riêng hoặc sửa đổi yêu cầu |
| Câu trả lời dự thảo | Câu trả lời rõ nghĩa và cách kiểm chứng |
| Ảnh hưởng | Phạm vi, bằng chứng, giá, lịch trình, tiêu chí, hoặc không ảnh hưởng |
| Người xử lý và phê duyệt | Tách người soạn khỏi người có thẩm quyền chấp thuận |
| Trạng thái | Mới nhận, đang phân tích, chờ duyệt, đã duyệt, đã phát hành, đã xác nhận nhận |
| Bản phát hành | Mã gói giải đáp, hồ sơ được sửa, ngày hiệu lực |
| Liên kết bằng chứng | Quyết định, bản phát hành, xác nhận nhận và việc phải kiểm tra lại |

Bản giải đáp gửi chung không cần công khai bên đã đặt câu hỏi. Nhật ký nội bộ vẫn giữ nguồn để kiểm tra. Nếu nhiều bên hỏi cùng ý, có thể gộp vào một câu trả lời chung nhưng phải giữ liên kết từ các mã câu hỏi nguồn đến mục giải đáp hợp nhất.

“Đã duyệt” chưa phải “đã phát hành”. “Đã phát hành” cũng chưa phải “tất cả các bên đã nhận và đang dùng đúng bản”. Tách trạng thái giúp nhận ra việc còn tồn thay vì đóng câu hỏi quá sớm.

## 6. Viết câu trả lời có thể kiểm chứng

Một câu trả lời hữu ích cần nêu được: **đối tượng áp dụng, hành vi mong đợi, điều không được phép và bằng chứng cần nhận**.

### 6.1. Ví dụ Q-001: dùng chung số liên hệ có phải khách trùng?

**Câu hỏi:** “B01 và N02 dùng chung số liên hệ. Có cần tự gộp hai hồ sơ này không?”

**Câu trả lời chưa đủ:** “Hệ thống phải xử lý trùng tốt.”

**Dự thảo giải đáp dùng chung:**

> Trong dữ liệu kiểm tra, B01 và B03 có cùng mã thành viên TV20 là cặp được đề xuất gộp. N02 có mã TV21 và phải còn là khách riêng dù dùng chung số liên hệ với B01. Nhà cung cấp trình bày khóa đối chiếu, giới hạn và cấu hình cần có; không coi việc chung số liên hệ là bằng chứng đủ để gộp N02 vào B01. Kịch bản M2 phải thể hiện việc từ chối gộp nhầm và nhật ký tương ứng.

Câu trả lời này không áp đặt thuật toán dò trùng cho mọi dữ liệu thực tế. Nó làm rõ kết quả cần chứng minh trong tình huống đã cho. Nếu muốn mở rộng thành quy tắc gộp áp dụng toàn bộ 50.000 hồ sơ, BA cần khảo sát và phê duyệt quy tắc nghiệp vụ riêng, không suy rộng từ ba bản ghi demo.

### 6.2. Ví dụ Q-002: slide có thay thế demo M2 không?

**Câu hỏi:** “Có thể dùng slide mô tả quy trình phê duyệt thay cho chạy thử M2 không?”

**Dự thảo giải đáp dùng chung:**

> Slide hoặc cam kết có thể giải thích giải pháp, nhưng không đủ xác nhận M2 đạt. Cần chạy trên B01, B03, N02 với vai trò đề nghị và duyệt tách biệt; ghi phiên bản, người thao tác, dữ liệu đầu, kết quả thực, bằng chứng từ chối tự duyệt, từ chối gộp nhầm và kết quả sau gộp đúng. Người khác có thẩm quyền phải thực hiện phê duyệt.

Trong bộ hồ sơ hiện tại, B mới có cam kết cho M2. Ghi “chưa chứng minh M2”, không ghi “đã đạt” và cũng không khẳng định sản phẩm chắc chắn không có chức năng. B chưa đủ điều kiện xếp hạng ở vòng này. Nếu có cơ hội kiểm chứng lại, điều kiện, mốc thời gian và cách xử lý kết quả phải theo cùng quy trình đã công bố, không ưu ái riêng một bên.

### 6.3. Ví dụ Q-003: “bàn giao dữ liệu” gồm những gì?

**Câu hỏi:** “M3 chỉ cần xuất danh sách khách hàng hay phải gồm lịch sử?”

**Dự thảo giải đáp dùng chung:**

> M3 yêu cầu xuất và nhập thử lại được khóa cũ, tương tác, lịch sử gộp và phê duyệt. Một tệp chỉ có danh sách khách hàng chưa đủ. Phiếu kiểm chứng phải ghi nhận kết quả nhập thử của chủ dữ liệu. RFQ cần thể hiện các phí liên quan đến xuất, bàn giao và rời hệ thống, kể cả khi mức phí là 0.

Ví dụ “trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất” là **một cam kết giả lập có thể đề xuất**, không phải mặc nhiên là điều kiện đã được duyệt. Nếu bổ sung vào yêu cầu chính thức, phải xử lý như thay đổi: xác nhận cách tính ngày làm việc, dấu mốc xác nhận yêu cầu, tiêu chí bàn giao đủ và người xác nhận nhập thử; sau đó phát hành cho cả ba bên. Bằng chứng đo gồm thời điểm xác nhận, thời điểm bàn giao và biên bản nhập thử của chủ dữ liệu.

## 7. Tạo một gói phát hành chung, không ba bản chỉnh tay

Một gói giải đáp có thể mang mã QA-01. Tên này là ví dụ quản lý phiên bản trong bài, không phải phiên bản thực đã phát hành.

Gói nên có:

1. **Trang thông tin phát hành:** mã gói, thời điểm phát hành, người phê duyệt, hồ sơ gốc áp dụng và những bản bị thay thế.
2. **Bảng câu hỏi và trả lời:** mã Q, nội dung đã ẩn thông tin nhận diện không cần thiết, câu trả lời được duyệt và mã yêu cầu liên quan.
3. **Danh sách thay đổi:** điều khoản trước/sau, lý do, ảnh hưởng đến demo, giá, lịch trình và tiêu chí.
4. **Hồ sơ sửa đổi nếu có:** RFP/RFQ và phụ lục liên quan ở bản mới; không chỉ gửi một câu trả lời trong khi biểu mẫu chào giá vẫn giữ phạm vi cũ.
5. **Hướng dẫn phản hồi:** bên nhận phải xác nhận phiên bản, chỉ ra ảnh hưởng đến hồ sơ đã nộp và dùng phiên bản nào khi demo hoặc nộp lại.

Không gửi cho A một bảng tính, B một đoạn chat và C một lời giải thích qua điện thoại rồi xem là đã thông báo tương đương. Có thể dùng những kênh chuyển khác nhau nếu cần, nhưng **nội dung chính thức, phiên bản áp dụng và cơ hội phản hồi phải tương đương**. Trao đổi miệng làm thay đổi cách hiểu cần được ghi lại, duyệt và đưa vào bản phát hành chung trước khi dùng để đánh giá.

### Bảng xác nhận tiếp nhận

| Bên | Gói cần nhận | Tài liệu áp dụng | Thời điểm gửi/nhận | Phiên bản bên nhận xác nhận | Việc còn mở |
|---|---|---|---|---|---|
| A | QA-01 | RFP, RFQ và phụ lục được liệt kê trong gói | Ghi thực tế | Ghi đúng mã bản | Chưa nhận xác nhận thì theo dõi |
| B | QA-01 | Cùng danh mục với A | Ghi thực tế | Ghi đúng mã bản | Kiểm tra có dùng bản cũ để chuẩn bị M2 không |
| C | QA-01 | Cùng danh mục với A | Ghi thực tế | Ghi đúng mã bản | Ghi ảnh hưởng nếu có |

Không điền “đã nhận” chỉ vì hệ thống gửi không báo lỗi. Cần có bằng chứng phù hợp với kênh chính thức của đợt mua sắm. Nếu một bên chưa nhận được, mua hàng xử lý việc giao nhận và đánh giá có cần điều chỉnh mốc chung hay không; BA không tự coi việc thiếu xác nhận là bằng chứng bên đó không đáp ứng chức năng.

## 8. Khi phát hiện sai sót sau phát hành

Không lặng lẽ sửa tệp mang cùng mã phiên bản. Cách đó khiến hai người giữ hai nội dung khác nhau nhưng đều tin rằng mình có bản mới nhất.

Quy trình xử lý:

1. Ghi lỗi, nguồn phát hiện và điều khoản bị ảnh hưởng.
2. Xác định là lỗi trình bày hay thay đổi nghĩa. Một lỗi số tài khoản, phạm vi xuất dữ liệu hoặc điều kiện M2 có thể ảnh hưởng giá và demo dù chỉ sai một dòng.
3. Duyệt nội dung sửa và đánh giá ảnh hưởng đến mọi bên.
4. Phát hành bản mới có danh sách thay đổi; nêu rõ bản cũ bị thay thế ở điểm nào.
5. Thu lại xác nhận tiếp nhận và, nếu cần, yêu cầu cập nhật báo giá hoặc chạy lại kịch bản theo điều kiện chung.
6. Lưu bản cũ để truy vết, nhưng đánh dấu hết hiệu lực; không xóa lịch sử.

Bộ trọng số kỹ thuật, hỗ trợ, giá đã công bố trong tình huống là **50%, 20%, 30%**. Không thay bằng **60%, 20%, 20%** chỉ vì đã thấy kết quả chấm và muốn một bên khác đứng đầu. Bộ sau chỉ phục vụ phân tích độ nhạy của bài giả lập, không thay bộ ra quyết định đã công bố. Nếu một thay đổi tiêu chí thực sự được đề xuất trong đợt mua sắm, nó cần được xử lý công khai theo thẩm quyền và quy trình thay đổi, không ẩn dưới dạng giải đáp.

## 9. Xử lý thông tin riêng và câu hỏi đến muộn

### Thông tin riêng của nhà cung cấp

Nhật ký có thể chứa kiến trúc độc quyền, đơn giá thương lượng hoặc dữ liệu hạn chế chia sẻ. Không gửi nguyên văn toàn bộ nhật ký nội bộ cho ba bên.

- Tách phần mô tả giải pháp, đơn giá và tên bên gửi khỏi câu hỏi chung.
- Chỉ đưa vào bản chung nội dung cần thiết để mọi bên hiểu cùng yêu cầu.
- Nếu ẩn danh vẫn làm lộ giải pháp riêng, viết lại câu trả lời ở mức yêu cầu nghiệp vụ và nhờ mua hàng kiểm tra trước phát hành.
- Giữ hồ sơ riêng và bằng chứng thẩm định với đúng người được phép truy cập.

Công bằng không có nghĩa mọi bên được đọc hồ sơ thương mại của nhau. Công bằng là cùng biết điều kiện mua sắm và cùng được đánh giá theo điều kiện ấy.

### Câu hỏi đến sau mốc tiếp nhận

Không tự hứa trả lời riêng để “giúp kịp demo”. Mua hàng áp dụng quy định của đợt mua sắm; BA đánh giá câu hỏi có chỉ ra một điểm mơ hồ ảnh hưởng tất cả các bên hay không. Nếu cần sửa hồ sơ, cơ quan có thẩm quyền quyết định bản sửa và lịch chung. Ghi cả quyết định không sửa, lý do và thông báo liên quan.

Một câu hỏi chưa được trả lời không được âm thầm chuyển thành giả định riêng khi chấm điểm. Đưa điểm còn mở vào danh sách cần quyết định; nếu ảnh hưởng khả năng so sánh, giải quyết trước khi hội đồng dùng kết quả đó.

## 10. Liên kết giải đáp với demo và điều kiện xếp hạng

Giải đáp chỉ có giá trị thực tế khi đi tới phiếu demo và phiếu đánh giá.

| Chuỗi truy vết | Ví dụ cần giữ |
|---|---|
| Câu hỏi → yêu cầu | Q-002 liên kết M2 và điều khoản bằng chứng trong RFP |
| Yêu cầu → ca kiểm chứng | M2 có ca từ chối tự duyệt, từ chối gộp nhầm N02 và gộp đúng B01–B03 |
| Ca kiểm chứng → bằng chứng | Phiên bản, người thao tác, dữ liệu đầu, mong đợi, thực tế, liên kết bằng chứng và người xác nhận |
| Bằng chứng → việc còn mở | B chỉ có slide: ghi rõ phần đã giải thích và phần cần chạy lại, không đánh dấu toàn bộ M2 đạt |
| Kết quả → điều kiện xếp hạng | Chỉ bên chứng minh đạt cả M1–M3 mới được chấm xếp hạng |
| Kết quả → nghiệm thu | Truy M2 tới ca từ chối tự duyệt và biên bản nghiệm thu tương ứng |

Trong hồ sơ giả lập, A và C đạt cả ba kịch bản; B mới cam kết M2 nên chưa được xếp hạng ở vòng hiện tại. Điểm kỹ thuật hoặc giá hấp dẫn không bù được việc chưa chứng minh điều kiện bắt buộc. Nếu kiểm chứng lại làm thay đổi trạng thái, phải lưu bằng chứng mới và cách chấp nhận kết quả theo quy trình chung, không sửa xóa biên bản trước đó.

## 11. Bài thực hành

Dùng đúng tình huống và M1–M3 ở mục 2. Không gửi câu hỏi cho nhà cung cấp thật; mọi tài liệu dưới đây là sản phẩm mô phỏng.

### Đề bài

Giả sử mua hàng nhận bốn câu hỏi:

1. Q-001: “B01 và N02 chung số liên hệ, chúng tôi có phải gộp hai hồ sơ này không?”
2. Q-002: “Đối với M2, slide mô tả luồng duyệt có được tính là hoàn thành demo không?”
3. Q-003: “M3 có bao gồm lịch sử gộp, phê duyệt và nhập thử không; phí bàn giao cần ghi ở đâu?”
4. Q-004: “Có thể bổ sung cam kết bàn giao đủ dữ liệu trong hai ngày làm việc sau khi xác nhận yêu cầu xuất không?”

Hãy tạo các đầu ra sau:

- Nhật ký bốn câu hỏi, có phân loại, mã yêu cầu, dự thảo trả lời, ảnh hưởng và người cần xác nhận. Các thông tin chưa có như ngày nhận hoặc người phê duyệt phải để “chưa cung cấp”, không bịa thành sự kiện đã xảy ra.
- Một gói giải đáp chung QA-01, không lộ bên đặt câu hỏi; chỉ rõ phần nào còn chờ phê duyệt và chưa có hiệu lực.
- Bảng phát hành cho A, B, C với cùng danh mục hồ sơ và cột bằng chứng nhận. Để trống dữ kiện chưa phát sinh thay vì khẳng định đã gửi hoặc đã nhận.
- Một mục việc còn mở cho B vì M2 hiện chỉ có cam kết/slide; liên kết đến các ca cần chạy lại và cách xác nhận điều kiện bắt buộc.
- Một ghi chú xử lý thay đổi nếu Q-004 được chấp thuận: tài liệu cần cập nhật, dấu mốc đo, người xác nhận và ảnh hưởng đến báo giá, lịch phản hồi.

### Tự đối chiếu

Một phương án tốt phải thể hiện được:

- Q-001 giữ N02 riêng, không suy “chung liên hệ là cùng khách”; B01–B03 là cặp gộp đúng trong dữ liệu kiểm tra.
- Q-002 không hạ chuẩn M2 để hợp thức hóa slide. Sau gộp đúng còn hai khách, tổng 9 tương tác; kiểm chứng vai trò đề nghị và duyệt tách biệt, cùng nhật ký các lần từ chối.
- Q-003 giữ đủ phạm vi M3 và cùng RFQ cho 100 tài khoản, 36 tháng, di chuyển, hỗ trợ, bàn giao; khoản loại trừ và thuế tách riêng.
- Q-004 là đề xuất thêm cam kết thời gian, chưa được tính là điều kiện có hiệu lực. Cần quyết định chính thức và phát hành chung nếu được duyệt.
- QA-01 không có câu trả lời chưa duyệt được trình bày như yêu cầu chính thức; một phiên bản duy nhất đi tới cả ba bên.
- B chưa đủ điều kiện xếp hạng ở vòng hiện tại. Không lấy cam kết, điểm kỹ thuật dự kiến hoặc giá thấp thay cho bằng chứng đạt M2.
- Nhật ký vẫn phân biệt người soạn, người phê duyệt, người phát hành và người xác nhận nhận; không ghi nhận sự kiện gửi/nhận chưa xảy ra.

## 12. Checklist trước khi bàn giao cho hội đồng

- [ ] Mọi câu hỏi ảnh hưởng yêu cầu chung đều có mã, quyết định và liên kết tới điều khoản áp dụng.
- [ ] Các sửa đổi nghĩa, phạm vi, lịch hoặc tiêu chí đã được xử lý như thay đổi, không giấu trong email riêng.
- [ ] A, B, C nhận cùng nội dung chính thức và có bằng chứng nhận đúng phiên bản.
- [ ] Bản cũ được đánh dấu hết hiệu lực; không có hai nội dung khác nhau dùng cùng mã bản.
- [ ] Thông tin mật của từng bên không nằm trong bản giải đáp chung.
- [ ] Phiếu demo và báo giá tham chiếu đúng phiên bản; các điểm cần chạy lại có người phụ trách.
- [ ] Điều kiện bắt buộc được kiểm tra trước xếp hạng; bộ trọng số đã công bố được giữ nguyên khi ra quyết định.

**Điểm cần nhớ:** Câu trả lời chỉ trở thành nền tảng đánh giá đáng tin khi đã được duyệt, phát hành nhất quán và truy được tới bằng chứng. Một bản giải đáp đúng nhưng chỉ một nhà cung cấp nhận được vẫn chưa tạo ra một quy trình lựa chọn có thể đối chiếu.
