# Public interest: xử lý dữ liệu vì lợi ích công cộng và trách nhiệm giải trình

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **public interest** (lợi ích công cộng) trong bảo vệ dữ liệu và nhận ra vì sao một hoạt động “có ích cho cộng đồng” chưa tự tạo căn cứ được phép xử lý dữ liệu.
2. Phân biệt **mục đích phục vụ lợi ích công**, **nhiệm vụ vì lợi ích công được pháp luật giao**, **căn cứ xử lý dữ liệu**, **nghĩa vụ pháp lý** và **lợi ích chính đáng của tổ chức**.
3. Phân tích tính cần thiết và tương xứng của hoạt động xử lý theo mục đích, phạm vi trường dữ liệu, đối tượng bị ảnh hưởng, bên nhận và thời hạn.
4. Thiết kế bảng liên kết giữa **căn cứ xử lý**, **purpose ID**, **classification**, **labeling**, **masking**, **sharing**, **retention** và **deletion**.
5. Mô tả bằng chứng và các kiểm soát trách nhiệm giải trình cần có trước, trong và sau khi xử lý.
6. Đánh giá tình huống thực tế về cung cấp dịch vụ công, thống kê dịch tễ, xử lý của nhà thầu, phân tích AI và sử dụng dữ liệu thứ cấp.

> **Câu hỏi trọng tâm:** Tổ chức đang xử lý dữ liệu để hoàn thành **nhiệm vụ công nào**, dựa trên **cơ sở được xác lập ra sao**, và vì sao **từng trường, từng thao tác, từng bên nhận và từng khoảng thời gian** lại cần thiết?

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đây là một bài thuộc nhóm **Cơ sở và trách nhiệm**. Quyết định về căn cứ xử lý phải được nối với kiểm kê, phân loại và gắn nhãn dữ liệu, giới hạn thu thập, masking, phạm vi chia sẻ, retention, xóa, log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Public interest là gì?

**Public interest** thường được hiểu là **lợi ích của cộng đồng hoặc xã hội**, ví dụ an toàn công cộng, y tế cộng đồng, dịch vụ công, bảo vệ môi trường hoặc các chức năng quản lý do pháp luật xác định.

Trong bảo vệ dữ liệu, cần tách ít nhất ba tầng:

- **Lợi ích công ở góc độ mục tiêu:** hoạt động hướng tới một lợi ích xã hội cụ thể.
- **Nhiệm vụ công ở góc độ thẩm quyền:** một chủ thể được giao hoặc được phép thực hiện nhiệm vụ đó trong điều kiện pháp luật áp dụng.
- **Căn cứ xử lý dữ liệu:** điều kiện cụ thể cho phép một hoạt động xử lý những loại dữ liệu nhất định, với mục đích, phạm vi và biện pháp bảo vệ tương ứng.

Ba tầng có liên hệ nhưng **không đồng nhất**. Nói “phân tích dữ liệu để giảm ùn tắc giao thông” chỉ mới nêu mục tiêu. Chưa thể kết luận rằng một công ty có thể thu lịch sử di chuyển chính xác của toàn bộ người dùng rồi bán cho các bên khác.

### 1.1. Ví dụ gần gũi

Một cơ quan có nhiệm vụ điều phối nguồn lực khi xảy ra thiên tai muốn biết có bao nhiêu hộ cần hỗ trợ ở từng khu vực. Hoạt động có thể phục vụ lợi ích công. Tuy nhiên, nhóm triển khai vẫn phải xác định:

1. Cơ quan hoặc đơn vị thực hiện có **nhiệm vụ và thẩm quyền** nào theo quy định áp dụng?
2. Đầu ra thực tế là **tổng số hộ theo địa bàn** hay **danh sách hộ cần đến tận nơi**?
3. Có cần họ tên, số liên hệ, địa chỉ chính xác hoặc thông tin sức khỏe của từng người không?
4. Đơn vị nào nhận dữ liệu cá nhân và chỉ trong thời gian nào?
5. Những thông tin nào có thể tổng hợp, che bớt, xóa hoặc hạn chế sau khi hoàn thành nhiệm vụ?

Một mục tiêu công ích vẫn cần thiết kế giảm dữ liệu và bảo vệ phù hợp.

### 1.2. Vì sao phải cẩn trọng với từ “công cộng”?

“Có ích cho nhiều người”, “được truyền thông ủng hộ”, “có tài trợ nhà nước” và “được một cơ quan công sử dụng” không tự động biến mọi thao tác xử lý thành nhiệm vụ công có căn cứ hợp lệ. Tính chất chủ thể, nhiệm vụ được giao và các điều kiện xử lý phải được xác minh **đối với từng hoạt động**.

Đặc biệt, một doanh nghiệp tư nhân cung cấp phần mềm cho cơ quan nhà nước **không mặc nhiên có thẩm quyền tự dùng dữ liệu nhận được cho mục đích riêng**. Cần xác định vai trò, thỏa thuận, hướng dẫn và cơ sở cho từng hoạt động xử lý.

## 2. Phân biệt các thuật ngữ pháp lý và quản trị

| Khái niệm | Câu hỏi chính | Điều cần tránh nhầm |
|---|---|---|
| **Public interest** | Mục tiêu xã hội/cộng đồng được phục vụ là gì? | Mục tiêu tốt không tự trao quyền thu mọi dữ liệu |
| **Public task / exercise of official authority** | Nhiệm vụ vì lợi ích công hoặc quyền lực công nào được giao cho chủ thể? | Không suy ra chỉ từ việc đơn vị có liên quan chính quyền |
| **Lawful basis** | Căn cứ nào cho phép hoạt động xử lý theo pháp luật áp dụng? | Không đồng nhất với mô tả mục tiêu |
| **Legal obligation** | Nghĩa vụ pháp lý cụ thể nào yêu cầu xử lý? | Khác với xử lý để thực hiện một nhiệm vụ công |
| **Legitimate interests** | Theo khuôn khổ có quy định, lợi ích của một bên có đáp ứng điều kiện làm căn cứ không? | Không tự động là public interest |
| **Consent** | Sự đồng ý có được dùng làm điều kiện xử lý cho mục đích đã nêu không? | Không phải lời giải chung cho mọi xử lý công vụ |
| **Data necessity / proportionality** | Có cần trường và mức chi tiết đó để đạt mục đích không? | Một căn cứ xử lý không biện minh cho thu thập quá mức |
| **Accountability** | Ai chịu trách nhiệm và bằng chứng thực thi ở đâu? | Một ô đánh dấu “compliant” chưa đủ |

### 2.1. Ví dụ tham chiếu GDPR

Trong **GDPR** của Liên minh châu Âu, Điều 6(1)(e) đề cập xử lý cần thiết để thực hiện **nhiệm vụ vì lợi ích công** hoặc **thực thi quyền lực công** được giao cho bên kiểm soát dữ liệu. Cơ sở cho việc xử lý theo hướng này phải được xác lập trong pháp luật có liên quan theo Điều 6(3).

Điều đó **khác** với Điều 6(1)(f), liên quan tới căn cứ **legitimate interests**. Đây là các căn cứ khác nhau, với điều kiện áp dụng khác nhau; không nên chọn chỉ vì tên nghe gần nhau.

Nếu xử lý **các nhóm dữ liệu đặc biệt** theo GDPR, cần xem xét **thêm** quy tắc liên quan, chẳng hạn các trường hợp ngoại lệ có điều kiện tại Điều 9. Khái niệm **substantial public interest** trong Điều 9(2)(g) không đồng nghĩa có thể bỏ qua yêu cầu về căn cứ xử lý tại Điều 6, tính cần thiết hoặc bảo vệ dữ liệu. Các trường hợp như y tế công cộng hoặc nghiên cứu còn có quy định và điều kiện riêng.

Đây là ví dụ giải thích thuật ngữ của một khuôn khổ cụ thể, **không phải danh sách căn cứ áp dụng mặc định tại Việt Nam hoặc mọi quốc gia**. Khi thiết kế hệ thống, phải xác định luật, loại chủ thể, loại dữ liệu, thẩm quyền và quy định thực sự áp dụng theo từng bối cảnh. Không tự gán một mã luật mẫu thành phê duyệt pháp lý thực tế.

### 2.2. Ba ví dụ để phân biệt căn cứ

- **Cơ quan công được giao nhiệm vụ quản lý một hoạt động:** có thể cần đánh giá căn cứ liên quan tới nhiệm vụ công theo hệ thống pháp luật áp dụng.
- **Tổ chức phải nộp một báo cáo theo nghĩa vụ được xác định:** có thể phải xem căn cứ liên quan tới nghĩa vụ pháp lý thay vì mặc định là nhiệm vụ công.
- **Doanh nghiệp muốn phân tích dịch vụ của mình để tăng doanh thu:** lợi ích của doanh nghiệp không tự trở thành nhiệm vụ công; phải đánh giá căn cứ phù hợp khác, mục đích và giới hạn dữ liệu.

**Kết luận pháp lý luôn phụ thuộc tình huống.** Vai trò của người thiết kế là mô tả đúng hoạt động và cung cấp bằng chứng để bộ phận có thẩm quyền đánh giá, sau đó thực thi quyết định trong phần mềm.

## 3. Điều kiện đánh giá một hoạt động được đề xuất là vì lợi ích công

Khi nhận đề xuất, nên dùng các nhóm câu hỏi sau.

### 3.1. Nhiệm vụ và thẩm quyền có thể xác minh

- **Ai** đề xuất và **ai** thực sự quyết định cách xử lý?
- Nhiệm vụ được mô tả ở văn bản/quy định nào?
- Nhiệm vụ áp dụng cho nhóm đối tượng, địa bàn và khoảng thời gian nào?
- Những thao tác thu, kết hợp, chia sẻ hoặc công bố dữ liệu nào nằm trong phạm vi?
- Đơn vị triển khai là chủ thể quyết định hay chỉ là nhà cung cấp xử lý theo chỉ dẫn?

Nếu không có tài liệu đủ rõ, đánh dấu **NEEDS_LEGAL_REVIEW** hoặc trạng thái tương đương. Không triển khai đường truy cập mới chỉ dựa vào câu “phục vụ cộng đồng”.

### 3.2. Mục đích và kết quả phải cụ thể

Nên viết mục đích gắn với một kết quả kiểm chứng được:

- “Tổng hợp số vụ tai nạn theo tuyến đường và tháng để ưu tiên biện pháp an toàn”.
- “Liên hệ các hộ đủ điều kiện trong khu vực có cảnh báo thiên tai để hỗ trợ sơ tán”.
- “Tạo báo cáo số ca bệnh theo địa bàn theo phạm vi nhiệm vụ và quy định áp dụng”.

“Dùng mọi dữ liệu sẵn có để tạo giá trị xã hội” là mô tả quá rộng. Từ một mục đích quá rộng, không thể giới hạn trường thu, bên nhận hoặc thời hạn lưu một cách nhất quán.

### 3.3. Tính cần thiết và tương xứng

Hỏi từng trường:

1. Nếu bỏ trường này, nhiệm vụ có thể hoàn thành bằng cách khác không?
2. Có thể dùng dữ liệu tổng hợp, đã giảm nhận diện, mã tham chiếu hoặc chỉ báo thay bản rõ không?
3. Có cần thông tin cá nhân từng người hay chỉ thống kê theo nhóm?
4. Có cần dữ liệu chính xác đến số nhà hay chỉ quận/phường?
5. Có cần thu liên tục hay theo đợt/sự kiện?
6. Có cần truy cập mọi bản ghi hay chỉ những đối tượng thuộc phạm vi nhiệm vụ?
7. Có cần giữ dữ liệu gốc sau khi hoàn thành bước xử lý không?

**Proportionality (tính tương xứng)** còn yêu cầu nhìn vào mức độ can thiệp và tác động tới người liên quan so với mục tiêu đạt được, cùng những biện pháp bảo vệ khả thi. Một mục tiêu công ích không phải giấy phép mặc định để thực hiện giám sát cá nhân ở mức tối đa.

### 3.4. Minh bạch, quyền của người liên quan và giới hạn sử dụng

Xác định nghĩa vụ thông tin, quyền được thực hiện và những giới hạn hoặc ngoại lệ có thể áp dụng theo khuôn khổ pháp luật cụ thể. Không mặc định mọi quyền hoặc mọi ngoại lệ đều giống nhau giữa các căn cứ xử lý.

Dữ liệu thu để quản lý thiên tai không tự động được dùng cho quảng cáo, chấm điểm thương mại hoặc huấn luyện mô hình vì những mục đích khác. **Sử dụng thứ cấp** phải được đánh giá theo tính phù hợp, căn cứ và biện pháp bảo vệ riêng.

### 3.5. Vai trò và trách nhiệm giải trình

Bản quyết định cần cho biết:

- Ai xác định mục đích và phương tiện xử lý?
- Ai chỉ thực hiện theo chỉ dẫn?
- Ai sở hữu asset dữ liệu và hệ thống?
- Ai phê duyệt căn cứ, phạm vi, điều kiện chia sẻ và retention?
- Ai xử lý yêu cầu liên quan tới dữ liệu và sai lệch thực thi?
- Ai có thẩm quyền dừng, sửa hoặc thu hồi một mục đích xử lý?

Không dùng chung một nhãn **owner** để thay thế tất cả trách nhiệm nếu thực tế các vai trò khác nhau.

## 4. Quy trình kiểm tra public interest trước khi triển khai

~~~mermaid
flowchart TD
    A["Yêu cầu xử lý vì mục đích công"] --> B["Mô tả nhiệm vụ, đầu ra, người chịu trách nhiệm"]
    B --> C["Xác minh thẩm quyền và điều kiện xử lý áp dụng"]
    C --> D{"Căn cứ và phạm vi đã rõ?"}
    D -- "Chưa" --> X["Yêu cầu rà soát pháp lý/chính sách; chưa mở luồng mới"]
    D -- "Rõ" --> E["Kiểm kê nguồn, loại dữ liệu, các bên nhận"]
    E --> F["Kiểm tra necessary data và phương án ít dữ liệu"]
    F --> G["Đánh giá rủi ro, classification và tác động"]
    G --> H["Thiết kế quyền, masking, sharing, retention, xóa"]
    H --> I{"Owner và vai trò có thẩm quyền phê duyệt?"}
    I -- "Chưa" --> X
    I -- "Đã" --> J["Ghi purpose registry và chính sách có phiên bản"]
    J --> K["Kiểm thử quyền, dữ liệu thừa, log và bản sao"]
    K --> L["Vận hành, theo dõi, audit và rà soát"]
    L --> M{"Có thay đổi mục đích, nguồn, người nhận?"}
    M -- "Có" --> B
    M -- "Không" --> L
~~~

### Bước 1 — Mô tả hoạt động công và ranh giới

Lập **purpose statement** nêu nhiệm vụ, đầu ra, đối tượng được phục vụ, hoạt động xử lý và điểm kết thúc. Liệt kê các nguồn dữ liệu dự kiến, người nhận và khu vực hoạt động.

Ví dụ tốt: “Tổng hợp các chỉ số cần thiết theo khu vực để điều phối điểm hỗ trợ khi xảy ra ngập lụt; chỉ cung cấp danh sách liên hệ của những hộ cần hỗ trợ trực tiếp cho nhóm đã được phân công”.

Ví dụ thiếu căn cứ: “Thu thập mọi thông tin hộ dân để phân tích khi có nhu cầu”.

### Bước 2 — Gắn tham chiếu căn cứ và xác nhận thẩm quyền

Tham chiếu văn bản/nhiệm vụ thực tế, phiên bản, phạm vi áp dụng và quyết định đánh giá nội bộ có thẩm quyền. Phân biệt cơ sở giao nhiệm vụ với quy tắc cho phép xử lý **loại dữ liệu cụ thể**, nhất là dữ liệu nhạy cảm hoặc dữ liệu có điều kiện bổ sung.

Nếu căn cứ chưa xác minh, phải ghi rõ **chưa phê duyệt**. Thông tin này không nên được thay bằng một chuỗi tùy ý như “PUBLIC_INTEREST=TRUE”.

### Bước 3 — Xác định dữ liệu tối thiểu

Tạo bảng theo **purpose → field → operation → recipient → retention**, đánh dấu REQUIRED, CONDITIONAL, NOT_NECESSARY hoặc NEEDS_REVIEW. Xem cả dữ liệu ở log, file xuất, event, backup và hệ thống đối tác.

### Bước 4 — Phân loại và đánh giá tác động

Đánh giá mức nhạy cảm của dữ liệu nguồn, khả năng nhận diện, dữ liệu dẫn xuất, rủi ro khi kết hợp, quy mô và hậu quả nếu bị truy cập sai. Nếu hoạt động có rủi ro cao theo tiêu chí áp dụng, thực hiện đánh giá tác động và các bước bổ sung cần thiết trước khi đưa vào vận hành.

Không hạ classification chỉ vì mục đích phục vụ cộng đồng. **Thông tin sức khỏe hoặc địa chỉ cần liên hệ trong tình huống khẩn cấp vẫn có thể rất nhạy cảm**.

### Bước 5 — Thiết kế kiểm soát và phê duyệt

Áp dụng danh sách trường cho phép, phân quyền theo nhiệm vụ và phạm vi bản ghi, che dữ liệu khi đủ dùng, giới hạn bên nhận, mục đích và thời gian xử lý; giữ bằng chứng lựa chọn giải pháp ít dữ liệu.

### Bước 6 — Kiểm thử và giám sát

Kiểm thử người không có nhiệm vụ, một đơn vị ngoài phạm vi địa bàn hoặc một consumer mới có bị chặn không; kiểm tra dữ liệu thừa trong payload và bản sao; xác minh việc ngừng xử lý và xóa khi điều kiện không còn.

## 5. Ví dụ xuyên suốt: hệ thống hỗ trợ cộng đồng khi thiên tai

**Giả định học thuật:** một cơ quan được giao nhiệm vụ tổ chức hỗ trợ cư dân trong đợt thiên tai. Một nhà cung cấp công nghệ được thuê vận hành phần mềm đăng ký hỗ trợ. Việc căn cứ nào áp dụng trong thực tế phải do người có thẩm quyền kiểm tra theo quy định hiện hành; không suy ra từ ví dụ này.

Các chức năng được đề xuất:

- **A — Thống kê:** tổng hợp số hộ cần hỗ trợ theo khu vực để phân bổ nguồn lực.
- **B — Điều phối tại chỗ:** cung cấp thông tin liên hệ và địa điểm của hộ đã được xác định cần hỗ trợ cho đội được phân công.
- **C — Báo cáo công khai:** công bố thống kê tình hình hỗ trợ theo khu vực.
- **D — Khai thác thương mại:** nhà cung cấp muốn dùng số điện thoại thu được để gửi quảng cáo dịch vụ riêng.

### 5.1. Xác định mục đích và dữ liệu theo hoạt động

| Chức năng | Kết quả cần tạo | Dữ liệu có thể cần | Dữ liệu có thể giảm/loại |
|---|---|---|---|
| **A. Phân bổ nguồn lực** | Số hộ và nhu cầu theo địa bàn | Mã địa bàn, nhóm nhu cầu, số hộ | Không xuất số liên hệ hoặc địa chỉ chi tiết vào báo cáo tổng |
| **B. Hỗ trợ tại chỗ** | Tìm đúng hộ và liên hệ khi cần | Địa điểm đủ để đến nơi, kênh liên lạc phù hợp, định danh trường hợp | Không hiển thị toàn bộ lịch sử của hộ khác; chỉ đội được giao |
| **C. Báo cáo công khai** | Chỉ số tổng hợp phục vụ minh bạch | Số liệu theo nhóm, mức tổng hợp đã đánh giá | Không công bố danh sách cá nhân, vị trí chính xác hoặc nhóm quá nhỏ có nguy cơ nhận diện |
| **D. Tiếp thị của nhà thầu** | Gửi thông điệp thương mại | Đề xuất tách biệt, chưa có căn cứ trong nhiệm vụ hỗ trợ | Không được mặc nhiên tái sử dụng số điện thoại chỉ vì nhà thầu đang vận hành hệ thống |

Ví dụ cho thấy **cùng một nguồn dữ liệu** nhưng nhu cầu và điều kiện xử lý của từng chức năng rất khác nhau.

### 5.2. Thiết kế phân loại minh họa

Tổ chức có thể thiết kế một taxonomy nội bộ như:

| Nhóm dữ liệu | Mức gợi ý tùy đánh giá | Lý do và kiểm soát |
|---|---|---|
| Báo cáo tổng số hộ ở quy mô đủ lớn | INTERNAL hoặc mức phù hợp sau review | Đánh giá nguy cơ suy luận, kiểm soát tính toàn vẹn trước công bố |
| Địa chỉ cụ thể và kênh liên hệ của hộ | CONFIDENTIAL | Phân quyền theo đội được giao, masking khi không cần bản rõ |
| Thông tin về tình trạng sức khỏe hoặc nhu cầu hỗ trợ đặc thù | Mức cao phù hợp đánh giá, có thể RESTRICTED | Giới hạn dữ liệu tối thiểu, chỉ vai trò thực sự cần xem; kiểm tra điều kiện bổ sung |
| Bí mật truy cập hệ thống | RESTRICTED | Secret manager, không ghi vào log, kiểm soát vòng đời |

**PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED** ở đây chỉ là ví dụ phân mức nội bộ, không phải thang phân loại bắt buộc của bất cứ luật nào.

Với báo cáo tổng hợp, phải xem khả năng **tái nhận diện từ nhóm nhỏ, khu vực ít cư dân hoặc kết hợp nguồn khác** trước khi công bố. Dữ liệu tổng hợp không mặc nhiên an toàn để phát hành công khai.

### 5.3. Phác họa luồng dữ liệu và biên tin cậy

~~~mermaid
flowchart LR
    U["Người dân / nguồn đăng ký"] -->|"Chỉ trường cần cho đăng ký"| API["Cổng tiếp nhận"]
    subgraph ORG["Vùng vận hành được kiểm soát"]
        API --> CORE["Hệ thống điều phối"]
        CORE --> DB[("Kho hồ sơ hạn chế")]
        CORE --> AGG["Dịch vụ tổng hợp"]
        CORE --> AUDIT["Log kỹ thuật đã giảm dữ liệu"]
    end
    CORE -->|"Hồ sơ thuộc địa bàn/nhiệm vụ"| TEAM["Đội hỗ trợ được phân công"]
    AGG -->|"Chỉ số tổng hợp đã được review"| PUB["Báo cáo công khai"]
    DB -->|"Sao lưu có kiểm soát"| BACKUP[("Kho backup")]
    VENDOR["Nhà thầu công nghệ"] -.->|"Truy cập theo nhiệm vụ được giao"| CORE
~~~

Bản đồ cần được bổ sung bằng danh sách các hệ thống thật, API, cột, bản sao, vùng lưu trữ và chủ sở hữu. Mũi tên **nhà thầu → hệ thống** biểu diễn quyền truy cập có điều kiện trong ví dụ, **không** có nghĩa nhà thầu được quyền dùng dữ liệu cho mục đích riêng.

### 5.4. Ma trận nhu cầu theo bên nhận

| Asset/field | Purpose ID | Bên nhận | Trạng thái necessity | Điều kiện |
|---|---|---|---|---|
| household_case_id | SUPPORT_CASE_MANAGEMENT | Bộ phận điều phối | REQUIRED | Xử lý đúng trường hợp |
| location_detail | FIELD_ASSISTANCE | Đội được phân công | CONDITIONAL | Cần đến tận nơi; giới hạn đúng địa bàn |
| contact_method | FIELD_ASSISTANCE | Đội được phân công | CONDITIONAL | Cần liên lạc để triển khai |
| support_category | RESOURCE_PLANNING | Dịch vụ tổng hợp | REQUIRED ở độ chi tiết đủ | Không đưa định danh cá nhân vào kết quả không cần |
| household_health_note | PUBLIC_SUMMARY | Báo cáo công khai | NOT_NECESSARY | Không xuất bản rõ |
| household_phone | VENDOR_MARKETING | Nhà thầu | NOT_APPROVED | Không dùng theo mục đích đề xuất khi chưa có căn cứ riêng |

**NOT_APPROVED** là trạng thái chính sách, không phải một mức phân loại. Mức phân loại bảo vệ dữ liệu và tính được phép sử dụng theo mục đích phải được quản lý riêng.

## 6. Đánh giá necessity: mục đích công ích không loại bỏ data minimization

Lỗi thiết kế thường gặp là lập luận rằng **vì phục vụ cộng đồng**, hệ thống phải lưu thật nhiều “để đề phòng tình huống khẩn cấp”. Điều đó có thể khiến dữ liệu được thu quá rộng, nhiều bên có quyền xem và không có điểm kết thúc.

Cách đánh giá phù hợp:

| Câu hỏi | Thiết kế thu quá mức | Hướng tối thiểu hóa |
|---|---|---|
| Cần thông báo hộ nào? | Thu tất cả số điện thoại của một vùng | Chỉ giữ kênh liên hệ của đối tượng thuộc phạm vi hoạt động cần thiết |
| Cần phân bổ nguồn lực? | Xuất danh sách chi tiết từng người cho mọi quản lý | Tạo bảng nhu cầu tổng hợp theo vùng |
| Cần xác minh điều kiện hỗ trợ? | Lưu toàn bộ tài liệu gốc ở mọi dịch vụ | Xem có thể dùng kết quả xác minh và bằng chứng tối thiểu được phép |
| Cần điều phối trong vài ngày? | Cho truy cập bản rõ vô thời hạn | Quyền theo ca/nhiệm vụ và cơ chế hết hạn |
| Cần kiểm tra lỗi phần mềm? | Ghi toàn bộ request chứa thông tin hộ | Log mã lỗi, trace ID, thời điểm và metadata cần thiết |
| Cần kiểm thử tải hệ thống? | Sao chép danh sách người thật sang staging | Dữ liệu tổng hợp nhân tạo với phân bố và trường hợp biên phù hợp |

Khi một trường thực sự cần, vẫn có thể giảm **độ chi tiết, số bản ghi, thời gian, tần suất và số bên được nhận**. Tối thiểu hóa không đơn giản là xóa bớt cột trong database.

### 6.1. Necessary data có tính điều kiện

Một số trường chỉ cần khi xảy ra điều kiện:

- Thông tin liên hệ: **khi cần liên hệ trực tiếp** và có phương thức phù hợp.
- Địa điểm chính xác: **khi phải tới tận nơi**; kế hoạch cấp vùng có thể chỉ cần vùng tổng hợp.
- Thông tin cần hỗ trợ đặc thù: **khi liên quan trực tiếp tới phương án trợ giúp được phép** và có kiểm soát bổ sung.
- Định danh người được hỗ trợ: cần cho một nghiệp vụ duy nhất nhưng không nhất thiết phải xuất trong báo cáo công khai.

Do đó nên ghi quan hệ **field + purpose + condition + recipient**, tránh nhãn chung **necessary=true** cho toàn bộ kho hồ sơ.

### 6.2. Tính tương xứng phải được kiểm thử

Nếu một công cụ thu liên tục tọa độ chính xác của mọi cư dân để tạo bản đồ nhu cầu theo quận, nhóm triển khai phải giải thích vì sao cách làm đó cần thiết và phương án ít xâm phạm hơn không đáp ứng được nhiệm vụ. Khi không có lý do đủ mạnh và điều kiện phù hợp, cần điều chỉnh phương án trước khi triển khai.

## 7. Accountability: trách nhiệm giải trình cần những bằng chứng nào?

**Accountability** là khả năng cho thấy tổ chức đã **xác định, phê duyệt, triển khai, giám sát và rà soát** các điều kiện xử lý, cùng bằng chứng để kiểm tra quyết định. Một mục đích công ích không giảm yêu cầu này; trong một số tình huống quy mô và tác động lớn, việc truy vết càng quan trọng.

### 7.1. Hồ sơ quyết định tối thiểu

| Trường thông tin | Vai trò |
|---|---|
| purpose_id, purpose_statement | Định danh mục đích và đầu ra cụ thể |
| public_task_reference | Tham chiếu nhiệm vụ/thẩm quyền được xác minh |
| legal_basis_assessment_id | Hồ sơ đánh giá căn cứ/điều kiện xử lý theo quy định áp dụng |
| controller/decision_maker | Bên quyết định mục đích và phương tiện theo cách xác định vai trò áp dụng |
| processor/recipient | Bên xử lý theo chỉ dẫn hoặc bên nhận được cho phép |
| data_assets, categories | Những trường/asset thực sự liên quan |
| necessity_by_field | Vì sao một trường là REQUIRED, CONDITIONAL hoặc không cần |
| classification, labeling | Mức bảo vệ và nhãn metadata |
| access, masking, sharing | Quyền, mức hiển thị, bên nhận và giới hạn |
| retention_policy_id, deletion_rule | Thời hạn và cách kết thúc xử lý |
| risk_assessment_id | Kết quả đánh giá rủi ro/tác động khi cần |
| approvals, effective_at, review_due | Người phê duyệt, ngày hiệu lực và lịch rà soát |
| evidence_links | Dẫn tới hợp đồng API, cấu hình, kiểm thử, bản đồ dữ liệu, audit |

Không điền một chuỗi như **PUBLIC_INTEREST_APPROVED** để thay cho việc kiểm tra căn cứ. Các tham chiếu phải nối tới hồ sơ có thật, trong phạm vi và thời điểm hiệu lực phù hợp.

### 7.2. Ví dụ metadata có cấu trúc

Mẫu dưới đây **không chứa dữ liệu cá nhân thật** và **không phải mẫu pháp lý bắt buộc**:

~~~yaml
purpose_id: DISASTER_FIELD_ASSISTANCE
purpose_statement: "Điều phối hỗ trợ trực tiếp cho hộ thuộc phạm vi nhiệm vụ"
decision_state: APPROVED
task_reference: TASK_REVIEW_EXAMPLE_01
legal_basis_assessment_id: LEGAL_REVIEW_EXAMPLE_01
decision_owner: public_service_data_owner
policy_version: "1.0"
sources:
  - assistance_registration
asset_rules:
  - field: household_case_id
    necessity: REQUIRED
    permitted_operations: [LOOKUP_ASSIGNED_CASE]
  - field: location_detail
    necessity: CONDITIONAL
    required_when: "assigned_team_needs_on_site_visit"
    permitted_operations: [READ_FOR_ASSIGNED_VISIT]
  - field: contact_method
    necessity: CONDITIONAL
    required_when: "approved_direct_contact_needed"
    permitted_operations: [CONTACT_FOR_ASSISTANCE]
excluded_from_public_output:
  - exact_address
  - contact_method
  - sensitive_notes
allowed_recipients:
  - authorized_dispatch_team
  - assigned_field_team
classification: CONFIDENTIAL
retention_policy_id: RET_FIELD_ASSISTANCE_EXAMPLE_V1
change_triggers:
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - NEW_FIELD
  - RETENTION_CHANGE
~~~

Giá trị **APPROVED** chỉ minh họa trạng thái trong một giả định đã được phê duyệt. Trong hệ thống thật, nó chỉ có ý nghĩa khi có hồ sơ chứng minh và kiểm soát thực tế. **Legal basis reference** nên được quản lý riêng với quyết định về mục đích; một mục đích có thể có các điều kiện xử lý cần xem khác nhau theo loại dữ liệu và hoạt động.

### 7.3. Dấu vết vận hành

Cần theo dõi ai đã **truy cập**, **thay đổi nhãn**, **xuất dữ liệu**, **phê duyệt bên nhận**, **kéo dài retention** hoặc **dừng mục đích**, trong giới hạn log được phép. Audit log nên có mã đối tượng, hành động, thời điểm, định danh tác nhân được kiểm soát và kết quả; tránh biến audit thành bản sao đầy đủ của nội dung nhạy cảm.

## 8. Roles: chủ thể ra quyết định và đơn vị xử lý theo nhiệm vụ

Trong dự án công ích có thể xuất hiện các nhóm:

| Vai trò thực tế | Trách nhiệm thường gặp |
|---|---|
| **Đơn vị có nhiệm vụ công/đơn vị quyết định** | Làm rõ nhiệm vụ, mục đích, phạm vi và điều kiện xử lý theo vai trò pháp lý thực tế |
| **Data owner** | Phê duyệt phạm vi dữ liệu và chính sách bảo vệ trong tổ chức |
| **System owner** | Xác minh hệ thống, giao diện, bản sao, quyền kỹ thuật và vận hành |
| **Nhà thầu xử lý** | Thực hiện đúng phạm vi chỉ dẫn/hợp đồng; bảo vệ, báo cáo sự cố và hỗ trợ vòng đời theo nghĩa vụ |
| **Đội hiện trường/đơn vị thụ hưởng dữ liệu** | Chỉ xử lý dữ liệu cần để thực hiện nhiệm vụ được giao |
| **Security/Privacy/Legal/Compliance** | Rà soát rủi ro, quy định, đánh giá tác động, điều kiện chia sẻ và hồ sơ |
| **Data steward** | Duy trì catalog, taxonomy, nhãn, lineage và chất lượng metadata |

Tên vai trò nghiệp vụ **không tự quyết định** vai trò pháp lý của tổ chức. Cần xem ai thực sự xác định mục đích và phương tiện xử lý, ai làm theo chỉ dẫn và quan hệ giữa các bên theo luật áp dụng.

### 8.1. Nhà thầu không có quyền mặc nhiên tái sử dụng dữ liệu

Giả sử doanh nghiệp công nghệ xử lý danh sách hộ để hỗ trợ cơ quan công. Doanh nghiệp không thể viện dẫn “dự án vì lợi ích công” để tự dùng danh sách đó cho quảng cáo, phát triển sản phẩm, đào tạo nhân viên hoặc huấn luyện AI theo mục đích riêng. Mỗi cách sử dụng mới cần đánh giá độc lập về vai trò, căn cứ, thỏa thuận, mục đích và dữ liệu cần thiết.

Khi hợp đồng dịch vụ kết thúc, bản đồ dữ liệu phải cho biết các bản sao đang ở đâu và nghĩa vụ trả lại, xóa hoặc hạn chế lưu thế nào theo quyết định có thẩm quyền.

## 9. Thực thi chính sách theo mục đích, nhiệm vụ và bản ghi

Hệ thống không nên chỉ dùng vai trò **PUBLIC_SERVICE_USER** để cấp quyền xem toàn bộ database. Cần kết hợp:

- Danh tính được xác thực.
- Nhiệm vụ và mục đích đã phê duyệt.
- Địa bàn, ca xử lý hoặc đối tượng được phân công.
- Thao tác được phép và mức dữ liệu thực sự cần.
- Thời điểm và trạng thái hiệu lực của nhiệm vụ.
- Phân loại, nhãn và điều kiện truy cập dữ liệu nhạy cảm.

Giả mã:

~~~text
function authorizePublicTaskAccess(actor, asset, purpose, operation, context):
    decision = purposeRegistry.lookup(asset.id, purpose)

    if decision is missing:
        return DENY_AND_REVIEW

    if decision.state != APPROVED or decision.isExpired():
        return DENY_AND_REVIEW

    if not decision.hasVerifiedTaskAndBasisReference():
        return DENY_AND_REVIEW

    if not actor.isAuthenticated or not actor.hasAssignedTask(context):
        return DENY

    if not actor.canPerform(operation, asset, purpose, context):
        return DENY

    if not context.matchesAllowedRegionAndCase():
        return DENY

    allowedFields = decision.fieldProjection(operation, context)
    return ALLOW_WITH_MINIMAL_FIELDS_AND_AUDIT(allowedFields)
~~~

Đây là **pseudocode minh họa**, không phải thư viện có thể triển khai nguyên văn. Trong hệ thống thật, purpose và nhiệm vụ phải đến từ **nguồn tin cậy**, không chấp nhận người gọi tự nhập chuỗi **PUBLIC_INTEREST** là đủ để vượt quyền.

### 9.1. Hạn chế dữ liệu ở đầu ra

Ví dụ:

| Người hoặc hệ thống | Cần kết quả gì? | Mức dữ liệu được truy cập |
|---|---|---|
| Nhóm phân bổ nguồn lực | Số hộ cần hỗ trợ theo khu vực | Bảng tổng hợp, không có thông tin nhận diện |
| Đội hỗ trợ trực tiếp | Danh sách trường hợp được phân công | Chỉ ID trường hợp, địa điểm và liên hệ cần thiết |
| Quản trị hệ thống | Tình trạng dịch vụ và lỗi | Metadata kỹ thuật, không tự xem toàn bộ hồ sơ |
| Cổng công bố số liệu | Chỉ số đã được phê duyệt | Thống kê đã xem xét rủi ro tái nhận diện |
| Nhà thầu bảo trì | Gỡ lỗi theo yêu cầu | Log đã redacted hoặc quyền giới hạn có giám sát |
| Một bên ngoài không có mục đích được duyệt | Không có đầu ra được phép | Từ chối |

Thực thi phải bao phủ API, truy vấn trực tiếp, warehouse, BI, file xuất, event bus và công cụ hỗ trợ, không dừng ở quyền màn hình.

## 10. Retention và xóa khi nhiệm vụ công kết thúc

Một nhiệm vụ có thể cần dữ liệu trong thời gian thực hiện nhưng không cần giữ toàn bộ dữ liệu sau đó. Đồng thời, có thể tồn tại nghĩa vụ lưu hồ sơ hoặc xử lý tranh chấp/kiểm toán được xác định riêng.

Cần tách các trạng thái:

| Trạng thái | Ý nghĩa | Kiểm soát |
|---|---|---|
| **ACTIVE_TASK** | Nhiệm vụ đang triển khai | Truy cập theo phân công và dữ liệu tối thiểu |
| **TASK_ENDED** | Nhu cầu xử lý thường xuyên đã kết thúc | Dừng quyền và luồng xử lý tương ứng |
| **RESTRICTED_RETENTION** | Có mục đích/căn cứ giữ hạn chế đã xác định | Giới hạn vai trò, truy vấn và thời hạn |
| **DELETE_OR_DEIDENTIFY** | Không còn căn cứ giữ phần dữ liệu | Xóa/biến đổi theo chính sách và xác minh |
| **HOLD_EXCEPTION** | Có yêu cầu giữ hợp lệ và giới hạn riêng | Ghi lý do, người duyệt, thời gian và kiểm tra định kỳ |

**Không tự đặt thời hạn chung “30 ngày” hoặc “7 năm”** cho mọi hệ thống. Mỗi retention policy phải dựa vào mục đích, loại dữ liệu, nghĩa vụ áp dụng và các điều kiện thực tế. Trong một hệ thống có nhiều mục đích, mỗi tập dẫn xuất có thể có vòng đời khác nhau.

### 10.1. Xóa dữ liệu không chỉ ở database chính

Bản đồ vòng đời nên bao phủ:

- Database nghiệp vụ và các bản sao.
- Cache, queue, dead-letter queue và retry payload.
- Log, trace, APM, các file export và kho chia sẻ.
- Data warehouse, bảng tổng hợp còn khả năng liên kết.
- Thiết bị hoặc ứng dụng của nhóm hiện trường.
- Hệ thống và bản sao của nhà thầu/bên nhận.
- Backup, snapshot, archive và dữ liệu phục hồi.
- Môi trường staging/test, tập dữ liệu huấn luyện/đánh giá AI nếu có.

Với backup, chính sách xóa có thể dựa trên chu kỳ lưu và quy trình đảm bảo dữ liệu đã hết căn cứ không được tái sử dụng khi restore. Không khẳng định một lệnh xóa ở nguồn sẽ ngay lập tức xóa mọi bản sao trong mọi hệ thống.

## 11. Dữ liệu nhạy cảm và đánh giá bổ sung

Một nhiệm vụ phục vụ cộng đồng có thể liên quan tới dữ liệu sức khỏe, địa điểm chính xác, danh sách người dễ bị tổn thương hoặc thông tin tài chính. Cần xem loại dữ liệu, quy định áp dụng, độ nhạy và hậu quả lộ lọt.

Những đánh giá quan trọng:

- **Độ nhạy:** phân loại theo dữ liệu thực tế, không theo tính “công ích” của dự án.
- **Tính cần thiết:** có phải xử lý dữ liệu mức cá nhân hay có thể tổng hợp?
- **Phạm vi:** chỉ các đối tượng, địa bàn, thời kỳ và vai trò thực sự cần.
- **Kết hợp nguồn:** việc ghép tập mới có tạo hồ sơ nhạy cảm hơn không?
- **Đầu ra công khai:** có khả năng suy luận lại cá nhân từ nhóm nhỏ không?
- **Tác động:** sai lệch dữ liệu hoặc quyết định tự động có thể làm một người bị bỏ sót, phân biệt đối xử hoặc lộ thông tin không?
- **Điều kiện bổ sung:** dữ liệu thuộc nhóm được bảo vệ đặc biệt hoặc hoạt động rủi ro cao có thể cần bước đánh giá/thủ tục riêng.

### 11.1. “Đã masking” không đồng nghĩa có thể chia sẻ tùy ý

Masking, giả danh, tokenization, mã hóa hoặc tổng hợp giúp giảm một phần rủi ro nhưng không tự động làm dữ liệu vô danh. Một bên có khóa giải mã, bảng ánh xạ token hoặc dữ liệu bổ sung có thể liên kết lại cá nhân. Mức phân loại của tập dẫn xuất phải dựa trên đánh giá thực tế, không chỉ tên phép biến đổi.

### 11.2. Công bố số liệu vì minh bạch

Đầu ra phục vụ minh bạch không cần đồng nghĩa công bố bản ghi từng cá nhân. Khi công bố, xác định **chỉ số nào cần**, mức tổng hợp, nguy cơ suy luận từ ô có kích thước nhỏ, thời điểm cập nhật và kiểm soát tính toàn vẹn của số liệu. Tổ chức cần quy trình phê duyệt đầu ra, riêng với quyết định sử dụng dữ liệu nguồn.

## 12. Log, backup, test và AI dưới góc độ public interest

### 12.1. Log và hệ thống giám sát

Việc cần truy vết thao tác trong dịch vụ công là mục đích vận hành có thể xác định được. Tuy nhiên, log chỉ nên ghi các thông tin cần thiết như **thời điểm, loại hành động, mã kết quả, trace ID, định danh tài khoản được kiểm soát, tham chiếu trường hợp**. Tránh đưa toàn bộ nội dung hồ sơ, địa chỉ, bí mật xác thực hoặc thông tin sức khỏe vào log.

Audit và observability có thể có mục đích/retention khác nhau; cần đánh giá và tách ra khi thích hợp. Không đưa bản rõ vào log với lý do “để sau này giải trình”.

### 12.2. Backup

Backup phục vụ khôi phục hoạt động, không tự cho phép dùng bản backup để phân tích thương mại hoặc huấn luyện mô hình. Quyền phục hồi, thời hạn lưu, mã hóa, bản sao liên vùng và xử lý sau restore cần được ghi nhận.

### 12.3. Dữ liệu kiểm thử

Một nhóm muốn kiểm thử hệ thống phân bổ hỗ trợ không tự động cần tên và số liên hệ của hàng chục nghìn người. Tạo **synthetic data** có cấu trúc và trường hợp biên phù hợp thường là phương án cần xem xét trước. Ngoại lệ dùng dữ liệu thật phải có mục đích, phạm vi, quyền, thời hạn và phê duyệt riêng.

### 12.4. AI và phân tích

Dùng dữ liệu để tổng hợp nhu cầu hỗ trợ khác với dùng toàn bộ hồ sơ để **huấn luyện mô hình dự đoán hành vi cá nhân**. Đặc biệt phải kiểm tra:

- Mục đích mới có nằm trong nhiệm vụ đã được xác lập?
- Có cần dữ liệu bản rõ, định danh cá nhân, nội dung tự do hoặc toàn bộ lịch sử?
- Nhà cung cấp mô hình có nhận và lưu dữ liệu/prompt/embedding/checkpoint không?
- Kết quả có thể gây ảnh hưởng đến phân bổ quyền lợi hoặc tạo suy luận nhạy cảm không?
- Có thể dùng dữ liệu tổng hợp nhân tạo, tập đã giảm nhận diện hoặc giới hạn độ chi tiết không?
- Có cơ chế rà soát lỗi, ngăn dùng ngoài mục đích, retention và xóa dữ liệu dẫn xuất không?

Đừng coi embedding hay mô hình đã huấn luyện là một vùng miễn trừ bảo vệ dữ liệu. Phải xét khả năng khôi phục, liên kết và nghĩa vụ vòng đời phù hợp.

## 13. Thay đổi mục đích và trách nhiệm đánh giá lại

Các thay đổi nên kích hoạt review:

| Thay đổi | Câu hỏi cần kiểm tra |
|---|---|
| Thêm mục đích phân tích mới | Có thuộc nhiệm vụ hiện hành và điều kiện được phép không? |
| Thêm đối tác hoặc nhà thầu | Bên mới được nhận trường nào, với vai trò và giới hạn gì? |
| Thu thêm dữ liệu sức khỏe hoặc vị trí | Có thật cần và có điều kiện bổ sung không? |
| Mở rộng địa bàn/đối tượng | Phạm vi nhiệm vụ và quyết định đã bao phủ chưa? |
| Chuyển production sang môi trường test | Có mục đích test và phương án dữ liệu giảm rủi ro không? |
| Thêm hệ thống AI/BI | Có luồng, bên nhận, tập dẫn xuất và rủi ro mới không? |
| Kéo dài thời hạn lưu | Nhu cầu và căn cứ nào duy trì dữ liệu lâu hơn? |
| Đổi cấp quyền từ đội được giao sang toàn bộ nhân viên | Tại sao cần mở rộng và có kiểm soát theo bản ghi không? |
| Kết thúc nhiệm vụ | Quyền nào phải thu hồi, dữ liệu nào phải xóa hoặc giữ hạn chế? |

Khi mục đích, thẩm quyền hoặc điều kiện được phép thay đổi, **không chỉ sửa tên nhãn**. Cần cập nhật hồ sơ, chính sách, data map, quyền, schema API, job, retention và các kiểm thử liên quan.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| “Phục vụ cộng đồng nên không cần căn cứ xử lý” | Bỏ qua nhiệm vụ/thẩm quyền và giới hạn áp dụng | Xác minh căn cứ, vai trò và điều kiện theo hoạt động |
| Nhầm public interest với legitimate interests | Chọn sai logic đánh giá | Phân biệt các thuật ngữ và quy định cụ thể |
| “Đơn vị công sở hữu hệ thống nên mọi dữ liệu đều dùng được” | Xử lý dữ liệu ngoài nhiệm vụ | Gắn quyền theo purpose, operation và phạm vi |
| Nhận nhãn APPROVED do client gửi | Có thể vượt quyền bằng tham số tùy ý | Xác thực workflow và quyết định từ nguồn tin cậy |
| Thu dữ liệu chi tiết để làm báo cáo tổng hợp | Xâm phạm rộng, tăng rủi ro lộ | Tổng hợp ở vùng quyền hẹp, chỉ xuất kết quả cần thiết |
| Xem nhà thầu có quyền dùng dữ liệu cho sản phẩm riêng | Phát sinh mục đích/bên nhận ngoài phạm vi | Quản lý vai trò và giới hạn theo thỏa thuận/quy định |
| Bỏ qua dữ liệu nhạy cảm vì “công ích” | Rủi ro cao với người liên quan | Phân loại/đánh giá điều kiện bổ sung và bảo vệ tương ứng |
| Gắn retention ID nhưng không có xóa | Dữ liệu tồn tại không có điểm kết thúc | Có job, theo dõi, xử lý bản sao và bằng chứng |
| Đưa bản rõ vào audit log để “giải trình” | Log trở thành kho dữ liệu nhạy cảm mới | Chỉ ghi metadata cần kiểm toán, redaction |
| Dùng production snapshot để test theo mặc định | Nhân bản dữ liệu thật sang môi trường quyền rộng | Synthetic data, ngoại lệ có đánh giá và xóa |
| Công bố dữ liệu nhóm nhỏ vì “minh bạch” | Có nguy cơ tái nhận diện | Review trước khi công bố, điều chỉnh độ chi tiết |
| Sửa chính sách nhưng không giữ lịch sử | Không biết quy tắc nào có hiệu lực khi xử lý | Phiên bản, ngày hiệu lực, audit và quyết định cũ |

## 15. Bài tập thực hành: đánh giá đề xuất dữ liệu phục vụ cộng đồng

Một cơ quan địa phương giả định muốn thiết kế hệ thống **theo dõi nhu cầu hỗ trợ khi có đợt nắng nóng kéo dài**. Nhóm dự án đề xuất thu: họ tên, số điện thoại, địa chỉ chính xác, độ tuổi, thông tin sức khỏe, mã khu vực, số thành viên hộ và lịch sử truy cập ứng dụng.

Ba đơn vị muốn sử dụng hệ thống:

1. **Nhóm điều phối** cần số lượng hộ cần điểm tránh nóng theo khu vực.
2. **Đội hỗ trợ trực tiếp** cần liên hệ và tìm đúng trường hợp được phân công.
3. **Nhà cung cấp phần mềm** muốn dùng lịch sử truy cập và thông tin liên hệ để xây dịch vụ quảng cáo theo vị trí.

### Yêu cầu

1. Viết hai purpose statement phù hợp cho nhóm điều phối và đội hỗ trợ.
2. Chỉ ra vì sao mục tiêu “giảm rủi ro do nắng nóng” chưa đủ để xác định căn cứ xử lý; liệt kê bằng chứng về thẩm quyền và điều kiện cần xác minh.
3. Lập bảng các trường **REQUIRED**, **CONDITIONAL**, **NOT_NECESSARY** theo từng mục đích, có lý do và phương án giảm dữ liệu.
4. Đề xuất classification và cách giới hạn truy cập đối với thông tin sức khỏe/địa chỉ.
5. Nêu cách kiểm soát hoạt động dùng dữ liệu của nhà cung cấp.
6. Thiết kế một kiểm thử quyền và một kiểm thử giảm dữ liệu.
7. Mô tả cách xử lý dữ liệu và bản sao khi đợt hỗ trợ kết thúc.

### Hướng giải tham khảo

**Mục đích 1 — Điều phối:** “Tổng hợp nhu cầu điểm tránh nóng theo khu vực trong thời gian thực hiện nhiệm vụ được giao để phân bổ nguồn lực”. Kết quả ưu tiên **mã khu vực, nhóm nhu cầu và số lượng tổng hợp**; thường không cần số điện thoại, địa chỉ bản rõ hoặc hồ sơ sức khỏe từng cá nhân ở bản báo cáo.

**Mục đích 2 — Hỗ trợ trực tiếp:** “Liên hệ và hướng dẫn những trường hợp thuộc danh sách được phân công tới địa điểm hỗ trợ phù hợp”. Có thể cần **mã trường hợp, địa điểm và kênh liên hệ** trong điều kiện cụ thể; thông tin sức khỏe chỉ nên được xét khi thực sự liên quan tới hỗ trợ, có điều kiện được phép và quyền hẹp.

**Căn cứ/thẩm quyền:** cần kiểm tra nhiệm vụ thực tế được giao, chủ thể quyết định, quy định và điều kiện xử lý loại dữ liệu dự kiến, giới hạn đối tượng/địa bàn/thời gian, nghĩa vụ minh bạch và những yêu cầu bổ sung với dữ liệu nhạy cảm. Không chọn một điều luật hoặc căn cứ giả định mà chưa xác minh.

**Nhà cung cấp:** không tự sử dụng dữ liệu cho quảng cáo ngoài phạm vi nhiệm vụ. Cần tách mục đích đề xuất, đánh giá căn cứ riêng và chặn đường xuất dữ liệu khi chưa có phê duyệt phù hợp.

**Kiểm thử minh họa:**

~~~text
GIVEN purpose = AREA_RESOURCE_PLANNING
AND   recipient = public_planning_dashboard
WHEN  dashboard requests report
THEN  output contains only approved regional aggregates
AND   excludes phone, exact_address, health_notes

GIVEN purpose = VENDOR_AD_TARGETING
AND   decision_state = NOT_APPROVED
WHEN  vendor_workload requests personal_contact_data
THEN  access is denied
AND   denial is audited
~~~

**Kết thúc nhiệm vụ:** dừng quyền truy cập theo ca/nhiệm vụ, xác định phần còn cần giữ hạn chế theo căn cứ riêng, xử lý xóa phần hết mục đích trong hệ thống chính và các bản sao phù hợp chính sách; kiểm tra queue, log, export, backup, test và dữ liệu bên nhận. Không mặc định mọi bản ghi phải xóa ngay hoặc giữ mãi; quyết định phải được xác lập và kiểm chứng.

## 16. Checklist kiểm tra public interest và accountability

- [ ] Có **mục đích công** cụ thể, đầu ra đo được và đơn vị chịu trách nhiệm.
- [ ] Có **tham chiếu nhiệm vụ/thẩm quyền và căn cứ xử lý** đã được xác minh theo luật áp dụng.
- [ ] Phân biệt hoạt động công ích, nghĩa vụ pháp lý, legitimate interests và các điều kiện xử lý khác.
- [ ] Đã xác định đúng vai trò các bên và quyền sử dụng dữ liệu của nhà thầu.
- [ ] Có kiểm kê nguồn, asset, trường, bản sao, bên nhận và data lineage.
- [ ] Từng trường được đánh giá necessity theo purpose, operation, recipient và điều kiện thực tế.
- [ ] Đã thử phương án ít dữ liệu hơn, dữ liệu tổng hợp hoặc giảm độ chi tiết.
- [ ] Đã đánh giá classification, dữ liệu nhạy cảm, khả năng tái nhận diện và tác động.
- [ ] Có nhãn metadata và purpose registry với owner, phiên bản, trạng thái, bằng chứng phê duyệt.
- [ ] Quyền truy cập theo nhiệm vụ, bản ghi, địa bàn và thời điểm; masking và export allowlist được thực thi.
- [ ] Bên nhận ngoài tổ chức chỉ nhận dữ liệu cần thiết trong phạm vi được phép.
- [ ] Retention, xóa, ngoại lệ và quá trình phục hồi có quy trình kiểm chứng.
- [ ] Log, telemetry, queue, backup, test và AI/analytics nằm trong phạm vi đánh giá.
- [ ] Có kiểm thử cả luồng hợp lệ, bị từ chối, dữ liệu thừa và sử dụng sau thời hạn.
- [ ] Có cơ chế rà soát khi thay đổi nhiệm vụ, mục đích, bên nhận, trường dữ liệu và thời gian lưu.

**Ghi nhớ:** Public interest cho biết **lợi ích cộng đồng mà hoạt động hướng tới**. Việc xử lý dữ liệu cần thêm bằng chứng về **nhiệm vụ, thẩm quyền, căn cứ, tính cần thiết, tính tương xứng và kiểm soát thực tế**. Chỉ khi nối các quyết định đó với classification, labeling, minimization, masking, sharing, retention và xóa trên toàn vòng đời, tổ chức mới có thể giải trình vì sao dữ liệu được sử dụng và bảo vệ trong giới hạn đã xác định.
