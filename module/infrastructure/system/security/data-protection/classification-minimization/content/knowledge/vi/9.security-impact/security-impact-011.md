# Impact level decision

Trong chương **Tác động bảo mật** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **impact level decision** là quyết định xác định mức độ nghiêm trọng của hậu quả tiềm tàng nếu tính **bí mật (Confidentiality — C)**, **toàn vẹn (Integrity — I)** hoặc **sẵn sàng (Availability — A)** của một tài sản dữ liệu bị suy giảm. Kết quả được dùng để gắn nhãn phân loại, đặt yêu cầu bảo vệ và ưu tiên các biện pháp tối thiểu hóa, kiểm soát quyền, masking, chia sẻ, retention, xóa, quản trị log, bản sao và dữ liệu kiểm thử.

Khác với thao tác chọn một nhãn theo cảm giác, quyết định mức tác động cần có **đối tượng rõ ràng, kịch bản hậu quả, tiêu chí phân cấp, bằng chứng, chủ thể phê duyệt và điều kiện rà soát**. Tên bảng dữ liệu, công nghệ lưu trữ hay việc đã mã hóa không tự xác định mức tác động.

> **Nguyên tắc trọng tâm:** Mức tác động mô tả **hậu quả nếu thuộc tính bảo mật bị mất**, không phải xác suất kẻ tấn công thành công. Biện pháp kiểm soát có thể giảm rủi ro hiện tại, nhưng không tự làm hậu quả tiềm tàng trở nên nhỏ hơn.

Bài học đi từ câu hỏi đánh giá đến bảng quyết định, ví dụ thực tế, metadata và cơ chế vận hành để việc phân loại có thể được giải thích và kiểm tra lại.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tác động bảo mật với độ nhạy cảm, mức rủi ro, mức độ khẩn cấp của sự cố và thời hạn lưu dữ liệu.
2. Đánh giá độc lập hậu quả của mất **C**, mất **I** và mất **A**, thay vì chỉ chọn một nhãn chung.
3. Xây dựng tiêu chí tác động nhất quán theo ảnh hưởng đến con người, hoạt động, tài chính, trách nhiệm và uy tín.
4. Chỉ ra sự khác biệt giữa dữ liệu một bản ghi, một tập dữ liệu tích lũy, bản sao, dữ liệu dẫn xuất và một hệ thống phụ thuộc.
5. Ghi rõ bằng chứng, giả định, độ không chắc chắn và quyết định khi thông tin chưa đầy đủ.
6. Thực hiện luồng đề xuất, tham vấn, phê duyệt, xử lý bất đồng và định kỳ đánh giá lại impact.
7. Ánh xạ kết quả tới quyền truy cập, masking, minimization, log, backup, chia sẻ, retention và xóa dữ liệu.
8. Đưa quyết định vào data inventory, data map và bài kiểm thử kỹ thuật để chứng minh đã triển khai.

## 2. Impact level decision trả lời câu hỏi gì?

Một tài sản dữ liệu có thể là trường dữ liệu, bản ghi, bảng, dataset, file, sự kiện, báo cáo, khóa truy cập, bản sao hoặc cả kho thông tin. Đối với từng đối tượng, hãy đặt ba câu hỏi giả định:

- **Mất bí mật:** Điều gì xảy ra nếu người không được phép đọc hoặc nhận được dữ liệu này?
- **Mất toàn vẹn:** Điều gì xảy ra nếu dữ liệu bị sửa, làm giả, xóa một phần hoặc trở nên không chính xác mà không được phát hiện kịp thời?
- **Mất sẵn sàng:** Điều gì xảy ra nếu dữ liệu hoặc khả năng sử dụng nó không còn sẵn có đúng thời điểm cần thiết?

Sau đó cần làm rõ: hậu quả ảnh hưởng đến **ai**, trong **hoạt động nào**, với **quy mô bao nhiêu**, trong **khoảng thời gian nào** và **điều kiện nào**.

Ví dụ, một bảng giá đã công bố có thể ít nhạy cảm về bí mật vì mọi người đều được đọc, nhưng có mức tác động cao về toàn vẹn nếu giá bị sửa trái phép làm hệ thống đặt hàng tính sai. Một token tích hợp có thể có tác động lớn về bí mật dù chỉ là chuỗi ký tự ngắn, vì kẻ sở hữu token có thể gọi API hoặc thao tác với dữ liệu khác.

### 2.1. Những khái niệm cần tách biệt

| Khái niệm | Câu hỏi chính | Không nên suy ra |
|---|---|---|
| **Impact level** | Nếu thuộc tính C/I/A bị suy giảm, hậu quả nghiêm trọng ra sao? | Không tự cho biết sự cố có dễ xảy ra hay không |
| **Likelihood** | Sự cố có khả năng xảy ra đến mức nào trong bối cảnh đe dọa hiện tại? | Không tự làm hậu quả của một sự cố nhẹ hay nặng |
| **Risk level** | Tác động và khả năng xảy ra, cùng yếu tố ngữ cảnh, tạo thành mức rủi ro nào? | Không phải tên khác của impact |
| **Data classification** | Tài sản cần nhãn và cách bảo vệ nào theo chính sách? | Không chỉ dựa vào một tiêu chí C |
| **Regulatory obligation** | Có điều kiện pháp luật, ngành hoặc hợp đồng nào áp dụng? | Không có nghĩa mọi dữ liệu thuộc nghĩa vụ đều cùng một impact |
| **Retention** | Giữ vì sao, từ mốc nào, đến khi nào và hết hạn xử lý ra sao? | Không tự tính được từ nhãn High hay Critical |
| **Incident severity** | Một sự cố thực tế đang gây ảnh hưởng gì và cần phản ứng mức nào? | Không luôn bằng impact đã dự kiến của tài sản |

Các quyết định này **liên quan nhưng độc lập**. Một kho dữ liệu có thể được bảo vệ rất tốt, khiến khả năng bị xâm phạm thấp, nhưng nếu toàn bộ dữ liệu bị lộ thì hậu quả vẫn cao.

### 2.2. Impact không phải giá trị tiền duy nhất

Thiệt hại tài chính có thể quan trọng nhưng không thể thay thế những hệ quả khác. Một vụ lộ thông tin cá nhân có thể ảnh hưởng quyền riêng tư, an toàn và lòng tin của người dùng mà không thể quy đổi đáng tin cậy thành một số tiền. Một bản ghi điều khiển vận hành sai có thể tác động tới an toàn con người dù không chứa dữ liệu bí mật.

Vì vậy, khi ra quyết định, tổ chức nên có **các nhóm hệ quả** và tiêu chí để nhận diện mức nghiêm trọng, thay vì bắt mọi nhóm nghiệp vụ tự ước lượng doanh thu thiệt hại.

## 3. Ba chiều tác động C, I, A

### 3.1. Confidentiality — Mất bí mật

Bí mật bị ảnh hưởng khi dữ liệu được đọc, trích xuất hoặc chia sẻ cho chủ thể không được phép.

Các câu hỏi:

- Dữ liệu có định danh hoặc cho phép suy ra một cá nhân không?
- Có bí mật xác thực, khóa, tài liệu nội bộ hoặc thông tin thương mại quan trọng không?
- Có thể dùng dữ liệu để lừa đảo, giả mạo, đe dọa hoặc tiếp cận hệ thống khác không?
- Một người bị lộ hay nhiều người? Dữ liệu chi tiết kéo dài bao lâu?
- Bên nhận có dữ liệu bổ sung để ghép và suy ra thông tin không?
- Có nghĩa vụ bảo mật hoặc giới hạn công bố nào áp dụng?

Ví dụ, việc lộ số điện thoại của một khách hàng và việc lộ một tập dữ liệu hàng triệu bản ghi cùng địa chỉ, lịch sử giao dịch có thể có mức hậu quả khác nhau. **Độ lớn của tập dữ liệu và khả năng liên kết** là thành phần cần xem xét.

### 3.2. Integrity — Mất toàn vẹn

Toàn vẹn bị ảnh hưởng khi dữ liệu bị sửa, làm giả, xóa sai, tráo đổi hoặc không còn đáng tin, đặc biệt khi sự sai lệch làm thay đổi quyết định.

Các câu hỏi:

- Trường này có điều khiển thanh toán, địa chỉ giao, quyền truy cập, trạng thái nghiệp vụ hay không?
- Sai lệch có thể dẫn đến quyết định sai, tổn thất, vi phạm nghĩa vụ hoặc ảnh hưởng an toàn không?
- Sự sửa đổi có được phát hiện qua đối soát, chữ ký, kiểm tra logic hay quy trình xác minh không?
- Có thể khôi phục bản đúng hoặc đối chiếu với nguồn tin cậy không?
- Thời gian tồn tại dữ liệu sai trước khi bị phát hiện làm hậu quả tăng đến đâu?

Ví dụ, một danh sách giá niêm yết có thể công khai về bí mật nhưng thay đổi giá trái phép có thể gây thiệt hại lớn. Vì thế, **dữ liệu Public không đồng nghĩa quyền sửa Public**.

### 3.3. Availability — Mất sẵn sàng

Sẵn sàng bị ảnh hưởng khi dữ liệu không thể được truy cập hoặc sử dụng đúng thời điểm phục vụ nghiệp vụ.

Các câu hỏi:

- Dữ liệu có nằm trên đường thực hiện dịch vụ quan trọng không?
- Nếu mất dữ liệu trong vài phút, vài giờ hoặc lâu hơn, hậu quả thay đổi thế nào?
- Có bản thay thế, cách thực hiện thủ công hoặc hệ thống phục hồi không?
- Phụ thuộc nào bị chặn khi dữ liệu chưa sẵn sàng?
- Hậu quả có liên quan đến an toàn, gián đoạn dịch vụ hoặc cam kết với người dùng không?

Ví dụ, dữ liệu lịch giao hàng trong lúc vận hành có thể có yêu cầu sẵn sàng cao; bản sao lưu chứng từ cuối năm ít khi được đọc không nhất thiết có A cao trong hoạt động hằng ngày, nhưng vẫn cần bảo đảm tính toàn vẹn và khả năng truy xuất khi có yêu cầu hợp lệ.

### 3.4. Đánh giá từng chiều trước khi tổng hợp

Giả sử tài sản X có kết quả:

~~~text
Confidentiality: High
Integrity:       Moderate
Availability:    Low
~~~

Không nên chỉ ghi “High” rồi bỏ chi tiết. Vector C/I/A giúp chọn đúng kiểm soát: giảm quyền đọc và export cho C cao, kiểm tra chính xác và quyền sửa cho I đáng kể, còn yêu cầu phục hồi được quyết định theo A và nhu cầu nghiệp vụ.

Chỉ nên chuyển vector thành **một nhãn tổng hợp** theo quy tắc được tổ chức phê duyệt. Chọn mức lớn nhất là cách minh họa thường dùng, nhưng có thể cần ngoại lệ hoặc điều chỉnh theo bối cảnh; không được coi là công thức phổ quát cho mọi mô hình phân loại.

## 4. Các nhóm hệ quả để làm bằng chứng

Một quyết định có trách nhiệm nên xét **nhiều góc độ ảnh hưởng**. Các nhóm sau là gợi ý để tổ chức thiết kế rubric:

| Nhóm hậu quả | Câu hỏi đánh giá | Ví dụ tình huống |
|---|---|---|
| **Con người và quyền riêng tư** | Dữ liệu lộ hoặc sai gây hại, phân biệt đối xử, lừa đảo hay nguy cơ an toàn không? | Lộ lịch sử di chuyển, địa chỉ, thông tin liên hệ |
| **Hoạt động dịch vụ** | Khách hàng hoặc quy trình trọng yếu bị gián đoạn mức nào? | Không thể giao đơn hoặc xử lý yêu cầu trong giờ cao điểm |
| **Tài chính** | Có phát sinh giao dịch sai, thất thoát, gian lận hoặc chi phí khắc phục lớn không? | Thay đổi sai tổng tiền hoặc người thụ hưởng |
| **Pháp lý và cam kết** | Có nguy cơ không đáp ứng nghĩa vụ bảo mật, hồ sơ, hợp đồng hoặc quyền dữ liệu không? | Chia sẻ dữ liệu ngoài mục đích được duyệt |
| **Uy tín và lòng tin** | Sự cố làm mất lòng tin hoặc khả năng hợp tác ở mức nào? | Công bố trái phép một tập dữ liệu khách hàng |
| **An toàn và sức khỏe** | Dữ liệu sai/mất có thể gây hại trực tiếp tới con người không? | Thông số vận hành ảnh hưởng hệ thống an toàn |
| **Thông tin chiến lược** | Lộ hoặc sửa dữ liệu làm mất lợi thế, bí quyết hoặc kế hoạch quan trọng không? | Lộ kế hoạch kinh doanh trước công bố |
| **Tác động dây chuyền** | Tài sản là đầu vào của bao nhiêu hệ thống hoặc quyết định? | Thay sai trạng thái tài khoản gây lệch nhiều dịch vụ |

Mỗi nhóm cần được định nghĩa bằng **ngưỡng hoặc mô tả được chấp nhận trong tổ chức**. Không nên dùng cùng một ngưỡng doanh thu cho đơn vị nhỏ và nền tảng quy mô quốc gia mà không hiệu chỉnh.

### 4.1. Kết quả khác nhau khi điều kiện khác nhau

Hậu quả cần dựa trên kịch bản **đủ cụ thể**. Ví dụ, cùng là “mất availability của bảng đơn hàng” nhưng:

- Mất bản copy của báo cáo không thiết yếu một giờ.
- Mất database đơn hàng chính trong thời gian bán hàng cao điểm.
- Mất bản ghi chứng từ khi cần đáp ứng một yêu cầu có thời hạn.

Ba kịch bản có hậu quả khác nhau. Ghi rõ tài sản, bối cảnh và giả định để người kiểm tra không nhầm các tình huống.

### 4.2. Không cộng trừ các yếu tố bằng cảm giác

Một bảng biểu điểm số có thể hữu ích để thảo luận nhưng không tự chứng minh tính đúng. Nếu đặt “pháp lý = 3, tài chính = 2, uy tín = 2” rồi cộng ra 7, cần có cơ sở về thang đo, trọng số và cách quy đổi.

Trong bài học này, ưu tiên dùng **rubric định tính có ví dụ neo**. Nếu tổ chức có mô hình định lượng được phê duyệt thì dùng và kiểm chứng mô hình đó, không tự tạo một phương trình rồi xem như chuẩn ngành.

## 5. Xây thang mức tác động nhất quán

Một mô hình minh họa có bốn mức:

- **L1 — Thấp (Low):** hậu quả hạn chế, có thể xử lý trong hoạt động thông thường; ít ảnh hưởng ngoài phạm vi nhỏ.
- **L2 — Trung bình (Moderate):** ảnh hưởng đáng kể tới một nhóm người hoặc quy trình; cần điều phối khắc phục, có tổn thất hoặc gián đoạn không nhỏ.
- **L3 — Cao (High):** hậu quả nghiêm trọng tới nhiều người, hoạt động trọng yếu, nghĩa vụ lớn hoặc niềm tin; cần phản ứng và nguồn lực đáng kể.
- **L4 — Rất cao/Cực kỳ nghiêm trọng (Critical):** hậu quả đặc biệt nghiêm trọng, trên diện rộng hoặc khó phục hồi, có thể liên quan an toàn, hoạt động cốt lõi hay ảnh hưởng lâu dài.

Đây là **thang đào tạo**, không phải một chuẩn áp dụng bắt buộc. Tổ chức có thể dùng ba mức Low/Moderate/High, hoặc bộ nhãn khác. Không tự suy số tiền, số người hay thời gian gián đoạn cố định cho mỗi mức nếu chưa có tiêu chí được phê duyệt.

### 5.1. Bảng rubric khởi tạo

| Tiêu chí | L1 — Thấp | L2 — Trung bình | L3 — Cao | L4 — Rất cao |
|---|---|---|---|---|
| **Ảnh hưởng tới con người** | Bất tiện hạn chế, có khả năng xử lý | Bất lợi đáng kể cho nhóm xác định | Thiệt hại nghiêm trọng hoặc phạm vi lớn | Hậu quả đặc biệt nghiêm trọng, khó đảo ngược |
| **Hoạt động** | Gián đoạn nhỏ, có phương án thay thế | Một quy trình chính bị suy giảm đáng kể | Hoạt động quan trọng bị đình trệ lớn | Khả năng cung cấp dịch vụ cốt lõi bị đe dọa |
| **Tài chính** | Tổn thất trong ngưỡng nhỏ đã phê duyệt | Vượt ngưỡng xử lý thường ngày | Tổn thất lớn theo tiêu chí tổ chức | Tổn thất đặc biệt lớn |
| **Nghĩa vụ/pháp lý** | Ảnh hưởng hạn chế, xử lý đơn giản | Cần xem xét và khắc phục có cấu trúc | Khả năng vi phạm nghĩa vụ quan trọng | Hậu quả pháp lý/khắc phục đặc biệt nghiêm trọng |
| **Uy tín** | Suy giảm trong phạm vi hẹp | Tác động rõ tới nhóm liên quan | Ảnh hưởng đáng kể tới lòng tin | Ảnh hưởng kéo dài, diện rộng |
| **Khả năng phục hồi** | Khắc phục bằng quy trình thường | Cần điều phối và thời gian đáng kể | Khắc phục phức tạp, gián đoạn kéo dài | Khó đảo ngược hoặc mất khả năng phục hồi ở phạm vi lớn |

Khi dùng rubric, phải mô tả **kịch bản**. Một tài sản không tự thuộc L4 chỉ vì có một từ khóa “sức khỏe”, “thanh toán” hoặc “bí mật”. Ngược lại, một tài sản không được hạ xuống L1 chỉ vì hiện tại ít người biết đến.

### 5.2. Neo mức bằng ví dụ có kiểm soát

Mỗi mức nên có ví dụ nội bộ đã được duyệt, chẳng hạn:

- Một bản ghi công bố công khai có C thấp khi bị đọc trái phép vì việc đọc không tạo thêm hậu quả bảo mật đáng kể.
- Một tập thông tin liên hệ giới hạn có thể gây ảnh hưởng rõ khi lộ và cần đánh giá theo số lượng người.
- Một khóa cho phép truy cập nhiều hệ thống có thể gây hậu quả nghiêm trọng dù chỉ là một giá trị.
- Một tệp cấu hình điều khiển quy trình quan trọng có thể có I hoặc A cao hơn C.

Ví dụ neo nên được hiệu chỉnh theo lĩnh vực, quy mô và mức chấp nhận hậu quả của tổ chức; không biến nó thành luật tuyệt đối.

## 6. Đơn vị ra quyết định: trường, tập dữ liệu hay hệ thống?

Mức tác động phụ thuộc **đơn vị được đánh giá**. Một trường đơn lẻ, một bản ghi, toàn bộ database và một export tích lũy có thể tạo hậu quả khác nhau.

| Đơn vị | Điểm cần lưu ý | Lỗi thường gặp |
|---|---|---|
| **Field** | Giá trị có trực tiếp nhạy cảm hoặc ảnh hưởng quyết định? | Xem mã tham chiếu đơn lẻ mà bỏ qua bảng liên kết |
| **Record** | Sự kết hợp trường tiết lộ hoặc quyết định điều gì? | Chỉ gắn nhãn theo trường có tên rõ ràng |
| **Dataset/table** | Quy mô, thời gian bao phủ và khả năng truy vấn hàng loạt? | Coi một triệu bản ghi như một bản ghi |
| **Export/report** | Đầu ra gồm trường nào, tập con nào, còn nhận diện được không? | Mặc định báo cáo tổng hợp luôn Public |
| **Log/event** | Có payload, token, mã định danh, URL và dữ liệu gián tiếp? | Coi mọi log là “Internal” |
| **Backup/snapshot** | Chứa bao nhiêu tập, quyền restore và khả năng truy xuất dữ liệu? | Giả định backup mã hóa thì impact thấp |
| **System/service** | Tác động phụ thuộc, mức gián đoạn và dữ liệu kết hợp? | Gán một mức cho toàn hệ thống rồi bỏ qua kiểm soát field |
| **Dữ liệu dẫn xuất** | Có khả năng liên kết, giải token, suy ngược hay xác định cá nhân? | Hạ nhãn chỉ vì đã hash hoặc bỏ tên |

Có thể gắn nhãn theo **tập dữ liệu đủ đồng nhất để quản trị**, nhưng phải mô tả rõ cấu phần khác mức để áp quyền và retention đúng. Ví dụ, một bảng đơn hàng có thông tin giao hàng cần xóa tương đối sớm và chứng từ cần giữ theo căn cứ khác. Việc ép mọi trường theo một thời hạn có thể dẫn đến giữ dư hoặc xóa thiếu.

### 6.1. Cơ chế phân loại kế thừa

Một bản sao giữ nguyên toàn bộ nội dung thường không được hạ mức impact chỉ vì nó nằm ở test, archive hoặc backup. Khi tạo bản dẫn xuất, có thể đánh giá lại nếu cấu trúc và khả năng suy ra thông tin thay đổi **thực chất**, không chỉ khi đổi định dạng.

Tổ chức có thể có quy tắc “mức tổng hợp không thấp hơn trường nhạy cảm nhất” để tránh hạ nhãn tùy tiện. Đây là **quy tắc bảo thủ**, hữu ích cho nhiều trường hợp nhưng không thay thế đánh giá riêng đối với dữ liệu dẫn xuất đã giảm hoặc thay đổi hậu quả thực tế.

### 6.2. Quy mô và liên kết có thể nâng hậu quả

Ví dụ một sự kiện hỗ trợ:

~~~text
record:     user_ref=U-207; status=REQUEST_RECEIVED
dataset:    hàng triệu sự kiện + thời điểm + địa điểm + lịch sử truy cập
linkage:    bảng ánh xạ user_ref sang tài khoản thật
~~~

Một sự kiện riêng lẻ có thể cung cấp ít thông tin; tập tích lũy với bảng liên kết lại có thể tiết lộ hành vi cá nhân. Do đó, **số lượng bản ghi, chiều dài lịch sử, khả năng truy vấn và dữ liệu bổ trợ** là đầu vào quyết định mức impact.

## 7. Thu thập bằng chứng trước khi chấm mức

Một phiếu đánh giá nên bắt đầu bằng **sự thật đã xác minh**, tách khỏi nhận định và giả định.

| Nhóm thông tin | Câu hỏi phải trả lời | Nguồn bằng chứng có thể dùng |
|---|---|---|
| Định danh tài sản | Tập dữ liệu nào, owner nào, phiên bản nào? | Data inventory, schema, catalog |
| Nội dung | Trường, loại dữ liệu, quan hệ và khả năng liên kết? | Data dictionary, mẫu schema không chứa dữ liệu thật |
| Mục đích | Dùng cho nghiệp vụ/điều kiện nào? | Hồ sơ quyết định mục đích, quy trình nghiệp vụ |
| Quy mô | Bao nhiêu bản ghi/người, bao lâu lịch sử, tăng thế nào? | Metadata đếm tổng, thống kê không định danh |
| Nơi lưu | Database, cache, export, log, backup, test, SaaS nào? | Data map, lineage, cấu hình pipeline |
| Quyền truy cập | Ai có quyền đọc, sửa, export, restore? | Ma trận IAM/RBAC, service account |
| Phụ thuộc | Dữ liệu là đầu vào của quyết định hoặc dịch vụ gì? | Sơ đồ kiến trúc, runbook vận hành |
| Nghĩa vụ | Luật, ngành, hợp đồng hoặc tiêu chuẩn nào cần xem? | Hồ sơ Legal/Privacy/Compliance |
| Khả năng phục hồi | Có nguồn thay thế, đối soát, backup hoặc khôi phục không? | Quy trình backup, kết quả diễn tập |
| Kịch bản hậu quả | Nếu C/I/A mất, ai bị ảnh hưởng và ảnh hưởng thế nào? | Thảo luận owner, chuyên gia nghiệp vụ, sự cố đã ghi nhận |

Không nên đưa **mẫu dữ liệu thật** vào phiếu chỉ để làm bằng chứng rằng có trường nhạy cảm. Dùng tên trường, schema, số liệu tổng hợp và tham chiếu đến tài liệu được phân quyền.

### 7.1. Phân biệt bằng chứng với giả định

Ví dụ:

- **Bằng chứng:** bảng chứa trường địa chỉ và có khoảng hai triệu dòng theo metadata thống kê tại ngày kiểm tra.
- **Giả định:** toàn bộ dòng đều thuộc cá nhân khác nhau và tất cả còn hoạt động.
- **Kịch bản:** bên không được phép tải toàn bộ bảng và ghép với định danh từ nguồn khác.
- **Kết luận:** C có thể cao vì tác động đến số lượng người lớn, nhưng cần rà soát điều kiện liên kết và phạm vi thực tế.

Ghi rõ điểm chưa chắc chắn. Nếu quyết định đang dựa vào một giả định quan trọng, phải có người chịu trách nhiệm xác minh và mốc rà soát thay vì coi đó là sự thật.

## 8. Quy trình ra quyết định mức tác động

~~~mermaid
flowchart TD
    A["Định danh tài sản và phạm vi đánh giá"] --> B["Thu thập metadata, mục đích, người nhận, quy mô"]
    B --> C["Xây kịch bản mất C, I, A riêng"]
    C --> D["Mô tả hậu quả với con người, nghiệp vụ, nghĩa vụ"]
    D --> E["Đối chiếu rubric và ví dụ neo"]
    E --> F{"Bằng chứng có đủ và nhất quán?"}
    F -->|Không| G["Ghi giả định, bảo vệ tạm, yêu cầu bổ sung"]
    G --> B
    F -->|Có| H["Đề xuất C/I/A + lý do cho từng mức"]
    H --> I["Rà soát chéo và phê duyệt theo thẩm quyền"]
    I --> J{"Có bất đồng hoặc ngoại lệ?"}
    J -->|Có| K["Escalate, ghi quyết định và thời hạn rà soát"]
    K --> I
    J -->|Không| L["Ghi nhãn, policy, data map và bằng chứng"]
    L --> M["Thực thi kiểm soát và kiểm thử"]
    M --> N["Rà soát khi nội dung, quy mô hoặc mục đích thay đổi"]
~~~

### Bước 1 — Đóng khung phạm vi

Ghi tài sản nào được quyết định, phiên bản, dataset gồm nhóm trường nào, môi trường và trường hợp sử dụng. Nếu chỉ đánh giá API phản hồi từng đơn, không thể áp kết luận trực tiếp cho full database hoặc bản export hàng loạt.

### Bước 2 — Chọn kịch bản đủ rõ

Ví dụ với dataset giao hàng:

- **C:** người trái quyền lấy được danh sách tên, số điện thoại và địa chỉ.
- **I:** địa chỉ hoặc người nhận bị thay sai, gây giao nhầm.
- **A:** nhân viên giao nhận không truy cập được dữ liệu trong thời gian vận hành.

Không dùng câu quá chung như “bị hack” vì không chỉ rõ thuộc tính bị ảnh hưởng và hậu quả.

### Bước 3 — Mô tả hậu quả theo bối cảnh

Với từng kịch bản, đánh giá đối tượng bị ảnh hưởng, khả năng khắc phục, thời gian, quy mô, tính nhạy cảm và phụ thuộc hệ thống. Có thể nhận hậu quả khác nhau theo trường hợp tấn công một bản ghi, nhiều bản ghi hoặc tập tích lũy; định nghĩa kịch bản dùng trong quyết định.

### Bước 4 — Gán mức cho từng chiều

Tra rubric của tổ chức và ghi lý do tại sao hậu quả đáp ứng mức L2 chứ không phải L1, hoặc mức L3 chứ không phải L4. Nếu có hai mức phù hợp, ghi bất định và đề xuất bảo thủ theo quy trình, sau đó xin xác minh.

### Bước 5 — Rà soát chéo và phê duyệt

Data owner cung cấp hiểu biết nghiệp vụ và chịu trách nhiệm quyết định phân loại theo thẩm quyền; Security/Privacy và chuyên gia vận hành tham vấn hoặc đồng phê duyệt tùy mô hình tổ chức; custodian xác minh dữ liệu có mặt ở đâu và khả năng triển khai.

### Bước 6 — Thực thi và xác nhận

Gắn kết quả vào catalog, nhãn, IAM, API, pipeline, logging, backup và quy trình xử lý vòng đời. Một bản ghi classification được phê duyệt **không tự động chứng minh hệ thống đã tuân thủ**.

### Bước 7 — Rà soát lại

Khi tăng số lượng dữ liệu, thêm trường, đổi bên nhận, ghép dataset, mở export, di chuyển môi trường hoặc dùng dữ liệu cho tác vụ mới, phải xét liệu tác động đã thay đổi không.

## 9. Quy tắc tổng hợp mức tác động

Một tổ chức có thể cần nhãn tổng hợp như **Restricted** hoặc **High**, nhưng không nên bỏ vector C/I/A.

Ví dụ mô hình nội bộ sử dụng số thứ tự L1–L4:

~~~text
C = L3, I = L2, A = L1
aggregate_impact = L3   # nếu chính sách được duyệt dùng quy tắc lấy mức cao nhất
~~~

Quy tắc **lấy mức cao nhất** giúp tránh chọn mức thấp hơn một hậu quả nghiêm trọng, nhưng không mô tả hết yêu cầu xử lý. Một tài sản C thấp, I cao cần hạn chế quyền sửa và bảo đảm toàn vẹn; không nhất thiết cần cấm mọi người đọc.

Một mô hình khác có thể dùng **các profile điều khiển riêng** cho C/I/A mà không cần quy về duy nhất một cấp. Khi có nhãn tổng hợp, cần ghi **phiên bản quy tắc chuyển đổi** để các quyết định từ những nhóm khác nhau có thể so sánh.

### 9.1. Không lấy giá trị trung bình

Nếu C = L4, I = L1, A = L1, trung bình số học sẽ làm yếu đi một thuộc tính rất nghiêm trọng. Trừ khi mô hình định lượng được đánh giá và phê duyệt có lý do cụ thể, không dùng trung bình của nhãn thứ bậc để hạ mức.

### 9.2. Không cộng dồn tác động từ các kịch bản không liên quan

Nếu một phần dataset có I cao vì điều khiển nghiệp vụ, còn một phần khác có C cao vì chứa dữ liệu định danh, cần xem **ai có thể truy cập từng phần** và chính sách nào áp dụng. Nhãn tổng hợp có thể bảo vệ cả dataset, nhưng API và retention theo trường vẫn cần được xác định riêng để tránh giữ dư hoặc cấp sai quyền.

### 9.3. Kết luận phải có lý do ngắn, cụ thể

Thay vì:

~~~text
classification = high
reason = sensitive data
~~~

Nên ghi:

~~~text
confidentiality = high
reason = contact profiles at large scale; linkage to identified accounts
integrity = moderate
reason = incorrect delivery details cause material operational harm
availability = moderate
reason = temporary outage disrupts delivery but manual fallback exists
decision_scope = full production delivery_contact dataset
~~~

Những từ high và moderate là kết quả minh họa, **không phải kết luận thực tế cho một hệ thống được chỉ định**.

## 10. Ví dụ ra quyết định với một hệ thống đơn hàng

Giả sử một nền tảng bán hàng có các tài sản:

1. Danh mục sản phẩm và giá đã công bố.
2. Số điện thoại và địa chỉ của một người nhận.
3. Kho lịch sử giao hàng của nhiều người trong thời gian dài.
4. Mã token phục vụ tích hợp với đối tác.
5. Bảng tổng doanh số theo ngày và sản phẩm.
6. Log truy cập dịch vụ đơn hàng.
7. Backup của toàn bộ cơ sở dữ liệu.

Bảng sau là **bài tập minh họa**, dùng thang L1–L4 đã giới thiệu. Độ đúng phụ thuộc bối cảnh thật và rubric được duyệt.

| Tài sản | C | I | A | Lý do tiêu biểu |
|---|---|---|---|---|
| Giá niêm yết công khai | L1 | L3 | L2 | Ai cũng được đọc; sửa sai giá có thể gây ảnh hưởng lớn |
| Liên hệ của một đơn đang giao | L2 | L2 | L2 | Lộ thông tin, giao nhầm hoặc gián đoạn giao nhận |
| Kho liên hệ và lịch sử giao hàng quy mô lớn | L3 | L3 | L2–L3 tùy phụ thuộc | Quy mô, dữ liệu hành vi và hoạt động xuyên dịch vụ |
| Token có quyền tạo/sửa vận đơn hàng loạt | L3–L4 tùy scope | L3–L4 | L2 | Lộ token có thể tạo khả năng thao tác trái phép |
| Báo cáo tổng doanh số đã kiểm tra suy ngược | L1–L2 | L2–L3 | L1–L2 | C phụ thuộc khả năng nhận diện; I ảnh hưởng quyết định |
| Log chỉ ghi mã tham chiếu | L1–L2 hoặc cao hơn theo nội dung | L2 | L1–L2 | Có thể liên kết mã với người, cần bảo vệ tính tin cậy |
| Backup toàn database | Theo nội dung và quy mô, có thể L3–L4 | L3 | Tùy yêu cầu phục hồi | Bản sao lớn, quyền restore và nguy cơ tái xuất dữ liệu |

Dấu L2–L3 biểu thị **cần thêm thông tin**, không phải giá trị classification hợp lệ nếu hệ thống yêu cầu một mức duy nhất. Sau khi thu thập đủ bằng chứng, người có thẩm quyền phải chọn mức hoặc áp biện pháp tạm theo quy trình.

### 10.1. Chi tiết trường hợp token tích hợp

Một token chỉ dài vài chục ký tự không nhất thiết là tài sản ít tác động. Nếu token có quyền đọc toàn bộ đơn hàng hoặc sửa địa chỉ giao nhận, hậu quả mất bí mật của token có thể tương đương với hậu quả mất quyền kiểm soát các dữ liệu mà nó cho phép truy cập.

Cần đánh giá:

- Quyền thực tế: đọc, ghi, tạo, xóa, export?
- Phạm vi: một đối tác/một tenant hay toàn hệ thống?
- Hạn sử dụng, khả năng thu hồi và phân chia quyền?
- Có thể giám sát, phát hiện, vô hiệu hóa và khôi phục tác động không?

**Kiểm soát quyền ít nhất** giúp giảm tác động dây chuyền của một token, nhưng khi quyết định impact phải nêu rõ kịch bản và phạm vi token đang được đánh giá; không chỉ ghi “token đã mã hóa”.

### 10.2. Chi tiết trường hợp báo cáo tổng hợp

Một báo cáo không chứa tên có thể vẫn cho phép nhận diện khi nhóm rất nhỏ, ví dụ thống kê của một nhóm chỉ có một người ở một địa điểm hoặc thời điểm hiếm. Quyết định mức C cần xem bối cảnh công bố và dữ liệu phụ của người nhận.

Ngược lại, báo cáo được tổng hợp đủ mức, có kiểm tra suy ngược phù hợp và không còn khả năng liên kết đáng kể có thể có C thấp hơn tập gốc. **Đây là quyết định lại dựa trên bằng chứng**, không phải tính chất tự động của mọi truy vấn GROUP BY.

## 11. Trường hợp impact thay đổi theo bối cảnh

### 11.1. Từ một record đến toàn bộ dữ liệu

Rò rỉ một địa chỉ giao hàng có thể gây ảnh hưởng đáng kể; rò rỉ hàng triệu địa chỉ kèm lịch sử giao nhận có thể làm hậu quả lớn hơn do quy mô và khả năng suy ra hành vi.

Nhưng không nhân mức impact theo số dòng một cách máy móc. Đánh giá cần xét dữ liệu có trùng lặp, thực sự gắn với bao nhiêu chủ thể, phạm vi quan hệ và khả năng sử dụng dữ liệu bị lộ.

### 11.2. Khi thêm trường dữ liệu

Một bảng ban đầu chỉ có mã đơn và trạng thái. Sau đó hệ thống thêm số điện thoại, ghi chú giao hàng tự do và vị trí giao nhận. Mức C có thể thay đổi vì nội dung mới; mức I có thể thay đổi nếu trường mới tác động quyết định giao hàng.

Sự kiện này phải kích hoạt cập nhật **data inventory, data map, ma trận quyền, masking và retention**, không chỉ đổi nhãn trên database.

### 11.3. Khi ghép tập dữ liệu

Một bảng mã khách và một bảng lịch sử hoạt động có thể ít trực tiếp định danh nếu xét riêng. Khi ghép với bảng ánh xạ, tập mới có thể tiết lộ hành vi ở mức cá nhân.

Decision record nên ghi **liên kết nào tồn tại hoặc có thể thực hiện hợp lý**, bởi ai và trên hệ thống nào. Không giả định hash hoặc token luôn ngăn liên kết.

### 11.4. Khi đổi môi trường hoặc người nhận

Sao chép production sang test không tự giảm tác động. Thêm đối tác có quyền tải hàng loạt có thể làm thay đổi quy mô kịch bản lộ dữ liệu và độ tin cậy của ranh giới chia sẻ. Impact cần được đánh giá cho **bản sao và luồng cụ thể**, đồng thời các kiểm soát mới phải được thực thi.

### 11.5. Khi mục đích và retention thay đổi

Giữ lịch sử giao hàng nhiều năm có thể tạo tập hành vi phong phú hơn so với chỉ giữ dữ liệu một giao dịch. Vì thế, thay đổi thời hạn lưu hoặc tạo archive mới cần xem lại **quy mô tích lũy, khả năng kết hợp và các bản sao**.

Không suy ra “dữ liệu High luôn giữ ngắn” hoặc “dữ liệu Low được giữ mãi”. Retention phụ thuộc mục đích và nghĩa vụ, còn nhãn impact điều chỉnh mức bảo vệ trong thời gian cần giữ.

## 12. Ai ra quyết định và ai chịu trách nhiệm?

Một quyết định có thể xuất phát từ nhóm kỹ thuật nhưng không nên chỉ dựa vào quyền quản trị hệ thống. Các vai trò thường gồm:

| Vai trò | Trách nhiệm đối với impact level decision |
|---|---|
| **Data owner** | Xác định mục đích, hậu quả nghiệp vụ, nhóm bị ảnh hưởng và quyết định/phê duyệt theo thẩm quyền |
| **Data steward** | Hoàn thiện metadata, định nghĩa trường, phạm vi tài sản, bằng chứng về lineage và catalog |
| **Data custodian** | Xác minh nơi dữ liệu tồn tại, quyền và điểm chia sẻ; triển khai kiểm soát theo quyết định |
| **Security** | Hướng dẫn rubric, tình huống bảo mật, kiểm soát và rà soát chéo tính nhất quán |
| **Privacy/Legal/Compliance** | Xác minh nghĩa vụ áp dụng, phạm vi người bị ảnh hưởng, yêu cầu về sử dụng và chia sẻ |
| **Owner dịch vụ phụ thuộc** | Mô tả hậu quả toàn vẹn và sẵn sàng đối với quy trình, thời gian phục hồi |
| **Bên nhận dữ liệu** | Cung cấp thông tin về nơi lưu, cách dùng, bản sao và các kiểm soát thuộc phạm vi trách nhiệm |

Trong các tổ chức khác nhau, người **Accountable** cho phê duyệt mức impact có thể là Data owner hoặc một hội đồng phân loại. Điều quan trọng là thẩm quyền rõ, thống nhất và được lưu trong decision record.

### 12.1. RACI minh họa

| Hoạt động | Owner | Steward | Custodian | Security | Privacy/Legal |
|---|---|---|---|---|---|
| Chọn đối tượng và mục đích | A/R | R hỗ trợ metadata | C | C | C |
| Thu thập bằng chứng nội dung và quy mô | A | R | R kỹ thuật | C | C |
| Mô tả hậu quả nghiệp vụ | A/R | C | C | C | C |
| Đối chiếu rubric C/I/A | A | C | C | R | C |
| Xem xét nghĩa vụ đặc thù | C | I | C | C | A/R theo thẩm quyền |
| Phê duyệt nhãn impact | A theo quy trình | I | C | C hoặc đồng phê duyệt | C |
| Triển khai quyền/masking/log/backup | I | C | A/R kỹ thuật | C | C |
| Kiểm chứng và rà soát lại | A | R catalog | R vận hành | R rà soát | C |

A là người chịu trách nhiệm cuối cùng, R là người thực hiện, C là bên tham vấn, I là bên nhận thông tin. Đây là **bảng ví dụ**, không phải quy định pháp lý hay sơ đồ bắt buộc. Nếu hai nhóm cùng chịu A cho cùng quyết định, cần phân chia nhỏ hoặc làm rõ đầu mối cuối cùng.

## 13. Khi bằng chứng chưa đủ hoặc có bất đồng

Một chủ đề khó là các bên có thể không đồng ý:

- Data owner xem một bảng là Low vì dữ liệu chỉ dùng nội bộ.
- Security cho rằng High vì bảng chứa khóa liên kết tới toàn bộ khách hàng.
- Custodian phát hiện có bản export tự động đến đối tác chưa được kiểm kê.
- Privacy/Legal xác định nghĩa vụ xử lý cần được rà soát.

Không nên “bỏ phiếu lấy trung bình”. Cần:

1. Ghi **kịch bản** và phạm vi mà từng bên đang đánh giá.
2. Chỉ ra sự thật được xác minh và những giả định còn thiếu.
3. Đối chiếu định nghĩa của từng mức C/I/A trong rubric.
4. Áp biện pháp tạm bảo vệ tương xứng khi chưa xác minh đủ theo quy trình.
5. Chuyển quyết định lên người có thẩm quyền khi bất đồng ảnh hưởng chính sách.
6. Ghi kết luận, lý do, ngày hiệu lực và điều kiện phải rà soát lại.

### 13.1. Không dùng trạng thái “pending” để bỏ trống bảo vệ

Nếu chưa xác định được số lượng người bị ảnh hưởng, nhưng biết dữ liệu chứa định danh và địa chỉ, không nên tạm công bố hoặc bỏ kiểm soát. Có thể đặt nhãn tạm thận trọng, giới hạn export và thời gian rà soát trong khi bổ sung bằng chứng.

Tuy nhiên, nhãn tạm không được trình bày như quyết định cuối cùng. Record nên phân biệt **recommended, approved, provisional, superseded** hoặc trạng thái tương đương được tổ chức định nghĩa.

### 13.2. Ngoại lệ không phải hạ impact

Khi một hệ thống cũ chưa thể hỗ trợ yêu cầu bảo vệ mức High, cách giải quyết không phải sửa nhãn xuống Low để hệ thống “đạt tuân thủ”. Phải ghi **khoảng trống kiểm soát, rủi ro, biện pháp bù đắp, người phê duyệt ngoại lệ và thời hạn khắc phục** theo quy trình.

Impact phản ánh hậu quả; trạng thái triển khai kiểm soát là vấn đề khác.

## 14. Từ mức impact sang kiểm soát bảo vệ

Một quyết định có ích khi dẫn tới biện pháp đúng chỗ. **Control mapping** nên xét riêng C/I/A:

| Tình huống | Kiểm soát gợi ý | Bằng chứng kiểm tra |
|---|---|---|
| **C cao** | Least privilege, phân quyền theo trường/bản ghi, masking, giới hạn export, mã hóa phù hợp | IAM, test truy cập trái quyền, field allowlist, log export |
| **I cao** | Quyền sửa chặt, validate dữ liệu, đối soát, lưu nguồn tin cậy và phát hiện thay đổi sai | Test sửa trái quyền, lịch sử phiên bản, kết quả đối soát |
| **A cao** | Khả năng phục hồi, backup phù hợp, diễn tập và giám sát phụ thuộc | Kết quả restore test, lịch diễn tập, khả năng cung cấp dịch vụ |
| **Quy mô lớn** | Phân vùng, giới hạn truy vấn hàng loạt, phân tách tenant và giám sát bất thường | Test chống mass export, quota, audit |
| **Bản sao nhạy cảm** | Hạn chế quyền tải/restore, bảo vệ khóa, vòng đời bản sao | Cấu hình backup/storage, phép thử restore |
| **Dữ liệu dẫn xuất** | Giảm độ chi tiết, kiểm tra khả năng suy ngược, đánh giá lại nhãn | Tài liệu biến đổi và kết quả kiểm thử |
| **Nhiều bên nhận** | Scope riêng, kiểm tra mục đích, hợp đồng theo vai trò, xóa downstream | Data map, quyền client, xác nhận xử lý tại đích |

### 14.1. Không gắn mỗi mức với một danh sách cố định

Mặc dù tổ chức có thể đặt baseline cho Low/Moderate/High, cần kiểm soát theo **hậu quả cụ thể**. Một tài sản C thấp nhưng I cao cần đặc biệt bảo vệ quyền sửa; nếu áp policy tập trung chủ yếu vào bí mật có thể bỏ sót yêu cầu quan trọng.

Việc bảo vệ cũng phải xem **chi phí triển khai, rủi ro còn lại và nghĩa vụ bắt buộc**, nhưng không dùng những yếu tố đó để thay đổi hậu quả đã được đánh giá khi không có lý do thực chất.

### 14.2. Đặc biệt chú ý API và export

UI có thể masking số điện thoại nhưng API vẫn trả dữ liệu gốc. Nếu cần che giá trị cho một vai trò, nên áp control tại server/điểm chia sẻ phù hợp, không chỉ ở giao diện.

Ví dụ:

~~~text
Nguồn được bảo vệ:      phone=0901234567
Response hỗ trợ thường: phone=******4567
Response vai trò đặc biệt: chỉ khi có quyền, mục đích và audit hợp lệ
Log:                     order_ref=ORD-2048; action=verify_contact
~~~

Một mã tham chiếu vẫn có thể liên kết tới người. Vì vậy, log cũng phải có nhãn và retention theo nội dung, không tự động Public.

## 15. Từ impact đến minimization và retention

**Minimization** là giảm dữ liệu tại mỗi giai đoạn: không thu thập khi không cần; chỉ xử lý trường/bản ghi cần thiết; hạn chế chia sẻ; xóa hoặc giảm trường khi mục đích kết thúc.

**Retention** là quyết định giữ dữ liệu vì mục đích/nghĩa vụ cụ thể, từ trigger rõ ràng đến hạn xử lý được xác định. Impact giúp quyết định **mức bảo vệ trong khoảng thời gian đó**, không tự đặt số ngày.

### 15.1. Ví dụ hai mục đích trong một bản ghi

Một bản ghi đơn có:

- Địa chỉ giao hàng và ghi chú nhận.
- Mã đơn và số tiền.
- Thông tin phục vụ hỗ trợ.
- Chứng từ cần lưu theo nghĩa vụ được xác minh.

Nếu toàn bộ bản ghi được gắn C cao và giữ theo thời hạn dài nhất, có thể xảy ra **giữ dư dữ liệu giao hàng**. Thiết kế tốt hơn là chia phần dữ liệu theo mục đích, thu hồi quyền sử dụng khi mục đích kết thúc và chỉ giữ trường có căn cứ.

Điều này không có nghĩa những trường được giữ lâu phải hạ nhãn. Một chứng từ còn tồn tại vẫn cần bảo vệ tương xứng trong trạng thái archive.

### 15.2. Đổi retention cần xét lại impact

Nếu thời hạn lưu được kéo dài hoặc các kho được ghép, **quy mô lịch sử và khả năng liên kết** có thể tăng. Khi đó phải xem liệu hậu quả tiềm tàng thay đổi, đồng thời đánh giá căn cứ kéo dài thời hạn; không chỉ sửa TTL kỹ thuật.

### 15.3. Xóa không phải là masking

Masking trên giao diện không xóa giá trị gốc. Tokenization hoặc giả danh vẫn có thể giữ khả năng liên kết. Anonymization cần đánh giá khả năng tái nhận diện theo ngữ cảnh. Khi hết hạn giữ và không còn căn cứ, cần thực hiện xử lý phù hợp tới các bản sao nằm trong phạm vi quản lý.

## 16. Impact đối với log, telemetry, cache và dữ liệu test

### 16.1. Log và traces

Một lỗi phổ biến là log toàn bộ request body để debug. Nếu request chứa thông tin liên hệ, token hoặc dữ liệu regulated, log có thể trở thành **tài sản C cao** mà đội vận hành không dự tính.

Nguyên tắc:

- Lọc trường không cần thiết **trước khi ghi log**.
- Không ghi mật khẩu, token, khóa hay payload nhạy cảm không phục vụ điều tra.
- Phân loại log theo **nội dung thực**, không theo tên sản phẩm quan sát.
- Có quyền đọc, thời hạn lưu và bản sao log rõ ràng.
- Khi dữ liệu nhạy cảm bị ghi nhầm, xử lý kho log và các bản sao đã tạo.

Ví dụ:

~~~text
Không phù hợp:
ERROR user_profile_update payload={full_name, phone, address, access_token}

Phù hợp hơn:
ERROR user_profile_update request_ref=REQ-3172 error_code=VALIDATION_FAILED
~~~

**Request reference** vẫn có thể cho phép liên kết tới cá nhân trong hệ thống, nên cần cân nhắc quyền, quy mô và retention của log.

### 16.2. Cache và search index

Một API đã giới hạn trường nhưng search index vẫn chứa bản ghi đầy đủ có thể tạo đường truy cập khác. Custodian cần đánh giá nội dung index, quyền truy vấn, chế độ export, cache TTL và cơ chế invalidation khi dữ liệu bị thu hồi hoặc xóa.

### 16.3. Backup và snapshot

Một bản sao toàn bộ database có thể tích lũy dữ liệu ở quy mô lớn, nên impact có thể cao hơn một record. Mã hóa và lưu ở vùng khác là kiểm soát rủi ro nhưng không tự giảm mức hậu quả nếu có quyền giải mã trái phép.

Với A cao, backup và diễn tập phục hồi có thể cần được ưu tiên; với C cao, quyền tải, restore và truy cập khóa phải được hạn chế. **Sau khi restore**, cần đối chiếu trạng thái xóa để tránh làm sống lại dữ liệu đã hết hạn.

### 16.4. Dữ liệu test

Sao chép production vào test không làm dữ liệu ít nhạy cảm hơn. Ưu tiên synthetic data, dữ liệu tổng hợp hoặc dữ liệu được biến đổi phù hợp. Nếu phải dùng dữ liệu thật theo ngoại lệ được duyệt, áp classification tương xứng, có quyền, thời hạn, log, snapshot và quy trình xóa rõ ràng.

Một bản sao đã thay tên nhưng còn số điện thoại, địa chỉ hoặc bảng ánh xạ vẫn có thể cho phép nhận diện người thật.

## 17. Impact trong chia sẻ nội bộ và bên ngoài

Một điểm chia sẻ có thể thay đổi phạm vi hậu quả vì:

- Bên nhận có quyền tải nhiều bản ghi hơn.
- Bên nhận có bảng liên kết bổ sung, có thể nhận diện dữ liệu tưởng như vô danh.
- Bên nhận lưu lâu hơn hoặc truyền tới nhà thầu phụ.
- API có quyền ghi/sửa thay vì chỉ đọc.
- Dữ liệu đi sang môi trường hoặc vùng quản lý khác.

Vì vậy, trước khi phê duyệt chia sẻ, cần có **data map với điểm nguồn–đích, trường, bản ghi, mục đích, quyền, retention và cách xử lý bản sao**.

Một số câu hỏi kiểm tra:

1. Bên nhận cần dữ liệu ở mức từng record hay chỉ tổng hợp?
2. Có thể gửi mã tham chiếu thay giá trị gốc và cung cấp tra cứu theo quyền khi cần?
3. Có thể giới hạn chỉ đơn/khách/tenant mà bên nhận được phép xử lý?
4. Bên nhận được ghi dữ liệu tới log và backup thế nào?
5. Quy trình sửa dữ liệu, thu hồi quyền, xóa và xử lý sự cố là gì?
6. Các điểm chia sẻ mới có làm thay đổi impact của tập dữ liệu nguồn hoặc bản export không?

Nhà cung cấp cloud hoặc SaaS không mặc nhiên là Data owner. Vai trò thực tế theo nghiệp vụ và pháp luật phải được xác định; custodian nội bộ vẫn cần theo dõi việc thực thi của nhà cung cấp theo phạm vi trách nhiệm.

## 18. Mẫu decision record cho data catalog

Đoạn YAML sau là **mẫu minh họa để lưu quyết định impact**, không phải định dạng của file metadata bài học. Thang L1–L4, tên hệ thống và các mức là ví dụ, không phải yêu cầu bắt buộc.

~~~yaml
decision_id: IMP-DELIVERY-CONTACT-2026-01
asset_id: orders.delivery_contact
decision_type: impact_level
scope:
  unit: production_dataset
  includes:
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_note
  excludes:
    - standalone_public_product_catalog
  approximate_record_count: large_dataset_requires_verification
context:
  business_purposes:
    - fulfill_delivery
    - handle_approved_delivery_support
  systems:
    - orders_database
    - delivery_search_index
    - approved_partner_api
  copies:
    - cache
    - service_logs_if_containing_data
    - backup
classification:
  scale: L1_to_L4_illustrative
  confidentiality:
    level: L3
    scenario: unauthorized_bulk_access_to_delivery_contacts
    rationale: many_identifiable_people_and_linkable_delivery_history
  integrity:
    level: L2
    scenario: unauthorized_modification_of_delivery_address
    rationale: wrong_delivery_and_operational_rework
  availability:
    level: L2
    scenario: data_unavailable_during_operating_hours
    rationale: delivery_delays_with_limited_fallback
  aggregate:
    rule: approved_max_of_C_I_A
    level: L3
decision:
  status: proposed_for_example_only
  proposed_by: data_steward
  accountable_role: order_data_owner
  review_roles:
    - security
    - privacy
    - delivery_operations
  approved_at: null
evidence:
  catalog_reference: controlled_inventory_record
  data_flow_reference: approved_data_map
  assumptions:
    - record_count_to_confirm
    - number_of_recipients_to_confirm
controls_to_validate:
  - least_privilege_by_role_and_record
  - outbound_field_allowlist
  - masking_for_support_view
  - no_sensitive_payload_in_logs
  - backup_access_and_restore_test
  - approved_retention_and_deletion
review_triggers:
  - new_personal_data_field
  - large_growth_in_record_count
  - new_data_recipient
  - export_scope_expansion
  - change_in_business_dependency
  - retention_or_location_change
~~~

Ở đây, **status: proposed_for_example_only** cố ý thể hiện bài tập chưa được phê duyệt. Trong hệ thống thật, không tự điền approved chỉ vì đã có file YAML. Hệ thống quản trị cần kiểm tra người có thẩm quyền, ngày duyệt, phiên bản rubric và các giả định trọng yếu đã được giải quyết.

### 18.1. Metadata cần có để so sánh quyết định

Một record quyết định nên có:

- ID và phiên bản của tài sản.
- Phạm vi cụ thể: trường, record, dataset hay service.
- Rubric và phiên bản dùng để đánh giá.
- Kịch bản, mức và lý do riêng cho C/I/A.
- Nhóm hậu quả, quy mô và giả định quan trọng.
- Người đề xuất, người tham vấn và người phê duyệt theo thẩm quyền.
- Liên kết tới inventory, data map, retention và controls.
- Ngày hiệu lực, ngày rà soát hoặc các sự kiện kích hoạt đánh giá lại.
- Trạng thái: tạm, được duyệt, đã thay thế hoặc cần đánh giá lại.

Không nên lưu trực tiếp dữ liệu cá nhân, token hoặc thông tin bí mật vào record chỉ để minh họa mức tác động.

## 19. Pseudocode hỗ trợ nhất quán quyết định

Một công cụ nội bộ có thể đề xuất mức dựa trên rubric, nhưng không nên thay quyền phê duyệt hoặc đánh giá ngữ cảnh của chuyên gia.

~~~text
function proposeImpactDecision(asset, context, rubric):
    assert asset.id is not empty
    assert context.scope is documented

    evidence = collectApprovedMetadata(asset, context)
    uncertainty = identifyUnknowns(evidence)

    scenarios = {
        C: describeUnauthorizedDisclosure(asset, context, evidence),
        I: describeUnauthorizedModification(asset, context, evidence),
        A: describeUnavailability(asset, context, evidence)
    }

    levels = {}
    rationales = {}

    for dimension in [C, I, A]:
        consequences = evaluateConsequences(scenarios[dimension], evidence)
        levels[dimension] = rubric.matchAnchoredLevel(consequences)
        rationales[dimension] = citeEvidenceAndAssumptions(consequences)

    aggregate = rubric.applyApprovedAggregation(levels)

    return {
        status: "proposed",
        levels: levels,
        aggregate: aggregate,
        reasons: rationales,
        unknowns: uncertainty,
        requiredReview: chooseReviewRoles(asset, context)
    }
~~~

Quy trình thực tế phải xử lý bất đồng, dữ liệu thiếu, thay đổi trong thời gian review, quyền đọc metadata, lưu bằng chứng, phân biệt nhãn tạm và nhãn chính thức. Nếu thiếu kịch bản quan trọng, hệ thống nên yêu cầu bổ sung thay vì tự gán mức Low.

### 19.1. Validation không phải chỉ kiểm tra định dạng

Một file YAML có đủ trường chưa chứng minh kết luận đúng. Cần kiểm tra:

- Rubric được dùng có đúng phiên bản đang hiệu lực không?
- Data asset/field scope có khớp với hệ thống thật không?
- Tập dữ liệu có bản sao nào chưa được kiểm kê không?
- Kịch bản C/I/A có phản ánh kết quả nghiệp vụ thật không?
- Lý do đề xuất L3 có so sánh với ngưỡng L2 và L4 không?
- Mức tổng hợp có đúng quy tắc chính thức không?
- Người phê duyệt có đúng thẩm quyền không?
- Policy kỹ thuật đã được triển khai và kiểm tra chưa?

## 20. Cách hiệu chỉnh giữa các đội

Một chương trình classification thất bại khi mỗi đội tự định nghĩa High theo cảm giác. Để ra quyết định nhất quán:

**Dùng rubric chung.** Các mô tả hậu quả phải được hiểu như nhau; nếu mỗi nhóm dùng quy mô khác, phải ghi phạm vi và cách hiệu chỉnh.

**Dùng ví dụ neo.** Lưu một số trường hợp đã được duyệt ở nhiều lĩnh vực: giao dịch, hồ sơ cá nhân, báo cáo công khai, token, backup và dữ liệu điều hành. Ghi tại sao chọn mức.

**Rà soát ngang.** Với quyết định tác động cao hoặc còn bất định, so sánh cùng nhóm bảo mật và nghiệp vụ. Phát hiện tình huống tương tự nhưng được đánh giá khác vì người thực hiện thay đổi.

**Đo sai lệch.** Khi có sự cố, thay đổi schema hoặc đánh giá lại, kiểm tra dự đoán impact trước đó có thiếu kịch bản hay không. Dùng bài học để cải thiện rubric, không sửa ngược lịch sử tùy tiện.

**Version hóa.** Khi rubric đổi, phải nêu quyết định cũ chịu phiên bản nào và có cần đánh giá lại danh sách tài sản nào.

### 20.1. Chỉ số quản trị

| Chỉ số | Mục đích |
|---|---|
| Tỷ lệ tài sản có C/I/A và rationale được duyệt | Phát hiện nhãn chung không giải thích được |
| Số decision record đang pending quá hạn | Phát hiện tài sản thiếu bằng chứng/phê duyệt |
| Tỷ lệ kịch bản có nguồn chứng cứ | Giảm quyết định cảm tính |
| Tỷ lệ thay đổi schema/dòng dữ liệu đã kích hoạt review | Giữ quyết định theo hiện trạng |
| Số ngoại lệ kiểm soát còn mở theo mức impact | Ưu tiên khắc phục theo hậu quả |
| Tỷ lệ API/backup/log/test đã áp handling policy | Xác minh chuyển từ quyết định sang vận hành |
| Mức chênh giữa các nhóm cho ví dụ tương tự | Hiệu chỉnh rubric và đào tạo |
| Số incident làm lộ khoảng trống đánh giá | Cập nhật kịch bản và tiêu chí |

Không lấy số lượng tài sản High càng ít càng tốt làm KPI; điều đó có thể khuyến khích **hạ mức để báo cáo đẹp**. Chất lượng là khả năng mô tả đúng hậu quả và thực thi kiểm soát theo quyết định.

## 21. Những anti-pattern cần tránh

| Anti-pattern | Tại sao sai | Cách cải thiện |
|---|---|---|
| Cứ có dữ liệu cá nhân thì mọi chiều C/I/A đều L4 | Không đánh giá hậu quả riêng từng thuộc tính | Xem nội dung, quy mô, mục đích và từng kịch bản |
| Có mã hóa nên giảm impact | Nhầm control với hậu quả khi control thất bại | Giữ impact theo nội dung/kịch bản, đánh giá rủi ro riêng |
| Chọn impact bằng khả năng bị tấn công | Nhầm impact với likelihood | Tách hai đánh giá, liên kết ở risk assessment |
| Lấy trung bình C/I/A | Có thể làm mất chiều hậu quả nghiêm trọng | Dùng quy tắc tổng hợp chính thức và giữ vector |
| Đánh giá một bản ghi rồi gán cho toàn bộ database | Bỏ qua quy mô tích lũy và khả năng liên kết | Xem phạm vi từng dataset/export/backup |
| Dữ liệu Public thì quyền sửa cũng Public | Bỏ qua integrity | Phân quyền đọc và sửa độc lập |
| Tự hạ nhãn sau hashing/masking | Có thể vẫn nhận diện hoặc còn dữ liệu gốc | Đánh giá khả năng liên kết và đầu ra thực tế |
| Nhãn cao thì luôn xóa sau 30 ngày | Nhầm impact với retention | Xây retention theo mục đích và nghĩa vụ |
| Nhãn thấp thì giữ vô thời hạn | Bỏ qua giới hạn mục đích và dọn dẹp | Có chính sách vòng đời cho mọi dữ liệu |
| Copy dữ liệu sang test rồi gắn Internal | Thay môi trường không làm giảm hậu quả | Ưu tiên synthetic data, giữ kiểm soát phù hợp |
| Chỉ bảo vệ DB chính | Bỏ sót log, file export, cache, backup | Kế thừa/đánh giá impact cho mọi bản sao |
| Một nhóm tự duyệt nhãn cho mọi lĩnh vực | Thiếu hiểu biết nghiệp vụ hoặc nghĩa vụ | RACI, rà soát chéo, escalation |
| Hạ nhãn vì không đủ khả năng triển khai | Đánh tráo khoảng trống kiểm soát | Ghi ngoại lệ, biện pháp bù đắp và kế hoạch khắc phục |
| Có nhãn trong catalog thì xem là hoàn tất | Không có bằng chứng IAM/API/retention vận hành | Kiểm thử và đối chiếu cấu hình thực tế |

## 22. Bài tập tình huống

### Bài tập 1 — Bảng giá công khai

Một nền tảng đăng công khai bảng giá sản phẩm. Nếu người ngoài tải bảng giá, không phát sinh thông tin mới. Nếu họ sửa giá, các đơn hàng có thể bị tính sai.

**Yêu cầu:** Đánh giá tương đối C/I/A và hai loại quyền quan trọng nhất.

**Gợi ý:** C có thể thấp vì dữ liệu đã công khai, I có thể cao do ảnh hưởng quyết định đặt hàng; A phụ thuộc việc khách hàng và hệ thống cần truy cập dữ liệu theo thời điểm nào. Bảo vệ quyền sửa, kiểm soát phiên bản, đối soát và xác thực xuất bản; không suy từ Public ra quyền sửa rộng.

### Bài tập 2 — Một số điện thoại và cả kho lịch sử

Đội hỗ trợ đánh giá số điện thoại đơn lẻ có mức C trung bình. Nhóm phân tích dùng kết luận đó cho kho chứa nhiều triệu hồ sơ, địa chỉ và lịch sử mua hàng.

**Yêu cầu:** Chỉ ra lỗi và thông tin cần bổ sung.

**Gợi ý:** Sai phạm vi đánh giá; phải xét số lượng người, kết hợp trường, lịch sử, khả năng export và bảng ánh xạ. Tạo decision record riêng cho dataset tích lũy, không dùng mức của một trường đơn lẻ để bao quát cả kho.

### Bài tập 3 — Token đã mã hóa

Một token tích hợp có quyền sửa toàn bộ vận đơn. Đội kỹ thuật đánh giá C thấp vì token lưu trong secret manager và đường truyền dùng TLS.

**Yêu cầu:** Kết luận có hợp lý không?

**Gợi ý:** Chưa. Secret manager/TLS là biện pháp giảm rủi ro, không làm hậu quả khi token lộ trở thành nhỏ. Đánh giá scope, khả năng thao tác, số dữ liệu bị ảnh hưởng, hạn và khả năng thu hồi; đưa vào C/I và handling phù hợp.

### Bài tập 4 — Báo cáo nhóm nhỏ

Một dashboard tổng hợp số người mắc một tình trạng sức khỏe theo địa điểm; một số nhóm chỉ có một người.

**Yêu cầu:** Có thể tự hạ C về L1 vì không ghi tên không?

**Gợi ý:** Không. Cần kiểm tra khả năng suy ngược, kết hợp dữ liệu phụ, bên nhận và độ chi tiết nhóm. Cân nhắc gộp ô, che ô nhỏ hoặc đổi phương án công bố; đánh giá lại kết quả đã biến đổi.

### Bài tập 5 — Backup production trong test

Một nhóm sao chép toàn bộ database vào môi trường test và gắn nhãn Internal vì “không phải production”.

**Yêu cầu:** Cách làm sai ở đâu?

**Gợi ý:** Nội dung không mất độ nhạy cảm khi chuyển môi trường. Cần đánh giá backup/test theo dữ liệu thực, kiểm kê bản sao, hạn chế truy cập và thời hạn; ưu tiên dữ liệu giả lập nếu đủ mục đích kiểm thử.

### Bài tập 6 — Retention xung đột với impact

Một hồ sơ đối soát chứa dữ liệu cá nhân có C cao; đội ứng dụng muốn xóa toàn bộ ngay vì nhãn High, nhưng một nhóm chứng từ có nghĩa vụ giữ được xác minh.

**Yêu cầu:** Thiết kế vòng đời phù hợp.

**Gợi ý:** Tách nhóm trường theo mục đích, xóa sớm dữ liệu không còn cần, chỉ giữ chứng từ cần thiết trong archive hạn chế và bảo vệ theo impact. Không dùng nhãn High làm số ngày retention.

### Bài tập 7 — Bất đồng giữa Security và owner

Data owner đề xuất Low vì ít người truy cập. Security đề xuất High do cùng tài sản được export hàng tuần sang đối tác và có thể kết hợp với thông tin cá nhân.

**Yêu cầu:** Quy trình ra quyết định nên làm gì?

**Gợi ý:** Xác định phạm vi và kịch bản thực, kiểm tra đường export, bên nhận, khả năng liên kết và quy mô. Ghi bằng chứng/giả định, áp bảo vệ tạm phù hợp và escalation theo thẩm quyền; không lấy trung bình hai đề xuất.

### Bài tập 8 — Hệ thống cần hoạt động trong thời gian ngắn

Dữ liệu lịch phân phối có thể được tái tạo, nhưng một ứng dụng cần truy cập liên tục trong giai đoạn giao hàng. Một nhóm cho rằng A luôn Low vì đã có backup.

**Yêu cầu:** Cần kiểm tra gì?

**Gợi ý:** Backup có giúp khôi phục kịp thời không, thời gian gián đoạn có chấp nhận được không, hệ thống phụ thuộc có phương án thay thế không? Đánh giá A theo hậu quả khi không sẵn sàng, không chỉ theo việc tồn tại backup.

## 23. Checklist ra quyết định impact level

Trước khi phê duyệt mức tác động, hãy xác nhận:

- [ ] Đã định danh tài sản, phiên bản, môi trường và phạm vi chính xác.
- [ ] Có Data owner, steward, custodian và bên tham vấn phù hợp.
- [ ] Có mô tả nội dung dữ liệu và khả năng liên kết, không đưa giá trị nhạy cảm thật vào phiếu.
- [ ] Đã ghi mục đích và hoạt động sử dụng dữ liệu.
- [ ] Đã xét quy mô, lịch sử, người bị ảnh hưởng và nơi lưu/bản sao.
- [ ] Có kịch bản mất C, I và A **riêng biệt**.
- [ ] Có mô tả hậu quả với người, nghiệp vụ, nghĩa vụ, tài chính, uy tín và an toàn khi liên quan.
- [ ] Đã đối chiếu rubric với lý do chọn mức cho từng chiều.
- [ ] Có ghi bằng chứng, giả định và những điểm chưa chắc chắn.
- [ ] Nhãn tổng hợp tuân thủ quy tắc được tổ chức phê duyệt.
- [ ] Đã xét tác động của tập tích lũy, export, dữ liệu dẫn xuất, log và backup.
- [ ] Đã xem phạm vi quyền đọc/ghi, chia sẻ và bên nhận.
- [ ] Không dùng mã hóa, masking hoặc control đã có để tự hạ hậu quả.
- [ ] Không dùng mức impact để tự suy ra thời hạn retention hoặc nghĩa vụ pháp lý.
- [ ] Có phê duyệt đúng thẩm quyền, quy trình bất đồng và trạng thái rõ ràng.
- [ ] Đã ánh xạ quyết định sang IAM, API, masking, minimization, retention, xóa và kiểm tra kỹ thuật.
- [ ] Có lịch rà soát và trigger khi thêm trường, ghép dữ liệu, đổi quy mô, hệ thống hay người nhận.
- [ ] Có bằng chứng triển khai thay vì chỉ nhãn trong catalog.

---

**Điểm cần ghi nhớ:** **Impact level decision** là một **quyết định có căn cứ về hậu quả tiềm tàng khi mất C, I hoặc A** đối với một tài sản và bối cảnh được xác định. Cần đánh giá từng chiều, mô tả hậu quả, so sánh với rubric, ghi giả định, phê duyệt theo thẩm quyền và duy trì vector C/I/A. Kết quả chỉ có giá trị quản trị khi được chuyển thành cách kiểm soát thu thập, chia sẻ, masking, retention, xóa và bảo vệ bản sao/log/test, rồi được rà soát khi dữ liệu hoặc mục đích thay đổi.
