# Dùng smoke test hoặc fake door với cơ chế minh bạch phù hợp

> **Trọng tâm bài học:** Thiết kế smoke test hoặc fake door để đo mức quan tâm tới một đề xuất chưa được cung cấp mà không khiến người dùng tưởng tính năng đã hoạt động. **Nguyên tắc cốt lõi:** Nêu đúng lời hứa trước hành động, bảo vệ công việc hiện có và chỉ ra quyết định tương xứng với bằng chứng thu được.

## Mục tiêu học tập

- Phân biệt tín hiệu của smoke test, fake door, kiểm thử khả dụng và hành vi mua thật.
- Thiết kế thông điệp trước nhấp, sau nhấp và lựa chọn nhận tin với kỳ vọng minh bạch.
- Tính ba tỷ lệ trong phễu bằng tử số, mẫu số và đơn vị phân tích nhất quán.
- Xác định ngưỡng học tiếp, điều kiện chưa kết luận và điều kiện dừng bảo vệ người dùng.
- Lập bản thiết kế thử nghiệm và kết luận có giới hạn thay vì suy từ cú nhấp ra nhu cầu thị trường.

Một nhóm sản phẩm có thể dành nhiều tuần xây tính năng rồi mới biết người dùng không cần nó. Smoke test và fake door giúp thu được tín hiệu hành vi trước khi đầu tư lớn. Tuy nhiên, một cú nhấp không phải đơn đặt hàng, và nhu cầu học hỏi của nhóm không cho phép làm người dùng hiểu sai về thứ đang tồn tại.

Trong quản lý sản phẩm, giá trị của hai cách thử này nằm ở việc giảm một sự không chắc chắn cụ thể để chọn bước tiếp theo: tiếp tục khám phá vấn đề, thử giải pháp bằng nguyên mẫu, kiểm chứng giá, hay dừng ý tưởng. Chúng không phải công cụ tạo con số đẹp để hợp thức hóa một lộ trình đã quyết định sẵn.

## 1. Hiểu đúng tín hiệu mà mỗi cách thử tạo ra

### Smoke test: kiểm tra phản ứng trước khi xây đầy đủ

Smoke test trong khám phá sản phẩm là một phép thử gọn, đưa một đề xuất giá trị tới đúng nhóm người dùng và quan sát một hành động đã xác định trước. Nhóm chưa cần có toàn bộ sản phẩm hay năng lực phục vụ thật, nhưng phải mô tả trung thực giai đoạn hiện tại.

Ví dụ: một trang giới thiệu dịch vụ xuất báo cáo tự động, ghi rõ đang nghiên cứu phát triển, kèm lời mời đăng ký nhận tin khi mở thử nghiệm. Nhóm đo xem người có vấn đề mục tiêu có dành sự chú ý, để lại liên hệ hoặc đồng ý trao đổi hay không. Đây là smoke test về mức quan tâm tới đề xuất, không phải bằng chứng dịch vụ hoạt động tốt.

Trong bài này, “smoke test” mang nghĩa thử nhu cầu sản phẩm, không phải kiểm thử khói trong kỹ thuật phần mềm.

### Fake door: đặt một lối vào tới khả năng chưa được cung cấp

Fake door là một dạng thử hành vi: người dùng gặp điểm vào của tính năng hoặc dịch vụ chưa sẵn sàng, chẳng hạn một mục trong giao diện hay nút trên trang giới thiệu. Khi họ chọn điểm vào đó, sản phẩm giải thích tình trạng hiện tại thay vì giả vờ đã hoàn thành yêu cầu.

Ví dụ: trong ứng dụng quản lý cửa hàng xuất hiện mục “Gửi báo cáo tự động · Đang khảo sát”. Khi chọn, người dùng thấy thông báo rằng tính năng chưa có, không có báo cáo hay lịch gửi nào được tạo, và họ có thể chọn nhận tin hoặc quay lại cách xuất báo cáo đang hoạt động.

Hai tên gọi có thể được các nhóm sử dụng khác nhau. Điều quan trọng là mô tả chính xác người dùng thấy gì, làm gì, và nhóm thực sự giao được gì. Một landing page có thể là smoke test mà không có fake door; một fake door có thể là một bước trong smoke test lớn hơn.

| Khía cạnh | Smoke test bằng trang giới thiệu | Fake door trong sản phẩm |
|---|---|---|
| Điểm tiếp xúc thường gặp | Quảng cáo, trang đích, thư mời nghiên cứu được phép gửi | Menu, thẻ tính năng, điểm vào trong luồng |
| Tín hiệu trực tiếp | Phản ứng với đề xuất và lời kêu gọi hành động | Mức quan tâm tại một ngữ cảnh sử dụng cụ thể |
| Điều có thể chưa tồn tại | Sản phẩm, dịch vụ hoặc một phần giải pháp | Tính năng phía sau điểm vào |
| Rủi ro nổi bật | Thông điệp gây hiểu nhầm; nguồn truy cập không phù hợp | Mất niềm tin; làm gián đoạn công việc đang làm |
| Giới hạn cần nhớ | Quan tâm qua trang đích chưa phải sử dụng hay trả tiền | Nhấp vì tò mò hoặc vị trí nổi bật chưa phải nhu cầu bền vững |

### Đừng nhảy quá xa trên thang bằng chứng

Một chuỗi tín hiệu có thể mạnh dần như sau, nhưng không tự động chứng minh được bước kế tiếp:

- Nhìn thấy thông điệp: có cơ hội tiếp xúc, chưa biết có đọc hay hiểu không.
- Nhấp để tìm hiểu: chấp nhận bỏ một chút chú ý, chưa chắc có vấn đề cần giải quyết.
- Tự nguyện đăng ký nhận tin: chấp nhận một chi phí nhỏ về thời gian và thông tin liên hệ.
- Mô tả được vấn đề gần đây trong phỏng vấn: có thêm bằng chứng về hoàn cảnh và mức độ đau.
- Dùng nguyên mẫu hoặc thử dịch vụ thủ công: quan sát được khả năng giải quyết công việc.
- Dùng lặp lại và trả tiền trong điều kiện thật: cần một thử nghiệm khác, có năng lực thực hiện và điều kiện rõ ràng.

Đừng gọi một người nhấp là “khách hàng”, gọi đăng ký quan tâm là “doanh thu”, hoặc lấy tỷ lệ trên trang đích để suy thẳng thành tỷ lệ duy trì sử dụng.

## 2. Chọn câu hỏi đúng trước khi chọn công cụ

Bắt đầu từ quyết định mà nhóm cần đưa ra, rồi viết giả thuyết có thể bị bác bỏ. Câu “người dùng thích tự động hóa” quá rộng. Một giả thuyết tốt nêu ai, trong tình huống nào, phản ứng gì, trước thông điệp và chi phí nào.

Ví dụ giả định:

> Với chủ cửa hàng thường tổng hợp doanh số cuối tuần, khả năng lên lịch nhận báo cáo sẽ đủ đáng quan tâm để họ chọn tìm hiểu ngay trong màn hình báo cáo. Nếu tín hiệu quan tâm và phản hồi sau khi được giải thích đều đạt ngưỡng đã thống nhất, nhóm sẽ đầu tư vào nguyên mẫu cấu hình lịch gửi, chưa xây hệ thống gửi báo cáo thật.

Tách ít nhất ba lớp bất định:

1. **Vấn đề:** công việc tổng hợp báo cáo có thật, đủ thường xuyên và tốn công không?
2. **Đề xuất:** thông điệp “lên lịch nhận báo cáo” có gợi được giá trị phù hợp không?
3. **Giải pháp:** cách cấu hình lịch, định dạng, độ tin cậy và chi phí có đáp ứng nhu cầu không?

Fake door chủ yếu quan sát phản ứng ở lớp thứ hai trong một ngữ cảnh. Nếu chưa hiểu lớp thứ nhất, một tỷ lệ nhấp thấp có thể chỉ cho biết cách diễn đạt chưa đúng; tỷ lệ nhấp cao cũng có thể xuất phát từ tò mò. Nó không thay thế nghiên cứu vấn đề hoặc kiểm thử khả dụng.

### Khi nên dùng

- Giả thuyết quan trọng nhưng chi phí xây đầy đủ cao hơn đáng kể chi phí thử.
- Có thể đưa đề xuất tới nhóm mục tiêu mà không phá công việc chính của họ.
- Có một hành động nhỏ, tự nguyện và đo được, phù hợp với câu hỏi cần học.
- Nhóm có thể giải thích ngay trạng thái chưa sẵn sàng và cung cấp đường thoát rõ ràng.
- Kết quả sẽ dẫn tới một quyết định thật, kể cả quyết định bỏ ý tưởng.

### Khi nên chọn cách khác hoặc không chạy

Không dùng fake door ở nơi người dùng có thể dựa vào nó để được cấp cứu, bảo vệ tài sản, bảo mật tài khoản, hoàn tất giao dịch bắt buộc hoặc thực hiện một nghĩa vụ có hạn chót. Một thông báo “chưa có” sau cú nhấp không bù được hậu quả của việc trông đợi sai. Dùng phỏng vấn, nguyên mẫu trong buổi nghiên cứu có giải thích, hoặc mô phỏng tách khỏi vận hành thật.

Cũng không dùng nếu điểm vào sẽ chặn nhiệm vụ đang làm, người dùng đã được cam kết tính năng tồn tại, hoặc nhóm không có cách nhận biết và xử lý sự hiểu nhầm. Nếu câu hỏi là “người dùng có thao tác thành công không?”, hãy kiểm thử khả dụng. Nếu câu hỏi là “hệ thống có chạy ổn không?”, cần kiểm chứng kỹ thuật, không phải nút giả.

## 3. Thiết kế minh bạch như một phần của phép thử

Minh bạch không phải một đoạn miễn trừ đặt ở cuối trang. Đó là khả năng để người dùng hiểu đúng điều gì đang được thử, điều gì chưa có, điều gì sẽ xảy ra sau hành động của họ, và họ có quyền lựa chọn nào.

### Ba thời điểm phải chủ động kiểm soát kỳ vọng

**Trước điểm nhấp:** thông điệp không được khẳng định sai rằng khả năng đã hoạt động. Với tính năng chưa có, nên đặt nhãn gần điểm vào như “Đang khảo sát”, “Ý tưởng đang nghiên cứu” hoặc “Nhận tin mở thử nghiệm”. Nếu người dùng dễ hiểu đây là công cụ dùng ngay, cần nói rõ hơn ngay tại đây, không trông cậy vào một dòng chữ khó thấy.

**Ngay sau điểm nhấp:** xác nhận tính năng chưa sẵn sàng; nói rõ hành động vừa rồi chưa tạo ra thay đổi thực tế nào. Không hiển thị vòng quay chờ giả, lỗi giả, thông báo thành công giả hoặc ngày ra mắt chưa được cam kết.

**Trước khi thu thông tin hay cam kết thêm:** giải thích mục đích lấy thông tin, việc nhận liên hệ có tự nguyện không, và cách rút lại lựa chọn. Không đánh dấu sẵn ô đồng ý tiếp thị; không gộp nhận tin sản phẩm với nhiều loại liên hệ không liên quan.

Mức minh bạch tăng lên có thể làm tỷ lệ nhấp thấp hơn một lời hứa hấp dẫn nhưng sai. Đó là sự thay đổi đối tượng được đo: quan tâm tới một ý tưởng đang nghiên cứu thay vì tưởng rằng được dùng ngay. Không che giấu sự thật để tăng con số rồi diễn giải như hai điều kiện này tương đương.

### Mẫu thông điệp cho một cửa thử ít rủi ro

Ví dụ sau hoàn toàn giả định, không phải thông báo của một sản phẩm đang hoạt động.

**Điểm vào trong màn hình báo cáo**

> **Báo cáo theo lịch · Đang khảo sát**  
> Bạn muốn nhận báo cáo định kỳ thay vì xuất thủ công? Tính năng chưa khả dụng.  
> Nút: **Tìm hiểu ý tưởng**

**Màn hình sau khi chọn**

> **Báo cáo theo lịch chưa sẵn sàng**  
> Chúng tôi đang tìm hiểu nhu cầu trước khi quyết định phát triển. Thao tác vừa rồi chưa tạo lịch gửi hay gửi báo cáo nào. Hiện chưa có ngày mở thử nghiệm được xác nhận.  
> Bạn có thể tiếp tục xuất báo cáo theo cách hiện tại.
>
> Nút chính: **Quay lại báo cáo**  
> Lựa chọn phụ, không bắt buộc: **Nhận tin nếu mở thử nghiệm**

**Nếu người dùng chọn nhận tin**

> Để lại email nếu bạn muốn được thông báo khi có đợt thử nghiệm phù hợp. Việc này không bảo đảm có suất tham gia hoặc thời điểm ra mắt. Email chỉ dùng cho thông báo về đợt thử nghiệm này; bạn có thể hủy theo cách được ghi trong thông báo. Không đăng ký cũng không ảnh hưởng tài khoản hiện tại. Trong đợt khảo sát v1 này, thời điểm đóng khảo sát hiển thị cùng biểu mẫu; chúng tôi xóa liên hệ chậm nhất 30 ngày sau thời điểm đó. Bạn có thể hủy tại mục “Lựa chọn nghiên cứu” trong cài đặt tài khoản hoặc qua liên kết hủy nhận tin trong mỗi email.

Nếu muốn mời trao đổi, bổ sung một lựa chọn riêng, không đánh dấu sẵn: “Tôi đồng ý được mời trao đổi về ý tưởng báo cáo theo lịch”. Lựa chọn này nêu rõ cách hủy và hạn giữ liên hệ; không chọn vẫn nhận được thông báo thử nghiệm nếu đã chọn nhận tin. Người chỉ đăng ký nhận tin không được tự động đưa vào danh sách mời nghiên cứu.

Thông điệp chỉ có ý nghĩa khi hệ thống thực hiện đúng: không tạo lịch ngầm, không tự gửi thêm thư ngoài lựa chọn, và thật sự có cách hủy. Nếu chưa vận hành được lựa chọn nhận tin, bỏ lựa chọn đó và chỉ đo hành vi tìm hiểu cùng phản hồi tự nguyện không cần liên hệ.

### Điều không nên thu hoặc giả lập

- Không yêu cầu số thẻ, mật khẩu, giấy tờ định danh hoặc dữ liệu nhạy cảm chỉ để đo mức quan tâm.
- Không tạo giỏ hàng có vẻ đã đặt thành công, biên nhận giả, tiền giữ chỗ hoặc yêu cầu thanh toán khi nhóm chỉ định thử một cánh cửa ý tưởng.
- Không dựng bằng chứng xã hội, lượng người mua, đếm ngược hay lời mời khan hiếm giả.
- Không bắt người dùng hoàn thành biểu mẫu dài rồi mới cho biết tính năng không có.
- Không dùng lựa chọn “không” gây xấu hổ, nút thoát khó thấy hoặc tự động đưa người dùng vào danh sách tiếp thị.

Nếu cần thử phản ứng với mức giá, có thể nêu **giá dự kiến giả định** cùng tình trạng đang nghiên cứu, không nhận thanh toán. Sự đồng ý tìm hiểu ở mức giá đó vẫn chỉ là tín hiệu quan tâm dưới thông điệp giá, không chứng minh người dùng sẽ trả tiền. Bán trước hay đặt cọc là một thiết kế khác có nghĩa vụ thực hiện, hoàn tiền và hỗ trợ; không được âm thầm đưa vào một fake door đơn giản.

## 4. Viết bản thiết kế thử nghiệm trước khi mở cửa

Một bản thiết kế ngắn nên đủ để người không tham gia soạn vẫn biết phải chạy và dừng thế nào.

| Nội dung cần chốt | Ví dụ giả định cho báo cáo theo lịch |
|---|---|
| Quyết định sau phép thử | Có đầu tư vào nguyên mẫu cấu hình lịch gửi hay không |
| Nhóm mục tiêu | Chủ cửa hàng đã dùng báo cáo trong thời gian gần đây, theo tiêu chí được chốt trước |
| Giả thuyết | Đề xuất giúp bớt công xuất báo cáo định kỳ sẽ tạo quan tâm có chủ đích |
| Điểm tiếp xúc | Thẻ ý tưởng trong màn hình báo cáo, không che nút xuất hiện có |
| Tính năng thật phía sau | Chỉ có màn hình giải thích và lựa chọn nhận tin, chưa có bộ lập lịch |
| Lời hứa được phép | Đang nghiên cứu, chưa có ngày ra mắt; không hứa chắc sẽ xây |
| Chỉ số chính | Người nhấp tìm hiểu / người đủ điều kiện đã thấy thẻ |
| Tín hiệu bổ trợ | Người tự nguyện nhận tin; lý do quan tâm và tình huống gần đây |
| Chỉ số bảo vệ | Hiểu nhầm, khiếu nại, lỗi trang, ảnh hưởng đến hoàn tất xuất báo cáo |
| Thời gian và lượng quan sát | Cửa sổ quan sát và mức tối thiểu được thống nhất trước |
| Ngưỡng quyết định | Điều kiện chuyển sang nguyên mẫu, tiếp tục tìm hiểu, hoặc dừng |
| Chủ sở hữu và ngắt thử | Một người chịu trách nhiệm, có cách tắt và khôi phục giao diện |
| Xử lý dữ liệu | Dữ liệu tối thiểu, quyền truy cập, thời hạn giữ và cách xóa |

### Chọn ngưỡng vì quyết định, không vì con số tròn

Ngưỡng không phải “chuẩn ngành” dùng cho mọi sản phẩm. Nó phụ thuộc chi phí của bước kế tiếp, tần suất công việc, quy mô thị trường khả dụng, vị trí hiển thị và mức cam kết mà nút yêu cầu. Nhấp một nút miễn phí không thể dùng chung ngưỡng với dành ba mươi phút tham gia nghiên cứu.

Trước khi chạy, nhóm cần thống nhất:

- Mức tín hiệu nào đủ đáng để bỏ thêm công vào **bước học tiếp theo**?
- Một lượng quan tâm như vậy trong nhóm mục tiêu có đáng giá với bài toán kinh doanh không?
- Nếu kết quả nằm sát ngưỡng hoặc mẫu quá nhỏ, sẽ ghi nhận “chưa kết luận” thay vì đổi tiêu chí thế nào?
- Dù chỉ số chính cao, điều kiện gây hại hoặc hiểu nhầm nào buộc dừng?

Có thể làm ước lượng cỡ mẫu và độ bất định trước khi chạy khi cần kết luận định lượng. Không mặc định “100 người là đủ” hay “đạt 10% là chứng minh có nhu cầu”. Với nghiên cứu thăm dò nhỏ, hãy nói rõ kết quả chỉ dùng định hướng và cần kiểm chứng tiếp.

### Hạn chế nhiễu ở thiết kế

Giữ nhất quán nội dung, vị trí, điều kiện hiển thị và định nghĩa sự kiện trong một lần thử. Nếu đổi thông điệp giữa chừng, đánh dấu một phiên bản mới và không gộp số liệu như chưa có gì thay đổi. Không chọn riêng ngày có kết quả tốt rồi kết thúc sớm.

Một fake door chỉ có một phiên bản không cho phép kết luận nó tốt hơn một cách trình bày khác. Muốn so sánh hai thông điệp, cần thiết kế phân nhóm phù hợp, giữ đơn vị phân nhóm ổn định và tránh để một người tiếp xúc lẫn hai phiên bản. Nếu người dùng cùng tổ chức ảnh hưởng lẫn nhau, cân nhắc phân nhóm và phân tích theo tổ chức, không xem mọi lượt xem là độc lập.

## 5. Đo đúng phễu và bảo vệ trải nghiệm

### Định nghĩa sự kiện bằng ý nghĩa, không chỉ bằng tên

Một phễu minh họa:

```mermaid
flowchart TD
    A["Người đủ điều kiện thấy điểm vào"] --> B["Chủ động chọn tìm hiểu"]
    B --> C{"Thông báo chưa sẵn sàng hiển thị?"}
    C -->|Có| D["Giải thích chưa tạo lịch hay gửi báo cáo"]
    C -->|Không| E["Tắt thử và khôi phục luồng hiện có"]
    D --> F["Quay lại công việc hiện có"]
    D --> G["Tự nguyện chọn nhận tin"]
    G --> H["Chỉ lưu liên hệ khi gửi lựa chọn thành công"]
    H --> I["Mời trao đổi nếu có đồng ý riêng"]
```

Bước “thấy thông báo” rất quan trọng. Nếu cú nhấp được ghi nhận nhưng trang giải thích lỗi hoặc không tải được, trải nghiệm không còn đúng thiết kế minh bạch. Cần phát hiện và tắt thử, không chỉ sửa báo cáo số liệu.

| Sự kiện | Khi nào ghi nhận | Lưu ý |
|---|---|---|
| `idea_exposed` | Điểm vào thực sự hiển thị theo quy tắc đã định cho người đủ điều kiện | Không đồng nhất tải trang với nhìn thấy thẻ nằm ngoài vùng hiển thị |
| `idea_opened` | Người dùng chủ động chọn điểm vào | Tách mở lại khỏi người mở lần đầu |
| `unavailable_notice_shown` | Thông báo chưa sẵn sàng hiển thị thành công | Có thể đo hiển thị, không khẳng định người dùng đã đọc hiểu |
| `notify_opt_in` | Người dùng tự nguyện gửi lựa chọn nhận tin thành công | Không ghi nhận chỉ vì đã mở biểu mẫu |
| `returned_to_report` | Người dùng quay về màn hình công việc | Không đồng nghĩa công việc đã hoàn tất |
| `existing_export_completed` | Luồng xuất báo cáo hiện có hoàn tất theo định nghĩa đang dùng | Dùng theo dõi tác động không mong muốn |

Ghi phiên bản thông điệp và điều kiện thử để diễn giải được kết quả. Có thể dùng định danh giả danh để chống đếm trùng khi phù hợp; tránh lưu email, nội dung báo cáo hoặc dữ liệu kinh doanh trong nhật ký sự kiện nếu không cần. Danh sách liên hệ nên được tách khỏi số liệu phân tích, giới hạn truy cập và giữ trong thời hạn đã xác định cho mục đích thử.

### Công thức với mẫu số rõ ràng

Giả sử đơn vị phân tích là người dùng duy nhất trong một cửa sổ quan sát:

```text
Tỷ lệ mở ý tưởng
= Số người đủ điều kiện đã mở / Số người đủ điều kiện đã thấy điểm vào

Tỷ lệ nhận tin sau mở
= Số người tự nguyện nhận tin / Số người đã mở

Tỷ lệ nhận tin trên tiếp xúc
= Số người tự nguyện nhận tin / Số người đã thấy điểm vào
```

Luôn báo cả tử số, mẫu số và tỷ lệ. “25% đăng ký” có thể là 1 trong 4 hoặc 1.000 trong 4.000; ý nghĩa quyết định khác nhau. Không lấy số lần nhấp chia cho số người rồi gọi đó là tỷ lệ người quan tâm. Không bỏ người đã thấy nhưng không hành động khỏi mẫu số chỉ vì họ không vào phễu sâu.

Loại bot, tài khoản nội bộ và sự kiện lặp theo quy tắc đã đặt trước. Nếu không nhận biết được một người qua nhiều thiết bị, nêu giới hạn đó. Với kênh truy cập mới, kiểm tra xem người tới có thuộc nhóm mục tiêu hay chỉ bị thu hút bởi một ưu đãi không liên quan.

### Chỉ số bảo vệ và quy tắc dừng

Tỷ lệ nhấp cao không được bù trừ cho sự hiểu nhầm nghiêm trọng. Phân công người theo dõi phản hồi và lỗi trong lúc chạy, không chờ tổng kết mới biết người dùng tưởng đã đăng ký một dịch vụ thật.

Một quy tắc dừng có thể là: tắt ngay nếu có trường hợp người dùng dựa vào tính năng chưa tồn tại để hoàn thành công việc quan trọng; nếu thông báo giải thích không hiển thị đáng tin cậy; hoặc nếu phép thử cản trở luồng hiện có. Với hiểu nhầm nhẹ, nhóm vẫn cần điều tra và sửa thông điệp trước khi mở lại. Sau khi sửa, ghi nhận thành phiên bản thử mới.

Nếu muốn xác định tác động lên tỷ lệ hoàn tất xuất báo cáo, nên có nhóm đối chứng phù hợp. So với tuần trước có thể hữu ích để phát hiện bất thường nhưng không đủ quy trách nhiệm nhân quả vì người dùng, mùa vụ và tải hệ thống có thể đã đổi.

## 6. Sản phẩm mẫu: fake door báo cáo theo lịch

Tất cả dữ kiện dưới đây là giả định phục vụ học tập, không phải kết quả hay chuẩn tham chiếu thực tế.

### Hồ sơ thử nghiệm đã điền và tiêu chí nghiệm thu

Đây là một kịch bản đầu-cuối: chốt thiết kế, kiểm tra hành vi giao diện, chạy trong cửa sổ đã định, đọc số liệu rồi đóng thử. Nhóm đã nghiên cứu công việc tổng hợp báo cáo; lần này chỉ kiểm tra mức quan tâm tới đề xuất lên lịch, không kiểm tra việc gửi thật.

| Trường trong hồ sơ | Nội dung được chốt trước khi chạy |
|---|---|
| Quyết định được cấp bằng chứng | Có dành một vòng nghiên cứu cho nguyên mẫu cấu hình lịch hay không; không duyệt xây bộ gửi báo cáo |
| Đối tượng và đơn vị phân tích | Tài khoản chủ cửa hàng đã hoàn tất ít nhất hai lần xuất báo cáo trong 30 ngày trước khi thử; mỗi tài khoản được tính một người dùng duy nhất trong phân tích này |
| Phạm vi hiển thị | Một thẻ trong màn hình báo cáo, dùng nguyên văn thông điệp ở mục 3, không thay nút xuất thủ công; loại tài khoản nội bộ và bot theo quy tắc có sẵn |
| Phiên bản và thời hạn | Phiên bản v1; bảy ngày đã chốt; tối thiểu 600 người dùng đủ điều kiện thấy thẻ; không gộp v2 vào v1 |
| Ghi nhận tiếp xúc | Chỉ ghi khi thẻ thực sự hiển thị trong vùng nhìn; chống đếm trùng theo định danh tài khoản giả danh trong cửa sổ thử |
| Luồng thật phía sau | Chỉ mở màn hình giải thích, quay lại báo cáo và nhận tin tự nguyện; không có bộ lập lịch và không gửi báo cáo |
| Phân công | PM giữ hồ sơ, quyết định và theo dõi phản hồi hằng ngày; kỹ sư kiểm tra sự kiện và nút tắt; người nghiên cứu chỉ mời trao đổi khi có đồng ý riêng |
| Dữ liệu liên hệ | Tách khỏi nhật ký phân tích; chỉ người phụ trách nghiên cứu được truy cập; trong ví dụ này xóa danh sách và bảng liên kết định danh chậm nhất 30 ngày sau khi đóng thử, hoặc sớm hơn khi có yêu cầu rút lại phù hợp |
| Kết thúc | Tắt thẻ khi hết thời hạn hoặc chạm điều kiện dừng; lưu báo cáo tổng hợp không chứa email; thực hiện đúng lựa chọn liên hệ trong thời hạn đã thông báo |

Với người dùng, cần nói rõ thời hạn giữ liên hệ ngay trước khi họ gửi lựa chọn. Nếu chưa thể thực hiện việc xóa, hủy hoặc giới hạn truy cập như hồ sơ, không mở bước thu liên hệ. Định danh tài khoản chỉ là cách đếm vận hành, không chứng minh mỗi tài khoản tương ứng duy nhất một con người ngoài đời.

Bộ tiêu chí nghiệm thu dưới đây là sản phẩm đầu ra để PM, thiết kế và kỹ sư cùng kiểm tra:

| Given: điều kiện | When: hành động | Then: kết quả phải quan sát được |
|---|---|---|
| Người đủ điều kiện đang xem báo cáo | Thẻ v1 hiển thị trong vùng nhìn | Có nhãn đang khảo sát và chưa khả dụng; nút xuất hiện có vẫn dùng được; ghi tiếp xúc không trùng người |
| Người chọn “Tìm hiểu ý tưởng” | Màn hình giải thích mở thành công | Nêu chưa có lịch gửi, chưa gửi báo cáo, chưa có ngày ra mắt; không thay đổi dữ liệu báo cáo |
| Người không muốn nhận tin | Chọn quay lại | Trở lại báo cáo đang làm; không lưu liên hệ hay coi việc từ chối là lỗi |
| Người tự chọn nhận tin | Gửi lựa chọn thành công | Nêu mục đích, thời hạn giữ và cách hủy trước khi gửi; chỉ ghi nhận một lựa chọn hợp lệ, không tự thêm đồng ý mời phỏng vấn |
| Màn hình giải thích lỗi, hoặc có phản hồi dựa vào tính năng chưa có | Người phụ trách xác nhận sự cố | Tắt thẻ, giữ luồng xuất thật và xử lý hiểu nhầm; không đợi chỉ số nhấp đạt ngưỡng |
| Đã hết cửa sổ bảy ngày | Nhóm tổng kết | Đối chiếu đủ lượng tiếp xúc, hai ngưỡng và điều kiện bảo vệ; ghi học tiếp, giảm ưu tiên hoặc chưa kết luận; gỡ thẻ |

### Ba lựa chọn thiết kế và lý do

1. **Giữ nút xuất thật, thêm thẻ có nhãn nghiên cứu:** đo quan tâm mà không bắt người dùng đi qua cửa thử để hoàn tất công việc; kết quả không được suy thành hiệu quả của bộ gửi.
2. **Tách mở ý tưởng, thấy giải thích và nhận tin:** nhận biết chỗ người dùng đổi ý sau khi biết sự thật; nếu gộp tất cả thành “chuyển đổi”, nhóm sẽ che mất thất vọng hoặc lỗi trang.
3. **Tách quyền nhận tin khỏi quyền mời trao đổi:** lựa chọn nhận thông báo không mặc nhiên cho phép mọi loại liên hệ. Muốn mời nghiên cứu, thêm ô tự nguyện riêng, không đánh dấu sẵn, và chỉ liên hệ người chọn ô đó.

Ngoại lệ cần chặn trước khi mở thử: nếu màn hình sau nhấp không tải được, nút tắt phải gỡ được điểm vào mà không ảnh hưởng xuất báo cáo. Trường hợp sự kiện cho thấy thiếu thông báo nhưng chưa rõ do lỗi ghi nhận hay lỗi giao diện, tạm ngưng để kiểm tra thay vì mặc định người dùng đã được giải thích.

### Số liệu, đối chiếu ngưỡng và quyết định

Một nhóm thử thẻ “Báo cáo theo lịch · Đang khảo sát” với người dùng đủ điều kiện. Nhóm chốt cửa sổ quan sát bảy ngày, cần ít nhất 600 người dùng duy nhất thấy thẻ. Nếu hết bảy ngày chưa đủ, kết quả sẽ được ghi “chưa đủ dữ liệu”; không kéo dài hoặc đổi ngưỡng âm thầm để tìm kết quả thuận lợi.

Nhóm đồng ý chuyển sang nguyên mẫu nếu:

- Tối thiểu 10% người thấy thẻ chọn tìm hiểu.
- Tối thiểu 20% người chọn tìm hiểu tự nguyện nhận tin sau màn hình giải thích.
- Không có sự cố bảo vệ trải nghiệm buộc dừng.

Các ngưỡng này chỉ phản ánh mức đầu tư nhỏ cho nguyên mẫu trong tình huống giả định. Nhóm không dùng chúng để phê duyệt triển khai đầy đủ. Phỏng vấn tiếp sẽ kiểm tra xem mối quan tâm có gắn với công việc thật không, thay vì thêm một “điều kiện thành công” được nghĩ ra sau khi nhìn dữ liệu.

Sau cửa sổ quan sát:

| Bước | Số người duy nhất | Cách đọc |
|---|---:|---|
| Đủ điều kiện và thấy thẻ | 600 | Mẫu số tiếp xúc |
| Chọn tìm hiểu | 72 | 72 / 600 = 12% |
| Hiển thị thông báo chưa sẵn sàng thành công | 72 | Chưa ghi nhận lỗi hiển thị ở bước này |
| Tự nguyện nhận tin | 18 | 18 / 72 = 25%; 18 / 600 = 3% |
| Tham gia trao đổi sau khi đồng ý riêng nhận lời mời nghiên cứu | 9 | 9 / 18 = 50%; không phải tỷ lệ đại diện cho mọi người dùng |

Trong kịch bản giả định này, PM đã rà phản hồi hỗ trợ và nhật ký sự cố hằng ngày: chưa ghi nhận trường hợp người dùng dựa vào lịch gửi chưa tồn tại, lỗi màn hình giải thích hoặc luồng xuất bị chặn. Kiểm tra quay về và xuất thủ công vẫn đạt. Đây không phải bằng chứng nhân quả rằng phép thử không ảnh hưởng tỷ lệ hoàn tất xuất, vì không có nhóm đối chứng để đo tác động đó.

Hai tỷ lệ chính vượt ngưỡng đã chốt. Điều này cho phép nhóm cân nhắc bước nguyên mẫu theo quy tắc của phép thử, **không chứng minh chính xác nhu cầu của cả thị trường**. Các tỷ lệ quan sát vẫn có độ bất định, nhất là khi chỉ có 18 lượt nhận tin. Không gọi mức chênh 12% so với ngưỡng 10% là “có ý nghĩa thống kê” nếu chưa có thiết kế và phân tích tương ứng.

Trong 18 người nhận tin, giả sử chín người đồng ý riêng cho lời mời nghiên cứu và sau đó tham gia trao đổi. Chín cuộc trao đổi cho thấy sáu người thường gửi báo cáo hàng tuần, hai người chỉ tò mò, một người cần định dạng khác. Đây là dữ liệu bổ trợ giúp định hình câu hỏi tiếp theo. Không diễn giải sáu trong chín thành “hai phần ba khách hàng đều cần” vì người nhận tin và tham gia trao đổi đã tự chọn vào mẫu.

**Kết luận vừa sức bằng chứng:** đề xuất có tín hiệu đáng để kiểm chứng trải nghiệm cấu hình lịch gửi với nhóm có công việc báo cáo định kỳ. Bước tiếp là một nguyên mẫu và kiểm tra nhu cầu về người nhận, định dạng, tần suất. Nhóm chưa có bằng chứng về khả năng vận hành, mức sẵn sàng trả tiền hay dùng lặp lại, nên chưa đưa cam kết ngày ra mắt vào lộ trình.

**Biên bản kết thúc v1:** PM chốt dành một vòng nghiên cứu cho nguyên mẫu cấu hình lịch gửi, ưu tiên kiểm tra tần suất, người nhận và định dạng với nhóm có báo cáo định kỳ; chưa duyệt xây hoặc hứa ngày ra mắt. Khi hết bảy ngày, kỹ sư tắt thẻ v1 và kiểm tra luồng xuất cũ; người phụ trách nghiên cứu quản lý liên hệ đúng hai lựa chọn riêng và xóa theo hạn 30 ngày đã thông báo. Báo cáo lưu các số đếm 600–72–18–9, phiên bản v1, giới hạn mẫu tự chọn và câu hỏi cần học tiếp; không đính kèm email.

### Nếu kết quả đổi thì quyết định cũng phải đổi

- **Nhấp cao, nhận tin thấp:** có thể do tò mò, lợi ích chưa đủ, không muốn chia sẻ email hoặc thất vọng vì chưa có tính năng. Xem phản hồi và ma sát biểu mẫu; không kết luận ngay là không có nhu cầu.
- **Nhấp thấp, vài người mô tả vấn đề rất nặng:** có thể tồn tại một phân khúc nhỏ đáng phục vụ, hoặc thông điệp chưa khớp. Tách giả thuyết phân khúc mới và kiểm chứng lại, không đổi cách tính toàn bộ phép thử cũ để làm nó thành công.
- **Cả hai thấp, tiếp xúc đúng và đo lường ổn:** giảm ưu tiên ý tưởng hoặc quay lại nghiên cứu vấn đề. Không mặc định phải thử thêm thật nhiều lần cho đến khi có một biến thể thắng.
- **Chỉ số tốt nhưng xuất hiện hiểu nhầm gây hại:** dừng và sửa thiết kế. Đây không phải kết quả thành công để triển khai rộng.
- **Không đủ lượng tiếp xúc:** ghi chưa kết luận. Thiếu dữ liệu không đồng nghĩa giả thuyết sai, nhưng cũng không cấp phép xây như đã được xác nhận.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm sai quyết định hoặc hại trải nghiệm | Cách sửa |
|---|---|---|
| Nút ghi “Bắt đầu ngay” dù chưa thể dùng | Tạo kỳ vọng được phục vụ ngay; tỷ lệ nhấp đo một lời hứa sai | Đổi thành lời mời tìm hiểu hoặc nhận tin, nêu tình trạng chưa sẵn sàng |
| Thông báo chưa có nằm sau nhiều bước | Người dùng đã tốn thời gian trước khi biết sự thật | Giải thích ngay tại điểm phù hợp, trước biểu mẫu và mọi cam kết |
| Chỉ báo cáo tỷ lệ nhấp | Bỏ qua mức hiểu nhầm và phản ứng khi biết tình trạng thật | Xem cả phễu, phản hồi và chỉ số bảo vệ |
| Mẫu toàn người hâm mộ hoặc nhân viên | Mối quan tâm không đại diện cho nhóm sẽ dùng thật | Xác định tiêu chí tuyển và báo rõ nguồn mẫu |
| Đổi nhiều thứ cùng lúc | Không biết phản ứng tới từ giá trị, hình thức hay kênh | Thu hẹp câu hỏi; quản lý phiên bản và tách phép thử |
| Tự gọi đăng ký là đơn hàng | Nâng tín hiệu nhẹ thành cam kết kinh tế | Gọi đúng “đăng ký quan tâm”, thử hành vi mua bằng thiết kế khác |
| Chạy mãi vì “chưa đủ đẹp” | Tăng cơ hội chọn nhầm dao động ngẫu nhiên | Chốt cửa sổ, mức quan sát, cách xử lý chưa kết luận |
| Để cửa giả tồn tại sau thử | Biến nghiên cứu ngắn hạn thành lời hứa gây thất vọng kéo dài | Tắt đúng hạn, dọn điểm vào và xử lý danh sách liên hệ |

Một rủi ro khác là “nghiên cứu để hợp thức hóa”: tính năng đã được cam kết nhưng nhóm chỉ chọn những con số ủng hộ. Để tránh điều này, lưu quyết định dự kiến cho cả kết quả thuận lợi, bất lợi và chưa kết luận trước khi mở thử.

## Bài thực hành

Các tình huống dưới đây độc lập; không cộng số liệu giữa các bài hoặc vào sản phẩm mẫu. Mọi dữ kiện và ngưỡng dùng để luyện tập đều là giả định.

### Bài 1. Tính đúng phễu quan tâm

**Đầu vào:** 400 người đủ điều kiện đã thấy thẻ, 44 người tìm hiểu và 11 người tự nguyện nhận tin sau khi thấy thông báo chưa có tính năng. Các số đếm đã chống trùng, cùng một cửa sổ quan sát.

**Đầu ra:** Tính tỷ lệ tìm hiểu, tỷ lệ nhận tin sau tìm hiểu và tỷ lệ nhận tin trên tiếp xúc; ghi rõ tử số, mẫu số và một giới hạn khi diễn giải.

### Bài 2. Phân biệt dữ liệu đẹp với trải nghiệm lỗi

**Đầu vào:** Một phép thử khác có 300 người thấy thẻ, 45 người mở và 36 người thấy giải thích. Kiểm tra thực tế xác nhận chín người còn lại gặp trang lỗi, không thấy lời giải thích. Nhóm đặt quy tắc dừng khi lời giải thích không hiển thị đáng tin cậy; cửa sổ thử chưa kết thúc.

**Đầu ra:** Viết quyết định vận hành ngay lúc này, hai bước kiểm tra/khắc phục và cách ghi kết quả v1. Giải thích có được bỏ chín người lỗi khỏi mẫu rồi tuyên bố thử nghiệm thành công hay không.

### Bài 3. Nhận diện trường hợp không nên có cửa giả

**Đầu vào:** Một cổng dự tuyển chỉ còn hai ngày trước hạn nhận hồ sơ. Nhóm muốn đặt nút “Nộp hồ sơ tự động” dù chưa kết nối hệ thống nhận hồ sơ. Thông báo chưa có tính năng dự kiến chỉ xuất hiện sau khi người dùng điền biểu mẫu dài; nút nộp thủ công sẽ bị ẩn để tăng tiếp xúc.

**Đầu ra:** Chọn chạy, sửa để chạy hay không chạy fake door trong luồng thật; nêu ba rủi ro cụ thể. Đề xuất một phương pháp thay thế và hai điều kiện giúp người tham gia không nhầm với việc nộp hồ sơ chính thức.

### Bài 4. Thiết kế cửa thử nhắc lịch ôn tập

**Đầu vào:** Một ứng dụng quản lý học tập đang cân nhắc chức năng nhắc lịch ôn tập. Hiện ứng dụng có lịch cá nhân nhưng chưa có thông báo tự động. Nhóm muốn biết người thường tạo lịch học có quan tâm tới nhắc lịch không trước khi làm nguyên mẫu. Không được ảnh hưởng các lịch đã lưu, không thu tiền và không xin quyền thông báo chỉ để đo mức quan tâm.

**Đầu ra:** Thiết kế một phép thử ngắn gồm:

1. Quyết định sẽ đưa ra và một giả thuyết rõ nhóm người, ngữ cảnh, hành động.
2. Điểm vào cùng nội dung trước và sau khi nhấp; nêu rõ điều gì chưa xảy ra.
3. Một chỉ số chính có tử số, mẫu số, đơn vị phân tích và cửa sổ quan sát.
4. Hai rủi ro hiểu nhầm hoặc cản trở công việc cùng cách giảm thiểu.
5. Tiêu chí chuyển sang nguyên mẫu, tiêu chí chưa kết luận và điều kiện dừng bảo vệ người dùng. Ngưỡng do bạn đề xuất phải kèm lý do, không xem là chuẩn ngành.
6. Một điều kết quả tốt vẫn chưa cho phép kết luận.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Bài 1

- Tỷ lệ tìm hiểu: 44 / 400 = **11%**.
- Tỷ lệ nhận tin sau tìm hiểu: 11 / 44 = **25%**.
- Tỷ lệ nhận tin trên tiếp xúc: 11 / 400 = **2,75%**.

Mẫu số sau tìm hiểu chỉ gồm người mở, còn mẫu số tiếp xúc gồm cả người thấy nhưng không mở, nên hai tỷ lệ nhận tin trả lời hai câu hỏi khác nhau. Các phép tính đúng chưa đủ kết luận thành công: phải so với ngưỡng chốt trước, chất lượng tiếp xúc, sự kiện và chỉ số bảo vệ. Đăng ký vẫn chưa phải dùng lặp lại hay trả tiền.

### Bài 2

Tạm ngưng ngay và tắt điểm vào vì đã có lỗi giải thích vi phạm quy tắc dừng, dù tỷ lệ mở là 45 / 300 = 15%. Giữ luồng công việc thật hoạt động và xác định phạm vi người bị ảnh hưởng để xử lý hiểu nhầm qua kênh phù hợp đã được phép.

Hai bước khắc phục: (1) đối chiếu lỗi hiển thị với nhật ký và kiểm tra lại cả đường quay về; (2) sửa trang, thử nút tắt và kiểm tra sự kiện trước khi duyệt mở lại thành v2. Báo cáo v1 giữ đủ 300 tiếp xúc, 45 mở, 36 thấy giải thích, chín lỗi và lý do dừng. Không bỏ chín người lỗi rồi đổi mẫu số để tuyên bố đạt: lỗi là một phần tác động thật của thiết kế v1, không phải dữ liệu bất tiện cần xóa. Kết quả v1 không được dùng làm bằng chứng thành công của một luồng minh bạch; v2 phải được ghi riêng.

### Bài 3

Không chạy fake door trong luồng nộp thật. Ba rủi ro là bỏ lỡ hạn vì tin có nộp tự động, mất thời gian điền biểu mẫu trước khi biết sự thật, và không tìm được nút nộp thủ công do bị ẩn. Thông báo sau nhấp không bù được một nghĩa vụ bị trễ.

Có thể dùng nguyên mẫu trong buổi nghiên cứu được giải thích trước. Hai điều kiện: (1) môi trường tách khỏi cổng nộp thật, dùng hồ sơ giả và nói rõ không gửi hồ sơ; (2) người tham gia được chỉ đường tới kênh nộp chính thức đang hoạt động, không có thông báo “đã nộp” giả. Cách này kiểm tra cách họ đánh giá đề xuất mà không tạo kỳ vọng một dịch vụ chưa tồn tại sẽ làm việc thay họ.

### Bài 4

Một phương án nhất quán gồm sáu phần:

1. **Quyết định và giả thuyết:** chỉ dành một vòng thử nguyên mẫu nếu người đã tạo ít nhất hai lịch học trong 14 ngày gần đây chủ động tìm hiểu nhắc lịch và vẫn chọn nhận tin sau giải thích. Tiêu chí tuyển này gắn với công việc lặp lại, không phải tất cả người cài ứng dụng.
2. **Thông điệp:** thẻ “Nhắc lịch ôn tập · Đang nghiên cứu”, ghi “Chưa có nhắc tự động”, nút “Tìm hiểu ý tưởng”, đặt cạnh lịch nhưng không thay nút lưu. Sau nhấp: “Chức năng nhắc tự động chưa khả dụng. Lịch của bạn không thay đổi và chưa có lời nhắc nào được tạo. Bạn vẫn có thể xem lịch đã lưu.” Có nút quay lại rõ ràng; nhận tin là lựa chọn phụ tự nguyện, chỉ mở khi vận hành được mục đích, thời hạn giữ và hủy.
3. **Đo lường:** người đủ điều kiện mở ý tưởng / người đủ điều kiện thấy thẻ, chống trùng theo tài khoản trong bảy ngày đã chốt; theo dõi riêng số thấy giải thích, số nhận tin và phản hồi hiểu nhầm. Không dùng lượt mở lặp làm tử số người.
4. **Bảo vệ:** không dùng nút “Bật nhắc lịch”, không xin quyền của hệ điều hành; giữ nguyên nút lưu và lịch đã có. Hai rủi ro tương ứng là tưởng đã được nhắc và bị gián đoạn việc lưu lịch.
5. **Quy tắc giả định:** tối thiểu 400 người thấy thẻ trong bảy ngày; ít nhất 12% mở và 20% người mở tự nguyện nhận tin sau giải thích; không có vi phạm bảo vệ mới được cân nhắc nguyên mẫu. Đây là tiêu chí thăm dò do bước tiếp theo chỉ tốn một vòng nghiên cứu nhỏ, không phải bảo đảm thống kê hay chuẩn ngành. Hết hạn chưa đủ 400 hoặc dữ liệu không đáng tin thì chưa kết luận; đủ lượng và dữ liệu tốt nhưng tín hiệu thấp thì giảm ưu tiên hoặc nghiên cứu lại vấn đề. Tắt ngay nếu ai đó dựa vào cửa thử để chờ một nhắc lịch quan trọng, giải thích lỗi, hoặc việc lưu lịch bị cản trở; không kéo dài âm thầm để đạt ngưỡng.
6. **Giới hạn và đóng thử:** dù thuận lợi, chưa biết nhắc lịch có hữu ích khi dùng thật, được bật lâu dài hay bị tắt sau vài ngày. PM ghi kết luận, tắt thẻ khi hết cửa sổ, xử lý danh sách liên hệ đúng mục đích và thời hạn; chưa hứa ngày ra mắt.

</details>

## Câu hỏi tự kiểm tra

1. Smoke test và fake door có bắt buộc là hai cách thử loại trừ nhau không? Vì sao?
2. Vì sao nhãn “Sắp có” vẫn có thể không đủ minh bạch nếu người dùng tưởng thao tác sẽ tạo lịch thật?
3. Sự kiện thông báo hiển thị thành công có chứng minh người dùng đã đọc hiểu không?
4. Nếu không ai mở ý tưởng, tỷ lệ nhận tin sau mở nên được báo là 0% hay không xác định? Vì sao?
5. Vì sao không được dùng số đăng ký quan tâm làm số đơn hàng trong dự báo?
6. Tỷ lệ quan sát cao hơn ngưỡng thăm dò có tự động mang ý nghĩa thống kê hoặc cho phép cam kết ra mắt không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Smoke test mô tả phép thử phản ứng trước đầu tư lớn; fake door mô tả một dạng điểm vào cho khả năng chưa có. Một cửa giả có thể nằm trong smoke test, còn một trang giới thiệu minh bạch không nhất thiết có cửa giả.
2. **Nhãn chưa nói rõ điều chưa xảy ra.** “Sắp có” còn dễ tạo kỳ vọng đã cam kết ra mắt; cần nêu chưa khả dụng, thao tác chưa tạo lịch hay gửi gì, chưa có ngày xác nhận và có đường quay về.
3. **Không.** Sự kiện chỉ xác nhận điều kiện kỹ thuật hiển thị. Cần kiểm tra cách người dùng diễn giải và phản hồi hiểu nhầm; không đổi tên sự kiện thành “đã hiểu”.
4. **Không xác định, kèm số đếm 0/0.** Không có người mở để làm mẫu số; báo 0% sẽ khiến người đọc tưởng đã quan sát một nhóm có cơ hội nhận tin. Tỷ lệ mở trên tiếp xúc vẫn có thể bằng 0% nếu số tiếp xúc lớn hơn 0.
5. **Vì mức cam kết khác nhau.** Nhận tin không phát sinh thanh toán hoặc nghĩa vụ mua; dự báo cần tách tín hiệu quan tâm khỏi giả định chuyển thành mua chưa được kiểm chứng.
6. **Không.** Ngưỡng thăm dò là quy tắc đầu tư bước học tiếp, không tự là kiểm định thống kê. Cam kết ra mắt còn cần bằng chứng về sử dụng, khả năng cung cấp và các rủi ro chưa được phép thử này đánh giá.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu một quyết định đầu tư cụ thể và giới hạn điều phép thử không chứng minh.
- [ ] Đối tượng, nguồn tiếp xúc, đơn vị phân tích và cách chống đếm trùng được chốt trước chạy.
- [ ] Điểm vào ghi rõ đang nghiên cứu và chưa khả dụng; không thay thế hành động thật trong công việc chính.
- [ ] Sau nhấp nêu rõ chưa tạo thay đổi nào; đã kiểm tra đường quay về không làm mất dữ liệu đang làm.
- [ ] Không giả thành công, giả khan hiếm, nhận tiền hoặc xin quyền hệ điều hành cho khả năng chưa có.
- [ ] Lựa chọn nhận tin và mời nghiên cứu tách riêng, không chọn sẵn; đã có cách hủy, mục đích và hạn giữ thực hiện được.
- [ ] Sự kiện tiếp xúc, mở, thấy giải thích và gửi nhận tin có tiêu chí ghi nhận, phiên bản và kiểm tra lỗi cụ thể.
- [ ] Đã chốt tử số, mẫu số, cửa sổ, lượng quan sát tối thiểu và quy tắc cho kết quả chưa kết luận; xử lý cả mẫu số bằng không.
- [ ] Người phụ trách, chỉ số bảo vệ và nút tắt đã được kiểm tra; sự cố hiểu nhầm hoặc lỗi giải thích được ưu tiên hơn tỷ lệ nhấp.
- [ ] Kế hoạch đóng thử có gỡ điểm vào, báo cả số đếm và sự cố, xử lý liên hệ đúng mục đích và ghi quyết định không vượt bằng chứng.

## Đóng phép thử và đưa kết quả vào quyết định sản phẩm

Khi hết cửa sổ hoặc chạm điều kiện dừng, phải xử lý cả sản phẩm lẫn dữ liệu, không chỉ chụp một biểu đồ:

- Tắt hoặc thay điểm vào theo kế hoạch; không để lời mời cũ tồn tại vô thời hạn.
- Ghi lại phiên bản, nhóm tiếp xúc, thời gian, số đếm, cách loại dữ liệu và sự cố trong quá trình chạy.
- Tách điều quan sát được, cách diễn giải và điều chưa biết. Ghi cả kết quả không thuận lợi.
- Thực hiện đúng lựa chọn nhận tin; không tự mở rộng mục đích liên hệ. Xóa hoặc ẩn danh dữ liệu theo chính sách đã xác định cho phép thử.
- Chốt quyết định cùng người chịu trách nhiệm, chi phí và câu hỏi của bước kiểm chứng tiếp theo.

Một bản kết luận tốt có thể ngắn: “600 người đủ điều kiện đã tiếp xúc; 72 người tìm hiểu và 18 người tự nguyện nhận tin. Đạt ngưỡng thăm dò cho bước nguyên mẫu; chưa có bằng chứng về trả tiền hay sử dụng lặp lại. Tiếp tục kiểm chứng công việc báo cáo định kỳ, chưa cam kết triển khai.”

Nguyên tắc cốt lõi: **dùng một lời hứa trung thực, đo một hành vi cụ thể, rồi chỉ ra quyết định vừa sức bằng chứng**. Smoke test và fake door hữu ích khi chúng giảm rủi ro đầu tư mà không chuyển rủi ro hiểu nhầm sang người dùng.

## Tài liệu tham khảo

- [Strategyzer: Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card). Tra cứu cách chốt giả thuyết, phép thử, số đo và ngưỡng trước khi thu kết quả.
- [GOV.UK Service Manual: Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research). Tham khảo cách giải thích hoạt động nghiên cứu và bảo đảm lựa chọn tham gia có thông tin, nhất là bước mời trao đổi sau cửa thử.
- [Federal Trade Commission: Bringing Dark Patterns to Light](https://www.ftc.gov/reports/bringing-dark-patterns-light). Tra cứu các kiểu giao diện thao túng lựa chọn để rà soát thông điệp, nút thoát và biểu mẫu nhận tin của phép thử.
- [GOV.UK Service Manual: Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy). Tham khảo quản lý quyền truy cập và bảo vệ dữ liệu nghiên cứu khi giữ danh sách liên hệ tách khỏi phân tích.

Các nguồn về nghiên cứu và bảo vệ người dùng hỗ trợ rà soát thiết kế; bộ ngưỡng và tiêu chí nghiệm thu trong sản phẩm mẫu là đề xuất học tập riêng của tình huống, không phải chuẩn của những nguồn này.
