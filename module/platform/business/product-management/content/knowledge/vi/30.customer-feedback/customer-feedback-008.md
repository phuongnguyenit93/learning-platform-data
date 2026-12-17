# Xây dựng kho insight có thể tra cứu và liên kết với cơ hội sản phẩm

> **Trọng tâm bài học:** Thiết kế kho insight để người khác tìm lại được bằng chứng, kiểm tra giới hạn của nhận định và lần theo liên kết tới cơ hội sản phẩm. **Nguyên tắc cốt lõi:** Tách lời nói hoặc hành vi gốc khỏi diễn giải và giải pháp; mọi nhận định dùng cho quyết định phải truy nguyên được, thấy cả ngoại lệ và tuân theo quyền truy cập nguồn.

## Mục tiêu học tập

- Phân biệt nguồn, bằng chứng, insight, cơ hội, giải pháp giả định và quyết định trong một chuỗi phản hồi.
- Thiết kế bản ghi có mã ổn định, liên kết nhiều–nhiều, phạm vi áp dụng và người chịu trách nhiệm.
- Phân loại bản ghi trùng, sự việc lặp lại và nguồn độc lập để báo cáo số lượng đúng đơn vị.
- Xây dựng truy vấn kết hợp từ khóa, bộ lọc và liên kết để tìm cả bằng chứng hỗ trợ lẫn trái chiều.
- Viết quyết định khám phá có điều kiện xem lại mà không biến một yêu cầu tính năng thành cam kết lộ trình.
- Kiểm tra khả năng tra cứu, tính cập nhật và quyền xem hoặc xóa dữ liệu dẫn xuất trong kho.

Một nhóm sản phẩm có thể nhận hàng trăm phản hồi nhưng vẫn tranh luận bằng trí nhớ: người bán hàng nhớ một khách hàng lớn, đội hỗ trợ nhớ sự cố mới nhất, còn người nghiên cứu nhớ một buổi phỏng vấn đặc biệt. Vấn đề không chỉ là thiếu chỗ lưu. Nhóm thiếu một cách đi từ bằng chứng rời rạc đến nhận định có thể kiểm tra, rồi từ nhận định đến quyết định sản phẩm.

**Kho insight** là hệ thống lưu trữ có cấu trúc giúp nhóm tìm lại bằng chứng, hiểu nhận định được hình thành như thế nào và biết nhận định đó liên quan đến cơ hội sản phẩm nào. Kho này có thể bắt đầu bằng bảng tính và thư mục tài liệu; giá trị nằm ở mô hình thông tin và cách vận hành, không nằm ở việc mua một công cụ chuyên dụng.

Trong bài này, “insight” được hiểu là **nhận định có căn cứ về nhu cầu, động cơ, trở ngại hoặc hành vi của một nhóm người dùng trong một bối cảnh cụ thể**. Insight không nhất thiết phải gây bất ngờ, nhưng phải giúp nhóm hiểu vấn đề tốt hơn một nhãn như “khách hàng muốn thông báo”.

Sau bài học, bạn có thể thiết kế cấu trúc kho, đưa một phản hồi vào đúng tầng thông tin, tìm lại cả bằng chứng thuận và nghịch, đồng thời nối insight với cơ hội sản phẩm mà không biến mọi yêu cầu thành tính năng phải làm.

## 1. Tách các tầng thông tin trước khi chọn công cụ

### 1.1. Không lưu mọi thứ dưới cùng một nhãn “insight”

| Tầng thông tin | Câu hỏi mà tầng này trả lời | Ví dụ trong sản phẩm lập và duyệt báo giá |
|---|---|---|
| Nguồn gốc | Chúng ta lấy thông tin ở đâu, khi nào, theo cách nào? | Buổi phỏng vấn một trưởng nhóm dịch vụ, có ghi chú và liên kết tới đoạn ghi âm được phép lưu |
| Bằng chứng | Người dùng nói hoặc làm điều gì cụ thể? | Người tham gia mở lại chuỗi thư để kiểm tra người quản lý đã duyệt báo giá chưa |
| Quan sát | Điều gì đáng chú ý trong bằng chứng đó? | Người dùng phải rời sản phẩm để xác minh trạng thái duyệt |
| Insight | Trở ngại hoặc nhu cầu nào giải thích các quan sát trong phạm vi đã biết? | Khi gấp gửi báo giá, nhân viên không đủ tin cậy vào trạng thái trong sản phẩm để biết bước tiếp theo thuộc về ai |
| Cơ hội sản phẩm | Có kết quả nào của người dùng đáng được cải thiện? | Giúp người chuẩn bị báo giá xác định bước tiếp theo và người chịu trách nhiệm mà không phải hỏi lại |
| Giải pháp giả định | Chúng ta có thể can thiệp bằng cách nào? | Lịch sử thay đổi trạng thái, nhắc việc, hoặc thiết kế lại luồng phân công |
| Quyết định | Nhóm chọn làm, chưa làm hay kiểm chứng điều gì, vì sao? | Kiểm chứng khả năng hiểu trạng thái trước khi cân nhắc xây hệ thống nhắc việc |

**Bằng chứng không tự chứng minh một cách giải thích duy nhất.** Việc người dùng gửi tin nhắn hỏi lại có thể do giao diện khó hiểu, trạng thái cập nhật chậm, trách nhiệm trong tổ chức không rõ hoặc thói quen làm việc. Kho tốt cho phép giữ nhiều cách giải thích cạnh nhau cho đến khi có đủ cơ sở phân biệt.

Một phản hồi như “hãy thêm nút nhắc duyệt” nên được lưu nguyên ý ở tầng bằng chứng hoặc yêu cầu tính năng. Nhóm có thể liên kết nó với insight về thiếu rõ ràng trong phối hợp, nhưng không được sửa lời người dùng thành “tôi cần thiết kế lại quy trình”. Đó là diễn giải của nhóm, không phải phát biểu gốc.

### 1.2. Thiết kế theo câu hỏi ra quyết định

Trước khi chọn trường dữ liệu, hãy viết những câu hỏi mà nhóm cần trả lời thường xuyên:

- Những trở ngại nào đang được ghi nhận ở bước gửi báo giá của nhóm dịch vụ nhỏ?
- Nhận định này dựa vào hành vi quan sát được hay chỉ là ý kiến được thuật lại?
- Có bao nhiêu người hoặc tổ chức độc lập xuất hiện trong tập bằng chứng đã thu thập?
- Có trường hợp nào không gặp vấn đề hoặc giải quyết được bằng quy trình khác?
- Insight nào đang hỗ trợ cơ hội được đưa vào khám phá? Cơ hội nào chưa có bằng chứng?
- Khi nhóm từ chối một đề xuất, cơ sở của quyết định đó nằm ở đâu?

Nếu cấu trúc kho không trả lời được những câu hỏi này, việc có hàng nghìn bản ghi chưa tạo ra giá trị sử dụng.

## 2. Mô hình dữ liệu tối thiểu: ít loại bản ghi, liên kết rõ ràng

Một cấu trúc thực dụng gồm năm loại bản ghi: **nguồn, bằng chứng, insight, cơ hội và quyết định**. Mỗi loại có mã định danh ổn định, chẳng hạn `SRC-041`, `EV-041-02`, `INS-012`, `OPP-006`, `DEC-009`. Đây là ví dụ quy ước nội bộ, không phải tiêu chuẩn bắt buộc.

```mermaid
flowchart LR
    S1["Nguồn SRC-041"] --> E1["Bằng chứng EV-041-01"]
    S1 --> E2["Bằng chứng EV-041-02"]
    S2["Nguồn SRC-042"] --> E3["Bằng chứng EV-042-01"]
    E1 --> I["Insight INS-012"]
    E3 --> I
    E2 --> J["Insight liên quan"]
    I <--> O["Cơ hội OPP-006"]
    J --> O
    I --> D["Quyết định DEC-009 và phép kiểm chứng"]
    O --> D
```

Một insight có thể dựa trên nhiều bằng chứng; một bằng chứng có thể liên quan đến nhiều insight. Một cơ hội có thể được hỗ trợ bởi nhiều insight; một insight cũng có thể liên quan đến nhiều cơ hội. Vì vậy, nên dùng liên kết thay vì sao chép nguyên văn một bản ghi sang nhiều nơi.

### 2.1. Bản ghi nguồn và bằng chứng

| Trường | Nội dung cần lưu | Lý do cần có |
|---|---|---|
| Mã nguồn, mã bằng chứng | Mã không đổi khi đổi tên tài liệu | Giữ liên kết bền vững |
| Loại nguồn | Phỏng vấn, quan sát sử dụng, phiếu hỗ trợ, khảo sát, dữ liệu hành vi… | Hiểu khả năng và giới hạn của nguồn |
| Ngày thu thập, thời điểm sự việc | Phân biệt lúc ghi nhận với lúc trải nghiệm diễn ra | Tránh coi phản hồi cũ được nhập hôm nay là vấn đề mới |
| Bối cảnh sản phẩm | Luồng tác vụ, phiên bản nếu biết, thiết bị hoặc môi trường có liên quan | Xác định phản hồi còn áp dụng hay không |
| Người hoặc tổ chức đã khử định danh | Mã người tham gia và mã tổ chức, chỉ trong phạm vi được phép liên kết | Phân biệt nhiều lượt liên hệ với nhiều khách hàng độc lập |
| Phân khúc và vai trò | Người lập báo giá, người duyệt; quy mô nhóm nếu cần | Không gộp những người có công việc khác nhau |
| Nội dung gốc hoặc đoạn trích | Giữ đúng lời nói; ghi rõ nếu chỉ là tóm tắt | Cho người đọc phân biệt sự kiện với diễn giải |
| Vị trí nguồn | Liên kết, mốc thời gian hoặc số đoạn | Tìm lại ngữ cảnh mà không đọc toàn bộ tài liệu |
| Ghi chú phương pháp | Câu hỏi có dẫn dắt không, thông tin trực tiếp hay thuật lại? | Đánh giá mức độ chắc chắn |
| Quyền truy cập và điều kiện lưu | Ai được xem; nội dung nào phải che; mốc rà soát lưu giữ | Tránh đưa dữ liệu nhạy cảm ra ngoài phạm vi cần thiết |

Không phải phản hồi nào cũng có đầy đủ các trường. Cho phép giá trị “chưa biết”, nhưng không điền phỏng đoán cho đủ bảng. Chẳng hạn, không thể suy ra “doanh nghiệp nhỏ” chỉ từ địa chỉ email cá nhân.

### 2.2. Bản ghi insight

Một insight tối thiểu cần có:

- **Tiêu đề mô tả nhu cầu hoặc trở ngại**, không phải tên tính năng.
- **Nhận định đầy đủ** gồm nhóm người dùng, hoàn cảnh, khó khăn và hệ quả.
- **Phạm vi áp dụng** và những điều chưa thể khái quát.
- **Liên kết tới bằng chứng hỗ trợ**, cùng quan sát hoặc cách phân tích tạo ra nhận định.
- **Bằng chứng trái chiều, ngoại lệ và cách giải thích thay thế** nếu có.
- **Đánh giá độ chắc chắn kèm lý do**, không chỉ một nhãn màu.
- **Chủ sở hữu, trạng thái, ngày cập nhật và ngày cần xem lại**.
- **Liên kết tới cơ hội, câu hỏi nghiên cứu và quyết định liên quan**.

Cấu trúc câu hỗ trợ việc viết:

> Khi [bối cảnh], [nhóm người dùng] gặp [trở ngại hoặc nhu cầu] vì [cách giải thích đang được hỗ trợ], dẫn đến [hệ quả quan sát được]. Phạm vi bằng chứng hiện tại là [giới hạn].

Không bắt buộc điền phần “vì” nếu chưa có căn cứ. Viết “chưa rõ nguyên nhân” chính xác hơn một câu chuyện nghe hợp lý nhưng chưa được kiểm tra.

### 2.3. Bản ghi cơ hội và quyết định

**Cơ hội** cần thể hiện người dùng nào, kết quả mong muốn nào và trở ngại nào đáng khám phá. Có thể bổ sung tín hiệu quy mô, mức độ nghiêm trọng, mục tiêu sản phẩm liên quan, điều còn chưa biết và cách đo tiến triển. Cơ hội không phải cam kết trong lộ trình.

**Quyết định** ghi ngày, người chịu trách nhiệm, lựa chọn, bằng chứng được sử dụng, giả định còn tồn tại và điều kiện mở lại. Một câu như “không ưu tiên vì mẫu hiện chỉ tập trung ở nhóm có quy trình duyệt đặc biệt; xem lại khi khảo sát thêm các nhóm khác” hữu ích hơn trạng thái “rejected” không có giải thích.

## 3. Từ phản hồi mới đến insight có thể dùng

### Bước 1: Tiếp nhận nhưng giữ dấu vết nguồn

Tạo điểm tiếp nhận chung cho các kênh đã được nhóm cho phép sử dụng. Người gửi chỉ cần cung cấp liên kết nguồn, tóm tắt, bối cảnh và thời điểm. Những trường phân tích sâu hơn có thể hoàn thiện khi phân loại, tránh biến việc đóng góp phản hồi thành công việc hành chính nặng nề.

Lưu riêng hai thời điểm: phản hồi được ghi nhận khi nào và được nhập kho khi nào. Nếu đội bán hàng thuật lại lời khách hàng, gắn nhãn “thuật lại”, không trình bày như bản ghi phỏng vấn trực tiếp.

### Bước 2: Chia bằng chứng thành đơn vị đủ nhỏ

Một buổi phỏng vấn có thể nói về tạo báo giá, xin duyệt và xuất hóa đơn. Không dùng cả buổi phỏng vấn như một khối bằng chứng duy nhất cho mọi insight. Tách các đoạn có ý nghĩa độc lập, nhưng giữ đủ ngữ cảnh để tránh hiểu sai.

Ví dụ, câu “không cần nhắc nữa” có thể mang nghĩa người dùng không cần tính năng nhắc việc, hoặc họ đã nhận quá nhiều thông báo. Phải đọc câu trước, câu sau và hoàn cảnh trước khi gắn nhãn.

### Bước 3: Phân biệt bản ghi trùng và sự lặp lại có ý nghĩa

- Cùng một phiếu hỗ trợ được đồng bộ hai lần là **trùng bản ghi**: giữ một bản chính và tham chiếu bản còn lại nếu cần.
- Cùng một khách hàng phản ánh ba lần về ba sự việc khác nhau là **lặp lại trải nghiệm**: giữ các sự việc, nhưng không đếm thành ba khách hàng.
- Một trưởng nhóm kể thay cả nhóm là **một nguồn thuật lại**, không mặc nhiên là bằng chứng trực tiếp từ từng thành viên.
- Nhiều người trong cùng tổ chức có thể cho thấy vấn đề phối hợp nội bộ, nhưng không tương đương nhiều tổ chức độc lập.

Khi trình bày số lượng, ghi rõ đơn vị: số trích đoạn, số sự việc, số người, số tổ chức hay số tài khoản. Không gọi chung là “lượt khách hàng”.

### Bước 4: Gom nhóm theo vấn đề, không chỉ theo từ khóa

Hai phát biểu “không biết ai đang giữ báo giá” và “phải hỏi trong nhóm chat xem đến lượt ai” có thể liên quan cùng một trở ngại phối hợp dù không dùng cùng từ. Ngược lại, hai phản hồi chứa từ “chậm” có thể nói về hiệu năng ứng dụng và thời gian chờ người duyệt, là hai vấn đề khác nhau.

Khi gom nhóm, kiểm tra ít nhất ba yếu tố:

1. Người dùng đang cố hoàn thành công việc gì?
2. Trở ngại xảy ra ở bước nào, trong hoàn cảnh nào?
3. Hệ quả thực tế là gì?

Giữ các nhóm tạm thời nếu chưa chắc chúng thuộc cùng một vấn đề. Đừng hợp nhất chỉ để làm bảng gọn hơn.

### Bước 5: Viết nhận định và kiểm tra giới hạn

Với mỗi nhóm bằng chứng, viết một nhận định tạm thời. Sau đó chủ động tìm trường hợp không phù hợp: ai không gặp khó khăn, khi nào khó khăn không xảy ra, có thay đổi sản phẩm nào giải thích sự khác biệt không?

Các câu hỏi này giúp tránh việc chỉ thu thập thêm những trích đoạn củng cố điều nhóm đã tin. Nếu dữ liệu chưa phân biệt được hai nguyên nhân, lưu cả hai giả thuyết và xác định phép kiểm chứng tiếp theo.

### Bước 6: Liên kết với cơ hội hoặc giữ trong danh sách cần khám phá

Không phải insight nào cũng cần lập tức tạo cơ hội mới. Có thể:

- Nối với cơ hội hiện có nếu cùng nhóm người dùng, kết quả và trở ngại.
- Tạo cơ hội mới khi có một kết quả khác biệt đáng khám phá.
- Giữ ở trạng thái cần bổ sung bằng chứng nếu nhận định còn quá rộng hoặc chưa rõ hệ quả.
- Lưu như hiểu biết bối cảnh nếu chưa liên quan mục tiêu sản phẩm hiện tại.

Không xóa insight chỉ vì nhóm chưa định làm gì với nó. Giá trị của kho còn nằm ở việc tránh nghiên cứu lại câu hỏi đã có cơ sở trả lời.

## 4. Làm cho kho thực sự tra cứu được

### 4.1. Dùng hệ phân loại gọn và có định nghĩa

Có thể bắt đầu bằng các nhóm thuộc tính sau:

| Nhóm thuộc tính | Ví dụ giá trị | Quy tắc sử dụng |
|---|---|---|
| Công việc hoặc hành trình | Tạo báo giá, xin duyệt, gửi khách, chuyển hóa đơn | Chọn bước xảy ra vấn đề, không chỉ màn hình đang mở |
| Vai trò người dùng | Người lập, người duyệt, quản trị viên | Cho phép nhiều vai trò khi bằng chứng thực sự bao phủ |
| Loại nhu cầu hoặc trở ngại | Phối hợp, hiểu thông tin, tin cậy dữ liệu, thao tác lặp | Có định nghĩa và ví dụ phân biệt |
| Phân khúc | Nhóm có duyệt nhiều cấp, nhóm duyệt một cấp | Dựa trên dữ liệu đã biết, cho phép “chưa biết” |
| Loại bằng chứng | Lời kể trực tiếp, hành vi quan sát, thuật lại, dữ liệu hành vi | Không trộn phương pháp vào cùng một mức tin cậy |
| Trạng thái insight | Nháp, đang kiểm chứng, đủ cơ sở để dùng trong phạm vi nêu rõ, cần xem lại, lưu trữ | Trạng thái là tình trạng sử dụng, không phải chân lý vĩnh viễn |

Đừng tạo thẻ cho mọi danh từ xuất hiện. Nếu có cả `nhắc duyệt`, `reminder`, `nhắc phê duyệt` và `notification`, người tìm kiếm có thể bỏ sót dữ liệu. Chọn tên chuẩn, lưu các từ đồng nghĩa và mô tả trường hợp nào không được dùng thẻ đó.

Khi đổi một thẻ, cần có ánh xạ từ tên cũ sang tên mới. Mã bản ghi và liên kết không đổi chỉ vì hệ phân loại thay đổi. Một người phụ trách cấu trúc có thể duyệt việc thêm thẻ mới, nhưng không nên trở thành nút thắt cho mọi lần nhập phản hồi.

### 4.2. Kết hợp tìm toàn văn, bộ lọc và liên kết

Ba cách tìm này phục vụ các nhu cầu khác nhau:

- **Tìm toàn văn** hữu ích khi nhớ cụm từ người dùng đã nói hoặc tên tác vụ.
- **Bộ lọc có cấu trúc** hữu ích khi cần so sánh theo phân khúc, vai trò, thời điểm, phiên bản và phương pháp thu thập.
- **Duyệt theo liên kết** hữu ích khi bắt đầu từ một cơ hội rồi lần về insight, bằng chứng và nguồn gốc.

Ví dụ yêu cầu tìm kiếm nội bộ, không phải cú pháp bắt buộc của một công cụ:

```text
Câu hỏi: Người lập báo giá gặp trở ngại gì ở bước xin duyệt?

Bộ lọc:
- Hành trình = Xin duyệt
- Vai trò = Người lập
- Trạng thái insight ≠ Lưu trữ
- Khoảng thời gian phản hồi phù hợp với phiên bản đang đánh giá

Từ khóa mở rộng:
- ai duyệt / đến lượt ai / chờ duyệt / hỏi lại / trạng thái

Kiểm tra kết quả:
- Đọc insight cùng phạm vi áp dụng
- Mở bằng chứng hỗ trợ và ngoại lệ
- Kiểm tra có quyết định hoặc nghiên cứu mới hơn hay không
```

Kết quả tìm kiếm nên hiển thị tiêu đề, tóm tắt, phạm vi, thời điểm bằng chứng, trạng thái, chủ sở hữu và liên kết cơ hội. Nếu chỉ hiện tiêu đề, người đọc rất dễ dùng một nhận định đã cũ hoặc áp dụng sai phân khúc.

### 4.3. Tìm kiếm ngữ nghĩa và AI cần giữ khả năng truy nguyên

Tìm kiếm ngữ nghĩa có thể hỗ trợ tìm các cách diễn đạt gần nghĩa. AI cũng có thể gợi ý nhóm chủ đề hoặc bản tóm tắt. Tuy nhiên:

- Không xem bản tóm tắt tự động là bằng chứng gốc.
- Mỗi nhận định được đưa ra phải có liên kết tới những đoạn nguồn thực sự hỗ trợ nó.
- Người chịu trách nhiệm cần kiểm tra ngữ cảnh, ngoại lệ, bản dịch và khả năng ghép nhầm hai vấn đề.
- Không đưa dữ liệu cá nhân hoặc tài liệu hạn chế vào dịch vụ ngoài phạm vi được phép.
- Nếu hệ thống chưa có thông tin, câu trả lời đúng là “chưa tìm thấy bằng chứng trong phạm vi đã tra”, không phải tự hoàn thiện một câu chuyện.

Quyền tìm kiếm phải theo quyền xem dữ liệu. Không để tiêu đề kết quả, đoạn trích, bản tóm tắt hay đầu ra AI làm lộ nội dung mà người đọc không có quyền mở.

## 5. Sản phẩm mẫu: nối phản hồi về duyệt báo giá với cơ hội

Toàn bộ dữ liệu trong phần này là **tình huống giả định để học**, không phải kết quả nghiên cứu thực tế. Sản phẩm giúp các nhóm dịch vụ lập báo giá, xin duyệt nội bộ và gửi cho khách.

### 5.1. Tập bằng chứng ban đầu

| Mã | Nguồn và phạm vi | Nội dung được ghi nhận |
|---|---|---|
| EV-A | Phỏng vấn người lập báo giá U01, tổ chức O01 | U01 kể rằng thường phải hỏi trong nhóm chat xem báo giá đã đến lượt người duyệt nào |
| EV-B | Quan sát U01 trong cùng buổi | Khi xem một báo giá đang chờ, U01 mở chuỗi thư để kiểm tra ai cần xử lý tiếp |
| EV-C | Phỏng vấn người lập U02, tổ chức O02 | U02 kể đã hỏi lại người quản lý vì chỉ thấy nhãn “đang xử lý” |
| EV-D | Phiếu hỗ trợ từ U02, tổ chức O02 | U02 đề nghị có nút nhắc duyệt; chưa rõ phiếu này có mô tả một sự việc khác EV-C hay không |
| EV-E | Phỏng vấn người lập U03, tổ chức O03 | U03 không gặp khó khăn tương tự; nhóm chỉ có một người duyệt cố định |
| EV-F | Phỏng vấn người duyệt U04, tổ chức O01 | U04 cho biết nhóm đôi khi đổi người chịu trách nhiệm qua chat mà không cập nhật trong sản phẩm |

Tập này có **6 bản ghi bằng chứng, 4 người và 3 tổ chức**. Có lời kể về việc hỏi lại từ U01 và U02; chỉ có một lần quan sát trực tiếp hành vi liên quan, ở U01. EV-D không được tính là một khách hàng mới hoặc chắc chắn là một sự việc mới. EV-F là một góc nhìn khác trong O01, không phải tổ chức thứ tư.

Không thể kết luận “hai phần ba khách hàng gặp vấn đề”. Mẫu này nhỏ, không được mô tả là đại diện cho toàn bộ khách hàng và các nguồn cũng không đồng nhất về phương pháp. Có thể nói chính xác hơn: “Trong tập đang có, người lập ở O01 và O02 kể về việc hỏi lại; trường hợp O03 không gặp trở ngại tương tự”.

### 5.2. Bản ghi insight mẫu

```text
ID: INS-012
Tiêu đề: Người lập phải hỏi ngoài sản phẩm để xác định ai xử lý báo giá tiếp

Nhận định:
Trong các trường hợp ở O01 và O02, thông tin hiện có trong sản phẩm
chưa giúp người lập tự tin xác định người cần xử lý tiếp, nên họ hỏi lại
qua kênh khác. Ở O01 còn có việc đổi trách nhiệm ngoài sản phẩm.

Phạm vi:
Bằng chứng hiện tại giới hạn ở các người tham gia và bối cảnh nêu trên.
Chưa xác định mức phổ biến trong toàn bộ người dùng, mức thiệt hại
hoặc nguyên nhân chính là hiển thị trạng thái hay quy trình phân công.

Hỗ trợ: EV-A, EV-B, EV-C
Yêu cầu liên quan: EV-D
Ngoại lệ và cách giải thích khác: EV-E, EV-F

Độ chắc chắn:
Có cơ sở cho việc tồn tại trở ngại trong những trường hợp đã ghi nhận.
Chưa đủ cơ sở khái quát quy mô hoặc khẳng định chỉ sửa giao diện là đủ.

Trạng thái: Đang kiểm chứng
Chủ sở hữu: Người phụ trách khám phá luồng duyệt
Cơ hội liên quan: OPP-006
Câu hỏi tiếp theo:
- Khi nào người chịu trách nhiệm thay đổi?
- Trạng thái trong sản phẩm có phản ánh đúng trách nhiệm hiện tại không?
- Nhóm duyệt một cấp và nhiều cấp khác nhau ở điểm nào?
```

Lưu ý cách viết không biến suy đoán “thông báo quá ít” thành kết luận. Nút nhắc duyệt ở EV-D được giữ như yêu cầu giải pháp, không được coi là cách duy nhất giải quyết vấn đề.

### 5.3. Tạo cơ hội mà chưa khóa vào tính năng

**OPP-006: Giúp người lập báo giá biết ai cần xử lý tiếp để phối hợp duyệt mà không phải hỏi lại ngoài sản phẩm.**

Liên kết cơ hội với INS-012 và mục tiêu sản phẩm phù hợp, chẳng hạn giảm trở ngại trong quy trình hoàn tất báo giá. Sau đó ghi các điều cần kiểm chứng:

- Vấn đề có đủ thường xuyên và nghiêm trọng ở phân khúc mục tiêu không?
- Trở ngại nằm ở thông tin khó hiểu, dữ liệu không cập nhật hay quy trình trách nhiệm không rõ?
- Người lập cần biết điều gì để chọn hành động tiếp theo?
- Có thể quan sát kết quả cải thiện bằng cách nào mà không thu thập thừa dữ liệu riêng tư?

Các hướng giải pháp có thể gồm làm rõ nhãn trạng thái, thể hiện người đang phụ trách hoặc thay đổi cách cập nhật phân công. Nhắc việc là một ứng viên khác. Kho cần giữ chúng dưới cơ hội, không thay thế tên cơ hội bằng “xây nút nhắc”.

Một quyết định khám phá hợp lý là kiểm tra cách hiểu trạng thái và cách đổi người phụ trách trên các trường hợp bổ sung, đồng thời xem dữ liệu hành vi phù hợp nếu đã có quyền sử dụng. Không cần đưa OPP-006 vào lộ trình chỉ vì đã có một insight liên quan.

### 5.4. Định nghĩa kết quả và giới hạn đo lường

Một tín hiệu có thể kiểm tra trong phiên nghiên cứu là: người tham gia xác định đúng người cần xử lý tiếp và hành động phù hợp mà không phải hỏi người điều phối. Cần ghi rõ tiêu chí “đúng”, tác vụ, điều kiện hỗ trợ và phiên bản được kiểm tra.

Nếu đo trong sản phẩm, có thể quan tâm thời gian hoàn tất bước duyệt hoặc số lần mở thông tin trạng thái. Nhưng những chỉ số này không trực tiếp đo việc hỏi ngoài sản phẩm. Không được suy diễn “mở màn hình ít hơn” chắc chắn nghĩa là hiểu rõ hơn. Kết hợp với phản hồi hoặc quan sát phù hợp và kiểm tra các hệ quả không mong muốn như bỏ sót bước duyệt.

### 5.5. Hoàn tất chuỗi liên kết và nghiệm thu khả năng tra cứu

Trong bài mẫu, mỗi EV có trường vị trí nguồn riêng: mã ghi chú hoặc phiếu hỗ trợ và số đoạn liên quan; nguồn gốc được giữ trong vùng nghiên cứu hạn chế. Người phụ trách chỉ chuyển đoạn trích đã được phép chia sẻ sang kho dùng chung. Bảng sau là **bản ghi quyết định đầu ra hoàn chỉnh**, nối tập bằng chứng qua INS-012 và OPP-006 đến hành động khám phá, chưa phải quyết định xây dựng tính năng.

| Trường của DEC-009 | Giá trị trong tình huống giả định |
|---|---|
| Quyết định và trạng thái | Tiếp tục khám phá sự rõ ràng của người xử lý tiếp ở bước duyệt; chưa cam kết nút nhắc duyệt |
| Chủ sở hữu và thời điểm ghi | Người phụ trách khám phá luồng duyệt; ngày 15/06/2026 của tình huống học tập |
| Chuỗi truy nguyên | DEC-009 → OPP-006 → INS-012 → EV-A, EV-B, EV-C; EV-D là yêu cầu giải pháp liên quan; EV-E, EV-F là ngoại lệ và giải thích thay thế |
| Cơ sở sử dụng | Người lập ở O01 và O02 đã kể việc hỏi lại; EV-B là quan sát trực tiếp ở U01; chưa suy rộng ra toàn bộ khách hàng |
| Điều chưa biết | Trách nhiệm cập nhật có sai lệch hay không; nhãn có khó hiểu hay không; quy mô và mức hệ quả của từng nguyên nhân |
| Hành động tiếp theo | Quan sát tác vụ xác định người xử lý tiếp ở các trường hợp có và không đổi người duyệt; ghi rõ nhãn trạng thái, người được phân công và việc phải hỏi ngoài sản phẩm |
| Tiêu chí ghi nhận kết quả | Người tham gia nêu đúng người cần xử lý và hành động tiếp theo theo tình trạng báo giá đã chuẩn bị, không được người điều phối gợi ý; ghi riêng từng trường hợp, chưa suy ra tỷ lệ đại diện |
| Điều kiện xem lại | Có bằng chứng mới giúp phân biệt nhãn khó hiểu với trách nhiệm không cập nhật, hoặc có thay đổi phiên bản làm bằng chứng cũ không còn phù hợp; chủ sở hữu cập nhật quyết định trước lần ưu tiên tiếp theo |
| Rào chắn | Không bỏ qua bước duyệt; không tự gán nhãn “đã xác thực”; không chia sẻ nội dung nguồn vượt quyền đã có |

Ba lựa chọn thiết kế cần giữ khi triển khai kho:

1. **Liên kết thay vì sao chép:** một EV có thể hỗ trợ nhiều insight mà chỉ cần sửa vị trí nguồn một lần. Khi sửa nội dung bằng chứng, lưu lịch sử và rà lại các nhận định liên quan để tránh quyết định còn dùng diễn giải cũ.
2. **Tách hỗ trợ, yêu cầu giải pháp và ngoại lệ:** EV-D không làm tăng số người độc lập, còn EV-E và EV-F vẫn xuất hiện cạnh nhận định. Người đọc không bị dẫn đến kết luận một chiều rằng thêm thông báo đã là phương án đúng.
3. **Giữ cơ hội theo kết quả, quyết định theo phép học tiếp:** OPP-006 vẫn có giá trị ngay cả khi nhắc việc bị loại. DEC-009 chỉ rõ việc cần làm và điều kiện xem lại, nên có thể kiểm tra vì sao nhóm chưa đưa tính năng vào lộ trình.

**Nhánh ngoại lệ:** nếu nguồn EV-B phải gỡ theo quy trình đã được tổ chức cho phép, chủ sở hữu rà và xử lý cả đoạn trích, bản sao, chỉ mục tìm kiếm và bản tóm tắt có chứa nội dung đó. Chỉ giữ dấu vết tối thiểu không còn nội dung bị gỡ nếu chính sách cho phép; cập nhật INS-012 và DEC-009 để nói rõ bằng chứng quan sát trực tiếp này không còn dùng được. Không được tiếp tục ghi “đã quan sát trực tiếp” dựa vào trí nhớ rồi giữ nguyên mức độ chắc chắn.

Các tiêu chí nghiệm thu có thể áp dụng trực tiếp cho kho mẫu:

| Mã | Given: điều kiện ban đầu | When: thao tác | Then: kết quả phải thấy |
|---|---|---|---|
| AC-01 | Người dùng nội bộ được xem bản insight đã khử định danh, chưa được xem ghi âm | Tìm “đến lượt ai” ở bước xin duyệt | Thấy INS-012 với phạm vi, trạng thái, OPP-006 và các ngoại lệ được phép xem; không thấy đoạn ghi âm hay nội dung hạn chế trong kết quả hoặc đầu ra AI |
| AC-02 | Người rà soát có quyền xem nguồn EV-B | Mở bằng chứng từ INS-012 | Đi tới đúng vị trí nguồn và phân biệt được quan sát trực tiếp với phần diễn giải của nhóm |
| AC-03 | EV-D chưa rõ có phải sự việc khác EV-C | Tổng hợp tập EV-A đến EV-F | Hiển thị 6 bản ghi, 4 người, 3 tổ chức; số sự việc độc lập vẫn để chưa xác định, không tính EV-D là khách hàng mới |
| AC-04 | EV-B đã bị gỡ theo nhánh ngoại lệ | Tìm kiếm hoặc mở INS-012 | Không trả lại nội dung đã gỡ qua bản trích hay tóm tắt; hiển thị giới hạn bằng chứng mới và trạng thái cần rà soát của nhận định liên quan |

## 6. Đánh giá độ chắc chắn và ưu tiên mà không tạo độ chính xác giả

### 6.1. Độ chắc chắn là lời giải thích có cấu trúc

Một nhãn “cao” hoặc “thấp” không đủ. Khi nhận định sẽ được dùng để quyết định, xem xét:

- **Mức trực tiếp:** hành vi được quan sát, lời kể về sự việc cụ thể hay ý kiến chung?
- **Độ phù hợp:** có đúng phân khúc, công việc và điều kiện của cơ hội đang xét không?
- **Tính độc lập:** nhiều bằng chứng có xuất phát từ cùng một sự việc hoặc tổ chức không?
- **Độ nhất quán và ngoại lệ:** các nguồn đồng thuận ở phần nào, mâu thuẫn ở phần nào?
- **Tính cập nhật:** thay đổi sản phẩm hoặc bối cảnh có làm bằng chứng mất hiệu lực không?
- **Khoảng trống:** có nhóm người dùng quan trọng nào chưa được tiếp cận?

Không có quy tắc phổ quát rằng đủ một số lượng phỏng vấn nhất định thì insight trở thành “đã xác thực”. Bằng chứng đủ cho quyết định thử một nguyên mẫu nhỏ có thể chưa đủ cho quyết định đầu tư lớn hoặc thay đổi một luồng quan trọng.

### 6.2. Tần suất trong kho không phải mức phổ biến của thị trường

Số phản hồi chịu ảnh hưởng bởi khả năng tiếp cận kênh, cách tuyển người tham gia, tập khách hàng của đội bán hàng, sự cố gần đây và việc một nhóm có chủ động gửi phản hồi hay không. Những người đã rời sản phẩm cũng có thể vắng mặt trong kho.

Vì vậy:

- Dùng số lượng bản ghi để hiểu cấu trúc tập bằng chứng, không mặc nhiên suy ra tỷ lệ người dùng bị ảnh hưởng.
- Nếu đưa ra tỷ lệ, cần nêu rõ tử số, mẫu số, đối tượng, khoảng thời gian và cách lấy mẫu.
- Không cộng số phiếu hỗ trợ với số người phỏng vấn rồi gọi là quy mô nhu cầu.
- Khi so sánh cơ hội, tách bằng chứng về nhu cầu khỏi ước lượng phạm vi, giá trị, chi phí và mức phù hợp chiến lược.

Kho insight cung cấp đầu vào cho ưu tiên; nó không thay người quản lý sản phẩm cân nhắc sự đánh đổi. Một nhu cầu ít được nhắc có thể có hệ quả lớn, còn một yêu cầu được lặp nhiều có thể xuất phát từ một khách hàng rất tích cực.

## 7. Vận hành để kho không trở thành nghĩa địa tài liệu

### 7.1. Phân vai và trạng thái

| Vai trò | Trách nhiệm chính |
|---|---|
| Người đóng góp | Đưa phản hồi vào với nguồn và bối cảnh tối thiểu, không cần tự viết insight hoàn chỉnh |
| Người phụ trách insight | Kiểm tra diễn giải, cập nhật bằng chứng và giới hạn, liên kết cơ hội |
| Người quản lý cấu trúc kho | Giữ quy ước trường và thẻ, xử lý trùng lặp, duy trì khả năng tìm kiếm |
| Người quyết định sản phẩm | Ghi nhận đã dùng insight nào, chọn hướng nào, giả định nào cần theo dõi |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là mỗi bản ghi có người chịu trách nhiệm, không phải có một chức danh mới.

Luồng trạng thái gợi ý:

```mermaid
flowchart TD
    R["Phản hồi mới"] --> P["Đã phân loại"]
    P --> E["Liên kết bằng chứng"]
    E --> D["Insight nháp"]
    D --> V["Đang kiểm chứng"]
    V --> U["Có thể dùng trong phạm vi đã nêu"]
    U --> N["Có bằng chứng hoặc bối cảnh mới"]
    N --> X["Cần xem lại"]
    X --> V
    X --> A["Lưu trữ kèm lý do"]
    U --> A
```

“Có thể dùng” không có nghĩa là không bao giờ thay đổi. “Lưu trữ” không có nghĩa là sai; có thể nhận định chỉ còn phù hợp với phiên bản cũ. Giữ lý do và lịch sử để những quyết định trước đây vẫn hiểu được.

### 7.2. Nhịp chăm sóc gắn với công việc thật

Thay vì chỉ tổ chức một buổi dọn kho lớn, gắn việc cập nhật với các thời điểm ra quyết định:

- Khi phân loại phản hồi: xử lý bản trùng, nguồn thiếu và thông tin nhạy cảm.
- Trước một vòng khám phá: tìm hiểu biết đã có và khoảng trống, tránh hỏi lại từ đầu.
- Trước khi ưu tiên cơ hội: kiểm tra ngày, phạm vi và bằng chứng trái chiều của insight đang sử dụng.
- Sau phép thử hoặc ra mắt: liên kết kết quả mới, nêu nhận định nào còn đúng và nhận định nào cần sửa.
- Khi thay đổi lớn một luồng sản phẩm: đánh dấu các insight liên quan để xem lại theo mức rủi ro.

Có thể đặt lịch rà soát định kỳ theo năng lực nhóm, nhưng không có chu kỳ duy nhất phù hợp mọi sản phẩm. Một insight về giao diện đã bị thay đổi cần xem lại sớm hơn hiểu biết bối cảnh ít biến động.

### 7.3. Bảo vệ dữ liệu mà vẫn giữ khả năng học hỏi

Kho dùng chung nên chứa thông tin tối thiểu cần cho quyết định. Có thể đặt nguồn chi tiết trong khu vực hạn chế và cung cấp đoạn trích đã khử định danh cho nhóm rộng hơn. Không đưa tên, số điện thoại, nội dung khách hàng hoặc thông tin tổ chức nhạy cảm vào tiêu đề nếu không cần thiết.

Dùng mã người tham gia không tự động làm dữ liệu trở nên vô danh: tổ hợp vai trò, công ty, thời điểm và câu chuyện vẫn có thể nhận diện một người. Cần xem cả dữ liệu liên kết, quyền truy cập và cách nội dung được xuất ra ngoài kho.

Việc ghi âm, lưu giữ, tái sử dụng và chia sẻ phải phù hợp với sự cho phép đã có, chính sách áp dụng và yêu cầu được tổ chức xác định. Khi xóa nguồn theo quy trình được phép, phải kiểm tra các đoạn trích, bản sao và tóm tắt dẫn xuất liên quan; không giữ một trích đoạn nhạy cảm chỉ vì nó đã chuyển thành “insight”. Nếu không còn được giữ hoặc kiểm tra bằng chứng, cập nhật trạng thái và giới hạn sử dụng của nhận định liên quan.

## 8. Kiểm tra kho bằng một nhiệm vụ tìm kiếm và ra quyết định

Đừng chỉ đánh giá kho bằng số tài liệu đã nhập. Hãy giao cho một người không tham gia nghiên cứu một câu hỏi cụ thể, ví dụ:

> “Có nên tiếp tục khám phá vấn đề người lập phải hỏi lại trạng thái duyệt không? Tìm cơ sở hiện có, trường hợp trái chiều và điều còn chưa biết.”

Người đó cần có khả năng:

1. Tìm đúng INS-012 từ từ khóa hoặc bộ lọc hành trình.
2. Hiểu phạm vi mà không cần người nghiên cứu kể lại.
3. Mở được nguồn phù hợp quyền truy cập và kiểm tra một nhận định quan trọng.
4. Nhìn thấy EV-E, EV-F thay vì chỉ những trích đoạn ủng hộ.
5. Đi từ insight sang OPP-006 và quyết định khám phá liên quan.
6. Phân biệt điều đã quan sát với điều cần tiếp tục kiểm chứng.

Có thể theo dõi thời gian tìm thấy bằng chứng phù hợp, tỷ lệ nhiệm vụ tra cứu hoàn thành theo tiêu chí đã đặt, tỷ lệ liên kết nguồn còn dùng được và mức đầy đủ của các bản ghi đang hỗ trợ quyết định. Cần xác định rõ mẫu bản ghi và phương pháp đo, không dùng việc “được nhắc trong nhiều cuộc họp” như bằng chứng rằng insight đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đặt tên insight là “Thêm nút nhắc duyệt” | Gộp bằng chứng và phương án can thiệp, khiến nhóm bỏ qua nguyên nhân khác | Giữ câu đề nghị ở bản ghi bằng chứng; đổi insight thành trở ngại có bối cảnh và nối với cơ hội “biết ai xử lý tiếp”; lưu nhắc duyệt ở tầng giải pháp giả định |
| Báo cáo 6 bằng chứng là 6 khách hàng gặp vấn đề | Không phân biệt người, tổ chức, sự việc và bản ghi; phóng đại độ phủ nhu cầu | Ghi riêng số bản ghi, mã người và mã tổ chức; với tập mẫu ghi 6 bản ghi, 4 người, 3 tổ chức, không suy ra mức phổ biến hoặc số sự việc chưa rõ |
| Chỉ đính kèm các trích đoạn ủng hộ nhận định | Thiên kiến xác nhận làm giải pháp có vẻ chắc chắn hơn bằng chứng | Thêm trường ngoại lệ và giải thích thay thế; hiển thị EV-E và EV-F ngay cạnh INS-012, không giấu ở tài liệu khác |
| Gộp mọi phản hồi có từ “chậm” vào một thẻ | Từ giống nhau che mất khác biệt giữa tốc độ hệ thống và chờ người duyệt, gây ưu tiên sai | Đọc tác vụ, bối cảnh và hệ quả trước khi gắn thẻ; tách “hiệu năng” khỏi “phối hợp duyệt”, ghi định nghĩa và từ đồng nghĩa cho từng thẻ |
| Dùng “độ tin cậy cao” mà không có nguồn hoặc giới hạn | Người đọc dễ xem nhãn như một điểm số khách quan và áp dụng sai phân khúc | Gắn nguồn hỗ trợ, phương pháp, tính độc lập, thời điểm và điều chưa biết; giải thích nhận định đủ dùng cho quyết định nào, chưa đủ cho quyết định nào |
| Để insight của phiên bản cũ xuất hiện như hiểu biết đang có hiệu lực | Thiếu mốc xem lại và chủ sở hữu, khiến nhóm lặp quyết định không còn phù hợp | Giữ mã và lịch sử, đánh dấu cần xem lại khi luồng thay đổi; kết quả tìm kiếm hiển thị phiên bản, thời điểm, trạng thái và quyết định mới hơn |
| Chặn mở ghi âm nhưng vẫn lộ tên hoặc trích đoạn trong tìm kiếm và AI | Quyền chỉ áp dụng cho tệp gốc, không cho chỉ mục và nội dung dẫn xuất | Lọc kết quả theo quyền trước khi hiển thị hoặc tạo câu trả lời; thử bằng tài khoản ít quyền và xử lý cả bản sao, đoạn trích, bản tóm tắt khi quyền hoặc điều kiện lưu thay đổi |

## Bài thực hành

Các bài dưới đây là tình huống giả định độc lập, có thể giải riêng từng bài. Không suy ra tỷ lệ đại diện cho thị trường từ các tập dữ liệu này.

### Bài 1. Loại bản trùng và đếm đúng đơn vị

**Đầu vào:** Kho vừa nhận sáu dòng sau; R2 là bản đồng bộ lặp nguyên phiếu T11, còn các dòng khác không phải bản sao của nhau.

| Dòng | Nguồn | Người / tổ chức | Sự việc hoặc nội dung |
|---|---|---|---|
| R1 | Phiếu T11 | U11 / O11 | Không xác định được người duyệt trong sự việc S11 |
| R2 | Đồng bộ lại T11 | U11 / O11 | Cùng sự việc S11, trùng R1 |
| R3 | Phiếu T12 | U11 / O11 | Một lần khác không xác định được người duyệt, sự việc S12 |
| R4 | Quan sát có ghi chú | U12 / O11 | Mở chat hỏi người xử lý tiếp, sự việc S13 |
| R5 | Phỏng vấn | U13 / O12 | Kể thường hỏi lại, chưa chỉ ra các sự việc cụ thể |
| R6 | Phỏng vấn | U14 / O13 | Không gặp trở ngại vì luôn chỉ có một người duyệt |

**Đầu ra:** Lập bảng xử lý R1–R6; báo cáo số bản ghi bằng chứng sau khi loại bản trùng, số người, số tổ chức và số sự việc đã xác định mã. Viết một câu giới hạn để tránh biến các con số đó thành mức phổ biến của vấn đề.

### Bài 2. Thiết kế truy vấn không bỏ sót khác cách diễn đạt

**Đầu vào:** Câu hỏi của nhóm là “Người lập báo giá hiện gặp trở ngại gì ở bước xin duyệt?”. Kho có ba insight: INS-021 ghi “phải hỏi đến lượt ai”, vai trò người lập, hành trình xin duyệt, đang kiểm chứng ở phiên bản hiện tại; INS-022 ghi “mở lại chat để tìm người phụ trách”, cùng vai trò và hành trình, đang kiểm chứng ở phiên bản hiện tại; INS-023 ghi “không biết ai duyệt”, cùng vai trò và hành trình nhưng đã lưu trữ vì luồng cũ bị thay thế. Bằng chứng của INS-022 có một trường hợp không gặp khó khăn ở nhóm chỉ có một người duyệt.

**Đầu ra:** Viết truy vấn ở mức nghiệp vụ gồm bộ lọc, ít nhất bốn từ khóa hoặc từ đồng nghĩa và các trường cần hiển thị. Nêu insight nào thuộc tập kết quả chính, cách truy cập INS-023 khi cần lịch sử và cách giữ ngoại lệ trong kết quả đọc sâu.

### Bài 3. Xử lý nguồn bị gỡ và bản tóm tắt dẫn xuất

**Đầu vào:** Theo quy trình đã được tổ chức phê duyệt, SRC-090 phải được gỡ cùng nội dung dẫn xuất. Nguồn này đang có một đoạn trích trong EV-090, một bản tóm tắt tìm kiếm và một bản xuất nội bộ được quản lý trong kho; EV-090 là bằng chứng quan sát trực tiếp duy nhất của INS-030. INS-030 còn hai nguồn lời kể khác vẫn được phép dùng và đang hỗ trợ OPP-020 cùng DEC-015. Chính sách cho phép giữ mã và ghi chú không chứa nội dung đã gỡ để giải thích lịch sử thay đổi.

**Đầu ra:** Viết thứ tự xử lý các đối tượng liên quan; cập nhật ngắn phần độ chắc chắn và trạng thái của INS-030; nêu hai phép kiểm tra bằng tài khoản khác quyền. Không tự kết luận phải xóa toàn bộ insight hoặc vẫn được giữ nguyên kết luận cũ.

### Bài 4. Thiết kế kho phục vụ quyết định khám phá

**Đầu vào:** Dùng đầy đủ tập EV-A đến EV-F, mã INS-012 và OPP-006 ở phần 5, bao gồm các giới hạn đã ghi: 6 bản ghi, 4 người, 3 tổ chức; EV-D chưa rõ là sự việc khác EV-C; EV-E và EV-F phải được giữ khi phân tích.

**Đầu ra:** Hoàn thành ba sản phẩm sau mà không cam kết xây một tính năng:

- Một màn hình hoặc bảng insight tối thiểu để người mới tra cứu INS-012 mà không mất dấu nguồn, ngoại lệ và phạm vi quyền xem.
- Một câu hỏi tìm kiếm để kiểm tra giả thuyết “cứ thêm nhắc việc là giải quyết được vấn đề”, kèm bằng chứng khiến chưa nên chấp nhận giả thuyết đó.
- Một bản ghi quyết định khám phá cho OPP-006, có người chịu trách nhiệm, quyết định hiện tại, lý do, điều chưa biết, phép kiểm chứng tiếp theo và điều kiện xem lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Giữ R1 làm bản chính, nối R2 về R1 thay vì tạo bằng chứng mới; giữ R3 là sự việc khác của cùng U11; giữ R4, R5 và R6 với đúng phương pháp và phạm vi. Kết quả là **5 bản ghi bằng chứng, 4 người, 3 tổ chức và 3 sự việc có mã xác định S11–S13**. Chưa biết số sự việc trong lời kể ở R5; R6 là ngoại lệ, không phải một sự việc gặp vấn đề. Câu báo cáo phù hợp: “Tập thu thập có các trường hợp kể hoặc thể hiện việc hỏi lại, cùng một trường hợp không gặp khó khăn; chưa có thiết kế lấy mẫu và mẫu số để ước lượng mức phổ biến trong toàn bộ khách hàng.” Tách các đơn vị này ngăn nhiều lượt phản hồi của U11 làm tăng giả tạo số khách hàng độc lập.

**Bài 2.** Lọc vai trò = người lập, hành trình = xin duyệt, bối cảnh phù hợp phiên bản hiện tại, trạng thái khác lưu trữ; mở rộng từ khóa “đến lượt ai”, “người phụ trách”, “hỏi lại”, “chờ duyệt”, “mở chat”. Kết quả chính gồm INS-021 và INS-022 vì cả hai mô tả cùng công việc dù khác từ; INS-023 nằm ở chế độ tra cứu lịch sử có nhãn phiên bản cũ, không trộn như hiểu biết hiện hành. Mỗi kết quả hiện mã, tiêu đề, phạm vi, thời điểm bằng chứng, trạng thái, chủ sở hữu, cơ hội và liên kết bằng chứng theo quyền. Khi mở INS-022, hiển thị cả trường hợp không gặp khó khăn cùng bối cảnh một người duyệt. Cách này hỗ trợ tra cứu theo nghĩa và tránh chỉ tìm được từ khóa quen thuộc hoặc bằng chứng thuận chiều.

**Bài 3.** Chủ sở hữu xác nhận đúng phạm vi gỡ đã phê duyệt, tạm ngăn dùng nguồn đó trong tìm kiếm hoặc tạo tóm tắt, rồi lần liên kết SRC-090 → EV-090 → INS-030 → OPP-020 / DEC-015. Gỡ nội dung nguồn, đoạn trích, tóm tắt, chỉ mục có chứa nội dung và bản xuất nội bộ thuộc phạm vi quản lý; chỉ giữ mã cùng ghi chú thay đổi được phép. Cập nhật INS-030: “Còn hai nguồn lời kể được phép dùng; không còn bằng chứng quan sát trực tiếp có thể sử dụng. Cần xem lại mức chắc chắn và quyết định liên quan.” Đặt trạng thái cần xem lại, thông báo qua quy trình nội bộ cho chủ sở hữu OPP-020 / DEC-015 để họ đánh giá tác động, không tự cam kết tiếp tục đầu tư. Kiểm tra bằng tài khoản ít quyền rằng tìm kiếm và câu trả lời AI không còn lộ nội dung đã gỡ; kiểm tra bằng tài khoản quản lý rằng nguồn, đoạn trích, bản xuất trong phạm vi và chỉ mục đều không còn cung cấp nội dung đó, trong khi hai nguồn hợp lệ vẫn truy cập đúng quyền. Việc gỡ một nguồn làm thay đổi sức mạnh bằng chứng chứ không tự động quyết định mọi nhận định còn lại đều sai.

**Bài 4.** Thiết kế đạt yêu cầu có ít nhất các trường: mã INS-012; nhận định và phạm vi; mã EV kèm vai trò hỗ trợ/yêu cầu/ngoại lệ; loại nguồn, thời điểm và vị trí nguồn; mã người/tổ chức được phép liên kết; độ chắc chắn có lý do; chủ sở hữu; trạng thái; OPP-006; quyết định; ngày cập nhật và điều kiện xem lại. Nội dung gốc và diễn giải đặt riêng; nguồn hạn chế không được lộ trong đoạn trích kết quả.

Câu hỏi tìm kiếm có thể là: “Trong các trường hợp cần hỏi lại người duyệt, vấn đề phát sinh do người phụ trách quên hành động hay do không xác định được người phụ trách?” EV-F gợi ý thay đổi trách nhiệm ngoài sản phẩm; EV-C phản ánh nhãn mơ hồ; EV-E cho thấy quy trình một người duyệt có thể khác. Chúng chưa chứng minh nhắc việc là vô ích, nhưng đủ để không coi nhắc việc là lời giải đã được xác nhận.

Quyết định do người phụ trách khám phá luồng duyệt sở hữu: tiếp tục khám phá sự rõ ràng của trách nhiệm, chưa đưa nút nhắc vào lộ trình; cơ sở là EV-A–EV-C cùng ngoại lệ EV-E–EV-F, không phải số yêu cầu EV-D. Điều chưa biết là nguyên nhân chính và mức hệ quả; bước tiếp theo là quan sát trường hợp có và không đổi người duyệt, đối chiếu trạng thái, phân công và hành động thực tế. Xem lại khi bằng chứng mới giúp phân biệt nguyên nhân và hệ quả trước lần ưu tiên tiếp theo. Điều kiện này chỉ rõ cần học được gì, có giá trị hơn “sau cuộc họp tiếp theo”.

</details>

## Câu hỏi tự kiểm tra

1. Một câu nói nguyên văn của khách hàng khác insight ở điểm nào? Vì sao cần giữ cả hai tầng?
2. Vì sao một bằng chứng có thể liên kết nhiều insight nhưng không nên bị sao chép thành nhiều bản gốc?
3. Tìm toàn văn, bộ lọc có cấu trúc và duyệt liên kết giải quyết ba nhu cầu khác nhau nào?
4. Nếu một insight được gắn “độ chắc chắn cao”, nhóm có thể tự động đưa cơ hội liên quan vào lộ trình không? Vì sao?
5. Điều gì có thể sai nếu chỉ đánh giá kho bằng số lượng phản hồi đã nhập?
6. Vì sao chặn mở tệp nguồn chưa đủ để bảo vệ nội dung hạn chế khi dùng tìm kiếm ngữ nghĩa hoặc AI?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Câu nói là bằng chứng về điều một người phát biểu trong bối cảnh cụ thể; insight là diễn giải có căn cứ về nhu cầu hoặc trở ngại với phạm vi đã nêu. Giữ riêng giúp kiểm tra ngữ cảnh và tránh gán suy luận của nhóm thành lời người dùng.
2. Một tình huống có thể phản ánh nhiều khía cạnh, chẳng hạn khó hiểu trạng thái và phối hợp trách nhiệm. Liên kết nhiều–nhiều giữ đúng sự liên quan mà không làm tăng giả số nguồn hoặc tạo các bản cập nhật mâu thuẫn.
3. Tìm toàn văn giúp tìm lại cách diễn đạt; bộ lọc giúp khoanh phân khúc, thời điểm, phương pháp và bối cảnh; duyệt liên kết giúp lần từ cơ hội hoặc quyết định về insight và nguồn. Kết hợp cả ba mới vừa tìm được nội dung vừa kiểm tra được căn cứ.
4. Không. Độ chắc chắn phải gắn với nhận định và phạm vi bằng chứng, trong khi ưu tiên còn cần cân nhắc giá trị, chi phí, rủi ro và chiến lược. Cơ hội được hỗ trợ tốt vẫn có thể chỉ nên được khám phá hoặc chưa nên đầu tư.
5. Nhóm có thể nhập nhiều bản trùng, dữ liệu thiếu nguồn hoặc insight đã cũ mà không giúp ai ra quyết định. Nên kiểm tra nhiệm vụ tra cứu, liên kết nguồn, việc tìm được ngoại lệ và tính đầy đủ của bản ghi đang được sử dụng, vì đây là các dấu hiệu kho thực sự dùng được.
6. Tiêu đề, đoạn trích, chỉ mục, bản tóm tắt hoặc câu trả lời AI có thể chứa nội dung dù tệp bị chặn. Quyền phải được áp dụng trên đường truy xuất và hiển thị, đồng thời kiểm tra cả dữ liệu dẫn xuất khi quyền hoặc điều kiện lưu thay đổi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản ghi có mã ổn định, đúng loại và liên kết không đứt sau khi đổi tên hoặc thẻ.
- [ ] Mỗi bằng chứng đang hỗ trợ quyết định có nguồn, vị trí tra cứu, phương pháp, thời điểm và bối cảnh đủ để đối chiếu.
- [ ] Lời nói hoặc hành vi gốc tách rõ khỏi quan sát, diễn giải và đề xuất giải pháp.
- [ ] Báo cáo đếm riêng bản ghi, sự việc, người và tổ chức; phần chưa biết không được điền phỏng đoán.
- [ ] Insight có nhận định, phạm vi, lý do đánh giá độ chắc chắn và ít nhất một bước kiểm tra ngoại lệ hoặc giải thích thay thế.
- [ ] Thẻ đang dùng có định nghĩa và từ đồng nghĩa; khi đổi thẻ có ánh xạ từ tên cũ.
- [ ] Người thử có thể tìm nội dung qua từ khóa, bộ lọc và liên kết cơ hội; kết quả hiện trạng thái cùng thời điểm phù hợp.
- [ ] Cơ hội được viết theo kết quả người dùng; quyết định liên quan có chủ sở hữu, cơ sở, điều chưa biết và điều kiện xem lại.
- [ ] Insight của phiên bản cũ được đánh dấu cần xem lại hoặc lưu trữ, không hiện lẫn như bằng chứng hiện hành.
- [ ] Tài khoản ít quyền không thấy nội dung nguồn hạn chế qua tiêu đề, trích đoạn, tìm kiếm hoặc đầu ra AI.
- [ ] Thử một trường hợp gỡ nguồn theo quy trình đã duyệt và kiểm tra tác động tới đoạn trích, chỉ mục, bản sao, tóm tắt và nhận định dẫn xuất.
- [ ] Một người không tham gia nghiên cứu hoàn thành được nhiệm vụ tra cứu, tìm cả bằng chứng thuận/nghịch và nêu được điều chưa thể kết luận.

## Kết luận

Kho insight tốt duy trì một chuỗi có thể kiểm tra: **phản hồi → bằng chứng có bối cảnh → nhận định có giới hạn → cơ hội hướng đến kết quả người dùng → quyết định và phép kiểm chứng**. Tìm kiếm nhanh chỉ có ý nghĩa khi người đọc tìm được đúng phạm vi, thấy cả ngoại lệ và lần về được nguồn.

Hãy bắt đầu bằng cấu trúc nhỏ, mã ổn định và một quy trình cập nhật gắn với quyết định thật. Một kho ít bản ghi nhưng có thể truy nguyên và được dùng để điều chỉnh hướng phát triển có giá trị hơn một kho lớn chỉ tích lũy yêu cầu tính năng.

## Tài liệu tham khảo

- [GOV.UK Service Manual — User research](https://www.gov.uk/service-manual/user-research): Tra cứu hướng dẫn tổ chức nghiên cứu người dùng, phân tích và chia sẻ phát hiện, quản lý dữ liệu nghiên cứu; dùng để thiết kế quy trình từ nguồn tới nhận định và quyết định.
- [W3C — PROV-O: The PROV Ontology](https://www.w3.org/TR/prov-o/): Tra cứu mô hình nguồn gốc dữ liệu và quan hệ giữa thực thể, hoạt động, chủ thể; tham khảo khi thiết kế chuỗi truy nguyên bằng chứng–diễn giải–quyết định. Không bắt buộc triển khai RDF để áp dụng nguyên tắc này.
- [W3C — SKOS Simple Knowledge Organization System Reference](https://www.w3.org/TR/skos-reference/): Tra cứu nhãn ưu tiên, nhãn thay thế và quan hệ giữa khái niệm; tham khảo để định nghĩa thẻ chuẩn, từ đồng nghĩa và liên kết chủ đề, tránh kho phân loại tùy tiện.
