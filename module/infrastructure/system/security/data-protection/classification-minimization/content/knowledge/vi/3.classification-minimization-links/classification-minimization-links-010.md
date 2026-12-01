# Đánh giá lại khi mục đích thay đổi

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **thay đổi mục đích xử lý dữ liệu** và phân biệt với thay đổi kỹ thuật không làm đổi mục đích.
2. Giải thích vì sao thay đổi mục đích phải kích hoạt đánh giá lại **data necessity, classification, labeling, quyền truy cập, masking, chia sẻ, retention và xóa**.
3. Xây dựng quy trình đánh giá lại dựa trên mục đích cũ, mục đích mới, loại dữ liệu, nguồn, bên nhận, mức độ can thiệp và phương án giảm dữ liệu.
4. Thiết kế cơ chế chặn hoặc giới hạn luồng xử lý mới khi quyết định chưa được phê duyệt; duy trì lineage, phiên bản chính sách và lịch sử phê duyệt.
5. Áp dụng phương pháp vào các tình huống bán hàng, phân tích, phòng chống gian lận, AI, log và dữ liệu kiểm thử.

> **Nguyên tắc xuyên suốt:** Dữ liệu từng cần thiết và được phân loại phù hợp cho một mục đích không mặc nhiên được phép dùng cho mục đích khác. Khi mục đích thay đổi, cần đánh giá lại **có cần dùng dữ liệu đó không, dùng bao nhiêu, ở đâu, cho ai, trong bao lâu và với biện pháp bảo vệ nào**.

## 1. Mục đích xử lý là một phần của thiết kế bảo vệ dữ liệu

Một hệ thống thường thu thập dữ liệu để hoàn thành một hoạt động cụ thể. Ví dụ, đơn hàng vật lý cần một địa điểm nhận để giao hàng, nhưng chương trình phân tích hành vi mua sắm không mặc nhiên cần địa chỉ đầy đủ của từng khách hàng.

Mục đích xử lý trả lời:

- **Vì sao** một trường dữ liệu được thu thập hoặc sử dụng?
- **Đầu ra** mà hệ thống cần tạo là gì?
- **Ai** xử lý và **ai** nhận kết quả?
- **Dữ liệu nào** cần thiết để đạt đầu ra đó?
- **Đến khi nào** dữ liệu còn cần cho mục đích ấy?
- **Điều kiện** xử lý nào phải được thỏa mãn và ai chịu trách nhiệm phê duyệt?

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, các câu hỏi này kết nối phân loại và tối thiểu hóa dữ liệu. Phân loại cung cấp mức bảo vệ theo rủi ro; gắn nhãn giúp truyền tải thuộc tính dữ liệu; đánh giá necessity xác định tập dữ liệu cần thiết; retention và xóa giới hạn thời gian tồn tại. **Mục đích thay đổi có thể khiến mọi quyết định liên quan phải được xem lại**, dù dữ liệu gốc chưa thay đổi một byte nào.

### 1.1. Ví dụ: cùng một địa chỉ, ba cách dùng

| Cách dùng | Mục đích | Có cần địa chỉ đầy đủ? | Nhận định ban đầu |
|---|---|---|---|
| Tạo lệnh giao hàng | Giao đúng địa điểm đã chọn | Có thể cần, với phạm vi đúng đơn | Cần đánh giá kênh giao và bên nhận; bảo vệ bản rõ |
| Đếm đơn theo tỉnh/thành | Báo cáo phân bố đơn hàng | Thường không; chỉ cần kết quả địa bàn/tổng hợp | Dùng dữ liệu dẫn xuất với độ chi tiết phù hợp |
| Nhắm quảng cáo theo khu phố | Cá nhân hóa tiếp thị | Chưa có bằng chứng cần địa chỉ đầy đủ | Mục đích mới; đánh giá lại điều kiện xử lý và phương án ít dữ liệu |

Cả ba cách dùng đều nói tới “dữ liệu đơn hàng”, nhưng **đầu ra, người nhận và mức dữ liệu cần** khác nhau. Không thể dùng một quyền chung “được đọc bảng đơn hàng” để coi mọi cách dùng đều tương đương.

## 2. Thế nào là thay đổi mục đích?

**Thay đổi mục đích** xảy ra khi dữ liệu được sử dụng để tạo ra một kết quả hoặc phục vụ một lợi ích, quyết định, nhóm người nhận hay hoạt động xử lý **khác với mục đích đã được xác định và phê duyệt**.

Thay đổi có thể trực tiếp hoặc gián tiếp:

- Tái sử dụng email thu để thông báo đơn hàng cho chương trình quảng cáo.
- Dùng lịch sử giao dịch cho mô hình dự đoán hành vi của từng khách.
- Chuyển dữ liệu vận hành sang đối tác cung cấp dịch vụ phân tích mới.
- Đưa log ứng dụng vốn phục vụ chẩn đoán lỗi vào hệ thống chấm điểm người dùng.
- Dùng dữ liệu sản xuất thật để huấn luyện, đánh giá hoặc kiểm thử mô hình AI.
- Kết hợp dữ liệu từ nhiều hệ thống để tạo hồ sơ mới hoặc suy luận đặc điểm chưa từng được thu trực tiếp.
- Giữ dữ liệu lâu hơn để phục vụ một mục đích kinh doanh được đề xuất sau khi giao dịch đã kết thúc.

Điểm cần chú ý: thay đổi **công nghệ** chưa chắc làm đổi mục đích, nhưng vẫn có thể làm đổi rủi ro, nơi lưu, bên nhận hoặc dữ liệu được sao chép.

### 2.1. Phân biệt các loại thay đổi

| Thay đổi | Có phải mục đích mới? | Điều cần rà soát |
|---|---|---|
| Tối ưu câu SQL để tạo cùng báo cáo với cùng trường, quyền và người nhận | Thông thường không | Xác nhận không phát sinh bản sao, log hoặc quyền mới |
| Chuyển kho dữ liệu sang nhà cung cấp lưu trữ khác | Không nhất thiết | Vị trí, bên xử lý, truy cập, bảo vệ, retention và điều kiện chuyển |
| Đổi gửi thông báo trạng thái đơn từ email sang kênh khách chọn | Có thể vẫn cùng mục đích | Trường liên hệ cần thiết, xác thực kênh, bên nhận và hành trình dữ liệu |
| Dùng thông tin giao hàng để chọn khách nhận quảng cáo | Có, thường là mục đích khác | Điều kiện cho phép, minimization, quyền, chia sẻ và thời gian giữ |
| Tạo báo cáo tổng hợp từ đơn đã có | Có thể là mục đích phân tích riêng hoặc mục đích đã được mô tả | Tập trường, khả năng tái nhận diện, quyền, retention |
| Dùng log lỗi để điều tra sự cố an toàn thông tin | Có thể thuộc mục đích an toàn đã được xác định hoặc là mở rộng đáng kể | Chính sách đã ban hành, truy cập, truy vết và thời hạn |
| Thêm trường mới vào cùng chức năng | Chưa chắc đổi mục đích | Necessity, classification, nhãn, API, log, lưu giữ |
| Giữ nguyên trường nhưng cho hệ thống mới nhận | Chưa chắc đổi mục đích | Vai trò bên nhận, ranh giới tin cậy, chia sẻ và biện pháp thực thi |

**Không đánh giá theo tên ticket hay tên phòng ban.** Một yêu cầu mang tên “tối ưu vận hành” vẫn có thể tạo mục đích mới nếu kết quả thực chất là đánh giá cá nhân hoặc tiếp thị. Ngược lại, thay đổi trình bày màn hình chưa chắc cần mở một đợt phê duyệt mục đích mới nếu toàn bộ nghĩa vụ xử lý không đổi.

### 2.2. Mục đích mới và mục đích tương thích

Khi có sử dụng thứ cấp, cần xác định **mục đích mới đã nằm trong phạm vi được xác định hay chưa**, có tương thích với mục đích ban đầu theo chính sách và yêu cầu áp dụng hay không, và có đủ điều kiện để xử lý hay không.

Các yếu tố nên ghi nhận trong đánh giá gồm:

1. **Liên hệ giữa hai mục đích:** đầu ra mới có liên quan hợp lý tới hoạt động ban đầu không?
2. **Bối cảnh thu thập:** dữ liệu được cung cấp ở thời điểm nào, cho hoạt động gì, người liên quan có thể kỳ vọng điều gì?
3. **Loại và mức nhạy cảm:** thông tin liên hệ, giao dịch, thông tin xác thực, dữ liệu suy luận hoặc tập dữ liệu kết hợp?
4. **Tác động:** mục đích mới có thể gây rủi ro đến quyền riêng tư, bảo mật, công bằng, uy tín hoặc quyết định ảnh hưởng cá nhân không?
5. **Biện pháp bảo vệ:** có thể tổng hợp, masking, giả danh, hạn chế truy cập, tách dữ liệu hoặc giảm thời gian giữ không?
6. **Quy tắc áp dụng:** chính sách tổ chức, điều kiện xử lý, hợp đồng và nghĩa vụ của từng khu vực hoặc ngành có cho phép không?

Không được suy ra rằng “có consent” thì mọi cách dùng đều hợp lệ, hoặc “cùng bộ phận nội bộ” thì mọi mục đích đều tương thích. Đồng thời, không nên kết luận mọi trường hợp tái sử dụng đều phải xin một loại chấp thuận như nhau: **điều kiện phù hợp phụ thuộc bối cảnh và quy định áp dụng**. Bài này trình bày quy trình kỹ thuật/quản trị, không đưa ra kết luận pháp lý cho một khu vực tài phán cụ thể.

## 3. Vì sao phải đánh giá lại cả classification lẫn minimization?

Có hai câu hỏi riêng:

- **Classification:** đối tượng dữ liệu ở trạng thái mới cần mức bảo vệ nào, căn cứ trên nội dung, rủi ro, bên nhận và khả năng liên kết?
- **Minimization:** mục đích mới thực sự cần loại dữ liệu nào, số lượng bao nhiêu, độ chi tiết đến đâu, thời gian bao lâu và có cần bản rõ không?

Thay đổi mục đích có thể làm **mức phân loại không đổi** nhưng lại yêu cầu **giảm dữ liệu rất mạnh**. Ví dụ, địa chỉ giao hàng vẫn là dữ liệu cần bảo vệ ở mức cao khi dùng cho báo cáo, song báo cáo chỉ cần số đơn theo vùng nên không được gửi toàn bộ địa chỉ.

Ngược lại, kết hợp nhiều nguồn cho một mục đích mới có thể tạo dữ liệu suy luận hoặc tăng khả năng tái nhận diện; khi đó **phân loại cần xem lại**, dù từng nguồn riêng lẻ đã được đánh giá mức thấp hơn.

| Khía cạnh | Câu hỏi bắt buộc khi đổi mục đích | Hành động có thể phát sinh |
|---|---|---|
| **Necessity** | Từng trường có còn cần cho đầu ra mới? | Loại trường, tổng hợp, thu muộn, giảm độ chính xác |
| **Classification** | Rủi ro khi dùng, kết hợp hay chia sẻ có đổi? | Xem lại mức bảo vệ của nguồn và tập dẫn xuất |
| **Labeling** | Nhãn purpose, sensitivity, category, owner đã phản ánh cách dùng mới? | Tạo/sửa metadata có phiên bản sau phê duyệt |
| **Access** | Ai cần xem, quyền nào, với phạm vi bản ghi nào? | Quyền theo mục đích, vai trò, phạm vi; thu hồi quyền thừa |
| **Masking** | Bên nhận có cần bản rõ không? | Che một phần, sử dụng chỉ báo hoặc aggregate |
| **Sharing** | Có bên nhận hoặc nơi xử lý mới? | Xác định hợp đồng, danh sách trường và kênh truyền |
| **Retention** | Mục đích mới tạo nhu cầu giữ dữ liệu nào, đến khi nào? | Tách thời hạn theo mục đích và xét nghĩa vụ có liên quan |
| **Deletion** | Dữ liệu nào hết căn cứ xử lý, bản sao nào cần xử lý? | Xóa/giảm dữ liệu và xác minh thực thi |
| **Observability** | Log, trace, event có phát sinh dữ liệu mới? | Điều chỉnh redaction, quyền xem và TTL |
| **Testing/backup** | Mục đích mới có nhân dữ liệu sang nơi khác? | Giới hạn bản sao, dữ liệu thử và phương án phục hồi |

**Thay đổi mục đích không mặc nhiên làm tăng hoặc giảm sensitivity.** Quyết định phân loại phải dựa vào rủi ro thực tế; quyết định necessity phải dựa vào kết quả cần đạt. Không dùng một trường để thay thế trường kia.

## 4. Quy trình đánh giá lại trước khi cho phép mục đích mới

Một quy trình khả thi cần có các bước và cổng quyết định cụ thể để tránh “phê duyệt bằng miệng” rồi mới phát hiện dữ liệu đã rò sang nhiều hệ thống.

~~~mermaid
flowchart TD
    A["Yêu cầu dùng dữ liệu cho mục đích mới"] --> B["Mô tả đầu ra, bên nhận, dữ liệu và thay đổi"]
    B --> C["Đối chiếu purpose registry và lineage"]
    C --> D{"Mục đích/điều kiện xử lý hiện tại đã bao phủ?"}
    D -- "Chưa rõ hoặc chưa" --> E["Đánh giá tính phù hợp và điều kiện được xử lý"]
    D -- "Có" --> F["Rà soát tác động kỹ thuật và quyền"]
    E --> G{"Đủ cơ sở để xử lý?"}
    G -- "Không" --> X["Không triển khai cách dùng đề xuất; điều chỉnh phương án"]
    G -- "Có" --> F
    F --> H["Đánh giá necessity, sensitivity, tái nhận diện, bên nhận"]
    H --> I["Thiết kế projection tối thiểu, access, masking, retention, xóa"]
    I --> J{"Owner và các vai trò liên quan phê duyệt?"}
    J -- "Không" --> X
    J -- "Có" --> K["Cập nhật purpose/policy/label có phiên bản"]
    K --> L["Triển khai kiểm soát và kiểm thử"]
    L --> M["Giám sát, audit, rà soát định kỳ"]
    M --> N{"Mục đích, dữ liệu, bên nhận đổi tiếp?"}
    N -- "Có" --> B
    N -- "Không" --> M
~~~

### Bước 1 — Đăng ký yêu cầu thay đổi

Nhóm đề xuất phải mô tả **mục đích mới ở mức đủ kiểm chứng**: câu hỏi nghiệp vụ, đầu ra, dữ liệu nguồn, người dùng kết quả, thời điểm bắt đầu, dự kiến kết thúc và lý do không thể đạt mục tiêu bằng một tập dữ liệu nhỏ hơn.

Ví dụ tốt: “Tổng hợp tỷ lệ giao thất bại theo quận và tuần để cải thiện năng lực vận chuyển, không tạo hồ sơ cá nhân.” Ví dụ chưa đủ: “Sử dụng dữ liệu giao hàng cho phân tích nâng cao.”

### Bước 2 — Xác định nguồn dữ liệu và cách dùng hiện tại

Đọc từ data inventory/catalog đã được tổ chức quản lý: asset ID, data owner, purpose ID đã duyệt, sensitivity, data category, nguồn thu, thời hạn lưu, luồng sao chép và các bên nhận. Đối chiếu **dữ liệu thực tế**, kể cả trường phát sinh, log, event, bản sao.

Không coi một lần gắn nhãn **CONFIDENTIAL** là đủ để hiểu toàn bộ điều kiện sử dụng; cần biết **vì sao có dữ liệu này và các hạn chế gắn với nó**.

### Bước 3 — Xác định phạm vi và điều kiện được xử lý

So sánh mục đích mới với mục đích ban đầu và các chính sách áp dụng. Nếu chưa xác định đủ cơ sở, **không kích hoạt đường sử dụng mới** trong khi đánh giá. Có thể thử nghiệm với dữ liệu tổng hợp hoặc dữ liệu tổng hợp nhân tạo nếu được phép và đáp ứng mục tiêu kiểm thử.

Cần ghi rõ tình huống nào được chấp thuận, điều kiện nào chưa đáp ứng, ai có thẩm quyền quyết định và phương án thay thế.

### Bước 4 — Đánh giá necessity theo trường, theo thao tác

Với mỗi trường dữ liệu:

1. Nếu bỏ trường, đầu ra nào không thể đạt?
2. Có thể chỉ dùng số liệu tổng hợp, mức địa bàn rộng, token, cờ kết quả hay giá trị đã masking không?
3. Có cần bản ghi từng cá nhân hay chỉ kết quả theo nhóm?
4. Có cần toàn bộ lịch sử hay chỉ một khoảng thời gian?
5. Có cần lưu lại dữ liệu gốc sau khi tạo kết quả?
6. Có thể tách các trường nhạy cảm sang nơi xử lý có quyền hẹp hơn không?

Đánh dấu **REQUIRED**, **CONDITIONAL**, **NOT_NECESSARY** hoặc **NEEDS_REVIEW** **cho từng purpose**. Không dùng nhãn necessary=true chung cho toàn bộ dataset.

### Bước 5 — Đánh giá tác động tới classification và dữ liệu dẫn xuất

Kiểm tra:

- Mục đích mới có tạo dữ liệu nhạy cảm hơn qua **kết hợp nguồn**, khả năng suy luận hoặc tái nhận diện không?
- Dữ liệu đã biến đổi có thật sự giảm rủi ro hay vẫn có thể nối với cá nhân?
- Bên nhận có quyền giải mã hoặc truy ngược token không?
- Mức phân loại nguồn và kết quả dẫn xuất nên như thế nào?
- Có yêu cầu bảo vệ bổ sung cho log, backup, bản xuất và thử nghiệm không?

Không mặc định chuyển dữ liệu từ **CONFIDENTIAL** thành **PUBLIC** chỉ vì đã hashing, mã hóa hoặc tổng hợp. Muốn hạ mức cần đánh giá khả năng liên kết với nguồn khác và phê duyệt theo chính sách.

### Bước 6 — Thiết kế và phê duyệt kiểm soát

Cập nhật **data contract**, **field allowlist**, **access policy**, **masking**, **retention**, **sharing**, **audit** và quy trình xóa. Chủ dữ liệu phối hợp với nhóm an toàn thông tin, sản phẩm, quản trị dữ liệu và vai trò tuân thủ khi phù hợp.

Quyết định nên lưu được *ai phê duyệt, lúc nào, phiên bản chính sách nào, bằng chứng nào và điều kiện giới hạn*. Chỉ sau khi đủ quyết định mới cho mục đích mới tiếp cận dữ liệu theo đường đã thiết kế.

### Bước 7 — Triển khai, kiểm thử, giám sát

Thử cả trường hợp **được phép**, **bị từ chối**, **ngoài mục đích**, **quá phạm vi bản ghi**, **dữ liệu không nhãn**, **xuất hàng loạt** và **sử dụng sau hạn**. Quan sát log và luồng dữ liệu để phát hiện dữ liệu bị chuyển ngoài danh sách cho phép.

Việc phê duyệt ban đầu không phải trạng thái vĩnh viễn. Mục đích, mức độ nhạy cảm, bên nhận, nguồn hoặc quy trình có thể thay đổi tiếp và phải kích hoạt vòng đánh giá mới.

## 5. Ví dụ chi tiết: từ giao hàng sang phân tích vận hành và tiếp thị

Giả sử một nền tảng bán hàng có bảng đơn chứa mã đơn, địa chỉ giao, email, thời điểm mua, nhóm sản phẩm và trạng thái giao hàng. Mục đích ban đầu là **xử lý và giao đơn**.

Ba đề xuất được gửi đến nhóm dữ liệu:

- **A — Vận hành:** tổng hợp tỷ lệ giao thất bại theo quận và tuần để điều phối đội giao.
- **B — Tiếp thị:** chọn từng khách dựa trên khu vực cư trú và lịch sử đơn để gửi ưu đãi.
- **C — Kỹ thuật:** sao chép bảng đơn nguyên trạng sang môi trường thử nghiệm nhằm kiểm tra thuật toán tính phí vận chuyển.

### 5.1. Tách mục đích và trường cần thiết

| Trường | Giao đơn ban đầu | A: báo cáo theo quận/tuần | B: tiếp thị cá nhân | C: thử thuật toán |
|---|---|---|---|---|
| order_id | Cần đối chiếu đơn | Có thể không cần trong kết quả tổng hợp | Chưa rõ, cần chứng minh và đánh giá riêng | Có thể dùng ID giả |
| full_shipping_address | Có thể cần để giao tới nơi nhận | Không cần bản rõ sau khi suy ra vùng phù hợp | Đề xuất dùng bản rõ là thay đổi đáng kể, phải kiểm tra tính cần thiết và điều kiện | Ưu tiên bộ địa chỉ giả/mô phỏng đủ cấu trúc |
| customer_email | Có điều kiện cho liên hệ đơn | Không cần | Muốn gửi ưu đãi cần đánh giá mục đích và kênh liên lạc được phép | Không cần email thật |
| purchase_timestamp | Có thể cần theo dõi đơn | Chỉ cần tuần nếu báo cáo theo tuần | Độ chi tiết tùy phân tích đã được duyệt | Có thể dùng thời gian giả |
| product_category | Xử lý loại hàng | Có thể chỉ cần nhóm phục vụ phân tích | Cần đánh giá theo mục đích mới | Dùng bộ hàng mẫu |
| delivery_status | Xử lý trạng thái giao | Cần trạng thái đã chuẩn hóa | Chưa đủ chứng cứ cần cho mọi chiến dịch | Dùng tập trạng thái giả |

**A:** Nên tạo phép tổng hợp ở hệ thống có quyền, chỉ chuyển ra kết quả theo quận/tuần đủ kích thước nhóm để hạn chế tái nhận diện. Nếu báo cáo đã thuộc phạm vi mục đích phân tích được duyệt, vẫn cần kiểm tra thay đổi về độ chi tiết, bên nhận và retention; nếu chưa, đánh giá mục đích mới.

**B:** Không thể lấy việc đã thu địa chỉ để giao hàng làm đủ cơ sở sử dụng bản rõ cho cá nhân hóa quảng cáo. Cần làm rõ mục đích, điều kiện xử lý, kênh được phép, quyền từ chối/giới hạn có áp dụng, tác động tới người liên quan, retention và phương án ít dữ liệu hơn. Kết luận có thể là **không triển khai theo thiết kế đề xuất**, hoặc thiết kế lại với tập dữ liệu, điều kiện và kiểm soát phù hợp.

**C:** Mục đích kiểm thử thuật toán có thể được đáp ứng bằng dữ liệu tổng hợp nhân tạo có đặc tính định dạng, khoảng cách và trường hợp biên cần thiết. Không mặc nhiên sao chép dữ liệu khách hàng thật vào môi trường có quyền rộng hơn, log mới hoặc thời hạn lưu không được kiểm soát.

### 5.2. Đánh giá lại phân loại khi dữ liệu được chuyển đổi

Từ địa chỉ giao, hệ thống tạo **delivery_zone** và báo cáo **delivery_failures_per_zone_week**.

- **Địa chỉ bản rõ:** vẫn mang phân loại phù hợp với rủi ro nhận diện và sử dụng.
- **Delivery_zone theo từng order_id:** có thể còn liên kết trực tiếp tới khách, nên không tự động xem là dữ liệu công khai.
- **Tổng số giao thất bại theo vùng/tuần:** nguy cơ nhận diện có thể giảm, nhưng phải xem **kích thước nhóm**, tính hiếm của dữ liệu, khả năng kết hợp với dữ liệu công khai và chính sách chia sẻ.
- **Hồ sơ khu vực + lịch sử mua của từng khách:** có thể tạo rủi ro suy luận hoặc ảnh hưởng cá nhân mới và cần đánh giá lại sensitivity.

Phân loại phải xem **dữ liệu tại từng điểm biến đổi**, không chỉ sao chép nguyên nhãn từ nguồn sang mọi tập dẫn xuất hoặc hạ nhãn tự động theo tên bảng.

### 5.3. Tạo quyết định có thể truy vết

Bảng review cho đề xuất A:

| Trường | Kết luận minh họa |
|---|---|
| change_id | PURPOSE-REVIEW-EXAMPLE-017 |
| previous_purpose | ORDER_FULFILLMENT |
| proposed_purpose | DELIVERY_OPERATIONS_REPORTING |
| expected_output | Tỷ lệ giao thất bại theo quận và tuần |
| source_assets | orders.delivery_status; orders.shipping_address; orders.completed_at |
| necessity | Chỉ cần vùng được suy ra, tuần và trạng thái; không xuất email và địa chỉ bản rõ |
| transformation | Tính vùng trong phạm vi xử lý có quyền, sau đó tổng hợp |
| recipient | Nhóm vận hành đã được phân quyền |
| output_classification | Chờ hoặc đã đánh giá theo rủi ro dữ liệu tổng hợp; không tự đặt PUBLIC |
| retention | Theo chính sách riêng của báo cáo, phải được phê duyệt |
| decision_state | APPROVED chỉ sau khi hoàn tất đánh giá và kiểm soát |

Đây là bản ghi giả định. Trạng thái **APPROVED** chỉ được ghi khi quyết định thực tế đã được chủ sở hữu có thẩm quyền xác nhận.

## 6. Thiết kế metadata để quản lý nhiều mục đích

Một trường có thể được phép sử dụng cho nhiều mục đích, mỗi mục đích lại cần điều kiện khác nhau. Do đó nên tách:

1. **Thuộc tính dữ liệu:** loại dữ liệu, nguồn, classification, owner, lineage.
2. **Quan hệ xử lý theo mục đích:** purpose ID, trường được dùng, loại hành động được phép, bên nhận, thời hạn, căn cứ và quyết định phê duyệt.
3. **Kiểm soát thực thi:** access policy, masking, export, retention, deletion, giám sát.

Ví dụ metadata giả lập:

~~~yaml
asset: sales.orders.shipping_address
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
source_purpose: ORDER_FULFILLMENT
owner: order_data_owner
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    decision: APPROVED
    necessary: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    permitted_operations: [READ_FOR_DELIVERY]
    recipients: [fulfillment_service, approved_delivery_partner]
    retention_policy_id: RET_DELIVERY_ADDRESS_V1
  - purpose_id: DELIVERY_OPERATIONS_REPORTING
    decision: APPROVED
    necessary: DERIVED_AGGREGATE_ONLY
    permitted_operations: [DERIVE_ZONE_AND_AGGREGATE]
    recipients: [controlled_aggregation_pipeline]
    output_policy_id: POLICY_ZONE_WEEK_REPORT_V1
  - purpose_id: PERSONALIZED_MARKETING
    decision: NOT_APPROVED
    necessary: NEEDS_REVIEW
    permitted_operations: []
policy_version: "3"
~~~

Dạng trên là **minh họa thiết kế**, không phải schema chuẩn phải dùng nguyên xi. Điểm quan trọng là **sự cho phép gắn với mục đích và thao tác**, thay vì nhãn toàn cục kiểu **allowed=true**.

**Không đặt dữ liệu thật như địa chỉ, email, token hoặc nội dung nhạy cảm vào tên nhãn.** Metadata cần mô tả thuộc tính, chính sách và tham chiếu asset; metadata cũng cần được kiểm soát quyền sửa và audit.

### 6.1. Một nhãn không đủ cho mọi quyết định

Giả sử trường có nhãn **CONFIDENTIAL**. Nhãn này cho biết cần bảo vệ ở mức phù hợp, nhưng không đủ để quyết định:

- Được dùng cho chiến dịch quảng cáo không?
- Được gửi sang đối tác phân tích không?
- Có cần giữ sau khi giao hàng không?
- Nhân viên chỉ xem tổng số có cần thấy bản rõ không?

Các quyết định này cần **purpose**, **necessity**, **recipient**, **operation**, **retention** và **policy state**. Nếu thiếu metadata hoặc quyết định đã hết hiệu lực, hệ thống phải xử lý an toàn theo chính sách, không mặc định mục đích mới được phép.

## 7. Thực thi purpose gate trước khi truy cập dữ liệu

Ở hệ thống dữ liệu lớn, chỉ kiểm tra bằng tài liệu có thể không đủ. Cần thiết kế điểm kiểm soát sử dụng metadata để cho phép hoặc từ chối hành động.

Giả mã minh họa:

~~~text
function authorizeDataUse(actor, asset, purpose, operation, context):
    decision = purpose_registry.lookup(asset.id, purpose)

    if decision is missing:
        return DENY_AND_REQUEST_REVIEW

    if decision.state != APPROVED:
        return DENY_AND_REQUEST_REVIEW

    if decision.policy_version is expired:
        return DENY_AND_REQUEST_REVIEW

    if operation not in decision.permitted_operations:
        return DENY

    if not actor.has_permission(asset, purpose, operation, context):
        return DENY

    if not context.satisfies(decision.conditions):
        return DENY

    return ALLOW_WITH_FIELD_PROJECTION_AND_AUDIT
~~~

Điểm kiểm soát thực tế cần phối hợp chính sách theo **danh tính, vai trò, mục đích, tập bản ghi, môi trường, kênh chia sẻ và thời điểm**. Không chấp nhận giá trị **purpose** tự khai từ client như bằng chứng đủ để cấp quyền. Quyền hạn và mục đích phải được xác nhận từ workflow, token/claims có độ tin cậy phù hợp và hệ thống phê duyệt.

### 7.1. Cho bên nhận đúng lượng dữ liệu cần

Ngay cả khi một mục đích mới đã được duyệt, mỗi bên nhận chỉ được lấy **projection** đã duyệt.

~~~text
function buildDeliveryReport(sourceRows, approvedPolicy):
    require approvedPolicy.purpose == DELIVERY_OPERATIONS_REPORTING
    require approvedPolicy.state == APPROVED

    zoneWeeklyCounts = aggregateByZoneAndWeek(
        selectOnly(sourceRows, [shipping_address, completed_at, delivery_status]),
        deriveZoneInsideControlledBoundary = true
    )

    output = suppressOrAdjustSmallGroups(zoneWeeklyCounts)
    enforceOutputClassificationAndRecipients(output, approvedPolicy)
    return output
~~~

Đây là giả mã mô tả yêu cầu kiến trúc; **suppressOrAdjustSmallGroups** chỉ là gợi ý giảm rủi ro, không bảo đảm ẩn danh tuyệt đối. Nhóm nhỏ, vùng hiếm, dữ liệu công khai và khả năng ghép nguồn vẫn phải được đánh giá.

### 7.2. Ranh giới triển khai

Không nên tin rằng chỉ thêm điều kiện vào API chính là đủ. Dữ liệu có thể được đọc qua SQL, export, truy vấn BI, job nền, debug log, object storage và bản sao. Cần xác định nơi nào thực thi chính sách và kiểm tra đường vòng.

Ở những nơi chưa thể truyền purpose theo từng truy vấn, có thể tách bảng/view, cấp quyền theo job, kho dữ liệu giảm nhận diện, service account chuyên dụng hoặc data contract theo bên nhận. Thiết kế chi tiết tùy hạ tầng nhưng phải đảm bảo mục đích mới **không tạo quyền truy cập vượt quyết định**.

## 8. Đánh giá lại retention và xóa khi mục đích thay đổi

Một lỗi thường gặp là kéo dài thời hạn giữ dữ liệu cũ chỉ vì có mục đích mới. Cần trả lời:

1. Dữ liệu gốc còn cần cho mục đích ban đầu đến khi nào?
2. Mục đích mới có đủ điều kiện xử lý và giữ dữ liệu nào, với thời hạn riêng không?
3. Có thể **tạo kết quả tổng hợp/đã giảm nhận diện**, sau đó xóa phần trung gian không?
4. Tồn tại nghĩa vụ giữ khác nào phải được tách khỏi mục đích mới?
5. Khi xóa, bản sao trong cache, queue, export, data warehouse, log, test và backup được xử lý theo quy trình nào?
6. Nếu mục đích mới bị từ chối hoặc kết thúc, dữ liệu đã tạo ra được xử lý thế nào?

### 8.1. Phân biệt các trạng thái vòng đời

| Trạng thái | Hành vi mong muốn |
|---|---|
| **ACTIVE_FOR_PURPOSE_A** | Dùng đúng giới hạn cho mục đích A |
| **REVIEW_PENDING_FOR_PURPOSE_B** | Chưa mở đường dùng cho B; chỉ đánh giá với cách truy cập được phép |
| **APPROVED_FOR_PURPOSE_B** | Cho phép hành động và dữ liệu tối thiểu trong giới hạn đã duyệt |
| **PURPOSE_B_ENDED** | Dừng luồng B, xét xóa/giảm dữ liệu phát sinh và xử lý retention riêng |
| **RESTRICTED_RETENTION** | Tiếp tục giữ hạn chế nếu còn căn cứ cụ thể, không dùng cho hoạt động hằng ngày ngoài phạm vi |
| **DELETE_OR_DEIDENTIFY** | Xử lý khi không còn căn cứ phù hợp, có bằng chứng và quản lý bản sao |

Không coi **purpose B đã duyệt** là lý do tự động giữ vô thời hạn **mọi trường của purpose A**. Nếu purpose B chỉ cần một báo cáo theo tuần, có thể giữ báo cáo đã đánh giá thay vì giữ mãi địa chỉ bản rõ để tạo lại.

### 8.2. Quy trình hồi tố khi phát hiện mục đích đã đổi

Có trường hợp pipeline đã gửi dữ liệu sang hệ thống mới trước khi đánh giá. Khi phát hiện:

- Xác định phạm vi dữ liệu, bản sao, người nhận, khoảng thời gian và mức độ truy cập.
- Tạm dừng đường sử dụng mới phù hợp khả năng vận hành và chính sách, ngăn tiếp tục sao chép.
- Đánh giá lại tính phù hợp, rủi ro, classification và dữ liệu cần thiết; thông báo tới vai trò phụ trách xử lý sự cố/tuân thủ nếu quy trình yêu cầu.
- Xóa hoặc giới hạn dữ liệu đã chuyển quá phạm vi theo quyết định có thẩm quyền; kiểm tra backup, log, export và dữ liệu dẫn xuất.
- Cập nhật quyền, kiểm thử, giám sát và lưu hồ sơ khắc phục.

Không đơn giản thay metadata từ mục đích cũ thành mục đích mới để hợp thức hóa mọi bản sao đã phát sinh. Hệ thống cần bảo toàn **lịch sử quyết định và thời điểm chính sách có hiệu lực**.

## 9. Thay đổi mục đích trong log, backup, test và AI

### 9.1. Log và telemetry

Ban đầu log được ghi để chẩn đoán lỗi API: route, status code, trace ID, timestamp. Nhóm phân tích sau đó muốn dùng log để suy ra thói quen truy cập cá nhân nhằm đánh giá người dùng.

Đây là thay đổi về **đầu ra và tác động**, có thể phát sinh mục đích mới. Cần hỏi có thật sự cần định danh cá nhân, log chi tiết và lịch sử dài hay chỉ cần số liệu tổng hợp, và mục đích/điều kiện xử lý có bao phủ không.

Tránh mở rộng retention log hoặc ghi thêm request body trước khi đánh giá. Redaction, quyền truy cập và lưu giữ của log phải phù hợp mục đích thực tế.

### 9.2. Backup

Backup được tạo để phục hồi dữ liệu và duy trì hoạt động. Việc dùng toàn bộ bản backup cho một chiến dịch khai thác dữ liệu mới không tự trở thành hợp lệ chỉ vì dữ liệu đã tồn tại. **Mục đích phục hồi** và **mục đích phân tích** có phạm vi người nhận và dữ liệu cần khác nhau.

Khi phục hồi một bản cũ, cần đảm bảo các giới hạn mới, các dữ liệu đã hết hạn hoặc những quyết định xóa được xử lý theo chính sách, không tự mở lại đường dùng bị thu hồi.

### 9.3. Môi trường kiểm thử

Lấy dữ liệu thật sang môi trường phát triển để test chức năng có thể tạo thêm người nhận, quyền, log và thời hạn lưu. Đối với bài toán kiểm tra tính đúng của công thức, **dữ liệu tổng hợp nhân tạo** với các trường hợp biên có thể đủ. Nếu cần dùng dữ liệu thật, đánh giá mục đích, tính cần thiết và các kiểm soát tương ứng.

### 9.4. AI và phân tích nâng cao

Dùng nội dung hỗ trợ khách hàng để giải quyết yêu cầu là một mục đích; dùng toàn bộ nội dung đó để **huấn luyện hoặc tinh chỉnh mô hình** có thể là mục đích khác. Cần làm rõ:

- Đầu ra và các loại dữ liệu đầu vào thực sự cần.
- Có cần định danh khách, nội dung bản rõ hoặc toàn bộ lịch sử không?
- Nhà cung cấp, hệ thống huấn luyện hoặc hạ tầng lưu tạm có nhận dữ liệu không?
- Dữ liệu có thể được tái tạo hoặc tiết lộ qua kết quả không?
- Thời hạn giữ dữ liệu gốc, checkpoint, embedding, log prompt và dữ liệu đánh giá là bao lâu?
- Đã có điều kiện cho phép sử dụng, quyền truy cập và chính sách xóa đối với mục đích mới chưa?

**Embedding, vector hoặc dữ liệu đã ẩn tên không mặc nhiên vô danh.** Tính có thể liên kết, suy luận lại và lộ qua truy vấn vẫn cần đánh giá. Không hạ classification chỉ vì dữ liệu đã được biến đổi sang biểu diễn số.

## 10. Quản trị thay đổi: ai phê duyệt và lưu hồ sơ gì?

Đánh giá lại cần cơ chế trách nhiệm rõ ràng. Phân vai dưới đây chỉ là ví dụ; tổ chức có thể gộp hoặc tách vai trò theo quy mô.

| Vai trò | Trách nhiệm trong thay đổi mục đích |
|---|---|
| **Business/Product owner** | Mô tả đầu ra, nhu cầu, phương án ít dữ liệu hơn, lợi ích và thời điểm |
| **Data owner** | Quyết định cho phép dùng các asset theo phạm vi và điều kiện đã phê duyệt |
| **Data steward** | Kiểm kê, metadata, lineage, taxonomy, chất lượng nhãn và bằng chứng |
| **Security/Privacy/Compliance** | Rà soát rủi ro, điều kiện sử dụng, bảo vệ và nghĩa vụ áp dụng theo tổ chức |
| **Engineering/Data platform** | Thiết kế projection, phân quyền, masking, retention, xóa, ghi audit, kiểm thử |
| **Operations/Incident response** | Theo dõi luồng thật, phát hiện sai lệch và phối hợp xử lý khi phát sinh |

Một bản ghi review nên có ít nhất:

| Thuộc tính | Nội dung |
|---|---|
| change_id, reviewer, decision_at | Định danh và lịch sử phê duyệt |
| old_purpose, proposed_purpose | Mục đích đang có và đề xuất mới |
| data_assets, data_categories | Asset và loại dữ liệu liên quan |
| existing_classification, proposed_classification | Phân loại hiện tại và đánh giá lại |
| necessity_by_field | Trường nào cần, có điều kiện, hoặc bị loại |
| recipients, location, operations | Người nhận, nơi xử lý và hành động dự kiến |
| conditions_and_evidence | Điều kiện xử lý và bằng chứng đánh giá |
| controls | Access, masking, projection, retention, xóa, log |
| decision_state, policy_version | APPROVED / REJECTED / NEEDS_REVIEW và phiên bản |
| effective_at, review_due, rollback | Thời điểm hiệu lực, rà soát và phương án khôi phục |

Không sửa đè làm mất lịch sử: khi mục đích thay đổi tiếp hoặc bị thu hồi, phải biết **phiên bản nào đã áp dụng tại thời điểm nào**. Data lineage cần nối được dữ liệu nguồn tới tập dẫn xuất và bên nhận để kiểm tra impact và thực thi xóa.

## 11. Kiểm thử thay đổi mục đích

### 11.1. Kiểm thử tại cổng truy cập

~~~text
GIVEN asset = sales.orders.shipping_address
AND   requested_purpose = PERSONALIZED_MARKETING
AND   purpose_decision = NOT_APPROVED
WHEN  marketing_service requests individual addresses
THEN  request is denied
AND   event is audited

GIVEN asset = sales.orders.shipping_address
AND   requested_purpose = DELIVERY_OPERATIONS_REPORTING
AND   approved_operation = DERIVE_ZONE_AND_AGGREGATE
WHEN  reporting_job executes
THEN  only approved fields enter the controlled aggregation boundary
AND   output excludes raw addresses, emails and authentication secrets

GIVEN report policy is expired or purpose decision is under review
WHEN  a downstream service requests data
THEN  the configured safe default applies
AND   the owner is notified for review
~~~

Các kiểm thử trên nên đi kèm xác minh ở điểm nối thật: SQL, API, event bus, warehouse, BI, export, object storage và những hệ thống có quyền đọc trực tiếp. Nếu một bên nhận có thể truy vấn bảng nguồn không qua purpose gate, kiểm soát API đơn lẻ sẽ không đủ.

### 11.2. Kiểm thử retention và thay đổi ngược

~~~text
GIVEN purpose B was approved with a limited dataset
WHEN  purpose B is retired
THEN  new processing and exports for B stop
AND   B-specific access permissions are revoked
AND   derived copies follow the approved deletion/retention policy

GIVEN source data are restored from an older backup
WHEN  the system resumes operation
THEN  current purpose policies are enforced
AND   previously expired or deleted records are reconciled per recovery policy
~~~

Không dùng câu “đã cập nhật nhãn” làm tiêu chí nghiệm thu duy nhất. Cần chứng minh **hành vi thực tế** của hệ thống đã thay đổi.

### 11.3. Chỉ số theo dõi

- **Review coverage:** tỷ lệ đề xuất mục đích mới có quyết định và owner trước khi triển khai.
- **Necessity coverage:** tỷ lệ trường được xuất cho mục đích mới có lý do và điều kiện rõ ràng.
- **Policy drift:** số luồng thực tế khác danh sách field/recipient/operation đã duyệt.
- **Stale decisions:** số quyết định chưa được rà soát khi mục đích, schema hoặc bên nhận đổi.
- **Propagation quality:** tỷ lệ tập dẫn xuất giữ lineage và metadata bảo vệ phù hợp.
- **Access violations:** số yêu cầu ngoài mục đích bị chặn và được điều tra.
- **Retention compliance:** mức độ xóa/hạn chế đúng chính sách với dữ liệu gốc và tập phát sinh.

Chỉ số cao về số lượng nhãn không chứng minh đánh giá thành công nếu dữ liệu thô vẫn được đưa sang mọi hệ thống hoặc các truy vấn ngoài mục đích vẫn được phép.

## 12. Sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| “Đã thu hợp lệ cho A thì dùng được cho B” | B có mục đích và điều kiện xử lý khác | Đánh giá riêng tính phù hợp và phạm vi B |
| Gắn nhãn sensitivity rồi bỏ qua purpose | Mức bảo vệ không phải quyền sử dụng chung | Lưu và thực thi purpose-specific decision |
| Luôn giữ nguyên classification khi ghép dữ liệu | Tập mới có thể tạo suy luận/tái nhận diện | Đánh giá tập dẫn xuất và bên nhận |
| Luôn hạ sensitivity sau masking/hash | Có thể đảo, nối hoặc suy ra cá nhân | Xem hiệu quả biến đổi và khả năng liên kết |
| Mục đích mới “phân tích” nên nhận toàn bộ bảng | Đầu ra thường chỉ cần một phần hoặc tổng hợp | Thiết kế field projection theo câu hỏi báo cáo |
| Phê duyệt trên tài liệu nhưng không đổi quyền | Pipeline vẫn có thể gửi trường thừa | Triển khai và kiểm thử ở mọi điểm đọc/chia sẻ |
| Nhãn cũ bị ghi đè, không có lịch sử | Không biết dữ liệu từng được xử lý với quyết định nào | Dùng phiên bản và thời gian hiệu lực |
| Kéo dài retention toàn bộ nguồn vì mục đích mới | Giữ dữ liệu không cần, tăng rủi ro và bản sao | Tách dữ liệu kết quả, retention theo purpose |
| Quên log, backup, test và AI pipeline | Dữ liệu lan sang nơi quyền rộng, khó xóa | Kiểm kê và kiểm soát cả luồng phụ |
| Đổi mục đích âm thầm qua ticket nhỏ | Bỏ qua chủ sở hữu và review | Dùng cổng review dựa trên thay đổi thực tế |
| Thấy “NEEDS_REVIEW” là cho phép tạm | Quyết định chưa có căn cứ | Dùng mặc định an toàn, chỉ mở khi đủ điều kiện |

## 13. Bài tập thực hành

Một tổ chức có dữ liệu **lịch sử đơn hàng** gồm mã đơn, email, địa chỉ nhận, ngày mua, nhóm sản phẩm và ghi chú hỗ trợ. Ban đầu dữ liệu được thu để hoàn thành đơn và giải quyết yêu cầu sau bán. Nhóm phân tích đề xuất ba hoạt động:

1. **Báo cáo** số đơn mỗi tuần theo vùng để điều chỉnh nhân sự.
2. **Chấm điểm** khả năng mua lại của từng khách hàng, kết hợp ghi chú hỗ trợ.
3. **Kiểm thử** thuật toán phân vùng trên bản copy database production trong môi trường phát triển.

**Nhiệm vụ:**

- Phân biệt mục đích hiện tại và ba mục đích mới; nêu điều gì phải được xác minh.
- Với từng đề xuất, chỉ ra dữ liệu thật sự cần, dữ liệu có thể loại, mức phân loại cần xem lại, người nhận và retention.
- Xác định điều kiện bắt buộc trước khi cấp quyền.
- Viết ba kiểm thử phát hiện việc dùng ngoài phạm vi.

### Hướng giải tham khảo

| Đề xuất | Hướng đánh giá và phương án ít dữ liệu |
|---|---|
| **1. Báo cáo theo vùng/tuần** | Dùng vùng đã suy ra, tuần và số đơn tổng hợp; không xuất email, ghi chú hỗ trợ hoặc địa chỉ bản rõ. Xem nguy cơ nhận diện từ nhóm nhỏ, quyền báo cáo và retention kết quả. |
| **2. Chấm điểm cá nhân** | Đây là mục đích có tác động và suy luận mới; phải đánh giá điều kiện sử dụng, necessity của ghi chú (có thể chứa dữ liệu rất nhạy cảm), quyền, tác động và phương án khác. Không kích hoạt pipeline đọc dữ liệu khi chưa có quyết định; có thể cần loại ghi chú hoàn toàn hoặc không thực hiện đề xuất. |
| **3. Kiểm thử thuật toán** | Ưu tiên dữ liệu tổng hợp nhân tạo có độ phân bố và trường hợp biên phù hợp. Không sao chép database production trọn vẹn. Nếu phải dùng dữ liệu thật, cần điều kiện, phân loại, quyền hẹp, thời hạn, môi trường bảo vệ và quy trình xóa riêng. |

**Các ví dụ kiểm thử:** dịch vụ báo cáo không nhận email/địa chỉ bản rõ; pipeline chấm điểm không thể đọc ghi chú khi mục đích chưa phê duyệt; môi trường test không chứa dữ liệu thật hoặc có bằng chứng phê duyệt và kiểm soát ngoại lệ theo chính sách.

## 14. Checklist trước khi triển khai mục đích mới

- [ ] Mục đích hiện tại và mục đích đề xuất được mô tả bằng đầu ra cụ thể.
- [ ] Đã xác định mục đích đề xuất thuộc phạm vi hiện có hay cần đánh giá riêng.
- [ ] Điều kiện được xử lý và người phê duyệt đã được xác minh theo chính sách áp dụng.
- [ ] Có kiểm kê nguồn, trường, bên nhận, luồng dữ liệu và tập dẫn xuất.
- [ ] Mỗi trường có necessity decision theo mục đích mới, kèm phương án ít dữ liệu hơn.
- [ ] Classification và khả năng tái nhận diện được xem lại ở dữ liệu nguồn/kết quả.
- [ ] Purpose, sensitivity, recipient, operation và retention được lưu bằng metadata có phiên bản.
- [ ] Quyền đọc, masking, field allowlist và export đã được cấu hình theo quyết định.
- [ ] Có kế hoạch cho log, cache, queue, backup, test và các đường AI/analytics có liên quan.
- [ ] Có thời hạn hiệu lực, rà soát, quy trình chấm dứt và xóa/giảm dữ liệu.
- [ ] Kiểm thử chặn ngoài mục đích, truy cập bản rõ, xuất dữ liệu thừa và sử dụng sau hạn đã đạt.
- [ ] Có owner, hồ sơ quyết định, audit và cơ chế phát hiện dữ liệu đang được dùng ngoài phạm vi.

**Kết luận:** Đánh giá lại khi mục đích thay đổi là cầu nối thực hành giữa **classification** và **data minimization**. Một quyết định tốt không dừng ở câu “dữ liệu có nhạy cảm không?”, mà xác định **mục đích nào được phép**, **cần phần dữ liệu nào**, **được dùng ở đâu**, **ai được truy cập**, **đến khi nào** và **hệ thống thực thi ra sao**. Khi các điều kiện này thay đổi, chính sách, nhãn, quyền, retention và dữ liệu dẫn xuất phải được xem lại trước khi mở rộng xử lý.
