# Phân biệt triệu chứng, nguyên nhân gốc và giải pháp được đề xuất

> **Trọng tâm bài học:** Tách triệu chứng quan sát được, giả thuyết nguyên nhân và giải pháp được đề xuất trước khi cam kết một tính năng. **Nguyên tắc cốt lõi:** Chỉ củng cố kết luận nguyên nhân trong phạm vi có bằng chứng; chọn kiểm tra phân biệt các cách giải thích và đo cả kết quả lẫn tác dụng phụ của can thiệp.

## Mục tiêu học tập

- Nhận diện triệu chứng, giả thuyết nguyên nhân và giải pháp trong một yêu cầu hỗn hợp.
- Viết lại một yêu cầu tính năng thành vấn đề có đối tượng, hoàn cảnh và tác động rõ ràng.
- Truy tìm nguyên nhân mà không biến phỏng đoán hoặc lời kể thành kết luận.
- Đề xuất phép kiểm tra giúp lựa chọn giữa các cách giải thích cạnh tranh.
- Phân biệt một biện pháp giảm thiệt hại trước mắt với một thay đổi xử lý cơ chế gây vấn đề.

## 1. Ba lớp thường bị trộn lẫn

Trong quản lý sản phẩm, một yêu cầu như “thêm thông báo nhắc duyệt” thường đến cùng một lời giải thích có vẻ hợp lý: “Người duyệt hay quên nên hồ sơ bị chậm.” Trong câu nói ngắn này đã có ba lớp khác nhau: hiện tượng chậm, giả thuyết về nguyên nhân và một cách can thiệp. Nếu coi cả ba là sự thật, đội sản phẩm dễ ưu tiên một tính năng trước khi biết nó có giải quyết đúng vấn đề hay không.

Bài học này thuộc phần **Xác định vấn đề** của module **PRODUCT_MANAGEMENT**. Mục tiêu là giúp người học tách điều quan sát được khỏi cách giải thích và cách giải quyết; từ đó kiểm chứng giả thuyết, ưu tiên đúng can thiệp, lập lộ trình theo kết quả và dùng số liệu sau khi ra mắt để điều chỉnh hướng phát triển sản phẩm.

### 1.1. Triệu chứng: điều cho thấy có vấn đề

**Triệu chứng** là một biểu hiện quan sát được hoặc được phản ánh, cho thấy kết quả thực tế đang lệch khỏi điều người dùng hay doanh nghiệp mong muốn.

Ví dụ:

- Người dùng bỏ dở bước gửi đề nghị thanh toán.
- Hồ sơ mất nhiều thời gian hơn ngưỡng dịch vụ đã cam kết.
- Nhân viên hỗ trợ nhận nhiều câu hỏi về cùng một trạng thái.
- Tỷ lệ quay lại sản phẩm giảm ở một nhóm khách hàng.

Triệu chứng không nhất thiết là dữ liệu định lượng. “Tôi phải hỏi kế toán mỗi lần chọn mã ngân sách” cũng là một biểu hiện đáng điều tra. Tuy nhiên, cần giữ đúng tính chất bằng chứng: đó là lời kể của một người trong một hoàn cảnh, chưa phải tỷ lệ của toàn bộ người dùng.

Một triệu chứng nên được mô tả đủ cụ thể để kiểm tra lại:

> Trong nhóm doanh nghiệp mới triển khai, một số nhân viên phải dừng khi gửi đề nghị thanh toán vì không chọn được mã ngân sách, dẫn đến hỏi kế toán ngoài sản phẩm.

So với “trải nghiệm gửi hồ sơ kém”, mô tả này chỉ rõ nhóm người dùng, công việc và điểm gián đoạn. Nó vẫn chưa khẳng định cơ chế nào tạo ra gián đoạn đó.

### 1.2. Nguyên nhân gốc: cơ chế sinh ra hoặc duy trì vấn đề

**Nguyên nhân gốc** là điều kiện hoặc cơ chế nền tảng có bằng chứng hỗ trợ, giải thích vì sao triệu chứng xảy ra và gợi ra một can thiệp có khả năng ngăn sự tái diễn trong phạm vi đang xét.

Từ “gốc” không có nghĩa là nguyên nhân cuối cùng của mọi chuyện. Với một sản phẩm, mức phân tích hữu ích thường là nơi đội có thể thay đổi quy trình, thiết kế, dữ liệu, chính sách hoặc sự phối hợp để cải thiện kết quả. Một sự cố có thể có nhiều nguyên nhân tương tác, chứ không nhất thiết chỉ có một gốc duy nhất.

Ví dụ một chuỗi giải thích:

```text
Không có bước kiểm tra cấu hình trước khi kích hoạt doanh nghiệp
    → một số mã ngân sách chưa được gán cho phòng ban
    → nhân viên không thể chọn mã hợp lệ
    → hồ sơ phải chờ kế toán xử lý ngoài sản phẩm
    → thời gian hoàn tất đề nghị thanh toán tăng
```

Trong chuỗi này:

- “Thời gian hoàn tất tăng” là triệu chứng ở cấp kết quả.
- “Không chọn được mã hợp lệ” là biểu hiện gần với điểm nghẽn, đồng thời có thể là nguyên nhân trực tiếp của việc hồ sơ chờ.
- “Thiếu bước kiểm tra cấu hình” là một ứng viên nguyên nhân ở phía thượng nguồn.

Chỉ nên gọi ứng viên cuối là nguyên nhân được củng cố sau khi đã kiểm tra cấu hình, quan sát luồng thực tế và xem việc sửa điều kiện đó có làm giảm lỗi tương ứng hay không. Trước khi có bằng chứng, hãy gọi nó là **giả thuyết nguyên nhân**.

### 1.3. Giải pháp được đề xuất: một cách thay đổi tình hình

**Giải pháp được đề xuất** là một can thiệp nhằm thay đổi hành vi, điều kiện hoặc kết quả. Nó trả lời “làm gì”, không tự trả lời “vì sao vấn đề xảy ra”.

Ví dụ:

- Thêm thông báo nhắc người duyệt.
- Đổi vị trí nút gửi.
- Tự động gợi ý mã ngân sách.
- Thêm bước kiểm tra cấu hình trước khi cho phép sử dụng.
- Cập nhật hướng dẫn triển khai cho bộ phận vận hành.

Giải pháp có thể là tính năng, quy trình, nội dung hướng dẫn, chính sách hoặc hỗ trợ thủ công. “Không làm tính năng mới mà sửa quy trình triển khai” vẫn là một quyết định sản phẩm hợp lệ.

### 1.4. Bảng nhận diện nhanh

| Lớp thông tin | Câu hỏi chính | Ví dụ | Điều chưa được phép suy ra |
|---|---|---|---|
| Triệu chứng | Điều gì đang xảy ra, với ai, ở đâu? | Hồ sơ vượt ngưỡng hai ngày làm việc | Người duyệt là nguyên nhân gây chậm |
| Giả thuyết nguyên nhân | Cơ chế nào có thể giải thích hiện tượng? | Mã ngân sách chưa được cấu hình đầy đủ | Đây là nguyên nhân của mọi hồ sơ chậm |
| Nguyên nhân có bằng chứng | Bằng chứng nào hỗ trợ cơ chế đó trong phạm vi xác định? | Hồ sơ của nhóm thiếu cấu hình bị chặn tại đúng bước chọn mã; sửa cấu hình giúp các hồ sơ kiểm tra tiếp tục được | Mọi vấn đề về thời gian xử lý đã được giải quyết |
| Giải pháp được đề xuất | Có thể can thiệp bằng cách nào? | Kiểm tra mã ngân sách trước khi kích hoạt tài khoản doanh nghiệp | Can thiệp chắc chắn đáng ưu tiên hơn các lựa chọn khác |

**Điểm quan trọng:** nhãn của một phát biểu phụ thuộc vào quan hệ đang xét. Một hiện tượng có thể là triệu chứng ở cấp này và là nguyên nhân trung gian ở cấp khác. Đừng chỉ gắn nhãn từng câu; hãy làm rõ chuỗi quan hệ giữa chúng.

## 2. Tách một yêu cầu hỗn hợp trước khi phản hồi

Giả sử bộ phận kinh doanh chuyển yêu cầu:

> “Khách hàng nói phê duyệt quá chậm. Người duyệt không để ý hồ sơ mới. Cần thêm thông báo đẩy ngay trong tháng này.”

Không cần bác bỏ yêu cầu. Hãy tách nó thành các mảnh để biết phần nào đã rõ và phần nào cần kiểm tra.

| Phát biểu | Cách phân loại ban đầu | Cần làm rõ |
|---|---|---|
| “Phê duyệt quá chậm” | Triệu chứng được phản ánh | Chậm so với mốc nào, từ thời điểm nào đến thời điểm nào, ở nhóm nào? |
| “Người duyệt không để ý hồ sơ mới” | Giả thuyết về hành vi | Họ đã nhận và mở hồ sơ chưa? Có hành động nào đang bị chặn không? |
| “Thêm thông báo đẩy” | Giải pháp được đề xuất | Giải pháp tác động vào bước nào trong cơ chế gây chậm? |
| “Ngay trong tháng này” | Ràng buộc thời gian được yêu cầu | Có cam kết, rủi ro hay sự kiện nào làm thời hạn này cần thiết? |

Một cách phản hồi mang tính hợp tác:

> “Mục tiêu là giảm thời gian chờ để khách hàng hoàn tất hồ sơ đúng hạn. Mình sẽ kiểm tra hồ sơ đang chờ ở bước nào và người duyệt đã thấy chúng chưa. Nếu điểm nghẽn là chưa biết có hồ sơ mới, thông báo là một phương án phù hợp; nếu hồ sơ chưa đủ điều kiện duyệt, cần một cách khác.”

Cách nói này giữ lại giá trị của phản hồi, nhưng không đồng nhất người yêu cầu với nguyên nhân hay giải pháp họ nêu. Bạn cũng không hứa triển khai tính năng trước khi hiểu điều kiện thành công.

## 3. Viết vấn đề mà chưa khóa vào lời giải

Một phát biểu vấn đề hữu ích thường có bốn thành phần:

```text
[Ai] trong [hoàn cảnh nào]
gặp khó khăn khi [thực hiện công việc hoặc đạt kết quả gì],
dẫn đến [tác động quan sát được hoặc cần xác minh].
```

Ví dụ chưa tốt:

> Người duyệt cần thông báo đẩy vì hệ thống hiện chưa có thông báo đẩy.

Câu này xoay vòng quanh một tính năng. Nó không giúp đánh giá việc xây tính năng có đáng làm hay không.

Ví dụ tốt hơn:

> Người phụ trách duyệt đề nghị thanh toán ở doanh nghiệp mới triển khai gặp khó khăn trong việc hoàn tất hồ sơ đúng hạn; cần xác định hồ sơ đang chờ người duyệt hay bị chặn trước khi tới lượt duyệt.

Đây là phát biểu phục vụ điều tra, không phải kết luận nguyên nhân. Khi đã có bằng chứng cụ thể hơn, có thể thu hẹp:

> Nhân viên tại các phòng ban chưa được gán mã ngân sách không thể hoàn tất bước kiểm tra hồ sơ, phải nhờ kế toán can thiệp ngoài sản phẩm, làm kéo dài thời gian từ gửi yêu cầu đến khi sẵn sàng duyệt.

### Phân biệt vấn đề của người dùng và tác động kinh doanh

“Doanh thu giảm” hay “tỷ lệ gia hạn thấp” là tín hiệu kinh doanh. Chúng quan trọng nhưng chưa cho biết người dùng đang gặp trở ngại gì. Hãy nối hai cấp bằng giả thuyết có thể kiểm tra:

```text
Trở ngại khi thực hiện công việc
    → kết quả sử dụng không đạt kỳ vọng
    → giảm giá trị cảm nhận hoặc tăng chi phí vận hành
    → có thể ảnh hưởng đến quyết định gia hạn
```

Mỗi mũi tên cần bằng chứng riêng. Không nên viết “thiếu thông báo khiến khách hàng không gia hạn” chỉ vì hai hiện tượng xuất hiện trong cùng một tài khoản.

## 4. Điều tra nguyên nhân theo chuỗi bằng chứng

### Bước 1: Chốt hiện tượng và cách đo

Trước khi hỏi “tại sao”, cần thống nhất “điều gì”. Với thời gian xử lý hồ sơ, hãy làm rõ:

- Bắt đầu từ lúc tạo nháp, gửi hồ sơ hay hồ sơ đủ thông tin?
- Kết thúc khi được duyệt hay khi đã thanh toán?
- Tính theo giờ liên tục hay ngày làm việc?
- Có tính thời gian chờ người gửi bổ sung không?
- Phân tích mọi doanh nghiệp hay chỉ nhóm mới triển khai?

Nếu mỗi bên dùng một đồng hồ khác nhau, tranh luận về nguyên nhân sẽ dựa trên các hiện tượng khác nhau.

### Bước 2: Vẽ luồng trước khi chọn điểm nghẽn

Ví dụ một luồng đơn giản:

```mermaid
flowchart TD
    A["Nhân viên gửi hồ sơ"] --> B{"Thông tin và mã hợp lệ?"}
    B -- "Chưa" --> C["Chờ bổ sung hoặc sửa cấu hình"]
    C --> B
    B -- "Có" --> D["Hồ sơ sẵn sàng duyệt"]
    D --> E["Người duyệt nhận và xem"]
    E --> F{"Đủ cơ sở quyết định?"}
    F -- "Có" --> G["Ra quyết định"]
    F -- "Chưa" --> H["Yêu cầu làm rõ"]
    H --> E
```

Gắn dữ liệu vào từng đoạn: số hồ sơ, thời gian chờ, lỗi, trường hợp quay lại và chủ thể thực hiện. Tổng thời gian dài chưa đủ để biết đoạn nào cần sửa. Sơ đồ phân biệt vòng chờ trước khi sẵn sàng và vòng làm rõ sau khi đã tới người duyệt; lời nhắc không tự mở được nhánh thiếu mã hợp lệ.

### Bước 3: Lập nhiều giả thuyết cạnh tranh

Với cùng triệu chứng “hồ sơ được duyệt chậm”, có thể có các cách giải thích khác nhau:

| Giả thuyết | Dấu vết dự kiến nếu đúng | Kiểm tra có khả năng phân biệt |
|---|---|---|
| Người duyệt không biết có hồ sơ mới | Hồ sơ đã sẵn sàng nhưng chưa được xem trong thời gian dài | Đối chiếu thời điểm sẵn sàng, gửi thông báo và lần mở thực tế |
| Hồ sơ thiếu thông tin nên chưa đủ điều kiện duyệt | Thời gian chờ tập trung trước trạng thái sẵn sàng | Xem lịch sử trạng thái và quan sát một lần xử lý hồ sơ |
| Không có người thay thế khi người duyệt vắng | Hồ sơ tập trung ở các kỳ nghỉ hoặc tài khoản không có người dự phòng | Đối chiếu lịch phân công và cơ chế ủy quyền trong nhóm liên quan |
| Quy tắc duyệt không khớp với tổ chức | Hồ sơ bị chuyển vòng hoặc chuyển sai người | Kiểm tra tuyến duyệt của các hồ sơ cụ thể với người quản trị |

Bảng này không phải danh sách đầy đủ. Mục đích là tránh chỉ tìm dữ liệu ủng hộ ý tưởng xuất hiện đầu tiên.

### Bước 4: Kết hợp các nguồn bằng chứng đúng vai trò

- **Lời kể và phỏng vấn** giúp hiểu mục tiêu, hoàn cảnh và cách người dùng giải thích khó khăn. Hỏi về một lần thực tế gần đây, không chỉ hỏi họ có thích tính năng được đề xuất không.
- **Quan sát thao tác** cho thấy người dùng đang làm gì, dừng ở đâu và dùng cách vòng nào. Việc được quan sát có thể làm thay đổi hành vi, nên cần đối chiếu với nguồn khác.
- **Nhật ký và dữ liệu sự kiện** giúp xác định trình tự, quy mô và phân đoạn. Sự kiện “mở hồ sơ” không chứng minh người dùng đã hiểu hoặc có thể xử lý hồ sơ.
- **Dữ liệu cấu hình và quy trình vận hành** cho thấy các điều kiện phía sau giao diện. Chỉ dùng những dữ liệu cần thiết, theo quyền truy cập phù hợp.
- **Thử nghiệm can thiệp** giúp kiểm tra liệu thay đổi điều kiện nghi ngờ có làm thay đổi kết quả tương ứng không. Cách thiết kế phải xét tới rủi ro, nhiễu và khả năng hoàn tác.

Các nguồn bổ trợ nhau, không tự động thay thế nhau. Nhiều phản ánh giống nhau cho thấy có một mẫu đáng kiểm tra, nhưng không tự chứng minh một cơ chế nhân quả.

### Bước 5: Đi ngược chuỗi nhưng không đoán thay bằng chứng

Kỹ thuật hỏi “Tại sao?” liên tiếp hữu ích để mở rộng điều tra:

```text
Vì sao hồ sơ chưa tới lượt người duyệt?
→ Bước kiểm tra mã ngân sách chưa hoàn tất.

Vì sao bước này chưa hoàn tất?
→ Phòng ban chưa có mã hợp lệ để chọn.

Vì sao cấu hình thiếu vẫn được đưa vào sử dụng?
→ Giả thuyết: quy trình kích hoạt chưa kiểm tra điều kiện này.
```

Không cần hỏi đủ năm lần và không được coi lần trả lời cuối là “gốc” chỉ vì đã tới một con số định sẵn. Sau mỗi câu trả lời, ghi nguồn bằng chứng hoặc đánh dấu “chưa kiểm chứng”. Nếu có hai nhánh hợp lý, tách nhánh thay vì ép mọi trường hợp vào một câu chuyện.

“Nhân viên bất cẩn” là một nhãn đánh giá, không phải cơ chế đủ rõ để thiết kế sản phẩm. Hãy hỏi tiếp điều kiện nào khiến lỗi dễ xảy ra: thông tin không có, nhãn khó hiểu, quyền truy cập không phù hợp hay hệ thống cho phép đi tiếp khi dữ liệu chưa hoàn chỉnh.

### Bước 6: Kiểm tra giải thích bằng một can thiệp phù hợp

Một câu hỏi hữu ích là:

> Nếu thay đổi điều kiện nghi ngờ, loại hồ sơ bị ảnh hưởng có vượt qua đúng điểm nghẽn đó tốt hơn không?

Trong ví dụ mã ngân sách, có thể kiểm tra cấu hình với doanh nghiệp đồng ý tham gia, bổ sung các gán mã bị thiếu, rồi quan sát hồ sơ thuộc các phòng ban đó. Đầu tiên cần xem khả năng vượt qua bước kiểm tra mã, sau đó mới xem thời gian tới trạng thái sẵn sàng duyệt và thời gian xử lý toàn luồng.

Nếu đồng thời tăng nhân sự hỗ trợ, đổi quy tắc duyệt và sửa cấu hình, việc kết quả tốt hơn không cho biết riêng thay đổi nào tạo ra tác động. Khi không thể tách can thiệp, hãy ghi rõ giới hạn kết luận thay vì tuyên bố đã chứng minh một nguyên nhân duy nhất.

## 5. Sản phẩm mẫu: thông báo có giải quyết được hồ sơ chậm?

**Toàn bộ dữ kiện dưới đây là ví dụ giả định phục vụ học tập, không phải số liệu thực tế của một sản phẩm.**

Một sản phẩm quản lý đề nghị thanh toán nhận yêu cầu thêm thông báo nhắc duyệt. Đội sản phẩm kiểm tra 240 hồ sơ được gửi trong một giai đoạn bốn tuần đã kết thúc, và chờ đủ thời gian để tất cả hồ sơ trong mẫu đều có thể được theo dõi qua ngưỡng hai ngày làm việc. “Chậm” được định nghĩa là chưa có quyết định duyệt sau ngưỡng đó, tính từ lần gửi đầu tiên.

Dữ liệu giả định:

- Có 84 trong 240 hồ sơ vượt ngưỡng, tương đương 35% mẫu.
- Tại thời điểm vượt ngưỡng, mỗi hồ sơ chậm được gán một trạng thái chính: 55 hồ sơ ở bước kiểm tra mã ngân sách; 29 hồ sơ đã sẵn sàng và đang chờ người duyệt.
- Trong tám cuộc phỏng vấn với người duyệt, sáu người đề xuất có thêm lời nhắc.
- Khi kiểm tra 55 hồ sơ ở bước kiểm tra mã, đội xác nhận phòng ban liên quan chưa có gán mã hợp lệ. Chưa có thử nghiệm sửa cấu hình trong dữ liệu ban đầu này.

### Đọc dữ kiện đúng mức

**Điều đã quan sát:** có một nhóm hồ sơ lớn bị chặn trước khi sẵn sàng duyệt. Thông báo cho người duyệt không tự làm xuất hiện mã ngân sách còn thiếu.

**Điều chưa biết:** vì sao thiếu gán mã, vì sao quy trình không phát hiện sớm và vì sao 29 hồ sơ còn lại đang chờ. Không được gán nguyên nhân của 55 hồ sơ cho 29 hồ sơ kia.

**Điều không thể suy ra:** sáu trong tám người duyệt muốn lời nhắc không có nghĩa là lời nhắc sẽ giải quyết 75% hồ sơ chậm. Số người được phỏng vấn và số hồ sơ là hai mẫu khác nhau, có đơn vị khác nhau. Đề xuất tính năng cũng không phải bằng chứng về mức tác động.

### Tách hai nhánh điều tra

| Nhánh | Giả thuyết tiếp theo | Cách kiểm tra ban đầu | Kết quả gần cần quan sát |
|---|---|---|---|
| Hồ sơ chưa sẵn sàng vì thiếu gán mã | Bước kích hoạt chưa kiểm tra đầy đủ cấu hình phòng ban | Xem quy trình kích hoạt, xác minh điều kiện thiếu; thử bổ sung gán mã cho phạm vi đã thống nhất | Hồ sơ có vượt được bước kiểm tra mã không? |
| Hồ sơ đã sẵn sàng nhưng chưa có quyết định | Có thể chưa được thấy, thiếu người thay hoặc cần làm rõ thông tin | Đối chiếu từng hồ sơ với lịch sử xem và phỏng vấn về lần xử lý cụ thể | Thời gian từ sẵn sàng đến hành động có giảm sau can thiệp phù hợp không? |

Với dữ liệu ban đầu, có cơ sở để ưu tiên kiểm tra nhánh cấu hình, nhưng chưa đủ cơ sở để kết luận đây là vấn đề duy nhất hoặc để hứa giảm một tỷ lệ cụ thể của toàn bộ thời gian xử lý.

### Từ kết quả kiểm tra đến quyết định

Giả sử một kiểm tra tiếp theo cho thấy: sau khi bổ sung gán mã, các hồ sơ thử có thể qua bước kiểm tra; đồng thời việc rà soát quy trình xác nhận không có kiểm tra bắt buộc về gán mã trước kích hoạt. Khi đó, đội có bằng chứng mạnh hơn cho cơ chế ở nhánh này và có thể so sánh các phương án:

1. **Giảm thiệt hại trước mắt:** hỗ trợ rà soát cấu hình cho các doanh nghiệp đang bị ảnh hưởng.
2. **Ngăn tái diễn:** thêm điều kiện kiểm tra cấu hình vào quy trình kích hoạt, kèm thông tin dễ hiểu cho người quản trị.
3. **Phương án khác cho nhánh khác:** thử lời nhắc có mục tiêu nếu bằng chứng của nhóm hồ sơ đã sẵn sàng cho thấy việc chưa nhận biết thực sự là điểm nghẽn.

Đây không phải lựa chọn “sửa gốc hoặc không làm gì”. Một kế hoạch tốt có thể vừa khắc phục trước mắt, vừa ngăn tái diễn, nhưng phải nói rõ mỗi việc xử lý phần nào và bằng chứng nào hỗ trợ nó.

### Đầu ra hoàn chỉnh: phiếu quyết định và quy tắc nghiệm thu

Phiếu dưới đây là **sản phẩm phân tích mẫu từ dữ kiện ban đầu**, chưa coi kết quả kiểm tra tiếp theo là việc đã xảy ra. Các quy tắc và tiêu chí nghiệm thu là thiết kế đề xuất để đội thống nhất trước khi thử, không phải đặc tả của một sản phẩm có thật.

| Trường | Nội dung quyết định mẫu |
|---|---|
| Vấn đề | Một nhóm hồ sơ bị chặn ở bước mã ngân sách trước khi sẵn sàng duyệt; cần xác minh cơ chế thiếu gán mã và cách ngăn tái diễn |
| Phạm vi bằng chứng | 240 hồ sơ theo dõi đủ ngưỡng; 84 chậm, trong đó 55 ở bước kiểm tra mã và 29 đã sẵn sàng; tám người duyệt được phỏng vấn là mẫu riêng |
| Phân loại | 84 hồ sơ chậm là triệu chứng; thiếu gán mã đã được xác nhận ở nhánh 55 hồ sơ; thiếu kiểm tra khi kích hoạt vẫn là giả thuyết thượng nguồn; thông báo là một giải pháp |
| Kiểm tra tiếp theo | Người phụ trách triển khai đối chiếu cấu hình của 55 hồ sơ, rà điều kiện kích hoạt và thử bổ sung mã ở phạm vi được phép; chuyên viên phân tích ghi trạng thái trước và sau, cùng mọi thay đổi đồng thời |
| Cách giải thích cạnh tranh | Mã đã hợp lệ nhưng lỗi đồng bộ hoặc quyền truy cập khiến không dùng được; nếu có trường hợp như vậy, tách nhóm thay vì tiếp tục gán cho thiếu cấu hình |
| Quyết định hiện tại | Ưu tiên kiểm chứng nhánh cấu hình và hỗ trợ hồ sơ đang bị chặn; chưa cam kết xây thông báo diện rộng, chưa hứa mức giảm chậm |
| Quyết định sau kiểm tra | Nếu gán mã hợp lệ giúp qua đúng bước và rà soát xác nhận thiếu kiểm tra trước kích hoạt, thử quy tắc ngăn kích hoạt khi thiếu cấu hình; nếu không, xem lại giả thuyết quyền, đồng bộ và quy tắc kiểm tra |
| Đo và xem lại | Chuyên viên phân tích báo cáo tỷ lệ hồ sơ chặn ở bước mã trên tổng hồ sơ của nhóm thử, tỷ lệ vượt ngưỡng hai ngày và thời gian cấu hình; PM cùng vận hành xem lại khi nhóm thử đã được theo dõi đủ ngưỡng, trước quyết định mở rộng |

**Bảng quyết định cho quy tắc kiểm tra cấu hình đề xuất:** chỉ xét các phòng ban thuộc phạm vi kích hoạt, do người có quyền quản trị thực hiện.

| Điều kiện khi kiểm tra | Hành động của sản phẩm/quy trình | Kết luận được phép ghi |
|---|---|---|
| Có đủ gán mã hợp lệ và kiểm tra thành công | Cho phép tiếp tục kích hoạt; ghi kết quả kiểm tra | Đủ điều kiện về mã tại thời điểm kiểm tra, chưa bảo đảm mọi hồ sơ sẽ duyệt nhanh |
| Xác nhận thiếu hoặc có gán mã không hợp lệ | Chưa cho hoàn tất kích hoạt; chỉ rõ phòng ban cần sửa cho quản trị viên có quyền; cho kiểm tra lại | Có lỗi cấu hình cần xử lý |
| Không đọc được cấu hình hoặc kết quả kiểm tra không xác định | Giữ trạng thái chờ xác minh, giải thích không thể kiểm tra và cho thử lại hoặc chuyển hỗ trợ | Chưa biết cấu hình đúng hay sai; không gắn nhãn “thiếu mã” |
| Doanh nghiệp đã hoạt động và có hồ sơ bị chặn | Rà soát, khắc phục theo quyền và ghi lịch sử; không tự vô hiệu hóa toàn bộ doanh nghiệp | Biện pháp giảm thiệt hại cho hồ sơ hiện hữu, khác với ngăn tái diễn khi kích hoạt |

**Tiêu chí chấp nhận Given–When–Then cho lần thử quy tắc:**

1. **Given** một quản trị viên có quyền kiểm tra cấu hình và có phòng ban thiếu mã, **When** họ yêu cầu kích hoạt, **Then** chưa cho hoàn tất kích hoạt và nêu đúng phòng ban cần sửa. Không hiện dữ liệu phòng ban ngoài quyền của họ.
2. **Given** các gán mã thiếu đã được sửa hợp lệ, **When** quản trị viên kiểm tra lại thành công, **Then** cho tiếp tục kích hoạt và lưu kết quả mới; không giữ lỗi cũ như thể chưa khắc phục.
3. **Given** dịch vụ cấu hình không phản hồi, **When** chạy kiểm tra, **Then** trả trạng thái “chưa xác minh”, cho đường thử lại/hỗ trợ và không ghi kết luận thiếu mã. Không cho bỏ qua kiểm tra như thể đã thành công.

**Vì sao thiết kế như vậy:**

- **Tách hai nhánh trạng thái:** quy tắc cấu hình chỉ tác động nhánh trước khi sẵn sàng; nhánh 29 hồ sơ cần bằng chứng riêng để không đánh đồng nguyên nhân.
- **Dùng kết quả gần trước kết quả toàn luồng:** qua bước kiểm tra mã là dấu vết trực tiếp của cơ chế; tỷ lệ duyệt đúng hạn còn phụ thuộc các bước sau nên không dùng một chỉ số để tuyên bố giải quyết tất cả.
- **Chốt bằng chứng làm đổi quyết định:** nếu sửa gán mã vẫn không giúp qua bước, đội phải xem lại quyền hoặc đồng bộ, tránh tiếp tục đầu tư chỉ vì đã chọn giải pháp ban đầu.
- **Phân biệt sai cấu hình và chưa biết:** nhánh ngoại lệ dịch vụ không phản hồi có cách khôi phục riêng, ngăn lỗi hạ tầng bị ghi nhầm thành lỗi của quản trị viên. Thời gian cấu hình là chỉ số bảo vệ để phát hiện việc ngăn lỗi làm kích hoạt quá khó.

## 6. Từ phân tích nguyên nhân đến ưu tiên sản phẩm

Phát hiện một nguyên nhân không tự động làm giải pháp liên quan trở thành ưu tiên cao nhất. Cần đánh giá thêm:

- **Mức tác động:** người dùng bị gián đoạn ra sao, thiệt hại có nghiêm trọng hoặc khó đảo ngược không?
- **Phạm vi:** nhóm nào bị ảnh hưởng, tần suất bao nhiêu, có tập trung ở một cấu hình hay giai đoạn triển khai không?
- **Độ chắc chắn:** phần nào được quan sát trực tiếp, phần nào vẫn là giả thuyết?
- **Khả năng can thiệp:** đội có quyền thay đổi điều kiện đó không, cần phối hợp với ai?
- **Chi phí và rủi ro:** giải pháp có tạo thêm công việc, làm chậm nhóm khác hoặc phát sinh lỗi mới không?
- **Mục tiêu chiến lược:** can thiệp có hỗ trợ giá trị cốt lõi và nhóm người dùng mà sản phẩm đang phục vụ không?

Nếu nguyên nhân nằm ngoài quyền kiểm soát trực tiếp, vẫn có thể thiết kế biện pháp giảm tác động, cảnh báo sớm hoặc hỗ trợ phối hợp. Không nên thay một vấn đề có thể hành động bằng một phát biểu quá rộng như “văn hóa doanh nghiệp chưa tốt”.

### Đưa giả thuyết vào lộ trình theo kết quả

Thay vì chỉ ghi:

> Tháng tới: xây thông báo nhắc duyệt.

Có thể ghi:

> Giảm số hồ sơ bị chặn trước khi sẵn sàng duyệt ở nhóm doanh nghiệp mới triển khai. Trước hết kiểm tra giả thuyết cấu hình thiếu; chọn giữa thay đổi quy trình kích hoạt và hỗ trợ cấu hình dựa trên kết quả kiểm tra. Nhánh chờ người duyệt được điều tra riêng.

Điều này không có nghĩa lộ trình luôn phải mơ hồ. Khi đã chốt giải pháp, vẫn cần phạm vi, người phụ trách, kế hoạch ra mắt và tiêu chí chấp nhận rõ ràng. Điểm khác là cam kết tính năng được nối với cơ chế và kết quả cần thay đổi.

### Chọn số liệu sau khi triển khai

Một bộ chỉ số phù hợp cần theo dõi cả chuỗi:

| Vai trò | Ví dụ trong nhánh cấu hình | Cách tránh đọc sai |
|---|---|---|
| Chỉ số gần với cơ chế | Tỷ lệ doanh nghiệp được phát hiện thiếu gán mã trước kích hoạt | Có thể tăng lúc mới triển khai vì phát hiện tốt hơn, không nhất thiết vì chất lượng cấu hình xấu đi |
| Chỉ số hành vi hoặc tiến trình | Tỷ lệ hồ sơ bị chặn tại bước kiểm tra mã | Giữ cùng định nghĩa, đối tượng và cách ghi nhận trước và sau |
| Chỉ số kết quả | Tỷ lệ hồ sơ vượt hai ngày làm việc; thời gian từ gửi đến sẵn sàng duyệt | Phân đoạn để không che khuất nhóm còn chậm ở bước khác |
| Chỉ số bảo vệ | Thời gian quản trị viên hoàn tất cấu hình; số lần cần hỗ trợ | Tránh giảm lỗi gửi hồ sơ bằng cách khiến quá trình kích hoạt quá khó |

Nếu chỉ số gần cải thiện nhưng kết quả toàn luồng không đổi, hãy kiểm tra xem điểm nghẽn đã chuyển sang bước khác hay giả thuyết ban đầu chỉ giải thích một phần. Không chọn lại định nghĩa chỉ số sau khi xem kết quả để tạo cảm giác thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi “chưa có hướng dẫn bật lên” là nguyên nhân bỏ dở | Đã khóa vào phương án trước khi biết người dùng thiếu thông tin gì, ở bước nào; xây hướng dẫn vẫn có thể không xử lý thuật ngữ khó, lựa chọn không phù hợp hoặc công việc ít giá trị | Đổi “thiếu hướng dẫn” thành mô tả trở ngại quan sát được; quan sát một lần thao tác và thử cách cung cấp thông tin ngay tại bước đó trước khi chọn dạng giao diện |
| Thấy người hay xem hướng dẫn gặp nhiều lỗi rồi kết luận hướng dẫn gây lỗi | Người gặp khó khăn có thể chủ động tìm hướng dẫn nhiều hơn; nhầm tương quan với nhân quả khiến đội bỏ công cụ hỗ trợ đang cần | Xem trình tự lỗi và lần mở hướng dẫn, phân đoạn theo độ khó công việc và kiểm tra can thiệp trong điều kiện phù hợp; ghi rõ phần nhiễu chưa loại được |
| Dừng ở nhãn “người dùng không biết” rồi yêu cầu đào tạo | Không tách hiểu biết, quyền và dữ liệu; đào tạo không tạo được giá trị hợp lệ cho một trường bắt buộc, người dùng vẫn bị chặn | Hỏi họ không biết điều gì, kiểm tra thông tin có xuất hiện đúng lúc không, thử bằng đúng vai trò và dữ liệu của họ; thiếu quyền hoặc mã thì xử lý điều kiện đó thay vì chỉ viết tài liệu |
| Gán mọi ca bỏ dở cùng màn hình cho “giao diện khó dùng” | Cùng triệu chứng có thể do công việc, trạng thái, kinh nghiệm, quyền hoặc loại tài khoản khác nhau; giải pháp chung che mất nhóm vẫn bị lỗi | Tách nhóm theo trạng thái và điều kiện, ghi bằng chứng từng nhánh; chỉ mở rộng kết luận khi kiểm tra thấy cùng cơ chế, như tách 55 hồ sơ trước duyệt khỏi 29 hồ sơ đã sẵn sàng |
| Hỏi “tại sao” không có điểm dừng hoặc coi câu trả lời thứ năm là gốc | Đi quá xa tạo giải thích không kiểm chứng được, trì hoãn quyết định; dừng theo số lần hỏi lại có thể chốt một phỏng đoán | Tạm dừng khi có cơ chế cụ thể, bằng chứng phù hợp, phạm vi rõ và can thiệp khả thi; ghi giới hạn. Với rủi ro cao hoặc còn cách giải thích cạnh tranh quan trọng, tiếp tục kiểm tra trước thay đổi lớn |
| Chờ điều tra xong mới hỗ trợ hồ sơ đang bị chặn | Theo đuổi nguyên nhân mà bỏ nhu cầu giảm thiệt hại làm công việc tiếp tục đình trệ; ngược lại, hỗ trợ thủ công vô thời hạn che khuất lỗi tái diễn | Tách biện pháp tạm thời như xử lý theo quyền hoặc thông báo tình trạng khỏi phòng ngừa lâu dài; ghi người phụ trách, hạn áp dụng và mốc xem lại để tránh biến cách chữa cháy thành vận hành mặc định |

## Bài thực hành

Các bài độc lập, dữ kiện đều giả định; không cộng gộp các mẫu và không dùng số liệu của bài trước để điền chỗ trống của bài sau.

### Bài 1. Tách lớp thông tin trong phản hồi

**Đầu vào:** Một công cụ xếp lịch có 50 lượt đặt lịch được theo dõi đủ tới kết thúc phiên; 15 lượt không xác nhận thành công. Một nhân viên hỗ trợ nói: “Khách bỏ cuộc vì không đọc chữ, phải đổi nút xác nhận sang màu đỏ.” Chưa có quan sát hay dữ liệu về bước dừng.

**Đầu ra:** Lập bảng ba lớp gồm triệu chứng, giả thuyết nguyên nhân và giải pháp; tính tỷ lệ không xác nhận của mẫu; viết một câu vấn đề chưa khóa vào màu nút và một câu hỏi cần kiểm tra tiếp. Không suy ra nguyên nhân từ tỷ lệ.

### Bài 2. Từ “thêm nút lưu nháp” đến kiểm tra nguyên nhân

Tình huống sau là giả định độc lập với ví dụ đề nghị thanh toán, không cộng gộp số liệu của hai tình huống.

Một công cụ tạo báo giá nhận phản hồi:

> “Nhân viên mới không hoàn tất báo giá. Họ không biết nhập liệu nên cần thêm nút lưu nháp.”

Dữ kiện ban đầu:

- Trong một đợt kiểm tra đã kết thúc, 40 phiên tạo báo giá của nhóm nhân viên mới được theo dõi đầy đủ; 18 phiên chưa tạo được báo giá hoàn chỉnh.
- Trong 18 phiên chưa hoàn chỉnh, 12 phiên dừng tại trường mã khách hàng; sáu phiên dừng ở các bước khác.
- Quan sát sáu phiên trong nhóm dừng tại mã khách hàng cho thấy người dùng rời công cụ để hỏi bộ phận kinh doanh mã cần nhập.
- Một người quản lý đề xuất nút lưu nháp. Chưa có dữ liệu cho biết người dùng có bị mất phần đã nhập khi rời màn hình hay không.

Hãy trả lời:

1. Tách câu phản hồi thành triệu chứng, giả thuyết nguyên nhân và giải pháp.
2. Viết một phát biểu vấn đề không nhắc đến nút lưu nháp.
3. Nêu ít nhất hai giả thuyết giải thích việc dừng ở mã khách hàng.
4. Với mỗi giả thuyết, nêu dấu vết dự kiến và một cách kiểm tra có thể phân biệt nó với giả thuyết còn lại.
5. Nút lưu nháp có thể giúp điều gì? Dữ kiện nào còn thiếu để đánh giá phương án đó?

### Bài 3. Xử lý ngoại lệ làm yếu giả thuyết ban đầu

**Đầu vào:** Trong một công cụ tạo phiếu, 12 phiếu bị chặn tại bước chọn mã nhóm. Nhật ký cho biết cả 12 tài khoản có mã được gán hợp lệ trước lần gửi. Ở lần kiểm tra được phép, bốn tài khoản chỉ tiếp tục được sau khi quyền đọc danh mục được khôi phục; tám tài khoản còn lại vẫn bị chặn. Trong lần thử tám tài khoản này, dịch vụ danh mục không phản hồi nên chưa đọc được dữ liệu. Một quản lý kết luận: “Cứ tạo lại mã cho cả 12.”

**Đầu ra:** Viết bảng tách điều đã biết, suy luận và chưa biết cho hai nhóm; nêu kết luận cần bác bỏ hoặc hạ mức chắc chắn; chọn một kiểm tra tiếp theo cho tám tài khoản và một biện pháp tạm thời an toàn. Không coi “không đọc được” là “không tồn tại”.

### Bài 4. Thiết kế phiếu quyết định có thể nghiệm thu

**Đầu vào:** Một công cụ đặt lịch bảo trì ghi nhận 120 yêu cầu được theo dõi đủ qua ngưỡng phản hồi một ngày làm việc; 36 yêu cầu vượt ngưỡng. Trong 36 yêu cầu đó, 24 chưa được gán nhóm phụ trách, 12 đã được gán nhưng chưa có hành động. Sáu khách hàng đề nghị gửi tin nhắn nhắc; chưa có dữ liệu đọc tin. Nhóm vận hành muốn thử quy tắc bắt buộc gán nhóm trước khi chuyển yêu cầu vào hàng chờ; chưa có thử nghiệm.

**Đầu ra:** Tạo phiếu gồm vấn đề, phạm vi, hai giả thuyết phân biệt được, một kiểm tra cho mỗi giả thuyết, quyết định có điều kiện và người phụ trách theo vai trò. Bổ sung bảng quyết định ít nhất ba trạng thái (có nhóm, thiếu nhóm, không kiểm tra được), hai tiêu chí Given–When–Then, một chỉ số kết quả có mẫu số và một chỉ số bảo vệ. Chốt lúc xem lại trước mở rộng mà không bịa kết quả thử.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Bảng phân loại:

| Lớp | Nội dung | Mức bằng chứng |
|---|---|---|
| Triệu chứng | 15/50 lượt không xác nhận, tương đương 30% mẫu | Quan sát kết quả phiên, chưa biết bước dừng |
| Giả thuyết nguyên nhân | Khách không đọc chữ | Lời giải thích của hỗ trợ, chưa kiểm chứng |
| Giải pháp | Đổi nút xác nhận sang màu đỏ | Phương án được đề xuất, chưa có bằng chứng hiệu quả |

Phát biểu vấn đề: “Một nhóm khách chưa hoàn tất xác nhận khi đặt lịch; cần xác định họ dừng ở đâu và trở ngại gì khiến công việc không hoàn tất.” Câu hỏi tiếp: ở các lượt không xác nhận, khách đã tới bước xác nhận chưa? Câu hỏi này phân biệt lỗi trước bước với khó khăn tại nút, thay vì coi 30% là bằng chứng về màu sắc.

**Bài 2.** Năm phần trả lời cho tình huống báo giá:

**Câu 1:** “Không hoàn tất báo giá” là triệu chứng. “Không biết nhập liệu” là một cách giải thích chưa đủ cụ thể và chưa được kiểm chứng cho toàn nhóm. “Thêm nút lưu nháp” là giải pháp.

**Câu 2:** Một cách viết phù hợp là: “Một số nhân viên mới bị gián đoạn khi tạo báo giá vì phải tìm mã khách hàng bên ngoài công cụ; cần xác định dữ liệu có sẵn hay chưa và người dùng có thể tìm, hiểu và sử dụng nó hay không.” Trong câu này, hành vi đi hỏi bên ngoài được giới hạn ở phạm vi quan sát, không khẳng định tất cả 18 phiên đều có cùng nguyên nhân.

**Câu 3 và 4:** Hai giả thuyết khả dĩ:

- Mã đã tồn tại nhưng khó tìm hoặc không hiển thị cho vai trò nhân viên mới. Kiểm tra bằng một khách hàng cụ thể, đối chiếu quyền và quan sát người dùng tìm mã. Nếu cấp quyền hoặc chỉ vị trí đúng giúp họ tiếp tục, giả thuyết được củng cố trong phạm vi đó.
- Mã chưa được tạo ở thời điểm nhân viên bắt đầu báo giá. Đối chiếu thời điểm tạo mã và thời điểm tạo báo giá. Nếu mã chưa tồn tại, hướng dẫn tìm kiếm không thể tự giải quyết vấn đề; cần xem quy trình tạo dữ liệu hoặc cách cho phép tiếp tục an toàn.

Cũng có thể tồn tại vấn đề về thuật ngữ, nhưng cần kiểm tra riêng thay vì gộp tất cả thành “không biết nhập liệu”.

**Câu 5:** Lưu nháp có thể bảo toàn công việc và cho phép quay lại khi người dùng cần chờ thông tin. Nó không tự tạo mã khách hàng hay cấp quyền truy cập. Cần biết hiện tại dữ liệu có được lưu tự động không, khi quay lại người dùng mất gì, họ có quay lại hoàn tất không và thao tác lưu nháp có tạo thêm nhầm lẫn không. Chưa đủ dữ kiện để khẳng định nên xây hoặc nên bác bỏ tính năng này.

**Bài 3.** Bảng trạng thái bằng chứng:

| Nhóm | Điều đã biết | Suy luận có giới hạn | Điều chưa biết |
|---|---|---|---|
| Bốn tài khoản | Mã được gán hợp lệ trước lần gửi; tiếp tục được sau khôi phục quyền đọc | Giả thuyết quyền được củng cố trong nhóm thử | Còn thay đổi đồng thời nào và cơ chế này có đúng ở nhóm khác không |
| Tám tài khoản | Mã từng được gán hợp lệ, vẫn bị chặn; lần kiểm tra mới không đọc được dịch vụ | Chưa thể phân biệt lỗi quyền, dữ liệu hiện tại và lỗi dịch vụ | Quyền hiện tại, dữ liệu danh mục hiện tại, nguyên nhân dịch vụ không phản hồi |

Không đủ bằng chứng để “tạo lại mã cho cả 12”; cách đó không xử lý rõ quyền hoặc lỗi đọc và có thể gây dữ liệu trùng. Tiếp theo, khi dịch vụ đọc hoạt động, kiểm tra bằng đúng vai trò và một mã đã biết còn hiệu lực, đối chiếu nhật ký quyền và phản hồi tại bước chọn. Tạm thời giữ nguyên dữ liệu, cho người có quyền hỗ trợ đối chiếu qua quy trình hiện hữu và báo trạng thái chưa xác minh, không bỏ qua kiểm soát. Cần tách trạng thái chưa biết vì nếu không, đội sẽ sửa nhầm dữ liệu đang đúng.

**Bài 4.** Một phiếu đạt yêu cầu có thể ghi như sau:

| Thành phần | Đáp án mẫu |
|---|---|
| Vấn đề / phạm vi | 36/120 yêu cầu (30%) vượt ngưỡng; 24 chờ gán nhóm và 12 chờ hành động là hai nhánh, sáu đề nghị gửi tin nhắn chưa chỉ ra nhánh nào sẽ cải thiện |
| Giả thuyết 1 / kiểm tra | Quy trình nhận yêu cầu cho vào hàng chờ khi chưa có nhóm; vận hành rà tuyến và thử gán nhóm cho phạm vi được phép, quan sát yêu cầu có tới đúng nhóm và được hành động không |
| Giả thuyết 2 / kiểm tra | Ở nhánh đã gán, nhóm phụ trách chưa nhận biết yêu cầu; chuyên viên nghiên cứu đối chiếu thời điểm được giao, xem và hành động, hỏi về một yêu cầu cụ thể. Nếu đã thấy nhưng thiếu thông tin, chuyển sang kiểm tra thông tin thay vì thêm nhắc |
| Quyết định có điều kiện | Chỉ thử quy tắc gán nhóm nếu kiểm tra hỗ trợ nhánh 1; chưa áp dụng nhắc đại trà cho nhánh 2 khi thiếu bằng chứng. PM quyết định, vận hành thực hiện và chuyên viên phân tích đánh giá |
| Đo lường / xem lại | Tỷ lệ yêu cầu vượt một ngày làm việc trên toàn bộ yêu cầu của nhóm thử đã theo dõi đủ ngưỡng; chỉ số bảo vệ là thời gian hoàn tất gán nhóm. Xem lại sau khi mẫu thử đã theo dõi đủ ngưỡng và trước mở rộng; giữ cùng định nghĩa thời gian |

| Trạng thái | Quyết định mẫu |
|---|---|
| Có nhóm hợp lệ | Cho vào hàng chờ, ghi nhóm nhận |
| Thiếu nhóm | Giữ chờ phân công và nêu việc cần làm cho người có quyền, chưa đưa vào hàng chờ như đã có chủ xử lý |
| Không kiểm tra được | Ghi chưa xác minh, cho thử lại/chuyển hỗ trợ, không ghi “thiếu nhóm” hoặc tự coi là hợp lệ |

Hai tiêu chí: (1) **Given** yêu cầu chưa có nhóm và người phân công có quyền, **When** chuyển vào hàng chờ, **Then** giữ chờ phân công và nêu yêu cầu gán nhóm. (2) **Given** dữ liệu nhóm không đọc được, **When** kiểm tra, **Then** báo chưa xác minh và cho đường xử lý lại, không quy lỗi thiếu nhóm. Các quy tắc có nhánh riêng vì lỗi dữ liệu và lỗi đọc cần hành động khác nhau; chưa có kết quả thử nên không hứa giảm 24/36 số yêu cầu chậm.

</details>

## Câu hỏi tự kiểm tra

1. Một biểu hiện có thể vừa là triệu chứng vừa là nguyên nhân trung gian không? Cho ví dụ về hai cấp quan hệ.
2. Vì sao hỏi “tại sao” đủ năm lần không tự chứng minh đã tìm thấy nguyên nhân gốc?
3. Đề xuất tính năng của người dùng và bằng chứng về trở ngại thực tế khác nhau thế nào?
4. Nếu sửa cấu hình giúp qua bước kiểm tra nhưng thời gian toàn luồng không giảm, nên xem lại điều gì trước khi tuyên bố thất bại hoặc thành công?
5. Khi nguyên nhân nằm ngoài quyền can thiệp của đội, đội sản phẩm còn có thể quyết định những gì?
6. Vì sao cần chốt định nghĩa thời gian và theo dõi đủ ngưỡng trước khi so sánh tỷ lệ chậm?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Có. “Không chọn được mã” là triệu chứng của thiếu cấu hình, đồng thời có thể làm hồ sơ phải chờ. Nhãn phụ thuộc quan hệ và cấp phân tích, nên phải ghi rõ chuỗi cơ chế thay vì gắn một nhãn tuyệt đối.
2. Số lần hỏi chỉ giúp đào sâu; mỗi câu trả lời vẫn có thể là phỏng đoán. Cần bằng chứng, nhánh cạnh tranh và phép kiểm tra phù hợp; dừng ở cơ chế có thể hành động, không ở số thứ tự câu hỏi.
3. Đề xuất nói một cách can thiệp mà người dùng mong muốn; bằng chứng trở ngại ghi họ đang làm gì, bị chặn ở đâu và chịu tác động gì. Nên giữ đề xuất như ứng viên và kiểm tra lần sử dụng thực tế, không quy đổi số người thích thành mức hiệu quả.
4. Kiểm tra từng đoạn và nhóm trạng thái: cơ chế cấu hình có thể đã cải thiện trong phạm vi thử nhưng nút thắt còn ở người duyệt hoặc bước khác. Đối chiếu cùng mẫu, thời gian theo dõi và thay đổi đồng thời để tránh vừa phủ nhận cải thiện cục bộ vừa tuyên bố giải quyết toàn bộ.
5. Có thể giảm thiệt hại tạm thời, cảnh báo sớm, hỗ trợ phối hợp hoặc chọn phạm vi khác có thể can thiệp. Ghi chủ sở hữu và lúc xem lại vì không sửa được điều kiện gốc không đồng nghĩa phải bỏ mặc người dùng hay hứa điều ngoài quyền.
6. Đổi điểm bắt đầu, ngày làm việc hoặc thời gian chờ bổ sung làm thay đổi mẫu sự kiện đang đo. Hồ sơ chưa đủ tuổi quan sát có thể chưa vượt ngưỡng dù sau đó sẽ chậm; phải giữ cùng định nghĩa và mức theo dõi để so sánh có ý nghĩa.

</details>

## Mẫu ghi nhận dùng trong công việc

Có thể dùng mẫu ngắn sau trong một cuộc trao đổi hoặc tài liệu khám phá sản phẩm:

```text
Triệu chứng quan sát được:
- Ai, trong hoàn cảnh nào, đang không đạt kết quả gì?
- Nguồn, thời điểm và phạm vi của bằng chứng là gì?

Phát biểu vấn đề:
- Mô tả trở ngại và tác động, chưa khóa vào tính năng.

Giả thuyết nguyên nhân:
- Cơ chế nào có thể tạo ra hiện tượng?
- Cách giải thích cạnh tranh quan trọng nhất là gì?

Trạng thái bằng chứng:
- Điều đã quan sát:
- Điều đang suy luận:
- Điều chưa biết hoặc có thể bác bỏ giả thuyết:

Kiểm tra tiếp theo:
- Kiểm tra nào phân biệt được các giả thuyết?
- Kết quả nào khiến đội thay đổi quyết định?

Can thiệp và đo lường:
- Biện pháp tạm thời nếu cần:
- Các phương án xử lý cơ chế:
- Chỉ số kết quả và chỉ số bảo vệ:
- Người phụ trách và mốc xem lại:
```

Không cần hoàn thành mọi ô trước khi hành động nhỏ và có thể hoàn tác. Nhưng với thay đổi tốn kém, khó đảo ngược hoặc ảnh hưởng rộng, những khoảng trống phải được nhìn thấy thay vì được che bằng một yêu cầu tính năng có vẻ rõ ràng.

## Checklist nghiệm thu

- [ ] Phát biểu vấn đề chỉ rõ nhóm người dùng, hoàn cảnh, công việc và tác động; không dùng tên tính năng thay cho trở ngại.
- [ ] Mỗi phát biểu được tách thành quan sát, giả thuyết hoặc giải pháp; phần chưa kiểm chứng được đánh dấu rõ.
- [ ] Bằng chứng ghi đúng đơn vị, mẫu, thời điểm và giới hạn; không trộn số người phỏng vấn với số hồ sơ.
- [ ] Cách đo có điểm bắt đầu/kết thúc và ngưỡng thống nhất; các hồ sơ trong tỷ lệ chậm đã được theo dõi đủ ngưỡng.
- [ ] Luồng trạng thái chỉ ra nơi bị chặn và phân biệt nhóm chưa sẵn sàng với nhóm đang chờ hành động.
- [ ] Mỗi giả thuyết ưu tiên có dấu vết dự kiến, cách giải thích cạnh tranh và một kiểm tra có thể làm đổi quyết định.
- [ ] Kết luận nguyên nhân được giới hạn vào nhóm có bằng chứng; thay đổi đồng thời và nhiễu còn lại được ghi rõ.
- [ ] Quy tắc xử lý tách cấu hình sai, dữ liệu thiếu và không kiểm tra được; có nhánh thử lại/hỗ trợ mà không bỏ qua kiểm soát.
- [ ] Biện pháp tạm thời và phòng ngừa tái diễn có phạm vi, vai trò phụ trách và mốc xem lại riêng.
- [ ] Kế hoạch đánh giá có chỉ số gần cơ chế, kết quả toàn luồng và chỉ số bảo vệ; không đổi định nghĩa sau khi xem kết quả.
- [ ] Việc truy cập và chia sẻ cấu hình theo đúng quyền cần thiết; không đưa dữ liệu ngoài phạm vi được phép vào phiếu phân tích.

## Ghi nhớ

**Ghi nhớ:** triệu chứng cho biết có điều cần chú ý; giả thuyết nguyên nhân giải thích cơ chế có thể đứng sau; giải pháp là lựa chọn để can thiệp. Quản lý sản phẩm tốt không chọn giữa “nghe người dùng” và “phân tích dữ liệu”, mà nối phản hồi, hành vi và bằng chứng thành một quyết định có thể kiểm tra và điều chỉnh.

## Tài liệu tham khảo

- [ASQ — What is Root Cause Analysis?](https://asq.org/quality-resources/root-cause-analysis): Tra cứu khái niệm, vai trò và các hướng phân tích nguyên nhân để tách điều kiện gây vấn đề khỏi biểu hiện.
- [ASQ — Five Whys and Five Hows](https://asq.org/quality-resources/five-whys): Tra cứu kỹ thuật hỏi sâu nguyên nhân và chuyển từ phân tích sang hành động; dùng cùng bằng chứng, không coi số lần hỏi là xác nhận nhân quả.
- [GOV.UK Service Manual — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs): Tra cứu cách tìm nhu cầu từ công việc và trải nghiệm thực tế, thay vì đồng nhất nhu cầu với tính năng được yêu cầu.
- [GOV.UK Service Manual — Plan user research for your service](https://www.gov.uk/service-manual/user-research/plan-user-research-for-your-service): Tra cứu cách ưu tiên câu hỏi nghiên cứu và lập kế hoạch thu thập bằng chứng để giảm điều chưa biết trước quyết định sản phẩm.
