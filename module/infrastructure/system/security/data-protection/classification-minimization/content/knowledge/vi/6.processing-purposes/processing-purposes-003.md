# Legitimate purpose: xác định mục đích xử lý dữ liệu chính đáng

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích **legitimate purpose** (mục đích xử lý chính đáng/hợp lệ) trong quản trị và bảo vệ dữ liệu; phân biệt với **lawful basis** (căn cứ được phép xử lý) và thuật ngữ **legitimate interests** trong một số khuôn khổ pháp luật.
2. Viết một tuyên bố mục đích **cụ thể, rõ ràng, có thể kiểm chứng và gắn với hoạt động thực tế**, thay cho các mô tả chung chung như “cải thiện sản phẩm”.
3. Đánh giá một mục đích đề xuất dựa trên nhu cầu nghiệp vụ, tính minh bạch, phù hợp chính sách và điều kiện áp dụng, tác động tới người liên quan, lựa chọn ít dữ liệu hơn và khả năng kiểm soát.
4. Liên kết từng mục đích với **necessary data**, classification, labeling, quyền truy cập, masking, phạm vi chia sẻ, retention, xóa dữ liệu và trách nhiệm của các bên.
5. Nhận biết khi nào một hoạt động sử dụng thứ cấp hoặc thay đổi mục đích phải được đánh giá, phê duyệt và kiểm thử lại trước khi triển khai.

> **Nguyên tắc cốt lõi:** Một mục đích có vẻ hữu ích về kinh doanh chưa đủ để cho phép thu thập và dùng mọi dữ liệu. Tổ chức cần xác định **mục đích thực sự là gì, vì sao phù hợp, điều kiện nào cho phép xử lý, cần bao nhiêu dữ liệu và giới hạn kỹ thuật nào phải được thực thi**.

## 1. Legitimate purpose trong bảo vệ dữ liệu là gì?

Trong bối cảnh phân loại và tối thiểu hóa, **legitimate purpose** chỉ một **mục đích xử lý có lý do chính đáng và có thể giải trình**: mục đích được xác định rõ, phù hợp với hoạt động được phép, được đánh giá theo chính sách/quy định áp dụng và có giới hạn đủ để tổ chức chịu trách nhiệm về cách dữ liệu được sử dụng.

Một hệ thống có thể có mục đích hoàn toàn hợp lý như **giao đơn hàng vật lý** hoặc **phát hiện truy cập trái phép**. Nhưng sự hợp lý đó chưa đồng nghĩa hệ thống được phép thu tất cả trường dữ liệu, chia sẻ cho mọi đối tác hoặc giữ vô thời hạn. Mục đích phải được xem xét cùng **điều kiện xử lý, tính cần thiết, độ tương xứng và kiểm soát vòng đời**.

Ví dụ với dữ liệu **địa chỉ nhận hàng**:

- **Giao đơn hàng tận nơi**: mục đích rõ ràng; cần xác định địa chỉ đủ chính xác để giao và đúng bên nhận.
- **Thống kê hiệu quả giao theo khu vực**: có thể là mục đích riêng; thường chỉ cần vùng và tổng số, không cần địa chỉ bản rõ trong kết quả.
- **Theo dõi hành vi cư trú để bán dữ liệu cho đối tác chưa xác định**: mô tả không nêu rõ bên nhận và cách dùng, gây rủi ro đáng kể; không thể coi là được phê duyệt chỉ vì dữ liệu đã có trong hệ thống.

Đánh giá legitimate purpose không phải đánh dấu “hợp lệ” bằng cảm nhận. Nó phải sinh ra một **quyết định có bằng chứng**, owner và các điều kiện xử lý cụ thể. Việc tuân thủ yêu cầu pháp lý phải xem theo quốc gia, ngành, loại dữ liệu và bối cảnh; bài học này là phương pháp thiết kế/quản trị, không thay cho đánh giá pháp lý cụ thể.

### 1.1. “Mục đích” phải mô tả kết quả, không chỉ mô tả công nghệ

| Phát biểu mơ hồ | Vì sao chưa đủ | Ví dụ mục đích rõ hơn |
|---|---|---|
| “Dùng AI để cải thiện trải nghiệm” | Chưa nêu vấn đề, dữ liệu, đầu ra, ảnh hưởng hay bên nhận | “Gợi ý nhóm câu hỏi trợ giúp từ các câu hỏi đã loại bỏ thông tin nhận diện, để giảm thời gian tìm câu trả lời” |
| “Phân tích dữ liệu khách hàng” | Có thể bao trùm hàng chục cách dùng rất khác nhau | “Tổng hợp số đơn hoàn tất theo tuần và nhóm sản phẩm cho báo cáo vận hành” |
| “Tối ưu hóa kinh doanh” | Không có tiêu chí kiểm chứng hoặc giới hạn trường | “Đo tỷ lệ giao thất bại theo quận để điều chỉnh tuyến giao” |
| “Bảo mật” | Mục đích rộng; dễ khiến log và retention mở rộng vô hạn | “Phát hiện lượt đăng nhập bất thường bằng dấu hiệu phiên, IP và sự kiện xác thực trong khoảng thời gian được phê duyệt” |
| “Chia sẻ với đối tác” | Chia sẻ là hành động, chưa nói để làm gì | “Gửi thông tin đơn cần thiết tới đối tác giao được chỉ định để giao đúng kiện hàng” |

Một tuyên bố mục đích tốt giúp kiểm tra được: **trường nào thực sự cần**, ai cần, tại điểm nào, mức chi tiết nào và khi nào kết thúc.

## 2. Phân biệt legitimate purpose, lawful basis và legitimate interests

Ba thuật ngữ này dễ bị dùng lẫn, nhưng câu hỏi chúng trả lời khác nhau.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Legitimate purpose** | Hoạt động xử lý nhằm kết quả gì; mục đích có chính đáng, rõ và phù hợp không? | Giao hàng đến nơi khách đã yêu cầu |
| **Lawful basis / điều kiện cho phép xử lý** | Dựa trên căn cứ hoặc điều kiện nào theo quy định áp dụng để xử lý cho mục đích ấy? | Căn cứ liên quan tới thực hiện giao dịch hoặc một điều kiện pháp lý phù hợp |
| **Legitimate interests** | Trong một số khuôn khổ, đây có phải là căn cứ cụ thể dựa vào lợi ích chính đáng và yêu cầu đánh giá liên quan không? | Một tổ chức cân nhắc xử lý dữ liệu nhằm một lợi ích xác định theo quy tắc áp dụng |
| **Data necessity** | Để đạt mục đích ấy, trường/độ chi tiết nào thật sự cần? | Địa điểm giao cho đơn tận nhà, không cần ngày sinh theo mặc định |
| **Authorization/access** | Người, hệ thống, thao tác cụ thể có được tiếp cận dữ liệu không? | Chỉ dịch vụ giao và nhân viên phụ trách đơn được xem phần địa chỉ cần thiết |

Trong một số hệ thống pháp luật, ví dụ khuôn khổ GDPR của Liên minh châu Âu, **legitimate interests** là tên một căn cứ xử lý cụ thể, có các điều kiện đánh giá riêng. **Không được dịch hoặc hiểu mọi “legitimate purpose” thành “legitimate interests”**, cũng không được coi một mục đích tự nhận là chính đáng đồng nghĩa đã có căn cứ cho phép xử lý.

Các điều kiện liên quan tới thông báo, sự đồng ý, quyền của người có dữ liệu, dữ liệu nhạy cảm, trẻ em, xử lý thứ cấp, chuyển dữ liệu hoặc nghĩa vụ lưu hồ sơ khác nhau theo khuôn khổ áp dụng. Trong thiết kế nên ghi **mục đích** và **căn cứ/điều kiện xử lý** thành hai thuộc tính riêng, có người phê duyệt.

### 2.1. Hai kết luận sai phổ biến

**Sai lầm 1 — “Có consent nên mọi mục đích đều hợp lệ.”** Một sự đồng ý, nơi nó là điều kiện phù hợp, phải được xem trong phạm vi cụ thể mà nó bao phủ. Nó không tự khiến việc thu thập vô hạn hoặc chuyển dữ liệu sang một mục đích khác trở nên cần thiết.

**Sai lầm 2 — “Phục vụ lợi ích doanh nghiệp nghĩa là legitimate.”** Có lợi ích kinh doanh là một yếu tố, không phải quyết định cuối. Cần xét người chịu tác động, kỳ vọng hợp lý, mức nhạy cảm, cách xử lý, giới hạn và các điều kiện cho phép theo quy định áp dụng.

## 3. Các thuộc tính của một mục đích có thể đánh giá được

Một mục đích nên được thiết kế sao cho cả đội nghiệp vụ, an toàn thông tin và kỹ thuật có thể hiểu giống nhau.

### 3.1. Cụ thể và có kết quả đo được

“Giải quyết yêu cầu hỗ trợ liên quan tới đơn được chỉ định” là mục đích rõ hơn “hỗ trợ khách hàng”. Có thể kiểm tra một request hỗ trợ có liên quan tới đơn, người xử lý và dữ liệu đang truy cập không.

### 3.2. Có lý do nghiệp vụ hoặc trách nhiệm xác định

Mục đích phải phục vụ một hoạt động rõ ràng của tổ chức hoặc một yêu cầu hợp lệ được xác định. Nhóm đề xuất cần nêu **vì sao** mục tiêu cần thực hiện và điều gì sẽ xảy ra nếu không xử lý dữ liệu.

### 3.3. Minh bạch và phù hợp bối cảnh thu thập

Xem dữ liệu được cung cấp lúc nào, cho chức năng nào, người liên quan được thông tin ra sao và mục đích mới có thể gây bất ngờ đáng kể không. Thông tin đã thu để giao hàng không mặc nhiên phù hợp cho mọi hoạt động lập hồ sơ hoặc tiếp thị.

### 3.4. Có phạm vi dữ liệu và độ chi tiết tương xứng

Một mục đích rõ vẫn có thể dẫn đến cách xử lý quá mức. Báo cáo đếm đơn theo ngày có thể cần ngày và số lượng, nhưng thường không cần email, địa chỉ bản rõ hoặc ghi chú hỗ trợ của từng khách trong kết quả báo cáo.

### 3.5. Có giới hạn thời gian, người nhận và tác vụ

Nên ghi kết quả được sử dụng **đến khi nào**, ai được dùng, dùng cho thao tác nào, dữ liệu được chia sẻ với ai và dữ liệu gốc có cần giữ sau khi tạo đầu ra hay không.

### 3.6. Đã kiểm tra điều kiện xử lý và rủi ro

Mục đích phải được đối chiếu chính sách, hợp đồng và quy định áp dụng; đánh giá tác động tới bảo mật, riêng tư, tính công bằng, khả năng tái nhận diện hoặc quyết định ảnh hưởng người liên quan. Nếu điều kiện chưa rõ, cần **NEEDS_REVIEW** thay vì mặc định APPROVED.

### 3.7. Có chủ sở hữu và lịch sử quyết định

Tổ chức cần xác định ai đề xuất, ai đánh giá, ai có quyền phê duyệt và khi nào phải xem lại. Một mục đích chỉ tồn tại trong slide mà không được liên kết với hệ thống và chính sách kỹ thuật sẽ khó quản trị khi có thay đổi.

## 4. Viết tuyên bố mục đích theo mẫu

Có thể dùng cấu trúc sau:

> **[Ai/chủ thể xử lý]** sử dụng **[loại dữ liệu tối thiểu]** lấy từ **[nguồn]** để **[thao tác]**, nhằm **[kết quả cụ thể]** cho **[đối tượng/chức năng]**, trong **[điều kiện và thời gian]**, và chỉ chia sẻ với **[bên nhận cần thiết]**.

Ví dụ:

> Dịch vụ quản lý đơn sử dụng địa điểm nhận và kênh liên hệ do người mua cung cấp khi chọn giao tận nhà, nhằm tạo yêu cầu giao đúng đơn và liên hệ khi cần trong quá trình giao; dịch vụ chỉ chuyển các trường cần thiết cho đối tác vận chuyển được chỉ định theo hợp đồng và chính sách đã phê duyệt.

Tuyên bố này là **mô tả mục đích**, chưa tự chứng minh mọi điều kiện pháp lý đã được đáp ứng. Phần còn lại của hồ sơ phải ghi những kiểm tra và kiểm soát cần thiết.

### 4.1. Purpose record tối thiểu

| Thuộc tính | Câu hỏi | Ví dụ minh họa |
|---|---|---|
| purpose_id | Mã ổn định để policy và hệ thống tham chiếu? | PHYSICAL_DELIVERY |
| purpose_statement | Đầu ra cụ thể nào cần đạt? | Giao đơn tới nơi nhận được chọn |
| business_owner | Ai chịu trách nhiệm nghiệp vụ? | Fulfillment Product Owner |
| data_owner | Ai phê duyệt phạm vi dữ liệu? | Order Data Owner |
| source | Dữ liệu lấy từ đâu? | Checkout của đơn vật lý |
| necessary_fields | Những trường nào cần/conditional? | Định danh đơn, địa điểm nhận, kênh liên hệ khi cần |
| processing_operations | Thao tác nào được dùng? | Tạo yêu cầu giao, cập nhật trạng thái |
| recipients | Những bên nhận được phê duyệt? | Fulfillment Service, đối tác được chỉ định |
| sensitivity | Mức bảo vệ theo đánh giá? | CONFIDENTIAL với địa chỉ/điểm liên hệ |
| permitted_conditions | Điều kiện nào cho phép xử lý? | Đơn hợp lệ có chọn giao tận nơi |
| lawful_basis_reference | Tham chiếu đánh giá điều kiện pháp lý theo quy định áp dụng? | ID hồ sơ tuân thủ đã phê duyệt |
| retention_policy_id | Dữ liệu giữ theo quy tắc nào? | RET_DELIVERY_V1 |
| review_state | Đã đánh giá và phê duyệt chưa? | DRAFT / NEEDS_REVIEW / APPROVED |
| policy_version | Lịch sử và hiệu lực? | v1.0, reviewed_at |

Các giá trị trên là **minh họa**; không có một danh sách trường hay mã retention nào được áp dụng thống nhất cho mọi tổ chức.

## 5. Quy trình đánh giá một mục đích mới

~~~mermaid
flowchart TD
    A["Đề xuất mục đích và kết quả cần đạt"] --> B["Xác định nguồn, dữ liệu, tác vụ và bên nhận"]
    B --> C["Đối chiếu mục đích đã được phê duyệt"]
    C --> D{"Đã nằm trong phạm vi hiện hành?"}
    D -- "Có" --> E["Rà soát tác động thay đổi, necessity và quyền"]
    D -- "Chưa hoặc chưa rõ" --> F["Đánh giá lý do, điều kiện xử lý, minh bạch và rủi ro"]
    F --> G{"Đủ căn cứ tiếp tục?"}
    G -- "Không" --> X["Từ chối hoặc thiết kế lại mục đích/phương án"]
    G -- "Có" --> E
    E --> H["Xác định dữ liệu tối thiểu và phân loại/nhãn"]
    H --> I["Thiết kế quyền, masking, chia sẻ, retention và xóa"]
    I --> J{"Owner và các bên có thẩm quyền phê duyệt?"}
    J -- "Không" --> X
    J -- "Có" --> K["Ghi nhận purpose registry và phiên bản chính sách"]
    K --> L["Triển khai kiểm soát, kiểm thử và giám sát"]
    L --> M{"Mục đích, dữ liệu hay bên nhận thay đổi?"}
    M -- "Có" --> A
    M -- "Không" --> L
~~~

### Bước 1 — Nêu vấn đề và mục đích thực chất

Yêu cầu nhóm đề xuất mô tả sản phẩm/chức năng, người hưởng lợi, đầu ra và tiêu chí thành công. Cần tránh tên mục đích mơ hồ có thể che giấu một hoạt động hoàn toàn khác, ví dụ dùng “phân tích vận hành” để cho phép chấm điểm cá nhân.

**Câu hỏi kiểm tra:** Nếu bỏ tên công nghệ hoặc tên dự án, người đọc có hiểu dữ liệu sẽ được dùng để tạo ra kết quả gì không?

### Bước 2 — Liệt kê loại dữ liệu, nguồn và các thao tác

Bao gồm cả dữ liệu trực tiếp do người dùng nhập và dữ liệu phát sinh: lịch sử hành vi, log, vị trí, dữ liệu giao dịch, dữ liệu suy luận, hồ sơ liên kết và embedding. Các hệ thống nhận dữ liệu có thể bao gồm API, database, ETL, BI, SaaS, đối tác, hệ thống AI và môi trường kiểm thử.

**Câu hỏi kiểm tra:** Có đường nào sao chép dữ liệu vượt phạm vi chức năng ban đầu mà thiết kế chưa ghi nhận?

### Bước 3 — Đối chiếu điều kiện được xử lý

Xác định mục đích có được bao phủ bởi những thông tin, hồ sơ, hợp đồng và điều kiện hiện có không. Nếu dùng lại dữ liệu từ mục đích cũ, đánh giá **tính tương thích hoặc cơ sở phù hợp cho mục đích mới** theo yêu cầu áp dụng.

Cần phân biệt: **phê duyệt nội bộ** là một bước quản trị; nó không thể thay thế nghĩa vụ hoặc điều kiện pháp lý thực sự. Khi cần, chuyển đánh giá tới chuyên gia hoặc vai trò phụ trách riêng tư/tuân thủ.

### Bước 4 — Phân tích tính cần thiết và phương án ít dữ liệu hơn

Với từng trường:

1. Nó phục vụ trực tiếp phần nào của kết quả?
2. Nếu bỏ, mục đích có thất bại thực sự không?
3. Có thể dùng giá trị suy ra, dữ liệu tổng hợp hoặc đã masking?
4. Có thể thu muộn, chỉ khi điều kiện xảy ra?
5. Có cần dùng dữ liệu từng cá nhân không, hay số liệu theo nhóm đã đủ?
6. Có cần giữ bản gốc sau khi tạo kết quả?
7. Nếu chia sẻ với bên nhận, bên đó có cần bản rõ và toàn bộ tập bản ghi?

Đây là điểm kết nối giữa **legitimate purpose** và **data minimization**: một mục đích được xem là phù hợp không làm mất nghĩa vụ giới hạn dữ liệu.

### Bước 5 — Đánh giá phân loại, nhãn và tác động

Xem xét thông tin đã thu thuộc loại nào, mức độ nhạy cảm, kết hợp dữ liệu có tạo suy luận mới không, đối tượng chịu tác động là ai, và liệu mô hình dự kiến có ảnh hưởng tới riêng tư hoặc các quyết định quan trọng không.

Tạo/điều chỉnh nhãn **data_category**, **sensitivity**, **purpose_id**, **recipient**, **retention_policy_id**, **review_state** sau khi có quyết định phù hợp. Nhãn không tự thực thi chính sách.

### Bước 6 — Thiết kế ràng buộc thực thi

Đặt quy tắc ở server và những điểm có dữ liệu: field allowlist, dữ liệu trả về theo tác vụ, quyền theo mục đích, masking, kiểm soát export, chia sẻ với đối tác, log redaction, retention job và xóa bản sao.

### Bước 7 — Phê duyệt, kiểm thử và rà soát

Lưu bằng chứng, owner, thời điểm, hiệu lực và điều kiện hạn chế. Kiểm thử cả trường hợp cố tình truyền purpose không được duyệt, truy cập ngoài vai trò, lấy trường ngoài allowlist hoặc cố dùng sau khi mục đích kết thúc.

## 6. Ví dụ thực tế: cùng một nền tảng bán hàng, nhiều mục đích

Giả định ứng dụng bán hàng có **order_id**, sản phẩm, số lượng, email, địa chỉ nhận, tham chiếu thanh toán, thời điểm mua và ghi chú hỗ trợ. Mỗi mục đích cần tập dữ liệu khác nhau.

| Mục đích đề xuất | Đầu ra | Dữ liệu có thể cần | Điều cần xác minh |
|---|---|---|---|
| **ORDER_FULFILLMENT** | Hoàn thành đơn vật lý | Mã đơn, hàng, nơi nhận, liên hệ khi cần | Địa chỉ đủ giao, chỉ bên xử lý được nhận |
| **PAYMENT_CONFIRMATION** | Xác nhận giao dịch được xử lý | Mã đơn, tham chiếu/trạng thái thanh toán thích hợp | Không thu/ghi dữ liệu thanh toán nhạy cảm không cần |
| **ORDER_SUPPORT** | Giải quyết yêu cầu liên quan tới đơn được phân công | Mã đơn, tình trạng, một số trường liên quan vấn đề | Xác thực người yêu cầu và phạm vi hồ sơ cần xem |
| **DELIVERY_OPERATIONS_REPORT** | Thống kê thất bại giao theo tuần/khu vực | Vùng, tuần, trạng thái và số liệu tổng hợp | Rủi ro tái nhận diện, quyền báo cáo, retention |
| **ACCOUNT_SECURITY** | Phát hiện phiên truy cập bất thường | Metadata xác thực, mốc thời gian, dấu hiệu sự kiện cần thiết | Giới hạn IP/thiết bị/log và hạn lưu phù hợp |
| **PROMOTIONAL_CAMPAIGN** | Gửi ưu đãi cho nhóm đã được lựa chọn theo điều kiện phù hợp | Kênh liên lạc và điều kiện phân nhóm cần thiết, nếu được phép | Mục đích và điều kiện xử lý riêng, phạm vi nhận, lựa chọn hạn chế phù hợp |
| **AI_MODEL_TRAINING** | Huấn luyện mô hình theo nhiệm vụ đã xác định | Phụ thuộc bài toán; ưu tiên dữ liệu ít nhạy cảm và tối thiểu | Việc dùng dữ liệu nguồn cho huấn luyện có được phép không, bên nhận và nguy cơ suy luận |
| **TEST_AUTOMATION** | Kiểm thử quy trình và lỗi biên | Dữ liệu giả theo hợp đồng và trường hợp thử | Không sao chép dữ liệu production trọn vẹn vì thuận tiện |

Bảng không tự khẳng định mục đích nào “đã hợp pháp” trong một tổ chức thực tế. Đây là **các mục đích ứng viên** để đánh giá. Chỉ khi có đủ quyết định, điều kiện, kiểm soát và phê duyệt phù hợp mới được đánh dấu APPROVED.

### 6.1. Tình huống A: sử dụng địa chỉ để giao đơn

Mục đích rõ: giao sản phẩm tới nơi khách chọn. Với giao tận nhà, địa chỉ có thể là **CONDITIONAL REQUIRED**; với nhận tại điểm, địa chỉ nhà có thể hoàn toàn không cần cho công đoạn giao.

Việc xác định mục đích dẫn tới các kiểm soát:

- Thu địa chỉ khi người dùng chọn phương thức cần địa chỉ.
- Gửi cho đối tác chỉ thông tin phục vụ đúng đơn giao.
- Hạn chế quyền xem và export lịch sử địa chỉ của những đơn không liên quan.
- Không mặc định đưa địa chỉ vào log, payload quảng cáo hoặc dữ liệu test.
- Gắn thời hạn theo chính sách của mục đích giao và các nghĩa vụ khác đã xác định.

### 6.2. Tình huống B: dùng địa chỉ để báo cáo theo vùng

Đầu ra chỉ là số đơn theo quận/tuần. Một pipeline được phép có thể suy ra **delivery_zone** từ địa chỉ trong môi trường có quyền rồi xuất **số liệu tổng hợp**, tránh lưu địa chỉ bản rõ ở kho báo cáo.

Rủi ro vẫn cần đánh giá: nhóm rất nhỏ, vùng hiếm hoặc khả năng nối nhiều bảng có thể cho phép suy luận về cá nhân. Không mặc định dataset đã tổng hợp là PUBLIC.

### 6.3. Tình huống C: dùng email cho quảng cáo

Email thu để gửi xác nhận đơn **không mặc nhiên** được dùng cho một chiến dịch tiếp thị mới. Cần làm rõ mục đích chiến dịch, điều kiện xử lý phù hợp, thông tin đã cung cấp cho người liên quan, cơ chế áp dụng để giới hạn hoặc từ chối khi cần, đối tượng được liên hệ và thời hạn giữ danh sách.

Ngay cả khi chiến dịch đáp ứng điều kiện xử lý, hệ thống cũng chỉ nên chuyển **tập khách và trường tối thiểu** cho dịch vụ gửi thông báo, tránh gửi toàn bộ lịch sử giao dịch hoặc ghi chú hỗ trợ.

### 6.4. Tình huống D: dùng nội dung hỗ trợ khách để huấn luyện AI

Nội dung hỗ trợ có thể chứa địa chỉ, số liên hệ, thông tin nhạy cảm do người dùng tự nhập. Dùng nó để giải quyết ticket và dùng nó để huấn luyện mô hình là **hai hoạt động xử lý có thể rất khác nhau**.

Yêu cầu đánh giá: nhiệm vụ huấn luyện thực sự là gì, có thể dùng dữ liệu tổng hợp/synthetic/redacted không, bên cung cấp mô hình nhận gì, dữ liệu có được dùng lại ngoài phạm vi không, thời hạn giữ prompt/dataset/checkpoint/embedding, khả năng tái nhận diện và cơ chế xóa. Nếu các điều kiện chưa rõ, **không cho pipeline mới truy cập nội dung thật**.

## 7. Purpose registry: lưu quyết định dưới dạng có cấu trúc

Một hệ thống nhiều dịch vụ nên có kho thông tin hoặc catalog liên kết được **purpose ID** với **các asset**, bên nhận, tác vụ và chính sách đã phê duyệt.

Ví dụ YAML **giả định** cho một mục đích đã qua quy trình đánh giá nội bộ:

~~~yaml
purpose_id: PHYSICAL_DELIVERY
purpose_name: "Giao hàng vật lý tới nơi nhận được chọn"
statement: "Tạo yêu cầu giao và cập nhật tình trạng cho đơn đã xác nhận"
purpose_owner: order_fulfillment_owner
decision:
  state: APPROVED
  version: "1.0"
  approval_reference: PURPOSE-REVIEW-EXAMPLE-001
processing_condition_reference: BASIS-ASSESSMENT-EXAMPLE-001
source_assets:
  - sales.orders
field_rules:
  - field: order_reference
    necessity: REQUIRED
    permitted_operations: [READ_FOR_DELIVERY]
  - field: shipping_address
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    permitted_operations: [READ_FOR_ASSIGNED_DELIVERY]
  - field: customer_contact
    necessity: CONDITIONAL
    required_when: "delivery_workflow_requires_contact"
    permitted_operations: [CONTACT_FOR_ASSIGNED_DELIVERY]
excluded_fields:
  - full_date_of_birth
  - authentication_secret
  - full_purchase_history
permitted_recipients:
  - fulfillment_service
  - approved_delivery_partner_for_assigned_order
sensitivity: CONFIDENTIAL
retention_policy_id: RET_DELIVERY_V1
sharing_policy_id: SHARE_DELIVERY_V1
review_trigger:
  - NEW_RECIPIENT
  - NEW_FIELD
  - PURPOSE_CHANGE
  - RETENTION_CHANGE
~~~

Các mã, role, thời hạn và trạng thái trên đều là **ví dụ thiết kế**, không phải quyết định phê duyệt thực tế. Không đưa địa chỉ, email, mật khẩu hoặc token thật vào nhãn hoặc tên khóa metadata. Thuộc tính **processing_condition_reference** dẫn tới hồ sơ đánh giá độc lập; nó không đồng nghĩa mọi mục đích đều có cùng một căn cứ.

### 7.1. Purpose ID dùng để làm gì?

Một mã ổn định giúp:

- Truy vết lý do thu và dùng từng trường.
- Ánh xạ API, job, event và bên nhận với quyết định đã duyệt.
- Xác định có được phép truy vấn dữ liệu từ nguồn hay không.
- Chọn projection chỉ gồm trường cần thiết.
- Gắn retention và xóa theo mục đích.
- Kiểm tra tác động khi một mục đích đổi hoặc bị thu hồi.

Nếu chỉ có nhãn **sensitivity=CONFIDENTIAL**, hệ thống biết dữ liệu cần bảo vệ ở mức nào nhưng chưa biết **có được dùng cho mục đích marketing hay training AI không**. Purpose ID và decision state giúp giải quyết câu hỏi này.

## 8. Thực thi mục đích tại điểm truy cập

Không thể chỉ dựa vào việc người gọi tự đặt trường **purpose=PHYSICAL_DELIVERY** trong request. Danh tính và quyền của workload, sự kiện nghiệp vụ, bản ghi đơn được phân công và quyết định đã duyệt phải được kiểm chứng ở phía server.

Ví dụ giả mã:

~~~text
function authorizeDataUse(actor, asset, purposeId, operation, context):
    purpose = purposeRegistry.get(purposeId)

    if purpose is missing or purpose.decision.state != APPROVED:
        return DENY_AND_REQUEST_REVIEW

    if not isEffective(purpose.decision.version, context.time):
        return DENY

    if not verifyTrustedWorkflow(actor, purposeId, context):
        return DENY

    if not actor.canPerform(operation, asset, context):
        return DENY

    if not purposeAllows(purpose, asset, operation, context):
        return DENY

    fields = allowedFieldProjection(purpose, asset, context)
    return ALLOW_WITH_PROJECTION_AND_AUDIT(fields)
~~~

Đây là pseudocode mô tả cơ chế cần có, không phải một thư viện bảo mật hoàn chỉnh. Trên thực tế còn phải triển khai xác thực, phân quyền theo bản ghi, chống giả mạo claim, bảo vệ tính toàn vẹn policy và điểm kiểm soát ở database, object storage, ETL, BI và các đường xuất khác.

### 8.1. Ví dụ kiểm soát API theo mục đích

~~~text
Endpoint: GET /orders/{orderId}/delivery-view
Purpose: PHYSICAL_DELIVERY
Allowed client: approved fulfillment workload
Conditions:
  - workload authenticated
  - order assigned to requested partner
  - order still in relevant delivery state
  - approved purpose policy active

Allowed fields:
  - order_reference
  - delivery_destination_for_assigned_order
  - necessary_contact_channel

Excluded fields:
  - customer_date_of_birth
  - all_historical_orders
  - payment_secret
  - support_conversation_history
~~~

**Phân quyền thao tác** và **lọc trường đầu ra** đều cần thiết. Nếu service đã được phép đọc đơn, điều đó vẫn không đồng nghĩa được nhận toàn bộ customer profile hoặc truyền nguyên object sang nhà cung cấp khác.

### 8.2. Không quên các đường đi ngoài API chính

Các điểm thường cần áp kiểm soát tương đương gồm:

- Query trực tiếp database hoặc data warehouse.
- Batch ETL, scheduled jobs và các notebook phân tích.
- Event bus, queue, dead-letter queue, file export, webhook.
- Nền tảng log, giám sát, crash reporting.
- Snapshot/backup và quy trình restore.
- Môi trường staging, development, bộ dữ liệu test.
- Pipeline huấn luyện hoặc đánh giá AI và dịch vụ bên thứ ba.

Một purpose registry chỉ hữu ích khi hệ thống **sử dụng quyết định để thực thi**, thay vì lưu metadata mang tính trang trí.

## 9. Mục đích chính đáng và data minimization

Một mục đích rõ ràng là đầu vào quan trọng cho kiểm tra **necessary data**. Nhưng việc công nhận một mục đích không tạo ra quyền thu mọi dữ liệu “có thể sẽ hữu ích”.

| Tình huống | Mục đích | Dữ liệu đủ theo ví dụ | Dữ liệu cần xem lại hoặc tránh |
|---|---|---|---|
| Gửi xác nhận giao dịch | Thông báo đã đặt đơn | Mã đơn, trạng thái, một kênh liên hệ phù hợp | Cả email và điện thoại nếu chỉ cần một; ngày sinh |
| Xác nhận đạt ngưỡng tuổi | Kiểm tra điều kiện | Kết quả đạt ngưỡng và bằng chứng tối thiểu nếu cần | Lưu ngày sinh đầy đủ khi không có căn cứ |
| Báo cáo số đơn theo tháng | Tổng hợp kinh doanh | Tháng, nhóm hàng, số đơn | Email, địa chỉ, ghi chú hỗ trợ |
| Phát hiện truy cập trái phép | Bảo vệ tài khoản/hệ thống | Sự kiện xác thực và dấu hiệu rủi ro cần thiết | Toàn bộ request body hoặc mật khẩu |
| Kiểm thử quy tắc xử lý đơn | Kiểm tra logic | Dữ liệu tổng hợp nhân tạo có đủ trường hợp biên | Snapshot production trọn vẹn |
| Giao kiện hàng | Vận chuyển | Địa điểm và kênh liên hệ cần cho đúng kiện | Lịch sử giao dịch của khách |

Đánh giá necessity nên thực hiện theo **từng field, purpose, operation và recipient**. Ví dụ địa chỉ có thể cần cho vận chuyển, không cần cho báo cáo tổng hợp. Nếu tạo một dataset mới từ nhiều nguồn, cần đánh giá thêm nguy cơ tái nhận diện và mức phân loại của kết quả.

### 9.1. Phân loại, gắn nhãn và purpose phải phối hợp

Một asset có thể có các metadata minh họa:

| Thuộc tính | Giá trị | Ý nghĩa |
|---|---|---|
| asset_id | sales.orders.shipping_address | Định danh dữ liệu |
| data_category | PERSONAL_LOCATION | Loại dữ liệu |
| sensitivity | CONFIDENTIAL | Mức bảo vệ được đánh giá |
| collection_purpose | PHYSICAL_DELIVERY | Vì sao dữ liệu được thu |
| allowed_purposes | Danh sách purpose đã được phê duyệt | Những cách dùng được cho phép |
| necessity_by_purpose | REQUIRED/CONDITIONAL/... | Trường có cần cho từng mục đích không |
| recipient_scope | Bên nhận được duyệt | Ai được nhận phần dữ liệu liên quan |
| retention_policy_id | Mã chính sách thời hạn | Giữ đến khi nào và theo quy tắc nào |
| review_state | APPROVED/NEEDS_REVIEW/... | Quyết định còn hiệu lực không |

Một trường có thể được phân loại **INTERNAL** nhưng **NOT_NECESSARY** cho một mục đích. Khi đó không nên truyền chỉ vì độ nhạy thấp. Một trường **RESTRICTED** dù thật sự cần cho một tác vụ thì vẫn phải bảo vệ và giới hạn truy cập đúng yêu cầu.

## 10. Thay đổi hoặc mở rộng mục đích đã có

Thay đổi mục đích có thể xảy ra mà **không thay schema dữ liệu**. Ví dụ email khách hàng trước đây chỉ phục vụ xác nhận đơn nay được dùng để tạo hồ sơ quảng cáo. Trường vẫn là email nhưng ý nghĩa xử lý và tác động đã đổi.

Các thay đổi nên kích hoạt đánh giá:

1. **Đầu ra mới:** từ thống kê tổng hợp sang xếp hạng từng người.
2. **Bên nhận mới:** thêm đối tác hoặc SaaS xử lý dữ liệu.
3. **Nguồn mới:** kết hợp lịch sử mua với thông tin vị trí hoặc mạng xã hội.
4. **Loại dữ liệu mới:** thêm ngày sinh, ảnh, vị trí chính xác, ghi chú tự do.
5. **Độ chi tiết mới:** từ vùng rộng sang địa chỉ chính xác.
6. **Môi trường mới:** chuyển production sang test, AI vendor hoặc warehouse.
7. **Thời hạn mới:** giữ bản gốc lâu hơn phục vụ mục đích thứ cấp.
8. **Thao tác mới:** từ đọc để hỗ trợ sang profiling, dự đoán hoặc tự động ra quyết định.

### 10.1. Quy trình xử lý thay đổi

~~~mermaid
flowchart LR
    A["Purpose hiện hành"] --> B["Đề xuất thay đổi"]
    B --> C["Xem lại điều kiện cho phép và tác động"]
    C --> D["Đánh giá necessity / classification / sharing"]
    D --> E{"Được phê duyệt?"}
    E -- "Không" --> F["Không mở luồng mới"]
    E -- "Có" --> G["Cập nhật policy và data contract"]
    G --> H["Kiểm thử quyền, masking, retention và xóa"]
    H --> I["Triển khai, giám sát, rà soát"]
~~~

Nếu dữ liệu đã được chuyển cho mục đích mới khi chưa đánh giá, tổ chức cần khoanh vùng luồng đã chạy, bên nhận, bản sao và khoảng thời gian; áp dụng quy trình xử lý sai lệch/sự cố phù hợp, ngừng đường không được phê duyệt khi cần và xử lý dữ liệu dư theo quyết định có thẩm quyền. Không đơn giản sửa nhãn để hợp thức hóa lịch sử xử lý.

## 11. Legitimate purpose và retention, xóa dữ liệu

Đặt mục đích giúp xác định **điểm kết thúc nhu cầu**. Tuy nhiên, các hoạt động khác nhau có thể cần thời hạn riêng và có nghĩa vụ lưu giữ khác với vận hành hằng ngày.

Ví dụ:

- **Mã xác minh tạm thời:** cần trong thời gian xác minh; sau khi hết hiệu lực, không nên giữ nguyên mã chỉ vì thuận tiện gỡ lỗi.
- **Thông tin giao đơn:** có thể cần khi đang giao; sau đó mục đích giao kết thúc nhưng hồ sơ có thể còn cần giữ hạn chế cho tranh chấp hoặc nghĩa vụ khác đã được xác định.
- **Danh sách chiến dịch tiếp thị:** khi một mục đích đã chấm dứt hoặc điều kiện xử lý không còn, việc tiếp tục gửi hoặc giữ dữ liệu cần được xem lại.
- **Báo cáo tổng hợp:** có thể có chính sách lưu khác với dữ liệu chi tiết nguồn, tùy rủi ro và nhu cầu kinh doanh.

Không tự gán một số ngày cố định cho mọi trường trong bài học. **Retention policy** cần được ban hành theo loại hồ sơ, mục đích, yêu cầu áp dụng và lịch sử phê duyệt.

### 11.1. Mô hình vòng đời theo mục đích

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **ACTIVE** | Đang phục vụ mục đích được duyệt | Xử lý trong phạm vi cần thiết |
| **REVIEW_REQUIRED** | Mục đích/điều kiện/chính sách đã thay đổi hoặc chưa rõ | Đánh giá lại; không mở rộng cách dùng khi chưa được phép |
| **PURPOSE_COMPLETED** | Đầu ra đã đạt và không còn nhu cầu xử lý thường xuyên | Dừng sử dụng theo mục đích đó |
| **RESTRICTED_RETENTION** | Có căn cứ riêng để tiếp tục giữ hạn chế | Giới hạn quyền và thao tác |
| **DELETE_OR_DEIDENTIFY** | Không còn căn cứ giữ phần dữ liệu tương ứng | Thực thi xóa hoặc biến đổi phù hợp và xác minh |
| **HOLD_EXCEPTION** | Có yêu cầu tạm giữ riêng đã phê duyệt | Ghi lý do, phạm vi, owner và thời điểm rà soát |

**Mục đích B mới xuất hiện không tự động kéo dài retention của tất cả dữ liệu thuộc mục đích A.** Nếu mục đích B chỉ cần số liệu tổng hợp, nên xem xét tạo kết quả tối thiểu thay vì giữ nguyên bảng nguồn vô hạn.

### 11.2. Bản sao, backup và phục hồi

Xóa trên database chính chưa đồng nghĩa các bản sao đã biến mất. Cần đánh giá cache, queue, event, data warehouse, export, log, backup, môi trường thử và bên nhận ngoài tổ chức. Với backup, cách xóa và xử lý sau restore phụ thuộc chính sách, khả năng kỹ thuật và nghĩa vụ áp dụng; cần có cơ chế ngăn dữ liệu đã hết căn cứ bị đưa trở lại sử dụng trái phạm vi.

## 12. Những dữ liệu dễ bị dùng sai mục đích

### 12.1. Log và telemetry

**Mục đích chẩn đoán sự cố** không mặc nhiên yêu cầu ghi lại toàn bộ request body, cookie, token, nội dung nhắn tin hoặc địa chỉ. Hãy xác định trường nào đủ để truy vết lỗi: mã lỗi, thời gian, route, trace ID, trạng thái xử lý và những dấu hiệu kỹ thuật cần thiết.

Nếu log sẽ được dùng cho **phân tích hành vi cá nhân** hoặc một mô hình chấm điểm mới, đây có thể là mục đích mới cần đánh giá riêng. Đừng kéo dài retention log theo đề xuất mới khi chưa có quyết định.

### 12.2. Dữ liệu kiểm thử

**Kiểm thử phần mềm** là hoạt động có mục đích, nhưng không mặc định cần bản sao production chứa khách hàng thật. Với thử quy tắc tính giá hoặc vận chuyển, dữ liệu giả đáp ứng schema và các trường hợp biên có thể đủ. Nếu thật sự cần dữ liệu thực, phải xác định vì sao, ai được xem, môi trường nào và thời điểm xóa.

### 12.3. Sao lưu và phục hồi

Backup phục vụ phục hồi hoạt động. Dùng một snapshot backup để khai thác dữ liệu marketing hoặc training AI là cách dùng khác cần đánh giá; không thể viện lý do “backup đã tồn tại” để coi hợp lệ.

### 12.4. Dữ liệu dẫn xuất, AI và phân tích

Một bảng tổng hợp hoặc embedding có thể chứa thông tin liên kết, suy luận hoặc khả năng tái nhận diện. Hãy xác định mục đích của phép biến đổi, dữ liệu cần thiết, hệ thống nhận, thời hạn và khả năng rò rỉ thông tin từ đầu ra. **Đã ẩn tên hoặc đã tạo vector không đồng nghĩa mặc nhiên vô danh**.

### 12.5. Chia sẻ với đối tác

Một đối tác được phép giao hàng cho một đơn không tự động có quyền nhận toàn bộ lịch sử mua hàng. Cần **data contract theo mục đích**, field allowlist và giới hạn tài khoản/đơn được phân công; kiểm tra cả luồng phản hồi, retry, log và thời hạn giữ tại bên nhận.

## 13. Kiểm thử và giám sát mục đích được phê duyệt

### 13.1. Kịch bản kiểm thử ở điểm truy cập

~~~text
GIVEN purpose = PHYSICAL_DELIVERY
AND   actor = approved_fulfillment_workload
AND   order is assigned to actor
WHEN  actor requests delivery information
THEN  return only fields permitted for that order and purpose
AND   audit the access

GIVEN purpose = PROMOTIONAL_CAMPAIGN
AND   decision_state = NEEDS_REVIEW
WHEN  a marketing job requests customer_email
THEN  deny access for the proposed purpose
AND   require review before enabling the job

GIVEN purpose = OPERATIONS_REPORTING
AND   approved_output = daily_aggregate
WHEN  analytics executes the report
THEN  output does not contain raw email or shipping address
AND   derived dataset is classified and retained according to its policy

GIVEN a purpose has ended
WHEN  a background job attempts to reuse related data
THEN  enforce current policy and deny any operation lacking authorization
~~~

### 13.2. Những gì cần kiểm tra trong hệ thống thật

- API không chấp nhận purpose do client tùy ý khai để vượt quyền.
- Đường đọc trực tiếp database, BI, export và batch có quyền tương ứng với mục đích.
- Các event không chứa trường ngoài danh sách cho phép.
- Log, trace và APM không tự thu dữ liệu không cần cho chẩn đoán.
- Bên nhận ngoài tổ chức nhận đúng trường, đúng đơn và đúng hợp đồng.
- Dữ liệu thứ cấp có lineage, nhãn và retention riêng.
- Khi một mục đích bị thu hồi, job, token, role và bản sao liên quan được xử lý theo chính sách.

### 13.3. Chỉ số theo dõi

| Chỉ số | Câu hỏi quản trị |
|---|---|
| Tỷ lệ asset/field có mục đích đã duyệt | Có dữ liệu nào không rõ vì sao được giữ? |
| Tỷ lệ mục đích có owner và decision reference | Ai chịu trách nhiệm cho cách sử dụng? |
| Số đề xuất NEEDS_REVIEW đã kích hoạt luồng dữ liệu | Có đường xử lý vượt quy trình không? |
| Số payload chứa field ngoài purpose allowlist | Có truyền dữ liệu thừa không? |
| Số request ngoài mục đích bị chặn | Kiểm soát đang được áp dụng thế nào? |
| Tỷ lệ quyết định được rà soát khi schema hoặc bên nhận đổi | Purpose registry có còn đúng thực tế? |
| Tỷ lệ retention/xóa thành công theo mục đích | Dữ liệu có kết thúc vòng đời như đã quyết định? |

Một tỷ lệ 100% bản ghi có nhãn **purpose_id** không chứng minh bảo vệ tốt nếu nhãn tùy ý, thiếu phê duyệt hoặc không được hệ thống dùng để giới hạn truy cập.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Gọi mọi lợi ích kinh doanh là legitimate purpose | Hợp thức hóa mục đích mơ hồ và tác động chưa đánh giá | Viết đầu ra cụ thể, bằng chứng và điều kiện xử lý |
| Nhầm legitimate purpose với legitimate interests | Dùng sai thuật ngữ và bỏ qua đánh giá theo quy định áp dụng | Tách mục đích, căn cứ và hồ sơ đánh giá |
| “Có dữ liệu rồi thì dùng được” | Tái sử dụng ngoài phạm vi thu ban đầu | Kiểm tra mục đích mới và sự phù hợp |
| “Có consent là thu bao nhiêu cũng được” | Bỏ qua data minimization và phạm vi mục đích | Đánh giá necessity theo từng trường |
| Đánh APPROVED trước khi xác định bên nhận | Luồng chia sẻ có thể vượt mục đích | Ghi rõ recipient, operation và giới hạn |
| Purpose chỉ tồn tại trong tài liệu | API, SQL, export và job không áp được chính sách | Liên kết purpose registry với quyền và data contract |
| Coi tất cả dữ liệu INTERNAL đều dùng được | Nhạy cảm thấp không đồng nghĩa cần thiết | Áp dụng field projection theo purpose |
| Dùng nhãn sensitivity thay cho purpose | Không biết cách dùng nào được phép | Dùng metadata bổ sung theo mục đích và trạng thái |
| Thay mục đích nhưng giữ nguyên policy cũ | Tăng dữ liệu, truy cập và thời hạn ngoài dự kiến | Kích hoạt review và kiểm thử trước triển khai |
| Quên log, test, backup, AI | Dữ liệu được dùng ngoài phạm vi qua đường phụ | Kiểm kê toàn vòng đời và bản sao |
| Gắn retention ID nhưng không xóa | Dữ liệu tồn tại quá nhu cầu | Có cơ chế thực thi và bằng chứng |
| Thay đổi nhãn làm mất lịch sử quyết định | Không kiểm tra được hoạt động ở thời điểm cũ | Phiên bản hóa, ghi hiệu lực, audit |

## 15. Bài tập thực hành

Một nền tảng giao hàng thu **mã đơn, địa chỉ nhận, email, số điện thoại, loại sản phẩm, trạng thái giao và ghi chú hỗ trợ** để hoàn tất giao nhận. Ba nhóm gửi đề xuất:

1. **Vận hành** muốn tạo biểu đồ tỷ lệ giao trễ theo quận và tuần.
2. **Tiếp thị** muốn gửi ưu đãi dựa trên địa chỉ, lịch sử sản phẩm và ghi chú của khách.
3. **Kỹ thuật** muốn chuyển toàn bộ dữ liệu khách vào môi trường phát triển để kiểm thử thuật toán dự đoán thời gian giao.

### Yêu cầu

1. Viết tuyên bố mục đích cụ thể cho từng đề xuất.
2. Phân biệt mục đích nào có thể được đánh giá để tiếp tục, đề xuất nào chưa đủ chứng cứ và cần thiết kế lại.
3. Liệt kê trường cần thiết, có điều kiện, không cần; đề xuất phương án ít dữ liệu hơn.
4. Nêu ít nhất bốn điều kiện/kiểm soát phải xác minh trước khi đưa luồng mới vào production.
5. Mô tả các tác động tới classification, labeling, sharing, retention và xóa.
6. Viết hai tình huống kiểm thử để bảo đảm một mục đích chưa được phê duyệt không lấy dữ liệu.

### Hướng giải tham khảo

| Đề xuất | Mục đích cụ thể | Dữ liệu/kiểm soát gợi ý |
|---|---|---|
| **1. Báo cáo giao trễ** | Tính tỷ lệ giao trễ theo quận/tuần nhằm điều chỉnh phân bổ tuyến giao | Chỉ cần vùng, tuần, trạng thái/trễ và số đơn tổng hợp; xử lý suy ra vùng trong boundary được phép, kiểm tra nhóm nhỏ và phân loại dataset dẫn xuất |
| **2. Ưu đãi cá nhân** | Xây dựng nhóm người nhận ưu đãi theo tiêu chí xác định, với kênh liên lạc được phép | Cần đánh giá mục đích thứ cấp, điều kiện xử lý, tiêu chí phân nhóm, tác động; ghi chú hỗ trợ có thể chứa dữ liệu nhạy cảm và không nên mặc định dùng; chỉ đưa những trường thật cần nếu được phê duyệt |
| **3. Kiểm thử thuật toán** | Xác minh thuật toán dự đoán giao xử lý đúng dữ liệu và các trường hợp biên | Ưu tiên bộ dữ liệu giả đủ cấu trúc/phân bố, không sao chép nguyên dữ liệu thật. Nếu có nhu cầu ngoại lệ, cần chứng minh và giới hạn phạm vi, quyền, môi trường, retention |

**Các kiểm soát tối thiểu cần xác minh:** mục đích và điều kiện xử lý đã được đánh giá; chủ sở hữu phê duyệt; field allowlist theo bên nhận; nhãn và phân loại đầu ra; kiểm soát truy cập và masking; giới hạn thời hạn/bản sao; log và kiểm thử đường vòng.

**Hai trường hợp kiểm thử minh họa:**

~~~text
GIVEN marketing_purpose.state = NEEDS_REVIEW
WHEN  marketing_job queries support_notes for targeting
THEN  access is denied

GIVEN analytics_purpose.state = APPROVED
AND   approved_output = weekly_zone_summary
WHEN  analytics_job publishes a dataset
THEN  dataset excludes raw_shipping_address, customer_email and support_notes
~~~

Một mục đích có thể mang lại lợi ích rõ ràng nhưng **cách thu và dùng dữ liệu đề xuất vẫn phải được điều chỉnh**. Đánh giá legitimate purpose và data minimization cần đi cùng nhau trước khi triển khai.

## 16. Checklist thiết kế legitimate purpose

- [ ] Có tuyên bố mục đích bằng đầu ra cụ thể, tránh các mô tả bao trùm.
- [ ] Đã phân biệt **mục đích** với **căn cứ/điều kiện được phép xử lý** và lưu hồ sơ tương ứng.
- [ ] Biết dữ liệu đến từ đâu, thu cho mục đích ban đầu nào và có sử dụng thứ cấp không.
- [ ] Có đánh giá tính phù hợp, tác động và lựa chọn giảm dữ liệu khi cần.
- [ ] Từng field có necessity theo purpose, condition và operation.
- [ ] Classification, nhãn sensitivity và data category được cập nhật theo bối cảnh.
- [ ] Đã xác định bên nhận, ranh giới tin cậy, quyền, masking và giới hạn xuất.
- [ ] Có retention policy, điểm kết thúc mục đích, cách xóa và xử lý bản sao.
- [ ] Log, queue, backup, test và AI/analytics được đưa vào kiểm kê.
- [ ] Purpose registry ghi owner, trạng thái, bằng chứng, phiên bản và ngày rà soát.
- [ ] Trạng thái DRAFT/NEEDS_REVIEW/REJECTED không kích hoạt luồng xử lý chưa được phép.
- [ ] Đã kiểm thử điểm truy cập thực, kể cả API, SQL, event và export.
- [ ] Có cơ chế review khi thay đổi mục đích, trường, bên nhận, môi trường hoặc thời hạn.

**Ghi nhớ:** **Legitimate purpose** là nền tảng để giải thích **vì sao dữ liệu được xử lý**, nhưng quyết định có trách nhiệm phải đi xa hơn: xác minh điều kiện xử lý, giới hạn lượng dữ liệu cần dùng, phân loại và gắn nhãn phù hợp, thực thi quyền và masking, kiểm soát bên nhận, retention và xóa ở mọi nơi có bản sao. Mỗi mục đích cần một hồ sơ có thể truy vết và được rà soát khi cách dùng dữ liệu thay đổi.
